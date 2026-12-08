# Verifying That the Entire I/O Path Is Truly Non-Blocking

In the **I/O Integration** chapter, this lesson guides you on how to verify a reactive pipeline from the moment a request arrives until data is read, transformed, and sent out. An endpoint returning `Mono` or `Flux` is not enough to conclude that the entire path is non-blocking. Even a single JDBC call, synchronous HTTP SDK, file operation, or misplaced `block()` can hold the event-loop and slow down many other requests.

This lesson belongs to the **REACTIVE_PROGRAMMING** module. The module guides you to: “Learn reactive thinking through asynchronous event streams, the Publisher–Subscriber contract, and Reactive Streams backpressure. Practice Mono, Flux, operator composition, scheduler control, error handling, and pipeline testing in the Java ecosystem.” Therefore, verification needs to look across sources, drivers, adapters, callbacks, and where responses are emitted; we need to confirm the entire execution path, not just the return type of a single method.

## 1. A reactive publisher does not prove non-blocking I/O

A method returning `Mono<T>` or `Flux<T>` only indicates that the result is represented as a publisher. It does not guarantee that the work inside the method is asynchronous or non-blocking.

The example below returns a `Mono`, but the SDK call already happens during pipeline assembly:

```java
Mono<Customer> customer =
    Mono.just(legacyClient.fetchCustomer(customerId));
```

`legacyClient.fetchCustomer` runs before a subscriber subscribes. If this is a synchronous HTTP call, the thread assembling the pipeline is held for the entire duration of waiting for the response. Placing `subscribeOn` after `Mono.just` does not move a call that has already occurred onto another scheduler.

One way to defer the call is:

```java
Mono<Customer> customer =
    Mono.fromCallable(() ->
        legacyClient.fetchCustomer(customerId)
    )
    .subscribeOn(Schedulers.boundedElastic());
```

`fromCallable` invokes the SDK when subscription starts; `subscribeOn` shifts that work onto a scheduler suited for blocking tasks. This approach isolates the synchronous operation from the event-loop, but the I/O itself is still blocking. It is a controlled integration measure, not something that turns a synchronous library into a non-blocking one.

With a genuinely reactive client, the API typically returns a publisher and performs I/O via the driver's or event-loop's asynchronous mechanism:

```java
Mono<Customer> customer =
    webClient.get()
        .uri("/customers/{id}", customerId)
        .retrieve()
        .bodyToMono(Customer.class);
```

Even when using a reactive client, you still need to check the other steps in the pipeline. A `map` calling a synchronous library, a custom decoder blocking the thread, or a logger writing files synchronously can still make the path blocking.

## 2. Map the entire I/O path before drawing conclusions

Trace a request from the inbound boundary to the outbound boundary. For a reactive API, the path usually includes:

1. The server receives the request and decodes the input data.
2. Middleware performs authentication, authorization, tracing, and routing.
3. The service calls a repository or remote service.
4. The connection pool provides a connection; the driver sends the query or request.
5. Data is received, decoded, mapped, and combined with other data.
6. The result is serialized and sent back to the client.
7. Logging, metrics, auditing, or auxiliary callbacks may trigger additional I/O.

```mermaid
flowchart LR
    A["HTTP inbound"] --> B["Filter / auth"]
    B --> C["Service pipeline"]
    C --> D["Database adapter"]
    D --> E["Driver / socket"]
    E --> F["Decode / map"]
    F --> G["HTTP response"]
    C -. "Auxiliary I/O" .-> H["Log / audit / metrics"]
```

At each stage, identify which API actually runs, which thread executes it, and whether the publisher emits signals asynchronously. Do not stop at the service layer: a custom repository may wrap JDBC inside a `Mono`, an SDK may return a `CompletionStage` while still doing part of the work synchronously at call time, and an adapter may use a blocking library underneath.

The following table helps guide the inspection:

