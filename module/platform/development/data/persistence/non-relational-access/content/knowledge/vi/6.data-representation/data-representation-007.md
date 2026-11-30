# Tập hợp, đối tượng lồng nhau và dữ liệu nhị phân

## 1. Vì sao biểu diễn dữ liệu ảnh hưởng trực tiếp đến truy cập NoSQL?

Một ứng dụng Java có thể cần lưu đơn hàng gồm nhiều dòng sản phẩm, địa chỉ giao hàng có các trường con, nhãn phân loại và một tệp đính kèm. Khi đưa đối tượng đó vào cơ sở dữ liệu, ba câu hỏi lập tức xuất hiện:

1. **Tập hợp** nên giữ dưới dạng danh sách có thứ tự, tập giá trị không trùng, ánh xạ khóa–giá trị hay nhiều bản ghi riêng?
2. **Đối tượng lồng nhau** nên được nhúng trực tiếp, tách thành thực thể tham chiếu hay mô hình hóa bằng quan hệ?
3. **Dữ liệu nhị phân** nên lưu cùng bản ghi, ở một kho tệp/chunk riêng hay ở object storage với đường dẫn tham chiếu?

Không có một cách biểu diễn chung cho mọi kho NoSQL. **MongoDB** hỗ trợ document BSON chứa mảng và document lồng nhau; **Redis** có các cấu trúc dữ liệu theo khóa và giá trị dạng byte; **Cassandra** cung cấp các collection CQL cùng kiểu `blob`; **Neo4j** có property, danh sách giá trị thuộc tính và quan hệ giữa các nút. Khả năng truy vấn, giới hạn cập nhật, dung lượng và giao dịch của từng cách khác nhau.

Bài thuộc chương **Biểu diễn dữ liệu** của module **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS**. Mục đích là giúp người viết ứng dụng Java chọn cách ánh xạ dữ liệu cho bốn mô hình document, key–value, wide-column và graph; hiểu tác động đến driver, chỉ mục, nhất quán, mở rộng và xử lý lỗi. Phần kiến thức này là nền tảng trước khi thực hành truy vấn MongoDB, dùng Redis, thiết kế partition Cassandra và duyệt graph Neo4j.

Sau bài này, bạn cần:

- Phân biệt `List`, `Set`, `Map`, embedded object, reference và binary payload về **ngữ nghĩa nghiệp vụ**.
- Xác định khi nào nên nhúng dữ liệu và khi nào nên tách dữ liệu sang bản ghi/đối tượng khác.
- Biết cách các driver Java ánh xạ kiểu dữ liệu và những lỗi kiểu/schema dễ gặp.
- Nhận ra giới hạn về kích thước, thứ tự, tính nguyên tử và chi phí cập nhật của từng kho.
- Đề xuất phương án lưu và đọc cho một ví dụ hoàn chỉnh, có đường xử lý lỗi và kiểm thử.

## 2. Bắt đầu bằng một mô hình nghiệp vụ cụ thể

Giả sử hệ thống bán hàng có đối tượng:

~~~json
{
  "orderId": "O-1024",
  "customerId": "C-71",
  "tags": ["gift", "priority"],
  "shippingAddress": {
    "recipient": "Lan",
    "city": "Đà Nẵng",
    "postalCode": "550000"
  },
  "items": [
    {"lineId": "L-1", "sku": "BOOK-01", "quantity": 2},
    {"lineId": "L-2", "sku": "PEN-07", "quantity": 1}
  ],
  "attachment": {
    "fileName": "invoice.pdf",
    "contentType": "application/pdf",
    "sizeBytes": 182400,
    "sha256": "example-digest-placeholder",
    "storageKey": "invoices/O-1024/invoice.pdf"
  }
}
~~~

Đoạn JSON là **biểu diễn minh họa**, không phải schema mặc định của database. Trường `attachment` đang lưu **metadata và khóa tham chiếu**, chưa chứa byte của tệp. Một thiết kế khác có thể đưa byte vào bản ghi nếu tệp nhỏ và mẫu truy cập phù hợp.

Các quy tắc nghiệp vụ quan trọng hơn kiểu dữ liệu kỹ thuật:

| Dữ liệu | Câu hỏi cần trả lời | Hệ quả biểu diễn |
|---|---|---|
| `items` | Thứ tự dòng hàng có ý nghĩa không? Có thể có cùng SKU ở hai dòng? | Danh sách có `lineId` riêng thường diễn đạt tốt hơn một Set SKU |
| `tags` | Có được trùng nhãn không? Có cần thứ tự không? | Dùng Set nếu ngữ nghĩa chỉ là tập giá trị duy nhất; nếu lưu JSON array cần tự kiểm soát tính duy nhất |
| `shippingAddress` | Có phải snapshot của địa chỉ lúc mua? | Nhúng vào đơn hàng giúp bảo toàn lịch sử giao dịch |
| `attachment` | Người đọc đơn có luôn cần tải nội dung tệp không? | Nếu hiếm khi tải tệp, metadata + tham chiếu thường tránh truyền nhiều byte không cần |
| `customerId` | Đó là khóa tham chiếu tới khách hàng hay một bản sao đầy đủ của khách hàng? | Chọn khóa/quan hệ theo cách truy vấn và quyền sở hữu dữ liệu |

**Thiết kế dữ liệu tốt bắt đầu bằng bất biến và access pattern**, sau đó mới quyết định dùng collection, document, blob hay graph.

## 3. Tập hợp: List, Set, Map và sự khác biệt về ngữ nghĩa

### 3.1. Ba hình thức quen thuộc trong Java

| Hình thức | Đặc điểm cần giữ | Trường hợp sử dụng | Rủi ro khi ánh xạ |
|---|---|---|---|
| `List<T>` | Có vị trí/thứ tự; có thể chứa phần tử trùng | Các dòng đơn hàng, chuỗi bước xử lý | Database có thể không bảo đảm thứ tự nếu dùng nhiều bản ghi mà không có trường sắp xếp |
| `Set<T>` | Không trùng theo định nghĩa equality; thứ tự không phải thuộc tính cốt lõi | Nhãn, nhóm quyền, danh sách mã duy nhất | Ghi thành array nhưng không ràng buộc duy nhất khiến xuất hiện phần tử trùng |
| `Map<K,V>` | Tra cứu giá trị theo khóa; mỗi khóa ánh xạ tới một giá trị | Tùy chọn cấu hình, thuộc tính động có miền khóa được kiểm soát | Hạn chế kiểu khóa, tên trường đặc biệt, độ lớn map và truy vấn bên trong |

