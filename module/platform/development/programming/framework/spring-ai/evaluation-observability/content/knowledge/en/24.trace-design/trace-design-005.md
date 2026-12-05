# Naming Spans and Attributes with Diagnostic Value

A trace can contain every span yet remain hard to investigate if spans carry generic names like `process`, `request`, or `callModel` with no metadata about prompt version, model, retriever, tool, and outcome. Conversely, if span names embed raw questions, user IDs, or order numbers, traces become hard to aggregate, expensive to store, and risk exposing sensitive data. Good design must answer two questions: **which operation is this span measuring?** and **which attributes explain what happened?**

This lesson belongs to the **Trace Design** chapter of the `SPRING_AI_EVALUATION_OBSERVABILITY` module. This module supports evaluating Spring AI application quality with datasets, relevance/fact-checking criteria, and RAG/tool-calling tests, while tracking metrics, traces, cost, and latency across prompt, model, and pipeline versions. Accordingly, the conventions here serve both operational diagnostics and evaluation analysis.

After this lesson, you will be able to:

- Assign stable span names that describe operations without per-request data.
- Select useful attributes for HTTP, retrieval, embeddings, vector stores, rerankers, models, tools, and judges.
- Distinguish resource attributes, span attributes, events, logs, and metrics.
- Place low-cardinality metric dimensions and high-cardinality trace details appropriately.
- Use Micrometer Observation in Spring Boot/Spring AI to record allowlisted metadata.
- Analyze traces across prompt/model/index/rubric versions without confusing technical errors with wrong answers.

## 1. Span names answer "what is it doing?"

A **span name** describes an operation with a start and end time. It should tell trace viewers what work is executing, not all the inputs or outputs of that work.

A good name is:

- Stable across requests and repeated runs of the same operation type.
- Phrased to express an action or work boundary.
- Specific enough to distinguish retrieval, reranking, generation, tool execution, and evaluation.
- Free of embedded IDs, questions, document titles, query URLs, exception messages, or user content.
- Unchanged across prompt variants, tenants, case IDs, or model aliases when the underlying operation type is the same.

Examples:

| Avoid | Prefer | Reason |
|---|---|---|
| `process` | `app.ai.answer` | Identifies this as the answering operation |
| `call-12345` | `app.ai.model.generate` | Avoids per-request span names |
| `search-policy-tenant-A` | `app.rag.vector.search` | Keeps tenant out of the name |
| `ask-How-do-I-return` | `app.rag.query.rewrite` | Keeps raw questions out of span names |
| `tool-DH-001` | `app.ai.tool.execute` | Keeps order IDs out of the name |
| `judge-prompt-B-rag-017` | `app.ai.evaluation.case` | Keeps name stable; moves version/case to proper metadata |

### 1.1. Name after the operation, not implementation details

If code switches from PostgreSQL to another vector database while the business operation remains "retrieve evidence", the business span name `app.rag.retrieve` can stay the same. Child data-client spans will reflect the specific implementation such as PostgreSQL/HTTP/gRPC.

Separate the two layers:

```text
app.rag.retrieve                     [business operation]
└── CLIENT POST /collections/search  [transport operation]

app.rag.retrieve                     [business operation]
└── DB CLIENT SELECT policy_chunks   [database operation]
```

Do not name it `app.rag.pgvector.retrieve` if you want one dashboard comparing the same operation across backends. Backend choice can be represented by an `app.rag.store.type` attribute or appropriate resource/service metadata.

### 1.2. Keep dynamic data out of span names

A span name like `answer.case-001.variant-B` creates a different name per case/variant. That makes trace queries, dashboards, and aggregations difficult to manage. Instead use:

```text
span.name = app.ai.answer
attributes:
  app.ai.prompt.version = prompt-B
  app.ai.evaluation.case_id = rag-001
```

Dynamic attributes must still obey cardinality and security policies. `case_id` can help when looking up a specific trace, yet should never become a metric label.

## 2. Naming conventions for a Spring AI application

Maintain a dedicated namespace for application-defined operations, such as `app.ai.` and `app.rag.`. The names below are **proposed conventions**, not default names guaranteed to be emitted by Spring AI:

| Operation | Suggested span name | Measurement scope |
|---|---|---|
| Business answer flow | `app.ai.answer` | Full answer generation flow |
| ChatClient request | Existing framework observation/span or `app.ai.chatclient.call` | Advisor chain and chat handling |
| Query rewrite | `app.rag.query.rewrite` | Normalizing query before retrieval |
| Query embedding | `app.rag.query.embed` | One actual query embedding step |
| Overall retrieval | `app.rag.retrieve` | Searching and normalizing candidates |
| Vector search | `app.rag.vector.search` | One vector store query operation |
| Keyword search | `app.rag.keyword.search` | One keyword search operation |
| Result merging | `app.rag.results.merge` | Deduplicating/fusing multiple sources |
| Reranking | `app.rag.rerank` | Reordering candidates |
| Context assembly | `app.rag.context.build` | Selecting and formatting evidence |
| Citation validation | `app.rag.citation.validate` | Verifying source references |
| Model generation | `app.ai.model.generate` | One logical model invocation |
| Tool dispatch | `app.ai.tool.dispatch` | Selecting and validating a tool |
| Tool execution | `app.ai.tool.execute` | Executing a callback/tool |
| Evaluation run | `app.ai.evaluation.run` | One evaluation run |
| Evaluation case | `app.ai.evaluation.case` | Grading one case |
| Judge model call | `app.ai.judge.generate` | One judge model invocation |
| Result persistence | `app.ai.evaluation.persist` | Writing verdict/artifact |

### 2.1. Do not duplicate framework spans

Spring Boot, Micrometer, Spring AI, HTTP clients, JDBC drivers, or the OpenTelemetry Java agent may already emit observations/spans for certain operations. Before adding manual spans:

1. Run a representative request with tracing enabled.
2. Open the trace and inspect existing spans.
3. Check names, parents, durations, and attributes.
4. Add business spans only where a missing boundary or multi-step aggregation is needed.
5. Never wrap a single HTTP/SQL/model request in another identical span merely to inflate span count.

For example, if JDBC instrumentation already emits an SQL span, `app.rag.vector.search` can cover query preparation, filter validation, mapping, and results. The child DB span measures only the database call. Both spans add distinct perspectives; if both wrap the exact same duration with no new metadata, consider removing one layer.

