# Cấu hình nhiều EmbeddingModel và VectorStore bằng Qualifier

Một ứng dụng Spring AI có thể cần nhiều mô hình embedding và nhiều kho vector cùng lúc. Ví dụ, hệ thống hỗ trợ khách hàng tìm trong kho hướng dẫn kỹ thuật, còn chức năng tra cứu sản phẩm tìm trong catalog. Hai chức năng có thể dùng mô hình embedding khác nhau, cách chia chunk khác nhau, metadata khác nhau và bảng vector riêng.

Trong Spring, các đối tượng `EmbeddingModel` và `VectorStore` đều được đăng ký dưới dạng bean. Khi chỉ có một bean cho mỗi kiểu, Spring có thể tự tiêm bean đó. Khi có nhiều bean cùng kiểu, Spring không thể tự biết bean nào phù hợp và có thể báo `NoUniqueBeanDefinitionException`. `@Qualifier` cho phép đặt tên vai trò của từng bean và chọn đúng bean tại điểm tiêm phụ thuộc.

Bài này trình bày cách khai báo nhiều bean, liên kết mỗi `VectorStore` với đúng `EmbeddingModel`, rồi tiêm chúng vào service bằng constructor. Ví dụ dùng OpenAI Embeddings và PostgreSQL với PGvector; nguyên tắc qualifier áp dụng tương tự cho các provider và vector store khác được Spring AI hỗ trợ.

## 1. Hiểu quan hệ giữa EmbeddingModel và VectorStore

`EmbeddingModel` chuyển văn bản thành vector số. `VectorStore` quản lý việc lưu tài liệu, embedding và metadata, đồng thời cung cấp thao tác tìm kiếm tương đồng. Trong Spring AI, một vector store thường được cấu hình với một `EmbeddingModel`; khi thêm tài liệu hoặc tìm kiếm bằng câu truy vấn, vector store sử dụng mô hình đó để tạo embedding tương ứng.

Vì vậy, khi một ứng dụng có nhiều mô hình và nhiều vector store, cần xác định rõ cặp nào đi cùng nhau:

| Nghiệp vụ | EmbeddingModel | VectorStore | Mục đích |
|---|---|---|---|
| Tìm hướng dẫn hỗ trợ | `supportEmbeddingModel` | `supportVectorStore` | Truy xuất quy trình, hướng dẫn và tài liệu xử lý sự cố |
| Tìm catalog | `catalogEmbeddingModel` | `catalogVectorStore` | Truy xuất mô tả, đặc điểm và thông tin sản phẩm |

Mỗi cặp cần giữ nhất quán trong cả lúc nạp dữ liệu và lúc truy vấn. Nếu tài liệu được tạo embedding bằng mô hình A nhưng câu hỏi lại được tạo embedding bằng mô hình B, hai vector có thể thuộc những không gian biểu diễn khác nhau. Việc chúng có cùng số chiều cũng không làm cho hai không gian đó tương thích.

Ngoài mô hình, cần kiểm tra số chiều vector, độ đo khoảng cách, cách chuẩn hóa văn bản, cách chia chunk và metadata. Với PGvector, số chiều khai báo trong cấu hình bảng phải khớp số chiều mà mô hình tạo ra. Nếu hai mô hình có số chiều khác nhau, nên dùng bảng vector riêng có cấu hình tương ứng.

## 2. Vì sao cần Qualifier?

Giả sử Spring container có hai bean kiểu `EmbeddingModel`:

```java
@Bean("supportEmbeddingModel")
EmbeddingModel supportEmbeddingModel(...) {
    // Tạo mô hình embedding phục vụ tài liệu hỗ trợ.
}

@Bean("catalogEmbeddingModel")
EmbeddingModel catalogEmbeddingModel(...) {
    // Tạo mô hình embedding phục vụ catalog.
}
```

Nếu một service yêu cầu `EmbeddingModel` mà không chỉ rõ bean, Spring thấy có hai ứng viên và không thể quyết định. `@Qualifier` giải quyết sự mơ hồ bằng cách chỉ rõ tên bean:

```java
@Service
class SupportIngestionService {

    private final EmbeddingModel embeddingModel;

    SupportIngestionService(
            @Qualifier("supportEmbeddingModel") EmbeddingModel embeddingModel) {
        this.embeddingModel = embeddingModel;
    }
}
```

Tên truyền vào `@Qualifier` phải khớp với qualifier hoặc tên bean đã đăng ký. Với `@Bean("supportEmbeddingModel")`, tên đó là định danh dễ đọc và ổn định để các thành phần khác tham chiếu. Nên ưu tiên constructor injection để phụ thuộc của service được thể hiện rõ và có thể kiểm tra khi khởi tạo.

Nếu có nhiều bean cùng kiểu mà không chỉ rõ qualifier, Spring có thể báo lỗi khi khởi tạo context. `@Primary` có thể đánh dấu một bean mặc định cho các điểm tiêm không chỉ định qualifier, nhưng không thay thế việc chọn rõ bean ở những service cần một cấu hình cụ thể.

## 3. Khai báo nhiều EmbeddingModel

Ví dụ dưới đây tạo hai `EmbeddingModel` từ cùng một `OpenAiApi` đã được Spring AI cấu hình. Mỗi bean dùng một model ID riêng. Cách tạo cụ thể phụ thuộc provider; điểm quan trọng là mỗi phương thức `@Bean` trả về một instance có cấu hình xác định và có tên riêng.

```java
import org.springframework.ai.document.MetadataMode;
import org.springframework.ai.embedding.EmbeddingModel;
import org.springframework.ai.openai.OpenAiEmbeddingModel;
import org.springframework.ai.openai.OpenAiEmbeddingOptions;
import org.springframework.ai.openai.api.OpenAiApi;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class EmbeddingModelsConfiguration {

    @Bean("supportEmbeddingModel")
    EmbeddingModel supportEmbeddingModel(OpenAiApi openAiApi) {
        return new OpenAiEmbeddingModel(
                openAiApi,
                MetadataMode.EMBED,
                OpenAiEmbeddingOptions.builder()
                        .model("text-embedding-3-small")
                        .build());
    }

    @Bean("catalogEmbeddingModel")
    EmbeddingModel catalogEmbeddingModel(OpenAiApi openAiApi) {
        return new OpenAiEmbeddingModel(
                openAiApi,
                MetadataMode.EMBED,
                OpenAiEmbeddingOptions.builder()
                        .model("text-embedding-3-large")
                        .build());
    }
}
```

Trong ví dụ, hai bean dùng chung client `OpenAiApi` và thông tin xác thực, nhưng có model ID khác nhau. `text-embedding-3-small` thường trả về 1.536 chiều và `text-embedding-3-large` mặc định trả về 3.072 chiều. Nếu cấu hình tùy chọn `dimensions` ở provider, phải dùng chính số chiều được yêu cầu đó khi tạo bảng vector.

Khai báo API key bên ngoài mã nguồn, chẳng hạn qua biến môi trường và cấu hình Spring Boot:

```yaml
spring:
  ai:
    openai:
      api-key: ${OPENAI_API_KEY}
```

Đoạn cấu hình trên giả định ứng dụng dùng OpenAI starter và auto-configuration cung cấp `OpenAiApi`. Nếu các mô hình cần endpoint, tài khoản hoặc API key khác nhau, hãy khai báo các client provider riêng có tên rõ ràng rồi tiêm client tương ứng vào từng phương thức tạo `EmbeddingModel`. Không đặt khóa bí mật trực tiếp trong mã nguồn hoặc file cấu hình được commit.

Constructor và package của lớp provider có thể thay đổi theo phiên bản Spring AI. Hãy dùng Spring AI BOM để đồng bộ phiên bản starter, sau đó đối chiếu chữ ký constructor của provider trong phiên bản dự án đang dùng. Nguyên tắc đặt tên bean và tiêm bằng `@Qualifier` không phụ thuộc vào provider cụ thể.