Ví dụ trong Java:

~~~java
import java.util.List;
import java.util.Map;
import java.util.Set;

List<String> steps = List.of("created", "paid", "shipped");
Set<String> labels = Set.of("gift", "priority");
Map<String, String> preferences = Map.of(
    "language", "vi",
    "theme", "dark"
);
~~~

Hàm `List.of`, `Set.of`, `Map.of` tạo collection không thể thay đổi bằng các thao tác thêm/xóa; chúng cũng không nhận `null`. Khi đọc dữ liệu từ DB, driver thường trả về đối tượng có kiểu triển khai và khả năng thay đổi khác. **Không nên dựa vào tính mutable/immutable của kết quả driver** nếu hợp đồng adapter chưa nêu rõ.

### 3.2. Null, vắng mặt và tập hợp rỗng

Ba trường hợp thường bị nhầm:

~~~json
{ "tags": [] }
{ "tags": null }
{ }
~~~

- Mảng rỗng có thể nghĩa là “đã biết người dùng không có nhãn”.
- `null` có thể nghĩa là “chưa xác định” nếu nghiệp vụ cho phép.
- Không có trường có thể do dữ liệu cũ, chưa được ghi hoặc do phiên bản schema khác.

Chúng **không luôn có cùng ngữ nghĩa**. MongoDB phân biệt trường vắng mặt, `null` và array rỗng trong các tình huống truy vấn; Redis khi khóa không tồn tại thường trả `nil`/null ở client, khác một giá trị đã lưu; Cassandra có quy tắc riêng cho `null`, `UNSET` và xóa giá trị; Neo4j không lưu một property có giá trị `null` như một property tồn tại.

Khi thiết kế adapter Java, hãy ghi rõ một trong các chính sách:

1. Chuẩn hóa giá trị vắng mặt thành collection rỗng **chỉ khi** nghiệp vụ coi chúng tương đương.
2. Giữ được trạng thái “chưa biết” bằng cấu trúc riêng hoặc cờ trạng thái.
3. Từ chối dữ liệu sai schema và báo lỗi đọc thay vì âm thầm xóa thông tin.

### 3.3. Thứ tự, trùng lặp và cập nhật một phần

Thứ tự của `List` trong Java không tự biến thành thứ tự truy vấn khi mỗi phần tử là một hàng hoặc nút độc lập. Cần một trường vị trí hoặc thời gian và khóa phụ xác định thứ tự ổn định. Một `Set` thường không có thứ tự được bảo đảm; khi API cần hiển thị theo thứ tự, hãy sắp xếp rõ ràng.

Với collection lớn, câu hỏi “có thể thêm hoặc sửa một phần tử mà không tải toàn bộ tập hợp không?” rất quan trọng. Mỗi database có giới hạn và thao tác riêng:

- MongoDB có toán tử cập nhật array và có thể nhúng mảng trong document.
- Redis hỗ trợ các lệnh trực tiếp trên list, set, sorted set và hash.
- Cassandra có thao tác trên collection CQL, nhưng không phù hợp với tập hợp không giới hạn hoặc mô hình đọc tùy ý.
- Neo4j phù hợp với tập hợp **quan hệ** dưới dạng các cạnh/nút, nhất là khi cần duyệt và lọc qua nhiều tầng.

## 4. Đối tượng lồng nhau: nhúng hay tham chiếu?

Trong Java, một đơn hàng có thể chứa `ShippingAddress` như một giá trị:

~~~java
import java.util.List;

record ShippingAddress(
    String recipient,
    String city,
    String postalCode
) {}

record OrderLine(
    String lineId,
    String sku,
    int quantity
) {}

record Order(
    String orderId,
    String customerId,
    ShippingAddress shippingAddress,
    List<OrderLine> items
) {}
~~~

Điều này **không bắt buộc** database phải lưu địa chỉ và dòng hàng trong cùng một bản ghi. Có hai cách tổ chức phổ biến:

**Nhúng (embed):** các trường con nằm ngay trong document/giá trị cha. Thường thuận tiện khi vòng đời dữ liệu con gắn với cha và chúng thường được đọc cùng nhau.

**Tham chiếu (reference):** bản ghi cha giữ khóa; dữ liệu con nằm ở bản ghi/collection/nút khác. Hữu ích khi dữ liệu được chia sẻ nhiều nơi, cập nhật độc lập hoặc quá lớn để nhúng hiệu quả.

| Tiêu chí | Nhúng | Tham chiếu/tách riêng |
|---|---|---|
| Đọc một tổng thể | Ít lượt lấy dữ liệu hơn nếu cùng document/giá trị | Có thể cần thêm truy vấn hoặc join/duyệt quan hệ phù hợp |
| Cập nhật | Đơn giản khi dữ liệu đi cùng cha | Linh hoạt với thực thể thay đổi độc lập |
| Tái sử dụng | Dễ tạo nhiều bản sao phải đồng bộ | Một thực thể có thể được nhiều nơi tham chiếu |
| Kích thước | Dễ gặp document/value quá lớn nếu chứa nhiều phần tử | Có thể phân trang/lưu riêng các thành phần lớn |
| Ngữ nghĩa | Hợp với value object/snapshot | Hợp với identity và vòng đời độc lập |
| Nhất quán | Một thao tác trên một document có thể nguyên tử trong phạm vi document | Giao dịch hoặc chiến lược đồng bộ phụ thuộc công nghệ và số kho |

**Ví dụ:** địa chỉ giao hàng tại thời điểm đặt hàng thường nên là snapshot trong đơn để lịch sử không thay đổi khi khách cập nhật địa chỉ tài khoản. Ngược lại, hồ sơ khách hàng có thể được tham chiếu theo `customerId` vì nó được quản lý bởi một phần nghiệp vụ khác.

Không nên tách tất cả đối tượng con chỉ để “chuẩn hóa” theo thói quen quan hệ; cũng không nên nhúng một danh sách sự kiện tăng mãi vào một document duy nhất.

## 5. Dữ liệu nhị phân: byte thực, Base64 và metadata

Một ảnh, PDF, protobuf payload hoặc tệp đã nén là **chuỗi byte**. Khi làm việc với chúng, cần phân biệt:

| Biểu diễn | Ý nghĩa | Lưu ý |
|---|---|---|
| `byte[]` của Java | Byte trong bộ nhớ JVM | Mutable; tránh chia sẻ tham chiếu nếu cần bảo toàn nội dung |
| BSON Binary | Kiểu nhị phân trong document MongoDB | Có subtype; đọc/ghi qua codec thích hợp |
| Redis String dạng bytes | Giá trị nhị phân theo key | Key/value là binary-safe nhưng chi phí RAM, TTL và giới hạn kích thước vẫn phải xét |
| Cassandra `blob` | Giá trị bytes, driver thường ánh xạ sang `ByteBuffer` | Chú ý vị trí/limit của buffer và kích thước cell |
| Dữ liệu trong JSON qua Base64 | Chuỗi ký tự biểu diễn byte | Dễ truyền JSON nhưng tăng kích thước khoảng 33% trước overhead khác |
| Object storage + reference | Nội dung tệp ở kho chuyên dụng, DB giữ khóa/metadata | Có thêm bước đọc và phải quản lý quyền truy cập, xóa, đồng bộ |

**Không coi Base64 là mã hóa bảo mật.** Bất cứ ai có chuỗi Base64 đều có thể giải mã về byte gốc. TLS bảo vệ đường truyền; mã hóa lưu trữ và phân quyền là quyết định khác.

### 5.1. Khi nào giữ byte trong database?

Có thể lưu **payload nhị phân nhỏ, giới hạn kích thước rõ và thường được lấy cùng bản ghi** nếu công nghệ hỗ trợ. Ví dụ cấu hình byte nhỏ gắn với một thiết bị có thể lưu trong MongoDB BSON Binary hoặc Cassandra `blob`.

Đối với tệp lớn, video, ảnh độ phân giải cao hoặc tệp cần tải độc lập:

- Lưu nội dung trong **object storage** hoặc cơ chế chuyên biệt như **MongoDB GridFS** khi thích hợp.
- Database giữ `storageKey`, `contentType`, `sizeBytes`, checksum, trạng thái và thông tin quyền.
- Đường tải tệp sử dụng streaming/buffer có giới hạn; tránh nạp toàn bộ hàng trăm MB vào `byte[]`.
- Thiết kế xóa file rác, đối soát dữ liệu tham chiếu và phục hồi khi upload dang dở.

**Một document MongoDB có giới hạn BSON khoảng 16 MiB.** GridFS chia tệp thành nhiều chunk, lưu metadata để truy xuất và tránh nhúng tệp lớn vào một document. Giới hạn này không được khắc phục bằng việc chỉ đổi từ Base64 sang BSON Binary khi dữ liệu vẫn vượt ngưỡng.

### 5.2. Hash, checksum và byte order

Khi lưu binary, nên xác định:

- **Định dạng và phiên bản:** `application/pdf`, `image/png`, protobuf schema version...
- **Kích thước tính bằng byte:** dùng để giới hạn upload và lập kế hoạch bộ nhớ.
- **Checksum/hash:** ví dụ SHA-256 để kiểm tra nội dung trong quá trình lưu/đồng bộ; không thay thế xác thực nguồn hoặc chữ ký số.
- **Nén và mã hóa:** chúng có thứ tự xử lý, metadata và phương thức giải mã riêng; mã hóa ngẫu nhiên có thể khiến cùng payload cho ciphertext khác nhau.
- **Endian và ký hiệu số:** khi tự tuần tự hóa số vào byte, phải có quy ước rõ thay vì dựa vào `ByteBuffer` mặc định.

Tránh dựa vào tên file do client cung cấp để xây trực tiếp đường dẫn tệp; cần sinh khóa lưu trữ an toàn và kiểm tra quyền truy cập trên mỗi yêu cầu tải.

## 6. MongoDB: document lồng nhau, array và BSON Binary

MongoDB phù hợp khi một aggregate có các thành phần thường được đọc cùng nhau. Ví dụ đơn hàng:

~~~javascript
{
  _id: "O-1024",
  customerId: "C-71",
  tags: ["gift", "priority"],
  shippingAddress: {
    recipient: "Lan",
    city: "Đà Nẵng",
    postalCode: "550000"
  },
  items: [
    {lineId: "L-1", sku: "BOOK-01", quantity: 2},
    {lineId: "L-2", sku: "PEN-07", quantity: 1}
  ],
  schemaVersion: 1
}
~~~

Java Sync Driver có thể tạo BSON document với `Document` và danh sách document con:

~~~java
import com.mongodb.client.MongoCollection;
import com.mongodb.client.MongoDatabase;
import java.util.List;
import org.bson.Document;

MongoCollection<Document> orders = database.getCollection("orders");

Document address = new Document("recipient", "Lan")
    .append("city", "Đà Nẵng")
    .append("postalCode", "550000");

List<Document> items = List.of(
    new Document("lineId", "L-1")
        .append("sku", "BOOK-01")
        .append("quantity", 2),
    new Document("lineId", "L-2")
        .append("sku", "PEN-07")
        .append("quantity", 1)
);

Document order = new Document("_id", "O-1024")
    .append("customerId", "C-71")
    .append("tags", List.of("gift", "priority"))
    .append("shippingAddress", address)
    .append("items", items)
    .append("schemaVersion", 1);

orders.insertOne(order);
~~~

Đoạn mã giả định `database` là `MongoDatabase` đã được cấu hình, xác thực và truyền qua adapter. Các mẫu code trong bài là ví dụ tại điểm sử dụng; đặt vào phương thức/lớp thích hợp, khai báo dependency và kiểm soát trường hợp lỗi khi triển khai.

### 6.1. Đọc các trường lồng nhau và chỉ mục

MongoDB hỗ trợ truy vấn theo đường dẫn trường, ví dụ `shippingAddress.city` hoặc `items.sku`. Khi điều kiện thường dùng, cần đánh giá chỉ mục phù hợp:

~~~javascript
db.orders.createIndex({customerId: 1, "items.sku": 1});
db.orders.find({
  customerId: "C-71",
  "items.sku": "BOOK-01"
});
~~~

Index trên trường array có thể trở thành **multikey index**. Một truy vấn đòi nhiều điều kiện áp dụng **cùng phần tử array** có thể cần `$elemMatch`; nếu chỉ lọc các đường dẫn riêng, các điều kiện có thể khớp ở những phần tử khác nhau. Luôn xem `explain`, số document/index key đã quét và kết quả thực tế.