### 2.2. Span names and semantic conventions

For standard operations like HTTP, databases, RPC, and messaging, prefer the current **semantic conventions** of OpenTelemetry or your active instrumentation. Standard names and attributes evolve across convention versions; pin library/agent versions and verify real output on upgrades.

Application custom span names should add business semantics. Never invent non-standard HTTP/DB span names when auto-instrumentation already owns that boundary.

## 3. Resource attributes, span attributes, events, and metrics

Not all metadata belongs on spans. Placing each piece in the right place improves queryability and cuts cost:

| Component | Description | Example |
|---|---|---|
| Resource attributes | Identifies the service/process/deployment emitting telemetry | `service.name`, `service.version`, `deployment.environment.name` |
| Span attributes | Describes a specific operation | `app.ai.prompt.version`, `gen_ai.provider.name` |
| Span events | Point-in-time occurrence inside a span | `retry_scheduled`, `context_truncated` |
| Span status | Operational outcome of the operation | OK/ERROR or default unset status |
| Metrics | Aggregated measurements across many operations | p95 latency, request count, token counters |
| Logs | Event details optionally linked with trace/span ID | Invalid judge JSON schema, source filter rejected |
| Evaluation result | Dataset/rubric verdict and provenance | relevance FAIL, fact checking PASS |

### 3.1. Resource attributes: "which service produced this telemetry?"

Resource attributes are normally configured at process/deployment scope, for example:

| Key | Example | Purpose |
|---|---|---|
| `service.name` | `answer-api` | Service name |
| `service.version` | `2.4.1` | Application version |
| `deployment.environment.name` | `staging` | Runtime environment |
| `service.namespace` | `ai-platform` | Service group |
| `cloud.region` | `ap-southeast-1` | Deployment region if applicable |

These do not vary per request. Never set prompt versions or case IDs as resource attributes, since they change per operation and fragment resource identity.

### 3.2. Span attributes: "which configuration ran this operation?"

Example model span:

```text
span.name = app.ai.model.generate
attributes:
  gen_ai.operation.name = chat
  gen_ai.provider.name = openai
  gen_ai.request.model = configured-model-alias
  app.ai.prompt.version = answer-prompt-v7
  app.ai.pipeline.version = rag-pipeline-v4
  gen_ai.usage.input_tokens = 640
  gen_ai.usage.output_tokens = 82
```

`gen_ai.*` keys belong to OpenTelemetry GenAI semantic conventions and continue to evolve across versions. Check the active convention and instrumentation version in use; do not assume every Spring AI release emits these exact keys. `app.ai.*` is an illustrative custom application namespace.

### 3.3. Events: "what happened mid-operation?"

An event works well for instantaneous milestones that do not need their own duration:

- `retry_scheduled` with attempt number and categorized retry reason.
- `fallback_selected` when switching from semantic search to keyword search.
- `context_truncated` when context exceeds budget.
- `citation_rejected` when a source reference is invalid.
- `tool_policy_denied` when policy blocks a tool.

If an action has substantial duration or remote I/O, consider a separate child span. Never create a span per streaming token; use summary events/metrics such as time-to-first-token and stream cancellation.

### 3.4. Metrics are not storage for every trace attribute

Metrics should use dimensions with bounded value sets, such as operation, provider family, outcome, and environment. Never add `traceId`, `caseId`, raw URLs, user IDs, or document IDs as labels. Traces and result stores serve detailed investigations; metrics serve aggregate statistics.

## 4. Low-cardinality vs. high-cardinality in Micrometer

Micrometer Observation distinguishes:

- **Low-cardinality key-values:** usable for both metrics and traces.
- **High-cardinality key-values:** intended for tracing/observation details only, excluded from metric dimensions.

Examples:

| Attribute | Typical classification | Reason |
|---|---|---|
| `feature=policy_assistant` | Low | Few features, finite value set |
| `operation=retrieve` | Low | Stable operation set |
| `provider=openai` | Low if providers are bounded | Groups by provider |
| `outcome=success/error` | Low | Small status set |
| `prompt.version=prompt-v7` | Policy-dependent; low if version count is bounded | Versions grow over time |
| `trace.id` | High | Nearly unique per trace |
| `evaluation.case_id` | High | One value per case |
| `document.id` | High | Many data sources |
| `user.id` | High and sensitive | Can identify users |
| `raw.question` | Should not be recorded | Sensitive data and unbounded cardinality |

**Low/high cardinality does not equate to public/private.** A low-cardinality field can still be sensitive, and a high-cardinality field is not automatically permitted. Privacy and cardinality are two separate checks.

### 4.1. Metric cardinality grows as a Cartesian product

Suppose a metric has these labels:

- 5 providers
- 8 model families
- 4 outcomes
- 6 environments
- 20 prompt versions

Maximum series count by product:

\[
5 \times 8 \times 4 \times 6 \times 20 = 19{,}200
\]

This is an illustrative example; actual series count also depends on realized label combinations and the backend. Adding a `case_id` label with tens of thousands of values explodes series count rapidly. Keep metric labels for bounded groups, and open traces or result artifacts for per-case queries.

### 4.2. Controlled high-cardinality attributes in traces

In traces, a `caseId` or `runId` helps locate the matching evaluation record. Add it only when:

- There is a clear diagnostic purpose.
- Values contain no PII/secrets.
- The trace backend enforces appropriate access controls, retention, and redaction.
- Attribute sizes are bounded.
- Values are never used to create metric series.

If a case ID can link back to personal data, use an opaque ID or pseudonymous key and keep the mapping inside an access-controlled result store.

## 5. Diagnostic attributes for HTTP and the application layer

For HTTP server/client spans, prefer current semantic conventions and built-in instrumentation. Common keys in recent convention versions:

| Attribute | Meaning | Example |
|---|---|---|
| `http.request.method` | HTTP method | `POST` |
| `http.route` | Route template | `/api/answers` |
| `http.response.status_code` | Returned status | `200` |
| `server.address` | Target host/service | Normalized host |
| `error.type` | Categorized error type | `timeout` |

Exact key names depend on the HTTP semantic convention and instrumentation version. Never copy raw URLs containing query strings or order IDs into span names; use route templates like `/orders/{id}`.

