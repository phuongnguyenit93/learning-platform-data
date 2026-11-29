# Xây công cụ tìm kiếm ngữ nghĩa tài liệu tiếng Việt từ đầu đến cuối

Bài thực hành này xây dựng một dịch vụ tìm kiếm ngữ nghĩa cho tài liệu tiếng Việt bằng Spring AI, PostgreSQL và PGvector. Người dùng gửi tài liệu đã được trích xuất thành văn bản; ứng dụng chia nội dung thành các đoạn nhỏ, tạo embeddings, lưu cùng metadata vào vector store, rồi nhận câu hỏi tiếng Việt và trả về những đoạn có ý nghĩa gần nhất. Toàn bộ luồng được tổ chức quanh hai abstraction chính của Spring AI: <code>EmbeddingModel</code> tạo vector và <code>VectorStore</code> quản lý việc lưu, lọc và tìm kiếm vector.

Kết quả mong đợi là một ứng dụng có thể chạy được trong môi trường phát triển, có API ingest và search, giới hạn kết quả theo tenant, và có bộ câu hỏi để đánh giá chất lượng truy xuất. Bài thực hành tập trung vào việc ghép các thành phần thành một pipeline hoàn chỉnh. Phần đọc file, OCR hoặc connector có thể được bổ sung sau mà không phải viết lại logic embedding và tìm kiếm.

## 1. Kiến trúc và luồng dữ liệu

Dịch vụ có hai luồng độc lập.

**Luồng ingest** nhận văn bản nguồn, xác thực quyền, tạo mã nguồn, chia chunk, gắn metadata do máy chủ quản lý và gọi <code>VectorStore.add</code>. Với adapter PGvector, thao tác thêm tài liệu thường sử dụng <code>EmbeddingModel</code> được cấu hình để tạo vector trước khi ghi vào PostgreSQL.

**Luồng query** nhận câu hỏi, lấy tenant từ danh tính đã xác thực, tạo filter metadata ở phía máy chủ và gọi <code>VectorStore.similaritySearch</code>. Adapter có thể tạo embedding cho câu hỏi rồi truy vấn vector gần nhất. Ứng dụng trả về nội dung, tiêu đề và vị trí chunk để giao diện có thể hiển thị ngữ cảnh.

~~~mermaid
flowchart TD
    A[Van ban tai len] --> B[Xac thuc va kiem tra]
    B --> C[TokenTextSplitter]
    C --> D[Gan metadata tin cay]
    D --> E[EmbeddingModel]
    E --> F[PGvector]
    Q[Cau hoi tieng Viet] --> R[Lay tenant tu principal]
    R --> S[EmbeddingModel]
    S --> T[Similarity search + tenant filter]
    F --> T
    T --> U[Tra ve cac chunk lien quan]
~~~

Mỗi chunk được lưu với các trường metadata như:

| Trường | Mục đích | Nguồn giá trị |
|---|---|---|
| <code>tenant_id</code> | Cách ly dữ liệu giữa tenant | Principal đã xác thực |
| <code>source_id</code> | Nhóm các chunk thuộc cùng tài liệu | Máy chủ sinh |
| <code>title</code> | Hiển thị nguồn trong kết quả | Dữ liệu đã được kiểm tra |
| <code>chunk_index</code> | Xác định vị trí đoạn trong tài liệu | Pipeline ingest |
| <code>language</code> | Phân loại ngôn ngữ | Chính sách ingest, ví dụ <code>vi</code> |
| <code>ingested_at</code> | Truy vết thời điểm nhập | Đồng hồ máy chủ |

Metadata quyền truy cập phải được tạo từ danh tính và chính sách của ứng dụng. Không lấy <code>tenant_id</code> từ request body hoặc để tài liệu tự khai quyền đọc.

## 2. Chuẩn bị môi trường

Cần có:

- JDK tương thích với phiên bản Spring Boot được chọn.
- Maven hoặc Gradle.
- Docker để chạy PostgreSQL có extension PGvector.
- API key của embedding provider được cấu hình qua biến môi trường.
- Một phiên bản Spring AI thống nhất giữa BOM và các starter.

Ví dụ dưới đây dùng Maven. Tên artifact và cấu hình có thể thay đổi giữa các release train của Spring AI; hãy chọn cùng một phiên bản BOM và starter theo tài liệu của phiên bản dự án.

### 2.1. Khai báo dependency

