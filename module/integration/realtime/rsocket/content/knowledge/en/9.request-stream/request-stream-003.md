# Sequence of REQUEST_STREAM, PAYLOAD, and REQUEST_N

RSocket uses the **request-stream** interaction when a caller sends a single request and expects a sequence of zero or more results. On the wire, the caller opens the interaction with a `REQUEST_STREAM` frame. This frame carries the request payload and the initial amount of data the caller is ready to receive. The responder sends each item using a `PAYLOAD` frame; when more data is needed, the requester sends a `REQUEST_N` frame to grant additional demand.

This is a protocol-level backpressure mechanism. It lets the receiver regulate the sender's emission rate according to current consumption capacity. In Java, request-stream is typically represented by Reactor's `Flux<T>`: the subscriber requests data, processes each item, and can cancel the subscription when the stream is no longer needed.

## 1. Three Main Frames in Request-Stream

| Frame | Role | Transmission Direction in Typical Request-Stream |
|---|---|---|
| `REQUEST_STREAM` | Opens a new stream, carrying the request payload and initial request N. | Requester → Responder |
| `PAYLOAD` | Carries a response item; the `NEXT` flag indicates a new item, and the `COMPLETE` flag indicates the stream has ended. | Responder → Requester |
| `REQUEST_N` | Requests the responder to emit an additional number of payloads. | Requester → Responder |

Each interaction has a non-zero stream ID. The `REQUEST_STREAM`, `PAYLOAD`, and `REQUEST_N` frames for that interaction all use the same stream ID. The responder does not allocate a new ID for each returned item.

`REQUEST_N` carries no business data. It only updates the remaining allowed demand to emit. Conversely, `PAYLOAD` carries the actual response content. Separating data frames from control frames allows both sides to manage flow independently of application content.

## 2. Overall Sequence: REQUEST_STREAM → PAYLOAD → REQUEST_N

Suppose the client asks the server to send price quotes for symbol `ACME`. Initially, the client is ready to receive two items:

```text
Requester (Client)                         Responder (Server)
       |                                           |
       | REQUEST_STREAM, streamId=1, initialN=2   |
       | data={"symbol":"ACME"}                  |
       |------------------------------------------>|
       |                                           |
       |                         process request   |
       |                                           |
       | PAYLOAD, streamId=1, NEXT=1               |
       |<------------------------------------------|
       | PAYLOAD, streamId=1, NEXT=1               |
       |<------------------------------------------|
       |                                           |
       | REQUEST_N, streamId=1, n=3                |
       |------------------------------------------>|
       |                                           |
       | PAYLOAD, streamId=1, NEXT=1               |
       |<------------------------------------------|
       | PAYLOAD, streamId=1, NEXT=1               |
       |<------------------------------------------|
       | PAYLOAD, streamId=1, NEXT=1, COMPLETE=1   |
       |<------------------------------------------|
       |                                           |
       | stream ends                               |
```

The sequence can be broken down into steps:

1. The requester creates a new stream, assigns a stream ID, and sends `REQUEST_STREAM` along with the request payload.
2. `REQUEST_STREAM` contains the **initial request N** field, indicating the initial number of payloads the requester allows the responder to send.
3. The responder begins processing the request and emits items using `PAYLOAD`. Each payload with the `NEXT` flag consumes one unit of demand.
4. When the requester needs more data, it sends `REQUEST_N` with an additional count `n`.
5. The responder can emit up to the number of payloads granted by the new demand while respecting any remaining prior demand.
6. When data is exhausted, the responder marks completion with the `COMPLETE` flag in a `PAYLOAD` frame. The stream may also end with `ERROR` if processing fails.

In the example, initial request N is `2`, so the responder is permitted to send the first two payloads. After the requester sends `REQUEST_N(n=3)`, the responder gains permission to send three more payloads. The final payload both carries an item (`NEXT=1`) and ends the stream (`COMPLETE=1`).

## 3. Initial Request N in REQUEST_STREAM

