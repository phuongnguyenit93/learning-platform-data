# Wait Deadlines, Cancellation, and Closing Asynchronous Network Channels in Java NIO.2

> **Scope:** Managing deadlines, timeouts, `Future.cancel`, closing `AsynchronousSocketChannel`/`AsynchronousServerSocketChannel`, and `AsynchronousChannelGroup` lifecycles. This is Java 7 NIO.2 knowledge **still applicable in Java 17+**, not an obsolete API. Examples are written for JDK 17 (without relying on Java 11 helpers), compiled with `javac --release 17`, and use loopback to require no Internet access. The content distinguishes Javadoc guarantees from outcomes determined by the provider or thread scheduling.

## 1. Distinguishing Three Types of Timeouts and Actual Cancellation

```text
Caller thread                     AsynchronousSocketChannel / provider
   |                                         |
   | channel.read(buffer)                    |
   |---------------------------------------->|
   |<------------- Future<Integer> ----------|
   |                                         | I/O still pending
   | future.get(100, MILLISECONDS)           |
   |<------------- TimeoutException ---------| read not necessarily stopped
   |                                         |
   | future.cancel(false) or channel.close() | <-- separate action
```

Java has several concepts that are frequently confused:

| Action | API | Effect / Expiration Behavior |
| --- | --- | --- |
| **Waiting for Future result** | `future.get(timeout, TimeUnit)` | Throws `TimeoutException` if no result yet. **Does not automatically cancel underlying I/O** |
| **Timeout of the read/write operation itself** | `channel.read/write(buffer, timeout, unit, attachment, handler)` | Timed I/O delivers `InterruptedByTimeoutException` to `CompletionHandler.failed` |
| **Application request deadline** | Budget from `System.nanoTime()` | Application computes remaining time per step and decides when to stop/clean up |
| **Cancellation** | `future.cancel(false/true)` | Future is cancelled if accepted; whether underlying I/O stops is **implementation-dependent** |
| **Resource closure** | `channel.close()` | Terminates channel; outstanding I/O fails with `AsynchronousCloseException` |
| **Group shutdown** | `group.shutdown()`, `shutdownNow()` | Shuts down group orderly or forcefully; not the same as timing out a single Future |

**Key conclusion:** an expired `Future.get(timeout)` only makes the calling thread **stop waiting**; it does not prove that read/connect/accept stopped. If the caller no longer needs the result, you need an explicit policy for the Future, buffer, owned channel, and late completions.

### 1.1. Two Ways to Receive Results in NIO.2

```java
Future<Integer> pendingRead = channel.read(buffer);
int received = pendingRead.get(2, TimeUnit.SECONDS);
```

This is a **snippet**, requiring a connected `channel` and a caller-prepared `buffer`; the method must handle checked exceptions. The timeout passed to `get` is the **waiter's** timeout.

```java
channel.read(buffer, 500, TimeUnit.MILLISECONDS, null,
    new CompletionHandler<Integer, Void>() {
        @Override
        public void completed(Integer count, Void ignored) {
            // Bytes received; -1 means EOF.
        }

        @Override
        public void failed(Throwable cause, Void ignored) {
            // I/O timeout: InterruptedByTimeoutException.
        }
    });
```

This is a **snippet** using timed read **directly**. In Java 17, the timed overloads of `AsynchronousSocketChannel.read/write` use `CompletionHandler`; there is no `read(ByteBuffer,long,TimeUnit)` overload returning a `Future` as some mistakenly assume.

### 1.2. Timeout <= 0 in Timed read/write

Timed read/write overloads specify that a timeout value **less than or equal to 0** means the operation **has no timeout applied via that parameter**. Therefore, if the overall deadline reaches 0, do not pass 0 expecting read/write to fail immediately: the application must **stop initiating I/O**, mark the request expired, and clean up.

## 2. Objects That Must Be Managed

- `AsynchronousSocketChannel`: stream connection (usually TCP); opens/connects/reads/writes asynchronously; has `shutdownInput`, `shutdownOutput`, `close`.
- `AsynchronousServerSocketChannel`: listener, asynchronously `bind`s and `accept`s.
- `AsynchronousChannel`: common contract for `Future`, `CompletionHandler`, cancellation, and close.
- `AsynchronousChannelGroup`: shares I/O resources/thread pools and dispatches `CompletionHandler`s for channels in the group.
- `Future<V>`: represents a pending, succeeded, failed, or cancelled result.
- `ByteBuffer`: read/write data; never modify concurrently before I/O finishes, and never assume it remains safe after timeout/cancel.
- `TimeUnit`: explicit time units to prevent confusing milliseconds with nanoseconds.

### 2.1. Limits on Outstanding Operations

An `AsynchronousSocketChannel` can read and write concurrently, yet at most **one outstanding read** and **one outstanding write**. If the prior read has not finished, a new read can throw `ReadPendingException`; a new write throws `WritePendingException`. A listener has only **one outstanding accept**, and a second accept while pending can throw `AcceptPendingException`.

All three commonly occur because the caller finished `get(timeout)` and wrongly assumed the old operation stopped.

## 3. Future Timeout Does Not Cancel `accept`

Suppose a server waits for a connection:

```java
Future<AsynchronousSocketChannel> accepting = server.accept();
try {
    accepting.get(100, TimeUnit.MILLISECONDS);
} catch (TimeoutException expected) {
    // Only caller's wait expired; accept may still be pending.
}
```

This is a snippet. After `get` times out, if the server keeps serving, **continue managing the same Future**; do not call another `accept()` while the old accept is still outstanding. If the application wants to stop the listener, the code owning the listener can call `server.close()`, causing the pending accept to fail with `AsynchronousCloseException`.

### 3.1. Program 1: Waiter Times Out, Yet Accept Completes Afterward

Save as `FutureWaitDeadlineDemo.java`:

