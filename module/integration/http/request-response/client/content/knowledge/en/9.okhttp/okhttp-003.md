# RequestBody, ResponseBody, and Closing Bodies at the Right Time

With **OkHttp**, sending a request successfully is only the first half of an HTTP call. The other half is properly managing the lifecycle of outgoing data (`RequestBody`) and incoming data (`ResponseBody`). An unconsumed or unclosed `ResponseBody` can keep connection resources tied up; a `RequestBody` backed by a single-read stream can cause retries to send corrupted data or fail. Body-management bugs often surface only under load, with large responses, during task cancellation, or under abnormal network conditions.

This lesson belongs to the **OkHttp** chapter in the **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT** module. It connects URI, header, method, and response design with authentication, timeouts, retries, connection management, and testing. Learners must distinguish **application-sent bodies**, **network-returned bodies**, and **resource-closing responsibilities at every point**.

## 1. Running Scenario: Reserving an Item in Inventory

A retail application calls the inventory reservation API:

~~~http
POST /api/reservations HTTP/1.1
Host: inventory.example
Authorization: Bearer <access-token>
Content-Type: application/json; charset=utf-8
Idempotency-Key: order-682-reservation-1

{"orderId":"682","sku":"SKU-42","quantity":1}
~~~

The inventory service may return 201 with JSON, 409 if the order was already processed, 503 when overloaded, or drop the connection before finishing the response. In each case, **the request body and response body have distinct lifecycles**:

- The application creates a `RequestBody` so OkHttp can transmit JSON to the server.
- OkHttp receives the status and headers, then provides a `ResponseBody` for the application to read the server's payload.
- The application must inspect the status and release `ResponseBody` whether the HTTP status is 2xx, 4xx, or 5xx.
- If a side-effecting request times out, closing the response or cancelling the call **does not prove** the server did not reserve the stock. Retry policy must account for idempotency.

The domain `inventory.example` is illustrative only; the code cannot talk to a live API without replacing it with an active endpoint.

## 2. Four Objects and Resource Ownership

| Component | Function | Who Manages Its Lifecycle? |
| --- | --- | --- |
| `OkHttpClient` | Holds dispatcher, connection pool, TLS config, timeouts, interceptors, and optional cache | Create and reuse across the application lifecycle |
| `Request` / `RequestBody` | Describes URI, method, headers, and **outgoing** data | Built by application; OkHttp calls `RequestBody.writeTo(...)` during call execution |
| `Call` | Single execution of a request via `execute()` or `enqueue()`, supports `cancel()` | Each send needs a new `Call`; do not re-execute the same `Call` |
| `Response` / `ResponseBody` | Status/headers and **incoming** data stream | Code receiving the response must read/close the body properly |

`Request` is an immutable description once built; `Call` executes only once. To try again, create a new call or rely on OkHttp's own recovery mechanisms per policy. Single-read body sources must be marked appropriately to avoid re-sending consumed data.

**Core rule:** a network response obtained from `Call.execute()` or `Callback.onResponse()` holds resources that must be closed. `Response.close()` closes its associated `ResponseBody`. Simply reading `response.code()` or `response.headers()` **does not release the body**.

~~~mermaid
flowchart TD
    A["App builds Request + RequestBody"] --> B["client.newCall(request)"]
    B --> C{"Execution mode?"}
    C -->|Synchronous execute| D["Caller receives Response"]
    C -->|Asynchronous enqueue| E["Callback.onResponse receives Response"]
    D --> F["Read status, headers, body if needed"]
    E --> F
    F --> G["Close Response/ResponseBody in finally or try"]
    G --> H["OkHttp may reuse connection or close depending on state"]
    C -->|Failure before response| I["IOException / onFailure"]
    I --> J["No Response in this branch to close"]
~~~

This diagram illustrates ownership, not a guarantee that every socket is always reused: the server, proxies, HTTP/1.1 vs. HTTP/2, and transport state determine reuse.

## 3. How Does RequestBody Describe Data to Send?

`RequestBody` represents the payload of an HTTP request, especially for POST/PUT/PATCH. Key concepts:

| Method / Property | Meaning |
| --- | --- |
| `contentType()` | Media type of the payload, e.g., `application/json; charset=utf-8` |
| `contentLength()` | Byte count to write if known; `-1` means unknown upfront |
| `writeTo(BufferedSink)` | Writes bytes into the sink supplied by OkHttp when executing the request |
| `isOneShot()` | Indicates the body can be transmitted at most once, e.g., a non-rewindable stream |
| `isDuplex()` | Special case allowing interleaved body sending and response reading; requires HTTP/2 and server support |

**Do not confuse creating a request body with having sent its bytes.** Building `RequestBody` and `Request` triggers no network I/O. Bytes are actually written when the call runs and the transport consumes the request body.

### 3.1. Sending JSON from a String

Java examples use APIs common across OkHttp 4.x and OkHttp 5.x JVM; when applying them, pin your dependency version and verify overloads against your exact version.

~~~java
import okhttp3.MediaType;
import okhttp3.OkHttpClient;
import okhttp3.Request;
import okhttp3.RequestBody;
import okhttp3.Response;
import okhttp3.ResponseBody;
import java.io.IOException;
import java.time.Duration;

public final class ReservationClient {
    private final OkHttpClient client = new OkHttpClient.Builder()
            .connectTimeout(Duration.ofSeconds(2))
            .readTimeout(Duration.ofSeconds(4))
            .writeTimeout(Duration.ofSeconds(4))
            .callTimeout(Duration.ofSeconds(8))
            .build();

    public String reserve(String token, String idempotencyKey)
            throws IOException {
        String json = "{\"orderId\":\"682\",\"sku\":\"SKU-42\",\"quantity\":1}";
        MediaType jsonType = MediaType.get(
                "application/json; charset=utf-8");
        RequestBody requestBody = RequestBody.create(json, jsonType);

        Request request = new Request.Builder()
                .url("https://inventory.example/api/reservations")
                .header("Authorization", "Bearer " + token)
                .header("Idempotency-Key", idempotencyKey)
                .post(requestBody)
                .build();

        // try block closes Response even when parsing or status checks fail.
        try (Response response = client.newCall(request).execute()) {
            ResponseBody body = response.body();
            String payload = body == null ? "" : body.string();
            if (!response.isSuccessful()) {
                throw new IOException(
                        "Inventory HTTP " + response.code());
            }
            return payload;
        }
    }
}
~~~

In real applications, create `OkHttpClient` **once and share it** rather than instantiating a client per call. The example intentionally focuses on body management: pass validated business data, parse JSON into DTOs, handle individual statuses, and enforce idempotency per contract. Never log Bearer tokens or sensitive bodies. `response.body().string()` loads the full response into memory, so use it only when the API bounds JSON payload sizes reasonably.

Note that request `Content-Type` is usually derived from `RequestBody.contentType()`; `Accept: application/json` is separate metadata describing the expected response format and can be added explicitly to the request.

### 3.2. Request Bodies from Bytes, Files, and Multipart

| Data Source | How to Create Body | Risks / Notes |
| --- | --- | --- |
| UTF-8 string | `RequestBody.create(json, mediaType)` | Already in RAM; easy to resend if content is immutable |
| Byte array | `RequestBody.create(bytes, mediaType)` | Cap size to avoid excessive heap retention |
| File on disk | `RequestBody.create(file, mediaType)` | Can stream incrementally; file must remain present and stable while sending |
| Text form | `FormBody.Builder` | Produces `application/x-www-form-urlencoded`, URL-encoding names/values properly |
| File upload form | `MultipartBody.Builder` | Sets appropriate part headers/media types; guard against large files |
| Custom stream source | Subclass `RequestBody` and override `writeTo` | Clarify stream ownership, `contentLength`, `isOneShot`, and error handling |

Multipart file upload example:

~~~java
import java.io.File;
import okhttp3.MediaType;
import okhttp3.MultipartBody;
import okhttp3.RequestBody;

File attachment = new File("report.pdf");
RequestBody fileBody = RequestBody.create(
        attachment, MediaType.get("application/pdf"));

RequestBody multipart = new MultipartBody.Builder()
        .setType(MultipartBody.FORM)
        .addFormDataPart("orderId", "682")
        .addFormDataPart("attachment", attachment.getName(), fileBody)
        .build();
