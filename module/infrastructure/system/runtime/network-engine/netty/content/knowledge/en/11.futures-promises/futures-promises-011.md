# Adapting to CompletableFuture While Preserving a Clear Threading Model

Netty has its own asynchronous model consisting of `io.netty.util.concurrent.Future`, `Promise`, `ChannelFuture`, and `ChannelPromise`. Meanwhile, many Java libraries and business services return `CompletableFuture<T>` or `CompletionStage<T>`. The two models work well together, yet **converting from one future type to the other does not automatically switch execution threads, guarantee thread safety, or cancel underlying tasks**.

A common mistake is completing a `CompletableFuture` inside a Netty callback and then chaining `thenApply(...)` to do heavy work; those callbacks can run right on the `EventLoop`. The opposite mistake is handling a `CompletableFuture` result on a worker thread and mutating `Channel` session state as if still on the EventLoop.

This lesson belongs to the **Futures and Promises** chapter of the `RUNTIME_NETWORK_ENGINE_NETTY` module. The goal is bridging Netty with Java `CompletableFuture` while keeping clear **who owns the outcome, which thread runs callbacks, which tasks may block, where errors flow, and how long `ByteBuf` data remains valid**.

## 1. Mental Model: Future Is the Result, Executor Decides the Thread

Three separate questions are frequently conflated:

1. **What outcome will arrive?** A future represents an incomplete or completed operation: success, failure, or cancellation.
2. **Who has authority to complete the outcome?** A promise or `CompletableFuture` instance with completion methods.
3. **Where does the next code run?** EventLoop, business executor, the thread completing the future, or another executor; this **cannot be inferred solely from the future's type**.

```text
                  CLEAR THREADS & OWNERSHIP

TCP Channel A / worker EventLoop
           |
       channelRead0()
           |
     lightweight request validation
           |
           +--- submit ---> bounded business executor
           |                        |
           |                 blocking I/O / CPU work
           |                        |
           |               CompletableFuture<T>
           |                        |
           +<---- completion ------+
                    |
                    | callback may run on worker
                    v
             EventLoop.execute(...)
                    |
             check Channel active
                    |
              writeAndFlush(...)
                    |
               ChannelFuture
                    |
          listener handles write result
```

**Remember:** An EventLoop can manage many `Channel`s. A blocking callback on Channel A's EventLoop slows down every other Channel registered to that same EventLoop. `CompletableFuture` helps represent asynchronous results, yet **does not by itself make a synchronous JDBC call non-blocking**.

## 2. Distinguishing APIs Sharing the Name Future/Promise

| API | Package / Origin | Purpose | Who Completes It? |
| --- | --- | --- | --- |
| `java.util.concurrent.Future<T>` | JDK | Check/cancel/wait for results, classic API | Task/executor owning the future |
| `CompletableFuture<T>` | JDK | Async results, chained completion stages, has `complete`/`completeExceptionally` | Producer holding a reference to `CompletableFuture` |
| `CompletionStage<T>` | JDK | Interface for async transformations/compositions | Does not necessarily expose completion methods |
| `io.netty.util.concurrent.Future<T>` | Netty | Future with `addListener`, `cause`, and `EventExecutor` binding | Corresponding task or Netty promise |
| `io.netty.util.concurrent.Promise<T>` | Netty | **Completable** Future via `setSuccess`/`trySuccess`, `setFailure`/`tryFailure` | Code holding the promise |
| `ChannelFuture` | Netty | Future for a Channel operation: bind, connect, write, close | Netty/transport |
| `ChannelPromise` | Netty | Promise for a Channel operation, typically used in outbound handlers | Pipeline/Netty, per write contract |

**Watch your imports:** `java.util.concurrent.Future` and `io.netty.util.concurrent.Future` are not the same interface. In bridging code, spell out `ChannelFuture` or use fully qualified names to prevent wrong imports.

Netty `Promise<T>` is typically created via `EventExecutor.newPromise()`, e.g., `ctx.executor().newPromise()`. `ChannelPromise` is tied to a `Channel` and internal outbound operations; it is **not** a place to store arbitrary business outcomes just to pass values from a business service into Netty.

### Result Lifecycle

~~~text
                    PENDING
                   /   |    \
                  /    |     \
             SUCCESS FAILURE CANCELLED
                 \      |       /
                 callbacks/listeners notified

Promise.trySuccess/tryFailure returns boolean:
  true  = call succeeded in transitioning state
  false = future was already completed/cancelled earlier

setSuccess/setFailure:
  throws if future is already completed in an invalid state
~~~

When multiple sources race to complete (for example, a timeout and a database callback), `trySuccess`/`tryFailure` usually fits better than `setSuccess`/`setFailure` to avoid double-completion exceptions. With `CompletableFuture.complete`/`completeExceptionally`, the boolean return value likewise tells you whether the call won completion authority.

## 3. Which Thread Runs the Callback? This Is the Most Important Question

### With Netty Futures

