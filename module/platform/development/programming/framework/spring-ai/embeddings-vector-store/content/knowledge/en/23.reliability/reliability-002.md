# Bounded Retries, Backoff, and Respecting Provider Quotas

In an embedding generation pipeline, network errors, timeouts, temporary overload, or HTTP `429` responses can cause an ingestion batch to fail even when the input data is valid. Retrying immediately often makes matters worse: multiple workers retrying simultaneously create a new surge of load, continue hitting rate limits, and increase cost. Conversely, never retrying allows a transient glitch to disrupt the entire document ingestion process.

With **SPRING_AI_EMBEDDINGS_VECTOR_STORE**, retries need clear bounds, increasing wait intervals, jitter to spread out repeat calls, and a mechanism to respect provider signals. The application must also control request counts, token counts, concurrent requests, and total processing time. Proper retries recover from transient errors; indiscriminate retries can multiply call volume, multiply costs, and overload both the embedding provider and the vector database.

## 1. What Problem Do Retries Solve?

`EmbeddingModel` calls an embedding model or service to convert text into vectors. `VectorStore` accepts documents, generates or receives embeddings, and writes vectors along with metadata to the backend. Both steps depend on remote systems and can encounter different errors:

- Embedding provider is temporarily overloaded or rate-limiting.
- Connection reset, DNS failure, or timeout while waiting for a response.
- Vector database is temporarily rejecting writes or failing over.
- A batch contains too many tokens, exceeding model limits.
- Request is malformed, lacks permissions, or has exhausted quota.

Retries suit errors likely to resolve on their own after a short wait. They do not fix data, configuration, authentication, or exhausted-quota errors. Therefore, before configuring retries, classify the error and determine whether the operation is safe to repeat.

## 2. Classifying Errors Before Retrying

Do not retry every exception. A practical rule is to retry transient errors and fail immediately when the request or configuration must change.

| Error | Retry? | Action |
|---|---|---|
| HTTP `429` due to temporary rate limit | Yes, bounded | Respect `Retry-After`, slow down, and add jitter |
| HTTP `500`, `502`, `503`, `504` | Usually yes | Exponential backoff; stop when retry budget is exhausted |
| Connection error, connection reset, temporary DNS | Selectively | Retry with attempt limit and overall timeout |
| Timeout calling provider | Possibly | Account for the possibility the request was processed; protect idempotency and cost |
| HTTP `400` due to invalid input or request limit exceeded | No | Fix data, shrink batch, or adjust parameters |
| HTTP `401`, `403` | No | Fix API key, permissions, or account configuration |
| HTTP `404` due to wrong endpoint/model | No | Fix URL or model name |
| `insufficient_quota`, billing error, or hard limit | No | Resolve quota/billing or route to the appropriate operational flow |
| Invalid filter expression, mismatched dimensions | No | Fix schema or vector store configuration |

An HTTP `429` does not always mean the same thing. It can be a temporary rate limit, or it can indicate exhausted quota or billing issues. Read the error code/body and headers instead of checking only the status code. OpenAI's documentation distinguishes `slow_down` from sending requests too rapidly versus quota errors requiring separate action; quota errors are not resolved by retrying. [OpenAI: Rate limits](https://developers.openai.com/api/docs/guides/rate-limits) and [Error codes](https://developers.openai.com/api/docs/guides/error-codes).

Spring AI distinguishes `TransientAiException`—errors that may succeed when retried—from `NonTransientAiException`—errors that cannot be resolved by resending the same request. Different integrations and providers may map HTTP exceptions differently; check the documentation for the model starter in use and do not assume every provider shares the same retry policy.

## 3. Exponential Backoff

Exponential backoff increases the wait interval after each failure. Instead of resending continuously, the application waits briefly on the first attempt and progressively increases the wait time.

A basic formula:

\[
delay_n = \min(delay_{max}, delay_0 \times multiplier^{n-1})
\]