Unlike `REQUEST_RESPONSE`, the `REQUEST_STREAM` frame includes an initial item count field. This field is commonly called `initialRequestN` or `initialN` in APIs and implementation documentation.

```text
REQUEST_STREAM frame
+----------------------+--------------------------+
| Stream ID            | Frame type / flags       |
+----------------------+--------------------------+
| Initial request N    | Payload (data/metadata)  |
+----------------------+--------------------------+
```

Initial request N is the initial demand, counted in **number of response payloads**, not bytes, TCP packets, or wait time. This value must be greater than `0` per request-stream rules. After exhausting initial demand, the requester sends `REQUEST_N` to grant more.

For example, if initial N is `5`, the responder can emit up to five payloads with `NEXT` before needing more demand. If the requester only needs three results, it can cancel the stream after the third item; the responder does not need to wait until all five items are sent.

Initial N and subsequent `REQUEST_N` frames together form the stream's cumulative demand. Each time the requester sends `REQUEST_N(n)`, it grants `n` additional payloads; this is not a new total demand value that replaces prior demand.

## 4. How Does REQUEST_N Grant Additional Demand?

`REQUEST_N` is a flow-control frame. It contains the number of additional payloads the requester allows the responder to send on the corresponding stream.

```text
REQUEST_N frame
+----------------------+--------------------------+
| Stream ID            | Frame type / flags       |
+----------------------+--------------------------+
| N (additional demand)|                          |
+----------------------+--------------------------+
```

Rules to remember:

- `n` must be a positive number. `REQUEST_N(n=0)` is not a way to signal pausing a stream.
- Each `PAYLOAD` with the `NEXT` flag consumes one unit of demand.
- Multiple `REQUEST_N` frames add to the remaining demand; they grant additional emission allowance rather than resetting a counter to an absolute value.
- `REQUEST_N` uses the stream ID of the opened request-stream. It does not create a new stream.
- Demand applies per stream. One requester can grant different demand to multiple concurrent streams.

Example with initial N equal to `2`:

| Event | Additional Demand Granted | Payloads Emitted | Remaining Demand |
|---|---:|---:|---:|
| Send `REQUEST_STREAM(initialN=2)` | 2 | 0 | 2 |
| Responder sends first payload | 0 | 1 | 1 |
| Responder sends second payload | 0 | 1 | 0 |
| Send `REQUEST_N(n=3)` | 3 | 0 | 3 |
| Responder sends two more payloads | 0 | 2 | 1 |
| Responder sends final payload and COMPLETE | 0 | 1 | 0, stream ends |

This is the application-level view of demand. An implementation may maintain internal buffers or prefetching, but on the protocol wire the responder must still adhere to the payload count allowed by the requester.

## 5. PAYLOAD, NEXT, and COMPLETE

A `PAYLOAD` frame carries data, metadata, or both. The two flags `NEXT` and `COMPLETE` determine the frame's meaning in the stream lifecycle:

| NEXT | COMPLETE | Meaning |
|---:|---:|---|
| `1` | `0` | There is a new item; the stream continues. |
| `1` | `1` | There is a new item and the stream ends immediately after it. |
| `0` | `1` | The stream completes without emitting another item. |
| `0` | `0` | No new item and not yet ended; not a normal useful data signal. |

For a stream with multiple items, mid-stream frames typically use `NEXT=1, COMPLETE=0`. The final item can use `NEXT=1, COMPLETE=1`. Another representation sends the final item with `NEXT=1, COMPLETE=0`, followed by a separate completion frame with `NEXT=0, COMPLETE=1`.

If the publisher completes without emitting any items, the responder can send a completion signal without `NEXT`. The requester then receives an empty completed `Flux`. `COMPLETE` is a flag on the `PAYLOAD` frame, not an independent frame type.

`ERROR` is a terminal signal distinct from `COMPLETE`. When a stream ends with an error, the responder sends an `ERROR` frame on that stream ID; the requester receives `onError` instead of `onComplete`.

## 6. Backpressure in Reactive Streams and RSocket

Reactive Streams describes data demand using `Subscription.request(n)`. RSocket maps that demand to the protocol's flow control mechanism:

```text
Application Subscriber
        |
        | request(n)
        v
Reactor Flux / operators
        |
        | runtime translates demand into initialN / REQUEST_N
        v
RSocket requester  ====================>  RSocket responder
                                               |
                                               | emits PAYLOAD per demand
                                               v
                                         Server-side Flux
```

On the client side, the subscriber decides how much data it is ready to process. Reactor propagates demand backward through operators. The RSocket runtime uses that demand to produce initial N or `REQUEST_N`. On the server side, demand is passed to the publisher returned from the handler so the publisher emits data accordingly.

Backpressure helps prevent a responder from pushing unbounded data to a slow requester. It is not a per-second rate guarantee; it is a limit on the number of items permitted to be emitted at a time. In addition, RSocket flow control operates per stream, whereas TCP has its own windowing and byte-level throttling at the transport layer.

Do not equate a single operator's `request(n)` with an exact single `REQUEST_N(n)` frame on the wire. Operators may request in batches or prefetch, and the runtime may coalesce or translate demand as appropriate. What must hold is that total emitted payloads with `NEXT` never exceed valid granted demand.

## 7. Implementing Request-Stream with Spring RSocket

On the server side, a handler typically returns `Flux<T>`. Spring binds this publisher to the incoming request-stream and manages the subscription over the interaction's lifecycle:

```java
@Controller
public class QuoteController {

    private final QuoteService quoteService;

    public QuoteController(QuoteService quoteService) {
        this.quoteService = quoteService;
    }

    @MessageMapping("quotes.stream")
    public Flux<Quote> stream(QuoteRequest request) {
        return quoteService.stream(request.symbol());
    }
}
```

The handler returns `Flux<Quote>` so Spring turns each item into a response payload. Do not call `subscribe()` inside the handler; the framework needs to own the subscription to coordinate demand, errors, and client cancellation.

On the client side, `RSocketRequester` creates the request-stream publisher:

```java
public Flux<Quote> streamQuotes(String symbol) {
    return requester
        .route("quotes.stream")
        .data(new QuoteRequest(symbol))
        .retrieveFlux(Quote.class);
}
```

`retrieveFlux(Quote.class)` represents a sequence of results. When a subscriber subscribes and requests data, the RSocket runtime opens the interaction and manages initial request N and subsequent demand grants. The application works with `Flux` without manually constructing `REQUEST_STREAM` or `REQUEST_N` frames.

## 8. Controlling Demand from the Subscriber

Convenience `subscribe()` overloads usually request unbounded data. When you need explicit visibility into backpressure, `BaseSubscriber` can be used to request one item at a time:

```java
BaseSubscriber<Quote> subscriber = new BaseSubscriber<>() {
    @Override
    protected void hookOnSubscribe(Subscription subscription) {
        request(1);
    }

    @Override
    protected void hookOnNext(Quote quote) {
        processQuote(quote);
        request(1);
    }

    @Override
    protected void hookOnError(Throwable error) {
        log.error("Quote stream failed", error);
    }

    @Override
    protected void hookOnComplete() {
        log.info("Quote stream completed");
    }
};

streamQuotes("ACME").subscribe(subscriber);

// When the user leaves the screen or no longer needs data:
subscriber.dispose();
```

The subscriber requests one item at startup. After finishing processing the current item, it requests one more item. Demand flows through Reactor and the RSocket runtime to throttle the responder. Calling `dispose()` cancels the subscription and allows the runtime to send `CANCEL` for the active stream.

To process in batches, the subscriber can request multiple items after each processing cycle:

```java
request(32);
```

This grants additional demand for 32 payloads. Choose the batch size based on processing time, memory, and latency acceptable to the application.

## 9. Rate Limiting, Buffering, and Hot Sources

In a reactive pipeline, operators can alter how demand is propagated upstream:

```java
Flux<Quote> quotes = quoteService.stream("ACME")
    .limitRate(64)
    .map(this::enrichQuote);
```