Listeners attached via `ChannelFuture.addListener(...)` normally run via the `EventExecutor` associated with the future; for standard Channel I/O operations, that is the corresponding EventLoop. Therefore listeners must be short and avoid blocking I/O, `Thread.sleep()`, or synchronous waits. Never assume every Netty future always runs on the same EventLoop: the executor depends on the future kind and how it was created.

~~~java
ChannelFuture write = ctx.writeAndFlush(response);
write.addListener((ChannelFutureListener) f -> {
    if (!f.isSuccess()) {
        // Short and does not block the EventLoop.
        ctx.close();
    }
});
~~~

A **successful** write future only means Netty finished the operation per its I/O contract. It does not prove the peer parsed the data, the remote database committed, or a user read the message.

### With CompletableFuture

Methods `thenApply`, `whenComplete`, and `handle` without the `Async` suffix can execute on the **thread completing the future**, or on the thread attaching the callback if the future is already complete. Thus, in the snippet below, if `nettyFuture` completes on the EventLoop, a heavy transformation can accidentally occupy the EventLoop:

~~~java
CompletableFuture<Void> cf = toCompletable(nettyWriteFuture);

cf.thenApply(ignored -> {
    // WRONG if this is heavy work: may run on the EventLoop.
    performSlowDatabaseQuery();
    return "done";
});
~~~

`thenApplyAsync(...)` and `whenCompleteAsync(...)` run on an executor: if **no executor is passed**, standard async methods use `ForkJoinPool.commonPool()` (or a JDK-defined fallback). That **does not guarantee** work is bounded by request count or service resources. On servers, pass an **application-controlled executor** whenever offloading.

~~~java
CompletableFuture<String> result = future
        .thenApplyAsync(value -> calculateExpensiveResult(value),
                boundedBusinessExecutor);
~~~

`boundedBusinessExecutor` is a bounded executor created by the application; `calculateExpensiveResult` is work that must move off the EventLoop. For trivial string normalization, offloading is usually unnecessary and adds scheduling overhead.

### Thread Selection Table

| Scenario | Suitable Thread | Reason |
| --- | --- | --- |
| Reading frames, parsing small headers, mutating Channel-local state | Channel's EventLoop | Preserves I/O ordering and avoids state contention |
| `ChannelFuture` listener checking success/failure | Executor bound to future, short callback | Does not block the I/O path |
| Blocking JDBC/HTTP, slow file reads, heavy computation | Bounded business executor or genuinely async API | Prevents stalling EventLoop |
| `CompletableFuture` result ready, need to write response & update in-flight | `ctx.executor().execute(...)` | Returns per-Channel state changes to proper EventLoop |
| Intensive logging/metrics | Non-blocking, bounded observability | Prevents error paths from becoming bottlenecks |
| Waiting via `sync()`/`await()` for server lifecycle | Startup/shutdown thread, never EventLoop callback | Avoids blocking the I/O loop itself |

**Practical rule:** a future is a **result-carrying vehicle**, not a threading policy. Choose executors explicitly at the **boundaries** between networking and business logic.

## 4. Converting ChannelFuture to CompletableFuture<Void>

For `bind`, `connect`, `write`, or `close`, `ChannelFuture` supplies the I/O completion signal. If application orchestration needs `CompletionStage`, you can build a simple adapter:

~~~java
import io.netty.channel.ChannelFuture;
import io.netty.channel.ChannelFutureListener;

import java.util.concurrent.CompletableFuture;

public final class NettyFutures {
    private NettyFutures() {}

    public static CompletableFuture<Void> toCompletable(
            ChannelFuture nettyFuture) {

        CompletableFuture<Void> result = new CompletableFuture<>();

        nettyFuture.addListener((ChannelFutureListener) completed -> {
            if (completed.isSuccess()) {
                result.complete(null);
            } else if (completed.isCancelled()) {
                result.cancel(false);
            } else {
                result.completeExceptionally(completed.cause());
            }
        });

        return result;
    }
}
~~~

Usage:

~~~java
// Create ChannelFuture without synchronous waiting.
ChannelFuture writeFuture = ctx.writeAndFlush(outboundMessage);
CompletableFuture<Void> completion =
        NettyFutures.toCompletable(writeFuture);

completion.whenComplete((ignored, error) -> {
    // This callback DOES NOT automatically run on a business thread.
    if (error != null) {
        recordWriteFailure(error);
    }
});
~~~

`outboundMessage` and `recordWriteFailure` in this example are provided by the application; handle errors in line with the connection lifecycle.

**Three limitations of the adapter:**

1. It **reflects only the I/O outcome**, not turning it into a business confirmation from the peer.
2. `result.cancel(...)` **does not automatically cancel the underlying Netty operation**. Propagating cancellation backward requires explicit design, and not every dispatched operation can be safely cancelled.
3. Because the listener completes `result` on the EventLoop, non-`Async` `thenApply/whenComplete` callbacks on `CompletableFuture` may run **right on the EventLoop thread**. Do not attach heavy work to the adapter merely because its return type is `CompletableFuture`.

