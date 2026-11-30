# Insert, find, replace, update và delete với ngữ nghĩa rõ ràng

> **Module:** `DATA_PERSISTENCE_NON_RELATIONAL_ACCESS` — thực hành ứng dụng Java truy cập dữ liệu NoSQL qua document, key-value, wide-column và graph, với MongoDB, Redis, Cassandra và Neo4j; đánh giá chỉ mục, nhất quán, giao dịch, mở rộng và xử lý lỗi.  
> **Chương:** MongoDB căn bản. Bài học này tập trung vào **ngữ nghĩa chính xác** của năm nhóm thao tác MongoDB: `insert`, `find`, `replace`, `update` và `delete`; khác biệt giữa cập nhật có chủ đích và ghi đè làm mất dữ liệu.

Một API sửa thành phố của khách hàng tưởng đơn giản, nhưng dòng mã `replaceOne(filter, new Document("city", "..."))` có thể xóa tên, email và các trường khác khỏi document. Một lệnh `updateOne` với filter quá rộng có thể sửa nhầm khách hàng. Một lệnh `deleteMany` tưởng dùng để xóa một đơn hàng nhưng xóa cả một nhóm dữ liệu. Vì thế, biết cú pháp CRUD **chưa đủ**: phải xác định **đối tượng nào, trường nào, điều kiện nào, số bản ghi tối đa nào, và kết quả ghi được xác nhận thế nào**.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Mô tả document, collection, `_id`, kiểu BSON và cách Java Sync Driver ánh xạ chúng.
2. Phân biệt `insertOne`/`insertMany`, `find`, `replaceOne`, `updateOne`/`updateMany`, `deleteOne`/`deleteMany`; biết những hành vi nào mặc định **không** xảy ra.
3. Chỉ ra sự khác biệt giữa **thay thế toàn bộ document** và **cập nhật từng trường**, bao gồm object lồng nhau và mảng.
4. Viết điều kiện `filter` có `tenantId`, định danh và `version`, dùng projection, sort và phân trang có thứ tự ổn định.
5. Kiểm tra kết quả từ `InsertOneResult`, `UpdateResult`, `DeleteResult` thay vì chỉ xem driver có ném exception hay không.
6. Thiết kế `upsert`, soft delete, hard delete, unique index và idempotency theo hợp đồng nghiệp vụ.
7. Đánh giá giới hạn nguyên tử một document, giao dịch nhiều document, write/read concern và outcome chưa rõ khi timeout.
8. Xây test phát hiện mất field, xóa nhầm, lỗi concurrent update và retry tạo dữ liệu trùng.

## 2. Mô hình dữ liệu nền tảng của MongoDB

MongoDB lưu **document BSON** trong collection. Một document có thể có nested document, array, string, number, Boolean, `Date`, `ObjectId` và nhiều loại BSON khác.

Ví dụ collection `customers`:

```json
{
  "_id": "customer-42",
  "tenantId": "tenant-a",
  "name": "Lan",
  "email": "lan@example.test",
  "profile": {
    "city": "Hà Nội",
    "avatarUrl": "https://example.test/avatar.png"
  },
  "tags": ["vip", "newsletter"],
  "active": true,
  "version": 7
}
```

**`_id`** là định danh duy nhất trong một collection, được index theo mặc định và không thể tùy ý thay đổi qua thao tác update/replace. Ứng dụng có thể tự cấp `_id` (chuỗi/UUID theo hợp đồng) hoặc để driver/server tạo. Đối với API có retry, một ID nghiệp vụ ổn định thường hữu ích để phát hiện ghi lặp.

**Collection có schema linh hoạt** không đồng nghĩa dữ liệu không cần schema. Nên xác định kiểu và miền cho các field, kiểm soát dữ liệu đầu vào, cân nhắc schema validation tại collection và chuẩn hóa mô hình Java để tránh một trường `amount` lúc là `double`, lúc là `Decimal128`.

### 2.1. BSON không phải JSON thuần

Một API JSON có thể gửi thời gian dưới dạng string ISO 8601, còn MongoDB lưu bằng BSON Date, thường được Java biểu diễn là `java.util.Date` hoặc ánh xạ phù hợp. MongoDB `ObjectId` không phải một string tùy ý. Java `long` thường ghi thành BSON Int64; `BigDecimal` có thể chuyển sang `Decimal128` nếu giá trị nằm trong giới hạn của loại đó.

```java
import org.bson.Document;
import org.bson.types.Decimal128;
import java.math.BigDecimal;
import java.util.Date;

Document payment = new Document("_id", "payment-104")
    .append("tenantId", "tenant-a")
    .append("amount", new Decimal128(new BigDecimal("19.9900")))
    .append("currency", "USD")
    .append("createdAt", new Date())
    .append("paid", false);
```

Không chuyển số tiền qua `double` trước khi đưa vào `Decimal128`; một khi đã làm tròn trong dấu phẩy động nhị phân thì chuyển kiểu không khôi phục các chữ số đã mất.

### 2.2. Ba mức quyết định mỗi thao tác

| Mức | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Bản ghi** | Document nào được nhắm đến? | `_id + tenantId` |
| **Trường** | Giữ nguyên, đặt mới, xóa hay thay cả document? | `$set profile.city`, `$unset profile.avatarUrl` |
| **Đồng thời/kết quả** | Nếu document đã thay đổi giữa hai request thì sao? | `version=7` và `matchedCount` |

Mọi ví dụ bên dưới giả định Java service lấy `tenantId` từ danh tính đã xác thực, **không lấy trực tiếp từ request body**.

## 3. Bản đồ CRUD: tên lệnh nói gì và không nói gì?

| Java Sync Driver | Hành động chính | Phạm vi | Có tự tạo document nếu không tìm thấy? |
| --- | --- | --- | --- |
| `insertOne(doc)` | Chèn một document mới | Một document | Có, đó là mục đích của insert; lỗi nếu trùng `_id`/unique key |
| `insertMany(docs)` | Chèn một tập document | Nhiều document | Có; **không mặc định nguyên tử toàn lô** |
| `find(filter)` | Đọc các document khớp điều kiện | Không sửa dữ liệu | Không |
| `find(...).first()` | Lấy tối đa một document khớp | Đọc | Không |
| `replaceOne(filter, replacement)` | **Thay toàn bộ** document khớp đầu tiên, trừ các quy tắc liên quan `_id` | Một document | Không, trừ khi `upsert(true)` |
| `updateOne(filter, updates)` | Áp dụng toán tử cập nhật trên document khớp đầu tiên | Một document | Không, trừ khi `upsert(true)` |
| `updateMany(filter, updates)` | Cập nhật mọi document khớp | Nhiều document | Không, trừ khi cấu hình upsert |
| `deleteOne(filter)` | Xóa document khớp đầu tiên | Một document | Không |
| `deleteMany(filter)` | Xóa mọi document khớp | Nhiều document | Không |

