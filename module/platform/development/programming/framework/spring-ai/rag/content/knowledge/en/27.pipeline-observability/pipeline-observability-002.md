# Linking Traces Across Questions, Retrieval Steps, and Final Responses

A RAG request traverses multiple components: the API receives the question, normalizes the query, checks permissions, the retriever calls the vector store, the reranker orders the results, the prompt composer assembles the context, the chat model generates the answer, and validation steps check citations. When only isolated logs from individual components exist, operations teams struggle to determine which retrieval run produced the final answer, which documents were selected, or which step introduced latency.

Distributed tracing solves this problem by linking operations belonging to the same request into a single trace. Each significant operation is represented by a span with start/end timestamps, parent-child relationships, and descriptive attributes. This allows operators to follow the path from the question through the retrieval branches, model calls, and final response within one journey.

In the **SPRING_AI_RAG** module, traces need to show the relationship between the question, retrieval steps, actual context sent to the model, and returned response. This lesson explains how to structure traces for a RAG pipeline, use Spring AI observability with Micrometer and OpenTelemetry, propagate context across asynchronous processing, add business attributes, protect sensitive data, and investigate incidents from a complete trace.

## 1. Why Link Traces End-to-End Across RAG?

An incorrect answer can originate from many layers:

- Query normalization drops a condition from the question.
- ACL filtering mistakenly removes a document the user is permitted to view.
- The vector store returns unsuitable candidates.
- The reranker ranks an outdated source ahead of the current one.
- The context selector drops a passage containing an exception.
- The prompt composer omits citation metadata.
- The chat model generates content not supported by the context.
- The citation validator or evaluator encounters an error.
- The cache returns a stale answer without running retrieval.

If logs only say "retrieval completed" and "model response generated," the operations team has no way to tell which step altered the evidence. A good trace lets you open a request and see the sequence of operations, step durations, candidate counts, selected source IDs, model/provider, token usage, and validation status.

Tracing also helps answer performance questions. Total latency can be high because the vector database is slow, query embedding is slow, reranking is time-consuming, the model responds slowly, or multiple retrieval branches run sequentially by mistake. A trace displays the duration and dependency relationships of each span.

## 2. Distinguishing Trace, Span, Log, and Metric

These four concepts are often used together, yet serve different roles:

| Signal | Question Answered | Example in RAG |
|---|---|---|
| Trace | The entire journey of a single request | A question from API entry to final response |
| Span | A single operation within that journey | Vector search, rerank, model call |
| Log | A detailed event or message at a point in time | Retrieval returned 8 candidates |
| Metric | Aggregated trends across many requests | p95 latency, tokens/request, error rate |

A trace consists of multiple spans. Spans can have parent-child relationships or link to another span when work does not sit in the same direct call tree. Logs can carry a trace ID and span ID to open the corresponding trace. Metrics are typically aggregated by low-cardinality attributes such as operation, provider, model, or status.

Do not use traces as a substitute for metrics. Traces are invaluable for investigating a specific request, but become expensive if retained for every request over long periods. Metrics reveal overall trends; traces explain individual anomalies.

## 3. Trace ID and Span ID

Each trace has a trace ID that identifies the entire journey. Each span has its own span ID. Child spans keep the same trace ID and reference a parent span ID.

Example:

~~~text
trace_id = 4bf92f3577b34da6a3ce929d0e0e4736

span: api.request
  span_id = 00f067aa0ba902b7
  parent = none

span: rag.pipeline
  span_id = b7ad6b7169203331
  parent = 00f067aa0ba902b7

span: vector.search
  span_id = 3c1a8e9d71d0a002
  parent = b7ad6b7169203331

span: chat.model
  span_id = 1f6c7b4a8a20e100
  parent = b7ad6b7169203331
~~~

The IDs above are only format examples. In a real system, the tracing library generates IDs and manages span relationships. The application should not generate a random UUID and call it a trace ID if distributed tracing compatibility is desired.

A trace ID links operations within a single request. A conversation ID groups multiple conversation turns. A request ID or interaction ID can be used for business workflows or support. These three identifiers have different lifecycles and should not be used interchangeably.

## 4. Designing the Span Tree for a RAG Request

A trace should reflect meaningful processing boundaries. Reference span tree:

~~~text
HTTP POST /chat
└── rag.pipeline
    ├── request.normalize
    ├── conversation.load
    ├── security.authorize
    ├── query.rewrite
    ├── retrieval
    │   ├── vector.search
    │   ├── keyword.search
    │   └── result.merge
    ├── rerank
    ├── context.select
    ├── prompt.compose
    ├── chat.client
    │   ├── advisor.retrieval
    │   └── chat.model
    ├── answer.validate
    ├── citation.validate
    └── response.serialize
~~~

Not every pipeline has all of these steps. Create spans for boundaries that need measurement, can fail, or require investigation. Do not create spans for every string concatenation or tiny line of code, because the trace will become overly dense and hard to read.

If retrieval has three branches running in parallel, each branch should be a child span of retrieval orchestration. If the reranker depends on the merge result, it should start after the search branches finish. The span tree reveals both wait times and concurrency.

## 5. Choosing Span Boundaries by Responsibility

A span should represent a clearly named operation with a measurable duration. For example:

- `retrieval`: the overall process of finding candidates.
- `vector search`: a single vector store query.
- `rerank`: ordering candidates against the query.
- `context selection`: selecting evidence within a budget.
- `prompt composition`: building the final messages.
- `chat model`: calling the model and receiving the response.
- `answer validation`: checking claims or relevance.
- `citation validation`: verifying cited sources.

Span names should remain stable across requests. Do not put query text, document IDs, or user IDs into span names. Variable values should be controlled attributes or stored in a separate detail store.

An operation may have child spans automatically instrumented by the framework. For example, a `ChatClient` span can contain an advisor span and a model span. Avoid creating a custom span with the same name and scope as a framework span unless it serves an additional purpose.

## 6. Linking the Question to Retrieval Branches

A trace needs to show which queries were used to find documents. With query rewriting or multi-query retrieval, one original question can produce multiple sub-queries.

You can record:

- Query operation type: `original`, `rewritten`, or `expansion`.
- Number of sub-queries.
- Query version or rewrite strategy.
- Query hash instead of raw query if the content is sensitive.
- Top K, similarity threshold, and filter category.
- Number of returned candidates.
- Provider or vector store invoked.
- Duration and status of each branch.

Example:

~~~text
rag.pipeline
└── retrieval
    ├── retrieval.query.original
    │   └── vector.search
    ├── retrieval.query.expansion.1
    │   └── vector.search
    ├── retrieval.query.expansion.2
    │   └── vector.search
    └── result.merge
~~~

Branch names can use an ordinal or stable operation type. Do not put the verbatim sub-query into the span name. If you need to inspect the original query during investigation, use an access-controlled debug store with retention limits instead of writing it directly into every trace.

## 7. Tracking Candidates, Reranking, and Context Selection

A common RAG failure occurs between the candidate set and the final context. The trace needs to record key count checkpoints:

| Stage | Suggested Attributes |
|---|---|
| Retrieval | `candidate.count` |
| ACL filtering | `authorized.count`, `filtered.count` |
| Deduplication | `unique.count`, `duplicate.count` |
| Reranking | `reranked.count`, `reranker.model` |
| Context selection | `selected.count`, `selected.token_estimate` |
| Evidence coverage | `requirement.count`, `requirement.covered_count` |
| Prompt composition | `prompt.input_token_estimate` |

You can record the IDs of selected chunks as a high-cardinality attribute if the tracing backend, retention, and access controls permit it. For a large corpus, store a context manifest in a separate store and record only the manifest ID in the trace. The manifest holds document ID/version, chunk ID, citation locator, ordering, and selection reason; the trace holds only a reference.

Do not record full chunk text inside a span. A trace containing source text can become a duplicate store of sensitive data and dramatically increase telemetry volume.

## 8. Linking the Actual Context to the Final Response

Crucially, the trace must show which context produced the response. Recording retrieval candidate IDs alone is insufficient if the reranker, selector, or prompt composer subsequently modifies the dataset.

Create a context manifest after the selection step. The manifest can include:

- Request/trace reference.
- Query or query hash.
- Document ID and source version.
- Chunk ID.
- Citation locator.
- Order placed in the prompt.
- Token estimate.
- Selection reason.
- ACL/policy version.
- Hash of the selected content if change detection is needed.

After generation completes, record the manifest ID along with response metadata: model, prompt version, finish reason, usage, and generated citation count. This lets an investigator trace from the answer back to the exact evidence set.