| Component | Common examples | What to verify |
|---|---|---|
| HTTP client | `WebClient`, `RestTemplate` | Whether it is a reactive client or synchronous call; whether `block()` is called |
| Database | R2DBC, JDBC | Whether the driver is truly reactive or JDBC wrapped in a publisher |
| File | NIO asynchronous API, `Files.readString` | Whether reading the file holds the calling thread |
| Third-party SDK | Reactive client, synchronous client | Execution contract and when I/O is invoked |
| Serialization | Codec, custom mapper | Whether there is blocking read/write or overly heavy computation |
| Logging / audit | Async appender, synchronous file write | Whether callbacks wait on log or audit I/O |
| Connection pool | Reactive pool or synchronous pool | Whether acquiring a connection is asynchronous or blocks the thread |

The goal is to identify every point that can wait on I/O. A path is considered non-blocking only when those wait points do not occupy signal-processing threads while waiting.

## 3. Inspect the underlying data sources and drivers

### Database

A repository returning `Mono<Order>` does not by itself prove the driver is non-blocking:

```java
// JDBC is still a blocking API even when wrapped in a Mono
Mono<Order> findOrder(String id) {
    return Mono.fromCallable(() ->
        jdbcTemplate.queryForObject(SQL, mapper, id)
    );
}
```

If this publisher is subscribed to directly on the event-loop, JDBC holds the event-loop while waiting for the database. It can be isolated using a scheduler intended for blocking work:

```java
Mono<Order> findOrder(String id) {
    return Mono.fromCallable(() ->
        jdbcTemplate.queryForObject(SQL, mapper, id)
    )
    .subscribeOn(Schedulers.boundedElastic());
}
```

For a reactive stack, use drivers and adapters designed to be asynchronous, such as R2DBC in a reactive Spring application:

```java
Mono<Order> findOrder(String id) {
    return orderRepository.findById(id);
}
```

Check the actual dependencies and configuration of the repository. Method names, return types, or annotations do not replace verifying the underlying driver it calls.

### HTTP and SDKs

`WebClient` is designed for reactive HTTP. `RestTemplate` is a synchronous client. An SDK labeled “async” still needs to be checked: a method might perform DNS resolution, request preparation, file reads, or wait on a synchronous lock before returning a publisher/future.

When integrating an SDK, read its API contract and observe the thread at call time. If the call holds the thread while waiting on the network, use a genuinely async/non-blocking API or isolate the blocking portion on an appropriate scheduler.

### Files and external systems

Calls such as `Files.readString`, `Files.writeString`, `FileInputStream.read`, or synchronous file operations can block the thread. Putting them inside `map` does not make them asynchronous.

```java
Mono<String> fileContent =
    Mono.fromCallable(() ->
        Files.readString(Path.of("config.json"))
    )
    .subscribeOn(Schedulers.boundedElastic());
```

This example isolates a synchronous file read. If the system needs true asynchronous file I/O or handles large file downloads/uploads, choose an appropriate API and streaming model instead of loading the entire content into memory.

## 4. Find hidden blocking in operators and callbacks

A pipeline may use a reactive client at the source yet switch to blocking in a transformation step:

```java
Mono<CustomerView> view =
    customerRepository.findById(customerId)
        .map(customer -> {
            Address address =
                legacyAddressClient.lookup(customer.addressId());

            return CustomerView.from(customer, address);
        });
```

If `legacyAddressClient.lookup` is synchronous, it holds the thread emitting signals. With a reactive client, compose the inner publisher using `flatMap`:

```java
Mono<CustomerView> view =
    customerRepository.findById(customerId)
        .flatMap(customer ->
            addressClient.lookup(customer.addressId())
                .map(address ->
                    CustomerView.from(customer, address)
                )
        );
```

If you must use a blocking client, wrap the exact operation in a lazy publisher and shift it onto a blocking scheduler:

```java
Mono<CustomerView> view =
    customerRepository.findById(customerId)
        .flatMap(customer ->
            Mono.fromCallable(() ->
                legacyAddressClient.lookup(customer.addressId())
            )
            .subscribeOn(Schedulers.boundedElastic())
            .map(address ->
                CustomerView.from(customer, address)
            )
        );
```

You also need to inspect places outside `map`:

- Authentication or authorization callbacks that call synchronous services.
- Data transformation functions that read files or query synchronous caches.
- `doOnNext`, `doOnError`, or `doFinally` hooks that write audit records via blocking operations.
- Encoders, decoders, or mappers that call synchronous APIs.
- `subscribe` lambdas that perform `block()`, `Future.get()`, or lock waiting.
- Logging or metrics using synchronous exporters that can wait on I/O.

Observation operators like `doOnNext` do not automatically run on a separate thread. If the callback is blocking, the signal-emitting thread is still held.

## 5. Place scheduler boundaries in the right location

When a blocking library cannot yet be replaced, `Schedulers.boundedElastic()` is the usual choice to isolate blocking tasks of unbounded duration. Wrap the call in `fromCallable` or `defer`, then use `subscribeOn` to shift execution of the source.

```java
Mono<LegacyResult> result =
    Mono.fromCallable(() -> legacyClient.call(request))
        .subscribeOn(Schedulers.boundedElastic());
```

Do not write:

```java
Mono<LegacyResult> result =
    Mono.just(legacyClient.call(request))
        .publishOn(Schedulers.boundedElastic());
```

In the incorrect snippet, `legacyClient.call` already ran before the publisher was created. `publishOn` only affects downstream signals after the boundary; it cannot retroactively move a call that has already completed or is blocking upstream.

If a downstream transformation is blocking, you can place `publishOn` before that step to move the downstream portion onto a suitable scheduler, but weigh the limits and pipeline structure carefully. It is usually clearer to isolate the blocking call itself into a publisher:

```java
Mono<View> view =
    reactiveRepository.findById(id)
        .flatMap(entity ->
            Mono.fromCallable(() -> legacyClient.load(entity.key()))
                .subscribeOn(Schedulers.boundedElastic())
                .map(data -> View.from(entity, data))
        );
```

In real-world examples, create the blocking publisher inside the branch that uses it if it depends on per-entity data; do not reuse a publisher that has already executed or holds another request's value. The core pattern remains: the blocking call must be deferred and its subscription must be scheduled on an appropriate scheduler.

Do not use `boundedElastic` as a dumping ground for every kind of work. CPU-bound tasks usually fit `parallel`; blocking tasks need thread and queue bounds. A scheduler only protects signal-emitting threads from being held by blocking operations; it does not make I/O faster and does not eliminate limits of external services.

## 6. Signs that the path is still blocking

Some common symptoms when running the application:

- Event-loop callback processing time rises sharply even under modest I/O load.
- Unrelated requests slow down together when certain callbacks perform synchronous I/O.
- Thread dumps show event-loop threads inside `SocketInputStream.read`, `SocketDispatcher`, `FileInputStream.read`, `Future.get`, `Object.wait`, or similar waiting functions.
- Latency spikes when the database, HTTP service, or file system is slow.
- Thread count grows abnormally due to creating a scheduler or executor per request.
- The bounded elastic queue grows, threads hit the limit, or tasks are rejected.
- Throughput drops as more requests arrive even when connection capacity and CPU still have headroom.

Thread names are a useful diagnostic signal. In Reactor Netty, event-loop threads typically have suggestive names such as `reactor-http-nio`; exact names can vary by version and configuration. Identify threads based on actual configuration rather than relying strictly on a name string.

You can log threads at key boundaries:

```java
Mono<Response> response =
    webClient.get()
        .uri("/resource")
        .retrieve()
        .bodyToMono(Response.class)
        .doOnNext(value ->
            log.info("Received response on {}",
                Thread.currentThread().getName())
        )
        .map(this::toView);
```

Thread logging helps identify where callbacks run. By itself it does not prove non-blocking I/O; combine it with thread dumps, a profiler, and driver inspection.

## 7. Use BlockHound to detect blocking on disallowed threads

BlockHound is a testing/runtime instrumentation tool that can detect certain blocking calls when they run on threads marked as non-blocking-only. With Reactor, this tool is useful for catching cases such as `Thread.sleep` or instrumented blocking operations running on non-blocking schedulers.

Add BlockHound to the test configuration with a version compatible with the project's JDK and Reactor versions. Initialize it once in the test suite, typically during setup:

```java
@BeforeAll
static void installBlockHound() {
    BlockHound.install();
}
```

Example verifying that a blocking operation must not run on the parallel scheduler:

```java
@Test
void detectsBlockingOnParallelScheduler() {
    Mono<String> operation =
        Mono.fromCallable(() -> {
            Thread.sleep(20);
            return "done";
        })
        .subscribeOn(Schedulers.parallel());

    StepVerifier.create(operation)
        .expectError(BlockingOperationError.class)
        .verify();
}
```

When BlockHound detects `Thread.sleep` on a non-blocking thread, the pipeline terminates with a blocking error. This is a negative test: it confirms the tool catches disallowed behavior.

You can write a positive test for how blocking is isolated:

```java
@Test
void blockingCallIsIsolatedOnBoundedElastic() {
    Mono<String> operation =
        Mono.fromCallable(() -> {
            Thread.sleep(20);
            return "done";
        })
        .subscribeOn(Schedulers.boundedElastic());

    StepVerifier.create(operation)
        .expectNext("done")
        .verifyComplete();
}
```

BlockHound is not absolute proof that all I/O in the system is non-blocking. The tool only detects operations it knows how to instrument and threads configured with blocking policies. A native library, an uninstrumented code path, or a task waiting via a custom mechanism may go undetected. Therefore, use BlockHound alongside integration tests, thread dumps, and operational observability.

If the application has a library that genuinely needs to block in a controlled region, you may need to configure allow/blocking integrations appropriate for your BlockHound version. Only allow exceptions once you understand the impact; do not add broad allow rules just to make tests green while hiding bugs.

## 8. Check inbound, outbound, and auxiliary layers

An endpoint may use WebFlux and R2DBC yet still be blocked in middleware or response handling. Check all layers:

| Area | Verification question |
|---|---|
| Inbound server | Do filters, auth, or body decoders call blocking APIs? |
| Service | Is there `block()`, `join()`, `Future.get()`, or a synchronous SDK? |
| Repository | Is the driver R2DBC/reactive or JDBC? |
| Outbound HTTP | Is the client genuinely async/non-blocking? |
| File / object storage | Do reads and writes block the event-loop? |
| Serialization | Do custom codecs perform blocking I/O or heavy CPU work? |
| Logging / audit | Does writing logs or audits wait on disk/network? |
| Response | Is body writing managed by the reactive server? |

It is also important to distinguish non-blocking I/O from CPU-bound work. A large cryptographic computation may perform no I/O yet still occupy an event-loop thread for too long. Moving heavy CPU work to an appropriate scheduler is an execution scheduling decision, distinct from replacing a blocking driver with a non-blocking driver.

The connection pool also needs inspection. A reactive pool may represent waiting for a connection as a publisher, but when the pool is exhausted, requests still wait and latency still climbs. Waiting asynchronously does not occupy a thread while waiting, yet that does not mean connection resources are infinite. Measure pool wait time, active connections, and queued requests.

## 9. Verification workflow from code to runtime

A workflow you can apply per endpoint:

1. **Map the call path.** Start at the controller/handler and trace through the service, repository, client, driver, codec, logging, and response writer.
2. **Find blocking APIs.** Search for calls like `block()`, `blockFirst()`, `blockLast()`, `Future.get()`, `join()`, `Thread.sleep()`, JDBC, synchronous HTTP clients, and synchronous file APIs. Read the implementation of internal adapters as well.
3. **Confirm execution timing.** Check whether calls run at assembly or subscription time. Ensure I/O does not occur before a lazy publisher is subscribed to.
4. **Inspect threads at boundaries.** Log thread names or use a profiler to see whether callbacks run on the event-loop, blocking scheduler, or a dedicated executor.
5. **Run BlockHound.** Add negative tests for blocking operations and positive tests for isolated blocking regions.
6. **Run integration tests.** Use a real database, HTTP server, or file system appropriate for testing the actual adapter in use, not just a mocked publisher.
7. **Test under load and slow dependencies.** Observe latency, event-loop behavior, connection pools, bounded elastic queues, thread counts, and timeouts.
8. **Test cancellation and errors.** Cancel a request while waiting on I/O, trigger dependency timeouts, or drop connections to verify resources are released.

