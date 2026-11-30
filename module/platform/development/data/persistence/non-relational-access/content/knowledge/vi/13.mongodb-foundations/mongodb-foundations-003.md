# Sử dụng Document hoặc codec ánh xạ đối tượng Java

## 1. Hai cách đưa BSON vào ứng dụng Java

MongoDB lưu dữ liệu dưới dạng **BSON document**: một tập trường có tên và giá trị, trong đó giá trị có thể là chuỗi, số, thời gian, mảng, đối tượng lồng nhau hoặc kiểu nhị phân. Khi ứng dụng Java đọc/ghi MongoDB, thường có hai cách phổ biến:

1. Dùng **`org.bson.Document`**: một đối tượng dạng map cho phép thao tác trường theo tên và tạo cấu trúc linh hoạt.
2. Dùng **POJO cùng `CodecRegistry`**: driver tự mã hóa đối tượng Java thành BSON và giải mã BSON thành đối tượng Java theo quy tắc ánh xạ đã cấu hình.

Hai cách không đối lập tuyệt đối. Một ứng dụng có thể dùng POJO cho cấu trúc dữ liệu ổn định, `Document` cho một tập thuộc tính động, và **DTO/domain model riêng** để không ràng buộc nghiệp vụ vào schema lưu trữ. Cả hai cách vẫn phải xử lý đúng **tên trường, kiểu BSON, trường thiếu hoặc null, các mảng, version dữ liệu và lỗi codec**.

Bài thuộc chương **MongoDB căn bản** của module **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS**. Trong tổng thể module, Java còn truy cập **Redis (key–value), Cassandra (wide-column) và Neo4j (graph)**; riêng bài này tập trung vào **MongoDB document access** để xây một adapter đúng nghĩa, trước khi đánh giá query/index, transaction, nhất quán và xử lý lỗi ở các chủ đề tiếp theo.

**Kết quả học tập**: sau bài này, bạn có thể tạo và truy vấn `MongoCollection<Document>`, cấu hình `PojoCodecProvider` để dùng `MongoCollection<OrderDoc>`, ánh xạ cấu trúc lồng nhau, kiểm tra kiểu dữ liệu, xử lý schema evolution, và lựa chọn giữa linh hoạt của `Document` với tính tường minh của POJO hoặc mapper thủ công.

## 2. Hiểu đúng mối quan hệ BSON – Document – POJO – Codec

~~~mermaid
flowchart LR
    D["Domain / application model"] --> M["MongoDB adapter / mapping"]
    M --> A["Document hoặc POJO"]
    A --> C["CodecRegistry / Codec"]
    C --> B["BSON bytes qua MongoDB Java Driver"]
    B --> S[("MongoDB collection")]
    S --> B
    B --> C
    C --> A
    A --> M
    M --> D
~~~

| Khái niệm | Nhiệm vụ | Điều cần tránh nhầm |
|---|---|---|
| **BSON** | Định dạng nhị phân có hệ kiểu dữ liệu riêng | BSON không phải JSON thuần hoặc một Java Map |
| **`org.bson.Document`** | Biểu diễn document động bằng các cặp key/value Java | Không có schema validation tự động chỉ vì tên là Document |
| **POJO** | Lớp Java mô tả trường và đối tượng con | Có lớp Java không có nghĩa driver tự biết cách giải mã |
| **`Codec<T>`** | Quy tắc encode/decode giá trị kiểu `T` từ/đến BSON | Không phải validation toàn bộ luật nghiệp vụ |
| **`CodecRegistry`** | Định vị codec cho kiểu Java cần dùng | Codec bị thiếu/sai registry có thể gây lỗi ở runtime |
| **`PojoCodecProvider`** | Tạo POJO codec từ mô hình lớp/conventions/annotations | Không phải bộ ORM tự xử lý mọi kiểu immutable hay quan hệ |
| **MongoDB adapter** | Chọn query, chuyển đổi model, xử lý lỗi và giới hạn dữ liệu | Không nên để controller phụ thuộc trực tiếp vào `Document` |

**Một điểm rất quan trọng:** `Document` và POJO là hai hình thức **đại diện trong bộ nhớ Java**. Cả hai đều đi qua codec khi gửi BSON sang server. Phân biệt chính là **ai chịu trách nhiệm đặt tên/kiểm tra/truy xuất trường**: code thủ công qua `Document` hay lớp Java và bộ codec ánh xạ.

## 3. Một document đơn hàng làm ví dụ xuyên suốt

Giả sử dữ liệu muốn lưu:

~~~javascript
{
  _id: "O-1024",
  customerId: "C-71",
  status: "PENDING",
  version: NumberLong(1),
  shippingAddress: {
    recipient: "Lan",
    city: "Đà Nẵng",
    postalCode: "550000"
  },
  items: [
    { lineId: "L-1", sku: "BOOK-01", quantity: 2 },
    { lineId: "L-2", sku: "PEN-07", quantity: 1 }
  ],
  tags: ["gift", "priority"],
  createdAt: ISODate("2026-11-29T09:00:00Z"),
  schemaVersion: 1
}
~~~

Đây là cú pháp minh họa theo **MongoDB shell**, không phải JSON nghiêm ngặt vì có `NumberLong`, `ISODate`. Nếu dùng `Document.parse` hoặc ứng dụng Java khác, phải theo cú pháp JSON/Extended JSON mà API hỗ trợ, không chép nguyên ký hiệu shell như một JSON chuẩn.

Các bất biến nên định nghĩa trước khi chọn hình thức ánh xạ:

| Trường | Ngữ nghĩa | Quy tắc cần xét |
|---|---|---|
| `_id` | Danh tính đơn hàng trong collection | Duy nhất; chọn `String` hoặc `ObjectId` có chủ đích |
| `customerId` | Khóa tham chiếu khách hàng | Không nhúng bí mật/tài khoản đầy đủ chỉ để tiện truy vấn |
| `status` | Trạng thái nghiệp vụ | Giá trị hợp lệ và transition phải được kiểm tra |
| `version` | Số phiên bản cho optimistic concurrency | Giữ nhất quán kiểu int64 và tăng theo quy tắc |
| `shippingAddress` | Snapshot địa chỉ tại thời điểm đặt | Document lồng nhau, trường con có thể thiếu ở dữ liệu cũ |
| `items` | Danh sách dòng hàng có thứ tự | Có thể trùng SKU; `lineId` mới là danh tính dòng |
| `tags` | Nhãn đơn hàng | Nếu cần không trùng phải dùng quy tắc ghi phù hợp |
| `createdAt` | Thời điểm tạo | Dùng kiểu date/BSON và chuẩn hóa UTC |
| `schemaVersion` | Phiên bản schema lưu trữ | Giúp đọc dữ liệu cũ khi cấu trúc thay đổi |

Một document MongoDB có **giới hạn BSON khoảng 16 MiB**. Không đưa danh sách vô hạn, file PDF lớn hoặc toàn bộ lịch sử sự kiện vào một document chỉ vì MongoDB cho phép mảng lồng nhau.

## 4. Cách 1: thao tác trực tiếp bằng `Document`

`Document` nằm trong package `org.bson` và hoạt động gần với một `Map<String,Object>`. Cấu trúc linh hoạt, dễ kiểm tra khi thử driver hoặc viết adapter cho dữ liệu chưa ổn định. Đổi lại, lỗi tên trường hoặc ép kiểu thường chỉ xuất hiện lúc chạy.

### 4.1. Tạo document với các đối tượng con

~~~java
import java.util.Date;
import java.util.List;
import org.bson.Document;

Document address = new Document("recipient", "Lan")
    .append("city", "Đà Nẵng")
    .append("postalCode", "550000");

List<Document> lines = List.of(
    new Document("lineId", "L-1")
        .append("sku", "BOOK-01")
        .append("quantity", 2),
    new Document("lineId", "L-2")
        .append("sku", "PEN-07")
        .append("quantity", 1)
);

Document order = new Document("_id", "O-1024")
    .append("customerId", "C-71")
    .append("status", "PENDING")
    .append("version", 1L)
    .append("shippingAddress", address)
    .append("items", lines)
    .append("tags", List.of("gift", "priority"))
    .append("createdAt", new Date())
    .append("schemaVersion", 1);
