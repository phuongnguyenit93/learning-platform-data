# Closing Response Bodies and Releasing Connections on Both Success and Error Branches

A pooled HTTP client does not automatically guarantee a connection is **returned to the pool** as soon as the application receives a status code. If a `ResponseBody` still holds a data stream that is not fully read, closed, or cancelled properly, the connection or HTTP stream can stay occupied. The bug often stays hidden at low traffic: every 200 unit test passes, yet when the target service continuously returns 503s, active connections climb, requests queue on the pool, and the system suffers cascading timeouts.

In the **Connections and Pooling** chapter of the **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT** module, this lesson focuses on one engineering commitment: **for every HTTP response handed to the application, there must be a clear body-termination path across success, HTTP error, parse error, early return, and cancellation branches**. Only then can connections be reused or closed promptly. This topic ties directly into URI/header/method/response design, authentication, timeouts, retries, observability, and testing abnormal network errors using JDK `HttpClient`, Apache HttpClient 5, OkHttp, and Spring `RestClient`/`WebClient`.

> **Rule of thumb:** *Receiving a response* is not synonymous with *consuming the response body*. **Releasing resources** and **reusing that exact connection** are two different outcomes.

Examples are written in Java 17+ with common APIs from each library; check your pinned dependency versions. All `.example` domains are for instructional purposes only.

## 1. Scenario: 503 errors exhaust the connection pool

The Orders application calls the Inventory service:

~~~http
GET /api/stocks?sku=SKU-42 HTTP/1.1
Host: inventory.example
Accept: application/json
Authorization: Bearer <access-token>
~~~

During peak traffic, the server frequently replies:

~~~http
HTTP/1.1 503 Service Unavailable
Content-Type: application/json
Content-Length: 83

{"error":"OVERLOADED","message":"Inventory service is temporarily unavailable"}
~~~

A developer handles statuses with this pattern:

~~~java
// ANTI-PATTERN, conceptual example:
Response response = httpClient.execute(request);
if (response.code() >= 400) {
    throw new InventoryUnavailableException("HTTP " + response.code());
}
return parse(response.body());
~~~

On the 503 branch, the code **throws an exception before reading or closing the body**. If that is a streaming response backed by a socket or pool, the resource may never be returned; new requests wait indefinitely even though the server only sent a tiny error body. Even the 200 branch is unsafe if `parse(...)` throws an exception without a `finally` block.

Operational symptoms:

- `leased`/`active` connection metrics rise while successful throughput drops.
- Many threads wait on `connectionRequestTimeout` or reactive requests wait on `pendingAcquireTimeout`.
- Spikes in 4xx/5xx amplify the likelihood of unclosed bodies; outages worsen just when the upstream is already degraded.
- After a few minutes, pool saturation triggers 502/503/timeouts in the **calling application** even though DNS/TCP remain healthy.
- Restarting the application temporarily clears symptoms because a fresh connection pool is created—not because the bug was fixed.

## 2. Lifecycle of a connection from the pool

HTTP/1.1 commonly supports keep-alive to send multiple sequential HTTP requests over one TCP connection. Pools retain valid connections to reduce TCP/TLS handshake costs. Simplified lifecycle:

~~~mermaid
flowchart TD
    A["App invokes HTTP client"] --> B["Pool leases / opens connection"]
    B --> C["Send request, receive response headers"]
    C --> D["App owns response body"]
    D --> E{"Body handling finishes cleanly?"}
    E -->|"Fully read + keep-alive eligible"| F["Connection may return to pool"]
    E -->|"Closed early / network error / unsafe protocol"| G["Close connection or cancel stream"]
    E -->|"Body neglected"| H["Connection / stream stays held"]
    F --> I["Next call may reuse"]
    G --> J["Next call creates/leases another connection"]
    H --> K["Pool starved, pending/timeouts"]
~~~

**Note:** this diagram is a mental model for one logical exchange. Under HTTP/2, multiple request/response streams can share one connection, so releasing one response stream **does not equate** to closing the entire TCP connection.

### 2.1. Three easily confused states

| Term | Exact meaning | Are they synonymous? |
| --- | --- | --- |
| **Reading body to EOF** | Consumer received all protocol bytes, or body is empty | Often improves reuse likelihood, yet does not guarantee the socket is healthy |
| **Closing body/response** | Ending resource ownership; discarding unread bytes if needed | Mandatory even when not reading; may cause the connection to be discarded |
| **Connection reuse** | Another HTTP request can use a connection surviving the prior exchange | Depends on protocol, server, transport, socket health, and pool policy |

If unread body data remains and the application simply calls `close()`, the client may try draining a bounded remainder, cancel an HTTP/2 stream, or close the HTTP/1.1 socket outright. That choice is an **implementation detail**—never claim "`close()` always returns a live socket to the pool."

### 2.2. Boundary between body and connection

A pooled connection can only be reused when the transport is certain the previous response was processed to its exact boundary, leaving no leftover bytes to bleed into the next response. In HTTP/1.1, if an app abandons reading halfway through a body and continues on the same socket, remaining bytes would be misread as the next request's response—something the transport must never allow.

Therefore:

- When a body is small and trusted, **reading it completely** helps preserve keep-alive.
- When the body is unneeded, oversized, or untrusted, **closing immediately** is right; accept discarding one connection if necessary.
- When a protocol/socket error occurs or the server sends `Connection: close`, do not expect reuse.
- With HTTP/2, cancelling a stream can preserve the connection for sibling streams if transport and protocol remain healthy.

## 3. "Read completely vs. close" by body type

Not every HTTP client API hands the same body representation to callers:

| How response is received | Body in application | Responsibility |
| --- | --- | --- |
| JDK `BodyHandlers.ofString()` | `String` already collected before `send` completes | Internal handler consumes body; no stream returned for caller to close |
| JDK `BodyHandlers.ofInputStream()` | `InputStream` potentially holding live network data | Caller **must** read to EOF or close |
| JDK `BodyHandlers.ofLines()` | `Stream<String>` tied to response | Caller must consume/close stream properly |
| Apache HC5 response-handler `execute(...)` | DTO/value returned by handler | Client manages consuming entity and releasing per handler contract |
| Apache HC5 manual response | `ClassicHttpResponse`/`HttpEntity` | Caller scopes closing response/entity properly |
| OkHttp `Call.execute()` | `Response`/`ResponseBody` | Caller closes `Response` regardless of status |
| OkHttp `Callback.onResponse()` | `Response` handed into callback | Callback or delegated owner must close |
| Spring `RestClient.retrieve().body(Dto.class)` | Decoded DTO | Spring manages response; caller receives no stream to close manually |
| Spring `RestClient.exchange(callback)` | `ClientHttpResponse` inside callback | By default response closes after callback; never leak unconsumed stream outside scope |
| Spring `WebClient.retrieve().bodyToMono(...)` | Reactive Publisher | Framework manages response in chain; uphold subscription/cancellation contracts |
| Spring `WebClient.exchangeToMono(...)` | `ClientResponse` inside callback | Unconsumed body is inspected/released when callback Publisher completes |
| Raw `DataBuffer`/custom stream | Low-level data owned by code | Follow API ownership and release rules, including cancel/discard |

The common rule is: **whoever receives an open resource must ensure it completes/closes or cleanly transfers ownership**. Never manually close objects managed by a framework while still trying to use them elsewhere.

## 4. Closing on every branch: ownership map

A single call has at least six termination paths:

~~~mermaid
flowchart TD
    A["execute / onResponse returns response"] --> B{"Processing outcome?"}
    B --> C["2xx and decode succeeds"]
    B --> D["4xx/5xx: early throw/return"]
    B --> E["Body violates schema / parse error"]
    B --> F["Response body too large"]
    B --> G["Network reset mid-read"]
    B --> H["Caller cancels/times out after headers"]
    C --> Z["finally / try-with-resources / scoped release"]
    D --> Z
    E --> Z
    F --> Z
    G --> Z
    H --> Z
    Z --> Y["Pool reuses if safe; otherwise close/discard"]
