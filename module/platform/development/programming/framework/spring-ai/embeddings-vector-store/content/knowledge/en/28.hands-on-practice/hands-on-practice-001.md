# Building an End-to-End Vietnamese Document Semantic Search Engine

This hands-on practice builds a semantic search service for Vietnamese documents using Spring AI, PostgreSQL, and PGvector. Users submit documents already extracted as plain text; the application splits the content into small chunks, generates embeddings, stores them with metadata in a vector store, and then accepts Vietnamese questions and returns the most semantically similar passages. The entire flow is organized around two core Spring AI abstractions: <code>EmbeddingModel</code> generates vectors and <code>VectorStore</code> manages storing, filtering, and searching vectors.

The expected outcome is an application that runs in a development environment, exposes ingest and search APIs, scopes results by tenant, and includes a question set to evaluate retrieval quality. The practice focuses on wiring the components into a complete pipeline. File reading, OCR, or connectors can be added later without rewriting the embedding and search logic.

## 1. Architecture and Data Flow

The service has two independent flows.

**The ingest flow** receives source text, authenticates permissions, generates a source ID, splits chunks, attaches server-managed metadata, and calls <code>VectorStore.add</code>. With the PGvector adapter, adding documents typically uses the configured <code>EmbeddingModel</code> to generate vectors before writing to PostgreSQL.

**The query flow** receives a question, extracts the tenant from the authenticated identity, builds a server-side metadata filter, and calls <code>VectorStore.similaritySearch</code>. The adapter can generate an embedding for the question and then query the nearest vectors. The application returns the content, title, and chunk position so the UI can display context.

~~~mermaid
flowchart TD
    A[Uploaded text] --> B[Authentication and validation]
    B --> C[TokenTextSplitter]
    C --> D[Attach trusted metadata]
    D --> E[EmbeddingModel]
    E --> F[PGvector]
    Q[Vietnamese question] --> R[Extract tenant from principal]
    R --> S[EmbeddingModel]
    S --> T[Similarity search + tenant filter]
    F --> T
    T --> U[Return relevant chunks]
~~~

Each chunk is stored with metadata fields such as:

| Field | Purpose | Value Source |
|---|---|---|
| <code>tenant_id</code> | Isolate data across tenants | Authenticated principal |
| <code>source_id</code> | Group chunks belonging to the same document | Server-generated |
| <code>title</code> | Display source in results | Validated input data |
| <code>chunk_index</code> | Identify chunk position in document | Ingest pipeline |
| <code>language</code> | Classify language | Ingest policy, e.g. <code>vi</code> |
| <code>ingested_at</code> | Track ingestion timestamp | Server clock |

Access control metadata must be derived from the application's identity and policy. Never take <code>tenant_id</code> from the request body or let the document declare its own read permissions.

## 2. Environment Setup

Prerequisites:

- A JDK compatible with the chosen Spring Boot version.
- Maven or Gradle.
- Docker to run PostgreSQL with the PGvector extension.
- An embedding provider API key configured via an environment variable.
- A consistent Spring AI version across the BOM and starters.

The examples below use Maven. Artifact names and configuration properties may vary between Spring AI release trains; choose the same BOM and starter version according to your project version's documentation.

### 2.1. Declaring Dependencies

Import the Spring AI BOM in the <code>dependencyManagement</code> section:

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

Add the required dependencies to <code>dependencies</code>:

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

The OpenAI starter provides <code>EmbeddingModel</code>; the PGvector starter configures <code>VectorStore</code> backed by PostgreSQL. If your project uses another embeddings provider, swap the corresponding starter and keep a vector store configuration compatible with that model.

### 2.2. Running PostgreSQL and PGvector

Create a Compose file in the practice project:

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

Start the database:

~~~bash
docker compose up -d
~~~

The image comes with PGvector pre-installed. The username and password above are for local development only; shared or production environments require separate secrets, least-privilege database permissions, and controlled schema migrations.

### 2.3. Application Configuration

Example <code>application.yml</code>:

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

Set the <code>OPENAI_API_KEY</code> environment variable before running the application. The <code>text-embedding-3-small</code> model typically returns 1536-dimensional vectors by default; the vector column size in PGvector must match the actual dimensions of the model and embedding configuration. If you switch models or request a different dimension count, verify the schema and regenerate the corresponding embeddings.

<code>initialize-schema: true</code> is convenient for learning environments. In production, manage extensions, tables, indexes, and permissions with controlled migrations after verifying the schema required by the adapter in use.

