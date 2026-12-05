# High Latency, Rate-Limit Errors, and Unexpected Cost Spikes

A Retrieval-Augmented Generation (RAG) pipeline can be slow or expensive even while every component reports healthy status. A single request typically flows through authentication, question preparation, rewriting/translation, embedding, vector search, result merging, reranking, context assembly, and chat model invocation. One over-retrying step can multiply requests; a large `topK` can bloat context; unbounded history can make input tokens climb steadily; multi-query can trigger many embedding and retrieval calls; and a model provider can return HTTP 429 when request, token, or concurrency limits are exceeded.

For **SPRING_AI_RAG**, diagnose along the actual request path and distinguish three related yet distinct problems: **latency** is how long users wait, **rate limiting** is load throttling enforced by providers or internal systems, and **cost** is billed or infrastructure resources consumed. Increasing retries can worsen rate-limit errors; raising concurrency can lower latency at low load while driving up queueing and 429s once the provider saturates; expanding context can boost recall while inflating input tokens and generation duration.

Spring AI provides abstractions such as **ChatClient**, **ChatModel**, **EmbeddingModel**, and **VectorStore**, along with Micrometer observability integration for instrumented components. Applications must add per-stage metrics, concurrency caps, timeout/retry budgets, token budgets, and incident runbooks. This lesson serves as a runbook to pinpoint root causes, mitigate impact, restore service, and prevent latency or cost spikes from recurring.

## 1. Recognizing Symptoms and Classifying Incidents

Common symptoms:

- Users wait a long time before seeing the first token.
- The first token arrives quickly, yet the full answer finishes very slowly.
- p95/p99 latency spikes sharply while p50 barely changes.
- Requests receive HTTP 429, 503, or timeouts from the model/embedding provider.
- Some requests succeed after multiple retries, yet total duration climbs.
- Vector search or reranking slows down as query variants grow.
- Token usage and average cost per question climb while traffic stays flat.
- Costs spike abruptly after changing prompts, models, `topK`, history, or multi-query.
- Queue backlogs grow, thread pools exhaust, or requests get rejected.
- Provider usage shows abnormal spikes in input/output tokens or embedding tokens.

Initial classification:

| Category | Signal | Investigation Direction |
|---|---|---|
| Latency | Requests are slow while success rate stays high | Break down duration by stage |
| Rate limit | HTTP 429, quota/concurrency rejections | Check quotas, bursts, token rates, and retries |
| Provider outage | HTTP 5xx, connection errors, widespread timeouts | Provider status, circuit breakers, fallbacks |
| Internal saturation | Queues, CPU, thread pools, or connection pools grow | Concurrency, bulkheads, backpressure |
| Cost anomaly | Tokens/request, embedding volume, or storage rises | Prompts, history, fan-out, retries, and model mix |
| Quality regression | Cost optimizations degrade recall/faithfulness | Golden evaluations and config rollback |

A single incident can span multiple categories. For instance, 429s trigger retries, retries raise latency, and token usage/cost rise too. Locate the initial trigger rather than treating only the downstream symptom.

## 2. Breaking Down Latency Along the Critical Path

Measuring total request time alone is insufficient. You need to know where the user is waiting. A typical pipeline:

~~~mermaid
flowchart TD
    A[API receives request] --> B[Auth and policy]
    B --> C[History and query preparation]
    C --> D[Rewrite / translation]
    D --> E[Query embedding]
    E --> F[Vector / keyword retrieval]
    F --> G[Merge and rerank]
    G --> H[Context assembly]
    H --> I[Chat model]
    I --> J[Citation validation and response]
~~~

Measure at least:

- Queue wait: time spent waiting before a worker begins processing.
- Pre-processing: authentication, policy checks, history loading, and query normalization.
- Query transformation: rewriting, compression, translation, or expansion.
- Embedding: time calling `EmbeddingModel` and waiting on the provider.
- Retrieval: vector/keyword search per source.
- Merge/rerank: merging, deduplication, reranking, and post-processing.
- Context assembly: filtering, token-budget trimming, and prompt construction.
- Model TTFT: time from sending the chat request until the first token arrives.
- Model generation: time spent generating the remaining tokens.
- Post-processing: parsing, citation validation, serialization, and network writes.

