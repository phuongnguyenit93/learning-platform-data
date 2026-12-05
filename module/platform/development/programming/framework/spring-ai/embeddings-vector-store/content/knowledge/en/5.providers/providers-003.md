# Using Ollama to Generate Embeddings Locally

When building a semantic search application, sending all content to an external embedding API can increase costs, introduce network dependencies, and raise data residency requirements. Ollama lets you download and run embedding models on a developer machine or a team-managed server. Spring AI integrates with Ollama through `EmbeddingModel`, allowing your application to generate vectors from text and store them in `VectorStore` in the same way as with other providers.

In the `SPRING_AI_EMBEDDINGS_VECTOR_STORE` module, Ollama is a provider option for the embedding generation stage. Your application still needs to prepare documents, split chunks, manage metadata, store vectors, and evaluate retrieval quality. Running models locally gives you greater control over your environment and data, though quality, speed, and resource consumption depend on the specific model and hardware.

## 1. Where Does Ollama Fit in the Architecture?

Ollama is an AI model-serving runtime. Once you pull an embedding model, Ollama runs a local HTTP service where the application sends text and receives vectors. Spring AI provides an Ollama integration to call this service via `EmbeddingModel`.

A typical workflow consists of two stages:

1. **Data ingestion:** the application reads documents, normalizes content, splits them into chunks, attaches metadata, and sends the chunks through `EmbeddingModel`. The generated vectors are stored alongside the documents in `VectorStore`.
2. **Querying:** the application receives a question and sends it to the same `EmbeddingModel` to generate a query vector. `VectorStore` compares this vector against stored vectors and returns passages with suitable similarity scores.

```mermaid
flowchart TD
    A["Source documents"] --> B["Clean and chunk"]
    B --> C["Spring AI EmbeddingModel"]
    C <--> D["Ollama local service"]
    D <--> E["Pulled embedding model"]
    C --> F["VectorStore"]
    F --> G[("PGvector / vector database")]
    H["User question"] --> I["EmbeddingModel creates query vector"]
    I <--> D
    I --> J["VectorStore similarity search"]
    G --> J
    J --> K["Relevant chunks"]
```

Ollama only handles running the model and generating embeddings. It does not replace your document ingestion pipeline, chunk design, vector storage, metadata filtering, or retrieval quality evaluation. Those responsibilities remain part of your Spring AI application architecture.

## 2. Preparing the Ollama Environment

Install Ollama for your operating system on your development machine or model host. After installation, verify the CLI command:

```bash
ollama --version
```

Pull a dedicated embedding model. For example, start with `nomic-embed-text`:

```bash
ollama pull nomic-embed-text
```

Verify the model is available locally:

```bash
ollama list
```

Ollama typically exposes its HTTP API at `http://localhost:11434`. On machines with Ollama Desktop installed, the service may run automatically in the background. If you installed the CLI and the service is not yet running, start it with:

```bash
ollama serve
```

Run only one Ollama service instance on the endpoint used by your application. If the service is already active, do not start another process on the same port. For a shared server hosting multiple applications, configure Ollama to listen on an appropriate network address and restrict access via a firewall or private network.

Verify the endpoint before configuring Spring AI:

```bash
curl http://localhost:11434/api/tags
```

This endpoint returns the list of currently available Ollama models. If it cannot connect, check the service status, host address, port, and network rules before troubleshooting Spring code.

## 3. Choosing an Appropriate Embedding Model

Ollama offers several models capable of generating embeddings. Do not choose based solely on the name or vector dimensions; consider language support, domain fit, input length limits, retrieval quality, and required hardware resources.

| Model | Reference characteristics | When to consider |
|---|---|---|
| `nomic-embed-text` | Popular embedding model, vectors typically 768 dimensions | Experimenting with general document search and building prototypes |
| `mxbai-embed-large` | Larger embedding model, vectors typically 1,024 dimensions | When evaluating retrieval quality with a larger-scale model |
| `all-minilm` | Lightweight model, vectors typically 384 dimensions | Resource-constrained environments or quick experimentation |

