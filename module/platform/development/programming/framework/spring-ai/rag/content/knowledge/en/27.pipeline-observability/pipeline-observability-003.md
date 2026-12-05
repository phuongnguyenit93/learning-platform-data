# Recording Candidate Counts, Selected Counts, and Empty Cases

In a Retrieval-Augmented Generation (RAG) pipeline, knowing how many segments the vector store returned and how many the context assembler selected helps development teams assess retrieval quality, spot overly strict filters, catch reranking defects, and investigate answers that lack supporting evidence. A request might ask for `topK = 10` and receive only two chunks; or it might receive 10 chunks and discard all 10 due to insufficient relevance, denied permissions, or context budget limits. Both situations lead to an empty or sparse context, yet their root causes and remedies differ.

Therefore, counts should be recorded at every pipeline boundary: the number of results returned by the backend, the number of valid candidates remaining after permission checks, the number of segments selected after deduplication/reranking/thresholding, and the number of segments actually serialized into the prompt. When the count reaches 0, the system must record the specific stage and reason while distinguishing valid empty results from retrieval errors.

Spring AI provides observability for `VectorStore`, `ChatClient`, models, and advisors through Micrometer. Observations can record timing and vector query attributes, but the final count of segments selected by application logic typically requires custom metrics. This lesson explains how to design count metrics, empty-result reasons, traces, and safe logs for SPRING_AI_RAG; how to instrument them with Micrometer; and how to test cases with data, no data, or all candidates filtered out.

## 1. Why Count at Multiple Stages?

A retrieval pipeline typically consists of multiple steps:

1. Receive the question and build a search query.
2. Call the vector store or retriever with `topK`, threshold, and metadata filters.
3. Receive candidate documents/chunks.
4. Check ACL, tenant, status, and version.
5. Deduplicate and discard invalid chunks.
6. Rerank or apply a relevance threshold.
7. Select segments that fit the context budget.
8. Serialize the selected segments into the prompt.

If you only record `retrievedCount`, the system does not know at which step segments were dropped. If you only record `selectedCount`, the system does not know whether the retriever found data that selection subsequently discarded.

Example of one request:

| Stage | Segment Count | Interpretation |
|---|---:|---|
| Returned by backend | 10 | Vector store returned the full `topK=10` |
| Candidates after ACL | 7 | Three segments outside the access scope were removed |
| After deduplication | 5 | Two segments with duplicate content/source were merged |
| After reranking/threshold | 3 | Two low-scoring segments were dropped |
| Selected | 2 | One segment did not fit the context budget |
| Actually included in prompt | 2 | Two segments were serialized successfully |

Another request might look like this:

| Stage | Segment Count | Interpretation |
|---|---:|---|
| Returned by backend | 0 | No matching candidates found |
| Candidates after ACL | 0 | No data to check permissions against |
| Selected | 0 | No context |

And another request:

| Stage | Segment Count | Interpretation |
|---|---:|---|
| Returned by backend | 8 | Similarity results returned |
| Candidates after ACL | 8 | All are permitted |
| After reranking/threshold | 0 | No segment met the quality threshold |
| Selected | 0 | Context is empty even though retrieval returned results |

Looking only at a final count of 0 makes all three situations look identical. Stage-by-stage instrumentation pinpoints the exact boundary to investigate.

## 2. Defining the Counts to Record

Standardize names and meanings before creating metrics. This lesson uses the following definitions:

| Name | Definition | When Recorded |
|---|---|---|
| `backendReturnedCount` | Number of documents returned by the backend after filters pushed to the backend | Immediately after vector/keyword search |
| `candidateCount` | Number of valid candidates remaining after ACL post-filtering and basic metadata checks | After the authorization gate |
| `deduplicatedCount` | Number of candidates after deduplication | After deduplication |
| `rerankedCount` | Number of candidates processed or scored by the reranker | After reranking |
| `eligibleCount` | Number of segments passing the threshold/relevance policy | After quality filtering |
| `selectedCount` | Number of segments chosen to build context | After selection and context budget |
| `promptDocumentCount` | Number of segments actually serialized into the final prompt | Immediately before generation |

`candidateCount` on retrieval-quality dashboards should be clearly defined. A safe choice is the number of candidates remaining after ACL, since that is the dataset the pipeline is allowed to process further. `backendReturnedCount` can be kept separate to detect cases where the backend returns unauthorized data or applies filters incorrectly; this count should only appear in access-controlled internal telemetry and never be exposed to callers.

### 2.1. topK Is Not the Actual Result Count

`topK` is an upper bound on similarity search results, not a guarantee that the backend will always return that many items. With `topK=10`, actual results may be 0, 2, or 10 depending on data, threshold, filters, index state, and backend behavior.

Do not treat `returnedCount < topK` as an automatic error. Treat it as an investigation signal only when the rate or distribution shifts abnormally relative to baseline. For example, a small corpus may routinely return two results even when `topK=10`.

### 2.2. Counting Documents, Chunks, and Source Files

A `Document` in Spring AI usually represents an ingested chunk. Therefore, `candidateCount=8` typically means eight chunks, not necessarily eight distinct source documents.

If you need to measure source diversity, also record:

- Number of candidate chunks.
- Number of unique `document_id` values.
- Number of distinct sections or pages if present in metadata.
- Number of duplicate or deduplicated chunks.

