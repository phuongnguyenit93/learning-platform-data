# Time Budget of an Entire Request

A client calls `GET /orders/42` and sets a **3-second timeout**. After 3 seconds, the client may still have received nothing, even though the server only needed 400 ms to query the database. The remaining time was consumed waiting on the connection pool, resolving DNS, establishing TCP/TLS, sending the request, passing through proxies, queuing on the server, or downloading the response body. If the client automatically retries without accounting for elapsed time, an operation that supposedly has a 3-second timeout can stretch to 10–15 seconds.

This lesson belongs to the **Timeouts and Errors** chapter in the **INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS** module. The goal is to build a **time budget** for *an entire HTTP request–response operation*: from the moment the application starts the operation until it finishes receiving and processing the required result. We will distinguish deadlines from individual timeouts, allocate a budget across DNS, connect, TLS, upload, server wait, download, redirects, and retries; interpret error codes, propagate deadlines across multiple services, and practice with Java, JavaScript, and `curl`.

## 1. What Is a Time Budget?

**The time budget of a request** is the maximum amount of time the system allows a **logical operation** to consume before concluding it can no longer wait according to policy.

For example, suppose the application sets a goal: from the moment the user clicks **View Order**, calling the API and receiving enough data to display must not exceed **3,000 ms**. At the start, the application has 3,000 ms; after 1,200 ms, it only has 1,800 ms left — **there is no fresh 3,000 ms** granted for each subsequent step.

Three scopes should be distinguished:

| Scope | Example | What is measured |
|---|---|---|
| **Logical operation** | "Fetch the order and data for display" | Includes multiple HTTP calls/retries if defined by the application |
| **Single HTTP exchange/attempt** | One invocation of `GET /orders/42` | Includes the steps of that single call according to client policy |
| **Single hop** | Gateway calling the Orders service | Only the work on this hop, not equivalent to total operation duration |

A request may traverse multiple hops. Adding a 2-second timeout at each hop **does not produce** a 2-second timeout for the user.

### Start and End Points Must Be Defined

"Request finished" can mean several things:

- The request body has been fully sent.
- **Response headers** and status code have been received.
- The **first byte** of the response has been received (*time to first byte*, TTFB).
- The **entire response body** has been received.
- JSON has been parsed, validated, and application state updated.

If the UI needs full JSON to render, receiving `200 OK` is not enough: **the body may still be in transit** or get truncated mid-stream. An **end-to-end** budget must cover through the end point that the business logic actually cares about.

For streaming without a fixed end point (SSE, event streams, continuous downloads), separate the **budget for setup/receiving first data** from policies for **idle timeout, heartbeat, and stream lifetime**. Do not mechanically apply a "read entire body" deadline to a stream designed never to end.

## 2. Where Does Time Go in an HTTP Journey?

A request traveling to the server and back can go through these stages:

```mermaid
flowchart TD
    A["Client starts operation"] --> B["Wait for slot/connection pool"]
    B --> C["DNS lookup if needed"]
    C --> D["Establish TCP or QUIC"]
    D --> E["TLS handshake when using HTTPS"]
    E --> F["Send request headers and body"]
    F --> G["Proxy/gateway, queues, and routing"]
    G --> H["Server processing, DB/other service calls"]
    H --> I["Response headers/first byte"]
    I --> J["Download full response body"]
    J --> K["Decode/decompress/parse/validate"]
    K --> L["Application receives result"]
```

The diagram is a **logical model** for inspecting sources of latency; it does **not** claim all stages are always strictly sequential: HTTP/2 multiplexing, connection reuse, streaming uploads, and parallel processing can cause intervals to overlap.

| Stage | When does it occur? | Why can it be slow? |
|---|---|---|
| Pool wait | Using an HTTP client with connection/stream limits | Exhausted slots, other requests occupying connections |
| DNS | Hostname needs resolution | Cache miss, slow or failing resolver |
| TCP/QUIC connect | New connection needed | Packet loss, route/RTT, unresponsive server |
| TLS | HTTPS/new secure connection | Handshake, certificate verification, slow network |
| Request send | Especially large POST/uploads | Low bandwidth, slow server reads, backpressure |
| Proxy/gateway | Multi-tier systems | Queues, load balancing, policies, proxy retries |
| Server processing | API, DB, or downstream | Locks, queries, saturation, fan-out |
| Wait for first byte | After or during sending | Server/transport has not produced response yet |
| Response download | Large file/JSON or poor network | Slow byte transfer, interrupted stream |
| Parse/validate | After or concurrent with download | Large JSON/XML, decompression, and schema validation |

**Do not infer from "server processing took 400 ms" that the client only needs a 400 ms timeout.** Server application metrics usually exclude DNS, pool wait time, or client-side response download time.

## 3. Example of a 3,000 ms Budget Calculation

Suppose a request has no retries and the stages in the example are measured sequentially:

| Stage | Time used | Remaining budget |
|---|---:|---:|
| Start | 0 ms | 3,000 ms |
| Pool wait | 120 ms | 2,880 ms |
| DNS | 80 ms | 2,800 ms |
| TCP + TLS | 200 ms | 2,600 ms |
| Send request | 50 ms | 2,550 ms |
| Gateway and server wait | 250 ms | 2,300 ms |
| App/DB processing | 1,200 ms | 1,100 ms |
| Wait for and receive response headers | 100 ms | 1,000 ms |
| Read response body | 300 ms | 700 ms |
| Decode/parse/validation | 100 ms | **600 ms** |

Example total = **2,400 ms**, leaving **600 ms**. The table illustrates the idea of a "decreasing budget", not a formula for directly summing every real-world metric: many metrics measure **overlapping intervals**. For example, TTFB may already include most of the server processing time, so adding TTFB to server processing would **double count**.