These specs are reference figures for common configurations of each model tag; exact versions, variants, or runtime configurations may differ. Check the model card and actual metadata of the pulled model before creating your vector schema. The dimension configured in `VectorStore` must match the dimension returned by `EmbeddingModel`.

For Vietnamese data, evaluate Vietnamese representation and domain terminology separately. A model that works well for English does not necessarily deliver comparable results on Vietnamese documents, mixed-language content, or internal naming conventions. Prepare a representative query set and compare models using the same evaluation dataset.

Some models specify task prefixes—for instance, distinguishing document passages from search queries. If the model card requires such prefixes, apply the rule consistently at both ingestion and query time. Never add a prefix arbitrarily to only one side, as doing so skews the representation between document vectors and query vectors.

## 4. Adding Spring AI Ollama to Your Project

In the Spring AI 1.x line, you can add the Ollama starter in Maven:

```xml
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-starter-model-ollama</artifactId>
</dependency>
```

If storing vectors in PostgreSQL with PGvector, declare the corresponding starter and PostgreSQL JDBC driver as well:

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

Align Spring AI dependency versions using the BOM from a single release. Do not mix starters across different release lines, as package names, artifact IDs, and properties may change between releases.

With Gradle, the starter dependencies can be declared similarly:

```kotlin
dependencies {
    implementation("org.springframework.ai:spring-ai-starter-model-ollama")
    implementation("org.springframework.ai:spring-ai-starter-vector-store-pgvector")
    runtimeOnly("org.postgresql:postgresql")
}
```

The artifact names in the example follow Spring AI 1.x naming conventions. Use the Spring AI BOM and documentation matching the exact version your project targets.

## 5. Configuring the Connection and Embedding Model

Spring AI can auto-configure `OllamaApi` and `OllamaEmbeddingModel` when the starter is on the classpath. Set the service URL and model name in `application.yml`:

```yaml
spring:
  ai:
    ollama:
      base-url: http://localhost:11434
      embedding:
        options:
          model: nomic-embed-text
```

`base-url` is the HTTP address of the Ollama service. `embedding.options.model` specifies the model downloaded via `ollama pull`. If Ollama runs in Docker Compose or on another host, `localhost` may not resolve to the Ollama service; use a hostname or address reachable by the container or application.

Example configuration when the Spring application runs in Docker Compose alongside the Ollama service:

```yaml
spring:
  ai:
    ollama:
      base-url: http://ollama:11434
      embedding:
        options:
          model: nomic-embed-text
```

Here `ollama` must be a service name or hostname resolvable within the Compose network. If the application runs directly on the host machine while Ollama runs in a container with published ports, the address can be `http://localhost:11434`.

Once auto-configuration completes, inject `EmbeddingModel` into your service:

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

The `embed` method returns a `float[]` vector. Your application usually does not need to call Ollama's HTTP endpoints manually, since Spring AI handles request translation, response parsing, and mapping to the `EmbeddingModel` abstraction.

If the application defines multiple `EmbeddingModel` beans, give them explicit bean names and use `@Qualifier` at injection points to avoid injecting the wrong model. When declaring `OllamaEmbeddingModel` manually, consult the constructor and options for your exact Spring AI version; for a single default Ollama model, property-based auto-configuration is simpler.

## 6. Testing Embedding Generation Before Connecting VectorStore

Before wiring the model into your ingestion pipeline, verify connectivity and vector dimensions using a short sentence:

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
                "Guide to configuring a PostgreSQL connection in a Spring application.");

        assertNotNull(vector);
        assertTrue(vector.length > 0);
    }
}
```

This is a smoke test that requires the Ollama service to be running with the model already pulled. The test only confirms the application can produce a vector; it does not evaluate semantic search quality. In CI, you can isolate this test into an integration test group and run it only on runners equipped with Ollama and the required model.

For a quick check outside Spring, Ollama exposes an embedding API directly. For example:

```bash
curl http://localhost:11434/api/embed \
  -H "Content-Type: application/json" \
  -d '{
    "model": "nomic-embed-text",
    "input": "Guide to configuring a PostgreSQL connection in a Spring application."
  }'
