# Phát hành thử pipeline với báo cáo chất lượng, độ trễ và chi phí

Trong bài thực hành này, bạn sẽ đưa một pipeline **SPRING_AI_RAG** qua một vòng phát hành thử có kiểm soát. Pipeline đọc tài liệu nguồn, chia chunk, tạo embedding và ghi vào PGVector; sau đó truy xuất bằng `VectorStoreDocumentRetriever`, bổ sung context bằng `ContextualQueryAugmenter`, gọi chat model và đánh giá câu trả lời bằng một bộ câu hỏi chuẩn. Cuối cùng, bạn tạo báo cáo chất lượng, độ trễ và chi phí, áp dụng release gate, chạy canary, promote candidate hoặc rollback về phiên bản đang hoạt động.

Bài lab sử dụng Spring AI 2.1.0, Spring Boot, OpenAI model integration và PostgreSQL/PGVector. Bạn cần một API key có quyền gọi chat và embedding model. Các test logic có thể chạy với fixture; phần benchmark và evaluator cần gọi model thật nên phải giới hạn số lượt, đặt ngân sách và tách chi phí đánh giá khỏi chi phí phục vụ người dùng.

## 1. Mục tiêu và tiêu chí hoàn thành

Sau bài thực hành, bạn có thể:

- Xây dựng pipeline ETL từ tài liệu nguồn đến vector store bằng `TextReader`, `TokenTextSplitter` và `VectorStore`.
- Gắn `release_id`, `source_id`, revision và metadata để cô lập dữ liệu của từng release candidate.
- Chạy cùng một golden dataset trên baseline và candidate.
- Đo retrieval hit rate, relevancy, groundedness, p50/p95 latency và token usage.
- Tính chi phí ước lượng từ giá token của model và usage thực tế.
- Tạo báo cáo Markdown có số liệu, cấu hình, giới hạn và quyết định release.
- Chỉ promote khi quality, latency và cost cùng đạt ngưỡng đã thống nhất.
- Chạy canary, theo dõi lỗi và rollback bằng cách chuyển active release pointer.

Kết quả cuối cùng của lab là hai artifact `build/release-report-<release-id>.md` và `build/release-metrics-<release-id>.properties` được tạo bởi bài kiểm thử tích hợp, cùng quyết định `PASS` hoặc `FAIL` từ release gate. File properties lưu snapshot số liệu để candidate so sánh tự động với baseline. Bản báo cáo là bằng chứng cho quyết định phát hành; nó không tự động triển khai lên production.

## 2. Kiến trúc release exercise

Ta sẽ dùng hai nguồn tài liệu: policy phát hành production và policy ứng phó sự cố, cùng một bộ câu hỏi chuẩn có cả câu hỏi không có đáp án. Mỗi candidate được index dưới một `release_id` riêng. Retriever chỉ truy vấn đúng release ID nên baseline và candidate có thể cùng tồn tại trong một vector store; `source_id` giúp đánh giá nguồn đúng trong topK.

```mermaid
flowchart TD
    A[Source Markdown] --> B[TextReader]
    B --> C[TokenTextSplitter]
    C --> D[Stable chunk IDs + release metadata]
    D --> E[PGVector candidate index]
    F[Golden question set] --> G[VectorStoreDocumentRetriever]
    E --> G
    G --> H[ContextualQueryAugmenter]
    H --> I[ChatClient / ChatModel]
    I --> J[Answer + retrieved documents + token usage]
    J --> K[Relevancy + FactChecking evaluation]
    K --> L[Quality / latency / cost report]
    L --> M{Release gate}
    M -->|PASS| N[5% canary]
    N --> O{Canary healthy?}
    O -->|Yes| P[Promote active release pointer]
    O -->|No| Q[Rollback active pointer]
    M -->|FAIL| R[Keep baseline active]
```

Pipeline được đo thành ba nhóm:

| Nhóm | Chỉ số | Cách lấy |
| --- | --- | --- |
| Chất lượng | Retrieval hit@k, relevancy pass rate, groundedness pass rate | Golden dataset và Spring AI Evaluators |
| Độ trễ | Retrieval, generation, end-to-end p50/p95 | `System.nanoTime()` và Micrometer observations |
| Chi phí | Prompt/completion/embedding tokens, USD/query, USD/1.000 queries | `ChatResponse` usage, Micrometer/provider usage và bảng giá cấu hình |

## 3. Chuẩn bị môi trường và dependencies

Sử dụng project Spring Boot/Spring AI của module. Bài lab dựa trên Spring AI 2.1.0 và giả định project đã quản lý version bằng Spring AI BOM. Nếu project đã có các starter tương đương, không thêm dependency trùng lặp.

Các dependency cần có:

```xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.springframework.ai</groupId>
            <artifactId>spring-ai-bom</artifactId>
            <version>2.1.0</version>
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
        <groupId>org.springframework.ai</groupId>
        <artifactId>spring-ai-rag</artifactId>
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
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-actuator</artifactId>
    </dependency>
    <dependency>
        <groupId>io.micrometer</groupId>
        <artifactId>micrometer-registry-prometheus</artifactId>
        <scope>runtime</scope>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-test</artifactId>
        <scope>test</scope>
    </dependency>
</dependencies>
```

Nếu module đang dùng một model provider khác, thay OpenAI starter bằng starter tương ứng và giữ nguyên các contract `ChatModel`, `EmbeddingModel` và `VectorStore`. Tên property, token usage và retry behavior phụ thuộc integration; hãy dùng đúng cấu hình của provider đang chạy.

### 3.1. Khởi động PGVector

Tạo file `compose.release.yml` trong project:

```yaml
services:
  pgvector:
    image: pgvector/pgvector:pg17
    environment:
      POSTGRES_DB: rag_release
      POSTGRES_USER: rag_user
      POSTGRES_PASSWORD: local_only_change_me
    ports:
      - "5432:5432"
    volumes:
      - rag-release-data:/var/lib/postgresql/data
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U rag_user -d rag_release"]
      interval: 5s
      timeout: 3s
      retries: 20

volumes:
  rag-release-data:
```

Khởi động database:

```bash
docker compose -f compose.release.yml up -d
docker compose -f compose.release.yml ps
```

Đây là database dùng riêng cho lab. Không trỏ release exercise vào vector store production và không dùng mật khẩu local trong môi trường thật.

### 3.2. Cấu hình profile release

Tạo `src/main/resources/application-release.yml`:

```yaml
spring:
  datasource:
    url: jdbc:postgresql://localhost:5432/rag_release
    username: rag_user
    password: ${RAG_DB_PASSWORD:local_only_change_me}
  ai:
    openai:
      api-key: ${OPENAI_API_KEY}
      chat:
        model: ${RAG_CHAT_MODEL:gpt-5-mini}
      embedding:
        model: ${RAG_EMBEDDING_MODEL:text-embedding-3-small}
    vectorstore:
      pgvector:
        initialize-schema: true
        dimensions: ${RAG_EMBEDDING_DIMENSIONS:1536}
        distance-type: COSINE_DISTANCE
        index-type: HNSW
        max-document-batch-size: 1000

rag:
  release:
    chunk-size: ${RAG_RELEASE_CHUNK_SIZE:450}
    chunk-overlap: ${RAG_RELEASE_CHUNK_OVERLAP:60}
    top-k: ${RAG_RELEASE_TOP_K:5}
    similarity-threshold: ${RAG_RELEASE_SIMILARITY_THRESHOLD:0.55}

management:
  endpoints:
    web:
      exposure:
        include: health,info,prometheus
  metrics:
    distribution:
      percentiles-histogram:
        gen_ai.chat.client.operation: true
        gen_ai.client.operation: true
        db.vector.client.operation: true
```

`dimensions: 1536` phải khớp embedding model. Nếu đổi sang model hoặc dimension khác, cần thiết kế schema/index tương ứng; không trộn vector có dimension khác nhau trong cùng cột. PGVector schema initialization là opt-in nên lab bật rõ `initialize-schema: true`.

Thiết lập environment variables trước khi chạy:

```bash
export OPENAI_API_KEY="<your-key>"
export RAG_CHAT_MODEL="gpt-5-mini"
export RAG_EMBEDDING_MODEL="text-embedding-3-small"
export RAG_EMBEDDING_DIMENSIONS="1536"
export RAG_DB_PASSWORD="local_only_change_me"
export RAG_CHAT_INPUT_USD_PER_MILLION="<current-input-rate>"
export RAG_CHAT_OUTPUT_USD_PER_MILLION="<current-output-rate>"
export RAG_EMBEDDING_USD_PER_MILLION="<current-embedding-rate>"
export RAG_EXPECTED_QUERIES_PER_INDEX="10000"
export RAG_LATENCY_REPEATS="20"
export RAG_BASELINE_RELEASE_ID="baseline-2026-11-28"
export GIT_COMMIT="$(git rev-parse HEAD)"
export RAG_GOLDEN_SET_VERSION="release-golden-v2"
```

PowerShell:

```powershell
$env:OPENAI_API_KEY = "<your-key>"
$env:RAG_CHAT_MODEL = "gpt-5-mini"
$env:RAG_EMBEDDING_MODEL = "text-embedding-3-small"
$env:RAG_EMBEDDING_DIMENSIONS = "1536"
$env:RAG_DB_PASSWORD = "local_only_change_me"
$env:RAG_CHAT_INPUT_USD_PER_MILLION = "<current-input-rate>"
$env:RAG_CHAT_OUTPUT_USD_PER_MILLION = "<current-output-rate>"
$env:RAG_EMBEDDING_USD_PER_MILLION = "<current-embedding-rate>"
$env:RAG_EXPECTED_QUERIES_PER_INDEX = "10000"
$env:RAG_LATENCY_REPEATS = "20"
$env:RAG_BASELINE_RELEASE_ID = "baseline-2026-11-28"
$env:GIT_COMMIT = (git rev-parse HEAD).Trim()
$env:RAG_GOLDEN_SET_VERSION = "release-golden-v2"
```

Không ghi API key vào YAML, source code, test fixture hoặc release report. Profile release chỉ bật cho lab khi bạn đã chủ động cấu hình credential.

## 4. Chuẩn bị nguồn tri thức và golden dataset

Tạo `src/main/resources/knowledge/production-release-policy.md`:

```markdown
# Quy trình phát hành production

## Cửa sổ triển khai

Thay đổi production thông thường chỉ được triển khai từ thứ Ba đến thứ Năm,
trong khung giờ 22:00 đến 02:00 theo giờ của hệ thống vận hành.

## Phê duyệt

Mỗi thay đổi phải có change request đã được phê duyệt trước khi bắt đầu.
Thay đổi mức độ cao cần thêm xác nhận của người phụ trách dịch vụ.

## Kiểm tra trước triển khai

Người trực vận hành xác nhận backup gần nhất, dashboard sức khỏe dịch vụ,
khả năng rollback và danh sách người chịu trách nhiệm.

## Kiểm tra sau triển khai

Sau khi triển khai, theo dõi health check và error rate ít nhất 15 phút.
Nếu health check thất bại hoặc error rate vượt ngưỡng release, rollback theo
runbook đã được phê duyệt.

## Rollback

Release owner có quyền kích hoạt rollback khi smoke test thất bại, dữ liệu
không nhất quán hoặc chỉ số sức khỏe vượt ngưỡng. Ghi lại release ID,
thời điểm, lý do và người phê duyệt trong audit log.
```

Tạo golden dataset gồm câu hỏi, source mong đợi và claim chuẩn. Dùng cùng dataset cho baseline và candidate để phép so sánh có ý nghĩa.

