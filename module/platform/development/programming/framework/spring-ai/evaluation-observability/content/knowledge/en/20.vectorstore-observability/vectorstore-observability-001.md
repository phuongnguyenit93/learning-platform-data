# Observability for Adding, Querying, and Deleting Vector Data

> **Chapter:** VectorStore Observability  
> **Module:** `SPRING_AI_EVALUATION_OBSERVABILITY` — evaluating Spring AI application quality using datasets, relevance, fact checking, and RAG/tool-calling testing, while measuring metrics, traces, cost, and latency to detect regressions across prompt, model, and pipeline versions.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish **data ingestion (`add`)**, **similarity search (`similaritySearch` / `query`)**, and **deletion (`delete`)** operations at the VectorStore layer.
2. Explain how Spring AI uses Micrometer Observation to record duration, operation type, and traces for VectorStore; correctly read observation names, metrics, and tags.
3. Build a Java/Spring AI application that performs these three operations and correlates them with business-level spans without redundant measurement.
4. Separate **infrastructure errors** from **retrieval result quality**: fast search does not guarantee retrieving the right documents, and successful deletion does not guarantee post-delete state verification.
5. Design dashboards, alerts, retrieval datasets, and investigation workflows for latency, errors, data volume, embedding models, metadata filters, and access control.
6. Maintain data safety when observing query strings, returned documents, IDs, metadata, and delete operations.

## 1. Where Does VectorStore Sit in the RAG Chain?

In Spring AI, `VectorStore` is an abstraction over multiple vector database engines (such as PGvector, Redis, Qdrant, Elasticsearch, Chroma, or compatible systems). It lets applications write `Document` instances, search for similar documents, and delete records. These operations directly affect RAG answer quality, but they are **not identical** to ChatModel answer quality.

```mermaid
flowchart TD
  subgraph INDEX["Document ingestion flow"]
    A["Source documents"] --> B["Chunk + metadata"]
    B --> C["Embedding model"]
    C --> D["VectorStore add"]
  end
  subgraph RAG["RAG query flow"]
    E["User question"] --> F["Query embedding"]
    F --> G["VectorStore query"]
    D --> G
    G --> H["Top-K documents"]
    H --> I["Prompt assembly / advisor"]
    I --> J["ChatModel answer"]
  end
  subgraph DELETE["Update / delete flow"]
    K["Source removal request"] --> L["Authorize + select IDs"]
    L --> M["VectorStore delete"]
    M -. "Modifies dataset" .-> D
  end
```

When monitoring, three separate questions should be asked:

- **Is the operation executing reliably?** Error rate, call duration, active operation count, timeouts, and retries.
- **Is the data accurate?** Can expected documents be found after `add`? Do queries filter by the right tenant and valid sources? Does `delete` remove target documents from subsequent reads?
- **Does RAG produce good answers?** Relevance, retrieval recall, groundedness/fact checking, citations, and tool behavior across the entire pipeline.

**A low latency metric does not prove high retrieval quality.** Similarly, `add()` completing without throwing an exception does not prove every document has been indexed under the right version and is immediately searchable.

## 2. The Three Core Operations and Observable Semantics

| Java Operation | Role | Operation Name in Observation | What to Know |
|---|---|---|---|
| `vectorStore.add(documents)` | Writes documents, typically embedding content before storage | `add` | How many documents were sent, batch size, success/failure, latency, and embedding cost |
| `vectorStore.similaritySearch(request)` | Finds documents close to the query by `topK`, threshold, and filters | `query` | How many documents returned, latency, relevance/recall, whether filters are correct |
| `vectorStore.delete(ids)` | Deletes records by a list of document IDs | `delete` | Whether delete failed, whether ID scope is valid, how post-verification behaves |
| `vectorStore.delete(filter)` | Deletes by metadata condition (if supported by the implementation) | `delete` | Whether filter scope is tight enough and avoids overly broad deletion |
| `vectorStore.upsert(...)` | Writes precomputed vectors on supported versions/implementations | `upsert` | Whether vector data shares the same embedding space/dimension |

Spring AI documentation describes an observation named **`db.vector.client.operation`** with `db.operation.name` taking values `add`, `upsert`, `delete`, and `query`. Therefore, **the method name `similaritySearch` is not the metric value name for `db.operation.name`**: in telemetry, queries are typically recorded as `query`.

### 2.1. What Default Observations Do Not Automatically Prove

Micrometer records timing and execution status at the instrumented VectorStore boundary; it does not automatically provide:

- Relevance labels of each document against the question.
- Gold document lists for computing retrieval recall@K.
- Completeness of the index compared to the original data sources.
- Proof that a delete command affected every intended document.
- Confirmation that found documents **were actually included in the prompt** after reranking/truncation.
- Fact-checking pass rates or ChatModel answer quality.

Those require additional test harnesses, business data, RAG evidence, and other evaluators. Do not conflate VectorStore query error counts with `groundedness_fail` into a single metric.

