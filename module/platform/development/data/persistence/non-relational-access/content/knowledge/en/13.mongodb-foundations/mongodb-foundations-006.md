# Toán tử cập nhật trường, mảng và cập nhật có điều kiện

Trong module **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS**, ứng dụng Java học cách đọc/ghi MongoDB, Redis, Cassandra và Neo4j theo mô hình dữ liệu của từng kho. Ở chương **MongoDB căn bản**, điểm quan trọng là MongoDB lưu thông tin trong **document BSON** và cho phép sửa một phần document bằng các **update operators**, thay vì luôn phải lấy toàn bộ object ra, chỉnh sửa trong bộ nhớ Java rồi ghi đè.

Một đơn hàng có thể chứa trạng thái, số phiên bản, tổng tiền và danh sách mặt hàng:

~~~javascript
{
  _id: "order-91",
  tenantId: "shop-a",
  customerId: "customer-12",
  status: "NEW",
  version: NumberLong(7),
  currency: "VND",
  total: NumberDecimal("125000.00"),
  shipping: {
    city: "Hồ Chí Minh",
    addressLine: "12 Nguyễn Huệ"
  },
  tags: ["mobile"],
  items: [
    { sku: "SKU-01", quantity: 2, unitPrice: NumberDecimal("50000.00") },
    { sku: "SKU-02", quantity: 1, unitPrice: NumberDecimal("25000.00") }
  ],
  updatedAt: ISODate("2026-11-29T09:30:00Z")
}
~~~

Các nhu cầu phổ biến bao gồm: đổi `status`, sửa `shipping.city`, tăng `version`, thêm một tag, xóa mặt hàng, tăng số lượng của **đúng phần tử** trong `items` và chỉ cho phép cập nhật khi trạng thái/phiên bản còn đúng. Nếu chọn sai update operator, ứng dụng có thể **xóa nhầm field lồng nhau, nhân đôi phần tử, làm mất cập nhật của request đồng thời, hoặc trả thành công dù không có bản ghi nào được sửa**.

Mục tiêu của bài là biết thiết kế update *có điều kiện và có thể kiểm chứng* bằng MongoDB Java Sync Driver, nhận diện những trường hợp cần transaction hoặc idempotency, và viết kiểm thử chứng minh thao tác đúng dưới cạnh tranh đồng thời.

## 1. Phân biệt cập nhật một phần và thay thế document

MongoDB có hai kiểu thao tác cần được tách rõ:

- **Update**: sửa một số field bằng tài liệu chứa toán tử như `$set`, `$inc`, `$push`. Những field không nhắc tới thường được giữ nguyên.
- **Replacement**: thay toàn bộ document bằng nội dung mới (trừ quy tắc định danh `_id`). Nếu object Java thiếu các field đang tồn tại, replacement có thể làm mất các field đó.

Ví dụ muốn đổi thành phố giao hàng mà vẫn giữ `addressLine`:

~~~javascript
db.orders.updateOne(
  { _id: "order-91", tenantId: "shop-a" },
  { $set: { "shipping.city": "Đà Nẵng" } }
);
~~~

Khác biệt với thao tác:

~~~javascript
db.orders.updateOne(
  { _id: "order-91", tenantId: "shop-a" },
  { $set: { shipping: { city: "Đà Nẵng" } } }
);
~~~

Ở trường hợp thứ hai, **toàn bộ object `shipping` được thay bằng object mới**, nên `shipping.addressLine` biến mất. Dấu chấm trong đường dẫn field tạo khác biệt lớn về ý nghĩa nghiệp vụ.

Thao tác replacement thực sự có API như `replaceOne(filter, replacement)`. Không nên dùng `replaceOne` cho một DTO chỉ chứa những field client vừa gửi lên, trừ khi hợp đồng rõ ràng cho phép thay toàn bộ aggregate và có kiểm soát version.

### 1.1. Atomicity của một document

Một thao tác ghi cập nhật **một document** trong MongoDB là nguyên tử ở mức document, kể cả khi thay đổi nhiều field của document đó. Ví dụ:

~~~javascript
db.orders.updateOne(
  { _id: "order-91" },
  {
    $set: { status: "PAID" },
    $inc: { version: 1 },
    $currentDate: { updatedAt: true }
  }
);
~~~

Ba thay đổi trong cùng một lệnh không bị quan sát như ba trạng thái cập nhật riêng lẻ của document. Tuy nhiên **nguyên tử trong một document** không có nghĩa một workflow gồm update MongoDB, ghi Redis và gửi email cũng nguyên tử. `updateMany` có thể áp dụng một update nguyên tử cho **từng document**, nhưng toàn bộ tập nhiều document không được bảo đảm nguyên tử như một transaction đa document.

### 1.2. Không được nhầm đọc–sửa–ghi tại Java với cập nhật nguyên tử

~~~text
Client A: đọc quantity = 2
Client B: đọc quantity = 2
Client A: sửa Java object thành 3 rồi replaceOne
Client B: sửa Java object thành 3 rồi replaceOne

Kết quả: quantity = 3 thay vì 4 -> lost update
~~~

Nếu nghiệp vụ chỉ cần tăng số lượng, dùng `$inc` trực tiếp trong MongoDB có thể tránh read–modify–write race trên một field của một document. Nếu cập nhật phụ thuộc nhiều điều kiện nghiệp vụ, đặt điều kiện vào **filter của lệnh update** và xử lý riêng khi điều kiện không còn đúng.

## 2. Các phương thức cập nhật MongoDB và kết quả trả về

| Phương thức | Phạm vi/đặc tính | Khi nên dùng |
| --- | --- | --- |
| `updateOne(filter, update)` | Tối đa một document khớp được cập nhật | Sửa một aggregate theo khóa |
| `updateMany(filter, update)` | Cập nhật nhiều document khớp; từng document nguyên tử riêng | Bổ sung field/default, tác vụ quản trị có kế hoạch |
| `replaceOne(filter, replacement)` | Thay nội dung một document bằng replacement | Thay thế toàn bộ aggregate với version/contract |
| `findOneAndUpdate(filter, update, options)` | Trả document trước hoặc sau update theo tùy chọn | Muốn xem trạng thái sau một thao tác update thành công |
| `bulkWrite(models, options)` | Gửi nhiều write model trong một đợt | Tối ưu round trip; không đồng nghĩa transaction nhiều document |
| **Update bằng aggregation pipeline** | Tính toán field mới từ giá trị hiện hữu bằng pipeline stage được hỗ trợ | Cập nhật giá trị phụ thuộc biểu thức trên cùng document |

Với `updateOne`/`updateMany`, Java Sync Driver nhận **`UpdateResult`**. Các chỉ số quan trọng:

- `getMatchedCount()`: số document khớp filter.
- `getModifiedCount()`: số document thực sự thay đổi, khi kết quả acknowledged và số liệu được cung cấp.
- `getUpsertedId()`: định danh document mới nếu `upsert` được bật và tạo document.
- `wasAcknowledged()`: liệu thao tác nhận acknowledgement theo write concern; không được đọc các số liệu như thể có ACK nếu dùng unacknowledged write.

Ví dụ:

~~~java
import com.mongodb.client.MongoCollection;
import com.mongodb.client.model.Filters;
import com.mongodb.client.model.Updates;
import com.mongodb.client.result.UpdateResult;
import org.bson.Document;

// orders được khởi tạo ở application scope.
MongoCollection<Document> orders = database.getCollection("orders");

UpdateResult result = orders.updateOne(
    Filters.and(
        Filters.eq("_id", "order-91"),
        Filters.eq("tenantId", "shop-a")),
    Updates.set("status", "NEW")
);

if (!result.wasAcknowledged()) {
    throw new IllegalStateException("Write was not acknowledged");
}
System.out.println("matched=" + result.getMatchedCount());
System.out.println("modified=" + result.getModifiedCount());
~~~

Nếu `status` đã bằng `NEW`, kết quả có thể là `matchedCount=1`, `modifiedCount=0`: **document có tồn tại nhưng update không làm đổi giá trị**. Nếu `matchedCount=0`, có thể không có document với ID/tenant tương ứng hoặc điều kiện nghiệp vụ không khớp; không suy ngay rằng truy vấn đã được xử lý thành công.

Khi cần document sau update, dùng:

~~~java
import com.mongodb.client.model.FindOneAndUpdateOptions;
import com.mongodb.client.model.ReturnDocument;

Document updated = orders.findOneAndUpdate(
    Filters.eq("_id", "order-91"),
    Updates.set("status", "PAID"),
    new FindOneAndUpdateOptions()
        .returnDocument(ReturnDocument.AFTER)
);

if (updated == null) {
    // Không có document khớp filter.
} else {
    // Trả trạng thái sau cập nhật.
}
~~~

Phương thức này khác với `findOneAndUpdate` mặc định trả document **trước update**. Nếu không cần lấy toàn bộ document sau khi sửa, `updateOne` kèm `UpdateResult` thường đơn giản hơn.

## 3. Các toán tử cập nhật trường thường gặp

