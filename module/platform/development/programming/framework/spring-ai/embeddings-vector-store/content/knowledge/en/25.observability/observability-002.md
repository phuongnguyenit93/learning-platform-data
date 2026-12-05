# Monitoring EmbeddingModel Calls and Add, Delete, and Query Operations

In a RAG application built with Spring AI, simply knowing that an API returned success is not enough to operate the system. The engineering team needs to know how long an embedding call took, how many texts were in a batch, how many chunks a write or delete operation processed, how many results a vector query returned, whether errors originated from the provider or the database, and which components a user request passed through.

Spring AI provides abstractions such as `EmbeddingModel` and `VectorStore`; Spring Boot together with Micrometer provides the foundation for recording metrics, traces, and logs. When combined properly, the team can observe the entire path from document ingestion to search, detect bottlenecks, investigate failures, and set alerts based on real behavior.

This lesson belongs to the **Observability** chapter of the `SPRING_AI_EMBEDDINGS_VECTOR_STORE` module. This module focuses on generating embeddings, storing vectors, semantic similarity search using `EmbeddingModel` and `VectorStore`, document processing, chunking, metadata/filters, PGvector integration, retrieval quality evaluation, and search cost optimization. The examples below illustrate how to structure observability for those flows. Observation names, metric names, and auto-configuration may vary depending on the Spring AI, Spring Boot, and backend versions; verify against the exact versions used in your project.

## 1. What Should Be Observed in a RAG Pipeline?

An ingestion pipeline typically reads documents, splits them into chunks, generates embeddings, and writes those chunks to a `VectorStore`. A query pipeline typically generates an embedding for the question, searches for the nearest vectors, applies filters, and returns relevant chunks to the answer-generation step.

```mermaid
flowchart TD
    A["Source document"] --> B["Parse and chunk"]
    B --> C["EmbeddingModel.embed"]
    C --> D["VectorStore.add"]
    D --> E[("Vector database")]
    U["User question"] --> Q["Query embedding"]
    Q --> S["VectorStore.similaritySearch"]
    E --> S
    S --> R["Retrieved chunks"]
    R --> G["RAG / LLM"]
```

In some backends, `VectorStore.add` internally invokes `EmbeddingModel` to convert document content into vectors. Similarly, `similaritySearch` may embed the query internally before querying the database. Consequently, a single business operation can generate multiple nested spans or metrics at lower layers. You need to understand the underlying implementation in use to read traces accurately and avoid double-counting a single call.

At least four groups of signals should be tracked:

| Group | Questions to Answer | Example Signals |
|---|---|---|
| Embedding | Is the provider/model slow, failing, or rate-limited? | Call count, latency, errors, retries, batch input count, input tokens or characters |
| VectorStore | Are writes, deletes, and queries stable? | Operation count, latency, document count, database errors, result size |
| Pipeline | Which steps did a document or query pass through? | Trace ID, per-step duration, ingestion status, queue wait time |
| Retrieval quality | Is the right data being found completely and accurately? | Empty result rate, Recall@k, Precision@k, MRR, and valid metadata rate |

Metrics show overall trends; traces follow a specific request; logs provide business context to explain events. These three signal types complement one another.

## 2. Distinguishing Metrics, Traces, and Logs

**Metrics** are measurements aggregated over time. Examples: p95 embedding latency, `VectorStore.add` error rate, documents ingested per minute, or percentage of queries returning zero results. Metrics are ideal for dashboards, trend comparisons, and alerting.

**Traces** describe the path of an operation across multiple components. An ingestion trace can contain spans for parsing, chunking, embedding, and vector writing. A query trace can contain query embedding, `similaritySearch`, result filtering, and calling the generative model. Traces show which step consumed time and where an error originated.

**Logs** record contextual events, such as an ingestion batch completing, a source being rejected due to an unsupported format, or a delete operation finishing with the expected record count. Logs should include structured fields so they can be filtered by operation, backend, status, and trace ID.

For example, if the p95 of `VectorStore.similaritySearch` increases, metrics indicate a widespread issue. The trace of a slow query can reveal whether time was spent in query embedding or in the database query. The corresponding log can report the backend, topK, filter type, and operation outcome without logging the question text.