If context is modified between selection and generation, the manifest must reflect the actual messages sent. Do not create a manifest from the pre-rerank candidate list and treat it as the final context.

## 9. Tracing Across Services

A RAG system may call multiple services: API gateway, application service, identity service, vector database, reranker, model gateway, and observability collector.

Distributed tracing uses propagation headers, commonly W3C Trace Context with `traceparent` and `tracestate`. When service A calls service B, instrumentation propagates the context so spans on service B continue the same trace.

~~~text
Client
  |
  | traceparent
  v
API Gateway
  |
  | propagated context
  v
RAG Application
  |
  +----> Vector DB
  |
  +----> Reranker Service
  |
  +----> Model Gateway
             |
             v
          LLM Provider
~~~

Each service needs compatible instrumentation and exporters. If a downstream service does not support propagation, the trace breaks at that boundary. You can record a correlation key or span link as supported by the system, but do not pretend that isolated logs sharing a request ID automatically form a distributed trace.

Do not pass secrets over baggage or tracing headers. Trace context is metadata for correlation, not a channel for auth tokens or user data.

## 10. Correlation ID, Request ID, and Conversation ID

Common identifiers:

| Identifier | Scope | Purpose |
|---|---|---|
| trace ID | One distributed journey | Correlating spans across services |
| span ID | One operation | Identifying a specific step |
| request ID | One API invocation | Supporting operations and logs |
| conversation ID | Multiple conversation turns | Grouping conversation history |
| user/tenant ID | Principal and data scope | Authorization, partitioning |
| document/chunk ID | Evidence source | Provenance and citation |

Do not use conversation ID as trace ID because a conversation can span multiple requests. Do not use user ID as trace ID because one user can generate many traces and the ID can be identifying data.

Request ID and conversation ID can be recorded as trace attributes under appropriate protection policies. For user/tenant IDs, use internal identifiers that are pseudonymized or hashed per policy; never place them in high-cardinality metric labels.

## 11. Where Does Spring AI Support Observability?

Spring AI builds observability on the Spring and Micrometer ecosystem. Core components include instrumentation for metrics and tracing, covering:

- `ChatClient` and advisors.
- `ChatModel`.
- `EmbeddingModel` in supported implementations/providers.
- `VectorStore`.

When `ChatClient` calls `call` or `stream`, the `ChatClient`-layer observation measures execution time and propagates tracing context. Advisors have their own observations to measure execution time across the advisor chain. `ChatModel` has observations for model calls; `VectorStore` has observations for operations such as query, add, upsert, and delete.

This gives you traces out of the box for many parts of the pipeline without manually creating spans for every framework operation. However, RAG business logic such as query rewriting, evidence coverage, context manifests, or citation validation may still need custom observations.

Exact instrumentation details and attributes can vary across Spring AI, Spring Boot, and provider versions. Check the reference documentation matching your active dependencies.

## 12. Enabling Micrometer Tracing in Spring Boot

In a Spring Boot application, you can use Actuator with a tracing bridge and an OpenTelemetry exporter. Dependency versions should be managed by Spring Boot dependency management or a compatible BOM.

Maven dependency example:

~~~xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-actuator</artifactId>
    </dependency>

    <dependency>
        <groupId>io.micrometer</groupId>
        <artifactId>micrometer-tracing-bridge-otel</artifactId>
    </dependency>

    <dependency>
        <groupId>io.opentelemetry</groupId>
        <artifactId>opentelemetry-exporter-otlp</artifactId>
    </dependency>
</dependencies>
~~~

The bridge adapts Micrometer's tracing abstraction to OpenTelemetry. The exporter sends traces to an OTLP-compatible collector or backend. You can use backends such as Jaeger, Tempo, or an internal observability platform.

Illustrative configuration example:

~~~yaml
management:
  tracing:
    sampling:
      probability: 0.10
  otlp:
    tracing:
      endpoint: http://otel-collector:4318/v1/traces
~~~

The endpoint and sampling probability should be configured per environment. In production, do not send traces to a test endpoint or use 100% sampling on high-traffic endpoints without evaluating cost and data exposure.

## 13. Default Observations of ChatClient and ChatModel