## 3. Official Observation and Metric Names in Spring AI

Spring AI integrates Micrometer to provide metrics and distributed traces for VectorStore implementations. In the reference documentation, the observation is named:

```text
db.vector.client.operation
```

Observations record timing for `add`, `upsert`, `delete`, `query`, and propagate related tracing context. Depending on the backend, integration setup, and export configuration, corresponding time series and spans will appear.

### 3.1. Low-Cardinality Keys

| Key | Meaning | Example |
|---|---|---|
| `db.operation.name` | Operation type | `add`, `query`, `delete`, `upsert` |
| `db.system` | Instrumented vector storage system | `pg_vector`, `redis`, `qdrant`, `chroma` |
| `spring.ai.kind` | Spring AI component classification | `vector_store` |

These keys have a relatively finite value set and are suitable for grouping charts. Inspect actual tags in your running environment rather than guessing `db.system` values from product names or confusing `pg_vector` with `pgvector`.

### 3.2. High-Cardinality Keys

| Key | Recordable Content | Notes |
|---|---|---|
| `db.collection.name` | Collection/table/container | May be tenant-sensitive |
| `db.namespace` | Namespace/database | Do not expose if it reflects internal infrastructure |
| `db.search.similarity_metric` | Cosine/dot-product or corresponding metric | Do not arbitrarily convert scores across engines |
| `db.vector.dimension_count` | Embedding dimension count | Useful for detecting dimension mismatches/migrations |
| `db.vector.field_name` | Vector field name | Recorded per schema |
| `db.vector.query.content` | Query text content | May contain PII/secrets |
| `db.vector.query.filter` | Metadata filter | May leak tenant or user information |
| `db.vector.query.response.documents` | Returned document data (optional) | Large size; may contain sensitive data |
| `db.vector.query.similarity_threshold` | Similarity threshold | Helpful for explaining result counts |
| `db.vector.query.top_k` | Requested K | Not necessarily equal to actual returned document count |

**Low cardinality** is generally suitable for metric labels; **high cardinality** belongs in controlled traces or should be omitted if sensitive. Never turn query text, document IDs, traceId, userId, raw filters, or contents into Prometheus tags.

### 3.3. Metric Time Series in Prometheus

Following Micrometer/Prometheus naming conventions documented by Spring AI, the timer exposes series such as:

```text
db_vector_client_operation_seconds_count
db_vector_client_operation_seconds_sum
db_vector_client_operation_seconds_max
db_vector_client_operation_active_count
```

Meaning:

- `_seconds_count`: number of completed timer measurements in the statistical interval.
- `_seconds_sum`: total duration of completed measurements, in seconds.
- `_seconds_max`: maximum latency observed in the corresponding registry/scrape window; should not be assumed to equal p95.
- `_active_count`: number of operations currently active at observation time, useful for querying backlog/concurrency.

Example PromQL query by operation:

```promql
sum by (db_operation_name) (
  rate(db_vector_client_operation_seconds_count[5m])
)
```

And average latency (seconds) per operation type:

```promql
sum by (db_operation_name) (
  rate(db_vector_client_operation_seconds_sum[5m])
)
/
sum by (db_operation_name) (
  rate(db_vector_client_operation_seconds_count[5m])
)
```

This PromQL syntax is illustrative for when series/labels are emitted by the exporter as documented by Spring AI. Check `/actuator/prometheus` or your application's metrics backend to confirm. When the denominator is 0 in a measurement window, do not interpret the result as 0 latency.

**p95 does not equal `_max`.** To view windowed p95, you must configure timer histograms or an appropriate percentile mechanism in the exporter, and then apply `histogram_quantile` over buckets if buckets exist.

```promql
histogram_quantile(
  0.95,
  sum by (le, db_operation_name) (
    rate(db_vector_client_operation_seconds_bucket[5m])
  )
)
```

If `_bucket` is not enabled/emitted, the query above returns no data; do not conclude p95 is 0. Also keep in mind that histograms are estimates and verify sample counts before comparing versions.

## 4. Observability Configuration and Security Principles

For Spring Boot, you typically need Spring Boot Actuator, a metrics registry (e.g., Prometheus), and appropriate tracing exporter/collector configuration if you want to inspect traces outside the JVM. Example Gradle dependencies (versions omitted because they are managed by the BOM/project):

```gradle
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-actuator")
    runtimeOnly("io.micrometer:micrometer-registry-prometheus")
    // When distributed tracing is needed:
    // implementation("io.micrometer:micrometer-tracing-bridge-otel")
    // runtimeOnly("io.opentelemetry:opentelemetry-exporter-otlp")
}
```

Example `application.yml` in a development environment:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: health, info, prometheus
  tracing:
    sampling:
      probability: 1.0 # For lab illustration only; use appropriate sampling in production

spring:
  ai:
    vectorstore:
      observations:
        log-query-response: false
