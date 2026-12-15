# Receive Timeouts with `SO_TIMEOUT` in UDP `DatagramSocket` (Java)

**`SO_TIMEOUT`** is the option that bounds how long a **`DatagramSocket.receive(DatagramPacket)`** call will block while waiting for a datagram. If the deadline expires, Java throws **`SocketTimeoutException`**; **the socket remains valid**, and the application can continue receiving, cancel the request, or close the socket according to its policy.

This topic belongs to **UDP and Datagrams**, still used directly in **Java 15 and modern Java** via the `java.net.DatagramSocket` API. Although UDP is lightweight and convenient for standalone messages, it **does not guarantee packet delivery, ordering, automatic deduplication, or reliable request/response**. Receive timeouts only prevent a thread from blocking forever on **a single `receive` call**—they do not solve every protocol reliability concern.

## 1. How Does Default UDP Receive Wait?

Simple program:

```java
import java.net.DatagramPacket;
import java.net.DatagramSocket;

try (DatagramSocket socket = new DatagramSocket(0)) {
    byte[] data = new byte[1024];
    DatagramPacket packet = new DatagramPacket(data, data.length);

    socket.receive(packet); // May block forever when no datagram arrives.
}
```

The code above is **syntactically standalone**, yet without a sender you should not run it expecting it to terminate on its own. `new DatagramSocket(0)` asks the OS to assign an available local UDP port. Until a datagram arrives or an error/socket-close event occurs, `receive` blocks the thread.

If the receiver is a server serving many clients, waiting indefinitely can be normal. However, for a client awaiting a reply, polling, deadline-bound operations, or an application needing controlled shutdown, blocking forever is usually unsuitable.

The direct fix is enabling a timeout **before entering `receive`**:

```java
socket.setSoTimeout(800); // 800 milliseconds per receive call.
socket.receive(packet);
```

This is **illustrative code requiring a context where `socket` and `packet` already exist**. If no datagram arrives within the wait period, `receive` throws `java.net.SocketTimeoutException`.

## 2. Meaning of `SO_TIMEOUT` Values

| Value Passed | Meaning | Result |
| --- | --- | --- |
| `setSoTimeout(250)` | Wait roughly **250 ms** for one blocking receive | Returns normally if datagram arrives; `SocketTimeoutException` on expiration |
| `setSoTimeout(1000)` | Wait roughly **1 second** for one receive | Same handling pattern |
| `setSoTimeout(0)` | **Disable** timeout | May block indefinitely; not non-blocking |
| `setSoTimeout(-1)` | Invalid negative value | `IllegalArgumentException` immediately when configured |

`setSoTimeout` takes an **`int` in milliseconds**, not seconds. For 2 seconds, pass `2000`. To inspect the current setting, call `socket.getSoTimeout()`; **a value of 0 means unlimited wait time**.

Points to distinguish:

- **Per receive:** the setting applies to **each** `DatagramSocket.receive(...)` wait, not the total duration across 5 retries.
- **Socket option:** the value attaches to the **socket**, not to an individual `DatagramPacket`.
- **Set beforehand:** per Javadoc, the option must be enabled **before entering the blocking operation** to take effect. Do not expect another thread changing the timeout to immediately shorten an already-blocked receive.
- **Practical precision:** actual timeout timing is affected by OS scheduler, thread scheduling, and timer granularity; it is not a strict millisecond-exact guarantee.
- **After timeout:** the socket is **not closed**; `isClosed()` remains `false` unless an independent close occurs.

Small configuration example:

```java
import java.net.DatagramSocket;

public class TimeoutConfigDemo {
    public static void main(String[] args) throws Exception {
        try (DatagramSocket socket = new DatagramSocket(0)) {
            socket.setSoTimeout(500);
            System.out.println(socket.getSoTimeout()); // 500
            socket.setSoTimeout(0);
            System.out.println(socket.getSoTimeout()); // 0
        }
    }
}
```

This snippet does not call `receive`, so it cannot block on an unarrived packet. It is a short supplementary sample; a full program with real send/receive appears in Section 5.

## 3. Proper Timeout Handling Structure

The common pattern is:

```java
import java.net.DatagramPacket;
import java.net.DatagramSocket;
import java.net.SocketTimeoutException;

try (DatagramSocket socket = new DatagramSocket(0)) {
    socket.setSoTimeout(500);

    byte[] buffer = new byte[2048];
    DatagramPacket incoming = new DatagramPacket(buffer, buffer.length);

    try {
        socket.receive(incoming);
        System.out.println("Received " + incoming.getLength() + " bytes");
    } catch (SocketTimeoutException ex) {
        System.out.println("No datagram arrived within the timeout");
    }
}
```

This is a complete example, yet **its output depends on whether a datagram actually arrives**, so no fixed stdout is shown. On an OS-assigned port with no sender, it normally prints the timeout message.

When catching a timeout, the application should decide based on context:

- **UDP client:** may perform bounded retries, return a timeout error, or fall back to a more reliable mechanism; never retry infinitely.
- **UDP server:** can use each timeout to check shutdown signals, update metrics, or check request deadlines.
- **Real-time apps:** can drop expired messages while still controlling wait counts and overall state.
- **Critical operations:** never treat a timeout as proof the server did not process the request; the server may have processed it and the response was lost.

Diagram:

```text
Bind DatagramSocket to receiving IP/port
               |
               v
    setSoTimeout(timeoutMs > 0)
               |
               v
        receive(packet)
        /       |        \\
       /        |         \\
Datagram     Timeout     Socket/I/O error
 arrives     expired           |
   |           |               v
   v           v         SocketException /
return     SocketTimeout   other IOException
normally    Exception          |
   |           |               |
   v           v               v
Validate   Bounded retry,  Diagnose error,
packet     skip, or        check if socket
           cancel request  is still usable
```

`SocketTimeoutException` is a subclass of `IOException`, yet **does not signal that the socket is dead**.

## 4. `DatagramPacket`: Right Buffer, Right Length

Each receive requires space for incoming bytes:

```java
byte[] buffer = new byte[2048];
DatagramPacket packet = new DatagramPacket(buffer, buffer.length);

socket.receive(packet);
```

This is an illustrative snippet. After `receive` succeeds, the `DatagramPacket` holds:

- `packet.getData()`: the byte array used as the buffer.
- `packet.getOffset()`: index of the first data byte in the buffer.
- `packet.getLength()`: **number of bytes** received in the current datagram.
- `packet.getAddress()` and `packet.getPort()`: sender's IP and port.

When decoding UTF-8, **do not convert the entire buffer into a String**, because unwritten slots may hold stale bytes or zeros:

```java
import java.nio.charset.StandardCharsets;

String receivedText = new String(
        packet.getData(),
        packet.getOffset(),
        packet.getLength(),
        StandardCharsets.UTF_8);
```

This illustrative snippet depends on an already-received `packet`. For network text requiring rejection of invalid UTF-8, use a `CharsetDecoder` with `CodingErrorAction.REPORT` instead of the default replacement-character behavior.

### Reusing a Packet Can Truncate the Next Packet

After a packet receives `"OK"`, `packet.getLength()` may equal **2**. If the same packet is reused to receive a longer datagram, **the current length value can cap how many bytes are written next time**. Therefore:

```java
packet.setLength(buffer.length); // Restore receive capacity.
socket.receive(packet);
```

If the packet has a non-zero offset, `setLength(...)` must ensure `offset + length` does not exceed array size.

If an incoming message exceeds the packet's capacity, **the datagram is truncated**. There is no built-in way to call `receive` again to fetch "the remaining bytes" like a TCP stream. Each datagram is a discrete message. To guarantee messages fit, the protocol must set payload limits and provide sufficiently large buffers or application-layer length checks.

Received data can also be a **datagram from an unexpected sender**. Simply receiving bytes before the deadline does not prove it is a valid reply for the pending request.

## 5. Complete Java 17+ Program: Timeout Then Continue Receiving on the Same Socket

This example uses **UDP loopback** to self-verify without an external server, fixed ports, or Internet access.

- A receiver socket binds to loopback with port 0 (OS chooses port).
- A sender socket also binds to loopback.
- Receiver sets a 150 ms timeout and calls `receive` **before anything is sent**, triggering a timeout.
- Afterward, the receiver remains open and the sender transmits `"pong"`.
- Receiver succeeds and checks source port and length.
- Receives another longer datagram by **resetting packet length**.
- Finally, the demo tests timeout 0 and a negative timeout.

Save the entire code as **`DatagramTimeoutDemo.java`** (UTF-8):

