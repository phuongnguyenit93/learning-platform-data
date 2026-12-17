# exchangeToMono, exchangeToFlux, and Releasing the Response Body

In the **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT** module, a reliable HTTP client must send the right URI, method, headers, and body; distinguish HTTP errors from connection failures; bound timeouts and retries; and avoid exhausting the connection pool when a partner service returns a slow or huge response. With **Spring WebClient**, **`exchangeToMono`** and **`exchangeToFlux`** let you inspect the `ClientResponse` **status, headers, and body** across custom processing branches, while imposing strict requirements on **response body lifecycle**.

This lesson belongs to the **Spring WebClient** chapter and targets Java 17+, Spring WebFlux 6.1+, and Reactor. It is a lesson on **response handling** rather than mere fluent API syntax: going from `ClientResponse` to DTOs or `Flux`, when `releaseBody()` is needed, how to avoid holding connections open, and how to test **success, error, empty, streaming, and cancellation** branches. The URL `https://api.partner.example` is illustrative only.

## 1. Learning objectives

After this lesson, you will be able to:

1. Distinguish `retrieve()` from `exchangeToMono()`, `exchangeToFlux()`, and the legacy `exchange()` API.
2. Explain why the `exchangeToMono/Flux` callback must **consume the body inside the publisher it returns**, rather than passing the raw `ClientResponse` to downstream code.
3. Choose `bodyToMono(T.class)` for a single payload, `bodyToFlux(T.class)` for multiple items, and `releaseBody()` when intentionally ignoring the body.
4. Classify **HTTP 2xx/3xx/4xx/5xx** and create status-bearing exceptions when needed via `ClientResponse.createException()`.
5. Understand when the body is released automatically by the API contract, when `DataBuffer` must be released manually, and why "releasing" does not always mean the connection is immediately reusable.
6. Apply streaming, backpressure, and cancellation properly, avoiding loading multi-GB responses into memory.
7. Test statuses, headers, bodies, error mapping, downloads/streaming, and timeouts using **MockWebServer + StepVerifier**.
8. Combine observability, timeouts, idempotency, and retries to prevent connection leaks or duplicate side effects.

## 2. From request to ClientResponse: where is the ownership boundary?

In WebClient, the developer constructs a reactive pipeline, while the HTTP exchange normally **begins only on subscription**. `ClientResponse` represents the in-flight response: status, headers, cookies, and the body still arriving over the network.

~~~mermaid
flowchart TD
    A["WebClient.get/post..."] --> B["exchangeToMono(fn) or exchangeToFlux(fn)"]
    B --> C["Mono/Flux not yet subscribed"]
    C --> D["Subscriber / StepVerifier / framework subscribes"]
    D --> E["HTTP request via connector"]
    E --> F["ClientResponse: status + headers + body"]
    F --> G{"fn(response) picks branch"}
    G --> H["bodyToMono: decode single payload"]
    G --> I["bodyToFlux: decode multiple items"]
    G --> J["releaseBody: body unused"]
    G --> K["createException: convert error status"]
    H --> L["Publisher completes and cleans up response"]
    I --> L
    J --> L
    K --> L
~~~

**Design point:** the callback does not merely return a Java value; it must return a **`Mono` or `Flux` that consumes or handles the response body** within the response's lifecycle. Once the publisher returned by the callback terminates, WebClient checks any unconsumed body and releases it to prevent resource leaks. Consequently, **you cannot retain `ClientResponse` and expect to decode the body at some arbitrary later stage**.

### 2.1. Three commonly confused artifacts

| Component | What is it? | How long can it be retained? |
| --- | --- | --- |
| **`ClientResponse`** | Status, headers, and body stream of the exchange | Process only within the callback publisher's lifecycle |
| **DTO/`String`/`byte[]`** | Already-consumed and decoded data | Can be passed outside the callback, subject to memory limits |
| **`Flux<T>` from `bodyToFlux`** | Pipeline receiving and decoding body on subscription | Must be wired directly into the returned publisher with clear lifecycle and cancellation |

For small responses, a DTO is natural. For very large lists, items can be processed **as a stream**. For `204 No Content` or a status-only branch, the response body can be ignored, yet must still be cleaned up properly.

## 3. Comparing retrieve, exchangeToMono, and exchangeToFlux

| API | Return type | Default status handling | Best suited for |
| --- | --- | --- | --- |
| **`retrieve().bodyToMono(T.class)`** | `Mono<T>` | Default 4xx/5xx create `WebClientResponseException` | Standard APIs: want success DTO and standard error handling |
| **`retrieve().bodyToFlux(T.class)`** | `Flux<T>` | Default 4xx/5xx create errors | Multi-item responses |
| **`exchangeToMono(response -> ...)`** | `Mono<T>` from callback | **Self-managed** based on `response.statusCode()` | Need 404→empty, varied body shapes, contract-driven header/status checks |
| **`exchangeToFlux(response -> ...)`** | `Flux<T>` from callback | **Self-managed** based on status | Streaming with per-status branching |
| Legacy **`exchange()`** | `Mono<ClientResponse>` | Caller must handle every branch | Legacy low-level API; easy to forget consuming/releasing body; avoid in new code |

`exchangeToMono` and `exchangeToFlux` were introduced for flexible response handling and to help ensure unused bodies are released once the callback's returned publisher completes. However, **this does not mean WebClient automatically interprets business semantics of 404 or 503 inside the callback**.

Simple `retrieve()` example:

~~~java
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;

WebClient client = WebClient.builder()
        .baseUrl("https://api.partner.example")
        .build();

Mono<OrderView> order = client.get()
        .uri("/v1/orders/{id}", "A-42")
        .retrieve()
        .bodyToMono(OrderView.class);

// No HTTP exchange happens merely by constructing the order variable.
~~~

If you just need a DTO and default 4xx/5xx error handling, `retrieve()` is shorter and usually sufficient. Do not convert every call to `exchangeToMono` without a custom response-handling requirement.

## 4. exchangeToMono: inspect status first, then decide on the body

Suppose `GET /v1/orders/{id}` has the following contract:

- **200 OK:** JSON representing an order.
- **204 No Content:** no data.
- **404 Not Found:** order does not exist; business logic may treat this as absent.
- **429/503:** errors to propagate up to the retry policy layer.
- **Other errors:** do not assume the body is an `OrderView`.

### 4.1. Complete example with success, absent, and error branches

~~~java
import org.springframework.http.HttpStatusCode;
import org.springframework.http.MediaType;
import org.springframework.web.reactive.function.client.ClientResponse;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;

record OrderView(String id, String status) {}

public final class OrdersReader {
    private final WebClient webClient;

    public OrdersReader(WebClient webClient) {
        this.webClient = webClient;
    }

    // Mono.empty() represents 204/404 by contract.
    public Mono<OrderView> findById(String id) {
        if (id == null || !id.matches("[A-Za-z0-9_-]{1,40}")) {
            return Mono.error(
                    new IllegalArgumentException("Invalid Order ID"));
        }

        return webClient.get()
                .uri("/v1/orders/{id}", id)
                .accept(MediaType.APPLICATION_JSON)
                .exchangeToMono(response -> mapResponse(response));
    }

    private Mono<OrderView> mapResponse(ClientResponse response) {
        HttpStatusCode status = response.statusCode();

        if (status.value() == 404 || status.value() == 204) {
            // Body unused: release explicitly.
            return response.releaseBody().then(Mono.empty());
        }

        if (status.is2xxSuccessful()) {
            return response.bodyToMono(OrderView.class)
                    .switchIfEmpty(Mono.error(
                            new IllegalStateException(
                                    "2xx response missing JSON body")));
        }

        // Convert HTTP status and error body into a structured exception.
        return response.createException()
                .flatMap(error -> Mono.<OrderView>error(error));
    }
}
~~~

Design rationale:

1. **204/404:** `releaseBody()` explicitly documents discarding the response content. `Mono.empty()` emits zero elements, **not** an `OrderView` with null fields.
2. **2xx other than 204:** `bodyToMono(OrderView.class)` uses the codec/JSON decoder. In this example, an empty body is treated as a contract error. If the API permits an empty 200 body, adjust to match the contract.
3. **Other statuses:** `createException()` builds an exception appropriate for the HTTP response (such as `WebClientResponseException`), including status and bounded body/headers per decoder and buffer limits.
4. If the JSON is invalid, the codec/deserialization failure travels as an `onError` signal on the Mono; **do not convert it into a 404**.
5. Do not first read the error body with `bodyToMono(String.class)` and then also call `createException()`: the body is a stream that must be consumed on a single clear path.

**Difference from retrieve:** replacing `exchangeToMono` with `retrieve().bodyToMono(OrderView.class)` sends 404 into the error path by default instead of `Mono.empty()`; that is a real business difference, not merely syntax.

### 4.2. Do not return ClientResponse out of the callback

Pattern to **avoid**:

~~~java
// Wrong body lifecycle: ClientResponse escapes the callback.
Mono<ClientResponse> lateResponse = webClient.get()
        .uri("/v1/orders/A-42")
        .exchangeToMono(Mono::just);

// Decoding after callback completion is not guaranteed:
Mono<OrderView> unsafe = lateResponse.flatMap(
        resp -> resp.bodyToMono(OrderView.class));
~~~

Once `exchangeToMono` completes the publisher returned by the callback, any unconsumed body may be released. **Decode or extract the values to retain inside the callback**:

~~~java
Mono<OrderView> correct = webClient.get()
        .uri("/v1/orders/A-42")
        .exchangeToMono(response -> {
            if (response.statusCode().is2xxSuccessful()) {
                return response.bodyToMono(OrderView.class);
            }
            return response.createException()
                    .flatMap(error -> Mono.<OrderView>error(error));
        });
~~~

If you need status and headers, extract them into **standalone values** without retaining the stream:

~~~java
record OrderResult(int status, String etag, OrderView order) {}

Mono<OrderResult> detail = webClient.get()
        .uri("/v1/orders/A-42")
        .exchangeToMono(response -> {
            int code = response.statusCode().value();
            String etag = response.headers().asHttpHeaders().getETag();

            if (!response.statusCode().is2xxSuccessful()) {
                return response.createException()
                        .flatMap(error -> Mono.<OrderResult>error(error));
            }

            return response.bodyToMono(OrderView.class)
                    .map(order -> new OrderResult(code, etag, order));
        });
~~~

Here `etag` is a standalone `String` and the body is decoded into `OrderView` before the callback publisher terminates. If `204` can be valid, add a dedicated branch before requiring a DTO.

## 5. exchangeToFlux: returning an item stream instead of buffering all

`exchangeToFlux` fits endpoints returning multiple elements that the application should process incrementally: NDJSON, JSON streams, or event streams with matching decoders. **Returning a `Flux` does not prove the server is streaming element by element**; that depends on media type, codec, response framing, and producer pacing.

### 5.1. NDJSON with streaming JSON objects

Suppose the server responds with:

~~~http
HTTP/1.1 200 OK
Content-Type: application/x-ndjson

{"id":"A-1","status":"NEW"}
{"id":"A-2","status":"PAID"}
{"id":"A-3","status":"NEW"}
~~~

NDJSON consists of newline-delimited JSON objects. Do not treat it as a single JSON array.

~~~java
import org.springframework.http.MediaType;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Flux;

record OrderView(String id, String status) {}

Flux<OrderView> orders = webClient.get()
        .uri("/v1/orders/stream")
        .accept(MediaType.APPLICATION_NDJSON)
        .exchangeToFlux(response -> {
            if (response.statusCode().is2xxSuccessful()) {
                return response.bodyToFlux(OrderView.class);
            }

            return response.createException()
                    .flatMapMany(error ->
                            Flux.<OrderView>error(error));
        });
~~~

`response.bodyToFlux(OrderView.class)` sits **inside the callback**, keeping the data source bound to the response's lifecycle. Upon subscription, the codec converts incoming NDJSON items into `OrderView` objects as data arrives and decodes.

