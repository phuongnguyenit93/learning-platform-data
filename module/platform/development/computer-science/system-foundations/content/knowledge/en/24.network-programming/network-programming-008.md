# Phase Timeouts, Overall Deadlines, and Task Cancellation

A network request may traverse many steps: waiting on a connection pool, DNS resolution, TCP setup, TLS negotiation, sending the request, waiting for server processing, receiving response headers, and reading the response body. Every step can stall or slow down for a different reason. Relying on a single generic timeout or default socket timeouts can make the application wait far too long, abort valid requests prematurely, or keep doing work after the caller has already given up.

Good timeout design distinguishes **phase timeouts**, **inactivity timeouts**, and **overall deadlines**. The overall deadline bounds the duration of the entire operation; each phase receives a portion of that budget within the overall cap. When the deadline expires or the user cancels, cancellation signals must propagate down to network operations and dependent tasks, and resources must be released cleanly.

## 1. A Network Request Consists of Multiple Phases

An HTTP call to a remote service can involve the following steps:

```mermaid
sequenceDiagram
    participant A as Application
    participant P as Connection pool
    participant D as DNS resolver
    participant S as TCP/TLS socket
    participant R as Remote service
    A->>P: Acquire connection
    P-->>A: Connection or request to create new
    A->>D: Resolve hostname (if needed)
    D-->>A: IP address
    A->>S: TCP connect
    S->>R: SYN / SYN-ACK / ACK
    A->>S: TLS handshake
    S->>R: Encrypted request
    R-->>S: Response headers
    R-->>S: Response body
    S-->>A: Data / EOF
```

Each phase is typically observed individually:

| Phase | Work Performed | Example Slowdown Causes |
| --- | --- | --- |
| Pool acquisition | Wait for connection or slot in pool | Pool exhausted, high concurrency spike |
| DNS | Convert hostname to IP address | Slow resolver, timeouts, DNS retries |
| TCP connect | Establish connection to IP/port | Packet loss, firewall dropping SYN, overloaded server |
| TLS handshake | Negotiate encrypted session and verify peer | High RTT, proxy, certificate validation, slow server |
| Request write | Send headers and body | Socket backpressure, slow-reading peer |
| Server processing | Server handles request | Internal queues, slow database or dependency |
| Response headers | Wait for first byte / response headers | Server processing incomplete, hung upstream |
| Response body | Read complete or streamed payload | Server sending slowly in chunks, connection disruption |

Not every request executes every step. Keep-alive connections can skip DNS, TCP connect, and TLS handshake; DNS caches can cut resolution time; proxies can add one or more extra hops.

## 2. Distinguishing Phase Timeouts, Inactivity Timeouts, and Deadlines

Three kinds of time limits serve different purposes.

### Phase Timeout

A phase timeout bounds the time spent in a specific step, for example:

- DNS must finish within at most 300 ms.
- TCP connect must finish within at most 500 ms.
- TLS handshake must finish within at most 700 ms.
- Server must send response headers within at most 2 seconds after sending the request finishes.

Phase timeouts help identify which step is slow and prevent one stage from consuming the entire wait budget. However, if each phase has its own independent timeout without an overall deadline, total elapsed time can far exceed the application's goal.

### Inactivity Timeout

An inactivity timeout limits how long an operation can go without progress or new bytes. For example, a response body streams continuously; the application can abort if 15 seconds pass without receiving new data.

Inactivity timeouts work well for catching connections stalled mid-transfer, though a valid stream may pause longer than that interval. If a server takes time computing before sending periodic chunks, too short an inactivity timeout can break valid requests.

### Overall Deadline

An overall deadline is an absolute point in time by which the entire operation must finish. It covers waiting for the pool, DNS, connect, TLS, sending the request, server processing, reading the response, and any allowed retries.

For example, a request has a 2-second deadline. Even if TCP connect takes only 100 ms, the application still must not grant another full 2 seconds to each subsequent phase. Every step must draw from the remaining time of that same deadline.

| Mechanism | What Does It Bound? | Guarantees Total Time Stays Within Target? |
| --- | --- | --- |
| Connect timeout | One connection setup attempt | No |
| Read/inactivity timeout | Gap between data arrivals or a single read | No |
| Response-header timeout | Waiting for response headers | No, unless all other steps are also bounded |
| Overall deadline | Entire operation and child steps | Yes, provided every step honors it and aborts on expiry |

## 3. Sharing One Deadline Instead of Summing Independent Timeouts

Suppose an API gateway must return a response within 2,000 ms. An illustrative request budget could allocate:

| Phase | Illustrative Max Budget |
| --- | ---: |
| Wait for connection pool | 100 ms |
| DNS | 200 ms |
| TCP connect | 300 ms |
| TLS handshake | 300 ms |
| Send request and wait for response headers | 700 ms |
| Read response body | 250 ms |
| Processing headroom and cleanup | 150 ms |
| **Total** | **2,000 ms** |

This is an illustrative design budget, not universal settings for every system. In practice, many paths reuse pooled connections; budgets must reflect measured latencies and service SLOs.

The critical rule is that every phase timeout must be capped by remaining time:

```text
remaining = deadline - monotonic_now()
phase_limit = min(configured_phase_timeout, remaining)

if remaining <= 0:
    cancel_operation(DEADLINE_EXCEEDED)
else:
    run_phase(timeout=phase_limit)
```

Do not compute remaining time using a wall clock that can jump due to NTP or administrator clock adjustments. Use a **monotonic clock** to measure elapsed durations because it never steps backward or jumps with wall-clock adjustments.

### Absolute Deadlines vs. Durations

Inside a single process, store the deadline as an absolute monotonic timestamp and compute `remaining` before each wait. This prevents rounding/accumulation drift when each phase starts a new relative timer.

When propagating a budget to another machine, do not transmit the raw local monotonic timestamp because clock domains differ across machines. Pass the remaining duration or use a wire deadline protocol with explicit conversion rules. If passing wall-clock timestamps, account for clock skew; RPC frameworks such as gRPC provide built-in mechanisms for transmitting deadlines/timeouts over the wire.

## 4. Choosing Timeout Values from SLOs and Real Latency

Do not pick timeouts simply because a number is round and easy to remember. Consider:

- User-facing SLO/latency objectives for the request.
- Dependency latency distributions, especially p95, p99, and tail latency.
- Network RTT across zones and real-world TLS/DNS times.
- Whether requests carry large payloads, long streams, or synchronous processing.
- Budget reserved for retries and cleanup.
- Concurrency levels, pool limits, and dependency recovery capacity.

If an API SLO is 1 second, setting a 3-second connect timeout is already misaligned because one connect attempt can exceed the whole budget. Conversely, setting a 100 ms read timeout for a service whose p99 is 300 ms causes false timeouts and amplifies retry load.

### Too Short vs. Too Long Timeouts

| Configuration | Common Consequence |
| --- | --- |
| Too short | Cuts valid requests, triggers retry storms, adds load when system slows |
| Too long | Ties up sockets/threads/connection pools, increases queueing, makes users wait |
| Only phase timeouts | Total duration has no clear upper bound |
| Only inactivity timeout | Slowly trickling streams can stay alive indefinitely |
| Not propagating deadline to dependencies | Parent times out while child requests keep consuming resources |

Timeouts belong in load and SLO design, not merely as isolated HTTP client library knobs.

## 5. Connection Pool Wait Timeouts

Many HTTP clients reuse connections to amortize TCP/TLS costs. Before sending a request, a client may have to wait for a free connection or a slot in the pool.

If pool acquisition lacks a timeout, requests can wait indefinitely even when connect and read timeouts are configured. This is a frequently missed failure mode under load spikes.

For example, a pool caps at 50 connections, and all 50 are held by earlier requests whose response bodies were never closed. The 51st request can sit waiting in the pool queue.

Mitigations:

- Bound pool acquisition time within the overall deadline.
- Close/drain response bodies per the HTTP client contract so connections return to the pool.
- Enforce concurrency limits and backpressure at the caller.
- Track leased/idle/pending pool counts and pool wait durations.
- Do not grow pools indefinitely to mask a slow downstream dependency.

Pool timeout differs from connect timeout: pool timeout happens before obtaining a connection to dial; connect timeout starts only when the client actually establishes a new connection.

## 6. DNS Timeouts

DNS lookups can involve multiple steps: choosing a resolver, sending a query, waiting for a response, failing over to another resolver, or trying multiple addresses/records. One hostname can return multiple A/AAAA records; clients may attempt addresses per their own strategy.

Application socket timeouts do not necessarily bound DNS resolution time. For instance, an API invoking a synchronous system resolver can block waiting on DNS longer than the HTTP socket's connect timeout.

When diagnosing DNS:

```bash
getent ahosts api.example.test
resolvectl query api.example.test
dig +time=1 +tries=1 api.example.test
```

These commands use different resolution paths; `dig` queries DNS directly per its own configuration and does not necessarily mirror the full NSS lookup path used by applications. `resolvectl` exists only on systems running systemd-resolved.