## 3. Building the Ingest API

In this practice, the API accepts a title and UTF-8 text content. This is a simple entry point to keep the focus on the semantic pipeline. In real deployments, you can replace the content input with file uploads, object storage, or connectors; the chunking, metadata attachment, and vector write steps remain the same.

### 3.1. Defining Request and Response DTOs

Place each public record in a separate Java file with the same class name, e.g. <code>IngestDocumentRequest.java</code> and <code>IngestDocumentResponse.java</code>.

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

Size limits on the DTO are the first validation layer. The application also needs request body size limits at the web server or reverse proxy so that an oversized payload is not read into memory before validation runs.

### 3.2. Chunking and Writing to VectorStore

Use <code>TokenTextSplitter</code> to split text into passages suitable for embedding. A token splitter operates on token limits rather than cutting strings at a fixed character count. The default configuration is suitable for initial experimentation; afterward, tune it based on the model, document length, and Vietnamese retrieval quality.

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

            // Copy metadata and overwrite security fields from the server.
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
                    "Content did not produce any valid chunks"
            );
        }

        // VectorStore uses the configured EmbeddingModel to generate vectors.
        vectorStore.add(chunks);

        return new IngestDocumentResponse(sourceId, chunks.size());
    }
}
~~~

This code demonstrates a fresh ingest. <code>sourceId</code> is generated by the server, while <code>tenantId</code> is passed from the authenticated principal. Metadata is copied from the chunk and then permission fields are overwritten with trusted data. This prevents input content from setting its own tenant or source ownership.

Chunk IDs in this example are stable within a single <code>sourceId</code>. If the client resends the same request, the example creates a new source. A production application needs an idempotency key tied to the tenant and ingest operation to avoid creating duplicates when clients retry. When updating an existing document, you need a strategy to replace all chunks of the source, clean up leftover old chunks when content shrinks, and recover from partial writes. Upsert or delete-by-filter behavior depends on the adapter and backend.

### 3.3. Extracting Tenant from Authenticated Identity

This example assumes the application has Spring Security configured and the principal has a tenant field:

~~~java
public record AppPrincipal(
        String userId,
        String tenantId
) {
}
~~~

In a real system, the principal must be built from a verified token/session. Never let clients send a tenant ID in the request body and use it directly for ingest or search.

## 4. Building the Semantic Search API

Search needs to do two things: generate a vector for the question and find the nearest vectors. The application uses a metadata filter to restrict documents to the logged-in user's tenant.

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
            throw new IllegalArgumentException("Question must not be blank");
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

Place <code>SearchHit</code> in a separate file <code>SearchHit.java</code>. The example classes must be in a package accessible to both the controller and the service.

<code>SearchRequest</code> accepts the question, the number of results, and the filter expression. The filter is built from the principal's <code>tenantId</code>; never accept an arbitrary filter expression from the client. The adapter uses the configured <code>EmbeddingModel</code> to convert the question into a vector before searching if the adapter's search API operates on query text.

A metadata filter is only effective if the adapter supports and executes the filter properly. Verify with PGvector via integration tests that data from another tenant does not appear in results. For sensitive data, add access checks at the API and database layers according to your system's security model.

## 5. Connecting Both APIs

The controller wires the ingest and search services together. <code>AppPrincipal</code> is the principal provided by the application's security configuration.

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

In an actual security configuration, both endpoints must require authentication. If the principal has no tenant or the user is not permitted to ingest, the controller/service should reject the request with an appropriate error. You can add separate authorization rules for source management and search operations.

## 6. Testing with Vietnamese Documents

After starting PostgreSQL and running Spring Boot, send a sample document. Replace the placeholder token with a valid access token for your application:

~~~bash
curl -X POST http://localhost:8080/api/documents \
  -H "Authorization: Bearer ACCESS_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "title": "Embedding và tìm kiếm ngữ nghĩa",
    "content": "Embedding chuyển văn bản thành vector số để biểu diễn ý nghĩa. Những văn bản có nội dung gần nhau thường có vector gần nhau theo một hàm khoảng cách. VectorStore lưu vector cùng metadata và hỗ trợ tìm kiếm các đoạn phù hợp với câu hỏi. Trong hệ thống RAG, tài liệu thường được chia thành chunk trước khi tạo embedding để kết quả truy xuất có ngữ cảnh vừa đủ."
  }'
~~~

Example response:

~~~json
{
  "sourceId": "7f9d6c8e-3d9c-4c83-ae9d-8d8a1f4a2c10",
  "chunkCount": 1
}
~~~

