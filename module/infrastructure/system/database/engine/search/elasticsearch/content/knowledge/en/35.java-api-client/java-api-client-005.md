# Tạo index, mapping và alias từ ứng dụng Java

Bài học thuộc chương **Java API Client** của module **DATABASE_ENGINE_SEARCH_ELASTICSEARCH**. Module hướng dẫn dùng Elasticsearch để lập chỉ mục, tìm kiếm toàn văn và phân tích dữ liệu document, từ mapping, analyzer, Query DSL và relevance scoring đến aggregation, vector search. Nội dung cũng thực hành quản trị shard, tối ưu truy vấn, bảo mật, sao lưu và kết nối Java hoặc Spring Data Elasticsearch.

Trong ứng dụng Java, việc tạo index, khai báo mapping và quản lý alias nên được thực hiện bằng Elasticsearch Java API Client. Client cung cấp API có kiểu dữ liệu, builder và model request/response tương ứng với Elasticsearch REST API. Nhờ đó, ứng dụng có thể quản lý cấu trúc dữ liệu ngay trong quy trình khởi động, triển khai hoặc migration mà không phải tự ghép JSON và URL cho từng request.

Bài học này xây dựng một quy trình hoàn chỉnh: kết nối Java API Client, tạo index cùng settings và mapping, gắn alias ngay khi tạo, bổ sung field, chuyển đổi mapping bằng index version mới và đổi alias nguyên tử để ứng dụng tiếp tục sử dụng tên logic ổn định.

## Mục tiêu

Sau bài học, bạn có thể:

- Khởi tạo và quản lý vòng đời Elasticsearch Java API Client.
- Chọn dependency và phiên bản client phù hợp với cluster.
- Tạo index bằng Java với shard settings, analyzer và mapping.
- Khai báo field keyword, text, multi-field, numeric và date.
- Tạo read alias và write alias ngay trong request tạo index.
- Kiểm tra index tồn tại và xử lý xung đột khi nhiều instance khởi động.
- Cập nhật mapping theo hướng tương thích.
- Dùng reindex và alias swap để thay đổi kiểu field an toàn.
- Kiểm tra kết quả bằng Java API Client và vận hành qua Spring.
- Áp dụng quyền tối thiểu, quản lý secret và xử lý lỗi API.

## 1. Vai trò của index, mapping và alias

### 1.1. Index

Index là nơi Elasticsearch lưu các document có cấu trúc và settings liên quan. Khi tạo index, ứng dụng thường phải xác định:

- Số primary shard và replica.
- Analyzer dùng để phân tích văn bản.
- Mapping của từng field.
- Quy tắc dynamic mapping.
- Alias để truy cập index qua tên logic.
- Các setting phục vụ refresh, lifecycle hoặc workload cụ thể.

Một index được tạo với cấu trúc phù hợp sẽ giúp truy vấn, aggregation và lưu trữ hoạt động ổn định. Việc tạo index tùy tiện rồi để dynamic mapping tự quyết định mọi field có thể tạo ra kiểu dữ liệu không phù hợp với nghiệp vụ.

### 1.2. Mapping

Mapping mô tả cách Elasticsearch lưu và xử lý từng field. Một số kiểu thường gặp:

| Kiểu | Mục đích | Ví dụ |
|---|---|---|
| keyword | So khớp chính xác, filter, sort, aggregation | product_id, status, category |
| text | Phân tích từ để tìm kiếm toàn văn | title, description |
| date | Lưu và truy vấn thời gian | created_at, published_at |
| integer, long | Số nguyên | quantity, view_count |
| float, double | Số thực | rating, score |
| scaled_float | Số thập phân theo hệ số scale | price |
| boolean | Giá trị đúng/sai | active |
| object | Nhóm field có cấu trúc | manufacturer |
| nested | Mảng object cần giữ quan hệ từng phần tử khi truy vấn | variants, attributes |

Chọn mapping theo cách ứng dụng sẽ truy vấn field. Ví dụ tên sản phẩm thường cần kiểu text để tìm kiếm, đồng thời cần multi-field keyword để sort hoặc aggregation chính xác.

### 1.3. Alias

Alias là tên logic trỏ tới một hoặc nhiều index. Ứng dụng có thể sử dụng alias thay cho tên index vật lý:

- Read alias cho truy vấn tìm kiếm.
- Write alias cho thao tác index document.
- Alias chung cho một nhóm index theo thời gian hoặc phiên bản.
- Alias dùng trong quá trình chuyển đổi index sau reindex.