For example, with `delay0 = 500 ms`, `multiplier = 2`, and `delayMax = 8 s`:

| Wait Attempt | Base Wait Interval |
|---:|---:|
| 1 | 500 ms |
| 2 | 1 s |
| 3 | 2 s |
| 4 | 4 s |
| 5 onward | 8 s (cap reached) |

`maxAttempts` must include the initial call. For example, `maxAttempts = 4` means at most one initial call plus three retries. When attempts are exhausted, return the error to the caller or move the job to a delayed retry queue; never retry infinitely.

Backoff needs an upper bound so a prolonged outage does not create uncontrolled wait times. You also need an overall operation timeout, because a single call with a 60-second timeout plus multiple retries can keep a business request alive for far too long.

## 4. Jitter to Avoid Synchronized Retries

If multiple workers fail at the same instant, deterministic exponential backoff can make them all retry at the exact same timestamp. This phenomenon is called a *thundering herd*: load spikes abruptly after every wait interval and keeps the provider overloaded.

Jitter adds randomness to the wait interval. One common approach is *full jitter*:

\[
delay_n = random(0, \min(delay_{max}, delay_0 \times 2^{n-1}))
\]

Another approach is jitter around the base interval, such as picking randomly between 50% and 100% of the backoff value. Both spread out retry timestamps; pick one consistently and measure effectiveness under realistic load.

Jitter does not replace attempt limits or rate limiters. It only reduces the likelihood that multiple workers resend at the same moment.

## 5. Respecting `Retry-After`

When a provider returns `Retry-After`, this header indicates the minimum duration to wait before sending the next request. Its value can represent a number of seconds or an HTTP date. The application must parse the format supported by the provider.

Handling rules:

1. If the header is valid, wait at least as long as the provider requested.
2. You may add a small amount of jitter after that point so clients do not wake up together.
3. If the header is missing or invalid, fall back to exponential backoff with jitter.
4. If the server-requested wait exceeds the retry budget or request deadline, stop the current operation and move the job to a delayed queue; do not retry earlier merely because the application configured a smaller `maxDelay`.
5. Do not retry quota/billing errors or errors requiring request modifications.

For example, if internal backoff computes 4 seconds but `Retry-After` is 12 seconds, the application must wait at least 12 seconds. If only 5 seconds remain on the deadline, return a retryable-later status or let a worker reprocess it; do not send a request after 4 seconds.

