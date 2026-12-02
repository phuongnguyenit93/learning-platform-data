# Ánh xạ kiểu Java sang kiểu dữ liệu của từng kho

Trong module **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS**, ứng dụng Java truy cập bốn họ lưu trữ NoSQL: **document** (MongoDB), **key-value** (Redis), **wide-column** (Cassandra) và **graph** (Neo4j). Mỗi hệ có hệ kiểu dữ liệu và cách lưu trữ khác nhau. Vì vậy, một field Java như `BigDecimal total`, `Instant createdAt` hoặc `UUID orderId` không nhất thiết có cách biểu diễn tương đương hoàn toàn ở cả bốn hệ.

**Ánh xạ kiểu dữ liệu (type mapping)** là quy tắc biến đổi dữ liệu trong Java sang định dạng mà kho lưu trữ chấp nhận và tái tạo lại dữ liệu Java khi đọc. Quy tắc đó ảnh hưởng đến **độ chính xác, miền giá trị, ý nghĩa của `null`, thứ tự sắp xếp, chỉ mục, truy vấn, tương thích phiên bản và an toàn dữ liệu**.

Ví dụ một đơn hàng có tổng tiền `123456.78`, thời điểm tạo `2026-11-29T09:30:00.123Z`, mã đơn dạng UUID và danh sách các dòng hàng. Nếu đưa toàn bộ đối tượng Java vào một bộ serializer mặc định mà không xét hệ đích, ta có thể làm tròn tiền, mất độ chính xác của thời gian, thay cách biểu diễn UUID giữa các phiên bản driver hoặc biến một cấu trúc lồng nhau thành chuỗi không thể truy vấn theo trường.

Mục tiêu của bài là xây dựng ánh xạ **có chủ đích**, từ mô hình nghiệp vụ Java đến dữ liệu thực được lưu, và biết kiểm tra việc đọc ngược (*round-trip*) trên MongoDB, Redis, Cassandra và Neo4j.

## 1. Ba lớp kiểu dữ liệu cần phân biệt

Không nên xem Java class và bản ghi database là hai đối tượng giống hệt nhau. Một thiết kế thực tế thường có ba lớp:

~~~text
Java domain model / DTO
        |  Quy tắc chuyển đổi và validation
        v
Persistence representation / document / field map
        |  Driver, codec hoặc serializer
        v
Kiểu lưu trữ thật của MongoDB / Redis / Cassandra / Neo4j

Khi đọc: đi ngược từ dữ liệu lưu trữ -> codec -> mapper -> domain object.
~~~

Giả sử Java dùng:

~~~java
import java.math.BigDecimal;
import java.time.Instant;
import java.util.List;
import java.util.Map;
import java.util.UUID;

enum OrderStatus { NEW, PAID, CANCELLED }

record OrderItem(String sku, int quantity, BigDecimal unitPrice) {}

record OrderSnapshot(
    UUID orderId,
    UUID customerId,
    BigDecimal total,
    String currency,
    Instant createdAt,
    OrderStatus status,
    List<OrderItem> items,
    Map<String, String> attributes
) {}
~~~

Đây là **mô hình nghiệp vụ**, chưa phải schema vật lý. MongoDB có thể lưu cả `items` trong một document; Redis có thể chỉ lưu trạng thái và tổng tiền trong hash để phục vụ cache; Cassandra có thể lưu một hàng cho mỗi sự kiện hoặc một bảng theo khách hàng; Neo4j có thể biểu diễn khách hàng và đơn hàng thành hai node nối bằng relationship. Việc dùng các cấu trúc lưu trữ khác nhau cho cùng dữ liệu không đồng nghĩa với bốn nguồn sự thật ngang hàng: ứng dụng phải xác định kho nào có thẩm quyền và các projection được đồng bộ ra sao.

Trước khi ánh xạ, cần thống nhất:

- **Ý nghĩa nghiệp vụ:** số tiền có loại tiền nào, mã định danh có bất biến không, thời gian là thời điểm tuyệt đối hay ngày địa phương?
- **Miền giá trị:** số có thể âm hay vượt 64 bit; chuỗi có được rỗng; ngày có thể trước 1970?
- **Ngữ nghĩa vắng mặt:** field chưa được cấp, field có giá trị `null` và field chứa giá trị rỗng có khác nhau không?
- **Yêu cầu truy vấn:** có cần lọc/sắp theo trường hay chỉ đọc nguyên blob theo key?
- **Yêu cầu tương thích:** phiên bản code mới/cũ cùng đọc dữ liệu trong thời gian triển khai hay không?

## 2. Bảng ánh xạ kiểu Java thường gặp

Bảng dưới đây mô tả **lựa chọn phổ biến**, không phải một quy tắc tự động của mọi framework/codec. Cột Redis mô tả biểu diễn ứng dụng chọn khi dùng Redis Strings/Hashes; Redis không có các cột mang kiểu Java giống một bảng SQL.