When controlled DNS timeouts/cancellation are required, use an async resolver or an API supporting deadlines. Wrapping a blocking `getaddrinfo()` call in a future and canceling the future does not necessarily stop the underlying resolver running in a background thread; it can keep consuming resources after the caller times out.

## 7. TCP Connect Timeouts

TCP setup must complete the handshake. If SYN packets are dropped or unanswered, the kernel retransmits multiple times according to TCP retry policies. Default wait durations can be far longer than application SLOs.

Connect timeout bounds how long the client waits for a new connection. With blocking sockets, APIs or libraries may provide a specific timeout setting. With non-blocking sockets on POSIX, the typical pattern is:

1. Set the socket to non-blocking mode.
2. Call `connect()`; it may return `EINPROGRESS`.
3. Wait for the socket to become writable via `poll()`/`select()` using the deadline's remaining time.
4. Once writable, check `SO_ERROR` to determine whether connection actually succeeded or failed.
5. If the deadline expires, close the socket and return a timeout error.

A writable socket does not automatically mean the connection succeeded; `SO_ERROR` must be checked. When trying multiple IP addresses, each attempt must draw from the remaining budget rather than resetting the full timeout.

### Connect Timeout Is Not Request Timeout

Completing connect only proves the TCP connection was established. TLS handshake, sending the request, server processing, and reading the response can still hang. Connect timeouts therefore must accompany an overall deadline and per-phase bounds.

## 8. TLS Handshake Timeouts

After TCP connect, HTTPS requires a TLS handshake before exchanging HTTP application data. Handshakes can take multiple round trips plus CPU work for certificate verification, cipher-suite selection, and key exchange.

A TLS handshake timeout caps how long this step may take. It should fit within the overall deadline and typically be tracked separately from connect timeout so you can tell which phase is slow.

A TLS timeout does not mean the certificate is invalid. Distinguish these errors:

- Timeout: handshake did not finish within the allotted time.
- Certificate verification error: expired certificate, hostname mismatch, or invalid trust chain.
- Protocol/cipher error: peers failed to agree on a TLS version or cipher suite.
- Connection reset: peer or intermediary closed the connection.

Never disable certificate verification to "fix" a timeout. TLS validation is a security check; investigate root causes separately.

## 9. Request Write Timeouts and Backpressure

After the handshake, the client writes HTTP headers and request body to the socket. If the server or proxy reads too slowly, the send buffer can fill and writes either block or report not-writable.

Write timeout bounds how long the client waits for data to be handed down to the socket per API semantics. It does not prove the server received, parsed, or committed the request.

For large request bodies or streaming uploads:

- Bound inactivity time while writing.
- Use an overall deadline to cap total upload time.
- Track bytes sent and transmission rate.
- Cancel the body producer/stream if the caller cancels or the deadline expires.
- Do not blindly retry an upload from scratch without knowing how much the server accepted/committed if the request is non-idempotent.

A successful write on the client usually only confirms the OS buffer or transport layer accepted the bytes per API semantics; the server may not have processed them yet.

## 10. Response-Header Timeouts

After sending the request, the client typically waits for the first byte or response headers. **Response-header timeout** bounds how long to wait until headers begin or complete per library semantics.

This interval is critical for catching servers taking too long before replying. It does not necessarily bound reading the entire body.

For example, a server returns headers after 100 ms and streams a body for 10 minutes. A 2-second response-header timeout succeeds; to cap the entire request, an overall deadline is needed. To allow long streams while catching stalled transfers, add a body inactivity timeout.

## 11. Read Timeouts and Streaming Responses

Read timeout has different meanings across APIs:

- Timeout for a single socket read call.
- Timeout between two consecutive byte arrivals (inactivity).
- Timeout waiting for response headers.
- Timeout for reading the entire body.

Identical option names do not guarantee identical semantics. Always verify the contract of the library you use.

With streaming responses, an inactivity timeout may reset whenever bytes arrive. If a server sends one byte every 10 seconds and the read timeout is 15 seconds, the stream can stay open for a very long time. An overall deadline is still necessary if the application caps total duration.

For large downloads, combine:

- Overall deadline matching allowed download duration.
- Inactivity timeout to detect stalled connections.
- Payload size limits and minimum transfer-rate enforcement if business rules require.

Avoid applying a single short fixed timeout to all bodies when endpoints legitimately serve large files or long streams.

## 12. Socket Timeouts Such as SO_RCVTIMEO and SO_SNDTIMEO

On many Unix systems, `SO_RCVTIMEO` and `SO_SNDTIMEO` configure wait limits for blocking receive/send calls on a socket.

