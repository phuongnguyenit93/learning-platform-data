# Connect, Read, Write, Call Timeouts, and Call Cancellation

## 1. Real-World Scenario and Objectives

An Ordering application uses **OkHttp** to call an Inventory API over HTTPS. During a call, very different symptoms can occur:

- The TCP connection fails to establish because the network or target host is unreachable.
- The connection succeeds, yet the server fails to send a response in time.
- The server reads the request body very slowly, stalling the client's upload.
- The server dribbles small chunks steadily; every single read succeeds, yet **the overall call exceeds the business budget**.
- The user closes the screen or the overall request expires, so the application wants to **cancel the in-flight request**.

Setting a single `timeout = 5 seconds` cannot address all of these cases accurately. OkHttp separates **connect timeout**, **read timeout**, **write timeout**, **call timeout**, and the **`Call.cancel()`** API. Each mechanism governs a different segment of the HTTP lifecycle.

In the **OkHttp** chapter of module **`INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT`**, we learn how to design reliable HTTP clients for service integration—from URIs, headers, methods, and responses to authentication, timeouts, retries, connections, observability, and testing network failures. This lesson focuses directly on **configuring timeouts and cancelling a `Call`**, tying them to business correctness.

After this lesson, you will be able to:

1. Distinguish OkHttp's four timeouts by **scope, enforcement point, and limitations**.
2. Create a reusable `OkHttpClient`, set appropriate timeouts, and run `Call.execute()` or `Call.enqueue()`.
3. Read **status/headers/body** and close `Response` properly under lifecycle rules, including error paths.
4. Cancel a `Call` in a controlled manner, distinguishing explicit cancellation from timeouts or network failures.
5. Identify retry/duplicate-submission risks when a request reaches the server yet the response is lost.
6. Design a test matrix covering connect stalls, read stalls, write stalls, call deadlines, and cancellation.

> **Version note:** Java examples use common APIs across **OkHttp 4.x/5.x** such as `OkHttpClient.Builder`, `Request`, `Call`, `Callback`, and `Response`. Artifact names, Kotlin dependencies, and certain extension APIs may differ by version. Check the exact documentation and dependency configuration pinned by your project before building. This lesson does not assume a specific pre-installed OkHttp version.

## 2. Placing Timeouts in the Call Lifecycle

```mermaid
flowchart LR
    A["App creates Call"] --> B["DNS, proxy, and acquire connection"]
    B --> C["TCP connect and TLS if needed"]
    C --> D["Send headers/body"]
    D --> E["Wait for response headers"]
    E --> F["Read response body"]
    F --> G["Close Response"]
    H["callTimeout: whole-call budget"] -.-> B
    H -.-> F
    I["connectTimeout"] -.-> C
    J["writeTimeout"] -.-> D
    K["readTimeout"] -.-> E
    K -.-> F
```

This diagram illustrates the general flow when the client must open a fresh connection. With a reused connection, several steps may be skipped. With proxies, TLS, HTTP/2 multiplexing, or redirects, actual execution can be more intricate.

| Mechanism | What It Measures / Bounds | What It Is Not |
| --- | --- | --- |
| **`connectTimeout`** | Time to connect the **TCP socket** for one connection attempt | A deadline covering all DNS, TLS, request, and response phases |
| **`readTimeout`** | Wait interval for **each I/O read operation** from the socket source | An absolute ceiling for total download duration |
| **`writeTimeout`** | Wait interval for **each I/O write operation** to the sink/socket | An absolute ceiling for total upload duration |
| **`callTimeout`** | **Time budget for the entire `Call`**, from execution until response body handling finishes per lifecycle | Just another read timeout or a guarantee of server-side rollback |
| **`Call.cancel()`** | Requests OkHttp to **stop/abort the Call's I/O** where possible | Proof the server never processed the request or rolled back the transaction |

Key takeaway: **connect/read/write timeouts generally bound the wait of individual operations**, whereas **call timeout bounds the total duration** of the call, including consecutive phases and any OkHttp-managed retries/redirects within that call.

## 3. `connectTimeout`: Waiting for TCP Connect

Suppose the application calls `https://inventory.example.com`. Without an eligible pooled connection, the transport must connect to an appropriate address and port. If network conditions prevent the TCP handshake from completing within the limit, **connect timeout** fails that connection attempt.

```java
import okhttp3.OkHttpClient;
import java.util.concurrent.TimeUnit;

OkHttpClient client = new OkHttpClient.Builder()
        .connectTimeout(2, TimeUnit.SECONDS)
        .build();
```

**Do not confuse `connectTimeout` with other phases:**

