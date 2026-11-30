# Kiểm thử tích hợp bằng Testcontainers và chờ dữ liệu có thể tìm kiếm

Kiểm thử một repository Elasticsearch bằng mock có thể xác nhận service gọi đúng phương thức, nhưng không chứng minh mapping được tạo đúng, analyzer hoạt động đúng, Query DSL trả đúng document hay dữ liệu đã được refresh để tìm kiếm. Những hành vi đó chỉ được xác nhận khi test gửi request đến một Elasticsearch server thật.

Testcontainers giúp mỗi bộ integration test khởi chạy Elasticsearch trong Docker, kết nối Spring Data Elasticsearch vào endpoint động của container, chuẩn bị index và dữ liệu mẫu, sau đó dọn môi trường khi test kết thúc. Test chạy trên cùng engine và REST API mà ứng dụng dùng, trong khi mỗi lần chạy có thể bắt đầu từ một môi trường sạch.

Một điểm dễ gây lỗi trong integration test là nhầm lẫn giữa **ghi document thành công** và **document đã xuất hiện trong kết quả search**. Elasticsearch là hệ thống near-real-time: thao tác index có thể được xác nhận trước khi refresh làm dữ liệu hiển thị cho search. Bài này tập trung vào cách tạo môi trường kiểm thử đáng tin cậy và cách chờ đúng điều kiện searchable mà không phụ thuộc vào thời gian ngủ cố định.

## 1. Unit test và integration test kiểm tra những gì?

Hai loại test giải quyết các câu hỏi khác nhau:

| Loại test | Phạm vi | Điều có thể xác nhận | Điều không thể xác nhận |
|---|---|---|---|
| Unit test với mock | Một service hoặc query factory | Nhánh điều kiện, xử lý lỗi, tham số gọi repository, quy tắc nghiệp vụ | Elasticsearch mapping, analyzer, refresh, shard và kết quả truy vấn thực |
| Integration test với Testcontainers | Ứng dụng kết nối Elasticsearch thật | Serialization, mapping, index creation, query, sort, aggregation, refresh và bulk behavior | Failover nhiều node, phân vùng mạng production hoặc tải của cluster lớn |
| System test với môi trường nhiều node | Nhiều thành phần và cluster gần production | Replication, shard allocation, security integration, rolling upgrade và hành vi phân tán | Mọi điều kiện tải hoặc lỗi production thực tế |

Không cần khởi động container cho từng unit test. Hãy dùng mock cho logic thuần Java và dành Testcontainers cho các hành vi phụ thuộc Elasticsearch. Cách phân chia này giữ test nhanh mà vẫn có bằng chứng về mapping và query.

## 2. Chọn phiên bản Elasticsearch tương thích

Image dùng trong test nên bám theo phiên bản Elasticsearch mà Spring Data Elasticsearch hỗ trợ trong dự án. Theo ma trận Spring Data hiện hành tại thời điểm biên soạn:

| Spring Data Release Train | Spring Data Elasticsearch | Elasticsearch | Spring Framework |
|---|---|---|---|
| `2026.1` | `6.2.x` | `9.5.6` | `7.1.x` |
| `2026.0` | `6.1.x` | `9.4.2` | `7.0.x` |
| `2025.1` | `6.0.x` | `9.2.2` | `7.0.x` |
| `2025.0` | `5.5.x` | `8.18.1` | `6.2.x` |

Ví dụ bên dưới dùng Elasticsearch `9.5.6` để khớp với Spring Data Elasticsearch `6.2.x`. Hãy thay tag image theo ma trận của ứng dụng. Không dùng tag `latest` trong test suite vì image có thể thay đổi giữa hai lần chạy và làm kết quả CI không ổn định.

Testcontainers Java có module Elasticsearch riêng, dựa trên Docker image chính thức của Elastic. Phiên bản module hiện hành được tài liệu Testcontainers minh họa là `2.0.5`; kiểm tra release tương ứng nếu dự án đang dùng Testcontainers BOM hoặc dependency management riêng.

## 3. Thêm dependency kiểm thử

Với Spring Boot, ví dụ Maven:

```xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-test</artifactId>
        <scope>test</scope>
    </dependency>

    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-testcontainers</artifactId>
        <scope>test</scope>
    </dependency>

    <dependency>
        <groupId>org.testcontainers</groupId>
        <artifactId>testcontainers-elasticsearch</artifactId>
        <version>${testcontainers.version}</version>
        <scope>test</scope>
    </dependency>

    <dependency>
        <groupId>org.awaitility</groupId>
        <artifactId>awaitility</artifactId>
        <scope>test</scope>
    </dependency>
</dependencies>
```

Đặt `testcontainers.version` theo phiên bản Testcontainers đã chọn, ví dụ `2.0.5`. Spring Boot quản lý version cho các dependency thuộc BOM của Boot; kiểm tra dependency tree để tránh kéo hai phiên bản Testcontainers khác nhau.

