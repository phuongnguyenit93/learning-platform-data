# Synchronous Return Types, ResponseEntity, Mono, and Flux by Adapter

## 1. The Problem: One API, Yet Not Every Client Returns the Same Type

In the **HTTP Interface** chapter of the **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT** module, Spring allows describing HTTP calls via an **annotated Java interface** instead of rewriting the `RestClient.get().uri(...).retrieve()` or `WebClient.get().uri(...).retrieve()` call chain in every adapter. This mechanism is commonly called *HTTP Service Client* or *declarative HTTP interface*.

An interface declares *the call to execute*: method, path, URI variables, headers, request body, and **result type**. `HttpServiceProxyFactory` creates a proxy object implementing the interface; the adapter decides how to execute it via an actual HTTP client.

Choosing the wrong return type can lead to design defects:

- Using `Mono<Item>` in an interface bound to `RestClientAdapter` even though the adapter only supports synchronous contracts.
- Using synchronous `Item` via `WebClientAdapter` on an event-loop thread, causing the thread to block.
- Using `Item` when status `202`, `Location`, or `Retry-After` headers are needed for orchestration.
- Using `Flux<Item>` as though the server definitely streams element by element even though it actually returns one huge JSON array.
- Returning `ResponseEntity<T>` and assuming all `4xx/5xx` statuses will be returned normally, overlooking the default status handler.
- Discarding `Mono<Void>` without subscribing, leaving the delete/update command **unsent**.

In this module, choosing return types must align with designing reliable HTTP clients: accurate HTTP/business contracts, clear timeouts and retries, body/connection management, credential security, observability, and testing under abnormal network conditions.

**Scope:** examples use **Spring Framework 6.1–6.2**, Java 17+, and Reactor (when choosing reactive); for Spring 7 or newer APIs, verify your project version's Javadoc. `RestClient` and `RestClientAdapter` exist since Spring 6.1; `HttpServiceProxyFactory` and HTTP interfaces exist since Spring 6.0.

## 2. Components and Responsibilities in HTTP Interface Architecture

An HTTP interface does not directly open sockets, own a connection pool, or decide the entire HTTP policy.

~~~mermaid
flowchart TD
    A["Java interface @HttpExchange / @GetExchange"] --> B["HttpServiceProxyFactory"]
    B --> C{"Configured adapter"}
    C --> D["RestClientAdapter"]
    C --> E["WebClientAdapter"]
    D --> F["Synchronous RestClient"]
    E --> G["Reactive WebClient"]
    F --> H["ClientHttpRequestFactory / JDK, Apache, ..."]
    G --> I["Reactive ClientHttpConnector / Reactor Netty, ..."]
    H --> J["DNS, TCP, TLS, proxy, pool, HTTP"]
    I --> J
    J --> K["Server returns status, headers, and body"]
    K --> L["Adapter maps to interface return type"]
~~~

Components:

| Component | Primary Role | What Not to Infer |
| --- | --- | --- |
| `@HttpExchange`, `@GetExchange`, ... | Describe HTTP requests via annotations | Does not automatically pick the client transport |
| `HttpServiceProxyFactory` | Create a proxy implementing the interface | Is not an HTTP server or connection pool |
| `RestClientAdapter` | Bridge to synchronous `RestClient` | Does not natively support `Mono/Flux` reactive contracts |
| `WebClientAdapter` | Bridge to `WebClient` and Reactor | Does not mean every call is automatically non-blocking if return types are synchronous |
| `ResponseEntity<T>` | Holds status, headers, and decoded body | Does not disable `4xx/5xx` error handling by default |
| `Mono<T>` | Emits at most one result or completes empty | Declaring a Mono does not send the request immediately |
| `Flux<T>` | Emits multiple items while decoding a stream | Does not guarantee items arrive immediately for every media type |

Two fundamental adapter contracts:

- `HttpExchangeAdapter`: methods that execute requests and receive values **synchronously**.
- `ReactorHttpExchangeAdapter`: extends the contract above with `Mono` and `Flux` variants; `WebClientAdapter` implements this contract.

**An interface method is a Java contract, not magic that turns a synchronous transport into reactive streaming.** Return type support depends on the proxy/adapter and response body type.

## 3. Return Type Selection Table by Adapter

Below is the table of primary types documented by Spring Framework for HTTP Service Clients.

| Interface Return Type | `RestClientAdapter` | `WebClientAdapter` | Meaning |
| --- | --- | --- | --- |
| `void` | Yes | Yes; blocks synchronously when calling a method like this | Sends request; returns no body |
| `HttpHeaders` | Yes | Yes; blocks synchronously | Receives response headers, returns no body |
| `T`, e.g., `Item` | Yes | Yes; blocks synchronously | Decodes a single body into an object |
| `ResponseEntity<Void>` | Yes | Yes; blocks synchronously | Receives status and headers |
| `ResponseEntity<T>` | Yes | Yes; blocks synchronously | Receives status, headers, and decoded body |
| `Mono<Void>` | Not a reactive type supported by this adapter | Yes | Completes when request finishes, emits no body |
| `Mono<HttpHeaders>` | No | Yes | Receives response headers asynchronously |
| `Mono<T>` | No | Yes | Emits at most one decoded body |
| `Flux<T>` | No | Yes | Decodes multiple items depending on streaming capability |
| `Mono<ResponseEntity<Void>>` | No | Yes | Receives status and headers asynchronously |
| `Mono<ResponseEntity<T>>` | No | Yes | Receives status, headers, and decoded body asynchronously |
| `Mono<ResponseEntity<Flux<T>>>` | No | Yes | Receives metadata first, keeps body as a stream |

**Key takeaway:** synchronous types can still be invoked through `WebClientAdapter`, yet the proxy must wait for the result and will **block the calling thread**. A service handling requests on an event loop should generally use reactive types; conversely, a synchronous servlet application may prefer `RestClientAdapter` and synchronous return types to simplify flow.

The table does not cover every custom type. With the reactive adapter, Spring can support additional asynchronous types registered via `ReactiveAdapterRegistry`, though you must not assume any arbitrary generic class is understood as reactive.

### 3.1. Quick Decision Tree

~~~mermaid
flowchart TD
    A{"Does the caller run on a reactive event loop?"}
    A -- "Yes" --> B{"Does the server return one or many items?"}
    A -- "No / synchronous" --> C{"Need HTTP status/headers?"}
    B -- "One / none" --> D["Mono<T> or Mono<Void>"]
    B -- "Many / streaming" --> E{"Need headers/status early?"}
    E -- "No" --> F["Flux<T>"]
    E -- "Yes" --> G["Mono<ResponseEntity<Flux<T>>>"]
    C -- "No" --> H["T or void"]
    C -- "Yes" --> I["ResponseEntity<T/Void> or HttpHeaders"]
    D --> J["WebClientAdapter"]
    F --> J
    G --> J
    H --> K["RestClientAdapter"]
    I --> K