Sequential stages add directly to the critical path. Parallel branches contribute only the slowest branch plus synchronization overhead. Therefore, never sum durations of child spans to infer user-perceived latency when those spans run in parallel.

## 3. Distinguishing TTFT, Generation Time, and End-to-End Latency

For streaming, separate:

- **Time to First Token (TTFT):** how long the user waits for the first token.
- **Inter-token latency:** spacing between subsequent tokens.
- **Generation duration:** time the model takes to emit the full output.
- **End-to-end latency:** from when the API receives the request until the response finishes.

Streaming can improve perceived responsiveness because users see text early, yet it does not necessarily cut total duration or cost. If the model takes long before the first token, inspect large prompt inputs, provider queues, prefill, and rate limits. If TTFT is good while generation drags on, inspect output token counts, model throughput, and max output tokens.

Never compare completion time of a streaming endpoint against TTFT of a non-streaming endpoint. Dashboards must apply consistent definitions.

## 4. Using Percentiles Instead of Averages Alone

Average latency can hide a subset of severely slow requests. Track p50, p90, p95, and p99 by endpoint, model, stage, and request type.

Illustrative example:

| Metric | Before Incident | During Incident |
|---|---:|---:|
| End-to-end p50 | 1.8 s | 2.0 s |
| End-to-end p95 | 4.5 s | 13.2 s |
| End-to-end p99 | 7.0 s | 28.0 s |
| 429 rate | 0.2% | 8.5% |
| Retry attempts/request | 1.02 | 2.7 |

In this example, p50 barely moves while p95/p99 climb noticeably. This typically indicates a slice of traffic is hitting queueing, throttling, or retries. These figures only illustrate how to read metrics; real alert thresholds must match your system's SLOs and baselines.

Slice by model/provider, tenant tier, query complexity, and pipeline branch. Never attach raw queries, user IDs, or document IDs as metric labels due to high cardinality and data exposure risks.

## 5. Symptom-Based Diagnosis

| Symptom | First Check | Initial Action |
|---|---|---|
| High TTFT, slow model stage | Input tokens, queue/provider latency, rate limits | Trim redundant prompt/history; check quotas |
| Good TTFT, slow completion | Output tokens, model throughput, max output | Check output caps and model capacity |
| Slow retrieval | Query count, vector DB latency, filter/index health | Cap fan-out, inspect indexes and connection pools |
| Only multi-query is slow | Variant count, embedding calls, retrieval fan-out | Reduce variants or run conditionally |
| 429s rising | RPM, TPM, concurrency, bursts, and retries | Bounded concurrency, token-aware admission |
| 5xx/timeouts rising | Provider health, network, timeouts, circuit breakers | Controlled fallback or feature degradation |
| Cost/request rising | Input/output tokens, retries, model mix, context size | Locate stage driving usage and enforce budgets |
| Queues growing continuously | Arrival rate, service rate, worker pools | Backpressure, load shedding, and capacity planning |

Before changing configuration, capture a baseline period and compare identical traffic types. Never change `topK`, model, and retries all at once, as it becomes hard to tell which measure helped.

## 6. Understanding Rate-Limit Types

HTTP 429 typically signals rejection due to limits, yet specific quotas vary by provider:

- **Requests per minute (RPM):** requests allowed over a time window.
- **Tokens per minute (TPM):** input/output tokens counted against quota per provider policy.
- **Concurrent requests:** requests executing simultaneously.
- **Daily/monthly quota:** aggregate limits per day or billing cycle.
- **Burst limit:** instantaneous rate cap even when the per-minute total is not yet exceeded.
- **Project/model/deployment quota:** quotas scoped per project, model, or deployment.

A short request can breach RPM without breaching TPM; a request with a very long context can breach TPM even at low request counts. Some providers charge estimated tokens or reservations before returning results. Inspect response headers, error codes, and quota dashboards for your specific provider.

Never assume all HTTP 429s share the same root cause. Log provider, model/deployment, quota dimension, `Retry-After` if present, and the provider-returned request ID.

## 7. Retries Can Amplify Rate Limits

When a provider returns 429, many concurrent requests retrying immediately can create a fresh load wave right as the provider is overloaded. This is retry amplification.

Example:

- 100 original requests hit 429.
- Each request retries 3 times.
- The provider may receive up to 300 extra attempts, on top of new incoming requests.

Retries do not increase logical user requests, yet they increase provider attempts, latency, and cost if the provider bills for processed attempts. Never count only successful calls.

Principles:

1. Honor `Retry-After` if provided by the provider.
2. Use exponential backoff with jitter.
3. Enforce a retry budget and maximum attempt cap.
4. Never retry infinitely or retry concurrently across multiple layers.
5. Retry only appropriate transient errors; validation/authentication errors usually require configuration fixes.
6. Use idempotency keys when operations have side effects and the provider supports them.
7. Track logical invocations separately from provider attempts.

## 8. Exponential Backoff and Jitter

A bounded backoff formula:

\[
delay_n = \min(cap,\ base \times 2^n) + jitter
\]

Where `jitter` is chosen randomly within a small defined range so clients do not retry in lockstep. If the provider returns `Retry-After`, the policy should respect that value within the request's deadline.

Pseudocode:

~~~text
for attempt in 1..maxAttempts:
    response = callProvider()

    if response.success:
        return response

    if response.status is not retryable:
        failFast(response)

    if retryBudgetExhausted or deadlineExceeded:
        stopRetrying()

    wait(retryAfterOrBackoffWithJitter(attempt))

return controlledFallback()
~~~

Do not apply one identical retry policy across chat, embeddings, and vector stores when dependencies differ in semantics and quotas. Nor should you let the SDK retry three times and then have the service retry three more times without counting total attempts.

## 9. Limiting Concurrency and Using Backpressure

If concurrent requests exceed what the provider can handle, 429s and queue waits can spike rapidly. Bound in-flight requests per provider/model and per task type.

Mechanisms:

- **Bulkhead:** isolate pools for chat, embeddings, and retrieval so one dependency cannot starve all resources.
- **Concurrency limiter:** caps concurrent requests toward a provider.
- **Rate limiter:** caps request initiation rate.
- **Token-aware limiter:** estimates tokens to avoid breaching TPM.
- **Bounded queue:** caps waiting requests; never allow unbounded queues.
- **Backpressure:** slows producers when consumers fall behind.
- **Load shedding:** rejects or skips auxiliary features under saturation.

Limits must reflect actual quotas, request sizes, and latencies. An RPM-only limiter cannot protect TPM if prompt lengths vary widely.

## 10. Token-Aware Admission Control

Before dispatching a model request, estimate input tokens and output budget:

\[
T_{reserved} = T_{input,estimated} + T_{output,budget}
\]

A token-aware limiter can reserve estimated quota before sending the request and reconcile against actual usage after the response. Exact accounting must match how the provider counts TPM; some providers count only input, while others count output too or apply dedicated reservation rules.

Never use character counts as an exact proxy for token counts. Tokenizers vary by model and language. For Vietnamese text, character count and token count have no fixed ratio.

When estimated quota is insufficient:

- Wait in a deadline-bounded queue.
- Use a lower-token retrieval config if quality permits.
- Fail fast with a controlled message.
- Route to an evaluated fallback model/deployment.

Never shrink context to the point of dropping mandatory evidence or safety conditions just to squeeze past quota.

## 11. Calculating Cost by Stage

RAG costs extend beyond the chat model alone. They can include:

- Chat input tokens and output tokens.
- Query rewriting, translation, multi-query, and decomposition.
- Embedding input tokens for queries and ingested documents.
- Rerankers or model-based filters.
- Vector database storage, read/write operations, and query units.
- Keyword search, object storage, and network egress.
- Logging, tracing, and evaluation runs.
- Retry attempts and fallback models.

For model stage \(i\):

\[
Cost_i =
\frac{InputTokens_i \times InputPrice_i}{10^6}
+
\frac{OutputTokens_i \times OutputPrice_i}{10^6}
\]

Total request cost:

\[
Cost_{request} =
\sum_i Cost_i + Cost_{embedding} +
Cost_{retrieval} + Cost_{storage} + Cost_{infra}
\]

Actual pricing depends on provider, model, region, tier, batching, and cached-token pricing. Use the pricing schedule for your active deployment; never treat illustrative figures as guarantees.