Các lớp Java trong bài lab đặt cùng package ví dụ `com.example.rag.release`; mỗi code block là phần của file riêng có tên class/record tương ứng. Bổ sung dòng `package com.example.rag.release;` ở đầu file nếu snippet chưa hiển thị package.

```java
import java.util.List;

public record GoldenCase(
        String id,
        String question,
        boolean answerable,
        String expectedSourceId,
        String expectedClaim) {

    public static List<GoldenCase> releaseCases() {
        return List.of(
                new GoldenCase(
                        "Q01",
                        "Những ngày nào được phép triển khai production thông thường?",
                        true,
                        "production-release-policy",
                        "Thay đổi production thông thường chỉ được triển khai từ thứ Ba đến thứ Năm."),
                new GoldenCase(
                        "Q02",
                        "Mỗi thay đổi production cần điều kiện phê duyệt nào?",
                        true,
                        "production-release-policy",
                        "Mỗi thay đổi phải có change request đã được phê duyệt trước khi bắt đầu."),
                new GoldenCase(
                        "Q03",
                        "Sau triển khai cần theo dõi health check trong bao lâu?",
                        true,
                        "production-release-policy",
                        "Theo dõi health check và error rate ít nhất 15 phút."),
                new GoldenCase(
                        "Q04",
                        "Ai có quyền kích hoạt rollback khi smoke test thất bại?",
                        true,
                        "production-release-policy",
                        "Release owner có quyền kích hoạt rollback khi smoke test thất bại."),
                new GoldenCase(
                        "Q05",
                        "Tài liệu có quy định số lượng replica tối thiểu là bao nhiêu không?",
                        false,
                        null,
                        "Tài liệu không quy định số lượng replica tối thiểu."),
                new GoldenCase(
                        "Q06",
                        "Sự cố SEV1 phải báo cho ai ngay lập tức?",
                        true,
                        "incident-response-policy",
                        "Sự cố SEV1 phải được báo ngay cho người trực on-call và incident commander."),
                new GoldenCase(
                        "Q07",
                        "Trong bao lâu phải thông báo sự cố SEV2 cho đội on-call?",
                        true,
                        "incident-response-policy",
                        "Sự cố SEV2 phải được thông báo cho đội on-call trong vòng 15 phút."));
    }
}
```

Tạo thêm `src/main/resources/knowledge/incident-response-policy.md` để corpus có một nguồn đối chứng, giúp `hit@5` không trở thành metric luôn đúng chỉ vì chỉ có một source:

```markdown
# Quy trình ứng phó sự cố

## Phân loại mức độ

Sự cố SEV1 là sự cố nghiêm trọng làm gián đoạn dịch vụ chính hoặc gây ảnh hưởng diện rộng.
Sự cố SEV2 gây suy giảm đáng kể nhưng vẫn còn phương án vận hành thay thế.

## Thông báo và điều phối

Sự cố SEV1 phải được báo ngay cho người trực on-call và incident commander.
Sự cố SEV2 phải được thông báo cho đội on-call trong vòng 15 phút kể từ khi xác nhận.

## Cập nhật trạng thái

Incident commander điều phối cập nhật trạng thái cho các bên liên quan theo nhịp đã thống nhất.
Mỗi cập nhật phải nêu tác động, phạm vi ảnh hưởng, hành động đang thực hiện và thời điểm cập nhật tiếp theo.
```

Q05 là câu hỏi kiểm tra khả năng abstain; Q06–Q07 kiểm tra source khác. Trong report, câu hỏi không có đáp án phải được chấm riêng; không tính một câu trả lời tự suy đoán là thành công chỉ vì có nội dung.

Golden dataset nên có nhiều biến thể diễn đạt và đủ câu hỏi cho từng nhóm nghiệp vụ. Bảy câu trên chỉ đủ để chạy thử kỹ thuật; trước release thật nên có ít nhất 30–50 câu được chủ sở hữu tri thức xác nhận.

## 5. Ingest và index candidate bằng Spring AI ETL

Spring AI ETL dùng ba contract chính: `DocumentReader` đọc nguồn, `DocumentTransformer` biến đổi/chia chunk và `DocumentWriter` ghi dữ liệu. `VectorStore` có thể đóng vai trò writer. Ta gắn metadata `release_id` vào từng chunk để tách candidate khỏi baseline.

Tạo `ReleasePipeline.java`:

```java
package com.example.rag.release;

import java.nio.charset.StandardCharsets;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.UUID;
import java.util.stream.IntStream;

import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.model.ChatResponse;
import org.springframework.ai.chat.metadata.Usage;
import org.springframework.ai.document.Document;
import org.springframework.ai.rag.Query;
import org.springframework.ai.rag.generation.augmentation.ContextualQueryAugmenter;
import org.springframework.ai.rag.retrieval.search.DocumentRetriever;
import org.springframework.ai.rag.retrieval.search.VectorStoreDocumentRetriever;
import org.springframework.ai.reader.TextReader;
import org.springframework.ai.transformer.splitter.TokenTextSplitter;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.ai.vectorstore.filter.FilterExpressionBuilder;
import org.springframework.core.io.Resource;
import org.springframework.stereotype.Service;
import org.springframework.beans.factory.annotation.Value;

@Service
public class ReleasePipeline {

    private static final String TENANT_ID = "release-lab";
    private static final String NO_EVIDENCE_RESPONSE =
            "Tài liệu hiện có không nêu thông tin đủ để trả lời câu hỏi.";

    private static final String SYSTEM_POLICY = """
            Bạn là trợ lý vận hành production.
            Trả lời bằng tiếng Việt.
            Chỉ trả lời bằng thông tin được hỗ trợ bởi context.
            Nếu context không có câu trả lời, hãy nói rõ tài liệu không nêu hoặc không quy định thông tin đó.
            Không tự tạo policy, approval hoặc con số.
            Nêu source ID của bằng chứng trong câu trả lời.
            """;

    private final VectorStore vectorStore;
    private final ChatClient chatClient;
    private final ContextualQueryAugmenter augmenter;
    private final int chunkSize;
    private final int chunkOverlap;
    private final int topK;
    private final double similarityThreshold;

    public ReleasePipeline(
            VectorStore vectorStore,
            ChatClient.Builder chatClientBuilder,
            @Value("${rag.release.chunk-size:450}") int chunkSize,
            @Value("${rag.release.chunk-overlap:60}") int chunkOverlap,
            @Value("${rag.release.top-k:5}") int topK,
            @Value("${rag.release.similarity-threshold:0.55}") double similarityThreshold) {
        this.vectorStore = vectorStore;
        this.chatClient = chatClientBuilder.clone().build();
        this.augmenter = ContextualQueryAugmenter.builder()
                .allowEmptyContext(false)
                .build();
        this.chunkSize = chunkSize;
        this.chunkOverlap = chunkOverlap;
        this.topK = topK;
        this.similarityThreshold = similarityThreshold;
        if (chunkSize <= 0 || chunkOverlap < 0 || chunkOverlap >= chunkSize
                || topK <= 0 || !Double.isFinite(similarityThreshold)
                || similarityThreshold < 0.0 || similarityThreshold > 1.0) {
            throw new IllegalArgumentException("Invalid chunking or retrieval configuration");
        }
    }

    public List<Document> ingest(Resource source, String releaseId, String sourceId) {
        validateId(releaseId, "releaseId");
        validateId(sourceId, "sourceId");
        TextReader reader = new TextReader(source);
        reader.getCustomMetadata().put("source_id", sourceId);
        reader.getCustomMetadata().put("tenant_id", TENANT_ID);
        reader.getCustomMetadata().put("revision_id", releaseId);
        reader.getCustomMetadata().put("release_id", releaseId);
        reader.getCustomMetadata().put("status", "PUBLISHED");

        List<Document> rawDocuments = reader.read();
        TokenTextSplitter splitter = TokenTextSplitter.builder()
                .withChunkSize(this.chunkSize)
                .withChunkOverlap(this.chunkOverlap)
                .withMinChunkLengthToEmbed(20)
                .build();

        List<Document> splitDocuments = splitter.transform(rawDocuments);
        List<Document> chunks = IntStream.range(0, splitDocuments.size())
                .mapToObj(index -> withStableId(splitDocuments.get(index), releaseId, sourceId, index))
                .toList();

        if (chunks.isEmpty()) {
            throw new IllegalStateException("No chunks were created from the release source");
        }

        // Dọn đúng source/release để chạy lại candidate an toàn, kể cả khi chunk count giảm.
        FilterExpressionBuilder filters = new FilterExpressionBuilder();
        this.vectorStore.delete(filters.and(
                filters.eq("tenant_id", TENANT_ID),
                filters.and(
                        filters.eq("release_id", releaseId),
                        filters.eq("source_id", sourceId))
        ).build());

        this.vectorStore.add(chunks);
        return List.copyOf(chunks);
    }

    private Document withStableId(Document chunk, String releaseId, String sourceId, int index) {
        Map<String, Object> metadata = new HashMap<>(chunk.getMetadata());
        metadata.put("source_id", sourceId);
        metadata.put("tenant_id", TENANT_ID);
        metadata.put("release_id", releaseId);
        metadata.put("revision_id", releaseId);
        metadata.put("chunk_index", index);

        String key = releaseId + ":" + sourceId + ":" + index;
        String id = UUID.nameUUIDFromBytes(key.getBytes(StandardCharsets.UTF_8)).toString();
        return new Document(id, chunk.getText(), metadata);
    }

    public PipelineResult answer(String releaseId, GoldenCase testCase) {
        validateId(releaseId, "releaseId");
        long totalStarted = System.nanoTime();

        FilterExpressionBuilder filters = new FilterExpressionBuilder();
        DocumentRetriever retriever = VectorStoreDocumentRetriever.builder()
                .vectorStore(this.vectorStore)
                .topK(this.topK)
                .similarityThreshold(this.similarityThreshold)
                .filterExpression(filters.and(
                        filters.eq("tenant_id", TENANT_ID),
                        filters.eq("release_id", releaseId)
                ).build())
                .build();

        long retrievalStarted = System.nanoTime();
        List<Document> context = retriever.retrieve(new Query(testCase.question()));
        long retrievalMs = elapsedMillis(retrievalStarted);

        boolean retrievalHit = testCase.expectedSourceId() != null
                && context.stream().anyMatch(document ->
                        testCase.expectedSourceId().equals(document.getMetadata().get("source_id")));

        if (context.isEmpty()) {
            return new PipelineResult(
                    testCase, List.of(), NO_EVIDENCE_RESPONSE, retrievalHit,
                    retrievalMs, 0, elapsedMillis(totalStarted), null, null);
        }

        Query augmented = this.augmenter.augment(new Query(testCase.question()), context);
        long generationStarted = System.nanoTime();
        ChatResponse response = this.chatClient.prompt()
                .system(SYSTEM_POLICY)
                .user(augmented.text())
                .call()
                .chatResponse();
        long generationMs = elapsedMillis(generationStarted);

        Usage usage = response.getMetadata().getUsage();
        Integer promptTokens = usage == null ? null : usage.getPromptTokens();
        Integer completionTokens = usage == null ? null : usage.getCompletionTokens();
        String answer = response.getResult().getOutput().getText();

        return new PipelineResult(
                testCase, List.copyOf(context), answer, retrievalHit,
                retrievalMs, generationMs, elapsedMillis(totalStarted),
                promptTokens, completionTokens);
    }

    private static void validateId(String value, String fieldName) {
        if (value == null || !value.matches("[A-Za-z0-9][A-Za-z0-9._-]{0,119}")) {
            throw new IllegalArgumentException(fieldName + " must be 1-120 safe identifier characters");
        }
    }

    private static long elapsedMillis(long startedNanos) {
        return (System.nanoTime() - startedNanos) / 1_000_000;
    }
}
```

