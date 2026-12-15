# Java 7 — Asynchronous Network Channels: AsynchronousChannelGroup and Callback Execution Threads

## 1. Lesson Objectives

`AsynchronousChannelGroup` is the NIO.2 component used to **group asynchronous network channels so they share I/O processing resources and completion handlers**. It is not merely a label for a set of sockets; a group owns an associated **thread pool**, callback dispatch rules, and its own shutdown/termination lifecycle.

When writing servers with `AsynchronousServerSocketChannel` and `AsynchronousSocketChannel`, developers often get confused:

- On **which thread** does `CompletionHandler.completed(...)` run? Is it the thread that called `read` or `accept`?
- If a group is configured with **2 threads**, does that limit the server to 2 connections maximum?
- Why can a callback complete "immediately," and when does **inline execution** happen?
- How do executor ownership and shutdown policies differ across `withFixedThreadPool`, `withCachedThreadPool`, and `withThreadPool`?
- Does `group.shutdown()` **close sockets immediately**? How do `isShutdown()` and `isTerminated()` differ?
- Why shouldn't you call `Future.get()`, `Thread.sleep()`, or slow DB queries directly inside a handler?
- Which group does a socket accepted from a listener belong to?
- What happens by default when opening a channel without specifying a group?

This lesson moves from the official Java NIO.2 contract, through runnable examples on **Java 17+**, to thread-pool and shutdown design for real applications. The API has existed since **Java 7** and remains in use in Java SE 17+; no internal classes or obsolete knowledge are used.

## 2. What AsynchronousChannelGroup Is — and Is Not

According to Java SE 17, `AsynchronousChannelGroup` is a **grouping of asynchronous channels for the purpose of resource sharing**. A group encapsulates the mechanisms to:

1. Process **I/O events** from channels bound to the group.
2. Dispatch results to the `CompletionHandler`s of asynchronous operations.
3. Run auxiliary tasks needed to implement asynchronous I/O.
4. Manage a **thread pool** and that pool's lifecycle via the group.

Logical diagram:

```text
AsynchronousChannelGroup
├── Thread pool: aio-worker-1, aio-worker-2, ...
│   ├── processes provider I/O events
│   ├── dispatches CompletionHandler.completed/failed
│   └── runs supporting asynchronous I/O tasks
│
├── AsynchronousServerSocketChannel (listener)
│   └── accept() ─► callback receives connected child
│                      │
│                      ▼
│                AsynchronousSocketChannel (accepted child, same group)
│                    ├── read()  ─► callback
│                    └── write() ─► callback
│
└── AsynchronousSocketChannel (outbound client)
    └── connect() ─► callback
```

**It is NOT**:

- A list of sockets with a "get all members" API: `AsynchronousChannelGroup` exposes no public collection to iterate over every channel.
- A thread-per-connection executor: one group can manage **far more channels than pooled threads**.
- A unit guaranteeing each connection is always handled by **the same fixed thread** (*thread affinity*); Java only guarantees the callback runs on **a thread from the group's pool**.
- A business-level HTTP/TCP request scheduler: the group manages I/O/callbacks, while parsing, rate limiting, databases, and business requests require a separate orchestration layer.
- An `AutoCloseable` object: a group has `shutdown()`, `shutdownNow()`, and `awaitTermination()`, **not** `close()` in the Java SE 17 API.

## 3. Classes and Relationships to Remember

| API | Role | Key Point |
| --- | --- | --- |
| `AsynchronousChannelGroup` | Shares I/O mechanisms and thread pool; manages shutdown | There is a default group and custom-created groups |
| `AsynchronousServerSocketChannel.open(group)` | Creates a listener bound to the group | Must call `bind(...)` before `accept` |
| `AsynchronousSocketChannel.open(group)` | Creates a client socket bound to the group | New socket is not yet connected |
| `AsynchronousServerSocketChannel.accept(...)` | Accepts a connection via Future/handler | Accepted channel belongs to the **same group** as the listener |
| `AsynchronousSocketChannel.connect/read/write(...)` | Socket asynchronous I/O | Completion via Future/handler |
| `CompletionHandler<V,A>` | Consumes operation success/failure | Callback runs on the group pool |
| `AsynchronousChannelProvider` | Provider creating groups and channels | Must match the group |
| `ThreadFactory` | Creates pooled threads; name/daemon/exception policy | Do not use thread names as request IDs |
| `ExecutorService` | Executor that may be handed to a group | Do not shut down separately while group is alive |
| `ShutdownChannelGroupException` | Cannot bind new channel to a shut-down group | Distinct from closing an existing channel |

**Scope of groups in this lesson:** asynchronous network channels, specifically TCP. `AsynchronousFileChannel` has its own `open(Path, Set, ExecutorService, FileAttribute...)` overload; never pass an `AsynchronousChannelGroup` to `AsynchronousFileChannel.open` as with sockets. Do not conflate the two APIs just because both share the `"Asynchronous"` prefix.

## 4. Creating a Group: Fixed, Elastic, and Custom Pools

Java SE 17 provides three important factory methods:

```java
AsynchronousChannelGroup.withFixedThreadPool(
    int nThreads, ThreadFactory threadFactory);

AsynchronousChannelGroup.withCachedThreadPool(
    ExecutorService executor, int initialSize);

AsynchronousChannelGroup.withThreadPool(
    ExecutorService executor);
```

These are **simplified signatures for reading the API**, not standalone runnable calls. All three can throw `IOException` if group creation fails; invalid arguments can throw exceptions like `IllegalArgumentException`.

### 4.1. withFixedThreadPool: Bounded Pooled Threads for Group Work

```java
ThreadFactory threads = Executors.defaultThreadFactory();
AsynchronousChannelGroup group =
        AsynchronousChannelGroup.withFixedThreadPool(2, threads);
```

This is an **in-method** Java 17+ snippet requiring NIO/concurrent imports and `IOException` handling. `2` is the maximum number of **active threads processing group tasks at a time** per factory contract, **not** a limit of 2 sockets and not "one thread per socket."

With a fixed group, choose the size based on I/O load, callback duration, scalability, and benchmarks. Long-blocking callbacks occupying both threads can delay handling for many other channels.

`withFixedThreadPool(0, factory)` is invalid and throws `IllegalArgumentException`.

### 4.2. withCachedThreadPool: Executor That Can Create Threads as Needed

```java
ExecutorService executor = Executors.newCachedThreadPool();
AsynchronousChannelGroup group =
        AsynchronousChannelGroup.withCachedThreadPool(executor, 0);
```

This is an in-method snippet. `initialSize` may be used by the provider as a **hint** for the initial number of tasks, not a cap on threads or channels. A negative value lets the provider pick an implementation default; `0` is a valid hint.

**Critical point:** the executor passed here is intended for the group's **exclusive** use. When the group terminates, the group shuts down the executor per contract. Calling `executor.shutdown()` externally while the group is still alive leads to **unspecified behavior**. If you need to share an executor with business workers, do not hand it to a group while expecting other subsystems to manage its shutdown.

### 4.3. withThreadPool: User-Supplied Executor

```java
ExecutorService executor = Executors.newFixedThreadPool(4);
AsynchronousChannelGroup group =
        AsynchronousChannelGroup.withThreadPool(executor);
```

This is an in-method snippet; it does not leave `executor` as an "independent" pool that the caller can shut down arbitrarily. The group is permitted to use the executor to dispatch completion events and manage shutting down the executor when the group terminates.

The Java SE 17 Javadoc urges caution when configuring this: the executor **should support direct handoff or unbounded queuing**; the thread calling `execute` **must not run the task inline directly at the call site** (*a caller-runs executor* is an inappropriate design here). Providers may impose additional constraints.