Alias giúp ứng dụng không phải biết index vật lý hiện tại có tên gì. Khi tạo index version mới, đội vận hành có thể chuyển alias sang index mới mà không cần đổi tên index hoặc sửa cấu hình ở mọi service.

```mermaid
flowchart LR
    APP["Java application"] --> READ["products-read"]
    APP --> WRITE["products-write"]
    READ --> V1["products-v1"]
    WRITE --> V1
    V2["products-v2"] -.->|"alias switch"| READ
    V2 -.->|"alias switch"| WRITE
```

Alias không thay thế quyền bảo mật. Filter của alias có thể giới hạn document được nhìn thấy trong search, nhưng không nên dùng alias filter làm ranh giới authorization giữa các tenant. Hãy cấu hình index privileges, document-level security hoặc cơ chế phân quyền phù hợp.

## 2. Thêm Elasticsearch Java API Client vào dự án

### 2.1. Chọn phiên bản

Elasticsearch Java API Client là client chính thức có API typed cho Java. Artifact Maven có tên:

```xml
<dependency>
    <groupId>co.elastic.clients</groupId>
    <artifactId>elasticsearch-java</artifactId>
    <version>${elasticsearch.client.version}</version>
</dependency>
```

Nếu dùng Jackson để ánh xạ JSON, thêm dependency Jackson phù hợp với phiên bản Spring Boot hoặc ứng dụng:

```xml
<dependency>
    <groupId>com.fasterxml.jackson.core</groupId>
    <artifactId>jackson-databind</artifactId>
</dependency>
```

Ví dụ trong bài dùng API kiểu Elasticsearch Java API Client 8.x với Apache low-level RestClient và RestClientTransport. Khi triển khai, chọn phiên bản client tương thích với phiên bản cluster theo ma trận hỗ trợ chính thức. Không nâng major version của client độc lập với kế hoạch nâng cấp cluster và transport.

Quản lý version qua Maven property hoặc dependency management để các module dùng cùng một phiên bản. Tránh khai báo nhiều phiên bản Elasticsearch client khác nhau trong cùng ứng dụng.

### 2.2. Tạo client cho môi trường phát triển

Ví dụ tối giản chạy local Elasticsearch không bật TLS:

```java
import co.elastic.clients.elasticsearch.ElasticsearchClient;
import co.elastic.clients.json.jackson.JacksonJsonpMapper;
import co.elastic.clients.transport.ElasticsearchTransport;
import co.elastic.clients.transport.rest_client.RestClientTransport;
import org.apache.http.HttpHost;
import org.elasticsearch.client.RestClient;

public final class ElasticsearchClients {

    private ElasticsearchClients() {
    }

    public static void main(String[] args) throws Exception {
        RestClient restClient = RestClient.builder(
            new HttpHost("localhost", 9200, "http")
        ).build();

        ElasticsearchTransport transport =
            new RestClientTransport(
                restClient,
                new JacksonJsonpMapper()
            );

        ElasticsearchClient client =
            new ElasticsearchClient(transport);

        try {
            boolean exists = client.indices()
                .exists(request -> request.index("products-v1"))
                .value();

            System.out.println("products-v1 exists: " + exists);
        } finally {
            // Đóng low-level client để giải phóng connection pool.
            restClient.close();
        }
    }
}
```

`RestClientTransport` chuyển request typed của Java API Client thành HTTP request và ánh xạ response JSON về model Java. `JacksonJsonpMapper` dùng Jackson để xử lý JSON.

Client và transport nên được tái sử dụng trong suốt vòng đời ứng dụng. Không tạo một RestClient mới cho mỗi request nghiệp vụ vì việc này làm tăng số connection pool và chi phí khởi tạo.

### 2.3. Kết nối production

Trong production, Elasticsearch thường dùng HTTPS và xác thực. Ứng dụng cần:

- Trust CA certificate của cluster hoặc certificate chain do tổ chức quản lý.
- Xác minh hostname và certificate.
- Dùng API key hoặc service account phù hợp với workload.
- Lấy secret từ secret manager hoặc biến môi trường được bảo vệ.
- Giới hạn quyền của tài khoản chỉ ở index và API mà service cần.
- Cấu hình connect timeout, socket timeout và retry phù hợp.

Không tắt certificate validation hoặc dùng trust-all SSL context để né lỗi TLS. Không hardcode API key, mật khẩu hoặc private key vào source code, Docker image hay file cấu hình được commit.

