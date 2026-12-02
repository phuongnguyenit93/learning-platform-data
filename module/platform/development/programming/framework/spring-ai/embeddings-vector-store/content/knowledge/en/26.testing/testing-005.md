# Kiểm thử kho dữ liệu thực bằng Testcontainers hoặc môi trường cô lập

VectorStore là lớp abstraction giúp ứng dụng Spring AI làm việc với nhiều backend, nhưng một unit test chỉ mock VectorStore không thể chứng minh Redis Search, PostgreSQL/PGvector hoặc một vector database thực sự lưu và truy vấn dữ liệu đúng. Các lỗi về extension, index, số chiều vector, kiểu metadata, filter expression, quyền truy cập và hành vi xóa chỉ xuất hiện khi chạy với backend thật.

Integration test nên kết nối tới một kho dữ liệu riêng, có thể tái tạo và có vòng đời được kiểm soát. Testcontainers cho phép khởi chạy dịch vụ trong container ngay trong test, còn một môi trường cô lập có thể là database/schema riêng hoặc dịch vụ dùng riêng cho test. Mục tiêu là kiểm tra hành vi thực của vector store mà không tác động tới dữ liệu phát triển hoặc production.

Trong module SPRING_AI_EMBEDDINGS_VECTOR_STORE, cần kiểm thử cả luồng Document → embedding → lưu trữ → similarity search, metadata filter và delete. Có thể thay EmbeddingModel bằng embedding giả xác định để kiểm tra backend ổn định, sau đó chạy một nhóm provider contract test riêng với model thật để xác nhận tích hợp bên ngoài.

## 1. Unit test và integration test kiểm tra những gì?

Mỗi tầng kiểm thử trả lời một nhóm câu hỏi khác nhau:

| Loại kiểm thử | Thành phần thật | Thành phần giả | Mục tiêu |
|---|---|---|---|
| Unit test service | Logic nghiệp vụ | EmbeddingModel, VectorStore | Kiểm tra điều phối, validation và xử lý lỗi |
| Adapter test | Mapping/configuration của adapter | Có thể giả network hoặc provider | Kiểm tra chuyển đổi Document, metadata và request |
| Vector store integration test | Redis/PGvector/vector database | Có thể giả EmbeddingModel | Kiểm tra schema, ghi, đọc, filter, delete |
| Provider contract test | Embedding provider và API thật | Có thể dùng kho dữ liệu test | Kiểm tra model, credentials, response và dimensions |
| End-to-end test | Các thành phần chính của ứng dụng | Chỉ giả những dịch vụ ngoài phạm vi | Kiểm tra ingestion và retrieval xuyên suốt |

Mock VectorStore hữu ích để kiểm tra service gọi đúng phương thức, nhưng không kiểm tra được index đã được tạo hay filter có chạy đúng trong Redis/PGvector. Ngược lại, integration test với backend thật không cần gọi API embedding bên ngoài trong mọi trường hợp; có thể dùng vector xác định để giảm chi phí và tránh test chập chờn.

Không gọi tất cả các test là integration test nếu chúng chỉ dùng mock. Tên test và báo cáo CI cần cho biết backend nào thực sự được khởi chạy.

## 2. Xác định phạm vi cần kiểm thử trên backend

Một bộ kiểm thử vector store nên xác minh các hành vi quan trọng:

- Ứng dụng kết nối và xác thực được với backend.
- Extension, module hoặc tính năng tìm kiếm cần thiết đã sẵn sàng.
- Index hoặc bảng vector được tạo đúng cấu hình.
- Document được ghi với ID, nội dung và metadata mong đợi.
- Vector có đúng số chiều và kiểu khoảng cách.
- Similarity search trả lại Document đã lưu.
- Metadata filter giới hạn đúng tập kết quả.
- Delete loại bỏ Document khỏi các truy vấn tiếp theo.
- Batch add và retry không làm phát sinh dữ liệu sai hoặc trùng.
- Lỗi schema, quyền và kết nối được biểu diễn rõ ràng.

Với một số backend, API chung VectorStore không cung cấp mọi thao tác quản trị hoặc đọc theo ID. Có thể dùng client quản trị riêng trong test để kiểm tra index hoặc schema, nhưng phần hành vi nghiệp vụ vẫn nên gọi qua VectorStore.

## 3. Nguyên tắc cô lập dữ liệu kiểm thử