~~~

This is a default guide; it does not forbid `WebClientAdapter` from using synchronous types inside a controlled synchronous boundary. If doing so, pay close attention to blocking timeouts and thread-starvation risk.

## 4. Creating a Synchronous Interface and Binding to RestClientAdapter

### 4.1. Describing the HTTP contract via annotations

Suppose a Catalog system has endpoints:

- `GET /v1/items/{sku}`: retrieves one product.
- `GET /v1/items/{sku}` where the caller wants both status and headers.
- `POST /v1/items/reservations`: creates a stock reservation, returning `201` or `202` per contract.
- `DELETE /v1/items/reservations/{id}`: cancels a reservation.

Java interface:

~~~java
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestHeader;
import org.springframework.web.service.annotation.DeleteExchange;
import org.springframework.web.service.annotation.GetExchange;
import org.springframework.web.service.annotation.HttpExchange;
import org.springframework.web.service.annotation.PostExchange;

record Item(String sku, String name, int available) {}
record ReserveItem(String sku, int quantity) {}
record Reservation(String id, String state) {}

@HttpExchange(
        url = "/v1/items",
        accept = MediaType.APPLICATION_JSON_VALUE)
public interface CatalogSyncApi {

    @GetExchange("/{sku}")
    Item find(@PathVariable("sku") String sku);

    @GetExchange("/{sku}")
    ResponseEntity<Item> findWithMetadata(
            @PathVariable("sku") String sku);

    @GetExchange("/{sku}")
    HttpHeaders headers(
            @PathVariable("sku") String sku);

    @PostExchange(
            url = "/reservations",
            contentType = MediaType.APPLICATION_JSON_VALUE)
    ResponseEntity<Reservation> reserve(
            @RequestBody ReserveItem command,
            @RequestHeader("Idempotency-Key") String key);

    @DeleteExchange("/reservations/{id}")
    ResponseEntity<Void> cancel(
            @PathVariable("id") String reservationId);
}
~~~

**Java note:** to place all declarations in a single standalone Java file, omit `public` from the interface or place the interface inside `CatalogSyncApi.java`; the records in the example are package-local data types. Class/interface names can follow your application's conventions.

Advantages of using annotations:

- Route, HTTP method, and media types are described in one place.
- `@PathVariable` ensures the SKU is handled as a URI variable rather than free-form string concatenation.
- `@RequestBody` and `@RequestHeader` describe per-call data.
- Method return types show **what level of information the call site requires**.

Do not confuse this with `@RestController`: this is a **client-side HTTP** interface. Spring can use similar annotations for server-side controllers in suitable setups, yet an HTTP client interface does not automatically register a server endpoint.

### 4.2. Creating a proxy with RestClientAdapter

~~~java
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.web.client.RestClient;
import org.springframework.web.client.support.RestClientAdapter;
import org.springframework.web.service.invoker.HttpServiceProxyFactory;

RestClient restClient = RestClient.builder()
        .baseUrl("https://catalog.partner.example")
        .defaultHeader(HttpHeaders.ACCEPT,
                MediaType.APPLICATION_JSON_VALUE)
        .defaultHeader("X-Client-Name", "integration-app")
        .build();

RestClientAdapter adapter = RestClientAdapter.create(restClient);

CatalogSyncApi catalog = HttpServiceProxyFactory
        .builderFor(adapter)
        .build()
        .createClient(CatalogSyncApi.class);

Item item = catalog.find("SKU-17");

ResponseEntity<Item> withMeta =
        catalog.findWithMetadata("SKU-17");

int status = withMeta.getStatusCode().value();
String etag = withMeta.getHeaders().getETag();
Item decoded = withMeta.getBody();
~~~

In this snippet:

1. `RestClient` defines base URL, headers, request factory/connections, and status handlers.
2. `RestClientAdapter.create(restClient)` turns the client into a synchronous adapter for the proxy.
3. `HttpServiceProxyFactory.builderFor(adapter)` builds the factory for Spring 6.1+.
4. The proxy implements the interface; calling `catalog.find(...)` **performs synchronous I/O** and waits for the result.
5. `ResponseEntity<Item>` preserves status, headers, and decoded body for further inspection by the caller.

**Do not create a new proxy and RestClient per request.** Configure them at startup/DI, reusing the client and connection pool. The layer owning the HTTP transport is responsible for proper shutdown.

### 4.3. Why not simply return Item?

If the adapter only needs an item and non-2xx HTTP statuses are mapped to errors, `Item` suffices. However, if the endpoint uses headers like `ETag` or `Location`, returning only `Item` discards metadata the business layer may need.

A method can return:

~~~java
ResponseEntity<Item> response = catalog.findWithMetadata("SKU-17");

if (response.getStatusCode().is2xxSuccessful()) {
    String etag = response.getHeaders().getETag();
    Item value = response.getBody();
    // Process per contract and check whether value is null.
}
~~~

Do not assume `getBody()` is guaranteed non-null just because the status is 200. The server might return an empty body, JSON `null`, or a body violating the contract. The adapter layer still needs DTO validation.

## 5. DTO, HttpHeaders, void, and ResponseEntity in Synchronous Environments

### 5.1. Returning T: focusing on data

~~~java
@GetExchange("/{sku}")
Item find(@PathVariable("sku") String sku);
~~~

Suitable when:

- The endpoint is expected to return a representation with a clear schema.
- The caller does not need the status and headers of a successful response.
- Error statuses already have a dedicated mapping policy on `RestClient`.
- Business results reside in the body and are validated before further processing.

To return a list:

~~~java
@GetExchange("/search")
java.util.List<Item> search(
        @org.springframework.web.bind.annotation.RequestParam("q")
        String query);
~~~

A parameterized type like `List<Item>` lets Spring retain the generic type from the method signature when selecting a converter. Avoid raw `List` or unparameterized `ResponseEntity`, as it becomes difficult to determine the exact decoded type.

**Do not treat `T` as "never null."** For empty or nullable bodies, behavior depends on the framework, converter, and contract. Resource absence via 404 remains an HTTP error by default; if you want to model `Optional<Item>`, decide explicitly in the adapter/service rather than inferring it from the return type.

### 5.2. Returning HttpHeaders: caring only about metadata

~~~java
@GetExchange("/{sku}")
HttpHeaders headers(@PathVariable("sku") String sku);
~~~

The proxy executes the request and returns headers; the response body is not provided to the caller. This is not an automatic HTTP HEAD operation: **the HTTP method remains GET** as annotated. If the API supports HEAD, declare HEAD explicitly:

~~~java
@HttpExchange(method = "HEAD", url = "/{sku}")
HttpHeaders head(@PathVariable("sku") String sku);
~~~

`HttpHeaders` does not contain the status; if you also need the HTTP status, return `ResponseEntity<Void>`.

### 5.3. Returning void: completing the call without needing a body

