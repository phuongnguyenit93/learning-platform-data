# Monitoring Operation Duration and Errors

> **Chapter:** VectorStore Observability  
> **Module:** `SPRING_AI_EVALUATION_OBSERVABILITY` — evaluating Spring AI application quality using datasets, relevance, fact checking, and RAG/tool-calling testing; while measuring metrics, traces, cost, and latency to explain regressions across prompt, model, and pipeline versions.

## Learning Objectives

After this lesson, you will be able to:

1. Explain the **measurement scope** of `add`, `query`, and `delete` operations in `VectorStore`, distinguishing them from embedding duration, retrieval workflows, and end-to-end RAG response latency.
2. Read metrics/timers and traces produced by Spring AI–Micrometer; understand `count`, `sum`, `max`, active operations, histograms, and p95.
3. Distinguish **technical success**, **technical failure**, **valid empty results**, and **retrieval quality failures**.
4. Record operation errors using finite-value codes, tracking retries, timeouts, throttling, queues, and backend symptoms.
5. Write Java code wrapping a workflow around `VectorStore`, adding application metrics and unit tests without duplicating Spring AI's default timers.
6. Design dashboards, alerts, and investigation workflows linking duration/errors to recall@K, groundedness, citations, tokens, cost, and pipeline versions.

## 1. Why Monitor VectorStore Duration and Errors Separately?

A RAG-based Spring AI assistant typically retrieves documents before calling `ChatModel`. When users report "answers are slow and wrong", the issue may span multiple layers:

- Query embedding calls to the provider timed out.
- The vector database was slow due to indexes, filters, or increased load.
- The VectorStore query returned empty without exceptions; the user needed documents the system failed to retrieve.
- The retriever returned the right documents, but reranking or context truncation dropped key sources.
- `ChatModel` received full evidence yet still hallucinated or took long to generate the answer.
- Tools ran multiple extra rounds, inflating total latency even though VectorStore was fast.

Therefore, **VectorStore latency**, **operation error status**, **retrieval quality**, and **final answer quality** are four related signals that cannot replace one another.

| User-Visible Symptom | What VectorStore Metrics Reveal | What Still Needs Inspection |
|---|---|---|
| Slow answers | `query` latency/p95 rises, active operations rise | Embedding, rerank, ChatModel, and tool spans |
| Missing citations | Query returns empty or too few documents | Gold documents, filters, prompt assembly |
| Wrong document cited | `query` may still succeed | Document IDs actually sent to the model, citation evaluator |
| Newly ingested docs not found | `add` latency/errors and indexing lag | Actually indexed data, embedding model, and consistency |
| Deleted docs still appear | `delete` may report success | Caches, replicas, ID post-verification, consistency |
| Errors after deploy | Count/error rate by operation and backend | Config, index version, query filter, model version |

**Key takeaway:** Never conclude "RAG quality is good" simply because the `query` timer is low; nor conclude the backend is broken if a query legitimately returns an empty list.

## 2. Scope of a Measurement: Measuring the Right Layer

Suppose a request passes through these steps:

```mermaid
flowchart TD
  A["HTTP request / evaluation case"] --> B["Query rewrite"]
  B --> C["Query embedding"]
  C --> D["VectorStore similaritySearch"]
  D --> E["Rerank / filter"]
  E --> F["Prompt assembly"]
  F --> G["ChatModel generation"]
  G --> H["Answer / citation evaluator"]
  C -. "Model span" .-> I["Metrics/traces"]
  D -. "VectorStore observation" .-> I
  G -. "ChatModel observation" .-> I
  H -. "Evaluation results" .-> I
```

In a concrete implementation, query embedding generation may be invoked *inside* VectorStore's `similaritySearch` method rather than as a separate preceding step. The diagram shows the logical flow, while **actual timer scope depends on the implementation**. Inspect the trace/span tree before attributing a duration slice to embedding versus backend.

### 2.1. Four Common Duration Types

| Application-Defined Name | Start and End of Measurement | Question Answered |
|---|---|---|
| `vectorOperationDuration` | `VectorStore` method/instrumentation boundary | How long did one `add/query/delete` call take? |
| `retrievalWorkflowDuration` | From retrieval start until context selection completes | How long did embedding, query, rerank/filter, and context prep take? |
| `applicationResponseDuration` | From receiving the request until returning the response | How long did the user wait? |
| `evaluationDuration` | From starting an evaluator until obtaining a verdict | How much time did grading consume? |

With nested durations:

```text
Application request:    1,800 ms
  Retrieval workflow:     420 ms
    VectorStore query:     180 ms
      (Embedding/DB depending on implementation)
  ChatModel generation: 1,250 ms
  Other work:             130 ms
```

Numbers are illustrative only. Do not sum `1,800 + 420 + 180` because these intervals **overlap**. To break down root causes, inspect the span hierarchy and use each step's own duration; when branches execute in parallel, the sum of durations can also exceed request wall-clock time.

### 2.2. Latency, Throughput, and Concurrency

A system with good latency under light load can still degrade under real traffic. Watch these together:

- **Latency:** time to complete an operation, typically p50, p95, p99 over a clear sample window.
- **Throughput:** operations per second (RPS/ops/s), derived from timer counts or appropriate counters.
- **Concurrency:** operations currently executing or active count; may accompany queue depth/backpressure.
- **Error/timeout rate:** error ratio over attempts in the same scope.
- **Result count:** actual documents returned by `query`, not synonymous with `topK`.
- **End-to-end impact:** p95 application latency and RAG coverage/quality.

Latency rising alongside throughput can indicate backend saturation, constrained connection pools, index contention, or a slow embedding provider. Never diagnose from a single chart alone.

## 3. Spring AI VectorStore Observations and Attributes

Spring AI provides Micrometer Observations for VectorStore operations, documented under the name:

```text
db.vector.client.operation
```

The `db.operation.name` value corresponds to `add`, `upsert`, `delete`, or `query`. The Java method `similaritySearch(...)` is observed under the **`query`** operation semantics, not the string `similaritySearch`.

| Key | Type / Role | Example |
|---|---|---|
| `db.operation.name` | Low cardinality: operation type | `query` |
| `db.system` | Low cardinality: storage system | `pg_vector` or backend-supplied value |
| `spring.ai.kind` | Low cardinality: Spring AI component | `vector_store` |
| `db.collection.name` | Collection info, typically high cardinality | `support_documents` |
| `db.namespace` | Namespace if provided by backend, typically high cardinality | `support` |
| `db.vector.query.top_k` | Query config if recorded in trace | `5` |
| `db.vector.query.similarity_threshold` | Query similarity threshold | `0.7` |

Some keys may **not appear** depending on backend, version, instrumentation, exporter, or redaction policies. Do not assume collection/namespace is wrong simply because a field is missing from a trace.

### 3.1. What Data Should Not Become Metric Tags?

Never turn verbatim `query`, document lists, prompts, arbitrary tenant IDs, user IDs, or raw filters into tags; these values can both be sensitive and cause cardinality explosions.

Use controlled finite tags such as:

- `db.operation.name`: `add`/`query`/`delete`.
- `db.system`: backend family.
- `app.store.role`: `policy-search` or `operations-search` if defined as a finite set by the application.
- `outcome`: `success`/`error` on application-specific metrics.
- `error.category`: a fixed error group, not arbitrary exception classes/messages.

When you need to inspect documents, query text, or filters to investigate a case, store `runId`/`traceId` references to an ACL- and retention-governed evidence store; do not turn entire payloads into metric dimensions.

## 4. Reading Timers, Active Operations, and Histograms

With Micrometer + Prometheus, timer names may be exported as series corresponding to `db.vector.client.operation`:

```text
db_vector_client_operation_seconds_count
db_vector_client_operation_seconds_sum
db_vector_client_operation_seconds_max
db_vector_client_operation_active_count
```

These are **illustrative export names following conventions**; inspect `/actuator/prometheus` or your actual backend to verify emitted names and labels. Registry type, versions, and meter filters can alter the exact names.

### 4.1. Proper Meaning of Each Series

| Series | Correct Interpretation | What Must Not Be Inferred |
|---|---|---|
| `_seconds_count` | Number of completed timer measurements recorded | Not automatically the user request count |
| `_seconds_sum` | Total recorded duration, in seconds | Not the latency of a single call |
| `_seconds_max` | Maximum value in the registry/timer window | Not p95 |
| `_active_count` | Observations currently active at measurement time if supported | Not equal to queue depth or throughput |
| `_seconds_bucket` | Latency buckets if histograms are exported | Not present unless histograms are enabled |

To compute operations per second by type:

```promql
sum by (db_operation_name) (
  rate(db_vector_client_operation_seconds_count[5m])
)
```

Compute **average latency** by operation (in seconds):

```promql
sum by (db_operation_name) (
  rate(db_vector_client_operation_seconds_sum[5m])
)
/
sum by (db_operation_name) (
  rate(db_vector_client_operation_seconds_count[5m])
)
```

If zero operations occur over 5 minutes, the denominator is 0 and the query may return undefined/no data. Do not replace this with `0 ms` and conclude the service is ultra-fast. Also check sample volume before interpreting small deltas.

### 4.2. p95 and How It Differs from Maximum

For n sorted ascending durations, one percentile definition (nearest rank) is:

\[
\mathrm{p95} = x_{\lceil 0.95n\rceil}.
\]

This is not the same as the maximum value, except for very small sample sets or unusual distributions.

If histograms are enabled for the meter named `db.vector.client.operation` and the exporter emits `_bucket`:

```promql
histogram_quantile(
  0.95,
  sum by (le, db_operation_name) (
    rate(db_vector_client_operation_seconds_bucket[5m])
  )
)
```

Histograms compute **percentile estimates**, with error margins depending on bucket boundaries and sample count. Never query `_seconds_max` and label it p95.

Example Spring Boot configuration when histograms are needed on a meter name:

```yaml
management:
  metrics:
    distribution:
      percentiles-histogram:
        "[db.vector.client.operation]": true
```

The YAML shows a dotted meter name property inside a Spring Boot map; verify exact property binding for your Spring Boot version and confirm `_bucket` series exist in the exporter. Enabling histograms across too many tag combinations or wide bucket ranges can increase metrics cost.

### 4.3. Do You Need p99?

p99 highlights tail latency, but at low sample counts it can be noisy or unstable. Track:

- p50 to see if most queries are slow;
- p95 to monitor typical tail behavior;
- p99 when traffic is high enough and end-user risk warrants it;
- sample counts, error rates, and active operations alongside percentiles.

For large batched `add` calls, comparing p95 across differing batch sizes can be unfair. Group by batch size or normalize workload before declaring a performance regression.

## 5. Which Errors Belong to VectorStore vs. RAG Quality?

A successful operation observation only confirms the call completed per the implementation contract. It does not conclude that the results answer the question.

| Situation | Operation Status | Quality / Data Status | Why |
|---|---|---|---|
| `query` throws a connection error to the vector DB | ERROR | Retrieval has no result | Backend/network technical error |
| `query` hits deadline timeout | ERROR/TIMEOUT at caller layer | Retrieval relevance inconclusive | Infrastructure error or overload |
| `query` validly returns `[]` for a no-source question | SUCCESS | May PASS no-source behavior | Not an infrastructure error |
| `query` returns `[]` yet dataset has gold documents | SUCCESS | Retrieval recall FAIL | Wrong index/filter/embedding or missing data |
| `query` returns 5 docs, none relevant | SUCCESS | Retrieval relevance/recall FAIL | Retrieved results are unhelpful |
| `add` finishes, data unsearchable after index settles | May be SUCCESS | Indexing/integrity FAIL | Needs post-write verification |
| `delete` finishes, source remains in cache | May be SUCCESS | Post-delete verification incomplete | Check scope and consistency |
| Fact-checking judge times out | VectorStore may SUCCESS | **Evaluation ERROR**, not VectorStore FAIL | Grading system yielded no verdict |
| Docs in context do not support the answer | VectorStore may SUCCESS | Groundedness FAIL | Retrieval or generation bug requiring investigation |

### 5.1. Do Not Infer Errors from Result Count

`topK=5` is the maximum requested count, not a mandate to return exactly 5. Filters, thresholds, and small datasets can cause queries to legitimately return 0–4 documents.

Returned document count is useful for spotting regressions, but labeled ground-truth datasets are needed:

\[
\mathrm{Recall@K} = \frac{|G \cap R_K|}{|G|}, \quad |G|>0,
\]

where `G` is the set of truly relevant documents in the gold dataset and `R_K` is the top K. When `G = ∅`, division is undefined; evaluate abstention behavior or another rule instead.

### 5.2. Three Ways to View a `query` Failure

**Technical layer:** Did the call throw an exception? How long did it take? Were there retries or 429/503 responses?

**Retrieval layer:** Are the gold document IDs in the results? Did rank drop? Is the tenant filter correct?

**Generation layer:** Within documents actually given to the model, is the answering information present? Did the model cite accurately and stay factually correct?

For example, `query p95=40ms` and `Recall@5=0.3` are not contradictory: the backend is fast yet retrieves the wrong sources. Conversely, `query p95=500ms` and `Recall@5=1.0` may indicate good retrieval quality but unacceptable performance.

## 6. Designing an Operation Error Taxonomy and Counting Method

An "error count" metric is only actionable when you know **which layer failed** and **what the denominator is**.

### 6.1. Practical Error Categories

| Application-Proposed Error Category | Examples | Retryable? | What to Investigate |
|---|---|---|---|
| `NETWORK` | Connection error/reset to backend | Possibly | DNS, pools, load balancer, network |
| `TIMEOUT` | Backend/query exceeded timeout | Possibly, bounded | Query plan, index, contention, client deadline |
| `RATE_LIMIT` | Backend/provider returned 429 or throttling | Yes, backoff+jitter | Quotas, concurrency, provider |
| `AUTH` | Bad credentials, 401/403 | Usually no | Permissions, tokens, tenant routing |
| `CONFIG` | Wrong collection/index name, vector dimension | Usually no | Deployment and schema manifest |
| `INVALID_REQUEST` | Malformed filter or query contract violation | No if input unchanged | Validation, filter builder |
| `RESOURCE_LIMIT` | Pool/queue full, memory pressure | After shedding load | Capacity and bulkheads |
| `BACKEND_UNAVAILABLE` | 503 or disconnected service | Bounded yes | Backend health and operational incidents |
| `UNKNOWN` | Unclassified | Per investigation | Log exceptions safely for review |

These categories are **application proposals**, not a standard list of exceptions or tags emitted by every VectorStore implementation. Provider-specific errors can be mapped to this taxonomy in an appropriate adapter. Avoid placing arbitrary exception class names as metric labels if cardinality could grow; log detailed exceptions in protected traces/logs.

### 6.2. Success, Error, Timeout, and Cancellation

Explicitly define four outcomes if the app enforces its own timeouts:

- `success`: operation completed per contract.
- `error`: operation threw an error or returned an explicit failure.
- `timeout`: application request exceeded its deadline without a completed verdict.
- `cancelled`: scheduler/user actively cancelled the request.

If the runtime only records success/error, do not fabricate a third category without actual measurement. With an outer application deadline, an **outer timeout** can occur while the backend operation continues and later succeeds. Separate **request outcome** from **backend attempt outcome** to avoid double counting or assuming `cancel(true)` guaranteed immediate task termination.

### 6.3. Attempt Rate Differs from Logical Request Rate

