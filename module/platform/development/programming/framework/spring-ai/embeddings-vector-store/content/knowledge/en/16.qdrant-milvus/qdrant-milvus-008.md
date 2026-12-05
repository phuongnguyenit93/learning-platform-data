# Comparing Write, Search, and Delete Operations on the Same Dataset

Spring AI provides the `VectorStore` abstraction so applications can write `Document` items, run similarity search, and delete data without calling each vector database's API directly. Both Qdrant and Milvus implement this abstraction, yet they differ significantly in how they store records, build indexes, handle repeated writes, execute searches, and guarantee post-update visibility.

For a fair comparison, you must feed the exact same dataset of documents, embedding model, dimensions, metadata, metric, and queries into both backends. Then measure retrieval quality, latency, and update/delete behavior. Calling the same Java method does not mean both backends share identical operational semantics.

This lesson uses Spring AI 2.1.0 as the reference baseline for integration and compares it against current Qdrant and Milvus APIs. Version-dependent differences are explicitly noted to avoid confusing native database behavior with Spring AI adapter behavior.

## 1. Same VectorStore API, Different Storage Models

At the application layer, both backends can be accessed through shared methods:

| Need | Spring AI API |
|---|---|
| Write documents and generate embeddings | `vectorStore.add(List<Document>)` |
| Similarity search | `vectorStore.similaritySearch(SearchRequest)` |
| Delete by ID | `vectorStore.delete(List<String>)` |
| Delete by metadata filter | `vectorStore.delete(Filter.Expression)` |
| Write with precomputed embeddings | `vectorStore.upsert(...)` if supported by the implementation |

Qdrant organizes data into **points**. A point consists of an ID, one or more vectors, and an optional payload. The payload typically stores document text and metadata. The collection defines vector and search configuration.

Milvus organizes data into **entities** inside a schema-defined collection. An entity typically consists of a primary key, content, JSON metadata, and vector field(s). The collection defines data types, dimensions, indexes, and metrics; partitions can be used to restrict operation scope.

```mermaid
flowchart TD
    A[Document in Spring AI] --> B[EmbeddingModel]
    B --> C[VectorStore API]
    C --> D[QdrantVectorStore]
    C --> E[MilvusVectorStore]
    D --> F[Qdrant collection]
    F --> G[Point: ID + vector + payload]
    E --> H[Milvus collection]
    H --> I[Entity: primary key + fields]
```

Both backends store the same logical content without sharing a physical collection. When benchmarking, replicate the exact same dataset into one Qdrant collection and one separate Milvus collection.

## 2. Configuring Both VectorStores in Spring AI

Spring AI 2.1.0 provides dedicated starters for each backend:

```xml
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-starter-vector-store-qdrant</artifactId>
</dependency>

<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-starter-vector-store-milvus</artifactId>
</dependency>
```

Manage starter versions via the Spring AI BOM. Both stores require an `EmbeddingModel` bean to generate vectors on `add(...)` and query embeddings on `similaritySearch(...)`.

Example connection and schema configuration for each backend:

```yaml
spring:
  ai:
    vectorstore:
      qdrant:
        host: localhost
        port: 6334
        collection-name: knowledge-qdrant
        content-field-name: doc_content
        initialize-schema: true
        dimensions: 1536
      milvus:
        client:
          host: localhost
          port: 19530
          username: root
          password: ${MILVUS_PASSWORD}
        database-name: default
        collection-name: knowledge-milvus
        partition-name: knowledge-v1
        embedding-dimension: 1536
        index-type: IVF_FLAT
        metric-type: COSINE
        initialize-schema: true
```

Key configuration points:

| Setting | Qdrant | Milvus |
|---|---|---|
| Data namespace | Collection | Database + collection, optionally partition |
| Dimensions | Must match collection vectors | Must match schema vector field |
| Metric in example | Cosine is default when Spring AI creates the collection | `COSINE` |
| Spring AI default index | HNSW | IVF_FLAT |
| Schema initialization | `initialize-schema` defaults to `false` | `initialize-schema` defaults to `false` |
| Partition scope | No equivalent partition property in basic configuration | `partition-name` can restrict insert, delete, and search |

