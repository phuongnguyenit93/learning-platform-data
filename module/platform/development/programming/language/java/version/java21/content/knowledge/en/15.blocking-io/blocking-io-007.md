# Propagating cancellation through interruptible I/O calls

In Java, a request to cancel a task is typically propagated through the interruption mechanism. When a task is waiting on an interruptible I/O operation, an interrupt can wake the waiting thread so the task terminates and releases resources. However, not all I/O APIs respond to `Thread.interrupt()` in the same way.

For channels implementing `InterruptibleChannel`, if a thread is interrupted while blocked in an I/O operation, the channel is closed, the interrupt status is preserved, and the operation throws `ClosedByInterruptException`. Java 21 also has specific behavior for socket I/O running on virtual threads. It is important to distinguish these cases from standard `InputStream`/`Reader`, closing a channel from another thread, and canceling a `Future`.

## 1. Cancellation and interruption are two related concepts

Cancellation is an application-level decision that a unit of work no longer needs to continue. Interruption is Java's cooperative signal asking a thread to stop waiting or check whether it should terminate.

A typical cancellation flow proceeds as follows:

```text
Caller requests cancellation
        |
        v
Future.cancel(true) or shutdownNow()
        |
        v
Worker receives interrupt
        |
        v
Interruptible I/O operation is woken up
        |
        v
Task cleans up resources and terminates
```

An interrupt is not a forced thread kill command. The task must reach an interruptible point, inspect its interrupt status, or handle the exception raised by a blocking operation. If the task is calling an API that does not support interruption, the signal may not terminate that call immediately.

## 2. How interrupt status works

Every thread has an interrupt status. You can send an interrupt request to another thread via `interrupt()` and inspect the status via `isInterrupted()`:

```java
Thread worker = Thread.ofPlatform().start(() -> {
    while (!Thread.currentThread().isInterrupted()) {
        doSmallUnitOfWork();
    }

    releaseResources();
});

worker.interrupt();
```

`isInterrupted()` only reads the status without clearing it. Conversely, `Thread.interrupted()` is a static method that checks the current thread's status and clears the interrupt flag:

```java
if (Thread.interrupted()) {
    // Interrupt received; current status has been cleared.
}
```

Do not call `Thread.interrupted()` casually just to inspect status. Clearing the flag can prevent upper call layers from recognizing the cancellation request.

Blocking methods like `Thread.sleep`, `Object.wait`, `Thread.join`, and many `BlockingQueue` methods respond to interrupts by throwing `InterruptedException`. When this exception is propagated to callers, those layers can decide to terminate the task. If you cannot propagate the exception outward, restore the interrupt status:

```java
try {
    queue.take();
} catch (InterruptedException e) {
    Thread.currentThread().interrupt();
    return;
}
```

For `InterruptibleChannel` I/O operations, the interrupt signal is represented by a different I/O exception; do not expect `InterruptedException` from a channel's `read()` or `write()`.

## 3. I/O on InterruptibleChannel

`java.nio.channels.InterruptibleChannel` defines the contract for channels that can be closed due to interruption. Channels such as `SocketChannel`, `FileChannel`, and `DatagramChannel` implement this contract.

Under the `InterruptibleChannel` contract, if a thread is interrupted while blocked in an I/O operation on the channel:

1. The channel is closed.
2. The thread's interrupt status is set.
3. The I/O operation terminates with `ClosedByInterruptException`.

`ClosedByInterruptException` is a subclass of `AsynchronousCloseException`. It indicates that the channel was closed because the very thread performing I/O received an interrupt.

Example reading from `SocketChannel` in blocking mode:

```java
import java.io.IOException;
import java.net.InetSocketAddress;
import java.nio.ByteBuffer;
import java.nio.channels.ClosedByInterruptException;
import java.nio.channels.SocketChannel;

static void readFromServer() throws IOException {
    try (SocketChannel channel = SocketChannel.open()) {
        channel.connect(new InetSocketAddress("localhost", 9000));

        ByteBuffer buffer = ByteBuffer.allocate(4096);
        while (channel.read(buffer) != -1) {
            buffer.flip();
            consume(buffer);
            buffer.clear();
        }
    } catch (ClosedByInterruptException e) {
        // Channel has been closed and interrupt status is set.
        // Propagate so the caller recognizes the I/O operation was canceled.
        throw e;
    }
}

static void consume(ByteBuffer buffer) {
    // Process data read.
}
```