```java
import java.net.InetAddress;
import java.net.InetSocketAddress;
import java.nio.channels.AsynchronousServerSocketChannel;
import java.nio.channels.AsynchronousSocketChannel;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

public class FutureWaitDeadlineDemo {
    public static void main(String[] args) throws Exception {
        try (AsynchronousServerSocketChannel server =
                 AsynchronousServerSocketChannel.open().bind(
                         new InetSocketAddress(InetAddress.getLoopbackAddress(), 0))) {
            Future<AsynchronousSocketChannel> accepting = server.accept();
            boolean timedOut = false;
            try {
                accepting.get(100, TimeUnit.MILLISECONDS);
            } catch (TimeoutException expected) {
                timedOut = true;
            }
            System.out.println("waitTimedOut=" + timedOut);
            System.out.println("acceptStillPending=" + !accepting.isDone());

            try (AsynchronousSocketChannel client = AsynchronousSocketChannel.open()) {
                client.connect(server.getLocalAddress()).get(2, TimeUnit.SECONDS);
                try (AsynchronousSocketChannel accepted =
                         accepting.get(2, TimeUnit.SECONDS)) {
                    System.out.println("acceptedLater=" + accepted.isOpen());
                }
            }
        }
    }
}
```

```bash
javac -encoding UTF-8 --release 17 FutureWaitDeadlineDemo.java
java FutureWaitDeadlineDemo
```

Verified stdout on JDK 17:

```text
waitTimedOut=true
acceptStillPending=true
acceptedLater=true
```

The server binds loopback and port 0 so the OS assigns an available port. During the first 100 ms no client connects, so `get` times out while `accepting` stays pending. When the client connects afterward, **the same original Future** returns the accepted socket successfully. The example does not call a second `accept`; both the accepted channel and client close via try-with-resources.

**Do not generalize timing 100% across every CI runner**: on heavily overloaded machines or under policies blocking loopback, scheduling/test environments can interfere; the program demonstrates the contract rather than measuring absolute latencies.

## 4. Timed I/O Can Leave an Inconsistent State

An actual timeout of `AsynchronousSocketChannel.read/write` has a major consequence absent from `Future.get(timeout)`: the Javadoc states that if the implementation cannot guarantee no bytes were read/written, the channel may enter an **implementation-specific error state**, causing subsequent reads or writes in the same direction to throw an unspecified runtime exception.

When a timed read/write times out, the state of the `ByteBuffer` or buffer list used is **undefined**. Do not read `buffer.position()` to assert how many bytes traversed the wire, do not call `buffer.clear()` assuming I/O recovered, and do not arbitrarily reuse that buffer while the channel remains open.

### 4.1. Program 2: `InterruptedByTimeoutException` via CompletionHandler

Save as `TimedReadHandlerDemo.java`:

```java
import java.net.InetAddress;
import java.net.InetSocketAddress;
import java.nio.ByteBuffer;
import java.nio.channels.AsynchronousServerSocketChannel;
import java.nio.channels.AsynchronousSocketChannel;
import java.nio.channels.CompletionHandler;
import java.nio.channels.InterruptedByTimeoutException;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicReference;

public class TimedReadHandlerDemo {
    public static void main(String[] args) throws Exception {
        try (AsynchronousServerSocketChannel server =
                 AsynchronousServerSocketChannel.open().bind(
                         new InetSocketAddress(InetAddress.getLoopbackAddress(), 0));
             AsynchronousSocketChannel client = AsynchronousSocketChannel.open()) {
            Future<AsynchronousSocketChannel> accepting = server.accept();
            client.connect(server.getLocalAddress()).get(2, TimeUnit.SECONDS);
            try (AsynchronousSocketChannel peer = accepting.get(2, TimeUnit.SECONDS)) {
                CountDownLatch finished = new CountDownLatch(1);
                AtomicReference<Throwable> error = new AtomicReference<>();
                ByteBuffer destination = ByteBuffer.allocate(16);
                client.read(destination, 150, TimeUnit.MILLISECONDS, null,
                        new CompletionHandler<Integer, Void>() {
                            @Override
                            public void completed(Integer count, Void ignored) {
                                error.set(new AssertionError("unexpected read: " + count));
                                finished.countDown();
                            }

                            @Override
                            public void failed(Throwable cause, Void ignored) {
                                error.set(cause);
                                finished.countDown();
                            }
                        });
                if (!finished.await(3, TimeUnit.SECONDS)) {
                    throw new AssertionError("handler deadline exceeded");
                }
                Throwable cause = error.get();
                if (!(cause instanceof InterruptedByTimeoutException)) {
                    throw new AssertionError("unexpected result", cause);
                }
                System.out.println("ioTimeout=InterruptedByTimeoutException");
                // Do not inspect/reuse destination after an I/O timeout.
            }
        }
    }
}
```

```bash
javac -encoding UTF-8 --release 17 TimedReadHandlerDemo.java
java TimedReadHandlerDemo
```

Verified stdout:

```text
ioTimeout=InterruptedByTimeoutException
```

The peer connects yet neither sends bytes nor closes while the read waits. The timed read expires after 150 ms and the `failed` callback receives `InterruptedByTimeoutException`. `CountDownLatch.await(3s)` only bounds how long **the test program waits for the callback**, rather than generating the I/O exception. The example does not reuse the buffer after timeout.

### 4.2. Retrying After a Timed Write Requires Protocol Design

A timed-out write **does not mean** the peer received no bytes. Resending a side-effecting request (like creating an order or debiting money) can cause duplicates. Use request IDs, idempotency keys, protocol ACKs, and reconciliation instead of immediately retrying the old `ByteBuffer`.

## 5. `Future.cancel(false)` and `cancel(true)`

`Future.cancel` manages Future state: if cancellation succeeds, threads calling `get` receive `CancellationException`. Yet whether underlying I/O **is actually cancelled depends on the provider/implementation**, as bytes may already have entered or left the socket.

| Call | How to interpret the result | Risk that cannot be ignored |
| --- | --- | --- |
| `cancel(false)` | Requests cancellation without requesting interruption via parameter | Cancelled Future does not prove physical I/O stopped |
| `cancel(true)` | May permit the provider to **close the channel** to stop I/O | May cause other pending operations to fail with `AsynchronousCloseException` |
| `future.isCancelled()` | Future accepted cancellation | Insufficient proof that buffer/stream was untouched |
| `future.isDone()` | Future reached a terminal state, including cancelled | Not a measurement that kernel I/O rolled back |