The proper formula for a simple deadline:

```text
totalBudget = 3_000 ms
elapsed = currentMonotonicTime - operationStart
remaining = totalBudget - elapsed

if remaining <= 0:
    stop waiting/starting the next operation
else:
    grant timeout for next work <= remaining
```

In a non-overlapping timeline, segments can be summed to verify the total. In a real system, measure **end-to-end elapsed time** as the source of truth, then use per-stage metrics to diagnose causes.

### Reserving Room for Final Processing

If 150 ms remains and the body still needs to be downloaded and parsed as JSON, **do not** start another retry with a 150 ms timeout and leave no time to return the result to the user. You can reserve a *safety margin* (e.g., 100–200 ms depending on requirements) for response encoding, network, parsing, and cleanup; this is a **system policy**, not an HTTP constant.

## 4. Per-Stage Timeouts Do Not Equal an Overall Request Deadline

HTTP clients, web servers, and proxies typically have multiple timeouts:

| Config/concept | Typical scope | Should not be mistaken for |
|---|---|---|
| **Pool acquisition timeout** | Waiting for a connection/slot from pool | Length of the entire HTTP request |
| **DNS lookup timeout** | Limits DNS lookup per resolver/client | Request completion time |
| **Connect timeout** | Establishing a new connection | Body read timeout or server processing |
| **TLS handshake timeout** | Performing TLS handshake | Subsequent JSON read time |
| **Write/upload timeout** | Sending request body | Server response generation time |
| **Response/header timeout** | Waiting for response/headers/first byte per API | Full body download time |
| **Read/idle timeout** | Limits gap waiting for data on stream | Total stream duration |
| **Per-attempt request timeout** | One HTTP call per library semantics | Overall deadline across retries |
| **Operation deadline** | From start to end of full logical operation | A single per-connection timeout |

Names and semantics **vary by library**, especially "read timeout" and "request timeout". Some clients measure time waiting between two byte reads; some measure until response headers arrive; some include receiving the body when the handler reads it fully. **Read the API documentation for the library in use** rather than guessing from setting names.

### Example of Timeouts That Look Reasonable but Are Wrong

```text
connect timeout       = 2 s
read timeout          = 3 s (reset after each read)
max retries           = 3 times
backoff               = 0.5 s, 1 s
overall op deadline   = NONE
```

If each attempt takes nearly 3 seconds and the client retries three times, total time can far exceed **3 seconds**; if the server keeps trickling a little data before each idle timeout, a stream can also run very long without violating the "read idle timeout".

**Solution:** establish an **overall deadline** and treat per-stage timeouts as **local caps** inside that deadline.

## 5. How Does a Deadline Differ from a Timeout?

A **timeout** typically describes a **maximum duration**, e.g., "wait for connect no more than 500 ms."

A **deadline** is a **completion cutoff point** for the operation, e.g., "the entire task must finish before a cutoff determined as start time + 3 seconds."

At the start:

```text
start     = t0
budget    = 3_000 ms
deadline  = t0 + 3_000 ms
```

After waiting 400 ms on the pool and calling downstream for 900 ms, roughly 1,700 ms remains. If we again set a 3,000 ms timeout for the next call, total time **can exceed the deadline**.

### Measuring Time with a Monotonic Clock

Within **a single process**, measure elapsed time using a **monotonic** clock such as `System.nanoTime()` (Java) or `performance.now()` (JavaScript), rather than taking `System.currentTimeMillis()` and assuming the system clock is never adjusted.

```java
long startedNanos = System.nanoTime();
long elapsedNanos = System.nanoTime() - startedNanos;
long remainingNanos =
    java.time.Duration.ofSeconds(3).toNanos() - elapsedNanos;
```

`System.nanoTime()` is suited for calculating **elapsed time within the same process**, not as a UTC timestamp to send to another server. Monotonic counters across different machines **do not share a common origin**.

When sharing deadlines across services, an explicit contract is usually needed: send a relative **remaining timeout** or send an **absolute timestamp with a timezone/clock-skew policy**. Both have trade-offs; see the section on propagating deadlines across services.

## 6. Define Budgets per Operation, Not Only per URL

An "Order Details" screen may require:

```text
loadOrderPage()
  ├── GET /orders/42
  ├── GET /customers/C101
  └── GET /shipping/O-42
```

If the three requests run **sequentially**, setting 3 seconds **per request** can make the page take nearly 9 seconds (excluding parse/render). If they run in **parallel**, total time may depend on the slowest request, though total cost and resource limits still matter.

Appropriate design:

```text
loadOrderPage budget = 3 s
  ├── call A: timeout <= remaining
  ├── call B: timeout <= remaining
  └── call C: timeout <= remaining
all calls share one operation deadline
```

**Parallel requests do not mean each request gets the full 3 seconds with extra time left over for parse and render.** The overall operation deadline still applies to the defined business completion point.

### Budget by SLO or Arbitrary Config?

Expectations should come from user needs and service SLOs:

- UI needs fast responses to avoid stalling interactions.
- Payments should not use timeouts so short they routinely miss valid responses, nor wait indefinitely.
- Large file-export reports may choose an asynchronous job and polling model rather than holding one very long HTTP request.

A **latency SLO** like "99% of requests succeed under 1 second" is a measurement target, **not automatically a 1-second timeout**. A timeout is a decision to stop waiting; setting it too low can trigger mass timeouts even when the server is operating normally. Setting it too high can exhaust resources and degrade UX.

## 7. Budgets at Each Hop: Client, Gateway, Backend, Database

Suppose:

```text
Browser ──> API Gateway ──> Orders service ──> Inventory service
       3 s           ?                  ?
```