| Toán tử | Ý nghĩa | Minh họa | Lưu ý |
| --- | --- | --- | --- |
| `$set` | Gán field bằng giá trị mới, tạo field nếu chưa tồn tại | `{$set: {status: "PAID"}}` | Cập nhật object cha có thể thay cả object lồng |
| `$unset` | Xóa field khỏi document | `{$unset: {couponCode: ""}}` | Không đồng nhất với gán `null` |
| `$inc` | Cộng số vào field số | `{$inc: {version: 1}}` | Trường null/không phải số có thể lỗi; trường thiếu có thể được tạo |
| `$mul` | Nhân giá trị số | `{$mul: {score: 1.2}}` | Không phù hợp trực tiếp cho tiền yêu cầu decimal chính xác |
| `$min` | Chỉ đổi nếu giá trị mới nhỏ hơn theo BSON comparison | `{$min: {lowestPrice: 20}}` | Cần hiểu kiểu số và thứ tự so sánh |
| `$max` | Chỉ đổi nếu giá trị mới lớn hơn | `{$max: {highestPrice: 50}}` | Không phải một phép max xuyên document |
| `$rename` | Đổi tên field | `{$rename: {oldName: "newName"}}` | Kiểm tra field đích đã có và tương thích schema |
| `$currentDate` | Đặt field theo thời gian server hoặc timestamp type | `{$currentDate: {updatedAt: true}}` | Múi giờ/độ phân giải theo kiểu BSON và server |
| `$setOnInsert` | Gán field **chỉ khi upsert tạo document mới** | `{$setOnInsert: {createdAt: ...}}` | Không chạy trên document đã khớp |

### 3.1. `$set` và `$unset`: ba trạng thái khác nhau

Giả sử:

~~~javascript
{ _id: "order-91", couponCode: "SALE10" }
~~~

Hai lệnh sau **không có cùng kết quả**:

~~~javascript
db.orders.updateOne(
  { _id: "order-91" },
  { $set: { couponCode: null } }
);
// Document tồn tại với couponCode: null.

db.orders.updateOne(
  { _id: "order-91" },
  { $unset: { couponCode: "" } }
);
// Field couponCode không còn tồn tại.
~~~

MongoDB phân biệt **field vắng mặt**, **BSON null** và **chuỗi rỗng**. Nếu API PATCH cho phép người dùng “không gửi couponCode” hoặc “yêu cầu xóa couponCode”, DTO Java phải biểu diễn được hai ý định riêng, không dùng một getter nullable để đồng thời đại diện cả hai.

### 3.2. `$inc` và kiểu số BSON

MongoDB có BSON Int32, Int64, Double và Decimal128. Java `int`/`long` thường ánh xạ về các kiểu nguyên tương ứng, còn tiền tệ thường nên dùng Decimal128 hoặc nguyên đơn vị nhỏ nhất theo chính sách scale.

~~~javascript
db.orders.updateOne(
  { _id: "order-91" },
  { $inc: { version: NumberLong(1) } }
);
~~~

`$inc` tăng một field **trong cùng lệnh nguyên tử**, nhưng:

- Nếu field chưa có, MongoDB có thể tạo field với số tăng tương ứng; đây có thể che lỗi dữ liệu nếu `version` bắt buộc.
- Nếu field chứa `null` hoặc String không phải số, update có thể lỗi.
- Đối với tiền, không chuyển `BigDecimal` sang `double` chỉ để dùng `$inc`; cần biết miền và decimal representation.
- Một lần `$inc` đã thực hiện nhưng client mất ACK **không được lặp mù quáng** nếu lặp sẽ nhân hiệu ứng; cần idempotency hoặc protocol đủ điều kiện.

Nếu muốn bảo đảm chỉ tăng khi `version` hiện hữu, có thể thêm điều kiện kiểu `$type`/giá trị mong muốn vào filter hoặc dùng CAS với version cụ thể.

### 3.3. `$min`/`$max` không phải validation nghiệp vụ

`$max` có thể giữ giá trị cao nhất từng quan sát, `$min` có thể giữ giá thấp nhất, nhưng không tự xác nhận dữ liệu hợp lệ hay bảo đảm thứ tự toàn hệ. Nếu cùng field có lúc String, lúc Number, BSON comparison có thể không giống cách so sánh theo nghiệp vụ. Nên quy định schema/validator và kiểm tra kiểu trước khi dùng.

### 3.4. Cập nhật nhiều trường cùng lúc

~~~java
import com.mongodb.client.model.Updates;
import java.util.Date;

var update = Updates.combine(
    Updates.set("status", "PAID"),
    Updates.inc("version", 1L),
    Updates.set("paidAt", new Date()),
    Updates.unset("checkoutDraft")
);

orders.updateOne(Filters.eq("_id", "order-91"), update);
~~~

Các field được thay đổi cùng một thao tác update trên document. `new Date()` lấy đồng hồ phía **ứng dụng**, có thể khác đồng hồ server; nếu cần timestamp theo server, hãy dùng `Updates.currentDate("paidAt")` hoặc logic thời gian được quy định rõ. Không sử dụng thời gian sửa cuối cùng như bằng chứng duy nhất để giải quyết mọi xung đột.

## 4. Cập nhật field lồng nhau bằng đường dẫn dấu chấm

Trong BSON document, field có thể là object:

~~~javascript
{
  _id: "order-91",
  shipping: {
    city: "Hồ Chí Minh",
    addressLine: "12 Nguyễn Huệ",
    postalCode: "700000"
  }
}
~~~

Sửa một field bên trong:

~~~javascript
db.orders.updateOne(
  { _id: "order-91" },
  { $set: { "shipping.city": "Cần Thơ" } }
);
~~~

Java:

~~~java
orders.updateOne(
    Filters.eq("_id", "order-91"),
    Updates.set("shipping.city", "Cần Thơ")
);
~~~

Nếu cập nhật `shipping` bằng một object mới chỉ chứa `city`, mọi field con cũ không còn trong object thay thế. Đặc biệt khi client chỉ gửi một phần địa chỉ, đừng map DTO ấy thành `Updates.set("shipping", addressDto)` mà chưa quyết định rõ **PATCH hay PUT**.

### 4.1. Khóa field động từ người dùng

Không nối trực tiếp key không tin cậy vào đường field:

~~~java
// Nguy hiểm nếu client tự điều khiển fieldName.
Updates.set("metadata." + fieldName, rawValue);
~~~

Một key chứa dấu `.` hoặc bắt đầu bằng `$` có thể gây ngữ nghĩa đường dẫn khác mong muốn, gây lỗi hoặc tạo hành vi khó truy vấn tùy thao tác/phiên bản. Có thể đặt **allowlist** field, kiểm tra độ dài, escape hoặc dùng biểu diễn thay thế cho metadata tùy ý. Không để client cập nhật `tenantId`, `_id`, `version` hoặc trường audit chỉ vì nó gửi một tên field hợp lệ về mặt cú pháp.

**`_id`** là định danh bất biến của document sau khi insert; không dùng `$set` hay `$rename` để đổi `_id`. Nếu cần đổi ID nghiệp vụ, phải thiết kế migration/transaction ở lớp nghiệp vụ, không xem như thao tác đổi tên field thông thường.

## 5. Cập nhật có điều kiện: filter là một phần của bảo vệ bất biến

Điểm mạnh của `updateOne` là **điều kiện lọc và phép sửa trên một document được đánh giá trong cùng thao tác nguyên tử**. Ví dụ chỉ cho phép chuyển đơn từ `NEW` sang `PAID`:

~~~javascript
db.orders.updateOne(
  {
    _id: "order-91",
    tenantId: "shop-a",
    status: "NEW"
  },
  {
    $set: { status: "PAID" },
    $inc: { version: NumberLong(1) },
    $currentDate: { updatedAt: true }
  }
);
~~~

Nếu một request khác đã chuyển đơn sang `CANCELLED` trước, filter `status: "NEW"` không còn khớp, vì vậy lệnh không sửa document. Đây là cách tránh mẫu lỗi:

~~~text
1. SELECT/read status = NEW
2. xử lý lâu trong Java
3. update status = PAID mà không đặt điều kiện
=> ghi đè trạng thái CANCELLED do request khác vừa cập nhật.
~~~

### 5.1. Optimistic concurrency control bằng version

Một chiến lược phổ biến:

1. Đọc document kèm `version`.
2. Tính cập nhật mới và kiểm tra business rule.
3. Ghi với filter gồm `_id`, `tenantId` và `version == expected`.
4. Trong cùng lệnh, sửa các field và tăng `version`.
5. Nếu filter không khớp, đọc lại để phân biệt **NotFound**, **không còn đủ điều kiện nghiệp vụ** và **VersionConflict**.

~~~java
import com.mongodb.client.model.Filters;
import com.mongodb.client.model.Updates;
import com.mongodb.client.result.UpdateResult;

