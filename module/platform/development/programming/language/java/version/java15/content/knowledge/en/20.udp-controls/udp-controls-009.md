# Testing packet loss, duplicates, wrong peer, and empty payloads — UDP Controls (Java 15+)

## 1. Objectives

An application using **UDP (User Datagram Protocol)** must handle non-ideal transport conditions. In Java, `DatagramSocket` sends/receives individual `DatagramPacket`s, yet UDP itself **does not guarantee delivery, does not guarantee order, does not deduplicate duplicates, and does not authenticate sender identity**.

Under the **UDP Controls** topic, four essential test scenarios are:

1. **Packet loss:** a message fails to reach the receiver within the expected time.
2. **Duplicate:** a message or message ID appears multiple times.
3. **Wrong peer (wrong source endpoint):** a datagram arrives from an IP or source port violating policy.
4. **Empty payload (zero-length payload):** the receiver receives a **real datagram** whose payload length is 0 bytes.

This lesson builds a **fault-injection test** that runs live on UDP loopback. It deliberately creates all four conditions instead of hoping the local network happens to drop or duplicate a packet. The application must classify outcomes accurately, avoid erroneous side effects, never hang tests indefinitely, and never confuse an empty UDP datagram with EOF.

**Java scope:** the example compiles with `javac --release 17` and runs on JDK 17+. The `java.net.DatagramSocket`, `java.net.DatagramPacket`, `SocketTimeoutException`, and `try-with-resources` APIs remain standard in modern Java and fit well for studying the Java 15 module. This lesson does not rely on legacy APIs.

## 2. Table distinguishing the four faults

| Case | How the condition is created | Signal to observe | Application decision |
| --- | --- | --- | --- |
| Packet loss | Relay receives `id=1` and **does not forward** | Receiver gets no packet within timeout, raising `SocketTimeoutException` | Wait/retry/expire per protocol; do not assume the packet was processed |
| Duplicate | Relay forwards `id=2` **twice** | Two `receive` calls return packets with the same ID | Process message ID the first time only; report `DUPLICATE` afterward |
| Wrong peer | Another socket with a different source port sends to receiver | `packet.getPort()` differs from the allowed relay port | Reject or discard packet before processing payload |
| Empty payload | Relay sends `new byte[0]` | `receive` returns, `packet.getLength() == 0` | Classify `EMPTY`; protocol decides whether valid or not |

**Model boundaries:** "Drop" in this lesson is an **intentional action in the test relay**, not proof that the OS or Internet dropped a packet. "Wrong peer" is created using a **different source port on loopback**, not IP spoofing techniques. These boundaries keep the demo verifiable while avoiding false claims about UDP guarantees.

## 3. How DatagramSocket and DatagramPacket work

### 3.1. Sending a packet

Illustrative snippet inside a method with proper imports, `sender`, `host`, `port`, and `IOException` handling:

```java
byte[] payload = "id=2".getBytes(StandardCharsets.UTF_8);
DatagramPacket outbound = new DatagramPacket(
        payload, payload.length, host, port);
sender.send(outbound);
```

`send` transmits a datagram via the socket. Calling `send` **does not prove** the packet reached the receiver, was processed by the application, or was persisted to a database. If application-layer confirmation is needed, design **ACK/responses**, message IDs, timeouts, and retries in your protocol.

### 3.2. Receiving a packet properly

```java
byte[] buffer = new byte[128];
DatagramPacket inbound = new DatagramPacket(buffer, buffer.length);
receiver.receive(inbound);

InetAddress address = inbound.getAddress();
int sourcePort = inbound.getPort();
int bytesReceived = inbound.getLength();
String message = new String(inbound.getData(),
        inbound.getOffset(), inbound.getLength(), StandardCharsets.UTF_8);
```

Key fields:

- `getData()`: the backing buffer array, **not an array trimmed to valid payload**.
- `getOffset()`: index of the first valid byte.
- `getLength()`: actual received payload length.
- `getAddress()`: source IP of the received datagram.
- `getPort()`: **source port** of the received datagram, not the receiver's local port.
- `receiver.getLocalPort()`: the local port to which the receiver is bound.

If the buffer has 128 bytes and the packet is only 4 bytes long, `new String(inbound.getData())` will not accurately reflect the message. Always decode within **offset/length bounds**, and define encoding in the protocol (e.g., UTF-8).