If you also need a value or the `Channel` object, return `CompletableFuture<Channel>` and complete with `completed.channel()` on success, while still being clear about what "success" means for bind/connect/write.

## 5. Converting CompletionStage<T> to Netty Promise<T>

The reverse direction occurs when an API returns `CompletableFuture<T>`, while the Netty integration layer wants to return an `io.netty.util.concurrent.Future<T>` whose listeners run via an `EventExecutor`.

Create a `Promise<T>` from that executor and dispatch promise completion onto that executor:

~~~java
import io.netty.util.concurrent.EventExecutor;
import io.netty.util.concurrent.Future;
import io.netty.util.concurrent.Promise;

import java.util.concurrent.CompletionException;
import java.util.concurrent.CompletionStage;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.RejectedExecutionException;

public final class StageToNetty {
    private StageToNetty() {}

    public static <T> Future<T> adapt(
            CompletionStage<T> source, EventExecutor executor) {

        Promise<T> promise = executor.newPromise();

        source.whenComplete((value, failure) -> {
            try {
                executor.execute(() -> {
                    if (failure == null) {
                        promise.trySuccess(value);
                    } else {
                        promise.tryFailure(unwrap(failure));
                    }
                });
            } catch (RejectedExecutionException rejected) {
                // Executor already shut down: do not touch Channel state
                // from this thread; simply fail the promise.
                promise.tryFailure(rejected);
            }
        });

        return promise;
    }

    private static Throwable unwrap(Throwable error) {
        Throwable current = error;
        for (int i = 0; i < 16 && current.getCause() != null; i++) {
            if (!(current instanceof CompletionException)
                    && !(current instanceof ExecutionException)) {
                break;
            }
            current = current.getCause();
        }
        return current;
    }
}
~~~

Here, `Promise<T>` belongs to the integration layer; the method returns a **Netty `Future<T>`** to the consumer so the consumer cannot arbitrarily complete the result. `trySuccess`/`tryFailure` handle cases where another timeout/cancellation already completed the promise, preventing double completion.

`executor.execute(...)` is a **scheduling** operation; it does not spawn a new thread when the executor is already an `EventLoop`. Put only short work on the EventLoop. Adapting a `CompletionStage` to a promise this way **does not** stop the underlying work when the Netty future is cancelled, nor guarantee completion if the executor shuts down mid-flight. Strict systems need explicit deadlines, lifecycle handling, and shutdown paths.

**Never use `ChannelPromise` in place of a business promise:** `ChannelPromise` carries semantics tied to a Channel I/O operation, especially outbound writes. Independent business results should use `Promise<T>` or `CompletableFuture<T>` and bridge at the appropriate boundary.

## 6. End-to-End Example: Netty Receives Requests, Service Returns CompletableFuture

A clean design lets the Netty layer **depend only on an interface returning `CompletionStage`**, ignorant of whether the business service uses a database, HTTP, cache, or executor. Likewise, the business service **knows nothing about `ChannelHandlerContext`**.

Demo protocol: each request is a UTF-8 line ending with `\n`, up to 1,024 bytes. `PING` returns `PONG\n`, `ECHO text` returns `text\n`, and any other command returns `ERR:UNKNOWN\n`. At most **4 in-flight requests per connection**. If over the limit or the business executor rejects the task, reply `ERR:BUSY\n`.

~~~text
                          EVENTLOOP
TCP bytes → LineBasedFrameDecoder → StringDecoder → RequestHandler
                                                     │
                                                     ├── check in-flight <= 4
                                                     │
                                                     └── service.handleAsync(...)
                                                                 │
                                                     BOUNDED BUSINESS POOL
                                                                 │
                                                      CompletableFuture
                                                                 │
                       EVENTLOOP <── executor.execute(completion)─┘
                          │
                  inFlight--, check active
                          │
                   writeAndFlush(String)
                          │
                    StringEncoder
                          │
                    outbound bytes
~~~

### 6.1. Java 17 + Netty 4.x Server

~~~java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelPipeline;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;

import java.nio.charset.StandardCharsets;
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionStage;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

public final class AsyncLineServer {
    static final int MAX_FRAME_BYTES = 1024;
    static final int MAX_IN_FLIGHT_PER_CHANNEL = 4;

    // Service knows nothing about Channel, EventLoop, or ByteBuf.
    @FunctionalInterface
    interface RequestService {
        CompletionStage<String> handleAsync(String request);
    }

