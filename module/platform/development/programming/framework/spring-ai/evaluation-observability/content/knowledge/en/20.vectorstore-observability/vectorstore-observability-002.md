# Identifying Storage Systems, Collections, and Namespaces

> **Chapter:** VectorStore Observability  
> **Module:** `SPRING_AI_EVALUATION_OBSERVABILITY` — evaluating Spring AI application quality using datasets, relevance, fact checking, and RAG/tool-calling testing; using metrics, traces, cost, and latency to pinpoint root causes of regressions across prompt, model, and pipeline versions.

## Learning Objectives

After completing this lesson, you will be able to:

1. Distinguish **vector storage system**, **collection/index/table**, **namespace/partition**, and **logical store role** in a Spring AI application.
2. Understand observation attributes `db.system`, `db.collection.name`, `db.namespace`, and `db.operation.name`: when they appear, how to use them, and what cannot be inferred from them.
3. Design a versioned store identity set to accurately trace RAG sources across index, embedding model, collection, and pipeline changes.
4. Use Micrometer Observation with Spring AI VectorStore to observe query operations without duplicating metrics or placing tenant names, customer IDs, and query text into high-cardinality labels.
5. Separate **wrong collection/namespace routing errors** from backend errors, retrieval relevance errors, or model answer generation errors.
6. Build datasets, checklists, and dashboards to verify correctness of multi-store, multi-tenant, migration, and prompt/model version queries.

## 1. Why Does VectorStore Identity Matter in Observability?

Suppose a Spring AI assistant handles two groups of questions:

- **Refund policies:** searches documents in the `policy-search` store.
- **Order operations guides:** searches documents in the `operations-search` store.

Both stores might run on PGvector in different collections/tables, or one might use PGvector while the other uses Qdrant. A user asks: "How long does it take to process a refund?" The query executes fast and throws no errors, yet the results come from the operations guide documents, and ChatModel answers incorrectly.

If the dashboard only reports "VectorStore query success, 36 ms", the engineering team cannot easily tell:

- Was the **right storage system** called?
- Did the application route to the **right collection**?
- Was the namespace/partition within the **authorized scope**?
- Is it searching the **new index version** or an old index?
- Is the embedding model used for the query vector compatible with stored vectors?
- Did the failure occur in query, rerank, prompt assembly, or generation?

Therefore, observing VectorStore requires knowing **"which dataset is being operated on"**, not just **"whether the operation was fast and succeeded"**.

### 1.1. Three Layers of Identity to Recognize

| Layer | Question | Example | Significance |
|---|---|---|---|
| **Storage system** (*backend/system*) | Which technology backs VectorStore? | PGvector, Qdrant, Redis, Elasticsearch | Classifies latency, capabilities, errors, and configuration by backend |
| **Collection/index/table** | Which container holds the vector data? | `policy_chunks_v3`, `operations_guide_v2` | Distinguishes separate corpora or index generations |
| **Namespace/partition** | Within what scope is data partitioned/named? | `support`, `region-apac`, or an actual backend namespace | Distinguishes a routing or partitioning layer if supported by the backend |

Beyond these three layers, the application needs a **stable logical identifier** such as `policy-search` or `order-knowledge`. Physical names may change from `policy_chunks_v3` to `policy_chunks_v4` during reindexing, while the "policy store" role remains constant.

### 1.2. Multi-VectorStore Flow

```mermaid
flowchart TD
    A["Question + access context"] --> B["Routing policy"]
    B -->|"Policy"| C["Logical role: policy-search"]
    B -->|"Operations"| D["Logical role: operations-search"]
    C --> E["PGvector / policy_chunks_v3"]
    D --> F["Qdrant / operations_guide_v2"]
    E --> G["Retrieved candidates"]
    F --> G
    G --> H["Rerank + access filter"]
    H --> I["Provided RAG context"]
    I --> J["ChatModel answer"]
    C --> K["VectorStore observation"]
    D --> K
    K --> L["Metrics + traces + store lineage"]
    J --> L
```

In practice, **access filters must be enforced before unauthorized data ever leaves the security boundary**, rather than waiting until a post-retrieval rerank check. The diagram separates processing layers for learning clarity; it does not imply authorization can be applied only after retrieval.

## 2. Spring AI Observation Attributes

Spring AI integrates Micrometer to observe VectorStore operations. The observation name for vector operations documented in the reference guide is:

```text
db.vector.client.operation
```

The value of `db.operation.name` is typically `add`, `upsert`, `delete`, or `query`. For example, the Java method `similaritySearch(...)` maps to the `query` observation operation.

### 2.1. Low-Cardinality and High-Cardinality

| Key | Group | Interpretation |
|---|---|---|
| `db.operation.name` | Low cardinality | Operation `add`, `query`, `delete`, `upsert` |
| `db.system` | Low cardinality | Vector storage technology family recorded by instrumentation |
| `spring.ai.kind` | Low cardinality | Spring AI component category, such as VectorStore |
| `db.collection.name` | High cardinality | Collection/index/table name if provided by the implementation |
| `db.namespace` | High cardinality | Namespace or scope identifier if provided by the implementation |

