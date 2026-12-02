# Cơ sở dữ liệu, collection, tài liệu BSON và định danh _id

## 1. MongoDB tổ chức dữ liệu như thế nào?

Trong ứng dụng Java bán hàng, ta thường cần lưu khách hàng, sản phẩm và đơn hàng. Với MongoDB, dữ liệu được biểu diễn thành các **document** có cấu trúc trường–giá trị linh hoạt, nhóm trong **collection**, và các collection thuộc một **database**. Đây là nền tảng của phần **MongoDB căn bản** trong module **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS**, nơi ứng dụng Java học cách truy cập NoSQL dạng document, key-value, wide-column, graph qua MongoDB, Redis, Cassandra và Neo4j, đồng thời đánh giá thiết kế đọc/ghi, chỉ mục, giao dịch, nhất quán, mở rộng và xử lý lỗi.

Một ví dụ:

~~~javascript
// Collection commerce.orders
{
  _id: ObjectId("6749d7a1234567890abcde01"),
  tenantId: "TENANT-A",
  orderNumber: "ORD-2026-001",
  status: "PAID",
  customer: {
    customerId: "C-19",
    displayName: "Minh"
  },
  items: [
    { sku: "BOOK-01", quantity: 2, unitPriceMinor: NumberLong("120000") },
    { sku: "PEN-02",  quantity: 1, unitPriceMinor: NumberLong("15000") }
  ],
  totalMinor: NumberLong("255000"),
  createdAt: ISODate("2026-11-29T03:00:00Z")
}
~~~

Document này là một **giá trị BSON**, không chỉ là chuỗi JSON. Nó có trường `_id` để nhận diện một bản ghi trong collection, các trường lồng nhau như `customer`, mảng `items` và kiểu thời gian, số nguyên 64-bit do BSON hỗ trợ.

Mục tiêu sau bài:

1. Phân biệt database, collection, document, field và đường dẫn field lồng nhau.
2. Hiểu BSON khác JSON; chọn đúng kiểu cho số, ngày, ObjectId, UUID, giá trị null và mảng.
3. Biết cách MongoDB gán và kiểm tra `_id`, tính duy nhất, tính bất biến và những sai lầm khi chọn khóa.
4. Viết các thao tác cơ bản bằng `mongosh` và MongoDB Java Sync Driver mà không trộn kiểu ID hoặc ghép truy vấn từ đầu vào không tin cậy.
5. Thiết kế một document đơn giản có giới hạn kích thước, chỉ mục và cơ chế schema validation phù hợp.

## 2. Tầng cấu trúc: database → collection → document

~~~mermaid
flowchart TD
    CL["MongoDB deployment\nstandalone / replica set / sharded cluster"]
    DB["Database: commerce"]
    C1["Collection: orders"]
    C2["Collection: products"]
    C3["Collection: customers"]
    D1["Document: _id=ObjectId(...)\norderNumber=ORD-001"]
    D2["Document: _id=ObjectId(...)\norderNumber=ORD-002"]
    CL --> DB
    DB --> C1
    DB --> C2
    DB --> C3
    C1 --> D1
    C1 --> D2
~~~

### 2.1. Database là phạm vi namespace

Một **database** là nhóm các collection và đối tượng quản trị liên quan. Ví dụ database `commerce` chứa `orders`, `customers` và `products`; database `analytics` có thể chứa các collection dẫn xuất cho báo cáo.

Trong `mongosh`:

~~~javascript
use commerce
db.getName()
db.getCollectionNames()
~~~

Lệnh `use commerce` **chuyển ngữ cảnh shell**, không nhất thiết ngay lập tức tạo database vật lý có dữ liệu. Trong các tình huống thông thường, database/collection chưa tồn tại có thể được tạo khi thao tác tạo collection hoặc ghi đầu tiên thành công. Vì vậy `show dbs` không hiển thị một tên vừa `use` nhưng chưa có dữ liệu không đồng nghĩa với lỗi kết nối.

Database không phải “một transaction lớn” hoặc “một file chứa các bảng”. Chọn database theo nhu cầu quản trị, phân quyền, môi trường và ranh giới dữ liệu, không chọn ngẫu nhiên theo mỗi HTTP request.

### 2.2. Collection tương tự bảng nhưng không đồng nghĩa bảng quan hệ

Collection là nơi chứa **các document** cùng mục đích. Chẳng hạn:

| Database | Collection | Document đại diện | Truy vấn điển hình |
|---|---|---|---|
| `commerce` | `orders` | Một đơn hàng, khách và danh sách mặt hàng tại thời điểm đặt | Tìm đơn theo ID, khách hàng, trạng thái |
| `commerce` | `products` | Một sản phẩm và thuộc tính đang có hiệu lực | Tìm theo SKU, danh mục, giá |
| `commerce` | `customers` | Một khách hàng và thông tin hồ sơ | Đọc theo customer ID |
| `commerce` | `order_events` | Một sự kiện thay đổi của đơn hàng | Đọc lịch sử theo order ID và thời gian |

Không như bảng SQL với lược đồ cột cố định theo mặc định, collection thông thường có thể chứa các document khác cấu trúc. Điều này giúp phát triển schema linh hoạt, nhưng **không** có nghĩa nên bỏ validation hoặc để mọi writer ghi trường và kiểu tùy ý.

MongoDB cũng có các loại collection và tính năng chuyên biệt như time-series, capped collection, view và collection có validator; những loại này có quy tắc sử dụng khác collection thông thường. Bài này dùng **collection thông thường** để học nền tảng.

### 2.3. Document là đơn vị dữ liệu hình cây

Một document gồm các cặp **field name → BSON value**:

~~~javascript
{
  _id: ObjectId("6749d7a1234567890abcde01"),
  status: "PENDING",
  shippingAddress: {
    city: "Hà Nội",
    countryCode: "VN"
  },
  tags: ["gift", "priority"],
  paidAt: null
}
~~~

Ở đây:

- `status` là trường chuỗi.
- `shippingAddress` là **embedded document** chứa các trường con.
- `tags` là **BSON array**.
- `paidAt: null` nghĩa là trường hiện diện với giá trị null; khác với trường **không tồn tại**, dù một số kiểu query có thể khớp cả hai nếu không đặt điều kiện chặt.
- `_id` là trường định danh đặc biệt.

Trong truy vấn, có thể dùng **dotted path** để nói đến trường lồng nhau:

~~~javascript
db.orders.find({
  "shippingAddress.city": "Hà Nội"
});
~~~

Dấu chấm trong query path dùng để đi vào cấu trúc nested. Không nên tự dùng tên field tùy ý chứa dấu chấm hoặc ký tự `$` trong dữ liệu người dùng; một số phiên bản MongoDB cho phép các tên đó trong phạm vi nhất định nhưng chúng có những hạn chế thao tác/index/import. Hãy kiểm soát tên field theo schema thay vì nhận raw key từ client.

### 2.4. Namespace và phân quyền

Một collection có tên đầy đủ dạng `commerce.orders`. Hai collection khác nhau có thể có document cùng `_id` mà không xung đột, ví dụ `commerce.orders` có `_id="X"` và `commerce.products` cũng có `_id="X"`.

Trong hệ đa tenant, chỉ vì collection dùng chung không có nghĩa mọi người dùng được phép truy cập mọi document. Ứng dụng thường cần đưa `tenantId` đã xác thực vào bộ lọc truy vấn và quyết định phân quyền ở tầng nghiệp vụ. `_id` **không phải token bí mật** và không thay thế authorization.

## 3. JSON và BSON: giống cú pháp, khác kiểu dữ liệu

### 3.1. BSON là gì?

**BSON (Binary JSON)** là định dạng nhị phân dạng document mà MongoDB sử dụng để lưu và trao đổi các giá trị có cấu trúc. Nó không phải một file JSON UTF-8 thông thường. BSON hỗ trợ các kiểu không có trong JSON chuẩn như `ObjectId`, `Date`, `Decimal128`, số nguyên 32/64-bit, binary và một số kiểu chuyên biệt.

JSON thông thường chỉ có object, array, string, number, Boolean, null. Khi nhìn dữ liệu từ `mongosh`, những biểu diễn như `ObjectId(...)`, `ISODate(...)`, `NumberLong(...)` là cách **shell trình bày/khởi tạo giá trị**, không phải JSON chuẩn có thể gửi nguyên văn cho API REST.

**Extended JSON (EJSON)** là cách thể hiện giá trị BSON dưới dạng JSON có ký hiệu kiểu:

~~~json
{
  "_id": { "$oid": "6749d7a1234567890abcde01" },
  "createdAt": { "$date": "2026-11-29T03:00:00Z" },
  "totalMinor": { "$numberLong": "255000" }
}
~~~

Đây là ví dụ Extended JSON, không phải REST payload bắt buộc. Nếu API nhận JSON thường từ client, nó có thể dùng chuỗi ISO-8601, UUID và số nguyên theo hợp đồng riêng rồi để tầng Java chuyển sang BSON. Không tự giả định một JSON object chứa `"$oid"` sẽ được mọi JSON parser tự hiểu là `ObjectId`.

### 3.2. Bảng kiểu dữ liệu quan trọng

| Ý nghĩa | BSON type | Java thường dùng | Lưu ý |
|---|---|---|---|
| Chuỗi | String | `String` | Có thể chứa Unicode; phải kiểm tra độ dài và hợp đồng chuẩn hóa |
| Boolean | Boolean | `boolean`/`Boolean` | Phân biệt false với null/không có field |
| Số nguyên 32-bit | Int32 | `int`/`Integer` | Giới hạn ±2,147,483,647 |
| Số nguyên 64-bit | Int64 | `long`/`Long` | Phù hợp nhiều bộ đếm/đơn vị tiền nguyên |
| Số thực nhị phân | Double | `double`/`Double` | Không phù hợp khi yêu cầu thập phân chính xác tuyệt đối |
| Thập phân | Decimal128 | `Decimal128` / `BigDecimal` có chuyển đổi codec | Chú ý precision, scale và khả năng biểu diễn |
| Thời điểm | BSON Date | `java.util.Date` hoặc ánh xạ `Instant` phù hợp | Lưu epoch milliseconds, không lưu timezone gốc |
| ID dạng ObjectId | ObjectId | `org.bson.types.ObjectId` | Kiểu BSON riêng, không phải Java `String` |
| ID dạng UUID | Binary subtype UUID theo convention | `UUID` với codec cấu hình tương ứng | Kiểm tra `UuidRepresentation` khi dùng codec/legacy data |
| Dữ liệu nhị phân | Binary | `byte[]` / `Binary` | Không dùng một document cho blob quá lớn |
| Document lồng nhau | Document | `Document`, POJO, `BsonDocument` | Chú ý schema evolution và kích thước |
| Mảng | Array | `List<T>` và codec tương ứng | Tránh mảng tăng không giới hạn |
| Giá trị null | Null | `null` | Phân biệt với field thiếu trong nghiệp vụ |

**Ví dụ về số tiền:** nếu sản phẩm giá 120.000 VND và ứng dụng quy định giá là **số nguyên đơn vị đồng**, `long priceMinor` là một lựa chọn. Nếu lưu giá có phần thập phân cần chính xác, xem xét `BigDecimal` ↔ `Decimal128` và validate phạm vi. Không dùng `double` để cộng dồn tiền khi hợp đồng không chấp nhận sai số dấu phẩy động.

### 3.3. Kiểu lưu khác kiểu đọc: bẫy âm thầm

~~~javascript
// Cùng ý nghĩa số học trong nhiều phép so sánh, nhưng BSON types khác nhau:
{ count: NumberInt(5) }
{ count: NumberLong("5") }
{ count: NumberDecimal("5.00") }
~~~

MongoDB có quy tắc so sánh giữa các kiểu số, nhưng Java mapping vẫn phải tuân theo kiểu thực được giải mã. Ví dụ `Document.getInteger("count")` không phải giải pháp an toàn nếu document cũ lưu `Long`. Khi migrate schema, hãy chuẩn hóa kiểu hoặc xử lý chuyển đổi có kiểm soát thay vì ép kiểu cứng.

