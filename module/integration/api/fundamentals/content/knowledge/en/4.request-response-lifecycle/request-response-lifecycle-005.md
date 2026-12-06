# Connection, Processing Timeouts, and Overall Call Deadlines

When a sales application calls an order creation API, a slow response can originate from many places: waiting to acquire a connection from a pool, DNS resolution, TCP and TLS setup, sending data, queueing at an API gateway, business processing, calling an inventory service, or reading the response body. Therefore, saying "the API timed out after 3 seconds" **is not enough to describe what expired or what state the business outcome is currently in**.

When designing an API as a communication contract between systems, it is necessary to separate:

- **Connection timeout:** a limit on how long a connection-establishment phase is allowed to take.
- **Response or operation timeout:** a limit on waiting for a processing phase or part of a response, depending on the component applying it.
- **Overall deadline:** the final point in time by which the caller is still willing to continue the work, encompassing pre- and post-processing stages as well as any retries.
- **Cancellation:** a signal requesting that work stop when the result is no longer needed; this signal does not automatically guarantee that every system has stopped or undone business side effects.

A sound design clarifies the call's time budget, how deadlines propagate across a service chain, how uncertain outcomes are handled after timeouts, and how to observe the cause of slowness. These decisions directly impact the **reliability, performance, security, and consistency of integration APIs**.

## 1. Tracing an HTTP call from start to finish

Consider an application sending a `POST /v1/orders` request to an order service. A `201 Created` response arrives only after multiple steps complete.

~~~mermaid
sequenceDiagram
    participant C as Sales client
    participant G as API Gateway
    participant O as Orders API
    participant I as Inventory API
    C->>C: Wait for pool, DNS, TCP, TLS if needed
    C->>G: Send request headers and body
    G->>G: Authenticate, check limits, route
    G->>O: Forward request
    O->>O: Validate business rules, record request
    O->>I: Check/reserve inventory
    I-->>O: Inventory status
    O-->>G: 201 Created + Location
    G-->>C: Response headers and body
    C->>C: Read full body, verify result
~~~

From the caller's perspective, time can be divided into phases:

1. **Request preparation:** read configuration, obtain tokens, select target address, and wait for an available connection in the pool.
2. **Address/connection resolution if needed:** DNS, TCP handshake, TLS handshake, proxy, or tunnel, depending on infrastructure and connection reuse.
3. **Sending request:** write headers and body; a large body or slow network prolongs this phase.
4. **Waiting for response headers:** the receiver routes, authenticates, queues, processes business logic, and may call dependent services.
5. **Reading response body:** data is transferred in chunks, decompressed, and parsed; delays after headers arrive mean the call is still incomplete.
6. **Completion:** close the body or return the connection to the pool; record logs, metrics, traces, and update application state.

Not every call goes through every phase. When **reusing connections**, the client may skip DNS resolution and new TCP/TLS setup. With HTTP/2, multiple requests can run on streams of the same connection. A proxy can introduce additional connection phases between the gateway and backend; a load balancer can queue requests before they enter the handler.

**Crucial distinction:** the time from request start until receiving the **first byte of the response** (often measured as time to first byte, TTFB) is not the time to read the **entire response**. For a body of several hundred MB or an unbounded stream, this difference determines how timeouts must be applied.

### Illustrative timeline

~~~text
Call starts
|--pool wait--|--DNS/TCP/TLS--|--send request--|--server work--|--read body--|
t0                                                                        t_end
|<-------------------------- total call duration ----------------------------->|

                    ^ connection ready
                                                        ^ response headers arrive
~~~

Measuring each phase separately helps distinguish "could not connect" from "connected, but the server took too long to process," or "the server responded promptly, but the client read the body slowly."

## 2. Common timeout types and their scope of impact

A **timeout is a rule limiting wait time**; configuration names differ across libraries, frameworks, proxies, and protocols. Do not assume every parameter named `timeout` caps the entire call.

