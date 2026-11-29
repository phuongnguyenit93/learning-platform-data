# Chạy thử luồng thêm tài liệu và tìm kiếm tối thiểu

Bài thực hành này dựng một ứng dụng Spring AI nhỏ để kiểm tra trọn luồng **thêm tài liệu vào vector store rồi tìm lại bằng câu hỏi ngữ nghĩa**. Ứng dụng dùng `EmbeddingModel` để biến văn bản thành vector, `VectorStore` làm giao diện lưu và tìm kiếm, và PGvector để lưu vector trong PostgreSQL.

Sau khi hoàn thành, bạn có thể gửi một yêu cầu HTTP để nạp hai đoạn chính sách mẫu, rồi gửi câu hỏi có cách diễn đạt khác với nội dung gốc để kiểm tra khả năng tìm kiếm theo ý nghĩa. Đây là bước chạy thử tối thiểu cho module `SPRING_AI_EMBEDDINGS_VECTOR_STORE`; các phần đọc PDF, chia tài liệu lớn, phân quyền và đánh giá retrieval sẽ được mở rộng sau khi pipeline cơ bản hoạt động.

## 1. Luồng sẽ chạy

```mermaid
flowchart TD
    A[POST /api/knowledge/sample] --> B[Tạo các Document và metadata]
    B --> C[VectorStore.add]
    C --> D[EmbeddingModel tạo vector]
    D --> E[(PostgreSQL + PGvector)]
    F[GET /api/knowledge/search?q=...] --> G[VectorStore.similaritySearch]
    G --> H[EmbeddingModel tạo vector câu hỏi]
    H --> I[PGvector tìm các vector gần nhất]
    E --> I
    I --> J[Danh sách Document phù hợp]
```

Hai điểm cần nhớ khi chạy thử:

- Ứng dụng gọi `vectorStore.add(...)` và `vectorStore.similaritySearch(...)`. Khi adapter đã được cấu hình với embedding model, vector store tự gọi model để tạo vector cho tài liệu và câu hỏi.
- `similaritySearch` trả về các đoạn tài liệu phù hợp. Nó chưa tạo câu trả lời bằng mô hình chat; bước tạo câu trả lời dựa trên các đoạn tìm được thuộc quy trình RAG.

## 2. Chuẩn bị PostgreSQL có PGvector

Có thể chạy PostgreSQL kèm extension PGvector bằng Docker Compose. Tạo file `compose.yaml` ở thư mục dự án:

```yaml
services:
  postgres:
    image: pgvector/pgvector:pg16
    container_name: spring-ai-pgvector
    environment:
      POSTGRES_DB: springai
      POSTGRES_USER: app
      POSTGRES_PASSWORD: local-dev-password
    ports:
      - "5432:5432"
    volumes:
      - pgvector-data:/var/lib/postgresql/data
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U app -d springai"]
      interval: 5s
      timeout: 3s
      retries: 10

volumes:
  pgvector-data:
```

Khởi động database:

```powershell
docker compose up -d
docker compose ps
```

Image `pgvector/pgvector` đã đóng gói extension PGvector. Spring AI có thể khởi tạo extension, bảng và index khi bật `initialize-schema`. Tài khoản database cần đủ quyền cho thao tác khởi tạo lần đầu. Nếu tổ chức quản lý extension riêng, quản trị viên database có thể tạo extension trước:

```sql
CREATE EXTENSION IF NOT EXISTS vector;
```

Kiểm tra PostgreSQL sẵn sàng trước khi chạy ứng dụng. Nếu cổng `5432` đã được chương trình khác sử dụng, đổi port phía host trong Compose và cập nhật JDBC URL tương ứng.

## 3. Thêm dependency Spring AI

Ví dụ dưới đây dùng Maven. Đặt phiên bản Spring AI BOM tương thích với phiên bản Spring Boot đang dùng trong dự án; các dependency của Spring AI nên cùng một phiên bản BOM.

```xml
<properties>
    <spring-ai.version>YOUR_COMPATIBLE_SPRING_AI_VERSION</spring-ai.version>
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
        <artifactId>spring-boot-starter-web</artifactId>
    </dependency>
    <dependency>
        <groupId>org.postgresql</groupId>
        <artifactId>postgresql</artifactId>
        <scope>runtime</scope>
    </dependency>
</dependencies>
```

Nếu dự án dùng Gradle, thêm cùng các artifact `spring-ai-starter-model-openai`, `spring-ai-starter-vector-store-pgvector` và `spring-boot-starter-web`, đồng thời import Spring AI BOM trong dependency management của Gradle. Tên starter và cấu hình có thể thay đổi giữa các dòng phiên bản; hãy đối chiếu tài liệu đúng phiên bản mà dự án khóa.