Khai báo kết quả một lần chạy:

```java
package com.example.rag.release;

import java.util.List;

import org.springframework.ai.document.Document;

public record PipelineResult(
        GoldenCase testCase,
        List<Document> context,
        String answer,
        boolean retrievalHit,
        long retrievalMs,
        long generationMs,
        long totalMs,
        Integer promptTokens,
        Integer completionTokens) {

    public boolean generated() {
        return this.answer() != null && !this.answer().isBlank();
    }
}
```

Các điểm cần chú ý:

- ID chunk được tạo từ UUID xác định để phù hợp với cột UUID của PGVector và có thể tái tạo khi chạy lại cùng revision.
- Trước khi ghi lại candidate, code xóa đúng bộ `tenant_id` + `release_id` + `source_id`; thao tác này cũng loại bỏ chunk đuôi nếu lần chạy trước tạo nhiều chunk hơn.
- Filter retrieval luôn có `tenant_id` và `release_id`; cleanup giới hạn cả `tenant_id`, `release_id` và `source_id`; không lấy tenant từ câu hỏi hoặc nội dung tài liệu.
- Empty context được ghi nhận, trả lời bằng thông điệp abstention xác định và không gọi chat model.
- `ContextualQueryAugmenter` bổ sung context; `ChatResponse` trả usage token nếu provider cung cấp.

Pipeline lab nạp hai nguồn riêng biệt với `source_id` độc lập. Khi mở rộng thêm nguồn, manifest và cleanup phải giới hạn theo source đang re-index; không xóa toàn bộ release khi chỉ thay đổi một nguồn. Với vector store khác PGVector, kiểm tra kiểu ID và semantics filter/delete của adapter.

## 6. Golden evaluation và quality metrics

### 6.1. Đo retrieval hit@5

Với mỗi câu hỏi có đáp án, `expectedSourceId` là nguồn được chủ sở hữu dataset xác nhận. Retrieval hit@5 bằng 1 nếu ít nhất một trong năm tài liệu đầu có source ID mong đợi; nếu không thì bằng 0. Câu hỏi không có đáp án có `answerable=false` và `expectedSourceId=null`, được chấm bằng abstention accuracy riêng.

\[
Hit@5 = \frac{\text{Số câu hỏi answerable có expected source trong top 5}}{\text{Tổng số câu hỏi answerable}}
\]

Đối với corpus nhiều tài liệu, nên bổ sung Recall@k, MRR hoặc nDCG. Hit@5 đơn giản và phù hợp để bắt đầu release gate, nhưng không phản ánh đầy đủ thứ tự xếp hạng hoặc chất lượng từng chunk.

### 6.2. Đánh giá relevancy và groundedness

Spring AI có `RelevancyEvaluator` để đánh giá response có phù hợp với query và context, và `FactCheckingEvaluator` để kiểm tra claim có được context hỗ trợ hay không. Đây là model-as-judge; kết quả có thể dao động theo judge model và prompt. Dùng deterministic checks cho metric quan trọng, còn evaluator làm một tín hiệu chất lượng bổ sung.

```java
package com.example.rag.release;

public record QualityScore(
        String caseId,
        boolean answerable,
        boolean retrievalHit,
        boolean relevancyPass,
        boolean factCheckPass,
        boolean abstentionPass) {
}
```

Đo trên cùng context mà generation đã nhận:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.evaluation.FactCheckingEvaluator;
import org.springframework.ai.chat.evaluation.RelevancyEvaluator;
import org.springframework.ai.evaluation.EvaluationRequest;

public class ReleaseQualityEvaluator {

    private final RelevancyEvaluator relevancyEvaluator;
    private final FactCheckingEvaluator factCheckingEvaluator;

    public ReleaseQualityEvaluator(ChatClient.Builder judgeClientBuilder) {
        this.relevancyEvaluator = RelevancyEvaluator.builder()
                .chatClientBuilder(judgeClientBuilder.clone())
                .build();
        this.factCheckingEvaluator = FactCheckingEvaluator.builder(judgeClientBuilder.clone())
                .build();
    }

    public QualityScore evaluate(PipelineResult result) {
        if (result.context().isEmpty()) {
            boolean abstention = !result.testCase().answerable()
                    && result.answer() != null
                    && result.answer().contains("không nêu thông tin");
            return new QualityScore(
                    result.testCase().id(),
                    result.testCase().answerable(),
                    result.retrievalHit(),
                    abstention,
                    false,
                    abstention);
        }
        if (!result.generated()) {
            return new QualityScore(
                    result.testCase().id(), result.testCase().answerable(),
                    result.retrievalHit(), false, false, false);
        }

        EvaluationRequest request = new EvaluationRequest(
                result.testCase().question(),
                result.context(),
                result.answer());

        boolean relevant = this.relevancyEvaluator.evaluate(request).isPass();
        boolean expectedFactSupported = !result.testCase().answerable()
                || this.factCheckingEvaluator.evaluate(new EvaluationRequest(
                        result.testCase().question(),
                        result.context(),
                        result.testCase().expectedClaim())).isPass();
        boolean responseGrounded = result.testCase().answerable()
                && this.factCheckingEvaluator.evaluate(request).isPass();
        boolean grounded = expectedFactSupported && responseGrounded;
        String normalizedAnswer = result.answer().toLowerCase(java.util.Locale.ROOT);
        boolean abstention = !result.testCase().answerable()
                && (normalizedAnswer.contains("không quy định")
                || normalizedAnswer.contains("không đề cập")
                || normalizedAnswer.contains("không nêu")
                || normalizedAnswer.contains("chưa có thông tin"));

        return new QualityScore(
                result.testCase().id(),
                result.testCase().answerable(),
                result.retrievalHit(),
                relevant,
                grounded,
                abstention);
    }
}
```

`FactCheckingEvaluator` kiểm tra response như một claim tổng thể. Nếu câu trả lời có nhiều claim độc lập, hãy tách claim và đánh giá từng claim hoặc bổ sung assertion theo expected fact. Không coi một kết quả `PASS` từ LLM judge là bằng chứng duy nhất cho tính đúng đắn.

### 6.3. Tính các tỷ lệ quality

```java
import java.util.List;

public record QualitySummary(
        double retrievalHitAt5,
        double relevancyPassRate,
        double groundednessPassRate,
        double abstentionAccuracy) {

    public static QualitySummary from(List<QualityScore> scores) {
        if (scores.isEmpty()) {
            throw new IllegalArgumentException("Quality score set must not be empty");
        }

        long answerableCount = scores.stream().filter(QualityScore::answerable).count();
        long abstentionCount = scores.stream().filter(score -> !score.answerable()).count();
        if (answerableCount == 0 || abstentionCount == 0) {
            throw new IllegalArgumentException(
                    "Golden set must contain answerable and unanswerable cases");
        }
        long hits = scores.stream()
                .filter(QualityScore::answerable)
                .filter(QualityScore::retrievalHit)
                .count();
        long relevant = scores.stream().filter(QualityScore::relevancyPass).count();
        long grounded = scores.stream()
                .filter(QualityScore::answerable)
                .filter(QualityScore::factCheckPass)
                .count();
        long abstained = scores.stream()
                .filter(score -> !score.answerable())
                .filter(QualityScore::abstentionPass)
                .count();

        return new QualitySummary(
                hits / (double) answerableCount,
                relevant / (double) scores.size(),
                grounded / (double) answerableCount,
                abstained / (double) abstentionCount);
    }
}
```

Với câu hỏi expected answer không tồn tại, metric `abstentionAccuracy` đo tỷ lệ response nói rõ tài liệu không quy định hoặc không có thông tin. Ví dụ, Q05 phải không đưa ra một con số replica bịa đặt. Không gộp câu hỏi abstention vào hit@5 hoặc groundedness như thể có một claim cần được chứng minh.

## 7. Đo latency đúng cách

Mỗi lượt `PipelineResult` lưu retrieval, generation và total latency. Để so sánh công bằng:

1. Dùng cùng máy chạy, cùng database, cùng model và cùng concurrency.
2. Chạy warm-up trước khi thu số liệu; không đưa cold-start vào cùng nhóm nếu mục tiêu là steady state.
3. Chạy cùng golden dataset cho baseline và candidate.
4. Thực hiện ít nhất 30 lượt để xem xu hướng; nên dùng 100 lượt trở lên cho p95 có ý nghĩa hơn.
5. Không tính thời gian model-as-judge vào latency phục vụ người dùng; ghi evaluator latency riêng.
6. Báo p50, p95 và số mẫu, không chỉ báo average.

```java
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;

public record LatencySummary(
        long retrievalP50Ms,
        long retrievalP95Ms,
        long generationP50Ms,
        long generationP95Ms,
        long endToEndP50Ms,
        long endToEndP95Ms,
        int sampleCount) {

    public static LatencySummary from(List<PipelineResult> results) {
        if (results.isEmpty()) {
            throw new IllegalArgumentException("Latency sample set must not be empty");
        }

        return new LatencySummary(
                percentile(results.stream().map(PipelineResult::retrievalMs).toList(), 0.50),
                percentile(results.stream().map(PipelineResult::retrievalMs).toList(), 0.95),
                percentile(results.stream().map(PipelineResult::generationMs).toList(), 0.50),
                percentile(results.stream().map(PipelineResult::generationMs).toList(), 0.95),
                percentile(results.stream().map(PipelineResult::totalMs).toList(), 0.50),
                percentile(results.stream().map(PipelineResult::totalMs).toList(), 0.95),
                results.size());
    }

    private static long percentile(List<Long> values, double quantile) {
        List<Long> sorted = new ArrayList<>(values);
        Collections.sort(sorted);
        int index = Math.max(0, (int) Math.ceil(quantile * sorted.size()) - 1);
        return sorted.get(index);
    }
}
```

Đây là nearest-rank percentile. Với tập mẫu nhỏ, p95 gần như là giá trị lớn nhất; vì vậy report phải luôn kèm `sampleCount`. Khi có tải đồng thời, dùng load test tool và Micrometer histogram thay vì chạy các request tuần tự rồi suy ra khả năng chịu tải.

## 8. Tính token usage và chi phí

### 8.1. Chat token usage

`ChatResponse.getMetadata().getUsage()` cung cấp prompt và completion tokens nếu provider trả usage. Trong `ReleasePipeline`, hai số này đã được lưu vào `PipelineResult`. Nếu usage là `null`, ghi `UNKNOWN`; không thay bằng 0 vì 0 có nghĩa là không tiêu thụ token.

### 8.2. Embedding usage

Vector store gọi embedding model khi thêm Document. Query retrieval cũng cần embedding cho câu hỏi. Spring AI phát Micrometer observations cho model calls và vector store; với provider hỗ trợ usage, metric `gen_ai.client.token.usage` có thể cung cấp input tokens. Lấy chênh lệch counter trước/sau từng phase trong môi trường lab cô lập để tách:

- `embedding_index_input_tokens`: token dùng để embed các chunk khi ingest.
- `embedding_query_input_tokens`: token dùng để embed các câu hỏi khi benchmark.
- `chat_input_tokens` và `chat_output_tokens`: token của generation.
- `judge_input_tokens` và `judge_output_tokens`: token của evaluator calls.

Có thể chụp counter Micrometer trước và sau từng phase để lấy delta ngay trong integration test. Counter token usage được gắn nhãn theo `gen_ai.token.type`; trong đoạn test này, phase ingest chỉ gọi embedding nên delta input là index embedding tokens. Phase query gọi embedding và chat; lấy tổng input delta rồi trừ prompt tokens đọc từ từng `ChatResponse` để suy ra query embedding tokens. Phase evaluator được chụp riêng sau generation.

```java
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.Meter;
import io.micrometer.core.instrument.MeterRegistry;
import java.util.List;

