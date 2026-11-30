# Codec, serializer và converter: trách nhiệm khác nhau trong từng thư viện

Khi ứng dụng Java làm việc với NoSQL, một đối tượng `Order` có thể được biến thành BSON của MongoDB, byte của Redis, giá trị cột CQL trong Cassandra hoặc thuộc tính node/relationship của Neo4j. Công đoạn chuyển đổi này thường được gọi chung là “serialize”, nhưng các thư viện dùng ba thuật ngữ **codec**, **serializer** và **converter** với phạm vi không giống nhau. Nhầm lẫn chúng dễ gây lỗi kiểu dữ liệu, không đọc được dữ liệu cũ, double encoding, mất độ chính xác thời gian hoặc khóa cache không còn khớp sau khi triển khai phiên bản mới.

Bài học thuộc chương **Biểu diễn dữ liệu** của module `DATA_PERSISTENCE_NON_RELATIONAL_ACCESS`, tập trung vào cách Java truy cập các kho document, key–value, wide-column và graph. Mục tiêu là phân biệt trách nhiệm của các thành phần biến đổi dữ liệu để chọn đúng extension point của MongoDB Java Driver, Redis client, Cassandra Java Driver và Neo4j Java Driver, đồng thời đánh giá tác động đến truy vấn, chỉ mục, giao dịch, tính nhất quán, mở rộng và xử lý lỗi.

Sau bài học, người học có thể:

- Mô tả dữ liệu đi qua những lớp nào từ domain object đến representation do database lưu và quay ngược lại.
- Phân biệt codec, serializer, converter theo **đầu vào, đầu ra và tầng chịu trách nhiệm**, thay vì chỉ dựa vào tên class.
- Nhận diện API mở rộng tương ứng trong MongoDB, Redis, Cassandra, Neo4j và các thư viện Spring Data liên quan.
- Thiết kế chuyển đổi giữ nguyên ý nghĩa của định danh, tiền, thời gian, enum, null và kiểu dữ liệu tùy biến.
- Kiểm thử round-trip, tương thích ngược, lỗi giải mã, tác động đến khóa/chỉ mục và chi phí serialization trong ứng dụng Java.

## 1. Ba thuật ngữ: chung mục đích, khác trách nhiệm

| Thuật ngữ | Trách nhiệm điển hình | Đầu vào → đầu ra | Ví dụ thực tế |
| --- | --- | --- | --- |
| **Codec** | Mã hóa và giải mã một kiểu dữ liệu theo **định dạng hoặc giao thức mà thư viện/driver sử dụng** | Giá trị Java ↔ BSON/CQL bytes/Redis key–value bytes | MongoDB `Codec<T>`, Cassandra `TypeCodec<T>`, Lettuce `RedisCodec<K,V>` |
| **Serializer** | Biểu diễn object thành dạng lưu/truyền, thường là **byte[]**, text hoặc JSON, và đọc trở lại qua deserializer | `CartSnapshot` ↔ JSON UTF-8; `String` ↔ `byte[]` | Jackson `ObjectMapper`, Spring Data Redis `RedisSerializer<T>` |
| **Converter** | Chuyển **một kiểu hoặc mô hình dữ liệu** sang kiểu/mô hình khác, có thể không đụng tới byte | `Money` ↔ `Document`; `OrderStatus` ↔ `String` | Spring Data MongoDB custom conversion, converter của domain và persistence adapter |

Đây là **phân biệt theo trách nhiệm**, không phải định nghĩa áp đặt cho mọi thư viện. Một codec cũng có thể đảm nhiệm cả ánh xạ object lẫn mã hóa byte; một serializer có thể được gọi là codec; một `Converter<A,B>` có thể chuyển ra `byte[]`. **Tên API và hợp đồng cụ thể của thư viện mới quyết định điều gì xảy ra.**

Một cách đọc đúng code:

- `codec.encode(value)` có thể tạo `ByteBuffer`, ghi vào `BsonWriter` hoặc biến Java object thành giá trị CQL, tùy driver.
- `serializer.serialize(value)` thường xử lý biểu diễn như JSON, UTF-8 hay nhị phân; nhưng thư viện cũng có thể lo phần metadata kiểu.
- `converter.convert(value)` thường diễn giải ý nghĩa hoặc cấu trúc kiểu, ví dụ `Money` thành cặp `currency` + `amount`; nó **không mặc nhiên** xử lý transport hay network.

### Một đường đi dữ liệu điển hình

```text
Application / Domain
  Order, Money, OrderStatus
        |
        | Mapper / converter thuộc adapter
        v
Persistence representation
  OrderDocument, RedisCartValue, CQL column values, graph properties
        |
        | Codec hoặc serializer của driver / framework
        v
Database representation / wire protocol
  BSON, Redis command arguments as bytes, CQL native protocol, Bolt
        |
        v
MongoDB / Redis / Cassandra / Neo4j
```

Đường đọc đảo chiều các bước tương ứng. Trong một stack thực, có thể **không tồn tại cả ba lớp riêng biệt**. Ví dụ, MongoDB POJO codec có thể biến POJO thành BSON trực tiếp; Spring Data MongoDB thường chuyển object thành `Document` rồi driver mã hóa BSON; Neo4j Java Driver cho phép làm việc với `Value` và mapping `Record`, trong khi mã hóa Bolt là cơ chế nội bộ của driver.