## 4. Tạo nhiều VectorStore và ghép đúng EmbeddingModel

Mỗi vector store cần nhận đúng mô hình embedding qua tham số có `@Qualifier`. Với PGvector, ví dụ sau tạo hai bảng độc lập. Bảng hỗ trợ lưu vector 1.536 chiều, còn bảng catalog lưu vector 3.072 chiều.

```java
import org.springframework.ai.embedding.EmbeddingModel;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.ai.vectorstore.pgvector.PgVectorStore;
import org.springframework.ai.vectorstore.pgvector.PgVectorStore.PgDistanceType;
import org.springframework.ai.vectorstore.pgvector.PgVectorStore.PgIndexType;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.jdbc.core.JdbcTemplate;

@Configuration
class VectorStoresConfiguration {

    @Bean("supportVectorStore")
    VectorStore supportVectorStore(
            JdbcTemplate jdbcTemplate,
            @Qualifier("supportEmbeddingModel") EmbeddingModel embeddingModel) {

        return PgVectorStore.builder(jdbcTemplate, embeddingModel)
                .vectorTableName("support_vectors")
                .dimensions(1536)
                .distanceType(PgDistanceType.COSINE_DISTANCE)
                .indexType(PgIndexType.HNSW)
                .initializeSchema(true)
                .build();
    }

    @Bean("catalogVectorStore")
    VectorStore catalogVectorStore(
            JdbcTemplate jdbcTemplate,
            @Qualifier("catalogEmbeddingModel") EmbeddingModel embeddingModel) {

        return PgVectorStore.builder(jdbcTemplate, embeddingModel)
                .vectorTableName("catalog_vectors")
                .dimensions(3072)
                .distanceType(PgDistanceType.COSINE_DISTANCE)
                .indexType(PgIndexType.HNSW)
                .initializeSchema(true)
                .build();
    }
}
```

`@Qualifier` ở tham số `embeddingModel` bảo đảm `supportVectorStore` luôn dùng `supportEmbeddingModel`, còn `catalogVectorStore` luôn dùng `catalogEmbeddingModel`. Hai bean `VectorStore` cũng có tên riêng để service có thể chọn đúng kho dữ liệu.

Ví dụ dùng một `JdbcTemplate` vì hai bảng nằm trong cùng PostgreSQL database. Có thể dùng datasource riêng nếu hai kho vector cần tách biệt về hạ tầng hoặc quyền truy cập. Trong trường hợp đó, hãy đặt tên các bean `DataSource`/`JdbcTemplate` và tiêm chúng bằng qualifier tương tự.

Các tùy chọn như `vectorTableName`, `dimensions`, `distanceType`, `indexType` và `initializeSchema` cần được kiểm tra với phiên bản PGvector integration đang sử dụng. Dự án phải có PostgreSQL JDBC driver, PGvector extension và starter/dependency tương ứng. Nếu hệ thống quản lý schema bằng Flyway hoặc Liquibase, cân nhắc để migration tạo bảng và đặt `initializeSchema(false)` thay vì để ứng dụng tự khởi tạo schema ở môi trường production.

## 5. Tiêm VectorStore vào service

Thông thường, service tìm kiếm chỉ cần nhận `VectorStore`. Vector store đã được ghép với embedding model nên service không cần tự tạo vector truy vấn bằng một `EmbeddingModel` khác.

```java
import java.util.List;
import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.stereotype.Service;

@Service
class SupportSearchService {

    private final VectorStore vectorStore;

    SupportSearchService(
            @Qualifier("supportVectorStore") VectorStore vectorStore) {
        this.vectorStore = vectorStore;
    }

    List<Document> search(String question) {
        SearchRequest request = SearchRequest.builder()
                .query(question)
                .topK(5)
                .build();
        return vectorStore.similaritySearch(request);
    }
}
```

