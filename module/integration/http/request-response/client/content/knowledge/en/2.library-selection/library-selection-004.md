# Distinguishing Blocking, Non-Blocking, Asynchronous, and Reactive in HTTP Clients

When integrating services over HTTP, choosing a library often entails choosing how the application uses threads, manages connections, propagates errors, and structures code. The four terms **blocking**, **non-blocking**, **asynchronous**, and **reactive** frequently appear side by side, yet they describe **different dimensions**. An HTTP client can be asynchronous while still holding threads waiting on I/O internally; a reactive API can contain blocking operations; and a client with non-blocking I/O can still be blocked by a caller waiting for the result.

This lesson places these concepts in the context of **designing a reliable HTTP client for service-integration applications**: sending URIs, methods, and headers, receiving responses, error handling, timeouts, retries, connection management, observability, and testing. After this lesson, the reader should be able to:

- Distinguish **whether the calling thread must wait**, **whether I/O holds a thread while waiting on the network**, and **how the API organizes results**.
- Explain why **JDK `HttpClient.send`**, **`sendAsync`**, **Spring `RestClient`**, and **Spring `WebClient`** differ in behavior and usage.
- Select the appropriate model for synchronous apps, high-concurrency workloads, long-lived streams, or reactive pipelines; recognize the mistake of mixing blocking calls into an event loop.
- Apply timeouts, concurrency limits, safe retries, and network testing without confusing them with reactive concepts.

## 1. Four Concepts Answer Four Different Questions

| Concept | Question to Answer | Practical Meaning | Does Not Automatically Guarantee |
| --- | --- | --- | --- |
| **Blocking** | Is the **calling** thread held waiting for the result? | The call returns only after completion or failure; the calling thread cannot execute subsequent code while waiting. | Does not prove the underlying transport uses blocking I/O. |
| **Non-blocking I/O** | Must an execution thread sit waiting for the socket to become ready for reading/writing? | Typically uses events, selectors, and an event loop: when a socket is not ready, the thread does other work and resumes when signaled. | Does not mean the business API returns a Future, nor does it create system-wide backpressure on its own. |
| **Asynchronous** | Is the result delivered **after the call returns**? | A function can return immediately with a Future, callback, or handle; completion is notified later. | Does not prove underlying I/O is non-blocking; does not mean parallel execution across CPUs. |
| **Reactive** | Are data, errors, and completion organized as a **composable stream of signals**? | Uses Publisher/Subscriber, transformation operators, error handling, and demand signaling (backpressure under the Reactive Streams contract). | Does not prove every operator or data source is non-blocking; does not replace connection limits or rate limits. |

Three perspectives must be separated:

1. **API from the caller's view:** does the call return a direct result or a representation of a future result?
2. **How I/O waits:** is a thread held while waiting for a socket or another task, or can the thread return to do other work?
3. **Programming model:** sequential statements, Futures/callbacks, or a composable reactive signal stream?

For example, offloading a synchronous HTTP call to a thread pool lets the outer method return a Future—making it **asynchronous to the caller**—while each worker thread in the pool **remains blocking**. Conversely, many libraries use non-blocking I/O at the transport layer while exposing synchronous methods that wait for the result before returning.

### Blocking Does Not Mean the CPU Is Always Busy

Suppose an HTTP request takes 200 ms for the server to answer and only a few milliseconds of actual processing. With a blocking call, most of those 200 ms are **wait time**, not 200 ms of continuous CPU work. Even when the CPU is idle, the calling thread is not released to handle the next task. This impacts thread count, stack memory, scheduling, and load capacity; it does not mean CPU reaches 100%.

### Asynchronous Does Not Mean Parallel

**Asynchronous** describes receiving results over time. **Parallel** describes executing multiple computations simultaneously across multiple processing units. An event loop can serve many connections asynchronously on few threads without running callbacks in parallel across multiple CPU cores. Conversely, a multi-threaded pool can execute blocking tasks in parallel.

## 2. Placing It in the Lifecycle of an HTTP Request

In the blocking model, the calling thread proceeds only after receiving a response or an exception:

~~~mermaid
sequenceDiagram
    participant A as Application thread
    participant C as HTTP client
    participant S as Remote service
    A->>C: send(request)
    C->>S: HTTP request
    Note over A: Calling thread waits for completion
    S-->>C: HTTP response
    C-->>A: HttpResponse or exception
    Note over A: Resume processing
~~~

In the asynchronous model, the caller can continue immediately after receiving a handle representing the result:

~~~mermaid
sequenceDiagram
    participant A as Application thread
    participant C as HTTP client
    participant S as Remote service
    A->>C: sendAsync(request)
    C-->>A: CompletableFuture
    Note over A: Can do other work
    C->>S: HTTP request
    S-->>C: HTTP response
    C-->>A: Complete Future or signal error
~~~

With **non-blocking I/O**, the difference goes deeper: the transport does not need to dedicate a thread waiting on each request's socket. An event loop typically registers read/write events, processes ready sockets, and returns to serve other connections. That **does not mean** a slow callback or heavy computation magically becomes non-blocking: if code on the event loop calls **`Thread.sleep`**, runs a blocking JDBC query, or waits on a Future, the event loop itself still stalls.

With **reactive**, results are modeled as a sequence of signals: data items (**`onNext`**), successful completion (**`onComplete`**), or failure (**`onError`**). **`Mono<T>`** represents at most one element; **`Flux<T>`** represents zero to many elements. Under the Reactive Streams contract, the consumer can request a specific number of items via **`request(n)`**. This is very useful for streaming responses, though it does not inherently cap the number of independent HTTP requests in flight across the network.

## 3. Examining Common HTTP Clients in Java/Spring

| API / Solution | Programming Interface | Typical Call Behavior | Execution Notes |
| --- | --- | --- | --- |
| **JDK `HttpClient.send`** | Synchronous, returns **`HttpResponse`** | **Blocking** for the calling thread | Does not by itself prove the internal transport always uses blocking sockets. |
| **JDK `HttpClient.sendAsync`** | Asynchronous, returns **`CompletableFuture<HttpResponse>`** | Caller does not wait immediately for the response | Stages can be composed with **`thenApply`**, **`thenCompose`**, **`exceptionally`**; a Future is not a Reactive Streams Publisher. |
| **Spring `RestClient`** | Synchronous fluent API | **Blocking** until the response is received and processed | Request factory/HTTP implementation is configurable; suits imperative flows. |
| **Spring `WebClient`** | Reactive API returning **`Mono`**/**`Flux`** | Typically executes when the Publisher is **subscribed** | With a connector like Reactor Netty, network I/O is typically non-blocking; actual behavior depends on the connector and application operators. |
| **Wrapping `RestClient` in `CompletableFuture.supplyAsync`** | Future on the outside | Calling thread does not wait immediately | The worker running `RestClient` still blocks; the pool must be sized adequately. |
| **Calling `WebClient` followed by `.block()`** | Reactive inside, synchronous result outside | **Blocking** at the **`block()`** call | Transport may still be non-blocking, but freeing the calling thread is lost; never call on an event loop. |

### 3.1. JDK HttpClient: One Client, Two Ways to Receive Results

The example below uses an illustrative endpoint. **`HttpClient`** is reused across requests to leverage connection management; both methods share the same URI, HTTP method, and timeouts. Place this snippet in a Java application supporting **`java.net.http`**:

~~~java
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.concurrent.CompletableFuture;

public final class CatalogHttpClient {
    private final HttpClient client = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(2))
            .build();

    private HttpRequest request() {
        return HttpRequest.newBuilder()
                .uri(URI.create("https://api.example.com/items/42"))
                .header("Accept", "application/json")
                .timeout(Duration.ofSeconds(5))
                .GET()
                .build();
    }

    // Calling thread waits until HTTP completes.
    public String fetchBlocking() throws IOException, InterruptedException {
        HttpResponse<String> response =
                client.send(request(), HttpResponse.BodyHandlers.ofString());
        return checkedBody(response);
    }

    // Returns a Future upfront; runs transformation when HTTP completes.
    public CompletableFuture<String> fetchAsync() {
        return client.sendAsync(request(), HttpResponse.BodyHandlers.ofString())
                .thenApply(this::checkedBody);
    }

    private String checkedBody(HttpResponse<String> response) {
        if (response.statusCode() >= 400) {
            throw new IllegalStateException("Upstream HTTP " + response.statusCode());
        }
        return response.body();
    }
}
~~~

In **`fetchBlocking`**, the calling thread waits for **`send`** to return or throw **`IOException`**/**`InterruptedException`**. In production code, if catching **`InterruptedException`**, preserve the interrupt status where appropriate and cancel work according to application policy.