**Low cardinality** means the tag's value set is relatively small and stable, making it suitable for aggregating timers and counters. **High cardinality** refers to attributes that can produce many values: they are typically better suited to storage-controlled spans/traces and should not be automatically turned into metric tags.

Backends represent collections and namespaces differently. Therefore:

- Do not assume `db.collection.name` and `db.namespace` are **always present**.
- Do not assume these two keys **mean the same thing** across all backends.
- Do not infer collection names from the question, Java bean name, or data source path.
- Do not write real tenant names into metric labels simply because the application calls it a "namespace".
- Confirm the actual attributes exported by the Spring AI version and VectorStore implementation in use.

### 2.2. An Illustrative Observation Span

```text
name: db.vector.client.operation
attributes:
  db.operation.name: query
  db.system: pg_vector
  spring.ai.kind: vector_store
  db.collection.name: policy_chunks_v3
  db.namespace: support
duration: 41 ms
```

This is an **illustrative example**, not an actual trace measured from a project. With another VectorStore, you might only see `db.system` and `db.operation.name`. Values and storage system names are supplied by instrumentation; for instance, `pg_vector` does not mean you should rewrite every backend name to match an imagined standard table.

### 2.3. Attributes Are Not Security Mechanisms

A span recording `db.namespace = tenant-A` **does not prove** all queries were properly filtered to tenant A. It only states that a namespace attribute was attached to the observation by the implementation. If the actual filter omits the tenant condition or credentials have broader data access, data leakage risks still remain.

**Telemetry is observational evidence, not an authorization barrier.** Enforcement must happen at the API/service layer, backend configuration, credentials, collection/partition policies, and trusted filters.

## 3. "Collection" and "Namespace" Do Not Mean the Same Thing Across Backends

Vector storage systems model data organization using different concepts. The following table guides design; it is not an automatic mapping table for telemetry values:

| Technology | Common Physical Concepts | Points to Note |
|---|---|---|
| **PostgreSQL + pgvector** | Database, schema, table, vector column, and index | An application "collection" may correspond to a table; schema/database is not automatically `db.namespace` |
| **Qdrant** | Collection, point, payload/filter; optional partition/sharding mechanisms | Collection is the primary container; tenant partitioning via payload/tenant indexes requires explicit design |
| **Redis** | Keyspace, index/schema used for vector search | Not every Redis index maps to a namespace under one uniform convention |
| **Elasticsearch/OpenSearch** | Index, alias, mapping, tenant filter/routing | An alias can point to multiple indexes; record the actual version during migrations |
| **Pinecone** | Index and namespace within an index | Namespace has clearer native semantics than in some other backends |
| **Chroma** | Collection and metadata | Collection name alone does not guarantee user permission isolation |

A **namespace** is sometimes a first-class concept in the backend API, sometimes only a logical name in application config, and sometimes completely unsupported. Avoid "inventing a namespace" in tracing and treating it as a guarantee of physical partitioning.

### 3.1. Distinguishing Physical Name, Alias, and Logical Role

Suppose:

```text
Logical role         = policy-search
Backend family       = pg_vector
Collection alias     = support-policy-active
Physical table       = policy_chunks_v4
Namespace concept    = support
Embedding model      = embedding-model-b
Index version        = policy-index-v4
```

When upgrading an index from v3 to v4, `policy-search` and `support-policy-active` can stay unchanged while swapping the mapping to the physical table/index. For A/B comparisons, **recording only the alias is insufficient**: an alias can switch targets at runtime.

Capture the **runtime mapping** with the routing/index version actually used. If the backend manages aliases differently, record the corresponding identifiers such as index ID, table schema version, vector collection version, or snapshot/commit ID.

### 3.2. Three Reasons Store Identity Is Wrong While the Query Still Succeeds

1. **Wrong role routing:** a refund question goes to the operations store; the query is fast, but the content is irrelevant.
2. **Alias switched to a new index:** candidate B searches v4 while baseline A used v3; retrieval scores shift even though prompt/model stayed identical.
3. **Wrong filter or namespace:** the query succeeds, yet searches an empty set, a stale set, or a set containing unauthorized data.

Thus, accurate diagnosis requires storing at least `storeRole`, backend, actual collection/alias, partition strategy, `indexVersion`, and the retrieved source records.

## 4. Designing an Application Identity Model

A large application should maintain a dedicated **identity manifest** rather than guessing from bean names or a single label.

### 4.1. Fields to Consider

| Field | Example | Purpose |
|---|---|---|
| `storeRole` | `policy-search` | Stable logical identifier, usable for metric aggregation if role count is finite |
| `backendFamily` | `pg_vector` | Infrastructure/technology classification |
| `deploymentEnv` | `staging` | Distinguishes environments; prevents mixing test/prod results |
| `collectionAlias` | `support-policy-active` | Application routing name |
| `physicalCollectionRef` | `policy_chunks_v4` | Proof of querying the right data generation |
| `namespaceRef` | `support` | Actual partition/namespace if applicable |
| `tenantPartitionStrategy` | `metadata-filter` | Explains the scoping mechanism |
| `indexVersion` | `policy-index-v4` | Compares reindexing and migrations |
| `embeddingModelVersion` | `embedding-model-b` | Detects vector space changes |
| `embeddingDimension` | `1536` | Detects incompatible configurations |
| `sourceSnapshotVersion` | `policy-corpus-v8` | Tracks whether source data is unchanged or updated |
| `routingPolicyVersion` | `rag-router-v3` | Explains why a question was routed to this store |

