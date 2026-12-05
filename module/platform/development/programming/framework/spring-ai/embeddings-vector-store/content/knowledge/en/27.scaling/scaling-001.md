# Organizing the Service Layer to Decouple Business Logic from Models and Data Stores

A Spring AI application often starts by injecting `EmbeddingModel` and `VectorStore` directly into a service or controller. This approach is convenient for prototyping, but as business logic grows, the same service may end up having to know about the embedding provider, how vectors are generated, collection names, metadata filters, retry logic, model-switching rules, and database details.

When changing the embedding provider or vector database, infrastructure decisions leak across multiple layers. Testing business logic also becomes difficult because real models and data stores must be stood up. A better approach is to place an application service layer in the middle, describe business capabilities using ports, and implement those ports with adapters backed by Spring AI and specific backends.

The goal is to keep business workflows—such as document indexing, knowledge search, source versioning, and data deletion—independent of OpenAI, Ollama, PGvector, Qdrant, or Milvus. Spring AI remains an important integration tool at the adapter layer; it does not need to become the language of the entire domain.

## 1. Problems when services depend directly on providers and vector stores

A simple service might look like this:

~~~java
@Service
public class KnowledgeService {

    private final EmbeddingModel embeddingModel;
    private final VectorStore vectorStore;

    public KnowledgeService(
            EmbeddingModel embeddingModel,
            VectorStore vectorStore) {
        this.embeddingModel = embeddingModel;
        this.vectorStore = vectorStore;
    }

    public void index(String text) {
        float[] vector = embeddingModel.embed(text);
        Document document = new Document(text);
        vectorStore.add(List.of(document));
    }

    public List<Document> search(String query) {
        return vectorStore.similaritySearch(query);
    }
}
~~~

The example above also has an inconsistency: the `index` method computes a vector itself and then calls `add`, whereas `VectorStore.add` usually generates embeddings using the model configured inside the store. The freshly computed vector may not even be used. If you want to write precomputed vectors, you need an `upsert` API with `EmbeddedDocument` on stores that support this operation, or you should let `VectorStore` fully own the embedding step.

As application logic evolves, the service often starts accumulating decisions such as:

- Choosing a model by tenant or document type.
- Validating dimensions and embedding profiles.
- Selecting a collection or namespace.
- Building metadata filters and tenant scopes.
- Batching, retrying, and handling rate limits.
- Deleting old chunks before writing new chunks.
- Measuring provider latency and cost.
- Handling API differences across vector databases.

This is a sign that the service is carrying both business logic and infrastructure integration. When switching providers or databases, many parts of the business logic risk needing changes as well.

## 2. Separating responsibilities across layers

A suitable structure is Ports and Adapters (Hexagonal Architecture), combining application services and a domain model.

~~~mermaid
flowchart TB
    subgraph IN["Inbound adapters"]
        HTTP["REST Controller"]
        JOB["Queue / Batch Worker"]
    end

    subgraph APP["Application layer"]
        UC1["IndexKnowledgeSource"]
        UC2["SearchKnowledge"]
        UC3["DeleteKnowledgeSource"]
        PORTS["Outbound ports"]
    end

    subgraph DOMAIN["Domain"]
        RULES["Chunk identity / version / policy"]
        MODEL["KnowledgeSource / Chunk / SearchScope"]
    end

    subgraph OUT["Infrastructure adapters"]
        EMB["Spring AI EmbeddingModel adapter"]
        VS["Spring AI VectorStore adapter"]
        STORE["PGvector / Qdrant / Milvus"]
        PROVIDER["OpenAI / Ollama / other provider"]
    end

    HTTP --> UC1
    HTTP --> UC2
    JOB --> UC1
    JOB --> UC3
    UC1 --> DOMAIN
    UC2 --> DOMAIN
    UC3 --> DOMAIN
    UC1 --> PORTS
    UC2 --> PORTS
    UC3 --> PORTS
    PORTS --> EMB
    PORTS --> VS
    EMB --> PROVIDER
    VS --> STORE
~~~

Each layer has a specific responsibility:

| Layer | Responsibility | Example |
|---|---|---|
| Inbound adapter | Translates HTTP, messages, or batch commands into use case calls | REST controller, queue listener |
| Application service | Orchestrates a use case and applies appropriate transactions/workflows | IndexKnowledgeSource, SearchKnowledge |
| Domain | Expresses business rules and infrastructure-independent concepts | Chunk identity, source version, access scope |
| Outbound port | Defines capabilities that the use case needs from the outside | EmbeddingPort, VectorSearchPort |
| Infrastructure adapter | Translates a port into technology-specific calls | SpringAiEmbeddingAdapter, QdrantVectorAdapter |
| Configuration | Wires implementations, models, and stores into a runnable application | Spring @Configuration, properties, qualifiers |