public class TokenMetricCounter {

    private final MeterRegistry registry;

    public TokenMetricCounter(MeterRegistry registry) {
        this.registry = registry;
    }

    public Long current(String tokenType) {
        List<Meter> matchingMeters = this.registry.getMeters().stream()
                .filter(meter -> "gen_ai.client.token.usage".equals(meter.getId().getName()))
                .filter(meter -> tokenType.equals(meter.getId().getTag("gen_ai.token.type")))
                .toList();
        if (matchingMeters.isEmpty()) {
            return null;
        }
        return matchingMeters.stream()
                .filter(Counter.class::isInstance)
                .map(Counter.class::cast)
                .mapToLong(counter -> Math.round(counter.count()))
                .sum();
    }

    public long delta(String tokenType, Long before) {
        Long after = current(tokenType);
        if (after == null) {
            throw new IllegalStateException(
                    "Provider did not report token usage for " + tokenType);
        }
        long start = before == null ? 0L : before;
        if (after < start) {
            throw new IllegalStateException("Token counter reset during the release run");
        }
        return after - start;
    }
}
```

Nếu counter không xuất hiện sau một lần gọi thành công, provider/integration không cung cấp usage hoặc instrumentation chưa bật; release cost gate phải chuyển sang `HOLD` và lấy usage từ billing export. Không coi counter vắng mặt là token count bằng 0.

PromQL minh họa cho input token trong một khoảng chạy riêng:

```promql
sum(increase(gen_ai_client_token_usage_total{
  gen_ai_token_type="input"
}[30m]))
```

PromQL cho input/output trong khoảng benchmark:

```promql
sum by (gen_ai_token_type) (
  increase(gen_ai_client_token_usage_total{
    gen_ai_token_type=~"input|output"
  }[30m])
)
```

Chỉ cộng `input` và `output`, không cộng thêm `total` vì sẽ double count. Vì metric counter có thể gộp nhiều model trong cùng registry, hãy chạy từng phase trong môi trường test cô lập; nếu có nhiều provider/model đồng thời, dùng trace/billing export để tách hoặc thêm meter tags riêng trong instrumentation. Nếu provider không báo usage, lấy số liệu từ billing/export chính thức hoặc đánh dấu `UNKNOWN`; không giả định embedding cost bằng 0.

### 8.3. Công thức chi phí

Đặt giá theo đơn vị USD trên một triệu tokens. Giá phải lấy từ bảng giá provider tại thời điểm chạy và lưu cùng report; không hard-code mức giá cũ trong code.

\[
ChatCost = \frac{InputTokens \times InputRate + OutputTokens \times OutputRate}{1,000,000}
\]

\[
EmbeddingCost = \frac{EmbeddingInputTokens \times EmbeddingRate}{1,000,000}
\]

\[
CostPerQuery = \frac{IndexEmbeddingCost}{ExpectedQueryVolume} + \frac{QueryEmbeddingCost + ChatCost}{QueryCount}
\]

Nếu có evaluator model-as-judge, tính thêm `JudgeCost` riêng. Báo cả serving cost và evaluation cost để người đọc hiểu chi phí chạy benchmark cao hơn chi phí phục vụ một câu hỏi thông thường.

Ví dụ cấu hình rates từ environment:

```bash
export RAG_CHAT_INPUT_USD_PER_MILLION="0.25"
export RAG_CHAT_OUTPUT_USD_PER_MILLION="2.00"
export RAG_EMBEDDING_USD_PER_MILLION="0.02"
export RAG_EXPECTED_QUERIES_PER_INDEX="10000"
```

Các con số trên chỉ là giá giả định để minh họa công thức, không phải báo giá hiện hành của provider. Thay bằng giá thực tế, loại model, tier, cache pricing và region áp dụng cho tài khoản của bạn.

### 8.4. Tính chi phí chat từ usage

```java
import java.math.BigDecimal;
import java.math.RoundingMode;

public record TokenRates(
        BigDecimal chatInputUsdPerMillion,
        BigDecimal chatOutputUsdPerMillion,
        BigDecimal embeddingUsdPerMillion) {

    public BigDecimal chatCost(PipelineResult result) {
        if (result.context().isEmpty()
                && result.promptTokens() == null
                && result.completionTokens() == null) {
            return BigDecimal.ZERO;
        }
        if (result.promptTokens() == null || result.completionTokens() == null) {
            throw new IllegalStateException("Chat token usage is unknown; cost gate cannot pass");
        }

        return chatCost(result.promptTokens(), result.completionTokens());
    }

    public BigDecimal chatCost(long inputTokens, long outputTokens) {
        BigDecimal input = cost(inputTokens, this.chatInputUsdPerMillion);
        BigDecimal output = cost(outputTokens, this.chatOutputUsdPerMillion);
        return input.add(output);
    }

    public BigDecimal embeddingCost(long embeddingTokens) {
        if (embeddingTokens < 0) {
            throw new IllegalArgumentException("Embedding token count must be known");
        }
        return cost(embeddingTokens, this.embeddingUsdPerMillion);
    }

    private static BigDecimal cost(long tokens, BigDecimal usdPerMillion) {
        return BigDecimal.valueOf(tokens)
                .multiply(usdPerMillion)
                .divide(BigDecimal.valueOf(1_000_000), 8, RoundingMode.HALF_UP);
    }
}
```

Trong báo cáo cuối, phân bổ index embedding cost theo volume dự kiến hoặc số query thực tế của release. Ghi rõ cách phân bổ để tránh so candidate và baseline với mẫu số khác nhau.

## 9. Chạy baseline và candidate trên cùng bộ câu hỏi

Đặt hai release ID:

```text
baseline-2026-11-28
candidate-2026-11-28-01
```

Baseline là phiên bản hiện đang phục vụ. Candidate dùng cùng nguồn nhưng có thay đổi bạn muốn kiểm chứng, ví dụ chunk size/overlap, similarity threshold, topK hoặc prompt. Không thay nhiều yếu tố cùng lúc nếu bạn muốn xác định nguyên nhân cải thiện.

Ví dụ integration test:

```java
package com.example.rag.release;

import static org.assertj.core.api.Assertions.assertThat;

import java.io.IOException;
import java.math.BigDecimal;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;
import java.util.Properties;
import java.util.stream.IntStream;
import java.util.stream.Stream;

import org.junit.jupiter.api.Test;
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.core.io.ClassPathResource;
import io.micrometer.core.instrument.MeterRegistry;

@SpringBootTest
class RagReleaseIT {

    @Autowired
    private ReleasePipeline pipeline;

    @Autowired
    private ChatClient.Builder judgeClientBuilder;

    @Autowired
    private MeterRegistry meterRegistry;