For endpoints returning `application/json` with a large **array**, the decoder may be able to emit array elements incrementally, though exact buffering/streaming behavior depends on the codec and how the server flushes data. When the contract requires reliable streaming, pick an explicit streaming format such as NDJSON or SSE rather than assuming every JSON array streams immediately.

### 5.2. SSE and non-terminating event streams

A `text/event-stream` endpoint can keep a connection open long-term. When using `exchangeToFlux`, plan how to stop or cancel the stream:

~~~java
import org.springframework.core.ParameterizedTypeReference;
import org.springframework.http.MediaType;
import org.springframework.http.codec.ServerSentEvent;
import reactor.core.publisher.Flux;

Flux<ServerSentEvent<String>> events = webClient.get()
        .uri("/v1/orders/events")
        .accept(MediaType.TEXT_EVENT_STREAM)
        .exchangeToFlux(response -> {
            if (response.statusCode().is2xxSuccessful()) {
                return response.bodyToFlux(
                        new ParameterizedTypeReference<
                                ServerSentEvent<String>>() {});
            }
            return response.createException()
                    .flatMapMany(error ->
                            Flux.<ServerSentEvent<String>>error(error));
        });

// Caller must manage subscription/cancellation of the long-lived stream.
~~~

With SSE and long-lived streams, **you cannot wait for the response body to finish like a small JSON payload**. The application must actively cancel the subscription when a user leaves a view, a job ends, or a deadline expires, and cap concurrent streams to avoid unbounded retention.

### 5.3. Backpressure helps, but does not replace resource limits

Reactive backpressure lets consumers signal demand. However:

- Servers, TCP buffers, and HTTP connectors can buffer data temporarily; backpressure **does not mean zero memory usage**.
- Operations such as `collectList()` **accumulate every element** in RAM, defeating streaming for unbounded results.
- `buffer()`, `window()`, and `publishOn()` alter buffering and scheduling; set explicit capacities and test them.
- `take(10)` can **cancel upstream** after ten items. This is not the same as the server finishing the body; the transport may not keep the connection for reuse depending on cancellation timing and response state.
- Bound the number of concurrent streams, processing rates, and retained bytes/objects in memory.

Bounded consumption example:

~~~java
Flux<OrderView> firstTen = orders.take(10);

Mono<Long> count = orders
        .take(1000) // Explicit business cap in the example.
        .count();
~~~

**Do not subscribe twice to `orders` if you only intend to process once.** `WebClient` publishers are normally *cold*: each new subscription can trigger **a new HTTP request**. Those two lines define **two independent pipelines**; subscribing to both can send two requests to the server rather than sharing one response.

## 6. Why must the response body be consumed or released?

The HTTP client receives responses over connections. Bodies may reside in `DataBuffer` instances backed by transport-managed memory. If a response is neglected, buffers may remain unreleased and connections may not return to the pool promptly.

Common consequences:

- **Connection pool exhaustion:** new requests wait because stale responses still occupy connections.
- **Increased RAM / off-heap memory:** Netty `ByteBuf` and other buffers can retain off-heap memory.
- **Cascading timeouts:** once pools or workers saturate, unrelated requests slow down together.
- **Distorted observability:** headers arrived, yet the uncompleted body drags out call/span durations.

### 6.1. Cleanup rule of exchangeToMono/Flux

The modern Spring WebClient API contract states: **once the `Mono` or `Flux` returned by the `exchangeToMono`/`exchangeToFlux` callback terminates, the response body is checked and any unconsumed portion is released**. This safeguard mitigates the leak risks common with the old `exchange()` API.

However, do not misinterpret this:

1. It **does not permit** returning raw `ClientResponse` outside the callback to decode later.
2. It **does not mean** custom code retaining `DataBuffer` references without releasing them is safe.
3. It **does not guarantee** the TCP connection is always reusable: early cancellation, read errors, or unconsumed bodies can force the transport to discard/close the connection.
4. It **does not eliminate** the cost of a huge response just because the caller ignores the body; releasing can involve draining/discarding or closing the connection depending on the situation.
5. An infinite `Flux` cannot rely on "after completion" for cleanup; manage streaming cancellation and lifecycle explicitly.

### 6.2. Intentionally discarding the body: releaseBody()

Example checking only the status of a health endpoint:

~~~java
import reactor.core.publisher.Mono;

Mono<Integer> statusOnly = webClient.get()
        .uri("/v1/health")
        .exchangeToMono(response -> {
            int code = response.statusCode().value();
            return response.releaseBody().thenReturn(code);
        });
~~~

`ClientResponse.releaseBody()` returns a `Mono<Void>` representing releasing the response body. `thenReturn(code)` emits the status only after the release publisher completes. This code **makes the intent not to decode the body explicit**.

Example treating 404 as "absent":

~~~java
Mono<OrderView> maybeOrder = webClient.get()
        .uri("/v1/orders/A-42")
        .exchangeToMono(response -> {
            if (response.statusCode().value() == 404) {
                return response.releaseBody()
                        .then(Mono.<OrderView>empty());
            }
            if (response.statusCode().is2xxSuccessful()) {
                return response.bodyToMono(OrderView.class);
            }
            return response.createException()
                    .flatMap(e -> Mono.<OrderView>error(e));
        });
~~~

If a 404 carries error JSON you need to inspect, **do not release before parsing it**. Pick one strategy: `bodyToMono(ErrorDto.class)` inside the callback, or `createException()` to retain status and bounded error body.

### 6.3. Automatic release does not mean skipping body discipline

Example:

~~~java
Mono<Integer> status = webClient.get()
        .uri("/v1/health")
        .exchangeToMono(response ->
                Mono.just(response.statusCode().value()));
~~~

With `exchangeToMono`, the unread body is handled by the framework after the returned Mono completes. While valid, writing **`response.releaseBody().thenReturn(...)`** makes the intent clearer for code reviews and resource testing. Do not append `releaseBody()` after already reading `bodyToMono()` on the **same response**: a response body is not a repeatable source.

## 7. Handling DataBuffer directly: the reader owns release

