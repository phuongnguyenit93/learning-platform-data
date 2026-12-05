# Adding a VectorStore for a New Store and Defining Supported Capabilities

When a new data store needs to participate in a RAG flow, an application can connect directly using the vendor's SDK or add a Spring AI `VectorStore` adapter. An adapter lets business components share the `Document`, `EmbeddingModel`, `SearchRequest`, and `VectorStore` contracts while keeping store-specific communication isolated in a dedicated module.

However, implementing `VectorStore` does not mean every backend shares the same capabilities. One store might support writing and vector search without supporting `upsert` with precomputed embeddings; another might filter during search without supporting server-side delete-by-filter. This article explains how to add an adapter for a new store and define an explicit capability matrix based on Spring AI 2.1.0.

## 1. When do you need to add a new VectorStore?

Before writing an adapter, confirm the actual need:

- The backend does not yet have a suitable Spring AI implementation.
- The organization needs to integrate an internal service or proprietary vendor.
- Existing backends do not meet deployment region, security, cost, or scalability requirements.
- The application needs a shared retrieval API so backends can be swapped without modifying multiple business services.

Not every native requirement calls for a full adapter. There are three options:

| Option | When appropriate | Trade-off |
|---|---|---|
| Use an existing `VectorStore` adapter | The backend is already supported by Spring AI and features meet requirements | Minimal integration code; bound by adapter capabilities |
| Use the native SDK in a dedicated repository | Only one or a few specialized features are needed without deep RAG integration | Business code depends on vendor APIs within that repository |
| Write a `VectorStore` adapter | Multiple components need read/write via a common abstraction or reuse within Spring AI RAG | Must implement, test, and maintain the contract and capability matrix |

Do not create an adapter merely to rename an SDK. An adapter's value lies in standardizing how the application writes `Document`s, searches, applies metadata filters, handles errors, and observes operations.

## 2. Spring AI API model

Spring AI separates retrieval permissions from mutation permissions into two interfaces:

- `VectorStoreRetriever`: provides document search capabilities only. Suitable for read-only services.
- `VectorStore`: extends `VectorStoreRetriever` and `DocumentWriter`, adding write and delete operations.

A component that only needs retrieval should accept `VectorStoreRetriever` rather than the full `VectorStore`. This applies least privilege directly in dependency design.

~~~mermaid
classDiagram
    class VectorStoreRetriever {
        +similaritySearch(SearchRequest) List~Document~
        +similaritySearch(String) List~Document~
    }
    class DocumentWriter {
        +write(List~Document~)
    }
    class VectorStore {
        +add(List~Document~)
        +delete(List~String~)
        +delete(Filter.Expression)
        +upsert(List~EmbeddedDocument~)
        +getNativeClient()
    }
    VectorStoreRetriever <|-- VectorStore
    DocumentWriter <|-- VectorStore
~~~

Primary methods of `VectorStore`:

| Method | Purpose |
|---|---|
| `add(List<Document>)` | Write Documents; adapters typically generate embeddings via the configured EmbeddingModel |
| `similaritySearch(SearchRequest)` | Search by query text, topK, threshold, and metadata filter |
| `delete(List<String>)` | Delete by ID |
| `delete(Filter.Expression)` | Delete by metadata filter expression |
| `upsert(List<EmbeddedDocument>)` | Write/replace Documents with caller-provided embeddings; opt-in capability since Spring AI 2.1.0 |
| `getNativeClient()` | Return the native client if provided by the implementation |

`delete(String filterExpression)` is a default overload that parses the filter string into `Filter.Expression` and delegates to expression-based deletion. `getName()` defaults based on the class name. `getNativeClient()` defaults to `Optional.empty()`.

`upsert` and searching with a query embedding are opt-in capabilities. An object implementing `VectorStore` does not prove the backend supports every method that has a default implementation. Adapters must declare and test each capability.

## 3. Distinguishing mandatory contracts from optional capabilities

When adding a new store, define a capability matrix before writing code. The following table serves as a template to fill out for your exact server and adapter versions:

| Capability | Spring AI contract | How to verify support |
|---|---|---|
| Write Documents and generate embeddings | `add` | Required for a VectorStore used in standard text ingestion |
| Search by query text | `similaritySearch(SearchRequest)` | Required for basic retrieval |
| Delete by ID | `delete(List<String>)` | Required in the VectorStore contract |
| Search with metadata filter | `SearchRequest.filterExpression` | Check whether the backend converts and executes all operators |
| Delete by metadata filter | `delete(Filter.Expression)` | Check whether the adapter truly implements filter-delete |
| Upsert precomputed vectors | `upsert(List<EmbeddedDocument>)` | Optional; defaults may throw `UnsupportedOperationException` |
| Search with precomputed query vector | `similaritySearch(float[], SearchRequest)` | Optional; defaults may throw `UnsupportedOperationException` |
| Native client | `getNativeClient()` | Optional; defaults to `Optional.empty()` |
| Hybrid search | Native API | Outside the common VectorStore contract |
| Named/multiple vectors | Native API or extension | Outside the common VectorStore contract |
| Multi-tenancy/partition | Native API or metadata/filter | Depends on backend and adapter |
| Bulk import, async indexing, rerank | Native API | Document separately per backend |

Never mark a feature as "supported" simply because the backend has it. Verify whether the adapter exposes it through the common API or only via the native client.

Example application-level capability manifest:

~~~java
public record VectorStoreCapabilities(
        boolean filterSearch,
        boolean filterDelete,
        boolean upsert,
        boolean queryEmbeddingSearch,
        boolean nativeClient,
        boolean hybridSearch,
        boolean namedVectors,
        boolean multiTenancy) {
}
~~~

This is a DTO defined by the application or adapter module, not a built-in capability interface in Spring AI. It can be used in integration documentation, configuration, health/status endpoints, or tests so services know which features they can invoke.

## 4. Defining the backend data model

Before mapping APIs, answer key data questions:

1. Does each record have a stable ID or does the backend auto-generate IDs?
2. Are vectors stored in a dedicated field, a separate collection, or inside the same object?
3. Does the backend restrict dimensionality and numeric types?
4. Is the metric cosine, dot product, Euclidean, or something else?
5. Which metadata data types and filter operators are supported?
6. Does it distinguish raw vectors from normalized or quantized vectors?
7. Are batch writes atomic or can they partially succeed?
8. Do duplicate IDs reject, append, or replace?
9. Is delete-by-filter executed server-side or must records be scanned client-side?
10. Are index updates synchronous or must callers wait for indexing state?

These decisions determine the semantics of `add`, `upsert`, `similaritySearch`, and `delete`. Document constraints that can affect the application—such as mandatory UUID IDs, scalar-only metadata, or eventual visibility after writes.

## 5. Mapping Documents and embeddings properly

Spring AI uses `Document` to carry ID, text, and metadata. The backend adapter must retain the fields the application needs after retrieval:

| Spring AI data | Backend data to store |
|---|---|
| `Document.getId()` | Stable object/chunk ID |
| `Document.getText()` | Text content or content field |
| `Document.getMetadata()` | Metadata mapped to backend schema |
| Embedding `float[]` | Vector field with exact dimensions |
| Relevance score | Score or distance after search |

`EmbeddingModel` provides ways to embed a single text, a list of texts, or a list of `Document`s. For `Document` batches, the overload accepting `BatchingStrategy` splits batches according to provider token limits. Returned vectors must match the order of input `Document`s to avoid pairing vectors with the wrong content.

Example batch embedding:

~~~java
List<float[]> vectors = embeddingModel.embed(
        documents,
        null,
        batchingStrategy
);
~~~

When writing, pair each vector with its corresponding `Document` by index. Never reorder the `Document` list or vector list independently before pairing.

A valid vector must satisfy:

- Non-empty.
- Every element is a finite number, with no `NaN` or infinity.
- Dimensionality matches the index/collection.
- Generated from the same model, version, and embedding configuration as future query vectors.
- Interpreted using the same metric and normalization convention.

Two vectors with identical dimensions from two different embedding spaces can still produce "plausible-looking" yet meaningless results. Store model/version and embedding configuration in metadata or an index manifest for operations.

## 6. Distinguishing add and upsert

`add` accepts `Document`s and its processing path typically generates embeddings using the `EmbeddingModel` configured for the `VectorStore`. Duplicate ID behavior depends on the backend; some reject, some overwrite, and some create another record.

