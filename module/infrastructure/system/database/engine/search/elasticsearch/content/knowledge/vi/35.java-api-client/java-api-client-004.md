# Fluent builder, kiểu request/response và kiểm tra lỗi biên dịch

Trong module **DATABASE_ENGINE_SEARCH_ELASTICSEARCH**, bạn học cách dùng Elasticsearch để lập chỉ mục, tìm kiếm toàn văn và phân tích dữ liệu document, từ mapping, analyzer, Query DSL và relevance scoring đến aggregation, vector search. Bài học thuộc chương **Java API Client**, tập trung vào cách xây dựng request bằng fluent builder, cách Java API Client biểu diễn request/response bằng kiểu dữ liệu cụ thể và cách tận dụng compiler để phát hiện lỗi sớm.

Java API Client là thư viện Java chính thức để gọi Elasticsearch. Client cung cấp các lớp request/response được sinh theo API specification, hỗ trợ kiểu dữ liệu rõ ràng, builder lồng nhau, lambda expression và object mapper. Những cơ chế này giúp IDE gợi ý đúng thuộc tính, compiler kiểm tra kiểu đối số và ứng dụng đọc response có cấu trúc.

Tuy nhiên, kiểm tra kiểu ở Java có một ranh giới: compiler hiểu kiểu Java và chữ ký API, nhưng không biết mapping thực tế trong cluster, tên index có tồn tại hay người dùng có quyền truy cập hay không. Một số thuộc tính bắt buộc còn được kiểm tra khi builder chạy build(), không phải ở thời điểm biên dịch. Bài học này phân biệt rõ các lớp kiểm tra để bạn biết lỗi xuất hiện ở đâu và xử lý đúng chỗ.

## 1. Java API Client và phiên bản thư viện

Java API Client có các đặc điểm chính:

- Request và response có kiểu Java cụ thể cho từng Elasticsearch API.
- API blocking và asynchronous có thể dùng cùng một transport.
- Fluent builder và lambda giúp tạo request lồng nhau mà không phải tự dựng JSON.
- Object mapper chuyển đổi giữa document Java và JSON.
- Transport xử lý HTTP, TLS, connection pooling, node selection và các chi tiết mạng.

### 1.1. Chọn phiên bản tương thích

Tài liệu hiện hành minh họa Java 17 trở lên và artifact **co.elastic.clients:elasticsearch-java:9.5.0**. Hãy chọn nhánh client phù hợp với major version Elasticsearch đang chạy. Client có chính sách forward compatibility trong phạm vi được tài liệu hóa, nhưng client cũ không tự có các API hoặc tính năng mới của server mới hơn.

| Elasticsearch server | Nhánh Java API Client cần xem xét |
|---|---|
| 9.x | 9.x |
| 8.x | Nhánh 8.x còn được hỗ trợ; kiểm tra ma trận phiên bản hiện hành, hiện tài liệu nêu 8.19 |

Client 8.12 không tự động có các method tương ứng với API mới xuất hiện ở server 8.13. Muốn dùng tính năng mới, cần nâng client lên phiên bản có hỗ trợ tính năng đó. Ngược lại, trước khi nâng major version, hãy kiểm tra breaking changes và các thư viện HTTP đi kèm.

### 1.2. Thêm dependency Maven

Ví dụ với Java API Client 9.5.0:

~~~xml
<dependency>
    <groupId>co.elastic.clients</groupId>
    <artifactId>elasticsearch-java</artifactId>
    <version>9.5.0</version>
</dependency>
~~~

Gradle:

~~~groovy
dependencies {
    implementation("co.elastic.clients:elasticsearch-java:9.5.0")
}
~~~

Trong nhánh 9.x, REST 5 Client là HTTP implementation mặc định và được kéo theo dependency của elasticsearch-java. Legacy REST Client dựa trên Apache HttpClient 4 là lựa chọn cũ; từ 9.0, nếu ứng dụng tiếp tục dùng legacy client thì phải khai báo dependency đó tường minh.

Không trộn ngẫu nhiên nhiều phiên bản elasticsearch-java, elasticsearch-rest-client, Jackson hoặc Jakarta JSON-P. Nếu gặp NoSuchMethodError, NoClassDefFoundError hoặc ClassNotFoundException, hãy kiểm tra dependency tree và sự tương thích giữa các thư viện trước khi sửa code nghiệp vụ.

## 2. Cấu trúc client và namespace API

Java API Client được tổ chức theo nhóm API, gọi là namespace. ElasticsearchClient là điểm vào chính. Các nhóm như indices, cluster, cat, snapshot và security có client riêng; search và document API được gọi trực tiếp từ client gốc.

Ví dụ:

~~~java
// Quản lý index
CreateIndexResponse createResponse = esClient.indices()
    .create(c -> c.index("products"));

// Index document
IndexResponse indexResponse = esClient.index(i -> i
    .index("products")
    .id("bk-1")
    .document(product)
);

// Search document
SearchResponse<Product> searchResponse = esClient.search(s -> s
    .index("products")
    .query(q -> q.match(m -> m
        .field("name")
        .query("city bike")
    )),
    Product.class
);
~~~

Namespace client rất nhẹ và có thể lấy từ ElasticsearchClient khi cần. Bạn không phải tự tạo một đối tượng namespace cho mỗi request.

~~~mermaid
flowchart TD
    A["ElasticsearchClient"] --> B["indices()"]
    A --> C["cluster()"]
    A --> D["snapshot()"]
    A --> E["search() / index() / get()"]
    B --> F["CreateIndexRequest"]
    E --> G["SearchRequest"]
    F --> H["CreateIndexResponse"]
    G --> I["SearchResponse<TDocument>"]
~~~

## 3. Request và response là các kiểu Java riêng

Mỗi API có request và response tương ứng. Ví dụ:

| API | Request | Response |
|---|---|---|
| Create index | **CreateIndexRequest** | **CreateIndexResponse** |
| Index document | **IndexRequest<TDocument>** | **IndexResponse** |
| Get document | **GetRequest** | **GetResponse<TDocument>** |
| Search | **SearchRequest** | **SearchResponse<TDocument>** |
| Delete document | **DeleteRequest** | **DeleteResponse** |

Bạn có thể truyền lambda builder trực tiếp vào method API, hoặc tạo request thành biến riêng rồi truyền request đó vào client. Cách thứ hai hữu ích khi cần kiểm thử request, ghi log có chọn lọc, tái sử dụng cấu hình hoặc tách bước xây dựng khỏi bước gửi.

~~~java
SearchRequest request = SearchRequest.of(s -> s
    .index("products")
    .query(q -> q.match(m -> m
        .field("name")
        .query("city bike")
    ))
    .size(20)
);

SearchResponse<Product> response =
    esClient.search(request, Product.class);
~~~

SearchRequest là object bất biến sau khi được tạo. Có thể giữ request này để dùng lại nếu truy vấn giống nhau. Mỗi lần thực thi vẫn tạo một request gửi tới cluster.

## 4. Builder pattern và fluent API

Các kiểu dữ liệu trong Java API Client là immutable. Để tạo chúng, client dùng builder pattern:

1. Tạo builder.
2. Gọi các setter để điền thuộc tính.
3. Gọi build() để tạo object hoàn chỉnh.
4. Dùng object đó để gọi API.

Ví dụ viết đầy đủ:

~~~java
CreateIndexRequest request = new CreateIndexRequest.Builder()
    .index("products")
    .build();

CreateIndexResponse response =
    esClient.indices().create(request);
~~~

Builder có thể nối method liên tiếp vì các setter trả về builder hiện tại. Đây là fluent API: mỗi dòng mô tả một phần cấu hình request.

### 4.1. Lambda builder

Mỗi setter property của Java API Client cũng hỗ trợ lambda nhận builder mới và trả về builder đã cấu hình. Vì vậy, đoạn trên có thể viết ngắn hơn:

~~~java
CreateIndexResponse response = esClient.indices()
    .create(b -> b.index("products"));
~~~

Lambda builder là cách viết thường dùng vì:

- Không cần khai báo lớp builder cụ thể.
- IDE suy luận kiểu của tham số lambda.
- Có thể lồng builder để thể hiện cấu trúc JSON.
- Ít biến tạm và ít lời gọi build() hơn.
- Compiler vẫn kiểm tra method và kiểu tham số của từng setter.

### 4.2. Builder lồng nhau

Một Search request có nhiều lớp: request chứa query; query có thể là bool; bool chứa nhiều query con; query con lại có builder riêng.

~~~java
SearchResponse<Product> response = esClient.search(s -> s
    .index("products")
    .query(q -> q
        .bool(b -> b
            .must(m -> m
                .match(t -> t
                    .field("name")
                    .query("city bike")
                )
            )
            .filter(f -> f
                .range(r -> r
                    .number(n -> n
                        .field("price")
                        .gte(100.0)
                        .lte(500.0)
                    )
                )
            )
        )
    )
    .size(20),
    Product.class
);
~~~

Đọc từ ngoài vào trong: tìm ở index products, tạo bool query, yêu cầu tên sản phẩm khớp cụm từ, lọc giá trong khoảng rồi giới hạn tối đa 20 hit. Mỗi lambda nhận đúng builder type của cấp hiện tại.

### 4.3. Đặt tên biến lambda theo độ sâu

Trong builder lồng sâu, tên b lặp lại có thể làm code khó đọc. Có thể đặt tên theo vai trò:

~~~java
SearchRequest request = SearchRequest.of(search -> search
    .index("products")
    .query(query -> query
        .bool(bool -> bool
            .must(must -> must
                .match(match -> match
                    .field("name")
                    .query("bike")
                )
            )
        )
    )
);
~~~

Với đoạn code rất sâu, có thể dùng tên b0, b1, b2 theo cấp lồng nhau. Hãy giữ indentation thống nhất để cấu trúc query hiện rõ.

## 5. Fluent builder không phải builder có thể tái sử dụng

Builder là mutable và không thread-safe. Không chia sẻ một builder giữa nhiều thread và không gọi setter sau khi đã gọi build().

Không nên viết:

~~~java
SearchRequest.Builder builder = new SearchRequest.Builder()
    .index("products")
    .size(10);

SearchRequest first = builder.build();

// Không tái sử dụng builder sau build()
SearchRequest second = builder.size(50).build();
~~~

Hãy tạo builder mới cho request mới:

~~~java
SearchRequest first = SearchRequest.of(s -> s
    .index("products")
    .size(10)
);

SearchRequest second = SearchRequest.of(s -> s
    .index("products")
    .size(50)
);
~~~

SearchRequest sau khi build là immutable và thread-safe. Nếu một request hoặc một phần request được dùng lặp lại, có thể chuẩn bị trước rồi dùng ở nhiều lần gọi.

## 6. Variant types: Query, Aggregation và các tagged union

Elasticsearch có nhiều trường JSON nhận một trong nhiều dạng cấu trúc. Ví dụ query có thể là match, term, range, bool, knn hoặc các loại query khác. Java API Client biểu diễn nhóm này bằng variant type, tức tagged union.

Một object Query chứa một variant cụ thể cùng tag nhận diện loại đó. Builder cung cấp method cho từng variant:

~~~java
Query query = Query.of(q -> q
    .match(m -> m
        .field("name")
        .query("city bike")
    )
);
~~~

Tương tự, có thể tạo một term query:

~~~java
Query query = Query.of(q -> q
    .term(t -> t
        .field("status")
        .value(v -> v.stringValue("ACTIVE"))
    )
);
~~~

