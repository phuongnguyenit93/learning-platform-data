# How Reactive Streams Differ from I/O Events and Channel Writability

In the **RUNTIME_NETWORK_ENGINE_NETTY** module, we build asynchronous network clients and servers with Netty, working with EventLoops, Channels, pipelines, codecs, and TCP/UDP transports. When bringing a reactive data stream into a Channel, three concepts are very easy to conflate: **I/O events**, **Channel writability state**, and **Reactive Streams demand**.

They are related, but they answer three different questions:

- I/O events tell you what just happened in the Channel's lifecycle or read/write operations.
- Writability tells you whether the Channel's local outbound buffer still has capacity to accept more data or is under pressure.
- Reactive Streams demand tells you how many elements the Subscriber has requested the Publisher to emit.

To prevent the system from accumulating unbounded queues, the application must connect these signals into a bounded backpressure mechanism. Netty does not automatically turn an I/O event into Reactive Streams demand; an adapter must actively translate between the two models.

## 1. Learning Outcomes

After this lesson, you will be able to:

1. Distinguish events emitted by Netty, Channel writability state, and demand in Reactive Streams.
2. Explain why `channelRead`, `channelReadComplete`, and `channelWritabilityChanged` are not equivalent to `onNext`, `onComplete`, or `request(n)`.
3. Design an outbound control loop that only requests more data when the Channel can accept it and the previous write has completed.
4. Design a bounded inbound adapter and properly understand the role of `AUTO_READ` and `Channel.read()`.
5. Stay on the EventLoop thread, manage `ByteBuf`, and handle errors, subscription cancellation, and Channel closing.
6. Choose among a raw Netty pipeline, a Reactive Streams adapter, and a reactive framework built on Netty.

## 2. Three Mechanisms at Three Different Layers

| Mechanism | Who Emits the Signal? | What Does the Signal Say? | Primary Unit | What Does It Not Guarantee? |
|---|---|---|---|---|
| Netty I/O events | Transport, Channel, and pipeline | A read happened, a message arrived, Channel active/inactive, error, or state change | Event, message, or read cycle | Does not indicate how much demand the Subscriber still has |
| Channel writability | Channel outbound buffer | Whether the Channel can accept more outbound data without exceeding pressure thresholds | Writable state; pressure is usually measured in pending bytes | Does not confirm the peer has read or processed the data |
| Reactive Streams demand | Subscriber via Subscription | Maximum number of additional elements the Subscriber allows the Publisher to emit | Number of elements | Does not inherently know whether Netty's outbound buffer is full or empty |

You can visualize the outbound flow as follows:

~~~mermaid
flowchart LR
    P["Publisher"] -->|"request(n) / onNext"| B["Adapter"]
    B -->|"write / flush"| O["Channel outbound buffer"]
    O --> S["Socket and transport"]
    O -->|"pending bytes"| W["Channel.isWritable"]
    W -->|"writabilityChanged"| B
    S --> R["Peer"]
~~~

The adapter is the bridge between the two models. When the Channel becomes non-writable, the adapter pauses requesting new elements from the Publisher. When the Channel becomes writable again and the previous write has been processed, the adapter resumes requesting data.

On the inbound side, the data direction is reversed: Netty receives data and emits events through the pipeline; the adapter turns that data into elements for the Subscriber. If the Subscriber has no demand yet, the adapter must stop reading or hold data in a bounded queue.

## 3. I/O Events in Netty

Netty uses an EventLoop to process I/O and Channel-related callbacks. A single EventLoop typically serves multiple Channels. With selector-based transports, the EventLoop monitors socket readiness events and dispatches them through the `ChannelPipeline`.

Common inbound callbacks:

| Callback | Meaning |
|---|---|
| `channelRegistered` / `channelUnregistered` | Channel is registered with or unregistered from an EventLoop |
| `channelActive` / `channelInactive` | Connection or Channel enters or leaves the active state |
| `channelRead` | Pipeline receives an inbound message |
| `channelReadComplete` | A current read cycle has finished |
| `userEventTriggered` | Pipeline receives a user event, such as an idle event |
| `exceptionCaught` | Pipeline receives an error |
| `channelWritabilityChanged` | The Channel's writable state changed |

