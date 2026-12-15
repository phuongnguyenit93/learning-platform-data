# Closing or cancelling a UDP task waiting on I/O per the API contract (Java 15+)

## 1. Why "cancelling a task" does not equal "unblocking a receive call"

UDP is a datagram transport protocol **without TCP-style connection streams**. A Java program can send a datagram and then wait to receive a datagram using `DatagramSocket.receive(DatagramPacket)` or `DatagramChannel.receive(ByteBuffer)`. If no packet arrives, the receiving thread can wait for a very long time or indefinitely.

When an application needs to stop a service, cancel a request, reload configuration, or shut down a listener, imprecise patterns easily appear:

```java
// Illustrates AN UNRELIABLE APPROACH in an app with existing variables.
future.cancel(true);          // Not guaranteed to unblock every kind of UDP receive.
running = false;              // Only flips a flag; does not wake a waiting syscall.
receiverThread.interrupt();   // Behavior depends on API/socket/channel and thread type.
```

The variables above are illustrative only, **not a standalone program**. A task marked "cancelled" in a `Future` may still have running code, or a thread may remain stuck inside an I/O call. To stop properly, read **the contract of the exact API being used**.

This lesson focuses on four current mechanisms:

1. **`DatagramSocket.close()`:** closes the socket resource; a thread blocked in `DatagramSocket.receive()` is woken with `SocketException`.
2. **`DatagramSocket.setSoTimeout(milliseconds)`:** sets a maximum wait time for **each receive call**; on expiration it throws `SocketTimeoutException`, and **the socket remains usable**.
3. **`DatagramChannel` and interrupt/close:** an `InterruptibleChannel`; interrupting a blocked thread can **close the channel** and throw `ClosedByInterruptException`; another thread closing the channel can make receive throw `AsynchronousCloseException`.
4. **`Selector.wakeup()`:** wakes an NIO selection loop **without automatically closing** `Selector` or `DatagramChannel`; suited for notifying an event loop of state changes.

These are different contracts regarding **whether resources stay open or close**, **exception types**, and **reusability**. Do not lump every operation into one `cancel()` method and guess identical consequences.

## 2. Distinguishing task, thread, socket, channel, and selector

A UDP application has multiple layers of objects:

```text
Application receives stop/cancel command
          |
          +--> running flag / lifecycle state
          |
          +--> Future / ExecutorService / Thread
          |           |
          |           +--> running task code
          |                       |
          |                       +--> DatagramSocket.receive(packet)
          |                       |             or
          |                       +--> DatagramChannel.receive(buffer)
          |
          +--> socket/channel as the I/O resource
          |
          +--> Selector.select(...) (if using NIO non-blocking)
```

Identify **what you actually want to cancel**:

- **Cancel interest in processing:** a client no longer wants the result; marking a future cancelled may suffice logically, but might not stop the underlying I/O.
- **Stop a single wait:** want the thread to exit `receive` or `select`. There must be a wakeup mechanism promised by the API.
- **Permanently close a UDP listener:** usually requires flipping the running flag, then **closing** the socket/channel, and then waiting for the thread to actually finish.
- **Keep the socket alive to continue handling traffic:** do not close a shared socket just because one request expired; use **timeouts, a non-blocking selector, or separate per-request timeout tracking**.

**UDP has no EOF signal like reading a TCP stream.** Do not expect `receive()` to return `-1` when "the peer closes the connection": UDP has no byte stream with EOF. If the application needs a shutdown message over UDP, that is a custom **application protocol**; setting `running=false` likewise does not synthesize a datagram to make a waiting call return.

## 3. Matrix of current API contracts

| API and operation | While waiting on I/O | Does it close the resource? | When to use? |
|---|---|---|---|
| `DatagramSocket.close()` | Blocked `receive(packet)` is woken and throws `SocketException` | **Yes**, socket closes | Shutting down a listener/socket owned by the task |
| `DatagramSocket.setSoTimeout(t)` with `t > 0` | `receive` throws `SocketTimeoutException` if `t` elapses without a packet | **No**; socket remains valid | State polling, short per-receive deadlines |
| `DatagramSocket.setSoTimeout(0)` | No timeout from `SO_TIMEOUT` | No | Only when another reliable stop mechanism exists |
| `DatagramChannel.close()` from another thread | Blocked channel I/O receives `AsynchronousCloseException` per `InterruptibleChannel` contract | **Yes**, channel closes | Shutting down the channel or replacing the listener |
| `Thread.interrupt()` on a thread blocked in `DatagramChannel.receive` | `ClosedByInterruptException`, interrupt flag is set | **Yes**, channel closes | Architectures using interruptible NIO blocking channels |
| `Selector.wakeup()` | Current `select()`, or next select, is allowed to return immediately | **No** | Event loop receiving config/stop flag changes while still managing resource closure intentionally |
| `Selector.close()` | Stops the selector; current select operations are woken | **Yes**, selector closes; registered channels are not automatically closed in the same sense | Cancelling the selector and releasing registrations |
| `Future.cancel(true)` | **Attempts** to interrupt if the task is running and the implementation knows the thread; does not guarantee every receive ends | **Not by default** | Expressing cancellation at the task layer, paired with appropriate I/O closure |