**Do not blindly supply a bounded `ThreadPoolExecutor` with `CallerRunsPolicy`** to a group without checking the contract/provider. If business-layer backpressure is needed, bound **pending requests/bytes** at the application layer; never make the group pool reject tasks needed to dispatch I/O completions.

### 4.4. Which Factory Should You Choose?

| Creation Method | Pool Ownership | Key Characteristics | What to Avoid |
| --- | --- | --- | --- |
| `withFixedThreadPool(n, factory)` | Group creates/manages pool via `ThreadFactory` | Caps threads processing group tasks | Slow callbacks stalling the pool |
| `withCachedThreadPool(executor, initialSize)` | Externally supplied executor, yet **dedicated to group**; group shuts it down | Can spawn threads on demand; `initialSize` is a hint | Shutting down executor externally |
| `withThreadPool(executor)` | Executor dedicated to group; group shuts it down | Custom executor matching contract | `CallerRunsPolicy`, incompatible queues, shared ownership |
| Default, no group passed | JVM manages default group | No need to choose a pool manually | Treating default group as one service's private pool |

There is no single optimal choice for every application. Choose based on latency, workload, socket count, callback duration, memory, shutdown semantics, and real testing.

## 5. The Default Group (System-Wide Default Group)

The following calls use the **default group**:

```java
AsynchronousSocketChannel client =
        AsynchronousSocketChannel.open();

AsynchronousServerSocketChannel listener =
        AsynchronousServerSocketChannel.open();
```

Equivalent to calling the overload with `null` group per Javadoc:

```java
AsynchronousSocketChannel.open((AsynchronousChannelGroup) null);
AsynchronousServerSocketChannel.open((AsynchronousChannelGroup) null);
```

These are in-method snippets; channels must be closed properly according to lifecycle. The JVM maintains the **default group** for asynchronous channels not bound to a specific group.

### 5.1. Should You Always Create a Custom Group?

Not required. For small programs, the default group is simple. For services needing to:

- Explicitly pick a thread factory / thread naming for observability.
- Isolate one subsystem's I/O load from another.
- Coordinate shutdown and await termination for a specific subsystem.
- Track pool thread count and callback latency.
- Tune thread count to a workload.

... an **application-owned group** may be a better fit.

Never create a separate group **per request**: thread pool and resource setup/teardown are expensive, and lifecycles become hard to control. Typically create a group per application/server component and bind many channels to it.

### 5.2. System Properties of the Default Group

Java SE 17 documents two standard properties:

- `java.nio.channels.DefaultThreadPool.threadFactory`: fully qualified class name of the `ThreadFactory` used for the default group; the class must be loadable/instantiable per JVM rules.
- `java.nio.channels.DefaultThreadPool.initialSize`: integer used as the `initialSize` hint for the default group, following `withCachedThreadPool` semantics.

If the default group's thread factory is not configured, the default group's pooled threads are **daemon threads** per Java SE 17. This is current configuration knowledge, yet it **does not** guarantee the default pool has exactly `N` threads, nor are daemon threads an excuse to skip closing sockets.

Do not depend on undocumented properties or internal implementation details to guess exact callback scheduling. Neither property turns the default group into a custom group on which you can call `shutdown()` via a public API reference.

## 6. How to Bind Channels to a Group

To create network async channels in a group:

```java
AsynchronousChannelGroup group =
        AsynchronousChannelGroup.withFixedThreadPool(
                2, Executors.defaultThreadFactory());

try (AsynchronousServerSocketChannel server =
        AsynchronousServerSocketChannel.open(group);
     AsynchronousSocketChannel client =
        AsynchronousSocketChannel.open(group)) {
    // server.bind(...), client.connect(...), accept/read/write...
} finally {
    group.shutdown();
    group.awaitTermination(5, TimeUnit.SECONDS);
}
```

This is an **in-method** snippet needing `IOException` and `InterruptedException` handling, and I/O/shutdown errors can arise. In real code, `server` must `bind` and `client` must `connect` before read/write; if `awaitTermination` returns false, a fallback policy is needed. A complete demo with callbacks and deterministic output appears in Section 11.

`AsynchronousSocketChannel.open(group)` asks the **provider that created the group** to open a new channel. If the group has already shut down, the call throws `ShutdownChannelGroupException`.

### 6.1. Which Group Does an Accepted Socket Belong To?

An important rule in the `AsynchronousServerSocketChannel.accept(...)` Javadoc: an `AsynchronousSocketChannel` returned by **accept** is bound to the **same `AsynchronousChannelGroup` as the listener**.

```text
Group G
  │
  ├── server = AsynchronousServerSocketChannel.open(G)
  │       │
  │       └── accept completes
  │                 │
  │                 └── acceptedSocket ∈ G
  │                        └── read/write completions on pool G
  │
  └── client = AsynchronousSocketChannel.open(G)
          └── connect completion on pool G
```

Consequently, read/write callbacks for the accepted socket are dispatched via the listener's group. Do not assume you need to manually call `AsynchronousSocketChannel.open(G)` after accepting; `accept` already created the connected channel.

### 6.2. A Group Is Not a "Client Session ID"

A group only manages shared resource mechanics. To identify which request/session a callback belongs to, use:

- The `CompletionHandler` attachment.
- A session object holding the socket, buffers, decoder, and outbound queue.
- An application-layer connection/request ID.
- Structured log fields and explicitly propagated tracing context.

Never use `Thread.currentThread().getName()` as a connection ID. The same pooled thread can execute callbacks for **multiple sockets**, and a single socket can receive callbacks across **different pooled threads** over time.

## 7. Official Guarantee: Which Thread Runs Callbacks?

The `AsynchronousChannelGroup` Javadoc under **Threading** states:

**The completion handler for an I/O operation on a channel in a group is guaranteed to be executed by one of the pooled threads of that group.**

This implies:

1. A callback **does not have to** run on the thread that called `read/accept/connect/write`.
2. A callback may run on any eligible thread in the group's pool.
3. There is no **fixed thread affinity** between a connection and a worker.
4. The caller can set thread names via `ThreadFactory` to identify workers in logs/metrics.
5. The provider may use pooled threads for work other than callbacks, such as I/O event handling.
6. Java does not promise all callbacks execute simultaneously if the thread pool is saturated.

### 7.1. Important Exception: Inline Callbacks Inside the Group Pool

If **an operation completes immediately** and **the initiating thread is already a pooled thread of the same group**, the handler **may** be invoked directly on the initiating thread. This still satisfies the group pool guarantee, though it can deepen the call stack or cause re-entrancy.

A provider may cap how many times a handler can be invoked inline on the same stack to prevent stack overflow. Never rely on callbacks always being async-deferred to assume "code after `read(...)` executes before the callback."

### 7.2. Exception for Immediately Completing Accept

The `AsynchronousServerSocketChannel.accept(...)` Javadoc explicitly notes: to enable concurrent connection handling, **the accept handler is not invoked directly by the initiating thread when accept completes immediately**. This is a special specification for `accept`. Never infer from the general inline rule that every operation, including `accept`, can inline on the initiating thread.

### 7.3. Impact of Inline Execution on Design

Example of a read handler submitting the next read:

```java
@Override
public void completed(Integer n, Session session) {
    if (n < 0) {
        closeSession(session);
        return;
    }
    handleBytes(session, n);
    session.socket.read(session.buffer, session, this);
}
```

This is an **illustrative snippet**, where `Session`, `handleBytes`, and `closeSession` belong to the application. When reads can complete immediately and handlers inline on a pooled thread, this submit-next-read pattern can lead to **nested handler re-entrancy**. The JDK may limit nesting depth, yet good code should still avoid unbounded stack growth, keep callbacks brief, use a state machine, and hand off work when needed.

