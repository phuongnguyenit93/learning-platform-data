# Blocking receive and coordinating UDP processing threads in Java 15+

## 1. Lesson Objectives

In an application using **UDP**, a thread can wait for datagrams from the network using `DatagramSocket.receive(DatagramPacket)`. This call is normally **blocking**: it completes only when a datagram is received, when the configured wait timeout expires, when the socket closes, or when an I/O error occurs. While waiting, the receiving thread should not perform continuous checking (*busy polling*) or carry heavy business-processing responsibilities.

This lesson belongs to the **UDP Controls** group of the **Java 15** module. JEP 373 in Java 15 **reimplemented the internals** of the `DatagramSocket` and `MulticastSocket` APIs with a more maintainable mechanism; it is **not** that Java 15 newly introduced `DatagramSocket.receive`, `setSoTimeout`, or `close`. These APIs remain supported on current JDKs.

We will build a **one receiver thread + bounded queue + two worker threads** model, test it on loopback using Java 17+, and clearly distinguish:

1. When `receive()` blocks and how to apply `SO_TIMEOUT`.
2. How to hand off a newly received datagram to a worker **without improperly sharing a mutable buffer**.
3. How `close()` wakes a thread blocked in `receive()` and how to coordinate stopping the workers.
4. Behavior related to errors, truncated packets, a full queue, and the unreliability of UDP.
5. When `DatagramChannel` + `Selector` is needed instead of a single blocking thread per socket.

**Important limitation:** UDP does not guarantee packet delivery, does not guarantee ordering, and packet loss or duplication can occur. The local loopback program in Section 7 tests **one deterministic test scenario**; it does not prove that every network will receive all three packets.

## 2. What does blocking receive actually do?

With an open and bound `DatagramSocket`:

~~~java
byte[] buffer = new byte[2048];
DatagramPacket packet = new DatagramPacket(buffer, buffer.length);
socket.receive(packet);
~~~

This is an **illustrative snippet**, where `socket` is already a valid `DatagramSocket`. `receive(packet)`:

- Normally **waits** until a UDP datagram is received on that socket.
- Writes data into `packet.getData()` starting at `getOffset()`; `getLength()` indicates the **actual number of bytes received**; `getSocketAddress()` provides the source address.
- Processes **one datagram per call**, not a continuous byte stream like TCP. A received datagram may have been **truncated beyond the buffer** with the excess discarded; there is no way to "continue reading the remaining half" with a new `receive()` call.
- Does not automatically decode UTF-8, does not authenticate the sender, and does not provide acknowledgment or packet-loss recovery mechanisms.

`DatagramPacket` **is a stateful object**. Upon receiving, its length field is updated; if reusing a `DatagramPacket` after receiving a short packet, you must reset the buffer length for the next call with `packet.setLength(buffer.length)` (or create a new packet). Otherwise, the next receive may be incorrectly capped by the old length.

Example of decoding only the **received bytes**, rather than decoding the entire buffer capacity:

~~~java
String text = new String(
        packet.getData(),
        packet.getOffset(),
        packet.getLength(),
        StandardCharsets.UTF_8);
~~~

If `buffer` has 2048 elements and the datagram is only 4 bytes long, processing all 2048 bytes mixes in leftover data or zero bytes. `getLength()` is the length of the received data **in the packet**, not the buffer capacity and not the number of text characters.

## 3. Three ways to exit a blocking receive call

### 3.1. A datagram arrives

The normal case: `receive(packet)` returns and the thread continues. The packet has a source address/port; if using an *unconnected* socket, the receiver can receive from multiple different peers. `DatagramSocket.connect(remote)` on UDP only associates a default peer address and filters packets by the matching remote address; **it does not create a reliable connection like TCP**.

### 3.2. SO_TIMEOUT expires

~~~java
socket.setSoTimeout(500); // 500 milliseconds; configure before receive()
try {
    socket.receive(packet);
    // A datagram has arrived.
} catch (SocketTimeoutException timeout) {
    // No datagram received within the wait window; the socket is still usable.
}
~~~

