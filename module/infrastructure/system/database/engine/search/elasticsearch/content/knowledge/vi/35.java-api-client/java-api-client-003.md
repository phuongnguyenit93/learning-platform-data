# Ánh xạ JSON bằng Jackson hoặc JSON-B và kiểu document

Khi dùng Elasticsearch Java API Client, ứng dụng thường làm việc với các đối tượng Java như Product, Order hoặc Customer, trong khi Elasticsearch lưu document dưới dạng JSON trong trường _source. Lớp chuyển đổi giữa hai thế giới này quyết định một object Java được serialize thành JSON như thế nào và JSON được deserialize trở lại thành kiểu Java nào.

Java API Client dùng abstraction **JsonpMapper** để ánh xạ object Java và JSON. Hai lựa chọn phổ biến là **JacksonJsonpMapper** và **JsonbJsonpMapper**. Chọn mapper phù hợp giúp kiểm soát tên field, kiểu ngày giờ, số thập phân, enum, collection và các field mở rộng. Cần phân biệt việc ánh xạ JSON của client với mapping của Elasticsearch: một bên quyết định cách chuyển đổi object, bên còn lại quyết định cách Elasticsearch index và tìm kiếm từng field.

Bài học này thuộc module **DATABASE_ENGINE_SEARCH_ELASTICSEARCH**. Module hướng dẫn lập chỉ mục, tìm kiếm toàn văn và phân tích dữ liệu document, từ mapping, analyzer, Query DSL và relevance scoring đến aggregation, vector search; đồng thời thực hành quản trị shard, tối ưu truy vấn, bảo mật, sao lưu và kết nối Java hoặc Spring Data Elasticsearch. Trong chương **Java API Client**, bài này tập trung vào Jackson, JSON-B và cách thiết kế kiểu document Java khớp với schema Elasticsearch.

## 1. Phân biệt JSON mapper và Elasticsearch mapping

Có hai lớp ánh xạ khác nhau trong một lần index document:

1. **JSON mapper ở phía Java:** chuyển object Java thành JSON để gửi qua REST API; khi đọc response, mapper chuyển JSON trong _source thành object Java.
2. **Elasticsearch mapping ở phía server:** quy định cách mỗi field được index, lưu trữ, phân tích và truy vấn, ví dụ keyword, text, date, long, double, object hoặc nested.

Ví dụ, Java object có field **createdAt**. Jackson có thể serialize field đó thành JSON key **created_at**. Elasticsearch mapping vẫn cần khai báo **created_at** là date nếu ứng dụng muốn range query và sort theo thời gian.

~~~json
PUT products
{
  "mappings": {
    "properties": {
      "sku": {
        "type": "keyword"
      },
      "name": {
        "type": "text"
      },
      "price": {
        "type": "scaled_float",
        "scaling_factor": 100
      },
      "status": {
        "type": "keyword"
      },
      "created_at": {
        "type": "date"
      },
      "tags": {
        "type": "keyword"
      }
    }
  }
}
~~~

Mapper không tự tạo ra mapping Elasticsearch theo mọi quy tắc của ứng dụng. Nếu Java serialize price thành chuỗi trong khi Elasticsearch mapping price là số, document có thể bị từ chối hoặc tạo ra dữ liệu không như mong muốn. Nếu tên JSON là createdAt nhưng mapping và query dùng created_at, ứng dụng có thể lưu field sai tên và không truy vấn được như thiết kế.

Vì vậy, cần thống nhất ba thứ: tên property trong Java, tên key trong JSON và tên field trong Elasticsearch mapping.

## 2. JsonpMapper trong Java API Client

Java API Client dùng JSON-P làm lớp giao tiếp JSON ở mức thấp. **JsonpMapper** cung cấp cách chuyển đổi các kiểu Java tùy chỉnh sang JSON-P và ngược lại. Các kiểu request/response do client sinh ra đã có serializer/deserializer riêng; mapper đặc biệt quan trọng khi ứng dụng gửi hoặc nhận object domain của chính mình.

Các implementation thường dùng:

