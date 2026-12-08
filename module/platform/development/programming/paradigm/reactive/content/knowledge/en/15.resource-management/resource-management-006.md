# Discarded Elements, Unconsumed Buffers, and Resources Needing Release

In **REACTIVE_PROGRAMMING**, `Mono` and `Flux` manage asynchronous data streams under the `Publisher–Subscriber` contract. A pipeline may filter out elements, drop data when downstream cannot keep up, hold elements in a buffer, or be cancelled before all elements are consumed. If an element is simply an immutable value on the heap, dropping it usually requires no special handling. However, if the element holds a resource such as a reference-counted buffer, file handle, lease, or native object, discarding it without releasing it can cause resource leaks.

Resource management in Reactor therefore requires considering two distinct lifecycles: **the lifecycle of individual elements** and **the lifecycle of resources allocated for a subscription**. `doOnDiscard` helps clean up elements discarded by operators that support discard; `using` and `usingWhen` manage resources bound to a subscription; and `doFinally` helps observe terminal signals to perform appropriate synchronous tasks.

## 1. An Element May Never Reach Downstream

An element emitted from upstream will not necessarily be processed by the final Subscriber. Along the way through the pipeline, an element may be removed at multiple points:

- `filter` discards elements that fail the predicate.
- `take`, `takeWhile`, or `takeUntil` stop accepting data once the limit or condition is met.
- `onBackpressureDrop` drops new elements when downstream has no demand.
- `onBackpressureLatest` keeps the newest value and discards the older value being replaced when downstream is slow.
- Bounded buffers may drop elements according to an overflow policy or release pending elements when the subscription is cancelled.
- An operator may clear data held in its queue when upstream errors or downstream cancels.

For example, a reference-counted buffer is filtered before decoding:

```java
Flux<ByteBuf> frames = inboundFrames;

Flux<Message> messages = frames
    .filter(ByteBuf::isReadable)
    .map(this::decode);
```

If `filter` discards an unreadable `ByteBuf`, the `map` callback does not run for that buffer. If buffer ownership requires calling `release()`, releasing only inside `map` is insufficient. Similarly, elements still sitting in a queue may never reach `map` when the subscription is cancelled.

That is why you must clearly define who is responsible for releasing an element on each branch: normally consumed elements, filtered elements, dropped elements, elements replaced in a buffer, and elements still pending at cancellation.

## 2. Distinguishing Drop, Discard, and Unconsumed Buffers

These concepts are related but not synonymous:

| Concept | What happens | Example |
|---|---|---|
| Drop | An element is dropped by policy when downstream lacks sufficient demand | `onBackpressureDrop` |
| Discard | An element is removed from the stream by an operator and will not be emitted further from that point | `filter`, replacing an older value in `latest`, queue cleanup |
| Unconsumed buffer | An element has been received and held while waiting for downstream demand or processing | `onBackpressureBuffer`, operator merge queues |
| Cancel | Downstream requests stopping the subscription | `Subscription.cancel()`, `take(n)` after receiving enough elements |

An unconsumed buffer is not yet a dropped element. It is still being held so it can be emitted once downstream has demand. However, when the subscription terminates or an overflow policy removes it, that element must be handled under the discard lifecycle.

Cancellation also does not mean every resource is automatically released. Reactor propagates the cancellation request along the subscription chain and operators clean up their internal queues. Nevertheless, if an element holds an off-heap resource or is reference-counted, the application must use a cleanup mechanism matching that operator and resource type.

## 3. Using `doOnDiscard` for Discarded Elements

Reactor provides `doOnDiscard(Class, Consumer)` to register a cleanup callback for elements discarded by upstream operators that support discard. The callback receives the discarded element itself, allowing resource release or metric recording.

```java
Flux<Message> messages = inboundFrames
    .filter(ByteBuf::isReadable)
    .doOnDiscard(ByteBuf.class, buffer -> buffer.release())
    .map(buffer -> {
        try {
            return decoder.decodeCopy(buffer);
        } finally {
            buffer.release();
        }
    });
```

In this example:

- `filter` discards buffers that have no readable data.
- `doOnDiscard` is placed downstream of `filter`, so the hook can be propagated back through the context to receive `ByteBuf` instances discarded by discard-supporting upstream operators.
- For buffers that pass through to `map`, the decoding function produces an independent `Message`; `finally` releases the buffer after decoding, even if decoding throws an error.

`decodeCopy` in the example must produce output data that no longer depends on the `ByteBuf`'s memory region. If the result keeps a view or reference to the original buffer, do not release the buffer here; transfer ownership or retain it according to the buffer library's rules.

### Where to Place `doOnDiscard`

`doOnDiscard` is a hook placed into the context for upstream operators that support discard. Therefore, place it after operators that may discard elements and near the end of the pipeline to cover as many upstream operators as possible:

```java
source
    .filter(this::isUseful)
    .take(100)
    .doOnDiscard(PooledPayload.class, PooledPayload::release)
    .map(this::decode);
```

The hook works only with operators that implement discard support. It is not a universal callback for every element that fails to reach `doOnNext`, nor does it replace cleanup for resources allocated independently outside the stream. Check the operator documentation and the exact Reactor version in use before relying on the hook for a specific path.

## 4. Choosing a Backpressure Policy Also Means Choosing How to Handle Elements

When a source can emit faster than downstream can consume, the application must decide whether to buffer, drop, or reject data. With elements holding resources, each policy requires corresponding lifecycle handling.

### Dropping New Elements When Downstream Is Not Ready

`onBackpressureDrop` discards elements arriving while downstream has no demand. You can provide a dedicated callback for dropped elements:

```java
Flux<Event> events = hotEventSource()
    .onBackpressureDrop(event -> {
        droppedMetrics.increment();
        event.release();
    });
```

This callback is where the application handles dropped elements according to the chosen policy, such as incrementing a counter and releasing the payload. This strategy fits loss-tolerant data like certain telemetry or updates where not every intermediate state needs to be kept.

### Keeping Only the Latest Value

`onBackpressureLatest` retains the most recent value when downstream is slow; a waiting value may be replaced by a newer one:

```java
Flux<State> states = hotStateSource()
    .onBackpressureLatest()
    .doOnDiscard(State.class, State::release);
```

This policy fits when the current state matters more than every intermediate change, such as current position or the latest snapshot. It is unsuitable for transactions, audit events, or data requiring every individual element to be processed.

### Bounded Buffers

`onBackpressureBuffer(maxSize)` holds unconsumed elements in a bounded queue. When the limit is exceeded, the operator signals an overflow error instead of letting the buffer grow unbounded:

```java
Flux<Payload> buffered = payloadSource
    .onBackpressureBuffer(256)
    .doOnDiscard(Payload.class, Payload::release);
```

The discard hook helps clean up payloads removed by discard-supporting upstream operators, such as elements remaining in the buffer when the queue is drained on termination or cancellation. Verify the operator's discard support in your specific Reactor version and ensure the callback releases only once.

Buffers absorb short bursts; they do not solve a sustained situation where average arrival rate always exceeds processing rate. For critical data, consider persisting to a broker or log so consumers can replay, rather than relying on an in-memory queue.

## 5. Avoiding Double Release of the Same Element

Reference-counted resources like Netty `ByteBuf` typically require balanced retain and release counts. Under-releasing causes leaks; double-releasing can cause memory-access errors or reference-count errors.

Each element should have only one owner responsible for cleanup along any given path:

- Processed elements: the normal processing callback releases after completion or clearly transfers ownership.
- Dropped elements: the drop callback is responsible for cleanup.
- Elements discarded by an operator: the discard hook is responsible for cleanup.
- Subscription-bound resources: `using` or `usingWhen` manages cleanup on termination.

Do not attach the same `release()` call across multiple callbacks that could be invoked for the same discard event. For instance, if `onBackpressureDrop` already takes a callback and releases dropped elements, do not assume you can add another hook that also releases the same element without checking the exact operator semantics. Determine which cleanup path is actually called and test the release count.

For mutable objects or resources with complex ownership, write an idempotent cleanup function if the library allows it. However, idempotency does not replace properly understanding ownership and reference counting.

## 6. Managing Subscription-Lifecycle Resources with `using`

