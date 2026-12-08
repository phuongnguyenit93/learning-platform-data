# Web Applications

## Client Disconnects and Processing Pipeline Cancellation

In the **REACTIVE_PROGRAMMING** module, we learn how to structure applications around asynchronous event streams, the Publisher–Subscriber contract, and Reactive Streams backpressure. We practice `Mono`, `Flux`, operator composition, scheduler control, error handling, and pipeline testing in the Java ecosystem. An HTTP request can end before the server-side processing chain completes: the user closes the tab, the browser navigates to another page, a mobile app cancels the request, or the network connection drops. In Spring WebFlux and Project Reactor, this disconnect is typically represented by a **cancellation signal** propagating backward from the response Subscriber to the Publisher.

Cancellation helps free work and resources that are no longer needed. When the framework detects that the client is no longer receiving the response, it can cancel the subscription producing the response content. Reactor operators propagate the cancel signal upstream; sources can stop queries, cancel calls to dependent services, remove listeners, or release resources. Actual effectiveness depends on whether each adapter and external system supports cancellation.

Cancellation is not an error signal and does not automatically undo side effects that have already occurred. Therefore, a WebFlux pipeline must be designed to bind work lifecycles to the request, clean up resources properly, and handle business operations that may already have completed on remote systems.

### Learning Objectives

After this lesson, you will be able to:

- Explain how client disconnects lead to cancellation of the response Publisher in WebFlux.
- Distinguish cancellation from `onComplete`, `onError`, timeouts, and response-write errors.
- Describe how cancellation propagates through Reactor operators and inner Publishers.
- Use `doOnCancel`, `doFinally`, `using`, and `usingWhen` to observe or release resources.
- Avoid nested subscriptions that let background work outlive the HTTP request lifecycle.
- Handle late callbacks and adapters that do not support true cancellation.
- Evaluate the impact of cancellation on transactions, downstream requests, and side effects.
- Test cancellation with `StepVerifier` and WebFlux integration tests.

## 1. What Does Client Disconnect Mean for WebFlux?

In a WebFlux application, controllers typically return `Mono<T>` or `Flux<T>`. The framework owns the subscription used to write results into the HTTP response. The controller does not call `subscribe()` itself; the framework subscribes to the Publisher, requests data according to response-write readiness, and turns elements into HTTP content.

Example of a continuous data-emitting endpoint:

~~~java
@RestController
class PriceController {
    private final PriceFeed priceFeed;

    PriceController(PriceFeed priceFeed) {
        this.priceFeed = priceFeed;
    }

    @GetMapping(
        value = "/prices/{symbol}/stream",
        produces = MediaType.TEXT_EVENT_STREAM_VALUE
    )
    Flux<ServerSentEvent<PriceTick>> stream(
        @PathVariable String symbol
    ) {
        return priceFeed.stream(symbol)
            .map(tick -> ServerSentEvent.builder(tick)
                .event("price")
                .build());
    }
}
~~~

While the client holds the connection open, WebFlux consumes the Flux and writes Server-Sent Events to the response. If the user closes the tab or the client cancels the request, the transport can detect that the connection is no longer usable. When response writing cannot continue, WebFlux cancels the subscription of the Publisher supplying the data.

~~~mermaid
sequenceDiagram
    participant B as Browser / client
    participant W as WebFlux response writer
    participant P as Controller Publisher
    participant U as Upstream service
    B->>W: HTTP request
    W->>P: subscribe
    P->>U: subscribe / request
    U-->>P: onNext
    P-->>W: response data
    W-->>B: write response
    B-xW: client disconnect
    W-xP: cancel subscription
    P-xU: cancellation propagates upstream
    Note over U: Stop work if source supports cancellation
~~~

This is the expected behavior of a reactive chain tied to a response. The cancel signal flows backward from consumer to source so unneeded steps have an opportunity to stop.

### The Server Does Not Always Know Immediately When the User Closes a Tab

Client disconnect is a network-layer event. The server typically detects it only when the socket reports closure, when a subsequent write fails, or when the transport/proxy notifies that the connection has ended. If there is a reverse proxy, load balancer, or response buffer, detection time may lag behind the user's action.

Therefore, do not rely on cancellation as a precise clock. For work with a deadline, separate timeouts are still required. For tasks that must finish even if the client leaves, offload them to a background workflow with clear ownership and durable state.

## 2. Cancellation Differs from Complete and Error