**Điểm phân định thiết kế:** domain giải quyết bất biến nghiệp vụ; converter giải quyết ánh xạ mô hình và quy ước; serializer/codec giải quyết representation và hợp đồng lưu/truyền. Một phần mềm nhỏ có thể gộp các bước, nhưng cần biết trách nhiệm đang nằm ở đâu để thay đổi an toàn.

## 2. Đọc đúng extension point theo từng hệ sinh thái

| Hệ sinh thái | Thành phần/khái niệm thường gặp | Phạm vi chuyển đổi | Điều dễ nhầm |
| --- | --- | --- | --- |
| **MongoDB Java Driver** | `org.bson.codecs.Codec<T>`, `CodecRegistry`, `PojoCodecProvider` | Java value/POJO ↔ BSON qua `BsonReader`, `BsonWriter` | Codec registry không tự động đồng nghĩa với hệ `Converter` của Spring Data MongoDB |
| **Spring Data MongoDB** | `MongoConverter`, `MappingMongoConverter`, `MongoCustomConversions` | Entity/value object ↔ `Document` cùng metadata mapping | Converter xử lý mô hình mapping; tầng driver vẫn xử lý BSON |
| **Lettuce (Redis)** | `RedisCodec<K,V>` | Key và value Java ↔ buffer byte của Redis command | Codec trong Lettuce có thể dùng Jackson bên trong; không có “Redis entity mapping” mặc định cho object tùy ý |
| **Spring Data Redis** | `RedisSerializer<T>`, template serializers | Key/hash key/hash value/value ↔ `byte[]` | Key serializer và value serializer có thể khác nhau; thay đổi chúng làm đổi cách lookup key cũ |
| **Cassandra Java Driver 4.x** | `TypeCodec<T>`, codec registry | Một giá trị CQL có `DataType` ↔ giá trị Java | Codec cho **giá trị cột**, không tự mô hình hóa toàn bộ aggregate hay partition key |
| **Spring Data Cassandra** | Mapping/Custom Conversions | Java entity/value object ↔ dữ liệu hàng/cột theo mapping | Converter ở tầng Spring khác type codec ở tầng protocol |
| **Neo4j Java Driver** | `Value`, `Record`, `Values`, mapper do ứng dụng viết | Java parameter ↔ giá trị Cypher; `Record` → DTO/domain | Không có API codec tùy biến tổng quát tương tự MongoDB `CodecRegistry` cho domain object |
| **Spring Data Neo4j** | Property conversion, mapping và custom converter | Thuộc tính node/relationship ↔ kiểu Java tùy biến | Converter thuộc tầng object mapping; wire Bolt vẫn do driver chịu trách nhiệm |

Các tên lớp phụ thuộc phiên bản thư viện; cần kiểm tra phiên bản đã khóa trong dự án. Bảng trên tập trung vào chức năng ổn định của các nhóm API, không hàm ý tất cả có thể thay thế cho nhau.

### Câu hỏi định vị lỗi

Ví dụ một API Java đọc `OrderStatus.PAID` thành `UNKNOWN`. Cần xác định điểm sai:

1. Trong database đang lưu `"PAID"`, `"paid"` hay số `2`?
2. Driver có đọc đúng kiểu dữ liệu nền (`String`, số, BSON value, CQL type) không?
3. Converter có ánh xạ đúng mã trạng thái không? Mã cũ/không biết được xử lý ra sao?
4. DTO trả API có chuyển `PAID` thành `"paid"` một cách chủ đích không?

Lỗi bước 2 có thể thuộc codec/serializer; bước 3 thuộc converter; bước 4 thuộc response mapping. Sửa sai tầng bằng cách đổi format toàn bộ database có thể gây hỏng tương thích dữ liệu đã tồn tại.

## 3. Ví dụ miền chung: Money và OrderStatus

Giả sử domain có kiểu `Money` và trạng thái đơn:

```java
import java.util.Locale;
import java.util.Objects;

public record Money(String currency, long minorUnits) {
    public Money {
        currency = Objects.requireNonNull(currency, "currency")
            .toUpperCase(Locale.ROOT);
        if (!currency.matches("[A-Z]{3}")) {
            throw new IllegalArgumentException("ISO currency code required");
        }
    }
}

public enum OrderStatus {
    CREATED("created"),
    PAID("paid"),
    CANCELLED("cancelled");

    private final String code;

    OrderStatus(String code) { this.code = code; }

    public String code() { return code; }

    public static OrderStatus fromCode(String raw) {
        for (OrderStatus status : values()) {
            if (status.code.equals(raw)) return status;
        }
        throw new IllegalArgumentException("Unknown order status code: " + raw);
    }
}
```