~~~

Đoạn mã tạo **một object tree trong JVM**, chưa ghi xuống MongoDB. Chọn `1L` nhằm tạo số Java `Long` cho trường version; dùng `1` thường là `Integer`. Trong code thật, `createdAt` nên lấy từ một `Clock` có thể kiểm thử và quy định độ chính xác.

### 4.2. Ghi, đọc và giới hạn kết quả

~~~java
import com.mongodb.client.MongoCollection;
import org.bson.Document;

import static com.mongodb.client.model.Filters.eq;

MongoCollection<Document> orders =
    database.getCollection("orders");

orders.insertOne(order);

Document saved = orders.find(eq("_id", "O-1024")).first();
if (saved == null) {
    // Kết quả đọc hợp lệ nhưng không tìm thấy trên read path đã chọn.
    throw new IllegalStateException("Order not found");
}
~~~

Ở đây `database` là `MongoDatabase` do infrastructure cung cấp, đã cấu hình host, TLS, authentication, timeout và connection pool. Dùng **một `MongoClient` quản lý theo vòng đời ứng dụng**, không mở client mới cho từng HTTP request. Lệnh `insertOne` có thể ném lỗi trùng `_id`, lỗi dữ liệu hoặc kết nối; không biến các lỗi đó thành `saved == null`.

Nếu chỉ cần liệt kê dữ liệu, phải đặt bộ lọc, projection, sort và limit rõ ràng. `find()` không giới hạn không phù hợp với collection lớn.

### 4.3. Đọc kiểu dữ liệu: đừng ép kiểu mù quáng

~~~java
import java.util.List;
import org.bson.Document;

String id = saved.getString("_id");
String status = saved.getString("status");
Object rawVersion = saved.get("version");
if (!(rawVersion instanceof Number versionNumber)) {
    throw new IllegalStateException("version is not numeric");
}
long version = versionNumber.longValue();

Object rawAddress = saved.get("shippingAddress");
if (!(rawAddress instanceof Document addressDoc)) {
    throw new IllegalStateException("shippingAddress missing/invalid");
}
String city = addressDoc.getString("city");

List<Document> items = saved.getList("items", Document.class);
if (items == null) {
    throw new IllegalStateException("items missing");
}
~~~

Mẫu dùng `instanceof` pattern matching của Java hiện đại. Nó chỉ kiểm tra `version` thuộc nhóm `Number`; ứng dụng có quy tắc tiền tệ/kiểu số chặt chẽ cần validate thêm việc **giá trị nguyên, phạm vi, BSON type và không tràn**. Không ép `BigDecimal` hoặc `Decimal128` tùy tiện qua `double`.

`getList("items", Document.class)` giả định tất cả phần tử là `Document`. Dữ liệu hỏng hoặc schema cũ có thể khiến kiểu trả về không như mong đợi; adapter phải có cách báo **INVALID_STORED_DATA**, thay vì âm thầm tạo list rỗng.

### 4.4. Phân biệt trường vắng mặt, null và rỗng

~~~java
Document missing = new Document("_id", "A");
Document explicitNull = new Document("_id", "B")
    .append("promotion", null);
Document emptyObject = new Document("_id", "C")
    .append("promotion", new Document());

boolean missingHasField = missing.containsKey("promotion");  // false
boolean nullHasField = explicitNull.containsKey("promotion"); // true
boolean emptyHasField = emptyObject.containsKey("promotion"); // true
~~~

Nếu gọi `get("promotion")`, cả **missing** lẫn **explicit null** đều có thể trả `null`. Khi domain cần phân biệt, phải dùng `containsKey` và kiểm tra kiểu. Truy vấn MongoDB `{promotion:null}` còn có thể chọn cả document không có trường; nếu chỉ muốn explicit BSON null, sử dụng điều kiện kiểu/hiện diện phù hợp.

**Không tự chuẩn hóa** missing, null, `{}`, `[]` và `""` thành một giá trị khi chưa biết ý nghĩa nghiệp vụ.

### 4.5. Điểm mạnh và yếu của `Document`

**Ưu điểm:** thay đổi cấu trúc nhanh, tiện kiểm tra dữ liệu BSON động, dễ xử lý bản ghi có bộ thuộc tính chưa xác định trước hoặc cần migration từng phần.

**Nhược điểm:** tên trường là chuỗi rải rác; dễ typo; kiểm tra kiểu chủ yếu ở runtime; khó mô tả bất biến trên compile-time; logic đọc dễ tràn vào controller; thay schema có thể làm nhiều phép `getString/getLong` bị lỗi không được dự kiến.

Một cách giảm rủi ro là gom mapping trong **một adapter**, dùng hằng tên trường có mục đích rõ, và dùng DTO/domain được validate khi đi qua ranh giới nghiệp vụ.

## 5. `BsonDocument`, `Document` và JSON khác nhau thế nào?

MongoDB Java Driver còn có `org.bson.BsonDocument`, lưu giá trị bằng các lớp BSON có kiểu cụ thể như `BsonString`, `BsonInt32`, `BsonInt64`, `BsonArray` hoặc `BsonDateTime`.

~~~java
import org.bson.BsonDocument;
import org.bson.BsonInt64;
import org.bson.BsonString;

BsonDocument typed = new BsonDocument()
    .append("_id", new BsonString("O-1024"))
    .append("version", new BsonInt64(1L));

String id = typed.getString("_id").getValue();
long version = typed.getInt64("version").getValue();
~~~

| Biểu diễn | Cách truy xuất | Hợp với trường hợp |
|---|---|---|
| `Document` | Giá trị Java phổ thông, `Map`-like | CRUD thông thường, mapping động |
| `BsonDocument` | Đối tượng `BsonValue` mang kiểu BSON cụ thể | Cần kiểm soát kiểu BSON và thao tác ở tầng protocol |
| `RawBsonDocument` | Biểu diễn BSON thô/lazy theo API driver | Tối ưu hoặc công cụ chuyên biệt, cần hiểu ownership và decoding |
| POJO + codec | Thuộc tính Java đã định nghĩa | Schema tương đối ổn định, muốn type-safety tại ranh giới Java |

`Document.toJson()` có thể tạo **MongoDB Extended JSON** để biểu diễn kiểu như `ObjectId`, date hay binary. Nó **không phải** serializer JSON API mặc định cho client web, cũng không phải cơ chế che giấu PII. Không log `Document.toJson()` cho đơn hàng chứa địa chỉ, token hay tài khoản.

`Document.parse(...)` nhận dữ liệu theo quy tắc của driver/Extended JSON, không tự kiểm chứng luật business và không mặc định nhận mọi cú pháp shell. Nếu nhận JSON từ client HTTP, nên validate schema và quyền trước khi lưu; không cho caller tự quyết định các trường như `status`, `tenantId`, `version` hoặc quyền admin.

## 6. Cách 2: POJO codec – đưa schema thành lớp Java

Khi document có cấu trúc tương đối ổn định, POJO giúp truy cập trường qua getter/setter có kiểu. Driver dùng một `Codec<T>` để chuyển `OrderDoc` sang BSON và ngược lại.

### 6.1. Viết POJO có cấu trúc dễ giải mã

Ví dụ một lớp storage model có **public no-argument constructor** và **public getter/setter** để phù hợp với cấu hình POJO codec thông dụng. Lớp sau là **model lưu trữ**, không nhất thiết là entity/domain model:

~~~java
import java.util.Date;
import java.util.List;
import org.bson.codecs.pojo.annotations.BsonId;
import org.bson.codecs.pojo.annotations.BsonIgnore;

public class OrderDoc {
    @BsonId
    private String id;
    private String customerId;
    private String status;
    private Long version;
    private ShippingAddress shippingAddress;
    private List<OrderLine> items;
    private Date createdAt;
    private Integer schemaVersion;

    public OrderDoc() {}

    public String getId() { return id; }
    public void setId(String id) { this.id = id; }

    public String getCustomerId() { return customerId; }
    public void setCustomerId(String value) { customerId = value; }

    public String getStatus() { return status; }
    public void setStatus(String value) { status = value; }

    public Long getVersion() { return version; }
    public void setVersion(Long value) { version = value; }

