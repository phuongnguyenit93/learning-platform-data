# Measuring Tokens, Per-Stage Latency, and Provider Errors

In a **SPRING_AI_RAG** application, a single request may traverse multiple services before returning an answer: authentication, query rewriting, query embedding, vector search, keyword search, reranking, context assembly, and calling a chat model. Measuring only end-to-end request duration or logging only the final error makes it difficult for operations teams to identify which stage is slow, which model is consuming tokens, which provider is failing, and where cost is accruing.

Observability must connect three perspectives: **traces** show which stages a request passed through and how long each took; **metrics** show system-wide trends in tokens, latency, errors, and cost; **logs/events** provide controlled details for investigating an individual request. All signals must share correlation IDs and stage names so they can be cross-referenced.

This lesson explains how to design RAG pipeline telemetry using Spring AI, Micrometer Observation, metrics, and tracing. It covers per-model-call token usage, per-stage latency, provider error taxonomy, retries and circuit breakers, cost estimation, dashboards, alerts, and telemetry data protection. The goal is to locate bottlenecks and error root causes using data while controlling cost without exposing prompts or documents.

## 1. Which Questions Should Observability Answer?

A RAG system can respond slowly for many reasons: query embedding hits rate limits, the vector store is slow, the reranker receives too many candidates, the context assembler processes too many tokens, or the chat model has high time to first token. The same user-facing symptom can originate from different stages.

Observability should help answer:

- Which requests are slow, and at which stage?
- How are p50, p95, and p99 latencies changing for each stage?
- How many tokens are sent and received in each model call?
- Are tokens coming from query rewriting, embedding, reranking, or answer generation?
- What is the estimated cost by request, model, provider, and query type?
- Is the provider returning 429s, timeouts, 5xx errors, quota errors, or configuration errors?
- Are retries helping recovery or adding latency and cost?
- Are empty retrieval rates, insufficient-evidence contexts, or answer abstentions rising?
- Does a request invoke fallback providers or models multiple times?
- Are any tenants, models, or document categories generating abnormal consumption?

Metrics are suited for tracking trends and alerting; traces reveal stage ordering and parent-child relationships; logs capture reason codes, provider request IDs, and redacted diagnostic details.

## 2. Drawing Boundaries for Stages to Measure

Before adding instrumentation, standardize stage names and start/end boundaries. A typical RAG trace may include:

1. HTTP/API request and principal authentication.
2. Query normalization or conversation resolution.
3. Query rewriting and query expansion.
4. Query embedding.
5. Vector retrieval.
6. Keyword or hybrid retrieval.
7. Merge, deduplication, and metadata validation.
8. Reranking.
9. Context selection, compression, and token counting.
10. Chat model call.
11. Citation validation and response assembly.
12. Cache write, audit, and response return.

Each stage should have its own span if it has significant processing duration, can fail independently, or requires diagnostics. Avoid creating spans for trivial helper functions, as overly granular traces add overhead and reduce readability.

| Stage | Start/End Boundary | Primary Measurements |
|---|---|---|
| Query rewrite | Before and after calling the rewriter | Latency, model, token usage, errors |
| Query embedding | Around the embedding call | Latency, input count/tokens if available, errors |
| Retrieval | From sending search to receiving results | Latency, `topK`, result count |
| Hybrid merge | Start of merge until candidate list is ready | Latency, candidate count, duplicate count |
| Reranking | Around the reranker | Latency, input candidate count, output count |
| Context assembly | From candidates to final evidence | Latency, estimated tokens, selected count |
| Answer generation | Around the chat model | Time to first token, total latency, input/output tokens |
| Citation validation | Around source verification | Latency, valid/invalid citation counts |
| End-to-end | Request receipt to response return | Total latency, outcome, cost estimate |

Specify clearly whether durations measure wall-clock duration, CPU time, or provider wait time. For asynchronous requests, total request latency may include queue wait, network wait, and processing time. Never sum durations of concurrent spans as if they ran sequentially.

## 3. Using Traces to Connect the Entire Request

Traces follow a request across multiple services and providers. Each root request gets a trace ID; each stage creates a span with parent-child relationships. When calling external services, propagation headers should carry trace context if the provider or gateway supports it.

An illustrative trace:

```text
rag.request
  ├─ security.authorize
  ├─ query.rewrite
  │    └─ chat.model
  ├─ query.embedding
  ├─ retrieval.vector
  ├─ retrieval.keyword
  ├─ retrieval.merge
  ├─ retrieval.rerank
  ├─ context.assemble
  ├─ answer.generate
  │    └─ chat.model
  ├─ citation.validate
  └─ response.serialize
```

Traces should reveal stage start/end times, parent spans, target services/providers, models or vector store adapters, outcomes, retry attempts, token usage, and exception types or normalized error codes.

### 3.1. Correlation ID and Trace ID

A trace ID identifies a distributed trace. A correlation ID may be a request ID generated by the application or received from a gateway to connect logs, events, and business systems. Do not confuse trace IDs with user IDs, tenant IDs, or document IDs.

If a request spawns a background ingestion job, the job can have its own trace storing a link to the parent trace or event ID. Do not keep a trace open for hours just to connect two asynchronous workflows; use trace links or correlation metadata instead.

### 3.2. Propagation Across Async and Reactive Flows

With Spring MVC, WebFlux, executors, or message consumers, context propagation must be configured properly. Never assume `ThreadLocal` automatically crosses schedulers, thread pools, or message boundaries.

Verify that traces do not break across `CompletableFuture`/custom executors, Reactor `publishOn`/`subscribeOn`, queues/message brokers, scheduled ingestion jobs, provider SDK callbacks, and retries scheduled on different threads.

If trace context is not propagated, logs must still include correlation IDs and event IDs to connect related parts.

## 4. Instrumentation with Spring AI and Micrometer

Spring AI integrates observability through Micrometer's `Observation` mechanism for operations such as `ChatClient`, `ChatModel`, `EmbeddingModel`, and `VectorStore`, depending on version and adapter. Applications can use `ObservationRegistry` along with Micrometer registries and exporters to emit metrics and traces.

General setup steps:

1. Add observability dependencies compatible with your Spring Boot/Spring AI version.
2. Configure `ObservationRegistry` and meter/tracing bridges.
3. Enable instrumentation for the Spring AI abstractions in use.
4. Add custom observations around business stages such as query rewriting, merging, context assembly, and citation validation.
5. Export metrics to a metrics system and traces to a tracing backend.
6. Verify that actual spans appear and contain no sensitive data.

Property names, dependencies, and instrumentation levels may vary by Spring AI version. Check the reference docs matching your application's version. Do not assume every vector store adapter or provider SDK emits the exact same set of observations.

### 4.1. Observations for Business Stages

Application-authored stages are not automatically measured. Wrap them with Micrometer `Observation` or `Timer`. Conceptual example:

```java
Observation observation = Observation
        .createNotStarted("rag.context.assemble", observationRegistry)
        .lowCardinalityKeyValue("stage", "context");

return observation.observe(() -> {
    return contextAssembler.assemble(candidates, tokenBudget);
});
```

This is an illustrative example. Check `Observation` creation, conventions, and `ObservationRegistry` wiring against your Micrometer version. Never place raw queries, prompts, or document text in observation key-values.

### 4.2. Consistent Metric and Span Naming

Use a stable set of names, for example:

- `rag.request.duration`
- `rag.stage.duration`
- `rag.model.tokens`
- `rag.model.calls`
- `rag.provider.errors`
- `rag.provider.retries`
- `rag.retrieval.results`
- `rag.context.tokens`
- `rag.cache.events`
- `rag.cost.estimated`

Metric names should follow your backend's naming convention. Use low-cardinality tags such as `stage`, `provider`, `model family`, `operation`, and `outcome`. Avoid tagging by request ID, user ID, document ID, prompt text, or free-form exception messages.

## 5. Measuring Tokens Per Model Call

A RAG request may call multiple models: query rewriting, query expansion, LLM-based reranking, answer generation, and sometimes citation verification. Recording only total tokens per request prevents operations teams from knowing which stage consumes the most.

For each model call, record provider and model ID, operation/stage, input/prompt tokens, output/completion tokens, total tokens if returned by the provider, cached input tokens if supported, reasoning tokens if reported separately, usage source (provider-confirmed vs. estimated), request attempt, retry count, latency, outcome, and provider request ID.

