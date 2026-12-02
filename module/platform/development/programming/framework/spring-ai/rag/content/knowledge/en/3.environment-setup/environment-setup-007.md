# Chạy kho vector và dịch vụ mô hình cục bộ hoặc từ xa

Ứng dụng Spring AI RAG cần kết nối ít nhất đến một dịch vụ embedding, một mô hình sinh câu trả lời và một kho vector. Các thành phần này có thể chạy trên máy phát triển, trong Docker hoặc trên hạ tầng do nhà cung cấp quản lý. Việc chọn cách triển khai ảnh hưởng đến cấu hình kết nối, độ trễ, chi phí, bảo mật dữ liệu và cách vận hành ứng dụng.

Trong Spring AI, `EmbeddingModel` chuyển văn bản thành vector; `ChatModel` tạo câu trả lời; `VectorStore` lưu và truy xuất `Document`. Ba vai trò này độc lập về mặt kiến trúc. Ví dụ, ứng dụng có thể dùng Ollama cục bộ để tạo embedding, một API từ xa để sinh câu trả lời và PostgreSQL có pgvector làm kho vector. Điều quan trọng là cấu hình từng dịch vụ đúng endpoint, thông tin xác thực và định dạng dữ liệu.

## 1. Chọn cách bố trí môi trường

Trước khi cài đặt, hãy quyết định dịch vụ nào chạy ở đâu. Môi trường phát triển thường ưu tiên cách chạy dễ tái tạo và ít phụ thuộc tài khoản bên ngoài. Môi trường triển khai có thể dùng dịch vụ được quản lý để giảm công việc vận hành, hoặc tiếp tục chạy mô hình và kho dữ liệu trong mạng riêng khi yêu cầu dữ liệu đòi hỏi.

| Thành phần | Chạy cục bộ | Chạy từ xa hoặc được quản lý |
|---|---|---|
| Kho vector | PostgreSQL + pgvector hoặc Qdrant trong Docker | PostgreSQL/pgvector, Qdrant hoặc dịch vụ vector được quản lý qua mạng riêng hay endpoint bảo mật |
| Embedding model | Ollama hoặc runtime mô hình trên máy chủ nội bộ | API embedding của nhà cung cấp mô hình |
| Chat model | Ollama hoặc máy chủ suy luận nội bộ | API chat/completion của nhà cung cấp mô hình |
| Cấu hình kết nối | `localhost` khi ứng dụng chạy trên máy host; tên service khi chạy cùng Docker network | DNS hoặc endpoint do nhà cung cấp cấp, TLS và thông tin xác thực |

Không bắt buộc cả ba thành phần phải cùng một nơi. Có thể giữ vector store trong mạng riêng và gọi mô hình từ xa; cũng có thể dùng mô hình cục bộ nhưng lưu vector ở một dịch vụ được quản lý. Hãy đánh giá vị trí dữ liệu, quy định xử lý dữ liệu, độ trễ mạng, ngân sách và năng lực vận hành trước khi chọn.

## 2. Chuẩn bị phiên bản và dependency Spring AI

Spring AI cung cấp các starter để tự cấu hình `ChatModel`, `EmbeddingModel` và `VectorStore`. Hãy dùng một phiên bản Spring AI tương thích với phiên bản Spring Boot của dự án, quản lý phiên bản bằng Spring AI BOM và tránh trộn starter từ nhiều dòng phiên bản.

Ví dụ Maven cho cấu hình chạy cục bộ với Ollama và pgvector:

```xml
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
        <artifactId>spring-ai-starter-model-ollama</artifactId>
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
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-actuator</artifactId>
    </dependency>
</dependencies>
```

Khai báo giá trị `spring-ai.version` trong phần `properties` của POM theo phiên bản tương thích với Spring Boot đang dùng. Khi dùng API OpenAI cho mô hình từ xa, thay starter Ollama bằng `spring-ai-starter-model-openai`. Nếu chọn một vector store khác, thay starter pgvector bằng starter tương ứng với implementation đó. Tên artifact và cấu hình có thể thay đổi theo phiên bản Spring AI; hãy đối chiếu tài liệu đúng phiên bản mà dự án đang quản lý.

Hai nhóm cấu hình nên được tách bằng Spring Profile, chẳng hạn `local` và `remote`. Cách này giúp thay đổi endpoint và credential theo môi trường mà không phải sửa mã nguồn. Không nên để hai cấu hình cùng tạo nhiều bean `ChatModel` hoặc `EmbeddingModel` không phân biệt; nếu cần dùng đồng thời nhiều nhà cung cấp, hãy khai báo và inject bean có tên hoặc qualifier rõ ràng.

