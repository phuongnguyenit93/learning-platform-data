# Never Use ThreadLocal as Persistent Connection State in Netty

> **Chapter:** Business Tasks  
> **Module:** RUNTIME_NETWORK_ENGINE_NETTY  
> **Scope:** Designing state per connection (`Channel`), per request, and per asynchronous task when building Netty clients/servers. Directly connects `EventLoop`, pipeline handlers, business executors, `ByteBuf`, reference counting, backpressure, and `EmbeddedChannel` testing.

## 1. Learning objectives

After this lesson, you can:

1. Explain the difference among **thread scope**, **Channel scope**, and **request scope**.
2. Prove why `ThreadLocal<T>` and `FastThreadLocal<T>` **are not places to store persistent state for a Netty connection**.
3. Identify risks of mixing sessions, user identities, tracing contexts, or buffers across clients when threads are reused.
4. Choose among `Channel.attr(AttributeKey<T>)`, per-Channel handler fields, and immutable request contexts.
5. Offload business tasks to executors while propagating context properly, preserving `ByteBuf` lifetimes, and never blocking the `EventLoop`.
6. Use `ThreadLocal`/MDC appropriately for **temporary per-callback data** cleaned up in `finally`.
7. Write tests proving two Channels sharing one thread maintain independent state and leak zero context.

## 2. Common misconception: one connection equals one thread

In traditional blocking socket programming, developers sometimes dedicate one thread per connection. That easily leads to assuming "thread state is connection state."

**Netty does not operate on a thread-per-Channel model.** One `EventLoop` can serve many `Channel`s. Once registered, a Channel is typically bound to one EventLoop for its registered lifetime, yet multiple Channels share **the same EventLoop thread**. When work is offloaded to an executor, tasks can also run on threads different from the I/O thread.

```mermaid
flowchart TD
    A[Channel A] --> E[EventLoop-1 / Thread T1]
    B[Channel B] --> E
    C[Channel C] --> E
    D[Channel D] --> F[EventLoop-2 / Thread T2]
    E --> H[Handlers + callbacks of A/B/C]
    H --> W[Business executor / Threads T3, T4...]
```

Example of a valid execution sequence:

```text
Thread T1, EventLoop-1:
    channelRead(Channel A)  -> process data A
    channelRead(Channel B)  -> process data B
    channelRead(Channel A)  -> process next data A

Thread T3, business worker:
    compute for request A

Thread T4, business worker:
    compute for request B
```

T1's `ThreadLocal` has **one value slot per `ThreadLocal` variable** on T1. It does not create separate slots for A and B. Conversely, a request A moving from T1 to T3 does not automatically carry `ThreadLocal` values from T1 to T3.

## 3. What does ThreadLocal actually store?

`ThreadLocal<T>` binds data to the **currently executing thread**, not to a socket, Channel, or request. When calling:

```java
private static final ThreadLocal<String> CURRENT_CONNECTION =
    new ThreadLocal<>();

CURRENT_CONNECTION.set("A");
String current = CURRENT_CONNECTION.get();
CURRENT_CONNECTION.remove();
```

This means:

- `set("A")` writes the value into **the current thread's** `ThreadLocal` slot.
- `get()` reads **the current thread's** value without knowing which Channel is active.
- `remove()` clears the `ThreadLocal` binding from the current thread; it does not close any Channel or delete any system-wide session.
- Two threads hold separate values; **two Channels on the same thread see the exact same value** when accessing the same `ThreadLocal` variable.

`InheritableThreadLocal` only copies values when spawning child threads per JVM rules; it is not a reliable context-propagation mechanism for pooled, reused threads. Netty's `FastThreadLocal` optimizes certain thread-local lookups, yet remains **thread-scoped**, not Channel-scoped.

### 3.1. Scope comparison table