Not every provider returns all fields. When usage is missing, record status as **unavailable** or **estimated**; never fill in `0`, which misleads reports into thinking the call consumed no tokens.

### 5.1. Input and Output Tokens

Input tokens typically consist of system/developer instructions, conversation history, user question, retrieved evidence, tool outputs, and schema/format instructions. Output tokens are generated by the model and may include the answer, structured JSON, or tool calls depending on how the provider reports usage.

For RAG analysis, break down input components when the application can estimate them:

| Component | Measurement Method |
|---|---|
| System/developer prompt | Tokenizer or provider usage details if available |
| Conversation history | Tokenizer on history actually sent |
| User question | Tokenizer on sent question |
| Retrieved context | Tokenizer on post-assembly evidence |
| Tool/schema overhead | Estimate from rendered request or usage breakdown |
| Output | Provider usage upon completion |

Total actual input from the provider is the authoritative source for billable usage when published. Component breakdown is an internal measurement showing what drives prompt size; the sum of estimated components may differ from provider usage due to tokenizers, templates, and serialization.

### 5.2. Reading Usage from Spring AI ChatResponse

In Spring AI, chat results carry metadata and usage depending on version/provider. When supported, retrieve usage from `ChatResponse` metadata rather than relying solely on prompt string estimates.

Conceptual example:

```java
ChatResponse response = chatModel.call(prompt);

Usage usage = response.getMetadata().getUsage();

if (usage != null) {
    recordTokenUsage(
            "answer",
            usage.getPromptTokens(),
            usage.getCompletionTokens(),
            usage.getTotalTokens());
}
```

This is an API-oriented illustration. Packages, `Usage` type, accessor names, and token detail availability depend on the Spring AI version and model provider. Check the actual API. Some providers return total/input/output only in the final response; streaming may deliver usage only in the final chunk or require enabling a usage option.

### 5.3. Streaming and Final Usage

With streaming, do not record output tokens as 0 simply because a complete response is not yet available. Track request start time, first token/chunk arrival time, received chunk count, last chunk arrival time, final usage if emitted by the provider, and termination status: `complete`, `cancelled`, `timeout`, or `disconnected`.

If the client disconnects, the provider may still finish processing or bill depending on the API. Explicitly record client cancellation and provider status if known; never assume usage was 0.

### 5.4. Estimated Tokens vs. Confirmed Tokens

You can use a tokenizer to estimate counts before calling the model in order to bound context. After receiving the response, reconcile against provider usage.

Store two separate fields:

- `estimated_input_tokens`: pre-request estimate.
- `provider_input_tokens`: usage returned by the provider.

Measure discrepancies by model/provider to calibrate the token estimator. Never mix estimated counts and billable counts into the same series without a distinguishing tag.

## 6. Measuring Per-Stage Latency

End-to-end latency is the total time perceived by the user, yet must be broken down to pinpoint causes. For sequential stages, total time roughly equals the sum of stage durations plus overhead. For parallel stages, end-to-end time is typically dominated by the slowest branch plus merge time.

Key measurements:

- Request duration.
- Queue wait duration.
- Stage duration by operation.
- Provider round-trip duration.
- Connection/acquisition wait if exposed by the client.
- Time to first token (TTFT).
- Time between tokens or inter-token latency.
- Model generation duration.
- End-to-end response duration.
- Cancellation/timeout duration.

### 6.1. Time to First Token and Generation Duration

With streaming, TTFT is the interval from starting the model call until receiving the first token/chunk. Generation duration is the interval from the first token to the last token. These two indicators distinguish slow provider startup from slow streaming throughput.

For non-streaming APIs, measure total model call latency. Do not set TTFT equal to total latency; mark the metric not applicable.

### 6.2. Measuring Parallel Retrieval

If vector search and keyword search run concurrently, each branch needs its own span. Also record merge wait and total retrieval stage duration.

Example:

```text
retrieval.hybrid
  ├─ vector.search       82 ms
  ├─ keyword.search     145 ms
  └─ merge               12 ms

retrieval.hybrid total  158 ms
```

Total hybrid duration is not `82 + 145 + 12` when both searches run concurrently. The keyword branch takes 145 ms followed by 12 ms for merge, yielding roughly 157 ms depending on scheduling and overhead.

### 6.3. Percentiles Instead of Averages Alone

