# Recording Each Attempt and Stopping Retries on Task Cancellation

## 1. Why do retries need per-attempt recording and cancellation compliance?

In the **Safe Retries** chapter of the **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT** module, a reliable HTTP client must handle transient network errors, timeouts, 429/503 responses, and unavailable upstreams. Retries can help an operation succeed after a temporary glitch, yet they can also add load, duplicate side effects, or keep working after the caller abandoned the request.

A retry policy only operates properly when it answers four questions:

1. How many times was the request executed? Distinguish **attempt** from **retry**.
2. How did each attempt end: success, HTTP error, transport error, timeout, or cancellation?
3. Is continuing allowed? Evaluate error type, idempotency, body replayability, deadline, and retry budget.
4. Who has the authority to stop? When the caller cancels the subscription, the client disconnects, or the service shuts down, the retry chain must halt and release resources.

For example, an application sends a request to create a warehouse receipt:

- Attempt 1 sends the request, and upstream returns 503.
- The client waits out backoff and performs attempt 2.
- Attempt 2 sends the body; the server may have recorded the operation, yet the response was lost.
- The caller closes the screen and cancels the task while the client is waiting to retry.
- If the client fails to propagate cancellation down to the HTTP exchange and timer, work can continue, sending extra requests and causing unwanted side effects.

This lesson focuses on **recording each attempt, managing retry state, and stopping cleanly on cancellation**. Examples use Java 17+, Spring WebClient/Reactor, and JDK HttpClient; JDK HttpClient lifecycle notes are stated by version.

## 2. Distinguishing logical operation, attempt, and network exchange

Three concepts must be tracked separately:

| Concept | Definition | Example |
|---|---|---|
| Logical operation | One business intent from the caller | Create warehouse receipt with operation key `op-991` |
| Attempt | One application execution of a request for that logical operation | Initial POST send, followed by a second send |
| Network exchange | One actual HTTP exchange at the transport layer | Request/response, redirect, auth challenge, or internal retry |

One logical operation can span multiple attempts. One attempt can also span multiple network exchanges if the transport handles redirects or auth follow-ups. Consequently, counting Java method calls does not always equal counting requests hitting upstream.

~~~mermaid
flowchart TD
    A["Logical operation: op-991"] --> B["Attempt 1"]
    B --> C["Network exchange 1"]
    C --> D["HTTP 503"]
    D --> E["Record attempt 1 failed"]
    E --> F["Backoff"]
    F --> G["Attempt 2"]
    G --> H["Network exchange 2"]
    H --> I{"Response or error"}
    I -- "200/201" --> J["Logical operation completed"]
    I -- "503 / retryable error" --> K["Check retry budget"]
    K -- "Budget remains" --> F
    K -- "Budget exhausted" --> L["Logical operation failed"]
    I -- "Caller cancels" --> M["Stop timer, cancel exchange, cleanup"]
~~~

### 2.1. Counters to distinguish

- `attempt_number`: 1-based attempt index within a single logical operation.
- `retry_count`: number of retry decisions made after a failed attempt; the first attempt is not yet a retry.
- `network_exchange_count`: actual exchanges if observable at transport level.
- `retry_budget_remaining`: remaining retries allowed.
- `elapsed_total_ms`: time elapsed since the logical operation started.
- `attempt_elapsed_ms`: duration of each individual attempt.
- `backoff_ms`: wait time before the next attempt.
- `cancelled`: whether the logical operation or attempt was cancelled by the caller/subscriber.

If configured for max 3 retries, the maximum attempt count is normally **4**: one initial attempt plus up to three retries. Never emit `attempt_count=3` and interpret it as "3 retries."

### 2.2. Stable IDs vs. per-attempt IDs

| ID | Lifecycle | On retry |
|---|---|---|
| Operation ID | One business operation | Unchanged |
| Idempotency key | One side-effecting operation per API contract | Preserved across attempts of the same operation |
| Correlation/trace ID | Per logical operation or trace context | Usually preserved within a trace |
| Attempt ID | One individual send | Newly generated per attempt |
| Network exchange ID | One transport exchange | May differ across follow-ups |

Do not generate a new idempotency key for each retry when protecting the same operation from double execution. Conversely, the attempt ID must distinguish the first try from the second try for debugging.

## 3. Retry lifecycle: failure, decision, backoff, and next attempt

A retry policy should have distinct phases:

1. Start the logical operation and create per-subscription/per-call state.
2. Start an attempt, assign its attempt number, and record the timestamp.
3. Send the request and record the HTTP/transport outcome.
4. End the attempt, recording duration and outcome.
5. If the error is retryable, retry budget remains, and caller has not cancelled, record the retry decision.
6. Wait out bounded backoff.
7. Check deadline/cancellation before starting the next attempt.
8. Terminate the logical operation exactly once with success, error, or cancel.

~~~mermaid
sequenceDiagram
    participant Caller
    participant Policy as Retry policy
    participant Client as HTTP client
    participant Server as Upstream
    Caller->>Policy: start operation
    Policy->>Client: attempt 1
    Client->>Server: HTTP request
    Server-->>Client: 503
    Client-->>Policy: HTTP failure
    Policy->>Policy: record attempt 1
    Policy->>Policy: retry allowed?
    Policy->>Policy: wait backoff
    Policy->>Client: attempt 2
    Client->>Server: HTTP request
    Server--xClient: response lost
    Caller--xPolicy: cancel operation
    Policy->>Client: cancel in-flight request
    Policy->>Policy: record cancellation / unknown outcome
    Policy-->>Caller: cleanup complete
~~~

**Retries may only be triggered by policy-permitted errors.** Cancellation is a separate termination signal, not an HTTP status or transient error to retry.

## 4. Recording each attempt: what data is needed?

Each attempt should be logged as a structured event rather than printing a single summary line for the whole logical operation.