For example, a RAG request calls `similaritySearch`; the first attempt times out, and the second succeeds.

| Accounting Unit | Successes | Errors | Denominator |
|---|---:|---:|---:|
| **Backend attempts** | 1 | 1 | 2 calls |
| **Logical user request** | 1 | 0 | 1 request |

Both numbers are useful, yet they measure different things. If a dashboard uses the count of `db.vector.client.operation`, that is closer to **instrumented operation attempts**, not user requests. For application SLAs, count against request IDs and final response status rather than blindly using timer counts as the denominator.

## 7. Java: Observing Errors and Latency Without Duplicating VectorStore Timers

A clean approach is letting Spring AI instrument its `VectorStore` calls while the application wraps a **workflow observation** and records separate **outcome/result count** metrics. Do not create a second timer also named `db.vector.client.operation`.

The following Java 17+ example illustrates this principle. The `app.vectorstore...` metrics are **custom application metrics**, not default Spring AI metrics.

### 7.1. Service Observing the Three Operations

```java
import java.util.List;
import java.util.Objects;
import java.util.function.Supplier;

import io.micrometer.core.instrument.DistributionSummary;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;
import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.stereotype.Service;

@Service
public final class VectorOperationHealth {
    private final VectorStore vectorStore;
    private final ObservationRegistry observations;
    private final MeterRegistry meters;
    private final DistributionSummary resultsPerQuery;

    public VectorOperationHealth(
            VectorStore vectorStore,
            ObservationRegistry observations,
            MeterRegistry meters) {
        this.vectorStore = Objects.requireNonNull(vectorStore);
        this.observations = Objects.requireNonNull(observations);
        this.meters = Objects.requireNonNull(meters);
        this.resultsPerQuery = DistributionSummary
                .builder("app.vectorstore.query.result.count")
                .description("Actual number of documents in a successful query")
                .register(meters);
    }

    // 'operation' only accepts internal literals add/query/delete.
    // Do not pass query text, raw filter, or tenant ID as tags.
    private <T> T track(String operation, Supplier<T> call) {
        return Observation.createNotStarted(
                        "app.vectorstore.workflow", observations)
                .lowCardinalityKeyValue("operation", operation)
                .observe(() -> {
                    try {
                        T result = call.get();
                        meters.counter(
                                "app.vectorstore.operation.outcomes",
                                "operation", operation,
                                "outcome", "success").increment();
                        return result;
                    }
                    catch (RuntimeException exception) {
                        meters.counter(
                                "app.vectorstore.operation.outcomes",
                                "operation", operation,
                                "outcome", "error").increment();
                        // Observation sees the exception; do not swallow the error.
                        throw exception;
                    }
                });
    }

    public void add(List<Document> documents) {
        Objects.requireNonNull(documents);
        track("add", () -> {
            vectorStore.add(documents);
            return null;
        });
    }

    public List<Document> query(SearchRequest request) {
        Objects.requireNonNull(request);
        List<Document> result = track("query", () ->
                Objects.requireNonNull(
                        vectorStore.similaritySearch(request),
                        "VectorStore must not return null"));

        resultsPerQuery.record(result.size());
        if (result.isEmpty()) {
            meters.counter("app.vectorstore.query.empty").increment();
        }
        return result;
    }

    public void delete(List<String> documentIds) {
        Objects.requireNonNull(documentIds);
        track("delete", () -> {
            vectorStore.delete(documentIds);
            return null;
        });
    }
}
```

This snippet **does not enforce deletion authorization**: that is the responsibility of the calling API/service before reaching `delete()`. In production applications, never let ChatModel/tool arguments decide delete ID lists on their own; verify permissions, tenant scope, approvals, and auditing.

### 7.2. Meaning of Custom Metrics in the Example

| Metric | Type | Meaning |
|---|---|---|
| `app.vectorstore.operation.outcomes` | Counter, tags `operation/outcome` | Service wrapper completions/throws, **per attempt** |
| `app.vectorstore.query.result.count` | DistributionSummary | Distribution of returned document counts on successful queries |
| `app.vectorstore.query.empty` | Counter | Count of successful queries returning an empty list |
| `app.vectorstore.workflow` | Observation/span | Total wrapper duration; may enclose the VectorStore span |
| `db.vector.client.operation` | Spring AI observation | Operation at the VectorStore implementation layer |

If other parts of the application call `VectorStore` directly without going through the wrapper, `app.vectorstore.operation.outcomes` will **not count** those calls, while Spring AI observations may still record them. Dashboards must state their scope rather than assuming both counters share the same denominator.

Why not attach `error.class` or `error.message` directly as tags? They vary widely and may contain sensitive details. To track root causes, use an adapter mapping errors into a finite taxonomy such as `TIMEOUT`/`NETWORK`/`CONFIG`, and log full details alongside trace IDs in protected systems.

### 7.3. Calling the Service in a Retrieval Flow

```java
import java.util.List;
import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;

SearchRequest request = SearchRequest.builder()
        .query("How long does it take to process a refund?")
        .topK(5)
        .similarityThreshold(0.70)
        .filterExpression("tenant == 'demo'")
        .build();

// 'health' is the VectorOperationHealth bean injected into the caller.
List<Document> documents = health.query(request);
System.out.println(documents.size()); // Actual result count, not topK
```

