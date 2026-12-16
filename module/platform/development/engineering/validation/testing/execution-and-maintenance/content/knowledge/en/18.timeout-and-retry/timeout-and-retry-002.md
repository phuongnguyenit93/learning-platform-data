# Distinguishing Connection, Response, and Condition-Wait Timeouts

A test calling an API can fail because it cannot connect to the server, because it connects but the server responds too slowly, or because the request completed yet the business state the test needs has not appeared yet. These three situations require three different timeout settings and handling approaches.

A **connection timeout** limits the time to establish a connection. A **response/read timeout** limits the time waiting for a response or data according to the HTTP client's semantics. A **condition wait** limits the total time waiting for a business condition to reach its expected state, typically via polling or receiving an event. Confusing these timeout types makes tests hard to diagnose, triggers retries in the wrong place, and can hang CI.

## 1. Three Wait Types Solve Three Different Problems

| Wait type | Question to answer | Failure examples | Appropriate check |
|---|---|---|---|
| Connection timeout | Can the client establish a connection to the endpoint within the allowed time? | TCP connect timed out, host unreachable, or server not accepting connections. `Connection refused` is usually an immediate error, not necessarily a timeout. | Limit connect time; record host/port and connection error. |
| Response/read timeout | After sending the request, does the client receive a response or subsequent data within the allowed time? | Slow server processing, hung upstream, or a response stream that stops sending data. | Limit response/read wait per client; record status, latency, and phase. |
| Condition wait | Does the business state the test is waiting for appear before the overall deadline? | Job remains `PROCESSING`, event has not been processed by consumer, or read model has not synced. | Poll the condition or wait for notification with an overall deadline. |

An HTTP request can succeed on the first two wait types and still not satisfy the third condition. For example, `POST /exports` returns `202 Accepted` very quickly, but the export job needs another 12 seconds to finish. Conversely, if the status endpoint is unreachable, the condition wait should not keep polling blindly until the deadline expires without recording the connection error.

```text
Test starts
    |
    v
Establish connection -------------------> Connection timeout
    |
    | Connection succeeded
    v
Send request & receive response --------> Response/read timeout
    |
    | HTTP response received
    v
Read status / wait for event -----------> Condition-wait deadline
    |
    +--> Condition met: PASS
    +--> Terminal failure: FAIL immediately
    +--> Deadline expired: TIMEOUT with diagnostics
```

## 2. Connection Timeout

A connection timeout limits how long the client waits to establish a connection to the server. For HTTP over TCP, this typically covers opening the TCP socket; DNS, proxy, and TLS handshake details depend on the HTTP client and its configuration.

Common scenarios:

- Host or port is unreachable from the runner.
- Firewall, network policy, or routing blocks the connection.
- Server is not listening on the configured port.
- Server is overloaded and rejects or drops new connections.
- Connection pool fails to lease a connection if pool acquisition timeout is configured separately.

### 2.1. Connection Timeout Is Not Server Processing Time

If a TCP connection is established and the server then takes 10 seconds to process the request, the connection timeout does not necessarily bound those 10 seconds. You need a response/read timeout or an overall call timeout to control the subsequent phase.

### 2.2. DNS, Proxy, and TLS May Have Separate Timeouts

Not every library folds DNS lookup, proxy negotiation, and TLS handshake into the same connection timeout. Some clients use a separate resolver; some have timeouts for pool leases or handshakes; others only offer an overall request-level timeout.

When investigating a timeout, record the client and version, protocol (HTTP/1.1 or HTTP/2), whether a proxy was used, what endpoint resolved, and whether the connection was reused from a pool. Do not conclude that a "connect timeout" guarantees the TCP handshake actually started.

### 2.3. Connection Pool Acquisition Is a Separate Step

A client may need to borrow a connection from a pool before sending a request. If the pool is exhausted, the request must wait for a connection to be returned. This is a pool-acquisition/connection-request timeout, not a TCP connect timeout.

When tests run in parallel, pool exhaustion can cause request timeouts even while the server is healthy. Distinguish between:

- Waiting for an available connection in the pool.
- Opening a new TCP connection.
- Waiting for a server response after the request is sent.

### 2.4. Example with Java HttpClient

JDK `HttpClient` lets you configure a client-level connection timeout:

```java
import java.net.http.HttpClient;
import java.time.Duration;

HttpClient client = HttpClient.newBuilder()
    .connectTimeout(Duration.ofSeconds(2))
    .build();
```

If `connectTimeout` is unset, JDK HttpClient may wait according to the implementation/OS default. In tests, set an explicit value to bound failure time when an endpoint is unreachable.

Note: `connectTimeout` only applies when establishing a new connection is needed. If the client reuses an existing pooled connection, a new connect step might not happen. To test connect timeouts, fixture/network setup must ensure the test actually opens a new connection.

## 3. Response Timeout and Read Timeout

After connecting and sending the request, the client waits for the server to reply. Some libraries call this limit response timeout; some call it read timeout; some offer both or only a total request/call timeout.

Two common semantics:

- **Response timeout:** limits the time waiting for the response to start or for response headers, per library definition.
- **Read timeout:** limits the duration of a single read operation or the inactivity gap during which the client receives no new data. With streaming, a response can last longer than the read timeout overall as long as data keeps arriving steadily.

Naming is not completely uniform across HTTP clients. Always read the documentation for your exact library/version and verify whether the timeout covers reading the entire response body or only receiving headers.

### 3.1. Slow Response Example

An API accepts a request immediately but queries a database or waits on another service before sending a response. The TCP connection already succeeded, so connection timeout is no longer the relevant bound. The client needs a response timeout or overall request timeout.

### 3.2. Stalled Response Stream Example

An endpoint returning a large file or event stream may send headers early and then stream the body in chunks. A read timeout typically governs the wait for a single read or the silence between chunks, depending on the library. If the server sends one chunk every few seconds, total download time can exceed the read timeout value interpreted as "time between reads" without violating the inactivity timeout.

If you need to bound total download time, set an overall call/request deadline outside the read timeout.

### 3.3. Request Body Write Timeout

Uploading a request body can also be slow. Some clients provide a separate write timeout to bound how long writing data to the socket takes. Write timeout does not replace connect/read timeouts. For large uploads, control both body transmission time and server processing time.

## 4. Overall Request/Call Timeout

Many libraries provide a total timeout for an entire HTTP call. This timeout typically spans multiple phases: DNS, connect, writing the request, server processing, and reading the response body; exact scope depends on the library.

An overall timeout acts as a safeguard so a single request cannot drag on indefinitely when component timeouts are insufficient or one phase lacks its own bound.

For example, a client has:

- Connection timeout: 2 seconds.
- Read timeout: 4 seconds.
- Write timeout: 3 seconds.
- Call timeout: 8 seconds.

If the combined phases exceed 8 seconds, the call timeout can terminate the request before any individual component timeout expires. The overall timeout does not have to equal the sum of component timeouts; they can overlap and apply along the same timeline.

### 4.1. Example with OkHttp

OkHttp 4.x/5.x provides timeouts for connect, read, write, and the entire call. Example using `Duration` overloads:

```java
import java.time.Duration;

import okhttp3.OkHttpClient;

OkHttpClient client = new OkHttpClient.Builder()
    .connectTimeout(Duration.ofSeconds(2))
    .readTimeout(Duration.ofSeconds(4))
    .writeTimeout(Duration.ofSeconds(3))
    .callTimeout(Duration.ofSeconds(8))
    .build();
```

In OkHttp, `callTimeout` limits the entire call from start to completion, including DNS, connection, writing the request, and reading the response body. `readTimeout` applies to read operations / inactivity during reads, not total file download duration. `connectTimeout` controls opening a new connection; existing pooled connections do not need a new TCP connection.

Example executing a request and closing the response body:

```java
import okhttp3.Request;
import okhttp3.Response;

Request request = new Request.Builder()
    .url("https://api.example.test/v1/orders")
    .get()
    .build();

try (Response response = client.newCall(request).execute()) {
    if (!response.isSuccessful()) {
        throw new IllegalStateException(
            "Unexpected HTTP status: " + response.code()
        );
    }
    String body = response.body().string();
    // Parse and verify body.
}
```

Closing `Response` is required to release the body and allow the connection to be reused. Do not hold a response open while the test waits on an unrelated condition.

### 4.2. Example with JDK HttpClient

JDK HttpClient provides a client-level `connectTimeout` and a request-level `HttpRequest.timeout`:

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