~~~

| Path | Response in hand? | Required action |
| --- | --- | --- |
| Success 200/201 | Yes | Read/parse completely, close per API |
| 204 or empty response | May have empty/absent body | Still complete/close response per API |
| HTTP 400/401/404/409/429/503 | Yes | Read bounded error body if needed; **always close** |
| Parser throws exception | Yes | `finally`/try closes response or stream |
| Download exceeds limit | Yes | Cancel/close immediately; never drain endlessly to save a socket |
| Network drops mid-body | Response may already exist | Close owned scope, delete temp file |
| Connect/DNS/TLS fails pre-response | No | No response to close; transport cleans internal resources |
| Async callback handoff rejected | Yes if callback received it | Handing-off side must close immediately |

Safe logical pattern for imperative HTTP clients:

~~~java
// Conceptual pseudocode, library-agnostic.
Response response = null;
try {
    response = execute(request);
    checkStatus(response);       // May throw HTTP error.
    return parseBody(response);  // May throw decode error.
} finally {
    if (response != null) {
        response.close();        // Regardless of 2xx, 4xx, 5xx, or parser error.
    }
}
~~~

In production code, prefer **try-with-resources** when the response/stream implements `AutoCloseable`. Avoid letting exceptions from `close()` mask the primary error; Java try-with-resources preserves close failures as suppressed exceptions.

## 5. JDK HttpClient: difference between ofString and ofInputStream

In `java.net.http.HttpClient`, `HttpResponse.BodyHandler<T>` determines when the caller receives a result and who owns the body.

### 5.1. ofString: body consumed before returning result

~~~java
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

HttpClient client = HttpClient.newBuilder()
        .connectTimeout(Duration.ofSeconds(2))
        .build();

HttpRequest request = HttpRequest.newBuilder()
        .uri(URI.create("https://inventory.example/api/stocks?sku=SKU-42"))
        .timeout(Duration.ofSeconds(5))
        .GET()
        .build();

HttpResponse<String> response = client.send(
        request, HttpResponse.BodyHandlers.ofString());

if (response.statusCode() != 200) {
    throw new IOException("Inventory HTTP " + response.statusCode());
}

String json = response.body(); // No live network stream left for caller to close.
~~~

`ofString()` consumes the body via an internal subscriber before `send()` returns. No `response.close()` is needed (and `HttpResponse<T>` is not `AutoCloseable`). **However**, this holds the entire body in memory—even an unusually huge HTTP 503 error payload. For APIs without strict size bounds, choose a bounded streaming strategy.

### 5.2. ofInputStream: caller receives an open stream

~~~java
import java.io.InputStream;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;

HttpResponse<InputStream> response = client.send(
        request, HttpResponse.BodyHandlers.ofInputStream());

// Status/headers arrived; body may still be streaming over the network.
try (InputStream body = response.body()) {
    if (response.statusCode() != 200) {
        throw new IOException("Inventory HTTP " + response.statusCode());
    }

    byte[] limited = body.readNBytes(64 * 1024 + 1);
    if (limited.length > 64 * 1024) {
        throw new IOException("Inventory response exceeds 64 KiB");
    }
    String json = new String(limited, StandardCharsets.UTF_8);
    // Parse JSON / validate inside this try scope.
}
~~~

If `statusCode() != 200`, the exception still triggers `InputStream.close()`. When reading partially and exceeding the cap, `try` also closes the stream. **Per the JDK API**, callers must read to EOF or call `close()` to release exchange resources; closing prior to EOF **may cause the HTTP connection to be closed instead of reused**. That is acceptable because preventing leaks and avoiding untrusted data takes priority.

### 5.3. ofLines and data-producing streams

~~~java
HttpResponse<java.util.stream.Stream<String>> response =
        client.send(request, HttpResponse.BodyHandlers.ofLines());

try (java.util.stream.Stream<String> lines = response.body()) {
    lines.limit(100).forEach(System.out::println);
}
~~~

`Stream.limit(100)` can stop reading before EOF. Closing the stream is therefore essential; whether the socket is reused depends on the transport. Be careful never to pass `Stream<String>` outside the `try` block to use later: it will already be closed.

### 5.4. sendAsync and custom BodySubscriber

`sendAsync(..., BodyHandlers.ofString())` completes `CompletableFuture<HttpResponse<String>>` once the subscriber has received the body; body-reading resources are managed by the internal handler. With `BodyHandlers.ofInputStream()`, the future can complete after headers arrive and hand an open `InputStream` to the caller:

~~~java
client.sendAsync(request, HttpResponse.BodyHandlers.ofInputStream())
        .thenApply(response -> {
            try (InputStream body = response.body()) {
                // Read and parse in this callback, always closing body.
                return body.readNBytes(64 * 1024);
            } catch (IOException ex) {
                throw new java.util.concurrent.CompletionException(ex);
            }
        });
~~~

This illustrates **ownership**, not a recommendation to do blocking stream I/O inside an arbitrary `thenApply`. `CompletableFuture` callbacks may execute on HTTP client/executor threads; if reading or parsing is slow, offload work to a bounded executor and handle cancellation, rejected tasks, and cleanup properly. If a future is cancelled after the response already handed out a stream, cancellation does not absolve the code of closing the stream it received.

With custom `BodySubscriber`/`Flow.Publisher`, the subscription must request data until `onComplete`/`onError` or **cancel** to finish the resource lifecycle. Never create a `Publisher` and forget to subscribe or cancel.

## 6. Apache HttpClient 5 Classic: prefer response handlers

In Apache HttpClient 5 Classic, the cleanest way to avoid neglecting an entity is the `CloseableHttpClient.execute(request, responseHandler)` overload. Its contract requires the HTTP client to **consume the entity and release the connection** once the handler finishes, even if the handler throws an exception. Apache documentation recommends response handlers for standard calls.

### 6.1. Response handler example

~~~java
import java.io.IOException;
import java.io.InputStream;
import java.nio.charset.StandardCharsets;
import org.apache.hc.client5.http.classic.methods.HttpGet;
import org.apache.hc.client5.http.impl.classic.CloseableHttpClient;
import org.apache.hc.client5.http.impl.classic.HttpClients;
import org.apache.hc.core5.http.HttpEntity;

// Create client/connection manager once per application.
CloseableHttpClient apacheClient = HttpClients.createDefault();
HttpGet request = new HttpGet(
        "https://inventory.example/api/stocks?sku=SKU-42");

String json = apacheClient.execute(request, response -> {
    int status = response.getCode();
    if (status != 200) {
        // Handler API remains responsible for entity/connection cleanup.
        throw new IOException("Inventory HTTP " + status);
    }

    HttpEntity entity = response.getEntity();
    if (entity == null) {
        throw new IOException("Missing response entity");
    }

    // Example API accepts JSON <= 64 KiB only.
    try (InputStream input = entity.getContent()) {
        byte[] data = input.readNBytes(64 * 1024 + 1);
        if (data.length > 64 * 1024) {
            throw new IOException("Inventory body too large");
        }
        return new String(data, StandardCharsets.UTF_8);
    }
});
~~~

In real applications, do not close `apacheClient` after each request: share it across the gateway lifecycle and close at application shutdown. If a response body is huge or malicious, a response handler path might attempt to **consume the remaining entity** to salvage the connection when the handler throws. When deciding **not** to read an untrusted body, consider manual response handling/early closing depending on implementation/version to avoid draining endlessly just to reuse a socket. Set network timeouts and body limits at appropriate layers.