## 3. Chạy PostgreSQL có pgvector bằng Docker

pgvector là phần mở rộng của PostgreSQL để lưu vector và thực hiện tìm kiếm tương đồng. Đây là lựa chọn thuận tiện khi ứng dụng đã dùng PostgreSQL hoặc cần lưu metadata và dữ liệu nghiệp vụ trong cùng một hệ quản trị.

Tạo file `compose.yaml` ở thư mục vận hành môi trường phát triển:

```yaml
services:
  postgres:
    image: pgvector/pgvector:pg16
    environment:
      POSTGRES_DB: rag
      POSTGRES_USER: rag
      POSTGRES_PASSWORD: ${RAG_DB_PASSWORD:-rag-local-only}
    ports:
      - "5432:5432"
    volumes:
      - rag-postgres-data:/var/lib/postgresql/data
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U rag -d rag"]
      interval: 5s
      timeout: 3s
      retries: 10

volumes:
  rag-postgres-data:
```

Khởi động dịch vụ:

```bash
docker compose up -d postgres
docker compose ps
docker compose exec postgres pg_isready -U rag -d rag
```

Lệnh `pg_isready` xác nhận PostgreSQL đã sẵn sàng nhận kết nối. Volume `rag-postgres-data` giữ dữ liệu sau khi container được tạo lại. Khi thử nghiệm, có thể xóa volume để tạo môi trường sạch, nhưng thao tác đó xóa toàn bộ dữ liệu trong volume; không dùng lệnh xóa volume như một bước khởi động thông thường.

Nếu chạy ứng dụng trực tiếp trên máy host, JDBC URL thường trỏ đến `localhost:5432`. Nếu ứng dụng cũng chạy trong Docker Compose, hãy dùng tên service `postgres` làm hostname, ví dụ `jdbc:postgresql://postgres:5432/rag`. `localhost` bên trong container là chính container ứng dụng, không phải máy host hoặc container PostgreSQL.

Spring AI có thể khởi tạo extension và bảng vector trong môi trường phát triển. Ví dụ cấu hình dưới đây giả định embedding model tạo vector 768 chiều:

```yaml
spring:
  datasource:
    url: jdbc:postgresql://localhost:5432/rag
    username: rag
    password: ${RAG_DB_PASSWORD:rag-local-only}
  ai:
    vectorstore:
      pgvector:
        initialize-schema: true
        dimensions: 768
        index-type: HNSW
        distance-type: COSINE_DISTANCE
```

`initialize-schema: true` thuận tiện khi dựng môi trường thử nghiệm. Với môi trường dùng chung hoặc production, nên quản lý extension, bảng và index bằng migration có kiểm soát; cấu hình ứng dụng không nên tự ý thay đổi schema khi khởi động. Tên bảng, schema, loại index và phép đo khoảng cách có thể được điều chỉnh theo phiên bản Spring AI và yêu cầu truy vấn.

## 4. Chạy mô hình cục bộ với Ollama

Ollama cung cấp API HTTP để chạy mô hình trên máy phát triển hoặc máy chủ nội bộ. Cài Ollama theo hệ điều hành, khởi động dịch vụ rồi tải riêng mô hình chat và mô hình embedding. Hai mô hình có nhiệm vụ khác nhau: mô hình chat tạo câu trả lời, còn mô hình embedding mã hóa tài liệu và câu hỏi thành vector.

Ví dụ tải hai mô hình thường dùng:

```bash
ollama pull llama3.2
ollama pull nomic-embed-text
ollama list
```

Nếu Ollama chạy trên máy host, endpoint mặc định thường là `http://localhost:11434`. Có thể kiểm tra API và danh sách model bằng:

```bash
curl http://localhost:11434/api/tags
```

Nếu muốn chạy Ollama trong Docker cùng PostgreSQL, thêm service sau dưới khóa `services` trong `compose.yaml`:

```yaml
  ollama:
    image: ollama/ollama:latest
    ports:
      - "11434:11434"
    volumes:
      - rag-ollama-data:/root/.ollama
```

Đồng thời thêm `rag-ollama-data:` vào khối `volumes` đã khai báo ở cuối file Compose.

Sau khi khởi động, tải model trong container:

```bash
docker compose up -d ollama
docker compose exec ollama ollama pull llama3.2
docker compose exec ollama ollama pull nomic-embed-text
docker compose exec ollama ollama list
```

Nếu ứng dụng chạy trên host, cấu hình Ollama bằng `localhost`. Nếu ứng dụng chạy trong cùng Docker network, dùng `http://ollama:11434`. Không dùng địa chỉ `localhost` của host trong cấu hình container trừ khi đã thiết lập rõ cách container truy cập host.

Ví dụ `application-local.yml` kết nối Spring AI đến Ollama và pgvector:

```yaml
spring:
  datasource:
    url: jdbc:postgresql://localhost:5432/rag
    username: rag
    password: ${RAG_DB_PASSWORD:rag-local-only}
  ai:
    ollama:
      base-url: ${OLLAMA_BASE_URL:http://localhost:11434}
      chat:
        options:
          model: ${OLLAMA_CHAT_MODEL:llama3.2}
      embedding:
        options:
          model: ${OLLAMA_EMBEDDING_MODEL:nomic-embed-text}
    vectorstore:
      pgvector:
        initialize-schema: true
        dimensions: 768
        index-type: HNSW
        distance-type: COSINE_DISTANCE
```

Trong ví dụ này, `nomic-embed-text` thường tạo embedding 768 chiều. Hãy xác nhận số chiều của model và cấu hình thực tế trước khi khởi tạo bảng. Model chạy cục bộ có thể cần tải nhiều gigabyte dữ liệu và tiêu thụ đáng kể RAM, VRAM hoặc CPU. Tốc độ phản hồi còn phụ thuộc kích thước model, lượng người dùng đồng thời và cấu hình phần cứng; chạy được một yêu cầu thử nghiệm chưa có nghĩa máy chủ đủ sức phục vụ tải production.

## 5. Kết nối mô hình từ xa

Khi dùng dịch vụ mô hình từ xa, Spring AI gửi yêu cầu qua HTTPS đến API của nhà cung cấp. Ví dụ dưới đây dùng starter OpenAI và một embedding model có kích thước vector mặc định 1536 chiều:

```yaml
spring:
  datasource:
    url: ${RAG_DATABASE_URL}
    username: ${RAG_DATABASE_USERNAME}
    password: ${RAG_DATABASE_PASSWORD}
  ai:
    openai:
      api-key: ${OPENAI_API_KEY}
      chat:
        options:
          model: ${OPENAI_CHAT_MODEL}
      embedding:
        options:
          model: ${OPENAI_EMBEDDING_MODEL:text-embedding-3-small}
    vectorstore:
      pgvector:
        initialize-schema: false
        dimensions: 1536
        index-type: HNSW
        distance-type: COSINE_DISTANCE
```

Các biến `OPENAI_API_KEY`, `OPENAI_CHAT_MODEL`, `RAG_DATABASE_URL` và credential cơ sở dữ liệu phải được cấp qua môi trường chạy, secret manager hoặc cấu hình bảo mật của nền tảng triển khai. Không ghi khóa API thật vào Git, Docker image, log hoặc tài liệu. Chỉ cấp quyền và hạn mức cần thiết cho credential của từng môi trường.

Với API từ xa, cần xác định rõ endpoint, model deployment hoặc model ID, khu vực xử lý dữ liệu, giới hạn tốc độ, timeout và chính sách lưu giữ dữ liệu của nhà cung cấp. Nếu dùng một endpoint tương thích OpenAI do tổ chức tự vận hành, cấu hình `base-url` và các tùy chọn riêng của provider theo tài liệu của starter đang dùng.

## 6. Kết hợp dịch vụ cục bộ và từ xa

Có thể kết hợp mô hình và kho vector theo nhiều cách. Ví dụ, dùng Ollama để embedding cục bộ nhưng dùng chat model từ xa để có chất lượng sinh tốt hơn; hoặc dùng API embedding từ xa nhưng giữ PostgreSQL trong mạng riêng. Mỗi cách có điểm đánh đổi riêng:

| Kiểu kết hợp | Lợi ích | Điều cần kiểm tra |
|---|---|---|
| Embedding cục bộ, chat từ xa | Nội dung gửi đi để embedding có thể được giữ trong hạ tầng nội bộ; chat model tận dụng năng lực dịch vụ ngoài | Câu hỏi và các chunk truy xuất vẫn có thể được gửi đến chat provider; cần đánh giá chính sách dữ liệu đầu ra |
| Embedding từ xa, chat cục bộ | Tận dụng embedding API và giữ bước sinh câu trả lời trên hạ tầng riêng | Văn bản tài liệu và câu hỏi được gửi đến embedding provider; cần đánh giá quyền gửi dữ liệu |
| Vector store từ xa, mô hình cục bộ | Giảm công việc vận hành kho vector, giữ suy luận trong mạng nội bộ | Bảo mật kết nối, vị trí dữ liệu, độ trễ và chi phí truy vấn kho |
| Toàn bộ cục bộ | Có thể kiểm soát mạng và dữ liệu tốt hơn, không phụ thuộc API bên ngoài khi đã tải model | Cần tự quản lý phần cứng, dung lượng, cập nhật model, sao lưu và khả năng phục vụ đồng thời |

Không nên thay embedding model giữa hai lần nạp và truy vấn trong cùng một collection. Vector của tài liệu và vector của câu hỏi phải được tạo trong cùng không gian embedding tương thích. Khi đổi model hoặc số chiều, hãy tạo lại embedding cho dữ liệu hiện có hoặc tạo collection mới, kiểm tra kết quả rồi chuyển truy vấn sang chỉ mục mới.

Nếu ứng dụng chủ động cấu hình nhiều provider, cần chỉ rõ `EmbeddingModel` nào được `VectorStore` sử dụng và `ChatModel` nào phục vụ sinh câu trả lời. Việc chỉ thêm nhiều starter vào classpath không tự xác định được ý định sử dụng của ứng dụng; các bean trùng loại có thể gây lỗi khởi động hoặc kết nối nhầm dịch vụ.

## 7. Chạy ứng dụng theo Spring Profile

Đặt cấu hình cục bộ trong `application-local.yml`, cấu hình dịch vụ từ xa trong `application-remote.yml`, sau đó kích hoạt profile phù hợp khi chạy ứng dụng. Ví dụ trên PowerShell:

```powershell
$env:SPRING_PROFILES_ACTIVE = "local"
$env:RAG_DB_PASSWORD = "rag-local-only"
.\mvnw.cmd spring-boot:run
```

Trên Linux hoặc macOS:

```bash
export SPRING_PROFILES_ACTIVE=local
export RAG_DB_PASSWORD=rag-local-only
./mvnw spring-boot:run
```

Khi chạy profile `remote`, hãy cấp các biến môi trường tương ứng cho endpoint và credential từ xa. Mật khẩu mặc định trong ví dụ chỉ dùng cho máy phát triển cô lập; hãy thay bằng secret riêng và không tái sử dụng ở môi trường dùng chung. Nếu ứng dụng chạy trong Docker Compose, có thể khai báo `SPRING_PROFILES_ACTIVE` và các biến cần thiết trong cấu hình triển khai, đồng thời dùng tên service làm hostname cho các dịch vụ cùng network.

## 8. Kiểm tra kết nối từ ứng dụng

Kiểm tra container và API bên ngoài trước khi tìm lỗi trong mã nguồn:

```bash
docker compose ps
docker compose exec postgres pg_isready -U rag -d rag
docker compose exec ollama ollama list
curl http://localhost:11434/api/tags
```

Sau đó khởi động Spring Boot bằng profile tương ứng và xem log khởi động. Với Actuator, có thể bật endpoint health để kiểm tra ứng dụng và các health indicator đã được cấu hình:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: health,info
  endpoint:
    health:
      show-details: never
```

Health endpoint tổng quát không chứng minh toàn bộ pipeline RAG hoạt động đúng. Nên có một kiểm tra tích hợp chạy trong môi trường thử nghiệm để ghi một `Document`, tìm lại nó và gọi mô hình chat. Ví dụ kiểm tra vector store:

```java
@SpringBootTest
class VectorStoreConnectionTest {

    @Autowired
    private VectorStore vectorStore;