~~~java
@DeleteExchange("/reservations/{id}")
void cancelWithoutResult(
        @PathVariable("id") String reservationId);
~~~

A method returning `void` **still sends the request and handles errors per the adapter**. It does not mean the client fires "fire-and-forget" without knowing whether the server responded. Use it when the contract allows discarding success status/body and only cares about success vs. exception at the API level.

With HTTP `202 Accepted`, `void` is usually a poor choice if the caller needs an operation ID to track the job.

### 5.4. Returning ResponseEntity<Void>: preserving status without retaining body

~~~java
@DeleteExchange("/reservations/{id}")
ResponseEntity<Void> cancel(
        @PathVariable("id") String reservationId);
~~~

Appropriate when the contract may return `200/202/204` and the caller needs to distinguish them or needs headers such as `Location`, `ETag`, or correlation ID. For example:

~~~java
ResponseEntity<Void> response = catalog.cancel("R-17");
int status = response.getStatusCode().value();

if (status == 202) {
    // Request accepted; track the job if required by contract.
} else if (status == 204) {
    // No body; completion semantics defined by contract.
}
~~~

With `ResponseEntity<T>` and `ResponseEntity<Void>`, 4xx/5xx statuses **are not automatically placed into a normal ResponseEntity** if `RestClient` uses its default status handler. They usually raise an exception before the method returns; see the error-handling section.

## 6. Difference Between HTTP Response and Business Outcome

Choosing the right return type is necessary but insufficient.

| Scenario | HTTP | Possible Proxy Return | Correct Conclusion |
| --- | --- | --- | --- |
| Fetch an item | 200 + JSON | `Item` or `ResponseEntity<Item>` | Validate item per contract |
| Synchronous reservation creation | 201 + JSON | `ResponseEntity<Reservation>` | Can be completed if business state confirms |
| Async job creation | 202 + operation ID | `ResponseEntity<Reservation>` | **PENDING**, not necessarily completed |
| Bodyless deletion success | 204 | `void` or `ResponseEntity<Void>` | No body decoding needed |
| Item does not exist | 404 | Usually throws HTTP-status exception | Map to `NOT_FOUND` if domain defines it |
| Rate limit | 429 + Retry-After | Usually throws exception | Decide retry per policy/deadline |
| Server reports JSON error | 200 + `{"state":"REJECTED"}` | DTO decodes successfully | Still a rejected business outcome |
| Socket reset before response | No HTTP status | Transport exception | Do not assign a fake 500 status |

An HTTP interface does not understand `PENDING` or `REJECTED` on its own. The business adapter must decode the DTO and decide.

Clear example using status:

~~~java
ResponseEntity<Reservation> response =
        catalog.reserve(new ReserveItem("SKU-17", 2), "op-991");

Reservation payload = response.getBody();

if (response.getStatusCode().value() == 202) {
    // Persist operation ID/status per contract and await processing.
} else if (response.getStatusCode().value() == 201) {
    // Validate payload.state before treating as completed.
}
~~~

`Idempotency-Key` belongs to **one logical operation**; do not generate a new value on every attempt when the server supports idempotency in this way.

## 7. Creating a Reactive Interface with WebClientAdapter

One API can have the same HTTP endpoints yet a different Java interface to reflect reactive processing flows. Do not force a single interface across all adapters when caller code needs different semantics.

### 7.1. Reactive interface

~~~java
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestHeader;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.service.annotation.GetExchange;
import org.springframework.web.service.annotation.HttpExchange;
import org.springframework.web.service.annotation.PostExchange;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

record Job(String id, String state) {}
record JobEvent(String id, String state) {}
record CreateJob(String externalRef) {}

@HttpExchange(url = "/v1/jobs", accept = MediaType.APPLICATION_JSON_VALUE)
public interface JobsReactiveApi {

    @GetExchange("/{id}")
    Mono<Job> find(@PathVariable("id") String id);

    @GetExchange("/{id}")
    Mono<ResponseEntity<Job>> findWithMetadata(
            @PathVariable("id") String id);

    @GetExchange(
            url = "/events",
            accept = MediaType.TEXT_EVENT_STREAM_VALUE)
    Flux<JobEvent> events(@RequestParam("cursor") String cursor);

    @GetExchange(
            url = "/events",
            accept = MediaType.TEXT_EVENT_STREAM_VALUE)
    Mono<ResponseEntity<Flux<JobEvent>>> eventsWithMetadata(
            @RequestParam("cursor") String cursor);

    @PostExchange(contentType = MediaType.APPLICATION_JSON_VALUE)
    Mono<ResponseEntity<Job>> create(
            @RequestBody CreateJob command,
            @RequestHeader("Idempotency-Key") String key);

    @GetExchange("/{id}")
    Mono<HttpHeaders> headers(@PathVariable("id") String id);
}
~~~

In this example:

- `Mono<Job>` fits a single JSON response.
- `Mono<ResponseEntity<Job>>` fits a single-value response where status, ETag, and request ID are still needed.
- `Flux<JobEvent>` fits an event-stream endpoint declaring `text/event-stream`.
- `Mono<ResponseEntity<Flux<JobEvent>>>` preserves status/headers alongside a body `Flux` that continues emitting events.
- `Mono<HttpHeaders>` provides asynchronous metadata.
- `Mono<ResponseEntity<Job>>` for POST enables distinguishing 201/202, though the body still needs state/operation ID.

This is an example API contract; to decode `JobEvent` over SSE, the server must emit events with compatible JSON data and the WebClient codec must be configured appropriately. If the server returns a huge JSON array instead of SSE, streaming behavior will differ.

### 7.2. Creating the WebClientAdapter proxy

~~~java
import org.springframework.http.HttpHeaders;
import org.springframework.web.reactive.function.client.WebClient;
import org.springframework.web.reactive.function.client.support.WebClientAdapter;
import org.springframework.web.service.invoker.HttpServiceProxyFactory;

WebClient webClient = WebClient.builder()
        .baseUrl("https://jobs.partner.example")
        .defaultHeader("X-Client-Name", "integration-app")
        .build();

WebClientAdapter adapter = WebClientAdapter.create(webClient);

JobsReactiveApi jobs = HttpServiceProxyFactory
        .builderFor(adapter)
        .build()
        .createClient(JobsReactiveApi.class);

Mono<Job> pendingResult = jobs.find("J-17");
~~~

Calling `jobs.find("J-17")` returns a `Mono<Job>` representing reactive work; **the request is typically not sent until subscribed to**. In a WebFlux handler, instead of calling `block()`, return the pipeline:

~~~java
public Mono<Job> getJob(String id) {
    return jobs.find(id)
            .map(job -> new Job(job.id(), job.state()));
}
~~~

Calling `map(...)` does not make the HTTP call synchronous. Reactor passes data via signals under the subscribe model.

## 8. Mono<T> and Mono<Void>: Lazy Execution, Empty, and Errors

