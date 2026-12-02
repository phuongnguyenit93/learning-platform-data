# Dùng Ollama để tạo embeddings trong môi trường cục bộ

Khi phát triển ứng dụng tìm kiếm ngữ nghĩa, việc gửi mọi nội dung tới một embedding API bên ngoài có thể làm tăng chi phí, phụ thuộc kết nối mạng và đặt ra yêu cầu về nơi xử lý dữ liệu. Ollama cho phép tải và chạy các mô hình embedding trên máy phát triển hoặc máy chủ do đội ngũ quản lý. Spring AI tích hợp Ollama thông qua `EmbeddingModel`, vì vậy ứng dụng có thể tạo vector từ văn bản rồi đưa chúng vào `VectorStore` theo cùng cách làm với các nhà cung cấp khác.

Trong module `SPRING_AI_EMBEDDINGS_VECTOR_STORE`, Ollama là một lựa chọn provider cho giai đoạn tạo embedding. Ứng dụng vẫn cần chuẩn bị tài liệu, chia chunk, quản lý metadata, lưu vector và đánh giá kết quả truy xuất. Chạy mô hình cục bộ giúp chủ động hơn về môi trường và dữ liệu, nhưng chất lượng, tốc độ và mức tiêu thụ tài nguyên phụ thuộc vào mô hình và phần cứng thực tế.

## 1. Ollama đảm nhiệm phần nào trong kiến trúc?

Ollama là runtime phục vụ mô hình AI. Sau khi tải một mô hình embedding, Ollama chạy một HTTP service cục bộ để ứng dụng gửi văn bản và nhận vector. Spring AI cung cấp tích hợp Ollama để gọi service đó thông qua `EmbeddingModel`.

Một luồng xử lý điển hình gồm hai giai đoạn:

1. **Nạp dữ liệu:** ứng dụng đọc tài liệu, chuẩn hóa nội dung, chia thành các chunk, gắn metadata rồi gửi các chunk qua `EmbeddingModel`. Vector tạo ra được lưu cùng tài liệu trong `VectorStore`.
2. **Truy vấn:** ứng dụng nhận câu hỏi, gửi câu hỏi tới cùng `EmbeddingModel` để tạo vector truy vấn. `VectorStore` so sánh vector này với các vector đã lưu và trả về những đoạn có mức tương đồng phù hợp.

```mermaid
flowchart TD
    A["Tài liệu nguồn"] --> B["Làm sạch và chia chunk"]
    B --> C["Spring AI EmbeddingModel"]
    C <--> D["Ollama local service"]
    D <--> E["Embedding model đã tải"]
    C --> F["VectorStore"]
    F --> G[("PGvector / vector database")]
    H["Câu hỏi người dùng"] --> I["EmbeddingModel tạo vector truy vấn"]
    I <--> D
    I --> J["VectorStore similarity search"]
    G --> J
    J --> K["Các chunk liên quan"]
```

Ollama chỉ đảm nhiệm việc chạy mô hình và tạo embedding. Nó không tự thay thế quy trình ingest tài liệu, thiết kế chunk, lưu trữ vector, lọc metadata hoặc đánh giá chất lượng retrieval. Các phần này vẫn thuộc kiến trúc ứng dụng Spring AI.

## 2. Chuẩn bị môi trường Ollama

Cài Ollama theo hệ điều hành trên máy phát triển hoặc máy chủ chạy mô hình. Sau khi cài đặt, kiểm tra lệnh CLI:

```bash
ollama --version
```

Tải một mô hình chuyên tạo embedding. Ví dụ bắt đầu với `nomic-embed-text`:

```bash
ollama pull nomic-embed-text
```

Kiểm tra mô hình đã có trong máy:

```bash
ollama list
```

Ollama thường cung cấp HTTP API tại `http://localhost:11434`. Trên máy cài Ollama Desktop, service có thể tự chạy nền. Nếu đã cài CLI nhưng service chưa chạy, có thể khởi động bằng:

```bash
ollama serve
```

