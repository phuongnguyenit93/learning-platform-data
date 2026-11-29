# Kiểm thử tích hợp với kho vector thật bằng Testcontainers khi phù hợp

Một bài kiểm thử RAG có thể chạy thành công với mock `VectorStore` nhưng vẫn thất bại khi kết nối kho vector thật. Mock không phát hiện được lỗi tạo extension, schema, kiểu vector, chiều embedding, filter metadata, câu lệnh SQL, cấu hình index hoặc khác biệt hành vi giữa môi trường phát triển và production. Với các thành phần này, kiểm thử tích hợp bằng một kho vector thực chạy trong container giúp phát hiện lỗi gần với môi trường triển khai.

Testcontainers cho phép khởi động dịch vụ phụ thuộc như PostgreSQL có pgvector, Qdrant hoặc một vector database khác trong vòng đời test. Ứng dụng kết nối đến container bằng cấu hình test, thực hiện các thao tác thực như ghi document, similarity search, lọc metadata và xóa dữ liệu, rồi dọn tài nguyên sau khi hoàn tất. Không phải mọi bài test đều cần container: unit test vẫn nên dùng mock hoặc fake nhẹ; Testcontainers phù hợp khi cần xác minh hợp đồng tích hợp với backend thật.

Bài học thuộc chương **Kiểm thử** của module **SPRING_AI_RAG**. Module hướng dẫn xây dựng ứng dụng Retrieval-Augmented Generation bằng Spring AI, kết hợp nạp và chia nhỏ tài liệu, embedding, vector store, truy xuất và bổ sung ngữ cảnh cho mô hình ngôn ngữ. Nội dung chú trọng đánh giá chất lượng câu trả lời, dẫn nguồn, bảo vệ dữ liệu, quan sát pipeline và tối ưu chi phí.

Sau bài học, người học có thể:

- Phân biệt unit test, integration test với fake và integration test dùng vector database thật.
- Xác định trường hợp nên dùng Testcontainers cho vector store.
- Khởi chạy PostgreSQL/pgvector bằng Testcontainers và cấu hình Spring Boot kết nối container.
- Tạo `VectorStore` của Spring AI dùng database thật trong test.
- Kiểm tra ghi, truy xuất, metadata filter, xóa và hành vi schema/index.
- Dùng embedding test deterministic để kiểm soát kết quả mà không phụ thuộc API bên ngoài.
- Cô lập dữ liệu giữa test, quản lý lifecycle container và xử lý test chạy song song.
- Đánh giá độ tin cậy, thời gian chạy và giới hạn của kiểm thử tích hợp.

## 1. Vì sao cần kiểm thử với kho vector thật?

Một mock có thể trả về danh sách document được lập trình sẵn. Điều đó hữu ích để kiểm tra service gọi retriever đúng cách, nhưng không chứng minh rằng vector database thật có thể lưu và tìm dữ liệu theo cấu hình của ứng dụng.

Các lỗi thường chỉ xuất hiện khi tích hợp backend:

- Extension hoặc kiểu dữ liệu vector chưa được cài đặt.
- Schema được tạo sai hoặc thiếu cột metadata.
- Chiều vector trong database không khớp embedding model.
- Cấu hình cosine distance, inner product hoặc Euclidean distance không đúng.
- Metadata filter được dịch sang câu lệnh backend khác với kỳ vọng.
- Document được ghi nhưng không tìm thấy do index, transaction hoặc cấu hình collection.
- Lệnh delete không xóa đúng ID hoặc điều kiện filter.
- Cấu hình connection pool, timeout hoặc credential không hoạt động.
- Phiên bản database trong production khác phiên bản được giả lập ở test.

Testcontainers giúp kiểm tra những hành vi này bằng dịch vụ thực trong container. Test không cần kết nối database dùng chung của developer hoặc môi trường CI, nên có thể tạo dữ liệu độc lập và dọn dẹp sau khi chạy.

## 2. Chọn đúng loại test cho từng mục tiêu

Không nên thay tất cả unit test bằng Testcontainers. Mỗi tầng test trả lời một nhóm câu hỏi khác nhau:

| Loại test | Phụ thuộc | Nên xác minh |
|---|---|---|
| Unit test | Mock/fake `VectorStore`, `EmbeddingModel` hoặc retriever | Logic chọn query, xử lý kết quả, fallback và điều kiện nghiệp vụ |
| Integration test với fake embedding | Vector database thật và embedding deterministic | Schema, ghi/đọc vector, similarity search, filter, delete và persistence |
| Integration test với embedding provider thật | Vector database và provider embedding | Tương thích model, dimension, chất lượng embedding và kết nối ngoài |
| End-to-end RAG test | Ứng dụng, vector store, chat model và các thành phần liên quan | Luồng ingest/retrieval/generation, citation và hành vi API |

Một bộ test cân bằng thường có nhiều unit test nhanh, một số integration test với Testcontainers và một số end-to-end test có kiểm soát. Không cần gọi LLM bên ngoài trong mọi integration test chỉ để chứng minh vector store hoạt động.

## 3. Khi nào nên dùng Testcontainers?

Testcontainers phù hợp khi một thuộc tính phụ thuộc vào hành vi thật của dịch vụ:

- Ứng dụng sử dụng PostgreSQL với extension pgvector và cần xác minh schema hoặc truy vấn vector.
- Ứng dụng dùng Qdrant, Milvus, Weaviate, Elasticsearch/OpenSearch hoặc backend khác có filter/search semantics riêng.
- Cần kiểm tra migration, index, persistence, delete hoặc metadata filter.
- Cần kiểm tra ứng dụng kết nối bằng đúng driver, URL, credential và cấu hình TLS/network.
- Cần tái tạo lỗi chỉ xảy ra với phiên bản backend cụ thể.

Testcontainers có thể không cần thiết khi:

- Test chỉ kiểm tra service có gọi `VectorStore.similaritySearch()` với đúng tham số.
- Test kiểm tra logic format citation hoặc mapping metadata thuần Java.
- Một fake nhỏ đã mô tả đầy đủ hành vi cần kiểm tra.
- CI không có runtime container và test không xác minh hành vi phụ thuộc database.
- Test chỉ kiểm tra chất lượng câu trả lời ở mức prompt mà không cần persistence thật.

Chọn đúng backend mà ứng dụng sẽ triển khai. Nếu production dùng Qdrant, một test với pgvector chỉ chứng minh tích hợp PostgreSQL; nó không chứng minh filter hoặc ranking trên Qdrant hoạt động tương tự.

## 4. Testcontainers và các thành phần cần thiết

Testcontainers cung cấp thư viện JUnit Jupiter và module cho các dịch vụ như PostgreSQL. Với PostgreSQL có pgvector, có thể dùng image đã cài extension vector.

Ví dụ dependency Gradle (version được quản lý bởi Spring Boot/Testcontainers BOM của dự án):

```kotlin
dependencies {
    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("org.testcontainers:junit-jupiter")
    testImplementation("org.testcontainers:postgresql")

    // Module/starter vector store phải khớp Spring AI BOM của dự án.
    implementation("org.springframework.ai:spring-ai-starter-vector-store-pgvector")
}
```

Với Maven, thêm các dependency tương đương cho `spring-boot-starter-test`, `org.testcontainers:junit-jupiter`, `org.testcontainers:postgresql` và module PgVector của Spring AI. Không tự đặt version riêng nếu dự án đã quản lý qua BOM; hãy dùng đúng artifact của release Spring AI đang sử dụng vì tên starter/module có thể khác giữa các thế hệ.

Máy chạy test cần Docker-compatible runtime. Trong CI, runner phải được cấp quyền sử dụng Docker hoặc Testcontainers Cloud tương ứng. Nếu runtime không sẵn sàng, test cần báo rõ điều kiện môi trường thay vì âm thầm chuyển sang mock rồi vẫn đánh dấu integration test thành công.

## 5. Khởi động PostgreSQL có pgvector

Ví dụ dùng image `pgvector/pgvector` tương thích với PostgreSQL 16:

```java
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.utility.DockerImageName;

static final DockerImageName PGVECTOR_IMAGE = DockerImageName
    .parse("pgvector/pgvector:pg16")
    .asCompatibleSubstituteFor("postgres");

static final PostgreSQLContainer<?> POSTGRES =
    new PostgreSQLContainer<>(PGVECTOR_IMAGE)
        .withDatabaseName("rag_test")
        .withUsername("test")
        .withPassword("test");
```

Image này chứa extension pgvector. Việc khai báo `asCompatibleSubstituteFor("postgres")` cho Testcontainers biết image thay thế tương thích với PostgreSQL container type. Hãy cố định tag hoặc digest trong CI thay vì dùng tag trôi nổi, và chọn phiên bản gần với production.

Không nên giả định extension đã được kích hoạt chỉ vì image có cài pgvector. Schema initializer hoặc migration cần thực hiện `CREATE EXTENSION IF NOT EXISTS vector` theo quyền của user test. Bài test nên xác minh bước này chạy thành công.

## 6. Cấu hình Spring Boot kết nối container

`@DynamicPropertySource` cho phép đưa JDBC URL, username và password được cấp lúc container khởi động vào Spring ApplicationContext:

```java
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.springframework.context.annotation.Import;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@Testcontainers
@SpringBootTest
@Import(PgVectorTestConfiguration.class)
class PgVectorStoreIntegrationTest {

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>(PGVECTOR_IMAGE)
            .withDatabaseName("rag_test")
            .withUsername("test")
            .withPassword("test");

    @DynamicPropertySource
    static void databaseProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
    }
}
```

Container được khai báo `static` để JUnit Testcontainers extension quản lý theo lifecycle của class. Spring tạo datasource từ các property động sau khi container sẵn sàng. Không hardcode cổng host vì Testcontainers ánh xạ cổng động.

Nếu ứng dụng cần property riêng của PgVectorStore như dimensions, distance type hoặc schema initialization, cấu hình thêm qua test properties hoặc tạo bean test riêng. Hãy đảm bảo datasource và vector store dùng cùng database do container cung cấp.

## 7. Tạo PgVectorStore dùng database thật

Có thể dùng auto-configuration của Spring AI hoặc tạo `PgVectorStore` trực tiếp. Cách tạo bean trực tiếp giúp test thể hiện rõ dimension và hành vi khởi tạo schema:

```java
import org.springframework.ai.embedding.EmbeddingModel;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.ai.vectorstore.pgvector.PgVectorStore;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.jdbc.core.JdbcTemplate;

@TestConfiguration
class PgVectorTestConfiguration {

    @Bean
    VectorStore testVectorStore(
            JdbcTemplate jdbcTemplate,
            EmbeddingModel embeddingModel) {

        return PgVectorStore.builder(jdbcTemplate, embeddingModel)
            .dimensions(3)
            .distanceType(PgVectorStore.PgDistanceType.COSINE_DISTANCE)
            .indexType(PgVectorStore.PgIndexType.HNSW)
            .initializeSchema(true)
            .build();
    }
}
```

Ví dụ dùng vector ba chiều để test deterministic embedding ngắn gọn. Production phải dùng dimension khớp embedding model thực tế. Các enum, builder option và package của PgVectorStore cần khớp release Spring AI trong BOM; nếu release đang dùng có property hoặc constructor khác, giữ nguyên mục tiêu kiểm thử và điều chỉnh API theo phiên bản.

Nếu schema được quản lý bằng Flyway/Liquibase trong production, nên có một test riêng xác minh migration tạo extension, bảng, index và metadata column. Tránh vừa để migration tạo schema vừa bật initializer tạo lại cùng cấu trúc mà không hiểu thứ tự và tính idempotent.

## 8. Dùng embedding deterministic để test ổn định

Một integration test vector store không nhất thiết phải gọi embedding provider thật. Có thể cung cấp một `EmbeddingModel` test double tạo vector xác định từ nội dung. Khi đó database vẫn là thật và thực hiện phép lưu/tìm kiếm vector thật, còn đầu vào embedding có thể lặp lại giữa các lần chạy.