Spring AI records an observation for `ChatClient` when `call` or `stream` is invoked. This observation measures operation duration and propagates tracing context. Attributes can indicate operation type, provider framework, streaming mode, and configured advisors.

`ChatModel` records the model call operation, execution duration, and token usage when supplied by the provider. Useful information can include:

- Requested model and response model.
- Provider/system.
- Operation name.
- Input/output token usage.
- Response finish reason if supported.
- Model call duration.
- Error status.

Exact observation names and keys depend on the version. Use the names from the Spring AI observability reference for your running version rather than hardcoding an outdated list of attributes.

Do not enable prompt or completion logging merely to enrich traces. Prompt and answer text frequently contains user data, internal documents, or sensitive information.

## 14. Observing VectorStore and EmbeddingModel

Spring AI instruments `VectorStore` operations via Micrometer. Traces can show query, add, upsert, or delete operations, the vector store provider, top K, and supported query metadata.

For retrieval, useful attributes include:

- Operation type.
- Vector database/provider.
- Top K.
- Similarity threshold.
- Metadata filters in a safe form.
- Returned document count if supplied by the instrumentation/provider.
- Duration and error.

`EmbeddingModel` observations measure duration and token usage of embedding operations on supported providers. When a RAG request generates a query embedding, this span can appear beneath the request trace if context propagation is preserved.

Not all providers offer the same level of instrumentation. If a custom vector store or embedding adapter does not emit observations, you can wrap the call in a custom `Observation` to measure duration and status.

## 15. Low-Cardinality and High-Cardinality Attributes

Micrometer distinguishes between low-cardinality and high-cardinality attributes:

- **Low-cardinality:** has a bounded number of values, suitable for both metrics and traces.
- **High-cardinality:** can have very many distinct values, generally only appropriate for traces.

Examples:

| Attribute | Usually Appropriate Classification |
|---|---|
| `operation = query` | Low |
| `provider = pgvector` | Low |
| `model family = embedding-vX` | Low if the value set is bounded |
| `outcome = success/error` | Low |
| `trace ID` | High |
| `request ID` | High |
| `document ID` | High |
| `conversation ID` | High |
| `raw query text` | High and potentially sensitive |
| `chunk ID list` | High and potentially large |

Do not put trace ID, request ID, user ID, or raw query into metric tags. If every request generates a new value, the number of time series grows rapidly and overloads the metrics backend.

For high-cardinality attributes, record only what truly aids investigation, bound their size, and apply appropriate retention. If a chunk ID list is too long, store a manifest outside the trace and record only the manifest ID.

## 16. Creating Custom Observations for Business Steps

Built-in observations do not inherently know the business semantics of query rewriting, evidence selection, or citation validation. You can use Micrometer `Observation` to wrap these steps.

Example:

~~~java
import java.util.function.Supplier;

import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;

public class RagPipelineTracer {

    private final ObservationRegistry observationRegistry;

    public RagPipelineTracer(ObservationRegistry observationRegistry) {
        this.observationRegistry = observationRegistry;
    }

    public <T> T observeRetrieval(
            String tenantScope,
            String strategy,
            Supplier<T> operation) {

        return Observation.createNotStarted(
                "rag.retrieval",
                observationRegistry)
            .lowCardinalityKeyValue("rag.strategy", strategy)
            .highCardinalityKeyValue("rag.tenant.scope", tenantScope)
            .observe(operation);
    }
}
~~~

This is an illustrative example using the Micrometer Observation API; data types, operation names, and attributes are chosen by the application. If `tenantScope` has many values, consider pseudonymizing it or omitting it from traces when unnecessary. Do not use an arbitrary tenant ID as a low-cardinality tag.

Separate observations can be created for:

- `rag.query.rewrite`
- `rag.context.select`
- `rag.prompt.compose`
- `rag.answer.validate`
- `rag.citation.validate`

Standardize naming conventions and shared attributes so dashboards and trace queries remain easy to use. Avoid generating dynamic operation names from queries or document titles.

## 17. Recording Counts and Outcomes Without Sensitive Content

A trace should carry enough metadata to explain the pipeline without necessarily holding raw prompts or context.

A useful attribute set:

~~~text
rag.request.mode = "conversational"
rag.retrieval.strategy = "hybrid"
rag.retrieval.top_k = 20
rag.retrieval.candidate_count = 20
rag.retrieval.authorized_count = 17
rag.context.selected_count = 6
rag.context.token_estimate = 4200
rag.evidence.requirement_count = 3
rag.evidence.covered_count = 3
rag.response.citation_count = 4
rag.response.validation = "passed"
~~~

