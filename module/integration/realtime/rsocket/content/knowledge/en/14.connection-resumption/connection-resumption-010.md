# Handling mass simultaneous reconnects after an outage

When an RSocket server or network path suffers an outage, many clients can lose connectivity almost simultaneously. If all clients immediately reconnect on the same fixed schedule, the newly recovered server will have to handle a massive surge of TCP handshakes, TLS handshakes, RSocket `SETUP` frames, and authentication in a very short window. This sudden load spike is commonly called a **thundering herd**. The server can overload again, causing clients to keep retrying and creating an outage loop.

With RSocket, the solution requires coordination between both client and server: staggering retry timestamps, bounding retry counts and rates, controlling how many new connections are accepted, and determining whether an **old session can be resumed** or a **new connection/session** must be created. The goal is to bring the system back to stability without letting a reconnect wave turn into a second outage.

## 1. Why do many clients reconnect at the same time?

A shared incident can impact thousands of clients:

- A server process restarts or deploys a new release.
- A load balancer, gateway, NAT, or network link experiences an interruption.
- A DNS issue prevents many clients from resolving the endpoint.
- TLS certificates, an authentication service, or a dependent service hits a problem.
- The server becomes overloaded and closes many connections over a short period.

If clients share the same retry schedule—such as all waiting exactly 1 second before trying again—attempts continue arriving in synchronized waves. When the server reopens its port, a flood of clients simultaneously perform resource-intensive work:

1. Resolving DNS and establishing TCP sockets.
2. Negotiating TLS when using TLS/WebSocket Secure.
3. Sending RSocket `SETUP` or resume requests.
4. Authenticating, loading connection context, and registering handlers.
5. Restoring subscriptions or resending pending application data.

A server may easily handle normal realtime load yet lack the capacity to process every session's initialization within a single second. Reconnect traffic must therefore be throttled as its own distinct workload.

## 2. Distinguishing transport reconnect from RSocket session resume

These concepts are related but not synonymous.

| Concept | What happens | Result |
|---|---|---|
| Transport reconnect | Client reopens TCP or WebSocket after the link drops | A new transport exists; the old RSocket session is not necessarily restored |
| Session resume | Both peers use the RSocket Resumption mechanism to continue a retained session | Can restore the session and retransmit missing frames per protocol state |
| Creating a new session | Resume is unsupported, rejected, or old session state expired | Client sends `SETUP` and the application must re-initialize needed context |

RSocket Resumption is an optional capability. Both sides must support and configure it properly; the server must still hold session state and the data needed to continue. Resume can fail if the token is invalid, state has expired, or the server no longer has session data. The application must then decide whether to open a new session or report an error to the user.

Resume handles continuing the session at the protocol layer. It does not automatically guarantee that external business work (such as database writes or sending emails) executes exactly once. Operations with side effects still need idempotency keys, event IDs, or application-layer reconciliation.

A major outage can generate two groups of load: clients attempting to resume old sessions and clients forced to create new sessions. Both groups need backoff, concurrency limits, and admission control.

## 3. Exponential backoff to slow retry rates

Instead of retrying at fixed intervals, clients progressively increase the wait time after each failure. A common formula is:

\[
  cap_n = \min(maxDelay, baseDelay \times 2^n)
\]

Where:

- `baseDelay` is the initial wait time, e.g. 500 ms.
- `n` is the number of retries already performed.
- `maxDelay` is the maximum wait time, e.g. 30 seconds.

Without jitter, clients might all wait 500 ms, 1 second, 2 seconds, 4 seconds... Because all clients often failed at the same instant, they continue retrying in synchronized waves. Hence, backoff must be paired with **jitter**.

## 4. Jitter: staggering reconnect attempts

Jitter adds a random interval to the wait duration. With *full jitter*, each client picks a random wait time between 0 and the current backoff cap:

\[
  delay_n \sim U(0, cap_n)
\]

For example, with `cap_n = 8 seconds`, clients might retry after 0.4 seconds, 2.7 seconds, or 7.2 seconds. Clients no longer pile onto the exact same timestamp.

| Retry attempt | Illustrative backoff cap | Full jitter range |
|---:|---:|---:|
| 1 | 500 ms | 0–500 ms |
| 2 | 1 second | 0–1 second |
| 3 | 2 seconds | 0–2 seconds |
| 4 | 4 seconds | 0–4 seconds |
| 5 | 8 seconds | 0–8 seconds |
| 6 onward | Grows up to max 30 seconds | 0–30 seconds |