### 6.2. Manual response: caller owns resources explicitly

When special streaming handling is required, `executeOpen(...)` returns a response that must be closed:

~~~java
import java.io.InputStream;
import org.apache.hc.core5.http.ClassicHttpResponse;

HttpGet request = new HttpGet(
        "https://inventory.example/api/reports/daily");

try (ClassicHttpResponse response =
         apacheClient.executeOpen(null, request, null)) {

    if (response.getCode() != 200) {
        throw new IOException("Report HTTP " + response.getCode());
    }
    if (response.getEntity() == null) {
        throw new IOException("Missing report entity");
    }

    try (InputStream input = response.getEntity().getContent()) {
        // Copy to temporary file in chunks with byte limits.
        copyBounded(input, temporaryOutput);
    }
}
~~~

`copyBounded(...)` and `temporaryOutput` are illustrative application-defined helpers. The key is that **error HTTP branches also close the response** via try-with-resources. If a body is read only partway and closed, the pool can discard that connection; there is no reason to hold streams open solely to optimize reuse.

**Never leak `InputStream` out of the response scope**:

~~~java
// ANTI-PATTERN: response closes before caller reads stream.
InputStream openReport() throws IOException {
    try (ClassicHttpResponse response =
             apacheClient.executeOpen(null, request, null)) {
        return response.getEntity().getContent();
    }
}
~~~

Return processed DTOs/bytes, or explicitly transfer **ownership of the full resource** (the response) to the consumer with clear ownership contracts. If returning a raw stream, build a `Closeable` wrapper managing the response and ensure the consumer always closes it.

## 7. OkHttp: `Response.close()` in `execute` and `enqueue`

OkHttp manages its pool/dispatcher on `OkHttpClient`. Each `Call` executes once; a network `ResponseBody` is a one-shot source that can hold sockets or cache files. **The caller must close the response once received**, whether status is 2xx or 4xx/5xx.

### 7.1. Synchronous `execute`

~~~java
import java.io.IOException;
import okhttp3.OkHttpClient;
import okhttp3.Request;
import okhttp3.Response;
import okhttp3.ResponseBody;

public String getStock(OkHttpClient client, Request request)
        throws IOException {
    try (Response response = client.newCall(request).execute()) {
        if (!response.isSuccessful()) {
            // Skip parsing error body, yet response is still closed.
            throw new IOException("Inventory HTTP " + response.code());
        }

        ResponseBody body = response.body();
        if (body == null) {
            throw new IOException("Inventory body missing");
        }
        return body.string(); // Only for small/bounded JSON responses.
    }
}
~~~

`body.string()` reads the entire body into memory and closes the source on success; `try (Response ...)` remains vital for error statuses, missing bodies, parser exceptions, or early returns. For large bodies, use `body.byteStream()`/`body.source()` and process chunks within the same scope.

### 7.2. Asynchronous `enqueue`

~~~java
import okhttp3.Call;
import okhttp3.Callback;

client.newCall(request).enqueue(new Callback() {
    @Override
    public void onFailure(Call call, IOException error) {
        // No Response was handed over on this branch.
        notifyFailure(error);
    }

    @Override
    public void onResponse(Call call, Response response) {
        // HTTP 503 still enters onResponse, not onFailure.
        try (Response owned = response) {
            if (!response.isSuccessful()) {
                notifyHttpError(response.code());
                return;
            }
            ResponseBody body = response.body();
            if (body == null) {
                notifyFailure(new IOException("Missing body"));
                return;
            }
            notifySuccess(body.string());
        } catch (IOException error) {
            notifyFailure(error);
        }
    }
});
~~~

`notifyFailure`, `notifyHttpError`, and `notifySuccess` represent application callbacks; implement them so they never log sensitive tokens/bodies or throw errors that break cleanup. Because `response` sits in try-with-resources, it still closes if an application callback throws a runtime exception in scope.

### 7.3. Async handoff must transfer ownership, not just `InputStream`

A very common mistake:

~~~java
// WRONG: worker receives stream after callback already closed response.
try (Response response = getResponseSomehow()) {
    InputStream body = response.body().byteStream();
    executor.execute(() -> saveToDisk(body));
}
~~~

Fix this by **transferring ownership of the entire response** to the worker. If the executor rejects the task, the callback must still close it:

~~~java
// Illustrating onResponse(...) when worker is permitted to own response.
try {
    executor.execute(() -> {
        try (Response owned = response) {
            ResponseBody body = owned.body();
            if (body == null) {
                throw new IOException("Missing body");
            }
            saveToDisk(body.byteStream());
        } catch (IOException error) {
            notifyFailure(error);
        }
    });
} catch (java.util.concurrent.RejectedExecutionException rejected) {
    response.close(); // No worker accepted ownership.
    notifyFailure(new IOException("No worker capacity", rejected));
}
~~~

`executor`, `response`, and `saveToDisk` must be declared in the corresponding callback/application context. Production code must also handle unchecked exceptions in the worker per policy. Never hand one `ResponseBody` to multiple concurrent consumers; transfer ownership **once**.

### 7.4. Connection reuse differs from closing

With OkHttp, calling `response.close()` on an unread body **does not guarantee** immediate socket reuse. OkHttp may try draining a small bounded amount or close the socket under HTTP/1.1 state, while HTTP/2 can cancel the stream. Applications do not need—and should not try—to game the pool by holding responses open.

## 8. Spring RestClient and RestTemplate: cases where the framework already closes

Spring provides `RestClient` (fluent, synchronous) and `RestTemplate` (template, synchronous). With normal DTO-decoding APIs, Spring manages the response lifecycle within a single call; the application receives a **DTO/`ResponseEntity<T>`**, not a raw socket stream.

### 8.1. `retrieve()` and HTTP error cases

~~~java
import org.springframework.web.client.RestClient;

RestClient client = RestClient.builder()
        .baseUrl("https://inventory.example")
        .build();

StockDto stock = client.get()
        .uri("/api/stocks/{sku}", "SKU-42")
        .retrieve()
        .body(StockDto.class);
~~~

With default `retrieve()`, 4xx/5xx responses go through status handlers/error exceptions; Spring manages the response/body. **There is no need to hunt for `close()` on a DTO.** When only status and headers are needed without a body, use purpose-built APIs like `retrieve().toBodilessEntity()` rather than holding raw bodies.

Do not write custom `onStatus` handlers that extract a stream from `ClientHttpResponse` and return it outward. If an error payload is needed, bound its size and decode it inside the framework-managed scope. Never turn every 503 into an "out of stock" DTO to hide upstream failures.

### 8.2. `RestClient.exchange()` closes response after callback

~~~java
import java.io.InputStream;
import java.nio.charset.StandardCharsets;
import org.springframework.http.HttpStatus;

String result = client.get()
        .uri("/api/stocks/{sku}", "SKU-42")
        .exchange((request, response) -> {
            if (response.getStatusCode() != HttpStatus.OK) {
                throw new IOException(
                        "Inventory HTTP " + response.getStatusCode().value());
            }
            try (InputStream input = response.getBody()) {
                byte[] limited = input.readNBytes(64 * 1024 + 1);
                if (limited.length > 64 * 1024) {
                    throw new IOException("Body too large");
                }
                return new String(limited, StandardCharsets.UTF_8);
            }
        });
~~~

In Spring Framework 6.1/6.2, `exchange(exchangeFunction)` closes the response once the callback runs (per Javadoc). Versions offering `exchange(exchangeFunction, boolean close)` make **the caller responsible for closing the response** when `close = false`—use that only when ownership design genuinely demands it. To keep code easy to audit, prefer the default auto-closing overload and **finish reading inside the callback**. If a callback returns an unconsumed `InputStream`, the stream may already be closed when the caller tries to read it.

### 8.3. `RestTemplate.execute()` with `ResponseExtractor`