Nếu dùng JUnit extension với `@Testcontainers` và `@Container`, thêm module `testcontainers-junit-jupiter` cùng version. Ví dụ chính trong bài dùng container như một Spring bean, nên Spring quản lý vòng đời container cùng ApplicationContext.

## 4. Khởi chạy Elasticsearch bằng Testcontainers

Elasticsearch 8 trở lên bật security và HTTPS theo mặc định trong image chính thức. Vì vậy, test cần cấu hình client tin cậy CA của container và gửi credential. Không nên tắt TLS trong toàn bộ test suite chỉ để rút ngắn cấu hình; kiểm thử kết nối bảo mật giúp phát hiện lỗi cấu hình gần với production hơn.

### 4.1. Dùng Spring Boot Service Connection

Spring Boot có thể tự tạo `ElasticsearchConnectionDetails` từ `ElasticsearchContainer` thông qua `@ServiceConnection`. Với Elasticsearch bật HTTPS, `@Ssl` yêu cầu Boot nhận diện SSL material của container và cấu hình client tương ứng.

```java
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.springframework.boot.testcontainers.service.connection.Ssl;
import org.springframework.context.annotation.Bean;
import org.testcontainers.elasticsearch.ElasticsearchContainer;
import org.testcontainers.utility.DockerImageName;

@TestConfiguration(proxyBeanMethods = false)
class ElasticsearchTestConfiguration {

    @Bean
    @ServiceConnection
    @Ssl
    ElasticsearchContainer elasticsearchContainer() {
        return new ElasticsearchContainer(
            DockerImageName.parse(
                "docker.elastic.co/elasticsearch/elasticsearch:9.5.6"
            )
        ).withEnv("ES_JAVA_OPTS", "-Xms512m -Xmx512m");
    }
}
```

`@ServiceConnection` tạo connection details mà auto-configuration của Spring Boot sử dụng thay cho endpoint cấu hình sẵn. `@Ssl` giúp client kiểm tra certificate của Elasticsearch container. Không cần hard-code host port vì Testcontainers cấp cổng động.

Đặt container thành bean trong test configuration giúp vòng đời của container gắn với Spring ApplicationContext. Điều này hữu ích khi Spring TestContext cache context giữa nhiều test class; một static `@Container` bị dừng sau class đầu tiên có thể khiến context được tái sử dụng trỏ tới container đã dừng.

### 4.2. Kết hợp với SpringBootTest

```java
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.annotation.Import;

@SpringBootTest
@Import(ElasticsearchTestConfiguration.class)
class ApplicationIntegrationTest {
    // Inject ElasticsearchOperations and test services here.
}
```

`@SpringBootTest` khởi tạo application context đầy đủ. Đây là lựa chọn phù hợp khi muốn kiểm tra cả cấu hình client, converter, repository và service. Với test chỉ cần slice dữ liệu Elasticsearch, có thể dùng test slice tương ứng của phiên bản Spring Boot đang dùng để giảm thời gian khởi tạo.

### 4.3. Dùng JUnit container field khi không quản lý container bằng Spring

Testcontainers cũng hỗ trợ JUnit Jupiter extension:

```java
import org.junit.jupiter.api.Test;
import org.testcontainers.elasticsearch.ElasticsearchContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.utility.DockerImageName;

import static org.junit.jupiter.api.Assertions.assertTrue;

@Testcontainers
class ElasticsearchContainerTest {

    @Container
    static final ElasticsearchContainer elasticsearch =
        new ElasticsearchContainer(
            DockerImageName.parse(
                "docker.elastic.co/elasticsearch/elasticsearch:9.5.6"
            )
        );

    @Test
    void startsElasticsearch() {
        assertTrue(elasticsearch.isRunning());
    }
}
```

Container static được chia sẻ bởi các test method trong class; container không static được tạo và dừng theo từng method. Cách static thường nhanh hơn. Khi kết hợp với Spring ApplicationContext cache, hãy cân nhắc container bean như ví dụ trước để tránh context giữ connection đến container đã bị JUnit dừng.

## 5. Container đã chạy chưa và cluster đã sẵn sàng chưa?

Có ba trạng thái cần phân biệt:

1. Docker container đã được tạo và process Elasticsearch đã khởi động.
2. HTTP endpoint của Elasticsearch trả lời request.
3. Cluster đã đạt trạng thái health và các shard cần cho test đã được cấp phát.

Testcontainers Elasticsearch có wait strategy để đợi service khởi động. Việc `container.start()` hoàn tất cho biết điều kiện chờ của container đã thỏa mãn; nó không có nghĩa mọi shard đều `green` hoặc mọi index đã được tạo.

Có thể dùng Cluster Health API để đợi trạng thái tối thiểu:

```http
GET /_cluster/health?wait_for_status=yellow&timeout=30s
```

Với một node, cluster thường ở trạng thái `yellow` vì replica shard không thể được cấp phát trên chính node giữ primary. `yellow` vẫn cho phép đọc và ghi qua primary shard. Không bắt buộc đợi `green` trừ khi test chủ đích kiểm tra replica và có cấu hình nhiều node hoặc số replica bằng 0.

Nếu test cần xác nhận một index cụ thể đã có primary shard active, có thể đợi điều kiện health của index đó thay vì chỉ kiểm tra process:

```http
GET /_cluster/health/products-it?wait_for_status=yellow&wait_for_no_initializing_shards=true&timeout=30s
```

Timeout health phải hữu hạn. Nếu cluster không đạt điều kiện, để test fail với thông tin rõ ràng thay vì chờ vô hạn hoặc tiếp tục chạy với môi trường chưa sẵn sàng.

## 6. Chuẩn bị index và mapping cho test

Một integration test nên chủ động tạo index với mapping mà test muốn xác minh. Không để dynamic mapping tự tạo field ngoài ý muốn rồi vô tình khiến test vẫn pass.

Ví dụ entity:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.elasticsearch.annotations.Document;
import org.springframework.data.elasticsearch.annotations.Field;
import org.springframework.data.elasticsearch.annotations.FieldType;

@Document(indexName = "products-it", createIndex = false)
public record Product(
    @Id String id,
    @Field(type = FieldType.Text) String name,
    @Field(type = FieldType.Keyword) String category,
    @Field(type = FieldType.Boolean) boolean active
) {}
```

`createIndex = false` để test tự quyết định thời điểm tạo index. Trước mỗi test, tạo index cùng mapping:

```java
import org.springframework.data.elasticsearch.core.IndexOperations;

IndexOperations indexOperations = operations.indexOps(Product.class);
if (indexOperations.exists()) {
    indexOperations.delete();
}
indexOperations.createWithMapping();
```

`createWithMapping()` tạo index với settings và mapping được khai báo trên entity. Nếu test cần analyzer, normalizer, alias hoặc số replica riêng, khai báo settings trong entity hoặc tạo index bằng `IndexOperations` với settings/mapping tương ứng.

Với test cần xác minh mapping, hãy đọc mapping sau khi tạo và kiểm tra field type. Test search chỉ trả đúng kết quả chưa đủ để chứng minh mapping đúng nếu query vô tình không dùng field đang cần kiểm tra.

## 7. Ghi document thành công chưa có nghĩa search thấy document

Elasticsearch là hệ thống tìm kiếm near-real-time. Một write request có thể trả thành công khi document đã được index vào shard, nhưng search chưa nhìn thấy document cho đến khi shard được refresh.

Trên Elastic Stack, `index.refresh_interval` mặc định là `1s`. Trên Elastic Cloud Serverless, giá trị mặc định là `5s`. Elasticsearch tối ưu refresh cho shard không có hoạt động search; chỉ các shard có search trong khoảng thời gian gần đây mới nhận periodic refresh thông thường. Vì vậy, không nên viết test giả định rằng một lần save luôn làm document xuất hiện trong search ngay lập tức.

### 7.1. Ba giá trị của refresh

| Giá trị | Hành vi | Khi phù hợp |
|---|---|---|
| `false` hoặc bỏ qua tham số | Không thực hiện hành động refresh; thay đổi sẽ searchable sau một refresh sau đó | Mặc định cho workload thông thường |
| `wait_for` | Chờ một refresh làm thay đổi của request searchable rồi mới trả response | Khi một luồng nghiệp vụ cần read-after-write mà không muốn chủ động force refresh |
| `true` | Force refresh các shard liên quan ngay sau request | Chỉ dùng khi thật sự cần và đã cân nhắc chi phí |

`refresh=wait_for` chờ periodic refresh; nó không đồng nghĩa với việc force refresh ngay lập tức. Nếu `index.refresh_interval` được đặt `-1`, periodic refresh bị tắt thì request `wait_for` có thể chờ cho đến khi một thao tác khác refresh shard. `refresh=true` tạo segment nhỏ thường xuyên hơn và có thể làm tăng chi phí indexing, search và merge.

### 7.2. Refresh một lần sau khi chuẩn bị dữ liệu test

Đối với test cần ghi nhiều document rồi truy vấn, cách đơn giản và ổn định là ghi toàn bộ fixture, sau đó refresh index một lần:

```java
operations.save(productA);
operations.save(productB);

operations.indexOps(Product.class).refresh();