- **JacksonJsonpMapper:** dùng Jackson ObjectMapper và hệ sinh thái annotation/module của Jackson.
- **JsonbJsonpMapper:** dùng Jakarta JSON Binding (JSON-B) và cấu hình Jsonb.
- **JsonpMapper tùy chỉnh:** có thể dùng khi ứng dụng cần một cơ chế serialize/deserialize khác hoặc có quy tắc đặc thù.

Cần chọn một mapper nhất quán cho transport. Không nên serialize một kiểu document bằng quy tắc riêng của ứng dụng, rồi deserialize bằng một mapper khác với cấu hình khác mà không có kiểm thử round-trip.

## 3. Cấu hình JacksonJsonpMapper

Jackson thường được chọn trong ứng dụng Java vì hỗ trợ phong phú cho POJO, annotation, module Java Time, custom serializer/deserializer và cấu hình tương thích schema.

### Dependency cần thiết

Ví dụ Maven với Elasticsearch Java API Client và Jackson:

~~~xml
<dependencies>
    <dependency>
        <groupId>co.elastic.clients</groupId>
        <artifactId>elasticsearch-java</artifactId>
    </dependency>

    <dependency>
        <groupId>com.fasterxml.jackson.core</groupId>
        <artifactId>jackson-databind</artifactId>
    </dependency>

    <dependency>
        <groupId>com.fasterxml.jackson.datatype</groupId>
        <artifactId>jackson-datatype-jsr310</artifactId>
    </dependency>
</dependencies>
~~~

Ví dụ giả định dự án quản lý phiên bản bằng BOM hoặc dependency management. Sử dụng phiên bản Elasticsearch Java API Client tương thích với phiên bản cluster và dependency Jackson được quản lý nhất quán. Tránh khai báo nhiều phiên bản Jackson khác nhau do các thư viện kéo theo.

### Tạo ObjectMapper và transport

Ví dụ cấu hình Jackson cho Java Time và tên ngày giờ:

~~~java
import co.elastic.clients.elasticsearch.ElasticsearchClient;
import co.elastic.clients.json.jackson.JacksonJsonpMapper;
import co.elastic.clients.transport.ElasticsearchTransport;
import co.elastic.clients.transport.rest_client.RestClientTransport;
import com.fasterxml.jackson.databind.DeserializationFeature;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.SerializationFeature;
import com.fasterxml.jackson.databind.json.JsonMapper;
import com.fasterxml.jackson.datatype.jsr310.JavaTimeModule;
import org.apache.http.HttpHost;
import org.elasticsearch.client.RestClient;

ObjectMapper objectMapper = JsonMapper.builder()
    .addModule(new JavaTimeModule())
    .disable(SerializationFeature.WRITE_DATES_AS_TIMESTAMPS)
    .disable(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES)
    .build();

RestClient restClient = RestClient.builder(
    new HttpHost("localhost", 9200, "http")
).build();

ElasticsearchTransport transport = new RestClientTransport(
    restClient,
    new JacksonJsonpMapper(objectMapper)
);

ElasticsearchClient client = new ElasticsearchClient(transport);
~~~

Trong ví dụ:

- **JavaTimeModule** hỗ trợ các kiểu ngày giờ thuộc java.time.
- **WRITE_DATES_AS_TIMESTAMPS** được tắt để ngày giờ thường được serialize thành chuỗi ISO thay vì số timestamp.
- **FAIL_ON_UNKNOWN_PROPERTIES** được tắt để Jackson bỏ qua property không có trong POJO khi đọc document cũ hoặc document có field mới. Đây là lựa chọn tương thích schema; nếu cần phát hiện schema drift nghiêm ngặt, giữ chế độ strict hoặc kiểm tra riêng thay vì âm thầm bỏ qua field.

Đoạn kết nối dùng RestClientTransport phổ biến trong các phiên bản Java API Client tương ứng. Với phiên bản client mới hoặc kiến trúc kết nối khác, hãy dùng transport được tài liệu phiên bản đó khuyến nghị. Trong production, cấu hình TLS, xác thực, timeout và connection pool phù hợp; không dùng HTTP không mã hóa như ví dụ localhost.

ObjectMapper có thể được chia sẻ giữa các request sau khi đã cấu hình xong. Không thay đổi cấu hình mapper liên tục khi client đang xử lý đồng thời.

