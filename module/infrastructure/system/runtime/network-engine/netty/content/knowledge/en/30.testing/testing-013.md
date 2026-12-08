# Testing Concurrency and Preserving Order When Offloading

In Netty, each channel is registered to an `EventLoop`. Pipeline callbacks normally run sequentially on that `EventLoop`, allowing a regular handler to update state in event-arrival order without locks. When offloading work to another executor to avoid stalling I/O, the execution model changes: tasks can run concurrently and finish in a different order than data arrived.

This lesson focuses on identifying the right serialization scope, testing concurrency across channels, and ensuring responses for the same channel still emit in request order.

After this lesson, you will be able to:

- Distinguish the `EventLoop`, an executor bound to a handler, and an application-managed worker pool.
- Identify which pieces of state may be accessed from multiple threads.
- Write tests proving callbacks for the same handler context preserve order.
- Induce out-of-order completion to test result reordering buffers.
- Test concurrency using latches or barriers with timeouts instead of arbitrary sleeps.

## 1. Understanding the execution threads

An `EventLoop` handles I/O and tasks for the channels registered to it. One `EventLoop` can serve multiple channels, yet callbacks running on that `EventLoop` execute sequentially. With a standard pipeline configuration, channel handlers also execute on the `EventLoop`.

Netty lets you bind an `EventExecutorGroup` to a handler:

```java
DefaultEventExecutorGroup businessGroup =
        new DefaultEventExecutorGroup(4);

channel.pipeline().addLast(
        businessGroup,
        "business",
        new BusinessHandler()
);
```

Netty then assigns an `EventExecutor` from the group to that `ChannelHandlerContext`. With `DefaultEventExecutorGroup`, the selected executor is ordered: callbacks dispatched to the same context execute sequentially on that executor. Multiple contexts—such as contexts belonging to different channels—can be assigned to different executors and run concurrently.

The key distinction is that this guarantee applies only to invoking the context's callbacks. If the callback itself submits multiple tasks to another worker pool, those tasks can complete in any order. For instance, request 0 might take 80 ms while request 1 takes only 5 ms; response 1 becomes ready before response 0.

```mermaid
sequenceDiagram
    participant IO as Channel EventLoop
    participant H as Handler
    participant W1 as Worker 1
    participant W2 as Worker 2
    participant O as Outbound pipeline

    IO->>H: Receive request #0
    H->>W1: Submit processing #0
    IO->>H: Receive request #1
    H->>W2: Submit processing #1
    W2-->>H: #1 finishes first
    W1-->>H: #0 finishes second
    Note over H,O: If written immediately on completion, response order can be #1 then #0
```

Before writing tests, clarify which guarantee you are verifying:

| Scope | Expected behavior |
|---|---|
| Multiple callbacks dispatched to one `ChannelHandlerContext` with an ordered executor | Callbacks run sequentially in submission order |
| Two channels whose contexts are assigned to different executors | Can run concurrently |
| One handler submitting multiple tasks to a worker pool | Tasks can finish concurrently and out of order |
| Multiple workers writing directly to one channel | Write order depends on when workers invoke `write` |
| Results marshaled back to `EventLoop` and emitted via sequence buffer | Can preserve input ordering |

## 2. Common concurrency mistakes

**Mutable state accessed from multiple threads.** A counter, `ArrayList`, or `HashMap` in a handler is safe when accessed exclusively on one `EventLoop`. Once reads or writes move to a worker pool, that assumption breaks. Use `AtomicLong` for standalone counters, concurrent data structures when genuine sharing is required, or better yet, confine per-channel state to a single executor.

**Responses completing out of order.** Submitting requests in order does not mean Futures complete in order. If each worker calls `ctx.writeAndFlush` as soon as it finishes, responses can swap positions. When the protocol requires responses in request order, assign a sequence number upon arrival and emit contiguous results starting from the next expected sequence.