~~~

`attachment` in the example must point to a real file controlled by the application. Never allow users to freely specify arbitrary server file paths; always verify permissions and enforce size limits. For sensitive file data, define encryption and retention policies on both client and server.

## 4. Can a RequestBody Be Re-Sent?

This is the key distinction between a **repeatable body** and a **one-shot body**.

Suppose the application reads from a third-party socket and streams those bytes to the inventory service. Once those bytes are consumed, they cannot be read from the start simply by invoking `writeTo` a second time. Such a custom `RequestBody` should override `isOneShot()` to return `true` so OkHttp knows it cannot safely replay the body at the transport layer.

~~~java
// Conceptual illustration of a custom body backed by a single-read source.
// source is an InputStream supplied by the caller.
RequestBody oneShotBody = new RequestBody() {
    private boolean used;

    @Override
    public MediaType contentType() {
        return MediaType.get("application/octet-stream");
    }

    @Override
    public long contentLength() {
        return -1L; // Byte count unknown upfront.
    }

    @Override
    public boolean isOneShot() {
        return true;
    }

    @Override
    public void writeTo(okio.BufferedSink sink) throws IOException {
        if (used) {
            throw new IOException("Body source already consumed");
        }
        used = true;
        byte[] buffer = new byte[8192];
        int n;
        while ((n = source.read(buffer)) != -1) {
            sink.write(buffer, 0, n);
        }
    }
};
~~~

The snippet above is **conceptual code**, not a standalone class: `source` must be declared and owned in the enclosing scope; a body could also be accessed by multiple threads if misused, so real custom bodies need explicit state synchronization and source cleanup even if `writeTo` never starts. Prefer factory methods from strings, bytes, or files over custom streaming bodies whenever possible.

**`isOneShot() == true` does not solve business idempotency.** It prevents the client from replaying a body whose source is already spent, yet the server may still have processed part or all of the request before the connection dropped. For order creation or money transfers, use `Idempotency-Key` per server contract or query transaction status before re-issuing.

`isDuplex()` supports bidirectional interleaved request/response communication, typically useful only for custom protocols such as certain gRPC patterns. It requires HTTP/2; do not enable it for ordinary JSON uploads.

## 5. ResponseBody Is a Single-Use Stream Tied to Network Resources

Unlike `RequestBody` describing data **to be sent**, `ResponseBody` represents bytes **being received or waiting to be read**. For a network response, the body may be backed by an active socket; for a cached response, it may hold file resources. Therefore:

1. `ResponseBody` must be closed when no longer needed.
2. `ResponseBody` is inherently **one-shot**: it cannot be rewound and read a second time.
3. Most body APIs **do not eagerly buffer the whole response** when headers arrive; `source()`/`byteStream()` support streaming.
4. `string()` or `bytes()` **consumes the entire body** and closes it afterward; they can also consume large amounts of memory.

### 5.1. Reading Methods and Closing Responsibilities

| Usage | Reads Entire Body into RAM? | Closing Rule |
| --- | --- | --- |
| `response.body().string()` | Yes, builds a String | Consumes/closes body; still use `try (Response ...)` in case errors happen before reading |
| `response.body().bytes()` | Yes, builds a byte array | Same; avoid on large responses |
| `response.body().byteStream()` | Not necessarily; reads incrementally | Close stream or close `Response` in `finally`/try-with-resources |
| `response.body().source()` | Not necessarily; Okio `BufferedSource` | Close source or response when done |
| `response.body().charStream()` | Character Reader | Close reader or response when done |
| Only reading `response.code()` | Does not read body | **Still must close response** |
| Handing body to another thread | Depends on consumer | Transfer ownership explicitly; close **after consumer finishes** |

Closing `Response` closes its underlying body. There is no need to call `response.body().close()`, `source.close()`, and `response.close()` back-to-back just "to be extra sure"; a single clear ownership model is easier to verify.

> **Default rule for network responses: `try (Response response = call.execute()) { ... }`.** For callbacks, close inside `onResponse` or transfer ownership explicitly to the consumer.

### 5.2. You Cannot Read the Same Body Twice