`RestTemplate.execute(..., ResponseExtractor<T>)` likewise scopes response management to the method call. `ResponseExtractor` does not need to close the underlying response itself, yet must **never return a stream tied to the closed response**:

~~~java
import org.springframework.http.HttpMethod;
import org.springframework.web.client.RestTemplate;

RestTemplate template = new RestTemplate();
byte[] reportHeader = template.execute(
        "https://inventory.example/api/reports/daily",
        HttpMethod.GET,
        null,
        response -> {
            if (!response.getStatusCode().is2xxSuccessful()) {
                throw new IOException("Report HTTP error");
            }
            // Copy needed data inside callback.
            return response.getBody().readNBytes(4096);
        });
~~~

When calling `getForObject`/`getForEntity` for DTOs, cleanup responsibility stays inside Spring's HTTP execution and converters. With custom `ResponseExtractor`s, callers must never continue reading raw `response.getBody()` after `execute` returns.

### 8.4. Spring does not replace the HTTP engine's pool

`RestClient` and `RestTemplate` delegate to `ClientHttpRequestFactory`; JDK, Apache HC5, or another underlying transport determines socket reuse and closure. If the app uses a singleton client with a pool, you still must configure lease timeouts, connect/read timeouts, and shutdown lifecycles for the client/connection manager. The framework **closing responses in scope** does not automatically give you quotas, deadlines, or backpressure.

## 9. Spring WebClient: releasing bodies via reactive lifecycles

`WebClient` is non-blocking by default when paired with Reactor Netty. Resources live inside Publishers/subscriptions and `ClientResponse`/data buffers. Reactive callback constraints look different from `try (Response ...)`, yet the principle stays identical: **every received response must have a path to completion, release, or cancellation**.

### 9.1. `retrieve()` consumes body into DTO

~~~java
import reactor.core.publisher.Mono;
import org.springframework.web.reactive.function.client.WebClient;

WebClient client = WebClient.builder()
        .baseUrl("https://inventory.example")
        .build();

Mono<StockDto> stock = client.get()
        .uri("/api/stocks/{sku}", "SKU-42")
        .retrieve()
        .bodyToMono(StockDto.class);
~~~

The `WebClient`/codec layer manages resources across the reactive pipeline once subscribed and data is consumed/decoded properly. For 4xx/5xx statuses, `retrieve()` emits an error signal by default instead of a success DTO; error bodies are handled along the framework's error path. Never fire-and-forget `.subscribe()` on a Publisher inside a controller; return `Mono`/`Flux` to the framework or manage subscriptions under an explicit owner.

### 9.2. Needing only status without keeping the response body

~~~java
Mono<org.springframework.http.ResponseEntity<Void>> acknowledged =
        client.post()
                .uri("/api/notifications")
                .bodyValue(notification)
                .retrieve()
                .toBodilessEntity();
~~~

`notification` is an application DTO; this sends a POST and keeps only status/headers. `toBodilessEntity()` handles discarding/releasing the body per `WebClient` contract without asking the caller to manage a raw input stream. HTTP 4xx/5xx still go through `retrieve()`'s default error handling.

### 9.3. `exchangeToMono` and unread bodies

~~~java
Mono<StockDto> result = client.get()
        .uri("/api/stocks/{sku}", "SKU-42")
        .exchangeToMono(response -> {
            if (response.statusCode().is2xxSuccessful()) {
                return response.bodyToMono(StockDto.class);
            }
            if (response.statusCode().value() == 404) {
                // Skip decoding 404 body, yet framework still cleans up.
                return Mono.error(
                        new IllegalStateException("Stock not found"));
            }
            return response.createException()
                    .flatMap(Mono::error);
        });
~~~

Per the Spring `WebClient` reference, once the `Mono`/`Flux` returned by the callback completes, **any unconsumed body is inspected and released** to prevent leaks. Therefore, never pass `ClientResponse` out somewhere else to read its body **after** the callback Publisher completes. To keep data, decode and transform it into a DTO/bytes inside the returned Publisher.

### 9.4. Raw `DataBuffer`: caller may need to release

In code handling raw `DataBuffer` on Reactor Netty, these low-level structures may wrap reference-counted buffers. If code takes ownership of a buffer and copies out bytes, it must release per API:

~~~java
import org.springframework.core.io.buffer.DataBuffer;
import org.springframework.core.io.buffer.DataBufferUtils;
import reactor.core.publisher.Flux;

Flux<byte[]> copied = client.get()
        .uri("/api/reports/stream")
        .retrieve()
        .bodyToFlux(DataBuffer.class)
        .map(buffer -> {
            try {
                byte[] copy = new byte[buffer.readableByteCount()];
                buffer.read(copy);
                return copy;
            } finally {
                DataBufferUtils.release(buffer);
            }
        });
~~~

This illustrates ownership when **the application reads raw buffers directly**. Add policies for max chunk/total bytes, backpressure, and handling discarded buffers on cancellation or filtering operators. With built-in Spring `DataBuffer` operators (such as writing to files), check Javadoc for the exact overload to avoid **double release**; never blindly call `release()` on buffers already managed by the framework or another consumer.

**Never call `block()` inside the WebFlux event loop just to "wait for the body to close."** Reactive pipelines rely on completion/cancel/error signals for cleanup. If integrating a blocking API is unavoidable, isolate it on a bounded scheduler via `Mono.fromCallable(...).subscribeOn(Schedulers.boundedElastic())` or choose an HTTP client matching your thread model.

## 10. Feign and Spring Cloud OpenFeign: DTOs vs. raw `Response`

When `@FeignClient` returns DTOs, the framework and decoders handle the response body and release the response after decoding or along error paths. 4xx/5xx errors route to `ErrorDecoder` instead of returning a success DTO.

~~~java
@FeignClient(
        name = "inventory",
        url = "${integrations.inventory.base-url}")
interface InventoryFeignClient {
    @GetMapping("/api/stocks/{sku}")
    StockDto getStock(@PathVariable("sku") String sku);
}
~~~

In this example, `StockDto` is an application DTO requiring appropriate Spring Cloud OpenFeign imports/configuration. Callers must not try calling `close()` on `StockDto`; the framework owns the response during decoding. However, when returning a raw **`feign.Response`** or a custom decoder returning a stream, the contract changes: `feign.Response` implements `Closeable`, and raw bodies can hold connections open.

~~~java
import feign.Response;

// Illustrating only when a Feign method is designed to return raw Response.
try (Response response = rawInventoryFeignClient.downloadReport()) {
    if (response.status() != 200) {
        throw new IOException("Report HTTP " + response.status());
    }
    if (response.body() == null) {
        throw new IOException("Missing report body");
    }
    try (InputStream input = response.body().asInputStream()) {
        copyBounded(input, temporaryOutput);
    }
}
~~~

`rawInventoryFeignClient`, `copyBounded`, and `temporaryOutput` are assumed application components; how Feign treats directly returned `Response` or buffered bodies can depend on version. Per `feign.Response.close()`, closing ensures body resources are cleaned up when required. **Never ignore ownership just because a call comes from a declarative interface.**

### Custom ErrorDecoder

If writing a custom `ErrorDecoder` to inspect error bodies, obey the contract of your version. Feign normally closes bodies along decode/error flows, yet you must never store `response.body().asInputStream()` or `feign.Response` to read **after** the Feign method finishes. When error details are needed, perform a bounded read and store an immutable DTO/metadata rather than raw streams:

~~~java
// CONCEPTUALLY WRONG: storing response-bound stream for later processing.
InputStream leaked = response.body().asInputStream();
errorQueue.add(leaked);

// CONCEPTUALLY RIGHT: bounded read creating immutable error info.
byte[] errorPrefix = response.body().asInputStream().readNBytes(4096);
ErrorInfo info = parseErrorPrefix(errorPrefix);
~~~