The keys above are application-defined conventions, not Spring AI default keys. Distinguish low-cardinality outcomes from high-cardinality IDs. Counts and durations should be recorded as metric measurement values; model family, provider, strategy, and outcome can serve as metric labels if their value sets are bounded. Request-specific manifest IDs belong in traces.

When specific content must be inspected, use a dedicated evidence/debug store with access controls, retention, and auditing. Traces should only reference that record.

## 18. Propagating Tracing Context Across Asynchronous Processing

RAG may run multiple retrieval branches in parallel, stream model output, or offload tasks to executors. If tracing context is not propagated, child spans can start new traces or become detached from their parent.

Situations requiring attention:

- `CompletableFuture` and custom `Executor`s.
- `@Async` methods.
- Reactor `Mono`/`Flux`.
- Message brokers and background workers.
- Streaming SDKs using their own thread pools.
- Batch embedding or indexing.

In Spring, use the context propagation mechanisms supported by Micrometer/Spring Boot and configure executors properly. With Reactor, ensure context flows via Reactor Context rather than relying solely on `ThreadLocal`. With custom executors, a `TaskDecorator` or context-aware executor may be needed.

Do not assume every async boundary automatically propagates context. Write integration tests verifying the trace ID and parent span of asynchronously executed operations. If a task runs after the request completes, use a span link or correlation reference rather than forcing it into an overly long-lived child span.

## 19. Tracing Parallel Retrieval and Background Ingestion

When multiple sub-queries execute in parallel, they should share the same trace ID while having distinct span IDs and the same parent orchestration span.

~~~text
rag.retrieval
  ├── search.semantic
  ├── search.keyword
  └── search.metadata
       |
       v
  result.merge
       |
       v
  rerank
~~~

Overall retrieval duration does not necessarily equal the sum of branch durations because they may run concurrently. The trace UI makes overlapping intervals clear.

Background ingestion is usually an independent workflow rather than a child span of the upload request if it executes after the HTTP request finishes. You can store the ingestion job ID and source document ID in trace attributes while creating a separate trace for the job. If linking back to the upload request is needed, use a span link or correlation ID as supported by the tracing SDK.

Do not keep an HTTP span open for minutes waiting on asynchronous ingestion if the API has already returned a job ID. Separating the request lifecycle and job lifecycle enables accurate latency, retry, and status tracking.

## 20. Correlating Traces with Logs

When logs include trace ID and span ID, investigators can jump from a log line directly to the corresponding trace. In Spring Boot with Micrometer Tracing, correlation fields are typically integrated into the logging context once the bridge is configured.

Structured log example:

~~~json
{
  "timestamp": "2026-11-28T10:30:00Z",
  "level": "INFO",
  "message": "retrieval completed",
  "traceId": "4bf92f3577b34da6a3ce929d0e0e4736",
  "spanId": "3c1a8e9d71d0a002",
  "requestId": "req-7f12",
  "operation": "rag.retrieval",
  "candidateCount": 20,
  "selectedCount": 6
}
~~~

This is an example log structure. Do not log raw queries, prompts, document text, or access tokens merely for search convenience. Logs should contain event names, statuses, durations, counts, and protected IDs.

Do not generate another trace ID in logs when the active tracing context already has one. If a request ID is needed for support, store it as a separate field.

## 21. Tracking Model Usage and Cost on Traces

A RAG trace can include multiple model operations: query rewriting, embedding, model-based reranking, answer generation, and evaluation. Token usage must be broken down by operation to know where cost comes from.

You can record:

- Model/provider per operation.
- Input/output token usage.
- Invocation count.
- Batch size.
- Retry count.
- Duration.
- Finish reason.
- Estimated cost based on pricing tables/config version if computed by the application.

Do not sum token usage across all spans and treat it as a single generation token count. Query rewriting, embedding, and evaluators also consume their own resources. One request can invoke multiple models, so cost attribution must preserve operation type and model.

Do not store monetary amounts as metric labels. You can record cost estimates in traces or aggregate by model/operation in metrics and billing analytics.

## 22. Securing Data in Traces