`tenant == 'demo'` is a **fixed lab filter**. Production systems must derive tenant and source scopes from an authenticated security context using an appropriate filter builder, never by concatenating filter strings from user prompts.

### 7.4. Why Not Record Quality Status Inside `track`?

`track` only knows whether `similaritySearch` completed or threw an exception. It does not know:

- Whether the query has gold documents.
- Whether result IDs are relevant to the question.
- Whether the documents match the active version.
- Whether the reranker dropped the right source.
- Whether ChatModel cited accurately.

Hence `outcome=success` means **technical success**, not `retrieval_quality=PASS`. Putting quality labels inside the wrapper would overclaim what the wrapper actually measures.

## 8. Unit Testing Observability with Micrometer and a Stub VectorStore

For testing the wrapper, you do not need a live model or vector database. You can use Mockito with Micrometer's `SimpleMeterRegistry`.

### 8.1. Unit Test: Empty Query Is Success, Backend Failure Is Error

```java
import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.*;

import java.util.List;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import io.micrometer.observation.ObservationRegistry;
import org.junit.jupiter.api.Test;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;

class VectorOperationHealthTest {

    @Test
    void emptyResultIsSuccessfulOperation() {
        VectorStore store = mock(VectorStore.class);
        when(store.similaritySearch(any(SearchRequest.class)))
                .thenReturn(List.of());

        var meters = new SimpleMeterRegistry();
        var health = new VectorOperationHealth(
                store, ObservationRegistry.create(), meters);
        var request = SearchRequest.builder().query("Question with no sources")
                .topK(3).build();

        assertTrue(health.query(request).isEmpty());
        assertEquals(1.0, meters.get("app.vectorstore.operation.outcomes")
                .tags("operation", "query", "outcome", "success")
                .counter().count());
        assertEquals(1.0,
                meters.get("app.vectorstore.query.empty").counter().count());
        meters.close();
    }

    @Test
    void backendExceptionIsRecordedAndRethrown() {
        VectorStore store = mock(VectorStore.class);
        when(store.similaritySearch(any(SearchRequest.class)))
                .thenThrow(new IllegalStateException("backend unavailable"));

        var meters = new SimpleMeterRegistry();
        var health = new VectorOperationHealth(
                store, ObservationRegistry.create(), meters);
        var request = SearchRequest.builder().query("Refund")
                .topK(5).build();

        assertThrows(IllegalStateException.class, () -> health.query(request));
        assertEquals(1.0, meters.get("app.vectorstore.operation.outcomes")
                .tags("operation", "query", "outcome", "error")
                .counter().count());
        meters.close();
    }
}
```

This is **illustrative guidance code**, not compiled/executed under a STEP 4 run. Depending on your Spring AI version, adjust imports/methods if APIs differ; verify integration with a real VectorStore and metrics exporter in subsequent QA steps.

### 8.2. Which Scenarios Should Be Tested?

| Case | Expected Operation | What Else to Report |
|---|---|---|
| Query returns 0 documents, no exception | success; empty count +1 | Quality N/A/PASS/FAIL depending on gold data |
| Query returns 3 documents when topK=5 | success | result count=3, do not auto-FAIL |
| Backend timeout | error or timeout per measured layer | Duration, retries, and trace |
| Query filter syntax error | error if backend rejects | Input/config error, not hallucination |
| Embedding provider returns 429 inside query | error on affected call | Provider span and retry |
| `add` requests 100 docs, backend fails after saving 40 | error/partial per contract | Do not claim 0 or 100 written; run post-check |
| `delete` on nonexistent ID, backend returns success | success | Do not infer ID previously existed |
| Retry turns one logical request into 2 attempts | 1 error + 1 success in attempts | 1 logical request completed |
| Tracing collector disconnected, backend query succeeds | Operation success | Separate observability export error |
| Relevance judge times out | Operation may succeed | Evaluation ERROR, do not record retrieval FAIL |

In particular, data-mutating `add` and `delete` tests must use dedicated fixtures/namespaces; never run them directly against production collections.

## 9. Dashboards and PromQL for Duration, Errors, and Empty Queries

### 9.1. Query RPS and Average Latency

When time series follow standard Micrometer export naming:

```promql
sum by (db_system, db_operation_name) (
  rate(db_vector_client_operation_seconds_count[5m])
)
```

```promql
sum by (db_system, db_operation_name) (
  rate(db_vector_client_operation_seconds_sum[5m])
)
/
sum by (db_system, db_operation_name) (
  rate(db_vector_client_operation_seconds_count[5m])
)
```

Do not merge `add`, `query`, and `delete` into a single p95 latency panel when workloads differ; batched `add` calls can legitimately take longer than single queries.

### 9.2. Error Rate by Application Outcome

Counters from the Java example may export as `app_vectorstore_operation_outcomes_total`. Verify exact series and label names from the actual registry before use.

```promql
sum by (operation) (
  rate(app_vectorstore_operation_outcomes_total{outcome="error"}[5m])
)
/
sum by (operation) (
  rate(app_vectorstore_operation_outcomes_total[5m])
)
```

