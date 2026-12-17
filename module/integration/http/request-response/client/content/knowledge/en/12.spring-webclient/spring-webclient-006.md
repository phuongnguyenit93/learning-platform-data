# bodyToMono, bodyToFlux, and Generic Data Types

## 1. Context and objectives

An HTTP integration client must understand **the shape of the response payload** before deciding how to decode it. An Inventory API might return a single object:

```json
{"sku":"SKU-42","available":8}
```

Another API returns a list:

```json
[
  {"sku":"SKU-42","available":8},
  {"sku":"SKU-43","available":3}
]
```

Or a wrapper containing data and metadata:

```json
{
  "data": [{"sku":"SKU-42","available":8}],
  "requestId": "req-77",
  "nextCursor": "cursor-2"
}
```

Choosing the wrong target type can cause decoding failures, lose pagination metadata, or worse: lose element type information due to **Java type erasure**. In WebClient, the two familiar options are **`bodyToMono(...)`** and **`bodyToFlux(...)`**. When payloads take the form `List<Stock>` or `ApiEnvelope<List<Stock>>`, pay special attention to **`ParameterizedTypeReference`**.

This lesson belongs to the **Spring WebClient** chapter of the **`INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT`** module, targeting reliable HTTP client design: from URIs, headers, methods, and responses to authentication, timeouts, retries, connection management, observability, and testing abnormal network scenarios.

After this lesson, you will be able to:

- Choose `Mono<T>`, `Mono<List<T>>`, or `Flux<T>` appropriately based on the HTTP contract and consumption pattern.
- Decode nested generic responses with `ParameterizedTypeReference<T>` instead of using `List.class` followed by unsafe casts.
- Understand **when an HTTP request actually starts**, when the body is consumed, and the effects of subscription and cancellation.
- Distinguish decoding JSON arrays, NDJSON, and Server-Sent Events (SSE), including backpressure and memory limits.
- Preserve status and headers and handle error bodies, timeouts, and retries per contract rather than merely "getting the DTO".
- Write tests for JSON objects, generic collections, 204/404/429, malformed bodies, streaming, and cancellation.

> **Scope:** Examples use Java 17+, Spring WebFlux/WebClient, and Reactor. APIs such as `ParameterizedTypeReference`, `retrieve()`, `exchangeToMono()`, and `exchangeToFlux()` exist across modern Spring lines; verify your exact Spring/Jackson/Reactor Netty versions when implementing. Example URLs are illustrative, not live APIs.

## 2. WebClient's model: reactive Publisher, not an immediate DTO

`WebClient` provides a reactive HTTP client API. Calling:

```java
Mono<Stock> result = webClient.get()
        .uri("/v1/stocks/{sku}", "SKU-42")
        .retrieve()
        .bodyToMono(Stock.class);
```

**Does not immediately return a `Stock`.** It constructs a `Mono<Stock>` publisher representing the process of sending the HTTP request, receiving the response, and decoding the body **when subscribed to**.

| Reactor type | Maximum items | Well suited for |
| --- | --- | --- |
| `Mono<T>` | 0 or 1 | One DTO, one wrapper, one list, or no body |
| `Flux<T>` | 0 to many | Multiple items, incremental processing or streaming |
| `Mono<List<T>>` | One value that is a list (or empty) | API returning a JSON array needed as a complete collection |
| `Mono<ResponseEntity<T>>` | One response with status, headers, and body | Need HTTP metadata in addition to DTO |
| `Flux<DataBuffer>` | Many byte chunks | Byte-level streaming with explicit buffer and backpressure management |

Diagram:

```mermaid
flowchart TD
    A["Define WebClient call"] --> B["Mono / Flux (publisher)"]
    B --> C["Subscriber subscribes"]
    C --> D["HTTP request is sent"]
    D --> E["Status + headers + response body"]
    E --> F["Codec decodes data"]
    F --> G["onNext: DTO or element"]
    F --> H["onComplete: finished"]
    F --> I["onError: failed"]
```

**Note:** WebClient publishers are typically *cold*: each separate subscription can trigger **a new HTTP request**. Calling `subscribe()` twice or using `retry()` can send multiple requests to the server; design idempotency and attempt budgets carefully, especially for POST.

### 2.1. What Mono/Flux do not do automatically

`Mono`/`Flux` **do not automatically prove** data is valid according to business rules, do not protect write requests from duplicate side effects, do not provide durable caching, and do not guarantee arbitrary code runs on the right thread. Reactive I/O does not make subsequent computations non-blocking.

## 3. Choosing types based on the response contract

| HTTP response body | Common media type | Recommended read call | Result |
| --- | --- | --- | --- |
| Single JSON object | `application/json` | `bodyToMono(Stock.class)` | `Mono<Stock>` |
| Single JSON array | `application/json` | `bodyToMono(new ParameterizedTypeReference<List<Stock>>() {})` | `Mono<List<Stock>>` |
| JSON array processed item-by-item | `application/json` | `bodyToFlux(Stock.class)` | `Flux<Stock>` |
| Wrapper containing `List<Stock>` | `application/json` | `bodyToMono(new ParameterizedTypeReference<ApiEnvelope<List<Stock>>>() {})` | `Mono<ApiEnvelope<List<Stock>>>` |
| Multiple JSON objects, one per line | `application/x-ndjson` | `bodyToFlux(Stock.class)` | `Flux<Stock>` |
| SSE event stream | `text/event-stream` | `bodyToFlux(ServerSentEvent<StockEvent>)` or matching data type | `Flux<...>` |
| `204 No Content` | No body | `bodyToMono(Void.class)` / `toBodilessEntity()` | Empty Mono or bodiless entity |
| Large binary file | `application/octet-stream` | DataBuffer/file streaming per contract | Never force the whole file into a `String` |