### 6.2. Cập nhật một phần và nguyên tử ở mức document

~~~javascript
db.orders.updateOne(
  {_id: "O-1024", "items.lineId": "L-1"},
  {$set: {"items.$.quantity": 3}}
);
~~~

Thao tác cập nhật một document trong MongoDB có tính nguyên tử **trong phạm vi document đó**. Nếu ứng dụng cập nhật hai document hoặc đồng bộ sang Redis, cần giao dịch/cơ chế đồng bộ khác tùy yêu cầu. Thay thế toàn bộ document chỉ để sửa một quantity có thể ghi đè thay đổi của tác nhân khác; thiết kế version hoặc cập nhật có điều kiện khi có cạnh tranh ghi.

Khi mảng `items` không giới hạn, việc thêm dần có thể làm document lớn quá mức. Có thể giới hạn số dòng đơn, lưu các sự kiện riêng, phân trang trong mô hình đọc hoặc tách sang collection khi vòng đời phù hợp.

### 6.3. Lưu một binary nhỏ

~~~java
import org.bson.Document;
import org.bson.types.Binary;

byte[] signatureBytes = new byte[] {0x01, 0x02, 0x03}; // Byte mẫu để minh họa.
Document signedOrder = new Document("_id", "O-1024")
    .append("signature", new Binary(signatureBytes));
~~~

Ví dụ minh họa cú pháp; thay `signatureBytes` bằng dữ liệu hợp lệ. Không thêm tệp lớn vào document chỉ vì BSON hỗ trợ byte. Với payload lớn hoặc được tải riêng, cân nhắc GridFS hoặc object storage và lưu metadata tham chiếu.

## 7. Redis: các cấu trúc dữ liệu theo key và giá trị bytes

Redis là kho dữ liệu theo key, cung cấp nhiều cấu trúc:

| Cấu trúc | Ví dụ key | Mẫu lệnh | Ngữ nghĩa thường gặp |
|---|---|---|---|
| **String** | `order:O-1024:json` | `SET`, `GET`, `SETEX` | Giá trị bytes hoặc chuỗi đã tuần tự hóa |
| **Hash** | `order:O-1024:summary` | `HSET`, `HGET`, `HGETALL` | Trường phẳng của một đối tượng nhỏ |
| **List** | `order:O-1024:steps` | `LPUSH`, `RPUSH`, `LRANGE` | Chuỗi phần tử có thứ tự theo hướng thao tác |
| **Set** | `order:O-1024:tags` | `SADD`, `SMEMBERS` | Tập phần tử không trùng; thứ tự không bảo đảm |
| **Sorted set** | `customer:C-71:recent` | `ZADD`, `ZRANGE` | Phần tử có score phục vụ sắp xếp |
| **Stream** | `orders:events` | `XADD`, `XREADGROUP` | Bản ghi sự kiện có ID, tiêu thụ theo nhóm |

Redis **không tự hiểu JSON lồng nhau** khi lưu một JSON vào String. Nếu chỉ có Redis core, truy vấn bên trong giá trị JSON thường cần đọc/ghi cả value; các phần mở rộng như RedisJSON có API và yêu cầu triển khai riêng. Redis Hash là tập trường phẳng, không phải một cây đối tượng lồng nhau tự động.

Ví dụ lưu tóm tắt bằng Redis core:

~~~text
HSET order:O-1024:summary status PAID itemCount 2 customerId C-71
EXPIRE order:O-1024:summary 3600
SADD order:O-1024:tags gift priority
RPUSH order:O-1024:steps CREATED PAID
~~~

Các lệnh này **không tạo ra một transaction chung** cho nhiều key. Nếu cần một thao tác nhất quán trên nhiều key, phải dùng cơ chế phù hợp (transaction/script hoặc mô hình lại key), và vẫn xác định cách xử lý khi thao tác khác được ghi ở database nguồn.

### 7.1. Redis vẫn có thể lưu byte gốc

Giao thức Redis hỗ trợ binary-safe key/value. Với Lettuce, có thể dùng codec byte:

~~~java
import io.lettuce.core.RedisClient;
import io.lettuce.core.api.StatefulRedisConnection;
import io.lettuce.core.api.sync.RedisCommands;
import io.lettuce.core.codec.ByteArrayCodec;
import java.nio.charset.StandardCharsets;

// redisClient là client được khởi tạo, xác thực và quản lý vòng đời bên ngoài.
byte[] key = "thumbnail:product-7"
    .getBytes(StandardCharsets.UTF_8);
byte[] imageBytes = new byte[] {0x01, 0x02, 0x03}; // Byte mẫu, không phải ảnh thật.

try (StatefulRedisConnection<byte[], byte[]> connection =
         redisClient.connect(new ByteArrayCodec())) {
    RedisCommands<byte[], byte[]> commands = connection.sync();
    commands.setex(key, 300, imageBytes);
}
~~~

Mã cần đặt trong adapter/phương thức thực tế và cung cấp biến `imageBytes` hợp lệ. `300` là TTL 300 giây. `RedisClient` nên được dùng lại và đóng khi ứng dụng kết thúc, không tạo một client mới cho mỗi yêu cầu. Codec byte giúp tránh chuyển đổi dữ liệu nhị phân sang String không cần thiết.

Redis có chi phí bộ nhớ và chính sách eviction. Vì vậy, **cache thumbnail kích thước có kiểm soát** có thể hợp lý, trong khi một kho tệp lớn cần lưu bền thường thích hợp hơn ở object storage. Nếu Redis chỉ giữ cache, mất key và TTL hết hạn là trạng thái phải được xử lý trong đường đọc.

## 8. Cassandra: collection CQL, UDT và blob

Cassandra hỗ trợ `list`, `set`, `map` và `blob`; đồng thời có **user-defined type (UDT)** cho cấu trúc gồm nhiều trường. Tuy nhiên, cách lựa chọn kiểu dữ liệu phải xuất phát từ **partition key và truy vấn cần phục vụ**, không chỉ từ việc Java có List/Map.

Ví dụ bảng:

~~~sql
CREATE TABLE user_profiles (
    user_id uuid PRIMARY KEY,
    labels set<text>,
    preferences map<text, text>,
    recent_actions list<text>,
    thumbnail blob
);
~~~