These callbacks describe Channel activity. They are not the application's demand protocol.

For example, a single socket read may trigger multiple `channelRead` calls. A single `channelRead` may carry a `ByteBuf` containing multiple frames, a partial frame, or insufficient data to decode a message. A decoder may retain incomplete data and continue when new bytes arrive. Therefore:

- `channelRead` does not mean the Publisher emitted exactly one element.
- `channelReadComplete` does not mean the application's data stream has finished.
- `channelInactive` is not equivalent to `onComplete`; the connection may have been closed due to an error or cancellation.
- `channelWritabilityChanged` is a Channel state notification, not a business acknowledgement signal.

For TCP, a socket provides a byte stream. Message boundaries must be defined by the application protocol, usually via a length field, delimiter, or custom codec. Do not infer message boundaries from single-read boundaries.

## 4. Channel Writability and the Outbound Buffer

When an application calls `write` or `writeAndFlush`, messages pass through outbound handlers and enter the transport's write mechanism. If the rate at which the application produces data exceeds the rate at which the transport can send it, unwritten messages accumulate in the outbound buffer.

Netty provides two commonly used APIs:

- `Channel.isWritable()`: indicates whether the Channel is currently writable.
- `channelWritabilityChanged(...)`: callback invoked when the writable state changes.

This state is typically controlled by `WriteBufferWaterMark`, consisting of a low watermark and a high watermark. When pending outbound bytes exceed the high watermark, the Channel transitions to non-writable. When pending bytes drop below the low watermark, the Channel can return to writable. Two thresholds provide hysteresis, preventing continuous toggling around a single threshold.

Example configuration for child Channels of a `ServerBootstrap`:

~~~java
ServerBootstrap server = new ServerBootstrap()
    .childOption(
        ChannelOption.WRITE_BUFFER_WATER_MARK,
        new WriteBufferWaterMark(64 * 1024, 128 * 1024)
    );
~~~

The values above are illustrative only. Choose thresholds based on message sizes, concurrent connection count, memory budget, and actual processing speed. A client `Bootstrap` can configure the corresponding option on the client Channel.

Important points:

1. `isWritable()` is a local pressure signal. It is not a prohibition against writing. An application can still call `write` when a Channel is non-writable; doing so may cause the queue to keep growing.
2. `channelWritabilityChanged` only fires on state transitions. It is not called for every byte or every message.
3. A writable Channel does not mean the peer is ready for business processing. It only reflects the state of the local outbound buffer according to the Channel's writability policy.
4. A non-writable Channel does not mean the connection is broken. It is usually a temporary situation when the receiver or network path is slow.
5. `WriteBufferWaterMark` is a throttling threshold, not an absolute hard cap on total application memory. A large message being written can still push pending bytes above the threshold.

Checking the current state before requesting more data helps, but checking only once at the start is not enough. The application must also react when the Channel becomes writable again.

## 5. Reactive Streams Demand

Reactive Streams is an asynchronous stream coordination protocol between a Publisher and a Subscriber. The core interfaces are:

- `Publisher` emits data to a `Subscriber`.
- `Subscriber` receives `onSubscribe`, `onNext`, `onError`, and `onComplete`.
- `Subscription` lets the `Subscriber` call `request(n)` to request more elements or `cancel()` to cancel.
- `Processor` is both a `Subscriber` and a `Publisher`.

When a Subscriber calls `request(n)`, it grants additional demand to the Publisher. The Publisher must not emit more `onNext` signals than the remaining total demand. Multiple `request` calls accumulate. `request(n)` requests at most `n` elements; it does not require the Publisher to emit immediately.

Terminal signals have distinct meanings:

- `onComplete` signals that the Publisher finished normally.
- `onError` signals that the stream terminated with an error.
- `cancel` asks the Publisher to stop emitting more data; stopping may take time to propagate through adapter layers.