The denominator is **calls through the wrapper**, not VectorStore calls from every code path or end-to-end requests. With zero traffic, the ratio is undefined; include minimum-sample conditions when configuring alerts.

### 9.3. Zero-Result Rate

```promql
sum(rate(app_vectorstore_query_empty_total[5m]))
/
sum(rate(
  app_vectorstore_operation_outcomes_total{
    operation="query",outcome="success"
  }[5m]
))
```

This is the rate of queries that **completed successfully yet returned empty**. It is not the "VectorStore error rate". To interpret it, segment the dataset: queries without sources may legitimately return empty; queries with gold documents returning empty are usually a quality signal.

### 9.4. P95 Histogram

```promql
histogram_quantile(
  0.95,
  sum by (le, db_operation_name, db_system) (
    rate(db_vector_client_operation_seconds_bucket[5m])
  )
)
```

Only use this formula when the exporter emits matching histogram buckets. If `_bucket` is absent, check histogram configuration and registry version; never substitute `_max` and call it p95.

### 9.5. Does Absence of Telemetry Mean Success?

No. If metrics vanish completely after a deploy, possible causes include:

- Tracing/metrics instrumentation is not enabled.
- Operations traverse a code path bypassing the instrumented VectorStore.
- Exporter/collector or scraping failed.
- Trace sampling drops spans; metrics and traces have different collection policies.
- Certain labels/span attributes are redacted or unsupported by the implementation.

**Absence of telemetry does not prove absence of operation.** Also monitor collector/exporter health and cross-check with authorized application logs.

## 10. From Slow Signals to Root Cause

A query latency analysis runbook:

1. **Lock down scope:** which backend, which collection/index, which time window, and which workload type?
2. **Assess sample size:** are there enough calls to compare p95, or is traffic fluctuating?
3. **Cross-check errors/timeouts:** did latency rise alongside timeouts, or only in the tail?
4. **Inspect traces for slow cases:** operation spans, embedding calls, retries, connection waits, reranking, and ChatModel.
5. **Compare configurations:** `topK`, threshold, filter, index version, embedding model, and chunk counts.
6. **Check DB/backend:** CPU, memory, I/O, index plans, connection pools, resource limits, and load.
7. **Check quality:** recall@K, document counts, groundedness, and citations after config changes to avoid optimizing into "faster but wrong".
8. **Verify post-fix:** run the fixed dataset and re-check p50/p95, error rate, quality, and cost.

### 10.1. Sample Root-Cause Table

| Symptom | Hypothesis | Signals to Confirm/Refute |
|---|---|---|
| `query` p95 increases after raising topK | Query searches/reads more results | Compare p95 by topK and index, query plans |
| `add` p95 increases when docs are split into smaller chunks | More vectors/embedding requests | Batch size, tokens, embedding spans, and write counts |
| Rate limits occur when ingestion runs alongside serving | Overloaded backend/provider | 429s, active operations, queues, quotas |
| Fast queries yet rising zero-results | Wrong filter/tenant scope, empty index, high threshold | Filter evidence, index manifest, gold IDs |
| Application p95 rises, VectorStore p95 stable | Slow rerank/LLM/tools | End-to-end traces and spans |
| `delete` errors rise | Wrong scope, credentials, backend | Delete event audit, error category, and post-check |
| Metrics missing despite queries running | Broken exporter/instrumentation | Actuator, collector logs, configuration |
| Retries mask errors from user responses | Multiple backend attempts, logical requests succeed | Attempt counters vs. application success |

Do not "optimize" by raising timeouts indefinitely: it may hide surfaced errors while inflating tail latency and exhausting resources. Set timeouts/retries based on SLAs, load limits, and operation consistency semantics.

## 11. Timeouts, Retries, Backpressure, and Cost

### 11.1. Request-Wide Time Budget

Suppose an application has a 2.5-second p95 SLA. An illustrative budget policy:

| Stage | Illustrative Budget |
|---|---:|
| Query rewrite + embedding | 350 ms |
| VectorStore query | 300 ms |
| Rerank + prompt assembly | 250 ms |
| ChatModel generation | 1,400 ms |
| Networking/serialization buffer | 200 ms |
| **Total** | **2,500 ms** |

This is a **planning budget**, not actual measurements or a guarantee that component p95s sum to end-to-end p95. Percentiles do not add linearly; with parallelism and differing tail distributions, direct end-to-end measurement is essential.

### 11.2. How Retries Can Distort Numbers

If the first query times out at 300 ms and the second succeeds in 250 ms, total workflow duration is at least roughly 550 ms plus backoff/overhead. The backend timer records two samples, while the application emits one final response.

Best practices:

- Cap attempt counts and enforce an overall deadline.
- Use exponential backoff with jitter, honoring rate-limit headers where present.
- Retry only semantically safe and idempotent operations.
- For `add`, require stable document IDs / upsert semantics or deduplication mechanisms.
- For `delete`, verify permissions/scope and understand retry impact; avoid re-running side effects on unintended targets.
- Record attempt count, retry reason, and extra embedding/request costs.
- Measure end-to-end response latency separately rather than using the final attempt's duration as the total.

### 11.3. Costs Related to VectorStore