This is an illustrative snippet. According to the Javadoc, `setSoTimeout(int)` specifies the wait timeout for `receive` in **milliseconds**:

- Value **greater than 0**: `receive` may throw `SocketTimeoutException` when the timeout expires; **the socket does not close automatically** and `receive` can be called again.
- Value **0**: timeout is disabled, meaning `receive` can wait **indefinitely**.
- **Negative** value: invalid, throws `IllegalArgumentException`.
- The timeout must be set **before starting** the blocking receive operation to which you want it applied.

A timeout **does not prove the peer is offline** and does not mean a datagram will arrive right after the wait window. It only bounds one specific wait. Do not use a loop with a few-millisecond timeout to simulate non-blocking I/O if the application actually needs `DatagramChannel` + `Selector`.

### 3.3. Socket closes while the thread is receiving

~~~java
socket.close();
~~~

When a thread is blocked in `DatagramSocket.receive(packet)` and another thread calls `close()`, according to the API the receiving thread is woken up and **throws `SocketException`**. This is a **reliable mechanism for stopping a receiver on ordinary `DatagramSocket`s**; in the catch block, you must distinguish an **intentional stop** from an **unexpected network error**.

Example loop:

~~~java
try {
    while (running.get()) {
        DatagramPacket incoming = new DatagramPacket(new byte[2048], 2048);
        socket.receive(incoming);
        process(incoming); // illustrative only; see queue design in Section 5.
    }
} catch (SocketException ex) {
    if (!running.get() && socket.isClosed()) {
        // Socket closed according to shutdown plan.
    } else {
        // Unexpected socket error: report/monitor.
    }
}
~~~

This code is only an **illustrative snippet**: `running`, `socket`, and `process` are defined in the surrounding program. Do not catch every `SocketException` and silently treat it as a normal shutdown.

**Do not rely generically on `Thread.interrupt()` to wake arbitrary platform threads performing `receive` on an ordinary `DatagramSocket`.** Interruption rules depend on the socket/channel type and runtime context. A `DatagramSocket` backed by a `DatagramChannel` has interrupt behavior through the channel (which may throw `ClosedByInterruptException`); on modern JDKs, virtual threads also have their own rules. If you need to stop a `DatagramSocket` cleanly and testably, use **`close`** coordinated with a stop state.

## 4. Why not run heavy business logic directly in the receiver?

Suppose `receive` just received a datagram, and the receiver immediately:

- parses large JSON;
- calls a database or external API;
- writes a file or runs a long CPU task;
- waits on a contended synchronization lock.

During that time, the receiver **does not call `receive` again**. Datagrams can accumulate in the operating system's receive buffer; when the buffer fills up, new packets may be **dropped**. UDP has no transport-layer retransmission guarantee to recover those packets.

The basic model should be:

~~~text
                    UDP datagrams on the network
                               |
                               v
                 DatagramSocket.receive() 
                       1 receiver thread
                               |
                  copy exact bytes & metadata
                               |
                               v
                    Bounded BlockingQueue
                      /             \
                     v               v
                  Worker A        Worker B
                     |               |
                 decode/validate/process
                               |
                   error monitoring + metrics

Shutdown: running=false -> socket.close()
         -> receiver exits receive() -> workers finish/stop
~~~

**Having a single receiver read the socket** avoids unnecessarily splitting packet-receiving responsibility across multiple threads. Multiple workers can process in parallel, but then **task completion order may differ from datagram arrival order**. If each peer requires preserving order or sequential state, you must route by peer, sequence number, or apply an appropriate synchronization/partitioning mechanism.

### Queue architecture must be bounded

`ArrayBlockingQueue` is a `BlockingQueue` with a fixed maximum capacity, helping cap pending data at the application layer. Use:

~~~java
BlockingQueue<Received> jobs = new ArrayBlockingQueue<>(256);
~~~

With `queue.put(job)`, if the queue is full then **the receiver will block on `put`**, stop reading new UDP packets, and packets may be dropped at the OS layer. You need an **explicit** policy for high load:

- `offer(job)` to reject/count overflow packets instead of waiting indefinitely;
- `offer(job, timeout, unit)` to wait with a bound;
- increase workers or make processing lighter, while still bounding queues/resources;
- partition by business key when ordering must be preserved.

Do not default to an unbounded queue to avoid drops: the backlog can grow until memory runs out. Also do not describe `ArrayBlockingQueue` as a mechanism that makes UDP reliable — the queue only regulates work **after a packet has already been received by the JVM**.

## 5. Buffer ownership and thread coordination

### Copy data before handing off to a worker

`DatagramPacket.getData()` returns a **reference to the underlying byte array**, without copying it automatically. If the receiver reuses that array in the next `receive`, a worker might read overwritten data. Safe design:

~~~java
DatagramPacket packet = new DatagramPacket(new byte[2048], 2048);
socket.receive(packet);

byte[] ownedBytes = Arrays.copyOfRange(
        packet.getData(),
        packet.getOffset(),
        packet.getOffset() + packet.getLength());

SocketAddress from = packet.getSocketAddress();
queue.put(new Received(ownedBytes, from));
~~~

This is an illustrative snippet; `queue` and `Received` are defined in Section 7. The worker receives **its own byte array** along with **source metadata**. Only the worker is allowed to mutate the data it owns; if data is shared, separate synchronization rules are required.

You can use `record Received(byte[] bytes, SocketAddress source)` to bundle data/source, but remember that a `record` **does not automatically copy array contents** and the inner `byte[]` remains mutable. Safety in the example comes from the receiver **copying the bytes** before putting them into the queue and never modifying that array afterward.

### Coordinating shutdown of receiver and workers

An easy-to-follow shutdown sequence:

1. Set the state `running=false` (e.g., a shared `AtomicBoolean`).
2. Call `socket.close()` to unblock the thread waiting in `receive`.
3. `receiver.join(...)` to confirm the receiving thread has terminated.
4. Let workers finish processing tasks already in the queue (or apply an explicit queue-discard policy).
5. `ExecutorService.shutdown()` and `awaitTermination(...)`; if it times out, the application decides whether to call `shutdownNow()` and record dropped work.

**An easily overlooked point:** `socket.close()` **only directly unblocks a pending receive**, and does not automatically wake the receiver if it is blocked on `queue.put(job)` because the queue is full. Under heavy load, shutdown must also account for this state, such as using `offer` with a timeout, interrupting the queue operation, or an appropriate stop signal. The example in Section 7 only sends three datagrams into an eight-slot queue, so it does not hit a full queue.

`ExecutorService.shutdown()` does not cancel running tasks; it stops accepting new tasks. `shutdownNow()` requests cancellation via interrupt, but tasks must cooperate to stop. Do not treat calling shutdown as proof that workers have left their tasks; use `awaitTermination` or track `Future`s.

## 6. Coordination options: blocking socket or NIO?

| Option | Receive mechanism | When to use |
| --- | --- | --- |
| `DatagramSocket.receive` + one thread | Blocking; `setSoTimeout` or `close` to control waiting/stopping | Applications with few UDP sockets, simple flow, easy to read and test. |
| `DatagramSocket.receive` + queue + worker pool | Dedicated I/O receive thread, separate worker processing; bounded queue | When per-datagram processing is costly and must not delay the next receive. |
| Blocking `DatagramChannel` | `receive(ByteBuffer)` waits for datagrams, uses ByteBuffer | When wanting the NIO API or combining with other channel operations. |
| `DatagramChannel.configureBlocking(false)` + `Selector` | Channel in non-blocking mode, waits for `OP_READ` events | When managing many sockets/channels and needing an event loop. |

