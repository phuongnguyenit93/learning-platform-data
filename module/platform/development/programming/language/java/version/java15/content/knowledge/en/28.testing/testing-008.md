# Testing UDP with Timeouts, Packet Loss, and Small Buffers in Java

## 1. Objectives and Scope

UDP (*User Datagram Protocol*) exchanges **datagrams**: each send produces an independent message. UDP does not guarantee delivery, ordering, deduplication, or automatic retransmission. Consequently, a Java program can call `DatagramSocket.send(...)` successfully and still **never receive a reply**.

This lesson belongs to the **Testing** topic of the **Java 15** module and focuses on three real-world scenarios:

1. **Timeout:** `receive(...)` waits past its configured limit without receiving a datagram.
2. **Packet loss or lost reply:** sender or receiver sees no reply during an exchange; testing retry rules, attempt limits, and duplicate handling.
3. **Small buffers:** the receive destination cannot fit an entire datagram, or the OS receive queue is too small under high traffic.

The main examples use `java.net.DatagramSocket`, `DatagramPacket`, `SocketTimeoutException`, and `StandardCharsets.UTF_8`. These APIs remain supported in modern Java releases. The code runs on **JDK 17 and later** (and the relevant UDP features exist on Java 15 too), using no deprecated or removed APIs.

**Key distinction:** a *timeout* only means "no data received before the deadline"—it **does not prove** the packet was lost. The packet may be delayed, the server may not have replied yet, the reply may be blocked, or the application may have misbehaved. Tests must assert observable behavior and name the simulated scenario accurately.

## 2. How Does UDP Behave During Testing?

```text
Client                                Server
   | --- UDP request #42 -------------> |
   |                                    |  may receive, drop,
   |                                    |  process slowly, or reply
   | [waits until SO_TIMEOUT expires]   |
   | --- retry request #42 -----------> |
   | <------------ response #42 ------- |
   |                                    |
```

Unlike a TCP byte stream, UDP preserves message boundaries: one `send(DatagramPacket)` transmits one datagram; one `receive(DatagramPacket)` receives at most one datagram. If the receive buffer is too short, the truncated remainder **does not spill over into the next `receive` call**.

| Scenario | Common observation | Correct conclusion |
|---|---|---|
| No datagram arrives before deadline | `SocketTimeoutException` on `receive` | Wait timed out; root cause unknown |
| `send` returns normally | Does not imply an ACK | Local OS accepted the send call; delivery is not guaranteed |
| Server intentionally ignores request | Client times out | Reliably reproduces the lost-reply branch under control |
| 8-byte datagram, `DatagramPacket` holds at most 4 bytes | `getLength() == 4` with only the first 4 bytes | Datagram was truncated at the receive buffer; remaining bytes were discarded |
| Small `SO_RCVBUF` under a burst of datagrams | Whole datagrams may be dropped | Socket/OS receive-queue issue, different from truncating one datagram in a Java buffer |
| Late packet arrives after a retry | Client can receive an old reply | Requires request IDs, peer address/port checks, and deduplication |

These principles also apply to `java.nio.channels.DatagramChannel`. With a channel, if the receiving `ByteBuffer` lacks remaining capacity, the excess of that datagram is likewise discarded. In non-blocking mode, `receive(ByteBuffer)` can return `null` when no datagram is available; do not confuse that with `DatagramSocket`'s `SocketTimeoutException`.

## 3. APIs Needed for Controlled Tests

### 3.1. Creating Sockets and Selecting Ephemeral Ports

```java
InetAddress loopback = InetAddress.getLoopbackAddress();

try (DatagramSocket socket = new DatagramSocket(0, loopback)) {
    System.out.println(socket.getLocalPort());
}
```

This is an **illustrative snippet** requiring `java.net.*` or specific class imports to compile. Passing port `0` asks the OS to pick an **available ephemeral port**, avoiding hard-coded ports that collide in CI. Binding to **loopback** keeps tests independent of external Internet servers. Since the assigned port changes on every run, never assert a fixed port number.