## 3. Setting Up the Micrometer Foundation in Spring Boot

Spring Boot Actuator provides operational endpoints; Micrometer is the unified API layer for creating metrics and observations. For a Spring Boot application, Actuator is the standard dependency. If you want Prometheus to scrape metrics, add a Prometheus registry compatible with your Spring Boot version.

Gradle configuration example:

```groovy
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-actuator")
    runtimeOnly("io.micrometer:micrometer-registry-prometheus")
}
```

Library versions should be managed via Spring Boot dependency management or the corresponding BOM. Do not pin an arbitrary Micrometer version if the project already uses a BOM.

Endpoint configuration example in `application.yml`:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: health,info,metrics,prometheus
  endpoint:
    health:
      show-details: when-authorized
```

The `prometheus` endpoint is only available when the Prometheus registry is present. In production environments, restrict Actuator access via internal networks, authentication, or your system's endpoint security policy. Do not expose metrics and operational endpoints to the public Internet without proper access controls.

Spring Boot automatically configures `MeterRegistry` and `ObservationRegistry` when the corresponding dependencies are on the classpath. You can inject these registries into services that need additional application signals. For distributed tracing, choose a Micrometer Tracing bridge and exporter matching your observability stack, such as OpenTelemetry/OTLP. Trace sampling configuration should balance diagnostic visibility, storage cost, and system load.

## 4. Monitoring EmbeddingModel Calls

`EmbeddingModel` converts text into vectors. In production, you need to answer: which provider is being called, which model is configured, how many inputs are in a batch, how long processing takes, whether timeouts or rate limits are occurring, and whether retry counts are spiking abnormally.

Essential signals include:

- Number of embedding calls and number of inputs processed.
- Call duration, inspecting p50, p95, and p99.
- Error counts grouped by cause such as timeout, rate limit, authentication error, or provider error.
- Retry counts and retry success rate.
- Batch size, character count, or input token count if the provider returns reliable usage metrics.
- Active model/provider and configuration version.
- Estimated cost by model and usage volume, if pricing tables and usage data are available.

Not all providers return usage metrics in the same way. If actual token counts are unavailable, you can record input counts or character counts as an approximation, but name the metric accurately; do not label character counts as tokens.

### 4.1. Leveraging Built-in Instrumentation

Spring AI versions can integrate Micrometer Observation for `EmbeddingModel` operations. When using a supported implementation and configuration, observations can produce timers/metrics and spans for embedding calls. Check the documentation for your exact version, loaded dependencies, and actual metrics exposed via Actuator before writing custom instrumentation.

If `VectorStore` calls the embedding model internally, `EmbeddingModel` instrumentation can capture that call. As a result, a trace for a vector store operation may contain a child embedding span. When reading dashboards, distinguish embedding call counts from business-level `VectorStore.add` or `similaritySearch` calls.

### 4.2. Adding Observations at Business Boundaries

When you need to measure an application-specific step or when an implementation does not provide suitable observations, you can wrap the call with a Micrometer `Observation`. Example:

```java
@Service
public class ObservedEmbeddingService {

    private final EmbeddingModel embeddingModel;
    private final ObservationRegistry observationRegistry;

    public ObservedEmbeddingService(
            EmbeddingModel embeddingModel,
            ObservationRegistry observationRegistry) {
        this.embeddingModel = embeddingModel;
        this.observationRegistry = observationRegistry;
    }