| Scope | Owning unit | Typical lifetime | Appropriate tool |
| --- | --- | --- | --- |
| Thread | Thread executing callbacks/tasks | May serve many Channels and tasks | `ThreadLocal` for temporary data or thread-local caches |
| Connection | A specific `Channel` | From creation/pipeline attach until close/removal | `Channel.attr`, per-Channel handler fields |
| Request | One business message/request | Receive request → process → return result/timeout | Explicitly passed `RequestContext` |
| Business user session | Login session identity, possibly across reconnects | May outlive or be shorter than one Channel | Session store/token with proper access checks |
| Process/application | Entire server instance | Startup to shutdown | Service singletons, synchronized shared caches, configuration |

**One connection is not always one user session.** A user can open multiple WebSocket connections; a connection may re-authenticate or disconnect and reconnect. Avoid treating authentication state as a bare "username" lacking verification, expiration, and revocation rules.

## 4. Buggy example: ThreadLocal mixes state between two connections

Suppose a handler counts messages received from **each** client, but uses `ThreadLocal<Integer>`:

```java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;

final class WrongCounterHandler
        extends SimpleChannelInboundHandler<String> {

    private static final ThreadLocal<Integer> COUNT =
        ThreadLocal.withInitial(() -> 0);

    @Override
    protected void channelRead0(ChannelHandlerContext ctx, String message) {
        int next = COUNT.get() + 1;
        COUNT.set(next);
        ctx.writeAndFlush("seen=" + next);
    }
}
```

If Channels A and B share the same EventLoop thread:

```text
A sends "hello": COUNT(T1) goes 0 -> 1 → A sees seen=1
B sends "world": COUNT(T1) goes 1 -> 2 → B sees seen=2
A sends "again": COUNT(T1) goes 2 -> 3 → A sees seen=3
```

The correct per-connection results should be **A: 1, then 2; B: 1**. Instead, the handler counted per **thread**.

If the misused data is not just a counter, but `userId`, permissions, or tenant, the outcome becomes **cross-client context contamination**, leading to broken access control or misattributed audit logs.

### 4.1. Why does calling remove() after each message fail to fix this?

If `COUNT.remove()` runs in `finally` at the end of every `channelRead0()`, the data is wiped **after each callback**. You can no longer count consecutive messages for **the same Channel**.

- Without `remove()`: values leak and get reused for another client on the same thread.
- With `remove()` per callback: the client's own multi-message state disappears.

This proves **the storage location has the wrong scope**. The solution is not "cleaning `ThreadLocal` more cleverly," but moving state to something that actually represents the connection.

## 5. Solution 1: Channel.attr for per-connection state

Netty provides `Channel.attr(AttributeKey<T>)` to attach typed data to a `Channel`. If A and B are distinct Channels, they have **two independent attribute maps**, even when running on the same EventLoop.

```java
import io.netty.util.AttributeKey;

static final AttributeKey<ConnectionState> CONNECTION_STATE =
    AttributeKey.valueOf("example.netty.connection-state");
```

Important rules:

- Declare `AttributeKey` **stably**, typically `static final`. Never generate random key names on every callback.
- `ctx.channel().attr(KEY).get()` reads the object belonging to the current Channel.
- `setIfAbsent(...)` helps avoid overwriting state already attached by another handler.
- The attribute container supports thread-safe reference operations per Netty's API; **mutable objects stored inside are not automatically thread-safe**.
- On Channel close or handler removal, clean up resources held in state and drop unnecessary references.

### 5.1. Complete example: per-Channel counter