**Calling channel operations from arbitrary workers.** Some Netty operations can be invoked from external threads because Netty marshals work back to the `EventLoop`, yet multiple workers calling `write` directly still fails to guarantee business ordering. Marshal results back to `channel.eventLoop()` to update state and write from a single execution thread.

**Holding `ByteBuf` after a callback ends.** `ByteBuf` uses reference counting. If a handler passes a `ByteBuf` to a worker after the callback returns, the buffer may already have been released. A safe approach is decoding into an immutable DTO and passing the DTO to the worker. If you must pass a `ByteBuf`, call `retain()` before handoff and `release()` in `finally` inside the worker. With `SimpleChannelInboundHandler`, pay close attention to auto-release after `channelRead0`.

**Unbounded work queues.** Offloading merely shifts the bottleneck from the `EventLoop` to the worker pool if traffic arrives faster than workers process it. Growing queues raise latency and memory usage. Use bounded pools, cap per-channel in-flight tasks, and apply backpressure. Avoid `CallerRunsPolicy` on pools invoked from an `EventLoop`: when the queue fills, the `EventLoop` itself ends up running heavy work.

## 3. Choosing the right offload pattern

### 3.1. Offloading an entire handler via EventExecutorGroup

This fits when handler callbacks must run off the I/O `EventLoop`, yet still execute sequentially per context. For instance, a handler calling a synchronous service with noticeable latency:

```java
final class BusinessHandler extends ChannelInboundHandlerAdapter {
    private final BusinessService service;

    BusinessHandler(BusinessService service) {
        this.service = service;
    }

    @Override
    public void channelRead(ChannelHandlerContext ctx, Object message) {
        Request request = (Request) message;
        Response response = service.handle(request);
        ctx.writeAndFlush(response);
    }
}
```

Register the handler via `pipeline.addLast(businessGroup, ...)` so its callbacks execute on the assigned executor. Callbacks on the same context are serialized, simplifying per-context state management. However, a slow callback still occupies that executor thread. If multiple requests on the same channel must execute in parallel, design a worker pool and a result-reordering mechanism explicitly.

Never share a mutable stateful handler across multiple channels without thread-safe design. `@Sharable` only allows reusing an instance; it does not magically make fields thread-safe. If a handler is shared, every shared field must have explicit concurrency safety.

### 3.2. Offloading individual tasks and marshaling results back to EventLoop

When multiple requests on the same channel must run in parallel, keep the handler on the `EventLoop`, assign sequence numbers on arrival, submit computation to a worker pool, and marshal results back to the `EventLoop`. The `EventLoop` remains the sole place updating the reordering buffer and emitting responses.

The example below uses Java records for immutable data. Assuming the handler is added normally without an `EventExecutorGroup`, both `channelRead` and ordered flushing run on the channel's `EventLoop`.

```java
record Request(String value) {}
record Response(long sequence, String value) {}
record Completion(Response response, Exception error) {}

final class OrderedOffloadHandler extends ChannelInboundHandlerAdapter {
    private final Executor workers;

    // These fields are accessed exclusively on the channel EventLoop.
    private long nextSubmitted;
    private long nextToWrite;
    private final Map<Long, Completion> completed = new HashMap<>();

    OrderedOffloadHandler(Executor workers) {
        this.workers = workers;
    }

    @Override
    public void channelRead(ChannelHandlerContext ctx, Object message) {
        if (!(message instanceof Request request)) {
            ctx.fireChannelRead(message);
            return;
        }

        long sequence = nextSubmitted++;

        try {
            workers.execute(() -> {
                Completion completion;
                try {
                    String value = process(request);
                    completion = new Completion(
                            new Response(sequence, value), null);
                } catch (Exception error) {
                    completion = new Completion(null, error);
                }

                Completion result = completion;
                ctx.channel().eventLoop().execute(() -> {
                    if (!ctx.channel().isActive()) {
                        return;
                    }
                    completed.put(sequence, result);
                    flushInOrder(ctx);
                });
            });
        } catch (RejectedExecutionException rejected) {
            // Avoid leaving a gap in sequence numbers when the pool rejects work.
            completed.put(sequence, new Completion(null, rejected));
            flushInOrder(ctx);
        }
    }

    private void flushInOrder(ChannelHandlerContext ctx) {
        for (;;) {
            Completion completion = completed.remove(nextToWrite);
            if (completion == null) {
                break;
            }

            if (completion.error() != null) {
                ctx.fireExceptionCaught(completion.error());
            } else {
                ctx.write(completion.response());
            }
            nextToWrite++;
        }
        ctx.flush();
    }

    private String process(Request request) throws Exception {
        // Perform CPU-bound work; never touch channel state here.
        return request.value().trim();
    }
}
```