```java
import java.net.DatagramPacket;
import java.net.DatagramSocket;
import java.net.InetAddress;
import java.net.InetSocketAddress;
import java.net.SocketTimeoutException;
import java.nio.charset.StandardCharsets;

public class DatagramTimeoutDemo {
    public static void main(String[] args) throws Exception {
        InetAddress loopback = InetAddress.getLoopbackAddress();

        try (DatagramSocket receiver =
                     new DatagramSocket(new InetSocketAddress(loopback, 0));
             DatagramSocket sender =
                     new DatagramSocket(new InetSocketAddress(loopback, 0))) {

            receiver.setSoTimeout(150);
            System.out.println("timeoutMs=" + receiver.getSoTimeout());

            byte[] buffer = new byte[128];
            DatagramPacket incoming = new DatagramPacket(buffer, buffer.length);

            try {
                receiver.receive(incoming);
                System.out.println("firstReceive=unexpected");
            } catch (SocketTimeoutException ex) {
                System.out.println("firstReceive=timeout");
            }

            System.out.println("socketStillOpen=" + !receiver.isClosed());

            // Increase timeout to reliably receive the loopback datagram.
            receiver.setSoTimeout(4000);
            send(sender, loopback, receiver.getLocalPort(), "pong");
            receiver.receive(incoming);

            System.out.println("firstMessage=" + readText(incoming));
            System.out.println("firstLength=" + incoming.getLength());
            System.out.println("senderPortMatches=" +
                    (incoming.getPort() == sender.getLocalPort()));

            // Restore capacity when reusing DatagramPacket.
            incoming.setLength(buffer.length);
            send(sender, loopback, receiver.getLocalPort(), "second-datagram");
            receiver.receive(incoming);

            System.out.println("secondMessage=" + readText(incoming));
            System.out.println("secondLength=" + incoming.getLength());

            // 0 = disable timeout; do not call receive after disabling.
            receiver.setSoTimeout(0);
            System.out.println("timeoutDisabled=" +
                    (receiver.getSoTimeout() == 0));

            try {
                receiver.setSoTimeout(-1);
                System.out.println("negativeRejected=false");
            } catch (IllegalArgumentException ex) {
                System.out.println("negativeRejected=true");
            }
        }
    }

    private static void send(DatagramSocket socket,
                             InetAddress address, int port, String text)
            throws Exception {
        byte[] bytes = text.getBytes(StandardCharsets.UTF_8);
        socket.send(new DatagramPacket(bytes, bytes.length, address, port));
    }

    private static String readText(DatagramPacket packet) {
        return new String(packet.getData(), packet.getOffset(),
                packet.getLength(), StandardCharsets.UTF_8);
    }
}
```

Compile and run:

```bash
javac -encoding UTF-8 DatagramTimeoutDemo.java
java DatagramTimeoutDemo
```

**Output compiled and tested on JDK 24 with normal UDP loopback:**

```text
timeoutMs=150
firstReceive=timeout
socketStillOpen=true
firstMessage=pong
firstLength=4
senderPortMatches=true
secondMessage=second-datagram
secondLength=15
timeoutDisabled=true
negativeRejected=true
```

The program prints neither real elapsed timings nor random port numbers, making output easy to verify. If an isolated environment blocks UDP loopback, subsequent `receive` calls after sending can still time out; check sandbox/firewall policy rather than blaming `setSoTimeout`.

**Output explanation:**

| Output Line | Meaning |
| --- | --- |
| `timeoutMs=150` | `getSoTimeout()` reflects initial positive setting |
| `firstReceive=timeout` | First receive saw no datagram and expired |
| `socketStillOpen=true` | Timeout **did not close the socket** |
| `firstMessage=pong` | Same receiver received a datagram after the timeout |
| `firstLength=4` | Payload length of `"pong"` is 4 bytes |
| `senderPortMatches=true` | Packet source port matches sender's port |
| `secondMessage=second-datagram` | After resetting length, longer message was received intact |
| `secondLength=15` | Second message is 15 UTF-8 bytes long |
| `timeoutDisabled=true` | `setSoTimeout(0)` switches back to unlimited wait |
| `negativeRejected=true` | Negative value rejected with `IllegalArgumentException` |

The demo highlights the lesson's core point: **after catching `SocketTimeoutException`, you can continue using the same `DatagramSocket`**.

## 6. `SO_TIMEOUT` Is Not the Whole-Request Deadline

Suppose you write:

```java
socket.setSoTimeout(500);
for (int attempt = 0; attempt < 10; attempt++) {
    try {
        socket.receive(packet);
        break;
    } catch (SocketTimeoutException ex) {
        // Wait for another attempt...
    }
}
```

This is an **illustrative snippet relying on an initialized socket/packet**. Each wait can take ~500 ms, so total wait time can reach **around 5 seconds or more**, excluding processing and scheduling. **There is no automatic "loop-wide timeout".**

To design a time-bounded UDP request/response, include all of:

1. **Per-receive timeout:** `setSoTimeout(perAttemptMs)`, e.g., 300 ms.
2. **Total deadline:** measured via elapsed time, e.g., 2 seconds from sending the request.
3. **Maximum attempt limit:** e.g., 3–5 tries instead of looping forever.
4. **Valid retry rules:** never unconditionally resend side-effecting commands.
5. **Correlation ID:** accept only datagrams matching the specific request, rather than treating "any arriving packet" as the answer.

Use **`System.nanoTime()`** to measure elapsed time because it is monotonic for elapsed intervals, unlike `System.currentTimeMillis()` which can jump when the system clock changes.

Non-standalone sketch (assumes `DatagramSocket socket` and response-validation logic exist):

```java
long deadline = System.nanoTime()
        + java.util.concurrent.TimeUnit.SECONDS.toNanos(2);

for (int attempt = 1; attempt <= 5; attempt++) {
    long remainingNs = deadline - System.nanoTime();
    if (remainingNs <= 0) {
        break;
    }

    // Avoid rounding down to 0 ms because 0 means infinite.
    long remainingMs = Math.max(1,
            java.util.concurrent.TimeUnit.NANOSECONDS.toMillis(remainingNs));
    socket.setSoTimeout((int) Math.min(300L, remainingMs));

    DatagramPacket packet = new DatagramPacket(new byte[2048], 2048);
    try {
        socket.receive(packet);
        // Check source, requestId, format, and content.
        // Exit only upon receiving the valid reply for the pending request.
        break;
    } catch (SocketTimeoutException ex) {
        // Continue only while deadline remains and retries are allowed.
    }
}
```

**Limitations of the sketch:** does not implement sending the request, deduplication, authentication, or real response checks. An invalid datagram **must not** terminate the request; production code must keep looping until a valid reply arrives or the deadline expires. If a socket is shared, manage changing and restoring `SO_TIMEOUT` for subsequent operations. Timeouts are not hard real-time guarantees; when under 1 ms remains, `Math.max(1, ...)` can slightly overshoot the deadline because the API accepts milliseconds.

### Why Is an Overall Deadline Needed?

A request can run out of time across **many different steps**, not just `receive`: sending, retries, inter-retry backoff delays, reading/parsing, client processing, and thread-pool queuing. `SO_TIMEOUT` **does not bound** those steps. A deadline tells the application when to return a timeout error to the caller and stop waiting.

## 7. Should You Resend a Datagram After Timeout?

Not necessarily. **UDP does not guarantee delivery**:

- The sent datagram may have been dropped on the network.
- The packet arrived, yet the **response** was lost.
- The packet may be delayed, duplicated, or reordered.
- Both sender and receiver may be healthy while network/firewall/port rules block traffic.
- The sender may finish sending before the receiver starts listening, and the datagram might not stay in the queue long enough.
- The packet received after a timeout might be a **delayed reply to an older request**, not the new one.

Suppose a client sends "deduct 100,000 VND" and times out waiting for a reply. The server **may already have executed the command**, while the response got lost. If the client automatically resends without a request identifier, the amount could be deducted twice.

A UDP protocol needing application-layer reliability should consider:

- **Unique `requestId`** in both payload and response.
- **Idempotency key / deduplication** on the server for operations with side effects.
- **Bounded retries**, per-attempt timeouts, and an end-to-end deadline.
- **Backoff + jitter** so many clients do not retry simultaneously and overload the server.
- **Version/sequence** to handle out-of-order or stale packets.
- **Authentication/integrity** to prevent spoofing; source IP/port alone is not a strict security boundary.
- **Payload size limits** to avoid excessive memory allocation or accepting truncated datagrams.

If ordered delivery, stream management, and built-in acknowledgments are required, **TCP or a protocol with explicit reliability mechanisms** is often better than rebuilding everything over UDP.

