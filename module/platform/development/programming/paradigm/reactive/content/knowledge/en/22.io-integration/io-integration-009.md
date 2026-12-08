# Stream Cancellation and Underlying I/O Cancellation Capabilities

A reactive pipeline can be canceled when a user leaves a page, an HTTP client disconnects, a request times out, or an operator no longer needs results from an inner publisher. Canceling a subscription stops unneeded work and releases resources. However, canceling a Reactor chain does not automatically mean that every I/O operation already sent to the network, database, or a blocking library stops immediately.

In Reactive Streams, a subscriber calls `Subscription.cancel()` to ask the publisher to stop emitting data for that subscription. Reactor propagates the cancellation request across upstream operators and supporting adapters. The underlying I/O task stops for real only if the API, driver, or transport has a cancellation mechanism and the adapter wires into it properly. Therefore, distinguish **signal-chain cancellation**, **upstream subscription cancellation**, and **actual I/O task cancellation**.

## 1. Cancellation is a request in the Reactive Streams contract

A subscriber receives a `Subscription` via `onSubscribe`. A Subscription provides two main operations:

- `request(n)` asks the publisher to emit up to n more elements.
- `cancel()` asks the publisher to stop emitting data for that subscriber.

Cancellation travels from downstream back toward upstream, in the opposite direction of `onNext`, `onError`, and `onComplete`.

~~~mermaid
sequenceDiagram
    participant D as Downstream
    participant O as Reactor operators
    participant U as Upstream publisher
    participant IO as I/O client or driver
    D->>O: subscribe / request(n)
    O->>U: subscribe / request(n)
    U->>IO: start I/O
    IO-->>U: data
    U-->>O: onNext
    O-->>D: onNext
    D->>O: cancel()
    O->>U: cancel()
    U->>IO: request cancel if adapter supports
~~~

`cancel()` is a best-effort request. The publisher should stop emitting signals to the canceled subscription and release resources it owns, yet cancellation is not a terminal signal. A subscriber does not receive `onComplete` just because it called cancel; nor does the publisher send `onError` to report that cancellation occurred.

After cancellation, an already-started callback or I/O call may still be running. Cancellation does not automatically roll back side effects, recall a transmitted packet, or guarantee the server did not process the request. This is a critical boundary between reactive flow control and external effects.

## 2. Distinguishing downstream completion and upstream cancellation

An operator can terminate downstream with a terminal signal while canceling upstream because it no longer needs more data.

Example with `take(1)`:

~~~java
Flux<Long> firstTick = Flux.interval(Duration.ofSeconds(1))
    .doOnCancel(() -> log.info("Interval source received cancel"))
    .take(1)
    .doOnComplete(() -> log.info("Downstream received one tick"));
~~~

When the first element arrives, `take(1)` emits `onComplete` downstream and cancels upstream so no further ticks arrive. Consequently, the hook above `take` observes cancellation, whereas the hook below observes completion. These two observations do not conflict; they describe opposite sides of the operator.

Operators and scenarios that commonly cancel inner publishers or upstream:

| Operator / scenario | Cancellation-related behavior |
| --- | --- |
| `take(n)` | Cancels upstream after receiving n elements and completes downstream |
| `timeout(...)` | Cancels the waiting source on expiration; usually emits `TimeoutException` downstream unless a fallback is given |
| `switchMap(...)` | Cancels the previous inner publisher before switching to a new inner publisher |
| `flatMap(...)` | When downstream cancels, requests cancellation of active inner publishers and upstream |
| `first`, `next`, or single-element operators | May cancel the source once the needed result arrives |
| Client cancels HTTP response | Framework may cancel the response body subscription |

Some operators have delayed-error modes or specialized policies; check the semantics of the overload in use. Do not assume every operator immediately cancels all inner work in every situation.

## 3. timeout cancels the source while downstream receives an error

`timeout` is an important example because downstream can receive an error while upstream receives cancellation:

~~~java
Mono<Profile> profile = profileClient.fetch(userId)
    .timeout(Duration.ofSeconds(2));
~~~

