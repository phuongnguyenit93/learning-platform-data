# OkHttpClient, Request, Response, Call, and Call Lifecycle

In service-integrating applications, sending an HTTP request does not end when a 200 status is received. The client must also manage connections, timeouts, redirects, response bodies, callbacks, request cancellation, and errors while reading the body. **OkHttp** organizes these responsibilities around four core objects: **OkHttpClient**, **Request**, **Call**, and **Response**.

This lesson belongs to the **OkHttp** chapter of the **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT** module. Its goal is to build reliable HTTP clients: constructing accurate URIs/headers/methods, executing authenticated requests, controlling timeouts/retries, managing connections, handling status codes, and testing abnormal network scenarios. The content focuses on **the lifecycle of a call** and the rules that directly determine application stability.

By the end of this lesson, you should be able to:

- Distinguish the roles, lifetimes, and responsibilities of **OkHttpClient**, **Request**, **Call**, **Response**, **ResponseBody**, and **Callback**.
- Know how **execute()** and **enqueue()** differ; properly handle HTTP status codes, IOException, and callbacks.
- Explain why **a Call can only be executed once**, yet a single Call may involve multiple HTTP exchanges due to redirects or authentication.
- Read or close the response body properly so network resources are not held open.
- Configure timeouts, the dispatcher, and the connection pool; understand their relationship with concurrent request counts.
- Test error responses, truncated bodies, cancellation, timeouts, redirects, and unsafe retries.

> **Source code scope:** The Java examples use the **okhttp3** package and common APIs in OkHttp 4.x. OkHttp 5 preserves many core concepts/APIs, though overloads, artifacts, or testing component packages may differ. When implementing, refer to the documentation and dependencies of your exact version. The host **api.example.com** is for illustration only.

## 1. The Big Picture: One Client, Many Requests, and Many Calls

| Component | Role | Holds / Controls | Lifecycle Rule |
| --- | --- | --- | --- |
| **OkHttpClient** | HTTP client and shared configuration | Connection pool, Dispatcher, timeouts, TLS, proxy, cache, redirects, interceptors | Create deliberately and **reuse** across multiple calls. |
| **Request** | Describes an HTTP request | URL, method, headers, optional RequestBody, metadata | Can be used to create multiple Calls, provided the body source is replayable. |
| **Call** | A **logical operation** sending a Request | execute, enqueue, cancel, timeout, execution state | **Execute only once** per Call instance. |
| **Response** | HTTP result of a Call | Status, headers, protocol, request, ResponseBody | **Close after use**, including error status branches. |
| **ResponseBody** | Received byte stream | string, bytes, byteStream, source, close | **One-shot**; read once or close. |
| **Callback** | Receives async results | onResponse, onFailure | Callback must close Response when receiving onResponse. |

~~~mermaid
flowchart LR
    C["Shared OkHttpClient"] --> K1["Call #1"]
    C --> K2["Call #2"]
    R["Request #1"] --> K1
    R2["Request #2"] --> K2
    K1 --> P1["Response #1"]
    K2 --> P2["Response #2"]
    P1 --> B1["ResponseBody"]
    P2 --> B2["ResponseBody"]
    C --- D["Dispatcher"]
    C --- L["ConnectionPool"]
~~~

**Request.Builder.build()** only constructs a descriptor object. **client.newCall(request)** creates a Call without sending any network request yet. Execution begins only when **execute()** or **enqueue()** is invoked.

### 1.1. Logical Call vs. Network Exchange and Connection

A **Call** can:

- Return data from a valid cache without sending a request over the network.
- Send a single HTTP exchange to the server.
- Follow redirects and send additional exchanges to another URI, if policy allows.
- Respond to authentication challenges or recover from certain connection errors across multiple exchanges.
- Use a connection from the connection pool or establish a new connection.

Therefore, **one Call does not necessarily correspond to a single TCP connection or a single HTTP exchange**. HTTP/2 also allows multiplexing multiple streams over one eligible connection. When counting upstream calls, distinguish logical operations from actual requests sent over the wire.

### 1.2. OkHttp Does Not Complete Business Logic for You

OkHttp sends and receives HTTP. The application must still serialize DTOs to JSON, inspect status codes, decode and validate responses, classify business errors, and apply appropriate overall timeouts, retries, and idempotency. **Response.isSuccessful()** does not guarantee that the body is valid JSON or matches the API contract.

## 2. Initializing and Reusing OkHttpClient

