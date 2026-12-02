# ReactiveElasticsearchClient và giới hạn khi sử dụng luồng phản ứng

Spring Data Elasticsearch cung cấp API reactive dựa trên Project Reactor để ứng dụng có thể kết hợp thao tác Elasticsearch với các dịch vụ bất đồng bộ khác. Thay vì trả kết quả ngay trong lời gọi phương thức, API trả về `Mono<T>` hoặc `Flux<T>`. Ứng dụng xây dựng một pipeline xử lý và để framework như Spring WebFlux đăng ký pipeline khi cần thực thi.

Reactive API hữu ích khi phần lớn luồng xử lý của ứng dụng đều bất đồng bộ: nhận HTTP request, gọi Elasticsearch, gọi dịch vụ khác, biến đổi dữ liệu và ghi response. Nó giúp tránh giữ một thread cho mỗi request trong lúc chờ I/O. Tuy nhiên, `Mono` và `Flux` không làm Elasticsearch xử lý nhanh hơn, không tự giới hạn số request đồng thời và không biến một kết quả search lớn thành luồng dữ liệu vô hạn từ server.

Chủ đề này tập trung vào `ReactiveElasticsearchClient`, `ReactiveElasticsearchOperations`, `ReactiveElasticsearchTemplate`, reactive repositories, backpressure, bulk indexing, cancellation, lỗi và những giới hạn cần tính đến khi đưa luồng phản ứng vào production.

## 1. Mô hình reactive trong Spring Data Elasticsearch

Spring Data Elasticsearch dùng Project Reactor làm thư viện composition reactive. Hai kiểu dữ liệu quan trọng nhất là:

| Kiểu | Số phần tử | Ví dụ |
|---|---:|---|
| `Mono<T>` | 0 hoặc 1 | Lấy một document theo ID, lưu một document, đếm document |
| `Flux<T>` | 0 đến nhiều | Tìm nhiều document, xử lý một luồng document, lưu nhiều document |

Một publisher thường chưa thực hiện I/O tại thời điểm được tạo. Nó mô tả công việc sẽ thực hiện khi có subscriber đăng ký. Vì vậy, đoạn code sau chỉ tạo pipeline:

```java
Mono<Product> saved = operations.save(product);
```

Khi framework subscribe vào `saved`, thao tác lưu mới được kích hoạt. Nếu không có subscriber, thao tác không chạy.

### 1.1. Các lớp API

| Thành phần | Vai trò | Khi nào sử dụng |
|---|---|---|
| `ReactiveElasticsearchClient` | Client reactive mức thấp, cung cấp các API Elasticsearch dạng `Publisher` | Khi cần thao tác client chuyên biệt chưa được abstraction cấp cao cung cấp |
| `ReactiveElasticsearchOperations` | Interface thao tác document, search, script, SQL, index và cluster theo kiểu reactive | Lựa chọn chính cho service và repository adapter |
| `ReactiveElasticsearchTemplate` | Implementation mặc định của `ReactiveElasticsearchOperations` | Dùng qua interface; Spring Data quản lý mapping và chuyển đổi object |
| Reactive repositories | Repository tự sinh CRUD và query method, dùng operations ở bên dưới | Truy vấn CRUD và finder method phổ biến |
| `Rest5Client` | HTTP client mức thấp được cấu hình bên dưới | Chủ yếu dành cho cấu hình transport; tránh gọi API đồng bộ trên event loop |

`ReactiveElasticsearchTemplate` là implementation dựa trên Elasticsearch Java client. Spring Data cung cấp `ReactiveElasticsearchOperations` làm cổng truy cập cấp cao; reactive repositories cũng dùng operations này ở bên dưới. Trong phần lớn ứng dụng, hãy inject interface operations hoặc repository thay vì tự quản lý client mức thấp.

`ReactiveElasticsearchClient` trong package `org.springframework.data.elasticsearch.client.elc` là client reactive mà Spring Data sử dụng. Nó khác với `co.elastic.clients.elasticsearch.ElasticsearchClient` đồng bộ. Cấu hình reactive hiện hành có thể expose cả `ReactiveElasticsearchClient`, `ReactiveElasticsearchOperations`, `Rest5Client` và `JsonpMapper`; việc một bean mức thấp tồn tại không có nghĩa nên gọi API blocking của nó trong reactive pipeline.

### 1.2. Reactive không đồng nghĩa với mọi thao tác đều non-blocking

Một pipeline chỉ giữ được lợi ích reactive nếu các thành phần bên trong không chặn thread đang chạy pipeline. Nếu gọi JDBC đồng bộ, đọc file blocking hoặc `Rest5Client` đồng bộ ngay trong `map`, `flatMap` hay controller WebFlux, event-loop có thể bị giữ lại.

Hãy phân biệt:

- **Reactive I/O:** client trả `Mono`/`Flux` và dùng I/O bất đồng bộ để chờ response.
- **Reactive composition:** các bước xử lý được nối bằng operator mà không tự chờ kết quả.
- **Blocking call:** một phương thức giữ thread cho đến khi công việc hoàn thành, ví dụ `block()`, `Future.get()` hoặc API đồng bộ.

Chỉ sử dụng reactive khi toàn bộ đường đi có thể giữ được mô hình này hoặc có ranh giới cô lập rõ ràng cho phần blocking.

## 2. Phiên bản và dependency

Phiên bản Spring Data Elasticsearch, Elasticsearch server và Spring Framework cần tương thích. Theo ma trận release train hiện hành tại thời điểm biên soạn:

| Spring Data Release Train | Spring Data Elasticsearch | Elasticsearch | Spring Framework |
|---|---|---|---|
| `2026.1` | `6.2.x` | `9.5.6` | `7.1.x` |
| `2026.0` | `6.1.x` | `9.4.2` | `7.0.x` |
| `2025.1` | `6.0.x` | `9.2.2` | `7.0.x` |
| `2025.0` | `5.5.x` | `8.18.1` | `6.2.x` |

Hãy kiểm tra ma trận phiên bản tại thời điểm nâng cấp. Với ứng dụng Spring Boot, ưu tiên dependency management của Boot. Với dự án Spring Data độc lập, dùng Spring Data Release Train BOM để lấy các module tương thích.

Ví dụ Maven dùng Spring Boot starters:

```xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-data-elasticsearch</artifactId>
    </dependency>

    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-webflux</artifactId>
    </dependency>

    <dependency>
        <groupId>io.projectreactor</groupId>
        <artifactId>reactor-test</artifactId>
        <scope>test</scope>
    </dependency>
</dependencies>
```