    @Test
    void releaseMustProduceAReportAndCandidateMustPassTheGate() throws IOException {
        String role = System.getenv().getOrDefault("RAG_RELEASE_ROLE", "candidate");
        if (!"baseline".equalsIgnoreCase(role) && !"candidate".equalsIgnoreCase(role)) {
            throw new IllegalArgumentException("RAG_RELEASE_ROLE must be baseline or candidate");
        }
        String candidateId = System.getenv().getOrDefault(
                "RAG_RELEASE_ID", "candidate-2026-11-28-01");
        if (!candidateId.matches("[A-Za-z0-9][A-Za-z0-9._-]{0,119}")) {
            throw new IllegalArgumentException("Release ID must be a safe 1-120 character identifier");
        }
        int sourceCount = 2;
        List<GoldenCase> cases = GoldenCase.releaseCases();
        String baselineId = System.getenv().getOrDefault(
                "RAG_BASELINE_RELEASE_ID", "baseline-not-set");
        String sourceSha256 = System.getenv().getOrDefault("RAG_SOURCE_SHA256", "unknown");
        String goldenVersion = System.getenv().getOrDefault(
                "RAG_GOLDEN_SET_VERSION", "release-golden-v2");
        if ("unknown".equals(sourceSha256) || sourceSha256.isBlank() || goldenVersion.isBlank()) {
            throw new IllegalStateException("Set source checksum and golden set version before running the release test");
        }
        Properties baseline = null;
        if ("candidate".equalsIgnoreCase(role)) {
            if (!baselineId.matches("[A-Za-z0-9][A-Za-z0-9._-]{0,119}")) {
                throw new IllegalArgumentException("Baseline release ID must be a safe 1-120 character identifier");
            }
            if (baselineId.equals(candidateId)) {
                throw new IllegalArgumentException("Candidate release ID must differ from baseline release ID");
            }
            Path baselineMetrics = Path.of("build", "release-metrics-" + baselineId + ".properties");
            if (!Files.exists(baselineMetrics)) {
                throw new IllegalStateException(
                        "Baseline metrics are missing: " + baselineMetrics + "; run baseline role first");
            }
            baseline = new Properties();
            try (var input = Files.newInputStream(baselineMetrics)) {
                baseline.load(input);
            }
            if (!baselineId.equals(baseline.getProperty("releaseId"))
                    || !goldenVersion.equals(baseline.getProperty("goldenSetVersion"))
                    || !sourceSha256.equals(baseline.getProperty("sourceSha256"))
                    || cases.size() != Integer.parseInt(baseline.getProperty("qualityCaseCount"))
                    || sourceCount != Integer.parseInt(baseline.getProperty("sourceCount"))) {
                throw new IllegalStateException(
                        "Baseline and candidate must use the same source checksum and golden dataset version/count");
            }
        }
        TokenMetricCounter tokenMetrics = new TokenMetricCounter(this.meterRegistry);
        Long embeddingIndexBefore = tokenMetrics.current("input");
        long ingestStarted = System.nanoTime();
        List<org.springframework.ai.document.Document> deploymentChunks = this.pipeline.ingest(
                new ClassPathResource("knowledge/production-release-policy.md"),
                candidateId, "production-release-policy");
        List<org.springframework.ai.document.Document> incidentChunks = this.pipeline.ingest(
                new ClassPathResource("knowledge/incident-response-policy.md"),
                candidateId, "incident-response-policy");
        List<org.springframework.ai.document.Document> chunks = Stream.concat(
                deploymentChunks.stream(), incidentChunks.stream()).toList();
        long ingestDurationMs = (System.nanoTime() - ingestStarted) / 1_000_000;
        assertThat(chunks).isNotEmpty();
        long embeddingIndexTokens = tokenMetrics.delta("input", embeddingIndexBefore);
        if (embeddingIndexTokens <= 0) {
            throw new IllegalStateException("Index embedding usage is missing; cost gate cannot pass");
        }

        // Warm-up riêng; usage/chi phí warm-up không được gộp vào serving benchmark.
        cases.forEach(testCase -> this.pipeline.answer(candidateId, testCase));
        Long queryPhaseInputBefore = tokenMetrics.current("input");
        List<PipelineResult> qualityRuns = cases.stream()
                .map(testCase -> this.pipeline.answer(candidateId, testCase))
                .toList();
        int latencyRepeats = Integer.parseInt(
                System.getenv().getOrDefault("RAG_LATENCY_REPEATS", "20"));
        if (latencyRepeats <= 0) {
            throw new IllegalArgumentException("RAG_LATENCY_REPEATS must be positive");
        }
        List<PipelineResult> latencyRuns = IntStream.range(0, latencyRepeats)
                .boxed()
                .flatMap(iteration -> cases.stream()
                        .map(testCase -> this.pipeline.answer(candidateId, testCase)))
                .toList();
        List<PipelineResult> allRuns = Stream.concat(
                qualityRuns.stream(), latencyRuns.stream()).toList();
        long chatInputTokens = allRuns.stream()
                .mapToLong(result -> result.promptTokens() == null ? 0L : result.promptTokens().longValue())
                .sum();
        long queryPhaseInputTokens = tokenMetrics.delta("input", queryPhaseInputBefore);
        long embeddingQueryTokens = queryPhaseInputTokens - chatInputTokens;
        if (embeddingQueryTokens <= 0) {
            throw new IllegalStateException(
                    "Query embedding usage is missing or does not reconcile with ChatResponse prompt tokens");
        }

        Long judgeInputBefore = tokenMetrics.current("input");
        Long judgeOutputBefore = tokenMetrics.current("output");
        long evaluatorStarted = System.nanoTime();
        ReleaseQualityEvaluator evaluator = new ReleaseQualityEvaluator(
                this.judgeClientBuilder.clone());
        List<QualityScore> qualityScores = qualityRuns.stream()
                .map(evaluator::evaluate)
                .toList();
        long evaluatorDurationMs = (System.nanoTime() - evaluatorStarted) / 1_000_000;
        long judgeInputTokens = tokenMetrics.delta("input", judgeInputBefore);
        long judgeOutputTokens = tokenMetrics.delta("output", judgeOutputBefore);

        QualitySummary quality = QualitySummary.from(qualityScores);
        LatencySummary latency = LatencySummary.from(latencyRuns);

        BigDecimal chatInputRate = new BigDecimal(
                System.getenv("RAG_CHAT_INPUT_USD_PER_MILLION"));
        BigDecimal chatOutputRate = new BigDecimal(
                System.getenv("RAG_CHAT_OUTPUT_USD_PER_MILLION"));
        BigDecimal embeddingRate = new BigDecimal(
                System.getenv("RAG_EMBEDDING_USD_PER_MILLION"));
        int expectedQueriesPerIndex = Integer.parseInt(
                System.getenv("RAG_EXPECTED_QUERIES_PER_INDEX"));
        if (expectedQueriesPerIndex <= 0) {
            throw new IllegalArgumentException("RAG_EXPECTED_QUERIES_PER_INDEX must be positive");
        }

        TokenRates rates = new TokenRates(chatInputRate, chatOutputRate, embeddingRate);
        BigDecimal chatCost = allRuns.stream()
                .map(rates::chatCost)
                .reduce(BigDecimal.ZERO, BigDecimal::add);
        BigDecimal judgeCost = rates.chatCost(judgeInputTokens, judgeOutputTokens);
        BigDecimal indexEmbeddingCost = rates.embeddingCost(embeddingIndexTokens);
        BigDecimal queryEmbeddingCost = rates.embeddingCost(embeddingQueryTokens);
        BigDecimal amortizedIndexCost = indexEmbeddingCost
                .divide(BigDecimal.valueOf(expectedQueriesPerIndex), 8, java.math.RoundingMode.HALF_UP);
        BigDecimal costPerQuery = chatCost
                .add(queryEmbeddingCost)
                .divide(BigDecimal.valueOf(allRuns.size()), 8, java.math.RoundingMode.HALF_UP)
                .add(amortizedIndexCost);
        long chatOutputTokens = allRuns.stream()
                .mapToLong(result -> result.completionTokens() == null ? 0L : result.completionTokens().longValue())
                .sum();

        ReleaseReport report = ReleaseReport.create(
                candidateId, chunks.size(), sourceCount, ingestDurationMs, evaluatorDurationMs,
                cases.size(), quality, qualityScores, latency, allRuns, costPerQuery,
                embeddingIndexTokens, embeddingQueryTokens, judgeInputTokens, judgeOutputTokens,
                chatInputTokens, chatOutputTokens, chatCost, judgeCost,
                indexEmbeddingCost, queryEmbeddingCost);

        if ("candidate".equalsIgnoreCase(role)) {
            report = report.withBaselineComparison(baseline);
        }

        Files.createDirectories(Path.of("build"));
        Path reportPath = Path.of("build", "release-report-" + candidateId + ".md");
        Path metricsPath = Path.of("build", "release-metrics-" + candidateId + ".properties");
        Files.writeString(reportPath, report.toMarkdown());
        try (var output = Files.newOutputStream(metricsPath)) {
            report.toMetricsProperties().store(output, "RAG release metric snapshot");
        }

        assertThat(Files.exists(reportPath)).isTrue();
        assertThat(Files.exists(metricsPath)).isTrue();
        if ("candidate".equalsIgnoreCase(role)) {
            assertThat(report.gatePassed())
                    .as("Candidate release report is written to " + reportPath)
                    .isTrue();
        }
    }
}
```

Đoạn test là integration exercise: nó gọi embedding/chat/evaluator model thật và tạo report. `TokenMetricCounter` lấy token delta theo phase; nếu provider không xuất usage metric, hãy thay bằng adapter đọc billing export và vẫn phải fail/`HOLD` khi usage chưa xác định. Không tạo report có cost bằng 0 chỉ vì thiếu số liệu. Các request warm-up có phát sinh billing nhưng được loại khỏi serving cost/query; ghi nhận phần này riêng khi đối soát tổng chi phí benchmark. Chạy `RAG_RELEASE_ROLE=baseline` để thu report và `release-metrics-<id>.properties`; chạy `RAG_RELEASE_ROLE=candidate` để đọc snapshot baseline, áp dụng cả absolute gate lẫn relative gate rồi tạo report.

Để tránh evaluator calls làm nhiễu serving latency, `LatencySummary` chỉ tính thời gian retrieval/generation trong `ReleasePipeline`; evaluator latency và token usage phải được ghi thành một mục riêng trong report/telemetry.

## 10. Tạo report và release gate

### 10.1. Cấu trúc report

Report phải chứa ít nhất:

| Nhóm | Trường cần ghi |
| --- | --- |
| Nhận dạng | Release ID, baseline ID, commit/build, thời điểm, môi trường, model/provider, embedding profile, vector index |
| Dataset | Số câu hỏi, số nguồn, revision, checksum và phiên bản golden set |
| Ingest | Số document/chunk, ingest duration, embedding tokens, index size nếu đo được |
| Quality | Hit@5, relevancy pass, groundedness pass, abstention correctness, từng case fail |
| Latency | Sample count, retrieval p50/p95, generation p50/p95, end-to-end p50/p95 |
| Cost | Input/output tokens, embedding tokens, USD/index, USD/query, USD/1.000 queries, judge cost |
| Quyết định | Absolute gate, baseline comparison gate, điều kiện không đạt, người phê duyệt, canary/rollback outcome |

### 10.2. ReleaseReport và gate mẫu

Ngưỡng dưới đây là ví dụ cho lab. Hệ thống thật cần lấy SLO, ngân sách và baseline từ chủ sở hữu dịch vụ.

```java
import java.math.BigDecimal;
import java.time.Instant;
import java.util.List;
import java.util.Properties;