Không dùng chung database hoặc index production cho integration test. Một test có thể xóa dữ liệu, tạo schema, thay đổi index hoặc ghi nội dung giả; chạy nhầm vào môi trường thật có thể gây mất dữ liệu.

Một môi trường test an toàn nên có:

1. Endpoint và credentials riêng.
2. Database, schema, index hoặc namespace dành riêng cho test.
3. Tài khoản chỉ có quyền cần thiết trong phạm vi test.
4. Dữ liệu giả, không chứa thông tin khách hàng hoặc bí mật thật.
5. ID hoặc prefix nhận diện test run.
6. Quy trình dọn dữ liệu sau test hoặc hủy container.
7. Cấu hình ngăn test tự động dùng endpoint production.

Nên kiểm tra profile và endpoint trước khi khởi tạo test context. Có thể yêu cầu biến môi trường như VECTOR_TEST_DATABASE_URL hoặc dùng endpoint được Testcontainers cung cấp; không fallback sang cấu hình mặc định của developer nếu thiếu biến bắt buộc.

## 4. Testcontainers hoạt động như thế nào?

Testcontainers điều khiển Docker để tạo dịch vụ thật cho test:

1. Test khai báo image và cấu hình container.
2. Testcontainers tải image nếu máy chưa có.
3. Container khởi động và chờ điều kiện sẵn sàng.
4. Test lấy host và port được ánh xạ động.
5. Spring Boot nhận các thuộc tính kết nối qua DynamicPropertySource.
6. Test chạy trên backend thật.
7. Container được dừng và tài nguyên test được thu hồi khi vòng đời kết thúc.

Port của container thường được ánh xạ động. Không giả định PostgreSQL luôn ở port 5432 hoặc Redis luôn ở port 6379 trên máy host. Hãy lấy port từ container API.

Testcontainers cần Docker hoặc một runtime tương thích mà môi trường chạy test hỗ trợ. Trên CI, cần cấu hình quyền truy cập Docker daemon và kiểm tra log container khi test không khởi động được.

## 5. Khai báo dependency cho integration test

Với Maven, ví dụ các dependency thường cần:

~~~xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-test</artifactId>
        <scope>test</scope>
    </dependency>

    <dependency>
        <groupId>org.testcontainers</groupId>
        <artifactId>junit-jupiter</artifactId>
        <scope>test</scope>
    </dependency>

    <dependency>
        <groupId>org.testcontainers</groupId>
        <artifactId>postgresql</artifactId>
        <scope>test</scope>
    </dependency>

    <dependency>
        <groupId>org.springframework.ai</groupId>
        <artifactId>spring-ai-starter-vector-store-pgvector</artifactId>
    </dependency>
</dependencies>
~~~

Import Spring AI BOM phù hợp với Spring Boot để quản lý phiên bản starter. Testcontainers cũng nên được quản lý bằng Testcontainers BOM hoặc dependency management mà dự án đang dùng; không trộn tùy tiện các phiên bản module.

Nếu kiểm thử Redis, thêm Redis vector store starter của Spring AI và client Redis tương thích với phiên bản integration. Nếu kiểm thử backend khác, dùng driver và Testcontainers module tương ứng.

Không đưa dependency Testcontainers vào runtime scope. Ứng dụng production không cần mang theo JUnit hoặc thư viện điều khiển container.

## 6. Khởi chạy PostgreSQL có pgvector bằng Testcontainers

Có thể dùng image PostgreSQL đã cài pgvector. Ví dụ sau sử dụng image pgvector/pgvector với PostgreSQL 16:

~~~java
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@Testcontainers
class PgVectorContainerSupport {

    @Container
    static final PostgreSQLContainer<?> POSTGRES =
        new PostgreSQLContainer<>("pgvector/pgvector:pg16")
            .withDatabaseName("vector_test")
            .withUsername("test")
            .withPassword("test")
            .withInitScript("db/init-pgvector.sql");
}
~~~

File src/test/resources/db/init-pgvector.sql có thể chứa:

~~~sql
CREATE EXTENSION IF NOT EXISTS vector;
~~~

Image phải chứa đúng phiên bản PostgreSQL và pgvector mà ứng dụng muốn kiểm thử. Hãy pin tag cụ thể, tránh dùng latest, để cùng một commit không chạy trên các phiên bản backend khác nhau theo thời điểm.

Lệnh CREATE EXTENSION phải chạy bằng tài khoản có quyền cần thiết. Nếu môi trường test dùng tài khoản runtime ít quyền hơn, nên tách bước khởi tạo schema khỏi bước kiểm tra quyền runtime.