In **`fetchAsync`**, the call returns a **`CompletableFuture`**; if the request fails or **`thenApply`** throws, the Future completes exceptionally. Calling code can chain further stages or register callbacks. However, calling **`fetchAsync().join()`** or **`get()`** immediately afterward still blocks the thread at that call site; **`sendAsync`** itself cannot stop caller code from blocking.

**`HttpClient`** does not automatically treat HTTP 4xx/5xx as exceptions just because the server returned that status, so the example checks **`statusCode()`** explicitly. Also, connect timeout and request timeout are two distinct limits. This code is illustrative; **`api.example.com`** is a placeholder address, not a guaranteed live service.

### 3.2. Spring RestClient: Sequential, Expressive Code

~~~java
RestClient restClient = RestClient.builder()
        .baseUrl("https://api.example.com")
        .build();

String body = restClient.get()
        .uri("/items/{id}", 42)
        .header("Accept", "application/json")
        .retrieve()
        .body(String.class);

// This line runs once the operation above has returned.
process(body);
~~~

**`RestClient`** has a fluent API, yet it is **not reactive**. Calling **`body(String.class)`** performs a synchronous call and returns the read content, or throws an error. With **`retrieve()`**, 4xx/5xx error responses are mapped to Spring exceptions by default (status handlers can be customized). Connect timeouts, read/response timeouts, pooling, and TLS depend on the chosen **`ClientHttpRequestFactory`** / HTTP client and should not be guessed from **`RestClient`** syntax alone.

Its main advantage is a straightforward control flow with stack traces close to the call site, fitting Spring MVC apps or imperative services. When many slow requests arrive concurrently, evaluate pool size, queues, connection limits, and the cost of waiting threads.

### 3.3. Spring WebClient: Returning a Reactive Pipeline

~~~java
WebClient webClient = WebClient.builder()
        .baseUrl("https://api.example.com")
        .build();

Mono<String> response = webClient.get()
        .uri("/items/{id}", 42)
        .header("Accept", "application/json")
        .retrieve()
        .bodyToMono(String.class)
        .timeout(Duration.ofSeconds(5));

// 'response' is a work description. HTTP typically starts when subscribed.
~~~

**`WebClient`** represents the result as a Publisher. In a typical `WebClient` HTTP pipeline, the request **is not sent merely by declaring the `response` variable**: execution occurs when a subscriber attaches. In a Spring WebFlux controller, you normally **return `Mono`/`Flux`** so the framework manages subscription, data delivery, errors, and cancellation:

~~~java
@GetMapping("/items/{id}")
public Mono<String> getItem(@PathVariable long id) {
    return webClient.get()
            .uri("/items/{id}", id)
            .retrieve()
            .bodyToMono(String.class);
}
~~~

In this example, **`webClient`** is assumed to be a configured dependency injected into the controller. With **`retrieve()`**, 4xx/5xx statuses become error signals by default (typically **`WebClientResponseException`**) rather than traveling down the success branch.

Calling **`subscribe()`** manually and returning before completion easily loses the result, error handling, and request context. Calling **`block()`** inside a handler running on the Reactor Netty event loop can throw errors or stall I/O processing; keep the reactive chain intact across execution boundaries, or deliberately pick an imperative model at the appropriate layer.

**`WebClient` does not mean "everything is non-blocking."** A **`map`** function invoking a blocking library still blocks the thread executing that operator. If you must temporarily integrate a blocking API from a reactive pipeline, offload the blocking work to a dedicated scheduler:

~~~java
Mono<String> wrappedBlockingCall = Mono.fromCallable(() ->
        restClient.get()
                .uri("/items/{id}", 42)
                .retrieve()
                .body(String.class))
        .subscribeOn(Schedulers.boundedElastic());
~~~