Cách cấu hình TLS và authentication phụ thuộc phiên bản low-level REST transport. Hãy dùng ví dụ kết nối tương ứng với đúng phiên bản client đang cài đặt; phần tạo index, mapping và alias ở các mục tiếp theo sử dụng ElasticsearchClient nên có thể giữ nguyên.

## 3. Tổ chức client trong ứng dụng Spring

Một ứng dụng Spring nên tạo client như singleton bean và đóng low-level RestClient khi application context dừng.

Ví dụ cấu hình tối giản cho local development:

```java
import co.elastic.clients.elasticsearch.ElasticsearchClient;
import co.elastic.clients.json.jackson.JacksonJsonpMapper;
import co.elastic.clients.transport.rest_client.RestClientTransport;
import org.apache.http.HttpHost;
import org.elasticsearch.client.RestClient;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class ElasticsearchConfiguration {

    @Bean(destroyMethod = "close")
    RestClient elasticsearchRestClient() {
        return RestClient.builder(
            new HttpHost("localhost", 9200, "http")
        ).build();
    }

    @Bean
    ElasticsearchClient elasticsearchClient(
        RestClient elasticsearchRestClient
    ) {
        var transport = new RestClientTransport(
            elasticsearchRestClient,
            new JacksonJsonpMapper()
        );

        return new ElasticsearchClient(transport);
    }
}
```

Bean RestClient được Spring đóng khi context dừng. Các service nghiệp vụ nhận ElasticsearchClient qua constructor injection:

```java
import co.elastic.clients.elasticsearch.ElasticsearchClient;
import org.springframework.stereotype.Service;

@Service
public class ProductIndexService {

    private final ElasticsearchClient client;

    public ProductIndexService(ElasticsearchClient client) {
        this.client = client;
    }
}
```

Không khởi tạo client bên trong từng method của service. Nếu ứng dụng dùng Spring Boot Elasticsearch starter hoặc Spring Data Elasticsearch, kiểm tra xem hệ thống đã tự cấu hình client/transport hay chưa để tránh tạo hai connection pool không cần thiết.

## 4. Tạo index với settings và mapping

### 4.1. Thiết kế mapping cho sản phẩm

Giả sử ứng dụng quản lý sản phẩm với các field:

| Field | Mapping | Lý do |
|---|---|---|
| product_id | keyword | Định danh và filter chính xác |
| name | text | Tìm kiếm toàn văn |
| name.raw | keyword | Sort hoặc aggregation theo tên |
| category | keyword | Filter và aggregation |
| price | scaled_float | Giá tiền với hai chữ số thập phân |
| active | boolean | Lọc sản phẩm đang hoạt động |
| created_at | date | Lọc và sắp xếp theo thời gian |

Tên sản phẩm dùng multi-field: field chính là text, subfield `raw` là keyword. Một document có thể được tìm kiếm theo token ở `name` và được sort theo `name.raw`.

### 4.2. Tạo index bằng typed builder

Ví dụ tạo index `products-v1` với ba primary shard, một replica và mapping tường minh:

```java
import co.elastic.clients.elasticsearch.ElasticsearchClient;
import co.elastic.clients.elasticsearch._types.mapping.DynamicMapping;
import co.elastic.clients.elasticsearch.indices.CreateIndexResponse;

import java.io.IOException;

public class ProductIndexCreator {

    private final ElasticsearchClient client;

    public ProductIndexCreator(ElasticsearchClient client) {
        this.client = client;
    }

    public CreateIndexResponse createProductsIndex()
        throws IOException {

        return client.indices().create(create -> create
            .index("products-v1")
            .settings(settings -> settings
                .numberOfShards("3")
                .numberOfReplicas("1")
                .refreshInterval("1s")
            )
            .mappings(mapping -> mapping
                .dynamic(DynamicMapping.Strict)
                .properties("product_id", property ->
                    property.keyword(keyword -> keyword)
                )
                .properties("name", property ->
                    property.text(text -> text
                        .analyzer("standard")
                        .fields("raw", field ->
                            field.keyword(keyword -> keyword)
                        )
                    )
                )
                .properties("category", property ->
                    property.keyword(keyword -> keyword)
                )
                .properties("price", property ->
                    property.scaledFloat(number ->
                        number.scalingFactor(100.0)
                    )
                )
                .properties("active", property ->
                    property.boolean_(booleanType -> booleanType)
                )
                .properties("created_at", property ->
                    property.date(date -> date
                        .format("strict_date_optional_time||epoch_millis")
                    )
                )
            )
        );
    }
}
```