**Note on timing:** if `receive()` has not started yet when another thread closes the socket/channel, the next call may hit a **"already closed"** exception rather than an **"asynchronously closed while waiting"** exception. Do not write logic requiring **one exact exception subclass** across all interleavings. Tests can assert the final postconditions: the worker exited and the resource closed.

## 4. `DatagramSocket.close()`: explicit mechanism to end receive

With `DatagramSocket`:

```java
// Illustrative in an application where the socket is owned by the worker/service.
socket.close();
```

Per current Javadoc, when `close()` is called, a thread blocked in `DatagramSocket.receive(DatagramPacket)` on that socket receives **`SocketException`**. After closing, the socket cannot be "reopened" by calling `bind()` or `receive()` as before: to keep listening on UDP you must **create a new socket**, assigning/binding the port according to OS and application policy.

### 4.1. Do not treat shutdown-induced exceptions as system failures

A listen loop typically has a `volatile boolean running` or `AtomicBoolean running`. On shutdown:

1. Set state `running=false`.
2. Call `socket.close()` to wake the current `receive` operation.
3. In the `SocketException` catch block, check **whether shutdown was requested** (and/or `socket.isClosed()`) to distinguish an **intentional stop** from an unexpected I/O error.
4. Exit the loop and wait for workers to finish using `join` or `ExecutorService.awaitTermination`.

Structural example:

```java
// Illustrative, inside a class with existing running and socket fields.
while (running.get()) {
    try {
        DatagramPacket packet = new DatagramPacket(new byte[2048], 2048);
        socket.receive(packet);
        if (!running.get()) {
            break; // A packet may have arrived right as stop was requested.
        }
        processPacket(packet);
    } catch (SocketException ex) {
        if (!running.get() && socket.isClosed()) {
            break; // Intentional shutdown branch, no need for noisy error reporting.
        }
        throw ex; // Unexpected error that should be reported or handled per policy.
    }
}
```

This snippet is **not standalone** because `running`, `socket`, and `processPacket` are application-defined. An outer `try/finally` must close the socket if the worker owns it. Do not treat every `SocketException` as "shutting down": if the socket is still open, the error may come from configuration, network, or another provider failure.

### 4.2. Who is allowed to close the socket?

If **one listener** shares a socket across multiple requests, closing the socket because one request timed out will disrupt **all** tasks using the socket. Define clear **ownership/lifecycle**:

- Socket belongs to the listener/server → only service shutdown or listener management may close it.
- One request creates its own dedicated UDP socket → cancelling the request can close its own socket when the contract allows.
- Multiple requests share one socket → cancel the request at the **result-routing layer**, without closing the shared resource.
- Executor and socket have different owners → requires a coordinated shutdown mechanism; `ExecutorService.shutdownNow()` does not automatically close sockets.

**There is no guarantee that a single `receive` on a shared socket can be cancelled without affecting other receives.** If you need multiple deadlines/requests on the same socket, an event-loop architecture with a pending-requests table is usually more appropriate than opening a separate blocking thread per request.

## 5. `SO_TIMEOUT`: wait timeout differs from closing the resource

`DatagramSocket.setSoTimeout(int timeout)` sets the maximum wait time for **a single** `receive()` call:

```java
// Illustrative snippet in a method with socket:
socket.setSoTimeout(200); // milliseconds, must be set before entering receive().
try {
    socket.receive(packet);
} catch (SocketTimeoutException ex) {
    // No packet before deadline; socket remains valid.
}
```

Points to remember:

- **`timeout > 0`**: if no datagram arrives before expiration, `receive` throws `SocketTimeoutException`.
- **`timeout == 0`**: infinite according to `SO_TIMEOUT`; it does **not** mean "wait 0 ms".
- **`timeout < 0`**: `IllegalArgumentException`.
- Must be set **before** starting the blocking operation; do not rely on another thread changing timeout mid-receive.
- After `SocketTimeoutException`, the socket **remains usable**. You can loop `receive()` while the service is running, or close it when the lifecycle ends.
- The timeout applies per **receive call**, not as a total deadline across **multiple retries**. If a request has an overall deadline, the application must compute remaining time budget and stop looping accordingly.

Example polling loop (illustrative code):

```java
socket.setSoTimeout(250);
while (running.get()) {
    try {
        socket.receive(packet);
        if (running.get()) {
            processPacket(packet);
        }
    } catch (SocketTimeoutException ignored) {
        // Only re-check running/deadline.
    }
}
```

This loop has a **maximum stop latency bounded by the receive timeout** if no other signal is used, though scheduling timing is not a hard real-time guarantee. For fast, deterministic shutdown, **setting `running=false` then closing the socket** is usually simpler than waiting for a timer to expire.

**Do not do:** `catch (SocketTimeoutException e) { socket = new DatagramSocket(...); }` on every timeout. A normal timeout does not mean the socket is broken; recreating sockets repeatedly wastes resources and can change the port.

## 6. `DatagramChannel` and interrupt: properties of `InterruptibleChannel`