**Do not choose `Flux` merely because JSON contains braces.** A single JSON object can contain nested arrays, while a JSON array can be read as **one** `List<T>`. The choice also depends on whether the application needs the full list, pagination metadata, or incremental item processing.

## 4. Foundational example: a single object with bodyToMono

Define DTO:

```java
public record Stock(String sku, int available) {}
```

Create a reusable client:

```java
import org.springframework.http.MediaType;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;

WebClient inventoryApi = WebClient.builder()
        .baseUrl("https://inventory.example.com")
        .defaultHeader("Accept", "application/json")
        .build();

Mono<Stock> stockMono = inventoryApi.get()
        .uri("/v1/stocks/{sku}", "SKU-42")
        .accept(MediaType.APPLICATION_JSON)
        .retrieve()
        .bodyToMono(Stock.class);
```

On subscription, WebClient sends the GET and selects the appropriate codec for the response. On `200` with contract-valid JSON, the publisher emits `Stock` and completes.

**Watch out for:**

1. `bodyToMono(Stock.class)` requires Jackson or an appropriate JSON codec. Missing codecs, mismatched media types, or schema-invalid bodies raise codec/decoding errors.
2. `bodyToMono` **does not validate business invariants** such as `available >= 0`; add a dedicated validation step.
3. On a valid empty body, Mono may complete **without emitting an item**, rather than constructing a `Stock` with `null` fields.
4. In reactive pipelines, return `Mono<Stock>` to the caller/framework; never call `block()` on an event loop just to obtain a synchronous object.

### 4.1. Business data validation

```java
Mono<Stock> validated = stockMono.map(stock -> {
    if (stock.sku() == null || stock.sku().isBlank()
            || stock.available() < 0) {
        throw new IllegalArgumentException(
                "Inventory API returned contract-violating data");
    }
    return stock;
});
```

This validation error is a **data/contract error** even though the server returned status `200`. Do not lump it into "HTTP 500" or connection failures.

## 5. A JSON array: Mono<List<T>> or Flux<T>?

Suppose the endpoint returns:

```http
HTTP/1.1 200 OK
Content-Type: application/json

[{"sku":"SKU-42","available":8},{"sku":"SKU-43","available":3}]
```

### 5.1. Need the whole list: Mono<List<Stock>>

```java
import java.util.List;
import org.springframework.core.ParameterizedTypeReference;
import reactor.core.publisher.Mono;

ParameterizedTypeReference<List<Stock>> stockListType =
        new ParameterizedTypeReference<List<Stock>>() {};

Mono<List<Stock>> stockListMono = inventoryApi.get()
        .uri("/v1/stocks")
        .retrieve()
        .bodyToMono(stockListType);
```

The result is **one** `List<Stock>` value. This is convenient when checking list size, aggregating across all items, or passing to a collection-based algorithm. Still, watch **JSON payload size and memory limits**.

### 5.2. Need item-by-item processing: Flux<Stock>

```java
import reactor.core.publisher.Flux;

Flux<Stock> stocks = inventoryApi.get()
        .uri("/v1/stocks")
        .retrieve()
        .bodyToFlux(Stock.class);

Flux<String> skuStream = stocks
        .filter(stock -> stock.available() > 0)
        .map(Stock::sku);
```

With a suitable Jackson codec, `Flux<Stock>` can emit elements from the JSON array sequentially instead of materializing a full `List<Stock>` in the application layer. Still, **there is no guarantee every proxy, server, or codec delivers items one by one immediately**; an intermediary may buffer the entire response before flushing. Never infer "zero-copy" or constant memory merely because the return type is `Flux`.

### 5.3. Converting a Flux to a List with collectList

```java
Mono<List<Stock>> collected = inventoryApi.get()
        .uri("/v1/stocks")
        .retrieve()
        .bodyToFlux(Stock.class)
        .collectList();
```

`collectList()` **accumulates every element until the Flux completes**. It is convenient for finite lists, yet if the response is an **unbounded SSE/NDJSON stream**, the publisher may never complete while memory grows without bound. To cap item counts, apply stopping conditions (`take(n)`), total size caps, and matching timeout policies.

## 6. Java type erasure: why List.class is not enough

Java generics erase type arguments at runtime (**type erasure**). `List.class` represents only the raw `List` class, carrying no `Stock` element type information.

Pattern to avoid:

```java
// Loses Stock element type at decoding time.
Mono<List> rawList = inventoryApi.get()
        .uri("/v1/stocks")
        .retrieve()
        .bodyToMono(List.class);
```

With standard JSON, elements often deserialize as `Map` instances like `LinkedHashMap`, not `Stock`. Casting fails:

```java
// WRONG: a generic cast does not convert a Map into a Stock.
@SuppressWarnings("unchecked")
List<Stock> stocks = (List<Stock>) rawList.block();
Stock first = stocks.get(0); // Risk of ClassCastException.
```

`ParameterizedTypeReference<List<Stock>>` captures the generic **`Type`** with type arguments for the codec:

```java
ParameterizedTypeReference<List<Stock>> type =
        new ParameterizedTypeReference<>() {};

Mono<List<Stock>> correct = inventoryApi.get()
        .uri("/v1/stocks")
        .retrieve()
        .bodyToMono(type);
```

In Java 17, the variable type enables inference of the generic parameter on the anonymous subclass. If readability suffers or a compiler/version does not infer as desired, write `new ParameterizedTypeReference<List<Stock>>() {}` explicitly.