## 12. Finding Why Cost per Request Increased

Track metrics normalized per user request:

| Metric | Diagnostic Question |
|---|---|
| Chat input tokens/request | Did prompts, history, or context grow longer? |
| Chat output tokens/request | Are model answers longer or lacking output caps? |
| Rewrite/expansion calls/request | Were new transformers or fan-outs added? |
| Embedding items/request | Did query variant count increase? |
| Retrieval requests/request | Were more sources or sub-queries added? |
| Retry attempts/request | Did provider errors or timeouts increase? |
| Rerank candidates/request | Did the candidate pool bloat? |
| Context tokens/request | Did `topK`, parent expansion, or duplicates grow? |
| Model mix | Did traffic shift to a pricier model? |

Compare within the same query cohort and request type. Looking only at total billing can mistake higher traffic for higher cost/request. Conversely, stable cost/request with rising total spend can point to higher traffic or a re-running ingestion job.

Separate online inference costs from offline ingestion costs. Re-embedding the entire corpus can create a cost spike even while request traffic stays flat.

## 13. Overly Long Prompts and History

Rising input tokens typically stem from:

- Sending the entire conversation history instead of relevant portions.
- Unbounded summaries accumulating across turns.
- Large `topK` or overly long chunks.
- Parent-child expansion pulling many duplicate parents.
- Multi-query retrieval returning many similar documents.
- Prompt templates repeating verbose instructions or large schemas.
- Stuffing unnecessary metadata into prompts.

Remediation:

1. Set separate token budgets for system prompt, history, retrieved context, and output.
2. Bound history by relevance/recency while preserving essential references.
3. Deduplicate by document/chunk/parent ID.
4. Cut redundant context via evaluated reranking or compression.
5. Include only metadata needed for answer generation.
6. Set task-appropriate max output tokens.
7. Monitor token counts before calling the model.

Never blindly truncate from the end of the prompt string. Preserve system instructions, the question, mandatory evidence, and citation sources.

## 14. Multi-Query and Query Transformation Multiply Fan-Out

One multi-query model call can spawn many query variants. Variant count does not equal `ChatModel` call count, yet it multiplies embedding items and retrieval requests.

With \(V\) query variants and \(S\) sources queried per variant:

\[
N_{retrieval} = V \times S
\]

If each variant is embedded separately, embedding requests/items also scale according to adapter batching. Sending each query to three sources with five variants can trigger up to fifteen search operations.

Remediation:

- Enable rewriting/expansion only when the query requires it.
- Cap variant counts.
- Deduplicate variants before embedding and retrieval.
- Use batch embeddings when supported by the adapter/provider.
- Apply bounded concurrency to fan-out.
- Measure marginal recall against marginal cost.
- Skip auxiliary branches when deadlines or quota budgets are tight.

Do not drop the original query or key conditions if doing so loses required evidence. Choose variant counts via benchmarks on a golden set.

## 15. Slow Vector Store and Retrieval

If the model stage behaves normally while retrieval latency climbs, check:

- Growing index size and vector count after ingestion.
- Ongoing index builds or compaction.
- Complex metadata filters or filters unable to leverage indexes.
- Dimension/metric/index configuration.
- Connection pools and network latency.
- Excessive query fan-out or `topK`.
- Hybrid search calling multiple backends sequentially.
- Reranker receiving too many candidates.
- Cache misses or constantly changing cache keys.

Measure latency separately per retriever and per source. When multiple sources run in parallel, log both per-source latency and the group's critical path.

Never reduce `topK` before assessing its impact on Recall@k and answer quality. You can lower candidate counts prior to reranking if benchmarks demonstrate negligible quality loss.

## 16. Reranking and Context Assembly Slow Down the Pipeline

The reranker may be a separate model or external service. As candidate counts grow, reranking time and cost scale up. Context assembly can also drag due to deduplication, parent lookups, ACL rechecks, token counting, or compression.

Check:

- Input candidate count and post-rerank document count.
- Reranker latency and provider quotas.
- Parent lookup counts and duplicate parents.
- Token counts before/after compression.
- Frequency of tokenizer invocations or metadata parsing.
- Whether any sequential I/O operations can be batched.

If the reranker uses an LLM, account for its model invocations and tokens separately. Do not lump reranker costs into answer generation.

