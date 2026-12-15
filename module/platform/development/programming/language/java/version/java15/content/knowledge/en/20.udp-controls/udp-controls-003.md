# Distinguishing blocking and non-blocking I/O when controlling UDP (Java 15+)

## 1. The problem: same UDP, very different processing flows

When writing Java programs to send/receive UDP, developers commonly encounter two API styles:

- **`java.net.DatagramSocket` / `DatagramPacket`:** traditional socket-style programming, typically with a `receive(...)` call that **blocks** the thread when no datagram is available yet.
- **`java.nio.channels.DatagramChannel`:** an NIO API that can run in **blocking** or **non-blocking** mode. In non-blocking mode, it can work with a `Selector` to serve many sockets across one or a few event-loop threads.

**The most important point: UDP itself does not determine whether I/O is blocking or non-blocking.** UDP is a datagram transport protocol; blocking/non-blocking behavior belongs to the **API and the program's I/O configuration**.

This lesson clarifies:

1. Whether `DatagramSocket.receive` waits, and how `setSoTimeout` differs from non-blocking.
2. Why **`DatagramChannel` is still blocking by default**, even though it belongs to NIO.
3. How `configureBlocking(false)` changes the result of `DatagramChannel.receive`.
4. How `Selector`, `SelectionKey.OP_READ`, `select(timeout)`, and the event loop work.
5. How to inspect data using `ByteBuffer`, preserve datagram boundaries, and avoid CPU-spinning loops.
6. Choosing between blocking and non-blocking based on socket count, threading model, complexity, and performance measurement.

These are APIs **that still apply in modern Java**, compatible with Java 15. `DatagramSocket` remains a valid API; do not claim it has been replaced or deprecated merely because NIO exists. Java 15 also introduced **JEP 373**, improving the underlying implementation of the legacy DatagramSocket APIs without forcing applications to rewrite to `DatagramChannel`.

## 2. UDP transmits datagrams, not a byte stream like TCP

Before comparing the two I/O styles, remember UDP's characteristics:

- **No guaranteed transport connection** like a TCP handshake. Each datagram has a destination address, destination port, and payload; the receiver can obtain the source address/port.
- **No guarantee datagrams arrive**, no ordering guarantee, and no automatic duplicate elimination.
- **Message boundaries are preserved:** one receive processes **one datagram**, not a continuous byte stream like TCP. If the buffer is too small, the excess portion of the datagram may be **truncated**, rather than waiting for the next `receive` to read the rest.
- UDP does not automatically provide retries, acknowledgments, reliable backpressure, flow control, or encryption. If the business requirements need those properties, design an application-layer protocol or choose an appropriate transport.
- `DatagramChannel.connect(remote)` **does not perform a TCP handshake**. It sets a default peer address / send-receive filter and enables `read/write` on the connected channel, but does not turn UDP into TCP.

Example of a datagram:

~~~text
Sender: 127.0.0.1:53001
    |
    | UDP datagram: "PING"
    v
Receiver: 127.0.0.1:53002
    |
    +-- Received => one receive operation retrieves that datagram
    |
    +-- No datagram yet => the call may wait or return immediately
        depending on the API's BLOCKING MODE
~~~

**Blocking/non-blocking describes the thread's I/O call behavior**, not UDP's delivery likelihood, reliability, or ordering.

## 3. What does blocking I/O mean?

**Blocking I/O** is a style of call that can make the executing thread **wait** until a condition to proceed occurs, or a timeout/error/interruption from closing the socket or another cause happens.

With UDP, the classic example:

~~~java
DatagramSocket socket = new DatagramSocket(9999);
byte[] bytes = new byte[2048];
DatagramPacket packet = new DatagramPacket(bytes, bytes.length);

socket.receive(packet); // WAITS until a datagram arrives or an error/timeout occurs.
~~~

If no matching UDP datagram is available yet, the thread calling `receive` does not return immediately to do other work. When a datagram arrives, `DatagramPacket` holds the payload, actual received length, source address, and source port.

In real code, close the socket when no longer needed:

~~~java
try (DatagramSocket socket = new DatagramSocket(9999)) {
    byte[] bytes = new byte[2048];
    DatagramPacket packet = new DatagramPacket(bytes, bytes.length);
    socket.receive(packet);
    System.out.println("bytes=" + packet.getLength());
}
~~~

This **illustrates a socket listening on port 9999**, not a complete program with a sender. If no datagram is sent, `receive` can wait a very long time.

### 3.1. `DatagramSocket.setSoTimeout`: limits wait time, does not switch to NIO

`DatagramSocket` provides the API:

~~~java
socket.setSoTimeout(1000);
~~~

The value is in **milliseconds**. When `SO_TIMEOUT > 0`, a waiting `receive` may throw `SocketTimeoutException` if the deadline expires without receiving a matching datagram. `SO_TIMEOUT == 0` means **wait indefinitely** until data arrives, the socket is closed, or another error occurs.

Example given an existing socket:

~~~java
try {
    socket.receive(packet);
    System.out.println("received=" + packet.getLength());
} catch (SocketTimeoutException timeout) {
    System.out.println("no packet before deadline");
}
~~~

**`setSoTimeout(1000)` is still blocking I/O**: the thread can **wait up to 1000 ms**. A timeout does not make `receive` immediately return "no packet yet" like a non-blocking channel.

After throwing `SocketTimeoutException`, the socket remains valid if no other error occurred; you can keep receiving datagrams or run timeout logic.

### 3.2. When is blocking suitable?

Blocking UDP is often suitable for:

- Small programs, one or a few UDP sockets, moderate traffic.
- Diagnostic tools, simple background tasks, clients sending a request and waiting for a response.
- One dedicated thread receiving datagrams and pushing data to a queue/worker pool.
- Servers with few inputs needing code that is easier to understand and debug than an event loop.

**Blocking a thread does not automatically mean "slow".** The JVM/OS can efficiently park a thread while waiting for data. With an appropriate number of sockets and threads, a blocking design can be simple, stable, and performant enough.

## 4. `DatagramChannel`: NIO, yet still blocking by default

A common misconception: "Using `java.nio` is automatically non-blocking." **False.**

`DatagramChannel.open(...)` creates a channel **in blocking mode by default**. You can check `channel.isBlocking()`.

~~~java
import java.net.InetSocketAddress;
import java.nio.channels.DatagramChannel;

try (DatagramChannel channel = DatagramChannel.open()) {
    channel.bind(new InetSocketAddress("127.0.0.1", 0));

    System.out.println(channel.isBlocking()); // true
}
~~~

A `DatagramChannel` in blocking mode has `receive(ByteBuffer)` **wait** if no matching datagram is available yet, similar to waiting for data on an ordinary socket.

The API difference is that data is written into a `ByteBuffer` and `receive` returns the source's `SocketAddress`:

~~~java
ByteBuffer buffer = ByteBuffer.allocate(2048);
SocketAddress sender = channel.receive(buffer);
buffer.flip();
~~~

The snippet above is **illustrative in a context with `channel`**, not a complete program. If no datagram is available, `receive` can block for a long time. `buffer.flip()` prepares the written bytes for reading.

### 4.1. `ByteBuffer` has state: position, limit, capacity

The proper reading workflow is typically:

~~~java
buffer.clear();                 // position = 0, limit = capacity
SocketAddress source = channel.receive(buffer); // write bytes
if (source != null) {
    buffer.flip();              // position = 0, limit = bytes written
    String text = StandardCharsets.UTF_8.decode(buffer).toString();
}
~~~

In the illustrative snippet, imports for `java.nio.ByteBuffer`, `java.net.SocketAddress`, and `java.nio.charset.StandardCharsets` are needed. It is not standalone without `channel`/`buffer`.

- `clear()` **does not erase actual bytes** in the buffer; it resets indices for writing new data.
- `receive` writes bytes into `ByteBuffer` at the current `position`, advancing position.
- `flip()` switches the buffer from writing state to reading state.
- If you forget `clear` before the next receive, the buffer may have no space left to write.
- If you forget `flip`, the decoder may read empty space or wrong data.

With UDP, **each datagram must be processed according to its exact length**. Do not assume one receive always captures the entire datagram if capacity is smaller than the payload.

## 5. Non-blocking I/O: `configureBlocking(false)`

To put a `DatagramChannel` into non-blocking mode, call:

~~~java
channel.configureBlocking(false);
System.out.println(channel.isBlocking()); // false
~~~

Then:

~~~java
buffer.clear();
SocketAddress source = channel.receive(buffer);
if (source == null) {
    // No datagram is ready at this moment.
    // Thread is NOT held waiting for a packet.
} else {
    buffer.flip();
    // Process one received datagram.
}
~~~

**Core semantics:**

- In blocking mode, `receive` may **wait until a datagram arrives**.
- In non-blocking mode, if no datagram is available yet, `receive` **returns `null` immediately** instead of waiting.
- If a datagram is available, it writes bytes into the buffer and returns the source `SocketAddress`.
- `null` does **not** mean the connection closed, the peer is offline, or UDP "ended". It only means **no datagram is available at that exact moment**.
- `receive` can throw `IOException` or errors when the channel is closed or an operation is invalid. Handle exceptions separately; do not collapse all exceptions into "no data yet".

