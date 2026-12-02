# Tự động cấu hình và khai báo bean thủ công trong Spring Boot

Spring AI tích hợp với Spring Boot thông qua các starter và cơ chế auto-configuration. Khi thêm đúng starter của nhà cung cấp embedding hoặc vector store, Spring Boot có thể tự tạo các bean cần thiết để ứng dụng inject qua constructor. Khi cần kiểm soát cách khởi tạo, thay đổi tùy chọn riêng hoặc tích hợp một thành phần chưa được auto-configure, ta có thể khai báo bean bằng `@Configuration` và `@Bean`.

Trong module `SPRING_AI_EMBEDDINGS_VECTOR_STORE`, hai bean quan trọng là:

- `EmbeddingModel`: gọi mô hình embedding để chuyển văn bản thành vector.
- `VectorStore`: lưu tài liệu cùng vector và cung cấp API tìm kiếm tương đồng. Khi thêm tài liệu hoặc tìm kiếm, triển khai vector store thường sử dụng `EmbeddingModel` được inject để tạo vector.

Ví dụ dưới đây dùng OpenAI làm nhà cung cấp embedding và PGvector làm nơi lưu vector. Có thể thay hai tích hợp này bằng provider và vector store khác được Spring AI hỗ trợ; nguyên tắc cấu hình bean trong Spring Boot vẫn tương tự.

## 1. Spring Boot auto-configuration hoạt động như thế nào?

Auto-configuration là cơ chế Spring Boot phát hiện thư viện có trên classpath, đọc cấu hình và đăng ký các bean phù hợp vào `ApplicationContext`. Các lớp auto-configuration được nạp từ thư viện starter. Chúng thường dùng các điều kiện như:

- `@ConditionalOnClass`: chỉ áp dụng khi class hoặc thư viện cần thiết có trên classpath.
- `@ConditionalOnProperty`: chỉ áp dụng khi một property có giá trị phù hợp.
- `@ConditionalOnBean`: chỉ áp dụng khi một bean phụ thuộc đã tồn tại.
- `@ConditionalOnMissingBean`: tạo bean mặc định khi ứng dụng chưa cung cấp bean tương ứng.

Nhờ các điều kiện này, starter có thể cung cấp cấu hình mặc định mà vẫn cho phép ứng dụng tùy chỉnh. Khi thêm starter OpenAI, Spring AI có thể tạo `EmbeddingModel` và cấu hình nó từ `spring.ai.openai.*`. Khi thêm starter PGvector, Spring AI có thể tạo `VectorStore` dựa trên `DataSource`, `JdbcTemplate`, `EmbeddingModel` và các property `spring.ai.vectorstore.pgvector.*`.

Auto-configuration không có nghĩa là mọi dịch vụ bên ngoài tự xuất hiện. Ứng dụng vẫn cần dependency đúng, thông tin kết nối hợp lệ, API key nếu provider yêu cầu và một PostgreSQL có cài extension PGvector. Bean chỉ được tạo khi các điều kiện cần thiết được thỏa mãn.

Một ứng dụng Spring Boot thông thường không cần tự gọi `@EnableAutoConfiguration` riêng nếu lớp khởi động đã dùng `@SpringBootApplication`, vì annotation này đã bao gồm cơ chế auto-configuration.

## 2. Chuẩn bị dependency và phiên bản

Spring AI cung cấp BOM để quản lý đồng bộ phiên bản các module và starter. Nên import BOM rồi khai báo dependency mà không ghi phiên bản riêng cho từng starter.

Ví dụ Maven cho OpenAI EmbeddingModel và PGvector VectorStore:

```xml
<properties>
    <spring-ai.version>2.1.0</spring-ai.version>
</properties>

<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.springframework.ai</groupId>
            <artifactId>spring-ai-bom</artifactId>
            <version>${spring-ai.version}</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>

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
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-jdbc</artifactId>
    </dependency>

    <dependency>
        <groupId>org.postgresql</groupId>
        <artifactId>postgresql</artifactId>
        <scope>runtime</scope>
    </dependency>
</dependencies>
```

Đây là ví dụ theo dòng Spring AI 2.1.x; dòng này yêu cầu Spring Boot 4.2.x và Java 17 trở lên. Nếu ứng dụng đang dùng Spring Boot 3.x, hãy chọn dòng Spring AI tương thích với phiên bản Boot hiện có và kiểm tra lại tên artifact trong tài liệu nâng cấp. Không trộn các starter thuộc những dòng Spring AI khác nhau trong cùng ứng dụng.

Nếu dùng Gradle, khai báo BOM và starter tương ứng:

```groovy
dependencies {
    implementation platform("org.springframework.ai:spring-ai-bom:2.1.0")
    implementation "org.springframework.ai:spring-ai-starter-model-openai"
    implementation "org.springframework.ai:spring-ai-starter-vector-store-pgvector"
    implementation "org.springframework.boot:spring-boot-starter-jdbc"
    runtimeOnly "org.postgresql:postgresql"
}
```

Trong ứng dụng đã có JDBC thông qua một starter dữ liệu khác, hãy kiểm tra dependency tree trước khi thêm lại. Với vector store khác, thay starter PGvector bằng starter của đúng hệ lưu trữ đó. Nếu ứng dụng cần sinh câu trả lời RAG, bổ sung starter của `ChatModel`; riêng thao tác embedding và truy xuất vector không bắt buộc phải có chat model.

## 3. Cấu hình tự động cho EmbeddingModel và PGvector

Khi đã thêm hai starter, cấu hình thông tin nhà cung cấp embedding và kết nối PostgreSQL trong `application.yml`.

```yaml
spring:
  ai:
    openai:
      api-key: ${OPENAI_API_KEY}
      embedding:
        model: text-embedding-3-small
    vectorstore:
      pgvector:
        dimensions: 1536
        distance-type: COSINE_DISTANCE
        index-type: HNSW
        initialize-schema: true
        max-document-batch-size: 1000
  datasource:
    url: ${DB_URL:jdbc:postgresql://localhost:5432/knowledge}
    username: ${DB_USERNAME:postgres}
    password: ${DB_PASSWORD}
```

Các giá trị trên có ý nghĩa:

- `spring.ai.openai.api-key`: API key để Spring AI gọi dịch vụ embedding. Có thể dùng `spring.ai.openai.embedding.api-key` nếu cần key riêng cho embedding.
- `spring.ai.openai.embedding.model`: chọn model embedding. `text-embedding-3-small` có thể tạo vector 1.536 chiều theo cấu hình mặc định trong ví dụ này.
- `spring.datasource.*`: thông tin kết nối JDBC đến PostgreSQL. Có thể dùng biến môi trường hoặc secret manager của môi trường triển khai.
- `dimensions`: số chiều của vector trong bảng PGvector. Giá trị phải khớp với vector do model tạo ra.
- `distance-type`: phép đo khoảng cách dùng để xếp hạng kết quả; cosine là lựa chọn phổ biến cho embedding văn bản.
- `index-type`: loại chỉ mục tìm kiếm gần nhất. HNSW thường phù hợp cho truy vấn gần đúng có độ trễ thấp; lựa chọn cụ thể cần được đánh giá theo kích thước dữ liệu, tài nguyên và yêu cầu recall.
- `initialize-schema`: cho phép PGvector khởi tạo extension và bảng cần thiết khi ứng dụng khởi động. Thuộc tính này mặc định là `false` trong các dòng Spring AI hiện hành.
- `max-document-batch-size`: giới hạn số tài liệu xử lý trong một lô khi thêm dữ liệu.

Trong ví dụ, `initialize-schema: true` thuận tiện cho môi trường phát triển. Ở môi trường production, thường nên tạo extension, bảng và index bằng quy trình migration có kiểm soát, sau đó để `initialize-schema: false`. Tài khoản ứng dụng có thể không được cấp quyền cài extension hoặc thay đổi cấu trúc database.

PGvector yêu cầu PostgreSQL có extension `vector`; cấu hình tiêu chuẩn của Spring AI cũng sử dụng `hstore` và `uuid-ossp`. Nếu database chưa có các extension này, quản trị viên có thể cài đặt trước:

```sql
CREATE EXTENSION IF NOT EXISTS vector;
CREATE EXTENSION IF NOT EXISTS hstore;
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";
```

Khi schema được khởi tạo tự động, PGvector có thể tạo bảng `vector_store` và index cần thiết. Nếu tự quản lý schema, hãy bảo đảm kiểu vector và số chiều của cột phù hợp với embedding model. Thay đổi số chiều thường đòi hỏi tạo lại cấu trúc bảng và lập chỉ mục lại dữ liệu.

## 4. Inject các bean được tự động cấu hình

Sau khi ứng dụng khởi động thành công, có thể inject `EmbeddingModel` và `VectorStore` bằng constructor injection. Không cần tự tạo đối tượng hoặc tìm bean theo tên.