| Ý nghĩa / Java | MongoDB BSON | Redis | Cassandra CQL | Neo4j property |
| --- | --- | --- | --- | --- |
| `String` | String | Bytes/string theo codec (thường UTF-8) | `text` / `varchar` / `ascii` | `STRING` |
| `boolean` / `Boolean` | Boolean | Chuỗi `true/false` hoặc `0/1` theo quy ước | `boolean` | `BOOLEAN` |
| `int` / `Integer` | Int32 | Chuỗi số hoặc bytes tự mã hóa | `int` (32 bit) | `INTEGER` (64 bit) |
| `long` / `Long` | Int64 | Chuỗi số; lệnh số nguyên khi hợp lệ | `bigint` (64 bit) | `INTEGER` (64 bit) |
| `float` / `double` | Double (BSON không có Float32) | Chuỗi thập phân hoặc score của sorted set (double) | `float` / `double` | `FLOAT` (double) |
| `BigDecimal` | Decimal128 khi nằm trong miền hỗ trợ; hoặc chuỗi theo quy ước | Chuỗi thập phân hoặc số nguyên theo đơn vị nhỏ nhất | `decimal` | Chuỗi decimal hoặc số nguyên đã scale |
| `BigInteger` | Không có BSON BigInteger tùy ý; cần kiểm tra miền/encode | Chuỗi số tùy ý nếu chỉ lưu/đọc | `varint` | Không có integer vượt 64 bit; dùng chuỗi/biểu diễn khác |
| `UUID` | Binary subtype 4 (standard) hoặc canonical string | String/bytes | `uuid`, `timeuuid` khi ngữ nghĩa phù hợp | Thường dùng canonical string |
| `Instant` | BSON DateTime: milliseconds từ epoch UTC | ISO-8601/epoch theo quy ước | `timestamp`: milliseconds từ epoch | `datetime` với offset/zone thích hợp |
| `LocalDate` | Chuỗi ISO hoặc quy ước DateTime riêng | Chuỗi ISO `yyyy-MM-dd` | `date` | `date` |
| `LocalTime` | Chuỗi ISO / số nguyên tùy thiết kế | Chuỗi ISO / số nguyên tùy thiết kế | `time` | `localtime` / `time` theo nghiệp vụ |
| `byte[]` / `ByteBuffer` | BSON Binary | Raw bytes trong value | `blob` (`ByteBuffer`) | Byte array khi đúng kiểu property hỗ trợ |
| `List<T>` | BSON Array, phần tử có thể lồng nhau | Redis List/Set/Sorted Set hoặc một value đã serialize | `list<T>`, `set<T>` nếu phần tử thuộc kiểu CQL hợp lệ | Array của kiểu property được hỗ trợ; không phải mảng map lồng nhau tùy ý |
| `Map<String,T>` | Embedded document nếu khóa phù hợp | Redis Hash hoặc JSON/protobuf trong value | `map<K,V>` với kiểu CQL hợp lệ | Map dùng làm tham số/kết quả Cypher; **không lưu nguyên map làm một property** |
| `enum` | Thường lưu tên có quy ước | String/bytes | Thường dùng `text` hoặc mã có quy ước | Thường dùng `STRING` |

**Phải phân biệt “driver có thể chuyển đổi được” với “giá trị được lưu không đổi”.** Ví dụ `Instant` trong Java giữ độ chính xác nano giây, nhưng BSON DateTime và Cassandra `timestamp` thường lưu **mili giây**. Dữ liệu nano giây sẽ mất nếu chỉ ghi vào một trường timestamp loại đó.

### 2.1. Primitive, wrapper và trường không bắt buộc

Trong Java, `int` và `boolean` không chứa `null`, còn `Integer` và `Boolean` có thể chứa. Khi database trả về giá trị thiếu hoặc `null`, không nên vô tình biến chúng thành `0` hay `false`: những giá trị đó có thể làm đổi nghĩa nghiệp vụ.

Ví dụ trạng thái “chưa xác minh” khác với “đã xác minh và kết quả false”. Một trường Java có thể biểu diễn rõ sự khác biệt bằng wrapper, một kiểu trạng thái hoặc DTO riêng. `Optional<T>` hữu ích ở tầng API/service nhưng **không nên mặc định mọi persistence mapper đều tự hiểu `Optional`**. Hãy xác định cách chuyển `Optional.empty()` thành vắng field, `null` hay giá trị mặc định.

Với Java record, constructor nhận đủ các thành phần được khai báo; một số mapper cần cấu hình codec, constructor binding hoặc module hỗ trợ. Kiểm thử round-trip phải dùng đúng mapper đang chạy trong ứng dụng, không chỉ so sánh JSON bằng mắt.

## 3. MongoDB: từ Java sang BSON

MongoDB lưu document theo **BSON**, trong đó mỗi field có kiểu độc lập. Đây là lợi thế khi cần cấu trúc lồng nhau nhưng cũng có nghĩa phải chọn kiểu số, thời gian và ID phù hợp để truy vấn/sắp xếp không gây bất ngờ.

### 3.1. Kiểu BSON cơ bản và ví dụ Java

MongoDB Java Sync Driver có thể thao tác trực tiếp bằng `org.bson.Document`. Với mô hình `OrderSnapshot` ở trên, một ánh xạ có chủ đích là:

~~~java
import org.bson.Document;
import org.bson.types.Decimal128;

import java.util.Date;
import java.util.stream.Collectors;

Document doc = new Document("_id", order.orderId().toString())
    .append("customerId", order.customerId().toString())
    .append("total", new Decimal128(order.total()))
    .append("currency", order.currency())
    .append("createdAt", Date.from(order.createdAt()))
    .append("status", order.status().name())
    .append("items", order.items().stream()
        .map(item -> new Document("sku", item.sku())
            .append("quantity", item.quantity())
            .append("unitPrice", new Decimal128(item.unitPrice())))
        .collect(Collectors.toList()))
    .append("attributes", new Document(order.attributes()));

collection.insertOne(doc);
~~~

Đoạn mã giả định biến `order` kiểu `OrderSnapshot` và `collection` kiểu `MongoCollection<Document>` đã được khởi tạo. Sử dụng UUID dưới dạng chuỗi để ví dụ rõ ràng, không nhằm khẳng định chuỗi là lựa chọn tốt nhất cho mọi hệ thống.

Ví dụ document sau khi ghi có cấu trúc khái niệm:

~~~javascript
{
  _id: "11111111-1111-1111-1111-111111111111",
  customerId: "22222222-2222-2222-2222-222222222222",
  total: NumberDecimal("123456.78"),
  currency: "VND",
  createdAt: ISODate("2026-11-29T09:30:00.123Z"),
  status: "NEW",
  items: [
    { sku: "P-01", quantity: 2, unitPrice: NumberDecimal("61728.39") }
  ],
  attributes: { channel: "mobile" }
}
~~~

`NumberDecimal`/`ISODate` ở đây là cách thể hiện quen thuộc trong MongoDB Shell, **không phải JSON chuẩn**. Trong JSON mở rộng (*Extended JSON*), cùng BSON type có cách ký hiệu khác. Không được suy rằng chuyển về JSON chuẩn rồi parse lại luôn giữ nguyên BSON Decimal128, Date và Binary.

### 3.2. Số, tiền tệ và miền Decimal128

MongoDB có BSON Int32, Int64, Double và Decimal128. `BigDecimal` của Java có độ chính xác tùy ý; **Decimal128 không giữ được mọi BigDecimal có thể biểu diễn**. Decimal128 có tối đa **34 chữ số có nghĩa** và giới hạn về số mũ. Nếu giá trị vượt miền Decimal128 hoặc codec không có quy tắc ánh xạ, việc chuyển đổi có thể gây lỗi hoặc cần chính sách làm tròn đã được thống nhất.