### 5.1. Attributes for business operations

The `app.ai.answer` span can use:

| Custom key | Example | Notes |
|---|---|---|
| `app.ai.feature` | `policy_assistant` | Feature group |
| `app.ai.operation` | `answer` | Operation type |
| `app.ai.mode` | `rag` | direct/rag/tool-assisted |
| `app.ai.pipeline.version` | `rag-v4` | Pipeline version |
| `app.ai.outcome` | `completed` | Categorized technical outcome |
| `app.ai.fallback.used` | `true` | Whether fallback occurred |

Never put answer text, user IDs, or conversation transcripts into these attributes.

### 5.2. Distinguishing HTTP status from AI quality

An endpoint may return HTTP 200 with an ungrounded answer. In that case:

- The HTTP span reflects a handled request and successful response.
- The model span reflects a completed provider invocation.
- The evaluation record may report `groundedness=FAIL` or `fact_check=FAIL`.

Do not set the HTTP span to ERROR just because the judge marked an answer wrong. Conversely, a judge timeout is an operational error on the evaluation operation, not an answer content FAIL verdict.

## 6. Attributes for RAG and data access

A retrieval span should help answer: **which strategy ran, with what configuration, how many results returned, and did fallback occur?** Attributes must describe the operation without putting raw queries or documents into telemetry.

### 6.1. Query rewrite and embedding

| Suggested key | Example | Diagnostic value |
|---|---|---|
| `app.rag.query.rewrite.enabled` | `true` | Whether query rewriting ran |
| `app.rag.query.rewrite.strategy` | `llm` / `rule_based` | Rewriting mechanism |
| `app.rag.embedding.provider` | `configured-provider` | Embedding source |
| `app.rag.embedding.model` | `embed-model-v3` | Embedding model/version |
| `app.rag.embedding.dimension` | `1536` | Vector dimensionality |
| `app.rag.embedding.outcome` | `success` / `error` | Operation outcome |

Never record raw queries or full float vectors. If you need to compare query rewrites, store hashes or redacted artifacts in an access-controlled result store; traces only keep `rewrite.enabled`, strategy, model version, and outcome.

### 6.2. Vector search and metadata filters

| Suggested key | Example | Diagnostic value |
|---|---|---|
| `app.rag.store.type` | `pgvector` | Backend type |
| `app.rag.search.strategy` | `semantic` / `hybrid` | Retrieval strategy |
| `app.rag.search.top_k` | `8` | Requested candidate count |
| `app.rag.search.hit_count` | `6` | Actual returned results |
| `app.rag.search.filter_applied` | `true` | Code configured a filter |
| `app.rag.search.filter_policy_version` | `tenant-filter-v2` | Policy version |
| `app.rag.index.version` | `policy-index-v4` | Index version |
| `app.rag.search.outcome` | `hit` / `empty` / `error` | Retrieval outcome |

`filter_applied=true` only shows the application recorded setting a filter; it **does not prove the database actually enforced it properly**. Integration tests must seed multi-tenant data and assert no out-of-scope document leaks through.

### 6.3. Reranking and context assembly

| Suggested key | Example | Diagnostic value |
|---|---|---|
| `app.rag.reranker.name` | `cross_encoder` | Reranker type |
| `app.rag.reranker.version` | `rerank-v2` | Version |
| `app.rag.candidates.count` | `20` | Candidate count before reranking |
| `app.rag.selected.count` | `5` | Selected source count |
| `app.rag.context.truncated` | `true` | Context was truncated |
| `app.rag.context.token_count` | `780` | Token count per defined tokenizer/usage |
| `app.rag.context.budget` | `1200` | Configured budget |

Counts and versions are consistently helpful for regression analysis. Per-document source IDs, ranks, and scores can be high-cardinality; keep them in traces only under clear policy, or prefer the result store.

### 6.4. SQL, JDBC, R2DBC, and remote vector API access

To diagnose data access, prefer your active instrumentation's semantic conventions. Useful metadata groups:

- Database system or transport type.
- Operation such as SELECT/INSERT or HTTP method.
- Normalized collection/table if permitted by convention.
- Duration, status, error type, and retry attempt.
- Backend/cluster version or pool name if useful and bounded.

Avoid recording:

- Full SQL containing sensitive literals or bind parameters.
- URLs with query strings, API keys, or tenant tokens.
- Embedding vectors, document text, or full search requests.
- Separate metric label values per table row, document, or user.

When SQL instrumentation emits spans automatically, do not add another custom span for the same SQL statement without new meaning. A retrieval business span can wrap the data span to supply topK, filter policy, and index version context.

## 7. Attributes for model generation and streaming

Model invocations need enough information to distinguish **provider, model, operation, prompt version, usage, and operational outcome**. GenAI semantic convention keys evolve across releases; examples below are common names—verify against your active instrumentation schema.

| Attribute | Example | Notes |
|---|---|---|
| `gen_ai.operation.name` | `chat` | Chat, embeddings, or other operation |
| `gen_ai.provider.name` | `openai` | Provider |
| `gen_ai.request.model` | `model-alias` | Requested model |
| `gen_ai.response.model` | `model-revision` | Actual model if returned by provider |
| `gen_ai.usage.input_tokens` | `640` | Input usage from response |
| `gen_ai.usage.output_tokens` | `82` | Output usage from response |
| `app.ai.prompt.version` | `answer-v7` | Application prompt version |
| `app.ai.generation.turn` | `2` | Model turn in a tool loop |
| `app.ai.generation.streamed` | `true` | Whether streamed |
| `app.ai.generation.outcome` | `completed` / `timeout` | Operation outcome |

### 7.1. Separate request model and response model

The application may request an alias like `fast-model`, while the provider returns a specific revision. When the provider supplies both, record request model and response model separately. Never infer a revision from an alias or record an unconfirmed value.

### 7.2. Tool loops with multiple model calls

One answer may include:

```text
app.ai.answer
  ├── app.ai.model.generate  turn=1, result=tool_request
  ├── app.ai.tool.execute   tool=getOrderStatus
  └── app.ai.model.generate  turn=2, result=completed
```

Each model turn is a separate invocation with its own usage. Total application tokens/cost must sum unique invocations; never re-add tokens on parent spans that merely aggregate the same data.