### 3.2. Bounding `receive` Wait Time

```java
socket.setSoTimeout(200); // 200 ms, must be called before receive()
socket.receive(packet);   // throws SocketTimeoutException on expiry
```

- The `setSoTimeout` argument is in **milliseconds**.
- A positive value bounds how long a single blocking **`receive`** waits; `0` means wait indefinitely.
- On expiry, `receive` throws `SocketTimeoutException`, yet **the socket remains open** and usable for subsequent receives.
- This is neither "maximum time for UDP to send successfully" nor a guarantee that replies will arrive before the timeout.
- Do not assert "elapsed time == 200 ms" in tests: CPU scheduling and machine load cause real timings to vary.

If a test blocks on an open socket **without** a timeout, the CI job can hang indefinitely. Every blocking `receive` example should have a sensible timeout.

### 3.3. Sending and Receiving Exact Lengths

```java
byte[] data = "PING".getBytes(StandardCharsets.UTF_8);
DatagramPacket outgoing =
        new DatagramPacket(data, data.length, targetAddress, targetPort);
socket.send(outgoing);

DatagramPacket incoming = new DatagramPacket(new byte[1024], 1024);
socket.receive(incoming);

String payload = new String(
        incoming.getData(),
        incoming.getOffset(),
        incoming.getLength(),
        StandardCharsets.UTF_8);
```

This snippet is **not a standalone program**: `socket`, `targetAddress`, and `targetPort` must be declared; the complete example is in Section 5.

Important: use **`getLength()`** to decode only the bytes actually received. Never decode the entire `getData()` array if it has spare capacity, as the buffer may contain stale or zero bytes.

If you reuse a `DatagramPacket` after a short receive, remember to reset its receive limit via `setLength(buffer.length)` before the next receive; the simpler approach in tests is to **allocate a fresh `DatagramPacket`** each time. Forgetting to reset the length can cap subsequent receives to the smaller previous length.

## 4. Designing the Three-Test Suite: Separating Timeout, Lost Reply, and Truncation

To avoid external network dependencies, the example uses **two sockets on loopback**, ephemeral port allocation, and no extra threads:

1. **Timeout without reply:** a socket listens on its own port; no packet is sent to it, so `SocketTimeoutException` is caught.
2. **Deliberate lost reply:** the client sends `REQ:42`. The server **actually receives** the first request yet intentionally **sends no reply**. The client times out and retries once; the server receives the second attempt and replies `ACK:42`. This is *application-layer fault injection* to test retries—**not proof that the kernel or network dropped a packet**.
3. **Too-small packet buffer:** the sender transmits `ABCDEFGH` (8 ASCII bytes), and the receiver passes a `DatagramPacket` with a 4-byte buffer. The test receives only `ABCD` and confirms `EFGH` does not appear in the next `receive`.

These are **three local integration tests** over real UDP. Testing queue congestion or real packet loss rates requires a dedicated test network environment with controlled fault-injection tooling.

## 5. Complete Java Program and Execution Output

Create **`UdpFaultTests.java`** matching the public class name as follows.