`DatagramChannel` implements `InterruptibleChannel`. Per the Javadoc:

- If **another thread calls `channel.close()`** while a receiving thread is waiting on I/O, the waiting thread receives **`AsynchronousCloseException`**.
- If **the thread has `interrupt()` called** while waiting on channel I/O, the channel is **closed**, the waiting thread receives **`ClosedByInterruptException`**, and the interrupt status is set.
- If the **interrupt flag is already set** before a thread starts a blocking operation on an interruptible channel, the channel may be closed and throw `ClosedByInterruptException` immediately.

Principle example:

```java
// Illustrative snippet, lacking full class/variables to run standalone.
DatagramChannel channel = DatagramChannel.open();
channel.bind(new InetSocketAddress(InetAddress.getLoopbackAddress(), 0));

Thread worker = new Thread(() -> {
    try {
        channel.receive(ByteBuffer.allocate(2048)); // Blocking by default.
    } catch (ClosedByInterruptException ex) {
        // Task was interrupted; channel is also closed.
    } catch (AsynchronousCloseException ex) {
        // Another thread closed the channel while waiting on I/O.
    } catch (IOException ex) {
        // Other I/O error.
    }
});
worker.start();
// If stop is requested, call worker.interrupt() or channel.close() per design.
```

The snippet above requires imports `java.net.*`, `java.nio.*`, `java.nio.channels.*`, `java.io.*`, and thread/lifecycle management; this is only an **API example**, with a complete program in Section 10.

### 6.1. Interrupting a channel is typically a resource-closing action

Do not interpret `worker.interrupt()` here as "pause receive while keeping the channel for next time". With `DatagramChannel`, **interrupt leads to closing the channel** per the `InterruptibleChannel` contract. Afterward, continuing to listen requires creating a new channel.

This matters for retry logic: if `ClosedByInterruptException` occurs, calling `continue` and `channel.receive` again on the **same channel** usually causes `ClosedChannelException`, rather than recovery.

### 6.2. `ClosedChannelException` and close races

Thread scheduling across threads is non-deterministic. If the channel **already closed before `receive` began**, the call may throw `ClosedChannelException`. If another thread closes it **while `receive` is blocking**, the matching exception is `AsynchronousCloseException`, which is a subtype of `ClosedChannelException`.

In catch blocks, if you need to distinguish them, catch **the more specific exceptions first**:

```java
try {
    channel.receive(buffer);
} catch (ClosedByInterruptException ex) {
    // Current thread was interrupted during operation.
} catch (AsynchronousCloseException ex) {
    // Another thread closed it while waiting.
} catch (ClosedChannelException ex) {
    // Channel was already closed at call time or remaining cases.
}
```

The variables `channel` and `buffer` are assumed in this illustrative code. **Do not catch `ClosedChannelException` before `AsynchronousCloseException`** because the latter branch would become unreachable.

### 6.3. Do not clear the interrupt flag accidentally

`Thread.currentThread().isInterrupted()` **only reads** the interrupt flag. `Thread.interrupted()` (static) **reads and clears** the current thread's flag. In system code, do not call `Thread.interrupted()` merely to log status and accidentally lose the cancellation signal.

If you encounter `InterruptedException` from `CountDownLatch.await()`, `Thread.sleep()`, `Future.get()`, or `Thread.join()`, either stop/propagate or **restore the flag with `Thread.currentThread().interrupt()`** if you cannot propagate it, and then perform cleanup. With `ClosedByInterruptException` from a channel, the interrupt flag is already set per contract; avoid handler code that accidentally clears it.

## 7. Does `DatagramSocket.receive` support interruption directly?

**There is no single rule for every case.** Per current Java Javadoc, `DatagramSocket.receive(DatagramPacket)` has interruptible behavior in specific cases:

1. **Socket backed by a `DatagramChannel`:** interrupting the receiving thread closes the underlying channel and throws **`ClosedByInterruptException`**; the interrupt flag is set.
2. **Socket using the system-default socket implementation where the receiving thread is a virtual thread (Java 21+):** interrupting a virtual thread wakes it up, closes the socket, and throws **`SocketException`**; the interrupt flag is set.

Conversely, with an **ordinary `DatagramSocket`** running on a **platform thread** with no associated channel, **do not rely on `Thread.interrupt()` as a guaranteed mechanism to wake `receive()`**. To stop deterministically, call `socket.close()`, or set `SO_TIMEOUT` to have checkpoints for cancellation.

An important technical point:

```java
DatagramSocket socket = new DatagramSocket(); // Ordinary socket.
boolean associatedChannel = socket.getChannel() != null;
```

The case above normally yields `getChannel() == null`. A socket has an associated channel only if it was created via `DatagramChannel.open()` and `channel.socket()`. Its interruptible contract differs from an ordinary socket.

**Virtual threads arrived in Java 21**, not as a Java 15 feature. This lesson uses Java 17 as the baseline and only mentions virtual threads as a **current** difference when upgrading runtimes. Do not put `Thread.ofVirtual()` into `--release 17` programs.

## 8. `Selector.wakeup()`: cancels waiting, does not destroy resources