`bodyToMono(MyDto.class)` and `bodyToFlux(MyDto.class)` rely on Spring codecs to manage decoding and buffer cleanup. When reading raw buffers via `bodyToFlux(DataBuffer.class)`, your code takes low-level ownership and **must release buffers after use** whenever pooled/reference-counted buffers are involved.

Example copying binary data chunk by chunk into separate byte arrays:

~~~java
import org.springframework.core.io.buffer.DataBuffer;
import org.springframework.core.io.buffer.DataBufferUtils;
import reactor.core.publisher.Flux;

Flux<byte[]> chunks = webClient.get()
        .uri("/v1/reports/42/binary")
        .exchangeToFlux(response -> {
            if (!response.statusCode().is2xxSuccessful()) {
                return response.createException()
                        .flatMapMany(ex -> Flux.<byte[]>error(ex));
            }

            return response.bodyToFlux(DataBuffer.class)
                    // Protect buffers discarded by operators that support doOnDiscard.
                    .doOnDiscard(
                            DataBuffer.class, DataBufferUtils::release)
                    .map(buffer -> {
                        try {
                            byte[] copy =
                                    new byte[buffer.readableByteCount()];
                            buffer.read(copy);
                            return copy;
                        } finally {
                            // Raw DataBuffer is released immediately after copying.
                            DataBufferUtils.release(buffer);
                        }
                    });
        });
~~~

The example allocates a **new byte array per chunk** and never retains references to released `DataBuffer` instances. If downstream collects every `byte[]` via `collectList()`, RAM still grows with file size; the goal is continuous chunk processing to a file, consumer, or bounded pipeline.

**Release strictly once according to ownership:** `doOnDiscard` is a safety net when an operator drops items; never treat it as an excuse to omit `finally` in the branch that received the buffer. When building complex pipelines with `DataBufferUtils.write(...)`, check which overloads release buffers automatically versus leaving responsibility to the caller. Never release a buffer still owned by a codec or another subscriber.

### 7.1. Never leak InputStream/DataBuffer outside the callback

Avoid:

~~~java
// Lifecycle contract violation: raw response/stream outlives the callback.
Mono<ClientResponse> leaked = webClient.get()
        .uri("/v1/reports/42")
        .exchangeToMono(response -> Mono.just(response));
~~~

Instead, keep a publisher that **consumes the data inside the callback**. When downloading to a file, compose the file-writing stream inside the callback and return metadata/`Path` **after writing finishes**, ensuring explicit buffer release, file-handle closure, cancellation, and I/O error handling. Never return an `InputStream` backed by an expired connection lifecycle.

## 8. Handling HTTP errors accurately with exchangeToMono/Flux

### 8.1. Error statuses do not throw automatically

With `retrieve()`:

~~~java
Mono<OrderView> order = webClient.get()
        .uri("/v1/orders/A-42")
        .retrieve()
        .bodyToMono(OrderView.class);
// Default 4xx/5xx produces an onError signal.
~~~

With `exchangeToMono`:

~~~java
Mono<OrderView> order = webClient.get()
        .uri("/v1/orders/A-42")
        .exchangeToMono(response ->
                response.bodyToMono(OrderView.class));
~~~

The second snippet **lacks any status check**. If upstream returns `404` with a differently structured JSON payload, the code may try to decode error JSON as `OrderView` or raise a decode error that hides the HTTP status; it **does not perform `retrieve`'s default 4xx/5xx mapping**. This is why explicit status branching inside the callback is essential.

### 8.2. createException retains status and headers

~~~java
Mono<OrderView> result = webClient.get()
        .uri("/v1/orders/A-42")
        .exchangeToMono(response -> {
            if (response.statusCode().is2xxSuccessful()) {
                return response.bodyToMono(OrderView.class);
            }
            return response.createException()
                    .flatMap(ex -> Mono.<OrderView>error(ex));
        });
~~~

`createException()` can read the error body to construct a `WebClientResponseException`. This is convenient for surfacing status, headers, and error body within codec bounds. **Do not apply unconditionally** to huge error bodies or sensitive binary payloads: you risk hitting buffer caps, memory overhead, and leaking sensitive content in exception messages or logs.

### 8.3. When only the error code is needed, skip the body

~~~java
Mono<OrderView> result = webClient.get()
        .uri("/v1/orders/A-42")
        .exchangeToMono(response -> {
            int status = response.statusCode().value();

            if (status == 404) {
                return response.releaseBody()
                        .then(Mono.<OrderView>empty());
            }
            if (status == 429) {
                return response.releaseBody()
                        .then(Mono.<OrderView>error(
                                new IllegalStateException(
                                        "Partner rate limit exceeded")));
            }
            if (response.statusCode().is2xxSuccessful()) {
                return response.bodyToMono(OrderView.class);
            }
            return response.createException()
                    .flatMap(ex -> Mono.<OrderView>error(ex));
        });
~~~

In the 429 branch, the example uses a simple exception. Production code should use an exception carrying **status, validly parsed Retry-After, upstream name, and error code**, without storing sensitive details. If the error body includes a `retryable` flag or custom error code, parse it **once** inside the callback and build a domain exception per contract.

### 8.4. Branches to distinguish

| Condition | Viable handling | What not to do |
| --- | --- | --- |
| `200` + JSON object | `bodyToMono(Dto.class)` | Keep response to decode later |
| `200` + NDJSON | `bodyToFlux(Dto.class)` | `collectList()` on an unbounded stream |
| `204 No Content` | `releaseBody().then(Mono.empty())` | Attempt to parse a required JSON body |
| `404 Not Found` | Return empty or domain error per contract | Treat every 404 as success automatically |
| `429/503` | Inspect status/Retry-After, release body or createException | Infinite retries / sleeping on the event loop |
| `400/415` | Return input/media-type error | Retry the exact invalid request |
| `301/302/307/308` | Verify redirect policy/Location, method/body | Forward tokens to untrusted hosts |
| Connection failure/timeout | Handle transport exception | Assume server never received POST |
| Body decode failure | Codec exception | Mask failure as an unexplained `Mono.empty()` |