Service cho catalog có cấu trúc tương tự, nhưng tiêm `@Qualifier("catalogVectorStore")`. Mỗi service vì thế tìm trong đúng bảng và dùng đúng embedding model đã gắn với bảng đó.

Nếu một thành phần thực sự cần gọi `EmbeddingModel` trực tiếp, ví dụ để tạo embedding cho một quy trình xử lý riêng, hãy tiêm đúng model bằng qualifier:

```java
@Service
class CatalogVectorInspectionService {

    private final EmbeddingModel embeddingModel;
    private final VectorStore vectorStore;

    CatalogVectorInspectionService(
            @Qualifier("catalogEmbeddingModel") EmbeddingModel embeddingModel,
            @Qualifier("catalogVectorStore") VectorStore vectorStore) {
        this.embeddingModel = embeddingModel;
        this.vectorStore = vectorStore;
    }
}
```

Chỉ nên tiêm cả hai khi service có nhu cầu rõ ràng với cả hai abstraction. Nếu mục đích chỉ là thêm tài liệu hoặc tìm kiếm tương đồng, gọi API của `VectorStore` giúp giữ quy trình embedding nhất quán.

## 6. Dùng Primary và Qualifier đúng chỗ

`@Primary` đánh dấu bean được ưu tiên khi Spring cần chọn một ứng viên mặc định trong số nhiều bean cùng kiểu. Ví dụ, nếu phần lớn ứng dụng dùng `supportVectorStore`, có thể đánh dấu bean đó là primary:

```java
@Bean("supportVectorStore")
@Primary
VectorStore supportVectorStore(...) {
    // Cấu hình kho vector hỗ trợ.
}
```

Điểm tiêm không có qualifier sẽ nhận bean primary. Điểm tiêm có `@Qualifier("catalogVectorStore")` vẫn chọn catalog store. Dù vậy, với những service gắn chặt với một nghiệp vụ, nên ghi rõ qualifier ngay ở constructor để ý định không phụ thuộc vào lựa chọn mặc định toàn ứng dụng.

Không cần đánh dấu `@Primary` nếu mọi điểm tiêm đều chọn bean tường minh. Tránh đặt nhiều bean primary cho cùng một kiểu, vì điều đó lại tạo ra sự mơ hồ.

## 7. Tổ chức tên bean và qualifier theo nghiệp vụ

Tên bean nên thể hiện vai trò sử dụng thay vì tên kỹ thuật chung chung như `model1`, `model2`, `storeA` hoặc `storeB`. Cách đặt tên theo nghiệp vụ giúp người đọc nhận ra mối liên hệ giữa service, embedding model và vector store.

| Bean | Tên gợi ý | Nơi sử dụng |
|---|---|---|
| Embedding model hỗ trợ | `supportEmbeddingModel` | `supportVectorStore`, pipeline nạp tài liệu hỗ trợ |
| Vector store hỗ trợ | `supportVectorStore` | `SupportSearchService`, `SupportIngestionService` |
| Embedding model catalog | `catalogEmbeddingModel` | `catalogVectorStore`, pipeline nạp catalog |
| Vector store catalog | `catalogVectorStore` | `CatalogSearchService`, `CatalogIngestionService` |

Với hệ thống có nhiều miền nghiệp vụ hơn, có thể tạo custom qualifier annotation để tránh lặp chuỗi tên và tăng khả năng kiểm tra lúc biên dịch. Ví dụ:

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;
import org.springframework.beans.factory.annotation.Qualifier;