## 7. Kết nối Spring Boot tới container

DynamicPropertySource đăng ký các thuộc tính kết nối sau khi container cung cấp endpoint:

~~~java
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;

@DynamicPropertySource
static void registerDatabaseProperties(
        DynamicPropertyRegistry registry) {

    registry.add("spring.datasource.url", POSTGRES::getJdbcUrl);
    registry.add("spring.datasource.username", POSTGRES::getUsername);
    registry.add("spring.datasource.password", POSTGRES::getPassword);
    registry.add(
        "spring.ai.vectorstore.pgvector.initialize-schema",
        () -> true
    );
    registry.add(
        "spring.ai.vectorstore.pgvector.dimensions",
        () -> 3
    );
}
~~~

Ví dụ dùng vector ba chiều để test nhanh với embedding giả. Trong ứng dụng thực, dimensions phải khớp số chiều mà EmbeddingModel tạo ra. Không sao chép giá trị 3 vào cấu hình production nếu model đang dùng có số chiều khác.

initialize-schema=true phù hợp với database rỗng dành riêng cho test. Nó cho phép integration tạo schema vector cần thiết. Trong production, schema thường được quản lý bằng migration hoặc bước triển khai có kiểm soát; không bật tự khởi tạo chỉ để làm test dễ chạy.

DynamicPropertySource phải nằm trong test class hoặc lớp hỗ trợ được Spring nhận diện. Bảo đảm container được khởi tạo trước khi Spring tạo datasource và vector store bean.

## 8. Kiểm thử PGvector với EmbeddingModel xác định

Khi mục tiêu là kiểm tra persistence và query của PGvector, có thể thay EmbeddingModel bằng mock trả vector cố định. Như vậy test vẫn dùng PostgreSQL/pgvector thật nhưng không gọi dịch vụ embedding bên ngoài.

Ví dụ cấu trúc test:

~~~java
import static org.mockito.ArgumentMatchers.anyList;
import static org.mockito.ArgumentMatchers.anyString;
import static org.mockito.Mockito.when;
import static org.assertj.core.api.Assertions.assertThat;

import java.util.List;
import java.util.Map;
import java.util.UUID;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.ai.document.Document;
import org.springframework.ai.embedding.EmbeddingModel;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.mock.mockito.MockBean;
import org.springframework.boot.test.context.SpringBootTest;

@SpringBootTest
class PgVectorStoreIntegrationTest extends PgVectorContainerSupport {

    @MockBean
    EmbeddingModel embeddingModel;

    @Autowired
    VectorStore vectorStore;

    private static final float[] TEST_VECTOR = {1.0f, 0.0f, 0.0f};

    @BeforeEach
    void configureEmbeddingModel() {
        when(embeddingModel.embed(anyString()))
            .thenReturn(TEST_VECTOR);

        when(embeddingModel.embed(anyList()))
            .thenAnswer(invocation -> {
                List<String> texts = invocation.getArgument(0);
                return texts.stream()
                    .map(text -> TEST_VECTOR.clone())
                    .toList();
            });
    }

    @Test
    void storesAndRetrievesDocument() {
        String id = UUID.randomUUID().toString();
        Document document = Document.builder()
            .id(id)
            .text("Refund requests can be submitted within seven days.")
            .metadata(Map.of("category", "policy"))
            .build();

        vectorStore.add(List.of(document));

        List<Document> results = vectorStore.similaritySearch(
            SearchRequest.builder()
                .query("refund request deadline")
                .topK(5)
                .build()
        );

        assertThat(results)
            .extracting(Document::getId)
            .contains(id);
    }
}
~~~

Đây là mẫu cấu trúc cho các phiên bản Spring Boot/Spring AI có MockBean và các overload EmbeddingModel.embed tương ứng. Tùy phiên bản, thay MockBean bằng MockitoBean và stub đúng overload mà VectorStore gọi. Khi nâng phiên bản, kiểm tra chữ ký API và bảo đảm mock trả một vector cho mỗi input.

Vector cố định giúp kiểm tra ghi/đọc, số chiều và filter, nhưng không kiểm tra chất lượng semantic ranking vì mọi văn bản nhận cùng vector. Không dùng kết quả test này để kết luận model embedding hoặc ranking tốt.

## 9. Kiểm thử metadata filter trên backend thật