Do not put it in a tight loop like this without a waiting mechanism:

~~~java
// BUG: CPU usage can spike high when the socket is empty.
while (true) {
    buffer.clear();
    SocketAddress source = channel.receive(buffer);
    if (source == null) {
        continue; // busy spinning
    }
    processDatagram(buffer);
}
~~~

This is **bug-illustrating pseudocode**; `processDatagram` is not a JDK API. Looping continuously when `receive==null` causes the thread to spin and burn CPU with no data.

Common solutions are a **`Selector` waiting for readiness events**, or a controlled polling schedule for very small tasks.

### 5.1. Non-blocking != never waiting anywhere

In an event loop, **channels are configured non-blocking** so each `receive` operation never holds the thread long. However, the event loop itself can still **wait** inside `selector.select()` to avoid consuming CPU.

This is not a contradiction:

- `DatagramChannel.receive` does not block.
- `Selector.select(timeout)` **can block the event-loop thread** until a channel is ready or the timeout expires.
- When `select` reports readiness, the event loop quickly processes the pending datagrams.

**Non-blocking I/O does not necessarily mean "no thread waits".** It is a way of organizing **centralized waiting on events** rather than creating one blocking thread per socket.

## 6. `Selector` and `OP_READ`: waiting for readability

`Selector` monitors multiple `SelectableChannel`s via `SelectionKey`s. `DatagramChannel` supports readiness registration when **in non-blocking mode**.

~~~java
channel.configureBlocking(false);

try (Selector selector = Selector.open()) {
    channel.register(selector, SelectionKey.OP_READ);

    int selected = selector.select(1000);
    if (selected > 0) {
        // At least one key reported readiness.
        // Iterate selector.selectedKeys() and receive(...)
    }
}
~~~

**Mandatory requirement:** A channel registered with a selector must be in non-blocking mode; attempting to register a blocking channel may throw `IllegalBlockingModeException`.

Key concepts:

| Component | Role |
| --- | --- |
| `channel.configureBlocking(false)` | Allows channel I/O operations to return immediately when unable to complete yet. |
| `selector.register(channel, OP_READ)` or `channel.register(selector, OP_READ)` | Asks the selector to monitor the channel for readability. |
| `selector.select(timeout)` | Waits at most the specified duration for readiness; may return `0` on timeout. |
| `selector.selectNow()` | Checks readiness **without waiting**. |
| `selector.selectedKeys()` | The keys selected in this pass; the application must process and remove keys from the selected set. |
| `key.isReadable()` | The channel is reported readable under `OP_READ`. |
| `channel.receive(buffer)` | Actually reads a datagram if present; in non-blocking mode may still return `null`. |
| `key.cancel()` | Cancels the registration when the channel no longer needs monitoring. |

**Readiness is a hint that an operation may proceed, not a business guarantee.** Another thread might read the datagram before the event loop calls `receive`; non-blocking `receive` must always handle a `null` result.

### 6.1. Why remove/clear selected keys?

After `select`, `Selector.selectedKeys()` is the set of keys selected by the selector. If you do not remove a key after handling it, the event loop may keep reprocessing an already-selected key and cause unwanted repeated logic.

A common pattern:

~~~java
Iterator<SelectionKey> iterator = selector.selectedKeys().iterator();
while (iterator.hasNext()) {
    SelectionKey key = iterator.next();
    iterator.remove();

    if (!key.isValid()) {
        continue;
    }
    if (key.isReadable()) {
        DatagramChannel dc = (DatagramChannel) key.channel();
        buffer.clear();
        SocketAddress source = dc.receive(buffer);
        if (source != null) {
            buffer.flip();
            // Process datagram.
        }
    }
}
~~~

This is an **illustrative code snippet inside an event loop**, not a standalone class. Appropriate variables and imports are required.

### 6.2. `OP_WRITE` and the risk of a busy loop

`DatagramChannel` supports sending; in non-blocking mode, `send(ByteBuffer, SocketAddress)` may **return 0** when the system cannot send the datagram immediately. An event loop can monitor `OP_WRITE` when there is pending data to retry sending.

However, in many environments, a UDP socket is often **always marked writable**. If `OP_WRITE` is registered unconditionally on every loop iteration, `select` may return immediately in a tight loop and spike CPU. Therefore:

1. Only show interest in `OP_WRITE` when there is an actual pending send/retry buffer.
2. Handle `send` and its returned byte count accurately.
3. Remove `OP_WRITE` from the interest set when no sends remain pending.
4. Do not assume the OS provides reliable congestion/backpressure for UDP like TCP.