If you use `DatagramChannel` in **non-blocking mode** registered with a `Selector`, the receive loop normally waits in `selector.select()`, not blocking inside `channel.receive()`.

```java
// Illustrative inside a method with channel/selector already created.
channel.configureBlocking(false);
channel.register(selector, SelectionKey.OP_READ);
int ready = selector.select(10_000); // Can return early on wakeup.
```

When another thread changes state:

```java
running.set(false);
selector.wakeup();
```

Per the Javadoc, `wakeup()` causes the **currently waiting select**, or **the next select if none is waiting**, to return immediately. **It does not close the selector or channel.** This is the choice when you want to:

- Shut down an event loop and let the loop itself clean up in `finally`.
- Modify the set of monitored channels.
- Update pending requests/deadlines and ask the loop to recalculate.
- Cancel a wait while keeping the socket/channel open for reuse per owner policy.

Common pitfalls:

- `Selector.wakeup()` **does not synthesize datagrams** and does not exit a blocking `DatagramChannel.receive()` if you are not using a selector at all.
- `selector.select(timeout)` may return **`0`** when woken up with no ready keys; it may also return non-zero if I/O happens to be ready simultaneously. **Do not use `return == 0` to assert shutdown**. Read the `running` flag.
- One wakeup is not an "infinite queue of stored signals" for counting events. If not currently selecting, the next select returns immediately; a subsequent select may block again without a new wakeup.
- Changing interestOps or cancelling keys from another thread must account for **synchronization and wakeup** so the loop observes updates promptly.
- `Selector.close()` differs from `wakeup()`: close cancels the selector and its registrations, while registered channels must be managed/closed separately by their owner.

### Sample event loop using timeout and wakeup (illustrative)

```java
while (running.get()) {
    selector.select(5_000); // Wait for readiness or wakeup.
    if (!running.get()) {
        break;
    }
    for (SelectionKey key : selector.selectedKeys()) {
        if (key.isValid() && key.isReadable()) {
            DatagramChannel channel = (DatagramChannel) key.channel();
            ByteBuffer dst = ByteBuffer.allocate(2048);
            SocketAddress source = channel.receive(dst); // Non-blocking: may be null.
            if (source != null) {
                dst.flip();
                processDatagram(source, dst);
            }
        }
    }
    selector.selectedKeys().clear();
}
```

This is **not a standalone class**; `running`, `selector`, and `processDatagram` must be defined. Production systems must handle `IOException`, concurrent changes, and the selected-key set with appropriate synchronization, avoiding holding onto request payload buffers too long. Note that `DatagramChannel.receive()` in **non-blocking mode** returns `null` if no datagram is immediately present; that is not EOF.

## 9. `Future.cancel(true)`, `ExecutorService.shutdownNow()`, and `CompletableFuture`

This is a very common source of misunderstandings when integrating UDP I/O with asynchronous tasks.

### 9.1. `Future.cancel(true)` is a cancellation request, not a socket-close command

`Future.cancel(true)` attempts to cancel a task; if running, the implementation may **interrupt the thread** so it stops itself. `Future.isCancelled() == true` describes the **Future's state**, not proof that an underlying waiting UDP syscall has ended. `Future.get()` on a cancelled Future throws `CancellationException`; that likewise does not prove resources are closed.

Specifically:

- Task using `DatagramChannel.receive`: interrupting the blocked thread can close the channel per the API contract.
- Task using `DatagramSocket.receive` on a platform thread / ordinary socket: interrupt **is not a sufficient stop contract**.
- A task may ignore interrupts or hold resources elsewhere.
- A task already completed before `cancel`: cancelling may have no effect.

If a task **owns** its own socket, safe shutdown typically combines **stop flag + close socket + cancel/request interruption where appropriate + wait for worker actual termination**. If multiple tasks share a socket, do not close it because one task was cancelled; cancel the request logic/registration in the event loop.

### 9.2. `shutdownNow()` also does not automatically close all sockets

`ExecutorService.shutdownNow()` attempts to stop running tasks, typically via `interrupt`, and returns tasks that never started. It **does not guarantee** that tasks blocked in arbitrary I/O will terminate. After issuing shutdown, coordinate **closing resources by their owner** or waking the selector and check `awaitTermination`.

A service-level shutdown sequence:

```text
acceptingNewWork=false
running=false
→ stop registering new requests
→ if owner: close UDP socket/channel; if selector event loop: wakeup()
→ request executor shutdown
→ awaitTermination/join with reasonable deadline
→ log timeout error, emit operational signal
→ clean up resources and do not reuse closed socket/channel
```

Do not just call `shutdownNow()`, drop references to the socket, and assume the I/O thread has disappeared.

### 9.3. `CompletableFuture.cancel(true)` behaves differently too

In current Java, `CompletableFuture.cancel(boolean)` **does not use interrupts to control tasks**; the `mayInterruptIfRunning` parameter has no interruption effect per this class's contract. If you wrap a UDP receive in `CompletableFuture.supplyAsync(...)`, calling `cancel(true)` may transition the Future to cancelled while the underlying blocking I/O keeps running.

