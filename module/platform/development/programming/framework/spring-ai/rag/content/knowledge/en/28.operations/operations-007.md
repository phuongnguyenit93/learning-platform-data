# Handling Vector Store, Reranker, or Generation Model Outages

A Retrieval-Augmented Generation (RAG) system depends on multiple services with different lifecycles and failure modes. The vector store may stop accepting queries, the reranker may overload, or the generation model may return timeouts, rate limits, or provider errors. If every failure is handled with continuous retries, the entire pipeline can slow down, exhaust connection pools, and cascade the incident to otherwise healthy components.

Operating SPRING_AI_RAG requires defining in advance how the system responds when each dependency loses connectivity: when to retry, when to open a circuit breaker, when to switch to a fallback path, when to return an insufficient-evidence response, and when to temporarily refuse service. Every degraded mode must preserve ACLs, source citations, grounded-answer rules, and data boundaries. An answer produced during a dependency outage must still meet the same verification standards as a normal answer.

This lesson builds a runbook for three primary failure points: the vector store, the reranker, and the generation model. It covers error classification, timeouts, bounded retries, exponential backoff, circuit breakers, bulkheads, fallbacks, health/readiness, operational observability, recovery, and fault-injection testing. The Spring AI, Spring Boot, Spring Cloud CircuitBreaker, and Resilience4j examples serve as configuration templates to adapt to your deployed providers, vector database, and library versions.

## 1. Distinguishing Three Failure Domains in a RAG Pipeline

A RAG request typically passes through three critical dependencies:

```mermaid
flowchart LR
    A[User request] --> B[Query preparation]
    B --> C[Vector store]
    C --> D[Candidate documents]
    D --> E[Reranker]
    E --> F[Selected evidence]
    F --> G[Generation model]
    G --> H[Validated answer and citations]
```

Each dependency has a different impact on quality and availability.

| Dependency | Role | When disconnected | Primary risk |
|---|---|---|---|
| Vector store | Find chunks and metadata for a query | No fresh evidence from the vector store | Model may answer without grounding if the pipeline still calls generation |
| Reranker | Re-rank candidates by relevance | Optimal post-retrieval ordering cannot be determined | Noisy candidates may enter context or context quality drops |
| Generation model | Synthesize evidence into an answer | Unable to generate new answers | Excessive retries increase latency, cost, or duplicate streamed content |

A failing dependency does not mean the entire application must halt. However, degraded mode may only be enabled if an alternative path still satisfies mandatory requirements. For example, a failing vector store can fail over to an independent lexical index enforcing the same ACLs; however, if no trustworthy evidence source remains, the system must abstain rather than asking the model to answer from its internal knowledge.

### 1.1. A Dependency Outage Differs from Empty Results

Distinguish between:

- **Empty result:** the query completed normally, but no matching document exists.
- **Timeout:** the dependency did not respond within the deadline.
- **Connection failure:** DNS, TCP, TLS, connection pool, or endpoint cannot connect.
- **Rate limit / quota:** the provider rejected the call due to exceeding rate or quota limits.
- **Server error:** the dependency returned 5xx or a transient internal error.
- **Configuration/authentication error:** wrong credentials, missing permissions, wrong endpoint, or incompatible schema.
- **Data/index error:** collection does not exist, index is not ready, embedding dimensions mismatch, or data is corrupted.

An empty result is a business outcome. Timeouts and connection failures are infrastructure failures. Never catch an exception and convert it into `List.of()`, because dashboards will report "no data" while the vector store is actually unreachable.

### 1.2. Distinguishing Transient Errors from Non-Self-Healing Errors

| Error type | Examples | Usually appropriate action |
|---|---|---|
| Transient | Connection reset, brief timeout, 502/503, 429 with `Retry-After` | Bounded retry, backoff, circuit breaker |
| Self-healing with wait | Provider overloaded, time-window quota | Honor `Retry-After`, rate limiter, queue, or fallback |
| Configuration error | Wrong API key, wrong endpoint, expired TLS certificate | Stop retrying fast, alert, and fix configuration |
| Request error | Invalid query, bad schema, payload too large | Do not retry the same request; fix input or contract |
| Data error | Vector dimension mismatch, wrong collection | Quarantine request/record, investigate index and mapping |
| Empty result | No matching chunks | Handle per insufficient-evidence policy; do not open circuit breaker |

Circuit breakers should only count failures reflecting an unhealthy dependency. A valid query returning empty results is not a failure. Authorization or validation errors also should not trip a breaker if they do not reflect dependency health.

## 2. Setting Serving Goals and Time Budgets

Before choosing timeouts or retry counts, define the maximum time a single request is allowed to spend. If each dependency retries independently without knowing the overall request deadline, total duration can far exceed what the user will wait.

Example budget for a synchronous request:

| Stage | Illustrative budget |
|---|---:|
| Query preparation and policy | 150 ms |
| Vector retrieval | 800 ms |
| Reranking | 500 ms |
| Context assembly and validation | 250 ms |
| Generation | 5,000 ms |
| Response validation and serialization | 300 ms |
| Network/queue reserve | 1,000 ms |
| Total target | 8,000 ms |

These are illustrative budget allocations, not universal defaults for every provider. Measure p50, p95, and p99 on real workloads and set deadlines aligned with product SLOs.

### 2.1. Timeouts Must Fit Within the Overall Deadline

A request with an 8-second deadline cannot spend 8 seconds on vector search and then keep waiting on the model. Each stage needs a timeout smaller than the remaining budget. When retrying, include backoff wait times and prior attempts.

If a request has 1 second remaining while generation requires at least 4 seconds, do not start generation. Return the defined fallback or a temporarily unavailable status.

### 2.2. Distinguishing Connect Timeout, Read Timeout, and Overall Timeout

- **Connect timeout:** bounds the time to establish a TCP/TLS connection.
- **Read/response timeout:** bounds the time waiting for data from the dependency after connecting.
- **Overall operation timeout:** bounds total duration of one invocation, including internal client steps.
- **Request deadline:** bounds total elapsed time from receiving the request to completing the response.

Configuring only a read timeout without bounding connect or total request time can hold threads indefinitely. For streaming, add an idle timeout and rules for handling a stalled stream.

### 2.3. SLOs Must Measure Both Availability and Quality

A request returning HTTP 200 with an ungrounded answer should not count as a full success. Separate these metrics:

- Availability: requests completed within deadline.
- Dependency availability: whether the vector store, reranker, and model respond.
- Grounded-answer rate: answers backed by sufficient supporting evidence.
- Valid citation rate: citations pointing accurately to the request's evidence.
- Degraded-response rate: requests served via fallback.
- Abstention rate: requests returning insufficient evidence or temporarily unavailable.
- Cost per successful answer: cost of requests completed at acceptable quality.

Do not inflate availability by turning every failure into a confident answer. Degraded states must be explicitly recorded so users and operators understand response limitations.

## 3. Resilience Principles

A well-operated configuration combines multiple mechanisms, each solving a distinct problem:

| Mechanism | Purpose | What to avoid |
|---|---|---|
| Timeout | Prevent requests from waiting forever | Timeouts larger than the overall deadline |
| Retry | Reattempt transient failures | Retrying config errors or retrying infinitely |
| Exponential backoff + jitter | Space out retry attempts | Multiple instances retrying in lockstep |
| Circuit breaker | Stop calling a failing dependency | Tripping on empty results or user errors |
| Bulkhead | Isolate resources per dependency | One slow provider exhausting all threads/connections |
| Rate limiter | Keep requests within provider quota | Funneling rejected requests into a retry storm |
| Fallback | Switch to a verified alternative path | Dropping ACLs or grounded-answer policies |
| Cache | Reduce dependency reliance when appropriate | Serving stale evidence without checking permissions/version |
| Queue | Decouple work not needing immediate answers | Marking work complete before durable persistence |

Not every dependency needs identical settings. The vector store might use a short timeout and one retry; the generation model might need a longer timeout, separate quota, and failover to a secondary provider; the reranker might allow bypassing in degraded mode.

## 4. Bounded Retries and Exponential Backoff

Retries are appropriate when failures are likely transient and the operation can be re-executed safely. For example, vector similarity search and reranking are typically non-mutating reads. However, calling a generation model can incur cost per attempt, and a streaming request may have already sent partial content to the user before failing.

### 4.1. Retry Only Selected Error Types

| Error | Retry? | Rationale |
|---|---|---|
| Connection reset before receiving response | Yes, bounded | Transient network error |
| Timeout before receiving result | Possibly, if deadline remains | Must cap total attempts and avoid duplicate work |
| HTTP 429 | Per `Retry-After`/quota policy | Immediate retry worsens overload |
| HTTP 502/503/504 | Usually yes, bounded | Often transient gateway or service error |
| HTTP 400/401/403 | No | Input, permissions, or configuration must be fixed |
| HTTP 404 collection/model | Do not retry continuously | Wrong endpoint or unprovisioned resource |
| Empty vector result | No | Valid business outcome |
| Reranker returns valid empty list | No | Not a connectivity failure |
| Model refusal/content filter | Do not retry to evade refusal | Must respect provider policy |

HTTP status codes alone are not always sufficient for classification. Providers may signal quota exhaustion with 429 or a custom code. Consult the provider's documentation for error codes and headers, then map them to internal error classes.

### 4.2. Exponential Backoff

Backoff increases wait time after each failure. A simple formula:

\[
delay_n = \min(delay_{max}, delay_{initial} \times multiplier^{n-1})
\]

Example with `initial=200 ms`, `multiplier=2`, `max=1.5 s`:

| Wait turn | Wait duration before jitter |
|---|---:|
| Before attempt 2 | 200 ms |
| Before attempt 3 | 400 ms |
| Before attempt 4 | 800 ms |
| Subsequent waits | Up to 1,500 ms |

Jitter adds randomness so instances do not retry at the exact same instant. For HTTP 429, if the provider returns `Retry-After`, treat that header as the primary pacing signal while still honoring the request deadline.

### 4.3. Avoiding Nested Retries

A request can be retried across multiple layers:

- Provider SDK.
- Spring AI model integration.
- Spring Cloud CircuitBreaker or Resilience4j.
- HTTP client.
- Application service.
- API gateway or job runner.

If every layer allows three attempts, actual call count can multiply across layers. Create a retry ownership table per dependency and assign one primary layer. Record actual attempt counts, not just application-layer config.

### 4.4. Spring AI Retries Depend on the Model Integration

Spring AI 2.1.0 supports retries for several model integrations; each integration may use Spring AI's `RetryTemplate` or the provider SDK's retry mechanism. Therefore, never assume `spring.ai.retry.*` governs every provider.

Before changing settings, check the retry documentation for your exact model integration and confirm:

- Who owns retries: Spring AI or the SDK.
- Which exception types are retried.
- Whether attempt count includes the initial call or only retries.
- Whether the provider handles 429 and `Retry-After` internally.
- Whether streaming shares the same retry policy as non-streaming.
- Whether retries breach request deadlines or double costs.

A shorter example configuration for integrations that actually use `spring.ai.retry`:

```yaml
spring:
  ai:
    retry:
      max-attempts: 3
      backoff:
        initial-interval: 200ms
        multiplier: 2
        max-interval: 1500ms
```

This is an illustrative configuration. Verify property names and semantics in your specific provider's documentation; this property does not override retry settings in SDKs that manage retries themselves.

In Spring AI 2.1.0 retry documentation, `spring.ai.retry.max-attempts` is described as the number of retries after the initial call; the default value of 10 can result in up to 11 total calls. The property name can easily mislead readers into assuming total attempts. Therefore, when setting a small value like the example above, calculate total calls according to your integration's semantics and verify actual attempt counts in traces. Documentation also notes that OpenAI uses the Java SDK's retry with its own properties and Anthropic uses SDK retries; other providers may differ.

### 4.5. Caution When Retrying Generation

Generation can consume tokens and incur charges on every attempt. If the provider processed a request but the response dropped in transit, retrying can trigger a second generation. For streams that have already emitted partial content, never automatically restart and append new output onto old output, as users may receive duplicated or contradictory text.

Operational rules:

- Only retry generation when no content has been flushed to the client yet or the protocol provides a verified resume/idempotency mechanism.
- Cap attempt counts and total token/cost budgets.
- Keep the evidence snapshot and prompt version constant across retry attempts.
- Never retry refusals or content-filter responses hoping for a more permissive outcome.
- If failing over to another model, re-run schema validation, citation validation, and guardrails.
- Record the final model/provider that produced the response.

## 5. Circuit Breakers to Prevent Cascading Failures

A circuit breaker tracks dependency call outcomes and has three standard states:

| State | Behavior |
|---|---|
| `CLOSED` | Allows requests through; records successes and failures. |
| `OPEN` | Temporarily blocks requests; returns fallback or controlled error. |
| `HALF_OPEN` | Allows a limited number of probes to retest the dependency. |

When failure rate or slow-call rate exceeds thresholds over an observation window with enough minimum samples, the breaker transitions to OPEN. After a wait duration, it moves to HALF_OPEN to probe recovery. If enough probes succeed, the breaker closes; if they fail, it reopens.

### 5.1. Dedicated Breaker per Dependency

Do not share a single breaker across the entire pipeline. Separate at least:

- `vectorStore`: vector database queries.
- `reranker`: rerank service or model calls.
- `generationPrimary`: primary generation model.
- `generationSecondary`: backup model if configured.
- `embeddingProvider`: ingestion or query embeddings if separate from the vector store dependency.

That way, a reranker failure does not open the generation breaker; a vector store failure does not degrade health of unrelated services. Each breaker gets its own timeout, failure predicate, sliding window, and recovery policy.

### 5.2. Do Not Record Empty Results as Breaker Failures

For instance, a vector store returning an empty list is not a failure. Treating empty results as failures means a burst of out-of-scope queries could trip the breaker even though the database is healthy.

Conversely, timeouts, connection refused, or 5xx responses should count as dependency failures per policy. Credential or permission 401/403 errors may warrant configuration alerts and tripping the breaker sooner, but should not be retried continuously.

### 5.3. Avoiding Overly Sensitive Breakers

If `minimumNumberOfCalls` is too low, a few startup errors can trip the breaker. If the window is too large, the system keeps sending requests to a broken dependency before reacting. Balance settings according to traffic and blast radius.

Do not trip a breaker on a single timeout under low traffic unless that is an explicit policy for a critical dependency. Use slow-call thresholds when latency degrades before error rates spike.

### 5.4. Circuit Breakers Do Not Replace Timeouts

A breaker does not interrupt an already-hanging request if the calling layer lacks an appropriate timeout. Timeouts bound individual calls; breakers decide whether subsequent calls are permitted. Both are required.

## 6. Bulkheads and Concurrency Limits

One slow dependency can exhaust all threads, connections, or queue slots. Bulkheads partition resources into isolated pools so trouble in one service does not stall every request.

Example:

| Pool | Illustrative limit | Rationale |
|---|---:|---|
| Vector store calls | 30 concurrent | Avoid exhausting database connection pools |
| Reranker calls | 12 concurrent | Rerankers often consume dedicated CPU/GPU |
| Primary generation | 20 concurrent | Respect quota and connection limits |
| Secondary generation | 5 concurrent | Prevent failover from overloading backup model |
| Health probes | 2 concurrent | Keep health checks from competing with primary traffic |

Actual limits must reflect backend capacity, thread pools, connection pools, and provider quotas. If wait queues grow too long, requests may miss deadlines before even starting. A bulkhead with a bounded queue or `maxWaitDuration=0` fails fast to protect the system.

### 6.1. Separating Connection Pools and Executors

If the vector store, reranker, and generation share a single HTTP connection pool or executor, one slow dependency can occupy all slots. Use dedicated pools where libraries and topology permit. Monitor active calls, pending queues, rejected calls, and pool saturation.

### 6.2. A Bulkhead Is Not a Rate Limiter

Bulkheads limit concurrent requests. Rate limiters limit request rates over time windows. Providers may enforce quotas in requests/second or tokens/minute; in those cases, combine rate limiters and token budgets with bulkheads.

## 7. Configuring Resilience with Spring Cloud CircuitBreaker and Resilience4j

Spring Cloud CircuitBreaker provides adapters for Resilience4j. For blocking applications, the usual starter is `spring-cloud-starter-circuitbreaker-resilience4j`; for reactive applications, use the corresponding Reactor starter. Choose a Spring Cloud release train compatible with your Spring Boot version.

Illustrative configuration example:

```yaml
resilience4j:
  circuitbreaker:
    instances:
      vectorStore:
        slidingWindowType: COUNT_BASED
        slidingWindowSize: 20
        minimumNumberOfCalls: 10
        failureRateThreshold: 50
        waitDurationInOpenState: 20s
        permittedNumberOfCallsInHalfOpenState: 3
      reranker:
        slidingWindowType: TIME_BASED
        slidingWindowSize: 30
        minimumNumberOfCalls: 8
        failureRateThreshold: 50
        waitDurationInOpenState: 15s
        permittedNumberOfCallsInHalfOpenState: 2
      generationPrimary:
        slidingWindowType: COUNT_BASED
        slidingWindowSize: 20
        minimumNumberOfCalls: 10
        failureRateThreshold: 40
        waitDurationInOpenState: 30s
        permittedNumberOfCallsInHalfOpenState: 2
  timelimiter:
    instances:
      vectorStore:
        timeoutDuration: 900ms
        cancelRunningFuture: true
      reranker:
        timeoutDuration: 600ms
        cancelRunningFuture: true
      generationPrimary:
        timeoutDuration: 6s
        cancelRunningFuture: true
  bulkhead:
    instances:
      vectorStore:
        maxConcurrentCalls: 30
        maxWaitDuration: 0
      reranker:
        maxConcurrentCalls: 12
        maxWaitDuration: 0
      generationPrimary:
        maxConcurrentCalls: 20
        maxWaitDuration: 0
```

These values are illustrative starting points, not universal recommendations. `TimeLimiter` semantics depend on asynchronous execution and whether client/backend cancellation is supported. For blocking calls, HTTP client timeouts and application deadlines still must be configured properly.

### 7.1. Creating Per-Dependency Breakers

Example using Spring Cloud CircuitBreaker for a synchronous call:

```java
@Service
public class VectorSearchGateway {

    private final CircuitBreakerFactory<?, ?> circuitBreakerFactory;
    private final VectorStore vectorStore;

    public VectorSearchGateway(
            CircuitBreakerFactory<?, ?> circuitBreakerFactory,
            VectorStore vectorStore) {
        this.circuitBreakerFactory = circuitBreakerFactory;
        this.vectorStore = vectorStore;
    }

    public List<Document> search(SearchRequest request) {
        var breaker = circuitBreakerFactory.create("vectorStore");
        return breaker.run(
            () -> vectorStore.similaritySearch(request),
            error -> throwUnavailable(error)
        );
    }

    private List<Document> throwUnavailable(Throwable error) {
        throw new DependencyUnavailableException(
            "VECTOR_STORE_UNAVAILABLE", error
        );
    }
}
```