    public static void main(String[] args) throws InterruptedException {
        // Bounded queue and AbortPolicy allow rejecting under overload.
        ThreadPoolExecutor businessExecutor = new ThreadPoolExecutor(
                2, 4, 30, TimeUnit.SECONDS,
                new ArrayBlockingQueue<>(128),
                new ThreadPoolExecutor.AbortPolicy());

        RequestService service = command ->
                CompletableFuture.supplyAsync(
                        () -> processCommand(command),
                        businessExecutor);

        EventLoopGroup bosses = new NioEventLoopGroup(1);
        EventLoopGroup workers = new NioEventLoopGroup();

        try {
            Channel listening = new ServerBootstrap()
                    .group(bosses, workers)
                    .channel(NioServerSocketChannel.class)
                    .childHandler(new ChannelInitializer<SocketChannel>() {
                        @Override
                        protected void initChannel(SocketChannel ch) {
                            installPipeline(ch.pipeline(), service);
                        }
                    })
                    .bind("127.0.0.1", 9000)
                    .sync() // Main thread; never call inside EventLoop.
                    .channel();

            System.out.println("Netty async server on 127.0.0.1:9000");
            listening.closeFuture().sync();
        } finally {
            // Demo lifecycle: reject new tasks and wait boundedly.
            businessExecutor.shutdown();
            if (!businessExecutor.awaitTermination(5, TimeUnit.SECONDS)) {
                businessExecutor.shutdownNow();
            }
            bosses.shutdownGracefully().sync();
            workers.shutdownGracefully().sync();
        }
    }

    private static String processCommand(String input) {
        // Lightweight demo; for real blocking JDBC, work runs on
        // businessExecutor instead of occupying the EventLoop.
        if ("PING".equals(input)) {
            return "PONG";
        }
        if (input.startsWith("ECHO ")) {
            return input.substring(5);
        }
        return "ERR:UNKNOWN";
    }

    static void installPipeline(ChannelPipeline pipeline,
            RequestService service) {
        pipeline.addLast("frame",
                new LineBasedFrameDecoder(MAX_FRAME_BYTES));
        pipeline.addLast("textIn",
                new StringDecoder(StandardCharsets.UTF_8));
        // Outbound from RequestHandler travels backward to StringEncoder.
        pipeline.addLast("textOut",
                new StringEncoder(StandardCharsets.UTF_8));
        pipeline.addLast("requests",
                new RequestHandler(service));
    }

    static final class RequestHandler
            extends SimpleChannelInboundHandler<String> {

        private final RequestService service;
        // New handler instance per child Channel; only EventLoop mutates state.
        private int inFlight;

        RequestHandler(RequestService service) {
            this.service = service;
        }

        @Override
        protected void channelRead0(
                ChannelHandlerContext ctx, String request) {

            if (inFlight >= MAX_IN_FLIGHT_PER_CHANNEL) {
                reply(ctx, "ERR:BUSY");
                return;
            }

            inFlight++;
            CompletionStage<String> work;
            try {
                // Only invokes stage-returning API; implementation must not
                // block the calling EventLoop thread.
                work = service.handleAsync(request);
                if (work == null) {
                    throw new IllegalStateException("null CompletionStage");
                }
            } catch (RejectedExecutionException rejected) {
                inFlight--;
                reply(ctx, "ERR:BUSY");
                return;
            } catch (RuntimeException error) {
                inFlight--;
                reply(ctx, "ERR:INTERNAL");
                return;
            }

            // whenComplete may run on a business thread,
            // or inline if the stage is already complete.
            work.whenComplete((result, error) -> {
                try {
                    ctx.executor().execute(() -> {
                        // Back on the EventLoop to mutate per-Channel state.
                        inFlight--;

                        // Client may have disconnected while service ran.
                        if (!ctx.channel().isActive()) {
                            return;
                        }

                        if (error != null) {
                            reply(ctx, "ERR:INTERNAL");
                        } else {
                            reply(ctx, result == null
                                    ? "ERR:INTERNAL" : result);
                        }
                    });
                } catch (RejectedExecutionException shutdown) {
                    // EventLoop is shutting down: do not mutate inFlight
                    // or write to Channel from a worker thread.
                }
            });
        }

        private static void reply(
                ChannelHandlerContext ctx, String text) {
            ctx.writeAndFlush(text + "\n")
                    .addListener(
                            ChannelFutureListener.CLOSE_ON_FAILURE);
        }

        @Override
        public void exceptionCaught(
                ChannelHandlerContext ctx, Throwable cause) {
            // Production: bounded metrics/logging, no secret exposure.
            ctx.close();
        }
    }
}
~~~

**Guarantees intentionally upheld by the example:**

1. A new `RequestHandler` is created **per child Channel**; `inFlight` is mutated only on that child's EventLoop. No locking is needed for this field under the default pipeline setup.
2. `RequestService` is an interface taking `String`, holding no reference to `ChannelHandlerContext` or `ByteBuf`; the service may use `CompletableFuture`, yet the implementation itself must ensure returning the stage is **fast and non-blocking**.
3. `ThreadPoolExecutor` uses a bounded queue and `AbortPolicy`, so overload rejects tasks rather than buffering unbounded requests in RAM.
4. Completion is dispatched back to `ctx.executor().execute(...)` to update `inFlight` and decide the response on the EventLoop, even if the future was already complete when `whenComplete` was attached.
5. The handler checks `isActive()` before sending. If the client closed while the service ran, the example drops the response.
6. `StringDecoder` turns inbound `ByteBuf` into `String`; business code holds no reference-counted buffers. `StringEncoder` produces outbound bytes; write completion is watched via `CLOSE_ON_FAILURE`.
7. Public errors are mapped to fixed codes; internal database/transport exception messages are never leaked to clients.