A single test result is not enough to prove the entire system is non-blocking. Combine static evidence, instrumented tests, and runtime behavior against real dependencies.

## 10. Example of a reactive path and a path with blocking

A reactive path can combine a reactive repository with a reactive HTTP client:

```java
Mono<OrderView> getOrder(String orderId) {
    return orderRepository.findById(orderId)
        .flatMap(order ->
            webClient.get()
                .uri("/customers/{id}", order.customerId())
                .retrieve()
                .bodyToMono(Customer.class)
                .map(customer -> OrderView.from(order, customer))
        );
}
```

In this pipeline, both the repository and the HTTP client return publishers and use reactive drivers/clients. There is no `block()` call; the inner publisher is composed via `flatMap`, so Reactor manages subscriptions and signals end to end.

A path with a blocking adapter should be clearly marked:

```java
Mono<OrderView> getOrder(String orderId) {
    return orderRepository.findById(orderId)
        .flatMap(order ->
            Mono.fromCallable(() ->
                legacyCustomerClient.fetch(order.customerId())
            )
            .subscribeOn(Schedulers.boundedElastic())
            .map(customer -> OrderView.from(order, customer))
        );
}
```

The repository part remains reactive. The synchronous SDK call is placed inside `fromCallable` and shifted to bounded elastic. Monitor the load and limits of this scheduler; if the SDK has an official reactive API, prefer that API to avoid consuming threads while waiting on I/O.

## 11. Common mistakes when verifying non-blocking behavior

- **Looking only at the `Mono` or `Flux` return type.** A publisher type does not prove the underlying driver or adapter does not block.
- **Using `Mono.just(blockingCall())`.** The call already runs at assembly time before any scheduler can schedule it.
- **Placing `publishOn` after a blocking call at the source.** A downstream boundary cannot retroactively move an operation that already happened.
- **Wrapping JDBC in a `Mono` and calling it on the event-loop.** The publisher still holds the event-loop unless blocking work is shifted.
- **Assuming `boundedElastic` makes I/O non-blocking.** It isolates the blocked thread and bounds resources, while the operation itself remains blocking.
- **Checking only the service while ignoring filters, codecs, and logging.** Blocking can reside in any step along the call path.
- **Using only mocks in integration tests.** Mocks cannot prove that a real driver or real SDK does not block.
- **Treating BlockHound as an absolute certification.** The tool has detection boundaries; combine it with profilers, thread dumps, and load testing.
- **Ignoring connection pool waiting.** Waiting asynchronously can still create high latency and large queues.
- **Confusing CPU-bound work with blocking I/O.** Heavy CPU work can also stall the event-loop even without waiting on I/O.

## 12. Practice exercise

A WebFlux endpoint receives an order ID, queries a database, calls a customer service, reads a configuration file, and writes an audit record. The development team states that every method returns `Mono`, yet under increasing load, latency is high and `reactor-http-nio` threads occasionally appear in JDBC stack traces.

Map the entire call path and check:

1. Is the repository using R2DBC or JDBC wrapped in `Mono`?
2. Is the customer client `WebClient` or a synchronous SDK?
3. Is the configuration file read at assembly time, subscription time, or inside a callback?
4. Does the audit logger wait on disk or network I/O?
5. Does any callback call `block()`, `Future.get()`, or `Thread.sleep()`?
6. Where are mandatory blocking operations isolated, and with which scheduler?
7. Which adapters can be replaced with genuinely reactive APIs?
8. What evidence will BlockHound, integration tests, and thread dumps provide?

Write a version of the pipeline that uses reactive drivers/clients for supported integrations. For legacy blocking components, wrap each call in a lazy publisher and schedule it on bounded elastic. Then design a negative test to catch blocking on the event-loop, a positive test for the isolated blocking region, and a load test when the database or HTTP service responds slowly.

Conclude that an I/O path is non-blocking only after checking from inbound to outbound, including drivers, callbacks, and auxiliary tasks. If a blocking component must remain, clearly document the isolation boundary, resource limits, and how to monitor it in production.
