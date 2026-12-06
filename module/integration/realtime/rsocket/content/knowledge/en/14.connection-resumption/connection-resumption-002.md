# Reconnecting with backoff, jitter, and finite attempts

## Lesson objectives

An RSocket connection can be interrupted by unstable networks, server restarts, proxy connection closures, or rolling deployments. A client needs a reconnection policy that is patient enough to ride out transient failures, while still bounded so it does not put extra pressure on a struggling system.

After this lesson, you will be able to:

- Distinguish transient connection errors from configuration or authentication errors that require immediate attention.
- Design bounded exponential backoff and add jitter to spread out retry attempts.
- Set a finite number of attempts and an overall deadline for the connection process.
- Implement asynchronous retries using Reactor.
- Prevent multiple concurrent threads from spawning multiple reconnect loops for the same client.
- Distinguish opening a new connection/session from restoring an RSocket session via resume.
- Handle in-flight requests and uncertain business state when a connection drops.

## Why shouldn't you reconnect continuously?

Suppose a server just restarted and thousands of clients detect the closed connection at roughly the same time. If every client reconnects immediately, the server can get hit by a massive spike of load right as it is recovering. If the connections fail, clients keep retrying continuously, creating a retry storm.

A good retry policy needs to balance three goals:

- **Resilience:** keep trying when the failure is likely transient.
- **Load bounding:** reduce attempt frequency when the server is not ready.
- **Predictable wait time:** terminate after a defined attempt count or deadline.

Reconnecting is an asynchronous activity. You should not use tight loops or `Thread.sleep()` on an event loop to wait for the next attempt. Let the reactive library's scheduler manage the delay and resume the pipeline when it is time to retry.

## Classifying errors before retrying

Not every error should be retried. First, determine whether the error is capable of resolving on its own.

| Error category | Examples | Handling approach |
|---|---|---|
| Transient | Connection reset, server restarting, network timeout | Retry with backoff and limits |
| Overload | Server rejects or temporarily refuses new connections | Retry more slowly, with jitter; respect retry-after signals if provided by the application |
| Configuration | Wrong host, port, transport route, or MIME type | Stop and fix configuration |
| Authentication/Authorization | Expired credentials, invalid token, access denied | Refresh credentials or fix permissions; do not retry blindly |
| Incompatibility | Both sides disagree on protocol or serialization | Fix version/configuration |
| Programming bug | Null, bean initialization failure, or non-connection exception | Fix the bug; do not treat as a network error |

An error classification predicate should be based on the specific exceptions of the transport, client, and framework in use. Avoid blanket rules like "retry every exception," because that hides configuration mistakes and can cause the system to retry indefinitely.

For authentication errors, retry only after an action changes the condition—such as successfully refreshing a token. Resending the same invalid credentials generally will not make the error go away.

## Exponential backoff

Backoff increases the wait interval after each failed attempt. A common formula is:

d(n) = min(d(max), d(base) × 2^(n-1))

Where:

- d(base) is the initial delay.
- n is the retry attempt number.
- d(max) is the maximum delay.

For example, with an initial delay of 250 ms and a cap of 4 seconds:

| Retry attempt | Delay before jitter |
|---:|---:|
| 1 | 250 ms |
| 2 | 500 ms |
| 3 | 1,000 ms |
| 4 | 2,000 ms |
| 5 onward | Max 4,000 ms |

Backoff helps the client reduce connection frequency when failures persist. The maximum cap prevents delays from growing excessively large and unpredictable.

Backoff does not mean requests are queued safely. If the application needs to hold commands while disconnected, you must design a dedicated bounded queue with a time-to-live and an overflow policy.

## Jitter prevents synchronized retries

If all clients use the same fixed interval or identical exponential backoff schedule, they can end up retrying at virtually the same instant. This phenomenon is commonly known as a *thundering herd*.

**Jitter** adds a random component to the wait time. As a result, clients spread their attempts over a time window instead of reconnecting in lockstep.

~~~mermaid
flowchart TD
    E[Connection lost] --> B[Calculate exponential backoff]
    B --> J[Apply random jitter]
    J --> W[Wait asynchronously]
    W --> A[Attempt connection]
    A -->|Success| C[Connected]
    A -->|Transient failure| B
    A -->|Permanent failure| F[Stop and report failure]
    A -->|Retry budget exhausted| X[Stop / open circuit]
~~~

For example, suppose a group of clients share a nominal backoff of 2 seconds. With jitter, each client's retry time fluctuates around that mark. The server therefore receives connection attempts more evenly distributed over time.

Jitter should be applied alongside backoff and a maximum cap. Adding only a random delay without bounding the number of attempts can still cause a client to retry forever.

## Finite attempts and overall deadline

A retry policy needs to specify clearly how attempts are counted. For example:

- One initial attempt.
- Up to four retries after the previous attempt fails.
- A total of at most five connection invocations.

In addition to the attempt count, set an overall deadline for the entire process. Each attempt can have its own timeout, while the overall deadline prevents multiple attempts plus backoff delays from dragging on too long.

These limits solve different problems:

| Limit | Purpose |
|---|---|
| Per-attempt timeout | Prevents a single connection attempt from hanging too long |
| Maximum retry count | Limits how many new connection attempts are made |
| Overall deadline | Limits how long the caller must wait for a connection to become ready |

When the retry budget is exhausted, the pipeline should emit the final error or transition to an observable offline state. If the system includes a circuit breaker, it can open the circuit for a period before allowing a few probe attempts. Circuit breakers and retries are complementary mechanisms, not replacements for each other.

## Example connection retry with Reactor

The following snippet illustrates a policy for the connection-establishment phase. The `connectOnce()` method is an application method that returns `Mono<RSocketRequester>` once connection and setup succeed. The details of building the requester depend on the transport and Spring RSocket version in use.

~~~java
import java.time.Duration;

import reactor.core.publisher.Mono;
import reactor.util.retry.Retry;

class RSocketConnectionManager {

    private Mono<RSocketRequester> connectWithRetry() {
        Retry retryPolicy = Retry
            .backoff(4, Duration.ofMillis(250))
            .maxBackoff(Duration.ofSeconds(4))
            .jitter(0.5)
            .filter(this::isTransientConnectionFailure)
            .doBeforeRetry(signal ->
                log.warn(
                    "RSocket reconnect retry {}/{} after failure",
                    signal.totalRetries() + 1,
                    4,
                    signal.failure()
                )
            );

        return Mono.defer(this::connectOnce)
            .timeout(Duration.ofSeconds(3))
            .retryWhen(retryPolicy)
            .timeout(Duration.ofSeconds(20));
    }

    private Mono<RSocketRequester> connectOnce() {
        // Create the connection and complete RSocket SETUP.
        // Return a new requester when the session is ready.
        return createAndConnectRequester();
    }

    private boolean isTransientConnectionFailure(Throwable error) {
        // Classify exceptions based on the actual transport/client.
        return error instanceof TransientConnectionException
            || error instanceof java.util.concurrent.TimeoutException;
    }
}
~~~

Key points to note:

- `Mono.defer(this::connectOnce)` creates a fresh connection attempt for each subscription/retry. Do not reuse an already-terminated hot publisher or a closed connection resource.
- `timeout(Duration.ofSeconds(3))` bounds the duration of each individual connection attempt.
- `Retry.backoff(4, ...)` allows up to four retries after the initial attempt, meaning up to five attempts total.
- `maxBackoff` caps the growing delay.
- `jitter(0.5)` adds random variation around the backoff to reduce synchronized client retries.
- `filter` limits retries to failures classified as transient.
- `timeout(Duration.ofSeconds(20))` bounds the total duration of the connection pipeline.

The exception types in this example are illustrative. Replace them with the actual exceptions from your transport and library. If the overall timeout triggers or the retry budget runs out, the application should emit an offline state and let the calling layer decide the next step.

## Managing one reconnect loop per client

A common mistake is letting every pending request start its own reconnect loop. When the connection drops, 50 requests could spawn 50 concurrent tasks trying to open connections.

Place reconnection inside a shared connection-management component:

1. Track the current connection state.
2. When disconnection is detected, transition to `DISCONNECTED`.
3. Create at most one active reconnect task per logical connection.
4. New requests observe the state and either wait for connection, get rejected, or enter a bounded queue according to policy.
5. Once the connection is ready, emit `CONNECTED` and let new requests proceed.
6. If the retry budget is exhausted, transition to `FAILED` or `OFFLINE` so the operational layer can handle it.

A simple state machine:

~~~mermaid
stateDiagram-v2
    [*] --> DISCONNECTED
    DISCONNECTED --> CONNECTING: start
    CONNECTING --> CONNECTED: setup success
    CONNECTING --> RETRY_WAIT: transient failure
    RETRY_WAIT --> CONNECTING: backoff elapsed
    CONNECTING --> FAILED: permanent failure / budget exhausted
    CONNECTED --> DISCONNECTED: transport lost
    FAILED --> CONNECTING: explicit recovery
~~~

Avoid starting a new reconnect loop while the previous loop has not finished. You can use a shared publisher, atomic state, or an architecture-appropriate single-flight mechanism. When reconnection succeeds stably, reset the retry counter according to policy; do not reset it immediately after a brief handshake that immediately drops again repeatedly.

## How does reconnect differ from RSocket connection resumption?

These two concepts are related, not identical.

**Reconnect** reopens the transport and establishes a new connection/session. If the old session is lost, requests running on that session may be interrupted. The application must decide whether to resend operations.