Both snippets live inside an `ErrorDecoder` where `response`, `errorQueue`, and application DTOs/helpers exist. The fact that Feign's wrapper closes the response after the decoder runs does not make leaking raw streams outward valid.

## 11. Reading small bodies, large bodies, and malicious error bodies

Not every body should be consumed to EOF in the application. There are three common policies:

| Policy | When to use | Risks and cleanup |
| --- | --- | --- |
| Read whole body into `String`/`byte[]` | Size-bounded JSON with clear schema | Consumes RAM; set max bytes at boundary/codecs where needed |
| Stream to file/parser | Downloads or large feeds | Read in chunks with quotas, timeouts, cancellation, and file cleanup |
| Use status/headers only | APIs needing only ACK or errors without details | Close/discard body; socket may not be reused |

### 11.1. Never drain endlessly just to save a socket

Suppose a server replies 503 with `Transfer-Encoding: chunked` and streams bytes indefinitely. If the app tries draining the entire error body just to reuse the connection, it can **exhaust memory, disk, time, and connection slots**. Enforce bounds:

- **Max bytes:** read at most N bytes needed for error reporting; never log oversized payloads.
- **Time:** read timeouts and overall deadline across the exchange.
- **Concurrent readers:** bulkheads/admission so load is not multiplied.
- **Media type/schema:** parse JSON only when `Content-Type`/contract is valid.
- **Compression:** decompressed data can far exceed `Content-Length` or compressed payload size.

Once a bound is exceeded, **close/cancel the remainder**. Losing reuse of one healthy socket is far cheaper than stalling the entire system on an untrusted body.

### 11.2. Bounded download example with temp files

Example using JDK `HttpClient` to download a report to a temp file and promote it to the final path only upon completion:

~~~java
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;

public static void downloadBounded(
        HttpClient client, HttpRequest request, Path destination)
        throws IOException, InterruptedException {

    Path directory = destination.toAbsolutePath().getParent();
    Path temporary = Files.createTempFile(
            directory, "download-", ".part");

    long limit = 100L * 1024L * 1024L; // 100 MiB.
    try {
        HttpResponse<InputStream> response = client.send(
                request, HttpResponse.BodyHandlers.ofInputStream());

        // Even on HTTP 503 or JSON/stream failures, body is closed.
        try (InputStream input = response.body()) {
            if (response.statusCode() != 200) {
                throw new IOException(
                        "Download HTTP " + response.statusCode());
            }

            try (OutputStream output =
                     Files.newOutputStream(temporary)) {
                byte[] buffer = new byte[8192];
                long total = 0L;
                int count;
                while ((count = input.read(buffer)) != -1) {
                    total += count;
                    if (total > limit) {
                        throw new IOException("Report larger than 100 MiB");
                    }
                    output.write(buffer, 0, count);
                }
            }
        }

        Files.move(temporary, destination,
                StandardCopyOption.REPLACE_EXISTING);
    } finally {
        Files.deleteIfExists(temporary);
    }
}
~~~

Preconditions: `destination` is controlled by the application, with an existing writable parent directory; never let user input arbitrarily dictate sensitive paths. `Files.move` is not guaranteed atomic across all filesystems; if atomic publication is needed, use `ATOMIC_MOVE` where supported and handle unsupported environments. Also add checksums, media-type validation, disk quotas, and appropriate deadlines.

When the server returns 503 **before** downloading, the body may remain unread and the connection may not be reused. When the server resets mid-stream, try-with-resources closes the stream and `finally` deletes the partial file. When the download succeeds, the result is published only after all bytes are written.

### 11.3. Do not mistake `Content-Length` for a trustworthy cap

`Content-Length` reports wire byte size under appropriate conditions, yet can be absent (chunked/HTTP/2), wrong due to a buggy server, or fail to reflect decompressed size in a decoder. For example:

~~~text
Server: Content-Encoding: gzip
Network payload: 2 MiB
After decompression: 200 MiB
Application allows only: 50 MiB
~~~

Checking only `Content-Length <= 50 MiB` without counting bytes **read after decompression** can still exhaust resources. With Spring message converters and codecs, consider `maxInMemorySize`/decoder limits while noting that file streaming and custom decoders enforce their own limits.

## 12. Timeouts, cancellation, and mid-body failures

A call may pass connect, receive HTTP 200 headers, and fail after 40% of the body. In that case, **HTTP status 200 does not mean data success**. Distinguish:

| Failure point | Response/body present? | Required cleanup | Business outcome |
| --- | --- | --- | --- |
| DNS resolution error | Not yet | Transport cleans incomplete attempt | Request never sent to target host |
| TCP connect timeout | No response yet | Transport cleans socket attempt | No reply; do not assume proxies did nothing |
| TLS handshake failure | No HTTP response yet | Transport closes socket/TLS resources | Classify as security/transport |
| HTTP 503 + error body | Yes | Bounded consume or immediate close | Upstream returned HTTP error |
| Read timeout mid-body | Status/partial bytes may exist | Close stream/response, delete temp file | Incomplete response |
| JSON parse exception | Partially/fully read response | Close owner in `finally` | HTTP success alone is not business success |
| Caller cancels after headers | Open body/stream exists | Cancel upstream/close resources | Server outcome may be uncertain |
| Callback handoff fails | Response in callback | Callback closes before reporting error | No consumer owns it anymore |
| Application shutdown | In-flight calls may remain | Stop new work, drain/cancel, close pool | Measure and log unfinished requests |

### 12.1. Cancellation is not a server rollback

If the application sends `POST /reservations`, the server commits, and TCP resets while returning the response, the client sees only `IOException`. **Closing a body, cancelling a call, or timing out does not prove the server did not create the reservation.** When retrying side-effecting operations:

1. Use `Idempotency-Key` if supported by the upstream and keep the same key for the same logical operation.
2. Or query/reconcile status by business ID before resending.
3. Cap attempts, backoff/jitter, and deadlines; never let retries saturate the pool.
4. Record `unknown` outcomes when verification fails rather than fabricating definitive failure or success.

### 12.2. Socket closure and HTTP/2 cancellation

With HTTP/1.1, a partially read response body usually prevents safely reusing the socket if the transport cannot cleanly discard to the message boundary. With HTTP/2, the transport can emit `RST_STREAM` to cancel that response stream while keeping the shared TCP/TLS connection alive if the session stays healthy. Therefore:

- Closing/cancelling is the **right decision**, even if reconnect overhead rises slightly.
- Never infer protocol behavior solely from socket counts; connection counts do not equal request/stream counts.
- Never build business logic assuming a connection will definitely be reused after `close()`.
- A rising "connection closed" metric after major errors may reflect healthy defensive cleanup rather than a leak.

## 13. Closing individual responses differs from closing the HTTP client

Two resource tiers have distinct lifecycles:

| Resource | Appropriate lifecycle | Failure when confused |
| --- | --- | --- |
| Response body/stream | Single HTTP exchange; close immediately when unused | Leaks if forgotten; premature close if consumer still reading |
| `Response` (OkHttp/Apache manual) | Scoped to single exchange | Returning early on 4xx without closing |
| `OkHttpClient`, JDK `HttpClient` | Shared per gateway/application | Creating and closing per call destroys pooling |
| Apache `CloseableHttpClient`/connection manager | Shared; app closes at shutdown | Closing global pool inside one request |
| Reactor Netty `ConnectionProvider`/event loops | Shared per app/context policy | Disposing while requests are still active |
| Token/correlation context | Scoped to one request/operation | Storing mutable tokens in singletons leaks across users |

**Do not "fix leaks" by closing the HTTP client after every call.** That hides unclosed responses while destroying connection reuse and spiking TCP/TLS handshakes. Focus on closing bodies cleanly in their exact scope.