When `channel.read(buffer)` is blocked and the thread is interrupted, the channel is closed. The `try-with-resources` block still ensures resource cleanup when exiting the method; closing an already-closed channel a second time is safe.

### Distinguishing exceptions when a channel closes

| Situation | Typical outcome |
|---|---|
| Thread blocked in channel I/O receives an interrupt | `ClosedByInterruptException`; interrupt status is set and channel closes |
| Another thread closes the channel while the current thread is blocked in I/O | `AsynchronousCloseException` |
| Invoking an operation on an already closed channel | Typically `ClosedChannelException` |
| Reading from a channel and input ends normally | The read method may return `-1`, depending on channel type |

Do not lump every case together as `InterruptedException`. For channels, `ClosedByInterruptException` is a key signal for identifying I/O aborted due to interruption.

## 4. Propagating cancellation from Future to I/O

When a task is submitted to an executor, `Future.cancel(true)` requests canceling the task. If the task is running, the `true` argument lets the executor send an interrupt to the executing thread. If the task is blocked on an `InterruptibleChannel`, the interrupt can close the channel and make I/O throw `ClosedByInterruptException`.

```java
import java.io.IOException;
import java.io.UncheckedIOException;
import java.net.InetSocketAddress;
import java.nio.ByteBuffer;
import java.nio.channels.SocketChannel;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

try (ExecutorService executor = Executors.newFixedThreadPool(2)) {
    Future<?> readTask = executor.submit(() -> {
        try (SocketChannel channel = SocketChannel.open(
                new InetSocketAddress("localhost", 9000))) {
            ByteBuffer buffer = ByteBuffer.allocate(4096);
            while (channel.read(buffer) != -1) {
                buffer.clear();
            }
        } catch (IOException e) {
            throw new UncheckedIOException(e);
        }
    });

    // When business logic no longer needs the read result:
    readTask.cancel(true);
}
```

`cancel(true)` is a cancellation request, not a guarantee that the task has already stopped when the method returns. The `Future` transitions to the cancelled state; the running thread receives an interrupt and must get a chance to exit the blocking operation and complete cleanup. If the task uses an I/O API that does not support interruption, it may keep running.

If you need to observe business errors of an uncanceled task, hold the `Future` and call `get()`. When `cancel(true)` succeeds, `get()` throws `CancellationException`; it does not return the worker's `ClosedByInterruptException`. The worker exception is the I/O-layer cause, while `CancellationException` is the `Future` API status.

`ExecutorService.shutdownNow()` also attempts to interrupt running tasks. In contrast, `shutdown()` and `ExecutorService.close()` perform an orderly shutdown, allowing submitted tasks to complete; do not call them expecting immediate interruption of blocked I/O calls.

## 5. Closing a channel from the owning thread to cancel I/O

The thread waiting on I/O is not always the one that receives an interrupt. Another way to cancel is for the resource-managing thread to close the channel. If one thread is blocked on a channel and another calls `close()`, the waiting operation is woken up and typically ends with `AsynchronousCloseException`.

This pattern is useful when a component owns the channel and needs to cancel worker activity:

```java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.AsynchronousCloseException;
import java.nio.channels.ClosedByInterruptException;
import java.nio.channels.SocketChannel;

final class ChannelReader implements Runnable {
    private final SocketChannel channel;

    ChannelReader(SocketChannel channel) {
        this.channel = channel;
    }

    @Override
    public void run() {
        ByteBuffer buffer = ByteBuffer.allocate(4096);
        try {
            while (channel.read(buffer) != -1) {
                buffer.clear();
            }
        } catch (ClosedByInterruptException e) {
            // Interrupt status is set; channel was closed due to interrupt.
            handleCancellation(e);
        } catch (AsynchronousCloseException e) {
            // Another thread closed the channel while the worker was waiting.
            handleCancellation(e);
        } catch (IOException e) {
            handleReadFailure(e);
        }
    }

    void cancel() throws IOException {
        channel.close();
    }

    private void handleReadFailure(IOException error) {
        // Log or propagate error to caller.
    }

    private void handleCancellation(IOException reason) {
        // Clean up or record cancellation per application policy.
    }
}
```

When `cancel()` closes the channel, the reading worker may receive `AsynchronousCloseException`. If the worker itself is interrupted, it may receive `ClosedByInterruptException`. Both cases should be accounted for in cleanup and logging logic; do not treat them as ordinary connection failures if they result from an intentional cancellation request.