Thêm nhiều Document có metadata khác nhau, sau đó dùng filter expression để xác nhận backend chỉ trả các Document thuộc tập được phép:

~~~java
@Test
void appliesMetadataFilter() {
    String policyId = UUID.randomUUID().toString();
    String faqId = UUID.randomUUID().toString();

    vectorStore.add(List.of(
        Document.builder()
            .id(policyId)
            .text("Refund policy allows requests within seven days.")
            .metadata(Map.of(
                "category", "policy",
                "tenantId", "tenant-a"
            ))
            .build(),
        Document.builder()
            .id(faqId)
            .text("Refund questions are answered by customer support.")
            .metadata(Map.of(
                "category", "faq",
                "tenantId", "tenant-a"
            ))
            .build()
    ));

    List<Document> results = vectorStore.similaritySearch(
        SearchRequest.builder()
            .query("refund")
            .topK(10)
            .filterExpression("category == 'policy'")
            .build()
    );

    assertThat(results)
        .extracting(Document::getId)
        .contains(policyId)
        .doesNotContain(faqId);
}
~~~

Để filter hoạt động, field phải được khai báo trong schema metadata của backend theo kiểu phù hợp. Với PGvector, kiểm tra cấu hình metadata filter của phiên bản Spring AI đang dùng; với Redis, khai báo MetadataField tương ứng như TAG hoặc NUMERIC. Không chỉ kiểm tra biểu thức trong unit test vì cú pháp và khả năng filter cuối cùng phụ thuộc backend.

Nếu test đa tenant, thêm ít nhất hai tenant và xác nhận truy vấn tenant A không trả dữ liệu tenant B. Giá trị tenant trong test phải được truyền từ ngữ cảnh xác thực hoặc service boundary giống cách ứng dụng thực thi.

## 10. Kiểm thử delete và vòng đời Document

Sau khi ghi Document, gọi delete theo ID rồi tìm kiếm lại:

~~~java
@Test
void deletesDocumentFromVectorStore() {
    String id = UUID.randomUUID().toString();
    Document document = Document.builder()
        .id(id)
        .text("Temporary test document for deletion.")
        .metadata(Map.of("testRun", "delete-test"))
        .build();

    vectorStore.add(List.of(document));
    vectorStore.delete(List.of(id));

    List<Document> results = vectorStore.similaritySearch(
        SearchRequest.builder()
            .query("temporary test document")
            .topK(10)
            .build()
    );

    assertThat(results)
        .extracting(Document::getId)
        .doesNotContain(id);
}
~~~

Không chỉ kiểm tra phương thức delete không ném exception. Cần xác nhận Document không còn xuất hiện trong kết quả truy vấn. Nếu backend có eventual consistency hoặc index cập nhật bất đồng bộ, dùng cơ chế chờ có giới hạn theo điều kiện thực tế thay vì Thread.sleep cố định.

Nếu xóa theo metadata hoặc sourceId, kiểm tra phạm vi xóa không chạm tới tài liệu của nguồn hoặc tenant khác.

## 11. Kiểm thử schema và số chiều vector

Số chiều vector của Document phải tương thích với schema index. Một cấu hình sai có thể khiến backend từ chối ghi hoặc query.

Các kiểm tra cần có:

- Extension/module vector đã sẵn sàng.
- Index hoặc bảng được tạo.
- Vector column có số chiều đúng.
- Distance metric và index algorithm đúng cấu hình.
- Metadata field cần filter đã được khai báo.
- Tài khoản runtime có quyền đọc/ghi/truy vấn.

Với PGvector, có thể dùng truy vấn SQL chỉ đọc để kiểm tra extension và schema trong test:

~~~sql
SELECT extname
FROM pg_extension
WHERE extname = 'vector';
~~~

Nếu cần kiểm tra dimension của cột vector, đọc thông tin schema hoặc catalog phù hợp với phiên bản PostgreSQL/pgvector. Không phụ thuộc vào tên bảng/cột mặc định nếu ứng dụng cho phép cấu hình schema riêng.

Test dimension mismatch nên xác nhận thao tác bị từ chối và lỗi được ghi nhận rõ. Không chỉ bắt mọi exception rồi coi test đã thành công; kiểm tra lỗi thực sự xuất phát từ cấu hình dimension và không làm hỏng dữ liệu đã ghi trước đó.

## 12. Kiểm thử Redis Search/Redis Stack