Reactive Streams defines cancellation as an action where the Subscriber calls `Subscription.cancel()`. It is not a terminal signal sent by a Publisher to a Subscriber.

| Situation | Signal or Behavior | Meaning |
|---|---|---|
| Source finishes normally | `onComplete` | No more data; stream ends normally |
| Source fails | `onError` | Stream ends due to error |
| Client stops receiving response | `cancel()` | Subscriber requests stopping data emission |
| Operation exceeds deadline | `timeout` emits error or fallback | Pipeline timing policy triggers |
| Response write fails | Transport/response-write error depending on timing | Framework handles write error and may cancel upstream |

When a client disconnects, downstream usually does not receive an `onComplete` or `onError` as if the response had been sent successfully. Instead, the Subscriber cancels the subscription. Hence `doOnError` is not a reliable place to observe every client departure.

Reactor provides `doOnCancel` to observe cancellation and `doFinally` to observe all termination modes:

~~~java
Flux<DataChunk> response =
    dataService.streamChunks()
        .doOnCancel(() -> log.info("Response subscription cancelled"))
        .doFinally(signal -> log.info("Response terminated: {}", signal));
~~~

`doOnCancel` runs only when the subscription is cancelled. `doFinally` runs when the stream ends via complete, error, or cancel; the `SignalType` parameter indicates the termination type, such as `ON_COMPLETE`, `ON_ERROR`, or `CANCEL`.

Do not treat a client disconnect as a business error. Users may intentionally leave a screen, which is normal behavior. Record cancellation with metrics or logs at an appropriate level while distinguishing it from downstream service failures.

## 3. How Does Cancellation Propagate Through a Reactor Chain?

When the final Subscriber cancels, Reactor propagates the cancel request through upstream operators. Each operator is responsible for forwarding cancellation to its source Publisher or any inner Publishers it manages.

Example:

~~~java
Mono<OrderView> orderView =
    orderRepository.findById(orderId)
        .flatMap(order ->
            customerClient.findById(order.customerId())
                .map(customer -> new OrderView(order, customer))
        )
        .publishOn(Schedulers.parallel())
        .map(this::enrichForDisplay);
~~~

If the client disconnects while the response is being built:

1. WebFlux cancels the subscription on `orderView`.
2. `map` and `publishOn` receive cancellation.
3. `flatMap` cancels the active inner Publisher if still subscribed.
4. `customerClient` and `orderRepository` receive cancellation if their adapters support it.
5. Cleanup hooks on the sources run according to their contracts.

This does not mean all external work is guaranteed to stop immediately. A driver might simply stop forwarding results to the Subscriber while the statement already sent to the database server keeps running. An HTTP request might already have reached the target service before the client cancelled. Cancellation is a request to stop, not proof that side effects did not occur.

### Cancellation and flatMap

With `flatMap`, multiple inner Publishers may be active concurrently. When the outer subscription is cancelled, Reactor requests cancellation of the inner subscriptions the operator currently manages:

~~~java
Flux<ProductView> views =
    productRepository.findVisible()
        .flatMap(product ->
            inventoryClient.findAvailability(product.id()),
            16
        );
~~~

If the client closes the page while multiple inventory queries are in flight, active inners receive cancellation. A reactive HTTP adapter can cancel the request or stop consuming the response. Requests already processed by the remote service may still complete on the server side.

If `concatMap` is used, only one inner is subscribed at a time; cancellation propagates to the current inner and the upstream source. Elements waiting in the queue are not processed further.

### Cancellation Does Not Automatically Stop Detached Subscriptions

If a step in the pipeline calls `subscribe()` itself, it creates an independent subscription. That subscription does not automatically belong to the response lifecycle:

~~~java
// Avoid: notification has its own subscription.
Mono<OrderView> response =
    orderService.load(orderId)
        .doOnNext(order ->
            notificationService.sendViewed(order).subscribe()
        )
        .map(this::toView);
~~~

A client disconnect may cancel `response`, yet the separately created notification subscription continues. Notification errors also do not follow the response pipeline.

If notification is part of the response workflow, compose it:

~~~java
Mono<OrderView> response =
    orderService.load(orderId)
        .flatMap(order ->
            notificationService.sendViewed(order)
                .thenReturn(toView(order))
        );
~~~