Giả sử ứng dụng chỉ lưu một số nhãn và tùy chọn nhỏ gắn với một người dùng; kiểu collection có thể thuận tiện. Với **sự kiện tăng không giới hạn**, nhét tất cả vào `recent_actions` không phải thiết kế tốt: partition/row lớn, chi phí cập nhật và xóa tăng, khó phân trang theo thời gian. Nên mô hình hóa từng sự kiện thành các hàng được phân vùng/sắp xếp theo kiểu truy vấn thực tế.

### 8.1. Ví dụ Java Driver 4.x

~~~java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import java.nio.ByteBuffer;
import java.util.Map;
import java.util.Set;
import java.util.UUID;

PreparedStatement insert = session.prepare(
    "INSERT INTO user_profiles " +
    "(user_id, labels, preferences, thumbnail) VALUES (?, ?, ?, ?)"
);

UUID userId = UUID.randomUUID(); // Thực tế lấy từ định danh nghiệp vụ.
byte[] thumbnail = new byte[] {0x01, 0x02, 0x03}; // Byte mẫu để minh họa.

session.execute(insert.bind(
    userId,
    Set.of("vip", "newsletter"),
    Map.of("language", "vi", "theme", "dark"),
    ByteBuffer.wrap(thumbnail)
));
~~~

Đoạn mã giả định `session` là `CqlSession` đã cấu hình đúng keyspace, kết nối, xác thực và nhất quán, và có bảng tương ứng. `ByteBuffer` mang thông tin `position`/`limit`; khi chuyển về `byte[]`, đừng giả định mọi buffer đều có backing array hoặc `array()` trả đúng phần byte mong muốn. Dùng `duplicate()` và đọc `remaining()` byte khi cần copy an toàn.

~~~java
import java.nio.ByteBuffer;

static byte[] copyRemainingBytes(ByteBuffer source) {
    ByteBuffer copy = source.asReadOnlyBuffer();
    byte[] result = new byte[copy.remaining()];
    copy.get(result);
    return result;
}
~~~

### 8.2. Không biến một collection CQL thành một bảng phụ khổng lồ

Các giới hạn và đánh đổi cần nhớ:

- Collection phù hợp với **tập hợp nhỏ hoặc có kích thước được kiểm soát**; collection quá lớn có thể tạo chi phí đọc/ghi, compaction và tombstones.
- Các thao tác thêm/xóa phần tử phụ thuộc kiểu `list`, `set`, `map` và việc dữ liệu có được khai báo `frozen` hay không.
- `frozen` biểu thị giá trị được xử lý như **một đơn vị** trong nhiều ngữ cảnh, nên cập nhật một phần tử có thể đòi thay cả giá trị.
- UDT giúp nhóm các trường có cấu trúc, nhưng không biến Cassandra thành document database có truy vấn tùy ý theo mọi trường con.
- Hành vi collection dưới nhiều writer, consistency level và thao tác đồng thời cần được thử với dữ liệu thật.
- Tên bảng, partition key, clustering key và TTL quyết định khả năng đọc/ghi ở quy mô lớn nhiều hơn việc Java dùng `Set` hay `List`.

Ví dụ biểu diễn địa chỉ bằng UDT có thể phù hợp nếu thường được đọc cùng hàng:

~~~sql
CREATE TYPE shipping_address (
    recipient text,
    city text,
    postal_code text
);

CREATE TABLE orders (
    order_id uuid PRIMARY KEY,
    shipping frozen<shipping_address>
);
~~~

Đây là một ví dụ schema độc lập; trong thực tế phải tạo UDT trong keyspace thích hợp và quản lý schema migration. Trường `shipping` được lưu như một giá trị UDT trong row, với những hạn chế cập nhật của `frozen`. Nếu một đơn có hàng nghìn dòng, nên cân nhắc một bảng phục vụ truy vấn dòng hàng thay vì một collection cực lớn trong hàng đơn.

## 9. Neo4j: danh sách thuộc tính khác với quan hệ đồ thị

Graph database mô hình hóa dữ liệu qua **node, relationship, property**. Neo4j hỗ trợ các kiểu property cơ bản và **danh sách/array giá trị property được hỗ trợ**, nhưng không thể lưu một **map lồng nhau bất kỳ** trực tiếp thành property theo cách BSON lưu document lồng nhau. Map có thể được dùng làm **tham số truy vấn**, còn dữ liệu graph thường được biểu diễn qua nút và cạnh.

Ví dụ một sản phẩm có nhãn đơn giản:

~~~cypher
CREATE (p:Product {
    id: "P-7",
    name: "Sổ tay",
    tags: ["stationery", "gift"]
});
~~~

Với các dòng đơn hàng có danh tính và cần truy vấn quan hệ, có thể dùng node:

~~~cypher
MERGE (o:Order {id: $orderId})
WITH o
UNWIND $items AS item
MERGE (line:OrderLine {id: item.lineId})
SET line.sku = item.sku,
    line.quantity = item.quantity
MERGE (o)-[:HAS_LINE]->(line);
~~~

`$items` có thể là **list các map được truyền từ Java vào Cypher**; các map này phục vụ thao tác tạo node, **không phải** một property `items` chứa list map. Ví dụ giả định `lineId` là duy nhất toàn hệ thống, hoặc phải dùng khóa ghép theo ngữ cảnh đơn hàng; tạo uniqueness constraint/index phù hợp để tránh trùng node do dữ liệu/cạnh tranh.

### 9.1. Khi nào dùng property list, khi nào dùng node?

**Property list** thích hợp nếu chỉ cần giá trị đơn giản, có kích thước nhỏ, ít thay đổi và gắn với một node. **Node + relationship** hữu ích khi thành phần con:

- Có thuộc tính riêng và vòng đời riêng.
- Cần truy vấn theo nhiều hướng hoặc duyệt quan hệ.
- Được nhiều thực thể tham chiếu, chẳng hạn một sản phẩm xuất hiện ở nhiều đơn.
- Cần chỉ mục/ràng buộc riêng hay phải quản lý mối quan hệ phức tạp.

Không dùng một graph chỉ để giả lập đối tượng JSON lồng nhau nếu không có nhu cầu truy vấn quan hệ. Mỗi node và cạnh đều tạo chi phí lưu trữ, index và duyệt.

### 9.2. Byte và tệp trong graph