Khi backend là RedisVectorStore, container phải cung cấp tính năng vector search và các kiểu metadata mà ứng dụng dùng. Một Redis server chỉ có lệnh key/value cơ bản chưa đủ để kiểm thử Redis Search.

Có thể dùng GenericContainer với một image Redis Stack Server đã pin phiên bản:

~~~java
import org.testcontainers.containers.GenericContainer;
import org.testcontainers.utility.DockerImageName;

static final GenericContainer<?> REDIS =
    new GenericContainer<>(
        DockerImageName.parse(System.getProperty("redis.stack.image"))
    )
    .withExposedPorts(6379);
~~~

Truyền redis.stack.image từ cấu hình test/CI bằng một image có tag cụ thể đã được kiểm tra. Không để giá trị mặc định là latest, và không dùng một image Redis không có Search/JSON nếu integration yêu cầu các tính năng đó.

Đăng ký kết nối Spring Boot:

~~~java
@DynamicPropertySource
static void registerRedisProperties(DynamicPropertyRegistry registry) {
    registry.add("spring.data.redis.host", REDIS::getHost);
    registry.add(
        "spring.data.redis.port",
        () -> REDIS.getMappedPort(6379)
    );
    registry.add(
        "spring.ai.vectorstore.redis.initialize-schema",
        () -> true
    );
}
~~~

Tên thuộc tính và client type phải khớp phiên bản Spring Boot/Spring AI. Nếu Redis yêu cầu ACL hoặc TLS, test phải cấu hình đúng cả username/password hoặc chứng thư thay vì vô tình kiểm tra một môi trường không xác thực.

Các bước kiểm thử:

1. Xác nhận server có Search/Query Engine và JSON cần thiết.
2. Khởi tạo RedisVectorStore và tạo index.
3. Ghi Document với vector và metadata.
4. Chạy similarity search.
5. Kiểm tra filter TAG/NUMERIC/TEXT đã khai báo.
6. Xác minh ID và metadata trả về.
7. Xóa Document và xác minh kết quả không còn.

Có thể kiểm tra index bằng FT._LIST và FT.INFO qua redis-cli hoặc client quản trị tương ứng. Đây là kiểm tra backend cụ thể bổ sung cho test qua VectorStore.

## 13. Khi không dùng Testcontainers

Một số môi trường CI hoặc máy phát triển không có Docker. Vẫn có thể chạy integration test với dịch vụ cô lập được cấp riêng:

- PostgreSQL database riêng cho test.
- Schema PostgreSQL riêng cho mỗi pipeline run.
- Redis instance riêng hoặc key prefix/index riêng.
- Vector database project, collection hoặc namespace dành cho test.
- Dịch vụ chạy trong CI service container hoặc Docker Compose do pipeline quản lý.

Ứng dụng nên nhận endpoint qua biến môi trường hoặc profile test, ví dụ:

~~~yaml
spring:
  datasource:
    url: ${VECTOR_TEST_JDBC_URL}
    username: ${VECTOR_TEST_DB_USER}
    password: ${VECTOR_TEST_DB_PASSWORD}
~~~

Không đưa credentials vào source code hoặc commit file .env có secret. Nếu biến môi trường bắt buộc bị thiếu, test nên fail rõ ràng thay vì fallback sang database local hoặc production.

Môi trường cô lập phải có quy trình tạo và hủy rõ ràng. Nếu dùng dịch vụ dùng chung trong CI, cấp namespace/schema theo build ID và dọn sau khi job kết thúc.

## 14. Thiết kế fixture và dữ liệu test

Dữ liệu test nên nhỏ, dễ hiểu và đại diện cho các trường hợp nghiệp vụ:

| Document | Nội dung | Metadata |
|---|---|---|
| policy-refund | Điều kiện và thời hạn hoàn tiền | category=policy, language=vi |
| faq-refund | Câu hỏi thường gặp về hoàn tiền | category=faq, language=vi |
| manual-payment | Hướng dẫn thanh toán | category=manual, language=vi |
| policy-en | Refund policy in English | category=policy, language=en |

Fixture nên có:

- Một tài liệu khớp rõ truy vấn.
- Một tài liệu gần chủ đề nhưng không liên quan trực tiếp.
- Một tài liệu khác category để kiểm tra filter.
- Một tài liệu khác language hoặc tenant.
- Một trường hợp nội dung rỗng/metadata thiếu để kiểm tra validation ở tầng pipeline.
- ID ổn định trong test fixture hoặc ID UUID riêng cho mỗi test.

