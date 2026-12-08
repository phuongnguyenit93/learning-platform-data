# Recovering Service Calls with Bounded Retries and a Fallback Source

## Context

A Reactive application calls a product catalog service to retrieve details by product ID. The primary service occasionally responds slowly, drops connections, or returns transient errors during deployments. The system has a fallback source (replica) containing sufficiently fresh data to continue serving certain read requests.

Build a resilient service-call flow: retry specific transient errors with increasing wait intervals, then switch to the fallback source if retries still fail. The flow must have explicit limits on time and call count so an outage in the primary service does not trigger an unbounded cascade of requests.

This exercise applies Reactive Programming principles in the Java ecosystem: each retry is a resubscription to the source publisher; the `timeout`, `retryWhen`, and `onErrorResume` operators coordinate to govern the lifecycle of an asynchronous call.

## Objectives

After completing this exercise, you will be able to:

- Distinguish transient retryable errors from business or configuration errors that must be returned immediately.
- Bound the number of retries and wait intervals between attempts using exponential backoff.
- Add jitter so multiple clients do not retry simultaneously at the exact same instant.
- Set per-attempt timeouts and an overall deadline for the entire flow.
- Switch to a fallback source after the primary service's retry policy is exhausted.
- Preserve error information from both the primary service and the fallback source when both fail.
- Test call counts, recovery ordering, and behavior when non-retryable errors occur.

## Problem Requirements

Assume the application has two `WebClient` instances: `primaryClient` calls the primary service and `replicaClient` calls the fallback source. Implement `findById(String id)` according to these rules:

1. Each call to the primary service has a 2-second timeout.
2. On a transient failure, perform at most 2 retries. Thus, the primary service is called at most 3 times including the initial attempt.
3. Retry wait intervals increase with exponential backoff starting at 100 ms, with jitter and an upper cap of 500 ms.
4. Retry only timeouts, connection errors, HTTP 408, HTTP 429, and HTTP 5xx errors. Authentication, authorization, data, or other 4xx errors are propagated immediately.
5. If the primary service still fails with a transient error after the retry policy finishes, call the fallback source exactly once. The fallback source has a 2-second timeout and no retry loop of its own.
6. If the fallback source also fails, return an exception wrapping the fallback error as the primary cause and attaching the final primary error as a suppressed exception.
7. The entire operation has a 9-second deadline. This value is an illustrative example limit; real systems must choose deadlines based on SLAs and the caller's time budget.

For a single subscription, the designed maximum call count is 3 calls to the primary service and 1 call to the fallback source. If the publisher emits `Mono.empty()`, that is a completion signal without data, not an error; error-based retry and fallback operators will not trigger.

## Expected Processing Flow

```mermaid
sequenceDiagram
    participant Caller as Caller
    participant Flow as Reactive flow
    participant Primary as Primary service
    participant Replica as Fallback source
    Caller->>Flow: findById(id)
    Flow->>Primary: Initial call (2s timeout)
    loop Up to 2 retries on transient error
        Primary-->>Flow: Timeout / connection error / 408 / 429 / 5xx
        Flow->>Flow: Wait backoff with jitter
        Flow->>Primary: Resubscribe and call again
    end
    alt Primary returns result
        Primary-->>Flow: Product
        Flow-->>Caller: Product
    else Retries exhausted on transient error
        Flow->>Replica: Call fallback source once
        alt Fallback succeeds
            Replica-->>Flow: Product
            Flow-->>Caller: Product from fallback
        else Fallback fails
            Replica-->>Flow: Error
            Flow-->>Caller: ProductUnavailableException
        end
    else Non-retryable error
        Primary-->>Flow: Business error / non-retryable 4xx
        Flow-->>Caller: Propagate original error
    end
```

## Implementation with Reactor

The snippet below illustrates an implementation using Spring WebFlux `WebClient` and Reactor `Mono`. Assume `Product` is an existing domain type in the application and both clients are configured with their respective endpoints.