`CircuitBreakerFactory`, `VectorStore`, and `SearchRequest` are APIs/components from Spring Cloud CircuitBreaker and Spring AI; `DependencyUnavailableException` is an application-defined exception. The fallback deliberately throws an unavailable state so the orchestration layer can choose lexical fallback or abstention. Never return `List.of()` here, as doing so disguises an outage as empty results.

For reactive applications, use the reactive factory and `Mono`/`Flux` chains; never wrap a blocking call inside a reactive pipeline and assume timeouts can cancel the underlying work.

### 7.2. Retries and Circuit Breakers Need Explicit Ordering

Decorator order affects how breakers count failures:

- Placing the breaker inside retry observes every individual attempt.
- Placing the breaker outside retry observes the final outcome of the logical operation.

No single order fits every dependency. With multiple retries inside the breaker, transient failures may trip the breaker faster. With the breaker outside retry, a logical request may take longer before being recorded as a failure. Verify aspect order if using annotations and prefer functional composition when precise control is required.

Never retry `CallNotPermittedException` thrown by an OPEN breaker. Re-calling while the breaker is open cannot make the dependency healthier.

## 8. When the Vector Store Loses Connectivity

The vector store is typically the primary retrieval source. When unavailable, generation has no fresh evidence to synthesize. Follow this runbook sequence.

### 8.1. Detect and Isolate

Check:

- Error rate, timeouts, and latency of `query` operations.
- Vector store circuit breaker state.
- Connection pools, DNS, TLS, credentials, and network routes.
- Cluster health, primary/replicas, disk, memory, and index status.
- Failing request counts by backend and operation.
- Ingestion lag, queue depth, and most recent upsert/delete.

Distinguish a cluster-wide outage from an issue scoped to one collection, tenant, or partition. If only a single collection is failing, do not shift the entire system into degraded mode.

### 8.2. Choosing a Fallback Path

| Alternative path | Usable when | Mandatory conditions |
|---|---|---|
| Read replica or backup vector cluster | Replica data is fresh enough and shares schema | Verify lag, embedding version, ACLs, and collection mapping |
| Keyword/full-text index | Independent index remains healthy | Enforce identical tenant/ACL, version, and document status filters |
| Verified evidence cache | Cache exists per request/scope or strict query key | TTL, source version, and current permissions remain valid |
| No fallback available | All evidence sources unavailable | Return insufficient-evidence or temporarily unavailable status |

Never substitute model internal knowledge for vector retrieval in a product requiring grounded answers. Never query an unpartitioned store to "save" a request. Never serve another tenant's cache or an expired cache.

### 8.3. Cached Evidence Must Be Revalidated

Caching can cushion outages, but entries must store at least:

- Tenant/security scope.
- Query key or retrieval request identity.
- Evidence IDs and document versions.
- ACL/policy version or authorization epoch.
- Creation timestamp and TTL.
- Embedding/index version if it affects retrieval semantics.

Before using cached evidence, recheck current permissions and document status. If a document was revoked, reclassified, or expired, drop it from cache usage. Stale caches never justify bypassing ACLs.

### 8.4. When No Evidence Remains

If no vector store, replica, lexical index, or valid cache is available:

1. Never call the generation model with empty context to generate general-knowledge answers.
2. Return `TEMPORARILY_UNAVAILABLE` if retrieval is mandatory to serve the request.
3. Inform the user that sources cannot currently be retrieved rather than claiming no data exists.
4. Log the dependency outage and request correlation ID.
5. Allow the user to retry once the service recovers per client retry policy.

### 8.5. If the Vector Store Fails During Ingestion

Never mark a document as successfully indexed before the vector write is confirmed. Use a durable queue or outbox to retain ingestion events; persist checkpoints and `PENDING_INDEX` status. When the vector store recovers, workers reprocess using idempotency keys/document versions.

On upsert retries, operations must be idempotent by document/chunk ID and version. Route unprocessable records to a dead-letter queue after bounded attempts; never drop silently. Upon recovery, reconcile source record counts, embedded counts, upserted counts, and errors before marking the backlog cleared.

## 9. When the Reranker Loses Connectivity

The reranker improves candidate ordering but is usually not the sole evidence source. Therefore, a degraded mode can fall back to the initial retrieval ordering if evaluation has confirmed quality remains acceptable.

### 9.1. Degraded Mode

When the reranker breaker is OPEN:

1. Keep candidates that already passed ACLs and validation.
2. Use the similarity score ordering or lexical/hybrid rank from the retriever.
3. Apply thresholds calibrated specifically for non-reranked mode.
4. Reduce the number of chunks passed into context if needed to limit noise.
5. Record `retrieval_mode=WITHOUT_RERANKER` in internal traces/response metadata.
6. Continue citation validation and grounded-answer checks as normal.

Never treat vector similarity scores and reranker scores as the same scale. Never apply a reranker threshold to similarity scores or vice versa. Maintain separate configuration for degraded mode.

### 9.2. When Must the Reranker Not Be Bypassed?

Do not bypass the reranker if:

- The reranker is a mandatory step to filter sensitive or classified content before entering the model.
- Initial candidates contain heavy noise with no safe threshold.
- The reranker enforces business/policy ranking that similarity scores cannot replace.
- Evaluation shows bypassing the reranker drops citation support or answer quality below SLO.

In those cases, return temporarily unavailable or fail over to an evaluated backup reranker.

### 9.3. Failing Over to Another Reranker

If a backup reranker exists, verify:

- Compatible input schema and output score semantics.
- Model/version and thresholds calibrated separately.
- Data policies permit sending content to the backup endpoint.
- Sufficient latency budget remains.
- Output preserves document IDs and provenance metadata.

Never route data to another region/provider unless permitted by data policy. Never allow a fallback model broader data access than the primary reranker.

## 10. When the Generation Model Loses Connectivity

Generation is the final step producing the answer. If the model stops responding, the pipeline may hold valid evidence yet be unable to synthesize a complete answer.

### 10.1. Failing Over to a Backup Model

You can configure multiple `ChatModel` beans and build separate `ChatClient`s per model. Spring AI provides a portable API across providers, though structured output, tool calling, context windows, safety filters, and streaming capabilities vary by model.

Example creating two clients:

```java
@Configuration
class ChatClientConfiguration {

    @Bean("primaryChatClient")
    ChatClient primaryChatClient(
            @Qualifier("primaryChatModel") ChatModel model) {
        return ChatClient.builder(model).build();
    }

    @Bean("secondaryChatClient")
    ChatClient secondaryChatClient(
            @Qualifier("secondaryChatModel") ChatModel model) {
        return ChatClient.builder(model).build();
    }
}
```

Bean names `primaryChatModel` and `secondaryChatModel` depend on your application's provider configuration. During failover, keep the same question, evidence snapshot, system policy, and output contract; change only the model according to a tested routing policy.

### 10.2. Prerequisites Before Using a Backup Model

Verify the backup model:

- Is approved for this data classification and data residency region.
- Has a context window large enough for the current prompt.
- Supports required response format/structured output.
- Preserves citation IDs and output schema.
- Enforces equivalent tool, guardrail, and refusal policies.
- Has sufficient quota, concurrency, and latency budget.
- Has been evaluated for quality on the domain's gold set.

If prerequisites are not met, do not fail over automatically. A cheaper or faster model is not automatically a safe fallback.

### 10.3. Keep Full Validation After Failover

Responses from the backup model must pass the same checks as the primary model:

1. Parsing and schema validation.
2. Verification that claim/citation IDs belong to the request's evidence set.
3. Verification that claims are supported by evidence.
4. Status, abstention, and policy checks.
5. Sensitive content and tool result checks if applicable.
6. Recording the model/provider used and degraded mode flag.

Never skip evaluators or citation validation to save latency during failover. If insufficient time remains to complete validation, return an incomplete or unavailable status per the API contract.

### 10.4. When No Backup Model Exists

If the primary generation model fails and no valid backup model is available, you can:

- Return `TEMPORARILY_UNAVAILABLE`.
- If the product supports it, return the verified evidence/citation list with a notice that answer synthesis failed.
- Enqueue the task for asynchronous processing if the user consented to that workflow.
- Never fabricate an answer or serve a cached answer from a different evidence snapshot.

### 10.5. Handling Interrupted Streaming

If the stream has not emitted any chunks yet, the application may try a backup model if deadline and retry policy permit. If partial output has already been sent:

- Mark the stream incomplete; do not treat partial output as a complete answer.
- Never splice output from another model onto the middle of the previous answer without an explicit continuation protocol.
- Emit a terminal event or error status so the client knows the response was interrupted.
- If regenerating the full answer, start a fresh response with a new request/attempt ID.
- Never emit citations as verified before final validation completes.

For streaming APIs, align terminal event, cancellation, and retry semantics with the frontend. Never leave the client hanging indefinitely when the provider stops streaming.

## 11. Coordinating Fallbacks Across Dependencies

One failing dependency can affect another. For instance, vector store disconnect leaves the reranker with no input; do not call the reranker on an empty list. A reranker failure with a healthy vector store can use initial ranking. A generation failure does not mean retrieval must rerun.

| Situation | Action | What not to do |
|---|---|---|
| Vector store down, lexical index healthy | Switch to lexical search with same ACLs | Drop ACLs or fall back to model knowledge |
| Vector store down, replica lagging | Use replica only if lag fits freshness policy | Assume replicas are always in sync |
| Vector store down, valid cache | Revalidate ACL/version then use cache | Serve another tenant's or expired cache |
| Vector store down, no evidence remains | Return unavailable/insufficient per contract | Call generation with empty context |
| Reranker down, retrieval healthy | Use evaluated initial ranking | Apply reranker thresholds to vector scores |
| Reranker down, secondary reranker healthy | Fail over after schema/data-policy checks | Send data to unapproved providers |
| Primary generation down, secondary healthy | Fail over and run full validation | Skip guardrails or citation checks |
| Generation down, retrieval healthy | Return evidence or unavailable | Present raw candidates as a complete answer |
| Multiple dependencies down simultaneously | Use lowest safe degraded mode | Retry every dependency concurrently |

### 11.1. Avoiding Fallback Cascades

A fallback chain must not grow unbounded. For example:

```text
Primary vector store
  -> replica vector store
  -> lexical index
  -> verified evidence cache
  -> insufficient evidence
```

Cap total time and branch depth. If each fallback triggers additional service calls, latency and cost can surge quickly. Each branch must have its own circuit breaker, timeout, and telemetry.

### 11.2. Never Use Fallbacks to Bypass Policy

Every fallback path must enforce the exact same:

- Tenant isolation and document ACLs.
- Classification, retention, and source versions.
- Evidence provenance and citation mapping.
- Abstention rules when evidence is missing.
- Data residency and provider allowlists.
- Guardrails and tool permissions.

Fallbacks only change the execution path, never permissions or quality standards.

## 12. Health, Readiness, and Liveness During Dependency Outages

Spring Boot Actuator provides health endpoints and liveness/readiness health groups. Do not put every external dependency into liveness. If a shared vector database or model provider fails, having Kubernetes restart every pod cannot fix the dependency and can trigger cascading restarts.

### 12.1. Liveness Reflects Application Process Health

Liveness answers: is the process healthy enough to keep running? It should inspect internal application state, without directly depending on the vector store, reranker, or model provider.

### 12.2. Readiness Reflects Ability to Serve Traffic

Design readiness around serving modes:

- If the vector store is mandatory with no fallback, instances may become unready.
- If a lexical fallback or replica can still serve, instances can remain ready in degraded mode.
- If the primary generation provider fails while the backup model is healthy, readiness can stay ready.
- If all generation options are unavailable and the API cannot return any useful response, mark unready per policy.

Do not tie readiness to non-essential dependencies when circuit breakers/fallbacks allow continued serving. If all instances go unready at once, load balancers stop routing traffic and users receive generic proxy errors instead of structured HTTP responses.

### 12.3. Selectively Exposing Health Groups

Example:

```yaml
management:
  endpoint:
    health:
      probes:
        enabled: true
      group:
        readiness:
          include: readinessState,ragServingCapability
```

`ragServingCapability` is an application-defined custom health contributor. It reflects aggregate serving capability per policy and need not fail merely because one breaker is OPEN while a fallback remains operational. Protect Actuator endpoints with network policies and authentication; never expose internal endpoints, providers, or configs to unauthorized callers.

### 12.4. Health Checks Must Not Generate Heavy Load

Do not run a full generation prompt every few seconds from every pod to probe a model. Health probes should be lightweight, short-timeout, and rate-limited. Use provider status endpoints or scheduled synthetic probes protected by rate limiters and circuit breakers.

## 13. Observability for Outages and Degraded Modes