Tương tự, nếu `createdAt` được lưu là BSON Date, filter truyền `"2026-11-29T03:00:00Z"` (chuỗi) không thể được hiểu ngầm thành đúng cùng kiểu Date cho mọi phép toán.

### 3.4. Date, timezone và độ chính xác

MongoDB BSON Date biểu diễn số mili giây tính từ Unix epoch. `ISODate("...Z")` là cách hiển thị ngày UTC trong `mongosh`. Một `Instant` Java có độ chính xác nano giây có thể mất phần dưới mili giây khi chuyển thành BSON Date.

Nếu ứng dụng cần biết múi giờ gốc `Asia/Ho_Chi_Minh` để hiển thị theo chính sách thời gian địa phương, lưu timezone hoặc offset như metadata riêng. Chỉ có BSON Date không cho biết người dùng đã nhập giờ địa phương nào.

## 4. Thiết kế document: embed hay tham chiếu?

Document có thể biểu diễn dữ liệu liên quan **bên trong** một bản ghi hoặc tham chiếu tới document khác. Đây là khác biệt quan trọng so với việc suy nghĩ “mỗi đối tượng Java phải là một bảng/collection”.

### 4.1. Embed khi vòng đời và truy vấn gắn chặt

Một đơn hàng thường cần ghi **ảnh chụp tên và đơn giá** của mặt hàng tại lúc mua, vì giá sản phẩm có thể đổi sau này:

~~~javascript
{
  _id: ObjectId("6749d7a1234567890abcde01"),
  customerId: "C-19",
  items: [
    {
      sku: "BOOK-01",
      productNameAtPurchase: "Sách Java",
      quantity: 2,
      unitPriceMinor: NumberLong("120000")
    }
  ],
  totalMinor: NumberLong("240000")
}
~~~

Ưu điểm của embed:

- Đọc một document đơn hàng có đủ dữ liệu cần hiển thị, ít round-trip.
- Những field liên quan có thể được cập nhật nguyên tử trong phạm vi **một document** khi dùng thao tác ghi phù hợp.
- Giữ snapshot nghiệp vụ tại thời điểm đặt hàng, không vô tình hiển thị lại giá hiện hành.

Nhược điểm: dữ liệu bị lặp, cập nhật đồng loạt khó hơn, document có thể lớn và những mảng tăng liên tục có thể vượt giới hạn.

### 4.2. Reference khi dữ liệu lớn hoặc có vòng đời độc lập

Một `Product` thuộc collection `products` có thể được nhiều order tham chiếu bằng `sku`/`productId`. Danh mục sản phẩm có vòng đời riêng; không nên nhúng toàn bộ tất cả lần mua và đánh giá của người dùng vào một document sản phẩm.

~~~javascript
// products
{
  _id: "TENANT-A:BOOK-01",
  sku: "BOOK-01",
  currentPriceMinor: NumberLong("130000")
}

// orders (ảnh chụp giá ở thời điểm mua)
{
  _id: ObjectId("6749d7a1234567890abcde01"),
  items: [
    { sku: "BOOK-01", unitPriceMinor: NumberLong("120000") }
  ]
}
~~~

Reference không tạo foreign key ràng buộc tự động theo kiểu SQL. Nếu xóa `Product`, document `Order` vẫn có giá trị `sku` đã lưu. Đây có thể là điều **đúng** cho lịch sử đơn hàng; những trường hợp khác có thể cần cleanup, kiểm tra quyền hoặc quy trình đồng bộ.

### 4.3. Giới hạn kích thước và mảng tăng vô hạn

**Kích thước tối đa của một document BSON thông thường là 16 MiB.** MongoDB cũng có giới hạn độ sâu lồng nhau và các giới hạn với tên field, index/key. Không nên dùng một document làm nơi tích lũy một danh sách vô hạn:

~~~javascript
// Không phù hợp nếu append mãi mãi:
{
  _id: "product:BOOK-01",
  allViews: [ /* hàng triệu lần xem */ ],
  allReviews: [ /* hàng chục nghìn đánh giá */ ]
}
~~~

Thay vào đó, tách event/review thành collection theo access pattern, có index, phân trang và chính sách retention. Không phải lúc nào chỉ kích thước cuối cùng mới đáng lo: cùng một document bị cập nhật liên tục còn có thể thành điểm tranh chấp ghi (hot document).

Một quy tắc gợi ý: **embed những dữ liệu có kích thước giới hạn và thường được đọc cùng nhau; tham chiếu hoặc tách collection với dữ liệu tăng độc lập/không giới hạn.** Cần kiểm tra trên workload cụ thể.

## 5. Trường `_id`: danh tính của document

### 5.1. Những quy tắc bắt buộc nhớ

Mỗi document trong collection có một trường **`_id`**:

- `_id` là **khóa chính định danh document** trong collection.
- Với collection thông thường, MongoDB tự tạo index duy nhất cho `_id`; hai document không thể cùng giá trị `_id` trong phạm vi ràng buộc index được thực thi.
- `_id` **bất biến**: không cập nhật giá trị `_id` của một document bằng `$set`. Nếu thật sự thay định danh, cần thiết kế tạo bản ghi mới/chuyển tham chiếu với xử lý nhất quán phù hợp.
- Có thể cung cấp `_id` trước khi insert. Nếu không cung cấp, driver thường tạo giá trị `ObjectId` và bổ sung vào document khi insert; phải xem hợp đồng cụ thể của API/codec.
- `_id` không bắt buộc là ObjectId: có thể dùng chuỗi, UUID (với BSON binary representation phù hợp), số hoặc một document khóa tổng hợp nếu thiết kế hợp lệ.
- Tính duy nhất **không trải qua mọi collection/database**. Trong collection sharded, cần đặc biệt kiểm tra khả năng MongoDB thực thi tính duy nhất `_id` **toàn cluster** khi `_id` không phải shard key.

MongoDB không tự biến một trường `email`, `sku` hay `orderNumber` thành duy nhất. Nếu nghiệp vụ cần khóa duy nhất khác `_id`, phải tạo **unique index** đúng phạm vi, kiểm tra schema và concurrency.