Dependencies point inward toward application/domain. Adapters depend on the abstractions they implement. The domain does not import Spring AI packages, provider SDKs, or database clients.

## 3. Start from use cases, not from the database

A use case represents an outcome the product needs to achieve. For example:

- Indexing an approved document.
- Searching knowledge chunks within the scope permitted for a user.
- Deleting all chunks belonging to a source version.
- Re-indexing a source when the embedding profile changes.

These use cases do not need to know which collection stores the data. They need capabilities such as generating embeddings, writing vectors, searching, checking permissions, and managing source state.

A use case can be modeled using commands and results:

~~~java
public record IndexKnowledgeCommand(
    String tenantId,
    String sourceId,
    String sourceVersion,
    String content
) {}

public record IndexKnowledgeResult(
    String sourceId,
    int indexedChunks,
    String embeddingProfile
) {}
~~~

In a real-world application, `tenantId` must be obtained from an authenticated principal or a trusted context. If the command arrives from a queue, the worker must verify the message origin and permissions before processing.

## 4. Designing a domain model independent of Spring AI

The domain model should preserve concepts that are meaningful to the business. For example, a chunk is created from a document source and has an explicit version:

~~~java
import java.util.Map;

public record KnowledgeChunk(
    String id,
    String tenantId,
    String sourceId,
    String sourceVersion,
    int ordinal,
    String content,
    String contentHash,
    Map<String, Object> attributes
) {}
~~~

An embedding can also be modeled with an internal type, tied to the profile that generated it:

~~~java
public record EmbeddingProfile(
    String id,
    String model,
    String modelVersion,
    int dimensions,
    String inputMode
) {}

public record EmbeddingVector(
    float[] values,
    EmbeddingProfile profile
) {
    public EmbeddingVector {
        if (values == null || values.length == 0) {
            throw new IllegalArgumentException("Embedding must not be empty");
        }
        values = values.clone();
        if (profile == null || values.length != profile.dimensions()) {
            throw new IllegalArgumentException("Embedding profile mismatch");
        }
    }

    @Override
    public float[] values() {
        return values.clone();
    }
}
~~~

This is an illustrative model. For systems requiring stricter immutability, use a vector type with defensive copies for both input and output, while also validating against `NaN` or `infinity` values.

`EmbeddingProfile` is not just a model name. Two models with the same dimensions can still produce different vector spaces. When writing vectors, you must record the model, version, dimensions, input mode, and any configuration affecting the embedding. Never mix vectors from two embedding spaces simply because their dimensions match.

The domain should not know about `org.springframework.ai.document.Document`. Adapters convert `KnowledgeChunk` into `Document` and convert search results back into internal types.

## 5. Defining outbound ports

A port only describes what the application service needs. Do not put `QdrantClient`, `PgVectorStore`, `EmbeddingModel`, or provider SDKs in port signatures.

Example ports:

~~~java
import java.util.List;

public interface TextEmbeddingPort {
    EmbeddingVector embedDocument(String text, EmbeddingProfile profile);

    EmbeddingVector embedQuery(String query, EmbeddingProfile profile);
}

public interface VectorIndexPort {
    void upsert(KnowledgeChunk chunk, EmbeddingVector embedding);

    List<KnowledgeSearchHit> search(
        EmbeddingVector queryEmbedding,
        SearchScope scope,
        int topK
    );

    void deleteBySource(
        String tenantId,
        String sourceId,
        String sourceVersion
    );
}

public interface ChunkingPort {
    List<KnowledgeChunk> split(
        String tenantId,
        String sourceId,
        String sourceVersion,
        String content
    );
}
~~~

Accompanying internal types:

~~~java
import java.util.Map;

public record SearchScope(
    String tenantId,
    Map<String, Object> filters
) {}

public record KnowledgeSearchHit(
    String chunkId,
    String sourceId,
    String content,
    double score,
    Map<String, Object> attributes
) {}
~~~

You do not need to create a port for every class. Only introduce abstractions at boundaries that are likely to change, require independent testing, or genuinely have multiple implementations. An interface that merely wraps a single class without creating a meaningful boundary makes code longer without increasing flexibility.

## 6. Decoupling the embedding model from business logic