Spring AI 2.1.0 provides metrics/tracing for `ChatClient`, `ChatModel`, `EmbeddingModel`, `VectorStore`, and advisors. Applications must add metrics for breakers, fallbacks, and degraded modes to reveal which path is serving users.

### 13.1. Metrics to Monitor

| Metric | Meaning |
|---|---|
| Dependency call count | Calls to vector store, reranker, and each model |
| Dependency latency | p50/p95/p99 by operation |
| Error rate | Timeouts, connection failures, 429, 5xx, and config errors |
| Retry count | Extra attempts and total attempts/request |
| Circuit state | OPEN/CLOSED/HALF_OPEN per dependency |
| Bulkhead rejection | Requests rejected due to exhausted concurrency/queue |
| Fallback count | Requests routed to replica, lexical, cache, or backup model |
| Degraded response rate | Share of requests served in degraded mode |
| Empty evidence rate | Requests lacking evidence after retrieval/selection |
| Generation token/cost | Input/output tokens and cost per provider/model |
| Queue depth/age | Ingestion backlog or queued async tasks |

Keep metric labels low-cardinality: `dependency`, `operation`, `error_class`, `fallback_mode`, `outcome`, and `model_tier` from finite sets. Never attach raw queries, user IDs, tenant IDs, document IDs, or exception messages as metric labels.

### 13.2. Per-Request Traces

Traces should show:

- Vector search attempts and latency.
- Breaker state and timeout outcomes.
- Selected fallback strategy.
- Candidate and selected counts.
- Reranker call or skip reason.
- Generation provider/model used.
- Retry count and total duration.
- Citation/evaluation outcome.

Do not log prompts or document content by default. Spring AI disables exporting prompt/completion and vector response content by default since they may hold private data; enable content logging only in controlled, time-bounded investigations.

### 13.3. Alerts Driven by User Impact

Alerts should focus on:

- Circuit breakers repeatedly opening or rising dependency call failures.
- Fallback rate exceeding baseline.
- Request timeouts or 5xx exceeding SLO.
- Secondary model approaching quota.
- Degraded mode lasting beyond allowed thresholds.
- Queue age or ingestion lag breaching freshness thresholds.
- Rising citation validation failures or falling grounded-answer rates.
- Rising bulkhead rejections due to slow dependencies.

Do not alert on a single valid empty result. Alerts must reflect rates, sustained duration, and user impact.

## 14. Runbook When the Vector Store Loses Connectivity

The runbook below guides operators in order, avoiding actions that widen the incident.

### Step 1: Confirm the Incident

- Check vector operation error rates and latency.
- Identify affected collections/clusters/regions.
- Check DNS, TLS, credentials, connection pools, and network routes.
- Inspect breaker states and bulkhead rejections.
- Distinguish query outages from ingestion/upsert outages.

### Step 2: Stabilize the Application

- Let breakers block new calls if the dependency is failing.
- Stop retries exceeding budgets.
- Do not restart all application instances merely because an external database is down.
- Keep independent dependencies serving if healthy.
- If fallback exists, activate only tested modes and record degraded state.

### Step 3: Select Serving Path

- Prefer a replica with verified freshness and ACLs.
- If no replica exists, use a lexical index or policy-valid cache.
- If no valid evidence exists, return temporarily unavailable/insufficient status.
- Never call the generation model with empty context to fabricate an answer.

### Step 4: Investigate and Remediate

- Inspect cluster health, disk, memory, indexes, connection limits, and server logs.
- Check metadata schemas, vector dimensions, and embedding versions.
- Restore network/credentials/configs or fail over traffic per DBA/platform procedures.
- For data corruption, quarantine affected collections/records and plan reindexing.

### Step 5: Controlled Recovery

- Wait for breakers to enter HALF_OPEN or run bounded internal probes.
- Execute synthetic queries using non-sensitive test data.
- Verify queries, metadata filters, and ACL enforcement work.
- Inspect ingestion backlog and index freshness.
- Ramp traffic gradually while monitoring latency/error rates.
- Disable fallback only after primary stability holds across an observation window.

### Step 6: Close the Incident

- Record start/end times, root cause, and blast radius.
- Record degraded, unavailable, and timed-out request counts.
- Verify whether caches/replicas produced stale answers.
- Reconcile unfinished ingestion events.
- File action items for missing timeouts, capacity, alerts, or runbooks.

## 15. Runbook When the Reranker Loses Connectivity

### Step 1: Confirm the Failure

- Check reranker latency, timeouts, 429/5xx, and breaker state.
- Pinpoint whether the issue lies in the model server, network, GPU capacity, or input schema.
- Check candidate counts and batch sizes.
- Determine whether errors affect one model/version or the whole service.

### Step 2: Select Degraded Mode

- If evaluated, switch to initial retriever ranking.
- Apply thresholds tuned specifically for non-reranked mode.
- Reduce `topK`/context size if needed to limit noise, without altering ACLs.
- If the reranker is a mandatory policy layer, do not bypass; return unavailable or fail over to an approved reranker.

### Step 3: Recover

- Check model endpoints, GPU memory, queues, and concurrency.
- Warm up models if cold starts caused failures.
- Run input/output schema tests and ranking sanity cases.
- Close breakers after successful probes.
- Re-enable the reranker across incremental traffic steps.
- Compare citation support and answer quality before and after recovery.

## 16. Runbook When the Generation Model Loses Connectivity

### Step 1: Classify the Provider Error

- 429/quota: inspect `Retry-After`, requests/minute, tokens/minute, and per-model quotas.
- 5xx: check status pages, regions, and provider gateways.
- Timeout: inspect queue times, prompt sizes, output limits, and networking.
- 401/403: check credentials, scopes, billing, or access policies; do not keep retrying.
- Content filter/refusal: preserve the refusal outcome; do not treat as an outage.
- Streaming disconnect: determine how many chunks already reached the client.

### Step 2: Decide on Failover

- If an approved secondary model has remaining quota, reuse the same evidence snapshot.
- Verify data residency, provider policies, schemas, and context windows.
- Disable or restrict tool calling if the secondary model lacks equivalent capabilities.
- Run structured output, citation validation, and evaluators as normal.
- If no valid secondary model exists, return unavailable or enqueue per published workflow.

### Step 3: Control Cost and Retries

- Audit retry configuration across SDK, Spring AI, and application layers.
- Disable overlapping retries if the provider already retries.
- Never retry streaming requests after partial output has already flushed.
- Enforce per-request token/cost budgets.
- Monitor secondary provider quotas to avoid overloading a backup dependency near capacity.