### 6.1. Kết hợp query đã tạo riêng

Khi query có nhiều điều kiện, tạo từng query con rồi ghép vào bool query:

~~~java
Query byName = MatchQuery.of(m -> m
    .field("name")
    .query("bike")
)._toQuery();

Query byPrice = RangeQuery.of(r -> r
    .number(n -> n
        .field("price")
        .gte(100.0)
    )
)._toQuery();

Query combined = Query.of(q -> q
    .bool(b -> b
        .must(byName)
        .must(byPrice)
    )
);

SearchRequest request = SearchRequest.of(s -> s
    .index("products")
    .query(combined)
);
~~~

_toQuery() chuyển query cụ thể thành kiểu union Query. Đây là method của framework, không phải tên field trong Elasticsearch JSON.

### 6.2. Kiểm tra variant trước khi đọc

Variant cung cấp các method như isMatch(), isTerm() và isRange() để kiểm tra kiểu đang chứa. Các getter như match() hoặc term() chỉ hợp lệ khi variant đúng loại.

~~~java
if (query.isTerm()) {
    TermQuery term = query.term();
    System.out.println(term.field());
} else if (query.isMatch()) {
    MatchQuery match = query.match();
    System.out.println(match.field());
}
~~~

Gọi getter của variant không khớp sẽ ném IllegalStateException. Vì vậy, kiểm tra is...() hoặc _kind() trước khi truy cập variant cụ thể.

~~~java
switch (query._kind()) {
    case Term -> System.out.println(query.term().field());
    case Match -> System.out.println(query.match().field());
    default -> System.out.println("Variant khác: " + query._kind());
}
~~~

### 6.3. IDE hỗ trợ khám phá API

Khi viết query -> query. rồi mở autocomplete, IDE hiển thị các variant có thể dùng. Khi chọn match, IDE tiếp tục hiển thị những thuộc tính của MatchQuery.Builder, chẳng hạn field, query, operator và fuzziness.

Đây là cách khám phá API hiệu quả hơn việc đoán tên class. Tuy vậy, hãy đối chiếu với tài liệu API của đúng phiên bản client khi method không xuất hiện hoặc có kiểu tham số khác.

## 7. List và Map trong builder

Nhiều thuộc tính request có kiểu List hoặc Map. Builder cung cấp setter dạng cộng dồn:

- Gọi method list nhiều lần sẽ nối thêm phần tử.
- Gọi method map với key/value sẽ thêm entry hoặc thay entry trùng key.
- Có thể truyền cả collection đã có hoặc từng phần tử riêng.

Ví dụ thêm nhiều index và sort:

~~~java
SearchRequest request = SearchRequest.of(s -> s
    .index("products")
    .index("products-archive")
    .sort(sort -> sort.field(f -> f
        .field("price")
        .order(SortOrder.Asc)
    ))
    .sort(sort -> sort.field(f -> f
        .field("name.keyword")
        .order(SortOrder.Asc)
    ))
);
~~~

Ví dụ thêm aggregation vào map:

~~~java
SearchRequest request = SearchRequest.of(s -> s
    .index("products")
    .aggregations("by_status", a -> a
        .terms(t -> t.field("status"))
    )
    .aggregations("average_price", a -> a
        .avg(avg -> avg.field("price"))
    )
);
~~~

Không giả định lần gọi setter sau sẽ xóa giá trị đã thêm trước đó. Với list/map, các setter là additive. Nếu cần thay toàn bộ collection, tạo collection mới rồi truyền collection đó vào builder.

### 7.1. Collection response không null

Các thuộc tính đơn có thể là null nếu server không trả về hoặc thuộc tính không được định nghĩa. Ngược lại, các thuộc tính List và Map trong API objects được trả về collection rỗng khi không có dữ liệu, không phải null.

~~~java
List<Hit<Product>> hits = response.hits().hits();

if (hits.isEmpty()) {
    System.out.println("Không có kết quả");
}

Map<String, Aggregate> aggregations = response.aggregations();
if (aggregations.isEmpty()) {
    System.out.println("Không có aggregation");
}
~~~

Nếu cần phân biệt collection không được định nghĩa với collection được trả về nhưng rỗng, dùng ApiTypeHelper.isDefined(...). Trong xử lý thông thường, kiểm tra isEmpty() thường là đủ.

## 8. Kiểu response và generic document

Các API trả document thường dùng generic type để client biết lớp Java cần deserialize từ _source.

~~~java
public record Product(
    String sku,
    String name,
    double price
) {}
~~~

Index một document:

~~~java
Product product = new Product("bk-1", "City bike", 123.0);

IndexResponse indexResponse = esClient.index(i -> i
    .index("products")
    .id(product.sku())
    .document(product)
);

System.out.println("Version: " + indexResponse.version());
~~~

Lấy document theo ID:

~~~java
GetResponse<Product> getResponse = esClient.get(g -> g
    .index("products")
    .id("bk-1"),
    Product.class
);

if (getResponse.found()) {
    Product found = getResponse.source();
    if (found != null) {
        System.out.println(found.name());
    }
}
~~~

Search và đọc hit:

~~~java
SearchResponse<Product> response = esClient.search(s -> s
    .index("products")
    .query(q -> q.match(m -> m
        .field("name")
        .query("bike")
    )),
    Product.class
);

for (Hit<Product> hit : response.hits().hits()) {
    Product source = hit.source();
    if (source != null) {
        System.out.println(source.sku() + " - " + source.name());
    }
}
~~~

Tham số Product.class cho client biết cách chuyển _source thành Product. Nó không tạo mapping trên Elasticsearch và cũng không chứng minh mapping hiện tại có đủ field tương ứng.

### 8.1. Response metadata và total hits

SearchResponse<TDocument> chứa nhiều phần: hits, aggregations, took, timedOut, shard statistics và các metadata khác.

