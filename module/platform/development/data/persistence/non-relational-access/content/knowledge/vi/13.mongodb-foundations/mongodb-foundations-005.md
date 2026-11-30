# Trường thiếu, null, ObjectId và kiểu số trong BSON

## 1. Vấn đề thực tế: MongoDB không phải JSON thuần

Trong ứng dụng Java, dữ liệu MongoDB thường được truyền qua `Document`, POJO, DTO REST và JSON. Sự gần gũi giữa document và JSON giúp làm việc nhanh, nhưng dễ che khuất các khác biệt mang ý nghĩa nghiệp vụ:

- Trường `discount` **không tồn tại** khác trường `discount: null`.
- `_id` có kiểu BSON **ObjectId** khác `_id` chứa **String**, dù hai giá trị có cùng chữ số hex.
- `100` có thể được lưu bằng **Int32**, **Int64**, **Double** hoặc **Decimal128**; Java không nên mặc định chúng là cùng kiểu.
- Giá tiền `19.95` tính bằng số thập phân chính xác khác với một `double` nhị phân gần bằng 19.95.
- JSON từ API có thể chuyển đổi kiểu khác với BSON thật trong kho.

Ví dụ hai tài liệu có hình thức gần giống:

```javascript
// Document A: hoàn toàn không có field age.
{ _id: ObjectId("65c000000000000000000001"), name: "Lan" }

// Document B: field age hiện diện nhưng có BSON Null.
{ _id: ObjectId("65c000000000000000000002"), name: "Minh", age: null }
```

Nếu ứng dụng Java viết `doc.get("age") == null`, cả hai trường hợp đều có thể cho cùng kết quả. Nhưng với một yêu cầu **PATCH**, “không truyền tuổi” có thể nghĩa là **giữ nguyên**, còn “tuổi = null” có thể nghĩa là **xóa giá trị đã nhập**.

Bài thuộc chương **MongoDB căn bản** của module `DATA_PERSISTENCE_NON_RELATIONAL_ACCESS`. Ngoài MongoDB, module còn khảo sát cách Java truy cập Redis, Cassandra và Neo4j; hiểu đúng kiểu BSON là điều kiện quan trọng để **không mất thông tin khi biểu diễn hoặc chuyển dữ liệu giữa các kho**.

Mục tiêu sau bài:

1. Phân biệt trường thiếu, `null` và giá trị hợp lệ ở cả truy vấn, cập nhật và Java mapper.
2. Hiểu `ObjectId`, biểu diễn JSON mở rộng, cách parse và kiểm tra kiểu ID.
3. So sánh BSON `Int32`, `Int64`, `Double`, `Decimal128` và giới hạn tương ứng.
4. Dùng Java Sync Driver để đọc/ghi có kiểm soát, tránh cast sai và precision loss.
5. Thiết kế chỉ mục, schema validation, migration và kiểm thử round-trip cho dữ liệu không đồng nhất.

## 2. Mô hình BSON và vai trò của Extended JSON

**BSON (Binary JSON)** là định dạng nhị phân dùng để biểu diễn tài liệu MongoDB, có tập kiểu rộng hơn JSON thông thường. JSON chuẩn chỉ có một kiểu number khái quát, còn BSON phân biệt nhiều kiểu số; JSON cũng không có kiểu `ObjectId` nguyên thủy.

Ví dụ một document có các kiểu riêng:

```javascript
{
  _id: ObjectId("65c000000000000000000010"),
  sku: "P-101",
  inventory: NumberInt(25),
  totalVisits: NumberLong("9007199254740993"),
  rating: 4.5,
  price: NumberDecimal("19.95"),
  archivedAt: null
}
```

Đây là cú pháp hiển thị minh họa theo `mongosh`, **không phải JSON chuẩn** dùng nguyên văn qua một REST API.

Khi cần ghi thông tin kiểu trong JSON, MongoDB có **Extended JSON**. Dạng *canonical* có thể trông như sau:

```json
{
  "_id": { "$oid": "65c000000000000000000010" },
  "inventory": { "$numberInt": "25" },
  "totalVisits": { "$numberLong": "9007199254740993" },
  "rating": { "$numberDouble": "4.5" },
  "price": { "$numberDecimal": "19.95" },
  "archivedAt": null
}
```

Các wrapper `$oid`, `$numberLong` và `$numberDecimal` mô tả kiểu BSON khi diễn đạt dưới Extended JSON; chúng **không có nghĩa** MongoDB lưu nguyên các object wrapper đó làm document lồng trong mọi trường hợp.

### 2.1. JSON thường dễ làm mất dấu vết kiểu

Giả sử API trả:

```json
{
  "inventory": 25,
  "totalVisits": 9007199254740993,
  "price": 19.95
}
```

Bộ phân tích JSON ở các ngôn ngữ khác nhau có thể coi các number là các kiểu khác nhau. Đặc biệt, JavaScript Number không biểu diễn chính xác mọi số nguyên vượt **2^53 − 1**; vì vậy `9007199254740993` có nguy cơ bị làm tròn khi đi qua client JavaScript thông thường.

Với giá tiền hoặc số nguyên rất lớn, REST API thường cần **contract chủ động**, ví dụ `price.amount` là chuỗi thập phân và `totalVisits` là chuỗi nếu consumer không hỗ trợ Int64 chính xác. Không giả định JSON API và BSON có kiểu tương đương 1–1.

### 2.2. Hợp đồng schema quan trọng hơn cách hiển thị

Một giá trị nhìn thấy là `25` trong console chưa đủ để biết nó thực sự là BSON `Int32` hay `Int64`. Một giá trị `null` có thể bị hình thành từ serializer chứ không phải người dùng cố ý gửi null.

Cần xác định **schema dữ liệu thực** và cách serializer của từng tầng hoạt động; không suy đoán chỉ từ cách một UI in ra dữ liệu.

## 3. Ba trạng thái trường: MISSING, NULL và VALUE

Với một field tùy chọn, có ba trạng thái có ý nghĩa:

| Trạng thái | Ví dụ | Ý nghĩa có thể dùng trong domain |
| --- | --- | --- |
| **MISSING** | `{ name: "Lan" }` | Chưa biết, chưa từng được ghi, hoặc không áp dụng |
| **NULL** | `{ name: "Lan", age: null }` | Có field nhưng giá trị rỗng rõ ràng, hoặc đã được xóa logic |
| **VALUE** | `{ name: "Lan", age: 26 }` | Có giá trị đã lưu và có thể kiểm tra |

Không có một ý nghĩa nghiệp vụ duy nhất cho `null`. Hệ thống phải ghi rõ:

- Trường thiếu có nghĩa “chưa nhập” hay “dùng mặc định”?
- `null` có nghĩa “chưa biết”, “người dùng chủ động xóa”, hay “không áp dụng”?
- Có được phép lưu cả missing và null trong cùng collection không?
- Một API cập nhật từng phần cần phân biệt “bỏ qua field” với “set field thành null” như thế nào?

Trong nhiều hệ, **quy định chỉ một trong hai cách biểu diễn “không có giá trị”** sẽ đơn giản hơn. Nhưng khi dữ liệu cũ đã trộn lẫn missing và null, chuyển đổi phải có kế hoạch; không được âm thầm thay ý nghĩa.

### 3.1. Vì sao Java `Optional` chưa đủ cho PATCH?

`Optional<T>` thường diễn đạt có/không có giá trị, không tự biểu diễn được đồng thời:

1. Field **không có trong payload PATCH**.
2. Field có trong payload với `null`.
3. Field có trong payload với một giá trị cụ thể.

Nếu một serializer biến cả hai trường hợp đầu thành `Optional.empty()`, application service có thể không biết nên giữ nguyên hay xóa giá trị.

Một kiểu ba trạng thái có thể tường minh hơn:

```java
public sealed interface FieldPatch<T>
    permits Keep, Clear, SetValue {
}

public record Keep<T>() implements FieldPatch<T> {
}

public record Clear<T>() implements FieldPatch<T> {
}

public record SetValue<T>(T value) implements FieldPatch<T> {
    public SetValue {
        Objects.requireNonNull(value, "value");
    }
}
```

Tầng HTTP có trách nhiệm parse payload thành ba trạng thái đúng theo contract của API. Domain quyết định việc xóa có hợp lệ không; MongoDB adapter chuyển thành `$set` hoặc `$unset`.

## 4. Truy vấn MongoDB: `null` thường khớp cả field thiếu

Câu truy vấn:

```javascript
db.customers.find({ middleName: null })
```