`spring-boot-starter-webflux` cung cấp stack WebFlux cho HTTP endpoint. Nếu ứng dụng chỉ sử dụng reactive operations ở một thành phần khác, hãy thêm dependency theo đúng kiến trúc thay vì thêm WebFlux không cần thiết. Không tự thêm phiên bản Elasticsearch Java client khác với phiên bản được Spring Data quản lý nếu chưa xác minh compatibility.

Với Spring Data độc lập, có thể import BOM:

```xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.springframework.data</groupId>
            <artifactId>spring-data-bom</artifactId>
            <version>2026.1.0</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>
```

Sau đó khai báo `spring-data-elasticsearch` không cần chỉ định version riêng. Spring Data Elasticsearch 6.x sử dụng client mới; `RestClient` cũ đã bị deprecated từ Spring Data Elasticsearch 6.0. Với stack reactive, dùng `ReactiveElasticsearchConfiguration` và `ReactiveElasticsearchClient` tương ứng.

## 3. Cấu hình ReactiveElasticsearchClient

Trong Spring Data Elasticsearch 6.x, cấu hình reactive kế thừa `ReactiveElasticsearchConfiguration`. Lớp này tạo các bean cần thiết cho reactive stack, bao gồm reactive client và operations template.

```java
import java.time.Duration;

import org.springframework.context.annotation.Configuration;
import org.springframework.data.elasticsearch.client.ClientConfiguration;
import org.springframework.data.elasticsearch.client.elc.ReactiveElasticsearchConfiguration;

@Configuration
public class ReactiveElasticsearchConfig extends ReactiveElasticsearchConfiguration {

    @Override
    public ClientConfiguration clientConfiguration() {
        return ClientConfiguration.builder()
            .connectedTo("es.internal.example:9200")
            .usingSsl()
            .withBasicAuth(
                System.getenv("ES_USERNAME"),
                System.getenv("ES_PASSWORD")
            )
            .withConnectTimeout(Duration.ofSeconds(2))
            .withSocketTimeout(Duration.ofSeconds(15))
            .build();
    }
}
```

Các giá trị timeout chỉ là ví dụ. Chọn timeout theo latency mạng và workload thực tế. Trong production, dùng TLS với CA hoặc certificate fingerprint đã xác minh; không tắt kiểm tra certificate. Lấy credential từ secret manager hoặc biến môi trường được quản lý, không hard-code vào source code.

`ReactiveElasticsearchConfiguration` cho phép override thêm `jsonpMapper()` hoặc `transportOptions()` khi cần tùy chỉnh mapping và request. `ClientConfiguration` cũng hỗ trợ nhiều endpoint, SSL, proxy, path prefix, header và callback cấu hình HTTP client. Nếu dùng header supplier để làm mới token, hàm supplier chạy trước request và không được blocking trong reactive setup.

### 3.1. Các bean có thể inject

Sau khi cấu hình, ứng dụng có thể inject:

```java
import org.springframework.stereotype.Component;
import org.springframework.data.elasticsearch.client.elc.ReactiveElasticsearchClient;
import org.springframework.data.elasticsearch.core.ReactiveElasticsearchOperations;

@Component
public class ProductSearchAdapter {

    private final ReactiveElasticsearchOperations operations;
    private final ReactiveElasticsearchClient reactiveClient;

    public ProductSearchAdapter(
            ReactiveElasticsearchOperations operations,
            ReactiveElasticsearchClient reactiveClient) {
        this.operations = operations;
        this.reactiveClient = reactiveClient;
    }
}
```

Thông thường chỉ cần `ReactiveElasticsearchOperations`. Giữ `ReactiveElasticsearchClient` cho trường hợp cần gọi API client cấp thấp hoặc một endpoint chưa được template abstraction hỗ trợ. Đừng inject `Rest5Client` rồi gọi API đồng bộ trong một controller WebFlux.

Ví dụ gọi Search API trực tiếp qua `ReactiveElasticsearchClient`:

```java
import co.elastic.clients.elasticsearch.core.search.ResponseBody;
import reactor.core.publisher.Mono;

public Mono<ResponseBody<Product>> searchRaw(String text) {
    return reactiveClient.search(s -> s
        .index("products")
        .size(20)
        .query(q -> q
            .match(m -> m
                .field("name")
                .query(text)
            )
        ),
        Product.class
    );
}
```

Ở tầng client mức thấp, một lần gọi `search()` trả `Mono<ResponseBody<Product>>`, tức một response có kích thước bị giới hạn bởi `size`. `ReactiveElasticsearchOperations.search()` chuyển kết quả sang abstraction `Flux<SearchHit<T>>` tiện hơn cho mapping của Spring Data. Chọn client mức thấp khi cần kiểm soát request/response cụ thể; nếu chỉ cần thao tác document và search thông thường, operations template giảm lượng code mapping và chuyển đổi phải tự quản lý.

### 3.2. Reactive repositories

Nếu dùng repository, bật reactive repository scanning:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.data.elasticsearch.repository.config.EnableReactiveElasticsearchRepositories;

@Configuration
@EnableReactiveElasticsearchRepositories(basePackageClasses = ProductRepository.class)
public class ReactiveRepositoryConfig {
}
```

Trong ứng dụng Spring Boot, repository scanning có thể được auto-configuration thực hiện theo package scan. Chỉ khai báo cấu hình thủ công khi cần chỉ rõ package hoặc tùy chỉnh infrastructure; tránh tạo hai cấu hình scan trùng nhau.

## 4. Entity và Reactive Repository

Spring Data mapping reactive dùng cùng metadata entity như imperative operations. Reactive chỉ thay đổi cách thực thi và kiểu trả về, không thay đổi cấu trúc document hoặc mapping Elasticsearch.

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.elasticsearch.annotations.Document;
import org.springframework.data.elasticsearch.annotations.Field;
import org.springframework.data.elasticsearch.annotations.FieldType;

@Document(indexName = "products")
public class Product {

    @Id
    private String id;

    @Field(type = FieldType.Keyword)
    private String sku;

    @Field(type = FieldType.Keyword)
    private String category;

    @Field(type = FieldType.Boolean)
    private boolean active;

    @Field(type = FieldType.Double)
    private double price;

    public Product(String sku, String category, boolean active, double price) {
        this.sku = sku;
        this.category = category;
        this.active = active;
        this.price = price;
    }

    // Getters and setters omitted.
}
```

Reactive repository có thể trả `Mono` cho kết quả tối đa một document và `Flux` cho nhiều document:

```java
import org.springframework.data.repository.reactive.ReactiveCrudRepository;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

public interface ProductRepository extends ReactiveCrudRepository<Product, String> {

    Flux<Product> findByCategoryAndActiveTrue(String category);

    Mono<Product> findFirstBySku(String sku);

    Mono<Long> countByCategory(String category);
}
```

Repository hỗ trợ query derivation, `Sort`, `Pageable` và custom query qua `@Query`. Ví dụ custom query:

```java
import org.springframework.data.elasticsearch.annotations.Query;

// Add this method to ProductRepository from the previous example.
@Query("{ \"bool\": { \"filter\": [ { \"term\": { \"category\": \"?0\" } }, { \"term\": { \"active\": true } } ] } }")
Flux<Product> findActiveInCategory(String category);
```

Với query JSON động hoặc phức tạp, kiểm tra kỹ placeholder và escaping. Không nối chuỗi đầu vào người dùng vào JSON Query DSL. Nếu cần kiểm soát cấu trúc query rõ hơn, dùng `ReactiveElasticsearchOperations` với `CriteriaQuery` hoặc `NativeQuery`.

## 5. Sử dụng ReactiveElasticsearchOperations

`ReactiveElasticsearchOperations` là abstraction phù hợp khi cần nhiều hơn CRUD đơn giản. Nó cung cấp thao tác lưu, đọc, xóa, tìm kiếm, đếm, aggregation, script, SQL và index operations dưới dạng reactive.

### 5.1. Lưu, đọc và xóa document

```java
import org.springframework.stereotype.Service;
import org.springframework.data.elasticsearch.core.ReactiveElasticsearchOperations;
import reactor.core.publisher.Mono;

@Service
public class ProductService {

    private final ReactiveElasticsearchOperations operations;

    public ProductService(ReactiveElasticsearchOperations operations) {
        this.operations = operations;
    }

    public Mono<Product> save(Product product) {
        return operations.save(product);
    }

    public Mono<Product> findById(String id) {
        return operations.get(id, Product.class);
    }

    public Mono<String> delete(Product product) {
        return operations.delete(product);
    }
}
```

`save` trả về entity đã lưu. Nếu ID được Elasticsearch tạo tự động, ID được gán trên object kết quả. `get` trả `Mono.empty()` khi không tìm thấy document; tầng service có thể chuyển empty thành lỗi nghiệp vụ bằng `switchIfEmpty`.

### 5.2. Kết hợp nhiều thao tác

Không cần `subscribe()` sau mỗi lời gọi. Hãy nối publisher bằng operator để toàn bộ chuỗi có chung vòng đời và lỗi được truyền về caller:

```java
public Mono<Product> createAndVerify(Product product) {
    return operations.save(product)
        .flatMap(saved -> operations.get(saved.getId(), Product.class))
        .switchIfEmpty(Mono.error(
            new IllegalStateException("Saved product could not be read back")
        ));
}
```

`flatMap` dùng khi bước tiếp theo trả về publisher. `map` dùng cho phép biến đổi đồng bộ, nhanh và không blocking. Nếu các bước phụ thuộc kết quả trước, nối tuần tự bằng `flatMap` hoặc `concatMap` thay vì khởi chạy tất cả cùng lúc.

### 5.3. CriteriaQuery cho điều kiện đơn giản

Spring Data cung cấp `CriteriaQuery` để xây truy vấn mà không cần viết trực tiếp Query DSL JSON:

```java
import org.springframework.data.elasticsearch.core.query.Criteria;
import org.springframework.data.elasticsearch.core.query.CriteriaQuery;
import org.springframework.data.elasticsearch.core.query.Query;
import org.springframework.data.elasticsearch.core.mapping.IndexCoordinates;
import org.springframework.data.elasticsearch.core.SearchHit;
import reactor.core.publisher.Flux;

public Flux<Product> findActiveAudioProducts() {
    Criteria criteria = new Criteria("category").is("audio")
        .and("active").is(true);

    Query query = new CriteriaQuery(criteria);

    return operations.search(
            query,
            Product.class,
            IndexCoordinates.of("products")
        )
        .map(SearchHit::getContent);
}
```

Các `Criteria` có thể kết hợp bằng AND hoặc OR. Trong Elasticsearch, AND thường được chuyển thành `must`, OR thành `should`. Với điều kiện lồng nhau hoặc Query DSL phức tạp, kiểm tra query được sinh ra và dùng API phù hợp.

### 5.4. NativeQuery cho Query DSL phức tạp

`NativeQuery` cho phép dùng trực tiếp các kiểu Query DSL của Elasticsearch Java API Client:

```java
import org.springframework.data.elasticsearch.client.elc.NativeQuery;
import org.springframework.data.elasticsearch.core.query.Query;
import org.springframework.data.elasticsearch.core.SearchHit;

Query nativeQuery = NativeQuery.builder()
    .withQuery(q -> q
        .bool(b -> b
            .must(m -> m
                .match(mm -> mm
                    .field("name")
                    .query("wireless headphones")
                )
            )
            .filter(f -> f
                .term(t -> t
                    .field("active")
                    .value(true)
                )
            )
        )
    )
    .build();

return operations.search(nativeQuery, Product.class, IndexCoordinates.of("products"))
    .map(SearchHit::getContent);
```

`NativeQuery` triển khai interface `org.springframework.data.elasticsearch.core.query.Query`. Lambda trong `withQuery` dùng builder của Elasticsearch Java API Client, còn biến `nativeQuery` có kiểu Query của Spring Data. Không import đồng thời hai class cùng tên `Query`; nếu cần giữ cả hai trong một file, dùng tên đầy đủ cho một kiểu.

## 6. Đọc metadata của kết quả search

`search()` trả `Flux<SearchHit<T>>`, mỗi hit có content cùng metadata như ID, score, sort values, highlight và inner hits.

Nếu cần cả metadata của toàn bộ response như tổng hit, quan hệ total hits, max score, aggregations hoặc execution duration, dùng `searchForHits()`:

```java
import org.springframework.data.elasticsearch.core.ReactiveSearchHits;
import org.springframework.data.elasticsearch.core.SearchHit;
import reactor.core.publisher.Flux;

public Flux<SearchHit<Product>> searchWithMetadata(Query query) {
    return operations.searchForHits(
            query,
            Product.class,
            Product.class,
            IndexCoordinates.of("products")
        )
        .flatMapMany((ReactiveSearchHits<Product> result) -> {
            log.info("totalHits={}, took={}",
                result.getTotalHits(), result.getExecutionDuration());
            return result.getSearchHits();
        });
}
```