Never use non-reentrant locks or unverified assumptions about callback ordering; pay particular attention to the fact that the callback may be invoked before you even return from the submit method if the caller is a group thread.

## 8. What Callbacks Should — and Should Not — Do

A `CompletionHandler` has two branches:

```java
new CompletionHandler<Integer, RequestState>() {
    @Override
    public void completed(Integer bytes, RequestState state) {
        // I/O completed; update state and transition to next step.
    }

    @Override
    public void failed(Throwable error, RequestState state) {
        // Report error, clean up resources, and complete request.
    }
};
```

This is an **in-method** template, where `RequestState` is application-defined, not a standalone compilable program.

A callback should:

- Record read/written byte counts, EOF, errors, and latency.
- Transition session state in a thread-safe manner.
- Perform lightweight, bounded data processing.
- Issue the next lifecycle-appropriate read/write on the socket when warranted.
- Hand off heavy CPU work, blocking database queries, HTTP calls, or image processing to a **separate executor/business layer**.
- Ensure requests receive an explicit success/failure signal rather than hanging.
- Release buffers/leases after completion with clear ownership.

A callback should NOT:

- Call `Thread.sleep(...)` to "wait for the client to send more."
- Call `Future.get()` to wait on another operation on the same pool if doing so risks **thread starvation**.
- Run an unbounded parse/gzip/crypto loop on pooled threads.
- Block on unbounded DB/network calls inside the handler.
- Update UI from a worker thread without dispatching.
- Access mutable collections/session state across callbacks without synchronization.
- Hold locks for long durations across I/O or callback dispatch.
- Swallow `failed(Throwable, attachment)`, letting logic assume the request succeeded.

### 8.1. Why Can Blocking Callbacks Cause Stalls?

Suppose a fixed group pool has 2 threads and both callbacks call a slow 30-second HTTP API. Meanwhile, I/O events/completions for many other sockets needing workers to dispatch may be delayed. A 2-thread group **does not mean a limit of 2 connections**, yet if **both threads are blocked**, capacity to dispatch new completions drops drastically.

A good design separates:

```text
Async group threads (I/O / short callbacks)
                    │
          enqueue bounded job
                    │
                    ▼
Business executor (parse/DB/CPU)
                    │
           result / response
                    │
                    ▼
Session outbound queue ─► async write
```

If the business queue fills up, apply **backpressure** such as pausing reads or signaling overload per protocol. Never turn the group pool into an unbounded queue for all business work.

### 8.2. A CompletionHandler Does Not Own a "Dedicated Thread"

A completion callback is just a **code invocation** dispatched on a pooled thread. It does not spawn a dedicated thread per completion; never use `ThreadLocal` to store session state assuming the next callback for that session will run on the same worker. Use attachments/session objects and concurrency controls.

## 9. Future With a Group Pool: Where to Wait?

Asynchronous APIs generally offer two forms:

```java
Future<Integer> pending = socket.read(buffer);
```

or:

```java
socket.read(buffer, attachment, handler);
```

With `Future`:

- `isDone()` tells whether the operation completed/cancelled; it does **not** prove success.
- `get()` can **block** the caller until completion.
- `get(timeout, TimeUnit.SECONDS)` bounds how long the caller waits; it does **not** cancel the read.
- If the operation errors, `get()` throws `ExecutionException` wrapping the root cause.
- If the waiting caller is interrupted, it receives `InterruptedException`.
- `cancel(...)` follows Future cancellation semantics without turning TCP bytes into a rollbackable transaction.

**Specifically:** avoid calling `Future.get()` from completion handlers running on the group pool if it could wait on an operation whose dispatch/completion requires those very workers. Although providers may vary, this is a **starvation/deadlock risk pattern**, especially in small fixed pools.

### 9.1. Is Waiting from the Main Thread Reasonable in Demo Programs?

Yes. In Section 11, the `main` thread is not a pooled worker, so using `client.connect(...).get(timeout)` and `client.write(...).get(timeout)` sequences the test cleanly. Callbacks still run in the group pool. In high-performance servers, code can use handlers/async chains without blocking request-receiving threads.

## 10. A Group Has a Thread Pool; What About the Java Memory Model?

Guaranteeing callbacks run on the group pool **does not mean** mutable session variables are automatically safe.

For example, two callbacks might update the same `HashMap` or `StringBuilder` from two workers. Without synchronization, that is a data race. Use:

- `AtomicReference` or `AtomicInteger` for simple individual state.
- `ConcurrentHashMap` or thread-safe queues for appropriate shared data.
- `CountDownLatch`, `CompletableFuture`, or `BlockingQueue` to hand off results.
- Locks/actors/event loops to serialize state transitions when ordering matters.
- Single ownership for the inbound buffer and single ownership for the outbound queue.

**Fact to remember:** completion happens-before observation of the result, so the operation's buffer can be read/flipped/cleared per contract. However, if a callback passes a buffer to another business thread, use **safe publication/handoff** per the Java Memory Model. Never use a plain non-volatile boolean and busy-spin from `main` waiting for a callback.

### 10.1. One Outstanding Read/Write Per Socket; Many Callbacks Across the Group

`AsynchronousSocketChannel` permits **one pending read and one pending write** on a socket, with both directions allowed concurrently. This does not guarantee their two callbacks run sequentially on the same thread. Thus a `SessionState` must coordinate read/write state, outbound queue, and close state with proper concurrency.

### 10.2. ByteBuffer Belongs to the Operation, Not Permanently to a Worker

Never access or mutate a `ByteBuffer` submitted to an asynchronous read/write **before the operation completes**. Even `position()` or `flip()` must not be touched from another thread while the provider uses the buffer. After the `completed` callback runs, the handler can process the buffer and hand it off to another worker with synchronization.

`duplicate()` and `slice()` create views sharing backing memory; they are not independent snapshots of a pending buffer.

### 10.3. Attachment Is How You Carry Request Identity

```java
socket.read(destination, sessionId,
    new CompletionHandler<Integer, String>() {
        public void completed(Integer n, String id) {
            // id tells which request/session; n is operation byte count.
        }
        public void failed(Throwable error, String id) {
            // id helps report errors for the right session.
        }
    });
```

This is an in-method snippet where `sessionId` is a `String`, `destination` is a prepared `ByteBuffer`, and the socket is connected. Never rely on `Thread.currentThread().getId()` to infer request identity.

## 11. Complete Java 17+ Program: Proving Callbacks Run on the Group Pool

This program creates a custom group with **2 named threads** `aio-worker-1` and `aio-worker-2`. It opens both listener and client **bound to the group**, connects via loopback, submits accept/read via `CompletionHandler`, has the client send an ASCII byte, and waits in `main` using `CountDownLatch`. At the end, it closes listener/client/accepted child first and then shuts down the group.

**File: `GroupCallbackDemo.java`**