Import Spring AI BOM trong phần <code>dependencyManagement</code>:

~~~xml
<properties>
    <spring-ai.version>SPRING_AI_VERSION</spring-ai.version>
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
~~~

Thêm các dependency cần thiết vào <code>dependencies</code>:

~~~xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-web</artifactId>
    </dependency>

    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-validation</artifactId>
    </dependency>

    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-security</artifactId>
    </dependency>

    <dependency>
        <groupId>org.springframework.ai</groupId>
        <artifactId>spring-ai-starter-model-openai</artifactId>
    </dependency>

    <dependency>
        <groupId>org.springframework.ai</groupId>
        <artifactId>spring-ai-starter-vector-store-pgvector</artifactId>
    </dependency>
</dependencies>
~~~

Starter OpenAI cung cấp <code>EmbeddingModel</code>; starter PGvector cấu hình <code>VectorStore</code> sử dụng PostgreSQL. Nếu dự án dùng một provider embeddings khác, thay starter tương ứng và giữ cấu hình vector store phù hợp với model đó.

### 2.2. Chạy PostgreSQL và PGvector

Tạo file Compose trong dự án thực hành:

~~~yaml
services:
  postgres:
    image: pgvector/pgvector:pg16
    container_name: semantic-search-postgres
    environment:
      POSTGRES_DB: semantic_search
      POSTGRES_USER: semantic_app
      POSTGRES_PASSWORD: local_dev_password
    ports:
      - "5432:5432"
    volumes:
      - semantic_search_data:/var/lib/postgresql/data

volumes:
  semantic_search_data:
~~~

Khởi động database:

~~~bash
docker compose up -d
~~~

Image đã tích hợp PGvector. Tài khoản và mật khẩu ở trên chỉ dành cho môi trường local; môi trường chia sẻ hoặc production cần secret riêng, quyền database tối thiểu và quản lý schema bằng migration.

### 2.3. Cấu hình ứng dụng

Ví dụ <code>application.yml</code>:

~~~yaml
spring:
  datasource:
    url: jdbc:postgresql://localhost:5432/semantic_search
    username: semantic_app
    password: local_dev_password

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
        index-type: HNSW
        distance-type: COSINE_DISTANCE
~~~

Thiết lập biến môi trường <code>OPENAI_API_KEY</code> trước khi chạy ứng dụng. Model <code>text-embedding-3-small</code> thường trả vector 1536 chiều theo cấu hình mặc định; kích thước cột vector trong PGvector phải khớp với số chiều thực tế của model và cấu hình embedding. Nếu đổi model hoặc yêu cầu số chiều khác, cần kiểm tra lại schema và tạo lại embeddings tương ứng.

<code>initialize-schema: true</code> thuận tiện cho môi trường học tập. Với production, nên quản lý extension, bảng, index và quyền bằng migration có kiểm soát, sau khi xác minh adapter đang dùng yêu cầu schema nào.

## 3. Xây dựng API ingest

Trong bài thực hành, API nhận tiêu đề và nội dung văn bản UTF-8. Đây là điểm vào đơn giản để tập trung vào pipeline ngữ nghĩa. Khi triển khai thật, có thể thay phần nhận nội dung bằng upload file, object storage hoặc connector; các bước chia chunk, gắn metadata và ghi vector vẫn giữ nguyên.

### 3.1. Định nghĩa request và response

Đặt mỗi public record trong một file Java riêng cùng tên lớp, ví dụ <code>IngestDocumentRequest.java</code> và <code>IngestDocumentResponse.java</code>.

~~~java
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Size;

public record IngestDocumentRequest(
        @NotBlank
        @Size(max = 300)
        String title,

        @NotBlank
        @Size(max = 120000)
        String content
) {
}

public record IngestDocumentResponse(
        String sourceId,
        int chunkCount
) {
}
~~~

Giới hạn kích thước ở DTO là lớp kiểm tra ban đầu. Ứng dụng cũng cần giới hạn request body ở web server hoặc reverse proxy để không phải đọc một payload quá lớn vào bộ nhớ trước khi validation chạy.

### 3.2. Chia chunk và ghi VectorStore

Dùng <code>TokenTextSplitter</code> để chia văn bản thành các đoạn phù hợp cho embedding. Token splitter xử lý theo giới hạn token thay vì chỉ cắt chuỗi ở một số ký tự cố định. Cấu hình mặc định thích hợp để bắt đầu thử nghiệm; sau đó cần điều chỉnh theo model, độ dài tài liệu và chất lượng truy xuất tiếng Việt.