You can cap candidates, batch-parallelize reranking if supported, and bound context budgets. Every change requires rerunning retrieval and answer evaluations.

## 17. Configuring Per-Dependency Timeouts

A single pipeline-wide timeout is hard to diagnose. Separate:

- Connection timeout.
- Provider read/response timeout.
- Embedding timeout.
- Vector/keyword retrieval timeout.
- Reranker timeout.
- Overall request deadline.

The overall deadline must exceed expected critical-path sum while staying within SLO. Auxiliary stages should check remaining time; never start a fresh rewrite pass if insufficient time remains for retrieval and generation.

Timeouts that are too short trigger extra retries and provider attempts; timeouts that are too long tie up connections/threads and inflate queue backlogs. Monitor timeout rates alongside latency percentiles.

## 18. Circuit Breakers and Controlled Fallbacks

Circuit breakers stop sending requests to failing dependencies. A simple model:

~~~mermaid
stateDiagram-v2
    [*] --> CLOSED
    CLOSED --> OPEN: Failure threshold reached
    OPEN --> HALF_OPEN: Wait duration elapsed
    HALF_OPEN --> CLOSED: Probe succeeds
    HALF_OPEN --> OPEN: Probe fails
~~~

Fallbacks may include:

- Skipping query expansion and using the original query.
- Skipping the reranker if retrieval candidates suffice and policy permits.
- Switching to an evaluated backup model.
- Returning cited retrieval results with a limitation notice if supported by the product.
- Refusing cleanly when quality or permissions cannot be guaranteed.

Never fail over to another model or index without recording manifest/version and checking compatibility. If the backup model has a different context window or policy, maintain dedicated configuration for it. A circuit breaker does not replace a rate limiter; the two mechanisms solve different problems.

## 19. Observing with Spring AI and Micrometer

Spring AI integrates Micrometer-based observability for supported model and vector store operations. Depending on version and configuration, observations can expose timings, token usage, or related metadata. Verify dependencies and documentation for your exact project version; never assume identical metric or span names across releases.

Applications should add business metrics:

- Request counts and end-to-end latency.
- Stage durations: rewrite, embedding, retrieval, rerank, context, answer.
- TTFT and generation duration.
- 429/5xx/timeouts by provider/model/stage.
- Logical model invocations and provider attempts.
- Input/output/embedding tokens.
- Query variants, retrieval fan-out, and candidate counts.
- Retry counts, queue depth, in-flight requests, and limiter rejections.
- Estimated cost per request/cohort.

Example instrumentation with Micrometer:

~~~java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;

class RagStageMetrics {

    private final MeterRegistry registry;

    RagStageMetrics(MeterRegistry registry) {
        this.registry = registry;
    }

    <T> T recordStage(
            String stage,
            java.util.function.Supplier<T> operation) {

        return Timer.builder("rag.stage.duration")
            .tag("stage", stage)
            .register(registry)
            .record(operation);
    }

    void recordProviderStatus(String provider, String status) {
        registry.counter(
            "rag.provider.responses",
            "provider", provider,
            "status", status
        ).increment();
    }

    void recordAttempts(String stage) {
        registry.counter(
            "rag.provider.attempts",
            "stage", stage
        ).increment();
    }
}
~~~

These are application-defined metrics. Call `recordAttempts` at the boundary of each actual provider dispatch, not once per logical operation if retries happen inside. Use only low-cardinality tags such as stage, provider family, and status class. Never use raw queries, user IDs, tenant IDs, request IDs, or document IDs as metric tags.

## 20. Tracking Cost and Budgets per Request

You can compute cost estimates upon receiving usage metadata:

~~~java
record TokenUsage(
    long inputTokens,
    long outputTokens,
    long cachedInputTokens
) {}

record ModelPrice(
    double inputPerMillion,
    double outputPerMillion,
    double cachedInputPerMillion
) {}

class CostCalculator {

    double estimate(TokenUsage usage, ModelPrice price) {
        long uncachedInput = Math.max(
            0, usage.inputTokens() - usage.cachedInputTokens());

        return uncachedInput * price.inputPerMillion() / 1_000_000d
            + usage.cachedInputTokens()
                * price.cachedInputPerMillion() / 1_000_000d
            + usage.outputTokens()
                * price.outputPerMillion() / 1_000_000d;
    }
}
~~~

