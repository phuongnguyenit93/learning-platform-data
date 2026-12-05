# Concurrency Limits and Traffic Throttling

When many users call an AI model simultaneously, the application can exceed the provider's request or token limits, increasing wait times, exhausting connections, driving up costs, and causing new requests to fail. Limiting only requests per second is not enough: a single request can run for several seconds, consume many tokens, or hold a connection open for the entire streaming duration.

A Spring Boot system integrating Spring AI needs to coordinate multiple mechanisms: limiting active in-flight calls, throttling request submission rate, managing token budgets, bounding queues, allocating capacity fairly across tenants, and reacting to provider quotas.

Spring AI provides usage/rate-limit metadata and observability so the application can monitor model activity. Admission control, internal quotas, concurrency, and fairness still need to be designed at the application or gateway layer. Examples in this lesson reference Spring AI 2.1.x.

## 1. Distinguishing Concurrency, Rate Limits, and Token Budgets

These limits control different dimensions:

| Mechanism | Question Answered | Example |
|---|---|---|
| Concurrency limit | How many calls can run simultaneously? | At most 12 requests waiting for model responses |
| Request rate limit | How many requests can start within a time window? | At most 60 requests per minute |
| Token budget | How many tokens can be consumed within a time window? | At most 100,000 tokens per minute |
| Queue capacity | How many requests are accepted to wait for processing? | At most 40 waiting jobs |

A semaphore limiting concurrency does not guarantee an RPM limit. For example, if each request finishes in 50 ms, 12 permits can allow hundreds of requests per second. Conversely, a 60 RPM rate limiter does not stop 60 requests from starting at the exact same instant if bursts are allowed.

A token budget also differs from a request rate: one prompt may use a few hundred tokens, while another contains tens of thousands of tokens. Two requests count identically toward RPM yet have vastly different cost and quota consumption.

## 2. Estimating Initial Concurrency

Little's Law provides a way to estimate the number of in-flight requests:

\[
L = \lambda \times W
\]

Where:

- `L`: average number of requests in flight.
- `λ`: completion or arrival rate in requests/second at steady state.
- `W`: average processing time in seconds.

For example, if the system receives an average of 5 requests/second and an AI call takes 4 seconds on average, the number of requests waiting on the model is about 20. This is a starting point for concurrency testing, not a default production setting.

When choosing limits, also measure p95/p99 latency, queue wait time, streaming duration, tokens/request, and provider limits. A few very long requests can hold permits far longer than the average.

## 3. Layers of Traffic Throttling

An admission control flow can be organized as follows:

```mermaid
flowchart TD
    A[Client request] --> B[Authentication / tenant]
    B --> C[Per-user and per-tenant rate limit]
    C --> D[Validate input and estimate token cost]
    D --> E[Bounded admission queue]
    E --> F[Provider/model concurrency gate]
    F --> G[Request and token budget]
    G --> H[Spring AI ChatClient / ChatModel]
    H --> I[Provider API]
    I --> J[Usage and rate-limit metadata]
    J --> K[Reconcile budget and metrics]
    K --> L[Release permit / complete job]
```

Each layer solves a specific problem:

1. **Per-user/tenant limit:** prevents one user from consuming all system capacity.
2. **Input validation/token estimation:** rejects oversized prompts before calling the provider.
3. **Bounded queue:** limits the number of requests allowed to wait.
4. **Concurrency gate:** limits simultaneous requests to each provider/model.
5. **Request/token budget:** keeps rate and consumption within internal quotas.
6. **Reconciliation:** compares estimated tokens with actual usage and updates counters.

Not every application needs all six layers. Start from provider limits and the operational risks of your use case, then add the necessary control layers.

## 4. Limiting In-Flight Calls with a Semaphore

Java's `Semaphore` is a simple way to cap concurrent calls within a single JVM. Each request acquires a permit before calling the model and releases it in `finally` when the call finishes.