```java
import java.util.List;
import java.util.Map;

import org.springframework.ai.document.Document;
import org.springframework.ai.embedding.EmbeddingModel;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.stereotype.Service;

@Service
public class KnowledgeSearchService {

    private final EmbeddingModel embeddingModel;
    private final VectorStore vectorStore;

    public KnowledgeSearchService(
            EmbeddingModel embeddingModel,
            VectorStore vectorStore) {
        this.embeddingModel = embeddingModel;
        this.vectorStore = vectorStore;
    }

    public float[] embed(String text) {
        return embeddingModel.embed(text);
    }

    public void index(String content, String source) {
        Document document = new Document(
            content,
            Map.of("source", source)
        );
        vectorStore.add(List.of(document));
    }

    public List<Document> search(String question) {
        return vectorStore.similaritySearch(
            SearchRequest.builder()
                .query(question)
                .topK(5)
                .build()
        );
    }
}
```

`VectorStore.add()` nhận tài liệu và triển khai PGvector dùng embedding model đã cấu hình để tạo vector rồi lưu dữ liệu. `similaritySearch()` cũng cần embedding model để chuyển câu hỏi thành vector truy vấn trước khi tìm kiếm. Vì vậy, trong luồng làm việc thông thường, ứng dụng có thể chỉ inject `VectorStore`; inject riêng `EmbeddingModel` khi cần tạo vector trực tiếp, kiểm tra model hoặc thực hiện xử lý embedding tùy chỉnh.

## 5. Khi nào nên khai báo bean thủ công?

Khai báo thủ công phù hợp trong các trường hợp sau:

- Cần chọn builder option mà auto-configuration không bộc lộ qua property.
- Muốn dùng một cấu hình `VectorStore` riêng, chẳng hạn schema, tên bảng hoặc kích thước lô đặc biệt.
- Đang tích hợp provider hoặc vector database chưa có Spring Boot starter phù hợp.
- Muốn đăng ký nhiều bean cùng loại cho các nguồn dữ liệu hoặc model khác nhau.
- Cần kiểm soát vòng đời và các phụ thuộc khởi tạo của client bên thứ ba.

Với PGvector, có thể dùng module thư viện trực tiếp và tự tạo bean `VectorStore`. Khi chuyển sang cấu hình thủ công, dependency thường dùng là `spring-ai-pgvector-store`, `spring-boot-starter-jdbc` và driver PostgreSQL. Không cần thêm starter PGvector nếu đã chủ động cấu hình implementation này bằng module thư viện.

Ví dụ dependency Maven cho phần vector store được cấu hình thủ công:

```xml
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-pgvector-store</artifactId>
</dependency>
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-jdbc</artifactId>
</dependency>
<dependency>
    <groupId>org.postgresql</groupId>
    <artifactId>postgresql</artifactId>
    <scope>runtime</scope>
</dependency>
```

Ví dụ khai báo bean PGvector:

```java
import org.springframework.ai.embedding.EmbeddingModel;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.ai.vectorstore.pgvector.PgVectorStore;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.jdbc.core.JdbcTemplate;

@Configuration(proxyBeanMethods = false)
public class VectorStoreConfiguration {

    @Bean
    VectorStore vectorStore(
            JdbcTemplate jdbcTemplate,
            EmbeddingModel embeddingModel) {
        return PgVectorStore.builder(jdbcTemplate, embeddingModel)
            .dimensions(1536)
            .initializeSchema(true)
            .build();
    }
}
```

Spring quản lý `JdbcTemplate` dựa trên `DataSource` và truyền cả `JdbcTemplate` lẫn `EmbeddingModel` vào phương thức `@Bean`. Bean trả về được đăng ký trong `ApplicationContext`, sau đó các service có thể inject qua interface `VectorStore`. Trong môi trường production, cân nhắc để schema do migration quản lý và chuyển `initializeSchema` thành `false`.

### Tự tạo EmbeddingModel

Nếu muốn kiểm soát việc tạo model bằng Java, có thể khai báo bean từ implementation cụ thể của provider. Ví dụ sau minh họa API builder của OpenAI trong Spring AI 2.1.x:

Khi dùng module `spring-ai-openai` thay cho model starter, ứng dụng cần tự tạo bean như bên dưới. Nếu vẫn giữ starter OpenAI trong classpath nhưng muốn tắt auto-configuration embedding tương ứng, Spring AI 2.1.x có property `spring.ai.model.embedding=none`; hãy xác nhận property này theo dòng phiên bản đang dùng.

Dependency cho implementation OpenAI khi tự tạo bean:

```xml
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-openai</artifactId>
</dependency>
```