Neo4j có khả năng lưu các giá trị property dạng byte array theo kiểu được driver/database hỗ trợ, nhưng graph **không phải kho tệp chuyên dụng**. Với hóa đơn PDF, ảnh lớn hoặc tài liệu phải streaming, có thể lưu **metadata + storage key** trên node và đặt nội dung trong object storage. Đường tải cần xác minh quyền theo người dùng/đơn, không cung cấp URL hay khóa lưu trữ cho mọi caller không được phép.

## 10. Ánh xạ trong Java: giữ ranh giới giữa domain và storage

Trong kiến trúc có port/adapter, domain nên diễn đạt giá trị nghiệp vụ, còn adapter chịu trách nhiệm chuyển đổi sang kiểu đặc thù:

~~~mermaid
flowchart LR
    API["HTTP / message"] --> APP["Application use case"]
    APP --> PORT["OrderStore port"]
    PORT --> AD["NoSQL adapter + mapper"]
    AD --> DR["Java driver"]
    DR --> DB[("Database")]
    AD <--> STORAGE["BSON / Redis bytes / CQL UDT / Graph"]
    APP --> DOMAIN["Order + Address + OrderLine"]
~~~

Một adapter cần quy định rõ:

1. **Schema storage:** tên trường, kiểu, phiên bản và quy tắc tồn tại/vắng mặt.
2. **Mapping:** `String`, `UUID`, `Instant`, `BigDecimal`, `byte[]`/ `ByteBuffer`, collection và nested object được chuyển đổi như thế nào.
3. **Validation:** dữ liệu thiếu/sai kiểu hoặc giới hạn vượt mức được xử lý thành lỗi nào.
4. **Ownership:** khi có bản sao JSON, Redis cache, Cassandra read model, đâu là nguồn có thẩm quyền.
5. **Versioning:** khi trường được thêm, xóa hoặc đổi ý nghĩa, adapter đọc được phiên bản cũ thế nào.

### 10.1. Đề xuất model Java có bất biến rõ

~~~java
import java.util.List;
import java.util.Objects;
import java.util.Set;

record OrderSnapshot(
    String id,
    ShippingAddress shipping,
    List<OrderLine> lines,
    Set<String> tags
) {
    OrderSnapshot {
        Objects.requireNonNull(id);
        Objects.requireNonNull(shipping);
        lines = List.copyOf(lines);
        tags = Set.copyOf(tags);
        if (lines.stream().anyMatch(line -> line.quantity() <= 0)) {
            throw new IllegalArgumentException("quantity must be positive");
        }
    }
}
~~~

`List.copyOf` và `Set.copyOf` tạo snapshot collection không thể thay đổi từ bên ngoài, nhưng **không sao chép sâu các object bên trong**; với các record `OrderLine` chỉ chứa giá trị bất biến như ví dụ, chúng phù hợp. Nếu object con hoặc `byte[]` mutable, cần sao chép phòng vệ.

Ví dụ đơn giản với byte:

~~~java
import java.util.Objects;

final class StoredBinary {
    private final byte[] bytes;

    StoredBinary(byte[] source) {
        this.bytes = Objects.requireNonNull(source).clone();
    }

    byte[] copyBytes() {
        return bytes.clone();
    }
}
~~~

Không trả trực tiếp mảng nội bộ cho caller, vì một `record(byte[] bytes)` thuần túy vẫn có thể bị thay đổi từ bên ngoài dù accessor của record đã được sinh tự động.

### 10.2. Chú ý các kiểu đặc biệt

| Kiểu nghiệp vụ | Rủi ro chuyển đổi | Cách xác định hợp đồng |
|---|---|---|
| `Instant`, `LocalDate` | Múi giờ, độ chính xác thời gian, việc lưu string/epoch | Quy định lưu UTC/epoch hoặc kiểu thời gian database, định nghĩa độ chính xác |
| `BigDecimal` | Mất precision khi ép sang `double` | Dùng decimal type/codec được hỗ trợ, quy định scale và cách làm tròn |
| `UUID` | Binary representation/subtype khác giữa codec và phiên bản | Cố định codec/UUID representation khi lưu và khi đọc |
| `Map<String, ?>` | Key lạ, dữ liệu động không được kiểm soát | Giới hạn tên key, kích thước, schema và phép cập nhật |
| `byte[]` | Clone/ownership, size và encoding | Lưu bytes đúng kiểu, metadata phiên bản/checksum, kiểm tra size |
| `List<T>` | Thứ tự, giới hạn, null phần tử và mutation | Định nghĩa rõ thứ tự, unique key, giới hạn và bất biến |

Đừng tự chuyển mọi số thành `double` hoặc mọi binary thành Base64 string chỉ để tiện serialize; quyết định đó có thể làm mất độ chính xác hoặc tăng chi phí.

## 11. Đánh đổi: tính nhất quán, truy vấn và tăng trưởng dữ liệu

### 11.1. Một bản ghi lớn hay nhiều bản ghi nhỏ?

Nhúng nhiều thành phần có thể giảm round trip khi đọc toàn bộ. Tuy nhiên:

- Mỗi lần đọc có thể phải truyền các trường không cần, gây tăng network và memory.
- Có thể phải sửa cùng một document/value khi nhiều người cập nhật các thành phần độc lập.
- Mảng không giới hạn có thể chạm giới hạn kích thước hoặc gây hotspot.
- Index trên nhiều trường lồng nhau có thể làm tăng dung lượng và chi phí cập nhật.

Tách thành nhiều bản ghi giúp phân trang, cập nhật độc lập hoặc phân vùng theo truy vấn. Đổi lại, ứng dụng phải quản lý nhiều lượt đọc và có thể cần giao dịch/đồng bộ nếu các giá trị phải nhất quán cùng lúc.

### 11.2. Xác định ranh giới nguyên tử

| Kho dữ liệu | Đơn vị cập nhật cần suy nghĩ | Cần tránh giả định |
|---|---|---|
| **MongoDB** | Một document được cập nhật nguyên tử; giao dịch nhiều document có điều kiện và cấu hình riêng | Hai document được gọi liên tiếp tự là một transaction |
| **Redis** | Từng lệnh có tính nguyên tử theo ngữ nghĩa Redis; multi-command script/transaction có giới hạn riêng | Ghi nhiều key ở Redis cùng MongoDB là giao dịch chung |
| **Cassandra** | Semantics ghi, batch, collection và LWT tùy thao tác, partition và consistency | Cú pháp CQL giống SQL nghĩa là có transaction quan hệ tổng quát |
| **Neo4j** | Transaction theo database; node và relationship có thể thay đổi cùng transaction phù hợp | Transaction Neo4j tự bảo đảm ghi file ở object storage |

