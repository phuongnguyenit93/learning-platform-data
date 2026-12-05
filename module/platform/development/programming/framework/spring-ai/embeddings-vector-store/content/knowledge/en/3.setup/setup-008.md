# Run a Minimal Document Ingestion and Search Smoke Test

This hands-on exercise builds a small Spring AI application to verify the end-to-end flow of **adding documents to a vector store and retrieving them with a semantic query**. The application uses `EmbeddingModel` to convert text into vectors, `VectorStore` as the storage and search interface, and PGvector to store vectors in PostgreSQL.

Once completed, you can send an HTTP request to load two sample policy snippets, then send a query phrased differently from the original text to verify semantic search. This is the minimal smoke test for the `SPRING_AI_EMBEDDINGS_VECTOR_STORE` module; PDF reading, chunking large documents, access control, and retrieval evaluation will be added after the basic pipeline works.

## 1. Execution Flow

```mermaid
flowchart TD
    A[POST /api/knowledge/sample] --> B[Create Document instances and metadata]
    B --> C[VectorStore.add]
    C --> D[EmbeddingModel generates vectors]
    D --> E[(PostgreSQL + PGvector)]
    F[GET /api/knowledge/search?q=...] --> G[VectorStore.similaritySearch]
    G --> H[EmbeddingModel generates query vector]
    H --> I[PGvector finds nearest vectors]
    E --> I
    I --> J[Matching Document list]
```

Two points to keep in mind when running the test:

- The application calls `vectorStore.add(...)` and `vectorStore.similaritySearch(...)`. When the adapter is configured with an embedding model, the vector store automatically invokes the model to compute vectors for documents and queries.
- `similaritySearch` returns matching document segments. It does not generate an answer with a chat model yet; generating an answer from retrieved segments belongs to the RAG step.

## 2. Prepare PostgreSQL with PGvector

You can run PostgreSQL with the PGvector extension using Docker Compose. Create `compose.yaml` in your project directory:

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

Start the database:

```powershell
docker compose up -d
docker compose ps
```

The `pgvector/pgvector` image bundles the PGvector extension. Spring AI can initialize the extension, table, and index when `initialize-schema` is enabled. The database user needs sufficient privileges for initial setup. If your organization manages extensions separately, a database administrator can create the extension beforehand:

```sql
CREATE EXTENSION IF NOT EXISTS vector;
```

Check that PostgreSQL is ready before running the application. If port `5432` is already used by another program, change the host port in Compose and update the JDBC URL accordingly.

## 3. Add Spring AI Dependencies

The example below uses Maven. Set the Spring AI BOM version compatible with the Spring Boot version used in your project; all Spring AI dependencies should share the same BOM version.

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

If your project uses Gradle, add the same artifacts `spring-ai-starter-model-openai`, `spring-ai-starter-vector-store-pgvector`, and `spring-boot-starter-web`, and import the Spring AI BOM in Gradle dependency management. Starter names and settings can vary across version lines; check the documentation for the exact version pinned in your project.

## 4. Configure the Embedding Model and PGvector

Create or update `src/main/resources/application.yml`:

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

Key settings explained:

| Setting | Meaning |
|---|---|
| `spring.ai.openai.api-key` | API key for calling the embedding service; read from the `OPENAI_API_KEY` environment variable. |
| `embedding.options.model` | Embedding generation model. This example uses `text-embedding-3-small`. |
| `datasource.url` | Address of the PostgreSQL instance running in Compose. |
| `initialize-schema` | Allows the adapter to initialize the required schema during development. |
| `dimensions` | Number of vector dimensions stored in the PGvector column. For the example model, configure 1536 dimensions. |
| `distance-type` | Distance metric used to rank vectors; this example uses cosine distance. |
| `index-type` | Approximate nearest neighbor index type; this example uses HNSW. |

The dimension count must match the embedding model and vector store configuration. If you switch models or customize output dimensions, verify the configuration again and plan to regenerate stored vectors. HNSW can speed up searches on large datasets but consumes resources to build and maintain the index; for a small test dataset, the first goal is simply verifying the flow works.

Do not write real API keys into config files or Git. In PowerShell, set environment variables for the current terminal session:

```powershell
$env:OPENAI_API_KEY = "your-api-key"
$env:DB_PASSWORD = "local-dev-password"
```

Each ingestion or search call can invoke the embedding service and incur usage billed by the provider/model. Keep test data small and monitor quotas while practicing.

When running in shared or production environments, use a secret manager and a least-privilege database account. `initialize-schema: true` is suitable for development; production environments should manage schemas and indexes through controlled migration processes.

## 5. Create Document Ingestion and Search Endpoints

Create `KnowledgeController.java` inside your Spring Boot application's component-scan package:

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
                "Customers may request a refund within 30 days of purchase. "
                    + "The request requires a valid order ID.",
                Map.of(
                    "source", "refund-policy",
                    "category", "policy",
                    "tenantId", "demo"
                )
            ),
            new Document(
                "Products still under warranty can be sent to a service center for inspection "
                    + "and repair under warranty terms.",
                Map.of(
                    "source", "warranty-guide",
                    "category", "support",
                    "tenantId", "demo"
                )
            )
        );

        vectorStore.add(documents);
        return Map.of("message", "Sent 2 documents to the vector store.");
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

Replace `com.example.demo` with your application's actual package. Spring Boot must scan the package containing the controller. At startup, the starters provide `EmbeddingModel` and the PGvector `VectorStore` based on your configuration; Spring injects `VectorStore` into the controller.

The `POST /sample` endpoint creates two `Document` instances. Each document contains text content and metadata identifying its source, content category, and tenant. Calling `vectorStore.add(documents)` sends the text to the embedding model, and the adapter stores the text, vector, and metadata in PGvector.