Traces may contain queries, document IDs, tenants, model metadata, and sometimes prompts/completions. Even as operational data, this information can still be sensitive.

Principles:

- Do not export prompts and completions by default.
- Do not record raw queries unless necessary.
- Do not record `Document` contents or vector payloads.
- Do not record API keys, bearer tokens, or secrets.
- Pseudonymize user/tenant identifiers when needed.
- Restrict permissions to view traces.
- Set retention based on purpose and data classification.
- Protect exporters, collectors, and backends.
- Apply redaction before export if instrumentation can collect sensitive data.
- Audit trace access in environments handling sensitive data.

By default, Spring AI does not export prompt/completion content in observations due to size and privacy risks. Properties that enable content logging must be tightly controlled and enabled only temporarily in controlled environments with approved data.

Trace backends often grant broad read access to operations teams. Do not place any content into traces that not everyone with telemetry access is authorized to read.

## 23. Sampling and Retention

Not every request needs a full trace stored. Sampling balances cost, performance, and investigative capability.

A strategy might:

- Keep a small percentage of normal requests.
- Keep traces with errors or exceptions.
- Keep high-latency traces.
- Keep traces with failed evaluation outcomes.
- Temporarily increase sampling during incident investigation.
- Shorten retention for traces containing sensitive attributes.

Head sampling decides at the start of a trace whether it is sampled. Tail sampling can decide after observing status or latency, but requires a compatible collector and configuration. Not all backends support tail sampling identically.

Sampling must never be used to skip mandatory auditing. When business requirements call for recording a security or transaction event, use a dedicated audit log; tracing is not an immutable audit store.

## 24. Reading Traces to Diagnose Incorrect Answers

When a user reports an incorrect answer, investigate in sequence:

1. Find the trace using the request ID or interaction ID.
2. Verify the trace belongs to the right tenant and request.
3. Inspect the original query and query rewrite metadata.
4. Check retrieval candidate count and search branches.
5. Check ACL filtering and the number of authorized candidates.
6. Check rerank order and context selection.
7. Open the context manifest to confirm the actual evidence.
8. Check prompt version and model operation metadata.
9. Review token usage, finish reason, and model errors.
10. Check answer/citation validation.
11. Cross-check response metadata against selected sources.
12. Classify the fault under retrieval, context assembly, generation, or validation.

For example, retrieval finds the right document, yet context selection drops the chunk containing an exception due to budget constraints. The trace will show the candidate ID present during retrieval but absent from the selected evidence manifest. In that case, the fault lies in selection policy; switching models will not fix the root cause.

## 25. Reading Traces to Diagnose Latency

Total request time can be analyzed span by span:

| Span | Duration | Interpretation |
|---|---:|---|
| `request.normalize` | 5 ms | Input normalization |
| `vector.search` | 180 ms | Vector store query |
| `keyword.search` | 75 ms | Full-text query |
| `result.merge` | 12 ms | Merging |
| `rerank` | 240 ms | Reranking |
| `prompt.compose` | 8 ms | Context assembly |
| `chat.model` | 1,850 ms | Answer generation |
| `citation.validate` | 45 ms | Citation check |

These numbers are examples. If two search spans run in parallel, do not add their durations together to infer total retrieval wall-clock time. Inspect the timeline and parent-child relationships to understand actual elapsed time.

A long span does not always mean that component itself is abnormally slow. It may include queue wait time, retries, or network latency. Inspect child spans, events, and error attributes to locate where time was spent.

## 26. Error Handling and Span Status

When an operation fails, the span should record error status and an appropriate error type. Do not catch an exception and mark the span successful just to keep traces from turning red.

Suggested classifications:

- Retrieval timeout.
- Vector store unavailable.
- Authorization denied.
- Reranker failure.
- Prompt budget exceeded.
- Model rate limit.
- Model timeout.
- Output truncated.
- Citation validation failed.
- Evaluation failed.
- Client cancellation.

A request can return a successful fallback even when one retrieval branch fails. The trace should reflect each branch's status alongside the final outcome; do not mark the entire pipeline as failed if fallback is designed behavior, yet do not hide the error in the child span either.

For exceptions, record the exception type and error code. Avoid putting exception messages containing raw queries, URLs with credentials, or sensitive payloads into traces.

## 27. Verifying Trace Propagation with Integration Tests