| Field | Example | Meaning |
|---|---|---|
| `operation_id` | `op-991` | Same business operation |
| `attempt_id` | `att-2-7f31` | Identifies the individual try |
| `attempt_number` | 2 | Sequence number of attempt start |
| `retry_count_before_attempt` | 1 | How many retries occurred prior to this attempt |
| `dependency` | `warehouse-provider` | Target system |
| `operation` | `createReceipt` | Business name |
| `method` | POST | HTTP method |
| `route_template` | `/v1/receipts` | Route without sensitive IDs |
| `started_at` | Timestamp | Start timestamp |
| `duration_ms` | 142 | Attempt duration |
| `outcome` | HTTP_ERROR | Attempt outcome |
| `http_status` | 503 | Present when HTTP response received |
| `failure_kind` | HTTP_STATUS / TIMEOUT / CONNECT | Cause classification |
| `retry_decision` | RETRY / STOP | Decision after attempt |
| `backoff_ms` | 300 | Wait time if retrying |
| `cancel_reason` | CALLER_DISCONNECTED | Reason for cancellation if known |

Not every field applies to every attempt. For example, a DNS failure has no HTTP status; caller cancellation during backoff spawns no new attempt; a timed-out attempt may not know how far the server processed it.

### 4.1. A consistent outcome set

You can define application-layer outcomes:

| Outcome | Meaning |
|---|---|
| `SUCCESS` | Response and contract accepted |
| `HTTP_ERROR` | HTTP response received, status unacceptable |
| `TRANSPORT_ERROR` | DNS, connect, TLS, or I/O failure |
| `TIMEOUT` | Configured timeout/deadline exceeded |
| `DECODE_ERROR` | Body could not be decoded per contract |
| `CANCELLED` | Caller/operation cancelled the attempt |
| `UNKNOWN_REMOTE_OUTCOME` | Unknown whether upstream committed the side effect |

Attempt outcomes and logical operation outcomes can differ. For instance, attempt 1 yields `HTTP_ERROR` 503, attempt 2 succeeds; the final logical operation outcome is `SUCCESS`. If attempt 2 is cancelled by the caller after sending the body, the logical operation may end as `CANCELLED` on the client while the remote outcome remains `UNKNOWN`.

## 5. Never share mutable state across multiple logical operations

A singleton HTTP client can serve many concurrent requests. Storing an attempt counter in a field of a singleton service causes operations to overwrite or increment a shared counter.

Wrong example:

~~~java
@Service
public class UnsafeGateway {
    private int attemptNumber; // Shared across all callers.

    public Mono<Result> create(Command command) {
        return Mono.defer(() -> {
            attemptNumber++;
            return callUpstream(command);
        });
    }
}
~~~

Two concurrent requests can jump the counter from 1 to 2 even though each operation is only on its first attempt. Logs and retry policies break.

Attempt state must be created **inside the boundary of each subscription/logical operation**:

~~~java
public Mono<Result> create(Command command) {
    return Mono.defer(() -> {
        AtomicInteger attemptNumber = new AtomicInteger();

        return Mono.defer(() -> {
            int currentAttempt = attemptNumber.incrementAndGet();
            return callUpstream(command, currentAttempt);
        }).retryWhen(retryPolicy);
    });
}
~~~

The outer `Mono.defer` creates a fresh counter per subscriber. The inner `Mono.defer` re-runs whenever retry resubscribes to the source, incrementing the attempt number for that specific logical operation.

Do not stick an `AtomicInteger` into a singleton field just for "thread safety": atomics protect increment operations, not **wrong scoping**. Each operation needs its own state.

## 6. Reactor RetrySignal: counting retries and recording decisions

In Reactor, `retryWhen(Retry)` accepts a policy defining when to retry and how to inspect the retry signal.

Example configuration:

~~~java
import java.time.Duration;
import reactor.util.retry.Retry;

Retry retryPolicy = Retry.backoff(3, Duration.ofMillis(200))
        .maxBackoff(Duration.ofSeconds(2))
        .jitter(0.25)
        .filter(this::isRetryable)
        .doBeforeRetry(signal -> {
            long retriesAlreadyPerformed = signal.totalRetries();
            Throwable failure = signal.failure();

            retryRecorder.record(
                    retriesAlreadyPerformed + 1,
                    classify(failure));
        });
~~~

Here `Retry.backoff(3, ...)` allows up to **three retries** after the initial attempt. `RetrySignal.totalRetries()` is the number of retries already performed prior to the current decision; on the first retry signal, it is 0. Therefore:

- The current attempt that just failed: `totalRetries() + 1`.
- The upcoming retry: retry index is `totalRetries() + 1`.
- The attempt about to start: attempt number is `totalRetries() + 2`.

`RetrySignal` also provides `failure()` for error classification. Never log full exception messages or response bodies; use curated failure kinds, statuses, and dependency names.

### 6.1. Filter must be an allowlist of retryable errors

~~~java
import java.io.IOException;
import org.springframework.web.reactive.function.client.WebClientRequestException;
import org.springframework.web.reactive.function.client.WebClientResponseException;

boolean isRetryable(Throwable error) {
    if (error instanceof WebClientResponseException responseError) {
        int status = responseError.getStatusCode().value();
        return status == 429 || status == 502
                || status == 503 || status == 504;
    }

    return error instanceof IOException
            || error instanceof WebClientRequestException;
}
~~~

The snippet above illustrates an allowlist. Production code must examine the specific cause of `WebClientRequestException`, deadline, operation type, and body replayability. Never retry all exceptions; specifically exclude decode/validation errors, programming bugs, 400/401/403/404/409/422, or cancellation under a generic policy.

If a timeout is emitted as `TimeoutException`, only retry when the operation is safe, deadline suffices, and the remote outcome can be reconciled. A timeout after POST does not prove the server has not processed it.

### 6.2. Record retry decisions and backoff separately

Attempt failure and retry decision are two distinct events:

- `attempt_failed`: the attempt ended with an error.
- `retry_scheduled`: the policy decided to retry and determined a delay.
- `attempt_started`: the next attempt actually began.
- `operation_cancelled`: the caller cancelled before the next attempt started.

You can use `doBeforeRetry` to record retry decisions; backoff duration can come from `RetrySignal`/policy or orchestration. Never emit `attempt_started` right when scheduling a retry: the caller may cancel while waiting, meaning that attempt never happens.

## 7. WebClient example: recording each attempt and the whole operation

The example below uses isolated state per subscription. `AttemptRecorder` and `OperationRecorder` are application-defined abstractions for emitting safe metrics/logs.

~~~java
import java.time.Duration;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.concurrent.atomic.AtomicReference;

import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;
import reactor.core.publisher.SignalType;
import reactor.util.retry.Retry;

public final class ReceiptGateway {
    private final WebClient client;
    private final AttemptRecorder attemptRecorder;
    private final OperationRecorder operationRecorder;

    public ReceiptGateway(
            WebClient client,
            AttemptRecorder attemptRecorder,
            OperationRecorder operationRecorder) {
        this.client = client;
        this.attemptRecorder = attemptRecorder;
        this.operationRecorder = operationRecorder;
    }

    public Mono<Receipt> create(
            CreateReceipt command,
            String operationId,
            String idempotencyKey) {

        return Mono.defer(() -> {
            AtomicInteger attemptCounter = new AtomicInteger();
            long operationStarted = System.nanoTime();

            Retry retryPolicy = Retry.backoff(
                            2, Duration.ofMillis(200))
                    .maxBackoff(Duration.ofSeconds(2))
                    .filter(this::isRetryable)
                    .doBeforeRetry(signal ->
                            operationRecorder.retryScheduled(
                                    operationId,
                                    signal.totalRetries() + 1,
                                    classify(signal.failure())));

            Mono<Receipt> attempts = Mono.defer(() -> {
                int attempt = attemptCounter.incrementAndGet();
                long attemptStarted = System.nanoTime();
                AtomicReference<Throwable> failure =
                        new AtomicReference<>();

                return client.post()
                        .uri("/v1/receipts")
                        .header("Idempotency-Key", idempotencyKey)
                        .header("X-Operation-ID", operationId)
                        .header("X-Attempt-Number",
                                Integer.toString(attempt))
                        .bodyValue(command)
                        .retrieve()
                        .bodyToMono(Receipt.class)
                        .doOnNext(receipt ->
                                attemptRecorder.responseReceived(
                                        operationId,
                                        attempt,
                                        receipt))
                        .doOnError(failure::set)
                        .doFinally(signal -> {
                            long elapsed = System.nanoTime()
                                    - attemptStarted;
                            attemptRecorder.finished(
                                    operationId,
                                    attempt,
                                    signal,
                                    elapsed,
                                    failure.get());
                        });
            });

            return attempts
                    .retryWhen(retryPolicy)
                    .doFinally(signal ->
                            operationRecorder.finished(
                                    operationId,
                                    signal,
                                    System.nanoTime()
                                            - operationStarted));
        });
    }

    private boolean isRetryable(Throwable error) {
        // Implement status/transport allowlist and check operation policy.
        return false;
    }

    private String classify(Throwable error) {
        // Return controlled label; never use exception message as a label.
        return error.getClass().getSimpleName();
    }
}
~~~

`Receipt`, `CreateReceipt`, `AttemptRecorder`, and `OperationRecorder` are illustrative types to be defined by the application. `responseReceived(...)` should not log the full DTO if it contains sensitive data; log only permitted outcomes/statuses or codes.

### 7.1. Why place `doFinally` both inside and outside retry?

- `doFinally` **inside** the attempt source: runs whenever an attempt finishes via complete, error, or cancel.
- `doFinally` **outside** `retryWhen`: runs once for the logical operation subscription after retries finish, final error, or caller cancellation.

When attempt 1 fails and a retry triggers, attempt 1's `doFinally` receives `ON_ERROR`. When attempt 2 succeeds, attempt 2's `doFinally` receives `ON_COMPLETE`. Finally, the outer `doFinally` records the logical operation finishing.

If the caller cancels during backoff, no new attempt starts. The outer `doFinally` receives `CANCEL`; the earlier failed attempt still emitted its `ON_ERROR` event.

### 7.2. Never let the recorder alter the request outcome

Recorder/metrics callbacks must be fast, non-blocking, and never throw exceptions into the reactive pipeline. If logging or publishing events requires I/O, offload to a proper telemetry mechanism with bounded buffers. A failing metrics exporter must never turn an otherwise successful HTTP request into a failure.

Avoid logging full headers/bodies when recording attempts. Essential fields are dependency, operation, attempt number, failure kind, status, duration, and normalized cancellation reason.

## 8. RetryWhen and cancellation: cancellation is not a retryable error

In Reactive Streams, downstream can cancel a subscription via `cancel()`. In Reactor, cancelling a subscription is a control signal, not `onError`.

When the caller cancels:

- Upstream publishers receive cancellation if propagation is supported.
- The HTTP connector may cancel the active request or stop reading the body.
- Any waiting backoff timer is cancelled.
- `doFinally` can observe `SignalType.CANCEL`.
- `retryWhen` is not triggered merely because the subscription was cancelled.

**Never write a retry policy that turns cancellation into a transient error.** Cancellation usually means the caller no longer wants the result, or the service is shutting down. Retrying after cancellation keeps consuming resources against the caller's intent.

### 8.1. Distinguishing cancel from timeout

These two cases differ:

| Situation | Downstream signal | Can retry happen? |
|---|---|---|
| Caller disconnects and cancels subscription | `CANCEL` | No; subscription stopped |
| Service explicitly disposes subscription | `CANCEL` | No |
| `Mono.timeout(...)` expires | Usually emits `TimeoutException` then cancels upstream | Possibly, if filter permits |
| Transport connect/read timeout | Error signal per connector | Possibly, per allowlist and budget |
| Thread interrupted in synchronous code | `InterruptedException`/interrupt flag | Must stop and preserve interrupt |
| HTTP 503 | HTTP error signal | Possibly per policy |

Timeout operators normally convert expiration into an error downstream, so a retry policy wrapped outside it may receive `TimeoutException`. If you do not want that timeout retried, exclude it in the filter or place an overall deadline outside the entire retry chain.

### 8.2. Cancelling during backoff

Suppose attempt 1 fails and the retry policy waits 10 seconds, but the caller cancels after 200 ms. Desired outcome:

1. Record attempt 1 failed.
2. Record retry was scheduled if the policy made that decision.
3. Cancel the timer/backoff.
4. Do not start attempt 2.
5. Record the logical operation ending with `CANCEL`.
6. Issue no further network requests.

Do not record attempt 2 as failed or cancelled if attempt 2 **never started**. Emit `retry_abandoned` or `operation_cancelled_during_backoff` if you need to distinguish that phase.

## 9. Cancelling while an HTTP request is in flight

When cancellation arrives while a request has been sent, the client must propagate cancellation down to transport. With WebClient/Reactor Netty, cancellation propagates through the reactive subscription, and the connector can abort the exchange, close/discard the body, or release the connection depending on protocol state.

However, **cancel is not rollback**:

- The server may have received the entire body.
- The server may have committed a database transaction.
- The response may already be on its way back when the caller cancels.
- Partial response data may have been read.
- A stream may break after emitting several events.

Thus, the client seeing `CANCEL` is insufficient to conclude the business action failed or never occurred.

### 9.1. Example recording cancellation

~~~java
import java.util.concurrent.atomic.AtomicBoolean;
import reactor.core.publisher.Mono;
import reactor.core.publisher.SignalType;

AtomicBoolean cancelled = new AtomicBoolean();

Mono<String> source = Mono.<String>never()
        .doOnCancel(() -> cancelled.set(true))
        .doFinally(signal -> {
            if (signal == SignalType.CANCEL) {
                metrics.operationCancelled();
            }
        });

Disposable subscription = source.subscribe();
subscription.dispose();

assert cancelled.get();
~~~

This snippet illustrates a publisher's lifecycle. In a real HTTP client, replace `Mono.never()` with a WebClient request; never call `dispose()` immediately outside tests unless intending to cancel the operation.

### 9.2. Cancelling response bodies and releasing resources

When reading a streaming response:

~~~java
Flux<Event> stream = webClient.get()
        .uri("/v1/events")
        .retrieve()
        .bodyToFlux(Event.class)
        .doFinally(signal -> {
            if (signal == SignalType.CANCEL) {
                streamMetrics.cancelled();
            }
        });
~~~

When the subscriber uses `take(n)`, `timeout`, or explicit disposal, cancellation travels upstream. The connector is responsible for cleaning up exchange resources. With low-level APIs handling `DataBuffer`, `InputStream`, or raw responses, the application must honor ownership and release/close appropriately; never keep body streams past the response lifecycle.

## 10. Ensuring cleanup runs exactly once

A request may hold resources such as:

- A connection lease from a pool.
- A response body/`InputStream`.
- Upload/download file handles.
- Temporary files or buffers.
- Semaphore/bulkhead permits.
- Timers/scheduled tasks.
- Tracing spans or operation contexts.

Cleanup must run on complete, error, **and** cancel. For asynchronous resources, Reactor provides `usingWhen` to declare cleanup across all termination paths.

~~~java
Mono<Result> operation = Mono.usingWhen(
        acquirePermit(),
        permit -> callPartner()
                .doFinally(signal ->
                        attemptMetrics.finished(signal)),
        permit -> releasePermit(permit),
        (permit, error) -> releasePermit(permit),
        permit -> releasePermit(permit)
);
~~~

`acquirePermit()`, `callPartner()`, and `releasePermit(...)` are illustrative application APIs. `usingWhen` provides cleanup paths for complete, error, and cancel. When retries exist, decide whether a resource is **per attempt** or **for the entire logical operation**:

- Concurrency permits may be held for the whole logical operation including backoff, or only per attempt; choose per bulkhead semantics.
- Connection leases typically belong to an attempt/exchange and must release when the attempt ends.
- A file upload source must be recreated/rewound per attempt if retries are allowed.
- An idempotency key belongs to the logical operation and stays constant across attempts.

Do not rely on a standalone `doFinally` for async cleanup that needs awaiting; use appropriate lifecycle APIs when cleanup must finish before signaling completion.

## 11. Recording retry budget and stopping before deadline expiry

A policy should examine total elapsed time, not just retry counts.

Suppose the caller permits at most 4 seconds:

- Attempt 1 takes 1.2 seconds.
- Expected backoff is 500 ms.
- Attempt 2 expects to need at least 1.5 seconds.
- 800 ms remain for decoding and returning the result.

Looking only at `maxRetries=3`, the policy might start another attempt even though the overall deadline lacks sufficient time. Check remaining time both before scheduling and before starting an attempt.

### 11.1. Logical deadline and attempt timeout

| Limit | Scope | How to use |
|---|---|---|
| Attempt timeout | One HTTP call | Limits response/connect/read at transport |
| Backoff cap | Wait between attempts | Never wait longer than policy/deadline |
| Max retries | Retries after error | Prevents infinite retries |
| Logical deadline | Whole operation | Covers attempts, backoff, and processing |
| Cancellation | Caller no longer needs result | Immediately stops further steps and cleans up |

Example checking deadline before an attempt:

~~~java
Mono<Result> createWithDeadline(
        Command command,
        Instant deadline) {

    return Mono.defer(() -> {
        Duration remaining = Duration.between(
                Instant.now(), deadline);

        if (remaining.isNegative() || remaining.isZero()) {
            return Mono.error(new OperationDeadlineExceeded());
        }

        return callPartner(command)
                .timeout(remaining);
    });
}
~~~

This snippet illustrates checking a deadline for one attempt; inside a retry chain, recompute `remaining` on every resubscription via `Mono.defer`. `Instant` is handy for cross-process deadlines; when measuring durations within a single process, use `System.nanoTime()` to avoid wall-clock adjustments.

### 11.2. Backoff must be bounded by remaining time

Never schedule a 5-second backoff retry when only 500 ms remain on the logical deadline. The policy can stop with the last error/deadline exceeded or return an unknown outcome per business rules. If the server returns `Retry-After`, evaluate it alongside the deadline; never wait past the caller's budget.

## 12. Preserving idempotency and body replayability across attempts

Retries are only safe when the request can be resent and the server handles repeats per contract.

### 12.1. Keeping the same idempotency key

~~~java
String operationId = operationIdProvider.next();
String idempotencyKey = operationId;

Mono<Receipt> result = Mono.defer(() ->
        webClient.post()
                .uri("/v1/receipts")
                .header("Idempotency-Key", idempotencyKey)
                .header("X-Operation-ID", operationId)
                .bodyValue(command)
                .retrieve()
                .bodyToMono(Receipt.class))
        .retryWhen(retryPolicy);
~~~

`operationId` and `idempotencyKey` are generated **outside the attempt publisher** yet within the logical operation scope. Hence resubscriptions use the same key. Never generate a new key inside each attempt's `Mono.defer`.

The server must support idempotency and define retention/behavior for that key; the client merely sending a header cannot protect side effects if the server ignores it.

### 12.2. Body must be replayable

These bodies can typically be recreated:

- Immutable DTOs/records re-serialized per attempt.
- Size-bounded byte arrays held in memory.
- Files reopenable from the beginning via a resource supplier.
- Cold publishers capable of deterministically regenerating content.

Bodies at risk of not being replayable:

- Partially read `InputStream`s.
- Hot `Flux<DataBuffer>` or single-emit sources.
- Closed/deleted file streams.
- Uploads pulling data directly from a socket.
- Request bodies with side effects on subscription.

Put body creation inside a per-attempt factory if the source can regenerate; never reuse a consumed `InputStream`. If non-replayable, stop retrying or use a server-supported resumable/chunked upload protocol.

## 13. Retrying a Flux: avoid re-emitting already-delivered items

With `Mono<T>`, usually no business value has been emitted before an error occurs. With `Flux<T>`, the publisher may have emitted many items before hitting a failure.

Example:

~~~java
Flux<Event> events = webClient.get()
        .uri("/v1/events")
        .retrieve()
        .bodyToFlux(Event.class)
        .retryWhen(retryPolicy);
~~~

If the server already emitted Events A, B, C and then the connection resets, `retryWhen` can re-subscribe from the beginning. The caller may receive A, B, C a second time. This is **duplicate delivery**—not necessarily a duplicate business operation, yet capable of making consumers process items twice.

Countermeasures:

1. Stream API provides a cursor/offset or `Last-Event-ID`.
2. Persist checkpoints after the consumer successfully processes an event.
3. Reconnect from the committed checkpoint, not from the start.
4. Deduplicate by stable event ID at the consumer.
5. Make consumer side effects idempotent.
6. Cap reconnect attempts and stream lifetime.
7. Record `stream_attempt`, `last_committed_cursor`, and received event counts.

For streams lacking cursors or event IDs, `retryWhen` alone cannot guarantee exactly-once processing. Design server contracts or accept at-least-once delivery with deduplication.

### 13.1. `totalRetriesInARow` and transient errors

Reactor offers `RetrySignal.totalRetriesInARow()` and `.transientErrors(true)` to count consecutive retries since the last emitted value. This helps for long-lived streams experiencing intermittent failures between successful segments. However, emitting an event does not prove the consumer committed its side effect. Resetting the retry counter does not replace checkpoints, dedup, or logical stream lifetime policies.

## 14. Cancellation in synchronous code: interruption must be preserved

In synchronous code using RestClient, Apache classic, or JDK `HttpClient.send(...)`, cancellation is commonly expressed via thread interruption, task cancellation, or an application token.

A retry loop must check interrupts before starting an attempt and during backoff:

~~~java
import java.io.IOException;
import java.time.Duration;

public Result executeWithRetry(
        Command command,
        int maxAttempts,
        Sleeper sleeper) throws IOException, InterruptedException {

    for (int attempt = 1; attempt <= maxAttempts; attempt++) {
        if (Thread.currentThread().isInterrupted()) {
            throw new InterruptedException("Operation interrupted");
        }

        long started = System.nanoTime();
        try {
            Result result = callPartner(command);
            recordAttempt(attempt, "SUCCESS",
                    System.nanoTime() - started);
            return result;
        } catch (IOException error) {
            recordAttempt(attempt, "TRANSPORT_ERROR",
                    System.nanoTime() - started);

            if (!isRetryable(error) || attempt == maxAttempts) {
                throw error;
            }

            try {
                sleeper.sleep(backoffFor(attempt));
            } catch (InterruptedException interrupted) {
                Thread.currentThread().interrupt();
                throw interrupted;
            }
        }
    }

    throw new IllegalStateException("Unreachable");
}
~~~

`Sleeper`, `callPartner`, `recordAttempt`, `isRetryable`, and `backoffFor` are illustrative abstractions. Crucially, when sleeping is interrupted, the code restores the interrupt flag and exits the retry loop.

**Never catch `InterruptedException` and ignore it.** Continuing to retry prevents the service from shutting down cleanly or keeps executing work after the executor requested termination.

### 14.1. Distinguishing interruption from I/O errors