```java
import java.io.IOException;
import java.net.DatagramPacket;
import java.net.DatagramSocket;
import java.net.InetAddress;
import java.net.SocketTimeoutException;
import java.nio.charset.StandardCharsets;

public class UdpFaultTests {
    private static final InetAddress LOOPBACK = InetAddress.getLoopbackAddress();

    public static void main(String[] args) throws IOException {
        timeoutWithoutReply();
        deliberatelyIgnoreFirstRequest();
        truncateSmallPacket();
        System.out.println("PASS 3 tests");
    }

    private static void timeoutWithoutReply() throws IOException {
        try (DatagramSocket receiver = new DatagramSocket(0, LOOPBACK)) {
            receiver.setSoTimeout(200);
            expectTimeout(receiver);
            check(!receiver.isClosed(), "Timeout should not close the socket");
        }
        System.out.println("PASS timeout");
    }

    private static void deliberatelyIgnoreFirstRequest() throws IOException {
        try (DatagramSocket server = new DatagramSocket(0, LOOPBACK);
             DatagramSocket client = new DatagramSocket(0, LOOPBACK)) {
            server.setSoTimeout(2_000);
            client.setSoTimeout(200);
            byte[] request = "REQ:42".getBytes(StandardCharsets.UTF_8);
            DatagramPacket outgoing = new DatagramPacket(
                    request, request.length, LOOPBACK, server.getLocalPort());

            client.send(outgoing);
            DatagramPacket first = new DatagramPacket(new byte[64], 64);
            server.receive(first);
            check("REQ:42".equals(text(first)), "First request differs");
            // Simulate an application that discards the request: no reply.
            expectTimeout(client);

            client.send(outgoing); // One bounded retry for this example.
            DatagramPacket second = new DatagramPacket(new byte[64], 64);
            server.receive(second);
            check("REQ:42".equals(text(second)), "Retry differs");

            byte[] response = "ACK:42".getBytes(StandardCharsets.UTF_8);
            server.send(new DatagramPacket(
                    response, response.length,
                    second.getAddress(), second.getPort()));
            DatagramPacket reply = new DatagramPacket(new byte[64], 64);
            client.receive(reply);
            check("ACK:42".equals(text(reply)), "Wrong reply");
        }
        System.out.println("PASS simulated loss and retry");
    }

    private static void truncateSmallPacket() throws IOException {
        try (DatagramSocket receiver = new DatagramSocket(0, LOOPBACK);
             DatagramSocket sender = new DatagramSocket(0, LOOPBACK)) {
            receiver.setSoTimeout(2_000);
            byte[] sent = "ABCDEFGH".getBytes(StandardCharsets.UTF_8);
            sender.send(new DatagramPacket(
                    sent, sent.length, LOOPBACK, receiver.getLocalPort()));

            DatagramPacket small = new DatagramPacket(new byte[4], 4);
            receiver.receive(small);
            check(small.getLength() == 4, "Expected four received bytes");
            check("ABCD".equals(text(small)), "Unexpected prefix");

            // The remaining EFGH bytes are discarded, not queued as a second datagram.
            receiver.setSoTimeout(200);
            expectTimeout(receiver);
        }
        System.out.println("PASS small receive packet");
    }

    private static void expectTimeout(DatagramSocket receiver) throws IOException {
        try {
            receiver.receive(new DatagramPacket(new byte[64], 64));
            throw new AssertionError("Expected SocketTimeoutException");
        } catch (SocketTimeoutException expected) {
            // Expected: no datagram arrived within SO_TIMEOUT.
        }
    }

    private static String text(DatagramPacket packet) {
        return new String(packet.getData(), packet.getOffset(),
                packet.getLength(), StandardCharsets.UTF_8);
    }

    private static void check(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }
}
```

Compile with JDK 17 or newer:

```bash
javac --release 17 -encoding UTF-8 UdpFaultTests.java
java UdpFaultTests
```

**Stdout when all three tests pass:**

```text
PASS timeout
PASS simulated loss and retry
PASS small receive packet
PASS 3 tests
```

This code was compiled and verified on JDK 21 with `--release 17`, producing those exact four lines on stdout. The tests assert events and data, **not exact elapsed milliseconds**. On resource-constrained CI runners, raise the timeouts for valid packet receives and run in an isolated loopback environment to reduce noise; do not replace `SocketTimeoutException` with arbitrary `Thread.sleep(...)` calls.

### Why Each Assertion Matters