SearchHits<Product> hits = operations.search(
    Query.findAll(),
    Product.class
);
```

`IndexOperations.refresh()` là một barrier rõ ràng giữa bước chuẩn bị dữ liệu và bước assert kết quả. Không gọi refresh sau từng document nếu test đang chuẩn bị một batch lớn; refresh một lần sau batch giảm số lần force refresh.

### 7.3. Dùng RefreshPolicy.WAIT_UNTIL cho luồng read-after-write

Spring Data Elasticsearch có `RefreshPolicy` với các giá trị `NONE`, `IMMEDIATE` và `WAIT_UNTIL`. Có thể áp dụng policy cho một thao tác:

```java
import org.springframework.data.elasticsearch.core.RefreshPolicy;

Product saved = operations
    .withRefreshPolicy(RefreshPolicy.WAIT_UNTIL)
    .save(product);

SearchHits<Product> hits = operations.search(
    Query.findAll(),
    Product.class
);
```

`withRefreshPolicy()` trả về một operations instance dùng policy đó. `WAIT_UNTIL` hữu ích khi hợp đồng ứng dụng yêu cầu document searchable trước khi write call hoàn tất. Trong test, hãy chắc rằng index dùng periodic refresh; nếu test đã tắt refresh interval, hãy refresh thủ công hoặc khôi phục interval trước khi chờ.

Tránh dùng `IMMEDIATE` làm mặc định toàn cục chỉ để test pass. Nó có thể che giấu lỗi đồng bộ trong thiết kế ứng dụng và tạo hành vi refresh nặng hơn production.

## 8. Chờ eventual consistency bằng Awaitility

Khi muốn kiểm tra hành vi eventual consistency đúng như production, không force refresh trong test. Thay vào đó, polling điều kiện search cho đến khi thỏa mãn hoặc timeout.

```java
import static org.awaitility.Awaitility.await;
import static org.assertj.core.api.Assertions.assertThat;

import java.time.Duration;

@Test
void documentEventuallyBecomesSearchable() {
    Product product = new Product(
        "P-1001",
        "Wireless Headphones",
        "audio",
        true
    );

    operations.save(product);

    await()
        .alias("product becomes searchable after refresh")
        .atMost(Duration.ofSeconds(10))
        .pollInterval(Duration.ofMillis(100))
        .untilAsserted(() -> {
            SearchHits<Product> hits = operations.search(
                Query.findAll(),
                Product.class
            );

            assertThat(hits.getSearchHits())
                .extracting(SearchHit::getId)
                .contains("P-1001");
        });
}
```

Polling search cũng tạo hoạt động search trên shard, nhờ đó periodic refresh của index được kích hoạt theo cơ chế search-active. Timeout 10 giây là giới hạn của ví dụ; chọn giá trị theo refresh interval, môi trường CI và SLA của test. Khi timeout, Awaitility báo điều kiện cuối cùng không đạt thay vì để test treo.

Không dùng `Thread.sleep(1000)` để giả định refresh đã hoàn tất. Máy CI tải cao, Docker khởi động chậm hoặc refresh interval khác có thể làm test lúc pass lúc fail. Awaitility kiểm tra điều kiện thực tế nên ổn định hơn.

## 9. Viết integration test hoàn chỉnh

Ví dụ dưới đây dùng Spring Boot, container bean, `ElasticsearchOperations` và index riêng cho test class:

```java
import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.annotation.Import;
import org.springframework.data.elasticsearch.core.ElasticsearchOperations;
import org.springframework.data.elasticsearch.core.IndexOperations;
import org.springframework.data.elasticsearch.core.SearchHit;
import org.springframework.data.elasticsearch.core.SearchHits;
import org.springframework.data.elasticsearch.core.query.Query;

@SpringBootTest
@Import(ElasticsearchTestConfiguration.class)
class ProductSearchIntegrationTest {

    @Autowired
    private ElasticsearchOperations operations;

    private IndexOperations indexOperations;

    @BeforeEach
    void createIndex() {
        indexOperations = operations.indexOps(Product.class);
        if (indexOperations.exists()) {
            indexOperations.delete();
        }
        assertThat(indexOperations.createWithMapping()).isTrue();
    }

    @AfterEach
    void deleteIndex() {
        if (indexOperations != null && indexOperations.exists()) {
            indexOperations.delete();
        }
    }

    @Test
    void savesDocumentAndFindsItAfterRefresh() {
        Product product = new Product(
            "P-1001",
            "Wireless Headphones",
            "audio",
            true
        );

        Product saved = operations.save(product);
        assertThat(saved.id()).isEqualTo("P-1001");

        indexOperations.refresh();

        SearchHits<Product> hits = operations.search(
            Query.findAll(),
            Product.class
        );

        assertThat(hits.getSearchHits())
            .extracting(SearchHit::getId)
            .containsExactly("P-1001");
    }
}
```

Test này xác nhận nhiều lớp cùng lúc: Spring context kết nối được container, mapping của entity tạo được index, document được ghi, refresh làm document searchable và Spring Data deserialize kết quả thành entity. Nếu lỗi, log container và exception thường chỉ ra lớp đang gặp vấn đề.

Test dùng index `products-it` riêng và xóa index sau mỗi test. Nếu bật JUnit parallel execution, không dùng chung index này giữa các test chạy đồng thời; tạo index riêng theo test hoặc namespace duy nhất cho mỗi class.

## 10. Kiểm thử mapping và analyzer

Một integration test nên xác nhận mapping thực tế thay vì chỉ xác nhận index tồn tại.

Ví dụ test field `category` là `keyword` và `name` là `text`:

```java
import java.util.Map;

