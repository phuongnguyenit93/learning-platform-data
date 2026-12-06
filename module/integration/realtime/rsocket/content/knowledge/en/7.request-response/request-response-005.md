# Response Timeouts and Request Cancellation

In realtime communication, a request should not wait indefinitely. The target service may be slow, lose connectivity, or fail to emit a response. If the client keeps holding requests, streams, and related resources, the number of pending requests can grow and overload the system.

RSocket supports cancelling an active interaction using a **CANCEL** frame. In Java applications using Reactor, cancellation typically starts when a subscriber cancels its subscription or an operator such as **timeout** stops waiting and cancels the upstream source. To use this mechanism properly, you need to design timeouts on both the client and server, understand how cancellation propagates, and recognize that cancelling communication does not equate to business rollback.

## 1. Why bound wait times?

A request-response typically passes through multiple steps: the client sends the request, the server receives and decodes the payload, authenticates, calls a service or database, builds the response, and sends it back to the client. Any step can take longer than expected.

If the client has no timeout, a request can hold resources for a very long time:

- The subscription and stream state remain alive.
- Memory is held by the request, response, or associated closures.
- Database connections or downstream service connections can stay occupied.
- Users must wait without knowing whether the operation is still progressing or hung.
- Under increased load, pending requests can exhaust threads, connection pools, or memory.

A timeout sets a limit on how long one side is willing to wait. When the time limit expires, that side stops waiting and can request cancellation of the active interaction.

## 2. Distinguishing timeout, deadline, and cancellation

These three concepts are related, not identical:

| Concept | Meaning | Example |
|---|---|---|
| Timeout | Maximum duration an operation is allowed to wait | Wait at most 2 seconds for a response |
| Deadline | Absolute point in time by which an operation must complete | Request must finish before 10:30:05 UTC |
| Cancellation | Signal to stop an active task or interaction | Client no longer needs the response and sends CANCEL |

A timeout is usually measured from when subscribing or sending the request starts. A deadline represents the remaining time budget for the entire business operation, which may span multiple service calls.

For example, an API gateway has a total budget of 3 seconds. It has already spent 1 second on authentication and initial processing, leaving about 2 seconds for the downstream RSocket request. If each layer independently sets a 3-second timeout, the total elapsed time can exceed the original budget.

RSocket provides stream cancellation, but cross-service business deadlines must be agreed upon and propagated by the application, such as via metadata. Do not assume an arbitrary timeout value in metadata is a standard deadline field that every RSocket peer automatically understands.

## 3. Client-side timeout with Reactor

With `Mono`, the **timeout(Duration)** operator emits a `TimeoutException` if the source does not emit a signal within the configured duration. When a timeout occurs, the operator cancels the upstream source's subscription.

Example of a client calling a request-response route:

~~~java
import java.time.Duration;
import reactor.core.publisher.Mono;

public Mono<OrderDetails> findOrder(String orderId) {
    return requester
        .route("orders.find")
        .data(orderId)
        .retrieveMono(OrderDetails.class)
        .timeout(Duration.ofSeconds(2));
}
~~~

In this example, the client waits at most 2 seconds. If the response arrives before the deadline, the `Mono` emits the result normally. Otherwise, the client receives a `TimeoutException` and Reactor cancels the upstream source.

You can log when the source is cancelled to observe this behavior:

~~~java
public Mono<OrderDetails> findOrder(String orderId) {
    return requester
        .route("orders.find")
        .data(orderId)
        .retrieveMono(OrderDetails.class)
        .doOnCancel(() -> log.debug(
            "RSocket request cancelled: {}", orderId))
        .timeout(Duration.ofSeconds(2));
}
~~~

On timeout, the `timeout` operator cancels the subscription of `retrieveMono`; `doOnCancel` placed upstream observes the cancellation signal. In RSocket integration, cancelling the subscription of an active request is translated into the protocol's stream cancellation mechanism.

### Returning a fallback on timeout

Some business flows can use cached data if the primary service responds too slowly:

~~~java
public Mono<OrderDetails> findOrder(String orderId) {
    Mono<OrderDetails> remote = requester
        .route("orders.find")
        .data(orderId)
        .retrieveMono(OrderDetails.class);

    return remote.timeout(
        Duration.ofSeconds(2),
        Mono.defer(() -> cache.findOrder(orderId))
    );
}
~~~

On timeout, Reactor cancels the remote source and switches to the fallback publisher. The fallback also needs its own time limit and error handling. Do not use a cache for data requiring immediate consistency if the business does not allow stale results.

### Handling timeout errors specifically

You can distinguish timeouts from other errors to return an appropriate message:

~~~java
return requester
    .route("orders.find")
    .data(orderId)
    .retrieveMono(OrderDetails.class)
    .timeout(Duration.ofSeconds(2))
    .onErrorMap(
        TimeoutException.class,
        ex -> new OrderServiceTimeoutException(orderId, ex)
    );
~~~

Do not turn all errors into timeouts or return internal stack traces to the client. Timeouts, server application errors, connection errors, and decoding errors carry different meanings; keeping them separate makes retries and monitoring more accurate.

## 4. Stream timeouts differ from single-response timeouts

With `Flux`, timeout semantics require attention. The **timeout(Duration)** operator monitors the wait time for the next signal: if no new element arrives within that duration, the stream emits a `TimeoutException` and cancels upstream.

~~~java
Flux<PriceUpdate> prices = requester
    .route("prices.stream")
    .data("ACME")
    .retrieveFlux(PriceUpdate.class)
    .timeout(Duration.ofSeconds(5));
~~~

This example sets a 5-second limit on the silence interval between signals. If the market produces no updates for more than 5 seconds, the stream times out even though the connection is still active.

This is not a total stream duration limit. If the stream receives data steadily every 2 seconds, it can run for hours without timing out.

If you want to limit the total observation time, use **take(Duration)**:

~~~java
Flux<PriceUpdate> firstMinute = requester
    .route("prices.stream")
    .data("ACME")
    .retrieveFlux(PriceUpdate.class)
    .take(Duration.ofMinutes(1));
~~~

`take(Duration)` ends the stream after one minute and cancels upstream. It completes normally in Reactor semantics, whereas `timeout(Duration)` emits a timeout error if no signal arrives on time.

Choose based on the business need:

- Request-response: timeout is usually the total time spent waiting for one response.
- Request-stream: timeout can be the maximum wait between two elements or the overall session deadline.
- Request-channel: consider limits for each direction, the overall deadline, and how one side closes.
- Heartbeat/keepalive: checks connection health, does not replace per-request business timeouts.

## 5. How does request cancellation work in RSocket?

Each RSocket interaction has a Stream ID. When a peer no longer needs an active interaction, it can send a **CANCEL** frame with the corresponding Stream ID. The other peer receives the signal and should stop work associated with that stream.

A request-stream might unfold as follows:

~~~mermaid
sequenceDiagram
    participant C as Client
    participant S as RSocket Server
    C->>S: REQUEST_STREAM
    S-->>C: PAYLOAD 1
    S-->>C: PAYLOAD 2
    Note over C: Timeout or user stops watching
    C->>S: CANCEL (Stream ID)
    Note over S: Cancel publisher and release resources
~~~

In a Reactor application, `Subscription.cancel()` is a signal at the Reactive Streams layer. The RSocket library bridges that signal to the `CANCEL` frame of the active stream.

Cancellation can occur when:

- The client calls `dispose()` or cancels the subscription.
- The `timeout` operator expires.
- The `take` operator receives enough elements or expires.
- The user closes a screen or aborts an operation.
- A downstream processing step is no longer interested in the result.

`CANCEL` terminates the corresponding interaction. It does not close the entire RSocket connection; other streams on the same session can still continue.

## 6. The server must react to cancellation

The server should build publishers capable of stopping when the subscription is cancelled. With Reactor, you can observe cancellation with `doOnCancel` or all terminal signals with `doFinally`.