This **does not turn `RestClient` into non-blocking I/O**: it only shifts the wait time onto another, bounded worker pool. Import the corresponding types from Spring WebFlux and Reactor. This approach is helpful when bridging legacy systems, though scheduler capacity and outbound connection counts must still be monitored.

## 4. Reactive Streams, Backpressure, and Concurrency Limits

A reactive Publisher delivers data via events under the contract:

1. Subscriber registers (**`onSubscribe`**) and receives a Subscription.
2. Subscriber signals demand with **`request(n)`** (how many items it wants to receive).
3. Publisher emits up to the requested number of items via **`onNext`**, then finishes with **`onComplete`**, or terminates with **`onError`**.
4. Subscriber can **`cancel`** when it no longer needs data.

**Backpressure** coordinates item delivery rates between producer and consumer in a Reactive Streams chain. It shines when a single response emits many items incrementally, such as Server-Sent Events (SSE), NDJSON, or large streams. However, distinct limits must not be confused:

| Mechanism | What Does It Control? | Example |
| --- | --- | --- |
| **Reactive demand/backpressure** | Number of items downstream requests from upstream inside a Publisher pipeline. | Subscriber requests another batch of elements from a `Flux`. |
| **Concurrent request limit** | How many HTTP calls are executing simultaneously. | **`flatMap(..., 8)`** caps the number of concurrently subscribed inner Publishers. |
| **Connection pool / HTTP/2 stream limits** | Number of connections or streams available to a host. | Pool waits for a slot; limits set by client/server. |
| **Rate limiting** | Frequency of outgoing requests over time. | Max 100 requests/second to a partner API. |
| **Timeout** | How long an operation is allowed to take. | Stop waiting for a response past a threshold. |

Example fetching multiple items with **`WebClient`** while bounding active calls inside **`flatMap`**:

~~~java
Flux<Item> items = Flux.fromIterable(ids)
        .flatMap(id ->
                webClient.get()
                        .uri("/items/{id}", id)
                        .retrieve()
                        .bodyToMono(Item.class),
                8);
~~~

Here, **`ids`** is a collection of item IDs and **`Item`** is an application DTO. The number **`8`** bounds concurrent inner subscriptions inside this operator; it **does not guarantee** the endpoint receives at most 8 requests system-wide, because requests from other pipelines or instances still exist. Limiting total load requires adding pooling, bulkheads, rate limits, and deployment policies.

Publisher-layer backpressure also **does not guarantee** controlling the emission rate of every HTTP server. Coordination is also affected by buffers, decoding, transport, HTTP/2 flow control, and whether the server genuinely supports streaming. Calling **`collectList()`** on a long or infinite `Flux` buffers all items in memory; reactive alone does not prevent that issue.

When a subscriber cancels, `WebClient`/connector usually attempts to stop reading and release related resources. However, **client-side cancellation does not mean the server definitely aborts an operation already started**; this is especially critical for creating payments, recording orders, or sending notifications.

## 5. Performance: What Improves and What Does Not?

Suppose an application must send **500 requests/second** to a service with an average response time of **200 ms**. By Little's Law in steady state:

> Concurrent in-flight requests ≈ completion rate × processing time = 500 × 0.2 = **100 requests in flight**.

In an implementation that holds one platform thread per request for the entire HTTP call, roughly 100 in-flight requests can correspond to many waiting threads. Non-blocking I/O reduces the need to tie up threads waiting on connections; **it does not make the server respond faster**, does not magically reduce the required number of connections, and does not guarantee higher throughput if the bottleneck is the server, network, DNS, TLS, pool, or data-processing CPU.

Since **Java 21**, **virtual threads** offer another practical path: blocking code stays sequential yet can handle many I/O-bound operations without dedicating an OS platform thread per task. This is a compelling option for imperative apps with high request concurrency. Virtual threads still do not eliminate connection limits, upstream throughput, memory constraints, timeouts, or cases where a virtual thread gets pinned or holds resources too long.

Similarly, reactive does not replace pool design. Even with only a few event-loop threads, the system still must control **pending requests**, **connection acquisition timeout**, concurrent requests per upstream, buffered response volume, and downstream capacity. In a blocking model, some issues surface as waiting threads; in a non-blocking model, they surface as queues, memory pressure, and rising latency.