For a lesson on receiving UDP, `OP_READ` is the most important event.

### 6.3. A Selector monitors multiple channels, not individual datagrams

One selector can register many `DatagramChannel`s, each bound to a different port/interface. **One key corresponds to one channel**, not one datagram. When a channel is readable, the application can receive **multiple queued datagrams** in one turn:

~~~java
for (int n = 0; n < 32; n++) {
    buffer.clear();
    SocketAddress source = dc.receive(buffer);
    if (source == null) {
        break;
    }
    buffer.flip();
    // Process this datagram.
}
~~~

The number `32` is an **illustrative batch cap**, preventing the event loop from letting one high-traffic socket starve other sockets of CPU. Datagram processing should be complete, typically offloading heavy work to a separate worker/queue.

## 7. Complete Java example: blocking, non-blocking, and Selector in one program

The following program uses **IPv4 localhost `127.0.0.1`** so no external server is needed. It demonstrates:

- `DatagramSocket.receive` with `SO_TIMEOUT=120ms`.
- `DatagramChannel` defaulting to **blocking=true**.
- Sending a datagram first and receiving via a blocking channel.
- Switching the channel to **non-blocking** and verifying `receive` returns `null` when the queue is empty.
- Registering `OP_READ` with a `Selector`, sending a second datagram, and reading after readiness.
- Managing `ByteBuffer.clear/flip` and closing resources with try-with-resources.

### 7.1. File `UdpBlockingNonBlockingDemo.java`

~~~java
import java.net.DatagramPacket;
import java.net.DatagramSocket;
import java.net.InetAddress;
import java.net.InetSocketAddress;
import java.net.SocketAddress;
import java.net.SocketTimeoutException;
import java.net.StandardProtocolFamily;
import java.nio.ByteBuffer;
import java.nio.channels.DatagramChannel;
import java.nio.channels.SelectionKey;
import java.nio.channels.Selector;
import java.nio.charset.StandardCharsets;

public class UdpBlockingNonBlockingDemo {
    private static String text(ByteBuffer data) {
        data.flip();
        return StandardCharsets.UTF_8.decode(data).toString();
    }

    public static void main(String[] args) throws Exception {
        InetAddress loopback = InetAddress.getByName("127.0.0.1");

        try (DatagramSocket socket =
                     new DatagramSocket(new InetSocketAddress(loopback, 0))) {
            socket.setSoTimeout(120);
            System.out.println("socketTimeoutMs=" + socket.getSoTimeout());
            try {
                byte[] bytes = new byte[64];
                socket.receive(new DatagramPacket(bytes, bytes.length));
                System.out.println("socketTimeout=false");
            } catch (SocketTimeoutException expected) {
                System.out.println("socketTimeout=true");
            }
        }

        try (DatagramChannel receiver =
                     DatagramChannel.open(StandardProtocolFamily.INET);
             DatagramChannel sender =
                     DatagramChannel.open(StandardProtocolFamily.INET)) {
            receiver.bind(new InetSocketAddress(loopback, 0));
            sender.bind(new InetSocketAddress(loopback, 0));
            SocketAddress address = receiver.getLocalAddress();

            System.out.println("defaultBlocking=" + receiver.isBlocking());
            sender.send(
                    ByteBuffer.wrap("blocking".getBytes(StandardCharsets.UTF_8)),
                    address);

            ByteBuffer buffer = ByteBuffer.allocate(128);
            SocketAddress from = receiver.receive(buffer);
            System.out.println("blockingSourcePresent=" + (from != null));
            System.out.println("blockingReceived=" + text(buffer));

            receiver.configureBlocking(false);
            System.out.println("nonBlocking=" + !receiver.isBlocking());

            buffer.clear();
            System.out.println("noPacketReturnsNull=" +
                    (receiver.receive(buffer) == null));

            try (Selector selector = Selector.open()) {
                receiver.register(selector, SelectionKey.OP_READ);

                sender.send(
                        ByteBuffer.wrap("event".getBytes(StandardCharsets.UTF_8)),
                        address);
                int selected = selector.select(2000);
                System.out.println("selectorReady=" + (selected > 0));

                boolean read = false;
                for (SelectionKey key : selector.selectedKeys()) {
                    if (key.isValid() && key.isReadable()) {
                        buffer.clear();
                        SocketAddress source =
                                ((DatagramChannel) key.channel())
                                        .receive(buffer);
                        if (source != null) {
                            System.out.println(
                                    "selectorReceived=" + text(buffer));
                            read = true;
                        }
                    }
                }
                selector.selectedKeys().clear();
                System.out.println("readViaSelector=" + read);
            }
        }
    }
}
~~~