```java
import java.time.Duration;
import java.util.concurrent.TimeoutException;

import org.springframework.web.reactive.function.client.WebClient;
import org.springframework.web.reactive.function.client.WebClientRequestException;
import org.springframework.web.reactive.function.client.WebClientResponseException;

import reactor.core.publisher.Mono;
import reactor.util.retry.Retry;

public final class ProductService {
    private static final Duration PRIMARY_ATTEMPT_TIMEOUT = Duration.ofSeconds(2);
    private static final Duration REPLICA_ATTEMPT_TIMEOUT = Duration.ofSeconds(2);
    private static final Duration TOTAL_TIMEOUT = Duration.ofSeconds(9);

    private final WebClient primaryClient;
    private final WebClient replicaClient;

    public ProductService(WebClient primaryClient, WebClient replicaClient) {
        this.primaryClient = primaryClient;
        this.replicaClient = replicaClient;
    }

    public Mono<Product> findById(String id) {
        return Mono.defer(() -> primaryClient.get()
                        .uri("/products/{id}", id)
                        .retrieve()
                        .bodyToMono(Product.class))
                // This timeout applies to each call to the primary service.
                .timeout(PRIMARY_ATTEMPT_TIMEOUT)
                .retryWhen(Retry.backoff(2, Duration.ofMillis(100))
                        .maxBackoff(Duration.ofMillis(500))
                        .jitter(0.5)
                        .filter(this::isTransientFailure)
                        // Re-emit the final original error so the fallback step can classify it.
                        .onRetryExhaustedThrow((spec, signal) -> signal.failure()))
                // Switch sources only when the primary service ends with a transient error.
                .onErrorResume(this::isTransientFailure, primaryError ->
                        Mono.defer(() -> replicaClient.get()
                                        .uri("/products/{id}", id)
                                        .retrieve()
                                        .bodyToMono(Product.class))
                                .timeout(REPLICA_ATTEMPT_TIMEOUT)
                                .onErrorMap(replicaError -> {
                                    ProductUnavailableException combined =
                                            new ProductUnavailableException(
                                                    "Primary and replica failed for product " + id,
                                                    replicaError);
                                    if (primaryError != replicaError) {
                                        combined.addSuppressed(primaryError);
                                    }
                                    return combined;
                                }))
                // This deadline bounds retries, wait intervals, and the fallback call.
                .timeout(TOTAL_TIMEOUT);
    }

    private boolean isTransientFailure(Throwable error) {
        if (error instanceof TimeoutException
                || error instanceof WebClientRequestException) {
            return true;
        }

        if (error instanceof WebClientResponseException response) {
            int status = response.getStatusCode().value();
            return status == 408
                    || status == 429
                    || response.getStatusCode().is5xxServerError();
        }

        return false;
    }
}
```

Exception used when neither source can serve the request:

```java
public final class ProductUnavailableException extends RuntimeException {
    public ProductUnavailableException(String message, Throwable cause) {
        super(message, cause);
    }
}
```

In this example, `replicaError` is the cause of `ProductUnavailableException`; `primaryError` is attached via `addSuppressed`. Consequently, logs and observability systems retain both causes when investigating incidents.

## Why Does Operator Order Matter?

### `timeout` Before `retryWhen`

`timeout(PRIMARY_ATTEMPT_TIMEOUT)` sits before `retryWhen`, so each subscription to the primary service has a 2-second cap. If placed after `retryWhen`, the timeout would cap the entire retry publisher; once time expires, the timeout error is emitted downstream and does not feed back into the upstream retry policy.

The overall deadline is placed after the fallback. It covers calling the primary service, backoff wait times, and calling the fallback source. The two timeouts address different scopes and do not substitute for one another.

### `retryWhen` Before `onErrorResume`

`retryWhen` handles errors from the primary service first. Only when the retry policy finishes with an error remaining does `onErrorResume` decide whether to switch to the fallback source. If the error is outside the retryable group, the publisher terminates immediately and `onErrorResume`'s predicate also declines the fallback.

### `Mono.defer` Creates a New Call on Resubscription

Retries work by resubscribing to the source publisher. `Mono.defer` postpones creating the request until subscription time, ensuring every retry creates a fresh request. Do not pass an eagerly computed result or a non-replayable hot publisher as the retry source and expect it to re-execute I/O automatically.