These values are examples to explain the algorithm. Choose base delay, max delay, and retry count according to real recovery times, timeouts, and server capacity. For systems with tens of thousands of clients, apply jitter starting from the very first retry.

A retry budget can cap total retries within a time window or across the lifetime of an outage. Once the budget is spent, the client enters a longer wait state, reports disconnected status, or prompts user intervention depending on the product. Reset the budget only after the connection has stayed stable for a period; resetting immediately after TCP opens and instantly drops again can cause endless short retry loops.

If infrastructure provides a hint for when to retry, the client can combine that hint with jitter to avoid re-synchronizing. Do not assume RSocket `ERROR` provides a standard `retry-after` field across all implementations; define an explicit channel for hints if the system needs this capability.

Example progression after server recovery:

```mermaid
sequenceDiagram
    participant S as RSocket server
    participant A as Client A
    participant B as Client B
    participant C as Client C
    Note over S: Server begins accepting connections
    A->>A: Wait jitter 0.3s
    B->>B: Wait jitter 1.4s
    C->>C: Wait jitter 3.1s
    A->>S: TCP/WebSocket + SETUP or RESUME
    S-->>A: Accept
    B->>S: TCP/WebSocket + SETUP or RESUME
    S-->>B: Accept
    C->>S: TCP/WebSocket + SETUP or RESUME
    S-->>C: Accept
```

## 5. Example of a retry policy with full jitter using Reactor

The following snippet illustrates bounded retries, exponential backoff, and full jitter. `isTransientFailure` is the application's error classifier function; implement it based on actual failure types.

```java
import java.time.Duration;
import java.util.concurrent.ThreadLocalRandom;

import reactor.core.publisher.Mono;
import reactor.util.retry.Retry;

Retry reconnectRetry() {
    long baseDelayMs = 500;
    long maxDelayMs = 30_000;
    long maxRetries = 8;

    return Retry.from(signals -> signals.concatMap(signal -> {
        if (!isTransientFailure(signal.failure())
                || signal.totalRetries() >= maxRetries) {
            return Mono.error(signal.failure());
        }

        long multiplier = 1L << Math.min(signal.totalRetries(), 16L);
        long cap = Math.min(maxDelayMs, baseDelayMs * multiplier);
        long delay = ThreadLocalRandom.current().nextLong(cap + 1);

        return Mono.delay(Duration.ofMillis(delay));
    }));
}
```

Applying the policy to connection establishment:

```java
Mono<RSocketRequester> connectWithRetry() {
    return Mono.defer(this::connectOnce)
        .retryWhen(reconnectRetry());
}
```

`Mono.defer` recreates the connection operation on each subscribe/retry. `connectOnce()` represents the function that opens the connection and completes once the session is established per the application's contract. Lifecycle monitoring must invoke `connectWithRetry()` again whenever it detects the current connection closed; startup retry does not automatically replace a connection supervisor.

Do not retry every error. For instance, temporary DNS resolution failures or server overload rejections can be transient; wrong hostnames, invalid certificates, incompatible MIME types, or revoked tokens usually require fixing configuration or re-authenticating rather than looping endlessly.

## 6. Allow only one reconnect loop per client

A client can have multiple RSocket streams sharing one connection. When the connection closes, callbacks across many streams can detect the error at once. If each callback creates its own requester, even a single client can trigger a parallel burst of reconnects.

Manage connectivity through a single **connection supervisor** per logical endpoint:

- Maintain a single active connection state and at most one running reconnect loop.
- Multiple streams observe the single connection state rather than opening separate sockets on failure.
- When the new connection is ready, the supervisor publishes the new requester/session to components that need it.
- If the newly created connection closes again while the supervisor is updating state, the supervisor must capture that event and run the next reconnect cycle.

You can use an `AtomicBoolean` or an actor/event loop to prevent concurrent reconnect loops. The code below illustrates the single-flight principle; `connectWithRetry()` and lifecycle handling are provided by the application's connection management layer:

```java
private final AtomicBoolean reconnecting = new AtomicBoolean(false);
private volatile RSocketRequester currentRequester;

void onConnectionClosed() {
    if (!reconnecting.compareAndSet(false, true)) {
        return;
    }

    connectWithRetry()
        .doOnNext(requester -> currentRequester = requester)
        .doFinally(signal -> reconnecting.set(false))
        .subscribe(
            requester -> log.info("RSocket session is ready"),
            error -> log.error("Reconnect attempts exhausted", error)
        );
}
```