Trong ví dụ:

- `numberOfShards("3")` đặt ba primary shard. Đây là lựa chọn kiến trúc cần cân nhắc theo dung lượng và workload, không phải con số mặc định phù hợp với mọi index.
- `numberOfReplicas("1")` tạo một replica cho mỗi primary shard.
- `refreshInterval("1s")` đặt refresh interval minh họa cho index có nhu cầu search gần thời gian thực.
- `DynamicMapping.Strict` từ chối document có field không được khai báo trong mapping.
- `scaledFloat` lưu số theo scaling factor; với hệ số 100, giá trị 125.50 được biểu diễn theo độ chính xác hai chữ số thập phân.

Với tiền tệ, cần xác định rõ đơn vị và quy tắc làm tròn trong domain model. Không dùng float/double để tính toán tài chính nếu nghiệp vụ yêu cầu độ chính xác thập phân; có thể lưu số tiền theo đơn vị nhỏ nhất bằng long hoặc dùng scaled_float theo thiết kế đã kiểm thử.

### 4.3. Vì sao dùng dynamic strict?

Dynamic mapping mặc định có thể tự tạo field khi document mới chứa thuộc tính chưa từng xuất hiện. Điều này thuận tiện khi ingest dữ liệu linh hoạt nhưng có thể tạo mapping ngoài ý muốn.

`strict` khiến Elasticsearch từ chối document có field không được khai báo. Cách này hữu ích với schema nghiệp vụ ổn định vì lỗi được phát hiện sớm tại thời điểm ghi.

Nếu muốn cho phép một số thuộc tính mở rộng, có thể dùng object field với dynamic policy phù hợp hoặc khai báo dynamic templates. Hãy chọn theo hợp đồng dữ liệu thay vì bật dynamic mapping tùy tiện.

### 4.4. Tạo index cùng alias trong một request

Có thể khai báo alias ngay khi tạo index:

```java
client.indices().create(create -> create
    .index("products-v1")
    .mappings(mapping -> mapping
        .properties("product_id", p -> p.keyword(k -> k))
        .properties("name", p -> p.text(t -> t
            .fields("raw", f -> f.keyword(k -> k))
        ))
    )
    .aliases("products-read", alias -> alias
        .isWriteIndex(false)
    )
    .aliases("products-write", alias -> alias
        .isWriteIndex(true)
    )
);
```

Tạo index và alias trong cùng request giúp tránh khoảng thời gian index đã tồn tại nhưng alias chưa được gắn. Nếu ứng dụng chỉ dùng một alias trỏ đến một index cho cả đọc và ghi, có thể đặt rõ `isWriteIndex(true)` để thể hiện ý định.

Khi một alias trỏ đến nhiều index, cần xác định write index. Nếu không có write index rõ ràng, thao tác ghi qua alias có thể bị từ chối vì Elasticsearch không biết phải ghi vào index nào.

### 4.5. Kiểm tra kết quả

Dùng API typed để xác nhận index tồn tại:

```java
boolean exists = client.indices()
    .exists(request -> request.index("products-v1"))
    .value();

if (!exists) {
    throw new IllegalStateException(
        "Index products-v1 was not created"
    );
}
```

Có thể kiểm tra mapping hoặc alias bằng các API tương ứng:

```java
var mappings = client.indices()
    .getMapping(request -> request.index("products-v1"));

var aliases = client.indices()
    .getAlias(request -> request.name("products-read"));
```

Đọc response và xác minh field, analyzer, settings, alias name cùng write-index flag. Không chỉ dựa vào việc create API trả về acknowledged; cần xác minh cấu trúc mà ứng dụng mong đợi.

## 5. Tạo index theo cách idempotent

Ứng dụng có thể có nhiều instance khởi động cùng lúc. Nếu mọi instance đều chạy create index, một instance tạo thành công còn instance khác có thể nhận lỗi index đã tồn tại.

### 5.1. Kiểm tra tồn tại trước khi tạo

Một cách đơn giản:

```java
boolean exists = client.indices()
    .exists(request -> request.index("products-v1"))
    .value();

if (!exists) {
    client.indices().create(request -> request
        .index("products-v1")
        .mappings(mapping -> mapping
            .properties("product_id", p -> p.keyword(k -> k))
            .properties("name", p -> p.text(t -> t))
        )
    );
}
```