## 4. Thiết kế kiểu document Java

Một kiểu document nên phản ánh schema nghiệp vụ và mapping Elasticsearch. Ví dụ sản phẩm có SKU, tên, giá, trạng thái, thời điểm tạo và danh sách tag.

~~~java
import com.fasterxml.jackson.annotation.JsonProperty;
import jakarta.json.bind.annotation.JsonbProperty;

import java.math.BigDecimal;
import java.time.Instant;
import java.util.List;

public class ProductDocument {
    public String sku;
    public String name;
    public BigDecimal price;
    public ProductStatus status;

    @JsonProperty("created_at")
    @JsonbProperty("created_at")
    public Instant createdAt;

    public List<String> tags;

    public ProductDocument() {
    }

    public ProductDocument(
        String sku,
        String name,
        BigDecimal price,
        ProductStatus status,
        Instant createdAt,
        List<String> tags
    ) {
        this.sku = sku;
        this.name = name;
        this.price = price;
        this.status = status;
        this.createdAt = createdAt;
        this.tags = tags;
    }
}
~~~

Enum:

~~~java
public enum ProductStatus {
    ACTIVE,
    INACTIVE,
    DISCONTINUED
}
~~~

Các public field giúp ví dụ ngắn gọn. Trong dự án thực tế, có thể dùng private field với getter/setter, constructor hoặc record nếu phiên bản Jackson/JSON-B và cấu hình ứng dụng hỗ trợ. Dùng annotation tương ứng để giữ tên JSON nhất quán.

Với Jackson, **JsonProperty** chỉ định tên property trong JSON. Với JSON-B, **JsonbProperty** thực hiện vai trò tương tự. Có thể đặt cả hai annotation trên cùng property nếu một model được dùng bởi cả hai mapper; nếu không, nên giữ model tách biệt theo chuẩn serialize của dự án.

### Vì sao dùng BigDecimal cho tiền?

Giá trị tiền thường cần quy tắc chính xác về thập phân. **BigDecimal** giữ biểu diễn thập phân ở phía Java tốt hơn double. Ở Elasticsearch, có thể chọn scaled_float với scaling_factor phù hợp, hoặc một kiểu số khác theo yêu cầu truy vấn và độ chính xác.

Ví dụ mapping scaled_float với hệ số 100 biểu diễn hai chữ số thập phân. Ứng dụng cần quy định rõ cách làm tròn trước khi index; không dựa vào phép chuyển đổi ngầm để quyết định nghiệp vụ tài chính.

### Kiểu ngày giờ

- **Instant:** phù hợp cho một thời điểm tuyệt đối, thường serialize thành ISO-8601 UTC, ví dụ 2026-11-29T10:30:00Z.
- **LocalDate:** phù hợp cho ngày lịch không có thời gian hoặc timezone, ví dụ ngày sinh hoặc ngày hiệu lực.
- **OffsetDateTime:** giữ offset đi kèm thời điểm; cần thống nhất việc chuẩn hóa trước khi lưu.
- **LocalDateTime:** không chứa timezone, do đó cần quy ước rõ nếu dùng làm thời điểm trong hệ thống phân tán.

Elasticsearch date lưu giá trị thời gian dưới dạng số nội bộ và hỗ trợ các format đầu vào được khai báo. Nên dùng Instant cho timestamp sự kiện, thống nhất UTC và khai báo format date rõ ràng.

## 5. Ánh xạ tên field và cấu trúc JSON

Tên property Java thường dùng camelCase, trong khi index có thể dùng snake_case. Cần đảm bảo mapper tạo đúng key JSON.

Ví dụ model có property **createdAt** nhưng JSON cần **created_at**:

~~~java
public class OrderDocument {
    public String orderId;
    public String customerId;

    @JsonProperty("created_at")
    @JsonbProperty("created_at")
    public Instant createdAt;
}
~~~

JSON mong đợi:

~~~json
{
  "orderId": "o-1001",
  "customerId": "c-01",
  "created_at": "2026-11-29T10:30:00Z"
}
~~~