This is an illustrative core; a production implementation must also handle races between connection-close events and assigning the new requester, closing old resources, canceling subscriptions on shutdown, and transitioning stream states. If consecutive reconnects are needed, let the supervisor coordinate instead of letting individual requests retry connection establishment.

## 7. Limiting rate and concurrent connections

Jitter spreads retry timing, yet does not cap total load. Over an extended window, too many clients may still attempt new connections together. You can combine the following mechanisms:

| Mechanism | Where applied | Purpose |
|---|---|---|
| Connection concurrency limit | Client or gateway | Bounds how many connection-open attempts run concurrently |
| Token bucket / rate limit | Client fleet, gateway, or server | Caps connection attempts per unit of time |
| Admission control | Server | Accepts new connections only when resources allow |
| Bounded queue | Server or gateway | Queues within limits to avoid unbounded buildup |
| Load shedding | Server | Rejects early under overload to protect active connections |
| Per-tenant quota | Gateway/server | Prevents a single tenant from exhausting recovery capacity |

Where possible, clients should limit concurrent connection attempts within the same process. For example, a desktop application might have hundreds of components using RSocket yet need only a single connection multiplexed across many streams. Avoid opening a new TCP/WebSocket connection per request.

On the server side, bounding in-flight connection setups prevents exhausting file descriptors, memory, TLS CPU, or authentication resources. Queues must be finite; once exceeded, the server should fail fast per policy rather than holding unbounded waiting sockets.

Process-level or fleet-level retry budgets also help control aggregate load when one application runs many logical clients. For example, each client has its own retry limit while the gateway also enforces a global token bucket; when many clients disconnect together, total attempts remain capped at what the infrastructure can serve.

## 8. Server-side admission control and recovery

The server also needs a controlled recovery flow:

1. Start listeners only after essential components are ready, such as configuration, codecs, authentication, and required dependencies.
2. Cap how many handshakes/`SETUP` or resume requests can be processed concurrently.
3. Prioritize keeping active connections and in-flight work healthy; do not let incoming reconnects starve CPU or connection pools.
4. Under overload, reject early per policy. Clients recognize transient errors and back off with jitter.
5. Ramp up accepted capacity gradually as the server stabilizes, rather than opening full limits immediately while still warming up.

In RSocket, setup-rejection errors and interaction-rejection errors have different scopes. If it cannot accept a new session, the server can reject setup per protocol rules. If the connection is ready but a specific request cannot be accepted, that request can be rejected. Specific error codes and behaviors should be agreed upon with clients; never assume every error means server overload.

Do not rely on an unbounded queue to "absorb" reconnects. Large queues inflate latency and memory, causing the server to die later in harder-to-diagnose ways. Controlled rejection paired with jittered retries typically yields far more predictable recovery.

## 9. Deploying and maintaining without causing a reconnect storm

During new releases or server maintenance, you can proactively reduce simultaneous client disconnects:

- Remove the instance from new-connection rotation before stopping it.
- Switch readiness to reject new sessions while allowing existing connections to finish within a drain window.
- Set a finite drain period and send connection-close notices according to system policy.
- Roll out deployments gradually or in small batches instead of stopping all instances at once.
- When migrating clients to other instances, stagger transitions and avoid resetting all connections simultaneously.
- Once new instances are ready, ramp up connection intake gradually and monitor handshake/`SETUP` load.

If resume state is held only in one instance's local memory, load balancers must preserve affinity or infrastructure must provide compatible session-state sharing. If a resume request is routed to an instance lacking the required state, the server may reject resume even though the new transport connected cleanly. This is why session-state placement and buffer retention must be explicitly designed.

## 10. Managing tokens and authentication during reconnects

Mass simultaneous client reconnects can also create a traffic spike against token-issuing or authentication services. If every client refreshes its token the moment a connection drops, the auth system can become the new bottleneck.

Mitigations:

- Use single-flight so multiple requests in the same client share a single token refresh.
- Proactively refresh tokens ahead of expiration with jitter so clients do not all refresh at once.
- Distinguish transient authentication errors from expired, revoked, or wrong-audience tokens.
- Do not retry continuously with invalid credentials.
- Never write tokens to logs or put tokens into metric labels.
- If the server requires re-authentication after resume fails and a new session must be created, apply the same load limits to the auth step.