`limitRate(64)` adjusts how Reactor splits demand into upstream request batches. It is a useful throttling tool when processing large streams; the number `64` should not be interpreted as a guarantee that every wire frame will carry exactly `REQUEST_N(n=64)`.

Some hot sources emit independently of subscriber demand. When connecting such a source to a pipeline, choose a policy for when the receiver processes slowly:

```java
// Hold up to 100 pending items; when full, overflow according to chosen policy.
Flux<Event> buffered = hotEvents.onBackpressureBuffer(100);

// Drop new items when downstream cannot keep up.
Flux<Event> dropping = hotEvents.onBackpressureDrop();

// Keep only the latest value while downstream is busy.
Flux<Event> latest = hotEvents.onBackpressureLatest();
```

Buffer/drop/latest policies have different business semantics. Buffering requires a capacity limit and overflow handling; dropping can lose events; latest discards intermediate values. For financial data, transactions, or events that must not be lost, design dedicated persistence/replay or acknowledgment mechanisms rather than silently discarding items.

## 10. Completion, Errors, and Stream Cancellation

A request-stream can end in three main ways:

- **Normal completion:** the responder sends a `PAYLOAD` with the `COMPLETE` flag, either with a final item (`NEXT=1`) or without (`NEXT=0`). The client receives `onComplete`.
- **Error:** the responder sends `ERROR` on the corresponding stream ID. The client receives `onError`; other independent streams on the same connection can continue if this is only a stream-level error.
- **Cancellation:** the requester no longer needs data and cancels the subscription. The runtime can send a `CANCEL` frame so the responder stops emitting data or releases resources.

Example of bounding a stream on the client:

```java
Flux<Quote> firstTen = requester
    .route("quotes.stream")
    .data(new QuoteRequest("ACME"))
    .retrieveFlux(Quote.class)
    .take(10);
```

`take(10)` completes downstream after at most ten items and cancels upstream. This helps stop the stream when the caller only needs an initial slice of data. The responder should handle cancellation to stop queries, close resources, or halt background work when possible.

Do not assume cancellation always prevents side effects that have already begun. If the publisher has already written data or sent a command to another system, canceling the subscription does not automatically undo that business action.

## 11. Stream IDs and Multiple Concurrent Request-Streams

Each request-stream has its own stream ID on the connection. The endpoint initiating the stream assigns IDs from its own sequence; for a client-initiated connection, the client typically uses odd IDs and the server uses even IDs when proactively opening interactions. The `PAYLOAD`, `REQUEST_N`, `CANCEL`, or `ERROR` frames of a stream retain that same ID.

Multiple streams can run concurrently with their frames interleaved on the same connection:

```text
Client                                  Server
  |                                       |
  | REQUEST_STREAM (id=1, initialN=2) --->|
  | REQUEST_STREAM (id=3, initialN=1) --->|
  |                                       |
  |<--------- PAYLOAD (id=3) -------------|
  |<--------- PAYLOAD (id=1) -------------|
  |<--------- PAYLOAD (id=1) -------------|
  |                                       |
  | REQUEST_N (id=3, n=4) --------------->|
```

Demand for stream `1` does not grant emission permission for stream `3`. Each stream has an independent demand counter and lifecycle. Therefore, when analyzing logs, always match `REQUEST_N` to its corresponding stream ID instead of summing demand across the whole connection.

## 12. Testing Backpressure and Stream Lifecycle

At the Reactor layer, `StepVerifier` can verify item ordering and incremental subscriber requests:

```java
Flux<Integer> source = Flux.range(1, 5);

StepVerifier.create(source, 0)
    .thenRequest(2)
    .expectNext(1, 2)
    .thenRequest(3)
    .expectNext(3, 4, 5)
    .verifyComplete();
```

This example verifies that the publisher honors demand at the Reactive Streams layer. It does not by itself prove which exact `REQUEST_N` frames crossed the network; to inspect the wire protocol, run requester-responder integration tests or observe frames with appropriate logging/packet-capture tools.

The following test cases should be included:

1. Subscriber requests one item at a time and receives data in the correct order.
2. Subscriber requests in batches; publisher does not emit beyond demand.
3. Publisher completes after several items and the client receives `onComplete`.
4. Publisher emits an error and the client receives `onError` on the right stream.
5. Client cancels the subscription; server stops the publisher or releases related resources.
6. Two or more streams run concurrently; demand and cancellation on one stream do not affect others.
7. A hot source exceeds consumption capacity; buffer/drop/latest policies behave within configured limits.

## 13. Common Mistakes

| Misconception or Mistake | Consequence | Solution |
|---|---|---|
| Confusing initial request N with number of bytes to receive. | Incorrect demand granted and misread data size. | Initial N counts response payloads, not bytes. |
| Thinking `REQUEST_N(n)` sets total demand to `n`. | Underestimating or overestimating remaining allowed items. | `REQUEST_N` adds `n` units of demand. |
| Sending `REQUEST_N` with `n=0`. | Does not produce a valid data request. | Use a positive number; cancel the stream to stop receiving. |
| Thinking `REQUEST_N` opens a new stream. | Mismatched frames and stream IDs. | Use the stream ID of the initial `REQUEST_STREAM`. |
| Treating `COMPLETE` as a separate frame. | Misreading the wire sequence. | `COMPLETE` is a flag on `PAYLOAD`. |
| Assuming `Flux` automatically provides proper backpressure for all sources. | Hot sources or buffer operators may accumulate data, exhaust memory, or drop events. | Choose bounded demand, buffer, and overflow policies. |
| Calling `subscribe()` inside a handler. | The framework loses control over stream demand, errors, and cancellation. | Return `Flux` for Spring to manage. |
| Ignoring cancellation in long-lived publishers. | Background tasks, subscriptions, or resources may keep running. | Use cleanup operators and verify cancel signals. |
| Summing demand across multiple streams. | One stream could exceed its individual limit. | Track demand per stream ID. |

## 14. How to Read REQUEST_STREAM Logs

When a stream stalls, emits too few items, or emits too fast, check step by step:

1. Locate `REQUEST_STREAM` and record the stream ID, request payload, and initial N.
2. Count `PAYLOAD` frames with `NEXT=1` to track consumed demand.
3. Find `REQUEST_N` frames with the same stream ID and add the additional demand.
4. Compare total demand against the payloads emitted by the responder; check whether any frame exceeded demand.
5. Inspect terminal frames: `PAYLOAD` with `COMPLETE`, `ERROR`, or `CANCEL`.
6. If the stream is not progressing, check whether the subscriber is requesting more data or holding demand in a downstream operator.
7. If the stream's memory usage keeps growing, check prefetch, buffers, hot sources, and overflow policies.

Example condensed log:

```text
C -> S  REQUEST_STREAM  stream=1 initialN=2
S -> C  PAYLOAD         stream=1 NEXT=true COMPLETE=false
S -> C  PAYLOAD         stream=1 NEXT=true COMPLETE=false
C -> S  REQUEST_N       stream=1 n=3
S -> C  PAYLOAD         stream=1 NEXT=true COMPLETE=false
S -> C  PAYLOAD         stream=1 NEXT=true COMPLETE=false
S -> C  PAYLOAD         stream=1 NEXT=true COMPLETE=true
```

The requester granted a total of five payloads: two from initial N and three from `REQUEST_N`. The responder emitted exactly five payloads, with the last payload terminating the stream. This is a valid demand sequence.

## Conclusion

In request-stream, `REQUEST_STREAM` opens the interaction and carries initial request N; `PAYLOAD` delivers each item; `REQUEST_N` grants additional demand when the requester wants more items. Each payload with `NEXT` consumes one unit of demand, while `COMPLETE` marks stream termination. This mechanism connects Reactive Streams backpressure with RSocket flow control. When implementing with Spring, return `Flux` from handlers, let the framework manage subscriptions, choose bounded buffer policies for non-throttlable sources, and handle cancellation to release resources. Understanding demand per stream keeps real-time delivery stable as data volume and consumption speed vary.