If the browser only waits 3 seconds while the gateway is willing to wait 10 seconds for Orders, the system may keep consuming resources long after the user has stopped waiting.

Conversely, if Orders calls Inventory with a 3-second timeout **even though only 500 ms remains** in the overall deadline, the request has no chance to finish in time.

One allocation approach:

```text
Initial client-side budget:          3_000 ms
Consumed before reaching gateway:      400 ms
Time remaining at gateway:           2_600 ms
Gateway reserves margin to write:      200 ms
Budget for calling Orders:           2_400 ms
Orders spent on queue/validation:      500 ms
Budget for Inventory (with margin):  <= 1_900 ms, minus other reserves
```

Numbers are illustrative only; **downstream budgets must shrink according to remaining time**, rather than resetting large timeouts at every hop. Transit time between two services also consumes budget.

### Propagating Deadlines via Headers

Standard HTTP has no **mandatory, universal** deadline header that every server automatically enforces. Internally, a convention can be defined, such as:

```http
X-Request-Timeout-Ms: 1700
```

This is an **illustrative custom header**: it reports remaining milliseconds per an internal contract. Do not assume libraries or proxies will enforce that header automatically.

A rule each service can apply:

```text
incomingRemaining = remaining timeout reported by a trusted caller
localMax          = service limit for this operation
effectiveBudget   = min(incomingRemaining, localMax)

elapsedHere       = time consumed in this service
downstreamBudget  = effectiveBudget - elapsedHere - safetyMargin
```

If `downstreamBudget <= 0`, do not start new downstream work just to watch it fail.

**Security:** do not unconditionally trust deadline headers declared by Internet users. The gateway must validate/cap or assign the budget itself; internal services must apply **localMax** and resource limits regardless of values sent by the client.

### Relative Timeout vs. Absolute Deadline

- **Relative remaining timeout** (e.g., 1,700 ms) does not depend on UTC clocks across machines, but **transit and queuing time** on the next hop also consume budget. The receiver must recalculate based on arrival time and an appropriate policy.
- **Absolute deadline** (e.g., an RFC 3339 timestamp) lets multiple hops see the same expiration point, but depends on **clock skew** and an agreed format. Each hop still needs a monotonic clock to measure local elapsed intervals.

RPC technologies like gRPC have their own deadline/timeout mechanisms; do not assume those conventions are standard headers for every HTTP REST API.

## 8. Timeout and Cancellation Do Not Guarantee the Server Stops Working

Suppose a client sends:

```http
POST /orders HTTP/1.1
Host: api.example.test
Content-Type: application/json

{"sku":"P-42","quantity":2}
```

The server creates the order successfully, **then** the connection breaks before the response reaches the client. The client sees a timeout, yet the order was created.

This is an **uncertain state** (*ambiguous outcome*): a timeout only indicates **the client did not receive a result in time**; it does not prove the server operation failed.

Similarly, when a client cancels a request:

- The HTTP client may close the connection or cancel a stream.
- The gateway/backend may receive an interrupt signal, but not every library or task stops immediately.
- A DB transaction or asynchronous job may already have completed.
- Committed side effects **are not automatically rolled back** just because the client stopped waiting.

Therefore, cancellation must be propagated **best effort** to work that can still be stopped, and business logic must prepare for the possibility that the work already happened.

### Retrying POST Can Create Duplicate Results

After a timeout, resending `POST /orders` with the same body can create **two orders** if the API has no deduplication protection. For operations that must "execute once", the API may support an **idempotency key** or a resource-creation model using `PUT` with a stable identifier, along with server-side duplicate checks.

An idempotency key **is not a mandatory feature of every API**: it must be published and properly enforced by the endpoint, especially when the first request committed but the response was lost. Do not add an arbitrary header and assume the server will deduplicate.

## 9. Retry, Exponential Backoff, and the Shared Budget

Retries help with transient errors, but **each retry also consumes time**. Distinguish:

- **Retry policy:** when retries are allowed, max attempts, and valid conditions.
- **Per-attempt timeout:** maximum duration for one attempt.
- **Backoff/jitter:** how long to wait between attempts to avoid simultaneous load spikes.
- **Overall deadline:** when the entire operation must end.

Example of a **3,000 ms** budget illustrating two attempts:

```text
t =    0 ms: start GET /orders/42
t =  900 ms: attempt 1 ends due to transient error
t = 1100 ms: 200 ms backoff completed
t = 1100 ms: start attempt 2, remaining 1900 ms
t = 2400 ms: attempt 2 succeeds, download and parse finished
t = 3000 ms: deadline, must not be exceeded
```

If attempt 1 consumed 2,900 ms, leaving 100 ms, **retrying is not necessarily wise**. There may not be enough time for connect, processing, and body read; in that case return a clear error result.

### Check Rule Before Each Retry

```text
remaining = budget - elapsed
if remaining <= reserveForCompletion:
    do not retry

attemptTimeout = min(perAttemptCap, remaining - reserveForCompletion)

if backoffRequired:
    if backoff >= remaining - reserveForCompletion:
        do not retry
    else:
        wait backoff with jitter within budget
```

Do not give **each** attempt a 3-second timeout when the entire operation only has 3 seconds. Backoff must also fit within the deadline, never added outside the budget.

### When to Retry?

| Situation | Can retry? | Warning |
|---|---|---|
| Idempotent `GET` hits transient network error | Possible per policy | Budget left? Retry quota left? |
| `503 Service Unavailable` | Possible under right conditions | Avoid adding load to an overloaded service |
| `429 Too Many Requests` | Only if policy/rate limit permits | Read `Retry-After`, do not retry immediately by default |
| `504 Gateway Timeout` | Possible for some GETs/reads | Downstream may still be processing |
| `400` malformed syntax | Usually no | Resending the same body will not fix it |
| `401`/`403` | Do not auto-retry indefinitely | Must handle authentication/permissions |
| `POST` creating resources | Do not auto-retry blindly | Ambiguous outcome, requires idempotency semantics |