### Ownership rules across thread handoffs

In callbacks or async executors, establish clear rules:

~~~text
Callback holds Response
  |
  +-- Processed inside callback -> callback closes in finally
  |
  +-- Worker accepts full Response ownership
  |       -> worker closes after finishing
  |
  +-- Worker rejects task
          -> callback closes immediately
~~~

Never use `ThreadLocal` or a static "current response" field to pass resources around: it invites race conditions, leaks, and cross-request corruption. If downstream processing needs long-lived access, design an explicit `Closeable`/reactive ownership interface or stage to a managed temp file and pass `Path` only after completion.

## 14. Monitoring pools to detect leaks and separate overload

No single metric proves a body leak. Combine **lifecycle evidence** with **load signals**.

| Signal | HTTP engine example | Interpretation |
| --- | --- | --- |
| Active/leased connections | Apache HC5 pool stats, Reactor Netty active connections | Currently in use or leased to an exchange |
| Available/idle connections | HC5 available, OkHttp idle connection count | Living connections awaiting reuse |
| Pending acquire/wait time | HC5 pending, Reactor Netty pending connections | Requests waiting for a connection |
| Connection creation/closure | HTTP engine logs/metrics | Frequent new connections may mean lack of reuse, TTL, or upstream closes |
| In-flight logical operations | Gateway/Resilience metrics | One business operation can span multiple attempts |
| Body bytes read / cancelled | App/transport instrumentation | Whether bodies finished, aborted mid-way, or went unread |
| HTTP 4xx/5xx rate | Upstream attempts | Are error spikes triggering unclosed branches? |
| Client read/pool timeouts | Transport exceptions | Distinguish waiting for pool vs. waiting for response |
| Callback/worker queues | Dispatcher/executor | Are ownership handoffs being rejected? |

### 14.1. Which metrics do Apache HC5 and OkHttp expose?

With Apache HC5 `PoolingHttpClientConnectionManager`:

~~~java
// manager is the client's shared connection manager.
var stats = manager.getTotalStats();
int leased = stats.getLeased();
int available = stats.getAvailable();
int pending = stats.getPending();
int max = stats.getMax();
~~~

With OkHttp:

~~~java
int openConnections = client.connectionPool().connectionCount();
int idleConnections = client.connectionPool().idleConnectionCount();
int runningCalls = client.dispatcher().runningCallsCount();
int queuedCalls = client.dispatcher().queuedCallsCount();
~~~

These snippets illustrate APIs assuming `manager` and `client` are already instantiated; metric scopes/meanings can differ across synchronous/async transports and library versions. Never assert "idle always equals 1" in tests because pools may close sockets proactively, servers may send `Connection: close`, and HTTP/2 multiplexes.

Reactor Netty exposes metrics on `ConnectionProvider`/HTTP clients depending on Micrometer configuration; meter labels/names vary across versions. JDK `java.net.http.HttpClient` does not expose an Apache HC5-like pool manager, so rely on JFR, HTTP client/server logs, or custom instrumentation instead of assuming a `getPoolStats()` API exists.

### 14.2. Why is high `leased` alone insufficient to prove a leak?

A 500 MB response being downloaded slowly by a user **can be completely valid** and hold a connection/HTTP stream for a long time. If `leased` rises alongside legitimate active downloads, that is not a leak. Conversely, if:

1. Small-body 503/400 responses spike,
2. `leased` climbs even though active operations/body readers have dropped,
3. `pending` grows continuously, and
4. `idle/available` fails to recover once traffic stops,

then audit **exception-throwing or early-return paths that skip closing responses**. Use thread dumps, traces, and controllable test servers to confirm.

### 14.3. Little's Law and pool saturation

In steady state, average concurrent calls approximate:

\[
L \approx \lambda W
\]

Where `L` is in-flight logical operations, `λ` is throughput (operations/second), and `W` is average time spent in the system (seconds).

| Throughput | Average duration | Average in-flight |
| --- | ---: | ---: |
| 200/s | 50 ms | 10 |
| 200/s | 500 ms | 100 |
| 200/s | 2 seconds | 400 |

Longer **body reading or keeping responses open** increases pool occupancy time even when the server returns headers instantaneously. A 20-connection pool cannot handle 400 concurrent HTTP/1.1 requests if every response holds a socket long. However, HTTP/2 streams/connection and backpressure alter capacity math, so never treat connection count as the sole limit.

### 14.4. Diagnostic order

Upon seeing `connectionRequestTimeout` or `pendingAcquireTimeout`:

1. Identify the HTTP engine and protocol (HTTP/1.1 vs. HTTP/2).
2. Inspect pool max/per-route, `leased/active/available/pending`, and total in-flight requests.
3. Check 4xx/5xx trends and recently added error-handling branches.
4. Trace which branches read bodies to EOF vs. close them.
5. Inspect custom interceptors, retries, decoders, or loggers to see if they retain/read bodies.
6. Run tests where the upstream returns continuous 503s, drops mid-body, and throws parser errors.
7. Enlarge the pool only after confirming zero leaks and verifying the target server has spare capacity.

## 15. Testing body lifecycle over real HTTP transports

Mocking an HTTP-calling interface proves nothing about socket and pool release. Use an HTTP server capable of controlling statuses, bodies, delays, and connection resets. Suitable tools include OkHttp `MockWebServer`, WireMock, or test servers running over a real network stack.

### 15.1. Test example: repeated 503s without neglecting the body

JUnit 5 example using **MockWebServer 4.x** (`okhttp3.mockwebserver`) and OkHttp client:

~~~java
import java.time.Duration;
import okhttp3.OkHttpClient;
import okhttp3.Request;
import okhttp3.Response;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class ResponseCleanupTest {

    @Test
    void repeated503DoesNotLeaveResponsesUnclosed() throws Exception {
        MockWebServer server = new MockWebServer();
        server.start();
        try {
            for (int i = 0; i < 30; i++) {
                server.enqueue(new MockResponse()
                        .setResponseCode(503)
                        .setBody("{\"error\":\"overloaded\"}"));
            }
            server.enqueue(new MockResponse()
                    .setResponseCode(200)
                    .setBody("OK"));

            OkHttpClient client = new OkHttpClient.Builder()
                    .callTimeout(Duration.ofSeconds(2))
                    .build();

            Request request = new Request.Builder()
                    .url(server.url("/api/stocks?sku=SKU-42"))
                    .build();

            for (int i = 0; i < 30; i++) {
                try (Response response =
                             client.newCall(request).execute()) {
                    assertEquals(503, response.code());
                    // Intentionally skip parsing error body.
                    // Response still closes within try scope.
                }
            }

            try (Response response = client.newCall(request).execute()) {
                assertEquals(200, response.code());
                assertEquals("OK", response.body().string());
            }
            assertEquals(31, server.getRequestCount());
        } finally {
            server.shutdown();
        }
    }
}
~~~

This test confirms responses close in scope and a subsequent call still executes after errors. **Do not declare the pool completely leak-free from this sequential test alone**: also add concurrent load tests, run a control test intentionally omitting `close()`, and observe pool/dispatcher/threads over a sustained run. Because closing 503 bodies before EOF may cause OkHttp to open fresh sockets, do not assert `connectionCount()` or TCP connection counts always equal 1.

### 15.2. Important test matrix

