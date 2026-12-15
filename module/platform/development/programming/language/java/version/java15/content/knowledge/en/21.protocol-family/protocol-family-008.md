# Protocol Family: Choosing Blocking Mode and Managing Channel Lifecycle in Java

> **Context:** In Java 15+, network channels in `java.nio.channels` can explicitly choose a protocol family on open, such as `StandardProtocolFamily.INET` or `INET6`. After creating a channel, you choose **blocking** or **non-blocking** for each I/O strategy, manage registrations with `Selector`, and close resources properly. Protocol family and blocking mode are **two independent decisions**: choosing IPv4/IPv6 does not automatically make I/O asynchronous. This lesson focuses on APIs still used in JDK 17+; additional content on Unix-domain sockets explicitly notes their introduction in **JDK 16**.

## 1. Three Design Questions That Must Be Answered

When creating a Java network channel, three distinct questions must be resolved:

1. **Protocol family:** which address family does the socket belong to: IPv4 (`INET`), IPv6 (`INET6`), or another supported family?
2. **I/O mode:** should operations like `accept()`, `connect()`, `read()`, and `receive()` **wait until completion** (blocking) or return immediately if not ready (non-blocking)?
3. **Lifecycle:** who creates, binds/connects, registers with a selector, disconnects, deregisters, closes the channel, and handles pending I/O?

Responsibility diagram:

~~~text
ProtocolFamily (INET / INET6 / UNIX if supported)
         |
         v
open channel -> open, unbound or unconnected (depending on type)
         |
         +---- blocking mode? ---- yes -> sequential I/O operations
         |
         +---- non-blocking -> Selector.register(...)
         |                         |
         |                         v
         |                 select -> ready keys -> I/O
         |
         v
shutdown / cancel key / close resources
         |
         v
isOpen() == false
~~~

**Do not confuse:**

- **Protocol family** determines the address/socket type; it is not a TCP vs. UDP mode switch. `SocketChannel`/`ServerSocketChannel` serve stream sockets (typically TCP for INET/INET6), while `DatagramChannel` serves datagrams (UDP for INET/INET6).
- **Blocking mode** determines how I/O calls wait or return; it does not turn TCP into UDP or IPv4 into IPv6.
- **Selector** multiplexes selectable channels; it does not choose the protocol family and does not automatically close application channels when the selector is closed.

## 2. Choose the Protocol Family Before Opening the Channel

`java.net.ProtocolFamily` is an interface, and `java.net.StandardProtocolFamily` provides the common options:

| Protocol family | Meaning | Typical address | Use case |
| --- | --- | --- | --- |
| `StandardProtocolFamily.INET` | IPv4 | `InetSocketAddress` containing IPv4 | IPv4 UDP, IPv4 TCP, IPv4-only protocols |
| `StandardProtocolFamily.INET6` | IPv6 | `InetSocketAddress` containing IPv6 | IPv6 UDP, IPv6 TCP, IPv6 multicast |
| `StandardProtocolFamily.UNIX` | Unix-domain socket (local IPC) | `UnixDomainSocketAddress` | Same-machine inter-process communication using stream sockets; **JDK 16+** |

### 2.1. APIs for Creating Channels by Family

~~~java
// Illustrative snippet, placed in a method handling IOException.
DatagramChannel udp4 =
        DatagramChannel.open(StandardProtocolFamily.INET);

DatagramChannel udp6 =
        DatagramChannel.open(StandardProtocolFamily.INET6);

SocketChannel tcpClient4 =
        SocketChannel.open(StandardProtocolFamily.INET);

ServerSocketChannel tcpServer6 =
        ServerSocketChannel.open(StandardProtocolFamily.INET6);
~~~

Imports for types in `java.nio.channels` and `java.net.StandardProtocolFamily` are required. These channels **do not automatically bind or connect to a peer** merely because `open` succeeded. In real code, use `try-with-resources` or clear resource ownership; opening four channels above is solely to illustrate options.

**Important version notes:**

- `SocketChannel.open(ProtocolFamily)` and `ServerSocketChannel.open(ProtocolFamily)` were added in **Java 15**.
- `DatagramChannel.open(ProtocolFamily)` existed before Java 15 and remains useful to specify IPv4/IPv6, especially for multicast.
- `StandardProtocolFamily.UNIX` and `UnixDomainSocketAddress` for Unix-domain socket channels arrived via **JEP 380 in Java 16**, so do not compile a `UNIX` example with `--release 15`.
- In Java 17, `DatagramChannel.open(ProtocolFamily)` notes that **Unix-domain datagram sockets are not supported**. Do not infer `UNIX` applies to every channel kind merely because the enum has that constant.

### 2.2. How Does Parameterless `open()` Differ?

~~~java
// Illustrative snippet:
SocketChannel client = SocketChannel.open();
DatagramChannel datagram = DatagramChannel.open();
~~~

The parameterless factories select an Internet socket using the platform/JDK default, and for datagram channels the specific protocol family may depend on configuration/platform. If an application **must** use IPv4 or IPv6, especially for multicast, explicitly select `INET` or `INET6` and use the matching address type.

Do not assume `open()` is always IPv4. Also do not assume an IPv6 socket accepts all IPv4-mapped addresses: dual-stack and OS socket policies vary. Test on the target OS/JDK.

### 2.3. Family Does Not Change After `open`

Calling `DatagramChannel.open(INET)` locks in the family at open time. `configureBlocking(...)` **does not** change the family. If you need to switch from IPv4 to IPv6, create a new channel with the appropriate family and re-manage bind/connect/selector registration. There is no `setProtocolFamily` to mutate a live channel.