| Limit type | Related phase | What it does not inherently include |
| --- | --- | --- |
| **Pool-acquisition timeout** | Time waiting to obtain a connection/slot from the pool | Request processing time after acquiring the connection |
| **DNS resolution timeout** | Waiting to look up a domain address | TCP/TLS or response body; many libraries lack a separate DNS timeout setting |
| **Connect timeout** | Time to establish a connection to the target, typically involving TCP and sometimes DNS depending on the library | Server business processing and response delivery time |
| **TLS handshake timeout** | Time to complete the TLS handshake | Reading the body after the secure connection is established |
| **Write/send timeout** | Writing request headers/body onto the connection | Waiting for the server to finish processing |
| **Response-header timeout / TTFB timeout** | Waiting for response headers after sending the request | Reading the entire response body |
| **Read timeout / idle-read timeout** | Limit on waiting for data from the connection as defined by the library | Not necessarily a cap on total time to read the full body |
| **Handler/processing timeout** | Time a server/gateway allows for handling a single request | The full journey from the client's view, especially DNS and connection |
| **Proxy/connection idle timeout** | Time a connection or stream has no activity per infrastructure policy | Not inherently a business task deadline |
| **Overall timeout / deadline** | Total work the caller treats as one call, within the defined scope | Does not automatically reverse business effects if the server already executed them |

For example, a library configured with `connectTimeout = 500 ms` and `readTimeout = 2 s` **does not prove that the entire call takes at most 2.5 s**. Pool waits, DNS, multiple body reads, redirects, retries, and post-receipt processing can all fall outside those limits.

### Connect timeout is not a response timeout

**Scenario A:** the hostname is valid, but a connection cannot be established to the target address. The client may encounter a connection error or connect timeout, and the request never reached the target application's handler.

**Scenario B:** TCP/TLS connected; the client sends the request, but the server is waiting on a database query. Connect timeout does not limit this stage. You need a response-header timeout, handler timeout, or overall call deadline.

**Scenario C:** the server returns headers immediately, but the body is large and streams very slowly. The response-header timeout is already satisfied; controlling the subsequent stage requires a body-read rule or overall call deadline.

### Idle-read timeout may not cap total read duration

Some libraries treat read timeout as the wait limit **between consecutive data receives**. If the server keeps sending small chunks before the timeout window expires, the body can continue for a very long time. For example:

~~~text
Read first byte: 1.9 s
Read next byte:  1.9 s
Read next byte:  1.9 s
...
Per-read timeout: 2 s → does not necessarily time out
Yet total call has exceeded 5.7 s
~~~

Other libraries assign a different meaning to read timeout; check the exact documentation of the client you use. **To bound total duration**, you need a call-wide deadline or a clearly defined total read timeout mechanism.

### Idle connection timeout differs from request timeout

`IdleConnTimeout` in an HTTP client typically governs how long an **idle connection in the pool** is kept before closing. It does not limit how long a handler spends processing an active request. Similarly, a proxy may close idle connections or terminate a stream with no data for a long period; this is a connection setting, not a definition that business work failed.

## 3. Overall call deadlines and time budgets

A **duration timeout** expresses "wait at most this long from the start of this phase." A **deadline** expresses "stop waiting by this point in time." When starting a call at `t0`, you can set:

\[
D = t_0 + B
\]

Where `B` is the total time budget. At a point in time `t`, the remaining time is:

\[
R(t) = \max(0, D - t)
\]

The time limit for a sub-step should be calculated from what remains:

\[
B_{\text{phase}} = \min(B_{\text{phase,max}}, R(t))
\]

This prevents each layer or retry attempt from starting a fresh clock, causing total call time to exceed caller expectations.

**Example 3-second budget** for reading an order:

| Phase | Guiding budget | Notes |
| --- | --- | --- |
| Pool wait + connect if needed | Max 500 ms | If a connection is already available, unused time remains for subsequent steps |
| Send request and wait for response | Majority of remaining budget | Includes gateway, queueing, handler, and dependencies |
| Read/parse response | Reserve some time | Receiving response headers does not mean the client has finished reading |
| Return result or error to caller | Before the 3 s deadline | Do not start a fresh 3 s deadline for each retry |

These values are **illustrative assumptions**, not universal recommendations for every API. Choose deadlines based on UX targets, observed latency percentiles, infrastructure limits, and business criticality.

### A single deadline governs retries as well

Suppose a client has **3,000 ms** end to end. The first attempt takes 1,200 ms and fails transiently; the client waits another 250 ms before retrying. When the second attempt begins, only about **1,550 ms** remain. If you create a fresh 3,000 ms timeout for the second attempt, the client can exceed its original committed deadline.

~~~text
Overall deadline = 3,000 ms
Attempt 1      0 ------------ 1,200 ms   (transient error)
Backoff                     1,200 -- 1,450 ms
Attempt 2                            1,450 ------ <= 3,000 ms
                                                     |
                                                 budget exhausted
~~~

The system should retry only if enough time remains for a new request to have a chance of succeeding. Backoff, connection setup, reading the body, and processing data must all fit within the final budget.