```java
import java.io.IOException;
import java.net.InetAddress;
import java.net.InetSocketAddress;
import java.nio.ByteBuffer;
import java.nio.channels.AsynchronousChannelGroup;
import java.nio.channels.AsynchronousServerSocketChannel;
import java.nio.channels.AsynchronousSocketChannel;
import java.nio.channels.CompletionHandler;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.ThreadFactory;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.concurrent.atomic.AtomicReference;

public class GroupCallbackDemo {
    public static void main(String[] args) throws Exception {
        AtomicInteger workerIds = new AtomicInteger();
        ThreadFactory threads = task -> {
            Thread thread = new Thread(task, "aio-worker-" + workerIds.incrementAndGet());
            thread.setDaemon(true);
            return thread;
        };
        AsynchronousChannelGroup group =
                AsynchronousChannelGroup.withFixedThreadPool(2, threads);
        AtomicReference<AsynchronousSocketChannel> peerHolder =
                new AtomicReference<>();
        AtomicReference<Throwable> error = new AtomicReference<>();
        AtomicReference<String> received = new AtomicReference<>();
        AtomicReference<String> acceptThread = new AtomicReference<>();
        AtomicReference<String> readThread = new AtomicReference<>();
        CountDownLatch accepted = new CountDownLatch(1);
        CountDownLatch readDone = new CountDownLatch(1);
        boolean terminated;

        try {
            try (AsynchronousServerSocketChannel server =
                         AsynchronousServerSocketChannel.open(group).bind(
                                 new InetSocketAddress(
                                         InetAddress.getLoopbackAddress(), 0));
                 AsynchronousSocketChannel client =
                         AsynchronousSocketChannel.open(group)) {

                server.accept(null,
                        new CompletionHandler<AsynchronousSocketChannel, Void>() {
                    @Override
                    public void completed(AsynchronousSocketChannel peer, Void ignored) {
                        peerHolder.set(peer);
                        acceptThread.set(Thread.currentThread().getName());
                        ByteBuffer destination = ByteBuffer.allocate(1);
                        peer.read(destination, null, new CompletionHandler<Integer, Void>() {
                            @Override
                            public void completed(Integer count, Void unused) {
                                if (count != 1) {
                                    error.compareAndSet(null,
                                            new IOException("Expected 1 byte, got " + count));
                                } else {
                                    destination.flip();
                                    received.set(String.valueOf(
                                            (char) (destination.get() & 0xff)));
                                }
                                readThread.set(Thread.currentThread().getName());
                                readDone.countDown();
                            }
                            @Override
                            public void failed(Throwable failure, Void unused) {
                                error.compareAndSet(null, failure);
                                readDone.countDown();
                            }
                        });
                        accepted.countDown();
                    }
                    @Override
                    public void failed(Throwable failure, Void ignored) {
                        error.compareAndSet(null, failure);
                        accepted.countDown();
                        readDone.countDown();
                    }
                });

                client.connect(server.getLocalAddress()).get(5, TimeUnit.SECONDS);
                if (!accepted.await(5, TimeUnit.SECONDS))
                    throw new IOException("accept timeout");
                if (error.get() != null)
                    throw new IOException("accept failure", error.get());

                ByteBuffer payload = ByteBuffer.wrap(new byte[] { (byte) 'A' });
                int sent = client.write(payload).get(5, TimeUnit.SECONDS);
                if (sent != 1) throw new IOException("send did not complete");

                if (!readDone.await(5, TimeUnit.SECONDS))
                    throw new IOException("read timeout");
                if (error.get() != null)
                    throw new IOException("read failure", error.get());

                System.out.println("accept callback on group worker = " +
                        acceptThread.get().startsWith("aio-worker-"));
                System.out.println("read callback on group worker = " +
                        readThread.get().startsWith("aio-worker-"));
                System.out.println("received = " + received.get());
                System.out.println("listener open before close = " + server.isOpen());
            } finally {
                AsynchronousSocketChannel peer = peerHolder.get();
                if (peer != null) peer.close();
            }
        } finally {
            group.shutdown();
            terminated = group.awaitTermination(5, TimeUnit.SECONDS);
            if (!terminated) {
                group.shutdownNow();
                group.awaitTermination(5, TimeUnit.SECONDS);
            }
        }
        System.out.println("group shutdown = " + group.isShutdown());
        System.out.println("group terminated = " + group.isTerminated());
    }
}
```

Compile and run with JDK 17+:

```bash
javac --release 17 GroupCallbackDemo.java
java GroupCallbackDemo
```

**Observed stdout verified on Windows/JDK 24, TCP loopback:**

```text
accept callback on group worker = true
read callback on group worker = true
received = A
listener open before close = true
group shutdown = true
group terminated = true
```

**Output explanation:**

1. Both callbacks record the name of the thread running `completed()`. `startsWith("aio-worker-")` is true because the thread factory names pooled threads. The program **does not assert** that the same thread handles both callbacks.
2. `received = A` confirms the accepted socket completed a 1-byte ASCII read and the callback read the buffer only after completion.
3. `listener open before close = true` is printed **before exiting try-with-resources**. It reflects the condition at the measurement point, not that "the listener will stay open forever."
4. Upon exiting, TWR closes `server`/`client`; the `finally` block closes the accepted child.
5. `group.shutdown()` is called, `awaitTermination` is awaited, and the group's status is printed. Thus the test leaves no dangling active group.
6. `CountDownLatch` and `AtomicReference` let `main` observe callback data without depending on console print ordering across threads.

**Limitations/portability:** the program requires OS permission to open TCP loopback sockets and an async channel provider. The 5-second timeouts are demo bounds; on heavily loaded machines or under restrictive firewall policies, exceptions may occur instead of the stdout above. The group pool guarantees callbacks run on a pooled thread; **thread names and scheduling order are defined by the demo program itself**, not by Java defaults.

### 11.1. Why Not Print Directly Inside Callbacks?

If multiple callbacks print directly, line order can vary with scheduling. Storing thread names/payloads in `AtomicReference` and awaiting `CountDownLatch` makes output deterministic and cleanly verifies what the Java API actually guarantees.

### 11.2. Why Is the Accepted Child Closed Separately?

The accepted child is a **new channel created after accept**, not part of the TWR declaration of `server` and `client`. That child must be closed by session ownership when no longer needed; closing the listener is not a command to "close all accepted connections." In the demo, `peerHolder` retains the reference for `finally` cleanup.

### 11.3. Why Mix Callbacks and Futures Together?

The two APIs complement each other. The main thread calls `client.connect(...).get(...)` / `write(...).get(...)` to sequence test steps clearly. The accepted socket reads via `CompletionHandler` to demonstrate callbacks genuinely running on a pooled thread. There is no rule forcing every operation in a program to use exclusively Futures or exclusively handlers.

## 12. Group Lifecycle: ACTIVE, SHUTDOWN, TERMINATED

A group has three states to distinguish:

```text
ACTIVE
  ├── new channels can bind to the group
  ├── callbacks / I/O events operate
  └── shutdown() ───────────────────────────► SHUTDOWN
                                              ├── rejects binding new channels
                                              ├── existing channels may remain open
                                              ├── does not cancel/interrupt running handlers
                                              └── when all channels close, handlers finish,
                                                  and resources release ─► TERMINATED

ACTIVE or SHUTDOWN ── shutdownNow() ────────► SHUTDOWN
                                              └── closes all open channels,
                                                  waits for running handlers to finish,
                                                  releases resources ─► TERMINATED
```

**Important:** `isShutdown()` indicates the group has been marked shut down; `isTerminated()` indicates the group has **completely terminated**. These two values are not synonymous.

### 12.1. shutdown() — Stops New Channels, Does Not Close Old Channels

`group.shutdown()` requests an **orderly** shutdown. It marks the group as shut down, causing subsequent `AsynchronousSocketChannel.open(group)` or `AsynchronousServerSocketChannel.open(group)` calls to throw `ShutdownChannelGroupException`.

However, it **does not close already-bound channels**. The group terminates only after:

- All asynchronous channels attached to the group have closed.
- All currently executing completion handlers have finished.
- All group resources have been released.

The group also **does not attempt to stop/interrupt** threads currently running handlers. If a handler blocks indefinitely, the group may fail to terminate when expected.

### 12.2. shutdownNow() — Closes Channels, Yet Does Not Forcibly Stop Running Handlers