~~~java
import java.util.concurrent.TimeUnit;
import okhttp3.OkHttpClient;

public final class PartnerClients {
    public static final OkHttpClient CATALOG =
            new OkHttpClient.Builder()
                    .connectTimeout(2, TimeUnit.SECONDS)
                    .readTimeout(5, TimeUnit.SECONDS)
                    .writeTimeout(5, TimeUnit.SECONDS)
                    .callTimeout(10, TimeUnit.SECONDS)
                    .followRedirects(false)
                    .build();

    private PartnerClients() {}
}
~~~

**OkHttpClient** is designed to be reused. A single client holds a **ConnectionPool**, a **Dispatcher**, and shared configurations, reducing TCP/TLS overhead across consecutive requests. Creating **new OkHttpClient()** per request makes resource control difficult, spawns independent pools/executors, and can increase latency.

| Shared Component | Benefit |
| --- | --- |
| **ConnectionPool** | Can reuse eligible sockets across Calls, reducing new connections. |
| **Dispatcher** | Coordinates asynchronous Calls and manages running/queued calls. |
| **TLS, proxy, DNS** | Establishes a unified network policy for the upstream. |
| **Interceptors, Authenticator** | Enforces common behavior for headers, authentication, logging/tracing. |
| **Timeout, redirect, cookie, cache** | Minimizes unintended discrepancies across API call sites. |

You should use **separate clients** when upstreams differ significantly in TLS, proxy, certificate pinning, credentials, pooling, or redirect policies. **client.newBuilder()** can create a new configuration while still sharing some resources with the original client; understand clearly which resources are shared before managing each client's lifecycle.

Do not call **client.dispatcher().executorService().shutdown()**, **client.connectionPool().evictAll()**, or close the cache after every request. Those operations are meant for when **the entire component no longer uses the client**, not for per-Response cleanup. Conversely, **ResponseBody must be closed on every response received**.

## 3. Request: URL, Method, Headers, and RequestBody

GET example:

~~~java
import okhttp3.Request;

Request request = new Request.Builder()
        .url("https://api.example.com/v1/products/42")
        .get()
        .header("Accept", "application/json")
        .header("X-Request-Id", "catalog-42")
        .build();
~~~

**Request** holds the intent to send HTTP; it does not run network I/O on its own. The same Request can be used to create new Calls if its body comes from a replayable data source.

### 3.1. Using HttpUrl to Build Paths and Queries

~~~java
import okhttp3.HttpUrl;
import okhttp3.Request;

HttpUrl base = HttpUrl.get("https://api.example.com/v1/");
String productId = "SKU/42";

HttpUrl url = base.newBuilder()
        .addPathSegment("products")
        .addPathSegment(productId)
        .addQueryParameter("expand", "stock")
        .build();

Request request = new Request.Builder().url(url).get().build();

System.out.println(url);
// https://api.example.com/v1/products/SKU%2F42?expand=stock
~~~