Chỉ cần khởi chạy một service Ollama cho endpoint mà ứng dụng sử dụng. Nếu service đã hoạt động, không mở thêm một tiến trình trên cùng cổng. Với máy chủ dùng cho nhiều ứng dụng, có thể cấu hình Ollama lắng nghe trên địa chỉ mạng phù hợp và giới hạn truy cập bằng firewall hoặc lớp mạng nội bộ.

Kiểm tra endpoint trước khi cấu hình Spring AI:

```bash
curl http://localhost:11434/api/tags
```

Endpoint này trả về danh sách mô hình Ollama hiện có. Nếu không kết nối được, hãy kiểm tra service, địa chỉ host, cổng và chính sách mạng trước khi kiểm tra mã Spring.

## 3. Chọn mô hình embedding phù hợp

Ollama có nhiều mô hình có thể dùng để tạo embedding. Không nên chọn chỉ dựa trên tên hoặc số chiều vector; cần xem khả năng hỗ trợ ngôn ngữ, lĩnh vực, giới hạn đầu vào, chất lượng truy xuất và tài nguyên cần thiết.

| Mô hình | Đặc điểm tham khảo | Khi cân nhắc |
|---|---|---|
| `nomic-embed-text` | Mô hình embedding phổ biến, vector thường có 768 chiều | Thử nghiệm tìm kiếm tài liệu tổng quát và xây dựng prototype |
| `mxbai-embed-large` | Mô hình embedding lớn hơn, vector thường có 1.024 chiều | Khi muốn đánh giá chất lượng truy xuất với mô hình có quy mô lớn hơn |
| `all-minilm` | Mô hình gọn, vector thường có 384 chiều | Môi trường hạn chế tài nguyên hoặc cần thử nghiệm nhanh |

Các thông số trên là thông tin tham khảo cho cấu hình phổ biến của từng model tag; phiên bản, biến thể hoặc cấu hình runtime có thể thay đổi. Hãy kiểm tra model card và thông tin thực tế của mô hình đã tải trước khi tạo schema vector. Số chiều trong `VectorStore` phải trùng với số chiều mà `EmbeddingModel` trả về.

Với dữ liệu tiếng Việt, cần đánh giá riêng khả năng biểu diễn tiếng Việt và thuật ngữ chuyên ngành. Một mô hình hoạt động tốt với tiếng Anh chưa chắc cho kết quả tương đương với tài liệu tiếng Việt, tài liệu pha nhiều ngôn ngữ hoặc tên gọi nội bộ. Hãy chuẩn bị bộ truy vấn đại diện và so sánh các mô hình bằng cùng dữ liệu đánh giá.

Một số mô hình có hướng dẫn sử dụng tiền tố theo tác vụ, ví dụ phân biệt văn bản tài liệu và câu truy vấn. Nếu model card yêu cầu tiền tố như vậy, cần áp dụng đúng quy tắc cho cả lúc ingest và query. Không thêm tiền tố tùy tiện vào một phía vì sẽ làm thay đổi cách biểu diễn giữa vector tài liệu và vector truy vấn.

## 4. Thêm Spring AI Ollama vào dự án

Với Spring AI dòng 1.x, có thể dùng starter Ollama trong Maven:

```xml
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-starter-model-ollama</artifactId>
</dependency>
```

Nếu lưu vector trong PostgreSQL bằng PGvector, khai báo thêm starter tương ứng và PostgreSQL JDBC driver:

```xml
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-starter-vector-store-pgvector</artifactId>
</dependency>

<dependency>
    <groupId>org.postgresql</groupId>
    <artifactId>postgresql</artifactId>
    <scope>runtime</scope>
</dependency>
```

Đồng bộ phiên bản các dependency Spring AI bằng BOM của cùng một release. Không trộn starter từ các dòng phiên bản khác nhau vì package, tên artifact và cấu hình có thể thay đổi giữa các bản phát hành.

Với Gradle, dependency starter có thể khai báo tương tự:

```kotlin
dependencies {
    implementation("org.springframework.ai:spring-ai-starter-model-ollama")
    implementation("org.springframework.ai:spring-ai-starter-vector-store-pgvector")
    runtimeOnly("org.postgresql:postgresql")
}
```