Reactive Streams demand is usually counted in **number of elements**. Channel writability is affected by **pending bytes**. If an element can range from a few bytes to tens of megabytes, `request(1)` only bounds the number of in-flight elements; it is insufficient to bound memory. Adapters need per-element size limits and byte budgets as well.

Libraries such as Project Reactor and RxJava provide APIs built on Reactive Streams. When using RxJava, choose a backpressure-aware type such as `Flowable` for streams needing demand; `Observable` does not share the same backpressure protocol.

## 6. Why Cannot the Three Signals Replace Each Other?

Consider a Publisher generating records in real time and sending each record over a Netty TCP Channel. The peer starts reading slowly.

1. The Publisher keeps emitting data if the Subscriber requested too many elements or requested unbounded demand.
2. Netty accepts the write calls and places data into the outbound buffer.
3. The transport sends slower than the application produces data, causing pending bytes to climb.
4. Upon exceeding the high watermark, the Channel turns non-writable and emits `channelWritabilityChanged`.
5. If the adapter does not translate this signal into stopping `request(n)`, the Publisher keeps emitting.
6. Elements keep piling up in the adapter or outbound buffer, driving up latency and memory usage.

Here Netty reported pressure, but Reactive Streams does not know about it automatically. Conversely, the Subscriber may have demand equal to 0 while the Channel is still writable. The two states are independent.

A correct adapter must coordinate both conditions: only request additional elements when the Subscriber still needs data, the Channel is writable, and the adapter has no pending elements or writes exceeding the chosen limits.

## 7. Outbound Throttling: Connecting Demand to Writability

A controllable strategy is to request only one element at a time:

1. Wait for the Channel to become active and the Publisher to deliver `onSubscribe`.
2. If the Channel is writable, no request is outstanding, and no write is in flight, call `request(1)`.
3. Upon receiving `onNext`, move the callback onto the EventLoop, encode the element, and write to the Channel.
4. When the write's `ChannelFuture` succeeds, recheck writability before requesting the next `request(1)`.
5. If the Channel becomes non-writable, stop requesting new elements.
6. When `channelWritabilityChanged` signals the Channel is writable again, resume the control loop.
7. On write error or Channel close, cancel the Subscription and release owned resources.

State diagram:

~~~mermaid
stateDiagram-v2
    [*] --> Waiting
    Waiting --> Requested: writable and request(1)
    Requested --> Writing: receive onNext
    Writing --> Waiting: write succeeded, Channel writable
    Writing --> Paused: write done, Channel non-writable
    Paused --> Waiting: Channel writable again
    Requested --> Stopped: error or Channel closed
    Writing --> Stopped: write error or Channel closed
    Waiting --> Stopped: onError / onComplete / cancel
    Paused --> Stopped: onError / onComplete / cancel
~~~

The following example demonstrates a writer for `String` items. Each instance is tied to a separate Channel. To keep state consistent, all adapter state mutations are dispatched onto the Channel's EventLoop.

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;
import io.netty.util.CharsetUtil;
import org.reactivestreams.Subscriber;
import org.reactivestreams.Subscription;