Qdrant recommends creating collections beforehand with appropriate dimensions and settings; if absent and schema initialization is enabled, the adapter can create a collection with cosine similarity. Milvus requires a matching collection schema; Spring AI's default configuration uses `IVF_FLAT`, `COSINE`, 1,536 dimensions, and index parameter `nlist=1024`.

In production, manage schemas/indexes via migrations or controlled deployment workflows and set `initialize-schema: false`. Never let multiple application instances concurrently create or alter schemas unexpectedly.

### Declaring Two Explicit Beans for Simultaneous Benchmarking

If an application needs to write to and search both backends in the same process, register two distinctly named beans. The example below illustrates manual configuration; `QdrantClient`, `MilvusServiceClient`, and `EmbeddingModel` must be configured separately in the Spring context.

```java
import io.milvus.client.MilvusServiceClient;
import io.milvus.param.IndexType;
import io.milvus.param.MetricType;
import io.qdrant.client.QdrantClient;
import org.springframework.ai.embedding.EmbeddingModel;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.ai.vectorstore.milvus.MilvusVectorStore;
import org.springframework.ai.vectorstore.qdrant.QdrantVectorStore;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class DualVectorStoreConfiguration {

    @Bean("qdrantVectorStore")
    VectorStore qdrantVectorStore(
        QdrantClient qdrantClient,
        EmbeddingModel embeddingModel
    ) {
        return QdrantVectorStore.builder(qdrantClient, embeddingModel)
            .collectionName("knowledge-qdrant")
            .initializeSchema(true)
            .build();
    }

    @Bean("milvusVectorStore")
    VectorStore milvusVectorStore(
        MilvusServiceClient milvusClient,
        EmbeddingModel embeddingModel
    ) {
        return MilvusVectorStore.builder(milvusClient, embeddingModel)
            .databaseName("default")
            .collectionName("knowledge-milvus")
            .embeddingDimension(1536)
            .metricType(MetricType.COSINE)
            .indexType(IndexType.IVF_FLAT)
            .autoId(false)
            .initializeSchema(true)
            .build();
    }
}
```

Enum names and builder settings must match your exact starter version. For existing collections, set `initializeSchema(false)` and verify that the existing schema matches `content-field-name`, `metadata-field-name`, ID field, vector field, and dimensions.

## 3. Preparing an Identical Dataset for Comparison

A meaningful comparison must hold input variables constant:

- Identical text content and identical chunk ordering.
- Identical `EmbeddingModel`, model revision, dimensions, and embedding configuration.
- Identical metadata, especially `tenant_id`, `source_id`, `language`, and `document_version`.
- Identical distance metric, `topK`, threshold, and filter conditions.
- Identical query set and verified data-readiness point in time.

Each chunk needs a stable ID. For example, use UUIDs to satisfy both Qdrant point IDs and the `VARCHAR` primary key created by Spring AI Milvus's default schema (max length 36 characters):

```java
import java.util.List;
import java.util.Map;

import org.springframework.ai.document.Document;

List<Document> documents = List.of(
    Document.builder()
        .id("550e8400-e29b-41d4-a716-446655440000")
        .text("Customers can request a refund within 30 days from the payment date.")
        .metadata(Map.of(
            "tenant_id", "tenant-a",
            "source_id", "refund-policy-2026",
            "language", "en",
            "document_version", "2026-01",
            "chunk_index", 1
        ))
        .build(),
    Document.builder()
        .id("550e8400-e29b-41d4-a716-446655440001")
        .text("Refund requests must include the transaction ID and refund reason.")
        .metadata(Map.of(
            "tenant_id", "tenant-a",
            "source_id", "refund-policy-2026",
            "language", "en",
            "document_version", "2026-01",
            "chunk_index", 2
        ))
        .build()
);
```