trong MongoDB thường khớp tài liệu mà `middleName` là BSON `null` **hoặc field không tồn tại**.

Vì thế:

> Không dùng `{ field: null }` để kết luận tài liệu chắc chắn chứa một field có BSON Null.

Ví dụ dữ liệu:

```javascript
db.customers.insertMany([
  { _id: "C-1", name: "Lan" },
  { _id: "C-2", name: "Minh", middleName: null },
  { _id: "C-3", name: "Thảo", middleName: "Ngọc" }
])
```

Các kiểu truy vấn:

| Truy vấn | Kết quả minh họa | Ý nghĩa |
| --- | --- | --- |
| `{ middleName: null }` | C-1, C-2 | Field null **hoặc thiếu** |
| `{ middleName: { $exists: false } }` | C-1 | Chỉ field thiếu |
| `{ middleName: { $exists: true } }` | C-2, C-3 | Field hiện diện, kể cả null |
| `{ middleName: { $type: "null" } }` | C-2 | Field có kiểu BSON Null |
| `{ middleName: { $ne: null } }` | C-3 | Giá trị hiện diện và không null trong mô hình field scalar phù hợp |

Cần nhớ các field **array** có quy tắc truy vấn phần tử có thể làm thay đổi cách hiểu `$type` và so sánh: ví dụ một mảng chứa `null` có thể khớp predicate liên quan null. Bảng trên giả định `middleName` là **scalar** hoặc thiếu; không dùng nguyên xi cho dữ liệu đa kiểu chưa được kiểm tra.

### 4.1. Kiểm tra chính xác chỉ trường có BSON Null

```javascript
db.customers.find({
  middleName: { $type: 10 }
})
```

Trong BSON, mã type **10** tương ứng Null. Có thể dùng tên type `"null"` để mã dễ đọc hơn:

```javascript
db.customers.find({
  middleName: { $type: "null" }
})
```

### 4.2. Kiểm tra field tồn tại khác field có giá trị

```javascript
// Gồm cả middleName: null.
db.customers.find({
  middleName: { $exists: true }
})

// Chỉ các document không có field middleName.
db.customers.find({
  middleName: { $exists: false }
})
```

Nếu business rule yêu cầu tên đệm là chuỗi không rỗng, `$exists: true` không đủ: field có thể là null, số, chuỗi rỗng, mảng, hoặc giá trị dữ liệu bẩn. Cần schema validation tại boundary và có thể thêm type/format check ở đường truy vấn thích hợp.

### 4.3. Tránh nhầm với SQL NULL

Trong SQL, `column = NULL` không phải cách kiểm tra null; dùng `IS NULL`. MongoDB dùng một quy tắc query riêng: `field: null` khớp **null hoặc missing**. Vì vậy không thể bê nguyên tư duy SQL sang MongoDB.

## 5. Dùng Java Sync Driver để truy vấn missing và null

MongoDB Java Sync Driver cung cấp `Filters` xây dựng BSON filter thay vì ghép JSON bằng chuỗi:

```java
import com.mongodb.client.MongoCollection;
import com.mongodb.client.model.Filters;
import org.bson.BsonType;
import org.bson.Document;

// MongoCollection<Document> customers đã được khởi tạo.

List<Document> missing = customers.find(
    Filters.exists("middleName", false)
).into(new ArrayList<>());

List<Document> present = customers.find(
    Filters.exists("middleName", true)
).into(new ArrayList<>());

List<Document> explicitNull = customers.find(
    Filters.type("middleName", BsonType.NULL)
).into(new ArrayList<>());

List<Document> nullOrMissing = customers.find(
    Filters.eq("middleName", null)
).into(new ArrayList<>());
```

Điểm cần ghi nhớ:

- `Filters.eq("middleName", null)` **không** phân biệt MISSING với NULL.
- `Filters.exists("middleName", true)` chỉ xác nhận field tồn tại, **không** xác nhận nó khác null.
- `Filters.type("middleName", BsonType.NULL)` phù hợp với scalar field được quy định rõ; cần xét array nếu schema cho phép.
- Đừng cho phép raw field name do client gửi đi vào filter không kiểm soát; danh sách field truy vấn cần được giới hạn theo API và index.

### 5.1. Đếm dữ liệu legacy theo ba nhóm

Có thể đánh giá một collection bằng các truy vấn:

```javascript
const missing = db.customers.countDocuments({
  middleName: { $exists: false }
});

const explicitNull = db.customers.countDocuments({
  middleName: { $type: "null" }
});

const nonNullString = db.customers.countDocuments({
  middleName: { $type: "string" }
});
```

Nếu schema cho phép array, object hay number ở field này, tổng của ba nhóm không nhất thiết bằng số document. Với migration, cần phân loại **tất cả kiểu dữ liệu hiện diện**, kể cả giá trị sai quy định.

## 6. `$set: null` khác `$unset`

Hai lệnh cập nhật sau có kết quả BSON khác nhau:

```javascript
// Field vẫn tồn tại, với giá trị null.
db.customers.updateOne(
  { _id: "C-3" },
  { $set: { middleName: null } }
)

// Field middleName bị loại khỏi document.
db.customers.updateOne(
  { _id: "C-3" },
  { $unset: { middleName: "" } }
)
```

Khi gọi `$unset`, giá trị bên phải là placeholder của update operator; mục tiêu là bỏ field, không phải gán chuỗi rỗng.

Trong Java:

```java
customers.updateOne(
    Filters.eq("_id", "C-3"),
    Updates.set("middleName", null)
);

customers.updateOne(
    Filters.eq("_id", "C-3"),
    Updates.unset("middleName")
);
```

Nếu use case “xóa tên đệm” muốn biểu diễn missing, dùng `unset`. Nếu contract muốn để lại field có explicit null, dùng `set(..., null)`. **Không tùy tiện chuyển đổi giữa hai cách** khi audit, đồng bộ hoặc query phân biệt chúng.

### 6.1. PATCH API phải nói rõ ý nghĩa

Ví dụ hợp đồng tùy chỉnh:

```json
{}
```

Nghĩa là không thay đổi `middleName`.

```json
{"middleName": null}
```

Nghĩa là xóa giá trị và chuyển thành missing (nếu API chọn quy ước đó).

```json
{"middleName": "Ngọc"}
```

Nghĩa là cập nhật thành chuỗi “Ngọc”.

Quy tắc đó **do API định nghĩa**, không phải bản thân MongoDB bắt buộc null trong JSON phải map sang `$unset`. Với JSON Merge Patch, JSON Patch và custom PATCH, nghĩa của `null`/remove có thể khác; ghi chính sách trong API contract và unit test.

### 6.2. Dùng version khi cập nhật đồng thời

```java
UpdateResult updated = customers.updateOne(
    Filters.and(
        Filters.eq("_id", "C-3"),
        Filters.eq("version", expectedVersion)
    ),
    Updates.combine(
        Updates.unset("middleName"),
        Updates.inc("version", 1L)
    )
);
```

Update vẫn nguyên tử trong một document; nếu version không match, không được coi là đã xóa. Trường null/missing có thể thay đổi giữa hai request, nên API cần optimistic locking nếu yêu cầu chống ghi đè.

## 7. Đọc Document trong Java mà không trộn missing với null

`Document` trong driver có API gần `Map<String, Object>`. Câu lệnh:

```java
Object value = doc.get("middleName");
if (value == null) {
    // Có thể field KHÔNG TỒN TẠI hoặc field chứa BSON null.
}
```

không phân biệt hai trạng thái.

Dùng `containsKey` trước:

```java
static FieldPatch<String> readMiddleName(Document doc) {
    if (!doc.containsKey("middleName")) {
        return new Keep<>();
    }

    Object raw = doc.get("middleName");
    if (raw == null) {
        return new Clear<>();
    }

    if (!(raw instanceof String name)) {
        throw new IllegalArgumentException(
            "middleName must be string or null"
        );
    }
    return new SetValue<>(name);
}
```

Hàm này tái sử dụng kiểu ba trạng thái ở phần 3 để mô tả **sự hiện diện** của field khi đọc; tên `Keep`/`Clear` vốn dành cho PATCH, nên trong thiết kế production có thể đặt kiểu miền trung tính hơn như `Absent/ExplicitNull/Present`. Ý chính là không làm mất thông tin hiện diện.

### 7.1. `Document.getString` không phải bộ chuyển đổi tổng quát

```java
String text = doc.getString("middleName");
```