In this example, workers only compute and create a `Completion`. Workers never touch the `HashMap`, increment `nextToWrite`, or write responses directly. All results return to `channel.eventLoop()`, which inserts them into the map and flushes contiguous sequences. If sequence 1 finishes before sequence 0, result 1 waits until result 0 arrives.

Failure cases must also be handled. If a task is rejected or throws without producing a `Completion` for its sequence, the buffer will wait forever on the missing sequence and stall every later response. The example turns errors into a `Completion` and forwards exceptions in order. Real applications must specify which errors emit error responses, which close the channel, and how to handle an already-stopped `EventLoop`.

The buffer can grow unboundedly if an early request hangs while later requests keep completing. Cap in-flight requests and queue depth. Upon reaching a high threshold, pause reads with `ChannelConfig.setAutoRead(false)`; once in-flight count drops below a low threshold, re-enable reads. Ensure pausing and resuming are coordinated on the `EventLoop`. Another option is serializing work per channel, which is simpler at the cost of lower per-channel parallelism.

## 4. Testing with EmbeddedChannel

`EmbeddedChannel` is helpful for testing pipelines without opening real sockets. It verifies callback ordering, message forwarding, and handler logic. When using executors outside `EmbeddedEventLoop`, synchronize using `CountDownLatch`, `Future`, or equivalent primitives. `runPendingTasks()` only runs tasks queued on the embedded event loop; it does not wait for workers in a `DefaultEventExecutorGroup` or `ExecutorService`.

### 4.1. Proving one handler context preserves order

The following test sends three consecutive messages to an offloaded handler. Even though the group has multiple threads, the handler context is pinned to one executor; callbacks for that context must run sequentially.

```java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;
import io.netty.util.ReferenceCountUtil;
import io.netty.util.concurrent.DefaultEventExecutorGroup;
import io.netty.channel.embedded.EmbeddedChannel;
import org.junit.jupiter.api.Test;

import java.util.List;
import java.util.concurrent.CopyOnWriteArrayList;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

class OffloadOrderingTest {
    @Test
    void callbacksOfOneHandlerContextKeepArrivalOrder() throws Exception {
        DefaultEventExecutorGroup group =
                new DefaultEventExecutorGroup(2);
        EmbeddedChannel channel = new EmbeddedChannel();

        List<Integer> observed = new CopyOnWriteArrayList<>();
        CountDownLatch completed = new CountDownLatch(3);

        channel.pipeline().addLast(group, new ChannelInboundHandlerAdapter() {
            @Override
            public void channelRead(ChannelHandlerContext ctx, Object message) {
                try {
                    observed.add((Integer) message);
                } finally {
                    ReferenceCountUtil.release(message);
                    completed.countDown();
                }
            }
        });

        try {
            channel.writeInbound(10, 20, 30);

            assertTrue(completed.await(3, TimeUnit.SECONDS),
                    "Handler did not process all messages within timeout");
            assertEquals(List.of(10, 20, 30), observed);
        } finally {
            channel.finishAndReleaseAll();
            group.shutdownGracefully().syncUninterruptibly();
        }
    }
}
```

The test asserts exact order rather than just message count. To additionally confirm the handler ran off the I/O `EventLoop`, record `ctx.executor().inEventLoop()` and `ctx.channel().eventLoop().inEventLoop()` inside the callback; avoid relying on thread names, which can vary across runtime environments.