### 2.4. System-Unsupported Family or Address

You may receive `UnsupportedOperationException` if selecting a family unsupported by the OS/JDK, such as when IPv6 is disabled. An address incompatible with the family can trigger bind/connect errors such as `UnsupportedAddressTypeException` or `IOException` depending on the operation and platform.

**Do not** catch all family-selection errors and silently switch to another family if doing so alters the application's security, routing, or binding rules. If an IPv4/IPv6 fallback exists, it must be a **deliberately designed and tested policy**.

## 3. Blocking Mode: Default and Meaning

`SocketChannel`, `ServerSocketChannel`, and `DatagramChannel` are all **`SelectableChannel`**s. Per the Java NIO API, newly created channels **default to blocking mode**:

~~~java
// Illustrative snippet:
try (DatagramChannel channel =
             DatagramChannel.open(StandardProtocolFamily.INET)) {
    System.out.println(channel.isBlocking()); // true
}
~~~

`configureBlocking(false)` switches to non-blocking:

~~~java
// Illustrative snippet:
channel.configureBlocking(false);
System.out.println(channel.isBlocking()); // false
~~~

### Blocking Mode

Operations defined as blocking can **wait** until the event/operation completes or is failed/interrupted/closed:

- `ServerSocketChannel.accept()` may wait for a client.
- `DatagramChannel.receive(dst)` may wait for a UDP datagram.
- `SocketChannel.read(dst)` may wait for data, EOF, or a relevant termination condition.
- `SocketChannel.connect(remote)` may wait for connection completion in blocking mode.

This **does not** mean every call always takes time. If data/connection is already ready, the call can return immediately.

### Non-Blocking Mode

I/O operations **do not wait indefinitely for readiness**. Results can indicate not ready or only partial completion:

- `ServerSocketChannel.accept()` may return `null`.
- `DatagramChannel.receive(ByteBuffer)` may return `null` if no datagram is present.
- `SocketChannel.read(ByteBuffer)` may return `0` if no bytes are available yet, or `-1` when the stream hits EOF.
- `SocketChannel.write(ByteBuffer)` may write partially or `0`; remaining bytes must be retained.
- `SocketChannel.connect(remote)` may return `false` while connection is in progress; upon `OP_CONNECT` readiness, call `finishConnect()`.

**Distinguishing TCP and UDP:** `SocketChannel` works with a **byte stream**, so one `read` does not correspond to one complete business message. `DatagramChannel` preserves **UDP datagram boundaries**, though packets can still be lost, and if the receive buffer is too small, excess bytes of a datagram may be discarded.

## 4. Choosing Blocking or Non-Blocking Based on Workload

| Situation | Blocking fits when | Non-blocking + Selector fits when |
| --- | --- | --- |
| CLI/test/admin tool | Few connections, easy-to-follow sequential logic | Need to observe many sockets concurrently |
| Single TCP connection | One request/response with controlled timeouts | Many operations needed without stalling an event loop |
| UDP collector | Few peers, dedicated receiver thread | Many sockets and workloads sharing an event loop |
| High-connection server | Suitable threads/virtual threads model exists | A few event loops multiplexing many channels |
| Latency/throughput | Simple to program, stable when resources allow | Optimizing I/O concurrency and managed backpressure |
| Shutdown | Must wake/cancel blocked I/O | Must call `selector.wakeup()` / close resources per design |

There is no rule saying “NIO = non-blocking” or “blocking is always obsolete”:

- NIO `SocketChannel` supports **both modes**.
- Non-blocking is useful when paired with `Selector`, yet requires state machines, output queues, and partial I/O handling.
- **JDK 21+** provides virtual threads, making many **blocking-style I/O** models scale more easily; this is a modern capability **not present in Java 15**. Do not put JDK 21 APIs in examples compiled with `--release 15`.
- Choose based on connection count, wait times, maintainability, libraries/frameworks, and measured performance requirements.

## 5. Non-Blocking Is Mandatory Before Registering with a Selector

`Selector` only works with **selectable channels** that are **non-blocking**. Proper sequence:

~~~java
// Illustrative snippet with IOException and managed resources:
try (Selector selector = Selector.open();
     DatagramChannel channel =
             DatagramChannel.open(StandardProtocolFamily.INET)) {

    channel.bind(new InetSocketAddress("127.0.0.1", 0));
    channel.configureBlocking(false);
    SelectionKey key = channel.register(
            selector, SelectionKey.OP_READ);

    // I/O event loop...
}
~~~

**Wrong order:**

~~~java
// WRONG: newly opened channel is still blocking.
DatagramChannel channel = DatagramChannel.open();
channel.register(selector, SelectionKey.OP_READ);
// -> IllegalBlockingModeException
~~~

`register(...)` requires an open channel, an open selector, a compatible provider, and `ops` within `channel.validOps()`.

### Valid Operations

| Channel | Typically valid operations |
| --- | --- |
| `ServerSocketChannel` | `SelectionKey.OP_ACCEPT` |
| `SocketChannel` | `OP_CONNECT`, `OP_READ`, `OP_WRITE` |
| `DatagramChannel` | `OP_READ`, `OP_WRITE` |

Do not register `OP_ACCEPT` on `DatagramChannel` or `OP_READ` on `ServerSocketChannel`; doing so violates the valid operations set and can trigger `IllegalArgumentException`.

You can check programmatically:

~~~java
// Illustrative snippet:
int supported = channel.validOps();
boolean canRead = (supported & SelectionKey.OP_READ) != 0;
~~~

### Selector Reports Readiness, Not Business Logic Completion