### 5.2. ObjectId là gì?

`ObjectId` là một BSON type thường dùng để tạo định danh. Một giá trị ObjectId có **12 byte** và thường được in thành **24 ký tự hex**:

~~~text
ObjectId("6749d7a1234567890abcde01")
         |------ 24 hex -------|
~~~

Cấu trúc ObjectId hiện đại gồm thông tin thời gian theo **giây**, phần ngẫu nhiên theo quá trình sinh ID và bộ đếm. Nhờ vậy có thể tạo ID ở client trước khi ghi và thường thấy tính gần đúng theo thời điểm tạo.

Tuy nhiên:

- **ObjectId không phải UUID.** Một chuỗi hex 24 ký tự chưa tự được xem là UUID hay ObjectId nếu codec lưu nó thành String.
- Không dùng ObjectId làm bằng chứng thứ tự toàn cục tuyệt đối: nhiều process sinh trong cùng giây, đồng hồ khác nhau và counter không cho thứ tự nghiệp vụ/commit tuyệt đối.
- Không suy ra `createdAt` có độ chính xác mili giây hoặc thứ tự xử lý chỉ từ ObjectId; muốn truy vấn theo thời gian nghiệp vụ hãy lưu trường thời gian và tạo index.
- ObjectId không phải dữ liệu bí mật; không dựa vào việc “ID khó đoán” để bảo vệ tài nguyên của tenant khác.

Java:

~~~java
import org.bson.types.ObjectId;

ObjectId newId = new ObjectId();
String publicText = newId.toHexString();

ObjectId parsed = new ObjectId(publicText); // Throw nếu chuỗi sai định dạng.
boolean looksValid = ObjectId.isValid(publicText);
~~~

`ObjectId.isValid` chỉ kiểm tra **định dạng**; nó không chứng minh document tồn tại hoặc người gọi được phép truy cập.

### 5.3. Một giá trị hiển thị, hai kiểu BSON khác nhau

Hai document dưới đây có **`_id` khác nhau**:

~~~javascript
// ObjectId BSON thực sự:
{ _id: ObjectId("6749d7a1234567890abcde01"), name: "Product A" }

// Chuỗi UTF-8 chứa cùng 24 ký tự:
{ _id: "6749d7a1234567890abcde01", name: "Product B" }
~~~

Truy vấn:

~~~javascript
db.products.findOne({ _id: ObjectId("6749d7a1234567890abcde01") });
db.products.findOne({ _id: "6749d7a1234567890abcde01" });
~~~

Hai truy vấn không nên được coi là tương đương. Đây là lỗi phổ biến khi controller nhận `String id` rồi repository gọi `Filters.eq("_id", id)` trong khi dữ liệu được lưu dưới dạng `ObjectId`.

**Quy tắc tốt:** xác định kiểu `_id` một lần trong mô hình dữ liệu, chuẩn hóa ở ranh giới API và dùng đúng kiểu khi filter. Không thử cả ObjectId lẫn String một cách vô điều kiện trong mọi truy vấn; điều đó có thể che giấu schema không đồng nhất hoặc gây hiểu nhầm danh tính.

### 5.4. Chọn kiểu `_id` theo nghiệp vụ

| Phương án | Ví dụ | Lợi ích | Đánh đổi |
|---|---|---|---|
| ObjectId | `ObjectId("...")` | Gọn, tạo client-side, phổ biến trong MongoDB | Định danh không có ý nghĩa nghiệp vụ, cần parse/serialize chuẩn |
| UUID | `UUID` lưu BSON binary theo codec | Dễ chia sẻ định danh giữa dịch vụ và hệ khác | Phải thống nhất binary subtype/representation, migration dữ liệu cũ |
| Chuỗi nghiệp vụ | `"ORD-2026-001"` | Dễ đối chiếu bên ngoài | Phải kiểm soát uniqueness, format, thay đổi quy tắc cấp số, độ dài |
| Khóa tổng hợp dạng document | `{tenantId: "...", sku: "..."}` | Biểu đạt phạm vi định danh ngay trong `_id` | Query/serialize/canonicalize phức tạp, thứ tự field ở BSON document cần nhất quán |

Nếu dùng document làm `_id`:

~~~javascript
{
  _id: { tenantId: "TENANT-A", sku: "BOOK-01" },
  available: 42
}
~~~

Đặt **thứ tự field** trong compound `_id` ổn định giữa mọi writer vì BSON document có thứ tự và so sánh document có thể nhạy cảm với thứ tự các field. Một lựa chọn khác là dùng `_id` đơn giản và unique index trên `(tenantId, sku)`, thường dễ làm việc hơn với nhiều API.

Không dùng email, số điện thoại hoặc dữ liệu cá nhân làm `_id` chỉ để “khỏi cần trường ID khác”, trừ khi đã cân nhắc thay đổi, quyền riêng tư và tác động index/URL/log.

## 6. Thao tác đầu tiên với `mongosh`

### 6.1. Tạo collection và ghi document

~~~javascript
use commerce

db.createCollection("orders");

const result = db.orders.insertOne({
  tenantId: "TENANT-A",
  orderNumber: "ORD-2026-001",
  status: "PENDING",
  items: [
    { sku: "BOOK-01", quantity: 2, unitPriceMinor: NumberLong("120000") }
  ],
  totalMinor: NumberLong("240000"),
  createdAt: ISODate("2026-11-29T03:00:00Z")
});

print(result.insertedId);
~~~

Trong collection thông thường, cũng có thể **insert trước** để MongoDB tạo collection khi ghi đầu tiên nếu chưa tồn tại. `createCollection` hữu ích khi cần đặt tùy chọn collection/validator trước; khi triển khai production, phải dùng migration có kiểm soát thay vì chạy mù quáng mọi lần startup.

### 6.2. Truy vấn, cập nhật và xóa theo khóa

~~~javascript
// Đọc theo bộ lọc có tenant:
db.orders.find({
  tenantId: "TENANT-A",
  orderNumber: "ORD-2026-001"
});