- **DNS lookup:** hostname resolution takes its own time. `connectTimeout` is not a blanket deadline covering DNS plus connection setup.
- **TLS handshake:** runs after the TCP socket connects; I/O timeouts and `callTimeout` may apply depending on version/transport. Do not assume raising connect timeout fixes slow TLS handshakes.
- **Connection reuse:** if the pool already holds a matching connection, the request may **skip TCP connect altogether**, meaning connect timeout is not active on every request.
- **Multiple addresses/proxies/routes:** the client may try multiple addresses or routes; one attempt timing out does not prove the entire `Call` exceeded its deadline.

An immediate connection refusal (*connection refused*) can fail much faster than connect timeout. A timeout does not mean the client always waits the full configured duration before failing.

### 3.1. Diagnostic Example

If the client reports a connect failure after roughly two seconds yet the server has no access log entry, inspect DNS, firewalls, target ports, forward proxies, and network routing. If a gateway **already returned HTTP `504`**, that is an **HTTP response** from an intermediary, not an OkHttp connect timeout.

## 4. `readTimeout`: Waiting for Data While Reading

**Read timeout** bounds an individual read operation waiting for bytes from the connection. It commonly triggers when the server delays sending response headers or sends headers and then stalls mid-body.

```java
OkHttpClient client = new OkHttpClient.Builder()
        .readTimeout(3, TimeUnit.SECONDS)
        .build();
```

A common misconception: **a 3-second read timeout does not mean downloading the entire file must finish in 3 seconds**.

Suppose the server sends 1 KiB per second:

```text
Second 1:  receive 1 KiB
Second 2:  receive 1 KiB
Second 3:  receive 1 KiB
...
Second 60: receive 1 KiB
```

As long as each read receives bytes within the read timeout window, the download can drag on for a minute or longer. **`callTimeout`** is the tool to cap total call duration when the contract demands it.

### 4.1. Key Reminders When Streaming

- `ResponseBody` may be read after `execute()` returns `Response` or after `onResponse()` receives the response.
- Any body-reading call waiting for data is subject to `readTimeout`.
- When the app receives status `200` yet hits a timeout reading the body, **the content is incomplete**. Never mark the download or business operation successful.
- When the body is not needed, close `Response`/`ResponseBody` properly to free resources.

## 5. `writeTimeout`: Waiting to Write the Request Body

**Write timeout** bounds transport write operations. It matters when sending very large JSON payloads, uploading files, or streaming to a server/proxy that drains bytes too slowly.

```java
OkHttpClient client = new OkHttpClient.Builder()
        .writeTimeout(4, TimeUnit.SECONDS)
        .build();
```

For example, a large `POST` passing through a congested proxy can fill the socket send buffer, blocking a write until the network/peer consumes data. If blocked past the threshold, write timeout fails the request.

**Write timeout is not total upload time.** A series of writes, each finishing within the threshold, can collectively take longer than write timeout. For large uploads, set `callTimeout` to the operation's overall budget and enforce size, rate, and cancellation controls at the application layer.

### 5.1. Write Timeouts Are Hard to Trigger with a Simply Sleeping Server

A test server that merely **sleeps before sending its response** usually triggers a **read timeout**, not a write timeout. To meaningfully test write timeout, the peer/proxy must **stop consuming the request body** (or consume it very slowly) while the client writes enough data to block. Bound test resources; never upload unbounded bodies.

Under HTTP/2, flow control, multiplexing, and OkHttp's timeout implementation can differ from plain blocking socket I/O; test against your actual protocol and library version.

## 6. `callTimeout`: Overall Deadline for One Call

`callTimeout` caps the **entire duration of a call**: DNS, connect, TLS, sending the request, server processing, receiving headers, and reading the body. It also spans any **redirects or retries performed within the same `Call`** by OkHttp.

```java
OkHttpClient client = new OkHttpClient.Builder()
        .connectTimeout(2, TimeUnit.SECONDS)
        .readTimeout(3, TimeUnit.SECONDS)
        .writeTimeout(4, TimeUnit.SECONDS)
        .callTimeout(8, TimeUnit.SECONDS)
        .build();
```

In this configuration:

- If TCP connect stalls, the 2-second connect timeout can trigger first.
- Once connected, if a single read stalls, the 3-second read timeout can trigger.
- If reads trickle steadily yet total transfer drags on, the 8-second call timeout can trigger.
- On redirects or internal recovery, OkHttp **does not grant a fresh 8-second budget** for the same `Call`.

### 6.1. callTimeout Is Not Equal to a Transaction Timeout

An HTTP call is often one step in a broader business workflow. Placing an order might call inventory, pricing, payment, and persistence. `callTimeout` covers only **one `Call`**, not the **entire workflow** or multiple new `Call`s created by application retry loops.

Example:

```text
Business budget:               10 seconds
Check inventory (Call A):       3 seconds
Fetch pricing (Call B):         2 seconds
Create order (Call C):          4 seconds
Reserve headroom:               1 second
```

