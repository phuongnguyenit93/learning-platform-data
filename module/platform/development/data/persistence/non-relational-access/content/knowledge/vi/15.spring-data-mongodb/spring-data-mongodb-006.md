# Converter tùy chỉnh cho đối tượng giá trị và kiểu dữ liệu đặc thù

## 1. Đặt vấn đề: Java object và BSON không luôn khớp nhau

Trong module **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS**, ứng dụng Java học cách truy cập các mô hình lưu trữ NoSQL gồm document (MongoDB), key-value (Redis), wide-column (Cassandra) và graph (Neo4j). Với **Spring Data MongoDB**, nhiều kiểu Java được ánh xạ tự động sang BSON; tuy nhiên, một số **đối tượng giá trị** (*value object*) và kiểu đặc thù đòi hỏi hợp đồng lưu trữ tường minh.

Giả sử một ứng dụng bán hàng có kiểu:

```java
record Money(String currency, long minorUnits) {}
```

Giá sản phẩm là `new Money("VND", 125000L)`. Ứng dụng không muốn dùng hai thuộc tính Java rời rạc `priceCurrency` và `priceAmount` vì chúng phải tạo thành một giá trị hợp lệ. Nhưng khi lưu vào MongoDB, đội phát triển muốn dữ liệu có dạng:

```json
{
  "_id": "p-42",
  "tenantId": "shop-7",
  "name": "Tai nghe",
  "price": {
    "currency": "VND",
    "minorUnits": 125000
  },
  "supportEmail": "help@example.test"
}
```

Yêu cầu tưởng đơn giản nhưng đặt ra nhiều quyết định:

- `Money` được lưu như một document nhúng hay một scalar?
- Đọc một document thiếu `currency` hoặc có `minorUnits` kiểu sai phải làm gì?
- Có nên lưu `EmailAddress` như String thông thường?
- Nếu dữ liệu cũ dùng `amount` thay vì `minorUnits`, ai chịu trách nhiệm đọc tương thích?
- Query và index có còn dựa trên đường dẫn `price.minorUnits` hay không?
- Nếu converter tự ý đổi kiểu số, có thể mất độ chính xác tiền tệ không?

**Custom converter** giúp định nghĩa rõ cách chuyển đổi giữa kiểu Java và biểu diễn được lưu trong MongoDB. Nó không phải giải pháp mặc định cho mọi class: trước tiên phải hiểu mapping có sẵn, khả năng của BSON và phạm vi ảnh hưởng của converter.

### 1.1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **object mapping** mặc định với **custom read/write conversion** của Spring Data MongoDB.
2. Viết `Converter<S, T>` với `@WritingConverter` và `@ReadingConverter` cho một value object.
3. Đăng ký converter qua `MongoCustomConversions` và xác minh dữ liệu BSON thực tế.
4. Đưa ra lựa chọn hợp lý cho `BigDecimal`/`Decimal128`, UUID, ngày giờ, enum và các kiểu dữ liệu đặc thù.
5. Thiết kế tương thích schema, xử lý null/missing, validate dữ liệu và tác động lên query/index.
6. Kiểm thử round-trip, migration, lỗi dữ liệu và tính đúng trong ứng dụng Java dùng Spring Data MongoDB.

## 2. Converter nằm ở đâu trong luồng Spring Data MongoDB?

Spring Data MongoDB thường dùng `MappingMongoConverter` kết hợp mapping metadata, `MongoMappingContext` và conversion infrastructure để chuyển dữ liệu giữa Java entity và BSON. MongoDB Java Driver chịu trách nhiệm với giao tiếp và các kiểu BSON; Spring Data cung cấp lớp ánh xạ phía trên.

```mermaid
flowchart LR
    A[Java entity + value objects] --> B[Spring Data mapping]
    B --> C{Có converter phù hợp?}
    C -->|Có| D[Custom WritingConverter]
    C -->|Không| E[Mapping mặc định]
    D --> F[Document / BSON-compatible value]
    E --> F
    F --> G[(MongoDB collection)]
    G --> H[BSON qua Java Driver]
    H --> I[Spring Data mapping/conversion]
    I --> J[Custom ReadingConverter hoặc mapping mặc định]
    J --> K[Java entity / DTO]
```

Sơ đồ là mô hình logic; các chi tiết codec của MongoDB Driver, mapping context và conversion service có thể phối hợp khác nhau theo kiểu dữ liệu và phiên bản. Quan trọng nhất là **converter hoạt động trong phạm vi mapping Spring Data được cấu hình**.

Ví dụ: nếu bạn gọi `mongoTemplate.save(entity)`, các converter đã đăng ký có thể được sử dụng. Nhưng nếu gọi **MongoDB Java Driver trực tiếp** qua `MongoCollection<Document>`, nó không tự biết converter riêng bạn đã cấu hình trong `MongoCustomConversions`. Không nên trộn hai cách ghi rồi kỳ vọng dữ liệu luôn cùng schema.

### 2.1. Các mức tùy biến khác nhau

| Cơ chế | Vai trò | Khi nên dùng |
|---|---|---|
| Mapping mặc định | Map thuộc tính Java thành field của document, map nested object | Domain object có cấu trúc khớp BSON |
| `@Field`, `@Id` và các annotation mapping | Đổi tên field, điều khiển một số kiểu dữ liệu/metadata | Chỉ cần thay tên, id hoặc target BSON type |
| `@Field(targetType = ...)` | Yêu cầu một BSON target type được hỗ trợ | Ví dụ BigDecimal cần Decimal128 |
| `@WritingConverter` | Định nghĩa Java value → BSON-compatible representation | Money → Document, EmailAddress → String |
| `@ReadingConverter` | Định nghĩa BSON representation → Java value | Document → Money, String → EmailAddress |
| `MongoCustomConversions` | Đăng ký converter với mapping infrastructure | Khi một hoặc nhiều kiểu cần cách lưu riêng |
| Custom Codec của MongoDB Driver | Chuyển đổi BSON ở tầng driver/codec | Khi làm việc trực tiếp với driver hoặc có yêu cầu codec-level |
| Custom repository/query | Điều khiển đường truy cập và truy vấn | Khi mapping không phải vấn đề chính |

**Converter không thay thế index, transaction hoặc authorization.** Việc lưu `Money` thành document không tạo tự động chỉ mục `price.minorUnits`, và việc encode email không tự tạo cơ chế mã hóa bảo mật.

### 2.2. Đừng viết converter khi annotation đã đủ

Ví dụ domain muốn field tên `unit_price` thay vì tên Java `price`:

```java
import org.springframework.data.mongodb.core.mapping.Field;

class ProductFields {
    @Field("unit_price")
    Money price;
}
```

Đổi tên field thường chỉ cần `@Field`. Viết một converter cho toàn `ProductFields` chỉ vì muốn rename có thể làm phức tạp mapping và bỏ qua những lợi ích như mapping metadata, nested field và quản lý `@Id`.

Một value object Java có các property bình thường cũng có thể được Spring Data ánh xạ thành embedded document **mà không cần custom converter**. Custom converter hữu ích khi cần **biểu diễn lưu trữ khác mặc định**, đọc legacy schema, áp đặt quy tắc chuyển đổi nghiêm ngặt hoặc tương tác với định dạng đặc thù.

## 3. Phân biệt hai hướng chuyển đổi

Hãy tách rõ:

- **Writing:** `Money → Document`: kiểm soát cách lưu value object vào field của BSON.
- **Reading:** `Document → Money`: tái tạo value object từ dữ liệu lưu trữ.

Trong Spring Data, converter có thể được định hướng bằng:

```java
import org.springframework.data.convert.WritingConverter;
import org.springframework.data.convert.ReadingConverter;
import org.springframework.core.convert.converter.Converter;
```

Các annotation này giúp framework hiểu **ý định chuyển đổi**, nhất là với những cặp kiểu mà cả hai phía có thể được xem là kiểu lưu trữ/native type.

### 3.1. Phân biệt annotation và implementation

```java
@WritingConverter
final class EmailToString implements Converter<EmailAddress, String> {
    @Override
    public String convert(EmailAddress value) {
        return value.value();
    }
}

@ReadingConverter
final class StringToEmail implements Converter<String, EmailAddress> {
    @Override
    public EmailAddress convert(String source) {
        return new EmailAddress(source);
    }
}
```