Với binary nằm ở object storage và metadata nằm ở database, thường không có giao dịch ACID chung. Cần chiến lược như **upload tạm → xác nhận byte/checksum → ghi metadata → dọn tệp mồ côi**, hoặc quy trình tương đương. Nếu metadata ghi trước nhưng upload thất bại, người đọc có thể nhận một tham chiếu không tồn tại.

### 11.3. Cân nhắc chỉ mục và truy vấn

- Nếu thường truy vấn `items.sku` trong MongoDB, kiểm tra multikey index và số phần tử trong array.
- Nếu truy cập theo ID và TTL, Redis có thể phù hợp với cache theo key; đừng thiết kế tìm kiếm tùy ý trong JSON String rồi kỳ vọng query engine hiểu cấu trúc.
- Trong Cassandra, collection không thay thế thiết kế partition key; nếu truy vấn cần lấy tất cả sự kiện theo thời gian, tạo bảng phục vụ truy vấn đó.
- Với Neo4j, dùng index/constraint cho node xuất phát và kiểm soát độ sâu/fanout của quan hệ; danh sách property không tự tạo mô hình graph.

**Không có quy tắc “càng lồng sâu càng tốt” hoặc “mọi tập hợp phải được chuẩn hóa”.** Quyết định phải dựa vào kiểu đọc, cập nhật, kích thước, ranh giới nguyên tử và yêu cầu truy vấn.

## 12. Quy trình thiết kế dữ liệu có thể áp dụng

~~~mermaid
flowchart TD
    A["Xác định thao tác đọc/ghi và giới hạn dữ liệu"] --> B{"Có cần thứ tự hay quan hệ giữa phần tử?"}
    B -- "Danh sách theo vị trí" --> C["List / array với quy tắc thứ tự"]
    B -- "Tập không trùng" --> D["Set hoặc ràng buộc unique"]
    B -- "Quan hệ cần duyệt" --> E["Node + relationship"]
    C --> F{"Dữ liệu con có cùng vòng đời và kích thước hữu hạn?"}
    D --> F
    E --> H["Thiết kế truy vấn graph + index"]
    F -- "Có" --> G["Nhúng/giữ cùng aggregate khi phù hợp"]
    F -- "Không" --> I["Tách bản ghi và dùng khóa tham chiếu"]
    G --> J{"Có payload nhị phân lớn?"}
    I --> J
    J -- "Có" --> K["Object storage / GridFS + metadata"]
    J -- "Không" --> L["Lưu bytes nhỏ theo kiểu hỗ trợ"]
    H --> M["Kiểm tra nhất quán, query plan, giới hạn"]
    K --> M
    L --> M
~~~

Sau khi chọn biểu diễn sơ bộ:

1. **Định nghĩa bất biến:** thứ tự, duy nhất, giới hạn size, null/missing, loại/phiên bản payload.
2. **Chọn nguồn chịu trách nhiệm:** nơi nào có quyền ghi giá trị; bản sao cache/read model phục vụ truy vấn nào.
3. **Thiết kế truy vấn:** khóa, index, partition, traversal và pagination.
4. **Quy định cập nhật:** nguyên tử trong phạm vi nào, điều kiện version, retry/idempotency ra sao.
5. **Thiết kế vòng đời:** tạo mới, bổ sung phần tử, thay đổi schema, hết hạn, xóa và phục hồi.
6. **Đo:** kích thước bản ghi, độ trễ p95/p99, số byte truyền, chi phí memory/index và thông lượng đọc/ghi.

Không cần dùng tất cả MongoDB, Redis, Cassandra và Neo4j trong cùng hệ thống. Số lượng kho tăng sẽ kéo theo chi phí đồng bộ, xử lý lỗi, bảo mật và vận hành.

## 13. Ví dụ thiết kế xuyên hệ: đơn hàng và tệp đính kèm

Giả sử use case `GetOrderDetail(orderId)` cần trả dòng hàng, địa chỉ giao hàng và metadata hóa đơn; người dùng chỉ tải PDF khi bấm “Tải hóa đơn”.

| Thành phần | Biểu diễn gợi ý | Đường truy cập |
|---|---|---|
| Order và address snapshot | MongoDB document chứa address lồng nhau và array items hữu hạn | Đọc theo `_id`, có projection nếu API không cần mọi trường |
| Tóm tắt đơn thường xem | Redis cache theo `orderId` với TTL | Đọc cache; miss quay về nguồn có thẩm quyền |
| Lịch sử sự kiện của đơn | Các hàng được phân vùng/sắp xếp phù hợp Cassandra nếu tải và access pattern đòi hỏi | Truy vấn theo ID + khoảng thời gian, giới hạn trang |
| Quan hệ sản phẩm / người mua | Node và relationship trong Neo4j nếu cần câu hỏi graph | Duyệt quan hệ từ node đã được index |
| PDF hóa đơn | Object storage hoặc GridFS; MongoDB giữ metadata/key/checksum | Tải riêng qua đường được phân quyền và giới hạn kích thước |

**Luồng tải file** có thể là:

~~~mermaid
sequenceDiagram
    participant U as Client
    participant A as Java Application
    participant D as Metadata Database
    participant S as File Storage
    U->>A: GET /orders/O-1024/invoice
    A->>D: Đọc đơn và metadata hóa đơn
    D-->>A: Owner, storageKey, size, checksum
    Note over A: Kiểm tra quyền truy cập theo đơn
    A->>S: Đọc object theo storageKey
    S-->>A: Stream byte của PDF
    A-->>U: Stream response với loại MIME phù hợp
~~~

Khi upload file, không dùng loại MIME và kích thước do client tự khai báo làm bằng chứng duy nhất; nên kiểm tra server-side theo chính sách và giới hạn tài nguyên. Khi tải, các response header (đặc biệt `Content-Type` và `Content-Disposition`) phải được đặt an toàn để giảm rủi ro trình duyệt diễn giải nội dung không mong muốn.

**Xử lý lỗi cần phân biệt:** đơn không tồn tại, người dùng không có quyền, metadata trỏ tới object đã mất, object storage timeout, checksum sai và byte tải bị cắt giữa chừng. Đưa mọi trường hợp về 404 hoặc trả mảng byte rỗng sẽ che giấu vấn đề cần khắc phục.