`select()` and `select(timeout)` report which keys are ready for I/O states. Afterward, **the application still must call `accept`/`receive`/`read`/`write`**, handle the return values, and update state.

Do not infer `key.isReadable()==true` means **a complete business message** has arrived, or `key.isWritable()==true` means all pending bytes are guaranteed to finish writing.

## 6. Basic Event Loop Structure

~~~java
// Illustrative code snippet inside a method handling IOException.
// selector is open, channels are registered non-blocking.
while (running) {
    int changed = selector.select(1000); // timeout millis
    if (changed == 0) {
        // No new/updated ready keys, or wakeup/timeout.
        continue;
    }

    Iterator<SelectionKey> it =
            selector.selectedKeys().iterator();

    while (it.hasNext()) {
        SelectionKey key = it.next();
        it.remove(); // Very important: remove key from selected set.

        if (!key.isValid()) {
            continue;
        }
        if (key.isAcceptable()) {
            // ((ServerSocketChannel) key.channel()).accept();
        }
        if (key.isConnectable()) {
            // ((SocketChannel) key.channel()).finishConnect();
        }
        if (key.isReadable()) {
            // Read/receive bytes currently ready.
        }
        if (key.isWritable()) {
            // Flush pending output; may write only partially.
        }
    }
}
~~~

Imports for `Iterator`/`SelectionKey` and channel types are needed. The snippet above is only a **conceptual skeleton**, not a complete application. Real programs require state machines, error handling, per-connection buffers, queue bounds, backpressure, timeouts, and shutdown logic.

### Why Must the Key Be Removed from the Selected Set?

`Selector.selectedKeys()` is the set of keys detected as ready. Per contract, calling `selectedKeys()` **does not automatically remove handled keys**. Leaving them behind can cause the next iteration to reprocess stale readiness or trigger duplicate logic. Using an iterator and calling `remove()` after retrieving the key is the standard pattern.

### `select(0)` Does Not Mean “Poll Immediately”

In the `Selector.select(long timeout)` API, **timeout=0** means wait indefinitely just like `select()`, not non-blocking poll. To check readiness immediately without blocking, call `selector.selectNow()`. Do not accidentally turn an event loop into an indefinite block when the developer intended “poll every 0 milliseconds”.

### When to Use `OP_WRITE`?

A TCP socket is usually writable most of the time. Keeping `OP_WRITE` registered even when the application has no bytes to send can cause the event loop to wake up continuously and burn CPU. Enable `OP_WRITE` only when there is **pending output**, and disable it once the queue is empty. With non-blocking `SocketChannel.write`, preserve buffer state after partial writes.

## 7. Switching Back to Blocking Mode: Must Deregister First

This is the constraint most prone to bugs:

- `configureBlocking(false)` switches a channel to non-blocking for selector registration.
- If a channel **is currently registered with one or more selectors**, calling `configureBlocking(true)` throws **`IllegalBlockingModeException`**.
- `SelectionKey.cancel()` marks the key for cancellation and **does not guarantee deregistration finishes immediately on the next line of code**.
- Deregistration is processed by the selector during the **next selection operation** (or when the selector closes).
- Only switch back to blocking once the channel **is truly no longer registered**.

Safe sequence when an event loop relinquishes ownership of a channel:

~~~java
// Illustrative snippet assuming key belongs to channel/selector.
// Must coordinate with the thread owning the selector.
key.cancel();
selector.selectNow();               // Processes cancelled-key set.
channel.configureBlocking(true);    // Safe after deregistration.
~~~

If the channel is registered with **multiple selectors**, cancel and complete deregistration on **all relevant selectors** before switching to blocking.

Do not take `key.isValid()==false` as sufficient proof that the channel has deregistered. A cancelled key becomes invalid immediately while `channel.isRegistered()` may still return `true` briefly.

### Some Design Approaches

**Prefer keeping one mode for the entire lifecycle:** simple applications pick blocking or selector-based non-blocking from creation to close, avoiding mode transitions altogether.

**When switching modes is unavoidable:** ensure the channel is no longer driven by the event loop, cancel keys, wake up the selector if a thread is inside `select()`, wait for the selector to process cancellations with zero remaining registrations, and only then call `configureBlocking(true)`.

**Do not** use `Thread.sleep(...)` to “wait long enough for the key to disappear”. Use proper synchronization/handoff and lifecycle signals.

## 8. Do `SelectionKey`, `Selector`, and Lifecycle Differ?

A system involves three objects:

| Object | Role | What happens on close/cancel? |
| --- | --- | --- |
| `DatagramChannel` / `SocketChannel` / `ServerSocketChannel` | OS socket resource, I/O state | `close()` closes the channel and cancels associated keys |
| `SelectionKey` | Represents a channel ↔ selector registration | `cancel()` requests deregistration, **does not close the channel** |
| `Selector` | Multiplexes readiness of multiple channels | `close()` cancels registrations and selector resources, **does not automatically close all application channels** |

**Do not equate the three actions:**

~~~text
key.cancel()       -> cancels key registration with the selector
selector.close()   -> closes selector and deregisters channels
channel.close()    -> closes the corresponding channel/socket
~~~

Calling only `key.cancel()` leaves the channel open, bound/connected, and usable for I/O in its current mode. Closing only the selector does not necessarily close the channels, and socket handles can remain open. Closing the channel cancels its keys; removing the registration from the selector may occur on the next selection operation.

### Conceptual Lifecycle State