Nếu field chứa một số hoặc object ngoài schema, không nên tin rằng driver sẽ tự đổi thành chuỗi hợp lệ. Các getter typed của `Document` cần dữ liệu đúng kiểu; tùy sai lệch có thể nhận exception như `ClassCastException`.

Với dữ liệu legacy cần kiểm tra, đọc raw `Object` và phân loại trước; **không** bắt mọi lỗi rồi trả null vì như vậy sẽ biến dữ liệu hỏng thành “không nhập”.

### 7.2. BSON document phân biệt explicit null

Với `BsonDocument`, ta có kiểu BSON tường minh:

```java
BsonDocument doc = new BsonDocument();
doc.put("middleName", BsonNull.VALUE);

// Kiểm tra sự hiện diện.
boolean hasField = doc.containsKey("middleName");

// BsonNull là một giá trị BSON, không phải Java null.
BsonValue raw = doc.get("middleName");
boolean isExplicitNull = hasField && raw.isNull();
```

Nếu field thiếu, `doc.get("middleName")` trả `null` Java; nếu field hiện diện là BSON Null, giá trị có `BsonType.NULL`. Dùng `containsKey` hoặc phương pháp tương đương trước khi truy cập kiểu của value.

## 8. ObjectId: định danh BSON khác chuỗi hex

MongoDB sử dụng trường `_id` làm định danh duy nhất của mỗi document trong một collection. `ObjectId` là **một kiểu BSON** thường dùng cho `_id`, nhưng MongoDB **không bắt buộc tất cả `_id` phải là ObjectId**: có thể dùng String, số, UUID/Binary và những kiểu hợp lệ khác theo ràng buộc của MongoDB.

Ví dụ:

```javascript
{ _id: ObjectId("65c000000000000000000001"), name: "A" }
{ _id: "65c000000000000000000001", name: "B" }
```

Hai document trên có `_id` khác kiểu nên là **hai định danh khác nhau**, dù chuỗi hiển thị bằng nhau.

### 8.1. ObjectId có cấu trúc thế nào?

Một ObjectId hiện đại dài **12 byte**, thường hiển thị thành **24 ký tự hexadecimal**:

| Thành phần | Kích thước | Ý nghĩa khái quát |
| --- | ---: | --- |
| Timestamp | 4 byte | Thời gian Unix tính theo giây khi ID được tạo |
| Random value | 5 byte | Giá trị ngẫu nhiên phân biệt tiến trình/máy trong cơ chế tạo ID |
| Counter | 3 byte | Bộ đếm tăng trong tiến trình tạo ID |

Các driver tạo ObjectId theo quy tắc của định dạng; ứng dụng không nên tự cắt chuỗi ID để tạo quyền truy cập, số thứ tự thanh toán hoặc secret.

### 8.2. ObjectId không bảo đảm thứ tự commit toàn cục

ObjectId thường **xấp xỉ sắp xếp theo thời gian tạo** nhờ 4 byte timestamp ở đầu. Nhưng:

- Độ phân giải timestamp chỉ theo **giây**.
- Các tiến trình khác nhau có random/counter khác nhau.
- Đồng hồ các máy có thể lệch.
- ID có thể được sinh **trước khi insert hoặc transaction commit**.
- Client có thể cung cấp ID do mình tạo, không phải ID do server tạo tại thời điểm ghi.

Vì vậy **không dùng thứ tự ObjectId để chứng minh thứ tự giao dịch, causal ordering hoặc sự kiện cuối cùng**. Với nghiệp vụ cần thứ tự/phiên bản, dùng field version, sequence/event ID và cơ chế đồng bộ phù hợp.

### 8.3. ObjectId không phải cơ chế bảo mật

Biết ObjectId của một tài liệu không thay thế xác thực, phân quyền tenant hay kiểm tra chủ sở hữu. Timestamp có thể được suy ra từ ObjectId nên không coi nó là token bí mật khó đoán với ý nghĩa ủy quyền.

## 9. Làm việc với ObjectId trong Java Sync Driver

`org.bson.types.ObjectId` là kiểu Java thường dùng:

```java
import org.bson.types.ObjectId;

ObjectId id = new ObjectId();
String hex = id.toHexString();

if (!ObjectId.isValid(hex)) {
    throw new IllegalArgumentException("Invalid ObjectId");
}

ObjectId restored = new ObjectId(hex);
assert id.equals(restored);
```

Thời gian gần thời điểm ObjectId được tạo có thể xem bằng:

```java
Date approximateCreationTime = id.getDate();
```

`getDate()` khai thác timestamp có trong ID; **không** thay thế `createdAt` do hệ thống chủ động lưu, và cũng không có nghĩa đây là thời gian insert/commit chắc chắn.

### 9.1. Truy vấn theo `_id` phải dùng đúng kiểu

Nếu trong MongoDB `_id` được lưu là ObjectId:

```java
String incomingId = "65c000000000000000000001";

if (!ObjectId.isValid(incomingId)) {
    throw new IllegalArgumentException("Invalid product ID");
}

ObjectId objectId = new ObjectId(incomingId);

Document product = products.find(
    Filters.eq("_id", objectId)
).first();
```

Không viết:

```java
// SAI nếu _id trong DB là ObjectId:
products.find(
    Filters.eq("_id", incomingId)
).first();
```

Truy vấn thứ hai yêu cầu `_id` bằng **String**. Nó không tự chuyển một chuỗi 24 ký tự hex sang BSON ObjectId.

Ngược lại, nếu collection chủ động lưu `_id` là String, **đừng ép** toàn bộ ID đi qua `ObjectId` chỉ vì giao diện trông giống hex. Kiểu ID là **quyết định schema**, phải thống nhất từ lúc ghi tới lúc đọc.

### 9.2. Đọc ID từ Document

```java
ObjectId id = doc.getObjectId("_id");
String publicId = id.toHexString();
```

Đoạn này phù hợp khi schema đã bảo đảm `_id` là ObjectId. Nếu dữ liệu legacy có cả String và ObjectId, `getObjectId` có thể lỗi kiểu.

Mapper kiểm tra rõ:

```java
static String readIdForApi(Document doc) {
    Object raw = doc.get("_id");

    if (raw instanceof ObjectId oid) {
        return oid.toHexString();
    }
    if (raw instanceof String text) {
        return text;
    }
    throw new IllegalArgumentException(
        "Unexpected MongoDB _id type"
    );
}
```

Dùng mapper như vậy **chỉ để giao tiếp với API**, không đồng nghĩa có thể truy vấn ngược lại bằng cách không mang theo thông tin type. Nếu hai ID khác kiểu cùng có chuỗi hiển thị giống nhau, API chỉ trả một chuỗi sẽ tạo nhập nhằng. Thiết kế tốt hơn là **chọn một kiểu ID cho một collection/domain** hoặc dùng ID có prefix/type discriminator rõ.

## 10. ID ở lớp domain, REST và giữa nhiều kho

Một ranh giới adapter có thể dùng kiểu miền riêng:

```java
public record ProductId(String value) {
    public ProductId {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("ProductId is required");
        }
    }
}
```

Cách map phụ thuộc storage schema:

```java
static ObjectId toMongoId(ProductId productId) {
    String raw = productId.value();
    if (!ObjectId.isValid(raw)) {
        throw new IllegalArgumentException(
            "ProductId is not a Mongo ObjectId"
        );
    }
    return new ObjectId(raw);
}
```

Domain không cần import `ObjectId` khi định danh nghiệp vụ độc lập với MongoDB. Một repository MongoDB adapter chịu trách nhiệm chuyển ID, còn API có thể biểu diễn chuỗi.

### 10.1. Không nhân đôi quy tắc ID ở bốn hệ lưu trữ

Ví dụ MongoDB chứa sản phẩm gốc có `_id: ObjectId(...)`, Redis cache có key `product:<hex>`, Neo4j dùng property `productId: "<hex>"` và Cassandra bảng truy cập theo `product_id text`. Những kho thứ cấp có thể lưu **chuỗi đại diện ID** cho thuận tiện, nhưng phải quy định:

- ID của nguồn là loại gì và định dạng chuẩn hóa ra sao?
- Tính phân biệt hoa/thường của chuỗi hex có được chuẩn hóa không?
- Khi nhận event từ nguồn, có bảo toàn type hoặc namespace để tránh collision không?
- Khi người dùng gửi ID không hợp lệ, lỗi là **validation** chứ không phải “not found” hay “database unavailable”.
- Có thể trộn ID do MongoDB sinh và ID do nghiệp vụ sinh trong cùng service không? Nếu có, phân biệt thế nào?