Đoạn trên minh họa **hướng chuyển đổi**; kiểu `EmailAddress` sẽ được định nghĩa đầy đủ ở phần sau. Converter phải được **đăng ký** với `MongoCustomConversions`; chỉ tạo class hoặc đặt `@WritingConverter` lên class chưa đảm bảo Spring Data tự tìm thấy và sử dụng nó.

### 3.2. Vì sao cần hướng tường minh?

Với `Money → Document`, domain type và BSON representation khá khác nhau. Nhưng với `String → EmailAddress`, String là một native type phổ biến ở nhiều nơi. Nếu đăng ký converter không có chiến lược rõ ràng, việc framework phân loại converter có thể gây bất ngờ trong mapping hoặc query conversion.

Quy tắc:

1. Gắn `@WritingConverter`/`@ReadingConverter` đúng hướng.
2. Không tạo converter “String → String” toàn cục để thay dữ liệu mọi field.
3. Không đăng ký cùng một cặp source/target với nhiều converter có ngữ nghĩa khác nhau rồi phụ thuộc thứ tự ngẫu nhiên.
4. Khi converter có thể ảnh hưởng nhiều loại entity, đo và kiểm thử **tất cả vị trí sử dụng kiểu tương ứng**.

## 4. Thiết kế value object trước khi viết converter

Một converter tốt bắt đầu từ **hợp đồng kiểu Java** và **hợp đồng BSON** rõ ràng.

### 4.1. Dùng biểu diễn tiền tệ tránh lỗi số thực

Một value object có thể lưu số tiền bằng **minor units** thay vì `double`. Ví dụ VND thường dùng đơn vị nhỏ nhất chính là đồng; với USD có thể chọn cent. Chính sách làm tròn và số chữ số thập phân phải xác định theo đồng tiền và nghiệp vụ.

```java
import java.util.Currency;
import java.util.Objects;

record Money(String currency, long minorUnits) {
    Money {
        Objects.requireNonNull(currency, "currency");
        Currency.getInstance(currency); // Validate mã ISO 4217.
        // Không tự cấm số âm: hoàn tiền/điều chỉnh có thể cho phép.
        // Quy tắc price >= 0 đặt ở use case cụ thể.
    }
}

record EmailAddress(String value) {
    EmailAddress {
        Objects.requireNonNull(value, "value");
        value = value.trim();
        if (value.isEmpty() || value.indexOf('@') <= 0) {
            throw new IllegalArgumentException("Invalid email address");
        }
        // Ví dụ chỉ kiểm tra tối thiểu; validation email production
        // cần quy tắc phù hợp miền nghiệp vụ.
    }
}
```

Compact constructor của Java record chuẩn hóa/kiểm tra dữ liệu trước khi object tồn tại. Custom reading converter có thể dùng constructor để **từ chối dữ liệu không hợp lệ**, thay vì cho phép một value object nửa hợp lệ đi sâu vào nghiệp vụ.

### 4.2. Định nghĩa BSON contract

Chọn một cấu trúc dễ đọc và truy vấn:

```json
{
  "price": {
    "currency": "VND",
    "minorUnits": 125000
  },
  "supportEmail": "help@example.test"
}
```

Quy tắc:

- `currency` phải là String mã tiền hợp lệ theo quy định của hệ thống.
- `minorUnits` phải được lưu thành **BSON Int64** khi dùng Java `long`; không vô tình thay thành Double.
- `supportEmail` là BSON String, không lưu nguyên một document có nội dung dư thừa nếu chỉ cần một scalar.
- Không mặc nhiên coi `null`, missing field, String rỗng và giá trị 0 là tương đương.
- Việc giữ dữ liệu có khả năng query `price.currency` hoặc `price.minorUnits` là một quyết định thiết kế schema.

**Đánh đổi:** một representation ngắn như `"125000|VND"` có thể tiết kiệm vài byte nhưng khiến việc filter/sort/range query và migration khó hơn. Value object giúp domain rõ ràng, song biểu diễn BSON vẫn cần phục vụ access pattern thực tế.

## 5. Viết converter hai chiều cho `Money`

Giả sử dự án dùng Spring Boot 3.x, Spring Data MongoDB tương thích và Java 17+. Ví dụ này sử dụng API `org.springframework.core.convert.converter.Converter` và `org.bson.Document`. Không cần đặt annotation Spring Data lên class domain `Money`.

### 5.1. Writing converter: `Money → Document`

```java
import org.bson.Document;
import org.springframework.core.convert.converter.Converter;
import org.springframework.data.convert.WritingConverter;
import java.util.Objects;

@WritingConverter
final class MoneyWriteConverter implements Converter<Money, Document> {
    @Override
    public Document convert(Money source) {
        Objects.requireNonNull(source, "source");
        return new Document("currency", source.currency())
            .append("minorUnits", source.minorUnits());
    }
}
```

Kết quả ở cấp thuộc tính:

```javascript
// Trường price được viết từ Money:
price: {
  currency: "VND",
  minorUnits: NumberLong("125000")
}
```

Trong `mongosh`, `NumberLong` giúp minh họa BSON Int64; JSON thông thường không phân biệt Int32 và Int64 bằng một literal số đơn giản. Converter ghi `long` của Java, nên cần xác minh BSON type thực tế khi có tích hợp giữa nhiều ngôn ngữ/driver.

**Tại sao không ghi `money.toString()`?** `toString()` của record là chuỗi phục vụ debug, không phải hợp đồng serialization ổn định. Sau khi đổi tên field hoặc code, một chuỗi được xây từ `toString()` có thể không parse được nữa.

### 5.2. Reading converter: `Document → Money`

```java
import org.bson.Document;
import org.springframework.core.convert.converter.Converter;
import org.springframework.data.convert.ReadingConverter;

@ReadingConverter
final class MoneyReadConverter implements Converter<Document, Money> {
    @Override
    public Money convert(Document source) {
        Object rawCurrency = source.get("currency");
        if (!(rawCurrency instanceof String currency)) {
            throw new IllegalArgumentException(
                "Money.currency must be a string");
        }

        Object rawUnits = source.get("minorUnits");
        long units;
        if (rawUnits instanceof Long number) {
            units = number;
        } else if (rawUnits instanceof Integer number) {
            // Chấp nhận dữ liệu cũ từng dùng BSON Int32.
            units = number.longValue();
        } else {
            throw new IllegalArgumentException(
                "Money.minorUnits must be BSON integer");
        }
        return new Money(currency, units);
    }
}
```

Converter được thiết kế **fail-fast**: không âm thầm chuyển `"125000"` từ String thành số, hoặc `125000.99` từ Double thành Long. Việc chấp nhận Int32 ở chiều đọc là chính sách tương thích rõ ràng; chiều ghi luôn dùng Int64. Nếu dữ liệu có nguồn ngoài hệ thống, nên ghi metric lỗi đọc và xử lý bản ghi lỗi bằng quy trình kiểm tra/migration, không log toàn bộ document chứa dữ liệu nhạy cảm.

### 5.3. Tại sao cần cả hai chiều?

Nếu chỉ có writing converter:

```text
Money(VND, 125000)
    --MoneyWriteConverter-->
{ currency: "VND", minorUnits: Int64(125000) }
```

MongoDB có thể lưu đúng, nhưng khi đọc lại kiểu `Money`, mapping mặc định có thể không dựng được đối tượng theo cùng quy tắc, hoặc xử lý dữ liệu thiếu khác với kỳ vọng.

Nếu chỉ có reading converter, dữ liệu ghi ra bằng mapping mặc định có thể dùng tên field/kiểu BSON khác. **Hai converter cần cùng một hợp đồng**; test round-trip là kiểm tra bắt buộc.

## 6. Scalar value object: `EmailAddress ↔ String`

Một value object bao bọc String thường nên giữ quy tắc validate, trong khi schema MongoDB có thể chỉ cần String để truy vấn, index và đọc từ những công cụ khác.

```java
import org.springframework.core.convert.converter.Converter;
import org.springframework.data.convert.WritingConverter;
import org.springframework.data.convert.ReadingConverter;

@WritingConverter
final class EmailWriteConverter
        implements Converter<EmailAddress, String> {
    @Override
    public String convert(EmailAddress value) {
        return value.value();
    }
}

@ReadingConverter
final class EmailReadConverter
        implements Converter<String, EmailAddress> {
    @Override
    public EmailAddress convert(String value) {
        return new EmailAddress(value);
    }
}
```

Điểm cần suy nghĩ:

- **Domain:** code Java nhận một `EmailAddress` đã được kiểm tra, không phải String tùy ý.
- **Persistence:** BSON String gọn, có thể index và query trực tiếp theo giá trị đã lưu.
- **Đọc dữ liệu cũ:** một String trống hoặc không hợp lệ khiến constructor ném lỗi; cần chiến lược migration thay vì “sửa hộ” thiếu kiểm soát.
- **Chuẩn hóa:** không nên lowercase toàn bộ địa chỉ email mà không cân nhắc phần local-part và quy tắc miền; nếu nghiệp vụ dùng email để tìm kiếm không phân biệt case, xác định khóa tìm kiếm chuẩn hóa **riêng** và chính sách uniqueness phù hợp.

Value object không tự mã hóa dữ liệu nhạy cảm. Nếu dữ liệu phải mã hóa, cần một chiến lược encryption/key management riêng. Converter chỉ biến `EmailAddress` thành String, không tạo bảo vệ ở mức storage.

## 7. Đăng ký converter bằng `MongoCustomConversions`

Tạo bean trong cấu hình Spring:

```java
import java.util.List;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.mongodb.core.convert.MongoCustomConversions;

@Configuration
class MongoConversionConfiguration {
    @Bean
    MongoCustomConversions mongoCustomConversions() {
        return new MongoCustomConversions(List.of(
            new MoneyWriteConverter(),
            new MoneyReadConverter(),
            new EmailWriteConverter(),
            new EmailReadConverter()
        ));
    }
}
```

Khi sử dụng Spring Boot auto-configuration/Spring Data MongoDB theo cách chuẩn, bean này được tích hợp vào converter infrastructure mà `MongoTemplate` và các repository sử dụng. Nếu dự án **tự tạo `MappingMongoConverter`, `MongoTemplate` hoặc `MongoDatabaseFactory`** với cấu hình riêng, cần bảo đảm bean custom conversions thực sự được dùng.

**Quan trọng:** không tạo một `ConversionService` rời rạc rồi cho rằng nó đã được áp dụng cho MongoDB mapping. Đường đăng ký dành riêng cho Spring Data MongoDB là `MongoCustomConversions` và cách cấu hình converter/adapter theo phiên bản đang sử dụng. Các overload/builder API có thể thay đổi giữa Spring Data MongoDB 3.x và 4.x, nên kiểm tra dependency hiện hữu khi đưa code vào dự án thực.

### 7.1. Có cần register như Spring `@Component` không?

Đặt `@Component` lên class implementing `Converter` có thể giúp Spring tạo bean, nhưng **không phải mọi converter bean tự động trở thành MongoDB custom converter trong mọi cấu hình**. Ở ví dụ này, việc đăng ký trong `MongoCustomConversions` là tường minh, có thể review và kiểm thử.

Không vừa đăng ký trực tiếp trong danh sách vừa đưa cùng class vào cơ chế auto-discovery khác mà không hiểu thứ tự converter. Khi hai converter đụng cùng cặp kiểu nguồn/đích, kết quả chọn converter dễ khó đoán và có thể thay đổi sau nâng cấp framework.

### 7.2. Giữ các conversion mặc định

Spring Data MongoDB có các converter/type metadata sẵn có cho nhiều kiểu phổ biến, ví dụ String, một số kiểu số/ngày giờ, ObjectId hoặc giá trị BSON native. Một cấu hình custom đúng không nên tùy tiện thay toàn bộ `MappingMongoConverter` bằng một object mới thiếu mapping context, type mapper, codec/driver configuration hoặc converter mặc định.

Nếu dùng auto-configuration, ưu tiên **mở rộng đúng chỗ bằng bean `MongoCustomConversions`**. Với một cấu hình rất tùy biến, xác minh cả entity cơ bản, ID, date/time, enum và nested property sau khi tích hợp.

## 8. Gắn converter vào entity thực tế

Định nghĩa entity lưu trong collection `catalog_products`:

```java
import org.springframework.data.mongodb.core.mapping.Document;
import org.springframework.data.mongodb.core.mapping.MongoId;
import org.springframework.data.mongodb.core.mapping.FieldType;

@Document("catalog_products")
record CatalogProduct(
    @MongoId(FieldType.STRING) String id,
    String tenantId,
    String name,
    Money price,
    EmailAddress supportEmail
) {}
```

Ví dụ dùng `@MongoId(FieldType.STRING)` để lưu ID chuỗi dưới dạng String một cách tường minh. Điều này tránh sự nhập nhằng có thể phát sinh nếu dùng cơ chế mapping ID tự nhận diện chuỗi 24 ký tự hex thành BSON ObjectId trong những trường hợp thích hợp. Không trộn tùy ý _id kiểu String và ObjectId trong cùng tập dữ liệu rồi kỳ vọng mọi query theo ID luôn khớp.

Thử ghi bằng `MongoTemplate`:

```java
import org.springframework.data.mongodb.core.MongoTemplate;

CatalogProduct product = new CatalogProduct(
    "p-42",
    "shop-7",
    "Tai nghe",
    new Money("VND", 125000L),
    new EmailAddress("help@example.test")
);

mongoTemplate.save(product);

CatalogProduct restored =
    mongoTemplate.findById("p-42", CatalogProduct.class);

if (restored == null) {
    throw new IllegalStateException("Product not found after save");
}

if (!product.price().equals(restored.price())) {
    throw new IllegalStateException("Money round-trip mismatch");
}
```

Giả định `mongoTemplate` đã cấu hình kết nối MongoDB và bean custom conversions, còn collection có quyền đọc/ghi. Java record có constructor chính để Spring Data xây lại object; khi dùng entity mutable, constructor selection và property access có thể khác.

**Đừng chỉ nhìn object Java sau khi đọc lại.** Có thể một cặp converter cùng sai nhưng round-trip vẫn trả cùng giá trị trong Java. Phải xem **BSON thực tế** để xác minh schema được lưu như hợp đồng đã chọn.

### 8.1. Kiểm tra dữ liệu thô bằng MongoDB Driver

```java
import com.mongodb.client.model.Filters;
import org.bson.Document;

Document raw = mongoTemplate.getCollection("catalog_products")
    .find(Filters.eq("_id", "p-42"))
    .first();

if (raw == null) {
    throw new IllegalStateException("Raw document not found");
}

Object rawPrice = raw.get("price");
if (!(rawPrice instanceof Document priceDocument)) {
    throw new IllegalStateException("price must be a BSON document");
}

Object rawUnits = priceDocument.get("minorUnits");
if (!(rawUnits instanceof Long) || !rawUnits.equals(125000L)) {
    throw new IllegalStateException("price.minorUnits must be Int64");
}

if (!(raw.get("supportEmail") instanceof String)) {
    throw new IllegalStateException("supportEmail must be BSON String");
}
```

Đọc qua `getCollection(...)` trả về `Document` thô: đó là cách kiểm tra representation của driver, **không có nghĩa Java Driver tự áp dụng `MoneyReadConverter`**. Mọi query ở ví dụ đều cần điều kiện quyền/tenant thích hợp khi chuyển thành API production.

### 8.2. Trường null, missing và kiểu dữ liệu sai

Giả sử document cũ thiếu `price`:

```json
{
  "_id": "p-legacy",
  "tenantId": "shop-7",
  "name": "Sản phẩm cũ",
  "supportEmail": "legacy@example.test"
}
```

Mapping có thể cung cấp `null` cho `price` tùy entity/constructor và cách dữ liệu tồn tại. **Converter `Document → Money` không thể kiểm tra một `Document` vốn không có**, vì nó chỉ nhận được source khi có giá trị cần chuyển đổi. Nếu `price` là bắt buộc trong business domain, phải:

- Đặt quy tắc validation ở constructor/entity hoặc application service.
- Xác định giá trị mặc định được phép **theo nghiệp vụ**, không âm thầm coi thiếu `price` là 0.
- Có migration hoặc cơ chế từ chối/quarantine các bản ghi cũ không hợp lệ.

Tương tự, một document có `price.currency` nhưng thiếu `minorUnits` phải tạo lỗi đọc hoặc được xử lý bằng chính sách tương thích đã định. Không dùng catch-all rồi trả `Money("VND", 0)` vì có thể biến dữ liệu lỗi thành giá hàng bằng 0.

## 9. Query và index thay đổi theo biểu diễn BSON

Khi `Money` được lưu thành document nhúng, những field truy vấn hữu ích có thể là:

```javascript
db.catalog_products.find({
  tenantId: "shop-7",
  "price.currency": "VND",
  "price.minorUnits": { $gte: NumberLong("100000") }
});
```