`upsert` accepts `EmbeddedDocument`—a pair of `Document` and precomputed vector. It does not invoke the embedding model. In Spring AI 2.1.0, `upsert` semantics are replace-by-ID: existing IDs replace the record; new IDs insert it. With stable IDs, ingestion jobs can rerun more safely after failures.

~~~java
Document document = new Document(
        "guide-db-v3-chunk-04",
        "Connection pool limits concurrent connections...",
        Map.of("source", "database-guide", "version", 3)
);

float[] vector = embeddingModel.embed(document);

vectorStore.upsert(List.of(
        new EmbeddedDocument(document, vector)
));
~~~

`upsert` is opt-in per implementation. If the backend does not support it, the default method throws `UnsupportedOperationException`. Do not use try/catch to automatically fall back to `add`, as doing so could generate embeddings a second time or alter duplicate-ID semantics.

For batch upserts, the backend may write part of the batch before throwing an error. Callers should treat partial batch outcomes as indeterminate and retry the entire batch only when replace-by-ID semantics are guaranteed.

## 7. Designing similarity search with proper semantics

`SearchRequest` describes the main query parameters:

~~~java
SearchRequest request = SearchRequest.builder()
        .query("How to scale vector stores")
        .topK(8)
        .similarityThreshold(0.72)
        .filterExpression("language == 'vi' && status == 'published'")
        .build();

List<Document> results = vectorStore.similaritySearch(request);
~~~

Properties:

| Property | Meaning |
|---|---|
| `query` | Text embedded for searching |
| `topK` | Maximum number of results |
| `similarityThreshold` | Relevance threshold in the 0–1 range |
| `filterExpression` | Metadata filter condition |

Spring AI 2.1.0 defaults `topK` to 4 and `similarityThreshold` to 0, accepting any similarity level. Applications should explicitly configure `topK` and thresholds per workload rather than relying on defaults.

Backends often return distance, whereas the application API expects similarity/relevance. The adapter must convert in the right direction:

- Higher similarity means greater relevance.
- Lower distance means closer proximity.
- Never compare raw distance directly against a similarity threshold.
- If the backend only supports distance, convert according to the metric or filter with the right comparison operator.
- If threshold filtering happens client-side, you may need to fetch more candidates than `topK` so enough results remain after filtering.

Result ordering must be nearest-first under the chosen metric. When attaching scores, attach them consistently to `Document`; never present raw distance as a calibrated probability.

## 8. Translating metadata filters to native syntax

Spring AI provides `Filter.Expression` to represent filters independently of backends. The adapter must translate that expression into syntax the new store understands.

Spring AI provides the `FilterExpressionConverter` interface with `convertExpression(Filter.Expression)`. Adapters can use a dedicated converter or traverse the expression tree directly.

~~~java
FilterExpressionConverter converter = new AcmeFilterExpressionConverter();

String nativeFilter = converter.convertExpression(
        request.getFilterExpression()
);
~~~

When writing a converter, explicitly specify:

- Which field names are permitted in filters.
- Which data types are supported: text, number, boolean, date, array.
- Which operators are supported: EQ, NE, GT, GTE, LT, LTE, IN, NOT IN, AND, OR, NOT.
- How strings are escaped and null values are handled.
- Rules for missing fields or incompatible data types.

Never silently drop part of a filter when the backend does not support it. For example, if a filter includes a `tenant_id` predicate and the adapter only translates `category`, dropping the tenant filter can leak data. Fail fast or implement an explicit, security-tested fallback policy.

Filtering in similarity search and delete-by-filter are two separate capabilities to evaluate independently. A backend may support filtering on search without supporting deletion with the same expression.

## 9. Choosing how to implement: direct VectorStore or AbstractObservationVectorStore?

You can implement `VectorStore` directly, but you must handle common concerns yourself—embedding, batching, observation, validation, and error mapping.

For new adapters, it is usually better to extend `AbstractObservationVectorStore`. This base class supplies observation and skeletal operations while requiring implementations to provide backend hooks:

| Hook | Responsibility |
|---|---|
| `doAdd(List<Document>)` | Write Documents with vectors to the backend |
| `doDelete(List<String>)` | Delete by ID |
| `doSimilaritySearch(SearchRequest)` | Search by query request |
| `doDelete(Filter.Expression)` | Delete by filter if backend supports it |
| `doUpsert(List<EmbeddedDocument>)` | Upsert caller-provided vectors |
| `doSimilaritySearch(float[], SearchRequest)` | Search using caller-provided query vector |
| `createObservationContextBuilder(String)` | Declare observation metadata |

`AbstractObservationVectorStore` holds `EmbeddingModel` and `BatchingStrategy` as protected fields. It also exposes `supportsUpsert()` and `supportsQueryEmbeddingSearch()` flags so implementations can opt into these two Spring AI 2.1.0 capabilities.

## 10. Implementation skeleton for a new store

The example below uses hypothetical names `AcmeVectorStore` and `AcmeClient`. Client calls are placeholders to be replaced by a real SDK; the focus is the Spring AI hook boundary.

~~~java
public final class AcmeVectorStore extends AbstractObservationVectorStore {

    private final AcmeClient client;
    private final String collectionName;
    private final int dimensions;
    private final AcmeFilterExpressionConverter filterConverter;

    AcmeVectorStore(Builder builder) {
        super(builder);
        this.client = builder.client;
        this.collectionName = builder.collectionName;
        this.dimensions = builder.dimensions;
        this.filterConverter = new AcmeFilterExpressionConverter();
    }

    @Override
    public void doAdd(List<Document> documents) {
        List<float[]> vectors = this.embeddingModel.embed(
                documents, null, this.batchingStrategy);

        if (vectors.size() != documents.size()) {
            throw new IllegalStateException("Embedding count does not match document count");
        }

        List<AcmePoint> points = new ArrayList<>(documents.size());

        for (int i = 0; i < documents.size(); i++) {
            Document document = documents.get(i);
            float[] vector = vectors.get(i);

            checkDimensions("Document embedding", vector.length, this.dimensions);
            points.add(toAcmePoint(document, vector));
        }

        this.client.upsert(this.collectionName, points);
    }

    @Override
    public List<Document> doSimilaritySearch(SearchRequest request) {
        float[] queryEmbedding = this.embeddingModel.embed(request.getQuery());
        return searchNative(queryEmbedding, request);
    }

    @Override
    public void doDelete(List<String> ids) {
        this.client.deleteByIds(this.collectionName, ids);
    }

    @Override
    protected void doDelete(Filter.Expression expression) {
        String filter = this.filterConverter.convertExpression(expression);
        this.client.deleteByFilter(this.collectionName, filter);
    }

    @Override
    public VectorStoreObservationContext.Builder
            createObservationContextBuilder(String operationName) {

        return new VectorStoreObservationContext.Builder(
                "acme-vector-db", operationName)
                .collectionName(this.collectionName)
                .dimensions(this.dimensions)
                .similarityMetric("cosine");
    }

    private List<Document> searchNative(
            float[] queryEmbedding, SearchRequest request) {
        checkDimensions("Query embedding", queryEmbedding.length, this.dimensions);

        String filter = request.getFilterExpression() == null
                ? null
                : this.filterConverter.convertExpression(request.getFilterExpression());

        List<AcmeHit> hits = this.client.search(
                this.collectionName,
                queryEmbedding,
                request.getTopK(),
                filter);

        return hits.stream()
                .filter(hit -> toSimilarity(hit) >= request.getSimilarityThreshold())
                .map(this::toDocument)
                .toList();
    }

    // toAcmePoint, toSimilarity, and toDocument are backend-specific mappings.
}
~~~

This is an illustrative skeleton and will not compile without the `AcmeClient`, `AcmePoint`, and `AcmeHit` SDK types. When completing it, verify score semantics, filtering, pagination, retries, and batch handling against backend documentation.

Note: filtering by threshold after fetching `topK` may return fewer than `topK` results. If the requirement is to return `topK` results meeting the threshold, the adapter must increase candidate counts or use native threshold search when supported by the backend.

## 11. Creating the Builder and adapter configuration

The Builder should accept required dependencies and group backend configuration. You can extend `AbstractVectorStoreBuilder` to share `EmbeddingModel`, `BatchingStrategy`, `ObservationRegistry`, and custom observation conventions.