This is an illustrative calculation model. Adapt it to how your provider reports usage and actual pricing tables; not every provider separates cached input tokens or counts output identically. Record model revision/price version so historical estimates remain explainable.

Enforce budgets per request or tier:

- Maximum token budget for input/output.
- Auxiliary model call cap.
- Query variant cap.
- Retrieval source cap.
- Retry budget.
- Time deadline.
- Maximum estimated cost if controllable by the product.

When a budget is breached, apply a predefined policy: skip auxiliary steps, safely condense context, switch to an approved model, or refuse cleanly. Never silently drop mandatory evidence.

## 21. Caching to Reduce Latency and Cost

Caching avoids redundant work, provided keys capture all factors affecting output:

| Cache | Key Should Include |
|---|---|
| Query rewrite | Query, relevant history fingerprint, prompt version, model revision, language |
| Query embedding | Canonical query, embedding model revision, preprocessing |
| Retrieval result | Query/embedding fingerprint, tenant/ACL scope, filter policy, index generation, `topK` |
| Rerank result | Candidate IDs/versions, reranker version, and query |
| Final answer | Query/history, evidence fingerprint, prompt/model version, policy, and generation parameters |

Monitor cache hit rate alongside stale-result rate and invalidation errors. Never share retrieval or answer caches across tenants or different permission scopes. Whenever prompts, models, indexes, or ACLs change, use new namespaces or invalidate.

Never cache 429 errors as valid responses. Short-lived negative caching may be acceptable when semantics are clear, but avoid retaining transient provider states too long.

## 22. Reducing Embedding and Ingestion Costs

Embedding costs can climb due to:

- Re-ingesting the whole corpus when only a subset of documents changed.
- Increasing chunk count by shrinking chunk size or increasing overlap.
- Parsers generating duplicate chunks.
- Uncontrolled embedding retries.
- Skipping request batching when supported by the provider.
- Failing to store embedding versions/content hashes to detect unchanged text.

Remediation:

1. Use document versions and content hashes to detect modified content.
2. Re-embed only changed documents/chunks.
3. Batch embeddings within provider limits.
4. Deduplicate before calling embedding APIs.
5. Bound concurrency and retry budgets for ingestion.
6. Log input item counts, tokens, and provider attempts.
7. Version chunkers and embedding models to avoid mixing incompatible vectors.

When changing embedding models or dimensions, you usually need a new compatible index generation and retrieval evaluation before switching traffic. Never write new vectors into an old index when dimensions or semantics are incompatible.

## 23. When to Use Smaller Models or Fallback Models

Smaller models can cut latency and price, yet can degrade rewriting, reranking, or answer quality. Classify by stage:

- Simple query normalization can use rule-based code.
- Short rewrites can try smaller models if intent holds.
- Reranking can use dedicated cross-encoders/rerankers instead of general chat models.
- Answer generation requires models meeting correctness, reasoning, and language requirements.

Benchmark each stage on a golden set. Measure latency, tokens, cost, and quality per domain. Never swap models based solely on price per token; context windows, throughput, tool support, reliability, and retry rates all affect total cost.

When failing over to a backup model during primary outages, traces and responses must record which model actually produced the result. Never blend usage from two models into an untraceable total.

## 24. Incident Response Workflow for 429s and Provider Throttling

When 429s spike:

1. Identify the throttled provider, model/deployment, and stage.
2. Log response codes, provider error codes, `Retry-After`, and request IDs.
3. Check RPM, TPM, concurrency, bursts, and per-project/deployment quotas.
4. Measure provider attempts/request and retry amplification.
5. Temporarily lower concurrency and request initiation rates.
6. Enable bounded queues or load shedding; never let backlogs grow unbounded.
7. Temporarily disable safely skippable auxiliary steps such as expansion or reranking per policy.
8. Keep core answer generation and required authorization paths intact.
9. Fail over to an evaluated backup deployment if available.
10. Monitor 429 rate, p95 latency, queue depth, and cost after adjustments.
11. Ramp traffic back gradually once the provider stabilizes and quotas are confirmed.
12. Document root cause, updated quotas, and limiter/retry policy changes.