### 8.1. Mono<T>: at most one item

A `Mono<T>` can:

1. Emit exactly one `T` and complete.
2. Complete empty without emitting `T`.
3. Emit an error signal.

~~~java
Mono<Job> jobMono = jobs.find("J-17")
        .map(job -> {
            if (job.id() == null || job.id().isBlank()) {
                throw new IllegalStateException(
                        "Upstream contract: missing job id");
            }
            return job;
        });
~~~

Do not interpret `Mono.empty()` as HTTP `404`. With `204 No Content`, the body has no value. With 404, WebClient usually emits `WebClientResponseException.NotFound` if default status handling is kept. If you want `404 → resource absent`, implement that decision explicitly in the adapter layer.

### 8.2. Mono<Void>: the request must be subscribed to

A reactive HTTP interface may declare:

~~~java
@DeleteExchange("/{id}")
Mono<Void> delete(@PathVariable("id") String id);
~~~

If you only call:

~~~java
jobsApi.delete("J-17"); // Creates Mono and discards it.
~~~

then in typical scenarios **the request is never executed**, because there is no subscriber. In a WebFlux method, return the result:

~~~java
public Mono<Void> deleteJob(String id) {
    return jobsApi.delete(id);
}
~~~

Or compose it into another pipeline:

~~~java
Mono<String> result = jobsApi.delete("J-17")
        .thenReturn("deleted");
~~~

When downstream subscribes, DELETE runs, and `thenReturn("deleted")` emits only after the operation completes successfully.

**Warning:** "Mono completed successfully" only indicates the HTTP call ended normally according to the adapter/status handlers. If the server returned `202 Accepted`, the business operation may still be in progress.

### 8.3. Mono<ResponseEntity<T>>: reading metadata upon result

~~~java
Mono<String> result = jobs.findWithMetadata("J-17")
        .map(response -> {
            int status = response.getStatusCode().value();
            String etag = response.getHeaders().getETag();
            Job job = response.getBody();

            if (job == null) {
                throw new IllegalStateException(
                        "Expected job body was absent");
            }
            return job.id() + ":" + status;
        });
~~~

`ResponseEntity` is received inside the Mono signal; headers cannot be read before the Mono emits this object. If you need a body stream that has not yet finished while getting headers early, see `Mono<ResponseEntity<Flux<T>>>`.

## 9. Flux<T>: Streaming, Backpressure, and Body Lifecycle

### 9.1. Flux<T> represents a stream of multiple items

In an HTTP interface:

~~~java
@GetExchange(
        url = "/events",
        accept = MediaType.TEXT_EVENT_STREAM_VALUE)
Flux<JobEvent> events(@RequestParam("cursor") String cursor);
~~~

With `text/event-stream`, the server can emit many independent events over time. A consumer can do:

~~~java
Flux<JobEvent> stream = jobs.events("cursor-100")
        .filter(event -> "READY".equals(event.state()))
        .take(5);
~~~

When a subscriber subscribes, the pipeline requests data; after five valid events, `take(5)` typically cancels the upstream subscription. The HTTP transport layer must handle stream cancellation and clean up resources per the connector's contract.

**Backpressure note:** Reactive Streams lets the subscriber regulate data demand. That does not mean the TCP/HTTP server always stops producing immediately when a subscriber is slow, or that zero buffers exist. Configure buffer sizes, read rates, concurrent stream counts, and application deadlines.

### 9.2. A JSON array does not automatically become true streaming

Two response formats are easily confused:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

[{"id":"a"},{"id":"b"},{"id":"c"}]
~~~

and:

~~~http
HTTP/1.1 200 OK
Content-Type: text/event-stream

data: {"id":"a","state":"READY"}

data: {"id":"b","state":"READY"}

~~~

- With `application/json` as a single JSON document, the codec may need to process the document structure, and element-by-element emission depends on the codec/configuration.
- With `text/event-stream`, the response is designed to continuously emit events.
- With newline-delimited JSON or streaming JSON, the server must choose a compatible media type/format, such as `application/x-ndjson` when both sides support it.

Therefore, **choosing `Flux<T>` does not automatically turn an endpoint returning a JSON array into a server-streaming event feed**. Test with the real server, actual payload, and running codec.

### 9.3. Managing unbounded streams

An SSE feed can stay open for hours. Clarify:

- Who creates the subscription and who cancels when the client/user disconnects?
- Is there reconnect/backoff, and does the server support `cursor`/`Last-Event-ID`?
- Are there limits on item count, duration, bytes/buffer, and concurrent active streams?
- If the connection drops mid-stream, can duplicate or lost events occur?
- Is a heartbeat/idle timeout needed to detect silent half-open connections?

If you use `Flux.collectList()` on an unbounded or huge source, the application may **never complete** or allocate unbounded memory. Never use `collectList()` just for "the convenience of returning a list" when total elements and bounds are unknown.

## 10. Mono<ResponseEntity<Flux<T>>>: Metadata First, Progressive Body

This return type is especially important when an endpoint both streams data and carries status and headers:

~~~java
@GetExchange(
        url = "/events",
        accept = MediaType.TEXT_EVENT_STREAM_VALUE)
Mono<ResponseEntity<Flux<JobEvent>>> eventsWithMetadata(
        @RequestParam("cursor") String cursor);
~~~

Meaning of the two asynchronous layers:

1. `Mono<...>` completes the initial phase once enough data arrives to supply a `ResponseEntity` with status/headers and a reference to the body publisher.
2. `ResponseEntity<Flux<JobEvent>>` contains a **`Flux` that still must be consumed** to obtain all events in the body.
3. Upon subscribing to the `Flux`, elements start/continue arriving per the connection lifecycle; if unused, it must be cancelled/cleaned up per contract.

~~~mermaid
sequenceDiagram
    participant Caller as Caller
    participant Proxy as HTTP Interface proxy
    participant Upstream as Upstream HTTP
    Caller->>Proxy: eventsWithMetadata(cursor)
    Proxy-->>Caller: Mono<ResponseEntity<Flux<Event>>>
    Caller->>Proxy: subscribe Mono
    Proxy->>Upstream: HTTP GET /events
    Upstream-->>Proxy: Status + headers
    Proxy-->>Caller: ResponseEntity(status, headers, Flux)
    Caller->>Caller: Inspect status, headers
    Caller->>Proxy: subscribe body Flux
    Upstream-->>Proxy: Event 1, Event 2, ...
    Proxy-->>Caller: onNext(Event)
    Caller-->>Proxy: cancel or onComplete
~~~

Processing example:

~~~java
Mono<Void> processed = jobs.eventsWithMetadata("cursor-100")
        .flatMap(entity -> {
            String requestId = entity.getHeaders()
                    .getFirst("X-Request-ID");

            Flux<JobEvent> body = entity.getBody();
            if (body == null) {
                return Mono.empty();
            }

            return body
                    .take(100)
                    .doOnNext(event ->
                            System.out.println(event.state()))
                    .then();
        });