### 7.2. Compile and run

Save with the exact filename and run in a terminal, with no libraries outside the JDK:

~~~bash
javac --release 15 -encoding UTF-8 UdpBlockingNonBlockingDemo.java
java UdpBlockingNonBlockingDemo
~~~

The `--release 15` option compiles with Java 15 API/syntax compatibility when using a newer JDK. This program **has been compiled and run on JDK 24**.

**Output observed in the test run on JDK 24/localhost:**

~~~text
socketTimeoutMs=120
socketTimeout=true
defaultBlocking=true
blockingSourcePresent=true
blockingReceived=blocking
nonBlocking=true
noPacketReturnsNull=true
selectorReady=true
selectorReceived=event
readViaSelector=true
~~~

**Note on UDP and the scheduler:** this is a tested result in a loopback environment, **not a guarantee that networking and timing will always produce identical output**. `Selector.select(2000)` may return `0` if there is no readiness within 2 seconds. UDP can drop datagrams even in abnormal environments. In production applications, handle timeouts and do not assume packets will definitely arrive.

Line-by-line explanation:

1. `socketTimeoutMs=120`: the blocking socket is configured with a maximum receive wait of 120 ms.
2. `socketTimeout=true`: nobody sends UDP to that socket's port, so `receive` waits and throws `SocketTimeoutException`.
3. `defaultBlocking=true`: a newly opened `DatagramChannel` is **not** non-blocking yet.
4. `blockingSourcePresent=true` and `blockingReceived=blocking`: the channel received an internally sent datagram.
5. `nonBlocking=true`: after `configureBlocking(false)`, the channel is no longer in blocking mode.
6. `noPacketReturnsNull=true`: when no next datagram is present, `receive` returns `null` immediately.
7. `selectorReady=true`: `OP_READ` is reported ready to receive after the sender sends the `event` datagram.
8. `selectorReceived=event`: the event loop receives the datagram using non-blocking `receive`.
9. `readViaSelector=true`: confirms that the datagram was read during the selected-keys processing loop.

The program **sends before calling `receive`** in the blocking case to avoid making the lesson depend on timing when another thread arrives. The goal is to test **API modes and results**, not to prove a thread blocks for an exact number of milliseconds.

## 8. States and return values that should not be confused

| API / situation | When data/readiness exists | When no data yet | Thing to remember |
| --- | --- | --- | --- |
| `DatagramSocket.receive(DatagramPacket)` | Fills packet info and returns `void`. | Waits; may throw `SocketTimeoutException` if `SO_TIMEOUT>0`. | Timeout is still blocking I/O. |
| **Blocking** `DatagramChannel.receive(ByteBuffer)` | Returns source `SocketAddress`. | Waits for datagram or error. | `DatagramChannel` defaults to this mode. |
| **Non-blocking** `DatagramChannel.receive(ByteBuffer)` | Returns source `SocketAddress`. | Returns **`null` immediately**. | `null` is not EOF. |
| Non-blocking `DatagramChannel.send(ByteBuffer, target)` | Returns bytes sent. | May return **`0`** if unable to send right away. | Do not spin-retry without limits; UDP does not guarantee delivery. |
| `Selector.select(timeout)` | Returns count of selected keys on readiness. | May return **0** when deadline expires. | Selector can block the thread even though channels are non-blocking. |
| `Selector.selectNow()` | Returns check result immediately. | Returns 0 if none ready. | Tight unthrottled polling easily causes a busy loop. |

### 8.1. `receive==null` is not socket closure or EOF

For a non-blocking `DatagramChannel`, `null` means "no datagram to receive right now". It does **not** mean:

- The remote closed a TCP connection (UDP has no TCP-style EOF).
- The source service is permanently offline.
- The previous packet was definitely lost.
- The socket can be permanently ignored.

A datagram can arrive **right after `receive` returns `null`**, which is why you need `Selector` or an appropriate polling mechanism.

### 8.2. Successful `send` does not prove the peer received it

`DatagramChannel.send` returns the number of bytes sent from the buffer / accepted locally by the system, **not a remote acknowledgment**. A datagram can be dropped by a firewall, buffers, the network, or the receiving application.

If reliable delivery is needed, there must be an application-layer protocol for sequence numbers, acknowledgments, retransmission, duplicate detection, and timeouts, or a transport that provides the required properties.

## 9. When to use blocking, when to use non-blocking?