Tuy nhiên, thao tác exists rồi create không phải một transaction. Hai instance có thể cùng thấy index chưa tồn tại, sau đó cùng gửi create. Instance đến sau vẫn có thể nhận lỗi resource_already_exists_exception.

Vì vậy, phải xử lý trường hợp cạnh tranh một cách có chủ đích. Có thể để một migration job duy nhất chịu trách nhiệm tạo index, hoặc bắt lỗi xung đột rồi đọc lại mapping/settings để xác minh index đã tồn tại đúng cấu trúc.

### 5.2. Không dùng create failure như bằng chứng schema đúng

Index đã tồn tại không có nghĩa mapping hiện tại tương thích với phiên bản ứng dụng mới. Khi gặp resource_already_exists_exception:

1. Đọc mapping và settings hiện tại.
2. So sánh với schema mong muốn.
3. Xác định khác biệt có thể bổ sung bằng put mapping hay cần index version mới.
4. Không tự động xóa index đang chứa dữ liệu.
5. Ghi log rõ index, thao tác và nguyên nhân.

Đối với production, schema migration nên là bước triển khai được kiểm soát thay vì một side effect không kiểm tra trong mọi instance ứng dụng.

## 6. Bổ sung mapping cho index hiện có

Elasticsearch cho phép thêm field mới vào mapping của index hiện tại. Ví dụ thêm trường `brand` kiểu keyword:

```java
client.indices().putMapping(request -> request
    .index("products-v1")
    .properties("brand", property ->
        property.keyword(keyword -> keyword)
    )
);
```

Sau khi cập nhật, document mới có thể ghi field brand. Document cũ không tự có giá trị brand; nếu cần backfill, phải dùng update-by-query, reindex hoặc quy trình cập nhật dữ liệu từ nguồn nghiệp vụ.

### 6.1. Những thay đổi mapping không thể sửa trực tiếp

Không thể đổi kiểu của một field đã tồn tại theo cách an toàn bằng put mapping. Ví dụ field `price` đang là keyword thì không thể chuyển trực tiếp thành scaled_float chỉ bằng một mapping update.

Các thay đổi thường cần tạo index mới:

- Đổi field type.
- Thay analyzer của field đã được index.
- Thay cấu trúc nested/object theo cách không tương thích.
- Thay đổi cách chuẩn hóa dữ liệu đã được lập chỉ mục.

Trong các trường hợp này, tạo index version mới với mapping mong muốn, reindex dữ liệu, xác minh rồi chuyển alias.

### 6.2. Cập nhật mapping không tự phân tích lại document cũ

Thêm multi-field hoặc field mới chỉ áp dụng cho document được index lại sau thời điểm mapping thay đổi. Document cũ cần được reindex hoặc update theo cách thích hợp để field mới có giá trị trong inverted index/doc values.

Đây là lý do cần lập kế hoạch backfill khi thêm subfield dùng cho sort hoặc aggregation.

## 7. Dùng alias để ứng dụng không phụ thuộc tên index vật lý

### 7.1. Gắn alias sau khi index đã tồn tại

Có thể thêm alias bằng Update Aliases API:

```java
import co.elastic.clients.elasticsearch.indices.AliasAction;

import java.util.List;

List<AliasAction> actions = List.of(
    AliasAction.of(action -> action.add(add -> add
        .index("products-v1")
        .alias("products-read")
    )),
    AliasAction.of(action -> action.add(add -> add
        .index("products-v1")
        .alias("products-write")
        .isWriteIndex(true)
    ))
);

client.indices().updateAliases(request ->
    request.actions(actions)
);
```

Thao tác update aliases được Elasticsearch áp dụng như một cập nhật metadata nguyên tử. Với một request chứa nhiều action, ứng dụng không phải tạo từng alias trong các request độc lập rồi để lộ trạng thái trung gian.

### 7.2. Dùng alias trong thao tác đọc và ghi

Ứng dụng có thể dùng alias như index name trong các API search và index:

Trong ví dụ, `product` là object domain/DTO của ứng dụng và `ProductDocument` là kiểu Java dùng để deserialize `_source`.

```java
// Ghi qua write alias.
client.index(request -> request
    .index("products-write")
    .id("P-1001")
    .document(product)
);

// Đọc qua read alias.
var response = client.search(request -> request
        .index("products-read")
        .query(query -> query
            .term(term -> term
                .field("product_id")
                .value(value -> value.stringValue("P-1001"))
            )
        ),
    ProductDocument.class
);
```

