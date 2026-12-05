# Circuit Breakers, Concurrency Limits, and Application-Layer Fallbacks

A Spring Boot application integrating AI models frequently calls external services over the network. Providers can slow down, enforce rate limits, pause temporarily, or return errors while the application serves many concurrent requests. If every request keeps calling a failing service, the application's threads, connections, memory, and token budget can be exhausted rapidly.

At the application layer, three mechanisms can work together to control this situation: a **circuit breaker** temporarily stops calling a provider showing signs of failure; a **bulkhead** caps the number of requests allowed to execute concurrently; and a **fallback** selects an appropriate backup outcome when the primary route cannot serve. With Spring AI, these mechanisms are typically wrapped around services calling `ChatClient` or `ChatModel`, using Resilience4j and Spring Boot configuration.

These mechanisms must coordinate with timeouts, retries, rate limits, error classification, and side-effect controls. A fallback must never hide security failures or weaken business rules merely to return a success string.

## 1. Why Protect AI Model Calls?

An AI request can stay open much longer than a typical CRUD request. Processing spans sending the prompt, waiting for the provider, inference, tool calls, document retrieval, and streaming response delivery. If a provider slows down, user requests can tie up threads and connections for extended periods.

For example, suppose a customer support API receives 100 requests per second. The primary provider's response time degrades from 2 seconds to 20 seconds. If the application keeps accepting every request, pending requests pile up, the thread pool saturates, queues balloon, and other APIs in the same service can also degrade.

Common scenarios:

- Provider returns `429 Too Many Requests` due to exceeding RPM or TPM limits.
- Provider returns `5xx`, timeouts, or connection errors.
- One specific model becomes unusually slow even while the provider remains up.
- Many users send long prompts simultaneously, exhausting connections or threads.
- The primary model experiences an outage, while a backup model satisfies the same business contract.
- Some tasks cannot be answered immediately and require cache, a queue, or human handling.

Without protective mechanisms, an external failure can cascade into an application-wide outage. Circuit breakers, bulkheads, and fallbacks contain the blast radius, with each mechanism solving a distinct problem.

## 2. Distinguishing Protective Mechanisms

| Mechanism | Question It Answers | Primary Behavior |
|---|---|---|
| Timeout | How long may a single request wait? | Cancels or stops waiting once the allowed duration elapses |
| Retry | Should a transient error be re-attempted? | Bounded re-invocation, usually with backoff |
| Circuit breaker | Is the provider failing enough to pause calling it? | Opens the circuit and rejects new calls for a period |
| Bulkhead | How many requests may run concurrently? | Caps concurrency and rejects or waits when permits run out |
| Rate limiter | How many requests may be sent within a time window? | Grants permits per period or quota |
| Fallback | If the primary path cannot serve, what should the app return? | Picks a secondary provider, cache, safe degraded response, or pending state |

Do not use one mechanism as a substitute for another. A circuit breaker does not cap concurrent in-flight requests. A bulkhead does not automatically detect provider errors. A rate limiter throttles rate over time, not necessarily concurrent in-flight executions. And a fallback does not fix why the provider is failing.

## 3. How Does a Circuit Breaker Work?

Resilience4j's circuit breaker has three primary operational states:

| State | Meaning | Behavior |
|---|---|---|
| `CLOSED` | Provider is considered healthy | Allows requests through and records outcomes |
| `OPEN` | Failure rate or slow call rate exceeded threshold | Rejects new calls immediately, typically throwing `CallNotPermittedException` |
| `HALF_OPEN` | Wait duration after opening has elapsed | Lets a small number of probe requests through to test recovery |

If the probe requests in `HALF_OPEN` meet the criteria, the circuit breaker returns to `CLOSED`. If failures or slow calls still exceed thresholds, it returns to `OPEN`.

```mermaid
stateDiagram-v2
    [*] --> CLOSED
    CLOSED --> OPEN: Error rate or slow call rate exceeds threshold
    OPEN --> HALF_OPEN: Wait duration expires
    HALF_OPEN --> CLOSED: Probe requests succeed
    HALF_OPEN --> OPEN: Probe requests continue to fail
```

Resilience4j also offers special states such as `METRICS_ONLY`, `DISABLED`, and `FORCED_OPEN`, useful for observation or intentional operational control.

### 3.1. Sliding Window and Opening Thresholds

A circuit breaker records outcomes over a sliding window:

- **Count-based:** evaluates the most recent N calls.
- **Time-based:** evaluates outcomes over the most recent N seconds.

Only after accumulating at least `minimumNumberOfCalls` does the circuit breaker compute the failure rate or slow call rate. For instance, with `minimumNumberOfCalls: 10`, the first nine failures are not yet enough to compute the rate and open the circuit.

Commonly used parameters:

| Property | Effect |
|---|---|
| `slidingWindowType` | Chooses count-based or time-based window |
| `slidingWindowSize` | Number of calls or seconds evaluated |
| `minimumNumberOfCalls` | Minimum calls required before evaluating rates |
| `failureRateThreshold` | Failure percentage threshold to open the circuit |
| `slowCallRateThreshold` | Slow-call percentage threshold to open the circuit |
| `slowCallDurationThreshold` | Duration beyond which a call is counted as slow |
| `waitDurationInOpenState` | How long the circuit remains in `OPEN` state |
| `permittedNumberOfCallsInHalfOpenState` | Number of probe requests allowed in `HALF_OPEN` |

A circuit breaker can open due to either a high failure rate or a high slow-call rate. This helps when a provider has not yet returned errors but responds so slowly that user experience and application resources degrade.

### 3.2. Which Errors Should Count Toward the Circuit Breaker?

By default, Resilience4j treats exceptions as failures. Applications must separate provider failures from business errors:

- Should count as provider failures: network timeouts, connection errors, `5xx`, or transient failures mapped by the adapter into dedicated exceptions.
- Should generally not count as provider failures: invalid input data, unauthorized users, policy refusals, or business validation errors.
- `BulkheadFullException` signals the application is actively shedding load due to exhausted permits; it should usually not count as a provider failure.

You can configure `ignoreExceptions` so certain exceptions do not affect success/failure ratios. If using `recordExceptions`, note that unlisted exceptions may be counted as successes unless ignored. Therefore, use a whitelist only when all adapter exception types are thoroughly identified.

## 4. Bulkhead: Limiting Concurrent Requests

A bulkhead partitions resources into independent pools so one group of requests cannot starve another. For AI providers, a bulkhead caps concurrent in-flight calls to a model or endpoint.

Resilience4j provides two main types:

| Type | How It Works | Best Suited For |
|---|---|---|
| Semaphore bulkhead | Grants a fixed number of permits; excess calls are rejected or wait up to `maxWaitDuration` | Synchronous calls or flows already managed by the runtime |
| Thread-pool bulkhead | Runs tasks on a dedicated thread pool with a bounded queue | Isolating blocking/async tasks from main request-handling threads |

For example, `maxConcurrentCalls: 8` permits at most eight concurrent calls in one bulkhead instance within the process. When no permits remain, new calls may receive `BulkheadFullException` if `maxWaitDuration` is 0.

A bulkhead is an in-memory per-instance limit for each JVM. If the application runs four pods with eight permits each, total concurrent calls can reach roughly 32. If you need cluster-wide limits matching a single provider account's quota, add a rate limiter or distributed coordination mechanism.

Do not set `maxConcurrentCalls` solely from available thread counts. Account for provider concurrency limits, connection pools, response latency, prompt sizes, cost, and load from other endpoints.

## 5. Coordinating Rate Limiters, Timeouts, and Retries with Circuit Breakers

### 5.1. A Rate Limiter Is Not a Bulkhead

A rate limiter governs how many calls are permitted within a time window. For example, `limitForPeriod: 20` and `limitRefreshPeriod: 1s` allows up to 20 permits per second per refresh cycle. It does not guarantee at most 20 requests are running simultaneously; if each request takes several seconds, concurrent requests can still accumulate.

Use a rate limiter when a provider publishes RPM/TPM quotas or when the application must partition quota across users/tenants. Add a bulkhead to cap concurrency.

### 5.2. Timeouts Must Be Set on the HTTP Client or Appropriate Async Layer

A circuit breaker can record a slow call, but it cannot abort an in-flight call on its own. Configure connect timeouts and response/read timeouts on the HTTP client used by the Spring AI provider.

Resilience4j's `TimeLimiter` suits `CompletionStage`/`CompletableFuture` and supported asynchronous flows. With Reactor, use the `timeout` operator. Never assume wrapping a blocking synchronous call with `TimeLimiter` will automatically abort the underlying network operation.