Therefore, an API returning `CompletableFuture` should have a **service-managed cancellation mechanism**: remove the request from the pending map, cancel timers, close a dedicated socket if owned, or wake the event loop to apply state, rather than relying on the Future's cancel flag.

## 10. Complete Java 17+ program: four mechanisms, deterministic stdout

The example below tests all four cases on the **loopback address** and **ephemeral UDP ports** (port 0). No external network access, no separate server needed, no preview APIs used. Runs on Java 17 and newer; the core API contracts existed in Java 15 and remain supported.

The program:

1. Sets `SO_TIMEOUT`, receives `SocketTimeoutException` while the socket remains open.
2. Places a thread in `DatagramSocket.receive()`, calls `close()` from main, checks that the thread exits.
3. Places a thread in `DatagramChannel.receive()` (blocking by default), calls `interrupt()`, checks `ClosedByInterruptException`, closed channel, and interrupt flag.
4. Registers a non-blocking `DatagramChannel` with a `Selector`; calls `wakeup()`, checks `select` returns while the channel stays open.

### 10.1. Source code: `UdpCancellationDemo.java`

```java
import java.io.IOException;
import java.net.DatagramPacket;
import java.net.DatagramSocket;
import java.net.InetAddress;
import java.net.InetSocketAddress;
import java.net.SocketException;
import java.net.SocketTimeoutException;
import java.nio.ByteBuffer;
import java.nio.channels.ClosedByInterruptException;
import java.nio.channels.DatagramChannel;
import java.nio.channels.SelectionKey;
import java.nio.channels.Selector;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.concurrent.atomic.AtomicReference;

public class UdpCancellationDemo {
    private static InetSocketAddress local() {
        return new InetSocketAddress(InetAddress.getLoopbackAddress(), 0);
    }

    private static void timeoutKeepsSocket() throws Exception {
        try (DatagramSocket socket = new DatagramSocket(local())) {
            socket.setSoTimeout(120);
            String result;
            try {
                socket.receive(new DatagramPacket(new byte[32], 32));
                result = "unexpected-datagram";
            } catch (SocketTimeoutException expected) {
                result = "SocketTimeoutException";
            }
            System.out.println("timeoutResult=" + result);
            System.out.println("timeoutKeepsSocketOpen=" + !socket.isClosed());
        }
    }

    private static void closeUnblocksSocket() throws Exception {
        DatagramSocket socket = new DatagramSocket(local());
        CountDownLatch entering = new CountDownLatch(1);
        AtomicReference<String> result = new AtomicReference<>("not-finished");
        Thread receiver = new Thread(() -> {
            entering.countDown();
            try {
                socket.receive(new DatagramPacket(new byte[32], 32));
                result.set("unexpected-datagram");
            } catch (SocketException expected) {
                result.set(socket.isClosed() ? "SocketException" : "socket-error");
            } catch (IOException error) {
                result.set("other-io-error");
            }
        }, "socket-receiver");
        receiver.start();
        try {
            if (!entering.await(2, TimeUnit.SECONDS)) {
                throw new IllegalStateException("Receiver did not start");
            }
        } finally {
            socket.close();
        }
        receiver.join(2_000);
        if (receiver.isAlive()) {
            receiver.interrupt();
            throw new IllegalStateException("Receiver did not terminate");
        }
        System.out.println("socketCloseResult=" + result.get());
        System.out.println("socketClosed=" + socket.isClosed());
    }

    private static void interruptClosesChannel() throws Exception {
        try (DatagramChannel channel = DatagramChannel.open()) {
            channel.bind(local());
            CountDownLatch entering = new CountDownLatch(1);
            AtomicReference<String> result = new AtomicReference<>("not-finished");
            AtomicBoolean interruptFlag = new AtomicBoolean();
            Thread receiver = new Thread(() -> {
                entering.countDown();
                try {
                    channel.receive(ByteBuffer.allocate(32));
                    result.set("unexpected-datagram");
                } catch (ClosedByInterruptException expected) {
                    result.set("ClosedByInterruptException");
                } catch (IOException error) {
                    result.set("other-io-error");
                } finally {
                    interruptFlag.set(Thread.currentThread().isInterrupted());
                }
            }, "channel-receiver");
            receiver.start();
            if (!entering.await(2, TimeUnit.SECONDS)) {
                channel.close();
                throw new IllegalStateException("Channel receiver did not start");
            }
            receiver.interrupt();
            receiver.join(2_000);
            if (receiver.isAlive()) {
                channel.close();
                throw new IllegalStateException("Channel receiver did not terminate");
            }
            System.out.println("channelInterruptResult=" + result.get());
            System.out.println("channelClosed=" + !channel.isOpen());
            System.out.println("channelInterruptFlag=" + interruptFlag.get());
        }
    }

    private static void wakeupDoesNotCloseChannel() throws Exception {
        try (DatagramChannel channel = DatagramChannel.open();
                Selector selector = Selector.open()) {
            channel.bind(local());
            channel.configureBlocking(false);
            channel.register(selector, SelectionKey.OP_READ);
            CountDownLatch entering = new CountDownLatch(1);
            AtomicReference<String> result = new AtomicReference<>("not-finished");
            Thread selectWorker = new Thread(() -> {
                entering.countDown();
                try {
                    selector.select(10_000);
                    result.set("returned");
                } catch (IOException error) {
                    result.set("io-error");
                }
            }, "selector-worker");
            selectWorker.start();
            if (!entering.await(2, TimeUnit.SECONDS)) {
                selector.wakeup();
                throw new IllegalStateException("Selector worker did not start");
            }
            selector.wakeup();
            selectWorker.join(2_000);
            if (selectWorker.isAlive()) {
                selector.wakeup();
                throw new IllegalStateException("Selector worker did not terminate");
            }
            System.out.println("selectorWakeupResult=" + result.get());
            System.out.println("selectorChannelOpen=" + channel.isOpen());
        }
    }

    public static void main(String[] args) throws Exception {
        timeoutKeepsSocket();
        closeUnblocksSocket();
        interruptClosesChannel();
        wakeupDoesNotCloseChannel();
    }
}
```