```java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.util.AttributeKey;

import java.util.UUID;

final class ConnectionCounterHandler
        extends SimpleChannelInboundHandler<String> {

    private static final AttributeKey<ConnectionState> STATE =
        AttributeKey.valueOf("lesson.connection-counter-state");

    static final class ConnectionState {
        final String connectionId = UUID.randomUUID().toString();
        int receivedMessages; // Accessed only on Channel's EventLoop
    }

    @Override
    public void handlerAdded(ChannelHandlerContext ctx) {
        ConnectionState previous = ctx.channel().attr(STATE)
            .setIfAbsent(new ConnectionState());
        if (previous != null) {
            throw new IllegalStateException("Connection state already present");
        }
    }

    @Override
    protected void channelRead0(ChannelHandlerContext ctx, String message) {
        ConnectionState state = ctx.channel().attr(STATE).get();
        if (state == null) {
            ctx.close();
            return;
        }

        state.receivedMessages++;
        ctx.writeAndFlush("seen=" + state.receivedMessages);
    }

    @Override
    public void channelInactive(ChannelHandlerContext ctx) throws Exception {
        ctx.channel().attr(STATE).set(null);
        ctx.fireChannelInactive();
    }

    @Override
    public void handlerRemoved(ChannelHandlerContext ctx) {
        ctx.channel().attr(STATE).set(null);
    }
}
```

In this example, `handlerAdded` creates state when the handler joins the pipeline. This also handles cases where a handler is added **after the Channel is already active**, such as post-handshake. Do not rely exclusively on `channelActive()` if handlers may be installed later.

Each Channel holds one `ConnectionState`. The handler increments `receivedMessages` on the Channel's EventLoop; after `channelInactive` or `handlerRemoved`, the attribute reference is cleared. If state holds resources such as retained `ByteBuf`s, file handles, or subscriptions, **close/release them** before clearing the reference.

This snippet covers the core logic; running over real TCP requires a pipeline with framing and byte-to-`String` codecs. In `EmbeddedChannel`, you can feed `String` directly into the handler to test state.

### 5.2. AttributeKey is not an unbounded data map

Never use `Channel.attr` to store every received request or an unbounded list of `ByteBuf`s. Attributes only identify **the proper owner**; memory/backpressure bounds remain the application's responsibility.

Connection state should be small, such as:

- Connection ID and creation timestamp.
- Post-authentication metadata such as verified principal/tenant, version, or validated permissions.
- Bounded pending request / pending byte counters.
- Protocol/handshake/subscription state.
- References to resources needing cleanup, with clear lifecycles.

If you need long-lived caches with substantial data, store them in a dedicated component with bounds and expiration policies rather than attaching them to each Channel.

## 6. Solution 2: fields in a per-Channel handler instance

If state serves **only a single handler**, storing it directly in handler fields is also a clean design:

```java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;

final class StatefulCounterHandler
        extends SimpleChannelInboundHandler<String> {

    private int receivedMessages;

    @Override
    protected void channelRead0(ChannelHandlerContext ctx, String msg) {
        receivedMessages++;
        ctx.writeAndFlush("seen=" + receivedMessages);
    }
}
```

Provided **each Channel gets its own instance**:

```java
// Inside ChannelInitializer.initChannel(...)
pipeline.addLast(new StatefulCounterHandler());
```

Each instance owns its own `receivedMessages` field. This fits well when state does not need to be shared with other handlers.

**Never mark a handler with per-connection mutable state as `@Sharable`.** A mutable instance shared across Channels causes the exact same cross-connection corruption bug, even without using `ThreadLocal` at all. Conversely, a genuinely stateless handler can be shared if designed strictly according to Netty rules.

### 6.1. Channel attribute or handler field?

| Criterion | `Channel.attr` | Per-Channel handler field |
| --- | --- | --- |
| Multiple handlers on same Channel need state | More convenient | Requires custom references/coordination |
| State private to one handler | Usable | Very suitable |
| Avoiding shared mutable instances | Must still tie state to right Channel | Create a new handler per Channel |
| Cleanup | Clear attribute, release state resources | Clean up in `channelInactive`/`handlerRemoved` |
| Access from worker threads | Needs synchronization or snapshot/return to EventLoop | Also needs synchronization or snapshot/return to EventLoop |
| Large state, unbounded queues | Unsuitable | Unsuitable |

Both options avoid thread scope. Neither **automatically makes data safe when multiple threads mutate it simultaneously**: enforce a single owning executor/EventLoop or use proper synchronization primitives.

## 7. Solution 3: passing RequestContext explicitly across async boundaries