    public List<float[]> embed(List<String> texts) {
        return Observation.createNotStarted(
                    "app.rag.embedding",
                    observationRegistry)
                .lowCardinalityKeyValue("operation", "embed")
                .observe(() -> embeddingModel.embed(texts));
    }
}
```

The Observation above records an application-named business boundary. Depending on Micrometer configuration, the observation can be converted into metrics and/or a span. If Spring AI already creates an observation for the same call, give the application-level observation a distinct name and purpose to avoid confusion or double-counting. For instance, the application-level observation measures the entire batch processing step, while provider instrumentation measures the actual remote API call duration.

When using this API, import `io.micrometer.observation.Observation` and `io.micrometer.observation.ObservationRegistry`. Check the exact `EmbeddingModel` signature and vector type against the Spring AI version you are using.

## 5. Monitoring VectorStore.add

`VectorStore.add` is usually a critical step in ingestion. Operation duration metrics should be viewed alongside document count, batch size, and embedding status to determine whether the bottleneck is vector generation, data transfer, or the database.

You should record:

- Number of `add` calls and number of documents sent per batch.
- Completion duration and error rate.
- Retry counts, timeouts, and database connection errors.
- Batch size, chunks generated per source, and elapsed time from ingestion start to write completion.
- Post-write verification results if the pipeline performs read-back or record-count checks.

A successful `add` call does not necessarily mean the entire source document was processed properly. Track both expected chunk counts and actually written or verified chunk counts, along with the document's business status. If the backend supports batch writes, clarify the semantics when part of a batch fails.

Example of placing an observation at the repository or service layer:

```java
public void addDocuments(List<Document> documents) {
    Observation.createNotStarted(
                "app.rag.vectorstore.add",
                observationRegistry)
            .lowCardinalityKeyValue("backend", "pgvector")
            .lowCardinalityKeyValue("operation", "add")
            .observe(() -> vectorStore.add(documents));
}
```

Here, `pgvector` is a configuration value from a bounded set. If the application supports multiple backends, obtain the backend name from normalized configuration rather than an arbitrary user-supplied value.

## 6. Monitoring VectorStore.delete

Vector deletion typically occurs when users delete documents, replace source versions, or run stale-data cleanup jobs. A successful delete operation should be tied to a business reason and a source data scope.

Signals to include:

- Number of delete operations and number of IDs requested for deletion.
- Execution duration, error rate, and retry count.
- Operation type: delete by ID, by source, or by version, if the application has distinct flows.
- Post-delete verification results when remaining record counts can be checked.
- Time from receiving the delete request until the data is no longer retrievable.

In particular, monitor cleanup of old chunks when a document is updated. If the new version has fewer chunks than the old version, leftover chunks must be deleted or excluded from query scope. Tracking only delete call counts without verifying cleanup results can miss stale-data bugs.

Example:

```java
public void deleteChunks(List<String> chunkIds) {
    Observation.createNotStarted(
                "app.rag.vectorstore.delete",
                observationRegistry)
            .lowCardinalityKeyValue("backend", "pgvector")
            .lowCardinalityKeyValue("operation", "delete")
            .observe(() -> vectorStore.delete(chunkIds));
}
```

The delete API may support different overloads or filter expressions depending on the version. For filter-based deletes, test and monitor the number of affected records to avoid deleting more broadly than the intended `tenant_id` or `source_id` scope.

## 7. Monitoring VectorStore.similaritySearch

`similaritySearch` is on the critical path affecting RAG query latency and the relevance of returned context. Monitor duration, result count, filters, and empty-retrieval behavior.

Useful signals:

- Query count and execution duration, including p50, p95, and p99.
- Requested `topK` and actual number of documents returned.
- Rate of queries returning an empty list.
- Applied filter category, such as filtering by tenant or document type.
- Query errors, timeouts, connection failures, and retries.
- Similarity score distribution if the backend returns scores and score semantics are well understood.
- Quality evaluation metrics on a labeled query dataset.

Example:

```java
public List<Document> search(SearchRequest request) {
    return Observation.createNotStarted(
                "app.rag.vectorstore.search",
                observationRegistry)
            .lowCardinalityKeyValue("backend", "pgvector")
            .lowCardinalityKeyValue("operation", "search")
            .observe(() -> vectorStore.similaritySearch(request));
}
```

After receiving results, the application can record the returned document count using a dedicated metric. Do not place the raw query text, filter expression, or list of document IDs into metric tags. Such data can be sensitive and creates very high cardinality.

Similarity scores are not always comparable across different embedding models, distance metrics, or vector store configurations. Whenever you change the model or distance metric, record the configuration version and re-run the retrieval evaluation suite. Do not set quality alerts based on a single fixed score threshold across all configurations.

## 8. Building Useful Metrics

Micrometer supports common meter types such as `Counter`, `Timer`, `Gauge`, and `DistributionSummary`. Choose metrics based on concrete operational questions and use names that convey units or meaning.

| Suggested Metric | Type | Purpose |
|---|---|---|
| `rag.embedding.calls` | Counter | Count embedding calls |
| `rag.embedding.inputs` | DistributionSummary | Distribution of input counts per batch |
| `rag.embedding.duration` | Timer | Measure embedding call duration |
| `rag.embedding.errors` | Counter | Count errors by cause category |
| `rag.vectorstore.operations` | Counter | Count add, delete, and search operations |
| `rag.vectorstore.duration` | Timer | Measure duration of each vector store operation |
| `rag.vectorstore.documents` | DistributionSummary | Measure document counts in add or delete batches |
| `rag.retrieval.results` | DistributionSummary | Measure number of results returned per query |
| `rag.ingestion.duration` | Timer | Measure processing time per document or ingestion batch |
| `rag.ingestion.failures` | Counter | Count ingestion failures by error category |

The metric names in this table are application-level conventions, not a guarantee that Spring AI creates all of them automatically. If Spring AI or the backend already provides equivalent metrics, prefer the built-in ones and fill in only what is missing at the application layer.

Example of measuring embedding duration with a Micrometer `Timer`:

```java
Timer.Sample sample = Timer.start(meterRegistry);
String outcome = "success";

