# Distinguishing Connection Acquisition, Connect, Read, and Total Request Timeouts

An HTTP request can wait at multiple stages: waiting to be admitted into the system, waiting for an available connection or HTTP/2 stream, establishing a TCP connection, negotiating TLS, sending the request, waiting for response headers, reading the response body, and processing data. Each stage has different causes of delay and different ways to release resources.

No single timeout always protects the entire request lifecycle. A pool acquisition timeout limits time spent waiting for connection resources; a connect timeout limits establishing a new connection; a read/response timeout limits waiting for data per client semantics; a total request timeout or application deadline limits end-to-end duration. You must know precisely where your library measures timeouts, especially when response bodies stream after a future has completed.

## 1. Lifecycle of an HTTP Request

A request can pass through these stages:

~~~text
Caller
  |
  v
Admission / application queue
  |
  v
Acquire connection or HTTP/2 stream
  |
  v
DNS / proxy / TCP connect
  |
  v
TLS handshake
  |
  v
Send request headers and body
  |
  v
Wait for response headers
  |
  v
Read response body
  |
  v
Consume / decode / persist body
  |
  v
Release or reuse connection
~~~

Some stages may be combined or executed concurrently by the library. For example, a client may reuse an existing connection, skipping DNS, TCP connect, and TLS handshake. HTTP/2 can multiplex multiple streams over one connection, so a new request might wait for stream capacity even when the TCP connection already exists.

Timeouts must attach to actual stages:
- Waiting for admission or application queues.
- Waiting for a connection lease or stream slot.
- DNS and proxy resolution.
- TCP connection establishment.
- TLS handshake.
- Request upload.
- Waiting for a response or idle intervals between reads.
- Reading the entire response body.
- The entire operation, including retries and backoff.

## 2. Distinguishing Timeout Types

| Timeout | When Does It Start? | What Does It Bound? | Common When Expired |
| --- | --- | --- | --- |
| Admission timeout | When request enters the service | Waiting to be admitted or obtain a permit | Local overload |
| Connection acquisition timeout | When needing a connection/stream lease from the pool | Waiting for available connection resources | Pool exhausted or connections held too long |
| Connect timeout | When starting a new connection | Establishing TCP/proxy connection per client | Network, DNS/proxy, or server unresponsive per implementation |
| TLS handshake timeout | When starting TLS handshake if configured separately | Completing handshake | Slow TLS peer or certificate exchange |
| Read/socket inactivity timeout | When a read operation waits for data | Interval with no data received | Peer stopped sending or network hung |
| Response timeout | Per the HTTP client's definition | Waiting for response per library semantics | Response not received within limit |
| Total request timeout | From operation start to final result | Entire request/response within defined scope | Total time exceeds SLA |
| Application deadline | From receiving work until business completion | Queue, HTTP, retries, body processing, and next steps | Caller time budget exhausted |

Terminology varies across libraries. Some libraries call waiting for a connection a connection request timeout, while others call it a pending acquire timeout. A response timeout may mean waiting for headers or an idle gap while reading; inspect the API contract instead of guessing from the name.

## 3. Admission Timeout and Connection Acquisition Timeout

These two timeouts occur before the request can send data over the network, yet they protect two different resources.

### 3.1. Admission Timeout

Admission control decides whether the service accepts more work. Requests may have to wait for:
- A semaphore or concurrency permit.
- A bounded queue.
- A rate limiter.
- Tenant limits.
- Total in-flight request limits.

If the service lacks capacity, waiting indefinitely retains request contexts, payloads, threads/virtual threads, and possibly inbound sockets. Setting an admission timeout or rejecting early protects the heap and shrinks backlogs.

Admission timeout belongs to the application layer; it is not a connection pool timeout. A request can pass admission and still wait for a connection.

### 3.2. Connection Acquisition Timeout

HTTP clients typically reuse connections to cut TCP/TLS handshake costs. When a request needs a connection, the pool may:
- Grant a matching idle connection.
- Create a new connection if capacity remains.
- Wait for a connection used by another request to return.
- Wait for an HTTP/2 stream slot if the connection reached max concurrent streams.
- Reject if the pool or pending queue is full.