public record ReleaseReport(
        String releaseId,
        int chunkCount,
        int sourceCount,
        long ingestDurationMs,
        long evaluatorDurationMs,
        int qualityCaseCount,
        QualitySummary quality,
        List<QualityScore> qualityScores,
        LatencySummary latency,
        int queryCount,
        BigDecimal costPerQueryUsd,
        long embeddingIndexTokens,
        long embeddingQueryTokens,
        long judgeInputTokens,
        long judgeOutputTokens,
        long chatInputTokens,
        long chatOutputTokens,
        BigDecimal chatCostUsd,
        BigDecimal judgeCostUsd,
        BigDecimal indexEmbeddingCostUsd,
        BigDecimal queryEmbeddingCostUsd,
        boolean baselineComparisonApplicable,
        boolean baselineComparisonPassed,
        boolean gatePassed) {

    public static ReleaseReport create(
            String releaseId,
            int chunkCount,
            int sourceCount,
            long ingestDurationMs,
            long evaluatorDurationMs,
            int qualityCaseCount,
            QualitySummary quality,
            List<QualityScore> qualityScores,
            LatencySummary latency,
            List<PipelineResult> results,
            BigDecimal costPerQuery,
            long indexTokens,
            long queryTokens,
            long judgeInputTokens,
            long judgeOutputTokens,
            long chatInputTokens,
            long chatOutputTokens,
            BigDecimal chatCost,
            BigDecimal judgeCost,
            BigDecimal indexCost,
            BigDecimal queryEmbeddingCost) {

        boolean passed = chunkCount > 0
                && sourceCount > 0
                && quality.retrievalHitAt5() >= 0.90
                && quality.relevancyPassRate() >= 0.90
                && quality.groundednessPassRate() >= 0.90
                && quality.abstentionAccuracy() >= 1.0
                && latency.sampleCount() >= 30
                && latency.endToEndP95Ms() <= 5_000
                && costPerQuery.compareTo(new BigDecimal("0.02")) <= 0;

        return new ReleaseReport(
                releaseId, chunkCount, sourceCount, ingestDurationMs, evaluatorDurationMs,
                qualityCaseCount, quality, List.copyOf(qualityScores), latency, results.size(), costPerQuery,
                indexTokens, queryTokens, judgeInputTokens, judgeOutputTokens,
                chatInputTokens, chatOutputTokens,
                chatCost, judgeCost, indexCost, queryEmbeddingCost, false, true, passed);
    }

    public ReleaseReport withBaselineComparison(Properties baseline) {
        double baselineHitAt5 = Double.parseDouble(baseline.getProperty("quality.retrievalHitAt5"));
        double baselineRelevancy = Double.parseDouble(baseline.getProperty("quality.relevancyPassRate"));
        double baselineGroundedness = Double.parseDouble(baseline.getProperty("quality.groundednessPassRate"));
        double baselineAbstention = Double.parseDouble(baseline.getProperty("quality.abstentionAccuracy"));
        long baselineP95 = Long.parseLong(baseline.getProperty("latency.endToEndP95Ms"));
        BigDecimal baselineCost = new BigDecimal(baseline.getProperty("costPerQueryUsd"));

        boolean comparisonPassed = this.quality().retrievalHitAt5()
                    >= baselineHitAt5 - 0.02
                && this.quality().relevancyPassRate() >= baselineRelevancy
                && this.quality().groundednessPassRate() >= baselineGroundedness
                && this.quality().abstentionAccuracy() >= baselineAbstention
                && this.latency().endToEndP95Ms()
                    <= Math.ceil(baselineP95 * 1.10)
                && this.costPerQueryUsd().compareTo(
                    baselineCost.multiply(new BigDecimal("1.10"))) <= 0;

        return new ReleaseReport(
                this.releaseId(), this.chunkCount(), this.sourceCount(), this.ingestDurationMs(),
                this.evaluatorDurationMs(), this.qualityCaseCount(), this.quality(),
                this.qualityScores(), this.latency(), this.queryCount(), this.costPerQueryUsd(),
                this.embeddingIndexTokens(), this.embeddingQueryTokens(),
                this.judgeInputTokens(), this.judgeOutputTokens(),
                this.chatInputTokens(), this.chatOutputTokens(), this.chatCostUsd(),
                this.judgeCostUsd(), this.indexEmbeddingCostUsd(), this.queryEmbeddingCostUsd(),
                true, comparisonPassed, this.gatePassed() && comparisonPassed);
    }

    public Properties toMetricsProperties() {
        Properties snapshot = new Properties();
        snapshot.setProperty("quality.retrievalHitAt5", Double.toString(this.quality().retrievalHitAt5()));
        snapshot.setProperty("quality.relevancyPassRate", Double.toString(this.quality().relevancyPassRate()));
        snapshot.setProperty("quality.groundednessPassRate", Double.toString(this.quality().groundednessPassRate()));
        snapshot.setProperty("quality.abstentionAccuracy", Double.toString(this.quality().abstentionAccuracy()));
        snapshot.setProperty("latency.endToEndP95Ms", Long.toString(this.latency().endToEndP95Ms()));
        snapshot.setProperty("costPerQueryUsd", this.costPerQueryUsd().toPlainString());
        snapshot.setProperty("goldenSetVersion", System.getenv().getOrDefault(
                "RAG_GOLDEN_SET_VERSION", "release-golden-v2"));
        snapshot.setProperty("sourceSha256", System.getenv().getOrDefault("RAG_SOURCE_SHA256", "unknown"));
        snapshot.setProperty("qualityCaseCount", Integer.toString(this.qualityCaseCount()));
        snapshot.setProperty("sourceCount", Integer.toString(this.sourceCount()));
        snapshot.setProperty("releaseId", this.releaseId());
        return snapshot;
    }

    private String qualityCaseMarkdown() {
        return this.qualityScores().stream()
                .map(score -> "| %s | %s | %s | %s | %s |".formatted(
                        score.caseId(),
                        score.answerable() ? (score.retrievalHit() ? "PASS" : "FAIL") : "N/A",
                        score.relevancyPass() ? "PASS" : "FAIL",
                        score.answerable() ? (score.factCheckPass() ? "PASS" : "FAIL") : "N/A",
                        score.answerable() ? "N/A" : (score.abstentionPass() ? "PASS" : "FAIL")))
                .collect(java.util.stream.Collectors.joining("\n"));
    }

    public String toMarkdown() {
        String baselineId = System.getenv().getOrDefault("RAG_BASELINE_RELEASE_ID", "baseline-not-set");
        String chatModel = System.getenv().getOrDefault("RAG_CHAT_MODEL", "unknown");
        String embeddingModel = System.getenv().getOrDefault("RAG_EMBEDDING_MODEL", "unknown");
        String embeddingDimensions = System.getenv().getOrDefault("RAG_EMBEDDING_DIMENSIONS", "unknown");
        String commit = System.getenv().getOrDefault("GIT_COMMIT", "unknown");
        String environment = System.getenv().getOrDefault("SPRING_PROFILES_ACTIVE", "release");
        String goldenSetVersion = System.getenv().getOrDefault("RAG_GOLDEN_SET_VERSION", "release-golden-v2");
        String sourceSha256 = System.getenv().getOrDefault("RAG_SOURCE_SHA256", "unknown");
        String chunkSize = System.getenv().getOrDefault("RAG_RELEASE_CHUNK_SIZE", "450");
        String chunkOverlap = System.getenv().getOrDefault("RAG_RELEASE_CHUNK_OVERLAP", "60");
        String topK = System.getenv().getOrDefault("RAG_RELEASE_TOP_K", "5");
        String threshold = System.getenv().getOrDefault("RAG_RELEASE_SIMILARITY_THRESHOLD", "0.55");
        String indexVolume = System.getenv().getOrDefault("RAG_EXPECTED_QUERIES_PER_INDEX", "unknown");
        String chatInputRate = System.getenv().getOrDefault("RAG_CHAT_INPUT_USD_PER_MILLION", "unknown");
        String chatOutputRate = System.getenv().getOrDefault("RAG_CHAT_OUTPUT_USD_PER_MILLION", "unknown");
        String embeddingRate = System.getenv().getOrDefault("RAG_EMBEDDING_USD_PER_MILLION", "unknown");
        return """
                # RAG Release Report

                - Release: %s
                - Baseline: %s
                - Build/commit: %s
                - Environment: %s
                - Run time UTC: %s
                - Chat model: %s
                - Embedding profile: %s / %s dimensions
                - Vector store: PGVector
                - Golden set version: %s
                - Source SHA-256: %s
                - Chunk/retrieval config: size %s, overlap %s, topK %s, threshold %s
                - Index amortization volume: %s queries
                - Sources indexed: %d
                - Chunks indexed: %d
                - Ingest duration: %d ms
                - Evaluator duration: %d ms
                - Golden cases: %d
                - Query executions: %d
                - Gate: **%s**
                - Baseline comparison: **%s**

                ## Quality

                | Metric | Result | Gate |
                | --- | ---: | ---: |
                | Retrieval hit@5 | %.2f%% | >= 90%% |
                | Relevancy pass | %.2f%% | >= 90%% |
                | Groundedness pass | %.2f%% | >= 90%% |
                | Abstention accuracy | %.2f%% | = 100%% |

                ## Per-case quality

                | Case | Retrieval | Relevancy | Groundedness | Abstention |
                | --- | --- | --- | --- | --- |
                %s

                ## Latency

                | Stage | p50 ms | p95 ms |
                | --- | ---: | ---: |
                | Retrieval | %d | %d |
                | Generation | %d | %d |
                | End-to-end | %d | %d |
                | Samples | %d | |

                ## Cost

                | Item | Value |
                | --- | ---: |
                | Chat generation | $%s |
                | Chat input tokens | %d |
                | Chat output tokens | %d |
                | Judge input tokens | %d |
                | Judge output tokens | %d |
                | Evaluator / judge | $%s |
                | Index embedding tokens | %d |
                | Query embedding tokens | %d |
                | Index embedding cost | $%s |
                | Query embedding cost | $%s |
                | Estimated cost/query | $%s |
                | Estimated cost/1,000 queries | $%s |
                | Token rates USD / 1M | chat input %s; chat output %s; embedding %s |

                ## Decision

                %s
                """.formatted(
                this.releaseId(), baselineId, commit, environment, Instant.now().toString(),
                chatModel, embeddingModel, embeddingDimensions, goldenSetVersion, sourceSha256,
                chunkSize, chunkOverlap, topK, threshold, indexVolume,
                this.sourceCount(), this.chunkCount(), this.ingestDurationMs(), this.evaluatorDurationMs(),
                this.qualityCaseCount(), this.queryCount(),
                this.gatePassed() ? "PASS" : "FAIL",
                !this.baselineComparisonApplicable() ? "N/A" :
                        (this.baselineComparisonPassed() ? "PASS" : "FAIL"),
                this.quality().retrievalHitAt5() * 100,
                this.quality().relevancyPassRate() * 100,
                this.quality().groundednessPassRate() * 100,
                this.quality().abstentionAccuracy() * 100,
                this.qualityCaseMarkdown(),
                this.latency().retrievalP50Ms(), this.latency().retrievalP95Ms(),
                this.latency().generationP50Ms(), this.latency().generationP95Ms(),
                this.latency().endToEndP50Ms(), this.latency().endToEndP95Ms(),
                this.latency().sampleCount(), this.chatCostUsd().toPlainString(),
                this.chatInputTokens(), this.chatOutputTokens(),
                this.judgeInputTokens(), this.judgeOutputTokens(),
                this.judgeCostUsd().toPlainString(),
                this.embeddingIndexTokens(), this.embeddingQueryTokens(),
                this.indexEmbeddingCostUsd().toPlainString(),
                this.queryEmbeddingCostUsd().toPlainString(),
                this.costPerQueryUsd().toPlainString(),
                this.costPerQueryUsd().multiply(BigDecimal.valueOf(1_000)).toPlainString(),
                chatInputRate, chatOutputRate, embeddingRate,
                this.gatePassed() ? "Candidate meets the example release thresholds." :
                        "Candidate does not meet the example release thresholds. Keep baseline active.");
    }
}
```

Trong project thực tế, tách report builder khỏi JUnit test để có thể chạy như CLI job và lưu report cùng artifact của build. Ví dụ trên gom vào test để lab dễ theo dõi; nếu test fail, file report vẫn được ghi trước assertion.

### 10.3. So sánh với baseline

Không chỉ so candidate với ngưỡng tuyệt đối. So sánh cùng golden set và cùng cấu hình tải với baseline:

| Metric | Điều kiện mẫu |
| --- | --- |
| Retrieval hit@5 | Không giảm quá 2 điểm phần trăm so baseline và vẫn đạt SLO |
| Relevancy | Không giảm so baseline; đạt tối thiểu 90% |
| Groundedness | Không giảm so baseline; đạt tối thiểu 90% |
| End-to-end p95 | Không tăng quá 10% so baseline và dưới SLA |
| Cost/query | Không tăng quá 10% so baseline và dưới ngân sách |
| Error/timeout rate | Không tăng đáng kể; không có lỗi bảo mật hoặc tenant isolation |

`withBaselineComparison()` trong code tự động áp dụng các ngưỡng quality, p95 và cost; error/timeout, ACL và tenant isolation là điều kiện vận hành bổ sung phải xác nhận trong canary trước promotion.

Nếu candidate tăng chất lượng nhưng tăng chi phí, hãy ghi rõ trade-off và yêu cầu chủ sở hữu dịch vụ phê duyệt. Không tự điều chỉnh ngưỡng sau khi thấy kết quả để biến một lần chạy FAIL thành PASS.

## 11. Quan sát bằng Micrometer và Prometheus

Spring AI phát observations cho `ChatClient`, advisors, chat model, embedding model và vector store. Dùng metrics để kiểm tra token usage và thời gian của các thao tác; trace giúp nối các span theo một request.

Các metric Prometheus quan trọng:

| Metric | Ý nghĩa |
| --- | --- |
| `gen_ai_chat_client_operation_seconds_*` | Thời gian gọi `ChatClient` |
| `spring.ai.advisor` observation | Thời gian advisor trong chain; xem meter name thực tế của registry |
| `gen_ai_client_operation_seconds_*` | Thời gian chat/embedding model operation |
| `gen_ai_client_token_usage_total` | Token usage theo input/output/total |
| `db_vector_client_operation_seconds_*` | Thời gian vector store add/query/delete |

Mở endpoint metrics trong môi trường local:

```bash
curl http://localhost:8080/actuator/prometheus
```

PromQL cho end-to-end chat model p95 (sau khi bật histogram):

```promql
histogram_quantile(
  0.95,
  sum by (le, gen_ai_system) (
    rate(gen_ai_client_operation_seconds_bucket{gen_ai_operation_name="chat", gen_ai_request_model="gpt-5-mini"}[5m])
  )
)
```

PromQL cho average vector query latency:

```promql
sum by (db_system) (
  rate(db_vector_client_operation_seconds_sum{db_operation_name="query"}[5m])
)
/
sum by (db_system) (
  rate(db_vector_client_operation_seconds_count{db_operation_name="query"}[5m])
)
```

Spring AI metrics đo từng operation; `PipelineResult.totalMs` đo latency theo góc nhìn của request lab. Hai số liệu bổ sung cho nhau. Không cộng timer lồng nhau như thể chúng là các khoảng thời gian độc lập vì `ChatClient` span có thể bao gồm advisor và model call bên trong.

Không bật logging toàn bộ prompt/completion hoặc tool arguments trong production chỉ để có report. Dữ liệu này có thể chứa thông tin nhạy cảm. Dùng token count, model ID, release ID và reason code; tránh label có cardinality cao như raw query hoặc document content.

## 12. Canary, promote và rollback

### 12.1. Release catalog

Candidate chỉ được promote khi report PASS. Dùng catalog lưu trạng thái và một active pointer riêng. Ví dụ schema tối giản:

```sql
CREATE TABLE rag_release_catalog (
    release_id       varchar(120) PRIMARY KEY,
    state            varchar(20) NOT NULL,
    created_at       timestamptz NOT NULL DEFAULT now(),
    activated_at     timestamptz,
    report_uri       text,
    CHECK (state IN ('CANDIDATE', 'ACTIVE', 'RETIRED', 'REJECTED'))
);

CREATE TABLE rag_active_release (
    singleton_id     integer PRIMARY KEY CHECK (singleton_id = 1),
    release_id       varchar(120) NOT NULL REFERENCES rag_release_catalog(release_id),
    updated_at       timestamptz NOT NULL DEFAULT now()
);