Từ “first” ở `updateOne`/`deleteOne` không nên hiểu là “đầu tiên theo một thứ tự nghiệp vụ đã định”. Nếu filter khớp nhiều document, **đừng dựa vào một thứ tự ngầm**. Với thao tác chỉ một đối tượng, filter nên xác định đối tượng duy nhất bằng `_id`/unique key và tenant.

**Kết luận:** `replaceOne` và `updateOne` không phải hai cách viết tương đương. `updateMany` và `deleteMany` cũng không phải transaction toàn lô chỉ vì chúng được gọi một lần.

## 4. Chuẩn bị Java MongoDB Sync Driver

Ví dụ sau sử dụng MongoDB Java Sync Driver với kiểu `Document`. Dependency, version driver, cấu hình SSL/TLS, credential và URI phải được lựa chọn theo hệ thống triển khai; không hardcode mật khẩu.

```java
import com.mongodb.ConnectionString;
import com.mongodb.MongoClientSettings;
import com.mongodb.client.MongoClient;
import com.mongodb.client.MongoClients;
import com.mongodb.client.MongoCollection;
import com.mongodb.client.MongoDatabase;
import org.bson.Document;

String uri = System.getenv("MONGODB_URI");
if (uri == null || uri.isBlank()) {
    throw new IllegalStateException("MONGODB_URI is required");
}

MongoClientSettings settings = MongoClientSettings.builder()
    .applyConnectionString(new ConnectionString(uri))
    .build();

try (MongoClient client = MongoClients.create(settings)) {
    MongoDatabase database = client.getDatabase("commerce");
    MongoCollection<Document> customers =
        database.getCollection("customers");

    // Chạy lệnh thực để xác minh kết nối/xác thực.
    database.runCommand(new Document("ping", 1));

    // Các ví dụ CRUD bên dưới chạy với collection này.
}
```

`MongoClient` là đối tượng quản lý pool, thường được tạo **một lần cho vòng đời ứng dụng**, không tạo/đóng trong mỗi HTTP request. Khối `try` ở trên phù hợp chương trình minh họa. Khi ứng dụng dừng, đóng client và các cursor/session còn hoạt động. Truy vấn có thể không kết nối ngay lúc `MongoClients.create`; lệnh `ping` kiểm chứng sớm hơn nhưng **không chứng minh mọi collection đều có quyền đọc/ghi**.

### 4.1. Unique index và hợp đồng tenancy

Để tìm một bản ghi theo tenant và mã khách hàng, có thể dùng `_id` chứa tenant hoặc tạo unique compound index theo yêu cầu:

```javascript
db.customers.createIndex(
  { tenantId: 1, externalId: 1 },
  { unique: true }
);
```

Đây là thao tác quản trị/migration, không nên chạy tùy tiện mỗi HTTP request. Unique compound index bảo vệ cặp giá trị nhưng `_id` vẫn unique trên toàn collection. Lưu ý chính sách null/missing cho field trong unique index; phải validate schema và dữ liệu cũ trước khi áp dụng.

## 5. INSERT: chèn mới, trùng khóa và retry

### 5.1. `insertOne` với `_id` do ứng dụng cấp

```java
import com.mongodb.client.result.InsertOneResult;
import org.bson.Document;

String tenantId = "tenant-a";
String customerId = "customer-42";

Document customer = new Document("_id", customerId)
    .append("tenantId", tenantId)
    .append("name", "Lan")
    .append("email", "lan@example.test")
    .append("profile", new Document("city", "Hà Nội"))
    .append("active", true)
    .append("version", 1L);

InsertOneResult inserted = customers.insertOne(customer);
if (!inserted.wasAcknowledged()) {
    throw new IllegalStateException("Insert was not acknowledged");
}
System.out.println("Inserted id = " + inserted.getInsertedId());
```

Khi cùng `_id` đã tồn tại, `insertOne` không tự cập nhật document cũ: nó thường gây lỗi **duplicate key** (server code 11000). Không bắt mọi lỗi duplicate rồi trả “thành công” mà không so sánh payload: hai request khác nhau có thể vô tình dùng cùng ID.

Nếu hệ thống tạo `_id` mới mỗi lần API retry sau timeout, có thể tạo **hai đơn hàng logic**. Với thao tác cần idempotency, dùng ID ổn định và unique constraint, hoặc giữ một operation ledger được commit trong cùng transaction boundary với business effect.

### 5.2. `insertMany` không tự là transaction toàn lô

```java
import com.mongodb.client.model.InsertManyOptions;
import java.util.List;

var batch = List.of(
    new Document("_id", "c-101").append("tenantId", tenantId),
    new Document("_id", "c-102").append("tenantId", tenantId),
    new Document("_id", "c-103").append("tenantId", tenantId)
);

customers.insertMany(batch, new InsertManyOptions().ordered(true));
```

- `ordered(true)`: driver/server xử lý theo thứ tự được quy định; khi gặp lỗi, những insert trước có thể **đã commit**, phần còn lại không được tiếp tục theo quy tắc ordered batch.
- `ordered(false)`: cố gắng xử lý thêm các document dù một số lỗi; thứ tự thực thi không phải hợp đồng nghiệp vụ.
- **Không có bảo đảm “all-or-nothing cho mọi document” chỉ vì dùng `insertMany`.** Muốn commit chung nhiều document theo nghiệp vụ cần transaction hỗ trợ và kiểm soát kích thước công việc.
- Với bulk import, ghi lại số document thành công, duplicate, lỗi dữ liệu và checkpoint để resume mà không tạo trùng.

## 6. FIND: lọc, projection, sort, giới hạn kết quả

### 6.1. `find` chỉ đọc document khớp filter

```java
import static com.mongodb.client.model.Filters.*;
import static com.mongodb.client.model.Projections.*;
import static com.mongodb.client.model.Sorts.*;

import org.bson.Document;
import org.bson.conversions.Bson;
import java.util.ArrayList;
import java.util.List;

Bson filter = and(
    eq("tenantId", tenantId),
    eq("active", true),
    gte("version", 1L)
);

List<Document> page = customers
    .find(filter)
    .projection(fields(include("_id", "name", "profile.city", "version")))
    .sort(orderBy(ascending("name"), ascending("_id")))
    .limit(20)
    .into(new ArrayList<>());
```

**Ý nghĩa từng thành phần:**

- `filter` xác định bản ghi được phép trả; với hệ multi-tenant, luôn xác minh `tenantId` lấy từ danh tính đã xác thực và được gắn vào mọi query.
- `projection` chỉ chọn field cần thiết để giảm payload và tránh trả dữ liệu riêng tư không cần dùng. Không nhầm projection với **phân quyền**: authorization phải được kiểm tra độc lập.
- `sort` phải rõ ràng; kết quả không có sort không có thứ tự nghiệp vụ ổn định.
- `limit(20)` giới hạn số kết quả trả, **không bảo đảm server chỉ kiểm tra 20 document**.
- Nếu cần thông tin phân trang, giữ `_id` hoặc unique tie-breaker trong projection và sort.