With a non-blocking `DatagramChannel`, `receive(ByteBuffer)` may **return `null`** if no datagram is available yet. In blocking mode, it waits for a datagram. Interrupting a thread reading a channel may **close the channel** and cause `ClosedByInterruptException`; closing the channel from another thread while reading may cause `AsynchronousCloseException`. These are **channel** exceptions, not a guarantee that `Thread.interrupt()` on every UDP socket has the same effect.

A `DatagramSocket` obtained from `DatagramChannel.socket()` is also tied to the channel's mode: if the channel is in non-blocking mode and you call `DatagramSocket.receive`, you may encounter `IllegalBlockingModeException`. Do not mix a `Socket.receive` loop with casually calling `configureBlocking(false)` on the associated channel.

**Java 15 / JEP 373:** replacing the internal implementation classes of `DatagramSocket` and `MulticastSocket` does not force existing applications to rewrite everything to `DatagramChannel`. API behavior remains compatible; choosing blocking or NIO is a **current architectural decision**, not a mandatory migration caused by JEP 373.

## 7. Complete program: receiver + queue + two workers, with shutdown

Save the file **`UdpReceiveCoordinationDemo.java`** as UTF-8. The example uses only **loopback on the current machine**, OS-assigned UDP ports (`0` on bind), one receiving thread, and two workers. Test payloads include `"ping"`, `"Tiếng Việt"`, and `"end"`; the program **does not print dynamic ports or thread names** so stdout remains deterministic.

~~~java
import java.net.DatagramPacket;
import java.net.DatagramSocket;
import java.net.InetAddress;
import java.net.InetSocketAddress;
import java.net.SocketAddress;
import java.net.SocketException;
import java.net.SocketTimeoutException;
import java.nio.charset.StandardCharsets;
import java.io.IOException;
import java.util.Arrays;
import java.util.Set;
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.BlockingQueue;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.concurrent.atomic.AtomicReference;

public class UdpReceiveCoordinationDemo {
    private record Received(byte[] bytes, SocketAddress source) {}
    private static int passed;

    private static void check(String label, boolean condition) {
        if (!condition) throw new AssertionError(label);
        passed++;
        System.out.println(label + "=PASS");
    }