// Chỉ cập nhật đơn đang PENDING:
db.orders.updateOne(
  {
    tenantId: "TENANT-A",
    orderNumber: "ORD-2026-001",
    status: "PENDING"
  },
  { $set: { status: "PAID" } }
);

// Xóa một document cụ thể (chỉ làm khi nghiệp vụ cho phép).
db.orders.deleteOne({
  tenantId: "TENANT-A",
  orderNumber: "ORD-2026-001"
});
~~~

`updateOne` không tự bắt buộc `orderNumber` là duy nhất; nếu bộ lọc khớp nhiều document, chỉ một document được cập nhật theo hành vi của lệnh. Muốn “một order number chỉ có một document trong tenant” phải có unique index. Trong nghiệp vụ phức tạp, cập nhật có điều kiện/trạng thái/phiên bản giúp tránh ghi đè từ các request cạnh tranh.

### 6.3. Nhận diện document bằng `_id`

~~~javascript
const id = ObjectId("6749d7a1234567890abcde01");
db.orders.findOne({ _id: id, tenantId: "TENANT-A" });

// Ví dụ không hợp lệ: không được thay _id bằng update.
// db.orders.updateOne({ _id: id }, { $set: { _id: ObjectId() } });
~~~

Các command trong bài là **ví dụ để học**; không chạy delete hay update trên dữ liệu thật nếu chưa chọn đúng database, collection và điều kiện nghiệp vụ.

## 7. Java Sync Driver: từ `MongoClient` đến `MongoCollection`

### 7.1. Tài nguyên dùng chung và phạm vi truy vấn

Trong Java, các lớp thường gặp:

| API | Vai trò |
|---|---|
| `com.mongodb.client.MongoClient` | Client dùng chung, quản lý topology và connection pools |
| `MongoDatabase` | Handle trỏ tới database |
| `MongoCollection<Document>` | Handle trỏ tới collection với codec cho `Document` |
| `org.bson.Document` | Cấu trúc BSON dạng map thuận tiện ở Java |
| `org.bson.BsonDocument` | Cấu trúc BSON dùng những `BsonValue` tường minh |
| `org.bson.types.ObjectId` | Kiểu ObjectId |
| `Filters`, `Updates`, `Sorts`, `Indexes` | Builders tạo filter/update/sort/index mà không tự ghép JSON |
| `MongoCursor` | Duyệt kết quả; cần đóng khi dừng trước khi hết dữ liệu |

`MongoClient`, `MongoDatabase` và `MongoCollection` (Sync Driver) có thể được chia sẻ giữa nhiều thread theo hợp đồng driver. Không tạo `MongoClient` mới trong mỗi HTTP request. Trong ứng dụng thật, dependency injection tạo một client khi startup và đóng nó khi shutdown.

Ví dụ độc lập mở/đóng client:

~~~java
import com.mongodb.client.MongoClient;
import com.mongodb.client.MongoClients;
import com.mongodb.client.MongoCollection;
import com.mongodb.client.MongoDatabase;
import org.bson.Document;

public final class MongoStart {
    public static void main(String[] args) {
        String uri = System.getenv("MONGO_URI");
        if (uri == null || uri.isBlank()) {
            throw new IllegalStateException("MONGO_URI is required");
        }

        try (MongoClient client = MongoClients.create(uri)) {
            MongoDatabase database = client.getDatabase("commerce");
            MongoCollection<Document> orders =
                    database.getCollection("orders");
            System.out.println("Collection: " + orders.getNamespace());
        }
    }
}
~~~

`getDatabase` / `getCollection` trả về **handle**, không phải lệnh chứng minh database/collection tồn tại hay connection đang khỏe. Một thao tác server thực sự (ví dụ command phù hợp) mới xác minh khả năng kết nối/truy cập. Không log URI có credential, và production cần TLS, authentication, timeout, pool và cấu hình topology đúng môi trường.

### 7.2. Java: insert với `ObjectId` rõ ràng

~~~java
import com.mongodb.client.MongoCollection;
import org.bson.Document;
import org.bson.types.ObjectId;

import java.util.Date;

public final class OrderWriter {
    private final MongoCollection<Document> orders;

    public OrderWriter(MongoCollection<Document> orders) {
        this.orders = orders;
    }

    public ObjectId create(
            String authenticatedTenantId,
            String orderNumber
    ) {
        ObjectId id = new ObjectId();
        Document order = new Document("_id", id)
                .append("tenantId", authenticatedTenantId)
                .append("orderNumber", orderNumber)
                .append("status", "PENDING")
                .append("version", 1L)
                .append("createdAt", new Date());

        orders.insertOne(order);
        return id;
    }
}
~~~

Tạo `ObjectId` trước `insertOne` giúp phương thức biết chính xác ID sau khi ghi. Nếu insert lỗi hoặc timeout, **không được tự kết luận** đã ghi hay chưa; ứng dụng cần idempotency/business key và chính sách tra cứu/đối soát khi retry. `orderNumber` và `tenantId` vẫn cần validate, phân quyền và unique index nếu phải duy nhất trong tenant.

### 7.3. Java: đọc và cập nhật đúng kiểu ID

~~~java
import com.mongodb.client.MongoCollection;
import com.mongodb.client.result.UpdateResult;
import org.bson.Document;
import org.bson.types.ObjectId;

import java.util.Optional;

import static com.mongodb.client.model.Filters.and;
import static com.mongodb.client.model.Filters.eq;
import static com.mongodb.client.model.Updates.combine;
import static com.mongodb.client.model.Updates.inc;
import static com.mongodb.client.model.Updates.set;

public final class OrderRepository {
    private final MongoCollection<Document> orders;

    public OrderRepository(MongoCollection<Document> orders) {
        this.orders = orders;
    }

    public Optional<Document> findByPublicId(
            String authenticatedTenantId,
            String idText
    ) {
        if (!ObjectId.isValid(idText)) {
            return Optional.empty();
        }
        ObjectId id = new ObjectId(idText);

        Document document = orders.find(and(
                eq("_id", id),
                eq("tenantId", authenticatedTenantId))).first();
        return Optional.ofNullable(document);
    }