### 6.2. Cursor và đọc số lượng lớn

`find` trả `FindIterable`; cursor có thể lấy dữ liệu theo batch. Với kết quả nhiều, không dùng `into(new ArrayList<>())` một cách vô hạn:

```java
import com.mongodb.client.MongoCursor;

try (MongoCursor<Document> cursor =
         customers.find(eq("tenantId", tenantId))
             .batchSize(200)
             .iterator()) {

    while (cursor.hasNext()) {
        Document item = cursor.next();
        consume(item);  // Helper xử lý từng item.
    }
}
```

`batchSize` liên quan kích thước các batch trả về, **không phải** giới hạn tổng số document. `consume` phải có xử lý lỗi/backpressure thích hợp; một vòng lặp chạy hàng giờ trong request HTTP thường không phù hợp. Không gọi `find(new Document())` trong API thông thường rồi vô tình đọc toàn bộ collection.

### 6.3. `null`, field thiếu và filter theo type

MongoDB cho phép document không có field hoặc có field với BSON `null`. Điều kiện `{field: null}` thông thường có thể khớp **cả giá trị null và field không tồn tại**. Muốn phân biệt:

```javascript
// Có field, bất kể giá trị là null hay không.
db.customers.find({ "profile.avatarUrl": { $exists: true } });

// Field thực sự có BSON null.
db.customers.find({ "profile.avatarUrl": { $type: "null" } });

// Field không tồn tại.
db.customers.find({ "profile.avatarUrl": { $exists: false } });
```

Đừng dùng `eq(field, null)` để suy ra “field tồn tại và có null” nếu hợp đồng cần phân biệt. Trong Java, `Document.get` có thể trả null cho cả hai trường hợp; dùng `containsKey` khi cần kiểm tra sự tồn tại của field trong document đã đọc.

### 6.4. Phân trang có thứ tự

Offset:

```java
customers.find(filter)
    .sort(orderBy(descending("createdAt"), descending("_id")))
    .skip(2000)
    .limit(20);
```

`skip` trang sâu có thể phải bỏ qua rất nhiều bản ghi; dữ liệu mới được thêm/xóa còn làm kết quả lệch giữa các trang. Với danh sách lớn, **seek/keyset pagination** theo `createdAt DESC, _id DESC` thường phù hợp hơn.

```java
import java.util.Date;

Bson nextPageFilter = and(
    eq("tenantId", tenantId),
    eq("status", "PAID"),
    or(
        lt("createdAt", lastCreatedAt),
        and(eq("createdAt", lastCreatedAt), lt("_id", lastId))
    )
);

List<Document> nextPage = orders.find(nextPageFilter)
    .sort(orderBy(descending("createdAt"), descending("_id")))
    .limit(20)
    .into(new ArrayList<>());
```

Giả định `lastCreatedAt` là `Date` BSON tương ứng và `lastId` là **cùng loại `_id` đã lưu**; nếu dùng `ObjectId`, không so sánh với một String khác type. Cursor token phải gắn với tenant, filter, sort và version của hợp đồng API. Keyset tránh một số vấn đề của offset nhưng không tự mang lại snapshot nhất quán khi có update/delete đồng thời.

## 7. REPLACE: thay cả document, không phải sửa một trường

### 7.1. Hiểu một ví dụ dễ gây mất dữ liệu

Document hiện tại:

```json
{
  "_id": "customer-42",
  "tenantId": "tenant-a",
  "name": "Lan",
  "email": "lan@example.test",
  "profile": {
    "city": "Hà Nội",
    "avatarUrl": "https://example.test/lan.png"
  },
  "active": true,
  "version": 7
}
```

Một lệnh kiểu sau (minh họa rủi ro):

```java
customers.replaceOne(
    eq("_id", "customer-42"),
    new Document("name", "Mai")
);
```

**Hậu quả:** Document thay thế chỉ còn `name` và `_id` được giữ theo quy tắc thay thế; các field `tenantId`, `email`, `profile`, `active` và `version` không có trong replacement sẽ **biến mất**. Đây không phải lỗi của MongoDB: đó là đúng semantics của `replaceOne`. Nếu ứng dụng không định làm vậy, phải dùng `updateOne`.

### 7.2. Khi nào `replaceOne` phù hợp?

Thay thế toàn document phù hợp khi:

- API thực sự định nghĩa một thao tác **replace toàn bộ representation**.
- Ứng dụng có đầy đủ field cần giữ, không dùng DTO chứa mỗi field vừa sửa.
- Có cơ chế kiểm tra version để tránh ghi đè dữ liệu từ request đồng thời.
- Replacement chứa các trường định danh, tenancy và schema bắt buộc; `_id` không bị đổi.
- Bản ghi tồn tại được xác nhận hoặc chính sách upsert được chỉ định rõ.

```java
import com.mongodb.client.result.UpdateResult;
import static com.mongodb.client.model.Filters.*;

long expectedVersion = 7L;

Document replacement = new Document("_id", "customer-42")
    .append("tenantId", tenantId)
    .append("name", "Mai")
    .append("email", "lan@example.test")
    .append("profile", new Document("city", "Đà Nẵng")
        .append("avatarUrl", "https://example.test/lan.png"))
    .append("active", true)
    .append("version", expectedVersion + 1);

UpdateResult replaced = customers.replaceOne(
    and(
        eq("_id", "customer-42"),
        eq("tenantId", tenantId),
        eq("version", expectedVersion)
    ),
    replacement
);

if (replaced.getMatchedCount() == 0) {
    throw new IllegalStateException("Not found or version conflict");
}
```

`_id` trong replacement phải khớp với document được thay; không thể dùng replace để đổi định danh. Đây là ví dụ xây replacement với dữ liệu đã biết; production phải validate toàn bộ giá trị thay vì copy chúng từ body do người dùng cung cấp mà không kiểm soát.

**`matchedCount` và `modifiedCount` khác nhau:** Một document có thể khớp filter nhưng replacement không làm thay đổi giá trị, dẫn tới `modifiedCount = 0`. Với ví dụ version tăng, thay đổi thường sẽ được ghi; dù vậy, không dùng `modifiedCount==0` như tín hiệu chung rằng record không tồn tại.

## 8. UPDATE: thay đúng field bằng operator

MongoDB dùng update operators như `$set`, `$unset`, `$inc`, `$addToSet`, `$pull`, hoặc update pipeline trong phiên bản hỗ trợ.

### 8.1. Sửa nested field mà giữ các sibling

```java
import com.mongodb.client.model.Updates;
import com.mongodb.client.model.Filters;
import org.bson.conversions.Bson;

Bson selector = Filters.and(
    Filters.eq("_id", "customer-42"),
    Filters.eq("tenantId", tenantId),
    Filters.eq("version", 7L)
);

Bson change = Updates.combine(
    Updates.set("profile.city", "Đà Nẵng"),
    Updates.unset("profile.avatarUrl"),
    Updates.inc("version", 1L)
);

UpdateResult updated = customers.updateOne(selector, change);
if (updated.getMatchedCount() != 1) {
    throw new IllegalStateException("Not found or version conflict");
}
```