Với Spring Data:

```java
import org.springframework.data.mongodb.core.query.Criteria;
import org.springframework.data.mongodb.core.query.Query;

Query query = Query.query(
    Criteria.where("tenantId").is("shop-7")
        .and("price.currency").is("VND")
        .and("price.minorUnits").gte(100000L));

List<CatalogProduct> results =
    mongoTemplate.find(query, CatalogProduct.class);
```

**Lưu ý:** cách Spring Data mapping chuyển field path và query value có thể phụ thuộc custom conversion/type metadata. Khi coi `Money` là một kiểu chuyển đổi riêng, đừng mặc định framework biết mọi nested property cho query/aggregation/projection như một embedded entity thông thường. Cần kiểm tra lệnh thực tế và dùng mapping phù hợp với **BSON path đã lưu**; với kiểu rất đặc thù, có thể cần API/native query cụ thể.

Chỉ mục ứng với truy vấn có thể được tạo tường minh:

```java
import org.springframework.data.domain.Sort.Direction;
import org.springframework.data.mongodb.core.index.Index;

mongoTemplate.indexOps("catalog_products").ensureIndex(
    new Index()
        .on("tenantId", Direction.ASC)
        .on("price.currency", Direction.ASC)
        .on("price.minorUnits", Direction.ASC)
);
```

Ví dụ này minh họa index phục vụ filter theo tenant/currency và range theo số tiền; hiệu quả thật phải kiểm chứng qua kế hoạch thực thi (`explain`), cardinality, sort và workload. **Converter không tự tạo index**. Ngoài ra, những annotation đặt trên property **bên trong value object đã được coi như custom-converted type** có thể không được xử lý giống nested mapped entity khi tạo index tự động.

### 9.1. So sánh cả value object với query theo field

Nếu query so sánh trực tiếp `price = new Money("VND", 125000L)`, Spring Data có thể chuyển value sang Document theo writing converter. Nhưng so sánh **toàn bộ document** trong MongoDB còn phụ thuộc cấu trúc và thứ tự field khi xét equality. Khi cần range/equality theo một thuộc tính cụ thể, hãy ưu tiên query trực tiếp trên những BSON field được định nghĩa ổn định.

Nếu quyết định thay representation từ:

```json
{"price":{"currency":"VND","minorUnits":125000}}
```

sang:

```json
{"price":{"ccy":"VND","units":125000}}
```

thì **index, query, aggregation, migration và mọi service đọc dữ liệu** có thể phải thay đổi. Converter không làm MongoDB tự hiểu hai tên field là một.

## 10. Những kiểu đặc thù: BigDecimal, Decimal128, UUID và ObjectId

Không phải kiểu dữ liệu đặc thù nào cũng cần tự viết converter. Nhiều trường hợp MongoDB Driver và Spring Data đã cung cấp cơ chế phù hợp, chỉ cần **chọn biểu diễn chính xác**.

### 10.1. BigDecimal và BSON Decimal128

Tiền tệ hoặc số đo có phần thập phân không nên lưu bằng `double` nếu nghiệp vụ yêu cầu so sánh thập phân chính xác. MongoDB hỗ trợ BSON `Decimal128`; Spring Data MongoDB cho phép yêu cầu kiểu đích này bằng annotation:

```java
import java.math.BigDecimal;
import org.springframework.data.mongodb.core.mapping.Document;
import org.springframework.data.mongodb.core.mapping.Field;
import org.springframework.data.mongodb.core.mapping.FieldType;

@Document("invoice_lines")
class InvoiceLine {
    @Field(targetType = FieldType.DECIMAL128)
    private BigDecimal unitPrice;

    // Constructor, getters và các field khác được lược bỏ.
}
```

Với một property như trên, thường **không cần** viết `Converter<BigDecimal, Decimal128>` chỉ để yêu cầu Decimal128. Có thể dùng annotation và kiểm tra giá trị BSON thật.

Lưu ý:

- Decimal128 có phạm vi số mũ và **độ chính xác hữu hạn** (tối đa 34 chữ số thập phân có nghĩa). Không phải mọi `BigDecimal` đều biểu diễn được mà không lỗi/điều chỉnh.
- Quy tắc `scale`, precision, rounding và giá trị âm thuộc hợp đồng nghiệp vụ. Converter không được tự làm tròn âm thầm.
- Nếu một số document cũ lưu số tiền dưới dạng String hoặc Double, **đổi annotation không tự migration dữ liệu cũ**. Cần test việc đọc hỗn hợp kiểu và chính sách chuyển đổi có kiểm soát.
- `minorUnits` dạng Int64 phù hợp khi lượng tiền nằm trong phạm vi long và đơn vị nhỏ nhất được xác định. Decimal128 phù hợp với một số bài toán cần số thập phân/phạm vi giá trị rộng hơn. Lựa chọn cần thống nhất giữa dịch vụ đọc/ghi.

Ví dụ native driver với Decimal128:

```java
import java.math.BigDecimal;
import org.bson.types.Decimal128;

BigDecimal amount = new BigDecimal("1250.75");
Decimal128 bsonValue = new Decimal128(amount);
BigDecimal restored = bsonValue.bigDecimalValue();
```

Đoạn này minh họa kiểu BSON, **không yêu cầu đăng ký converter Spring Data** để gọi API native của driver.

### 10.2. UUID: vấn đề binary subtype và biểu diễn nhất quán

MongoDB có BSON Binary với các subtype; UUID từng có những **legacy representations** khác nhau tùy driver và ngôn ngữ. Một `java.util.UUID` trong Java có thể cần cấu hình `UuidRepresentation` ở MongoDB Java Driver theo phiên bản:

```java
import com.mongodb.MongoClientSettings;
import org.bson.UuidRepresentation;

MongoClientSettings settings = MongoClientSettings.builder()
    .uuidRepresentation(UuidRepresentation.STANDARD)
    // Các thành phần connection, credential, TLS... phải được cấu hình
    // phù hợp từ môi trường; ví dụ chỉ minh họa representation.
    .build();
```

Không tự viết converter UUID → String chỉ vì chưa rõ lỗi subtype. Trước hết kiểm tra dữ liệu đang lưu là UUID Binary hay String, version của driver, Java codec và hệ thống ngoài cùng đọc. **Đổi representation của client không chuyển đổi các document cũ**, thậm chí có thể khiến cùng UUID được đọc sai nếu lịch sử lưu legacy binary.

Nếu nghiệp vụ chọn lưu UUID thành String để dễ trao đổi đa ngôn ngữ, đó là một **quyết định schema**; phải tính đến index size, query và migration. Nếu chọn Binary subtype 4, giữ nó nhất quán giữa các service.

### 10.3. ObjectId và định danh domain

`ObjectId` là kiểu BSON có hỗ trợ native từ driver và Spring Data. Nó không đồng nghĩa với ID nghiệp vụ như `OrderId` hoặc `ProductCode`.

Có hai hướng:

1. Dùng `ObjectId` hoặc String theo chính sách `@Id`/`@MongoId` do framework hỗ trợ, không viết converter riêng nếu không cần.
2. Dùng value object `ProductCode(String value)` nếu domain cần enforce định dạng/uniqueness; chọn biểu diễn String hoặc một BSON type khác bằng converter **có chủ đích**.

Quan trọng: khi chuyển từ String sang ObjectId, query theo `_id` phải dùng **đúng BSON type**. Một chuỗi trông giống ObjectId nhưng được lưu là String sẽ không tự bằng một ObjectId tương ứng. Không trộn nhiều representation trong cùng collection khi chưa có kế hoạch migration.

## 11. Ngày giờ và múi giờ: khi một BSON Date không đủ

BSON Date lưu mốc thời gian theo milliseconds từ Unix epoch, không giữ tên timezone và không giữ nanoseconds như `Instant` của Java có thể biểu diễn. Với nhiều use case, lưu một `Instant` duy nhất là đủ; không cần custom converter.

Nhưng nếu domain phải giữ **cả instant và vùng giờ IANA** vì cần tính lịch tương lai theo múi giờ của người dùng, một BSON Date đơn lẻ không thể biểu diễn đủ ý nghĩa.

Ví dụ lịch hẹn có kiểu Java `ZonedDateTime`; mong muốn lưu:

```json
{
  "appointmentAt": {
    "utcInstant": {"$date": "2026-11-29T03:30:00Z"},
    "zoneId": "Asia/Ho_Chi_Minh"
  }
}
```