`Money` dùng **minor units nguyên** để tránh mất chính xác như khi dùng `double` cho tiền. Việc `minorUnits` tương ứng với VND, USD hoặc đơn vị tiền nào phải dựa vào quy ước rõ trong domain; không tự suy ra số chữ số thập phân cho mọi loại tiền. Trạng thái được lưu bằng mã ổn định `"paid"` thay vì `Enum.name()` để có thể đổi tên enum Java mà không tự động đổi dữ liệu đã lưu.

Converter của adapter có thể rất nhỏ:

```java
public final class OrderStatusConverter {
    public String toStoredCode(OrderStatus status) {
        return status.code();
    }

    public OrderStatus fromStoredCode(String code) {
        if (code == null) {
            throw new IllegalArgumentException("Missing order status");
        }
        return OrderStatus.fromCode(code);
    }
}
```

Đây là converter thuần Java, không phụ thuộc driver. Nó **không** mã hóa sang BSON, Redis bytes hay CQL protocol. Mỗi adapter sẽ quyết định cách ghi chuỗi `"paid"` và lúc nào gọi converter.

### Chính sách khi gặp dữ liệu lạ

Trong luồng **ghi nghiệp vụ**, enum không hợp lệ phải bị từ chối. Trong luồng **đọc dữ liệu cũ**, có thể:

- Từ chối và phát cảnh báo dữ liệu hỏng khi trạng thái lạ thực sự vi phạm bất biến.
- Áp dụng migration đọc phiên bản cũ sang mã mới theo một bảng chuyển đổi được kiểm thử.
- Dùng trạng thái `UNKNOWN` trong **DTO chỉ đọc** khi yêu cầu hiển thị cần chịu lỗi, nhưng không được biến trạng thái không biết thành hợp lệ cho command thay đổi đơn.

Không nên mặc định `null` thành `CREATED` chỉ để giải mã thành công; điều đó có thể khiến hệ thống hiểu sai đơn đã thanh toán.

## 4. MongoDB: Codec BSON và converter của tầng mapping

MongoDB Java Driver dùng `Codec<T>` cho cách một kiểu được đọc/ghi qua BSON. Registry giúp driver tìm codec khi gặp kiểu đó. Với những kiểu đơn giản, driver đã có codec tích hợp; với POJO, có thể cấu hình `PojoCodecProvider` hoặc dùng `MappingMongoConverter` của Spring Data.

### Ví dụ POJO codec của Java Driver

```java
import com.mongodb.ConnectionString;
import com.mongodb.MongoClientSettings;
import com.mongodb.client.MongoClient;
import com.mongodb.client.MongoClients;
import com.mongodb.client.MongoCollection;
import org.bson.codecs.configuration.CodecRegistry;
import org.bson.codecs.pojo.PojoCodecProvider;

import static org.bson.codecs.configuration.CodecRegistries.fromProviders;
import static org.bson.codecs.configuration.CodecRegistries.fromRegistries;

public final class MongoPojoExample {
    public static void run(String uri) {
        CodecRegistry registry = fromRegistries(
            MongoClientSettings.getDefaultCodecRegistry(),
            fromProviders(PojoCodecProvider.builder().automatic(true).build())
        );

        MongoClientSettings settings = MongoClientSettings.builder()
            .applyConnectionString(new ConnectionString(uri))
            .codecRegistry(registry)
            .build();

        try (MongoClient client = MongoClients.create(settings)) {
            MongoCollection<OrderDocument> orders = client
                .getDatabase("shop")
                .getCollection("orders", OrderDocument.class);
            // orders.insertOne(document) khi OrderDocument có mapping hợp lệ.
        }
    }

    public static class OrderDocument {
        private String id;
        private String statusCode;

        public OrderDocument() {}

        public String getId() { return id; }
        public void setId(String id) { this.id = id; }

        public String getStatusCode() { return statusCode; }
        public void setStatusCode(String statusCode) { this.statusCode = statusCode; }
    }
}
```

Ví dụ minh họa đăng ký registry; để map `id` chính xác thành `_id`, cần chỉ định quy ước/annotation thích hợp, đồng thời kiểm tra dữ liệu lưu thực tế. `automatic(true)` có thể tiện cho thử nghiệm nhưng production nên kiểm soát schema, kiểu và lớp được phép mapping để tránh vô tình thay đổi representation khi refactor POJO. `OrderDocument` là **persistence object**, không nhất thiết là `Order` chứa bất biến nghiệp vụ.

Nếu muốn kiểm soát mã hóa một kiểu phức tạp ở mức BSON thấp, có thể hiện thực `Codec<Money>` với `encode(BsonWriter,...)`, `decode(BsonReader,...)` và `getEncoderClass()`, rồi đăng ký trong `CodecRegistry`. Cần xác định chính xác hình dạng BSON được tạo, xử lý null và lỗi, không chỉ implement hai phương thức theo cảm tính.

### Khi dùng Spring Data MongoDB

Một stack điển hình:

```text
Order domain
    -> Converter/mapper của adapter
OrderDocument (entity ánh xạ)
    -> MappingMongoConverter / custom conversions
org.bson.Document
    -> MongoDB Java Driver BSON Codec
BSON gửi tới MongoDB
```

Để chuyển `Money` thành một dạng có thể đọc truy vấn, có thể dùng Spring `Converter`:

```java
import org.bson.Document;
import org.springframework.core.convert.converter.Converter;
import org.springframework.data.convert.ReadingConverter;
import org.springframework.data.convert.WritingConverter;

@WritingConverter
final class MoneyWriteConverter implements Converter<Money, Document> {
    @Override
    public Document convert(Money source) {
        return new Document("currency", source.currency())
            .append("minorUnits", source.minorUnits());
    }
}

@ReadingConverter
final class MoneyReadConverter implements Converter<Document, Money> {
    @Override
    public Money convert(Document source) {
        Number amount = source.get("minorUnits", Number.class);
        if (amount == null) {
            throw new IllegalArgumentException("Missing minorUnits");
        }
        return new Money(source.getString("currency"), amount.longValue());
    }
}
```

Đây là **ví dụ extension point**, chưa phải toàn bộ cấu hình Spring. Hai converter cần được đăng ký thông qua cấu hình custom conversions tương ứng của Spring Data MongoDB; kiểu dữ liệu đầu vào/đầu ra và converter selection cần được thử với mapping context/phiên bản Spring Data cụ thể.

Cặp `Money ↔ Document` hữu ích khi muốn truy vấn theo `currency` hoặc `minorUnits`, vì thông tin được lưu thành các field BSON có cấu trúc. Nếu serialize toàn bộ `Money` thành một chuỗi JSON duy nhất, việc lọc và tạo index cho `currency` trở nên khó hoặc không còn trực tiếp. Hình dạng BSON là một phần của hợp đồng truy vấn, không chỉ là tiện ích Java.

**Phân biệt:** `MoneyWriteConverter` không tự thay thế codec BSON của `Document`. Đồng thời, đăng ký custom `Codec<Money>` ở Java Driver không bảo đảm Spring Data sẽ tự dùng codec đó thay cho đường mapping của `MappingMongoConverter`. Cần chọn đúng extension point của stack thực sự sử dụng.

## 5. Redis: codec của client và serializer của dữ liệu cache

Redis nhìn giá trị key/value chủ yếu dưới dạng byte; ý nghĩa Java như `CartSnapshot` hay `OrderSummary` phải được ứng dụng định nghĩa. Một ứng dụng có thể dùng Jackson để tạo JSON và Lettuce `RedisCodec` để mã hóa key/value trong các lệnh Redis.

### Trường hợp đơn giản: StringCodec + Jackson

```java
import com.fasterxml.jackson.databind.ObjectMapper;
import io.lettuce.core.RedisClient;
import io.lettuce.core.api.StatefulRedisConnection;
import java.util.Map;

public final class RedisJsonCache {
    public static void run(String uri) throws Exception {
        ObjectMapper mapper = new ObjectMapper();
        RedisClient client = RedisClient.create(uri);

        try (StatefulRedisConnection<String, String> conn = client.connect()) {
            Map<String, Object> summary = Map.of(
                "schemaVersion", 1,
                "orderId", "O-100",
                "status", "paid"
            );

            String json = mapper.writeValueAsString(summary);
            conn.sync().set("order-summary:v1:O-100", json);

            String stored = conn.sync().get("order-summary:v1:O-100");
            if (stored != null) {
                Map<?, ?> decoded = mapper.readValue(stored, Map.class);
                System.out.println(decoded.get("status"));
            }
        } finally {
            client.shutdown();
        }
    }
}
```

Trong ví dụ:

- **Jackson serializer/deserializer** biến Map ↔ JSON text.
- **Lettuce codec mặc định của kết nối kiểu `String`** biến key/value text ↔ bytes cho giao thức Redis.
- **Converter nghiệp vụ** nếu có sẽ biến `Order` thành `OrderSummary` trước khi serialize, và xác minh version/field sau khi đọc.

Ví dụ lưu key không TTL để tập trung vào thuật ngữ; cache thực cần expiry, invalidation, tenant isolation và giới hạn kích thước theo thiết kế. Tạo `RedisClient` thường theo vòng đời ứng dụng, không tạo mới cho mỗi HTTP request.

### RedisCodec tùy biến có thể thay luôn lớp JSON

Lettuce cho phép `RedisCodec<K,V>` có bốn thao tác:

```java
// Hợp đồng mô tả ý tưởng, không phải một class triển khai đầy đủ.
ByteBuffer encodeKey(K key);
K decodeKey(ByteBuffer bytes);

ByteBuffer encodeValue(V value);
V decodeValue(ByteBuffer bytes);
```

Một codec kiểu `RedisCodec<String,CartSnapshot>` có thể mã hóa key bằng UTF-8 và value bằng JSON UTF-8. Lúc đó **serializer được triển khai bên trong codec**; không cần một bước `writeValueAsString` khác ở application. Khi tự triển khai, phải đọc từ `ByteBuffer.remaining()` và tôn trọng `position/limit`, không giả định mọi `ByteBuffer` đều có mảng truy cập được qua `array()`.

Trong Spring Data Redis, `RedisSerializer<T>` lại là extension point trực tiếp cho key, value, hash key và hash value của `RedisTemplate`. Chẳng hạn, key thường dùng serializer UTF-8, còn value dùng JSON typed serializer phù hợp DTO; template đã cấu hình serializer thì application không nên tự JSON-encode thêm một lần.