~~~java
TotalHits total = response.hits().total();

if (total != null) {
    if (total.relation() == TotalHitsRelation.Eq) {
        System.out.println("Tổng chính xác: " + total.value());
    } else {
        System.out.println("Ít nhất: " + total.value());
    }
}

System.out.println("Took: " + response.took() + " ms");
System.out.println("Timed out: " + response.timedOut());
~~~

TotalHitsRelation.Eq biểu thị số hit chính xác; Gte biểu thị giá trị là cận dưới. Nếu request không yêu cầu đếm chính xác toàn bộ kết quả, không nên diễn giải cận dưới thành tổng chính xác.

### 8.2. Chỉ cần aggregation, không cần document

Nếu request chỉ tính aggregation và không cần search hit, dùng Void.class:

~~~java
SearchResponse<Void> response = esClient.search(s -> s
    .index("products")
    .size(0)
    .aggregations("average_price", a -> a
        .avg(avg -> avg.field("price"))
    ),
    Void.class
);

Aggregate average = response.aggregations().get("average_price");
~~~

size(0) ngăn Elasticsearch trả document hit. Void.class nói với client rằng ứng dụng không cần deserialize _source thành một lớp document.

### 8.3. Khi cần dữ liệu JSON động

Nếu document có cấu trúc không cố định, có thể dùng JsonData hoặc một JSON tree type phù hợp với object mapper. Ví dụ:

~~~java
GetResponse<JsonData> response = esClient.get(g -> g
    .index("events")
    .id("evt-100"),
    JsonData.class
);

if (response.found() && response.source() != null) {
    JsonData source = response.source();
    System.out.println(source.toJson());
}
~~~

Kiểu động linh hoạt hơn nhưng giảm một phần lợi ích của kiểu Java cụ thể. Nếu cấu trúc document ổn định, DTO/record thường dễ kiểm thử và refactor hơn.

## 9. Object mapper và ranh giới của type safety

Java API Client sử dụng JsonpMapper để serialize request và deserialize response. Mapper mặc định trong cấu hình phổ biến dùng Jackson. Có thể tích hợp class ứng dụng bằng constructor/getter/setter hoặc record theo khả năng của mapper.

Ví dụ class ứng dụng:

~~~java
public record Order(
    String orderId,
    String customerId,
    String status,
    double amount
) {}
~~~

Khi document JSON có field trùng với property Java, mapper có thể tự ánh xạ. Nếu tên khác nhau, dùng annotation tương ứng của Jackson hoặc cấu hình mapper để xác định tên JSON.

### 9.1. Những gì compiler kiểm tra được

Compiler có thể kiểm tra:

- Method API có tồn tại trong phiên bản dependency đang dùng hay không.
- Setter có nhận đúng kiểu Java hay không.
- Lambda builder đang thao tác trên đúng builder type.
- Generic response có tương thích với kiểu biến nhận hay không.
- Enum hoặc variant class có tồn tại trong client version hay không.
- Các import và package có chính xác hay không.

### 9.2. Những gì compiler không kiểm tra được

Compiler không kết nối tới cluster để xác minh:

- Index có tồn tại hay không.
- Tên field có đúng mapping hay không.
- Field có kiểu keyword, text, date hay long như query mong đợi hay không.
- User/API key có privilege cần thiết hay không.
- Query có được Elasticsearch chấp nhận hay không.
- Alias có trỏ đúng index hay không.
- Document có thỏa mapping, analyzer hoặc ingest pipeline hay không.

Ví dụ .field("prcie") vẫn biên dịch vì tên field được truyền dưới dạng String. Nếu mapping chỉ có field price, request có thể lỗi ở server hoặc không cho kết quả như mong đợi tùy loại query. Muốn phát hiện loại lỗi này cần kiểm tra mapping, test integration và quan sát phản hồi Elasticsearch.

## 10. Phân biệt lỗi biên dịch, lỗi build và lỗi request

Không phải mọi lỗi xuất hiện trước khi nhận response đều là lỗi compiler. Java API Client có nhiều tầng kiểm tra:

| Thời điểm | Ví dụ lỗi | Cách phát hiện |
|---|---|---|
| Compile time | Truyền String vào setter cần Integer; dùng class không có trong dependency | javac, Maven/Gradle compile, IDE |
| Builder/build time | Thiếu thuộc tính bắt buộc trước khi tạo request | MissingRequiredPropertyException |
| Serialize/deserialize | JSON sai kiểu hoặc response không khớp mô hình dữ liệu | Exception từ JSON mapper/deserializer |
| Server execution | Index không tồn tại, mapping/query validation, thiếu quyền | ElasticsearchException |
| Transport/network | DNS, TLS, timeout, connection refused hoặc server không truy cập được | TransportException và nguyên nhân bên dưới |
| Async completion | Future hoàn tất exceptionally | Callback hoặc CompletionException |

Hiểu đúng tầng lỗi giúp tránh xử lý lỗi cấu hình cluster bằng cách sửa generic type, hoặc xử lý lỗi compiler bằng retry request.

## 11. Ví dụ lỗi compiler và cách sửa

### 11.1. Truyền sai kiểu cho setter

Đoạn sau không biên dịch vì size nhận số nguyên:

~~~java
SearchRequest request = SearchRequest.of(s -> s
    .index("products")
    .size("20")
);
~~~

Sửa thành:

~~~java
SearchRequest request = SearchRequest.of(s -> s
    .index("products")
    .size(20)
);
~~~

Compiler phát hiện lỗi ngay cả khi chưa có Elasticsearch server.

### 11.2. Generic response không khớp

Nếu truyền Product.class, kết quả là SearchResponse<Product>. Không thể gán nó cho biến SearchResponse<Order>:

~~~java
// Không biên dịch: generic type không tương thích
SearchResponse<Order> response = esClient.search(
    s -> s.index("products"),
    Product.class
);
~~~

Sửa kiểu biến hoặc class đích cho thống nhất:

~~~java
SearchResponse<Product> response = esClient.search(
    s -> s.index("products"),
    Product.class
);
~~~

### 11.3. Dùng nhầm class hoặc method theo phiên bản

Nếu ví dụ trong blog dùng class hoặc setter không có ở dependency hiện tại, IDE có thể báo cannot find symbol hoặc method ... cannot be applied. Hãy kiểm tra:

1. Artifact elasticsearch-java đang được compile thực tế.
2. Phiên bản client có hỗ trợ API đang dùng không.
3. Import có trỏ đúng package co.elastic.clients... không.
4. Có dependency cũ hoặc dependency bắc cầu gây xung đột không.

Không sửa bằng cách tự tạo class giả cùng tên hoặc ép kiểu để qua compiler. Cần chọn đúng phiên bản API và dùng method signature thực tế.

## 12. Required properties và MissingRequiredPropertyException

Java API Client đánh dấu thuộc tính bắt buộc và tùy chọn trong model. Khi tạo API object, nếu thiếu thuộc tính bắt buộc, client ném MissingRequiredPropertyException.

Ví dụ minh họa:

~~~java
// CreateIndexRequest cần index
CreateIndexRequest request = CreateIndexRequest.of(b -> b);
~~~

Đoạn này có thể biên dịch vì lambda và builder đúng kiểu, nhưng khi thực thi build() sẽ phát hiện thiếu index và ném exception.

Sửa:

~~~java
CreateIndexRequest request = CreateIndexRequest.of(b -> b
    .index("products")
);
~~~

Kiểm tra required property cũng được áp dụng khi deserialize response. Nếu API specification đánh dấu một response field là required nhưng server thực tế không gửi field đó, client có thể ném MissingRequiredPropertyException. Trước tiên hãy cập nhật lên bản client mới nhất để nhận các bản sửa API specification. Chỉ dùng cơ chế tắt kiểm tra required property như một workaround tạm thời khi đã xác nhận bug và có kiểm soát, vì nó làm mất bảo đảm rằng thuộc tính không nullable sẽ có giá trị.

Không coi MissingRequiredPropertyException là lỗi mạng. Nó chỉ ra object không đáp ứng hợp đồng kiểu dữ liệu mà client đang dùng.

## 13. Kiểm tra variant và lỗi IllegalStateException

Variant getter được khai báo cho nhiều loại nên compiler cho phép gọi method, nhưng object có thể đang giữ một variant khác. Ví dụ:

~~~java
Query query = Query.of(q -> q
    .match(m -> m.field("name").query("bike"))
);

// Sai về trạng thái variant: query hiện đang chứa MatchQuery
TermQuery term = query.term();
~~~

Đoạn này biên dịch nhưng ném IllegalStateException khi chạy vì variant hiện tại không phải term.

Sửa bằng cách kiểm tra trước:

~~~java
if (query.isTerm()) {
    TermQuery term = query.term();
    System.out.println(term.field());
}
~~~

Điểm này cho thấy type-safe API không loại bỏ mọi lỗi runtime. Compiler kiểm tra kiểu của method, còn trạng thái variant cụ thể cần được kiểm tra lúc chạy.

## 14. Xử lý lỗi từ Elasticsearch và transport

Client phân biệt hai nhóm lỗi chính:

- ElasticsearchException: request đã tới server nhưng server từ chối hoặc không xử lý được, chẳng hạn lỗi validation, timeout nội bộ hoặc lỗi API.
- TransportException: request không tới được server, ví dụ lỗi mạng, server unavailable hoặc lỗi transport bên dưới.

Ví dụ xử lý đồng bộ:

~~~java
try {
    SearchResponse<Product> response = esClient.search(s -> s
        .index("products")
        .query(q -> q.match(m -> m
            .field("name")
            .query("bike")
        )),
        Product.class
    );

    System.out.println("Hits: " + response.hits().hits().size());

} catch (ElasticsearchException e) {
    System.err.println("Elasticsearch rejected request");
    System.err.println(e.error().type());
    System.err.println(e.error().reason());

} catch (TransportException e) {
    System.err.println("Transport failed: " + e.getMessage());

} catch (IOException e) {
    System.err.println("I/O failed: " + e.getMessage());
}
~~~

Trong thực tế, thứ tự catch phải theo quan hệ kế thừa exception của phiên bản client đang dùng. TransportException là một dạng lỗi I/O; nếu chỉ cần xử lý chung có thể bắt IOException. Không retry mọi ElasticsearchException: lỗi mapping, query validation hoặc permission thường cần sửa request/quyền. Retry chỉ phù hợp với lỗi tạm thời sau khi đánh giá tính idempotent và chính sách backoff.

### 14.1. Đọc lỗi server

ElasticsearchException chứa thông tin lỗi do Elasticsearch trả về. Hãy ghi log:

- Error type và reason.
- HTTP status hoặc endpoint nếu có.
- Index và operation liên quan.
- Request correlation ID nếu hệ thống có tracing.
- Các tham số không nhạy cảm cần thiết để tái hiện lỗi.

Không ghi API key, password, token hoặc toàn bộ document nhạy cảm vào log.

### 14.2. Phân biệt lỗi mapping với lỗi deserialize

Có hai tình huống khác nhau:

1. Elasticsearch từ chối ghi document vì mapping hoặc ingest pipeline. Client nhận ElasticsearchException.
2. Elasticsearch trả response nhưng JSON không thể ánh xạ vào lớp Java đích. Client có thể ném lỗi từ JSON mapper, chẳng hạn JsonpMappingException.

Tình huống thứ nhất cần sửa dữ liệu/mapping hoặc request. Tình huống thứ hai cần kiểm tra cấu trúc response, object mapper, tên property và kiểu Java.