Do not treat these counts as interchangeable. Eight chunks from a single long file may provide narrower coverage than four chunks from four independent sources.

## 3. Distinguishing Empty Results from Retrieval Errors

An empty result is a valid business outcome of search. Connection failures, timeouts, embedding failures, or query errors are technical incidents. Do not collapse both into a single `EMPTY` status.

| Status | Example | How to Record |
|---|---|---|
| `NO_CANDIDATES` | Backend returns an empty list | Empty result at the retrieval stage |
| `ALL_DENIED` | Backend returns documents but ACL post-filter drops all of them | Empty after authorization; internal audit |
| `ALL_DUPLICATES_OR_INVALID` | No valid segments remain after dedup/validation | Empty after normalization |
| `BELOW_THRESHOLD` | All relevance scores fall below the threshold | Empty after relevance filter |
| `CONTEXT_BUDGET` | No chunk fits the remaining context budget | Empty after selection |
| `SERIALIZATION_EMPTY` | Segments were selected but the context builder produced no content | Empty before generation |
| `RETRIEVAL_ERROR` | Vector store times out or throws an exception | Error, not an empty result |
| `RERANKER_ERROR` | Reranker is unavailable | Error at the rerank stage |

The reasons above are an application-defined enum, not a built-in Spring AI enum. You can adapt them to your actual pipeline, while keeping the set of reasons bounded so metrics do not produce high cardinality.

### 3.1. When the Backend Returns No Results

A backend returning 0 documents can happen because:

- The knowledge base has no relevant content.
- The user asked outside the scope of ingested data.
- Metadata filters or tenant scope are too narrow.
- The similarity threshold is too high.
- `topK` is 0 or configuration is invalid.
- The query embedding does not match stored embeddings.
- The index is not yet updated or data was revoked.
- Query transformation altered the intent of the question.

You cannot determine the root cause from `returnedCount=0` alone. Record query configuration and stage outcome safely, then correlate with traces or data tests.

### 3.2. When Candidates Exist but Nothing Is Selected

This is a critical case because retrieval found data, yet the pipeline chose not to use it. Causes may include:

- All chunks were removed by ACL or metadata policy.
- Chunks became duplicates after normalization.
- The reranker scored all results poorly.
- The relevance threshold was set too high.
- Chunks were expired or had the wrong version.
- Too little context budget remained to fit any chunk.
- The context assembler encountered an error and skipped all segments.

Metrics must distinguish `candidateCount > 0` from `selectedCount = 0`. Otherwise, the engineering team may mistake a selection issue for an index or retrieval failure.

### 3.3. No Results Does Not Mean "No Answer Exists"

An empty result only indicates that the current pipeline found no matching evidence within the applied query and access scope. It does not prove an answer does not exist in any source.

The application should respond according to policy:

- State clearly that the knowledge base currently lacks sufficient evidence.
- Ask a clarifying question if the user's question lacks a target or scope.
- Try a controlled fallback retrieval if justified, such as hybrid keyword search.
- Do not fabricate an answer from general knowledge when the product requires grounded answers.
- Do not reveal that documents were denied by ACL if the mere existence of those documents is sensitive information.

## 4. Measuring Candidate Count and Selected Count

Record counts at the per-request level. Use `DistributionSummary` to observe the distribution of segment counts per request, and `Counter` to count empty requests by stage/reason.

Examples of application-defined metrics:

| Metric | Suggested Type | Recorded Value |
|---|---|---|
| `rag.retrieval.backend.returned.documents` | Distribution summary | Number of documents returned by backend per request |
| `rag.retrieval.candidate.documents` | Distribution summary | Number of candidates after ACL |
| `rag.retrieval.selected.documents` | Distribution summary | Number of selected segments |
| `rag.retrieval.prompt.documents` | Distribution summary | Number of segments actually placed in prompt |
| `rag.retrieval.empty` | Counter | One request ending empty at a stage |
| `rag.retrieval.requests` | Counter | Total retrieval requests |
| `rag.retrieval.errors` | Counter | Requests failing by normalized stage/error class |
| `rag.retrieval.selection.ratio` | Distribution summary | `selectedCount / candidateCount` when candidates > 0 |
| `rag.retrieval.duration` | Timer | Retrieval and selection duration |

The metrics above are application conventions. Spring AI does not automatically generate all candidate/selected metrics under these names.

### 4.1. Why Use DistributionSummary for Per-Request Counts?

When each request records `candidateCount` into a `DistributionSummary`, dashboards can inspect the mean, total, and distribution of chunk counts per request. This differs from a counter totaling document counts.

For example:

- Request A: 2 candidates.
- Request B: 10 candidates.
- Request C: 0 candidates.

The distribution summary receives three samples: 2, 10, and 0. If you only incremented a total counter by 12 documents, you would not know there were three requests and one empty request.

Always record sample `0` for empty requests. Skipping `0` samples biases the distribution toward successful requests and makes empty rates harder to observe.

### 4.2. Selection Ratio

You can compute:

\[
\text{selectionRatio} = \frac{\text{selectedCount}}{\text{candidateCount}}
\]

Compute this only when `candidateCount > 0`. When candidates equal 0, the ratio is undefined; do not record it as 0, or you will confuse "no candidates found" with "candidates found but all dropped."

A low selection ratio may stem from thresholds, deduplication, ACLs, or context budgets. By itself it does not prove the selector is broken. Read it alongside `emptyReason`, candidate distribution, query class, and answer quality.