~~~java
@MessageMapping("reports.stream")
public Flux<ReportRow> streamReport(ReportQuery query) {
    return reportService.streamRows(query)
        .doOnCancel(() -> log.info(
            "Report stream cancelled: {}", query.reportId()))
        .doFinally(signal -> log.debug(
            "Report stream finished: {}", signal));
}
~~~

When the client sends `CANCEL`, the server-side subscription is cancelled. A cooperative reactive publisher stops emitting new elements and releases resources it owns.

### Cancellation does not automatically stop all work

If the handler has called a blocking API, launched a task outside Reactor, or sent a command to a system that does not support cancellation, cancellation may not stop that work.

For example, if a thread is executing a blocking query and the database driver does not support cancellation, the client sending `CANCEL` does not guarantee the query stops immediately. Similarly, an email already sent or a transaction already committed is not automatically revoked simply because the requester is no longer waiting for the response.

To make cancellation effective:

- Prefer non-blocking APIs and publishers that support cancellation.
- Propagate cancellation signals to downstream database or HTTP clients if the library supports it.
- Stop data-emission loops upon receiving cancellation.
- Release cursors, file handles, buffers, and temporary resources.
- Do not catch and ignore cancellation as a normal business error.
- For long-running tasks that cannot cancel immediately, check cancellation flags at safe points.

## 7. Server-side timeouts

Client timeouts protect the caller's wait time. The server also needs to bound the time spent on internal work, because a client might not set a timeout or a connection loss might not be detected immediately.

For example, the server limits query duration:

~~~java
@MessageMapping("orders.find")
public Mono<OrderDetails> findOrder(String orderId) {
    return orderService.findOrder(orderId)
        .timeout(Duration.ofSeconds(3))
        .doOnCancel(() -> log.debug(
            "Order lookup cancelled: {}", orderId));
}
~~~

If the service emits no signal within 3 seconds, the server-side publisher emits a timeout error. The framework maps that error to an RSocket interaction error according to the configured error-handling mechanism. Standardize returned error codes and messages so internal details are not exposed.

Server timeouts do not replace client timeouts. The two sides serve different purposes:

- The client limits how long the caller waits.
- The server limits how long resources are held to process a request.
- Downstream databases or HTTP clients need their own timeouts aligned with the remaining budget.

## 8. Propagating deadlines across multiple services

A request may traverse a gateway, service A, service B, and a database. If each layer starts a fresh timeout without accounting for elapsed time, the total time can exceed what the user accepts.

You can pass an absolute deadline or remaining time in application metadata. For example:

1. The gateway creates a 5-second deadline upon receiving the request.
2. After 1 second, the gateway calls service A and passes the remaining time of 4 seconds.
3. Service A uses 1.5 seconds, leaving 2.5 seconds before calling service B.
4. Service B must not grant itself another full 5 seconds; it must respect the remaining budget.

If passing an absolute deadline, machines must have sufficiently synchronized clocks. If passing remaining time, subtract elapsed time at each hop and avoid inflating the budget due to clock skew or inconsistent metadata handling.

Deadline metadata is an application-level contract. Specify the unit, format, maximum value, handling of missing or invalid values, and never trust deadline data from a peer not authorized to invoke the route.

## 9. Distinguishing timeout, CANCEL, COMPLETE, and ERROR

These signals express different states:

| Signal | Meaning | Typical action |
|---|---|---|
| Client-side timeout | The client waited too long | Report local timeout and cancel upstream request |
| CANCEL | A peer asks to stop an active stream | The other peer cancels its publisher and cleans up resources |
| COMPLETE | One direction of a stream completed normally | Close that data-emission direction |
| ERROR | The interaction ended due to an error | Deliver the error to the subscriber and clean up resources |

A timeout is not a standalone RSocket frame. It is a timing policy at the application or library layer. When a timeout causes subscription cancellation, RSocket can propagate that cancellation using `CANCEL`.