### Using the right clock

Within the **same process**, measuring elapsed intervals should use a **monotonic clock** to avoid bugs caused by system wall-clock adjustments. When propagating a deadline to another process, you can pass **remaining time** via a defined mechanism, or an absolute timestamp while accounting for clock skew and transmission delay. Never send a timestamp and assume every machine's clock is strictly synchronized.

In gRPC, deadline semantics and propagation are supported by the respective libraries. With plain HTTP/JSON, **there is no single arbitrary `Timeout` header automatically understood as a deadline by every server**; propagating budgets requires an application convention implemented consistently by both sides.

## 4. Deadlines across gateways, multiple services, and dependencies

In a microservices environment, a request may traverse a gateway, an order service, an inventory service, and a database. If each layer has its **own 5-second timeout** while the upstream request may only take 3 seconds, operations can keep running even though the user is no longer waiting.

~~~mermaid
sequenceDiagram
    participant C as Client (3s deadline)
    participant G as API gateway
    participant O as Orders service
    participant I as Inventory service
    C->>G: GET /orders (~3s remaining)
    G->>O: Forward request + remaining limit
    O->>I: Call dependency with smaller budget
    Note over I: May wait on DB or another service
    alt Inventory responds within budget
        I-->>O: Result
        O-->>G: Order
        G-->>C: 200 OK
    else Budget exhausted
        C--xG: Client stops waiting
        G--xO: Cancel/timeout if supported
        O--xI: Propagate cancellation signal if supported
    end
~~~

A sound configuration typically aligns limits across layers. For instance, in **an illustrative scenario**:

| Component | Guiding limit | Role |
| --- | --- | --- |
| Client end-to-end | 3.0 s | Deadline seen by the user |
| API gateway | 2.8 s | Leaves buffer for gateway to return an error or response |
| Orders handler | 2.5 s | Allows time to process results and return to gateway |
| Inventory call | ≤ remaining Orders budget, max 1.8 s | Prevents blocking the handler too long |

These numbers **are illustrative only**; there is no rule that every system must choose a 200–300 ms buffer. In production, measure actual latencies, account for network transit, how the gateway computes timeouts, and the nature of the work. For sequential steps, the budget must be divided in sequence; for parallel steps, a single deadline can bound all of them.

### Deadline propagation and cancellation

When a service receives a request with remaining deadline `R`, a child call can apply the limit:

~~~text
child_budget = min(parent_remaining_budget, dependency_max_budget)
if child_budget <= 0:
    stop_before_starting_new_work()
else:
    call_dependency_with_deadline(child_budget)
~~~

Key decisions:

- Propagate the deadline or remaining budget via client libraries, RPC context, or standardized system metadata.
- Propagate **cancellation signals** to DB queries, HTTP clients, or async handlers where supported.
- Do not start new queries or retries when remaining time is insufficient to produce value.
- If cancellation only takes effect in some layers, document that remaining layers may still continue.
- Separate **requests needing fast replies** from **jobs that must run to completion**: long-running tasks should have their own ID, status, and inspection mechanism instead of forcing all work inside a short deadline.

**Canceling a request does not mean rolling back a transaction.** A service may already have saved an order before receiving the cancellation signal. Therefore, clients need a way to retrieve the status rather than concluding "no order exists."

## 5. Example timeout configuration in a Go HTTP client

The Go snippet below illustrates the difference between **connection/response phase limits** and **the request's deadline**. Values must be tuned using real measurements; the example uses a resource-read request.

~~~go
package main

import (
    "context"
    "errors"
    "fmt"
    "io"
    "net"
    "net/http"
    "time"
)