    public boolean markPaid(
            String authenticatedTenantId,
            ObjectId id,
            long expectedVersion
    ) {
        UpdateResult result = orders.updateOne(
                and(eq("_id", id),
                    eq("tenantId", authenticatedTenantId),
                    eq("status", "PENDING"),
                    eq("version", expectedVersion)),
                combine(set("status", "PAID"), inc("version", 1))
        );
        return result.getModifiedCount() == 1;
    }
}
~~~

Đoạn mã minh họa hai nguyên tắc: **`_id` ObjectId phải được parse thành `ObjectId`** trước khi filter; **tenant** đến từ danh tính đã xác thực và có trong filter. Cập nhật theo `status + version` giúp tránh ghi đè khi hai request cùng sửa. Để xử lý thanh toán thật, cần thêm validation nghiệp vụ, idempotency và xử lý kết quả commit không rõ khi timeout.

Nếu document lưu `version` dưới BSON Int64, phía Java nên đọc dưới kiểu `Long` hoặc dùng conversion có kiểm soát. Không giả định mọi số đọc bằng `Document.getInteger`.

### 7.4. Java: dùng `Filters` và `Updates` thay vì nối chuỗi

Không làm thế này:

~~~java
// Không an toàn/khó kiểm soát: xây query JSON từ đầu vào chưa validate.
String rawFilter = "{ tenantId: '" + tenantIdFromRequest
        + "', status: '" + statusFromRequest + "' }";
~~~

Thay bằng:

~~~java
import static com.mongodb.client.model.Filters.and;
import static com.mongodb.client.model.Filters.eq;

var filter = and(
        eq("tenantId", authenticatedTenantId),
        eq("status", validatedStatus)
);
var results = orders.find(filter);
~~~

Lý do không chỉ là tránh injection: BSON builder giữ **kiểu dữ liệu** đúng, giảm rủi ro quote/escape sai và giúp query đọc được. Không cho request tự cung cấp nguyên một MongoDB filter/operator map nếu API chỉ cho phép tìm theo một vài trường; cần allowlist field, operator và kiểu đầu vào.

## 8. Index `_id` và unique index nghiệp vụ

### 8.1. Index mặc định trên `_id`

MongoDB tạo index `_id` cho collection thông thường; truy vấn bằng `_id` thường là cách nhận diện một document hiệu quả. Có thể xem index:

~~~javascript
db.orders.getIndexes();
~~~

Nhưng không phải mọi truy vấn đều dùng index `_id`. Truy vấn lịch sử theo khách hoặc liệt kê đơn mới nhất theo tenant cần index theo **access pattern**.

~~~javascript
db.orders.createIndex(
  { tenantId: 1, customerId: 1, createdAt: -1, _id: -1 },
  { name: "orders_by_customer_recent" }
);
~~~

Index này minh họa truy vấn lọc `tenantId/customerId` và sắp xếp theo `createdAt`, `_id`. Không có một index “đúng cho mọi query”; index tăng tốc đọc nhưng tốn dung lượng và tăng chi phí ghi.

### 8.2. Một mã đơn trong tenant phải duy nhất

~~~javascript
db.orders.createIndex(
  { tenantId: 1, orderNumber: 1 },
  { unique: true, name: "unique_order_number_per_tenant" }
);
~~~

Với index này, hai yêu cầu ghi đồng thời cùng `(tenantId, orderNumber)` không thể cùng tạo hai document được index chấp nhận trong phạm vi MongoDB thực thi ràng buộc. Nếu trùng, ứng dụng có thể gặp duplicate key error (thường code `11000`); phải phân biệt request retry của chính mình và đơn do người khác tạo.

Việc kiểm tra `find({orderNumber})` trước `insertOne` **không thay thế** unique index vì hai request có thể cùng thấy “chưa tồn tại”.

### 8.3. Cân nhắc sharding và trường unique

Khi collection được shard, giới hạn enforce uniqueness của các index phải phù hợp với **shard key và phiên bản MongoDB**. Đặc biệt, chỉ dựa vào index `_id` với `_id` không nằm trong shard key có thể không bảo đảm `_id` duy nhất **trên toàn bộ các shard** như người mới học mặc định. Đừng chọn shard key trước rồi sau đó phát hiện unique index nghiệp vụ không thể được thực thi theo ràng buộc mong muốn.

Trong hệ đơn giản chưa shard, có thể bắt đầu với một `_id` ổn định và composite unique index cho business key, rồi đo throughput/partition trước khi quyết định sharding.

## 9. Schema linh hoạt nhưng vẫn phải có hợp đồng

### 9.1. Collection không có schema cố định không có nghĩa “kiểu nào cũng được”

Một document có thể lưu `totalMinor` là `Long`, document khác lại lưu `"255000"` dạng `String`. Cả hai có thể được chấp nhận trong collection thông thường, nhưng code báo cáo và mapper Java sẽ khó hoạt động nhất quán.

Ví dụ hợp đồng ứng dụng cho `orders`:

~~~text
_id           : ObjectId, bắt buộc, bất biến
tenantId      : String, bắt buộc
orderNumber   : String, bắt buộc, duy nhất trong tenant
status        : PENDING | PAID | CANCELLED
version       : Int64 >= 1
totalMinor    : Int64 >= 0
items         : Array, số phần tử giới hạn theo nghiệp vụ
createdAt     : BSON Date, UTC semantics
schemaVersion : Integer, phục vụ migration nếu cần
~~~

Các quy tắc này được áp dụng ở API/domain và có thể được tăng cường bởi **collection validator** ở database.

### 9.2. MongoDB `$jsonSchema` validation

~~~javascript
db.createCollection("validated_orders", {
  validator: {
    $jsonSchema: {
      bsonType: "object",
      required: ["tenantId", "orderNumber", "status", "version"],
      properties: {
        tenantId: { bsonType: "string" },
        orderNumber: { bsonType: "string" },
        status: { enum: ["PENDING", "PAID", "CANCELLED"] },
        version: { bsonType: "long", minimum: 1 },
        totalMinor: { bsonType: "long", minimum: 0 },
        createdAt: { bsonType: "date" }
      }
    }
  },
  validationAction: "error"
});
~~~