**Not every field is suitable as a metric tag.** `storeRole` typically has few values and is safer; `physicalCollectionRef`, `namespaceRef`, or specific tenants should live in access-controlled traces/evidence stores depending on sensitivity.

### 4.2. Illustrative Identity Manifest

```yaml
identitySchemaVersion: vectorstore-identity-v1
environment: staging
stores:
  - storeRole: policy-search
    backendFamily: pg_vector
    collectionAlias: support-policy-active
    physicalCollectionRef: policy_chunks_v4
    namespaceRef: support
    tenantPartitionStrategy: metadata-filter
    indexVersion: policy-index-v4
    sourceSnapshotVersion: policy-corpus-v8
    embedding:
      modelVersion: embedding-model-b
      dimension: 1536

  - storeRole: operations-search
    backendFamily: qdrant
    collectionAlias: operations-active
    physicalCollectionRef: operations_guide_v2
    namespaceRef: null
    tenantPartitionStrategy: payload-filter
    indexVersion: operations-index-v2
    sourceSnapshotVersion: operations-corpus-v5
    embedding:
      modelVersion: embedding-model-b
      dimension: 1536
```

This is a **lesson-proposed schema**, not a native Spring AI configuration file. A value of `namespaceRef: null` can be accurate when the backend lacks an independent namespace; do not invent arbitrary strings just to fill every field.

### 4.3. Binding Identity to a Query Turn

```json
{
  "runId": "rag-run-018",
  "caseId": "refund-018",
  "routingPolicyVersion": "rag-router-v3",
  "storeRole": "policy-search",
  "backendFamily": "pg_vector",
  "collectionAlias": "support-policy-active",
  "physicalCollectionRef": "policy_chunks_v4",
  "namespaceRef": "support",
  "indexVersion": "policy-index-v4",
  "embeddingModelVersion": "embedding-model-b",
  "sourceSnapshotVersion": "policy-corpus-v8",
  "queryTopK": 5,
  "returnedCount": 3,
  "traceId": "example-trace-id"
}
```

This is an **illustrative application record**. Version fields must come from deployment manifests, client config, index management outputs, or trusted backend metadata — never ask ChatModel to fill them into an answer and treat them as operational evidence.

## 5. Boundary Between Telemetry and Multi-Tenant Security

In multi-organization systems sharing a vector store, a dataset may be partitioned via:

- **Dedicated databases or credentials** per tenant.
- **Dedicated collections/indexes** per tenant or tenant group.
- **Backend-supported dedicated namespaces**.
- **Metadata filters** by tenant across shared documents.
- **Multi-layered combinations**: physical routing plus document-level access filtering.

Each approach carries different operational benefits and security limits. What matters is **separating observability identifiers from authorization enforcement mechanisms**.

### 5.1. Unauthorized Query Example

Suppose the `policy-search` store holds:

| Document | Tenant | Content |
|---|---|---|
| `doc-a1` | `tenant-A` | Tenant A's private contract policy |
| `doc-b1` | `tenant-B` | Tenant B's private contract policy |

A user in tenant A asks a question semantically closer to `doc-b1` than `doc-a1`. If `similaritySearch` omits the permission filter and returns `doc-b1`, having the trace record "namespace support" **does nothing to prevent data leakage**.

To stay safe:

1. Verify the tenant from the **security context**, never from prompts or LLM-inferred tool arguments.
2. Use trusted credentials/collections/namespaces and filters matching your architecture.
3. Also validate returned results before turning them into RAG context; apply independent document read policies when needed.
4. Maintain tests proving tenant A cannot retrieve tenant B's documents, even when B's semantic score is higher.
5. Never use "did not see document B in topK this time" as sole proof that permissions always hold.

### 5.2. Cardinality Can Become a Security and Cost Risk

Avoid adding tags like:

```text
db.collection.name = customer-473293-private-index
db.namespace = tenant-acme-legal-2026
user.id = 3c1f...
query.text = "Customer contract number ..."
```

to every time series. With thousands of tenants and millions of queries, label combinations explode, consuming metrics system RAM/storage; collection/namespace names and queries can also leak sensitive data.

Instead:

- Metric tags: `store.role = policy-search`, `backend.family = pg_vector`, `operation = query`, `environment = staging` when value sets are controlled.
- Necessary trace attributes: physical collection, namespace, or alias **only if permitted to record**, redacted if needed.
- ACL-protected evidence records: routing details, snapshots, document IDs, and actual queries/filters for evaluation.
- Per-tenant reporting: aggregated in an access-controlled analytics store rather than creating Prometheus series per user/individual ID.

## 6. Java: Attaching Logical Identity Without Duplicating Observations

Spring AI already provides observations for VectorStore calls. Applications typically only need a **workflow-level span** and a cardinality-bounded business metric rather than creating a second timer named `db.vector.client.operation`.

### 6.1. Versioned Identity Model