Nếu schema dùng snake_case cho mọi field, có thể cấu hình naming strategy của Jackson thay vì annotate từng property. Tuy nhiên, naming strategy cũng phải được kiểm tra với các acronym, tên viết tắt và field ngoại lệ. Không đổi naming strategy sau khi đã có dữ liệu mà chưa kiểm tra tác động tới index và query.

JSON-B hỗ trợ naming strategy thông qua cấu hình tương ứng của provider, nhưng cách đặt tên và khả năng tùy chỉnh phụ thuộc implementation. Khi tên field là hợp đồng dữ liệu quan trọng, annotation tường minh giúp tránh thay đổi ngoài ý muốn.

## 6. Cấu hình JSON-B bằng JsonbJsonpMapper

JSON-B là chuẩn binding JSON của Jakarta. **JsonbJsonpMapper** cho phép Java API Client sử dụng một instance **Jsonb** để chuyển đổi kiểu Java tùy chỉnh.

Dependency minh họa:

~~~xml
<dependency>
    <groupId>jakarta.json.bind</groupId>
    <artifactId>jakarta.json.bind-api</artifactId>
</dependency>

<dependency>
    <groupId>org.eclipse</groupId>
    <artifactId>yasson</artifactId>
</dependency>
~~~

Tạo Jsonb và mapper:

~~~java
import co.elastic.clients.json.JsonpMapper;
import co.elastic.clients.json.jsonb.JsonbJsonpMapper;
import jakarta.json.bind.Jsonb;
import jakarta.json.bind.JsonbBuilder;
import jakarta.json.bind.JsonbConfig;

Jsonb jsonb = JsonbBuilder.create(
    new JsonbConfig()
        .withNullValues(true)
);

JsonpMapper mapper = new JsonbJsonpMapper(jsonb);

ElasticsearchTransport transport = new RestClientTransport(
    restClient,
    mapper
);

ElasticsearchClient client = new ElasticsearchClient(transport);
~~~

Ví dụ bật **withNullValues(true)** để yêu cầu JSON-B ghi cả property null trong JSON. Nếu ứng dụng muốn bỏ field null, có thể cấu hình ngược lại. Cần chọn một quy ước thống nhất vì JSON không có field, field có giá trị null và field có giá trị mặc định có thể mang ý nghĩa nghiệp vụ khác nhau.

### Adapter cho kiểu ngày giờ

Khi provider JSON-B hoặc phiên bản thư viện chưa hỗ trợ kiểu java.time theo định dạng mong muốn, có thể đăng ký adapter tường minh. Ví dụ chuyển Instant thành chuỗi ISO:

~~~java
import jakarta.json.bind.adapter.JsonbAdapter;
import java.time.Instant;

public class InstantAdapter
        implements JsonbAdapter<Instant, String> {

    @Override
    public String adaptToJson(Instant value) {
        return value == null ? null : value.toString();
    }

    @Override
    public Instant adaptFromJson(String value) {
        return value == null ? null : Instant.parse(value);
    }
}
~~~

Đăng ký adapter:

~~~java
Jsonb jsonb = JsonbBuilder.create(
    new JsonbConfig()
        .withAdapters(new InstantAdapter())
        .withNullValues(true)
);
~~~

Adapter giúp định nghĩa rõ format và cách parse. Cần kiểm thử dữ liệu có timezone, dữ liệu thiếu timezone, null và chuỗi không hợp lệ. Không dùng adapter để âm thầm sửa ngày giờ sai nếu nghiệp vụ cần từ chối dữ liệu đó.

### Chọn Jackson hay JSON-B?

| Tiêu chí | Jackson | JSON-B |
|---|---|---|
| Hệ sinh thái | Phổ biến trong ứng dụng Java, nhiều module và extension | Chuẩn Jakarta JSON Binding |
| Cấu hình | ObjectMapper, module, serializer/deserializer | JsonbConfig, adapter và provider |
| Annotation | JsonProperty, JsonFormat, JsonIgnore | JsonbProperty, JsonbDateFormat, JsonbTransient |
| Java Time | Hỗ trợ qua JavaTimeModule | Tùy provider và adapter |
| Tùy biến sâu | Nhiều lựa chọn | Theo API chuẩn và implementation |
| Phù hợp | Dự án đã dùng Jackson hoặc cần tùy biến rộng | Ứng dụng Jakarta muốn theo chuẩn JSON-B |