`Retry-After` may appear with certain statuses like `429` or `503` and can be a number of seconds or an HTTP-date. If the suggested wait **exceeds remaining budget**, do not wait past the deadline; return the info so the calling layer can decide when to start **a new operation**.

### Jitter and Retry Storms

If 1,000 clients time out together and all retry at exactly 100 ms, the server can suffer a second load surge. **Exponential backoff with jitter** helps spread out retry timings, but does not replace rate limiting, retry quotas, circuit breakers, and an overall budget.

## 10. Redirects Also Consume Time

An HTTP client may follow `Location` when the server returns redirect codes such as `301`, `302`, `303`, `307`, or `308`.

Example:

```http
GET /reports/42 HTTP/1.1
Host: api.example.test
Accept: application/json
```

Server returns:

```http
HTTP/1.1 302 Found
Location: https://files.example.test/report/42
```

The client must call another host, `files.example.test`. This can incur **new DNS, new connection, new TLS, and a new body download**. If a 3-second timeout resets on every redirect, a chain of 5 redirects can exceed the user's expected total time.

How to handle:

- Count redirects within the **same operation deadline**.
- Limit the maximum number of redirects to avoid loops.
- Control host switches, HTTPS-to-HTTP downgrades, cookies, and credentials.
- Respect method changes per status; notably `307`/`308` preserve the method when clients auto-redirect.
- Do not automatically retry upload requests when the body cannot be replayed or the operation has uncertain side effects.

**An HTTP-level successful redirect does not guarantee the final response has the expected media type.** An API might redirect to an HTML login page; the client must check the final status, final URL, `Content-Type`, and actual body before deserializing JSON.

## 11. Java 11+: Sharing One Deadline Across HTTP Calls

Java's `HttpClient` provides several useful capabilities:

- `HttpClient.Builder.connectTimeout(Duration)` bounds the **new connection establishment** phase per JDK semantics; it is not a total timeout for every request. With a reused connection, there is typically no new connect to bound.
- `HttpRequest.Builder.timeout(Duration)` sets the timeout of the **current request** per Java HTTP Client semantics. It **does not automatically know** how much time the application already spent in previous attempts, backoff, or business logic.
- `HttpTimeoutException` signals a timeout per Java HTTP Client behavior. `HttpConnectTimeoutException` is a more specific subtype of `HttpTimeoutException` for connect timeouts.
- `HttpClient.Redirect.NEVER` helps the example control redirects; if the application enables following redirects, the redirect chain must be included in the budget.

The self-contained Java 11+ example below bounds the **entire GET operation** to around 3 seconds, allowing up to two attempts and a short backoff. The numbers are illustrative configuration, not a general recommendation for all APIs:

```java
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.net.http.HttpTimeoutException;
import java.time.Duration;

public class OverallRequestDeadline {
    private static final Duration TOTAL = Duration.ofSeconds(3);
    private static final Duration FINISH_MARGIN =
        Duration.ofMillis(200);

    static Duration timeLeft(long startedNanos)
            throws HttpTimeoutException {
        long elapsed = System.nanoTime() - startedNanos;
        long usable = TOTAL.toNanos()
            - elapsed - FINISH_MARGIN.toNanos();

        if (usable <= 0) {
            throw new HttpTimeoutException(
                "Operation deadline reached"
            );
        }
        return Duration.ofNanos(usable);
    }

    static void shortBackoff(long startedNanos)
            throws Exception {
        // Do not start a retry if too little time remains.
        if (timeLeft(startedNanos).compareTo(
                Duration.ofMillis(150)) <= 0) {
            throw new HttpTimeoutException(
                "Not enough budget for another attempt"
            );
        }
        Thread.sleep(100);
    }

    public static void main(String[] args) throws Exception {
        long started = System.nanoTime();

        HttpClient client = HttpClient.newBuilder()
            .connectTimeout(Duration.ofMillis(500))
            .followRedirects(HttpClient.Redirect.NEVER)
            .build();

        URI uri = URI.create(
            "https://api.example.test/orders/42"
        );

        // Illustrates bounded retry for GET only.
        for (int attempt = 1; attempt <= 2; attempt++) {
            Duration attemptBudget = timeLeft(started);

            HttpRequest request = HttpRequest.newBuilder()
                .uri(uri)
                .header("Accept", "application/json")
                .timeout(attemptBudget)
                .GET()
                .build();

            HttpResponse<byte[]> response;
            try {
                // ofByteArray buffers body in memory: use only for small payloads.
                response = client.send(
                    request,
                    HttpResponse.BodyHandlers.ofByteArray()
                );
            } catch (HttpTimeoutException timeout) {
                if (attempt == 2) {
                    throw timeout;
                }
                shortBackoff(started);
                continue;
            }

            if (response.statusCode() == 503 && attempt == 1) {
                shortBackoff(started);
                continue;
            }

            if (response.statusCode() != 200) {
                throw new IOException(
                    "Unexpected HTTP status: " +
                    response.statusCode()
                );
            }

            if (System.nanoTime() - started >
                    TOTAL.toNanos()) {
                throw new HttpTimeoutException(
                    "Operation completed after deadline"
                );
            }

            System.out.println(
                "Received " + response.body().length +
                " bytes in attempt " + attempt
            );
            return;
        }
    }
}
```

**Key takeaway:** before **each attempt**, the code recalculates `timeLeft(started)` from a **single start timestamp**, so the second attempt does not get another 3 seconds. Backoff sits inside the budget; the code reserves 200 ms for remaining work.