Track p50, p90, p95, and p99 by stage. Means can hide a group of very slow requests. p95 is particularly useful for SLOs because it reflects the experience of the slower tail.

Segment by query type, model, provider, tenant tier, or region where cardinality and privacy policies allow. Do not attach every dimension to a single metric if it creates millions of time series.

## 7. Measuring Retrieval and Context Assembly

Model tokens and latencies alone cannot explain RAG quality. Measure the volume and quality of evidence flowing through retrieval.

Useful metrics:

- Retrieval candidate count.
- Vector result count.
- Keyword result count.
- Duplicate count.
- Result count after metadata/ACL validation.
- Reranker input/output counts.
- Selected evidence count.
- Estimated context tokens.
- Final prompt input tokens.
- Facet coverage when benchmarks have labels.
- Empty retrieval rate.
- Citation validation failure count.

Never log document text to collect these metrics. You can record protected internal IDs, counts, ranks, and reason codes.

### 7.1. Distinguishing Retrieval Empty from Context Empty

- **Retrieval empty:** vector/keyword retriever returns no candidates.
- **Authorized empty:** candidates exist, but none are permitted.
- **Reranker empty:** candidates are filtered out during reranking.
- **Context empty:** context assembler retains no segments.
- **Answer abstention:** the model receives the request but determines evidence is insufficient.

These cases have different causes and remedies. A dashboard showing only `no_context` cannot separate ACL filters from `topK`, rerankers, or token budgets.

### 7.2. Measuring Context Utilization

Compare selected evidence tokens against the budget:

`context_utilization = selected_evidence_tokens / evidence_token_budget`

Too low a ratio may indicate sparse retrieval or overly tight filters. A ratio constantly near 100% may indicate the budget is being filled with redundant content. Treat this as an investigation signal, not a number to maximize blindly.

## 8. Classifying Provider Errors

Not every error should be retried. Normalize provider SDK errors into internal categories while retaining status codes and provider request IDs when permitted.

| Error Category | Examples | Usually Appropriate Behavior |
|---|---|---|
| Authentication | Wrong API key, expired token | Do not retry blindly; fix credentials |
| Authorization | Project/model not permitted | Do not retry; check permissions |
| Invalid request | Malformed payload, unsupported parameter | Do not retry identical request |
| Context/token limit | Prompt too long, invalid output limit | Trim input or adjust configuration |
| Rate limit | HTTP 429, concurrency quota | Back off, honor `Retry-After` |
| Quota/billing | Quota exhausted or billing locked | Stop retrying; alert operations |
| Timeout | Provider failed to respond in time | Bounded retry if operation is safe |
| Network/transient | Connection reset, transient DNS | Retry with backoff and jitter |
| Provider 5xx | Server or gateway error | Bounded retry; consider circuit breaker |
| Model unavailable | Model/deployment unavailable | Fall back if compatible and permitted |
| Content/policy refusal | Provider rejected content | Do not retry to evade policy |
| Response invalid | Schema-invalid JSON, missing usage, or truncated stream | Bounded repair or mark as error |

### 8.1. Keeping Both Original and Normalized Errors

Logs should contain provider, model/deployment, operation, `normalized_error_code`, HTTP status or SDK error category, retryable flag, attempt number, provider request ID, and timeout phase if identifiable.

Do not log only the raw exception message, because it may contain URLs, request bodies, or sensitive data. Error messages can also change across SDK versions.

### 8.2. Distinguishing Provider Errors from Application Errors

For example:

- Failure serializing a request before sending is an application/client error.
- HTTP 400 from the provider is a provider rejection of the payload.
- Timeout waiting for a connection pool is client resource exhaustion.
- Timeout after sending the request is provider/network uncertainty.
- JSON parse failure after HTTP 200 is an output contract failure.

Accurate classification prevents retrying non-recoverable failures.

## 9. Controlled Retries

Retries improve resilience against transient errors, yet also increase latency, token usage, and cost. Each operation needs its own retry policy.

Principles:

- Retry only errors likely to be transient.
- Use exponential backoff with jitter.
- Honor `Retry-After` if returned by the provider.
- Cap attempt counts and total retry duration.
- Enforce per-attempt timeouts and an overall request deadline.
- Never retry unboundedly.
- Record each attempt, delay, and outcome.
- Avoid retrying across multiple layers simultaneously, which causes retry amplification.