### 7.3. Streaming and latency

For streaming, distinguish:

- **Request duration:** from model request start until the stream finishes or cancels.
- **Time to first token (TTFT):** from request start until the first token arrives.
- **Inter-token latency:** gaps between tokens/chunks, typically aggregated into histograms rather than per-token spans.
- **Cancellation:** client disconnects or pipeline cancels before completion.

Do not treat `gen_ai.usage.output_tokens` as final token usage if the stream was cancelled and the provider returned no usage. When usage is missing, record unknown/estimated status instead of 0.

## 8. Attributes for tool calling

Tool spans must indicate **which tool was dispatched, whether it was permitted, whether the callback completed, and which layer failed**. Tool names usually form a small bounded set when pre-registered; still enforce an allowlist and keep arguments out of names.

| Suggested key | Example | Diagnostic value |
|---|---|---|
| `app.ai.tool.name` | `getOrderStatus` | Invoked tool |
| `app.ai.tool.schema.version` | `order-tool-v3` | Schema version |
| `app.ai.tool.dispatch.outcome` | `accepted` / `denied` | Dispatch result |
| `app.ai.tool.execution.outcome` | `success` / `error` | Callback result |
| `app.ai.tool.retry.count` | `1` | Retry count |
| `app.ai.tool.idempotency` | `supported` | Idempotency support |

### 8.1. Distinguish dispatch from execution

- **Dispatch:** model proposes a tool; application validates name, schema, policy, and permissions.
- **Execution:** callback actually runs and may call HTTP/databases.
- **Result handling:** normalizes output and feeds it back to the model.

If policy blocks a tool, record a `tool_policy_denied` event on the dispatch span; do not emit a fake execution span as if the callback ran. When the callback calls an external service, outbound HTTP/DB client spans become children of the tool execution span when context propagation works.

### 8.2. Do not put tool arguments into attributes by default

Arguments can contain order IDs, emails, account IDs, or secrets. Instead of recording:

```text
app.ai.tool.order_id = DH-001
app.ai.tool.customer_email = user@example.com
```

record normalized metadata:

```text
app.ai.tool.name = getOrderStatus
app.ai.tool.arguments.valid = true
app.ai.tool.arguments.schema_version = order-tool-v3
```

If you need to compare expected vs. actual arguments in tool evaluation, store redacted payloads in a separate artifact with explicit access controls and retention.

## 9. Attributes for evaluation and judges

For evaluation, distinguish **execution status** from **quality verdict**. Spans show how the grading operation ran; result records show whether the answer met the rubric.

| Suggested key | Example | Where used |
|---|---|---|
| `app.ai.evaluation.run_id` | Opaque run ID | Trace/result store; not a metric label |
| `app.ai.evaluation.case_id` | `rag-017` | High-cardinality trace/result store |
| `app.ai.evaluation.variant` | `prompt-B` | Bounded attribute per experiment |
| `app.ai.dataset.version` | `policy-eval-v3` | Trace/result manifest |
| `app.ai.rubric.version` | `groundedness-v2` | Trace/result manifest |
| `app.ai.evaluation.execution_status` | `completed` / `error` | Evaluator run state |
| `app.ai.evaluation.verdict` | `PASS` / `FAIL` | Quality verdict if permitted on trace; source of truth is result store |
| `app.ai.evaluation.valid` | `true` / `false` | Whether a valid verdict exists |
| `app.ai.evaluation.score` | `0.82` | Only when scale/rubric is explicitly defined |

### 9.1. PASS/FAIL does not replace ERROR/INVALID

A result contract should separate:

| Execution status | Verdict | Meaning |
|---|---|---|
| `COMPLETED` | `PASS` | Graded and passing |
| `COMPLETED` | `FAIL` | Graded and failing |
| `INVALID` | No verdict | Non-conforming output or missing data |
| `ERROR` | No verdict | Timeout, rate limit, or system error |

Never record `judge.execution_status=PASS` to mean a good answer; use `execution_status=COMPLETED` and `verdict=PASS` when the evaluator produced a valid grade. If the judge errors out, never turn the error into a content FAIL or default PASS.

### 9.2. Linking cases to traces

Each evaluation record should store:

- `runId`, `caseId`, `variant`, `datasetVersion`, `rubricVersion`.
- `promptVersion`, `modelVersion`, `pipelineVersion`, `indexVersion`.
- `answerTraceId` and, if needed, `answerSpanId`.
- `judgeTraceId` and, if needed, `judgeSpanId`.
- Protected source IDs/hashes, tool expectations, and actual outcomes.
- Relevance, groundedness, fact checking, tool accuracy, and execution status.
- Tokens, latency, and estimated cost per application/judge component.

These IDs support lookup and replay; store them in a schema-versioned result store. Span links can connect traces in the backend, yet **do not replace business correlation**.

## 10. Errors, outcomes, and events: record what aids diagnosis

Span names say which operation ran; attributes describe configuration and outcome; statuses indicate operational failure. Never reuse one generic `status` field for HTTP, tools, judges, and answer quality, because those are distinct concepts.

### 10.1. Classifying outcomes

| Operation | Suggested outcome | Span status |
|---|---|---|
| Vector search has hits | `hit` | Not an error |
| Vector search returns no documents | `empty` | Not an error if query completed normally |
| Vector search times out | `timeout` | ERROR |
| Tool blocked by policy | `denied` | Usually a business/policy decision, not necessarily an exception |
| Tool callback throws | `error` | ERROR |
| Model returns normal answer | `completed` | Not an error |
| Answer FAILS fact checking | `completed` on generation span; FAIL verdict in evaluation record | Never mark generation span ERROR |
| Judge times out | `error` | ERROR on judge operation |
| Judge returns non-conforming JSON | `invalid_output` | May be validation operation error; INVALID verdict |

OpenTelemetry span status defaults to **Unset**, alongside OK and ERROR. Many instrumentations only set ERROR on exceptions or convention-defined failure conditions; you do not need to force every span to OK. In particular, HTTP 4xx/5xx follow semantic conventions per client/server role; do not write a blanket rule marking every 4xx as ERROR on every span.

### 10.2. Error types should be stable and low-cardinality

Prefer:

- `timeout`
- `rate_limited`
- `connection_refused`
- `invalid_response`
- `schema_validation`
- `permission_denied`
- `dependency_unavailable`

