# Vai trò Spring Data Elasticsearch và ma trận tương thích

Spring Data Elasticsearch là lớp tích hợp giúp ứng dụng Spring làm việc với Elasticsearch bằng mô hình quen thuộc của Spring Data: ánh xạ Java object thành document JSON, thao tác qua Repository hoặc `ElasticsearchOperations`, quản lý index và chuyển lỗi về hệ thống `DataAccessException` của Spring. Nó sử dụng Elasticsearch client ở bên dưới và gửi request đến cluster; việc phân tích, lập chỉ mục, lưu trữ và thực thi Query DSL vẫn do Elasticsearch đảm nhiệm.

Khi đưa Spring Data Elasticsearch vào một ứng dụng, cần xác định rõ ba lựa chọn: abstraction nào phù hợp với nghiệp vụ, client nào thực sự được dùng ở bên dưới và phiên bản của Spring Boot, Spring Data, Spring Framework, Elasticsearch Java Client cùng Elasticsearch server có tương thích hay không. Việc chọn đúng starter nhưng trộn sai major version của client có thể khiến ứng dụng lỗi ngay khi khởi động hoặc gặp lỗi API khi chạy.

## 1. Spring Data Elasticsearch đứng ở đâu trong kiến trúc?

Spring Data Elasticsearch nằm giữa mã nghiệp vụ của ứng dụng Spring và Elasticsearch Java Client. Nó cung cấp metadata mapping, repository proxy, template/operations và cơ chế chuyển đổi lỗi. Các abstraction này dùng chung một client/transport được cấu hình trong Spring context.

```mermaid
flowchart TD
    A[Spring Boot application / domain service] --> B[Spring Data Repository]
    A --> C[ElasticsearchOperations / ElasticsearchTemplate]
    B --> C
    C --> D[MappingElasticsearchConverter]
    C --> E[Elasticsearch Java API Client]
    E --> F[HTTP transport / Rest5Client]
    F --> G[Elasticsearch cluster]
    G --> F
```

Ở luồng ghi, `MappingElasticsearchConverter` chuyển entity thành document JSON theo metadata và custom converters. Client gửi request index/update/bulk. Ở luồng đọc, response JSON được chuyển ngược thành object Java. Repository và `ElasticsearchOperations` là hai cách gọi cùng lớp hạ tầng; không cần tạo một HTTP client riêng cho từng repository.

Spring Data Elasticsearch cung cấp các khả năng chính:

- Cấu hình và tích hợp các Elasticsearch client trong Spring context.
- Mapping giữa POJO và document JSON qua `MappingElasticsearchConverter`, annotations và Spring Conversion Service.
- Repository imperative và reactive, gồm CRUD, query method theo tên và custom query.
- `ElasticsearchOperations`/`ElasticsearchTemplate` cho document, search, query, bulk và index operations.
- Java query, criteria và update DSL để xây dựng request mà không phải tự nối JSON.
- Exception translation sang hệ thống lỗi truy cập dữ liệu của Spring.
- Entity callbacks, auditing, custom conversions và observation/metrics theo khả năng của phiên bản.

Spring Data không thay thế Elasticsearch server và không biến Elasticsearch thành cơ sở dữ liệu quan hệ. Các đặc tính như mapping, analyzer, refresh, shard routing, relevance score, giới hạn bulk và tính nhất quán vẫn tuân theo hành vi của Elasticsearch.

## 2. Phân biệt ba mức abstraction

Không phải mọi thao tác đều cần một repository. Chọn abstraction theo mức kiểm soát mà use case yêu cầu:

| Mức | API | Phù hợp khi | Ví dụ |
| --- | --- | --- | --- |
| Repository | `ElasticsearchRepository<T, ID>`, `ReactiveElasticsearchRepository<T, ID>` | CRUD và truy vấn theo domain, query method có thể diễn đạt bằng tên hoặc `@Query` | Lấy sản phẩm theo ID, tìm đơn hàng theo trạng thái |
| Operations/Template | `ElasticsearchOperations`, `ElasticsearchTemplate`, `ReactiveElasticsearchOperations` | Cần điều khiển query, aggregation, bulk, index, alias, mapping hoặc thao tác nhiều kiểu document | Tìm kiếm có highlight, tạo index, chạy bulk có giới hạn |
| Java API Client | `ElasticsearchClient`, `ReactiveElasticsearchClient` | Cần API mới hoặc request chuyên biệt chưa được Spring Data abstraction bao phủ | Gọi endpoint Elasticsearch cụ thể, dùng request/response generated types |