The `GET /search` endpoint receives a query, builds a `SearchRequest` limited to five results, and calls `similaritySearch`. The adapter embeds the query, finds the nearest vectors, and returns the matching `Document` entries with their text and metadata. The example intentionally omits `similarityThreshold` so results are easy to observe on the first run; later you can experiment with a threshold suited to your model and dataset.

## 6. Start the Application and Send Test Requests

Keep PostgreSQL running, then open a terminal in the project directory and start Spring Boot. With the Maven Wrapper on Windows:

```powershell
.\mvnw.cmd spring-boot:run
```

With the Gradle Wrapper:

```powershell
.\gradlew.bat bootRun
```

Once the application starts cleanly and connects to PostgreSQL, send a request to add documents. In PowerShell:

```powershell
Invoke-RestMethod -Method Post -Uri "http://localhost:8080/api/knowledge/sample"
```

Expected response:

```json
{
  "message": "Sent 2 documents to the vector store."
}
```

Next, search using a question that does not reuse the exact wording of the documents:

```powershell
Invoke-RestMethod -Uri "http://localhost:8080/api/knowledge/search?q=How do I get my money back after a purchase?"
```

The expected result places the `refund-policy` document first or near the top, since its content covers refund eligibility. The JSON shape will look similar to:

```json
[
  {
    "text": "Customers may request a refund within 30 days of purchase. The request requires a valid order ID.",
    "metadata": {
      "source": "refund-policy",
      "category": "policy",
      "tenantId": "demo"
    }
  }
]
```

Actual ordering and result count depend on the embedding model, adapter, index, and existing data in the database. This is an example of the output you can expect, not a fixed output for every run.

**Note:** each call to `POST /sample` inserts the sample records again. Call it only once for the initial run, or clear test data before reloading. A production application needs stable IDs for documents/chunks and must handle updates and deletions to avoid duplicate or stale results.

## 7. Try Filtering by Metadata

Once search results appear, you can narrow the scope using metadata. For example, replace the `SearchRequest` creation in the search endpoint with:

```java
SearchRequest request = SearchRequest.builder()
    .query(query)
    .topK(5)
    .filterExpression("tenantId == 'demo' && category == 'policy'")
    .build();
```

The filter only returns documents where `tenantId` is `demo` and `category` is `policy`. Filtered keys must exist in metadata and be supported by the adapter. Filter syntax can differ across vector stores; verify the PGvector adapter's capabilities for your Spring AI version.

In a multi-tenant application, the tenant must come from the authenticated server-side identity. Never let the client freely specify which tenant's data to query. Authorization conditions must be enforced on every query, even if the client omits or tampers with filter parameters.

## 8. Scale from Sample Snippets to Real Documents

The example above treats each `Document` as a short snippet to focus on verifying the integration. For PDFs, DOCX files, or long texts, add reading, normalization, and splitting steps before calling `add`.

Example illustrating `TokenTextSplitter` on an existing `Document`:

```java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.transformer.splitter.TokenTextSplitter;

TokenTextSplitter splitter = new TokenTextSplitter();
List<Document> chunks = splitter.apply(List.of(sourceDocument));
vectorStore.add(chunks);
```

When expanding the pipeline, verify whether metadata is preserved on every chunk. Each chunk should carry provenance info such as `sourceId`, `page`, `section`, or `chunkIndex` so results can be traced back. Chunk size and overlap should be tuned to document type, model limits, and measured retrieval quality.

Once ingesting real documents, track source versions and build a synchronization process: when a document changes, update the affected chunks; when a document is retired, delete all chunks from that source. Never let an outdated document continue appearing in results simply because its vectors remain in the database.

## 9. Common Troubleshooting Checks

| Symptom | Common Cause | How to Fix |
|---|---|---|
| Application cannot connect to database | Container not ready, wrong port, or wrong credentials | Run `docker compose ps`, check container logs, and verify JDBC URL, username, and password. |
| Cannot create extension or table | Database role lacks privileges or schema not initialized | Create the `vector` extension with an authorized account; check `initialize-schema` and schema privileges. |
| Cannot generate embeddings | Missing `OPENAI_API_KEY`, invalid key, or service rejected request | Check environment variables, model permissions, quota, and provider error logs. |
| Vector dimension mismatch error | `dimensions` does not match the model or existing schema | Compare model dimensions against PGvector config; recreate schema/vectors when changing embedding spaces. |
| Search returns no results | Ingestion endpoint not called yet, overly strict filter, or pointing to another database | Call `POST /sample`, check datasource, and test querying without a filter. |
| Results contain duplicate records | Sample ingestion endpoint was called multiple times | Clean up test data or use stable IDs and a controlled update workflow. |
| Irrelevant results returned | Too little sample content, ambiguous query, or unsuitable model | Try a more specific query, add representative data, and evaluate quality on real queries. |

When investigating errors, verify step by step that the database is running, the application connects, the ingestion endpoint succeeds, embeddings are generated, and only then test search queries. This order isolates failures cleanly at each pipeline boundary.

## 10. Outcomes to Verify

After this exercise, you should be able to explain:

1. Which `Document` content and metadata are stored in the vector store.
2. How `VectorStore.add(...)` coordinates with `EmbeddingModel` to compute and store vectors.
3. How `similaritySearch(...)` turns a query into a vector and retrieves the closest chunks.
4. Why PGvector needs matching dimensions and distance metric to compare vectors.
5. How metadata filters narrow results and why tenant constraints must be enforced server-side.

Once both the ingestion and search endpoints work, you have verified the fundamental path from text to embedding, from embedding to PGvector, and from a question to relevant document chunks. This forms the foundation for adding document readers, chunking for large documents, retrieval quality evaluation, and cost optimization in your Spring AI application.