### 10.2. Compile and run

Save the UTF-8 file `UdpCancellationDemo.java` in a separate folder. On macOS/Linux or PowerShell, from the folder containing the file:

```bash
javac --release 17 -encoding UTF-8 UdpCancellationDemo.java
java -cp . UdpCancellationDemo
```

**Expected stdout when the program runs in a loopback environment without unexpected datagrams:**

```text
timeoutResult=SocketTimeoutException
timeoutKeepsSocketOpen=true
socketCloseResult=SocketException
socketClosed=true
channelInterruptResult=ClosedByInterruptException
channelClosed=true
channelInterruptFlag=true
selectorWakeupResult=returned
selectorChannelOpen=true
```

### 10.3. Reading the output against the contract

- `timeoutResult=SocketTimeoutException`: the `receive` call timed out. `timeoutKeepsSocketOpen=true` confirms **timeout does not close the socket**.
- `socketCloseResult=SocketException`: main called `DatagramSocket.close()`; the reader in or about to enter receive cannot continue waiting on the closed socket. `socketClosed=true` confirms the final state.
- `channelInterruptResult=ClosedByInterruptException`: the worker was interrupted in an interruptible NIO operation. `channelClosed=true` and `channelInterruptFlag=true` reflect the **contract of closing the channel and setting the interrupt flag**.
- `selectorWakeupResult=returned`: the `select` call exited even though the timeout was `10_000` ms. `selectorChannelOpen=true`: `wakeup()` only wakes up without closing the channel.

**Reproducibility:** the program sends no datagrams; it binds loopback port 0 chosen by the OS, independent of machine address or fixed ports. `CountDownLatch` coordinates threads but counts down before the blocking call, so in theory the scheduler can allow main to close/interrupt/wakeup right **before** the waiting call. The final outcomes still match the contract:

- Socket already closed → receive cannot wait and throws `SocketException`.
- Thread interrupted before blocking channel receive → interruptible channel closes, throwing `ClosedByInterruptException`.
- `Selector.wakeup()` called before select still makes **the next select** return immediately.

A stray datagram sent to the program's ephemeral port or an extremely rare environment glitch could cause the timeout branch to receive a packet; do not treat stdout as a real-time guarantee or a certification across every OS. The program has been compiled and run on a current JDK with `--release 17` and the sample output matched line for line.

### 10.4. Why does the example use a bounded `join`?

If a worker has a logic bug and fails to exit, a test should not **hang forever** in `join()`. The `join(2_000)` calls are only **test-program wait bounds**; they have no power to force a thread to die. If after the deadline the worker is still alive, the example throws `IllegalStateException` to catch the failure instead of printing a false `PASS`.

In production code, have a cleanup/monitoring path when `awaitTermination` or `join` times out. Do not use `Thread.stop()` to forcibly abort I/O; that API was long ago removed from safe programming options. Do not busy-wait with `while(worker.isAlive()) { }` because it burns CPU and adds no termination guarantee.

## 11. Designing cancellation around resource ownership

Suppose a system has two types of tasks:

**Case A: a UDP listener owned by a service**

```text
Service.start()
  └── creates DatagramSocket / DatagramChannel
        └── one receiver or selector event loop
              └── handles many requests
Service.stop()
  ├── running=false
  ├── socket.close() / channel.close() / selector.wakeup()
  ├── join or awaitTermination
  └── cleans up service registrations and resources
```

Here the service owns the socket, so service-wide shutdown has the right to close it. An individual request timing out **must not** close the shared socket. An event loop uses `Selector.wakeup()` when needing to process new state or close resources centrally inside the loop.

**Case B: each request owns its own socket**

```text
RequestTask
  ├── creates dedicated DatagramSocket
  ├── sends/receives with peer as requested
  └── finally: close socket

Request cancelled
  ├── request.cancelled=true
  ├── close request's own socket
  └── wait for worker to finish per task contract
```

In this case, closing does not affect other requests, but creating many sockets/ports and threads has overhead. Consider load levels, port exhaustion, timeouts, untrusted datagram sources, and throughput requirements.