    @Test
    void canWriteAndSearchDocument() {
        Document document = new Document(
            "Quy trình hoàn tiền yêu cầu xác minh mã đơn hàng.",
            Map.of("source_id", "environment-smoke-test")
        );

        vectorStore.add(List.of(document));

        List<Document> results = vectorStore.similaritySearch(
            SearchRequest.builder()
                .query("Cần xác minh thông tin nào khi hoàn tiền?")
                .topK(1)
                .build()
        );

        assertThat(results).isNotEmpty();
    }
}
```

Kiểm tra này đồng thời xác nhận ứng dụng có thể gọi embedding model, ghi vector vào kho và truy xuất kết quả. Dùng collection hoặc database thử nghiệm riêng để tránh làm bẩn dữ liệu dùng chung; dọn dữ liệu kiểm tra sau khi chạy nếu môi trường cần giữ sạch. Có thể bổ sung một smoke test riêng cho `ChatModel` để xác nhận credential, endpoint và model chat hoạt động.

## 9. Xử lý lỗi kết nối thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra và xử lý |
|---|---|---|
| Connection refused đến PostgreSQL | Container chưa chạy, sai cổng hoặc hostname | Kiểm tra `docker compose ps`, healthcheck, port mapping và JDBC URL |
| Ứng dụng trong Docker không kết nối được `localhost` | `localhost` trỏ vào container ứng dụng | Dùng hostname service như `postgres` hoặc `ollama` trong cùng network |
| Ollama báo model không tồn tại | Chưa tải model hoặc tên model trong cấu hình sai | Chạy `ollama list`, tải model và kiểm tra đúng tên đã cấu hình |
| API mô hình từ xa trả về 401 hoặc 403 | API key sai, hết hạn hoặc thiếu quyền | Kiểm tra secret được cấp cho process, quyền model và cấu hình provider |
| API từ xa trả về 429 hoặc timeout | Vượt giới hạn tốc độ, dịch vụ bận hoặc timeout quá ngắn | Giới hạn concurrency, thêm retry có backoff và cấu hình timeout phù hợp |
| Lỗi không tương thích số chiều vector | Cấu hình pgvector khác số chiều embedding model | Xác nhận số chiều, dùng schema/collection tương thích và tạo lại embedding nếu cần |
| Không tìm thấy extension hoặc bảng vector | Schema chưa được khởi tạo hoặc migration chưa chạy | Kiểm tra quyền database, extension `vector` và migration đã áp dụng |
| Kết quả truy xuất kém sau khi đổi model | Vector tài liệu và vector truy vấn được tạo bởi model khác nhau | Đồng bộ model embedding và lập chỉ mục lại dữ liệu |

Khi retry, chỉ tự động thử lại lỗi tạm thời như timeout hoặc giới hạn tốc độ theo chính sách của provider. Không retry vô hạn lỗi xác thực, cấu hình sai hoặc yêu cầu không hợp lệ. Giới hạn số lần thử, dùng backoff có jitter và theo dõi tỷ lệ lỗi để tránh làm tăng tải khi dịch vụ đang gặp sự cố.

## 10. Chuẩn bị môi trường triển khai ổn định

Docker Compose phù hợp để tái tạo môi trường phát triển và thử nghiệm. Khi triển khai, cần quản lý riêng vòng đời của database và model service: lưu trữ bền vững, sao lưu và phục hồi dữ liệu vector; cập nhật image có kiểm soát; theo dõi tài nguyên CPU, RAM, GPU, dung lượng đĩa và số kết nối; thiết lập readiness, timeout và giới hạn concurrency.

Với kho vector từ xa, chỉ mở kết nối từ mạng ứng dụng được phép, dùng TLS, xác thực riêng cho từng môi trường và giới hạn quyền truy cập. Với mô hình từ xa, xác định rõ loại dữ liệu được phép gửi, endpoint và khu vực xử lý, chính sách lưu log của provider, hạn mức chi phí và cơ chế xử lý khi dịch vụ không khả dụng. Với mô hình cục bộ, cần theo dõi phiên bản model, checksum hoặc nguồn tải, tài nguyên phần cứng và kế hoạch nâng cấp.

Không bật tự động khởi tạo hoặc thay đổi schema tùy tiện trong production. Dùng migration có thể xem xét và chạy trước khi phát hành ứng dụng. Không đưa nội dung tài liệu, API key hoặc thông tin xác thực vào log chẩn đoán. Các log vận hành nên giúp xác định dịch vụ nào lỗi, model nào đang được gọi, thời gian phản hồi và mã tương quan của yêu cầu mà không làm lộ dữ liệu người dùng.

Một môi trường Spring AI RAG sẵn sàng cho phát triển cần khởi động được kho vector và model service, kết nối thành công từ ứng dụng, ghi và truy xuất được một tài liệu thử nghiệm, đồng thời gọi được mô hình chat. Khi chuyển sang môi trường từ xa hoặc production, hãy xác minh lại endpoint, quyền truy cập, số chiều embedding, chính sách dữ liệu và các giới hạn vận hành theo đúng cấu hình triển khai thực tế.