func readOrder(parent context.Context, orderID string) error {
    dialer := &net.Dialer{
        Timeout:   500 * time.Millisecond,
        KeepAlive: 30 * time.Second,
    }

    transport := &http.Transport{
        DialContext:           dialer.DialContext,
        TLSHandshakeTimeout:   600 * time.Millisecond,
        ResponseHeaderTimeout: 2 * time.Second,
        MaxIdleConnsPerHost:   20,
        IdleConnTimeout:       90 * time.Second,
    }

    client := &http.Client{
        Transport: transport,
        Timeout:   4 * time.Second, // additional limit from client
    }

    // Deadline for this call: 3 seconds, shorter than Client.Timeout.
    ctx, cancel := context.WithTimeout(parent, 3*time.Second)
    defer cancel()

    url := "https://api.example.com/v1/orders/" + orderID
    req, err := http.NewRequestWithContext(ctx, http.MethodGet, url, nil)
    if err != nil {
        return err
    }
    req.Header.Set("Accept", "application/json")

    resp, err := client.Do(req)
    if err != nil {
        if errors.Is(ctx.Err(), context.DeadlineExceeded) {
            return fmt.Errorf("call deadline exceeded: %w", err)
        }
        return err
    }
    defer resp.Body.Close()

    if resp.StatusCode != http.StatusOK {
        return fmt.Errorf("HTTP status %d", resp.StatusCode)
    }

    // Example response size limit to avoid unbounded body reads.
    const maxBodyBytes = 1 << 20 // 1 MiB
    body, err := io.ReadAll(io.LimitReader(resp.Body, maxBodyBytes+1))
    if err != nil {
        return err
    }
    if len(body) > maxBodyBytes {
        return fmt.Errorf("response body too large")
    }

    // Parse and validate JSON data against the API schema here.
    _ = body
    return nil
}
~~~

Key takeaways from the example code:

1. `Dialer.Timeout` limits connection establishment per Go's dial semantics; name resolution may occur inside the dial path depending on the resolver/configuration. It does not wait for server business logic.
2. `TLSHandshakeTimeout` limits only the TLS handshake; `ResponseHeaderTimeout` limits waiting for response headers **after sending the request**, not reading the full body.
3. `IdleConnTimeout` applies to **idle connections retained for reuse**, not active requests in progress.
4. `http.Client.Timeout` is an overall limit for requests executed by this client, whereas `context.WithTimeout` sets a deadline **for a specific call**, which may come from a parent task. In the example, the 3-second deadline takes effect before the 4-second client limit if both start at the illustrative moment.
5. The request context can still cancel reading `resp.Body`. Read the full required response and close the body properly; merely receiving `resp.StatusCode` does not prove the body was fully read.

In real applications, **do not create a new `Transport` per request** as shown in the snippet. Create and reuse a transport/client managed over the application lifecycle to leverage connection pooling; per-request deadlines can be set via context as illustrated. Also cap connection counts and concurrency appropriately to avoid overloading dependencies.

### Common pitfall example with Python Requests

~~~python
import requests

response = requests.get(
    "https://api.example.com/v1/orders/ord_517",
    timeout=(0.5, 2.0)  # connect timeout, read timeout
)
response.raise_for_status()
order = response.json()
~~~

In the `requests` library, that timeout tuple sets limits on connect and read wait per the library's semantics; it **is not a 2.5-second deadline for the entire sequence**. If your design requires a hard overall call deadline, use a budgeting/cancellation mechanism suited to the runtime environment rather than summing these two parameters.

## 6. Client timeout, server timeout, and gateway timeout are not synonymous

A request may pass through independent components, each with its own clocks and policies:

~~~text
Client --(HTTPS)--> Load balancer / Gateway --(HTTP)--> API service --(RPC)--> DB/service
  |                       |                         |                  |
  | overall deadline      | upstream timeout        | handler timeout  | query timeout
  | connect/read limits   | idle/connection limits  | work cancellation | lock wait limit
~~~

Outcomes differ depending on which layer expires first:

| Component that timed out | What the client may observe | What remains uncertain |
| --- | --- | --- |
| Waiting for client pool or connection | Client-side exception/timeout, possibly no HTTP status | Whether the request reached the server, depending on how far it got |
| Client deadline expires while waiting | Client-side timeout/cancellation | Whether the server kept processing or committed |
| Gateway waits too long for upstream | Possibly `504 Gateway Timeout` | Upstream may still be running |
| Backend proactively reports busy/unavailable | Possibly `503 Service Unavailable` | How long until retry is appropriate depends on policy |
| Server itself exceeds processing timeout | May return contract error if response not yet started | Once headers/body start sending, cannot arbitrarily "switch" to a new status code |
| Connection reset or body truncated | Network/read/parse error, possibly no complete HTTP response | Whether business effects occurred |

### HTTP status codes to distinguish

- **`408 Request Timeout`:** the server did not receive a complete request within the time it was prepared to wait per HTTP semantics; **not synonymous** with the server taking too long to process business logic after receiving the request.
- **`504 Gateway Timeout`:** the gateway/proxy did not receive a timely response from the upstream needed to complete the request.
- **`502 Bad Gateway`:** the gateway/proxy received an invalid response from upstream or failed to communicate with upstream per its implementation.
- **`503 Service Unavailable`:** the service is temporarily unable to handle requests, e.g., overloaded or in maintenance; may include `Retry-After`.
- **`429 Too Many Requests`:** caller exceeded rate limits; may include `Retry-After` to pace the next call.