**RSocket resumption** is a protocol mechanism that lets two peers continue a resume-enabled session after a temporary transport interruption. This requires configuration and support from the implementation on both sides. Resumption relies on session state and exchanged frame positions; it is not a completely fresh `SETUP`.

Important points to remember:

- Not all RSocket clients/servers enable resumption by default.
- Resumption requires buffers and session state within configured limits.
- If a peer no longer holds the required state or the resume window has expired, resume may fail.
- When resume fails, the application may need to create a new session and recover business state at the application layer.
- Resumption does not automatically guarantee exactly-once execution for business side effects.

~~~mermaid
flowchart TD
    L[Transport interrupted] --> R{Resume configured and supported?}
    R -->|Yes| A[Attempt to RESUME old session]
    A -->|Success| S[Continue session and supported streams]
    A -->|Failure| N[Create new session if policy allows]
    R -->|No| N
    N --> P[Recover business state]
~~~

A connection retry policy is still needed to re-establish the transport or attempt resume. However, resume logic and new-session logic should remain distinct so the application does not accidentally treat a new session as the old one.

## What happens to in-flight requests?

When the connection drops, a request's outcome falls into one of three states:

- **Not yet sent or not received by the server:** the operation may need to be resent.
- **Processed by the server, but response has not arrived:** resending may cause duplicate side effects.
- **Result already received:** no business retry needed.

On the client side, the first two cases can be hard to tell apart if the connection breaks mid-exchange. You should not automatically replay every request just because reconnect succeeded.

For operations with side effects, use:

- `commandId` or correlation ID for tracing.
- An idempotency key that remains stable across retries.
- A status-query route to check whether the server has recorded or completed the action.
- A state store or outbox if the business requires durable acceptance.

For request-stream and request-channel, decide whether to continue from a cursor/sequence number or start a new interaction. Resubscribing to a stream from the beginning may produce duplicate data or miss events if the data source does not support replay.

## Queuing during disconnection

If the application needs to keep accepting commands from the business layer while RSocket is reconnecting, a temporary queue can be used. This queue must have clear bounds:

- Limit on item count or total capacity.
- Limit on how long a command is allowed to wait.
- Overflow policy when the queue is full: reject, persist durably, or drop data based on criticality.
- Distinguish commands that can be coalesced from commands that must preserve strict ordering.
- Use an idempotency key when resending commands after connection recovery.

Do not hold every payload in RAM indefinitely. If commands must survive a client or server restart, persist them durably at the business layer or use an appropriate message broker.

## Testing a reconnect policy

Verify the following cases:

1. Connection succeeds on the first attempt.
2. Several transient network errors occur, followed by a successful connection.
3. Persistent failures continue until the retry count is exhausted.
4. Configuration or authentication errors are not retried repeatedly.
5. Backoff increases progressively and does not exceed the maximum cap.
6. Jitter distributes retry timestamps within the configured range.
7. Both per-attempt timeout and overall deadline take effect.
8. Multiple requests detect the disconnect concurrently, yet only one reconnect loop runs.
9. A full queue while offline is handled according to policy.
10. Connection recovers, and older requests with uncertain outcomes are handled safely.

Use a virtual clock or scheduler when testing backoff timing so tests run quickly and deterministically. Do not use real `Thread.sleep()` in unit tests to wait for multiple seconds.

## Observability and operations

Useful metrics include:

- Disconnect count and successful reconnect count.
- Retry count broken down by error type.
- Time from connection loss until the session is ready.
- Chosen backoff intervals and number of retries consumed.
- Rate of exhausted retry budgets or overall deadlines.
- Number of concurrent reconnect loops.
- Queue depth and expired commands while offline.
- Resume success/failure counts if the implementation supports resumption.

Logs should include connection ID, endpoint, attempt number, error type, and state transitions. Avoid logging tokens, credentials, or sensitive payloads. When a client reconnects continuously, check whether the server is restarting, a proxy has too short a timeout, credentials have expired, or the backoff policy is resetting too early.

## Design checklist

Before implementing reconnect, answer:

1. Which error types are considered transient and safe to retry?
2. How long is each connection attempt's timeout?
3. What level does backoff start at, how does it grow, and what is the maximum cap?
4. How is jitter applied to spread out retries?
5. How many retries are allowed and what is the overall deadline?
6. Do multiple requests share a single reconnect loop?
7. While offline, are new requests queued, rejected, or awaited?
8. Can in-flight requests be replayed safely?
9. Does the application reconnect with a new session or support RSocket resumption?
10. When the retry budget runs out, how does the system report status and handle manual recovery?

A reliable reconnect policy needs error classification, backoff, jitter, a retry limit, and an overall deadline. Combined with managing a single shared reconnect loop, bounded queuing, and idempotent handling for requests with unknown outcomes, an RSocket application can recover in a controlled manner without amplifying network or server incidents.