- `SO_RCVTIMEO` applies to receive operations.
- `SO_SNDTIMEO` applies to send operations.

These are not overall request deadlines. A loop calling `recv()` repeatedly can exceed the configured timeout if each call receives a small amount of data before the timer expires. A single operation can also return partial data rather than all requested bytes.

Additionally:

- Exact timeout semantics and error types depend on the OS.
- Non-blocking sockets typically rely on readiness APIs and application-managed deadlines.
- DNS lookups and some TLS/runtime steps are not necessarily governed by these socket options.
- HTTP libraries often use event loops or internal sockets, so setting `SO_RCVTIMEO` directly does not replace client timeout settings.

Use socket timeouts strictly for what the API defines and maintain deadlines at the request layer.

## 13. Overall Deadlines with a Monotonic Clock

A clean implementation computes the deadline once when handling starts, then passes remaining time to every child operation.

Pseudocode:

```text
function handle_request(request, total_budget):
    deadline = monotonic_now() + total_budget

    connection = acquire_connection(timeout=remaining(deadline))
    address = resolve(request.host, timeout=remaining(deadline))
    socket = connect(address, timeout=min(connect_cap, remaining(deadline)))
    tls = handshake(socket, timeout=min(tls_cap, remaining(deadline)))
    send_request(tls, request, timeout=remaining(deadline))
    response = read_headers(tls, timeout=min(header_cap, remaining(deadline)))
    body = read_body(tls, deadline=deadline, idle_timeout=body_idle_cap)

    return response.with_body(body)
```

In real code, check `remaining(deadline)` before every operation; if zero or negative, abort immediately. Never pass negative timeouts or accidentally trigger library conventions where zero/negative means "infinite."

### Go Context Example

Go's `context.Context` carries deadlines and cancellation across a call graph:

```go
import (
    "context"
    "io"
    "net"
    "net/http"
    "time"
)

func fetch(ctx context.Context, client *http.Client, url string) error {
    ctx, cancel := context.WithTimeout(ctx, 2*time.Second)
    defer cancel()

    req, err := http.NewRequestWithContext(ctx, http.MethodGet, url, nil)
    if err != nil {
        return err
    }

    resp, err := client.Do(req)
    if err != nil {
        return err
    }
    defer resp.Body.Close()

    _, err = io.Copy(io.Discard, resp.Body)
    return err
}
```

`NewRequestWithContext` attaches the context to the request; deadline expiry or cancellation aborts the request per `net/http` semantics. Reading the body is part of the request lifecycle, so the body must be closed. `http.Client.Timeout` is an option capping the entire request including connections, redirects, and reading the response body; when both are used, whichever is shorter wins. `http.Transport` timeouts such as `TLSHandshakeTimeout` and `ResponseHeaderTimeout` remain valuable for separating individual phases.

### Python asyncio Example

The example below assumes `client` is an `aiohttp.ClientSession` and uses `asyncio.timeout()` introduced in Python 3.11:

```python
import asyncio

async def fetch_with_deadline(client, url):
    try:
        async with asyncio.timeout(2.0):
            async with client.get(url) as response:
                response.raise_for_status()
                return await response.read()
    except TimeoutError:
        # Overall deadline expired.
        raise
```

`asyncio.timeout()` sets a deadline for the async block on the event loop and cancels the task on expiry; the context manager converts timeout cancellation into `TimeoutError` upon exiting the block. Specific HTTP clients may also have their own connect/read timeouts. With blocking libraries or blocking DNS, canceling a coroutine does not necessarily stop work running in threads or native resolvers immediately.

## 14. Deadline Propagation Across Services

In distributed systems, one request frequently calls multiple dependencies:

```mermaid
flowchart LR
    U[User request: 2.0 s] --> G[API gateway]
    G --> O[Order service]
    O --> P[Payment service]
    O --> I[Inventory service]
    O --> D[Database]
```

If the gateway has a 2-second deadline while the order service calls the payment service with a 5-second timeout, the child request can keep running after the caller gave up. Resources stay occupied and the result may never be used.

Principles:

1. Create the deadline at the request edge or extract it from the caller.
2. Before each downstream call, compute remaining budget.
3. Propagate the deadline/remaining budget to the dependency.
4. Child deadlines must never exceed parent deadlines.
5. Reserve some budget for response serialization, cleanup, and error handling.
6. When the parent deadline expires, cancel in-flight child calls.