    public static void main(String[] args) throws Exception {
        InetAddress loopback = InetAddress.getLoopbackAddress();

        try (DatagramSocket idle =
                new DatagramSocket(new InetSocketAddress(loopback, 0))) {
            idle.setSoTimeout(150);
            boolean timeout = false;
            try {
                idle.receive(new DatagramPacket(new byte[32], 32));
            } catch (SocketTimeoutException expected) {
                timeout = true;
            }
            check("timeoutKeepsSocketOpen", timeout && !idle.isClosed());
        }

        BlockingQueue<Received> queue = new ArrayBlockingQueue<>(8);
        Set<String> messages = ConcurrentHashMap.newKeySet();
        AtomicReference<Throwable> error = new AtomicReference<>();
        AtomicInteger receivedCount = new AtomicInteger();
        AtomicBoolean running = new AtomicBoolean(true);
        AtomicBoolean closeUnblocked = new AtomicBoolean();
        AtomicBoolean allLoopback = new AtomicBoolean(true);
        CountDownLatch receiverReady = new CountDownLatch(1);
        CountDownLatch firstReceived = new CountDownLatch(1);
        CountDownLatch processed = new CountDownLatch(3);
        ExecutorService workers = Executors.newFixedThreadPool(2);

        for (int i = 0; i < 2; i++) {
            workers.submit(() -> {
                try {
                    while (running.get() || !queue.isEmpty()) {
                        Received job = queue.poll(100, TimeUnit.MILLISECONDS);
                        if (job == null) continue;
                        if (!(job.source() instanceof InetSocketAddress address)
                                || !address.getAddress().isLoopbackAddress()) {
                            allLoopback.set(false);
                        }
                        messages.add(new String(job.bytes(), StandardCharsets.UTF_8));
                        processed.countDown();
                    }
                } catch (InterruptedException interrupted) {
                    Thread.currentThread().interrupt();
                    error.compareAndSet(null, interrupted);
                }
            });
        }

        DatagramSocket server =
                new DatagramSocket(new InetSocketAddress(loopback, 0));
        Thread receiver = new Thread(() -> {
            receiverReady.countDown();
            while (true) {
                DatagramPacket packet = new DatagramPacket(new byte[256], 256);
                try {
                    server.receive(packet);
                    firstReceived.countDown();
                    byte[] owned = Arrays.copyOfRange(packet.getData(),
                            packet.getOffset(), packet.getOffset() + packet.getLength());
                    queue.put(new Received(owned, packet.getSocketAddress()));
                    receivedCount.incrementAndGet();
                } catch (SocketException closedOrFailed) {
                    if (!running.get() && server.isClosed()) {
                        closeUnblocked.set(true);
                    } else {
                        error.compareAndSet(null, closedOrFailed);
                    }
                    break;
                } catch (IOException io) {
                    error.compareAndSet(null, io);
                    break;
                } catch (InterruptedException interrupted) {
                    Thread.currentThread().interrupt();
                    error.compareAndSet(null, interrupted);
                    break;
                }
            }
        }, "udp-receiver");

        try {
            receiver.start();
            check("blockedBeforeSend",
                    receiverReady.await(2, TimeUnit.SECONDS)
                            && !firstReceived.await(150, TimeUnit.MILLISECONDS));

            String[] sent = {"ping", "Tiếng Việt", "end"};
            try (DatagramSocket sender =
                    new DatagramSocket(new InetSocketAddress(loopback, 0))) {
                for (String item : sent) {
                    byte[] bytes = item.getBytes(StandardCharsets.UTF_8);
                    sender.send(new DatagramPacket(
                            bytes, bytes.length, loopback, server.getLocalPort()));
                }
            }
            check("processedAll", processed.await(5, TimeUnit.SECONDS));
            check("payloadsCopied", messages.equals(Set.of("ping", "Tiếng Việt", "end")));
            check("sourceLoopback", allLoopback.get());
            check("receivedExactlyThree", receivedCount.get() == 3);
        } finally {
            running.set(false);
            server.close();
            receiver.join(2000);
            workers.shutdown();
            if (!workers.awaitTermination(3, TimeUnit.SECONDS)) {
                workers.shutdownNow();
            }
        }
        check("closeUnblocksReceive", closeUnblocked.get() && !receiver.isAlive());
        check("workersStopped", workers.isTerminated() && error.get() == null);
        System.out.println("TOTAL_PASS=" + passed);
    }
}
~~~

Compile and run with **JDK 17+**:

~~~bash
javac --release 17 -encoding UTF-8 UdpReceiveCoordinationDemo.java
java UdpReceiveCoordinationDemo
~~~

**Standard stdout for the verified run on loopback** (compiled and run with `javac --release 17`):

~~~text
timeoutKeepsSocketOpen=PASS
blockedBeforeSend=PASS
processedAll=PASS
payloadsCopied=PASS
sourceLoopback=PASS
receivedExactlyThree=PASS
closeUnblocksReceive=PASS
workersStopped=PASS
TOTAL_PASS=8
~~~

### Explaining the results and test conditions