~~~text
NEW / OPEN
  |
  +--> BOUND (UDP receiver, TCP listener)
  |
  +--> CONNECTING / CONNECTED (TCP client)
  |
  +--> NONBLOCKING + REGISTERED (if Selector is chosen)
  |        |
  |        +--> key.cancel()
  |        +--> selector processes deregistration
  |
  +--> CLOSED (channel.close())
~~~

**This is not a standard enum state** of `SelectableChannel`. Bound, connected, registered, blocking, and open states are **independent attributes** that can coexist. For example, a UDP channel can be **bound**, **unconnected**, **non-blocking**, **registered**, and **open** simultaneously.

## 9. Resource Management with try-with-resources

Because `Channel` and `Selector` implement `AutoCloseable`/`Closeable`, Java can close them automatically when exiting a block:

~~~java
// Illustrative snippet:
try (Selector selector = Selector.open();
     DatagramChannel channel =
             DatagramChannel.open(StandardProtocolFamily.INET)) {

    channel.configureBlocking(false);
    // ...register, process I/O...
} // selector and channel are closed when exiting scope.
~~~

Strengths:

- Closes resources even when an exception occurs inside the `try` body.
- Reduces socket/selector resource leaks.
- Closes resources in reverse order of initialization.
- Keeps channel ownership responsibilities clear.

### Who Is Responsible for Closing?

If a method **creates** a channel and does not transfer ownership out, that method should usually close it. If it returns the channel to a caller or registers it with a long-lived event loop, clearly state **who** will close it, when, and under which error conditions. Avoid both **nobody closes it** and **two components closing it unexpectedly**.

Example:

~~~java
// Illustrative snippet: method creates channel and transfers ownership to caller.
static DatagramChannel openReceiver() throws IOException {
    DatagramChannel ch =
            DatagramChannel.open(StandardProtocolFamily.INET);
    try {
        ch.bind(new InetSocketAddress("127.0.0.1", 0));
        return ch; // Caller assumes responsibility for closing the channel.
    } catch (IOException | RuntimeException ex) {
        ch.close();
        throw ex;
    }
}
~~~

This method code compiles when placed inside a class with appropriate imports. Once finished, the caller uses `try (DatagramChannel receiver = openReceiver()) { ... }`.

### Closing Can Affect Blocking Threads

Per the Java NIO channel contract, closing a channel from another thread can cause a blocked I/O operation to terminate with **`AsynchronousCloseException`** or an operation-specific result. Interrupting a thread during I/O on an interruptible channel can close the channel and report **`ClosedByInterruptException`**. Therefore, shutdown is not merely “setting boolean running=false”: blocking threads need a proper wakeup/cancellation mechanism.

**Do not** assume a closed `SocketChannel` can be reopened: after close, create a new channel.

## 10. Blocking Channels, Non-Blocking Channels, and Socket Adapters

Java still has classic socket APIs like `java.net.Socket` or `DatagramSocket`. When accessing the adapter via `channel.socket()`:

- The adapter and channel may **share the underlying socket**; closing one side usually affects the other.
- Some adapter operations require blocking mode; if the channel is non-blocking, they can throw **`IllegalBlockingModeException`**.
- When building an abstraction layer, avoid having two components concurrently own the channel lifecycle without a clear contract.
- In NIO code, prefer operating directly via `SocketChannel`/`DatagramChannel` and `ByteBuffer` when using selectors.

Do not mix them like this:

~~~java
// Risky conceptual snippet: not complete code.
channel.configureBlocking(false);
// Then using channel.socket().getInputStream() on another thread
// while assuming all blocking semantics still hold as before.
~~~

With TCP adapters and non-blocking mode, `InputStream`/`OutputStream` operations may no longer behave appropriately. If you want to mix APIs, check the Javadoc and mode state carefully.

## 11. How TCP Differs from UDP When Choosing Blocking Mode

### 11.1. TCP Server (`ServerSocketChannel`)

**Blocking:**

~~~java
// Illustrative snippet inside a try block with a bound server.
SocketChannel client = server.accept(); // Waits for an incoming connection.
try (client) {
    // Read/write per protocol, handling EOF and timeouts.
}
~~~

**Non-blocking:**

~~~java
// Illustrative snippet.
server.configureBlocking(false);
server.register(selector, SelectionKey.OP_ACCEPT);

// On OP_ACCEPT readiness:
SocketChannel client = server.accept();
if (client != null) {
    client.configureBlocking(false);
    client.register(selector, SelectionKey.OP_READ);
}
~~~

Understand that **each accepted client channel** has its own lifecycle. If you want to use `Selector`, ensure the **client is also non-blocking** before registering. `accept()` can return `null` in non-blocking mode; do not assume it is a valid client object when no connection is ready.

### 11.2. TCP Client (`SocketChannel`)

Blocking:

~~~java
// Illustrative snippet:
try (SocketChannel client =
             SocketChannel.open(StandardProtocolFamily.INET)) {
    client.connect(new InetSocketAddress("127.0.0.1", 9000));
    // After connect succeeds, read/write.
}
~~~

Non-blocking:

~~~java
// Illustrative snippet:
client.configureBlocking(false);
boolean connected = client.connect(remote);

if (!connected) {
    client.register(selector, SelectionKey.OP_CONNECT);
    // On isConnectable():
    // if (client.finishConnect()) update interestOps to OP_READ/WRITE.
}
~~~

Do not treat `connect(...)==false` as an error. It signals the connection is **in progress** in non-blocking mode. `finishConnect()` may still be unfinished or throw `IOException` if it failed. Do not read/write as if connected before the connection process finishes.

### 11.3. Partial TCP Read/Write

In non-blocking mode:

~~~java
// Illustrative snippet with a connected SocketChannel.
int bytesRead = client.read(dst);
if (bytesRead == 0) {
    // No new bytes available right now.
} else if (bytesRead == -1) {
    // EOF: peer closed or half-closed its output side.
}
~~~

With `write(src)`, only part of `src.remaining()` might be written. The remainder is tracked by `ByteBuffer.position()` and must be preserved to continue writing when writable. Do not accidentally call `flip()` wrongly and retransmit already-sent bytes.

### 11.4. UDP (`DatagramChannel`)

In blocking mode, `receive(dst)` waits for a datagram. In non-blocking mode, it can return `null`; if a datagram arrives, the buffer position advances by the number of bytes written.

~~~java
// Illustrative snippet:
ByteBuffer dst = ByteBuffer.allocate(1024);
SocketAddress peer = datagram.receive(dst);

if (peer != null) {
    dst.flip();
    // Read bytes belonging to the received datagram.
}
~~~

Do not infer `peer==null` means “the UDP peer closed the stream” — UDP has no TCP-style EOF. For UDP, `connect(remote)` only pins the peer for send/receive and enables `read/write`; it does not establish a TCP session or guarantee delivery.

## 12. Complete Java 17+ Program: INET, Both Blocking Modes, and Channel Closing

This example uses **IPv4 loopback (`127.0.0.1`)** so it does not depend on Internet connectivity, uses no extra threads, and requires no special privileges. It demonstrates:

1. `DatagramChannel.open(StandardProtocolFamily.INET)` creates a channel in blocking mode.
2. `configureBlocking(false)` before `register`.
3. Inability to switch back to blocking while a selector registration exists.
4. `Selector.select(timeout)` waiting for readiness with a bounded timeout.
5. `SelectionKey.cancel()` + `selectNow()` processing deregistration before switching back to blocking.
6. `try-with-resources` closing channels even if an error occurs.

Create the file **`ProtocolFamilyLifecycleDemo.java`**:

~~~java
import java.io.IOException;
import java.net.InetAddress;
import java.net.InetSocketAddress;
import java.net.SocketAddress;
import java.net.StandardProtocolFamily;
import java.nio.ByteBuffer;
import java.nio.charset.StandardCharsets;
import java.nio.channels.DatagramChannel;
import java.nio.channels.IllegalBlockingModeException;
import java.nio.channels.SelectionKey;
import java.nio.channels.Selector;

public final class ProtocolFamilyLifecycleDemo {

    public static void main(String[] args) throws IOException {
        InetAddress loopback = InetAddress.getByName("127.0.0.1");

        DatagramChannel receiver =
                DatagramChannel.open(StandardProtocolFamily.INET);

        try (receiver;
             Selector selector = Selector.open();
             DatagramChannel sender =
                     DatagramChannel.open(StandardProtocolFamily.INET)) {

            receiver.bind(new InetSocketAddress(loopback, 0));

            System.out.println(
                    "new channel blocking: " + receiver.isBlocking());

            receiver.configureBlocking(false);
            System.out.println(
                    "non-blocking configured: " + !receiver.isBlocking());

            SelectionKey key =
                    receiver.register(selector, SelectionKey.OP_READ);
            System.out.println(
                    "registered for READ: "
                            + (receiver.isRegistered() && key.isValid()));

            boolean blockingRejected = false;
            try {
                receiver.configureBlocking(true);
            } catch (IllegalBlockingModeException expected) {
                blockingRejected = true;
            }
            System.out.println(
                    "blocking while registered rejected: "
                            + blockingRejected);

            byte[] message = "PING".getBytes(StandardCharsets.UTF_8);
            SocketAddress target = receiver.getLocalAddress();
            int sent = sender.send(ByteBuffer.wrap(message), target);
            if (sent != message.length) {
                throw new IOException("UDP send was incomplete");
            }

            int ready = selector.select(3000);
            if (ready == 0 || !key.isReadable()) {
                throw new IOException("No readable event in 3 seconds");
            }
            System.out.println("selected READ: true");

            ByteBuffer incoming = ByteBuffer.allocate(64);
            SocketAddress peer = receiver.receive(incoming);
            if (peer == null) {
                throw new IOException("Unexpected empty receive");
            }
            incoming.flip();
            String text = StandardCharsets.UTF_8.decode(incoming)
                    .toString();

            System.out.println("received: " + text);

            selector.selectedKeys().clear();
            key.cancel();
            selector.selectNow();  // Process cancelled registrations.

            receiver.configureBlocking(true);
            System.out.println(
                    "blocking restored: " + receiver.isBlocking());
        }

        System.out.println(
                "receiver open after scope: " + receiver.isOpen());
    }
}
~~~

### Compile and Run

Use JDK 17+ with IPv4 loopback and permission to open local UDP sockets:

~~~bash
javac ProtocolFamilyLifecycleDemo.java
java ProtocolFamilyLifecycleDemo
~~~

**Expected stdout if loopback UDP works normally:**

~~~text
new channel blocking: true
non-blocking configured: true
registered for READ: true
blocking while registered rejected: true
selected READ: true
received: PING
blocking restored: true
receiver open after scope: false
~~~

### Reading Each Result

- **`new channel blocking: true`**: a new `SelectableChannel` defaults to blocking.
- **`non-blocking configured: true`**: `configureBlocking(false)` updates the mode.
- **`registered for READ: true`**: the selector was registered with a valid key.
- **`blocking while registered rejected: true`**: attempting to switch to blocking while still registered triggers `IllegalBlockingModeException`, and the demo catches **the exact error type**.
- **`selected READ: true`**: a loopback datagram arrived within the timeout, and `Selector` detected the channel as readable.
- **`received: PING`**: `DatagramChannel.receive` fetched one UDP datagram, and `ByteBuffer.flip()` prepared it for reading.
- **`blocking restored: true`**: the key was cancelled and the selector processed deregistration, so the mode could be switched back.
- **`receiver open after scope: false`**: `try-with-resources` closed the `receiver` resource.