These illustrative numbers represent **design-level budgets**, excluding non-HTTP overhead. When allocating timeouts, include executor queueing, scheduling, business logic, and retry attempts. Never give each `Call` a 10-second timeout and expect a sequential chain of three calls to finish in 10 seconds.

### 6.2. Zero Values

In OkHttp's builder API, passing `0` for these timeouts means **no timeout limit** for that mechanism. Never use `0` thinking it means "time out immediately." Disabling timeouts is safe only when a stronger lifecycle/deadline mechanism governs the call, such as a managed long-lived event stream with explicit cancellation.

## 7. Comparing Scenarios That All Look "Slow"

| Real-World Scenario | Directly Involved Timer | Expected Observation |
| --- | --- | --- |
| TCP connect never completes to target IP | `connectTimeout` | Transport exception, usually without HTTP status |
| Server sends no bytes while client reads | `readTimeout` | Read I/O error; headers may have arrived earlier |
| Upload stalls because peer stops reading | `writeTimeout` | Write I/O error; server may have received part of body |
| Trickle stream takes too long overall | `callTimeout` | Entire `Call` bounded even though individual reads do not time out |
| User clicks "Cancel" | `Call.cancel()` | Cancellation requested on Call; no guarantee server aborted work |
| Server returns `503 Service Unavailable` | **HTTP status**, not a timeout | `Response` returned; inspect headers/error body, evaluate retry policy |
| Gateway returns `504 Gateway Timeout` | Timeout at gateway/upstream | Client receives **HTTP `504`**, not necessarily a local timeout exception |

Never diagnose failures purely by **elapsed seconds**. Logs and metrics should show whether an HTTP response arrived, which phase stalled, and who enforced the deadline.

## 8. Building a Reusable OkHttpClient

OkHttpClient manages the **connection pool**, **dispatcher**, TLS, proxies, and HTTP policies. Rather than creating a client per request, maintain one client **scoped to the application or adapter lifecycle** with consistent settings.

Java example:

```java
import okhttp3.OkHttpClient;
import java.util.concurrent.TimeUnit;

public final class HttpTransport {
    private HttpTransport() {}

    public static final OkHttpClient CLIENT = new OkHttpClient.Builder()
            .connectTimeout(2, TimeUnit.SECONDS)
            .readTimeout(3, TimeUnit.SECONDS)
            .writeTimeout(4, TimeUnit.SECONDS)
            .callTimeout(8, TimeUnit.SECONDS)
            .followRedirects(false)
            .build();
}
```

`followRedirects(false)` is set here so status codes and `Location` are **clearly visible** during testing; disabling redirects is not mandatory for every system. When redirects are enabled, review policies on forwarding credentials to new targets and redirect impact on total call duration.

Architectural notes:

- `OkHttpClient` can be safely shared across multiple threads under normal usage.
- `Request` describes an HTTP request; each `client.newCall(request)` produces **a fresh `Call`**.
- `Call` is **single-use**: never call `execute()` or `enqueue()` twice on the same `Call`.
- To customize timeouts for a specific endpoint group, use `client.newBuilder().readTimeout(...).build()` to derive a variant reusing appropriate shared components. Do not assume every property on a derived client is completely isolated.
- In Spring, if OkHttp backs a specific integration/adapter, evaluate timeout settings at the actual transport layer; **`RestClient`/`WebClient` does not automatically turn every HTTP stack into OkHttp**.

## 9. Hands-On Java: Synchronous `execute()`, Reading Status, and Closing Response

The example below sends a GET request and reads status, headers, and body. The URI is **illustrative**, not a guaranteed live endpoint.

```java
import okhttp3.OkHttpClient;
import okhttp3.Request;
import okhttp3.Response;
import okhttp3.ResponseBody;
import java.io.IOException;

public final class InventorySync {
    private final OkHttpClient client;

    public InventorySync(OkHttpClient client) {
        this.client = client;
    }

    public String getStock(String sku) throws IOException {
        // Fixed example to focus on timeouts and response handling.
        Request request = new Request.Builder()
                .url("https://inventory.example.com/v1/stocks/SKU-42")
                .header("Accept", "application/json")
                .header("X-Client-Name", "order-service")
                .get()
                .build();

        try (Response response = client.newCall(request).execute()) {
            int status = response.code();
            String requestId = response.header("X-Request-ID");

            if (status == 204) {
                return ""; // Example contract allows empty content.
            }
            if (status != 200) {
                throw new IOException(
                        "Inventory API HTTP " + status
                        + ", requestId=" + requestId);
            }

            ResponseBody body = response.body();
            if (body == null) {
                throw new IOException("Missing response body");
            }
            return body.string();
        }
    }
}
```

In this example, `sku` is a method parameter while the URI is fixed to focus on transport behavior; production code must **encode `sku` as a path segment per the URI contract**, never concatenate raw untrusted input. `body.string()` reads the **entire body into memory** once: suitable for small JSON, unsuitable for large files or untrusted servers without size caps.