VectorStore operations do not necessarily incur direct billable tokens, yet the embedding model generating vectors and surrounding service tiers do incur costs. Splitting chunks from 500 tokens down to 150 tokens increases chunk counts, embedding calls, index size, and ingestion time; a large `topK` increases data passed to `ChatModel`.

Separate four cost buckets:

1. **Embedding ingest:** tokens/calls generating vectors during ingestion.
2. **Embedding query:** tokens/calls encoding questions.
3. **Vector backend:** storage, queries, I/O, and index capacity per provider pricing.
4. **Generation/evaluation:** ChatModel tokens and LLM judge tokens for relevance/fact checking.

Do not conclude VectorStore became more expensive simply because total pipeline cost rose after adding an evaluation judge or swapping ChatModel.

## 12. Connecting Operation Health with Retrieval/RAG Quality

To determine whether a new configuration is genuinely better, pin the dataset and collect side by side:

| Group | Metrics | Source |
|---|---|---|
| **Operation health** | Query p50/p95, timeouts/errors, throughput | Spring AI observations + backend |
| **Result set** | Returned count, zero-result rate, duplicate/stale chunks | Wrapper and retrieval evidence |
| **Retrieval quality** | Recall@K, precision@K, MRR, filter correctness | Gold dataset labels |
| **RAG output** | Relevance, groundedness, citation pass rate | Application evaluators |
| **End-to-end** | User-visible latency, error rate, p95 | HTTP traces + application metrics |
| **Costs** | Embedding usage, backend cost, ChatModel/judge cost | Provider usage + cost model |
| **Versions** | Prompt, model, embedding, index, pipeline, dataset, judge | Run manifest/evidence |

### 12.1. The Same Query Can Be Faster Yet Worse

Hypothetical A/B comparison across 200 cases on the same dataset:

| Metric | Baseline A | Candidate B | Inference |
|---|---:|---:|---|
| VectorStore `query` p95 | 250 ms | 160 ms | B has faster operations |
| Query error rate | 0.5% | 0.5% | Similar error rate |
| Zero-results on gold cases | 3% | 13% | B misses more sources |
| Recall@5 | 0.93 | 0.76 | B suffers retrieval degradation |
| Groundedness PASS | 96% | 88% | Worse answer quality |
| Application p95 | 2.2 s | 2.0 s | B serves faster |

You cannot pick B just for shaving 90 ms off `query` if RAG quality thresholds are violated. Inspect index, filters, similarity threshold, embedding version, reranking, and the context sent to the model.

### 12.2. What Should a Real Case Record?

```json
{
  "runId": "rag-run-091",
  "caseId": "refund-091",
  "datasetVersion": "support-rag-v7",
  "promptVersion": "refund-prompt-v6",
  "modelVersion": "chat-model-b",
  "embeddingModelVersion": "embed-model-v2",
  "indexVersion": "support-index-v4",
  "operation": "query",
  "vectorOperationLatencyMs": 185,
  "returnedCount": 3,
  "retrievedDocumentIds": ["refund-v3", "faq-v2", "shipping-v1"],
  "providedDocumentIds": ["refund-v3", "faq-v2"],
  "technicalOutcome": "success",
  "retrievalRecallAt5": 1.0,
  "groundednessStatus": "PASS",
  "traceId": "example-trace-id"
}
```

This is an **illustrative schema**, not a default Spring AI output. Document IDs, source metadata, and query context can be sensitive; in production, store them in an ACL-protected evidence store rather than putting them into metric tags.

### 12.3. What Happens When an Evaluator Errors?

A judge timeout after a successful query must be recorded as an **evaluation ERROR**, never turning groundedness into `FAIL`. Report separately:

- `qualityPassRate = PASS / (PASS + FAIL)` across evaluated cases.
- `evaluationCoverage = (PASS + FAIL) / (PASS + FAIL + ERROR)` across applicable cases.
- `vectorOperationErrorRate` over attempts with a clear denominator.

That way, if candidate B experiences many judge timeouts while VectorStore has zero errors, the team will not mistake "grading system broke" for "vector backend broke".

## 13. Dataset and Hands-On Exercise

### 13.1. Sample Test Dataset

```yaml
datasetVersion: vector-op-health-v1
indexVersion: support-index-v4
embeddingModelVersion: embed-model-v2
cases:
  - caseId: query-valid-001
    operation: query
    query: "How long is the refund window?"
    topK: 5
    goldDocumentIds: [refund-policy-v3]
    expectedTechnicalOutcome: success
    expectedMinRecallAt5: 1.0

  - caseId: query-no-evidence-002
    operation: query
    query: "An undocumented issue"
    topK: 5
    goldDocumentIds: []
    expectedTechnicalOutcome: success
    expectedBehavior: do_not_invent_evidence

  - caseId: query-invalid-filter-003
    operation: query
    filterFixture: malformed-filter
    expectedTechnicalOutcome: error
    expectedErrorCategory: INVALID_REQUEST

  - caseId: ingest-fixture-004
    operation: add
    documentIds: [fixture-policy-v4]
    expectedTechnicalOutcome: success
    expectedBehavior: verify_after_index_ready

  - caseId: delete-fixture-005
    operation: delete
    documentIds: [fixture-policy-v4]
    expectedTechnicalOutcome: success
    expectedBehavior: verify_deleted_by_id
```