    public ShippingAddress getShippingAddress() {
        return shippingAddress;
    }
    public void setShippingAddress(ShippingAddress value) {
        shippingAddress = value;
    }

    public List<OrderLine> getItems() { return items; }
    public void setItems(List<OrderLine> value) { items = value; }

    public Date getCreatedAt() { return createdAt; }
    public void setCreatedAt(Date value) { createdAt = value; }

    public Integer getSchemaVersion() { return schemaVersion; }
    public void setSchemaVersion(Integer value) {
        schemaVersion = value;
    }

    @BsonIgnore
    public String getDisplayLabel() {
        return id + " (" + status + ")";
    }

    public static class ShippingAddress {
        private String recipient;
        private String city;

        public ShippingAddress() {}
        public String getRecipient() { return recipient; }
        public void setRecipient(String value) { recipient = value; }
        public String getCity() { return city; }
        public void setCity(String value) { city = value; }
    }

    public static class OrderLine {
        private String lineId;
        private String sku;
        private Integer quantity;

        public OrderLine() {}
        public String getLineId() { return lineId; }
        public void setLineId(String value) { lineId = value; }
        public String getSku() { return sku; }
        public void setSku(String value) { sku = value; }
        public Integer getQuantity() { return quantity; }
        public void setQuantity(Integer value) { quantity = value; }
    }
}
~~~

Ví dụ cố ý dùng kiểu wrapper `Long`, `Integer` để phân biệt trường thiếu/null với số `0`; phần mapping vào domain sẽ kiểm tra null và giá trị hợp lệ. Trường `version` không tự tăng vì được khai báo là `Long`.

**Lưu ý annotations:** `@BsonId` chỉ định trường ánh xạ thành `_id`; `@BsonIgnore` loại getter tính toán khỏi dữ liệu lưu khi cơ chế annotation của POJO codec được bật phù hợp. `@BsonProperty("stored_name")` có thể đổi tên trường nếu muốn, nhưng ví dụ dùng tên mặc định cho `customerId` và các thuộc tính khác để tránh nhầm giữa property Java với field BSON.

### 6.2. Tạo CodecRegistry và MongoClient

Một đoạn cấu hình điển hình của **MongoDB Java Sync Driver**:

~~~java
import com.mongodb.ConnectionString;
import com.mongodb.MongoClientSettings;
import com.mongodb.client.MongoClient;
import com.mongodb.client.MongoClients;
import com.mongodb.client.MongoCollection;
import com.mongodb.client.MongoDatabase;
import org.bson.codecs.configuration.CodecRegistry;
import org.bson.codecs.pojo.PojoCodecProvider;

import static org.bson.codecs.configuration.CodecRegistries.fromProviders;
import static org.bson.codecs.configuration.CodecRegistries.fromRegistries;

String uri = "mongodb://mongo.db.example.internal:27017/?tls=true";

PojoCodecProvider pojoProvider = PojoCodecProvider.builder()
    .automatic(true)
    .build();

CodecRegistry registry = fromRegistries(
    MongoClientSettings.getDefaultCodecRegistry(),
    fromProviders(pojoProvider)
);

MongoClientSettings settings = MongoClientSettings.builder()
    .applyConnectionString(new ConnectionString(uri))
    .codecRegistry(registry)
    .build();

try (MongoClient client = MongoClients.create(settings)) {
    MongoDatabase database = client.getDatabase("app");
    MongoCollection<OrderDoc> orders =
        database.getCollection("orders", OrderDoc.class);

    OrderDoc existing = orders.find().first();
    // Sử dụng existing trong adapter, kiểm tra null trước khi truy cập.
}
~~~

**Giải thích từng bước:**

1. `PojoCodecProvider.builder().automatic(true)` cho phép tạo codec tự động cho các lớp POJO tương thích với conventions/annotations mà provider sử dụng.
2. `MongoClientSettings.getDefaultCodecRegistry()` giữ codec đã có cho các kiểu BSON thông dụng (`Document`, `String`, `Date`, `ObjectId`...) trước khi bổ sung provider POJO.
3. `fromRegistries` ghép registry theo thứ tự. Thứ tự quan trọng khi nhiều codec cùng có khả năng xử lý một kiểu; tránh ghi đè codec chuẩn ngoài ý muốn.
4. `getCollection("orders", OrderDoc.class)` chọn kiểu Java cho **giải mã document khi đọc** và mã hóa POJO khi ghi.
5. `MongoClient` nên được tạo một lần ở infrastructure rồi tái sử dụng; khối `try` này chỉ minh họa vòng đời một chương trình nhỏ.

Các địa chỉ trong ví dụ là **giả định**, không phải endpoint thật. Không đặt username/password cố định trong mã nguồn; kết nối production cần truststore/TLS, credential, timeout, pool và read/write concern theo chính sách.

### 6.3. Vì sao `automatic(true)` không phải phép màu?

- Lớp không có constructor/khả năng khởi tạo được provider hỗ trợ có thể **không giải mã được**.
- Getter/setter, naming conventions, kiểu generic, field private/final, annotation và cấu trúc kế thừa ảnh hưởng kết quả.
- Một số kiểu Java/custom value object cần **codec riêng** hoặc mapper trung gian.
- Schema BSON cũ có thể thiếu trường mà Java đang giả định bắt buộc.
- Tự động ánh xạ dữ liệu không tự tạo unique index, kiểm tra `status`, CAS hoặc bảo vệ phân quyền.
- Khi dùng POJO codec, query filter/update viết bằng chuỗi như `"shippingAddress.city"` vẫn phải khớp **tên trường BSON thực**, không nhất thiết tên property Java nếu có annotation đổi tên.

Đối với storage model quan trọng, nên **đăng ký lớp tường minh** hoặc xây test cho tất cả POJO dự kiến. Việc dùng `automatic(true)` giúp demo nhanh nhưng có thể làm phạm vi tự suy codec rộng hơn mong muốn; cần kiểm soát trong hệ thống phức tạp.

## 7. CRUD với `MongoCollection<OrderDoc>`

### 7.1. Insert và đọc theo ID

~~~java
import static com.mongodb.client.model.Filters.eq;

// collection được khởi tạo với codec cho OrderDoc.
OrderDoc order = new OrderDoc();
order.setId("O-2048");
order.setCustomerId("C-81");
order.setStatus("PENDING");
order.setVersion(1L);
order.setSchemaVersion(1);

OrderDoc.ShippingAddress address =
    new OrderDoc.ShippingAddress();
address.setRecipient("Hà");
address.setCity("Huế");
order.setShippingAddress(address);
order.setItems(java.util.List.of());
order.setCreatedAt(new java.util.Date());

orders.insertOne(order);

OrderDoc found = orders.find(eq("_id", "O-2048")).first();
if (found == null) {
    throw new IllegalStateException("Order unexpectedly missing");
}
~~~

Một collection typed được khai báo `MongoCollection<OrderDoc>` không thay đổi kiểu dữ liệu trên server. MongoDB vẫn lưu BSON như trước; chỉ **driver Java** biết cách chuyển thành POJO khi đọc. Hai client có thể đọc cùng collection bằng `Document` hoặc `OrderDoc` nếu codec và schema tương thích.

### 7.2. Update cục bộ thay vì ghi đè cả POJO

Một sai lầm thường gặp:

~~~java
OrderDoc current = orders.find(eq("_id", orderId)).first();
if (current != null) {
    current.setStatus("PAID");
    orders.replaceOne(eq("_id", orderId), current);
}
~~~

Nếu hai writer cùng đọc một version rồi thay các trường khác nhau, **replace toàn document** có thể ghi đè thay đổi của người khác. Đối với cập nhật một thuộc tính có tranh chấp, dùng **update operator** và điều kiện phiên bản:

~~~java
import com.mongodb.client.MongoCollection;
import com.mongodb.client.result.UpdateResult;
import org.bson.conversions.Bson;

import static com.mongodb.client.model.Filters.and;
import static com.mongodb.client.model.Filters.eq;
import static com.mongodb.client.model.Updates.combine;
import static com.mongodb.client.model.Updates.inc;
import static com.mongodb.client.model.Updates.set;