@Test
void createsExpectedMapping() {
    Map<String, Object> mapping = indexOperations.getMapping();

    assertThat(mapping.toString())
        .contains("category")
        .contains("keyword")
        .contains("name")
        .contains("text");
}
```

Đây là kiểm tra cấu trúc đơn giản. Với mapping phức tạp, deserialize JSON mapping hoặc dùng client API để xác nhận từng property và analyzer. Không chỉ kiểm tra chuỗi JSON nếu thứ tự field hoặc formatting có thể thay đổi giữa phiên bản.

Để kiểm tra analyzer, dùng Analyze API hoặc truy vấn kết quả có chủ đích. Ví dụ REST:

```http
POST /products-it/_analyze
{
  "field": "name",
  "text": "Wireless Headphones"
}
```

Kiểm tra token đầu ra để xác nhận lowercase, stemming, synonym hoặc analyzer tùy chỉnh. Test này phát hiện trường hợp mapping không áp dụng analyzer như dự kiến dù index và document vẫn tạo thành công.

## 11. Kiểm thử query và kết quả nghiệp vụ

Nên chuẩn bị fixture có giá trị phân biệt để test query không chỉ kiểm tra số lượng chung chung.

Ví dụ fixture:

| ID | Name | Category | Active |
|---|---|---|---|
| `P-1001` | Wireless Headphones | audio | true |
| `P-1002` | Studio Microphone | audio | true |
| `P-1003` | Gaming Keyboard | computer | false |

Sau khi lưu fixture và refresh một lần, test có thể kiểm tra:

```java
import java.util.List;
import org.springframework.data.elasticsearch.core.query.Criteria;
import org.springframework.data.elasticsearch.core.query.CriteriaQuery;
import org.springframework.data.elasticsearch.core.query.Query;

@Test
void filtersActiveProductsByCategory() {
    operations.save(List.of(
        new Product("P-1001", "Wireless Headphones", "audio", true),
        new Product("P-1002", "Studio Microphone", "audio", true),
        new Product("P-1003", "Gaming Keyboard", "computer", false)
    ));
    indexOperations.refresh();

    Query query = new CriteriaQuery(
        new Criteria("category").is("audio")
            .and("active").is(true)
    );

    SearchHits<Product> hits = operations.search(query, Product.class);

    assertThat(hits.getSearchHits())
        .extracting(SearchHit::getId)
        .containsExactlyInAnyOrder("P-1001", "P-1002");
}
```

Khi kiểm thử relevance score, không nên assert score tuyệt đối nếu không cần thiết vì score có thể thay đổi theo analyzer, corpus và phiên bản. Hãy kiểm tra thứ tự tương đối hoặc các ràng buộc nghiệp vụ ổn định.

## 12. Kiểm thử bulk indexing và partial failure

Bulk API có thể ghi thành công một số item trong request trong khi item khác thất bại. Một integration test có giá trị nên kiểm tra dữ liệu thực tế sau bulk, thay vì chỉ kiểm tra exception.

Một kịch bản mẫu:

1. Tạo index có `active` kiểu `boolean`.
2. Gửi một bulk gồm document hợp lệ, document có giá trị không chuyển đổi được và document hợp lệ khác.
3. Kiểm tra kết quả bulk hoặc exception item-level.
4. Refresh index một lần.
5. Search theo ID để xác nhận item nào đã được ghi.
6. Retry riêng item có lỗi tạm thời; không retry mù toàn bộ batch.

Ví dụ REST Bulk API:

```http
POST /products-it/_bulk
Content-Type: application/x-ndjson