~~~java
try (Response response = client.newCall(request).execute()) {
    ResponseBody body = response.body();
    if (body == null) {
        throw new IOException("Missing response body");
    }
    String first = body.string();
    // Wrong: calling body.string() again will not re-read the same data.
    // String second = body.string();
    System.out.println(first);
}
~~~

If you need both to log and parse JSON, read **once** into a size-bounded string and reuse that string in subsequent steps. For large responses, use streaming / a streaming JSON parser; log only controlled metadata such as status, route template, byte count, and redacted snippets.

**Never treat `Content-Length` as an absolute guarantee of body size.** The header may be missing, may not reflect decompressed size, or the actual body may truncate mid-transfer. For untrusted input, enforce a byte limit during reading.

## 6. Closing Response on Time with Synchronous `execute()`

`Call.execute()` blocks the calling thread until response headers arrive or an error occurs. **Receiving a Response does not mean the entire response body has been read**. Reading the body can take considerable time if the server dribbles data slowly or the payload is huge.

Safe resource management pattern:

~~~java
public String fetchStock(OkHttpClient client, Request request)
        throws IOException {
    try (Response response = client.newCall(request).execute()) {
        if (!response.isSuccessful()) {
            // Even when ignoring error body, try still closes Response.
            throw new IOException("Inventory HTTP " + response.code());
        }

        ResponseBody body = response.body();
        if (body == null) {
            throw new IOException("Response body is absent");
        }
        return body.string();
    }
}
~~~

If the body contains malformed JSON, the parser throws an exception, or status handling throws an error, `try-with-resources` still closes `Response`. In Java, this is the simplest way to avoid missing `close()` on error paths.

**When should the body be closed?** Once the code **owning the response** finishes reading it or decides no further content is needed. Do not close right after obtaining `InputStream` if downstream code still needs to read the stream. Do not wait for GC: garbage collection is not a reliable connection lifecycle mechanism.

### Anti-pattern: Reading Only Status Without Closing Response

~~~java
// WRONG: body/connection may remain open.
Response response = client.newCall(request).execute();
if (response.code() == 200) {
    return true;
}
return false;
~~~

Fixed version:

~~~java
try (Response response = client.newCall(request).execute()) {
    return response.code() == 200;
}
~~~

Closing an unread body may force OkHttp to **discard the connection** instead of reusing it, depending on protocol and transport state. That is still far better than leaking the body. For small, safe error bodies, you can drain them before closing if reuse matters; never read an untrusted body unboundedly just to save a socket.

## 7. Closing Response Inside `Callback.onResponse()` for `enqueue()`

`Call.enqueue(callback)` executes the request asynchronously via OkHttp's dispatcher. The callback has two branches to handle explicitly:

- `onResponse(Call, Response)`: an HTTP response was received. **The callback owns the Response** and must close it after processing. HTTP 404/429/503 still enter this branch because they are valid HTTP responses.
- `onFailure(Call, IOException)`: the call did not yield a complete deliverable response, e.g., due to timeout, DNS, TLS, socket reset, or cancellation. No `Response` is passed to this handler to close.

~~~java
import java.io.IOException;
import okhttp3.Call;
import okhttp3.Callback;
import okhttp3.OkHttpClient;
import okhttp3.Request;
import okhttp3.Response;
import okhttp3.ResponseBody;

public void fetchStockAsync(OkHttpClient client, Request request) {
    client.newCall(request).enqueue(new Callback() {
        @Override
        public void onFailure(Call call, IOException error) {
            // Report transport/cancellation error to application layer.
            reportFailure(error);
        }

        @Override
        public void onResponse(Call call, Response response) {
            // onResponse must handle closing even for 404/503.
            try (Response ignored = response) {
                ResponseBody body = response.body();
                if (body == null) {
                    reportFailure(new IOException("Missing response body"));
                    return;
                }

                String payload = body.string(); // Use only for small bodies.
                if (!response.isSuccessful()) {
                    reportHttpError(response.code());
                    return;
                }
                reportSuccess(payload);
            } catch (IOException error) {
                reportFailure(error);
            }
        }
    });
}
~~~