Trong JSON trên, `{"$date": ...}` là **Extended JSON** minh họa một BSON Date, không phải nested document bắt buộc phải tự tạo nguyên dạng `$date`. MongoDB Driver thực sự sẽ lưu `java.util.Date` như BSON Date.

### 11.1. Converter cho `ZonedDateTime`

```java
import java.time.ZoneId;
import java.time.ZonedDateTime;
import java.util.Date;
import org.bson.Document;
import org.springframework.core.convert.converter.Converter;
import org.springframework.data.convert.WritingConverter;
import org.springframework.data.convert.ReadingConverter;

@WritingConverter
final class ZonedDateTimeWriteConverter
        implements Converter<ZonedDateTime, Document> {
    @Override
    public Document convert(ZonedDateTime source) {
        return new Document("utcInstant", Date.from(source.toInstant()))
            .append("zoneId", source.getZone().getId());
    }
}

@ReadingConverter
final class ZonedDateTimeReadConverter
        implements Converter<Document, ZonedDateTime> {
    @Override
    public ZonedDateTime convert(Document source) {
        Object instantValue = source.get("utcInstant");
        Object zoneValue = source.get("zoneId");
        if (!(instantValue instanceof Date date)
                || !(zoneValue instanceof String zoneId)) {
            throw new IllegalArgumentException(
                "Invalid ZonedDateTime BSON representation");
        }
        return ZonedDateTime.ofInstant(
            date.toInstant(), ZoneId.of(zoneId));
    }
}
```

Đây là một **lựa chọn representation tùy chỉnh**, không phải mặc định của Spring Data. Nếu sử dụng, đăng ký cặp converter trong `MongoCustomConversions` và kiểm thử các trường hợp DST/múi giờ theo nghiệp vụ.

Những giới hạn phải công bố:

- `Date.from(Instant)` chỉ đưa timestamp xuống **độ chính xác mili giây** của BSON Date. Đừng hứa round-trip chính xác từng nanosecond.
- `ZoneId` bảo toàn tên vùng giờ nhưng quy tắc DST của vùng có thể thay đổi theo cơ sở dữ liệu timezone của môi trường.
- Nếu chỉ lưu offset `+07:00`, bạn có thể làm mất thông tin vùng giờ như `Asia/Ho_Chi_Minh`; chúng không tương đương đối với lịch tương lai ở nơi có DST.
- Nếu ứng dụng chỉ cần timestamp để audit/so sánh, `Instant` hoặc BSON Date thường đơn giản hơn.
- Khi query theo thời gian thực, index `appointmentAt.utcInstant` thay vì so sánh lexicographic chuỗi timezone.

### 11.2. LocalDateTime thường thiếu ngữ cảnh

`LocalDateTime` **không mang timezone/offset**. Không nên tùy tiện coi mọi `LocalDateTime` lấy từ client là UTC. Nếu Spring Data/driver dùng conversion có phụ thuộc timezone mặc định của JVM hoặc codec, thay đổi cấu hình máy có thể làm cùng giá trị domain được lưu thành instant khác.

Chọn quy tắc rõ:

| Nhu cầu | Kiểu/representation nên cân nhắc |
|---|---|
| Thời điểm xảy ra event tuyệt đối | `Instant` → BSON Date |
| Một ngày trên lịch không gắn thời điểm cụ thể | `LocalDate` với biểu diễn có hợp đồng |
| Lịch hẹn theo vùng giờ người dùng | `ZonedDateTime` hoặc object chứa local time + ZoneId + policy DST |
| Số nanoseconds quan trọng | Representation riêng hoặc trường bổ sung; không chỉ BSON Date |

Custom converter cần định nghĩa **chính xác điều gì bị mất hay được giữ**, thay vì chỉ làm cho object Java “không báo lỗi khi save”.

## 12. Dữ liệu nhiều phiên bản và converter đọc tương thích

Một hệ chạy lâu có thể có nhiều phiên bản lưu của cùng một value object:

```javascript
// Dữ liệu cũ (v1):
price: { currency: "VND", amountMinor: NumberInt(125000) }

// Dữ liệu mới (v2):
price: { currency: "VND", minorUnits: NumberLong("125000") }
```

Khi triển khai rolling upgrade, version ứng dụng mới phải biết những document v1 còn tồn tại. Chỉ thay writing converter để ghi field mới sẽ khiến reading converter cũ thất bại nếu nó chỉ chấp nhận `minorUnits`.

### 12.1. Đọc cả hai phiên bản nhưng ghi một phiên bản

Một chiến lược là cập nhật **chính `MoneyReadConverter` đã đăng ký**:

```java
@ReadingConverter
final class MoneyReadConverter implements Converter<Document, Money> {
    @Override
    public Money convert(Document source) {
        String currency = source.getString("currency");
        if (currency == null) {
            throw new IllegalArgumentException("Missing currency");
        }

        boolean hasNewField = source.containsKey("minorUnits");
        boolean hasOldField = source.containsKey("amountMinor");
        if (hasNewField == hasOldField) {
            // Cả hai cùng có hoặc cả hai cùng thiếu: không rõ schema.
            throw new IllegalArgumentException("Ambiguous money schema");
        }

        Object raw = hasNewField
            ? source.get("minorUnits")
            : source.get("amountMinor");

        final long minorUnits;
        if (raw instanceof Long value) {
            minorUnits = value;
        } else if (raw instanceof Integer value) {
            minorUnits = value.longValue();
        } else {
            throw new IllegalArgumentException("Invalid minor units type");
        }
        return new Money(currency, minorUnits);
    }
}
```

Code này là **phiên bản thay thế** của reading converter mục 5. **Không đăng ký đồng thời hai `Converter<Document, Money>`** rồi kỳ vọng framework tự chọn theo nội dung document.

Việc cấm document có cả hai field là một chính sách minh bạch để tránh dữ liệu mâu thuẫn. Nếu dự án muốn ưu tiên v2 khi cả hai field có mặt, phải đặc tả rõ và xử lý việc làm sạch legacy field. Không tự thay field thiếu bằng giá trị 0.

### 12.2. Quy trình migration an toàn

Một quy trình thường dùng:

1. **Inventory:** đo số document v1/v2 và những bản ghi không hợp lệ; ghi nhận các consumer ngoài Java đang dùng schema.
2. **Expand reader:** triển khai bản đọc được cả v1 và v2 trong tất cả service cần thiết.
3. **Write v2:** chuyển writing converter sang representation mới khi reader đã tương thích.
4. **Backfill:** cập nhật dần document v1 thành v2 bằng job có checkpoint, giới hạn tốc độ, idempotency và metric lỗi.
5. **Verify:** so sánh count, dữ liệu mẫu, index/query plan và tính đúng của các luồng đọc.
6. **Contract:** chỉ bỏ nhánh đọc v1 sau khi chắc chắn không còn writer/reader phụ thuộc.

Với rollback ứng dụng, đừng quên version cũ có thể **không đọc được dữ liệu v2 mới ghi**. Rollout phải xem xét khả năng đọc hai chiều giữa các phiên bản, đặc biệt khi nhiều instance Java hoạt động đồng thời.

### 12.3. Giới hạn của việc “nhét migration vào converter”

Reading converter nên **thuần**, không thực hiện ghi update/migration ngay trong `convert(...)`:

- Phép đọc trở thành thao tác có side effect, khó dự đoán khi một document được đọc nhiều lần.
- Có nguy cơ recursion, deadlock hoặc conflict nếu converter gọi repository khác.
- Có thể phát sinh transaction/permission ngoài mong đợi trong một luồng chỉ đọc.
- Khó test và quan sát tiến độ migration.

Cho phép converter **diễn giải** legacy schema và trả value object; dùng **migration job riêng** để cập nhật database, rồi gỡ hỗ trợ cũ theo kế hoạch.

## 13. Converter không phải nơi xử lý mọi hành vi của entity

Một custom converter được đăng ký có thể có ảnh hưởng rộng hơn một method trong repository. Trước khi viết converter cho một **entity lớn**, hãy hỏi liệu yêu cầu có thể được biểu diễn bằng một công cụ hẹp hơn không.

### 13.1. So sánh với entity callback và mapping event