HttpClient client = HttpClient.newBuilder()
    .connectTimeout(Duration.ofSeconds(2))
    .build();

HttpRequest request = HttpRequest.newBuilder()
    .uri(URI.create("https://api.example.test/v1/orders"))
    .timeout(Duration.ofSeconds(6))
    .GET()
    .build();

HttpResponse<String> response = client.send(
    request,
    HttpResponse.BodyHandlers.ofString()
);
```

`HttpRequest.timeout` bounds request processing time per JDK HttpClient semantics; with `BodyHandlers.ofString()`, completion includes receiving the body to construct the String. JDK HttpClient does not expose an independent `readTimeout` API like OkHttp. If you need per-read timeouts on a stream, design custom handling for `BodySubscriber`/streams or choose a client with an explicit read timeout.

### 4.3. Python Requests Example

Python Requests accepts a `(connect, read)` tuple:

```python
import requests

response = requests.get(
    "https://api.example.test/v1/orders",
    timeout=(2, 5),
)
response.raise_for_status()
```

The first value is the connect timeout; the second is the read timeout. Requests' read timeout is the wait for data between reads, not an absolute total deadline for the entire download. If you need a total time limit, add a deadline in the calling layer or an appropriate cancellation mechanism.

## 5. Condition Wait: Waiting for Business State

A condition wait is not an HTTP request timeout. It is an overall deadline for a test waiting for an external condition to reach a desired state. The condition may be observed by polling a status API, reading a database, receiving an event, or awaiting a webhook.

Example:

1. Test sends `POST /exports`.
2. API returns `202 Accepted` and a `jobId`.
3. Test polls `GET /exports/{jobId}`.
4. Status transitions `QUEUED` → `RUNNING` → `SUCCEEDED`.
5. Test verifies the export file exists and can be downloaded.

The HTTP request creating the job may take only 200 ms. Each status poll may take 100 ms. Yet the whole job may take 15 seconds. The test needs a condition-wait deadline, rather than setting a 15-second response timeout on the job creation request and assuming it waits for the job to finish.

### 5.1. A Condition Wait Must Have an Overall Deadline

A wait loop can be expressed as follows:

```text
deadline = monotonic_now() + 20 seconds
last_state = unknown

while time_remaining(deadline) > 0:
    request_timeout = min(per_request_limit, time_remaining(deadline))
    response = read_job_status(request_timeout)

    if response.state == SUCCEEDED:
        verify_final_result()
        return PASS

    if response.state in [FAILED, CANCELLED, REJECTED]:
        return FAIL immediately with failure details

    wait(min(poll_interval, time_remaining(deadline)))

