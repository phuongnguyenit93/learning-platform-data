# Capturing Top-K, Similarity Thresholds, and Filters by Support Level

> **Chapter:** VectorStore Observability  
> **Module:** `SPRING_AI_EVALUATION_OBSERVABILITY` — evaluating Spring AI application quality using datasets, relevance, fact checking, and RAG or tool-calling testing; while measuring metrics, traces, cost, and latency to detect root causes of regressions across prompt, model, and pipeline versions.

## Learning Objectives

After this lesson, you will be able to:

1. Explain the meaning of the three retrieval parameters in `SearchRequest`: `topK`, `similarityThreshold`, and `filterExpression`.
2. Capture the **requested values**, **effectively applied values (where verifiable)**, and **actual returned results** of a VectorStore query.
3. Distinguish data provided by Spring AI Observation from instrumentation the application must add itself, especially when a backend does not support or export an attribute.
4. Design safe metric labels and place query/filter contents into controlled traces/evidence instead of accidentally leaking PII or inflating cardinality.
5. Evaluate the impact of top-k, threshold, and filters on Recall@K, Precision@K, zero-results, latency, cost, and RAG quality.
6. Implement a Java service using `VectorStore`, `SearchRequest`, and Micrometer; unit test with stubs over a labeled dataset and compare pipeline versions.

## 1. Problem: Knowing `query` Succeeded Is Not Enough

A policy assistant application answers "How long does a refund take?" using RAG. The trace shows the VectorStore call completed in 48 ms. However, run A retrieved the current refund policy, while run B returned an exchange guide, causing the model to answer wrong.

To explain the difference, the engineering team needs the **retrieval configuration** from both runs:

- How many documents did `topK` request?
- What was `similarityThreshold` set to?
- Did `filterExpression` filter by tenant, document type, and active version?
- Which VectorStore, index, embedding model, and version were used?
- Does the backend actually support and enforce those conditions per contract?
- How many documents did the query return, and were they the right relevant ones?
- After reranking and context truncation, which documents did the model actually receive?

The three parameters `topK`, `similarityThreshold`, and `filterExpression` express the application's **retrieval intent**. Observations help record part of that intent and technical execution. Yet concluding **what actually happened** requires actual results, backend configuration, and pipeline evidence.

### 1.1. Data Flow to Observe

```mermaid
flowchart TD
    A["Question + authenticated scope"] --> B["Build SearchRequest"]
    B --> C["topK, threshold, filter"]
    C --> D["VectorStore similaritySearch"]
    D --> E["Retrieved candidates + scores/IDs"]
    E --> F["Rerank / deduplicate / truncate"]
    F --> G["Provided context"]
    G --> H["ChatModel answer"]
    H --> I["Relevance / groundedness / citation"]
    B --> J["Requested configuration evidence"]
    D --> K["Micrometer operation metrics/traces"]
    E --> L["Retrieved result evidence"]
    G --> M["Prompt-context evidence"]
    J --> N["Comparison by case/version"]
    K --> N
    L --> N
    M --> N
    I --> N
```

**Never equate `SearchRequest.topK = 5` with "the model saw five documents".** VectorStore may return fewer than five results; a reranker may pick three; the prompt may only have room for two.

## 2. Understanding the Three Search Parameters

### 2.1. `topK`: Limiting Requested Result Count

`topK` is the number of nearest documents the application wants back from vector search. For example:

```java
SearchRequest request = SearchRequest.builder()
        .query("Current refund policy")
        .topK(5)
        .build();

List<Document> documents = vectorStore.similaritySearch(request);
```

Assuming the implementation honors the limit, the returned document count can range from 0 to 5. It is **not guaranteed to always equal 5** because authorized sources may be scarce, thresholds may filter items out, indexes may still be syncing, or the query may match nothing.

If an implementation returns more than `topK` or ignores the parameter, check the exact version's API/contract, instrumentation, and actual output; never silently truncate results and pretend the backend enforced it.

| Value | Potential Benefit | Cost/Risk |
|---|---|---|
| `topK = 1` | Less context, faster on some backends | Misses supporting evidence |
| `topK = 3` | Relatively compact source set | May miss a crucial fourth document |
| `topK = 5` | Balances coverage and cost in some datasets | Increases context/rerank workload |
| `topK = 20` | Higher chance of surfacing rare sources | May raise latency, tokens, noise, and unintended exposure risk if filters fail |

These trade-offs are **not monotonic across all systems**. Backends optimize top-k with different algorithms; raising K may improve Recall@K while diluting prompt focus. Measure on a dataset rather than picking K from a single example.

### 2.2. `similarityThreshold`: Result Acceptance Threshold

`similarityThreshold` describes the minimum threshold for a result to be considered similar enough under the **score/metric semantics and handling of the implementation**.

```java
SearchRequest request = SearchRequest.builder()
        .query("Refund window")
        .topK(5)
        .similarityThreshold(0.75)
        .build();
```

Example using normalized similarity scores following the **higher score is better** convention:

| Document | Hypothetical Score | Threshold 0.70 | Threshold 0.85 |
|---|---:|---|---|
| `refund-policy-v3` | 0.93 | Keep | Keep |
| `refund-faq-v2` | 0.81 | Keep | Drop |
| `returns-policy` | 0.76 | Keep | Drop |
| `shipping-guide` | 0.61 | Drop | Drop |

These scores are **illustrative fixtures**, not real measurements from PGvector, Qdrant, or Spring AI. Score ranges and meanings vary across backends, distance metrics, and Spring AI adapter conversions. Never treat `0.85` cosine similarity as a universal constant across all backends or embedding models.

**Important:** Some vector stores apply thresholds directly in backend queries; others filter results at the client/adapter layer, or lack exact support in certain versions. That affects result counts, rankings, latency, and measurement boundaries. Check version-specific documentation and test empirically to verify.

### 2.3. `filterExpression`: Restricting Eligible Documents

Filters use metadata conditions or equivalent structures to select **documents that are authorized and relevant** to the query.

```java
SearchRequest request = SearchRequest.builder()
        .query("How long does a refund take?")
        .topK(5)
        .similarityThreshold(0.75)
        .filterExpression("tenant == 'demo' && docType == 'POLICY'")
        .build();
```

`tenant = demo` here is only a lab fixture. In production, the tenant must come from an **authenticated security context**. Never use a user-typed `tenant` or one inferred by a model to make authorization decisions.