If notification must continue even when the client leaves, move it to a separately managed background job, persist the job to durable storage or an outbox, and let a worker with an independent lifecycle process it. Do not use nested `subscribe()` as a job queue mechanism.

## 4. Observing Cancellation with doOnCancel and doFinally

`doOnCancel` fits when you need to know the subscription was cancelled, such as incrementing a metric or notifying a callback source:

~~~java
Flux<PriceTick> ticks =
    priceFeed.stream(symbol)
        .doOnCancel(() ->
            metrics.incrementStreamCancelled(symbol)
        );
~~~

`doFinally` fits when you need to record every termination type:

~~~java
Mono<Report> report =
    reportService.generate(reportId)
        .doFinally(signal -> {
            switch (signal) {
                case CANCEL -> metrics.incrementReportCancelled();
                case ON_ERROR -> metrics.incrementReportFailed();
                case ON_COMPLETE -> metrics.incrementReportCompleted();
                default -> metrics.incrementOtherTermination();
            }
        });
~~~

In the example, `doFinally` does not turn cancellation into an error or alter the Publisher's result. It only observes the termination type.

These callbacks should be short and non-blocking. Avoid synchronous database calls, waiting on long locks, or blocking HTTP calls inside `doOnCancel`/`doFinally`; slow cleanup can delay cancellation and affect threads propagating signals.

If asynchronous cleanup or explicit resource lifecycle management is needed, use `usingWhen` instead of coordinating cleanup via side effects inside `doFinally`.

## 5. Releasing Resources with using and usingWhen

A pipeline may open a cursor, acquire a connection, lease a buffer, or register a listener. Resources must be released when the source completes, errors, or is cancelled.

For resources with synchronous cleanup, `using` manages the lifecycle:

~~~java
Flux<Row> rows =
    Flux.using(
        () -> legacyCursor.open(query),
        cursor -> Flux.fromIterable(cursor.readAll()),
        LegacyCursor::close
    );
~~~

The supplier creates the resource on subscription; the second function builds the Publisher using the resource; cleanup runs when the stream finishes or is cancelled. The example assumes the cursor can read synchronously; if `readAll()` is blocking, isolate the operation on an appropriate scheduler or use a reactive driver.

For resources with asynchronous cleanup, use `usingWhen`:

~~~java
Mono<List<Row>> rows =
    Mono.usingWhen(
        connectionPool.acquire(),
        connection -> queryService.findRows(connection, query).collectList(),
        connection -> connection.close(),
        (connection, error) -> connection.close(),
        connection -> connection.close()
    );
~~~

The cleanup arguments handle complete, error, and cancel respectively. In the example, `Connection.close()` returns `Mono<Void>`, so releasing the resource is composed into the reactive lifecycle.

`usingWhen` is especially useful when cleanup requires I/O, such as returning a connection to a pool via an asynchronous API or closing a reactive session. Ensure cleanup is idempotent if a library could invoke multiple termination paths under race conditions or custom adapters.

Do not hold a connection in a shared field and close it from each request's `doFinally`. Each subscription must own its own resource or participate in a sharing mechanism with dedicated lifecycle management.

## 6. Cleaning Up Listeners in Callback Adapters

When wrapping a listener API into a `Flux`, the adapter must unregister the listener when the subscription is cancelled. Otherwise, a client disconnect cancels the response while the listener retains references and continues receiving events.

~~~java
Flux<SensorEvent> sensorEvents() {
    return Flux.create(sink -> {
        SensorListener listener = sink::next;

        sink.onDispose(() ->
            sensor.removeListener(listener)
        );

        sensor.addListener(listener);
    }, FluxSink.OverflowStrategy.LATEST);
}
~~~

`onDispose` runs when the sink completes, errors, or is cancelled. As a result, the listener is removed in all three cases. If an action is needed solely for cancellation, `sink.onCancel` can be used; for general cleanup, `onDispose` is usually preferred.

In real adapters, also handle:

- Registering cleanup before the source can emit synchronous callbacks.
- If `addListener` throws, forwarding the error to the sink and ensuring registration state is cleaned up.
- Callbacks arriving after dispose must not continue causing side effects.
- If the source emits from multiple threads, use a sink API suited to the source's threading model.
- Choosing an overflow strategy aligned with the data's semantics and the source's emission characteristics.

For a state source where only the latest value matters, `LATEST` may fit. For business events that must not be lost, an in-memory buffer is insufficient to guarantee delivery; durable storage and proper acknowledgments are required.