- **`timeoutKeepsSocketOpen`:** a separate UDP socket with a `150 ms` timeout receives no datagram and throws `SocketTimeoutException`, yet has not been closed.
- **`blockedBeforeSend`:** the receiver has started, and after waiting `150 ms` the first packet has still not arrived. The test uses latches to observe **that no packet is received before sending**, rather than checking CPU state or expecting a specific `Thread.State`.
- **`processedAll`:** three jobs were completed by workers within the test window. Because UDP does not guarantee receiving all packets in every environment, an abnormal network setup may cause this test case to fail; the test reports failure rather than claiming UDP is reliable.
- **`payloadsCopied`:** workers saw the exact three payloads, including Vietnamese characters after UTF-8 decoding; the receiver copied the exact byte range before handing off to workers.
- **`sourceLoopback`:** source metadata shows the datagrams were sent from the loopback address in the test.
- **`receivedExactlyThree`:** the receiver received exactly the three datagrams sent in this experiment.
- **`closeUnblocksReceive`:** on shutdown, main sets `running=false` then calls `server.close()`; the receiver thread exits `receive` via `SocketException` and terminates.
- **`workersStopped`:** the `ExecutorService` has terminated, and no unexpected errors were recorded via `AtomicReference`.

**Sample program limitations:** the queue only holds three jobs out of an eight-slot capacity, so the queue-full case is not tested. The test wait times (`150 ms` / `5 s`) are convenient values for a local environment, **not SLAs for real networks**. The program sets deadlines that may fail on an overloaded machine; this should be reported clearly rather than concluding that Java violated its API contract.

## 8. Buffers, long datagrams, and preserving metadata

### 8.1. Packets are truncated if the buffer is too small

~~~java
byte[] receiveBuffer = new byte[4];
DatagramPacket packet = new DatagramPacket(receiveBuffer, receiveBuffer.length);
socket.receive(packet);
// If the original datagram is longer than 4 bytes, the excess is truncated.
// You cannot continue receiving the remainder of the same datagram in the next receive.
~~~

This is an illustrative snippet; `socket` must be sent a corresponding datagram. Note that `getLength() == receiveBuffer.length` **is not enough to prove** the packet was truncated: the original packet could also have been exactly 4 bytes long. If the application requires verifying full size, it needs a **protocol format with explicit length/validation** or a buffer large enough for the agreed maximum size. Do not trust a peer-declared length without bounds checking.

### 8.2. Keeping source address with bytes

`DatagramPacket.getSocketAddress()` provides the source address/port for that receive. This metadata must be copied before reusing the packet and passed alongside the job to the worker. UDP source IP/port **does not authenticate identity**: an attacker or intermediate network can forge/spoof datagrams depending on the environment. Critical operations need application-layer authentication (token/MAC/signature/appropriate protocol) and rate/size limits.

### 8.3. Do not assume processing order

Two workers can pick up two jobs and finish in a different order. If the protocol requires ordering, define a **sequence number**, deduplication logic, and out-of-order handling; if reliable delivery is required, add ACK/retry while avoiding bad congestion control. Those features **do not appear automatically** just by moving `receive` to a separate thread.

## 9. Common errors

| Symptom | Possible cause | How to handle |
| --- | --- | --- |
| Receiver waits forever | Blocking `receive` and `SO_TIMEOUT=0`; no datagram yet | Set an intentional timeout or call `close` from the coordinating thread on shutdown. |
| `SocketTimeoutException` | Positive timeout expired | Handle as no packet received in the wait window; do not assume the socket is broken. |
| `SocketException` on stop | Another thread called `socket.close()` | If matching shutdown state, exit normally; otherwise report an I/O error. |
| Stopped with `running=false` but receiver stays hung | Blocked in `receive` and changing the flag alone does not wake I/O | Call `close` or use the channel's appropriate interruption mechanism; verify with join. |
| Closed socket yet receiver still does not leave queue | Receiver may be blocked on `queue.put` because the queue is full | Use `offer`, timeout, interrupt queue operations, or design shutdown for backpressure. |
| Worker reads data from another packet | Shared `DatagramPacket`/`byte[]` with receiver and overwritten | `Arrays.copyOfRange` for exact `offset + length` before publishing to the queue. |
| Content has trailing garbage/zero characters | Decoded entire buffer instead of `getLength()` | Read only `getOffset()` and `getLength()`; use explicit UTF-8. |
| Long packet receives missing bytes | `DatagramPacket` buffer smaller than datagram | Agree on payload/buffer limits, validate length; cannot "read the rest" of a truncated packet. |
| Multiple workers produce out-of-order results | Workers run concurrently; UDP also does not guarantee order | Sequence numbers, per-peer partitioning, or sequential processing where required. |
| Packet loss under high load | Busy receiver, OS receive buffer/queue full, network drops | Separate I/O from work, monitor drops/backlog, rate limiting, congestion handling, and app-level ACK if needed. |
| `IllegalBlockingModeException` | `DatagramSocket` attached to a channel set to non-blocking | Choose a consistent NIO/Selector model; do not call Socket.receive on a non-blocking channel. |
| `PortUnreachableException` | May occur on a connected socket with an unreachable peer | Do not treat the **absence** of an exception as proof the peer is definitely reachable. |