```java
import org.springframework.ai.embedding.EmbeddingModel;
import org.springframework.ai.document.MetadataMode;
import org.springframework.ai.openai.OpenAiEmbeddingModel;
import org.springframework.ai.openai.OpenAiEmbeddingOptions;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class EmbeddingModelConfiguration {

    @Bean
    EmbeddingModel embeddingModel() {
        return OpenAiEmbeddingModel.builder()
            .metadataMode(MetadataMode.EMBED)
            .options(OpenAiEmbeddingOptions.builder()
                .apiKey(System.getenv("OPENAI_API_KEY"))
                .model("text-embedding-3-small")
                .build())
            .build();
    }
}
```

Khi tạo bean model theo cách này, cần có module `spring-ai-openai` và cấu hình client theo API của đúng phiên bản Spring AI đang dùng. Nếu ứng dụng đồng thời bật auto-configuration của cùng provider, hãy kiểm tra điều kiện tạo bean để tránh đăng ký hai `EmbeddingModel` ngoài ý muốn. Không đặt API key trực tiếp trong mã nguồn; lấy giá trị từ biến môi trường hoặc một nguồn secret an toàn.

## 6. Kết hợp auto-configuration và bean tùy chỉnh

Không nhất thiết phải tự cấu hình toàn bộ hệ thống khi chỉ cần thay đổi một thành phần. Có thể để starter tạo `EmbeddingModel`, `DataSource` và `JdbcTemplate`, sau đó khai báo một `VectorStore` bean riêng. Đây là cách kết hợp phổ biến vì phần kết nối model vẫn dùng cấu hình chuẩn, còn phần lưu trữ được tùy chỉnh theo yêu cầu ứng dụng.

Khi cung cấp bean cùng kiểu với bean mặc định, kết quả phụ thuộc vào điều kiện mà auto-configuration của module đó sử dụng. Spring Boot thường dùng `@ConditionalOnMissingBean` để chỉ tạo bean mặc định nếu chưa có bean do ứng dụng khai báo. Hãy kiểm tra điều kiện của đúng starter và báo cáo điều kiện auto-configuration khi có xung đột; đừng mặc định rằng mọi starter đều có cùng chính sách back-off.

Nếu ứng dụng có nhiều model hoặc nhiều vector store, cần đặt tên bean rõ ràng và chọn bằng `@Qualifier`:

```java
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.stereotype.Service;

@Service
public class MultiStoreSearchService {

    private final VectorStore policyStore;

    public MultiStoreSearchService(
            @Qualifier("policyVectorStore") VectorStore policyStore) {
        this.policyStore = policyStore;
    }
}
```

Đoạn ví dụ trên cần import `org.springframework.beans.factory.annotation.Qualifier`. Khi dùng `@Primary`, import annotation tương ứng từ `org.springframework.context.annotation.Primary`.

Có thể dùng `@Primary` để chọn một bean mặc định khi inject theo kiểu. Tuy nhiên, `@Qualifier` thường rõ ràng hơn khi một service cần một store cụ thể. Với nhiều embedding model, cần bảo đảm mỗi vector store sử dụng đúng model và không gian vector đã dùng khi lập chỉ mục dữ liệu của nó.

Một cấu hình tùy chọn cũng có thể chỉ được bật trong một profile:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.context.annotation.Profile;

@Configuration(proxyBeanMethods = false)
@Profile("pgvector")
public class PgVectorConfiguration {
    // Khai báo các bean chỉ dùng trong profile pgvector.
}
```

Import `org.springframework.context.annotation.Profile` để dùng annotation này.

Khi chạy với profile tương ứng, Spring mới nạp cấu hình này. Profile hữu ích khi cần tách cấu hình local, test và production hoặc chọn một loại vector store theo môi trường.

## 7. Kiểm tra bean và xử lý lỗi khởi tạo

Sau khi cấu hình, nên xác nhận bean đã được tạo và thực hiện một thao tác embedding cùng một lượt ghi/đọc thử trên database kiểm thử.

Ví dụ kiểm tra dependency injection bằng Spring Boot Test:

```java
import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.ai.embedding.EmbeddingModel;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

@SpringBootTest
class EmbeddingVectorStoreContextTest {

    @Autowired
    EmbeddingModel embeddingModel;

    @Autowired
    VectorStore vectorStore;