## 7. Client Disconnects and Dependent Requests

A WebFlux request may call multiple dependent services. When the client disconnects, cancellation propagates through the pipeline so child requests have a chance to stop.

~~~java
Mono<OrderDetail> detail =
    orderClient.find(orderId)
        .flatMap(order ->
            Mono.zip(
                customerClient.find(order.customerId()),
                inventoryClient.find(order.items()),
                shippingClient.quote(order)
            )
            .map(tuple -> new OrderDetail(
                order,
                tuple.getT1(),
                tuple.getT2(),
                tuple.getT3()
            ))
        );
~~~

The WebClient calls are composed in the same chain. If the final Subscriber cancels while requests are in flight, Reactor cancels the child subscriptions. WebClient/Reactor Netty can stop consuming responses and cancel active exchanges according to transport capabilities.

However, do not assume the target service has not yet performed work. The remote server may have received the request, written data, or started processing before cancellation arrives. For reads, stopping consumption usually carries low business risk. For writes, payments, or command submissions, idempotency keys, transaction states, and reconciliation mechanisms are needed.

### Do Not Use Cancellation in Place of Timeout

Client disconnect and timeout are two distinct conditions:

- Disconnect means the Subscriber no longer wants the result.
- Timeout means the pipeline did not receive a signal within the configured deadline.

If the client remains connected while a dependent service hangs, disconnect does not happen. Set timeouts according to the request's budget:

~~~java
Mono<OrderDetail> detail =
    orderService.loadDetail(orderId)
        .timeout(Duration.ofSeconds(3));
~~~

On timeout, the operator emits an error or switches to a configured fallback and sends cancellation upstream. On client disconnect, cancellation originates from the Subscriber. Both can stop the source, but metrics and handling policies differ.

## 8. Which Tasks Should Stop and Which Should Continue?

Not every piece of work initiated by an HTTP request should be cancelled when the client leaves. Define the business contract.

| Task Type | On Client Disconnect | Typical Suitable Design |
|---|---|---|
| Search, detail lookup, dashboard query | Stop if no consumer remains | Bind directly to the response Publisher |
| SSE or WebSocket stream | Unregister stream subscription and resources | `doOnCancel`, listener cleanup, `usingWhen` |
| Temporary preview computation | Can stop when the result is no longer needed | Cancellation-aware Publisher and resource bounds |
| Long report generation for immediate download | Can stop if the client cancels download | Bind to response; support resume if needed |
| Accepted order placement or payment | Do not treat disconnect as rollback | Stateful job/transaction, idempotency, and reconciliation |
| Accepted email sending or background processing | Continue independently of HTTP response | Outbox or durable job queue |
| Critical data synchronization | Continue per persisted workflow | Background worker, dedicated retries, and monitoring |

For example, if an endpoint receives a report request and streams back a file directly, the client closing the connection may render file generation unnecessary. But if an endpoint accepts a payment command, the system must not cancel or reverse the payment merely because the client lost connection after the command was accepted.

A suitable pattern for background tasks is persisting the request before returning the response:

~~~java
Mono<JobAccepted> submitExport(ExportCommand command) {
    return exportJobRepository.create(command)
        .flatMap(job ->
            outboxRepository.append(ExportRequested.from(job))
                .thenReturn(new JobAccepted(job.id(), job.status()))
        );
}
~~~

Once the transaction saving the job and outbox commits, an independent worker processes the export. The client can disconnect and query the job status later. The task does not depend on the response subscription's lifecycle.

## 9. Cancellation Is Not Rollback

A common mistake is thinking that cancelling a subscription undoes everything that happened. In reality, cancellation only requests stopping emission or stopping cancelable work. It cannot reverse an action already confirmed by an external system.

For example:

1. The server sends a stock-reservation command to the inventory service.
2. The inventory service processes and succeeds in reserving stock.
3. The client closes the connection before receiving the response.
4. WebFlux cancels the subscription.
5. The application is uncertain whether the client received the result, while inventory state has changed.

If the system automatically releases inventory solely because the response was cancelled, it can corrupt state when the order was actually created. Conversely, without reconciliation, order state may diverge from inventory.

For operations with side effects, ensure:

- Stable command IDs or idempotency keys.
- Durably persisted workflow state.
- Status queries when the client misses a response.
- Business compensating actions if required.
- Bounded retries that do not create duplicate commands.