After cancelling a read/write, the documentation recommends discarding the buffers or ensuring they are not accessed while the channel stays open if the provider has not guaranteed their state. An easily auditable policy is closing the **owned channel** when the request is no longer usable.

### 5.1. Program 3: Cancelled Future and `get` Reporting `CancellationException`

Save as `CancelReadFutureDemo.java`:

```java
import java.net.InetAddress;
import java.net.InetSocketAddress;
import java.nio.ByteBuffer;
import java.nio.channels.AsynchronousServerSocketChannel;
import java.nio.channels.AsynchronousSocketChannel;
import java.util.concurrent.CancellationException;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;

public class CancelReadFutureDemo {
    public static void main(String[] args) throws Exception {
        try (AsynchronousServerSocketChannel server =
                 AsynchronousServerSocketChannel.open().bind(
                         new InetSocketAddress(InetAddress.getLoopbackAddress(), 0));
             AsynchronousSocketChannel client = AsynchronousSocketChannel.open()) {
            Future<AsynchronousSocketChannel> accepting = server.accept();
            client.connect(server.getLocalAddress()).get(2, TimeUnit.SECONDS);
            try (AsynchronousSocketChannel peer = accepting.get(2, TimeUnit.SECONDS)) {
                ByteBuffer buffer = ByteBuffer.allocate(8);
                Future<Integer> waiting = client.read(buffer);
                boolean cancelled = waiting.cancel(false);
                System.out.println("cancelAccepted=" + cancelled);
                System.out.println("futureCancelled=" + waiting.isCancelled());
                try {
                    waiting.get();
                    throw new AssertionError("expected cancellation");
                } catch (CancellationException expected) {
                    System.out.println("get=CancellationException");
                }
                // Closing, not cancel(false), is the final resource cleanup.
                // Never rely on buffer contents after cancellation.
            }
        }
    }
}
```

```bash
javac -encoding UTF-8 --release 17 CancelReadFutureDemo.java
java CancelReadFutureDemo
```

Verified stdout:

```text
cancelAccepted=true
futureCancelled=true
get=CancellationException
```

The peer stays open without sending data, so the read is pending before cancellation. `cancel(false)` returns true in the test and the Future transitions to cancelled. No further reads or buffer inspections occur; try-with-resources closes the connection. The test **does not** assert that underlying I/O stopped at the exact instant `cancel` was called.

## 6. Closing a Channel Causes Pending I/O to Fail

`AsynchronousChannel.close()` has the contract: outstanding operations fail with `AsynchronousCloseException`. After closing, new I/O fails with `ClosedChannelException`. With a failed operation's Future, `get` throws `ExecutionException` wrapping the cause.

Distinguish:
- `CancellationException` when the Future was cancelled;
- `ExecutionException` with `AsynchronousCloseException` when the channel closed while I/O was pending;
- Successful completion if I/O finished **before** close won the race;
- `ClosedChannelException` when initiating I/O on an already-closed channel.

### 6.1. Program 4: Closing a Socket with a Pending Read

Save as `ClosePendingReadDemo.java`:

```java
import java.net.InetAddress;
import java.net.InetSocketAddress;
import java.nio.ByteBuffer;
import java.nio.channels.AsynchronousCloseException;
import java.nio.channels.AsynchronousServerSocketChannel;
import java.nio.channels.AsynchronousSocketChannel;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;

public class ClosePendingReadDemo {
    public static void main(String[] args) throws Exception {
        try (AsynchronousServerSocketChannel server =
                 AsynchronousServerSocketChannel.open().bind(
                         new InetSocketAddress(InetAddress.getLoopbackAddress(), 0));
             AsynchronousSocketChannel client = AsynchronousSocketChannel.open()) {
            Future<AsynchronousSocketChannel> accepting = server.accept();
            client.connect(server.getLocalAddress()).get(2, TimeUnit.SECONDS);
            try (AsynchronousSocketChannel peer = accepting.get(2, TimeUnit.SECONDS)) {
                Future<Integer> pendingRead = client.read(ByteBuffer.allocate(16));
                client.close();
                try {
                    pendingRead.get(2, TimeUnit.SECONDS);
                    throw new AssertionError("read should fail when channel closed");
                } catch (ExecutionException expected) {
                    if (!(expected.getCause() instanceof AsynchronousCloseException)) {
                        throw new AssertionError("unexpected cause", expected);
                    }
                    System.out.println("pendingRead=AsynchronousCloseException");
                }
                System.out.println("clientOpen=" + client.isOpen());
            }
        }
    }
}
```

```bash
javac -encoding UTF-8 --release 17 ClosePendingReadDemo.java
java ClosePendingReadDemo
```

Run stdout:

```text
pendingRead=AsynchronousCloseException
clientOpen=false
```

The read is awaiting bytes, and `client.close()` causes it to fail; `Future.get` wraps `AsynchronousCloseException` inside `ExecutionException`. The channel is closed twice—by `close()` and try-with-resources—without reopening. Never take a clean `close` as proof the remote peer processed every message.

## 7. Closing a Listener With a Pending `accept`

`AsynchronousServerSocketChannel.accept()` returns `Future<AsynchronousSocketChannel>` or uses a `CompletionHandler`; it has **no** timed accept overload taking a `timeout` like read/write in Java 17. Hence `acceptFuture.get(timeout)` only bounds the waiter. To stop an application-owned listener, call `server.close()`.

### 7.1. Program 5: Pending Accept Terminated by Channel Close

Save as `ServerAcceptCloseDemo.java`:

```java
import java.net.InetAddress;
import java.net.InetSocketAddress;
import java.nio.channels.AsynchronousCloseException;
import java.nio.channels.AsynchronousServerSocketChannel;
import java.nio.channels.AsynchronousSocketChannel;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;

public class ServerAcceptCloseDemo {
    public static void main(String[] args) throws Exception {
        try (AsynchronousServerSocketChannel server =
                 AsynchronousServerSocketChannel.open().bind(
                         new InetSocketAddress(InetAddress.getLoopbackAddress(), 0))) {
            Future<AsynchronousSocketChannel> accepting = server.accept();
            server.close();
            try {
                accepting.get(2, TimeUnit.SECONDS);
                throw new AssertionError("accept should fail on close");
            } catch (ExecutionException expected) {
                if (!(expected.getCause() instanceof AsynchronousCloseException)) {
                    throw new AssertionError("unexpected cause", expected);
                }
                System.out.println("pendingAccept=AsynchronousCloseException");
            }
            System.out.println("serverOpen=" + server.isOpen());
        }
    }
}
```