**Demo limitations:** `PING`/`ECHO` logic is trivial and in practice could run directly on the EventLoop without a pool. The pool here illustrates the boundary for when you substitute **genuinely blocking/heavy** work. The code lacks authentication, TLS, server-wide connection quotas, business timeouts, or graceful draining of all children. `MAX_IN_FLIGHT_PER_CHANNEL` does not replace server-wide quotas and outbound watermarks.

### 6.2. Why Not Write It Like This?

~~~java
@Override
protected void channelRead0(
        ChannelHandlerContext ctx, String request) throws Exception {

    // COUNTEREXAMPLE 1: blocks EventLoop waiting for result.
    String result = service.handleAsync(request)
            .toCompletableFuture().get();
    ctx.writeAndFlush(result + "\n");

    // COUNTEREXAMPLE 2: if callback runs on business thread,
    // accessing per-channel state directly causes a race.
    service.handleAsync(request).whenComplete((reply, error) -> {
        perChannelCounter++;  // Not guaranteed to run on EventLoop.
        ctx.writeAndFlush(reply + "\n");
    });
}
~~~

`get()`/`join()` blocks the EventLoop, stalling connections sharing the loop; if the result depends on work needing that exact EventLoop to complete, deadlock risk is acute. In the second counterexample, Netty permits writes from other threads in many cases, yet **handler-owned state variables** still need coordination; updating state and writing in the same callback on the EventLoop keeps the contract clear.

## 7. Cancellation, Timeouts, and Late Results

A cancelled future **does not mean** the socket closed, the database query stopped immediately, or the remote service cancelled the request. Distinguish:

- **Cancelling wait state:** `CompletableFuture.cancel(false)` puts the future in cancelled state; it does not interrupt a running task as expected from `FutureTask`.
- **Cancelling the work source:** requires database/HTTP client cancellation APIs or proper interruption; many already-sent I/O operations cannot be retracted.
- **Closing the Channel:** `ctx.close()` prevents further communication on that connection, yet running business tasks still need separate management.
- **Late results:** the client may have disconnected or timed out while the service processed; callbacks must check status and request identity before writing a response.

`CompletableFuture.orTimeout(duration, unit)` completes the future exceptionally when the deadline expires, whereas `completeOnTimeout(value, duration, unit)` supplies a fallback value. **Neither forces background work to stop.** Avoid applying `orTimeout` directly to a `CompletableFuture` shared by multiple consumers with different timeout contracts.

Per-request timeout example using a dependent stage:

~~~java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.TimeUnit;
import java.util.function.Function;

CompletionStage<String> original = service.handleAsync(command);

// Create a dependent stage and apply timeout to this request's view,
// without forcibly completing original if original is shared.
CompletableFuture<String> withDeadline = original
        .thenApply(Function.identity())
        .toCompletableFuture()
        .orTimeout(2, TimeUnit.SECONDS);

withDeadline.whenComplete((value, error) -> {
    ctx.executor().execute(() -> {
        if (!ctx.channel().isActive()) {
            return;
        }
        if (error != null) {
            ctx.writeAndFlush("ERR:TIMEOUT\n");
        } else {
            ctx.writeAndFlush(value + "\n");
        }
    });
});
~~~

This is an **illustrative** snippet inside a handler with `ctx`, `command`, and `service`; complete code must combine in-flight counting, executor shutdown handling, actual source cancellation, and write futures. `orTimeout` can cause the callback to run on a JDK timeout thread; hence **Channel operations still must be dispatched back to the EventLoop**. Timeout does not guarantee the work source stops running or stops creating side effects after the timeout reply is sent.

### Completion Races and Sending Only One Response

One request can end in multiple ways: service succeeds, service fails, timeout, or client disconnects. If you write independent callbacks that each send a response, you risk sending **two responses for the same request**. Funnel all completion paths into **one future representing the final outcome** or an atomic completion state, and emit the response in **one place**. Use request IDs for correlation whenever the protocol permits multiple in-flight requests.

## 8. Response Ordering Under Asynchronous Completion

An EventLoop runs `channelRead` callbacks in event arrival order, yet requests dispatched to a pool can finish **out of arrival order**:

~~~text
TCP input:          request A ---------- request B
Service start:        A                     B
Service finish:                       B ----------- A
Outbound response:                    B ----------- A
~~~

If the protocol carries **correlation IDs**, the client matches each response to its request. If the protocol demands responses **in exact request order**, the application must maintain a per-Channel reordering queue (with bounded memory, timeouts, and cleanup) or allow only one in-flight request at a time.

Demo `AsyncLineServer` accepts multiple lines **without request IDs**, so if async processing takes varying durations, response order can differ from request order. For an ID-less TCP line protocol, pick and document one of two explicit policies: `MAX_IN_FLIGHT_PER_CHANNEL = 1` (sequential handling) or extending the wire format with request IDs.