**Do not look for `Class<List<Stock>>`:** Java has no class literal representing the `Stock` type argument inside `List`. `Class<T>` fits `Stock.class`; `ParameterizedTypeReference<T>` fits `List<Stock>`, `Map<String, Stock>`, or generic wrappers.

## 7. Generic wrappers: ApiEnvelope<List<Stock>>

Many APIs standardize responses:

```json
{
  "data": [
    {"sku":"SKU-42","available":8},
    {"sku":"SKU-43","available":3}
  ],
  "requestId": "req-77",
  "nextCursor": "cursor-2"
}
```

DTOs:

```java
import java.util.List;

public record ApiEnvelope<T>(
        T data,
        String requestId,
        String nextCursor) {}

public record Stock(String sku, int available) {}
```

Decoding full nested types:

```java
import java.util.List;
import org.springframework.core.ParameterizedTypeReference;
import reactor.core.publisher.Mono;

ParameterizedTypeReference<ApiEnvelope<List<Stock>>> envelopeType =
        new ParameterizedTypeReference<
                ApiEnvelope<List<Stock>>>() {};

Mono<ApiEnvelope<List<Stock>>> page = inventoryApi.get()
        .uri("/v1/stocks?pageSize={size}", 20)
        .retrieve()
        .bodyToMono(envelopeType);

Mono<List<Stock>> values = page.map(ApiEnvelope::data);
```

Because **`data` is typed as `List<Stock>`**, the code avoids casting individual `LinkedHashMap` entries. At the same time, `requestId` and `nextCursor` are preserved for pagination and observability.

### 7.1. Pagination is not the same as streaming a single response

An API returning `nextCursor` requires the caller to **send a new HTTP request** for the next page. `bodyToFlux(Stock.class)` does not follow cursors automatically. Turning multiple pages into one `Flux` requires explicit orchestration:

```text
GET /v1/stocks?cursor=...
       -> ApiEnvelope<List<Stock>>
       -> read nextCursor
       -> request next page (if present)
       -> emit items to consumer
```

Bound the page count, detect repeated cursors, apply an overall timeout, and handle mid-pagination errors. Do not confuse a **Flux emitting items within one HTTP response** with a **Flux synthesized across multiple paginated HTTP requests**.

## 8. Other nested generics: Map<String, List<Stock>>

For a response grouped by warehouse:

```json
{
  "HCM": [{"sku":"SKU-42","available":8}],
  "HAN": [{"sku":"SKU-42","available":5}]
}
```

Usage:

```java
import java.util.List;
import java.util.Map;
import org.springframework.core.ParameterizedTypeReference;
import reactor.core.publisher.Mono;

ParameterizedTypeReference<Map<String, List<Stock>>> groupedType =
        new ParameterizedTypeReference<
                Map<String, List<Stock>>>() {};

Mono<Map<String, List<Stock>>> byWarehouse = inventoryApi.get()
        .uri("/v1/stocks/grouped")
        .retrieve()
        .bodyToMono(groupedType);
```

`ParameterizedTypeReference` preserves the generic structure, yet **does not validate the business semantics of keys**. The application must still validate warehouse codes, SKUs, quantities, and required fields.

## 9. bodyToFlux also has an overload for generic types

A `Flux` does not always contain a plain DTO class. Suppose the response is NDJSON where each line is an event with a generic payload:

```json
{"eventType":"STOCK_CHANGED","payload":{"sku":"SKU-42","available":9}}
{"eventType":"STOCK_CHANGED","payload":{"sku":"SKU-43","available":2}}
```

Definitions:

```java
public record StockEvent(String eventType, Stock payload) {}
public record EventEnvelope<T>(String eventType, T payload) {}
```

Reading generic elements:

```java
import org.springframework.core.ParameterizedTypeReference;
import org.springframework.http.MediaType;
import reactor.core.publisher.Flux;

ParameterizedTypeReference<EventEnvelope<Stock>> eventType =
        new ParameterizedTypeReference<EventEnvelope<Stock>>() {};

Flux<EventEnvelope<Stock>> changes = inventoryApi.get()
        .uri("/v1/stocks/changes")
        .accept(MediaType.APPLICATION_NDJSON)
        .retrieve()
        .bodyToFlux(eventType);
```

The contract must specify that the endpoint returns **`application/x-ndjson`** (or a compatible media type supported by Spring codecs). This represents **successive JSON values**, not a single JSON array. If the server returns a JSON array as `application/json`, `bodyToFlux(Stock.class)` may still decode element by element, yet wire-level streaming semantics and intermediary buffering can differ.

## 10. NDJSON, JSON array, and SSE are not the same

| Format | Wire appearance | Common use | Risks |
| --- | --- | --- | --- |
| JSON object | `{"sku":"SKU-42"}` | Single DTO | Schema or media-type mismatch |
| JSON array | `[{"sku":"SKU-42"}, ...]` | Finite list | Oversized array or full server/proxy buffering |
| NDJSON | Each line is a separate JSON object | Continuous feed or large batch | Decoder/line framing, slow consumer, non-terminating stream |
| SSE | `data: {...}` with SSE framing | Server-to-client event tracking | Reconnects, event IDs, heartbeats, duplicate delivery |

**NDJSON** is typically newline-separated JSON values; **SSE** uses `event:`, `id:`, `data:`, and blank lines to delimit events. Do not call `bodyToFlux(Stock.class)` on `text/event-stream` expecting it to preserve all event metadata (`id`, `event`). When SSE metadata matters, use `ServerSentEvent<T>`.

### 10.1. Streams may never complete