### 11.1. Cancelling a request on a shared socket

When requests share a single UDP listener, the model should be:

1. Each request has a correlation ID/key and a **deadline**.
2. The listener receives datagrams from the shared socket and matches them against active requests.
3. When a request is cancelled, remove the pending entry and complete the result in a cancelled state; **do not close the socket**.
4. Late datagrams for a cancelled request are handled by policy (ignored, minimally audited, or event-reported), without accidentally completing another request.
5. When the **entire service** shuts down, wake/close the socket and wait for the listener to stop.

Over UDP, a datagram can be **lost, delayed, reordered, or duplicated**. Client-side cancellation **cannot recall a datagram already sent over the network** or force the peer to stop processing. If peer-side work must be cancelled, the application protocol needs an **explicit cancel message, request ID, and authentication**, and must still tolerate races between cancel and response.

## 12. Timeouts and deadlines across multiple receives

A common bug is setting `socket.setSoTimeout(1_000)`, retrying 10 times, and calling that a "1-second timeout". That is only a **per-receive timeout**, while total duration can approach 10 seconds or longer if processing occurs between attempts.

If a request has a **total deadline**:

- Record an end timestamp using a monotonic clock, such as `System.nanoTime()` (do not use wall-clock time to measure durations).
- Before each receive, calculate **remaining time**.
- If no time remains, stop the request and report timeout.
- When using `DatagramSocket`, choose a sensible positive `SO_TIMEOUT` per turn; do not mistake `0` for "no wait".
- When using a selector, `select(timeout)` may return early on wakeup/I/O; recalculate the remaining deadline after each iteration.

Conceptual formula example:

```java
// Illustrative, not a complete method.
long deadlineNanos = System.nanoTime() + TimeUnit.SECONDS.toNanos(3);
long remainingNanos = deadlineNanos - System.nanoTime();
if (remainingNanos <= 0) {
    // Total deadline expired.
}
```

**Do not use `System.currentTimeMillis()` for measurements requiring monotonicity** because the system clock can be adjusted. `System.nanoTime()` is intended for measuring elapsed time within the same JVM, not as a timestamp exchanged between machines.

If timeout is specified in milliseconds in `setSoTimeout` while `remainingNanos` has less than 1 ms left, do not round down to `0` and accidentally create an **infinite timeout**; either take the expiration branch or round up to a positive value per policy.

## 13. Exception handling and noise-free monitoring

During proper shutdown, certain exceptions are **expected control signals**, not necessarily critical errors.

| Situation | Common exception/result | How to handle |
|---|---|---|
| `SO_TIMEOUT` expires | `SocketTimeoutException` | Check running/deadline; socket remains valid |
| `DatagramSocket.close()` while receive waits | `SocketException` | If stop was requested and socket is closed → exit normally |
| `DatagramChannel` interrupted | `ClosedByInterruptException` | Stop, preserve interrupt signal, do not retry on closed channel |
| `DatagramChannel` closed from another thread while waiting | `AsynchronousCloseException` | Check lifecycle; if shutdown → exit normally |
| I/O on already-closed channel | `ClosedChannelException` | Distinguish shutdown race from resource-reuse bug |
| `Selector.wakeup()` | `select` returns, possibly with no ready keys | Check running and queue changes; do not treat `0` as an error |
| Non-blocking channel has no datagram | `DatagramChannel.receive` returns `null` | Wait for readiness / next iteration; do not interpret as peer EOF |
| `Future.get()` when Future was cancelled | `CancellationException` | Only indicates Future result was cancelled; verify resource/task termination separately |
| UDP receives no response | Application-level timeout if deadline exists | Do not conclude peer is dead from one timeout or one packet loss |

Do not log noisy ERROR-level stack traces for every `SocketException` caused by **intentional shutdown**. Conversely, do not catch every `IOException` and treat it as "cancelled": address, permission, port, or network errors still need diagnosis and monitoring.

If shutdown exceeds its deadline, emit clear operational diagnostics: threads still alive, socket/channel state, configured timeout, pending request count; avoid dumping raw sensitive UDP payloads into logs just for debugging.

## 14. Common mistakes