Ví dụ không nên làm:

~~~java
double approximate = order.total().doubleValue(); // Mất tính chính xác thập phân.
doc.append("total", approximate);                // BSON Double.
~~~

Với tiền tệ, các lựa chọn hợp lý gồm:

- Dùng **Decimal128** khi miền tiền và precision/scale đã được kiểm chứng.
- Dùng **số nguyên đơn vị nhỏ nhất** (ví dụ xu/cents) khi có scale cố định, có thể dùng Long nếu không vượt 64 bit.
- Dùng **chuỗi decimal chuẩn hóa** nếu cần giữ số lớn hơn miền native, đồng thời chấp nhận rằng so sánh/sắp xếp như số đòi hỏi xử lý bổ sung.

Không lưu số tiền qua `double` chỉ vì API chấp nhận. Cũng cần lưu `currency` và chính sách scale, vì “123.45” không thể tự cho biết đơn vị tiền.

### 3.3. UUID, ObjectId và nhất quán trong khóa truy vấn

MongoDB mặc định thường dùng `ObjectId` cho `_id` khi ứng dụng không cấp. Đó là kiểu BSON riêng (`org.bson.types.ObjectId`), **khác** `UUID` của Java. Có thể chọn ObjectId, UUID hoặc chuỗi làm ID nhưng phải dùng thống nhất trong tất cả collection, query và API.

Nếu chọn UUID dạng BSON Binary, cần cấu hình **UUID representation** nhất quán, thường dùng subtype 4 (*standard*). Lịch sử MongoDB Java Driver có các biểu diễn UUID legacy khác nhau; đọc UUID được tạo bởi hệ cũ mà không xác định biểu diễn có thể dẫn tới không khớp khóa hoặc lỗi codec. Khi migration, kiểm tra giá trị thực trên đĩa trước khi thay cấu hình driver.

### 3.4. Ngày giờ và cấu trúc lồng nhau

`Date.from(Instant)` chuyển thời điểm sang BSON DateTime (mili giây UTC). Nếu `Instant` ban đầu chứa nano giây dưới mức mili giây, phần đó không được bảo toàn. `LocalDate` biểu diễn **ngày lịch không có múi giờ**, nên không nên tự chuyển thành “00:00 UTC” nếu nghiệp vụ thực ra dùng ngày địa phương. Có thể lưu ISO `yyyy-MM-dd` hoặc một quy ước khác được công bố; lựa chọn ảnh hưởng việc sắp xếp và lọc khoảng.

MongoDB cho document và array lồng nhau, có thể biểu diễn `items` trực tiếp. Nhưng nếu danh sách tăng vô hạn, document có giới hạn kích thước BSON khoảng **16 MiB**, và việc cập nhật lồng nhau dễ tranh chấp. Với dữ liệu lớn hoặc đọc/ghi độc lập, nên tách collection hoặc dùng mô hình khác.

Field key từ `Map<String, String>` phải được kiểm tra: tên field chứa dấu `.`, ký tự `$` hoặc ký tự đặc biệt có thể có quy tắc xử lý/hạn chế trong driver, lệnh update, index và công cụ ngoài. Không dùng key từ người dùng làm đường field trực tiếp mà chưa xác định quy tắc escape/validation.

### 3.5. Mã hóa/giải mã object

`Document` là ánh xạ rõ ràng nhưng dễ lặp code. MongoDB Java Driver hỗ trợ **codec registry/POJO codec**; Spring Data MongoDB có converter và cơ chế mapping riêng. Khi dùng tự động mapping, cần cấu hình/kiểm thử tên field, enum, UUID, `BigDecimal`, `Instant`, bản ghi Java (`record`) và class có constructor đặc biệt. Việc một thư viện hỗ trợ kiểu nào phụ thuộc **phiên bản driver/framework cùng cấu hình codec**; ví dụ trên cố ý ánh xạ thủ công để lộ các quyết định quan trọng.

## 4. Redis: dữ liệu là bytes, cấu trúc và codec do ứng dụng chọn

Redis không lưu trực tiếp Java object hoặc “column type” của field. Redis cung cấp các **data structure** như String, Hash, List, Set, Sorted Set và Stream, với key/value ở mức giao thức được biểu diễn theo bytes. Client Java sử dụng codec/serializer để chuyển `String`, JSON, Protobuf hoặc bytes vào các cấu trúc đó.

### 4.1. Chọn cấu trúc theo cách truy cập

| Dữ liệu trong Java | Cách lưu Redis thường gặp | Hệ quả |
| --- | --- | --- |
| Một đối tượng cache hoàn chỉnh | `SET key jsonBytes` / JSON text theo serializer | Dễ lưu trữ và lấy nguyên đối tượng; cập nhật riêng field cần đọc/ghi lại hoặc tính năng phù hợp |
| `Map<String, String>` | `HSET key field value` / Hash | Đọc/sửa một field thuận tiện; các field vẫn cần quy ước mã hóa |
| Danh sách có thứ tự chèn | List, ví dụ `LPUSH` / `LRANGE` | Phù hợp hàng đợi/danh sách đơn giản, không tự là index tìm kiếm thuộc tính |
| Tập không trùng | Set, ví dụ `SADD` | Phù hợp membership; không có thứ tự nghiệp vụ |
| Bảng xếp hạng/thời gian | Sorted Set với score kiểu double | Có thứ tự theo score; phải xét độ chính xác và giá trị trùng score |
| Sự kiện tiếp nối | Stream, ví dụ `XADD` / `XREADGROUP` | ID, field và consumer semantics do Redis cung cấp; dữ liệu vẫn cần schema ứng dụng |

Ví dụ dùng Lettuce API đồng bộ và Redis Hash cho **projection phục vụ đọc** của đơn hàng:

~~~java
import io.lettuce.core.api.StatefulRedisConnection;
import java.util.Map;