## 15. Blocking và asynchronous client

Java API Client có hai kiểu:

- ElasticsearchClient: gọi blocking, method trả response trực tiếp.
- ElasticsearchAsyncClient: method trả CompletableFuture.

Hai client có thể chia sẻ cùng một transport:

~~~java
ElasticsearchClient client = new ElasticsearchClient(transport);
ElasticsearchAsyncClient asyncClient =
    new ElasticsearchAsyncClient(transport);
~~~

Ví dụ async search:

~~~java
CompletableFuture<SearchResponse<Product>> future =
    asyncClient.search(s -> s
        .index("products")
        .query(q -> q.match(m -> m
            .field("name")
            .query("bike")
        )),
        Product.class
    );

future.whenComplete((response, error) -> {
    if (error != null) {
        Throwable cause = error.getCause() != null
            ? error.getCause()
            : error;
        System.err.println("Search failed: " + cause.getMessage());
        return;
    }

    System.out.println(
        "Found " + response.hits().hits().size() + " hits"
    );
});
~~~

Không bỏ qua nhánh exception của CompletableFuture. Nếu chỉ viết callback thành công mà không xử lý lỗi, request thất bại có thể không được báo cáo đúng trong ứng dụng.

### 15.1. Chọn blocking hay async

| Tình huống | Cách gọi |
|---|---|
| Batch job tuần tự, luồng đơn giản | Blocking client |
| HTTP service cần tránh block thread xử lý request | Async client hoặc tích hợp reactive phù hợp |
| Nhiều request độc lập cần xử lý đồng thời | Async với giới hạn concurrency |
| Cần kiểm soát thứ tự và xử lý tuần tự | Blocking hoặc điều phối async có thứ tự |

Async không tự làm truy vấn nhanh hơn và cũng không tự giới hạn số request đồng thời. Ứng dụng vẫn phải có backpressure, timeout và giới hạn concurrency.

## 16. Nạp request từ JSON bằng withJson()

Khi phát triển query, bạn có thể thử JSON trong Kibana Developer Console trước. Sau khi query đúng, có thể nạp JSON đó vào builder bằng withJson().

~~~java
String queryJson = """
{
  "query": {
    "range": {
      "price": {
        "gte": 100,
        "lte": 500
      }
    }
  }
}
""";

SearchRequest request = SearchRequest.of(s -> s
    .withJson(new StringReader(queryJson))
    .index("products")
    .size(20)
);
~~~

withJson() gọi deserializer của kiểu đích, do đó JSON phải đúng cấu trúc và kiểu dữ liệu. Nó vẫn giữ model request có kiểu của Java API Client; JSON sai cấu trúc có thể gây lỗi khi parse/build.

### 16.1. Nạp JSON từng phần

withJson() là partial deserializer. Nó chỉ đặt các property xuất hiện trong JSON và không reset những property không xuất hiện. Nếu cùng một property được đặt nhiều lần, giá trị sau ghi đè giá trị trước.

~~~java
SearchRequest request = SearchRequest.of(s -> s
    .withJson(queryReader)
    .withJson(aggregationReader)
    .size(0)
);
~~~

Thứ tự nạp JSON có ý nghĩa. Nếu hai JSON cùng đặt size, phần nạp sau có thể thay giá trị trước. Hãy kiểm tra nội dung JSON và thứ tự ghép để tránh vô tình ghi đè request.

### 16.2. Khi nào nên dùng builder, khi nào dùng withJson

| Cách tạo | Phù hợp khi | Lợi ích | Hạn chế |
|---|---|---|---|
| Fluent builder | Cấu trúc request ổn định, code được review | Compiler và IDE hỗ trợ kiểu, dễ refactor | Query rất lớn có thể nhiều lambda |
| withJson | Query đã được thử trong Kibana hoặc lấy từ resource | Dễ chuyển JSON đã kiểm chứng vào Java | Lỗi cấu trúc phát hiện khi deserialize, không kiểm tra tên field theo mapping |
| Kết hợp hai cách | Query động một phần, phần còn lại cố định | Linh hoạt nhưng vẫn có typed request | Cần kiểm soát thứ tự ghi đè property |

Không nhận nguyên chuỗi Query DSL tùy ý từ người dùng cuối rồi chuyển thẳng vào withJson(). Hãy kiểm soát đầu vào, giới hạn field/query và xác thực quyền truy cập ở tầng ứng dụng.

## 17. Vòng đời object và thread safety

Các object có vòng đời khác nhau:

| Object | Tính chất | Cách sử dụng |
|---|---|---|
| JSON mapper | Stateless, thread-safe, tốn chi phí khởi tạo | Thường tạo một lần khi ứng dụng khởi động |
| Transport | Thread-safe, giữ network resources | Gắn với cluster và phải đóng khi ứng dụng dừng |
| Client | Immutable, stateless, thread-safe | Có thể dùng chung giữa nhiều thread |
| Builder | Mutable, không thread-safe | Dùng tạm trong một lần tạo request |
| Request/response | Immutable, thread-safe | Có thể tái sử dụng khi phù hợp |

Ví dụ tạo client với endpoint và API key:

~~~java
ElasticsearchClient esClient = ElasticsearchClient.of(b -> b
    .host("https://localhost:9200")
    .apiKey(System.getenv("ES_API_KEY"))
);
~~~

Đây là cách khởi tạo ngắn gọn theo API hiện hành. Với cluster dùng CA nội bộ hoặc cần cấu hình HTTP client riêng, hãy cấu hình trust và transport theo tài liệu kết nối tương ứng. Không tắt xác minh TLS để xử lý lỗi certificate.