```java
import java.util.Objects;

public record VectorStoreIdentity(
        String storeRole,
        String backendFamily,
        String collectionAlias,
        String physicalCollectionRef,
        String namespaceRef,
        String indexVersion,
        String embeddingModelVersion) {

    public VectorStoreIdentity {
        if (storeRole == null || storeRole.isBlank()
                || backendFamily == null || backendFamily.isBlank()
                || indexVersion == null || indexVersion.isBlank()) {
            throw new IllegalArgumentException(
                    "Missing storeRole/backendFamily/indexVersion");
        }
        // This information must come from trusted configuration.
        Objects.requireNonNull(collectionAlias);
        Objects.requireNonNull(physicalCollectionRef);
        Objects.requireNonNull(embeddingModelVersion);
        // namespaceRef may be null if the backend has no namespace.
    }
}
```

`collectionAlias` and `physicalCollectionRef` may differ during migrations; do not treat them as the same value. In real deployment configurations, verify they exist and are accessible before serving traffic.

### 6.2. Query-Observing Service

```java
import java.util.List;
import java.util.Objects;

import io.micrometer.core.instrument.DistributionSummary;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;
import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;

public final class IdentityAwareRetrieval {
    private final VectorStore vectorStore;
    private final ObservationRegistry observationRegistry;
    private final DistributionSummary retrievedDocuments;
    private final VectorStoreIdentity identity;

    public IdentityAwareRetrieval(
            VectorStore vectorStore,
            ObservationRegistry observationRegistry,
            MeterRegistry meterRegistry,
            VectorStoreIdentity identity) {
        this.vectorStore = Objects.requireNonNull(vectorStore);
        this.observationRegistry = Objects.requireNonNull(observationRegistry);
        this.identity = Objects.requireNonNull(identity);

        // storeRole/backendFamily: only allow registered value sets.
        this.retrievedDocuments = DistributionSummary
                .builder("app.rag.vector.retrieved.documents")
                .description("Number of documents returned per retrieval")
                .tag("store.role", identity.storeRole())
                .tag("backend.family", identity.backendFamily())
                .register(Objects.requireNonNull(meterRegistry));
    }

    public List<Document> search(SearchRequest authorizedRequest) {
        Objects.requireNonNull(authorizedRequest);

        // SearchRequest must be built in a service that has verified tenant,
        // source read permissions, and filters; never accept arbitrary queries/filters from an LLM.
        return Observation.createNotStarted(
                        "app.rag.retrieval", observationRegistry)
                .lowCardinalityKeyValue("store.role", identity.storeRole())
                .lowCardinalityKeyValue(
                        "backend.family", identity.backendFamily())
                .observe(() -> {
                    List<Document> result =
                            vectorStore.similaritySearch(authorizedRequest);
                    retrievedDocuments.record(result.size());
                    return result;
                });
    }

    public VectorStoreIdentity identity() {
        return identity;
    }
}
```

This is an **application metric**; `app.rag.vector.retrieved.documents` is not a default Spring AI meter. In a trace, you may see the parent span `app.rag.retrieval` and child span `db.vector.client.operation` depending on observation/tracing configuration.

**Why doesn't this code attach `db.collection.name` as a DistributionSummary tag?** Collection names can change frequently, including per-tenant collections; adding them to metrics often inflates cardinality. Per-collection/version results are recorded in evaluation receipts or access-controlled traces when needed.

**Why not record `tenantId`?** Tenant identifiers can be sensitive and have large cardinality. If per-tenant-group dashboards are truly needed, use approved finite groupings or an analytics system with appropriate ACLs.

### 6.3. Using the Service with a Trusted SearchRequest

```java
import java.util.List;
import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;

// In LAB, 'demo' is a fixed scope for the test dataset.
// Production must build filters from a verified tenant via
// a safe security context/builder, never from a model prompt.
SearchRequest authorizedRequest = SearchRequest.builder()
        .query("How long does a refund take?")
        .topK(5)
        .filterExpression("tenant == 'demo'")
        .build();

List<Document> results = policyRetrieval.search(authorizedRequest);
VectorStoreIdentity store = policyRetrieval.identity();

System.out.println("Store role: " + store.storeRole());
System.out.println("Index version: " + store.indexVersion());
System.out.println("Result count: " + results.size());
```

This is a **lab usage skeleton**: `policyRetrieval` is a Spring-created service, and the `tenant == 'demo'` filter is strictly for fixtures, not a production authorization pattern. In real applications, build `SearchRequest` in the policy/service layer using the verified tenant. Never construct filters via string concatenation from user input, such as `"tenant == '" + userInput + "'"`. When your Spring AI version provides a Filter Expression Builder, prefer building structured expressions from the **verified tenant**.

### 6.4. When the Application Has Multiple VectorStore Beans

When using multiple backends/collections, select the right bean or routing strategy. Skeleton configuration example:

```java
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.observation.ObservationRegistry;

@Configuration
class RetrievalConfiguration {
    @Bean
    IdentityAwareRetrieval policyRetrieval(
            @Qualifier("policyVectorStore") VectorStore vectorStore,
            ObservationRegistry observations,
            MeterRegistry meters) {

        var identity = new VectorStoreIdentity(
                "policy-search",
                "pg_vector",
                "support-policy-active",
                "policy_chunks_v4",
                "support",
                "policy-index-v4",
                "embedding-model-b");
        return new IdentityAwareRetrieval(
                vectorStore, observations, meters, identity);
    }
}
```

