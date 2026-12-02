# Ánh xạ entity bằng @Document, @Field và bộ chuyển đổi

Spring Data Elasticsearch ánh xạ một Java object thành JSON document được lưu trong Elasticsearch và chuyển document nhận về thành object. Cơ chế này dựa trên metadata của entity và lớp trung tâm `MappingElasticsearchConverter`.

Các annotation `@Document`, `@Id` và `@Field` mô tả index, định danh và mapping của từng thuộc tính. Khi kiểu dữ liệu trong domain model không trùng với kiểu lưu trữ, Spring Data cung cấp hai cách chuyển đổi: converter dùng chung được đăng ký trong `ElasticsearchCustomConversions`, hoặc converter chỉ áp dụng cho một property bằng `@ValueConverter`.

Thiết kế mapping đúng ngay từ đầu giúp query có kiểu dữ liệu phù hợp, tránh dynamic mapping ngoài ý muốn và giữ dữ liệu có thể đọc lại nhất quán. Bài này thuộc chương **Spring Data Elasticsearch** của module DATABASE_ENGINE_SEARCH_ELASTICSEARCH; ví dụ dùng một catalog sản phẩm để minh họa entity, field mapping, date format, nested object và custom conversion.

## 1. Luồng ánh xạ object và document

Khi lưu một entity, Spring Data Elasticsearch đọc metadata của class, chuyển từng property sang kiểu Elasticsearch hiểu được rồi tạo JSON document. Khi đọc, converter thực hiện chiều ngược lại để khôi phục domain object.

~~~mermaid
flowchart LR
    A["Java entity"] --> B["Entity metadata"]
    B --> C["MappingElasticsearchConverter"]
    C --> D["Custom conversions"]
    D --> E["Elasticsearch JSON document"]
    E --> F["Index / _source"]
    F --> G["Elasticsearch response"]
    G --> H["MappingElasticsearchConverter"]
    H --> I["Java entity"]
~~~

`MappingElasticsearchConverter` chịu trách nhiệm:

- Đọc annotation và metadata của entity.
- Chuyển property name thành tên field trong document.
- Chuyển kiểu dữ liệu Java thành kiểu dữ liệu có thể serialize.
- Áp dụng custom converter khi đọc và ghi.
- Xử lý type hint cho các aggregate root và kiểu polymorphic.
- Ánh xạ kết quả truy vấn trở lại entity.

Vì mapping được dùng ở cả chiều ghi, chiều đọc và một số thao tác xử lý query, converter là một phần của persistence model. Không nên xem annotation chỉ là cách đổi tên field JSON.

## 2. Khai báo entity với @Document và @Id

`@Document` đánh dấu class là entity có thể được lưu trong Elasticsearch. Thuộc tính quan trọng nhất là `indexName`, chỉ định index đích. Có thể dùng biểu thức SpEL hoặc property placeholder khi tên index phụ thuộc cấu hình.

`@Id` đánh dấu property làm định danh document và được dùng làm Elasticsearch `_id`. Trong Spring Data Elasticsearch hiện hành, `storeIdInSource` mặc định là `true`, vì vậy ID cũng được ghi vào `_source`; có thể đặt `@Document(storeIdInSource = false)` nếu không muốn lưu bản sao này trong source.

Ví dụ entity cơ bản:

~~~java
import org.springframework.data.annotation.Id;
import org.springframework.data.elasticsearch.annotations.Document;
import org.springframework.data.elasticsearch.annotations.Field;
import org.springframework.data.elasticsearch.annotations.FieldType;

@Document(indexName = "products")
public class ProductDocument {

    @Id
    private String id;

    @Field(type = FieldType.Keyword)
    private String sku;

    @Field(type = FieldType.Text)
    private String name;

    public ProductDocument() {
    }

    public ProductDocument(String id, String sku, String name) {
        this.id = id;
        this.sku = sku;
        this.name = name;
    }

    public String getId() {
        return id;
    }

    public String getSku() {
        return sku;
    }

    public String getName() {
        return name;
    }
}
~~~

Các thuộc tính `@Document` thường được dùng:

| Thuộc tính | Ý nghĩa |
|---|---|
| `indexName` | Tên index hoặc biểu thức xác định index |
| `createIndex` | Cho phép Spring Data tạo index khi repository bootstrap; mặc định là true |
| `dynamic` | Chính sách dynamic mapping cho document |
| `writeTypeHint` | Điều khiển việc ghi type hint `_class` |
| `storeIdInSource` | Điều khiển việc lưu ID trong `_source` |
| `alwaysWriteMapping` | Cho phép ghi mapping khi repository bootstrap ngay cả khi index đã tồn tại |

Nếu index được quản lý bằng template, migration hoặc quy trình triển khai hạ tầng, có thể đặt `createIndex = false` và tạo index riêng bằng `IndexOperations`. Cách này giúp mapping được kiểm soát trước khi ứng dụng bắt đầu ghi dữ liệu.