Closing a channel affects every user of that channel. If multiple tasks share one channel, canceling one task by closing the channel can cause other tasks to fail. The most controllable design is for each task to own its own channel or to have a single component explicitly managing channel lifecycles.

## 6. Socket APIs and differences between platform threads and virtual threads

Not every socket API exhibits identical interruption behavior across all thread types. Java 21 includes dedicated support for blocking socket I/O running on virtual threads.

| API and environment | Behavior when thread is interrupted while blocked |
|---|---|
| `SocketChannel`/`FileChannel` implementing `InterruptibleChannel` | Channel closes; I/O operation throws `ClosedByInterruptException`; interrupt status is set |
| `Selector.select()` | Returns immediately and preserves interrupt status; does not automatically close registered channels |
| Blocking I/O of `Socket`, `ServerSocket`, `DatagramSocket` on virtual threads in Java 21 | Virtual thread is woken up; corresponding socket is closed and operation fails with `SocketException` |
| Blocking I/O on general `InputStream`/`Reader` APIs | No general guarantee that `Thread.interrupt()` will abort the I/O call |

JEP 444 added interruptibility for blocking socket operations when invoked from virtual threads, including `Socket.connect`, reading from `Socket.getInputStream()`, writing to `Socket.getOutputStream()`, `ServerSocket.accept()`, and `DatagramSocket.receive()`. If a virtual thread is interrupted while waiting in one of these operations, the thread is woken up with `SocketException` and the corresponding socket is closed. This behavior helps cancellation work more naturally in sequential blocking code.

Do not extrapolate virtual thread behavior to platform threads. For `java.net.Socket` blocking I/O on platform threads, use `Socket.close()` from the owning component or an appropriate timeout to wake a waiting call; do not assume `Thread.interrupt()` alone cancels every call.

Example with a virtual thread:

```java
import java.io.IOException;
import java.net.InetSocketAddress;
import java.net.Socket;

Thread client = Thread.ofVirtual().start(() -> {
    try (Socket socket = new Socket()) {
        socket.connect(new InetSocketAddress("localhost", 9000));
        int value = socket.getInputStream().read();
        System.out.println(value);
    } catch (IOException e) {
        // May be SocketException caused by interrupting the virtual thread.
        handleSocketFailure(e);
    }
});

// When the client no longer needs to continue reading:
client.interrupt();
```

If you need to distinguish cancellation from network errors, the application layer should track cancellation request state and classify exceptions based on that context. Do not treat every `SocketException` as cancellation, because connection failures or other socket errors can also raise this exception.

## 7. Selector and non-blocking I/O operations

With a `SelectableChannel` in non-blocking mode, read/write operations usually return immediately rather than waiting for data. A thread can wait for readiness events using `Selector.select()`.

If a thread blocked in `select()` receives an interrupt, `select()` returns immediately and the interrupt status is set. This mechanism is similar to calling `wakeup()` to wake the selector, though it does not mean registered channels are closed:

```java
import java.nio.channels.Selector;

try (Selector selector = Selector.open()) {
    while (!Thread.currentThread().isInterrupted()) {
        int ready = selector.select();

        if (Thread.currentThread().isInterrupted()) {
            break;
        }

        if (ready == 0) {
            continue;
        }

        processSelectedKeys(selector);
    }
}
```

Applications using a selector must check interrupt status after `select()` returns and exit the loop according to cancellation policy. If registered channels need to be closed, perform cleanup separately. For applications requiring deadlines or timeouts, use `select(timeout)` and re-check work status after each wakeup.

## 8. When I/O APIs do not support interruption

Traditional I/O APIs such as `InputStream.read()` or `Reader.read()` provide no universal guarantee that an interrupt will wake a waiting thread. Actual behavior depends on the implementation and resource type. For socket I/O on platform threads, closing the socket from a managing thread is the supported cancellation method; for some other data sources, use timeouts or APIs with dedicated cancellation mechanisms.

Common approaches include:

- **Closing the resource from the owning thread:** close the `Socket`, channel, or stream to release the waiting thread, following the specific API contract.
- **Setting timeouts:** use connect/read timeouts supported by the API so calls finish within bounded time.
- **Using NIO interruptible channels:** choose `SocketChannel`, `FileChannel`, or suitable channels when you want interrupts to act as a cancellation signal.
- **Using asynchronous APIs with dedicated cancellation:** track the `Future` or handle returned by the API and invoke documented cancel/close methods.
- **Chunking work:** if the API supports chunked reads, check interrupt status between reads; this does not unblock an individual blocked read if the call itself lacks cancellation support.