### 3.3. Receiving with no data and timeouts

```java
receiver.setSoTimeout(500);
try {
    receiver.receive(inbound);
} catch (SocketTimeoutException ex) {
    // No datagram received within the 500 ms wait window.
}
```

`setSoTimeout` sets the **`receive` wait limit** without changing UDP's reliability properties. A positive timeout causes `receive` to throw `SocketTimeoutException` if no packet arrives before the deadline; **the socket remains valid** for later use. A timeout of 0 means wait indefinitely under this mechanism.

**Timeout is not absolute proof of network packet loss:** it can also result from sending to the wrong port, the sender never sending, delays, peer filtering, or test-runner issues. In the demo, the relay provides independent evidence that the packet reached the relay and was deliberately dropped.

## 4. Designing the loopback fault-injection test

The test uses four sockets opened via `new DatagramSocket(0, InetAddress.getLoopbackAddress())`: `0` lets the OS pick an available local port.

```text
  client                 relay                 receiver
    |                      |                       |
    |---- id=1 ----------> |                       |
    |                      X DROP                  | --TIMEOUT
    |                      |                       |
    |---- id=2 ----------> |                       |
    |                      |----- id=2 ----------> | --ACCEPTED
    |                      |----- id=2 ----------> | --DUPLICATE
    |                      |                       |
wrongPeer ----------------------- id=3 ----------> | --WRONG_PEER
    |                      |                       |
    |                      |----- 0 bytes -------> | --EMPTY
```

- **client:** feeds message IDs into the relay.
- **relay:** receives packets from client and can deliberately drop or resend multiple times; the relay is the source the receiver expects.
- **receiver:** does not call `connect`, manually checks source IP/port and message ID.
- **wrongPeer:** another socket with its own source port, sending straight to receiver to test peer filtering.

This test **does not** generate "natural" IP network faults. It controls packet flow at the application layer for repeatable results. Real network testing (latency, congestion, NAT, firewalls...) requires a dedicated environment with appropriate network impairments.

## 5. Complete, standalone Java 17+ program

Create the file **`UdpFaultInjectionDemo.java`**:

```java
import java.io.IOException;
import java.net.DatagramPacket;
import java.net.DatagramSocket;
import java.net.InetAddress;
import java.net.SocketTimeoutException;
import java.nio.charset.StandardCharsets;
import java.util.HashSet;
import java.util.Set;

public class UdpFaultInjectionDemo {
    static void send(DatagramSocket source, DatagramSocket dest,
                     InetAddress host, String message) throws IOException {
        byte[] bytes = message.getBytes(StandardCharsets.UTF_8);
        sendBytes(source, dest, host, bytes);
    }

    static void sendBytes(DatagramSocket source, DatagramSocket dest,
                          InetAddress host, byte[] bytes) throws IOException {
        source.send(new DatagramPacket(
                bytes, bytes.length, host, dest.getLocalPort()));
    }

    static DatagramPacket receive(DatagramSocket socket) throws IOException {
        byte[] buffer = new byte[128];
        DatagramPacket packet = new DatagramPacket(buffer, buffer.length);
        socket.receive(packet);
        return packet;
    }

    static String content(DatagramPacket packet) {
        return new String(packet.getData(), packet.getOffset(),
                packet.getLength(), StandardCharsets.UTF_8);
    }

    static String classify(DatagramPacket packet, InetAddress trustedAddress,
                           int trustedPort, Set<String> seenIds) {
        if (!packet.getAddress().equals(trustedAddress)
                || packet.getPort() != trustedPort) {
            return "WRONG_PEER";
        }
        if (packet.getLength() == 0) {
            return "EMPTY";
        }
        String value = content(packet);
        if (!value.startsWith("id=")) {
            return "MALFORMED";
        }
        return seenIds.add(value) ? "ACCEPTED" : "DUPLICATE";
    }

    public static void main(String[] args) throws Exception {
        InetAddress loopback = InetAddress.getLoopbackAddress();
        try (DatagramSocket client = new DatagramSocket(0, loopback);
             DatagramSocket relay = new DatagramSocket(0, loopback);
             DatagramSocket receiver = new DatagramSocket(0, loopback);
             DatagramSocket wrongPeer = new DatagramSocket(0, loopback)) {

            relay.setSoTimeout(2_000);
            receiver.setSoTimeout(500);
            Set<String> seen = new HashSet<>();

            send(client, relay, loopback, "id=1");
            DatagramPacket dropped = receive(relay);
            if (!"id=1".equals(content(dropped))) {
                throw new IllegalStateException("Unexpected relay input");
            }
            System.out.println("relayDrop=id=1");
            try {
                receive(receiver); // Relay intentionally did not forward id=1.
                throw new AssertionError("Unexpected packet");
            } catch (SocketTimeoutException expected) {
                System.out.println("lossDetected=TIMEOUT");
            }

            send(client, relay, loopback, "id=2");
            DatagramPacket incoming = receive(relay);
            byte[] forwarded = content(incoming).getBytes(StandardCharsets.UTF_8);
            sendBytes(relay, receiver, loopback, forwarded);
            sendBytes(relay, receiver, loopback, forwarded); // Inject duplicate.
            System.out.println("duplicateFirst=" + classify(
                    receive(receiver), loopback, relay.getLocalPort(), seen));
            System.out.println("duplicateSecond=" + classify(
                    receive(receiver), loopback, relay.getLocalPort(), seen));

            send(wrongPeer, receiver, loopback, "id=3");
            System.out.println("wrongPeer=" + classify(
                    receive(receiver), loopback, relay.getLocalPort(), seen));

            sendBytes(relay, receiver, loopback, new byte[0]);
            DatagramPacket emptyPacket = receive(receiver);
            System.out.println("emptyLength=" + emptyPacket.getLength());
            System.out.println("emptyVerdict=" + classify(
                    emptyPacket, loopback, relay.getLocalPort(), seen));
            System.out.println("acceptedUnique=" + seen.size());
        }
    }
}
```