- `expectTimeout` catches **specifically `SocketTimeoutException`**, not all `IOException`s. Thus closed-socket errors or unexpected I/O failures are never mistaken for a "valid timeout."
- The first test checks `!receiver.isClosed()` because a timeout **does not close** the socket.
- The second test reuses the same request ID `42` on the retry, illustrating why application protocols must correlate replies to requests.
- The third test verifies **both length and received bytes**. Receiving four bytes does not prove the original packet was four bytes long, so real protocols need explicit message lengths or framing.
- `try-with-resources` closes all sockets automatically, preventing port leaks after tests even when assertions fail.

## 6. Timeout: Testing the Right Error Branch

A solid timeout test design defines:

- **Trigger condition:** no valid datagram arrives at the socket within the wait window.
- **Behavior to assert:** `receive` throws `SocketTimeoutException`, or the application transitions to its retry/expiry state per policy.
- **Post-error state:** the socket can still be reused if the application needs it.
- **Wait bound:** positive value, generous enough for CI yet not pointlessly long.
- **What cannot be concluded:** timeout **does not indicate** whether the request was lost, the reply was lost, or the server was slow.

Example client workflow for production:

```text
send request(id)
  -> wait for response within timeout
  -> received matching id: complete
  -> timeout: if retries remain, resend with backoff
  -> retries exhausted: return handleable error, record metric, log id
```

Never retry indefinitely and never use an ultra-short timeout across all environments. After a timeout, a late reply **can still arrive**; verify the request ID and sender address/port so old replies are not attributed to new requests. If requests trigger side effects (payments, writes), retries require an **idempotency key** or server-side deduplication.

When using non-blocking `DatagramChannel`, `receive` returning `null` means **no datagram is currently available**, not a timeout; timed waiting typically requires a `Selector`/deadline or scheduling mechanism.

## 7. Packet Loss: Testing State Deterministically, Not by Luck

UDP has no built-in ACK or retransmission. In the program above, having the server receive the first request and drop its reply tests **how the client reacts without an ACK**. That is far more deterministic than hoping the OS drops a packet on loopback.

### 7.1. Faults Worth Injecting Deliberately

| Fault injection | Scenario observed | Behavior to assert |
|---|---|---|
| Drop request before handling | Server never sees request; client times out | Bounded retries; no hang |
| Server receives request but sends no reply | Equivalent to client "no ACK" branch | Client times out and retries |
| Server succeeds but reply is dropped | Client resends an already-processed request | Server does not execute side effects a second time |
| Delay reply past timeout | Stale reply arrives after retry | Client checks request ID and discards stale reply |
| Send two replies with same ID | Duplicate response | Client processes once |
| Reorder replies or messages | Higher-sequence packet arrives first | Application handles ordering if protocol requires it |
| Send message with mismatched ID | Datagram belongs to another request | Does not mark current request complete |
| Close socket while waiting | `receive` fails | Test verifies shutdown/cancellation path |

To make tests repeatable, wrap the transport in an abstraction supporting **drop / delay / duplicate / reorder**, or use a network emulator in an isolated integration environment. Never infer real-world packet loss rates from a few sends on loopback: localhost delivers packets reliably and OS queuing depends on local conditions.

### 7.2. Retries Cannot Guarantee "Exactly-Once Delivery"

A client may time out after the server **already** processed the request and only the reply was lost. Retrying the same request can execute the action twice without safeguards. A more reliable application protocol usually needs:

1. **Request IDs** to correlate replies and discard late/duplicate replies.
2. **Bounded retries** and backoff policies (with jitter for multiple clients).
3. **Idempotency/deduplication** for operations with side effects.
4. **Source validation** (IP, port, and security authentication as required) before accepting replies.
5. **Telemetry:** timeout rate, retry counts, response times, and retry success rate.

Never treat a normal return from `send(...)` as proof that the server received the packet, and never treat every timeout as "packet loss." This is the core protocol behavior to test.

## 8. Two Distinct Kinds of "Small Buffer"

Though both are called "small buffers," Java exposes at least **two very different layers**.

### 8.1. `DatagramPacket` Buffer — Truncating a Single Datagram