| Criterion | Blocking `DatagramSocket` or `DatagramChannel` | Non-blocking `DatagramChannel` + `Selector` |
| --- | --- | --- |
| Simplicity, readability | **Very suitable**, sequential datagram-receiving code. | Requires event loop, interest set, and state management. |
| Few sockets, moderate volume | Often good enough. | May be unnecessary complexity. |
| Many independent sockets | May require many receiving threads. | **One selector can multiplex many channels.** |
| Waiting when no packets arrive | Thread calling `receive` waits. | Event loop waits centrally in `select`; `receive` does not wait. |
| CPU when idle | Usually good: thread sleeps waiting. | Good with `select`; bad if busy-spinning `receive==null`. |
| Slow task processing | Can hand off to a worker pool; avoid stalling the receiver. | **Even more critical** to avoid running long tasks on the event-loop thread. |
| Debugging and control flow | Easy to follow step-by-step request/response. | Must inspect key state, buffers, registration, concurrency. |
| Overall performance | Depends on load, JVM, OS, threading model. | Not automatically faster; incurs selector and event-loop overhead. |

A practical guideline:

- **One UDP client sending a request and waiting for a response:** `DatagramSocket` with `setSoTimeout` may suffice.
- **One UDP server dedicated to receiving packets on one port:** one blocking receiver thread + queue can also fit well.
- **Gateway with many UDP ports/streams or needing to multiplex many sockets:** non-blocking `DatagramChannel` + `Selector` often saves threads.
- **Processing each packet requires slow database/HTTP calls:** regardless of API, separate I/O from business work, with queues/backpressure and concurrency limits.

Do not guess performance from the API name. Measure throughput, p95/p99 latency, CPU, memory, packet drops, context switches, and thread count under realistic workloads.

## 10. Buffer size, datagram truncation, and source address

### 10.1. One datagram is not split across multiple receive calls

Suppose a client sends a datagram with a 2,000-byte payload, while the server allocates:

~~~java
ByteBuffer buffer = ByteBuffer.allocate(128);
~~~

If the datagram is received, the portion exceeding capacity may be **discarded**, and the next `receive` does not continue reading the remaining 1,872 bytes. UDP preserves datagram boundaries rather than operating like a TCP stream.

Therefore:

- Define the **maximum UDP payload** allowed by your protocol.
- Allocate buffers large enough for valid datagrams; check length and version.
- Cap sizes to guard against DoS.
- Avoid sending oversized datagrams that cause **IP fragmentation**, increasing packet-loss risk.
- If large payloads are needed, design bounded, duplicate-resistant fragmentation/reassembly, or use another transport.

`DatagramPacket` also has offset and length. When reusing the same `DatagramPacket` across multiple `receive` calls, you must **reset length to capacity for the next receive** as needed, because length after receive reflects the received data.

### 10.2. Returned `SocketAddress` identifies the source

`DatagramChannel.receive` returns the source `SocketAddress` of the received datagram:

~~~java
SocketAddress source = channel.receive(buffer);
if (source != null) {
    // source is the source address/port of the datagram.
}
~~~

**UDP source is not identity authentication.** Source address and port can be spoofed depending on topology; if a request has sensitive effects, use authentication/signatures/MAC or an appropriate security protocol.

Do not send replies containing sensitive data to an untrusted source address. Protect the system from UDP reflection/amplification with rate limits, response-size limits, and authentication checks when needed.

### 10.3. `connect` does not create reliability

`DatagramChannel.connect(remote)` only binds the channel to a peer and allows using `read`/`write` against that default peer; it **does not guarantee** the peer exists, does not verify the recipient, and does not create a TCP connection.

When non-blocking, `read/write` on a connected channel also follow non-blocking mode. Yet it is still UDP: packets can be lost, reordered, or duplicated; retry and authentication handling remain necessary.

### 10.4. IPv4 and IPv6

The example uses `StandardProtocolFamily.INET` and `127.0.0.1` to be explicit about IPv4. If the system uses IPv6, configure the corresponding address/protocol family, such as `INET6`, per environment requirements.

Do not assume `localhost` always resolves to IPv4; some machines use IPv6 loopback `::1` first. When testing across environments, pick consistent family/addresses and do not hard-code production network interfaces into examples.

## 11. A proper event loop should not do heavy work inside the read loop

Non-blocking I/O lets one thread manage many channels, but if processing one datagram takes a long time directly inside the event loop, other sockets will not be served in time.

Reference model:

~~~text
Selector thread
    |
    +-- select(timeout)
    |
    +-- selected OP_READ
    |
    +-- receive ByteBuffer, copy necessary bytes
    |
    +-- fast size/header validation
    |
    +-- bounded queue -> worker pool / business handlers
    |
    +-- continue reading other sockets