Command to run on **JDK 17 or newer**:

```bash
javac --release 17 UdpFaultInjectionDemo.java
java UdpFaultInjectionDemo
```

**Exact stdout** verified with `javac --release 17` and JDK 24:

```text
relayDrop=id=1
lossDetected=TIMEOUT
duplicateFirst=ACCEPTED
duplicateSecond=DUPLICATE
wrongPeer=WRONG_PEER
emptyLength=0
emptyVerdict=EMPTY
acceptedUnique=1
```

The test uses the loopback address and ephemeral ports, requiring no external UDP server. It needs an environment that permits opening local UDP sockets. Each socket is closed automatically by `try-with-resources` even if code throws an exception. The 500/2,000 ms wait times are **test settings**, not general Java limits.

### 5.1. Why is loss reported as TIMEOUT?

The relay actually received packet `id=1`, verified its content, and intentionally did not forward it. When the receiver waits 500 ms without seeing a datagram, `SocketTimeoutException` occurs and is reported as `lossDetected=TIMEOUT`.

Thus we know for certain **the test injected a drop at the relay**. Seeing `SocketTimeoutException` alone without an injection event cannot prove a real network dropped the packet or pinpoint where it failed.

### 5.2. Why is one packet ACCEPTED and the copy marked DUPLICATE?

The relay forwarded the same payload `id=2` twice. The receiver tracks already-processed IDs in a `Set<String>`:

```java
return seenIds.add(value) ? "ACCEPTED" : "DUPLICATE";
```

`Set.add` returns `true` when the ID is not yet present and `false` when it already exists. The two receives of `id=2` therefore produce different verdicts; `acceptedUnique=1`.

`HashSet` here only illustrates **ID tracking and duplicate classification**. It is not a production anti-replay filter: production also needs ID scoping by authenticated peer, TTL, memory bounds, concurrency handling, durable storage for critical actions, and atomicity between recording the ID and executing side effects.

### 5.3. Why is wrongPeer rejected?

`wrongPeer` and `relay` share the loopback address yet have different **source ports**. The `classify` function checks:

```java
if (!packet.getAddress().equals(trustedAddress)
        || packet.getPort() != trustedPort) {
    return "WRONG_PEER";
}
```

Datagram `id=3` from the other socket does not match the relay's port, so it is classified `WRONG_PEER` and does not increment the accepted message ID set.

This is a **matching IP, wrong port** test, not IP spoofing. Source IP/port only enforce endpoint filtering policy; **they do not cryptographically authenticate identity**.