```text
Sơ đồ A: Lettuce String connection
  OrderSummary -> Jackson JSON string -> Redis String codec -> bytes

Sơ đồ B: Spring Data RedisTemplate
  OrderSummary -> RedisSerializer (JSON bytes) -> Redis connection

Sơ đồ C: Lettuce custom RedisCodec<String,OrderSummary>
  OrderSummary -> custom codec (JSON bytes) -> Redis
```

Không nên vừa gọi Jackson sinh chuỗi JSON, vừa áp serializer JSON cho **chuỗi đó**: dữ liệu có thể thành một chuỗi JSON được quote/escape thêm lần nữa. Thay đổi key serializer cũng có thể khiến khóa cũ “biến mất” khỏi ứng dụng dù chúng vẫn tồn tại trong Redis, vì byte của key mới khác byte key cũ.

### Rủi ro của lựa chọn serializer

- **Java native serialization** thường không thích hợp làm format cache liên dịch vụ: phụ thuộc lớp Java, khó tương thích khi refactor và việc deserialize dữ liệu không tin cậy có nguy cơ bảo mật.
- **JSON có type metadata tùy ý** cần kiểm soát loại được phép đọc; không kích hoạt polymorphic deserialization rộng cho dữ liệu không tin cậy.
- **JSON typed theo DTO ổn định** thường dễ quan sát/migrate hơn JSON gắn tên class nội bộ; nhưng có overhead kích thước và parse.
- **MessagePack/CBOR/Protobuf/Avro** có thể tối ưu kích thước hoặc schema khi đã có yêu cầu; vẫn cần quy ước version và tương thích.

Với dữ liệu cache, có thể đổi prefix `v1` sang `v2` và để key cũ tự hết hạn. Với dữ liệu bền, đổi serializer cần kế hoạch đọc format cũ/migrate, không chỉ đổi cấu hình rồi triển khai.

## 6. Cassandra: TypeCodec cho giá trị cột CQL

Cassandra Java Driver 4.x ánh xạ từng **giá trị CQL** sang kiểu Java thông qua `TypeCodec<T>`. Driver có sẵn codec cho các CQL type quen thuộc như `text`, `bigint`, `uuid`, `timestamp`. Nó không thay thế quyết định partition key, clustering columns hay read/write consistency.

Ví dụ bảng:

```sql
CREATE TABLE orders_by_id (
    tenant_id text,
    order_id text,
    status_code text,
    total_minor_units bigint,
    currency text,
    created_at timestamp,
    PRIMARY KEY ((tenant_id, order_id))
);
```

Một adapter có thể dùng codec mặc định và converter riêng:

```java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.Row;
import java.time.Instant;

public final class CassandraOrderRowExample {
    private final CqlSession session;
    private final PreparedStatement find;
    private final OrderStatusConverter statuses = new OrderStatusConverter();

    public CassandraOrderRowExample(CqlSession session) {
        this.session = session;
        this.find = session.prepare(
            "SELECT status_code, total_minor_units, currency, created_at " +
            "FROM orders_by_id WHERE tenant_id=? AND order_id=?"
        );
    }

    public OrderView find(String tenantId, String orderId) {
        Row row = session.execute(find.bind(tenantId, orderId)).one();
        if (row == null) return null;

        return new OrderView(
            orderId,
            statuses.fromStoredCode(row.getString("status_code")),
            new Money(row.getString("currency"), row.getLong("total_minor_units")),
            row.getInstant("created_at")
        );
    }

    public record OrderView(
        String orderId, OrderStatus status, Money total, Instant createdAt
    ) {}
}
```

Tại đây, `getString`, `getLong`, `getInstant` dựa trên codec tích hợp của driver, còn `statuses.fromStoredCode` và `new Money(...)` là **conversion nghiệp vụ** sau khi đọc cột. `TypeCodec` xử lý Java ↔ giá trị CQL; adapter kết hợp nhiều cột thành object.

Khi cần codec tùy biến cho một kiểu Java phù hợp với CQL type cụ thể, có thể triển khai và đăng ký `TypeCodec<T>`. Nhưng nếu một value object có nhiều trường cần truy vấn riêng, thường dễ kiểm soát hơn khi lưu các trường thành các cột và thực hiện mapping ở adapter/Spring Data Cassandra. Đóng gói tất cả thành `blob` có thể giảm khả năng lọc/index theo cấu trúc của cột.

Lưu ý `timestamp` Cassandra được biểu diễn với độ phân giải mili giây. Chuyển một `Instant` có nano giây sang `timestamp` có thể mất phần độ chính xác nhỏ hơn mili giây; kiểm thử round-trip nên so sánh **theo độ chính xác được cam kết**, không kỳ vọng nanosecond được bảo toàn. Với `decimal`, `varint`, `uuid` hoặc collection type, phải chọn kiểu Java/codec thích hợp và kiểm tra overflow, null, thứ tự dữ liệu.

### Converter không sửa được thiết kế query sai