On an infinite stream endpoint, `Flux<T>` may emit `onNext` regularly without **ever emitting `onComplete`** while subscribed. Operators such as `collectList()` or `blockLast()` without bounds can hold the request open indefinitely. Define stopping/cancellation conditions, timeouts, or reconnect/checkpoint policies per contract.

## 11. SSE: reading data and metadata with ServerSentEvent<T>

Example SSE response:

```text
event: stock-change
id: evt-1001
data: {"sku":"SKU-42","available":10}

event: stock-change
id: evt-1002
data: {"sku":"SKU-43","available":4}

```

To preserve `id` and `event`:

```java
import org.springframework.core.ParameterizedTypeReference;
import org.springframework.http.MediaType;
import org.springframework.http.codec.ServerSentEvent;
import reactor.core.publisher.Flux;

ParameterizedTypeReference<ServerSentEvent<Stock>> sseType =
        new ParameterizedTypeReference<ServerSentEvent<Stock>>() {};

Flux<ServerSentEvent<Stock>> events = inventoryApi.get()
        .uri("/v1/stocks/events")
        .accept(MediaType.TEXT_EVENT_STREAM)
        .retrieve()
        .bodyToFlux(sseType);

Flux<Stock> dataOnly = events.<Stock>handle((event, sink) -> {
    Stock value = event.data();
    if (value != null) {
        sink.next(value);
    }
});
```

`data()` can be `null`, for example on heartbeat or comment events. Since Reactor forbids emitting `null` via `onNext`, the example uses `handle` to **emit only non-null values** (do not use `map(...).filter(nonNull)`, because `map` already errors when returning `null`). If the application must resume after disconnects, manage `id` and send `Last-Event-ID` **per server contract**; never assume WebClient manages checkpoints or deduplication automatically for every API.

Never apply `retryWhen(...)` blindly to SSE: reconnecting can replay events and cause duplicate business processing. Design **event IDs, checkpoints, deduplication, and reconnect schedules** per contract.

## 12. Mono/Flux and HTTP status: retrieve is more than decoding

With `retrieve()`, WebClient **treats 4xx/5xx responses as errors by default** and turns them into `onError` signals, typically with an appropriate `WebClientResponseException`. That means:

```java
Mono<Stock> stock = inventoryApi.get()
        .uri("/v1/stocks/{sku}", "MISSING")
        .retrieve()
        .bodyToMono(Stock.class);
```

If the server returns `404` with an error body, `stock` **does not emit a `Stock`** populated from error JSON; it emits `onError` under the default policy.

Do not confuse failure categories:

| Scenario | Observable reactive result | Classification |
| --- | --- | --- |
| `200` + valid JSON | `onNext(Stock)` then `onComplete` | HTTP success; proceed to business validation |
| `204` no body | `onComplete` without `onNext` | Valid response with no payload |
| `404`, `429`, `503` | `onError(WebClientResponseException...)` by default | Carries HTTP status/headers and possibly error body |
| DNS/TLS/connect failure | `onError` with request/transport exception | No real HTTP status received |
| `200` + invalid JSON | `onError` at decode, or validation step failure | Decoder/contract error |
| `200` with truncated body | `onError` while reading body | Do not treat response as complete |

**`bodyToMono`/`bodyToFlux` neither validates business rules** nor guarantees a 2xx response is logically valid merely because parsing finished.

## 13. onStatus: reading error bodies and creating structured errors

`WebClient.ResponseSpec.onStatus(...)` translates a status into an application exception. Example handling `429` explicitly:

```java
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;

public final class RateLimitedException extends RuntimeException {
    private final String retryAfter;

    public RateLimitedException(String retryAfter) {
        super("Inventory API reported rate limit");
        this.retryAfter = retryAfter;
    }

    public String retryAfter() { return retryAfter; }
}

Mono<Stock> stock = inventoryApi.get()
        .uri("/v1/stocks/{sku}", "SKU-42")
        .retrieve()
        .onStatus(
                status -> status.value() == 429,
                response -> Mono.just(new RateLimitedException(
                        response.headers().asHttpHeaders()
                                .getFirst("Retry-After"))))
        .bodyToMono(Stock.class);
```

`Retry-After` can be **an integer number of seconds or an HTTP-date**; never use it to retry indefinitely. When the application needs error details from `application/problem+json` or a custom schema, read the error body via `response.bodyToMono(ErrorDto.class)` **inside the handler**, bound size, and avoid logging sensitive data.

### 13.1. Distinguishing HTTP errors from network errors

`WebClientResponseException` represents an HTTP response treated as an error by Spring. Failures before receiving a response surface via `WebClientRequestException` or underlying transport exceptions. Decode or body-stream failures belong to a separate group. Never catch `Throwable` indiscriminately and fabricate status `500` as though the upstream returned `500`.

## 14. exchangeToMono and exchangeToFlux: full control over status/headers/body

When you need custom interpretation of both 2xx and 4xx/5xx responses, `exchangeToMono(...)` or `exchangeToFlux(...)` passes a `ClientResponse` to the callback.

Example where `404` means "not found" while other errors follow error rules:

```java
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;

Mono<Stock> maybeStock = inventoryApi.get()
        .uri("/v1/stocks/{sku}", "SKU-42")
        .exchangeToMono(response -> {
            int status = response.statusCode().value();
            if (status == 404) {
                return Mono.empty();
            }
            if (response.statusCode().is2xxSuccessful()) {
                return response.bodyToMono(Stock.class);
            }
            return response.createException()
                    .flatMap(error -> Mono.<Stock>error(error));
        });
```