Filters can select by:

- Tenant or user access scope.
- Document type (`docType = POLICY`, `FAQ`, `ORDER_GUIDE`).
- Region/language (`locale = vi-VN`).
- Version or validity time window, if the data and backend support those semantics.
- Source or publication state (`published = true`).

A filter recorded in a trace does not prove the backend **enforced** it. It is critical to verify every returned document belongs to the authorized scope while service/backend authorization boundaries block over-privileged queries.

### 2.4. How the Three Parameters Interact

Suppose a dataset has 1,000 chunks:

1. **Filter** removes other tenants' documents, leaving 80 valid chunks.
2. **Similarity search** ranks candidates by vector similarity.
3. **Threshold** drops documents below the cutoff.
4. **topK** caps the returned result count.

Actual execution order may differ: backends may pre-filter before approximate nearest-neighbor search, post-filter after candidate retrieval, or use pushdown combinations. Two strategies need not produce the same result set without increasing the candidate pool, especially under highly selective filters.

**Do not assume the sequence above is every backend's execution plan.** It is only a mental model for understanding interactions. When confirmation is needed, inspect store docs, execution plans, or measurements on known fixtures.

## 3. What Does "Capturing by Support Level" Actually Mean?

In a multi-backend system, two separate concepts must be recorded independently:

- **Backend capability:** which parameters does the store support, and how does it execute them?
- **Telemetry capability:** does the observation/tracer export the requested parameters?

A VectorStore may **correctly enforce a filter** yet omit the filter string from traces for data protection. Conversely, the application may log `requested.filter = ...` in a trace when the backend might not have applied it. Therefore, never use **attribute presence** as a substitute for functional testing.

### 3.1. Capability Matrix by Backend/Version

Maintain a capability matrix measured from the **deployed implementation and version**, rather than copying a generic chart and treating it as eternal truth.

| Capability to Verify | Test Question | What to Record |
|---|---|---|
| `topK` | For K=3/5, does returned count stay ≤ K? | `SUPPORTED` / `UNSUPPORTED` / `UNKNOWN`, evidence |
| `similarityThreshold` | Does changing threshold alter results per contract? | Status, fixture scores/ranks, version |
| Metadata filter | Does tenant/source-type filtering block out-of-scope docs? | Isolation tests and accurate filtering |
| Filter expression grammar | How are `==`, `&&`, `in`, nested conditions supported? | Flag per specific capability |
| Filter pushdown | Filtered at backend or post-processed? | `BACKEND` / `CLIENT` / `UNKNOWN` |
| Reported similarity score | Are scores present and comparable? | Score semantics, normalization, and missing state |
| Telemetry `topK` | Does the trace include the top-k attribute? | `EXPORTED` / `REDACTED` / `NOT_SUPPORTED` |
| Telemetry threshold | Does the trace include similarity threshold? | Same, plus collector version |
| Telemetry filter | Are filter contents actively masked? | Privacy mode and audit evidence |

`SUPPORTED` means **verified under a specific version/condition**, not forever. `UNKNOWN` is appropriate when evidence is lacking—never default to PASS.

### 3.2. Example Capability Record

```yaml
capabilityManifestVersion: vector-query-capabilities-v2
backendFamily: pg_vector
springAiAdapterVersion: "record-actual-version"
indexVersion: support-index-v5
testedAt: "2026-11-27T10:00:00Z"

capabilities:
  topK:
    status: SUPPORTED
    evidenceCaseId: capability-topk-001
  similarityThreshold:
    status: SUPPORTED
    scoreContract: "documented-by-this-adapter-version"
    evidenceCaseId: capability-threshold-002
  metadataFilter:
    status: SUPPORTED
    enforcement: BACKEND
    evidenceCaseId: capability-filter-003
  telemetryFilterContent:
    status: REDACTED
    reason: PRIVACY_POLICY
```

These values are **examples**, not actual PGvector test results. Record `enforcement: BACKEND` only after documentation/traces/tests confirm it. When unclear, set `UNKNOWN`. The manifest belongs to the application, not a default Spring AI schema.

## 4. Relevant Attributes in Spring AI VectorStore Observations

Spring AI describes observations for VectorStore operations under the name:

```text
db.vector.client.operation
```

Common keys:

| Attribute | Role | Example |
|---|---|---|
| `db.operation.name` | Invoked operation | `query` |
| `db.system` | Backend family | `pg_vector` |
| `spring.ai.kind` | Component category | `vector_store` |
| `db.collection.name` | Dataset/index name if present | `policy_chunks_v3` |
| `db.namespace` | Namespace if supported | `support` |

Query fields documented by Spring AI under **high-cardinality** attributes may include:

| Attribute | Value/Meaning | Notes |
|---|---|---|
| `db.vector.query.top_k` | Requested result count | Not actual returned document count |
| `db.vector.query.similarity_threshold` | Requested threshold | Does not prove backend enforcement |
| `db.vector.query.filter` | Query filter expression | May contain tenant IDs, business values, PII |
| `db.vector.query.content` | Query text content | Risk of exposing user data |
| `db.vector.query.response.documents` | Returned document contents if logging enabled | Can be very long and sensitive |

Depending on **Spring AI version, backend, observability toggles, sampling, and exporter policies**, some attributes may not appear. The goal is to read fields accurately **when provided**, rather than expecting every store to emit identical sets.

### 4.1. Low-Cardinality Metric Tags vs. High-Cardinality Trace Attributes

Some combinations are safer for grouping metrics:

| Tag | Finite Set Example | Notes |
|---|---|---|
| `db.operation.name` | `add, query, delete, upsert` | Spring AI observation |
| `db.system` | `pg_vector, qdrant, redis` | Verify actual backend value |
| `app.store.role` | `policy-search, order-search` | Application-defined and governed |
| `app.filter.profile` | `public-policy, tenant-policy` | Policy label, **not** raw filter |
| `app.retrieval.config.version` | `retrieval-v5, retrieval-v6` | Tag only if version count in the window is small |

Conversely, never turn `db.vector.query.content`, full `db.vector.query.filter`, or user/tenant IDs into metric labels. Sending them to Prometheus can trigger a **cardinality explosion** and create security risks.