`group.shutdownNow()` performs shutdown behavior and **invokes close on all open channels** in the group. Pending I/O may fail due to channel closure; the application must handle those errors. Yet `shutdownNow()` does **not** mean threads running handlers are immediately stopped/interrupted.

It can throw `IOException` when closing channels. After calling it, you still need `awaitTermination(timeout, unit)` to be sure termination completed.

### 12.3. awaitTermination() — A Call That Can Block the Caller

```java
group.shutdown();
boolean done = group.awaitTermination(5, TimeUnit.SECONDS);
if (!done) {
    group.shutdownNow();
}
```

This is an in-method snippet with `TimeUnit` imports and `InterruptedException`/`IOException` handling. `awaitTermination` **waits** until termination, timeout, or interruption. It neither triggers shutdown nor closes channels itself. If the wait expires, it returns `false`.

A timeout parameter of **0 or negative** in `awaitTermination` means **do not wait**, per Java SE 17. Do not confuse this with other timeout APIs that have different semantics.

### 12.4. isShutdown() Does Not Mean All Callbacks Finished

Right after `group.shutdown()`:

```java
System.out.println(group.isShutdown());   // true
System.out.println(group.isTerminated()); // May be false
```

This is an in-method snippet. Callbacks may still be running, channels may still be open, or the pool may not have terminated yet. Only `isTerminated()` returning true confirms the group has finished releasing per contract.

### 12.5. Does shutdownNow() Interrupt All Workers?

**No.** Java SE 17 documents that `shutdownNow()` makes no attempt to stop/interrupt threads actively executing `CompletionHandler`s. This differs from assumptions carried over from `ExecutorService.shutdownNow()`; the two APIs do not have identical semantics. Handler code must cooperate with stopping and application-level timeouts.

## 13. Complete Java 17+ Program: Comparing shutdown and shutdownNow

**File: `GroupShutdownDemo.java`**

```java
import java.nio.channels.AsynchronousChannelGroup;
import java.nio.channels.AsynchronousSocketChannel;
import java.nio.channels.ShutdownChannelGroupException;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;

public class GroupShutdownDemo {
    public static void main(String[] args) throws Exception {
        AsynchronousChannelGroup graceful =
                AsynchronousChannelGroup.withFixedThreadPool(
                        1, Executors.defaultThreadFactory());

        try (AsynchronousSocketChannel socket =
                     AsynchronousSocketChannel.open(graceful)) {
            graceful.shutdown();
            System.out.println("graceful isShutdown = " + graceful.isShutdown());
            System.out.println("socket stays open = " + socket.isOpen());

            boolean rejected = false;
            try (AsynchronousSocketChannel ignored =
                         AsynchronousSocketChannel.open(graceful)) {
                // Never reaches here because group is shut down.
            } catch (ShutdownChannelGroupException expected) {
                rejected = true;
            }
            System.out.println("new channel rejected = " + rejected);
        } finally {
            graceful.shutdown();
        }

        System.out.println("graceful terminated = " +
                graceful.awaitTermination(5, TimeUnit.SECONDS));

        AsynchronousChannelGroup forced =
                AsynchronousChannelGroup.withFixedThreadPool(
                        1, Executors.defaultThreadFactory());
        AsynchronousSocketChannel another =
                AsynchronousSocketChannel.open(forced);

        try {
            forced.shutdownNow();
            System.out.println("force closes socket = " + !another.isOpen());
            System.out.println("forced terminated = " +
                    forced.awaitTermination(5, TimeUnit.SECONDS));
        } finally {
            another.close();
            forced.shutdownNow();
        }
    }
}
```

Compile and run:

```bash
javac --release 17 GroupShutdownDemo.java
java GroupShutdownDemo
```

**Verified stdout on Windows/JDK 24:**

```text
graceful isShutdown = true
socket stays open = true
new channel rejected = true
graceful terminated = true
force closes socket = true
forced terminated = true
```

**Reading the results accurately:**

- `graceful isShutdown = true`: the group accepted the graceful shutdown command.
- `socket stays open = true`: after `shutdown()`, the channel **remains open**; this disproves "shutdown closes all sockets."
- `new channel rejected = true`: cannot bind a new channel to the group after shutdown; throws `ShutdownChannelGroupException`.
- Once `socket` closes via TWR, `awaitTermination(...)` for the graceful group returns true in the test.
- On the second group, `shutdownNow()` closes `another` itself and the group eventually terminates.

**Limitation:** this test has no pending I/O or blocking handlers. When long-running handlers exist, `awaitTermination(5, SECONDS)` may return false. Never conclude from this demo that every group under every workload finishes within 5 seconds.

## 14. Who Owns the Group and Pool? Rules to Avoid Resource Leaks

An operational architecture must clearly assign three owner layers:

1. **Group owner**: creates the group, holds the reference, calls `shutdown`/`awaitTermination` when the server stops.
2. **Channel/session owner**: creates or accepts channels, closes sessions on completion/error.
3. **Application/business executor owner**: manages work outside the I/O callback pool.

Example structure:

```text
Application
 ├── IoGroupManager
 │    └── AsynchronousChannelGroup
 │         ├── listener(s)
 │         └── client / accepted sessions
 └── BusinessExecutor
      └── parse / validation / database / compute
```

### 14.1. When a Service Creates Its Own Group

A service with its own group should:

- Initialize the group once at startup.
- Create listeners/clients using this group.
- Track accepted channels and pending requests at the app layer.
- On shutdown: stop accepting new requests, close the listener, coordinate closing sessions, then call `group.shutdown()` and `awaitTermination()`.
- If forceful shutdown is needed, call `group.shutdownNow()` and record errors/unfinished work.

**Do not** expect GC to shut down a group automatically. Groups hold threads/resources and require an explicit lifecycle.

### 14.2. When Passing an ExecutorService to a Group

With `withThreadPool(executor)` or `withCachedThreadPool(executor, initialSize)`, that executor is **dedicated exclusively** to the group. The Javadoc states shutting down the group causes the executor to shut down; externally shutting down the executor leads to **unspecified behavior**.

Therefore, never reuse that same executor for all business jobs and then call `shutdown()` from a different subsystem. Separate pools between I/O completion and blocking business work to prevent both ownership conflicts and starvation.

### 14.3. Can a Group Be Opened in Try-With-Resources?

`AsynchronousChannelGroup` does not implement `AutoCloseable` like `AsynchronousSocketChannel`. This pattern:

```java
try (AsynchronousChannelGroup group = ...) {
    // ...
}
```

**does not compile** in Java SE 17. This is an anti-pattern. Use `try/finally` with `shutdown/awaitTermination`, while individual channels can use TWR because they implement `Closeable`.

### 14.4. Does Closing the Listener Automatically Close Accepted Clients?

No. The listener and accepted connections are **distinct channels**, even within the same group. Closing the listener does not automatically close accepted children. You must manage sessions; only `shutdownNow()` at the group level closes all open channels per contract.

## 15. Server Shutdown: Recommended Sequence

For a TCP server with a custom group:

1. Mark **stopping** in application state and stop accepting new logical business requests.
2. Close the listener or stop submitting the next accept. For a waiting accept, closing the listener reports failure via its handler.
3. Coordinate session owners to handle already-accepted requests: complete or fail within a deadline.
4. Prevent callbacks from submitting unbounded new work once shutdown starts.
5. Close accepted sockets/outbound sockets once protocol requests/ACKs finish or the deadline expires.
6. Call `group.shutdown()` when appropriate, preventing new channels from binding to the group.
7. Call `group.awaitTermination(timeout, unit)` from **a shutdown-management thread**, without blocking the group's own completion handlers.
8. If timed out and the app must force-stop, call `group.shutdownNow()`; it closes open channels yet **does not guarantee interrupting running handlers**.
9. Check `group.isTerminated()`, log/emit metrics, and release business resources in dependency order.