Connection acquisition timeout limits time spent waiting for this resource. If the timeout is too long, a request may sit in the queue while the overall deadline nearly runs out. If waiter counts are unbounded, the pool queue also becomes a memory-holding backlog.

### 3.3. Why Can a Pool Run Dry?

Common causes:
- Response bodies not fully read or streams not closed.
- Connections held while the application runs CPU work or calls other dependencies.
- Slow request uploads/downloads.
- Downstream server failing to return responses.
- Pool max per route lower than actual concurrency.
- HTTP/2 stream capacity exhausted.
- Connections marked non-reusable or currently closing.
- Some requests holding connections inside long transactions or callbacks.

Acquisition timeout lets requests escape the queue, but does not fix why connections are held too long. Monitor leased, available, pending counts, and connection hold times.

### 3.4. JDK HttpClient Does Not Expose Pool Acquisition Timeout

Java's `java.net.http.HttpClient` manages connection reuse internally, but the public API does not expose direct settings for maximum pool size or pool lease wait timeouts like some other HTTP clients. `connectTimeout` is not a pool acquisition timeout.

If the application needs admission control, place a semaphore or bounded queue before calling `HttpClient`. That limits in-flight operations at the application layer, not internal connection lease timeouts. For libraries with public connection pools, configure connection acquisition/pending acquire timeouts via the library API.

## 4. Connect Timeout

Connect timeout limits the time spent establishing a new connection. For TCP, this can involve waiting for SYN/SYN-ACK or a proxy tunnel. When an existing connection is reused, connect timeout generally is not applied because no new connection needs to be established.

### 4.1. Connect Timeout Is Not Read Timeout

Connect timeout protects the connection creation phase. It does not limit how long the server takes to process the request after connecting, nor does it necessarily limit reading the response body.

A service can connect in 20 ms yet wait 10 seconds for the response. Raising connect timeout will not solve that case.

### 4.2. DNS and Proxies Require Separate Consideration

Some clients integrate DNS resolution into the connect process, while others have separate resolvers or timeouts. Do not assume connect timeout covers all cases of DNS lookup, proxy discovery, or proxy authentication.

When tight control is required, verify:
- Does the DNS resolver have its own timeout and retries?
- Can proxy resolution block?
- Does proxy `CONNECT` have a separate timeout?
- Is the TLS handshake included in the connect phase or configured separately?
- Can pre-resolved addresses or custom connection factories be used?

Measure phase durations if the library provides instrumentation. Measuring only total connect duration makes it hard to separate slow DNS from a slow TCP handshake.

### 4.3. TLS Handshake

After TCP connect, HTTPS requires a TLS handshake before exchanging HTTP application data. Handshakes can be slow due to network round trips, proxies, certificate validation, or server load.

Some clients include the handshake within connection setup time; others provide a separate TLS handshake timeout. Check semantics for your exact library version. Never assume connect timeout and TLS timeout are always separate or always combined.

## 5. Read Timeout and Socket Inactivity Timeout

Read timeout typically bounds how long a single read operation waits for additional data. In many socket APIs, this is the timeout for one read call or the gap with no new bytes, not total time to download the entire response.

For example, a server sends one chunk every 900 ms and read timeout is 1 second. Every read succeeds even if the response drags on for minutes. If business logic allows the request at most 5 seconds to complete, a total deadline is also required.

### 5.1. Read Timeout Does Not Necessarily Bound Response Body Duration

Suppose a response body is 100 MiB:
- The server sends data steadily.
- Every read receives bytes faster than the read timeout.
- Total download duration can still be very long.

Read inactivity timeout protects against an unresponsive peer; it does not necessarily cap total transfer duration. Combine it with a total deadline, maximum response size, and rate limits if needed.

### 5.2. Socket SO_TIMEOUT

With `java.net.Socket`, `SO_TIMEOUT` applies to blocking reads on `InputStream`. If the wait expires without data, `read` throws `SocketTimeoutException`. The socket may remain open after timeout depending on whether the application decides to continue, retry, or close.

`SO_TIMEOUT` is not a timeout for connect, write, or the whole HTTP call. Nor should you assume JDK `HttpClient` lets you set `SO_TIMEOUT` directly through its builder.

### 5.3. Write Timeout