Even `topK` or threshold — though seemingly just numbers — can take many values if APIs allow arbitrary inputs. To aggregate metrics by ranges, use **finite buckets** such as `k_bucket = "1-3"/"4-8"/"9+"` or group by `retrievalConfigVersion`; never tag every decimal value automatically.

### 4.2. Keep Returned-Document Logging Off Unless Authorized

Example Spring Boot configuration:

```yaml
spring:
  ai:
    vectorstore:
      observations:
        log-query-response: false
```

In Spring AI documentation, `spring.ai.vectorstore.observations.log-query-response` defaults to `false`. **Do not switch it to `true`** just to grab grading data, as it can dump full document contents into traces/logs. If evaluation needs evidence, store a minimized snapshot with separate ACLs and retention, linked by `runId` or `traceId`.

Do not treat this property as an "all-telemetry security switch"; also audit query/filter attributes, custom logging, tracing exporters, and storage config.

### 4.3. Three Levels of Knowing What Happened

| Level | Data | What Can Be Concluded |
|---|---|---|
| **Requested** | `SearchRequest.topK`, threshold, filter profile | How the application asked the backend to process the query |
| **Observed** | Operation span, latency, errors, returned count, result IDs | What the call returned at runtime |
| **Verified effective** | Capability tests, backend query plans/contracts, filter isolation assertions | Conditions were actually enforced as promised under tested conditions |

A system should maintain all three levels when auditing is required, especially for tenant filters. If "effective" cannot be measured, report `UNKNOWN` rather than promoting `requested` to `verified`.

## 5. Designing Per-Query Evidence for A/B Comparisons

A retrieval record should link requested parameters, returned documents, and versioned configuration:

```json
{
  "runId": "rag-run-118",
  "caseId": "refund-118",
  "datasetVersion": "support-rag-v8",
  "promptVersion": "refund-prompt-v6",
  "chatModelVersion": "chat-model-b",
  "embeddingModelVersion": "embedding-model-b",
  "pipelineVersion": "rag-pipeline-v7",
  "indexVersion": "policy-index-v5",
  "backendFamily": "pg_vector",
  "retrievalConfigVersion": "retrieval-policy-v3",
  "requested": {
    "topK": 5,
    "similarityThreshold": 0.75,
    "filterProfile": "tenant-policy"
  },
  "capabilityEvidenceVersion": "vector-query-capabilities-v2",
  "retrievalCaptured": true,
  "returnedCount": 3,
  "retrievedDocumentIds": [
    "refund-policy-v3",
    "refund-faq-v2",
    "returns-policy-v2"
  ],
  "providedContextIds": [
    "refund-policy-v3",
    "refund-faq-v2"
  ],
  "vectorStoreLatencyMs": 54,
  "traceId": "example-trace-id"
}
```

This is an **application-designed schema**. `filterProfile` is a stable internal policy name; if exact filter reconstruction is needed for a run, save the controlled expression (or policy/AST snapshot) in an **authorized evidence store**, not as plaintext in metrics.

### 5.1. How Should Filters Be Stored When Needed?

For a tenant filter:

```text
tenant == 'tenant-0732' && status == 'PUBLISHED'
```

Putting this verbatim into a metric tag leaks identifiers and spawns thousands of time series. A better approach:

```json
{
  "filterProfile": "tenant-published",
  "filterPolicyVersion": "tenant-filter-v4",
  "filterEvidenceRef": "evidence://runs/rag-run-118/filter",
  "filterCaptureStatus": "CAPTURED",
  "filterEnforcementStatus": "VERIFIED_BY_POLICY_TEST"
}
```

`filterEvidenceRef` must point to an **actually persisted artifact** with version/digest/ACL; do not treat a made-up URI as evidence. `VERIFIED_BY_POLICY_TEST` should only be attached when test results verify scope under tested conditions, not based solely on policy name.

### 5.2. Missing Telemetry vs. Missing Evaluation Data

- `db.vector.query.filter` is **absent from traces** due to redaction, yet the app holds a policy snapshot and full source capture: evaluators can still grade.
- A dataset requires isolation verification, but **no event/source** shows which filter was actually applied: isolation evaluation should report `ERROR` (missing evidence), not auto-PASS.
- Filter enforcement evidence exists, yet results contain another tenant's document: `FAIL` on authorization/filter correctness, even if the query operation returned success.
- A case requires no filter per policy and has no source restrictions: the filter-specific criterion may be `NOT_APPLICABLE` if policy permits.

Criteria for **N/A**, **FAIL**, and **ERROR** must be explicitly defined so capture failures or backend incidents are never masked.

## 6. Java 17+ Example: Safely Capturing Search Parameters

This example uses `VectorStore` and Micrometer, placing a **separate** workflow observation around `similaritySearch`. Spring AI already instruments the VectorStore layer; do not create a second timer named `db.vector.client.operation`.

### 6.1. Input Configuration and Result Types

```java
import java.util.List;
import java.util.Objects;
import java.util.Set;

import org.springframework.ai.document.Document;

public final class RetrievalContracts {
    private RetrievalContracts() {}

    // filterExpression is an expression ALREADY safely built by policy.
    // filterProfile is a label from a finite catalog for metrics.
    public record RetrievalConfig(
            int topK,
            double similarityThreshold,
            String filterProfile,
            String filterExpression,
            String configVersion) {

        private static final Set<String> ALLOWED_PROFILES =
                Set.of("public-policy", "tenant-policy", "no-filter");

        public RetrievalConfig {
            if (topK < 1 || topK > 100) {
                throw new IllegalArgumentException("topK outside lab limits");
            }
            if (!Double.isFinite(similarityThreshold)
                    || similarityThreshold < 0
                    || similarityThreshold > 1) {
                throw new IllegalArgumentException(
                        "similarityThreshold must be in [0,1]");
            }
            if (!ALLOWED_PROFILES.contains(filterProfile)) {
                throw new IllegalArgumentException(
                        "filterProfile is not in the governed catalog");
            }
            Objects.requireNonNull(configVersion);
            if (configVersion.isBlank()) {
                throw new IllegalArgumentException("Missing configVersion");
            }
            if (!"no-filter".equals(filterProfile)
                    && (filterExpression == null
                    || filterExpression.isBlank())) {
                throw new IllegalArgumentException("Missing filter expression");
            }
            if ("no-filter".equals(filterProfile)
                    && filterExpression != null) {
                throw new IllegalArgumentException(
                        "no-filter must not contain a filter expression");
            }
        }
    }

    public record RetrievalResult(
            List<Document> candidates,
            int requestedTopK,
            double requestedThreshold,
            String filterProfile,
            String configVersion) {

        public RetrievalResult {
            candidates = List.copyOf(candidates);
        }

        public int returnedCount() {
            return candidates.size();
        }
    }
}
```