Qdrant supports UUID or 64-bit unsigned integer point IDs. Milvus supports `VARCHAR` or `INT64` primary keys; Spring AI Milvus's default schema uses `VARCHAR` for document IDs with `auto-id=false`. If `auto-id` is enabled, the adapter does not send application-supplied IDs on insert, making it unsuitable for comparisons that require matching IDs across both backends.

## 4. Writing the Same Documents to Qdrant and Milvus

Once both beans are available, they can accept the same `Document` list:

```java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.stereotype.Service;

@Service
public class DualVectorStoreWriter {

    private final VectorStore qdrant;
    private final VectorStore milvus;

    public DualVectorStoreWriter(
        @Qualifier("qdrantVectorStore") VectorStore qdrant,
        @Qualifier("milvusVectorStore") VectorStore milvus
    ) {
        this.qdrant = qdrant;
        this.milvus = milvus;
    }

    public void writeToBoth(List<Document> documents) {
        qdrant.add(documents);
        milvus.add(documents);
    }
}
```

`add(...)` is a shared API, but it does not establish a distributed transaction across Qdrant and Milvus. If Qdrant succeeds and Milvus fails, the two collections diverge. Production ingestion should record outcomes per backend, use resumable outboxes/jobs, and run reconciliation to detect documents missing on one side.

### Critical Differences in Repeated Writes and IDs

| Scenario | Qdrant | Milvus with Spring AI |
|---|---|---|
| Writing new points/entities | Upserts point or inserts new point | `MilvusVectorStore.add(...)` calls an insert operation |
| Writing the same ID again | Qdrant upsert overwrites the existing point; point operations are idempotent | `MilvusVectorStore.doAdd(...)` calls `milvusClient.insert(...)`; native Milvus insert does not check for duplicate primary keys |
| Retrying after timeout | Can safely resend the same ID to reach the desired final state | Do not blindly retry `add(...)` with the same ID without confirming whether the prior insert succeeded; duplicate PKs can create multiple entities |
| Updating an existing record | Upserting the same ID replaces the point; partial payload/vector updates are also available | Use native Milvus `upsert` if primary-key update semantics are required; do not assume `VectorStore.add(...)` is an upsert |

Qdrant documents its point write APIs as idempotent: resending the same ID overwrites the point. By contrast, Milvus distinguishes `insert` from `upsert`; standard `insert` does not deduplicate primary keys and can create duplicate-ID entities. Spring AI's `MilvusVectorStore.doAdd(...)` source calls `milvusClient.insert(...)`. Hence, the exact same `vectorStore.add(...)` call does not carry identical repeated-write semantics across both backends.

If you need to update content in Milvus, use native Milvus `upsert` via an appropriate client or implement a controlled delete-then-insert workflow. Delete-then-insert is non-atomic and can create a temporary data gap; for critical data, write to a new generation/collection and switch traffic after verification. Native Milvus upsert supports override mode and, since Milvus 2.6.2, merge mode for field-level updates under supported conditions.

## 5. Searching with the Same SearchRequest

With the same query, `topK`, threshold, and metadata filter, both backends can use the shared API:

```java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.ai.vectorstore.filter.FilterExpressionBuilder;

public record SearchComparison(
    List<Document> qdrantResults,
    List<Document> milvusResults
) {
}

public class DualVectorStoreSearch {

    private final VectorStore qdrant;
    private final VectorStore milvus;

    public DualVectorStoreSearch(
        @org.springframework.beans.factory.annotation.Qualifier("qdrantVectorStore") VectorStore qdrant,
        @org.springframework.beans.factory.annotation.Qualifier("milvusVectorStore") VectorStore milvus
    ) {
        this.qdrant = qdrant;
        this.milvus = milvus;
    }

    public SearchComparison searchBoth(String question, String tenantId) {
        FilterExpressionBuilder b = new FilterExpressionBuilder();
        var filter = b.and(
            b.eq("tenant_id", tenantId),
            b.eq("language", "en")
        ).build();

        SearchRequest request = SearchRequest.builder()
            .query(question)
            .topK(10)
            .similarityThreshold(0.70)
            .filterExpression(filter)
            .build();

        List<Document> qdrantResults = qdrant.similaritySearch(request);
        List<Document> milvusResults = milvus.similaritySearch(request);

        return new SearchComparison(qdrantResults, milvusResults);
    }
}
```