### Common Mistakes When Combining Models

| Pattern / Claim | Problem | How to Handle It |
| --- | --- | --- |
| Calling **`sendAsync(...).join()`** immediately at the call site | Forces the calling thread to wait synchronously. | Return the Future upward or compose via **`thenCompose`/`thenApply`** if upper layers support async. |
| Assuming **`CompletableFuture.supplyAsync(() -> restClient...)`** is non-blocking I/O | Executor workers still wait on HTTP. | Name it accurately as an async wrapper; size the executor and bound requests, or use a genuinely async client. |
| Calling **`webClient...block()`** inside a WebFlux handler | Blocks the event loop or throws a runtime error. | Return **`Mono`/`Flux`** and compose operations with **`flatMap`**. |
| Using **`Mono.just(blockingCall())`** to defer blocking work | **`blockingCall()`** runs immediately when creating the Mono, before subscription. | Use **`Mono.fromCallable`** with an appropriate scheduler when wrapping a blocking API is unavoidable. |
| Creating a new **`HttpClient`/`WebClient`** per request | Loses connection reuse and shared configuration; can waste resources. | Create pre-configured clients and reuse them at an appropriate scope. |
| Unbounded **`flatMap`** over thousands of IDs | Can exhaust the connection pool or overload the upstream. | Bound concurrency, monitor the pool, and apply rate limits. |
| Using **`retry`** on all errors | Can amplify outages or repeat unsafe write operations. | Classify errors, cap attempts, use backoff/jitter, and consider idempotency. |
| Assuming every **`Flux`** runs multi-threaded | A Publisher can emit synchronously on the subscribing thread. | Understand schedulers and execution-context switches; measure when needed. |

## 6. HTTP Client Reliability Does Not Depend on Being Reactive

Blocking, async, and reactive clients all require explicit network policies:

**Timeouts.** Separate at least connection establishment time, response/read wait time, and overall operation duration. In JDK HttpClient, **`connectTimeout`** on the builder and **`HttpRequest.Builder.timeout`** have different scopes. With Spring `RestClient`, timeouts depend on the HTTP request factory; with `WebClient`, Reactor's **`Mono.timeout`** across the pipeline differs from connection pool timeouts or Netty response timeouts. Never lump all timeouts into one parameter without checking which layer enforces it.

**Error classification.** Separate DNS/TCP/TLS errors, connection resets, timeouts, HTTP 4xx/5xx statuses, malformed response bodies, and business errors. JDK HttpClient normally returns an **`HttpResponse`** even on 4xx/5xx; **`RestClient.retrieve()`** and **`WebClient.retrieve()`** handle error statuses by default. Normalize error types at the integration boundary so callers do not leak library-specific exceptions everywhere.

**Retries.** Retry only when the cause may be transient and the operation is safe to repeat. GET is naturally a safer candidate than resource-creating POSTs; for POST, you need protocol support for an **idempotency key** or reliable deduplication. Cap total attempts and overall deadline, use exponential backoff with jitter, and evaluate **`Retry-After`** for 429/503 where appropriate. Never retry infinitely or in lockstep while the upstream is overloaded.

**Resources.** Reuse clients; limit connections/streams and concurrent requests; configure buffer sizes, executors/schedulers, and queues; release responses properly with streaming APIs. With blocking APIs, watch thread pools or virtual threads; with reactive, watch event loops and accidental blocking calls.

**Observability.** Track request latency, error rates by type/status, retry counts, connection pool wait times, concurrent requests, timeouts, and tracing/correlation context. Never log auth tokens, cookies, or sensitive data. In reactive pipelines, execution context can hop across threads; do not blindly rely on **`ThreadLocal`** as in sequential flows without proper context propagation.

**Cancellation.** When a client disconnects or a business deadline expires, consider cancelling the Future/Subscription and halting unnecessary downstream work. Client-side cancellation is a resource-saving signal, **not a guaranteed server-side transaction rollback**.

## 7. Choosing a Model for Real-World Contexts