```java
byte[] buffer = new byte[4];
DatagramPacket received = new DatagramPacket(buffer, buffer.length);
receiver.receive(received);
```

If the sender transmits **8 bytes** and the datagram arrives, `received` holds at most **4 bytes**. The remaining four bytes of that datagram **are discarded**—you cannot call `receive` again to read the rest. The test in Section 5 verifies this exact behavior with an 8-byte ASCII payload.

**Do not confuse character count with byte count:** UTF-8 encodes many Vietnamese characters as multiple bytes. When tests care about datagram size, use `payload.getBytes(StandardCharsets.UTF_8).length`, not `payload.length()`.

Observing `received.getLength() == buffer.length` **does not by itself prove truncation**, since the datagram might actually have been that exact length. Protocols should define explicit payload lengths, length headers, or integrity checks, and reject incomplete datagrams. For untrusted inputs, also cap declared lengths to avoid unbounded allocations.

### 8.2. Socket/OS Receive Buffer — Queuing Multiple Datagrams

`DatagramSocket.setReceiveBufferSize(int)` sets a hint for `SO_RCVBUF`, the **operating system's** buffer for datagrams waiting to be read by the application. `setSendBufferSize(int)` corresponds to `SO_SNDBUF` on the sender. These are **hints**: the actual size may be adjusted or clamped by the OS.

```java
try (DatagramSocket socket = new DatagramSocket()) {
    socket.setReceiveBufferSize(1024);  // Request 1 KiB; OS may adjust.
    int actual = socket.getReceiveBufferSize();
    System.out.println("Actual SO_RCVBUF = " + actual + " bytes");
}
```

This snippet runs standalone once `java.net.DatagramSocket` is imported; **stdout has no fixed numeric value** because it depends on the platform. Never write tests like `assertEquals(1024, socket.getReceiveBufferSize())`. You can assert `actual > 0` and measure effects in a known environment, but do not rely on a buffer size value to guarantee packet drops.

When datagrams arrive faster than the application reads them, the socket queue can fill and **drop entire datagrams**. That differs from **truncating the contents of one datagram** when a `DatagramPacket`/`ByteBuffer` is too small. Depending on the implementation, `SO_RCVBUF` can also affect the maximum receivable datagram size; behavior for packets larger than `SO_RCVBUF` is **not uniform across OSes**.

| Property | `DatagramPacket` data buffer | `SO_RCVBUF` |
|---|---|---|
| Where it lives | Java application byte array | OS/socket receive buffer |
| Primary purpose | Receives the payload of **one datagram** | Queues datagrams waiting to be read by the app |
| When too small | One datagram has its excess truncated | Whole datagrams may be dropped if queue overflows |
| How to adjust | Increase array/`DatagramPacket` size and framing | `setReceiveBufferSize` / `getReceiveBufferSize` |
| Predictable test | Send 8 bytes, receive into a 4-byte buffer | Must be measured under fixed OS and load; never assert hard drop counts |

Do not treat `SO_RCVBUF` as "Java's message size limit" or as a deterministic way to induce truncation. With `DatagramChannel`, `ByteBuffer.remaining()` sets the maximum bytes receivable in one read; excess bytes of the datagram are likewise discarded.

### 8.3. Datagram Size and MTU

Large datagrams are prone to UDP/IP size limits, IP fragmentation, and higher risk of losing the whole message if a single fragment is lost. Choose payload sizes aligned with **path MTU** and your protocol; do not assume a single byte limit works across all networks. Tests should cover small payloads, boundary-sized payloads, and payloads exceeding application limits; when receiving large payloads, validate the actual received length rather than silently accepting truncated data.

## 9. Recommended Test Matrix for a UDP Service