If the source fails to emit within the allowed time, `timeout` requests cancellation of the upstream subscription and emits `TimeoutException` downstream. If a fallback is provided, downstream receives the fallback result instead of an error:

~~~java
Mono<Profile> profile = profileClient.fetch(userId)
    .timeout(
        Duration.ofSeconds(2),
        profileCache.find(userId)
    );
~~~

Timeout bounds waiting time at the reactive layer. Whether the network request or database query actually halts depends on the adapter, transport, and driver. If the underlying API does not support cancellation, work may keep running after downstream receives the timeout. In that case, add timeouts on the client/driver itself or bound resources at the I/O layer.

## 4. When does cancellation actually stop real I/O?

The ability to stop I/O depends on the API and adapter type.

| I/O layer | Typical cancellation capability | What to verify |
| --- | --- | --- |
| Reactive HTTP client such as WebClient/Reactor Netty | Response subscription cancellation is usually propagated to request/response transport | Whether the request was already sent, whether the connection can be safely reused, and whether the server already executed side effects |
| Reactive database such as R2DBC | Driver may send a statement-cancel signal or stop reading results | Whether driver, database, and protocol support query cancellation; whether the server already began committing |
| `CompletableFuture` | Adapter can invoke `cancel` on the future when subscription cancels | Whether actual work observes cancellation; `CompletableFuture.cancel` does not guarantee interrupting running tasks |
| Callback API with `Cancellable`/`Disposable` | Can call the API's cancel/dispose method | Whether that method stops the producer, removes listeners, and releases resources |
| Blocking/JDBC API | Usually lacks automatic cancellation binding to Reactor | Whether the driver supports `Statement.cancel`, interrupts, or timeouts; the thread may be blocked inside native I/O |

You cannot conclude I/O has stopped simply because `doOnCancel` ran. That hook proves the subscription received a cancel signal at the hook's location; it does not prove the server, database, or blocking thread stopped working.

## 5. Reactive HTTP: client disconnect does not undo side effects

In Spring WebFlux, the response body is typically returned as a publisher. When a client disconnects or stops consuming the response, the framework can cancel the subscription and Reactor Netty can stop further reading/writing when the transport allows.

~~~java
Mono<ServerResponse> streamEvents(ServerRequest request) {
    Flux<Event> events = eventService.events()
        .doOnCancel(() -> log.info("Client stopped receiving event stream"));

    return ServerResponse.ok()
        .contentType(MediaType.APPLICATION_NDJSON)
        .body(events, Event.class);
}
~~~

If the client closes the connection, response-body cancellation can propagate back to `eventService.events()`. The source can stop polling or unregister listeners if designed to react to cancellation.

For requests creating orders or processing payments, however, the client closing the connection after the server received the request does not mean the business action is canceled. The server may already have persisted data or dispatched a command to a payment gateway. If the client retries because it received no response, the action could execute twice. Side-effecting APIs need idempotency keys, persisted transaction states, and a way to query status after timeouts.

## 6. Reactive databases: cancellation depends on driver and database

R2DBC provides a non-blocking API integrated with Reactive Streams. When downstream cancels a query publisher, the adapter/driver can stop emitting further rows and may ask the database to cancel the statement if the protocol supports it.

~~~java
Flux<Order> orders = databaseClient.sql("""
        SELECT id, status
        FROM orders
        WHERE tenant_id = :tenantId
        """)
    .bind("tenantId", tenantId)
    .map(row -> mapOrder(row))
    .all()
    .doOnCancel(() -> log.debug("Orders query canceled"));
~~~

`doOnCancel` only observes cancellation in the pipeline. To know whether the database stopped the query, verify driver, database, and protocol capabilities, and observe database-side metrics. A query may already have finished on the server before the cancel signal arrived.

For transactions, cancellation must be handled per transaction manager semantics. Never automatically equate cancellation with a successful commit or rollback. Use a reactive transaction abstraction and inspect its cleanup path; if commit status is ambiguous due to a dropped connection, reconcile by transaction ID or business key.

## 7. Blocking APIs: boundedElastic does not make I/O cancellable

A blocking API can be isolated from the event-loop using `subscribeOn(Schedulers.boundedElastic())`:

~~~java
Mono<LegacyResult> result = Mono.fromCallable(
        () -> legacyClient.callBlocking()
    )
    .subscribeOn(Schedulers.boundedElastic());
~~~

This prevents the blocking call from stalling event-loop threads. However, moving onto boundedElastic does not turn the API non-blocking and does not guarantee cancellation will stop an in-flight call. Some tasks may be interrupted when a worker is canceled; many blocking libraries ignore interrupts or remain blocked in socket/native calls.

If the library supports its own timeout, configure client or socket timeouts. If it exposes `Statement.cancel`, `Future.cancel`, or a dedicated cancel handle, wire that handle into the subscription. If no stop mechanism exists, cap concurrency, pool sizes, and wait durations so abandoned work cannot exhaust resources.

Never use `dispose()` or cancellation as proof that a blocking call stopped. Measure how long tasks continue running after subscribers leave and verify actual driver behavior.

## 8. Wiring callback API cancellation with Flux.create

A callback API may provide an unregistration handle. When wrapping it as a Flux, connect Flux cancellation to that handle.

~~~java
Flux<SensorEvent> events = Flux.create(sink -> {
    Cancellable registration = sensorClient.listen(
        sink::next,
        sink::error,
        sink::complete
    );

    sink.onCancel(registration::cancel);
    sink.onDispose(registration::dispose);
});
~~~

The example assumes `listen` returns a `Cancellable` object with `cancel()` to stop emitting events and `dispose()` to release the registration. Actual handle types depend on the SDK. If the SDK exposes only one cancel operation, use that operation according to the API contract.

`onCancel` suits actions specific to subscriber cancellation. `onDispose` runs whenever the sink is disposed across all termination paths—complete, error, and cancel; it suits releasing resources that need cleanup on every branch. If both hooks invoke the same operation, that operation must be idempotent or guarded against double release.

### Watch out for callbacks arriving after cancellation

A callback may already be queued before `cancel()` arrives. The adapter must tolerate late callbacks:

- Do not emit data into the sink after the source is canceled if the API lets you check status.
- Do not touch closed resources inside an executing callback.
- Ensure cleanup is thread-safe if cancellation and callbacks run concurrently.
- Log errors that cannot be forwarded downstream per library policy.

Do not call `subscribe()` inside a callback just to handle individual events; emit signals into the sink and let the downstream pipeline manage demand, errors, and cancellation.

## 9. Wiring cancellation with CompletableFuture

Reactor can convert a `CompletableFuture` into a Mono:

~~~java
Mono<Result> result = Mono.fromFuture(client.startAsync());
~~~

When the subscription is canceled, the Reactor adapter can forward cancellation to the future by default. Some overloads let you opt out of canceling the future when the Mono is canceled, such as the overload taking a `suppressCancel` parameter in Reactor versions that support it:

~~~java
Mono<Result> result = Mono.fromFuture(
    client.startAsync(),
    true
);
~~~

In this example, `true` instructs the adapter not to call cancel on the future when the subscription is canceled. Check the API signature of your Reactor version before using this overload.

Even if the future receives `cancel`, that does not guarantee background work halts. Under the `CompletableFuture` contract, the interrupt flag in `cancel(boolean)` does not mean a running task is guaranteed to be interrupted; `CompletableFuture` does not necessarily control the executor or I/O API doing the work. If the client provides an explicit cancel handle, retain that handle and wire it directly to cancellation.

## 10. Canceling an inner publisher in flatMap and switchMap

With `flatMap`, Reactor can subscribe to multiple inner publishers concurrently. If downstream cancels the entire pipeline, the operator requests cancellation of upstream and all active inner subscriptions. If an inner publisher already sent an I/O request, whether real I/O stops still depends on the inner publisher's adapter.

~~~java
Flux<Detail> details = ids.flatMap(
    id -> detailClient.fetch(id),
    8
);
~~~

The parameter `8` limits how many inner publishers are subscribed to concurrently under flatMap semantics. It bounds concurrency, not individual request duration. You can pair it with a timeout on each inner publisher:

~~~java
Flux<Detail> details = ids.flatMap(
    id -> detailClient.fetch(id)
        .timeout(Duration.ofSeconds(3)),
    8
);
~~~

`switchMap` fits when only the result for the latest input is still wanted, such as live search while a user types:

~~~java
Flux<SearchResult> results = queryChanges
    .switchMap(query ->
        searchClient.search(query)
            .timeout(Duration.ofSeconds(2))
    );
~~~

When a new query arrives, `switchMap` cancels the prior inner publisher. This prevents stale results from flowing downstream after a newer query has appeared. It stops the network request only if the client adapter actually supports cancellation. For side-effecting operations, do not use `switchMap` as a rollback mechanism; it suits read or computational tasks whose results can be discarded.

## 11. Cleanup when cancellation occurs

Resources tied to a subscription must be released on complete, error, and cancel. For synchronous resources, `using` manages lifecycle:

~~~java
Flux<Row> rows = Flux.using(
    () -> cursorFactory.open(query),
    cursor -> cursor.readRows(),
    Cursor::close
);
~~~

For resources with asynchronous cleanup, use `usingWhen` to define complete, error, and cancel handlers:

~~~java
Flux<Row> rows = Flux.usingWhen(
    connectionFactory.create(),
    connection -> connection.query(sql),
    connection -> connection.close(),
    (connection, error) -> connection.rollback().then(connection.close()),
    connection -> connection.rollback().then(connection.close())
);
~~~

The example assumes methods return publishers and a transaction was previously opened. In real applications, ensure the connection still closes if rollback fails; decide how to preserve the primary error, cleanup errors, and release timeouts. Never let cancellation orphan borrowed resources.

`doOnCancel` fits observation or lightweight synchronous actions:

~~~java
source.doOnCancel(() -> metrics.increment("stream.cancelled"));
~~~

Do not use `doFinally` to await asynchronous cleanup because that callback does not return a cleanup publisher for Reactor to compose. Use `usingWhen` when closing resources requires I/O or awaiting completion.

## 12. Cancellation is not rollback

Cancellation only states that the consumer no longer wishes to receive signals. It does not guarantee an external side effect is undone.

Example:

1. The client sends a payment request.
2. The server receives the request and dispatches a command to the payment gateway.
3. The client closes the connection before receiving a response.
4. The subscription cancels, yet the payment gateway may already have processed the transaction.
5. The client retries and risks creating a duplicate payment.

To handle this properly, side-effecting APIs should use:

- Idempotency keys so the same logical request does not create duplicate operations.
- Transaction IDs to query status after timeouts or dropped connections.
- System-owned transaction boundaries and commit/rollback mechanisms.
- Compensation workflows if side effects cannot be directly rolled back.
- Audit logs to reconcile operations accepted at lower layers.

Avoid putting naive “business rollback” logic inside `doOnCancel`. Cancellation can arrive after an operation committed or while external state is indeterminate. Rely on transaction state and target service contracts.

## 13. Observing cancellation through logs and metrics

Measure cancellation across multiple boundaries to see how far cancel requests travel:

~~~java
Mono<Response> response = client.fetch()
    .doOnCancel(() ->
        metrics.increment("client.subscription.cancelled")
    )
    .doFinally(signal ->
        log.debug("Client publisher terminated with {}", signal)
    );
~~~

Useful metrics:

- Number of canceled subscriptions.
- Number of I/O requests that sent cancel to the transport/driver.
- Time from receiving cancel until resources are released.
- Number of blocking tasks still running after cancellation.
- Number of cleanup errors or late callbacks.
- Number of timed-out requests and rate of requests completing after callers left.

Do not tag metrics with high-cardinality values like request ID or user ID. Use traces/logs to investigate individual requests; metrics should use bounded-cardinality tags such as client name, operation type, or outcome.

`doOnCancel` confirms cancellation at the hook's location. To verify real I/O stopped, use client/driver metrics or server/database observations. Avoid using one metric to represent all three layers.

## 14. Testing chain cancellation

`StepVerifier` can trigger cancel and verify the hook runs:

~~~java
AtomicBoolean cancelled = new AtomicBoolean();