This is a reference policy; the ordering between closing the listener and `group.shutdown()` can adapt to the protocol, yet you must prevent creating new channels after shutdown and avoid blocking pooled threads needed to finish callbacks.

### 15.1. Why Not Call awaitTermination Inside a CompletionHandler?

If a group has one pooled thread and that handler calls `awaitTermination(60, SECONDS)`, the running handler itself prevents the group from **terminating**. It will wait for its own timeout, stalling. Coordinate shutdown from a management thread or separate lifecycle layer.

### 15.2. What If Shutdown Causes Pending I/O to Error?

When a channel closes while read/write is outstanding, Futures/callbacks may receive errors like `AsynchronousCloseException`. This may be an **expected outcome of intentional shutdown** rather than a critical storage failure if already in stopping state. Still, you must complete/fail the business request, release buffers, and avoid blindly ignoring all exceptions.

### 15.3. A Group Cannot Serve as a Durable Request Queue

`AsynchronousChannelGroup` does not persist requests across process crashes, does not guarantee exactly-once business processing, does not replace a database/queue, and does not roll back TCP writes. When reliable delivery is required, the application layer needs message IDs, ACKs, retries/idempotency, persistence, and recovery.

## 16. When Is CompletionHandler Invoked Directly?

Specific scenario:

```text
Pool worker W is running a callback for connection X
           │
           └── W calls socket.read(..., nextHandler)
                         │
                   I/O completes immediately
                         │
               provider may invoke nextHandler
               directly on W before read() returns
```

This is a **possibility permitted by the API**, not a guarantee every read will inline. If the initiating thread **does not belong to the group pool**, the contract guarantees the handler runs on a pooled thread; the provider cannot arbitrarily dispatch callbacks on a non-pool thread.

### 16.1. Which Assumptions Does Re-Entrancy Break?

- "The callback cannot run while I still hold the lock around submit."
- "I have time to update shared state after calling `read`."
- "The callback's thread ID differs from the thread calling `read`."
- "The handler is invoked only after the submit method returns."
- "Callback recursion is always queued, never inline."

Therefore, the state machine must update **pending state/buffer ownership before submitting** (with proper synchronization) and include rollback logic if submitting throws a synchronous exception.

### 16.2. When a Handler Submits the Next Handler

A multi-message reader often uses:

```java
@Override
public void completed(Integer n, Session session) {
    if (n < 0) {
        closeSession(session);
        return;
    }
    parseAvailableBytes(session, n);
    if (session.shouldReadAgain()) {
        session.prepareNextBuffer();
        session.socket.read(session.buffer, session, this);
    }
}
```

This is an illustrative snippet inside an application `CompletionHandler`. If the new operation completes immediately and the callback runs inline, the call stack can chain multiple handler calls. Providers may bound stack depth, yet code should not rely on hidden limits to manage re-entrancy or stack depth.

In complex systems, consider dispatching parsing/next-read via an event queue/serial executor, keeping callbacks short, and avoiding unbounded business recursion.

## 17. Tuning the Thread Pool Without Breaking the Contract

### 17.1. Never Set Thread Count Equal to Connection Count

A 2-thread group can serve far more than 2 sockets waiting on network events; sockets **do not occupy** a worker while idle. Yet if every callback is long, the pooled thread count becomes a bottleneck. Benchmark by traffic shape:

- Mostly idle connections.
- Many short completions.
- Large payloads and slow parsing.
- Slow clients, bursts, file/DB calls.
- TLS/user-space crypto (if layered over NIO.2).
- Shutdown latency, callback queue wait time.

### 17.2. What Should You Observe?

- Callback latency: time from when an operation becomes ready to complete until business processing starts (do not treat this as an absolute kernel metric).
- End-to-end request latency and p95/p99.
- Active connections, pending reads/writes, error/timeout counts.
- Handler execution duration and number of active handlers.
- Jobs/bytes queued in the business executor.
- Group threads CPU usage and throughput.
- Time from shutdown initiation to termination.

Never rely solely on thread names to identify a specific request or connection count.

### 17.3. Common Deadlock/Starvation Scenarios

Example with a 1-thread fixed pool group:

```text
pool worker:
   handler A runs
      └── waits on Future B.get()
                 │
                 └── completion B needs pool worker to dispatch
                                (no free threads left)
```

This is a **possible starvation/deadlock** depending on provider and design, not a fixed schedule across all OSes. Solution: never wait on another operation inside a group callback; use composition, callbacks, or move blocking waits to a separate executor.

### 17.4. ThreadFactory Naming and Daemon Policy

A `ThreadFactory` can configure thread names, daemon flags, and `UncaughtExceptionHandler`:

```java
AtomicInteger index = new AtomicInteger();
ThreadFactory factory = task -> {
    Thread worker = new Thread(task, "network-callback-" + index.incrementAndGet());
    worker.setDaemon(true);
    return worker;
};
```

This is a Java 17+ snippet requiring `AtomicInteger` and `ThreadFactory` imports. In production, consider lifecycle and observability. Daemon threads do not replace clean shutdown; abrupt process exit can leave requests incomplete.

### 17.5. Security/Permissions and Provider Constraints

Groups are created by the system-wide default `AsynchronousChannelProvider` in standard factories. Socket channels bound to a group are created via **the group's provider**. Do not assume a custom provider or specialized runtime environment yields identical thread scheduling/performance to the default JDK on Windows/Linux. The Javadoc is the portability contract; tune on the target deployment environment.

## 18. Differences Between Async Network Groups and Async File Executors

Easy to confuse since both use thread pools:

**Network async:**

```java
AsynchronousChannelGroup group =
        AsynchronousChannelGroup.withFixedThreadPool(2, factory);
AsynchronousSocketChannel socket = AsynchronousSocketChannel.open(group);
```

**File async:**

```java
ExecutorService filePool = Executors.newFixedThreadPool(4);
AsynchronousFileChannel file = AsynchronousFileChannel.open(
        path, Set.of(StandardOpenOption.READ), filePool);
```

These are **two in-method snippets**, requiring owners to close channels and shut down the group/executor per lifecycle. `AsynchronousFileChannel` attaches to an `ExecutorService` to process I/O events/completions per its own API and **has no overload accepting `AsynchronousChannelGroup`**.

Never pass an `AsynchronousChannelGroup` to the file API or expect `shutdownNow` on a network group to close an `AsynchronousFileChannel` opened independently with a file executor. Each subsystem needs its own owner and dependency graph.

## 19. Key Exceptions

| Context | Exception / State | Meaning |
| --- | --- | --- |
| `withFixedThreadPool(0, ...)` | `IllegalArgumentException` | `nThreads` must be positive |
| Group factory I/O failure | `IOException` | Could not create group |
| `AsynchronousSocketChannel.open(group)` after shutdown | `ShutdownChannelGroupException` | Group rejected binding new channel |
| `AsynchronousServerSocketChannel.open(group)` after shutdown | `ShutdownChannelGroupException` | Same for listener |
| Read/write on unconnected socket | `NotYetConnectedException` | Needs connect completion |
| New accept while old accept pending | `AcceptPendingException` | One outstanding accept per listener |
| Second read while first read pending | `ReadPendingException` | One outstanding read per socket |
| Second write while first write pending | `WritePendingException` | One outstanding write per socket |
| Async operation failed | `CompletionHandler.failed(Throwable, attachment)` | Delivers error to session/request owner |
| `Future.get()` on failed operation | `ExecutionException` | Real error is in `getCause()` |
| `Future.get(timeout)` | `TimeoutException` | Caller wait expired; operation may still be pending |
| Waiting thread interrupted | `InterruptedException` | Handle per interrupt policy |
| `shutdownNow()` fails to close a resource | `IOException` | Do not assume all channels cleaned up |
| Group not terminated before await timeout | `awaitTermination() == false` | Needs shutdown policy/metrics |
| Closing channel while I/O pending | `AsynchronousCloseException`/related close error | Failing pending I/O may be normal during shutdown |