### 9.1. Backoff Example

An illustrative policy:

```text
delay(attempt) =
  min(max_delay, base_delay * 2^(attempt - 1))
  + random_jitter
```

Base delay, max delay, and max attempts must align with SLOs, provider guidance, and the request deadline. For 429s, prioritize valid `Retry-After` headers. When the request deadline is nearly exhausted, retrying may no longer be worthwhile.

### 9.2. Idempotency and Retries

Query embeddings are typically safe to retry from a business standpoint, though they still consume resources. Ingestion upserts require stable IDs so retries do not create duplicate vectors. For provider operations with side effects or job-based billing, use an idempotency key if supported by the API.

Retrying chat generation can produce a different answer and incur extra tokens. Never automatically retry when a response has completed and the client disconnected before receiving it; determine how far the provider processed the request.

### 9.3. Avoiding Retry Amplification

If the gateway, service, SDK, and message consumer each retry three times, one failure can generate far more requests than intended. Designate one primary retry owner per dependency, propagate deadlines, and record total attempts end-to-end.

## 10. Circuit Breakers, Timeouts, and Fallbacks

Circuit breakers stop the application from repeatedly calling a consistently failing dependency. When error or timeout rates cross a threshold, the circuit opens for a cooldown window and then enters half-open to test recovery.

Configure separate circuits per dependency: chat model provider, embedding provider, reranker, vector store, keyword search, and policy/metadata service. Do not share a single circuit across all providers if only one dependency is failing.

### 10.1. Per-Stage Timeouts

Set timeouts for connections, responses, and overall requests. The overall deadline must leave room for downstream stages. For instance, if reranking and generation still remain after retrieval, do not let retrieval consume the entire deadline.

Base timeouts on latency percentiles and SLOs rather than arbitrary numbers. Record the timeout stage and elapsed time to distinguish provider failures from application deadline expirations.

### 10.2. Fallback Models and Providers

Fallbacks help maintain availability when the primary provider fails, provided you verify that the fallback model supports the language and structured output, has an adequate context window, fits cost and latency differences, complies with data policies for sending content to that provider, and has been evaluated for citation and grounding behavior.

Never use a different embedding model to embed queries against an index built by an older model. Switching embedding providers requires a compatible index or a dedicated migration pipeline.

Record the fallback provider/model and reason. Dashboards must distinguish requests served by the primary provider from requests served via fallback.

## 11. Estimating Cost from Token Usage

Model cost typically depends on input tokens, output tokens, model, provider, cached tokens, region, or tier. Retrieval, reranking, and storage services may have separate pricing models.

General formula:

```text
estimated_model_cost =
    billable_input_tokens * input_price_per_token
  + billable_output_tokens * output_price_per_token
  + other_billable_usage
```

Manage unit prices by provider/model/version and effective date. Never hardcode a single price in code when pricing can change.

### 11.1. Separating Online and Ingestion Costs

**Ingestion cost** includes parsing/OCR if billed, embedding all chunks, storage, and index operations.

**Online request cost** includes query embedding, query rewriting, reranking, context compression, answer generation, and retries/fallbacks.

Do not charge the entire corpus embedding cost to a single request. Ingestion cost can be amortized by document, tenant, request volume, or corpus refresh cycle, provided the allocation methodology is documented.

### 11.2. Cost Per Request and Cost Per Successful Answer

Track cost/request, cost by provider/model/operation, cost per successful answer, cost by query type or tenant tier, and retry/fallback cost.

Cost per successful answer reveals when a cheaper configuration with high failure rates actually costs more after retries or human escalations. Always report it alongside pass rate to avoid misinterpretation when the successful-answer denominator is very small.

### 11.3. Reconciling Against Provider Invoices

Usage metadata in responses may not reflect every billing component. Reconcile periodically against provider usage/billing exports. Note explicitly that estimated cost and invoiced cost come from different sources and can diverge due to cached tokens, rounding, minimum charges, batch discounts, or currency conversion.

## 12. Recommended Metrics for a RAG Pipeline

A baseline metric suite can be grouped as follows:

| Group | Metric | Meaning |
|---|---|---|
| Request | `rag_request_total` | Total requests by outcome |
| Request | `rag_request_duration` | End-to-end latency |
| Stage | `rag_stage_duration` | Duration of each stage |
| Model | `rag_model_calls_total` | Number of model calls |
| Model | `rag_model_tokens_total` | Input/output tokens |
| Model | `rag_model_time_to_first_token` | TTFT during streaming |
| Provider | `rag_provider_errors_total` | Errors by provider/error class |
| Provider | `rag_provider_retries_total` | Retry attempts |
| Provider | `rag_provider_fallback_total` | Fallback invocations |
| Retrieval | `rag_retrieval_results` | Returned candidate count |
| Retrieval | `rag_retrieval_empty_total` | Empty retrievals |
| Context | `rag_context_tokens` | Selected evidence tokens |
| Context | `rag_context_utilization` | Evidence budget utilization |
| Cost | `rag_cost_estimated` | Estimated cost |
| Cache | `rag_cache_hits_total` | Cache hits/misses |
| Quality | `rag_answer_outcomes_total` | Pass/fail/abstain when evaluator is active |

Metric names are examples; follow your system's naming conventions. Use monotonically increasing counters, and use histograms for durations and token distributions to compute percentiles or quantiles appropriately.

### 12.1. Low-Cardinality Tags

Generally suitable tags: `stage`, `provider`, `model family` or bounded `model ID`, `operation`, `outcome`, `error class`, `streaming` true/false, `cache status`, and `query type` if the value set is small.

Do not use as tags: prompt text, raw queries, user IDs, document IDs, conversation IDs, request/trace IDs, free-form exception messages, or arbitrary tenant IDs when numerous.

IDs needed for investigation belong in controlled traces/logs, not metric labels.

## 13. Structured Logging and Data Protection

Logs should be JSON or structured events with consistent fields. Example:

```json
{
  "event": "rag.stage.completed",
  "trace_id": "trace-id",
  "request_id": "request-id",
  "stage": "answer.generate",
  "provider": "provider-a",
  "model": "model-family-x",
  "duration_ms": 842,
  "input_tokens": 2100,
  "output_tokens": 320,
  "attempt": 1,
  "outcome": "success"
}
```

This is an illustrative schema, not a fixed production payload. Define which fields are allowed, their retention period, and access permissions.

Never log by default: API keys, bearer tokens, or secrets; raw prompts and retrieved document text; personal information or sensitive tenant data; raw provider request bodies that may carry user data; unredacted full exception dumps.

If content debugging is needed, use approved sampling, masking/redaction, dedicated storage, encryption, access auditing, and short retention. Log events must never become an uncontrolled replica of the corpus.

### 13.1. Provider Request ID

The provider request ID is invaluable when contacting support or checking provider dashboards. Store it alongside the trace ID and timestamp. Never use provider request IDs as metric tags due to high cardinality.

## 14. Operational Dashboards

Dashboards should guide on-call engineers from overall health down to specific stages.

### 14.1. Overview

Display request rate, success/error/timeout rates, p50/p95/p99 end-to-end latency, input/output tokens per minute, estimated cost per hour/day, provider error rate, retry and fallback rates, and empty retrieval and abstention rates.

### 14.2. Stage Latency

Chart latency across query rewriting, embedding, vector/keyword retrieval, merge/rerank, context assembly, answer generation, and citation validation. Display p50/p95 alongside volume. A low-volume stage with a high p95 does not necessarily dominate overall latency; evaluate contribution by request volume and critical path.

### 14.3. Tokens and Cost

Break down by operation/model/provider: input tokens, output tokens, cached input tokens if available, estimated cost, cost/request, cost/successful answer, and retry/fallback share.

An input token spike often points to context or history growth; an output token spike may stem from prompts requesting longer answers or changed output limits.

### 14.4. Provider Health

Show error rates by error class, 429s, 5xx errors, timeouts, quota errors, retry success rates, circuit states, and fallback usage. Never collapse all failures into a single number.

## 15. Alerts Based on SLOs and Actual Behavior

Alerts need thresholds, time windows, minimum volume conditions, and clear remediation steps. Avoid paging on a single isolated failed request.