Không tạo và đóng client cho mỗi request HTTP của ứng dụng. Hãy tạo client dùng chung trong vòng đời ứng dụng, chẳng hạn bean singleton trong Spring container. Khi ứng dụng shutdown, đóng client/transport đúng một lần để giải phóng connection pool và thread nền.

Nếu tạo cả blocking và async client trên cùng transport, cần quản lý lifecycle chung. Đóng client sẽ đóng transport bên dưới; không đóng transport trong khi client khác vẫn đang sử dụng.

## 18. Kiểm tra lỗi biên dịch trong dự án

Khi compiler báo lỗi ở đoạn Java API Client, làm theo thứ tự:

1. Đọc method signature mà IDE hiển thị tại setter hoặc API method.
2. Kiểm tra kiểu đối số, generic type và lambda target type.
3. Dùng autocomplete để chọn đúng variant builder.
4. Kiểm tra import thuộc co.elastic.clients thay vì import nhầm lớp server hoặc REST client cũ.
5. Xem dependency tree để xác định phiên bản thư viện thực tế.
6. Làm sạch cache IDE nếu dependency vừa được nâng cấp nhưng index chưa cập nhật.
7. Chạy compile task để xác nhận lỗi từ compiler, không dựa riêng vào gạch đỏ của IDE.

Với Maven:

~~~bash
mvn -q -DskipTests compile
~~~

Với Gradle:

~~~bash
./gradlew compileJava
~~~

Đây là lệnh kiểm tra ở dự án ứng dụng. Trong quy trình làm bài này, hãy chạy chúng trong project Java thực tế có dependency và cấu hình build phù hợp.

### 18.1. Phân loại thông báo thường gặp

| Thông báo | Tầng lỗi | Việc cần làm |
|---|---|---|
| cannot find symbol | Compile | Kiểm tra dependency, import, class hoặc method name |
| incompatible types | Compile | Đồng bộ kiểu đối số, generic response và kiểu biến |
| method ... cannot be applied | Compile | Kiểm tra overload và chữ ký lambda/setter |
| MissingRequiredPropertyException | Build/deserialization | Bổ sung property bắt buộc hoặc kiểm tra response/API specification |
| IllegalStateException từ variant getter | Runtime object access | Kiểm tra is...() hoặc _kind() trước getter |
| JsonpMappingException | Deserialize | Kiểm tra JSON, mapper và DTO |
| ElasticsearchException | Server | Đọc error type/reason, sửa request, mapping hoặc quyền |
| TransportException | Network | Kiểm tra DNS, TLS, endpoint, timeout và server health |
| NoSuchMethodError | Runtime classpath | Xử lý dependency conflict hoặc lệch phiên bản |

## 19. Kiểm thử request và response có kiểu

Compiler chỉ kiểm tra phần Java. Để bảo đảm request phù hợp cluster, cần thêm kiểm thử ở nhiều mức:

- **Unit test:** kiểm tra logic tạo request, lựa chọn index, filter và tham số.
- **Serialization test:** serialize request hoặc deserialize response mẫu để xác minh mapper và DTO.
- **Integration test:** gửi request tới Elasticsearch có mapping tương ứng.
- **Contract test:** kiểm tra tên field, kiểu dữ liệu, alias và cấu trúc response được ứng dụng mong đợi.
- **Error-path test:** mô phỏng index không tồn tại, mapping sai, thiếu quyền, timeout và server không truy cập được.

Không dùng unit test để giả định mapping trên cluster luôn đúng. Một test tích hợp với index và mapping gần production sẽ phát hiện các lỗi mà compiler không thể biết.

### 19.1. Kiểm tra kiểu document

Với DTO Product, tạo test dữ liệu có đủ field và serialize/deserialize bằng object mapper mà transport sử dụng. Nếu sử dụng custom mapper, hãy test chính mapper đó; tránh test bằng một cấu hình Jackson khác với cấu hình production.

### 19.2. Kiểm tra query variant

Nếu ứng dụng xây dựng query theo nhiều điều kiện, test các nhánh query độc lập:

- match cho full-text.
- term cho giá trị exact.
- range cho số và ngày.
- bool để kết hợp must/filter/should/must_not.
- Các variant đặc thù như nested hoặc knn nếu ứng dụng dùng.

Kiểm tra JSON được sinh ra hoặc chạy integration test để xác minh query có ngữ nghĩa đúng với mapping.

## 20. Bài thực hành: xây dựng request tìm sản phẩm

### Mục tiêu

Tạo một request bằng fluent builder, dùng query variant, nhận response có generic type và cố ý tạo một số lỗi để phân biệt compile-time với runtime.

### Chuẩn bị

- Java 17 trở lên.
- Java API Client tương thích với Elasticsearch server.
- Index products có field name kiểu text, price kiểu numeric và status kiểu keyword.
- Một tài khoản có quyền đọc index.
- DTO Product có property sku, name, price.

### Bước 1: tạo query con

~~~java
Query nameQuery = MatchQuery.of(m -> m
    .field("name")
    .query("city bike")
)._toQuery();

Query priceQuery = RangeQuery.of(r -> r
    .number(n -> n
        .field("price")
        .gte(100.0)
        .lte(500.0)
    )
)._toQuery();
~~~

### Bước 2: ghép request

~~~java
SearchRequest request = SearchRequest.of(s -> s
    .index("products")
    .query(q -> q
        .bool(b -> b
            .must(nameQuery)
            .filter(priceQuery)
        )
    )
    .sort(sort -> sort.field(f -> f
        .field("price")
        .order(SortOrder.Asc)
    ))
    .size(20)
);
~~~

### Bước 3: gọi API và đọc response

~~~java
SearchResponse<Product> response =
    esClient.search(request, Product.class);

for (Hit<Product> hit : response.hits().hits()) {
    Product product = hit.source();
    if (product != null) {
        System.out.println(product.name() + ": " + product.price());
    }
}
~~~

### Bước 4: tạo lỗi có chủ đích