| Mistake | Why it is inaccurate | How to fix |
|---|---|---|
| "`future.cancel(true)` definitely stops UDP receive on every socket" | Future does not guarantee syscall termination; interrupt depends on I/O type | Use close/timeout/channel interruption per API and ownership |
| "Flip `running=false` and wait for worker to wake up" | Flag does not wake blocking receive | Close socket or wake selector, or use `SO_TIMEOUT` |
| "Catch `SocketTimeoutException` and immediately close socket" | Timeout does not break the socket | Decide based on lifecycle/deadline, not a single timeout |
| "Use `setSoTimeout(0)` to poll immediately" | 0 means infinite | Use a positive value or a non-blocking channel |
| "Interrupt blocking `DatagramChannel` then retry on same channel" | Interrupt closes the channel | Create a new channel if continuing |
| "Use `Selector.wakeup()` to cancel blocking `DatagramSocket.receive`" | Selector and socket receive block in different places | Wakeup for select; close socket for receive |
| "Close shared socket when one request cancels" | Affects all requests using the socket | Cancel pending request, keep listener |
| "Use `while (true)` catching `SocketException` and retry forever" | Socket is closed; loop causes log flood/spin | Break when stopping; report/recover real errors properly |
| "Assume UDP has EOF when peer closes" | UDP is not a stream | Use timeouts and application-level protocol |
| "`DatagramSocket` platform thread is always interruptible" | Javadoc promises only specific cases | Use close, or NIO channel / virtual-thread-aware design |
| "Forget `join`/`awaitTermination`" | Task may still be running after Future cancelled | Wait/verify actual termination conditions |
| "`Selector.select(0)` is non-blocking" | 0 means wait indefinitely for `select(long)` | Use `selectNow()` if non-blocking check is wanted |
| "Treat selector `return == 0` as stop signal" | Wakeup/timeout can return 0; readiness may also exist | Check lifecycle flags and pending changes |
| "Try to 'recover' a closed socket with `bind()`" | A closed socket/channel cannot be reopened | Create a new instance, manage ports and backoff |
| "Reuse packet without resetting length" | `DatagramPacket` can retain previous receive's length | Reset length or create an appropriate packet before each receive |

## 15. Testing cancellation against the contract

Do not write a test that only checks `future.isCancelled()`; it does not prove the waiting call exited. At minimum, test:

1. **Timeout:** create socket on loopback ephemeral port, set `SO_TIMEOUT>0`, send no packet, catch `SocketTimeoutException`, assert `!socket.isClosed()`.
2. **Close UDP socket:** thread waits in receive; close from another thread; verify worker terminated and socket `isClosed()`.
3. **Interrupt NIO channel:** thread is in/entering receive; interrupt; verify `ClosedByInterruptException` in the appropriate test path and `!channel.isOpen()`.
4. **Close NIO channel:** another thread closes while actually blocking; check `AsynchronousCloseException` or the already-closed branch if a race happens before blocking. In concurrent tests, do not hard-code one exception subtype when execution scheduling is not strictly synchronized.
5. **Selector wakeup:** `select` returns on `wakeup`; `channel.isOpen()` remains `true` before cleanup.
6. **Owner and cancellation:** cancelling one request does not close a shared listener; stopping the whole listener releases all resources it owns.
7. **Total deadline:** multiple receives/retries do not exceed policy due to recalculating remaining time.
8. **Resource verification:** threads actually terminate, sockets do not leak, pending maps/selection keys are cleaned up, and no spin/log flood occurs.
9. **Errors/exceptions:** intentional shutdown triggers no false alerts; abnormal errors are not swallowed.
10. **Real runtime coverage:** test on the service's target JDK/runtime/OS; with Java 21+ virtual threads, test the corresponding `DatagramSocket` interrupt contract.

Use bounded `join`/latch/`awaitTermination` in tests to detect hangs. Use **loopback and ephemeral ports**, avoiding fixed addresses or ports that may be busy. Do not use `Thread.sleep(100)` as proof that the receiver entered the syscall; use verifiable coordination, and accept valid race/OS variations when the exact entry into a blocking method cannot be observed directly.

## 16. Conclusion

**Closing or cancelling a UDP task must follow the contract of the object currently blocked:**

- **`DatagramSocket.receive`:** `socket.close()` is the explicit stop mechanism, and `SO_TIMEOUT` limits wait time while keeping the socket alive. Do not rely on interrupting a platform thread on an ordinary socket as a guarantee.
- **`DatagramChannel.receive`:** closing from another thread and interrupting both have clear wakeup contracts, but **interrupt also closes the channel**.
- **`Selector.select`:** `wakeup()` wakes the wait while keeping resources open; the event loop decides whether to close the channel/selector.
- **`Future.cancel`, `CompletableFuture.cancel`, `ExecutorService.shutdownNow`:** manage task state and/or request interruption; they do not replace UDP socket/channel lifecycle management.

The most resilient design makes clear **who owns the resource**, **request cancel vs. service shutdown**, **the deadline**, **which code is responsible for close/wakeup**, and then verifies that **threads/tasks actually stopped** via `join`, `awaitTermination`, and state checks, rather than looking only at a Future flag.

### Currently applicable official documentation

- [Oracle Java SE 26 — `DatagramSocket`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/net/DatagramSocket.html): `receive`, `setSoTimeout`, `close`, interruptible conditions.
- [Oracle Java SE 26 — `DatagramChannel`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/channels/DatagramChannel.html): `receive`, non-blocking, and close/interrupt exceptions.
- [Oracle Java SE 26 — `InterruptibleChannel`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/channels/InterruptibleChannel.html): `AsynchronousCloseException`, `ClosedByInterruptException`, interrupt flag.
- [Oracle Java SE 26 — `Selector`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/channels/Selector.html): `select`, `selectNow`, `wakeup`, concurrency.
- [Oracle Java SE 26 — `Future`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/Future.html), [`CompletableFuture`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/CompletableFuture.html), [`ExecutorService`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/ExecutorService.html): task cancellation and shutdown contracts.