| Công cụ | Phạm vi phù hợp | Ví dụ |
|---|---|---|
| Custom read/write converter | Chuyển **kiểu dữ liệu** và representation BSON | Money ↔ Document |
| `@Field`/`@MongoId` | Mapping property và định danh | Field `product_code` hoặc ID String |
| Spring Data entity callback | Chuẩn bị/kiểm tra entity ở một bước lifecycle mapping | Điền audit metadata hoặc validate trước convert/save theo hợp đồng |
| Domain service | Logic nghiệp vụ và bất biến | Không cho price âm, không cho currency không được hỗ trợ |
| Repository/template query | Tối ưu/filter/sort/aggregate dữ liệu | Query theo `price.currency` và `price.minorUnits` |
| Migration job | Thay đổi dữ liệu đã tồn tại trong database | Đổi `amountMinor` thành `minorUnits` |
| Driver Codec | Chuyển đổi ở tầng driver khi code dùng native driver | Xử lý một POJO trực tiếp ngoài Spring Data mapping |

**Converter nên có trách nhiệm nhỏ và xác định.** Một converter cho `Money` không nên gọi HTTP tỷ giá, đọc config động theo request, tạo UUID ngẫu nhiên hoặc sử dụng repository khác để lấy dữ liệu bổ sung. Những hành vi như vậy khiến cùng BSON có thể tạo ra Java value khác nhau tùy thời điểm, khó chạy batch/migration và khó phân tích lỗi.

### 13.2. Vì sao không converter cả root entity để “kiểm soát mọi thứ”?

Nếu viết một `Converter<CatalogProduct, Document>` cho toàn entity, bạn có thể phải tự chịu trách nhiệm với:

- Ánh xạ `_id` và loại dữ liệu ObjectId/String.
- `@Version`/optimistic locking và audit metadata theo cách framework đang sử dụng.
- Field naming, nested mapping, type aliases và discriminator như `_class` nếu ứng dụng có polymorphism.
- Các property mới được thêm vào entity.
- Đọc projection/partial entity.
- Các query dùng mapped properties và update trên field.

Như vậy, một thay đổi đơn giản ở `Money` có thể lan ra toàn `CatalogProduct`. **Ưu tiên converter ở phạm vi value object** khi chỉ representation của value object cần tùy biến. Nếu có một lý do chính đáng để converter cả entity, phải kiểm thử toàn bộ các trách nhiệm mapping mà framework không còn xử lý như trước.

### 13.3. Không đánh đồng converter Spring Data với Jackson

Ứng dụng REST thường có hai lớp serialization:

```mermaid
flowchart TD
    A[HTTP JSON request/response] --> B[Jackson / API DTO]
    B --> C[Application domain]
    C --> D[Spring Data MongoDB converters]
    D --> E[(MongoDB BSON)]
```

Một converter `Money → Document` đăng ký trong `MongoCustomConversions` **không tự điều khiển JSON HTTP** của Jackson. Ngược lại, một `@JsonCreator` hoặc `JsonSerializer` không tự khiến Spring Data MongoDB lưu đúng BSON schema bạn mong muốn.

Ví dụ:

```json
{
  "price": {
    "amount": "125000",
    "currency": "VND"
  }
}
```

đây có thể là **API DTO JSON** với giá trị thập phân dạng chuỗi cho client, trong khi MongoDB lưu `price.minorUnits` như Int64. Tách hai hợp đồng cho phép thay đổi API mà không buộc đổi schema MongoDB, miễn tầng mapping/application chuyển đổi tường minh.

## 14. Bảo mật, hiệu năng và hành vi lỗi của converter

### 14.1. Converter có nên mã hóa dữ liệu?

Có thể viết converter biến một value object thành ciphertext, nhưng **việc có mã hóa thực sự an toàn không thể đánh giá chỉ bằng interface Converter**. Cần:

- Key management và rotation; không hardcode key trong converter.
- Phân biệt random encryption với deterministic/queryable encryption và hệ quả đối với filter/index.
- Xác định authentication/integrity của ciphertext, version thuật toán và migration key cũ.
- Ngăn ghi plaintext vào log/exception và dữ liệu backup.
- Kiểm tra các khả năng MongoDB Client-Side Field Level Encryption/Queryable Encryption nếu phù hợp, thay vì tự thiết kế hệ mã hóa.

Nếu chỉ cần không trả `supportEmail` ra API, đó là **bài toán authorization/projection**, không phải lý do để viết một converter “mã hóa giả” dùng Base64. Base64 encoding không phải encryption.

### 14.2. Thread safety và chi phí chuyển đổi

Các converter thường là bean được framework dùng lặp lại qua nhiều request. Vì thế:

- Nên **stateless** hoặc chỉ chứa dependency an toàn cho concurrency.
- Không giữ giá trị request hiện tại trong mutable field của converter.
- Không dùng `SimpleDateFormat` shared không được đồng bộ hoặc cache map mutable tùy tiện.
- Không thực hiện network I/O hay truy vấn database trong `convert(...)`.
- Giữ conversion deterministic và rẻ; nếu giá trị có thể rất lớn, đánh giá memory allocations và BSON size.

Một converter phức tạp có thể được gọi trên **hàng nghìn document** khi `find` trả trang lớn. Mỗi lần tạo object/parse số/giải mã nặng làm tăng CPU, GC và p95 latency. Nếu schema có kiểu BSON native đã đáp ứng yêu cầu, thường nên dùng mapping mặc định hoặc annotation để giảm rủi ro.

### 14.3. Phân loại lỗi conversion

| Tình huống | Cách ứng dụng nên xử lý |
|---|---|
| Dữ liệu BSON thiếu field bắt buộc | Lỗi dữ liệu/migration hoặc validation; không âm thầm thay bằng 0 |
| Field tiền có kiểu Double thay vì Int64/Decimal128 | Từ chối hoặc migration theo quy tắc số học đã duyệt |
| Currency code không hợp lệ | Ghi metric, quarantine/repair; không tự chuyển thành một currency khác |
| UUID binary legacy không đọc được | Xác định representation/schema cũ, migration và kiểm thử |
| ZonedDateTime có ZoneId không hợp lệ | Từ chối dữ liệu hoặc quy trình repair có kiểm toán |
| Dữ liệu do client gửi không hợp lệ | Validate trước write; phản hồi lỗi input phù hợp |
| Converter bug sau deploy | Rollback/change theo quy trình migration, không “sửa” trực tiếp dữ liệu production tùy tiện |

Spring Data có thể bọc lỗi converter trong exception của mapping/conversion framework. **Không nên để controller trả raw stack trace** hoặc in toàn bộ BSON document. Log những thông tin tối thiểu như logical entity, field path, schema version, error category và một ID an toàn để phục vụ sửa chữa.

### 14.4. Converter có thể ảnh hưởng đến các luồng khác

Một value object `Money` có thể xuất hiện trong Product, Order, Invoice và Promotion. Đăng ký converter theo cặp `Money ↔ Document` có phạm vi **theo kiểu dữ liệu**, không phải “chỉ riêng property Product.price”. Khi sửa representation, mọi entity dùng Money có thể bị ảnh hưởng.

Nếu hai collection cần **hai representation khác nhau của cùng `Money`** (ví dụ Product dùng `minorUnits` nhưng một archive legacy dùng String), không nên cố gắng cài một converter toàn cục đoán “đang đọc collection nào” từ thread-local hoặc ambient context. Các hướng tốt hơn:

1. Chuẩn hóa schema dùng chung khi có thể.
2. Đặt một **wrapper type riêng** cho legacy representation, ví dụ `LegacyMoneyValue`.
3. Sử dụng DTO/adapter riêng để đọc dữ liệu cũ.
4. Chuyển đổi dữ liệu bằng migration thay vì duy trì mã phức tạp vĩnh viễn.

## 15. Kiểm thử converter: từ unit đến BSON thực tế

Kiểm thử một converter chỉ bằng `converter.convert(...)` là cần thiết nhưng chưa đủ. Phải chứng minh **Spring Data đã đăng ký và sử dụng đúng converter** khi save/read document, đồng thời query/index vẫn đúng.

### 15.1. Unit test của cặp Money converter

```java
import static org.junit.jupiter.api.Assertions.*;
import org.bson.Document;
import org.junit.jupiter.api.Test;

class MoneyConverterUnitTest {
    @Test
    void writesInt64AndReadsTheSameMoney() {
        Money input = new Money("VND", 125000L);
        Document stored = new MoneyWriteConverter().convert(input);

        assertEquals("VND", stored.getString("currency"));
        assertInstanceOf(Long.class, stored.get("minorUnits"));
        assertEquals(125000L, stored.getLong("minorUnits"));
        assertEquals(input, new MoneyReadConverter().convert(stored));
    }

    @Test
    void rejectsFloatingPointMoney() {
        Document invalid = new Document("currency", "VND")
            .append("minorUnits", 125000.75);

        assertThrows(IllegalArgumentException.class,
            () -> new MoneyReadConverter().convert(invalid));
    }
}
```