## 9. Memory limits: maxInMemorySize is not a total download cap

When decoding a large JSON object or string, Spring codecs may need to buffer data; configuring a limit helps prevent accidentally accumulating oversized payloads on the heap:

~~~java
import org.springframework.web.reactive.function.client.WebClient;

WebClient client = WebClient.builder()
        .baseUrl("https://api.partner.example")
        .codecs(configurer ->
                configurer.defaultCodecs()
                        .maxInMemorySize(512 * 1024))
        .build();
~~~

`maxInMemorySize` is a **limit on codec-level decoding/buffering operations**, not a socket-level guarantee that "every response is at most 512 KB". In streaming, total bytes may exceed this limit while each individual item or buffered chunk must stay within the codec budget. Oversized inputs can trigger `DataBufferLimitException` when a codec must buffer past the threshold.

For comprehensive protection, also add:

1. **Business payload size limits** on client/server when the contract defines max bytes.
2. **Item count and per-item size limits** for NDJSON/JSON streams.
3. **Concurrency limits** on active downloads/streams and pipeline buffers.
4. **Timeouts/deadlines** so connections are never held indefinitely.
5. **Backpressure and cancellation** when consumers stop taking data.
6. **No raw response body logging** or oversized String/Base64 copies.

A `Flux<Dto>` works well for large datasets **only when the subscriber processes incrementally**. Calling `collectList()` on a Flux still retains every element in RAM regardless of item-by-item decoding.

## 10. Cancellation, timeouts, and dropped-connection risks

Suppose a consumer only wants five items:

~~~java
Flux<OrderView> firstFive = webClient.get()
        .uri("/v1/orders/stream")
        .exchangeToFlux(response -> {
            if (response.statusCode().is2xxSuccessful()) {
                return response.bodyToFlux(OrderView.class);
            }
            return response.createException()
                    .flatMapMany(ex -> Flux.<OrderView>error(ex));
        })
        .take(5);
~~~

After the fifth item, `take(5)` can cancel the upstream subscription. **Early cancellation is not the same as the server finishing the body.** Spring and the connector must clean up held buffers; the transport may have to terminate the exchange and close the connection instead of returning it to the pool for reuse.

With Reactor timeout:

~~~java
import java.time.Duration;
import java.util.concurrent.TimeoutException;
import reactor.core.publisher.Mono;

Mono<OrderView> timed = webClient.get()
        .uri("/v1/orders/A-42")
        .exchangeToMono(response -> {
            if (response.statusCode().is2xxSuccessful()) {
                return response.bodyToMono(OrderView.class);
            }
            return response.createException()
                    .flatMap(ex -> Mono.<OrderView>error(ex));
        })
        .timeout(Duration.ofSeconds(3));
~~~

Operator `timeout` bounds **the time to receive a signal according to operator semantics** (e.g., Mono waiting for completion), cancelling upstream on expiration. However, it does not replace connector **connect timeout, response timeout, or pool acquire timeout**. In complex or retried pipelines, be explicit about whether a deadline covers **one attempt** or the entire operation.

A timeout **does not prove the server never processed a POST**. For side-effecting calls, check idempotency keys or business state before reissuing.

### 10.1. Do not block the event loop

`WebClient` is reactive. Never call `block()` on a Reactor Netty event loop or inside reactive callbacks to wait for an HTTP response; this causes thread starvation and deadlocks. If an application is purely synchronous, consider `RestClient`, or block only at an appropriate synchronous boundary with full awareness of concurrency implications.

Operations such as blocking file I/O, image/ZIP processing, or blocking DB calls must be offloaded to an appropriate scheduler or switched to asynchronous APIs. Still, shifting onto `boundedElastic()` will not fix memory leaks caused by unreleased `DataBuffer` instances.

## 11. Retries: control subscriptions and body replayability

Publishers from WebClient are usually **cold**. With `retryWhen(...)`, Reactor can **resubscribe** to the source publisher, creating a new HTTP exchange.

~~~java
import java.time.Duration;
import org.springframework.web.reactive.function.client.WebClientResponseException;
import reactor.core.publisher.Mono;
import reactor.util.retry.Retry;

Mono<OrderView> safeGet = webClient.get()
        .uri("/v1/orders/A-42")
        .exchangeToMono(response -> {
            if (response.statusCode().is2xxSuccessful()) {
                return response.bodyToMono(OrderView.class);
            }
            return response.createException()
                    .flatMap(ex -> Mono.<OrderView>error(ex));
        })
        .retryWhen(Retry.backoff(2, Duration.ofMillis(200))
                .filter(error ->
                        error instanceof WebClientResponseException ex
                        && ex.getStatusCode().value() == 503));
~~~

This illustrates an **idempotent GET**, retrying only status 503 up to two additional times under the condition. Production policies must also consider `Retry-After`, jitter, overall deadlines, and interaction with transport-level retries. Never count only Java subscriptions; verify actual request counts on the server.

For POST/PUT/PATCH with a body, resubscription also depends on **whether the body publisher can emit identical bytes again**. A `Flux<DataBuffer>` backed by a one-shot source or non-rewindable `InputStream` may send corrupted or empty payloads on the second attempt. Moreover, **a replayable body does not make an operation safe to repeat**: on a transaction-creating POST, the server may already have processed the first attempt before the client observed an error.

Separate three questions:

- Is this error/status **transient and worth retrying**?
- Can the request body be **faithfully replayed**?
- Is the operation **idempotent or protected by server-side deduplication**?

Retry only when all three conditions, attempt caps, and deadlines hold.

## 12. Observability and security inside exchangeToMono/Flux pipelines

Inside the callback, you have access to `ClientResponse.statusCode()` and headers, but never turn them into logs containing sensitive data.

~~~java
Mono<OrderView> observed = webClient.get()
        .uri("/v1/orders/{id}", "A-42")
        .exchangeToMono(response -> {
            int status = response.statusCode().value();
            // Emit status, route template, dependency name to metrics.
            // Do not log Authorization, Cookie, body, or URLs containing tokens.

            if (response.statusCode().is2xxSuccessful()) {
                return response.bodyToMono(OrderView.class);
            }
            return response.createException()
                    .flatMap(ex -> Mono.<OrderView>error(ex));
        })
        .doOnError(error -> {
            // Classify error class; avoid printing raw body or tokens.
        });