### Step 4: Recover

- Check provider status and quotas.
- Run synthetic requests with prompts containing no real user data.
- Verify response schemas, finish reasons, and citation validation.
- Shift traffic back to primary via canary or gradual ramp.
- Keep secondary ready while avoiding exceeding its capacity.

## 17. Handling Ingestion and Data During Outages

A vector store outage can impact both queries and ingestion. Keep separate state machines for the two flows.

### 17.1. Never Mark Ingestion Complete Prematurely

Safe workflow:

```mermaid
flowchart TD
    A[Source changed] --> B[Persist ingestion event]
    B --> C[Parse and chunk]
    C --> D[Generate embeddings]
    D --> E[Vector upsert]
    E -->|Acknowledged| F[Mark indexed version]
    E -->|Unavailable| G[Retry queue with bounded backoff]
    G --> H{Attempts exhausted?}
    H -->|No| E
    H -->|Yes| I[Dead-letter and alert]
```

Never delete an event before the vector store confirms the upsert. Use idempotency keys based on source/document/version/chunk so replays never create duplicate records. When a source updates to a newer version while backlog sits in the queue, workers must obey version ordering so older versions never overwrite newer ones.

### 17.2. Verify Freshness Upon Recovery

After an outage, reconcile:

- Events received.
- Events pending.
- Events in dead-letter queues.
- Documents/chunks embedded.
- Documents/chunks successfully upserted.
- Latest source versions vs. versions in the index.
- Whether delete/revoke events were applied.

Never declare the knowledge base synchronized merely because health endpoints report UP. Verify actual data and freshness lag.

### 17.3. Embedding Providers Can Also Build Backlogs

If the embedding provider fails during ingestion, hold source events in pending state and retry under a dedicated policy. Never upsert vectors with empty embeddings or mismatched dimensions. Classify query embedding failures separately from vector database outages; a healthy database cannot complete retrieval if query embeddings cannot be generated.

## 18. Recovering Circuit Breakers and Restoring Traffic

When a dependency reports healthy again, do not close every breaker and shift all traffic immediately.

Procedure:

1. Check dependency health/status with lightweight probes.
2. Allow breakers to enter HALF_OPEN or admit controlled probes.
3. Send synthetic requests with non-sensitive test data.
4. Confirm latency, error rate, and response schemas.
5. For the vector store, verify filters, collections, vector dimensions, and freshness.
6. For the reranker, verify ranking sanity and score semantics.
7. For generation, verify token usage, structured outputs, refusal handling, and citation validation.
8. Ramp concurrency/traffic gradually.
9. Watch fallback rates drop and primary success rates rise.
10. Turn off degraded mode only after clearing a stability window.

If a dependency recovers and fails again, breakers should reopen. Never force-close a breaker manually before understanding root cause. Manual resets should be restricted to authorized operators and audited.

## 19. Testing Fault Injection and Chaos Scenarios

Runbooks cannot be verified merely by reading config files. Actively inject faults in test/staging environments and verify pipeline responses.

| Dependency | Fault injection | Expected outcome |
|---|---|---|
| Vector store | Connection refused | Bounded retries, breaker opens, fallback or unavailable |
| Vector store | Slow response past timeout | Request completes within deadline; no thread leaks |
| Vector store | Returns empty list | Empty outcome, breaker stays closed |
| Vector store | 401/403 | No retry storm; credential/permission alert |
| Vector store | Replica lag | Fallback rejected if exceeding freshness policy |
| Reranker | Timeout/503 | Bypassed only if degraded mode is approved |
| Reranker | Malformed output schema | Fails validation; broken scores never used silently |
| Generation | 429 with Retry-After | Honors policy wait or fails over within deadline |
| Generation | 5xx/connection reset | Bounded retries or secondary model |
| Generation | Streaming disconnect after first chunk | New output never spliced onto old response |
| Generation | Refusal/content filter | Preserves refusal, does not retry to evade policy |
| Multiple dependencies | Vector and model fail together | No fallback cascade or retry storm |
| Bulkhead | Concurrency exceeded | Fails fast without exhausting shared resources |

### 19.1. Testing Timeouts and Retry Budgets

With a fake server or mock, configure a dependency to respond slowly. Verify:

- Attempt count does not exceed configuration.
- Total duration does not exceed request deadline plus allowed tolerance.
- Backoff executes properly.
- Non-transient 4xx errors are not retried.
- No retries occur while breaker is OPEN.
- Request cancellation releases resources if supported by the client.

### 19.2. Testing Breaker States

Send enough failures to transition the breaker to OPEN, then confirm subsequent calls are blocked and fallbacks run. After the wait duration, confirm only bounded probes run in HALF_OPEN. Verify successes close the breaker and failures reopen it.

Never rely on long sleeps in unit tests. Use clock/time abstractions or short test configurations if supported by the library.

### 19.3. Testing Fallbacks Do Not Leak Data

Create two tenants with separate evidence. When the primary vector store goes down and lexical fallback activates, verify:

- Tenant filters propagate to the fallback.
- Citation IDs belong to the request's evidence set.
- Cache keys include security scope.
- Backup models receive no out-of-scope data.
- Logs contain no document bodies or tokens.

### 19.4. Testing Quality in Degraded Mode

Run the gold set in two modes: normal and degraded. Compare:

- Retrieval recall/precision.
- Citation coverage and citation support.
- Grounded-answer rate.
- Abstention rate.
- Latency and cost.
- Rate of responses rejected by validation.

If degraded mode lowers quality below acceptable thresholds, do not enable it automatically for live traffic. Reduce feature scope or return unavailable.

## 20. Operational Decision Table

| Dependency | Primary state | Allowed fallback | Final response |
|---|---|---|---|
| Vector store | Healthy | Normal vector retrieval | Answer grounded in selected evidence |
| Vector store | Unavailable, fresh replica | Replica with same ACL/version | Answer, internally flagged degraded |
| Vector store | Unavailable, fresh lexical index | Keyword/hybrid fallback with same ACL | Answer grounded in fallback evidence |
| Vector store | Unavailable, valid cache | Revalidated cache | Answer from cached evidence, freshness noted |
| Vector store | Unavailable, no evidence | None | `TEMPORARILY_UNAVAILABLE` or `INSUFFICIENT_EVIDENCE` per API contract |
| Reranker | Unavailable, good vector candidates | Evaluated initial ranking | Degraded answer, citations still validated |
| Reranker | Unavailable, unsafe initial ranking | None | Unavailable or backup reranker |
| Generation | Primary unavailable, secondary approved | Secondary model under same policy | Answer after full validation |
| Generation | All models unavailable | Evidence-only response or queue | Unavailable; never fabricate answers |