```bash
javac -encoding UTF-8 --release 17 ServerAcceptCloseDemo.java
java ServerAcceptCloseDemo
```

Verified stdout:

```text
pendingAccept=AsynchronousCloseException
serverOpen=false
```

No client connected when closing, so the outstanding accept failed. In a real service, an intentional close error during shutdown must be distinguished from an unexpected network error.

## 8. No Two Outstanding Reads/Writes/Accepts

After `Future.get(timeout)`, an operation may still be pending. A new read on the same channel while the prior read has not finished throws `ReadPendingException`; a new write throws `WritePendingException`. A listener permits only one pending accept, and a second accept throws `AcceptPendingException`.

### 8.1. Program 6: Two Overlapping Reads

Save as `ReadPendingDemo.java`:

```java
import java.net.InetAddress;
import java.net.InetSocketAddress;
import java.nio.ByteBuffer;
import java.nio.channels.AsynchronousCloseException;
import java.nio.channels.AsynchronousServerSocketChannel;
import java.nio.channels.AsynchronousSocketChannel;
import java.nio.channels.ReadPendingException;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;

public class ReadPendingDemo {
    public static void main(String[] args) throws Exception {
        try (AsynchronousServerSocketChannel server =
                 AsynchronousServerSocketChannel.open().bind(
                         new InetSocketAddress(InetAddress.getLoopbackAddress(), 0));
             AsynchronousSocketChannel client = AsynchronousSocketChannel.open()) {
            Future<AsynchronousSocketChannel> accepting = server.accept();
            client.connect(server.getLocalAddress()).get(2, TimeUnit.SECONDS);
            try (AsynchronousSocketChannel peer = accepting.get(2, TimeUnit.SECONDS)) {
                Future<Integer> first = client.read(ByteBuffer.allocate(8));
                try {
                    client.read(ByteBuffer.allocate(8));
                    throw new AssertionError("second read should not start");
                } catch (ReadPendingException expected) {
                    System.out.println("secondRead=ReadPendingException");
                }
                client.close();
                try {
                    first.get(2, TimeUnit.SECONDS);
                    throw new AssertionError("read must fail on close");
                } catch (ExecutionException expected) {
                    if (!(expected.getCause() instanceof AsynchronousCloseException)) {
                        throw new AssertionError("unexpected cause", expected);
                    }
                    System.out.println("firstRead=AsynchronousCloseException");
                }
            }
        }
    }
}
```

```bash
javac -encoding UTF-8 --release 17 ReadPendingDemo.java
java ReadPendingDemo
```

Run stdout:

```text
secondRead=ReadPendingException
firstRead=AsynchronousCloseException
```

**Production design:** one read loop handles the read direction of each TCP connection, parses frames, and dispatches data to logical requests. One write queue handles writes sequentially, including partial writes. One read and one write may be outstanding simultaneously, yet never two competing reads or two competing writes in the same direction.

## 9. `InterruptedException` on a Waiter Is Not Equivalent to Closing the Channel

A thread waiting in `Future.get()` that receives `interrupt()` may throw `InterruptedException`. This pertains to **the waiting thread**, not a guarantee that underlying I/O was cancelled. When catching without propagating, you typically call `Thread.currentThread().interrupt()` to preserve the interrupt status.

### 9.1. Program 7: Waiter Interrupted, Accept Keeps Waiting

Save as `InterruptedWaitDemo.java`:

```java
import java.net.InetAddress;
import java.net.InetSocketAddress;
import java.nio.channels.AsynchronousServerSocketChannel;
import java.nio.channels.AsynchronousSocketChannel;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;

public class InterruptedWaitDemo {
    public static void main(String[] args) throws Exception {
        try (AsynchronousServerSocketChannel server =
                 AsynchronousServerSocketChannel.open().bind(
                         new InetSocketAddress(InetAddress.getLoopbackAddress(), 0))) {
            Future<AsynchronousSocketChannel> pending = server.accept();
            AtomicBoolean wasInterrupted = new AtomicBoolean(false);
            CountDownLatch waiting = new CountDownLatch(1);
            Thread waiter = new Thread(() -> {
                waiting.countDown();
                try {
                    pending.get();
                } catch (InterruptedException expected) {
                    wasInterrupted.set(true);
                    Thread.currentThread().interrupt();
                } catch (Exception other) {
                    throw new AssertionError(other);
                }
            }, "future-waiter");
            waiter.start();
            if (!waiting.await(1, TimeUnit.SECONDS)) {
                throw new AssertionError("waiter did not start");
            }
            waiter.interrupt();
            waiter.join(2000);
            if (waiter.isAlive()) throw new AssertionError("waiter did not stop");
            System.out.println("waitInterrupted=" + wasInterrupted.get());
            System.out.println("acceptStillPending=" + !pending.isDone());

            try (AsynchronousSocketChannel client = AsynchronousSocketChannel.open()) {
                client.connect(server.getLocalAddress()).get(2, TimeUnit.SECONDS);
                try (AsynchronousSocketChannel accepted =
                             pending.get(2, TimeUnit.SECONDS)) {
                    System.out.println("acceptedAfterInterrupt=" + accepted.isOpen());
                }
            }
        }
    }
}
```

```bash
javac -encoding UTF-8 --release 17 InterruptedWaitDemo.java
java InterruptedWaitDemo
```

Verified stdout:

```text
waitInterrupted=true
acceptStillPending=true
acceptedAfterInterrupt=true
```

The waiter is interrupted and restores its own interrupt flag; nothing cancelled the Future or closed the listener. The accept Future remains pending and later receives the client connection. Never rely solely on interrupting a caller to clean up a socket you own.