Some proxies log **`499`** when the client closes the connection before the server replies. This is a **non-standard logging convention of certain systems**, not a standard HTTP code applications can always expect to receive.

Notably, **when the client itself times out, there is usually no HTTP status code from the server**. Applications must handle timeouts at the transport/client layer rather than expecting a JSON error from the API.

### Failure after the response has started

A server may already have sent `200 OK` and headers before the connection drops partway through the body. The client receives status `200` but **does not have a complete valid representation**. Therefore, handling success also requires verifying the full body was read, JSON parses validly, the schema matches, and—when needed—checking checksums or application data integrity mechanisms.

With streaming, a server can emit several chunks before encountering an error. Once headers have been sent, errors must be signaled via the stream protocol, closing the stream, or supporting metadata, because the initial status cannot reliably be changed.

## 7. Deadline expired: do not assume the business operation failed

This is the most error-prone scenario in integration APIs with write operations.

Suppose an application calls order creation:

~~~http
POST /v1/orders HTTP/1.1
Content-Type: application/json
Idempotency-Key: create-order-pos-0091

{
  "customerId": "cus_104",
  "items": [
    { "sku": "SKU-RED-01", "quantity": 2 }
  ]
}
~~~

The following sequence can occur:

~~~mermaid
sequenceDiagram
    participant C as POS client
    participant O as Orders API
    participant D as Database
    C->>O: POST /orders + Idempotency-Key
    O->>D: Save order ord_517
    D-->>O: Commit succeeded
    Note over O: Prepares to return 201 Created
    Note over C: Deadline expires, client stops waiting
    O--xC: 201 response does not reach client
    C->>O: Retry same key, same payload, or query status
    O-->>C: Stored result / ord_517 URI
~~~

**A timeout only indicates the client did not receive a result in time**; it does not prove the operation was not executed. If the client arbitrarily resends `POST` and the server always creates a new record, the system can create two orders for one purchase intent.

The contract design should support at least one reliable recovery mechanism:

1. **Idempotency key:** the same key within the published scope and retention period, with the same valid payload, is recognized as the same creation intent; the server returns the corresponding result instead of creating duplicates.
2. **Client-generated request ID/business reference:** the client can query the recorded request using a unique identifier under clear deduplication rules.
3. **Asynchronous task resource:** the server returns an ID before long processing; the client can read statuses `queued`, `running`, `completed`, or `failed`.
4. **Status reconciliation:** the API provides a read endpoint to verify the outcome after a timeout/disconnect.

The `Idempotency-Key` header in the example is an **illustrative API convention**. The contract must specify key storage, lifetime, scope, handling of the same key with a different payload, and how the result is returned once the first attempt succeeds. You cannot assume every HTTP server supports this mechanism.

### Retries are safe only when designed together with operation semantics

`GET` is typically idempotent per HTTP semantics; `PUT` and `DELETE` also have idempotent request-effect semantics. `POST` is not idempotent by default. However, **being idempotent does not mean retrying is always safe under every business or infrastructure condition**: consider authentication, state conflicts, rate limits, and remaining deadline.

Do not retry indefinitely on `400`, `401`, `403`, or bad-input errors. For `429`, `503`, network timeouts, and certain `5xx` errors, retries can be appropriate when bounded, jittered, and safe. Respect `Retry-After` if the contract uses it and sufficient time budget remains.

Example general logic:

~~~text
deadline = monotonic_now() + 3 seconds
attempt = 0

while monotonic_now() < deadline:
    remaining = deadline - monotonic_now()
    if remaining < minimum_useful_attempt_budget:
        break

    result = call_api_with_deadline(deadline)

    if result.success:
        return result
    if not retryable(result) or not safe_to_retry(operation):
        return result

    attempt += 1
    if attempt >= max_attempts:
        break

    delay = backoff_with_jitter(attempt)
    if delay + minimum_useful_attempt_budget >= deadline - monotonic_now():
        break
    wait(delay)

return "Outcome unknown or unavailable; reconcile using request ID"
~~~

This is **pseudocode**, not a hard rule for attempt counts or backoff intervals. When multiple systems retry at every layer (client → gateway → service → dependency), total call attempts can grow exponentially. Define which layer owns retries and apply limits to prevent "retry storms" when the system is overloaded.

## 8. Timeouts for long-running operations and streaming communication