UpdateResult result = orders.updateOne(
    Filters.and(
        Filters.eq("_id", orderId),
        Filters.eq("tenantId", tenantId),
        Filters.eq("version", expectedVersion),
        Filters.eq("status", "NEW")
    ),
    Updates.combine(
        Updates.set("status", "PAID"),
        Updates.inc("version", 1L),
        Updates.currentDate("updatedAt")
    )
);

if (result.getMatchedCount() == 1L) {
    // Đã cập nhật một document đáp ứng toàn bộ điều kiện.
} else {
    // Đọc lại nếu cần phân loại NotFound, changed-version,
    // status không còn NEW hoặc request đã xử lý trước đó.
}
~~~

`orderId`, `tenantId` và `expectedVersion` là input đã được xác thực/đọc từ nguồn phù hợp. **Không tự retry chỉ bằng cách sửa `expectedVersion` thành giá trị mới mà bỏ qua kiểm tra nghiệp vụ**: ví dụ đơn đã thanh toán có thể không được hủy.

### 5.2. Trừ tồn kho có điều kiện để không âm

Giả sử một document inventory:

~~~javascript
{ _id: "SKU-01", tenantId: "shop-a", available: NumberLong(5) }
~~~

Muốn giữ chỗ `quantity = 3`, dùng điều kiện kiểm tra còn đủ lượng và sửa trong một write:

~~~java
long quantity = 3L;  // Phải validate quantity > 0 và giới hạn miền giá trị.

UpdateResult reserved = inventory.updateOne(
    Filters.and(
        Filters.eq("_id", "SKU-01"),
        Filters.eq("tenantId", "shop-a"),
        Filters.gte("available", quantity)
    ),
    Updates.inc("available", -quantity)
);

if (reserved.getMatchedCount() == 1L) {
    // Một thao tác trừ có điều kiện đã được áp dụng.
} else {
    // SKU không tồn tại, tenant sai hoặc không đủ hàng.
}
~~~

Với hai request cùng tranh món cuối, **chỉ request có điều kiện đủ tại thời điểm áp dụng** được trừ theo phép cập nhật nguyên tử trên document. Tuy nhiên nếu client timeout sau khi server đã trừ, **không lặp cùng lệnh trừ vô điều kiện lần nữa**: có thể trừ hai lần. Khi nghiệp vụ phải bảo đảm “mỗi đơn chỉ giữ chỗ một lần”, cần operation ID/dedupe được bảo vệ trong cùng ranh giới phù hợp.

Điều kiện đơn document chỉ bảo vệ một SKU trong ví dụ; giỏ hàng nhiều SKU hoặc quyết định đơn hàng ở collection khác có thể cần transaction nhiều document hoặc một quy trình phân bổ/đối soát riêng.

### 5.3. Dùng `$expr` hay pipeline khi tính toán phụ thuộc field

Khi điều kiện phụ thuộc **hai field trong cùng document** hoặc giá trị tính toán, MongoDB có `$expr` cho filter và **aggregation pipeline update** cho biểu thức đặt field. Tuy nhiên không nên dùng công thức phức tạp chỉ để thay một `$inc` đơn giản; phép tính cần được kiểm thử về kiểu số, `null`/missing field, overflow và phiên bản server.

Ví dụ ý tưởng giữ điều kiện `reserved + requested <= capacity` có thể đặt trong `$expr` để không làm phép kiểm tra tại Java trước rồi cập nhật thiếu điều kiện. Cần xác định rõ kiểu Decimal128/Long và bất biến trong database, không giả định một lần đọc trước update cung cấp snapshot bất biến.

## 6. Cập nhật mảng: chọn operator theo ý nghĩa collection

Giả sử document có:

~~~javascript
{
  _id: "order-91",
  tags: ["mobile", "vip"],
  items: [
    { sku: "SKU-01", quantity: 2 },
    { sku: "SKU-02", quantity: 1 }
  ]
}
~~~

MongoDB có nhiều toán tử dành cho mảng. Không nên dùng `$set` cả mảng khi chỉ muốn thêm hoặc xóa một phần tử, vì nó có thể **ghi đè những phần tử request khác vừa thêm** trong thời gian giữa đọc và ghi.

| Toán tử | Hành vi | Tình huống |
| --- | --- | --- |
| `$push` | Thêm phần tử, cho phép trùng | Nhật ký hoặc danh sách có ngữ nghĩa thứ tự |
| `$push` + `$each` | Thêm nhiều phần tử trong một update | Thêm batch nhỏ |
| `$push` + `$position`/`$sort`/`$slice` | Chèn, sắp, giữ số lượng phần tử | Danh sách top-N/giới hạn mảng |
| `$addToSet` | Chỉ thêm nếu chưa có giá trị bằng theo ngữ nghĩa BSON | Tags hoặc tập giá trị không muốn trùng |
| `$pull` | Loại **mọi phần tử** khớp điều kiện | Xóa tag hoặc tất cả item đúng predicate |
| `$pullAll` | Loại mọi phần tử có giá trị nằm trong danh sách đã cho | Loại nhiều tag cụ thể |
| `$pop` | Loại đầu hoặc cuối mảng | Cấu trúc queue/list nhỏ |
| `$set: {"array.$": ...}` | Sửa phần tử **đầu tiên khớp query** theo positional operator | Chỉnh một item được tìm bằng điều kiện |
| `$[]` | Tác động lên **mọi phần tử** mảng | Cập nhật hàng loạt phần tử trong một document |
| `$[identifier]` + `arrayFilters` | Tác động lên những phần tử khớp bộ lọc riêng | Sửa các item có điều kiện trên field con |

### 6.1. `$push` và `$addToSet` không tương đương

~~~javascript
db.orders.updateOne(
  { _id: "order-91" },
  { $push: { tags: "vip" } }
);
// "vip" có thể xuất hiện lần thứ hai.

db.orders.updateOne(
  { _id: "order-91" },
  { $addToSet: { tags: "vip" } }
);
// Không thêm thêm "vip" nếu đã có một giá trị bằng theo so sánh BSON.
~~~

`$addToSet` **không dọn những giá trị trùng đã tồn tại** trước đó, chỉ kiểm tra khi thêm. Với mảng document, tính bằng nhau dựa trên BSON document (kể cả cấu trúc và thứ tự field trong trường hợp so sánh document); nó không tự hiểu “hai OrderItem cùng `sku` là một”. Nếu nghiệp vụ định danh item bằng `sku`, hãy mô hình hóa hoặc đặt điều kiện phù hợp thay vì dùng `$addToSet` trên toàn object rồi mong duy nhất theo một field.

### 6.2. `$push` kèm `$each`, `$sort` và `$slice`

Để giữ tối đa 5 sự kiện mới nhất theo trường `at` trong một mảng nhỏ:

~~~javascript
db.orders.updateOne(
  { _id: "order-91" },
  {
    $push: {
      recentEvents: {
        $each: [
          { type: "PACKED", at: ISODate("2026-11-29T10:00:00Z") },
          { type: "SHIPPED", at: ISODate("2026-11-29T10:05:00Z") }
        ],
        $sort: { at: -1 },
        $slice: 5
      }
    }
  }
);
~~~

`$sort: {at: -1}` sắp giảm dần, `$slice: 5` giữ tối đa 5 phần tử theo thứ tự sau sắp. Đây là một **cửa sổ nhỏ**, không phải event log bền vững đầy đủ: những event ngoài top 5 sẽ bị loại khỏi document. Nếu sự kiện là audit gốc, hãy lưu nó vào nguồn log thích hợp, không cho top-N thay thế bản ghi đầy đủ.

Trong Java, các toán tử cơ bản có builder:

~~~java
import com.mongodb.client.model.Updates;
import java.util.List;

orders.updateOne(
    Filters.eq("_id", "order-91"),
    Updates.push("tags", "mobile")
);
orders.updateOne(
    Filters.eq("_id", "order-91"),
    Updates.addEachToSet("tags", List.of("new", "vip"))
);
~~~

Hai lệnh Java chỉ minh họa API; chạy chúng liên tiếp là **hai thao tác riêng**. Nếu cần cập nhật nhiều trường của cùng document nguyên tử, dùng `Updates.combine(...)` trong **một** `updateOne`.

### 6.3. `$pull`, `$pullAll` và `$pop`

~~~javascript
db.orders.updateOne(
  { _id: "order-91" },
  { $pull: { tags: "vip" } }
);

db.orders.updateOne(
  { _id: "order-91" },
  { $pullAll: { tags: ["legacy", "test"] } }
);

db.orders.updateOne(
  { _id: "order-91" },
  { $pull: { items: { sku: "SKU-02" } } }
);
~~~

`$pull` xóa **mọi phần tử** khớp, không chỉ phần tử đầu tiên. Nếu nhiều item cùng `sku` nhưng khác biến thể/giá, lệnh trên có thể xóa hết; hãy chọn khóa item ổn định hoặc điều kiện đủ chi tiết.

`$pop: {tags: 1}` xóa phần tử cuối; `$pop: {tags: -1}` xóa phần tử đầu. Nếu muốn xóa một tag theo giá trị, dùng `$pull` thay vì `$pop`.