## 8. Which APIs Does `SO_TIMEOUT` Affect?

| API / Operation | `DatagramSocket` `SO_TIMEOUT` |
| --- | --- |
| `DatagramSocket.receive(DatagramPacket)` | **Yes**: bounds one receive wait |
| `DatagramSocket.send(DatagramPacket)` | **No**: not a send timeout |
| Data processing, JSON parsing, UTF-8 decoding | **No** |
| `Thread.sleep(...)` | **No** |
| Total duration across all retry loop iterations | **No**: requires a separate deadline |
| `DatagramChannel.receive(ByteBuffer)` | **Not used directly** to control NIO channels |
| TCP `Socket.getInputStream().read()` | Has its own `Socket.setSoTimeout(...)` |
| `ServerSocket.accept()` | Has its own `ServerSocket.setSoTimeout(...)` |

With Java NIO, `DatagramChannel` can be **non-blocking**, in which case `receive(ByteBuffer)` can return `null` when no datagram is available. You can pair it with a `Selector` and timed readiness waits if your architecture needs an event loop for multiple sockets.

**Do not mix the two models:** `DatagramSocket.setSoTimeout(...)` is the API for blocking `receive` on `DatagramSocket`; `Selector.select(timeout)` is the NIO channel event-waiting mechanism. If a `DatagramSocket` wraps a `DatagramChannel` in non-blocking mode, socket-style calls can throw `IllegalBlockingModeException` per the Javadoc.

In modern Java, `DatagramSocket` remains a standard supported API; there is no reason to drop to old/internal APIs just to get receive timeouts.

## 9. Distinguishing UDP Receive Exceptions

| Situation | Exception | Explanation |
| --- | --- | --- |
| Single receive wait expired | `SocketTimeoutException` | Socket remains usable; application decides to retry or cancel |
| Negative `timeout` value | `IllegalArgumentException` on set | Configuration error |
| Socket already closed or closed from another thread | `SocketException` | Different from timeout; do not retry on a closed socket |
| Other socket/I/O error | `SocketException` or `IOException` | Inspect error info and socket state |
| UDP socket `connect(...)`ed to unreachable destination | Possibly `PortUnreachableException` | Not guaranteed to always be detected or thrown |
| Non-blocking `DatagramChannel` used via socket adapter | `IllegalBlockingModeException` | Must align blocking vs NIO models |
| Datagram arrives normally | No exception | Packet holds source IP/port, bytes, and length |

Note that **`SocketTimeoutException` extends `InterruptedIOException`**, yet a timeout does not necessarily come from `Thread.interrupt()`. When a socket is blocked in `receive`, calling `socket.close()` causes the blocked thread to throw `SocketException`. Modern Java also defines specific interrupt rules for sockets backed by `DatagramChannel` or virtual threads; consult the Javadoc for your target version.

Catch exceptions in order from specific to broad:

```java
try {
    socket.receive(packet);
    // Got a datagram; still must validate source and data.
} catch (java.net.SocketTimeoutException e) {
    // Wait expired; does not close socket automatically.
} catch (java.net.SocketException e) {
    // Possible socket/network error or socket was closed.
} catch (java.io.IOException e) {
    // Remaining I/O errors.
}
```

This pattern **requires an existing socket and packet**. Never catch `IOException` before `SocketTimeoutException`, since the latter is a subclass and the subsequent catch branch would be unreachable.

## 10. Checklist When Designing a UDP Receiver with Timeouts

- [ ] Bind the socket to the **right local address and port**. Use port 0 for clients/demos when an ephemeral port is needed.
- [ ] Set **`setSoTimeout(positiveMillis)` before `receive`**.
- [ ] Understand that `0` means infinite and negative values are errors.
- [ ] Catch `SocketTimeoutException` to return a timeout status or perform bounded retries.
- [ ] Enforce a **whole-request deadline** when latency requirements exist.
- [ ] Never retry side-effecting business operations without idempotency/deduplication.
- [ ] Validate correlation ID, source, and format before accepting a datagram as a valid reply.
- [ ] Use `packet.getOffset()`/`getLength()`, never reading the entire buffer.
- [ ] Reset `packet.setLength(buffer.length)` before reusing a packet; or create a new packet.
- [ ] Bound datagram sizes and handle truncated/invalid data.
- [ ] Close the socket with `close()` or `try-with-resources` at end of lifecycle.
- [ ] Never share one socket concurrently across threads calling `receive` or mutating timeout without clear ownership.
- [ ] Distinguish timeouts from closed sockets, I/O failures, and invalid datagrams.
- [ ] Test on both loopback and target deployment environments, as firewalls/sandboxes/network policies can interfere.