## 11. In-flight data and recovering application state

A new connection does not automatically restore every piece of state the application held in memory. When resume succeeds, the protocol can continue the session using exchanged frame positions. When a new session must be created, the application must recover business state at the application level, such as:

- Re-subscribing to needed subscriptions and routes.
- Resending the last processed cursor/offset for event streams.
- Reloading snapshots or current state from the authoritative data source.
- Using event IDs or idempotency keys to discard duplicate messages.
- Marking operations with unknown status for reconciliation before re-executing.

Especially for writes, a timeout or disconnect after sending a request does not prove the server never processed it. The client may miss the response even though the side effect completed. Resending without idempotency can create duplicate transactions.

For realtime subscriptions, define cursor semantics clearly: does the cursor represent the last received item or the last durably processed item? If received items are kept only in memory and the connection drops, the application can lose data after opening a new session. Commit offsets only after the application has processed and persisted state per contract.

## 12. Observing the health of a reconnect wave

Do not measure only current connection counts. During a reconnect incident, also monitor retry rate, recovery duration, and resume outcomes.

| Metric | What to watch |
|---|---|
| Reconnect attempts/sec | Connection attempts per second from clients/gateways |
| Concurrent handshakes | In-flight TCP/TLS/WebSocket handshakes |
| SETUP rate and latency | Rate and processing latency of RSocket setup |
| Resume attempts/success/rejected | Resumed sessions and success/rejection rates |
| Fresh session rate | New sessions created after resume could not succeed |
| Connection admission rejects | Connections rejected by admission policies |
| Time to recover | Duration from disconnect until the client is operational again |
| Retry delay distribution | Distribution of wait times between retry attempts |
| Active streams and pending work | Impact on running streams and queued work |

Group metrics by transport, deployment zone, or client group. Avoid high-cardinality labels like user IDs, session tokens, or connection IDs. Use correlated logs or sampled traces to investigate individual sessions.

## 13. Testing mass client reconnect scenarios

A reconnect test should inject a controlled outage and measure recovery load, rather than merely checking whether one client can reconnect.

Scenarios to include:

1. Disconnect a large percentage of clients simultaneously, then restore the server.
2. Briefly cut the network and verify resume while session state remains valid.
3. Keep the connection down past the resume window to verify fallback to a new session.
4. Inject auth failures or incompatible MIME types to confirm clients do not retry config errors forever.
5. Limit how many connections the server can accept and observe admission control.
6. Generate concurrent auth/token-refresh load to verify single-flight and jitter.
7. Issue write operations before disconnecting, then verify idempotency when clients retry.

Evaluate outcomes using recovery time, resume success rate, new connections per second, setup latency, rejection rate, CPU/memory, and duplicated or lost business tasks. A test passes when the system recovers within defined limits without triggering a secondary overload.

## 14. Checklist for safe reconnect design

- [ ] One connection supervisor exists per logical endpoint; multiple streams do not spawn independent reconnect loops.
- [ ] Retries use capped exponential backoff and jitter from the very first attempt.
- [ ] Retry counts, retry budgets, or maximum retry durations are bounded.
- [ ] Configuration, permanent auth, and protocol errors are not retried continuously.
- [ ] Clients limit concurrent connection attempts and reuse connections to multiplex streams.
- [ ] Servers enforce admission control, bounded queues, rate limits, and load shedding.
- [ ] Explicit policies exist for resume, rejected resume, and creating a new session.
- [ ] Session state and resume buffers have clear retention durations, capacities, and routing strategies.
- [ ] Idempotency/cursors exist to restore business state and handle resent messages.
- [ ] Token refresh and authentication are throttled so they do not cause a secondary synchronized surge.
- [ ] Rolling deploys, draining, and readiness avoid closing all connections simultaneously.
- [ ] Metrics cover retry rate, handshakes, `SETUP`, resume, admission rejects, and recovery time.
- [ ] Simultaneous outages have been tested at client counts near production scale.

Large-scale connection recovery is a two-sided coordination problem. Clients must stagger retries and avoid spawning multiple reconnect loops; servers must throttle new sessions, protect resources, and recover incrementally. RSocket Resumption can preserve the old session when conditions permit, while whenever a new session is required, the application must restore subscriptions, cursors, and business idempotency itself.