**Never solve ordering by calling `join()` right after `supplyAsync`**: that just blocks the EventLoop and forfeits Netty's benefits.

## 9. ByteBuf Ownership and Futures: Do Not Hold Already-Released Data

A subtler boundary is keeping a `ByteBuf` across a `CompletableFuture` callback. Counterexample:

~~~java
@Override
protected void channelRead0(
        ChannelHandlerContext ctx, ByteBuf input) {
    serviceAsync().whenComplete((result, error) -> {
        // DANGEROUS: SimpleChannelInboundHandler<ByteBuf>
        // may already have auto-released input when callback exited.
        parseBytes(input);
    });
}
~~~

`SimpleChannelInboundHandler<ByteBuf>` auto-releases inbound `ByteBuf` after `channelRead0` by default. By the time the async callback executes, the buffer may no longer be valid. Usually the cleanest fix is to **decode/copy into an independent DTO or `byte[]`** before dispatching work. If you genuinely want to keep the same `ByteBuf`, `retain()` before returning and `release()` exactly once across success/failure/cancellation of the downstream task.

~~~java
@Override
protected void channelRead0(
        ChannelHandlerContext ctx, ByteBuf input) {
    // Copy ByteBuf into an independent byte[] while buffer is valid.
    byte[] payload = new byte[input.readableBytes()];
    input.getBytes(input.readerIndex(), payload);

    CompletionStage<Result> work = service.processAsync(payload);
    work.whenComplete((value, error) -> {
        // Do not touch input; use only independent data or value.
        ctx.executor().execute(() -> finishRequest(ctx, value, error));
    });
}
~~~

`Result`, `service.processAsync`, and `finishRequest` are application components in this snippet. Production code must bound `payload.length` via a frame decoder, limit in-flight requests, and handle callbacks arriving after EventLoop shutdown.

When passing a `ByteBuf` to `ctx.writeAndFlush(buf)`, outbound ownership transfers to Netty per normal rules: **never release the buffer right after calling**. Completing the `ChannelFuture` is not a cue to re-release an object whose ownership already transferred. In `EmbeddedChannel.readOutbound()` tests, the retrieved buffer belongs to the test and must be released after asserting.

## 10. CompletableFuture Failure Does Not Equal Pipeline exceptionCaught

A failed `CompletableFuture` may manifest as a `CompletionException` or business exception inside the completion stage; that error **does not automatically turn into an `exceptionCaught()`** in `ChannelPipeline`. The handler owning the adapter must decide:

- Recoverable business errors: return a defined protocol error code and keep the connection if safe.
- Timeouts/quotas: return an appropriate error code, possibly closing or rejecting new requests.
- Unexpected errors: bounded logging/metrics, never leak exception messages, close or send an internal error.
- Transport write failures: register `ChannelFutureListener`, close/clean up per I/O outcome.
- TLS/codec errors: handle via pipeline and corresponding events/futures without waiting on business futures.

Illustration of distinct error paths:

~~~text
Business exception ──────► CompletionStage exceptional
                                │
                       adapter on EventLoop
                                │
                       ERR:INTERNAL / close

Write failure ───────────► ChannelFuture failed
                                │
                       ChannelFutureListener
                                │
                              close

Decoder exception ───────► pipeline.exceptionCaught(...)
                                │
                       protocol error / close

TLS handshake failure ───► handshakeFuture/userEventTriggered
                                │
                       close, never send plaintext
~~~

An exception thrown inside `whenComplete` can also fail the stage **returned by `whenComplete`**; ignoring that returned stage can swallow the new error. In production, ensure callbacks never throw uncontrolled exceptions or observe the downstream stage's completion. Avoid turning a response-write failure into an infinite loop trying to write yet another error response.

## 11. Backpressure and Queue Limits: Futures Are Not Load Regulators

Even if every request returns a `CompletableFuture`, the system can overload if millions of futures are spawned continuously:

- `ThreadPoolExecutor` with an unbounded queue keeps requests and objects in RAM.
- Each Channel's outbound buffer can grow when peers read slowly.
- Completion callbacks can flood the EventLoop task queue.
- Each in-flight request retains state, metadata, copied buffers, or backend resources.
- Completion callbacks can run after request timeout, prolonging resource retention.

Therefore enforce **multiple layers of limits**:

| Limit | Recommended Mechanism | What It Does Not Replace |
| --- | --- | --- |
| Max in-flight requests per Channel | Counter/state on EventLoop | Server-wide quota |
| Total business tasks | Bounded executor or semaphore | Pending outbound size |
| Outbound bytes | `WriteBufferWaterMark` and `Channel.isWritable()` | Application-layer queues |
| Inbound load | `AUTO_READ` or read-on-demand per protocol | Resume procedure to avoid stalls |
| Deadlines | Future timeouts and source cancellation where available | Guaranteeing side effects rolled back |
| Connections/TLS | Admission control, handshake timeout, rate limit | Payload/frame validation |
| Payload memory | Bounded frame decoders, sensible copy/retain | Backend processing latency |