Spring AI provides `EmbeddingModel` with operations such as `embed(String)`, `embed(Document)`, `embed(List<String>)`, and `embedForResponse(...)`. This interface creates a portable boundary between the application and embedding providers.

An adapter implementing `TextEmbeddingPort` can inject a specific `EmbeddingModel`:

~~~java
import org.springframework.ai.embedding.EmbeddingModel;

public class SpringAiTextEmbeddingAdapter implements TextEmbeddingPort {

    private final EmbeddingModel embeddingModel;
    private final EmbeddingProfile configuredProfile;

    public SpringAiTextEmbeddingAdapter(
            EmbeddingModel embeddingModel,
            EmbeddingProfile configuredProfile) {
        this.embeddingModel = embeddingModel;
        this.configuredProfile = configuredProfile;
    }

    @Override
    public EmbeddingVector embedDocument(
            String text,
            EmbeddingProfile profile) {
        assertProfile(profile);
        return new EmbeddingVector(
            embeddingModel.embed(text),
            configuredProfile
        );
    }

    @Override
    public EmbeddingVector embedQuery(
            String query,
            EmbeddingProfile profile) {
        assertProfile(profile);
        return new EmbeddingVector(
            embeddingModel.embed(query),
            configuredProfile
        );
    }

    private void assertProfile(EmbeddingProfile requested) {
        if (!configuredProfile.id().equals(requested.id())) {
            throw new IllegalArgumentException(
                "Embedding profile is not configured in this adapter");
        }
    }
}
~~~

This example assumes an adapter is configured for a single profile. If the application supports multiple profiles, you can use a registry mapping a profile ID to a configured adapter/model. Do not accept arbitrary bean names or model names from clients to instantiate new provider connections per request.

Qualifiers can be used when the Spring context contains multiple `EmbeddingModel` beans:

~~~java
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class EmbeddingConfiguration {

    @Bean
    @Qualifier("knowledgeEmbeddingModel")
    TextEmbeddingPort knowledgeEmbeddingPort(
            @Qualifier("knowledgeModel") EmbeddingModel model) {
        return new SpringAiTextEmbeddingAdapter(
            model,
            new EmbeddingProfile(
                "knowledge-v1",
                "configured-provider-model",
                "version-1",
                1536,
                "document-and-query"
            )
        );
    }
}
~~~

The model name, dimensions, and version in the example must come from verified environment configuration. Do not hard-code illustrative values as production configuration.

## 7. Decoupling the vector database from business logic

`VectorIndexPort` represents the required business operations: writing or replacing chunks, searching by vector, and deleting by source. The adapter translates them into Spring AI APIs or native database clients.

An adapter using `VectorStore` might look like this:

~~~java
import java.util.List;
import java.util.Map;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.VectorStore;

public class SpringAiVectorIndexAdapter {

    private final VectorStore vectorStore;

    public SpringAiVectorIndexAdapter(VectorStore vectorStore) {
        this.vectorStore = vectorStore;
    }

    public void upsert(KnowledgeChunk chunk, EmbeddingVector embedding) {
        Map<String, Object> metadata = new java.util.HashMap<>(
            chunk.attributes()
        );
        metadata.put("tenant_id", chunk.tenantId());
        metadata.put("source_id", chunk.sourceId());
        metadata.put("source_version", chunk.sourceVersion());
        metadata.put("chunk_ordinal", chunk.ordinal());
        metadata.put("content_hash", chunk.contentHash());
        metadata.put("embedding_profile", embedding.profile().id());

        Document document = new Document(
            chunk.id(),
            chunk.content(),
            metadata
        );

        vectorStore.upsert(List.of(
            new org.springframework.ai.vectorstore.EmbeddedDocument(
                document,
                embedding.values()
            )
        ));
    }

    // Example only illustrates the write method. A complete adapter also implements
    // search and deleteBySource according to the backend's capabilities.
}
~~~

This is an illustrative adapter for a `VectorStore` that supports `upsert` with `EmbeddedDocument`. Not every `VectorStore` implementation supports `upsert` or searching with a query embedding. You must check the capabilities of the store in use. If the backend does not support them, the adapter can use native APIs or switch to a store-managed embedding strategy.

The example focuses only on mapping the `upsert` operation. In a complete application, register the adapter at the composition root via `@Bean` or component scanning, and implement `search` and `deleteBySource` according to the `VectorIndexPort` contract.

Adapters should not silently ignore the embedding profile. If an index already contains vectors from profile A and a use case sends profile B, the adapter must reject it or route it to the corresponding index.