## 11. Common Misconceptions

| Misconception | Correct Understanding |
| --- | --- |
| `setSoTimeout(0)` waits 0 ms | **0 = infinite**, not non-blocking |
| Negative value means infinite | `setSoTimeout(-1)` throws `IllegalArgumentException` |
| Timeout closes `DatagramSocket` automatically | `SocketTimeoutException` does **not** close the socket |
| Timeout covers total time across all retries | It bounds only **one `receive` call** |
| `SO_TIMEOUT` also applies to `send` | No; it is not a send timeout |
| No UDP reply means server hasn't processed it | The request may have executed and the response been lost |
| Receiving any packet means we got the right response | Requires correlation ID and source/content validation |
| Reusing `DatagramPacket` needs no length reset | Longer subsequent messages may be truncated |
| Decode all of `packet.getData()` | Must use **offset + length** |
| A truncated datagram's rest can be fetched later | Not like a TCP stream |
| `SocketTimeoutException` implies the thread was interrupted | I/O timeout does not require `Thread.interrupt` |
| NIO `DatagramChannel.receive` follows `DatagramSocket` `SO_TIMEOUT` | Different API; requires NIO/`Selector` handling |

## 12. Exercises and Answers

**Q1.** A socket calls `setSoTimeout(0)`, then `receive(packet)` when no datagram exists. Does it return immediately?

**Q2.** A socket calls `setSoTimeout(200)` and times out on the first receive. Can the application continue using **the same socket** to receive?

**Q3.** Why doesn't `setSoTimeout(1000)` guarantee a request with 5 retries takes at most 1 second total?

**Q4.** After receiving `"ok"`, `packet.getLength() == 2`. To receive a 100-byte message using the old packet, what must you watch out for?

**Q5.** A UDP system times out waiting for a money-transfer response. Should it immediately resend without checking IDs and server state?

**Q6.** Why can `new String(packet.getData(), UTF_8)` corrupt the result?

**Q7.** If a UDP server wants to stop a thread blocked inside `receive`, what does calling `close()` do?

**Q8.** Can `DatagramSocket.setSoTimeout(...)` be used directly to bound `DatagramChannel.receive(ByteBuffer)` in non-blocking NIO?

**Answers:**

1. No. `0` means infinite; `receive` may block until a packet arrives or an error/socket close occurs.
2. Yes. `SocketTimeoutException` does not close the socket.
3. Each `receive` attempt has its own timeout. Five attempts can total nearly 5 seconds or more; a whole-request deadline is needed.
4. Call `packet.setLength(buffer.length)` with a sufficiently large buffer, or create a new `DatagramPacket`. Not resetting can truncate the new packet.
5. No. The server may have already transferred the money while the response was lost. Request IDs, idempotency, and bounded retry rules are required.
6. It decodes the entire byte buffer, including bytes outside the current datagram. Use `getOffset()` and `getLength()`.
7. `close()` closes the socket and wakes the blocked receive call, typically with `SocketException`; the closed socket cannot be reused.
8. No. For non-blocking NIO, use `DatagramChannel`/`Selector` patterns or an equivalent mechanism.

## Reference Documentation Still Applicable

- [Oracle Java SE 25 — DatagramSocket](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/net/DatagramSocket.html): `setSoTimeout`, `getSoTimeout`, `receive`, `close`, and exceptions.
- [Oracle Java SE 25 — DatagramPacket](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/net/DatagramPacket.html): receive buffers, `setLength`, `getLength`, `getOffset`.
- [Oracle Java SE 25 — SocketTimeoutException](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/net/SocketTimeoutException.html): timeout during blocking socket operations.
- [Oracle Java SE 25 — DatagramChannel](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/channels/DatagramChannel.html): NIO-based datagram networking.
- [Oracle Java SE 25 — Selector](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/channels/Selector.html): multiplexing and timed readiness.
- [Oracle Java SE 25 — System.nanoTime](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/System.html#nanoTime()): elapsed time and deadlines.
- [RFC 768 — User Datagram Protocol](https://www.rfc-editor.org/rfc/rfc768): UDP's datagram model.