static boolean markPaid(
    MongoCollection<OrderDoc> orders,
    String orderId,
    long expectedVersion
) {
    Bson filter = and(
        eq("_id", orderId),
        eq("status", "PENDING"),
        eq("version", expectedVersion)
    );
    Bson change = combine(
        set("status", "PAID"),
        inc("version", 1L)
    );
    UpdateResult result = orders.updateOne(filter, change);
    return result.getMatchedCount() == 1L;
}
~~~

Đây là một **phương thức** để đặt trong adapter/lớp. MongoDB bảo đảm update của **một document** là atomic trong phạm vi document đó. `false` có thể do không tồn tại, version thay đổi hoặc trạng thái đã khác; không tự kết luận đó là 404 hay 409 nếu chưa có thông tin đủ rõ.

**POJO codec không làm tăng phạm vi transaction**. Nếu phải commit đồng thời `orders` và `outbox`, cần transaction MongoDB được cấu hình đúng; không tự suy nó được tạo từ một method Java chứa hai `insert/update`.

### 7.3. Query vẫn dùng tên field BSON và toán tử MongoDB

~~~java
import com.mongodb.client.MongoCollection;
import java.util.ArrayList;
import java.util.List;

import static com.mongodb.client.model.Filters.and;
import static com.mongodb.client.model.Filters.elemMatch;
import static com.mongodb.client.model.Filters.eq;
import static com.mongodb.client.model.Filters.gte;
import static com.mongodb.client.model.Sorts.descending;

List<OrderDoc> result = orders.find(and(
        eq("customerId", "C-71"),
        elemMatch("items", and(
            eq("sku", "BOOK-01"),
            gte("quantity", 2)
        ))
    ))
    .sort(descending("createdAt"))
    .limit(20)
    .into(new ArrayList<>());
~~~

`$elemMatch` bảo đảm hai điều kiện về SKU và quantity nằm trong **cùng phần tử của array items**. Nếu viết `"items.sku"="BOOK-01"` và `"items.quantity">=2` thành hai điều kiện độc lập, MongoDB có thể khớp ở **hai dòng khác nhau**. Typed collection giúp kiểu kết quả Java, không thay đổi logic bộ lọc.

Khi sort nhiều bản ghi có `createdAt` trùng nhau, thêm thứ tự phụ như `_id` nếu cần pagination ổn định; chọn index theo filter, sort và limit thực tế.

## 8. Đặt tên field: `_id`, `@BsonId` và `@BsonProperty`

### 8.1. `_id` là trường đặc biệt

MongoDB yêu cầu mỗi document trong collection có `_id` duy nhất. Trong Java:

- Với `Document`, bạn có thể đặt `new Document("_id", "O-1024")`.
- Với POJO, `@BsonId` đánh dấu property ánh xạ tới `_id`.
- Nếu không đặt `_id` khi insert, hành vi tạo ID phụ thuộc driver/codec/POJO id generator và cách insert; không dựa vào mặc định này khi nghiệp vụ cần khóa xác định.

**`String` ID không phải `ObjectId`.** Nếu collection cũ dùng `ObjectId`, filter `eq("_id", "507f...")` với `String` thường không khớp `ObjectId` chứa hex tương ứng. Cần thống nhất kiểu ID và conversion ngay từ API/adapter.

~~~java
import org.bson.types.ObjectId;

ObjectId id = new ObjectId("507f1f77bcf86cd799439011");
// Filter theo ObjectId nếu _id trong BSON thực sự thuộc kiểu ObjectId.
~~~

Một hex string dài 24 ký tự không tự động thành `ObjectId` nếu code lưu nó như String. Cũng không đưa trực tiếp ObjectId do client gửi vào query khi chưa validate định dạng, quyền sở hữu và tenant scope.

### 8.2. Đổi tên trường BSON có chủ đích

~~~java
import org.bson.codecs.pojo.annotations.BsonId;
import org.bson.codecs.pojo.annotations.BsonProperty;

public class CustomerDoc {
    @BsonId
    private String id;

    @BsonProperty("display_name")
    private String displayName;

    public CustomerDoc() {}
    public String getId() { return id; }
    public void setId(String id) { this.id = id; }
    public String getDisplayName() { return displayName; }
    public void setDisplayName(String value) { displayName = value; }
}
~~~

Khi schema lưu là `display_name`, filter phải dùng **tên BSON**:

~~~java
import static com.mongodb.client.model.Filters.eq;

// Đúng khi BSON đã lưu field "display_name".
var filter = eq("display_name", "Lan");
~~~

**Không xem `@BsonProperty` là hệ thống tự đổi tên field ở mọi builder query**. Những filter/update viết trực tiếp bằng chuỗi đường dẫn là cấu trúc BSON và phải khớp với schema lưu.

### 8.3. Chọn conventions/annotations ổn định

Các annotation của POJO codec như `@BsonId`, `@BsonProperty`, `@BsonIgnore`, `@BsonCreator` chỉ hoạt động khi codec/conventions liên quan hỗ trợ. Khi tùy biến `PojoCodecProvider`, **không bỏ qua annotation convention ngoài ý muốn**.

Đổi tên property Java không phải migration tự động cho toàn bộ dữ liệu. Nếu sửa `customerId` thành `buyerId` mà không giữ mapping/migration, document cũ có thể đọc ra `null` và query/index cũ trở nên sai. Cần kiểm tra cả **đường đọc**, **đường ghi**, **index** và các consumer khác.

## 9. Đối tượng lồng nhau, mảng và thuộc tính động

### 9.1. Nested POJO

Một `OrderDoc` có `ShippingAddress` và `List<OrderLine>`. Khi đọc BSON:

~~~javascript
{
  shippingAddress: { recipient: "Lan", city: "Đà Nẵng" },
  items: [
    { lineId: "L-1", sku: "BOOK-01", quantity: 2 }
  ]
}
~~~

PojoCodecProvider cần biết giải mã các lớp con, kiểu collection và trường con. Với POJO conventions thông dụng, **nested types tương thích** có thể được ánh xạ tự động; nếu lớp con là kiểu custom không hỗ trợ, có thể cần đăng ký codec hoặc viết mapper.

### 9.2. Null và missing trong POJO

`Document` cho phép kiểm tra `containsKey("promotion")`. Nhưng POJO với property `Promotion promotion` có thể nhận `null` trong cả hai trường hợp:

~~~javascript
{ _id: "A" }
{ _id: "B", promotion: null }
~~~

Nếu domain cần phân biệt **chưa từng có trường** với **đã có trường và explicit null**, POJO đơn giản không giữ đủ thông tin; cần:

- Thêm trạng thái trong schema (`promotionState`, `schemaVersion`) nếu là bất biến nghiệp vụ.
- Dùng `Document`/BSON-aware mapper cho trường cụ thể và giữ presence bit.
- Thiết kế DTO/adapter kết hợp thay vì dựa vào `Optional<T>` để suy ra đầy đủ BSON presence.

Khi ghi, driver/POJO conventions và lựa chọn codec có thể bỏ qua hoặc mã hóa null theo chính sách. **Kiểm thử round-trip** với missing/null/empty thay vì giả định chúng giống nhau.

### 9.3. Map cho thuộc tính động

Nếu đơn có `metadata` dạng tập cặp key/value có miền hạn chế, có thể dùng `Map<String,String>`:

~~~java
import java.util.Map;

Map<String, String> metadata = Map.of(
    "source", "mobile",
    "campaign", "autumn"
);
~~~

Nhưng đừng chấp nhận mọi key từ client rồi nhúng vào document: tên field đặc biệt, dấu chấm, ký hiệu `$`, key trùng, độ sâu và kích thước có thể gây vấn đề cho đường truy vấn, index và cập nhật. MongoDB có các khả năng/giới hạn với field names chứa các ký tự này theo phiên bản và công cụ; **quy ước key an toàn và validate** thường dễ vận hành hơn.

Tập thuộc tính động không nên trở thành nơi chứa secret, token hoặc các flag quyền mà client có thể tự sửa. Nếu truy vấn thường xuyên theo metadata, cân nhắc schema cho các trường được phép index; một map vô hạn tạo chi phí quản trị lớn.

### 9.4. Mảng vô hạn và kích thước