`ReactiveSearchHits<T>` chứa metadata response và expose các hit qua `Flux<SearchHit<T>>`. Nếu chỉ cần document content, map `SearchHit::getContent`. Nếu cần score hoặc highlight, giữ lại `SearchHit<T>`.

## 7. Mono, Flux và cách ghép pipeline

Reactor cung cấp nhiều operator để phối hợp các nguồn dữ liệu bất đồng bộ.

| Operator | Công dụng | Ví dụ sử dụng |
|---|---|---|
| `map` | Biến đổi một giá trị đồng bộ | Chuyển `SearchHit<Product>` thành `Product` |
| `flatMap` | Nối một publisher bất đồng bộ | Lưu document rồi đọc lại |
| `flatMapMany` | Từ `Mono<T>` chuyển sang nhiều phần tử | Từ metadata response lấy `Flux<SearchHit<T>>` |
| `concatMap` | Xử lý từng phần tử theo thứ tự, chờ phần tử trước | Ghi event theo thứ tự nghiệp vụ |
| `flatMap(mapper, concurrency)` | Xử lý song song có giới hạn | Gọi dịch vụ phụ cho một nhóm document |
| `zip` | Kết hợp kết quả từ nhiều publisher | Đọc product và thông tin giá độc lập |
| `switchIfEmpty` | Xử lý publisher hoàn tất mà không phát giá trị | Trả lỗi khi không tìm thấy document |
| `onErrorResume` | Chọn luồng thay thế khi có lỗi | Fallback đọc cache khi backend tạm thời lỗi |
| `then` | Chờ publisher hoàn tất rồi trả `Mono<Void>` hoặc publisher tiếp theo | Hoàn tất batch mà không cần phát từng entity |

Ví dụ kết hợp hai thao tác độc lập:

```java
public Mono<ProductView> getProductView(String id) {
    Mono<Product> product = operations.get(id, Product.class)
        .switchIfEmpty(Mono.error(new ProductNotFoundException(id)));

    Mono<PriceInfo> price = pricingService.getPrice(id);

    return Mono.zip(product, price)
        .map(tuple -> new ProductView(tuple.getT1(), tuple.getT2()));
}
```

`zip` chỉ hoàn tất khi các nguồn đều phát giá trị. Nếu một nguồn là `Mono.empty()`, kết quả zip cũng có thể hoàn tất empty; hãy xác định rõ hợp đồng empty/error của từng service.

### 7.1. Giữ nguyên thứ tự khi cần

`flatMap` có thể xử lý nhiều phần tử đồng thời và phát kết quả theo thứ tự hoàn thành. Nếu thứ tự quan trọng, dùng `concatMap`:

```java
public Flux<Product> saveInOrder(Flux<Product> products) {
    return products.concatMap(operations::save);
}
```

`concatMap` chỉ bảo đảm thứ tự trong pipeline này. Nó không tự tạo transaction và không bảo đảm thứ tự giữa nhiều instance ứng dụng hoặc nhiều producer độc lập.

### 7.2. Giới hạn concurrency

Không dùng `flatMap` mặc định trên một luồng không giới hạn nếu mỗi phần tử tạo thêm request Elasticsearch hoặc HTTP:

```java
return productIds.flatMap(
    id -> operations.get(id, Product.class),
    8
);
```

Tham số `8` giới hạn số inner publisher đồng thời do operator quản lý. Chọn concurrency dựa trên connection pool, khả năng cluster và latency thực tế. Tăng concurrency không luôn làm throughput tăng; khi node quá tải, nó có thể làm hàng đợi và latency tăng theo.

## 8. Backpressure và giới hạn của Flux

Backpressure là cơ chế consumer báo cho upstream biết nó đang cần bao nhiêu phần tử. Trong Reactive Streams, subscriber gửi `request(n)` để thể hiện demand. Reactor truyền demand ngược qua chuỗi operator, và mỗi operator có thể thay đổi cách yêu cầu upstream.

Backpressure giúp điều phối tốc độ giữa các thành phần trong ứng dụng. Nó không tự động điều khiển mọi tài nguyên phía Elasticsearch.

### 8.1. `subscribe()` và `block()` có thể tạo demand không giới hạn

Các dạng `subscribe()` phổ biến, `block()`, `blockFirst()`, `blockLast()` và chuyển sang `toIterable()`/`toStream()` thường yêu cầu upstream phát với demand không giới hạn (`Long.MAX_VALUE`). Vì vậy, đừng giả định rằng dùng `Flux` đồng nghĩa pipeline luôn có backpressure hữu hạn.

Trong WebFlux, controller nên trả `Mono` hoặc `Flux` để framework quản lý subscription:

```java
@RestController
@RequestMapping("/products")
public class ProductController {

    private final ProductService service;

    public ProductController(ProductService service) {
        this.service = service;
    }

    @GetMapping("/{id}")
    public Mono<Product> get(@PathVariable String id) {
        return service.findById(id);
    }

    @GetMapping
    public Flux<Product> search(@RequestParam String category) {
        return service.findActiveByCategory(category);
    }
}
```

Không gọi `subscribe()` trong controller hoặc service để khởi chạy một luồng riêng rồi trả response ngay. Cách đó tách thao tác khỏi vòng đời HTTP request, khiến caller không còn điều khiển được lỗi, cancellation và thời điểm hoàn tất.

### 8.2. Flux từ search không phải luồng server vô hạn

Elasticsearch Search API trả kết quả theo request với `size` và cơ chế phân trang. `ReactiveSearchOperations.search()` phát các `SearchHit` qua `Flux`; `ReactiveSearchHits` cũng cung cấp `Flux<SearchHit<T>>` bên cạnh metadata response.

Điều này không có nghĩa server đợi consumer yêu cầu từng hit rồi mới thực hiện search tiếp theo. Một search response vẫn có kích thước do request quyết định; `Flux` kiểm soát cách các hit được tiêu thụ trong ứng dụng. Backpressure không thay thế `size`, `Pageable`, `search_after` hoặc Point in Time.

Với một truy vấn lấy 10.000 document, đặt `size` nhỏ hơn và lấy nhiều trang nếu cần. Với export dài, cân nhắc Point in Time (PIT) kết hợp `search_after` để duyệt ổn định, đóng PIT khi hoàn tất. `ReactiveSearchOperations` có các phương thức reactive `openPointInTime` và `closePointInTime`; theo dõi PIT ID mới được trả về qua `ReactiveSearchHits.getPointInTimeId()` khi API sử dụng PIT.

### 8.3. Điều chỉnh demand trong pipeline