Inside a reactive transaction, cancellation before commit can trigger rollback/cleanup depending on the transaction manager and driver. However, verify the contract of the specific resource and transaction manager in use. Do not infer that every HTTP call, message, or database action already dispatched is rolled back.

## 10. Avoiding Resource Retention After the Response Is Cancelled

Common mistakes that let work continue after a client disconnect:

- Calling `subscribe()` inside a service or callback.
- Spawning manual threads without keeping a handle to cancel them.
- Registering listeners without removing them on dispose.
- Using custom schedulers without managing lifecycles.
- Catching cancellation and skipping cleanup.
- Detaching a Publisher into a background subscription without a queue or owner.

If an independent task truly must be created, build a job management component with IDs, state, cancellation policies, retries, and persistence. Do not rely on threads outliving a request as a reliable background processing mechanism.

For a cancelable task, hold the handle when an API cannot be expressed directly as a Publisher:

~~~java
Mono<Result> runLegacyTask() {
    return Mono.create(sink -> {
        Future<Result> future = executor.submit(legacyCallable);

        sink.onCancel(() -> future.cancel(true));

        executor.execute(() -> {
            try {
                if (!future.isCancelled()) {
                    sink.success(future.get());
                }
            } catch (CancellationException ignored) {
                // Subscriber already cancelled; do not emit result.
            } catch (ExecutionException error) {
                sink.error(error.getCause());
            } catch (InterruptedException error) {
                Thread.currentThread().interrupt();
                sink.error(error);
            }
        });
    });
}
~~~

This example illustrates wiring cancellation to `Future.cancel(true)`; in production code, avoid blocking on `future.get()` on the same executor that could become saturated, and handle races between callback, cancel, and completion. Prefer reactive APIs or library-provided adapters when available.

## 11. Observing and Recording Client Disconnects

Metrics and logs should help answer:

- How many response streams are cancelled?
- At which step are requests cancelled?
- How many dependent requests were sent before cancellation?
- Did listener/connection cleanup complete?
- Were there late callbacks or errors after dispose?
- How long elapsed from request start to cancellation?

Metrics can be placed at the response boundary:

~~~java
Flux<ServerSentEvent<PriceTick>> stream(String symbol) {
    return priceFeed.stream(symbol)
        .map(tick -> ServerSentEvent.builder(tick).build())
        .doOnCancel(() ->
            metrics.incrementClientStreamCancelled(symbol)
        )
        .doFinally(signal ->
            metrics.recordStreamTermination(symbol, signal.name())
        );
}
~~~

Avoid attaching tags for user IDs, request IDs, or unbounded-cardinality symbol values if the metrics backend does not support them. Correlation IDs can be recorded in filtered logs or traces rather than metric labels.

Do not log every disconnect at error level. Clients closing tabs or mobile apps switching networks are normal occurrences. Use debug/info levels and aggregate metrics; only raise alerts when cancellation rates spike abnormally or cleanup fails.

If a cleanup hook emits an error after cancellation, it can become a dropped error because no Subscriber remains to receive it. Observe these separately with an appropriate global hook and fix the root cause in the adapter. Do not use a dropped-error hook as a substitute for cleanup or to treat cancellation as an error.

## 12. Testing Cancellation in Reactor

`StepVerifier` can verify that a Publisher receives cancellation and runs cleanup. Example with an interval stream:

~~~java
AtomicBoolean cancelled = new AtomicBoolean();

StepVerifier.withVirtualTime(() ->
        Flux.interval(Duration.ofSeconds(1))
            .doOnCancel(() -> cancelled.set(true))
    )
    .expectSubscription()
    .thenAwait(Duration.ofSeconds(2))
    .expectNext(0L, 1L)
    .thenCancel()
    .verify();

assertThat(cancelled).isTrue();
~~~

The test advances virtual time to receive two elements, then cancels the subscription and verifies the cancellation callback ran. This avoids waiting two real seconds.

Cancellation of inner Publishers can also be tested:

~~~java
AtomicBoolean innerCancelled = new AtomicBoolean();

Flux<Integer> work =
    Flux.range(1, 10)
        .concatMap(value ->
            Mono.<Integer>never()
                .doOnCancel(() -> innerCancelled.set(true))
        );

StepVerifier.create(work)
    .thenCancel()
    .verify();

assertThat(innerCancelled).isTrue();
~~~