Đây là vấn đề contract end-to-end, không chỉ một dòng `new ObjectId(...)`.

### 10.2. Extended JSON và ObjectId

```json
{
  "_id": { "$oid": "65c000000000000000000001" }
}
```

Đây là biểu diễn Extended JSON của ObjectId, **khác** với REST JSON thông thường:

```json
{
  "id": "65c000000000000000000001"
}
```

REST API không buộc phải lộ cú pháp `$oid`; nên chọn DTO rõ ràng và serialize theo contract dành cho consumer.

## 11. Kiểu số BSON: một con số có nhiều biểu diễn

Các kiểu số BSON phổ biến:

| Kiểu BSON | Java thường gặp khi đọc `Document` | Đặc điểm | Dữ liệu nên dùng |
| --- | --- | --- | --- |
| **Int32** | `Integer` | Số nguyên có dấu 32-bit | Số lượng nhỏ, mã trạng thái số trong miền |
| **Int64** | `Long` | Số nguyên có dấu 64-bit | Bộ đếm, version, số nguyên lớn |
| **Double** | `Double` | Dấu chấm động nhị phân 64-bit | Đo lường/thuật toán chấp nhận sai số |
| **Decimal128** | `Decimal128` | Số thập phân với tối đa 34 chữ số có nghĩa | Tiền tệ, số thập phân yêu cầu chính xác trong miền hỗ trợ |

Ngoài ra BSON có những kiểu khác như Boolean, String, Date, Binary, Array, Embedded Document, ObjectId và Null; không thể đọc mọi trường bằng `Number` hoặc `String`.

### 11.1. Biên miền của Int32 và Int64

`Int32` có miền:

\[
-2^{31} \le x \le 2^{31}-1
\]

`Int64` có miền:

\[
-2^{63} \le x \le 2^{63}-1
\]

Không ép một bộ đếm đang tăng mãi vào `Int32` chỉ vì dữ liệu hiện tại nhỏ. Đồng thời, dùng `Int64` không giải quyết được việc truyền số nguyên lớn qua JSON parser chỉ hỗ trợ 53 bit chính xác.

### 11.2. Double là số nhị phân gần đúng

`double` là IEEE 754 binary floating point. Ví dụ:

```java
double result = 0.1 + 0.2;
System.out.println(result); // 0.30000000000000004
```

Với xếp hạng, xác suất hoặc phép đo dung sai, điều này có thể chấp nhận theo yêu cầu. Với giá tiền, tax amount hoặc số lượng tài chính đòi hỏi chính xác, thường dùng `BigDecimal` và representation BSON phù hợp.

### 11.3. Decimal128 không phải BigDecimal vô hạn

MongoDB `Decimal128` biểu diễn số decimal với **tối đa 34 chữ số có nghĩa** và phạm vi exponent theo chuẩn decimal128. `java.math.BigDecimal` có thể có precision/scale vượt khả năng biểu diễn đó.

Chuyển `BigDecimal` sang `Decimal128` **có thể thất bại** nếu giá trị không nằm trong miền cho phép. Không bắt lỗi rồi chuyển sang `double` để “cứ lưu được”; đó là mất thông tin không được kiểm soát.

Decimal128 cũng có giá trị đặc biệt như NaN/Infinity ở cấp định dạng. Nếu domain chỉ cho phép số hữu hạn, mapper phải xác nhận đúng trước khi chuyển sang `BigDecimal`.

## 12. Ghi các kiểu số từ Java: thể hiện chủ ý ngay tại boundary

Với Java Sync Driver, `Document` có thể nhận các kiểu Java tương ứng:

```java
import org.bson.Document;
import org.bson.types.Decimal128;
import java.math.BigDecimal;

Document product = new Document("_id", new ObjectId())
    .append("sku", "P-101")
    .append("inventory", 25)                    // Integer -> Int32
    .append("totalVisits", 9007199254740993L)   // Long -> Int64
    .append("rating", 4.5d)                    // Double -> Double
    .append("priceAmount",
        new Decimal128(new BigDecimal("19.95"))) // Decimal128
    .append("archivedAt", null);                // BSON Null

products.insertOne(product);
```

Lưu ý: mapping chính xác khi sử dụng `Document` và codec chuẩn; nếu dùng POJO codec hoặc custom registry, cần xác minh codec đang áp dụng.

### 12.1. Đừng dựng BigDecimal từ double

```java
BigDecimal good = new BigDecimal("19.95");
BigDecimal alsoGood = BigDecimal.valueOf(1995, 2);

BigDecimal bad = new BigDecimal(19.95);
// Mang số nhị phân gần đúng từ literal double.
```

`BigDecimal.valueOf(double)` có khác biệt với `new BigDecimal(double)`, nhưng trong nghiệp vụ tiền có đầu vào thập phân chính xác, **ưu tiên chuỗi decimal nguyên thủy** hoặc số nguyên minor units; không cho dữ liệu đi qua double nếu có thể tránh.

### 12.2. Đơn vị của số cũng phải rõ

Các kiểu BSON chỉ nói cách biểu diễn số, **không mô tả đơn vị**. Ví dụ:

```json
{
  "priceAmount": {"$numberDecimal":"19.95"},
  "currency": "USD",
  "weightGrams": {"$numberLong":"2500"}
}
```

`priceAmount` cần `currency` và chính sách scale/rounding; `weightGrams` có đơn vị ngay trong tên field. Không để consumer tự đoán `19.95` là USD, EUR hay VND.

## 13. Đọc số từ `Document`: tránh cast trực tiếp sai kiểu

Một lỗi thường gặp:

```java
Long visits = doc.getLong("totalVisits");
Integer inventory = doc.getInteger("inventory");
```

Hai dòng trên **đúng khi** field thực tế lần lượt được lưu kiểu tương thích `Long` và `Integer`. Nếu dữ liệu cũ lưu `totalVisits` dưới Int32, `doc.getLong("totalVisits")` không có nghĩa driver tự chuyển Int32 thành Long. Sai kiểu có thể gây `ClassCastException`.

### 13.1. Mapper chấp nhận Int32 và Int64 một cách tường minh

Giả sử nghiệp vụ cho phép đọc số nguyên không âm, nằm trong `long`:

```java
static long readNonNegativeLong(Document doc, String field) {
    if (!doc.containsKey(field)) {
        throw new IllegalArgumentException(
            "Missing numeric field: " + field
        );
    }

    Object raw = doc.get(field);
    final long value;

    if (raw instanceof Integer i) {
        value = i.longValue();
    } else if (raw instanceof Long l) {
        value = l;
    } else {
        throw new IllegalArgumentException(
            "Field must be BSON Int32 or Int64: " + field
        );
    }

    if (value < 0) {
        throw new IllegalArgumentException(
            "Negative value not allowed: " + field
        );
    }
    return value;
}
```

Cách này **không** tự nhận Double hoặc Decimal128. Đó là chủ đích: nếu có số 19.9 dưới Double, chuyển `longValue()` sẽ cắt phần thập phân, làm sai giá trị.

Nếu schema cho phép Decimal128 nhưng đòi số nguyên, hãy dùng `BigDecimal.longValueExact()` sau khi kiểm tra `Decimal128` hữu hạn và trong phạm vi, không dùng `longValue()` mất mát.

### 13.2. Có nên dùng `Number.longValue()` cho mọi field?

Không nên mặc định:

```java
Number raw = (Number) doc.get("quantity");
long quantity = raw.longValue(); // Có thể cắt .9 hoặc overflow.
```

Với `Double`, `longValue()` có thể làm tròn theo chuyển đổi Java hoặc bão hòa ở biên, không có cùng nghĩa với “đọc một số nguyên BSON chính xác”. Với `BigDecimal`, `longValue()` cũng không kiểm tra phần lẻ hoặc overflow.

**Kiểm tra loại trước, chuyển đổi bằng API exact khi cần.**

### 13.3. Nếu business yêu cầu chỉ Int64

Một schema quy định `version` luôn là BSON Int64 có thể cố tình **từ chối Int32**, dù giá trị bằng nhau về mặt số học. Điều này hữu ích để phát hiện writer sai quy tắc. Quyết định chấp nhận cả hai kiểu chỉ nên dùng trong **giai đoạn tương thích có kiểm soát**.

## 14. Đọc số qua `BsonDocument`: kiểm tra kiểu trước khi giải mã

`BsonDocument` chứa các giá trị `BsonValue` với type rõ ràng:

```java
BsonDocument bson = new BsonDocument()
    .append("inventory", new BsonInt32(25))
    .append("totalVisits", new BsonInt64(9007199254740993L))
    .append("price", new BsonDecimal128(
        new Decimal128(new BigDecimal("19.95"))
    ));

BsonValue inventory = bson.get("inventory");
if (inventory != null && inventory.isInt32()) {
    int value = inventory.asInt32().getValue();
}

BsonValue visits = bson.get("totalVisits");
if (visits != null && visits.isInt64()) {
    long count = visits.asInt64().getValue();
}

BsonValue price = bson.get("price");
if (price != null && price.isDecimal128()) {
    BigDecimal amount =
        price.asDecimal128().getValue().bigDecimalValue();
}
```

Sử dụng kiểu BSON tường minh có ích khi:

- Xây custom codec.
- Đọc dữ liệu legacy có nhiều kiểu.
- Kiểm tra schema migration và input từ nhiều producer.
- Cần phân biệt BSON Null với Java null và missing.

Đổi lại code dài hơn. Với schema đã chuẩn hóa, POJO/record mapping có thể gọn hơn nhưng vẫn cần validation tại boundary.

## 15. Decimal128 và tiền tệ: chuyển đổi hai chiều đúng cách

Một value object tiền đơn giản:

```java
public record Money(BigDecimal amount, Currency currency) {
    public Money {
        Objects.requireNonNull(amount);
        Objects.requireNonNull(currency);
    }
}
```

Bài này tập trung vào representation. Ở hệ thực tế, `Money` còn cần chính sách scale, sign, rounding và có thể version policy. Không để mapper BSON tự quyết định các quy tắc nghiệp vụ đó.

### 15.1. Mapper sang BSON

```java
static Document toBsonMoney(Money money) {
    return new Document(
        "amount", new Decimal128(money.amount())
    ).append(
        "currency", money.currency().getCurrencyCode()
    );
}

static Money fromBsonMoney(Document stored) {
    if (stored == null) {
        throw new IllegalArgumentException("Missing money document");
    }

    Decimal128 decimal = stored.get("amount", Decimal128.class);
    String currencyCode = stored.getString("currency");

    if (decimal == null || currencyCode == null) {
        throw new IllegalArgumentException("Incomplete money");
    }

    return new Money(
        decimal.bigDecimalValue(),
        Currency.getInstance(currencyCode)
    );
}
```

Mapper giả định `amount` là Decimal128 hữu hạn, phù hợp với `BigDecimal` và `currency` là mã hợp lệ. Khi gặp BSON type khác, NaN/Infinity hoặc giá trị vượt policy nghiệp vụ, phải báo lỗi dữ liệu chứ không trả `Money(0, USD)` làm mặc định.

### 15.2. Chỉ số nguyên minor units có phải luôn tốt hơn Decimal128?

Có thể dùng `priceMinor = 1995L` cho 19.95 USD. Ưu điểm là phép tính nguyên chính xác trong miền `long` và Java dễ biểu diễn. Nhưng:

- Phải lưu `currency`.
- Không phải mọi đồng tiền có hai chữ số lẻ.
- Một số đơn giá hoặc tỷ giá cần precision **cao hơn đơn vị tiền nhỏ nhất**.
- Dữ liệu rất lớn có thể vượt `long`.
- Chuyển chính sách scale sau này đòi schema migration.

Decimal128 và Int64 minor units đều có chỗ dùng. **Đừng chọn Double** chỉ vì dễ JSON serialize khi bài toán đòi số tiền chính xác.

### 15.3. Làm tròn là nghiệp vụ, không phải codec

Ví dụ:

```java
BigDecimal rawTax = new BigDecimal("19.95")
    .multiply(new BigDecimal("0.075")); // 1.49625

BigDecimal roundedTax = rawTax.setScale(
    2, RoundingMode.HALF_EVEN
);
```

Policy HALF_EVEN chỉ là một ví dụ; thuế và tiền tệ cần quy tắc của nghiệp vụ, không áp dụng mặc định cho mọi tình huống. **Không làm tròn âm thầm trong converter** chỉ để nhét một giá trị vào Decimal128.

## 16. Các thao tác số trong MongoDB cần quan tâm type

### 16.1. `$inc` với field thiếu, null hoặc sai kiểu

```javascript
db.products.updateOne(
  { _id: "P-101" },
  { $inc: { totalVisits: NumberLong("1") } }
)
```

`$inc` có hành vi cần nhớ:

- Nếu field **không tồn tại**, có thể tạo field với giá trị increment theo quy tắc operator.
- Nếu field có **null**, không coi null là 0; thao tác có thể báo lỗi.
- Nếu field có giá trị không phải numeric, thao tác báo lỗi.
- Kiểu số và miền sau increment phải được kiểm tra, nhất là khi giá trị gần biên/giữa các kiểu numeric.

Nếu application khởi tạo `totalVisits = null` rồi trông chờ `$inc` hoạt động như trên missing, đó là schema bug.

### 16.2. Dùng `$inc` thay read-modify-write không điều kiện

Không an toàn:

```java
Document p = products.find(Filters.eq("_id", id)).first();
long visits = p.getLong("totalVisits");
products.updateOne(
    Filters.eq("_id", id),
    Updates.set("totalVisits", visits + 1)
);
```

Hai client đọc cùng giá trị rồi ghi có thể làm mất một lần tăng. Với bộ đếm đơn giản, thao tác nguyên tử trên cùng document:

```java
products.updateOne(
    Filters.eq("_id", id),
    Updates.inc("totalVisits", 1L)
);
```

có thể phù hợp hơn. Tuy nhiên, khi client timeout sau gửi, **retry mù** của toàn use case vẫn cần được xem xét theo ngữ nghĩa driver/idempotency; nếu đếm mỗi ý định đúng một lần, cần operation ID hoặc cơ chế riêng.

### 16.3. Kiểu numeric có thể thay đổi theo phép toán

Trong MongoDB, xử lý số và phép toán có quy tắc promotion/overflow theo operator và ngữ cảnh. Không viết code giả định mọi phép cộng trên Int32 mãi mãi trả BSON Int32 hoặc phép tổng hợp luôn về Int64.

Sau aggregation, phải kiểm tra **kiểu kết quả thực tế**. Kết quả query có thể khác kiểu field nguồn do phép toán/hàm thống kê.

## 17. Numeric comparison, `$type` và query matching

Trong nhiều phép so sánh MongoDB, các kiểu **numeric BSON** được xét cùng nhóm cho mục đích so sánh giá trị số. Ví dụ tài liệu Int32 `25` và Int64 `25` có thể được coi là tương đương về giá trị trong một predicate so sánh số.

Điều này **không** có nghĩa Java typed getters có thể cast lẫn nhau.

### 17.1. So sánh giá trị khác kiểm tra kiểu

```javascript
// Tìm theo giá trị numeric:
db.products.find({ inventory: 25 })

// Tìm document có inventory là BSON Int32:
db.products.find({ inventory: { $type: "int" } })

// Tìm document có inventory là BSON Int64:
db.products.find({ inventory: { $type: "long" } })

// Tìm document có inventory là BSON Decimal128:
db.products.find({ inventory: { $type: "decimal" } })
```

`$type` hữu ích để **kiểm kê data drift** và migration. Nó không nên trở thành cách chữa lỗi schema mãi mãi nếu dữ liệu có thể được chuẩn hóa ở writer.

### 17.2. `$type: "number"` là kiểm tra nhóm số

MongoDB hỗ trợ alias type `"number"` cho nhóm kiểu số BSON trong các ngữ cảnh truy vấn phù hợp:

```javascript
db.products.find({
  inventory: { $type: "number" }
})
```

Nó không đồng nghĩa “chỉ integer dương” hay “giá trị có thể chuyển an toàn thành Java long”. Double có phần lẻ, Decimal128 có precision lớn; validator nghiệp vụ vẫn phải kiểm tra range/scale.

### 17.3. Sort, index và precision

Kiểu Double có thể không phân biệt được hai số nguyên lớn gần nhau do precision nhị phân. Nếu dùng Double cho order number, timestamp đếm lớn, hoặc tiền, truy vấn sắp xếp/range có thể không phản ánh ý định.

Khi quy định một field làm khóa chỉ mục hoặc điều kiện version, nên **chuẩn hóa đúng kiểu** và kiểm tra các writer không lưu phiên bản lẫn Int32, Int64, String, Double.

### 17.4. `$sum` và kiểu kết quả