Tên artifact ở ví dụ thuộc cách đặt tên Spring AI 1.x. Hãy dùng Spring AI BOM và tài liệu của đúng phiên bản mà dự án đang chọn.

## 5. Cấu hình kết nối và embedding model

Spring AI có thể tự cấu hình `OllamaApi` và `OllamaEmbeddingModel` khi starter được thêm vào classpath. Đặt địa chỉ service và tên model trong `application.yml`:

```yaml
spring:
  ai:
    ollama:
      base-url: http://localhost:11434
      embedding:
        options:
          model: nomic-embed-text
```

`base-url` là địa chỉ HTTP của Ollama service. `embedding.options.model` chỉ định model đã tải bằng `ollama pull`. Nếu Ollama chạy trong Docker Compose hoặc trên máy khác, `localhost` có thể không trỏ tới service Ollama; hãy dùng hostname hoặc địa chỉ mà container/ứng dụng có thể truy cập.

Ví dụ cấu hình khi ứng dụng Spring chạy trong Docker Compose cùng service Ollama:

```yaml
spring:
  ai:
    ollama:
      base-url: http://ollama:11434
      embedding:
        options:
          model: nomic-embed-text
```

Ở đây `ollama` phải là tên service hoặc hostname có thể phân giải trong network của Compose. Nếu ứng dụng chạy trực tiếp trên máy host còn Ollama ở container đã publish cổng, địa chỉ có thể là `http://localhost:11434`.

Sau khi auto-configuration hoàn tất, có thể tiêm `EmbeddingModel` vào service:

```java
import org.springframework.ai.embedding.EmbeddingModel;
import org.springframework.stereotype.Service;

@Service
class LocalEmbeddingService {

    private final EmbeddingModel embeddingModel;

    LocalEmbeddingService(EmbeddingModel embeddingModel) {
        this.embeddingModel = embeddingModel;
    }

    float[] embed(String text) {
        return embeddingModel.embed(text);
    }
}
```

Phương thức `embed` trả về vector dạng `float[]`. Ứng dụng thường không cần tự gọi HTTP endpoint của Ollama vì Spring AI đã đảm nhiệm việc chuyển request, xử lý response và ánh xạ sang abstraction `EmbeddingModel`.

Nếu trong ứng dụng có nhiều bean `EmbeddingModel`, hãy đặt tên bean và dùng `@Qualifier` tại điểm tiêm để tránh nhầm mô hình. Khi tự khai báo `OllamaEmbeddingModel`, cần tham khảo constructor và options đúng với phiên bản Spring AI đang dùng; với trường hợp một model Ollama mặc định, cấu hình bằng properties giúp tận dụng auto-configuration đơn giản hơn.

## 6. Kiểm tra tạo embedding trước khi nối VectorStore

Trước khi đưa mô hình vào pipeline ingest, hãy kiểm tra kết nối và kích thước vector bằng một câu ngắn:

```java
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.junit.jupiter.api.Assertions.assertTrue;

import org.junit.jupiter.api.Test;
import org.springframework.ai.embedding.EmbeddingModel;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

@SpringBootTest
class OllamaEmbeddingSmokeTest {

    @Autowired
    EmbeddingModel embeddingModel;

    @Test
    void shouldCreateEmbedding() {
        float[] vector = embeddingModel.embed(
                "Hướng dẫn cấu hình kết nối PostgreSQL trong ứng dụng Spring.");

        assertNotNull(vector);
        assertTrue(vector.length > 0);
    }
}
```

Đây là smoke test cần Ollama service đang chạy và model đã được tải. Test chỉ xác nhận ứng dụng có thể tạo vector; nó chưa đánh giá chất lượng semantic search. Khi chạy trong CI, có thể tách test này thành nhóm integration test và chỉ thực hiện trên runner có Ollama cùng model phù hợp.

Để kiểm tra nhanh ngoài Spring, Ollama cung cấp API embedding. Ví dụ:

```bash
curl http://localhost:11434/api/embed \
  -H "Content-Type: application/json" \
  -d '{
    "model": "nomic-embed-text",
    "input": "Hướng dẫn cấu hình kết nối PostgreSQL trong ứng dụng Spring."
  }'
```

Response của endpoint embedding chứa vector cho đầu vào. Đây là cách kiểm tra runtime và model độc lập với Spring; trong ứng dụng thực tế, nên gọi qua `EmbeddingModel` để giữ code phụ thuộc abstraction của Spring AI.

## 7. Kết hợp Ollama EmbeddingModel với PGvector

Ollama tạo embedding, còn PGvector đảm nhiệm lưu trữ và tìm kiếm vector. Hai thành phần có trách nhiệm riêng và được kết nối thông qua `VectorStore`.

Ví dụ cấu hình PGvector với embedding model đã được Spring AI auto-configure:

```java
import org.springframework.ai.embedding.EmbeddingModel;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.ai.vectorstore.pgvector.PgVectorStore;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.jdbc.core.JdbcTemplate;

@Configuration
class LocalVectorStoreConfiguration {

    @Bean
    VectorStore vectorStore(
            JdbcTemplate jdbcTemplate,
            EmbeddingModel embeddingModel) {

        return PgVectorStore.builder(jdbcTemplate, embeddingModel)
                .dimensions(768)
                .build();
    }
}
```

Ví dụ giả định model `nomic-embed-text` đang được cấu hình với đầu ra 768 chiều và PGvector integration của phiên bản Spring AI đã được khai báo. Nếu chọn model có số chiều khác, cần thay `dimensions` cho khớp. Trong môi trường có migration quản lý schema, cấu hình thêm tên bảng, index và tùy chọn khởi tạo schema theo API của phiên bản đang dùng.

Ứng dụng cũng cần cấu hình kết nối PostgreSQL, ví dụ:

```yaml
spring:
  datasource:
    url: jdbc:postgresql://localhost:5432/app
    username: ${POSTGRES_USER:app}
    password: ${POSTGRES_PASSWORD}
```

Database phải có PGvector extension. Với tài khoản có quyền phù hợp, có thể tạo extension bằng migration:

```sql
CREATE EXTENSION IF NOT EXISTS vector;
```

Trong production, nên để migration quản lý extension và schema, đồng thời cấp quyền tối thiểu cần thiết cho tài khoản ứng dụng.

Service có thể thêm tài liệu và tìm kiếm thông qua `VectorStore`:

```java
import java.util.List;
import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.stereotype.Service;

@Service
class KnowledgeSearchService {

    private final VectorStore vectorStore;

    KnowledgeSearchService(VectorStore vectorStore) {
        this.vectorStore = vectorStore;
    }

    void indexGuide() {
        Document document = new Document(
                "Để cấu hình PostgreSQL, khai báo JDBC URL, username và password trong application.yml.",
                java.util.Map.of(
                        "source", "database-guide",
                        "language", "vi",
                        "category", "configuration"));

        vectorStore.add(List.of(document));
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

Khi gọi `vectorStore.add`, vector store dùng embedding model đã gắn trong cấu hình để tạo vector tài liệu. Khi gọi `similaritySearch`, cùng model được dùng để tạo vector truy vấn. Điều này giúp giữ không gian embedding nhất quán giữa ingest và search.

Trong ứng dụng thực tế, nên đưa tài liệu qua `DocumentReader`, text splitter hoặc pipeline ingest phù hợp trước khi thêm vào store. Ví dụ trên dùng một `Document` ngắn để minh họa luồng tích hợp, không thay thế quy trình chunking và metadata cho kho tài liệu lớn.

## 8. Chạy Ollama cùng ứng dụng bằng Docker Compose

Khi phát triển theo nhóm, Docker Compose giúp mô tả các service cần thiết và tạo hostname ổn định trong cùng network. Một cấu hình tối giản có thể như sau:

```yaml
services:
  ollama:
    image: ollama/ollama:latest
    ports:
      - "11434:11434"
    volumes:
      - ollama-data:/root/.ollama

  postgres:
    image: pgvector/pgvector:pg16
    environment:
      POSTGRES_DB: app
      POSTGRES_USER: app
      POSTGRES_PASSWORD: ${POSTGRES_PASSWORD}
    ports:
      - "5432:5432"
    volumes:
      - postgres-data:/var/lib/postgresql/data