return TIMEOUT with last_state and attempt_count
```

Use a monotonic clock to compute the deadline. Every poll request must have its own timeout that does not exceed the remaining time. Otherwise, a final request could hang past the condition-wait deadline.

### 5.2. Poll Interval Is Not a Response Timeout

The poll interval is the pause between two checks. For example, poll every 250 ms. Each poll's response timeout might be 2 seconds. The condition-wait deadline might be 20 seconds.

These three values serve different purposes:

- Poll interval controls query frequency.
- Response timeout controls how long a single query may wait.
- Condition-wait deadline controls the total time waiting for the state.

Do not set the poll interval equal to the response timeout or use a single fixed sleep in place of a condition wait.

### 5.3. Stop Immediately on Terminal States

Do not treat every non-success state as still pending. `FAILED`, `CANCELLED`, and `REJECTED` are usually terminal states. Polling until the deadline after a job has already failed only wastes time and obscures the real cause.

Classify HTTP statuses as well:

- `401`/`403`: usually stop immediately due to authentication/authorization failure.
- `400`/`422`: usually stop immediately due to an invalid request.
- `429`: handle according to `Retry-After` and the deadline.
- `502`/`503`/`504`: retry only if policy defines them as transient failures.
- `404` for a newly created job: retry briefly only if the contract permits read-after-write delay; otherwise treat as an error.

## 6. Layering Timeouts Properly

A test can have multiple nested timeouts. Design them so outer layers have enough time to collect evidence and clean up after inner layers finish.

| Layer | Illustrative example | Scope |
|---|---:|---|
| Pool acquisition | 1 second | Waiting to borrow a connection from the pool. |
| Connection timeout | 2 seconds | Establishing a new connection. |
| Read/response timeout | 4 seconds | Waiting for a response or data per client semantics. |
| Overall HTTP call timeout | 8 seconds | An entire HTTP call. |
| Condition-wait deadline | 25 seconds | Waiting for job/event/business state. |
| Test method timeout | 35 seconds | Includes setup, action, wait, assertion, and cleanup. |
| CI job timeout | Pipeline-dependent, e.g., a few minutes | Entire job and artifact collection. |

These are illustrative numbers only. Real values must reflect normal latency, SLAs/SLOs, the CI environment, payload sizes, and cleanup duration. Never make the test method timeout shorter than an inner condition wait.

### 6.1. Total Timeout Is Not Simple Arithmetic Addition

If connect timeout is 2 seconds and read timeout is 4 seconds, that does not mean every call always has a 6-second timeout. The client might reuse a connection, perform internal retries, follow redirects, or enforce an overall call timeout. Phases can overlap or repeat.

Set timeouts according to library semantics and verify them with controlled tests. Do not rely on adding configuration numbers together to guess real behavior.

### 6.2. Reserve Budget for Cleanup

If a test method has a 35-second deadline and the condition wait is allowed 25 seconds, the remainder is for creating test data, verifying outcomes, saving evidence, and cleaning up. If the condition wait times out, time is still needed to record the last observation and release resources.

## 7. Retry: Only Retry with Reason

Timeouts and retries are related but distinct. A timeout decides when to stop waiting; a retry decides whether to execute the operation again.

### 7.1. Safe vs. Unsafe Retries

| Operation | Retryable? | Conditions |
|---|---|---|
| GET job status | Usually yes | Request has no side effects and policy permits transient errors. |
| GET resource | Usually yes | Resource read has stable semantics and no side effects. |
| POST create order | Not by default | Retry only when an idempotency key/deduplication is guaranteed by the contract. |
| PUT replace same representation | Potentially | Endpoint is genuinely idempotent and version/preconditions are handled properly. |
| DELETE resource | Potentially | API defines safe repeat behavior; check `404`/`204` per contract. |
| Upload file | API-dependent | Upload session, checksum, or idempotency token prevents duplicates. |

If the client times out after sending a POST, the server may have committed the data while the response was lost. Retrying the POST can create duplicate records. Before retrying, determine whether the server already executed the operation; use an idempotency key if the API supports it.

### 7.2. Exponential Backoff and Jitter

A retry policy typically increases wait intervals progressively:

\[
delay_n = \min(base \times 2^n, maxDelay)
\]

For example: 200 ms, 400 ms, 800 ms, then capped at 2 seconds. Jitter adds small randomness so multiple clients do not retry simultaneously.

In test suites, a deterministic retry schedule can aid reproducibility; jitter is usually needed only when testing behavior under load or simulating production clients. Regardless of policy, total retries must remain within the overall deadline.

### 7.3. Respect Retry-After

When the server returns `429` or `503` with `Retry-After`, the client should honor it if required by the contract. The value can be seconds or an HTTP-date. If the requested wait exceeds the remaining deadline, stop and report timeout rather than sending an early request against server instructions.

### 7.4. Limit the Retry Budget

Infinite retries can turn an outage into heavier load. Set a maximum attempt count or total deadline, record attempt counts, and distinguish the final error from preceding errors. Do not retry `400`, `401`, or contract errors as if they were transient network failures.

## 8. Condition-Wait Example Using Awaitility

Awaitility fits well for waiting on asynchronous state in Java tests. Simple example:

```java
import static org.awaitility.Awaitility.await;
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.time.Duration;

await()
    .pollDelay(Duration.ZERO)
    .pollInterval(Duration.ofMillis(250))
    .atMost(Duration.ofSeconds(20))
    .untilAsserted(() -> {
        JobStatus status = jobClient.getStatus(jobId);
        assertEquals("SUCCEEDED", status.value());
    });
```

This example assumes `jobId` was created earlier and `jobClient.getStatus()` has its own per-HTTP-request timeout. If a poll request can take 5 seconds, a 20-second condition wait cannot guarantee its deadline unless the HTTP call itself is bounded.

If a `FAILED` state must stop immediately, write a predicate that classifies terminal states:

```java
await()
    .pollInterval(Duration.ofMillis(250))
    .atMost(Duration.ofSeconds(20))
    .until(() -> {
        JobStatus status = jobClient.getStatus(jobId);
        if (status.isFailed() || status.isCancelled()) {
            throw new AssertionError(
                "Job reached terminal state: " + status.value()
            );
        }
        return status.isSucceeded();
    });