```

The response from the embedding endpoint contains the vector for the input text. This provides a Spring-independent check of the runtime and model; in actual application code, invoke via `EmbeddingModel` to stay decoupled through Spring AI's abstraction.

## 7. Combining Ollama EmbeddingModel with PGvector

Ollama generates embeddings, while PGvector handles vector storage and search. The two components have distinct responsibilities and connect through `VectorStore`.

Example configuring PGvector with an auto-configured Spring AI embedding model:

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

This example assumes `nomic-embed-text` is configured with 768-dimensional output and that the PGvector integration for your Spring AI version is declared. If you pick a model with a different dimension count, adjust `dimensions` to match. In environments using schema migrations, also configure the table name, index settings, and schema initialization options according to your version's API.

The application also needs PostgreSQL connection properties, for example:

```yaml
spring:
  datasource:
    url: jdbc:postgresql://localhost:5432/app
    username: ${POSTGRES_USER:app}
    password: ${POSTGRES_PASSWORD}
```

The database must have the PGvector extension enabled. With an appropriately privileged account, you can create the extension via a migration:

```sql
CREATE EXTENSION IF NOT EXISTS vector;
```

In production, manage the extension and schema via migrations and grant only the minimum required privileges to the application database account.

A service can add documents and search via `VectorStore`:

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
                "To configure PostgreSQL, declare the JDBC URL, username, and password in application.yml.",
                java.util.Map.of(
                        "source", "database-guide",
                        "language", "en",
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

When `vectorStore.add` is called, the vector store uses its configured embedding model to generate document vectors. When `similaritySearch` is called, the same model generates the query vector. This keeps the embedding space consistent between ingestion and search.

In a real application, pass documents through a `DocumentReader`, text splitter, or appropriate ingestion pipeline before adding them to the store. The example above uses a short single `Document` to illustrate the integration flow rather than replacing chunking and metadata workflows for large repositories.

## 8. Running Ollama Alongside the Application with Docker Compose

In team development, Docker Compose helps declare required services and establish stable hostnames on a shared network. A minimal setup might look like this:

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

After starting the Ollama service, pull the model into its volume:

```bash
docker compose up -d ollama postgres
docker compose exec ollama ollama pull nomic-embed-text
```

A Spring application running on the same Compose network uses `http://ollama:11434` as `base-url`. If Spring Boot runs directly on the host machine, use the published port, typically `http://localhost:11434`.

This is a minimal development configuration. For shared or production environments, manage passwords via secrets, restrict network exposure, pin image tags instead of using `latest`, allocate CPU/GPU resources, and configure persistent volumes. The default Ollama image does not pre-bundle models; you must pull the required model before the application sends requests.

## 9. Performance and Resource Optimization

Running embeddings locally eliminates per-request API fees from external providers, but processing is not free. The host must allocate RAM, CPU, or GPU resources for the model; larger models can take significant time to load into memory and compute vectors. Benchmark on your target deployment hardware.

Practical optimization techniques:

- **Choose models for required quality:** test multiple candidates on the same query set and pick one whose quality justifies its resource footprint.
- **Cap input lengths:** split documents into chunks within the model's context limit, avoiding oversized inputs that lose important detail.
- **Batch ingestion sensibly:** group multiple passages in a single pass when supported by the provider and configuration, while capping batch sizes to avoid out-of-memory errors.
- **Reuse embeddings:** cache or persist embeddings by content version and model; only regenerate when the document or embedding settings change.
- **Account for model load times:** the first request can be slow while Ollama loads the model into memory. Measure cold starts separately from steady-state requests.
- **Provision adequate resources:** monitor RAM, VRAM, CPU, processing time, and concurrent requests; cap concurrency when hardware cannot keep up.
- **Keep model and schema synchronized:** when changing models or dimensions, plan to regenerate vectors and test retrieval before cutting over traffic.