~~~java
public static final class Builder
        extends AbstractVectorStoreBuilder<Builder> {

    private final AcmeClient client;
    private String collectionName = "knowledge";
    private int dimensions;

    public Builder(AcmeClient client, EmbeddingModel embeddingModel) {
        super(embeddingModel);
        this.client = client;
    }

    public Builder collectionName(String collectionName) {
        this.collectionName = collectionName;
        return this;
    }

    public Builder dimensions(int dimensions) {
        this.dimensions = dimensions;
        return this;
    }

    @Override
    public AcmeVectorStore build() {
        return new AcmeVectorStore(this);
    }
}
~~~

A real builder must validate:

- Client is non-null and configured with endpoint/credentials.
- Collection/index exists or permissions exist to initialize it.
- Dimensions are greater than 0 if required upfront by the backend.
- Metric and index type are valid.
- Collection and namespace names conform to backend rules.
- Batching strategy fits the embedding provider's request limits.

Do not automatically create schemas or indexes during bean initialization unless explicitly configured. Separating migration/schema management from runtime roles protects privileges and data lifecycle control.

## 12. Opting in to upsert with precomputed embeddings

If the backend supports writing externally computed vectors, implement `doUpsert` and override `supportsUpsert()` to return `true`.

~~~java
@Override
protected boolean supportsUpsert() {
    return true;
}

@Override
protected void doUpsert(List<EmbeddedDocument> entries) {
    List<AcmePoint> points = new ArrayList<>(entries.size());

    for (EmbeddedDocument entry : entries) {
        float[] vector = entry.embedding();

        checkDimensions("Document embedding", vector.length, this.dimensions);
        points.add(toAcmePoint(entry.document(), vector));
    }

    this.client.upsert(this.collectionName, points);
}
~~~

`checkDimensions` checks vector length when the adapter knows expected dimensions. Never check only the first vector and assume the rest of the batch matches. Validate the entire batch before calling the backend to avoid writing part of a batch before discovering a mismatched vector.

Upsert must replace by ID. If the backend only supports inserts or auto-generated IDs, implement replacement logic with proper transaction/consistency guarantees or do not declare this capability.

## 13. Opting in to searching with a precomputed query embedding

Some applications run an independent embedding pipeline or reuse the same query vector across multiple backends. When supported by the backend, an implementation can override two hooks:

~~~java
@Override
protected boolean supportsQueryEmbeddingSearch() {
    return true;
}

@Override
protected List<Document> doSimilaritySearch(
        float[] queryEmbedding, SearchRequest request) {

    checkDimensions("Query embedding", queryEmbedding.length, this.dimensions);
    return searchNative(queryEmbedding, request);
}
~~~

The query vector must come from the same model, version, and configuration as stored vectors. Checking dimensions alone still allows two different models with equal dimensionality to return wrong results without raising an exception.

`SearchRequest.query` is ignored in the `float[]` overload; the request retains `topK`, similarity threshold, and filter expression. If the implementation lacks query-vector search, leave `supportsQueryEmbeddingSearch()` as `false` so Spring AI reports unsupported clearly before calling the backend.

## 14. Standardizing filters, scores, and backend errors

The adapter must translate backend semantics into a consistent Spring AI contract:

| Concern | Adapter rule |
|---|---|
| ID | Return the exact ID written or a deterministic mapping |
| Text | Preserve content for RAG consumption |
| Metadata | Retain stored fields; never drop fields needed for filtering/citations |
| Score | Convert to relevance score per adapter convention |
| Distance | If stored separately, preserve direction and units |
| Filter | Translate all declared operators |
| topK | Respect the maximum result count |
| Threshold | Convert accurately between similarity and native distance |
| Error | Distinguish validation, authentication, timeout, quota, and backend errors |

Never swallow exceptions and return an empty list. An empty query result and a failed query are two distinct states. RAG pipelines need to know when no documents matched versus when the store is down.

Retry only transient errors according to SDK policy. For write timeouts, the backend may have succeeded before the client lost the response. Upsert with stable IDs enables safe replays; `add` does not guarantee uniform duplicate-ID semantics across backends.

## 15. Native clients and features outside the abstraction