**Warning on `AUTO_READ=false`:** Netty stops automatically triggering subsequent reads per configuration, yet data may still sit in kernel buffers or have arrived earlier. Never disable auto-read without a clear `read()`/re-enable policy, or you risk creating a protocol deadlock.

`isWritable() == true` is also not proof the peer processed data. It is an outbound buffer throttling signal, not an application-layer ACK.

## 12. Testing with EmbeddedChannel and Test-Controlled CompletableFutures

`EmbeddedChannel` lets you test callbacks and pipeline ordering **without real sockets or sleeps**. With a `RequestService` returning a test-owned `CompletableFuture`, you control exactly when completion happens to verify asynchrony.

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import org.junit.jupiter.api.Test;

import java.nio.charset.StandardCharsets;
import java.util.concurrent.CompletableFuture;

import static org.junit.jupiter.api.Assertions.*;

class AsyncLineServerTest {

    @Test
    void doesNotReplyBeforeCompletableFutureCompletes() {
        CompletableFuture<String> pending = new CompletableFuture<>();
        AsyncLineServer.RequestService service = request -> pending;

        EmbeddedChannel ch = new EmbeddedChannel();
        AsyncLineServer.installPipeline(ch.pipeline(), service);

        try {
            ch.writeInbound(Unpooled.copiedBuffer(
                    "PI", StandardCharsets.UTF_8));
            assertNull(ch.readOutbound()); // Incomplete frame.

            ch.writeInbound(Unpooled.copiedBuffer(
                    "NG\n", StandardCharsets.UTF_8));
            assertNull(ch.readOutbound()); // Complete frame, yet service pending.

            pending.complete("PONG");
            ch.runPendingTasks();           // Completion queued onto executor.
            assertEquals("PONG\n", readString(ch));
            assertNull(ch.readOutbound());
        } finally {
            ch.finishAndReleaseAll();
        }
    }

    @Test
    void businessErrorMapsToStableErrorCode() {
        CompletableFuture<String> pending = new CompletableFuture<>();
        EmbeddedChannel ch = new EmbeddedChannel();
        AsyncLineServer.installPipeline(
                ch.pipeline(), request -> pending);

        try {
            ch.writeInbound(Unpooled.copiedBuffer(
                    "PING\n", StandardCharsets.UTF_8));

            pending.completeExceptionally(
                    new IllegalStateException("Internal secret error"));
            ch.runPendingTasks();

            assertEquals("ERR:INTERNAL\n", readString(ch));
            assertTrue(ch.isOpen()); // Demo keeps connection open on service error.
        } finally {
            ch.finishAndReleaseAll();
        }
    }

    @Test
    void rejectsExtraRequestsBeyondInFlightLimit() {
        CompletableFuture<String> pending = new CompletableFuture<>();
        EmbeddedChannel ch = new EmbeddedChannel();
        AsyncLineServer.installPipeline(
                ch.pipeline(), request -> pending);

        try {
            for (int i = 0; i < 5; i++) {
                ch.writeInbound(Unpooled.copiedBuffer(
                        "PING\n", StandardCharsets.UTF_8));
            }

            // 4 requests pending; 5th request is rejected.
            assertEquals("ERR:BUSY\n", readString(ch));
            assertNull(ch.readOutbound());
        } finally {
            ch.finishAndReleaseAll();
        }
    }

    private static String readString(EmbeddedChannel ch) {
        ByteBuf out = ch.readOutbound();
        assertNotNull(out);
        try {
            return out.toString(StandardCharsets.UTF_8);
        } finally {
            out.release(); // Test owns buffer returned by readOutbound.
        }
    }
}
~~~

In the first two tests, calling `runPendingTasks()` demonstrates that the callback dispatched work back onto `EmbeddedChannel`'s executor rather than sending the response directly on the service-completing thread. No `Thread.sleep()` or guessing worker-pool timing is needed.

The third test proves the **per-Channel** limit; it does not prove server-wide quotas or pool bounds. For shutdown tests, complete/cancel pending futures after closing the channel and assert no late writes or resource leaks occur.

### What EmbeddedChannel Does Not Prove

`EmbeddedChannel` uses an in-memory event loop, not an NIO `Selector` managing many TCP sockets. Integration/load tests are required to evaluate:

- Contention between external-thread business callbacks and real EventLoops.
- Client disconnecting before the service finishes.
- Timeouts, cancellations, and late results.
- Write failures when the peer closes or reads slowly.
- Thousands of concurrent requests/futures and an overloaded bounded executor.
- TLS handshakes, codecs on both sides, and protocol response ordering.
- Graceful shutdown while futures or tasks are still running.

## 13. Anti-Patterns and Alternatives