## 10. `AsynchronousChannelGroup`: Shutdown Is Not Closing a Channel

A group pools channels to share thread pools and completion callbacks. An application-created group can use `withFixedThreadPool`, `withCachedThreadPool`, or `withThreadPool`; channels bind via `AsynchronousSocketChannel.open(group)`/`AsynchronousServerSocketChannel.open(group)`.

Channels opened without specifying a group attach to the JVM-managed **default group**; never shut down the default group for a single request.

### 10.1. Orderly Shutdown: `group.shutdown()`

`shutdown()` marks the group to reject new channels. Once shut down, attempting to open a new channel bound to the group throws `ShutdownChannelGroupException`. However, **already-open channels are not automatically closed**; the group terminates only once its channels close, active completion handlers finish, and resources are released.

### 10.2. Forceful Shutdown: `group.shutdownNow()`

`shutdownNow()` closes open channels in the group. Outstanding I/O on them is affected by closure. Yet the Javadoc states it **does not attempt to interrupt completion handlers already running**. Call `awaitTermination` to wait for the group to finish terminating.

### 10.3. `group.awaitTermination`

`awaitTermination(t,unit)` returns `true` if terminated, `false` if time `t` elapses before termination; it can throw `InterruptedException`. It only **waits**; it does not escalate from orderly to forceful shutdown on its own.

## 11. Program 8: Orderly Shutdown and Closing the Listener Afterward

Save as `ChannelGroupLifecycleDemo.java`:

```java
import java.net.InetAddress;
import java.net.InetSocketAddress;
import java.nio.channels.AsynchronousChannelGroup;
import java.nio.channels.AsynchronousServerSocketChannel;
import java.nio.channels.ShutdownChannelGroupException;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;

public class ChannelGroupLifecycleDemo {
    public static void main(String[] args) throws Exception {
        AtomicInteger id = new AtomicInteger();
        AsynchronousChannelGroup group = AsynchronousChannelGroup.withFixedThreadPool(
                2, job -> new Thread(job, "io-group-" + id.incrementAndGet()));
        try {
            try (AsynchronousServerSocketChannel listener =
                     AsynchronousServerSocketChannel.open(group).bind(
                             new InetSocketAddress(InetAddress.getLoopbackAddress(), 0))) {
                group.shutdown();
                System.out.println("shutdown=" + group.isShutdown());
                System.out.println("listenerStillOpen=" + listener.isOpen());
                System.out.println("terminatedWhileOpen=" +
                        group.awaitTermination(100, TimeUnit.MILLISECONDS));
                try {
                    AsynchronousServerSocketChannel.open(group).close();
                    throw new AssertionError("new channel should be rejected");
                } catch (ShutdownChannelGroupException expected) {
                    System.out.println("newChannel=ShutdownChannelGroupException");
                }
            }
            System.out.println("terminatedAfterClose=" +
                    group.awaitTermination(3, TimeUnit.SECONDS));
        } finally {
            group.shutdownNow();
            group.awaitTermination(3, TimeUnit.SECONDS);
        }
    }
}
```

```bash
javac -encoding UTF-8 --release 17 ChannelGroupLifecycleDemo.java
java ChannelGroupLifecycleDemo
```

Verified stdout:

```text
shutdown=true
listenerStillOpen=true
terminatedWhileOpen=false
newChannel=ShutdownChannelGroupException
terminatedAfterClose=true
```

The group is marked shut down while the listener stays open, so `awaitTermination` temporarily returns false. After try-with-resources closes the listener, the group can terminate. `finally` ensures group cleanup continues on errors.

### 11.1. Ownership of the Executor/Thread Pool

If the application creates a group via `withThreadPool(ExecutorService)` or `withCachedThreadPool`, the executor should be **dedicated exclusively to the group** per contract. The Javadoc warns that external code shutting down the executor while the group is active causes unspecified behavior. Completion handlers must stay short so the pool does not starve and the group can terminate.

## 12. Program 9: Forceful Shutdown Closes Pending Accept

Save as `ChannelGroupForceShutdownDemo.java`:

```java
import java.net.InetAddress;
import java.net.InetSocketAddress;
import java.nio.channels.AsynchronousChannelGroup;
import java.nio.channels.AsynchronousCloseException;
import java.nio.channels.AsynchronousServerSocketChannel;
import java.nio.channels.AsynchronousSocketChannel;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;

public class ChannelGroupForceShutdownDemo {
    public static void main(String[] args) throws Exception {
        AsynchronousChannelGroup group = AsynchronousChannelGroup.withFixedThreadPool(
                2, runnable -> new Thread(runnable, "group-force-worker"));
        try {
            AsynchronousServerSocketChannel server =
                    AsynchronousServerSocketChannel.open(group).bind(
                            new InetSocketAddress(InetAddress.getLoopbackAddress(), 0));
            try (server) {
                Future<AsynchronousSocketChannel> future = server.accept();
                group.shutdownNow();
                try {
                    future.get(3, TimeUnit.SECONDS);
                    throw new AssertionError("accept should fail on group shutdownNow");
                } catch (ExecutionException expected) {
                    if (!(expected.getCause() instanceof AsynchronousCloseException)) {
                        throw new AssertionError("unexpected cause", expected);
                    }
                    System.out.println("accept=AsynchronousCloseException");
                }
                System.out.println("channelOpen=" + server.isOpen());
            }
            System.out.println("terminated=" +
                    group.awaitTermination(3, TimeUnit.SECONDS));
        } finally {
            group.shutdownNow();
            group.awaitTermination(3, TimeUnit.SECONDS);
        }
    }
}
```

```bash
javac -encoding UTF-8 --release 17 ChannelGroupForceShutdownDemo.java
java ChannelGroupForceShutdownDemo
```

Run stdout:

```text
accept=AsynchronousCloseException
channelOpen=false
terminated=true
```

`shutdownNow` closes the listener bound to the group, causing the outstanding accept to fail. Running completion handlers on other tasks may delay termination; therefore never claim `shutdownNow` always terminates instantaneously.

## 13. `shutdownInput`/`shutdownOutput` Are Half-Close, Not Close