| Group | Setup | Key assertions |
|---|---|---|
| Valid send/receive | Sender and receiver on loopback, ephemeral ports | Content, byte length, source address and port |
| Timeout | No datagram sent | `SocketTimeoutException`; application does not hang |
| Timeout then recovery | No ACK first try, ACK on retry | Retry limit respected; right ACK/ID accepted |
| Final timeout | No ACK on any attempt | Proper failure state returned; retries stop |
| Late reply | Old ACK arrives after new request | Not mismatched to the new request |
| Duplicate | Send two requests/replies with same ID | Dedup and idempotency per design |
| Out-of-order | Deliberately reorder datagrams | Sequence/order validation if protocol requires |
| Small packet buffer | 8-byte payload, 4-byte buffer | Only 4 bytes received; remainder never appears later |
| Exact-size buffer | Payload equals buffer size | Full receipt; no false truncation error |
| Larger-than-payload buffer | Short payload, spare buffer space | Parse only up to `getLength()`, ignore trailing bytes |
| Reused packet | Short datagram followed by longer datagram | Reset `setLength`/allocate fresh packet; second packet not truncated |
| Receive queue stress | High datagram burst + slow consumer | Drop/loss metrics; results depend on OS and load |
| Invalid data | Wrong length, header, ID, encoding | Message rejected; no crash or corrupted state |
| Cancellation | Close waiting socket or cancel task | Clean exit path and resource release |

In **unit tests**, prefer fake time, fault injection, and transport abstractions for exact control over drops/delays. In **integration tests**, use real UDP over loopback to verify Java socket APIs, timeouts, datagram boundaries, and decoding. In **load or lossy-network testing**, run in a dedicated environment with standardized OS, kernel, socket buffers, traffic profiles, and network impairment tools; never assert hard drop counts across arbitrary CI machines.

## 10. Common Mistakes When Testing UDP

### 10.1. Treating All I/O Errors as Timeouts

`SocketTimeoutException` specifically signals a receive timeout. `SocketException` may reflect a closed socket or OS-level failure; other network errors use `IOException`. Catching `IOException` and labeling everything "packet loss" hides real implementation bugs. Tests should assert the **exact exception** or domain state specified by the application.

### 10.2. Using Fixed Ports and `sleep` to "Guarantee" Ordering

Fixed ports collide when CI runs jobs in parallel. `Thread.sleep(100)` does not prove a peer has bound or finished processing. Use port `0`, bind before sending, configure bounded timeouts, and **synchronize via events/ACKs** when multiple threads are involved. The Section 5 example runs sequentially to avoid unnecessary races.

### 10.3. Assuming Each `receive` Returns "Part" of a Stream

UDP is datagram-based. When the receive array is too small, the tail of the datagram is discarded; the next `receive` cannot continue the same datagram. Check `getLength` and message structure **before** parsing. If large payloads must be transferred, design application-level fragmentation/reassembly or consider a more suitable transport protocol.

### 10.4. Concluding There Is No Packet Loss Because Loopback Tests Pass

Loopback primarily verifies socket and application logic. Real networks also involve jitter, packet loss, duplication, reordering, fragmentation, firewalls/NAT, and congestion. Poor network behavior should be **deliberately simulated** or measured in dedicated environments, not left to flaky chance.

### 10.5. Believing `setReceiveBufferSize(128)` Drops or Truncates Every Larger Packet

`SO_RCVBUF` is an OS-dependent hint that often ignores exact requested sizes and is not equivalent to `new byte[128]` in a `DatagramPacket`. Tests expecting "sending 129 bytes is guaranteed to drop" are unreliable. To test **repeatable truncation**, use an actually small `DatagramPacket` or `ByteBuffer`; to test **queue overflow**, use an observed load test with documented machine conditions.

### 10.6. Checking Only Payload While Ignoring Source and ID

An application can receive a reply from an earlier request or a different sender. For UDP request/response flows, verify request ID, peer address/port, and authentication per system requirements. Under timeout and retry, handle duplicate or late ACKs so stale packets are not mistakenly treated as success.

## 11. Self-Check Exercises

**Exercise 1.** `setSoTimeout(300)` is set and `receive` throws `SocketTimeoutException`. What conclusion is valid?