Không dùng dữ liệu ngẫu nhiên không kiểm soát khiến kết quả thay đổi giữa các lần chạy. Nếu test semantic ranking, dùng embedding model cố định và corpus cố định; nếu test chỉ persistence/filter, dùng vector giả xác định để không phụ thuộc model ngoài.

## 15. Tách embedding giả và embedding provider thật

Integration test của VectorStore cần kiểm tra backend. Một embedding giả có thể trả vector cố định để kiểm tra:

- Vector được ghi vào đúng schema.
- Document có thể được tìm lại.
- Metadata được lưu và filter.
- Delete hoạt động.
- Số chiều được kiểm soát.

Nhưng vector cố định không thể chứng minh semantic similarity đúng. Để đánh giá model thật, cần provider contract test riêng:

1. Đọc API key từ secret của CI hoặc môi trường test được bảo vệ.
2. Gọi model thật với một tập văn bản nhỏ.
3. Kiểm tra response không rỗng, số chiều và giá trị vector hợp lệ.
4. Ghi và tìm kiếm trên vector store cô lập.
5. Ghi nhận model/version và chi phí request nếu provider cung cấp.
6. Không chạy test này trong mọi unit test hoặc với dữ liệu nhạy cảm.

Có thể phân loại test theo tag, ví dụ vector-integration và embedding-provider-contract, để CI chạy theo lịch hoặc theo pipeline phù hợp. Test provider thật thường chậm hơn, có quota và chi phí; không để nó làm cho bộ test backend cơ bản phụ thuộc mạng Internet.

## 16. Kiểm thử thứ hạng similarity

Khi kiểm tra thứ hạng, cần dùng embedding có ý nghĩa và tập dữ liệu cố định. Một test chỉ xác nhận Document xuất hiện trong kết quả không chứng minh thứ hạng phù hợp.

Có thể xây dựng test:

1. Nạp hai tài liệu có nội dung liên quan mạnh/yếu tới query.
2. Tạo embedding bằng cùng model và cùng cấu hình.
3. Truy vấn topK đủ lớn để nhận cả hai tài liệu.
4. Xác nhận tài liệu liên quan mạnh có rank cao hơn theo tiêu chí đã chọn.
5. Ghi lại model version và corpus fixture.

Không khẳng định một thứ hạng tuyệt đối nếu model provider có thể thay đổi implementation phía máy chủ. Với provider không pin được version, dùng ngưỡng hoặc đánh giá metric trên tập query thay vì assert một thứ tự quá cứng.

Đánh giá Precision@K, Recall@K, MRR và nDCG trên tập query/qrels thuộc nhóm kiểm thử chất lượng retrieval. Integration test backend nên tập trung vào tính đúng của lưu trữ, filter và truy vấn theo cấu hình.

## 17. Kiểm thử batch, retry và dữ liệu một phần

Batch ingestion có thể thất bại sau khi backend đã ghi một phần dữ liệu. Test cần xác minh cách pipeline phục hồi:

- Ghi một batch có nhiều ID và xác định trạng thái sau khi một phần bị lỗi.
- Giả lập timeout sau khi backend đã nhận thao tác.
- Retry với ID ổn định và xác minh không có duplicate ngoài dự kiến.
- Đọc manifest hoặc trạng thái ingestion để xác định chunk đã hoàn tất.
- Chỉ ghi lại chunk chưa được xác minh.
- Không activate generation mới khi chunk bắt buộc còn thiếu.

Không giả định VectorStore.add(List<Document>) atomic trên mọi backend. Nếu muốn kiểm tra hành vi transaction, phải kiểm tra chính implementation và cách backend commit. Với các backend có semantics khác nhau, viết adapter-specific integration test.

## 18. Dọn dữ liệu và tránh test ảnh hưởng lẫn nhau

Có ba chiến lược phổ biến:

| Chiến lược | Cách dùng | Lưu ý |
|---|---|---|
| Container theo class/suite | Hủy toàn bộ database khi suite kết thúc | Nhanh hơn khởi động container cho từng test |
| Schema/index theo test run | Tạo namespace riêng theo build ID | Cần dọn schema/index sau job |
| ID riêng và delete theo fixture | Xóa từng Document đã tạo | Phải dọn cả khi test thất bại |