`getNativeClient()` lets the adapter expose the underlying SDK client when available. Applications can use native APIs for capabilities not represented in `VectorStore`, such as:

- Hybrid lexical/vector search.
- Named vectors or multiple vectors per object.
- Multi-tenancy, partitions, or namespaces.
- Creating/deleting collections, indexes, and schemas.
- Bulk imports, async indexing, or job status.
- Native reranking and quantization.
- Backups, exports, and cluster statistics.

Do not force every native capability into the common interface if they lack equivalent semantics across backends. Keep native calls inside a clearly bounded service/repository and document the corresponding capability.

`getNativeClient()` returns an `Optional`; adapters without a suitable client can keep the default `Optional.empty()`. Because Java type erasure prevents verifying generic types at runtime, callers must know the concrete implementation before casting the client.

## 16. Spring Boot integration and module distribution

An integration can be split into two modules:

~~~text
acme-vector-store/
  AcmeVectorStore.java
  AcmeVectorStoreProperties.java
  AcmeFilterExpressionConverter.java
  AcmeClientConfiguration.java

acme-vector-store-spring-boot-starter/
  AcmeVectorStoreAutoConfiguration.java
  META-INF/spring/org.springframework.boot.autoconfigure.AutoConfiguration.imports
~~~

The adapter module holds the implementation and SDK dependencies. The starter provides auto-configuration and property binding for Spring Boot.

Auto-configuration should:

- Construct the client from configured endpoint, credentials, and region.
- Create the `VectorStore` bean when required dependencies are present and no overriding bean exists.
- Use `@ConditionalOnClass` for SDK types and `@ConditionalOnMissingBean` for the adapter.
- Avoid unintended schema/index creation.
- Close clients cleanly with bean lifecycle management.
- Never log API keys or sensitive data.
- Support timeout, pool, TLS, and retry settings per SDK capabilities.

Example configuration:

~~~yaml
spring:
  ai:
    vectorstore:
      acme:
        enabled: true
        endpoint: https://vector.example.internal
        collection: knowledge-v1
        dimensions: 1536
        metric: cosine
        initialize-schema: false
~~~

The property names above belong to the illustrative adapter design, not built-in Spring AI properties. Use a compatible Spring AI BOM to manage dependency versions; never mix artifacts or APIs across different Spring AI branches.

## 17. Contract testing with the Spring AI test kit

A new adapter must be contract-tested at both the API and backend levels. Spring AI provides `org.springframework.ai.test.vectorstore` with helper classes:

- `BaseVectorStoreTests`: shared test suite for ID and filter deletion operations.
- `AbstractVectorStoreUpsertTests`: test suite for upsert, replace-by-ID, idempotent retries, vector-to-Document pairing, dimension mismatches, and query-vector search.
- `FixedDimensionEmbeddingModel`: deterministic-dimension embedding model requiring no external provider calls during tests.

Test dependency declaration:

~~~xml
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-test</artifactId>
    <scope>test</scope>
</dependency>
~~~

### Contract test for basic operations

~~~java
class AcmeVectorStoreContractTests extends BaseVectorStoreTests {

    @Override
    protected void executeTest(Consumer<VectorStore> testFunction) {
        EmbeddingModel model = new FixedDimensionEmbeddingModel(3);

        try (AcmeClient client = createTestClient()) {
            VectorStore store = new AcmeVectorStore.Builder(client, model)
                    .collectionName(createUniqueCollection())
                    .dimensions(3)
                    .build();

            testFunction.accept(store);
        }
    }
}
~~~

The base suite should run against an isolated collection/database per test or perform thorough cleanup to prevent cross-test contamination.

### Contract test for upsert

If the adapter opts into `upsert` and query embedding search, extend `AbstractVectorStoreUpsertTests`:

~~~java
class AcmeVectorStoreUpsertTests extends AbstractVectorStoreUpsertTests {

    private static final int DIMENSIONS = 3;

    @Override
    protected int embeddingDimensions() {
        return DIMENSIONS;
    }

    @Override
    protected void executeTest(Consumer<VectorStore> testFunction) {
        EmbeddingModel model = new FixedDimensionEmbeddingModel(DIMENSIONS);

        try (AcmeClient client = createTestClient()) {
            VectorStore store = new AcmeVectorStore.Builder(client, model)
                    .collectionName(createUniqueCollection())
                    .dimensions(DIMENSIONS)
                    .build();

            testFunction.accept(store);
        }
    }
}
~~~