`FilterExpressionBuilder` constructs a portable filter. Spring AI translates that expression into each backend's native filter. Given identical metadata and conditions, both stores restrict search to the corresponding `tenant_id` and `language` scope.

Do not compare result text alone. Preserve IDs, ranks, and scores to evaluate whether both backends return the same relevant chunks. Metrics and adapters may follow different scoring conventions; never compare raw scores across backends without confirming identical metrics and score normalization.

## 6. Differences in Algorithms and Search Parameters

Spring AI 2.1.0 ships with different defaults:

| Property | Qdrant | Milvus |
|---|---|---|
| Default vector index | HNSW | IVF_FLAT |
| Default metric | Cosine | COSINE |
| Notable query parameters | HNSW search parameters, filter, and score threshold | `nprobe` for IVF_FLAT, metric, and native filter expression |
| Metadata filter | Qdrant payload filter | Milvus scalar/JSON filter expression |

### Qdrant

Qdrant uses HNSW for vector search. Payload filters combine metadata predicates with vector queries. Spring AI translates `Filter.Expression` into Qdrant's native filter structure.

Portable filter example:

```java
var filter = new FilterExpressionBuilder().and(
    new FilterExpressionBuilder().eq("tenant_id", "tenant-a"),
    new FilterExpressionBuilder().eq("status", "published")
).build();

SearchRequest request = SearchRequest.builder()
    .query("Refund eligibility conditions")
    .topK(10)
    .filterExpression(filter)
    .build();
```

When Qdrant-specific capabilities are needed, retrieve `QdrantClient` via `QdrantVectorStore.getNativeClient()` and supply native parameters. Avoid leaking native logic into business services if the common API already meets requirements.

### Milvus

Milvus defaults to `IVF_FLAT` in Spring AI 2.1.0 configuration. With `IVF_FLAT`, `nprobe` determines how many clusters are scanned during search. The default value of 1 can result in low recall or even miss relevant matches on some workloads. Tune `nprobe` based on your dataset and latency targets.

Spring AI provides `MilvusSearchRequest` to pass backend-specific parameters:

```java
import org.springframework.ai.vectorstore.milvus.MilvusSearchRequest;

MilvusSearchRequest request = MilvusSearchRequest.milvusBuilder()
    .query("Refund eligibility conditions")
    .topK(10)
    .similarityThreshold(0.70)
    .filterExpression("language == 'en'")
    .searchParamsJson("{\"nprobe\":64}")
    .build();

List<Document> results = milvus.similaritySearch(request);
```

`searchParamsJson` holds native index parameters; `nprobe=64` is illustrative only. Choose it based on `nlist`, collection size, and benchmarks. `MilvusSearchRequest.nativeExpression(...)` can override `filterExpression(...)` if both are set, so avoid setting both filter modes simultaneously unless intentional.

Native Milvus defaults to `Bounded` consistency for search/query. In the `MilvusVectorStore` implementation referenced in current Spring AI source, `doSimilaritySearch(...)` explicitly sets `ConsistencyLevelEnum.STRONG` on the request. This is a difference between native server defaults and adapter behavior; when upgrading or pinning Spring AI versions, check the exact version's source/API before relying on read-after-write or read-after-delete guarantees.

Milvus also supports partitions. Spring AI provides `partition-name` to scope inserts, deletes, and searches to an existing partition. If using partitions in comparisons, ensure both the benchmark dataset and queries target the exact same partition.

## 7. Deleting by ID and Metadata Filter

Spring AI's shared API lets both backends share deletion logic:

```java
import java.util.List;

import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.ai.vectorstore.filter.FilterExpressionBuilder;

public class DualVectorStoreDeletion {

    private final VectorStore qdrant;
    private final VectorStore milvus;

    public DualVectorStoreDeletion(VectorStore qdrant, VectorStore milvus) {
        this.qdrant = qdrant;
        this.milvus = milvus;
    }

    public void deleteByIds(List<String> documentIds) {
        qdrant.delete(documentIds);
        milvus.delete(documentIds);
    }

    public void deleteVersion(String tenantId, String sourceId, String version) {
        FilterExpressionBuilder b = new FilterExpressionBuilder();
        var filter = b.and(
            b.eq("tenant_id", tenantId),
            b.and(
                b.eq("source_id", sourceId),
                b.eq("document_version", version)
            )
        ).build();

        qdrant.delete(filter);
        milvus.delete(filter);
    }
}
```

In production systems, `tenantId`, `sourceId`, and `version` must come from an authenticated and authorized context. Never accept arbitrary delete filters from clients. Before running broad filter-based deletes, count or list the target scope, write an audit log, and require an appropriate business confirmation step.

### Native Deletion in Qdrant

Qdrant supports deleting points by ID list or payload filter. A delete request may return `acknowledged` before the operation completes. In the native Qdrant API, `wait=true` waits until the operation finishes; `wait=false` only confirms the server received the request. If a workflow searches immediately after deletion and must confirm points are gone, check operation status or wait for completion.

### Native Deletion in Milvus

Milvus supports deleting entities by primary key or filter expression, optionally scoped to a partition. The delete result returns the count of entities marked for deletion. Because Milvus is distributed, visibility of changes in subsequent searches depends on the query's consistency level.

Milvus supports `Strong`, `Session`, `Bounded`, and `Eventually`. `Strong` reads the latest data at potential latency cost; `Session` guarantees read-your-writes within the same session; `Bounded` allows bounded visibility delay; `Eventually` prioritizes speed and accepts older data. Native Milvus defaults to `Bounded`, whereas the referenced Spring AI implementation sets `Strong` for similarity search queries. When strict read-after-delete is required, always verify your exact adapter version, native operation consistency, and mutation completion status.

## 8. Same Operation, Different Behavior: Comparison Table

| Operation | Qdrant | Milvus | Comparison Implications |
|---|---|---|---|
| Write document | Point with ID, vector, payload | Entity with primary key, content, metadata, vector | Same text, different schema structures |
| Repeat write with same ID | Upsert point overwrites same ID; point API is idempotent | Spring AI `add` calls insert; Milvus insert does not automatically reject duplicate primary keys | Retrying `add` is safer in Qdrant; Milvus needs explicit upsert/dedup |
| Search | HNSW, Cosine default, payload filter | IVF_FLAT, COSINE default, scalar/JSON filter, and `nprobe` | Requires independent index/parameter tuning to achieve equal target recall |
| Metadata filtering | Qdrant filter expression over payload | Milvus filter expression over fields/JSON metadata | Portable filters are convenient, though native expressions differ |
| Delete by ID | Delete points by ID list | Delete entities by primary key expression | IDs must match schema type and namespace |
| Delete by filter | Delete points by payload filter | Delete entities by filter expression | Apply identical business predicates and tenant scope |
| Visibility after write/delete | Write operations may be asynchronous; `wait=true` waits for completion | Depends on consistency level and timestamp | Do not measure search latency until both backends reach equivalent data state |
| Partitioning | Collection/shard and payload filters | Collection/partition | Milvus exposes a direct partition property in the adapter; Qdrant uses collection/filter/shard strategies |

## 9. Benchmarking Workflow on the Same Dataset

An evaluation workflow can be broken into these steps:

1. **Prepare a canonical dataset:** read source documents, chunk once, assign stable IDs, metadata, and chunking version.
2. **Create two separate collections:** Qdrant and Milvus use identical embedding dimensions, metrics, and logical schemas.
3. **Ingest data:** write the exact same document list to both stores, tracking success and error counts separately.
4. **Confirm searchability:** wait for Qdrant operations to complete if needed; choose matching consistency in Milvus.
5. **Run identical queries:** keep questions, `topK`, thresholds, and metadata filters identical.
6. **Record results:** capture IDs, ranks, scores, result counts, and latencies from each backend.
7. **Test deletions:** delete by ID and by version filter; verify data disappears under the required consistency level.
8. **Test repeated writes:** resend the same ID to observe Qdrant overwrite vs. Milvus insert/upsert behavior.