try {
    List<float[]> vectors = embeddingModel.embed(texts);
    return vectors;
} catch (RuntimeException exception) {
    outcome = "error";
    throw exception;
} finally {
    sample.stop(Timer.builder("rag.embedding.duration")
        .tag("provider", providerName)
        .tag("model", modelName)
        .tag("outcome", outcome)
        .register(meterRegistry));
}
```

This is an example for a class managing metrics manually. If automatic instrumentation already records a timer for the same scope, do not add a second timer simply to duplicate the same measurement. You can use an application-level timer for the entire batch and a provider-level timer for the remote call duration, using distinct metric names.

## 9. Tag Design and Cardinality Control

Tags allow slicing metrics by specific attributes. However, each tag combination creates a separate time series. Putting continuously varying values into tags can cause the number of time series to grow rapidly, consuming memory, increasing storage cost, and overloading the metrics backend.

Tags that are typically safe because they have a bounded value set:

- `operation`: `embed`, `add`, `delete`, `search`.
- `provider`: names of a few configured providers.
- `model`: model names from a controlled configuration list.
- `backend`: `pgvector` or another supported backend.
- `outcome`: `success`, `error`, `timeout`.
- `error_type`: standardized error categories such as `rate_limit`, `connection`, `validation`.
- `content_type`: format groups such as `pdf`, `html`, `text`, provided the list is bounded.

Never use the following values as metric tags:

- `tenant_id`, `user_id`, `document_id`, `chunk_id`.
- Full URLs, filenames, document paths.
- Question text, prompts, source text, or arbitrary filter expressions.
- Trace IDs, request IDs, or exact timestamps.

High-cardinality values may be considered in logs or span attributes when genuinely needed for investigation, while still reviewing access controls, retention limits, and data exposure risks. Span attributes are not the default place to store document content or personally identifiable information.

If per-tenant analysis is required, use log analytics or access-controlled reporting systems instead of creating a time series per tenant. Only split metrics by tenant when the number of tenants is small, stable, and the cardinality impact has been evaluated.

## 10. Combining Tracing Across Steps

Traces should reflect business structure. Example of an ingestion trace:

```text
ingestion.process
  ├─ document.parse
  ├─ document.chunk
  ├─ embedding.embed
  └─ vectorstore.add
       └─ database.write
```

A query trace might look like:

```text
rag.query
  ├─ embedding.embed-query
  ├─ vectorstore.similarity-search
  │    └─ database.query
  ├─ retrieval.filter
  └─ llm.generate