**Environment conditions:** UDP does not guarantee delivery. If the OS, sandbox, or firewall blocks loopback, the program may throw `IOException`/`SocketException` instead of printing the full stdout. The code uses `select(3000)` to avoid waiting indefinitely. A successful loopback result also does not prove an Internet path will always deliver datagrams.

### Can It Run on Java 15?

The APIs in the program existed before or in Java 15; the program **does not** use records, switch previews, or `StandardProtocolFamily.UNIX`. On a compiler still supporting Java 15, you can verify:

~~~bash
javac --release 15 ProtocolFamilyLifecycleDemo.java
~~~

No `--enable-preview` is needed.

## 13. Why Cannot Cancellation Be Treated as Instant Deregistration?

Per the `SelectableChannel` and `Selector` Javadocs:

- `SelectionKey.cancel()` places the key into the **cancelled-key set**.
- The selector removes cancelled keys and performs deregistration during **a subsequent selection operation**.
- `channel.isRegistered()` can remain true during the interim even though the key is already invalid.
- `channel.configureBlocking(true)` is valid only when there are no remaining registrations with **any selector**.
- `selector.close()` invalidates keys/deregisters with that selector; channels must still be closed separately if you do not want to keep the sockets open.

To test lifecycle in larger applications, you can follow a confirmed sequence:

~~~text
event-loop owner receives shutdown/transfer request
        |
        v
stop scheduling new I/O on channel
        |
        v
cancel key(s), call selector.wakeup() if needed
        |
        v
selector executes selection/cancellation processing
        |
        v
deregistration observed/acknowledged
        |
        v
choose configureBlocking(true) OR close channel
~~~

Do not try to re-register the same channel with a selector when the old key was just cancelled and the selector **has not yet processed the cancellation**; you may get `CancelledKeyException`. A `selectNow()` call on the corresponding selector executes the deregistration step in simple examples.

## 14. Clean Shutdown in Multi-Threaded Event Loops

When an event loop runs in its own thread, setting `running=false` from another thread **does not necessarily wake up** a blocked `selector.select()`. A typical shutdown design includes:

1. Stop accepting new requests/connections.
2. Mark the shutdown state (e.g., `AtomicBoolean` or synchronized signaling).
3. Call `selector.wakeup()` so `select()` returns early, letting the event loop read the stop flag.
4. Stop new registrations and finish/cancel pending operations per timeout.
5. Close each client channel / UDP channel / server channel owned by the event loop.
6. Close the selector and release attachments, buffers, tasks, and queues.
7. Join threads / await executor termination within a deadline to avoid leaks.
8. Log the shutdown reason without treating intentional shutdown exceptions as unexpected business errors.

Illustrative snippet:

~~~java
// selector and running belong to the same lifecycle-managing component.
// running is an AtomicBoolean; the event loop checks running.get().
running.set(false);
selector.wakeup();
~~~

`wakeup()` **does not close channels automatically**, release ByteBuffers, or stop processing tasks. It only affects the selector wait; the rest of the shutdown logic belongs to the application.

### When Closing a Channel from Another Thread

If one thread is blocked on a channel and another thread closes it, I/O can terminate with an exception such as `AsynchronousCloseException`. If a thread is interrupted while performing interruptible I/O, the channel may be closed and throw `ClosedByInterruptException`. Depending on the operation, some paths have specific outcomes (e.g., TCP input shutdown may return EOF).

Therefore:

- Treat cancellation/shutdown as an intentional lifecycle case.
- Do not continue reading/writing after the channel is closed.
- Do not infinitely retry `ClosedChannelException` on the old channel.
- To reconnect, **create a new channel**, and bind/connect/register again per policy.
- Take care to avoid deadlocks between the selector thread and the thread requesting shutdown.

## 15. Unix-Domain Sockets in Modern JDKs: Family and Lifecycle

**JEP 380** brought Unix-domain socket channels into Java **16**. An initialization example **on JDK 17+**, if supported by the OS:

~~~java
// Illustrative snippet; requires IOException handling and closing channels.
try (ServerSocketChannel server =
             ServerSocketChannel.open(StandardProtocolFamily.UNIX);
     SocketChannel client =
             SocketChannel.open(StandardProtocolFamily.UNIX)) {
    // server.bind(UnixDomainSocketAddress.of(path));
    // client.connect(UnixDomainSocketAddress.of(path));
}
~~~

This is a **syntax skeleton** with no real bind/connect and is not a standalone runnable program. Unix-domain sockets use **`UnixDomainSocketAddress`** instead of IPv4/IPv6 `InetSocketAddress`, typically for same-host IPC. Depending on the OS, the socket path lives in the filesystem and requires managing permissions/state, and may need pathname cleanup after closing the channel.

**Differences from UDP/IP:**

- JDK 17's Unix-domain socket support is designed primarily for **stream-style `SocketChannel`/`ServerSocketChannel`**.
- `DatagramChannel.open(StandardProtocolFamily.UNIX)` is unsupported per the Java 17 Javadoc. Do not try to use the same family for both TCP-like channels and datagram channels.
- `configureBlocking`, `Selector`, and `try-with-resources` remain the tools for managing I/O mode and lifecycle across applicable selectable channels, regardless of family.
- Do not assume every OS or JDK build supports the UNIX family or the exact same set of socket options.