Alias giúp thay index vật lý mà không phải thay tên trong service. Tuy nhiên, hãy bảo đảm write alias có đúng một write index và mapping của các index mà read alias trỏ tới tương thích với cùng kiểu document mà ứng dụng mong đợi.

### 7.3. Alias filter và routing

Alias có thể gắn filter hoặc routing để giới hạn cách truy vấn một nhóm document. Ví dụ alias theo trạng thái active có thể dùng filter term trên field active.

Alias filter chỉ áp dụng cho search thông qua alias. Nó không phải một cơ chế bảo mật thay thế index privileges hoặc document-level security. Người dùng có quyền truy cập trực tiếp index vẫn có thể truy vấn dữ liệu ngoài filter của alias.

Nếu dùng routing, cần bảo đảm ứng dụng ghi và đọc cùng routing value. Sai routing có thể khiến document đã ghi không xuất hiện trong truy vấn qua alias được định tuyến.

## 8. Thay index bằng alias swap

Đây là quy trình quan trọng khi mapping cũ không còn phù hợp.

Giả sử ứng dụng đang dùng:

- Physical index: `products-v1`.
- Read alias: `products-read`.
- Write alias: `products-write`.

Cần chuyển sang `products-v2` với mapping mới.

### 8.1. Tạo index version mới

Tạo index mới với mapping và settings đã được kiểm thử. Gắn alias vào index mới sau khi dữ liệu được kiểm chứng hoặc chuẩn bị alias cutover ở bước cuối.

```java
client.indices().create(request -> request
    .index("products-v2")
    .settings(settings -> settings
        .numberOfShards("3")
        .numberOfReplicas("1")
    )
    .mappings(mapping -> mapping
        .dynamic(DynamicMapping.Strict)
        .properties("product_id", p -> p.keyword(k -> k))
        .properties("name", p -> p.text(t -> t
            .fields("raw", f -> f.keyword(k -> k))
        ))
        .properties("price", p -> p.scaledFloat(s ->
            s.scalingFactor(100.0)
        ))
        .properties("brand", p -> p.keyword(k -> k))
    )
);
```

### 8.2. Reindex dữ liệu

Reindex sao chép document từ source sang destination. Destination phải được tạo trước với mapping và settings mong muốn.

Ví dụ:

```java
var reindexResponse = client.reindex(request -> request
    .source(source -> source.index("products-v1"))
    .dest(destination -> destination.index("products-v2"))
    .waitForCompletion(true)
);

System.out.println(
    "Reindexed: " + reindexResponse.created()
);
System.out.println(
    "Updated: " + reindexResponse.updated()
);
System.out.println(
    "Failures: " + reindexResponse.failures().size()
);
```

Với tập dữ liệu lớn, reindex có thể chạy lâu và tạo tải search/indexing. Có thể dùng task bất đồng bộ, theo dõi tiến độ và chia giai đoạn migration. Nếu source vẫn tiếp tục nhận ghi trong khi reindex, phải có chiến lược đồng bộ phần thay đổi phát sinh sau thời điểm bắt đầu, ví dụ dual-write có kiểm soát, tạm dừng writer trong cutover hoặc dùng một quy trình CDC/reconciliation.

Reindex không tự sao chép index settings, mapping, template hoặc alias. Hãy tạo destination với cấu hình đúng trước khi reindex và kiểm tra các lỗi từng document trong response.

### 8.3. Xác minh trước khi chuyển alias

Kiểm tra tối thiểu:

- Số document và các nhóm dữ liệu quan trọng.
- Mapping và settings của index mới.
- Một tập truy vấn nghiệp vụ đại diện.
- Sort, aggregation và analyzer behavior.
- Document bị lỗi hoặc bị bỏ qua trong reindex.
- Các thay đổi phát sinh trong lúc migration.

Không chuyển alias chỉ vì reindex request đã hoàn tất. Phải xác minh dữ liệu đích đáp ứng yêu cầu nghiệp vụ.

### 8.4. Swap alias nguyên tử

Dùng một Update Aliases request để gỡ alias khỏi index cũ và gắn vào index mới:

```java
List<AliasAction> swapActions = List.of(
    AliasAction.of(action -> action.remove(remove -> remove
        .index("products-v1")
        .alias("products-read")
    )),
    AliasAction.of(action -> action.remove(remove -> remove
        .index("products-v1")
        .alias("products-write")
    )),
    AliasAction.of(action -> action.add(add -> add
        .index("products-v2")
        .alias("products-read")
    )),
    AliasAction.of(action -> action.add(add -> add
        .index("products-v2")
        .alias("products-write")
        .isWriteIndex(true)
    ))
);

client.indices().updateAliases(request ->
    request.actions(swapActions)
);
```

Tất cả thay đổi alias trong request được áp dụng nguyên tử ở cấp cluster metadata. Consumer sử dụng alias sẽ thấy index cũ hoặc index mới sau cutover, không thấy một trạng thái chỉ có một nửa action đã áp dụng.

Sau swap, đọc alias metadata và chạy smoke test đọc/ghi. Giữ index cũ trong thời gian rollback được phê duyệt; không xóa ngay trước khi xác nhận ứng dụng ổn định.

## 9. Tạo index theo thời gian và rollover

Với dữ liệu tăng liên tục như log, event hoặc giao dịch, có thể dùng index theo phiên bản hoặc thời gian và alias để chuyển index ghi.

Ví dụ một alias `events-write` trỏ tới index hiện hành. Khi rollover, Elasticsearch tạo index mới và chuyển write index theo điều kiện đã cấu hình.

Java API Client cung cấp Rollover API:

```java
var rolloverResponse = client.indices().rollover(request ->
    request.alias("events-write")
        .conditions(condition -> condition
            .maxPrimaryShardSize("40gb")
            .maxAge("1d")
        )
);
```

Tên điều kiện và khả năng hỗ trợ phụ thuộc phiên bản Elasticsearch. Trước khi gọi rollover, cần có write alias và cấu hình naming/rollover phù hợp. Có thể quản lý lifecycle bằng index template và ILM thay vì tự triển khai logic tạo index thủ công trong mỗi ứng dụng.

Đối với hệ thống nhiều service cùng ghi một loại dữ liệu, nên để một thành phần quản lý lifecycle chịu trách nhiệm rollover. Các producer chỉ ghi qua alias ổn định.

## 10. Xử lý lỗi và tính idempotent trong Java

### 10.1. Các lỗi phổ biến

| Lỗi | Nguyên nhân | Hướng xử lý |
|---|---|---|
| resource_already_exists_exception | Index đã tồn tại | Đọc lại mapping/settings; không xóa index tự động |
| mapper_parsing_exception | Document không khớp mapping | Kiểm tra field type, dynamic strict và dữ liệu |
| illegal_argument_exception | Settings, mapping hoặc alias không hợp lệ | Đọc error reason và sửa request |
| security_exception | Thiếu cluster/index privilege | Cấp quyền tối thiểu cần thiết |
| connection timeout | Network hoặc cluster không phản hồi | Kiểm tra endpoint, TLS, pool và timeout |
| version incompatibility | Client/cluster không tương thích | Dùng client version được hỗ trợ |
| alias_missing_exception | Alias hoặc index không tồn tại | Kiểm tra trạng thái alias trước thao tác |

### 10.2. Phân biệt lỗi retry được và không retry được

Lỗi kết nối tạm thời, timeout hoặc HTTP 429 có thể cần retry theo exponential backoff và giới hạn số lần. Lỗi mapping, alias hoặc permission thường không tự hết nếu gửi lại cùng request.

Không retry vô hạn thao tác create index khi nhận resource_already_exists_exception. Hãy xác minh trạng thái hiện tại rồi quyết định tiếp tục hay báo lỗi migration.

### 10.3. Không để mọi instance cùng migration

Một mô hình ổn định là tách migration khỏi vòng đời request:

1. Pipeline triển khai chạy migration job với quyền quản trị index.
2. Migration job kiểm tra phiên bản schema và thực hiện thay đổi.
3. Ứng dụng runtime chỉ dùng quyền đọc/ghi qua alias.
4. Sau migration, smoke test xác nhận mapping và alias.
5. Nếu migration thất bại, pipeline dừng triển khai và giữ nguyên trạng thái hiện tại.

Cách này giảm race condition giữa các instance và giới hạn quyền quản trị index trong runtime application.

## 11. Kiểm tra mapping, settings và alias qua API

Các REST API tương đương giúp đối chiếu request Java với trạng thái cluster.

Kiểm tra mapping:

```http
GET /products-v1/_mapping
```

Kiểm tra settings:

```http
GET /products-v1/_settings
```

Kiểm tra alias:

```http
GET /_alias/products-read
GET /_alias/products-write
```

Kiểm tra shard và health:

```http
GET /_cat/indices/products-*?v
GET /_cat/shards/products-*?v
GET /_cluster/health/products-v1
```

Đối chiếu các response với cấu hình Java đã khai báo. Nếu index yellow, kiểm tra replica allocation và số node phù hợp. Nếu mapping không đúng, xác định liệu có thể bổ sung field hay cần tạo index version mới.

## 12. Bài thực hành

Xây dựng một service Java quản lý index cho catalog sản phẩm.

### Dữ liệu mẫu

Document sản phẩm:

```json
{
  "product_id": "P-1001",
  "name": "Mechanical Keyboard",
  "category": "accessories",
  "price": 1250000,
  "active": true,
  "created_at": "2026-11-29T10:30:00Z"
}
```

### Nhiệm vụ

1. Thêm dependency Elasticsearch Java API Client vào dự án.
2. Tạo ElasticsearchClient singleton và cấu hình đóng transport khi ứng dụng dừng.
3. Tạo index `products-v1` với mapping cho product_id, name, category, price, active và created_at.
4. Tạo read alias `products-read` và write alias `products-write` ngay trong create request.
5. Dùng Java API Client index document qua write alias.
6. Truy vấn document qua read alias.
7. Bổ sung field `brand` bằng put mapping.
8. Kiểm tra mapping và alias sau mỗi thay đổi.
9. Tạo `products-v2` với một thay đổi mapping không thể cập nhật trực tiếp.
10. Reindex dữ liệu và kiểm tra failures, document count và truy vấn.
11. Swap alias bằng một Update Aliases request.
12. Chạy smoke test đọc/ghi qua alias và ghi lại kết quả.

### Câu hỏi thảo luận

- Vì sao ứng dụng nên dùng alias thay cho tên index vật lý?
- Khi nào có thể dùng put mapping và khi nào phải tạo index mới?
- Vì sao create index và gắn alias trong cùng request có lợi?
- Nếu hai instance cùng khởi động và tạo một index, cần xử lý race condition thế nào?
- Alias write index có ý nghĩa gì khi alias trỏ tới nhiều index?
- Vì sao reindex không tự sao chép mapping và settings?
- Điều gì xảy ra nếu source tiếp tục nhận write trong lúc reindex?
- Vì sao cần giữ index cũ sau khi alias swap?
- Alias filter có thể thay thế index privilege hoặc document-level security không?
- Vì sao migration job nên có quyền rộng hơn runtime application?

## 13. Checklist production

- [ ] Đã chọn Java API Client version tương thích với Elasticsearch cluster.
- [ ] Đã quản lý dependency version tập trung.
- [ ] Đã dùng một client/transport singleton cho application lifecycle.
- [ ] Đã cấu hình HTTPS, CA trust và authentication an toàn.
- [ ] Đã lưu secret bên ngoài source code.
- [ ] Đã xác định primary shard, replica và refresh settings theo workload.
- [ ] Đã khai báo mapping cho field nghiệp vụ quan trọng.
- [ ] Đã chọn dynamic mapping policy phù hợp.
- [ ] Đã kiểm tra multi-field cho text cần sort hoặc aggregation.
- [ ] Đã tạo alias đọc/ghi với write index rõ ràng.
- [ ] Đã kiểm tra index tồn tại và xử lý race condition khi create.
- [ ] Đã phân biệt mapping update bổ sung với thay đổi cần reindex.
- [ ] Đã tạo destination index trước khi reindex.
- [ ] Đã có cách đồng bộ thay đổi phát sinh trong lúc migration.
- [ ] Đã swap alias trong một request nguyên tử.
- [ ] Đã xác minh mapping, settings, alias và truy vấn sau cutover.
- [ ] Đã có rollback plan và thời gian giữ index cũ.
- [ ] Đã giới hạn quyền runtime application và migration job riêng biệt.

Tạo index, mapping và alias từ Java API Client giúp cấu trúc dữ liệu được quản lý bằng code và có thể kiểm tra trong quy trình triển khai. Hãy định nghĩa mapping rõ ràng, tạo alias cùng index khi phù hợp và dùng alias swap để chuyển phiên bản index an toàn. Với thay đổi không tương thích, tạo index mới, reindex, xác minh rồi mới chuyển traffic; không sửa kiểu field đang tồn tại hoặc xóa index cũ khi chưa có phương án rollback.