~~~

This snippet reads up to 100 events and completes; for unbounded sources, add timeouts/cancellation per business requirements. `requestId` should only be logged after validating character set/length; the example omits printing it to avoid untrusted external data.

**Common mistake:** obtaining `ResponseEntity<Flux<T>>` and storing the body in a field long-term without subscribing or cancelling. Doing so can hold onto HTTP resources depending on connector behavior. The right approach is to handle the body within a flow having clear ownership and lifecycle.

### 10.1. Why not use Flux<ResponseEntity<T>>?

`Flux<ResponseEntity<T>>` means something different: *each item* has its own HTTP status/headers. Yet a standard HTTP response has **one status and one set of response headers**, not a separate status per event.

The official HTTP Service Client return-type table supports `Mono<ResponseEntity<Flux<T>>>` to express **one HTTP response with a streaming body**. Do not infer that `Flux<ResponseEntity<T>>` is supported identically by the proxy.

## 11. WebClientAdapter Can Still Return Synchronous Types — at the Cost of Blocking

A `WebClientAdapter` implements both sync and reactive contracts. Thus a method returning:

~~~java
@GetExchange("/{id}")
Job findBlocking(@PathVariable("id") String id);
~~~

can work with a WebClient proxy, yet when calling `findBlocking(...)`, the adapter must wait for the body to decode into a `Job` before returning to the caller.

Consequences:

- Can be suitable in synchronous code with bounded threads and timeouts.
- Should not be used on a Reactor Netty event-loop thread; it can trigger blocking-operation errors or stall request processing.
- Provides no streaming benefit of `Flux` for that method.
- Adds a blocking boundary requiring thread-pool and deadline management like any synchronous call.

In Spring 6.1–6.2, `WebClientAdapter` can be configured with a **block timeout** for synchronous-return methods:

~~~java
import java.time.Duration;
import org.springframework.web.reactive.function.client.support.WebClientAdapter;

WebClientAdapter adapter = WebClientAdapter.create(webClient);
adapter.setBlockTimeout(Duration.ofSeconds(5));
~~~

This is an **adapter-level wait limit for synchronous methods**; it does not replace connect/response/read/write timeouts of the HTTP connector, nor bound the entire upper-layer business retry loop. Spring documentation recommends configuring timeouts on the underlying client for finer control.

**Choose a consistent strategy:** synchronous services can use `RestClientAdapter`; reactive services prefer `WebClientAdapter` with `Mono/Flux`. Do not force a shared API interface to return vague `Object` or `Publisher<?>` just to reuse it everywhere.

## 12. ResponseEntity<T> Does Not Replace HTTP Error Handling

Both `RestClient` and `WebClient` typically treat `4xx/5xx` statuses as exceptions by default, even when the interface declares `ResponseEntity<T>` or `Mono<ResponseEntity<T>>`.

Example response:

~~~http
HTTP/1.1 429 Too Many Requests
Content-Type: application/json
Retry-After: 3

{"code":"RATE_LIMITED"}
~~~

With method:

~~~java
@GetExchange("/{id}")
ResponseEntity<Job> findWithMetadata(@PathVariable("id") String id);
~~~

the caller **should not write** logic assuming `findWithMetadata(...)` always returns a `ResponseEntity` with status 429 to inspect `Retry-After`. Under default configuration, `RestClientResponseException` may be thrown.

Similarly:

~~~java
@GetExchange("/{id}")
Mono<ResponseEntity<Job>> findWithMetadata(
        @PathVariable("id") String id);
~~~

the reactive pipeline usually emits `WebClientResponseException` when the server returns 429, rather than emitting a normal entity.

### 12.1. Error table by transport

| Failure Source | `RestClientAdapter` | `WebClientAdapter` | Real HTTP Status Available? |
| --- | --- | --- | --- |
| HTTP 404/429/503 | Usually `RestClientResponseException` or subtype | Usually `WebClientResponseException` or subtype | **Yes** |
| DNS, connect, TLS, socket I/O | Usually `ResourceAccessException` or related cause | Usually `WebClientRequestException` or related cause | **No**, if no response arrived |
| HTTP 200 with broken JSON | Message conversion/decoding error | Codec/decoding error | Possibly already 200; do not assign fake 500 |
| Timeout after side-effecting POST | Timeout/transport exception | Timeout/error signal per connector/operator | Server outcome may be **UNKNOWN** |
| HTTP 202 with operation ID | HTTP-successful entity/body | HTTP-successful entity/body | Has 202, business operation may be pending |

An HTTP status belongs to an actual response, not a label invented for every exception. If the client received no response and a wrapper assigns `500`, the system miscounts metrics and retries incorrectly.

### 12.2. Configuring status handlers on the underlying client

HTTP interfaces have no `onStatus()` logic in annotations. Instead, configure status handlers on the `RestClient` or `WebClient` supplied to the adapter.

RestClient configuration skeleton example:

~~~java
import org.springframework.http.HttpStatusCode;
import org.springframework.web.client.RestClient;

RestClient restClient = RestClient.builder()
        .baseUrl("https://jobs.partner.example")
        .defaultStatusHandler(
                HttpStatusCode::is5xxServerError,
                (request, response) -> {
                    int status = response.getStatusCode().value();
                    throw new IllegalStateException(
                            "Jobs upstream HTTP " + status);
                })
        .build();

// Then pass RestClientAdapter to HttpServiceProxyFactory.
~~~

Using `defaultStatusHandler` applies a client-wide policy. This example only illustrates status mapping: production needs structured exceptions, safe metadata, causes, and proper timeouts/retries.

WebClient example:

~~~java
import org.springframework.http.HttpStatusCode;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;

WebClient webClient = WebClient.builder()
        .baseUrl("https://jobs.partner.example")
        .defaultStatusHandler(
                HttpStatusCode::is5xxServerError,
                response -> Mono.just(new IllegalStateException(
                        "Jobs upstream HTTP " +
                        response.statusCode().value())))
        .build();

// Then pass WebClientAdapter to HttpServiceProxyFactory.
~~~

With `WebClient`, the handler creates an error signal via `Mono<? extends Throwable>`. Do not arbitrarily read raw error bodies to concatenate into messages; they may contain PII, tokens, large HTML, or non-schema bytes. To extract a business code, cap decoded bytes, check content type, and allowlist fields.

### 12.3. Treating 404 as absence

In a synchronous service:

~~~java
import org.springframework.web.client.HttpClientErrorException;

public Item findOrNull(CatalogSyncApi api, String sku) {
    try {
        return api.find(sku);
    } catch (HttpClientErrorException.NotFound ex) {
        return null; // Or Optional.empty(), per service contract.
    }
}
~~~

In a reactive service:

~~~java
import org.springframework.web.reactive.function.client.WebClientResponseException;