Không có mapper nào tự động làm mapping Elasticsearch đúng. Hãy chọn theo hệ sinh thái ứng dụng, khả năng kiểm soát format, hiệu năng và cách đội ngũ đang quản lý schema.

## 7. Index document bằng kiểu Java

Sau khi cấu hình client và kiểu document, có thể index object trực tiếp bằng **document(...)**.

~~~java
import co.elastic.clients.elasticsearch.ElasticsearchClient;
import co.elastic.clients.elasticsearch.core.IndexResponse;

import java.math.BigDecimal;
import java.time.Instant;
import java.util.Arrays;
import java.util.List;

ProductDocument product = new ProductDocument(
    "KB-100",
    "Mechanical Keyboard",
    new BigDecimal("89.90"),
    ProductStatus.ACTIVE,
    Instant.parse("2026-11-29T10:30:00Z"),
    Arrays.asList("keyboard", "wireless")
);

IndexResponse response = client.index(i -> i
    .index("products")
    .id(product.sku)
    .document(product)
);

System.out.println(response.result());
~~~

Java API Client gọi JsonpMapper để serialize ProductDocument thành JSON rồi gửi đến Elasticsearch. ID document được truyền riêng qua request; không bắt buộc phải có field id trong _source nếu ứng dụng không cần lưu nó như một property.

Nếu field sku vừa là document ID vừa là dữ liệu nghiệp vụ, có thể lưu cả hai. Khi đó cần hiểu rằng _id là metadata của Elasticsearch, còn sku là field trong _source và mapping.

### Cập nhật document

Index API với cùng ID sẽ thay thế nội dung document hiện tại theo semantics của thao tác index. Nếu cần cập nhật một phần field, dùng Update API:

~~~java
import java.math.BigDecimal;
import java.util.Collections;
import java.util.Map;

client.update(u -> u
        .index("products")
        .id("KB-100")
        .doc(Collections.<String, Object>singletonMap(
            "price",
            new BigDecimal("84.90")
        )),
    ProductDocument.class
);
~~~

Kiểu generic của Update API cần được chọn theo response và cách ứng dụng sử dụng kết quả. Nếu update chỉ gửi một phần document, không deserialize phần kết quả thành một object đầy đủ khi response không chứa source đầy đủ.

## 8. Đọc document thành kiểu Java

Search API cho phép chỉ định class đích để Java API Client deserialize _source.

~~~java
import co.elastic.clients.elasticsearch.core.SearchResponse;
import co.elastic.clients.elasticsearch.core.search.Hit;
import co.elastic.clients.elasticsearch._types.FieldValue;

SearchResponse<ProductDocument> response = client.search(s -> s
        .index("products")
        .query(q -> q
            .term(t -> t
                .field("status")
                .value(FieldValue.of("ACTIVE"))
            )
        )
        .size(20),
    ProductDocument.class
);

for (Hit<ProductDocument> hit : response.hits().hits()) {
    ProductDocument source = hit.source();

    if (source != null) {
        System.out.println(source.sku + " - " + source.name);
    }
}
~~~

Tham số **ProductDocument.class** xác định kiểu _source cần deserialize. Response còn chứa metadata như _id, _index, _score và sort values ở cấp Hit. Các metadata này không tự động trở thành property của ProductDocument.

Nếu ứng dụng cần ID cùng document, có thể dùng **hit.id()**. Không nên giả định field sku luôn bằng _id trừ khi logic ghi dữ liệu bảo đảm điều đó.

### Khi không cần POJO cố định

Với dữ liệu linh hoạt hoặc index có schema thay đổi, có thể dùng **Map** hoặc **JsonData** thay vì POJO cụ thể.

Ví dụ index một Map:

~~~java
import java.util.HashMap;
import java.util.Map;

Map<String, Object> document = new HashMap<>();
document.put("name", "USB Hub");
document.put("price", 24.90);
Map<String, Object> attributes = new HashMap<>();
attributes.put("ports", 7);
attributes.put("color", "black");
document.put("attributes", attributes);

client.index(i -> i
    .index("products")
    .id("HUB-7")
    .document(document)
);
~~~