TCP stream connections are bidirectional. `shutdownOutput()` signals that the local side will send no more bytes, allowing the peer to read all received data and then observe EOF. The local channel can **stay open** for reading the reverse direction. `shutdownInput()` stops local reading. `close()` is different: it closes the entire channel.

### 13.1. TCP Is a Byte Stream With No Message Boundaries

A 2-byte write does not force a corresponding read to return exactly 2 bytes; a read may receive 1 byte, 2 bytes, or more depending on networking/provider. Real protocols require framing/length-prefixes or reading to EOF per protocol contract.

### 13.2. Program 10: Half-Close After Sending "OK"

Save as `HalfCloseDemo.java`:

```java
import java.net.InetAddress;
import java.net.InetSocketAddress;
import java.nio.ByteBuffer;
import java.nio.charset.StandardCharsets;
import java.nio.channels.AsynchronousServerSocketChannel;
import java.nio.channels.AsynchronousSocketChannel;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;

public class HalfCloseDemo {
    public static void main(String[] args) throws Exception {
        try (AsynchronousServerSocketChannel server =
                 AsynchronousServerSocketChannel.open().bind(
                         new InetSocketAddress(InetAddress.getLoopbackAddress(), 0));
             AsynchronousSocketChannel client = AsynchronousSocketChannel.open()) {
            Future<AsynchronousSocketChannel> accepting = server.accept();
            client.connect(server.getLocalAddress()).get(2, TimeUnit.SECONDS);
            try (AsynchronousSocketChannel peer = accepting.get(2, TimeUnit.SECONDS)) {
                ByteBuffer message = ByteBuffer.wrap("OK".getBytes(StandardCharsets.UTF_8));
                while (message.hasRemaining()) {
                    int written = client.write(message).get(2, TimeUnit.SECONDS);
                    if (written <= 0) throw new AssertionError("no progress");
                }
                client.shutdownOutput();
                ByteBuffer received = ByteBuffer.allocate(8);
                int n = peer.read(received).get(2, TimeUnit.SECONDS);
                int eof = peer.read(received).get(2, TimeUnit.SECONDS);
                received.flip();
                System.out.println("payload=" +
                        StandardCharsets.UTF_8.decode(received));
                System.out.println("firstRead=" + n);
                System.out.println("eofAfterShutdownOutput=" + eof);
                System.out.println("channelStillOpen=" + client.isOpen());
            }
        }
    }
}
```

```bash
javac -encoding UTF-8 --release 17 HalfCloseDemo.java
java HalfCloseDemo
```

**Observed** stdout on JDK 17 on the test machine:

```text
payload=OK
firstRead=2
eofAfterShutdownOutput=-1
channelStillOpen=true
```

**Do not treat `firstRead=2` as a TCP contract.** That was the result on loopback during the test; on real networks a read may receive only a partial chunk. Replace it with a read loop until the full frame/EOF arrives in production. `client.isOpen=true` after half-close only indicates the channel remains open for the other direction; it does not permit writing further after `shutdownOutput()`.

## 14. `connect` Has No Timed Overload Like read/write

`AsynchronousSocketChannel.connect(SocketAddress)` returns `Future<Void>` or accepts a `CompletionHandler`, with no direct `connect(remote, 500, MILLISECONDS)` overload in Java 17. To bound waiting on connect, use `Future.get`:

```java
try (AsynchronousSocketChannel client = AsynchronousSocketChannel.open()) {
    Future<Void> connecting = client.connect(remote);
    connecting.get(connectTimeout, TimeUnit.MILLISECONDS);
    // Only read/write after connect succeeds.
} catch (TimeoutException expected) {
    // Future wait timed out; connect may still be pending.
    // try-with-resources closes this owned client.
}
```

This is a **snippet** with `SocketAddress remote` and `long connectTimeout` already declared; the method handles `IOException`, `InterruptedException`, and `ExecutionException`. Do not assume a connect timeout means the remote never received the connection attempt; close the owned client if no longer needed.

A successful TCP connect does not mean the TLS handshake or business request has completed. An overall deadline is needed for the entire session/request.

## 15. Overall Deadline Using `System.nanoTime()`

To prevent multiple operations from exceeding the SLA, capture a monotonic timestamp once:

```java
long started = System.nanoTime();
long budgetNanos = TimeUnit.SECONDS.toNanos(2);

// Before each step:
long remaining = budgetNanos - (System.nanoTime() - started);
if (remaining <= 0) {
    throw new TimeoutException("overall deadline exceeded");
}
future.get(remaining, TimeUnit.NANOSECONDS);
```

This is an in-method snippet with checked exception handling and `Future<?> future` declared. Never use wall-clock `System.currentTimeMillis` to measure elapsed time: the system clock can be adjusted. For huge durations handle overflow; for short budgets of a few seconds, subtracting `nanoTime` is the standard modern approach.

**Important point:** even when `Future.get` throws `TimeoutException` here, the underlying I/O **has not cancelled itself**. Upon reaching the overall deadline, the owner must close the channel, manage Futures/callbacks, and preserve request state.

### 15.1. Timeouts and Retries Can Multiply Total Time

If a client grants 2 seconds to connect, 2 seconds to write, 2 seconds to read, and then retries three times, the total time can greatly exceed the SLA. The overall deadline must decrease across every step and every retry, with capped attempts/backoff and without resetting the budget after errors.

### 15.2. When Read/Write Returns Partially

TCP does not preserve message boundaries. A `write` may return a count smaller than remaining buffer bytes; check `buffer.hasRemaining()` to continue **after the previous operation completes**. A `read` may receive a partial payload; parse framing and validate sizes. Each step uses the remaining deadline; `read=-1` signals EOF, not `read=0`.

## 16. CompletionHandler and Races

`CompletionHandler.completed`/`failed` may run on a thread in `AsynchronousChannelGroup`. Do not block callbacks for long with infinite `Future.get`, `Thread.sleep`, or heavy locks; doing so can cause starvation/deadlock and slow group shutdown.