### 4.3. Empty Rate by Stage

Two useful rates:

\[
\text{retrievalEmptyRate} =
\frac{\text{requests with candidateCount = 0}}{\text{total retrieval requests}}
\]

\[
\text{selectionEmptyRate} =
\frac{\text{requests with candidateCount > 0 and selectedCount = 0}}
{\text{requests with candidateCount > 0}}
\]

Separating these two rates distinguishes search issues from selection issues. You can also compute `promptEmptyRate` when `selectedCount` is greater than 0 but `promptDocumentCount` equals 0.

## 5. Metric Cardinality and Sensitive Data

Metric labels must have a bounded set of values. Never add values that vary per request to labels:

- Raw question or query text.
- Request ID, trace ID, or session ID.
- User ID, email, or tenant ID if the number of tenants is not tightly bounded.
- Document ID, chunk ID, or source URI.
- Query hashes if every question produces a different hash.
- Verbatim error messages or filter expressions containing private data.

These values inflate cardinality, raise storage costs, and can leak information. When correlation is needed, use controlled traces/spans or logs; never metric labels.

More suitable labels include:

- `retriever`: `vector`, `hybrid`, `graph`.
- `stage`: `retrieval`, `authorization`, `rerank`, `selection`, `prompt`.
- `reason`: bounded enum such as `NO_CANDIDATES`, `BELOW_THRESHOLD`, `CONTEXT_BUDGET`.
- `outcome`: `success`, `empty`, `error`.
- `store`: bounded backend name such as `pgvector`, `neo4j`, `qdrant`.
- `environment`: `dev`, `staging`, `prod`.

Tenant or group may be needed in internal audits or traces if policy permits, but should not be placed in metric labels by default. Avoid recording document content in observations or exceptions.

## 6. Micrometer Instrumentation for Candidate and Selected Counts

Spring Boot Actuator and Micrometer provide `MeterRegistry`, `Counter`, `DistributionSummary`, and `Timer`. You can register meters with bounded tags and record samples on each request.

Example component for recording counts:

```java
@Component
public class RagRetrievalMetrics {

    private final MeterRegistry registry;

    public RagRetrievalMetrics(MeterRegistry registry) {
        this.registry = registry;
    }

    public void recordCounts(
            String retriever,
            int backendReturnedCount,
            int candidateCount,
            int selectedCount,
            int promptDocumentCount) {

        summary("rag.retrieval.backend.returned.documents", retriever)
            .record(backendReturnedCount);
        summary("rag.retrieval.candidate.documents", retriever)
            .record(candidateCount);
        summary("rag.retrieval.selected.documents", retriever)
            .record(selectedCount);
        summary("rag.retrieval.prompt.documents", retriever)
            .record(promptDocumentCount);

        if (candidateCount > 0) {
            DistributionSummary.builder("rag.retrieval.selection.ratio")
                .tag("retriever", retriever)
                .register(registry)
                .record((double) selectedCount / candidateCount);
        }
    }

    public void recordEmpty(String stage, EmptyReason reason) {
        Counter.builder("rag.retrieval.empty")
            .description("Number of retrieval requests with an empty stage")
            .tag("stage", stage)
            .tag("reason", reason.name())
            .register(registry)
            .increment();
    }

    private DistributionSummary summary(String name, String retriever) {
        return DistributionSummary.builder(name)
            .baseUnit("documents")
            .tag("retriever", retriever)
            .register(registry);
    }
}

public enum EmptyReason {
    NO_CANDIDATES,
    ALL_DENIED,
    ALL_INVALID,
    BELOW_THRESHOLD,
    CONTEXT_BUDGET,
    SERIALIZATION_EMPTY
}
```

The metric names, enum, and component are application conventions. `retriever` and `stage` must come from an enum or allowlist, never directly from the request. `DistributionSummary.record(0)` records empty samples so per-request distributions are not skewed.

In production, cache references to `DistributionSummary` rather than calling the builder on every request if tag combinations are numerous; the Micrometer registry returns the existing meter for the same name and tag set, yet you must still avoid unbounded tag values. You can pre-register meters for fixed retrievers.

To expose meters via Actuator and Prometheus, applications typically need the following dependencies:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-actuator</artifactId>
</dependency>
<dependency>
    <groupId>io.micrometer</groupId>
    <artifactId>micrometer-registry-prometheus</artifactId>
    <scope>runtime</scope>
</dependency>
```

Example configuration:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: health,metrics,prometheus
```

Expose metrics endpoints only inside an administration network or behind proper authentication/authorization. Do not leave sensitive actuator endpoints publicly accessible solely for Prometheus scraping.

### 6.1. Recording Empty Results at the Right Stage

Orchestration example:

```java
List<Document> backendResults = vectorStore.similaritySearch(searchRequest);
int backendReturnedCount = backendResults.size();

List<Document> authorizedCandidates = authorizationFilter.retainAllowed(
    actor,
    backendResults
);
int candidateCount = authorizedCandidates.size();

if (candidateCount == 0) {
    EmptyReason reason = backendReturnedCount == 0
        ? EmptyReason.NO_CANDIDATES
        : EmptyReason.ALL_DENIED;
    String emptyStage = backendReturnedCount == 0
        ? "retrieval"
        : "authorization";

    metrics.recordCounts(
        "vector", backendReturnedCount, 0, 0, 0
    );
    metrics.recordEmpty(emptyStage, reason);
    return RetrievalOutcome.empty(reason);
}

SelectionResult selection = selector.select(
    userQuestion,
    authorizedCandidates
);
List<Document> selected = selection.documents();
int selectedCount = selected.size();

if (selectedCount == 0) {
    metrics.recordCounts(
        "vector", backendReturnedCount, candidateCount, 0, 0
    );
    metrics.recordEmpty(selection.emptyStage(), selection.emptyReason());
    return RetrievalOutcome.empty(selection.emptyReason());
}

ContextAssemblyResult assembly = contextAssembler.assemble(selected);
String context = assembly.context();
int promptDocumentCount = assembly.includedDocuments().size();

metrics.recordCounts(
    "vector",
    backendReturnedCount,
    candidateCount,
    selectedCount,
    promptDocumentCount
);

if (promptDocumentCount == 0) {
    metrics.recordEmpty("prompt", EmptyReason.SERIALIZATION_EMPTY);
    return RetrievalOutcome.empty(EmptyReason.SERIALIZATION_EMPTY);
}

return RetrievalOutcome.ready(context, selected);
```

`authorizationFilter`, `selector`, `SelectionResult`, `contextAssembler`, `ContextAssemblyResult`, and `RetrievalOutcome` are application components. `SelectionResult` returns the selected list along with a specific empty reason; `ContextAssemblyResult` returns the assembled context and the exact list of documents actually serialized. As a result, `promptDocumentCount` is not miscounted from `selected.size()` if the serializer drops or skips some segments. The example also shows `candidateCount` computed after ACL, while `backendReturnedCount` is retained separately to verify backend filters.

### 6.2. Avoiding Double-Counting Metrics on Retries

If retrieval retries on transient errors, decide whether metrics represent individual attempts or a single logical request. You can record:

- `retrieval.attempts`: each backend call.
- `retrieval.requests`: one logical Q&A request.
- `candidate.documents`: the final count used by the request.
- `retrieval.errors`: failed attempts or failed requests, with unambiguous metric names.

Do not add candidate counts across attempts into the final count without distinguishing them. If the first attempt returns 10 and the retry returns 8, the final result may be 8, not 18. Traces can hold child attempt spans for investigation.

## 7. Spring AI Built-In Observations for VectorStore

Spring AI instruments vector store operations through Micrometer Observation. Observed operations include `query`, `add`, `upsert`, and `delete`. The vector store observation is named `db.vector.client.operation` and carries attributes describing the operation, backend, and query.

Important low-cardinality attributes include:

| Attribute | Meaning |
|---|---|
| `db.operation.name` | `query`, `add`, `upsert`, or `delete` |
| `db.system` | Vector store backend such as `pg_vector`, `neo4j`, `qdrant` |
| `spring.ai.kind` | Component type, here `vector_store` |

Possible high-cardinality attributes include:

- `db.collection.name` and `db.namespace`.
- `db.search.similarity_metric`.
- `db.vector.dimension_count` and `db.vector.field_name`.
- `db.vector.query.content` and `db.vector.query.filter`.
- `db.vector.query.top_k` and `db.vector.query.similarity_threshold`.
- `db.vector.query.response.documents` if handlers/configuration enable response content.

These keys assist in investigating specific requests in traces. Do not put high-cardinality attributes into metric labels. Query content, filter expressions, and response documents may contain sensitive data; control exporters, sampling, and logging accordingly. Spring AI documentation notes that vector search responses are not exported by default because they can be large or contain private data.

### 7.1. Built-In Metrics Do Not Replace Candidate/Selected Metrics

Spring AI records vector store timing and operations. It can supply `top_k`, similarity threshold, and response documents in the observation context, yet it has no visibility into how the application deduplicates, enforces business policies, reranks, or selects segments for the final prompt.

Therefore, combine:

- Built-in observations to measure backend query duration, operation, and store.
- Custom application metrics to measure candidate count after ACL, selected count, and prompt document count.
- Trace correlation to link vector queries with rerankers, context assembly, and model generation.

Do not infer `selectedCount` from `top_k`. Likewise, do not infer exact candidate counts from total vector query duration metrics.

### 7.2. Being Careful with log-query-response

Spring AI provides the property:

```yaml
spring:
  ai:
    vectorstore:
      observations:
        log-query-response: false
```

The default `false` prevents writing similarity search result contents to logs. Only enable it in testing or controlled investigations with approved data, strict log permissions, and a short duration. Do not enable it broadly in production just to count segments; use count metrics without document bodies instead.

## 8. Adding Traces for Each Retrieval Stage

Metrics show overall trends; traces reveal which steps an individual request went through. A trace can include the following spans:

```mermaid
flowchart TD
    A[rag.request] --> B[rag.query_transform]
    B --> C[db.vector.client.operation]
    C --> D[rag.authorization_filter]
    D --> E[rag.deduplicate]
    E --> F[rag.rerank]
    F --> G[rag.context_selection]
    G --> H[rag.context_assembly]
    H --> I[gen_ai.chat]
```

Not every pipeline needs all of these spans. Instrument the stages that require investigation and keep span names stable.

### 8.1. Using Observation for Custom Stages

Spring Boot/Micrometer supports creating custom observations. Example:

```java
public <T> T observeSelection(
        ObservationRegistry observationRegistry,
        String retrieverType,
        Supplier<T> operation) {

    return Observation.createNotStarted(
            "rag.context.selection",
            observationRegistry
        )
        .lowCardinalityKeyValue("rag.retriever", retrieverType)
        .observe(operation);
}
```

`Observation`, `ObservationRegistry`, and `Supplier` are Micrometer/Spring APIs; `rag.context.selection` and `rag.retriever` are application conventions. `retrieverType` must come from a bounded set of values. If a request ID is needed, add it to the trace context or log correlation, not as a metric tag.

### 8.2. Recommended Trace Attributes

Useful attributes that must still be controlled:

- `request.id` or trace ID for log correlation.
- `retrieval.strategy`: `vector`, `hybrid`, or `graph`.
- `retrieval.top_k` and threshold.
- `retrieval.backend_returned_count`.
- `retrieval.candidate_count` after ACL.
- `retrieval.selected_count`.
- `retrieval.prompt_document_count`.
- `retrieval.empty_stage` and `retrieval.empty_reason`.
- `retrieval.duration_ms`.
- `retrieval.filter_version` or policy version if permitted.

Do not record raw queries, document text, access tokens, or private URIs in spans. For `tenantId`, `userId`, and document IDs, record them only when operationally justified, permitted by policy, and protected by exporter ACLs. Use pseudonymous references or internal IDs when correlation is needed.

### 8.3. Keeping Spans on Empty Results

Do not drop a trace simply because no documents were found. An empty result is an outcome that must be observed. The span should close technically as successful with an attribute `outcome=empty` or event `empty_result` when the backend call itself succeeded.

If the vector store times out, the span must record an error and a normalized exception class. Do not record a timeout request as `NO_CANDIDATES`, as that skews empty rates and masks infrastructure failures.

## 9. Structured Logs for Candidates, Selected Counts, and Empty Reasons

Logs are useful when investigating an individual request where metrics lack sufficient detail. An event can log:

```json
{
  "event": "rag_retrieval_completed",
  "request_id": "req-7f31",
  "retriever": "hybrid",
  "backend_returned_count": 12,
  "candidate_count": 9,
  "deduplicated_count": 7,
  "selected_count": 4,
  "prompt_document_count": 4,
  "empty_stage": null,
  "outcome": "success",
  "duration_ms": 84
}
```

For an empty request:

```json
{
  "event": "rag_retrieval_completed",
  "request_id": "req-7f32",
  "retriever": "vector",
  "backend_returned_count": 6,
  "candidate_count": 6,
  "selected_count": 0,
  "prompt_document_count": 0,
  "empty_stage": "selection",
  "empty_reason": "BELOW_THRESHOLD",
  "outcome": "empty",
  "duration_ms": 61
}
```

This is an illustrative JSON log schema. `request_id` is used for correlation, not as a metric label. Do not log document IDs, titles, or bodies unless necessary; counts and reasons are usually sufficient for triage. If auditing specific denied documents is required, emit a separate security audit event with controlled references and dedicated log ACLs.

### 9.1. Do Not Log Candidate Content Just to Obtain Counts

There is no need to enable `log-query-response` or log full `Document` objects just to know counts. Use `list.size()` at stage boundaries. When debugging content is necessary, use test fixtures or access-controlled snapshots rather than permanent production logs.

### 9.2. Do Not Log Raw Filter Expressions

Filters can contain tenant IDs, groups, emails, or sensitive attributes. Log `filter_version`, `filter_type`, or condition count instead of the full expression. If investigation is required, store policy decisions in an audit store with dedicated permissions.

## 10. Handling Empty Cases Before Calling the Model

When `selectedCount=0`, the application needs an explicit decision on whether to call the model. For RAG requiring grounded answers, it is usually best to return an insufficient-evidence response without sending an empty prompt to the model.

Example:

```java
RetrievalOutcome outcome = retrievalPipeline.retrieve(question, accessScope);

if (outcome.selectedDocuments().isEmpty()) {
    return AnswerResponse.insufficient(
        "The knowledge base currently lacks sufficient relevant evidence to answer the question."
    );
}

return answerGenerator.generate(question, outcome);
```

`RetrievalOutcome` and `AnswerResponse` are application types. Some products need the model to generate a response explaining why data is missing; in that case, use a prompt explicitly stating there is no evidence and enforcing abstention. Do not let the model supplement answers with outside knowledge when policy forbids it.

### 10.1. Controlled Fallback

When vector search is empty, you can try:

- Query transformation to clarify follow-up questions.
- Keyword/full-text search when vector search underperforms on exact identifiers or terms.
- Hybrid retrieval combining lexical and semantic signals.
- Query expansion with a cap on the number of sub-queries.
- Asking the user for clarification when the question is ambiguous.

Every fallback must preserve the same `AccessScope` and record candidate count, selected count, and empty reason separately by strategy. Never drop ACL filters or relax permissions just to find results.

### 10.2. Avoiding Infinite Fallback Loops

Cap rewrite attempts, sub-query counts, elapsed time, and total candidates. If all strategies return empty results, return an insufficient-evidence status. If a strategy hits a technical error, record the error separately and apply policy-defined fallback; do not treat errors as empty results.

## 11. Reading Metrics and Dashboards

A retrieval dashboard should answer:

- How many candidates does each request typically receive?
- How many candidates are selected into the context?
- What percentage of requests find no candidates?
- What percentage of requests have candidates yet end up with 0 selected?
- Which empty reason increased after the latest deployment?
- How do candidate/selected counts vary by retriever strategy?
- Are vector query, rerank, and context assembly durations increasing?
- Does `promptDocumentCount` match the number of documents the model actually receives?

Suggested panels:

| Panel | Metric/Chart | What to Watch |
|---|---|---|
| Candidate distribution | Histogram/percentile of candidate count | Whether retrieval routinely returns too few or too many results |
| Selected distribution | Histogram/percentile of selected count | Whether context selector retains an appropriate amount of data |
| Selection ratio | Selected/candidate when candidates > 0 | Filtering pressure from thresholds/budgets |
| Empty rate | Empty request rate by stage | Distinguishing no-match from empty selection |
| Empty reason | Counter by reason | Most common causes of empty results |
| Retrieval latency | Timer by retriever/backend | Whether the backend is slow or timing out |
| Context assembly latency | Timer by stage | Whether serialization or budget selection is a bottleneck |
| Prompt document count | Distribution summary | Number of segments actually sent to the model |

### 11.1. Prometheus Query Examples

With the `rag.retrieval.empty` Counter, you can inspect empty counts by stage and reason:

```promql
sum by (stage, reason) (
  rate(rag_retrieval_empty_total[5m])
)
```

Empty request rate over total retrieval requests:

```promql
sum(rate(rag_retrieval_empty_total{stage="retrieval"}[5m]))
/
sum(rate(rag_retrieval_requests_total[5m]))
```

Prometheus series names depend on the meter name and registry naming convention. Check `/actuator/prometheus` on your application to confirm final names. If the empty counter can increment multiple times within a single request across stages, define the matching denominator or create a separate `rag.retrieval.requests.empty` counter that increments at most once per empty logical request.

### 11.2. Do Not Use Selection Ratio as a Quality Score

A high selection ratio is not automatically good. If the selector keeps noisy chunks, the ratio is high while answer quality suffers. A low ratio is not always bad either if the reranker filters out irrelevant chunks.

Read the ratio alongside:

- Recall@K or relevance labels on an evaluation set.
- Citation coverage and claim support.
- Answer quality and abstention quality.
- Empty reason.
- Context token count and model latency.

Count metrics detect shifts and isolate stages; they do not replace content quality evaluation.

## 12. Alerting and Anomaly Detection

Do not alert on a single empty request. Some questions outside the knowledge base scope are expected. Alerts should be based on rates, baselines, and sustained windows.

Signals worth alerting on:

- Retrieval empty rate surging suddenly after a deployment.
- Median candidate count dropping sharply compared to baseline.
- Requests with candidates > 0 but selected = 0 spiking.
- `ALL_DENIED` rising abnormally, possibly indicating an ACL/filter mismatch.
- `CONTEXT_BUDGET` rising, possibly due to oversized chunks or a changed token budget.
- High backend returned count with very low post-ACL candidate count, possibly indicating a broken backend filter.
- Increasing retrieval latency or rising vector store errors.
- Prompt document count equal to 0 while generation is still invoked in a strictly grounded flow.

Example alert:

```text
If retrieval empty rate > 35% over 10 minutes
and at least 2x higher than the baseline for the same time window,
send an alert to the RAG team.
```

The thresholds above are illustrative examples. Establish baselines based on your actual corpus, domain, traffic, and question types. Do not put tenant IDs or user IDs into alert labels without cardinality and access controls.

## 13. Testing Candidate Counts, Selected Counts, and Empty Cases

Tests must verify counts at each boundary and confirm the right reason is recorded—not merely check the final answer.

### 13.1. Unit Testing the Metric Recorder

With `SimpleMeterRegistry`, you can verify sample counts and counters:

```java
@Test
void recordsZeroCandidateAndSelectedSamples() {
    SimpleMeterRegistry registry = new SimpleMeterRegistry();
    RagRetrievalMetrics metrics = new RagRetrievalMetrics(registry);

    metrics.recordCounts("vector", 0, 0, 0, 0);
    metrics.recordEmpty("retrieval", EmptyReason.NO_CANDIDATES);

    DistributionSummary candidates = registry.find(
        "rag.retrieval.candidate.documents"
    ).tag("retriever", "vector").summary();

    DistributionSummary selected = registry.find(
        "rag.retrieval.selected.documents"
    ).tag("retriever", "vector").summary();

    assertThat(candidates.count()).isEqualTo(1);
    assertThat(candidates.totalAmount()).isZero();
    assertThat(selected.count()).isEqualTo(1);
    assertThat(selected.totalAmount()).isZero();

    assertThat(registry.get("rag.retrieval.empty")
        .tag("stage", "retrieval")
        .tag("reason", "NO_CANDIDATES")
        .counter().count()).isEqualTo(1.0);
}
```

This test verifies that an empty request still records a `0` sample count. If your implementation uses different metric names or base units, adjust the lookup to match the registered meters.

### 13.2. Testing Candidates Present but Selected Empty

```java
@Test
void recordsSelectionEmptyWhenCandidatesExist() {
    RetrievalOutcome outcome = pipelineWith(
        candidates(5),
        selected(List.of()),
        EmptyReason.BELOW_THRESHOLD
    ).retrieve("question", accessScope);

    assertThat(outcome.isEmpty()).isTrue();
    assertThat(metricsValue("rag.retrieval.candidate.documents"))
        .isEqualTo(5.0);
    assertThat(metricsValue("rag.retrieval.selected.documents"))
        .isZero();
    assertThat(emptyCounter("selection", "BELOW_THRESHOLD"))
        .isEqualTo(1.0);
}
```