~~~

| Metric/signal | What does it reflect? | Limitation |
| --- | --- | --- |
| HTTP status | Server returned headers with status | Does not guarantee the body finished reading |
| Overall publisher duration | Time until subscription completes/errors/cancels | May include decode/consumer time, distinct from time-to-headers |
| `WebClientResponseException` error | HTTP status mapped to an error | Not synonymous with a connection failure |
| `WebClientRequestException` error | Request failed in execution layer | Does not prove server never received the body |
| `DataBufferLimitException` | Decoding/buffering exceeded cap | Does not mean transport corrupted the body |
| Pool pending/active connections | Connection demand and resource pressure | Connector-dependent; WebClient facade alone does not expose all details |
| Flux item count | Items received by consumer | Not total bytes sent by server if cancelled early |
| Retry count | Source resubscriptions or policy retries | Must reconcile against actual HTTP request counts |

Never put `Authorization`/`Cookie` or raw bodies into metric labels or traces. Use upstream name, HTTP method, URI template, status class, exception class, and non-sensitive correlation IDs. For JSON containing PII, never dump payloads into logs or exceptions merely because decoding failed.

## 13. Sensible WebClient and connector configuration

Example WebClient using Reactor Netty as connector and bounding response wait time:

~~~java
import java.time.Duration;

import org.springframework.http.client.reactive.ReactorClientHttpConnector;
import org.springframework.web.reactive.function.client.WebClient;

import reactor.netty.http.client.HttpClient;

HttpClient netty = HttpClient.create()
        .responseTimeout(Duration.ofSeconds(5))
        .followRedirect(false);

WebClient webClient = WebClient.builder()
        .baseUrl("https://api.partner.example")
        .clientConnector(new ReactorClientHttpConnector(netty))
        .codecs(configurer ->
                configurer.defaultCodecs()
                        .maxInMemorySize(512 * 1024))
        .build();
~~~

Reactor Netty's `responseTimeout` does not replace **overall transaction deadlines**, nor does it guarantee pool acquire or connect timeouts. Configure those on `ConnectionProvider`, TCP/SSL clients, and the business layer as needed. Timeout values in examples are for learning only; measure the real upstream and establish SLOs/budgets.

`followRedirect(false)` lets the application observe 3xx responses instead of having the transport silently follow `Location`. On redirects carrying a request body—especially POSTs across hosts—verify method/body preservation, credential scope, HTTPS downgrades, and replayability. Never allow automatic redirects to private/loopback hosts or non-allowlisted endpoints when inputs can influence URLs.

**Resource management:** share WebClient/connectors at the right scope. If creating custom connection providers or event-loop resources, the application must manage their shutdown; never instantiate a fresh Reactor Netty client and resource set per API call.

## 14. Testing with MockWebServer and StepVerifier

Tests that only mock `ClientResponse` exercise status-mapping branches, yet fail to prove real HTTP body transmission and decoding. **MockWebServer** opens a local HTTP socket, serves scripted responses, and records raw requests. **StepVerifier** subscribes to `Mono`/`Flux` and asserts items, errors, and completion/cancellation.

Examples below use Spring WebFlux 6.1+, Reactor Test/JUnit 5, and **MockWebServer 4.12.x** (package `okhttp3.mockwebserver`). OkHttp 5 may use a different artifact/package for MockWebServer: align with your project's test dependencies rather than mixing imports blindly.

### 14.1. Reference dependencies

~~~groovy
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-webflux")
    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("io.projectreactor:reactor-test")
    testImplementation("com.squareup.okhttp3:mockwebserver:4.12.0")
}
~~~

This Gradle snippet assumes a **project configured with the Spring Boot plugin/BOM** managing starter and Reactor versions. Without Spring Boot, declare Spring WebFlux, Reactor Netty, and compatible versions explicitly; do not assume the snippet runs standalone in every build.

### 14.2. Testing GET 200, 404, and error status

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.util.concurrent.TimeUnit;

import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import okhttp3.mockwebserver.RecordedRequest;

import org.junit.jupiter.api.Test;
import org.springframework.web.reactive.function.client.WebClient;
import org.springframework.web.reactive.function.client.WebClientResponseException;

import reactor.test.StepVerifier;

class WebClientExchangeTest {

    @Test
    void maps200ToDtoAnd404ToEmpty() throws Exception {
        MockWebServer server = new MockWebServer();
        server.start();

        try {
            WebClient client = WebClient.builder()
                    .baseUrl(server.url("/").toString())
                    .build();
            OrdersReader reader = new OrdersReader(client);

            server.enqueue(new MockResponse()
                    .setResponseCode(200)
                    .addHeader("Content-Type", "application/json")
                    .setBody("{\"id\":\"A-42\",\"status\":\"PAID\"}"));

            StepVerifier.create(reader.findById("A-42"))
                    .expectNextMatches(o ->
                            "A-42".equals(o.id())
                            && "PAID".equals(o.status()))
                    .verifyComplete();

            server.enqueue(new MockResponse()
                    .setResponseCode(404)
                    .addHeader("Content-Type", "text/plain")
                    .setBody("not found: ignored body"));

            StepVerifier.create(reader.findById("missing"))
                    .verifyComplete();

            RecordedRequest first =
                    server.takeRequest(1, TimeUnit.SECONDS);
            RecordedRequest second =
                    server.takeRequest(1, TimeUnit.SECONDS);

            assertNotNull(first);
            assertNotNull(second);
            assertEquals("GET", first.getMethod());
            assertEquals("/v1/orders/A-42", first.getPath());
            assertEquals("/v1/orders/missing", second.getPath());
            assertEquals(2, server.getRequestCount());
        } finally {
            server.shutdown();
        }
    }