Limitations of the example:

1. `api.example.test` is an illustrative name, not a real service. Replace it with an endpoint you are authorized to access when running.
2. **Only GET is retried** in an illustrative scenario. Real retries on HTTP status `503` or timeouts must also consider endpoint policy, `Retry-After`, quotas, and system load impact.
3. `BodyHandlers.ofByteArray()` can load the entire response into RAM. Production APIs need size limits or streaming for large bodies.
4. Java `HttpRequest.timeout` **does not automatically bound** JSON parsing, rendering, DB calls, or business-layer retries. The code only measures up to receiving `byte[]` and checks elapsed; if strict timeouts are needed for parsing too, appropriate per-step control/cancellation must be implemented.
5. Timeout behavior when the body is read with `BodyHandlers.ofInputStream()` differs from when the body is fully received before `send()` returns: **by default**, the request timeout does not serve as a deadline for the subsequent stream reading performed by the application.
6. `Thread.sleep` and the scheduler provide no hard real-time guarantees. A deadline is a **best-effort policy in normal OSes and runtimes**, not a real-time guarantee.
7. If the thread is interrupted, `HttpClient.send` may throw `InterruptedException`; the code does not swallow the interrupt and blindly retry forever.

### What If a Timeout Occurs After Sending a POST?

Do not reuse the GET retry logic to automatically retry `POST /payments` or `POST /orders`. The client may not have received the response even though the server committed. You need endpoints that declare **idempotency semantics**, transaction status lookup mechanisms, or reconciliation workflows before sending another side-effecting request.

## 12. JavaScript: The Budget Includes Body Download

In browsers, `fetch()` returns a `Response` once the response is received per Fetch semantics, while **the body may not be fully read yet**. Therefore:

```javascript
const response = await fetch("/api/orders/42");
// Not guaranteed that the entire JSON has finished downloading, decoding, and parsing.
const data = await response.json();
```

If you only measure until `fetch()` resolves, the metric misses body download and JSON parsing time.

In environments supporting `AbortSignal.timeout()`, you can use **a single signal** for both the request and body reading:

```javascript
async function getOrder(timeoutMs = 3000) {
  const signal = AbortSignal.timeout(timeoutMs);

  const response = await fetch("/api/orders/42", {
    method: "GET",
    headers: { Accept: "application/json" },
    signal
  });

  if (!response.ok) {
    throw new Error("HTTP " + response.status);
  }

  const contentType = response.headers.get("content-type") ?? "";
  if (!contentType.toLowerCase()
      .startsWith("application/json")) {
    throw new Error("Unexpected Content-Type: " + contentType);
  }

  // Body reading also uses the same signal from response/fetch.
  return await response.json();
}
```

`AbortSignal.timeout` helps cancel the fetch/body read associated with the signal within runtime capabilities. **It does not interrupt a synchronous JavaScript computation already running** and cannot undo side effects that already occurred on the server. Older environments may lack this API; in those cases, use `AbortController` and an appropriate timeout mechanism, clearing the timer in `finally`.

### Deadline Across Multiple Requests, Not Reset per Call

If an operation requires two sequential requests, do not call `AbortSignal.timeout(3000)` **twice** and treat that as the same 3-second budget. Create one shared signal for both:

```javascript
async function loadPageData() {
  const signal = AbortSignal.timeout(3000);

  const orderResponse = await fetch("/api/orders/42", {
    signal
  });
  if (!orderResponse.ok) {
    throw new Error("Order HTTP " + orderResponse.status);
  }
  const order = await orderResponse.json();

  const customerResponse = await fetch(
    "/api/customers/" + encodeURIComponent(order.customerId),
    { signal }
  );
  if (!customerResponse.ok) {
    throw new Error(
      "Customer HTTP " + customerResponse.status
    );
  }
  const customer = await customerResponse.json();

  return { order, customer };
}
```

Both HTTP requests and body reads use **one signal created at the start**. However, very heavy parsing/transformation or UI rendering after the promise resolves must also be counted in the **total operation time** if that is the end point the user cares about.

A timeout abort is not HTTP status `408` or `504`: the browser may throw an exception and have **no valid response** from which to read a status. Conversely, a `504 Gateway Timeout` is an **actual HTTP response** sent by a gateway to the client.

## 13. Using `curl` to Measure Latency and Limit Time

Example command in Bash:

```bash
curl -sS -o /dev/null \
  --connect-timeout 0.5 \
  --max-time 3 \
  -w 'dns=%{time_namelookup}s connect=%{time_connect}s tls=%{time_appconnect}s first_byte=%{time_starttransfer}s total=%{time_total}s\n' \
  'https://api.example.test/orders/42'
```

Meaning:

- `--connect-timeout 0.5` bounds connection establishment per curl's semantics (which can include DNS and handshake in applicable contexts).
- `--max-time 3` limits the duration of **a single transfer**; how it interacts with retries must be checked separately.
- `%{time_namelookup}`, `%{time_connect}`, `%{time_appconnect}`, `%{time_starttransfer}`, and `%{time_total}` are timestamps measured from the start of the transfer to the corresponding stage.
- `-o /dev/null` avoids printing the body to the terminal in Bash/POSIX; on Windows an appropriate sink can be used (e.g., `NUL`).
- `-sS` hides the progress meter while still showing errors; include `%{http_code}` in output if you want to log the HTTP code.

**Do not add curl's `time_*` fields directly.** They are **cumulative timestamps from the start**, not independent segments. For example, the difference between `time_appconnect` and `time_connect` can suggest the TLS duration of a typical connection; with connection reuse, proxies, or QUIC, interpret according to actual behavior.

### Observing Redirects