Some resources are created specifically for each subscription, such as file-reading streams, cursors, or sessions. `using` ties resource creation, resource usage, and cleanup to the Publisher's lifecycle.

```java
Flux<String> lines = Flux.using(
    () -> openLineReader(path),
    reader -> Flux.fromIterable(reader.readAllLines()),
    LineReader::close
);
```

The supplier creates a `LineReader` on subscription. The second function creates a Publisher using the reader. The cleanup function is invoked when the stream terminates or is cancelled per `using` semantics. Each subscription gets its own resource rather than sharing an already-closed reader with another subscription.

`using` fits synchronous cleanup. If closing the resource is also an asynchronous operation that must be awaited to completion, use `usingWhen`.

## 7. Using `usingWhen` for Asynchronous Cleanup

`usingWhen` manages a resource acquired from a Publisher and allows defining separate cleanup for three termination paths: completion, error, and cancellation.

```java
Mono<Result> result = Mono.usingWhen(
    connectionFactory.create(),
    connection -> query(connection),
    connection -> connection.close(),
    (connection, error) ->
        connection.rollback().then(connection.close()),
    connection ->
        connection.rollback().then(connection.close())
);
```

In this example:

- `connectionFactory.create()` provides a connection for the subscription.
- `query(connection)` executes the work and returns the result Publisher.
- On normal completion, `connection.close()` runs.
- On error, the transaction is rolled back and then the connection is closed.
- On cancellation, the transaction is also rolled back and then the connection is closed.

`usingWhen` waits for the corresponding cleanup Publisher to finish before emitting the appropriate terminal signal downstream. Errors during cleanup can also affect the final signal; design and test the cleanup error-handling policy, especially when the primary source has already failed.

Do not replace asynchronous cleanup with a blocking call inside `doFinally`. The `doFinally` callback suits short synchronous operations like stopping a timer or recording metrics; it does not provide a Publisher for Reactor to await an asynchronous resource-closing operation.

## 8. Distinguishing `doFinally`, `doOnCancel`, and `usingWhen`

| Mechanism | When it runs | Primary role |
|---|---|---|
| `doOnCancel` | When a cancellation request is received | Observe or react synchronously to cancel |
| `doFinally` | After complete, error, or cancel | Record final signal type, stop timers, or run synchronous cleanup |
| `using` | When the resource scope ends or is cancelled | Create and synchronously clean up a resource per subscription |
| `usingWhen` | On complete, error, or cancel | Clean up a resource via an async Publisher and await the outcome |
| `doOnDiscard` | When an element is removed by a discard-supporting upstream operator | Clean up resources attached to discarded elements |

Do not use `doOnCancel` in place of cleanup for complete or error, because that callback applies only to cancellation. Do not use `doFinally` assuming an async operation has completed; its callback has no mechanism to return a cleanup Publisher for Reactor to await.

## 9. Combining Element Cleanup with Subscription Resource Cleanup

A pipeline may simultaneously own a subscription-level resource and many per-element resources. For example, an application opens a session to read frames, where each frame is a reference-counted buffer:

```java
Flux<Message> messages = Flux.usingWhen(
    sessionFactory.open(),
    session -> session.receiveFrames()
        .filter(ByteBuf::isReadable)
        .doOnDiscard(ByteBuf.class, ByteBuf::release)
        .map(frame -> {
            try {
                return decoder.decodeCopy(frame);
            } finally {
                frame.release();
            }
        }),
    session -> session.close(),
    (session, error) -> session.abort().then(session.close()),
    session -> session.abort().then(session.close())
);
```

The session is cleaned up on complete/error/cancel thanks to `usingWhen`. Frames are released when filtered out thanks to `doOnDiscard`, or after succeeding/failing decoding thanks to `finally`. The two mechanisms manage two distinct kinds of ownership.

The example assumes `decodeCopy` creates a `Message` independent of the frame's memory region. If `Message` retains a reference to the buffer, transfer ownership or retain before releasing. Also verify that `session.receiveFrames()` and intermediate operators support discard for the frame type in use.

## 10. Testing Discarded Elements and Cleanup