Business work can leave the EventLoop to run on a `ThreadPoolExecutor`, DB client, or async pipeline. At that point, **request** state should be encapsulated in an explicit object and **passed as an argument**.

Example request derived from an active Channel, carrying a connection ID and request ID:

```java
final class RequestContext {
    final String connectionId;
    final String requestId;
    final String command;

    RequestContext(String connectionId, String requestId, String command) {
        this.connectionId = connectionId;
        this.requestId = requestId;
        this.command = command;
    }
}
```

Create the snapshot on the EventLoop:

```java
ConnectionState state = ctx.channel().attr(STATE).get();

// Generate an application-controlled requestId; command has already been
// parsed, validated, and size-bounded before invoking the worker.
RequestContext request = new RequestContext(
    state.connectionId,
    requestId,
    command
);

businessExecutor.execute(() -> service.process(request));
```

This snippet illustrates **context passing**, omitting quota/rejection. In production, bound task counts before submitting, set timeouts, manage results, and marshal Channel state updates back to the right EventLoop.

`final` fields prevent reassigning references after construction; if fields hold mutable objects, create an immutable snapshot or guarantee clear ownership. Avoid putting `ChannelHandlerContext`, `ByteBuf`, or mutable session objects directly into request context for workers to mutate arbitrarily.

### 7.1. Why not rely on ThreadLocal inside CompletableFuture?

`CompletableFuture.supplyAsync(...)` can run on a pool thread. `thenApply`/`whenComplete` stages with or without the `Async` suffix also depend on registration timing and completing threads. **Never assume** an entire async chain executes on the initial EventLoop.

Wrong example:

```java
static final ThreadLocal<String> USER = new ThreadLocal<>();

void handle(String input) {
    USER.set("alice"); // Currently on EventLoop
    CompletableFuture.supplyAsync(() -> USER.get())
        .thenAccept(user -> useUser(user)); // user may be null/wrong
}
```

If the pool thread previously ran another request and forgot to clean its `ThreadLocal`, `USER.get()` can even return **another user's** data. Passing context as a task parameter is unambiguous:

```java
String verifiedUserId = /* obtained from authenticated state */;
CompletableFuture.supplyAsync(
    () -> service.loadProfile(verifiedUserId),
    businessExecutor
);
```

Note: authentication results must be verified through the application's security checks; passing a `verifiedUserId` string does not create or extend authorization. If permissions can be revoked mid-flight, define when to re-validate.

## 8. Integrated example: offloading business work without leaking state to workers

The following pattern offloads business work via a bounded executor and posts results back to the Channel. Assume a per-Channel `ConnectionState` exists and a parser produces valid `requestId` and `command`.

### 8.1. Bounded executor and quota

```java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.Semaphore;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

final class BusinessDispatcher {
    // Example: 4 running tasks and at most 28 waiting tasks.
    private final ThreadPoolExecutor workers = new ThreadPoolExecutor(
        4, 4, 0L, TimeUnit.MILLISECONDS,
        new ArrayBlockingQueue<>(28),
        new ThreadPoolExecutor.AbortPolicy()
    );

    // Includes tasks waiting for completion callback on EventLoop.
    private final Semaphore inFlight = new Semaphore(32);

    boolean tryReserve() {
        return inFlight.tryAcquire(); // Does not block EventLoop
    }

    void execute(Runnable task) throws RejectedExecutionException {
        workers.execute(task);
    }

    void release() {
        inFlight.release();
    }

    void shutdown() {
        workers.shutdown();
    }
}
```

Key rule: **enforce quota before scheduling**. Checking queue size only after submitting lets tasks pile up. Each Channel also needs its own quota so one client cannot consume all 32 server-wide slots; the quota above bounds service-wide **task count**, not payload bytes or pending outbound writes.

### 8.2. Handing back results and updating state on EventLoop