### Backoff and Jitter Reduce Service Pressure

Exponential backoff increases the wait interval after each failure. Jitter adds random variance so clients do not all retry on the same synchronized schedule after a widespread outage. `maxBackoff` caps how long the interval grows over time. Retries must still have a maximum count; backoff does not by itself make an infinite retry loop safe.

## Exercise Steps

1. Create `ProductService` with two `WebClient` instances pointing to the primary service and replica. Use a read-product-by-ID endpoint to focus on recovery behavior.
2. Write the transient-failure classifier. Start with timeouts, request errors, HTTP 408, HTTP 429, and HTTP 5xx. Verify that HTTP 400, 401, 403, and 404 are not retried under the exercise policy.
3. Add `Retry.backoff` with up to 2 retries, initial backoff 100 ms, jitter 0.5, and max backoff 500 ms.
4. Place a 2-second timeout before `retryWhen`. Track request counts to verify that a transient error triggers at most 3 calls to the primary service.
5. Add `onErrorResume` after retries to call the replica exactly once when the final error remains transient.
6. When the replica fails, construct `ProductUnavailableException` keeping the replica error as cause and the primary error as a suppressed exception.
7. Add the overall deadline at the end of the flow. Verify that the deadline terminates the whole process if total duration exceeds budget.
8. Write tests for all cases in the matrix below. Use `StepVerifier` to verify emitted signals and `AtomicInteger` or mock verification to count calls.

## Test Matrix

| Scenario | Expected behavior | What to verify |
|---|---|---|
| Primary succeeds immediately | Returns product from primary | Primary called once, replica not called |
| First two attempts time out, third succeeds | Returns product from primary | Primary called 3 times, replica not called |
| Primary returns HTTP 503 on all calls | After retries exhaust, reads from replica | Primary called at most 3 times, replica called once |
| Primary returns HTTP 429 | Retries then falls back if still failing | Retry limit not exceeded |
| Primary returns HTTP 400 or 401 | Propagates error to caller | Primary called once, replica not called |
| Primary times out, replica succeeds | Returns product from replica | Replica called only once |
| Both primary and replica fail | Returns `ProductUnavailableException` | Cause is replica error; suppressed contains primary error |
| Total time exceeds deadline | Terminates with overall timeout | Does not continue waiting for calls past deadline |
| Primary returns `Mono.empty()` | Completes empty per current contract | No retry and no replica call |

For backoff tests, prefer `StepVerifier.withVirtualTime` to control time and avoid making the test suite wait in real time. Create the publisher and retry policy inside the `withVirtualTime` supplier so the virtual scheduler applies from the start. For `WebClient` integration tests, use a mock HTTP server to serve status sequences like 503, 503, 200 or hold requests past the timeout threshold.

## Completion Criteria

- [ ] Retry count does not exceed 2; primary calls per subscription are at most 3.
- [ ] Only errors classified as transient trigger retries.
- [ ] Wait intervals grow progressively, include jitter, and are capped by `maxBackoff`.
- [ ] Per-attempt timeout and overall deadline are placed in the right positions.
- [ ] Fallback runs only after primary retries finish and runs only once.
- [ ] Non-retryable errors propagate without calling the replica.
- [ ] When both sources fail, the exception preserves both causes.
- [ ] Tests verify both outcomes and call counts to each source.

## Extension Questions

1. If the endpoint performs a write operation instead of a read, what conditions must be met before enabling retries? Consider idempotency keys and the possibility that the server processed the request even though the client received a timeout.
2. If multiple layers in a system each perform their own retries, how can total requests to a downstream service amplify? Propose a single owner for retry policy and a shared retry budget.
3. If the replica has staler data than the primary, how should the API express data freshness or limits on accepting stale data?
4. During a widespread outage of the primary service, how can a circuit breaker or bulkhead work alongside retries and fallbacks to protect resources?

In production, record retry counts, per-attempt latency, fallback rates, and replica failure rates with metrics. Avoid logging tokens, credentials, or sensitive data. Only retry operations with safe semantics; for write operations, design idempotency before enabling retries.