Map linh hoạt nhưng giảm khả năng kiểm tra kiểu tại compile time. Khi deserialize thành Map, kiểu số có thể phụ thuộc mapper và cấu hình. Nếu cần độ chính xác hoặc kiểu cụ thể, hãy dùng POJO hoặc chuyển đổi rõ ràng thay vì ép kiểu tùy tiện.

**JsonData** hữu ích khi cần giữ một JSON value linh hoạt và chuyển đổi sang kiểu Java khi cần. Với các cấu trúc động, hãy giữ schema và quy tắc chuyển đổi ở một nơi có thể kiểm tra.

## 9. Ánh xạ object lồng nhau, array và nested

Document thực tế thường có object lồng nhau và danh sách phần tử. Ví dụ đơn hàng chứa danh sách item:

~~~json
{
  "order_id": "o-1001",
  "items": [
    {
      "sku": "KB-100",
      "quantity": 2,
      "unit_price": 89.9
    },
    {
      "sku": "MS-200",
      "quantity": 1,
      "unit_price": 24.9
    }
  ]
}
~~~

Mapping có thể dùng object hoặc nested tùy semantics truy vấn:

~~~json
PUT orders
{
  "mappings": {
    "properties": {
      "order_id": {
        "type": "keyword"
      },
      "items": {
        "type": "nested",
        "properties": {
          "sku": {
            "type": "keyword"
          },
          "quantity": {
            "type": "integer"
          },
          "unit_price": {
            "type": "double"
          }
        }
      }
    }
  }
}
~~~

Kiểu Java:

~~~java
public class OrderItem {
    public String sku;
    public Integer quantity;

    @JsonProperty("unit_price")
    @JsonbProperty("unit_price")
    public BigDecimal unitPrice;
}

public class OrderDocument {
    @JsonProperty("order_id")
    @JsonbProperty("order_id")
    public String orderId;

    public List<OrderItem> items;
}
~~~

Elasticsearch mapping nested bảo toàn mối quan hệ giữa các object trong array khi truy vấn nested. Mapper Java chỉ chuyển List<OrderItem> thành JSON array; nó không quyết định field đó là object hay nested. Đây là quyết định của mapping server.

## 10. Kiểm soát null, field thiếu và field không biết

Ba trạng thái sau không giống nhau:

- **Field không xuất hiện:** ứng dụng không gửi property.
- **Field có giá trị null:** JSON chứa key với giá trị null.
- **Field có giá trị mặc định:** ví dụ quantity bằng 0 hoặc status bằng UNKNOWN.

Elasticsearch thường không index giá trị null như một term thông thường. Có thể dùng mapping **null_value** cho một số kiểu field để thay null bằng giá trị index thay thế, nhưng giá trị _source gốc vẫn là null. Cần hiểu khác biệt giữa dữ liệu trong _source và giá trị dùng cho truy vấn.

Ở phía Java, cấu hình Jackson hoặc JSON-B quyết định property null có được ghi ra JSON hay không. Nếu bỏ null, document có thể không chứa field đó; nếu ghi null, _source thể hiện rõ giá trị null. Hãy thống nhất semantics với API và logic update.

### Field mới xuất hiện trong _source

Khi POJO không có property tương ứng với một field mới, mapper có thể bỏ qua hoặc báo lỗi tùy cấu hình. Bỏ qua field giúp client cũ đọc document mới, nhưng cũng có thể che giấu schema drift. Báo lỗi giúp phát hiện thay đổi sớm, nhưng có thể làm client cũ không đọc được dữ liệu mới.

Chọn chính sách theo chiến lược tương thích:

- Với ứng dụng cần backward compatibility, cho phép bỏ qua field chưa biết nhưng theo dõi schema version.
- Với hợp đồng nghiêm ngặt, từ chối field lạ và yêu cầu cập nhật model.
- Với dữ liệu cần giữ nguyên, dùng JsonData hoặc Map có schema validation riêng.
- Không dùng cấu hình bỏ qua field lạ như lý do để bỏ qua kiểm thử tương thích.

## 11. Kiểu số, enum và các lỗi serialize phổ biến

### Số nguyên và số thập phân

Mapping số cần tương thích với kiểu Java:

| Java | Kiểu Elasticsearch thường dùng | Lưu ý |
|---|---|---|
| Integer | integer | Kiểm tra giới hạn 32-bit |
| Long | long | Dùng cho giá trị nguyên lớn |
| Float | float | Độ chính xác thấp hơn double |
| Double | double | Phù hợp nhiều phép tính số thực |
| BigDecimal | scaled_float hoặc kiểu số phù hợp | Xác định scale và quy tắc làm tròn |

Tránh serialize số nghiệp vụ thành chuỗi nếu mapping là numeric. Với tiền, nên dùng BigDecimal và quy tắc scale rõ ràng.

### Enum

Jackson và JSON-B thường serialize enum thành tên enum nếu không cấu hình khác. Ví dụ ProductStatus.ACTIVE trở thành chuỗi "ACTIVE". Do đó, field Elasticsearch thường nên map keyword.

Không đổi tên enum trong Java một cách tùy tiện nếu dữ liệu cũ đã lưu tên đó. Có thể dùng annotation hoặc adapter để giữ giá trị JSON ổn định khi tên constant trong code thay đổi.

### UUID và ID

UUID thường có thể serialize thành chuỗi. Nếu dùng UUID làm _id, truyền qua request id; nếu lưu thêm trong _source, mapping field đó thường là keyword. Giữ định dạng chuẩn và thống nhất chữ hoa/chữ thường nếu ứng dụng so sánh exact match.

### Polymorphic document

Nếu một index chứa nhiều loại document, cần có discriminator rõ ràng, ví dụ document_type. Không dựa vào tên class Java tùy ý lấy từ payload để khởi tạo object. Khi deserialize dữ liệu không tin cậy, polymorphic typing thiếu kiểm soát có thể tạo rủi ro bảo mật.

Dùng một DTO chung với các field tùy chọn, hoặc một bộ adapter/deserializer được allowlist theo discriminator đã xác định. Mapping Elasticsearch cũng cần thiết kế cho các loại document cùng tồn tại trong một index.

## 12. Kiểm tra serialize và deserialize độc lập

Khi gặp lỗi mapping hoặc dữ liệu sai kiểu, kiểm tra JSON được mapper tạo ra trước khi gửi request. Có thể serialize object bằng ObjectMapper của Jackson để xem kết quả:

~~~java
String json = objectMapper
    .writerWithDefaultPrettyPrinter()
    .writeValueAsString(product);

System.out.println(json);
~~~

Với JSON-B:

~~~java
String json = jsonb.toJson(product);
System.out.println(json);
~~~

Đối chiếu JSON này với mapping:

- Tên key có đúng không?
- Số được gửi dưới dạng JSON number hay string?
- Ngày giờ có format và timezone đúng không?
- Enum có đúng giá trị keyword không?
- Object và array có cấu trúc đúng không?
- Null và field thiếu có đúng semantics không?

Có thể kiểm tra ngược bằng deserialize JSON mẫu thành class Java. Đây là cách tách lỗi mapper khỏi lỗi kết nối hoặc lỗi mapping server.

### Round-trip test

Round-trip kiểm tra serialize rồi deserialize lại object:

~~~java
String json = objectMapper.writeValueAsString(product);
ProductDocument restored = objectMapper.readValue(
    json,
    ProductDocument.class
);

if (!product.sku.equals(restored.sku)) {
    throw new IllegalStateException("SKU changed during JSON round-trip");
}
~~~

Không chỉ kiểm tra một field. Nên có test cho ngày giờ, BigDecimal, enum, null, danh sách, object lồng nhau và field mới. Với số thập phân, so sánh bằng BigDecimal.compareTo nếu muốn so sánh giá trị thay vì scale biểu diễn.

Round-trip qua mapper không chứng minh Elasticsearch mapping đúng. Cần thêm integration test index document vào index kiểm thử rồi đọc lại qua Java API Client.

## 13. Xử lý lỗi thường gặp