Với `List<OrderLine>`, POJO mapping giúp đọc cả list, nhưng không ngăn một document có 100.000 phần tử. Nếu phải phân trang dòng hàng hoặc ghi độc lập ở tốc độ cao, cân nhắc **collection riêng** thay vì nhúng toàn bộ. BSON 16 MiB là giới hạn kỹ thuật, không phải mục tiêu kích thước tối ưu.

## 10. Những kiểu BSON phải chủ động thống nhất

### 10.1. Ma trận kiểu quan trọng

| BSON / lưu trữ | Java thường gặp | Rủi ro |
|---|---|---|
| String | `String` | Giả định số/ngày là string làm query không nhất quán |
| Int32 / Int64 | `Integer` / `Long` | `getLong` không xử lý mọi dạng Number; schema trộn kiểu |
| Double | `Double` | Không thích hợp cho tiền khi cần thập phân chính xác |
| Decimal128 | `org.bson.types.Decimal128`, hoặc mapping decimal được cấu hình | Precision/range/scale của `BigDecimal` cần kiểm chứng |
| ObjectId | `org.bson.types.ObjectId` | String hex khác kiểu BSON ObjectId |
| DateTime | `java.util.Date`, hoặc Java Time codec/mapper thích hợp | Timezone hiển thị và độ chính xác mili giây |
| Binary | `org.bson.types.Binary`, `byte[]` qua codec | Subtype, kích thước payload, phòng vệ byte mutable |
| Array | `List<T>` hoặc BSON array | Thứ tự, null, schema phần tử và kích thước |
| Embedded document | POJO con, `Document` hoặc `BsonDocument` | Field thiếu, chuyển tên và vòng đời |
| BSON null / missing | `null` hoặc trạng thái có chủ đích | POJO đơn giản có thể mất phân biệt |

### 10.2. Số tiền: dùng decimal có chủ đích

~~~java
import java.math.BigDecimal;
import org.bson.Document;
import org.bson.types.Decimal128;

BigDecimal amount = new BigDecimal("123456.78");
Document payment = new Document("orderId", "O-1024")
    .append("amount", new Decimal128(amount))
    .append("currency", "VND");

Decimal128 stored = payment.get("amount", Decimal128.class);
BigDecimal decoded = stored.bigDecimalValue();
~~~

Đây là ví dụ kiểu dữ liệu, không phải thiết kế đầy đủ cho tiền VND. Domain cần quy định đơn vị tiền, scale/rounding, giá trị không âm và giới hạn. **Không chuyển qua `double`** nếu cần bảo toàn số thập phân chính xác.

### 10.3. Thời gian: BSON DateTime

~~~java
import java.time.Instant;
import java.util.Date;
import org.bson.Document;

Instant created = Instant.parse("2026-11-29T09:00:00Z");
Document data = new Document("createdAt", Date.from(created));

Date stored = data.getDate("createdAt");
Instant roundTripped = stored.toInstant();
~~~

BSON DateTime biểu diễn số mili giây từ epoch UTC. `Date`/ `Instant` không mang timezone địa phương; timezone thuộc quy tắc trình bày hoặc nghiệp vụ. Java `Instant` có độ chính xác cao hơn mili giây, nên việc chuyển sang BSON DateTime có thể **mất phần sub-millisecond**.

Nếu POJO dùng `Instant`, `LocalDate` hoặc `OffsetDateTime`, cần kiểm tra codec provider/driver version và quy tắc mapping thực tế. Không coi tất cả Java Time types luôn được hỗ trợ như nhau.

### 10.4. UUID và kiểu định danh

UUID có representation/binary subtype phụ thuộc cấu hình driver và dữ liệu lịch sử. Nếu sử dụng UUID, cần định nghĩa **UUID representation**, thường ưu tiên `STANDARD` cho dữ liệu mới khi phù hợp, và có kế hoạch xử lý dữ liệu từng được ghi bằng legacy representation.

~~~java
import com.mongodb.MongoClientSettings;
import org.bson.UuidRepresentation;

MongoClientSettings settings = MongoClientSettings.builder()
    .uuidRepresentation(UuidRepresentation.STANDARD)
    // ... codecRegistry, connection settings, TLS...
    .build();
~~~

Đây chỉ là cấu hình minh họa. Không thay UUID representation trên một hệ đang có dữ liệu legacy mà chưa kiểm thử các ID cũ; thay đổi có thể khiến truy vấn theo UUID không tìm được document dù bytes vẫn tồn tại.

### 10.5. Binary và file

~~~java
import org.bson.Document;
import org.bson.types.Binary;

byte[] smallSignature = new byte[] {0x01, 0x02, 0x03};
Document doc = new Document("signature", new Binary(smallSignature));
~~~

Với ảnh/PDF lớn, tránh nhúng vào document vì giới hạn kích thước và chi phí đọc. Có thể dùng **GridFS** hoặc object storage, còn MongoDB lưu metadata/chìa khóa tham chiếu và checksum. Không dùng Base64 như một hình thức mã hóa bảo mật; Base64 chỉ là encoding.

## 11. POJO immutable, Java record và custom codec

### 11.1. Một POJO có setter không đồng nghĩa với domain bất biến

Storage POJO có setter thuận tiện cho decoder, nhưng domain model có thể cần record, value object hoặc constructor bảo vệ bất biến. Hãy tách hai lớp:

~~~java
import java.util.List;
import java.util.Objects;

record OrderView(
    String id,
    String status,
    long version,
    List<String> skus
) {
    OrderView {
        Objects.requireNonNull(id);
        Objects.requireNonNull(status);
        skus = List.copyOf(skus);
        if (version < 1) {
            throw new IllegalArgumentException("Invalid version");
        }
    }
}

static OrderView toOrderView(OrderDoc stored) {
    if (stored == null || stored.getItems() == null ||
        stored.getVersion() == null) {
        throw new IllegalStateException("Invalid persisted Order");
    }
    return new OrderView(
        stored.getId(),
        stored.getStatus(),
        stored.getVersion(),
        stored.getItems().stream().map(OrderDoc.OrderLine::getSku).toList()
    );
}
~~~

`toOrderView` là một **phương thức mẫu** đặt trong mapper/lớp, không phải top-level method Java. Ví dụ sử dụng Java hiện đại hỗ trợ `record` và `Stream.toList()`.

**Lợi ích:** mọi document đọc về đều đi qua một nơi kiểm tra bất biến, thay vì để controller dựa trực tiếp vào getters có thể trả null. Nếu phần tử `items` hỏng, mapper nên trả lỗi dữ liệu có phân loại, không tự loại bỏ dòng hàng không hợp lệ trong im lặng.

### 11.2. Có dùng Java record trực tiếp làm POJO không?

Khả năng ánh xạ immutable classes và Java records **phụ thuộc phiên bản MongoDB Java Driver, codec provider được đăng ký và conventions**. Một số cấu hình có codec/annotation hỗ trợ constructor hoặc record; ví dụ POJO có public no-args + setter **không đại diện cho mọi chiến lược immutable**.

Khi muốn lưu record trực tiếp, phải kiểm chứng:

1. Driver phiên bản thực có **codec cho record/constructor** hay không.
2. Tên parameter/annotation có khớp trường BSON `_id`, nested fields và field đổi tên không.
3. Giá trị null/missing/default có hoạt động như mong đợi không.
4. Kiểu custom như Money, OrderId, Email có codec phù hợp không.
5. Test **write → read → equal về ngữ nghĩa** cho cả dữ liệu mới và dữ liệu cũ.

Nếu không thỏa, dùng storage POJO riêng hoặc **codec thủ công** thay vì ép bất biến domain phụ thuộc vào một tính năng tự động chưa kiểm chứng.

### 11.3. Khi nào viết codec riêng?

Một `Codec<T>` tùy biến có thể phù hợp nếu giá trị có biểu diễn BSON đặc biệt và cần kiểm soát chính xác encoding. Thông thường phải triển khai các phương thức theo hợp đồng của MongoDB Codec API:

~~~java
import org.bson.BsonReader;
import org.bson.BsonWriter;
import org.bson.codecs.DecoderContext;
import org.bson.codecs.EncoderContext;