**Timeout race:** an application-layer timer declares the request `TIMED_OUT` right as the I/O callback receives success. Use an `AtomicBoolean.compareAndSet(false,true)` so **only one** side publishes the outcome. Even if the callback loses the race, it remains responsible for cleaning up the socket/accepted channel it created.

**Buffer ownership:** never use the same `ByteBuffer` for two outstanding I/O operations; after cancel/timed timeout, never reuse it arbitrarily. Have one read owner and one write owner per session; issue a new read only after the old read callback finishes and state permits.

### 16.1. Illustrative State Machine

```text
NEW -> CONNECTING -> OPEN -> HALF_CLOSED -> CLOSING -> CLOSED
           |          |             |
           | failed   | timed-out   | complete
           v          v             v
         CLOSING    CLOSING       CLOSING
```

This is an application-layer model, not a built-in enum in the Java API. Races can occur among completion, timeout, cancellation, and close; the code must ensure a single outcome, release resources, and avoid accidentally closing a shared listener.

## 17. Key Exceptions Table

| Exception / State | Where | Proper Interpretation |
| --- | --- | --- |
| `TimeoutException` | `Future.get(timeout,unit)` | Caller stopped waiting; I/O may still be pending |
| `InterruptedByTimeoutException` | Timed read/write callback failure | I/O timeout; buffer/channel may be indeterminate |
| `CancellationException` | `Future.get` after successful cancel | Future cancelled; no rollback guaranteed |
| `InterruptedException` | Thread waiting on Future/group interrupted | Waiter interrupted; I/O not auto-cancelled |
| `ExecutionException` | Future completed with error | Inspect `getCause()` |
| `AsynchronousCloseException` | Channel closed while I/O pending | Outstanding operation failed |
| `ClosedChannelException` | I/O after channel closed | Channel already closed |
| `ReadPendingException` | Second read while read outstanding | Only one read at a time |
| `WritePendingException` | Second write while write outstanding | Only one write at a time |
| `AcceptPendingException` | Second accept on listener | Only one accept at a time |
| `NotYetConnectedException` | Read/write before connect | Connect not finished |
| `ConnectionPendingException` | Connect while connect pending | Do not duplicate connects |
| `ShutdownChannelGroupException` | Opening channel on shut-down group | Group rejects new channels |

Example of classifying `ExecutionException`:

```java
try {
    pending.get(1, TimeUnit.SECONDS);
} catch (ExecutionException failure) {
    Throwable cause = failure.getCause();
    if (cause instanceof AsynchronousCloseException) {
        // Operation may have failed because the channel was closed.
    } else {
        // Handle a different I/O failure.
    }
}
```

This is a snippet with `Future<?> pending` and appropriate imports, where the caller handles other checked exceptions. **Never** assume every `ExecutionException` is a timeout/close.

### 17.1. `SO_TIMEOUT` Is Not a General Deadline Setting for NIO.2 Async Sockets

`AsynchronousSocketChannel` defines its own timed read/write overloads rather than a blocking `Socket`-style `SO_TIMEOUT` socket option applying automatically to all I/O. Use timed operations, Future wait deadlines, and overall deadlines at the right layers.

## 18. Service Shutdown Sequence

If the application owns the listener, accepted channels, and a custom group:
1. Transition server state to `STOPPING`, stop accepting new work.
2. Close the listener to stop accepting and fail outstanding accepts.
3. Optionally grant active connections a grace period bounded by the overall deadline.
4. Once grace expires: close remaining open owned sockets.
5. Call `group.shutdown()` for orderly shutdown, then bounded `awaitTermination`.
6. If the group has not terminated upon expiration, call `group.shutdownNow()` and await boundedly again.
7. Never shut down an executor used by the group under a separate lifecycle.
8. Log shutdown errors, still-running callback jobs, and unreleased resources; do not claim force-stop interrupted handlers.
9. Never close the JVM default group or a shared group when the method does not own it.

### 18.1. Ownership of Channels and Groups

A method receiving an `AsynchronousSocketChannel` from a caller **does not automatically** have permission to close that channel when a single short request times out. The contract must state clearly who owns closure and whether multiple requests are multiplexed. For a dedicated socket created for one request, try-with-resources and close-on-deadline are usually appropriate.

## 19. Common Misconceptions

| Misconception | Why It Is Wrong | Correct Approach |
| --- | --- | --- |
| `get(timeout)` is an I/O timeout | Only limits the waiter | Timed read/write or close owned channel |
| `get` timeout auto-cancels `accept` | Accept remains pending | Retain Future or close listener |
| Cancelled Future means bytes rolled back | Underlying I/O not guaranteed cancelled | Protocol ACK/idempotency |
| `cancel(true)` never affects the channel | Can close the channel | Account for other I/O |
| Timed read timeout leaves buffer intact | Buffer state undefined | Discard/close, do not retry blindly |
| Interrupting waiter closes socket | Does not cancel underlying I/O | Ownership cleanup |
| Two reads on one socket are allowed | `ReadPendingException` | Single read loop |
| `group.shutdown` closes all channels | Does not | Close channels, await |
| `shutdownNow` interrupts all callbacks | Not guaranteed | Non-blocking callbacks, bounded await |
| `shutdownOutput` equals `close` | One-way half-close | Choose per protocol |
| TCP write is a message boundary | TCP is a stream | Framing and read loop |
| `SO_TIMEOUT` is the solution for async | Wrong API | Timed overloads/deadlines |
| Every retry gets a fresh full timeout | Total exceeds SLA | Remaining budget from one start timestamp |
| Close is a peer ACK | Does not mean peer processed | Application ACK/idempotency |

## 20. Code Review Checklist