Đoạn trên **giữ nguyên** `name`, `email`, `active` và các field khác của `profile`. `$unset` thực sự bỏ field; `$set(field, null)` giữ field với giá trị null theo BSON, không tương đương.

Quan trọng về dotted path:

```javascript
// Đúng: chỉ thay city.
db.customers.updateOne(
  { _id: "customer-42" },
  { $set: { "profile.city": "Đà Nẵng" } }
);

// Khác: thay cả object profile; avatarUrl bị mất.
db.customers.updateOne(
  { _id: "customer-42" },
  { $set: { profile: { city: "Đà Nẵng" } } }
);
```

Nếu API nhận JSON Merge Patch, `null` thường có nghĩa xóa field theo định dạng đó; nếu API nhận JSON Patch, `remove` và `replace` là thao tác riêng. Ứng dụng Java phải dịch **ý định nghiệp vụ** sang operator, không tự suy từ DTO thiếu giá trị thành `$set null`.

### 8.2. Các operator phổ biến

| Operator | Mục đích | Bẫy thường gặp |
| --- | --- | --- |
| `$set` | Thêm field chưa có hoặc đặt giá trị mới | `$set` lên object cha sẽ thay cả object |
| `$unset` | Xóa field | Khác với đặt null; trên vị trí mảng có thể để phần tử null |
| `$inc` | Cộng số nguyên/số theo kiểu được hỗ trợ | Retry ứng dụng hai lần có thể cộng hai lần |
| `$min`/`$max` | Chỉ thay khi giá trị mới nhỏ hơn/lớn hơn theo thứ tự BSON | Phải kiểm tra type, collation và miền số |
| `$setOnInsert` | Đặt field chỉ khi upsert dẫn tới insert | Không dùng để sửa document đã tồn tại |
| `$push` | Thêm phần tử vào array | Retry có thể thêm phần tử trùng |
| `$addToSet` | Thêm phần tử nếu chưa có phần tử bằng theo semantics MongoDB | Không thay thế unique constraint trên toàn document/collection |
| `$pull` | Xóa phần tử mảng khớp điều kiện | Không giống `$unset` ở một vị trí |
| `$currentDate` | Ghi mốc thời gian do server cung cấp | Retry có thể đổi timestamp dù business value không đổi |

**Lệnh cập nhật một document là nguyên tử trên document đó.** Không tự suy ra rằng hai `updateOne` trên hai document khác nhau commit cùng nhau.

### 8.3. Mảng và phần tử lồng nhau

Thao tác theo `index` mảng có thể nhắm sai khi vị trí phần tử thay đổi. Nếu mỗi phần tử có ID riêng, cân nhắc `arrayFilters` với `UpdateOptions` và điều kiện chính xác:

```java
import com.mongodb.client.model.UpdateOptions;
import static com.mongodb.client.model.Filters.eq;
import static com.mongodb.client.model.Updates.set;

UpdateOptions options = new UpdateOptions()
    .arrayFilters(List.of(
        new Document("line.id", "line-12")
    ));

customers.updateOne(
    eq("_id", "customer-42"),
    set("lines.$[line].quantity", 3),
    options
);
```

Ví dụ giả định document có mảng `lines` và yêu cầu authorization/tenant filter phải được thêm đầy đủ trong code thật. `arrayFilters` chỉ nhắm phần tử theo điều kiện, không làm mất toàn mảng. Khi nghiệp vụ cần xóa phần tử, `$pull` thường phù hợp hơn `$unset` theo index.

### 8.4. `updateMany` không tự bảo đảm all-or-nothing

```java
UpdateResult result = customers.updateMany(
    Filters.and(
        Filters.eq("tenantId", tenantId),
        Filters.eq("newsletterEnabled", true)
    ),
    Updates.set("marketingSegment", "SUBSCRIBED")
);

long matched = result.getMatchedCount();
long modified = result.getModifiedCount();
```

`updateMany` có thể sửa nhiều document; từng document có phạm vi nguyên tử riêng nhưng **toàn tập không mặc định là một transaction nguyên tử**. Tài liệu/migration phải ghi rõ kết quả từng phần khi gặp lỗi, khả năng retry và cách resume.

Không chạy `updateMany(new Document(), ...)` trên production nếu không phải thao tác quản trị có phạm vi kiểm soát; filter rỗng nghĩa là phù hợp mọi document.

### 8.5. `findOneAndUpdate` khi cần giá trị sau ghi

Trong một số luồng, cần lấy document sau khi update mà tránh một lần đọc riêng biệt:

```java
import com.mongodb.client.model.FindOneAndUpdateOptions;
import com.mongodb.client.model.ReturnDocument;

Document after = customers.findOneAndUpdate(
    Filters.and(
        Filters.eq("_id", "customer-42"),
        Filters.eq("tenantId", tenantId),
        Filters.eq("version", 7L)
    ),
    Updates.combine(
        Updates.set("name", "Mai"),
        Updates.inc("version", 1L)
    ),
    new FindOneAndUpdateOptions()
        .returnDocument(ReturnDocument.AFTER)
);

if (after == null) {
    throw new IllegalStateException("Not found or version conflict");
}
```

Đây là thao tác server riêng, trả document theo tùy chọn; nó **không tự tạo transaction nhiều document**. Với nhiều field lớn, cân nhắc projection để chỉ trả dữ liệu cần thiết.

## 9. UPSERT: cập nhật nếu có, chèn nếu chưa có

`upsert` là một nhánh có chủ đích, không phải default của `updateOne` hay `replaceOne`. Nếu bật sai, một request “sửa đơn hàng đã tồn tại” có thể vô tình tạo đơn hàng mới khi filter không khớp vì `version` cũ hoặc `tenantId` sai.

### 9.1. Ví dụ an toàn hơn cho aggregate có unique key

Giả sử service quản lý cấu hình theo cặp `tenantId + key` và đã tạo unique compound index trên cặp này.

```java
import com.mongodb.client.model.UpdateOptions;
import static com.mongodb.client.model.Filters.*;
import static com.mongodb.client.model.Updates.*;

Bson keyFilter = and(
    eq("tenantId", tenantId),
    eq("key", "timezone")
);

Bson patch = combine(
    set("value", "Asia/Ho_Chi_Minh"),
    setOnInsert("createdBy", "system")
);

UpdateResult result = settingsCollection.updateOne(
    keyFilter,
    patch,
    new UpdateOptions().upsert(true)
);

if (result.getUpsertedId() != null) {
    // Đã insert.
} else if (result.getMatchedCount() == 1) {
    // Document đã tồn tại; nhánh update.
}
```