Some clients provide a write timeout to limit waiting while sending a request body. This helps for uploads or large outbound payloads. JDK `HttpClient` lacks a generic public builder option named `writeTimeout` found in some other libraries; consult the specific API or use operation deadlines/cancellation.

Do not neglect uploads: a request body publisher can be slow, backpressured, or blocked by its data source. The total request deadline must cover uploads if the SLA requires it.

## 6. HTTP Client Response Timeout and Request Timeout

"Response timeout" is a term with varying semantics. It can mean:
- Maximum time waiting for response headers.
- Maximum time waiting for the first byte.
- Maximum idle interval between reads.
- Maximum time for the response exchange until the body handler completes.

Do not configure based solely on the name. Read the client documentation and test against slow response bodies to see whether the timeout ends at headers or after body consumption.

### 6.1. JDK HttpClient: connectTimeout and HttpRequest.timeout

JDK `HttpClient` provides `connectTimeout` on `HttpClient.Builder` and `timeout` on `HttpRequest.Builder`:

~~~java
HttpClient client = HttpClient.newBuilder()
        .connectTimeout(Duration.ofSeconds(2))
        .followRedirects(HttpClient.Redirect.NORMAL)
        .build();

HttpRequest request = HttpRequest.newBuilder(uri)
        .timeout(Duration.ofSeconds(5))
        .GET()
        .build();

HttpResponse<byte[]> response =
        client.send(request, HttpResponse.BodyHandlers.ofByteArray());
~~~

`connectTimeout` applies when establishing a new connection is needed. `HttpRequest.timeout` bounds waiting for a response per JDK `HttpClient` semantics; if no request timeout is configured, the API wait time is effectively unbounded by default.

With `BodyHandlers.ofByteArray`, the response future of `send`/`sendAsync` resolves only after the body has been collected into a byte array. This is only suitable for application-bounded body sizes; large bodies can spike heap usage.

### 6.2. BodyHandlers.ofInputStream Changes Completion Timing

With `BodyHandlers.ofInputStream`, the response may return as soon as the body `InputStream` is ready for the application to read. Stream consumption happens afterward. Never infer that request timeout automatically limits the entire duration the application holds and reads the `InputStream` after the response is delivered.

You must set your own read deadline, limit body size, close the `InputStream`, and track body consumption time. If the application fails to read or close the stream, the connection may not be reused and resources remain held.

### 6.3. HttpTimeoutException and HttpConnectTimeoutException

JDK `HttpClient` can report `HttpConnectTimeoutException` when a connect timeout occurs; it is a subtype of `HttpTimeoutException`. A request timeout may report `HttpTimeoutException`. When logging, preserve the exception type and cause to distinguish connection-phase timeouts from request timeouts.

Do not collapse all timeouts into one error code if operations need to know whether the pool, connect, response, or application deadline is the bottleneck.

## 7. Total Request Timeout and Application Deadline

Total request timeout should bound the whole operation as defined by business requirements. An application deadline can also encompass work before and after the HTTP call.

For example, a deadline starting upon receiving a request:
- Waiting for an admission permit.
- Waiting for connection capacity.
- DNS/connect/TLS.
- Uploading the request body.
- Waiting for a response.
- Downloading the body.
- Decoding/validating the response.
- Retries and backoff.
- Persisting results or updating state.

Setting only `HttpRequest.timeout` can leave steps outside the client's scope or body processing after response delivery outside that budget.

### 7.1. Using a Monotonic Clock

Use `System.nanoTime` to measure elapsed time rather than wall clock, since system clocks can be adjusted:

~~~java
long deadlineNanos =
        System.nanoTime() + TimeUnit.SECONDS.toNanos(3);

long remainingNanos() {
    return deadlineNanos - System.nanoTime();
}
~~~

Before each step, compute remaining time. If insufficient time remains, stop before starting a new operation.

In production code, guard against overflow when adding deadlines if accepting untrusted durations; cap maximum durations and handle zero/negative values.

### 7.2. Do Not Grant the Full Timeout to Every Phase

If the total deadline is 3 seconds, do not set:
- 2 seconds waiting for the pool.
- 2 seconds to connect.
- 3 seconds for response.
- 2 seconds for retries.

Cumulative timeouts can vastly exceed the deadline. Each phase must receive only the remaining budget, usually less than or equal to its individual configured timeout.