### 5.4. Why does a 0-byte datagram differ from timeout?

The relay sent `new byte[0]`. The receiver's `receive` call **returns normally** with `getLength() == 0`, printing `emptyLength=0`, `emptyVerdict=EMPTY`.

This differs completely from the loss branch: when no packet arrives, `receive` waits and throws `SocketTimeoutException`; when an **empty packet** arrives, it is still a datagram arrival event. UDP has no EOF like `InputStream.read()` on a byte stream. The application must decide whether empty packets are allowed, treated as heartbeats, or rejected for missing header/payload.

## 6. Testing loss deterministically rather than relying on luck

### 6.1. Faults must be injected intentionally

A test that merely sends UDP over loopback hoping for "occasional packet loss" does not reliably exercise error paths. Instead:

- **Relay/proxy:** receives packets and drops, delays, reorders, or duplicates them according to a deterministic script.
- **Fake transport in unit tests:** decouples protocol logic from sockets; the fake can yield `TIMEOUT`, `DUPLICATE`, or messages on a simulated schedule.
- **OS/test-environment network impairment:** introduces controlled loss, jitter, delay, and reordering in an authorized test network for integration/performance testing.
- **Controllable clock/scheduler:** when testing retry/deadline state machines, avoid over-relying on `Thread.sleep`.

Every test must know **what fault was injected** and **how the receiver/application reacted**. An unexpected timeout in a happy-path test must fail the test; never "fix" test flakiness by silently ignoring errors.

### 6.2. Timeout does not conclusively mean a packet was lost on the wire

A timeout can occur from not sending, sending to the wrong address/port, late arrival, peer filtering dropping the packet, another thread reading it, or system overload. Hence, `SocketTimeoutException` only means **no datagram was received within the wait window**.

If the protocol retries, separately test **total deadline, max retry count, backoff, and cancellation** policies. Do not retry infinitely at high rate: UDP apps must respect congestion control and amplification risks.

### 6.3. Lost ACKs must also be tested

A trickier case is when **the server processed the message yet the ACK was dropped**. The client may retransmit the same message while the original action already succeeded. Therefore, loss testing must cover not only client-to-server drops, but also **lost ACKs/responses** and whether retries trigger duplicate side effects.

For example, a "reservation" request with `requestId=42` must be applied **once per the business contract**, even if the server receives multiple datagrams because the client missed the ACK. When testing this, assert transaction state, not only received packet counts.

## 7. Testing duplicates and idempotency

### 7.1. Do not use raw payloads as identifiers forever

The example uses the literal string `"id=2"` for readability. In real apps, an ID should be properly scoped such as `(authenticatedPeerId, requestId)`, preventing two distinct peers from colliding on the same number.

A deduplication filter should:

1. Parse message structure strictly, not merely `startsWith("id=")`.
2. Validate ID length, format, and scope.
3. Check whether the ID was already processed within a **time window or replay window**.
4. Ensure check + record + side effect execution are **atomic where needed**.
5. Define the duplicate response: ignore, return cached ACK/result, or reject per contract.
6. Detect **same ID with different payload** as a conflict, rather than treating it as a valid retry.

For systems needing state across restarts, an in-memory `HashSet` is insufficient. Transactional storage or an idempotency registry with TTL/cleanup may be needed depending on criticality.

### 7.2. Testing beyond two identical packets

| Test | Input | Expected behavior |
| --- | --- | --- |
| Duplicate same ID and same payload | Send `id=42` twice | Side effect happens at most once |
| Duplicate after timeout | Server processed first, client retries due to missed ACK | Operation is not repeated |
| Same ID, different payload | `id=42;amount=10`, then `id=42;amount=99` | Conflict detected / rejected per policy |
| Different peers using same ID | Same `requestId`, different peer/auth identities | Properly scoped, no collision |
| Duplicate after TTL | Re-send old ID after replay window expired | Explicitly defined protocol behavior |
| Two threads receiving same ID | Concurrent race on processing | Does not bypass check-then-act to double-apply side effects |

UDP does not automatically provide "exactly once". How a system handles duplicates depends on its specification and how IDs, transactions, and storage tie into business logic.

## 8. Testing wrong peer: source endpoint and security

### 8.1. What do `getAddress()` and `getPort()` actually tell you?