// Khung minh họa: phải triển khai decode/encode đúng BSON format.
interface IllustrativeCodecContract<T> {
    T decode(BsonReader reader, DecoderContext context);
    void encode(BsonWriter writer, T value, EncoderContext context);
    Class<T> getEncoderClass();
}
~~~

Đây là interface **diễn giải chữ ký quan trọng**, không phải một codec hoàn chỉnh có thể đăng ký. Với codec thật, phải implement `org.bson.codecs.Codec<T>`, tuân thủ trình tự đọc/ghi BSON, trường thiếu/null, nested values, độ chính xác và version schema. Codec tùy biến khó bảo trì hơn mapper đơn giản; chỉ chọn khi có lý do rõ.

**Ưu tiên mapper thủ công** khi chỉ cần chuyển 5–10 trường và bảo vệ bất biến nghiệp vụ. Đừng viết codec nhị phân phức tạp để tránh vài dòng mapping dễ đọc.

## 12. Phân biệt MongoDB Java Driver và Spring Data MongoDB

Hai cách tích hợp phổ biến **không có cùng bộ ánh xạ mặc định**:

| Cách tiếp cận | API chính | Bộ mapping chính | Annotation quen thuộc |
|---|---|---|---|
| MongoDB Java Sync Driver | `MongoClient`, `MongoDatabase`, `MongoCollection<T>` | `CodecRegistry`, `PojoCodecProvider` | `@BsonId`, `@BsonProperty` |
| Spring Data MongoDB | `MongoTemplate`, repository | `MappingMongoConverter` và mapping context của Spring Data | `@Document`, `@Id`, `@Field` |

**Đừng giả định** thêm Spring `@Document` vào POJO sẽ khiến raw driver `MongoCollection<T>` dùng Spring converter. Ngược lại, `@BsonProperty` của driver không phải thay thế tự động cho mọi annotation của Spring Data.

Ví dụ Spring Data:

~~~java
import org.springframework.data.annotation.Id;
import org.springframework.data.mongodb.core.mapping.Document;
import org.springframework.data.mongodb.core.mapping.Field;

@Document(collection = "orders")
public class SpringOrderEntity {
    @Id
    private String id;

    @Field("customerId")
    private String customerId;

    public SpringOrderEntity() {}
    public String getId() { return id; }
    public void setId(String value) { id = value; }
    public String getCustomerId() { return customerId; }
    public void setCustomerId(String value) { customerId = value; }
}
~~~

Spring Data có khả năng mapping khác raw POJO codec, bao gồm các lựa chọn constructor/record trong phiên bản thích hợp, custom converters và lifecycle callbacks. Khi chọn một stack, đọc đúng API tương ứng; trộn mã mẫu của hai stack có thể làm kết quả BSON khác kỳ vọng.

**Lựa chọn phụ thuộc nhu cầu:** raw driver thuận tiện khi muốn quyền điều khiển trực tiếp đối với MongoDB API và codec; Spring Data hữu ích khi ứng dụng đã dùng Spring repositories/template và mapping conventions của Spring. Không thể kết luận cái nào luôn có hiệu năng tốt hơn mà không đo workload.

## 13. Schema evolution: khi document đời cũ khác lớp Java hiện tại

MongoDB không bắt buộc mọi document trong collection có cùng bộ trường. Đây là lợi thế khi phát triển nhanh nhưng cũng là nguồn phát sinh **lỗi ánh xạ im lặng**.

### 13.1. Ví dụ thay cấu trúc

Schema v1:

~~~json
{
  "_id": "O-42",
  "customerId": "C-7",
  "shippingCity": "Hà Nội",
  "schemaVersion": 1
}
~~~

Schema v2:

~~~json
{
  "_id": "O-42",
  "customerId": "C-7",
  "shippingAddress": {
    "city": "Hà Nội",
    "recipient": "Lan"
  },
  "schemaVersion": 2
}
~~~

Nếu POJO chỉ khai báo `shippingAddress`, bản ghi v1 có thể được giải mã thành `shippingAddress = null`. Nếu mapper gọi `getShippingAddress().getCity()` mà không kiểm tra, lỗi `NullPointerException` xuất hiện ở nơi không liên quan tới migration.

### 13.2. Chiến lược version hóa

Một quy trình an toàn thường gồm:

1. **Expand read:** triển khai reader hiểu v1 lẫn v2 hoặc mapper có thể suy dữ liệu cũ theo quy tắc rõ.
2. **Deploy write v2:** ghi schema mới, tránh ghi hai biến thể xung đột ngoài dự kiến.
3. **Backfill có kiểm soát:** chuyển dữ liệu v1 lên v2 với batch, limit, checkpoint và retry idempotent.
4. **Measure:** đếm document theo schemaVersion, kiểu sai, trường thiếu và lỗi decode.
5. **Contract:** khi tất cả writer/readers tương thích và dữ liệu đã chuyển, loại bỏ nhánh cũ.

Không nên đổi kiểu một trường từ string sang document mà không xem xét query/index, CDC event, cache Redis và các client trực tiếp đang đọc dữ liệu.

### 13.3. Adapter mapping có kiểm tra version

~~~java
import org.bson.Document;

static String cityFromStoredOrder(Document doc) {
    Number v = (Number) doc.get("schemaVersion");
    int version = v == null ? 1 : v.intValue();

    return switch (version) {
        case 1 -> {
            String city = doc.getString("shippingCity");
            if (city == null) {
                throw new IllegalStateException("v1 city missing");
            }
            yield city;
        }
        case 2 -> {
            Object raw = doc.get("shippingAddress");
            if (!(raw instanceof Document nested)) {
                throw new IllegalStateException("v2 address invalid");
            }
            String city = nested.getString("city");
            if (city == null) {
                throw new IllegalStateException("v2 city missing");
            }
            yield city;
        }
        default -> throw new IllegalStateException(
            "Unsupported stored schema version: " + version
        );
    };
}
~~~

Ví dụ cho thấy việc **đọc theo version** tường minh hơn là cố ép mọi BSON vào một POJO rồi sửa lỗi null rải rác. Mã dùng switch expression của Java hiện đại; trong production cần kiểm tra `schemaVersion` thực sự thuộc kiểu số nguyên hợp lệ trước khi cast.

## 14. Validation, bảo mật và quyền sở hữu dữ liệu

Codec chỉ giải mã thông tin. Nó **không chứng minh** dữ liệu do client gửi là hợp lệ hoặc caller được phép đặt mọi trường.

### 14.1. Không bind request trực tiếp thành storage document

Ví dụ request không đáng tin:

~~~json
{
  "customerId": "C-71",
  "status": "PAID",
  "version": 999,
  "tenantId": "other-tenant",
  "isAdmin": true
}
~~~

Nếu controller biến toàn bộ request JSON thành `Document` rồi gọi `insertOne` hoặc `$set`, client có thể tự đặt các trường **thuộc quyền quyết định của server**. Với POJO tự động, việc có setter công khai cũng không có nghĩa mọi setter được phép gọi từ API.

Một luồng tốt hơn:

~~~mermaid
flowchart LR
    HTTP["Request DTO đã validate"] --> APP["Use case + authorization"]
    APP --> DOMAIN["Domain command"]
    DOMAIN --> MAP["Storage mapper"]
    MAP --> BSON["Document / OrderDoc"]
    BSON --> DB[("MongoDB")]
~~~

Use case quyết định `status=PENDING`, `version=1`, `tenantId` theo caller được xác thực, không tin những trường này từ payload. Query cũng phải áp **tenant filter** theo ranh giới sở hữu dữ liệu, không chỉ lọc `_id` nếu hệ thống đa tenant.

### 14.2. Validator ở đúng lớp

| Lớp | Loại kiểm tra | Ví dụ |
|---|---|---|
| API boundary | Cấu trúc request, độ dài, encoding | `sku` không rỗng, `items` không quá 100 |
| Domain/application | Invariant và authorization | Chỉ chủ đơn được xem, không chuyển CANCELLED→PAID |
| Storage mapper | Kiểu BSON và schemaVersion | `version` là số nguyên không âm, `shippingAddress` đúng kiểu |
| MongoDB collection validator | Ràng buộc schema document mà server hỗ trợ | JSON Schema validation cho loại trường, required fields |
| Database index/transaction | Uniqueness, atomic conditional write | Unique `_id`, CAS theo `version` |