Repository phù hợp với luồng nghiệp vụ đơn giản. Khi cần query phức tạp, dùng `ElasticsearchOperations` để kiểm soát request và nhận kết quả dạng `SearchHits<T>`. Khi cần một endpoint mới hoặc tham số chưa có trong Spring Data, có thể inject `ElasticsearchClient` mà Spring Boot/Spring Data đã cấu hình để gọi trực tiếp.

Trong Spring Data Elasticsearch hiện hành, repository dùng `ElasticsearchOperations` ở bên dưới. Vì vậy, một ứng dụng có thể dùng Repository cho phần lớn CRUD và dùng Operations cho những truy vấn chuyên biệt mà không phải tạo hai connection pool khác nhau.

### 2.1. Repository không phải JPA Repository

Tên và cách khai báo repository khá giống Spring Data JPA, nhưng ngữ nghĩa lưu trữ khác nhau:

- Một entity thường được ánh xạ thành một Elasticsearch document trong một index hoặc data stream.
- Derived query method được chuyển thành truy vấn Elasticsearch theo khả năng hỗ trợ của repository query derivation.
- Không có quan hệ khóa ngoại và join quan hệ như trong relational database. Có thể dùng nested/object hoặc parent-child theo mô hình Elasticsearch, mỗi kiểu có giới hạn riêng.
- Không có transaction ACID bao trùm nhiều document/index. Bulk request có thể thành công một phần; ứng dụng phải xử lý item failure, retry và idempotency.
- `save()` không đồng nghĩa document đã xuất hiện ngay trong mọi search request. Khả năng đọc sau ghi chịu ảnh hưởng của refresh policy và cấu hình Elasticsearch.

Hãy thiết kế document theo nhu cầu truy vấn, thường dùng denormalization có chủ đích. Không nên tái sử dụng nguyên trạng một mô hình entity quan hệ nhiều bảng nếu document cần một cấu trúc khác để search hiệu quả.

## 3. Mapping giữa Java object và Elasticsearch document

`MappingElasticsearchConverter` đọc metadata từ class và property annotations để chuyển object thành JSON. Những annotation thường gặp:

| Annotation | Vai trò |
| --- | --- |
| `@Document` | Đánh dấu class là document; khai báo `indexName`, tùy chọn `createIndex` và metadata liên quan |
| `@Id` | Đánh dấu property được dùng làm Elasticsearch document ID |
| `@Field` | Khai báo tên field, kiểu mapping, analyzer, normalizer, date format và thuộc tính field |
| `@Setting` | Khai báo index settings như shard, replica hoặc analyzer settings theo khả năng hỗ trợ |
| `@Transient` | Không ghi property vào document và không populate property đó khi đọc |
| `@ReadOnlyProperty` / `@WriteOnlyProperty` | Chỉ đọc hoặc chỉ ghi property trong những trường hợp phù hợp |

Ví dụ entity sản phẩm:

```java
import java.time.Instant;

import org.springframework.data.annotation.Id;
import org.springframework.data.elasticsearch.annotations.Document;
import org.springframework.data.elasticsearch.annotations.Field;
import org.springframework.data.elasticsearch.annotations.FieldType;

@Document(indexName = "products")
public class Product {

    @Id
    private String id;

    @Field(type = FieldType.Text)
    private String name;

    @Field(type = FieldType.Keyword)
    private String category;

    @Field(type = FieldType.Date)
    private Instant createdAt;

    // Constructors, getters and setters omitted.
}
```

`Text` phù hợp với nội dung cần phân tích bằng analyzer; `Keyword` phù hợp với giá trị cần exact match, sort hoặc aggregation; `Date` mô tả field thời gian. `@Field` không chỉ đổi tên property: nó có thể điều khiển mapping type, analyzer, search analyzer, normalizer và date format.