## 4. Cấu hình embedding model và PGvector

Tạo hoặc cập nhật `src/main/resources/application.yml`:

```yaml
spring:
  datasource:
    url: jdbc:postgresql://localhost:5432/springai
    username: app
    password: ${DB_PASSWORD:local-dev-password}
  ai:
    openai:
      api-key: ${OPENAI_API_KEY}
      embedding:
        options:
          model: text-embedding-3-small
    vectorstore:
      pgvector:
        initialize-schema: true
        dimensions: 1536
        distance-type: COSINE_DISTANCE
        index-type: HNSW
```

Giải thích các giá trị chính:

| Cấu hình | Ý nghĩa |
|---|---|
| `spring.ai.openai.api-key` | API key để gọi dịch vụ embedding; lấy từ biến môi trường `OPENAI_API_KEY`. |
| `embedding.options.model` | Model tạo embedding. Ví dụ này dùng `text-embedding-3-small`. |
| `datasource.url` | Địa chỉ PostgreSQL đang chạy trong Compose. |
| `initialize-schema` | Cho phép adapter khởi tạo schema cần thiết khi phát triển. |
| `dimensions` | Số chiều vector mà cột PGvector lưu trữ. Với model ví dụ, cấu hình 1536 chiều. |
| `distance-type` | Phép đo khoảng cách dùng để xếp hạng vector; ví dụ chọn cosine distance. |
| `index-type` | Kiểu index tìm kiếm gần đúng; ví dụ chọn HNSW. |

Số chiều phải khớp với embedding model và cấu hình vector store. Nếu đổi model hoặc tùy chỉnh số chiều đầu ra, hãy kiểm tra lại cấu hình và lập kế hoạch tạo lại vector đã lưu. HNSW có thể giúp tìm kiếm nhanh trên tập dữ liệu lớn nhưng tiêu tốn tài nguyên để xây dựng và duy trì index; với tập dữ liệu thử nghiệm nhỏ, mục tiêu trước tiên là xác nhận luồng hoạt động.

Không ghi API key thật vào file cấu hình hoặc Git. Trên PowerShell, thiết lập biến môi trường cho cửa sổ terminal hiện tại:

```powershell
$env:OPENAI_API_KEY = "your-api-key"
$env:DB_PASSWORD = "local-dev-password"
```

Mỗi lần nạp tài liệu hoặc tìm kiếm, ứng dụng có thể gọi dịch vụ embedding và phát sinh mức sử dụng theo nhà cung cấp/model. Giữ dữ liệu thử nghiệm nhỏ và theo dõi hạn mức trong quá trình thực hành.

Khi chạy ở môi trường chia sẻ hoặc production, dùng secret manager và tài khoản database có quyền tối thiểu. `initialize-schema: true` phù hợp cho môi trường phát triển; môi trường production nên quản lý schema và index bằng quy trình migration có kiểm soát.

## 5. Tạo endpoint thêm và tìm kiếm tài liệu

Tạo `KnowledgeController.java` trong package component-scan của ứng dụng Spring Boot:

```java
package com.example.demo;

import java.util.List;
import java.util.Map;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/knowledge")
public class KnowledgeController {

    private final VectorStore vectorStore;

    public KnowledgeController(VectorStore vectorStore) {
        this.vectorStore = vectorStore;
    }

    @PostMapping("/sample")
    public Map<String, String> addSampleDocuments() {
        List<Document> documents = List.of(
            new Document(
                "Khách hàng được yêu cầu hoàn tiền trong vòng 30 ngày kể từ ngày mua. "
                    + "Yêu cầu cần có mã đơn hàng hợp lệ.",
                Map.of(
                    "source", "refund-policy",
                    "category", "policy",
                    "tenantId", "demo"
                )
            ),
            new Document(
                "Sản phẩm còn bảo hành có thể được gửi đến trung tâm dịch vụ để kiểm tra "
                    + "và sửa chữa theo điều kiện bảo hành.",
                Map.of(
                    "source", "warranty-guide",
                    "category", "support",
                    "tenantId", "demo"
                )
            )
        );

        vectorStore.add(documents);
        return Map.of("message", "Đã gửi 2 tài liệu vào vector store.");
    }

    @GetMapping("/search")
    public List<SearchResult> search(@RequestParam("q") String query) {
        SearchRequest request = SearchRequest.builder()
            .query(query)
            .topK(5)
            .build();

        return vectorStore.similaritySearch(request).stream()
            .map(document -> new SearchResult(
                document.getText(),
                document.getMetadata()
            ))
            .toList();
    }

    public record SearchResult(String text, Map<String, Object> metadata) {}
}
```