// redisClient đã được khởi tạo và quản lý vòng đời ở application scope.
try (StatefulRedisConnection<String, String> connection = redisClient.connect()) {
    var commands = connection.sync();
    String key = "order:view:" + order.orderId();
    commands.hset(key, Map.of(
        "customerId", order.customerId().toString(),
        "total", order.total().toPlainString(),
        "currency", order.currency(),
        "createdAt", order.createdAt().toString(),
        "status", order.status().name()
    ));
    commands.expire(key, 300); // TTL 300 giây cho dữ liệu cache.

    Map<String, String> fields = commands.hgetall(key);
    // Mapper ứng dụng parse UUID, BigDecimal, Instant, enum và validate.
}
~~~

Với Hash trên, `total` là **chuỗi decimal**, `createdAt` là chuỗi ISO-8601. Redis không tự hiểu chúng là `BigDecimal` và `Instant`; Java mapper chịu trách nhiệm parse, validate và xử lý field thiếu. TTL là quyết định của cache, không phù hợp nếu đây là bản ghi đơn hàng có thẩm quyền cần lưu bền vững.

### 4.2. Biểu diễn số khi cần phép toán nguyên tử

Redis hỗ trợ các lệnh số nguyên như `INCRBY` cho giá trị String có biểu diễn số nguyên hợp lệ trong miền được hỗ trợ. Nếu cần biến đổi tồn kho bằng thao tác nguyên tử, thường dùng **số nguyên** thay vì ghi chuỗi JSON rồi thực hiện read–modify–write tại client.

~~~text
SET stock:P-01 100
DECRBY stock:P-01 2
GET stock:P-01
~~~

`DECRBY` nguyên tử với **một lệnh**, nhưng tự nó không ngăn tồn kho âm; kiểm tra và trừ chỉ khi đủ hàng cần cơ chế nguyên tử phù hợp (ví dụ Lua script hoặc thao tác có điều kiện) và chính sách retry. Với tiền tệ, có thể dùng số nguyên đơn vị nhỏ nhất, nhưng phải xét overflow và scale. Sorted Set score sử dụng **double**; không nên dùng score làm nguồn sự thật cho số tiền cần chính xác thập phân.

### 4.3. Serializer/versioning và dữ liệu nhị phân

Khi dùng String codec UTF-8, chỉ các giá trị được mã hóa thành chuỗi mới có thể đọc như chuỗi. Một value chứa bytes Protobuf hoặc ảnh không thể đọc an toàn bằng `StringRedisCodec` tùy tiện. Nếu cần bytes, hãy dùng codec có kiểu value phù hợp, ví dụ `RedisCodec<String, byte[]>` trong Lettuce, hoặc thao tác raw bytes theo client đã chọn.

Nếu dùng JSON cho cache:

~~~json
{
  "schemaVersion": 2,
  "orderId": "11111111-1111-1111-1111-111111111111",
  "total": "123456.78",
  "currency": "VND",
  "createdAt": "2026-11-29T09:30:00.123Z",
  "status": "NEW"
}
~~~

`total` là chuỗi có chủ đích. Đây là một **hợp đồng dữ liệu của ứng dụng**, không phải “Redis tự ánh xạ `BigDecimal`”. `schemaVersion` cho phép reader nhận biết định dạng cũ và mới khi rollout nhiều phiên bản service. Không nên dùng **Java native serialization** (`ObjectOutputStream`/`Serializable`) như một định dạng lưu trữ lâu dài giữa nhiều phiên bản triển khai: nó ràng buộc vào class, khó kiểm tra và có rủi ro bảo mật nếu giải mã dữ liệu không đáng tin cậy.

## 5. Cassandra: Java type đối chiếu CQL type rõ ràng

Cassandra định nghĩa kiểu ở **schema CQL**. Java Driver hỗ trợ codec cho nhiều kiểu thường gặp; với driver dòng 4.x, bảng ánh xạ quan trọng gồm:

| CQL | Java thường dùng | Ghi chú |
| --- | --- | --- |
| `ascii`, `text`, `varchar` | `String` | `ascii` có giới hạn bộ ký tự; dùng `text` khi dữ liệu Unicode |
| `boolean` | `Boolean` / `boolean` | Kiểm tra null trước khi ép thành primitive |
| `int` / `smallint` / `tinyint` | `Integer` / `Short` / `Byte` | Chọn đúng miền số có dấu |
| `bigint` / `counter` | `Long` | `counter` có ngữ nghĩa cập nhật riêng, không xử lý như một cột bigint thông thường |
| `varint` | `BigInteger` | Có thể vượt miền 64 bit |
| `decimal` | `BigDecimal` | Hỗ trợ decimal có độ chính xác tùy ý theo miền của hệ và giới hạn tài nguyên |
| `float` / `double` | `Float` / `Double` | Số dấu phẩy động, không dùng để lưu tiền chính xác |
| `uuid` / `timeuuid` | `UUID` | `timeuuid` mang ngữ nghĩa time-based, không đồng nhất UUID bất kỳ |
| `timestamp` | `Instant` | Giá trị thời điểm độ phân giải mili giây |
| `date` | `LocalDate` | Ngày lịch không gắn múi giờ |
| `time` | `LocalTime` | Giờ trong ngày; CQL hỗ trợ độ phân giải nano giây |
| `duration` | `CqlDuration` | Có phần tháng, ngày, nano giây; không luôn tương đương `java.time.Duration` |
| `blob` | `ByteBuffer` | Chú ý vị trí/limit và xử lý bộ nhớ |
| `inet` | `InetAddress` | Địa chỉ IPv4/IPv6 |
| `list<T>` / `set<T>` | `List<T>` / `Set<T>` | Kiểu phần tử phải có codec hợp lệ |
| `map<K,V>` | `Map<K,V>` | Kiểu key/value phải tương thích CQL |
| UDT / tuple | `UdtValue` / `TupleValue` | Cần codec/mapping theo định nghĩa schema |

**Các bảng hỗ trợ chính xác tùy phiên bản driver/Cassandra** và kiểu CQL được sử dụng. Với kiểu mới hoặc custom, có thể cần đăng ký codec. Không suy rằng Java `Object` hay mọi generic type đều có thể tự động ghi thành CQL.

### 5.1. Ví dụ schema và prepared statement

~~~sql
CREATE TABLE order_snapshots_by_id (
    order_id     uuid PRIMARY KEY,
    customer_id  uuid,
    total        decimal,
    currency     text,
    created_at   timestamp,
    status       text
);
~~~