```java
import java.util.concurrent.Semaphore;
import java.util.concurrent.TimeUnit;
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.stereotype.Service;

@Service
public class LimitedChatService {

    private final ChatClient chatClient;
    private final Semaphore permits = new Semaphore(12, true);

    public LimitedChatService(ChatClient.Builder builder) {
        this.chatClient = builder.build();
    }

    public String answer(String question) {
        boolean acquired = false;
        try {
            acquired = permits.tryAcquire(200, TimeUnit.MILLISECONDS);
            if (!acquired) {
                throw new AiCapacityExceededException(
                    "The AI system is busy, please try again later");
            }

            return chatClient.prompt()
                .user(question)
                .call()
                .content();
        }
        catch (InterruptedException ex) {
            Thread.currentThread().interrupt();
            throw new AiCapacityExceededException(
                "Request interrupted while waiting for processing capacity", ex);
        }
        finally {
            if (acquired) {
                permits.release();
            }
        }
    }
}
```

`AiCapacityExceededException` is an application-defined exception. `tryAcquire` with a timeout prevents requests from waiting indefinitely. A fair semaphore (`true`) prioritizes longer-waiting threads when a permit becomes available, but it does not replace fair allocation across tenants.

This semaphore is effective only within a single JVM instance. If the application runs 5 replicas with 12 permits each, total concurrent requests can reach 60. System-wide limits should be enforced at a gateway or with distributed counters using atomic operations.

### 4.1. Streaming Must Hold the Permit Until the Stream Ends

Do not release the permit immediately after creating the `Flux`. The request is still using the provider while data continues to stream. Use `Flux.defer` to acquire the permit upon subscription and `doFinally` to release it on completion, error, or cancellation:

```java
import reactor.core.publisher.Flux;

public Flux<String> stream(String question) {
    return Flux.defer(() -> {
        if (!permits.tryAcquire()) {
            return Flux.error(new AiCapacityExceededException(
                "Active stream limit reached"));
        }

        return Flux.defer(() -> chatClient.prompt()
                .user(question)
                .stream()
                .content())
            .doFinally(signal -> permits.release());
    });
}
```

`doFinally` runs when the stream completes, emits an error, or is cancelled by the subscriber. Placing acquisition inside `Flux.defer` avoids taking a permit when constructing a publisher that nobody subscribes to.

For streaming, the number of open connections and duration of each stream can matter more than new requests per second. Set dedicated limits for long streams if their connection or thread consumption differs from synchronous requests.

## 5. Using a Bounded Executor and Bounded Queue

If offloading synchronous calls to background execution, do not spawn unbounded threads or use an unbounded queue. Large queues only delay overload and inflate latency, memory usage, and wait times.

Example configuring `ThreadPoolTaskExecutor` with fixed workers and a bounded queue:

```java
import java.util.concurrent.ThreadPoolExecutor;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

@Configuration
public class AiExecutorConfiguration {

    @Bean("aiExecutor")
    public ThreadPoolTaskExecutor aiExecutor() {
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(8);
        executor.setMaxPoolSize(8);
        executor.setQueueCapacity(32);
        executor.setThreadNamePrefix("ai-call-");
        executor.setRejectedExecutionHandler(
            new ThreadPoolExecutor.AbortPolicy());
        executor.setWaitForTasksToCompleteOnShutdown(true);
        executor.setAwaitTerminationSeconds(20);
        return executor;
    }
}
```

The configuration above allows at most 8 running tasks and 32 queued tasks in the executor. When the queue is full, `AbortPolicy` rejects new tasks so the application can surface a clear overload error. The numbers 8 and 32 are only examples; tune them against real load and provider quotas.

Queue capacity is not a provider concurrency limit if multiple executors or multiple replicas exist. Place the limit where every provider call must pass through.

### 5.1. Choosing How to Respond When the Queue Is Full

Do not hold HTTP connections waiting in a long queue. Depending on the use case, the application can:

- Return `429 Too Many Requests` when a user exceeds their own quota.
- Return `503 Service Unavailable` when the system temporarily lacks processing capacity.
- Return `202 Accepted` with a job ID if the request is accepted into a background processing queue.
- Return `Retry-After` when a reasonable retry time is known.