### 7.3. Distinguishing Phase Timeouts from Total Deadlines

Phase timeouts help categorize root causes and catch a hung stage. Total deadlines guarantee the entire operation terminates within budget. An operation might never trip any individual phase timeout yet still breach the total deadline due to several slow stages in sequence.

## 8. Retries and Timeouts Must Share a Deadline

Retries add time and load. If each attempt gets a full timeout, total time scales with retry count.

Example:
- Attempt 1 takes 800 ms.
- Backoff 200 ms.
- Attempt 2 takes 800 ms.
- Backoff 400 ms.
- Attempt 3 takes 800 ms.

The total already exceeds 3 seconds even though no single attempt exceeded a 1-second timeout if phase settings are inconsistent.

### 8.1. Retry Only Recoverable Errors

Retries can be considered for certain transient connect errors, resets before side effects, or HTTP statuses permitted by policy. Do not retry every timeout by default: the server may have already processed the request while the response was lost.

For `POST` or non-idempotent operations, an idempotency key or confirmation protocol is required to prevent duplicate side effects.

### 8.2. Backoff Lives Inside the Deadline

Before each retry:
1. Check remaining deadline.
2. Calculate backoff with jitter.
3. If backoff would consume the time needed for an attempt, stop.
4. Do not start a new attempt once the deadline has expired.
5. Bound the total number of attempts.

Never let an unbounded retry queue hold payloads and request contexts after the caller's wait time has expired.

### 8.3. A Timeout Does Not Prove the Server Did Not Process the Request

A client timeout can happen after the server received the request and executed side effects. A timeout only states the client did not receive a result in time. It is not proof that the server rolled back or never received the request.

Retry designs must account for idempotency, deduplication, transaction state, and application acknowledgements.

## 9. Cancellation and Resource Release

When a deadline expires, stop work as soon as possible and release resources according to ownership.

You may need to:
- Cancel pending requests.
- Cancel or close response body streams.
- Cancel body publisher/subscriber subscriptions.
- Close temporary files currently writing bodies.
- Return admission permits.
- Return connections/streams to the pool once the client confirms the exchange ended.
- Stop scheduled retries and backoffs.

`CompletableFuture.orTimeout` only completes the future exceptionally on expiry; do not assume underlying I/O stopped. With `HttpClient.sendAsync`, cancelling the future may request exchange cancellation within the implementation's capability, yet cannot undo side effects already committed on the server.

Do not release a connection permit or byte budget merely because the caller timed out if a background operation still holds resources. Confirm the operation stopped or close the corresponding resource.

## 10. Response Body Lifecycle and Connection Reuse

Arrival of HTTP response headers does not mean the response body has been fully read. The body may be:
- Collected into a byte array.
- Decoded into a `String`.
- Written to a file.
- Read incrementally via an `InputStream`.
- Handled via `Flow`/`BodySubscriber`.

With streaming bodies, the application must close the stream upon finishing or discarding the response. Failing to close the body can keep sockets/HTTP/2 streams open and starve the pool of capacity.

### 10.1. Reading Bodies Within Limits

Do not load unbounded response bodies into the heap. Enforce a maximum body size, stream, or spool to quota-bounded files. When size exceeds the limit, cancel/close the body and return an appropriate error.

### 10.2. Body Streams Require an Owner

The component receiving an `InputStream` must clarify whether it owns and closes it. Typically the caller receiving a response body stream must close it after reading or deciding to drop the body.

~~~java
HttpResponse<InputStream> response =
        client.send(request, HttpResponse.BodyHandlers.ofInputStream());

try (InputStream body = response.body()) {
    processBoundedStream(body);
}
~~~

If `processBoundedStream` reads slowly, a separate body read deadline and byte limit are needed. Request timeout does not necessarily cover the time holding the stream after the response is handed to the caller.

### 10.3. Discarding Bodies Early

If the body is not needed, it still must be consumed or closed per the client contract. Dropping references without closing the stream can hold resources. Under HTTP/2, an abandoned stream must be properly reset/cancelled; the physical connection can keep serving other streams.

## 11. HTTP/1.1, HTTP/2, and What Waiting for a Connection Means

An HTTP/1.1 connection typically serves one request/response exchange at a time as managed by the client; keep-alive allows reuse after the exchange ends. If the body is not yet consumed/closed, the connection may not yet return to a reusable state.