Nếu không khai báo `@Field(type = ...)`, metadata mặc định có thể để Elasticsearch tạo mapping bằng dynamic mapping khi document đầu tiên được ghi. Điều này tiện cho thử nghiệm nhưng có thể gây sai kiểu dữ liệu khi dữ liệu đầu vào không đồng nhất. Với index production, hãy thiết kế mapping rõ ràng, đặc biệt cho text/keyword, numeric, date và nested data.

### 3.1. Tạo index tự động và quản lý index có chủ đích

`@Document` có thuộc tính `createIndex`, mặc định là `true`. Khi repository support khởi tạo, Spring Data kiểm tra index được khai báo; nếu index chưa tồn tại, nó có thể tạo index và ghi mapping được suy ra từ annotations. Có thể đặt `@Setting` để mô tả thêm index settings.

Tự động tạo index hữu ích trong demo và môi trường phát triển. Với production có index template, component template, analyzer tùy chỉnh, ILM hoặc alias, nên quản lý schema bằng quy trình hạ tầng/migration có kiểm soát và cân nhắc `createIndex = false` để ứng dụng không tự tạo index sai cấu hình.

`ElasticsearchOperations` cung cấp `indexOps(Product.class)` để thao tác index, mapping, settings và alias. Các thao tác index này không tự chạy chỉ vì đã inject Operations; ứng dụng phải gọi API tương ứng khi muốn tạo hoặc cập nhật index.

## 4. Repository cho CRUD và query method

Ví dụ repository imperative:

```java
import java.util.List;

import org.springframework.data.elasticsearch.repository.ElasticsearchRepository;

public interface ProductRepository
        extends ElasticsearchRepository<Product, String> {

    List<Product> findByCategory(String category);
}
```

Spring Data tạo implementation cho repository interface trong lúc khởi tạo application context. Service có thể inject interface bằng constructor:

```java
import java.util.List;

import org.springframework.stereotype.Service;

@Service
public class ProductService {

    private final ProductRepository repository;

    public ProductService(ProductRepository repository) {
        this.repository = repository;
    }

    public Product save(Product product) {
        return repository.save(product);
    }

    public List<Product> findByCategory(String category) {
        return repository.findByCategory(category);
    }
}
```

Repository hỗ trợ các thao tác chuẩn như `save`, `findById`, `findAll` và `deleteById`, cùng query methods được suy ra từ tên. Khi cần điều khiển highlight, source filtering, custom query hoặc kiểu kết quả có metadata search, có thể dùng annotations như `@Query`, `@Highlight`, `@SourceFilters` hoặc chuyển sang `ElasticsearchOperations`.

Không nên đặt mọi truy vấn vào tên method dài. Nếu query có nhiều bool clause, nested query, aggregation, scoring hoặc vector retrieval, Operations/Java API Client thường thể hiện ý định rõ hơn.

## 5. ElasticsearchOperations và ElasticsearchTemplate

`ElasticsearchOperations` kết hợp các API document và search. Các interface chuyên biệt gồm:

- `IndexOperations`: tạo/xóa/kiểm tra index, cập nhật mapping/settings và thao tác template/alias.
- `DocumentOperations`: lưu, cập nhật, lấy và xóa entity theo ID.
- `SearchOperations`: thực hiện truy vấn và trả về search hits.
- `ElasticsearchOperations`: kết hợp thao tác document và search, là abstraction nên ưu tiên cho code nghiệp vụ cần làm việc trực tiếp với Spring Data.

Ví dụ lưu và lấy một document qua Operations:

```java
import org.springframework.data.elasticsearch.core.ElasticsearchOperations;
import org.springframework.stereotype.Service;

@Service
public class ProductIndexService {

    private final ElasticsearchOperations operations;

    public ProductIndexService(ElasticsearchOperations operations) {
        this.operations = operations;
    }

    public Product save(Product product) {
        return operations.save(product);
    }

    public Product findById(String id) {
        return operations.get(id, Product.class);
    }
}
```

Operations phù hợp khi service cần tạo `Query`, `CriteriaQuery` hoặc `NativeQuery`, thực hiện search và đọc `SearchHits<T>` để lấy score/highlight/metadata. Nó cũng hỗ trợ bulk operations. Với batch lớn, cần giới hạn số operation hoặc byte trong mỗi request; một lần gọi bulk có thể lưu thành công một phần và không tự rollback các document đã ghi thành công.