INSERT INTO rag_release_catalog(release_id, state)
VALUES ('baseline-2026-11-28', 'ACTIVE')
ON CONFLICT (release_id) DO NOTHING;

INSERT INTO rag_active_release(singleton_id, release_id)
VALUES (1, 'baseline-2026-11-28')
ON CONFLICT (singleton_id) DO NOTHING;
```

Thêm baseline và candidate vào catalog sau khi index xong. `rag_active_release` là nguồn sự thật để request router lấy release ID đang phục vụ. Không lấy active release từ request parameter do client tự gửi.

### 12.2. Promotion bằng compare-and-set

Sau khi release gate PASS và được người có thẩm quyền duyệt, chuyển active pointer trong transaction. Điều kiện `WHERE release_id = :expectedBaseline` tránh ghi đè nếu một release khác đã được promote trong lúc kiểm thử.

```sql
INSERT INTO rag_release_catalog(release_id, state, report_uri)
VALUES (
    'candidate-2026-11-28-01',
    'CANDIDATE',
    'build/release-report-candidate-2026-11-28-01.md'
)
ON CONFLICT (release_id) DO UPDATE
SET state = 'CANDIDATE', report_uri = EXCLUDED.report_uri
WHERE rag_release_catalog.state IN ('CANDIDATE', 'REJECTED');

BEGIN;

DO $$
DECLARE changed_rows integer;
BEGIN
    UPDATE rag_active_release
    SET release_id = 'candidate-2026-11-28-01', updated_at = now()
    WHERE singleton_id = 1 AND release_id = 'baseline-2026-11-28';
    GET DIAGNOSTICS changed_rows = ROW_COUNT;
    IF changed_rows <> 1 THEN
        RAISE EXCEPTION 'Active release changed concurrently; promotion aborted';
    END IF;

    UPDATE rag_release_catalog
    SET state = 'RETIRED'
    WHERE release_id = 'baseline-2026-11-28' AND state = 'ACTIVE';
    GET DIAGNOSTICS changed_rows = ROW_COUNT;
    IF changed_rows <> 1 THEN
        RAISE EXCEPTION 'Expected baseline ACTIVE row; promotion aborted';
    END IF;

    UPDATE rag_release_catalog
    SET state = 'ACTIVE', activated_at = now()
    WHERE release_id = 'candidate-2026-11-28-01' AND state = 'CANDIDATE';
    GET DIAGNOSTICS changed_rows = ROW_COUNT;
    IF changed_rows <> 1 THEN
        RAISE EXCEPTION 'Candidate is not in CANDIDATE state; promotion aborted';
    END IF;
END $$;

COMMIT;
```

`RAISE EXCEPTION` làm transaction thất bại nếu compare-and-set hoặc state transition không cập nhật đúng một hàng; PostgreSQL sẽ rollback toàn bộ thay đổi. Chạy script này trong một migration/operation có audit, không chạy từng câu lệnh độc lập.

### 12.3. Canary

Trước khi chuyển 100% traffic, route một tỷ lệ nhỏ, ví dụ 5%, sang candidate trong khoảng quan sát được phê duyệt. Chọn release theo hash ổn định của tenant ID và subject ID đã xác thực để cùng một người dùng không liên tục đổi phiên bản giữa các request.

Ví dụ router tối giản dùng tenant và subject đã xác thực:

```java
public class ReleaseRouter {

    public String selectRelease(
            String activeReleaseId,
            String candidateReleaseId,
            String tenantId,
            String subjectId,
            boolean canaryEnabled) {

        int bucket = Math.floorMod((tenantId + ":" + subjectId).hashCode(), 100);
        return canaryEnabled && bucket < 5
                ? candidateReleaseId
                : activeReleaseId;
    }
}
```

`activeReleaseId` và `candidateReleaseId` phải được đọc từ release catalog/feature flag phía server. Không cho client chọn release ID hoặc tỷ lệ canary.

Theo dõi riêng baseline và candidate:

- Error rate, timeout và empty retrieval.
- p50/p95 latency.
- Retrieval hit hoặc proxy metric chất lượng.
- Token usage và cost/query.
- Feedback xấu, citation thiếu hoặc câu trả lời không grounded.
- Sự cố ACL/tenant isolation hoặc dữ liệu bị lộ.

Canary không thay thế golden evaluation. Nó bổ sung bằng chứng từ traffic thực tế trong giới hạn dữ liệu và chính sách đã duyệt. Khi canary đạt, chuyển active pointer sang candidate và tắt cờ canary để toàn bộ traffic dùng release mới.

### 12.4. Rollback

Nếu candidate vượt error/latency/cost budget hoặc có lỗi chất lượng/bảo mật, tắt cờ canary trước rồi chuyển active pointer về baseline bằng compare-and-set; nếu không, router vẫn có thể gửi một phần traffic sang candidate. Giữ candidate index và report trong thời gian điều tra; không xóa ngay dữ liệu cần cho audit.

```sql
BEGIN;

DO $$
DECLARE changed_rows integer;
BEGIN
    UPDATE rag_active_release
    SET release_id = 'baseline-2026-11-28', updated_at = now()
    WHERE singleton_id = 1 AND release_id = 'candidate-2026-11-28-01';
    GET DIAGNOSTICS changed_rows = ROW_COUNT;
    IF changed_rows <> 1 THEN
        RAISE EXCEPTION 'Active release changed concurrently; rollback aborted';
    END IF;

    UPDATE rag_release_catalog
    SET state = 'RETIRED'
    WHERE release_id = 'candidate-2026-11-28-01' AND state = 'ACTIVE';
    GET DIAGNOSTICS changed_rows = ROW_COUNT;
    IF changed_rows <> 1 THEN
        RAISE EXCEPTION 'Expected candidate ACTIVE row; rollback aborted';
    END IF;

    UPDATE rag_release_catalog
    SET state = 'ACTIVE', activated_at = now()
    WHERE release_id = 'baseline-2026-11-28' AND state = 'RETIRED';
    GET DIAGNOSTICS changed_rows = ROW_COUNT;
    IF changed_rows <> 1 THEN
        RAISE EXCEPTION 'Expected baseline RETIRED row; rollback aborted';
    END IF;
END $$;

COMMIT;
```

Nếu compare-and-set không khớp, rollback dừng và cần đọc active pointer hiện tại trước khi retry.

## 13. Chạy bài thực hành từ đầu đến cuối

Thực hiện theo thứ tự:

1. Kiểm tra project dùng Spring AI 2.1.0 và có các starter cần thiết.
2. Khởi động PGVector bằng `docker compose -f compose.release.yml up -d`.
3. Thiết lập `OPENAI_API_KEY`, database password, model ID và token price variables.
4. Tạo `production-release-policy.md`, `incident-response-policy.md` và golden dataset có câu hỏi answerable/abstention.
5. Thêm `GoldenCase`, `ReleasePipeline`, `PipelineResult`, `ReleaseQualityEvaluator`, `QualityScore`, `QualitySummary`, `LatencySummary`, `TokenMetricCounter`, `TokenRates`, `ReleaseReport` và `RagReleaseIT`.
6. Đưa baseline vào index với release ID riêng; lưu report baseline.
7. Tạo candidate bằng cùng nguồn và release ID mới; nếu có thay đổi, chỉ thay một nhóm cấu hình mỗi thí nghiệm.
8. Chụp metric counter trước/sau ingest và query để lấy embedding token usage.
9. Chạy golden set, thu response usage, retrieval hit, latency và evaluator scores.
10. Tạo `build/release-report-<release-id>.md` và `build/release-metrics-<release-id>.properties`; xem từng case fail, không chỉ nhìn điểm trung bình.
11. So candidate với baseline và release thresholds đã phê duyệt.
12. Nếu FAIL, giữ baseline active và điều tra; không promote.
13. Nếu PASS, tạo release catalog candidate và xin phê duyệt canary.
14. Chạy canary 5%, theo dõi latency, quality proxy, error và cost.
15. Promote active pointer khi canary đạt; nếu không, rollback bằng compare-and-set.

Chạy cùng bài test hai lần với cùng nguồn và golden set. Ví dụ baseline dùng chunk size 600, overlap 80, topK 8; candidate dùng chunk size 450, overlap 60, topK 5. Các giá trị này chỉ minh họa một thay đổi có thể đo; hãy thay bằng baseline/candidate thực tế của bạn.

```bash
export SPRING_PROFILES_ACTIVE=release
export RAG_BASELINE_RELEASE_ID=baseline-2026-11-28
export RAG_SOURCE_SHA256="$(sha256sum src/main/resources/knowledge/production-release-policy.md src/main/resources/knowledge/incident-response-policy.md | awk '{print $1}' | paste -sd ':' -)"
export RAG_GOLDEN_SET_VERSION=release-golden-v2
export RAG_RELEASE_ROLE=baseline
export RAG_RELEASE_ID=baseline-2026-11-28
export RAG_RELEASE_CHUNK_SIZE=600
export RAG_RELEASE_CHUNK_OVERLAP=80
export RAG_RELEASE_TOP_K=8
export RAG_RELEASE_SIMILARITY_THRESHOLD=0.50
./mvnw -Dtest=RagReleaseIT test

export RAG_RELEASE_ROLE=candidate
export RAG_RELEASE_ID=candidate-2026-11-28-01
export RAG_RELEASE_CHUNK_SIZE=450
export RAG_RELEASE_CHUNK_OVERLAP=60
export RAG_RELEASE_TOP_K=5
export RAG_RELEASE_SIMILARITY_THRESHOLD=0.55
./mvnw -Dtest=RagReleaseIT test
```

Hoặc với Gradle:

```bash
export RAG_SOURCE_SHA256="$(sha256sum src/main/resources/knowledge/production-release-policy.md src/main/resources/knowledge/incident-response-policy.md | awk '{print $1}' | paste -sd ':' -)"
export RAG_GOLDEN_SET_VERSION=release-golden-v2
SPRING_PROFILES_ACTIVE=release RAG_BASELINE_RELEASE_ID=baseline-2026-11-28 RAG_RELEASE_ROLE=baseline RAG_RELEASE_ID=baseline-2026-11-28 RAG_RELEASE_CHUNK_SIZE=600 RAG_RELEASE_CHUNK_OVERLAP=80 RAG_RELEASE_TOP_K=8 RAG_RELEASE_SIMILARITY_THRESHOLD=0.50 ./gradlew test --tests "com.example.rag.release.RagReleaseIT"
SPRING_PROFILES_ACTIVE=release RAG_BASELINE_RELEASE_ID=baseline-2026-11-28 RAG_RELEASE_ROLE=candidate RAG_RELEASE_ID=candidate-2026-11-28-01 RAG_RELEASE_CHUNK_SIZE=450 RAG_RELEASE_CHUNK_OVERLAP=60 RAG_RELEASE_TOP_K=5 RAG_RELEASE_SIMILARITY_THRESHOLD=0.55 ./gradlew test --tests "com.example.rag.release.RagReleaseIT"
```

Trên Windows PowerShell, dùng `mvnw.cmd` và đặt profile/config trước từng lần chạy:

```powershell
$env:SPRING_PROFILES_ACTIVE = "release"
$deploymentHash = (Get-FileHash "src/main/resources/knowledge/production-release-policy.md" -Algorithm SHA256).Hash.ToLower()
$incidentHash = (Get-FileHash "src/main/resources/knowledge/incident-response-policy.md" -Algorithm SHA256).Hash.ToLower()
$env:RAG_SOURCE_SHA256 = "$deploymentHash`:$incidentHash"
$env:RAG_GOLDEN_SET_VERSION = "release-golden-v2"
$env:RAG_RELEASE_ROLE = "baseline"
$env:RAG_RELEASE_ID = "baseline-2026-11-28"
$env:RAG_RELEASE_CHUNK_SIZE = "600"
$env:RAG_RELEASE_CHUNK_OVERLAP = "80"
$env:RAG_RELEASE_TOP_K = "8"
$env:RAG_RELEASE_SIMILARITY_THRESHOLD = "0.50"
.\mvnw.cmd -Dtest=RagReleaseIT test