~~~

Workers can parse payloads, query databases, or run complex computations; the event loop continues I/O. **You must copy the payload before reusing `ByteBuffer`** if workers process asynchronously; otherwise, a worker could accidentally read bytes from the next datagram.

Important technical points:

- Bound queue sizes, concurrent tasks, and full-queue policies. UDP does not provide default end-to-end backpressure.
- Avoid sharing a mutable `ByteBuffer` across multiple threads without synchronization or ownership transfer.
- Use `SelectionKey.attach(...)` to hold per-channel state when needed, without retaining resources forever.
- When changing interest ops or registering channels from another thread, use `Selector.wakeup()` appropriately so the event loop sees changes promptly.
- Handle key cancellation, socket closure, exceptions, and shutdown; do not create an infinite loop swallowing errors.
- If one channel is always readable due to heavy datagram traffic, cap packets processed per pass so other sockets do not starve.

**One selector can monitor many sockets, but does not automatically make concurrent processing of one DatagramChannel's datagrams thread-safe.** Concurrent reads by multiple threads on the same channel require proper ownership and buffer design.

## 12. Timeouts, errors, and closing resources

### 12.1. Timeouts in blocking and non-blocking modes

With `DatagramSocket`:

~~~java
socket.setSoTimeout(3000);
socket.receive(packet); // May wait up to 3 seconds.
~~~

If the timeout expires, `SocketTimeoutException` may be thrown so the caller can retry, report a deadline, or stop the operation. This is a **receive deadline**, not confirmation that UDP definitely lost a packet.

With non-blocking `DatagramChannel` + `Selector`:

~~~java
int count = selector.select(3000);
if (count == 0) {
    // No ready keys within the wait window.
}
~~~

**Do not treat the selector timeout as the timeout of each individual business request.** One selector monitors many channels; another key becoming ready does not mean the request you care about received a response. Each pending request's deadline must be managed separately by the application.

### 12.2. Closing sockets/channels

`DatagramSocket` and `DatagramChannel` implement `AutoCloseable` or `Closeable`, so use try-with-resources. Closing a socket/channel can cause pending waits to terminate via appropriate API exceptions/behavior; do not rely on that instead of a business cancellation protocol.

The example above uses:

~~~java
try (DatagramChannel receiver = DatagramChannel.open();
     DatagramChannel sender = DatagramChannel.open()) {
    // Operations
}
~~~

When a selector has multiple registrations, close resources in a sensible order, cancel keys as needed, and ensure the event loop stops. Do not leave threads alive indefinitely after service shutdown.

## 13. Common misconceptions

| Misconception | Issue | Correct understanding |
| --- | --- | --- |
| "UDP is non-blocking." | UDP is a transport; it does not decide thread behavior. | Mode depends on `DatagramSocket` or `DatagramChannel`. |
| "Having `DatagramChannel` means non-blocking." | Channel defaults to **blocking=true**. | Call `configureBlocking(false)` when needed. |
| "`setSoTimeout` switches DatagramSocket to non-blocking." | It still waits until data/timeout. | Timeout only bounds blocking receive duration. |
| "`receive==null` means peer closed." | UDP has no TCP EOF; non-blocking may simply have no datagram yet. | Keep monitoring readiness and process packets later. |
| "`Selector.select` never blocks." | `select(timeout)` can wait. | Channel operations are non-blocking; selector is where readiness is awaited. |
| "Polling `receive` in `while(true)` is fastest." | Busy spin burns CPU when no packets arrive. | Use `Selector` or a bounded polling schedule. |
| "Selector can register a blocking channel." | `register` may throw `IllegalBlockingModeException`. | Switch to non-blocking first. |
| "One selected key equals one packet." | Key is tied to a channel. | Multiple datagrams may be waiting on one channel. |
| "Forgetting `flip` still decodes properly." | Buffer position/limit are not in read state. | `clear` before receive, `flip` before processing. |
| "With a small buffer, the next receive reads the rest." | UDP datagrams have boundaries; excess may be discarded. | Allocate buffers sized for the protocol. |
| "`send` returning bytes means remote definitely received it." | UDP has no acknowledgment. | Implement app-level ack/retry when needed. |
| "UDP connect is a TCP handshake." | UDP connect only sets default peer/filter. | Does not guarantee delivery or authenticate the peer. |
| "Registering `OP_WRITE` all the time is better." | Can always be writable, causing a busy loop. | Monitor writability only when actually needed. |
| "NIO is always faster than DatagramSocket." | Performance depends on load and design. | Measure real workloads; choose appropriate complexity. |
| "`DatagramSocket` was deprecated in Java 15." | The API remains valid and got underlying implementation improvements in JDK 15. | Choose the API by need, not outdated assumptions. |