With `concatMap`, the first inner is active when the Subscriber cancels; the test verifies cancellation propagates to that inner.

### Testing Resource Cleanup

When using `usingWhen`, create a fake resource that records cleanup on complete, error, and cancel. Each termination path must be verified individually because cleanup callbacks differ. If cleanup is asynchronous, the test must wait for the cleanup Publisher to finish per `usingWhen`'s contract.

### WebFlux Integration Testing

`StepVerifier` tests cancellation at the Publisher level. To verify that a client disconnect actually reaches the response writer, write an integration test with a WebFlux server and a client that can cancel the request/close the connection:

1. Create a streaming endpoint emitting data over time.
2. Send a request with a test client and receive a few elements.
3. Cancel the subscription or close the response body on the client side.
4. Verify the server-side cleanup hook is invoked.
5. Verify listeners, connections, or inner Publishers are no longer active.
6. Repeat with normal completion and error to ensure cleanup works on all termination paths.

Disconnect detection behavior can depend on transport and proxies; integration tests should run on the actual stack used by the application rather than relying solely on pure Publisher tests.

## 13. Common Misconceptions

- **Closing a tab always informs the server immediately:** the server detects it only when the transport or next response write reports a closed connection; proxies can delay detection.
- **Cancellation is `onError`:** cancellation is an action from the Subscriber, not a terminal error emitted downstream.
- **`doOnError` observes every disconnect:** cancellation does not necessarily flow through `onError`; use `doOnCancel` or `doFinally`.
- **`doFinally` only runs on complete:** it runs on complete, error, or cancel; inspect `SignalType` to tell them apart.
- **Cancelling the response automatically cancels all background work:** nested `subscribe()`, separate threads, or job queues with independent lifecycles continue.
- **Cancellation guarantees the remote server stops:** the target system may already have received and processed the request; cancellation does not roll back committed side effects.
- **`doOnCancel` replaces cleanup in all cases:** it only runs on cancel; cleanup needed for complete/error as well should use `doFinally`, `using`, or `usingWhen` appropriately.
- **`usingWhen` only needs one cleanup callback:** you must specify cleanup for complete, error, and cancel.
- **Timeout and disconnect are the same:** timeout is a pipeline timing policy; disconnect means the Subscriber is no longer receiving the response.
- **Cleanup errors after cancel can be ignored:** late errors can become dropped errors; record them and fix source lifecycle handling.
- **Using background threads is enough to keep tasks alive after a request:** important tasks need job state, persistence, retries, and clear ownership.

## 14. Practice Exercise

A WebFlux endpoint streams report generation progress using Server-Sent Events. Generating the report involves reading data, calling a computation service, and emitting progress milestones. The user can close the tab at any time.

Design the lifecycle:

1. Should the controller return `Flux<ServerSentEvent<Progress>>` or subscribe manually to push data? Why?
2. When the client disconnects, which Publishers should cancellation propagate to?
3. If the computation service supports cancellation, how should the adapter wire the cancel signal?
4. If report generation must continue even if the user closes the tab, which model should it move to?
5. How do you use `doOnCancel` and `doFinally` to distinguish cancellation from complete/error?
6. If the report holds a connection or file handle, should you use `usingWhen` or manual cleanup?
7. If a dependent request was already sent and the remote server may have processed it, how do you reconcile instead of assuming rollback?
8. Propose a `StepVerifier` test and an integration test verifying cleanup after a client disconnect.

**Hint:** the controller returns a Publisher so WebFlux manages the subscription. If the report serves only the current response, cancellation should stop the source and release resources. If the report is work that must finish, create a job with an ID and durable state; the endpoint submits the request and returns the ID while a worker processes it independently. Use `usingWhen` for resources with asynchronous cleanup and test cancel as well as complete/error.

## Conclusion

When a client disconnects, WebFlux can cancel the subscription generating the HTTP response; Reactor propagates cancellation backward through operators and inner Publishers so sources have an opportunity to stop work. Use `doOnCancel` to observe cancellation, `doFinally` to distinguish all termination modes, and `usingWhen` to manage asynchronous cleanup. Keep work inside the same Publisher when it belongs to the response lifecycle; move work that must continue into a job or outbox with its own owner. Cancellation is neither an error nor a rollback, so operations with side effects require idempotency, durable state, and reconciliation. Testing both Publishers and HTTP transport confirms that client disconnects genuinely release resources in a WebFlux application.