The upsert suite also verifies that rewriting the same ID replaces the old vector, the embedding model is not invoked on the upsert path, wrong-dimension vectors are rejected before writing, and Document/vector pairings survive batch splitting. If the backend lacks a capability, do not extend that test suite only to hide limitations; document clearly which features are not exposed.

Beyond contract tests, write integration tests for:

- Writing and reading back metadata with exact types.
- Filtering with every declared operator.
- Nearest-first ordering and score/threshold behavior.
- Ensuring delete-by-filter does not delete out of scope.
- Batches larger than backend request limits.
- Mid-flight timeouts and idempotent retries.
- Concurrent writes and post-write consistency.
- Invalid credentials, quotas, TLS, and network failures.
- Pre-existing schemas/indexes and modes where DDL is disallowed.

## 18. Observability, batching, and operations

When extending `AbstractObservationVectorStore`, the adapter must implement `createObservationContextBuilder`. The context can declare database system, operation name, collection, dimensions, and metric.

~~~java
@Override
public VectorStoreObservationContext.Builder
        createObservationContextBuilder(String operationName) {

    return new VectorStoreObservationContext.Builder(
            "acme-vector-db", operationName)
            .collectionName(collectionName)
            .dimensions(dimensions)
            .similarityMetric(metricName);
}
~~~

Use `ObservationRegistry` from the builder for Micrometer integration. Never place Document contents, full vectors, API keys, or sensitive metadata in metric labels, as doing so explodes cardinality and leaks data.

Monitor at minimum:

| Metric | Meaning |
|---|---|
| Add/upsert count and latency | Ingestion throughput and write errors |
| Query count and latency | Retrieval performance |
| Delete count and latency | Deletion and cleanup cost |
| Batch size | Batching effectiveness |
| Embedding latency | Vector generation cost and delay |
| Backend error rate | SDK/service incidents |
| Filter usage/error | Incompatible filter queries |
| Index/document count | Data completeness |
| Dimension mismatch | Model/index incompatibility errors |

Batching must respect both embedding provider limits and backend write limits. If a batch is too large, split it while preserving Document/vector mappings and tracking what succeeded.

## 19. Versioning, compatibility, and declaring capabilities

Spring AI may change APIs, modules, and starters across releases. When publishing an adapter, state clearly:

- Spring AI version compiled and tested against.
- Minimum Spring Boot and JDK versions.
- Minimum server or cloud service version.
- Adapter and starter artifact coordinates.
- Supported and unsupported features.
- Limits on dimensions, metrics, metadata, and IDs.
- Schema/index creation procedures and required permissions.
- Upgrade, migration, and rollback procedures.

The capability matrix should use concrete statuses like `SUPPORTED`, `UNSUPPORTED`, `PARTIAL`, or `NATIVE_ONLY`, accompanied by version conditions. Example:

| Capability | Status | Conditions |
|---|---|---|
| add | SUPPORTED | EmbeddingModel generates vectors and backend writes batches |
| similarity search | SUPPORTED | HNSW index has been created |
| metadata filter | PARTIAL | Supports EQ, IN, and AND only |
| delete by filter | UNSUPPORTED | Backend supports delete by ID only |
| upsert | SUPPORTED | Stable IDs and replace-by-ID |
| query embedding search | SUPPORTED | Vector matches expected dimensions |
| hybrid search | NATIVE_ONLY | Use native client |
| named vectors | UNSUPPORTED | Adapter maps a single vector only |

This table only illustrates how to publish capabilities; real capability statuses must come from tests and backend documentation. Never promote `PARTIAL` to `SUPPORTED` just because one simple case works.

## 20. Common mistakes when adding a VectorStore

**Implementing the API while ignoring semantics.** Methods might run, yet duplicate IDs, thresholds, or deletes behave inconsistently. Write contract tests for every operation.

**Confusing upsert with add.** `add` may generate embeddings and duplicate-ID behavior varies by backend; `upsert` accepts precomputed vectors and replaces by ID. Document this distinction clearly.