| Alert | Illustrative Condition | First Action |
|---|---|---|
| End-to-end latency | p95 breaches SLO continuously | Open sample traces and locate the slow stage |
| Provider 429 | 429 rate rises over sufficient volume | Check quota/concurrency and `Retry-After` |
| Provider 5xx | Error rate rises over window | Check provider status, circuit state, and fallback |
| Token spike | Input/output tokens jump sharply | Compare context/history and model usage |
| Cost spike | Cost rate exceeds baseline | Break down by operation/model/retry |
| Empty retrieval | Rate increases abnormally | Check index freshness, filters, and embeddings |
| Retry amplification | Attempts/request exceed threshold | Audit retries across layers |
| Fallback active | Fallback stays active | Verify primary provider and fallback quality |
| Context overflow | Context-limit errors rise | Check token estimator and budgets |
| Observability gap | Missing traces/spans or usage rises | Check instrumentation and exporters |

Thresholds must reflect baselines, SLOs, volume, and business impact. Never copy illustrative numbers into production alerts without measuring first.

### 15.1. Burn Rate

For error-budget-based SLOs, use burn-rate alerts to detect rapid consumption of the error budget. Combine short and long windows to avoid alerting on brief spikes while still catching sustained incidents.

## 16. Investigating a Slow or Expensive Request

A practical investigation workflow:

1. Grab the request ID/trace ID from logs or a user report.
2. Open the distributed trace and identify the critical path.
3. Find spans with high duration or retries.
4. Match stages to models/providers and error classes.
5. Inspect input/output token usage per model call.
6. Check retrieval candidate count and reranker input size.
7. Check evidence tokens, history tokens, and prompt version.
8. Calculate cost estimates from the active price table.
9. Compare against requests with the same query type and model.
10. Identify the root cause and add regression tests or alerts if needed.

### 16.1. Example: Request Slow Due to Reranker

The trace shows vector retrieval took 90 ms, keyword retrieval 130 ms, merge 10 ms, reranker 1.8 s, and generation 900 ms. The critical path pinpoints the reranker as the bottleneck. Inspect candidate count, model endpoint, batch size, and timeout before changing `topK` or the chat model.

### 16.2. Example: Cost Spike Due to Context

Input tokens for answer generation jumped from a baseline of 3,000 to 11,000 while query count stayed flat. Inspect the context assembler, chunk size, `topK`, history inclusion, and duplicate rate. If evidence tokens increase without improving answer quality, redundant or marginally relevant passages may be entering the prompt.

### 16.3. Example: Provider 429 and Retries

The trace shows a model call making three attempts, each receiving HTTP 429 and backing off. Total latency rises even with no successful generation. Check quotas, concurrency, tokens-per-minute limits, and `Retry-After`; tune admission control rather than increasing retry counts.

## 17. Controlling Cost and Latency with Data

Observability only pays off when it drives verifiable optimizations.

| Observation | Possible Optimization to Test | What to Preserve/Re-measure |
|---|---|---|
| Query rewrite uses many tokens | Conditional rewriting or smaller model | Retrieval recall and query quality |
| High embedding latency | Batching or safe query embedding cache | Freshness and cache scope |
| Slow retrieval | Index/filter/query tuning | Recall@k and ACL correctness |
| Slow reranker | Reduce post-prefilter candidates or swap reranker | nDCG and answer quality |
| High context tokens | Deduplication, facet-aware selection, history trimming | Groundedness and completeness |
| Long generation output | Constrain output or adjust formatting | Answer completeness |
| Rising 429s | Rate limiting/admission control | Throughput and deadlines |
| Expensive retries | Adjust retry policy, circuit breaker | Recovery rate and failure rate |

Every optimization needs a benchmark or canary. Never optimize purely for latency if answer quality degrades; likewise, never cut tokens by dropping mandatory evidence.

## 18. Testing Instrumentation

Before shipping observability changes, verify that signals are emitted accurately.

Test checklist:

- A successful request emits a trace with a root span and expected stages.
- Correlation/trace context propagates across async/reactive boundaries.
- Each model call records the right provider, model, and operation.
- Provider usage is kept distinct from token estimates.
- Streaming records TTFT and completion outcome.
- Timeouts/retries record attempts and error classes.
- Fallbacks explicitly record the chosen provider/model.
- Retrieval candidate count and context token count are recorded.
- No raw prompts, token secrets, or document text appear in default metrics/logs.
- Metric labels have bounded cardinality.
- Exporter outages do not break business requests.
- Sampling does not drop critical failures needing investigation.