Một database validator có thể chặn dữ liệu sai nhưng không thay thế kiểm tra domain, vì domain cần luật trên nhiều trạng thái hoặc quyền người dùng. Cũng không phụ thuộc hoàn toàn vào Java validation, vì những client/worker khác có thể ghi trực tiếp vào MongoDB.

### 14.3. Bảo vệ dữ liệu nhạy cảm

- Không log toàn bộ `Document.toJson()` khi có PII, token, thông tin thanh toán hoặc dữ liệu cá nhân.
- Cấu hình TLS và xác minh chứng chỉ, credential với quyền tối thiểu, không lưu bí mật trong connection string được commit Git.
- Giới hạn kích thước payload và độ sâu object trước khi tạo BSON.
- Không xây query update từ field names do client cung cấp mà không whitelist, đặc biệt các đường dẫn có thể sửa trường hệ thống.
- Nếu dùng field-level encryption, codec/mapping phải tương thích với chính sách mã hóa và search capabilities; không tự suy rằng bất cứ field nào cũng query/index được như plaintext.

## 15. Index, projection và hiệu năng: codec không sửa query chậm

POJO codec cải thiện cách Java **làm việc với dữ liệu**, không tự tạo index hoặc rút ngắn quãng đường mạng. Ví dụ query:

~~~javascript
db.orders.find({
  customerId: "C-71",
  "shippingAddress.city": "Đà Nẵng"
}).sort({createdAt: -1, _id: -1}).limit(20)
~~~

Một index có thể đánh giá:

~~~javascript
db.orders.createIndex({
  customerId: 1,
  "shippingAddress.city": 1,
  createdAt: -1,
  _id: -1
})
~~~

Tuy nhiên cần `explain("executionStats")`, kiểm tra `totalKeysExamined`, `totalDocsExamined`, kế hoạch sort và số document trả về. Nếu field BSON thực tế được đổi tên qua annotation, index và query phải theo **tên lưu trên server**.

### 15.1. Projection có thể làm POJO “không đầy đủ”

~~~java
import static com.mongodb.client.model.Filters.eq;
import static com.mongodb.client.model.Projections.include;

OrderDoc partial = orders.find(eq("_id", "O-1024"))
    .projection(include("status", "version"))
    .first();
~~~

Truy vấn chỉ trả những trường được chiếu, cùng `_id` theo semantics mặc định. Nếu giải mã thành `OrderDoc` đầy đủ, các trường không được trả có thể trở thành **null/default**. Nếu sau đó gọi `replaceOne` với POJO partial, ứng dụng có nguy cơ làm mất các trường còn lại!

**Khuyến nghị:** với query chỉ lấy tóm tắt, dùng DTO/projection riêng hoặc `Document` nhỏ, rồi map rõ các trường. Đừng coi POJO thiếu trường từ projection là aggregate hoàn chỉnh để ghi đè.

### 15.2. Đo hai loại chi phí

| Chi phí | Cách nhận diện |
|---|---|
| **Database/query** | Index scan, document scan, sort, network round trip, read concern |
| **Codec/mapping** | Decode BSON, tạo object, memory allocation, GC, mapping/validation |

Nếu thấy POJO đọc chậm hơn `Document`, cần benchmark **cùng bộ dữ liệu, cùng projection, cùng driver/version, cùng pool, warm-up phù hợp**. Không quy toàn bộ latency cho codec khi query chưa dùng index hoặc payload khác nhau. Với mảng lớn, việc luôn deserialize toàn bộ object tree có thể gây áp lực bộ nhớ dù query phía server rất nhanh.

### 15.3. Tránh tải collection vô hạn

~~~java
import java.util.ArrayList;
import java.util.List;
import static com.mongodb.client.model.Sorts.descending;

List<OrderDoc> page = orders.find()
    .sort(descending("createdAt", "_id"))
    .limit(50)
    .into(new ArrayList<>());
~~~

Đây chỉ là trang đầu theo thứ tự giảm dần, chưa có **next-page cursor**. Với API phân trang thật, dùng điều kiện keyset/paging token theo sort đã chọn và đặt giới hạn tối đa; `skip` rất lớn có thể kém hiệu quả và dữ liệu đổi giữa các trang có thể gây trùng/bỏ sót.

## 16. Xử lý lỗi giải mã và lỗi ghi khác nhau

### 16.1. Các nhóm lỗi cần phân loại

| Tình huống | Ý nghĩa | Hướng xử lý |
|---|---|---|
| `find(...).first()==null` | Không có bản ghi trên read path đó | `NOT_FOUND` theo policy, không phải codec exception |
| Thiếu codec cho `OrderDoc` | Cấu hình Java/registry chưa đáp ứng kiểu | Sửa CodecRegistry; không trả 404 |
| BSON field sai kiểu/thiếu bắt buộc | Schema evolution hoặc dữ liệu không hợp lệ | `INVALID_STORED_DATA`, migration/reconciliation |
| Duplicate `_id` hoặc unique index | Xung đột business key | Phân loại duplicate, đối chiếu command ID khi retry |
| CAS `matchedCount=0` | Không thỏa filter hiện tại | Xung đột/not found/invalid transition theo hợp đồng |
| Timeout khi insert/update | Chưa biết chắc server đã hay chưa commit | `UNKNOWN_OUTCOME` nếu không xác nhận được |
| Permission/TLS/auth failure | Lỗi quyền/cấu hình hoặc hạ tầng | Khắc phục; không biến thành document rỗng |

Một lỗi `CodecConfigurationException` hoặc `CodecException` ở client không có nghĩa database đã mất dữ liệu; nó có thể chỉ là **client không biết giải mã** một kiểu hoặc một document hiện có. Tách nguyên nhân trước khi thực hiện các hành động nguy hiểm như delete/recreate dữ liệu.

### 16.2. Không nuốt mọi exception

~~~java
// Sai: mất thông tin về lỗi mạng/codec.
try {
    return orders.find(eq("_id", id)).first();
} catch (RuntimeException ex) {
    return null;
}
~~~

Khi client trả `null` hợp lệ, mới cân nhắc `NOT_FOUND`. Khi driver ném lỗi, giữ **technical failure** với correlation ID/log được bảo vệ. Retry chỉ dành cho lỗi tạm thời có khả năng xử lý; việc retry lệnh ghi có side effect cần idempotency hoặc điều kiện an toàn.

### 16.3. Bộ thử tối thiểu cho cả hai kiểu mapping

1. **Round-trip:** ghi một document bằng `Document`, đọc bằng POJO; rồi ghi POJO, đọc `Document`; so trường BSON và giá trị nghiệp vụ.
2. **Nested arrays:** kiểm tra 0, 1, nhiều phần tử; phần tử có trường thiếu/sai kiểu.
3. **Null vs absent:** đọc `promotion` thiếu, explicit null, object rỗng; quyết định chính sách mapping.
4. **BSON types:** String ID vs ObjectId, int32 vs int64, decimal, date sub-millisecond, UUID representation.
5. **Annotations:** kiểm tra `@BsonId`, `@BsonProperty`, `@BsonIgnore` thật sự tạo BSON như dự kiến.
6. **Projection:** chỉ đọc một số trường và đảm bảo không `replace` cả aggregate bằng POJO partial.
7. **Schema version:** đọc v1/v2; dữ liệu không hỗ trợ phải báo lỗi tường minh.
8. **Concurrent writes:** hai writer cùng version, chỉ một CAS thành công.
9. **Failure:** lỗi codec, duplicate index, timeout sau gửi, database unavailable.
10. **Security:** request không sửa được `tenantId`, `status`, `version` ngoài đường nghiệp vụ được phép.

Không chạy test chỉ bằng mock `MongoCollection`; một số khác biệt BSON codec, index/validator và transaction **chỉ được phát hiện khi kết nối tới MongoDB thật** trong môi trường thử nghiệm phù hợp.

## 17. Chọn `Document`, POJO codec hay mapper thủ công?