HTTP/2 multiplexes multiple streams over one connection. A request can use an existing connection yet still wait for stream capacity or a flow-control window. Therefore:
- Low connection counts do not prove the pool still has capacity.
- One connection can hold many concurrent requests.
- Stream reset and connection close operate at two different levels.
- Connection acquisition and stream acquisition may have distinct semantics depending on the client.

Do not take a `max connections` figure for HTTP/2 and infer maximum concurrency without accounting for max concurrent streams and flow control.

## 12. Example of Setting a Deadline for JDK HttpClient

The example below uses a request timeout and an admission permit to limit active operations. The permit is an application limit; it is not an internal `HttpClient` lease timeout.

~~~java
final class RemoteService {
    private final HttpClient client = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(1))
            .build();

    private final Semaphore inFlight = new Semaphore(40);

    byte[] fetch(URI uri, Duration totalBudget)
            throws IOException, InterruptedException {
        long deadline = System.nanoTime() + totalBudget.toNanos();
        long remaining = deadline - System.nanoTime();

        if (remaining <= 0
                || !inFlight.tryAcquire(remaining, TimeUnit.NANOSECONDS)) {
            throw new HttpTimeoutException("admission deadline exceeded");
        }

        try {
            remaining = deadline - System.nanoTime();
            if (remaining <= 0) {
                throw new HttpTimeoutException("deadline exceeded before send");
            }

            HttpRequest request = HttpRequest.newBuilder(uri)
                    .timeout(Duration.ofNanos(remaining))
                    .GET()
                    .build();

            HttpResponse<byte[]> response =
                    client.send(request, HttpResponse.BodyHandlers.ofByteArray());

            if (System.nanoTime() > deadline) {
                throw new HttpTimeoutException("application deadline exceeded");
            }

            return response.body();
        } finally {
            inFlight.release();
        }
    }
}
~~~

What the example demonstrates:
- A semaphore limits total in-flight operations in the component.
- `tryAcquire` uses the remaining deadline.
- Request timeout is set to the remaining budget at send time.
- The `ByteArray` body handler waits for the body to be collected before returning the response.
- The permit is released in `finally`.

This is not yet a complete implementation for every workload:
- `totalBudget` must be validated positive and bounded to avoid overflow when computing the deadline.
- `BodyHandlers.ofByteArray` can cause large heap growth; use only when response size is bounded.
- `connectTimeout` belongs to `HttpClient` and applies to new connections, not pool acquire timeout.
- There is no public pool acquisition timeout setting in JDK `HttpClient`.
- Checking the deadline after `send` detects overruns only after the operation completes; `HttpRequest.timeout` is the client-side timeout mechanism for the request exchange.
- For async operations, cancellation and cleanup must be designed for futures/bodies.
- If the body is streamed after the response is delivered, a separate deadline must be set for the body-reading phase.

## 13. Example of Body Streaming with a Deadline

For large responses, you can use `BodyHandlers.ofInputStream` and read in chunks. The caller must then bound body duration and size itself.

~~~java
HttpResponse<InputStream> response =
        client.send(request, HttpResponse.BodyHandlers.ofInputStream());

long bodyDeadline = System.nanoTime()
        + TimeUnit.SECONDS.toNanos(10);

try (InputStream body = response.body()) {
    byte[] buffer = new byte[64 * 1024];
    long total = 0;
    int count;

    while ((count = body.read(buffer)) != -1) {
        if (System.nanoTime() >= bodyDeadline) {
            throw new SocketTimeoutException("body deadline exceeded");
        }

        total += count;
        if (total > MAX_RESPONSE_BYTES) {
            throw new IOException("response body too large");
        }

        process(buffer, 0, count);
    }
}
~~~

Checking the deadline between reads cannot interrupt a hung blocking `read` if the stream lacks a dedicated read timeout. To enforce a hard deadline, you need a client/API supporting timeouts/cancellation for body reads, or execute reads under a mechanism that can cancel and close the stream. On timeout, close the stream and verify the exchange has been released.

For large bodies, writing to quota-bounded temporary files reduces heap pressure. Temporary files require cleanup on timeout, cancellation, or write errors.