~~~java
import org.springframework.ai.document.Document;
import org.springframework.ai.transformer.splitter.TokenTextSplitter;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.stereotype.Service;

import java.time.Instant;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.UUID;

@Service
public class DocumentIngestionService {

    private final VectorStore vectorStore;
    private final TokenTextSplitter textSplitter = new TokenTextSplitter();

    public DocumentIngestionService(VectorStore vectorStore) {
        this.vectorStore = vectorStore;
    }

    public IngestDocumentResponse ingest(
            String tenantId,
            IngestDocumentRequest request) {

        String sourceId = UUID.randomUUID().toString();

        Map<String, Object> sourceMetadata = new HashMap<>();
        sourceMetadata.put("tenant_id", tenantId);
        sourceMetadata.put("source_id", sourceId);
        sourceMetadata.put("title", request.title());
        sourceMetadata.put("language", "vi");
        sourceMetadata.put("ingested_at", Instant.now().toString());

        Document source = new Document(
                sourceId,
                request.content(),
                sourceMetadata
        );

        List<Document> splitDocuments = textSplitter.split(List.of(source));
        List<Document> chunks = new ArrayList<>(splitDocuments.size());

        for (int index = 0; index < splitDocuments.size(); index++) {
            Document splitDocument = splitDocuments.get(index);

            // Sao chép metadata và ghi đè các trường bảo mật từ máy chủ.
            Map<String, Object> metadata =
                    new HashMap<>(splitDocument.getMetadata());
            metadata.put("tenant_id", tenantId);
            metadata.put("source_id", sourceId);
            metadata.put("title", request.title());
            metadata.put("language", "vi");
            metadata.put("chunk_index", index);
            metadata.put("ingested_at", sourceMetadata.get("ingested_at"));

            String chunkId = sourceId + ":" + index;
            chunks.add(new Document(
                    chunkId,
                    splitDocument.getText(),
                    metadata
            ));
        }

        if (chunks.isEmpty()) {
            throw new IllegalArgumentException(
                    "Nội dung không tạo được chunk hợp lệ"
            );
        }

        // VectorStore dùng EmbeddingModel đã được cấu hình để tạo vector.
        vectorStore.add(chunks);

        return new IngestDocumentResponse(sourceId, chunks.size());
    }
}
~~~

Đoạn mã thể hiện một lần ingest mới. <code>sourceId</code> do máy chủ sinh, còn <code>tenantId</code> được truyền từ principal đã xác thực. Metadata được sao chép từ chunk rồi ghi đè các trường quyền bằng dữ liệu tin cậy. Điều này ngăn nội dung đầu vào tự đặt tenant hoặc nguồn sở hữu.

Các ID chunk trong ví dụ ổn định trong phạm vi một <code>sourceId</code>. Nếu client gửi lại cùng request, ví dụ sẽ tạo một nguồn mới. Một ứng dụng thực tế cần idempotency key gắn với tenant và thao tác ingest để tránh tạo bản sao khi client retry. Khi cập nhật tài liệu đã có, cần có chiến lược thay thế toàn bộ chunk của nguồn, xử lý các chunk cũ bị dư khi nội dung ngắn lại và phục hồi nếu ghi dở dang. Hành vi upsert hoặc delete theo filter còn phụ thuộc adapter và backend.

### 3.3. Lấy tenant từ danh tính đã xác thực

Ví dụ này giả định ứng dụng đã cấu hình Spring Security và principal có trường tenant:

~~~java
public record AppPrincipal(
        String userId,
        String tenantId
) {
}
~~~

Trong hệ thống thật, principal phải được tạo từ token/session đã xác minh. Không để client tự gửi tenant ID trong body rồi dùng trực tiếp cho ingest hoặc search.

## 4. Xây dựng API tìm kiếm ngữ nghĩa

Tìm kiếm cần thực hiện hai việc: tạo vector cho câu hỏi và tìm những vector gần nhất. Ứng dụng dùng filter metadata để giới hạn tài liệu theo tenant của người đang đăng nhập.

~~~java
import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.ai.vectorstore.filter.Filter;
import org.springframework.ai.vectorstore.filter.FilterExpressionBuilder;
import org.springframework.stereotype.Service;

import java.util.List;
import java.util.Objects;

@Service
public class SemanticSearchService {