    @Test
    void createsExceptionFor503() throws Exception {
        MockWebServer server = new MockWebServer();
        server.start();
        try {
            WebClient client = WebClient.builder()
                    .baseUrl(server.url("/").toString())
                    .build();

            server.enqueue(new MockResponse()
                    .setResponseCode(503)
                    .addHeader("Content-Type", "text/plain")
                    .setBody("unavailable"));

            StepVerifier.create(new OrdersReader(client)
                            .findById("A-42"))
                    .expectErrorMatches(error ->
                            error instanceof WebClientResponseException ex
                            && ex.getStatusCode().value() == 503)
                    .verify();
            assertEquals(1, server.getRequestCount());
        } finally {
            server.shutdown();
        }
    }
}
~~~

The test uses `StepVerifier` to **actually subscribe**, triggering the HTTP requests. Two responses are enqueued and the requests are verified via `RecordedRequest`. The 404 branch receives a text body, yet `OrdersReader` **releases the body** before completing with `Mono.empty()`; the test verifies business behavior and request count. Because it does not directly measure every native buffer release, use appropriate resource instrumentation when testing for memory leaks.

### 14.3. Testing exchangeToFlux with NDJSON

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.util.concurrent.TimeUnit;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;

import org.springframework.http.MediaType;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

// Inside a @Test method declaring throws Exception:
MockWebServer server = new MockWebServer();
server.start();
try {
    WebClient client = WebClient.builder()
            .baseUrl(server.url("/").toString())
            .build();

    server.enqueue(new MockResponse()
            .setResponseCode(200)
            .addHeader("Content-Type", "application/x-ndjson")
            .setBody(
                    "{\"id\":\"A-1\",\"status\":\"NEW\"}\n"
                    + "{\"id\":\"A-2\",\"status\":\"PAID\"}\n"));

    Flux<OrderView> stream = client.get()
            .uri("/v1/orders/stream")
            .accept(MediaType.APPLICATION_NDJSON)
            .exchangeToFlux(response -> {
                if (response.statusCode().is2xxSuccessful()) {
                    return response.bodyToFlux(OrderView.class);
                }
                return response.createException()
                        .flatMapMany(ex ->
                                Flux.<OrderView>error(ex));
            });

    StepVerifier.create(stream)
            .expectNextMatches(order ->
                    "A-1".equals(order.id()))
            .expectNextMatches(order ->
                    "A-2".equals(order.id()))
            .verifyComplete();

    assertEquals(1, server.getRequestCount());
} finally {
    server.shutdown();
}
~~~

This snippet assumes `OrderView` is defined as in section 4.1 within the test class or shared package. The test verifies **two objects decoded** from NDJSON rather than collecting the entire response into a `List`.

### 14.4. Testing a body-discarding branch without leaks

A useful test returns a large response body (within test bounds) while extracting only the status:

~~~java
Mono<Integer> code = client.get()
        .uri("/v1/health")
        .exchangeToMono(response ->
                response.releaseBody()
                        .thenReturn(response.statusCode().value()));

StepVerifier.create(code)
        .expectNext(200)
        .verifyComplete();
~~~

Then issue subsequent requests on the same WebClient to verify the client continues operating smoothly. **Do not conclude solely from a second request passing that no native-memory leak exists**; combine pool/memory instrumentation and bounded repetition tests.

### 14.5. Testing timeouts and cancellation

Use `MockResponse.setHeadersDelay(...)` or `setBodyDelay(...)` to simulate slow responses, then assert timeout error signals with `StepVerifier` according to configured operator/connector timeouts. Example:

~~~java
import java.time.Duration;
import java.util.concurrent.TimeoutException;
import reactor.test.StepVerifier;

Mono<OrderView> timed = reader.findById("A-42")
        .timeout(Duration.ofMillis(100));

StepVerifier.create(timed)
        .expectError(TimeoutException.class)
        .verify(Duration.ofSeconds(5));
~~~

The snippet only illustrates the **assertion**: the test must configure the server to delay long enough rather than replying with 200 immediately. `verify(Duration...)` is the **test assertion timeout itself**, not the application's HTTP timeout. In network tests, use well-separated delays and proper synchronization to avoid flakiness; never rely on arbitrary `Thread.sleep` timings as the sole pass/fail condition.

For `Flux` cancellation, you can test:

~~~java
StepVerifier.create(stream)
        .expectNextCount(1)
        .thenCancel()
        .verify();
~~~

`stream` must be a configured streaming source in the test. Also inspect connector resources if the goal is verifying cancellation does not hold connections; a passing `StepVerifier` alone does not prove all native buffers were released.

## 15. Mandatory error and test matrix

| Scenario | WebClient branch | What to verify |
| --- | --- | --- |
| `200` small JSON | `exchangeToMono → bodyToMono(DTO)` | DTO matches schema; body consumed |
| `200` multi-line NDJSON | `exchangeToFlux → bodyToFlux(DTO)` | Items arrive in contract order |
| `204 No Content` | `releaseBody().then(Mono.empty())` | Does not decode empty JSON |
| `404` treated as absent | `releaseBody()` then empty | Does not throw 4xx when contract specifies absent |
| `404` treated as error | `createException()` | Exception carries HTTP status |
| `429` with `Retry-After` | Inspect header, map structured error | No infinite retry; budget enforced |
| `503` text body | `createException()` or release + custom error | HTTP status not confused with connection error |
| Malformed JSON | `bodyToMono`/`bodyToFlux` throws decode error | Not disguised as success/empty |
| Large response | Bounded streaming | No unbounded `collectList()` or huge `bodyToMono(String)` |
| Raw DataBuffer | Manual chunk reading | Buffers released per ownership, including on discard |
| Subscriber cancels early | `take(n)`/`thenCancel()` | Response/connector cleaned up per lifecycle |
| Slow body read | Connector/operator timeout | No infinite hang or stalled stream |
| GET 503 retry | Filtered `retryWhen` | Attempt count accurate; overall deadline honored |
| POST timeout after upload | No blind retry | Idempotency or status check used |
| Cross-origin redirect | Connector policy | No credential or body leakage |
| Multiple subscriptions | Cold publisher | HTTP request count reflects subscription count |