Các operator như `limitRate`, `buffer`, `window`, `flatMap` và `concatMap` thay đổi cách demand được truyền upstream.

```java
return operations.search(query, Product.class, IndexCoordinates.of("products"))
    .limitRate(32)
    .map(SearchHit::getContent);
```

`limitRate(32)` chia demand downstream thành các batch nhỏ hơn trên publisher. Nó hữu ích khi upstream có thể đáp ứng demand theo phần tử; nó không thay đổi `size` của request Elasticsearch đã gửi. Để giới hạn số hit mà search trả về, hãy cấu hình page size trong Query.

Không dùng `onBackpressureBuffer()` không giới hạn như một giải pháp mặc định. Nếu producer nhanh hơn consumer, buffer không giới hạn có thể tăng heap cho đến khi ứng dụng gặp áp lực bộ nhớ. Nếu cần buffer, hãy đặt giới hạn và chính sách xử lý khi đầy.

## 9. Bulk indexing với Flux

Reactive document operations hỗ trợ lưu một `Mono<T>` hoặc một `Flux<T>`. Với luồng lớn, overload `save(Flux<T>, Class<?>, int bulkSize)` gom document thành batch và gửi Bulk API.

```java
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

public Mono<Void> importProducts(Flux<Product> source) {
    return operations.save(source, Product.class, 250)
        .then();
}
```

Ở ví dụ trên, `250` là số document mục tiêu trong một bulk batch. Implementation sử dụng cơ chế buffer theo kích thước và timeout tối đa khoảng 200 ms để batch không phải chờ vô hạn khi nguồn phát chậm. Chọn batch size theo kích thước document, giới hạn request, throughput và khả năng của cluster.

### 9.1. Bulk không phải một transaction

Khi batch được chia thành nhiều request, Spring Data gửi các request lần lượt. Nếu một request thất bại toàn bộ, các batch tiếp theo không được gửi. Nếu một số document trong batch thất bại, lỗi item được thu thập và có thể được báo bằng `BulkFailureException` sau khi xử lý các batch.

Những document đã được ghi thành công ở các batch trước không bị rollback khi một batch sau thất bại. Ngay trong một bulk request, từng item cũng có thể thành công hoặc thất bại độc lập. Vì vậy:

- Không xem một `Flux` hoàn tất lỗi là bằng chứng không có document nào được ghi.
- Đọc thông tin lỗi từng item để xác định document nào cần xử lý lại.
- Dùng ID xác định và thao tác idempotent khi có thể.
- Lưu checkpoint hoặc trạng thái import để có thể tiếp tục từ phần chưa thành công.
- Không retry toàn bộ nguồn nếu các thao tác ghi trước đó có side effect hoặc tạo ID mới.

### 9.2. Nguồn dữ liệu có sẵn trong bộ nhớ

Nếu nguồn dữ liệu là một collection đã có sẵn, có thể chuyển nó thành `Flux` và vẫn dùng overload có `bulkSize`:

```java
import java.util.List;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

public Mono<Void> importExisting(List<Product> products) {
    return operations.save(
            Flux.fromIterable(products),
            Product.class,
            250
        )
        .then();
}
```

`BulkOptions` cũng xuất hiện trong các API bulk khác của Spring Data, nhưng overload reactive `save(Flux<T>, Class<?>, int)` dùng tham số `bulkSize` để chia batch. Giới hạn theo số byte cần được cân nhắc riêng khi document có kích thước rất khác nhau. Theo dõi kích thước request và lỗi 413 hoặc 429 thay vì chỉ tăng số document trong mỗi batch.

## 10. Timeout, retry và xử lý lỗi

Reactive publisher truyền lỗi qua signal `onError`. Dùng các operator để đặt chính sách lỗi ở đúng tầng.

### 10.1. Timeout

```java
return operations.get(id, Product.class)
    .timeout(Duration.ofSeconds(2));
```

`timeout` phát lỗi khi publisher không phát kết quả trong thời gian cho phép. Khi timeout, Reactor hủy subscription upstream. Tuy nhiên, cancellation không bảo đảm Elasticsearch đã dừng xử lý request ở phía server. Request có thể đã tới cluster và tiếp tục chạy sau khi ứng dụng ngừng chờ.

Timeout ở Reactor cũng khác với timeout của HTTP transport hoặc search timeout phía Elasticsearch. Hãy chọn deadline của API nghiệp vụ và cấu hình transport phù hợp; với truy vấn dài, nên cân nhắc task bất đồng bộ thay vì giữ HTTP request mở quá lâu.

### 10.2. Retry có giới hạn và backoff

```java
import java.time.Duration;
import reactor.util.retry.Retry;

public Mono<Product> findWithRetry(String id) {
    return operations.get(id, Product.class)
        .timeout(Duration.ofSeconds(2))
        .retryWhen(
            Retry.backoff(2, Duration.ofMillis(100))
                .maxBackoff(Duration.ofSeconds(2))
                .jitter(0.5)
                .filter(this::isTransientFailure)
        );
}
```

`Retry.backoff(2, ...)` cho phép tối đa hai lần retry sau lần gọi ban đầu. Backoff tăng dần và jitter giúp các instance không đồng loạt gửi lại request tại cùng thời điểm.

Chỉ retry lỗi có khả năng tạm thời như lỗi kết nối, một số lỗi gateway hoặc HTTP 429. Không retry tự động lỗi mapping, query sai, xác thực 401/403, index không tồn tại hoặc lỗi nghiệp vụ. Phân loại exception theo status và nguyên nhân thực tế của client.

### 10.3. Retry có thể chạy lại side effect

`retryWhen` resubscribe vào publisher nguồn. Nếu publisher chứa nhiều thao tác ghi, một lần retry có thể chạy lại toàn bộ chuỗi. Vì vậy:

- Search/Get thường dễ retry hơn thao tác ghi.
- Index document với ID xác định và payload ổn định có thể idempotent ở trạng thái document.
- Index bằng ID tự sinh có thể tạo document trùng.
- Update tăng counter, append array hoặc gọi dịch vụ gửi thông báo có thể thực hiện side effect nhiều lần.
- Bulk có thể đã ghi một số item trước khi phát lỗi; cần retry theo item hoặc batch có thể đối soát.

Đặt retry tại ranh giới thao tác nhỏ nhất có thể, dùng idempotency key hoặc versioning khi cần, và không retry lỗi không rõ trạng thái mà không có chiến lược đối soát.

### 10.4. Fallback và chuyển đổi lỗi