Distinguish internal overload from per-user rate limits. Error codes and messages should tell the client whether to slow down, retry later, or adjust their plan.

## 6. Throttling Request Rate with a Token Bucket

Token bucket is a common algorithm for rate control. A bucket has capacity `B` and is refilled at rate `r` tokens/second. Each request consumes one token before being allowed to proceed.

- If the bucket has tokens, the request proceeds.
- If the bucket is empty, the request waits or is rejected.
- Bucket capacity permits short bursts.
- Refill rate caps the long-term average rate.

For example, a bucket with capacity 10 and refill rate 1 token/second allows up to 10 requests to start quickly in a burst, then averages about one request per second once depleted.

Request rate limiters should be configured per provider, model, and credential. If a provider enforces multiple quota windows, such as RPM and TPM, track each limit rather than relying on a single bucket.

You can use an API gateway, a Redis-backed limiter, or libraries such as Resilience4j/Bucket4j. When running multiple replicas, an in-memory local limiter cannot enforce system-wide quotas.

## 7. Token Budgets and Prompt Size Limits

A request consumes both input and output tokens. Before calling the model, the application can estimate:

\[
T_{reserve} = T_{input,estimated} + T_{output,max}
\]

Where `Tinput,estimated` is the estimated token count of the prompt/context and `Toutput,max` is the configured output limit for the request. This is a token reservation for admission control, not actual usage.

Recommended workflow:

1. Count or estimate input tokens using a tokenizer compatible with the model.
2. Cap `maxOutputTokens` according to the use case.
3. Reserve the token budget before calling the provider.
4. After the response, read actual usage and reconcile the difference.
5. If the provider does not return usage, mark the figure as estimated rather than recording it as actual.

Do not treat character count as exact token count. Natural languages, source code, JSON, and multimodal content have different token ratios.

### 7.1. Token Limits by Tenant and User

Multi-level budgets can be applied:

| Level | Example Limit | Purpose |
|---|---|---|
| Application-wide | Total tokens/day | Protects total spend |
| Provider/model | Tokens/minute and tokens/day | Complies with credential/model quotas |
| Tenant | Tokens/day or month | Allocates by customer tier |
| User | Tokens/day or requests/minute | Prevents one account from monopolizing resources |
| Use case | Max context and max output | Controls long vs. short tasks |

If a tenant exhausts their budget, return an explainable quota error or queue the task according to policy. Never silently truncate prompts to the point of altering business meaning.

## 8. Reading Usage and Rate-Limit Metadata from Spring AI

After a synchronous call, `ChatResponseMetadata` provides usage and rate-limit details returned by the provider, if the integration maps them:

```java
import org.springframework.ai.chat.metadata.EmptyRateLimit;
import org.springframework.ai.chat.metadata.RateLimit;
import org.springframework.ai.chat.metadata.Usage;
import org.springframework.ai.chat.model.ChatResponse;

ChatResponse response = chatClient.prompt()
    .user("Summarize this content in three sentences.")
    .call()
    .chatResponse();

Usage usage = response.getMetadata().getUsage();
if (usage != null) {
    Integer promptTokens = usage.getPromptTokens();
    Integer completionTokens = usage.getCompletionTokens();
    Integer totalTokens = usage.getTotalTokens();
}

RateLimit rateLimit = response.getMetadata().getRateLimit();
if (rateLimit != null && !(rateLimit instanceof EmptyRateLimit)) {
    Long requestsRemaining = rateLimit.getRequestsRemaining();
    Long tokensRemaining = rateLimit.getTokensRemaining();
    var requestReset = rateLimit.getRequestsReset();
    var tokenReset = rateLimit.getTokensReset();
}
```

`RateLimit` can supply request limit/remaining/reset and token limit/remaining/reset. `EmptyRateLimit` returns zero for its accessors when the provider integration does not supply the information. Therefore, do not interpret `requestsRemaining == 0` on `EmptyRateLimit` as an exhausted credential quota; check the type first.