Mono<Job> maybeJob = jobs.find("J-17")
        .onErrorResume(
                WebClientResponseException.NotFound.class,
                error -> Mono.empty());
~~~

`Mono.empty()` here is an explicit domain choice for 404; it is **not** WebClient's default behavior for 404.

## 13. Timeouts, Retries, and Idempotency Are Not Hidden in Return Types

Choosing `Mono<T>` or `ResponseEntity<T>` does not solve safe retries automatically.

### 13.1. Distinguishing timeouts

| Timeout | Scope | Typical Configuration Location |
| --- | --- | --- |
| Connect timeout | Opening TCP/TLS connection per connector | JDK/Apache/Netty transport |
| Response/read timeout | Waiting for response or reading data per connector | RestClient request factory / WebClient connector |
| Reactive pipeline timeout | Time subscriber waits for signal | `Mono.timeout(Duration)`, `Flux.timeout(...)` |
| Synchronous bridge blockTimeout | Time `WebClientAdapter` waits for a sync-return method | `WebClientAdapter.setBlockTimeout` |
| Logical operation deadline | Total time for requests, retries, backoff, parsing, and reconciliation | Application/service orchestration |

Low-level timeouts do not sum into an overall deadline. A retry policy can issue multiple attempts, so total time can exceed a single request's timeout.

### 13.2. Reactor retry creates additional HTTP attempts

~~~java
import java.time.Duration;
import org.springframework.web.reactive.function.client.WebClientResponseException;
import reactor.core.publisher.Mono;
import reactor.util.retry.Retry;

Mono<Job> result = jobs.find("J-17")
        .retryWhen(
                Retry.backoff(2, Duration.ofMillis(200))
                        .filter(error ->
                                error instanceof
                                        WebClientResponseException ex
                                && (ex.getStatusCode().value() == 429
                                    || ex.getStatusCode().value() == 503)))
        .timeout(Duration.ofSeconds(5));
~~~

In this example, `Retry.backoff(2,...)` allows **at most 2 retries** after the initial attempt. The outer `timeout(5s)` covers the preceding retry chain per Reactor semantics. In practice, also honor `Retry-After`, backoff/jitter, concurrency limits, and connector timeouts.

**Do not copy this retry to a payment-creating or file-importing `POST`** without an idempotency contract. If a timeout occurs after the body has been sent, the server may have processed it; retrying can create two transactions.

### 13.3. Retrying job-creation APIs

With method:

~~~java
@PostExchange(contentType = MediaType.APPLICATION_JSON_VALUE)
Mono<ResponseEntity<Job>> create(
        @RequestBody CreateJob command,
        @RequestHeader("Idempotency-Key") String key);
~~~

generate `key` per **logical operation** and keep it unchanged across attempts supported by the partner:

~~~java
String idempotencyKey = "op-991"; // Example; generate safely in production.

Mono<ResponseEntity<Job>> created =
        jobs.create(new CreateJob("external-17"), idempotencyKey);
~~~

Upon timeout/cancellation, **do not assume the server never received the request**. Business state may be `UNKNOWN`; prefer querying the operation ID or retrying under the idempotency contract before starting a new operation.

A method returning `void` loses the operation ID/status if the server returns `202`; choose `ResponseEntity<Job>` or `Mono<ResponseEntity<Job>>` when pending state management is required.

## 14. When to Use Flux Without Calling collectList

Suppose a system returns millions of records as an event stream:

~~~java
Flux<JobEvent> events = jobs.events("cursor-100");
~~~

Mistake:

~~~java
Mono<java.util.List<JobEvent>> all = events.collectList();
// If stream is unbounded: never completes, memory grows.
~~~

Instead of collecting everything, process item-by-item under backpressure:

~~~java
Mono<Long> countReady = jobs.events("cursor-100")
        .take(1000)
        .filter(event -> "READY".equals(event.state()))
        .count();
~~~

If an API uses standard pagination returning a bounded JSON array, `List<JobEvent>` in a sync interface or `Mono<List<JobEvent>>` in a reactive interface may make more sense, with server-side and client-side count/size bounds.

**A Flux is not always better than Mono<List<T>>.** Choose based on response semantics, item count, production rate, streaming requirements, and memory limits.

## 15. Security and Observability with HTTP Interface

An annotated interface makes call sites look clean, yet URI, header, and body risks remain intact.

### 15.1. Configure per dependency

Do not hardcode URLs/Authorization tokens inside the interface when the same contract targets multiple environments or destinations. Example:

~~~java
RestClient restClient = RestClient.builder()
        .baseUrl("https://jobs.partner.example")
        .defaultHeader("X-Client-Name", "integration-app")
        .build();
~~~

Attach tokens for the right origin/identity at the HTTP client layer or a controlled request interceptor. Never share an interceptor that unconditionally attaches a bearer token across different hosts or across redirects outside an allowlist.

### 15.2. Fields worth logging

| Field | Example | Notes |
| --- | --- | --- |
| `dependency` | `jobs-provider` | Preconfigured, low cardinality |
| `operation` | `createJob`, `getJob` | From logical method, not raw URL |
| `routeTemplate` | `/v1/jobs/{id}` | Does not expose real IDs in path |
| `httpStatus` | `200`, `202`, `429` | Present only when an HTTP response actually arrived |
| `failureKind` | `HTTP_STATUS`, `TLS`, `TIMEOUT`, `DECODE` | Structured classification |
| `attempt` | `1`, `2` | Counts logical attempts, distinct from transport retries |
| `elapsedMillis` | `173` | Measured via monotonic clock / telemetry |
| `providerRequestId` | Bounded and sanitized value | Do not use as a metric label |

Never log Authorization, Cookie, raw URLs containing tokens/queries, file uploads, sensitive response bodies, or unsanitized exception messages.

### 15.3. Observing streaming differs from unary calls

A request returning `Flux<JobEvent>` may run for hours. Measure:

- Time from subscription to receiving response headers.
- Time to first item.
- Number of items received and inter-event latency.
- Stream lifetime and termination reason (complete, error, cancel).
- Subscription/cancellation counts and concurrency limits.

Do not lump an unbounded stream's lifetime into a standard "HTTP request latency" metric without clarifying its meaning. With `Mono<ResponseEntity<Flux<T>>>`, **the Mono emitting the entity does not mean the body stream has ended**.

## 16. Testing Synchronous Interfaces with MockRestServiceServer

To verify annotations, URI variables, methods, and proxy deserialization, use `MockRestServiceServer` with a `RestClient.Builder`:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.http.MediaType;
import org.springframework.test.web.client.MockRestServiceServer;
import org.springframework.web.client.RestClient;
import org.springframework.web.client.support.RestClientAdapter;
import org.springframework.web.service.invoker.HttpServiceProxyFactory;

import static org.junit.jupiter.api.Assertions.*;
import static org.springframework.test.web.client.match.MockRestRequestMatchers.*;
import static org.springframework.test.web.client.response.MockRestResponseCreators.*;