### 4.2. Proving two channels can run concurrently

The next test installs two handler instances onto two `EmbeddedChannel` instances sharing a two-executor group. Each callback signals entry and blocks on a latch. The test releases the latch only after both callbacks have entered concurrently; this proves genuine overlap rather than inferring concurrency from short wall-clock duration.

```java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.util.ReferenceCountUtil;
import io.netty.util.concurrent.DefaultEventExecutorGroup;
import org.junit.jupiter.api.Test;

import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

class OffloadConcurrencyTest {
    private static ChannelInboundHandlerAdapter blockingProbe(
            CountDownLatch entered,
            CountDownLatch release,
            AtomicInteger active,
            AtomicInteger maxActive) {

        return new ChannelInboundHandlerAdapter() {
            @Override
            public void channelRead(ChannelHandlerContext ctx, Object message)
                    throws Exception {
                int current = active.incrementAndGet();
                maxActive.accumulateAndGet(current, Math::max);
                entered.countDown();

                try {
                    if (!release.await(3, TimeUnit.SECONDS)) {
                        throw new AssertionError("Callback was not released");
                    }
                } finally {
                    active.decrementAndGet();
                    ReferenceCountUtil.release(message);
                }
            }
        };
    }

    @Test
    void differentChannelsCanUseDifferentGroupThreads() throws Exception {
        DefaultEventExecutorGroup group =
                new DefaultEventExecutorGroup(2);
        EmbeddedChannel first = new EmbeddedChannel();
        EmbeddedChannel second = new EmbeddedChannel();

        CountDownLatch entered = new CountDownLatch(2);
        CountDownLatch release = new CountDownLatch(1);
        AtomicInteger active = new AtomicInteger();
        AtomicInteger maxActive = new AtomicInteger();

        first.pipeline().addLast(group,
                blockingProbe(entered, release, active, maxActive));
        second.pipeline().addLast(group,
                blockingProbe(entered, release, active, maxActive));

        try {
            first.writeInbound("first");
            second.writeInbound("second");

            assertTrue(entered.await(3, TimeUnit.SECONDS),
                    "Both channels did not enter callbacks concurrently");
            assertEquals(2, maxActive.get());
        } finally {
            release.countDown();
            first.finishAndReleaseAll();
            second.finishAndReleaseAll();
            group.shutdownGracefully().syncUninterruptibly();
        }
    }
}
```

The two handlers in the test are distinct instances. If replaced with one shared instance, the handler must follow Netty's sharing rules and every shared field must be safe under concurrent executor access. This test verifies concurrency across two channels; it does not mean callbacks of a single context run in parallel.

### 4.3. Testing the reordering buffer under out-of-order completion

For handlers offloading tasks to a worker pool, write a test forcing sequence 1 to finish before sequence 0. You can test the buffer logic independently with a small class invoked only on the `EventLoop`:

```java
final class OrderedResultBuffer<T> {
    private long nextSequence;
    private final Map<Long, T> ready = new HashMap<>();

    void complete(long sequence, T value, Consumer<T> emit) {
        ready.put(sequence, value);

        while (ready.containsKey(nextSequence)) {
            T next = ready.remove(nextSequence);
            emit.accept(next);
            nextSequence++;
        }
    }
}
```

A unit test can complete sequence 1 first, assert no output yet, then complete sequence 0 and assert output is 0 followed by 1:

```java
@Test
void emitsInSequenceWhenWorkersCompleteInReverseOrder() {
    List<String> output = new ArrayList<>();
    OrderedResultBuffer<String> buffer = new OrderedResultBuffer<>();

    buffer.complete(1, "second", output::add);
    assertEquals(List.of(), output);

    buffer.complete(0, "first", output::add);
    assertEquals(List.of("first", "second"), output);
}
```