1. Are `AsynchronousSocketChannel`/`AsynchronousServerSocketChannel` used appropriately?
2. Is `Future.get` timeout mistaken for I/O cancellation?
3. Does code handle Futures remaining pending after a wait timeout?
4. Is a second accept/read/write called while the previous operation is incomplete?
5. Is an overall deadline used across connect, read, write, frame parsing, and retries?
6. Do deadlines use `System.nanoTime` instead of wall-clock time?
7. Do timed reads/writes handle `InterruptedByTimeoutException` in callbacks?
8. After timeout/cancel, is unfounded reuse of `ByteBuffer`/channel avoided?
9. Is the team aware `cancel(true)` may close the channel?
10. Are `CancellationException` and `TimeoutException` distinguished?
11. Is `InterruptedException` on waiters propagated or its interrupt flag restored?
12. Are Future I/O failures inspected via `ExecutionException.getCause()`?
13. Is resource ownership of sockets and listeners explicit?
14. Are accepted sockets left ownerless after a race closed?
15. Are writes serialized and partial progress handled?
16. Is there a single read loop and appropriate framing?
17. Do callbacks avoid long blocking operations?
18. Is there a single-completion guard when timers and callbacks race?
19. Is `shutdown()` used correctly (knowing it does not close channels)?
20. Are `shutdownNow` and bounded `awaitTermination` handled?
21. Is closing groups/executors owned by others avoided?
22. Is `shutdownOutput` distinguished from `close`?
23. Do retries of side-effecting requests use idempotency/ACKs?
24. Do tests use loopback and port 0 without depending on DNS/Internet?
25. Are all channels/groups closed so the JVM does not hang?
26. Are errors logged by category without exposing sensitive information?

## 21. Self-Check Questions

**1.** Does `Future.get(100,MILLISECONDS)` timing out stop a read? — **No**, only the waiter stops waiting.

**2.** What does a timed read report? — `InterruptedByTimeoutException` in the failure callback.

**3.** Do timed read/write have a `Future` overload taking a timeout directly? — **No**, timed overloads use `CompletionHandler`.

**4.** Is a buffer trustworthy after a timed operation timeout? — Not necessarily; its state may be undefined.

**5.** Does `cancel(false)` succeeding mean I/O rolled back? — **No**.

**6.** What can `cancel(true)` do? — It may **close the channel**.

**7.** What does `Future.get` throw after successful cancellation? — `CancellationException`.

**8.** What error does a Future report if the channel closes while a read is pending? — `ExecutionException` with cause `AsynchronousCloseException`.

**9.** Can you start a new read before the previous read ends? — No, `ReadPendingException`.

**10.** Does interrupting a thread waiting on `Future.get` automatically cancel the Future? — **No**.

**11.** Does `group.shutdown()` automatically close the listener? — **No**.

**12.** Does `group.shutdownNow()` interrupt running callbacks? — Not guaranteed.

**13.** What does `group.awaitTermination` return upon expiration? — `false`.

**14.** Does `shutdownOutput()` close the whole channel? — No, it half-closes the sending direction.

**15.** Does a 2-byte `write` force a `read` to return 2 bytes? — No; TCP is a byte stream.

**16.** Why is an overall deadline needed? — Individual timeouts/retries can accumulate beyond the SLA.

**17.** What is required to retry a request whose write timed out? — Protocol ACK, idempotency/reconciliation.

**18.** How does `InterruptedByTimeoutException` differ from `TimeoutException`? — The first comes from **timed I/O**, the second from **caller wait**.

**19.** Why can `acceptStillPending` be true after a `get` timeout? — Because `get` does not cancel accept.

**20.** Why shouldn't a timeout helper close a shared listener? — The resource is not owned by that helper.

## 22. Practice Exercises

### A. Future Wait Timeout

Run `FutureWaitDeadlineDemo`, lowering 100 ms to 50 ms. Explain why accept can still receive the connection.

### B. Real Timed Read

Run `TimedReadHandlerDemo`, increasing the timeout to 300 ms; distinguish the `CountDownLatch` timeout from `InterruptedByTimeoutException`.

### C. Cancel Future

Run `CancelReadFutureDemo` and check `isCancelled`. Explain why you cannot assert bytes were rolled back.

### D. Channel Close

Run `ClosePendingReadDemo` and `ServerAcceptCloseDemo`. Classify `ExecutionException.getCause()`.

### E. Outstanding Limit

Run `ReadPendingDemo`; design a read loop that submits a new read only after the previous callback completes.

### F. Waiter Interrupt

Run `InterruptedWaitDemo`. Why does restoring the interrupt flag not close the listener?

### G. Group Shutdown

Run `ChannelGroupLifecycleDemo` and `ChannelGroupForceShutdownDemo`. Compare `shutdown`, `shutdownNow`, and `awaitTermination`.

### H. Half-Close

Run `HalfCloseDemo` and rewrite it as a read-until-EOF loop so it does not depend on `firstRead=2`.

### I. Overall Deadline

Design connect → write → read response with a single 2-second budget, decrementing via `System.nanoTime()` and closing the request-owned socket upon expiration.

### J. Callback Race

Use `AtomicBoolean.compareAndSet(false,true)` so a timer and an I/O callback cannot both complete the same request twice.

## 23. Official Java SE 17 Documentation

- [AsynchronousChannel](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/channels/AsynchronousChannel.html): cancellation and close semantics.
- [AsynchronousSocketChannel](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/channels/AsynchronousSocketChannel.html): timed read/write, error states, shutdown input/output.
- [AsynchronousServerSocketChannel](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/channels/AsynchronousServerSocketChannel.html): pending accept.
- [AsynchronousChannelGroup](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/channels/AsynchronousChannelGroup.html): `shutdown`, `shutdownNow`, `awaitTermination`.
- [CompletionHandler](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/channels/CompletionHandler.html): `completed`/`failed`.
- [Future](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/Future.html): `get`/`cancel`/`isDone`/`isCancelled`.
- [TimeUnit](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/TimeUnit.html): time units.
- [InterruptedByTimeoutException](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/channels/InterruptedByTimeoutException.html): I/O timeout.
- [AsynchronousCloseException](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/channels/AsynchronousCloseException.html): close while I/O is outstanding.

**Key takeaway:** `Future.get(timeout)` only bounds **the caller's wait time**; timed read/write has separate semantics and risks indeterminate buffer/channel state; `cancel` does not guarantee immediate kernel I/O termination; `close` terminates resources per ownership; group `shutdown`/`shutdownNow` have distinct scopes. Combine overall deadlines, one pending read/write per direction, `CompletionHandler` management, owner-based resource cleanup, and idempotent retries to build safe asynchronous Java network applications.