class CatalogSyncApiTest {

    @Test
    void mapsInterfaceToGetAndDto() {
        RestClient.Builder builder = RestClient.builder()
                .baseUrl("https://catalog.test");

        MockRestServiceServer server =
                MockRestServiceServer.bindTo(builder).build();

        CatalogSyncApi api = HttpServiceProxyFactory
                .builderFor(
                        RestClientAdapter.create(builder.build()))
                .build()
                .createClient(CatalogSyncApi.class);

        server.expect(requestTo(
                "https://catalog.test/v1/items/SKU-17"))
                .andExpect(method(org.springframework.http.HttpMethod.GET))
                .andRespond(withSuccess(
                        "{\"sku\":\"SKU-17\","
                                + "\"name\":\"Demo\","
                                + "\"available\":5}",
                        MediaType.APPLICATION_JSON));

        Item item = api.find("SKU-17");
        assertEquals("SKU-17", item.sku());
        server.verify();
    }
}
~~~

Order matters: **bind the mock server to the builder before calling `build()`**, then create the proxy from the `RestClient` using the test request factory. If `RestClient` is built first, the mock request factory may not be attached to that instance.

This test verifies interface mapping and decoding at the API level; it does not prove real DNS/TCP/TLS, proxies, or connection timeouts. Separate integration tests with an HTTP test server and production-like transport configuration are required.

### 16.1. Testing ResponseEntity status/headers

Create a mock response returning `201 Created` and header `Location: /v1/items/reservations/R-17`, then assert:

~~~java
ResponseEntity<Reservation> result =
        api.reserve(new ReserveItem("SKU-17", 1), "op-991");

assertEquals(201, result.getStatusCode().value());
assertNotNull(result.getHeaders().getLocation());
assertNotNull(result.getBody());
~~~

The snippet above is an **illustrative assertion section**, assuming `server.expect(...).andRespond(...)` and `api` fixtures are already set up. Also test 202 and 204 to avoid confusing pending/completed. For 404/429/503, assert the exception type and policy rather than expecting `ResponseEntity` to always return normally.

## 17. Testing Reactive HTTP Interfaces with StepVerifier

You can mock WebClient's `ExchangeFunction` layer to test entirely offline, or use MockWebServer/WireMock when transport verification is needed.

Example creating a WebClient with a fake exchange function:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpStatus;
import org.springframework.web.reactive.function.client.ClientResponse;
import org.springframework.web.reactive.function.client.ExchangeFunction;
import org.springframework.web.reactive.function.client.WebClient;
import org.springframework.web.reactive.function.client.support.WebClientAdapter;
import org.springframework.web.service.invoker.HttpServiceProxyFactory;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

import static org.junit.jupiter.api.Assertions.*;

class JobsReactiveApiTest {

    @Test
    void decodesReactiveResult() {
        ExchangeFunction fakeExchange = request ->
                Mono.just(ClientResponse.create(HttpStatus.OK)
                        .header(
                                HttpHeaders.CONTENT_TYPE,
                                "application/json")
                        .body(
                                "{\"id\":\"J-17\","
                                        + "\"state\":\"READY\"}")
                        .build());

        WebClient client = WebClient.builder()
                .baseUrl("https://jobs.test")
                .exchangeFunction(fakeExchange)
                .build();

        JobsReactiveApi api = HttpServiceProxyFactory
                .builderFor(WebClientAdapter.create(client))
                .build()
                .createClient(JobsReactiveApi.class);

        StepVerifier.create(api.find("J-17"))
                .assertNext(job -> {
                    assertEquals("J-17", job.id());
                    assertEquals("READY", job.state());
                })
                .verifyComplete();
    }
}
~~~

Note: `StepVerifier` lives in `reactor-test`. A fake-exchange test checks proxy + codec + reactive signals; **it does not verify real sockets**, TCP response streaming, network reconnects, or connection pools.

### 17.1. Scenarios requiring real testing

| Scenario | `RestClientAdapter` | `WebClientAdapter` |
| --- | --- | --- |
| 200 valid JSON | `T` / `ResponseEntity<T>` accurate data | `Mono<T>` emits DTO and completes |
| 204 No Content | `void` / `ResponseEntity<Void>` | `Mono<Void>` completes without onNext |
| 201 Created, Location header | `ResponseEntity<T>` preserves 201 + Location | `Mono<ResponseEntity<T>>` preserves 201 + Location |
| 202 Accepted with operation ID | Domain must return PENDING | Domain must return PENDING |
| 404 | Throws HTTP-status exception by default | Emits error signal by default |
| 429 Retry-After | Read header from exception/status handler | Read header from `WebClientResponseException` or custom handler |
| 503 very large error body | Do not buffer/log unboundedly | Bound codec/buffer and error body |
| DNS/TLS/connect failure | Transport error, no HTTP status | Transport error signal, no HTTP status |
| Broken JSON on 200 | Conversion error | Decode error, do not fake HTTP 500 |
| Unsubscribed Mono | Not applicable | Request not yet executed per reactive model |
| SSE emits 5 events then cancels | Sync interface has no `Flux` contract | `take(5)` cancels body stream |
| Mono<ResponseEntity<Flux<T>>> | Not supported | Metadata arrives first, body continues streaming |
| Timeout after POST | Outcome may be UNKNOWN | Outcome may be UNKNOWN |
| Two different upstreams | Do not mix base URL/token | Do not mix base URL/token |

**For SSE**, tests must observe events emitted over time, subscription count, cancellation cleanup, and buffer limits. Do not just test a JSON array pretending to be SSE and conclude `Flux` is streaming properly.

## 18. Common Mistakes and Fixes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Returning `Mono<T>` on `RestClientAdapter` proxy | Adapter lacks matching reactive contract | Use `WebClientAdapter` or synchronous type |
| Using `T` via `WebClientAdapter` on event loop | Can block or raise blocking errors | Use `Mono<T>` |
| Returning `T` when ETag/Location/202 is needed | Loses status/headers | `ResponseEntity<T>` or `Mono<ResponseEntity<T>>` |
| Assuming `ResponseEntity<T>` receives all 4xx/5xx | Fails to handle errors properly | Configure status handlers / catch exceptions |
| Calling `Mono<Void>` and discarding it | Request may never be sent | Return/compose/subscribe with clear ownership |
| Treating `Mono.empty()` as 404 | Swallows errors or misreads empty bodies | Map 404 explicitly at the domain layer |
| Using `Flux<T>` on an arbitrary JSON array | Does not guarantee event-by-event streaming | Choose compatible media type/codec and test with server |
| Calling `collectList()` on an unbounded stream | OOM or infinite wait | Process incrementally, limit event count |
| Reading `Mono<ResponseEntity<Flux<T>>>` and ignoring body Flux | Risk of leaking/holding resources | Consume/cancel body Flux intentionally |
| Returning `Flux<ResponseEntity<T>>` for one HTTP stream | Wrong model for one response with many events | `Mono<ResponseEntity<Flux<T>>>` |
| Retrying POST after timeout without idempotency | Can create duplicate transactions | Idempotency key, operation lookup |
| Classifying DNS/TLS errors as HTTP 500 | Wrong metrics and retries | Classify transport failures separately |
| Hardcoding tokens in annotations/headers | Secret leaks, expiration | Auth provider and per-target policy |
| Creating proxy/client per request | Loses connection reuse, wastes resources | Shared bean, proper shutdown lifecycle |