StepVerifier.withVirtualTime(() ->
        Flux.interval(Duration.ofSeconds(1))
            .doOnCancel(() -> cancelled.set(true))
    )
    .thenAwait(Duration.ofSeconds(2))
    .expectNext(0L, 1L)
    .thenCancel()
    .verify();

assertTrue(cancelled.get());
~~~

The test verifies that the upstream subscription receives cancellation after downstream cancels. It does not yet prove a real socket or database query stopped.

### Testing callback adapters

For callback APIs, use a fake client that captures callbacks and cancel handles:

~~~java
AtomicBoolean registrationCancelled = new AtomicBoolean();

Flux<Event> events = Flux.create(sink -> {
    FakeRegistration registration =
        fakeClient.listen(sink::next, sink::error, sink::complete);

    sink.onCancel(() -> {
        registrationCancelled.set(true);
        registration.cancel();
    });
});

StepVerifier.create(events)
    .thenCancel()
    .verify();

assertTrue(registrationCancelled.get());
~~~

This test verifies that the adapter invokes cancel on the registration. A separate integration test should verify that the fake or real client actually stops callbacks and releases resources.

### Testing timeouts

~~~java
StepVerifier.withVirtualTime(() ->
        Mono.<String>never()
            .timeout(Duration.ofSeconds(5))
    )
    .thenAwait(Duration.ofSeconds(5))
    .expectError(TimeoutException.class)
    .verify();
~~~

The test verifies that timeout emits an error downstream. You can add `doOnCancel` before `timeout` to verify the source receives cancellation. Virtual time tests pipeline semantics without waiting five real seconds.

## 15. Common mistakes

- **Assuming cancel means I/O has stopped:** cancellation propagates only as far as adapters and underlying APIs support.
- **Treating cancellation as onComplete or onError:** cancel is a subscriber request, not a terminal signal.
- **Using doOnCancel as proof the server canceled the request:** the hook observes only the subscription at its own position.
- **Assuming boundedElastic makes blocking APIs cancellable:** the scheduler only isolates blocking; libraries may ignore interrupts.
- **Treating reactive timeout as a database/client timeout:** a reactive timeout can terminate downstream while underlying work keeps running.
- **Treating client disconnect as rollback:** side effects may already have executed on the server.
- **Using switchMap for side-effecting commands:** discarding old results does not undo sent commands.
- **Not wiring callback handles to sink cancellation:** Flux stops emitting while external listeners remain active.
- **Running cleanup twice:** onCancel and onDispose may both run; cleanup must be idempotent or guarded.
- **Ignoring late callbacks:** callbacks can race concurrently with cancellation and cleanup.
- **Leaving concurrency unbounded:** uncancellable I/O tasks can pile up even after downstream leaves.
- **Assuming canceling a transaction equals a successful rollback:** use a transaction manager and reconcile state when outcomes are uncertain.

## 16. Workflow for designing end-to-end cancellation

Before claiming an I/O operation is cancellable, check:

1. Who can cancel the subscription: HTTP client, timeout, operator, or Disposable owner?
2. Which operators and adapters does cancellation pass through?
3. Does the I/O API expose cancel, dispose, statement cancel, or its own timeout?
4. Does the driver/transport actually transmit the cancel command to the server?
5. If work cannot be stopped, are concurrency and execution time bounded?
6. Which resources require cleanup on cancel, and is that cleanup asynchronous?
7. Can callbacks arrive after cancellation, and is the adapter thread-safe?
8. Do already-dispatched side effects require idempotency or compensation?
9. Which metrics confirm cancellation at subscription, client, and server layers?
10. Do tests distinguish pipeline cancellation from actual I/O termination?

Cancellation is an essential part of the Reactive Streams contract, allowing downstream to stop receiving data and request upstream to halt work. Reactor propagates this request through operators and adapters, yet the ability to stop an I/O task depends on the underlying API, transport, and driver. Wire cancellation into callback/future handles, use `using` or `usingWhen` to release resources, configure timeouts at both reactive and client layers when needed, and never equate cancellation with business rollback. Testing each boundary separately reveals exactly what stopped, what kept running, and which resources were reclaimed.