`CANCEL` does not equal `ERROR`: the cancelling side is only stating it no longer needs the stream. `COMPLETE` denotes normal completion. `ERROR` denotes termination due to failure.

In request-channel, `COMPLETE` from one side may close only that side's sending direction; the other direction can remain active. `CANCEL` cancels the interaction by Stream ID, so distinguish between one side finishing sending and the entire interaction being cancelled.

## 10. Retrying after timeout and idempotency

A timeout does not confirm whether the server executed the business logic or not. The server may never have received the request, may still be processing it, may have committed the change with a delayed response, or may have sent a response the client never received.

Therefore, retrying a write command can create duplicate side effects. For instance, the client creates a payment, hits a timeout, and resends; if the server already recorded the first attempt, the second attempt could create a duplicate transaction.

For operations with side effects:

- Use a unique idempotency key or request ID.
- Persist the processing result keyed by that ID so duplicate requests can receive the original result.
- Distinguish retryable errors from validation or authorization errors.
- Use exponential backoff and jitter to avoid many clients retrying simultaneously.
- Set a total deadline for the entire retry sequence.
- Only retry automatically when the business allows it.

Cancellation likewise does not roll back a committed transaction. If you need to undo an operation that has already started, design a separate business command with state checks and compensation rules.

## 11. Testing timeouts and cancellation

You can use Reactor Test to verify timeouts and cancellation without waiting in real time.

### Testing timeout

~~~java
StepVerifier.withVirtualTime(() ->
        Mono.<String>never().timeout(Duration.ofSeconds(3)))
    .expectSubscription()
    .thenAwait(Duration.ofSeconds(3))
    .expectError(TimeoutException.class)
    .verify();
~~~

Virtual time makes testing the `timeout` operator fast and deterministic. The test verifies that a source emitting no signal within the limit produces a timeout error.

### Testing cancellation

~~~java
AtomicBoolean cancelled = new AtomicBoolean();

Mono<String> source = Mono.<String>never()
    .doOnCancel(() -> cancelled.set(true));

StepVerifier.create(source)
    .thenCancel()
    .verify();

assertThat(cancelled).isTrue();
~~~

This test verifies that when the subscriber cancels, the publisher observes cancellation.

### RSocket integration testing

At the client/server integration level, also test:

1. The client calls request-response and receives the response before timeout.
2. The server does not respond; the client times out and the server observes cancellation while the stream is active.
3. The client cancels a request-stream after several elements; the server stops emitting.
4. The server times out on a downstream call; the client receives a standardized error.
5. The connection closes while a request is in flight; resources are cleaned up.
6. An operation commits before timeout; retrying with the same idempotency key does not create a second side effect.
7. Multiple requests time out simultaneously; the system does not retain unnecessary subscriptions, buffers, or connections.

## 12. Timeout design checklist

Before deploying a route to production, determine:

- Default timeout and maximum timeout for the route.
- Overall business deadline and how remaining budget is passed in metadata.
- Separate timeouts for databases and downstream services.
- Behavior on timeout: return an error, use cache, or fallback.
- Which publishers can observe and execute cancellation.
- Which resources must be freed when the client cancels or disconnects.
- Which operations require an idempotency key before retrying.
- Metrics for timeouts, cancellations, in-flight requests, and processing duration.
- Logs containing correlation IDs without sensitive data.

## 13. Conclusion

Timeout limits wait duration; deadline manages the time budget end-to-end across a business flow; cancellation requests stopping an active interaction. In RSocket, `CANCEL` terminates a stream by Stream ID. In Reactor, `timeout`, `take`, `dispose`, or cancelling a subscription can trigger a cancellation signal and propagate it down to the RSocket publisher.

For a stable realtime system, set appropriate timeouts on the client, server, and downstream services; design cancellable publishers; release resources promptly; and use idempotency for operations with side effects. Always remember that the client stopping waiting does not prove the server has not executed the business logic, so timeouts, cancellation, and retries must be designed together.