~~~java
@Document(indexName = "products", createIndex = false)
public class ProductDocument {
    // Entity properties
}
~~~

`createIndex = false` không có nghĩa entity không được lưu. Nó chỉ tắt việc tự tạo index khi bootstrap; index phải tồn tại trước khi ứng dụng ghi document.

### Type hint và @TypeAlias

Spring Data mặc định ghi type hint vào field `_class` ở aggregate root. Type hint giúp converter biết class cần khôi phục, đặc biệt khi property có kiểu interface, `Object` hoặc mô hình polymorphic.

Có thể thay tên class đầy đủ bằng alias:

~~~java
@Document(indexName = "customers")
@TypeAlias("customer")
public class CustomerDocument {

    @Id
    private String id;

    private String name;
}
~~~

Document được ghi có thể chứa:

~~~json
{
  "_class": "customer",
  "id": "c-100",
  "name": "Nguyen An"
}
~~~

Khi dùng cấu hình thủ công và đọc document có `@TypeAlias` ngay từ đầu, cần đưa các entity đó vào initial entity set của mapping context để alias được nhận diện.

Không tắt type hint một cách tùy tiện. Với dữ liệu polymorphic, bỏ `_class` có thể khiến Spring Data không khôi phục đúng kiểu hoặc không đọc được document. Chỉ tắt khi index có mapping `strict` đã tồn tại và không cho phép field `_class`, đồng thời ứng dụng có cách xác định kiểu thay thế.

## 3. Chọn kiểu field bằng @Field

`@Field` mô tả tên và kiểu của property trong Elasticsearch mapping. Nếu không khai báo `type`, Spring Data dùng `FieldType.Auto`: không ghi một mapping field cụ thể và để Elasticsearch dynamic mapping khi document đầu tiên được index.

Các kiểu thường gặp:

| Kiểu Elasticsearch | Mục đích |
|---|---|
| `Text` | Nội dung cần analyzer để full-text search |
| `Keyword` | Exact match, filter, sort và aggregation |
| `Long`, `Integer`, `Short`, `Byte` | Số nguyên |
| `Double`, `Float`, `Scaled_Float` | Số thực |
| `Boolean` | Giá trị đúng/sai |
| `Date`, `Date_Nanos` | Thời điểm |
| `Object` | Object thông thường |
| `Nested` | Mảng object cần giữ quan hệ field trong từng phần tử |
| `Ip` | Địa chỉ IP |
| `@GeoPoint`, `GeoPoint` và các kiểu `GeoJson` | Dữ liệu không gian; `@GeoPoint` đánh dấu geo-point, các kiểu GeoJSON được ánh xạ thành geo-shape |
| `Flattened` | Object có nhiều key động, cần kiểm soát chi phí mapping |

### Phân biệt text và keyword

Dùng `Text` cho nội dung cần phân tích token, ví dụ tên sản phẩm hoặc mô tả. Dùng `Keyword` cho mã SKU, trạng thái, email hoặc giá trị cần so khớp chính xác.

~~~java
@Field(type = FieldType.Text, analyzer = "standard")
private String description;

@Field(type = FieldType.Keyword)
private String status;
~~~

Nếu dùng `Text` cho trường cần exact match hoặc aggregation, query có thể không hoạt động như mong muốn. Ngược lại, dùng `Keyword` cho nội dung dài khiến full-text search không có hành vi phân tích từ như mong đợi.

### Đổi tên field trong document

Mặc định property `productName` được ánh xạ thành field `productName`. Có thể chỉ định tên lưu trữ:

~~~java
@Field(name = "product_name", type = FieldType.Text)
private String productName;
~~~

Có thể cấu hình `FieldNamingStrategy` ở cấp ứng dụng, ví dụ chuyển tất cả property sang snake_case. Tên khai báo trực tiếp trong `@Field(name = "...")` sẽ ghi đè naming strategy cho property đó.

Khi đổi tên field đã tồn tại, hãy kiểm tra mapping hiện có và dữ liệu cũ. Spring Data không tự đổi tên các field trong document đã index.

### Multi-field: vừa full-text vừa exact match

Một chuỗi có thể cần được tìm kiếm toàn văn và đồng thời dùng cho sort/aggregation. Dùng `@MultiField` để tạo field chính cùng một hoặc nhiều subfield.

~~~java
@MultiField(
    mainField = @Field(type = FieldType.Text, analyzer = "standard"),
    otherFields = {
        @InnerField(suffix = "keyword", type = FieldType.Keyword)
    }
)
private String name;
~~~

Elasticsearch mapping tương ứng có dạng khái quát:

~~~json
{
  "name": {
    "type": "text",
    "analyzer": "standard",
    "fields": {
      "keyword": {
        "type": "keyword"
      }
    }
  }
}
~~~

Dùng `name` cho match query và `name.keyword` cho term query, sort hoặc terms aggregation. Multi-field không tạo hai property Java; nó tạo nhiều cách lập chỉ mục cho cùng một giá trị.