**Mandatory rule:** `try (Response response = ...)` guarantees the response closes even when status is not `200` or the parser throws an error. Failing to close responses/bodies leaves connections or buffers tied up, draining the pool and causing cascading timeouts.

### 9.1. Error Status Codes Do Not Automatically Become IOException

`OkHttpClient.newCall(request).execute()` can return a `Response` carrying `404`, `429`, `500`, or `503`. OkHttp does not treat **every HTTP error status** as an I/O exception. In the example, **the application itself** checks `response.code()` and throws `IOException` on unexpected statuses.

Therefore distinguish:

- **HTTP error:** A `Response` exists with status, and possibly `Retry-After` or an error body.
- **Transport/I/O error:** No complete response arrived, or reading the body failed; inspect root cause without assigning a fake status.
- **Business/contract error:** Status may be `200` while JSON fails schema validation or stock counts are invalid.

## 10. Hands-On Java: Asynchronous `enqueue()` and Callback

`Call.enqueue(callback)` executes the call asynchronously; the callback has two branches:

- `onResponse(Call, Response)`: an HTTP response arrived; **4xx/5xx statuses still enter this branch**.
- `onFailure(Call, IOException)`: an I/O error or cancellation occurred before the callback could receive a complete response.

Example bridging the callback to a `CompletableFuture<String>` for caller composition:

```java
import okhttp3.Call;
import okhttp3.Callback;
import okhttp3.OkHttpClient;
import okhttp3.Request;
import okhttp3.Response;
import okhttp3.ResponseBody;
import java.io.IOException;
import java.util.concurrent.CompletableFuture;

public final class InventoryAsync {
    private final OkHttpClient client;

    public InventoryAsync(OkHttpClient client) {
        this.client = client;
    }

    public CompletableFuture<String> getStock() {
        Request request = new Request.Builder()
                .url("https://inventory.example.com/v1/stocks/SKU-42")
                .header("Accept", "application/json")
                .get()
                .build();

        CompletableFuture<String> result = new CompletableFuture<>();
        Call call = client.newCall(request);

        call.enqueue(new Callback() {
            @Override
            public void onFailure(Call failedCall, IOException error) {
                result.completeExceptionally(error);
            }

            @Override
            public void onResponse(Call completedCall, Response response) {
                try (Response safeResponse = response) {
                    int status = safeResponse.code();
                    if (status != 200) {
                        result.completeExceptionally(
                                new IOException("Inventory HTTP " + status));
                        return;
                    }
                    ResponseBody body = safeResponse.body();
                    if (body == null) {
                        result.completeExceptionally(
                                new IOException("Missing response body"));
                        return;
                    }
                    result.complete(body.string());
                } catch (IOException error) {
                    result.completeExceptionally(error);
                }
            }
        });

        // Cancelling the future does not automatically cancel the Call without this link.
        result.whenComplete((value, error) -> {
            if (result.isCancelled()) {
                call.cancel();
            }
        });
        return result;
    }
}
```

This is an **illustrative adapter**: `CompletableFuture` is not natively coupled to `Call`. The `whenComplete` hook intentionally bridges future cancellation to `Call.cancel()`. When `result.cancel(true)` runs, cancellation tries to abort network I/O; a subsequent `onFailure` may not alter the future's state since it is already cancelled.

When production code needs response metadata, return a **structured result containing status, headers, body, or structured error** instead of a bare `String`. If `body.string()` throws `IOException` mid-transfer, propagate the exception to the caller; never swallow it and return partial text.

**Never run heavy CPU work or long blocking operations inside callbacks.** For large JSON payloads, enforce size bounds and offload CPU parsing to a managed executor, because OkHttp's dispatcher has finite resources and callbacks must finish promptly. Never call `execute()` inside `onResponse` without strict thread-blocking controls.

## 11. `Call.cancel()`: What Does Proactive Cancellation Mean?

OkHttp provides:

```java
Call call = client.newCall(request);

// Can be called from another thread when the caller no longer wants the result.
call.cancel();

boolean canceled = call.isCanceled();
boolean executed = call.isExecuted();
```

**Meaning:**

- `cancel()` requests aborting the `Call`. If queued or in-flight, OkHttp attempts to stop execution, such as failing/closing the underlying I/O stream.
- `isCanceled()` reflects the Call's cancellation state, **not confirmation that the server halted processing**.
- `isExecuted()` reports that the Call was marked as executed, **not that it succeeded or finished reading the response body**.
- A `Call` must never be reused after running or cancelling. If the contract permits a new attempt, call `client.newCall(request)` to create a new `Call`; for special request bodies, also ensure replayability.

### 11.1. Cancelling When the User Leaves a Page