Đoạn mã giả định tên `validated_orders` chưa tồn tại; nếu collection đã có, cần kế hoạch migration/`collMod` phù hợp. Dữ liệu bị validator từ chối gây lỗi ghi thay vì âm thầm thành một document sai kiểu.

Validator không thay thế toàn bộ logic nghiệp vụ: nó chưa chứng minh tenant có quyền với đơn, không tự xử lý mọi chuyển trạng thái và không tạo index unique cho `orderNumber`. Khi phát triển schema, phải xét tương thích giữa document cũ/mới, mapper, index và job migration.

### 9.3. Thiết kế version để nâng cấp schema

Một dữ liệu tồn tại nhiều năm có thể qua nhiều phiên bản:

~~~javascript
// V1
{ _id: ObjectId("6749d7a1234567890abcde01"), total: "255000" }

// V2
{
  _id: ObjectId("6749d7a1234567890abcde01"),
  schemaVersion: 2,
  totalMinor: NumberLong("255000")
}
~~~

Migrations phải chuyển kiểu có kiểm soát và không làm mất ý nghĩa đơn vị tiền. Trong giai đoạn chuyển tiếp, Java có thể cần reader chấp nhận cả hai dạng theo phiên bản, nhưng **writer mới** nên dùng một biểu diễn được công bố. Không dùng `Double` để “ép cho chạy” nếu làm mất chính xác.

## 10. Các lỗi thường gặp với database, BSON và `_id`

| Tình huống | Hậu quả | Cách xử lý |
|---|---|---|
| `use commerce` rồi không thấy database ở `show dbs` | Tưởng tạo database thất bại | Hiểu `use` chỉ đổi ngữ cảnh; cần tạo collection/ghi dữ liệu thành công |
| Lưu `_id` là ObjectId, tìm bằng String | `find` không khớp | Parse `ObjectId` và thống nhất kiểu ID |
| Gọi `$set` để thay `_id` | Lỗi immutable field | Chọn ID ổn định trước insert, thiết kế migration khi thật sự cần đổi |
| Cho hai document cùng `_id` | Duplicate key error | Sinh ID đúng và xử lý retry/duplicate |
| Chỉ unique theo `orderNumber` khi nghiệp vụ là theo tenant | Chặn nhầm đơn của tenant khác | Unique index `(tenantId, orderNumber)` |
| Không tạo business unique index, chỉ “đọc trước rồi insert” | Race tạo dữ liệu trùng | Unique index hoặc thao tác điều kiện tại kho có thẩm quyền |
| Ghi giá tiền bằng `double` | Sai số biểu diễn | Dùng số nguyên đơn vị nhỏ hoặc Decimal128 theo hợp đồng |
| Đọc `getInteger` khi dữ liệu lưu `Long` | Runtime type/cast problem | Chuẩn hóa kiểu, có mapper/migration rõ ràng |
| Lưu timestamp là chuỗi thay vì BSON Date | Query/sort theo ngày không nhất quán | Parse từ API thành thời điểm tuyệt đối rồi lưu BSON Date |
| Nhúng mảng event không giới hạn | Document lớn/hot và có thể vượt 16 MiB | Tách collection theo access pattern, dùng index và pagination |
| Tin `_id` là bí mật | Lộ dữ liệu qua truy cập ID của tenant khác | Authorization và tenant filter trên mọi đường đọc/ghi |
| Tạo `MongoClient` mỗi request | Tốn connection pool, tăng latency | Client chia sẻ được tạo một lần |
| Không đóng cursor duyệt dở | Giữ tài nguyên phía driver/server lâu hơn cần thiết | `try-with-resources` với `MongoCursor` |
| Tự nhận JSON string thành BSON khi xây query | Dễ sai kiểu/escape/operator | Dùng BSON builders, DTO validation, allowlist |

## 11. Một thiết kế hoàn chỉnh cho ứng dụng Java bán hàng

### 11.1. Xác định nguồn dữ liệu và luồng xử lý

Giả sử MongoDB là **nguồn có thẩm quyền** cho đơn hàng; Redis chỉ cache chi tiết đơn, Cassandra có projection truy vấn lịch sử theo khách, Neo4j biểu diễn quan hệ khách–sản phẩm.

~~~mermaid
flowchart LR
    API["Java Order API"]
    VAL["Validate payload\n+ authorized tenant"]
    MDB["MongoDB commerce.orders\nBSON document + _id + indexes"]
    R["Redis current-order cache"]
    C["Cassandra order-history projection"]
    G["Neo4j customer-product graph"]
    API --> VAL --> MDB
    MDB -.->|"invalidation/update"| R
    MDB -.->|"outbox / event"| C
    MDB -.->|"outbox / event"| G
~~~

Lưu ý: `_id` là định danh MongoDB của đơn; Redis key hay Cassandra partition key **có thể sử dụng bản biểu diễn của ID đó**, nhưng phải có hợp đồng serialize rõ ràng. Không mặc định kiểu BSON ObjectId tồn tại nguyên dạng ở mọi kho.

### 11.2. Quyết định về một document `orders`

| Thành phần | Quyết định minh họa | Lý do |
|---|---|---|
| `_id` | ObjectId | Định danh MongoDB sinh client-side, không gắn dữ liệu cá nhân |
| `tenantId` | String từ server auth context | Scope truy cập và business uniqueness |
| `orderNumber` | String do hệ thống cấp | ID hiển thị cho người dùng, có index unique theo tenant |
| `items` | Mảng được giới hạn | Đọc một đơn đủ dữ liệu, snapshot giá lúc mua |
| `totalMinor` | BSON Int64 | Tiền nguyên theo đơn vị quy định, tránh Double |
| `status` | Enum biểu diễn chuỗi | Có validation và conditional transition |
| `version` | BSON Int64 | Hỗ trợ optimistic concurrency |
| `createdAt` | BSON Date | Truy vấn theo thời gian, không dùng ObjectId làm timestamp nghiệp vụ |
| `schemaVersion` | Int32 | Quản lý thay đổi schema khi lưu dài hạn |