Difference from `retrieve()`: **the application defines the status policy** before selecting a body decoder. If the response is `204`, `bodyToMono(Stock.class)` may complete empty; if business logic must distinguish `204` from `404`, do not collapse both into `Mono.empty()` without differentiation.

For lists:

```java
Flux<Stock> activeStocks = inventoryApi.get()
        .uri("/v1/stocks")
        .exchangeToFlux(response -> {
            if (response.statusCode().is2xxSuccessful()) {
                return response.bodyToFlux(Stock.class);
            }
            return response.createException()
                    .flatMapMany(Flux::error);
        });
```

`exchangeToMono/Flux` manages response lifecycle better than leaving raw `ClientResponse` unmanaged; once the publisher returned by the callback terminates, Spring ensures unconsumed body resources are handled. **Never return `ClientResponse` or `DataBuffer` outside the lifecycle without a clear ownership strategy.**

### 14.1. Reading metadata without losing the body

When you need HTTP status, headers, and the decoded payload:

```java
import org.springframework.http.ResponseEntity;
import reactor.core.publisher.Mono;

Mono<ResponseEntity<Stock>> entity = inventoryApi.get()
        .uri("/v1/stocks/{sku}", "SKU-42")
        .retrieve()
        .toEntity(Stock.class);
```

`retrieve().toEntity(...)` retains **default error status handling**, while preserving status and headers for successful responses. Do not switch to `exchangeToMono` just to inspect an `ETag` on `200`; `toEntity` is usually sufficient.

## 15. toEntityList and generic ResponseEntity

For metadata plus a list:

```java
import java.util.List;
import org.springframework.http.ResponseEntity;
import reactor.core.publisher.Mono;

Mono<ResponseEntity<List<Stock>>> listEntity =
        inventoryApi.get()
                .uri("/v1/stocks")
                .retrieve()
                .toEntityList(Stock.class);
```

`toEntityList(Stock.class)` retains status/headers and decodes the body into a `List<Stock>`. If the response is a generic wrapper, use the overload taking `ParameterizedTypeReference<T>`:

```java
import java.util.List;
import org.springframework.core.ParameterizedTypeReference;
import org.springframework.http.ResponseEntity;

ParameterizedTypeReference<ApiEnvelope<List<Stock>>> type =
        new ParameterizedTypeReference<>() {};

Mono<ResponseEntity<ApiEnvelope<List<Stock>>>> pageEntity =
        inventoryApi.get()
                .uri("/v1/stocks")
                .retrieve()
                .toEntity(type);
```

Note that `toEntityList` still collects all items in memory. When processing millions of items or continuous streams, consider `bodyToFlux` with explicit stopping conditions and limits.

## 16. Generic reusable methods: avoiding losing type T

Suppose you write a reusable adapter for multiple endpoints:

```java
public <T> Mono<T> getOne(String path, Class<T> bodyType) {
    return webClient.get()
            .uri(path)
            .retrieve()
            .bodyToMono(bodyType);
}
```

This works for `Stock.class` or `Customer.class`, **but you cannot pass `List<Stock>.class`**.

To support nested generics, add an overload:

```java
import org.springframework.core.ParameterizedTypeReference;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;

public final class TypedHttpReader {
    private final WebClient webClient;

    public TypedHttpReader(WebClient webClient) {
        this.webClient = webClient;
    }

    public <T> Mono<T> get(
            String path,
            ParameterizedTypeReference<T> bodyType) {
        return webClient.get()
                .uri(path)
                .retrieve()
                .bodyToMono(bodyType);
    }
}
```

Usage:

```java
TypedHttpReader reader = new TypedHttpReader(inventoryApi);

Mono<ApiEnvelope<List<Stock>>> response = reader.get(
        "/v1/stocks",
        new ParameterizedTypeReference<
                ApiEnvelope<List<Stock>>>() {});
```

**Security boundary:** taking `path` directly is appropriate only when callers **are trusted** and paths come from a fixed set of endpoints. Never let untrusted user input supply arbitrary URLs/hosts or uncontrolled redirects; prevent SSRF and credential leaks to external upstreams.

**Design boundary:** a generic helper is convenient, yet must not assume every API treats `404`, `429`, or `202` identically. Those semantics belong in **endpoint-contract adapters**, not hidden behind a generic shared helper.

## 17. Subscription, cancellation, and how Flux differs from a list

A publisher can be cancelled when the downstream client disconnects, times out, or an operator like `take(n)` stops needing items.

```java
Flux<Stock> firstTen = inventoryApi.get()
        .uri("/v1/stocks/stream")
        .retrieve()
        .bodyToFlux(Stock.class)
        .take(10);
```

After receiving ten elements, `take(10)` signals cancellation upstream. Reactor/transport can try to halt the HTTP stream and release resources; **there is no guarantee the server immediately stopped producing all data**, especially when data is buffered in transit or proxies.

### 17.1. Reactive Streams signals

- `onNext(T)`: a valid element, never `null`.
- `onComplete()`: the publisher terminated normally.
- `onError(Throwable)`: the publisher terminated with an error.
- `cancel()`: the subscriber no longer wants data; upstream is asked to stop emitting.

`Mono.empty()` and `Flux.empty()` represent **zero items**; they do not specify whether the HTTP status was `204` or `404`. When that distinction matters, use a sum/variant type or a status-bearing `ResponseEntity`.

### 17.2. Do not call subscribe inside a service

Anti-pattern:

```java
public void refreshStock() {
    inventoryApi.get()
            .uri("/v1/stocks/SKU-42")
            .retrieve()
            .bodyToMono(Stock.class)
            .subscribe(stock -> updateDatabase(stock));
}
```