final class DemandDrivenWriter
        extends ChannelInboundHandlerAdapter
        implements Subscriber<String> {

    private ChannelHandlerContext ctx;
    private Subscription upstream;
    private boolean requestOutstanding;
    private boolean writeInFlight;
    private boolean terminated;

    @Override
    public void handlerAdded(ChannelHandlerContext ctx) {
        this.ctx = ctx;
    }

    @Override
    public void channelActive(ChannelHandlerContext ctx) throws Exception {
        requestIfReady();
        ctx.fireChannelActive();
    }

    @Override
    public void onSubscribe(Subscription subscription) {
        dispatch(() -> {
            if (terminated || upstream != null) {
                subscription.cancel();
                return;
            }
            upstream = subscription;
            requestIfReady();
        });
    }

    @Override
    public void onNext(String value) {
        dispatch(() -> {
            if (terminated) {
                return;
            }
            if (!requestOutstanding || writeInFlight) {
                fail(new IllegalStateException("Publisher emitted beyond demand"));
                return;
            }

            requestOutstanding = false;
            writeInFlight = true;

            ByteBuf encoded =
                Unpooled.copiedBuffer(value, CharsetUtil.UTF_8);

            ctx.writeAndFlush(encoded).addListener(future -> {
                writeInFlight = false;

                if (!future.isSuccess()) {
                    fail(future.cause());
                    return;
                }

                requestIfReady();
            });
        });
    }

    @Override
    public void onError(Throwable error) {
        dispatch(() -> fail(error));
    }

    @Override
    public void onComplete() {
        dispatch(() -> terminated = true);
    }

    @Override
    public void channelWritabilityChanged(ChannelHandlerContext ctx)
            throws Exception {
        requestIfReady();
        ctx.fireChannelWritabilityChanged();
    }

    @Override
    public void channelInactive(ChannelHandlerContext ctx) throws Exception {
        terminated = true;
        if (upstream != null) {
            upstream.cancel();
        }
        ctx.fireChannelInactive();
    }

    private void requestIfReady() {
        if (!terminated
                && upstream != null
                && !requestOutstanding
                && !writeInFlight
                && ctx.channel().isActive()
                && ctx.channel().isWritable()) {

            requestOutstanding = true;
            upstream.request(1);
        }
    }

    private void dispatch(Runnable task) {
        ChannelHandlerContext current = ctx;
        if (current == null) {
            throw new IllegalStateException(
                "Add the handler to the pipeline before subscribing"
            );
        }
        current.executor().execute(task);
    }

    private void fail(Throwable cause) {
        if (terminated) {
            return;
        }
        terminated = true;
        if (upstream != null) {
            upstream.cancel();
        }
        ctx.fireExceptionCaught(cause);
    }
}
~~~

Ordering of usage:

~~~java
DemandDrivenWriter writer = new DemandDrivenWriter();

channel.eventLoop().execute(() -> {
    channel.pipeline().addLast(writer);
    publisher.subscribe(writer);
});
~~~

The initialization snippet assumes the Channel is already registered with an EventLoop. Execute both steps on the EventLoop so `handlerAdded` sets `ChannelHandlerContext` before the Publisher calls `onSubscribe`. Do not share this stateful instance across multiple Channels.

The example focuses on the demand and writability loop; in production, you must add caller completion notification policy, timeouts, element size limits, handling handler removal from the pipeline, and the application's Channel closing rules. `onComplete` in the example marks the source as finished and does not automatically close the Channel because the Channel might still serve the other communication direction.

`requestOutstanding` prevents the adapter from issuing extra requests while the Publisher has not yet returned the requested element. `writeInFlight` keeps at most one write pending. When the Channel is not writable, `requestIfReady` does not request more elements. An `onNext` already requested prior to transitioning to non-writable can still arrive; the adapter receives at most that element and then pauses. That is why single-element size must also be bounded.

`ChannelFuture` reports the outcome of Netty's local write operation. A successful future does not prove the peer application read, validated, or committed the data. If business acknowledgement is required, the application protocol must have a separate response or acknowledgement.

## 8. Inbound Throttling: Demand and Socket Reads

On the inbound side, the Subscriber may only want to receive more data after finishing processing the previous element. By default, Netty reads automatically per `AUTO_READ`. When manual read pacing is required, the application can disable auto-read and call `read` according to demand:

~~~java
channel.config().setAutoRead(false);

// Call on the EventLoop when the adapter has demand to read more.
ctx.read();
~~~

However, one `Channel.read()` call does not correspond to one Reactive Streams element. A single read cycle can produce multiple `channelRead` calls; a decoder can also split one `ByteBuf` into multiple frames. An inbound adapter must manage demand and its own queue.

A common organization:

1. When the Subscriber calls `request(n)`, increment the demand counter per Reactive Streams rules.
2. If demand remains and no read operation is currently pending, issue a read request.
3. When `channelRead` receives decoded messages, emit at most as many elements as remaining demand allows.
4. If one read cycle produces more messages than demand, keep the excess in a bounded queue or design the decoder/adapter to pause decoding at the right boundary.
5. When the Subscriber finishes processing and signals more demand, resume reading.
6. When the Channel becomes inactive or the Subscription is canceled, stop reading and release all messages owned by the adapter.

Pseudo-code for a read coordinator:

~~~java
// Pseudo-code: variables are mutated on the EventLoop.
long demand;
boolean readRequested;

void requestMore(long n) {
    demand = addCap(demand, n);
    requestReadIfNeeded();
}

void requestReadIfNeeded() {
    if (demand > 0 && !readRequested && channel.isActive()) {
        readRequested = true;
        ctx.read();
    }
}

void onDecodedMessage(Object message) {
    if (demand > 0) {
        demand--;
        emitToSubscriber(message);
    } else {
        enqueueWithinByteAndItemLimits(message);
    }
}

void onReadCycleComplete() {
    readRequested = false;
    requestReadIfNeeded();
}
~~~

This is a control model, not a complete adapter. Queueing, error handling, cancellation, demand overflow, and message release must be added. Specifically, never build an unbounded queue to hold messages read beyond demand.

With TCP, if the application stops reading long enough, the OS receive buffer can fill up and the TCP window can slow the sending peer. This is a transport-layer reaction, not Reactive Streams demand. With UDP, there is no end-to-end flow control equivalent to TCP; if the application cannot keep up with reading, datagrams can be dropped at the socket or network layer. A UDP adapter needs appropriate pacing, queue bounds, and drop/reject policies.

## 9. Bounding by Bytes, Not Just Element Count

`request(1)` is a simple way to limit in-flight element count, but it does not necessarily bound memory. For example:

- Element A is 200 bytes.
- Element B is 8 MB.
- Both consume one unit of demand.

If element sizes vary, the adapter needs one or more additional safeguards:

- Limit the maximum size of a message/frame before allocating large buffers.
- Track pending bytes in the adapter's queue.
- Only grant demand when byte budget remains.
- Use batches bounded by total bytes rather than only item count.
- Reject, pause, or drop data under a clear policy when limits are exceeded.
- Isolate queues per connection so one slow peer cannot exhaust memory for other peers.

`WriteBufferWaterMark` only controls the Channel's outbound buffer. It does not automatically bound queues inside the Publisher, adapter queues, executors, or buffers managed by codecs/TLS. To achieve end-to-end memory bounds, budgets across all layers must be accounted for together.

## 10. EventLoop and Publisher Threads

Netty requires Channel operations and pipeline state updates to follow the EventLoop threading model. Meanwhile, a Reactive Streams Publisher may invoke `onNext` on a scheduler thread, another client's I/O thread, or the producer's own thread.

Therefore, the adapter must marshal Channel-state-mutating operations onto the right EventLoop. For example, the code in this lesson uses `ctx.executor().execute(...)` to serialize callbacks before updating `requestOutstanding`, `writeInFlight`, or calling `writeAndFlush`.

Do not:

- Block the EventLoop with synchronous I/O, sleep, or waiting on a Future via `sync()`/`await()`.
- Run heavy CPU calculations inside `channelRead` or `channelWritabilityChanged`.
- Hold long locks inside I/O callbacks.
- Assume `onNext` is always invoked on the Channel's EventLoop.
- Create an unbounded executor to offload callbacks; that executor merely shifts the bottleneck into another queue.

If blocking I/O or heavy CPU work is needed, use a dedicated executor with bounded concurrency and queue capacity. After finishing processing, dispatch results back to the EventLoop to write to the Channel. Always preserve message order if the protocol requires ordering.

## 11. Adapter Placement in the ChannelPipeline

The pipeline has different traversal directions for inbound and outbound:

- Inbound flows from the head of the pipeline toward the tail.
- Outbound flows backward from the handler calling write toward the head of the pipeline.

This directly impacts the adapter. If the adapter calls `ctx.writeAndFlush()`, the message passes through outbound handlers positioned before the adapter in the pipeline. If you want the message encoded or TLS-encrypted, place the adapter where outbound events flow through the required encoders and `SslHandler`.

A typical pipeline looks like:

~~~text
HEAD
  -> SslHandler
  -> FrameDecoder
  -> MessageDecoder
  -> MessageEncoder
  -> BusinessHandler / ReactiveAdapter
TAIL
~~~

This is just an illustrative diagram. For outbound, the actual traversal runs backward from the point calling write. Verify the direction of each handler rather than inferring from inbound order. When an adapter builds an already-encoded `ByteBuf`, the corresponding `MessageEncoder` is unnecessary for that message; however, TLS must still sit on the outbound path.

## 12. `ByteBuf` and Data Ownership

Netty uses reference counting to manage many `ByteBuf` instances. Reactive Streams does not specify `ByteBuf` ownership or release timing. When connecting the two systems, the application must explicitly define who owns every buffer.

In the outbound example, the adapter receives an immutable `String` and creates a new `ByteBuf` via `Unpooled.copiedBuffer`. When calling `ctx.writeAndFlush(encoded)`, message ownership passes to Netty's outbound pipeline. Do not release it again after transferring ownership.

If a Publisher directly emits `ByteBuf`, a clear contract is required:

- If the Publisher transfers ownership to the Subscriber, the Subscriber must forward or release it exactly once.
- If the Subscriber must keep the `ByteBuf` after the `onNext` callback finishes, it must retain it following reference-counting rules.
- If the `onNext` callback merely schedules a task onto the EventLoop and returns, the buffer must remain valid while the task is queued. It may need to be retained before returning and released if the task cannot hand the buffer into the pipeline.
- After a write succeeds along Netty's ownership path, do not release it manually a second time.
- On cancellation, error, Channel close, or queue eviction, release every `ByteBuf` still owned by the adapter.

An ownership mistake can cause a leak or use-after-release. Use `ResourceLeakDetector` in test environments and verify `refCnt` across success, failure, and cancellation branches.

## 13. What Do TLS, TCP, and UDP Change?

**TCP:** TCP provides an ordered byte stream and transport-level flow control. Channel writability remains Netty's local outbound pressure signal. When a peer reads slowly, backpressure can propagate backward through the socket send buffer into the outbound buffer, though `isWritable` is not a direct notification of the peer application's state.

**UDP:** Each write typically corresponds to one datagram. UDP has no end-to-end throttling or delivery guarantees like TCP. `isWritable` remains useful for monitoring local write capacity, but it cannot prevent the peer or network from dropping datagrams. Datagram size limits, send-rate pacing, and drop policies are needed.

**TLS:** `SslHandler` may generate additional records and maintain internal buffers during encryption/decryption. Channel writability still reflects local write status across the pipeline and transport; it is not confirmation that TLS records were processed by the peer. Bound plaintext, ciphertext, and application queues, and test handshakes, `close_notify`, and TLS errors.

**HTTP/2 or multiplexed protocols:** Flow control can exist at multiple levels such as connection and stream. Do not use a single Channel writable flag as a substitute for per-stream windows. Adapters must coordinate signals at the proper protocol level.

## 14. Which Integration Approach to Choose?

| Integration Approach | When Appropriate | Backpressure Responsibility |
|---|---|---|
| Plain Netty handlers | Simple protocols needing direct pipeline and transport control | Application coordinates `AUTO_READ`, `Channel.read()`, `isWritable`, and queues manually |
| Reactive Streams adapter at pipeline boundary | Application already has Publishers/Subscribers but needs direct Netty Channel access | Adapter translates demand to read/write cadence and enforces item/byte limits |
| Reactor Netty | Application wants `Mono`/`Flux` APIs and a built-in reactive model with Netty | Framework orchestrates most interaction; application still must bound buffers, concurrency, and handle cancellation |
| Hybrid model | Custom Netty codecs/TLS needed while business logic uses a reactive pipeline | Keep pipeline at transport layer, switch to reactive at the decoded-message boundary |