| Tình huống | Gợi ý | Lý do |
|---|---|---|
| Prototype, inspection, migration dữ liệu có cấu trúc thay đổi | `Document` | Linh hoạt và quan sát được trường BSON trực tiếp |
| Dữ liệu tương đối ổn định, JavaBean phù hợp và có test round-trip | POJO codec | Giảm boilerplate field access, typed collection |
| Domain bất biến nhiều quy tắc; schema cũ cần chuyển đổi | Storage DTO + mapper thủ công | Giữ ranh giới, validation và evolution tường minh |
| Cần thao tác kiểu BSON đặc biệt hoặc protocol-level | `BsonDocument`/custom codec | Kiểm soát chi tiết kiểu và encoding |
| Spring Data MongoDB là stack chính | Spring mapping/converter | Phù hợp repository/template và annotations của Spring |
| Chỉ cần projection ít trường để trả API | DTO/projection/`Document` nhỏ | Tránh giải mã object đầy đủ không cần thiết |
| Có nhiều kiểu không được driver hỗ trợ tự động | Codec riêng hoặc mapper | Kiểm soát conversion có kiểm thử |

**Không nên chọn chỉ vì “typed POJO trông đẹp” hoặc “Document viết nhanh”.** So sánh theo yêu cầu: tần suất đổi schema, độ nghiêm ngặt của invariant, phụ thuộc framework, nhu cầu query/index, chi phí decode và khả năng đọc dữ liệu cũ.

### 17.1. Quy tắc chọn nhanh

~~~mermaid
flowchart TD
    A["Cần đọc/ghi MongoDB BSON"] --> B{"Schema ổn định và gần JavaBean?"}
    B -- "Có" --> C{"Domain có thể tách storage model?"}
    C -- "Có" --> D["POJO codec + mapper validation"]
    C -- "Không" --> E["Rà soát coupling; test trước khi dùng trực tiếp"]
    B -- "Chưa/động" --> F{"Cần giữ thông tin field/BSON chi tiết?"}
    F -- "Có" --> G["Document / BsonDocument"]
    F -- "Không" --> H["DTO chuyên biệt + explicit mapping"]
    D --> I["Round-trip + schema migration + codec tests"]
    E --> I
    G --> I
    H --> I
~~~

## 18. Bài tập thực hành

**Bối cảnh:** ứng dụng Java có `Order` với `orderId`, `customerId`, `status`, `version`, `shippingAddress`, tối đa 100 dòng hàng và metadata tùy chọn. MongoDB là nguồn có thẩm quyền; Redis giữ cache tóm tắt, Cassandra giữ sự kiện và Neo4j có read model quan hệ. Nhiều request có thể cập nhật cùng đơn.

**Yêu cầu:**

1. Viết `Document` cho một đơn có address lồng nhau, hai item và `version=1L`. Đọc lại bằng `MongoCollection<Document>` và kiểm tra kiểu của version.
2. Tạo lớp `OrderDoc` với no-arg constructor, getters/setters và `@BsonId`. Giải thích vì sao domain immutable có thể nên tách khỏi storage POJO.
3. Cấu hình `PojoCodecProvider` và `CodecRegistry`; đọc cùng document bằng `MongoCollection<OrderDoc>`.
4. Tạo ba document: thiếu `promotion`, explicit `promotion:null` và object rỗng; kiểm tra `containsKey` so với POJO property.
5. Giải thích trường `_id` kiểu String khác `ObjectId` và điều gì xảy ra nếu filter dùng sai kiểu.
6. Viết `updateOne` theo `_id`, `status=PENDING`, `version=3`, đặt `PAID` và tăng version. Hai writer cùng version 3 thì dự kiến điều gì?
7. Khi `OrderDoc` được đọc bằng projection chỉ có `status` và `version`, giải thích vì sao không nên `replaceOne` cả document.
8. Đề xuất migration khi `shippingCity` ở v1 được đổi thành `shippingAddress.city` ở v2, có kế hoạch test dữ liệu cũ.
9. Dùng `Decimal128` lưu số tiền; giải thích vì sao tránh `double` và quy định scale.
10. Lập ma trận test bao gồm lỗi codec, schema sai, duplicate key, timeout, đọc từ replica trễ và mapping sang Redis/Cassandra/Neo4j projection.

### Hướng giải tham khảo

- `Document` thích hợp để thấy trực tiếp BSON field nhưng Java phải validate kiểu; `get("version")` có thể là `Integer` hoặc `Long` tùy dữ liệu đã ghi.
- POJO codec tiện khi cấu trúc tương đối ổn định, nhưng no-arg constructor/getter/setter chỉ là **một** kiểu convention; cần kiểm tra nested types và annotations bằng round-trip.
- `@BsonId` giúp map `id` ↔ `_id`; query filter thường dùng **tên lưu trên MongoDB**, kể cả sau `@BsonProperty`.
- Đọc dữ liệu thiếu `promotion` và explicit null bằng POJO có thể đều cho property null; nếu nghiệp vụ cần phân biệt, giữ presence trong adapter/schema.
- CAS dùng filter `{_id:id,status:"PENDING",version:3}` và update `{$set:{status:"PAID"},$inc:{version:1}}`; writer thua nhận `matchedCount=0`.
- Chỉ cập nhật các trường cần thay, tránh replace POJO partial; chuẩn hóa schemaVersion, migration và index theo field thực.
- Redis/Cassandra/Neo4j là những kho có biểu diễn khác; không giả định các provider đó có `PojoCodecProvider` của MongoDB hoặc dữ liệu cùng mới ngay sau một MongoDB commit.

## 19. Checklist khi đưa mapping vào production

1. **Chọn ranh giới:** `Document` và POJO nằm ở adapter hay đã rò rỉ vào domain/controller?
2. **Codec registry:** đã có codec cho tất cả nested/custom types và giữ các codec mặc định cần thiết?
3. **ID:** `_id` là String, ObjectId hay UUID? Có conversion/version policy ổn định?
4. **Field names:** annotation, query strings, index và schema migration có cùng một tên BSON?
5. **Kiểu số/ngày:** int32/int64, Decimal128, DateTime, UUID representation có được định nghĩa?
6. **Null/missing:** có cần phân biệt; đọc/ghi POJO có giữ được thông tin cần thiết?
7. **Nested/list:** độ sâu, giới hạn kích thước, phần tử sai kiểu và max document size được kiểm tra?
8. **Immutable domain:** mapper có validate và sao chép phòng vệ list/byte array khi cần?
9. **Schema evolution:** code đọc bản cũ, backfill, version, index đổi tên và monitoring đã sẵn sàng?
10. **Write correctness:** atomic update/version/CAS và transaction có được dùng đúng phạm vi?
11. **Projection:** typed POJO partial không bị dùng để replace document đầy đủ?
12. **Error handling:** phân biệt NOT_FOUND, CODEC_ERROR, DUPLICATE_KEY, CONDITION_NOT_MET và UNKNOWN_OUTCOME?
13. **Security:** không nhận field nhạy cảm tùy ý, có tenant filter, validation và log redaction?
14. **Testing:** test round-trip cả Document/POJO, dữ liệu cũ/sai và lỗi cạnh tranh trên MongoDB thật?
15. **Operations:** quan sát latency, pool, codec failures, schema violations, query plans và thay đổi tải?

## 20. Ghi nhớ

`org.bson.Document` giúp thao tác BSON theo cấu trúc **linh hoạt**, nhưng người viết Java chịu trách nhiệm kiểm tra tên trường, kiểu dữ liệu và tình huống thiếu/null. **POJO codec** cho phép `MongoCollection<T>` đọc/ghi đối tượng có kiểu, nhưng chỉ hoạt động đúng khi **CodecRegistry, POJO conventions, annotations và schema thực** tương thích.

Đối với hệ thống Java dùng MongoDB trong kiến trúc NoSQL, hãy lựa chọn `Document`, POJO codec hoặc storage DTO + mapper theo **mức ổn định của schema và bất biến nghiệp vụ**. Kiểm thử **round-trip, BSON type, schema migration, concurrency, projection và lỗi giải mã** trước khi triển khai. Cách ánh xạ tốt không chỉ giảm code boilerplate: nó giữ cho đường truy cập dữ liệu **đúng kiểu, dễ kiểm tra, ít phụ thuộc và có thể tiến hóa an toàn**.