@Target({ElementType.FIELD, ElementType.PARAMETER, ElementType.METHOD, ElementType.TYPE})
@Retention(RetentionPolicy.RUNTIME)
@Qualifier
public @interface SupportKnowledgeBase {
}
```

Có thể đặt annotation này trên phương thức `@Bean` tạo store và dùng nó tại tham số constructor. Nếu chọn cách này, hãy áp dụng thống nhất cho các bean cùng một miền nghiệp vụ; không trộn nhiều quy ước đặt tên mà không có lý do.

## 8. Cấu hình ứng dụng và các điểm cần kiểm tra

Để ví dụ hoạt động, ứng dụng cần đồng bộ phiên bản Spring AI qua BOM và khai báo các dependency tương ứng. Với Maven, tên starter thường dùng trong dòng Spring AI 1.x là:

```xml
<dependencies>
    <dependency>
        <groupId>org.springframework.ai</groupId>
        <artifactId>spring-ai-starter-model-openai</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.ai</groupId>
        <artifactId>spring-ai-starter-vector-store-pgvector</artifactId>
    </dependency>
    <dependency>
        <groupId>org.postgresql</groupId>
        <artifactId>postgresql</artifactId>
        <scope>runtime</scope>
    </dependency>
</dependencies>
```

Tên artifact và cách khai báo BOM có thể thay đổi theo phiên bản Spring AI. Hãy dùng tài liệu của đúng release mà dự án chọn; không trộn starter hoặc module từ nhiều phiên bản.

Trước khi chạy, kiểm tra các điều kiện sau:

- PostgreSQL đã cài và bật extension `vector` của PGvector.
- `DataSource` trỏ đúng database; tài khoản ứng dụng có quyền cần thiết với các bảng vector.
- Số chiều trong cấu hình từng bảng khớp với số chiều embedding model thực tế.
- Tên bảng của các vector store khác nhau nếu chúng có schema hoặc số chiều khác nhau.
- Mỗi service nạp dữ liệu và service truy vấn dùng cùng một cặp model/store.
- Các bộ lọc metadata và quy tắc phân quyền được áp dụng nhất quán cho từng kho dữ liệu.
- API key và endpoint lấy từ secret hoặc biến môi trường, không lưu trong repository.

Nếu Spring Boot báo `NoUniqueBeanDefinitionException`, kiểm tra các tham số constructor hoặc phương thức `@Bean` đang tiêm kiểu `EmbeddingModel` hay `VectorStore` mà chưa có qualifier. Nếu báo không tìm thấy bean, kiểm tra tên qualifier, component scan, cấu hình `@Configuration` và điều kiện auto-configuration của starter.

## 9. Kiểm thử việc ghép đúng bean

Không chỉ kiểm tra ứng dụng khởi động thành công. Cần xác nhận từng service nhận đúng vector store, và mỗi vector store được cấu hình với embedding model dự kiến. Có thể kiểm tra context bằng Spring Boot test, sau đó thực hiện truy xuất trên dữ liệu mẫu riêng của từng kho.

Một bài kiểm tra tích hợp nên xác minh các điểm sau:

1. Spring context khởi tạo được khi có nhiều bean `EmbeddingModel` và `VectorStore`.
2. `SupportSearchService` nhận `supportVectorStore`; `CatalogSearchService` nhận `catalogVectorStore`.
3. Tài liệu được thêm qua support store xuất hiện trong truy vấn support và không bị ghi nhầm sang catalog store.
4. Truy vấn catalog sử dụng đúng model, đúng bảng và đúng số chiều đã cấu hình.
5. Bộ lọc metadata và quyền truy cập không cho phép một nghiệp vụ đọc dữ liệu của nghiệp vụ khác.

Ví dụ kiểm tra bean theo qualifier trong test:

```java
@SpringBootTest
class VectorStoreConfigurationTest {

    @Autowired
    @Qualifier("supportEmbeddingModel")
    EmbeddingModel supportEmbeddingModel;

    @Autowired
    @Qualifier("catalogEmbeddingModel")
    EmbeddingModel catalogEmbeddingModel;

    @Autowired
    @Qualifier("supportVectorStore")
    VectorStore supportVectorStore;

    @Autowired
    @Qualifier("catalogVectorStore")
    VectorStore catalogVectorStore;