```javascript
db.orders.aggregate([
  { $group: { _id: "$currency", total: { $sum: "$amount" } } }
])
```

Khi các document chứa `amount` không thống nhất kiểu hoặc giá trị có giới hạn khác nhau, kết quả aggregation có thể bị promotion hoặc phát sinh tính toán không như mong đợi. Với tài chính:

- Lưu `amount` nhất quán bằng Decimal128 hoặc minor units có metadata đầy đủ.
- Chỉ tổng hợp **cùng currency** trước khi đổi tiền bằng quy tắc nghiệp vụ.
- Kiểm tra miền numeric đầu vào, overflow/precision và kiểu result qua integration test.

## 18. Chỉ mục: field thiếu và null ảnh hưởng uniqueness

Một schema có trường email tùy chọn có thể gây lỗi khi tạo **unique index**.

Ví dụ:

```javascript
db.customers.createIndex(
  { email: 1 },
  { unique: true }
)
```

Với **single-field unique index**, các tài liệu không có `email` và tài liệu có `email: null` có thể đóng góp giá trị index kiểu null; nhiều tài liệu như vậy có thể xung đột uniqueness. Vì vậy collection cho phép nhiều khách hàng không có email thường cần một chiến lược index khác.

### 18.1. Sparse index

Một **sparse index** không chứa entry cho document không có trường được index, trong những quy tắc áp dụng của MongoDB. Tuy nhiên, document **có field với null** vẫn có thể được index trong các trường hợp thường gặp; một unique sparse index **không tự cho phép vô hạn explicit null**.

Do đó đừng coi `sparse: true` là cách xử lý đồng nhất missing và null.

### 18.2. Partial unique index cho email dạng chuỗi

Ví dụ chỉ yêu cầu email dạng String là duy nhất:

```javascript
db.customers.createIndex(
  { email: 1 },
  {
    unique: true,
    partialFilterExpression: {
      email: { $type: "string" }
    }
  }
)
```

Trong schema field `email` là **scalar**, index này bỏ qua các tài liệu không có email hoặc có email null; các email chuỗi phải duy nhất trong tập được index.

Điểm lưu ý:

- Nếu schema cho phép array hoặc kiểu kỳ lạ, cần xem xét lại filter và validation.
- Quy tắc duy nhất theo **chuỗi chính xác/collation** có thể khác với “email không phân biệt chữ hoa/thường”; hãy thiết kế normalization/collation.
- Partial index chỉ áp dụng cho những document thỏa filter; query planner và truy vấn phải xét đúng predicate để sử dụng index hiệu quả.
- Index là tầng bảo vệ bổ sung, không thay kiểm tra business và data validation.

### 18.3. Index không tự sửa dữ liệu hỏng

Một unique index có thể **không tạo được** nếu collection đã có duplicate phù hợp với phạm vi index. Trước migration phải thống kê, xử lý dữ liệu trùng và dự kiến ảnh hưởng viết concurrent.

## 19. Schema validation: cho phép linh hoạt nhưng phải có ranh giới

MongoDB cho phép document cùng collection có tập field/kiểu khác nhau, nhưng **không có nghĩa ứng dụng nên bỏ validation**.

Ví dụ bộ quy tắc minh họa với `$jsonSchema`:

```javascript
db.runCommand({
  collMod: "products",
  validator: {
    $jsonSchema: {
      bsonType: "object",
      required: ["sku", "inventory", "priceAmount"],
      properties: {
        sku: {
          bsonType: "string"
        },
        inventory: {
          bsonType: "long",
          minimum: 0
        },
        priceAmount: {
          bsonType: "decimal"
        },
        archivedAt: {
          bsonType: ["date", "null"]
        }
      }
    }
  },
  validationLevel: "strict",
  validationAction: "error"
})
```

Ví dụ giả định collection `products` đã có, schema quy định `inventory` là **BSON Int64**, `priceAmount` là Decimal128, còn `archivedAt` nếu hiện diện có thể là Date hoặc Null. `required` chỉ bắt buộc **có field**, chưa tự chứng minh field khác null nếu `bsonType` cho phép null.

**Chú ý triển khai:** trước khi áp dụng validation nghiêm ngặt, cần khảo sát dữ liệu cũ và tất cả writer. Chuyển `inventory` từ Int32 sang Int64 mà chỉ thay validator có thể khiến writer cũ bị lỗi; nên có migration theo giai đoạn.

### 19.1. Domain validation và DB validation bổ sung cho nhau

- Domain bảo vệ bất biến: giá không âm, tiền tệ hợp lệ, stock trong miền, version có thứ tự.
- Adapter kiểm tra kiểu BSON, precision và cách serialize.
- MongoDB validator bảo vệ dữ liệu trước những writer khác bypass application, trong phạm vi schema đã cấu hình.

Không mặc định schema validator đảm bảo tất cả quy tắc nghiệp vụ, nhất là các ràng buộc liên trường, workflow và quan hệ đến database khác.

## 20. POJO Codec và Spring Data MongoDB: không trộn cơ chế ánh xạ

Có nhiều cách làm việc với MongoDB trong Java:

1. `MongoCollection<Document>`: kiểm soát field BSON qua `Document`.
2. `MongoCollection<BsonDocument>`: kiểm soát kiểu BSON tường minh.
3. POJO codec với `CodecRegistry`/`PojoCodecProvider`: ánh xạ Java object theo quy tắc codec.
4. Spring Data MongoDB: sử dụng `MongoTemplate`/repository và mapping annotations/converters của Spring.

**Đây không phải cùng một cơ chế mapping.** Ví dụ `org.bson.codecs.pojo.annotations.BsonId` của MongoDB driver không đồng nghĩa mọi cấu hình Spring Data sẽ xử lý y hệt; Spring Data có annotation `org.springframework.data.annotation.Id` và bộ converter riêng.

### 20.1. POJO null và missing

Một Java POJO có:

```java
public class Customer {
    private String middleName;

    public String getMiddleName() {
        return middleName;
    }

    public void setMiddleName(String middleName) {
        this.middleName = middleName;
    }
}
```

Sau decode, `middleName == null` **có thể** đến từ BSON null hoặc field thiếu. Nếu ứng dụng cần phân biệt hai trường hợp để audit/PATCH, POJO trên chưa đủ thông tin. Cần:

- Một mapper/DTO tri-state riêng ở adapter.
- Dữ liệu metadata hiện diện field.
- Hoặc một schema domain thống nhất không yêu cầu phân biệt.

### 20.2. Null serialization policies có thể thay đổi dữ liệu

Tùy codec/converter/cấu hình, serialize một field Java `null` có thể **bỏ field** hoặc **lưu BSON Null**. Không suy ra từ class declaration rằng result MongoDB luôn đúng ý định.

Khi update từng phần, một mapper chuyển POJO thành document rồi `replaceOne` có thể **làm mất field legacy** mà request chưa từng đề cập. Cân nhắc `$set`/`$unset` chọn lọc cho PATCH và contract test kiểm tra BSON sau ghi.

### 20.3. Một DTO hợp lệ không có nghĩa BSON đã chuẩn

Ví dụ Spring controller nhận `long inventory` nhưng một writer chạy background job dùng `Document.append("inventory", 25)` và lưu Int32. Cả hai writer có thể tạo số học “25”, nhưng typed getter/validator và schema migration chịu tác động khác nhau.

Quy tắc: **một field có một kiểu lưu trữ canonical**, tất cả adapter cùng tuân thủ.

## 21. Migration: chuẩn hóa missing/null và numeric types theo giai đoạn

Giả sử collection sản phẩm cũ có:

```javascript
[
  { _id: "P-1", stock: 10 },
  { _id: "P-2", stock: NumberLong("15") },
  { _id: "P-3", stock: "20" },
  { _id: "P-4", stock: null },
  { _id: "P-5" }
]
```

Mục tiêu mới: `inventory` luôn là BSON Int64 không âm, `stock` sẽ được bỏ sau migration. Không thể chỉ gọi `(Long) doc.get("stock")` hoặc `$rename` rồi coi đã hoàn thành.

### 21.1. Quy trình an toàn