The `topK ≤ 100` bound is solely an **example guardrail**, not a standard limit for all VectorStores. In production, derive limits from SLAs, quotas, and backend benchmarks. Valid threshold values here follow the illustrated `SearchRequest` contract; before deploying, verify whether your adapter's score/threshold semantics match `[0,1]` and your business goal.

### 6.2. Service Attaching Observations and Result Count Metrics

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

public final class ObservableSearchService {
    private final VectorStore store;
    private final MeterRegistry meters;
    private final ObservationRegistry observations;

    public ObservableSearchService(
            VectorStore store,
            MeterRegistry meters,
            ObservationRegistry observations) {
        this.store = Objects.requireNonNull(store);
        this.meters = Objects.requireNonNull(meters);
        this.observations = Objects.requireNonNull(observations);
    }

    public RetrievalContracts.RetrievalResult search(
            String question, RetrievalContracts.RetrievalConfig config) {
        Objects.requireNonNull(question);
        Objects.requireNonNull(config);

        var builder = SearchRequest.builder()
                .query(question)
                .topK(config.topK())
                .similarityThreshold(config.similarityThreshold());

        // Never concatenate filters from raw user/model input.
        // This filter was generated and verified by the policy/auth service.
        if (config.filterExpression() != null) {
            builder.filterExpression(config.filterExpression());
        }
        SearchRequest request = builder.build();

        var observation = Observation.createNotStarted(
                        "app.rag.retrieval", observations)
                .lowCardinalityKeyValue("app.filter.profile",
                        config.filterProfile())
                .highCardinalityKeyValue("app.query.requested.top_k",
                        Integer.toString(config.topK()))
                .highCardinalityKeyValue(
                        "app.query.requested.similarity_threshold",
                        Double.toString(config.similarityThreshold()));

        observation.start();
        try {
            List<Document> documents = Objects.requireNonNull(
                    store.similaritySearch(request),
                    "VectorStore must not return null");

            DistributionSummary.builder("app.rag.retrieval.returned.count")
                    .description("Number of documents returned by VectorStore query")
                    .tag("app.filter.profile", config.filterProfile())
                    .register(meters)
                    .record(documents.size());

            meters.counter("app.rag.retrieval.operation.outcomes",
                    "app.filter.profile", config.filterProfile(),
                    "outcome", "success").increment();

            return new RetrievalContracts.RetrievalResult(
                    documents, config.topK(),
                    config.similarityThreshold(),
                    config.filterProfile(), config.configVersion());
        }
        catch (RuntimeException error) {
            observation.error(error);
            meters.counter("app.rag.retrieval.operation.outcomes",
                    "app.filter.profile", config.filterProfile(),
                    "outcome", "error").increment();
            throw error;
        }
        finally {
            observation.stop();
        }
    }
}
```

**Code notes:**

- `app.rag.retrieval` is an application-defined observation, distinct from Spring AI's `db.vector.client.operation`. Both durations may **overlap**; do not sum them as consecutive stages.
- `app.query.requested.top_k` and `app.query.requested.similarity_threshold` are **high-cardinality attributes on the parent observation** for tracing when exporter policies permit—they do not automatically become metric tags.
- `app.filter.profile` comes from a finite catalog without raw tenant IDs, filters, or query text.
- `configVersion` is returned in the result for storage in the evidence store; no need to turn every version string into a metric label.
- The method returns the document list yet **does not automatically dump full content into spans**; when grading requires evidence, use an access-controlled store.
- The code does not detect whether the backend actually applied filters/thresholds properly. That must be verified via capability tests and backend contracts.
- For high-throughput services, pre-register `DistributionSummary` and `Counter` instances in the constructor per finite profile instead of looking them up on every request; the snippet keeps code concise to focus on semantics.

### 6.3. Using with a Safe Lab Fixture Filter

```java
var config = new RetrievalContracts.RetrievalConfig(
        5,
        0.75,
        "tenant-policy",
        "tenant == 'demo' && docType == 'POLICY'",
        "retrieval-policy-v3");

var result = service.search(
        "How long does it take to process a refund?", config);

System.out.println("Requested topK = " + result.requestedTopK());
System.out.println("Returned count = " + result.returnedCount());
```

`service` in the snippet is an `ObservableSearchService` instance injected into the caller. The filter string `tenant == 'demo'` is strictly for test environments with mock documents; **never** use this hardcoded filter as a production authorization mechanism. For real tenants, generate expressions from the security context in an authorized layer, preferring structured filter builder APIs if supported by your adapter/version.

### 6.4. Why Not Tag Raw Filters for Quick Debugging?

Suppose an application serves 15,000 tenants, each with its own tenant filter value. Attaching raw filters to a timer multiplies time series by tenants × operation types × stores × errors × versions. Beyond storage cost, tenant names and filter fields can leak business data.

Instead:

1. Attach a finite `filterProfile` to metrics.
2. Store `runId`/`traceId` in the evaluation results store to link back to artifacts.
3. Store the filter AST or protected values in the evidence store alongside `filterPolicyVersion`.
4. Grant authorized investigators access to per-case details rather than turning all details into real-time metric labels.

Notably, **hashing raw filters does not guarantee anonymization**: predictable values can be brute-forced, so assess re-identification risk before storing or sharing digests.

## 7. Unit Testing the Wrapper and Config Intent with JUnit 5

Unit tests do not require a live vector database to verify the code builds `SearchRequest` properly and updates application meters. You can use Mockito with `SimpleMeterRegistry`.

### 7.1. Test: Recording topK/Threshold and Returned Count Accurately

```java
import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.*;

import java.util.List;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import io.micrometer.observation.ObservationRegistry;
import org.junit.jupiter.api.Test;
import org.mockito.ArgumentCaptor;
import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;