```bash
curl -sS -L \
  --max-redirs 3 \
  --connect-timeout 0.5 \
  --max-time 3 \
  -o /dev/null \
  -w 'redirects=%{num_redirects} total=%{time_total}s code=%{http_code}\n' \
  'https://api.example.test/reports/42'
```

`-L` follows redirects and `--max-redirs` caps the count. Following redirects can trigger new DNS/TLS lookups. For budget-sensitive operations, measure the tool's full journey, not just the final server's processing time.

### Be Careful with `--retry`

```bash
curl --retry 2 --max-time 3 \
  'https://api.example.test/orders/42'
```

Do not infer from this command that **the entire retry chain is guaranteed to finish within 3 seconds**. `--max-time` bounds a single transfer per curl semantics; retries add extra attempts and backoff. Curl also has `--retry-max-time` to limit the retry mechanism's time window, but its documentation does not promise **aborting an in-flight attempt the instant total retry time expires**. If you need a hard-ish end-to-end deadline across the logical chain, enforce an **outer deadline** in the application/runner and handle cancellation safely.

## 14. Coordinating Deadlines Across Client, Gateway, and Backend

An uncoordinated timeout chain can lose error visibility:

```text
Browser timeout:           2.0 s
Gateway upstream timeout:  5.0 s
Orders service timeout:   10.0 s
Database query timeout:   30.0 s
```

If the browser cancels after 2 seconds while the backend keeps running for 30 seconds, CPU/DB remain occupied. Beyond resource cost, the backend's response may no longer have a recipient.

An illustrative coordination pattern:

```text
Browser operation budget:    3.0 s
Gateway remaining at arrival: ~2.8 s
Gateway reserves margin:       0.2 s
Orders granted:               <=2.6 s
Orders checks elapsed time and grants a smaller budget to DB
DB has its own statement/query timeout and cancellation when supported
```

Limits must match topology, SLOs, and actual cancellation support. **There is no fixed rule** that every backend timeout must equal client timeout minus exactly 200 ms; margins must account for network, serialization, queuing, and timer imprecision.

### Longer Timeouts Do Not Guarantee Request Success

Raising client timeout from 3 to 30 seconds can mask:

- Connection pool exhaustion.
- Overloaded servers or long queues.
- Slow queries causing locks.
- Multiple hidden proxy retries unknown to the caller.
- Network packet loss/congestion.
- Response bodies overly large for the business need.

Before raising timeouts, inspect **latency histograms, queue length, connection pool state, and per-hop traces**. If a request is slow because the work genuinely needs several minutes, consider **`202 Accepted` + job status/polling** instead of holding a very long synchronous HTTP request.

### Cancellation Propagation Is Best Effort

Gateways can cancel downstream calls when a client disconnects; services can cancel DB queries or stop unstarted work. However, not all tasks can be stopped instantaneously. Always handle resource cleanup, commit state verification, and data consistency rather than treating timeouts as automatic rollbacks.

## 15. HTTP Error Codes and Client Timeouts: Do Not Equate Them

| Situation | Typical signal | Meaning |
|---|---|---|
| Client exhausts deadline before receiving response | Local exception/abort/error | Not guaranteed to have an HTTP status |
| Server waits too long to receive full request | `408 Request Timeout` | Server did not receive a complete request within the time it was prepared to wait |
| Gateway waits for upstream without timely response | `504 Gateway Timeout` | Gateway/proxy responds with upstream timeout error |
| Gateway receives invalid response from upstream | `502 Bad Gateway` | Not specifically defined for timeouts |
| Server temporarily unable to serve | `503 Service Unavailable` | May indicate overload/maintenance, not automatically timeout |
| Rate limit exceeded | `429 Too Many Requests` | May include `Retry-After` |
| Server returns normal response, client body read truncated | I/O/stream error or framing mismatch | Received status does not prove body completeness |
| Reverse proxy logs "499" | Non-standard log code in some proxies | Usually indicates client closed connection; **not a standard HTTP status** |

### `408 Request Timeout`

For example, the server did not receive full request headers/body in time and may return:

```http
HTTP/1.1 408 Request Timeout
Content-Length: 0
Connection: close
```

`408` relates to **the time the server waits for a request to complete**, not a default code for every "Java HTTP client timed out." A client can time out locally and **receive no HTTP response at all**.

### `504 Gateway Timeout`

The gateway calls the backend and exceeds its own wait timeout:

```http
HTTP/1.1 504 Gateway Timeout
Content-Type: application/problem+json

{
  "type": "about:blank",
  "title": "Gateway Timeout",
  "status": 504,
  "detail": "Upstream did not respond in time."
}
```

This error body illustrates `application/problem+json`. Not every `504` has a JSON body: proxies may return HTML or plain text. Clients must check the **status and `Content-Type` of the actual response**.

`504` also does not prove the backend failed to commit. If the backend finishes after the gateway stops waiting, the caller may still need to check idempotency or business state.

### Distinguishing HTTP Errors from Transport Errors

An `HTTP status` is part of a **received HTTP response**. DNS failures, TLS handshake failures, connect timeouts, socket resets, or aborts before a response usually **do not produce a reliable HTTP status to read**. When logging, preserve the root error type rather than mapping everything on the client side to `500` or `504`.

## 16. Measuring and Tracing the Budget: Observe the Right Milestones

When a request is slow, a single number like `duration=2900ms` is not enough. A trace might look like:

```text
operation=loadOrder      2_850 ms
  client.pool_wait         180 ms
  client.dns                60 ms
  client.connect_tls       170 ms
  gateway.queue            220 ms
  orders.handler         1_450 ms
    inventory.rpc         700 ms (inside handler)
    database.query        500 ms (inside handler)
  client.body_read         310 ms
  client.decode_validate  110 ms
```