After receiving a datagram:

```java
InetAddress sourceAddress = packet.getAddress();
int sourcePort = packet.getPort();
```

These two values represent the **source endpoint** delivered with the datagram over UDP/IP. Do not confuse source port (`packet.getPort()`) with the receiver's local port (`receiver.getLocalPort()`).

If a protocol accepts packets only from one endpoint, test at least four cases: right IP + right port; right IP + wrong port; wrong IP + right port; and a peer changing address/port due to NAT rebinding according to whether policy allows it.

Not every application must pin a fixed source port: some protocols allow peer migration or NAT traversal. Those require an explicit **session/authentication policy** rather than checking only a constant port.

### 8.2. Does `DatagramSocket.connect` help filter peers?

Yes. `DatagramSocket.connect(remoteAddress, remotePort)` sets a default remote peer endpoint to send/receive exclusively with it; a "connected" UDP socket may discard packets from other sources before `receive` returns.

However:

- This is not a **TCP connection** with a handshake and delivery guarantees.
- This is **not cryptographic authentication** of the sender.
- Packets already in the receive buffer prior to `connect` may follow separate discard rules.
- When testing application-layer filtering, use an **unconnected** socket and inspect IP/port on `DatagramPacket` as shown in the demo.

Do not treat a successful `connect` as proof that the peer is actually online. Nor does `send` provide a UDP ACK.

### 8.3. Anti-spoofing requires more than address/port

On networks where spoofing is possible, checking `InetAddress` and port is **insufficient to verify identity**. If a protocol carries sensitive data, use proper authentication and anti-replay mechanisms, such as a UDP security protocol like DTLS or an audited design.

Do not take a public key or token out of an arbitrary datagram and trust it by default. In multi-client systems, peer identity must be bound to verified sessions/keys and checked permissions.

## 9. Empty payloads, buffer truncation, and packet reuse

### 9.1. Distinguishing zero-length, timeout, and close

| State | Typical Java behavior | Meaning |
| --- | --- | --- |
| 0-byte UDP packet | `receive` returns; `getLength() == 0` | A datagram arrived |
| No packet within wait window | `SocketTimeoutException` | No packet received before deadline |
| Socket closed while thread is in `receive` | `SocketException` | Endpoint closed or shutting down |

Do not use `getLength()==0` to infer a closed socket. Do not shut down the server upon receiving an empty heartbeat packet if the protocol permits it.

### 9.2. `getData().length` is not the received byte count

If the buffer is 128 bytes while the packet is 4 bytes, `getData().length == 128` whereas `getLength() == 4`. When parsing, use exact `getOffset()` and `getLength()`, avoiding trailing `0` bytes or stale buffer data.

### 9.3. Too-small buffers and truncation

`receive` uses the length allowance provided in `DatagramPacket`. If a datagram is longer than the receive length, its content may be **truncated**. The truncated tail **is not delivered in the next receive** like a stream fragment.

```java
DatagramPacket packet = new DatagramPacket(new byte[8], 8);
receiver.receive(packet); // Packets longer than 8 bytes may be truncated.
```

This is illustrative code inside a method handling `IOException`. A serious protocol should define size limits, provide ways to detect truncated packets or checksums/authentication where appropriate, and never accept a truncated message as a valid command.

### 9.4. Resetting length when reusing the same DatagramPacket

After a `receive(packet)` call, its length field changes to the received byte count. If reusing **the exact same object** next time, reset its length to buffer capacity before the next receive:

```java
DatagramPacket packet = new DatagramPacket(new byte[128], 128);
for (int i = 0; i < 2; i++) {
    packet.setLength(packet.getData().length);
    receiver.receive(packet);
    // Process only the range getOffset()..getOffset()+getLength().
}
```

A **0-byte** packet exposes this bug very easily: reusing a packet after `getLength()==0` without resetting leaves receive length at 0 and yields broken results on the next call. For that reason, the main example **allocates a new DatagramPacket for each receive**, which is simpler and avoids stale-buffer bugs.

## 10. Full test matrix to cover