Ví dụ quy ước vector ba chiều cho bộ dữ liệu test:

| Nội dung test | Vector |
|---|---|
| Chính sách nghỉ phép | `[1, 0, 0]` |
| Quy trình xin nghỉ phép | `[0.98, 0.02, 0]` |
| Chính sách giao hàng | `[0, 1, 0]` |

Test embedding model nên:

- Trả cùng vector cho cùng text trong mọi lần chạy.
- Trả đúng số chiều đã cấu hình trong PgVectorStore.
- Có quy tắc rõ cho cả embed một text và embed batch.
- Không phụ thuộc thời gian, random seed không cố định hoặc dịch vụ mạng.
- Không dùng các vector giả này để đánh giá chất lượng embedding production.

Có thể định nghĩa adapter `DeterministicEmbeddingModel` triển khai `EmbeddingModel` theo API của Spring AI release đang dùng. Adapter ánh xạ nội dung test sang vector cố định và trả `EmbeddingResponse` đúng cấu trúc. Chữ ký `call(EmbeddingRequest)`, cách tạo `Embedding` và các method default có thể thay đổi theo phiên bản; hãy triển khai dựa trên interface trong BOM của dự án.

Nếu dùng Mockito thay vì adapter, cần stub cả đường embed đơn và embed batch mà `VectorStore` thực sự gọi. Chỉ stub một overload có thể khiến test vô tình gọi method mặc định chưa được cấu hình hoặc trả vector rỗng.

## 9. Kiểm tra ghi và truy xuất similarity search

Một integration test cơ bản nên xác minh document đã ghi có thể được tìm thấy qua vector similarity search:

```java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.List;
import java.util.Map;
import java.util.UUID;

import org.junit.jupiter.api.Test;
import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.beans.factory.annotation.Autowired;

@Autowired
VectorStore vectorStore;

@Test
void storesAndFindsRelevantDocument() {
    String testId = UUID.randomUUID().toString();
    Document document = Document.builder()
        .id("it-" + testId)
        .text("Chính sách nghỉ phép năm quy định điều kiện đăng ký nghỉ phép.")
        .metadata(Map.of(
            "testId", testId,
            "tenantId", "tenant-test",
            "category", "leave-policy"))
        .build();

    vectorStore.add(List.of(document));

    List<Document> results = vectorStore.similaritySearch(
        SearchRequest.builder()
            .query("Điều kiện đăng ký nghỉ phép năm")
            .topK(3)
            .build());

    assertThat(results)
        .extracting(Document::getId)
        .contains("it-" + testId);
}
```

Đoạn code là khung test; cần đưa field và method vào class test, đồng thời cấu hình embedding test double trước khi chạy. `Document.builder()` và `SearchRequest.builder()` phải theo API của release Spring AI đang dùng.

Không chỉ kiểm tra danh sách kết quả khác rỗng. Nên xác minh đúng document ID, metadata và thứ tự liên quan trong bộ dữ liệu test có vector được thiết kế tách biệt. Với cosine distance, vector cùng hướng nên gần nhau hơn vector trực giao; kết quả cụ thể còn phụ thuộc cấu hình distance/index và cách backend trả score.

## 10. Kiểm tra metadata filter và tenant isolation

Metadata filter là một phần quan trọng của RAG nhiều tenant. Test cần xác minh backend thật thực thi filter đúng, không chỉ kiểm tra service đã truyền chuỗi filter.

Ví dụ:

```java
@Test
void searchRespectsTenantFilter() {
    vectorStore.add(List.of(
        Document.builder()
            .id("leave-tenant-a")
            .text("Chính sách nghỉ phép của nhân viên")
            .metadata(Map.of("tenantId", "tenant-a"))
            .build(),
        Document.builder()
            .id("leave-tenant-b")
            .text("Chính sách nghỉ phép của nhân viên")
            .metadata(Map.of("tenantId", "tenant-b"))
            .build()
    ));

    List<Document> results = vectorStore.similaritySearch(
        SearchRequest.builder()
            .query("Chính sách nghỉ phép")
            .topK(10)
            .filterExpression("tenantId == 'tenant-a'")
            .build());

    assertThat(results)
        .extracting(document -> document.getMetadata().get("tenantId"))
        .containsOnly("tenant-a");
}
```