### 6.4. `$unset` trên phần tử mảng không làm mảng ngắn lại

Khi dùng `$unset` với positional path như `"items.$"`, MongoDB có thể thay phần tử bằng `null` để giữ vị trí thay vì rút ngắn mảng. Vì thế **để loại hẳn phần tử khỏi mảng theo điều kiện nên dùng `$pull`**; đừng trông chờ `$unset` hoạt động như Java `List.remove()`.

## 7. Positional operator `$`: sửa phần tử đầu tiên thỏa điều kiện

Giả sử cần tăng số lượng mặt hàng `SKU-01` mà **không thay cả mảng `items`**. Toán tử vị trí `$` chỉ đến **phần tử đầu tiên của mảng được điều kiện query khớp**:

~~~javascript
db.orders.updateOne(
  {
    _id: "order-91",
    "items.sku": "SKU-01"
  },
  {
    $inc: {
      "items.$.quantity": 1,
      version: NumberLong(1)
    }
  }
);
~~~

Ý nghĩa: chỉ sửa `quantity` của phần tử `items` đầu tiên khớp `sku = "SKU-01"`, đồng thời tăng version của document. Dù `items` có hai phần tử cùng `sku` (tức dữ liệu có thể đã sai bất biến), phép cập nhật chỉ sửa **phần tử đầu tiên khớp**, không tự bảo đảm “đơn hàng chỉ có một item cho mỗi SKU”.

### 7.1. Khi có nhiều điều kiện thuộc cùng một phần tử, dùng `$elemMatch`

Giả sử muốn giảm quantity một đơn vị **chỉ khi item đúng SKU còn ít nhất một đơn vị**:

~~~javascript
db.orders.updateOne(
  {
    _id: "order-91",
    tenantId: "shop-a",
    items: {
      $elemMatch: {
        sku: "SKU-01",
        quantity: { $gte: 1 }
      }
    }
  },
  {
    $inc: {
      "items.$.quantity": -1,
      version: NumberLong(1)
    }
  }
);
~~~

`$elemMatch` ràng buộc `sku` và `quantity` lên **cùng một phần tử**. Nếu viết hai điều kiện như `"items.sku": "SKU-01"` và `"items.quantity": {$gte: 1}` mà không dùng `$elemMatch`, chúng có thể được thỏa bởi **hai phần tử khác nhau** trong cùng mảng, dẫn tới cập nhật sai đối tượng.

Java Sync Driver:

~~~java
import com.mongodb.client.model.Filters;
import com.mongodb.client.model.Updates;

var filter = Filters.and(
    Filters.eq("_id", "order-91"),
    Filters.eq("tenantId", "shop-a"),
    Filters.elemMatch("items", Filters.and(
        Filters.eq("sku", "SKU-01"),
        Filters.gte("quantity", 1)
    ))
);

var update = Updates.combine(
    Updates.inc("items.$.quantity", -1),
    Updates.inc("version", 1L)
);

var result = orders.updateOne(filter, update);
if (result.getMatchedCount() == 0L) {
    // Không có document hoặc không có item khớp và đủ quantity.
    // Không suy ra ngay rằng order không tồn tại.
}
~~~

Đây là **bảo vệ có điều kiện trên một document**: nếu lượng của item bị request khác sửa trước, điều kiện được đánh giá lại tại thời điểm update. Tuy nhiên nó chưa xử lý việc một item trùng SKU có nhiều bản sao trong mảng, việc trừ từ nhiều SKU khác nhau hoặc logic đặt hàng xuyên nhiều document.

### 7.2. Những giới hạn của positional `$`

- **Chỉ phần tử khớp đầu tiên** được cập nhật. Muốn nhiều phần tử, xem `$[]` và `$[identifier]`.
- Query phải chứa điều kiện đủ để xác định phần tử mảng được tham chiếu; không dùng `$` như một vị trí “mặc định” không có điều kiện.
- Trên những đường dẫn mảng lồng nhau hoặc query với nhiều mảng, các hạn chế của positional `$` có thể khiến kết quả không như mong đợi; dùng filtered positional operators hoặc thiết kế khác và kiểm thử với dữ liệu thật.
- Không trông chờ `$` trong một **upsert insert mới** khi chưa có mảng tương ứng để khớp.
- Không dùng positional `$` và `$unset` để loại phần tử khỏi mảng; `$pull` phù hợp hơn cho xóa theo điều kiện.

## 8. `$[]` và `$[identifier]`: cập nhật nhiều phần tử trong một mảng

Khi nghiệp vụ cần áp dụng cùng thay đổi lên **mọi phần tử của một mảng**, MongoDB dùng toán tử all-positional `$[]`:

~~~javascript
db.orders.updateOne(
  { _id: "order-91" },
  { $set: { "items.$[].reviewed": false } }
);
~~~

Mọi phần tử hiện có trong `items` sẽ nhận field `reviewed = false`. Đây vẫn là **một update nguyên tử trên document**, nhưng nếu mảng rất lớn, thao tác có thể gây chi phí ghi và contention đáng kể.

### 8.1. `arrayFilters` chỉ sửa các phần tử phù hợp

Muốn đánh dấu mọi item có SKU trong danh sách cụ thể:

~~~javascript
db.orders.updateOne(
  { _id: "order-91", tenantId: "shop-a" },
  { $set: { "items.$[item].flagged": true } },
  {
    arrayFilters: [
      { "item.sku": { $in: ["SKU-01", "SKU-02"] } }
    ]
  }
);
~~~

`item` là **identifier** tùy đặt cho phần tử mảng. `arrayFilters` quyết định những phần tử nào nhận cập nhật; không phải tên field thực trong document. Identifier cần theo quy tắc đặt tên được MongoDB hỗ trợ (ví dụ bắt đầu bằng chữ thường và chứa ký tự chữ/số phù hợp).

Java Sync Driver:

~~~java
import com.mongodb.client.model.Filters;
import com.mongodb.client.model.UpdateOptions;
import com.mongodb.client.model.Updates;
import org.bson.Document;
import java.util.List;

String sku = "SKU-01";

var options = new UpdateOptions().arrayFilters(
    List.of(new Document("item.sku", sku))
);

var result = orders.updateOne(
    Filters.and(
        Filters.eq("_id", "order-91"),
        Filters.eq("tenantId", "shop-a"),
        Filters.eq("items.sku", sku)
    ),
    Updates.set("items.$[item].flagged", true),
    options
);
~~~

Điều kiện `"items.sku" = sku` nằm trong **filter document** giúp yêu cầu có ít nhất một item phù hợp. Nhưng `arrayFilters` mới quyết định các phần tử nhận thay đổi. Nếu chỉ lọc theo `_id` mà không kiểm tra mảng, có thể `matchedCount = 1` trong khi không phần tử nào khớp; điều đó thường dẫn đến `modifiedCount = 0`. Cũng cần nhớ **modifiedCount = 0** khi giá trị đã đúng sẵn, không nhất thiết là lỗi.

### 8.2. Kết hợp nhiều cấp mảng có điều kiện

Ví dụ đơn hàng chứa các gói hàng, mỗi gói chứa danh sách items. Có thể dùng filtered positional operator ở nhiều cấp với identifiers khác nhau nếu server/đường dẫn hỗ trợ:

~~~javascript
db.orders.updateOne(
  { _id: "order-91" },
  {
    $set: {
      "packages.$[pkg].items.$[line].checked": true
    }
  },
  {
    arrayFilters: [
      { "pkg.packageId": "PKG-A" },
      { "line.sku": "SKU-01" }
    ]
  }
);
~~~

Nếu nhiều phần tử cùng thỏa điều kiện, **tất cả phần tử khớp trong phạm vi đã mô tả** có thể được cập nhật. Không dùng ví dụ để thay cho kiểm thử logic với dữ liệu có mảng lồng nhau, mảng rỗng, field thiếu hoặc các phần tử khác kiểu. Array filters cũng có **các toán tử bị hạn chế** theo MongoDB; chẳng hạn `$expr` không phải biểu thức được phép trực tiếp trong `arrayFilters`. Nếu cần tính toán phức tạp, cân nhắc thay cách biểu diễn hoặc pipeline update thích hợp.

### 8.3. Khi nào nên tách mảng thành collection riêng?

Mảng lồng document là thuận tiện khi số phần tử có giới hạn và thường được đọc/ghi cùng aggregate. Nhưng nếu `items`, `events` hoặc `comments` tăng vô hạn:

- MongoDB có **giới hạn document BSON 16 MiB**.
- Update nhiều phần tử có thể tạo contention trên **cùng một document** dù mỗi request quan tâm một item khác nhau.
- Cập nhật/sắp xếp mảng lớn gây I/O và tăng kích thước dữ liệu/index, nhất là với multikey indexes.
- Query phân trang từng item hoặc ghi đồng thời cho từng item trở nên kém phù hợp.