**addPathSegment** accepts raw input and encodes it properly for the path segment position; **addQueryParameter** builds query parameters using a dedicated API. Never concatenate IDs containing **/**, **?**, **#**, or **%** directly into a URL string. Overloads taking **already-encoded** data are suitable only if the contract strictly defines the encoding state of the input.

**HttpUrl does not automatically prevent SSRF** if the application allows users to choose arbitrary schemes or hosts. For service-integrating HTTP clients, configure a fixed upstream and validate IDs against business rules; if dynamic URLs must be accepted, enforce a host/scheme/port allowlist, validate resolved IP addresses, and apply egress policies.

### 3.2. Difference Between header and addHeader

~~~java
Request request = new Request.Builder()
        .url("https://api.example.com/v1/items")
        .header("Accept", "application/json")
        .header("Accept", "application/problem+json")
        .addHeader("X-Trace-Tag", "one")
        .addHeader("X-Trace-Tag", "two")
        .build();
~~~

**header(name, value)** sets or replaces any existing value with the same name; **addHeader(name, value)** appends another value. Avoid accidentally creating duplicate **Authorization** or sensitive headers. Framing fields such as **Content-Length** and transport fields such as **Host** should be determined by the HTTP stack from the URL/body/protocol rather than manually overridden with guessed values.

### 3.3. Body and Replayability

For POST/PUT/PATCH, **RequestBody** carries the payload sent to the server. Its source can be a String, byte[], file, or generated stream, and **not every source can be re-sent**. If the body references an InputStream that can only be read once or content that changes between two subscriptions, creating a new Call does not guarantee identical content.

A retry or redirect may need to replay the body. Verify both **replayability** and endpoint **idempotency**; for order creation or payments, retry only when deduplication mechanisms or reliable status lookup endpoints exist.

## 4. Call: One Instance, Executed at Most Once

~~~java
import okhttp3.Call;

Call call = PartnerClients.CATALOG.newCall(request);
~~~

At this point, the Call has not been sent. There are two ways to execute it:

- **call.execute()**: executes synchronously and returns a **Response** or throws **IOException**.
- **call.enqueue(callback)**: schedules asynchronous execution; delivers results via **Callback.onResponse** or **Callback.onFailure**.

**Do not call execute/enqueue twice on the same Call**; a second invocation typically throws **IllegalStateException: Already Executed**. To perform a new request, use **client.newCall(request)** or **call.clone()**, after evaluating whether re-sending the request is safe.

~~~mermaid
stateDiagram-v2
    [*] --> Created: newCall
    Created --> RunningSync: execute
    Created --> QueuedAsync: enqueue
    QueuedAsync --> RunningAsync: Dispatcher runs
    Created --> Cancelled: cancel
    QueuedAsync --> Cancelled: cancel
    RunningSync --> ResponseReady: HTTP response received
    RunningAsync --> ResponseReady: onResponse
    RunningSync --> Failed: IOException
    RunningAsync --> Failed: onFailure
    RunningSync --> Cancelled: cancel
    RunningAsync --> Cancelled: cancel
    ResponseReady --> BodyClosed: read/close body
    BodyClosed --> [*]
    Failed --> [*]
    Cancelled --> [*]
~~~

This diagram illustrates conceptual states. **cancel** and a response can race with each other; do not assume cancel always suppresses every subsequent callback or guarantees that the server aborts the business operation.

### 4.1. Detailed Lifecycle

~~~mermaid
sequenceDiagram
    participant App as Application
    participant Call as Call
    participant Pool as ConnectionPool
    participant API as Upstream
    App->>Call: newCall(Request)
    App->>Call: execute / enqueue
    Call->>Pool: Find or create connection
    Pool-->>Call: Connection
    Call->>API: HTTP request
    API-->>Call: Status + headers
    Call-->>App: Response / onResponse
    Note over App: Body may not be fully read yet
    App->>Call: Read to completion or close ResponseBody
    Call->>Pool: Release exchange
~~~

A Call may go through DNS/TCP/TLS, cache, proxy, redirects, authentication, and multiple exchanges. **Receiving the status/headers does not guarantee the body has been consumed**, so the connection is not necessarily free to serve the next request yet.

## 5. execute(): Synchronous GET Example with Proper Lifecycle

~~~java
import java.io.IOException;
import java.util.concurrent.TimeUnit;
import okhttp3.HttpUrl;
import okhttp3.OkHttpClient;
import okhttp3.Request;
import okhttp3.Response;
import okhttp3.ResponseBody;

public final class CatalogGateway {
    private final OkHttpClient client = new OkHttpClient.Builder()
            .connectTimeout(2, TimeUnit.SECONDS)
            .readTimeout(5, TimeUnit.SECONDS)
            .callTimeout(10, TimeUnit.SECONDS)
            .followRedirects(false)
            .build();

    public String getProduct(String productId) throws IOException {
        if (productId == null
                || !productId.matches("[A-Za-z0-9_-]{1,64}")) {
            throw new IllegalArgumentException("Invalid product ID");
        }

        HttpUrl base = HttpUrl.get("https://api.example.com/v1/");
        HttpUrl url = base.newBuilder()
                .addPathSegment("products")
                .addPathSegment(productId)
                .build();

        Request request = new Request.Builder()
                .url(url)
                .header("Accept", "application/json")
                .get()
                .build();

        try (Response response = client.newCall(request).execute()) {
            if (!response.isSuccessful()) {
                throw new IOException(
                        "Catalog HTTP " + response.code());
            }

            ResponseBody body = response.body();
            if (body == null) {
                throw new IOException("Missing response body");
            }
            return body.string();
        }
    }
}
~~~

**try-with-resources** is mandatory: **Response.close()** closes ResponseBody even when the status is 404/503, when reading throws an error, or when application code throws an exception. Never close only on status 200.

**body.string()** loads the entire content into memory and is suitable only for small JSON/text payloads **with a bounded size**. In real systems, add JSON parsing/validation, body size limits, and meaningful exception mapping; never use an unbounded String for multi-gigabyte downloads.

### 5.1. HTTP 4xx/5xx Is Not Automatically an IOException

~~~java
try (Response response = client.newCall(request).execute()) {
    int status = response.code();

    if (status == 404) {
        // Resource does not exist per the API contract.
    } else if (status == 429) {
        String retryAfter = response.header("Retry-After");
        // Evaluate retry / rate-limiting policy.
    } else if (status >= 500) {
        // Upstream error, classify by 500/502/503/504...
    }
} catch (IOException ioError) {
    // DNS, connect, TLS, timeout, body read, or other I/O error.
}
~~~

**OkHttp returns a Response whenever the server actually responds with a 4xx/5xx status**. **IOException** represents a problem on the I/O execution path, including mid-stream network drops. A client-side timeout **is not HTTP 408/504** unless an actual response containing that status was received. When the client loses the response to a POST, do not automatically conclude the server did not process the request.

## 6. enqueue(): Asynchronous Calls and Callback Responsibilities

~~~java
import java.io.IOException;
import okhttp3.Call;
import okhttp3.Callback;
import okhttp3.OkHttpClient;
import okhttp3.Request;
import okhttp3.Response;
import okhttp3.ResponseBody;

public final class AsyncCatalog {
    private final OkHttpClient client;

    public AsyncCatalog(OkHttpClient client) {
        this.client = client;
    }

    public void fetch(Request request) {
        client.newCall(request).enqueue(new Callback() {
            @Override
            public void onFailure(Call call, IOException error) {
                reportNetworkFailure(error);
            }

            @Override
            public void onResponse(Call call, Response response)
                    throws IOException {
                try (Response ignored = response) {
                    if (!response.isSuccessful()) {
                        reportHttpFailure(response.code());
                        return;
                    }

                    ResponseBody body = response.body();
                    if (body == null) {
                        reportNetworkFailure(
                                new IOException("Missing response body"));
                        return;
                    }

                    handlePayload(body.string());
                }
            }
        });
    }

    private void reportNetworkFailure(IOException error) {
        // Implement error mapping; do not log credentials.
    }

    private void reportHttpFailure(int code) {
        // Classify HTTP 4xx/5xx separately.
    }

    private void handlePayload(String payload) {
        // Parse/validate business data.
    }
}
~~~

**enqueue()** returns control early. Callbacks typically run on a worker thread managed by the Dispatcher rather than the original calling thread; do not assume you can directly update UI state or non-thread-safe data structures.

Key points:

- **onFailure** is invoked when the Call fails due to I/O, timeout, or cancellation before a corresponding response callback.
- **onResponse** is invoked even for 404, 429, and 503; your code must inspect **response.code()**.
- **onResponse must close the response**, even when business logic encounters an error.
- Callbacks should not perform long-blocking operations or heavy CPU work that starves worker threads.
- Exceptions thrown by code inside the callback are not automatically converted into another **onFailure** invocation; you need your own mechanism to catch and record application errors.

### 6.1. Comparing execute and enqueue

| Attribute | **execute()** | **enqueue(callback)** |
| --- | --- | --- |
| When method returns | Once a Response or IOException occurs. | After the Call is scheduled. |
| Result delivery | Returns Response / throws IOException. | Callback onResponse / onFailure. |
| Thread | Calling thread blocks waiting for result. | Worker managed by Dispatcher handles it. |
| Closing Response | Caller of execute. | Callback onResponse. |
| Dispatcher async limits | Does not queue under enqueue mechanism. | Subject to running/queued async call limits. |
| Impact on business code | Easy to write sequentially. | Must design result/error handoff, cancellation, and thread safety. |

**An asynchronous API does not automatically make every callback non-blocking**. If the callback reads the response using **body.string()**, reading still blocks on I/O and buffers large payloads in memory.

## 7. Response and ResponseBody: Consume Only Once

**Response** provides the status code, message, protocol, headers, and associated request:

~~~java
try (Response response = client.newCall(request).execute()) {
    int status = response.code();
    boolean success = response.isSuccessful();
    String contentType = response.header("Content-Type");
    String retryAfter = response.header("Retry-After");
    okhttp3.HttpUrl finalUrl = response.request().url();
    okhttp3.Protocol protocol = response.protocol();
}
~~~

When the client has redirects enabled, **response.request().url()** may reflect the request that produced the final response. **priorResponse()**, **networkResponse()**, and **cacheResponse()** help inspect redirects and caching per OkHttp semantics; do not use them as a substitute for closing the primary response body.

### 7.1. Reading the Body with the Right API

| API | Behavior | Limitation |
| --- | --- | --- |
| **body.string()** | Consumes the entire body and decodes it as a String. | Do not use without a size limit on large responses. |
| **body.bytes()** | Consumes the entire body into a byte[]. | Can significantly spike heap usage. |
| **body.byteStream()** | Returns an InputStream for incremental reading. | Caller must read and close the stream. |
| **body.source()** | Okio BufferedSource for incremental reading. | Requires clear ownership and resource closing. |
| **response.close()** | Closes the body and releases associated resources. | Required on every branch, including HTTP errors. |

The body is a **one-shot stream**. After calling **string()** or **bytes()**, do not expect to read the same body a second time. If you need the content multiple times, store small payloads in a bounded object; for large data, design incremental streaming processing.

Example of copying a large response to an OutputStream with a size limit:

~~~java
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import okhttp3.Response;
import okhttp3.ResponseBody;

public static long copyBody(
        Response response, OutputStream output, long maxBytes)
        throws IOException {
    if (maxBytes < 0) {
        throw new IllegalArgumentException("Negative maxBytes");
    }
    ResponseBody body = response.body();
    if (body == null) {
        throw new IOException("Missing response body");
    }

    byte[] block = new byte[16 * 1024];
    long total = 0;

    try (InputStream input = body.byteStream()) {
        int count;
        while ((count = input.read(block)) != -1) {
            if (count > maxBytes - total) {
                throw new IOException("Response exceeds size limit");
            }
            output.write(block, 0, count);
            total += count;
        }
    }
    return total;
}
~~~

This method **does not close the OutputStream** because the caller owns it. At the call site, still wrap **Response** in try-with-resources. When writing files in practice, use a temporary file, verify status, byte count, and checksum before committing; if the body truncates mid-stream, delete the temporary file.

### 7.2. Content-Length Does Not Replace Byte Counting

**body.contentLength()** may return the declared/known byte count or **-1** when unknown. The server might omit Content-Length, use HTTP/1.1 chunked encoding, or send HTTP/2 DATA frames. A response can also drop after returning 200; decompressed data can be much larger than wire bytes. Therefore, **never treat status 200 or Content-Length as proof that the entire body was received**. Enforce limits on both actual bytes received and decompressed data if applicable.

## 8. Timeouts, Cancellation, and Deadlines

| Timeout | Primary Scope |
| --- | --- |
| **connectTimeout** | Establishing the network connection to the peer over HTTP transport. |
| **readTimeout** | Wait time for reading data in socket/stream operations. |
| **writeTimeout** | Wait time for writing the request body. |
| **callTimeout** | Total budget for one logical Call: DNS/connect/write/read and internal follow-ups within the implementation's scope. |
| **Call.timeout()** | Adjusts timeout for a Call when business requirements need it. |

~~~java
OkHttpClient client = new OkHttpClient.Builder()
        .connectTimeout(2, TimeUnit.SECONDS)
        .readTimeout(5, TimeUnit.SECONDS)
        .writeTimeout(5, TimeUnit.SECONDS)
        .callTimeout(10, TimeUnit.SECONDS)
        .build();
~~~

**Read timeout is not the total body download duration**: if the peer sends bytes at intervals shorter than the threshold, the transfer can still drag on. **Call timeout** covers more phases, yet retries implemented at the **application layer** create new Calls; you need an overall business-level deadline, not just multiplying timeouts by the number of attempts.

### 8.1. Cancelling a Call

~~~java
Call call = client.newCall(request);
call.enqueue(callback);

// Example: caller no longer needs the result.
call.cancel();

boolean cancelled = call.isCanceled();
boolean executed = call.isExecuted();
~~~

**cancel()** can be called while the Call is queued or actively sending/receiving. Cancellation and response delivery can race; callback handling code must tolerate a cancelled state even when a result arrives very close to cancellation. **Cancel does not roll back a server-side POST**: if the network drops after the body was sent, the server may still complete the business operation.

### 8.2. Retrying Means Creating a New Call

~~~java
Call first = client.newCall(request);
Call next = first.clone();
Call another = client.newCall(request);
~~~

Both **clone()** and **newCall()** produce a single-use Call, but neither implements a retry policy on its own. Before retrying, evaluate **idempotency**, whether the RequestBody is replayable, whether the status/exception is recoverable, timeouts, **Retry-After**, backoff/jitter, and total attempts. In particular, if an order-creation POST loses its response, retrying without an idempotency key can create duplicate orders.

## 9. Dispatcher: Coordinating Asynchronous Calls

~~~java
import okhttp3.Dispatcher;

Dispatcher dispatcher = new Dispatcher();
dispatcher.setMaxRequests(32);
dispatcher.setMaxRequestsPerHost(8);

OkHttpClient client = new OkHttpClient.Builder()
        .dispatcher(dispatcher)
        .build();
~~~

**Dispatcher** tracks running and queued async calls and uses an executor to run them. The limits in the example are **illustrative values**, not pre-tuned defaults for every application. Measure latency, upstream quotas, connection pool capacity, and instance counts before choosing values.

| Mechanism | What Does It Limit? |
| --- | --- |
| **Dispatcher maxRequests** | Total concurrent async calls allowed to run by the Dispatcher. |
| **Dispatcher maxRequestsPerHost** | Concurrent async calls per host under the Dispatcher mechanism. |
| **ConnectionPool** | Idle connections eligible for reuse; not a rate limiter. |
| **Rate limiter** | Number of requests started per time window / quota. |
| **Application bulkhead/semaphore** | Concurrent business operations at the upstream boundary. |
| **callTimeout/deadline** | Active duration of a Call or logical operation. |

You can observe **dispatcher.runningCallsCount()** and **dispatcher.queuedCallsCount()**. Dispatcher limits primarily coordinate **enqueue()**; do not assume synchronous **execute()** calls queue in the same manner. Furthermore, the dispatcher's waiting queue does not replace application-level admission control or bounded queues.

HTTP/2 can multiplex many requests over one connection: **the number of running requests does not equal the number of sockets**. When an upstream enforces a shared quota across multiple instances, configuring per-client `maxRequestsPerHost` alone still does not guarantee staying within the global quota.

## 10. Redirects, Authentication, and Safety Boundaries

OkHttp can automatically follow redirects and handle network follow-ups depending on configuration. From a business perspective, each new hop can change the **target URI**, **method/body**, and **host receiving credentials**.

| Scenario | Risk / Decision |
| --- | --- |
| **301/302/303** | Method may change per protocol/library rules, especially POST → GET. |
| **307/308** | Method is usually preserved; body may have to be replayed. |
| **401/407** | Authenticator may produce a follow-up request; must avoid loops and protect credentials. |
| **Cross-host redirect** | Risk of SSRF, leaking Authorization/Cookie/body, or TLS downgrade. |
| **Connection drop and recovery** | Must not assume every RequestBody can be replayed. |
| **HTTP 429/503 + Retry-After** | Retry only under a bounded policy respecting idempotency and deadlines. |

If you require **inspecting the target URI before each redirect**, configure **followRedirects(false)**, then inspect the status/Location and decide per hop in the gateway. Do not rely on **checking the final URL after the Call finishes**, because by then the request may already have reached a disallowed host.

### 10.1. Interceptors Observe at Different Levels

**Application interceptors** typically observe the logical Call; **network interceptors** run per network exchange, potentially multiple times for redirects/auth or zero times when a cache returns a response without hitting the network.

~~~java
import java.io.IOException;
import okhttp3.Interceptor;
import okhttp3.Request;
import okhttp3.Response;

public final class ClientHeaderInterceptor implements Interceptor {
    @Override
    public Response intercept(Chain chain) throws IOException {
        Request tagged = chain.request().newBuilder()
                .header("X-Client-Id", "integration-catalog")
                .build();
        return chain.proceed(tagged);
    }
}
~~~

~~~java
OkHttpClient client = new OkHttpClient.Builder()
        .addInterceptor(new ClientHeaderInterceptor())
        .build();
~~~

Never log **Authorization**, Cookies, signed URLs, or sensitive response bodies. An interceptor must not accidentally consume the response body and then return a Response whose body has already been exhausted. If an interceptor calls **proceed()** multiple times itself, it must obey the chain contract and close intermediate responses; never build an unbounded retry loop.

## 11. EventListener: Observing the True Lifecycle

**EventListener** records stages such as **callStart**, **dnsStart/dnsEnd**, **connectStart/connectEnd**, **requestHeadersStart**, **responseHeadersEnd**, **responseBodyEnd**, **callEnd**, or **callFailed** as actual execution happens. It helps pinpoint whether failures occur in DNS, TLS, connection setup, upload, or response reading.

Minimal listener example:

~~~java
import java.io.IOException;
import okhttp3.Call;
import okhttp3.EventListener;
import okhttp3.OkHttpClient;

public final class MeasuredClient {
    public static OkHttpClient create() {
        return new OkHttpClient.Builder()
                .eventListenerFactory(call -> new EventListener() {
                    private final long startNanos = System.nanoTime();

                    @Override
                    public void callEnd(Call call) {
                        long elapsed = System.nanoTime() - startNanos;
                        recordSuccess(elapsed);
                    }

                    @Override
                    public void callFailed(Call call, IOException error) {
                        recordFailure(error);
                    }
                })
                .build();
    }

    private static void recordSuccess(long nanos) {
        // Record metrics with bounded cardinality.
    }

    private static void recordFailure(IOException error) {
        // Classify transport failure; do not log credentials.
    }
}
~~~

Creating a dedicated listener per Call isolates timing state per request. Observation callbacks must be **lightweight and thread-safe**, performing no slow I/O. **onResponse** only means the callback received the Response; **body completion** can happen much later, especially during downloads/streaming. Measure time-to-headers, body duration, and total logical Call duration separately.

### 11.1. Observing HTTP Status vs. callFailed

**callFailed** reflects an I/O failure of the Call. A complete **503** response can still end the Call normally at the transport level and does not automatically trigger `callFailed`. To measure HTTP error rates, read the status from Response or from hooks that expose status/headers. Never lump HTTP 5xx together with network errors without classification.

## 12. Cleanup Responsibilities by Outcome

| Outcome | What Caller Receives | Cleanup and Handling |
| --- | --- | --- |
| Newly created Request/Call | No HTTP response yet. | No body opened to close yet. |
| Pending execute | Calling thread waits. | Timeout/cancel if past deadline. |
| Pending enqueue in Dispatcher | Callback not yet invoked. | Cancel when no longer needed; cap pending tasks. |
| 2xx with body | Response, ResponseBody. | Read fully or close; validate data. |
| 4xx/5xx | Still receives a Response. | Close body, classify error, inspect Retry-After. |
| DNS/connect/TLS timeout | IOException or onFailure. | No primary Response to close; record network error type. |
| Status 200 then truncated body | Response exists; body read fails. | Close body, clean temp data, do not report success. |
| Cancelled Call | May end with failure or near-completion. | Prevent callback from updating stale state; do not assume server rollback. |
| Callback code throws error | Application error inside callback. | Catch/record at handler layer, ensure response is closed. |

In both sync and async modes, **leaking ResponseBody can hold connections open and put pressure on the pool**. When new requests slow down, check whether prior responses are being closed rather than just increasing connection limits.

## 13. Testing with MockWebServer

**MockWebServer** belongs to the OkHttp ecosystem and lets you simulate HTTP responses with specific status codes, headers, bodies, delays, or connection failures to test the client. Use the artifact and version matching your OkHttp dependency. The following example uses the common MockWebServer API of OkHttp 4.x and JUnit 5:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotNull;

import java.util.concurrent.TimeUnit;
import okhttp3.OkHttpClient;
import okhttp3.Request;
import okhttp3.Response;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import okhttp3.mockwebserver.RecordedRequest;
import org.junit.jupiter.api.Test;

class OkHttpLifecycleTest {
    @Test
    void sendsGetAndReadsBody() throws Exception {
        try (MockWebServer server = new MockWebServer()) {
            server.enqueue(new MockResponse()
                    .setResponseCode(200)
                    .addHeader("Content-Type", "application/json")
                    .setBody("{\"id\":\"42\"}"));
            server.start();

            OkHttpClient client = new OkHttpClient();
            Request request = new Request.Builder()
                    .url(server.url("/v1/products/42"))
                    .header("Accept", "application/json")
                    .get()
                    .build();

            try (Response response = client.newCall(request).execute()) {
                assertEquals(200, response.code());
                assertNotNull(response.body());
                assertEquals("{\"id\":\"42\"}", response.body().string());
            }

            RecordedRequest sent =
                    server.takeRequest(1, TimeUnit.SECONDS);
            assertNotNull(sent);
            assertEquals("GET", sent.getMethod());
            assertEquals("/v1/products/42", sent.getPath());
        }
    }
}
~~~

This is an **integration test of an actual request**, enabling verification of request count, path, method, and headers. With OkHttp 5, some test APIs/packages may differ, so adjust for your project's exact version.

### 13.1. Lifecycle Test Matrix

| Scenario | Outcomes to Verify |
| --- | --- |
| GET 200, small body | Correct status/body received; Response closed. |
| GET 404/429/503 | Enters Response branch, classifies HTTP status, closes body. |
| Error HTTP response with large body | Does not buffer unbounded content; no connection leak. |
| Server sends 200 then drops mid-body | Does not treat 200 as success; body-read exception handled. |
| Server slow to send headers/body | Distinguishes connect/read/call timeout; request does not hang indefinitely. |
| enqueue receives response | onResponse runs, status checked, Response closed. |
| enqueue hits DNS/TCP/TLS error | onFailure invoked; no fake Response synthesized. |
| Call cancelled while queued/running | Does not update invalid/stale state; resources released. |
| Executing the same Call twice | Second attempt rejected; only a new Call runs. |
| Two Calls created from the same GET Request | Each Call has an independent lifecycle. |
| Redirect to disallowed host | Does not send request to new host or leak credentials. |
| POST timeout after server write | Does not retry into duplicate side effects without idempotency. |
| Many concurrent async calls | Reasonable Dispatcher running/queued counts and upstream capacity. |
| Sequential calls on shared client | Connection reuse works when transport allows. |

**Counting the requests the server actually received** matters more than asserting only the final response when testing redirects or retries. A final 200 can hide extra redundant requests sent beforehand.

### 13.2. Testing Callbacks with CompletableFuture and Timeout

~~~java
import java.io.IOException;
import java.util.concurrent.CompletableFuture;
import okhttp3.Call;
import okhttp3.Callback;
import okhttp3.Response;

CompletableFuture<Integer> completed = new CompletableFuture<>();

Call call = client.newCall(request);
call.enqueue(new Callback() {
    @Override
    public void onFailure(Call call, IOException error) {
        completed.completeExceptionally(error);
    }

    @Override
    public void onResponse(Call call, Response response) {
        try (Response ignored = response) {
            completed.complete(response.code());
        }
    }
});

int status = completed.get(3, TimeUnit.SECONDS);
~~~

In tests, **get(timeout, unit)** prevents infinite hangs. When an application API wraps a Call in a Future, **propagate cancellation from the Future to Call.cancel()**; otherwise, cancelling the Future may leave the underlying HTTP request running. The callback must still close the Response even if the Future was already cancelled beforehand.

## 14. Production Implementation Checklist

1. **Maintain an OkHttpClient with a clear lifecycle per appropriate upstream**; reuse its pool and Dispatcher.
2. **Build Requests from trusted URLs**, encoding and validating path/query variables against the contract.
3. **Execute/enqueue each Call only once**; clone/newCall does not automatically make retries safe.
4. **Handle HTTP 4xx/5xx separately from IOException**, reading Retry-After when applicable.
5. **Consume or close ResponseBody on every branch**, including callbacks, exceptions, and error statuses.
6. **Bound body sizes**; use streaming for large downloads rather than buffering unknown-size responses.
7. **Align timeouts with business requirements**, enforcing an overall deadline if the application issues multiple Calls for retries.
8. **Handle cancellation and callback races**; never treat cancel as a server-side rollback.
9. **Limit async concurrency and rate** using Dispatcher combined with bulkheads/rate limiters as needed.
10. **Control redirects and credentials**, especially when Location points to a different host.
11. **Observe logical Calls, network events, statuses, and body durations**; never log tokens or sensitive URLs.
12. **Test network failures and resource lifecycles** using MockWebServer and actual request counts.

**Remember:** **OkHttpClient** is the shared client/resource manager; **Request** is the HTTP description; **Call** is a single synchronous or asynchronous execution; **Response** returns metadata and body; and **ResponseBody** is a stream that must be consumed or closed. Mastering these boundaries prevents connection leaks, ensures accurate network error handling, and stops retries from causing unintended side effects.

### References

- [OkHttp — Official Documentation](https://square.github.io/okhttp/) — library overview and APIs.
- [OkHttp — Calls](https://square.github.io/okhttp/features/calls/) — synchronous, asynchronous, and Call lifecycle.
- [OkHttp — Connections](https://square.github.io/okhttp/features/connections/) — connection pooling and HTTP/2.
- [OkHttp — Interceptors](https://square.github.io/okhttp/features/interceptors/) — application/network interceptors.
- [OkHttp — Events](https://square.github.io/okhttp/features/events/) — EventListener and execution milestones.
- [OkHttp — Recipes](https://square.github.io/okhttp/recipes/) — request/response/body/streaming.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110) — HTTP status, method, redirect, and idempotency.