### Version Boundary: Java 15 vs. Java 16+

| API / concept | Java 15 | Modern JDK 17+ |
| --- | --- | --- |
| `StandardProtocolFamily.INET`/`INET6` | Available | Available |
| `DatagramChannel.open(ProtocolFamily)` | Available | Available |
| `SocketChannel.open(ProtocolFamily)` | Available, since Java 15 | Available |
| `ServerSocketChannel.open(ProtocolFamily)` | Available, since Java 15 | Available |
| `configureBlocking`/`Selector` | Available | Available |
| `StandardProtocolFamily.UNIX` + `UnixDomainSocketAddress` | **Not yet available** | Available since Java 16 if platform supports |
| Official virtual threads | **Not yet available** | Available since Java 21, an alternative for blocking-style I/O |

Use only APIs matching the **source/target Java version** your application is compiling for. Do not mix JDK 17/21 code and claim the entire thing runs on Java 15.

## 16. Common API Errors and Diagnostics

| Error/symptom | Common cause | How to handle |
| --- | --- | --- |
| `IllegalBlockingModeException` on `register` | Channel is still blocking | `configureBlocking(false)` before registering |
| `IllegalBlockingModeException` on `configureBlocking(true)` | Channel is still registered | Cancel keys and let selector process deregistration first |
| `CancelledKeyException` | Key was cancelled yet code still uses it or re-registers before deregistration | Check lifecycle; process cancellation in selector |
| `ClosedChannelException` | I/O or register on a closed channel | Do not reuse; create a new channel if needed |
| `ClosedSelectorException` | Using a closed selector | Manage ownership and shutdown properly |
| `IllegalSelectorException` | Channel and selector have incompatible providers | Use compatible channels/selectors |
| `IllegalArgumentException` registering ops | `OP_ACCEPT` on UDP, `OP_READ` on server listener, etc. | Register only bits in `validOps()` |
| `UnsupportedOperationException` opening `INET6` | Platform/JDK/OS does not support IPv6 family | Check environment or apply policy-compliant fallback |
| `UnsupportedOperationException` opening `UNIX` datagram | Java 17 does not support Unix datagram channels | Use stream Unix sockets or IP datagrams as needed |
| `UnsupportedAddressTypeException` | Bind/connect with address type incompatible with family | Use matching `InetSocketAddress` or `UnixDomainSocketAddress` |
| `NotYetBoundException` | `ServerSocketChannel.accept()` before bind | Bind the listener first |
| `NotYetConnectedException` | `SocketChannel.read/write` before connect completes | Complete `connect/finishConnect` |
| `accept()==null` in non-blocking | No client ready yet | Wait for OP_ACCEPT; do not treat null as a SocketChannel |
| `DatagramChannel.receive()==null` | No UDP datagram at non-blocking read time | Wait for readiness and retry per state |
| `SocketChannel.read()==0` | No bytes currently ready | Do not busy-spin; wait for OP_READ |
| `SocketChannel.read()==-1` | TCP peer EOF / input exhausted | Close/half-close per protocol |
| `SocketChannel.write` writes partially | Output buffer/OS did not accept everything | Retain `ByteBuffer` and register OP_WRITE while backlogged |
| 100% CPU with selector | Leaving `OP_WRITE` enabled continuously or failing to remove selected keys | Manage interests and the selected-key set |
| `select(0)` waits forever | Zero timeout means wait indefinitely | Use `selectNow()` for non-blocking polling |
| Still `isRegistered` after `key.cancel()` | Deregistration is deferred | Let the selector perform a selection operation |
| Closing selector leaves sockets open | `Selector.close()` does not automatically close application channels | Close every owned channel |
| Shutdown blocked on `select()` | Forgot `wakeup()` / proper close | Signal + wakeup + orderly shutdown |
| Loopback test passes yet production fails | Different address family/firewall/route/provider | Test in real environment; handle failures |

## 17. Production Deployment Checklist

1. Explicitly determine `ProtocolFamily`: INET, INET6, or UNIX (if target JDK/OS supports it).
2. Bind/connect using addresses matching the family; do not rely on unguaranteed dual-stack behavior.
3. Decide blocking vs. non-blocking **before starting the event loop**.
4. If using Selector: call `configureBlocking(false)` **before register**.
5. Register valid operation bits; inspect `validOps()` when needed.
6. Handle all non-blocking I/O return values: `null`, `0`, `-1`, and partial writes.
7. Use `selector.selectedKeys().iterator().remove()` or a well-defined mechanism to avoid reprocessing old keys.
8. Do not keep `OP_WRITE` registered when no bytes are waiting to send; avoid busy spinning.
9. If switching back to blocking, cancel/deregister **all keys** and wait for the selector to complete.
10. Define ownership: who closes listeners, clients, datagram channels, selectors, and task queues?
11. Use `try-with-resources` for short-lived channels; long-lived channels need a clear lifecycle manager.
12. On shutdown, signal, `wakeup()`, stop accepting work, drain/cancel operations, close, and join.
13. Implement timeouts, buffer bounds, backpressure, max concurrent sessions, and controlled error handling.
14. For UDP, remember datagrams can be lost/truncated; for TCP, remember streams do not preserve message boundaries.
15. Verify JDK version: UNIX family from Java 16, virtual threads from Java 21.
16. Measure CPU, memory, file descriptors, open channel count, and selector wakeups rather than benchmarking “blocking vs. nonblocking” with micro-examples alone.
17. Do not call `configureBlocking` haphazardly from multiple threads; synchronize with the owner/event loop.
18. Clean up resources on every error path, and do not retry on closed channels.