```java
import io.netty.channel.ChannelHandlerContext;
import java.util.concurrent.RejectedExecutionException;

void submitBusinessWork(
        ChannelHandlerContext ctx,
        BusinessDispatcher dispatcher,
        RequestContext request,
        BusinessService service) {

    if (!dispatcher.tryReserve()) {
        rejectBusy(ctx);
        return;
    }

    try {
        dispatcher.execute(() -> {
            String result;
            try {
                result = service.process(request);
            } catch (Exception failure) {
                result = "ERROR";
            }

            final String safeResult = result;
            boolean callbackScheduled = false;
            try {
                ctx.executor().execute(() -> {
                    try {
                        if (ctx.channel().isActive()) {
                            // Mutate Channel state only on EventLoop.
                            ctx.writeAndFlush(
                                request.requestId + "|" + safeResult + "\n");
                        }
                    } finally {
                        dispatcher.release();
                    }
                });
                callbackScheduled = true;
            } finally {
                if (!callbackScheduled) {
                    // EventLoop closing / no longer accepting callbacks.
                    dispatcher.release();
                    ctx.close();
                }
            }
        });
    } catch (RejectedExecutionException rejected) {
        dispatcher.release();
        rejectBusy(ctx);
    }
}

// BusinessService is an application-implemented interface;
// service.process(...) receives only an explicit RequestContext.
// rejectBusy(...) must be non-blocking with a clear policy.
```

The example holds the quota until the EventLoop callback finishes, preventing finished tasks from **piling up in the EventLoop queue** after releasing quota prematurely.

**Pattern limitations:** no per-Channel limit yet, no deadline/cancellation, does not catch every fatal worker error, and does not throttle slow-reading clients. Production code needs controlled exception/shutdown handling, releasing quota once on every branch. When tasks on the same Channel run in parallel, completions may finish **out of receive order**; use `requestId` or an appropriate reordering mechanism.

### 8.3. Do not share mutable ConnectionState across threads

Suppose `ConnectionState` has `pendingRequests`, `lastSeenAt`, and `authenticatedPrincipal`. If workers touch it directly:

```java
// Avoid: worker may run off the EventLoop and mutate state
// while EventLoop reads/writes the same object.
workers.execute(() -> {
    state.pendingRequests--;
    state.lastSeenAt = System.nanoTime();
});
```

That risks data races and inconsistency. The proper approach is:

- Workers process an immutable `RequestContext`.
- Callbacks return to `ctx.executor()` to decrement `pendingRequests`, update Channel state, and send responses.
- If concurrent multi-thread access is genuinely required, define explicit synchronization/atomics and lifecycles; **`AttributeKey` does not synchronize fields inside the stored state object**.

## 9. Where ThreadLocal still belongs: temporary per-callback context

`ThreadLocal` is not an inherently "bad" API. It suits data tied to **a thread** or **a short execution slice**, such as per-thread utilities or MDC attaching request IDs to logs **while a callback runs**.

Essential rules:

1. Set the context immediately before the code that actually needs it.
2. Clear or restore the context immediately afterward via `try/finally`.
3. When switching to another executor, **pass an explicit snapshot** and set local context inside the new callback if needed.
4. Never use MDC/`ThreadLocal` as the source of truth for authentication/authorization or long-lived connection state.

### 9.1. MDC example saving and restoring previous values

Many logging backends implement MDC per thread. To stop new requests from inheriting stale log context:

```java
import org.slf4j.MDC;

void handleWithLogContext(RequestContext request) {
    String previousConnection = MDC.get("connectionId");
    String previousRequest = MDC.get("requestId");

    try {
        MDC.put("connectionId", request.connectionId);
        MDC.put("requestId", request.requestId);

        // Synchronous work inside the current callback.
        doWork();
    } finally {
        restore("connectionId", previousConnection);
        restore("requestId", previousRequest);
    }
}

private static void restore(String key, String previous) {
    if (previous == null) {
        MDC.remove(key);
    } else {
        MDC.put(key, previous);
    }
}
```