Tests should verify both downstream output and cleanup invocation counts. For elements discarded by `filter`, you can use a counter:

```java
AtomicInteger released = new AtomicInteger();

Flux<Integer> values = Flux.just(1, 2, 3, 4)
    .filter(value -> value % 2 == 0)
    .doOnDiscard(Integer.class, value -> released.incrementAndGet());

StepVerifier.create(values)
    .expectNext(2, 4)
    .verifyComplete();

assertEquals(2, released.get());
```

In the example using `Integer`, the counter merely illustrates the discard hook. With real resources, the callback releases buffers or closes payloads via the corresponding API.

You can test cleanup on cancellation with a resource managed by `usingWhen`:

```java
AtomicInteger closed = new AtomicInteger();

Flux<Integer> source = Flux.usingWhen(
    Mono.fromSupplier(Resource::new),
    resource -> Flux.interval(Duration.ofMillis(100)).map(tick -> resource.read()),
    resource -> Mono.fromRunnable(() -> {
        resource.close();
        closed.incrementAndGet();
    }),
    (resource, error) -> Mono.fromRunnable(() -> {
        resource.close();
        closed.incrementAndGet();
    }),
    resource -> Mono.fromRunnable(() -> {
        resource.close();
        closed.incrementAndGet();
    })
);

StepVerifier.withVirtualTime(() -> source)
    .thenAwait(Duration.ofMillis(100))
    .expectNextCount(1)
    .thenCancel()
    .verify();

assertEquals(1, closed.get());
```

This test verifies that cancellation cleanup runs after the Subscriber cancels. `Resource` is an illustrative resource type with `read()` and `close()` methods; in an application, use the actual resource type and cleanup Publisher. For truly asynchronous cleanup, await or verify that the cleanup Publisher finishes before checking final state.

Beyond these tests, test overflow, errors in the mapper, cleanup errors, multiple subscriptions, and cases where downstream consumes only part of the data before cancelling. For reference-counted buffers, retain and release counts must balance across every termination path.

## 11. Common Resource Management Mistakes

| Mistake | Consequence | Resolution |
|---|---|---|
| Releasing only inside `doOnNext` | Elements filtered out or sitting in a buffer at cancel time never hit the callback | Use discard hooks for supporting operators and explicit cleanup for consumed elements |
| Assuming cancel automatically closes all resources | Files, sessions, or native buffers may remain open | Manage resource scope with `using` or `usingWhen` |
| Using unbounded buffers | Growing backlogs can exhaust heap | Use bounded buffers and define an overflow policy |
| Using drop without handling dropped elements | Resources attached to elements leak | Provide a drop callback or discard hook on the right path |
| Placing `doOnDiscard` before discarding operators | The hook is not in the downstream context covering those operators | Place the hook after operators that may discard |
| Releasing the same element in multiple callbacks | Double release or reference-count errors | Assign one cleanup owner per path |
| Closing async resources inside `doFinally` by blocking | Blocks threads and fails to manage cleanup timing properly | Use `usingWhen` with a cleanup Publisher |
| Not testing cleanup on error | Resources or transactions may be left behind | Define error cleanup and test it explicitly |

## 12. Pre-Production Pipeline Checklist

1. Which elements carry resources that require release, close, or dispose?
2. Can elements be filtered, dropped, replaced by latest, overflowed, or sit in a queue at cancel time?
3. Which operators in the pipeline support discard, and is `doOnDiscard` placed in the right position?
4. Where are normally consumed elements released?
5. Is there any risk of cleaning up the same element twice?
6. Are per-subscription resources managed with `using` or `usingWhen`?
7. Does cleanup have explicit policies for complete, error, and cancel?
8. Are buffers bounded with an explicit overflow policy?
9. Do tests verify cleanup after filter, drop, overflow, error, and cancellation?

Managing resources in a reactive pipeline requires handling both elements that never reach downstream and resources that live for the duration of a subscription. Use `doOnDiscard` for elements removed by supporting operators, drop callbacks for explicit drop policies, and `using`/`usingWhen` for per-subscription resources. With clear ownership, bounded buffers, and tests across every complete/error/cancel path, a pipeline can stop cleanly without leaving unreleased resources behind.