Suppose a product search screen fires request A. The user changes the query before A finishes and fires request B. A's result is obsolete; calling `callA.cancel()` saves work and prevents late callbacks from overwriting fresh data.

The application must still track a **query/generation ID** or check screen lifecycle before updating UI, because cancellation can race with an arriving callback. Never rely solely on `isCanceled()` to assume no callback will ever execute.

### 11.2. Cancelling When a Service Deadline Expires

A large HTTP call may be cancelled because the **overall business deadline** expired, even before read timeout triggers. When that happens:

1. Record the cause in application context (e.g., `USER_CANCEL` or `DEADLINE_EXCEEDED`).
2. Invoke `Call.cancel()` on unneeded requests.
3. Wait for or handle callback cleanup per lifecycle rules; ensure any received response/body is closed.
4. Never mark write operations as rolled back; for side-effecting requests, transition to status-check or idempotency reconciliation.

### 11.3. Canceled, Timed Out, and Failed Are Not Identical

OkHttp can report `IOException` across many failure modes, and timeouts may trigger internal transport cancellation. **Do not rely solely on exception message strings** like `"Canceled"` to classify business causes. If the application explicitly invoked `cancel()`, record that reason in application-managed state alongside the I/O exception class, Call state, and attempt number.

## 12. Do Timeouts or Cancellation Guarantee the Server Did Not Process a POST?

**No.** This is the single most critical rule when integrating side-effecting systems.

```mermaid
sequenceDiagram
    participant Client as OkHttp client
    participant Server as Payment API
    Client->>Server: POST /v1/payments
    Server->>Server: Transaction committed successfully
    Note over Client,Server: Network drops before response reaches client
    Client--xServer: callTimeout / cancel / I/O error
    Note over Client: Uncertain whether transaction was recorded
```

If the client times out after the server already committed, blindly creating a new `Call` and resending `POST` can cause **duplicate payments**. Cancellation is not a rollback protocol and provides no atomic transaction guarantee between client and server.

Reliable designs should:

- Use an **idempotency key** if the payment API **documents and enforces** it.
- Keep the **same key** when retrying the **same logical operation**; distinct operations must use distinct keys.
- Provide a **status-lookup API**, webhook, or reconciliation workflow when initial outcomes are uncertain.
- Retry only under policies factoring in method, transmission state, API contract, total budget, and attempt caps.
- Coordinate retries across OkHttp, proxies, gateways, and service meshes to prevent multi-layer retry amplification.

**Do not equate `retryOnConnectionFailure(true)` with a guarantee that every request is safe to replay.** Depending on failure type, library version, and request body, OkHttp applies limited automatic recovery; the application still owns knowing whether an endpoint has side effects and governing its own retries.

## 13. Timeouts and Retries: Additive or Sharing One Budget?

Suppose `callTimeout(8s)` is configured and the server redirects through two URLs before serving data. When redirects run inside the **same `Call`**, consecutive hops share that **single eight-second budget** per call-timeout semantics.

Conversely:

```java
// Each newCall creates a brand-new Call.
Call first = client.newCall(request);
Call second = client.newCall(request);
```

If application code executes `first`, fails, and executes `second`, **each Call gets its own timeout**. Nothing in `callTimeout` automatically enforces a shared deadline across both. With three attempts of up to eight seconds each, total elapsed time can easily exceed eight seconds—plus backoff and queueing.

**Design approach:** maintain an operation-level deadline, compute remaining budget before each attempt, and skip new attempts when insufficient budget remains. Individual Call timeouts can be capped to remaining budget or set per endpoint profile. Test both slow-responding servers and gateway-level retries.

### 13.1. Retry-After Is a Response Header, Not an OkHttp Timeout

When receiving `429 Too Many Requests` or `503 Service Unavailable`, the server **may** include `Retry-After` as seconds or an HTTP-date. Never immediately retry a side-effecting `POST` solely because this header is present. Honor idempotency contracts, attempt caps, and overall deadlines.

## 14. Configuring Different Timeouts per API

A single service might call both a fast internal API and a slow reporting API. Do not force every endpoint into an identical timeout budget when SLAs differ.

| Call Profile | Configuration Considerations | Notes |
| --- | --- | --- |
| Fast inventory GET | Short connect, reasonable read, SLA-aligned call deadline | Safe bounded retries when idempotent |
| Large report GET | Read timeout sized for byte gaps; call timeout sized for full transfer | Requires streaming and byte caps |
| Transactional POST | Strict deadline, idempotency/reconciliation | Timeout does not prove server skipped commit |
| File upload | Reasonable write timeout; call timeout scaled to size/network | Uploads may require resumable protocols per API |
| SSE / long-lived stream | Distinguish idle/read limits from stream lifecycle | Never disable timeouts blindly; enforce heartbeats/cancel/monitoring |

To apply endpoint-specific policies, derive child clients from a shared base client:

```java
OkHttpClient reportClient = baseClient.newBuilder()
        .readTimeout(15, TimeUnit.SECONDS)
        .callTimeout(60, TimeUnit.SECONDS)
        .build();
```

`baseClient` is an existing client. `newBuilder()` copies and adjusts policies while sharing underlying transport components like the pool and dispatcher with the original client. This is not a way to **modify an already-started `Call`**. Values shown are illustrative; pick real values from SLAs, payload types, upstream constraints, and load tests.

OkHttp also exposes `Call.timeout()` to inspect or adjust a specific Call's timeout. Any per-Call adjustment must happen **before execution starts** and be verified for your exact API/version; separate derived clients per endpoint group are generally easier to operate.

## 15. ResponseBody and Resource Cleanup on Timeout/Cancel

`Response` is a closeable resource. Closing is especially critical when:

- Only reading headers/status without consuming the body.
- Receiving an error status without parsing its error body.
- Streaming a large body and aborting mid-transfer.
- Cancelling a Call after response headers have arrived.
- A parser throws an exception before finishing the stream.

For `execute()`, use **try-with-resources**. For `enqueue()`, close `Response` in the callback, including error-status branches.

**Never read `ResponseBody.string()` twice**: the body is single-use. For files/streams, use `ResponseBody.byteStream()` or an appropriate sink, enforce byte bounds, and close streams/responses properly. Never hold a response open across multiple business requests trying to "pin a connection"; that starves the connection pool.

### 15.1. Errors After Headers Arrive

With `enqueue()`, `onResponse` can fire as soon as headers arrive, **before the callback reads the full body**. If read timeout or call timeout fires **while reading the body inside `onResponse`**, the exception may occur at `body.string()` or stream read. Do not assume `onFailure` will be called afterward for that same error. That is why the async example **catches `IOException` directly inside `onResponse`** and completes the future exceptionally.

An HTTP `200` response whose body truncates mid-stream is still a **failure for any task requiring a complete body**, even though the status was recorded.

## 16. Connection Pooling, Dispatcher, and Queue Wait Timeouts

OkHttp reuses eligible connections and schedules async calls via **Dispatcher**. In applications issuing many concurrent requests, distinguish:

- **Waiting for Dispatcher slot:** async requests may sit in the queue because running Calls hit the limit.
- **Establishing connection:** subject to connect timeout.
- **Sending or receiving bytes:** subject to write/read timeouts.
- **Exceeding total Call budget:** governed by call timeout and request lifecycle.

```mermaid
flowchart TD
    A["Multiple Call.enqueue()"] --> B["Dispatcher"]
    B --> C["Queued calls"]
    B --> D["Running calls"]
    D --> E["Connection pool / transport"]
    E --> F["Upstream API"]
```

Common Dispatcher configuration:

```java
OkHttpClient client = new OkHttpClient.Builder()
        .build();

client.dispatcher().setMaxRequests(64);
client.dispatcher().setMaxRequestsPerHost(8);
```

These two values **illustrate configuration**: production policy depends on quotas, HTTP/2 characteristics, load, and server capacity. Dispatcher limits govern concurrently running async calls, **not requests/second rate limits**. For synchronous `execute()`, Dispatcher does not enforce concurrency caps the same way `enqueue()` does; add separate controls if spawning many threads calling synchronously.

**Do not assume queueing wait, DNS, connect, TLS, and body transfer always have completely independent timers.** Measure end-to-end time from enqueue to callback, set an overall `callTimeout` appropriately, and verify behavior on your exact OkHttp/Dispatcher version.

## 17. Proxies, Gateways, HTTP/2, and TLS Can Shift Where Errors Occur

A real network path may look like:

```text
Order app / OkHttp
  -> HTTP forward proxy (CONNECT if needed)
  -> API gateway / load balancer
  -> service mesh
  -> Inventory service
```

Each hop may enforce its own timeouts:

- **Forward proxy** unreachable to target: client may see proxy/CONNECT failures rather than a direct service connect timeout.
- **Gateway** has a shorter upstream timeout than client call timeout: client may receive **HTTP `504`** with an error body before the client's timer fires.
- **Load balancer** closes idle connections: a post-idle request may hit a reset and rely on appropriate recovery policy.
- **Service mesh** may auto-retry: backend attempt counts can exceed application-created `Call` counts.
- **HTTP/2** shares one TCP connection across streams with flow control; read/write stalls do not always map 1:1 to dedicated per-request sockets.
- **TLS handshake** and certificate checks are security controls: never disable hostname verification or trust managers to "fix timeouts."

For diagnosis, correlate **local exceptions**, **HTTP status if present**, **hop traces**, and **per-phase timings**. Never treat a gateway `504` as an OkHttp `SocketTimeoutException`, or blame `401` on connect issues.

## 18. EventListener: Observing Phases of the Call Lifecycle