Unit tests on a single service are not sufficient to verify tracing across HTTP, async executors, and model adapters. Include integration tests using an in-memory tracer/exporter or a test observation handler.

Conditions to verify:

- The HTTP request creates a root trace.
- The RAG pipeline span is a child of the request span.
- Retrieval and vector queries belong to the same trace.
- `ChatClient` and `ChatModel` spans are properly linked.
- Async branches preserve the trace ID and have valid parents/links.
- Error spans record error status.
- Log correlation contains the trace ID.
- No raw prompts/completions appear in attributes when content logging is disabled.

Do not assert specific span IDs because IDs are randomly generated. Assert matching trace IDs, parent relationships, operation names, and stable attributes.

## 28. Configuring Spring AI Observability Safely

Exact properties depend on the Spring AI version. In current releases, content-related options commonly look like:

~~~yaml
spring:
  ai:
    chat:
      client:
        observations:
          log-prompt: false
      observations:
        log-prompt: false
        log-completion: false
    vectorstore:
      observations:
        log-query-response: false
~~~

This is an example configuration. Verify the exact prefixes and properties available in your application's dependency version; some properties have been renamed across releases. Keep content logging disabled in production unless specific approval and safeguards are in place.

Spring AI records observation metadata even when prompt/completion content is not exported. Therefore, you can build valuable traces from durations, operations, providers, token usage, counts, and protected IDs without storing verbatim content.

## 29. Limitations of Tracing

Tracing shows that operations occurred and their timing relationships; it does not by itself prove content quality.

A trace can show that vector search returned 10 documents, without proving those 10 documents are relevant. A trace can record that the model returned 1,200 output tokens, without proving the answer is accurate. A citation ID in an attribute likewise does not prove the citation points to a passage supporting the claim.

Combine tracing with:

- Retrieval evaluation and relevance judgments.
- Evidence coverage.
- Faithfulness/fact checking.
- Citation validation.
- ACL tests.
- Golden query regression.
- Human review for high-risk cases.

Traces provide reproducibility of the data path. Evaluators and test datasets are what assess whether content meets quality criteria.

## 30. Implementation Checklist

- Every RAG request has trace context initialized at the HTTP boundary.
- Trace IDs and span IDs are managed by the tracing framework.
- The span tree reflects query, retrieval, rerank, selection, generation, and validation.
- Parallel retrieval branches have appropriate parent/link relationships.
- `ChatClient`, `ChatModel`, advisor, and `VectorStore` observations are enabled.
- Custom observations wrap only necessary business steps.
- Request IDs and conversation IDs are kept distinct from trace IDs.
- Queries and document provenance are linked via a context manifest.
- Low-cardinality and high-cardinality attributes are properly classified.
- Trace IDs, user IDs, or raw queries are never used as metric labels.
- Async executors and Reactor context propagation are tested.
- Logs include trace ID/span ID to open the corresponding trace.
- Token usage is attributed to the right model operation.
- Error status and finish reason are recorded.
- Prompt/completion and vector response contents are not exported by default.
- Exporters, collectors, and backends have appropriate access controls and retention.
- Sampling captures error and high-latency traces at target rates.
- Integration tests verify trace propagation.
- Runbooks exist for using traces to investigate retrieval, context, and generation issues.
- Content quality is evaluated with dedicated evaluators/tests rather than inferred from traces.

Linking traces across questions, retrieval steps, and final responses enables operations teams to view a RAG request as a structured journey. Spring AI already instruments many components through Micrometer, while applications add observations for business steps such as query rewriting, context selection, and citation validation. When trace IDs propagate across services, context manifests link responses to actual evidence, attributes are properly classified, and sensitive content is not exported by default, investigating quality, latency, and cost becomes evidence-driven.

## References

- [Spring AI — Observability](https://docs.spring.io/spring-ai/reference/observability/index.html)
- [Spring AI — Chat Client API](https://docs.spring.io/spring-ai/reference/api/chatclient.html)
- [Micrometer — Observation](https://docs.micrometer.io/micrometer/reference/observation.html)
- [Micrometer Tracing](https://docs.micrometer.io/tracing/reference/)
- [OpenTelemetry — Context Propagation](https://opentelemetry.io/docs/concepts/context-propagation/)
- [W3C — Trace Context](https://www.w3.org/TR/trace-context/)