Khi có những dấu hiệu này, nên cân nhắc collection riêng cho item/event, lưu tham chiếu và thiết kế index/transaction theo access pattern. Không giữ một mảng khổng lồ chỉ vì MongoDB cho phép document lồng nhau.

## 9. Upsert và `$setOnInsert`: tạo nếu chưa có, cập nhật nếu đã có

`upsert` là kết hợp update + insert: nếu **có document khớp filter**, server áp dụng update; nếu **không có**, server có thể tạo document mới theo filter/update và điều kiện hỗ trợ. Nó hữu ích cho dữ liệu cấu hình, projection hoặc đối tượng được xác định bằng khóa nghiệp vụ, nhưng dễ gây **trùng bản ghi khi nhiều writer cùng upsert** nếu không có ràng buộc duy nhất phù hợp.

Ví dụ tạo bản ghi tồn kho mặc định theo `(tenantId, sku)`:

~~~javascript
db.inventory.createIndex(
  { tenantId: 1, sku: 1 },
  { unique: true, name: "inventory_identity" }
);

db.inventory.updateOne(
  { tenantId: "shop-a", sku: "SKU-01" },
  {
    $setOnInsert: {
      available: NumberLong(0),
      createdAt: new Date()
    },
    $currentDate: { updatedAt: true }
  },
  { upsert: true }
);
~~~

Khi đã có bản ghi, `$setOnInsert` **không ghi đè** `available` hay `createdAt`. Khi chưa có, database tạo record và áp dụng các field dành cho insert. Trường được khởi tạo từ equality filter có thể xuất hiện trong document mới theo quy tắc upsert của MongoDB; phải kiểm thử khi filter chứa toán tử phức tạp, thay vì suy hình dạng document từ mọi query.

Java:

~~~java
import com.mongodb.client.model.UpdateOptions;
import com.mongodb.client.model.Updates;
import com.mongodb.client.model.Filters;
import java.util.Date;

var result = inventory.updateOne(
    Filters.and(
        Filters.eq("tenantId", "shop-a"),
        Filters.eq("sku", "SKU-01")
    ),
    Updates.combine(
        Updates.setOnInsert("available", 0L),
        Updates.setOnInsert("createdAt", new Date()),
        Updates.currentDate("updatedAt")
    ),
    new UpdateOptions().upsert(true)
);

if (result.getUpsertedId() != null) {
    // Lệnh đã insert document mới.
} else if (result.getMatchedCount() == 1L) {
    // Lệnh khớp document tồn tại.
}
~~~

**Không dùng `$set` và `$setOnInsert` trên cùng một đường field trong một update** nếu chúng gây xung đột đường cập nhật. Chọn rõ field nào chỉ gán lúc tạo và field nào cập nhật ở cả hai nhánh.

### 9.1. Upsert không tự giải quyết race uniqueness

Nếu hai request cùng thấy “chưa có record” và đều upsert theo khóa logic, một số tình huống có thể dẫn đến **duplicate key error** hoặc bị xử lý theo các quy tắc cạnh tranh của MongoDB. Unique index phù hợp là nền tảng để tránh hai bản ghi trùng định danh; nhưng service vẫn cần **phân loại DuplicateKeyException**, đọc lại theo key và so sánh ý định.

Đừng viết `catch duplicateKey -> return success` cho mọi trường hợp. Có thể một client khác đã tạo record với **dữ liệu hoặc operation ID khác**. Khi đó cần Conflict hoặc quy trình đối soát, không tự ghi nhận một quyết định chưa hề được chính command thực hiện.

Upsert trên filter không có trường định danh ổn định hoặc không có index có thể vừa tốn kém vừa khó bảo vệ tính duy nhất. Nên chọn trường equality/unique được kiểm chứng để target đúng document.

### 9.2. Thận trọng với upsert làm tăng số lượng ngoài ý muốn

Ví dụ service muốn tăng số lượng SKU nếu đã có, tạo mới với mặc định nếu chưa có. Nếu lệnh được retry sau timeout hoặc nhiều writer cạnh tranh, `$inc` có thể tăng thêm lần nữa khi document đã được insert trước đó. Một UPSERT thành công ở lần thử đầu nhưng mất ACK không phải bằng chứng chưa tạo. Với nghiệp vụ quan trọng, dùng **operation ID và decision record** hoặc thiết kế command idempotent thay vì lặp update không có giới hạn.

## 10. Aggregation pipeline update: tính giá trị mới từ field hiện có

MongoDB có thể nhận **pipeline** làm update argument ở những phiên bản hỗ trợ, cho phép dùng biểu thức aggregation để tính field mới từ giá trị trong cùng document. Khác với document update truyền thống:

~~~javascript
// Update kiểu operator: tăng một lượng cố định.
{ $inc: { quantity: 2 } }
~~~

Trong pipeline, `$set` là một **stage** và expression có thể tham chiếu field bằng chuỗi bắt đầu `$`:

~~~javascript
db.orders.updateOne(
  {
    _id: "order-91",
    tenantId: "shop-a",
    version: NumberLong(7)
  },
  [
    {
      $set: {
        total: {
          $add: ["$total", NumberDecimal("5000.00")]
        },
        version: {
          $add: ["$version", NumberLong(1)]
        }
      }
    }
  ]
);
~~~

Tổng tiền và version được tính từ giá trị hiện tại của document khi update được áp dụng. Điều kiện `version: 7` vẫn giúp tránh lost update từ hai client cùng đọc version cũ. Tuy nhiên cần kiểm tra **kiểu BSON** (`total` là Decimal128, `version` là Int64), field thiếu/null và miền số; không dùng pipeline để âm thầm chuyển tiền qua Double.

Java Sync Driver có overload `updateOne(filter, List<? extends Bson> updatePipeline)`:

~~~java
import org.bson.Document;
import org.bson.conversions.Bson;
import org.bson.types.Decimal128;
import java.math.BigDecimal;
import java.util.List;

List<Bson> pipeline = List.of(
    new Document("$set", new Document()
        .append("total", new Document("$add", List.of(
            "$total",
            new Decimal128(new BigDecimal("5000.00"))
        )))
        .append("version", new Document("$add",
            List.of("$version", 1L))))
);

orders.updateOne(
    Filters.and(
        Filters.eq("_id", "order-91"),
        Filters.eq("version", 7L)
    ),
    pipeline
);
~~~

Pipeline update chỉ hỗ trợ **tập stage được MongoDB cho phép cho update** (không phải mọi stage aggregation). Hãy xác minh theo phiên bản server/driver. Nếu muốn gán một chuỗi literal bắt đầu bằng `$` trong pipeline, cần dùng cơ chế như `$literal` khi thích hợp, tránh để MongoDB hiểu đó là tham chiếu field.

### 10.1. Khi nào không nên dùng pipeline?

Nếu chỉ cần `$set` field hoặc `$inc` một lượng cố định, update operator truyền thống đơn giản hơn, ít khả năng nhầm expression, dễ đọc và có thể tối ưu tốt. Pipeline phù hợp khi field mới là **biểu thức phụ thuộc giá trị hiện có**, ví dụ tính lại field tổng hợp trong một document, chuẩn hóa một giá trị hoặc cập nhật dựa trên nhiều field.

Không mở rộng pipeline thành một “transaction” bên ngoài document. Nếu tổng tiền phụ thuộc vào dữ liệu nằm ở collection khác hoặc ở Redis/Cassandra, cần thiết kế ranh giới quyết định và nhất quán khác.

## 11. Kết hợp cập nhật field và mảng theo một điều kiện nghiệp vụ

Một thao tác phổ biến là đổi trạng thái đơn từ `NEW` sang `PACKING`, đồng thời cập nhật `version`, `updatedAt` và đánh dấu các item cần đóng gói.

~~~javascript
db.orders.updateOne(
  {
    _id: "order-91",
    tenantId: "shop-a",
    status: "NEW",
    version: NumberLong(7)
  },
  {
    $set: {
      status: "PACKING",
      "items.$[].packingRequired": true
    },
    $inc: { version: NumberLong(1) },
    $currentDate: { updatedAt: true }
  }
);
~~~

Nếu filter không khớp, **toàn bộ thao tác không áp dụng cho document**. Nếu khớp, field trạng thái, các item và version được cập nhật nguyên tử **trong document đó**. Nếu `items` không phải một mảng hợp lệ hoặc field cần thiết bị sai kiểu, MongoDB có thể báo lỗi; validation/schema migration phải bảo đảm dữ liệu đầu vào hợp lệ trước khi chạy lệnh.

Việc có nhiều toán tử trong một lệnh không thay thế **quy tắc chuyển trạng thái** của nghiệp vụ. Ví dụ không được cho `CANCELLED -> PACKING` chỉ bằng cách nới filter thành `_id`.

### 11.1. Dùng `matchedCount` để quyết định xử lý tiếp