Never send machine A's raw monotonic timestamp to machine B. Use a well-defined protocol deadline or pass remaining duration, subtracting time already spent before dispatch. In gRPC, the client API accepts a deadline; the runtime propagates the timeout budget to the server, which can observe deadline/cancellation via context.

### Fan-Out and Shared Budget

If a request calls 5 services concurrently, total latency is not necessarily the sum of 5 timeouts. Yet all branches must share the parent request's deadline. When one branch becomes unnecessary or the caller cancels, remaining branches should be canceled too.

If the application waits for all branches, latency is governed by the slowest branch. If only 3 of 5 results are required, enforce clear quorum/partial-response rules and cancel redundant branches once enough results arrive.

## 15. What Is Cancellation?

Cancellation is a signal asking an in-flight operation to stop as soon as possible. It can originate from:

- A user clicking Cancel or closing a page.
- An HTTP client closing the connection or aborting the request.
- Overall deadline expiration.
- Parent request cancellation.
- System shutdown or worker reclamation.
- Another branch already succeeding so remaining branches are no longer needed.

Cancellation is usually **cooperative**: every component must observe the cancellation signal, stop waiting, avoid launching new work, and release resources. Not every OS call or blocking library can be interrupted immediately.

### Cancellation vs. Timeout

- Timeout is a time condition: allowed time has run out.
- Cancellation is a control signal: a request to stop.
- Deadline expiration usually triggers cancellation, yet cancellation can also happen before the deadline due to user action or business logic.

Keep cancellation reasons distinct—such as `DEADLINE_EXCEEDED`, `USER_CANCELLED`, `PARENT_CANCELLED`, or `SHUTDOWN`—instead of collapsing every case into a generic timeout error.

## 16. Cancellation Must Propagate Through the Entire Call Tree

A handler may invoke an HTTP client, database, worker pool, and streams. When the handler is canceled, all child tasks should receive the signal.

```mermaid
flowchart TD
    A[Incoming request] --> B[Request context]
    B --> C[HTTP downstream call]
    B --> D[Database query]
    B --> E[Background computation]
    F[Deadline / user cancel / shutdown] --> B
    B -. cancel .-> C
    B -. cancel .-> D
    B -. cancel .-> E
    C --> G[Close socket / response body]
    D --> H[Cancel query / release connection]
    E --> I[Stop worker / discard result]
```

If a component ignores the context, it can keep running after the parent request ends. This creates **orphan work**: work with no remaining caller waiting for results, still consuming CPU, sockets, connection pools, or downstream quotas.

Rules:

- Pass cancellation tokens/contexts through all APIs that support them.
- Check for cancellation at wait points and between long processing steps.
- Never catch and swallow cancellation exceptions as ordinary business errors.
- On cancel, close response bodies/sockets or release resources following strict ownership.
- Cancel child tasks when the parent finishes, even if the parent completes early with success.
- Do not start new retries once the deadline has expired or the token is canceled.

## 17. Cancellation Does Not Mean the Server Stopped Processing

This is a crucial point in network programming. When a client times out or closes a socket, the client only knows it is no longer waiting for a response. The server may have:

- Not yet received the request.
- Received part of the request body.
- Received the full request and be actively processing it.
- Committed the transaction while the response has not yet reached the client.
- Finished and sent the response while packets were lost in transit.

Closing a TCP connection does not automatically roll back a server-side transaction. Therefore, after a timeout, the client cannot conclude the business operation did not occur.

For state-changing operations like creating orders or payments:

- Use idempotency keys or stable request IDs.
- Provide a status-query API to verify outcomes when needed.
- Design servers to check cancellation at safe boundaries.
- Never retry a non-idempotent operation merely because the client received no response.

Network cancellation requests stopping transmission/waiting; business rollback requires transactions or explicit protocol compensation.

## 18. Cleanup on Timeout or Cancellation

When a timeout occurs, the application must close or return resources:

- Close newly created sockets if connect/TLS fails.
- Close response bodies so the HTTP client can return healthy connections to the pool or discard unusable ones.
- Cancel timers, callbacks, resolver tasks, and worker tasks.
- Release semaphores/connection slots exactly once.
- Stop producers writing request bodies.
- Record the phase and timeout cause before tearing down context.

Not every connection can be reused after a timeout. If protocol framing lost synchronization or a body was not drained per client semantics, the library may need to close the connection instead of returning it to the pool.

Cleanup itself needs time bounds. A small slice of budget can be reserved for closing streams, logging, or transaction cleanup. Do not start cleanup longer than the deadline without clear shutdown policies.

## 19. Races Between Completion and Cancellation