## 8. Two ways to split embedding responsibilities

Spring AI `VectorStore` can invoke `EmbeddingModel` automatically when adding a `Document`. This creates two valid ways to organize embedding, though you should clearly pick one approach per flow.

| Approach | Who generates the embedding? | Write API | When appropriate |
|---|---|---|---|
| Store-managed embedding | VectorStore uses its internally configured EmbeddingModel | VectorStore.add(documents) | Wanting simple configuration and a single fixed profile |
| Application-managed embedding | Application calls TextEmbeddingPort | VectorStore.upsert(EmbeddedDocument) or native API | Needing profile management, batching, embedding caching, or an independent pipeline |

### 8.1. Store-managed embedding

The use case simply sends documents through `VectorIndexPort`. The adapter converts them to `Document` and calls `VectorStore.add`. `VectorStore` uses the `EmbeddingModel` it is configured with.

Advantages of store-managed embedding:

- Fewer integration steps.
- The store manages embedding generation during writes.
- Reduces the risk of the application generating vectors and then asking the store to generate them again.

Limitations of store-managed embedding:

- `EmbeddingModel` is coupled to the store configuration.
- Changing the model may entail changing store and index configuration.
- Hard to manage multiple embedding profiles in the same flow if the adapter does not support routing.

### 8.2. Application-managed embedding

The application calls `TextEmbeddingPort`, receives an `EmbeddingVector`, and sends the document/vector to `VectorIndexPort`. The adapter can use `EmbeddedDocument` and `VectorStore.upsert` if the backend supports it.

Advantages of application-managed embedding:

- The application controls profiles and provenance.
- Enables caching, batching, or precomputing embeddings before writing.
- Separates the embedding provider and the vector database more cleanly.

Limitations of application-managed embedding:

- The application must ensure compatible dimensions and vector spaces.
- Not all `VectorStore` implementations support `upsert` or querying by vector.
- Must properly ensure query embeddings share the same profile as document embeddings.

Do not call `embed()` and then call `add()` if the store will embed again. Doing so can double provider costs and even write vectors using a different model from the one used during validation.

## 9. Organizing application services for ingestion

The application service orchestrates the business workflow: validating inputs, splitting chunks, resolving the profile, generating embeddings, writing to the index, and updating source status.

~~~java
import java.util.List;

import org.springframework.stereotype.Service;

@Service
public class IndexKnowledgeSource {

    private final ChunkingPort chunkingPort;
    private final TextEmbeddingPort embeddingPort;
    private final VectorIndexPort vectorIndex;
    private final EmbeddingProfileResolver profileResolver;

    public IndexKnowledgeSource(
            ChunkingPort chunkingPort,
            TextEmbeddingPort embeddingPort,
            VectorIndexPort vectorIndex,
            EmbeddingProfileResolver profileResolver) {
        this.chunkingPort = chunkingPort;
        this.embeddingPort = embeddingPort;
        this.vectorIndex = vectorIndex;
        this.profileResolver = profileResolver;
    }

    public IndexKnowledgeResult execute(IndexKnowledgeCommand command) {
        EmbeddingProfile profile = profileResolver.resolve(
            command.tenantId(),
            command.sourceId()
        );

        List<KnowledgeChunk> chunks = chunkingPort.split(
            command.tenantId(),
            command.sourceId(),
            command.sourceVersion(),
            command.content()
        );

        for (KnowledgeChunk chunk : chunks) {
            EmbeddingVector embedding =
                embeddingPort.embedDocument(chunk.content(), profile);

            vectorIndex.upsert(chunk, embedding);
        }

        return new IndexKnowledgeResult(
            command.sourceId(),
            chunks.size(),
            profile.id()
        );
    }
}
~~~

This is an illustrative synchronous flow. For large documents, split into batches and process with workers. Checkpoints are needed so processing can resume after failures without creating duplicates.

Do not wrap remote calls to an embedding provider and vector database inside a single database transaction. A relational database transaction cannot automatically roll back requests already sent to a provider or vector store. Use workflow state, outbox patterns, idempotency keys, and verification steps to coordinate independent systems.

## 10. Organizing application services for retrieval

The retrieval service only needs the search port. It does not need to know which collection Qdrant uses or how PGvector builds SQL.

~~~java
import java.util.List;

import org.springframework.stereotype.Service;

@Service
public class SearchKnowledge {

    private final TextEmbeddingPort embeddingPort;
    private final VectorIndexPort vectorIndex;
    private final EmbeddingProfileResolver profileResolver;
    private final SearchScopeResolver scopeResolver;