- `InterruptedException` during backoff sleep is usually a stop signal from the caller/executor.
- `IOException` from connection reset may be retryable depending on the operation.
- `InterruptedIOException` can represent interrupted I/O or timeouts in some APIs; inspect cause and contract rather than treating every instance as caller cancel.
- `CancellationException` can arise from Future APIs; do not retry it like an upstream error.

## 15. JDK HttpClient `sendAsync`: cancelling CompletableFuture

JDK `HttpClient.sendAsync(...)` returns a `CompletableFuture`. The caller can cancel the future if the task is no longer needed:

~~~java
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.util.concurrent.CompletableFuture;

CompletableFuture<HttpResponse<String>> future =
        client.sendAsync(
                request,
                HttpResponse.BodyHandlers.ofString());

future.whenComplete((response, error) -> {
    if (error != null) {
        recordAsyncFailure(error);
    } else {
        recordHttpResponse(response.statusCode());
    }
});

// When the owner/caller decides to cancel:
boolean cancellationRequested = future.cancel(true);
recordCancellationRequested(cancellationRequested);
~~~

`cancel(true)` requests cancelling the future and related work per API. It **does not guarantee the server never received or processed the request**. With streaming request body publishers or response body handlers, clarify ownership and lifecycle; cancelling the future does not replace closing streams already handed to the application.

When using `orTimeout(...)`, the future can complete exceptionally with a timeout; that is a timeout outcome, distinct from caller cancellation. Retry policies must classify them separately.

## 16. Never retry after caller cancellation: places where work accidentally continues

| Anti-pattern | Why it is wrong | How to fix |
|---|---|---|
| Scheduling retries on an independent scheduler unattached to subscription | Timer keeps running after caller cancels | Use Reactor `retryWhen` or cancellable tasks |
| Calling `subscribe()` inside a service to run in background | Caller cancelling returned publisher does not cancel detached subscription | Return publisher to owner or manage task handle explicitly |
| Using `onErrorResume` to convert all errors to defaults | Masks failures and may trigger downstream flows | Match specific exceptions |
| Catching `InterruptedException` and continuing loop | Ignores stop request | Restore interrupt and exit |
| Putting attempt counter in singleton field | Concurrent operations corrupt shared state | Scope state inside `defer`/per-call boundary |
| Logging `attempt_started` when scheduling retry | Caller may cancel before attempt begins | Separate `retry_scheduled` and `attempt_started` |
| Retrying every `TimeoutException` | Can resend committed side effects | Check idempotency and remote outcome |
| Retrying Flux from start after emitting items | Consumer receives duplicate events | Cursors/checkpoints/dedup |
| Cleanup only inside `onComplete` | Skips cleanup on error/cancel | Use `doFinally`/`usingWhen` or resource owners |
| Logging response bodies/tokens in attempt logs | Leaks sensitive data | Allowlist metadata only |
| Retrying consumed InputStream body | Subsequent request sends missing/broken body | Create fresh stream from replayable source |
| Creating background subscription without saving Disposable | No handle left to cancel | Return publisher or track task handle by owner |

## 17. Observability: one logical operation, multiple attempts

Maintain two layers of events/metrics.

### 17.1. Operation-level telemetry

Recorded once per logical operation:

- Operation ID.
- Dependency and operation name.
- Total duration.
- Total attempts/retries.
- Final outcome: SUCCESS, ERROR, CANCELLED, or UNKNOWN.
- Cancellation reason if known.
- Deadline/budget consumed.
- Whether reconciliation is required.

### 17.2. Attempt-level telemetry

Recorded once for every attempt that actually starts:

- Attempt number and attempt ID.
- Start/end/duration.
- HTTP status if present.
- Failure kind/cause category.
- Response bytes or event count if needed and safe.
- Retry decision and backoff.
- Cancel/cleanup result.

Structured log example:

~~~json
{
  "event": "http_attempt_finished",
  "operationId": "op-991",
  "attemptId": "att-2-7f31",
  "attemptNumber": 2,
  "dependency": "warehouse-provider",
  "operation": "createReceipt",
  "method": "POST",
  "routeTemplate": "/v1/receipts",
  "outcome": "HTTP_ERROR",
  "httpStatus": 503,
  "durationMillis": 142,
  "retryDecision": "RETRY"
}
~~~

And when the caller cancels during backoff:

~~~json
{
  "event": "http_operation_finished",
  "operationId": "op-991",
  "attemptsStarted": 1,
  "retryCount": 1,
  "outcome": "CANCELLED",
  "cancelPhase": "BACKOFF",
  "nextAttemptStarted": false,
  "remoteOutcome": "NOT_DETERMINED"
}
~~~

These are illustrative examples. Never log `Authorization`, `Cookie`, request bodies, response bodies, or URL queries containing secrets/PII. Never use operation IDs or attempt IDs as Prometheus metric labels, as cardinality will grow unbounded; IDs belong in logs/traces. Metrics should use low-cardinality labels like dependency, operation, outcome, and status class.

### 17.3. Do not double-count attempts

If attempts are measured in `doFinally` inside the publisher while a transport interceptor also counts network exchanges, give them distinct names:

- `http_client_attempts_total`: number of attempts started by the application.
- `http_network_exchanges_total`: exchanges observed at transport.
- `http_retry_decisions_total`: number of times policy decided to retry.
- `http_operations_cancelled_total`: number of cancelled logical operations.

A single attempt with redirects or auth challenges can generate multiple network exchanges. Never sum these metrics into one ambiguous number.

## 18. Testing retries and cancellation with StepVerifier

Reactor Test provides `StepVerifier` to verify signals and timing in publishers. Tests must prove both attempt counts and that cancellation stops retries.

### 18.1. Two retries then success

~~~java
import java.io.IOException;
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;
import reactor.util.retry.Retry;