## 18. Self-Check Exercises and Answers

**Exercise 1.** Does `DatagramChannel.open(StandardProtocolFamily.INET6)` automatically switch I/O to non-blocking?

**Answer:** **No.** Family specifies the IPv6 socket type; the new channel still defaults to blocking. You must call `configureBlocking(false)` separately.

**Exercise 2.** Why can `channel.register(selector, OP_READ)` throw `IllegalBlockingModeException`?

**Answer:** Because the `SelectableChannel` is in blocking mode. You must switch to non-blocking before registering.

**Exercise 3.** After calling `key.cancel()`, can you immediately call `channel.configureBlocking(true)`?

**Answer:** **Not reliably.** An invalid key does not mean deregistration has completed. Let the selector process the cancelled-key set via a selection operation, and ensure no other registrations remain.

**Exercise 4.** Does `Selector.close()` close all `SocketChannel`s ever registered with it?

**Answer:** **No.** It deregisters/invalidates keys and releases selector resources, while application channels must be closed by their owners.

**Exercise 5.** A non-blocking `ServerSocketChannel` calls `accept()` and returns `null`. Does that mean the connection closed?

**Answer:** **No.** It simply means no connection is ready yet; wait for `OP_ACCEPT` readiness.

**Exercise 6.** How does `SocketChannel.read(dst)` returning `0` differ from `-1`?

**Answer:** `0` means no bytes were transferred right now; `-1` indicates EOF on the TCP stream. Do not interpret 0 as the peer closing.

**Exercise 7.** `SocketChannel.connect(remote)` returns `false` in non-blocking mode. Does that definitely mean connecting failed?

**Answer:** **No.** The connection may be pending; wait for `OP_CONNECT` and call `finishConnect()`.

**Exercise 8.** `DatagramChannel.receive(dst)` returns `null` in non-blocking mode. Did the UDP peer send EOF?

**Answer:** **No.** UDP has no stream-like EOF. Null means no datagram is currently available to receive.

**Exercise 9.** Can `StandardProtocolFamily.UNIX` be used with `DatagramChannel.open(...)` on JDK 17?

**Answer:** **No**, Unix-domain datagram channels are not supported in Java 17; standard Unix-domain socket channels use `SocketChannel`/`ServerSocketChannel` and appeared in Java 16.

**Exercise 10.** Is using `SocketChannel.open(ProtocolFamily)` valid in `--release 15` source?

**Answer:** Yes, the family overload API for SocketChannel was added in Java 15. However, `StandardProtocolFamily.UNIX` did not exist in Java 15.

**Exercise 11.** Why can leaving `OP_WRITE` enabled continuously cause high CPU usage?

**Answer:** TCP sockets are usually writable, so the selector can report readiness continuously even when the app has no pending bytes. Enable `OP_WRITE` only when flushing output.

**Exercise 12.** Why is calling `selector.select(0)` not a non-blocking poll?

**Answer:** Per Javadoc, a zero timeout means wait indefinitely. Use `selectNow()` to avoid waiting.

**Exercise 13.** If you want to restart a TCP client after `channel.close()`, can you call `connect()` again on the old channel?

**Answer:** No. Create a new channel with the proper family/address, then connect/register under a new lifecycle.

**Exercise 14.** An event loop is blocked in `select()` indefinitely; another thread sets `running=false`. Why might shutdown still stall?

**Answer:** Because the selector has not been woken up. Call `selector.wakeup()` (and execute shutdown logic on the owner thread) or close per design.

**Exercise 15.** When calling parameterless `DatagramChannel.open()`, is it guaranteed to be IPv4?

**Answer:** No. The default family depends on platform/configuration. If IPv4 is required, choose `StandardProtocolFamily.INET`.

**Exercise 16.** Is blocking mode still a modern programming approach?

**Answer:** Yes. It remains a valid choice in Java 15+, especially for straightforward workloads; JDK 21+ also offers virtual threads to scale blocking-style code. Non-blocking/Selector fits multiplexing many channels and managing event loops, rather than being a mandatory replacement.

## 19. Technical Documentation Still Applicable

- **Oracle Java SE 17 — `SelectableChannel`:** https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/channels/SelectableChannel.html
- **Oracle Java SE 17 — `Selector`:** https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/channels/Selector.html
- **Oracle Java SE 17 — `SelectionKey`:** https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/channels/SelectionKey.html
- **Oracle Java SE 17 — `DatagramChannel`:** https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/channels/DatagramChannel.html
- **Oracle Java SE 17 — `SocketChannel`:** https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/channels/SocketChannel.html
- **Oracle Java SE 17 — `ServerSocketChannel`:** https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/channels/ServerSocketChannel.html
- **Oracle Java SE 17 — `StandardProtocolFamily`:** https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/net/StandardProtocolFamily.html
- **JEP 380 — Unix-Domain Socket Channels (Java 16):** https://openjdk.org/jeps/380
- **JEP 444 — Virtual Threads (Java 21):** https://openjdk.org/jeps/444

**Conclusion:** choosing a **protocol family** determines the socket/address family, while choosing a **blocking mode** determines how I/O operations wait or report readiness. Every new selectable channel is **blocking by default**; using `Selector` requires setting **non-blocking before register**. To switch back to blocking, you must **cancel and genuinely deregister** all keys, not merely call `cancel()`. At the end of the lifecycle, manage ownership and close both **channels and selectors**, use `try-with-resources`, and handle shutdown/wakeup, partial I/O, and errors. Do not conflate family, mode, registration, and resource closing — they are **independent yet interacting** facets of Java NIO design.