Keep `try/finally` around **every execution slice** where you populate MDC. Async callbacks running later on another thread must receive an explicit request context and set MDC for their own duration. `MDC.put(...)` on the EventLoop **does not propagate** to workers automatically.

Never put access tokens, private keys, passwords, or sensitive data into MDC/logs. Logging context is not secure state storage.

### 9.2. Why InheritableThreadLocal and FastThreadLocal do not solve this

| Mechanism | Nature | Suitable as persistent Channel state? |
| --- | --- | --- |
| `ThreadLocal` | Each thread holds one binding | **No** |
| `InheritableThreadLocal` | Inherits on child thread creation | **No**: pools reuse threads, contexts turn stale |
| Netty `FastThreadLocal` | Optimized thread-local for certain Netty threads | **No**: still thread-scoped |
| SLF4J MDC | Usually thread-scoped log context | **No**: short-lived binding with cleanup only |
| `Channel.attr` | State bound to a Channel | **Yes**, with proper lifecycle and thread-safety design |
| Handler instance per Channel | State owned by dedicated handler | **Yes**, if mutable instances are not shared |
| Immutable `RequestContext` | State passed explicitly with tasks | **Yes** for request scope; does not represent connection itself |

## 10. Security: never use ThreadLocal as client identity

In a multi-connection server, wrong state scoping becomes a severe security vulnerability.

Dangerous scenario:

```text
Channel A (user Alice) → EventLoop T1 sets CURRENT_USER = Alice
Channel B (user Bob)   → EventLoop T1 reads CURRENT_USER
                       → receives "Alice" if not reset properly
```

If B's authorization step relies on that value, B's requests are evaluated under the wrong identity.

Sound design:

- After valid authentication, store **clearly scoped principal/session state** on the Channel or session store.
- Each request gets a `RequestContext` built from verified data; never blindly trust a `userId` sent in the payload.
- Re-authenticate per policy when credentials expire, permissions change, or sessions are revoked.
- Never use `remoteAddress` or thread IDs as the sole session key; IPs/ports can change or be reused.
- On disconnect/reconnect, a new Channel gets its own identity/lifecycle; never inherit old objects implicitly.
- Never leave sensitive state in `ThreadLocal` or MDC after a callback finishes.

With WebSocket, one Channel receives many messages over time; with HTTP/2, one connection carries many concurrent streams/requests. **Per-Channel state does not replace per-request/stream state.** Place state at the right protocol layer.

## 11. ByteBuf and connection-owned data

Netty `ByteBuf`s are typically reference-counted. If you store a `ByteBuf` in `Channel.attr` or a handler field past a callback, clearly define ownership.

| Scenario | Rule |
| --- | --- |
| Reading inbound only within `SimpleChannelInboundHandler` callback | Normally auto-released after callback |
| Storing `ByteBuf` for later processing | `retain()` or copy before callback ends |
| Worker needs buffer | Transfer ownership explicitly; release in `finally` including error/cancel |
| State holding multiple buffers | Enforce byte/count quotas and release all on `channelInactive`/`handlerRemoved` |
| Frame/`ByteBuf` handed to outbound via `write()` | Never release a second time once Netty owns it |
| Channel closes while tasks are pending | Cancel/clean up references still owned by application |

Storing in `Channel.attr` only fixes **scope**; it does not handle `ByteBuf` ownership automatically.

### 11.1. Example copying data before offload

```java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;

import java.util.concurrent.Executor;
import java.util.concurrent.RejectedExecutionException;

final class PayloadHandler extends SimpleChannelInboundHandler<ByteBuf> {
    private final Executor boundedExecutor;

    PayloadHandler(Executor boundedExecutor) {
        this.boundedExecutor = boundedExecutor;
    }

    @Override
    protected void channelRead0(ChannelHandlerContext ctx, ByteBuf input) {
        // Assume frame size was already bounded at decoder/admission.
        byte[] snapshot = new byte[input.readableBytes()];
        input.getBytes(input.readerIndex(), snapshot);

        try {
            boundedExecutor.execute(() -> {
                process(snapshot); // No need to retain inbound ByteBuf.
            });
        } catch (RejectedExecutionException rejected) {
            ctx.close(); // Example policy; avoid unbounded task buildup.
        }
    }

    private void process(byte[] bytes) {
        // Business logic. Real systems still require quotas/timeouts.
    }
}
```