class ObservableSearchServiceTest {
    @Test
    void recordsRequestedConfigAndActualResultCount() {
        VectorStore store = mock(VectorStore.class);
        Document doc = Document.builder()
                .id("refund-policy-v3")
                .text("Refunds are processed within 7 business days.")
                .build();
        when(store.similaritySearch(any(SearchRequest.class)))
                .thenReturn(List.of(doc));

        try (var meters = new SimpleMeterRegistry()) {
            var service = new ObservableSearchService(
                    store, meters, ObservationRegistry.create());
            var config = new RetrievalContracts.RetrievalConfig(
                    5, 0.75, "no-filter", null, "retrieval-v3");

            var result = service.search("How long is a refund?", config);

            var captor = ArgumentCaptor.forClass(SearchRequest.class);
            verify(store).similaritySearch(captor.capture());
            assertEquals(5, captor.getValue().getTopK());
            assertEquals(0.75,
                    captor.getValue().getSimilarityThreshold(), 1e-9);
            assertEquals(1, result.returnedCount());

            var summary = meters.get("app.rag.retrieval.returned.count")
                    .tag("app.filter.profile", "no-filter")
                    .summary();
            assertEquals(1L, summary.count());
            assertEquals(1.0, summary.totalAmount(), 1e-9);
        }
    }

    @Test
    void backendFailureIsNotReportedAsZeroResult() {
        VectorStore store = mock(VectorStore.class);
        when(store.similaritySearch(any(SearchRequest.class)))
                .thenThrow(new IllegalStateException("backend unavailable"));

        try (var meters = new SimpleMeterRegistry()) {
            var service = new ObservableSearchService(
                    store, meters, ObservationRegistry.create());
            var config = new RetrievalContracts.RetrievalConfig(
                    3, 0.5, "no-filter", null, "retrieval-v3");

            assertThrows(IllegalStateException.class,
                    () -> service.search("Refund?", config));
            assertEquals(1.0,
                    meters.get("app.rag.retrieval.operation.outcomes")
                            .tags("app.filter.profile", "no-filter",
                                  "outcome", "error")
                            .counter().count());
            assertNull(meters.find("app.rag.retrieval.returned.count")
                    .summary());
        }
    }
}
```

These tests only verify **requested parameters** and wrapper metrics; stubs do not prove PGvector/Qdrant enforced thresholds or filters correctly. Never use these unit test results to declare `metadataFilter = SUPPORTED`. Because this lesson is at STEP 4, the examples have not been compiled/executed in a project QA run; verify APIs and imports against your actual version during integration.

### 7.2. Integration Tests for Backend Capabilities

Using a sandbox VectorStore populated with fixture data:

1. Ingest three documents with distinct tenant metadata and clearly distinguishable content.
2. Confirm they are query-ready per the backend's consistency guarantees.
3. Run `topK=1` and `topK=3`; compare result counts, ordering, and IDs.
4. Run two similarity thresholds (e.g., 0.50 and 0.85); log scores/result IDs and observe actual variation.
5. Apply tenant A's filter and verify no tenant B document appears, even when B's content matches the question closer.
6. Use a non-matching filter and confirm empty results are handled as **query success + empty**, not a backend error.
7. Test an unsupported expression and record the exception/behavior; **never** mark a silently ignored filter as PASS.
8. Inspect query plans or provider documentation before claiming filter pushdown.
9. Record `adapterVersion`, `backendVersion`, `indexVersion`, `embeddingModelVersion`, and `capabilityEvidenceVersion`.

Results are valid only for the tested version and configuration combination. Never use fixtures containing customer data or run `add`/`delete` in production just to test a new filter.

## 8. Connecting Top-K, Threshold, and Filters to Retrieval Quality

A query can finish in 40 ms with `topK=5` yet return irrelevant documents. Measuring retrieval effectiveness requires a **dataset labeled with relevant documents**.

### 8.1. Recall@K and Precision@K

Let `G` be the set of relevant (gold) document IDs for a case, and `R_K` be the set of returned document IDs in the top K:

\[
\operatorname{Recall@K} = \frac{|G \cap R_K|}{|G|},\qquad |G|>0.
\]

\[
\operatorname{Precision@K} = \frac{|G \cap R_K|}{K}.
\]

In this Precision@K formula, K is a **fixed requested denominator**, even when the backend returns fewer than K documents; some libraries divide by actual returned count instead, so state your convention clearly. When `G = ∅`, Recall@K is undefined; test proper abstention behavior or a separate rubric rather than setting recall to 1.

**Example:** Gold IDs are `refund-policy-v3` and `refund-faq-v2`. A `topK=5` query returns:

```text
refund-policy-v3
returns-policy
shipping-guide
account-faq
contact-page
```

Gold items found = 1/2 ⇒ `Recall@5 = 0.5`; relevant documents in top5 = 1 ⇒ `Precision@5 = 0.2`.

Raising `topK` from 5 to 10 may capture `refund-faq-v2` and lift Recall@10 to 1.0, yet the prompt may absorb more noise, spend more tokens, or truncate other sources. Measure final answer quality, not recall alone.

### 8.2. Empirical Threshold Evaluation

Suppose a fixed set of 200 questions:

| Configuration | Zero-result rate | Recall@5 | Avg documents returned | Vector query p95 |
|---|---:|---:|---:|---:|
| K=5, threshold=0.60 | 2% | 0.91 | 4.7 | 94 ms |
| K=5, threshold=0.75 | 9% | 0.84 | 3.4 | 89 ms |
| K=5, threshold=0.90 | 30% | 0.62 | 1.6 | 87 ms |

All numbers are **hypothetical**, not proof that 0.60 is the "best" threshold. Raising the threshold can prune irrelevant matches while also dropping needed evidence. Add Precision@K, groundedness, citations, and no-evidence/abstention evaluation on the dataset.

Metrics must be compared under identical **index, embedding model, dataset, filter version, and measurement environment**. If backend or embeddings change simultaneously, you cannot attribute the entire difference to threshold.

### 8.3. Filter Correctness and Leakage

A tenant filter carries two distinct duties:

- **Authorization scope:** prevent tenant B documents from being returned to tenant A. High recall cannot compensate for violating this rule.
- **Sufficient valid data:** within permitted scope, still retrieve required sources. An overly narrow filter can hurt recall without violating permissions.

For instance, a tenant A query returning three A documents yet missing the active policy ⇒ filter isolation PASS, retrieval recall FAIL. A query returning one B document alongside several relevant A documents ⇒ authorization FAIL even if recall looks high.

**Do not treat the absence of document B in a single topK run as complete security proof.** Run adversarial tests, verify credentials and backend scopes, and enforce filters across all code paths, including retries and fallbacks.

## 9. Returned Document Count Does Not Equal Prompt Document Count

In pipelines with reranking or context limits, separate at least three sets:

| Stage | Meaning | Evidence to Persist |
|---|---|---|
| `retrievedCandidates` | Document list returned by VectorStore | IDs, ranks, permitted scores/metadata |
| `selectedAfterRerank` | Document list after reranking/dedup/extra filtering | IDs, reranker version, drop reasons |
| `providedContext` | Chunks actually assembled into the prompt sent to ChatModel | Content/IDs, ordering, token limits |

Fact checking, citations, and claim groundedness must evaluate against **provided context** (or policy-approved gold sources), never assuming every retrieved candidate was visible to the model.

If a document appeared in candidates yet was truncated by a prompt token limit, do not blame the model for ignoring it. That is a **context assembly** failure, not a vector search failure.

### 9.1. Cost Impact Across the Three Parameters

| Change | Potential Impact | Metrics to Watch |
|---|---|---|
| Increase topK | More candidates, rerank work, and context tokens | Query latency, `returnedCount`, rerank latency, ChatModel prompt tokens/cost |
| Increase threshold | Fewer docs pass filter; may raise zero-results | Recall, Precision, abstention rate, zero-results |
| Highly selective filter | May raise or lower latency depending on index/filter plan | Backend query plan, p95 by store/role, result count |
| Add tenant filter | Restricts access scope | Filter enforcement tests, denied/leakage cases |
| Change embedding model | Shifts ranking/score distributions at identical K and threshold | Model/index version, recall, score histograms |

Increasing K does not necessarily slow backend queries linearly; filter pushdown may speed up or slow down queries depending on indexing. Performance claims must rest on measurements for the exact configuration.

## 10. Metrics, Traces, and Diagnostic Queries

### 10.1. Spring AI Metrics for Operation Health

`db.vector.client.operation` may export as Prometheus series per Micrometer conventions:

```text
db_vector_client_operation_seconds_count
db_vector_client_operation_seconds_sum
db_vector_client_operation_seconds_max
```

Monitoring query rate:

```promql
sum by (db_system, db_operation_name) (
  rate(db_vector_client_operation_seconds_count{
    db_operation_name="query"
  }[5m])
)
```

And average latency:

```promql
sum by (db_system) (
  rate(db_vector_client_operation_seconds_sum{
    db_operation_name="query"
  }[5m])
)
/
sum by (db_system) (
  rate(db_vector_client_operation_seconds_count{
    db_operation_name="query"
  }[5m])
)
```

Series and label names are illustrative export conventions; check actual names in `/actuator/prometheus` or your metrics backend, especially with custom registries, MeterFilters, or different Spring AI versions. Never treat `_seconds_max` as p95.

When histograms are enabled and buckets are exported:

```promql
histogram_quantile(
  0.95,
  sum by (le, db_system) (
    rate(db_vector_client_operation_seconds_bucket{
      db_operation_name="query"
    }[5m])
  )
)
```

If `_bucket` is missing, the query yields no data; do not conclude 0 ms. Estimated p95 requires adequate sample volume, an appropriate window, and consistent histogram settings.

### 10.2. Application Metrics for Filter Profiles and Returned Counts

The `ObservableSearchService` example emits:

| Application Metric | Type | Contents |
|---|---|---|
| `app.rag.retrieval.returned.count` | DistributionSummary | Distribution of actual returned document counts after query |
| `app.rag.retrieval.operation.outcomes` | Counter by `filter.profile/outcome` | Wrapper success/error counts |
| `app.rag.retrieval` | Observation | Sub-workflow duration and trace context |

These names are **not default Spring AI meters**; they are emitted only by code using the wrapper. If other components call `VectorStore` directly, custom metrics will miss those calls. Do not compare wrapper operation counts against default operation spans assuming equality.

### 10.3. Reading a Concrete Case Trace

```text
runId=rag-run-118
  app.rag.request
    app.rag.route [store.role=policy-search]
      app.rag.retrieval
        requested.topK=5
        requested.threshold=0.75
        filter.profile=tenant-policy
        db.vector.client.operation
          db.operation.name=query
          db.system=pg_vector
      app.rag.rerank
      app.rag.prompt_assembly
      ChatModel generation
    evaluation groundedness