| Case | How to simulate | Criterion |
| --- | --- | --- |
| GET 200 valid JSON | Return small schema-valid body | Read once, close, and return DTO |
| GET 204 | Return no-content | Do not force JSON parsing; resource completes |
| GET 400/401/404 | Return small error JSON | Even on early throw, response still closes |
| Repeated GET 429/503 | Return 100 error responses | Pool not abnormally occupied once load stops |
| Parser throws exception | Return 200 + malformed JSON | `finally`/`try` cleanup executes |
| Huge error body | Return chunked body exceeding quota | Stop within cap, close/cancel, no infinite drain |
| Compressed body inflating hugely | Return tiny gzip expanding huge | Post-decompression max bytes enforced |
| Mid-body reset | Server closes socket after a few chunks | I/O error, temp file deleted, body closed |
| Slow body | Delays between chunks | Read timeout/deadline fires; resources cleaned up |
| Callback early return | `onResponse` gets 503, returns | Callback still closes response |
| Executor handoff rejected | Full queue or shutdown | Sender closes response since no new owner exists |
| Caller cancels | Cancel download/HTTP client request | Stream/subscription released, not held indefinitely |
| Server-initiated connection close | `Connection: close` header | Client opens new socket when needed; not treated as leak |
| HTTP/2 stream cancel | Cancel one active stream | Stream cleaned up, sibling streams unaffected |
| Pool 2 connections, 10 callers | Bounded pool + delayed responses | Pending acquire bounded, no infinite queue |
| Shutdown under load | Stop app while streams open | Pool not closed prematurely before owner cleanup per policy |

### 15.3. Testing parser errors: intentionally throwing after receiving response

Create two variants against the same server:

~~~java
// Variant A — correct:
try (Response response = client.newCall(request).execute()) {
    if (!response.isSuccessful()) {
        throw new IOException("HTTP " + response.code());
    }
    return parseAsStock(response.body().string()); // May throw.
}

// Variant B — wrong:
Response response = client.newCall(request).execute();
if (!response.isSuccessful()) {
    throw new IOException("HTTP " + response.code());
}
return parseAsStock(response.body().string());
~~~

This is a **control comparison**; variables/methods must be declared in the real test. When the parser intentionally throws, Variant A still runs `close()`. Variant B leaks the response on early throws, though on the success branch `body.string()` consumes the body before the parser runs so certain tests may appear to pass—hence you must test **error-status branches and failures occurring before the body is read**, not just invalid JSON after `string()` finishes.

### 15.4. Testing concurrent pool saturation

With Apache HC5, configure `maxConnTotal=2`, `maxConnPerRoute=2`, and a short `connectionRequestTimeout`. Have the server hold two responses by sending headers and delaying bodies, then issue a third call:

~~~text
T0: Call A leases connection 1, holds unread body
T0: Call B leases connection 2, holds unread body
T1: Call C waits on pool
T1 + lease timeout: C fails if A/B have not released
T2: Close A/B
T3: Call D acquires a slot and completes
~~~

Inspect metrics `leased=2`, `pending>=1` at the appropriate checkpoint, then confirm `leased` drops after A/B close and Call D succeeds. Use latches/barriers in tests to avoid races rather than asserting exact millisecond durations. Then run a variant where A/B **read to EOF**, comparing connection reuse and latency; whether sockets are reused still depends on server and protocol.

## 16. Anti-patterns and proper fixes

| Anti-pattern | Why it's wrong | Fix |
| --- | --- | --- |
| Checking status only, ignoring body | Body/stream keeps holding resources | Close response/stream even when body is unneeded |
| Closing only on HTTP 200 | 4xx/5xx leaks spike right when upstream fails | Wrap status check inside `try`/`finally` |
| Grabbing `InputStream` and returning out of `try` | Stream is already closed or ownerless | Decode inside scope or transfer full owner |
| `ErrorDecoder` retaining stream to read later | Framework may already close response | Retain only bounded error DTO/bytes |
| `enqueue` callback gets 503 and returns | 503 still passes a `Response` to `onResponse` | Try-with-resources inside callback |
| Handing stream to worker while callback closes | Worker reads closed/expired resource | Transfer ownership of whole response, handle rejection |
| Calling `bytes()` on multi-GB reports | OOM/GC pauses, heap spikes | Stream with byte caps and temp files |
| Draining bodies endlessly for reuse | Exhausts resources or hangs on misbehaving servers | Close/cancel early, accept opening a new socket |
| Calling `HttpClient.close()` on every GET | Destroys pool/client lifecycle | Share client, close individual responses |
| Thinking `BodyHandlers.ofString()` needs `close()` | JDK `HttpResponse<String>` is not `Closeable` | Internal handler consumes; enforce body size bounds |
| Thinking `ofInputStream()` frees itself after headers | Body has not been read yet | Read to EOF or close stream |
| Using legacy `WebClient.exchange()` and discarding `ClientResponse` | Easy to skip body, causing leaks | Use `retrieve()` or `exchangeToMono/Flux` |
| Unreleased raw `DataBuffer` | Retains Netty direct memory | Apply `DataBufferUtils.release` per ownership |
| Asserting `connectionCount` is always 1 | Valid servers/protocols/pools may open new connections | Test cleanup, throughput, and pending pool |
| Catching all errors and returning empty lists | Hides 401/503/transport errors and leak roots | Classify statuses, transport, and parse failures |
| Retrying 503s infinitely on full pool | Amplifies upstream outage, holds threads/buffers | Bounded attempts, backoff, deadlines, and bulkheads |
| Assuming cancel rolls back a POST | Server may have already committed | Idempotency/reconciliation |
| Closing shared pool in a worker task | Sibling requests fail on closed resources | Only app-level owner closes at shutdown |

### Code review checklist

Before merging a new HTTP client, verify:

- Is there any branch that **received a response** and can throw/return without closing/releasing?
- If the response is a stream, who reads it? Is ownership transferred to another thread/Publisher?
- If an error body is huge or infinite, does the code **bound both time and bytes**?
- If the parser fails, does cleanup still execute?
- With framework-managed DTOs, is any code accidentally holding a raw response past its scope?
- If reactive, are cancellation and discarded `DataBuffer`s handled per contract?
- Upon receiving 503, does retry logic avoid multiplying unclosed responses?
- Are pool metrics, in-flight requests, and error rates instrumented?
- Are there tests for 4xx/5xx, parser errors, mid-body resets, and shutdown/cancellation?

## 17. Hands-on exercise: `InventoryGateway` with zero leaked connections on upstream errors

**Context:** the Orders application uses a shared HTTP client to:

1. Call `GET /api/stocks/{sku}` returning small JSON (success or 404/503).
2. Call `GET /api/reports/{id}` returning large files.
3. Send side-effecting `POST /api/reservations`, where the server occasionally commits and drops the connection.

Choose **one** primary stack from: JDK `HttpClient`, Apache HC5 Classic, OkHttp, Spring `RestClient`, or `WebClient`. Use the remaining stacks to compare ownership models.

### 17.1. API and ownership design

| Application method | Return value | Who owns the raw response after the method returns? |
| --- | --- | --- |
| `getStock(sku)` | `StockDto` | Nobody; body must already be decoded/closed |
| `downloadReport(id, path)` | `Path` of finished file | Nobody; stream/temp file already cleaned up |
| `reserve(orderId, sku)` | `ReservationResult` or structured error | Nobody; body and uncertain outcomes handled |

Never hand callers an `InputStream` without stating clearly who closes it; ideally close raw HTTP bodies inside the gateway scope and return only values **independent of sockets**.

### 17.2. Success path

- For small JSON, enforce a sensible max body bytes cap, parse DTO, and validate required fields.
- For reports, use fixed-size streaming/buffers, write to a temp file, verify length/checksum if contracted, and only then publish the final path.
- For 204 or empty bodies, classify cleanly instead of unconditionally invoking parsers.
- Afterward, pool `leased/pending` metrics return to levels appropriate for current load; do not demand sockets always close or always reuse.

### 17.3. Error paths

Write mandatory tests for:

1. 400, 401, 404, 429, 503: early return/throw still closes response.
2. JSON missing fields, wrong types, or converter throwing exceptions.
3. Download cut off by server after sending 20% of the body.
4. Download exceeding `maxBytes` or exceeding deadline.
5. Async worker queue rejecting task right after callback received response.
6. Caller cancelling HTTP request/Publisher mid-stream.
7. Connection pool with only two connections while a third request waits.
8. Burst of consecutive 503s followed by recovery to 200.
9. HTTP/2 if supported by stack: cancel one stream and ensure sibling streams work properly.
10. Committed POST with lost response: no blind retries creating duplicate reservations.

### 17.4. Measure and record results

| Scenario | Success/error calls | Pool leased/available/pending after load stops | Socket reuse (if measurable) | Leftover data/temp files? | Conclusion |
| --- | --- | --- | --- | --- | --- |
| 100 GET 200 | *(measure)* | *(measure)* | *(measure)* | *(check)* | *(fill)* |
| 100 GET 503 | *(measure)* | *(measure)* | *(measure)* | *(check)* | *(fill)* |
| 100 GET 404 + early return | *(measure)* | *(measure)* | *(measure)* | *(check)* | *(fill)* |
| 100 GET invalid JSON | *(measure)* | *(measure)* | *(measure)* | *(check)* | *(fill)* |
| 20 reset downloads | *(measure)* | *(measure)* | *(measure)* | *(check)* | *(fill)* |
| 20 downloads over byte limit | *(measure)* | *(measure)* | *(measure)* | *(check)* | *(fill)* |
| Rejected async handoff | *(measure)* | *(measure)* | *(measure)* | *(check)* | *(fill)* |
| 2-connection pool under load | *(measure)* | *(measure)* | *(measure)* | *(check)* | *(fill)* |

To evaluate fairly, keep the same test server, concurrency, timeouts, and body patterns; do not make "every connection must reuse" the sole criterion. For early-closed responses, **pool `leased` must be released**, while the TCP connection may legitimately have been closed.

### 17.5. Completion criteria

Acceptable completion must be demonstrated through **code review, integration tests, and measurements**:

- Zero paths where a received response lacks an owner to close/release it.
- 4xx/5xx errors and parser exceptions do not leave `leased/pending` climbing after load ceases.
- Failed downloads leave behind no temp files or lingering stream/socket references.
- Huge or untrusted bodies stop/close within quota rather than draining unboundedly.
- Retries honor max attempts, backoff, deadlines, and idempotency.
- Shared clients/pools are never closed per request; shutdown is intentional.
- Security preserved: tokens, cookies, and sensitive bodies never enter logs or traces.

## 18. Self-check questions

1. Does receiving `HTTP 200 OK` headers mean the body has been completely read?
2. Why can a 503 with a small body still cause pool exhaustion if the app checks only status and throws?
3. Are reading to EOF, closing the stream, and reusing the connection three identical events?
4. When closing an HTTP/1.1 body early, why might the client discard the socket from the pool?
5. Under HTTP/2, does cancelling one response stream necessarily close the TCP connection serving other streams?
6. Does JDK `HttpResponse<String>` require calling `close()` like `OkHttp.Response`?
7. When using `BodyHandlers.ofInputStream()`, at what point does the caller receive the response and who must close the body?
8. If using `BodyHandlers.ofLines()` followed by `limit(100)`, what cleanup obligation remains?
9. What entity/connection management responsibility does Apache HC5 `CloseableHttpClient.execute(request, responseHandler)` assume?
10. Why does `executeOpen(...)` in HC5 require `try-with-resources` scoping unlike a response handler?
11. Does OkHttp `onResponse(...)` receiving 503 need to close `Response`? Does `onFailure(...)` have a response to close?
12. If a worker receives a stream while the callback closes the response first, what happens?
13. In Spring `RestClient` `retrieve().body(Dto.class)`, does the caller need to manually close the DTO or response stream?
14. Why must you never return a raw `InputStream` from the default `RestClient.exchange(...)` callback?
15. How does `WebClient.exchangeToMono(...)` handle unconsumed body data after the Publisher finishes?
16. Why can a direct `DataBuffer` require `DataBufferUtils.release(...)` even though `WebClient` normally manages responses?
17. When a server streams an infinite error body, should you try reading it completely to keep connection reuse?
18. Why is checking `Content-Length` alone insufficient against hugely inflating compressed payloads?
19. Should HTTP 200 whose download resets mid-body be treated as success or failure?
20. Why does cancelling a POST not guarantee a server rollback?
21. Can you use high `leased` metrics to conclude a leak without checking active downloads and traffic?
22. Does JDK `HttpClient` expose pool stats APIs like Apache HC5?
23. Why does a sequential loop testing 100 HTTP 503s fail to prove zero leaks under concurrency?
24. To distinguish pool saturation caused by a slow upstream from an error-path leak, which signals should you collect?
25. Does closing `OkHttpClient` or an Apache connection manager after every request fix forgetting to close responses properly?

## 19. References

- [JDK HttpClient — HttpResponse.BodySubscribers](https://docs.oracle.com/en/java/javase/25/docs/api/java.net.http/java/net/http/HttpResponse.BodySubscribers.html): `ofInputStream`, reading to EOF or closing streams, and impact on reuse.
- [JDK HttpClient — BodyHandlers](https://docs.oracle.com/en/java/javase/25/docs/api/java.net.http/java/net/http/HttpResponse.BodyHandlers.html): `ofString`, `ofInputStream`, `ofLines`, and body consumption models.
- [JDK HttpClient — HTTP client resource lifecycle](https://docs.oracle.com/en/java/javase/25/docs/api/java.net.http/java/net/http/HttpClient.html): client resources and streaming/publishing responses that must be consumed, closed, or cancelled.
- [Apache HttpClient 5 — Classic HttpClient API](https://hc.apache.org/httpcomponents-client-5.6.x/current/httpclient5/apidocs/org/apache/hc/client5/http/classic/HttpClient.html): response handler contract automatically consuming entities and releasing connections.
- [Apache HttpClient 5 — Classic examples](https://hc.apache.org/httpcomponents-client-5.6.x/examples.html): response handling and manual connection release.
- [OkHttp — ResponseBody API](https://square.github.io/okhttp/5.x/okhttp/okhttp3/-response-body/): close responsibility and one-shot body consumption.
- [Spring Framework — RestClient.RequestHeadersSpec](https://docs.spring.io/spring-framework/docs/6.2.19/javadoc-api/org/springframework/web/client/RestClient.RequestHeadersSpec.html): `exchange` and post-callback response closure policies.
- [Spring Framework — RestTemplate ResponseExtractor](https://docs.spring.io/spring-framework/docs/6.2.x/javadoc-api/org/springframework/web/client/ResponseExtractor.html): response scope during data extraction.
- [Spring Framework — WebClient exchange](https://docs.spring.io/spring-framework/reference/web/webflux-webclient/client-exchange.html): `exchangeToMono`/`exchangeToFlux` and releasing unconsumed body parts.
- [Spring Framework — DataBuffer and codecs](https://docs.spring.io/spring-framework/reference/core/databuffer-codec.html): data handling and reference-counted buffers.
- [OpenFeign — Response source](https://github.com/OpenFeign/feign/blob/master/core/src/main/java/feign/Response.java): `Response.close()` and `Body.close()`.

**Conclusion:** a connection pool only delivers value when every response is **consumed or has its lifecycle terminated cleanly**. Reading the full body usually preserves reuse eligibility; closing/cancelling early releases resources even when the connection must be discarded. This must hold across 2xx, 4xx/5xx, parse errors, timeouts, truncated downloads, cancellations, and failed callback handoffs. Keep clients/pools shared at the application level, close bodies at the individual exchange level, bound payload sizes, and test error paths thoroughly—those are the foundations of a reliable HTTP client.