The example assumes `reportFailure`, `reportHttpError`, and `reportSuccess` are application methods; implement them so they never break the callback and always mask sensitive data. Reading `body.string()` inside the callback is convenient for small JSON; for large bodies or CPU-heavy parsing, hand off to a bounded worker executor or dedicated consumer.

### When Passing the Body to Another Thread, Who Closes It?

Do not do this:

~~~java
// WRONG: response closes before the worker uses the body.
try (Response response = obtainResponse()) {
    executor.execute(() -> parseStream(response.body().byteStream()));
}
~~~

Once execution exits `try`, the response is closed; the worker may encounter a closed stream or read failure. For asynchronous handoffs, **transfer ownership** to the worker, and have the worker close the response in its own `finally` or `try` block. If submission fails because the executor rejects the task, the handing-off side must close the response immediately to avoid a leak.

~~~java
// Illustrates transferring response ownership from callback to worker.
try {
    executor.execute(() -> {
        try (Response owned = response) {
            parseAndStore(owned.body().byteStream());
        } catch (IOException error) {
            reportFailure(error);
        }
    });
} catch (java.util.concurrent.RejectedExecutionException rejected) {
    response.close(); // Worker never accepted ownership.
    reportFailure(new IOException("Worker queue full", rejected));
}
~~~

This is an **illustrative snippet** assuming `response` has a body and `executor`, `parseAndStore`, and `reportFailure` exist. In production code, handle nullable bodies and unchecked exceptions properly; the worker must guarantee closing `response` even if the parser fails. Never share a single `ResponseBody` across multiple concurrent consumers without an explicit synchronization/tee mechanism.

## 8. Streaming Large Responses: Read Incrementally and Close in Scope

When downloading a 500 MB report, `body.bytes()` or `body.string()` can cause severe memory spikes. Use `byteStream()` or `source()` to consume incrementally with size and time bounds.

Java example downloading into a temporary file and publishing the target file only after completion:

~~~java
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import okhttp3.OkHttpClient;
import okhttp3.Request;
import okhttp3.Response;
import okhttp3.ResponseBody;

public void downloadReport(
        OkHttpClient client, Request request, Path destination)
        throws IOException {
    Path parent = destination.toAbsolutePath().getParent();
    Path temporary = Files.createTempFile(
            parent, "download-", ".part");
    long maxBytes = 100L * 1024L * 1024L; // Example: 100 MiB limit.

    try {
        try (Response response = client.newCall(request).execute()) {
            if (!response.isSuccessful()) {
                throw new IOException(
                        "Report HTTP " + response.code());
            }
            ResponseBody body = response.body();
            if (body == null) {
                throw new IOException("Missing response body");
            }

            try (InputStream input = body.byteStream();
                 OutputStream output = Files.newOutputStream(temporary)) {
                byte[] buffer = new byte[8192];
                long received = 0L;
                int n;
                while ((n = input.read(buffer)) != -1) {
                    received += n;
                    if (received > maxBytes) {
                        throw new IOException("Response exceeds size limit");
                    }
                    output.write(buffer, 0, n);
                }
            }
        }

        Files.move(temporary, destination,
                StandardCopyOption.REPLACE_EXISTING);
    } finally {
        Files.deleteIfExists(temporary); // Clean up partial file on error.
    }
}
~~~

The example assumes `destination` is a valid application-controlled path, its parent directory exists, and write permissions are granted. `Files.move` here does not guarantee atomicity on every filesystem; if atomic replacement is required, enforce policy and use `ATOMIC_MOVE` where supported. Add download limits matching actual requirements, verify checksums/media types, and account for disk space, quotas, and access permissions.

**Is it okay to close before reading the entire body?** It may prevent connection reuse, yet it is the right action when the user cancels, the body exceeds size limits, parsing fails, or no more data is needed. Attempting to drain an untrusted response solely to reuse a socket can enable resource-exhaustion attacks.

### Reading Strings, Charsets, and Compressed Data

`ResponseBody.string()` decodes bytes using the charset inferred from the body/content type or the library's default rule; do not assume every response is UTF-8 JSON just because servers normally return that. OkHttp can handle gzip transparently under appropriate settings; the decompressed size may vastly exceed wire bytes. Enforce limits on **actual bytes read**, even if the `Content-Length` header is small.