Nếu dữ liệu nằm trong partition `(tenant_id, order_id)`, không thể “chữa” truy vấn theo `customer_id` bằng một codec tốt hơn. Muốn có danh sách đơn theo khách và thời gian, cần table/read model và partition key phù hợp. Codec tác động định dạng **giá trị**; mô hình truy cập quyết định **vị trí và số hàng được đọc**.

## 7. Neo4j: Value và Record, không đồng nhất với MongoDB CodecRegistry

Neo4j Java Driver hỗ trợ truyền tham số thành giá trị Cypher và nhận kết quả trong `Record` chứa `Value`. Mã hóa giao thức Bolt do driver quản lý. Ứng dụng thường tự map từ `Value`/node/relationship sang DTO hoặc domain, thay vì đăng ký một codec toàn cục kiểu `Codec<Order>` cho driver.

Ví dụ query projection:

```java
import java.util.List;
import org.neo4j.driver.Driver;
import org.neo4j.driver.Record;
import org.neo4j.driver.Session;
import static org.neo4j.driver.Values.parameters;

public final class Neo4jOrderQueries {
    private final Driver driver;

    public Neo4jOrderQueries(Driver driver) {
        this.driver = driver;
    }

    public List<OrderGraphView> forCustomer(String tenantId, String customerId) {
        try (Session session = driver.session()) {
            return session.executeRead(tx -> tx.run(
                "MATCH (c:Customer {tenantId: $tenantId, id: $customerId})" +
                "-[:PLACED]->(o:Order) " +
                "RETURN o.id AS orderId, o.statusCode AS statusCode",
                parameters("tenantId", tenantId, "customerId", customerId)
            ).list(this::toView));
        }
    }

    private OrderGraphView toView(Record row) {
        return new OrderGraphView(
            row.get("orderId").asString(),
            OrderStatus.fromCode(row.get("statusCode").asString())
        );
    }

    public record OrderGraphView(String orderId, OrderStatus status) {}
}
```

`row.get(...).asString()` là chuyển từ `Value` của driver thành `String`; `OrderStatus.fromCode(...)` chuyển mã lưu trữ sang enum/domain. Hai bước có trách nhiệm khác nhau. Ví dụ bỏ qua lựa chọn database/tenant authorization chi tiết để tập trung vào mapping; production cần cố định database theo cấu hình, index/constraint phù hợp, kiểm tra null và quyền truy cập dữ liệu theo tenant.

Các thuộc tính node/relationship không nhận tùy ý một object Java phức tạp như `Money` ở dạng domain. Adapter thường chuyển thành các thuộc tính cơ bản (ví dụ `currency`, `totalMinorUnits`) hoặc dùng cơ chế property conversion của Spring Data Neo4j. Khi chuyển `Money` thành một chuỗi JSON trong một property, sẽ khó lọc/sắp xếp theo số tiền hơn cách lưu hai property có kiểu phù hợp.

Nếu dùng Spring Data Neo4j, property converter thuộc **tầng mapping của Spring**, không phải “codec Bolt” của driver. Tương tự MongoDB và Cassandra, lựa chọn converter phải phù hợp với framework thực sự truy cập database.

## 8. Thiết kế hợp đồng biểu diễn dữ liệu để deploy an toàn

Chỉ cần đổi một field code trong Java cũng có thể làm dữ liệu trước đó không đọc được nếu schema lưu trữ phụ thuộc trực tiếp vào tên lớp hoặc enum. Vì vậy, format lưu trữ là **hợp đồng tồn tại lâu hơn một lần chạy ứng dụng**.

### Các quyết định cần chốt

| Vấn đề | Câu hỏi cần trả lời | Ví dụ quy ước |
| --- | --- | --- |
| Tên field | Có được đổi khi refactor Java không? | `statusCode` giữ ổn định dù `OrderStatus` đổi tên |
| Type ID | Phân biệt các loại object bằng gì? | `type: "order_summary"` có danh sách loại cho phép |
| Schema version | Dữ liệu cũ được nhận diện và migrate thế nào? | `schemaVersion: 2`, đọc được v1 và v2 trong chuyển tiếp |
| Null/missing | Vắng field có khác giá trị null không? | Thiếu `currency` → lỗi hoặc migration có quy tắc |
| Enum | Mã lạ được xử lý ra sao? | Từ chối ở command, hiển thị fallback có kiểm soát ở query |
| Thời gian | UTC, timezone, độ chính xác nào? | ISO-8601 cho JSON; kiểm tra ms khi lưu BSON/CQL timestamp |
| Số | Long, Decimal128/decimal, floating point? | Tiền lưu minor units `long` và `currency` |
| Dữ liệu bí mật | Có log raw JSON/BSON khi decode lỗi không? | Log ID và error code, che payload nhạy cảm |
| Khóa Redis | Version hóa bytes của key thế nào? | `order-summary:v2:{tenant}:{id}` với prefix và encoding ổn định |

### Chiến lược tiến hóa schema

Giả sử dữ liệu Redis v1:

```json
{"schemaVersion":1,"id":"O-100","status":"paid"}
```

Dữ liệu v2 thêm tổng tiền:

```json
{
  "schemaVersion":2,
  "id":"O-100",
  "status":"paid",
  "total":{"currency":"VND","minorUnits":300000}
}
```

Một deserializer v2 không nên coi `total` thiếu là `0 VND` nếu điều đó làm sai báo cáo. Các lựa chọn đúng có thể là: chấp nhận kiểu v1 với `total` không có; đọc lại tổng tiền từ nguồn chuẩn; hoặc invalidation cache v1 có chủ đích. Với cache TTL ngắn, đổi key prefix có thể đơn giản hơn đọc nhiều version. Với kho dữ liệu bền, thường cần cách đọc cũ, migration theo lộ trình và khả năng rollback.

Áp dụng nguyên tắc **expand–migrate–contract** khi đổi schema lớn: triển khai reader hiểu cả định dạng cũ và mới, chuyển dữ liệu hoặc ghi song song có kiểm soát, quan sát tỷ lệ dữ liệu cũ, rồi mới bỏ hỗ trợ. Khi dùng nhiều ứng dụng/consumer khác phiên bản, phải đánh giá cả tính tương thích tiến và lùi.

## 9. Những lỗi thực tế khi thiết kế codec, serializer và converter

| Triệu chứng | Nguyên nhân khả dĩ | Cách kiểm tra và sửa |
| --- | --- | --- |
| Redis `GET` trả null sau deploy dù dữ liệu còn | Key serializer/prefix hoặc encoding đã đổi | So sánh byte của key và tên prefix trước/sau; migrate hoặc giữ backward reader |
| Chuỗi JSON sau khi đọc có dấu `\"...\"` và escape bất thường | JSON bị serialize hai lần | Xác định lần nào Jackson tạo JSON và lần nào framework serializer xử lý value |
| Lấy cột Cassandra bị lỗi codec hoặc kiểu | Kiểu Java yêu cầu không khớp CQL type/codec registry | Kiểm tra schema CQL và lời gọi `row.getXxx`, đăng ký codec đúng khi cần |
| MongoDB thiếu field sau đổi class | Mapping POJO convention/converter thay đổi tên | Kiểm tra BSON thực tế, `_id` mapping, schema version, test round-trip |
| Neo4j `asString()` thất bại | Property null/không tồn tại hoặc không có dạng string | Kiểm tra Cypher `RETURN`, `Value.isNull()`, validation rõ ràng |
| Thời gian đọc lệch vài phần nano | Database lưu thời gian theo độ phân giải thấp hơn | Xác nhận đơn vị và precision, chuẩn hóa khi so sánh |
| Tiền sai khi JSON round-trip | Dùng floating point hoặc tự đổi tiền tệ không rõ ràng | Dùng minor units/decimal đúng kiểu, lưu `currency`, kiểm tra tràn số |
| Dữ liệu cũ đọc thành enum mặc định | Converter nuốt lỗi hoặc tự dùng `UNKNOWN` cho command | Giữ quy tắc migration, từ chối command nếu trạng thái không hợp lệ |
| Lỗi out-of-memory khi lấy cache | Deserializer nhận object quá lớn hoặc cấu trúc lồng sâu | Giới hạn payload/depth, phân trang/split record, đo P99 size |
| Đổi codec làm query theo field không chạy | Trường cấu trúc thành blob/string không đánh chỉ mục được | Thiết kế lưu field có thể truy vấn riêng, đo index/query plan |

**Nguyên tắc quan sát lỗi:** thông báo lỗi phải chỉ ra kiểu, field và phiên bản schema liên quan, nhưng không log cả payload chứa thông tin cá nhân, token hay dữ liệu nhạy cảm. Khi dữ liệu không giải mã được, không âm thầm bỏ record rồi coi một truy vấn trả về “không có dữ liệu”.

## 10. Kiểm thử vòng chuyển đổi và truy vấn thật

Không chỉ thử `encode` mà còn phải thử đường đọc ngược và truy vấn trên engine tương ứng:

1. **Round-trip về ngữ nghĩa:** `decode(encode(value))` phải giữ được các thuộc tính cần thiết của value. Nếu engine giảm độ chính xác timestamp, xác định phép chuẩn hóa trước khi so sánh.
2. **Null, missing, unknown:** thử field không có, `null`, enum lạ, string rỗng, số vượt phạm vi, collection rỗng và phiên bản cũ.
3. **Kiểu và charset:** thử Unicode tiếng Việt, ký tự đặc biệt trong key, UUID, số âm nếu hợp lệ, byte không phải UTF-8 và `ByteBuffer` có `position` khác 0.
4. **Tương thích qua version:** mã mới đọc dữ liệu đã ghi từ version cũ; mã cũ đọc được dữ liệu mới trong giai đoạn rolling deploy nếu đó là yêu cầu.
5. **Cấu trúc có thể truy vấn:** dữ liệu được ghi xuống MongoDB có field/index dự kiến; Cassandra có CQL type và partition key đúng; Neo4j property có kiểu đúng; Redis có bytes/prefix/TTL đúng.
6. **Lỗi và quan sát:** thử payload bị cắt, dữ liệu không giải mã được, timeout sau ghi và client retry. Xác nhận không tạo bản ghi trùng hoặc âm thầm mất dữ liệu.
7. **Hiệu năng:** đo thời gian encode/decode, số byte, bộ nhớ cấp phát, P95/P99 khi tải đồng thời; serializer nặng có thể làm tăng CPU/GC phía Java dù truy vấn database nhanh.