Avoid putting exception messages into attributes or span names. Messages can contain raw SQL, URLs, prompt fragments, user input, or secrets. If stack traces are needed, use the tracing backend's exception-recording mechanism configured with redaction and retention.

### 10.3. Events for point-in-time milestones

A retrieval span might record events:

```text
app.rag.retrieve
  event: cache_miss
  event: semantic_search_started
  event: fallback_selected
  event: context_truncated
  outcome: success
```

Events should carry timestamps and concise attributes. If semantic search has remote I/O and meaningful duration, emit a child span for search rather than an event alone. If a cache miss is instantaneous, an event or attribute suffices.

### 10.4. Retries and fallbacks

Record:

- Attempt number in a child span or event.
- Categorized retry reason, never raw exception messages.
- Backoff duration, or a separate span if waiting is significant.
- Selected fallback strategy.
- Final outcome after retries.

Do not collapse all retries into one span and lose actual request counts. Conversely, do not emit spans for trivial internal loops lacking diagnostic value. Conventions must match your retry policy and how the SDK performs retries.

## 11. Setting attributes by timing and query purpose

Not every attribute is known when a span starts. Some metadata comes from the request/config; other values only exist after the operation completes.

### 11.1. Metadata known at start

Set immediately upon creating the span:

- Feature/operation/mode.
- Selected prompt, pipeline, index, model, and rubric versions.
- Provider and backend type.
- Sampling/streaming mode if known.
- Assigned experiment variant.

This helps when samplers or exporters inspect metadata before the span ends.

### 11.2. Metadata known only after completion

Examples:

- Hit count and selected document count.
- Final HTTP status or tool outcome.
- Actual token usage.
- Final retry count.
- Citation validation outcome.

Record via appropriate observation/span APIs, events, or separate metrics. Verify that your API/instrumentation supports post-start updates and that the backend exports final values. If an attribute is needed for **head sampling**, it must exist before the sampler decides; values learned afterward cannot retroactively change a head sampling decision.

### 11.3. Do not repeat identical data at every layer

A request can carry `promptVersion` on the model span, pipeline version on the RAG span, and rubric version on the judge span. Repeating every version across all spans is unnecessary. Place:

- Attributes on the span owning that operation.
- Resource attributes for deployment/service metadata.
- Business manifest/result records for the complete version tuple of a case.
- Metric labels only for bounded dashboard dimensions.

## 12. Java example: Observation with low/high cardinality

The example below uses Micrometer Observation in a service calling Spring AI `ChatClient`. Span names and `app.ai.*` keys are application conventions; inner model/provider spans depend on active instrumentation and your Spring AI version.

```java
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.stereotype.Service;

@Service
final class ObservedAnswerService {
    private final ObservationRegistry observations;
    private final ChatClient chatClient;

    ObservedAnswerService(
            ObservationRegistry observations,
            ChatClient.Builder chatClientBuilder) {
        this.observations = observations;
        this.chatClient = chatClientBuilder.build();
    }

    String answer(
            String question,
            String promptVersion,
            String opaqueCaseId) {

        Observation observation = Observation.createNotStarted(
                        "app.ai.answer", observations)
                .lowCardinalityKeyValue(
                        "app.ai.feature", "policy_assistant")
                .lowCardinalityKeyValue(
                        "app.ai.mode", "rag")
                .lowCardinalityKeyValue(
                        "app.ai.operation", "answer")
                .highCardinalityKeyValue(
                        "app.ai.prompt.version", promptVersion);

        // Only add opaque case ID if trace policy permits.
        if (opaqueCaseId != null && !opaqueCaseId.isBlank()) {
            observation.highCardinalityKeyValue(
                    "app.ai.evaluation.case_id", opaqueCaseId);
        }

        return observation.observe(() -> chatClient.prompt()
                .user(question)
                .call()
                .content());
    }
}
```

In Micrometer, low-cardinality key-values can feed both metrics and traces; high-cardinality key-values go to trace details. `promptVersion` is marked high-cardinality here to avoid creating new metric series on every prompt release. If your system has a small, controlled set of variants (e.g., A/B), you can use a dedicated variant attribute/metric dimension per policy.

`opaqueCaseId` is not a raw user ID. If an ID can be linked to personal data, pseudonymize it or omit it from traces; store mappings in an access-controlled result store. This snippet demonstrates tagging, not tenant filtering, redaction, or evaluation persistence.

### 12.1. Example span for retrieval

```java
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;
import java.util.List;
import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;

final class ObservedPolicyRetriever {
    private final ObservationRegistry observations;
    private final VectorStore vectorStore;

    ObservedPolicyRetriever(
            ObservationRegistry observations,
            VectorStore vectorStore) {
        this.observations = observations;
        this.vectorStore = vectorStore;
    }

    List<Document> retrieve(String query, int topK) {
        Observation observation = Observation.createNotStarted(
                        "app.rag.vector.search", observations)
                .lowCardinalityKeyValue(
                        "app.rag.store.type", "configured-vector-store")
                .lowCardinalityKeyValue(
                        "app.rag.search.strategy", "semantic")
                .lowCardinalityKeyValue(
                        "app.rag.search.top_k", Integer.toString(topK));

        return observation.observe(() -> {
            SearchRequest request = SearchRequest.builder()
                    .query(query)
                    .topK(topK)
                    .build();
            return vectorStore.similaritySearch(request);
        });
    }
}
```

This illustrates a common Spring AI 1.x API; verify builders/imports against your pinned dependency version. This pattern adds no tenant filter; production must pass filters from a trusted identity and test backend enforcement. `VectorStore` may invoke an embedding model itself, so do not add a second embedding span or request if the code performs none.

### 12.2. Counting hits/misses with a bounded-cardinality metric

To dashboard retrieval hit/miss counts, use a `Counter` or suitable metric with a small outcome label:

```java
import io.micrometer.core.instrument.MeterRegistry;
import java.util.List;
import org.springframework.ai.document.Document;

final class RetrievalOutcomeMetrics {
    private final MeterRegistry meters;

    RetrievalOutcomeMetrics(MeterRegistry meters) {
        this.meters = meters;
    }

    void record(List<Document> documents) {
        String outcome = documents.isEmpty() ? "empty" : "hit";
        meters.counter(
                "app.rag.retrieval.requests",
                "outcome", outcome,
                "feature", "policy_assistant")
                .increment();
    }
}
```