1. **Kiểm kê:** thống kê loại `stock` theo BSON type, missing/null, âm, overflow, trùng ID và document không hợp lệ.
2. **Xác định semantics:** missing/null có nghĩa “chưa biết” hay “0 tồn kho”? Không tự điền 0 nếu nghiệp vụ không đồng ý.
3. **Chuẩn bị reader tương thích:** chấp nhận đúng những kiểu legacy đã biết, báo lỗi khi chuỗi không parse được hoặc số vượt phạm vi.
4. **Chuẩn hóa writer:** dữ liệu mới ghi `inventory` kiểu Int64, không tạo dữ liệu sai mới.
5. **Backfill theo batch:** chuyển từng document, giữ operation ID/version hoặc điều kiện để tránh ghi đè cập nhật đang diễn ra.
6. **Đối chiếu:** đếm bản ghi theo type, so sánh tổng số lượng và sample những giá trị biên, không chỉ so số document.
7. **Bật validation:** sau khi writer/reader sẵn sàng và dữ liệu sạch, chặn representation cũ.
8. **Thu hẹp compatibility:** chỉ loại bỏ `stock`/code legacy khi không còn producer/consumer cũ và có kế hoạch rollback.
9. **Kiểm tra downstream:** Redis cache, Cassandra snapshot và Neo4j projection phải thống nhất ý nghĩa `inventory`.

### 21.2. Vì sao không chuyển numeric bằng cách ép kiểu bất kỳ?

Ví dụ:

```text
"20" (String) -> 20L  : có thể hợp lệ nếu policy cho phép parse
15 (Int32)   -> 15L  : chính xác trong miền
15.9(Double) -> 15L  : mất phần thập phân
Decimal128 1e40 -> long : vượt miền
null -> 0L          : thay đổi ý nghĩa nghiệp vụ
missing -> 0L       : có thể che lỗi ingestion
```

Mỗi hàng là một quyết định domain/schema, không phải chỉ một thao tác Java cast.

### 21.3. Migration ObjectId nguy hiểm hơn đổi cách hiển thị

Nếu collection cũ có `_id` là String và hệ mới muốn ObjectId, việc đổi type `_id` không giống chuyển trường bình thường: `_id` được dùng làm định danh/index/foreign key của document và nhiều projection. Một chiến lược có thể cần:

- Giữ ID cũ làm external ID và dùng ObjectId riêng cho bản ghi mới.
- Tạo collection mới hoặc ánh xạ danh tính có kiểm soát nếu buộc phải đổi.
- Chuyển reference trong các document khác, cache key, event, Cassandra/Neo4j.
- Bảo đảm không có hai giá trị khác kiểu bị gộp thành một ID API.
- Dual-read/dual-write có hạn và kế hoạch rollback/đối soát.

Không chạy một script “convert mọi chuỗi 24 hex thành ObjectId” nếu chuỗi đó là **ID nghiệp vụ hợp lệ** theo chính sách cũ.

## 22. Độ bền và consistency không giúp sửa type mismatch

Một hệ có thể ghi bằng `writeConcern(MAJORITY)` và đọc bằng `ReadConcern.MAJORITY`, nhưng các mức concern này **không** khiến kiểu BSON sai tự biến thành kiểu đúng.

Nếu writer A lưu `version` dạng String còn writer B dùng `Long`, dữ liệu không nhất quán theo **schema** dù replication có thể hoạt động đúng.

Tương tự:

- MongoDB transaction bảo đảm atomicity theo phạm vi hỗ trợ, không tự phân biệt missing với null khi mapper bỏ mất thông tin.
- Redis cache có thể giữ chuỗi JSON, không tự biết nguồn `priceAmount` là Decimal128.
- Cassandra `decimal` có ánh xạ khác BSON `Decimal128`.
- Neo4j không có tập kiểu property giống BSON hoàn toàn.

Vì vậy **data representation, consistency và durability là ba trục riêng**. Chọn đúng driver concern không thay thế thiết kế serialization và validation.

## 23. Lỗi thường gặp và cách khắc phục

| Anti-pattern | Hậu quả | Cách tiếp cận tốt hơn |
| --- | --- | --- |
| `doc.get("field") == null` rồi coi field thiếu | Gộp explicit Null với MISSING | `containsKey` và type check |
| Query `{field:null}` để tìm explicit Null | Lấy cả document thiếu field | `$type:"null"` theo schema scalar |
| Dùng `$set:null` khi ý định là xóa field | Field vẫn hiện diện, index/query khác | `$unset` khi contract yêu cầu missing |
| Dùng `$unset` khi cần lưu chủ đích null | Mất metadata về hành động | Định nghĩa semantics trước |
| Query ObjectId bằng chuỗi hex | Không khớp dù hex giống nhau | Parse `ObjectId` theo schema |
| Dùng `ObjectId.getDate` làm timestamp giao dịch | Sai khi ID được tạo trước commit hoặc đồng hồ lệch | `createdAt`/version do nguồn quản lý |
| Dùng ObjectId như secret authorization | Lộ/đoán thông tin, bỏ qua quyền | AuthN/AuthZ độc lập |
| Dùng `getLong` với Int32 legacy | Lỗi kiểu ở runtime | Migration hoặc mapper hỗ trợ rõ |
| Gọi `Number.longValue()` cho Double | Mất phần lẻ/overflow | Kiểm tra kiểu và exact conversion |
| Lưu giá tiền bằng Double | Sai số, không có policy decimal | Decimal128 hoặc minor units |
| Dùng `new BigDecimal(double)` | Mang sai số nhị phân | `new BigDecimal("...")` |
| Gộp Number BSON thành Number JSON | Mất precision ở consumer | Wire format có contract |
| Unique index email tùy chọn nhưng không xử lý null | Duplicate key khi nhiều bản ghi thiếu email | Partial index/validation có chủ đích |
| Mapper thay thế toàn document trong PATCH | Xóa field không được nhắc đến | Update chọn lọc `$set`/`$unset` |
| Migrate null/missing thành 0 mặc định | Thay đổi semantics tồn kho | Chính sách từ domain + đối soát |

## 24. Kiểm thử round-trip và schema contract

Một bài học về kiểu dữ liệu chỉ đầy đủ khi có test **ghi thật, đọc thật** và xác minh BSON type.

### 24.1. Bộ ca kiểm thử tối thiểu

| Dữ liệu/ca | Kỳ vọng |
| --- | --- |
| Không có `middleName` | Java nhận MISSING, query `$exists:false` match |
| `middleName:null` | Java nhận explicit NULL, query `$type:"null"` match |
| `middleName:"Ngọc"` | VALUE đúng kiểu String |
| `$set:null` rồi `$unset` | Hai trạng thái BSON khác nhau |
| `_id:ObjectId(...)` | Query bằng ObjectId tìm thấy |
| Query cùng hex dưới String | Không tự match ObjectId |
| `inventory:Int32(25)` | Typed mapper Int32 đọc được; `getLong` không được tin là tự convert |
| `inventory:Int64(25)` | Typed mapper Int64 đọc được |
| `totalVisits=9007199254740993L` | Round-trip Java Long chính xác; API JSON không làm tròn |
| Decimal128 `19.95` | Round-trip BigDecimal đúng giá trị |
| Giá trị vượt Decimal128 | Mapper báo lỗi, không fallback sang Double |
| Double 0.1 + 0.2 | Chứng minh cần precision policy |
| Int64 gần miền tối đa | Kiểm tra overflow khi tăng |
| Document cũ `stock:"20"` | Migration parse theo policy |
| Document cũ `stock:null` | Không tự biến thành 0 khi chưa xác nhận |
| Unique partial index email | Nhiều bản thiếu/null được xử lý đúng; duplicate string bị chặn |

### 24.2. Ví dụ JUnit cho hiện diện field

```java
@Test
void documentDistinguishesMissingAndNull() {
    Document missing = new Document("_id", "C-1");
    Document explicitNull = new Document("_id", "C-2")
        .append("middleName", null);

    assertNull(missing.get("middleName"));
    assertNull(explicitNull.get("middleName"));

    assertFalse(missing.containsKey("middleName"));
    assertTrue(explicitNull.containsKey("middleName"));
}

@Test
void objectIdDiffersFromItsHexString() {
    ObjectId id = new ObjectId(
        "65c000000000000000000001"
    );
    String hex = id.toHexString();

    assertNotEquals(id, hex);
    assertEquals(id, new ObjectId(hex));
}
```

Ví dụ là unit test cho Java object, **chưa chứng minh dữ liệu MongoDB thực sự được lưu đúng codec**. Để kiểm chứng MongoDB, integration test phải thực hiện insert/query trên database thử nghiệm có version phù hợp.

### 24.3. Ví dụ JUnit kiểm tra các kiểu số tại adapter