Filter expression phải dùng cú pháp được vector store và Spring AI release hỗ trợ. Một số backend ánh xạ metadata filter sang JSONB, payload filter hoặc DSL khác; không giả định cùng một expression hoạt động giống nhau trên mọi store.

Trong ứng dụng production, tenant filter phải được backend tạo từ danh tính đã xác thực. Test này chứng minh semantics của filter tại vector store; nó không thay thế test authorization ở service/controller.

## 11. Kiểm tra delete và vòng đời dữ liệu

Test nên xác minh document có thể bị xóa theo ID và không còn xuất hiện trong search sau khi thao tác hoàn tất:

```java
@Test
void deletesDocumentById() {
    String id = "delete-it-" + UUID.randomUUID();
    vectorStore.add(List.of(
        new Document(id, "Tài liệu kiểm tra xóa", Map.of("testId", id))));

    vectorStore.delete(List.of(id));

    List<Document> results = vectorStore.similaritySearch(
        SearchRequest.builder()
            .query("Tài liệu kiểm tra xóa")
            .topK(10)
            .build());

    assertThat(results).noneMatch(document -> id.equals(document.getId()));
}
```

Tùy backend, delete có thể bất đồng bộ hoặc index cần thời gian cập nhật. Nếu store có eventual consistency, dùng cơ chế chờ có giới hạn hoặc kiểm tra trạng thái theo API chính thức; không dùng `Thread.sleep()` cố định kéo dài để che dấu race condition.

Nếu test xóa theo filter, cần tạo dữ liệu riêng có `testId` và chỉ xóa phạm vi đó. Không dùng `deleteAll()` trên database hoặc collection được chia sẻ giữa các test.

## 12. Kiểm tra schema, extension và dimension

Testcontainers đặc biệt hữu ích để xác minh các điều kiện khởi tạo:

- Extension `vector` có thể được tạo và sử dụng.
- Bảng lưu embedding và metadata tồn tại.
- Index được tạo theo cấu hình.
- Cột vector có đúng dimension.
- Migration chạy được trên database mới.
- Khởi động lại ApplicationContext không làm schema bị tạo lỗi hoặc mất dữ liệu.

Với pgvector, có thể dùng `JdbcTemplate` trong test để xác minh extension hoặc schema:

```java
@Autowired
JdbcTemplate jdbcTemplate;

@Test
void pgvectorExtensionIsAvailable() {
    String version = jdbcTemplate.queryForObject(
        "select extversion from pg_extension where extname = 'vector'",
        String.class);

    assertThat(version).isNotBlank();
}
```

Test này xác nhận extension đã được kích hoạt. Kiểm tra index hoặc tên bảng cụ thể cần khớp schema do PgVectorStore hoặc migration của ứng dụng tạo; không hardcode tên nội bộ nếu nó không phải hợp đồng ổn định của ứng dụng.

Dimension mismatch nên được kiểm tra bằng cách khởi tạo store với dimension khác embedding output và xác minh thao tác ghi thất bại theo hành vi backend. Không bắt lỗi rồi bỏ qua; lỗi này có thể làm toàn bộ ingestion production thất bại.

## 13. Kiểm tra persistence qua hai lần tạo store

Một test có thể tạo document bằng một instance store rồi truy xuất bằng instance mới dùng cùng database. Điều này giúp xác minh dữ liệu được lưu bền vững trong backend, không chỉ nằm trong cache của object đang chạy.

Quy trình:

1. Tạo `PgVectorStore` thứ nhất kết nối database container.
2. Ghi document có ID và metadata duy nhất.
3. Tạo instance thứ hai với cùng datasource và cấu hình embedding.
4. Search bằng instance thứ hai.
5. Xác minh document ID, nội dung và metadata.

Nếu ứng dụng dùng connection pool hoặc Spring singleton, có thể test bằng cách tạo lại `VectorStore` bean hoặc đóng/mở ApplicationContext theo cách phù hợp. Không nên suy luận persistence chỉ từ việc gọi `add()` rồi `similaritySearch()` trên cùng object nếu mục tiêu test là kiểm tra dữ liệu tồn tại độc lập với instance.