## 19. Capstone Exercise: Warehouse Import Order System

A service integration application is tasked with creating warehouse import orders via a partner:

- `POST /v1/imports`: returns `201` with completed data or `202` with `operationId`.
- `GET /v1/imports/{id}`: returns JSON for one order and an `ETag` header.
- `GET /v1/imports/events?cursor=...`: returns continuous SSE.
- `DELETE /v1/imports/{id}`: returns `204` when cancelled.
- Upstream occasionally returns `429`; proxies may reset sockets mid-stream.

Requirements:

1. Write a **synchronous interface** bound to `RestClientAdapter`, using `ResponseEntity<ImportResult>` for POST and metadata GET, and `ResponseEntity<Void>` for DELETE.
2. Write a **reactive interface** bound to `WebClientAdapter`, using `Mono<ResponseEntity<ImportResult>>`, `Mono<Void>`, and `Flux<ImportEvent>`.
3. Add a `Mono<ResponseEntity<Flux<ImportEvent>>>` method so callers can read SSE status/headers before processing the body.
4. For POST `202`, return `PENDING` with the operation ID instead of `COMPLETED`.
5. Simulate `404` on GET and explicitly decide whether it is an "absent" result or a contract error; do not swallow all errors.
6. Simulate `429` with `Retry-After`; apply retries within budget and idempotency.
7. Simulate a timeout after a POST already processed by the server; do not create a new transaction with a different idempotency key.
8. Test SSE receiving 10 events, cancelling, and confirming the transport does not keep the stream alive indefinitely.
9. Measure logical operations, HTTP attempts, time-to-first-event, stream termination, status, and error kind; never log tokens/bodies.
10. Run tests with `MockRestServiceServer`/`ExchangeFunction` and a real HTTP test server to verify network behavior.

**Completion criteria:** choose the right return types and adapters, never block the event loop, never abandon bodies, preserve HTTP metadata when needed, distinguish HTTP/transport/business failures, and retry strictly per contract.

## 20. Checklist When Reviewing an HTTP Interface

1. Does the Spring version support `RestClientAdapter.create`/`WebClientAdapter.create` and `HttpServiceProxyFactory.builderFor`?
2. Does the interface accurately describe HTTP methods, URLs, URI variables, headers, and request bodies?
3. Are return types supported by the adapter, rather than assuming "every client has Mono/Flux"?
4. For synchronous results, is `ResponseEntity<T>` needed over `T` to retain status/headers?
5. For bodyless responses, is `ResponseEntity<Void>` preferable to `void`?
6. For `Mono<Void>`, do callers return/compose/subscribe so the request actually runs?
7. For `Flux<T>`, do the server and media type truly support streaming and backpressure?
8. For `Mono<ResponseEntity<Flux<T>>>`, is the body `Flux` consumed/cancelled after receiving headers?
9. Are all 4xx/5xx errors mapped intentionally? Are HTTP statuses distinguished from DNS/TCP/TLS/codec errors?
10. For timeouts, retries, and idempotency, is there an overall policy for the logical operation?
11. Are exceptions and empty signals tested in both sync and reactive paths?
12. Do proxies/clients/transports have clear ownership, lifecycle, and per-dependency configuration?

## 21. Reference Documentation

- [Spring Framework — REST Clients / HTTP Service Clients](https://docs.spring.io/spring-framework/reference/integration/rest-clients.html): interface configuration, adapters, return values table, and status handlers.
- [Spring Framework 6.2 — HttpServiceProxyFactory](https://docs.spring.io/spring-framework/docs/6.2.14/javadoc-api/org/springframework/web/service/invoker/HttpServiceProxyFactory.html): `builderFor` and `createClient`.
- [Spring Framework 6.2 — RestClientAdapter](https://docs.spring.io/spring-framework/docs/6.2.14/javadoc-api/org/springframework/web/client/support/RestClientAdapter.html): synchronous adapter.
- [Spring Framework 6.2 — WebClientAdapter](https://docs.spring.io/spring-framework/docs/6.2.14/javadoc-api/org/springframework/web/reactive/function/client/support/WebClientAdapter.html): reactive adapter.
- [Spring Framework 6.2 — ReactorHttpExchangeAdapter](https://docs.spring.io/spring-framework/docs/6.2.14/javadoc-api/org/springframework/web/service/invoker/ReactorHttpExchangeAdapter.html): reactive contract.
- [Project Reactor — Reference Guide](https://projectreactor.io/docs/core/release/reference/): `Mono`, `Flux`, backpressure, cancellation, retries, and testing.
- [Spring WebClient — retrieve and exchange](https://docs.spring.io/spring-framework/reference/web/webflux-webclient/client-retrieve.html): status handling and body extraction.

## 22. Key Takeaways

1. **HTTP Interface only describes the request contract**; `HttpServiceProxyFactory` and the adapter execute it via RestClient/WebClient.
2. **`RestClientAdapter`** supports synchronous types: `void`, `HttpHeaders`, `T`, `ResponseEntity<Void>`, and `ResponseEntity<T>`.
3. **`WebClientAdapter`** supports the synchronous types above **plus** `Mono<Void>`, `Mono<T>`, `Flux<T>`, `Mono<ResponseEntity<T>>`, and `Mono<ResponseEntity<Flux<T>>>`.
4. **`ResponseEntity<T>`** is needed when callers must inspect HTTP status and headers; it does not skip 4xx/5xx error handling automatically.
5. **`Mono`** describes a reactive operation that may not execute until subscribed to. `Mono.empty()` is not automatically equivalent to HTTP 404.
6. **`Flux`** enables multiple items and backpressure, though actual streaming still depends on the server, media type, decoder, and how subscribers consume it.
7. **`Mono<ResponseEntity<Flux<T>>>`** separates metadata arrival lifecycle from body stream lifecycle; the body must be consumed or cancelled intentionally.
8. **`WebClientAdapter` with sync methods** still blocks synchronously; avoid blocking the event loop.
9. **Timeouts/cancellations and retries** do not prove a side-effecting request was not processed by the server; use idempotency or reconciliation.
10. **Test per adapter** to ensure return types, URIs, response metadata, error signals, and resource lifecycles behave reliably under abnormal network scenarios.

Choosing the right return type for the adapter keeps HTTP Interface concise and contract-reusable while preserving response details, execution consistency, and service integration reliability in real environments.