Not every request is designed for a short response. Especially for reports, complex searches, large uploads, long polling, and event streams, the contract needs dedicated time-management strategies.

### Asynchronous jobs: decoupling reply time from completion time

Instead of forcing a client to wait 2 minutes for a report:

~~~http
POST /v1/export-jobs HTTP/1.1
Content-Type: application/json

{ "reportType": "monthly-orders", "period": "2026-11" }
~~~

~~~http
HTTP/1.1 202 Accepted
Location: /v1/export-jobs/job_901
Content-Type: application/json

{
  "id": "job_901",
  "status": "queued"
}
~~~

The client receives `jobId` early; processing proceeds independently of the short deadline of the job-creation request. When checking status:

~~~http
GET /v1/export-jobs/job_901 HTTP/1.1
Accept: application/json
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "id": "job_901",
  "status": "completed",
  "resultUrl": "/v1/export-jobs/job_901/result"
}
~~~

When the server returns `202`, it has only **accepted the work for processing**, not confirmed the job finished. Document the job lifecycle, result retention window, polling/webhook mechanism, error codes, and cancellation rules. The deadline of the job-creation request is not synonymous with the job-completion deadline.

### Long polling and streaming

**Long polling** allows the server to hold an HTTP request open until new data arrives or a defined timeout elapses. The client must have enough wait time for a normal long poll, while also applying an overall business deadline/cancellation where appropriate. A long poll returning "no new data yet" can be a **valid result**, not necessarily a server error.

**SSE, WebSocket, or gRPC streaming** can maintain connections far longer than typical requests. Setting a **3-second overall timeout** on an SSE stream meant to run for hours will repeatedly sever the stream after 3 seconds. Rather than applying one short deadline to the **entire lifetime of the stream**, define separately:

- Limits on **connection setup** and handshake.
- Limits on **inactivity/heartbeat intervals** per protocol.
- Policies for **connection closing and reconnecting** after errors.
- Cursors/sequences to **resume** or fetch a snapshot when replay is unavailable.
- Overall limits on the **session or business task** if any, separate from network connection cycles.

For large uploads/downloads, control body size, reasonable minimum throughput, activity timeouts, and deadlines suited to the payload size; do not mechanically apply small-JSON-API timeouts to large files.

## 9. Pooling, connection reuse, and overall system performance

In high-throughput APIs, opening a new TCP/TLS connection for every request adds both latency and CPU overhead. HTTP clients typically use **connection pooling** and keep-alive to reuse connections.

However, a pool with a concurrency limit can also become a wait queue:

~~~text
20 connections/slots busy
50 new requests arrive together
→ some requests wait for the pool before starting to send
→ overall call deadline keeps ticking down
~~~

Measure pool wait time, connection setup time, TTFB latency, and body read time separately. Increasing connection counts indefinitely does not fix overload: it can shift pressure onto upstream APIs, databases, or gateways.

Practical principles:

- **Reuse HTTP clients/transports** where suited to application lifecycle; close response bodies properly to return resources to the pool.
- **Limit concurrency and queues** so waiting requests do not accumulate without bound.
- Consider **HTTP/2 multiplexing** and concurrent stream limits; do not assume each request maps to one TCP connection.
- **Warm up connections** or minimize new connections on latency-sensitive paths, while still handling DNS updates and endpoint changes safely.
- Set wait times **per dependency**; a fast inventory endpoint and a large report-export endpoint need not share the same deadline.
- Monitor **retry amplification**: extra send attempts can worsen tail latency when a service is overloaded.

Timeouts should be paired with **admission control, circuit breakers, backpressure, queue limits**, or equivalent protections when systems are sufficiently complex. A timeout only stops waiting; if timed-out requests keep executing and get retried, system load can increase instead of decrease.

## 10. Observing and diagnosing timeouts from real data

When an integration complains "the API is slow," you need data separating which phase was slow and how far the call got. The contract may specify `X-Request-Id` or `traceparent` per tracing conventions so both sides can correlate timings and errors; do not put tokens or sensitive data in logs.

Metrics to measure:

| Metric | Question it helps answer |
| --- | --- |
| End-to-end latency (p50, p95, p99) | How long does the client actually wait and how high is tail latency? |
| Pool acquisition wait | Are requests stalling before getting a connection? |
| DNS, TCP connect, and TLS handshake | Where is connection setup time increasing? |
| Time to response headers | Are the server/gateway/dependencies processing slowly? |
| Response body duration and bytes | Is a large response or slow transfer the cause? |
| Timeout count by phase | Did connect, response-header, body read, or overall deadline expire first? |
| Remaining deadline when calling dependencies | Is work sent downstream when almost out of budget? |
| Retry attempts, backoff, and idempotency hits | Is there a retry storm or duplicate writes? |
| Server in-flight, queue depth, saturation | Is the backend bottlenecked on queues, CPU, or DB? |
| Proxy 504/502/503, client cancellations | Which point actively terminated communication? |

### Troubleshooting table

| Symptom | First check |
| --- | --- |
| Sudden slowness only on new-connection requests | DNS, TCP/TLS, proxy, network path, endpoint resolution |
| Connection established but TTFB is high | Gateway queue, authentication, handler, DB, dependencies |
| Headers arrive quickly but parsing body takes long | Body size, chunked transfer, bandwidth, compression, stream reading |
| Timeouts happen only under high load | Pool wait, concurrency limits, queues, retry amplification |
| Client times out yet server logs success | Deadline mismatch, cancellation, and reconciliation/idempotency mechanisms |
| Gateway returns many `504`s while backend logs success | Upstream timeout is shorter than the time backend takes to finish and return response |
| SSE/long polling consistently drops after a fixed interval | Proxy/load balancer idle timeout, heartbeats, and stream deadline |

### Logs must clarify "who expired first"

A useful incident log record might look like:

~~~json
{
  "requestId": "req_8e4",
  "operation": "POST /v1/orders",
  "attempt": 1,
  "elapsedMs": 3002,
  "deadlineMs": 3000,
  "phase": "waiting_response",
  "errorCode": "CLIENT_DEADLINE_EXCEEDED",
  "upstreamStatus": null,
  "idempotencyKeyPresent": true
}
~~~

This example illustrates diagnostic data; the fields are **application conventions**, not an HTTP standard. `upstreamStatus: null` indicates the client **did not receive an HTTP status**; do not infer the server returned `500` or did not save the order. Avoid logging full idempotency keys if keys may contain sensitive information; log only a presence flag or hashed value per policy.

## 11. Applied scenario: creating an order within a 3-second limit

A sales application must respond to the user within **3 seconds**. The Order API calls inventory and payment; the network can be slow. Design in the following order:

1. **Define output contract:** if completed within the deadline, return `201 Created` with the order URI. If the outcome is not yet determined, return an **uncertain** status notice on the client side and use a reconciliation workflow.
2. **Choose a reconcilable operation ID:** the client generates an idempotency key or client request ID per contract; the server persists it durably before business side effects that must be deduplicated.
3. **Set a 3-second overall deadline:** measured from when the client initiates the operation; all attempts and body handling must fit inside this window.
4. **Set dependency phase limits:** e.g., connection time, pool acquisition, inventory response, and gateway processing. Allocate from remaining time; leave margin for returning the response.
5. **Propagate cancellation when possible:** the server limits wasted work after the client stops waiting, without assuming a committed transaction rolls back.
6. **Design conditional retries:** retry transient errors only when budget remains, idempotency is safe, and load limits are respected.
7. **Check after timeout:** if the client does not receive a result, look up by request ID or retry with the **same idempotency key and same payload** per policy. Never issue a new key just to "try again."
8. **Measure and test realistically:** simulate disconnects after commit, gateway timeout shorter than handler, slow DNS, truncated response bodies, duplicate retries, and traffic spikes.

If the backend regularly takes longer than 3 seconds in practice, revisit the **interaction model**. Consider switching to an **order creation job** resource or a `pending` status with polling/webhooks instead of forcing all work to finish synchronously. Do not simply raise timeouts while ignoring user experience and duplicate-creation risks.

### A small design decision table

| Finding | Typically sound decision |
| --- | --- |
| Application makes multiple internal calls via the same SDK | Share context/deadline, track remaining budget |
| Write request has business effects and may time out after commit | Provide idempotency key and reconciliation endpoint |
| Library only offers connect/read timeouts | Do not claim to have an overall deadline until a separate mechanism is implemented |
| Gateway timeout is much shorter than handler | Align budgets and propagation, reduce wasted work |
| Long-lived streaming responses | Separate handshake, idle/heartbeat, and business lifetime limits |
| p99 rises due to connection pool waits | Measure pool wait and cap concurrency before raising timeouts |

## 12. Common misconceptions