Never add `caseId`, `traceId`, `documentId`, or raw queries as Counter tags. To inspect a specific search, open its trace or result record.

## 13. Rules for consistent keys and values

Span names and attribute keys form a **data contract** across code, dashboards, alerts, trace queries, and analytics pipelines. If each team invents different names for the same concept, telemetry cannot be aggregated cleanly.

### 13.1. Use clear namespaces

A simple rule:

- Standard HTTP/DB/GenAI keys: follow current OpenTelemetry/instrumentation semantic conventions.
- Application-specific keys: prefix with `app.ai.`, `app.rag.`, or an agreed organization namespace.
- Never overload standard keys with different meanings.
- Never use the same key for two different data types across services.

Examples:

| Concept | Standardize on | Avoid |
|---|---|---|
| Prompt version | `app.ai.prompt.version` | `prompt`, `promptVer`, `prompt_version` varying by service |
| Pipeline version | `app.ai.pipeline.version` | Ambiguous `pipeline` |
| Model provider | Matching semantic convention or one unified custom key | `vendor` in service A, `llm` in service B |
| Retrieval topK | `app.rag.search.top_k` | Unscoped `k`, `limit` |
| Judge verdict | `app.ai.evaluation.verdict` | Folding into `status` |
| Error type | `error.type` per matching convention | Raw exception message |

### 13.2. Values must be normalized

Pick meaningful, consistent value sets:

```text
outcome = success | empty | error | denied | timeout
mode = direct | rag | tool_assisted
strategy = semantic | keyword | hybrid
cache = hit | miss | bypass | error
verdict = PASS | FAIL | INVALID | ERROR
```

Do not let one service log `success`, another `ok`, and another `done` for the same state. If states differ semantically, use separate keys rather than forcing them into one enum.

### 13.3. Keep versions out of span names

Avoid:

```text
app.ai.answer.prompt-v7
app.ai.answer.prompt-v8
app.ai.answer.model-x
```

Prefer:

```text
span.name = app.ai.answer
attributes:
  app.ai.prompt.version = prompt-v7
  gen_ai.request.model = model-x
```

This lets you query the same operation across versions while comparing latency and error rates by metadata. For metrics, include version labels only when the value set is bounded with matching retention and cardinality budgets.

### 13.4. Use proper data types for values

Prefer:

- Booleans for feature/state flags.
- Integers for counts, attempt numbers, and token counts.
- Numbers for scores/durations when specified by convention.
- Strings for enums, versions, and providers.
- Never serialize large JSON objects into a single string attribute.

For instance, `app.rag.search.top_k` should be an integer if the API supports numeric types; `app.rag.search.filter_applied` should be a boolean; `app.ai.prompt.version` is a string. Consistent typing enables accurate queries and dashboards.

## 14. Reference attribute dictionary for a Spring AI pipeline

The table below is a **proposed attribute dictionary** for a team to agree upon before implementation. Not every span needs every key; record each field only on the operation that owns it.

| Span | Key | Type | Suggested card. | Purpose |
|---|---|---|---|---|
| `app.ai.answer` | `app.ai.feature` | string | Low | Feature grouping |
| `app.ai.answer` | `app.ai.mode` | string | Low | direct/rag/tool_assisted |
| `app.ai.answer` | `app.ai.pipeline.version` | string | Per policy | Compare pipeline versions |
| `app.rag.retrieve` | `app.rag.search.strategy` | string | Low | semantic/keyword/hybrid |
| `app.rag.retrieve` | `app.rag.search.top_k` | integer | Usually low | Configured topK |
| `app.rag.retrieve` | `app.rag.search.hit_count` | integer | Trace/metric | Hit count |
| `app.rag.retrieve` | `app.rag.index.version` | string | Per policy | Index version |
| `app.rag.context.build` | `app.rag.context.truncated` | boolean | Low | Context truncated |
| `app.ai.model.generate` | `gen_ai.provider.name` | string | Low | Provider |
| `app.ai.model.generate` | `gen_ai.request.model` | string | Per policy | Model alias |
| `app.ai.model.generate` | `app.ai.prompt.version` | string | Trace detail | Prompt version |
| `app.ai.model.generate` | `gen_ai.usage.input_tokens` | integer | Trace/metric | Input usage |
| `app.ai.model.generate` | `gen_ai.usage.output_tokens` | integer | Trace/metric | Output usage |
| `app.ai.tool.execute` | `app.ai.tool.name` | string | Low if allowlisted | Tool name |
| `app.ai.tool.execute` | `app.ai.tool.execution.outcome` | string | Low | Callback outcome |
| `app.ai.evaluation.case` | `app.ai.evaluation.case_id` | string | High | Look up specific case |
| `app.ai.evaluation.case` | `app.ai.rubric.version` | string | Trace detail | Rubric version |
| `app.ai.evaluation.case` | `app.ai.evaluation.verdict` | string | Low if dashboard needs | PASS/FAIL/INVALID/ERROR |

Cardinalities in this table are only suggestions; actual cardinality, sensitivity, and backend query capabilities determine what should be exported. With Micrometer, use low/high cardinality APIs appropriately. With direct OpenTelemetry, evaluate metric series count, trace volume, and privacy.

## 15. Testing naming and attributes

Conventions only hold value when tested. Use fake models/retrievers and a test Observation handler or in-memory span exporter to verify **span names, key names, value types, and prohibited data**.

### 15.1. Naming contract tests

A test should verify:

1. Span names are stable operations like `app.ai.answer` without case IDs.
2. Custom keys reside in a consistent namespace.
3. Prompt/model/index/rubric versions appear on the right operations.
4. Metric dimensions contain no trace/case/document/user IDs.
5. No raw prompts, answers, SQL bindings, or sensitive tool arguments appear in exported attributes/events.
6. HTTP/DB spans follow their instrumentation's semantic conventions without creating non-standard duplicates.

### 15.2. Example assertion with an Observation handler