| Case | How to inject or construct input | Key assertion |
| --- | --- | --- |
| UDP-01: valid | Authorized peer sends valid message | Accepted exactly once |
| UDP-02: loss | Relay receives and does not forward | Message not processed; timeout/deadline triggers |
| UDP-03: lost ACK | Server processes yet response is dropped | Client retries; server does not repeat side effect |
| UDP-04: duplicate | Relay forwards one ID twice | Second delivery marked duplicate |
| UDP-05: duplicate different payload | Same ID yet amount/resource changed | Rejected as conflict or handled per policy |
| UDP-06: wrong source port | Another socket on same IP sends packet | Peer filter detects it |
| UDP-07: wrong source IP | Different source in test network | Rejected if policy forbids |
| UDP-08: socket connect | Receiver connected to specific peer | Packets from other peers not delivered to app |
| UDP-09: zero payload | Send `new byte[0]` | `getLength()==0`, not confused with timeout |
| UDP-10: malformed packet | Missing ID/header or bad encoding | No side effect executed |
| UDP-11: truncated payload | Packet longer than buffer | Not silently accepted as valid data |
| UDP-12: buffer reuse | Short/empty packet first, longer packet second | Length reset, full packet read within bounds |
| UDP-13: reorder | Relay holds packet 1, forwards packet 2 first | Ordering policy handles properly |
| UDP-14: delay | Relay delays near deadline | Retry/timeout behaves properly without flakiness |
| UDP-15: shutdown | Close socket while receive is waiting | Receiver thread exits, resources closed |

The main exercise directly covers **UDP-02, UDP-04, UDP-06, UDP-09**. The remaining cases form a checklist for building a real test suite, not claims that the demo program tested all of them.

### 10.1. Test layering

- **Unit tests:** isolate parse/classify/dedup logic from sockets using controlled inputs and a fake clock; verify no duplicate side effects.
- **Integration tests:** use real `DatagramSocket`s on loopback with a relay injecting drops/duplicates/wrong ports/empty payloads as in this lesson.
- **Network/system tests:** use a dedicated environment with controlled loss, latency, jitter, reordering, and congestion to test performance and real OS/network behavior.

All tests must enforce finite timeouts, close sockets in `try-with-resources` or `finally`, and **fail when expected conditions are missing**. Never just print logs without assertions in production test automation.

## 11. Protocol design and retry handling tips

### 11.1. ACKs and deadlines

If an application needs processing confirmation, a simple protocol can send `requestId`, wait for `ACK(requestId)`, and retry after timeout. However:

- ACKs can be lost or delayed.
- Retries can produce duplicates if the server processed the first send.
- You need an overall deadline, backoff, and retry cap.
- The server needs idempotency/dedup, especially for non-idempotent commands.
- Payloads/ACKs must be authenticated if the network is untrusted.

**Do not** write `while (true) { send(); }` when ACKs are missing. That can cause congestion and DoS against the peer or network.

### 11.2. Message ID does not replace authentication

Using `id=123` helps distinguish duplicates, yet an untrusted peer can still send that ID. Where security is required, bind IDs to authenticated identities, block replays within a defined window, and bound memory.

### 11.3. Avoid confusing idempotency with "exactly once"

In-memory `Set` deduplication limits duplicate handling only while the server stays alive. If the server restarts, loses the Set, or runs multiple instances, an old ID can be processed again. If a problem genuinely needs "once" semantics for critical state changes, design transactions, persistent idempotency stores, or consensus/identity schemes per business needs.

## 12. Observability, logging, and security

When testing and operating UDP, separate two sets of metrics:

- **Injected faults:** relay intentionally dropped `id=1`, forwarded `id=2` twice, wrong-peer packet sent, 0-byte packet sent.
- **Observed behavior:** timeouts, accepted IDs, duplicate count, wrong-peer rejections, and empty-payload handling.

With only a timeout counter, you cannot infer the true network packet-drop rate. With only a `send` counter, you cannot infer how many packets the peer processed.

Safe logging should include sanitized correlation/message IDs, peer endpoint, payload size, processing status, and timestamps. Avoid logging raw payloads containing tokens, personal data, or sensitive key bytes.

**A security note:** UDP is frequently abused for source spoofing or amplification when a server sends large responses to unverified addresses. Public UDP listeners need rate limits, size caps, proper peer authentication, and must avoid sending oversized replies to small untrusted packets.

**Operational standard:** RFC 8085 provides current guidance on responsible UDP usage on the Internet, particularly application-layer congestion control, reliability, and network risks. The demo runs strictly on loopback and is not a production network congestion test.