Do not extrapolate development machine latency directly to production. Results depend on CPU/GPU specs, memory, model size, batch size, text length, and request concurrency.

## 10. Privacy and Limitations of Local Environments

When Ollama runs on the same machine or inside an organization-managed network, text for embedding can be processed internally without calling public embedding APIs. This is beneficial for sensitive documents or data subject to processing-location controls. However, trace the actual data path: the application may run in a separate container, the Ollama endpoint might be network-exposed, logs may capture query contents, and volumes store persisted data.

Key areas to govern:

- Allow only authorized applications to reach the Ollama endpoint.
- Never expose the Ollama port directly to the public Internet.
- Secure PostgreSQL, model volumes, and document/vector volumes.
- Avoid logging sensitive content or full request payloads without a clear justification.
- Update Ollama and models through a version-controlled process.
- Review each model's license and usage terms before adopting it in organizational or commercial environments.

Running locally does not automatically guarantee full system security compliance. Access control, encryption, backups, retention, and tenant isolation must still be designed at the application and infrastructure layers.

## 11. Troubleshooting Common Issues

| Symptom | Possible cause | Troubleshooting steps |
|---|---|---|
| Connection to `localhost:11434` fails | Ollama service not running or app runs inside a separate container | Check `ollama list`, the `/api/tags` endpoint, and the hostname from the Spring runtime |
| Model not found | Model not pulled yet or wrong model name in config | Run `ollama pull` and compare `ollama list` against `embedding.options.model` |
| Spring fails to create `EmbeddingModel` | Missing starter, excluded auto-configuration, or wrong property prefix | Verify dependencies, BOM version, and `spring.ai.ollama` properties |
| Vector dimension mismatch writing to PGvector | Schema dimension differs from model output dimension | Check the model tag, `dimensions` setting, and current table schema |
| Irrelevant search results | Model ill-suited for language, poor chunking, or inconsistent query preprocessing | Inspect chunks, preprocessing, metadata, and the retrieval evaluation set |
| First request is slow | Model needs to be loaded into RAM/VRAM or resources are contended | Measure cold start, allocate more resources, and review model keep-alive settings |
| Out of RAM/VRAM | Model too large or concurrency too high | Switch to a smaller model, reduce concurrency, or move to larger hardware |

When switching Ollama models, do not merely edit the model name in `application.yml`. Confirm the new dimensions, re-embed stored documents, inspect indexes, and re-evaluate retrieval quality. Vectors generated by two different models cannot automatically share the same search space.

## 12. Recommended Implementation Workflow

1. Install Ollama and verify the HTTP service is reachable from the application environment.
2. Choose and download a dedicated embedding model with `ollama pull`.
3. Add the Spring AI Ollama starter and align versions via the BOM.
4. Configure `spring.ai.ollama.base-url` and `spring.ai.ollama.embedding.options.model`.
5. Inject `EmbeddingModel` and run a smoke test to confirm vector generation.
6. Wire `EmbeddingModel` into `VectorStore` with matching dimensions and schema.
7. Ingest chunked documents with metadata and test queries on representative data.
8. Measure retrieval quality, latency, resource utilization, and verify access controls before production rollout.

Ollama lets Spring AI generate embeddings locally through a provider manageable alongside your application infrastructure. To use it effectively, choose the right model, keep endpoints and dimensions consistent, use the same `EmbeddingModel` for ingestion and querying, and evaluate quality on real data. Combining Ollama with a `VectorStore` like PGvector enables an internal semantic search pipeline while retaining the flexibility to switch providers as needed.