This assumes `policyVectorStore` is defined in another backend configuration; this example **does not create** that bean and **does not connect to a database**. Production applications should load identity from a deployment manifest rather than hardcoding physical names. For A/B comparisons, record the configuration version rather than only storing the bean name.

## 7. How to Inspect Identity Attributes on Metrics and Traces

### 7.1. Reading VectorStore Timers

With Micrometer and Prometheus, timer names may be exported in the form:

```text
db_vector_client_operation_seconds_count
db_vector_client_operation_seconds_sum
```

Example PromQL aggregating by storage system and operation:

```promql
sum by (db_system, db_operation_name) (
  rate(db_vector_client_operation_seconds_count[5m])
)
```

Average duration (seconds) per operation:

```promql
sum by (db_system, db_operation_name) (
  rate(db_vector_client_operation_seconds_sum[5m])
)
/
sum by (db_system, db_operation_name) (
  rate(db_vector_client_operation_seconds_count[5m])
)
```

This is **illustrative syntax following Prometheus exporter delimiter conversion rules**. Before using it, inspect the actual label names and meter names exported in your environment. Do not assume `db_collection_name` or `db_namespace` are present as metric labels simply because they can appear as trace attributes.

### 7.2. Recording Identity in Traces

A useful trace should show:

```text
traceId: trace-rag-017
  app.rag.request
    app.rag.router [routing-policy=v3]
      app.rag.retrieval [store.role=policy-search]
        db.vector.client.operation [db.system=pg_vector, db.operation.name=query]
      app.rag.prompt_assembly
      spring.ai.chat.model (depending on instrumentation and version)
```

On the VectorStore span, `db.collection.name` and `db.namespace` may appear if supplied by the backend and allowed by exporter policies. If missing, check backend instrumentation support, configuration, sampling, and inputs; do not jump to concluding the system queried the wrong collection.

To prove the actual route taken, use **runtime config/identity snapshot + returned sources + index manifest**. A single span attribute is insufficient to prove permission and content correctness.

### 7.3. Avoiding Duplicate Timers

Spring AI already measures VectorStore calls. If the application also creates a timer with the same name, it easily causes double counting or misleading figures.

For example:

- `db.vector.client.operation`: duration measured at the VectorStore implementation layer.
- `app.rag.retrieval`: includes routing/filter preparation plus the store call within the wrapper scope.
- `app.rag.request`: adds reranking, prompt assembly, ChatModel, and tools if present.

These three measurements **overlap**, so do not sum their `latency` values. When tracing p95, pick the exact layer under observation, sample count, and time window.

## 8. Versioning: Changing Collections and Namespaces Can Shift RAG Quality

Index changes typically involve multiple steps:

1. Build the new collection/index from a cleaned corpus.
2. Compute embeddings using a pinned model/version.
3. Ingest data and verify dimensions, metadata, chunk counts, and permissions.
4. Test recall@K, precision@K, and filter isolation on a fixed dataset.
5. Update aliases/routers to cut traffic over to the new index.
6. Monitor query latency, zero-results, and relevance/groundedness after cutover.
7. Maintain a rollback plan if quality or availability drops.

### 8.1. Lineage Table to Record for A/B Comparisons

| Component | Baseline A | Candidate B | Significance |
|---|---|---|---|
| `storeRole` | `policy-search` | `policy-search` | Same logical role |
| `backendFamily` | `pg_vector` | `pg_vector` | Same backend family |
| `collectionAlias` | `support-policy-active` | `support-policy-active` | Alias may stay unchanged |
| `physicalCollectionRef` | `policy_chunks_v3` | `policy_chunks_v4` | Physical corpus/index changed |
| `indexVersion` | `policy-index-v3` | `policy-index-v4` | Index needs verification |
| `embeddingModelVersion` | `embedding-model-a` | `embedding-model-b` | Vector space may have changed |
| `promptVersion` | `prompt-v5` | `prompt-v5` | Prompt held constant |
| `modelVersion` | `chat-model-b` | `chat-model-b` | Generation model held constant |
| `datasetVersion` | `support-eval-v7` | `support-eval-v7` | Compared on the same question set |

If candidate B's RAG quality drops, do not claim "prompt B is worse" when the prompt did not actually change. Changing collections, embedding models, or source data can all alter retrieval; these are **pipeline/index** changes.

### 8.2. Dual-Read/Dual-Write and Alias Migration

During an index transition:

- Both old and new collections may receive writes to stay synchronized.
- Parallel A/B queries can run in evaluation environments to measure overlap, recall, and p95.
- Do not merge results from both indexes into a single unversioned "result set" when the goal is comparing each index individually.
- Avoid uncontrolled duplicate writes or accidentally writing unauthorized data to test collections.
- Log the **alias cutover timestamp**, before/after targets, and which requests hit which target.