When previewing a short snippet for diagnostics, prefer a size-bounded peek mechanism (such as `Response.peekBody(maxByteCount)`) and always mask tokens, personal info, and sensitive content. Peeking also incurs read/buffering overhead and does not replace closing the original response.

## 9. Common Lifecycle Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Returning immediately after reading status | Body unclosed; connection pool loses reuse capability | Use `try (Response ...)` or `finally` |
| Calling `string()` twice | Second call no longer has the original stream | Read once, save bounded result |
| Returning `ResponseBody` outside a closed `try` | Caller receives an unreadable stream | Return parsed DTO/bytes or transfer ownership cleanly |
| Passing stream to worker while closing in callback | Worker fails reading a closed response | Close inside the worker upon completion |
| Callback skips closing body on 4xx/5xx | Leaks surge when upstream errors spike | Close on every branch of `onResponse` |
| Using `bytes()` for multi-GB files | Exhausts heap, causes OOM | Stream with buffers and byte limits |
| Creating a new `OkHttpClient` per call | Wastes pools, dispatchers, and sockets | Reuse client per application policy |
| Writing a custom `RequestBody` from a single-read stream while allowing replay | Retries may send empty or corrupted data | Implement `isOneShot()` accurately and manage source ownership |
| Logging full sensitive JSON bodies | Leaks tokens/customer data, consumes RAM | Log route/status/size; redact or bound samples |
| Cancelling a call and blindly retrying POST | May cause duplicate side effects | Use idempotency/reconciliation before resending |

Remember a simple check: **whenever a method receives a `Response`, where is it guaranteed that `close()` runs despite exceptions, early returns, cancellation, or parse errors?**

## 10. How HTTP Errors, I/O Errors, and Timeouts Affect the Body

`Response.isSuccessful()` denotes a 2xx status; it does not replace JSON validation or business invariants. In OkHttp:

| Scenario | What Code Receives | Action on Body |
| --- | --- | --- |
| 200/201 with valid JSON | `Response` from `execute`/`onResponse` | Read/parse and close |
| 204 No Content | `Response` without meaningful payload | Do not attempt JSON parsing; close |
| 400/401/409/429/503 | `Response` with error status | Read error body if needed within bounds; always close |
| DNS/TLS/connect failure | `IOException` or `onFailure`, no `Response` | No response body to close; manage request-side resources |
| Server reset mid-body read | `IOException` while reading stream | `finally`/try closes response and temp files |
| Task cancelled | `Call.cancel()`, callback may report failure | Close response if owned; treat server state as uncertain |
| JSON parsing throws exception | May have received 200 | Still close response; report `InvalidResponse` |

### Related Timeout Types

| Timeout | Set on OkHttpClient | Primarily Protects |
| --- | --- | --- |
| `connectTimeout` | Builder | Time to open TCP connection |
| `readTimeout` | Builder | Wait time during a single network read |
| `writeTimeout` | Builder | Wait time during a single network write |
| `callTimeout` | Builder or call where supported | Time limit for the **entire call** end-to-end, including OkHttp redirects/retries |

In OkHttp, `Call.execute()` returns the response once headers arrive; if the app holds `ResponseBody.byteStream()` open for a long time, reading the body still falls under the call lifecycle and timeout mechanisms apply. Note that `callTimeout` on one call does not cover **multiple separate calls** created by application retry loops, nor business work after the body is processed; enforce an end-to-end deadline at the gateway.

**Cancelling a call does not reliably cancel server-side transactions.** If the server committed a POST but the response failed to arrive, the application still does not know whether the reservation succeeded. When retrying, the contract must support an idempotency key or status lookup/reconciliation.

## 11. Retries, Redirects, and Side-Effecting Request Bodies

OkHttp performs certain connection recoveries, follows redirects, and handles authentication challenges depending on configuration, request type, and body. Never equate these with a business retry policy.

Regarding bodies:

- **Repeatable body** (bytes, immutable string, intact file) can replay its bytes when transport allows, yet **does not guarantee business safety** if the server already mutated state.
- **One-shot body** cannot accurately replay after consumption and must be marked `isOneShot()` or redesigned; if retried, construct a fresh source/body per policy.
- **Duplex body** has special semantics and is not reused like ordinary bodies.
- With `Idempotency-Key`, reuse the same key for the same operation across attempts only when the target API explicitly guarantees idempotency and documents the key retention window.

~~~text
POST /reservations -> request body fully sent
   |
   +-- Server commits reservation
   |
   +-- TCP reset before response
   |
   v
Client does not know outcome
   |
   +-- Contract supports idempotency? -> Resend same key within limits
   |
   +-- No? -> Query status / reconcile before creating a new request
~~~

In production systems, enforce max attempts, capped exponential backoff, jitter, valid `Retry-After`, circuit breakers/bulkheads where needed, and business deadlines. Retries can amplify load on upstreams when connection pools and dispatchers are already saturated.

## 12. Observing and Testing Body Lifecycles

Measure both the **body-sending phase** and the **body-reading phase**, not merely time-to-headers. A request that receives headers quickly yet spends 20 seconds reading the body is still an operational problem.

| Signal | Question It Answers |
| --- | --- |
| In-flight requests / dispatcher queued calls | Are too many concurrent calls being issued? |
| Request body bytes, upload duration | Are uploads slow or being rewritten repeatedly? |
| Response body bytes, download duration | Are payloads large or is the server dribbling bytes slowly? |
| Timeout by phase | Is the bottleneck connect, read, or write? |
| Connection reuse / new connections, pool size | Are many bodies closing early or leaking? |
| Status / error groups, retry attempts | Do 5xx spikes trigger a surge in leaks? |
| Parse/validation errors | Is HTTP 2xx returning data that violates the contract? |

OkHttp provides `EventListener` to observe call milestones, including execution duration and send/receive phases matching your library version. Never record credentials or raw bodies in traces/logs; log service name, method, route template, status, duration, and controlled correlation IDs.

### Test Matrix

| Test Case | How to Simulate | Expectation |
| --- | --- | --- |
| 200 JSON | Mock server returns valid JSON | Body read once; response closed |
| 204 | Returns status without body | Not parsed as JSON; response closed |
| 400/503 with body | Server returns error JSON | Error body handled within limits and closed |
| Early return after reading status | Error body skipped | `try-with-resources` still closes response |
| Long slow body | Delay between chunks | Read/call timeouts trigger; no leaks |
| Mid-response drop | Server closes socket after partial body | IOException raised; stream, temp file, and response closed |
| Oversized body | Payload exceeds maxBytes | Read aborted safely, temp file deleted, no heap spike |
| Callback `onResponse` throws error | Simulate parser exception | Response still closed on all branches |
| Worker queue full | Executor rejects callback handoff | Response closed in callback when handoff fails |
| 100 concurrent calls | Upstream delay and load cap | No unbounded growth in pending connections/dispatcher items |
| One-shot upload hits reset | Cut socket while sending | Body not wrongly replayed; outcome reported as unknown |
| POST commits then drops response | Server commits then disconnects | No duplicate reservation when app decides retry |
| Cancelled call | Cancel mid-download | No held response/file/socket; cancellation classified |

### Practicing with MockWebServer

OkHttp provides **MockWebServer** to run a local HTTP server and control responses, delays, headers, bodies, and inspect incoming requests. Packages and APIs vary by version: for instance, OkHttp 4.x commonly uses `okhttp3.mockwebserver.MockWebServer`, while OkHttp 5.x provides the `mockwebserver3` module. When writing tests, match the exact artifact and imports of your dependency.

A minimal test flow:

1. Create a mock server and enqueue a 200 response with short JSON.
2. Create a shared `OkHttpClient` with requests pointing to the mock URL.
3. Run `execute` inside `try (Response response = ...)`; verify status and body.
4. Exercise 503, 204, and parser-exception paths; verify the response still closes.
5. Add slow responses, socket resets, and large bodies; check call counts, timeouts, and cleanup.
6. For POST, verify the actual transmitted request body and idempotency key, then simulate server commit with lost response.

**Note:** unit tests checking only that code calls `close()` are insufficient to prove leak freedom. Combine them with integration tests over real HTTP transport, concurrent requests, and pool/dispatcher metrics during load tests.