**Overlooking query embedding search.** The backend may support searching with precomputed vectors while the adapter hasn't opted in. If not implemented, leave it clearly unsupported.

**Skipping dimension checks before writing.** One wrong-dimension vector can cause partial batch failures or store unsearchable data. Validate the whole batch before writing.

**Inverting scores and distances.** Nearest results can end up ranked last or thresholds fail. Normalize scores according to Spring AI semantics.

**Dropping unsupported metadata filters.** This can leak tenant data or return wrong results. Fail fast when a filter cannot be translated safely.

**Returning empty lists on backend errors.** Callers cannot distinguish zero matches from a service outage. Propagate exceptions and classify errors.

**Retrying non-idempotent batches.** Timeouts may occur after the server commits writes. Use stable IDs and `upsert` when supported by the backend.

**Advertising native features as common APIs.** Hybrid search, named vectors, or multi-tenancy may only work through the proprietary SDK. Mark them `NATIVE_ONLY`.

**Failing to test pre-existing schemas.** An adapter might pass when creating fresh collections yet fail against production collections. Test both paths.

## 21. Pre-release checklist for a new adapter

- [ ] Verified the backend and server version support vector search.
- [ ] Decided between a new adapter versus a native repository.
- [ ] Defined the capability matrix and version conditions.
- [ ] Mapped Document IDs, text, metadata, and vectors properly.
- [ ] Validated dimensions, model/version, and distance metrics.
- [ ] `add` and `similaritySearch` work against real data.
- [ ] Delete by ID works without deleting unintended records.
- [ ] Filter search/delete are declared only when converter and backend execute accurately.
- [ ] Upsert has stable IDs, replace-by-ID, and dimension validation if supported.
- [ ] Query-vector search is properly opted in if supported by the backend.
- [ ] Native client exposure is intentional and bounded within the adapter.
- [ ] Batching, timeouts, retries, and partial failures have clear semantics.
- [ ] Observations and metrics contain no sensitive data.
- [ ] `BaseVectorStoreTests` and upsert test kits are in place where applicable.
- [ ] Integration tests cover both fresh schemas and pre-existing schemas.
- [ ] Starter does not create duplicate beans or trigger unintended DDL.
- [ ] Documentation states supported, partial, unsupported, and native-only capabilities clearly.
- [ ] Upgrade, migration, and rollback guides are available.

Adding a new `VectorStore` means building an adapter with stable data contracts and semantics—not just wrapping a few SDK calls. Use `VectorStoreRetriever` for read-only components, extend `AbstractObservationVectorStore` when you need standard observation and hooks, and explicitly opt into `upsert` or query-vector search only when the backend genuinely supports them. A capability matrix, contract tests, and versioned documentation tell applications exactly which features they can rely on, prevent false assumptions, and keep the `EmbeddingModel`/`VectorStore` pipeline stable as you scale data stores.

## References

- [Spring AI 2.1.0 — VectorStore API](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/vectorstore/VectorStore.html)
- [Spring AI 2.1.0 — VectorStoreRetriever and SearchRequest](https://docs.spring.io/spring-ai/reference/2.1-SNAPSHOT/rag/vector-store/index.html)
- [Spring AI 2.1.0 — AbstractObservationVectorStore](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/vectorstore/observation/AbstractObservationVectorStore.html)
- [Spring AI 2.1.0 — AbstractVectorStoreBuilder](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/vectorstore/AbstractVectorStoreBuilder.html)
- [Spring AI 2.1.0 — EmbeddingModel API](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/embedding/EmbeddingModel.html)
- [Spring AI 2.1.0 — FilterExpressionConverter](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/vectorstore/filter/FilterExpressionConverter.html)
- [Spring AI 2.1.0 — VectorStore Test Support](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/test/vectorstore/package-summary.html)
- [Spring AI 2.1.0 — BaseVectorStoreTests](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/test/vectorstore/BaseVectorStoreTests.html)
- [Spring AI 2.1.0 — AbstractVectorStoreUpsertTests](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/test/vectorstore/AbstractVectorStoreUpsertTests.html)
- [Spring AI 2.1.0 GA — Release Notes](https://spring.io/blog/2026/11/20/spring-ai-2-1-0-GA-available-now/)