{ "index": { "_id": "P-2001" } }
{ "name": "Wireless Headphones", "category": "audio", "active": true }
{ "index": { "_id": "P-2002" } }
{ "name": "Invalid Product", "category": "audio", "active": "not-a-boolean" }
{ "index": { "_id": "P-2003" } }
{ "name": "Studio Microphone", "category": "audio", "active": true }
```

Bulk request phải kết thúc bằng newline. Response có trường `errors` và mảng `items`; kiểm tra lỗi trên từng item để xác định kết quả. Trong test, chỉ assert document thành công đã xuất hiện sau refresh và document lỗi không được ghi theo mapping mong đợi.

Khi test import lớn, kiểm tra cả batch size, thứ tự batch, số item lỗi và khả năng resume. Không biến test tích hợp chức năng thành benchmark hiệu năng; hiệu năng cần một workload và môi trường riêng.

## 13. Kiểm thử tính nhất quán và chống trùng

Nếu ứng dụng retry write sau timeout, server có thể đã ghi document dù client chưa nhận response. Test nên sử dụng ID xác định để xác minh thao tác lặp không tạo duplicate:

```java
@Test
void retryingSameDocumentIdDoesNotCreateAnotherDocument() {
    Product product = new Product(
        "P-3001",
        "Wireless Headphones",
        "audio",
        true
    );

    operations.save(product);
    operations.save(product);
    indexOperations.refresh();

    long count = operations.count(Query.findAll(), Product.class);

    assertThat(count).isEqualTo(1L);
}
```

ID xác định giúp ghi đè cùng document thay vì tạo document mới. Tuy nhiên, nó không làm mọi loại update trở thành idempotent: update tăng counter, append array hoặc script có side effect vẫn có thể chạy nhiều lần. Viết test riêng cho semantics của update và versioning nếu ứng dụng phụ thuộc vào chúng.

## 14. Kiểm thử với Awaitility và giới hạn thời gian

Awaitility phù hợp với điều kiện eventually consistent như document trở nên searchable, alias được chuyển, background worker hoàn tất hoặc projection được cập nhật.

Một điều kiện chờ tốt cần có:

- Điều kiện kiểm tra có ý nghĩa nghiệp vụ, ví dụ ID đã xuất hiện trong search.
- Thời gian tối đa hữu hạn.
- Poll interval vừa phải, tránh tạo tải quá lớn lên Elasticsearch.
- Thông báo hoặc alias giúp xác định test đang chờ điều gì.
- Không che giấu lỗi kết nối bằng cách bắt mọi exception rồi tiếp tục polling vô hạn.

Nếu query có thể ném lỗi do mapping hoặc authentication, chỉ retry lỗi eventual consistency mà test dự kiến. Những lỗi cấu hình nên làm test fail sớm.

Ví dụ chỉ chờ đúng ID:

```java
await()
    .alias("P-1001 appears in product search")
    .atMost(Duration.ofSeconds(5))
    .pollInterval(Duration.ofMillis(100))
    .until(() -> operations.search(
            Query.findAll(), Product.class
        ).getSearchHits().stream()
        .anyMatch(hit -> "P-1001".equals(hit.getId())));
```

Không dùng polling để chờ một điều kiện không thể xảy ra, chẳng hạn index chưa được tạo hoặc query sai field. Hãy chuẩn bị mapping trước, sau đó mới chờ tính nhất quán eventual.

## 15. Reactive integration test

Với `ReactiveElasticsearchOperations`, các thao tác index và refresh trả publisher. Test phải subscribe bằng `StepVerifier` hoặc ghép chúng vào một pipeline; tạo publisher mà không subscribe sẽ không thực hiện thao tác.

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.annotation.Import;
import org.springframework.data.elasticsearch.core.ReactiveElasticsearchOperations;
import org.springframework.data.elasticsearch.core.query.Query;
import reactor.test.StepVerifier;

@SpringBootTest
@Import(ElasticsearchTestConfiguration.class)
class ReactiveProductSearchIntegrationTest {

    @Autowired
    private ReactiveElasticsearchOperations operations;

    @Test
    void savesRefreshesAndSearchesDocument() {
        Product product = new Product(
            "P-4001",
            "Wireless Headphones",
            "audio",
            true
        );

        StepVerifier.create(
            operations.save(product)
                .then(operations.indexOps(Product.class).refresh())
                .thenMany(operations.search(Query.findAll(), Product.class))
        )
            .expectNextMatches(hit -> "P-4001".equals(hit.getId()))
            .verifyComplete();
    }
}
```

Đoạn test giả định index đã được tạo trước đó trong fixture. `refresh()` trả `Mono<Void>`, do đó `.thenMany(...)` chỉ bắt đầu search sau khi refresh hoàn tất. Không gọi `block()` hoặc `subscribe()` trong test logic khi đã có thể dùng StepVerifier.

## 16. Dọn dữ liệu và cô lập test

Testcontainers cô lập process Elasticsearch, nhưng các test method trong cùng container vẫn dùng chung index nếu không chủ động tách dữ liệu.

Các chiến lược thường dùng:

| Chiến lược | Ưu điểm | Hạn chế |
|---|---|---|
| Xóa và tạo lại index trước mỗi test | Mapping và dữ liệu sạch, dễ hiểu | Tốn thời gian tạo index |
| Dùng index riêng theo test class | Giảm xung đột giữa class | Cần cleanup sau class |
| Dùng index namespace duy nhất theo test | Hỗ trợ chạy song song | Cần truyền `IndexCoordinates` động và xóa mọi index đã tạo |
| Xóa document theo query | Giữ mapping và giảm chi phí setup | Phải bảo đảm cleanup đã refresh trước test tiếp theo |