This method returns `void` and turns execution into **fire-and-forget**: callers cannot observe failures, transaction/tracing context may not propagate as expected, and `updateDatabase` may perform blocking I/O on the wrong thread.

Prefer **returning `Mono`/`Flux`** so the caller owns the lifecycle:

```java
public Mono<Void> refreshStock() {
    return inventoryApi.get()
            .uri("/v1/stocks/SKU-42")
            .retrieve()
            .bodyToMono(Stock.class)
            .flatMap(stock -> reactiveRepository.save(stock))
            .then();
}
```

`reactiveRepository.save(stock)` is an illustrative API returning `Mono<?>` to be defined by the application; this snippet is not a standalone class. If the repository is blocking, never assume wrapping it in `flatMap` makes it non-blocking.

## 18. Backpressure is not infinite memory

With `Flux<T>`, a subscriber signals item demand via Reactive Streams. Yet **in-pipeline backpressure does not guarantee all external components obey demand immediately**:

- The server may push data fast or over protocols without per-item flow control.
- HTTP transports, TLS, proxies, and decoders maintain internal buffers.
- Operators such as `collectList`, `buffer`, and `cache` can increase retained memory.
- Slow consumers can induce queuing, memory pressure, or rising latency.

| Operation | Effect | Watch out for |
| --- | --- | --- |
| `map` / `filter` | Transforms each item | Callbacks must not block the event loop |
| `take(n)` | Stops after n items | Upstream cancellation does not roll back server work |
| `limitRate(n)` | Paces upstream demand requests | Not an HTTP requests-per-second rate limiter |
| `collectList()` | Collects all items | Never use unconditionally on infinite Fluxes |
| `buffer(n)` | Batches items | Can increase memory; bound sizes and queues |
| `flatMap(fn, concurrency)` | Runs multiple inner publishers concurrently | When `fn` makes HTTP calls, concurrency bounds fan-out |

Example capping fan-out when fetching stock details:

```java
Flux<String> skuIds = Flux.just("SKU-42", "SKU-43", "SKU-44");

Flux<Stock> details = skuIds.flatMap(
        sku -> inventoryApi.get()
                .uri("/v1/stocks/{sku}", sku)
                .retrieve()
                .bodyToMono(Stock.class),
        4 // At most four concurrent inner publishers in flatMap.
);
```

This limit applies at the `flatMap` operator; the system still needs **quotas, pool limits, retry budgets, and overall timeouts**. Each fan-out subscription can issue a separate HTTP request rather than sharing one JSON stream.

## 19. Decoding limits and body sizes

WebClient uses codecs configured via `ExchangeStrategies` or the builder. On large JSON bodies, a decoder can raise `DataBufferLimitException` when exceeding buffer limits. Configure an appropriate codec budget:

```java
import org.springframework.web.reactive.function.client.WebClient;

WebClient boundedClient = WebClient.builder()
        .baseUrl("https://inventory.example.com")
        .codecs(configurer -> configurer.defaultCodecs()
                .maxInMemorySize(256 * 1024))
        .build();
```

The 256 KiB limit is **illustrative**, not universally right. More importantly, `maxInMemorySize` **is not an application-wide quota for all data**:

- It applies to relevant codec buffering operations as implemented by the decoder, not total item count across a `Flux`.
- `Flux<Stock>.collectList()` can still accumulate huge numbers of `Stock` objects even if each item is small.
- Upstream responses may be compressed; wire byte size differs from decompressed size.
- When reading files or binary streams, use streaming APIs and manage `DataBuffer` release properly to prevent buffer leaks.

Combine protections across layers: `Content-Length` when present, actual read-byte caps, schema constraints, item caps, concurrency caps, and overall deadlines. Never trust `Content-Length` as proof the actual body stays within the header value.

## 20. Timeouts, retries, and idempotency in reactive pipelines

WebClient has no built-in universal business deadline across call chains. There are at least two levels:

1. **Transport timeouts:** TCP connect, response timeout, pool acquisition, or TLS depending on the connector (e.g., Reactor Netty).
2. **Reactor pipeline timeout:** the `timeout(Duration)` operator bounds waiting for publisher signals per operator semantics and placement in the chain.

Reactor Netty example:

```java
import io.netty.channel.ChannelOption;
import java.time.Duration;
import org.springframework.http.client.reactive.ReactorClientHttpConnector;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.netty.http.client.HttpClient;

HttpClient nettyClient = HttpClient.create()
        .option(ChannelOption.CONNECT_TIMEOUT_MILLIS, 2_000)
        .responseTimeout(Duration.ofSeconds(3));

WebClient webClient = WebClient.builder()
        .clientConnector(new ReactorClientHttpConnector(nettyClient))
        .baseUrl("https://inventory.example.com")
        .build();

Mono<Stock> response = webClient.get()
        .uri("/v1/stocks/{sku}", "SKU-42")
        .retrieve()
        .bodyToMono(Stock.class)
        .timeout(Duration.ofSeconds(5));
```

`timeout(Duration)` cancels the subscription if a signal does not arrive in time; **it does not guarantee the server did not execute the request**. For a `Mono` representing one result, it typically bounds total wait for that value/completion; for a `Flux`, the basic timeout operator monitors gaps between signals, **not an absolute deadline across an actively emitting stream**.

### 20.1. Reactor retries can resend HTTP requests

`retry(n)` and `retryWhen(...)` resubscribe upstream on errors. With a typical WebClient publisher, that generates a **new HTTP request**, i.e., another attempt. Never write:

```java
// DANGEROUS on side-effecting POSTs without idempotency.
paymentClient.post()
        .uri("/v1/payments")
        .bodyValue(paymentCommand)
        .retrieve()
        .bodyToMono(PaymentResult.class)
        .retry(3);
```

The server may have committed the transaction while the response was lost. When the publisher resubscribes, the payment could execute again. Retries must consider **API-supported idempotency keys, error types, Retry-After, backoff/jitter, attempt limits, and overall business deadlines**, while accounting for whether gateways or service meshes add their own retries.

### 20.2. Timeouts across pages or multiple APIs

If a workflow reads multiple pages or calls multiple APIs via `flatMap`/`concatMap`, a **per-request** deadline does not bound the entire workflow. Enforce an operation-level deadline and propagate remaining time budgets down to individual attempts where possible.

## 21. Observability and security when decoding generic types

Decoding into `List<T>` or `ApiEnvelope<T>` does not alter observability principles:

- Record **HTTP method, upstream name, normalized route, and status** when a response exists.
- Distinguish HTTP errors from **DNS/TLS/connect/timeout** failures (no response) and from **decode/schema** failures after 2xx.
- Track overall operation latency, attempt count, in-flight requests, emitted item counts, and `DataBufferLimitException` errors.
- Propagate `traceparent` or request IDs per policy; never use unique IDs as high-cardinality metric labels.
- Redact `Authorization`, `Cookie`, `Set-Cookie`, API keys, personal data, and sensitive payloads.
- Do not log raw `ApiEnvelope<List<T>>` objects if they contain personal data or large lists; logging safe metadata and element counts is enough.

**Generics are not a security boundary.** An object decoded into `ApiEnvelope<Stock>` can still carry malicious data, untrusted URLs, or business-rule violations. Validate input URIs, media types, payloads, sizes, and authorization separately.

## 22. Testing with MockWebServer and StepVerifier

An HTTP test server such as **OkHttp MockWebServer** serves scripted responses over a real socket. **Reactor Test `StepVerifier`** asserts `onNext/onError/onComplete` signals without calling `block()` in business code.

JUnit 5 example verifying a JSON array decoded into `List<Stock>`:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.io.IOException;
import java.util.List;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import org.junit.jupiter.api.Test;
import org.springframework.core.ParameterizedTypeReference;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

class StockClientTest {

    record Stock(String sku, int available) {}

    @Test
    void decodesJsonArrayIntoTypedList() throws IOException {
        try (MockWebServer server = new MockWebServer()) {
            server.start();
            server.enqueue(new MockResponse()
                    .setResponseCode(200)
                    .addHeader("Content-Type", "application/json")
                    .setBody(
                            "[{\"sku\":\"SKU-42\",\"available\":8},"
                            + "{\"sku\":\"SKU-43\",\"available\":3}]"));

            WebClient client = WebClient.builder()
                    .baseUrl(server.url("/").toString())
                    .build();

            Mono<List<Stock>> data = client.get()
                    .uri("/v1/stocks")
                    .retrieve()
                    .bodyToMono(
                            new ParameterizedTypeReference<List<Stock>>() {});

            StepVerifier.create(data)
                    .assertNext(stocks -> {
                        assertEquals(2, stocks.size());
                        assertEquals("SKU-42", stocks.get(0).sku());
                        assertEquals(8, stocks.get(0).available());
                    })
                    .verifyComplete();
            assertEquals(
                    "/v1/stocks",
                    server.takeRequest().getPath());
        } catch (InterruptedException error) {
            Thread.currentThread().interrupt();
            throw new AssertionError("Test interrupted", error);
        }
    }
}
```

This example uses **OkHttp 4.x MockWebServer** package conventions; newer MockWebServer versions may change artifact/package names or constructors, so pin compatible test dependencies. If your project does not use MockWebServer, substitute an equivalent HTTP test server. `reactor-test` and a JSON codec must be on the test classpath.

### 22.1. Comparing bodyToFlux on the same JSON array

```java
Flux<Stock> stream = client.get()
        .uri("/v1/stocks")
        .retrieve()
        .bodyToFlux(Stock.class);

StepVerifier.create(stream)
        .expectNext(new Stock("SKU-42", 8))
        .expectNext(new Stock("SKU-43", 3))
        .verifyComplete();