```

Span names should describe the action and must not contain user content. Use trace context to link spans across different services or workers. If the pipeline runs asynchronously through a message broker, propagate trace context with the message using a framework-supported mechanism so the trace does not break at the queue boundary.

When analyzing traces, pay attention to:

- Which child span accounts for most of the time?
- Are there unexpectedly many embedding calls for a single batch?
- Do retries inflate total latency or produce duplicate write operations?
- Does the database query slow down as filters or topK increase?
- Does the trace break when processing shifts to an asynchronous worker?
- Does a `similaritySearch` call invoke embedding internally?

Do not enable 100% sampling in every environment just to keep all traces. Under high traffic, use proportional sampling, prioritize error traces, or apply tail sampling in the collector if your architecture supports it. Verify that sampling does not discard every trace of a rare but critical error.

## 11. Structured Logging

Logs should capture operationally useful events. An ingestion completion log can include operation, backend, chunk count, duration, and outcome:

```text
event=vectorstore.add.completed
operation=add
backend=pgvector
document_count=48
duration_ms=327
outcome=success
trace_id=...
```

An error log should include error category, retry state, and trace ID so operators can locate the corresponding trace. Example:

```text
event=embedding.call.failed
provider=provider-a
model=embedding-model-x
error_type=rate_limit
retry_attempt=2
outcome=error
trace_id=...
```

In a Java application, you can use SLF4J with structured fields or structured logging supported by your Spring Boot version. Keep field names consistent across services so log systems can filter and aggregate reliably.

Do not log raw documents, questions, embedding vectors, API keys, access tokens, or database connection strings. If you need to correlate logs with documents, use controlled reference IDs or pseudonymized values according to your data policy. Error logs should retain enough detail to classify the issue while avoiding printing full provider requests if they contain sensitive content.

## 12. Dashboards and Alerting

A dashboard for an embedding/vector store pipeline can be organized into sections:

| Section | Recommended Charts | Purpose |
|---|---|---|
| Embedding | Calls/min, error rate, p95 latency, batch size, retry rate | Detect slow providers, rate limits, or abnormal batches |
| VectorStore | Add/delete/search rate, p95 latency, database errors, document count | Monitor write and query capacity |
| Ingestion | Pending sources, ingestion duration, failed sources, queue lag | Detect stalled pipelines or un-updated data |
| Retrieval | Empty result rate, average result count, latency, Recall@k | Detect degradation in search effectiveness |
| Cost | Input/token usage, calls by model, estimated cost | Control budgets and detect abnormal usage growth |

Alerts should be based on SLOs or system baselines—for example, p95 latency exceeding a threshold for a sustained period, error rates rising continuously, ingestion queues growing without draining, or failed source counts exceeding acceptable limits. A single error or a brief spike does not necessarily warrant paging the on-call team.

Meaningful alert conditions include:

- Embedding timeout/rate-limit rate exceeds threshold.
- `similaritySearch` p95 climbs steadily while traffic remains flat.
- Retry counts spike sharply even if the final operation success rate remains high.
- Ingestion queue backs up or time from source update to retrievability exceeds SLO.
- Empty query rate rises abnormally compared to the baseline for the same query category.
- Daily embedding cost grows faster than document volume or query traffic.

Do not base retrieval quality alerts solely on empty result counts. Some questions genuinely have no matching data. Compare against a labeled evaluation query set or segment queries to distinguish expected behavior from incidents.

## 13. Reading Signals to Diagnose Root Causes

When embedding p95 rises, check provider latency, batch size, retry count, rate limits, and connection wait times. If provider response times are normal while the application-level embedding step is slow, time may be spent in normalization, batching, queuing, or serialization.

When `VectorStore.add` is slow, compare batch document count, vector dimensions, embedding duration, database write throughput, and connection pool status. If the embedding span dominates total duration, tuning batching or the provider may be more effective than altering database indexes.

When `similaritySearch` is slow, inspect query embedding and database query separately. Then examine filter expressions, topK, vector indexes, record count, and database load. Do not conclude the database is slow based solely on total `similaritySearch` time if the backend performs embedding inside the call.

When empty result rates increase, check whether ingestion completed, whether data belongs to the right tenant and version, whether filters changed, whether the embedding model was swapped, and whether new documents were indexed. Changing an embedding model can place query vectors and document vectors into incompatible representation spaces; evaluate carefully and plan appropriate re-embedding.

When a delete operation succeeds yet documents still appear, verify the IDs passed to delete, filter scope, namespace/collection, and chunks from older versions. The delete call may have removed only some IDs while the pipeline generated new IDs or stored duplicate records.

## 14. Testing Instrumentation

Observability must also be tested to avoid silent dashboards while business logic is failing. You do not need to call real providers in every test; you can use mock models, `SimpleMeterRegistry`, and test observation handlers.

Recommended test categories:

1. Successful embedding calls increment counters and record timers.
2. Failed embedding calls are recorded as errors while still propagating exceptions to the caller.
3. `VectorStore.add`, `delete`, and `similaritySearch` emit the expected observations or metrics per operation.
4. Batch document counts and query result counts are recorded accurately.
5. Tags contain only permitted low-cardinality values.
6. Traces link spans across observed synchronous and asynchronous steps.
7. Error logs include trace ID and error type without leaking raw text, secrets, or vectors.

Example metric test using `SimpleMeterRegistry`:

```java
SimpleMeterRegistry registry = new SimpleMeterRegistry();
Timer timer = Timer.builder("rag.embedding.duration")
    .tag("provider", "provider-a")
    .tag("outcome", "success")
    .register(registry);