## 14. Những lỗi thường gặp khi triển khai

| Lỗi | Hậu quả | Hướng xử lý |
|---|---|---|
| Dùng Set cho danh sách cần thứ tự/trùng | Mất vị trí hoặc phần tử hợp lệ | Chọn List có `lineId` và trường thứ tự rõ |
| Coi `null`, thiếu trường, `[]` như nhau | Thay đổi ý nghĩa dữ liệu hoặc mất thông tin | Quy định hợp đồng schema và migration |
| Nhúng danh sách tăng mãi vào một document/row | Kích thước quá lớn, cập nhật chậm, hotspot | Giới hạn kích thước; tách bảng/collection với partition phù hợp |
| Lưu binary bằng String không quy định encoding | Hỏng byte khi chuyển mã | Dùng BSON Binary, Redis byte codec, CQL blob hoặc storage riêng |
| Dùng Base64 rồi coi là bảo mật | Byte vẫn có thể giải mã; tăng kích thước | TLS, phân quyền, mã hóa theo yêu cầu thực |
| Trả trực tiếp `byte[]` mutable trong domain | Caller thay đổi dữ liệu ngoài ý muốn | Defensive copy ở constructor và accessor |
| Xây file path từ tên file client | Rủi ro truy cập sai đối tượng hoặc path traversal | Sinh storage key an toàn, kiểm tra quyền, không tin tên file |
| Chuyển `ByteBuffer.array()` trực tiếp thành file | Thiếu/đệm byte sai, buffer không có array | Copy đúng `remaining()` và quản lý position/limit |
| Coi list map tham số Cypher là property graph | Lỗi kiểu dữ liệu khi lưu | Tách thành node/cạnh hoặc serialize có chủ đích |
| Bỏ qua tài liệu/tệp mồ côi khi lỗi upload | Rò rỉ dung lượng hoặc metadata không hợp lệ | Quy trình trạng thái upload, cleanup và reconciliation |

## 15. Bài tập thực hành

**Bối cảnh:** Ứng dụng Java quản lý sản phẩm và đơn hàng. Mỗi sản phẩm có nhãn phân loại, thông số kỹ thuật động, tối đa 8 hình ảnh; mỗi đơn có tối đa 100 dòng hàng và một địa chỉ giao hàng tại thời điểm đặt. Lịch sử hoạt động của khách tăng liên tục, và hệ thống có yêu cầu gợi ý dựa trên mạng quan hệ khách hàng–sản phẩm.

Hãy làm:

1. Chọn `List`, `Set` hay `Map` cho các nhãn, hình ảnh, dòng hàng và thông số kỹ thuật. Nêu rõ thứ tự/duy nhất.
2. Quyết định trường nào nên **nhúng**, trường nào nên **tham chiếu**; nêu ranh giới kích thước.
3. Đề xuất cách lưu hình ảnh: binary trong document, GridFS hay object storage. Giải thích khi nào từng lựa chọn hợp lý.
4. Phác thảo một MongoDB document chứa nested address và order items; chỉ ra ít nhất một index cho truy vấn nghiệp vụ.
5. Thiết kế Redis cache cho tóm tắt sản phẩm với TTL và cách xử lý cache miss.
6. Đề xuất Cassandra partition key/clustering key phục vụ lịch sử theo khách và thời gian; giải thích vì sao không lưu toàn bộ sự kiện trong một list.
7. Nêu cách biểu diễn quan hệ khách hàng–sản phẩm trong Neo4j và lý do dùng node/relationship thay cho một JSON object sâu.
8. Viết phương án đảm bảo sau khi metadata tệp đã lưu nhưng object storage thất bại, hệ thống có thể khôi phục hoặc dọn sạch.

**Gợi ý đáp án có điều kiện:**

- Nhãn thường là **Set**; hình ảnh thường là **List** nếu cần thứ tự hiển thị; thông số theo tên thuộc tính là **Map** có whitelist/schema; dòng hàng là **List** với `lineId`, `quantity` và thứ tự nếu cần.
- Địa chỉ giao hàng nên là snapshot nhúng trong đơn; dữ liệu khách hàng có thể được tham chiếu theo ID. Dòng đơn có thể nhúng vì đã giới hạn tối đa 100, nhưng vẫn phải kiểm tra kích thước document và mẫu cập nhật.
- Hình ảnh lớn hoặc tải độc lập thường đưa vào object storage/GridFS và lưu metadata; ảnh thumbnail nhỏ có thể cache bytes ở Redis khi chi phí RAM chấp nhận được.
- Lịch sử hoạt động tăng liên tục nên dùng hàng riêng theo `customerId` và time bucket, clustering theo thời gian/ID với Cassandra khi phù hợp; không dùng list không giới hạn.
- Quan hệ như `(:Customer)-[:VIEWED]->(:Product)` hoặc `[:BOUGHT]` có thể dùng cho truy vấn graph. Chủ nghiệp vụ và pipeline cập nhật quan hệ phải được xác định.
- Khi có nhiều kho, chỉ định **nguồn có thẩm quyền**, chính sách đồng bộ, idempotency và cách sửa lệch; không giả định hai lệnh ghi tới hai database tự nguyên tử.

## 16. Ghi nhớ

**Tập hợp** biểu diễn thứ tự, tính duy nhất và cách tra cứu; **đối tượng lồng nhau** thể hiện ranh giới vòng đời và quyết định nhúng/tham chiếu; **dữ liệu nhị phân** yêu cầu quan tâm tới byte thực, kích thước, kiểu mã hóa và vòng đời lưu trữ. Chọn sai biểu diễn có thể gây mất ngữ nghĩa, truy vấn đắt, dữ liệu không nhất quán hoặc lỗi khó phục hồi.

Khi viết ứng dụng Java truy cập MongoDB, Redis, Cassandra và Neo4j, hãy thiết kế từ **access pattern, bất biến và nguồn có thẩm quyền**. Chọn cấu trúc lưu trữ phù hợp, giới hạn kích thước, ánh xạ kiểu trong adapter, kiểm tra ranh giới nguyên tử và chuẩn bị xử lý lỗi. Cách đó giúp mô hình dữ liệu bền vững ngay cả khi tải, schema và nhu cầu truy vấn thay đổi.