```java
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationHandler;
import io.micrometer.observation.ObservationRegistry;
import java.util.ArrayList;
import java.util.List;

final class RecordingObservationHandler
        implements ObservationHandler<Observation.Context> {
    final List<String> names = new ArrayList<>();

    @Override
    public boolean supportsContext(Observation.Context context) {
        return true;
    }

    @Override
    public void onStart(Observation.Context context) {
        names.add(context.getName());
    }
}

final class ObservationTestFixture {
    static ObservationRegistry registryWith(
            RecordingObservationHandler handler) {
        ObservationRegistry registry = ObservationRegistry.create();
        registry.observationConfig().observationHandler(handler);
        return registry;
    }
}
```

This fixture records observation names on start. To inspect attributes, the handler can snapshot key-values from `Observation.Context` inside callbacks using accessor APIs matching your project's Micrometer version. Avoid writing tests coupled to internal implementation details not guaranteed by public APIs.

### 15.3. Testing span attributes with an exporter

With an OpenTelemetry in-memory exporter, check exported spans:

```text
assert span.name == "app.ai.answer"
assert span.attributes["app.ai.feature"] == "policy_assistant"
assert span.attributes["app.ai.prompt.version"] == "answer-v7"
assert span.attributes does not contain "raw.question"
assert span.attributes does not contain "user.email"
assert span.name does not contain caseId
```

This is assertion pseudocode, not a specific exporter API. When running through the Micrometer Tracing bridge, collect spans from the exact SDK/bridge used by your application so tests inspect what will actually be exported.

### 15.4. Verifying low/high cardinality

An integration test can send 100 requests with 100 distinct case IDs:

- Trace spans may include opaque case IDs per policy.
- Metric series do not grow by 100 case ID label values.
- Metric dimensions remain limited to bounded feature, operation, outcome, and variant keys.
- Total metric series stay within the configured cardinality budget.

Do not hardcode one universal series limit across backends; set budgets per your active metrics system.

## 16. Investigating a regression using span names and attributes

Suppose prompts A and B run on dataset version `policy-eval-v3`. B shows lower fact checking, higher latency, and higher cost. Well-named spans and attributes help pinpoint why:

| Observation | Attribute/span to inspect | Hypothesis to check |
|---|---|---|
| Retrieval is slower | `app.rag.search.top_k`, `app.rag.index.version`, DB span duration | Changed topK, filter, index, or query plan |
| Stale sources appear | `index.version`, filter policy version, source IDs in result store | Stale index or wrong validity filter |
| Context grew larger | `context.token_count`, `context.truncated` | Reranker kept more chunks or chunk size changed |
| Model latency increased | `gen_ai.request.model`, prompt version, input tokens | Different model or longer prompt/context |
| Tool calls increased | `app.ai.tool.name`, generation turn, dispatch outcome | Prompt/model changed tool selection behavior |
| Judge ERROR rose | Judge provider/model, `error.type`, retry count | Rate limits, timeouts, or schema drift |
| Fact checking dropped | Rubric version, selected source IDs, answer trace | Source/answer changed or judge/rubric changed |
| Cost increased | Usage per model invocation/component | More turns, larger context, or costlier model |

### 16.1. Example comparing two traces

```text
Variant A
  app.rag.vector.search
    top_k=5, hit_count=5, index=v2
  app.rag.context.build
    token_count=480, truncated=false
  app.ai.model.generate
    model=fast-alias, input_tokens=620

Variant B
  app.rag.vector.search
    top_k=12, hit_count=12, index=v3
  app.rag.context.build
    token_count=1180, truncated=true
  app.ai.model.generate
    model=fast-alias, input_tokens=1320
```

Values are purely illustrative. Trace B shows retrieval and context configuration differed from A, though not yet enough to prove why factuality dropped. Inspect source IDs, document validity, prompt versions, and golden facts. **Stable span names enable comparison; attributes explain the differences.**

### 16.2. Do not infer quality from a single attribute

- High `hit_count` does not mean high retrieval relevance.
- Low `context.token_count` does not mean good context.
- `model.status=success` does not mean the answer is grounded.
- `tool.execution.outcome=success` does not mean tool arguments were right.
- `judge.verdict=PASS` only holds meaning if judge output is valid, the right rubric/version ran, and evaluation cases have verified facts.

Use traces to find causes, and result stores/datasets to verify outcomes.

## 17. Security, redaction, and retention

Span names and attributes are telemetry exported to centralized collectors/backends queried by many teams. A field helpful during debugging still poses risk if it exposes personal data or secrets.

### 17.1. Data that should never be recorded directly

- API keys, bearer tokens, cookies, authorization headers.
- Emails, phone numbers, addresses, or identifiable user IDs.
- Raw prompts, answers, conversation histories, or retrieved document text.
- SQL with sensitive literals or bind parameters.
- Tool arguments containing account/order IDs or customer data.
- Embedding vectors and full request/response payloads.

If content is needed for replay/evaluation, store it in an **artifact/result store** with proper RBAC, encryption, redaction, and separate retention. Traces only hold artifact IDs/hashes when permitted by policy; never turn your trace backend into an uncontrolled prompt warehouse.

### 17.2. Redaction before export

Redaction should occur before telemetry leaves the process/trust boundary. Never merely hide a field in the UI while still exporting raw data to collectors. Build an **attribute allowlist** rather than a denylist of a few known keys, as new SDKs or dependencies can introduce unexpected fields.

### 17.3. Purpose-driven retention

| Data | Retention considerations |
|---|---|
| Aggregated metrics | Per trend/SLO needs and cost policy |
| Normal operational traces | Shorter or sampled |
| Error/critical traces | Retained longer per policy |
| Evaluation results/manifests | Per audit/reproducibility requirements |
| Raw prompt/document artifacts | Shortest viable retention, strict access control |

A trace may outlive an answer artifact or vice versa. Design synchronized correlation IDs and retention so metadata never points silently to deleted artifacts without an explanatory status.

## 18. Hands-on exercise: standardizing span taxonomy for a Spring AI app

**Context:** A policy chatbot uses an HTTP API, Spring AI `ChatClient`, RAG via PGvector, a sandbox order-lookup tool, and an evaluation worker grading relevance, groundedness, and fact checking. The team wants to compare prompt A/B and model revisions.

### Part A — Build the naming convention