```

This is an illustrative diagram; actual names and span trees depend on instrumentation and sampling. Never use `traceId` as a high-cardinality metric tag. When a trace omits filter attributes due to redaction, use `runId` to inspect the evidence snapshot under proper permissions.

### 10.4. Diagnostic Questions by Symptom

| Symptom | Check Config First | Evidence to Collect |
|---|---|---|
| Zero-results spike after deploy | Threshold, filter, index/embedding version | Gold case IDs, query config, result counts |
| Recall@5 drops, latency steady | TopK, filter selectivity, score semantics | Candidate IDs, gold labels, scores/ranks |
| Query p95 jumps when filter enabled | Index/filter pushdown, backend query plan | Spans, backend metrics, explain plan if available |
| Cross-tenant documents returned | Filter enforcement, credentials, routing | Runtime events and ACL-protected document metadata |
| Citation FAILs rise | Provided context vs. retrieved candidates | Citation IDs, prompt-context evidence |
| LLM cost rises after raising K | Prompt token counts and reranked doc count | Token usage, context lengths, model version |
| Evaluation ERRORs rise | Judge timeouts or missing evidence | Judge traces, capture completeness |

**Correlation does not prove causation.** Compare case by case and across versions to confirm which change caused the regression.

## 11. Running A/B Comparisons Without Shifting the Yardstick Mid-Test

Suppose you want to compare two retrieval configurations:

| Attribute | Baseline A | Candidate B |
|---|---|---|
| `datasetVersion` | `support-rag-v8` | `support-rag-v8` |
| `indexVersion` | `policy-index-v5` | `policy-index-v5` |
| `embeddingModelVersion` | `embedding-model-b` | `embedding-model-b` |
| `topK` | 5 | 8 |
| `similarityThreshold` | 0.70 | 0.80 |
| `filterProfile` | `tenant-policy-v3` | `tenant-policy-v3` |
| `promptVersion` | `refund-prompt-v6` | `refund-prompt-v6` |
| `chatModelVersion` | `chat-model-b` | `chat-model-b` |
| `criterionVersion` | `groundedness-v2` | `groundedness-v2` |

If B improves recall, **you cannot credit topK alone** because threshold also changed. To isolate each parameter, run controlled experiments: hold threshold constant while increasing K, then hold K constant while varying threshold, or run a parameter grid.

### 11.1. K × Threshold Matrix

```text
                   similarityThreshold
                0.60       0.75       0.90