    public SearchKnowledge(
            TextEmbeddingPort embeddingPort,
            VectorIndexPort vectorIndex,
            EmbeddingProfileResolver profileResolver,
            SearchScopeResolver scopeResolver) {
        this.embeddingPort = embeddingPort;
        this.vectorIndex = vectorIndex;
        this.profileResolver = profileResolver;
        this.scopeResolver = scopeResolver;
    }

    public List<KnowledgeSearchHit> execute(SearchKnowledgeQuery query) {
        EmbeddingProfile profile = profileResolver.resolveForQuery(
            query.tenantId(),
            query.useCase()
        );

        SearchScope scope = scopeResolver.resolve(query);

        EmbeddingVector queryVector =
            embeddingPort.embedQuery(query.text(), profile);

        return vectorIndex.search(
            queryVector,
            scope,
            query.topK()
        );
    }
}
~~~

`SearchScopeResolver` must construct the scope from the authenticated principal, tenant context, and ACL policies. Do not trust a tenant ID or free-form filter expression supplied by the client. Every dense, sparse, lexical, or reranking branch must enforce the same access permissions.

If using store-managed embedding, the search port can accept query text instead of `EmbeddingVector`, and the adapter can call `VectorStoreRetriever`. If using application-managed embedding, the adapter must support query embeddings or native search APIs. The two strategies should not be mixed arbitrarily within the same index.

## 11. Decoupling controllers from business logic

Controllers only translate HTTP requests into commands/queries and convert use case results into responses. They do not call providers or vector stores directly.

~~~java
import java.util.List;

import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;

@RestController
@RequestMapping("/api/knowledge")
public class KnowledgeController {

    private final IndexKnowledgeSource indexUseCase;
    private final SearchKnowledge searchUseCase;

    public KnowledgeController(
            IndexKnowledgeSource indexUseCase,
            SearchKnowledge searchUseCase) {
        this.indexUseCase = indexUseCase;
        this.searchUseCase = searchUseCase;
    }

    @PostMapping("/sources")
    public ResponseEntity<IndexKnowledgeResult> index(
            @RequestBody IndexSourceRequest request) {

        IndexKnowledgeCommand command = new IndexKnowledgeCommand(
            request.tenantId(),
            request.sourceId(),
            request.version(),
            request.content()
        );

        return ResponseEntity.accepted().body(
            indexUseCase.execute(command)
        );
    }

    @PostMapping("/search")
    public ResponseEntity<List<KnowledgeSearchHit>> search(
            @RequestBody SearchRequestDto request) {

        SearchKnowledgeQuery query = new SearchKnowledgeQuery(
            request.tenantId(),
            request.query(),
            request.useCase(),
            request.topK()
        );

        return ResponseEntity.ok(searchUseCase.execute(query));
    }
}
~~~

In production, controllers must derive the tenant from the security principal instead of trusting the request body. DTOs should only contain input fields that the user is allowed to provide. Authorization and validation happen before calling the use case.

## 12. Selecting models and stores through configuration

An application may require multiple embedding models or vector stores. Avoid scattering bean names, model IDs, and collection names across business logic.

Use typed configuration:

~~~yaml
app:
  knowledge:
    embedding:
      default-profile: knowledge-v1
      profiles:
        knowledge-v1:
          model: provider-model-a
          dimensions: 1536
          version: model-version-a
    vector-index:
      backend: pgvector
      collection: knowledge
      schema-version: 3
      default-top-k: 10
~~~

Actual configuration can be mapped to `@ConfigurationProperties`:

~~~java
import java.util.Map;

import org.springframework.boot.context.properties.ConfigurationProperties;

@ConfigurationProperties(prefix = "app.knowledge")
public record KnowledgeProperties(
    EmbeddingSettings embedding,
    VectorIndexSettings vectorIndex
) {
    public record EmbeddingSettings(
        String defaultProfile,
        Map<String, EmbeddingProfileSettings> profiles
    ) {}

    public record EmbeddingProfileSettings(
        String model,
        int dimensions,
        String version
    ) {}

    public record VectorIndexSettings(
        String backend,
        String collection,
        int schemaVersion,
        int defaultTopK
    ) {}
}
~~~

Spring's composition root creates the beans and injects the right adapters. You can use `@Qualifier`, `@Primary`, or a typed registry to distinguish implementations. Do not select beans using arbitrary strings inside individual use cases.

A resolver can choose a profile based on use case, tenant plan, or data type. The resolver must enforce an allowlist of permitted profiles and return validated configuration. Never allow requests to arbitrarily switch model providers, endpoints, or secrets.