A `byte[]` copy frees the worker from the inbound buffer's lifetime, yet still consumes RAM. Cap frame length **before** copying and enforce quotas **before** accepting more workload. If using `retainedDuplicate()` to avoid copying, release exactly once on the worker and on rejection; underlying memory may still be shared.

## 12. Testing with EmbeddedChannel

`EmbeddedChannel` is ideal for exposing state-scoping bugs. Create two Channels running tests on the same test thread and interleave messages.

### 12.1. Testing two independent Channels

```java
import io.netty.channel.embedded.EmbeddedChannel;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class ConnectionStateTest {

    @Test
    void keepsCounterSeparateForEachChannel() {
        EmbeddedChannel a =
            new EmbeddedChannel(new ConnectionCounterHandler());
        EmbeddedChannel b =
            new EmbeddedChannel(new ConnectionCounterHandler());

        try {
            a.writeInbound("A-one");
            b.writeInbound("B-one");
            a.writeInbound("A-two");

            assertEquals("seen=1", a.readOutbound());
            assertEquals("seen=1", b.readOutbound());
            assertEquals("seen=2", a.readOutbound());
        } finally {
            a.finishAndReleaseAll();
            b.finishAndReleaseAll();
        }
    }
}
```

With `ConnectionCounterHandler` using `Channel.attr`, this test demonstrates independent state. Replacing it with `WrongCounterHandler` using `ThreadLocal` causes B to receive `seen=2` and A to receive `seen=3` on the shared test thread.

For production, add integration tests with multiple Channels registered on the same EventLoop and separate tests where business work offloads to a real executor.

### 12.2. Recommended test matrix

| Scenario | What to verify |
| --- | --- |
| Two Channels on same EventLoop | State does not mix |
| One Channel receives multiple messages | State persists properly across callbacks of that Channel |
| Handler added after handshake | State initializes even though `channelActive()` already fired |
| Two workers handle two requests from same Channel | Does not rely on EventLoop `ThreadLocal`; request context matches |
| Worker reused for another user | No stale MDC/`ThreadLocal` from previous request |
| Channel closes while task runs | No write to old Channel; state and quota cleaned up |
| Handler removed before Channel closes | Cleanup runs properly |
| Request context holds mutable objects | Snapshot or valid synchronization used |
| `ByteBuf` retained past callback | No use-after-release, no leaks |
| Executor pool full | EventLoop not blocked, tasks not queued unboundedly |
| WebSocket reconnect | New Channel gets new state; business session handled separately |
| Out-of-order task completion | Correlation ID / ordering policy works |

To test asynchronous tasks with `EmbeddedChannel`, coordinate worker completion using bounded latches/futures and run pending channel tasks deterministically. Never rely on arbitrary `Thread.sleep()` or assume callbacks finish immediately.

## 13. Common mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Storing `userId` in `ThreadLocal` inside `channelActive()` | Multiple Channels on same thread read wrong user | Store state in `Channel.attr` or dedicated handler |
| Setting `ThreadLocal` without `remove()` | Context lingers on reused threads | Restore in `finally` for temporary contexts |
| Calling `remove()` after each callback to "keep session clean" | Loses connection's own multi-message state | Use storage with the right scope |
| Switching `ThreadLocal` to `FastThreadLocal` | Does not fix wrong scope | Still use Channel/request state |
| Using `InheritableThreadLocal` to pass requests to pools | Values do not follow tasks; easily stale | Pass `RequestContext` explicitly |
| Attaching one mutable handler instance to multiple Channels | Client states mix | One handler instance per Channel |
| Treating `Channel.attr` as automatically thread-safe for inner objects | Data races on mutable fields | Keep EventLoop owner or synchronize |
| Worker reads/mutates state directly | Races with EventLoop, ambiguous lifecycle | Snapshot input; marshal callback to EventLoop |
| Passing raw `ByteBuf` to worker without retain/copy | Use-after-release | Copy or proper `retain`/`release` |
| Storing unbounded requests/responses in attributes | Growing heap/direct memory | Byte/count quotas, backpressure |
| Treating MDC as authorization source | Authorization depends on easily tainted context | Verified principal per Channel/request |
| Failing to clean up on disconnect | Retained references and subscriptions linger | Clean up in Channel/handler lifecycle |
| Starting async tasks without queue limits | Huge backlogs despite proper Channel state | Bounded executors and admission quotas |