### Analyzer và normalizer

`@Field` có thể khai báo `analyzer`, `searchAnalyzer` và `normalizer`. Analyzer phải được định nghĩa trong index settings trước khi tạo index. Annotation chỉ tham chiếu tên analyzer; nó không tự cài plugin hoặc tạo tokenizer/filter.

~~~java
@Field(
    type = FieldType.Text,
    analyzer = "product_text",
    searchAnalyzer = "product_search"
)
private String description;

@Field(type = FieldType.Keyword, normalizer = "lowercase_normalizer")
private String brand;
~~~

Nếu thay analyzer của field đã tồn tại, không thể chỉ cập nhật annotation rồi mong các term cũ tự được phân tích lại. Cần tạo index mới với mapping/settings mới và reindex dữ liệu.

## 4. Ánh xạ ngày và thời gian

Các property có kiểu `TemporalAccessor` hoặc `java.util.Date` cần được ánh xạ thành `FieldType.Date` hoặc có custom converter phù hợp.

~~~java
@Field(type = FieldType.Date)
private Instant createdAt;
~~~

Khi không khai báo format, Spring Data dùng các format mặc định `date_optional_time` và `epoch_millis`. Nếu muốn định nghĩa format riêng, dùng `format` và `pattern`.

~~~java
@Field(
    type = FieldType.Date,
    format = {},
    pattern = "dd.MM.uuuu"
)
private LocalDate businessDate;
~~~

Khi chỉ dùng custom pattern, phải đặt `format = {}` để bỏ các format mặc định. Dùng `uuuu` cho năm thay vì `yyyy` trong custom date format.

Lựa chọn kiểu thời gian theo ý nghĩa nghiệp vụ:

- `Instant`: một thời điểm tuyệt đối trên timeline, phù hợp event timestamp.
- `OffsetDateTime`: thời điểm kèm offset đã biết.
- `LocalDate`: ngày lịch không mang giờ hoặc múi giờ.
- `LocalDateTime`: ngày giờ địa phương, không xác định một thời điểm tuyệt đối nếu thiếu timezone.

Các converter mặc định cho một số kiểu thời gian cục bộ có thể dựa vào timezone mặc định của JVM. Nếu dữ liệu được ghi ở nhiều timezone hoặc chuyển môi trường, hãy quy định timezone rõ ràng hoặc đăng ký converter riêng. Không lưu `LocalDateTime` rồi giả định Elasticsearch có thể tự suy ra timezone ban đầu.

## 5. Ánh xạ object, collection và nested

Một property object có thể được ánh xạ thành `Object` hoặc `Nested`. Hai kiểu này có semantics query khác nhau.

Với `Object`, các field của object trong một mảng được Elasticsearch làm phẳng. Điều này có thể khiến điều kiện trên hai field vô tình khớp ở hai phần tử khác nhau. Dùng `Nested` khi cần giữ mối quan hệ giữa các field trong từng object của mảng.

Ví dụ:

~~~java
public class ProductVariant {

    @Field(type = FieldType.Keyword)
    private String color;

    @Field(type = FieldType.Keyword)
    private String size;

    @Field(type = FieldType.Double)
    private double price;
}

@Document(indexName = "products", createIndex = false)
public class ProductDocument {

    @Id
    private String id;

    @Field(type = FieldType.Nested)
    private List<ProductVariant> variants;
}
~~~

Khi dùng `Nested`, query phải dùng nested query trên path `variants` để bảo toàn quan hệ giữa `color`, `size` và `price`. Việc chọn `Nested` có chi phí lưu trữ và truy vấn cao hơn object thông thường; chỉ dùng khi semantics dữ liệu yêu cầu.

Spring Data cũng ánh xạ collection và map theo metadata của phần tử. Key của `Map` phải là `String` để có thể biểu diễn thành tên field trong JSON document.

### Range types

Spring Data Elasticsearch hỗ trợ các range field như `Integer_Range`, `Long_Range`, `Date_Range` và các kiểu range khác. Có thể dùng `Range<T>`:

~~~java
@Field(type = FieldType.Integer_Range)
private Range<Integer> validAge;
~~~

Hoặc dùng class có các property mang tên `gte`, `gt`, `lte`, `lt` phù hợp với range cần lưu. Kiểu phần tử hỗ trợ gồm số và một số kiểu thời gian được tài liệu Spring Data quy định.

## 6. Kiểm soát property được đọc và ghi

Không phải property nào trong domain object cũng nên được lưu vào Elasticsearch. Spring Data cung cấp các annotation để điều khiển chiều ánh xạ:

| Annotation | Ghi vào Elasticsearch | Đọc từ document |
|---|---:|---:|
| Mặc định | Có | Có |
| `@Transient` | Không | Không |
| `@ReadOnlyProperty` | Không | Có |
| `@WriteOnlyProperty` | Có | Không |

Ví dụ property chỉ dùng trong ứng dụng:

~~~java
@Transient
private String displayLabel;
~~~