OkHttp provides **`EventListener`** to observe call lifecycle events—such as call start/end, DNS resolution, connect, TLS, request/response headers/body, and failures.

```mermaid
flowchart LR
    A["callStart"] --> B["dnsStart / dnsEnd"]
    B --> C["connectStart / connectEnd"]
    C --> D["requestHeaders / requestBody"]
    D --> E["responseHeaders / responseBody"]
    E --> F["callEnd or callFailed"]
```

Not every Call emits every event. Reused connections skip fresh DNS/connect phases; failures before connect emit no response events. Events may fire across threads or repeat across redirect/retry attempts.

**Operational recommendations:**

1. Measure connect, request-body, response-body, and total Call latencies where applicable.
2. Record HTTP status from the response layer; **never invent an HTTP status when only an `IOException` occurred**.
3. Attach safe correlation/trace IDs to requests; avoid using URIs containing user data as metric labels.
4. Never log raw `Authorization`, `Cookie`, payment bodies, or sensitive data.
5. Track queued/running counts, retry counts, and cancellations; distinguish **user cancellation** from **deadline expiration** in application state.

`EventListener` is an observation hook, not a place to inject retries or mutate request bodies via side effects.

## 19. Controlled Testing for Every Timeout

To prove settings actually work, use a controllable **HTTP test server** such as MockWebServer (if supported by your project's version/dependencies) or a test server capable of **delaying, throttling, holding connections, dropping sockets, and counting requests**.

Do not rely solely on live Internet endpoints: public latency fluctuates, and write stalls or "server committed then dropped response" scenarios are hard to reproduce reliably. Local tests should be deterministic and bounded with safe timeouts.

| Scenario | How to Simulate | Expectation |
| --- | --- | --- |
| **Normal GET** | `200` + small JSON | `execute`/`enqueue` succeeds; status, headers, body read and closed |
| **Connection refused** | Localhost port with no listening server | Fails fast; do not claim this is a timeout |
| **Connect hang** | Controlled network/harness delays TCP handshake | Connect timeout triggers; no HTTP status |
| **Slow DNS** | Controlled DNS test double or resolver | Do not treat `connectTimeout` as full DNS budget; `callTimeout` caps Call |
| **Read timeout before headers** | Server accepts request then stays silent | Read timeout failure within configured bounds |
| **Read timeout mid-body** | Server sends headers + partial body then stalls | Body read fails; never mark download successful |
| **Slow drip** | Server sends bytes steadily faster than read timeout | Read timeout may not fire; `callTimeout` caps total duration |
| **Write timeout** | Peer stops reading body while client uploads large payload | Write blocks and times out per configuration |
| **Multi-phase call timeout** | DNS/connect/response each slow but individually under phase timeouts | Overall Call still capped |
| **Multiple redirects** | Test server serves a redirect chain | Single Call does not reset its budget on each redirect |
| **HTTP `429`/`503`** | Server returns status and `Retry-After` | Response delivered; not treated as default IOException |
| **Gateway `504`** | Proxy returns `504` before client deadline | Receives gateway HTTP status, not local timeout |
| **Cancel before sending** | Cancel Call prior to `execute/enqueue` | Call cancelled; same Call never re-executed |
| **Cancel while reading body** | Slow response followed by `cancel()` | Read aborts/fails or Call finishes per implementation; response closed |
| **POST committed, response lost** | Server records transaction then drops socket | No duplicate created; idempotency/status lookup used |
| **Unclosed body** | Omit `Response` close in failure test branch | Detects connection leak/exhaustion; fixed with try-with-resources |
| **Many concurrent Calls** | Dispatcher hits queue limits | Observe queued/running counts, total latency, and request budgets |

### 19.1. Designing Flake-Free Tests

- Use **latches/barriers or coordinated server handlers** to confirm the server received headers/body before triggering cancellation.
- When testing write timeout, ensure the request body is large enough and the peer truly stops reading; sleeping a few seconds before responding **does not** test write timeout.
- Assert **the number of requests actually received by the server**, not just client callbacks, as redirects/retries generate extra upstream attempts.
- Use reasonable timing tolerances rather than expecting millisecond-exact timer firing.
- Separate **HTTP operation tests** from **business workflow tests**: an 8-second Call timeout does not ensure three sequential Calls finish within 8 seconds.

## 20. Sample Timeout Strategy by SLA

Suppose an internal inventory lookup API targets returning results within 1–2 seconds under normal conditions. A team might **start experimenting** with:

| Setting | Illustrative Value | Rationale |
| --- | --- | --- |
| Connect timeout | 500 ms | Avoid long waits when an internal endpoint is unreachable |
| Read timeout | 1,000 ms | Detect stalls where no bytes arrive |
| Write timeout | 1,000 ms | Small GET body; minimal expected write stalling |
| Call timeout | 2,000 ms | Overall budget for a single Call |
| Retries | 0–1 per contract and remaining budget | Prevent small blips from turning into request storms |
| Concurrency | Capped by quota, tuned via p95/p99 and pool | Avoid flooding upstream with too many concurrent requests |

**These are not universal defaults for every service.** For wide-area networks, large uploads, cold starts, corporate proxies, or streaming endpoints, these bounds may not fit. Base real limits on SLAs/SLIs, latency distributions, gateway timeouts, retry rates, and business risk.

Before raising timeouts due to errors, ask **which phase is actually failing**. If read timeouts repeat because the backend is overloaded, raising timeouts keeps more requests in flight and worsens upstream pressure. If timeouts stem from DNS or pool/dispatcher saturation, increasing `readTimeout` rarely helps.

## 21. Production Deployment Checklist

Before shipping an OkHttp-based adapter, verify:

1. **Client scope:** `OkHttpClient` is reused across the application lifecycle; never allocate a new client/pool per request.
2. **Role-accurate timeouts:** connect for TCP setup, read/write for individual I/O waits, call for overall Call duration; any `0` value is intentional.
3. **Operation budgets:** multi-Call/multi-attempt workflows enforce a combined deadline and clean termination, avoiding unbounded accumulation.
4. **One Call, one run:** never re-execute a `Call`; create `newCall` when the contract permits a new attempt.
5. **Full response handling:** inspect status, headers, and body; treat `429`/`503` as HTTP responses, not automatic IOExceptions.
6. **Resource closing:** every synchronous branch uses try-with-resources; `onResponse` callbacks always close responses and handle body-read errors.
7. **Safe cancellation:** callers retain a Call reference; future cancellation is wired to Call cancellation; cancellation is never treated as server rollback.
8. **Retry policy:** account for OkHttp/proxy/mesh retries; write operations enforce idempotency and reconciliation.
9. **Security:** TLS verification remains intact, tokens never leak across host redirects, and logs hide credentials/sensitive bodies.
10. **Observability and testing:** measure DNS/connect/read/write/call latencies where possible, classify IOExceptions/statuses, and test streams, timeouts, cancellation, and server-received request counts.

## 22. Common Misconceptions

| Misconception | Accurate Understanding |
| --- | --- |
| "`connectTimeout` of 2 seconds means the whole call takes at most 2 seconds." | Bounds only the TCP connect phase; not an overall Call deadline. |
| "`readTimeout` of 3 seconds means file downloads finish within 3 seconds." | Bounds each read wait; a trickling server can extend transfers far longer. |
| "`writeTimeout` of 4 seconds means every upload finishes in 4 seconds." | Bounds individual write operations, not total upload duration. |
| "`callTimeout` of 8 seconds covers all application-driven retries." | Each `newCall` is an independent Call; a separate operation deadline is required. |
| "Setting timeout to 0 means instant timeout." | In these timeout APIs, 0 means unbounded for that mechanism. |
| "HTTP `504` means OkHttp hit call timeout." | `504` is an HTTP status from a gateway/upstream; client timeouts surface as I/O errors. |
| "`Call.cancel()` means the server stopped or rolled back the POST." | Cancel is a client-side abort request; it does not guarantee server business state. |
| "After `cancel()`, you can rerun the same Call." | A `Call` runs once; a fresh attempt needs `newCall` and safety validation. |
| "Receiving `onResponse` means the body is already downloaded and parsed." | The callback often fires on headers before body reads; reading can still time out. |
| "`onFailure` always runs if body parsing fails in `onResponse`." | Body-read errors inside the callback must be handled right there. |
| "`execute()` throws IOException automatically on `404` or `500`." | Error-status HTTP responses still return normally; the application classifies them. |
| "Not closing Response only increases memory usage." | It also holds connections/buffers and drains the pool, causing cascading timeouts. |
| "Raising every timeout makes systems more reliable." | Identify failing phases, SLAs, concurrency, retries, and overall deadlines; blind increases often worsen outages. |

## 23. Summary

OkHttp clearly separates **`connectTimeout`**, **`readTimeout`**, **`writeTimeout`**, and **`callTimeout`**: bounding TCP connect setup, individual read waits, individual write waits, and total budget for an entire `Call`. **`Call.cancel()`** enables proactive cancellation when the caller no longer needs results or a business deadline expires, yet **cannot guarantee the server halted or rolled back side effects**.

In reliable integrating applications, reuse `OkHttpClient`; manage `execute()` and `enqueue()` lifecycles cleanly; inspect **status, headers, and body**; close `Response`; tune timeouts to SLAs; and coordinate retries with idempotency. Subtle network failures—such as servers stalling request reads, trickling responses, gateway `504`s, or committed POSTs with lost responses—must be tested deterministically. Only by distinguishing **which phase failed** and **whether the request could have reached the server** can you respond accurately instead of blindly raising timeouts.