Khi cần API Elasticsearch mà Spring Data chưa expose, có thể inject `ElasticsearchClient` từ cùng cấu hình client. Hãy giữ một nguồn cấu hình transport, timeout, TLS và authentication nhất quán để tránh hai client có hành vi khác nhau trong cùng ứng dụng.

## 6. Imperative và reactive

Spring Data Elasticsearch cung cấp cả API blocking và reactive:

| Kiểu | Abstraction chính | Khi nên dùng |
| --- | --- | --- |
| Imperative | `ElasticsearchRepository`, `ElasticsearchOperations`, `ElasticsearchTemplate` | Ứng dụng Spring MVC hoặc service dùng thread-per-request/blocking I/O |
| Reactive | `ReactiveElasticsearchRepository`, `ReactiveElasticsearchOperations`, `ReactiveElasticsearchTemplate` | Ứng dụng WebFlux/Reactor cần xử lý bất đồng bộ xuyên suốt request pipeline |

Reactive stack dùng `ReactiveElasticsearchClient` và Reactor. Spring Boot có thể auto-configure reactive client/template khi Spring Data Elasticsearch và Reactor có trên classpath. Không nên gọi `.block()` tùy tiện trong reactive pipeline hoặc bọc API blocking trong `Mono` rồi xem đó là non-blocking. Chỉ chọn reactive khi các tầng upstream/downstream cũng được thiết kế theo mô hình này.

## 7. Spring Boot auto-configuration và dependency

Với ứng dụng Spring Boot cần Repository, cách đơn giản là thêm `spring-boot-starter-data-elasticsearch`. Spring Boot cấu hình client và các bean liên quan theo dependency có trên classpath; mặc định endpoint là `localhost:9200`. Repository và document được scan từ package ứng dụng theo quy tắc auto-configuration. Có thể dùng `@EnableElasticsearchRepositories` nếu cần chỉ định package riêng.

Ví dụ Maven cho Spring Boot 4.2.0:

```xml
<parent>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-parent</artifactId>
    <version>4.2.0</version>
    <relativePath/>
</parent>

<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-data-elasticsearch</artifactId>
    </dependency>
</dependencies>
```

Khi dùng Spring Boot BOM, không khai báo version riêng cho starter, Spring Data Elasticsearch hoặc Elasticsearch Java Client. BOM quản lý các dependency tương thích với nhau.

Ví dụ cấu hình endpoint:

```yaml
spring:
  elasticsearch:
    uris: https://search.example.com:9200
    username: ${ELASTICSEARCH_USERNAME}
    password: ${ELASTICSEARCH_PASSWORD}
    socket-timeout: 10s
```

Không lưu mật khẩu thật trong `application.yml` được commit vào Git. Dùng environment variables, secret manager hoặc cơ chế secret của nền tảng triển khai. Với HTTPS, certificate chain và hostname phải được xác minh; không tắt kiểm tra TLS để xử lý lỗi certificate.

Nếu chỉ cần official Java API Client mà không cần Spring Data repositories/object mapping, Spring Boot 4.x còn có starter `spring-boot-starter-elasticsearch`. Khi dùng Spring Data, `spring-boot-starter-data-elasticsearch` là starter phù hợp. Kiểm tra tài liệu của đúng nhánh Spring Boot vì tên artifact và cách chia module có thể thay đổi giữa major versions.

Có thể tắt repository scanning khi ứng dụng chỉ dùng client/Operations:

```yaml
spring:
  data:
    elasticsearch:
      repositories:
        enabled: false
```

Nếu cần tự cấu hình client thay cho Boot auto-configuration, Spring Data cung cấp `ElasticsearchConfiguration` và `ClientConfiguration`. Cấu hình này cho phép đặt nhiều node endpoint, SSL, proxy, connect/socket timeout, headers và authentication.

## 8. Ma trận tương thích Spring Data Elasticsearch

Spring Data Elasticsearch, Spring Data Commons, Spring Framework, Spring Boot và Elasticsearch Java Client có chu kỳ version riêng. Không suy ra phiên bản tương thích bằng cách nhìn số major giống nhau. Hãy dùng Spring Data Release Train BOM hoặc Spring Boot dependency management.