Ví dụ property được tính từ runtime field hoặc được tạo bởi một quy trình khác:

~~~java
@ReadOnlyProperty
@Field(type = FieldType.Keyword)
private String normalizedStatus;
~~~

Ví dụ property tính toán chỉ cần ghi vào index:

~~~java
@WriteOnlyProperty
@Field(type = FieldType.Keyword)
private String searchKey;
~~~

`@ReadOnlyProperty` không có nghĩa Elasticsearch cấm cập nhật field. Nó chỉ điều khiển converter khi Spring Data ghi entity. Tương tự, `@WriteOnlyProperty` không phải cơ chế bảo mật để che dữ liệu khỏi người có quyền đọc index.

Có thể ánh xạ property tính toán từ getter thay vì field. Trong trường hợp này, getter cần `@Field`, `@AccessType(AccessType.Type.PROPERTY)` và `@WriteOnlyProperty`:

~~~java
@Field(type = FieldType.Keyword)
@WriteOnlyProperty
@AccessType(AccessType.Type.PROPERTY)
public String getSearchKey() {
    return sku + "-" + status;
}
~~~

## 7. Type hint và polymorphic mapping

Spring Data mặc định ghi `_class` cho aggregate root để biết kiểu Java cần khôi phục. Với nested object có kiểu khai báo cụ thể, type hint thường không cần ghi. Nếu property được khai báo là `Object`, interface hoặc giá trị runtime khác kiểu khai báo, type hint có thể cần thiết để xác định kiểu thực tế.

`@TypeAlias` cho phép dùng tên ổn định thay cho fully-qualified class name:

~~~java
@TypeAlias("product")
@Document(indexName = "products")
public class ProductDocument {
    // ...
}
~~~

Nếu đổi package hoặc đổi tên class, alias giúp giảm phụ thuộc của document vào tên class Java. Tuy nhiên, khi đọc dữ liệu cũ, ứng dụng phải biết alias đó ánh xạ tới class nào. Đưa entity có alias vào initial entity set khi dùng cấu hình mapping thủ công.

Chỉ tắt type hints khi mapping index hiện tại không chấp nhận `_class` và ứng dụng không phụ thuộc polymorphic mapping. Trước khi tắt, kiểm tra dữ liệu hiện có và test đọc lại document qua repository/operations.

## 8. Khi nào cần custom converter?

Spring Data đã có các converter mặc định cho nhiều kiểu Java phổ biến, gồm các kiểu JSR-310. Không nên tạo converter mới chỉ để đổi một kiểu dữ liệu đã được hỗ trợ.

Custom converter hữu ích khi:

- Domain model dùng value object như EmailAddress, PhoneNumber hoặc Money.
- Định dạng lưu trữ khác kiểu Java, ví dụ enum code thay vì tên enum.
- Một hệ thống legacy yêu cầu định dạng ngày hoặc số riêng.
- Nhiều entity dùng chung một quy tắc chuyển đổi.
- Chỉ một property cần biểu diễn theo định dạng đặc biệt mà không muốn thay đổi các property khác cùng kiểu.

Có hai phạm vi:

| Cơ chế | Phạm vi áp dụng | Đăng ký |
|---|---|---|
| Spring `Converter<S, T>` | Theo cặp source/target type trong conversion service | `ElasticsearchCustomConversions` |
| `PropertyValueConverter` qua `@ValueConverter` | Chỉ property được gắn annotation | Khai báo class trên property |

Chọn converter toàn cục khi mọi property cùng kiểu cần chung một cách biểu diễn. Chọn property converter khi chỉ một field cần quy tắc riêng hoặc hai property cùng kiểu nhưng có format khác nhau.

## 9. Đăng ký converter dùng chung với ElasticsearchCustomConversions

Spring Data yêu cầu đăng ký converter tường minh. Converter không tự động được quét và đăng ký chỉ vì class nằm trong component scan. Điều này tránh việc một converter bất ngờ ảnh hưởng đến mọi thao tác chuyển đổi trong ứng dụng.

### Ví dụ value object EmailAddress

Giả sử domain model dùng kiểu `EmailAddress`, còn Elasticsearch lưu giá trị dưới dạng string:

~~~java
public record EmailAddress(String value) {

    public EmailAddress {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("Email must not be blank");
        }
    }
}
~~~

Converter chiều ghi:

~~~java
import org.springframework.core.convert.converter.Converter;
import org.springframework.data.convert.WritingConverter;

@WritingConverter
public class EmailAddressWriteConverter
        implements Converter<EmailAddress, String> {

    @Override
    public String convert(EmailAddress source) {
        return source.value();
    }
}
~~~

Converter chiều đọc:

~~~java
import org.springframework.core.convert.converter.Converter;
import org.springframework.data.convert.ReadingConverter;

@ReadingConverter
public class EmailAddressReadConverter
        implements Converter<String, EmailAddress> {

    @Override
    public EmailAddress convert(String source) {
        return new EmailAddress(source);
    }
}
~~~