Rate-limit metadata is post-request feedback from the provider, not a proactive limiter for the application. Use it to observe and tune limiters, while still enforcing admission control before sending requests.

### 8.1. Differences Across Providers and Streaming

Support depends on the integration. Spring AI 2.1.x OpenAI Chat documentation notes that rate-limit metadata is populated on `call(Prompt)`; the `stream(Prompt)` path returns `EmptyRateLimit` because extracting headers that way would require a blocking streaming response. Anthropic may supply rate-limit metadata on both synchronous and streaming paths.

Therefore, do not build quota algorithms assuming every provider returns the same metadata across all call modes. When streaming metrics are needed, check the specific integration documentation or inspect HTTP headers at a supported client layer.

### 8.2. Reconciling Against Actual Usage

A request can consume more tokens than estimated, especially with conversation history, RAG, or tool-calling loops. `Usage` in a `ChatClient` response may represent cumulative usage across multiple model calls inside the same tool loop; avoid double-counting if metadata is already cumulative.

If a provider does not return usage, do not replace missing values with zero in cost reports. Record `UNAVAILABLE` or `ESTIMATED` status to distinguish actual figures from estimates.

## 9. Backpressure in Reactor Streams

In batch or reactive pipelines, backpressure controls the rate at which consumers request items. For example, `flatMap` with a concurrency parameter limits how many inner publishers are subscribed concurrently:

```java
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;
import reactor.core.scheduler.Schedulers;

Flux<AiResult> results = Flux.fromIterable(commands)
    .flatMap(command -> Mono.fromCallable(
            () -> blockingAiService.generate(command))
        .subscribeOn(Schedulers.boundedElastic()),
        6,
        1);
```

In this example, at most 6 blocking calls run concurrently in the pipeline and each inner publisher has a prefetch of 1. This is the concurrency limit of that pipeline, not an RPM limiter, and it does not automatically coordinate with requests coming from controllers or other replicas.

If a producer can emit faster than the consumer, choose an explicit policy:

- Bounded buffer if waiting within memory limits is acceptable.
- Reject when the buffer is full if requests cannot wait long.
- Drop items only for event types that can be safely skipped.
- Pause upstream if the source supports demand/backpressure.

Never use an unbounded queue to "solve" backpressure. It merely turns overload into growing memory consumption and latency.

## 10. Fair Allocation Across Tenants

A global limiter can protect the provider while still allowing one tenant to consume nearly all permits. To prevent starvation, combine global limits with per-tenant limits:

- Global concurrency cap per provider/model.
- Per-tenant concurrent request cap.
- Per-tenant RPM/TPM or monthly token budget.
- Separate queues or weighted fair queues per tenant.
- Separate limits for high-priority interactive tasks and background batches.

For example: a system has 20 global permits, and each tenant can use at most 5 permits. When one tenant sends 20 requests, at most 5 of that tenant's requests run; other tenants can still use the remaining capacity.

If sharing a queue, use a fair scheduling policy. Simple FIFO can let large batches block small interactive requests. Weighted fair queueing or per-tenant round-robin reduces starvation.

Do not assign every tenant the same quota if service tiers and SLAs differ. However, high priority never means bypassing provider quotas or safety limits.

## 11. Throttling by Provider and Model

Each provider/model can have distinct limits on requests, tokens, context windows, concurrency, streaming duration, and active requests. Do not use a single limiter configuration for all models.

| Limit Source | Example | How to Throttle |
|---|---|---|
| Provider credential | RPM/TPM per API key/project | Limiter per credential and provider |
| Model | Context window, output token cap, model-specific quota | Policy per model |
| Endpoint/region | Separate capacity or quota | Limiter per endpoint/region |
| Use case | Short chat, long RAG, multi-tool agent | Dedicated budget and concurrency per task |
| Streaming | Long-lived connections holding permits | Limit active streams and duration |

When switching providers, update quotas and capabilities. A new model can have different throughput even if its name or API looks similar.