| Context | Often Suitable Choice | Rationale and Conditions |
| --- | --- | --- |
| Plain Java app, moderate request volume, sequential flow | **JDK `HttpClient.send`** | Minimal dependencies, clear code, straightforward exception control; still requires managing timeouts and concurrency. |
| Plain Java needing to call multiple services without holding the calling thread | **JDK `HttpClient.sendAsync`** | **`CompletableFuture`** composes results and errors well without migrating the whole system to Reactor. |
| Spring MVC / imperative services where the team prefers sequential code | **Spring `RestClient`** | Clean Spring integration and intuitive synchronous handling; can pair with virtual threads if supported. |
| Spring WebFlux or a system already using Reactor | **Spring `WebClient`** | Composes pipelines, propagates error/cancel signals, and leverages non-blocking I/O with a suitable connector. |
| Continuous response streams (SSE/NDJSON) needing item-by-item processing | **`WebClient` + `Flux`** | Reads and processes incrementally using reactive operators; still requires evaluating buffers and end-to-end backpressure. |
| Using WebFlux while a dependency is strictly blocking | **Isolate blocking work** or adjust architectural boundaries | **`boundedElastic`** can temporarily isolate calls; measure load and bound resources. |

No option is optimal by name alone. Compare against your **current stack**, concurrent request volume, streaming requirements, operational skills, model-switching cost, and how the library actually implements I/O. With virtual threads, a synchronous model can serve high load with lower complexity; in an end-to-end WebFlux pipeline, keeping Publishers throughout is usually cleaner.

## 8. Testing True Behavioral Properties

HTTP client tests should use a controllable mock server for status codes, latency, and connection drops (such as WireMock or MockWebServer), paired with stack-appropriate test tools. Beyond JSON mapping unit tests, verify these scenarios:

| Scenario | What to Verify |
| --- | --- |
| 200, 204, 404, 429, 500 responses | Statuses are interpreted properly; empty bodies, business errors, and exceptions are not confused. |
| Slow connect or slow server response | Appropriate timeout triggers; requests do not hold resources indefinitely. |
| Mid-stream connection reset, truncated body | Transport error is detected; incomplete data is not accidentally treated as success. |
| Many concurrent requests to one upstream | Concurrency and pool limits engage; no unbounded queuing occurs. |
| Transient failure followed by success | Bounded retries with backoff; no retries on permanent errors or unsafe writes. |
| Cancelling Future/Subscription or client disconnect | Observe resource release; do not assume the server rolled back the operation. |
| Calling a blocking library in a WebFlux pipeline | Detect event-loop blocking via integration tests, latency measurements, or appropriate detection tools. |

For reactive code, test **`onNext`/`onError`/`onComplete`** signals, subscription, and cancellation; Reactor's **`StepVerifier`** helps for pure Reactor pipelines. For async Future-based clients, verify both normal and exceptional completion. For blocking clients, besides results, verify deadlines and how the application handles **`InterruptedException`** on cancellation.

## 9. Takeaways for Decision Making

**Blocking** describes whether the calling thread waits. **Non-blocking I/O** describes how the transport waits on sockets. **Asynchronous** describes delivering results later. **Reactive** describes representing and composing streams of data, error, and completion signals with backpressure. They can coexist, yet they are **not four maturity levels of a single technique**.

When selecting an HTTP client, ask in order: does the application need a sequential result or a future-result handle; is it using Spring MVC, WebFlux, or plain Java; is there streaming or high in-flight concurrency; can one model be maintained end-to-end or must blocking APIs be bridged; and are timeouts, retries, resource limits, observability, and network fault tests in place? Answering these questions selects tools based on required behavior rather than picking something simply because it is labeled **reactive** or **non-blocking**.

### References

- [Java HttpClient API (JDK 21)](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpClient.html) — **`send`**, **`sendAsync`**, client configuration.
- [Spring Framework: REST Clients](https://docs.spring.io/spring-framework/reference/integration/rest-clients.html) — **`RestClient`**, **`WebClient`**, and HTTP handling.
- [Spring WebClient](https://docs.spring.io/spring-framework/reference/web/webflux-webclient.html) — reactive HTTP client model.
- [Project Reactor Reference Guide](https://projectreactor.io/docs/core/release/reference/) — **`Mono`**, **`Flux`**, schedulers, errors, and backpressure.
- [Reactive Streams](https://www.reactive-streams.org/) — Publisher/Subscriber contract and demand.