Trong Java Driver dòng 4.x:

~~~java
import com.datastax.oss.driver.api.core.cql.BoundStatement;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.Row;

// session: CqlSession được cấu hình và tái sử dụng ở application scope.
PreparedStatement insert = session.prepare(
    "INSERT INTO order_snapshots_by_id " +
    "(order_id, customer_id, total, currency, created_at, status) " +
    "VALUES (?, ?, ?, ?, ?, ?)"
);

BoundStatement bound = insert.bind(
    order.orderId(),          // UUID -> uuid
    order.customerId(),       // UUID -> uuid
    order.total(),            // BigDecimal -> decimal
    order.currency(),         // String -> text
    order.createdAt(),        // Instant -> timestamp (mili giây)
    order.status().name()     // enum -> text
);
session.execute(bound);

Row row = session.execute(
    session.prepare(
        "SELECT total, created_at FROM order_snapshots_by_id WHERE order_id = ?"
    ).bind(order.orderId())
).one();

if (row != null && !row.isNull("total")) {
    java.math.BigDecimal total = row.getBigDecimal("total");
    java.time.Instant createdAt = row.getInstant("created_at");
}
~~~

Về hiệu năng, prepared statement nên được **prepare một lần và tái sử dụng**, không prepare lại cho mỗi request như đoạn minh họa gộp đường đọc. Những phần như timeout, paging, local datacenter, consistency level, idempotency và error handling cần được cấu hình cho workload thực tế.

### 5.2. Collection và UDT không phải thay thế không giới hạn cho document

Cassandra có `list`, `set`, `map` và UDT. Nhưng nhồi danh sách `items` tăng vô hạn vào một hàng có thể tạo bản ghi/partition lớn, chi phí cập nhật và tombstone đáng kể. Nếu cần truy vấn từng `OrderItem`, thường tốt hơn là thiết kế bảng theo partition và clustering key phù hợp với access pattern, chẳng hạn `order_items_by_order`.

Với UDT, mapper phải biết schema UDT của keyspace; với UDT được dùng trong collection hoặc những trường hợp cần một giá trị bất biến, quy tắc `frozen` có thể ảnh hưởng cách cập nhật. Không nên sao chép mô hình object Java có nhiều tầng vào một cột CQL chỉ vì driver cho phép encode.

### 5.3. `null`, `UNSET` và tombstone

Trong Cassandra, **ghi `null` vào một cột** có thể tạo *tombstone* biểu diễn xóa dữ liệu; còn **`UNSET`** (khi lệnh/driver hỗ trợ) yêu cầu không thực hiện ghi cho cột đó. Đây là hai hành vi khác nhau, đặc biệt với câu lệnh cập nhật một phần.

Giả sử DTO chỉ cập nhật `status` và không chứa `total`. Mapper không được tự động ghi `total = null` nếu ý định là “giữ nguyên total”. Hãy sử dụng câu lệnh cập nhật chỉ bao gồm field cần sửa hoặc thao tác `UNSET` một cách tường minh. Khi đọc, kiểm tra `row.isNull(column)` trước khi chuyển về primitive không nullable để tránh làm sai nghĩa dữ liệu.

## 6. Neo4j: Java object sang properties và relationships

Neo4j biểu diễn thực thể bằng **node**, liên hệ bằng **relationship** và các thuộc tính bằng **property**. Nó không có mô hình lưu một object Java lồng nhau tùy ý thành một property duy nhất. Java Driver chuyển các kiểu hỗ trợ của Java thành giá trị Cypher/Bolt.

Các kiểu hay dùng gồm `String`, `boolean`, số nguyên 64 bit, số thực double, `LocalDate`, `LocalDateTime`, các kiểu ngày giờ có offset/timezone, `Duration`, point và array thuộc các kiểu property được hỗ trợ. **Map** có thể truyền như tham số Cypher nhưng **không được gắn nguyên một map làm property** của node/relationship. Một danh sách map hoặc danh sách object lồng nhau cũng không phải một property array hợp lệ chỉ vì Java có `List<Map<...>>`.

### 6.1. Ví dụ đơn hàng: node, relationship, scalar properties

~~~cypher
MERGE (c:Customer {id: $customerId})
MERGE (o:Order {id: $orderId})
SET o.totalMinor = $totalMinor,
    o.currency   = $currency,
    o.createdAt  = $createdAt,
    o.status     = $status
MERGE (c)-[:PLACED]->(o)
~~~

Java Driver:

~~~java
import java.time.OffsetDateTime;
import java.time.ZoneOffset;
import java.util.Map;

long totalMinor = order.total()
    .movePointRight(2)
    .longValueExact(); // Chỉ đúng khi currency/scale quy định 2 chữ số lẻ.

Map<String, Object> params = Map.of(
    "customerId", order.customerId().toString(),
    "orderId", order.orderId().toString(),
    "totalMinor", totalMinor,
    "currency", order.currency(),
    "createdAt", OffsetDateTime.ofInstant(order.createdAt(), ZoneOffset.UTC),
    "status", order.status().name()
);

try (var neo4jSession = driver.session()) {
    neo4jSession.executeWrite(tx -> {
        tx.run(
            "MERGE (c:Customer {id: $customerId}) " +
            "MERGE (o:Order {id: $orderId}) " +
            "SET o.totalMinor = $totalMinor, o.currency = $currency, " +
            "    o.createdAt = $createdAt, o.status = $status " +
            "MERGE (c)-[:PLACED]->(o)",
            params
        ).consume();
        return null;
    });
}
~~~

Đây là ví dụ driver Java dùng managed transaction; `driver` đã được cấu hình và quản lý vòng đời bên ngoài đoạn mã. Thao tác `MERGE` bảo đảm tìm/tạo theo pattern trong ngữ cảnh transaction nhưng **không thay thế uniqueness constraint** khi nhiều request cạnh tranh. Nếu `Customer.id` và `Order.id` phải duy nhất, cần khai báo constraint tương ứng trong Neo4j.

### 6.2. Tiền, UUID, thời gian và cấu trúc phức tạp