Đăng ký hai converter:

~~~java
import java.util.List;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.elasticsearch.core.convert.ElasticsearchCustomConversions;

@Configuration
public class ElasticsearchConversionConfiguration {

    @Bean
    ElasticsearchCustomConversions elasticsearchCustomConversions() {
        return new ElasticsearchCustomConversions(List.of(
            new EmailAddressWriteConverter(),
            new EmailAddressReadConverter()
        ));
    }
}
~~~

Với cấu hình Java tự quản lý dựa trên `ElasticsearchConfiguration`, có thể override method `elasticsearchCustomConversions()` và trả về cùng loại `ElasticsearchCustomConversions`. Khi dùng Spring Boot auto-configuration, khai báo bean này để mapping converter được cấu hình nhận custom conversions.

Khi property được ghi, `EmailAddress` trở thành string. Khi đọc document, string được chuyển thành `EmailAddress`. `@WritingConverter` và `@ReadingConverter` xác định rõ chiều chuyển đổi.

### Vì sao cần phân biệt chiều đọc và ghi?

Nếu cả source và target đều là kiểu mà conversion service có thể xử lý native, Spring Data không luôn suy ra được converter được dùng cho chiều nào. Ví dụ `Converter<String, Long>` có thể gây mơ hồ nếu không khai báo ý định.

Dùng `@ReadingConverter` và `@WritingConverter` để giới hạn chiều áp dụng. Tránh đăng ký cùng một converter hai chiều khi logic chuyển đổi không đối xứng.

Converter phải bảo toàn ý nghĩa dữ liệu. Nếu EmailAddress được chuẩn hóa chữ thường khi ghi, hãy quyết định rõ việc đọc có cần trả về đúng giá trị gốc hay giá trị canonical. Không thay đổi dữ liệu âm thầm nếu domain logic phụ thuộc vào chữ hoa/chữ thường.

## 10. Converter chỉ áp dụng cho một property bằng @ValueConverter

`@ValueConverter` gắn một class triển khai `PropertyValueConverter` lên property. Converter này chỉ chạy cho property được annotation, không áp dụng cho mọi property cùng kiểu.

Ví dụ domain value object:

~~~java
public record PhoneNumber(String value) {

    public PhoneNumber {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("Phone number must not be blank");
        }
    }
}
~~~

Property converter:

~~~java
import org.springframework.data.elasticsearch.core.mapping.PropertyValueConverter;

public final class PhoneNumberValueConverter
        implements PropertyValueConverter {

    public PhoneNumberValueConverter() {
    }

    @Override
    public Object write(Object value) {
        PhoneNumber phoneNumber = (PhoneNumber) value;
        return phoneNumber.value();
    }

    @Override
    public Object read(Object value) {
        return new PhoneNumber((String) value);
    }
}
~~~

Gắn converter vào entity:

~~~java
@ValueConverter(PhoneNumberValueConverter.class)
@Field(type = FieldType.Keyword)
private PhoneNumber supportPhone;
~~~

Với converter class thông thường, cần có constructor không tham số để Spring Data khởi tạo. `write` chuyển property Java thành giá trị Elasticsearch; `read` chuyển giá trị Elasticsearch thành property Java. Hợp đồng của `PropertyValueConverter` yêu cầu giá trị truyền vào và trả về không null; việc xử lý null được thực hiện ở tầng mapping trước khi gọi converter.

`@ValueConverter` phù hợp với property-specific representation. Nếu nhiều field cùng kiểu PhoneNumber đều phải được lưu theo cùng format, converter toàn cục thường dễ quản lý hơn.

## 11. Converter ảnh hưởng đến query như thế nào?

Khi dùng Spring Data mapping, converter không chỉ tác động lúc serialize entity. `MappingElasticsearchConverter` còn có thể cập nhật field path và giá trị query theo metadata property.

Ví dụ entity có property Java `supportPhone` nhưng document lưu thành field `support_phone`. Nếu query được xây dựng theo property metadata qua abstraction của Spring Data, mapping layer có thể chuyển tên field và giá trị theo cấu hình.

Với query viết trực tiếp bằng tên field Elasticsearch hoặc dùng raw JSON/native query, hãy dùng đúng tên field và định dạng đã lưu trong index. Không giả định mọi query string đều tự động được chuyển đổi giống entity property.

Quy tắc thực hành:

- Dùng tên property Java khi API query của Spring Data nhận domain property path và có thể áp dụng mapping metadata.
- Dùng tên field Elasticsearch khi viết query trực tiếp theo mapping thực tế.
- Kiểm tra query được sinh ra khi có custom field name hoặc property converter.
- Với converter dùng cho range/filter/sort, bảo đảm giá trị chuyển đổi giữ đúng semantics so sánh.

Ví dụ một PhoneNumber được lưu thành string keyword có thể dùng term query trên `support_phone` với số điện thoại đã canonicalize. Không gửi object PhoneNumber chưa chuyển đổi vào raw JSON query.