Ma trận release train hiện hành của Spring Data tại ngày 29-11-2026:

| Spring Data release train | Spring Data Elasticsearch | Elasticsearch baseline trong train | Spring Framework |
| --- | --- | --- | --- |
| 2026.1 | 6.2.x | 9.5.6 | 7.1.x |
| 2026.0 | 6.1.x | 9.4.2 | 7.0.x |
| 2025.1 | 6.0.x | 9.2.2 | 7.0.x |
| 2025.0 | 5.5.x | 8.18.1 | 6.2.x |
| 2024.1 | 5.4.x | 8.15.5 | 6.1.x |
| 2024.0 | 5.3.x | 8.13.4 | 6.1.x |
| 2023.1 | 5.2.x | 8.11.1 | 6.1.x |

Spring Data release train dùng CalVer dạng `YYYY.MINOR.MICRO`. Mỗi train gom các phiên bản module đã được kiểm thử cùng nhau. Bảng này là baseline được Spring Data công bố cho release train, không phải cam kết rằng mọi patch version khác đều không tương thích. Tài liệu ghi nhận khả năng tương thích với Elasticsearch sắp phát hành và khuyến nghị dùng `ElasticsearchOperations` làm abstraction khi cần khả năng tương thích rộng hơn.

### 8.1. Spring Boot quản lý phiên bản nào?

Spring Boot BOM chọn sẵn Spring Data Elasticsearch và Elasticsearch client tương ứng. Một số mốc managed dependencies hiện hành:

| Spring Boot | Spring Data Elasticsearch do Boot quản lý | Elasticsearch Java Client do Boot quản lý | REST transport |
| --- | --- | --- | --- |
| 4.2.0 | 6.2.0 | 9.5.6 | `elasticsearch-rest5-client` 9.5.6 |
| 4.0.10 | 6.0.9 | 9.2.9 | `elasticsearch-rest5-client` 9.2.9 |
| 3.5.16 | 5.5.13 | 8.18.8 | `elasticsearch-rest-client` 8.18.8 |

Các dòng Spring Data 5.5.x và cũ hơn được trang version hiện hành đánh dấu out of maintenance. Việc một phiên bản còn xuất hiện trong Boot dependency management không đồng nghĩa module đó vẫn nhận bảo trì độc lập. Với dự án mới, ưu tiên một release train còn được duy trì và tương thích với Spring Boot/Elasticsearch server mà tổ chức đang vận hành.

### 8.2. Dự án không dùng Spring Boot

Nếu tự quản lý dependency, import Spring Data BOM để chọn các module cùng release train:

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

<dependencies>
    <dependency>
        <groupId>org.springframework.data</groupId>
        <artifactId>spring-data-elasticsearch</artifactId>
    </dependency>
</dependencies>
```

Không tự nâng riêng `elasticsearch-java` hoặc REST transport lên một major khác nếu chưa xác minh Spring Data release train hỗ trợ. Việc override dependency có thể tạo `NoSuchMethodError`, `ClassNotFoundException`, lỗi serialization hoặc lỗi runtime khi gọi API.

## 9. Điểm chuyển lớn từ Spring Data Elasticsearch 5.x sang 6.x

Spring Data Elasticsearch 6.0 chuyển sang Elasticsearch 9 libraries. Đây là ranh giới major cần rà soát kỹ khi nâng cấp từ 5.5.x:

- Client mặc định imperative chuyển sang `Rest5Client` của Elasticsearch Java Client 9.
- `RestClient` cũ vẫn có thể cấu hình trong giai đoạn chuyển đổi nhưng đã deprecated từ Spring Data 6.0; code cũ được chuyển sang package `rest_client`.
- Các callback cấu hình cho client cũ chuyển sang package `org.springframework.data.elasticsearch.client.elc.rest_client.RestClients`.
- `UpdateQuery.ifSeqNo` và `ifPrimaryTerm` đổi kiểu từ `Integer` sang `Long`.
- `ScriptType` enum bị loại bỏ; dùng `ScriptData` để phân biệt inline script và stored script.
- Một số API như `unfreeze` bị loại bỏ vì Elasticsearch Client 9 không còn hỗ trợ.

Khi nâng cấp, kiểm tra migration guide đúng phiên bản, compile lại toàn bộ code custom client configuration, kiểm tra import package, chạy integration test và xác nhận server Elasticsearch đích tương thích. Không chỉ thay version trong `pom.xml` rồi coi là hoàn tất.

## 10. Cách kiểm tra dependency thực tế của dự án

Kiểm tra dependency tree sau khi build để phát hiện version bị override hoặc nhiều client cùng xuất hiện:

```bash
mvn dependency:tree \
  -Dincludes=org.springframework.data:spring-data-elasticsearch,co.elastic.clients:elasticsearch-java,co.elastic.clients:elasticsearch-rest5-client,org.elasticsearch.client:elasticsearch-rest-client