Không dùng một index chung cho các test chạy song song nếu test có thao tác delete, refresh hoặc kiểm tra tổng số document. Một test có thể xóa dữ liệu mà test khác đang đọc.

Với index dùng chung trong class, dọn index ở `@AfterEach` hoặc xóa fixture theo ID. Nếu test bị fail trước cleanup, lần chạy sau vẫn phải có bước chuẩn bị có thể phục hồi trạng thái ban đầu. Không phụ thuộc cleanup cuối cùng là con đường duy nhất để tạo trạng thái sạch.

## 17. CI và yêu cầu môi trường

Testcontainers cần một container runtime tương thích, thường là Docker Engine hoặc Docker Desktop. CI runner phải cho phép truy cập Docker daemon và tải image Elasticsearch.

Các điểm cần chuẩn bị:

- Cache Docker image theo tag cố định để giảm thời gian tải.
- Cấp đủ RAM cho JVM Elasticsearch và tránh chạy quá nhiều container nặng đồng thời.
- Đặt `ES_JAVA_OPTS` ở mức phù hợp với giới hạn bộ nhớ runner.
- Lưu log container khi test fail để phân biệt lỗi startup, TLS, authentication và query.
- Đặt timeout hợp lý cho container startup, cluster health và Awaitility.
- Không chạy Testcontainers trên profile unit test nếu môi trường developer không có Docker; tách task unit và integration.
- Chạy integration test trên CI có Docker để bảo đảm thay đổi mapping/query được xác minh trước khi merge.

Ví dụ Gradle tách task:

```kotlin
tasks.test {
    useJUnitPlatform {
        excludeTags("integration")
    }
}

tasks.register<Test>("integrationTest") {
    useJUnitPlatform {
        includeTags("integration")
    }
    shouldRunAfter(tasks.test)
}
```

Đánh dấu integration test:

```java
import org.junit.jupiter.api.Tag;

@Tag("integration")
class CatalogIntegrationTest {
}
```

Ví dụ Gradle chỉ minh họa cách tách tag; cấu hình source set, dependency và task graph theo convention của dự án. Với Maven, có thể dùng Failsafe để chạy nhóm integration test ở phase `integration-test` và `verify`.

## 18. Lỗi thường gặp

| Triệu chứng | Nguyên nhân thường gặp | Hướng xử lý |
|---|---|---|
| Docker không khởi động | CI không có Docker socket hoặc daemon chưa sẵn sàng | Kiểm tra runtime và quyền truy cập Docker |
| Container chạy nhưng Spring không kết nối | Service connection không được tạo hoặc thiếu `spring-boot-testcontainers` | Kiểm tra dependency, loại container và `@ServiceConnection` |
| SSL handshake failure | Client không tin CA của Elasticsearch container | Dùng `@Ssl` với Service Connection hoặc cấu hình trust CA đúng |
| 401 Unauthorized | Credential không được truyền hoặc sai | Dùng connection details của container; kiểm tra username/password |
| Cluster health yellow | Replica chưa thể cấp phát trên single node | Chờ yellow hoặc đặt replicas bằng 0 nếu test cần green |
| Save thành công nhưng search rỗng | Document chưa được refresh | Refresh sau fixture, dùng WAIT_UNTIL hoặc Awaitility |
| Test thỉnh thoảng fail ở CI | Dùng sleep cố định hoặc timeout quá ngắn | Chờ điều kiện thật với timeout có giới hạn |
| Mapping conflict giữa test | Dùng lại index với mapping cũ | Xóa và tạo lại index hoặc dùng index namespace mới |
| Test song song trả sai count | Dùng chung index và fixture | Cô lập index theo test hoặc tắt parallel cho class đó |
| Test class sau không kết nối | Spring context cache trỏ tới container đã bị JUnit dừng | Quản lý container bằng Spring bean hoặc điều chỉnh context lifecycle |
| Test chạy lâu bất thường | Cluster health chờ green trên single node hoặc refresh wait khi interval tắt | Chờ yellow phù hợp, khôi phục refresh interval hoặc refresh rõ ràng |
| Bulk test chỉ thấy một phần dữ liệu | Bulk item failure hoặc search chưa refresh | Kiểm tra response từng item rồi refresh trước khi assert |

## 19. Bài thực hành

Xây dựng integration test cho một catalog sản phẩm có mapping gồm `name` kiểu `text`, `category` kiểu `keyword`, `active` kiểu `boolean` và `price` kiểu `double`.

Thực hiện lần lượt:

1. Chọn Spring Data Elasticsearch và Elasticsearch server theo cùng compatibility matrix.
2. Thêm Testcontainers Elasticsearch module và Spring Boot Testcontainers.
3. Tạo container bean bằng `@ServiceConnection` và `@Ssl`.
4. Xác nhận container khởi động và cluster health đạt tối thiểu yellow.
5. Tạo index `products-it` với mapping từ entity.
6. Lưu ba sản phẩm có category và trạng thái khác nhau.
7. Refresh index một lần sau khi chuẩn bị fixture.
8. Kiểm tra `Query.findAll()` trả đúng ID.
9. Kiểm tra CriteriaQuery lọc category và active.
10. Dùng Awaitility để xác minh document eventually searchable mà không force refresh.
11. Dùng `RefreshPolicy.WAIT_UNTIL` cho một test read-after-write.
12. Gửi Bulk request có một item sai mapping và xác minh partial success.
13. Chạy test song song để phát hiện xung đột index; sửa bằng index namespace riêng.
14. Thêm một reactive test dùng StepVerifier và `ReactiveIndexOperations.refresh()`.
15. Chạy integration test trong CI có Docker và lưu log container khi fail.

**Câu hỏi tự kiểm tra**

1. Vì sao mock repository không thể xác nhận analyzer hoặc mapping Elasticsearch?
2. Testcontainers Elasticsearch module dùng Docker image nào?
3. Vì sao cần cố định tag image thay vì dùng `latest`?
4. `@ServiceConnection` giúp Spring Boot làm gì?
5. Khi nào dùng `@Ssl` cho Elasticsearch container?
6. Vì sao container running chưa chắc cluster đã đạt trạng thái cần thiết?
7. Tại sao single-node cluster thường ở trạng thái yellow?
8. Vì sao write acknowledgment không đồng nghĩa document đã searchable?
9. Khác biệt giữa `refresh=false`, `refresh=wait_for` và `refresh=true` là gì?
10. Vì sao nên refresh một lần sau khi ghi fixture thay vì sau từng document?
11. Khi nào nên dùng `RefreshPolicy.WAIT_UNTIL`?
12. Vì sao `Thread.sleep()` làm integration test dễ flaky?
13. Awaitility giúp kiểm tra eventual consistency như thế nào?
14. Vì sao cần tạo index với mapping tường minh trong test?
15. Cách cô lập index khi test chạy song song là gì?
16. Vì sao một bulk request có thể thành công một phần?
17. Làm thế nào kiểm tra trạng thái dữ liệu sau bulk item failure?
18. Vì sao container bean có thể an toàn hơn static `@Container` khi Spring cache ApplicationContext?
19. Cần kiểm tra những gì khi test fail với lỗi SSL hoặc 401?
20. Những hành vi phân tán nào cần môi trường multi-node thay vì một Elasticsearch container?

## 20. Tài liệu tham khảo

- [Testcontainers for Java — Elasticsearch Module](https://java.testcontainers.org/modules/elasticsearch/) — dependency, ElasticsearchContainer, TLS và cách kết nối.
- [Spring Boot — Testcontainers](https://docs.spring.io/spring-boot/reference/testing/testcontainers.html) — container bean, JUnit extension, `@ServiceConnection`, `@Ssl` và ElasticsearchConnectionDetails.
- [Spring Framework — `@DynamicPropertySource`](https://docs.spring.io/spring-framework/reference/testing/annotations/integration-spring/annotation-dynamicpropertysource.html) — truyền endpoint động từ container vào Spring Environment.
- [Spring Data Elasticsearch — Version Compatibility](https://docs.spring.io/spring-data/elasticsearch/reference/elasticsearch/versions.html) — ma trận Spring Data Elasticsearch, Elasticsearch và Spring Framework.
- [Spring Data Elasticsearch — `IndexOperations`](https://docs.spring.io/spring-data/elasticsearch/reference/api/java/org/springframework/data/elasticsearch/core/IndexOperations.html) — tạo, xóa, kiểm tra mapping và refresh index.
- [Spring Data Elasticsearch — `Query`](https://docs.spring.io/spring-data/elasticsearch/reference/api/java/org/springframework/data/elasticsearch/core/query/Query.html) — `Query.findAll()` và cấu hình query.
- [Spring Data Elasticsearch — `RefreshPolicy`](https://docs.spring.io/spring-data/elasticsearch/reference/api/java/org/springframework/data/elasticsearch/core/RefreshPolicy.html) — `NONE`, `IMMEDIATE` và `WAIT_UNTIL`.
- [Elasticsearch — The refresh parameter](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/refresh-parameter) — khác biệt giữa false, wait_for và true.
- [Elasticsearch — Near real-time search](https://www.elastic.co/docs/manage-data/data-store/near-real-time-search) — refresh, search visibility và refresh interval.
- [Elasticsearch — Refresh API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-indices-refresh) — refresh index và lưu ý về chi phí.
- [Awaitility — Usage](https://github.com/awaitility/awaitility/wiki/Usage) — polling condition, interval và timeout trong test Java.