Không dựa hoàn toàn vào transaction rollback của test để dọn vector store. Tùy implementation, vector store có thể dùng connection hoặc transaction khác với transaction của test method. Hãy xác minh transaction boundary hoặc dùng database/container riêng để hủy toàn bộ sau test.

Khi chạy test song song:

- Dùng ID UUID hoặc prefix duy nhất.
- Không để hai test cùng tạo/xóa một index.
- Dùng schema/database riêng nếu test thay đổi schema.
- Không chạy cleanup toàn index trong AfterEach khi test khác còn sử dụng.
- Giữ container dùng chung chỉ khi dữ liệu và schema được cô lập an toàn.

## 19. Kiểm thử quyền và cấu hình môi trường

Kiểm tra backend bằng tài khoản runtime có quyền tương đương production:

- Có thể kết nối và xác thực.
- Có quyền ghi và truy vấn dữ liệu cần thiết.
- Có quyền đọc metadata cần thiết.
- Không có quyền quản trị ngoài phạm vi nếu ứng dụng không cần.
- Quyền tạo index/schema được tách riêng nếu kiến trúc yêu cầu.

Với Redis, kiểm tra ACL command và key pattern; với PostgreSQL, kiểm tra database role, schema/table privileges và quyền extension; với dịch vụ quản lý, kiểm tra API key, project và collection.

Test quyền nên có trường hợp âm: tài khoản thiếu quyền phải nhận lỗi rõ ràng. Không bỏ qua lỗi NOPERM hoặc permission denied bằng cách dùng tài khoản admin cho toàn bộ test.

## 20. Chờ backend sẵn sàng và tránh test chập chờn

Container ở trạng thái running chưa chắc đã sẵn sàng nhận truy vấn. PostgreSQL có thể chưa hoàn tất init script; Redis Search có thể chưa tạo index; ứng dụng có thể kết nối trước khi extension được cài.

Nên:

- Dùng wait strategy phù hợp với image và dịch vụ.
- Chạy health/readiness check trước khi khởi tạo Spring context nếu cần.
- Kiểm tra extension hoặc module trước khi ghi.
- Chờ index sẵn sàng theo điều kiện thực tế.
- Dùng retry có giới hạn cho thao tác kiểm tra readiness.
- Thu thập log container khi startup hoặc query thất bại.

Không dùng Thread.sleep cố định để đoán backend đã sẵn sàng. Một khoảng chờ quá ngắn làm test chập chờn; quá dài làm suite chậm. Chờ một điều kiện có thể quan sát và đặt timeout tối đa.

## 21. Chạy integration test trong CI

Một pipeline CI có thể chia thành các nhóm:

1. Unit tests chạy nhanh, không cần Docker.
2. Backend integration tests khởi chạy PostgreSQL/PGvector hoặc Redis Stack bằng Testcontainers.
3. Provider contract tests chạy theo lịch hoặc khi thay cấu hình model, dùng secret được bảo vệ.
4. Retrieval benchmark chạy trên corpus/query set đã version hóa.

CI cần lưu:

- Phiên bản image container.
- Phiên bản Spring Boot, Spring AI và Testcontainers.
- Log backend khi test fail.
- Kết quả test và thời gian chạy.
- Phiên bản fixture/schema.
- Model/provider version đối với contract test.

Nếu CI không hỗ trợ Docker, dùng dịch vụ test riêng do pipeline cấp phát. Không thay bằng endpoint development hoặc production để cho test chạy.

## 22. Lỗi thường gặp khi kiểm thử vector store

| Biểu hiện | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Container không khởi động | Docker daemon không sẵn sàng hoặc image không tải được | Kiểm tra Docker, quyền và image tag |
| PostgreSQL không có kiểu vector | Extension pgvector chưa được cài hoặc chưa tạo | Dùng image có pgvector và chạy CREATE EXTENSION |
| Redis không nhận lệnh FT | Image Redis không có Search/Query Engine | Dùng Redis Stack hoặc image tương thích |
| Spring không kết nối container | Dynamic properties đăng ký sai hoặc container chưa start | Kiểm tra Container và DynamicPropertySource |
| Dimension mismatch | Cấu hình index khác số chiều embedding | Đồng bộ dimensions với test model |
| Filter không hoạt động | Field chưa khai báo hoặc sai kiểu | Kiểm tra schema metadata và expression |
| Test pass riêng nhưng fail khi chạy suite | Dữ liệu hoặc index dùng chung | Tạo ID/schema riêng và cô lập cleanup |
| Test delete vẫn thấy Document | Delete chưa hoàn tất hoặc query dùng index cũ | Xác minh backend và chờ điều kiện nhất quán |
| Kết quả ranking không ổn định | Model, dữ liệu hoặc index thay đổi | Pin model/corpus hoặc dùng test vector xác định |
| CI timeout | Pull image chậm, startup chậm hoặc backend quá tải | Cache image, tăng timeout hợp lý và kiểm tra log |
| Test chạy nhầm database | Profile hoặc biến môi trường fallback | Fail fast nếu endpoint test chưa được cấu hình |