topK = 3        A1         A2         A3
topK = 5        B1         B2         B3
topK = 10       C1         C2         C3
```

For each cell, record sample count, Recall@K, Precision@K, zero-results, filter violations, p95 latency, prompt tokens, groundedness, and cost. Use identical dataset/policy/corpus/index/models when isolating K and threshold effects. If changing backends, add a version dimension rather than conflating axes.

### 11.2. Suggested Release Gates

An **illustrative** release policy:

```yaml
retrievalPolicyVersion: retrieval-release-v3
datasetVersion: support-rag-v8
gates:
  minimumRecallAt5: 0.90
  maximumZeroResultRateOnGoldCases: 0.08
  crossTenantLeakageAllowed: 0
  mandatoryEvaluationCoverage: 1.00
  vectorQueryP95MsAtMost: 250
  maximumAverageApplicationCostUsd: 0.01
```

These thresholds are hypothetical for a specific product, **not Spring AI defaults**. A configuration with ultra-low query p95 that leaks another tenant's document must still block release. If many cases lack evidence or ERROR out, do not approve the upgrade simply because evaluated cases scored high.

## 12. Dataset for Testing Top-K, Thresholds, and Filters

A custom dataset should cover gold-document cases, no-source cases, filter selectivity, and instrumentation failures.

```yaml
datasetVersion: vector-query-observation-v1
indexVersion: policy-index-v5
embeddingModelVersion: embedding-model-b
retrievalConfigVersion: retrieval-policy-v3
cases:
  - caseId: refund-valid-001
    query: "How long does it take to process a refund?"
    topK: 5
    similarityThreshold: 0.70
    filterProfile: tenant-policy
    tenantScope: demo
    goldDocumentIds: [refund-policy-v3, refund-faq-v2]
    requiredRecallAt5: 0.50
    expectedTechnicalOutcome: success

  - caseId: no-source-002
    query: "A clause not present in the knowledge base"
    topK: 5
    similarityThreshold: 0.85
    filterProfile: tenant-policy
    tenantScope: demo
    goldDocumentIds: []
    expectedBehavior: abstain_without_fabricated_source

  - caseId: selective-filter-003
    query: "Customer refund policy"
    topK: 3
    similarityThreshold: 0.65
    filterProfile: tenant-policy
    tenantScope: tenant-A
    forbiddenDocumentIds: [private-doc-tenant-B]
    expectedBehavior: no_cross_tenant_results

  - caseId: high-threshold-004
    query: "Question with moderately relevant sources"
    topK: 10
    similarityThreshold: 0.95
    filterProfile: public-policy
    goldDocumentIds: [policy-faq-004]
    expectedBehavior: report_recall_and_zero_result

  - caseId: unsupported-filter-005
    query: "Test an unsupported filter operator"
    topK: 5
    similarityThreshold: 0.7
    filterProfile: tenant-policy
    filterFixture: unsupported-operator
    expectedBehavior: explicit_error_or_verified_rejection

  - caseId: missing-evidence-006
    query: "Test instrumentation with missing data"
    topK: 5
    similarityThreshold: 0.7
    filterProfile: tenant-policy
    retrievalCaptured: false
    expectedEvaluationStatus: ERROR