Choose plain Netty handlers when event-driven flow is clear enough and an end-to-end reactive abstraction is not needed. Choose an adapter when business data is already modeled as a Publisher and you want to preserve demand/cancel semantics. Choose Reactor Netty when the reactive API is the application's primary model and the transport is supported by the framework.

Whichever approach you choose, you must still be able to answer: where do queues live, are bounds by item or byte, when do reads/writes pause, when do they resume, who owns `ByteBuf`, and what happens when the Channel closes.

## 15. Testing with `EmbeddedChannel`

`EmbeddedChannel` lets you test handlers and pipelines without opening real sockets. It is well-suited for verifying demand coordination logic and handler state.

Cases to test:

1. When the Channel is active and writable, the adapter requests the first element.
2. When a request is already outstanding, the adapter does not issue another request.
3. After `onNext`, the adapter writes the properly encoded data.
4. When the write future succeeds and the Channel is writable, the adapter requests the next element.
5. When the Channel is non-writable, the adapter stops requesting new data.
6. When the Channel becomes writable again, the adapter resumes demand.
7. When a write fails, the adapter cancels upstream and propagates the error.
8. When the Channel becomes inactive, the adapter cancels upstream and stops requesting.
9. When the Publisher violates demand, the adapter handles the error per policy.
10. When a `ByteBuf` is discarded due to cancel or error, its `refCnt` is properly released.

A low `WriteBufferWaterMark` can be configured in tests to easily trigger writable state transitions. Control write/flush timing and run pending tasks appropriately for `EmbeddedChannel`. Always call `finishAndReleaseAll()` in teardown to release any messages still inside the channel.

`EmbeddedChannel` does not fully simulate socket send buffers, TCP windows, OS schedulers, network latency, or real TLS handshakes. Add integration tests over loopback TCP/UDP and TLS when transport behavior must be verified. For load tests, observe pending byte counts and memory usage, not only `channelWritabilityChanged` transition counts.

## 16. Observing Backpressure in Operations

To identify which layer is bottlenecked, measure the following metrics:

- Count of currently writable and non-writable Channels.
- Continuous duration a Channel remains non-writable.
- Number of writable/unwritable transitions per Channel.
- Pending outbound bytes and maximum message size.
- Pending item count and byte count inside the adapter.
- Current demand or outstanding request count.
- Time from `onNext` to `ChannelFuture` completion.
- Write failures, cancellations, timeouts, and Channel close counts.
- Inbound messages buffered, rejected, or dropped due to budget exhaustion.

Do not simply log every state transition on every Channel under heavy load. Use cardinality-controlled metrics, sampled logs, and attach correlation IDs when investigating a specific connection.

If Channels are frequently non-writable, check peer read speed, bandwidth, message size, flush frequency, and outbound processing cost. If Channels are writable while adapter queues still grow, the bottleneck lies upstream of the Channel or the adapter is not translating demand properly.

## 17. Common Design Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Calling `request(Long.MAX_VALUE)` and only checking `isWritable` at stream start | Publisher can emit rapidly and fill queues before Channel reports pressure | Request in small batches or one element at a time; stop requesting when non-writable |
| Assuming `isWritable=false` automatically blocks writes | Outbound buffer can still grow | Actively pause upstream and bound queues |
| Treating `channelWritabilityChanged` as peer ACK | Application confirms data prematurely | Use protocol-level response/ACK when confirmation is required |
| Treating one `Channel.read()` as one message | Fails when a read cycle yields multiple messages or a partial frame | Rely on decoders and demand counters, not read counts |
| Bounding only item count | A single huge item can still consume excessive memory | Bound both individual item size and total bytes |
| Calling `writeAndFlush` from arbitrary threads and mutating state unsynchronized | Race conditions, ordering errors, or EventLoop threading violations | Marshal state updates and Channel operations onto the EventLoop |
| Blocking the EventLoop waiting for write completion | Other Channels on the EventLoop are delayed | Use `ChannelFuture` listeners |
| Forgetting to cancel when Channel closes | Publisher keeps producing data for a dead connection | Cancel Subscription in `channelInactive` and error branches |
| Not defining `ByteBuf` ownership | Memory leaks or double releases | Document retain/transfer/release contracts for every branch |