    private final VectorStore vectorStore;

    public SemanticSearchService(VectorStore vectorStore) {
        this.vectorStore = vectorStore;
    }

    public List<SearchHit> search(
            String tenantId,
            String question,
            int requestedTopK) {

        if (question == null || question.isBlank()) {
            throw new IllegalArgumentException("Câu hỏi không được để trống");
        }

        int topK = Math.max(1, Math.min(requestedTopK, 20));

        Filter.Expression tenantFilter = new FilterExpressionBuilder()
                .eq("tenant_id", tenantId)
                .build();

        SearchRequest searchRequest = SearchRequest.builder()
                .query(question)
                .topK(topK)
                .filterExpression(tenantFilter)
                .build();

        List<Document> documents =
                vectorStore.similaritySearch(searchRequest);

        return documents.stream()
                .map(document -> new SearchHit(
                        document.getId(),
                        Objects.toString(
                                document.getMetadata().get("title"), ""
                        ),
                        Objects.toString(
                                document.getMetadata().get("chunk_index"), ""
                        ),
                        document.getText()
                ))
                .toList();
    }
}

public record SearchHit(
        String chunkId,
        String title,
        String chunkIndex,
        String content
) {
}
~~~

Đặt <code>SearchHit</code> trong file riêng <code>SearchHit.java</code>. Các lớp ví dụ cần nằm trong package mà controller và service cùng truy cập được.

<code>SearchRequest</code> nhận câu hỏi, số lượng kết quả và biểu thức filter. Filter được xây dựng từ <code>tenantId</code> của principal; không nhận filter expression tùy ý từ client. Adapter sẽ dùng <code>EmbeddingModel</code> đã cấu hình để biến câu hỏi thành vector trước khi tìm kiếm nếu API tìm kiếm của adapter hoạt động theo query text.

Một filter metadata chỉ có hiệu lực khi adapter hỗ trợ và thực thi filter đúng cách. Hãy xác minh với PGvector bằng integration test rằng dữ liệu của tenant khác không xuất hiện trong kết quả. Với dữ liệu nhạy cảm, nên bổ sung kiểm soát quyền ở tầng API và database theo mô hình bảo mật của hệ thống.

## 5. Kết nối hai API

Controller kết hợp service ingest và search. <code>AppPrincipal</code> là principal do cấu hình bảo mật của ứng dụng cung cấp.

~~~java
import jakarta.validation.Valid;
import jakarta.validation.constraints.NotBlank;
import org.springframework.validation.annotation.Validated;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.web.bind.annotation.*;

import java.util.List;

@RestController
@RequestMapping("/api")
@Validated
public class SemanticSearchController {

    private final DocumentIngestionService ingestionService;
    private final SemanticSearchService searchService;

    public SemanticSearchController(
            DocumentIngestionService ingestionService,
            SemanticSearchService searchService) {
        this.ingestionService = ingestionService;
        this.searchService = searchService;
    }

    @PostMapping("/documents")
    public IngestDocumentResponse ingest(
            @AuthenticationPrincipal AppPrincipal principal,
            @Valid @RequestBody IngestDocumentRequest request) {

        return ingestionService.ingest(
                principal.tenantId(),
                request
        );
    }

    @GetMapping("/search")
    public List<SearchHit> search(
            @AuthenticationPrincipal AppPrincipal principal,
            @RequestParam @NotBlank String q,
            @RequestParam(defaultValue = "5") int topK) {

        return searchService.search(
                principal.tenantId(),
                q,
                topK
        );
    }
}
~~~

Trong cấu hình bảo mật thực tế, hai endpoint phải yêu cầu xác thực. Nếu principal không có tenant hoặc người dùng không được phép ingest, controller/service cần từ chối request bằng lỗi phù hợp. Có thể bổ sung phân quyền riêng cho thao tác quản lý nguồn và thao tác tìm kiếm.

## 6. Chạy thử với tài liệu tiếng Việt

Sau khi khởi động PostgreSQL và chạy Spring Boot, gửi một tài liệu mẫu. Thay token minh họa bằng access token hợp lệ của ứng dụng:

~~~bash
curl -X POST http://localhost:8080/api/documents \
  -H "Authorization: Bearer ACCESS_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "title": "Embedding và tìm kiếm ngữ nghĩa",
    "content": "Embedding chuyển văn bản thành vector số để biểu diễn ý nghĩa. Những văn bản có nội dung gần nhau thường có vector gần nhau theo một hàm khoảng cách. VectorStore lưu vector cùng metadata và hỗ trợ tìm kiếm các đoạn phù hợp với câu hỏi. Trong hệ thống RAG, tài liệu thường được chia thành chunk trước khi tạo embedding để kết quả truy xuất có ngữ cảnh vừa đủ."
  }'
~~~

Response ví dụ:

~~~json
{
  "sourceId": "7f9d6c8e-3d9c-4c83-ae9d-8d8a1f4a2c10",
  "chunkCount": 1
}
~~~

Mã nguồn và số chunk thực tế sẽ khác tùy nội dung, tokenizer và cấu hình splitter.

Thêm tài liệu thứ hai để tạo tập dữ liệu có nhiều chủ đề:

~~~bash
curl -X POST http://localhost:8080/api/documents \
  -H "Authorization: Bearer ACCESS_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "title": "PGvector và chỉ mục vector",
    "content": "PGvector mở rộng PostgreSQL để lưu trữ vector và thực hiện phép tìm kiếm lân cận. Hệ thống có thể sử dụng chỉ mục HNSW hoặc IVFFlat để tăng tốc truy vấn gần đúng. Việc chọn chỉ mục phụ thuộc kích thước dữ liệu, độ trễ mục tiêu, bộ nhớ và yêu cầu recall. Metadata filter giúp giới hạn kết quả theo nguồn hoặc tenant."
  }'
~~~

Sau đó đặt câu hỏi theo ý nghĩa thay vì lặp nguyên văn tài liệu:

~~~bash
curl --get http://localhost:8080/api/search \
  -H "Authorization: Bearer ACCESS_TOKEN" \
  --data-urlencode "q=Làm thế nào để tăng tốc tìm kiếm các vector trong PostgreSQL?" \
  --data-urlencode "topK=5"
~~~

Kết quả kỳ vọng là đoạn nói về PGvector và chỉ mục vector được xếp gần đầu. Đây là kỳ vọng kiểm thử, không phải thứ tự cố định: kết quả phụ thuộc model embeddings, chunk, dữ liệu và cấu hình index.

Thử một câu hỏi khác:

~~~bash
curl --get http://localhost:8080/api/search \
  -H "Authorization: Bearer ACCESS_TOKEN" \
  --data-urlencode "q=Vì sao cần chuyển nội dung thành biểu diễn số trước khi tìm kiếm?" \
  --data-urlencode "topK=5"
~~~

Đoạn giải thích embeddings nên xuất hiện trong kết quả. Nếu hai tenant có dữ liệu riêng, hãy đăng nhập bằng hai principal khác nhau và xác nhận mỗi tenant chỉ nhìn thấy tài liệu của mình.

## 7. Đánh giá chất lượng truy xuất

Một API trả về kết quả không có nghĩa công cụ tìm kiếm đã hữu ích. Hãy tạo một bộ câu hỏi tiếng Việt và gắn với tài liệu hoặc chunk kỳ vọng. Bộ dữ liệu nhỏ có thể bắt đầu như sau:

| Câu hỏi | Tài liệu liên quan kỳ vọng | Mục tiêu kiểm tra |
|---|---|---|
| Embedding biểu diễn nội dung như thế nào? | Embedding và tìm kiếm ngữ nghĩa | Truy xuất theo khái niệm |
| PGvector hỗ trợ loại chỉ mục nào? | PGvector và chỉ mục vector | Truy xuất thuật ngữ kỹ thuật |
| Chunk quá nhỏ gây ảnh hưởng gì? | Tài liệu về chunking | Truy xuất quan hệ nguyên nhân |
| Vì sao phải lọc theo tenant? | Tài liệu về metadata và phân quyền | Truy xuất chính sách truy cập |
| Khi nào cần đánh giá recall@k? | Tài liệu đánh giá retrieval | Truy xuất nội dung đánh giá |

Với mỗi câu hỏi, ghi lại tập tài liệu liên quan đã được chuyên gia xác nhận. Sau đó tính các chỉ số:

\[
Precision@k =
\frac{\text{số kết quả liên quan trong top-k}}{k}
\]

\[
Recall@k =
\frac{\text{số tài liệu liên quan trong top-k}}
{\text{tổng số tài liệu liên quan đã gán nhãn}}
\]