Do not wrap a non-interruptible API in a `Future` and assume `cancel(true)` will automatically abort I/O. `Future.cancel(true)` only sends an interrupt signal; the blocked API must still support it or be closed through another mechanism.

For instance, with `Socket` running on a platform thread, you can set timeouts for connect and read operations:

```java
import java.io.IOException;
import java.net.InetSocketAddress;
import java.net.Socket;

try (Socket socket = new Socket()) {
    socket.connect(new InetSocketAddress("localhost", 9000), 5_000);
    socket.setSoTimeout(5_000);
    int value = socket.getInputStream().read();
}
```

`connect(..., timeout)` bounds connection establishment time; `setSoTimeout` bounds read wait time on the socket. Upon expiration, the read throws `SocketTimeoutException`. Timeouts help calls terminate in finite time, but they are not the same as interrupts and do not by themselves represent a business cancellation request.

## 9. Exception handling and cleanup principles

When propagating cancellation across layers, preserve the meaning of the cancellation signal:

1. Do not catch `InterruptedException` and ignore it. If you cannot propagate it, restore interrupt status via `Thread.currentThread().interrupt()`.
2. With `ClosedByInterruptException`, the channel contract has already set interrupt status. Propagate it or convert it into an application cancellation state without clearing the interrupt flag.
3. Distinguish `AsynchronousCloseException` (another thread closed the resource) from `ClosedByInterruptException` (the I/O thread itself was interrupted).
4. Place channel/socket closing in the component owning the resource lifecycle. Avoid letting multiple tasks close the same resource without clear rules.
5. Ensure `finally` or try-with-resources frees buffers, channels, sockets, and related resources when a task terminates abnormally.
6. Never attempt to forcibly kill threads. Safe cancellation relies on interruption, closing resources per contract, or API-specific cancellation mechanisms.

Example preserving interrupt status when passing exceptions to the application layer:

```java
static void readData(SocketChannel channel) throws IOException {
    try {
        ByteBuffer buffer = ByteBuffer.allocate(1024);
        while (channel.read(buffer) >= 0) {
            buffer.clear();
        }
    } catch (ClosedByInterruptException e) {
        // Interrupt status is already set per the InterruptibleChannel contract.
        throw e;
    }
}
```

There is no need to call `Thread.currentThread().interrupt()` again in this catch block because the channel already set the interrupt status. If another layer deliberately clears the flag via `Thread.interrupted()`, that layer must have a clear reason and take responsibility for propagating the cancellation information onward.

## 10. Checklist for propagating cancellation through I/O

- [ ] Verify whether the specific I/O API supports interruption.
- [ ] For `InterruptibleChannel`, handle `ClosedByInterruptException` and understand that the channel has been closed.
- [ ] Distinguish interruption from another thread calling `close()`.
- [ ] Understand that `Future.cancel(true)` only sends an interrupt request and does not guarantee immediate task termination.
- [ ] Do not call `shutdown()` or `ExecutorService.close()` expecting running tasks to be interrupted.
- [ ] For socket I/O, account separately for platform threads vs. virtual threads in Java 21.
- [ ] With selectors, check interrupt status after `select()` returns and clean up channels separately.
- [ ] For non-interruptible APIs, configure timeouts or an explicit close/cancel mechanism.
- [ ] Do not swallow `InterruptedException` or unintentionally clear interrupt status.
- [ ] Resources have clear ownership and are always closed when cancellation occurs.

## References

- [InterruptibleChannel — Java SE 21 API](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/nio/channels/InterruptibleChannel.html): contract for closing channels and `ClosedByInterruptException` when a blocked thread is interrupted.
- [ClosedByInterruptException — Java SE 21 API](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/nio/channels/ClosedByInterruptException.html): exception indicating a channel was closed due to interruption.
- [AsynchronousCloseException — Java SE 21 API](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/nio/channels/AsynchronousCloseException.html): exception thrown when a channel is closed while another thread is blocked in I/O.
- [Selector — Java SE 21 API](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/nio/channels/Selector.html): `select()` behavior when a thread is interrupted or the selector is woken up.
- [Socket — Java SE 21 API](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/net/Socket.html): blocking socket I/O, timeouts, and socket close behavior.
- [JEP 444: Virtual Threads](https://openjdk.org/jeps/444): interrupt support for blocking socket I/O on virtual threads in Java 21.
- [Future — Java SE 21 API](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/Future.html): `cancel(boolean)` contract and task cancellation state.