Thử lần lượt:

1. Đổi size(20) thành size("20") và quan sát lỗi compiler.
2. Truyền Order.class nhưng gán kết quả vào SearchResponse<Product> và quan sát generic type mismatch.
3. Dùng field prcie thay vì price; xác nhận code vẫn biên dịch nhưng integration test hoặc server phản ánh lỗi/ngữ nghĩa sai.
4. Tạo một request thiếu property bắt buộc; quan sát MissingRequiredPropertyException tại build time.
5. Gọi getter của variant không đúng; quan sát IllegalStateException, sau đó sửa bằng is...().
6. Dùng một index không tồn tại để phân biệt ElasticsearchException với lỗi compiler.

### Kết quả mong đợi

- Request được tạo bằng builder lồng nhau, không cần tự ghép JSON.
- IDE suy luận builder type và gợi ý đúng setter.
- Compiler bắt được sai kiểu và generic không tương thích.
- Response được deserialize thành Product.
- Lỗi build, variant, server và transport được nhận diện ở đúng tầng.

## 21. Những lỗi thiết kế nên tránh

**Tạo builder dùng chung giữa các thread.** Builder mutable và không thread-safe. Tạo builder riêng cho mỗi request.

**Tái sử dụng builder sau build().** Builder là object tạm. Tạo builder mới nếu cần request khác.

**Gọi variant getter mà không kiểm tra loại.** Kiểm tra is...() hoặc _kind() trước khi đọc variant.

**Cho rằng compiler xác minh mapping.** Tên index và field thường là chuỗi. Dùng integration test và kiểm tra mapping.

**Gán response generic sai.** Truyền đúng class document vào API và khai báo generic tương ứng.

**Giả định mọi response property đều có giá trị.** Kiểm tra optional scalar trước khi dùng; collection thường trả về collection rỗng.

**Bỏ qua exception trong CompletableFuture.** Luôn xử lý nhánh hoàn tất lỗi.

**Bắt mọi exception rồi retry.** Lỗi mapping hoặc permission không tự hết khi retry. Phân loại lỗi và chỉ retry lỗi tạm thời.

**Nâng client mà không kiểm tra dependency.** Lệch phiên bản HTTP client hoặc mapper có thể gây lỗi runtime dù source code biên dịch.

**Dùng withJson() cho input không tin cậy.** JSON động cần được kiểm soát và giới hạn trước khi gửi.

## 22. Checklist khi review Java API Client code

- [ ] Dependency elasticsearch-java đúng nhánh tương thích với server.
- [ ] Java version đáp ứng yêu cầu của client.
- [ ] Client/transport được tạo và đóng theo lifecycle ứng dụng.
- [ ] Request được tạo bằng builder hoặc lambda đúng kiểu.
- [ ] Builder không được dùng lại sau build().
- [ ] Query/aggregation variant được chọn đúng và getter có kiểm tra loại.
- [ ] List/map setter được hiểu là additive.
- [ ] Generic response và class document khớp nhau.
- [ ] Optional scalar được null-check; collection được kiểm tra isEmpty().
- [ ] Required properties được cung cấp trước khi build.
- [ ] Tên index/field được kiểm tra với mapping thực tế.
- [ ] Exception server và transport được phân biệt.
- [ ] Async future có xử lý lỗi.
- [ ] Có test serialize/deserialize và integration test.
- [ ] Compile task chạy thành công trên dependency thực tế.

## 23. Tài liệu tham khảo

- [Java API Client overview](https://www.elastic.co/docs/reference/elasticsearch/clients/java) — đặc điểm client, type safety và chính sách tương thích.
- [Getting started](https://www.elastic.co/docs/reference/elasticsearch/clients/java/getting-started) — yêu cầu Java, dependency và thao tác cơ bản.
- [API conventions](https://www.elastic.co/docs/reference/elasticsearch/clients/java/api-conventions) — quy ước request/response, builder, variant và lifecycle.
- [Building API objects](https://www.elastic.co/docs/reference/elasticsearch/clients/java/api-conventions/building-objects) — builder objects và lambda expressions.
- [Package structure and namespace clients](https://www.elastic.co/docs/reference/elasticsearch/clients/java/api-conventions/package-structure) — namespace clients và cách truy cập API.
- [Variant types](https://www.elastic.co/docs/reference/elasticsearch/clients/java/api-conventions/variant-types) — tagged union, query variants và cách đọc variant.
- [Lists and maps](https://www.elastic.co/docs/reference/elasticsearch/clients/java/api-conventions/lists-maps) — additive setters và collection không null.
- [Object lifecycles and thread safety](https://www.elastic.co/docs/reference/elasticsearch/clients/java/api-conventions/object-lifecycles) — mapper, transport, client, builder và request lifecycle.
- [Exceptions](https://www.elastic.co/docs/reference/elasticsearch/clients/java/api-conventions/exception-conventions) — ElasticsearchException và TransportException.
- [Missing required property](https://www.elastic.co/docs/reference/elasticsearch/clients/java/troubleshooting/missing-required-property) — required properties và cách xử lý lỗi deserialization.
- [Creating API objects from JSON data](https://www.elastic.co/docs/reference/elasticsearch/clients/java/api-conventions/loading-json) — nạp JSON bằng withJson.
- [Blocking and asynchronous clients](https://www.elastic.co/docs/reference/elasticsearch/clients/java/api-conventions/blocking-async) — ElasticsearchClient và ElasticsearchAsyncClient.
- [Searching for documents](https://www.elastic.co/docs/reference/elasticsearch/clients/java/usage/searching) — SearchRequest, SearchResponse và generic document.

Tên class, setter và dependency có thể thay đổi giữa các major/minor version. Khi compiler báo lỗi, hãy dùng Javadoc và tài liệu tương ứng với phiên bản artifact thực tế trong project.