Thay `com.example.demo` bằng package thực tế của ứng dụng. Spring Boot cần quét được package chứa controller. Khi ứng dụng khởi tạo, starter cung cấp `EmbeddingModel` và PGvector `VectorStore` dựa trên cấu hình; Spring inject `VectorStore` vào controller.

Endpoint `POST /sample` tạo hai `Document`. Mỗi tài liệu có nội dung và metadata để nhận diện nguồn, nhóm nội dung và tenant. Lệnh `vectorStore.add(documents)` gửi nội dung tới embedding model, sau đó adapter lưu văn bản, vector và metadata trong PGvector.

Endpoint `GET /search` nhận câu hỏi, tạo `SearchRequest` với giới hạn năm kết quả và gọi `similaritySearch`. Adapter tạo embedding cho câu hỏi, tìm các vector gần nhất rồi trả về các `Document` có nội dung và metadata. Ví dụ cố ý chưa đặt `similarityThreshold` để lần chạy đầu dễ quan sát kết quả; sau đó có thể thử ngưỡng phù hợp với model và tập dữ liệu.

## 6. Khởi động và gửi yêu cầu thử nghiệm

Giữ PostgreSQL đang chạy, sau đó mở terminal tại thư mục dự án và khởi động Spring Boot. Với Maven Wrapper trên Windows:

```powershell
.\mvnw.cmd spring-boot:run
```

Với Gradle Wrapper:

```powershell
.\gradlew.bat bootRun
```

Khi ứng dụng khởi động thành công và kết nối được PostgreSQL, gửi yêu cầu thêm tài liệu. Trong PowerShell:

```powershell
Invoke-RestMethod -Method Post -Uri "http://localhost:8080/api/knowledge/sample"
```

Kết quả mong đợi:

```json
{
  "message": "Đã gửi 2 tài liệu vào vector store."
}
```

Tiếp theo, tìm bằng một câu hỏi không trùng nguyên văn với tài liệu:

```powershell
Invoke-RestMethod -Uri "http://localhost:8080/api/knowledge/search?q=Làm sao lấy lại tiền sau khi mua hàng?"
```

Kết quả dự kiến có tài liệu `refund-policy` ở vị trí đầu hoặc trong nhóm kết quả đầu, vì nội dung nói về điều kiện hoàn tiền. Hình thức JSON sẽ tương tự:

```json
[
  {
    "text": "Khách hàng được yêu cầu hoàn tiền trong vòng 30 ngày kể từ ngày mua. Yêu cầu cần có mã đơn hàng hợp lệ.",
    "metadata": {
      "source": "refund-policy",
      "category": "policy",
      "tenantId": "demo"
    }
  }
]
```

Thứ tự và số lượng kết quả thực tế phụ thuộc model embedding, adapter, index và dữ liệu đang có trong database. Đây là ví dụ minh họa kết quả có thể nhận được, không phải output cố định của mọi lần chạy.

**Lưu ý:** mỗi lần gọi `POST /sample` sẽ thêm các bản ghi mẫu lần nữa. Chỉ gọi một lần cho lần chạy đầu, hoặc xóa dữ liệu thử nghiệm trước khi nạp lại. Ứng dụng thực tế cần định danh ổn định cho tài liệu/chunk và xử lý cập nhật, xóa để tránh kết quả trùng hoặc lỗi thời.

## 7. Thử lọc theo metadata

Khi đã thấy kết quả tìm kiếm, có thể giới hạn phạm vi bằng metadata. Ví dụ, thay phần tạo `SearchRequest` trong endpoint tìm kiếm bằng:

```java
SearchRequest request = SearchRequest.builder()
    .query(query)
    .topK(5)
    .filterExpression("tenantId == 'demo' && category == 'policy'")
    .build();
```

Filter chỉ trả về tài liệu có `tenantId` là `demo` và `category` là `policy`. Các khóa được lọc phải tồn tại trong metadata và được adapter hỗ trợ. Cú pháp filter có thể khác nhau giữa các vector store; hãy kiểm tra khả năng của PGvector adapter theo phiên bản Spring AI đang dùng.

Trong ứng dụng nhiều tenant, tenant phải lấy từ danh tính đã xác thực ở phía máy chủ. Không cho client tự chọn tenant để truy vấn dữ liệu. Điều kiện phân quyền phải được áp dụng cho mọi truy vấn, kể cả khi client bỏ qua hoặc sửa tham số filter.

## 8. Mở rộng từ tài liệu mẫu sang tài liệu thật