```

This assumes `Stock` and `client` exist and the mock server has **enqueued a separate response** for the new request. Never expect a previously consumed response to serve a second subscription.

## 23. Comprehensive test matrix

| Scenario | Response / condition | Expectation |
| --- | --- | --- |
| JSON object | `200` + `{"sku":"SKU-42","available":8}` | `bodyToMono(Stock.class)` emits one DTO |
| JSON array → list | `200` + `[... ]` | `bodyToMono(ParameterizedTypeReference<List<Stock>>)` preserves element type |
| JSON array → Flux | `200` + `[... ]` | `bodyToFlux(Stock.class)` emits items accurately |
| Generic envelope | `200` + `ApiEnvelope<List<Stock>>` | Parses wrapper, `nextCursor`, and List properly |
| Nested map | `200` + `Map<String, List<Stock>>` | Elements are not `LinkedHashMap` |
| No content | `204` | Mono/Flux completes empty, or entity preserves status |
| Not found | `404` | `retrieve` errors by default; `exchangeToMono` may return empty/NotFound per contract |
| Rate limit | `429` + `Retry-After` | Classifies status and header; no blind retry |
| Server error | `503` + Problem Details | Does not decode error body into `Stock` |
| Wrong content type | `200` + `text/html` | Reports contract/codec error rather than false success |
| Truncated JSON | `200`, connection drops mid-body | `onError`; not treated as completely downloaded |
| NDJSON | Multi-line `application/x-ndjson` | `Flux<T>` emits per framing and decoder |
| SSE with metadata | `text/event-stream`, `id`, `data` | `Flux<ServerSentEvent<T>>` preserves metadata |
| Huge body | Exceeds codec/app limit | Stops/bounds without OOM |
| Infinite Flux | Non-completing SSE stream | Never calls unbounded `collectList`; manages cancellation |
| Multiple subscriptions | Two subscriptions to cold publisher | Verifies server receives two HTTP requests unless shared/cached |
| Retried request | Upstream fails then succeeds | Counts attempts; enforces idempotency and deadline |
| Timeout | Test server stays silent | Distinguishes transport timeout from Reactor timeout |
| Cancelled stream | `take(n)` / subscriber cancel | Releases resources; does not assume server rollback |
| Fan-out | `flatMap` issuing many HTTP calls | Bounds concurrency, request count, and quota |

**Do not check only the count of received DTOs.** Verify actual HTTP request counts on the test server, headers, content types, statuses, element counts, error signals, and that connections/resources are released after cancellation or failure.

## 24. Common misconceptions

| Misconception | Accurate understanding |
| --- | --- |
| "`bodyToMono` only works for a single JSON object." | `Mono<List<T>>` or `Mono<ApiEnvelope<T>>` is still **one value**. |
| "`bodyToFlux` sends one HTTP request per item." | One HTTP response can emit many items; HTTP fan-out occurs only when the pipeline invokes additional calls. |
| "`List.class` is equivalent to `List<Stock>`." | Generic arguments are erased at runtime; use `ParameterizedTypeReference<List<Stock>>`. |
| "Casting `List<Map>` to `List<Stock>` converts elements." | Casting does not convert objects and causes `ClassCastException`. |
| "`Flux` always uses constant memory." | Decoders, buffers, or operators like `collectList` can increase memory usage. |
| "Every Flux eventually finishes so `collectList` completes." | SSE/NDJSON streams can be long-lived or infinite. |
| "JSON array and NDJSON are the same." | A JSON array is one JSON structure; NDJSON is multiple line-delimited JSON values. |
| "`ServerSentEvent<T>` is just DTO T." | SSE also carries event ID, event type, retry metadata, and heartbeats/comments. |
| "Even without subscribe, the request goes out right away." | Normal WebClient publishers require subscription to trigger I/O. |
| "Resubscribing always reuses the old result." | Cold publishers can send a new request; understand share/cache/retry semantics. |
| "HTTP 404 automatically decodes into an error DTO." | `retrieve` emits an HTTP error by default; use `onStatus` or `exchangeToMono` deliberately. |
| "An empty Mono always means 204." | It can also come from an empty body, filter, or mapping 404 to empty. |
| "`timeout` on a Flux is an absolute deadline for the whole stream." | Often bounds gaps between signals; use an explicit overall deadline if required. |
| "Cancelling a Mono/Flux rolls back a server POST." | Cancellation stops client demand; it guarantees nothing about backend state. |
| "`retry(3)` only re-runs the JSON parser." | Resubscription can resend the entire HTTP request. |
| "Successful generic decoding means business-valid data." | Still validate schema, required fields, and domain rules. |

## 25. Pre-implementation checklist

1. **Body contract:** Is the response an object, array, generic wrapper, NDJSON, SSE, or bodyless?
2. **Target type:** `Stock.class` for single objects; `ParameterizedTypeReference<List<Stock>>` or wrapper for nested generics?
3. **Mono vs. Flux:** Do you need the complete collection, per-item processing, or a non-terminating stream?
4. **Status and headers:** Need `ETag`, `Location`, `Retry-After`, or distinguishing `204`/`404`? Use `toEntity` or `exchangeToMono` appropriately.
5. **Codec/media type:** Do codecs support the actual `Content-Type`, charset, SSE framing, and format returned by the server?
6. **Sizes:** Are codec, body, item count, and page limits enforced? Avoid `collectList` on infinite streams.
7. **Concurrency:** Does `flatMap` issuing HTTP calls bound parallelism, quotas, and pools?
8. **Lifecycle:** Does the publisher have a single clear subscriber; are cancellation, body consumption, and buffer release tested?
9. **Timeouts/retries:** Are overall deadlines, write idempotency, backoff, and attempt caps enforced?
10. **Observability:** Are HTTP statuses, transport exceptions, and decode/business failures separated without logging sensitive data?
11. **Tests:** Are mocked responses covering objects/arrays/envelopes, malformed JSON, NDJSON/SSE, 204/404/429/503, and network faults?

## 26. Summary

**`bodyToMono(...)`** fits when expecting **at most one value**, even if that value is `List<T>` or `ApiEnvelope<List<T>>`. **`bodyToFlux(...)`** fits when a response represents multiple elements to process incrementally, including JSON arrays and streaming formats like NDJSON or SSE per contract. Both APIs depend on **codecs, media types, and subscriptions**; Reactor return types do not validate payloads or make retries safe by themselves.

Because Java has **type erasure**, use **`ParameterizedTypeReference<T>`** for generic collections and wrappers to preserve target types such as `List<Stock>`, `Map<String, List<Stock>>`, or `ApiEnvelope<List<Stock>>`. Using `List.class` followed by casting cannot substitute for decoding with full type information.

For reliable HTTP integration clients, combine accurate type selection with **status and header handling**, body/memory limits, backpressure, cancellation, timeouts, and idempotent retries. When you clearly know **what structure the server returns**, **how the subscriber consumes data**, and **how each subscription can emit a new request**, `WebClient` becomes both type-safe and resilient under load or network faults.