Completion and cancellation can happen almost simultaneously—for instance, a response arrives right as the deadline timer fires. The system needs deterministic rules to pick a single final outcome:

- If the response completed and committed to request state before cancellation won, return the result.
- If cancellation won, discard the late response and guarantee callbacks/resources are not finalized twice.
- If the server may have committed business state while the response was dropped, offer idempotency/status queries so callers can verify.

A task may receive multiple cancel signals; cancellation should be idempotent. Only one owner should close a resource, or ownership must be transferred explicitly to avoid double-close and socket-descriptor reuse races.

Never have an arbitrary thread close a file descriptor currently used by another thread without an ownership protocol; the descriptor number could be reassigned to a different socket. Prefer the event loop/client's cancellation API or documented `shutdown`/close mechanisms guaranteed by the library.

## 20. Retries Must Fit Within the Overall Deadline

Retries can overcome transient errors such as connection resets or brief timeouts due to network jitter. Yet retries increase request volume and can worsen downstream overload.

A retry policy must define:

- Which errors are retryable: timeouts, resets, or specific HTTP codes like 429/503 per contract.
- Whether the operation is idempotent.
- Maximum retry count.
- Backoff and jitter.
- Minimum remaining deadline needed to attempt a retry.
- Whether `Retry-After` headers are honored.
- Service-level retry budgets.

For example, if 100 ms remain in the deadline and planned backoff is 500 ms, do not sleep and retry. If each attempt were granted a fresh 2 seconds, one request could stretch to 6 seconds despite a 2-second SLO.

### Exponential Backoff and Jitter

```text
delay = min(max_delay, base_delay * 2^attempt) + random_jitter
```

Jitter prevents clients from retrying in lockstep after an outage. Still, backoff must be capped by remaining deadline and retry budget.

### Classifying Retryable Errors

| Error | Retry? | Conditions |
| --- | --- | --- |
| Transient DNS timeout | Possibly | Deadline remains; resolver/dependency likely recoverable |
| TCP connection refused | Possibly | Service may be restarting; use backoff and caps |
| Connect/read timeout | Possibly | Request is idempotent or carries an idempotency key; never retry blindly |
| Invalid TLS certificate | Usually not | Usually configuration/security error, not transient |
| HTTP 400/401/403 | Usually not | Fix request, credentials, or authorization |
| HTTP 429/503 | Possibly | Honor Retry-After, retry budget, and deadline |
| User cancellation | No | Caller explicitly requested stop |
| Deadline exceeded | No | No budget left for a new attempt |

Retrying at multiple layers simultaneously can multiply requests. If the client retries 3 times, the gateway retries 3 times, and the service retries 3 times, one initial request can produce 27 attempts at the leaf dependency. Choose one layer responsible for retries or coordinate retry budgets across the call tree.

## 21. Timeouts, Circuit Breakers, and Bulkheads

Timeouts bound how long one request waits. They do not limit total concurrent requests or stop new callers from hitting a failing dependency.

Complementary mechanisms:

- **Circuit breaker:** temporarily stops calling a dependency when error rates spike, then probes carefully for recovery.
- **Bulkhead:** isolates concurrency or pools so failures in one dependency cannot exhaust all service resources.
- **Rate limit:** caps request rate.
- **Backpressure:** slows down or rejects new work when the system lacks capacity.
- **Retry budget:** caps the extra traffic share allowed for retries.

When raising timeouts, check pool wait times, queue depths, and concurrency too. Simply increasing timeouts can hold more hung requests and exhaust workers or sockets.

## 22. Timeouts in Common HTTP Libraries

Option names differ across libraries; read the exact semantics instead of guessing from names.

| Platform/API | Common Configuration | Semantics to Note |
| --- | --- | --- |
| Go `net/http` | `http.Client.Timeout` | Bounds total request duration including redirects and reading body; context can cancel earlier. |
| Go `http.Transport` | `DialContext`, `TLSHandshakeTimeout`, `ResponseHeaderTimeout`, `IdleConnTimeout` | Per-phase or idle-connection lifecycle limits; `IdleConnTimeout` is not a request deadline. |
| Python Requests | `timeout=(connect, read)` | Connect timeout and read inactivity timeout; this tuple is not a total download deadline. |
| Python asyncio | `asyncio.timeout()` / `wait_for()` | Cancels coroutine task on expiry; blocking native/thread work may continue. |
| Java HTTP Client | `HttpRequest.timeout()` | Bounds request duration per API; behavior and cancellation depend on client implementation. |
| Node.js | `AbortSignal.timeout()` | Creates an abort signal after duration; client/operation must support that signal to stop. |
| gRPC | Deadline in client call/context | Propagated to server; server can observe cancellation via context. |