**Lưu ý:** test trên áp dụng cho `MoneyReadConverter` ở mục 5. Nếu bạn đã thay nó bằng phiên bản đọc schema v1/v2 ở mục 12, các unit test vẫn cần nhất quán với quy tắc mới; thêm test v1, cả hai field cùng tồn tại và cả hai cùng thiếu.

### 15.2. Integration test với Spring Data MongoDB

Ví dụ dùng Spring Boot test slice, JUnit 5 và một MongoDB **test instance riêng**:

```java
import static org.junit.jupiter.api.Assertions.*;
import java.util.UUID;
import org.bson.Document;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.data.mongo.DataMongoTest;
import org.springframework.context.annotation.Import;
import org.springframework.data.mongodb.core.MongoTemplate;

@DataMongoTest
@Import(MongoConversionConfiguration.class)
class MongoValueObjectIntegrationTest {
    @Autowired MongoTemplate mongoTemplate;

    @Test
    void roundTripsThroughSpringDataAndActualBson() {
        String id = "conversion-" + UUID.randomUUID();
        CatalogProduct product = new CatalogProduct(
            id, "shop-7", "Tai nghe",
            new Money("VND", 125000L),
            new EmailAddress("help@example.test"));

        try {
            mongoTemplate.save(product);

            Document stored = mongoTemplate
                .getCollection("catalog_products")
                .find(new Document("_id", id)).first();
            assertNotNull(stored);
            Document price = (Document) stored.get("price");
            assertEquals("VND", price.getString("currency"));
            assertInstanceOf(Long.class, price.get("minorUnits"));
            assertEquals("help@example.test",
                stored.getString("supportEmail"));

            CatalogProduct restored =
                mongoTemplate.findById(id, CatalogProduct.class);
            assertNotNull(restored);
            assertEquals(product.price(), restored.price());
            assertEquals(product.supportEmail(), restored.supportEmail());
        } finally {
            mongoTemplate.getCollection("catalog_products")
                .deleteOne(new Document("_id", id));
        }
    }
}
```

Thực thi test cần dependency test của Spring Boot và một MongoDB instance đã cấu hình, có thể do Testcontainers hoặc hạ tầng test cấp; `@DataMongoTest` tự nó **không bảo đảm** có một MongoDB server thực đang chạy. Không chạy test này trên database production. Khi dùng cấu hình ứng dụng có nhiều database/custom factories, kiểm tra test slice có import đúng `MongoCustomConversions` và mapping setup của production.

### 15.3. Ma trận kiểm thử cần có

| Nhóm test | Trường hợp | Kỳ vọng |
|---|---|---|
| Round-trip | Money → MongoDB → Money | Currency và minorUnits giữ nguyên |
| BSON contract | Value Java long | Field lưu BSON Int64, không phải String/Double |
| Scalar wrapper | EmailAddress | Field lưu BSON String, đọc lại value object |
| Missing/null | Không có price, price = null | Hành vi được định nghĩa và validate |
| Invalid type | minorUnits = Double/String | Lỗi rõ ràng, không làm tròn ngầm |
| Legacy | `amountMinor` Int32 trong v1 | Reader tương thích nếu đã bật migration policy |
| Ambiguous | Có cả `minorUnits` và `amountMinor` | Theo chính sách đã chọn, không âm thầm đoán |
| Large values | Long gần giới hạn, Decimal128 precision | Không overflow/mất độ chính xác ngoài hợp đồng |
| UUID | Binary STANDARD và legacy type | Hành vi phân biệt theo schema/driver |
| Timezone | DST boundary, nanos, ZoneId khác nhau | Độ chính xác và timezone theo hợp đồng |
| Query/index | Filter theo price field | BSON command/path và explain phù hợp |
| Schema upgrade | New writer + old/modern reader | Rollout không làm reader cũ thất bại ngoài kế hoạch |
| Concurrency | Nhiều thread mapping Money | Converter stateless, kết quả nhất quán |
| Không dùng mapping | Native driver đọc/ghi `Document` | Hiểu rằng MongoCustomConversions không tự chạy ở tầng native |

### 15.4. Kiểm tra lỗi dữ liệu cũ thật sự xảy ra

Ngoài unit test, có thể seed trực tiếp một document legacy bằng MongoDB Driver (không qua mapping Spring Data):

```java
Document legacy = new Document("_id", "legacy-42")
    .append("tenantId", "shop-7")
    .append("name", "Legacy product")
    .append("price", new Document("currency", "VND")
        .append("amountMinor", 125000))
    .append("supportEmail", "help@example.test");

mongoTemplate.getCollection("catalog_products").insertOne(legacy);

// Sau khi đăng ký phiên bản MoneyReadConverter hỗ trợ v1:
CatalogProduct restored =
    mongoTemplate.findById("legacy-42", CatalogProduct.class);
// Kỳ vọng restored.price().minorUnits() == 125000.
```

Chỉ nên chạy trong test database riêng, dọn dữ liệu sau test và đảm bảo reader đã chuyển sang phiên bản v1/v2 ở mục 12. Nếu reader vẫn chỉ nhận `minorUnits`, **kỳ vọng đúng là lỗi conversion**, không được coi test thất bại “ngẫu nhiên”.

## 16. Quy trình thiết kế và checklist trước khi triển khai

Khi chuẩn bị thêm một kiểu domain mới, có thể đi theo thứ tự:

```mermaid
flowchart TD
    A[Domain type cần lưu] --> B{BSON/mapping mặc định đủ chưa?}
    B -->|Đủ| C[Chọn mapping mặc định / annotation]
    B -->|Chưa| D[Đặc tả schema BSON và ngữ nghĩa]
    D --> E[Viết Reading + Writing converter]
    E --> F[Đăng ký MongoCustomConversions]
    F --> G[Unit + integration + BSON type tests]
    G --> H{Có dữ liệu cũ / service khác đọc?}
    H -->|Có| I[Expand reader + migration + rollout]
    H -->|Không| J[Đo query/index và vận hành]
    I --> J
```

### 16.1. Các quyết định quan trọng

| Câu hỏi | Ví dụ câu trả lời |
|---|---|
| Domain cần bất biến nào? | Money luôn có currency hợp lệ, không dùng `double` |
| BSON representation là gì? | `{currency: String, minorUnits: Int64}` |
| Có built-in conversion không? | BigDecimal có thể dùng `@Field(targetType = DECIMAL128)` |
| Những kiểu thiếu/null xử lý ra sao? | Thiếu minorUnits là lỗi dữ liệu, không coi bằng 0 |
| Ai sở hữu schema khi có nhiều service? | Product service duy trì hợp đồng BSON; consumer khác theo version |
| Converter có áp dụng toàn hệ không? | Tất cả property kiểu Money đi qua cặp converter |
| Có thay đổi query/index? | Index `(tenantId, price.currency, price.minorUnits)` |
| Có cần giữ legacy data không? | Reader v1/v2, writer chỉ v2, backfill có giám sát |
| Native Driver có được dùng không? | Chỉ ở adapter riêng, tuân thủ cùng BSON schema |
| Test nào bảo đảm đúng? | Java round-trip + raw BSON + query/index + legacy |

### 16.2. Những lỗi thiết kế thường gặp