| Dấu hiệu | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| mapper_parsing_exception | JSON không khớp Elasticsearch mapping | Xem field, reason và caused_by; kiểm tra JSON serialize |
| UnrecognizedPropertyException | Jackson không biết field mới trong JSON | Kiểm tra schema version và FAIL_ON_UNKNOWN_PROPERTIES |
| Ngày giờ bị sai hoặc không parse | Thiếu JavaTimeModule, adapter hoặc format không khớp | In JSON, kiểm tra timezone và mapping date |
| Field bị lưu sai tên | Naming strategy hoặc annotation không đồng nhất | So sánh key JSON với GET _mapping |
| Số thành chuỗi | Serializer hoặc kiểu property là String | Kiểm tra JSON token và mapping numeric |
| Enum không khớp | Giá trị enum khác keyword trong index | Kiểm tra tên serialize và dữ liệu đã lưu |
| List/object không deserialize | Kiểu generic hoặc cấu trúc JSON không đúng | Kiểm tra generic type, nested class và payload |
| Field mới biến mất sau khi đọc | Mapper bỏ qua property không có trong POJO | Kiểm tra unknown-property policy hoặc dùng Map/JsonData |
| BigDecimal thay đổi scale | Quy tắc serialize/deserialize hoặc scaled_float | Kiểm tra scale, rounding và scaling_factor |

Khi lỗi xảy ra trong Bulk API, kiểm tra từng item trong response. Một bulk request có thể chứa document thành công và document thất bại. Không kết luận toàn bộ batch thành công chỉ vì request HTTP đã được xử lý.

## 14. Quy trình thiết kế kiểu document

Khi thêm một loại document mới, nên làm theo trình tự:

1. Xác định schema nghiệp vụ và field nào cần exact match, full-text, range, sort hoặc aggregation.
2. Thiết kế Elasticsearch mapping tương ứng.
3. Thiết kế POJO/record với kiểu Java phù hợp.
4. Quy định tên JSON bằng annotation hoặc naming strategy.
5. Chọn Jackson hoặc JSON-B và cấu hình module/adapter.
6. Kiểm tra JSON serialize và deserialize bằng dữ liệu đại diện.
7. Tạo index thử nghiệm và index một document typed.
8. Đọc lại bằng Search API với class đích.
9. Kiểm tra null, field mới, enum, ngày giờ, số thập phân và object lồng.
10. Đưa model và mapping vào quy trình version hóa cùng template hoặc migration.

Không để mapping và Java class phát triển độc lập. Khi schema thay đổi, cập nhật cả mapping, DTO, serializer, query và dữ liệu kiểm thử. Nếu thay đổi kiểu field không tương thích, tạo index mới và chuyển dữ liệu theo kế hoạch thay vì mong mapper tự điều chỉnh mapping hiện tại.

## 15. Checklist trước khi đưa Java document model vào production

- [ ] Đã phân biệt JsonpMapper với Elasticsearch mapping.
- [ ] Phiên bản Java API Client tương thích với cluster.
- [ ] Chỉ dùng một mapper nhất quán cho transport.
- [ ] Jackson đã đăng ký JavaTimeModule nếu dùng java.time.
- [ ] JSON-B đã cấu hình adapter cho kiểu cần format đặc biệt.
- [ ] Tên JSON khớp chính xác với field trong mapping.
- [ ] Numeric, BigDecimal và scaled_float có quy tắc scale rõ ràng.
- [ ] Enum có giá trị JSON ổn định.
- [ ] Object, nested và array có cấu trúc tương thích mapping.
- [ ] Null, field thiếu và field lạ có chính sách rõ.
- [ ] Đã kiểm tra serialize/deserialize và round-trip.
- [ ] Đã integration test index và search typed trên index thử.
- [ ] Bulk response được kiểm tra theo từng item.
- [ ] TLS, authentication, timeout và connection pool được cấu hình cho production.
- [ ] Có quy trình version hóa schema và reindex khi cần đổi kiểu field.

Jackson và JSON-B là hai lựa chọn để chuyển đổi JSON với kiểu document Java trong Elasticsearch Java API Client. Điều quyết định độ tin cậy là mapper được cấu hình nhất quán, kiểu Java phản ánh đúng dữ liệu nghiệp vụ và JSON tạo ra khớp với Elasticsearch mapping. Hãy kiểm tra cả chiều ghi lẫn chiều đọc bằng dữ liệu thực tế, đặc biệt với ngày giờ, số thập phân, enum, null và object lồng nhau.