## 23. Quy trình integration test end-to-end

~~~mermaid
flowchart TD
    A["Chọn backend và image có phiên bản cố định"] --> B["Khởi động container hoặc môi trường riêng"]
    B --> C["Chờ health/readiness"]
    C --> D["Cài extension và khởi tạo schema/index"]
    D --> E["Cấu hình Spring bằng endpoint test"]
    E --> F["Cấp embedding xác định"]
    F --> G["Ghi Document có ID và metadata"]
    G --> H["Đọc lại bằng similarity search"]
    H --> I["Kiểm tra filter, dimensions và nội dung"]
    I --> J["Kiểm tra delete và hành vi retry"]
    J --> K["Thu thập log và kết quả"]
    K --> L["Dọn dữ liệu hoặc hủy môi trường"]
~~~

Thực hiện theo thứ tự:

1. Chọn đúng backend và image/version cần hỗ trợ.
2. Khởi chạy container hoặc cấp môi trường test riêng.
3. Chờ backend sẵn sàng.
4. Tạo extension, schema hoặc index.
5. Đăng ký endpoint và credentials vào Spring test context.
6. Dùng embedding giả xác định cho test backend.
7. Ghi Document và xác minh nội dung/metadata.
8. Chạy filter, delete, dimension và batch tests.
9. Chạy provider contract test riêng nếu cần xác minh model thật.
10. Thu thập log, dọn dữ liệu và hủy môi trường.

## 24. Checklist trước khi chấp nhận integration test

- Test kết nối tới backend thật, không mock VectorStore.
- Backend và image được pin phiên bản.
- Môi trường test có endpoint và credentials riêng.
- Không thể fallback sang production.
- PostgreSQL có extension pgvector hoặc Redis có Search/JSON theo yêu cầu.
- Schema/index được khởi tạo và xác minh.
- Dimensions khớp embedding test model.
- Có test ghi và tìm lại Document.
- Có test metadata filter.
- Có test delete và kiểm tra kết quả sau xóa.
- Có test lỗi schema/quyền hoặc dimension.
- Batch/retry được kiểm tra theo semantics của backend.
- Dữ liệu và index được cô lập giữa các test.
- Cleanup hoạt động cả khi test thất bại.
- Provider thật được kiểm thử riêng, có kiểm soát secret/quota.
- CI lưu log backend và phiên bản cấu hình khi lỗi.

## 25. Nguyên tắc áp dụng

Khi kiểm thử kho dữ liệu thực bằng Testcontainers hoặc môi trường cô lập:

1. Dùng backend thật để xác minh hành vi persistence, index, filter và delete.
2. Dùng Testcontainers khi môi trường có Docker và cần vòng đời test tự quản lý.
3. Dùng database/schema/namespace riêng khi CI cấp dịch vụ test bên ngoài.
4. Không kết nối test tự động tới dữ liệu production.
5. Pin image, extension và phiên bản backend.
6. Dùng embedding xác định để kiểm tra backend; kiểm tra model thật bằng contract test riêng.
7. Xác minh cả nội dung, ID, metadata, dimensions và filter.
8. Không giả định batch write atomic, delete đồng bộ hoặc transaction rollback bao phủ mọi backend.
9. Cô lập dữ liệu và cleanup an toàn khi chạy song song.
10. Thu thập log backend và cấu hình phiên bản để tái hiện lỗi.

Testcontainers hoặc một môi trường cô lập giúp kiểm tra những hành vi mà mock không thể xác nhận. Khi chạy Spring AI với PostgreSQL/PGvector, Redis Search hoặc vector database thật, đội phát triển có thể phát hiện sớm lỗi schema, dimensions, filter, quyền và vòng đời dữ liệu. Kết hợp test backend với embedding xác định và provider contract test riêng sẽ tạo một bộ kiểm thử đáng tin cậy, có thể tái chạy trên máy phát triển lẫn CI.