Neo4j `INTEGER` là số nguyên có dấu 64 bit; `FLOAT` là số dấu phẩy động. Không có property decimal với ngữ nghĩa Java `BigDecimal` tùy ý như CQL `decimal`. Ví dụ lưu `totalMinor` dưới dạng `long` an toàn **chỉ nếu** scale và miền giá trị đã được quy định. Nếu đồng tiền có số chữ số thập phân khác, phải lấy scale theo chính sách loại tiền và `longValueExact()` để phát hiện làm tròn/overflow. Một lựa chọn khác là chuỗi decimal canonical, khi đó truy vấn số phải có phương án riêng.

UUID thường được lưu dưới dạng chuỗi canonical và có thể được bảo vệ bằng uniqueness constraint. `OffsetDateTime` giúp biểu diễn thời điểm có offset, khác với `LocalDateTime` không có timezone; đọc ngược phải chọn kiểu Java có đúng ngữ nghĩa.

Với `items`, thường tạo các node/relationship như `(Order)-[:HAS_ITEM]->(OrderItem)` hoặc một cấu trúc graph theo nhu cầu traversal. Với `attributes`, có thể đặt **từng scalar property** khi khóa đã được validation, hoặc biểu diễn thành node liên quan. Không truyền nguyên `Map<String, String>` làm một property `o.attributes`; map là container tham số, không phải property scalar hợp lệ.

## 7. Các trường hợp dễ gây mất dữ liệu và sai ngữ nghĩa

### 7.1. Số thực, tiền và số nguyên lớn

Trong Java:

~~~java
new java.math.BigDecimal("0.1")
    .add(new java.math.BigDecimal("0.2"))
    .compareTo(new java.math.BigDecimal("0.3")) == 0; // true

double x = 0.1 + 0.2;
System.out.println(x); // Thường là 0.30000000000000004.
~~~

Do đó hãy xác định một **money value object** gồm amount và currency. Trước khi ghi, validate scale, dấu, mức tối đa và nguyên tắc làm tròn:

- MongoDB: `Decimal128` nếu giữ được miền giá trị; nếu không cần cách biểu diễn khác.
- Redis: chuỗi decimal có quy ước hoặc số nguyên minor units; không đưa tiền trực tiếp vào sorted-set score để làm nguồn thật.
- Cassandra: `decimal`/`BigDecimal` hoặc số nguyên có scale.
- Neo4j: số nguyên minor units trong miền Long hoặc chuỗi có quy ước.

Không được dùng `BigDecimal.doubleValue()` như bước chuyển đổi tiện lợi nếu bài toán yêu cầu độ chính xác tuyệt đối. Cũng không nên dùng `new BigDecimal(0.1)` khi muốn biểu diễn chính xác chuỗi “0.1”; hãy dùng `new BigDecimal("0.1")` hoặc cách tạo có chủ đích.

### 7.2. Thời gian: thời điểm tuyệt đối khác ngày/giờ địa phương

| Java | Ý nghĩa | Cách lưu phù hợp |
| --- | --- | --- |
| `Instant` | Một thời điểm trên dòng thời gian UTC | MongoDB Date, Cassandra timestamp (lưu ý mili giây), Redis ISO/epoch, Neo4j datetime có offset |
| `LocalDate` | Ngày lịch, không có múi giờ | Cassandra date, Neo4j date, MongoDB/Redis ISO date theo schema |
| `LocalDateTime` | Ngày giờ không gắn offset/timezone | Chỉ lưu khi nghiệp vụ thật sự cần giờ địa phương; nếu là sự kiện tuyệt đối cần chuyển với zone xác định |
| `ZonedDateTime` | Ngày giờ cùng zone như `Asia/Ho_Chi_Minh` | Lưu instant/offset và **zone ID** nếu nghiệp vụ cần tái tạo quy tắc múi giờ |

Ví dụ:

~~~java
import java.time.*;

LocalDateTime local = LocalDateTime.of(2026, 11, 29, 16, 30);
ZoneId businessZone = ZoneId.of("Asia/Ho_Chi_Minh");
Instant eventAt = local.atZone(businessZone).toInstant();
// eventAt = 2026-11-29T09:30:00Z
~~~

Chuyển `LocalDateTime` sang UTC mà không biết zone nguồn là sai nghĩa. Khi Java có nano giây nhưng kho lưu chỉ đến mili giây, hãy **quy định cách làm tròn hoặc cắt phần dư** và kiểm thử. Nếu cần sắp xếp đúng trong cùng một mili giây, dùng thêm sequence/event ID; không đặt kỳ vọng vào trường timestamp đã mất độ phân giải.

### 7.3. `null`, field vắng mặt và giá trị rỗng

| Hệ | Những trạng thái cần phân biệt |
| --- | --- |
| MongoDB | Field **không tồn tại**, field có BSON `null`, field có chuỗi rỗng hoặc array rỗng; điều kiện `$exists` khác với việc chỉ so sánh giá trị |
| Redis | Key không tồn tại, Hash field không tồn tại, key tồn tại với chuỗi rỗng; TTL có thể làm key biến mất |
| Cassandra | Cột không có giá trị khi đọc, write `null` có thể tạo tombstone, `UNSET` giữ nguyên trong thao tác cập nhật phù hợp |
| Neo4j | Gán property thành `null` sẽ **xóa property**; không có “property tồn tại với null” theo cách BSON document |

Đặt một default ở mapper (ví dụ field `status` thiếu ⇒ `NEW`) chỉ an toàn nếu đó là **hợp đồng versioning được quy định**. Nếu dữ liệu thiếu thực ra báo lỗi, default có thể che dữ liệu hỏng. Trong API PATCH nên phân biệt “không gửi field” với “gửi field để xóa”; có thể cần kiểu như `PatchField<T>` thay cho một DTO toàn `null`.

### 7.4. Enum, UUID và dữ liệu từ phiên bản cũ

Lưu enum theo `name()` thường dễ đọc và mở rộng hơn lưu `ordinal()`, nhưng **đổi tên enum** vẫn phá dữ liệu cũ. Nếu cần rename, dùng mã lưu trữ ổn định (chẳng hạn `"PAYMENT_PENDING"`) và mapper chuyển sang enum Java, có xử lý unknown value. Không vội map một trạng thái chưa biết thành trạng thái hợp lệ như `PAID`.