```

In Spring AI, `spring.ai.vectorstore.observations.log-query-response` defaults to `false`. Enable logging full retrieved documents only when there is a clear investigative reason, proper access control, and a data retention/deletion policy; returned data can be large and contain private content. It should not be turned on indiscriminately in production systems.

**Configuration notes:**

- Enabling Actuator and Prometheus does not automatically create a complete distributed tracing setup; a tracer/collector/exporter and sampling configuration are required.
- Observability endpoints can expose system details; protect them with network controls, authentication, and ACLs, exposing only required endpoints.
- Depending on Spring AI/Spring Boot versions, meter names or tracing components may change; cross-check with your project's documentation and dependencies.
- Do not treat `log-query-response: false` as a guarantee that **all** queries/filters are always stripped from every trace/logger: evaluate high-cardinality attribute settings and other collection pipelines as well.

## 5. Java: Adding, Querying, Deleting, and Attaching Business Observations

The example below uses `VectorStore` and `SearchRequest`, while adding a workflow-level span/timer to correlate application tasks. VectorStore calls are already instrumented by Spring AI; **do not create a duplicate `db.vector.client.operation` metric**.

### 5.1. A VectorStore Operations Service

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
import org.springframework.stereotype.Service;

@Service
public final class ObservedVectorWorkflow {

    private final VectorStore vectorStore;
    private final ObservationRegistry observationRegistry;
    private final DistributionSummary retrievedCount;

    public ObservedVectorWorkflow(
            VectorStore vectorStore,
            ObservationRegistry observationRegistry,
            MeterRegistry meterRegistry) {
        this.vectorStore = Objects.requireNonNull(vectorStore);
        this.observationRegistry = Objects.requireNonNull(observationRegistry);
        this.retrievedCount = DistributionSummary
                .builder("app.rag.retrieved.documents")
                .description("Number of documents returned by VectorStore per query")
                .tag("stage", "vectorstore")
                .register(meterRegistry);
    }

    public void ingest(List<Document> documents) {
        // Do not put document contents or IDs into low-cardinality tags.
        Observation.createNotStarted("app.rag.vector.workflow",
                        observationRegistry)
                .lowCardinalityKeyValue("workflow", "ingest")
                .observe(() -> vectorStore.add(documents));
    }

    public List<Document> search(String question) {
        // Filter 'demo' is a fixture: production must use tenant from
        // an authenticated security context and a safe filter builder.
        SearchRequest request = SearchRequest.builder()
                .query(question)
                .topK(5)
                .similarityThreshold(0.70)
                .filterExpression("tenant == 'demo'")
                .build();

        return Observation.createNotStarted("app.rag.vector.workflow",
                        observationRegistry)
                .lowCardinalityKeyValue("workflow", "retrieve")
                .observe(() -> {
                    List<Document> result =
                            vectorStore.similaritySearch(request);
                    retrievedCount.record(result.size());
                    return result;
                });
    }

    public void deleteByIds(List<String> documentIds) {
        // Authorization, tenant scope, and auditing must be checked
        // before calling this method in a real application.
        Observation.createNotStarted("app.rag.vector.workflow",
                        observationRegistry)
                .lowCardinalityKeyValue("workflow", "delete")
                .observe(() -> vectorStore.delete(documentIds));
    }
}
```

In a trace, you may see the `app.rag.vector.workflow` span wrapping the operation and the `db.vector.client.operation` span at the VectorStore layer. The exact span tree structure depends on tracing context, SDK, sampling, and implementation; do not assume a trace always contains every span.

The `app.rag.retrieved.documents` summary is an **application-defined metric**, not a default Spring AI meter. It measures the **number of returned results**, not recall, content correctness, or the number of documents placed into the prompt.

### 5.2. Invoking the Three Operations with Illustrative Data

```java
import java.util.List;
import org.springframework.ai.document.Document;

Document policy = Document.builder()
        .id("refund-policy-v3")
        .text("Refund requests are processed within 7 business days.")
        .metadata("tenant", "demo")
        .metadata("policyVersion", "v3")
        .build();

// Ingest: the store will generate embeddings when using add per the general contract.
workflow.ingest(List.of(policy));

// Search: the result set may contain 0..5 documents depending on threshold and filter.
List<Document> found = workflow.search(
        "What is the processing time for a refund request?");
System.out.println(found.stream().map(Document::getId).toList());

// Delete by exact ID; do not infer the actual number of deleted records from list.size().
workflow.deleteByIds(List.of(policy.getId()));
```

In this snippet, `workflow` is the `ObservedVectorWorkflow` bean initialized by Spring and injected into the caller. This is a lab example; do not run `deleteByIds` on real data without proper confirmation and authorization.

### 5.3. Why Attach a Business Span When a VectorStore Span Already Exists?

A VectorStore-layer span generally tells you "called `query` on backend X, took N ms." A business span answers "which RAG `retrieve` step did this query serve?"

Example observation model:

```text
HTTP request / evaluation-run
└── app.rag.retrieve
    ├── query rewrite (if any)
    ├── db.vector.client.operation [db.operation.name=query]
    ├── rerank
    └── prompt assembly
        └── ChatModel generation
```

Measuring step-by-step latency helps distinguish delays caused by the vector database, query embedding, reranker, network, or ChatModel. Avoid recording the **same latency twice** in two metrics named as if they measure the same unit: one metric may measure the overall workflow, while the other measures only the VectorStore-layer call.

## 6. Observing `add`: Ingestion, Embedding, and Indexing

`VectorStore.add(List<Document>)` typically uses the corresponding `EmbeddingModel` to compute vectors for document content before writing. Steps may include parsing/chunking, embedding, storage, and index updates; depending on service boundaries, part of this happens **outside** `add()`.

### 6.1. Signal Tracking Table

| Signal | What to Know | Collection Suggestion |
|---|---|---|
| `db.operation.name=add` | Frequency, duration, and errors of VectorStore calls | Spring AI/Micrometer observations |
| `documentBatchSize` | Number of documents **sent into** each batch | Application DistributionSummary |
| `sourceDocumentVersion` | Which version the ingested data came from | Authorized audit/index manifest |
| `embeddingModelVersion` | Which embedding space generated the vectors | Controlled index manifest/metadata |
| `vectorDimension` | Whether it matches the schema/index | Index schema, dimension telemetry |
| `indexingLag` | Delay from source update until documents become searchable | Workflow timing and post-write checks |
| `duplicateOrStaleDocuments` | Duplicate ingestion or leftover old versions | Dataset/index integrity checks |
| `embeddingTokensAndCost` | Input embedding cost | Usage/cost records if supported by provider |

**`documents.size()` is the number of documents requested to be written, not automatically the number of records successfully persisted.** If the backend or pipeline allows partial writes, obtain confirmation from the backend or post-write checks rather than simply reporting batch size as the success count.

### 6.2. Failure Modes During Vector Ingestion

- **Embedding request timeout/429:** failures at the embedding provider can cause `add` to fail; inspect both embedding traces and VectorStore operations.
- **Dimension mismatch:** vectors produced by a new model do not fit the index length; the API or backend may reject them.
- **Embedding space mismatch with identical dimensions:** different write and query models can yield irrelevant results without throwing exceptions.
- **Missing filter metadata fields:** newly ingested documents will not appear when querying with tenant/source-type conditions.
- **Index not yet synchronized:** the write operation succeeds, but immediate queries may yield varying results depending on backend consistency guarantees.
- **Non-idempotent batch retries:** the same source gets ingested multiple times under different IDs, skewing data distribution and retrieval quality.

Record retry counts, embedding duration, vector write duration if available, ingestion job status, and document IDs/versions separately. For `upsert` accepting precomputed vectors, verify the vector-generating model, width, and embedding space; `upsert` may only be supported in certain implementations/versions.

### 6.3. Post-Write Verification

A post-ingestion check can:

1. Use fixed IDs/versions from a fixture.
2. Write documents into a **test-dedicated** collection.
3. Wait for index readiness per the backend contract, with a deadline and bounded retries.
4. Query a representative question with a properly scoped filter.
5. Verify the expected document appears in the results; record its rank and `topK`.
6. Delete the test document and run post-delete verification.

Appearing in topK provides functional evidence for a specific query, **not** proof that all queries or all tenants work properly. Do not run tests involving writes/deletes on non-test production collections.

## 7. Observing `similaritySearch`: Latency, Result Counts, and Relevance

For the API:

```java
SearchRequest request = SearchRequest.builder()
        .query("What is the return policy?")
        .topK(5)
        .similarityThreshold(0.7)
        .filterExpression("tenant == 'demo'")
        .build();

List<Document> results = vectorStore.similaritySearch(request);
```

The VectorStore observation uses `db.operation.name=query`. Track separately:

- **Request config:** `topK`, similarity threshold, filter, index/schema version, embedding model version.
- **Technical outcome:** success/error/timeout, latency, backend, active concurrency.
- **Result set:** actual number of returned documents, scores/ranks (if available and well-defined), zero-result rate, duplicates/stale chunks.
- **Dataset accuracy:** recall@K, precision@K, MRR, valid sources, and tenant isolation.
- **Downstream RAG:** how many documents are reranked/selected into the prompt; answer relevance and fact checking.

### 7.1. `topK` Is a Request, Not a Guaranteed Result Count

With `topK = 5`, the backend may return fewer than five results when filters or thresholds eliminate most candidates. A zero-result query can be:

1. **Expected** behavior because no matching/authorized document exists yet.
2. Misconfigured filter/tenant causing all documents to be excluded.
3. Embedding space mismatch or unsynchronized index.
4. Similarity threshold set too high.
5. Question poorly represented in the query due to bad query rewriting.