In production environments, test both request and response bodies against a **controlled real server** when simulating network faults. Mocking only `ClientResponse` is insufficient to evaluate connection pools, TLS, or HTTP framing.

## 16. Common programming misconceptions

**"`exchangeToMono` is identical to `retrieve().bodyToMono`."** No. `retrieve` handles 4xx/5xx automatically; the `exchangeToMono` callback must inspect the status and decide.

**"You can return `ClientResponse` outside the callback to decode later."** Incompatible with the `exchangeToMono/Flux` lifecycle: unused body content may be released after the callback publisher completes, making late decoding unreliable.

**"If you don't use the body, you don't need to do anything."** Modern APIs release unconsumed bodies when the callback completes, yet calling `releaseBody()` makes intent explicit and establishes completion ordering before returning the status.

**"Releasing a response always keeps the TCP connection for reuse."** No. Early cancellation, read failures, or unconsumed bodies can force the transport to drop the connection.

**"`bodyToFlux` always uses minimal RAM."** Not if downstream calls `collectList()`, buffers heavily, or a single item exceeds codec limits.

**"`createException` is always safe for unbounded error bodies."** No. Reading error bodies is still subject to memory limits and may retain sensitive data; enforce explicit caps.

**"`DataBuffer` is garbage-collected, so release isn't needed."** False for pooled/reference-counted Netty buffers. When application code handles raw `DataBuffer`s, honor ownership and release rules.

**"A `Mono/Flux` sends HTTP once even if subscribed multiple times."** No. HTTP publishers are usually cold; each subscription can initiate a new call.

**"`retryWhen` makes POST safe."** No. Retries can trigger duplicate side effects; require idempotency, replayable bodies, and deadlines.

**"`TimeoutException` proves the server did not process the POST."** No. The request may have reached and been committed by the server before the client timed out.

**"Blocking on the Reactor event loop to grab a String is harmless for convenience."** Never do it: it risks thread starvation and deadlocks; stay reactive end-to-end or choose a synchronous API.

**"Passing `StepVerifier` proves there are no `DataBuffer` leaks."** Not automatically. Unit/integration tests verify signals; memory/pool instrumentation plus cancellation/error tests are needed to catch leaks.

## 17. Integrated practice

You are building a partner integration client for orders and reports. Implement:

1. **GET single order:** use `exchangeToMono`; parse `OrderView` on 200, emit `Mono.empty()` on 404/204, use `createException()` otherwise. Validate and constrain path IDs before sending.
2. **GET order stream:** API returns `application/x-ndjson`; use `exchangeToFlux` and `bodyToFlux(OrderView.class)`, process incrementally, never collect an unbounded stream.
3. **Status-only call:** use `response.releaseBody().thenReturn(status)` and verify the client handles subsequent requests cleanly.
4. **Raw binary report:** copy `DataBuffer` chunks with release in `finally` or use a file-streaming API verified for ownership; ensure mid-stream cancellation prevents partial files from being treated as complete.
5. **HTTP errors:** test 400, 404, 429, 503, and malformed JSON. Distinguish parse failures from `WebClientResponseException` and transport errors.
6. **Timeouts:** configure connector timeouts and `Mono.timeout` with clear roles; simulate delayed headers and delayed bodies, comparing failure phases.
7. **Cancel Flux:** use `take(10)`/`StepVerifier.thenCancel()` to observe partial consumption; inspect pool and memory metrics.
8. **Retries:** implement bounded retries for GET 503 and measure real request counts; for POST, apply idempotency keys only when supported and keep bodies replayable.
9. **Observability:** record method, URI template, status, duration, attempts, and exception class while redacting tokens/bodies and bounding label cardinality.
10. **Network resilience:** add tests for TCP reset after server receives body, 307/308 redirects, and concurrent requests to verify deadlines and lifecycle.

### Self-check questions

**Question 1.** Why can `exchangeToMono` return empty for 404, whereas `retrieve` raises an error by default?  
**Answer:** `exchangeToMono` delegates decision-making to the callback based on status; `retrieve` maps 4xx/5xx to exceptions by default.

**Question 2.** Can you return a raw `ClientResponse` outside `exchangeToMono` to decode later?  
**Answer:** No. Once the publisher returned by the callback terminates, unconsumed body data may be released; decode inside the callback's publisher.

**Question 3.** When you only need the HTTP status, how should the body be handled properly?  
**Answer:** `response.releaseBody().thenReturn(response.statusCode().value())` makes releasing the body explicit before emitting the status.

**Question 4.** Does `exchangeToFlux` guarantee low RAM usage if the caller invokes `collectList()`?  
**Answer:** No. `collectList()` buffers all items in memory; true streaming requires bounded incremental processing.

**Question 5.** When must `DataBufferUtils.release` be called?  
**Answer:** When your code receives and owns raw `DataBuffer` instances that require release, such as reading bytes inside `map`; never release buffers whose ownership belongs to a codec or another subscriber.

**Question 6.** If `take(5)` cancels a Flux before the server finishes sending the body, is the connection guaranteed to be reused?  
**Answer:** No. The transport may have to close/discard the connection; observe and test actual transport behavior.

**Question 7.** Can `retryWhen` on WebClient re-send an HTTP request?  
**Answer:** Yes. Resubscribing to a cold HTTP publisher can initiate a new exchange; cap attempts and verify idempotency, body replayability, and deadlines.

**Question 8.** Why might `createException()` be unsuitable for multi-GB error bodies?  
**Answer:** It can buffer error body data to build the exception, hitting codec memory limits and risking sensitive-data exposure; release or perform bounded error parsing instead.

> **Key takeaway:** `exchangeToMono` and `exchangeToFlux` give the callback full control over **status, headers, and body**. To stay safe, **decode the body inside the returned publisher**, call `releaseBody()` when ignoring it, manage `DataBuffer` release when handling raw bytes, and define clear completion and cancellation boundaries. Pair bounded streaming, semantically sound timeouts and retries, and real HTTP tests to avoid resource leaks under abnormal network conditions.