## 13. Switching embedding providers without changing business logic

When replacing OpenAI Embeddings with Ollama or another provider, changes primarily live in configuration and adapters.

However, switching providers does not mean old and new vectors are compatible. You must check:

- Whether dimensions are the same.
- Whether the embedding space is the same.
- Whether the model version and tokenizer have changed.
- Whether input modes for documents/queries are compatible.
- Whether normalization and distance metrics align.
- Whether the vector database has schemas or indexes requiring fixed dimensions.

If the embedding space changes, create a new index/profile and re-embed the corpus through a controlled process. Never overwrite old vectors in an existing index simply because the dimensions match.

A safe approach is to store `embedding_profile` in metadata and use the profile ID to route searches to the right index. During migration, you can maintain the old and new indexes in parallel, compare results, and shift traffic once evaluation meets requirements.

## 14. Switching vector databases without changing business logic

If application services depend on `VectorIndexPort`, you can swap adapters:

| Operation | Adapter A | Adapter B |
|---|---|---|
| Upsert chunk | PgVectorIndexAdapter | QdrantVectorIndexAdapter |
| Search vector | PgVectorIndexAdapter | QdrantVectorIndexAdapter |
| Delete source | SQL/PGvector | Qdrant payload filter |
| Metadata filter | PostgreSQL predicate | Qdrant payload filter |
| Index lifecycle | SQL migration | Collection/shard management |

Backends differ in filter expressions, ID types, upserts, delete visibility, consistency, and native search. Adapters must translate semantics explicitly. Do not assume a portable Spring AI call provides identical operational guarantees across every database.

Spring AI `VectorStore` is a useful abstraction for working with different backends. However, when business logic requires specialized capabilities such as Qdrant named vectors, native hybrid queries, Milvus partition keys, or a specific PostgreSQL transaction strategy, you can extend the adapter with native clients. Do not let native types leak into application/domain layers.

## 15. Managing IDs, versions, and metadata in one place

A service layer should enforce consistent ID and metadata rules before calling adapters.

Useful operational metadata:

| Field | Purpose |
|---|---|
| tenant_id | Tenant scope |
| source_id | Source document |
| source_version | Source version |
| chunk_id | Stable chunk identifier |
| chunk_ordinal | Chunk position |
| content_hash | Detect unchanged content |
| embedding_profile | Model/profile that generated the vector |
| schema_version | Metadata structure version |
| indexed_at | Indexing timestamp |

Generate stable chunk IDs from tenant, source, source version, and chunk ordinal or content hash. Choose an ID formula compatible with backend constraints; some stores require UUIDs. The adapter can map business IDs to physical IDs and store the original key in metadata.

Do not let each adapter invent its own ID generation scheme. If you switch backends, stable IDs make migration and data reconciliation much easier.

## 16. Transaction boundaries and consistency

Embedding providers and vector databases are typically remote systems. You cannot assume a single Spring `@Transactional` covers both.

A safe ingestion workflow can include:

1. Record the source version and `PENDING` status.
2. Generate chunks with stable IDs.
3. Generate embeddings according to the profile.
4. Upsert in batches.
5. Record checkpoints and completed chunk counts.
6. Verify counts or read back a sample of IDs as required.
7. Transition the source version to `ACTIVE`.
8. Delete old versions after the new version is ready.

If a write step fails midway, retries must use the same IDs to avoid duplicates. If event emission needs guarantees, use a transactional outbox in the business database. Workers read events, perform idempotent indexing, and update status.

When swapping indexes, use generation/version markers so retrieval only reads published generations. This prevents returning mixed results from old and new corpora during backfills.

## 17. Separating policies from adapters

Certain rules belong to business logic or security:

- Which tenant can access which sources.
- Which documents are allowed to be indexed.
- Which metadata is allowed to be included in embeddings.
- Which data types a user can search.
- Maximum `topK` per use case.
- Which embedding profiles each tenant is permitted to use.
- When a source version is considered searchable.

These policies should live in the application/domain layer or in an authorization service with a clear contract. Adapters only execute the filters and queries requested by the application.

Never let an adapter choose a default tenant or widen search scope when filters are missing. Missing scope must fail closed.

## 18. Testing across each boundary

Layer separation enables fast testing without calling real providers or databases in every test.