Timeouts must align with valid task processing times. A long analysis request requires different bounds than a short classification task. Configure timeouts by task profile and bound total request duration.

### 5.3. Retries Are Only for Transient Failures

Retries can help on brief timeouts, network glitches, or transient `5xx` errors. Never retry indefinitely, and never retry non-self-healing errors such as `400`, `401`, `403`, deterministic schema errors, or policy refusals.

For `429`, check `Retry-After` or provider quota reset hints when available. Retrying immediately can worsen the situation. Use exponential backoff, jitter, and attempt caps.

Resilience4j's `maxAttempts: 2` includes the initial call plus one retry. If every layer in the system retries independently, actual requests can multiply; budget total retries across the gateway, SDK, HTTP client, and service.

### 5.4. Ordering of Resilience Aspects

When using Resilience4j annotations, the default aspect order is:

```text
Retry(
  CircuitBreaker(
    RateLimiter(
      TimeLimiter(
        Bulkhead(function)
      )
    )
  )
)
```

With this ordering, retry sits outside the circuit breaker, so each attempt passes through the circuit breaker. If a different order is needed, configure aspect order or use functional composition. When multiple annotations apply to one method, understand clearly which aspect sees the exceptions or fallbacks of another.

## 6. Adding Resilience4j to Spring Boot

For Spring Boot 3 applications, the Resilience4j starter provides annotations and AOP aspects for `@CircuitBreaker`, `@Bulkhead`, `@Retry`, `@RateLimiter`, and `@TimeLimiter`.

Maven:

```xml
<dependency>
    <groupId>io.github.resilience4j</groupId>
    <artifactId>resilience4j-spring-boot3</artifactId>
</dependency>
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-actuator</artifactId>
</dependency>
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-aop</artifactId>
</dependency>
```

Gradle:

```groovy
dependencies {
    implementation 'io.github.resilience4j:resilience4j-spring-boot3'
    implementation 'org.springframework.boot:spring-boot-starter-actuator'
    implementation 'org.springframework.boot:spring-boot-starter-aop'
}
```

These examples target Spring Boot 3. For other Spring Boot versions, pick the compatible Resilience4j starter and manage versions via your project's BOM or dependency management; do not mix starters across different major lines.

## 7. Configuring Circuit Breakers and Bulkheads

Example `application.yml`:

```yaml
resilience4j:
  circuitbreaker:
    instances:
      aiPrimary:
        registerHealthIndicator: true
        slidingWindowType: COUNT_BASED
        slidingWindowSize: 20
        minimumNumberOfCalls: 10
        failureRateThreshold: 50
        slowCallRateThreshold: 60
        slowCallDurationThreshold: 8s
        waitDurationInOpenState: 20s
        permittedNumberOfCallsInHalfOpenState: 3
        ignoreExceptions:
          - com.example.ai.InvalidAiRequestException
          - com.example.ai.AiPolicyRejectedException
          - io.github.resilience4j.bulkhead.BulkheadFullException

  bulkhead:
    instances:
      aiPrimary:
        maxConcurrentCalls: 8
        maxWaitDuration: 0

  retry:
    instances:
      aiPrimary:
        maxAttempts: 2
        waitDuration: 250ms
        enableExponentialBackoff: true
        exponentialBackoffMultiplier: 2
        retryExceptions:
          - com.example.ai.TransientAiProviderException
        ignoreExceptions:
          - com.example.ai.InvalidAiRequestException
          - com.example.ai.AiPolicyRejectedException

  ratelimiter:
    instances:
      aiPrimary:
        limitForPeriod: 20
        limitRefreshPeriod: 1s
        timeoutDuration: 0
```

These numbers are illustrative starting points. Tune them based on actual latency, provider quotas, task processing times, and application load. `ignoreExceptions` uses application-defined business exceptions; the adapter must translate provider errors into explicit exception types so retry and circuit breaker policies classify accurately.

If rate limiting is unnecessary on this method, omit the `ratelimiter` configuration block completely. Do not add `@RateLimiter` merely because a config block exists.

## 8. Applying Annotations to ChatClient Calls

Place resilience on the gateway responsible for calling the provider. Example:

```java
import io.github.resilience4j.bulkhead.annotation.Bulkhead;
import io.github.resilience4j.circuitbreaker.annotation.CircuitBreaker;
import io.github.resilience4j.retry.annotation.Retry;
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.stereotype.Component;
import org.springframework.web.client.ResourceAccessException;

@Component
public class PrimaryAiGateway {

    private final ChatClient primaryChatClient;

    public PrimaryAiGateway(
            @Qualifier("primaryChatClient") ChatClient primaryChatClient) {
        this.primaryChatClient = primaryChatClient;
    }

    @Retry(name = "aiPrimary")
    @CircuitBreaker(name = "aiPrimary")
    @Bulkhead(name = "aiPrimary", type = Bulkhead.Type.SEMAPHORE)
    public String generate(String question) {
        try {
            return primaryChatClient.prompt()
                    .user(question)
                    .call()
                    .content();
        }
        catch (ResourceAccessException ex) {
            throw new TransientAiProviderException(
                    "Unable to reach the primary AI provider", ex);
        }
    }
}
```

`TransientAiProviderException`, `InvalidAiRequestException`, and `AiPolicyRejectedException` are application-defined exceptions. In projects using WebClient, translate the corresponding WebClient connection errors into the appropriate internal exception group. Do not turn every exception into a transient error; authentication, request, and policy errors must retain their types so they are not mistakenly retried.

`@Retry` only retries `TransientAiProviderException` per the configuration above. `@CircuitBreaker` records failures and slow calls; `@Bulkhead` caps concurrent calls. For annotations to take effect, the method must be invoked through a Spring proxy, typically from another bean. Calling an annotated method from another method on the same instance (self-invocation) bypasses the AOP proxy.

The application exceptions in the example can be declared as follows:

```java
public class TransientAiProviderException extends RuntimeException {
    public TransientAiProviderException(String message) {
        super(message);
    }

    public TransientAiProviderException(String message, Throwable cause) {
        super(message, cause);
    }
}

public class InvalidAiRequestException extends RuntimeException {
    public InvalidAiRequestException(String message) {
        super(message);
    }
}

public class AiPolicyRejectedException extends RuntimeException {
    public AiPolicyRejectedException(String message) {
        super(message);
    }
}
```

Place each `public` class in its own file per Java rules. The provider adapter should map temporary connection errors to `TransientAiProviderException`; request and policy errors must be mapped to separate types or preserved so they are not retried.

## 9. Application-Layer Fallback Mechanisms

Fallback is a business decision: when the primary provider cannot serve, which source or status should the application return? Common options:

1. **Secondary provider:** call another model that has been tested and authorized to process the same data classification.
2. **Cache:** return a valid cached result if the cache key includes tenant, source data, prompt/model version, and TTL.
3. **Safe degraded result:** return a status message or deterministic content without pretending an AI result was produced.
4. **Queue/deferred processing:** accept the request, return a tracking ID, and process once the provider recovers.
5. **Human escalation:** use when the task affects entitlements, money, compliance, or critical data.

Not every error should trigger a fallback:

| Error | Should Fallback? | Reason |
|---|---|---|
| Circuit breaker is `OPEN` | Possibly | Primary provider was temporarily paused due to failure/slowness thresholds |
| Bulkhead permits exhausted | Possibly | System is actively shedding load; may use a queue or another provider if capacity exists |
| Timeout/5xx after retry budget | Possibly | Transient failure that a secondary provider might serve |
| 429 | Policy-dependent | May wait for `Retry-After`, queue, or use another provider if quota/data policies allow |
| 400 or invalid options | No | Secondary provider will likely hit the same request error |
| 401/403 | Usually no | Must fix credentials or permissions; fallback could mask config errors or bypass controls |
| Policy refusal/filtered | No | Do not switch providers to evade safety decisions |
| User lacks permission | No | This is a backend authorization decision |
| Invalid structured output | Use bounded repair or dedicated business handling | Should not be treated as a network error to hop models continuously |

### 9.1. Orchestrator Calling Primary and Backup Providers

Place the primary gateway in its own bean so resilience annotations run through the proxy. An orchestrator in another bean classifies exceptions and decides fallbacks:

```java
import io.github.resilience4j.bulkhead.BulkheadFullException;
import io.github.resilience4j.circuitbreaker.CallNotPermittedException;
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.stereotype.Service;

@Service
public class AiAnswerService {

    private final PrimaryAiGateway primaryGateway;
    private final ChatClient secondaryChatClient;

    public AiAnswerService(
            PrimaryAiGateway primaryGateway,
            @Qualifier("secondaryChatClient") ChatClient secondaryChatClient) {
        this.primaryGateway = primaryGateway;
        this.secondaryChatClient = secondaryChatClient;
    }

    public String answer(String question) {
        try {
            return primaryGateway.generate(question);
        }
        catch (CallNotPermittedException
                | BulkheadFullException
                | TransientAiProviderException ex) {

            return secondaryChatClient.prompt()
                    .system("""
                            Answer according to the system's same business policy.
                            If data is insufficient, clearly state what remains undetermined.
                            """)
                    .user(question)
                    .call()
                    .content();
        }
    }
}
```

This snippet demonstrates falling back to a secondary `ChatClient` configured in Spring. In a real application, the secondary client also needs its own circuit breaker, bulkhead, timeout, and limits; never let a fallback call back into the primary provider or create an infinite fallback loop. If the secondary provider also fails, translate the failure into `503 Service Unavailable`, a wait notice, or a deferred processing workflow.

The example falls back only for the three listed exception types. Never catch generic `Exception`, as that would trigger fallback on validation, authorization, or policy errors. If the application uses a cache or queue, isolate them in a dedicated `FallbackService` so they can be tested and observed independently.

### 9.2. Fallbacks Must Not Break the Business Contract

A secondary provider must meet minimum requirements:

- Supports required task capabilities such as JSON schema, tool calling, or image input.
- Accepts the same output schema or has an adapter translating to the shared DTO.
- Enforces the same system policies, validation, and data controls.
- Permitted to process data under the chosen region, retention, and agreement.
- Has dedicated capacity so it does not get overwhelmed during a primary provider outage.

Never use a secondary provider with weaker safeguards merely to boost success rates. Never treat secondary model output as pre-verified; still parse, validate, and apply business checks just like the primary model's output.

### 9.3. Never Retry Side Effects

A model call can trigger downstream tools or workflows. Retrying an entire workflow can execute tools multiple times, such as creating orders, sending emails, issuing refunds, or updating state.

Separate proposal generation from action execution. Enforce idempotency keys, transactions, and permission checks on the backend. Execute side effects only after results pass validation and required confirmations. Circuit breakers and retries do not replace idempotency.

## 10. Using Bulkheads and CircuitBreakers with Streaming/Reactive

With `ChatClient.stream()` or `StreamingChatModel`, requests return a `Flux`. If the application uses WebFlux, add the `resilience4j-reactor` dependency to use reactive operators instead of blocking threads.

Gradle:

```groovy
dependencies {
    implementation 'io.github.resilience4j:resilience4j-reactor'
}
```

Example using operators:

```java
import io.github.resilience4j.bulkhead.Bulkhead;
import io.github.resilience4j.reactor.bulkhead.operator.BulkheadOperator;
import io.github.resilience4j.circuitbreaker.CircuitBreaker;
import io.github.resilience4j.reactor.circuitbreaker.operator.CircuitBreakerOperator;
import reactor.core.publisher.Flux;

public Flux<String> streamAnswer(
        String question,
        CircuitBreaker circuitBreaker,
        Bulkhead bulkhead) {

    return chatClient.prompt()
            .user(question)
            .stream()
            .content()
            .transformDeferred(BulkheadOperator.of(bulkhead))
            .transformDeferred(CircuitBreakerOperator.of(circuitBreaker));
}
```

`chatClient`, `circuitBreaker`, and `bulkhead` are injected or retrieved from a configured registry. Operator order matters: in this example, the circuit breaker wraps the publisher already governed by the bulkhead. Choose the ordering matching how you want errors recorded and resources bounded. When using reactive operators, errors can surface while the subscriber consumes the stream; configure fallbacks via reactive operators like `onErrorResume` and handle only the right exception types.

Never call `.block()` inside a WebFlux request path merely to apply synchronous annotations. For streams, test cancellation when clients disconnect, backpressure, timeouts, and cases where the provider emits partial content before failing. Once some chunks have been sent to the client, a fallback cannot silently replace the whole stream with a different answer without duplicating content or scrambling order.

## 11. A Circuit Breaker Is Not a Timeout

A circuit breaker tracks duration and can open when slow calls exceed a threshold. It does not cancel an in-flight call waiting on a provider. Configure timeouts at the HTTP client layer used by the Spring AI starter.

For async tasks using `CompletableFuture`, consider `TimeLimiter` paired with a thread-pool bulkhead. With Reactor, use the `timeout` operator:

```java
import java.time.Duration;

return chatClient.prompt()
        .user(question)
        .stream()
        .content()
        .timeout(Duration.ofSeconds(30));
```

The 30-second example is illustrative. Long tasks need larger timeouts and may need to return a job ID for client polling rather than holding an HTTP connection open too long.

Layer timeouts coherently: connect timeout, response timeout, overall application deadline, and client-side timeout. Total retry plus backoff durations must fit inside the deadline users can tolerate.

## 12. Isolating by Provider and Task Type

Do not share one circuit breaker and bulkhead across all models. One slow provider should not halt another healthy provider.

Create separate instances:

| Instance | Used For |
|---|---|
| `aiPrimary` | Primary conversational model |
| `aiSecondary` | Secondary provider |
| `aiEmbedding` | Embedding API |
| `aiSpeech` | Text-to-Speech or Speech-to-Text |
| `aiBatchAnalysis` | Long-running, non-interactive analysis tasks |

Beyond providers, partition bulkheads by task group when resource profiles differ. For instance, short classifications can allow higher concurrency; long document analyses should have lower concurrency and a dedicated queue.

Instance names must be finite and configuration-managed. Never create dynamic circuit breakers per user ID or per request, as that spawns excessive instances, inflates memory, and makes metrics unmanageable.

## 13. Observability and Operations

When using Resilience4j with Spring Boot Actuator, you can observe health indicators and metrics for circuit breakers, bulkheads, retries, and rate limiters. Useful metrics include:

- Circuit breaker states: `CLOSED`, `OPEN`, `HALF_OPEN`.
- Counts of successful, failed, slow, and rejected calls.
- Failure rate and slow-call rate per sliding window.
- Bulkhead permits in use, available permits, and rejections.
- Retry counts, fallback counts, and selected provider.
- p50/p95 latency, timeouts, 429/5xx counts, and token costs.

Example enabling health indicators and exposing only necessary endpoints:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: health,metrics
```

Never expose all Actuator endpoints to the public Internet. Protect administrative endpoints with authentication and network policies. Also, do not use a circuit breaker health indicator as the sole liveness probe: when an external provider fails, the application is still alive and can serve features independent of that provider. Separate readiness, liveness, and external dependency status.

Logs should include correlation ID, provider ID, model ID, resilience instance name, circuit breaker state, and exception type. Do not log API keys, full prompts, responses, or personal data without an explicit purpose and retention authorization.

## 14. Testing Circuit Breakers, Bulkheads, and Fallbacks

Do not test only the happy path. Use fake models or HTTP stubs to simulate failure states.

### 14.1. Testing Circuit Breaker States

You can instantiate an isolated circuit breaker in unit tests:

```java
import static org.assertj.core.api.Assertions.assertThat;

import java.time.Duration;

import io.github.resilience4j.circuitbreaker.CircuitBreaker;
import io.github.resilience4j.circuitbreaker.CircuitBreakerConfig;
import org.junit.jupiter.api.Test;

class AiCircuitBreakerTest {