| Anti-Pattern | Why It Is Dangerous | Alternative |
| --- | --- | --- |
| `future.get()`/`join()` inside `channelRead0` | Blocks EventLoop, can deadlock | Callbacks/listeners and asynchronous completion |
| `CompletableFuture.supplyAsync(...)` without executor | Uncontrolled load on common pool | Application-managed bounded executor |
| `thenApply(heavyWork)` after bridging ChannelFuture | May run on EventLoop | `thenApplyAsync(heavyWork, boundedExecutor)` |
| Business `whenComplete` mutating handler state directly | Callback may be on business thread | `ctx.executor().execute(...)` |
| Using `EventLoop.execute(blockingWork)` to "offload" | Work still runs on EventLoop | Genuinely offload to worker pool / non-blocking API |
| Holding `ByteBuf` from inbound callback into future | Use-after-release or leak | Copy DTO/bytes or deliberate retain/release |
| Cancelling `CompletableFuture` assuming DB rolls back | Cancellation is not transaction rollback | Source deadlines/cancellation and idempotency |
| Calling `orTimeout` directly on a shared future | Affects all shared consumers | Apply timeout to a request-specific dependent stage |
| Ignoring `ChannelFuture.isSuccess()` | Silently drops outbound write errors | Listener checking failure, close/metrics |
| Skipping `channel.isActive()` when result returns | Writes to closed connection | Check lifecycle on EventLoop |
| Unbounded in-flight count and executor queue | Memory exhaustion under traffic spikes | Counters, bounded queues, quotas/backpressure |
| Letting completion callbacks send two responses | Timeout and success race | Single terminal result source, reply once |
| Treating write future success as business ACK | TCP/Netty does not prove remote commit | Correlation IDs + application ACKs |

## 14. Practical Scenario: Gateway Processing Device Commands

A Netty gateway receives commands from 8,000 TCP devices. Each command is length-prefix decoded, requires authentication, persists to storage, and returns an ACK only after storage confirms. Devices may read slowly, reconnect, and pipeline multiple commands.

Sound design:

1. `ChannelPipeline` places `SslHandler` before framing/codecs when TLS is enabled, followed by auth and business handlers. Decoders cap frame sizes so oversized payloads cannot accumulate.
2. The handler receives parsed requests, checks authentication and per-Channel quotas; never runs blocking JDBC on the EventLoop.
3. The storage adapter returns `CompletionStage<StoreResult>` or offloads to a bounded executor. The business service never retains `ChannelHandlerContext`.
4. Completion is dispatched back to `channel.eventLoop().execute(...)` to update session state, check request validity, send the response, and observe `ChannelFuture`.
5. If the client closes before completion, clean up the request registry and avoid writing to the old channel. Do not assume storage "did not write" just because the client timed out; use idempotency keys and a reconciliation policy.
6. For outbound congestion, watch `isWritable()` and throttle producers boundedly; never spawn extra `CompletableFuture`s just to defer pressure.
7. On shutdown, stop accepting, refuse new work, drain/cancel jobs with a deadline, close children, and shut down executors. Never call `sync()/await()` inside the EventLoop.

If the gateway sent an ACK **as soon as the write `ChannelFuture` succeeded** without waiting for storage, the ACK would violate its "durably persisted" meaning. The **I/O** future and the **business** future are two independent contracts; only the business protocol defines when an ACK may be emitted.

### Self-Check Questions

1. **Does `CompletableFuture` guarantee all callbacks run on a separate thread?** No. Non-`Async` callbacks may run on the thread completing the future or the caller attaching the callback.
2. **Does a `ChannelFuture → CompletableFuture` adapter automatically offload heavy work?** No. The listener may complete the future right on the Netty EventLoop.
3. **When do you need `thenApplyAsync(..., executor)`?** When the transformation is CPU-heavy or potentially blocking and must be moved off the EventLoop onto a controlled executor.
4. **Why must business-service completions return to the EventLoop?** To synchronize per-Channel state mutations and serialize response emission cleanly.
5. **How does `Promise.trySuccess` differ from `setSuccess`?** `trySuccess` returns a boolean if already completed earlier, resolving races without throwing double-completion errors.
6. **Does cancelling the wrapper `CompletableFuture` cancel the connection or write operation?** Not automatically. Cancellation propagation must be explicitly designed.
7. **Does `orTimeout` guarantee the database query stops completely?** No. It times out the future; the backend may keep running.
8. **Can a `SimpleChannelInboundHandler<ByteBuf>` keep the buffer until a future completes?** Only if copied or properly retained and symmetrically released; never hold raw auto-released input.
9. **Do multiple in-flight requests guarantee responses arrive in request order?** No if the service completes out of order; use correlation IDs or serialization.
10. **Is a successful write `ChannelFuture` enough to report that a device command committed to storage?** No; an explicit business signal is required.

**Key takeaway:** When integrating Netty Futures/Promises with `CompletableFuture`, make explicit **the completion source**, **the executor running each callback**, **the EventLoop–business worker boundary**, **Channel lifecycle**, **cancellation/timeout rules**, **ByteBuf ownership**, and **load limits**. Use futures to carry asynchronous outcomes—never to hide blocking, race conditions, or missing end-to-end confirmation.