volumes:
  ollama-data:
  postgres-data:
```

Sau khi khởi động service Ollama, tải model vào volume của nó:

```bash
docker compose up -d ollama postgres
docker compose exec ollama ollama pull nomic-embed-text
```

Ứng dụng Spring chạy trong cùng Compose network dùng `http://ollama:11434` làm `base-url`. Nếu Spring Boot chạy trên máy host, dùng cổng đã publish, thường là `http://localhost:11434`.

Đây là cấu hình phát triển tối giản. Với môi trường dùng chung hoặc production, cần quản lý mật khẩu qua secret, giới hạn network, pin image tag thay vì dùng `latest`, cấp tài nguyên CPU/GPU và lưu volume bền vững. Image Ollama mặc định không tự tải tất cả model; phải pull model cần dùng trước khi ứng dụng gửi request.

## 9. Tối ưu hiệu năng và tài nguyên

Chạy embedding cục bộ loại bỏ chi phí API theo request từ nhà cung cấp bên ngoài, nhưng không có nghĩa là xử lý miễn phí. Máy chủ phải dành RAM, CPU hoặc GPU cho model; model lớn có thể mất nhiều thời gian nạp vào bộ nhớ và tạo vector. Cần đo trên phần cứng dự kiến triển khai.

Một số cách tối ưu thực tế:

- **Chọn model theo chất lượng cần đạt:** thử nhiều model trên cùng tập truy vấn và chọn model có chất lượng phù hợp với chi phí tài nguyên.
- **Giới hạn độ dài đầu vào:** chia tài liệu thành chunk theo giới hạn context của model, tránh gửi văn bản quá dài và mất thông tin quan trọng.
- **Batch ingest hợp lý:** gom nhiều đoạn trong một đợt xử lý nếu provider và cấu hình hỗ trợ, đồng thời giới hạn kích thước batch để tránh thiếu bộ nhớ.
- **Tái sử dụng embedding:** lưu kết quả embedding theo phiên bản nội dung và model; chỉ tạo lại khi tài liệu hoặc cấu hình embedding thay đổi.
- **Theo dõi thời gian tải model:** request đầu tiên có thể chậm do Ollama phải nạp model vào bộ nhớ. Đo riêng cold start và các request tiếp theo.
- **Cấp tài nguyên phù hợp:** theo dõi RAM, VRAM, CPU, thời gian xử lý và số request đồng thời; giới hạn concurrency khi phần cứng không đáp ứng.
- **Giữ model và schema đồng bộ:** khi đổi model hoặc số chiều, lập kế hoạch tái tạo vector và kiểm thử truy xuất trước khi chuyển traffic.

Không nên so sánh trực tiếp độ trễ của máy phát triển với môi trường production. Kết quả phụ thuộc CPU/GPU, bộ nhớ, kích thước model, batch size, độ dài văn bản và số request đồng thời.

## 10. Quyền riêng tư và giới hạn của môi trường cục bộ

Khi Ollama chạy trên cùng máy hoặc trong mạng do tổ chức quản lý, văn bản embedding có thể được xử lý nội bộ mà không cần gửi tới embedding API công cộng. Đây là lợi ích hữu ích với tài liệu nhạy cảm hoặc dữ liệu cần kiểm soát nơi xử lý. Tuy nhiên, cần kiểm tra đường đi dữ liệu thực tế: ứng dụng có thể chạy trong container khác, endpoint Ollama có thể được expose ra mạng, log có thể chứa nội dung truy vấn và volume có thể chứa dữ liệu lưu trữ.

Một số điểm cần quản lý:

- Chỉ cho phép các ứng dụng cần thiết truy cập endpoint Ollama.
- Không expose cổng Ollama trực tiếp ra Internet.
- Bảo vệ PostgreSQL, volume chứa model và volume chứa tài liệu/vector.
- Không ghi nội dung nhạy cảm hoặc toàn bộ request vào log nếu không có nhu cầu rõ ràng.
- Cập nhật Ollama và model theo quy trình kiểm soát phiên bản.
- Đánh giá giấy phép và điều kiện sử dụng của từng model trước khi đưa vào môi trường tổ chức hoặc thương mại.

Chạy cục bộ không tự động bảo đảm toàn bộ hệ thống đáp ứng yêu cầu bảo mật. Quyền truy cập, mã hóa, backup, retention và phân tách tenant vẫn phải được thiết kế ở tầng ứng dụng và hạ tầng.

## 11. Xử lý các lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| Kết nối tới `localhost:11434` thất bại | Ollama service chưa chạy hoặc ứng dụng ở container khác | Kiểm tra `ollama list`, endpoint `/api/tags` và hostname từ môi trường chạy Spring |
| Model không tồn tại | Chưa pull model hoặc tên model trong cấu hình sai | Chạy `ollama pull` và đối chiếu `ollama list` với `embedding.options.model` |
| Spring không tạo được `EmbeddingModel` | Starter thiếu, auto-configuration bị loại trừ hoặc cấu hình sai prefix | Kiểm tra dependency, phiên bản BOM và `spring.ai.ollama` properties |
| Lỗi kích thước vector khi ghi PGvector | Số chiều schema khác số chiều model trả về | Kiểm tra model tag, cấu hình `dimensions` và schema hiện tại |
| Kết quả tìm kiếm không liên quan | Model không phù hợp ngôn ngữ, chunk kém hoặc dữ liệu truy vấn không nhất quán | Kiểm tra chunk, tiền xử lý, metadata và tập đánh giá retrieval |
| Request đầu tiên chậm | Model cần được nạp vào RAM/VRAM hoặc tải tài nguyên | Đo cold start, cấp thêm tài nguyên và kiểm tra chính sách giữ model trong bộ nhớ |
| Máy thiếu RAM/VRAM | Model quá lớn hoặc concurrency quá cao | Chọn model nhỏ hơn, giảm concurrency hoặc chuyển sang phần cứng phù hợp |

Khi thay model Ollama, không chỉ sửa tên model trong `application.yml`. Cần xác nhận số chiều mới, tạo lại embedding cho tài liệu đã lưu, kiểm tra index và đánh giá chất lượng truy xuất. Vector được tạo bởi hai model khác nhau không mặc nhiên có thể dùng chung một không gian tìm kiếm.

## 12. Quy trình triển khai đề xuất

1. Cài Ollama và xác nhận HTTP service hoạt động tại endpoint mà ứng dụng có thể truy cập.
2. Chọn và tải một model chuyên embedding bằng `ollama pull`.
3. Thêm Spring AI Ollama starter và đồng bộ phiên bản qua BOM.
4. Cấu hình `spring.ai.ollama.base-url` cùng `spring.ai.ollama.embedding.options.model`.
5. Tiêm `EmbeddingModel` và chạy smoke test để xác nhận model trả vector.
6. Ghép `EmbeddingModel` với `VectorStore`, cấu hình số chiều và schema phù hợp.
7. Nạp tài liệu đã chunk, gắn metadata và thử truy vấn trên dữ liệu đại diện.
8. Đo chất lượng retrieval, độ trễ, mức tiêu thụ tài nguyên và kiểm tra quyền truy cập trước khi đưa vào vận hành.

Ollama giúp Spring AI tạo embeddings trong môi trường cục bộ bằng một provider có thể quản lý cùng hạ tầng ứng dụng. Để khai thác hiệu quả, cần chọn đúng model, cấu hình endpoint và số chiều nhất quán, dùng cùng một `EmbeddingModel` cho ingest và query, rồi đánh giá chất lượng trên dữ liệu thực tế. Khi kết hợp Ollama với `VectorStore` như PGvector, ứng dụng có thể xây dựng luồng tìm kiếm ngữ nghĩa nội bộ mà vẫn giữ được khả năng thay đổi provider theo nhu cầu.