Với `settingsCollection` là `MongoCollection<Document>`, unique index hạn chế hai request đồng thời tạo hai document có cùng logical key. Tuy vậy, có thể phát sinh duplicate-key race khi concurrent upsert; phải nhận diện loại lỗi và đối soát theo ID/unique key, **không retry mù một update khác**.

### 9.2. Lưu ý về `replaceOne(..., upsert=true)`

Nếu upsert tạo document mới từ replacement, field nào không có trong replacement sẽ không tự xuất hiện chỉ vì filter chứa field đó theo một giả định nghiệp vụ. Nên cung cấp đủ các trường bắt buộc, validate schema và nắm rõ semantics tạo document ở driver/server đang dùng. Với API “chỉ sửa nếu đã có”, không bật upsert.

### 9.3. Upsert không phải “đảm bảo duy nhất” nếu thiếu index

Nếu hai request song song cùng kiểm tra “chưa có record” rồi upsert theo filter không được unique index bảo vệ, có thể tạo hai record logic. **Unique index là ràng buộc dữ liệu**; `upsert(true)` chỉ là hành vi của một câu lệnh, không thay thế ràng buộc.

## 10. DELETE: xóa một, xóa nhiều, hay đánh dấu đã xóa?

### 10.1. Hard delete với filter chặt

```java
import com.mongodb.client.result.DeleteResult;

DeleteResult deleted = customers.deleteOne(
    Filters.and(
        Filters.eq("_id", "customer-42"),
        Filters.eq("tenantId", tenantId),
        Filters.eq("version", 7L)
    )
);

if (deleted.getDeletedCount() == 0) {
    // Không tồn tại, sai tenant hoặc version đã thay đổi.
}
```

`deleteOne` xóa tối đa một document. Nếu filter khớp nhiều record, nó vẫn có thể xóa một record không như người gọi dự kiến. Vì thế API xóa một entity nên dùng filter theo định danh duy nhất và tenant.

`deleteMany` dùng cho batch/quản trị/retention với điều kiện rõ:

```javascript
db.sessions.deleteMany({
  tenantId: "tenant-a",
  expiredAt: { $lt: ISODate("2026-01-01T00:00:00Z") }
});
```

Lệnh trên **không có transaction toàn lô mặc định** và không đảm bảo đã xóa mọi replica/backup ngay tức thì. Với dữ liệu lớn, dùng batch/quy trình retention, đo lượng dữ liệu bị ảnh hưởng và thời gian phục hồi. Không dùng filter `{}` nếu không có phê duyệt và kiểm soát phạm vi.

### 10.2. Soft delete để giữ lịch sử nghiệp vụ

Một số ứng dụng không xóa ngay mà cập nhật `deletedAt` và trạng thái, cho phép khôi phục hoặc audit:

```java
import java.util.Date;

UpdateResult softDeleted = customers.updateOne(
    Filters.and(
        Filters.eq("_id", "customer-42"),
        Filters.eq("tenantId", tenantId),
        Filters.eq("deletedAt", null)
    ),
    Updates.combine(
        Updates.set("deletedAt", new Date()),
        Updates.inc("version", 1L)
    )
);
```

Vì điều kiện `deletedAt: null` khớp cả field thiếu và field null, ví dụ phù hợp khi schema coi cả hai là “chưa xóa”. Nếu cần phân biệt, điều chỉnh filter thành `$exists`/`$type` rõ ràng.

Khi dùng soft delete:

- Mọi query nghiệp vụ phải loại record đã xóa **một cách nhất quán** và không rò dữ liệu giữa tenant.
- Unique index có thể cần **partial unique index** nếu muốn tái sử dụng một giá trị sau soft delete; phải xem kỹ semantics unique khi record cũ còn tồn tại.
- Soft delete vẫn giữ dữ liệu trên disk; không thay thế yêu cầu xóa dữ liệu cá nhân thực tế theo chính sách.
- Khôi phục record phải kiểm tra xung đột unique key và nghiệp vụ, không chỉ `unset("deletedAt")`.

### 10.3. TTL index có phải xóa đúng thời điểm không?

MongoDB TTL index có thể tự xóa document sau thời hạn theo quy tắc của loại field/index. TTL cleanup chạy bất đồng bộ; **không bảo đảm xóa chính xác tại mili-giây hết hạn**. Nếu API bắt buộc từ chối đọc dữ liệu sau thời điểm expiry, phải kiểm tra expiry trong filter/logic, không chỉ dựa vào TTL monitor. Backup và bản sao có retention riêng.

## 11. Kết quả ghi: hiểu matched, modified, deleted và acknowledged

Giá trị trả về của driver chứa thông tin thiết yếu nhưng phải hiểu đúng:

| Kết quả | Ý nghĩa | Không có nghĩa |
| --- | --- | --- |
| `InsertOneResult.getInsertedId` | ID document được yêu cầu insert khi thao tác được xác nhận | API nghiệp vụ đã hoàn tất mọi tác dụng phụ ngoài MongoDB |
| `UpdateResult.getMatchedCount` | Số document khớp filter của operation update/replace | Những document đó chắc chắn có thay đổi nội dung |
| `UpdateResult.getModifiedCount` | Số document thực sự bị sửa theo server | Giá trị 0 có nghĩa document không tồn tại |
| `UpdateResult.getUpsertedId` | Có nhánh upsert tạo document mới | Không cần kiểm tra duplicate key/concurrency |
| `DeleteResult.getDeletedCount` | Số document bị xóa bởi lệnh | Xóa khỏi mọi backup, cache hoặc hệ thống liên quan |
| `wasAcknowledged` | Operation đã có acknowledgement theo write concern | Dữ liệu chắc chắn sống sót qua mọi failure domain |

Ví dụ cập nhật `status` từ `PAID` sang `PAID` có thể match một document nhưng modified bằng 0. Một update có filter `version` sai cũng match bằng 0. Hai tình huống có ý nghĩa nghiệp vụ khác nhau: cần lựa chọn chiến lược đối soát mà không tiết lộ dữ liệu ngoài tenant.

**Write concern và read concern:** `w:1`, `w:majority`, tùy chọn journal, `ReadConcern` và read preference ảnh hưởng xác nhận, độ bền và tính nhìn thấy sau ghi. Không suy ra rằng một lệnh thành công theo write concern này sẽ được đọc ngay từ bất cứ replica nào theo mọi cấu hình.

## 12. Concurrency: điều kiện và version thay cho read-modify-write mù

### 12.1. Lost update là gì?

```text
T0: name=Lan, loyaltyPoints=350, version=7
A đọc document (version=7)
B đọc document (version=7)
B cập nhật loyaltyPoints=400, version=8
A replace document từ snapshot cũ chỉ đổi name=Mai
Kết quả: loyaltyPoints trở lại 350 nếu A không kiểm tra version
```

Hai cách tránh lỗi:

1. **Cập nhật đúng field** bằng `$set("name", "Mai")`; không cần ghi lại `loyaltyPoints`.
2. Khi toàn bộ aggregate phải thay cùng nhau, sử dụng **optimistic concurrency**: filter chứa `version` và tăng version trong một update/replace nguyên tử.