## 12. Kết hợp annotation và converter trong một entity

Ví dụ tổng hợp cho catalog sản phẩm:

~~~java
import java.time.Instant;
import java.util.List;

import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.Transient;
import org.springframework.data.elasticsearch.annotations.Document;
import org.springframework.data.elasticsearch.annotations.Field;
import org.springframework.data.elasticsearch.annotations.FieldType;
import org.springframework.data.elasticsearch.annotations.InnerField;
import org.springframework.data.elasticsearch.annotations.MultiField;
import org.springframework.data.elasticsearch.annotations.TypeAlias;
import org.springframework.data.elasticsearch.annotations.ValueConverter;

@Document(indexName = "products", createIndex = false)
@TypeAlias("product")
public class ProductDocument {

    @Id
    private String id;

    @Field(type = FieldType.Keyword)
    private String sku;

    @MultiField(
        mainField = @Field(type = FieldType.Text, analyzer = "standard"),
        otherFields = {
            @InnerField(suffix = "keyword", type = FieldType.Keyword)
        }
    )
    private String name;

    @Field(type = FieldType.Double)
    private double price;

    @Field(type = FieldType.Keyword)
    private String status;

    @Field(type = FieldType.Date)
    private Instant createdAt;

    @Field(type = FieldType.Nested)
    private List<ProductVariant> variants;

    @Field(type = FieldType.Keyword)
    private EmailAddress contactEmail;

    @ValueConverter(PhoneNumberValueConverter.class)
    @Field(type = FieldType.Keyword)
    private PhoneNumber supportPhone;

    @Transient
    private String displayLabel;

    // Constructors, getters and setters
}
~~~

Ví dụ này kết hợp:

- `@Document`: index đích.
- `@TypeAlias`: type hint ổn định.
- `@Id`: document ID.
- `@Field`: kiểu keyword, double, date và nested.
- `@MultiField`: tên vừa full-text vừa exact match.
- Global converter: `EmailAddress` được lưu thành string.
- `@ValueConverter`: chỉ property `supportPhone` dùng converter riêng.
- `@Transient`: `displayLabel` không được ghi hoặc đọc từ Elasticsearch.

Một document có thể được lưu dưới dạng:

~~~json
{
  "_class": "product",
  "id": "product-100",
  "sku": "BK-100",
  "name": "City Bicycle",
  "price": 12500000.0,
  "status": "ACTIVE",
  "createdAt": "2026-11-20T08:30:00Z",
  "variants": [
    {
      "color": "black",
      "size": "M"
    },
    {
      "color": "blue",
      "size": "L"
    }
  ],
  "contactEmail": "support@example.com",
  "supportPhone": "+842812345678"
}
~~~

`_id` vẫn là định danh metadata của Elasticsearch; với mặc định `storeIdInSource = true`, property ID cũng xuất hiện trong `_source`. Field thực tế có thể khác ví dụ nếu entity dùng `@Field(name = "...")` hoặc `FieldNamingStrategy`.

## 13. Tạo index và mapping từ metadata entity

Annotation chỉ mô tả mapping metadata. Để Elasticsearch thực sự có mapping, index cần được tạo với mapping đó hoặc mapping phải được gửi lên index hiện có.

Khi dùng `ElasticsearchOperations`, có thể tạo index và mapping tường minh:

~~~java
import org.springframework.data.elasticsearch.core.ElasticsearchOperations;
import org.springframework.data.elasticsearch.core.IndexOperations;

public class ProductIndexInitializer {

    private final ElasticsearchOperations operations;

    public ProductIndexInitializer(ElasticsearchOperations operations) {
        this.operations = operations;
    }

    public void initialize() {
        IndexOperations indexOperations =
            operations.indexOps(ProductDocument.class);

        if (!indexOperations.exists()) {
            indexOperations.create();
            indexOperations.putMapping(indexOperations.createMapping());
        }
    }
}
~~~

`createMapping()` sinh mapping document dựa trên metadata entity. `putMapping()` gửi mapping lên Elasticsearch. Nếu index đã tồn tại, đoạn code không tự thay đổi mapping của index đó.

Với repository bootstrap, `@Document(createIndex = true)` cho phép Spring Data tự tạo index theo cấu hình và metadata. Khi muốn quản lý index bằng migration hoặc template, dùng `createIndex = false` và gọi quy trình tạo index riêng.

Có thể kiểm tra mapping ở Elasticsearch:

~~~http
GET /products/_mapping
~~~

Nếu index được tạo từ trước với mapping khác, hãy đối chiếu mapping thực tế với annotation. Annotation không phải migration engine và không tự sửa mọi khác biệt trong index hiện có.

## 14. Thay đổi mapping và chiến lược reindex

Elasticsearch không cho phép thay đổi tùy ý type của một field đã được tạo. Ví dụ field `price` đã là `keyword` thì đổi annotation sang `double` không biến dữ liệu cũ thành số.

Khi cần thay đổi schema:

1. Xác định mapping hiện tại bằng `GET /index/_mapping`.
2. So sánh với mapping mong muốn được sinh từ entity.
3. Xác định thay đổi có thể bổ sung trực tiếp hay cần index mới.
4. Tạo index mới với mapping/settings mới.
5. Reindex dữ liệu và kiểm tra lỗi chuyển đổi.
6. Chạy truy vấn kiểm chứng và đối chiếu số document.
7. Chuyển alias hoặc traffic sang index mới theo kế hoạch.
8. Giữ phương án rollback cho đến khi xác nhận ổn định.

Một số thay đổi additive có thể được cập nhật bằng Put Mapping, nhưng đổi type, analyzer hoặc cấu trúc field thường cần reindex. Nếu đổi converter mà không reindex, document mới có thể có format khác document cũ; reader phải xử lý được cả hai format hoặc dữ liệu phải được chuẩn hóa.

## 15. Các lỗi ánh xạ thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra và xử lý |
|---|---|---|
| Field tự xuất hiện với type không mong muốn | `FieldType.Auto` và dynamic mapping | Kiểm tra `_mapping`, khai báo `@Field(type = ...)` trước khi ghi |
| Exact match không tìm thấy | Query trên `text` field hoặc analyzer làm thay đổi token | Dùng `keyword` subfield và term query |
| Aggregation trên text field báo lỗi | Aggregation trên field `text` không có fielddata | Dùng multi-field `keyword` |
| Date parse exception | Pattern annotation không khớp payload | Đồng bộ `@Field(format/pattern)` với dữ liệu thực |
| Không đọc lại được polymorphic entity | Thiếu hoặc không nhận diện `_class`/`@TypeAlias` | Kiểm tra type hint và initial entity set |
| Document bị từ chối khi mapping strict | Converter ghi thêm field không được khai báo | Khai báo field trong mapping hoặc điều chỉnh type hint theo thiết kế |
| Converter không chạy | Chưa đăng ký converter hoặc property chưa gắn `@ValueConverter` | Kiểm tra bean `ElasticsearchCustomConversions` và mapping metadata |
| Converter chạy sai chiều | Source/target native type gây mơ hồ | Gắn `@ReadingConverter` hoặc `@WritingConverter` |
| Đọc entity lỗi constructor | Spring Data không tìm được constructor phù hợp | Dùng constructor duy nhất, `@PersistenceConstructor` hoặc record |
| Query dùng sai tên field | Java property khác tên field trong index | Dùng mapping-aware query hoặc tên field Elasticsearch thực tế |
| Field trong entity không có trong document | Property có `@Transient` hoặc cấu hình read/write | Kiểm tra annotation điều khiển property |

### Dynamic mapping không phải lúc nào cũng an toàn

Nếu cho phép mọi field mới tự động xuất hiện, một lỗi đặt tên field hoặc dữ liệu JSON bất thường có thể tạo rất nhiều mapping field. Với schema có cấu trúc rõ ràng, nên khai báo type cụ thể và cân nhắc dynamic policy phù hợp.

`@Document(dynamic = Dynamic.STRICT)` có thể dùng khi muốn Elasticsearch từ chối field không khai báo. Chỉ bật strict sau khi đã khai báo đầy đủ các field mà ứng dụng hoặc converter sẽ ghi. Nếu converter sinh thêm field, mapping phải cho phép các field đó.

### Không dùng @Transient thay cho bảo mật

`@Transient` chỉ điều khiển việc mapping property. Nó không xóa field đã tồn tại trong index và không ngăn user khác truy vấn trực tiếp dữ liệu nếu họ có quyền Elasticsearch. Phân quyền đọc/ghi phải được thực hiện ở Elasticsearch security và tầng ứng dụng.

## 16. Kiểm thử mapping và converter

Kiểm thử mapping nên xác nhận cả hai chiều chuyển đổi, không chỉ kiểm tra annotation có mặt.

Một vòng kiểm thử cơ bản:

1. Tạo index từ metadata entity hoặc mapping fixture.
2. Lưu entity có đủ property thường, value object, nested object và date.
3. Đọc document thô bằng `_source` để kiểm tra field name, type và format.
4. Đọc lại entity qua `ElasticsearchOperations` hoặc repository.
5. So sánh các property sau round-trip với giá trị ban đầu.
6. Chạy term/full-text/date/nested query để xác nhận mapping có semantics đúng.
7. Thử dữ liệu không hợp lệ để kiểm tra converter và mapping reject đúng.
8. Kiểm tra index đã tồn tại với mapping cũ để xác nhận ứng dụng không vô tình giả định annotation tự migrate schema.

Ví dụ kiểm tra round-trip ở mức service:

~~~java
ProductDocument saved = operations.save(product);

ProductDocument loaded = operations.get(
    saved.getId(),
    ProductDocument.class
);