**Nested spans must not be summed as independent intervals**: `inventory.rpc` and `database.query` may execute inside `orders.handler` time. Use a waterfall trace to analyze the *critical path* and sequential latency rather than adding all span durations.

Things to monitor:

- **End-to-end elapsed** from operation start to receiving a usable result.
- **Remaining budget** at key hops.
- **Attempt index**, retry count, backoff, and redirect count.
- **DNS/connect/TLS/TTFB/body download** if measurable by client/proxy.
- **Queue, worker pool, DB/query wait** on the server.
- **Status code**, exception type, timeout cause, and client-cancel info.
- **Request/response sizes** and impact of `Content-Encoding` if present.
- **p50/p95/p99 latency**, timeout rates, 408/504/503/429 rates, and cancelled requests.

### Deadline Headers Differ from Trace Headers

Headers like `traceparent` in distributed tracing **correlate trace context**; they do not inherently carry a deadline enforced by every library. A deadline or remaining timeout needs its own **propagation contract** or RPC framework support, and each hop must still enforce resource limits.

### Avoid Logging Sensitive Data

You do not need to log raw `Authorization`, cookies, query tokens, or bodies containing personal data to diagnose timeouts. Log route templates, request IDs/trace IDs, stage durations, statuses, and error names in accordance with security policy.

## 17. Caching, Large Bodies, and Content Negotiation Affect the Budget

Not every GET hits the backend:

- **Cache hits** save network and processing time.
- **Conditional GET** with `If-None-Match` can receive `304 Not Modified` with no new body; the client/cache reuses the valid stored representation.
- **Redirects** to a new file location can add DNS/TLS overhead and delay reads.
- **Content negotiation** via `Accept`/`Accept-Encoding` may select JSON/HTML or different compressed responses. `Vary` helps caches distinguish variants when needed.
- **gzip/br** can reduce transferred bytes but increase compression/decompression CPU; for small bodies, compression may not pay off.
- **Byte-range GET** returning `206 Partial Content` can help resume downloads, but requires verifying `Content-Range` and the same representation version.

A `200 OK` with a very large body can send headers in 100 ms yet take many seconds to finish downloading. If the overall operation deadline only monitors TTFB, a request can hang during body read even after the header stage succeeded.

For large files, separate the **download setup budget** from a resumable download strategy, verify length/checksum if required by the contract, and apply suitable idle timeouts and backpressure.

## 18. Designing Budgets Based on Workload Type

Do not copy a single timeout across every endpoint.

| Operation type | How to think about budget |
|---|---|
| Fast autocomplete/search | Short budget; prioritize quick response, allow cancelling stale requests |
| Fetching order details | Enough budget for essential downstream calls; use caching and suitable fallbacks |
| Payment/order creation | Clear budget, plus idempotency and outcome reconciliation on timeout |
| File upload | Total duration can be large due to network size; bound bytes, idle timeout, and progress |
| Large file download | Can use streaming/range/resume; do not force entire file into an ultra-short timeout |
| Heavy report generation | Consider asynchronous job, `202 Accepted`, status-check URL |
| SSE/long polling | Separate connection/first-event timeout, idle/heartbeat, and stream lifetime |
| Service-to-service RPC | Propagate remaining deadline, set per-hop limits and best-effort cancellation |

**Overload protection:** timeouts alone are insufficient under thousands of concurrent requests. You need concurrency limits, queue bounds, rate limiting, circuit breakers, and resource management; timeouts reduce resource hold times but cannot solve every form of congestion.

### Heuristic for Allocating a Budget

A starting approach:

1. Choose the **end point** of the operation the user needs.
2. Measure actual p50/p95/p99 latency and per-hop breakdown.
3. Choose a budget reflecting the SLO, network characteristics, and cancellation cost.
4. Set local timeouts **no greater than the remaining budget**, with appropriate margins.
5. Retry with limits, only when the endpoint is safe/designed for retries and time remains.
6. Emit metrics/traces to refine based on observations, avoiding blind timeout increases when errors occur.

## 19. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Setting connect timeout and assuming it is total timeout | Request can still wait long on server/body | Add an overall deadline |
| Setting 3 seconds per attempt across 3 attempts | Total time exceeds 3 seconds multiple times over | Use a single shared start/deadline |
| Timing out after headers while ignoring body | Partial JSON/file, UI still stuck waiting | Measure through full body receipt and processing |
| Treating timeout as rollback | Server side effects may already have committed | Idempotency, state reconciliation |
| Immediately retrying POST after timeout | Duplicate payments/orders created | Retry only under a protected contract |
| Each hop grants a fresh 5 seconds | End-to-end operation drags out | Propagate remaining budget |
| Having only an idle timeout | Stream can drag indefinitely | Add a deadline when the operation has an end point |
| Using UTC clock for elapsed without handling jumps | Budget miscalculated on clock adjustments | Internal monotonic clock |
| Summing all span durations | Double-counts nested intervals | Use timeline/waterfall/critical path |
| Assuming `504` means backend did not process | Side effects may already have occurred | Check tracing and idempotency |
| Assuming `408` covers all client timeout errors | Misdiagnoses the failing layer | Separate local exceptions from HTTP statuses |
| Reading `200` and treating request as complete | Body may not be downloaded/parsed yet | Measure to the true completion point |
| Using `Retry-After` as reason to wait past deadline | Misses caller SLO | Return error/schedule a new operation if needed |
| Ignoring redirects in the budget | Unexpected extra DNS/TLS overhead | Cap redirects and share one deadline |

## 20. Self-Check Exercises

**Question 1.** A client sets `connect timeout=500ms`. If TCP connects in 100 ms but the server waits 10 seconds on the DB, will the connect timeout stop the request?