### 12.2. Update có filter version

```java
Bson selector = Filters.and(
    Filters.eq("_id", "customer-42"),
    Filters.eq("tenantId", tenantId),
    Filters.eq("version", expectedVersion)
);

UpdateResult result = customers.updateOne(
    selector,
    Updates.combine(
        Updates.set("name", requestedName),
        Updates.inc("version", 1L)
    )
);

if (result.getMatchedCount() != 1) {
    throw new ConflictOrNotFoundException();
}
```

`ConflictOrNotFoundException` là exception của ứng dụng minh họa. Để trả `404` hay `409`, có thể tra lại trong phạm vi tenant và trạng thái quyền, nhưng kết quả cũng có thể thay đổi sau lần tra vì concurrency. **Tất cả writer của aggregate phải tuân thủ quy ước version**; một writer dùng update không tăng version sẽ làm giảm hiệu lực của CAS.

### 12.3. Cập nhật điều kiện trong một document

Giả sử inventory còn 1 sản phẩm, cần bảo đảm không âm:

```java
UpdateResult reserved = inventory.updateOne(
    Filters.and(
        Filters.eq("_id", sku),
        Filters.gte("available", quantity)
    ),
    Updates.combine(
        Updates.inc("available", -quantity),
        Updates.inc("reserved", quantity)
    )
);

boolean success = reserved.getModifiedCount() == 1;
```

Điều kiện và hai phép tăng/giảm được thực hiện như một update trên **một document**, tránh việc hai Java thread cùng đọc tồn kho rồi tính độc lập. Cần validate `quantity > 0`, kiểu số, overflow và thiết kế idempotency nếu retry sau timeout.

### 12.4. Transaction khi phải thay nhiều document

Một `updateOne` inventory rồi `insertOne` order ở collection khác **không tự** là một commit. Nếu cần cả hai cùng thành công hoặc abort, MongoDB hỗ trợ multi-document transactions trên deployment phù hợp. Java dùng `ClientSession` và transaction API, tính tới write concern, callback có thể retry và chi phí lock/transaction.

Không thực hiện payment, gửi email hay cập nhật Redis trong callback transaction MongoDB có thể được chạy lại. Khi cần phát event, nên ghi outbox trong cùng transaction rồi xử lý sau commit bằng worker idempotent. Nếu nghiệp vụ có thể gộp bất biến trong một document hợp lý, atomicity trên một document thường đơn giản hơn transaction đa document.

## 13. Retry, duplicate key và timeout sau gửi lệnh

### 13.1. Ba loại tình huống cần tách

- **Lỗi rõ ràng trước khi ghi:** Validation fail, sai schema hoặc bị từ chối do quyền. Không nên tự retry.
- **Duplicate key:** Có record vi phạm `_id`/unique index. Với idempotency key, đối soát record hiện tại và fingerprint, không mặc định duplicate là thành công.
- **Timeout hoặc mất kết nối sau khi lệnh đã gửi:** Server có thể đã commit và chỉ mất phản hồi; **outcome chưa rõ**, nhất là khi có failover.

Retryable writes của MongoDB hỗ trợ một tập thao tác và topology phù hợp, nhưng ứng dụng **không được coi driver retry là cơ chế chống trùng cho toàn API**. Một lần POST mới với ID mới có thể tạo đơn khác, dù mỗi `insertOne` được driver retry theo đúng semantics.

### 13.2. ID ổn định và đối soát

```java
String operationId = request.operationId();  // Không đổi qua retries.
Document order = new Document("_id", operationId)
    .append("tenantId", tenantId)
    .append("payloadHash", request.payloadHash())
    .append("state", "PENDING");

try {
    orders.insertOne(order);
} catch (com.mongodb.MongoException uncertain) {
    Document existing = orders.find(
        Filters.and(
            Filters.eq("_id", operationId),
            Filters.eq("tenantId", tenantId)
        )
    ).first();

    if (existing != null &&
        request.payloadHash().equals(existing.getString("payloadHash"))) {
        // Đối soát thấy operation cùng ID/payload.
        return;
    }
    // Không thấy không chứng minh lệnh trước chắc chắn chưa commit.
    throw uncertain;
}
```

Ví dụ này minh họa một bước đối soát đơn giản: trong production cần xử lý riêng duplicate-với-payload-khác, lỗi tra cứu, read concern phù hợp, trạng thái đang xử lý và cách trả `PENDING/UNKNOWN`. Tránh retry `$inc`/`$push` hoặc gửi event không idempotent chỉ vì nhận timeout.

## 14. Chỉ mục, kế hoạch thực thi và chi phí CRUD

MongoDB có thể phục vụ truy vấn nhanh khi filter/sort khớp index:

```javascript
db.orders.createIndex({
  tenantId: 1,
  status: 1,
  createdAt: -1,
  _id: -1
});

db.orders.find({
  tenantId: "tenant-a",
  status: "PAID"
})
.sort({ createdAt: -1, _id: -1 })
.limit(20)
.explain("executionStats");
```

Quan sát `winningPlan`, stage index/collection scan, `nReturned`, `totalKeysExamined`, `totalDocsExamined`, sort/spill và shard targeting (nếu sharded). Một index có thể tồn tại nhưng không được dùng; thêm nhiều index làm tăng chi phí insert/update/delete, bộ nhớ/đĩa và vận hành.

Với filter `tenantId + _id`, index mặc định trên `_id` có thể tìm đúng document rất hiệu quả rồi kiểm tra tenant; không phải lúc nào cũng cần một compound index bổ sung cho mọi operation. Chọn index theo workload và `explain` thực tế, không theo danh sách operator.

### 14.1. CRUD khác nhau về rủi ro hiệu năng

| Nhóm | Câu hỏi hiệu năng | Điều cần đo |
| --- | --- | --- |
| Insert | Bao nhiêu index cần được cập nhật? Có hot shard/key không? | Insert latency, duplicate rate, write throughput |
| Find | Index có giảm scan/sort? Payload có lớn? | examined/returned, p95/p99, bytes, pagination |
| Replace | Toàn document bị ghi lại có làm tăng chi phí? | Update latency, document size, index changes |
| Update | Operator có chạm các field indexed hoặc mảng lớn? | Write amplification, contention, conflicts |
| Delete | Xóa hàng loạt có ảnh hưởng index/replication và workload? | Deleted count, disk/latency, batch time |

Một truy vấn chính xác về logic nhưng có full collection scan trên production vẫn có thể gây sự cố. Ngược lại, tối ưu bằng cách bỏ `tenantId` hoặc đọc từ replica không đúng hợp đồng nhất quán là **sai tính đúng đắn**, không phải tối ưu thành công.

## 15. Ví dụ Repository Java: phân biệt rõ từng hành động