MRR (Mean Reciprocal Rank) đo vị trí xuất hiện của kết quả liên quan đầu tiên. Nếu kết quả đúng thường nằm ở vị trí đầu, reciprocal rank cao hơn. Nên đánh giá cả trường hợp không có tài liệu phù hợp để kiểm tra hệ thống có trả về tập rỗng hợp lý hay không.

Khi thay chunk size, overlap, model embeddings, distance metric hoặc topK, hãy chạy lại cùng bộ câu hỏi. So sánh recall@k, precision@k, MRR và latency. Không chọn cấu hình chỉ vì truy vấn nhanh hơn nếu kết quả liên quan bị tụt đáng kể.

## 8. Tinh chỉnh chunking cho tiếng Việt

Tài liệu tiếng Việt có thể chứa dấu câu, tiêu đề, bảng, danh sách và các đoạn văn có độ dài rất khác nhau. Chunk quá lớn đưa nhiều chủ đề vào một vector; chunk quá nhỏ làm mất ngữ cảnh và tăng số lần gọi embedding.

Bắt đầu với cấu hình splitter mặc định, sau đó thử các chiến lược:

- Chia theo tiêu đề và đoạn văn trước khi áp dụng giới hạn token.
- Giữ câu hoặc đoạn văn cùng nhau khi có thể.
- Giữ metadata nguồn và vị trí chunk để hiển thị trích dẫn.
- Thử các kích thước chunk khác nhau trên cùng bộ câu hỏi.
- Chỉ thêm overlap khi kết quả đánh giá cho thấy ranh giới chunk làm mất ngữ cảnh.
- Kiểm tra tài liệu có bảng, mã nguồn và danh sách vì cách chia theo câu có thể không phù hợp.

Không mặc định số từ cách nhau bằng khoảng trắng tương ứng với số token của embedding model. Tiếng Việt có cách biểu diễn từ và token phụ thuộc tokenizer. Nên dùng token splitter tương thích hoặc đo token thực tế từ provider khi có thể.

## 9. Metadata, phân quyền và vòng đời tài liệu

Metadata làm cho kết quả vector có thể lọc và quản lý. Ngoài tenant, source và title, ứng dụng có thể lưu loại nguồn, ngày hiệu lực, phiên bản tài liệu, nhãn truy cập hoặc trạng thái xử lý. Chỉ lưu những trường cần cho tìm kiếm, phân quyền, truy vết và giao diện.

Một số quy tắc quan trọng:

1. Gắn tenant từ principal đã xác thực.
2. Tạo source ID và chunk ID ở phía máy chủ.
3. Không cho metadata của tài liệu ghi đè trường bảo mật.
4. Tạo filter ở phía server cho mọi query.
5. Kiểm tra filter bằng integration test với nhiều tenant.
6. Khi tài liệu được thay thế hoặc thu hồi, xóa hoặc vô hiệu hóa toàn bộ chunk liên quan.
7. Theo dõi phiên bản embedding model và pipeline để biết khi nào phải tái tạo vector.

Nếu re-ingest tài liệu, tránh để lại chunk cũ khi nội dung mới ngắn hơn. Một chiến lược an toàn hơn là ghi các chunk vào generation mới, kiểm tra đủ số lượng và metadata, rồi chuyển generation đang hoạt động. Có thể dùng trạng thái nguồn và manifest trong database nghiệp vụ để quản lý quá trình này. Chi tiết transaction và phục hồi ghi dở dang cần được thiết kế theo khả năng của adapter.

## 10. Kiểm thử và xử lý lỗi

Nên có ít nhất ba lớp kiểm thử.

**Unit test** cho phần validation, tạo metadata, sinh source/chunk ID, giới hạn topK và chuyển đổi kết quả. Các test này không cần gọi embedding provider thật.

**Integration test** cho PostgreSQL/PGvector và adapter Spring AI. Kiểm tra tạo schema, ghi vector, tìm kiếm, filter metadata, chiều vector và xóa dữ liệu. Có thể dùng Testcontainers với image PGvector để có môi trường gần production. Dùng embedding model giả hoặc fixture vector có chiều cố định để test không phụ thuộc mạng; dành một bộ kiểm thử riêng cho provider thật.

**Evaluation test** chạy bộ câu hỏi đã gán nhãn, tính recall@k, precision@k và MRR. Lưu lại model, chunk config, topK, filter và phiên bản dữ liệu để so sánh giữa các lần thay đổi.

Ma trận lỗi cần kiểm tra:

| Tình huống | Dấu hiệu | Cách xử lý |
|---|---|---|
| Thiếu API key | Provider từ chối request | Kiểm tra secret và cấu hình khởi động |
| Vector dimension không khớp | Backend báo lỗi chiều vector | Đồng bộ model, dimensions và schema; tái tạo vector khi đổi model |
| PostgreSQL chưa có extension | Không tạo được vector column/index | Cài PGvector và chạy migration phù hợp |
| Ingest không tạo chunk | Response báo nội dung rỗng hoặc chunk count bằng 0 | Kiểm tra nội dung sau chuẩn hóa và giới hạn splitter |
| Search không có kết quả | Danh sách rỗng | Kiểm tra ingest, tenant filter, topK và dữ liệu đã commit |
| Kết quả sai chủ đề | Recall hoặc MRR thấp | Xem chunk, nội dung nguồn, model, filter và bộ câu hỏi |
| Query chậm | p95 tăng | Đo query embedding, pool wait, index search và post-process |
| Ghi dở dang | Một phần chunk đã lưu | Dùng manifest, idempotency và quy trình reconcile |

Không retry vô hạn với lỗi cấu hình như dimension mismatch hoặc thiếu extension. Retry có giới hạn chỉ phù hợp với lỗi tạm thời; các lỗi dữ liệu hoặc cấu hình cần được phân loại và xử lý rõ ràng.

## 11. Quan sát hiệu năng và chi phí

Tạo timer cho các giai đoạn source read, parse/chunk, embedding, vector write, query embedding và vector search. Với adapter gộp embedding vào <code>VectorStore.add</code> hoặc <code>similaritySearch</code>, cần xác minh ranh giới span trước khi diễn giải metric để không đếm trùng thời gian.

Các chỉ số nên theo dõi:

- Số tài liệu, số chunk và byte được ingest.
- Token hoặc số văn bản gửi đến embedding provider.
- Batch size, retry, lỗi và thời gian embedding.
- Thời gian ghi, số vector và thời gian index sẵn sàng truy vấn.
- Query p50/p95/p99, topK, số kết quả và filter.
- Recall@k, precision@k và MRR trên bộ đánh giá.
- Chi phí embedding theo tài liệu hoặc theo lượng token nếu provider cung cấp dữ liệu sử dụng.

Không đưa toàn bộ nội dung tài liệu, câu hỏi, API key hoặc URL chứa token vào log. Dùng source ID, trace ID và các nhãn có cardinality giới hạn để điều tra. Khi tăng batch size hoặc concurrency, phải quan sát cả throughput, latency và tỷ lệ throttling.

## 12. Checklist hoàn thành bài thực hành

- [ ] PostgreSQL với PGvector chạy được.
- [ ] Spring AI BOM và các starter tương thích cùng release train.
- [ ] Embedding API key được lấy từ biến môi trường hoặc secret store.
- [ ] Kích thước vector trong PGvector khớp model embeddings.
- [ ] API ingest kiểm tra title, content và giới hạn kích thước.
- [ ] Nội dung được chia chunk và giữ metadata nguồn.
- [ ] Tenant metadata được gắn từ principal phía server.
- [ ] API search tạo filter metadata ở phía server.
- [ ] Hai tài liệu tiếng Việt khác chủ đề được ingest và truy vấn thử.
- [ ] Kiểm thử xác nhận cách ly dữ liệu giữa hai tenant.
- [ ] Bộ câu hỏi đánh giá có nhãn liên quan và đo recall@k/precision@k/MRR.
- [ ] Có kế hoạch idempotency, cập nhật và xóa chunk khi tài liệu thay đổi.
- [ ] Có metric cho latency, throughput, retry, lỗi và chi phí embedding.

Sau bài thực hành, ứng dụng đã có một đường đi hoàn chỉnh từ văn bản tiếng Việt đến vector và từ câu hỏi đến các đoạn tài liệu liên quan. Giá trị của công cụ không chỉ nằm ở việc truy vấn trả về kết quả, mà còn ở khả năng giải thích nguồn của từng chunk, giới hạn dữ liệu theo tenant, đo được hiệu năng và đánh giá chất lượng bằng bộ câu hỏi có nhãn. Khi thay nguồn văn bản demo bằng file reader hoặc connector thật, hãy giữ nguyên các ranh giới kiểm tra, metadata và đánh giá để pipeline có thể mở rộng an toàn.