## 14. Timeout Configuration by Library

Option names vary; conceptual mappings must be checked against the exact version.

| Library/API | Connection Acquisition | Connect | Read/Response | Whole Operation |
| --- | --- | --- | --- | --- |
| JDK HttpClient | No separate public pool lease timeout | `HttpClient.Builder.connectTimeout` | `HttpRequest.timeout` per request semantics; not a public socket read timeout | Self-managed application deadline |
| Apache HttpClient 5 | Connection request timeout in `RequestConfig` | `ConnectionConfig`/connect settings depending on version | Response/socket timeout per client config | Application-layer deadline/retry budget |
| OkHttp | Connection pool/dispatcher behavior; no single universal pool lease timeout | `connectTimeout` | `readTimeout` and `writeTimeout` | `callTimeout` |
| Reactor Netty/WebClient | Pool pending acquire timeout | Connect timeout | Response/read timeout per config | Reactor/application-layer deadline |

This is an orientation table, not a substitute for exact-version documentation. Options can move or change semantics across major releases. In particular, response timeout and read timeout are not synonymous across all libraries.

### 14.1. Do Not Mix Configuration Names Across Libraries

For instance, do not copy Apache HttpClient's `connectionRequestTimeout` name onto JDK `HttpClient` expecting it to work. Likewise, do not assume OkHttp's `callTimeout` matches JDK's `HttpRequest.timeout` identically.

When switching HTTP clients, audit every phase and write timeout tests for:
- Server not accepting connections.
- Server accepting but not returning headers.
- Server returning headers then stalling the body.
- Server sending body chunks very slowly.
- Pool capacity exhausted.
- Slow DNS/proxy/TLS.
- Slow request upload.
- Caller cancelling the request.

## 15. Choosing Timeout Values Based on SLA

Timeouts must derive from the latency budget and dependency capacity rather than picking the same number for every endpoint.

Illustrative example for an endpoint with a 2-second SLA:

| Phase | Illustrative Budget |
| --- | ---: |
| Admission | 50 ms |
| Connection acquisition | 100 ms |
| Connect + TLS | 400 ms |
| Request upload | 150 ms |
| Wait response + body | 1,000 ms |
| Decode/validate | 200 ms |
| Safety margin | 100 ms |

Phases may overlap or be combined by the library; the table merely aids budget allocation. In real configurations, ensure worst-case totals fit within the deadline while accounting for retries, scheduler delays, GC pauses, and network variance.

### 15.1. Timeouts Too Short

Overly short timeouts can cause:
- False timeouts during brief slowdowns.
- Retry storms.
- Cancelled requests while the server keeps processing.
- Connection churn and repeated TLS handshakes.
- Lower throughput due to retries and reconnects.

### 15.2. Timeouts Too Long

Overly long timeouts can:
- Hold request contexts and buffers for a long time.
- Hold connections/HTTP/2 streams.
- Exhaust the pool.
- Increase in-flight operations.
- Delay detecting failing dependencies.
- Build up queues and grow the heap.

### 15.3. Timeouts Must Work Together with Concurrency Limits

Short timeouts alone do not protect a service if new requests continue arriving unboundedly. Combine:
- Admission control.
- Pool/stream limits.
- Per-dependency concurrency.
- Bounded queues.
- Total deadlines.
- Retry budgets.
- Response size limits.

## 16. Observing Timeouts and Pool Saturation

Measure per-phase latencies where client/framework instrumentation permits. Recommended metrics:

| Metric | Meaning |
| --- | --- |
| Admission wait | Time waiting for permit/queue |
| Pool leased/available/pending | Connection pool status |
| Pool acquisition latency/timeout | Waiting for a connection or stream |
| Connect duration/failure | DNS/proxy/TCP/TLS at measurable granularity |
| Time to first byte | Time until response headers/first byte per instrumentation |
| Response body duration | Time spent reading the entire body |
| Read idle timeout count | Occurrences of no bytes arriving within allowed gap |
| Total deadline exceeded | Operations exceeding the overall budget |
| Request upload duration | Time spent sending the request body |
| Retry count/backoff duration | Load generated by retries |
| Open connections/HTTP/2 streams | Active connection resources in use |
| Response body bytes | Payload sizes and memory/disk budgets |