**Answer:** No. Connect timeout bounds connection establishment, not the entire request lifecycle. You need a request/operation deadline and appropriate limits.

**Question 2.** An operation has a 3-second budget. The first attempt used 2.6 seconds, backoff needs 300 ms, leaving 100 ms before the deadline. Should a second attempt be started with a 3-second timeout?

**Answer:** No. A new attempt must not be given a fresh 3 seconds. Account for remaining budget, backoff, and margin; usually stop because insufficient time remains for useful completion.

**Question 3.** Why does 400 ms server latency not mean 400 ms client latency?

**Answer:** The client may also wait on connection pool, DNS, TCP/TLS, upload, gateway queue, network, download, and parsing. Server metrics may also omit several layers.

**Question 4.** A client receives `504 Gateway Timeout`. Can it conclude the Orders service has not created the order?

**Answer:** No. The gateway only knows upstream did not respond in time; the backend may still execute or have already committed. Idempotency/status lookup is needed.

**Question 5.** After a timeout on `POST /payments`, is retrying with the same body safe?

**Answer:** Not automatically. Only retry under a contract with idempotency or a clear way to verify outcome, avoiding duplicate payments.

**Question 6.** Does Java's `HttpClient.connectTimeout` automatically bound response body read time on a reused connection?

**Answer:** No. It applies to establishing new connections; request-level and body-reading deadlines/timeouts are required.

**Question 7.** A `200 OK` response arrives in 100 ms, but the body takes 8 seconds to download. Has a UI needing complete JSON within 3 seconds met its budget?

**Answer:** Not yet. Receiving headers early does not mean having the full body to parse and display.

**Question 8.** In `curl -w`, should `time_namelookup + time_connect + time_appconnect + time_starttransfer + time_total` be summed as total latency?

**Answer:** No. Most of those metrics are cumulative timestamps from transfer start; summing them counts intervals multiple times. `time_total` is the total measured by curl.

**Question 9.** Why doesn't `X-Request-Timeout-Ms: 1700` take effect automatically in every HTTP server?

**Answer:** It is a custom header, not a universal HTTP deadline mechanism. Both sides must agree on propagation and enforcement, and untrusted values must be bounded.

**Question 10.** How does `408` differ from `504`?

**Answer:** `408 Request Timeout` typically means the server did not receive a complete request in time; `504 Gateway Timeout` means a gateway/proxy did not receive a timely response from upstream.

**Question 11.** What is wrong with using `System.currentTimeMillis()` to measure a 3-second elapsed duration?

**Answer:** The wall clock can be adjusted. `System.nanoTime()` is more appropriate for measuring elapsed intervals within a single process.

**Question 12.** Why can simultaneous retries make a slow service even slower?

**Answer:** Retries add request load to an already overloaded system, causing a retry storm. Bounded attempts, deadlines, backoff with jitter, and load protection are needed.

**Question 13.** When using `AbortSignal.timeout(3000)` with `fetch`, does cancelling guarantee the server stops the DB query and rolls back?

**Answer:** No. Abort primarily controls client-side work and may signal cancellation; whether the server/downstream stops or rolls back depends on capability and commit state.

**Question 14.** An API quickly returns `304 Not Modified`. Should the client wait to read a new JSON body?

**Answer:** No. `304` carries no body; the client/cache uses the stored representation according to HTTP caching rules.

## Key Takeaways

- **An entire request's time budget** spans from the start of a logical operation until a **truly usable result** is obtained, not just until connect or response headers arrive.
- **Per-stage timeouts** (pool, DNS, connect, TLS, write, read, idle) are local limits; a **deadline** keeps one shared cutoff across hops, redirects, retries, and backoff.
- Before each step, compute `remaining = totalBudget - elapsed` using an in-process **monotonic clock**; never reset the full budget per attempt or hop.
- **Timeout or cancellation does not prove the server has not committed.** Especially for order-creating/payment POSTs, idempotency or reconciliation workflows are required.
- **`408`, `504`, and client timeout exceptions are distinct signals.** An HTTP status only exists when an HTTP response is actually received.
- Use **end-to-end** tracing and metrics, read intervals **without double-counting nested spans**, cap retries, and protect services from overload.

### References

- [RFC 9110 — HTTP Semantics: 408, 503, 504, redirects, Retry-After, and idempotence](https://www.rfc-editor.org/rfc/rfc9110.html)
- [RFC 9111 — HTTP Caching and conditional requests](https://www.rfc-editor.org/rfc/rfc9111.html)
- [RFC 9112 — HTTP/1.1: message framing](https://www.rfc-editor.org/rfc/rfc9112.html)
- [RFC 6585 — Additional HTTP Status Codes (429 Too Many Requests)](https://www.rfc-editor.org/rfc/rfc6585.html)
- [Java SE 17 — HttpClient](https://docs.oracle.com/en/java/javase/17/docs/api/java.net.http/java/net/http/HttpClient.html)
- [Java SE 17 — HttpRequest.Builder.timeout](https://docs.oracle.com/en/java/javase/17/docs/api/java.net.http/java/net/http/HttpRequest.Builder.html#timeout(java.time.Duration))
- [Java SE 17 — HttpTimeoutException](https://docs.oracle.com/en/java/javase/17/docs/api/java.net.http/java/net/http/HttpTimeoutException.html)
- [MDN — AbortSignal.timeout()](https://developer.mozilla.org/en-US/docs/Web/API/AbortSignal/timeout_static)
- [curl — connection timeout and maximum time](https://curl.se/docs/manpage.html)
- [OpenTelemetry — Distributed tracing concepts](https://opentelemetry.io/docs/concepts/signals/traces/)