OpenAI documentation instructs treating `Retry-After` as a minimum wait time and adding a small random delay; when the header is absent, use exponential backoff with jitter. [OpenAI: Rate limits](https://developers.openai.com/api/docs/guides/rate-limits).

## 6. Retry Budget and Overall Deadline

Retry bounds should cover both attempt count and maximum elapsed time:

- **Max attempts:** maximum number of calls, including the initial one.
- **Per-attempt timeout:** time limit for each individual call to the provider.
- **Operation deadline:** maximum time for the entire operation, including backoff waits, rate limiter waits, and all calls.
- **Retry delay cap:** application-computed maximum backoff wait; must never be used to shorten `Retry-After`.

For example, consider a synchronous ingestion operation with a 20-second deadline, at most 4 attempts, and a 5-second per-attempt timeout. If backoff has already consumed 8 seconds and only 2 seconds remain before the deadline, do not start a new call that could take 5 seconds.

For large ingestion workloads, do not keep a user's HTTP request open for minutes waiting for a provider to recover. Persist the job to a durable queue, return a job ID, and let workers continue under their own retry policy. The queue must enforce capacity limits, maximum job age, and a dead-letter policy when retry budgets are exhausted.

## 7. Retries with Spring AI EmbeddingModel

Spring AI provides `EmbeddingModel` with methods to embed a single text or a batch:

```java
float[] oneVector = embeddingModel.embed("Spring AI VectorStore");

List<float[]> vectors = embeddingModel.embed(List.of(
    "Security documentation",
    "Vector storage documentation",
    "Semantic search documentation"
));
```

Batch embedding reduces request count, but total tokens and batch size must still stay within model/provider limits. If a batch exceeds limits, split it smaller; retrying the same oversized batch will keep failing.

### Provider Retry Configuration

There is no single shared retry property that applies identically to every `EmbeddingModel`. For instance, in Spring AI OpenAI 2.1.0, the documentation states that the OpenAI Java SDK retries failed requests automatically and configures retry count via `spring.ai.openai.max-retries` (default 3). In integrations that use Spring AI `RetryTemplate`, the `spring.ai.retry` prefix exposes `max-attempts`, `backoff.initial-interval`, `backoff.multiplier`, `backoff.max-interval`, `on-client-errors`, `exclude-on-http-codes`, and `on-http-codes`.

These are two different configuration layers. Do not apply `spring.ai.retry` to OpenAI if your integration version has moved to SDK retries. Check the exact provider documentation page and project BOM version. [Spring AI: OpenAI Embeddings](https://docs.spring.io/spring-ai/reference/api/embeddings/openai-embeddings.html).

Example configuration for OpenAI SDK retries:

```yaml
spring:
  ai:
    openai:
      api-key: ${OPENAI_API_KEY}
      max-retries: 3
      timeout: 20s
```

Example properties for provider integrations that use the Spring AI retry mechanism:

```yaml
spring:
  ai:
    retry:
      max-attempts: 4
      backoff:
        initial-interval: 500ms
        multiplier: 2
        max-interval: 8s
      on-client-errors: false
```

Do not copy both configurations into a project without verifying which one the integration actually uses. In particular, never configure retries at the SDK, Spring AI, and service layers simultaneously without calculating the total HTTP attempts that can result.

## 8. Using Resilience4j for Selective Retries

When you need an application-level retry policy, Resilience4j lets you configure max attempts, interval functions, exception predicates, and ignored exception lists. `maxAttempts` includes the initial call. [Resilience4j: Retry](https://resilience4j.readme.io/docs/retry).

With Maven, add only the modules needed and manage versions centrally with a Resilience4j BOM compatible with your project's Java/Spring Boot version:

```xml
<dependency>
    <groupId>io.github.resilience4j</groupId>
    <artifactId>resilience4j-retry</artifactId>
</dependency>
<dependency>
    <groupId>io.github.resilience4j</groupId>
    <artifactId>resilience4j-ratelimiter</artifactId>
</dependency>
<dependency>
    <groupId>io.github.resilience4j</groupId>
    <artifactId>resilience4j-bulkhead</artifactId>
</dependency>
```

If using Spring Boot annotations and auto-configuration, select `resilience4j-spring-boot3` or the module matching your Spring Boot version; check the compatibility matrix before adding it. The Java examples below use the decorator API directly to make each boundary explicit.

The example below illustrates retrying an embedding batch when Spring AI reports transient or I/O errors. Wait intervals use exponential backoff with full jitter capped at 8 seconds:

```java
import java.util.List;
import java.util.concurrent.ThreadLocalRandom;
import java.util.function.Supplier;

import org.springframework.ai.embedding.EmbeddingModel;
import org.springframework.ai.retry.NonTransientAiException;
import org.springframework.ai.retry.TransientAiException;
import org.springframework.web.client.ResourceAccessException;

import io.github.resilience4j.core.IntervalFunction;
import io.github.resilience4j.retry.Retry;
import io.github.resilience4j.retry.RetryConfig;

public class RetryingEmbeddingService {

    private final EmbeddingModel embeddingModel;
    private final Retry retry;

    public RetryingEmbeddingService(EmbeddingModel embeddingModel) {
        this.embeddingModel = embeddingModel;

        IntervalFunction backoffWithFullJitter = attempt -> {
            long capMillis = Math.min(
                8_000L,
                500L * (1L << Math.min(attempt - 1, 4))
            );
            return ThreadLocalRandom.current().nextLong(capMillis + 1);
        };

        RetryConfig config = RetryConfig.custom()
            .maxAttempts(4) // Includes the initial call
            .intervalFunction(backoffWithFullJitter)
            .retryOnException(error ->
                error instanceof TransientAiException
                    || error instanceof ResourceAccessException
            )
            .ignoreExceptions(NonTransientAiException.class)
            .build();

        this.retry = Retry.of("embedding-provider", config);
    }

    public List<float[]> embed(List<String> texts) {
        Supplier<List<float[]>> operation =
            () -> embeddingModel.embed(texts);

        return Retry.decorateSupplier(retry, operation).get();
    }
}
```

This example targets integrations that throw `TransientAiException` or `ResourceAccessException`. Some providers throw SDK-specific exceptions or retry internally at the transport layer; write a classifier tailored to the actual exceptions of your provider. This example also does not read `Retry-After`; if the provider supplies that header, use a retry handler capable of inspecting response metadata to guarantee minimum wait times. Do not wrap an additional outer retry layer without disabling or accounting for internal SDK retries.

## 9. Avoiding Call Amplification from Nested Retries

Suppose a request passes through three layers:

- The SDK allows 3 retries beyond the initial call: up to 4 HTTP attempts.
- The service wrapper allows 4 attempts.
- The worker queue retries the job 5 times.

If each layer retries independently, a single job can generate up to:

\[
4 \times 4 \times 5 = 80\ HTTP\ attempts
\]

This is why every boundary must have a single clear retry owner. You can rely on internal SDK retries for transport/provider glitches while having the worker queue only retry a job after the service returns a final failure and exhausts its retry budget. Alternatively, disable SDK retries so the service layer controls everything; the choice depends on `Retry-After` visibility, telemetry, and SDK semantics.

Record the actual total HTTP attempts, not just how many times the service method was called. If the SDK retries silently, service-layer metrics may report only one call even though the provider received multiple requests.

## 10. Respecting Request and Token Rate Limits

Embedding providers can enforce multiple independent quotas:

- **RPM:** requests per minute.
- **TPM:** tokens processed per minute.
- **Concurrent requests:** requests executing simultaneously.
- **Daily/monthly quota:** limits per day or billing cycle.
- **Per-model/project/organization limits:** quota scopes depending on the provider.

Hitting any single limit can cause a request to be rejected. For example, RPM may have headroom left while one batch containing too many tokens exceeds TPM; conversely, many tiny batches can exceed RPM even with low total tokens.

An application-level rate limiter should control at least two dimensions:

1. The number of requests sent within a time window.
2. The estimated total tokens allowed within the same time window.

Count tokens before sending to size batches appropriately. Target a limit safely below the published quota to leave headroom for other workloads sharing the same project/account. When receiving a rate-limit response, slow down request dispatch rather than merely increasing retry counts.

OpenAI publishes rate limits by RPM, TPM, and model/project/organization scopes; whichever limit is reached first throttles the request. [OpenAI: Rate limits](https://developers.openai.com/api/docs/guides/rate-limits).

## 11. RateLimiter and Bulkhead in the Application

Retries handle errors after a call fails. `RateLimiter` regulates dispatch rate before calling; `Bulkhead` caps concurrent requests to avoid exhausting threads, connections, or service resources.

Example Resilience4j `RateLimiter` configuration:

```java
import java.time.Duration;
import java.util.List;
import java.util.function.Supplier;

import io.github.resilience4j.ratelimiter.RateLimiter;
import io.github.resilience4j.ratelimiter.RateLimiterConfig;

RateLimiterConfig rateConfig = RateLimiterConfig.custom()
    .limitForPeriod(20)
    .limitRefreshPeriod(Duration.ofSeconds(1))
    .timeoutDuration(Duration.ofSeconds(2))
    .build();

RateLimiter limiter = RateLimiter.of("embedding-rpm-guard", rateConfig);

Supplier<List<float[]>> limitedCall = RateLimiter.decorateSupplier(
    limiter,
    () -> embeddingModel.embed(texts)
);

List<float[]> vectors = limitedCall.get();
```

The example above limits permissions to 20 per one-second refresh period for a single `RateLimiter` instance. It is neither a token counter nor a distributed rate limiter. If the application runs across multiple pods and each pod has its own limiter, the combined rate can exceed the shared quota. In that case, divide the quota across pods or use a shared token bucket/distributed limiter in Redis or an API gateway.

Bulkhead limits concurrency:

```java
import java.time.Duration;
import java.util.concurrent.Callable;

import io.github.resilience4j.bulkhead.Bulkhead;
import io.github.resilience4j.bulkhead.BulkheadConfig;

BulkheadConfig bulkheadConfig = BulkheadConfig.custom()
    .maxConcurrentCalls(8)
    .maxWaitDuration(Duration.ofMillis(200))
    .build();

Bulkhead bulkhead = Bulkhead.of("embedding-concurrency", bulkheadConfig);

Callable<List<float[]>> protectedCall = Bulkhead.decorateCallable(
    bulkhead,
    () -> embeddingModel.embed(texts)
);

List<float[]> result = protectedCall.call();
```

Concurrency limits should align with connection pools, latency, batch sizes, and provider quotas. If the bulkhead is full, fail fast or enqueue into a bounded queue; never create an unbounded in-memory queue.

Resilience4j provides `RateLimiter` and two types of `Bulkhead` (semaphore and fixed thread pool). They are distinct mechanisms and can be combined deliberately. [RateLimiter](https://resilience4j.readme.io/docs/ratelimiter), [Bulkhead](https://resilience4j.readme.io/docs/bulkhead).

## 12. Designing a Queue to Defer Instead of Retrying on Request Threads

When ingesting thousands or millions of chunks, do not tie up worker threads sleeping through long `Retry-After` intervals. A resilient architecture can use a queue:

```mermaid
flowchart TD
    A[Discover documents] --> B[Bounded ingestion queue]
    B --> C[Token-aware batch planner]
    C --> D[Rate limiter + bulkhead]
    D --> E[Embedding provider]
    E -->|Success| F[Persist vectors]
    E -->|429 / transient| G[Calculate Retry-After / backoff]
    G --> H{Retry budget remaining?}
    H -->|Yes| I[Schedule job with nextAttemptAt]
    I --> B
    H -->|No| J[Dead-letter / operator review]
    E -->|Permanent error| J
    F --> K[Mark batch complete]
```

The queue should store at least job ID, source ID, batch ID, attempt count, next attempt time, input fingerprint, and status. `nextAttemptAt` lets the scheduler pick up only due jobs instead of having workers sleep and hold threads.

A solid queue needs:

- Maximum capacity and backpressure when full.
- Bounded worker/concurrency count.
- Per-job retry schedule and deadline.
- Dead-letter queue or `FAILED_FINAL` status.
- Idempotency keys so retries do not create duplicate records.
- Priority/fairness controls so one tenant cannot monopolize the quota.
- Alerts when backlog depth or job age exceeds thresholds.

## 13. Idempotency and Ambiguous Timeouts

A timeout does not always mean the provider never processed the request. The provider may have received it, computed the embeddings, and billed the account while the response was lost in transit. If the application resends, it can trigger a second computation and charge.

To reduce this risk:

- Derive a stable `batchId` from source ID, revision, chunk IDs, and embedding profile.
- Persist each batch's state before calling the provider.
- Save the input fingerprint and embedding results upon success so they are not recomputed if only the database write fails.
- Use an idempotency key if the provider API explicitly supports it; do not send arbitrary custom headers assuming the server will deduplicate.
- Use stable chunk IDs and `upsert` in the vector store backend if the implementation supports those semantics.
- Do not assume `VectorStore.add()` is always an upsert; duplicate ID behavior depends on the backend.

Separate the two phases: generating embeddings and writing vectors. If the provider succeeds but the vector database temporarily fails, retry only the vector write using the saved embeddings rather than calling the provider again. If you use `VectorStore.add(documents)` to perform both in one call, retrying the whole call can regenerate embeddings; consider a dedicated adapter or pipeline if you want precise control over each boundary.

## 14. Batch Size and Retries

Batches that are too large can hit token limits, payload limits, or timeouts. Batches that are too small can drive up RPM and overhead. Size batches based on estimated token count, document count, request size, and processing time.

When a batch fails due to oversized input (`400` or token limit errors), do not retry the same batch. Split the batch into smaller parts, or isolate oversized documents to handle per data policy. When the provider returns `429`, keep the input intact and wait per rate-limit policy; splitting batches can help reduce TPM per request, but it does not automatically solve RPM.

Spring AI provides `BatchingStrategy` to split a list of documents into batches based on token counts to fit model limits. Batching helps use API rate limits more efficiently and reduces context/token limit errors. [Spring AI: Batching and Schema Initialization](https://docs.spring.io/spring-ai/reference/2.1-SNAPSHOT/rag/vector-store/batching.html).

## 15. Combining Retry, Circuit Breaker, Timeout, and Bulkhead

Resilience patterns address different failure modes:

| Mechanism | Goal | When Triggered |
|---|---|---|
| Retry | Reattempt transient errors | A call fails but is likely recoverable |
| Exponential backoff + jitter | Reduce pressure and spread out retries | Between retry attempts |
| Rate limiter | Comply with quotas | Before dispatching a request |
| Bulkhead | Cap concurrency | When many requests run simultaneously |
| Circuit breaker | Stop calling a consistently failing dependency | Error rate exceeds threshold |
| Timeout/deadline | Bound wait duration | Each attempt and overall operation |
| Queue/backpressure | Absorb load exceeding processing capacity | During ingestion spikes or temporary provider capacity drops |

Not every request needs every pattern. For short synchronous tasks, small retries and timeouts may suffice. For background ingestion, queues, rate limiters, retry budgets, and dead-letter handling are typically more important.

Decorator order also affects how errors are counted. If a circuit breaker wraps outside retry, it generally observes the final outcome of a logical operation; if placed inside retry, it may record every individual attempt. Choose the order based on desired metric semantics and verify with tests rather than stacking decorators by guesswork.

## 16. Monitoring Retries and Rate Limits

Do not log only "retrying". Measure metrics that reveal whether retries are recovering errors or amplifying load:

| Metric | Meaning |
|---|---|
| `embedding_requests_total` | Total embedding requests sent |
| `embedding_retries_total` | Retry count by provider, status, and exception class |
| `embedding_retry_exhausted_total` | Operations that exhausted their retry budget |
| `embedding_rate_limited_total` | Count of `429`/throttle responses |
| `embedding_retry_delay_seconds` | Actual wait duration between attempts |
| `embedding_tokens_requested_total` | Estimated tokens or token usage reported by provider |
| `embedding_batch_size` | Document/token count per batch |
| `embedding_in_flight` | Concurrent requests currently in flight |
| `ingestion_queue_depth` | Number of pending jobs |
| `ingestion_oldest_job_age_seconds` | Age of the oldest job in the queue |
| `embedding_cost_estimate` | Estimated cost by model/provider |

Logs should include provider, model, batch ID, attempt number, HTTP status/error code, chosen delay, and remaining deadline time. Do not log API keys, sensitive content, or full document text.

Distinguish service-layer call counts from actual SDK HTTP attempts. If the SDK performs internal retries, counting only method invocations will underestimate real load and cost.

## 17. Testing the Retry Policy

Retry policies should be tested with a fake provider or mock transport so tests do not depend on live quotas or incur API charges.

| Scenario | Expected Result |
|---|---|
| Succeeds on first attempt | One request, zero delay |
| Single `503`, then succeeds | Retries with backoff, operation completes |
| `429` with `Retry-After` | Does not retry before the server-requested wait time |
| `429` quota/billing error | Does not retry; returns final error or routes to operator workflow |
| `400` input/token limit | Does not retry same request; fixes or splits batch |
| `401`/`403` | Does not retry |
| Persistent transient errors | Stops after `maxAttempts` or deadline |
| `Retry-After` exceeds deadline | Defers job or returns error; does not send early |
| Multiple workers fail simultaneously | Jitter spreads out retry timestamps |
| Timeout after provider may have processed | Deduplicates by batch/input fingerprint; no duplicate vectors |
| Provider succeeds, vector DB fails | Retries vector write with saved embeddings without calling provider again |
| Queue full | Backpressure or controlled rejection, queue does not grow unboundedly |
| Multiple pods sharing quota | Distributed rate limiter keeps aggregate rate within bounds |

Tests should verify actual HTTP attempt counts, total operation duration, delays, and batch/manifest state. For `Retry-After`, use a fake clock or test scheduler so tests do not wait in real time.

## 18. Implementation Checklist

Before enabling retries in production, confirm:

- [ ] Transient and permanent errors are classified per provider.
- [ ] `maxAttempts` includes the initial attempt and is bounded.
- [ ] Backoff has a multiplier, max delay, and jitter.
- [ ] `Retry-After` is honored as a minimum wait duration.
- [ ] An overall deadline exists in addition to per-attempt timeouts.
- [ ] Multiple retry layers do not unintentionally multiply HTTP requests.
- [ ] RPM, TPM, concurrency, and quotas are controlled.
- [ ] Batch sizes respect the model's token/context limits.
- [ ] Queues have bounded capacity, backpressure, and dead-letter handling.
- [ ] Batch/chunk IDs are stable; write operations have appropriate idempotent semantics.
- [ ] Embedding results are preserved when vector write steps fail.
- [ ] Metrics and logs distinguish provider, model, error code, attempt, and delay.
- [ ] Tested `429`, `Retry-After`, timeouts, `5xx`, quota errors, and retry exhaustion.

## 19. Conclusion

Reliable retries start with error classification. Retry only transient failures, cap attempts and total duration, apply exponential backoff with jitter, and honor provider `Retry-After` hints. Rate limiters must account for both requests and tokens; bulkheads and bounded queues constrain concurrent load. With Spring AI, verify the retry policy of the exact model starter: OpenAI 2.1.0 uses SDK retries via `spring.ai.openai.max-retries`, whereas some other integrations use `spring.ai.retry`. Avoid nested retries, protect idempotency, and separate embedding generation from vector writing so embeddings are not recomputed when only the database fails. When these bounds are instrumented and tested, the pipeline can recover from temporary faults while respecting provider quotas and costs.

## Official References

- [Spring AI OpenAI Embeddings — Retry and connection properties](https://docs.spring.io/spring-ai/reference/api/embeddings/openai-embeddings.html)
- [Spring AI EmbeddingModel API](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/embedding/EmbeddingModel.html)
- [Spring AI Batching Strategy](https://docs.spring.io/spring-ai/reference/2.1-SNAPSHOT/rag/vector-store/batching.html)
- [Spring AI TransientAiException](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/retry/TransientAiException.html)
- [Spring AI NonTransientAiException](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/retry/NonTransientAiException.html)
- [Resilience4j Retry](https://resilience4j.readme.io/docs/retry)
- [Resilience4j RateLimiter](https://resilience4j.readme.io/docs/ratelimiter)
- [Resilience4j Bulkhead](https://resilience4j.readme.io/docs/bulkhead)
- [OpenAI Rate Limits](https://developers.openai.com/api/docs/guides/rate-limits)
- [OpenAI Error Codes](https://developers.openai.com/api/docs/guides/error-codes)