**Never** catch all exceptions and equate a single-socket error with a group-shutdown error. `ShutdownChannelGroupException` is a **group lifecycle** condition; `ReadPendingException` is a **read coordination** condition on one channel; `ExecutionException` is a wrapper for an **asynchronous operation** error.

### 19.1. Handling InterruptedException While Awaiting Termination

```java
try {
    boolean finished = group.awaitTermination(5, TimeUnit.SECONDS);
    if (!finished) {
        group.shutdownNow();
    }
} catch (InterruptedException ex) {
    Thread.currentThread().interrupt();
    // Hand shutdown policy off to management layer.
}
```

This is a snippet with `AsynchronousChannelGroup group`, where `shutdownNow` can throw `IOException`; handle it in the method signature or catch block. Being interrupted while awaiting termination does not mean the group finished on its own, and you should never swallow the interrupt and report success.

## 20. Race Conditions During Start/Stop

### 20.1. Request Opening a Socket During group.shutdown

Thread A is about to run:

```java
AsynchronousSocketChannel.open(group);
```

at the same time Thread B calls `group.shutdown()`. Depending on actual execution order, opening the channel may succeed before shutdown or be rejected. The application must catch `ShutdownChannelGroupException` and return a clear error to the new request rather than retrying socket creation infinitely on a shut-down group.

### 20.2. Callback Receiving an Accepted Connection Just as Shutdown Starts

An accept callback may arrive while the app is stopping. If `sessionManager.isStopping()` is already true, close the newly accepted child socket and do not start long business requests. Never equate "listener.accept callback succeeded" with "the server must serve the new request even while shutting down."

### 20.3. Callback Submitting an Async Operation Just as Socket Closes

`socket.isOpen()` may be true when checked, yet the channel closes before `read/write` runs. This is a TOCTOU race; catch synchronous exceptions and handle asynchronous completion errors according to session state. Never rely on an unlocked boolean to guarantee I/O will always succeed.

### 20.4. Pool Executor Shut Down Externally

With `withThreadPool` or `withCachedThreadPool`, calling `executor.shutdown()` independently while the group is still open produces **undefined behavior**. Never "fix" this by catching `RejectedExecutionException` and continuing to submit reads; resolve group ownership properly.

## 21. Properly Testing Callback Threading Guarantees

A high-quality test suite should separate:

**A. Verifiable API contracts:**

- Factory-created groups can bind sockets/listeners.
- Accepted children share the listener's group per Javadoc.
- I/O handlers run on a **pooled group thread**, not necessarily the same thread across callbacks.
- Group shutdown rejects binding new channels.
- Graceful shutdown **does not automatically close** open channels.
- Group termination happens only after channels close and running handlers complete.
- `shutdownNow` closes open channels without guaranteeing handler interruption.
- Fixed pool thread count caps active tasks, **not max connections**.
- Both Futures and callbacks are valid ways to observe completion.

**B. Things you should NEVER hardcode in portable tests:**

- Callback A always runs on thread #1.
- Callback A always runs before callback B on different connections.
- Callbacks always run on a different thread from the initiating thread.
- Handlers are always deferred, never inline.
- One accepted socket always uses the same worker for both reads and writes.
- Calling `shutdown()` terminates the group immediately.
- Every callback definitely runs within 10 ms.
- The default thread pool has an identical fixed thread count on all JDKs/providers.
- Scheduling on Windows matches every Linux/macOS/custom provider.

**C. Failure scenarios worth simulating:**

- Handler blocks and group termination exceeds timeout.
- Callback throws an exception, causing a request to miss error handoff.
- Business queue overflows.
- Accepted child is left unclosed.
- Group is shut down mid-creation of a new client.
- Callback arrives just as stopping begins.
- Thread is interrupted during `awaitTermination`.
- Pending read fails because socket closed.
- Custom executor is shut down by the wrong owner.
- `ThreadFactory` fails to create workers or uses duplicate/unhelpful names.
- Recursion/re-entrancy risk from inline completions.

## 22. Common Mistakes and Fixes

**1. "Each connection gets its own dedicated thread in the group."** False. Many sockets share pooled threads to process I/O and completions.

**2. "A 2-thread fixed pool group allows only 2 sockets."** False. Channel count is not bounded by `nThreads`.

**3. "Callbacks always run on the thread that called read."** False; handlers run on **a thread in the group's pool**.

**4. "Each socket always sticks to one fixed worker thread."** There is no thread-affinity guarantee.

**5. "Callbacks always run on a different thread."** False; if the initiating thread is a pooled worker and the operation finishes immediately, the callback may inline, unless the operation has a specific rule.

**6. "Accept completion callbacks can also inline directly on the initiating thread immediately."** The `accept` Javadoc specifically **prevents this** when accept completes immediately.

**7. "`ThreadFactory` only changes thread names and has no runtime impact."** It affects daemon status, priority, and exception handling; design it intentionally.

**8. "`withCachedThreadPool` `initialSize` is the max thread count."** False; `initialSize` is just an initial hint.

**9. "`withThreadPool` lets you share an executor with business code and have either side shut it down."** False; the executor is dedicated exclusively to the group and the group owns shutdown.

**10. "`CallerRunsPolicy` is always compatible with groups."** No; the Javadoc advises against having the thread calling `execute` run the task directly.

**11. "`AsynchronousChannelGroup` has `close()`, so try-with-resources works."** False in Java SE 17; use `shutdown/awaitTermination`.

**12. "`group.shutdown()` closes all sockets."** False; it is an orderly shutdown that keeps existing channels open.

**13. "`group.isShutdown() == true` means all threads are released."** False; check `isTerminated()`.

**14. "`shutdownNow` definitely interrupts running `CompletionHandler`s."** False; the docs state it makes no attempt to interrupt handlers.

**15. "`awaitTermination` shuts down the group itself."** False; call `shutdown` first.

**16. "`awaitTermination` timeout means all channels closed."** False; timeout returns `false`, requiring a fallback policy.

**17. "Closing the listener closes all accepted sockets."** False; children are separate channels.

**18. "You can call long `Future.get()` in any handler without hurting the server."** Risks blocking pooled threads and causing starvation.

**19. "Swallowing an exception in a callback is harmless; the I/O thread moves on."** Requests can hang, resources leak, and debugging fails; propagate errors.

**20. "`ThreadLocal` is a good place to store session data across callbacks."** False; callbacks on the same socket can hit different pooled threads.

**21. "`ByteBuffer` is safe to edit right after calling `read` because the API is asynchronous."** False; wait for completion.

**22. "`CompletionHandler.completed` means an entire TCP message was processed."** False; it only signals one I/O operation completed some bytes; protocols require framing.

**23. "`AsynchronousFileChannel` also binds to `AsynchronousChannelGroup`."** False; the file API takes its own `ExecutorService`.

**24. "The default group can be arbitrarily shut down via a public API reference."** The API provides no public factory-style handle to shut down the default group.

**25. "Creating one group per HTTP request scales well."** Usually wrong; a group is a shared resource meant to serve many channels.

**26. "No lifecycle management is needed because pooled daemon threads exit automatically."** False; close sockets, shut down, and handle pending work.

**27. "`shutdownNow` makes business requests idempotent."** No; closing sockets does not replace durable ACKs/protocol semantics.

