# Hoàn thiện dịch vụ tìm kiếm Java/Spring với bảo mật và quan sát

Lab này xây dựng một dịch vụ tìm kiếm sản phẩm có thể đưa vào một hệ thống thương mại điện tử nhiều tenant. Ứng dụng Spring Boot nhận request từ client, xác thực JWT, lấy tenant từ danh tính đã xác thực, kiểm tra điều kiện tìm kiếm, tạo Query DSL có giới hạn và đọc document qua Spring Data Elasticsearch. Dịch vụ index ghi dữ liệu qua write alias, còn API tìm kiếm đọc qua read alias. Micrometer và OpenTelemetry ghi nhận latency, lỗi và trace xuyên suốt request.

Kết quả cuối cùng là một luồng hoàn chỉnh: dữ liệu sản phẩm đi vào index, client gửi truy vấn, ứng dụng áp dụng tenant filter, Elasticsearch trả kết quả, API chuyển thành response an toàn và đội vận hành có thể quan sát trạng thái của dịch vụ lẫn cluster.

## 1. Mục tiêu và tiêu chí hoàn thành

Sau lab, bạn có thể:

- Thiết kế index sản phẩm với mapping rõ ràng và alias đọc/ghi.
- Tạo ứng dụng Spring Boot dùng Spring Data Elasticsearch và Elasticsearch Java API Client.
- Xây dựng API tìm kiếm có validation, giới hạn page size, allowlist sort và filter bắt buộc theo tenant.
- Xác thực người dùng bằng JWT và kết nối Elasticsearch bằng tài khoản dịch vụ có quyền tối thiểu.
- Index một document hoặc một batch dữ liệu, xử lý refresh và lỗi một phần.
- Xuất health, metrics và traces bằng Spring Boot Actuator, Micrometer và OpenTelemetry.
- Kiểm thử mapping, tenant isolation, query và tính nhất quán near-real-time bằng Testcontainers.
- Chuẩn bị quy trình triển khai, thay index bằng alias và xử lý sự cố cơ bản.

Lab được xem là hoàn thành khi các tiêu chí sau đều đạt:

| ID | Tiêu chí nghiệm thu | Bằng chứng |
|---|---|---|
| AC-01 | Index có mapping tường minh và `dynamic: strict` | Đọc mapping của `products-v1` |
| AC-02 | `products-read` và `products-write` trỏ đến index đúng | Đọc alias và kiểm tra write index |
| AC-03 | API chỉ trả document thuộc tenant trong JWT | Test tenant A không thấy document tenant B |
| AC-04 | Request sai hoặc sort không được hỗ trợ bị từ chối | Test validation trả HTTP 400 |
| AC-05 | Search hỗ trợ full-text, category, brand và khoảng giá | Integration test với fixture có kết quả xác định |
| AC-06 | Service Elasticsearch không có quyền quản trị cluster | Role chỉ có quyền trên hai alias dữ liệu |
| AC-07 | Refresh được xử lý có chủ đích | Test phân biệt write acknowledgement và search visibility |
| AC-08 | Metrics và traces có thể quan sát | `/actuator/prometheus` và trace backend nhận dữ liệu |
| AC-09 | Lỗi Elasticsearch không làm lộ chi tiết nội bộ | API trả lỗi đã chuẩn hóa |
| AC-10 | Có thể thay index version mà không đổi API | Alias cutover được mô tả và thực hành |

## 2. Bối cảnh nghiệp vụ

Một nền tảng bán hàng có nhiều cửa hàng. Mỗi cửa hàng là một tenant và chỉ được xem sản phẩm của mình. Dữ liệu sản phẩm được đồng bộ từ catalog service sang Elasticsearch để phục vụ tìm kiếm nhanh.

Document cần các trường:

| Field | Kiểu | Mục đích |
|---|---|---|
| `tenant_id` | `keyword` | Phạm vi dữ liệu của tenant |
| `name` | `text` | Tìm kiếm toàn văn tên sản phẩm |
| `description` | `text` | Tìm kiếm nội dung mô tả |
| `category` | `keyword` | Lọc theo danh mục |
| `brand` | `keyword` | Lọc theo thương hiệu |
| `price_cents` | `long` | Giá theo đơn vị xu/đồng nhỏ nhất để tránh sai số số thực |
| `active` | `boolean` | Chỉ hiển thị sản phẩm đang kinh doanh |
| `updated_at` | `date` | Sắp xếp theo thời điểm cập nhật |

API công khai:

```http
GET /api/v1/products?q=wireless%20headphones&category=audio&minPriceCents=500000&maxPriceCents=3000000&sort=relevance&size=20
Authorization: Bearer <access-token>
```

Request không có `tenant_id`. Ứng dụng lấy tenant từ claim `tenant_id` trong JWT đã được xác thực. Không cho client tự chọn tenant qua query parameter hoặc request body.

## 3. Kiến trúc tổng thể

```mermaid
flowchart LR
    Client[Web / Mobile Client] --> Gateway[API Gateway]
    Gateway --> App[Spring Boot Catalog Search]
    IdP[Identity Provider] -->|JWT| Gateway
    App --> Auth[JWT Security Context]
    Auth --> Service[Product Search Service]
    Service -->|tenant filter + validated query| ES[(Elasticsearch)]
    Indexer[Catalog Event / Import Worker] -->|bulk index| ES
    ES --> ReadAlias[products-read]
    ES --> WriteAlias[products-write]
    App --> Obs[Micrometer Observation]
    Obs --> Metrics[Prometheus]
    Obs --> Traces[OTel Collector / Trace Backend]
    App --> Logs[Structured Logs]
```

Các thành phần có trách nhiệm riêng:

| Thành phần | Trách nhiệm |
|---|---|
| API Gateway / Identity Provider | Phát hành hoặc chuyển tiếp access token đã ký |
| Spring Security | Xác minh chữ ký, issuer, audience và thời hạn JWT |
| Controller | Chuyển HTTP request thành DTO đã validate |
| Tenant resolver | Lấy tenant từ principal đã xác thực |
| Search service | Tạo query, thêm tenant filter và giới hạn kết quả |
| `ElasticsearchOperations` | Mapping object và thực hiện CRUD/search |
| Indexer | Ghi document hoặc bulk batch qua write alias |
| Elasticsearch | Lưu document, tìm kiếm, tính relevance và aggregation |
| Actuator / Micrometer | Health, metrics và observations |
| OpenTelemetry | Xuất trace sang collector/backend |

Ứng dụng chỉ cần biết alias `products-read` và `products-write`. Index vật lý có thể đổi từ `products-v1` sang `products-v2` trong một lần cutover mà không phải sửa endpoint hoặc service.

## 4. Chọn phiên bản và tạo project