```mermaid
flowchart TD
    A[Canonical source documents] --> B[Chunk once + stable IDs]
    B --> C[Shared metadata and embeddings config]
    C --> D[Write to Qdrant collection]
    C --> E[Write to Milvus collection]
    D --> F[Wait / verify visibility]
    E --> G[Choose consistency / verify visibility]
    F --> H[Run identical query set]
    G --> H
    H --> I[Compare IDs, ranking, recall and latency]
    I --> J[Delete same IDs/filter]
    J --> K[Verify read-after-delete]
```

Never benchmark by ingesting into one store and feeding that store's outputs into the second store. Both backends must receive identical text, IDs, metadata, and embedding profiles. If sharing an `EmbeddingModel` across both adapters, document and query embeddings stay consistent; if benchmarking with native precomputed vectors, ensure the exact same float arrays are sent to both backends.

## 10. Evaluating Quality and Performance

Never declare a winner from the timing of a single query. Measure result quality, latency, write performance, and update/delete behavior together.

| Metric | How to Measure | Meaning |
|---|---|---|
| Recall@K | Compare top-K IDs against a ground-truth reference set | How well relevant documents are retained |
| Precision@K | Fraction of top-K results that are genuinely relevant | Accuracy of the returned list |
| MRR / nDCG | Evaluate ranking positions of relevant results | Ranking quality |
| P50/P95 latency | Measure repeatedly with identical queries and concurrency | Typical latency and tail latency |
| Throughput | Queries per second under representative load | Concurrent serving capacity |
| Ingestion throughput | Documents/tokens written per second | Data loading speed |
| Update/retry correctness | Re-write the same ID and inspect record count | Correctness under retries or updates |
| Delete visibility | Time from delete confirmation until search stops returning deleted data | Read-after-delete behavior |
| Resource usage | CPU, RAM, index size, and network | Operational cost |

With Milvus `IVF_FLAT`, test multiple `nprobe` values to map the recall-vs-latency trade-off. With Qdrant, keep HNSW configuration and search parameters aligned. If comparing out-of-the-box defaults, state clearly that the two backends use different index types; for a fair comparison at a fixed recall target, tune each backend to the same Recall@K first, then compare latency and resource usage.

## 11. Common Issues and Troubleshooting

| Symptom | Cause | Resolution |
|---|---|---|
| Qdrant has clean data while Milvus has duplicates | Retrying `MilvusVectorStore.add(...)` calls insert with an existing primary key | Use native upsert or dedup/versioning; never assume `add` is an upsert |
| Milvus write completes but search misses data | Consistency level, collection load state, or query timestamp | Use `Strong`/`Session` for read-your-writes and verify collection is loaded |
| Qdrant returns ack yet point is unsearchable | Write operation still pending because `wait=false` | Wait for operation completion or use `wait=true` when immediate visibility is needed |
| Milvus returns few results despite populated collection | `IVF_FLAT` `nprobe` too low | Tune `searchParamsJson` and measure recall |
| Results diverge sharply between stores | Mismatched metric, dimensions, metadata, IDs, or embedding model | Re-verify canonical dataset and configuration before benchmarking |
| Filter-based delete removes too much data | Missing tenant/source/version condition or wrong filter type | Scope filters explicitly, count before deleting, and audit operations |
| Qdrant rejects ID | ID is neither a valid UUID nor an unsigned 64-bit integer | Use standard UUIDs or supported integer IDs |
| Milvus rejects ID | Primary key type mismatches schema or exceeds max length | Check `VARCHAR`/`INT64`, `auto-id`, and length limits |
| Integer metadata reads back with wrong type | Milvus Gson deserializes integers as `Long` and decimals as `Double` | Read as `Number` or `Long` instead of hard-casting to `Double` |
| Stores drift out of sync after one backend fails | No distributed transaction across two databases | Track per-backend status and run reconciliation |