timer.record(Duration.ofMillis(120));

assertThat(registry.get("rag.embedding.duration")
    .tag("provider", "provider-a")
    .timer()
    .count()).isEqualTo(1);
```

This example tests the Micrometer registry in isolation. In actual service tests, invoke the business method and assert that the registry receives the expected measurements. For observations, use a test observation registry/handler compatible with the Micrometer version in your project to verify that observations start, stop, and carry the expected key-values.

## 15. Common Observability Implementation Mistakes

**Measuring only total duration.** Total duration does not reveal whether embedding, database, or queuing is the bottleneck. Create spans or timers along meaningful boundaries.

**Double-counting operations.** A single `VectorStore.add` call can invoke the embedding model internally. Separate application-level operation metrics from model-call metrics.

**Putting IDs or content into metric tags.** This causes high cardinality and risks leaking data. Use bounded tags, or controlled logs and traces when needed.

**Tracking failures only via exceptions.** An operation that throws no exception can still write partial data, return empty lists, or leave stale chunks behind. Add record-count checks, ingestion status tracking, and retrieval evaluation.

**Ignoring retries.** Retries can mask transient errors while increasing latency and cost. Record retry counts and final outcomes.

**Enabling content logging for debugging.** Raw text, prompts, and vectors can contain sensitive data. Prefer technical metadata, trace IDs, and controlled reference IDs.

**Skipping instrumentation checks after upgrades.** Upgrading Spring AI or switching backends can change observations, metrics, or internal execution behavior. Re-verify dashboards and instrumentation tests during upgrades.

## 16. Operational Checklist

- [ ] Identify boundaries to observe: embedding, add, delete, search, and the end-to-end pipeline.
- [ ] Check built-in Spring AI instrumentation before adding custom observations.
- [ ] Metrics include call counts, latency, errors, retries, and batch sizes.
- [ ] VectorStore has distinct metrics for add, delete, and similarity search.
- [ ] Traces connect steps across ingestion and retrieval, including asynchronous workers.
- [ ] Logs are structured with trace IDs and consistent error categories.
- [ ] Metric tags use only low-cardinality attributes.
- [ ] Raw text, vectors, secrets, and sensitive data are never written to metrics/logs/traces.
- [ ] Dashboards cover latency, error rate, throughput, queue lag, retrieval quality, and cost.
- [ ] Alerts are grounded in SLOs or baselines with clear investigation playbooks.
- [ ] Tests verify metrics, observations, traces, and logs for both success and failure paths.
- [ ] Re-verify signals after upgrading Spring AI, changing embedding models, or switching vector stores.

Thorough monitoring of `EmbeddingModel` and `VectorStore` gives the engineering team visibility into the operational health of the entire RAG pipeline. When metrics reveal trends, traces pinpoint slow steps, and logs explain events, teams can resolve incidents based on evidence, control embedding costs, and maintain reliable retrieval as data, models, or backends evolve.