### Python Requests: Connect/Read Is Not a Total Deadline

```python
import requests

response = requests.get(
    "https://api.example.test/items",
    timeout=(0.5, 2.0),  # connect timeout, read inactivity timeout
)
```

Read timeout usually bounds the pause between bytes, not total body download duration if data keeps arriving. When a request requires an overall deadline, manage the deadline in the application layer, check remaining time, and close/abort responses appropriately; simple blocking calls are not always interruptible instantaneously.

### Go: Separating Transport Timeouts and Request Deadlines

```go
transport := &http.Transport{
    DialContext: (&net.Dialer{
        Timeout: 400 * time.Millisecond,
    }).DialContext,
    TLSHandshakeTimeout:   500 * time.Millisecond,
    ResponseHeaderTimeout: 800 * time.Millisecond,
    IdleConnTimeout:       90 * time.Second,
}

client := &http.Client{
    Transport: transport,
    Timeout:   2 * time.Second,
}
```

In this example, `Client.Timeout` is the overall request limit. `TLSHandshakeTimeout` and `ResponseHeaderTimeout` bound their respective phases. `IdleConnTimeout` only governs how long idle connections stay in the pool; it is not a timeout on active requests.

Do not configure multiple timeouts without knowing their precedence. When the overall timeout is shorter than a phase timeout, the overall deadline terminates the request first.

## 23. Observing and Logging Timeouts

A log saying only `request timeout` rarely suffices for root-cause analysis. Log non-sensitive fields:

- Request/trace ID.
- Dependency or logical hostname.
- Timed-out phase: pool, DNS, connect, TLS, write, response headers, body.
- Configured timeout and remaining deadline when the phase started.
- Actual phase duration.
- Attempt/retry count and backoff used.
- Cancellation reason: deadline, user, parent, or shutdown.
- Connection reuse vs. fresh connection.
- Protocol/address family where helpful.

Recommended metrics:

| Metric | Purpose |
| --- | --- |
| `request_duration` | Overall latency against SLO |
| `phase_duration{phase}` | Pinpoint slow phase |
| `timeout_total{phase}` | Track timeouts per phase |
| `pool_wait_duration` | Detect connection pool exhaustion |
| `inflight_requests` | Track active concurrent requests |
| `retry_attempts` | Detect retry amplification |
| `cancel_total{reason}` | Distinguish timeouts from user/parent cancellation |
| `deadline_remaining_at_dispatch` | Inspect how much budget dependencies receive |

Avoid placing URLs containing tokens, authorization headers, cookies, or sensitive payloads in logs or metric labels. High-cardinality labels like full URLs or request IDs can also overload metric backends.

## 24. Testing Timeouts and Cancellation

Do not test only the happy path. Simulate failures in every phase:

1. Unresponsive DNS or slow resolver replies.
2. Dropped TCP SYN packets or server not listening.
3. TCP connect succeeds while TLS handshake hangs.
4. Server accepts request but delays response headers.
5. Server sends headers and stalls mid-body.
6. Server trickles bytes slowly to test inactivity timeouts.
7. Exhaust pool connections to test acquisition timeouts.
8. Caller cancels before deadline and verifies child tasks stop.
9. Deadline expires during retry backoff.
10. Response finishes at the exact instant of cancellation to test races.

After each test, verify sockets, pool slots, and worker counts are reclaimed, no orphan tasks remain, and retries never exceed budget.

## 25. Troubleshooting Request Timeouts

When clients report timeouts, trace in order:

1. Identify configured overall deadline and phase timeouts.
2. Check pool wait; inspect leased/idle/pending connections.
3. Check DNS lookup; distinguish application resolver APIs from manual DNS CLI tools.
4. Check TCP connect; inspect routing, firewalls, SYN retransmissions, and server listeners.
5. Check TLS handshake; inspect certificates, proxies, and TLS logs.
6. Check request write duration; inspect body size and backpressure.
7. Check time-to-first-byte/response-headers; correlate server traces and dependencies.
8. Check body read speed and gaps between chunks.
9. Verify child requests inherit deadlines/cancellation from parent requests.
10. Verify retry counts, backoff, idempotency, and post-timeout cleanup.

Correlate timestamps and trace IDs across client, gateway, and server to separate requests that never reached the server from requests processed where responses failed to return in time.

## 26. Common Design Mistakes