1. List real operations: answer, query rewrite, embedding, vector search, rerank, context build, model generation, tool dispatch/execution, judge.
2. Assign stable operation-based span names under `app.ai.` and `app.rag.`.
3. Identify HTTP/JDBC/HTTP-client spans emitted by frameworks and avoid duplicating them.
4. Author an attribute dictionary: key, type, owner span, cardinality, privacy classification, and example values.
5. Align with appropriate HTTP, database, GenAI, and messaging semantic conventions.

### Part B — Instrument and verify

1. Use `ObservationRegistry` to emit `app.ai.answer` with feature/mode/operation tags.
2. Use high-cardinality trace details for opaque case IDs or prompt versions when permitted by policy.
3. Add retrieval/tool/evaluation spans at accurate code boundaries.
4. Enable the tracing bridge/exporter and inspect real traces in the backend.
5. Use fake models/retrievers and a test handler to verify names, attributes, and lifecycles.

### Part C — Measure cardinality and security

1. Run 100 distinct cases; verify metric series do not grow with case IDs.
2. Inject fake emails/API keys into questions and tool arguments; verify they never appear in exported spans.
3. Verify raw SQL and query strings never leak into span names/attributes.
4. Verify version labels stay bounded with clear ownership for updates.
5. Verify the result store still keeps required provenance when trace sampling drops.

### Part D — Investigate regressions

1. Run prompt A/B on the same dataset, rubric, corpus/index, and evaluation harness.
2. Open traces to compare retrieval strategy/topK/hit count, context token count, model/provider, tool calls, and latency.
3. Cross-check source IDs/hashes against verified facts to diagnose fact-checking FAILS.
4. Separate judge ERROR/INVALID from valid FAIL verdicts.
5. Aggregate p95 latency, tokens/cost per application/judge component, and quality valid coverage.

### Self-check questions

**1. Why should we keep case IDs out of span names?**  
Because span names become high-cardinality, breaking operation grouping and stable dashboards. Use fixed operation names and place opaque case IDs only in traces/result stores when permitted by policy.

**2. Can prompt version be a low-cardinality metric label?**  
Yes if the version set is bounded with an explicit cardinality budget; if versions grow continuously, keep them in traces/result manifests or use a controlled metric dimension.

**3. Should a vector search returning 0 hits mark the span ERROR?**  
Not necessarily. If the query completed normally, the outcome can be `empty`; only timeouts/exceptions/operational errors warrant ERROR. Retrieval quality is graded separately.

**4. A model span has status OK while fact checking FAILS. Is that a contradiction?**  
No. Span status reflects technical completion; fact checking is a content verdict from the evaluator.

**5. Why separate request model from response model?**  
An application may request an alias while the provider serves a specific revision. Recording both reveals the requested config alongside the actual served model if the provider reports it.

**6. Should we log full SQL to find slow queries?**  
Not by default. Use normalized operations/tables, duration, status, and policy-governed query plans/artifacts; raw SQL/bind values can expose sensitive data.

## 19. Common pitfalls

| Pitfall | Consequence | Fix |
|---|---|---|
| Generic span names like `process`/`call` | Cannot tell which operation ran | Name spans after operations |
| Embedding case IDs in span names | High cardinality, hard to group | Stable names; IDs in trace details/result store |
| Embedding prompt versions in span names | Splits one operation into many names | Use a version attribute |
| Duplicating HTTP/DB/model instrumentation spans | Double counting and cluttered trees | Inspect built-in spans first |
| Inconsistent custom keys across services | Fragmented dashboards and queries | Shared attribute dictionary |
| Using raw exception messages as error types | Data exposure, unbounded cardinality | Categorized error types |
| Logging raw prompts/tool args/SQL bindings | Sensitive data leaks | Allowlists, redaction, artifact store |
| Using case ID/trace ID as metric labels | Time-series explosion | Low-cardinality labels only |
| Marking unbounded versions low-cardinality | Cardinality creeps up over time | Bound version dimensions |
| Mixing execution status and quality verdict | Misinterpreted PASS/FAIL | Separate COMPLETED/ERROR/INVALID from PASS/FAIL |
| Treating empty retrieval as a DB error | Miscounted operational errors | Distinct `empty` outcome |
| Treating model success as groundedness PASS | Missed hallucinations | Rubric/verified-fact evaluation |
| Copying all metadata onto every span | Bloated, redundant traces | Attach metadata to owning spans |
| Turning instant events into separate spans | Too many spans | Use events when duration is negligible |
| Emitting a span per streaming token | High overhead and volume | TTFT/histograms/chunk summaries |
| Never testing attribute schemas | Key/value drift across releases | Contract tests and versioned dictionary |

## 20. Key takeaways

- **Span names describe operations**, staying stable and free of per-request data.
- **Attributes explain which configuration ran an operation**: feature, provider, model, prompt, pipeline, index, rubric, and outcome.
- **Resource attributes** identify services/deployments; **span attributes** describe operations; **events** mark point-in-time milestones; **metrics** aggregate.
- **Low-cardinality values** can serve as metric dimensions; high-cardinality details belong only in policy-governed traces. Cardinality and privacy are distinct evaluations.
- **Semantic conventions** for HTTP, DB, messaging, and GenAI keep schemas consistent across services; verify active convention/instrumentation versions.
- **RAG attributes** should capture strategy, topK, hit count, filter policy version, index version, reranker, and context truncation; detailed source IDs belong in result stores or protected traces.
- **Model attributes** must distinguish provider, request model, response model, prompt version, per-model turn, and usage.
- **Tool attributes** should capture tool name, schema version, and dispatch/execution outcomes; never log raw arguments by default.
- **Evaluation** must separate execution status (`COMPLETED`/`ERROR`/`INVALID`) from quality verdict (`PASS`/`FAIL`) and retain provenance by run/case/version.
- **An OK span status does not mean a correct answer**; relevance, groundedness, fact checking, and tool accuracy require dedicated evaluators and golden data.
- **Names and attributes are a telemetry contract**: maintain a dictionary, allowlist, exporter tests, cardinality budgets, redaction, and retention.

Assigning diagnostic span names and attributes turns Spring AI traces into queryable data comparable across releases. With stable operation names, well-schemaed attributes, and result records linked to exact runs, cases, and rubrics, engineering teams can pinpoint bottlenecks, diagnose drops in fact checking or relevance, track tokens and cost, and evaluate prompt/model/pipeline changes with evidence rather than guessing from a single generic log.