```

Do not configure broad exception ignoring that swallows `AssertionError` or programming errors. If transient exceptions must be retried, ignore only explicitly identified exceptions and ensure terminal failures exit immediately.

## 9. Testing Each Timeout Type Separately

Timeout tests should prove the exact phase. A test asserting only "request timeout" without distinguishing connect, response, or condition wait makes regressions hard to spot.

### 9.1. Testing Connection Timeouts

Ways to construct the scenario:

- Use a test network namespace/container with controlled routing or firewall rules.
- Use an address/port with no listener to test fast connection refused errors, noting this is usually an immediate failure rather than a timeout.
- Use a proxy or network fault tool to simulate controlled dropped connections.

Do not rely on an external internet IP believed to be "unresponsive"; differing routing and firewalls across runners make tests unstable. Tests must have short timeouts, clean up network rules, and run in isolated environments.

### 9.2. Testing Response Timeouts

Use a mock HTTP server or test server with endpoints that:

- Delay sending response headers.
- Send headers and then delay the body.
- Send chunked bodies with silence gaps longer than the read timeout.
- Send slow responses with periodic data to distinguish inactivity timeouts from overall timeouts.

Each endpoint should be named after its scenario with explicitly configured delays. Do not use client-side sleeps to assume the server reached a given phase; the server fixture should record requests and emit signals when processing begins.

### 9.3. Testing Condition-Wait Timeouts

Use a simulated job whose state never transitions to success, or a test fixture that stays `PROCESSING` until the test deadline expires. Verify:

- The test stops within the overall limit.
- The poll count matches the interval.
- The last observed state is recorded.
- No threads/timers/connections remain running after the test ends.
- Terminal failures stop earlier than the timeout.

### 9.4. Do Not Use Fixed Sleeps as Proof

A test server may intentionally delay responses, but the test client should not `sleep(5)` and assume a request timed out. Assert exceptions/statuses based on actual timeouts, use server latches or events to synchronize phases, and set clear upper bounds.

## 10. Classifying Timeout Errors in Reports

Timeout exceptions vary across libraries. You may encounter `ConnectException`, `SocketTimeoutException`, `HttpTimeoutException`, `InterruptedIOException`, `UnknownHostException`, pool acquisition errors, or framework wrapper exceptions.

Do not classify solely by generic exception name. Record:

- Active phase: DNS, pool acquisition, connect, TLS, write, wait response, read body, or condition polling.
- Client and version.
- URL host/port with sensitive paths/queries redacted.
- Configured timeout and actual elapsed time.
- HTTP status if a response was received.
- Attempt number, retry reason, and Retry-After.
- New connection vs. connection reused from pool.
- Job ID/correlation ID and last observed state for condition waits.

### 10.1. Diagnostic Table

| Symptom | Likely cause | What to check next |
|---|---|---|
| Error occurs before server logs receive the request | DNS/connect/pool/proxy | Resolver, route, port, pool metrics, and proxy. |
| Connection succeeds but no response headers arrive | Slow server processing or hung upstream | Server trace, queue depth, response timeout. |
| Headers arrive but body stalls mid-stream | Read/inactivity timeout or broken stream | Chunk interval, body size, and read timeout semantics. |
| HTTP `202` returns fast but job is unfinished | Condition wait not met | Job state, worker, events, and read model. |
| Multiple poll requests time out simultaneously | Status service/dependency degraded | Service health, pool saturation, and rate limits. |
| Fails only under parallel execution | Pool exhaustion, worker contention, or too-short global deadline | Pool lease timeout, concurrency, and CI resources. |
| Timeout occurs after POST may have committed | Command outcome unknown to client | Idempotency key, lookup by request/business ID before retrying. |

## 11. Anti-Patterns to Avoid

| Anti-pattern | Consequence | Better approach |
|---|---|---|
| Using one large timeout for every phase | Unclear whether failure was connect, response, or business wait. | Configure per-phase timeouts and an overall deadline. |
| Setting only connect timeout | Requests can hang after connecting. | Set response/read and overall call timeouts. |
| Setting only read timeout | New connections or pool acquisition can wait too long. | Set connect and pool timeouts separately. |
| Treating poll interval as a timeout | A single poll can hang indefinitely. | Per-request timeout and condition deadline. |
| Retrying every exception | Masks contract/auth bugs and increases load. | Allowlist retries for transient failures. |
| Retrying POST after timeout without idempotency | Creates duplicate side effects. | Idempotency key or reconciliation before retry. |
| Increasing timeout after each retry | Unbounded total duration. | One overarching deadline/retry budget. |
| Using fixed sleep to wait for a job | Slow and flaky. | Poll the condition or listen for events. |
| Not closing response bodies | Connection pool exhaustion. | Close response/stream on every exit path. |
| Not saving phase/last state | Timeouts become hard to investigate. | Log structured diagnostics with redacted data. |

## 12. Timeout Design Example for an Async API Flow

Suppose a test creates a report, waits for a worker to process it, and downloads the resulting file.

### Step 1: Send the Command

`POST /v1/reports` has a 2-second connect timeout and a 5-second call timeout. The request uses a test-run-specific idempotency key. The test verifies a `202` response and saves `jobId`.

### Step 2: Poll Status

Each `GET /v1/reports/{jobId}` has a 1-second connect timeout, 2-second read timeout, and 3-second overall call timeout. The condition-wait deadline is 30 seconds; the poll interval starts at 250 ms and backs off up to 1 second.

### Step 3: Classify State

- `QUEUED`/`RUNNING`: continue waiting.
- `SUCCEEDED`: verify `fileId` and metadata.
- `FAILED`/`CANCELLED`: stop immediately, save failure reason.
- `429`/`503`: handle per retry policy and deadline.
- `401`/`403`/`422`: stop immediately.

### Step 4: Download File

The download request has a timeout scaled to the file size, plus an overall download deadline. For large streams, distinguish inactivity/read timeout from total download time.

### Step 5: Cleanup

Close response bodies, save redacted evidence, delete reports/files belonging to the run ID, and terminate context. The test method timeout must exceed the combined budget of the command, condition wait, download, and cleanup.

## 13. Timeout and Retry Review Checklist

### Connection and Response

- [ ] Connection timeout is configured for new connections.
- [ ] Pool acquisition timeout is distinguished if the client uses a connection pool.
- [ ] DNS/proxy/TLS timeouts are understood for the specific client/version.
- [ ] Response/read timeout matches response type and streaming behavior.
- [ ] Write timeout is considered for large request bodies.
- [ ] Overall call/request timeout bounds an entire HTTP operation.
- [ ] Response bodies/streams are always closed or cancelled properly.

### Condition Wait

- [ ] Clear success condition and overall deadline exist.
- [ ] Poll interval is not confused with request timeout.
- [ ] Each poll request has a timeout not exceeding remaining time.
- [ ] Terminal failures stop immediately without waiting for timeout.
- [ ] Last observation, attempts, and elapsed time are saved.
- [ ] Events/polls are filtered by job ID or correlation ID.

### Retry and CI

- [ ] Only defined transient failures are retried.
- [ ] Side-effecting commands retry only when idempotency is guaranteed.
- [ ] Backoff, jitter, and Retry-After follow policy.
- [ ] Retry budget fits inside the overall deadline.
- [ ] Test method and CI job budgets exceed inner timeouts.
- [ ] Separate tests exist for connect, response/read, and condition-wait timeouts.
- [ ] Diagnostics include phase, client version, and timeout config without secrets.

## 14. Maintaining Timeout Policies in CI/CD

Manage timeouts centrally in shared HTTP client configurations and test helpers rather than scattering arbitrary numbers across tests. Set defaults by dependency type, allowing controlled overrides when tests verify special scenarios. Record HTTP client versions because timeout semantics can differ between libraries and releases.

Track per-phase latencies: connect time, header latency, body read time, job completion time, and poll counts. When CI slows down, these metrics distinguish resource-starved runners from exhausted connection pools, slow server processing, or poorly sized condition-wait deadlines.

Never fix flaky tests by raising every timeout or retrying the entire suite. Identify the slow phase, inspect final states, and pick purpose-built timeouts. When timeouts and retries are designed layer by layer, tests finish within bounded limits, errors are cleanly classified, and operational results remain reproducible, analyzable, and traceable.