    @Test
    void shouldCreateEmbeddingAndVectorStoreBeans() {
        assertThat(embeddingModel).isNotNull();
        assertThat(vectorStore).isNotNull();
        assertThat(embeddingModel.embed("Kiểm tra embedding tiếng Việt"))
            .isNotEmpty();
    }
}
```

Test này kiểm tra context và gọi model thật, vì vậy cần API key và kết nối mạng phù hợp. Kiểm thử tích hợp với PGvector nên dùng database riêng cho test, ví dụ Testcontainers có image hỗ trợ extension PGvector. Không chạy test ghi dữ liệu trên database production.

Các lỗi thường gặp và hướng kiểm tra:

| Hiện tượng | Nguyên nhân thường gặp | Cách kiểm tra |
|---|---|---|
| Không có bean `EmbeddingModel` | Thiếu model starter, sai property bật model hoặc cấu hình provider chưa hợp lệ | Kiểm tra dependency, API key, property model và condition report |
| Không có bean `VectorStore` | Thiếu vector-store starter hoặc thiếu `EmbeddingModel`/`DataSource` cần thiết | Kiểm tra starter, datasource và điều kiện auto-configuration |
| Có nhiều bean cùng kiểu | Đã khai báo bean thủ công trong khi auto-configuration hoặc cấu hình khác cũng tạo bean | Dùng `@Qualifier`, `@Primary` và xem danh sách bean trong context |
| Không kết nối được PostgreSQL | Sai URL, thông tin đăng nhập, mạng hoặc database chưa sẵn sàng | Kiểm tra JDBC URL, quyền truy cập và log kết nối |
| Không tạo được extension hoặc bảng | Thiếu quyền DDL hoặc `initialize-schema` chưa bật | Cài extension và chạy migration bằng tài khoản phù hợp; kiểm tra property |
| Lỗi sai số chiều vector | Số chiều cột PGvector không khớp embedding model | Kiểm tra cấu hình model, `dimensions` và schema hiện có |
| Dependency không phân giải hoặc lỗi class | Trộn phiên bản Spring AI, Spring Boot hoặc artifact cũ/mới | Import đúng BOM và đối chiếu hướng dẫn nâng cấp |

Để xem vì sao một cấu hình được bật hoặc bỏ qua, có thể bật debug condition report khi chạy ứng dụng bằng `--debug`. Báo cáo này giúp nhận biết auto-configuration nào khớp điều kiện, thiếu class, thiếu bean hoặc bị property tắt. Có thể kết hợp Actuator condition endpoint trong môi trường phát triển được bảo vệ phù hợp.

Không bật thuộc tính `remove-existing-vector-store-table` trên môi trường có dữ liệu cần giữ. Thuộc tính này có thể xóa bảng vector hiện có khi ứng dụng khởi động. Luôn kiểm tra cấu hình profile và quyền database trước khi bật các thao tác khởi tạo có tác động đến dữ liệu.

## 8. Quy trình chọn cách cấu hình

Có thể áp dụng quy trình sau cho một ứng dụng Spring AI mới:

1. Chọn phiên bản Spring Boot và dòng Spring AI tương thích; import BOM để quản lý đồng bộ dependency.
2. Chọn provider embedding và vector database. Thêm đúng model starter và vector-store starter.
3. Cấu hình API key, `DataSource`, model, số chiều vector và các thuộc tính của vector store.
4. Để auto-configuration tạo các bean mặc định, inject `EmbeddingModel` và `VectorStore` qua constructor.
5. Chỉ khai báo bean thủ công khi cần tùy chỉnh cách khởi tạo hoặc tích hợp riêng; tránh đăng ký trùng bean cùng vai trò.
6. Kiểm tra condition report, thực hiện embedding thử và kiểm thử ghi/đọc trên database dùng riêng cho test.
7. Tách cấu hình theo profile, quản lý secret bên ngoài mã nguồn và quản lý schema production bằng migration.

Với phần lớn ứng dụng ban đầu, starter giúp giảm lượng cấu hình và giữ cách tích hợp nhất quán. Khi có yêu cầu cụ thể về builder, nhiều model hoặc nhiều vector store, `@Configuration` và `@Bean` cho phép mở rộng từng phần mà vẫn tận dụng các bean hạ tầng do Spring Boot quản lý.

## Tài liệu tham khảo

- [Spring AI – Getting Started và Dependency Management](https://docs.spring.io/spring-ai/reference/getting-started.html)
- [Spring AI – OpenAI Embeddings](https://docs.spring.io/spring-ai/reference/api/embeddings/openai-embeddings.html)
- [Spring AI – PGvector, Auto-Configuration và Manual Configuration](https://docs.spring.io/spring-ai/reference/api/vectordbs/pgvector.html)
- [Spring Boot – Auto-configuration và điều kiện tạo bean](https://docs.spring.io/spring-boot/reference/features/developing-auto-configuration.html)