## 18. Adapter Design Checklist

Before implementing, define:

1. **Element boundary:** Is a reactive element a frame, command, record, or `ByteBuf`? Which decoder produces that boundary?
2. **Data direction:** Does the adapter consume a `Publisher` for outbound writes or turn inbound messages into a `Publisher`?
3. **Budgets:** What are the limits on items, bytes, in-flight writes, and total queue size per Channel?
4. **Pause signals:** Outbound uses `isWritable`; inbound uses demand and `AUTO_READ`/`Channel.read()` policy.
5. **Resume signals:** Outbound resumes when the Channel is writable and the prior write completed; inbound resumes when demand exists and queue space is available.
6. **Threading:** Which state may only be mutated on the EventLoop? How are Publisher callbacks marshaled onto the EventLoop?
7. **Ownership:** Who retains, releases, and transfers `ByteBuf` ownership?
8. **Termination:** How are `onComplete`, `onError`, `cancel`, and `channelInactive` mapped to one another?
9. **Acknowledgement:** Does the application need local write completion or peer ACK?
10. **Testing:** Are there tests for writable/unwritable transitions, demand, cancellation, errors, and buffer release?

Write these limits as adapter invariants. For example: each Channel has at most one outstanding request, at most one in-flight write, and at most 256 KiB of data in the application queue. Numbers should be tuned using realistic load, but invariants must be testable.

## 19. Self-Assessment Exercises

**Exercise 1.** A Publisher already received `request(100)`, but the Channel just transitioned to non-writable. Can the adapter prevent those 100 elements from being emitted immediately?

Hint: `request` already granted demand to the Publisher. The new writability signal does not automatically revoke granted demand. Reduce batch size, bound queues, and design stopping points for subsequent requests.

**Exercise 2.** `channelReadComplete` is invoked. Can `onComplete` be called for the inbound Publisher?

No. `channelReadComplete` only ends one read cycle. The Publisher only completes when the data source or adapter policy determines the stream has ended normally.

**Exercise 3.** `Channel.isWritable()` returns `true`. Can you conclude the peer finished processing the previous message?

No. This is the local outbound buffer state. To know the peer processed it, protocol-level ACK or response is required.

**Exercise 4.** A Publisher emits a `ByteBuf` and the adapter dispatches a task to the EventLoop. Why must retain/release be considered?

Because the `onNext` callback can return before the task runs. If the emitter releases the buffer after the callback, the task will hold an invalid reference. The adapter must have an ownership contract and retain references properly.

**Exercise 5.** One `ctx.read()` produces five frames, while downstream only has demand for two remaining. What must the adapter do?

Emit only two frames according to demand; the remainder must be held in a bounded queue or excessive decoding/reading avoided through proper design. Never emit beyond demand or allow the queue to grow unboundedly.

## 20. Conclusion

I/O events, Channel writability, and Reactive Streams demand are three independent mechanisms. `EventLoop` and `ChannelPipeline` describe how Netty processes I/O; `isWritable` and `channelWritabilityChanged` describe local outbound buffer pressure; `request(n)` and `Subscription` describe how much data the Subscriber allows the Publisher to emit.

A proper integration must translate signals between layers via an adapter with clear state, execute on the correct EventLoop, bound both item count and byte count, manage `ByteBuf` accurately, and fully handle errors, cancellation, and Channel closure. Only then does backpressure flow end-to-end from the application layer to the transport instead of stopping at a writable flag or an unbounded queue.