`onErrorResume` có thể chuyển một lỗi tạm thời thành dữ liệu cache hoặc lỗi domain rõ ràng:

```java
public Mono<ProductView> getProductView(String id) {
    return operations.get(id, Product.class)
        .map(ProductView::from)
        .onErrorResume(this::isTransientFailure,
            error -> productCache.get(id)
                .map(ProductView::fromCached)
        );
}
```

Fallback chỉ nên dùng nếu dữ liệu thay thế có ý nghĩa với nghiệp vụ. Nếu cache không có dữ liệu, lỗi nên được truyền tiếp. Không chuyển mọi exception thành `Mono.empty()` vì caller sẽ không phân biệt được không tìm thấy document với cluster đang lỗi.

## 11. Cancellation và vòng đời request

Khi client HTTP đóng kết nối hoặc downstream không còn cần kết quả, framework có thể cancel subscription. Cancellation được truyền qua pipeline đến publisher upstream. Reactor khuyến nghị để framework quản lý subscription thay vì tạo subscription độc lập trong service.

Ví dụ lưu pipeline và trả kết quả:

```java
public Mono<Product> update(Product product) {
    return operations.save(product)
        .doOnCancel(() -> log.info("Product save was cancelled"))
        .doOnError(error -> log.warn("Product save failed", error));
}
```

`doOnCancel` chỉ ghi nhận cancellation. Nó không phải thao tác rollback. Nếu request ghi đã tới Elasticsearch, document có thể vẫn được ghi dù caller đã ngắt kết nối. Khi kết quả không chắc chắn, hãy dùng GET hoặc đối soát theo ID để xác định trạng thái trước khi replay.

Với tác vụ export hoặc import dài, đừng gắn toàn bộ công việc vào vòng đời của một HTTP connection nếu người dùng có thể rời trang hoặc gateway timeout. Hãy tạo job có ID, lưu trạng thái, chạy nền theo cơ chế quản lý task và cung cấp API theo dõi tiến độ.

## 12. Tránh blocking trong reactive pipeline

Các lời gọi dưới đây thường là dấu hiệu cần xem lại thiết kế:

```java
// Không nên: block trong controller hoặc service WebFlux.
Product product = operations.get(id, Product.class).block();

// Không nên: tạo subscription tách khỏi request hiện tại.
operations.save(product).subscribe();
```

`block()` giữ thread cho đến khi có kết quả. Gọi nó trên event loop có thể làm các request khác bị chậm. `subscribe()` bên trong service khiến service không còn trả lỗi hoặc cancellation của thao tác đó cho caller.

Hãy trả publisher:

```java
public Mono<Product> load(String id) {
    return operations.get(id, Product.class);
}
```

Nếu phải gọi một thư viện blocking không thể thay thế, cô lập nó trên bounded elastic scheduler:

```java
public Mono<LegacyResult> callLegacyClient(String key) {
    return Mono.fromCallable(() -> legacyBlockingClient.fetch(key))
        .subscribeOn(Schedulers.boundedElastic());
}
```

Cách này chỉ chuyển blocking call sang worker thread phù hợp; nó không biến thư viện blocking thành non-blocking I/O. Giới hạn concurrency và thời gian chờ của phần legacy vẫn cần được kiểm soát.

## 13. Giới hạn về transaction và tính nhất quán

Reactive composition không tự tạo transaction. Elasticsearch bảo đảm thao tác ghi ở cấp document theo API tương ứng, nhưng Bulk API không cung cấp ACID transaction cho toàn bộ batch hoặc nhiều batch. Một luồng `Flux` gồm nhiều lần `save` cũng không trở thành một transaction chỉ vì các publisher được nối với nhau.

Nếu ứng dụng dùng relational database làm source of truth và Elasticsearch làm search projection, không thể giả định một `@Transactional` thông thường sẽ commit hoặc rollback đồng thời cả hai hệ thống.

Một mô hình phù hợp là transactional outbox:

1. Ghi dữ liệu nghiệp vụ và outbox event trong cùng transaction của database nguồn.
2. Worker đọc event và chuyển thành document Elasticsearch.
3. Dùng document ID hoặc event ID ổn định để xử lý lặp an toàn.
4. Ghi nhận checkpoint và trạng thái thành công/thất bại.
5. Retry lỗi tạm thời có giới hạn; chuyển event không thể xử lý sang dead-letter hoặc hàng đợi điều tra.
6. Có quy trình rebuild projection từ source of truth khi cần.

Nếu cần nhiều document được cập nhật như một nghiệp vụ logic, thiết kế version, idempotency, event ordering và bước bù trừ. Đừng dựa vào việc hủy subscription để hoàn tác những document đã được Elasticsearch ghi thành công.

## 14. Kiểm thử reactive operations

`StepVerifier` trong `reactor-test` cho phép kiểm tra signal của `Mono` và `Flux` mà không cần gọi `block()` trong test logic.

```java
import org.junit.jupiter.api.Test;
import reactor.test.StepVerifier;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotNull;

class ProductServiceTest {

    private final ProductService service = createServiceWithTestClient();

    @Test
    void savesAndReturnsProduct() {
        Product product = new Product("P-1001", "audio", true, 1290000.0);

        StepVerifier.create(service.save(product))
            .assertNext(saved -> {
                assertNotNull(saved.getId());
                assertEquals("audio", saved.getCategory());
            })
            .verifyComplete();
    }

    @Test
    void returnsEmptyWhenDocumentDoesNotExist() {
        StepVerifier.create(service.findById("missing-id"))
            .verifyComplete();
    }
}
```

`createServiceWithTestClient()` đại diện cho fixture của test. Với integration test, dùng Elasticsearch Testcontainers hoặc môi trường Elasticsearch kiểm thử có phiên bản tương thích. Không chỉ mock `ReactiveElasticsearchOperations` rồi kết luận mapping, analyzer, nested query và bulk semantics đã đúng.

### 14.1. Kiểm tra lỗi và cancellation

```java
StepVerifier.create(service.findById("bad-request"))
    .expectErrorMatches(error -> error instanceof IllegalArgumentException)
    .verify();

StepVerifier.create(service.streamProducts())
    .thenRequest(1)
    .expectNextCount(1)
    .thenCancel()
    .verify();
```

Kiểm thử cancellation giúp xác nhận pipeline phản ứng đúng khi downstream không còn nhu cầu. Với thao tác ghi, vẫn phải kiểm tra trạng thái document ở Elasticsearch vì cancel không chứng minh server chưa commit.

### 14.2. Kiểm tra bulk import

Trong integration test, tạo batch có một document vi phạm mapping và các document hợp lệ. Xác minh:

- Document hợp lệ có thể đã được index dù batch phát lỗi.
- Exception chứa thông tin lỗi item.
- Retry chỉ áp dụng cho lỗi có thể retry.
- ID ổn định giúp tránh nhân đôi khi import lại.
- Batch kế tiếp có được gửi hay không theo chính sách và loại lỗi.

Không chỉ assert rằng `StepVerifier` nhận `onError`; hãy kiểm tra trạng thái dữ liệu thực tế sau lỗi.

## 15. Quan sát và vận hành

Spring Data Elasticsearch tích hợp Observation để ghi nhận thời gian thao tác và tạo trace/metric. Với reactive template, observation bắt đầu khi subscription chạy và kết thúc khi publisher complete, error hoặc cancel.

Theo dõi ít nhất các chỉ số sau:

| Nhóm | Chỉ số |
|---|---|
| Latency | p50, p95, p99 theo operation; timeout count |
| Throughput | Số search/save/delete request mỗi giây |
| Reactive pipeline | Số subscription đang chạy, cancellation, error signal |
| Backpressure | Demand, buffer size, số phần tử bị drop hoặc overflow nếu dùng operator tương ứng |
| Bulk | Batch size, byte size, thời gian mỗi batch, item failure count |
| Elasticsearch | HTTP 429, shard failure, search timeout, indexing rejection, cluster health |
| Application | Event-loop lag, heap, GC, bounded-elastic queue, connection pool pending |

`ReactiveElasticsearchTemplate` hỗ trợ observation convention. Mặc định, tên index được ghi ở high-cardinality trace key thay vì metric tag để tránh tạo quá nhiều time series khi ứng dụng có nhiều index hoặc index luân phiên. Có thể tùy chỉnh convention nếu tập index có số lượng nhỏ và cố định.

Không bật log toàn bộ request/response ở mức TRACE lâu dài trong production. Query và document có thể chứa dữ liệu nhạy cảm; bật logging có chọn lọc trong thời gian điều tra và làm sạch dữ liệu trước khi lưu.

## 16. Những giới hạn thường gặp của reactive stack

| Giới hạn | Hệ quả | Cách xử lý |
|---|---|---|
| `Flux` không tự giới hạn search page | Một response lớn vẫn có thể chiếm bộ nhớ | Đặt page size; dùng PIT và `search_after` cho export lớn |
| Backpressure không điều khiển trực tiếp số shard hoặc query cost | Elasticsearch vẫn phải xử lý request đã nhận | Giới hạn concurrency, page size, timeout và query complexity |
| `subscribe()` tạo luồng xử lý độc lập | Caller không kiểm soát được lỗi/cancel | Trả `Mono`/`Flux` cho framework hoặc caller |
| `block()` giữ thread | Có thể làm nghẽn event loop | Giữ pipeline reactive; cô lập thư viện blocking bằng bounded elastic khi bắt buộc |
| `flatMap` chạy song song | Thứ tự kết quả có thể thay đổi và tải tăng | Đặt concurrency; dùng `concatMap` nếu cần thứ tự |
| Buffer không giới hạn | Heap tăng khi consumer chậm | Dùng buffer có giới hạn và chính sách overflow |
| Bulk chia thành nhiều request | Có thể có partial success, không rollback | Đối soát từng item, ID ổn định, checkpoint và retry có chọn lọc |
| Cancellation không bảo đảm server dừng ngay | Kết quả ghi có thể không rõ | Kiểm tra trạng thái theo ID và dùng idempotency |
| Reactive không tạo transaction đa document | Một phần dữ liệu có thể đã commit | Dùng outbox, versioning, compensation và rebuild |
| Trộn API đồng bộ và reactive | Blocking call làm giảm lợi ích của WebFlux | Chọn một mô hình rõ ràng hoặc tạo boundary cô lập |

## 17. Khi nào nên dùng reactive và khi nào nên dùng imperative?

| Tình huống | Lựa chọn gợi ý | Lý do |
|---|---|---|
| Ứng dụng WebFlux gọi nhiều dịch vụ I/O bất đồng bộ | Reactive | Có thể giữ pipeline non-blocking xuyên suốt |
| API cần stream kết quả có giới hạn cho caller | Reactive | `Flux` phối hợp tốt với WebFlux và cancellation |
| Batch import từ nguồn phát dữ liệu theo luồng | Reactive | Có thể batch và giới hạn concurrency theo demand |
| Ứng dụng Spring MVC đồng bộ, tải vừa phải | Imperative có thể phù hợp | Reactive không tự làm nghiệp vụ nhanh hơn |
| Xử lý CPU-bound nặng | Tùy mô hình | Reactive không tăng năng lực CPU; cần giới hạn worker và đo tải |
| Thư viện phụ thuộc JDBC hoặc client blocking | Imperative hoặc boundary riêng | Tránh blocking event loop |
| Công việc quản trị index chạy theo lịch | Cả hai | Chọn theo stack hiện có và nhu cầu orchestration |

Không chuyển toàn bộ ứng dụng sang reactive chỉ để gọi một API Elasticsearch. Lợi ích xuất hiện khi nhiều thành phần có thể phối hợp non-blocking và nhóm hiểu cách vận hành Reactor.

## 18. Quy trình thiết kế một luồng reactive an toàn

Khi triển khai endpoint tìm kiếm hoặc import, có thể đi theo các bước:

1. Xác định hợp đồng: `Mono` cho kết quả đơn, `Flux` cho nhiều phần tử; xác định rõ empty, error và cancellation.
2. Xác minh phiên bản Spring Data Elasticsearch, Spring Framework và Elasticsearch server tương thích.
3. Cấu hình `ReactiveElasticsearchConfiguration`, TLS, credential và timeout.
4. Dùng `ReactiveElasticsearchOperations` hoặc reactive repository cho truy cập dữ liệu.
5. Chọn `CriteriaQuery` cho tiêu chí đơn giản, `NativeQuery` cho Query DSL phức tạp.
6. Đặt `size` và cơ chế phân trang cho search; không trông chờ backpressure tự giảm kích thước response.
7. Giới hạn `flatMap` concurrency, buffer và bulk size.
8. Đặt timeout, phân loại lỗi và retry có giới hạn; chỉ retry thao tác an toàn.
9. Đảm bảo tenant/security filter được thêm từ server-side context.
10. Kiểm thử `Mono`, `Flux`, lỗi, cancellation, bulk partial success và mapping với Elasticsearch thật.
11. Quan sát latency, event-loop lag, connection pool, batch failure và cluster rejection.