- **Setting connect timeout without an overall deadline:** requests can still hang in TLS, response headers, or body reads.
- **Granting each retry a full new timeout:** total time breaches SLO and keeps callers waiting too long.
- **Using read timeout as total timeout:** trickling streams can survive indefinitely.
- **Unbounded pool wait:** requests queue up before dialing even starts.
- **Using wall clock for durations:** NTP or clock changes break elapsed-time math.
- **Canceling a future while blocking work keeps running:** background work keeps holding threads and sockets.
- **Failing to propagate deadlines downstream:** orphan work after callers have already timed out.
- **Treating client timeout as server rollback:** the server may have already committed the operation.
- **Retrying non-idempotent requests:** can cause duplicate side effects.
- **Swallowing cancellation exceptions:** the program keeps executing after the caller requested termination.
- **Not closing response bodies:** connections fail to return to the pool or resources leak.
- **Raising timeouts to hide pool exhaustion:** requests hang longer and hold even more resources.

## 27. Self-Check Exercises

### Exercise 1: Phase Timeout or Deadline?

An HTTP client has a 500 ms connect timeout and a 2-second read timeout. Can you conclude every request finishes within 2.5 seconds?

**Solution:** No. DNS, pool wait, TLS, request writes, and multiple body reads can make total time longer. You need an overall deadline and per-phase bounds capped by remaining budget.

### Exercise 2: Trickling Stream

A server sends one byte every 8 seconds. Read inactivity timeout is 10 seconds. How long can the request run?

**Solution:** It can run for a very long time because each byte arrives before the inactivity timeout expires, resetting the read timer per library semantics. Only an overall deadline bounds total duration.

### Exercise 3: Choosing a Clock

Why use a monotonic clock to compute remaining deadline inside a single process?

**Solution:** Wall clocks can jump due to NTP or manual adjustments; monotonic clocks measure elapsed intervals safely and do not step backward.

### Exercise 4: Client Timeout After Sending POST

A client sends a POST to create an order and times out waiting for the response. Can it immediately resend the POST?

**Solution:** Do not retry blindly. The server may have created and committed the order while the response was lost. An idempotency key or operation status query is needed before deciding to retry.

### Exercise 5: Canceling a Coroutine

A coroutine invokes a blocking resolver library inside a thread pool. `asyncio` timeout cancels the coroutine. Is the resolver work guaranteed to stop immediately?

**Solution:** No. The coroutine is canceled, yet the blocking call inside the thread or native resolver may continue running. Use an async/cancellable resolver API or bound resources and account for library semantics.

### Exercise 6: Deadline Propagation

A gateway has 300 ms remaining yet calls a child service with a fixed 2-second timeout. What is the design flaw?

**Solution:** The child timeout exceeds the parent deadline, creating orphan work after the gateway abandons the request. Pass remaining budget/deadline and cancel child calls when the parent expires.

### Exercise 7: Retry Budget

A request has 120 ms remaining, and the next retry backoff is 200 ms. Should it sleep and retry?

**Solution:** No. Backoff already exceeds the remaining deadline; a new attempt cannot finish within budget. Return a deadline error instead of adding load.

### Exercise 8: Classifying TLS Errors

A client receives a certificate hostname mismatch error. Should it retry multiple times with backoff like a network glitch?

**Solution:** Usually not. This is a certificate validation/configuration error, not a transient failure. Fix the hostname or certificate chain; do not disable validation to bypass it.

## Key Takeaways

- A network request has multiple phases: pool, DNS, TCP connect, TLS, write, server processing, response headers, and body.
- Phase timeouts bound one step; inactivity timeouts bound periods without progress; overall deadlines bound the entire operation.
- All phases and retries must share one deadline, computing `remaining = deadline - monotonic_now()`.
- Use monotonic clocks for durations inside one process; never pass raw monotonic timestamps to another machine.
- DNS and pool waits can fall outside connect timeouts; measure and bound them separately.
- Connect success does not imply TLS, HTTP request, or response succeeded.
- Socket `SO_RCVTIMEO`/`SO_SNDTIMEO` do not replace an overall deadline; many small reads can extend total duration.
- Deadlines must propagate to dependencies and child tasks; child budgets must never exceed parent budgets.
- Cancellation differs from timeout and may come from users, parents, deadlines, or shutdown; propagate and clean up properly.
- Client timeout does not prove the server did not commit; non-idempotent operations need idempotency keys or status queries.
- Retry only eligible errors, with backoff/jitter, retry budgets, and sufficient remaining deadline.
- Track per-phase timeouts, pool waits, remaining deadlines, retries, and cancellation reasons to diagnose root causes rather than logging only "request timeout."