### Mẫu kiểm thử converter thuần Java

```java
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class OrderStatusConverterTest {
    private final OrderStatusConverter converter = new OrderStatusConverter();

    @Test
    void roundTripEveryStatus() {
        for (OrderStatus original : OrderStatus.values()) {
            String stored = converter.toStoredCode(original);
            assertEquals(original, converter.fromStoredCode(stored));
        }
    }

    @Test
    void rejectsUnknownStatus() {
        assertThrows(IllegalArgumentException.class,
            () -> converter.fromStoredCode("archived_unknown"));
        assertThrows(IllegalArgumentException.class,
            () -> converter.fromStoredCode(null));
    }
}
```

Test converter chỉ xác minh quy tắc Java. Vẫn cần **integration test** dùng driver và database thật (hoặc Testcontainers) để bảo đảm BSON representation, Redis byte format, Cassandra CQL value hay Neo4j property được ghi/đọc đúng. Nếu lỗi phát sinh ở codec của driver, unit test converter không thể phát hiện.

### Kiểm tra toàn chuỗi với ví dụ Money

| Kho | Ghi thử | Đọc/kiểm tra | Rủi ro cần quan sát |
| --- | --- | --- | --- |
| MongoDB | `{currency:"VND", minorUnits:300000}` | Đọc BSON và map về `Money`; thử query `currency` | Schema, số nguyên, field có index |
| Redis | JSON value với schemaVersion, key phiên bản | So sánh bytes và decode typed object | Key prefix, TTL, double JSON, metadata kiểu |
| Cassandra | Hai cột `currency text`, `total_minor_units bigint` | `getString`, `getLong` rồi `new Money` | CQL type, overflow, partition phù hợp query |
| Neo4j | Hai property `currency`, `totalMinorUnits` | `Record.get(...).asString()/asLong()` rồi map | Property null, kiểu số, Cypher projection |

Đây là cùng **ý nghĩa nghiệp vụ** nhưng bốn representation khác nhau. Mục tiêu không phải làm cho dữ liệu nhị phân giống nhau ở mọi kho, mà bảo đảm ứng dụng đọc được đúng ý nghĩa và truy vấn theo cấu trúc dự kiến.

## 11. Tình huống thực hành

Một ứng dụng Java có domain `ProductPrice` gồm `productId`, `Money`, `lastUpdatedAt` và trạng thái `ACTIVE/INACTIVE`. Nguồn chính lưu MongoDB; Redis cache giá hiện tại; Cassandra lưu lịch sử thay đổi giá theo sản phẩm và ngày; Neo4j chứa quan hệ sản phẩm được mua kèm nhau để phục vụ gợi ý.

**Yêu cầu:**

1. Với mỗi kho, chỉ ra **persistence representation** và **điểm codec/serializer/converter** thực hiện mã hóa `Money` và trạng thái.
2. Trình bày format MongoDB để query theo `currency` và giá; format Redis để cache có TTL và đổi schema không làm mất khả năng đọc; CQL type cho lịch sử giá và property Neo4j dùng trong query.
3. Viết một converter `PriceStatus ↔ String` có xử lý mã không hợp lệ, không phụ thuộc driver.
4. Mô tả ba kiểm thử tối thiểu: round-trip, dữ liệu version cũ, và query/index hoặc partition trên database thật.
5. Nêu cách giữ nhất quán khi MongoDB ghi giá mới thành công nhưng Redis cache invalidation thất bại, và vì sao serializer không thể tự giải quyết vấn đề này.

**Gợi ý triển khai:** domain giữ `Money` với minor units; MongoDB có thể lưu `currency` và `minorUnits` thành field để lập chỉ mục; Redis lưu JSON typed với key có prefix/version và TTL; Cassandra lưu `productId` + bucket ngày và các cột giá phù hợp truy vấn lịch sử; Neo4j lưu giá trị kiểu property cơ bản hoặc chỉ tham chiếu sản phẩm nếu graph chủ yếu xử lý quan hệ. Converter ánh xạ trạng thái bằng mã ổn định; codec/serializer phụ trách biểu diễn tương ứng. Sau cập nhật MongoDB, có thể invalidation cache và xử lý retry/đối soát qua sự kiện bền; đọc cache phải có chính sách stale data rõ ràng. Một phép encode/decode đúng không bảo đảm hai kho được cập nhật nguyên tử.

**Điểm cần nhớ:** hãy đặt câu hỏi **“lớp này biến đổi từ kiểu nào sang kiểu nào, vì mục đích gì, tại tầng nào?”**. Codec, serializer và converter có thể chồng trách nhiệm tùy thư viện, nhưng hợp đồng dữ liệu lưu trữ, an toàn khi giải mã, tương thích phiên bản và khả năng truy vấn luôn phải được thiết kế và kiểm thử một cách tường minh.