| Misconception | Why it is wrong | Correct understanding |
| --- | --- | --- |
| "Connect timeout 1 s, read timeout 2 s means total is at most 3 s" | Phases and read-timeout semantics do not add up to a single deadline | Use a separate overall deadline |
| "Once `200 OK` is received, the request is complete" | The body may not be fully read yet, or the connection may drop mid-stream | Complete only after receiving and validating required data |
| "Client timeout means the server did not create the order" | The server may have committed and lost the response | Look up the result or safely retry with the key |
| "Give every retry a full 3 s" | Combined attempts exceed what the user accepts | Share one deadline across all attempts |
| "Setting huge timeouts eliminates errors" | Masks bottlenecks, holds resources longer, and worsens tail latency | Measure slow phases, cap load, and improve architecture |
| "`IdleConnTimeout` controls slow requests" | Applies only to idle connections per specific client/proxy | Use appropriate response/handler/overall deadlines |
| "Canceling context rolls back everything" | Cancellation is a signal; many operations cannot be undone | Design state, idempotency, and reconciliation |
| "`504` definitely means backend has not processed yet" | Upstream may have completed but the gateway did not receive it in time | Verify via logs/traces and authoritative status |
| "Just give SSE a 3 s deadline like a JSON API" | Streams expected to run long will be cut repeatedly | Separate setup timeout, heartbeat/idle, and reconnect |
| "Retry at every layer to be safe" | Multiplies request counts and worsens overload | Designate the responsible retry layer and apply retry budgets |

## 13. Checklist before publishing a timeout/deadline contract

- [ ] Defined when **total call** measurement starts and when completion is reached.
- [ ] Distinguished pool, DNS/connect/TLS, request send, response headers, body, and idle connection timeouts.
- [ ] Set an overall deadline aligned with UX goals, covering body handling and retries per published scope.
- [ ] Configured consistent waits and remaining-budget propagation across services, gateways, and dependencies.
- [ ] Established a cancellation policy and documented limits on canceling work that already caused effects.
- [ ] Provided idempotency or reconciliation for write operations when outcomes are uncertain.
- [ ] Ensured retries are conditional on safety, use jittered backoff, bound attempts, and respect `Retry-After` if used.
- [ ] Distinguished HTTP error responses from transport timeouts/cancellations/resets without responses.
- [ ] Provided dedicated interaction models, timeouts, and termination conditions for long tasks/streaming.
- [ ] Instrumented logs/metrics/traces for slow phases, exhausted deadlines, retries, and connection pool pressure.

## 14. Self-practice

**Scenario 1:** A client configures connect timeout 400 ms and read timeout 2 s. The response emits a small JSON chunk every 1.8 s, for 10 chunks total. Is the client guaranteed to stop after 2.4 s?

**Hint:** No. Depending on library semantics, the read timeout may reset each time data arrives. To cap total duration, use an appropriate overall deadline.

**Scenario 2:** The API returns `504 Gateway Timeout` at 4 seconds, while backend logs show the order committed at 4.2 seconds. Should the client automatically resend `POST` with a new key?

**Hint:** No. Look up the result by request ID or safely retry using the **same idempotency key and same payload** per the contract. `504` does not prove the order was not created.

**Scenario 3:** An application needs a reply within 2 seconds. The client tries a first call for 1.4 seconds, then backs off for 300 ms. Should it retry with a new 2-second timeout?

**Hint:** No. Only about 300 ms of the original budget remain, not counting other overhead. Check whether enough useful budget remains before retrying, or return an uncertain state/reconcile afterward.

**Scenario 4:** A system uses SSE to send continuous updates for 30 minutes. Every stream disconnects after exactly 60 seconds. What should be checked first?

**Hint:** Check client, gateway, and load balancer deadlines/idle timeouts, heartbeats, buffering, and reconnect policies. Do not simply increase the connect timeout, because the connection was already established successfully.

**Scenario 5:** A partner observes `200 OK`, but the JSON parser reports a truncated body. Does that count as a successful API call?

**Hint:** Not yet. Receiving the status does not guarantee the entire valid representation arrived. Classify read/parse errors, assess retry safety, body size limits, and reconcile if the operation had write effects.

## Key Takeaways

**Connection timeout** protects the connection-establishment phase; **response/read timeout** protects data-receiving phases per library semantics; **overall deadline** limits the total time a party still accepts for the call, including retries and remaining work. When a deadline expires, distinguish **"did not receive result in time"** from **"business action definitely did not happen."** By propagating time budgets, managing cancellation, designing idempotency/reconciliation, and measuring each phase, an API becomes a predictable and reliably operable integration contract.