## 19. Bài thực hành

Một dịch vụ catalog dùng Spring WebFlux để tìm kiếm sản phẩm trên Elasticsearch. API cần tìm theo danh mục, trạng thái active và khoảng giá. Một luồng import nhận sản phẩm từ message source và ghi vào index theo batch.

Hãy thực hiện các nhiệm vụ sau:

1. Tạo `Product` entity với `@Document` và các field được map đúng kiểu.
2. Cấu hình `ReactiveElasticsearchConfiguration` với HTTPS, credential từ môi trường và timeout phù hợp.
3. Tạo `ReactiveProductRepository` với finder method trả `Flux<Product>` và `Mono<Product>`.
4. Tạo service dùng `ReactiveElasticsearchOperations` để save, get, delete và count.
5. Dùng `CriteriaQuery` tìm sản phẩm active theo category và khoảng giá.
6. Dùng `searchForHits()` để đọc total hits, execution duration và các `SearchHit`.
7. Tạo WebFlux controller trả `Mono`/`Flux` trực tiếp; không gọi `subscribe()` trong controller.
8. Dùng `flatMap` với concurrency giới hạn để làm giàu kết quả từ dịch vụ giá; dùng `concatMap` cho một chuỗi cần giữ thứ tự.
9. Import 10.000 sản phẩm bằng `save(Flux<Product>, Product.class, bulkSize)`; thử các batch size khác nhau.
10. Tạo một document lỗi mapping giữa các document hợp lệ và kiểm tra partial success của bulk.
11. Đặt timeout và retry có backoff cho lỗi 429 hoặc lỗi mạng tạm thời; xác minh lỗi mapping và authorization không bị retry.
12. Hủy subscription giữa lúc đọc kết quả và quan sát cancellation; kiểm tra request đã gửi tới Elasticsearch có tiếp tục xử lý hay không.
13. Dùng `StepVerifier` kiểm tra kết quả, empty, error và cancellation.
14. Tạo dashboard theo dõi p95 latency, event-loop lag, concurrency, bulk failure, retry và cluster rejection.
15. So sánh cùng workload với imperative `ElasticsearchOperations` và giải thích khi nào reactive đem lại lợi ích rõ rệt.

**Câu hỏi tự kiểm tra**

1. `Mono<T>` khác `Flux<T>` như thế nào?
2. Vai trò của `ReactiveElasticsearchClient` và `ReactiveElasticsearchOperations` khác nhau ở đâu?
3. Vì sao Spring Data khuyến nghị dùng operations abstraction cho phần lớn tác vụ?
4. Vì sao `subscribe()` trong service thường là anti-pattern?
5. Backpressure truyền demand từ subscriber về upstream như thế nào?
6. Vì sao `subscribe()` và `block()` có thể tạo demand không giới hạn?
7. `limitRate()` có thay đổi `size` của Elasticsearch Search API không?
8. `ReactiveSearchHits` cung cấp những metadata nào ngoài các document?
9. Vì sao `Flux<SearchHit<T>>` không có nghĩa Elasticsearch trả một luồng document vô hạn?
10. Bulk `save(Flux<T>, ..., bulkSize)` chia batch như thế nào?
11. Tại sao lỗi bulk không có nghĩa mọi document đều chưa được ghi?
12. Cancellation khác rollback ở điểm nào?
13. Vì sao retry một pipeline có side effect có thể gây ghi trùng?
14. Khi nào dùng `concatMap` thay cho `flatMap`?
15. Vì sao reactive không tự tạo transaction nhiều document?
16. Khi nào nên dùng PIT và `search_after` thay vì tăng page size?
17. Làm thế nào kiểm thử reactive publisher mà không cần `block()`?
18. Khi nào nên giữ imperative stack thay vì chuyển sang reactive?

## 20. Tài liệu tham khảo

- [Spring Data Elasticsearch — Reactive Elasticsearch Operations](https://docs.spring.io/spring-data/elasticsearch/reference/elasticsearch/reactive-template.html) — API reactive template và cách sử dụng operations.
- [Spring Data Elasticsearch — Reactive Repositories](https://docs.spring.io/spring-data/elasticsearch/reference/elasticsearch/repositories/reactive-elasticsearch-repositories.html) — `ReactiveCrudRepository`, `Flux`, `Mono`, finder method và cấu hình repository.
- [Spring Data Elasticsearch — Client Configuration](https://docs.spring.io/spring-data/elasticsearch/reference/elasticsearch/clients.html) — `ReactiveElasticsearchConfiguration`, `ReactiveElasticsearchClient`, `Rest5Client` và timeout.
- [Spring Data Elasticsearch — Version Compatibility](https://docs.spring.io/spring-data/elasticsearch/reference/elasticsearch/versions.html) — ma trận Spring Data, Elasticsearch và Spring Framework.
- [Spring Data Elasticsearch — Elasticsearch Operations](https://docs.spring.io/spring-data/elasticsearch/reference/elasticsearch/template.html) — query types, `CriteriaQuery`, `NativeQuery`, bulk và search result types.
- [ReactiveDocumentOperations API](https://docs.spring.io/spring-data/elasticsearch/reference/api/java/org/springframework/data/elasticsearch/core/ReactiveDocumentOperations.html) — chữ ký `save`, `saveAll`, bulk và các thao tác document.
- [ReactiveSearchOperations API](https://docs.spring.io/spring-data/elasticsearch/reference/api/java/org/springframework/data/elasticsearch/core/ReactiveSearchOperations.html) — search, searchForHits, PIT, count và aggregation.
- [ReactiveSearchHits API](https://docs.spring.io/spring-data/elasticsearch/reference/api/java/org/springframework/data/elasticsearch/core/ReactiveSearchHits.html) — metadata và `Flux<SearchHit<T>>`.
- [ReactiveElasticsearchClient API](https://docs.spring.io/spring-data/elasticsearch/reference/api/java/org/springframework/data/elasticsearch/client/elc/ReactiveElasticsearchClient.html) — các thao tác client cấp thấp trả về `Mono`.
- [Project Reactor Reference Guide — Subscribe and Backpressure](https://projectreactor.io/docs/core/release/reference/coreFeatures/simple-ways-to-create-a-flux-or-mono-and-subscribe-to-it.html) — subscription, cancellation, demand, `BaseSubscriber`, `limitRate` và backpressure.
- [Project Reactor Reference Guide — Error Handling](https://projectreactor.io/docs/core/release/reference/coreFeatures/error-handling.html) — `onErrorResume`, retry và cách xử lý lỗi trong pipeline.