@Test
void recordsAttemptsAndSucceedsAfterTwoRetries() {
    AtomicInteger attempts = new AtomicInteger();

    Mono<String> source = Mono.defer(() -> {
        int current = attempts.incrementAndGet();
        if (current < 3) {
            return Mono.error(new IOException("temporary"));
        }
        return Mono.just("ok");
    }).retryWhen(Retry.max(2));

    StepVerifier.create(source)
            .expectNext("ok")
            .verifyComplete();

    assertEquals(3, attempts.get());
}
~~~

The test verifies three attempts consisting of one initial call and two retries. Real tests should also assert attempt events, retry decisions, and duration/budget.

### 18.2. Cancelling during backoff: no subsequent attempt

~~~java
import java.io.IOException;
import java.time.Duration;
import java.util.concurrent.atomic.AtomicInteger;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;
import reactor.util.retry.Retry;

@Test
void cancellationDuringBackoffPreventsNextAttempt() {
    AtomicInteger attempts = new AtomicInteger();

    Mono<String> source = Mono.defer(() -> {
        attempts.incrementAndGet();
        return Mono.error(new IOException("temporary"));
    }).retryWhen(
            Retry.fixedDelay(5, Duration.ofSeconds(30)));

    StepVerifier.create(source)
            .thenCancel()
            .verify();

    assertEquals(1, attempts.get());
}
~~~

The source emits an error immediately on attempt 1 and a retry is scheduled after a long delay. `StepVerifier` cancels the subscription before the timer fires. Asserting `attempts == 1` proves the next attempt never started.

### 18.3. Cancelling an in-flight publisher

~~~java
import java.util.concurrent.atomic.AtomicBoolean;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

@Test
void cancellationPropagatesToUpstream() {
    AtomicBoolean upstreamCancelled = new AtomicBoolean();

    Mono<String> source = Mono.<String>never()
            .doOnCancel(() -> upstreamCancelled.set(true));

    StepVerifier.create(source)
            .thenCancel()
            .verify();

    assertTrue(upstreamCancelled.get());
}
~~~

This test verifies cancellation propagation on a synthetic publisher. You still need integration tests with a real HTTP test server to verify the actual connector aborts/cancels the request and releases connections on caller cancellation.

### 18.4. Using virtual time to test backoff

~~~java
StepVerifier.withVirtualTime(() -> {
    AtomicInteger attempts = new AtomicInteger();

    return Mono.defer(() -> {
        int current = attempts.incrementAndGet();
        if (current < 2) {
            return Mono.error(new IOException("temporary"));
        }
        return Mono.just("ok");
    }).retryWhen(
            Retry.fixedDelay(1, Duration.ofSeconds(10)));
})
.thenAwait(Duration.ofSeconds(10))
.expectNext("ok")
.verifyComplete();
~~~

Virtual time requires the publisher/scheduler to be created inside `withVirtualTime`'s supplier. Creating the publisher beforehand may capture a real scheduler and prevent controlling time as expected.

## 19. Real HTTP testing: caller cancels after server already received request

A test server can record requests, hold responses, or close sockets to verify:

1. Client sends attempt 1.
2. Server records operation ID/idempotency key.
3. Server delays the response or closes the connection.
4. Caller cancels before backoff finishes.
5. Client sends no new attempt.
6. Server may already have received attempt 1; tests must distinguish **no attempt 2** from **server never processed attempt 1**.

### 19.1. Test matrix

| Scenario | Assertions needed |
|---|---|
| 503 error then successful retry | Attempt count, retry count, final success |
| Retry budget exhausted | No attempt past limit |
| Caller cancels before first attempt | Zero HTTP requests |
| Caller cancels during backoff | Next attempt never starts |
| Caller cancels mid-exchange | Connector receives cancel; resource cleanup observed |
| Timeout operator | Emits timeout error, retries per filter if allowed |
| Caller cancels while timeout is waiting | Cancel distinguished from timeout |
| Service shutdown | Stops accepting new operations, cancels/awaits running ones |
| POST body received by server then response lost | Remote outcome UNKNOWN; same idempotency key |
| Flux emitted several events then failed | Reconnects from cursor, no unintended duplicate processing |
| Non-replayable InputStream body | Retry rejected or fresh body source created |
| Recorder/metrics exporter fails | Does not alter business outcome |
| Two concurrent logical operations | Attempt counters remain isolated |
| One operation with multiple attempts | Operation ID unchanged, attempt IDs differ |

### 19.2. Verifying event ordering

For a logical operation with one failure followed by cancellation during backoff, the expected event sequence is:

~~~text
operation_started
attempt_started(attempt=1)
attempt_failed(attempt=1)
retry_scheduled(retry=1)
operation_cancelled(phase=backoff)
operation_finished(outcome=CANCELLED)
~~~

There must be no:

~~~text
attempt_started(attempt=2)
~~~

because attempt 2 never began. If cancellation occurs during attempt 2, then `attempt_started(2)` and an attempt-finished event carrying `CANCEL` must appear, followed by the logical operation ending as `CANCEL`.

## 20. Practical scenario: creating a warehouse receipt with retries

An application sends a command to create a warehouse receipt to the Warehouse API:

- `POST /v1/receipts` takes a command and `Idempotency-Key`.
- Server may return 201 with receipt ID.
- When overloaded, server returns 503 or 429 with `Retry-After`.
- Occasionally, the response is lost after the server recorded the receipt.
- The caller can cancel by closing the screen or when the gateway disconnects the request.
- A background worker may continue processing if business rules permit, but it must be a separate job with clear ownership.

Design to complete:

1. Generate one operation ID and idempotency key for the logical operation.
2. Create the attempt counter inside `Mono.defer` so each subscription has isolated state.
3. Record `attempt_started`, `attempt_finished`, `retry_scheduled`, and `operation_finished`.
4. Retry only permitted 429/503/transport failures, capped by budget.
5. Parse `Retry-After`, apply jittered backoff, and check deadline before scheduling.
6. Preserve the idempotency key across attempts.
7. When caller cancels during backoff, start no new attempt.
8. When caller cancels mid-request, cancel publisher/transport and release response body/connection.
9. If response is lost after the server received POST, record `UNKNOWN_REMOTE_OUTCOME` and query operation by key before creating a new operation.
10. Test with StepVerifier, virtual time, and an HTTP test server; verify actual request counts received by the server.