## 14. Mini exercises

**Exercise 1.** A program calls `DatagramChannel.open()` and immediately calls `receive(buffer)` when no datagram is present. What can happen?

**Answer:** The channel is blocking by default; the thread can **wait** until it receives a datagram, the channel closes, or an error occurs. It does not return `null` by default.

**Exercise 2.** After `configureBlocking(false)`, `receive(buffer)` returns `null`. Has the UDP server lost connection?

**Answer:** No. No datagram was available at that moment; UDP has no "peer EOF" like TCP. It can still receive after readiness arrives.

**Exercise 3.** What is the difference between `setSoTimeout(1000)` and `configureBlocking(false)`?

**Answer:** Timeout makes a blocking receive **wait up to roughly 1 second**; non-blocking receive **does not wait** if no data is available, usually returning `null`.

**Exercise 4.** Why can `selector.select(1000)` wait even though channels are non-blocking?

**Answer:** Selector is a mechanism to wait for **readiness**, whereas non-blocking mode applies to channel I/O operations. Centralized waiting avoids burning CPU.

**Exercise 5.** A 2,000-byte UDP datagram arrives at `ByteBuffer.allocate(128)`. Can you call `receive` again to read the remaining 1,872 bytes?

**Answer:** No. Datagram boundaries are handled in a single receive; what does not fit in the buffer may be discarded. Use a large enough buffer or change the protocol.

**Exercise 6.** Should a program monitoring 40 UDP sockets create 40 blocking threads or one selector?

**Answer:** There is no fixed answer. One selector is often advantageous when multiplexing many channels with few threads, though blocking receiver threads can still fit depending on workload. Measure performance, operations, and complexity.

**Exercise 7.** An event-loop thread receives a packet and immediately runs a 200 ms database query inline. What is the impact?

**Answer:** During those 200 ms, the event loop cannot serve other channels. Offload slow work to a worker pool with a bounded queue and copy the payload before reusing the buffer.

## 15. Key takeaways

- **UDP is a datagram transport; blocking/non-blocking is a mode of the I/O API.**
- **`DatagramSocket.receive` blocks the thread while waiting for a datagram.** `setSoTimeout` only sets a wait limit; it does not switch to non-blocking.
- **`DatagramChannel` is blocking by default.** Call `configureBlocking(false)` so `receive` returns `null` when no packet is available.
- **`Selector` lets you multiplex many non-blocking channels.** `select` may wait for readiness without contradicting non-blocking receive.
- **Use `ByteBuffer.clear` and `flip` properly;** a datagram is not read as a stream across multiple receives.
- **Do not busy-spin `receive==null`, do not always register `OP_WRITE`, and do not do heavy work on the event-loop thread.**
- **No API turns UDP into TCP:** delivery, ordering, duplicates, auth, and retries are separate concerns.
- **`DatagramSocket` remains current in Java 15+**; choose blocking or non-blocking based on needs, measurement, and application complexity.

### Applicable official documentation and standards

- [Oracle Java 15 – DatagramSocket](https://docs.oracle.com/en/java/javase/15/docs/api/java.base/java/net/DatagramSocket.html): `receive`, `setSoTimeout`, and UDP socket behavior.
- [Oracle Java 15 – DatagramPacket](https://docs.oracle.com/en/java/javase/15/docs/api/java.base/java/net/DatagramPacket.html): packet boundaries, length, and source/destination addresses.
- [Oracle Java 15 – DatagramChannel](https://docs.oracle.com/en/java/javase/15/docs/api/java.base/java/nio/channels/DatagramChannel.html): blocking/non-blocking, `receive`/`send`, `bind`, and `connect`.
- [Oracle Java 25 – DatagramChannel](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/channels/DatagramChannel.html): modern NIO API and channel semantics.
- [Oracle Java 25 – Selector](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/channels/Selector.html): `select`, `selectNow`, and the selected-key set.
- [Oracle Java 25 – SelectionKey](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/channels/SelectionKey.html): `OP_READ`/`OP_WRITE` and interest/ready ops state.
- [Oracle Java 25 – ByteBuffer](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/ByteBuffer.html): buffer position/limit, `clear`, `flip`.
- [OpenJDK JEP 373 – Reimplement the Legacy DatagramSocket API](https://openjdk.org/jeps/373): implementation improvement for DatagramSocket in Java 15, not a statement that the API is unusable.
- [RFC 768 – User Datagram Protocol](https://www.rfc-editor.org/rfc/rfc768): UDP datagram model.