## 12. Implementation and Comparison Checklist

- [ ] Separate collections created and schemas match the embedding model.
- [ ] Identical model revision, dimensions, metric, and preprocessing.
- [ ] Identical chunk text, metadata, and stable logical IDs.
- [ ] Milvus uses `auto-id=false` when matching IDs must be preserved across both backends.
- [ ] Verified `add` and repeated-write semantics on your exact adapter version.
- [ ] Clear idempotency or upsert strategy for retries.
- [ ] Identical `SearchRequest`, query set, `topK`, threshold, and filters during benchmarks.
- [ ] Tuned Milvus `nprobe` and Qdrant search parameters.
- [ ] Verified write visibility before measuring search latency.
- [ ] Deletions safely scoped by ID or metadata filter.
- [ ] Verified read-after-delete under required consistency guarantees.
- [ ] Reconciliation process in place if one backend fails a write/delete.
- [ ] Measured Recall@K, Precision@K, MRR/nDCG, P50/P95, throughput, and resource usage.
- [ ] Re-checked entity/point counts after repeated writes and deletions.

Qdrant and Milvus can be used behind the same `VectorStore` API, yet their repeated-write semantics, indexing algorithms, search parameters, and post-update visibility differ. A fair comparison starts with an identical canonical dataset and embedding configuration, followed by isolating each backend's native behavior. In particular, never treat `add(...)` as an identical upsert contract: Qdrant writes points by ID with overwrite/idempotent semantics, whereas `MilvusVectorStore.add(...)` in current Spring AI calls insert, requiring explicit retry and update design.

## 13. References

- [Spring AI 2.1.0 — Qdrant Vector Store](https://docs.spring.io/spring-ai/reference/api/vectordbs/qdrant.html): starter, collection configuration, metadata filters, native client, and upsert.
- [Spring AI 2.1.0 — Milvus Vector Store](https://docs.spring.io/spring-ai/reference/api/vectordbs/milvus.html): starter, schema, `MilvusSearchRequest`, metadata filters, `nprobe`, partitions, and properties.
- [Spring AI — VectorStore API](https://docs.spring.io/spring-ai/reference/api/vectordbs.html): common abstraction for add, similarity search, and delete by ID/filter.
- [Spring AI — QdrantVectorStore API 2.1.x](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/vectorstore/qdrant/QdrantVectorStore.html): add, delete, similarity search, and upsert with precomputed embeddings.
- [Spring AI — MilvusVectorStore API 2.1.x](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/vectorstore/milvus/MilvusVectorStore.html): builder, collection, partition, index, metric, and VectorStore operations.
- [Qdrant — Points](https://qdrant.tech/documentation/manage-data/points/): point IDs, upsert, idempotency, delete, and wait semantics.
- [Qdrant — Query Points API](https://api.qdrant.tech/api-reference/search/query-points): vector query, filters, score threshold, and limit.
- [Milvus — Insert Entities](https://milvus.io/docs/insert-update-delete.md): insert semantics and duplicate primary key handling.
- [Milvus — Upsert Entities](https://milvus.io/docs/upsert-entities.md): override/merge upsert and version-dependent constraints.
- [Milvus — Delete Entities](https://milvus.io/docs/delete-entities.md): deleting by primary key, filter, and partition.
- [Milvus — Consistency](https://milvus.io/docs/consistency.md): Strong, Session, Bounded, and Eventually.
- [Milvus — Primary Field & AutoID](https://milvus.io/docs/primary-field.md): primary key types, manual IDs, and AutoID.
- [Spring AI MilvusVectorStore source](https://github.com/spring-projects/spring-ai/blob/main/vector-stores/spring-ai-milvus-store/src/main/java/org/springframework/ai/vectorstore/milvus/MilvusVectorStore.java): `doAdd`, `doDelete`, and `doSimilaritySearch` implementation.