## 12. Retries Can Amplify Traffic

When a provider returns 429 or 5xx, retries increase actual request volume. If 100 initial requests each retry twice, the provider can receive up to 300 requests instead of 100.

Principles:

- Bounded retries with exponential backoff and jitter.
- Honor `Retry-After` when supplied by the provider.
- Do not retry validation, authentication, or policy refusal errors.
- Count each retry against the request budget.
- If token usage from the previous attempt is known, count it toward consumed cost/budget.
- Do not hold a concurrency permit while sleeping during backoff if the permit represents active requests; a retry should acquire a fresh admission permit.
- Use a circuit breaker when a provider fails continuously.

An overly broad retry policy can worsen overload while a provider is recovering. Monitor post-retry success rates and total attempt counts, not only final error counts.

## 13. Scaling Horizontally Without Multiplying Quotas

When increasing replica counts, total workers and local semaphores scale up with them. If each pod has concurrency 10, 8 pods can send up to 80 concurrent requests. That can exceed provider quotas even when every pod behaves properly.

Ways to coordinate:

- Enforce global rate limits at an API gateway or shared admission service.
- Use Redis or distributed storage with atomic updates for token buckets/counters.
- Partition provider quota into per-pod budgets based on current replica count, adjusting during autoscaling.
- Use a shared queue for background tasks when cross-replica coordination is needed.
- Keep an additional local concurrency cap to protect each pod's CPU, memory, and connection pool.

If the distributed limiter becomes unavailable, explicitly decide between fail-open and fail-closed. For strict cost quotas, fail-open can blow budgets; for lower-risk tasks, a conservative local cap can be used briefly. Never silently bypass the distributed limiter.

## 14. Observability for Concurrency and Throughput

Spring AI emits Micrometer observations for model operations. Combine `spring-boot-starter-actuator` with a suitable registry to track call duration, active operations, and token usage.

Metrics to monitor:

| Metric | Operational Question |
|---|---|
| Active model operations | How many model calls are currently running? |
| Request throughput | How many requests start/complete per second? |
| Queue depth and queue wait | How many requests are waiting and for how long? |
| Permit utilization | What percentage of time is the concurrency gate saturated? |
| Rejected requests | How many requests are rejected due to overload/quota? |
| Input/output token usage | Token consumption by provider/model/use case? |
| 429/5xx and retry count | Is the provider throttling or degrading? |
| p50/p95/p99 latency | How long do real users wait? |
| Stream duration/cancellation | How do long and cancelled streams affect capacity? |

Spring AI provides the `gen_ai.client.operation` observation for model calls and token usage metrics when the provider supplies counts. Active operation metrics show in-flight calls; token usage is categorized into input/output/total. Verify exact metric names for your registry and Micrometer version.

Do not use prompts, user IDs, tenant IDs, or request IDs as metric tags because of high cardinality and potential sensitive data. Use bounded labels such as provider, model family, operation, and error category; keep detailed identifiers in controlled traces/logs.

### 14.1. Reading Provider Quotas and Tuning Limiters

If a provider returns `requestsRemaining`, `tokensRemaining`, and reset duration, the application can conservatively adjust submission rates. For example, when remaining quota is low and reset is far away, reduce admission rate; when quota resets, ramp up gradually per policy.

Do not treat a single response header as a perfect global quota source when multiple replicas or credentials share capacity. Account for timestamps, credentials, models, and corresponding quota windows.

## 15. Load Testing and Capacity Planning

Load tests should run in an environment with dedicated quotas or a mock provider. Never generate large bursts against a production account just to discover limits.

A test plan can include:

1. **Baseline:** run low load to measure normal latency, token usage, and throughput.
2. **Ramp-up:** gradually increase concurrent users to find where queues start growing.
3. **Burst:** send a short burst of requests to test token buckets and queue capacity.
4. **Sustained load:** hold load long enough to observe per-minute quotas, token budgets, and memory behavior.
5. **Slow provider:** simulate increased response time to verify concurrency caps and queue waits.
6. **429/5xx:** simulate provider throttling and outages to test retries, backoff, and circuit breakers.
7. **Multi-tenant:** have one tenant send heavy load while another sends small requests to test fairness.
8. **Streaming:** hold many streams open, cancel clients mid-stream, and verify permits are released.
9. **Scale test:** scale replicas up and down to verify global limiters do not unintentionally multiply quotas.