~~~java
var result = orders.updateOne(
    Filters.and(
        Filters.eq("_id", orderId),
        Filters.eq("tenantId", tenantId),
        Filters.eq("status", "NEW"),
        Filters.eq("version", expectedVersion)
    ),
    Updates.combine(
        Updates.set("status", "PACKING"),
        Updates.set("items.$[].packingRequired", true),
        Updates.inc("version", 1L),
        Updates.currentDate("updatedAt")
    )
);

if (!result.wasAcknowledged()) {
    throw new IllegalStateException("Write was not acknowledged");
}
if (result.getMatchedCount() == 1L) {
    // Chuyển trạng thái đã được xác nhận theo write policy.
} else {
    // Đọc lại từ nguồn có thẩm quyền, phân loại NotFound/Conflict/Idempotent.
}
~~~

Ở đây nên dùng **một write có điều kiện** thay vì `findOne` rồi `updateOne` chỉ có `_id`. Cả hai cách có thể đọc cùng dữ liệu trước khi một người cập nhật; chỉ trường hợp có predicate tại thời điểm ghi mới bảo vệ được race.

## 12. Java Repository: ánh xạ kết quả thành tình huống có nghĩa

Một repository nên truyền điều kiện một cách tường minh. Ví dụ DTO đầu vào:

~~~java
record ChangeStatus(
    String tenantId,
    String orderId,
    long expectedVersion,
    String nextStatus
) {}

enum WriteOutcome {
    UPDATED,
    NOT_APPLIED
}
~~~

Adapter có thể trả:

~~~java
import com.mongodb.client.MongoCollection;
import com.mongodb.client.model.Filters;
import com.mongodb.client.model.Updates;
import org.bson.Document;
import java.util.Objects;

final class MongoOrderWriter {
    private final MongoCollection<Document> orders;

    MongoOrderWriter(MongoCollection<Document> orders) {
        this.orders = Objects.requireNonNull(orders);
    }

    WriteOutcome changeStatus(ChangeStatus command) {
        Objects.requireNonNull(command);
        var filter = Filters.and(
            Filters.eq("_id", command.orderId()),
            Filters.eq("tenantId", command.tenantId()),
            Filters.eq("version", command.expectedVersion()),
            Filters.eq("status", "NEW")
        );
        var update = Updates.combine(
            Updates.set("status", command.nextStatus()),
            Updates.inc("version", 1L),
            Updates.currentDate("updatedAt")
        );

        var result = orders.updateOne(filter, update);
        if (!result.wasAcknowledged()) {
            throw new IllegalStateException("Unacknowledged update");
        }
        return result.getMatchedCount() == 1L
            ? WriteOutcome.UPDATED
            : WriteOutcome.NOT_APPLIED;
    }
}
~~~

`NOT_APPLIED` là kết quả **của điều kiện ghi**, chưa phải “order không tồn tại”. Service cần tra lại khi cần phân biệt:

- `NotFound`: không có order trong tenant.
- `VersionConflict`: có order nhưng version đã đổi.
- `BusinessConflict`: trạng thái không còn cho phép chuyển.
- `AlreadyDone`: có bằng chứng lệnh **cùng operationId** đã commit.

Đoạn adapter không bắt mọi exception MongoDB rồi chuyển thành `NOT_APPLIED`. Timeout, không kết nối được, lỗi xác thực, lỗi codec hoặc duplicate key trong workflow khác phải đi theo **đường lỗi riêng**. Nếu caller yêu cầu update idempotent, cần thêm operation ID/decision ledger; ví dụ trên chỉ thể hiện OCC.

### 12.1. Chọn đúng phương thức theo dữ liệu cần trả

Nếu chỉ cần biết lệnh có khớp không, dùng `updateOne` và kiểm tra `UpdateResult`. Nếu cần DTO sau update từ **chính thao tác nguyên tử**, `findOneAndUpdate(... ReturnDocument.AFTER)` phù hợp. Không gọi `findOne` riêng rồi giả định đó chắc chắn là trạng thái ngay sau update: một writer khác có thể sửa document giữa hai lệnh.

Nếu cần update nhiều document nhưng muốn **all-or-nothing**, phải đánh giá MongoDB multi-document transaction (phạm vi/giới hạn, session, read/write concerns, latency và khả năng retry). `updateMany` hay `bulkWrite` một mình không thay thế transaction.

## 13. Retry, idempotency và kết quả ghi không xác định

Trong ứng dụng phân tán, kết quả ghi không chỉ là “updated” hoặc “không updated”. Nếu client nhận timeout **sau khi server đã thực thi update**, thao tác có thể đã được commit; client không thể suy ra điều ngược lại chỉ vì chưa thấy ACK.

~~~text
Java                  MongoDB
 |  $inc quantity +1      |
 | ---------------------> |
 |                        | đã tăng thành công
 |       ACK              |
 | <----- X mất mạng ---- |
 |
 | Timeout, gửi lại cùng $inc?
 |                        | có nguy cơ tăng thêm lần nữa
~~~

Phân biệt ba trường hợp:

| Kết quả | Bằng chứng | Cách xử lý |
| --- | --- | --- |
| **Update đã xác nhận** | `UpdateResult` acknowledged, điều kiện khớp | Trả kết quả theo write policy |
| **Điều kiện không khớp** | `matchedCount=0` trong một kết quả hợp lệ | Đọc lại, phân loại NotFound/Conflict/AlreadyDone |
| **Outcome chưa xác định** | Network timeout, mất phản hồi ở thời điểm có thể đã ghi | Không tự gắn thành NotFound hay Rejected; đối soát theo operation ID |

### 13.1. Retryable writes có phạm vi nhất định

MongoDB Java Driver hỗ trợ **retryable writes** cho một số thao tác và topology phù hợp. Nó có thể xử lý những lỗi tạm thời ở tầng driver, nhưng không phải mọi update hay mọi workflow đều được tự động retry. Đặc biệt, logic nghiệp vụ gồm:

~~~text
1. update MongoDB
2. ghi Redis
3. publish event
4. gọi dịch vụ thanh toán
~~~

không trở thành idempotent chỉ vì Java Driver MongoDB bật retry. Khi service tạo lại `orderId` và gửi yêu cầu mới sau timeout, driver không thể tự biết hai yêu cầu cùng đại diện một ý định nghiệp vụ.

**Nguyên tắc:** với update có tác động cộng dồn như `$inc`, `$push`, hoặc tạo record thanh toán, hãy dùng một **operationId/idempotency key** bất biến qua các lần thử, kèm cơ chế lưu quyết định trong ranh giới có thể bảo vệ tính duy nhất/atomicity.

### 13.2. Đọc lại bằng version không thay thế operation ID

Nếu `$inc` version từ 7 lên 8 và client timeout, lần đọc sau thấy version 8. Có thể do:

1. Chính request vừa rồi đã thành công.
2. Một request khác đã tăng version.
3. Có nhiều thao tác khác đã diễn ra khiến version hiện tại khác.

Vì vậy **version mới không đủ chứng minh lệnh trước đã commit**. Một order/payment command nên lưu `operationId` cùng bản ghi quyết định theo cách có thể tra cứu. Với command đã được quyết định, retry cùng ID phải trả lại cùng kết quả, không tự tạo một quyết định mới.

### 13.3. Không retry mọi conflict đến vô hạn

Một ứng dụng có thể được thiết kế để:

- Khi `version` không khớp: **đọc lại**, kiểm tra rule, thử thêm tối đa một số lần hữu hạn nếu invariant vẫn cho phép.
- Khi `status` đã trở thành `PAID`: không cố đổi sang `CANCELLED` nếu luật cấm; trả business conflict.
- Khi lệnh vừa được xác nhận bằng operation ID: trả kết quả cũ, **không ghi lại**.
- Khi MongoDB không sẵn sàng: retry có giới hạn/deadline, tránh retry storm; không biến lỗi mạng thành 404.
- Khi kết quả commit không rõ: trả trạng thái `INDETERMINATE`/cơ chế tra cứu, không tuyên bố không thành công.

Nếu driver cũng có retry riêng, budget tổng ở tầng service và gateway cần tính đến số attempts thực tế bên dưới. Không nên bọc mọi lệnh `updateOne` trong ba vòng retry lồng nhau.

## 14. Index, hiệu năng và giới hạn của mô hình cập nhật

Điều kiện update có tốt đến đâu về logic cũng cần **đường tìm kiếm hiệu quả**. Ví dụ:

~~~javascript
db.orders.updateOne(
  {
    tenantId: "shop-a",
    customerId: "customer-12",
    status: "NEW"
  },
  { $set: { status: "PACKING" } }
);
~~~

Nếu có hàng triệu document khớp, `updateOne` chỉ sửa **một document khớp**, không có nghĩa “đúng đơn hàng mà người dùng mong muốn”. Để update một aggregate, nên dùng **khóa duy nhất** (ví dụ `_id` hoặc cặp `tenantId/orderId` có unique constraint) và điều kiện nghiệp vụ đi kèm.

### 14.1. Chỉ mục hỗ trợ tìm document, không thay tính đúng đắn