```

Với Gradle:

```bash
./gradlew dependencyInsight \
  --dependency spring-data-elasticsearch \
  --configuration runtimeClasspath

./gradlew dependencyInsight \
  --dependency elasticsearch-java \
  --configuration runtimeClasspath
```

Khi ứng dụng kết nối tới cluster, gọi root endpoint hoặc API version tương ứng để xác định server version thực tế. Dependency tree chỉ cho biết client ở phía ứng dụng; nó không chứng minh server đang chạy cùng phiên bản.

Một quy trình kiểm tra có thể thực hiện theo thứ tự:

1. Xác định Spring Boot và Spring Framework version.
2. Xác định Spring Data release train mà Boot BOM đang quản lý.
3. Xác định Spring Data Elasticsearch và Spring Data Commons trong runtime classpath.
4. Xác định Elasticsearch Java Client và REST transport được kéo vào.
5. Kiểm tra Elasticsearch server version, bao gồm mọi cluster remote nếu ứng dụng dùng cross-cluster.
6. Đối chiếu release train matrix và migration guide.
7. Chạy test khởi động, mapping, CRUD, search, bulk và các query đặc thù trên môi trường staging.

## 11. Các lỗi tương thích thường gặp

| Triệu chứng | Nguyên nhân thường gặp | Cách xử lý |
| --- | --- | --- |
| `NoSuchMethodError` hoặc `NoClassDefFoundError` | Spring Data và Elasticsearch client bị override lệch major/minor | Xem dependency tree, bỏ version override và dùng BOM phù hợp |
| Không tìm thấy `Rest5Client` hoặc package `rest5_client` | Đang dùng Spring Data 5.x hoặc import theo API của 6.x | Đối chiếu version thật và dùng migration guide đúng major |
| Ứng dụng không tạo repository bean | Thiếu starter, repository package không được scan hoặc repository auto-config bị tắt | Kiểm tra dependency, package scan và `spring.data.elasticsearch.repositories.enabled` |
| Index được tạo với mapping không mong muốn | Dynamic mapping hoặc `createIndex=true` tạo mapping từ entity metadata | Kiểm tra `@Field`, index template và cân nhắc quản lý index bằng IaC/migration |
| Date serialization/deserialization lỗi | `TemporalAccessor` chưa được khai báo `FieldType.Date` hoặc thiếu converter | Khai báo `@Field(type = FieldType.Date)` hoặc custom converter |
| Request đến `localhost:9200` | Chưa cấu hình `spring.elasticsearch.uris` hoặc cấu hình không được load | Kiểm tra active profile, environment và auto-configuration report |
| TLS handshake hoặc authentication thất bại | Certificate, trust chain, hostname hoặc credential sai | Kiểm tra CA/certificate, secret và SSL configuration; không tắt TLS verification |
| Search result không thấy document vừa ghi | Refresh policy và visibility semantics của Elasticsearch | Kiểm tra refresh behavior; tránh dùng refresh immediate cho mọi thao tác production |
| Bulk ném exception nhưng một phần document đã ghi | Bulk item failure không có transaction rollback toàn request | Đọc item-level failures, retry idempotent và đối soát kết quả |

## 12. Nguyên tắc thiết kế khi đưa Spring Data vào production

- Dùng BOM để đồng bộ Spring Boot, Spring Data, Spring Framework và Elasticsearch client.
- Chọn Repository cho CRUD/query method đơn giản; dùng Operations cho query/index/bulk cần kiểm soát; chỉ dùng Java API Client trực tiếp cho API cần thiết.
- Thiết kế mapping rõ ràng, tránh phụ thuộc dynamic mapping cho các field quan trọng.
- Quyết định ai sở hữu index lifecycle: ứng dụng, platform/IaC hay quy trình migration.
- Dùng alias/data stream và index template khi cần rollover hoặc đổi schema; không xem `@Document` là công cụ migration mapping đầy đủ.
- Cấu hình timeout, TLS, authentication và connection pool theo môi trường.
- Dùng service account có quyền tối thiểu trên các index cần thiết.
- Xử lý bulk theo item, giới hạn batch size và concurrency, dùng retry có backoff cho lỗi tạm thời.
- Đo query latency, bulk latency, rejection, refresh và lỗi serialization ở cấp ứng dụng.
- Kiểm thử với đúng cặp Spring Data/client/server trước khi nâng cấp major version.

## 13. Checklist chọn phiên bản và abstraction

- [ ] Đã xác định Spring Boot, Spring Framework và Java runtime đang dùng.
- [ ] Đã xác định Spring Data release train và phiên bản Spring Data Elasticsearch.
- [ ] Đã xác định Elasticsearch Java Client cùng REST transport thực tế trong runtime classpath.
- [ ] Đã kiểm tra Elasticsearch server version và đối chiếu compatibility matrix.
- [ ] Đã dùng Spring Boot BOM hoặc Spring Data BOM thay vì pin version rời rạc.
- [ ] Đã rà soát breaking changes khi chuyển từ 5.x sang 6.x.
- [ ] Đã chọn Repository, Operations hay Java API Client theo độ phức tạp của use case.
- [ ] Đã xác định rõ index mapping, index lifecycle và cách tạo index khi ứng dụng khởi động.
- [ ] Đã xác minh `spring.elasticsearch.*`, TLS, credentials và quyền của service account.
- [ ] Đã kiểm thử CRUD, query, bulk partial failure và refresh visibility trên staging.
- [ ] Đã có kế hoạch nâng cấp client/server và kiểm tra dependency tree trong CI.

## Tài liệu tham khảo

- [Spring Data Elasticsearch Reference](https://docs.spring.io/spring-data/elasticsearch/reference/)
- [Spring Data Elasticsearch version compatibility matrix](https://docs.spring.io/spring-data/elasticsearch/reference/elasticsearch/versions.html)
- [Spring Data Elasticsearch dependencies and Release Train BOM](https://docs.spring.io/spring-data/elasticsearch/reference/data-commons/dependencies.html)
- [Spring Data Elasticsearch support and features](https://docs.spring.io/spring-data/elasticsearch/reference/elasticsearch.html)
- [Spring Data Elasticsearch clients](https://docs.spring.io/spring-data/elasticsearch/reference/elasticsearch/clients.html)
- [Spring Data Elasticsearch repositories](https://docs.spring.io/spring-data/elasticsearch/reference/elasticsearch/repositories/elasticsearch-repositories.html)
- [Spring Data Elasticsearch operations](https://docs.spring.io/spring-data/elasticsearch/reference/elasticsearch/template.html)
- [Spring Data Elasticsearch object mapping](https://docs.spring.io/spring-data/elasticsearch/reference/elasticsearch/object-mapping.html)
- [Spring Data Elasticsearch 5.5 to 6.0 migration guide](https://docs.spring.io/spring-data/elasticsearch/reference/6.0/migration-guides/migration-guide-5.5-6.0.html)
- [Spring Boot: Working with Elasticsearch](https://docs.spring.io/spring-boot/reference/data/nosql.html)
- [Spring Boot managed dependency coordinates](https://docs.spring.io/spring-boot/appendix/dependency-versions/coordinates.html)

Spring Data Elasticsearch cung cấp lớp mapping và truy cập dữ liệu nhất quán cho ứng dụng Spring, còn Elasticsearch vẫn quyết định ngữ nghĩa truy vấn và lưu trữ. Hãy bắt đầu bằng đúng release train/BOM, chọn abstraction theo nhu cầu và kiểm tra cặp phiên bản client-server trước khi triển khai.