assertThat(loaded).isNotNull();
assertThat(loaded.getContactEmail()).isEqualTo(product.getContactEmail());
assertThat(loaded.getSupportPhone()).isEqualTo(product.getSupportPhone());
assertThat(loaded.getCreatedAt()).isEqualTo(product.getCreatedAt());
~~~

Các assertion trên cần domain object triển khai equality phù hợp. Với timestamp có độ chính xác khác nhau giữa Java và Elasticsearch, hãy so sánh theo độ chính xác được lưu thay vì yêu cầu equality tuyệt đối nếu format làm mất phần fractional seconds.

## 17. Nguyên tắc thiết kế entity và converter

- Chọn Elasticsearch field type theo cách query và aggregation sẽ sử dụng, không chỉ theo kiểu Java.
- Dùng `Text` cho full-text, `Keyword` cho exact match, sort và aggregation.
- Dùng multi-field khi một giá trị cần nhiều cách lập chỉ mục.
- Khai báo date format rõ ràng và thống nhất timezone.
- Chỉ dùng `Nested` khi query cần giữ quan hệ giữa các field trong từng phần tử.
- Đăng ký converter tường minh; dùng annotation phân biệt chiều khi cần.
- Dùng `@ValueConverter` khi conversion chỉ thuộc về một property.
- Đảm bảo converter đọc được dữ liệu cũ nếu format đã được triển khai.
- Không thay đổi mapping type trong index hiện có bằng cách chỉ sửa annotation.
- Quản lý mapping như schema có version và có kế hoạch reindex.
- Kiểm tra type hints khi dùng interface, `Object` hoặc polymorphic domain model.
- Giữ converter thuần, xác định và có thể round-trip; tránh phụ thuộc network hoặc trạng thái mutable bên ngoài.

## 18. Checklist triển khai

- [ ] Đánh dấu entity bằng `@Document` và khai báo `indexName`.
- [ ] Chọn `createIndex` phù hợp với quy trình quản lý schema.
- [ ] Đánh dấu ID bằng `@Id`.
- [ ] Khai báo `@Field(type = ...)` cho field quan trọng thay vì phụ thuộc dynamic mapping.
- [ ] Dùng `@MultiField` cho text cần cả full-text và exact matching.
- [ ] Kiểm tra analyzer và normalizer đã tồn tại trong index settings.
- [ ] Định nghĩa date format và timezone nhất quán.
- [ ] Chọn `Object` hay `Nested` theo semantics truy vấn.
- [ ] Quyết định có cần `@TypeAlias` và type hint hay không.
- [ ] Dùng `@Transient`, `@ReadOnlyProperty` và `@WriteOnlyProperty` đúng mục đích.
- [ ] Đăng ký global converter bằng `ElasticsearchCustomConversions`.
- [ ] Gắn `@ReadingConverter`/`@WritingConverter` khi chiều chuyển đổi mơ hồ.
- [ ] Dùng `@ValueConverter` cho property-specific conversion.
- [ ] Kiểm tra converter theo cả hai chiều write/read.
- [ ] Tạo index mapping trước khi ghi dữ liệu.
- [ ] So sánh mapping thực tế với metadata entity.
- [ ] Có kế hoạch reindex khi đổi field type, analyzer hoặc representation.
- [ ] Kiểm thử round-trip và truy vấn trên Elasticsearch phiên bản mục tiêu.

## Tài liệu tham khảo

- [Spring Data Elasticsearch: Elasticsearch Object Mapping](https://docs.spring.io/spring-data/elasticsearch/reference/elasticsearch/object-mapping.html)
- [Spring Data Elasticsearch: Custom Conversions](https://docs.spring.io/spring-data/elasticsearch/reference/data-commons/custom-conversions.html)
- [Spring Data Elasticsearch API: MappingElasticsearchConverter](https://docs.spring.io/spring-data/elasticsearch/reference/api/java/org/springframework/data/elasticsearch/core/convert/MappingElasticsearchConverter.html)
- [Spring Data Elasticsearch API: ElasticsearchCustomConversions](https://docs.spring.io/spring-data/elasticsearch/reference/api/java/org/springframework/data/elasticsearch/core/convert/ElasticsearchCustomConversions.html)
- [Spring Data Elasticsearch API: @Document](https://docs.spring.io/spring-data/elasticsearch/reference/api/java/org/springframework/data/elasticsearch/annotations/Document.html)
- [Spring Data Elasticsearch API: @ValueConverter](https://docs.spring.io/spring-data/elasticsearch/reference/api/java/org/springframework/data/elasticsearch/annotations/ValueConverter.html)
- [Spring Data Elasticsearch API: PropertyValueConverter](https://docs.spring.io/spring-data/elasticsearch/reference/api/java/org/springframework/data/elasticsearch/core/mapping/PropertyValueConverter.html)
- [Elasticsearch: Mapping](https://www.elastic.co/docs/manage-data/data-store/mapping)
- [Elasticsearch: Dynamic mapping](https://www.elastic.co/docs/manage-data/data-store/mapping/dynamic-mapping)