Evaluate results by throughput, p95/p99 latency, queue wait, rejection rate, tokens/request, retry amplification, cost, and fairness. Do not look only at successful request counts; a system can achieve high throughput while making users wait too long or blowing past budget.

## 16. Common Pitfalls

| Symptom | Cause | Fix |
|---|---|---|
| Provider returns 429 even though semaphore is not full | Semaphore limits concurrency, not RPM/TPM | Add a request/token rate limiter |
| Queue grows continuously | Accepting requests faster than processing capacity | Bound queue, reject early, or scale within quota |
| One tenant consumes all capacity | Only a global concurrency cap exists | Add per-tenant quotas and queue fairness |
| Scaling up pods exceeds quota | Each pod only has a local limiter | Use a global/distributed limiter or dynamic quota sharing |
| Streaming holds permits too long | Permits acquired but not released on cancellation | Use `doFinally` and limit stream duration |
| Metrics show remaining = 0 despite available quota | Integration returns `EmptyRateLimit` | Check `instanceof EmptyRateLimit` before reading counts |
| Retries increase 429 errors | Every failed request retries immediately | Apply backoff, jitter, `Retry-After`, and retry budgets |
| Costs exceed forecast | Only RPM is limited, not tokens | Reserve and reconcile token budgets |
| Queue is full yet HTTP requests wait long | Unbounded queue or excessive timeouts | Bounded queue, timeouts, and rejection policy |

## 17. Self-Check Questions

1. Distinguish concurrency limit, request rate limit, and token budget.
2. How do you use Little's Law to estimate the number of in-flight requests?
3. Why does a single-JVM `Semaphore` not enforce a system-wide quota across multiple replicas?
4. Why do queues need bounds and rejection policies?
5. How does a token bucket allow bursts while capping average rate?
6. What data do `RateLimit` and `Usage` in `ChatResponseMetadata` provide?
7. Why must you check `EmptyRateLimit` before interpreting remaining as zero?
8. Why must concurrency permits be held until a `Flux` completes or is cancelled?
9. How do backpressure and rate limiting differ?
10. How do you prevent one tenant from consuming the capacity of other tenants?
11. How do retries amplify traffic and cost?
12. Which metrics should be measured when load-testing AI integrations?

## Conclusion

AI traffic throttling requires coordinated limits. Concurrency caps protect in-flight calls; request limiters control rate; token budgets protect quotas and spend; bounded queues limit wait time; per-tenant fairness prevents one customer from starving others. Spring AI provides usage, rate-limit metadata, and observations to monitor providers, while applications must still implement admission control and coordinate quotas across replicas. Hold permits across the full lifecycle of calls/streams, treat retries as fresh traffic, and use load tests to calibrate limits against real latency, token usage, and quotas.

## References

- [Spring AI 2.1.x – Chat Response Metadata and Rate Limits](https://docs.spring.io/spring-ai/reference/api/usage-handling.html)
- [Spring AI 2.1.x – Observability](https://docs.spring.io/spring-ai/reference/observability/)
- [Spring AI 2.1.x – OpenAI Chat Rate Limit Metadata](https://docs.spring.io/spring-ai/reference/2.1-SNAPSHOT/integrations/models/openai/chat.html)
- [Spring AI API – RateLimit](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/chat/metadata/RateLimit.html)
- [Spring AI API – EmptyRateLimit](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/chat/metadata/EmptyRateLimit.html)
- [Spring Framework – Task Execution and Scheduling](https://docs.spring.io/spring-framework/reference/integration/scheduling.html)
- [Project Reactor – Reference Guide](https://projectreactor.io/docs/core/release/reference/)