**28. "You can compare logged thread names to know which request finished."** No; use request/session IDs in attachments.

## 23. Review Checklist for Applications Using AsynchronousChannelGroup

- [ ] Are **group owner** and session/channel owners identified?
- [ ] Are channels opened via `open(group)` while the group exists and is not shut down?
- [ ] Is the listener bound, and are accepted children closed individually upon completion?
- [ ] Do you avoid mixing the default group with a custom group when expecting a single pool?
- [ ] Are thread factory, pool size, and daemon policy defined as needed?
- [ ] Does the team understand `nThreads` is not the maximum connection count?
- [ ] Are callbacks short, avoiding `sleep`/blocking DB queries/`Future.get` on the group pool?
- [ ] Is there a separate executor for CPU-intensive or blocking business tasks?
- [ ] Are backpressure and bounded business queues present to avoid overload?
- [ ] Are attachments/session IDs used instead of `ThreadLocal` or thread names for request identity?
- [ ] Is the team aware callbacks may inline when the initiating thread is a pooled thread?
- [ ] Do you avoid holding locks that risk re-entrancy/deadlock when submitting async operations?
- [ ] Are `completed`, `failed`, and synchronous submit exceptions all handled?
- [ ] Is shared mutable state synchronized between callbacks and worker threads?
- [ ] Are `ByteBuffer`s left untouched by the caller while I/O is pending?
- [ ] Do you respect per-socket limits on pending reads/writes?
- [ ] If using a custom executor, is it dedicated exclusively to the group?
- [ ] Do you avoid calling `executor.shutdown()` outside the group?
- [ ] With `withThreadPool`, does the executor have a compatible queuing/handoff policy?
- [ ] Is `ShutdownChannelGroupException` handled when the group stops accepting channels?
- [ ] Are `shutdown()`, `shutdownNow()`, and `awaitTermination()` properly distinguished?
- [ ] Does graceful shutdown close individual sockets before awaiting group termination?
- [ ] Are there deadlines and fallbacks when `awaitTermination()` returns `false`?
- [ ] Is the team aware `shutdownNow()` does not interrupt running handlers?
- [ ] Is waiting for termination kept outside callback threads?
- [ ] Are metrics collected for group lifecycle, callback latency, worker pools, and active connections?
- [ ] Is the application tested on Java 17+ and the target deployment provider/OS?
- [ ] Are errors/cancellations/retries handled at the protocol level rather than assuming socket close = durable rollback?

## 24. Self-Check Questions

**1.** What is `AsynchronousChannelGroup` used for? — Grouping asynchronous network channels to **share I/O handling and a completion thread pool**, with a shutdown lifecycle.

**2.** Does it maintain a public list of every socket? — No, it is not a session-management collection API.

**3.** Is a 2-thread fixed pool group limited to 2 TCP sockets? — No.

**4.** Where are completion handlers executed? — On **a thread belonging to the group's pooled threads**.

**5.** Must a callback run on the initiating thread? — No.

**6.** Is one socket guaranteed to receive all callbacks on the same thread? — No.

**7.** When can a callback run inline? — When I/O completes immediately and the initiating thread belongs to the group pool, except for operations with special rules.

**8.** Can an accept callback be invoked directly by the initiating thread when accept completes immediately? — No, per the specific rule of `AsynchronousServerSocketChannel.accept`.

**9.** Which group does an accepted child belong to? — The same group as the listener.

**10.** Which group does `AsynchronousSocketChannel.open()` without a group argument use? — The system-wide default group.

**11.** Does the default group have a thread pool? — Yes, configurable via specific properties per Java SE 17.

**12.** Are the default group's default pooled threads daemon threads when no `ThreadFactory` is configured? — Yes.

**13.** Does `withFixedThreadPool(n, factory)` require `n > 0`? — Yes.

**14.** Does `withCachedThreadPool(executor, initialSize)` treat `initialSize` as max threads? — No; it is a hint.

**15.** Can an executor passed to `withThreadPool` be shared and shut down arbitrarily? — No; it is dedicated to the group, and the group owns shutdown.

**16.** Does `AsynchronousChannelGroup` implement `AutoCloseable`? — No, in Java SE 17.

**17.** Does `shutdown()` automatically close active channels? — No.

**18.** Does `shutdown()` reject binding new channels? — Yes, throwing `ShutdownChannelGroupException`.

**19.** When is `isTerminated()` true? — When all channels have closed, running handlers have finished, and resources have been released.

**20.** What extra step does `shutdownNow()` perform? — Closes all open channels in the group.

**21.** Does `shutdownNow()` attempt to interrupt running `CompletionHandler`s? — No.

**22.** Can `awaitTermination()` block? — Yes.

**23.** What does `awaitTermination(timeout)==false` mean? — Group did not terminate before timeout; a fallback policy is needed.

**24.** What is the risk of calling `Future.get()` inside a handler? — Blocks a pooled thread, risking starvation on small pools.

**25.** Does reading/writing files via `AsynchronousFileChannel` bind to `AsynchronousChannelGroup`? — No; the file API uses its own executor.

**26.** Is using `ThreadLocal` for session data across callbacks safe? — No guarantee of running on the same worker; use session/attachment objects.

**27.** When shutting down the server, must accepted children be closed? — Yes, via separate session management.

**28.** Can the group callback pool handle all business tasks? — Not recommended for blocking/CPU-heavy workloads; separate pools and apply backpressure.

**29.** Is knowing the callback thread name enough to identify a request? — No; use a request ID/attachment.

**30.** Why does the demo code use `CountDownLatch`/`AtomicReference`? — To wait for callbacks to finish and pass results from pooled threads back to `main` in a thread-safe way.

## Official Documentation Still Applicable

- [Java SE 17 — AsynchronousChannelGroup](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/channels/AsynchronousChannelGroup.html): group factories, thread pools, default group, threading/inline callbacks, graceful/forced shutdown, `awaitTermination`.
- [Java SE 17 — AsynchronousSocketChannel](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/channels/AsynchronousSocketChannel.html): `open(group)`, connect/read/write, I/O completion, and error handling.
- [Java SE 17 — AsynchronousServerSocketChannel](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/channels/AsynchronousServerSocketChannel.html): `open(group)`, accepted child in same group, accept callback threading, single pending accept.
- [Java SE 17 — CompletionHandler](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/channels/CompletionHandler.html): `completed`/`failed` and attachment.
- [Java SE 17 — AsynchronousChannelProvider](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/channels/spi/AsynchronousChannelProvider.html): provider creating groups/channels.
- [Java SE 17 — ShutdownChannelGroupException](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/channels/ShutdownChannelGroupException.html): cannot bind new channel after group shutdown.
- [Java SE 17 — AsynchronousFileChannel](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/channels/AsynchronousFileChannel.html): difference between file executors and network groups.
- [Java SE 17 — Future](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/Future.html): `get`, timeout, cancel, completion.
- [Java SE 17 — ExecutorService](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/ExecutorService.html): shutdown/termination semantics at the executor layer.
- [Java SE 17 — ThreadFactory](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/ThreadFactory.html): thread creation/naming.

**Core summary:** `AsynchronousChannelGroup` shares I/O event handling and **pooled callback threads** across multiple asynchronous network channels. Callbacks are guaranteed to run in **the group's pool**, yet **with no thread affinity**; if the initiating thread is a group worker and the operation finishes immediately, the callback may **inline** (with a special rule for accept). `shutdown()` only rejects binding new channels; it **does not close** existing channels. `shutdownNow()` closes open channels yet **makes no attempt to interrupt handlers**. To clean up resources reliably, the application must **close session channels, shut down the group, await termination**, manage executor ownership, and keep handlers brief and thread-safe.