    @Test
    void shouldCreateAllNamedBeans() {
        assertNotNull(supportEmbeddingModel);
        assertNotNull(catalogEmbeddingModel);
        assertNotNull(supportVectorStore);
        assertNotNull(catalogVectorStore);
        assertNotSame(supportEmbeddingModel, catalogEmbeddingModel);
        assertNotSame(supportVectorStore, catalogVectorStore);
    }
}
```

Kiểm tra trên xác nhận các bean có mặt và là những instance riêng. Nó chưa chứng minh provider trả đúng vector hoặc truy xuất đúng dữ liệu; cần thêm integration test với PostgreSQL/PGvector và embedding provider, hoặc dùng test double khi chỉ kiểm tra wiring của Spring context.

## 10. Những lỗi cấu hình thường gặp

- **Quên qualifier khi tiêm kiểu có nhiều bean:** Spring không chọn được ứng viên và báo `NoUniqueBeanDefinitionException`.
- **Đặt qualifier sai tên:** tên trong `@Qualifier` không khớp tên bean hoặc custom qualifier trên bean.
- **Ghép nhầm model với store:** model dùng khi nạp dữ liệu khác model dùng khi truy vấn, làm giảm hoặc phá vỡ ý nghĩa so sánh vector.
- **Khai báo sai số chiều:** số chiều trong PGvector không khớp đầu ra của embedding model, dẫn đến lỗi khi ghi hoặc tìm kiếm.
- **Dùng chung bảng cho các mô hình khác không gian vector:** cùng số chiều không có nghĩa vector được tạo bởi các model khác nhau có thể so sánh trực tiếp.
- **Để auto-configuration tạo bean ngoài dự kiến:** khi tự khai báo nhiều bean, cần xem điều kiện auto-configuration của phiên bản Spring AI đang dùng và đặt qualifier rõ ràng cho các điểm tiêm.
- **Dùng `@Primary` để che mọi điểm tiêm mơ hồ:** service có thể vô tình dùng bean mặc định dù nghiệp vụ yêu cầu store khác.
- **Không tái lập chỉ mục sau khi đổi model:** thay model, số chiều hoặc cách tiền xử lý có thể yêu cầu tạo lại embedding và dữ liệu vector.

Khi thay đổi embedding model, hãy xem đó là thay đổi định dạng dữ liệu của kho vector. Ghi nhận model ID, phiên bản, số chiều và cách tiền xử lý trong cấu hình hoặc metadata vận hành. Lập kế hoạch tạo lại embedding, kiểm tra chất lượng truy xuất rồi mới chuyển service sang store mới. Không trộn vector cũ và mới trong cùng không gian tìm kiếm nếu chưa xác nhận chúng tương thích.

## 11. Quy trình triển khai đề xuất

1. Liệt kê các nghiệp vụ cần tìm kiếm và xác định model embedding phù hợp cho từng nghiệp vụ.
2. Khai báo mỗi `EmbeddingModel` thành một bean có tên rõ ràng.
3. Khai báo mỗi `VectorStore` thành một bean riêng và dùng `@Qualifier` để ghép đúng embedding model.
4. Chọn bảng, số chiều, độ đo, index và metadata phù hợp với từng store.
5. Tiêm `VectorStore` vào service bằng constructor và `@Qualifier`.
6. Kiểm thử Spring context, luồng nạp dữ liệu, truy vấn, bộ lọc và quyền truy cập.
7. Theo dõi độ trễ, chi phí embedding, kích thước index và chất lượng truy xuất của từng nghiệp vụ.

Với Spring AI, `@Qualifier` là cách rõ ràng để quản lý nhiều `EmbeddingModel` và `VectorStore` trong cùng một ứng dụng. Đặt tên bean theo nghiệp vụ, ghép model với store ngay tại cấu hình, rồi tiêm đúng store vào từng service. Khi kết hợp cách làm đó với cấu hình số chiều, metadata, quyền truy cập và kiểm thử tích hợp, các kho vector có thể cùng tồn tại mà không nhầm lẫn dữ liệu hoặc mô hình embedding.