Đoạn code dưới đây minh họa giao diện domain gọn, trong đó mọi thao tác dùng `tenantId` và ID ổn định. Các biến kết nối được inject từ bootstrap; code cố tình trả kết quả rõ ràng để caller xử lý xung đột.

```java
import com.mongodb.client.MongoCollection;
import com.mongodb.client.result.DeleteResult;
import com.mongodb.client.result.UpdateResult;
import com.mongodb.client.model.Filters;
import com.mongodb.client.model.Updates;
import org.bson.Document;
import org.bson.conversions.Bson;

import java.util.Optional;

final class CustomerRepository {
    private final MongoCollection<Document> collection;

    CustomerRepository(MongoCollection<Document> collection) {
        this.collection = collection;
    }

    void insert(String tenantId, String id, String name) {
        Document data = new Document("_id", id)
            .append("tenantId", tenantId)
            .append("name", name)
            .append("version", 1L);
        collection.insertOne(data); // Duplicate _id -> lỗi, không upsert.
    }

    Optional<Document> find(String tenantId, String id) {
        Bson filter = Filters.and(
            Filters.eq("_id", id),
            Filters.eq("tenantId", tenantId)
        );
        return Optional.ofNullable(collection.find(filter).first());
    }

    boolean changeName(
        String tenantId, String id, String name, long version
    ) {
        Bson filter = Filters.and(
            Filters.eq("_id", id),
            Filters.eq("tenantId", tenantId),
            Filters.eq("version", version)
        );
        UpdateResult result = collection.updateOne(
            filter,
            Updates.combine(
                Updates.set("name", name),
                Updates.inc("version", 1L)
            )
        );
        return result.getMatchedCount() == 1;
    }

    boolean deleteIfVersion(
        String tenantId, String id, long version
    ) {
        DeleteResult result = collection.deleteOne(
            Filters.and(
                Filters.eq("_id", id),
                Filters.eq("tenantId", tenantId),
                Filters.eq("version", version)
            )
        );
        return result.getDeletedCount() == 1;
    }
}
```

Đoạn này **không** là dịch vụ hoàn chỉnh: chưa có validation, authorization bên ngoài repository, contract exception, logging, retry, read/write concern, audit hay lifecycle client. Khi `changeName` trả false, caller không được mù quáng gọi lại với version mới nếu người dùng chưa chấp nhận ghi đè thay đổi đồng thời.

### 15.1. Không tin payload làm tên field/operator

Không chuyển JSON do client gửi thẳng thành một document chứa toán tử cập nhật:

```text
Không an toàn:
  updateOne(filter, requestBodyFromUntrustedClient)

An toàn hơn:
  Parse DTO / JSON Patch
  -> whitelist field/path và quyền
  -> validate giá trị, kiểu, miền
  -> build Updates.set/Updates.unset theo lệnh nghiệp vụ
  -> filter theo tenant + _id + expectedVersion
```

Cần ngăn mass assignment vào `role`, `balance`, `tenantId` hoặc `version`. Khi xây filter từ input, tránh cho client tự chèn các operator như `$ne` hoặc `$gt` thay cho giá trị string mong đợi. Driver giúp encode dữ liệu nhưng không tự quyết định authorization.

## 16. Bảng xử lý lỗi và lựa chọn phản hồi API

| Tình huống | Dấu hiệu | Cách xử lý |
| --- | --- | --- |
| Insert trùng `_id`/unique field | Duplicate key server code `11000` | Đối soát theo key/payload; trả 409 hoặc kết quả idempotent |
| Find không có bản ghi | `first() == null` | Trả 404 theo quyền hiển thị; không suy từ timeout ghi trước |
| Update/replace không match | `matchedCount == 0` | Kiểm tra không tồn tại/sai tenant/version conflict, không tự upsert |
| Update match nhưng không đổi | `matchedCount > 0`, `modifiedCount == 0` | Có thể giá trị đã giống; đánh giá theo hợp đồng |
| Delete không xóa | `deletedCount == 0` | Xác định delete idempotent hay trả 404/409 theo contract |
| Sai kiểu BSON | Codec/schema/driver mapping error | Kiểm tra serializer và dữ liệu cũ, không retry vô hạn |
| Unauthorized/authentication error | Server/driver báo thiếu quyền | Kiểm tra credential/role, không tăng quyền tự động |
| Network/selection timeout | Không thể tới node hoặc mất ACK | Phân loại transient/unknown outcome; retry có điều kiện |
| Write concern timeout | Điều kiện ACK chưa đáp ứng | Không đồng nhất với “server chắc chắn chưa ghi” |
| Upsert race | Duplicate key khi nhiều request cùng chèn logic key | Unique constraint + đối soát/retry có kiểm soát |
| Too many requests / pool exhaustion | Độ trễ chờ connection tăng | Giới hạn tải, chỉnh pool và query, tránh retry storm |

Một API có thể trả `201` cho insert mới, `200` hoặc `204` cho update, `404` cho record không tồn tại, `409`/`412` cho xung đột và `503` cho outage. Tuy nhiên, **HTTP status không phải bằng chứng commit**; với timeout chưa rõ phải có operation ID và cách đối soát.

## 17. Kiểm thử ngữ nghĩa CRUD

Để chứng minh rằng code thật sự thực hiện điều đã định, cần test cả **field thay đổi** lẫn **field không được phép thay đổi**.

| Test case | Thiết lập và thao tác | Kết quả kỳ vọng |
| --- | --- | --- |
| Insert mới | `_id` chưa có, dữ liệu hợp lệ | Thêm đúng một document |
| Insert trùng ID | Gửi cùng `_id` hai lần | Gặp duplicate; không tạo bản ghi thứ hai |
| Find theo tenant | Cùng logic ID với tenant khác theo schema phù hợp | Không đọc được dữ liệu ngoài tenant |
| Find với projection | Document có email nhạy cảm, API chỉ cần name | Email không được trả ở DTO/response |
| Find thiếu vs null | Một document không có field, một có BSON null | Filter và mapping phân biệt đúng |
| Sort/paging | Nhiều document trùng `createdAt` | Sort có `_id` tie-breaker ổn định |
| Replace có chủ đích | Có snapshot đầy đủ và expectedVersion | Bản ghi mới đúng toàn bộ schema |
| Replace thiếu field | Replacement không có `email` | Test chỉ ra `email` bị xóa — cảnh báo hành vi |
| Update nested field | Chỉ sửa `profile.city` | `profile.avatarUrl` và field khác còn nguyên |
| `$unset` và `$set null` | Xóa avatar theo hai cách | Kết quả tồn tại của field khác nhau |
| Update không match | Sai version | `matchedCount=0`, không ghi đè |
| UpdateMany | 100 bản ghi cùng filter | Chỉ các bản ghi đúng tenant bị sửa; thống kê đầy đủ |
| Upsert mới/cũ | Cùng unique key | Lần đầu insert; lần sau update; không nhân đôi |
| DeleteOne | Chọn duy nhất ID/tenant | Chỉ một document bị xóa |
| Soft delete | Đặt `deletedAt` | Đọc mặc định không trả record, không mất field khác |
| DeleteMany | Filter retention theo tenant/time | Không xóa ngoài phạm vi; có kiểm chứng số lượng |
| Concurrent update | Hai caller cùng expectedVersion | Tối đa một bản cập nhật match theo version |
| Timeout sau insert | Lệnh đã commit, response bị chặn | Retry cùng ID không tạo document mới |
| Timeout sau `$inc` | Lệnh đã cộng, response bị chặn | Có idempotency/ledger ngăn cộng hai lần |
| Transaction hai document | Tạo order và trừ tồn rồi gây lỗi trước commit | Không còn trạng thái ghi nửa chừng |
| Query performance | Dataset lớn, có/sai index | `explain` và p95/p99 cho bằng chứng đúng |