## 13. Comprehensive Exercise: Resource-Safe ReservationGateway

Build a `ReservationGateway` with two methods:

- `reserve(orderId, sku, quantity)`: POST JSON using a repeatable `RequestBody` along with an `Idempotency-Key` from the business contract.
- `downloadReservationReport(reportId, destination)`: GET a large response, streaming into a temporary file with a size limit.

**Requirements:**

1. Reuse `OkHttpClient` across the application lifecycle, creating a new `Call` for each execution.
2. Set `Content-Type` matching the body, protect tokens and correlation IDs in headers, and validate the target host.
3. Handle `Response` via `try-with-resources` synchronously, and via clear ownership during async callbacks/handoffs.
4. Classify HTTP 200/201/204, 400/401/409/429/503, and I/O errors; do not treat every non-2xx response as a connection error.
5. When reading large responses, never use `string()`/`bytes()`; enforce byte limits and delete partial files on error/cancellation.
6. For bodies sourced from single-read streams, mark `isOneShot()` and test transport replay scenarios.
7. Design timeouts and end-to-end deadlines; never retry an unknown-outcome POST without idempotency/reconciliation.
8. Test with MockWebServer and concurrent requests to uncover leaks, dispatcher bottlenecks, or pool exhaustion.

| Test | Status / Error | Actual Bytes Received | Body Closed? | Business Outcome | Notes |
| --- | --- | ---: | --- | --- | --- |
| Successful POST | *(measure)* | *(measure)* | *(verify)* | *(fill)* | *(fill)* |
| POST lost response | *(measure)* | *(measure)* | *(verify)* | *(fill)* | *(fill)* |
| Completed download | *(measure)* | *(measure)* | *(verify)* | *(fill)* | *(fill)* |
| Truncated download | *(measure)* | *(measure)* | *(verify)* | *(fill)* | *(fill)* |
| Worker rejects response | *(measure)* | *(measure)* | *(verify)* | *(fill)* | *(fill)* |

**Completion criteria:** learners demonstrate that every body has a single clear owner, responses are read at most once, `close()` is never skipped across success/error/cancellation branches, large payloads do not spike heap memory, and side-effecting operations are never replayed when outcomes are unknown.

### Self-Check Questions

1. How do `RequestBody` and `ResponseBody` differ in data ownership and replayability?
2. Why does calling `response.code()` not release connection resources automatically?
3. Once `ResponseBody.string()` has read the full body, can you call `string()` again to log it?
4. Why is placing `Response` in `try-with-resources` safer than calling `close()` at the end of a method?
5. Under `enqueue()`, if `onResponse` receives 503, must the body still be closed?
6. When passing `byteStream()` to a worker thread, should the callback or the worker close the response?
7. What does `isOneShot()` protect against, and why does it not replace idempotency?
8. Why is `Content-Length` not a reliable limit for decompressed data?
9. When cancelling a call after the POST request body has been fully sent, can you be sure the server did not commit?
10. Why should tests inspect pool/dispatcher pending counts in addition to asserting status codes?

## 14. References

- [OkHttp — Project Home and Basics](https://okhttp.org/): `OkHttpClient`, `Request`, `Call`, and `Response` objects, body reading/closing behavior.
- [OkHttp ResponseBody API and Body Closing Rules](https://javadoc.io/static/com.squareup.okhttp3/okhttp/3.14.9/okhttp3/ResponseBody.html): closing responsibilities, one-shot nature, and memory notes (3.x docs; core principles remain valid).
- [OkHttp RequestBody API](https://javadoc.io/static/com.squareup.okhttp3/okhttp/3.14.9/okhttp3/RequestBody.html): `contentLength`, `writeTo`, `isOneShot`, and `isDuplex` (verify against your version).
- [OkHttp — Source Code and Releases](https://github.com/square/okhttp): verify APIs, MockWebServer, and changes between OkHttp 4.x/5.x.

To avoid overload or package mismatches, pin your project's OkHttp version and consult the corresponding documentation. Especially when upgrading from OkHttp 4 to 5, verify JVM/Android dependency setups, MockWebServer constructors/imports, and Java/Kotlin interop.