**Pass criteria:** each attempt is recorded exactly once, the logical operation has a clear final outcome, cancellation stops timers/requests and cleans up resources, no retries happen after cancel, and no duplicate side effects occur.

## 21. Common design mistakes

| Mistake | Consequence | How to fix |
|---|---|---|
| Counting retries as attempts | Misreports call counts | Max attempts = 1 + max retries |
| Attempt state in singleton field | Cross-contaminates caller metrics | Per-subscription isolated state |
| Recording attempt before retry timer finishes | Counts attempts that never happened | Separate `retry_scheduled` and `attempt_started` |
| Treating cancellation as retryable IOException | Work continues after caller left | Cancellation is a terminal signal |
| Calling `subscribe()` inside service | Spawns subscription detached from caller | Return publisher or manage task handle |
| Using `doOnError` as sole cleanup | Skips cleanup on cancel/complete | `doFinally`/`usingWhen` per ownership |
| Ignoring interrupts | Shutdown fails to stop workers | Restore interrupt and exit |
| Blindly retrying POST timeouts | Duplicate transactions | Idempotency keys/reconciliation |
| Retrying Flux from the beginning | Duplicate events | Cursors/checkpoints/dedup |
| Generating idempotency key inside attempt | Each retry becomes a new operation | Generate key once per logical operation |
| Reusing an already-read InputStream | Subsequent attempt body is incomplete | Replayable body source |
| Retrying without checking deadline | Results arrive after caller gave up waiting | Overall deadline and budget before every attempt |
| Logging raw exceptions/bodies | Leaks tokens/PII | Allowlisted structured metadata |
| Not testing cancellation | Undetected lingering timers/requests | StepVerifier + integration tests |

## 22. Pre-production review checklist

1. Are logical operation, attempt, and network exchange clearly distinguished?
2. Does attempt number start at 1 and is retry count tracked separately?
3. Is attempt state scoped individually per subscription/call?
4. Does every attempt emit start, finish, duration, and outcome events?
5. Are retry decisions/backoffs logged separately from `attempt_started`?
6. Does the filter allowlist retryable errors and exclude decode/validation/cancellation?
7. Is `maxRetries` clearly understood as retries after the initial attempt?
8. Does caller cancellation propagate to HTTP publishers, transport, timers, and resource cleanup?
9. Are timeout operators distinguished from caller cancellation?
10. Does synchronous code preserve thread interrupts and halt backoff?
11. Is the request body safely replayable for every attempt?
12. Does the idempotency key remain unchanged for the same logical operation?
13. Is the retry budget bounded by an overall deadline?
14. Do Flux reconnects use cursors/checkpoints and deduplication?
15. Are response bodies, connection leases, files, and permits cleaned up on complete/error/cancel?
16. Do metrics/logs separate operation-level from attempt-level?
17. Do tests prove zero subsequent attempts when cancelled during backoff?
18. Do tests verify the remote outcome can still be unknown after cancel/timeout?

## 23. References

- [Project Reactor — Retry](https://projectreactor.io/docs/core/release/api/reactor/util/retry/Retry.html): `Retry`, `RetrySignal`, retry counts, and hooks.
- [Project Reactor — RetryBackoffSpec](https://projectreactor.io/docs/core/release/api/reactor/util/retry/RetryBackoffSpec.html): backoff, jitter, filters, and retry hooks.
- [Project Reactor — Mono API](https://projectreactor.io/docs/core/release/api/reactor/core/publisher/Mono.html): `retryWhen`, `doFinally`, cancellation, and timeout.
- [Project Reactor — Reference Guide](https://projectreactor.io/docs/core/release/reference/): Reactive Streams, cancellation, context, and resource lifecycle.
- [Spring WebFlux — WebClient](https://docs.spring.io/spring-framework/reference/web/webflux-webclient.html): reactive requests/responses and connector integration.
- [Java HttpClient API](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpClient.html): `sendAsync`, `CompletableFuture` cancellation, and Java 21 lifecycle.
- [HTTP Semantics — RFC 9110](https://www.rfc-editor.org/rfc/rfc9110): method semantics, idempotency, and response behavior.

## 24. Key takeaways

1. **Logical operation, attempt, and network exchange are three distinct units.** One operation has multiple attempts; each attempt may have multiple exchanges.
2. **Record attempts at the execution boundary**, not when merely scheduling backoff.
3. **Scope attempt state per subscription/call**, never as shared mutable counters on singleton services.
4. **`RetrySignal`** reports retries already performed and the failure; distinguish retry count from attempt number.
5. **Cancellation is not a retryable error.** When the caller cancels, stop backoff, cancel the request, and run cleanup.
6. **Timeouts differ from caller cancellation.** A timeout can emit an error signal and should only be retried if policy allows, deadline suffices, and the operation is safe.
7. **Cancel does not roll back the server.** After a POST timeout/cancel, the remote outcome may be `UNKNOWN`; use idempotency keys and reconciliation.
8. **Bodies must be replayable** to retry; consumed streams cannot rewind automatically.
9. **Retrying a Flux can re-emit events.** Use cursors/checkpoints, event IDs, and idempotent consumers.
10. **Measure both operation and attempt.** Record outcomes, durations, retry decisions, cancellation phases, and resource cleanup with safe metadata.

Accurately recording each attempt and honoring cancellation turns retries into a bounded recovery mechanism. Clients stop at the right time, release resources, avoid sending requests after the caller has gone, and preserve the ability to reconcile operations the server may have already processed.