`pipelineWith`, `candidates`, `selected`, `metricsValue`, and `emptyCounter` are application test fixtures/helpers. The key assertions are that candidate count remains 5 while selected count is 0 and the empty reason belongs to the `selection` stage.

### 13.3. Testing Empty vs. Exception Distinction

Write two separate tests:

- Vector store returns `List.of()`: the request has outcome `empty`, increments the empty counter, and does not increment the retrieval error counter.
- Vector store throws a timeout exception: the request has outcome `error`, increments the error counter, and does not increment `NO_CANDIDATES`.

Never catch an exception and turn it into an empty list. Doing so makes dashboards report missing knowledge base data when the backend is actually failing.

### 13.4. Testing ACLs and Counts

Suppose the backend returns 6 documents, of which 2 are unauthorized:

| Count | Expected Value |
|---|---:|
| `backendReturnedCount` | 6 |
| `candidateCount` after ACL | 4 |
| `selectedCount` | Per selector, e.g., 3 |
| `promptDocumentCount` | 3 if all are serialized |

Tests must prove unauthorized documents never enter the selector, reranker, context, prompt, or citation allowlist. Backend counts can be recorded internally for diagnostics; do not return denied document counts to end users if doing so leaks information.

## 14. Integration Testing with a Real VectorStore

Mocking `VectorStore` tests orchestration logic, but does not prove the backend applies `topK`, thresholds, and filters accurately. Integration tests should use the same vector store type as production, such as via Testcontainers or a dedicated test service.

A baseline test suite:

1. Ingest a group of clearly relevant documents.
2. Ingest unrelated documents.
3. Ingest documents belonging to another tenant.
4. Query with fixed `topK` and tenant filter.
5. Record `backendReturnedCount` and post-ACL candidate count.
6. Vary the similarity threshold and observe result counts.
7. Query for a term absent from the corpus and verify an empty result.
8. Verify `selectedCount` after reranking/context budget.
9. Verify `promptDocumentCount` matches serialized segments.
10. Simulate a backend timeout and verify the outcome is `error`.

Do not assert exact result ordering if the backend or embedding model may vary rankings. Use clear fixtures and assert on IDs, result sets, or thresholds with safe margins. Integration tests must verify the absence of cross-tenant documents, not solely the presence of expected documents.

### 14.1. Testing Threshold Changes

Given the same query and corpus, raising the threshold usually reduces or maintains the number of accepted candidates, though exact behavior depends on the backend's similarity metric and semantics. Tests should verify the threshold configuration is passed properly and record actual counts rather than assuming every backend uses the same score direction.

### 14.2. Testing Context Budget

Create chunks of varying sizes and a small token budget. Verify:

- Candidate count does not change solely due to the context budget.
- Selected count reflects the segments chosen under the policy.
- Prompt document count reflects the segments actually serialized.
- If no chunk fits the budget, the empty reason is `CONTEXT_BUDGET`.
- Conditions or citation metadata are never truncated silently without recording it.

## 15. Tracking Query Transformation and Multiple Retrievers

In Conversational RAG or hybrid retrieval, a single question can spawn multiple sub-queries. Recording only total counts makes it hard to tell which query contributed results.

Record:

- Number of sub-queries generated.
- Candidate count by strategy or query branch.
- Number of unique candidates after merge.
- Number of duplicate chunks across branches.
- Final selected count.
- Empty reason per branch and for the aggregated result.

Example:

| Branch | Candidate Count | Notes |
|---|---:|---|
| Vector | 6 | Semantic similarity |
| Keyword | 4 | Exact term/full text |
| Graph expansion | 3 | Expanded from entity seeds |
| After merge/dedup | 9 | Four duplicate chunks merged |
| Selected | 5 | After rerank and context budget |

If the vector branch is empty while the keyword branch returns results, the overall request is not empty. Do not record overall `NO_CANDIDATES` just because one branch is empty. Store branch statuses and the aggregated status separately.

### 15.1. Do Not Add Branch Candidate Counts as Unique Counts

The sum `6 + 4 + 3 = 13` is the total number of occurrences across branches, not 13 unique chunks. After deduplication, only 9 may remain. Metric names should clearly distinguish `branch_candidate_count` from `unique_candidate_count` to prevent misreading dashboards.

### 15.2. Recording Empty Branches

An empty branch can be completely normal. For example, a query with no exact identifier may yield an empty keyword search while vector search still finds results. Alert only when a branch's empty rate spikes abnormally or causes overall retrieval to become empty.

## 16. Common Errors and Remedies