UUID phải dùng một quy ước thống nhất: BSON Binary subtype 4 hay chuỗi canonical trong MongoDB; `uuid` của Cassandra; string/bytes ở Redis; string trong Neo4j. API Java nên giữ `UUID` ở miền nghiệp vụ khi thích hợp và chỉ đổi biểu diễn tại persistence adapter. Trộn chữ hoa, ký tự gạch nối hoặc binary legacy có thể dẫn đến không tìm thấy bản ghi dù ID “nhìn có vẻ giống nhau”.

### 7.5. Collection, map và thứ tự phần tử

`List` có ý nghĩa thứ tự; `Set` chủ yếu diễn đạt membership; `Map` biểu diễn ánh xạ từ key đến value. Khi chuyển đổi:

- MongoDB Array giữ thứ tự phần tử; embedded documents hỗ trợ cấu trúc lồng nhau nhưng kích thước document có giới hạn.
- Redis List có thứ tự; Set không đảm bảo thứ tự; Sorted Set theo score; Hash không nên dùng như danh sách có thứ tự.
- Cassandra `list` và `set`/`map` có ngữ nghĩa cập nhật, thứ tự và chi phí khác nhau; không nên mặc định mọi collection là một danh sách theo thứ tự do ứng dụng gửi.
- Neo4j array property chỉ hỗ trợ kiểu phần tử cho phép; danh sách object lồng nhau cần mô hình node/relationship hoặc mã hóa khác với đánh đổi truy vấn.

Đừng chuyển một Java `Set` sang JSON Array rồi mặc định output có thứ tự ổn định nếu không đặt quy tắc sắp xếp. Với JSON dùng làm hash/idempotency, cần canonical serialization, xử lý thứ tự key và kiểu số rõ ràng.

### 7.6. Kiểu nhị phân và vấn đề charset

Redis có thể lưu bytes bất kỳ, MongoDB BSON Binary có subtype, Cassandra `blob` gắn với `ByteBuffer` và Neo4j có property byte array. Khi trao đổi chuỗi Unicode, dùng encoding rõ ràng như UTF-8 và kiểm thử với tiếng Việt có dấu, ký tự emoji, ký tự tổ hợp và dấu cách. Không diễn giải byte payload thành String theo charset mặc định của hệ điều hành.

Với `ByteBuffer`, `position` và `limit` quyết định vùng bytes được đọc, và dữ liệu có thể chia sẻ bộ nhớ. Khi cần tách snapshot bất biến, hãy sao chép hoặc xử lý defensively; không tự giả định `buffer.array()` luôn khả dụng hoặc chứa đúng vùng bytes cần lưu.

## 8. Tổ chức mapper trong kiến trúc Java

Nên tách **mô hình nghiệp vụ** khỏi **representation adapter**. Mỗi adapter chịu trách nhiệm hai chiều `toStore` và `fromStore`, xác thực thông tin trước khi ghi và xử lý dữ liệu không hợp lệ khi đọc. Ví dụ:

~~~java
interface OrderPersistenceMapper<Stored> {
    Stored toStore(OrderSnapshot order);
    OrderSnapshot fromStore(Stored stored);
}

// Adapter MongoDB: OrderSnapshot <-> org.bson.Document.
// Adapter Redis:   OrderSnapshot <-> Map<String, String> hoặc JSON bytes.
// Adapter Cassandra: các cột trong Row / BoundStatement.
// Adapter Neo4j:   node + relationship + các property phù hợp.
~~~

Interface trên chỉ minh họa **ranh giới thiết kế**. Không bắt buộc ép cả bốn hệ implement cùng một mapper trả về toàn bộ `OrderSnapshot`: Redis có thể chỉ chứa projection ngắn, Cassandra có nhiều bảng theo access pattern, Neo4j nhấn mạnh relationship. Các DTO lưu trữ nên phản ánh thông tin thực sự có trong mỗi kho. Nếu projection thiếu `items`, không được tự khôi phục một danh sách rỗng rồi tuyên bố đó là dữ liệu gốc.

### 8.1. Quy tắc codec và schema version

Khi dùng JSON, BSON codec, CQL codec hoặc Bolt value conversion, cần **ghi lại chính xác** các quy tắc:

1. Field name, ID, enum và định dạng ngày giờ được chuẩn hóa như thế nào.
2. Monetary amount được lưu theo Decimal128/decimal, chuỗi hay minor units; scale và currency ở đâu.
3. Khi field thiếu, `null` hoặc kiểu mới, reader xử lý ra sao.
4. Những field nào có thể thêm/xóa khi triển khai hỗn hợp version.
5. Dữ liệu lỗi được ghi log, bỏ qua, cách ly hay chặn toàn bộ thao tác.

Ví dụ phiên bản v1 lưu `total` dạng JSON number và phiên bản v2 lưu chuỗi decimal để tránh mất precision. Reader mới có thể chấp nhận cả hai dạng **trong giai đoạn chuyển đổi**, nhưng phải phân biệt số thập phân chính xác với số đã đi qua `double`; không thể khôi phục các chữ số đã mất trong v1. Sau khi migration và loại bỏ producer v1, có thể thu hẹp hợp đồng về một kiểu duy nhất.

Không cần thêm `schemaVersion` cho mọi cột CQL hay property nếu schema quản lý đủ; nhưng với blob/JSON tự serialize, field version là một công cụ hữu ích để reader biết cấu trúc payload.

### 8.2. Chọn một nguồn sự thật và quản lý projection

Ví dụ `OrderSnapshot` được lưu chính trong MongoDB, đồng thời Redis giữ cache, Cassandra có lịch sử sự kiện và Neo4j giữ quan hệ khách hàng–đơn hàng. Các kho này **không có một transaction ACID tự động xuyên cả bốn hệ**. Đồng bộ projection cần cơ chế phát sự kiện/outbox hoặc quy trình thích hợp, idempotency key, phiên bản bản ghi và khả năng khôi phục khi lỗi.

Kiểu dữ liệu cũng ảnh hưởng tính nhất quán: nếu MongoDB giữ Decimal128 còn Neo4j lưu total đã làm tròn thành Long, hai giá trị có thể lệch dù đồng bộ thành công. Hãy xác định conversion và validation tại từng adapter, ghi rõ những trường projection chỉ dùng cho hiển thị hoặc ranking và những trường không được dùng tính tiền.

## 9. Kiểm thử round-trip và tương thích dữ liệu