Do not raise retry counts without checking quotas. Never shift all traffic to a backup deployment without verifying its quotas and capacity.

## 25. Incident Response Workflow for High Latency or Queue Backlogs

1. Identify p50/p95/p99 and which stage saw duration rise.
2. Inspect queue waits, in-flight requests, thread pools, and connection pools.
3. Separate internal processing time from provider wait time.
4. Check query fan-out, context tokens, and output tokens.
5. Reduce concurrency if a downstream dependency is saturating.
6. Enforce deadlines and bounded queues; reject requests early that cannot finish within SLO.
7. Disable auxiliary stages per evaluated degradation policy.
8. Inspect circuit breakers and fallback behavior.
9. Run smoke tests against each dependency.
10. Re-open load incrementally while watching percentiles.

If queues grow while CPU stays low, requests are likely waiting on network/providers or semaphores. If CPU is high, inspect parsing, token counting, serialization, local reranking, and lock contention. Never automatically scale up worker counts when provider quota is the bottleneck.

## 26. Investigation Workflow for Unexpected Cost Spikes

1. Identify the time window and services/models with rising spend.
2. Compare total spend against request volume to compute cost/request.
3. Separate online inference from offline ingestion/evaluation.
4. Compare input/output tokens, embedding tokens, and cached tokens.
5. Check prompt/history/context sizes and output lengths.
6. Check query variants, retrieval fan-out, rerank candidates, and parent expansion.
7. Check retry attempts, timeouts, and fallback model mix.
8. Correlate model/prompt/index/pipeline versions against recent releases.
9. Identify query groups or tenant tiers driving higher cost.
10. Apply temporary budgets/limiters per policy while preserving quality gates.
11. Run before/after benchmarks to validate changes.
12. Update cost dashboards and alerts for early detection.

If total spend rises while cost/request stays flat, investigate traffic or ingestion volume. If cost/request rises, locate the stage with rising tokens or attempts. If spend stems from a reindexing job, confirm it was intentional rather than an ingestion loop.

## 27. Safe Optimizations and Trade-Offs to Measure

| Optimization | Expected Benefit | Risk to Measure |
|---|---|---|
| Trimming history | Lower input tokens and prefill time | Loss of conversational references |
| Lowering `topK` | Fewer retrieval/context tokens | Lower recall |
| Fewer query variants | Fewer embeddings/searches | Lower recall or coverage |
| Batch embeddings | Less request overhead | Large batches raise latency/timeouts |
| Caching | Fewer calls and lower latency | Stale data or wrong permission scope |
| Smaller models | Lower price and latency | Lower correctness/faithfulness |
| Reranker candidate cap | Lower rerank cost | Missed evidence |
| Context compression | Fewer input tokens | Lost conditions, exceptions, or citations |
| Streaming | Faster time to first visible token | Does not necessarily cut total duration |
| Parallel retrieval | Shorter critical path | Higher concurrency and backend load |

Every optimization must undergo regression evaluation on the same dataset/corpus snapshot while watching high-risk question groups. Never trade away ACLs, citation validity, or mandatory evidence to hit latency/cost targets.

## 28. Essential Metrics and Alerts

A RAG operations dashboard can be organized into four groups:

**Latency and saturation**

- End-to-end p50/p95/p99.
- Stage durations and TTFT.
- Queue depth, queue wait, and in-flight requests.
- CPU/memory, thread pools, and connection pools.
- Vector search and reranker latency.

**Reliability and rate limits**

- 429/5xx/timeout rates by provider/model/stage.
- Retry attempts/request and retry exhaustion.
- Circuit breaker states.
- Limiter rejections and queue timeouts.
- Fallback rate.

**Cost and usage**

- Input/output/cached tokens by model.
- Embedding tokens/items and provider attempts.
- Cost/request and total spend.
- Query variants, retrieval fan-out, and candidate counts.
- Context tokens and output tokens.
- Ingestion/re-embedding volume.

**Quality guardrails**

- Recall@k, context coverage, and faithfulness on evaluation samples.
- Citation accuracy.
- Abstention rate.
- User feedback and human escalations.
- ACL denial/anomaly events.