## 14. Process for designing properly scoped state

1. **Identify who owns the state:** a thread, a connection, a user session, a request, or the entire application.
2. **Choose the owner:** `Channel.attr`/handler instance for connections; immutable objects for requests; dedicated store for long-lived sessions.
3. **Define which thread may mutate:** typically mutate connection state only on the Channel's EventLoop.
4. **Separate on offload:** snapshot needed info and pass as parameters; never rely on `ThreadLocal` auto-propagating to workers.
5. **Bound resources:** byte/count/in-flight/timeout limits for every queue or buffer that can accumulate.
6. **Design lifecycle:** `handlerAdded`, handshake, `channelInactive`, `handlerRemoved`, disconnect/reconnect, and shutdown.
7. **Clean temporary context:** restore MDC/`ThreadLocal` in `finally`; keep sensitive data out of logs.
8. **Test interleaved execution:** multiple Channels sharing an EventLoop, executors reusing threads, out-of-order task completion, and mid-flight disconnects.

## 15. Self-check questions

1. Why can two Channels on the same EventLoop read the exact same `ThreadLocal` value?
2. Does calling `ThreadLocal.remove()` at the end of `channelRead0()` preserve multi-message connection state?
3. If a handler is added after the WebSocket handshake completes, why might `handlerAdded()` initialize state more reliably than `channelActive()` alone?
4. When should you choose `Channel.attr` versus a field in a per-Channel handler instance?
5. Does an `AttributeKey<ConnectionState>` guarantee all fields inside `ConnectionState` are safe when mutated by a worker thread?
6. Why do `InheritableThreadLocal` and `FastThreadLocal` fail to provide per-connection state?
7. What context should be passed into `CompletableFuture.supplyAsync(...)` to avoid losing or leaking identity?
8. Why must MDC be restored in `finally` even though the EventLoop thread never terminates?
9. When a worker needs a `ByteBuf` after `channelRead0()`, what ownership choices must be made?
10. In an application using HTTP/2 multiplexing, can all requests on one Channel be treated as a single request?
11. How do you write an `EmbeddedChannel` test that exposes a `ThreadLocal` scoping bug?
12. When a client reconnects, should the old Channel's state be reused verbatim for the new Channel?

## 16. References

- **Netty 4.1 API:** `Channel`, `Channel.attr(AttributeKey)`, `AttributeKey`, `ChannelHandlerContext`, `ChannelInitializer`, `EventLoop`.
- **Netty 4.1 API:** `ChannelInboundHandlerAdapter`, `SimpleChannelInboundHandler`, `EmbeddedChannel`, `ByteBuf` and reference counting.
- **Netty utility API:** `FastThreadLocal`; distinguish thread-scoped optimization from connection state.
- **Java SE:** `ThreadLocal`, `InheritableThreadLocal`, `CompletableFuture`, `Executor`, `ThreadPoolExecutor`.
- **SLF4J:** `MDC`, scoping log context within an execution slice and cleaning up per lifecycle.

> **Remember:** `ThreadLocal` answers **"which thread is running?"**, not **"which Channel or request is being served?"**. In Netty, place long-lived state in its rightful owner and pass context explicitly across asynchronous boundaries.