| Test Type | Component | Goal |
|---|---|---|
| Domain unit test | Chunk ID, version, embedding profile | Verify rules and invariants |
| Application test | IndexKnowledgeSource, SearchKnowledge | Verify orchestration and port call order |
| Adapter test | SpringAiTextEmbeddingAdapter | Verify mapping and provider error handling |
| Vector store integration | PgVectorIndexAdapter or QdrantVectorIndexAdapter | Verify IDs, filters, upsert, search, delete |
| Contract test | All implementations of VectorIndexPort | Ensure adapters preserve the same business semantics |
| End-to-end test | API, worker, embedding, and vector store | Verify realistic workflows |

In application unit tests, replace ports with fakes or mocks:

~~~java
class FakeEmbeddingPort implements TextEmbeddingPort {

    @Override
    public EmbeddingVector embedDocument(
            String text,
            EmbeddingProfile profile) {
        return fakeVector(text, profile);
    }

    @Override
    public EmbeddingVector embedQuery(
            String query,
            EmbeddingProfile profile) {
        return fakeVector(query, profile);
    }

    private EmbeddingVector fakeVector(
            String text,
            EmbeddingProfile profile) {
        float[] vector = new float[profile.dimensions()];
        vector[0] = text.length();
        return new EmbeddingVector(vector, profile);
    }
}
~~~

This fake is only for testing orchestration, not for evaluating semantic search quality. Retrieval integration tests must use a real vector store or a test adapter with equivalent semantics for filtering and ranking.

Contract tests should verify:

- Whether upserting with the same ID properly replaces the chunk.
- Whether search preserves tenant and metadata filters.
- Whether deleting by source avoids affecting other tenants or sources.
- How dimension mismatches are rejected.
- Whether search uses the correct embedding profile.
- Whether retries create duplicates.
- Whether backend timeout or unavailable errors are translated into appropriate application errors.

## 19. Error handling, retries, and circuit breakers

Application services should understand error categories in business terms rather than depending on SDK-specific exception classes.

| Error Category | Example | Behavior |
|---|---|---|
| Validation | Empty content, invalid profile | Reject, do not retry |
| Authorization | Tenant lacks permission | Reject, write audit log |
| Provider throttling | Rate limit, quota | Retry with bounded backoff/jitter |
| Provider unavailable | Timeout, connection failure | Bounded retries, circuit breaker |
| Vector store unavailable | Database connection lost | Idempotent retry, checkpoint |
| Schema mismatch | Wrong dimension or metadata schema | Stop and alert on configuration |
| Partial indexing | Portion of batch succeeded | Resume from checkpoint, reconcile IDs |

Adapters translate technical errors into exceptions or result types belonging to the application boundary. Never swallow errors and return an empty list, because the application will mistake a system outage for no results.

Retries must have deadlines and limits. For timeouts after write operations, you cannot always tell whether the server applied the change; use stable IDs and idempotent upserts to reconcile.

## 20. Scaling ingestion and retrieval independently

Ingestion and retrieval have different load characteristics:

- Ingestion typically involves batching, calling embedding providers, reading files, and writing vectors.
- Retrieval typically requires low latency, bounded `topK`, and controlled filtering.
- Re-indexing can consume significant CPU, network, and provider quota.
- Query embeddings may require a different SLA than document embeddings.

You can deploy application services sharing the same ports while running on separate workloads:

~~~mermaid
flowchart LR
    API["API service"] --> SEARCH["SearchKnowledge"]
    API --> COMMAND["Index command"]
    COMMAND --> QUEUE["Queue / outbox"]
    QUEUE --> WORKER["Index worker"]
    WORKER --> INDEX["IndexKnowledgeSource"]
    SEARCH --> E["Embedding adapter"]
    INDEX --> E
    SEARCH --> V["Vector index adapter"]
    INDEX --> V
    E --> MODEL["Embedding provider"]
    V --> DB["Vector database"]
~~~

Scaling measures include:

- Running index workers based on queue depth and bounding concurrency according to provider quotas.
- Using batch embeddings when supported by the provider to reduce request counts.
- Separating connection pools and executors for ingestion and retrieval.
- Setting distinct timeouts for query embeddings, document embeddings, and vector searches.
- Bounding batch sizes, `topK`, and concurrent requests.
- Caching embeddings by content hash and embedding profile if data policy allows.
- Scaling stateless application services by CPU, request rate, and queue depth.
- Keeping database/index capacity and provider quotas within the same capacity plan.

Layer separation does not automatically make a system faster. It establishes boundaries so you can scale each workload and swap adapters without rewriting all business logic.

## 21. Observing activity across layers

Every request should carry a correlation ID and record key steps:

- Authenticated use case and tenant scope.
- Embedding profile and model version.
- Embedding provider call duration.
- Number of texts and estimated tokens sent.
- Batch size, retry count, and provider status.
- Vector backend, collection/index, and filter version.
- Search `topK`, candidate count, and latency.
- Number of chunks written, chunks failed, and checkpoint.
- Embedding/vector schema version.

Metrics should distinguish provider errors from vector store errors. Never log raw document text, access tokens, or embedding vectors. Tenant IDs in telemetry can be pseudonymized if data is sensitive.

Spring AI provides observability for model and vector store interactions. You can combine adapter-level tracing with business spans in application services to see the full journey without leaking SDK details into the domain.

## 22. Migration path from direct services to ports/adapters

You do not need to rewrite the entire application at once. You can migrate one flow at a time:

1. Identify where existing services call `EmbeddingModel` and `VectorStore` directly.
2. Pick a use case with clear boundaries, such as `SearchKnowledge`.
3. Define request/result types and the minimal port required by the use case.
4. Create an adapter wrapping the existing Spring AI implementation.
5. Refactor the service to depend on the port while preserving behavior.
6. Write unit tests for the application service using fake ports.
7. Write contract/integration tests for the adapter.
8. Migrate ingestion to the same structure.
9. Move model/store configuration to the composition root.
10. Consider switching providers or databases only after boundaries stabilize.

If the legacy service uses `VectorStore.add` and store-managed embedding, preserve those semantics in the first adapter. Do not simultaneously change provider, dimensions, chunking, and vector database in a single migration without an evaluation and rollback plan.

## 23. Common design mistakes

| Mistake | Consequence | How to reorganize |
|---|---|---|
| Controller calls EmbeddingModel directly | HTTP layer depends on provider | Controller calls application use case |
| Domain imports Document or SearchRequest | Business logic depends on Spring AI | Use domain DTOs and map inside adapters |
| Service constructs collection names manually | Hard to swap backends, easy to break tenant scope | Use a registry/routing port |
| Generating a vector and then calling VectorStore.add | May embed twice or use the wrong model | Choose store-managed or application-managed |
| Every use case injects the full VectorStore | Read-only components gain mutation privileges | Use VectorStoreRetriever or a read port |
| Hard-coding model IDs in services | Changing models requires editing business logic | Profile resolver and configuration |
| Treating equal dimensions as the same vector space | Search returns wrong results silently | Store embedding profile/version |
| Adapter swallows errors and returns empty list | Cannot distinguish outage from no results | Translate errors with categorization |
| @Transactional wrapping remote provider calls | Creates long transactions without atomicity | Workflow, outbox, and checkpoints |
| Creating an interface for every small class | Adds unnecessary complexity | Only create ports at change boundaries |
| Native APIs leaking into the domain | Switching backends impacts business logic | Keep native clients inside adapters |

## 24. Architecture checklist

1. Controllers and message listeners only translate requests into commands/queries.
2. Application services orchestrate specific use cases.
3. Domain does not import Spring AI, provider SDKs, or vector database clients.
4. Ports express needed capabilities rather than mirroring the entire backend API.
5. Spring AI adapters translate `EmbeddingModel`, `Document`, `SearchRequest`, and `VectorStore` to internal types.
6. Explicitly choose store-managed or application-managed embedding for each flow.
7. Store embedding profile, model version, dimensions, and input mode.
8. Ensure query and document embeddings share the same vector space.
9. Apply tenant/ACL scope in the application layer and enforce filters in adapters.
10. Use stable IDs, versions, upserts, and checkpoints for ingestion.
11. Do not assume Spring transactions span providers and vector databases.
12. Maintain use case unit tests, adapter integration tests, and contract tests.
13. Separate ingestion and retrieval workloads when independent scaling is needed.
14. Collect metrics/tracing for providers, vector stores, and application services.
15. Have migration, backfill, verification, and rollback plans when changing models or databases.

## References

- [Spring AI – API Overview](https://docs.spring.io/spring-ai/reference/api/)
- [Spring AI – Embeddings Model API](https://docs.spring.io/spring-ai/reference/api/embeddings.html)
- [Spring AI – Vector Databases and VectorStore API](https://docs.spring.io/spring-ai/reference/api/vectordbs.html)
- [Spring AI – VectorStoreRetriever and separation of read/write operations](https://docs.spring.io/spring-ai/reference/api/vectordbs.html)
- [Spring AI – Advisors API](https://docs.spring.io/spring-ai/reference/api/advisors.html)