```java
@Test
void rejectsWrongNumericTypesInsteadOfTruncating() {
    Document int32 = new Document("quantity", 25);
    Document int64 = new Document("quantity", 25L);
    Document doubleValue = new Document("quantity", 25.5d);

    assertEquals(
        25L, readNonNegativeLong(int32, "quantity")
    );
    assertEquals(
        25L, readNonNegativeLong(int64, "quantity")
    );
    assertThrows(
        IllegalArgumentException.class,
        () -> readNonNegativeLong(doubleValue, "quantity")
    );
}

@Test
void moneyDecimal128RoundTripsInJava() {
    Money original = new Money(
        new BigDecimal("19.95"),
        Currency.getInstance("USD")
    );

    Money restored = fromBsonMoney(toBsonMoney(original));
    assertEquals(
        0,
        original.amount().compareTo(restored.amount())
    );
    assertEquals(original.currency(), restored.currency());
}
```

Việc so sánh `BigDecimal.compareTo` kiểm tra tương đương giá trị số; nếu ứng dụng cần giữ scale để trình bày/kiểm toán, phải có test và dữ liệu metadata riêng cho yêu cầu đó.

### 24.4. Test truy vấn ở database thật

Một tập integration tests nên kiểm tra:

1. Tạo ba document: field thiếu, null, String.
2. Query `eq(field,null)` trả nhóm dự kiến, còn `type(field,NULL)` chỉ trả explicit null đối với schema scalar.
3. `$set:null` và `$unset` tạo BSON document tương ứng.
4. Insert `_id` ObjectId và cùng giá trị hex dưới String vào những document khác nhau; query từng kiểu trả đúng document.
5. Ghi Int32, Int64, Double và Decimal128; đọc qua `BsonDocument` xác nhận `BsonType`.
6. Áp dụng partial unique index trong test collection; thử trùng email và trường thiếu/null.
7. Test xử lý schema legacy/mapper sai kiểu; không nuốt lỗi thành “không tìm thấy”.
8. Đọc qua Java driver và JSON API để phát hiện precision loss xuyên boundary.

Không cần nén mọi test vào một hàm duy nhất. Những test type semantics có giá trị lâu dài khi nâng cấp driver, Spring Data hoặc thư viện JSON.

## 25. Bài tập tình huống: sản phẩm và hồ sơ người dùng

Giả sử có hai collection:

```javascript
// products
{
  _id: ObjectId("65c000000000000000000101"),
  sku: "P-101",
  inventory: NumberInt(12),
  priceAmount: NumberDecimal("19.95"),
  currency: "USD"
}

// customers
{
  _id: "C-101",
  name: "Lan",
  middleName: null
}
```

Một ứng dụng Java nhận request:

```json
{
  "productId": "65c000000000000000000101",
  "customerId": "C-101",
  "patch": { "middleName": null }
}
```

**Yêu cầu thực hành:**

1. Tại sao `products.find(Filters.eq("_id", productIdString))` có thể trả không tìm thấy dù sản phẩm tồn tại?
2. Khác biệt giữa `customers.find({middleName:null})` và `customers.find({middleName:{$type:"null"}})` là gì?
3. Với PATCH đã quy ước `null` nghĩa là xóa giá trị, hãy chọn `Updates.unset` hay `Updates.set(null)` và giải thích.
4. Khi document cũ có `inventory` Int32 nhưng Java model mới dùng Long, nên migration/writer thích ứng thế nào?
5. Giá `19.95 USD` nên lưu kiểu nào? Khi trả JSON cho trình duyệt cần tránh điều gì?
6. Viết test đảm bảo ObjectId và String cùng hex không bị nhầm kiểu.
7. Thiết kế partial unique index cho email tùy chọn, chỉ có giá trị chuỗi mới tham gia uniqueness.
8. Nếu Redis cache sản phẩm lưu JSON, Neo4j projection lưu ID chuỗi, hãy quy định contract để đọc lại đúng sản phẩm MongoDB nguồn.

**Gợi ý đáp án:**

- Query `_id` dùng `new ObjectId(productIdString)` sau khi validate vì trong schema `products._id` là ObjectId. `customers._id` có String nên phải truy vấn bằng String.
- `field:null` khớp null và missing; `$type:"null"` biểu diễn tìm BSON Null ở scalar field.
- Với API đã quy định null là clear-to-missing, chọn `$unset`; không tự diễn giải tương tự ở mọi API.
- Writer mới chuẩn hóa BSON Int64; reader/migration chấp nhận Int32 cũ có kiểm soát, backfill và khóa schema sau khi sạch.
- Dùng BSON Decimal128 hoặc minor units theo policy; API không buộc client JSON/JavaScript đọc số thập phân tài chính bằng Double.
- Test ObjectId/string type, query behavior và duplicate index trên MongoDB thật; giữ ID canonical qua các bản sao.

## 26. Checklist khi review code MongoDB Java

Trước khi merge adapter hoặc migration, hãy trả lời:

1. **Field có được phép thiếu không?** MISSING và BSON NULL có nghĩa gì trong domain?
2. **Bỏ field trong PATCH nghĩa là giữ hay xóa?** API có tri-state mapping rõ ràng?
3. **Query null có chủ đích không?** Dùng `eq(null)` hay `$type:"null"`/`$exists`?
4. **Update đã dùng đúng operator?** `$set:null` khác `$unset`.
5. **_id thực tế là kiểu gì?** ObjectId, String hay một kiểu khác? API có bảo toàn type/namespace?
6. **Không lạm dụng ObjectId timestamp?** Dùng `createdAt` và version khi cần thứ tự giao dịch?
7. **Trường số nào dùng Int32, Int64, Double, Decimal128?** Có tài liệu về range/precision?
8. **Getter Java có khớp BSON type không?** Không dùng cast hoặc `longValue()` mất mát?
9. **Tiền tệ có policy Decimal128/BigDecimal đúng?** Không đi qua Double?
10. **JSON API có giữ số nguyên lớn/thập phân chính xác không?** Đã xét giới hạn JavaScript Number?
11. **POJO/Spring Data/custom Codec có chính sách null nhất quán không?** Không vô tình bỏ field khi serialize?
12. **Unique/sparse/partial index có xử lý missing/null như dự kiến không?**
13. **Schema validation được bật đúng giai đoạn chưa?** Writer cũ có thể gửi sai kiểu?
14. **Migration có xử lý missing/null/string number/overflow và concurrent writes không?**
15. **Test có xác minh BSON type tại database thật không?** Đừng chỉ so sánh JSON render.
16. **Lỗi type mismatch có bị che thành NOT_FOUND hay giá trị mặc định không?**
17. **Dữ liệu từ MongoDB sang Redis/Cassandra/Neo4j có giữ được nghĩa, precision và ID không?**

## 27. Ghi nhớ

- **BSON không phải JSON thuần.** MongoDB có ObjectId, Int32, Int64, Double, Decimal128, Null và nhiều kiểu khác; JSON API cần contract riêng.
- **Trường MISSING khác BSON Null.** `{field:null}` thường khớp cả hai; `$exists` và `$type` giúp phân biệt theo schema.
- **`$set:null` không giống `$unset`.** PATCH phải quy định rõ “không gửi”, “gửi null” và “gửi giá trị”.
- **ObjectId khác String hex.** `Filters.eq("_id", hexString)` không tìm được document có `_id` ObjectId tương ứng; parse ID tại boundary và giữ schema thống nhất.
- **ObjectId không phải số thứ tự commit hay token phân quyền.** Timestamp chỉ xấp xỉ thời gian tạo ID, có độ phân giải giây.
- **Kiểu số BSON ảnh hưởng Java getter và validation.** `Integer`, `Long`, `Double`, `Decimal128` không được cast lẫn nhau tùy ý.
- **Decimal128 phù hợp với nhiều số tiền nhưng có miền giới hạn**; dùng `BigDecimal` từ chuỗi, không chuyển sang Double để né lỗi precision.
- **Truy vấn numeric theo giá trị khác kiểm tra chính xác BSON type.** `$type` và schema validator giúp phát hiện drift.
- **Unique index bị ảnh hưởng bởi missing/null.** Chọn partial/sparse index theo đúng nghiệp vụ; không xem chúng tương đương.
- **Migration không chỉ là đổi field name.** Phải phân loại kiểu legacy, kiểm chứng scale/overflow, chuẩn hóa writer, đối soát backfill và bảo vệ kết quả từ các kho thứ cấp.
- **Kiểm thử BSON thực tế** bằng MongoDB integration test: field presence, typed ID, numeric precision, query và index behavior.