**Answer:** No datagram reached that socket within the wait window; the socket remains usable if not closed. You cannot conclude whether the request was lost or the server received it.

**Exercise 2.** Server receives `REQ:9` and finishes processing, but the ACK is lost. Client retries `REQ:9`. Why is a request ID required?

**Answer:** The server can recognize an already-processed request and avoid executing side effects twice; the client uses the ID to accept only the ACK matching its active request.

**Exercise 3.** Client sends 10 bytes, and receiver passes `DatagramPacket(new byte[6], 6)` and succeeds. Can it call `receive` a second time to get the remaining four bytes?

**Answer:** No. The first datagram was truncated and the four excess bytes were discarded, not queued as another datagram.

**Exercise 4.** A test calls `setReceiveBufferSize(512)` yet `getReceiveBufferSize()` returns 2304. Does the test prove Java is broken?

**Answer:** No. `SO_RCVBUF` is a hint that the OS may adjust. Do not assert exact 512; observe the actual value, and when measuring loss, document the OS and load conditions.

**Exercise 5.** Loopback tests show zero packet loss after 1,000 sends. Can retry code be deleted?

**Answer:** No. UDP does not guarantee delivery. Loopback tests do not cover real network paths and servers; timeout/retry/dedup strategies remain necessary per application requirements.

**Exercise 6.** On a socket with a 1024-byte receive buffer, the program receives using `new DatagramPacket(new byte[4], 4)`. What happens when an 8-byte datagram is sent?

**Answer:** If the datagram arrives, the receive API copies at most four bytes into the `DatagramPacket`. A 1024-byte `SO_RCVBUF` does not expand the Java byte array.

## 12. Project Application Checklist

1. Define the **protocol contract**: maximum byte size, request ID, response ID, ordering, retry policy, idempotency, and security.
2. Set a **positive timeout** for blocking `receive`; every failure path must terminate.
3. Validate **peer address/port** and use ephemeral ports in local tests.
4. Separate **receive packet capacity** from **SO_RCVBUF**; measure actual socket buffer sizes when analyzing throughput.
5. Inspect **`getLength()` and byte offset** before decoding; never assume the data array contains only the message.
6. Separately test **timeouts, deliberate drops, delayed ACKs, duplicates, reordering, and packet truncation**.
7. Run smoke tests on the deployment runtime and network environment; monitor timeouts, retries, loss, and latency.
8. Keep tests reproducible: deterministic inputs, deliberate fault injection, and no reliance on chance over the Internet.

## 13. Key Takeaways

- **`DatagramSocket.setSoTimeout`** bounds waiting in `receive`; expiry throws `SocketTimeoutException` without closing the socket.
- **UDP does not guarantee delivery, ordering, or deduplication**; request IDs, bounded retries, and idempotency belong to the application protocol when reliability is required.
- **Small `DatagramPacket` buffers** cause **payload truncation** of a single datagram; truncated bytes cannot be recovered on a later `receive`.
- **Small `SO_RCVBUF`** relates to OS datagram queuing and is a platform-dependent hint with no uniform drop behavior across OSes.
- **Effective packet-loss testing** uses deliberate fault injection, asserts observable state, and runs in controlled network environments.

### Official Documentation (Current Applicable APIs)

- [Java SE 25 — `DatagramSocket`: `send`, `receive`, `setSoTimeout`, `SO_RCVBUF`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/net/DatagramSocket.html)
- [Java SE 25 — `DatagramPacket`: buffer, offset, length](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/net/DatagramPacket.html)
- [Java SE 25 — `SocketTimeoutException`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/net/SocketTimeoutException.html)
- [Java SE 25 — `DatagramChannel`: UDP receive via `ByteBuffer` and non-blocking mode](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/channels/DatagramChannel.html)
- [Java SE 25 — `StandardSocketOptions`: `SO_RCVBUF` / `SO_SNDBUF`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/net/StandardSocketOptions.html)