### 17.1. Test lost update bằng hai luồng

```text
Given: customer version=7, name=Lan
When:
  A đọc version=7
  B đọc version=7
  A updateOne({id,tenant,version:7}, {$set: {name:"Mai"}, $inc:{version:1}})
  B updateOne({id,tenant,version:7}, {$set: {name:"Hoa"}, $inc:{version:1}})
Then:
  matchedCount(A) + matchedCount(B) == 1
  final.version == 8
  final.name thuộc {Mai, Hoa}, không bị cập nhật lần hai từ version cũ
```

Lặp trên môi trường có hai Java threads/processes và concurrency thực tế. Với transaction nhiều document, kiểm tra abort khi bước thứ hai lỗi; không nhầm việc “lệnh return không ném exception” với hiệu ứng cuối cùng của cả workflow.

## 18. Bài tập thực hành

**Bối cảnh:** Xây dựng API Java quản lý đơn hàng MongoDB cho nhiều tenant. Document:

```json
{
  "_id": "ord-104",
  "tenantId": "tenant-a",
  "customerId": "customer-42",
  "status": "PENDING",
  "amountMinor": 1999,
  "currency": "USD",
  "shipping": {
    "city": "Hà Nội",
    "addressLine": "Số 10"
  },
  "items": [
    { "lineId": "l-1", "sku": "S-42", "quantity": 1 }
  ],
  "version": 3
}
```

### Bài tập A — Viết năm nhóm CRUD

1. **Insert:** Tạo đơn mới với `_id` ổn định và `tenantId` từ authentication; chặn trùng `orderId`.
2. **Find:** Lấy 20 đơn `PAID` mới nhất, chỉ trả các field cần hiển thị, sort có tie-breaker và index phù hợp.
3. **Replace:** Xây chức năng thay toàn bộ địa chỉ giao hàng *chỉ khi* API thật sự có full representation; giải thích vì sao không nên `replaceOne` với payload chỉ có `shipping.city`.
4. **Update:** Chỉ sửa `shipping.city` và tăng `version` theo CAS; chứng minh `shipping.addressLine` không bị mất.
5. **Delete:** Thiết kế soft delete đơn và chỉ hard delete sau retention/điều kiện pháp lý, có filter tenant/ID/version.

### Bài tập B — Chọn operator chính xác

Với mỗi yêu cầu, chọn `$set`, `$unset`, `$inc`, `$push`, `$pull`, `replaceOne` hay transaction và nêu lý do:

- Thay thành phố nhưng giữ số nhà.
- Xóa thông tin ghi chú tùy chọn.
- Thêm một sản phẩm vào mảng đơn hàng.
- Xóa một line item theo `lineId`.
- Tăng số lượt truy cập có thể nhận retry.
- Đổi trạng thái đơn từ `PENDING` sang `CONFIRMED` với điều kiện trạng thái trước.
- Tạo đơn cùng lúc trừ tồn kho lưu ở document khác.

### Bài tập C — Kiểm tra sự cố và dữ liệu trùng

Cho hai request cùng cố xác nhận `ord-104` ở `version=3`, tiếp theo chặn response của request thành công và cho client retry. Thiết kế version, operation ID, transaction/idempotency và đối soát sao cho không có hai lần xác nhận hoặc hai lần trừ tồn. Ghi rõ trạng thái nào là **commit chắc chắn**, **xung đột** và **chưa xác định**.

### Bài tập D — Đánh giá truy vấn và thao tác hàng loạt

Tạo dataset staging có tenant lớn và nhỏ; đo `find` có `tenantId + status + createdAt`, cập nhật 100.000 document bằng `updateMany` và xóa theo retention. Ghi `nReturned`, `docsExamined`, update matched/modified count, p95/p99, chi phí index và khả năng resume nếu bulk job gặp lỗi.

## 19. Checklist trước khi đưa CRUD vào production

- [ ] Mỗi thao tác xác định **rõ document**, tenant, field và kết quả nghiệp vụ mong muốn.
- [ ] Insert có ID/unique index phù hợp và chính sách duplicate/idempotency khi retry.
- [ ] Find có filter theo quyền, projection tối thiểu, sort ổn định, limit/page và index được đo.
- [ ] Phân biệt chính xác `replaceOne` (thay toàn document) với `updateOne` (toán tử trên field).
- [ ] Update nested field dùng dotted path khi không muốn thay cả object cha.
- [ ] Không nhầm BSON null, field missing và `$unset`.
- [ ] Không dùng `updateMany`, `deleteMany` hoặc filter rỗng ngoài phạm vi có kiểm soát.
- [ ] Upsert chỉ bật khi nghiệp vụ cho phép tạo mới; có unique key tránh concurrent duplicate.
- [ ] Đồng thời có version/CAS/điều kiện hoặc transaction khi cần.
- [ ] Kết quả được xét bằng matched/modified/deleted/upserted và write acknowledgement đúng ý nghĩa.
- [ ] Soft delete, hard delete, TTL, cache, backup và audit có chính sách riêng.
- [ ] Không để client cung cấp trực tiếp toán tử update, tên field nhạy cảm hoặc tenant ID.
- [ ] Không coi timeout sau gửi là chắc chắn chưa ghi; giữ operation ID để đối soát.
- [ ] Có test mất field, lost update, duplicate, lỗi bulk, failover và tác động tới hiệu năng.
- [ ] Driver client/pool, cursor/session và timeout được quản lý theo vòng đời ứng dụng.

**Tiêu chí hoàn thành:** Khi thấy một lệnh `insert`, `find`, `replace`, `update` hay `delete`, bạn phải trả lời được **(1)** thao tác nhắm đến document nào, **(2)** field nào được giữ/thay/xóa, **(3)** điều kiện nào ngăn xung đột hoặc ghi sai tenant, **(4)** kết quả trả về thực sự chứng minh điều gì, và **(5)** retry hoặc thao tác hàng loạt có thể để lại trạng thái nào. Nắm được năm điểm này mới có thể xây tầng MongoDB Java an toàn và làm nền tảng để so sánh với Redis, Cassandra, Neo4j.