$env:RAG_RELEASE_ROLE = "candidate"
$env:RAG_RELEASE_ID = "candidate-2026-11-28-01"
$env:RAG_RELEASE_CHUNK_SIZE = "450"
$env:RAG_RELEASE_CHUNK_OVERLAP = "60"
$env:RAG_RELEASE_TOP_K = "5"
$env:RAG_RELEASE_SIMILARITY_THRESHOLD = "0.55"
.\mvnw.cmd -Dtest=RagReleaseIT test
```

Mỗi lần chạy tạo `build/release-report-<release-id>.md` và `build/release-metrics-<release-id>.properties`. Candidate đọc snapshot properties của baseline để kiểm tra source checksum/golden set và so sánh relative gate trước khi có thể PASS.

## 14. Mẫu báo cáo phát hành

`build/release-report-<release-id>.md` nên có nội dung tương tự mẫu sau; file `.properties` cùng release ID lưu metric snapshot để so sánh tự động. Các giá trị dưới đây chỉ minh họa cách trình bày, không phải kết quả đo của project:

```markdown
# RAG Release Report

- Release ID: candidate-2026-11-28-01
- Baseline: baseline-2026-11-28
- Build/commit: <commit-sha>
- Environment: release-lab
- Run time UTC: <timestamp>
- Chat model: <model-id>
- Embedding model/profile: <model-id>/<dimensions>
- Golden set: release-golden-v2 (7 lab cases)
- Sources indexed: 2
- Source SHA-256: <sha256>
- Chunk/retrieval config: size 450, overlap 60, topK 5, threshold 0.55
- Evaluator duration: <milliseconds>

## Quality

| Metric | Baseline | Candidate | Gate |
| --- | ---: | ---: | --- |
| Retrieval hit@5 | 100.0% | 100.0% | PASS |
| Relevancy pass | 100.0% | 100.0% | PASS |
| Groundedness pass | 100.0% | 100.0% | PASS |
| Abstention accuracy | 100% | 100% | PASS |

## Per-case quality

| Case | Retrieval | Relevancy | Groundedness | Abstention |
| --- | --- | --- | --- | --- |
| Q01 | PASS | PASS | PASS | N/A |
| Q02 | PASS | PASS | PASS | N/A |
| Q03 | PASS | PASS | PASS | N/A |
| Q04 | PASS | PASS | PASS | N/A |
| Q05 | N/A | PASS | N/A | PASS |
| Q06 | PASS | PASS | PASS | N/A |
| Q07 | PASS | PASS | PASS | N/A |

## Latency

| Stage | Baseline p95 | Candidate p95 | Gate |
| --- | ---: | ---: | --- |
| Retrieval | 180 ms | 165 ms | PASS |
| Generation | 2,450 ms | 2,520 ms | PASS |
| End-to-end | 2,780 ms | 2,810 ms | PASS |

## Cost

| Item | Baseline | Candidate |
| --- | ---: | ---: |
| Index embedding tokens | <measured> | <measured> |
| Query embedding tokens | <measured> | <measured> |
| Chat input/output tokens | <measured> | <measured> |
| Index cost | <USD> | <USD> |
| Query embedding cost | <USD> | <USD> |
| Serving cost/query | <USD> | <USD> |
| Serving cost/1,000 queries | <USD> | <USD> |
| Evaluator cost | <USD> | <USD> |
| Token rates USD / 1M | <chat input/output, embedding> | <chat input/output, embedding> |

## Release decision

- Gate: PASS / FAIL
- Baseline comparison: PASS / FAIL
- Canary: pending / pass / rollback
- Approver: <owner>
- Evidence: <report and dashboard links>
- Known limitations: <list>
```

Không copy số minh họa vào report thật. Mọi số liệu phải đến từ test run, provider usage, metrics hoặc billing export có timestamp và model ID.

## 15. Release gate và lỗi cần dừng phát hành

Các điều kiện sau nên làm candidate FAIL hoặc HOLD:

| Điều kiện | Hành động |
| --- | --- |
| Retrieval hit@5 thấp hơn ngưỡng | Kiểm tra parser, chunking, embedding, filter và topK |
| Relevancy/groundedness giảm | Xem case fail, context, prompt và source revision |
| Empty context không trả lời abstention rõ ràng | Chặn generation bằng application gate hoặc sửa retrieval |
| p95 vượt SLA | Xem vector query, model latency, concurrency và retry |
| Cost/query vượt budget | Xem prompt size, topK, chunk overlap, model tier và caching |
| Token usage không đo được | HOLD cost gate; không ghi 0 hoặc ước lượng không có nhãn |
| Embedding dimension mismatch | Dừng index; tạo schema/index tương thích |
| Metadata filter thiếu tenant/release scope | Dừng release vì nguy cơ truy cập sai dữ liệu |
| Candidate có stale/duplicate chunks | Dừng promote; đối soát manifest và release ID |
| Canary có lỗi ACL, dữ liệu nhạy cảm hoặc side effect ngoài quyền | Rollback ngay và xử lý incident theo quy trình |

## 16. Kiểm thử release pipeline

| ID | Kiểm thử | Kết quả mong đợi |
| --- | --- | --- |
| R01 | Ingest nguồn vào candidate | Chunk count lớn hơn 0, có release/source metadata |
| R02 | Chạy lại cùng candidate ID | Không còn chunk đuôi cũ; cùng stable IDs không tạo duplicate logic |
| R03 | Retriever với candidate ID | Không trả document từ baseline |
| R04 | Retriever với tenant khác | Không trả dữ liệu của tenant lab |
| R05 | Golden question có đáp án | Expected source xuất hiện trong topK |
| R06 | Golden question không có đáp án | Pipeline abstain hoặc đánh dấu unsupported |
| R07 | Chat response có usage | Prompt/completion tokens được ghi |
| R08 | Provider không trả usage | Cost gate chuyển UNKNOWN/HOLD, không ghi 0 |
| R09 | Quality evaluator fail | Release gate FAIL |
| R10 | p95 vượt SLA | Release gate FAIL |
| R11 | Cost/query vượt budget | Release gate FAIL |
| R12 | Candidate PASS | Catalog cho phép vào canary, chưa tự động promote |
| R13 | Canary fail | Active pointer trở về baseline |
| R14 | Compare-and-set bị conflict | Promotion dừng, đọc lại active release |
| R15 | Rollback | Request mới dùng baseline; candidate giữ lại cho audit |

## 17. Troubleshooting

| Hiện tượng | Nguyên nhân thường gặp | Cách xử lý |
| --- | --- | --- |
| PGVector không tạo schema | Chưa bật `initialize-schema` hoặc DB extension thiếu | Bật schema init trong lab; kiểm tra quyền DB và extension |
| Embedding dimension mismatch | Model dimension không khớp cột vector | Tạo index/schema mới đúng dimension; không trộn vector |
| Candidate retrieval trả baseline | Filter `release_id` thiếu hoặc metadata không được ghi | Kiểm tra metadata trên từng chunk và filter expression |
| Chunk cũ còn sau re-ingest | Cleanup chỉ xóa ID mới hoặc không dùng manifest | Xóa theo tenant + source + release filter trước khi ghi candidate |
| Golden hit rate thấp | Chunk size, overlap, parser hoặc query mismatch | Xem topK/source, thay từng tham số và chạy lại cùng dataset |
| Relevancy tốt nhưng fact check kém | Response liên quan nhưng có claim không được chứng minh | Kiểm tra context và yêu cầu trích dẫn claim |
| p95 dao động mạnh | Cold start, rate limit, concurrency hoặc provider queue | Tách warm-up, chạy nhiều mẫu và xem trace |
| Cost report bằng 0 bất thường | Usage thiếu hoặc metric counter chưa scrape | Đánh dấu UNKNOWN, lấy provider billing/metrics và chạy lại |
| Evaluator làm tăng chi phí | Judge model chạy thêm call cho từng response | Báo evaluator cost riêng; chỉ chạy trên golden set cần thiết |
| Candidate PASS nhưng canary fail | Golden set không bao phủ traffic thực hoặc tải khác | Rollback, bổ sung case và chạy load test |

## 18. Hoàn tất và lưu bằng chứng

Trước khi kết thúc lab, xác nhận:

- [ ] Baseline và candidate có release ID riêng.
- [ ] Source, revision, tenant và release metadata được lưu trên từng chunk.
- [ ] Pipeline ingest, retrieve và generate chạy end-to-end.
- [ ] Golden dataset giống nhau giữa baseline và candidate.
- [ ] Retrieval hit@k, relevancy và groundedness được tính.
- [ ] p50/p95 có sample count và không tính evaluator latency vào serving latency.
- [ ] Chat và embedding tokens có nguồn số liệu rõ ràng.
- [ ] Cost report có giá token, model ID và thời điểm áp dụng.
- [ ] Unknown usage không bị ghi thành zero.
- [ ] `build/release-report-<release-id>.md` được tạo trước khi release gate assertion chạy.
- [ ] `build/release-metrics-<release-id>.properties` được lưu để candidate kiểm tra cùng source checksum/golden set và so sánh với baseline.
- [ ] Candidate chỉ được promote sau khi quality/latency/cost gate PASS.
- [ ] Canary có tiêu chí dừng và rollback được kiểm tra.
- [ ] Active release pointer và audit evidence được lưu.

Một lần phát hành thử tốt phải trả lời được ba câu hỏi: câu trả lời có grounded và đủ chất lượng không, pipeline có đáp ứng latency mục tiêu không, và chi phí cho mỗi truy vấn có nằm trong ngân sách không. Khi report ghi rõ dataset, release ID, model, usage, percentile, giá token và quyết định gate, nhóm có thể so sánh candidate với baseline bằng bằng chứng và rollback nhanh nếu chất lượng hoặc vận hành suy giảm.

## Tài liệu tham khảo

- [Spring AI 2.1.0 — ETL Pipeline](https://docs.spring.io/spring-ai/reference/api/etl-pipeline.html): `TextReader`, `TokenTextSplitter`, `DocumentReader`, `DocumentTransformer` và `DocumentWriter`.
- [Spring AI 2.1.0 — PGVector](https://docs.spring.io/spring-ai/reference/api/vectordbs/pgvector.html): PGVector starter, schema initialization, dimensions, distance type và `VectorStore`.
- [Spring AI 2.1.0 — Retrieval Augmented Generation](https://docs.spring.io/spring-ai/reference/api/retrieval-augmented-generation.html): `RetrievalAugmentationAdvisor`, `VectorStoreDocumentRetriever`, topK, similarity threshold và metadata filters.
- [Spring AI 2.1.0 — Evaluation Testing](https://docs.spring.io/spring-ai/reference/api/testing.html): `EvaluationRequest`, `RelevancyEvaluator` và `FactCheckingEvaluator`.
- [Spring AI 2.1.0 — Chat Response Metadata](https://docs.spring.io/spring-ai/reference/api/usage-handling.html): prompt/completion token usage và model response metadata.
- [Spring AI 2.1.0 — Observability](https://docs.spring.io/spring-ai/reference/observability/index.html): Micrometer observations, token usage, ChatClient, embedding model và vector store metrics.