    @Test
    void opensAfterFailureThresholdIsReached() {
        CircuitBreakerConfig config = CircuitBreakerConfig.custom()
                .failureRateThreshold(50)
                .slidingWindowSize(4)
                .minimumNumberOfCalls(4)
                .waitDurationInOpenState(Duration.ofSeconds(2))
                .build();

        CircuitBreaker circuitBreaker = CircuitBreaker.of("testAi", config);

        for (int i = 0; i < 4; i++) {
            try {
                circuitBreaker.executeSupplier(() -> {
                    throw new TransientAiProviderException("Provider timeout");
                });
            }
            catch (TransientAiProviderException ignored) {
                // Test intentionally triggers a provider failure.
            }
        }

        assertThat(circuitBreaker.getState())
                .isEqualTo(CircuitBreaker.State.OPEN);
    }
}
```

With four failing calls, the failure rate hits 100%, exceeding the 50% threshold once four samples are recorded. This test makes no real provider calls.

### 14.2. Testing Bulkheads

Test concurrency by having one task hold a permit while a second task invokes the method. With `maxConcurrentCalls: 1` and `maxWaitDuration: 0`, the second call must be rejected with `BulkheadFullException`. Release latches in a `finally` block so the test never hangs if an assertion fails.

### 14.3. Testing Fallbacks and Error Classification

Minimum test cases:

- Primary provider succeeds: secondary provider is never called.
- Circuit breaker open: primary provider is skipped, fallback executes per policy.
- Bulkhead permits exhausted: returns cached/queued result or calls secondary provider based on capacity.
- Transient timeout/5xx: retries exact configured count before falling back.
- 400, 401, 403, or policy refusal: does not automatically fall back to another model.
- Secondary provider also fails: returns unavailable status or defers processing without infinite loops.
- Client cancels stream: subscription cancels and resources are released.
- Tools or side effects: retries do not create duplicate transactions or notifications.

Verify call counts per gateway, circuit breaker state, HTTP responses, and logs/metrics. For integration tests, use WireMock or MockWebServer to simulate latency, HTTP statuses, and `Retry-After`.

## 15. Common Design Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Thinking a circuit breaker caps concurrency | Many requests can still run simultaneously while closed | Use a dedicated bulkhead |
| Using a bulkhead as a rate limiter | RPM/TPM quotas can still be exceeded even at low concurrency | Pair with a quota-based rate limiter |
| Recording every exception as a provider error | Bad requests or policy refusals trip the breaker unfairly | Classify exceptions and configure ignore/record lists |
| Retrying every error | Amplifies load and repeats unrecoverable errors | Retry only transient errors, with small attempt caps |
| Falling back on every exception | Can evade policies or mask credential errors | Fall back only for permitted error groups |
| Using a secondary provider with mismatched capabilities | Schema differs or modality cannot be processed | Verify capability profiles before routing |
| One shared bulkhead across all models | One long-running task starves permits for short tasks | Isolate by provider and task type |
| Forgetting AOP self-invocation | Annotations are never applied | Invoke methods via another Spring bean proxy |
| Ignoring total retry budget | Multi-layer retries multiply call counts | Designate one retry owner and enforce an overall deadline |
| Returning fake fallback as a real answer | Users believe the output was verified | Return degraded status, provenance-tagged cache, or require human review |
| Treating an OPEN health indicator as app death | Orchestrator may keep restarting the service | Separate readiness/liveness from external provider status |

## 16. Implementation Checklist

- [ ] Identified which providers/models require separate circuit breakers.
- [ ] Chose sliding window, minimum calls, and failure/slow-call thresholds from real traffic data.
- [ ] Classified provider, request, authorization, and policy exceptions.
- [ ] Configured timeouts in the HTTP client or reactive pipeline.
- [ ] Configured bulkheads per concurrency/quota and verified cluster-wide capacity.
- [ ] Separated rate limiters from bulkheads.
- [ ] Bounded retries, backoff, and overall deadlines.
- [ ] Verified resilience aspect ordering when stacking multiple annotations.
- [ ] Designed per-error fallbacks and avoided falling back to bypass policies.
- [ ] Verified secondary providers share schema, capabilities, and data handling permissions.
- [ ] Used Spring proxies properly, avoiding self-invocation.
- [ ] Protected tool calls and side effects with validation/idempotency.
- [ ] Tested `OPEN`/`HALF_OPEN` states, full bulkheads, and secondary provider failures.
- [ ] Monitored metrics, logs, latency, and cost without exposing sensitive data.
- [ ] Separated health, readiness, and liveness for services depending on external providers.

## References

- [Resilience4j – CircuitBreaker](https://resilience4j.readme.io/docs/circuitbreaker)
- [Resilience4j – Getting Started with Spring Boot 3](https://resilience4j.readme.io/docs/getting-started-3)
- [Resilience4j – Bulkhead](https://resilience4j.readme.io/docs/bulkhead)
- [Resilience4j – Retry](https://resilience4j.readme.io/docs/retry)
- [Spring AI Reference – ChatClient API](https://docs.spring.io/spring-ai/reference/api/chatclient.html)
- [Spring Boot Reference – Actuator](https://docs.spring.io/spring-boot/reference/actuator/index.html)

## Conclusion

In Spring AI applications, place circuit breakers, bulkheads, and fallbacks around the application-layer gateway that calls the provider. A circuit breaker pauses calls temporarily when failure or slow-call rates cross thresholds; a bulkhead caps concurrent calls; a fallback chooses a secondary provider, cache, queue, or safe degraded state. Combine them with timeouts, retries, and rate limiters in their proper roles, classify errors before retrying or falling back, and execute side effects only after results are verified. Limits and policies must be tested across each provider, model, and task type before deploying to production.