### 11.3. Kiểm chứng trước khi mở chức năng ghi

1. **Kiểu:** Insert xong, đọc lại `_id` đúng `ObjectId`, `createdAt` đúng BSON Date, `totalMinor` đúng Int64.
2. **Uniqueness:** Hai request đồng thời cùng `orderNumber` và tenant phải được MongoDB phân xử; không tạo hai đơn.
3. **Quyền:** Lấy một ObjectId có thật từ tenant A rồi truy vấn bằng tenant B: không trả dữ liệu.
4. **Concurrency:** Hai request sửa `version=1` đồng thời: tối đa một lần cập nhật theo điều kiện phiên bản.
5. **Giới hạn:** Request với `items` cực lớn bị từ chối trước khi cố ghi quá 16 MiB.
6. **Legacy:** Đọc document cũ thiếu `schemaVersion` và có kiểu tiền cũ theo chính sách migration.
7. **Index:** Dùng `explain` cho các query thật: theo `_id`, theo khách và theo `orderNumber` trong tenant.
8. **Khả năng khôi phục:** Cấu hình write concern, backup/replication và xử lý timeout theo SLA, không suy diễn từ `insertOne` một lần trên máy local.

## 12. Bài tập và đáp án định hướng

### Bài tập 1 — Phân biệt ba tầng

Cho `commerce.orders`, `commerce.products` và một document `{_id: ..., orderNumber: ...}`. Chỉ ra database, collection và document; một `_id` có thể giống nhau ở `orders` và `products` không?

**Gợi ý:** `commerce` là database, `orders`/`products` là collection, mỗi object là một document. `_id` có thể cùng giá trị ở hai collection khác nhau; không phải định danh toàn database.

### Bài tập 2 — Sai kiểu `_id`

API nhận `"6749d7a1234567890abcde01"`, repository gọi `find(eq("_id", idText))` nhưng document lưu `ObjectId`. Vì sao không tìm thấy?

**Gợi ý:** String và BSON ObjectId khác kiểu. Parse bằng `ObjectId` sau validation; vẫn phải có tenant filter.

### Bài tập 3 — JSON hay BSON?

Document có `createdAt` là Date và `amount` là Decimal128. JSON chuẩn có thể biểu diễn trực tiếp hai kiểu đó với nghĩa BSON không?

**Gợi ý:** Không. Cần representation/conversion xác định, như Extended JSON cho xuất nhập BSON, hoặc DTO API với chuỗi ISO-8601/số theo hợp đồng.

### Bài tập 4 — Chọn kiểu `_id`

Một đơn có mã hiển thị `ORD-2026-001` và cần chuyển đơn giữa dịch vụ. Nên dùng chuỗi đó hay ObjectId làm `_id`?

**Gợi ý:** Không có đáp án duy nhất. ObjectId cho ID nội bộ ổn định và tách biệt business rule; orderNumber có thể là unique business key. Nếu dùng orderNumber làm `_id`, phải xét khả năng đổi format, cấp số, uniqueness, tenant, sharding và tích hợp.

### Bài tập 5 — Embed hay collection riêng?

Một sản phẩm có 10 triệu lượt xem và mỗi lượt cần lưu timestamp để làm phân tích. Có nên nhét hết `views[]` vào document `products`?

**Gợi ý:** Không. Dùng collection sự kiện hoặc datastore phù hợp access pattern; giới hạn 16 MiB và hot document khiến embedding không giới hạn là thiết kế kém.

### Bài tập 6 — Duy nhất theo tenant

Hai tenant được phép có cùng `orderNumber="001"`, nhưng trong một tenant không có hai đơn trùng. Index nên tạo thế nào?

**Gợi ý:** Composite unique index trên `{tenantId:1, orderNumber:1}`; query và phân quyền cũng dùng tenant. Với sharding, kiểm tra điều kiện unique index phù hợp shard key.

### Bài tập 7 — Bảo vệ cập nhật

Hai worker cùng đọc `status=PENDING, version=1` rồi muốn chuyển sang hai trạng thái khác nhau. Tại sao update chỉ theo `_id` có thể sai?

**Gợi ý:** Worker thứ hai có thể ghi đè kết quả của worker thứ nhất. Đưa trạng thái mong đợi và `version` vào filter, dùng cập nhật nguyên tử và xử lý conflict theo nghiệp vụ.

## 13. Checklist ghi nhớ

- **Database → collection → document** là ba tầng lưu trữ của MongoDB. Collection chứa BSON document, không mặc định buộc mọi document có cùng schema.
- **BSON không phải JSON thuần:** ObjectId, Date, Int64, Decimal128, Binary và embedded document cần Java mapping đúng kiểu.
- **`_id` định danh document trong collection**, có index, là bất biến và có thể do driver sinh ObjectId; `_id` không bắt buộc là ObjectId.
- **ObjectId khác String**, dù hai giá trị có thể in giống nhau. Cũng đừng dùng ObjectId như khóa bí mật hoặc timestamp nghiệp vụ có thứ tự tuyệt đối.
- **Embed có giới hạn**, reference khi dữ liệu phát triển độc lập hoặc quá lớn. Một BSON document thông thường bị giới hạn **16 MiB**.
- **Unique business key cần index riêng**: ví dụ `(tenantId, orderNumber)`. Kiểm tra trước rồi insert không chống race; sharding cần đánh giá quy tắc uniqueness.
- **Java MongoClient/collection handle dùng lại được**, query dùng `Filters`/`Updates`, luôn kiểm tra tenant và dữ liệu đầu vào.
- **Schema linh hoạt không thay thế validation**. Hãy thiết kế kiểu trường, index và quy tắc cập nhật trước khi mở các đường ghi.

**Kết luận:** Nắm chắc database, collection, BSON document và `_id` giúp ứng dụng Java chọn đúng cấu trúc, kiểu dữ liệu và cách truy vấn MongoDB. Đây là nền tảng để tiến tới mô hình document, index, giao dịch, consistency và scale mà không vướng lỗi sai kiểu ID, trường tăng vô hạn hay thiếu ràng buộc nghiệp vụ.