## 14. Cô lập dữ liệu giữa các test

Container dùng chung cho cả class giúp giảm thời gian khởi động, nhưng dữ liệu test có thể ảnh hưởng lẫn nhau nếu dùng ID cố định hoặc truy vấn không filter.

Các cách cô lập:

- Sinh ID có UUID hoặc test-specific prefix.
- Gắn `testId` vào metadata và giới hạn mọi assertion trong test đó.
- Dọn document đã tạo trong `@AfterEach` bằng ID đã biết.
- Dùng database/schema/collection riêng cho mỗi test suite nếu backend hỗ trợ.
- Không dùng `deleteAll()` trên store chia sẻ giữa các class.
- Không giả định thứ tự chạy test.

Ví dụ cleanup:

```java
private final List<String> insertedIds = new ArrayList<>();

@AfterEach
void cleanUp() {
    if (!insertedIds.isEmpty()) {
        vectorStore.delete(List.copyOf(insertedIds));
        insertedIds.clear();
    }
}
```

Sau mỗi lần `add`, test ghi ID vào `insertedIds`. Nếu một assertion thất bại trước cleanup, `@AfterEach` vẫn được JUnit gọi trong điều kiện test framework hoạt động bình thường. Có thể kết hợp database riêng cho class để cleanup toàn bộ dữ liệu khi container kết thúc.

## 15. Test chạy song song và container lifecycle

Khi bật parallel test execution, nhiều test có thể cùng dùng một database container. Nếu cùng tạo/xóa collection, migration hoặc index, chúng có thể tranh chấp.

Biện pháp:

- Dùng ID và metadata riêng cho từng test.
- Tránh chạy đồng thời các test thay đổi schema.
- Dùng resource lock nếu một test cần thao tác độc quyền.
- Tạo database/schema riêng theo worker hoặc test class nếu backend cho phép.
- Không khởi động nhiều container nặng không cần thiết.
- Cố định image version để kết quả ổn định.

`@Testcontainers` và `@Container` quản lý container theo lifecycle JUnit. Có thể dùng singleton container khi cần chia sẻ giữa nhiều class, nhưng phải tự quản lý lifecycle và bảo đảm không có test ghi đè dữ liệu của test khác. Chỉ bật container reuse trong môi trường local khi hiểu rõ dữ liệu cũ có thể còn lại; CI nên có môi trường sạch, tái lập được.

## 16. Kiểm thử với backend khác PostgreSQL

Nếu production dùng Qdrant, có thể dùng module Testcontainers tương ứng hoặc `GenericContainer` với image Qdrant. Với Milvus, Weaviate hoặc OpenSearch, cần khởi động các thành phần phụ thuộc theo tài liệu của image, có thể gồm nhiều container.

Nguyên tắc vẫn giống nhau:

1. Dùng đúng phiên bản backend gần production.
2. Chờ health check hoặc readiness endpoint trước khi khởi tạo client.
3. Cấu hình URL, port và credential động qua property registry.
4. Khởi tạo collection/index theo đúng cấu hình ứng dụng.
5. Ghi vector, search, filter, delete và kiểm tra metadata.
6. Dọn collection hoặc namespace do test tạo.

Không dùng kết quả test của pgvector để kết luận Qdrant có cùng semantics về filter, distance, score threshold hoặc delete. Các abstraction của Spring AI giúp thống nhất API ứng dụng, nhưng backend vẫn có đặc tính riêng.

## 17. Tách test vector store khỏi test embedding provider

Một test tích hợp vector store nên tập trung vào database và adapter của vector store. Dùng embedding deterministic giúp loại biến động do provider, mạng, quota hoặc thay đổi model.

Nên có một bộ test khác cho embedding integration nếu cần xác minh:

- API key và kết nối provider.
- Model ID và dimension thực tế.
- Batch embedding và giới hạn request.
- Token/usage, retry và rate limit.
- Nội dung đa ngôn ngữ và chất lượng vector.