Một mapping chỉ được xem là đúng khi **ghi và đọc lại dữ liệu thực** qua driver/serializer trong môi trường đã cấu hình, chứ không chỉ kiểm tra `toStore` trả về object mong muốn.

| Ca kiểm thử | Dữ liệu biên | Điều cần chứng minh |
| --- | --- | --- |
| **Số nguyên** | `0`, `-1`, giá trị biên 32/64 bit | Không overflow, không mất dấu hoặc âm thầm chuyển qua double |
| **BigDecimal** | `0.01`, số lớn, scale khác nhau | Giữ giá trị chính xác; fail rõ ràng khi vượt miền Decimal128/Long |
| **Thời gian** | Trước epoch, nano giây, UTC và nhiều timezone | Biết rõ mức chính xác sau round-trip, không tráo ngày địa phương với instant |
| **UUID** | UUID chuẩn, UUID legacy lưu trong BSON | Đọc/ghi, tìm theo ID và migration dùng đúng biểu diễn |
| **Null/vắng mặt** | Field thiếu, `null`, chuỗi rỗng | Giữ đúng ý nghĩa PATCH/default và không tạo tombstone ngoài ý muốn |
| **Unicode** | Tiếng Việt, emoji, ký tự tổ hợp | UTF-8/codec không làm biến dạng nội dung |
| **Collection** | Rỗng, trùng, nhiều phần tử, lồng nhau | Giữ cardinality/thứ tự đúng với mô hình đích |
| **Enum mới** | Giá trị status chưa có trong version cũ | Reader phản ứng theo hợp đồng, không suy diễn trạng thái thanh toán |
| **Phiên bản schema** | Producer v1 và reader v2, hoặc ngược lại | Triển khai hỗn hợp version đọc đúng hoặc từ chối có kiểm soát |
| **Tải/giới hạn** | Document lớn, hash nhiều field, collection lớn | Phát hiện giới hạn và chi phí truy vấn trước production |

Ví dụ kiểm tra tiền bằng Java:

~~~java
import java.math.BigDecimal;

static void assertMoneyEqual(BigDecimal expected, BigDecimal actual) {
    if (actual == null || expected.compareTo(actual) != 0) {
        throw new AssertionError("Amount changed after persistence round-trip");
    }
}
~~~

`compareTo` kiểm tra **giá trị số**; `equals` của `BigDecimal` còn xét **scale** (ví dụ `2.0` và `2.00` không `equals`). Nếu nghiệp vụ yêu cầu giữ nguyên scale, phải kiểm tra thêm `expected.scale() == actual.scale()`. Với timestamp lưu độ phân giải mili giây, so sánh cần dựa vào **quy tắc làm tròn đã công bố**, tránh giả định dữ liệu nano giây được giữ nguyên.

Với Redis, thử cùng **codec** và data structure của production; với MongoDB, thử đúng `CodecRegistry`, collection và UUID representation; với Cassandra, thử cả `UNSET`/null và đúng kiểu CQL; với Neo4j, thử giá trị node, array và relationship thay vì chỉ đọc lại một tham số Cypher. Đặt dữ liệu mẫu trong test riêng, có cleanup và không nhầm dữ liệu cache với dữ liệu có thẩm quyền.

## 10. Bài tập vận dụng

Thiết kế API Java `GET /orders/{orderId}` trả thông tin đơn hàng gồm UUID, tổng tiền `BigDecimal("123456.78")`, ngày tạo `Instant`, trạng thái, danh sách hàng và tùy chọn `couponCode`. Hệ thống dùng MongoDB làm nguồn chính; Redis cache kết quả; Cassandra phục vụ truy vấn theo customer/thời gian; Neo4j biểu diễn quan hệ giữa khách hàng, đơn và sản phẩm.

Hãy thực hiện theo trình tự:

1. **Lập bảng mapping** cho từng field giữa `OrderSnapshot` và bốn representation, ghi rõ mọi trường không tồn tại ở một projection.
2. **Chọn cách lưu tổng tiền** ở từng kho, chứng minh không mất precision, nhất là khi Neo4j dùng minor units và Redis lưu chuỗi.
3. **Đặt quy tắc ngày giờ và UUID** chung, xét precision milliseconds và subtype BSON khi nâng cấp driver.
4. **Mô tả `couponCode` thiếu/null/rỗng** ở MongoDB, Redis Hash, CQL và Neo4j property; xác định API PATCH phải xử lý ra sao.
5. **Viết integration test round-trip** với ít nhất một đối tượng không có coupon, một đối tượng chứa emoji trong tên mặt hàng, một tổng tiền lớn và một timestamp có nano giây.
6. **Thử nâng schema**, thêm `discountAmount` với default nghiệp vụ rõ ràng; chứng minh reader cũ và reader mới không làm mất dữ liệu trong giai đoạn chuyển đổi.

Một lời giải tốt sẽ **nói rõ nơi mất thông tin là có chủ đích** (ví dụ cache chỉ giữ projection, timestamp được làm tròn mili giây) và nơi mất thông tin là **lỗi** (ví dụ tiền bị chuyển sang double, enum lạ bị map thành `PAID`, coupon thiếu bị hiểu thành đã xóa).

## 11. Nguyên tắc cần ghi nhớ

Ánh xạ kiểu Java sang NoSQL là **thiết kế hợp đồng dữ liệu**, không chỉ là chọn một annotation hay gọi `toJson()`. Với MongoDB phải hiểu BSON, Decimal128, Date và UUID; với Redis phải chọn data structure cùng codec/serializer; với Cassandra phải tôn trọng kiểu CQL, collection, null/UNSET và codec; với Neo4j phải phân biệt property scalar/array với graph relationship.

Khi cần lưu giá trị tiền, thời gian, ID hoặc dữ liệu tùy chọn, hãy ghi rõ **miền giá trị, độ chính xác, ngữ nghĩa vắng mặt và quy tắc đọc ngược**. Sau đó kiểm tra round-trip trên chính driver và cấu hình triển khai. Cách làm này giúp ứng dụng Java vừa truy cập hiệu quả bốn hệ NoSQL, vừa duy trì ý nghĩa dữ liệu qua nâng cấp, phân tán tải, đồng bộ projection và xử lý lỗi.