### 18.1. Testing Exporters and Observability Backends

Metrics/tracing backends can become slow or unavailable. Exports should generally run asynchronously with bounded buffers/queues. When an exporter fails, the application must continue serving per its chosen policy, log an internal diagnostic, and prevent unbounded memory growth.

Never let a telemetry failure turn into a request failure unless an explicit compliance/control requirement dictates otherwise.

## 19. Common Pitfalls

| Pitfall | Consequence | Remedy |
|---|---|---|
| Measuring only end-to-end latency | Cannot identify slow stages | Create per-stage spans and analyze critical path |
| Recording only total request tokens | Unknown which call consumed tokens | Record usage per model call |
| Recording token estimates as provider usage | Inaccurate cost reports | Separate estimated from reported |
| Not measuring streaming TTFT | Slow model startup goes unnoticed | Record first chunk and last chunk |
| Retrying all errors | Higher cost and latency | Classify retryable vs. non-retryable |
| Retrying at multiple layers | Retry amplification | Designate one primary retry layer |
| Not recording fallbacks | Unknown which model answered | Record provider/model and fallback reason |
| Tagging metrics with request/user IDs | Cardinality explosion | Put IDs into traces/logs |
| Logging raw prompts/chunks | Data leakage | Redaction and minimal metadata |
| Assuming exporters are always up | Telemetry outage impacts app | Bounded buffers and fail-safe handling |
| Alerting on a single error | Alert fatigue | Use rates, volume, and time windows |
| Optimizing tokens without measuring quality | Answers lack evidence | Pair with answer evaluation |

## 20. Observability Implementation Workflow

1. Map the pipeline and standardize stage names.
2. Choose trace, metric, and log fields per stage.
3. Enable Spring AI/Micrometer observations matching your version.
4. Add custom `Observation` wrappers for application-implemented stages.
5. Extract token usage from response metadata when supported by the provider.
6. Record token estimates separately from provider-reported usage.
7. Measure duration, TTFT, and retries per dependency.
8. Standardize the provider error taxonomy.
9. Configure bounded retries, timeouts, circuit breakers, and fallbacks.
10. Create metrics for requests, stages, tokens, retrieval, context, and cost.
11. Build dashboards for overview, stage latency, tokens/cost, and provider health.
12. Configure alerts aligned with SLOs and baselines.
13. Test propagation, privacy, cardinality, and exporter failures.
14. Use real traces to optimize one bottleneck at a time.

## 21. Pre-Production Telemetry Checklist

- [ ] Every RAG request has a root trace.
- [ ] Key stages have spans and consistent names.
- [ ] Trace context propagates across async/reactive and message boundaries.
- [ ] Token usage is recorded per model call and operation.
- [ ] Provider-reported usage is separated from token estimates.
- [ ] Streaming captures TTFT, completion time, and cancellation status.
- [ ] Retrieval, reranking, and context assembly record durations and counts.
- [ ] Provider errors are normalized by error class.
- [ ] Retries have backoff, jitter, deadlines, and attempt limits.
- [ ] Circuit breakers and fallbacks have dedicated metrics.
- [ ] Cost estimates use versioned/dated price tables.
- [ ] Dashboards cover end-to-end, stage latency, tokens, cost, and provider health.
- [ ] Alerts use SLOs, volume thresholds, and time windows.
- [ ] Metric labels have low cardinality.
- [ ] Raw prompts, document text, credentials, and PII are not logged by default.
- [ ] Exporter/backend outages do not fail requests, and queues are bounded.
- [ ] Tests cover success, timeout, 429, 5xx, retry, fallback, and streaming.
- [ ] Runbooks exist for investigating requests by trace ID and provider request ID.

Measuring tokens, per-stage latency, and provider errors gives operations teams visibility into the cost and health of the entire RAG pipeline. Traces pinpoint slow stages; per-call usage shows where tokens are spent; and error taxonomy, retries, and circuit breakers explain how the system responds when providers degrade. When metrics, traces, and logs are tied together with correlation IDs, bounded cardinality, and protection of sensitive content, Spring AI applications can isolate bottlenecks, handle errors with evidence, and optimize costs without sacrificing answer quality.