Ví dụ trên xem mỗi `Document` là một đoạn ngắn để tập trung vào việc xác nhận tích hợp. Với PDF, DOCX hoặc văn bản dài, cần thêm các bước đọc, chuẩn hóa và chia đoạn trước khi gọi `add`.

Ví dụ minh họa cách dùng `TokenTextSplitter` với một `Document` đã có nội dung:

```java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.transformer.splitter.TokenTextSplitter;

TokenTextSplitter splitter = new TokenTextSplitter();
List<Document> chunks = splitter.apply(List.of(sourceDocument));
vectorStore.add(chunks);
```

Khi mở rộng pipeline, cần kiểm tra metadata có được giữ trên từng chunk hay không. Mỗi chunk nên có thông tin nguồn như `sourceId`, `page`, `section` hoặc `chunkIndex` để có thể truy nguyên kết quả. Kích thước chunk và overlap cần được điều chỉnh theo loại tài liệu, giới hạn model và chất lượng truy xuất đo được.

Sau khi thêm tài liệu thật, hãy lưu phiên bản nguồn và xây dựng quy trình đồng bộ: tài liệu thay đổi thì cập nhật các chunk liên quan; tài liệu bị thu hồi thì xóa toàn bộ chunk của nguồn đó. Không để một tài liệu cũ tiếp tục xuất hiện trong kết quả chỉ vì vector của nó vẫn còn trong database.

## 9. Kiểm tra lỗi thường gặp

| Hiện tượng | Nguyên nhân thường gặp | Cách xử lý |
|---|---|---|
| Ứng dụng không kết nối được database | Container chưa sẵn sàng, sai port hoặc sai thông tin đăng nhập | Chạy `docker compose ps`, xem log container và đối chiếu JDBC URL, username, password. |
| Không tạo được extension hoặc bảng | Database role thiếu quyền hoặc schema chưa được khởi tạo | Tạo extension `vector` bằng tài khoản có quyền phù hợp; kiểm tra `initialize-schema` và quyền schema. |
| Không tạo được embedding | Thiếu `OPENAI_API_KEY`, key không hợp lệ hoặc dịch vụ từ chối yêu cầu | Kiểm tra biến môi trường, quyền sử dụng model, hạn mức và log lỗi từ nhà cung cấp. |
| Lỗi số chiều vector | `dimensions` không khớp với model hoặc schema hiện có | Đối chiếu số chiều model với cấu hình PGvector; tạo lại schema/vector khi thay đổi không gian embedding. |
| Tìm kiếm không có kết quả | Chưa gọi endpoint nạp, filter quá chặt hoặc database đang trỏ sang nơi khác | Gọi `POST /sample`, kiểm tra datasource và thử truy vấn không filter. |
| Kết quả có bản ghi lặp | Đã gọi endpoint nạp mẫu nhiều lần | Xóa dữ liệu thử nghiệm hoặc dùng ID ổn định và quy trình cập nhật có kiểm soát. |
| Kết quả không liên quan | Nội dung mẫu quá ít, câu hỏi mơ hồ hoặc model không phù hợp | Thử câu hỏi cụ thể hơn, thêm dữ liệu đại diện và đánh giá chất lượng trên tập câu hỏi thực tế. |

Khi điều tra lỗi, lần lượt xác nhận database hoạt động, ứng dụng kết nối được, endpoint thêm tài liệu chạy thành công, embedding được tạo, rồi mới kiểm tra truy vấn. Trình tự này giúp khoanh vùng lỗi theo từng ranh giới của pipeline.

## 10. Kết quả cần xác nhận

Sau bài thực hành, cần giải thích được các điểm sau:

1. `Document` mang nội dung và metadata nào được lưu vào vector store.
2. `VectorStore.add(...)` phối hợp với `EmbeddingModel` như thế nào để tạo và lưu vector.
3. `similaritySearch(...)` biến câu hỏi thành vector và lấy các đoạn gần nhất ra sao.
4. PGvector cần đúng số chiều và kiểu khoảng cách để so sánh vector.
5. Metadata filter giới hạn kết quả như thế nào và vì sao điều kiện tenant phải được kiểm soát phía máy chủ.

Khi hai endpoint thêm và tìm kiếm hoạt động, bạn đã xác nhận được đường đi cơ bản từ văn bản tới embedding, từ embedding tới PGvector và từ câu hỏi tới các đoạn tài liệu liên quan. Đây là nền tảng để tiếp tục tích hợp reader, chunking cho tài liệu lớn, đánh giá chất lượng truy xuất và tối ưu chi phí trong ứng dụng Spring AI.