| Symptom | Possible Cause | Remedy |
|---|---|---|
| `topK=10` but only 2 results returned | Small corpus, restrictive filter, or threshold | Record `topK` and returned count; do not treat fewer than `topK` as an automatic error |
| Candidates exist but selected is 0 | Overly strict threshold, reranker, or context budget | Record empty stage/reason and inspect score distribution |
| Empty rate rises after deployment | Query transformation, filter, embedding, or index changed | Compare traces and metrics before/after release |
| High backend count but low post-ACL candidates | ACL/filter metadata mismatch | Check filter factory and post-filter; never relax permissions |
| Empty prompt yet model answers confidently | Generation called without evidence | Add an empty gate or explicit abstention prompt |
| Dashboard shows no empty requests | Code skips `record(0)` | Record sample `0` for every request |
| Selection ratio divides by 0 | Candidate count is 0 | Do not compute ratio when denominator is 0 |
| Metric cardinality grows continuously | Request/user/document IDs used as tags | Move IDs to controlled traces/logs |
| Logs contain document text | Query response logging enabled or full objects logged | Disable response content logging; log counts only |
| Timeouts counted as empty | Catching exceptions and returning an empty list | Separate error and empty outcomes |
| Candidate count double-counted | Retries or multiple branches summed into total count | Separate attempts, branches, and logical requests |
| Selected count mismatches prompt | Context assembler drops or trims additional chunks | Record `promptDocumentCount` after serialization |
| Empty vector branch marks hybrid request empty | Conflating branch status with overall status | Record branch outcomes and overall outcome separately |

## 17. Recommended Implementation Workflow for SPRING_AI_RAG

When adding observability for candidate counts, selected counts, and empty cases, proceed in order:

1. Diagram the actual retrieval pipeline and mark counting boundaries.
2. Standardize definitions of `backendReturnedCount`, `candidateCount`, `selectedCount`, and `promptDocumentCount`.
3. Distinguish empty results from exceptions/timeouts.
4. Define a bounded `EmptyReason` enum across stages.
5. Use Micrometer `DistributionSummary` to record per-request counts, including `0` samples.
6. Use `Counter` for empty requests/reasons and retrieval errors.
7. Compute selection ratio only when candidate count is greater than 0.
8. Use Spring AI built-in vector store observations for backend operations; add custom observations for selection/context assembly.
9. Keep metric labels low-cardinality; never put query, user, tenant, or document IDs in labels.
10. Write structured logs with counts, stage, reason, and request correlation ID; never log raw document content.
11. Build dashboards for candidate/selected distributions, empty rate, selection ratio, and latency.
12. Write unit tests for zero samples, empty selection, ACL filtering, and error distinction.
13. Write integration tests against a real vector store for thresholds, metadata filters, and no-match cases.
14. Evaluate pre/post-deployment baselines and set alerts on abnormal rate shifts.

Start with one measurable retriever and one selector. Once metrics stabilize, extend the same conventions to hybrid, graph, or multi-query retrieval. Avoid creating multiple similar metrics with conflicting definitions across modules.

## 18. Practice Exercise

Suppose a request has `topK=10` and the backend returns 8 chunks. After ACL, 6 chunks remain. Deduplication leaves 5. The reranker keeps 3. The context budget allows only 2 chunks into the prompt.

Complete the following:

1. Determine `backendReturnedCount`, `candidateCount`, `deduplicatedCount`, `rerankedCount`, `selectedCount`, and `promptDocumentCount`.
2. Create Micrometer `DistributionSummary` meters for candidate and selected counts.
3. Record sample `0` when the backend returns an empty list.
4. Create `EmptyReason` values for `NO_CANDIDATES`, `ALL_DENIED`, `BELOW_THRESHOLD`, and `CONTEXT_BUDGET`.
5. Write a test where 6 candidates exist but 0 are selected due to threshold.
6. Write a test for a backend timeout and prove it does not increment the empty counter.
7. Write a hybrid test where the vector branch is empty but the keyword branch returns results.
8. Attach a custom observation to context selection and record counts in the trace.
9. Verify metrics have no query text, tenant ID, or document ID as tags.
10. Build a dashboard for empty rate and selection ratio.
11. Add a canary string in a document and verify logs/traces record only counts, never the body.
12. Set up a test alert when the empty rate spikes abnormally after a threshold change.

The exercise passes when the dashboard distinguishes the backend finding no candidates from candidates being completely filtered out; empty requests are recorded with sample `0`; timeouts are recorded as errors; and metrics/logs never expose document content or sensitive identifiers.

## Conclusion

Retrieval observability requires recording counts across multiple boundaries. `backendReturnedCount` shows what the backend returned, `candidateCount` shows how many segments remain valid after ACL, `selectedCount` shows how many the selector retained, and `promptDocumentCount` shows how many actually reached the model. When counts reach 0, record the stage and reason; distinguish no-match, all-denied by ACL, below threshold, exhausted context budget, and technical errors. Spring AI provides Micrometer observations for vector store operations, while candidate/selected metrics must be instrumented at the application layer with `DistributionSummary`, `Counter`, and custom `Observation`s. Recording `0` samples, keeping metric labels low-cardinality, and avoiding document-body logging enable SPRING_AI_RAG to detect empty retrievals, investigate selection behavior, and monitor the pipeline while protecting data.

## References

- [Spring AI Reference: Observability](https://docs.spring.io/spring-ai/reference/observability/index.html)
- [Spring AI Reference: Metrics](https://docs.spring.io/spring-ai/reference/observability/metrics.html)
- [Spring AI Reference: VectorStore API](https://docs.spring.io/spring-ai/reference/api/vectordbs.html)
- [Spring Boot Reference: Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html)
- [Micrometer Documentation: Distribution Summary](https://docs.micrometer.io/micrometer/reference/concepts/distribution-summaries.html)
- [Micrometer Documentation: Observation](https://docs.micrometer.io/micrometer/reference/observation.html)