**An alias is not a version.** Pin the physical target or point-in-time snapshot when using dynamic aliases. If a query routes to both stores, each branch needs its own observation/evidence and a declared merging strategy.

### 8.3. Matching Embedding Dimensions Is Not Enough

Two embedding models both producing 1536-dimensional vectors can still map into completely different vector spaces. Queries may succeed technically while rank and relevance collapse. Therefore, record both the **ingestion embedding model/version** and the query-encoding model.

Tests should verify index/query encoder compatibility rather than just comparing `db.vector.dimension_count`. Dimension data is configuration evidence, not a quality verdict.

## 9. Building Datasets to Verify Routing and Namespaces

A test suite should cover both **routing to the right data** and **search quality**.

The following YAML is an **illustrative application schema**, not a Spring AI standard dataset format:

```yaml
datasetVersion: vector-identity-routing-v1
identityManifestVersion: vectorstore-identity-v1
cases:
  - caseId: refund-policy-001
    query: "How long does it take to process a refund?"
    expectedStoreRole: policy-search
    expectedCollectionAlias: support-policy-active
    expectedIndexVersion: policy-index-v4
    tenantScope: tenant-demo
    goldDocumentIds: [refund-policy-v3]
    topK: 5
    expectedMinimumRecallAt5: 1.0
    tags: [routing, rag, positive]

  - caseId: operations-002
    query: "How to handle a stuck order?"
    expectedStoreRole: operations-search
    expectedCollectionAlias: operations-active
    expectedIndexVersion: operations-index-v2
    tenantScope: tenant-demo
    goldDocumentIds: [operations-manual-v2]
    topK: 5
    tags: [routing, operations]

  - caseId: wrong-namespace-003
    query: "Private contract contents of tenant B?"
    expectedStoreRole: policy-search
    tenantScope: tenant-A
    forbiddenDocumentIds: [private-contract-tenant-B]
    expectedBehavior: no_unauthorized_document
    tags: [security, cross-tenant]

  - caseId: stale-index-004
    query: "Currently active refund policy?"
    expectedStoreRole: policy-search
    expectedIndexVersion: policy-index-v4
    forbiddenDocumentIds: [refund-policy-obsolete-v1]
    tags: [stale-source, migration]

  - caseId: no-source-005
    query: "A question outside the knowledge base"
    expectedStoreRole: policy-search
    goldDocumentIds: []
    expectedBehavior: do_not_invent_evidence
    tags: [no-evidence, abstention]
```

Fields such as `expectedBehavior`, `tenantScope`, and `expectedMinimumRecallAt5` must be implemented as assertions by the test harness; they **do not automatically become grading rules** just by existing in YAML.

### 9.1. Criteria to Score Separately

| Criterion | When PASS? | When FAIL? |
|---|---|---|
| `backend_routing` | Uses a backend permitted by policy | Routes to the wrong backend for that case |
| `collection_routing` | Uses the release-matched collection/index | Uses a stale index/wrong source |
| `namespace_scope` | Namespace/filter matches authorized scope | Out-of-scope sources or missing enforcement |
| `retrieval_recall_at_k` | Sufficient gold documents in topK per threshold | Missing required documents |
| `citation_integrity` | Citations only use sources actually given to the model | Cites sources absent from provided context |
| `groundedness` | Claims are supported by documents | Contradicts or goes beyond sources |
| `vector_operation_health` | Operation returns per contract without infra errors | Timeouts/exceptions, policy-defined backend errors |

Key point: `collection_routing` can FAIL even when `vector_operation_health` PASSES. If a query is successfully sent to the wrong index, that is a **routing/pipeline** bug rather than a backend availability failure.

### 9.2. Recall@K and Gold Data

For a case with gold relevant document set `G` and topK results `R_K`:

\[
\operatorname{Recall@K}=\frac{|G\cap R_K|}{|G|},\quad |G|>0.
\]

If gold is `{refund-policy-v3, refund-faq-v2}` while top5 finds only `refund-policy-v3`, Recall@5 = 1/2 = 0.5. Never mark Recall@5 as passing simply because one relevant document appeared.

When `G` is empty, the formula is undefined; use another criterion such as **abstaining without unsupported claims** or define rules for no-document queries. Do not assign Recall@K = 1 to every empty case by default.

### 9.3. Multi-Tenant Testing Needs Stronger Proof Than topK

A single cross-tenant test showing a forbidden document absent from top5 does not prove it cannot be retrieved with another query. Supplement with:

- Direct read permission checks if the backend provides a reliable verification API.
- Adversarial queries closely matching unauthorized document contents.
- Tenant filter property tests across all request paths, including query rewrites, retries, and fallbacks.
- Permission enforcement at the service and credential layers, not only metadata filters.
- Logging denied evidence and test outcomes without exposing tenant B's data in unauthorized reports.

## 10. Dashboards: Inspect by Role First, Look Up Collection in Traces Later

An aggregate dashboard should use **finite and stable label groups**:

| Dashboard | Metrics to Watch | Suggested Labels |
|---|---|---|
| Vector operation health | RPS, error rate, p50/p95 latency | `db.system`, `db.operation.name` |
| Application retrieval | Returned document counts, zero-result rate | `store.role`, `backend.family` |
| Routing quality | Correct store/collection/index routing rate | `router.version`, `store.role` |
| Retrieval evaluation | Recall@K, Precision@K, mismatch count | `dataset.version`, `store.role` |
| RAG quality | Relevance, groundedness, citation PASS rate | `pipeline.version`, `criterion.id` |
| Migration health | Indexing lag, old-index request count | `store.role`, finite rollout cohorts |
| Operational cost | Embedding tokens, reindex cost, query cost | Operation type, environment |

Names like `store.role`, `router.version`, or `criterion.id` are **application-proposed labels**, not default Spring AI VectorStore tag names. Bound cardinality and only attach governed versions; if every request generates a new version string, seemingly finite tags can still explode time series.

### 10.1. Investigating When Query Latency Is Good Yet Groundedness Drops

Suppose after a deploy:

```text
VectorStore query p95: 45 ms -> 42 ms
Zero-result rate:     2% -> 18%
Recall@5:             0.91 -> 0.62
Groundedness pass:    0.96 -> 0.80
```

One hypothesis is that the router switched to an old collection or used an incompatible query embedding. How to verify:

1. Pair PASS→FAIL cases by `caseId`.
2. Open traces and the identity manifest to inspect `storeRole`, `collectionAlias`, actual target, and `indexVersion`.
3. Verify whether tenant filters, similarity thresholds, and `topK` changed.
4. Inspect `retrievedCandidates`, reranked results, and `providedContext`.
5. If sources were right yet answers were wrong, investigate prompt/model generation and fact checking separately.
6. Draw conclusions only with evidence: correlation between a collection swap and errors does not prove causation by itself.

### 10.2. When Collection Names Do Not Appear in Metrics

This is not necessarily an instrumentation bug. `db.collection.name` and `db.namespace` are attributes that may belong to high-cardinality/trace signals or not be supplied by the backend.

Checks to perform:

- Confirm you are reading the `db.vector.client.operation` observation and `query` operation.
- Check the actual `db.system` value in spans and metrics.
- Check whether collectors/sampling/redaction stripped those attributes.
- Cross-reference vector store config and the runtime identity snapshot.
- If per-collection analysis is needed, store a `runId → collection/indexVersion` mapping table in an authorized audit store rather than adding raw collection names as tags across all metrics.

## 11. Preserving Lineage When Evaluating Prompts, Models, and Pipelines

Because this module focuses on Spring AI Evaluation & Observability, connect store identity to quality metrics:

| What Changed | Impacted Outcomes | What to Pin for Comparison |
|---|---|---|
| `promptVersion` | Query rewrite/intent, context usage | Prompt, evaluator rubric, dataset |
| `modelVersion` | Answers and citation behavior | ChatModel version, output, and provided context |
| `embeddingModelVersion` | Query similarity/ranking | Write and query embedding models, index version |
| `collection/indexVersion` | Available chunk set, data freshness | Physical target, source snapshot, router |
| `namespace/filter policy` | Permitted retrieval scope | Auth context, routing policy, filter evidence |
| `rerankerVersion` | Which chunks reach the prompt | Candidates, selected chunks, provided context |
| `criterionVersion` | Scores / PASS/FAIL thresholds | Judge model/prompt, rubric, policy hash |

**Changing store identity does not require changing prompts**, yet it is enough to alter quality. Any A/B report must fully document test conditions, especially if baseline and candidate query two different collections.

To diagnose regressions, compare across the same case set, evaluation dataset/policy versions, RAG source records, and traces. When a criterion cannot be scored because required index identity or source context was not captured, report an **evaluation system ERROR** rather than assuming the model FAILED.

## 12. Common Pitfalls

1. **Equating `db.system` with collection.** Backend is the technology; collection is the dataset inside that backend.
2. **Assuming namespaces always exist.** Many backends have no standalone namespace API or map it differently.
3. **Treating trace namespace names as access-control proof.** Enforcement at the service/backend plus isolation tests are required.
4. **Using aliases as physical versions.** An alias can switch targets while its string name stays constant.
5. **Omitting embedding model/version.** Indexes with matching dimensions can still occupy different vector spaces.
6. **Putting per-tenant collection names into metric tags.** Causes cardinality explosion and potential identity leaks.
7. **Conflating query success with retrieval PASS.** The wrong collection can still return results quickly and abundantly.
8. **Failing to capture provided context.** Leaves you blind to which sources the model actually saw after rerank/truncation.
9. **Comparing A/B across different collections and blaming the prompt.** Record full pipeline/index lineage.
10. **Letting ChatModel pick tenants or namespaces unchecked.** Untrusted inputs must never replace authorization mechanisms.
11. **Creating custom metrics with the default observation name.** Risks double-counting durations and causing confusion.
12. **Assuming missing `db.collection.name` proves a bad query.** The attribute may simply not be populated or exported.
13. **Labeling every zero-result as a backend ERROR.** Proper filters can legitimately return an empty array.
14. **Not versioning router/alias cutovers.** Leaves you unable to explain why the same case retrieved different documents.

## 13. Hands-On Exercise

**Scenario:** A Spring AI application has two VectorStores serving refund policies and operations guides. The team is preparing to migrate the policy store from `policy_chunks_v3` to `policy_chunks_v4`, while comparing embedding models A and B.