`OrderedResultBuffer` here is intentionally not thread-safe: in production, every `complete` call must be marshaled to the same channel `EventLoop`. If called from multiple threads, add synchronization or change the design so a single thread owns the state.

## 5. Recommended test matrix

| Scenario | How to induce | What to assert |
|---|---|---|
| Same-context callbacks | Send consecutive messages to a handler using `DefaultEventExecutorGroup` | No dropped, duplicated, or reordered callbacks |
| Two independent channels | Bind two contexts to a group with ≥ 2 executors; use latches to hold both | Concurrent active callback count reaches at least 2 |
| Out-of-order worker completion | Make a later task finish before an earlier one | Output still matches arrival sequence |
| Full worker pool | Use a bounded pool and queue; submit past capacity | Rejection or backpressure policy triggers; `EventLoop` never runs heavy work |
| Failed task | Make one sequence throw an exception | Failed sequence handled; no gap stalls subsequent results forever |
| Channel closed while worker runs | Close channel before worker finishes | Late result does not write to closed channel; resources still freed |
| `ByteBuf` passed to worker | Use reference-counted buffers and check lifecycle | No access after release; retain/release balanced |
| Sustained load | Send many requests under capped worker pool | In-flight count and queues stay bounded |

## 6. Reliable test synchronization

Never use `Thread.sleep` to guess that workers finished. Execution speed varies across machines, CI load, and thread scheduling. Use:

- `CountDownLatch` to wait until the expected number of callbacks enter or finish.
- `CyclicBarrier` when multiple workers must reach a rendezvous point before proceeding.
- `Future.get(timeout, unit)` to await a specific task and surface its exception.
- `AtomicInteger` to measure active task counts and peak concurrency.
- `CopyOnWriteArrayList` or another thread-safe structure when tests collect results from multiple threads.

Every wait must specify a timeout. Release latches and close channels inside `finally` so failing tests still unblock workers. After tests, close `EmbeddedChannel` and call `shutdownGracefully()` on any executor groups or worker pools created by the test. Never leave background threads alive across tests, as they introduce order-dependent flakiness.

`EmbeddedChannel` is great for testing pipeline logic and task coordination. Behaviors depending on real sockets, the kernel, TCP backpressure, TLS handshakes, or connection lifecycles need integration tests on real transports. Never use a single `EmbeddedChannel` test to claim full production network behavior.

## 7. Diagnosing test failures

When ordering breaks, log at minimum: channel ID, arrival sequence, completion sequence, emitted sequence, thread identifier, active task count, and queue depth. Compare the arrival, completion, and emission timestamps to determine whether reordering happened in the worker pool or the outbound pipeline.

If a concurrency test fails to reach expected parallelism, inspect the executor count in the group, how `ChannelHandlerContext` instances are bound to executors, and whether a callback blocks a thread. A multi-threaded group does not mean a single context runs callbacks concurrently.

If an ordering test hangs, check the lowest missing sequence number, exception paths, task rejection paths, and channel close handling. A single missing sequence holds back every subsequent result in the buffer.

## 8. Pre-production checklist for offloading

- [ ] Identified which executor owns every mutable field.
- [ ] Defined which order must be preserved: arrival order, processing order, or response order.
- [ ] When processing in parallel on one channel, sequence numbers are assigned at a single sequential point.
- [ ] Results marshal back to the channel `EventLoop` before updating state and writing in order.
- [ ] Every sequence has a handled success, failure, or cancellation outcome.
- [ ] Worker pools and in-flight task counts are bounded.
- [ ] Queue-full policies never push heavy work back onto the `EventLoop`.
- [ ] `ByteBuf` instances are properly retained/released if crossing callback boundaries.
- [ ] Channel close and executor shutdown leave no unreleased tasks or resources.
- [ ] Tests cover callback ordering, cross-channel concurrency, reverse completion, and worker failures.

When these tests pass consistently, you have evidence that offloading succeeds in isolating work from the I/O `EventLoop` while preserving the ordering and resource-lifecycle guarantees required by the application's protocol.