Không gọi embedding API trả phí trong mỗi lần chạy unit/integration test thông thường. Có thể chạy một test smoke riêng theo lịch hoặc trên pipeline có credential, budget và kiểm soát rõ ràng.

## 18. Tích hợp Testcontainers với Spring AI RAG pipeline

Sau khi kiểm tra trực tiếp `VectorStore`, có thể kiểm tra `DocumentRetriever` hoặc `RetrievalAugmentationAdvisor` dùng cùng store thật. Test này xác minh cấu hình tích hợp của Spring AI, không chỉ API vector store.

Một test ở tầng retriever có thể:

1. Ghi document có metadata vào vector store container.
2. Khởi tạo `VectorStoreDocumentRetriever` với `topK` và filter.
3. Gọi `retrieve(Query)` với câu hỏi phù hợp.
4. Xác minh document được trả về và metadata không bị mất.
5. Xác minh filter tenant/version loại đúng candidate.

Nếu kiểm thử `RetrievalAugmentationAdvisor`, có thể dùng chat model giả để xác minh context được dựng từ document truy xuất. Khi mục tiêu là vector store, không cần gọi chat model thật; hãy tách test retrieval khỏi test generation để biết lỗi thuộc tầng nào.

Ví dụ cấu hình retriever:

```java
var retriever = VectorStoreDocumentRetriever.builder()
    .vectorStore(vectorStore)
    .topK(5)
    .build();

List<Document> documents = retriever.retrieve(
    new Query("Chính sách nghỉ phép năm"));
```

Package và builder của retriever cần theo phiên bản Spring AI trong dự án. Nếu phiên bản có filter expression, threshold hoặc post-processor, hãy test các tham số đó riêng vì chúng ảnh hưởng trực tiếp kết quả retrieval.

## 19. Kiểm thử migration và thay đổi schema

Schema vector store là một phần của ứng dụng. Nếu production dùng Flyway hoặc Liquibase, nên chạy migration trên database container sạch trong test.

Các tình huống cần kiểm tra:

- Database trống có thể chạy toàn bộ migration.
- Extension được tạo trước khi dùng kiểu vector.
- Bảng và index có dimension đúng.
- Metadata column hỗ trợ filter cần thiết.
- Migration chạy lại không làm mất dữ liệu.
- Upgrade từ schema phiên bản trước hoàn tất.
- Rollback hoặc quy trình khôi phục được xác định nếu migration thất bại.

Không chỉ kiểm tra migration file tồn tại. Test cần khởi tạo database thật từ trạng thái ban đầu và để migration tool thực thi. Với migration nâng cấp, tạo schema ở version cũ, thêm dữ liệu mẫu rồi nâng lên version mới và xác minh dữ liệu còn nguyên.

## 20. Test hiệu năng nhỏ và giới hạn diễn giải

Testcontainers có thể dùng để đo smoke performance hoặc phát hiện suy giảm lớn, nhưng không tự động tạo ra benchmark production đáng tin cậy. Container chạy trên máy CI có CPU, RAM, disk và network khác môi trường thật.

Có thể đo:

- Thời gian khởi tạo schema/index.
- Thời gian ghi batch document.
- Thời gian similarity search ở topK xác định.
- Thời gian filter metadata.
- Tỷ lệ lỗi và timeout.
- Mức sử dụng tài nguyên khi tăng số document.

Không dùng một lần chạy với vài chục document để tuyên bố throughput production. Benchmark cần dataset, số lượng vector, dimension, index, concurrency, warm-up và phần cứng được kiểm soát. Test tích hợp thông thường chỉ nên có ngưỡng rộng để phát hiện lỗi nghiêm trọng, không nên thất bại vì dao động vài mili giây trên CI.

## 21. Xử lý lỗi môi trường và độ ổn định CI

Testcontainers có thể thất bại trước khi test bắt đầu do Docker daemon không hoạt động, image không tải được, registry rate limit hoặc thiếu tài nguyên. Cần phân biệt lỗi môi trường với lỗi ứng dụng.

Một số thực hành:

- Pin image version và ưu tiên image có sẵn trong registry CI.
- Cache image nếu pipeline hỗ trợ.
- Đặt startup timeout phù hợp nhưng không quá dài.
- Ghi rõ container log khi khởi động thất bại.
- Chờ readiness/health check, không dùng sleep tùy ý.
- Dùng credential test không có quyền production.
- Không phụ thuộc database dùng chung hoặc dữ liệu của developer.
- Chạy test integration trong CI stage có Docker support.
- Nếu không có Docker, đánh dấu test bị skip theo điều kiện môi trường rõ ràng; không báo PASS giả.

## 22. Lỗi thường gặp

| Hiện tượng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Container không khởi động | Docker daemon, image hoặc registry lỗi | Kiểm tra runtime, pin image và xem container logs |
| `type vector does not exist` | Extension pgvector chưa được kích hoạt | Dùng image có pgvector và chạy `CREATE EXTENSION` qua migration/initializer |
| Lỗi dimension mismatch | Dimension store khác embedding output | Đồng bộ dimension trong model, schema và test fixture |
| Search trả document không mong muốn | Vector test không phân biệt, filter sai hoặc dữ liệu test cũ | Dùng vector deterministic, ID duy nhất và filter theo test ID |
| Test pass riêng nhưng fail khi chạy cả suite | Dữ liệu hoặc schema dùng chung, test phụ thuộc thứ tự | Cô lập dữ liệu và schema; bỏ giả định thứ tự |
| Metadata filter không hoạt động | Cú pháp filter hoặc kiểu metadata không được backend hỗ trợ | Test theo DSL/backend và kiểm tra mapping của Spring AI |
| Delete xong vẫn tìm thấy document | Eventual consistency hoặc delete sai ID | Kiểm tra API delete, chờ có giới hạn và xác minh trạng thái |
| Test rất chậm | Khởi động container nhiều lần hoặc gọi embedding provider | Chia sẻ container theo class và dùng embedding deterministic |
| CI không có Docker | Runner không hỗ trợ container runtime | Chuyển integration stage sang runner phù hợp hoặc dùng dịch vụ Testcontainers được hỗ trợ |
| Schema bị tạo hai lần | Migration và initializer cùng quản lý schema | Chọn một cơ chế sở hữu schema và test thứ tự khởi tạo |

## 23. Checklist triển khai

- [ ] Đã xác định mục tiêu cần kiểm tra có phụ thuộc backend vector thật không.
- [ ] Đã chọn đúng image và version gần production.
- [ ] Testcontainers dependency và JUnit extension đã được cấu hình.
- [ ] Container có readiness check và credential riêng cho test.
- [ ] Spring datasource/client nhận URL và port động từ container.
- [ ] Extension, schema, index và dimension được khởi tạo đúng.
- [ ] Embedding test double deterministic hoặc provider test riêng được chọn có chủ đích.
- [ ] Đã test add, similarity search, metadata filter và delete.
- [ ] Đã kiểm tra tenant isolation và metadata cần thiết.
- [ ] Dữ liệu test được cô lập bằng ID/schema/collection riêng.
- [ ] Test chạy song song không xóa hoặc ghi đè dữ liệu của nhau.
- [ ] Migration được kiểm tra trên database container sạch.
- [ ] Có phân biệt lỗi môi trường Docker với lỗi ứng dụng.
- [ ] Không dùng benchmark nhỏ để kết luận hiệu năng production.
- [ ] CI có môi trường container và không báo PASS giả khi test bị skip.

Testcontainers hữu ích khi cần kiểm tra hành vi thật của vector database như schema, extension, dimension, similarity search, metadata filter, persistence và delete. Với Spring AI, có thể khởi chạy đúng backend bằng container, cấp cấu hình động cho datasource/client và dùng embedding deterministic để test ổn định. Giữ unit test nhanh cho logic thuần, dùng integration test cho hợp đồng với backend thật và dành end-to-end test cho toàn pipeline RAG; cách phân tầng này giúp tìm lỗi đúng nơi mà vẫn kiểm soát được thời gian chạy và chi phí.