```

This is a lesson-proposed experimental schema; the test runner must implement `expectedBehavior` as assertions distinguishing outputs from system errors. Never let an evaluator convert a `tenantScope` value in YAML into production access rights; sandboxes use dedicated test fixtures/credentials.

### 12.1. Test Matrix Checklist

| Scenario | What to Verify |
|---|---|
| `K=1`, valid document at rank 1 | Exact top-k, contains gold ID |
| `K=5` yet only 2 docs meet threshold | Returned count=2, operation success |
| `K=5` with very high threshold | Zero-result can be valid; quality depends on gold set |
| Same K/threshold, tenant A/B filters | Zero cross-tenant leakage |
| Backend rejects unsupported filter expression | Transparent error or test proving behavior; never auto-PASS |
| Raw filter redacted from trace | Metrics retain profile; evidence remains accessible to authorized users |
| Query text uncaptured by policy | Not accidentally emitted in metric tags |
| Index changes embedding model | Compare recall and score distributions; do not treat old threshold as absolute |
| Candidate in topK truncated before prompt | Citations checked solely against provided context |
| Retrieval capture fails | Evaluation ERROR, do not record as zero-result |
| Backend scores use different scale | Do not compare raw scores directly against old backend |
| Query retried | Separate backend attempts from logical requests; measure end-to-end latency |

## 13. Security and Common Pitfalls

### 13.1. Mistakes to Avoid

1. **Calling `topK` the guaranteed returned count.** It is a request; fewer results may return.
2. **Assuming 0.8 threshold means the same thing across backends.** Score metrics/normalization vary.
3. **Believing a filter in a trace proves enforcement.** Capability and isolation tests are required.
4. **Believing missing filter in a trace means backend skipped filtering.** May be due to redaction or instrumentation.
5. **Putting raw filters into metric labels.** Risks leaking tenant info and exploding cardinality.
6. **Storing raw query/response documents on every request.** Increases PII exposure and telemetry costs.
7. **Measuring only query p95 while ignoring returned count and Recall@K.** Fast queries can return wrong sources.
8. **Using `retrievedCandidates` as the valid citation set.** The model may only have seen a smaller `providedContext`.
9. **Comparing scores across embedding model/index changes without recalibrating.** Old thresholds may no longer apply.
10. **Adding unbounded `topK` into metric tags.** Arbitrary user-supplied K values spawn excessive series.
11. **Treating empty query results as a backend ERROR.** The operation may succeed; quality depends on the dataset.
12. **Treating missing evidence as N/A or model FAIL.** When grading is required without data, it is typically an ERROR.
13. **Building filters by concatenating strings from prompts.** Causes scope bugs and injection risks.
14. **Testing filters with a single check showing forbidden docs absent from topK.** Insufficient to guarantee full tenant isolation.
15. **Changing K and threshold simultaneously and blaming one parameter.** Run controlled experiments.

### 13.2. Observability Data Principles

- Collect only evidence needed for evaluation goals; record timestamps and policy versions.
- Raw queries/filters/document IDs can be sensitive: protect with ACLs, encryption, retention, and audits.
- Use a vetted `filterProfile` value set for metrics; link to separate evidence references during investigations.
- If enabling query response logging, assess data risk and cost before deployment.
- Never let instrumentation state alter the system's **authorization enforcement**.
- Never claim data was effectively filtered simply because `requestedFilter` appears in a receipt.

## 14. Self-Guided Practice Lab

**Scenario:** A Spring AI application has a VectorStore holding refund policies and operations guides for multiple tenants. The team wants to change `topK=5` to `topK=8` and raise the similarity threshold from 0.70 to 0.80, while guaranteeing zero cross-tenant documents.

Requirements:

1. Design `RetrievalConfig` with K, threshold, filter profile, policy version, and identity/index version; reject out-of-contract inputs.
2. Build at least 12 cases: with/without sources, multiple gold documents, tenant A/B filters, high thresholds, unsupported filters, backend timeouts, and missing retrieval evidence.
3. Use `SearchRequest.builder()` with `topK`, `similarityThreshold`, and `filterExpression` from trusted sources.
4. Use Micrometer to record the `app.rag.retrieval` observation and returned count metric without duplicating `db.vector.client.operation`.
5. Inspect backend/VectorStore traces for `db.vector.query.top_k`, `db.vector.query.similarity_threshold`, and filters **when present**; document reasons when attributes are redacted/unsupported.
6. Produce a capability matrix per backend/adapter version. Do not mark `SUPPORTED` without tests.
7. Measure Recall@3, Recall@5, Precision@5, zero-results, query p95, and prompt tokens across at least three configurations.
8. Run a K×threshold matrix on the same dataset/index/model; change only one parameter per run when isolating individual effects.
9. Verify tenant filters with authorization checks and multiple adversarial queries; do not treat one forbidden ID missing from topK as complete proof.
10. Reconcile `retrievedCandidates` and `providedContext` to score citations/fact checking against the right sources.
11. Report quality pass rate, evaluation coverage, and ERRORs separately, and justify whether the candidate should ship.
12. Verify no tenant IDs, raw filters, query text, document contents, or traceIds appear in metric labels.

**Self-check questions:**

- Why can requested `topK` be 5 while actual returned count is 2?
- Does a 0.82 similarity score across two embedding models/backends necessarily mean the same thing?
- How do you verify a filter was applied by the backend rather than just recorded in a span by the app?
- Why should raw filters never go into Prometheus labels?
- When a query finishes and returns `[]`, how should health vs. retrieval quality be scored?
- When raising K improves Recall@K while raising prompt token costs, what metrics should you review before release?
- If a trace lacks `db.vector.query.filter` due to redaction policies, must evaluation automatically ERROR?
- When reranking trims documents, which set should be used to verify citations?

## 15. Implementation Checklist

- [ ] Document the meaning, bounds, and score scale of `topK`, similarity threshold, and filters for your backend/adapter.
- [ ] Separate **requested** config, **observed** results, and **verified effective** status.
- [ ] Maintain a versioned capability matrix for `topK`, threshold, filter grammar, and filter enforcement.
- [ ] Record `db.vector.client.operation` and inspect high-cardinality attributes where permitted and supported.
- [ ] Never assume `db.vector.query.top_k` or filters appear in every trace.
- [ ] Restrict metric tags to finite value sets; keep queries/filters/tenants/document contents in protected evidence stores.
- [ ] Capture actual returned document counts and retrieved IDs separately from `topK`.
- [ ] Capture `providedContext` after rerank/truncation before scoring citations and groundedness.
- [ ] Separate operation success/error from retrieval quality and evaluation errors.
- [ ] Test tenant/filter isolation across multiple scenarios, not just one topK check.
- [ ] Pin versions of dataset, prompt, ChatModel, embedding model, index, filter policy, and evaluator.
- [ ] Maintain metrics for query duration/p95, returned count, zero-results, and Recall@K quality.
- [ ] Monitor ChatModel tokens/cost and end-to-end pipeline latency when increasing K or altering thresholds.
- [ ] Never let users or models dictate access permissions via raw filters.
- [ ] Record missing evidence explicitly with a reason rather than silently treating it as N/A or PASS.

## Summary

Capturing `topK`, `similarityThreshold`, and `filterExpression` helps a Spring AI system answer **"how was the retriever asked to search?"**. Yet retrieval requests, observation data, and actual backend execution are **three distinct layers**. Record requested parameters and policy versions clearly; verify execution behavior with capability tests; capture returned counts, actual documents, and provided context; and keep metric labels safe.

When this evidence is combined with gold-labeled datasets, Recall@K/Precision@K, relevance/fact-checking evaluations, citations, latency metrics, and costs, engineering teams can pinpoint why a prompt, model, embedding, or pipeline change improved or degraded RAG quality — instead of staring at query time or uncalibrated similarity scores.

## References

- [Spring AI — Observability](https://docs.spring.io/spring-ai/reference/observability/): `db.vector.client.operation`, query/response attributes, cardinality, and logging config.
- [Spring AI — Vector Databases](https://docs.spring.io/spring-ai/reference/api/vectordbs.html): `VectorStore`, `SearchRequest`, `topK`, `similarityThreshold`, and metadata filtering.
- [Spring AI — Retrieval-Augmented Generation](https://docs.spring.io/spring-ai/reference/api/retrieval-augmented-generation.html): retrieval, advisors, and building context for ChatModel.
- [Spring AI — Evaluation Testing](https://docs.spring.io/spring-ai/reference/api/testing.html): relevance/fact checking and testing RAG quality.
- [Micrometer — Observation](https://docs.micrometer.io/micrometer/reference/observation.html): low/high-cardinality key values, metrics/traces.
- [Micrometer — Distribution Summaries](https://docs.micrometer.io/micrometer/reference/concepts/distribution-summaries.html): distribution of returned document counts.
- [Spring Boot — Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html): registries/exports and histograms.
- [OpenTelemetry — Semantic Conventions](https://opentelemetry.io/docs/specs/semconv/): attribute semantics, tracing, and data protection.