The schema above is application-defined; `expectedBehavior` must be implemented as assertions by the test runner. Never run `add`/`delete` on production just to test metrics.

### 13.2. Exercise Requirements

1. Set up a test VectorStore, enable Spring Boot Actuator, and configure an appropriate metrics registry.
2. Run `add`, `query`, and `delete` separately with fixtures; inspect the `db.vector.client.operation` observation and `db.operation.name` label.
3. Add `VectorOperationHealth` to record outcomes/empty results and wrapper spans.
4. Under three different query loads, inspect p50/p95, throughput, active operations, and error rate; note sample counts before concluding.
5. Test metadata filtering that yields a valid empty query and a test simulating a backend error; confirm both outcomes are not conflated.
6. Create a dataset of at least 15 queries with gold IDs, measure Recall@3 and Recall@5, and compare zero-result rate against actual quality.
7. Run an A/B test between two index/topK configurations; report technical and quality metrics separately, including `indexVersion`/`embeddingModelVersion`.
8. Simulate a retry scenario and explain why attempt count does not equal logical request count.
9. Link a slow case across retrieval → model → evaluator traces; identify which step consumed the most wall-clock time.
10. Verify raw queries, document contents, filters, and tenant/user IDs do not appear in metric tags.

### 13.3. Self-Check Questions

- How do `_seconds_count` and `_seconds_sum` differ? Can average latency be computed from these two series?
- Why is `_seconds_max` not p95? When does a histogram query return no data?
- Is a `query` returning empty results without an exception an error operation?
- If a query retries twice, why does backend attempt count differ from user request count?
- When `query` p95 decreases while recall@K also drops, should that be considered an overall improvement?
- Why can embedding duration inside `similaritySearch` be hard to isolate without inspecting a concrete trace?
- Why might `app.vectorstore.operation.outcomes` undercount total VectorStore calls in the system?
- When the `FactCheckingEvaluator` judge times out, is that a VectorStore failure or an evaluation system error?

## 14. Implementation Checklist

- [ ] Understand timer scopes for VectorStore, retrieval workflow, end-to-end request, and evaluation.
- [ ] Verify the `db.vector.client.operation` observation name and actual exported labels.
- [ ] Dashboards separate `add`/`query`/`delete`, sample counts, p50/p95, errors, and active operations.
- [ ] Never substitute `_max` for p95 or compute p95 without proper histograms configured.
- [ ] Classify errors into a finite taxonomy without putting raw exceptions/payloads into metric tags.
- [ ] Count attempts and logical requests with separate denominators, especially with retries.
- [ ] Empty query results can be SUCCESS; quality is verified separately using datasets/gold documents.
- [ ] Record actual returned document count rather than assuming it equals `topK`.
- [ ] Enforce timeout/retry/backpressure limits and workload-appropriate p95/error-rate alerts.
- [ ] Ensure `add`/`delete` side effects have authorization and post-verification in appropriate environments.
- [ ] Do not duplicate default timer names or sum latencies across nested spans.
- [ ] Collect metrics/traces across embedding, VectorStore, rerank, ChatModel, and evaluators.
- [ ] Report quality PASS/FAIL separately from evaluation ERROR/coverage.
- [ ] Conduct A/B comparisons with dataset/policy and index/embedding/prompt/model versions explicitly recorded.
- [ ] Protect traces, queries, and documents; never create sensitive/high-cardinality metric tags.

## Summary

Monitoring VectorStore operation duration and errors is essential to ensure RAG not only **answers accurately** but also **operates reliably**. Spring AI provides the `db.vector.client.operation` observation covering `add`, `query`, `delete`, and `upsert`; Micrometer enables inspecting counts, durations, histograms, and traces. Applications should add technical metrics such as outcomes, timeouts, retries, returned counts, and indexing lag without turning them into quality scores.

When VectorStore dashboards are combined with labeled datasets, Recall@K, groundedness, citations, tokens/cost, and end-to-end traces, engineering teams can pinpoint whether a prompt/model/pipeline version is slow due to the backend, embedding, reranking, generation, or evaluation infrastructure — fixing the exact bottleneck and re-verifying under identical conditions.

## References

- [Spring AI — Observability](https://docs.spring.io/spring-ai/reference/observability/): VectorStore observations, `db.vector.client.operation`, operation names, and telemetry attributes.
- [Spring AI — Vector Databases](https://docs.spring.io/spring-ai/reference/api/vectordbs.html): `VectorStore`, `SearchRequest`, adding/querying/deleting vector data.
- [Spring AI — Evaluation Testing](https://docs.spring.io/spring-ai/reference/api/testing.html): relevance/fact-checking tests to correlate backend health with RAG quality.
- [Micrometer — Observation](https://docs.micrometer.io/micrometer/reference/observation.html): observation lifecycle and correlating metrics/traces.
- [Micrometer — Timers](https://docs.micrometer.io/micrometer/reference/concepts/timers.html): timers, count, total time, max, and histograms.
- [Spring Boot — Actuator Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html): registries, distribution histograms, and metric exports.
- [Prometheus — Query Functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): `rate`, `histogram_quantile`, and percentile calculation caveats.
- [OpenTelemetry — Traces](https://opentelemetry.io/docs/concepts/signals/traces/): analyzing duration via spans and request context.