## 10. Production design checklist

1. **Clear lifecycle:** who owns the `DatagramSocket`, who is allowed to close it, and which thread is responsible for receiving?
2. **Clear timeout:** choose `setSoTimeout` intentionally; a timeout is not a delivery guarantee mechanism.
3. **Clear payload bounds:** define maximum application-layer datagram size, avoiding reliance on IP fragmentation or ambiguous buffers.
4. **Clear data ownership:** copy bytes/metadata before handing off to workers; do not share one mutable packet across tasks.
5. **Clear overload policy:** bounded queue, worker count, work limits, and behavior when the queue is full; track failed `offer`s, backlog, and latency.
6. **Clear shutdown:** `running=false`, `socket.close()`, `join`, drain/stop workers, stop timeout. Do not leave the receiver stuck in `queue.put`.
7. **Clear exception handling:** distinguish `SocketTimeoutException`, planned socket closure, I/O errors, and worker errors.
8. **Clear ordering and reliability:** UDP can lose, duplicate, or reorder packets. If ordering or delivery guarantees are needed, design an appropriate protocol layer or evaluate another transport.
9. **Clear security:** do not blindly trust source IP/port, verify messages at the business level, reject oversized payloads, and mitigate DoS.
10. **Clear test plan:** test loopback, timeout, close, packet length, worker errors, full queue, load ramp-up, and real network testing with controlled packet loss/reordering.

## 11. Official documentation and current APIs

- [Java SE 26 — DatagramSocket](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/net/DatagramSocket.html): `receive(DatagramPacket)`, `setSoTimeout`, `close`, interruption, and exceptions.
- [Java SE 26 — DatagramPacket](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/net/DatagramPacket.html): `getData`, `getOffset`, `getLength`, source metadata, `setLength`.
- [Java SE 26 — DatagramChannel](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/channels/DatagramChannel.html): blocking/non-blocking, `receive(ByteBuffer)`, and channel close/interrupt exceptions.
- [Java SE 26 — ArrayBlockingQueue](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/ArrayBlockingQueue.html): `put`, `offer`, `poll`, and bounded queues.
- [Java SE 26 — ExecutorService](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/ExecutorService.html): `shutdown`, `shutdownNow`, `awaitTermination`.
- [JEP 373 — Reimplement the Legacy Datagram Socket API](https://openjdk.org/jeps/373): internal reimplementation of the DatagramSocket/MulticastSocket APIs in Java 15, without changing the primary user-facing APIs.
- [RFC 8085 — UDP Usage Guidelines](https://www.rfc-editor.org/rfc/rfc8085): guidance on UDP, datagram size, send pacing, and packet loss.

**Conclusion:** `DatagramSocket.receive` is a **blocking** UDP operation; use `SO_TIMEOUT` or `close` to control waiting and stopping. A dedicated receiver thread that **copies exact `byte[]`**, pushes into a **bounded queue**, and dispatches to workers separates I/O from business logic. However, backpressure, shutdown, datagram limits, and protocol guarantees remain the application's responsibility, rather than coming automatically from UDP or Java 15.