## 13. Common errors

1. **Expecting loopback to drop packets on its own:** results are almost never reproducible; inject drops intentionally.
2. **Concluding the receiver processed a packet because `send` succeeded:** UDP offers no such guarantee.
3. **Concluding a packet was definitely dropped by the Internet upon timeout:** timeout only indicates no packet arrived before the deadline.
4. **Treating duplicates as fresh requests:** risks executing sensitive actions twice.
5. **Using an unbounded Set for permanent dedup:** leaks memory and fails across reboots/multiple instances.
6. **Checking only IP and ignoring source port when the protocol requires it:** accepts the wrong peer.
7. **Treating source endpoint as cryptographic authentication:** insufficient in environments permitting spoofing.
8. **Assuming `DatagramSocket.connect` creates a reliable TCP-like session:** UDP connect only binds/filters a peer.
9. **Treating packet length 0 as EOF/socket closed:** a zero-length UDP datagram is a real packet.
10. **Decoding all of `getData()` instead of `getOffset()/getLength()`:** pulls excess buffer bytes into the payload.
11. **Forgetting to reset `DatagramPacket.setLength()` on reuse:** subsequent packets may be truncated to the old length.
12. **Retrying infinitely on timeout:** creates duplicates and worsens congestion.
13. **Confusing relay-drop tests with measuring natural network loss:** distinguish fault injection from network impairment.
14. **Writing tests without timeouts:** can hang CI indefinitely when no packet arrives.
15. **Ignoring peer mismatches or malformed packets yet still running business logic:** breaks input validation boundaries.

## 14. Checklist before finishing a UDP test suite

- [ ] Dedicated tests for **packet loss, duplicates, wrong peer, and empty packets**?
- [ ] Loss/duplicates generated deterministically with proof of injection?
- [ ] Finite timeouts used without treating timeout as sole proof of root cause?
- [ ] Both source IP and source port checked when required by protocol?
- [ ] Peer authentication beyond address/port comparison if data requires protection?
- [ ] Message IDs and dedup bounded in time/memory with proper concurrency handling?
- [ ] No duplicate side effects when clients retry or ACKs are lost?
- [ ] Empty datagrams classified differently from timeouts/socket closure?
- [ ] All parsers use exact `getOffset()`, `getLength()`, and handle buffer truncation?
- [ ] If reusing `DatagramPacket`, receive length reset before every receive?
- [ ] Tests also cover malformed requests, reordered packets, delays, and invalid sources?
- [ ] Sockets closed properly in test lifecycle?
- [ ] Tests verified on JDK/OS/network matching the deployment target?

**Conclusion:** UDP does not handle reliability or peer identity automatically. A solid test must **inject faults in a controlled way** and verify application behavior. The Java 17+ demo illustrates a relay dropping one packet, forwarding one packet twice, a packet from a different source port, and a 0-byte datagram. The receiver distinguishes `TIMEOUT`, `DUPLICATE`, `WRONG_PEER`, `EMPTY`, and marks `ACCEPTED` only for valid, unseen message IDs.

## Official documentation and valid standards

- [Oracle Java SE 27 — DatagramSocket](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/net/DatagramSocket.html): `send()`, `receive()`, `setSoTimeout()`, `connect()`, `close()`, datagram receive and timeout behavior.
- [Oracle Java SE 27 — DatagramPacket](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/net/DatagramPacket.html): `getData()`, `getOffset()`, `getLength()`, `setLength()`, `getAddress()`, `getPort()`.
- [Oracle Java SE 27 — SocketTimeoutException](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/net/SocketTimeoutException.html): exception thrown when a receive wait exceeds timeout.
- [Oracle Java SE 27 — InetAddress](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/net/InetAddress.html): loopback address via `getLoopbackAddress()`.
- [RFC 768 — User Datagram Protocol](https://www.rfc-editor.org/rfc/rfc768): UDP header, source/destination ports, length, and payload.
- [RFC 8085 — UDP Usage Guidelines](https://www.rfc-editor.org/rfc/rfc8085): application-layer reliability/congestion/control and current UDP usage guidelines.

This lesson uses only knowledge still applicable in modern Java; it avoids obsolete legacy methods or assuming UDP guarantees delivery, ordering, or source authentication.