Ví dụ sử dụng bộ phiên bản tương thích:

| Thành phần | Phiên bản mục tiêu |
|---|---|
| Java | 25 |
| Spring Boot | 4.1.3 |
| Spring Data Release Train | 2026.1 |
| Spring Data Elasticsearch | 6.2.x |
| Spring Framework | 7.1.x |
| Elasticsearch | 9.5.6 |
| Testcontainers | 2.0.5 |

Spring Data Release Train 2026.1 ghép Spring Data Elasticsearch 6.2.x với Elasticsearch 9.5.6 và Spring Framework 7.1.x. Spring Boot 4.1.3 thuộc dòng Boot 4.1. Hãy kiểm tra compatibility matrix khi nâng cấp; không tự thêm một phiên bản Elasticsearch Java client khác với dependency management của Spring Boot/Spring Data.

### 4.1. Cấu trúc package gợi ý

```text
catalog-search/
  src/main/java/com/example/catalogsearch/
    CatalogSearchApplication.java
    config/
      SecurityConfiguration.java
    product/
      ProductDocument.java
      ProductSearchController.java
      ProductSearchRequest.java
      ProductSearchResponse.java
      ProductSearchService.java
      ProductIndexer.java
    support/
      ApiExceptionHandler.java
  src/main/resources/
    application.yml
  src/test/java/com/example/catalogsearch/
    ProductSearchIntegrationTest.java
  docker-compose.yml
  pom.xml
```

Tách query building và HTTP binding khỏi entity giúp mapping không phụ thuộc vào API contract. `ProductDocument` mô tả document Elasticsearch; `ProductSearchRequest` mô tả tham số client; `ProductSearchResponse` mô tả dữ liệu trả về.

### 4.2. Maven dependencies

Ví dụ `pom.xml` rút gọn:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>com.example</groupId>
    <artifactId>catalog-search</artifactId>
    <version>1.0.0</version>

    <parent>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-parent</artifactId>
        <version>4.1.3</version>
        <relativePath/>
    </parent>

    <properties>
        <java.version>25</java.version>
        <testcontainers.version>2.0.5</testcontainers.version>
    </properties>

    <dependencies>
        <dependency>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-starter-webmvc</artifactId>
        </dependency>
        <dependency>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-starter-data-elasticsearch</artifactId>
        </dependency>
        <dependency>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-starter-security</artifactId>
        </dependency>
        <dependency>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-starter-oauth2-resource-server</artifactId>
        </dependency>
        <dependency>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-starter-validation</artifactId>
        </dependency>
        <dependency>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-starter-actuator</artifactId>
        </dependency>
        <dependency>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-starter-opentelemetry</artifactId>
        </dependency>
        <dependency>
            <groupId>io.micrometer</groupId>
            <artifactId>micrometer-registry-prometheus</artifactId>
        </dependency>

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
            <groupId>org.testcontainers</groupId>
            <artifactId>testcontainers-junit-jupiter</artifactId>
            <version>${testcontainers.version}</version>
            <scope>test</scope>
        </dependency>
    </dependencies>

    <build>
        <plugins>
            <plugin>
                <groupId>org.springframework.boot</groupId>
                <artifactId>spring-boot-maven-plugin</artifactId>
            </plugin>
        </plugins>
    </build>
</project>
```

Spring Boot quản lý phiên bản của Spring Data và Elasticsearch Java client. Testcontainers được khóa phiên bản riêng để CI không tự đổi module giữa các lần build.

## 5. Khởi chạy Elasticsearch local

Để tập trung vào luồng ứng dụng, profile local có thể chạy một node Elasticsearch trong Docker Compose. Ví dụ này tắt security chỉ trong môi trường phát triển trên máy cá nhân:

```yaml
services:
  elasticsearch:
    image: docker.elastic.co/elasticsearch/elasticsearch:9.5.6
    container_name: catalog-search-es
    environment:
      discovery.type: single-node
      xpack.security.enabled: "false"
      ES_JAVA_OPTS: -Xms1g -Xmx1g
    ports:
      - "9200:9200"
    volumes:
      - catalog-search-es-data:/usr/share/elasticsearch/data

volumes:
  catalog-search-es-data:
```

Khởi động:

```bash
docker compose up -d elasticsearch
```

Kiểm tra:

```http
GET http://localhost:9200/_cluster/health
```

Node đơn có thể ở trạng thái `yellow` khi replica chưa được cấp phát. Với lab này, trạng thái đó đủ để thử indexing và search. Không dùng cấu hình tắt security cho môi trường chia sẻ, staging hoặc production.

## 6. Cấu hình Spring Boot

`application.yml`:

```yaml
spring:
  application:
    name: catalog-search
  elasticsearch:
    uris: ${ES_URIS:http://localhost:9200}
    username: ${ES_USERNAME:}
    password: ${ES_PASSWORD:}
    socket-timeout: 5s
  security:
    oauth2:
      resourceserver:
        jwt:
          issuer-uri: ${OIDC_ISSUER_URI}

server:
  shutdown: graceful

management:
  endpoints:
    web:
      exposure:
        include: health,info,prometheus
  endpoint:
    health:
      probes:
        enabled: true
      show-details: never
  metrics:
    tags:
      application: catalog-search
  tracing:
    sampling:
      probability: ${TRACE_SAMPLE_PROBABILITY:0.1}
  opentelemetry:
    tracing:
      export:
        otlp:
          endpoint: ${OTEL_EXPORTER_OTLP_TRACES_ENDPOINT:http://localhost:4318/v1/traces}

logging:
  level:
    root: INFO
    org.springframework.data.elasticsearch: INFO
```

Spring Boot tự cấu hình `ElasticsearchClient`, `ElasticsearchOperations` và repository infrastructure từ `spring.elasticsearch.*`. Với production, đặt `ES_URIS` là HTTPS endpoint, cung cấp credential từ secret manager và cấu hình trust CA của Elasticsearch trong JVM hoặc SSL client configuration. Không tắt certificate verification để xử lý lỗi TLS.

`OIDC_ISSUER_URI` phải trỏ tới issuer thực tế. JWT resource server kiểm tra issuer và chữ ký theo metadata/JWK của issuer. Trong production, cấu hình thêm audience validation theo hợp đồng token của hệ thống identity provider.

## 7. Tạo index, mapping và alias

Không để ứng dụng tự tạo mapping tùy ý khi nhận document đầu tiên. Tạo index bằng migration hoặc deployment job có kiểm soát.

Request tạo index `products-v1`:

```http
PUT /products-v1
{
  "settings": {
    "number_of_shards": 1,
    "number_of_replicas": 0,
    "analysis": {
      "normalizer": {
        "folded_keyword": {
          "type": "custom",
          "filter": ["lowercase", "asciifolding"]
        }
      }
    }
  },
  "mappings": {
    "dynamic": "strict",
    "properties": {
      "tenant_id": { "type": "keyword" },
      "name": {
        "type": "text",
        "fields": {
          "keyword": {
            "type": "keyword",
            "normalizer": "folded_keyword"
          }
        }
      },
      "description": { "type": "text" },
      "category": { "type": "keyword" },
      "brand": { "type": "keyword" },
      "price_cents": { "type": "long" },
      "active": { "type": "boolean" },
      "updated_at": { "type": "date" }
    }
  },
  "aliases": {
    "products-read": {},
    "products-write": {
      "is_write_index": true
    }
  }
}
```

Trong local lab, `number_of_replicas: 0` tránh cảnh báo replica không được cấp phát trên node đơn. Production phải chọn replica theo số node, yêu cầu availability và topology thực tế.

`dynamic: strict` khiến document có field chưa khai báo bị từ chối. Điều này giúp phát hiện schema drift từ upstream thay vì âm thầm tạo mapping mới. Trường `name.keyword` dùng normalizer để hỗ trợ sort hoặc exact match không phân biệt hoa thường và dấu trong trường hợp phù hợp.

Kiểm tra index và alias:

```http
GET /products-v1/_mapping
GET /_alias/products-read
GET /_alias/products-write
```

Read alias chỉ phục vụ query. Write alias có `is_write_index: true`, vì vậy indexer có thể ghi qua alias mà không cần biết tên index vật lý.

## 8. Entity và document model

Tạo `ProductDocument.java`:

```java
import java.time.Instant;

import org.springframework.data.annotation.Id;
import org.springframework.data.elasticsearch.annotations.Document;
import org.springframework.data.elasticsearch.annotations.Field;
import org.springframework.data.elasticsearch.annotations.FieldType;

@Document(indexName = "products-read", createIndex = false)
public record ProductDocument(
    @Id
    String id,

    @Field(name = "tenant_id", type = FieldType.Keyword)
    String tenantId,

    @Field(type = FieldType.Text)
    String name,

    @Field(type = FieldType.Text)
    String description,

    @Field(type = FieldType.Keyword)
    String category,

    @Field(type = FieldType.Keyword)
    String brand,

    @Field(name = "price_cents", type = FieldType.Long)
    long priceCents,

    @Field(type = FieldType.Boolean)
    boolean active,

    @Field(name = "updated_at", type = FieldType.Date)
    Instant updatedAt
) {}
```

`@Document` gắn entity với read alias để thao tác đọc mặc định. Khi ghi, indexer truyền write alias tường minh. Mapping vật lý đã được tạo bởi deployment job; `createIndex = false` ngăn Spring Data tự tạo index ngoài quy trình.

Trường `priceCents` dùng `long` thay vì `double` để tránh sai số biểu diễn số thực khi lưu giá tiền. API có thể chuyển đổi từ đơn vị tiền hiển thị sang đơn vị nhỏ nhất trước khi tạo document.

## 9. DTO và kiểm tra input

Tạo `ProductSearchRequest.java`:

```java
import jakarta.validation.constraints.Max;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.Pattern;
import jakarta.validation.constraints.Size;

public record ProductSearchRequest(
    @Size(max = 100)
    String q,

    @Pattern(regexp = "[a-z0-9-]{1,40}")
    String category,

    @Pattern(regexp = "[a-z0-9-]{1,40}")
    String brand,

    @Min(0)
    Long minPriceCents,

    @Min(0)
    Long maxPriceCents,

    @Min(1)
    @Max(50)
    Integer size,

    @Pattern(regexp = "relevance|newest|price_asc|price_desc")
    String sort
) {}
```

Các giới hạn ngăn query text quá dài, page size quá lớn và sort field tùy ý. `@Pattern` cho phép `null`, vì vậy category, brand và sort có thể được bỏ qua. Giá trị mặc định sẽ được áp dụng trong service.

Kiểm tra khoảng giá trong service:

```java
private void validatePriceRange(ProductSearchRequest request) {
    if (request.minPriceCents() != null
            && request.maxPriceCents() != null
            && request.minPriceCents() > request.maxPriceCents()) {
        throw new IllegalArgumentException(
            "minPriceCents must be less than or equal to maxPriceCents"
        );
    }
}
```

Không nhận raw Query DSL, tên field, tên index hoặc script từ client. API chỉ nhận DTO có trường cho phép; server quyết định query structure và index alias.

## 10. Tạo query có tenant filter bắt buộc

Đây là ranh giới quan trọng nhất của dịch vụ nhiều tenant. `tenant_id` luôn được thêm vào `filter` từ principal đã xác thực. Mọi filter nghiệp vụ khác đều được bổ sung sau đó.

Tạo `ProductSearchResponse.java`:

```java
import java.util.List;

public record ProductSearchResponse(
    List<ProductSearchItem> items,
    long totalHits
) {
    public record ProductSearchItem(
        String id,
        String name,
        String category,
        String brand,
        long priceCents,
        Double score
    ) {}
}
```

Tạo `ProductSearchService.java`:

```java
import java.util.List;

import co.elastic.clients.elasticsearch._types.query_dsl.BoolQuery;
import co.elastic.clients.elasticsearch._types.query_dsl.Query;

import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;

import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Sort;
import org.springframework.data.elasticsearch.client.elc.NativeQuery;
import org.springframework.data.elasticsearch.core.ElasticsearchOperations;
import org.springframework.data.elasticsearch.core.SearchHit;
import org.springframework.data.elasticsearch.core.SearchHits;
import org.springframework.data.elasticsearch.core.mapping.IndexCoordinates;
import org.springframework.stereotype.Service;
import org.springframework.util.StringUtils;

@Service
public class ProductSearchService {

    private static final IndexCoordinates READ_INDEX =
        IndexCoordinates.of("products-read");

    private final ElasticsearchOperations operations;
    private final ObservationRegistry observationRegistry;

    public ProductSearchService(
            ElasticsearchOperations operations,
            ObservationRegistry observationRegistry) {
        this.operations = operations;
        this.observationRegistry = observationRegistry;
    }

    public ProductSearchResponse search(
            String tenantId,
            ProductSearchRequest request) {

        if (!StringUtils.hasText(tenantId)) {
            throw new IllegalArgumentException("Authenticated tenant is required");
        }
        validatePriceRange(request);

        String mode = StringUtils.hasText(request.q()) ? "text" : "filter";

        return Observation.createNotStarted("catalog.search", observationRegistry)
            .lowCardinalityKeyValue("search.mode", mode)
            .observe(() -> executeSearch(tenantId, request));
    }

    private ProductSearchResponse executeSearch(
            String tenantId,
            ProductSearchRequest request) {

        BoolQuery.Builder bool = new BoolQuery.Builder()
            .filter(Query.of(q -> q.term(t -> t
                .field("tenant_id")
                .value(tenantId)
            )))
            .filter(Query.of(q -> q.term(t -> t
                .field("active")
                .value(true)
            )));

        if (StringUtils.hasText(request.q())) {
            bool.must(Query.of(q -> q.multiMatch(m -> m
                .fields("name", "description")
                .query(request.q().trim())
            )));
        }

        if (StringUtils.hasText(request.category())) {
            bool.filter(Query.of(q -> q.term(t -> t
                .field("category")
                .value(request.category())
            )));
        }

        if (StringUtils.hasText(request.brand())) {
            bool.filter(Query.of(q -> q.term(t -> t
                .field("brand")
                .value(request.brand())
            )));
        }

        if (request.minPriceCents() != null || request.maxPriceCents() != null) {
            bool.filter(Query.of(q -> q.range(r -> r.number(n -> {
                n.field("price_cents");
                if (request.minPriceCents() != null) {
                    n.gte(request.minPriceCents().doubleValue());
                }
                if (request.maxPriceCents() != null) {
                    n.lte(request.maxPriceCents().doubleValue());
                }
                return n;
            }))));
        }

        Query elasticQuery = Query.of(q -> q.bool(bool.build()));
        int size = request.size() == null ? 20 : request.size();

        NativeQuery query = NativeQuery.builder()
            .withQuery(elasticQuery)
            .withPageable(PageRequest.of(0, size, resolveSort(request.sort())))
            .build();

        SearchHits<ProductDocument> hits = operations.search(
            query,
            ProductDocument.class,
            READ_INDEX
        );

        List<ProductSearchResponse.ProductSearchItem> items = hits.getSearchHits()
            .stream()
            .map(this::toItem)
            .toList();

        return new ProductSearchResponse(items, hits.getTotalHits());
    }

    private Sort resolveSort(String requestedSort) {
        String sort = requestedSort == null ? "relevance" : requestedSort;
        return switch (sort) {
            case "newest" -> Sort.by(
                Sort.Order.desc("updatedAt")
            );
            case "price_asc" -> Sort.by(
                Sort.Order.asc("priceCents")
            );
            case "price_desc" -> Sort.by(
                Sort.Order.desc("priceCents")
            );
            default -> Sort.by(
                Sort.Order.desc("_score"),
                Sort.Order.desc("updatedAt")
            );
        };
    }

    private ProductSearchResponse.ProductSearchItem toItem(
            SearchHit<ProductDocument> hit) {
        ProductDocument product = hit.getContent();
        return new ProductSearchResponse.ProductSearchItem(
            hit.getId(),
            product.name(),
            product.category(),
            product.brand(),
            product.priceCents(),
            (double) hit.getScore()
        );
    }

    private void validatePriceRange(ProductSearchRequest request) {
        if (request.minPriceCents() != null
                && request.maxPriceCents() != null
                && request.minPriceCents() > request.maxPriceCents()) {
            throw new IllegalArgumentException(
                "minPriceCents must be less than or equal to maxPriceCents"
            );
        }
    }
}
```

Query dùng `must` cho full-text relevance và `filter` cho tenant, trạng thái, category, brand và giá. Filter không tham gia tính score. Sort được chọn từ một allowlist cố định; client không thể yêu cầu sort theo field nội bộ hoặc field chưa được index.

Ví dụ trên cố ý chỉ trả trang đầu tiên. Khi cần phân trang sâu, hãy bổ sung `search_after` với sort ổn định và Point in Time; không tăng `from`/`size` vô hạn. Page size vẫn có giới hạn tối đa.

Khi bật deep pagination, bổ sung một field `sort_key` kiểu `keyword` có giá trị duy nhất và sort theo field đó làm tie-breaker. Không dựa vào `_id` làm sort field mặc định; Elasticsearch không bật doc values cho `_id` để phục vụ sort thông thường.

## 11. Lấy tenant từ JWT và bảo vệ endpoint

Tạo `ProductSearchController.java`:

```java
import org.springframework.security.access.AccessDeniedException;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.ModelAttribute;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

import jakarta.validation.Valid;

@RestController
@RequestMapping("/api/v1/products")
public class ProductSearchController {

    private final ProductSearchService searchService;

    public ProductSearchController(ProductSearchService searchService) {
        this.searchService = searchService;
    }

    @GetMapping
    public ProductSearchResponse search(
            @AuthenticationPrincipal Jwt jwt,
            @Valid @ModelAttribute ProductSearchRequest request) {

        String tenantId = jwt.getClaimAsString("tenant_id");
        if (tenantId == null || tenantId.isBlank()) {
            throw new AccessDeniedException("Authenticated token has no tenant scope");
        }

        return searchService.search(tenantId, request);
    }
}
```

Nếu token thiếu `tenant_id`, request bị từ chối. Không thay claim thiếu bằng tenant mặc định, không lấy tenant từ header do client tự gửi và không cho phép request body ghi đè tenant.

Tạo `SecurityConfiguration.java`:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
public class SecurityConfiguration {

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http) throws Exception {
        return http
            .authorizeHttpRequests(authorize -> authorize
                .requestMatchers("/actuator/health", "/actuator/health/**").permitAll()
                .requestMatchers("/actuator/**").hasAuthority("SCOPE_observability")
                .anyRequest().authenticated()
            )
            .oauth2ResourceServer(oauth2 -> oauth2.jwt(Customizer.withDefaults()))
            .build();
    }
}
```

Trong production, giới hạn endpoint Actuator theo network policy và role vận hành. Liveness/readiness probe có thể được phép truy cập từ orchestrator; Prometheus endpoint và thông tin quản trị cần quyền riêng.

### 11.1. Elasticsearch service role

Người dùng ứng dụng và tài khoản Elasticsearch là hai danh tính khác nhau. JWT xác định người dùng cuối và tenant. Service credential chỉ xác định quyền của ứng dụng khi gọi Elasticsearch.

Tạo role chỉ có quyền trên alias dữ liệu:

```http
PUT /_security/role/catalog-search-runtime
{
  "cluster": [],
  "indices": [
    {
      "names": ["products-read"],
      "privileges": ["read", "view_index_metadata"]
    },
    {
      "names": ["products-write"],
      "privileges": ["write"]
    }
  ]
}
```

Tạo service user:

```http
POST /_security/user/catalog-search-runtime
{
  "password": "<secret-from-secret-manager>",
  "roles": ["catalog-search-runtime"],
  "full_name": "Catalog search runtime"
}
```

Ứng dụng sử dụng credential này qua `ES_USERNAME` và `ES_PASSWORD`. Credential được lưu trong secret manager, có quy trình rotate và không ghi vào source control hoặc log.

Role trên không có cluster privilege để tạo index, sửa mapping, xóa cluster setting hoặc quản trị user. Các thao tác tạo index và alias thuộc deployment job có credential riêng. Nếu API chỉ đọc, tách role read-only và credential indexer riêng để giảm quyền của runtime search service.

### 11.2. Tenant isolation và defense in depth

Tenant filter trong ứng dụng phải luôn được tạo từ principal. Kiểm thử bắt buộc gồm ít nhất hai tenant và xác nhận tenant A không thể đọc document tenant B.

Nếu yêu cầu cô lập tenant cần được cưỡng chế thêm ở Elasticsearch, có thể thiết kế Document-Level Security (DLS) với principal hoặc API key có query giới hạn tenant, hoặc tách index theo tenant. DLS gắn với danh tính Elasticsearch được xác thực; JWT của người dùng cuối không tự động được chuyển thành DLS context khi toàn bộ request dùng chung một service credential. Cần thiết kế ánh xạ danh tính rõ ràng trước khi dựa vào DLS.

## 12. Index dữ liệu và bulk import

Tạo `ProductIndexer.java`:

```java
import org.springframework.data.elasticsearch.core.ElasticsearchOperations;
import org.springframework.data.elasticsearch.core.mapping.IndexCoordinates;
import org.springframework.stereotype.Service;

@Service
public class ProductIndexer {

    private static final IndexCoordinates WRITE_INDEX =
        IndexCoordinates.of("products-write");

    private final ElasticsearchOperations operations;

    public ProductIndexer(ElasticsearchOperations operations) {
        this.operations = operations;
    }

    public ProductDocument index(ProductDocument document) {
        if (document.tenantId() == null || document.tenantId().isBlank()) {
            throw new IllegalArgumentException("tenantId is required for indexing");
        }
        return operations.save(document, WRITE_INDEX);
    }
}
```

`tenantId` khi index phải đến từ catalog event hoặc nguồn dữ liệu đã được xác thực. Không lấy tenant từ tham số không tin cậy của endpoint công khai. ID document nên ổn định theo khóa sản phẩm trong tenant, ví dụ `tenantId:productId`, hoặc dùng một ID duy nhất đã được source of truth cấp.

Với batch import, dùng Bulk API thay vì gửi từng request riêng lẻ. Ví dụ REST Bulk NDJSON:

```http
POST /products-write/_bulk
Content-Type: application/x-ndjson

{ "index": { "_id": "tenant-a:P-1001" } }
{ "tenant_id": "tenant-a", "name": "Wireless Headphones", "description": "Bluetooth noise cancelling", "category": "audio", "brand": "acme", "price_cents": 1290000, "active": true, "updated_at": "2026-11-29T08:00:00Z" }
{ "index": { "_id": "tenant-b:P-2001" } }
{ "tenant_id": "tenant-b", "name": "Studio Microphone", "description": "USB condenser microphone", "category": "audio", "brand": "soundlab", "price_cents": 890000, "active": true, "updated_at": "2026-11-29T08:10:00Z" }
```

Bulk request dùng newline-delimited JSON và phải kết thúc bằng newline. Response có `errors` và kết quả riêng cho từng item. HTTP 200 không có nghĩa mọi item đều thành công; hãy kiểm tra từng item và lưu lại ID lỗi để retry hoặc điều tra.

ID ổn định giúp thao tác index có thể chạy lại mà không tạo document trùng. Tuy nhiên, update bằng script tăng counter hoặc append dữ liệu vẫn có thể không idempotent. Với import bất đồng bộ, lưu checkpoint và chỉ retry item phù hợp.

Sau khi seed fixture cho lab, refresh một lần:

```http
POST /products-v1/_refresh
```

Trong production, không force refresh sau mỗi document. Dùng refresh interval mặc định hoặc `refresh=wait_for` tại đúng ranh giới nghiệp vụ cần read-after-write. Refresh tạo segment searchable nhưng làm tăng chi phí indexing và merge nếu gọi quá thường xuyên.

## 13. Gọi API tìm kiếm

Ví dụ request:

```bash
curl -G 'http://localhost:8080/api/v1/products' \
  -H 'Authorization: Bearer <access-token>' \
  --data-urlencode 'q=wireless headphones' \
  --data-urlencode 'category=audio' \
  --data-urlencode 'minPriceCents=500000' \
  --data-urlencode 'maxPriceCents=2000000' \
  --data-urlencode 'sort=relevance' \
  --data-urlencode 'size=20'
```

Ví dụ response:

```json
{
  "items": [
    {
      "id": "tenant-a:P-1001",
      "name": "Wireless Headphones",
      "category": "audio",
      "brand": "acme",
      "priceCents": 1290000,
      "score": 4.82
    }
  ],
  "totalHits": 1
}
```

Response không trả `tenant_id`, thông tin credential, raw Elasticsearch response hoặc query DSL nội bộ. Nếu cần hiển thị giá theo đơn vị tiền, chuyển `priceCents` sang định dạng tiền ở tầng API/presentation.

## 14. Chuẩn hóa lỗi API

Không trả nguyên văn exception Elasticsearch cho client. Lỗi mapping, shard, index hoặc transport có thể chứa thông tin nội bộ và không phải hợp đồng HTTP.

```java
import org.springframework.dao.DataAccessException;
import org.springframework.http.HttpStatus;
import org.springframework.http.ProblemDetail;
import org.springframework.http.ResponseEntity;
import org.springframework.security.access.AccessDeniedException;
import org.springframework.web.bind.MethodArgumentNotValidException;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;

@RestControllerAdvice
public class ApiExceptionHandler {

    @ExceptionHandler(AccessDeniedException.class)
    ResponseEntity<ProblemDetail> forbidden() {
        ProblemDetail problem = ProblemDetail.forStatusAndDetail(
            HttpStatus.FORBIDDEN,
            "The authenticated identity is not allowed to access this resource"
        );
        return ResponseEntity.status(HttpStatus.FORBIDDEN).body(problem);
    }

    @ExceptionHandler({IllegalArgumentException.class, MethodArgumentNotValidException.class})
    ResponseEntity<ProblemDetail> badRequest(Exception exception) {
        ProblemDetail problem = ProblemDetail.forStatusAndDetail(
            HttpStatus.BAD_REQUEST,
            "The search request is invalid"
        );
        return ResponseEntity.badRequest().body(problem);
    }

    @ExceptionHandler(DataAccessException.class)
    ResponseEntity<ProblemDetail> searchUnavailable() {
        ProblemDetail problem = ProblemDetail.forStatusAndDetail(
            HttpStatus.SERVICE_UNAVAILABLE,
            "Search is temporarily unavailable"
        );
        return ResponseEntity.status(HttpStatus.SERVICE_UNAVAILABLE).body(problem);
    }
}
```

Trong ứng dụng thực tế, ghi exception cùng trace ID ở server log và phân loại lỗi theo nguyên nhân. Không chuyển lỗi mapping hoặc authorization thành retry vô hạn. Với 429 hoặc lỗi mạng tạm thời, retry có giới hạn và backoff ở tầng phù hợp; với lỗi validation, query sai hoặc 401/403, trả lỗi ngay.

## 15. Quan sát bằng metrics, traces và logs

Một dịch vụ tìm kiếm cần quan sát cả hành vi API lẫn trạng thái Elasticsearch. Ba tín hiệu bổ trợ cho nhau:

| Tín hiệu | Câu hỏi cần trả lời | Ví dụ |
|---|---|---|
| Metrics | Vấn đề xảy ra bao nhiêu lần và kéo dài bao lâu? | QPS, p95 latency, timeout, 429, error rate |
| Traces | Request chậm ở bước nào? | Gateway → controller → search service → Elasticsearch client |
| Logs | Điều gì đã xảy ra trong một request cụ thể? | trace ID, operation, index alias, error category |

Spring Boot dùng Micrometer Observation để kết hợp metrics và traces. Observation `catalog.search` trong service đã ghi nhận loại query ở low-cardinality tag. Không thêm `tenant_id`, product ID, raw query text, token hoặc API key làm metric tag; các giá trị có cardinality cao làm nổ số time series và có thể lộ dữ liệu.

### 15.1. Prometheus metrics

Đã thêm `micrometer-registry-prometheus` và expose endpoint:

```http
GET /actuator/prometheus
```

Prometheus scrape config tối thiểu:

```yaml
scrape_configs:
  - job_name: catalog-search
    metrics_path: /actuator/prometheus
    static_configs:
      - targets: ["catalog-search:8080"]
```

Theo dõi các metric nhóm:

- `http.server.requests`: request count, status và latency.
- JVM heap, GC pause, thread count và process CPU.
- Connection pool và HTTP client request latency.
- Observation của `catalog.search`: thời gian xử lý và outcome.
- Elasticsearch: search/indexing latency, indexing pressure, thread pool queue/rejections, circuit breaker, shard failures và cluster health.

Tên metric xuất ra Prometheus có thể được chuẩn hóa theo registry. Dùng endpoint `/actuator/metrics` để khám phá meter name trong ứng dụng trước khi viết dashboard.

### 15.2. OpenTelemetry tracing

`spring-boot-starter-opentelemetry` cùng cấu hình OTLP cho phép xuất trace sang collector. Chọn sampling probability phù hợp với lưu lượng; production thường không cần lấy mẫu 100% request thành công.

Trace hữu ích nên cho biết:

1. Request vào gateway và thời gian xác thực JWT.
2. Controller nhận và validate query.
3. Search service xây query và thêm tenant filter.
4. Elasticsearch client thực hiện request.
5. Kết quả được map thành response và trả về client.

Spring Data hoặc HTTP client có thể đã tạo observation. Tránh thêm annotation hoặc instrumentation trùng lên cùng một method nếu sẽ tạo hai span/metric giống nhau. Dùng một observation nghiệp vụ ở ranh giới search service và giữ instrumentation framework cho HTTP/client.

### 15.3. Logs và correlation

Log có thể ghi:

```text
event=catalog.search.completed trace_id=... span_id=... query_mode=text result_count=12 duration_ms=42 outcome=success
```

Không log access token, password, API key, raw request body hoặc dữ liệu tenant nhạy cảm. Nếu cần đối chiếu tenant, dùng identifier đã được kiểm soát trong log access riêng hoặc hash có chính sách rõ ràng; không đưa tenant ID vào metric label.

## 16. Health check và runbook

Actuator health endpoint:

```http
GET /actuator/health
GET /actuator/health/readiness
GET /actuator/health/liveness
```

Readiness phản ánh ứng dụng có thể nhận traffic. Liveness phản ánh process còn sống. Không biến lỗi Elasticsearch tạm thời thành liveness failure khiến orchestrator restart hàng loạt instance. Nếu search dependency không sẵn sàng, readiness có thể chuyển trạng thái theo chính sách phục vụ của hệ thống; liveness vẫn nên phản ánh sức khỏe process.

Khi API chậm hoặc lỗi, kiểm tra theo thứ tự:

1. HTTP error rate và p95/p99 của `/api/v1/products`.
2. Trace để xác định thời gian nằm ở JWT validation, application logic hay Elasticsearch call.
3. Elasticsearch cluster health và trạng thái shard.
4. Node CPU, JVM heap, GC, disk watermark và indexing/search thread pool.
5. Search rejection, 429, circuit breaker và query latency.
6. Mapping/alias hiện tại, shard failure và refresh backlog nếu có.
7. Kiểm tra query shape, page size, sort và aggregation có bị mở rộng ngoài dự kiến không.

REST API kiểm tra cluster và node:

```http
GET /_cluster/health
GET /_cat/nodes?v
GET /_cat/indices/products-*?v
GET /_nodes/stats/jvm,process,fs,thread_pool,breaker
GET /products-read/_stats/search,indexing,refresh,merge
```

Các endpoint quản trị này cần quyền vận hành riêng; không expose chúng qua public application API.

## 17. Kiểm thử tích hợp và tenant isolation

Dùng Testcontainers để test trên Elasticsearch thật. Với Elasticsearch 8+, container bật security và HTTPS theo mặc định. Spring Boot hỗ trợ `@ServiceConnection` và `@Ssl` để tạo connection details và cấu hình trust certificate cho client test.

Ví dụ skeleton integration test:

```java
import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.springframework.boot.testcontainers.service.connection.Ssl;
import org.springframework.data.elasticsearch.core.ElasticsearchOperations;
import org.springframework.data.elasticsearch.core.mapping.IndexCoordinates;
import org.testcontainers.elasticsearch.ElasticsearchContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.utility.DockerImageName;

@SpringBootTest
@Testcontainers
class ProductSearchIntegrationTest {

    @Container
    @ServiceConnection
    @Ssl
    static final ElasticsearchContainer elasticsearch =
        new ElasticsearchContainer(DockerImageName.parse(
            "docker.elastic.co/elasticsearch/elasticsearch:9.5.6"
        ));

    @Autowired
    ElasticsearchOperations operations;

    @Autowired
    ProductSearchService searchService;

    @Test
    void searchAlwaysRestrictsResultsToAuthenticatedTenant() {
        // Arrange: create the test index and aliases with the lab mapping.
        operations.save(product("tenant-a:P-1", "tenant-a", "Headphones"),
            IndexCoordinates.of("products-write"));
        operations.save(product("tenant-b:P-2", "tenant-b", "Headphones"),
            IndexCoordinates.of("products-write"));
        operations.indexOps(IndexCoordinates.of("products-v1")).refresh();

        // Act: tenant is passed from a verified test principal.
        ProductSearchResponse response = searchService.search(
            "tenant-a",
            new ProductSearchRequest("Headphones", null, null,
                null, null, 20, "relevance")
        );

        // Assert: the other tenant's document never appears.
        assertThat(response.items())
            .extracting(ProductSearchResponse.ProductSearchItem::id)
            .containsExactly("tenant-a:P-1");
    }

    private ProductDocument product(
            String id, String tenantId, String name) {
        return new ProductDocument(
            id, tenantId, name, "Test product", "audio", "acme",
            1290000L, true, java.time.Instant.parse("2026-11-29T08:00:00Z")
        );
    }
}
```

Đây là skeleton tập trung vào tenant isolation. Test fixture cần tạo `products-v1` với mapping và aliases trước khi gọi `save`. Khi Spring TestContext cache được sử dụng ở nhiều class, quản lý container lifecycle nhất quán; tránh để một static JUnit container bị dừng trong khi ApplicationContext còn được cache và tái sử dụng.

### 17.1. Các test bắt buộc khác

| Test | Cách kiểm tra |
|---|---|
| Mapping | Đọc mapping và xác nhận field type, normalizer và `dynamic: strict` |
| Full-text | Seed tên/mô tả có token phân biệt và kiểm tra ID trả về |
| Filter | Kiểm tra category, brand, active và khoảng giá biên |
| Sort allowlist | Sort hợp lệ được chấp nhận; giá trị khác trả HTTP 400 |
| Page size | `size=51` bị từ chối; giá trị bỏ trống dùng default |
| Tenant isolation | Token tenant A không thấy document tenant B |
| Missing tenant claim | Request bị từ chối, không chạy query rộng |
| Refresh | Write có thể thành công trước khi search thấy document; refresh làm test nhìn thấy dữ liệu |
| Bulk partial failure | Kiểm tra item thành công và item lỗi riêng biệt |
| Dependency outage | API trả lỗi đã chuẩn hóa và ghi trace/log tương ứng |

## 18. Triển khai và thay index version

Khi mapping cần thay đổi không tương thích, tạo index mới thay vì cố sửa kiểu field đã tồn tại.

Quy trình cutover:

1. Tạo `products-v2` với mapping/settings mới.
2. Reindex hoặc phát lại dữ liệu từ source of truth vào v2.
3. So sánh document count, sample ID, tenant distribution và kết quả query quan trọng.
4. Chạy integration/smoke test trên v2.
5. Chuyển `products-read` và `products-write` sang v2 bằng một `_aliases` request.
6. Theo dõi latency, error rate và kết quả tìm kiếm sau cutover.
7. Giữ v1 trong khoảng rollback đã định trước rồi mới xóa theo retention policy.

Ví dụ alias cutover:

```http
POST /_aliases
{
  "actions": [
    { "remove": { "index": "products-v1", "alias": "products-read" } },
    { "remove": { "index": "products-v1", "alias": "products-write" } },
    { "add": { "index": "products-v2", "alias": "products-read" } },
    { "add": { "index": "products-v2", "alias": "products-write", "is_write_index": true } }
  ]
}
```

Alias update là một thao tác cluster-state nguyên tử đối với nhóm action trong request. Nếu đang ingest trong thời điểm cutover, hãy dừng hoặc đồng bộ producer/checkpoint để tránh event đến sai index. Với hệ thống có yêu cầu zero-downtime cao, cần chiến lược dual-write hoặc replay event rõ ràng và cơ chế đối soát trước khi chuyển alias.

## 19. Tối ưu và giới hạn production

Không tăng tài nguyên cluster để bù cho query không được kiểm soát. Bắt đầu bằng giới hạn API và đo workload:

- Giới hạn query text, số filter và page size.
- Chỉ cho phép sort theo field đã index và có doc values phù hợp.
- Dùng `filter` cho điều kiện chính xác, `must` cho full-text cần score.
- Tránh wildcard/prefix ở đầu chuỗi và regexp rộng nếu không có yêu cầu rõ ràng.
- Dùng `search_after` + PIT cho phân trang sâu hoặc export lớn.
- Giới hạn aggregation bucket và kích thước response.
- Dùng bulk batch có giới hạn theo số operation và byte; theo dõi item failure.
- Đặt connect/socket timeout, request deadline và concurrency limit ở ứng dụng.
- Retry 429 hoặc lỗi mạng tạm thời với exponential backoff và jitter; không retry lỗi mapping/authentication.
- Theo dõi shard count, heap, disk, indexing pressure, circuit breaker và thread pool rejection.

Không đưa `tenant_id`, raw query, product ID hoặc access token thành metric label. Dùng low-cardinality tags như `search.mode`, `outcome` và `sort.type`.

## 20. Kịch bản sự cố và cách xử lý

| Triệu chứng | Kiểm tra | Hành động |
|---|---|---|
| API trả 401 | Issuer, chữ ký, exp, audience và JWK availability | Sửa cấu hình identity provider; không bỏ xác thực để workaround |
| API trả 403 | Scope/authority và tenant claim | Xác minh quyền của principal; không cho client truyền tenant khác |
| Elasticsearch trả 401/403 | Service username/password và index privileges | Rotate secret hoặc cập nhật role tối thiểu |
| Search trả rỗng ngay sau index | Refresh visibility và alias đích | Kiểm tra write alias, refresh interval và fixture |
| Mapping exception | Field type, `dynamic: strict`, payload upstream | Sửa contract hoặc mapping migration; không mở dynamic mapping tùy tiện |
| 429/rejection | Thread pool, indexing pressure, concurrency | Giảm tốc độ producer, giới hạn concurrency, backoff |
| p95 tăng | Trace, query shape, shard count, node stats | Xác định thời gian tại app hay Elasticsearch rồi tối ưu đúng tầng |
| Cluster yellow | Replica allocation và số node | Kiểm tra allocation; yellow trên node đơn có thể là dự kiến |
| Cluster red | Primary shard unassigned | Kiểm tra allocation explain, disk và node failure; ưu tiên phục hồi shard |
| Trace không xuất hiện | OTLP endpoint, collector, sampling và exporter logs | Kiểm tra cấu hình exporter và context propagation |
| Prometheus không scrape được | Endpoint exposure, network và security rule | Mở endpoint đúng network và cấp quyền monitoring |

## 21. Bài thực hành tổng hợp

Hoàn thiện dịch vụ catalog search bằng các nhiệm vụ sau:

1. Tạo project Spring Boot theo dependency ở mục 4.
2. Khởi chạy Elasticsearch local và kiểm tra cluster health.
3. Tạo `products-v1`, mapping `dynamic: strict` và hai alias.
4. Index ít nhất sáu sản phẩm thuộc hai tenant bằng Bulk API.
5. Tạo service role chỉ có quyền đọc `products-read` và ghi `products-write`.
6. Cấu hình JWT resource server và claim `tenant_id`.
7. Implement controller, DTO validation và tenant resolver.
8. Implement full-text query, category/brand/price filter và sort allowlist.
9. Kiểm tra tenant A không thể tìm thấy document tenant B.
10. Kiểm tra page size và query text vượt giới hạn bị từ chối.
11. Seed dữ liệu, refresh index một lần và so sánh kết quả search trước/sau refresh.
12. Thêm integration test với Testcontainers và `@ServiceConnection`/`@Ssl`.
13. Expose health/readiness và Prometheus metrics.
14. Gửi trace qua OTLP collector và kiểm tra span của request search.
15. Mô phỏng Elasticsearch unavailable và xác minh API trả lỗi 503 đã chuẩn hóa.
16. Tạo `products-v2`, reindex dữ liệu, xác minh kết quả rồi cutover alias.
17. Viết runbook cho 401/403, 429, yellow/red cluster, latency tăng và search rỗng.

### Câu hỏi tự kiểm tra

1. Vì sao API không nhận `tenant_id` từ query parameter?
2. `tenant_id` nên nằm trong `filter` hay `must`, và vì sao?
3. Khi nào dùng `text`, `keyword` và multi-field?
4. Vì sao `dynamic: strict` phù hợp với index có contract rõ ràng?
5. Read alias và write alias giải quyết vấn đề gì?
6. Tại sao runtime API không nên có cluster privilege `manage`?
7. API key/service user của Elasticsearch khác JWT người dùng cuối như thế nào?
8. Vì sao DLS không tự nhận tenant claim trong JWT nếu mọi request dùng chung một service credential?
9. Vì sao phải allowlist sort field và page size?
10. Bulk response HTTP 200 có đảm bảo mọi item thành công không?
11. Khi nào nên dùng `refresh=wait_for` thay vì `refresh=true`?
12. Vì sao deep pagination nên dùng PIT và `search_after`?
13. Metrics tag nào có nguy cơ tạo cardinality quá cao?
14. Trace giúp phân biệt latency ở gateway, ứng dụng và Elasticsearch như thế nào?
15. Vì sao liveness probe không nên restart app chỉ vì Elasticsearch tạm thời unavailable?
16. Quy trình alias cutover cần những bước đối soát nào?
17. Khi gặp 429, vì sao giảm concurrency và backoff có thể hiệu quả hơn tăng số retry ngay lập tức?
18. Những chỉ số nào cần xem khi search p95 tăng nhưng HTTP request rate không đổi?

## 22. Checklist trước khi đưa lên production

- [ ] Elasticsearch endpoint dùng HTTPS và CA được trust đúng cách.
- [ ] Credential nằm trong secret manager, có rotation và không xuất hiện trong log.
- [ ] Elasticsearch role chỉ có quyền cần thiết trên alias dữ liệu.
- [ ] JWT validation kiểm tra issuer, chữ ký, thời hạn và audience.
- [ ] Tenant filter được lấy từ principal và luôn có trong query.
- [ ] Test xác nhận tenant isolation và thiếu tenant claim bị từ chối.
- [ ] Mapping và index migration được quản lý bằng deployment job.
- [ ] API có giới hạn query length, page size, sort và filter.
- [ ] Timeout, retry, backoff và concurrency có giới hạn.
- [ ] Bulk item failures được đối soát và có checkpoint.
- [ ] Health/readiness không tạo restart storm khi dependency lỗi tạm thời.
- [ ] Metrics không chứa dữ liệu có cardinality cao hoặc thông tin nhạy cảm.
- [ ] Trace được export và có sampling policy phù hợp.
- [ ] Dashboard có HTTP p95/p99, 4xx/5xx, 429, JVM, heap, GC và Elasticsearch rejection.
- [ ] Có runbook cho cluster yellow/red, disk watermark, breaker và alias rollback.
- [ ] Có kế hoạch snapshot/restore và kiểm thử khôi phục.

## 23. Tài liệu tham khảo

- [Spring Data Elasticsearch — Version Compatibility](https://docs.spring.io/spring-data/elasticsearch/reference/elasticsearch/versions.html) — release train và phiên bản Elasticsearch/Spring Framework tương ứng.
- [Spring Boot 4.1 — Developing Your First Application](https://docs.spring.io/spring-boot/4.1/tutorial/first-application/index.html) — starter WebMVC và cấu trúc ứng dụng Boot 4.1.
- [Spring Boot — Working with NoSQL Technologies](https://docs.spring.io/spring-boot/reference/data/nosql.html) — Elasticsearch auto-configuration, client và Spring Data integration.
- [Spring Data Elasticsearch — Elasticsearch Operations](https://docs.spring.io/spring-data/elasticsearch/reference/6.2/elasticsearch/template.html) — IndexOperations, DocumentOperations, SearchOperations và template.
- [Spring Data Elasticsearch — Client Configuration](https://docs.spring.io/spring-data/elasticsearch/reference/6.2/elasticsearch/clients.html) — TLS, timeout, authentication và client configuration.
- [Spring Boot — OAuth2 Resource Server](https://docs.spring.io/spring-boot/reference/security/oauth2.html) — cấu hình JWT resource server.
- [Elasticsearch — Mapping](https://www.elastic.co/docs/manage-data/data-store/mapping) — field types, explicit mapping và dynamic mapping.
- [Elasticsearch — Index aliases](https://www.elastic.co/docs/manage-data/data-store/aliases) — read/write alias và cutover.
- [Elasticsearch — Bulk API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-bulk) — bulk indexing và item-level response.
- [Elasticsearch — Security privileges](https://www.elastic.co/docs/reference/elasticsearch/security-privileges) — cluster và index privileges.
- [Elasticsearch — Create API key](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-security-create-api-key) — tạo API key và role descriptors.
- [Spring Boot — Observability](https://docs.spring.io/spring-boot/reference/actuator/observability.html) — Micrometer Observation và OpenTelemetry.
- [Spring Boot — Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html) — Actuator metrics và Prometheus registry.
- [Spring Boot — Tracing](https://docs.spring.io/spring-boot/reference/actuator/tracing.html) — Micrometer Tracing, OTLP và trace propagation.
- [Testcontainers — Elasticsearch Module](https://java.testcontainers.org/modules/elasticsearch/) — Elasticsearch container, HTTPS và authentication.