Alerts should use baselines and appropriate time windows to avoid paging on harmless brief spikes. Security faults or hard cost-budget breaches may demand immediate alerts; p95 latency usually warrants sustained breach across multiple windows before paging.

## 29. Protecting Data When Observing Cost and Latency

Measuring latency does not require storing user content. Prefer:

- Trace IDs, stage names, durations, and outcomes.
- Model/provider/deployment families and versions.
- Token counts and usage metadata.
- Query variant counts, retrieval counts, and context sizes.
- Opaque request/manifest references.

Never put raw queries, conversation history, full prompts, document content, access tokens, or API keys into default metrics/logs. If content is required for an investigation, store it case-by-case in a store with approved ACLs, redaction, and retention.

Never use tenant IDs or user IDs as metric labels. When analyzing by tier, use low-cardinality tier groups that do not reveal identity.

## 30. Common Remediation Mistakes

- **Increasing retries on 429:** creates retry amplification and drains quotas faster.
- **Watching only average latency:** misses tail latency and slow request cohorts.
- **Measuring only `ChatModel` duration:** misses bottlenecks in queues, embeddings, retrieval, or reranking.
- **Raising concurrency without limits:** briefly shrinks queues then triggers provider throttling and saturation.
- **Using one shared timeout:** auxiliary stages can burn the entire request deadline.
- **Ignoring provider attempts:** underestimates actual cost and load.
- **Lowering `topK` without evaluation:** drops latency at the expense of missed evidence.
- **Enabling caches without tenant/index versions:** risks serving cross-scope or stale data.
- **Over-restricting output tokens:** answers drop conditions or citations.
- **Switching models purely on price/token:** ignores throughput, retries, quality, and context limits.
- **Failing to separate ingestion costs:** confuses re-embedding jobs with online request spend.
- **Lacking per-request budgets:** one complex request consumes unbounded resources.

## 31. Workflow for Applying This in Spring AI RAG

When investigating and optimizing latency, rate limits, or cost:

1. Attach request/trace IDs and a runtime manifest to every request.
2. Instrument stage durations for query preparation, transformers, embeddings, retrieval, rerank, context, and answer.
3. Measure TTFT, generation duration, and end-to-end latency separately.
4. Track p50/p95/p99, queue waits, in-flight requests, and provider attempts.
5. Log 429/5xx/timeouts alongside provider/model/stage and `Retry-After` if present.
6. Verify RPM, TPM, concurrency, burst, and actual deployment quotas.
7. Configure bounded concurrency, token-aware limiters, bounded queues, and backpressure.
8. Use exponential backoff with jitter, retry budgets, deadlines, and circuit breakers.
9. Compute tokens/cost per model stage; separate embeddings, retrieval, storage, and ingestion.
10. Enforce token, fan-out, retry, and time budgets per request.
11. Optimize history, query variants, `topK`, deduplication, batching, and caching via benchmarks.
12. Enable fallback/smaller models only after verifying quality and versions.
13. Run regression evaluations and watch quality guardrails post-rollout.
14. Protect traces/logs and exclude sensitive data from metric labels.

In Spring AI, observations on `ChatModel`, `EmbeddingModel`, and `VectorStore` provide visibility into framework operations; application instrumentation must link them to business stages, quotas, and costs. Once critical paths are measured, load is bounded cleanly, and tokens are tracked at every step, operations teams can cut 429s, tame tail latency, and explain **SPRING_AI_RAG** costs while preserving retrieval, answer, and citation quality.

## 32. Self-Check

1. Why must TTFT, generation duration, and end-to-end latency be tracked separately?
2. What does a sharp spike in p95 while p50 stays stable suggest?
3. How do RPM, TPM, concurrency, and burst limits differ?
4. How does retry amplification occur when a provider returns 429?
5. What bounds must exponential backoff be paired with?
6. What problems do bulkheads, concurrency limiters, rate limiters, and backpressure solve?
7. Why is token-aware admission control needed?
8. Which components make up the cost of a RAG request?
9. How do you determine whether rising cost/request stems from prompts, fan-out, retries, or model mix?
10. Why do reductions in `topK` or query variants require regression evaluation?
11. Which business metrics should complement Spring AI's built-in observability?
12. Which data must never be placed in metric labels or default logs?