| Sai lầm | Hậu quả | Cách sửa |
|---|---|---|
| Viết converter cho mọi domain class | Mất lợi ích mapping mặc định, tăng mã bảo trì | Chỉ tùy biến ở kiểu cần representation đặc biệt |
| Đăng ký converter nhưng không gắn hướng đọc/ghi | Framework có thể suy luận sai hoặc tạo conversion mơ hồ | Dùng `@ReadingConverter`/`@WritingConverter` rõ ràng |
| Chỉ thử `new MoneyWriteConverter().convert(...)` | Không biết Spring Data có dùng converter trong MongoTemplate không | Test với MongoCustomConversions và MongoDB thật |
| Dùng Double cho tiền mà không có quy tắc làm tròn | Sai số/đọc sai kiểu sau khi chuyển đổi | Dùng minorUnits hoặc Decimal128 theo domain |
| Tự biến missing field thành 0 | Che giấu dữ liệu hỏng, có thể tính sai giá trị | Validate, migrate hoặc quarantine |
| Hai converter cùng `Document → Money` | Lựa chọn converter mơ hồ | Một reader có quy tắc phân biệt version |
| Dùng converter để gọi service khác | Đọc/ghi entity gây network I/O hoặc side effect | Chuyển logic sang application service/workflow |
| Nghĩ converter cũng chạy trong native MongoCollection | Hai đường ghi tạo schema khác nhau | Dùng Spring Data mapping hoặc codec/adapter riêng |
| Đổi schema BSON nhưng không đổi query/index | Truy vấn bỏ sót dữ liệu hoặc index không được dùng | Quản lý schema và access path cùng nhau |
| Chỉ test round-trip Java | Cả writer và reader cùng sai vẫn có thể “khớp” | Kiểm tra BSON type và dữ liệu từ service khác |
| Mã hóa Base64 trong converter rồi coi là bảo mật | Dữ liệu vẫn đọc được, không có key management | Thiết kế encryption phù hợp với mối đe dọa |
| Migrate ngay trong reading converter | Đọc có side effect, khó retry và kiểm soát | Migration job riêng và reader tương thích tạm thời |

### 16.3. Trước khi mở rộng sang các kho NoSQL khác

Module học cả MongoDB, Redis, Cassandra và Neo4j, nhưng **Spring Data MongoDB custom converter là cơ chế riêng của Spring Data MongoDB**:

- **Redis:** serialization của String/hash/JSON hoặc serializer trong Spring Data Redis có hợp đồng và giới hạn riêng.
- **Cassandra:** CQL type, driver codec, user-defined type và Spring Data Cassandra mapping không tự dùng `MongoCustomConversions`.
- **Neo4j:** property types, custom conversion và entity/relationship mapping có quy tắc riêng, không lưu embedded BSON Document.
- **MongoDB:** BSON representation, Spring Data mapping và driver codec phải được hiểu cùng nhau.

**Không sao chép một `Converter<Money, Document>` sang Redis/Cassandra/Neo4j rồi mặc định dùng được.** Điều có thể chia sẻ giữa các kho là **quy tắc domain của Money**, còn hợp đồng serialization/storage được định nghĩa riêng theo năng lực từng kho.

## 17. Bài tập thực hành và câu hỏi tự kiểm tra

### Bài tập 1 — Value object cho mã sản phẩm

Domain có `ProductCode(String value)` với quy tắc:

- Không null/trống.
- Chỉ chữ hoa, chữ số và dấu gạch ngang.
- Được lưu trong BSON dưới dạng String.

Yêu cầu:

1. Viết record `ProductCode` enforce điều kiện.
2. Viết `@WritingConverter Converter<ProductCode, String>`.
3. Viết `@ReadingConverter Converter<String, ProductCode>`.
4. Đăng ký hai converter vào `MongoCustomConversions`.
5. Viết test đọc legacy document có mã rỗng và giải thích vì sao nên fail thay vì biến thành một mã mặc định.

### Bài tập 2 — Money và index

Collection `catalog_products` lưu `tenantId`, `price`, `name`. Yêu cầu hiển thị sản phẩm giá từ 100.000 đến 500.000 VND.

1. Đề xuất BSON representation của `Money`; giải thích vì sao không lưu bằng Double.
2. Viết query theo `tenantId`, `price.currency` và range `price.minorUnits`.
3. Đề xuất compound index và cách dùng `explain` kiểm tra số document/key được đọc.
4. Nếu tiền lưu trong BSON String `"125000|VND"`, bài toán range query thay đổi thế nào?
5. Nếu một product có `price = null`, API danh sách nên xử lý thế nào theo hợp đồng nghiệp vụ?

### Bài tập 3 — Đọc đồng thời hai schema

Dữ liệu MongoDB có hai dạng:

```javascript
// V1
{ price: { currency: "VND", amountMinor: NumberInt(125000) } }

// V2
{ price: { currency: "VND", minorUnits: NumberLong("125000") } }
```

1. Cập nhật **một** `MoneyReadConverter` chấp nhận v1/v2.
2. Quy định trường hợp cả hai field đều có hoặc đều thiếu.
3. Viết migration job pseudo-code có checkpoint và idempotency.
4. Lập kế hoạch rollout để hai phiên bản ứng dụng đọc được dữ liệu chuyển tiếp.
5. Đề xuất metric đo % document v1 và thời điểm an toàn để xóa nhánh v1.

### Bài tập 4 — UUID, Decimal128 và ZonedDateTime

Ứng dụng ghi:

- `paymentId: UUID`.
- `amount: BigDecimal`.
- `scheduledAt: ZonedDateTime`.

Hãy:

1. Phân biệt trường nào nên dùng native/annotation và trường nào có thể cần custom converter.
2. Xác định target BSON type cho từng field.
3. Xác định yêu cầu precision/scale của số tiền và độ chính xác thời gian.
4. Viết test dữ liệu lưu bằng UUID legacy binary subtype và mô tả cách migration, không chỉ đổi client setting.
5. Với lịch hẹn ở vùng có DST, mô tả vì sao chỉ lưu một offset hoặc LocalDateTime có thể thiếu thông tin nghiệp vụ.

### Bài tập 5 — Chọn đúng tầng chuyển đổi

Một hệ thống yêu cầu:

1. HTTP trả money dạng `{"amount":"1250.75","currency":"USD"}`.
2. MongoDB lưu Money dạng `{"currency":"USD","minorUnits":125075}`.
3. Redis cache một String JSON tối giản.
4. Cassandra lưu amount theo loại CQL đã chọn.
5. Neo4j chỉ lưu một thuộc tính `priceMinorUnits` cho truy vấn graph.

Hãy xác định tầng chịu trách nhiệm với từng biểu diễn: Jackson/API DTO, application domain, `MongoCustomConversions`, Redis serializer, CQL codec/mapping hay graph adapter. Giải thích vì sao **không thể thay một converter chung vào tất cả tầng và đạt cùng semantics**.

### Câu hỏi tự kiểm tra

1. `MappingMongoConverter` khác `MongoCustomConversions` ở vai trò nào?
2. Khi nào mapping mặc định đủ và không cần custom converter?
3. Vì sao một cặp converter nên được đăng ký với hướng đọc/ghi tường minh?
4. Một `Converter<Money, Document>` có được MongoDB Java Driver tự gọi khi dùng `MongoCollection<Document>` không?
5. Tại sao nên test raw BSON type thay vì chỉ round-trip Java?
6. Vì sao một Money reader nghiêm ngặt nên từ chối Double thay vì cast sang Long?
7. `@Field(targetType = FieldType.DECIMAL128)` giúp được trường hợp nào?
8. Vì sao `UuidRepresentation.STANDARD` không tự sửa UUID legacy đang tồn tại?
9. Tại sao ZonedDateTime không thể được phục hồi đủ ý nghĩa chỉ từ một BSON Date nếu cần giữ vùng giờ?
10. Khi converter ghi một embedded document, điều gì xảy ra với đường dẫn index và query?
11. Vì sao không nên đăng ký đồng thời hai reader cùng nhận Document và trả Money?
12. Khi rolling upgrade schema, tại sao cần triển khai reader tương thích trước khi đổi writer?
13. Vì sao custom converter không phải nơi thực hiện migration ghi ngược lên database?
14. Một converter toàn cục cho Money có thể ảnh hưởng tới bao nhiêu entity?
15. Vì sao `@JsonSerializer` của Jackson không thay thế `@WritingConverter` của Spring Data MongoDB?
16. Nếu hai kho NoSQL cùng lưu Money, phần nào có thể chia sẻ và phần nào phải được triển khai riêng?

**Ghi nhớ:** Spring Data MongoDB có mapping mặc định cho nhiều kiểu Java, nên chỉ dùng **custom converter khi cần một hợp đồng chuyển đổi BSON rõ ràng**. Định nghĩa value object có bất biến, chọn representation phục vụ query/index, viết `@WritingConverter` và `@ReadingConverter` đối xứng rồi đăng ký qua `MongoCustomConversions`. Với BigDecimal, UUID hay thời gian, kiểm tra trước các native type/annotation để tránh tùy biến không cần thiết. Khi thay đổi representation, hãy xử lý **legacy schema, query, index và rollout** như một thay đổi dữ liệu thật sự. Kiểm thử đồng thời **Java object, BSON thực tế, query và dữ liệu nhiều phiên bản**; đừng coi một round-trip pass là bằng chứng đủ cho tính đúng của cả hệ thống.