### 16.1. Classifying Timeouts by Cause

Record timeout types separately:
- Admission rejected/timeout.
- Pool acquisition timeout.
- Connect timeout.
- TLS/DNS/proxy timeout if measurable.
- Response/read timeout.
- Total deadline exceeded.
- Body processing deadline.
- Caller cancellation.

Do not log only a generic "HTTP timeout" message. If all timeouts are lumped together, you cannot tell whether to tune the pool, fix DNS, improve downstream, or throttle producers.

### 16.2. Measuring Pool Wait and Connection Hold Time

Rising pool waits can result from a low max pool size, but also from unclosed response bodies or requests holding connections too long. Measure:
- Time from acquire to release.
- Leased connection count.
- Pending request count.
- Time body streams stay open.
- Responses abandoned without closing.

Do not blindly raise max pool size when pending rises; if downstream has a low quota, adding connections can overload it further.

## 17. Handling Timeouts When They Occur

When a timeout occurs:
1. Identify the timeout phase from the exception/metrics.
2. Log request ID, endpoint, attempt, remaining deadline, and connection reuse state if available.
3. Stop retrying if insufficient deadline remains.
4. Cancel the exchange/body within client capabilities.
5. Close response streams and temporary resources.
6. Keep permits held until the operation truly finishes if it still consumes resources.
7. Do not assume the server has not executed side effects.
8. Retry only if the operation is safe or carries an idempotency key.
9. Watch pool pending, leased, and connection churn after timeouts.
10. Tune phase timeouts based on SLOs and observed data.

## 18. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Using connect timeout as total timeout | Requests can wait very long for response/body | Add request timeout and application deadline |
| Using read timeout as total timeout | Slow-drip responses can drag on indefinitely | Add a total deadline |
| Assuming JDK `HttpClient` has a public pool acquisition timeout | Config thought to exist has no effect | Use admission limits or a client with pool timeout APIs |
| Not closing response `InputStream` | Connections/streams are not released | `try-with-resources` |
| Setting each phase timeout equal to the whole SLA | Total duration exceeds SLA | Pass remaining deadline |
| Retrying after every timeout | Duplicate side effects or retry storms | Idempotency, retry budgets, and backoff |
| Using `BodyHandlers.ofByteArray` for unbounded bodies | Heap pressure/OOM | Streaming and max body size |
| Assuming `orTimeout` stops underlying I/O | Operation keeps running and holding resources | Cancel exchange/client operation and close body |
| Looking only at pool size | Misses pending/hold times | Measure leased, available, pending, and acquisition latency |
| Enlarging pool to cure pending waits | Downstream gets overloaded further | Inspect connection hold time and dependency capacity |
| Ignoring request upload | Operation misses deadline while sending body | Upload timeout/deadline |
| Not distinguishing response headers from body | Thinking responses finished prematurely | Measure TTFB and body completion separately |

## 19. Design Checklist

- [ ] Identify each phase in the HTTP request lifecycle.
- [ ] Set admission limits and cap waiters.
- [ ] Configure connection acquisition timeout if supported by the client.
- [ ] Do not confuse connect timeout with pool acquisition timeout.
- [ ] Verify DNS, proxy, and TLS timeouts per client semantics.
- [ ] Set appropriate response/read inactivity timeouts.
- [ ] Set a total request timeout or application deadline.
- [ ] Propagate remaining deadline across phases and retries.
- [ ] Cap request body and response body sizes.
- [ ] Close response body streams after reading or discarding.
- [ ] Cancellation must release bodies, buffers, and resources when the operation actually stops.
- [ ] Retries have limits, backoff/jitter, and idempotency.
- [ ] Monitor pool leased/available/pending and hold times.
- [ ] Separately measure connect, time-to-first-byte, and body duration.
- [ ] Test pool exhaustion, slow connect, slow headers, slow body, and caller cancellation.

HTTP timeouts are meaningful only when you know where they start and end. Acquisition timeout protects connection/stream queues; connect timeout protects creating new connections; read timeout protects data-waiting intervals; total deadline protects the end-to-end budget. Combining them with concurrency limits, body lifecycles, cancellation, and retry budgets keeps applications from holding connections and buffers too long while pinpointing bottlenecks instead of treating every failure as a generic timeout.