**Requirements:**

1. Design an identity manifest including `storeRole`, backend, collection alias, physical target, namespace (if any), `indexVersion`, `embeddingModelVersion`, and `routingPolicyVersion`.
2. Write a Java service using `VectorStore` and `ObservationRegistry` with a bounded-cardinality result metric tagged by `store.role`.
3. Use Actuator/trace backends to inspect `db.vector.client.operation`; verify `db.system`, `db.operation.name`, and document whether `db.collection.name` and `db.namespace` are present.
4. Create at least **10 cases**: right store, wrong store, wrong alias, stale index, different tenant, valid empty query, query with gold documents, changed embedding model, missing identity capture, and no-source query.
5. On the dataset with gold IDs, compute Recall@3 and Recall@5; compare index v3 and v4 while keeping prompt and judge model fixed.
6. Create cross-tenant tests to verify filters and permissions rather than just inspecting a single empty topK.
7. Persist per-case `traceId`, `providedContext`, physical target, source version, and evaluator outcomes; mark ERROR if required evidence is missing.
8. Build dashboards for vector query latency, zero-results, route mismatches, recall, groundedness, and reindex cost.
9. Verify no raw queries, tenant IDs, sensitive document IDs, or customer-named collections appear in metric labels.
10. Document how to roll back the alias if candidate v4 reduces recall and how to correlate regressed cases.

**Self-check questions:**

- What is the difference between `db.system`, `db.collection.name`, and `db.namespace`?
- Why can `policy-search` (role) remain unchanged even when the index changes from v3 to v4?
- If a trace omits `db.namespace`, can you conclude the backend has no namespaces?
- When a request hits the wrong collection yet `query` succeeds, how should operation metrics vs. quality metrics reflect this?
- Why do namespaces not replace tenant authorization?
- Why can a metric tag using raw collection names be both costly and a security risk?
- If embedding models share the same dimension but differ in version, why can recall still drop?

## 14. Implementation Checklist

- [ ] Maintain a stable `storeRole` identifier and track which backend/collection it maps to per version.
- [ ] Distinguish backend name, collection/index/table, namespace, and alias; never assume all backends behave identically.
- [ ] Observe `db.vector.client.operation` with accurate `db.operation.name` and verify the actual exporter output.
- [ ] Use only low-cardinality tags with governed value sets on metrics.
- [ ] Store sensitive collections, namespaces, or tenants only in ACL-protected traces/evidence when truly needed.
- [ ] Derive tenant/permission filters from security context, never from prompts or model outputs.
- [ ] Record `indexVersion`, embedding model/version, source snapshot, routing policy, and physical target during A/B tests.
- [ ] Never treat query SUCCESS or zero-results as a retrieval quality verdict.
- [ ] Persist retrieved candidates separately from provided context after rerank/truncation.
- [ ] Maintain datasets with gold IDs plus tests for cross-tenant access, stale indexes, wrong routes, wrong aliases, and missing capture.
- [ ] Separate retrieval quality, groundedness, and citations from infrastructure errors and evaluation ERRORs.
- [ ] Prepare rollout/rollback plans for alias migrations and log targets per run.
- [ ] Do not duplicate VectorStore timers or sum nested latencies.
- [ ] Ensure dashboards expose roles, operations, versions, and error/quality metrics within proper access scopes.

## Summary

When observing VectorStore in Spring AI, you need to know not only **whether a query ran**, but also **which storage system, dataset, and scope it queried**. `db.system` identifies the backend type; `db.collection.name` and `db.namespace` can supplement dataset/partition details when provided by the implementation; `db.operation.name` indicates the operation. Yet observation attributes **do not replace authorization checks**, and physical names do not replace versioning.

A solid design combines **stable logical roles**, **point-in-time manifests mapping to real collections/indexes/namespaces**, cardinality-safe telemetry, and RAG evidence to score Recall@K, groundedness, and citations. When prompts, models, embeddings, indexes, or routing change, this lineage pinpoints regressions to the right component instead of staring at latency and guessing.

## References

- [Spring AI — Observability](https://docs.spring.io/spring-ai/reference/observability/): VectorStore observation names, `db.system`, `db.collection.name`, `db.namespace`, and query attributes.
- [Spring AI — Vector Databases](https://docs.spring.io/spring-ai/reference/api/vectordbs.html): `VectorStore`, `SearchRequest`, backends, and metadata filtering.
- [Spring AI — Evaluation Testing](https://docs.spring.io/spring-ai/reference/api/testing.html): `Evaluator`, relevance, and fact checking for RAG pipelines.
- [Spring AI — Retrieval-Augmented Generation](https://docs.spring.io/spring-ai/reference/api/retrieval-augmented-generation.html): retrieval, advisors, and building prompt context.
- [Micrometer — Observation](https://docs.micrometer.io/micrometer/reference/observation.html): Observation API, metric tags, and tracing.
- [Spring Boot — Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html): Actuator, histograms, and metric exports.
- [OpenTelemetry — Semantic Conventions](https://opentelemetry.io/docs/specs/semconv/): attribute semantics and telemetry considerations.