The actual source ID and chunk count will differ depending on the content, tokenizer, and splitter configuration.

Add a second document to create a dataset with multiple topics:

~~~bash
curl -X POST http://localhost:8080/api/documents \
  -H "Authorization: Bearer ACCESS_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "title": "PGvector và chỉ mục vector",
    "content": "PGvector mở rộng PostgreSQL để lưu trữ vector và thực hiện phép tìm kiếm lân cận. Hệ thống có thể sử dụng chỉ mục HNSW hoặc IVFFlat để tăng tốc truy vấn gần đúng. Việc chọn chỉ mục phụ thuộc kích thước dữ liệu, độ trễ mục tiêu, bộ nhớ và yêu cầu recall. Metadata filter giúp giới hạn kết quả theo nguồn hoặc tenant."
  }'
~~~

Then ask a question by meaning rather than repeating exact text from the document:

~~~bash
curl --get http://localhost:8080/api/search \
  -H "Authorization: Bearer ACCESS_TOKEN" \
  --data-urlencode "q=Làm thế nào để tăng tốc tìm kiếm các vector trong PostgreSQL?" \
  --data-urlencode "topK=5"
~~~

The expected result is that the passage about PGvector and vector indexes ranks near the top. This is a test expectation, not a guaranteed fixed order: results depend on the embeddings model, chunking, data, and index configuration.

Try another question:

~~~bash
curl --get http://localhost:8080/api/search \
  -H "Authorization: Bearer ACCESS_TOKEN" \
  --data-urlencode "q=Vì sao cần chuyển nội dung thành biểu diễn số trước khi tìm kiếm?" \
  --data-urlencode "topK=5"
~~~

The passage explaining embeddings should appear in the results. If two tenants have separate data, sign in with two different principals and confirm each tenant only sees its own documents.

## 7. Evaluating Retrieval Quality

An API returning results does not mean the search engine is already useful. Create a Vietnamese question set and map each question to expected documents or chunks. A small dataset can start like this:

| Question | Expected Relevant Document | Test Goal |
|---|---|---|
| How do embeddings represent content? | Embedding and semantic search | Concept retrieval |
| Which index types does PGvector support? | PGvector and vector indexes | Technical term retrieval |
| What happens if chunks are too small? | Document on chunking | Causal relationship retrieval |
| Why filter by tenant? | Document on metadata and authorization | Access policy retrieval |
| When should recall@k be evaluated? | Retrieval evaluation document | Evaluation content retrieval |

For each question, record the set of relevant documents verified by a subject-matter expert. Then compute the metrics:

\[
Precision@k =
\frac{\text{number of relevant results in top-k}}{k}
\]

\[
Recall@k =
\frac{\text{number of relevant documents in top-k}}
{\text{total number of labeled relevant documents}}
\]

MRR (Mean Reciprocal Rank) measures the rank position of the first relevant result. If the correct result usually appears near the top, the reciprocal rank is higher. You should also evaluate cases where no matching document exists to verify whether the system returns an appropriate empty set.

When changing chunk size, overlap, embeddings model, distance metric, or topK, re-run the same question set. Compare recall@k, precision@k, MRR, and latency. Never pick a configuration solely because queries are faster if relevant results drop significantly.

## 8. Tuning Chunking for Vietnamese

Vietnamese documents can contain diacritics, headings, tables, lists, and paragraphs of widely varying lengths. Chunks that are too large pack multiple topics into one vector; chunks that are too small lose context and increase embedding API calls.

Start with the default splitter configuration, then try these strategies:

- Split by headings and paragraphs before applying token limits.
- Keep sentences or paragraphs together whenever possible.
- Retain source metadata and chunk position to display citations.
- Test different chunk sizes on the same question set.
- Only add overlap when evaluation results show chunk boundaries cause context loss.
- Inspect documents containing tables, source code, and lists because sentence-based splitting may not work well for them.

Do not assume space-separated word counts equal the embedding model's token count. Vietnamese word and token representations depend on the tokenizer. Use a compatible token splitter or measure actual token counts from the provider when possible.

## 9. Metadata, Authorization, and Document Lifecycle

Metadata makes vector results filterable and manageable. Besides tenant, source, and title, an application can store source type, effective date, document version, access labels, or processing status. Only store fields needed for search, authorization, traceability, and the UI.

Important rules:

1. Attach tenant from the authenticated principal.
2. Generate source ID and chunk ID on the server side.
3. Do not allow document metadata to overwrite security fields.
4. Build filters on the server side for every query.
5. Verify filters with multi-tenant integration tests.
6. When a document is replaced or revoked, delete or deactivate all associated chunks.
7. Track the embedding model and pipeline version to know when vectors must be regenerated.

When re-ingesting a document, avoid leaving stale chunks behind if the new content is shorter. A safer strategy is to write chunks into a new generation, verify chunk counts and metadata, and then switch the active generation. You can use source status and a manifest in the operational database to manage this process. Transaction details and partial-write recovery should be designed around the adapter's capabilities.

## 10. Testing and Error Handling

You should have at least three layers of testing.

**Unit tests** cover validation, metadata creation, source/chunk ID generation, topK clamping, and result mapping. These tests do not need to call a real embedding provider.

**Integration tests** cover PostgreSQL/PGvector and the Spring AI adapter. Verify schema creation, vector writes, search, metadata filtering, vector dimensions, and deletion. You can use Testcontainers with a PGvector image for a production-like environment. Use a fake embedding model or fixed-dimension vector fixtures so tests do not depend on the network; keep a separate test suite for the real provider.

**Evaluation tests** run the labeled question set and compute recall@k, precision@k, and MRR. Record the model, chunk config, topK, filter, and data version to compare across changes.

Error matrix to verify:

| Scenario | Symptom | Resolution |
|---|---|---|
| Missing API key | Provider rejects request | Check secret and startup configuration |
| Vector dimension mismatch | Backend reports dimension error | Align model, dimensions, and schema; regenerate vectors when changing models |
| PostgreSQL missing extension | Cannot create vector column/index | Install PGvector and run appropriate migration |
| Ingest produces no chunks | Response reports empty content or chunk count of 0 | Check content after normalization and splitter limits |
| Search returns no results | Empty list | Check ingest, tenant filter, topK, and committed data |
| Off-topic results | Low recall or MRR | Inspect chunks, source content, model, filter, and question set |
| Slow queries | Increased p95 | Measure query embedding, pool wait, index search, and post-processing |
| Partial write | Only some chunks stored | Use manifest, idempotency, and a reconciliation process |

Do not retry indefinitely on configuration errors such as dimension mismatch or missing extensions. Bounded retries are only appropriate for transient errors; data or configuration errors must be classified and handled explicitly.

## 11. Observing Performance and Cost

Create timers for the stages of source read, parse/chunk, embedding, vector write, query embedding, and vector search. For adapters that bundle embedding inside <code>VectorStore.add</code> or <code>similaritySearch</code>, verify span boundaries before interpreting metrics so you do not double-count durations.

Metrics to track:

- Number of documents, chunks, and bytes ingested.
- Tokens or number of texts sent to the embedding provider.
- Batch size, retries, errors, and embedding latency.
- Write duration, vector count, and time until indexes are query-ready.
- Query p50/p95/p99, topK, result count, and filters.
- Recall@k, precision@k, and MRR on the evaluation set.
- Embedding cost per document or per token if the provider supplies usage data.

Do not log full document contents, questions, API keys, or URLs containing tokens. Use source ID, trace ID, and bounded-cardinality tags for troubleshooting. When increasing batch size or concurrency, monitor throughput, latency, and throttling rates together.

## 12. Practice Completion Checklist

- [ ] PostgreSQL with PGvector is up and running.
- [ ] Spring AI BOM and starters match the same release train.
- [ ] Embedding API key is loaded from an environment variable or secret store.
- [ ] Vector dimensions in PGvector match the embeddings model.
- [ ] Ingest API validates title, content, and size limits.
- [ ] Content is chunked and preserves source metadata.
- [ ] Tenant metadata is attached from the server-side principal.
- [ ] Search API builds metadata filters on the server side.
- [ ] Two Vietnamese documents on different topics are ingested and queried.
- [ ] Tests confirm data isolation between two tenants.
- [ ] Evaluation question set has relevance labels and measures recall@k/precision@k/MRR.
- [ ] A plan is in place for idempotency, updates, and chunk deletion when documents change.
- [ ] Metrics exist for latency, throughput, retries, errors, and embedding cost.

After completing this practice, your application has a full end-to-end path from Vietnamese text to vectors and from questions to relevant document passages. The value of the tool lies not only in returning search results, but also in explaining the source of each chunk, scoping data by tenant, measuring performance, and evaluating quality with a labeled question set. When replacing the demo text input with a real file reader or connector, keep the same validation, metadata, and evaluation boundaries so the pipeline can scale safely.