`INSUFFICIENT_EVIDENCE` means retrieval completed yet lacked enough evidence. `TEMPORARILY_UNAVAILABLE` means a dependency prevented completing the current task. These two states should not be merged because users act on them differently.

## 21. Common Issues and Fixes

| Symptom | Possible cause | Remediation |
|---|---|---|
| Minor outage makes requests hang | Large timeouts or unbounded retries | Set per-stage timeouts and overall deadline |
| Provider overload worsens after retries | Synchronized retries without jitter | Backoff, jitter, honor Retry-After, and rate limit |
| Breaker opens while vector store is healthy | Empty results or input errors counted as failures | Separate business outcomes from dependency failures |
| Breaker never opens when dependency hangs | Missing timeout or wrong failure predicate | Configure timeouts and record slow calls/failures properly |
| Reranker outage stops whole pipeline | No degraded mode configured | Fall back to evaluated initial ranking |
| Backup model returns invalid output | Different schema/capabilities | Run identical schema, citation, and evaluator checks |
| Secondary provider overloads on failover | No dedicated quota/bulkhead | Cap concurrency and failover rate |
| Stream repeats sentences or citations | Retried after emitting partial output | Never splice streams; emit terminal event or fresh response |
| Auth errors retried endlessly | Overly broad retry predicate | Exclude non-transient 4xx and fire configuration alert |
| App restarts when vector store goes down | Liveness depends on external health | Keep liveness internal, readiness reflects degraded capability |
| Cache returns stale evidence | Skipped ACL/version/TTL revalidation | Check current policy and freshness before use |
| Ingestion loses documents after outage | Event deleted before upsert confirmed | Durable queue, checkpoints, idempotency, and DLQ |
| Dashboard reports empty on backend timeout | Exceptions swallowed into empty lists | Distinguish `EMPTY` from `DEPENDENCY_ERROR` |
| Threads exhausted when reranker slows | No dedicated bulkhead/pool | Cap concurrency with bounded queues |

## 22. Pre-Incident Preparation Checklist

Before deploying to production, operations teams need:

1. Inventory of dependencies, endpoints, owners, quotas, and data classifications.
2. Timeouts and retry budgets per dependency.
3. Dedicated circuit breakers and bulkheads for vector store, reranker, and each model.
4. Approved fallback decision table.
5. Health/readiness policies that avoid restart cascades.
6. Dashboards, alerts, and traces for dependency states/fallback modes.
7. Runbooks for restoring credentials, networking, clusters, indexes, and provider quotas.
8. Ingestion queue/checkpoint/DLQ mechanisms when vector writes are interrupted.
9. Gold set evaluating degraded mode.
10. Fault-injection tests and scheduled outage drills.

Do not wait until a provider disconnects to decide whether a second model can be used. Fallbacks must be tested and approved for data compliance, capacity, and quality before enabling automatic failover.

## 23. Hands-On Exercise

Suppose SPRING_AI_RAG uses a primary vector store, a reranker service, and a primary chat model. The system also has an independent lexical index and an approved backup chat model. During peak hours, the vector store times out, the reranker starts returning 503, and the primary chat model returns 429.

Implement:

1. Draw the dependency graph and identify the failure domains of the three services.
2. Set an overall request deadline and per-stage timeouts for vector search, reranker, and generation.
3. Define which errors are retried, attempt counts, and backoff/jitter.
4. Configure separate circuit breakers and bulkheads per dependency.
5. Design vector fallback to the lexical index enforcing identical tenant/ACL and freshness policies.
6. Design degraded mode bypassing the reranker only when initial ranking has been evaluated.
7. Design failover from primary to backup model preserving the evidence snapshot and output validation.
8. Define the response when neither vector nor lexical index yields evidence.
9. Define how to handle streaming generation disconnecting after emitting partial output.
10. Write tests for OPEN/HALF_OPEN breaker states and retries staying within deadline.
11. Write fault-injection tests for timeouts, 429, 503, connection resets, and auth failures.
12. Verify liveness/readiness do not trigger restart cascades when a shared dependency goes down.
13. Build dashboards for fallback rate, degraded response rate, dependency latency, and circuit states.
14. Rehearse recovery, checking ingestion backlog, cache freshness, and citation validity.

The exercise passes when the system never retries infinitely, never sends empty context to generation, never bypasses ACL/citation checks, never uses unapproved backup models, and recovers back to primary through a controlled workflow.

## Conclusion

When the vector store, reranker, or generation model loses connectivity, SPRING_AI_RAG must react per failure domain. Timeouts bound individual calls; bounded retries and backoff absorb transient errors; circuit breakers stop calling failing dependencies; bulkheads protect shared resources across branches. The vector store can fail over to a replica, lexical index, or revalidated cache; the reranker can be bypassed if that degraded mode has been evaluated; generation can fail over to an approved model while rerunning full validation. When no valid evidence or model remains, the system returns insufficient-evidence or temporarily unavailable status. Liveness remains independent of external services, readiness reflects actual serving capability, and runbooks cover post-outage recovery of indexes, backlogs, and answer quality.

## References

- [Spring AI 2.1.0 Reference: Retry](https://docs.spring.io/spring-ai/reference/resilience/retry.html)
- [Spring AI 2.1.0 Reference: Observability](https://docs.spring.io/spring-ai/reference/observability/index.html)
- [Spring AI 2.1.0 Reference: ChatClient API](https://docs.spring.io/spring-ai/reference/api/chatclient.html)
- [Spring Cloud CircuitBreaker: Resilience4j](https://docs.spring.io/spring-cloud-circuitbreaker/reference/spring-cloud-circuitbreaker-resilience4j.html)
- [Spring Cloud CircuitBreaker: Bulkhead Support](https://docs.spring.io/spring-cloud-circuitbreaker/reference/spring-cloud-circuitbreaker-resilience4j/bulkhead-pattern-supporting.html)
- [Resilience4j: CircuitBreaker](https://resilience4j.readme.io/docs/circuitbreaker)
- [Resilience4j: Retry](https://resilience4j.readme.io/docs/retry)
- [Spring Boot 4.2 Reference: Actuator Endpoints and Kubernetes Probes](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html)