| Trường hợp | Thiết kế phù hợp | Rủi ro nếu bỏ qua |
| --- | --- | --- |
| Sửa một order theo `_id` | Index `_id` mặc định, thêm tenant vào filter để kiểm soát quyền | Thiếu tenant filter có thể sửa dữ liệu tenant khác |
| Tìm theo `(tenantId, orderId)` | Unique compound index nếu đó là khóa logic | Upsert đồng thời có thể tạo trùng |
| Update nhiều order theo status/ngày | Index theo filter thật; xem `explain` và số document khớp | `updateMany` quét/làm thay đổi quá nhiều document |
| Sửa array item theo `items.sku` | Multikey index có thể giúp tìm document chứa SKU | Không làm thao tác sửa **bên trong mảng lớn** trở nên miễn phí |
| Cập nhật một khóa nóng | Tối ưu aggregate, giảm contention hoặc đổi mô hình dữ liệu | Nhiều request tranh một document gây latency lớn |
| Sharded collection | Filter cần hỗ trợ định tuyến theo shard key khi cần targeted write | Query có thể fan-out hoặc có các hạn chế ghi/upsert theo topology |

Đừng thêm index chỉ vì một update có field trong filter; index tốn storage và **chi phí duy trì mỗi lần ghi**. Phải đo workload gồm đọc và ghi. Index trên array là **multikey index**; nếu có nhiều phần tử, kích thước index có thể tăng đáng kể, và việc update array có thể đòi hỏi cập nhật nhiều index entries.

Trong MongoDB sharded cluster, điều kiện target shard, quy tắc unique index và upsert có các hạn chế phụ thuộc version/server topology. Hãy đối chiếu cấu hình thật; không suy rằng một lệnh update theo `_id` luôn chạy giống hệt giữa single replica set và sharded deployment.

### 14.2. Mảng lớn và update quá thường xuyên

Nếu mọi request thêm event vào `orders.events`, kích thước document sẽ tăng dần, đồng thời tất cả request cùng ghi vào **một document**. Khi số event lớn, cần cân nhắc:

1. Tách event thành collection riêng với `orderId` và sequence/event ID.
2. Giữ trong Order chỉ các trạng thái **aggregate** cần đọc thường xuyên.
3. Dùng top-N array/summary nếu đó chỉ là cache hiển thị, **không thay thế event log có thẩm quyền**.
4. Đặt giới hạn số phần tử, kích thước và tần suất update; cảnh báo trước khi chạm giới hạn BSON.
5. Đo p95/p99 write latency, write conflicts, index cost và kích thước document.

Không phải vì `$push` là atomic mà mọi thiết kế “append vô hạn vào một array” đều mở rộng tuyến tính theo số request.

## 15. Validation, bảo mật và phạm vi được cập nhật

MongoDB update operators là **cơ chế sửa dữ liệu**, không tự xác thực toàn bộ ý định nghiệp vụ của client. Một API:

~~~json
{
  "field": "status",
  "value": "PAID"
}
~~~

không nên được chuyển mù quáng thành `Updates.set(field, value)`. Nếu client có quyền chọn tên field, nó có thể thử sửa `tenantId`, `version`, field quản trị hoặc dữ liệu giá/tiền mà server phải tính.

### 15.1. Allowlist field và ngữ nghĩa PATCH

Lớp service nên:

- **Xác thực actor và tenant**, lấy tenant từ ngữ cảnh đáng tin cậy.
- Chỉ cho phép cập nhật những field được công bố; từ chối field lạ.
- Phân biệt **field không có trong request** với **yêu cầu gán null** và **yêu cầu xóa field**.
- Kiểm tra kiểu, miền giá trị, độ dài String, dạng UUID, Decimal128, scale, enum và kích thước array.
- Bảo vệ invariant trong **filter + update nguyên tử**, thay vì chỉ validate trên snapshot đọc trước.
- Không cho client chỉnh `version` trực tiếp; version phải được server tăng theo quy tắc.
- Với audit fields như `updatedAt`, dùng chính sách thời gian server/client được định nghĩa, tránh người dùng tùy ý ghi đè.

### 15.2. Collection-level schema validation

MongoDB hỗ trợ collection validators, bao gồm những ràng buộc kiểu/shape theo `$jsonSchema` trong phạm vi tính năng hỗ trợ. Validator có thể từ chối update tạo document không hợp lệ, nhưng **không thay thế** kiểm tra authorization hay ràng buộc nghiệp vụ xuyên nhiều document.

Ví dụ minh họa một phần schema:

~~~javascript
db.runCommand({
  collMod: "orders",
  validator: {
    $jsonSchema: {
      bsonType: "object",
      required: ["tenantId", "status", "version"],
      properties: {
        tenantId: { bsonType: "string" },
        status: { enum: ["NEW", "PACKING", "PAID", "CANCELLED"] },
        version: { bsonType: "long" },
        items: { bsonType: "array" }
      }
    }
  }
});
~~~

Đoạn lệnh phục vụ **môi trường học tập** và giả định collection đã tồn tại; không chạy trực tiếp trên production khi chưa kiểm tra dữ liệu cũ, tác động của validator và quyền thay đổi schema. Kiểu `long` đòi hỏi field version lưu dạng BSON Int64; nếu bản cũ lưu Int32, validator có thể làm lộ dữ liệu không tương thích cần migration.

Validator bảo vệ shape, nhưng không tự chứng minh transition `PAID -> CANCELLED` là hợp lệ. Các trạng thái chuyển cần được kiểm tra ở service và/hoặc điều kiện update.

## 16. Xử lý lỗi và kết quả API

Một lệnh `updateOne` có thể kết thúc theo nhiều cách:

| Tình huống | Dấu hiệu | Hành vi đề xuất |
| --- | --- | --- |
| Update khớp và thay đổi dữ liệu | `matchedCount=1` và `modifiedCount=1` khi đã ACK | Trả kết quả đã cập nhật |
| Update khớp nhưng không thay đổi | `matchedCount=1`, `modifiedCount=0` | Có thể là no-op/idempotent set; không đồng nhất với NotFound |
| Filter không khớp | `matchedCount=0` | Đọc lại để phân loại NotFound/VersionConflict/BusinessConflict |
| Upsert đã insert | `upsertedId != null` | Trả trạng thái tạo mới khi hợp đồng cho phép |
| Vi phạm unique index | Duplicate key exception | Đối soát ID/operationId; không tự coi mọi duplicate là thành công |
| Kiểu dữ liệu sai, array path sai, validator từ chối | Exception từ MongoDB | Báo lỗi dữ liệu/schema hoặc request sai; không retry mù quáng |
| Timeout/mất kết nối sau gửi write | Exception/tín hiệu không có ACK đáng tin cậy | Đối soát kết quả, dùng idempotency/operation ID |
| Không đủ điều kiện ghi theo write concern | Write concern error/exception | Không tuyên bố durable success; xác minh theo hợp đồng |
| Thiếu quyền | Authentication/authorization error | Chặn và xử lý quyền; không retry tự động |

HTTP response phụ thuộc API:

- `200 OK` hoặc `204 No Content` khi update được xác nhận và không cần trả body.
- `404 Not Found` khi **đã xác minh** document không tồn tại hoặc không thể truy cập theo scope; không dùng 404 cho MongoDB timeout.
- `409 Conflict` cho business conflict; `412 Precondition Failed` phù hợp khi dùng `If-Match`/ETag cho OCC theo HTTP.
- `400 Bad Request` hoặc lỗi validation thích hợp khi input sai kiểu/miền.
- `503 Service Unavailable` hay 5xx phù hợp cho lỗi hạ tầng; với kết quả ghi mơ hồ phải có cơ chế tra cứu operation ID thay vì kết luận thành công/thất bại vô căn cứ.

Một `UpdateResult` là kết quả của **database operation**; nó không tự đảm bảo email đã gửi, Redis cache đã làm mới hay Cassandra/Neo4j projection đã đồng bộ. Những phần đó cần cơ chế event/outbox và idempotent consumer khi ứng dụng yêu cầu.

## 17. Kiểm thử cập nhật trường, mảng và concurrency

Một bộ kiểm thử đáng tin cậy cần chạy với **MongoDB server và Java driver đúng cấu hình dự kiến**, không chỉ mock `UpdateResult`. Các bài toán quan trọng:

| Ca kiểm thử | Dữ liệu/điều kiện | Kết quả đúng |
| --- | --- | --- |
| `$set` nested path | `shipping` có cả city/addressLine | Chỉ city đổi, addressLine giữ nguyên |
| `$set` toàn object | Gán `shipping = {city}` | Các field con ngoài object mới không còn; test xác nhận đây là ý định |
| `$unset` so với null | Field coupon có/không có | Phân biệt `containsKey` với giá trị `null` |
| `$inc` trên số | version Int64 | Tăng đúng một lần, giữ kiểu số mong đợi |
| `$inc` trên null/String | Field sai kiểu | Có lỗi hoặc bị chặn bởi validation, không âm thầm cho kết quả sai |
| `$push` | Tag đã có | Có thể xuất hiện trùng |
| `$addToSet` | Tag đã có | Không thêm bản sao mới, không tự dọn trùng lịch sử |
| `$pull` | Hai phần tử cùng SKU | Xóa **tất cả** phần tử khớp, nếu đó đúng ý định |
| `$elemMatch` + `$` | Nhiều item khác quantity | Chỉ giảm phần tử có đúng SKU và đủ quantity |
| `$[]` | Array nhiều item | Mọi phần tử được cập nhật |
| `$[identifier]` | Item A/B cùng document | Chỉ các item khớp `arrayFilters` được sửa |
| `arrayFilters` không khớp | Document tồn tại nhưng không item phù hợp | Không nhầm `matchedCount` với số phần tử đã cập nhật |
| `upsert` đồng thời | Hai writer cùng tạo khóa logic | Unique index bảo vệ không trùng; exception được phân loại |
| OCC concurrent | Hai writer dùng version 7 | Chỉ một cập nhật có điều kiện thắng; request thua không ghi đè |
| Read–modify–write không có filter | Hai writer ghi theo dữ liệu cũ | Test chứng minh nguy cơ lost update |
| Ghi sau timeout | Cắt ACK sau khi DB có thể ghi | Không nhân đôi `$inc`/`$push` nhờ idempotency |
| Validator và key lạ | Sai schema, tên field ngoài allowlist | Bị từ chối rõ ràng |
| Đọc qua secondary | Read preference cho phép lag | Không giả định luôn thấy update mới ngay |

### 17.1. Thử hai client tranh một version

Pseudocode Java minh họa dùng hai luồng cùng bắt đầu với `expectedVersion=7`:

~~~java
import java.util.concurrent.Callable;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

// Trước test: seed order-91 với status=NEW, version=7L.
CountDownLatch start = new CountDownLatch(1);
ExecutorService executor = Executors.newFixedThreadPool(2);

Callable<Long> attempt = () -> {
    start.await();
    return orders.updateOne(
        Filters.and(
            Filters.eq("_id", "order-91"),
            Filters.eq("status", "NEW"),
            Filters.eq("version", 7L)),
        Updates.combine(
            Updates.set("status", "PAID"),
            Updates.inc("version", 1L))
    ).getMatchedCount();
};

try {
    Future<Long> first = executor.submit(attempt);
    Future<Long> second = executor.submit(attempt);
    start.countDown();

    long successfulUpdates = first.get() + second.get();
    if (successfulUpdates != 1L) {
        throw new AssertionError("Expected exactly one CAS winner");
    }
} finally {
    executor.shutdown();
}
~~~

Nếu test đúng dữ liệu khởi tạo, chỉ một trong hai lệnh có thể khớp `version=7` và `status=NEW`; lệnh còn lại thấy điều kiện đã thay đổi. Test này **không mô phỏng** replica failover, ambiguous commit hay side effect ngoài MongoDB. Để kiểm chứng các tình huống đó phải có integration/fault-injection test với replica set/sharded cluster tương ứng, timeout và quy trình idempotency.

### 17.2. Assertions nên đánh giá dữ liệu, không chỉ kết quả lệnh

Sau mỗi test, đọc lại document và xác nhận:

- `status` chỉ thay theo transition cho phép, `version` tăng đúng và không bỏ cập nhật hợp lệ.
- `items` có số phần tử và SKU đúng, không có `null` do dùng sai `$unset`, không vô tình xóa nhiều item.
- Tổng tiền là Decimal128/số nguyên có scale đúng; không chuyển sang Double.
- Dữ liệu tenant khác không thay đổi; field audit không bị client ghi đè.
- Chạy lệnh lần hai theo idempotency contract không tạo event/payment/array item thứ hai.
- Với upsert, unique index thực sự có trên collection và hai writer không tạo bản ghi trùng.

## 18. Bài tập vận dụng: API quản lý đơn hàng

Thiết kế ba endpoint Java dùng MongoDB làm nguồn của đơn hàng:

~~~text
PATCH  /orders/{id}/shipping
POST   /orders/{id}/items/{sku}/increase
POST   /orders/{id}/confirm
~~~

Điều kiện nghiệp vụ: cùng một `tenantId` chỉ có một đơn theo ID; đơn `NEW` mới được sửa giỏ hàng; xác nhận chuyển trạng thái sang `PAID` chỉ khi tổng tiền và các mặt hàng hợp lệ; mọi update quan trọng phải chống lost update và không nhân đôi sau retry.

**Yêu cầu thực hiện:**

1. Tạo document mẫu có `version = 7L`, `shipping` gồm ba field, `tags`, `items` có hai item và `total` Decimal128. Kiểm tra phép `$set: {"shipping.city": ...}` so với `$set: {shipping: {...}}`.
2. Viết `updateOne` có filter `_id`/`tenantId`/`status=NEW`/`version=7` để sửa địa chỉ và tăng version trong một thao tác; giải thích ý nghĩa `matchedCount=0` và `modifiedCount=0`.
3. Dùng `$push`, `$addToSet`, `$pull` để thêm/xóa tag; thử mảng có tag trùng trước đó và nêu kết quả của từng operator.
4. Dùng `$elemMatch` cùng `items.$.quantity` để giảm một item nếu còn lượng; tạo hai item có quantity khác nhau để kiểm chứng điều kiện thuộc đúng phần tử.
5. Dùng `$[item]` và `arrayFilters` đánh dấu các item có `sku` thuộc một danh sách. Thử trường hợp không item nào khớp và giải thích `matchedCount` khác `modifiedCount`.
6. Tạo inventory bằng `upsert` và `$setOnInsert`; thêm unique index theo `(tenantId, sku)`; thử hai client cùng upsert và xử lý duplicate key theo dữ liệu hiện có.
7. Viết cập nhật pipeline tính `total` mới từ giá trị cũ mà không đổi qua `double`. Xác minh kiểu BSON và số chữ số sau round-trip.
8. Thiết kế API confirm có `operationId`, so sánh OCC version, phân loại `Committed`/`Conflict`/`Indeterminate` khi ACK mất, và không gửi email trong vòng retry có thể thực thi lại.
9. Chạy thử hai luồng cùng cập nhật version 7; kiểm tra chỉ một winner và dữ liệu tenant khác giữ nguyên.
10. Đo latency và số document/index entries phải đọc của update có điều kiện với collection lớn; giải thích khi nào nên tách `items` sang collection khác.

Đáp án tốt không chỉ chạy được một lệnh update, mà còn chứng minh **đúng document**, **đúng phần tử mảng**, **đúng điều kiện tại thời điểm ghi** và **đúng hành vi khi xung đột/mất phản hồi**.

## 19. Quy tắc ghi nhớ

Để cập nhật an toàn trong MongoDB, trước tiên xác định **đơn vị dữ liệu và bất biến nghiệp vụ**, sau đó dùng **toán tử phù hợp**: `$set`/`$unset` cho field, `$inc` cho thay đổi số có điều kiện, `$push`/`$addToSet`/`$pull` cho mảng, `$`/`$[]`/`$[identifier]` cho phần tử mảng và `$setOnInsert` cho nhánh insert của upsert.

Đối với concurrent updates, **đặt điều kiện trong filter của chính thao tác ghi**, thường gồm định danh, tenant, trạng thái và version. Đọc lại khi filter không khớp để phân biệt NotFound với Conflict; không chuyển timeout thành NotFound và không lặp non-idempotent updates mà chưa có bằng chứng an toàn.

Trong ứng dụng Java dùng MongoDB cùng Redis, Cassandra và Neo4j, một update nguyên tử trên **một MongoDB document** chỉ xác nhận thay đổi ở phạm vi đó. Đồng bộ cache, read model và graph cần cơ chế sự kiện/idempotency riêng; khi update vượt qua nhiều document hoặc kho dữ liệu, phải đánh giá transaction hay workflow có thể phục hồi. **Một thao tác cập nhật tốt không chỉ sửa đúng giá trị mà còn bảo vệ được ý nghĩa của dữ liệu dưới cạnh tranh đồng thời và lỗi phân tán.**

### Tài liệu chính thức để đối chiếu cú pháp theo phiên bản

- [MongoDB — Atomicity and Transactions](https://www.mongodb.com/docs/manual/core/write-operations-atomicity/): ranh giới nguyên tử và điều kiện khi ghi đồng thời.
- [MongoDB — Update Operators](https://www.mongodb.com/docs/manual/reference/operator/update/): các toán tử field, array và hành vi cập nhật.
- [MongoDB — Positional Operator `$`](https://www.mongodb.com/docs/manual/reference/operator/update/positional/): phần tử đầu tiên khớp query.
- [MongoDB — Filtered Positional Operator `$[identifier]`](https://www.mongodb.com/docs/manual/reference/operator/update/positional-filtered/): `arrayFilters` và giới hạn.
- [MongoDB Java Sync Driver — Updates Builders](https://www.mongodb.com/docs/drivers/java/sync/current/builders/updates/): ví dụ `Filters`/`Updates` trong Java.