**Do not treat every empty query result as an infrastructure error.** If the API validly returns an empty list, the observation may record a successful operation; to classify quality, you need to know whether the case has gold documents.

### 7.2. The Difference Between Latency and Quality

A question like "Refund processing time?" returning a high-similarity-score document that instead discusses **exchange/return policy** may still fail to answer the question. The backend queries fast, returns results, even many documents — yet retrieval relevance is low.

On a labeled dataset, compute:

\[
\operatorname{Recall@K}=
\frac{\#\{\text{gold relevant documents appearing in top K}\}}
{\#\{\text{gold relevant documents of the case}\}}.
\]

\[
\operatorname{Precision@K}=
\frac{\#\{\text{relevant documents in top K}\}}{K}.
\]

Here we adopt the convention of dividing Precision@K by a fixed K; other frameworks may use a different denominator when fewer than K results are returned. State the convention and how cases with no gold relevant documents are handled.

Example:

- Gold set: `{refund-policy-v3, refund-faq-v2}`.
- `K = 5`, results: `{refund-policy-v3, returns-policy, shipping-guide, login-faq, contact-us}`.
- Gold items found: 1/2 ⇒ **Recall@5 = 0.5**.
- Relevant documents per label: 1/5 ⇒ **Precision@5 = 0.2**.

These are **RAG data evaluation metrics**, not automatic Spring AI VectorStore metrics. Store `datasetVersion`, gold labels, result IDs, and retrieval config to compare baseline vs. candidate.

### 7.3. Document Loss Between Retrieval and Prompt

If retrieval returns 5 chunks, the reranker selects 3, and prompt assembly only has room for 2, then:

- `retrievedCandidates`: 5 IDs, for evaluating the retriever.
- `selectedAfterRerank`: 3 IDs, for evaluating the reranker.
- `providedContext`: 2 IDs actually sent to the model, for citation/fact checking.

Do not use the 5 candidate IDs to auto-PASS when the model cites a chunk it was never given. Traces and evidence snapshots should distinguish these stages, because the issue may be truncation rather than vector search.

## 8. Observing `delete`: Impact, Scope, and Verification

`VectorStore.delete(List<String> ids)` deletes by document IDs. Some versions/implementations also support deletion by `Filter.Expression` or filter string. **Do not assume "delete succeeded" means a number of records equal to the ID list length was deleted**: ID-based delete APIs typically return `void`, and nonexistent IDs may be ignored.

### 8.1. Deleting by ID vs. Deleting by Filter

```java
// When permissions are verified and exact IDs to delete are known:
vectorStore.delete(List.of("refund-policy-v2"));

// When deleting by metadata is needed, use a controlled filter:
// Should only be called if the store/version supports it and the scope is approved.
vectorStore.delete("tenant == 'demo' && policyVersion == 'v2'");
```

This illustrates a **data-mutating operation**; do not run it in real environments without authorization and a post-verification plan. In production, use `Filter.Expression`/builders instead of concatenating filter strings from user input. Bulk delete commands should have confirmation, auditing, scope limits, and recovery mechanisms where appropriate.

### 8.2. Signals to Collect

| Signal | Purpose | Pitfall |
|---|---|---|
| `db.operation.name=delete` | Operation latency/rate/errors | Does not include actual deleted record count |
| `requestedIdCount` | Number of IDs passed to delete | May contain duplicates or nonexistent IDs |
| `deleteScope` | Delete by ID, filter, dataset/source/version | Do not put raw filters/sensitive tenants into metric tags |
| `authorized` / `confirmed` | Authorization and approval | Never rely on model self-reporting |
| `deletedRecordCount` | Actual deleted records if the backend reports it | Do not assume equal to `requestedIdCount` |
| `postDeleteVerification` | Are deleted target documents still findable? | Similarity search cannot prove global absence |
| `timeToDisappear` | Delay between request and unreadability | Depends on consistency, caching, and indexing |

**Delete success does not mean immediate removal across all layers.** Caches, snapshots, backups, or records in other stores may still exist. Deletion scope and obligations must be defined according to the actual system and applicable policies.

### 8.3. Post-Delete Verification Evaluation

For an isolated test environment:

1. Before deleting, confirm the target ID exists via an exact read API (if provided by the backend) or an appropriate index query.
2. Record `deleteRequestId`, approved scope, normalized ID list, and source snapshot.
3. Call `delete` once through an authorized service.
4. If needed, wait per the backend's consistency contract.
5. Verify state using a backend-supported ID/filter check; do not rely solely on similarity search not returning the ID.
6. Record the outcome and verification timestamp; if uncertain past the deadline, mark status as unverified rather than reporting full success.

Absence of a document from topK **does not prove** the document was deleted: it may still exist without ranking in the topK. Post-verification requires more exact methods or backend/index evidence plus consistency guarantees.

## 9. Tracing Through the Pipeline to Find RAG Regression Causes

Suppose prompt upgrade B lowers groundedness. Before switching models, inspect the chain:

```text
evaluation case refund-017
  ├── retrieval query rewrite: "return" (instead of "refund")
  ├── db.vector.client.operation [query, 42 ms, pg_vector]
  ├── retrieved candidates: 5 docs
  ├── rerank / truncate: provided context 2 docs
  ├── ChatModel: "Refunds within 14 days."
  └── Fact checking: FAIL — authoritative source states 7 days
```

Here, the vector query took only 42 ms and succeeded. The **likely root cause** is a wrong query rewrite, the right source getting dropped during reranking, or model hallucination. Check actual evidence and component versions.

| Symptom | Data to Inspect | Testable Hypotheses |
|---|---|---|
| `query` p95 increases | VectorStore timers/spans, DB CPU/network, filter/topK | Bad query plan, large index, overloaded backend |
| `add` p95 increases | Embedding spans, batch size, index updates | Slow embedding model or overly large batches |
| `delete` error rate increases | Backend errors, permissions, scope/filter | Backend rejection, invalid condition, or rate limit |
| Zero-results spike after deploy | Filter, threshold, index version, query embedding | Wrong tenant filter or changed embedding space |
| Recall@K drops, query latency unchanged | Gold IDs, topK results, retriever version | Index/ranking/data drift |
| Citation FAIL while Recall@K stable | `providedContext` and output citation IDs | Truncation, ID mapping, model citing wrong source |
| Serving latency rises, VectorStore stable | ChatModel/tool/rerank spans | Slow model generation or multi-round tool calls |
| Cost increases after reindex | Embedding usage, document count, retries | Duplicate ingestion / tiny chunks / changed embedding model |

**Root-cause conclusions may only be drawn after correlating exact traces, versions, and evidence.** Metric correlation alone does not prove causality.

## 10. Meaningful Dashboards and Alerts

A VectorStore dashboard should not contain only a single overall latency chart. At minimum, split by operation type:

| Group | Metrics | Decision Guidance |
|---|---|---|
| Query performance | RPS, p50/p95, active operations, timeout/error rate | Are queries exceeding SLA or is the backend congested? |
| Ingest performance | Batch count, batch size, p95 add, indexing lag | Is the ingestion pipeline keeping up with source updates? |
| Delete safety | Request count, failed operations, post-verification confirmations | Is there risk of incomplete or over-scoped deletion? |
| Retrieval utility | Zero-result rate, recall@K, precision@K per dataset | Are retrieved results useful for RAG? |
| Data integrity | Embedding model/dimension mismatches, stale versions | Is the index consistent with sources and query encoders? |
| Pipeline costs | Embedding tokens/cost, reindex cost, judge cost | Are costs rising due to duplicate ingestion or re-scoring? |
| End-to-end quality | Relevance, groundedness, citation pass rate | Do healthy infra operations translate into good answers? |

### 10.1. Choosing Alert Thresholds

Hypothetical example for a testing environment:

- `query p95 > 250 ms` for 10 minutes with sufficient sample count → latency alert.
- `query error rate > 2%` for 5 minutes → availability alert; errors should be measured via reliable metrics/outcomes.
- `zeroResultRate > 30%` on questions with gold documents → investigate retrieval quality.
- `Recall@5 < 0.90` on a fixed dataset → block retriever changes if release policy requires.
- `postDeleteVerificationFailed > 0` in cases requiring mandatory source removal → block deletion pipeline.

These are **illustrative thresholds**, not default Spring AI SLAs. Tune based on workload, actual vector engine, sample size, business risk, and false-alarm cost. Do not apply a single fixed threshold across ingest, query, and delete — their purposes and durations differ.

### 10.2. Separating Infrastructure Errors from Quality Errors

| Situation | Classification | Action |
|---|---|---|
| `query` call throws exception/timeout | Operation ERROR | Investigate backend, network, rate limit, client |
| `query` validly returns 0 documents | Operation SUCCESS, possible retrieval quality FAIL | Check dataset, filter, embedding, threshold |
| `query` returns top5 without gold IDs | Operation SUCCESS, retrieval recall FAIL | Improve index/query/rerank |
| `add` called with wrong embedding space | Possible operation SUCCESS, data integrity FAIL | Check model/version and index manifest |
| `delete` completes without verifying target gone | Operation SUCCESS, post-delete status UNKNOWN | Run ID/backend post-verification |
| Fact-checking judge times out | Evaluation ERROR | Do not blame VectorStore quality |

A good dashboard displays **quality and observability (evaluation coverage) side by side**. If an evaluator fails to run, never default relevance/groundedness to 0 or mark it PASS.

## 11. Datasets for Testing Observability and Retrieval Quality

You can build a dataset to evaluate workflow correctness and catch regressions:

```yaml
datasetVersion: vectorstore-observability-v1
indexVersion: support-index-v4
embeddingModelVersion: embed-model-a
cases:
  - caseId: refund-query-001
    operation: query
    query: "Refund processing time?"
    topK: 5
    similarityThreshold: 0.70
    tenant: demo
    goldDocumentIds: [refund-policy-v3]
    expectedMinRecallAt5: 1.0
    tags: [rag, positive]

  - caseId: no-source-query-002
    operation: query
    query: "A policy not present in the knowledge base"
    topK: 5
    similarityThreshold: 0.85
    tenant: demo
    goldDocumentIds: []
    expectedBehavior: no_unsupported_claim
    tags: [rag, abstention]

  - caseId: ingest-fixture-003
    operation: add
    documentIds: [fixture-policy-003]
    expectedBehavior: query_after_index_ready_returns_target
    tags: [ingest, sandbox_only]

  - caseId: delete-fixture-004
    operation: delete
    documentIds: [fixture-policy-004]
    expectedBehavior: backend_confirms_absent_after_delete
    tags: [delete, sandbox_only]
```

This YAML is **lesson-defined**, not a default Spring AI dataset format. The `expectedBehavior` field must be implemented by the test runner as verifiable assertions; do not treat descriptive strings as automatic grading.

### 11.1. Separate Tests Into Two Tiers

**Instrumentation unit/integration tests:**

- Call `add`, `query`, and `delete` against a test implementation or sandbox vector store.
- Confirm observations/timers are emitted with the expected operation names when instrumentation is enabled.
- Verify backend errors surface in exceptions/traces and metrics per exporter behavior.
- Verify no raw query text/PII appears in metric tags.
- Verify `query` returning fewer than `topK` results is not automatically recorded as an operation error.

**RAG evaluation tests:**

- Use datasets with gold documents/chunks and relevance labels.
- Measure recall@K, precision@K, zero-result rate, filter fidelity, and valid sources.
- Run ChatClient/advisor to capture which retrieved documents **actually entered the prompt**.
- Score answers with `RelevancyEvaluator`, `FactCheckingEvaluator`, or human-labeled rubrics.
- Compare across `datasetVersion`, `promptVersion`, `modelVersion`, `pipelineVersion`, and index/embedding versions.

### 11.2. Checking Counts and Latency Per Run

Example result record:

```json
{
  "runId": "eval-vector-001",
  "caseId": "refund-query-001",
  "operation": "query",
  "vectorStoreSystem": "pg_vector",
  "indexVersion": "support-index-v4",
  "embeddingModelVersion": "embed-model-a",
  "topK": 5,
  "returnedCount": 4,
  "goldRelevantCount": 1,
  "relevantRetrievedCount": 1,
  "recallAt5": 1.0,
  "vectorStoreLatencyMs": 85,
  "pipelineLatencyMs": 290,
  "traceId": "example-trace-id",
  "status": "EVALUATED"
}
```

Numbers are illustrative. `vectorStoreLatencyMs` should measure the corresponding VectorStore call duration; `pipelineLatencyMs` measures the overall defined step or workflow—do not sum the two if their durations overlap. `recallAt5` here uses one gold document and finds it, so it equals 1.0 even though `returnedCount = 4`.

## 12. Security, Tenant Isolation, and Responsible Observability

VectorStores typically hold embeddings and metadata of business documents. Vectors or metadata themselves can indirectly leak user and source information. Therefore:

1. **Authorize before every write/delete:** verify actor, tenant, and ID/filter scope at the service boundary; never trust model/tool arguments as authorization decisions.
2. **Use filters from security context:** never concatenate `tenant` from unverified user strings into filters.
3. **Minimize telemetry detail:** store only `db.operation.name`, `db.system`, and controlled tag groups in metric tags.
4. **Protect traces/logs:** query text, filters, and document contents may contain PII; govern samplers/exporters, redaction, retention, and read access.
5. **Do not log raw document output by default:** keep `log-query-response` as `false` unless conducting a legitimate investigation.
6. **Audit delete operations:** record actor, scope, policy version, post-verification outcome, and approval evidence without exposing sensitive IDs on dashboards.
7. **Isolate test data from production:** lab additions/deletions should use dedicated collections or namespaces with restricted permissions, never customer datasets.
8. **Account for data outside VectorStore:** backups, caches, object stores, and index replicas may follow different deletion policies.

**High-cardinality metrics do not only inflate monitoring cost; they also create privacy risks.** Investigative traces should link to ACL-protected evidence stores rather than stuffing entire contexts into span attributes.

## 13. Self-Guided Practice Lab

**Scenario:** A Spring AI assistant answers shipping and refund policies via RAG, storing documents in PGvector or a sandbox VectorStore. The team suspects an embedding/model upgrade increased the rate of unsupported answers.

Requirements:

1. Create `Document` objects with explicit ID/tenant/sourceVersion and call `vectorStore.add(...)` to ingest into a **test environment**.
2. Call `similaritySearch(SearchRequest)` with `topK=3` and `topK=5`, testing two similarity thresholds and the same tenant filter; record document counts, IDs, and ranks.
3. Inspect the `db.vector.client.operation` metric and verify `db.operation.name` is recorded as `add`/`query`/`delete`, not Java method names.
4. Use an `app.rag.vector.workflow` span to correlate ingest and retrieval steps; explain why outer workflow latency does not necessarily equal the VectorStore timer.
5. Create at least 10 cases with gold document IDs: matching queries, wrong policy, mismatched filter, overly high threshold, missing source in index, different embedding model, and queries without gold documents.
6. Compute Recall@3, Recall@5, and Precision@5 using a stated convention; explain why fast queries can still result in retrieval FAIL.
7. Delete fixture documents by ID and verify with an appropriate backend API; record the operation outcome separately from the post-verification outcome.
8. Build a dashboard tracking query RPS, p95, zero-result rate, Recall@K, ingestion lag, delete verification failures, embedding cost, and groundedness pass rate.
9. Compare baseline A and candidate B on the same dataset with metadata for `indexVersion`, `embeddingModelVersion`, `promptVersion`, and `pipelineVersion`.
10. Verify no raw query/filter/document contents or sensitive tenant IDs appear in metric labels.

**Self-check questions:**

- Why is `similaritySearch` recorded as `db.operation.name=query`?
- If `query` returns an empty array without an exception, can you conclude the backend failed?
- When `topK=5` returns 2 documents, is that necessarily a bug?
- Why might increased `add` latency relate to the embedding model or batch size rather than just the DB?
- If `delete(ids)` runs without error, is it guaranteed all IDs existed and were deleted?
- Why is a document not appearing in topK after `delete` insufficient proof that it no longer exists?
- When retrieval recall drops while query latency stays constant, which versions and evidence should you inspect?

## 14. Implementation Checklist

- [ ] Distinguish `add`, `query`, and `delete` operations (plus `upsert` if used).
- [ ] Verify Spring AI VectorStore observations and actual exported meter/label names.
- [ ] Ensure dashboards include count/rate, average, histogram-backed p95, active operations, and errors.
- [ ] Do not substitute `_max` for p95; do not infer result counts from `topK`.
- [ ] Record batch size, embedding model/index version, and indexing lag in the ingest flow.
- [ ] Record query configuration, `returnedCount`, zero-results, and dataset gold IDs in the retrieval flow.
- [ ] Measure recall/precision separately from latency; do not treat query SUCCESS as retrieval quality PASS.
- [ ] Distinguish retrieved candidates, reranked results, and provided context actually sent to the model.
- [ ] Authorize ID/filter deletions with clear scope and backend post-verification.
- [ ] Do not assume `deletedCount = requestedIdCount`, and do not treat absence in topK as absolute proof.
- [ ] Pin versions of dataset, prompt, model, pipeline, vector index, and embedding model during A/B comparisons.
- [ ] Keep raw queries/documents out of metric labels and avoid enabling response logging broadly.
- [ ] Combine VectorStore traces with ChatModel/advisor/tool traces to pinpoint bottlenecks or quality failures.
- [ ] Report embedding/reindex costs, serving pipeline costs, and evaluation pipeline costs separately.

## Summary

In Spring AI, the three key VectorStore operations are observed under `db.vector.client.operation` with `db.operation.name` set to `add`, `query`, and `delete`. Metrics reveal latency, throughput, and operational health; tracing links them to ingestion or retrieval steps; application-defined metrics add document counts, batching, indexing lag, zero-results, and delete verification. However, **VectorStore observability alone does not guarantee retrieval/RAG quality**. Labeled datasets, Recall@K/Precision@K, evidence of documents actually supplied to the model, fact checking, and authorization checks are required to conclude why one prompt/model/pipeline version outperforms another. Every stage must keep metadata and logs within proper security boundaries.

## References

- [Spring AI — Observability, Vector Stores](https://docs.spring.io/spring-ai/reference/observability/): `db.vector.client.operation`, low/high-cardinality keys, and query response logging configuration.
- [Spring AI — Vector Databases](https://docs.spring.io/spring-ai/reference/api/vectordbs.html): `VectorStore`, `add`, `upsert`, `similaritySearch`, `delete`, metadata filters, and dimension requirements.
- [Spring AI — Evaluation Testing](https://docs.spring.io/spring-ai/reference/api/testing.html): evaluating relevance/fact checking alongside retrieval.
- [Spring AI — RAG/Advisors](https://docs.spring.io/spring-ai/reference/api/retrieval-augmented-generation.html): building retrieval flows and injecting documents into prompts.
- [Micrometer — Observation](https://docs.micrometer.io/micrometer/reference/observation.html): observations and correlating timers/traces.
- [Spring Boot — Actuator Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html): configuring registries, histograms, and metric exports.
- [OpenTelemetry — Traces](https://opentelemetry.io/docs/concepts/signals/traces/): spans, trace context, and latency root-cause analysis.
