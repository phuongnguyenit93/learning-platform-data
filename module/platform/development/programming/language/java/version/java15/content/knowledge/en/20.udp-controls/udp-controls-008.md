# Application timeouts, sequence numbers, and acknowledgments when a UDP protocol needs them — Java 15+

## 1. Objectives

UDP provides a mechanism to send and receive **independent datagrams**, without automatically guaranteeing delivery, ordered arrival, or at-most-once arrival. A successful `DatagramSocket.send(...)` **is not** an acknowledgment from the receiving application. Likewise, a `DatagramSocket.receive(...)` timing out **does not mean** the server never processed the request: the request packet, the ACK packet, or both may have been lost or delayed.

If business logic needs to know the outcome of an exchange, an application protocol running over UDP may need to define:
- **Per-receive timeout**, **overall task deadline**, and a cap on send attempts.
- **Sequence number / request ID** to correlate ACKs with the right request, detect duplicates, and discard stale replies.
- **ACK (acknowledgment)** with an agreed semantic: received, queued, processed, or durably committed?
- **Bounded retries, backoff, and congestion control**, rather than blasting retries continuously during network congestion.
- **Idempotency/deduplication** when a request can be received multiple times.

This knowledge remains applicable in modern Java. The lesson uses `java.net.DatagramSocket`, `DatagramPacket`, `SocketTimeoutException`, `System.nanoTime()`, and `ByteBuffer`, all supported in Java 15. When standard reliable connections suffice, prefer established protocols such as TCP/TLS, HTTP, or QUIC as appropriate; **not every UDP application needs custom ACKs and retries**.

After this lesson, you will be able to explain why a timeout represents an **unknown outcome**, identify the proper role of request IDs, validate ACKs, avoid duplicate side effects, and run a Java 15 example that **intentionally drops the first ACK** to observe retransmission.

## 2. Two milestones to distinguish: UDP sent vs. application acknowledged

Consider a client sending a `SET:42` request wanting the server to update state. Ideal sequence:

```text
Client                                   Server
  |                                        |
  | --- DATA(seq=42, body="SET:42") ---->  |
  |                                        |  Validate
  |                                        |  Apply operation once
  | <----------- ACK(seq=42) ------------  |
  |                                        |
Client reports result according to ACK contract
```

Yet these sequences can also easily happen:

| Situation | What the client observes | Actual server state |
| --- | --- | --- |
| DATA lost on the wire | Waits for ACK until timeout | Never received the request |
| DATA arrived; ACK lost | Waits for ACK until timeout | **May have already processed successfully** |
| DATA arrived; server slow to process | Timeout before ACK | May still be processing |
| ACK arrives late after client retried | May receive ACK from first attempt | May have processed once or multiple times without dedup |
| DATA duplicated by retry | Server receives same request multiple times | Must avoid applying business effect multiple times |
| Spoofed or stale ACK | Client could mistakenly report success | Not guaranteed a valid server acknowledged it |

Therefore, **a timeout does not mean failure**, nor **does it mean success**. It only tells the caller **no valid response was observed within the wait window**. Never automatically record "payment failed" or "payment succeeded" solely from a UDP timeout.

A system requiring definitive outcomes must rely on a clear business contract, such as querying transaction status by request ID, ACKing after durable commit, or reconciliation mechanisms. Those choices go beyond what `DatagramPacket` provides out of the box.

## 3. Socket timeout is not an application deadline

### 3.1. `setSoTimeout` applies to one blocking receive call

In Java, you can set a receive timeout:

```java
try (DatagramSocket socket = new DatagramSocket()) {
    socket.setSoTimeout(1000); // milliseconds, applies to receive().
    DatagramPacket packet = new DatagramPacket(new byte[1200], 1200);
    try {
        socket.receive(packet);
        // Process only after validating packet.
    } catch (java.net.SocketTimeoutException timeout) {
        // No matching datagram received within this 1000 ms wait.
    }
}
```

This is an example inside a method with `import java.net.*` and I/O exception handling. `receive()` returns when a datagram arrives; `setSoTimeout(0)` means **unlimited wait time under this option**. On timeout, `SocketTimeoutException` is thrown, yet **the socket remains valid** to keep receiving. A socket timeout neither cancels the sent request nor rolls back server work.

**Do not confuse `setSoTimeout` with a full business deadline.** If an application keeps calling `receive()` with a 1-second timeout in an unbounded loop, each wrong datagram, error, or retry starts a new wait window. The overall task could still run indefinitely.

### 3.2. Overall task deadline using `System.nanoTime()`

An **application deadline** establishes a hard end time for the **entire operation**, covering multiple sends, waits, ACK validation, and backoff delays.

Appropriate timing pattern:

```java
long deadlineNanos =
        System.nanoTime() + java.util.concurrent.TimeUnit.SECONDS.toNanos(4);

long remainingNanos = deadlineNanos - System.nanoTime();
if (remainingNanos <= 0) {
    throw new IllegalStateException("Application deadline expired");
}
```

Use **monotonic elapsed time differences** from `System.nanoTime()`, not `System.currentTimeMillis()` for internal waits, because wall-clock time can jump. Absolute `nanoTime()` values have no calendar timestamp meaning and must not be sent across machines for comparison.

When using a blocking `receive`, cap the current timeout to the **remaining time budget**, and re-check the deadline after processing data. Because the socket option uses milliseconds, handle rounding sensibly (e.g., minimum 1 ms) and avoid overshooting the deadline significantly. If your library or I/O layer supports deadlines natively, prefer that over mutating timeouts on a socket shared across threads.

### 3.3. Distinguishing three bounds

| Bound | Meaning | Illustrative example |
| --- | --- | --- |
| Per-receive timeout | Max time one `receive` call may wait | `socket.setSoTimeout(400)` |
| Per-attempt retry timer / RTO | Wait for one attempt's reply before considering retransmission | Start from RTT estimate or a policy level |
| Overall application deadline | Hard end for the entire request across all retries | Max 4 seconds in the test example |
| Max attempts | Cap on total DATA transmissions | Max 2 attempts in the example |
| Retry/backoff policy | Spreads retransmission timing, reduces load under congestion | Increasing RTO, jitter, rate limit |

**400 ms in the Section 9 program is only for loopback testing** and intentionally simulates a dropped ACK. It is **not a recommended Internet timeout**. RFC 8085 advises that retrying UDP applications account for RTT and congestion; when lacking an RTT estimate and using a fixed initial timeout, roughly 1 second is a common recommendation in that document, paired with exponential backoff and appropriate rate limits.

## 4. What are sequence numbers and request IDs used for?

An ACK containing only `"OK"` is ambiguous if a client has multiple requests in flight. An ACK packet should carry enough information to **correlate with the exact request**.

Application-level message example:

```text
Request:
  version = 1
  type = DATA
  session = <session-id>
  sequence = 42
  payload = SET:42

ACK:
  version = 1
  type = ACK
  session = <same-session-id>
  sequence = 42
  status = ACCEPTED / COMMITTED / FAILED (explicitly defined)
```

**Distinguishing ordering and identity:**

- **Sequence number** represents a message's logical order within a session, useful for detecting duplicates, discarding stale ACKs, reordering, or tracking outstanding requests.
- **Request ID** identifies a specific business operation. Retransmissions of the same operation must **keep the same ID** so the server can deduplicate.
- **Session ID / client identity** isolates sequence spaces across sessions and clients. Using a shared `42` across all clients is insufficient.
- **ACK correlation** must at minimum verify version/type, ID/sequence, session, and expected endpoint; security-sensitive apps must also cryptographically authenticate the ACK source.
- **Sequence wrap-around** occurs with finite counters, e.g., 32-bit. Do not blindly compare with signed `a > b` across wrap boundaries; use modular arithmetic ordering and epochs/sessions, or wide IDs with clear lifetimes.

The lab example sends **one operation, one client, and one server**, so it illustrates concisely with `long SEQUENCE=42`; this is **not a full production protocol format**. Multi-client systems need at least an identifying key like `(authenticatedClient, session, requestId)`, not merely a sequence number.

### Retransmissions must reuse the same ID

```text
Send 1:      DATA(session=S, seq=42, payload=SET:42)
Timeout
Send 2:      DATA(session=S, seq=42, payload=SET:42)  <-- SAME ID

New request: DATA(session=S, seq=43, payload=SET:99)  <-- NEW ID
```

If a retry uses a new sequence number, the server may treat it as **a brand-new operation** and execute it again. If the payload changes while the ID stays the same, the server should reject a conflict or enforce an explicit immutability contract rather than silently overwriting the old request with the new one.

Do not assume having a sequence number authenticates packets: an attacker can guess/observe and forge ACKs if the protocol lacks authentication keys or a protected channel.

## 5. What does an ACK confirm?

An "ACK" is meaningful only when both sides share **the condition for generating the ACK**:

| ACK contract | Server sends ACK when | Client may infer |
| --- | --- | --- |
| RECEIVED | Datagram reached the parser in memory | Server got the packet, **not necessarily processed** |
| ACCEPTED / QUEUED | Request accepted into a queue | Task admitted, may not be finished yet |
| PROCESSED | Operation executed in-process | Server processed per definition, possibly not durably saved |
| COMMITTED | Result and dedup state durably persisted | Stronger basis to state the operation committed |
| FAILED / REJECTED | Rejected after validation/authorization | Needs clear error codes and retry policy |

Sending an ACK before state is durably saved can lead to "client believes it succeeded while server crashed and lost data". ACKing after commit improves that, though duplicate handling and recovery must still be defined.

**ACKs can be lost.** When the client gets no ACK, it may resend the same request. That is why the server must pair **recording ID → result** with business execution, ideally within the same transaction if duplicate effects must be prevented.

**ACKs do not authenticate identity.** Checking source IP/port only verifies the expected endpoint; it does not prevent spoofing on all networks. If an ACK can trigger sensitive actions, use MAC, AEAD, DTLS, or an equivalent authenticated protocol.

## 6. Bounded sending flow: request, wait, retransmit, and stop

A simple state machine when a protocol truly requires ACKs:

```text
START
  |
  v
Check overall deadline / max attempts
  |
  v
Send DATA with same (session, request-id)
  |
  v
Wait for ACK within attempt RTO and remaining deadline
  |
  +---- valid matching, authenticated ACK ----> DONE
  |
  +---- unrelated/old/malformed ACK ----------> discard; continue waiting
  |
  +---- timeout ------------------------------> backoff, reduce sending rate
  |                                               |
  |                                               +--> if budget remains, retry
  |
  +---- deadline/attempt limit exhausted ------> UNKNOWN RESULT
                                                  reconcile/query later
```

When designing an actual loop:
1. Enforce an **overall deadline**; never let a request run forever.
2. Enforce **max attempts**, capping total DATA datagrams transmitted.
3. Base timeouts on RTT estimates or reasonable network configuration.
4. Implement retry backoff (usually exponential), jitter across multiple clients, and congestion control per RFC 8085.
5. Do not trigger tight retries upon receiving a mismatched datagram; invalid ACKs must be discarded without resetting budgets.
6. When budget runs out without a valid ACK, return **UNKNOWN / NOT CONFIRMED**, rather than assuming FAILED.
7. Sensitive operations need **status reconciliation** by request ID, or waiting for server-pushed outcome notifications.

**Do not try to build general-purpose reliable UDP with a single loop**. Production protocols need multi-request management, congestion control, ACK-loss handling, duplicate/replay defense, restarts, security, and sometimes fragmentation; consider QUIC or existing reliable transports.

## 7. Server must detect duplicates and bound side effects

Suppose a request increases a balance by 100 units. If the server re-executes the same request after ACK loss, the balance might increase **twice**. Two common strategies:

### 7.1. Idempotent operations

A command like `SET balance=42` can be idempotent if re-executing the same payload yields the same result, other conditions unchanged. Conversely, `INCREMENT balance BY 42` is generally **not idempotent**.

Yet **idempotency alone does not solve everything**: logs, emails, side effects, timestamps, or state versions might still change on re-execution. And assignment operations can arrive out of order relative to other requests without version/order control.

### 7.2. Deduplication by request ID

The server maintains a registry, e.g.:

```text
Key:   (authenticated-client, session, request-id)
Value: payload-hash, state(IN_PROGRESS/COMMITTED/FAILED), result/ACK
```

Upon receiving a request:
- **Unseen ID:** validate; execute business logic; save result; send ACK per contract.
- **ID already COMMITTED, identical payload:** **do not apply again**, return the previously recorded ACK/result.
- **ID currently IN_PROGRESS:** do not run concurrently again; wait, record status, or send a provisional reply per contract.
- **Existing ID with different payload:** reject as conflict rather than treating it as a valid retry.
- **Expired / out-of-replay-window request:** apply session policy and return clear errors.

In multi-instance systems, an in-memory cache on one server **does not guarantee dedup across crashes or when requests route to another instance**. If business logic requires at-most-once effect across restarts/failover, use durable dedup keys, transactions/unique constraints, and proper side-effect management. Do not claim "exactly once" merely because you have sequence numbers and ACKs.

**Keep the registry bounded:** TTL, maximum capacity, per-client quotas, in-flight limits, and cleanup policies. If old IDs can be reused after TTL, enforce session/epoch rules so replays are not misaccepted.

## 8. Sample datagram format in Java 15

The program in Section 9 uses a minimal frame:

| Byte offset | Field | Size | Meaning |
| ---: | --- | ---: | --- |
| 0 | `version` | 1 | Value 1 |
| 1 | `type` | 1 | 1 = REQUEST, 2 = ACK |
| 2..9 | `sequence` | 8 | `long`, big-endian |
| 10.. | `payload` | 0..N | Request carries ASCII bytes `"SET:42"`; ACK has no payload |

For requests:
- 10-byte header + 6 ASCII bytes of `"SET:42"` = **16 bytes**.
- ACK is only 10 bytes.
- `InetAddress` and port are already available from `DatagramPacket`: no need to encode remote IP/port inside the payload to send the ACK back.

Java `ByteBuffer` defaults to big-endian; we use `putLong()` and `getLong()` in the same byte order. For cross-language protocols, **byte order must be explicitly specified**. On receive, use `packet.getData()`, `getOffset()`, and `getLength()`, never reading the whole backing buffer.

**This is only a demo**: no session ID, client identity, authentication tag, anti-replay, or status code. Real implementations must define those before carrying sensitive data.

## 9. Complete program: first ACK dropped, retry, and dedup

The program runs on **loopback**, using two `DatagramSocket`s in one process and a server thread. The server **intentionally omits sending the ACK for the first datagram** even though it received the request. The client waits until timeout and retransmits the **same sequence**; the server detects the duplicate and does not apply it a second time, finally returning the ACK.

This simulation yields deterministic, verifiable stdout **without trying to force real network packet loss** or needing external network tools or firewalls. The retry count and 400 ms interval are chosen **solely for local testing**, not Internet tuning.

Save with the exact filename **`UdpAckRetryDemo.java`**:

```java
import java.net.DatagramPacket;
import java.net.DatagramSocket;
import java.net.InetAddress;
import java.net.SocketTimeoutException;
import java.nio.ByteBuffer;
import java.nio.charset.StandardCharsets;
import java.util.Arrays;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.concurrent.atomic.AtomicReference;

public final class UdpAckRetryDemo {
    private static final byte VERSION = 1;
    private static final byte REQUEST = 1;
    private static final byte ACK = 2;
    private static final long SEQUENCE = 42L;
    private static final byte[] BODY =
            "SET:42".getBytes(StandardCharsets.US_ASCII);
    private static final int HEADER_SIZE = 10;

    public static void main(String[] args) throws Exception {
        InetAddress loopback = InetAddress.getLoopbackAddress();
        AtomicBoolean processed = new AtomicBoolean();
        AtomicInteger applied = new AtomicInteger();
        AtomicInteger duplicates = new AtomicInteger();
        AtomicReference<Throwable> serverError = new AtomicReference<>();

        try (DatagramSocket server = new DatagramSocket(0, loopback);
             DatagramSocket client = new DatagramSocket(0, loopback)) {
            server.setSoTimeout(5000);
            final int serverPort = server.getLocalPort();

            Thread receiver = new Thread(() -> {
                try {
                    for (int n = 0; n < 2; n++) {
                        DatagramPacket incoming = new DatagramPacket(
                                new byte[256], 256);
                        server.receive(incoming);
                        checkRequest(incoming);

                        if (processed.compareAndSet(false, true)) {
                            applied.incrementAndGet();
                        } else {
                            duplicates.incrementAndGet();
                        }

                        // Model one ACK loss. The request still reached server.
                        if (n == 0) {
                            continue;
                        }

                        byte[] ack = ByteBuffer.allocate(HEADER_SIZE)
                                .put(VERSION).put(ACK)
                                .putLong(SEQUENCE).array();
                        server.send(new DatagramPacket(ack, ack.length,
                                incoming.getAddress(), incoming.getPort()));
                    }
                } catch (Throwable e) {
                    serverError.set(e);
                }
            }, "udp-demo-server");
            receiver.start();

            byte[] request = ByteBuffer.allocate(HEADER_SIZE + BODY.length)
                    .put(VERSION).put(REQUEST)
                    .putLong(SEQUENCE).put(BODY).array();

            long deadline = System.nanoTime() + TimeUnit.SECONDS.toNanos(4);
            int timeouts = 0;
            boolean acknowledged = false;

            for (int attempt = 1; attempt <= 2 && !acknowledged; attempt++) {
                if (System.nanoTime() >= deadline) {
                    throw new IllegalStateException("application deadline expired");
                }
                client.send(new DatagramPacket(request, request.length,
                        loopback, serverPort));

                long remainingNanos = deadline - System.nanoTime();
                int waitMillis = (int) Math.min(400,
                        Math.max(1, TimeUnit.NANOSECONDS.toMillis(
                                Math.max(1, remainingNanos))));
                client.setSoTimeout(waitMillis);

                try {
                    DatagramPacket reply = new DatagramPacket(
                            new byte[HEADER_SIZE], HEADER_SIZE);
                    client.receive(reply);
                    acknowledged = isExpectedAck(reply, loopback, serverPort);
                    System.out.println("attempt " + attempt +
                            ": valid ACK=" + acknowledged);
                } catch (SocketTimeoutException expected) {
                    timeouts++;
                    System.out.println("attempt " + attempt + ": timeout");
                }
            }

            receiver.join(2500);
            if (receiver.isAlive()) {
                throw new IllegalStateException("server thread did not finish");
            }
            if (serverError.get() != null) {
                throw new IllegalStateException("server failed", serverError.get());
            }
            System.out.println("server applied count: " + applied.get());
            System.out.println("server duplicate count: " + duplicates.get());
            System.out.println("client receive timeouts: " + timeouts);
            System.out.println("acknowledged: " + acknowledged);
            if (!acknowledged) {
                throw new IllegalStateException("No valid ACK before deadline");
            }
        }
    }

    private static void checkRequest(DatagramPacket packet) {
        if (packet.getLength() != HEADER_SIZE + BODY.length) {
            throw new IllegalArgumentException("unexpected request size");
        }
        ByteBuffer b = ByteBuffer.wrap(packet.getData(),
                packet.getOffset(), packet.getLength());
        byte version = b.get();
        byte kind = b.get();
        long sequence = b.getLong();
        byte[] payload = new byte[b.remaining()];
        b.get(payload);
        if (version != VERSION || kind != REQUEST ||
                sequence != SEQUENCE || !Arrays.equals(payload, BODY)) {
            throw new IllegalArgumentException("invalid request");
        }
    }

    private static boolean isExpectedAck(DatagramPacket packet,
            InetAddress expectedAddress, int expectedPort) {
        if (!expectedAddress.equals(packet.getAddress()) ||
                packet.getPort() != expectedPort ||
                packet.getLength() != HEADER_SIZE) {
            return false;
        }
        ByteBuffer b = ByteBuffer.wrap(packet.getData(),
                packet.getOffset(), packet.getLength());
        return b.get() == VERSION && b.get() == ACK &&
                b.getLong() == SEQUENCE;
    }
}
```

### 9.1. Compile and run

Use a JDK supporting Java 15 target:

```bash
javac --release 15 UdpAckRetryDemo.java
java UdpAckRetryDemo
```

**Exact verified stdout** when compiled with `javac --release 15` and run on a modern JDK in a loopback environment:

```text
attempt 1: timeout
attempt 2: valid ACK=true
server applied count: 1
server duplicate count: 1
client receive timeouts: 1
acknowledged: true
```

The program produces 6 lines of output. If a machine has loopback/network stack blocked, overloaded, or executing too slowly, the example may hit network errors or expire the deadline; the output above is the **verified result in the test environment**, not a guarantee UDP always delivers all packets.

### 9.2. Step-by-step explanation

1. Server and client bind loopback using port `0` so the OS selects free local ports. Client learns `server.getLocalPort()` before sending.
2. Client builds a frame with version=1, type=REQUEST, sequence=42, body=`"SET:42"`; every retry sends **the exact same 16 bytes**.
3. Server thread receives the first packet, validates the frame, flips `processed` from `false` to `true`, and increments `applied` to 1. It **intentionally skips sending the ACK**, even though the request was processed.
4. Client gets no ACK within the 400 ms wait window, catches `SocketTimeoutException`, and prints `attempt 1: timeout`.
5. Client still has time budget and attempts remaining, so it resends **the same sequence=42**.
6. Server receives it again, sees `processed` is already true, increments `duplicates` to 1 **without incrementing `applied`**, and then sends the ACK back to `incoming.getAddress()` and `incoming.getPort()`.
7. Client receives the ACK, checks source IP, source port, 10-byte length, version, type, and sequence=42. Since all match, `acknowledged=true` and retries stop.
8. Server thread exits; main waits via `join`, checks server errors, and prints statistics. `AtomicBoolean`/`AtomicInteger` ensure cross-thread state is properly visible in the example.

### 9.3. Intentional limitations of the demo

- The server only handles **exactly two datagrams** from one client and holds a single `AtomicBoolean` for one request. This is not a multi-client implementation; production requires a registry keyed by **(client/session/request ID)** with TTL and durability policies.
- The 400 ms timeout, max two attempts, and 4-second deadline are **loopback test settings**. Do not copy these constants into an Internet system as standard RTO or congestion control.
- `isExpectedAck(...)` checks source IP/port **rather than cryptographic authentication**; attackers can spoof messages under certain network conditions. Use a protected protocol when needed.
- The example expects only one ACK per attempt. With multiple datagrams arriving or spoofed/mismatched ACKs, production must **continue receiving until the attempt deadline expires**, discarding invalid ACKs without burning attempts or extending the total deadline. The demo moves to the next attempt on a wrong ACK; do not use it as a general ACK dispatcher.
- The ACK in the demo only reflects an **in-memory** update (`applied`). It **does not prove a durable commit**; losing the process loses state.
- There is no backoff/jitter or RTT estimator because the example aims to clearly illustrate ACK loss and dedup. Real deployments must add congestion control matching load and network conditions.

The key takeaway is that **the client timed out even though the server already processed the request**; retrying with the same ID lets the server avoid duplicate effects. That is application logic, not an automatic UDP feature.

## 10. Proper retries: RTO, exponential backoff, jitter, rate limiting

Retrying on timeout seems obvious, yet **network congestion** itself can cause datagram/ACK loss; retrying aggressively makes congestion worse.

IETF guidance **RFC 8085** emphasizes that UDP applications must include congestion control and stay fair to other traffic. Without a reliable RTT estimate and when using a fixed RTO for low-rate requests, it recommends an **initial value around 1 second** with exponential backoff; specific protocols have their own schemes. This is **guidance**, not an absolute constant for every network or application.

Design example:

```text
initialRto = value based on RTT estimate / protocol
rto(n) = min(maxRto, initialRto * 2^n)
scheduledWait = rto(n) with bounded jitter
remainingBudget = deadline - monotonicNow()
wait = min(scheduledWait, remainingBudget)

if remainingBudget <= 0 or attempts >= maxAttempts:
    return UNKNOWN_RESULT
```

Combine with **jitter** when multiple clients may retry simultaneously to reduce synchronized retry storms. Do not multiply `long` unchecked and overflow when computing `2^n`; use capped growth. Do not retransmit immediately on receiving an invalid packet. Per-client/destination rate limiting is necessary when many requests are outstanding.

**Measure RTT carefully:** an ACK for a retransmission creates ambiguity over which transmission it acknowledged. Do not naively compute RTT from the first request send to an ACK after retries; proper RTO estimation must follow standard protocol/estimator rules.

Some workloads (real-time telemetry, voice, games) **intentionally do not retry stale data** because old samples expire. For those workloads, timeouts simply drop the old sample and move to the next update; **ACKs are not mandatory** for every datagram.

## 11. Validating ACKs against the right request and data

An ACK received via `DatagramPacket` could be:
- A datagram from an old request, arriving late.
- An ACK with a mismatched sequence number.
- A non-ACK packet (DATA, ERROR, or other message).
- A truncated packet caused by too small a receive buffer.
- A packet from a different endpoint.
- A spoofed packet with superficially valid fields.

The demo checks using:

```java
boolean sourceMatches =
        expectedAddress.equals(reply.getAddress())
        && reply.getPort() == expectedPort;

boolean lengthMatches = reply.getLength() == HEADER_SIZE;
// After checking length, decode version, type, and sequence.
```

This snippet belongs **inside a method with initialized variables**, not a standalone program. Reading only from `reply.getOffset()` to `reply.getOffset()+reply.getLength()` is mandatory; `getData()` returns the entire backing buffer, which may contain bytes outside the datagram.

**Format/validation should be explicit:**
- Magic or version, type, length, and payload limits.
- Do sequence/ID byte count, byte order, and wrap-around range check out?
- Does the frame length match the exact datagram length? Do not "parse the first 10 bytes" and ignore trailing unspecified bytes.
- Does the ACK match the expected session/client/request ID within the request's lifetime?
- Does server status match the contract, or does the ACK only mean "received"?
- Are MAC/AEAD/tags or protected connections used when data/ACK require authentication?
- Are anti-replay and duplicate ACK handling present?

**Do not treat `getAddress()`/`getPort()` as cryptographic authentication.** UDP can be spoofed in some environments; even a connected `DatagramSocket` does not turn packet source into an authenticated identity.

## 12. Sequence numbers, reordering, wrap-around, and concurrent requests

### Reordering and duplicates

UDP does not guarantee order: `seq=102` can arrive before `seq=101`. The server must decide:
- Is **in-order processing** required? If so, use a small bounded reorder buffer or sequencing mechanism.
- Or are requests **independent**, each processed by ID without global ordering?
- On duplicate, do you return the ACK with the same result or ignore? If the client needs the ACK to stop retrying, **returning the ACK for valid duplicates** is usually critical.
- If an old ACK arrives after the request timed out or was cancelled, discard it or hand off to reconciliation per valid state.

### Sequence number wrap-around

A 32-bit sequence number wraps after enough increments. Even a 64-bit `long` has a finite range; while old packets remain on the network/caches, ID collisions with new sessions are hazardous.

Avoid:
```java
// Not generally valid when sequence can wrap and span multiple sessions:
boolean newer = incomingSequence > lastSequence;
```

Modulo sequence comparison requires a **valid window** and explicit rules; alternatively, use wide request IDs, separate namespaces by session/epoch, and bound lifetimes to prevent aliasing. In multi-client systems, **never** use an unpersisted global `int` counter as a unique identity across restarts.

### Concurrent requests and ACK multiplexing

If a client sends multiple requests concurrently on one socket, multiple threads cannot arbitrarily call `receive` assuming each gets its own ACK. Threads would steal each other's datagrams. Typical safe pattern:
- A single receiver/demultiplexer reads the socket and validates packets.
- Dispatches each ACK to the right pending request/future based on session/request ID.
- Caps outstanding requests, memory, and deadlines.
- On retry/cancel completion, updates state atomically; late ACKs must never complete a newly allocated request.

Demultiplexing and lifecycle management do not come for free from `DatagramPacket`; they are part of protocol implementation.

## 13. Security, replay, spoofing, and amplification

Sequence numbers and ACKs **do not automatically provide security**.

- **ACK spoofing:** an attacker can inject fake ACKs if IDs are predictable and unauthenticated. Clients must trust peer keys/sessions, not merely source address matches.
- **Replay:** an attacker replays an observed valid DATA/ACK; without a replay window/dedup, operations can re-run. Nonces/sequences must be cryptographically bound to the session.
- **Reflection/amplification:** a UDP server sending large replies to spoofed source addresses can be abused. Before authentication, cap reply sizes/volumes and follow protocol anti-amplification rules.
- **Resource exhaustion:** an attacker floods arbitrary request IDs, growing the dedup registry or pending ACK map unboundedly. Enforce quotas, TTLs, max entries, max packet sizes, and rate limits.
- **Authorization:** receiving a packet with a valid signature/MAC is still not enough to run every command; check permissions against identity and business state.
- **Secure transport:** consider DTLS, QUIC, or vetted protocols rather than inventing custom encryption and MACs over UDP.
- **Error handling:** never log private keys, tokens, or full sensitive payloads; separate validation, timeout, network, and business status in safe telemetry.

A protocol may need to authenticate both ACK **and** DATA, add session nonces/epochs, and maintain anti-replay windows. Merely expanding a sequence field from 32 to 64 bits **does not replace** authentication.

## 14. Common misconceptions

| Misconception | Reality |
| --- | --- |
| "`send()` returning without error means the server received it" | Only proves the OS accepted the send, not delivery |
| "`SocketTimeoutException` means the server hasn't processed it" | The ACK may have been lost after the server succeeded |
| "Generate a new sequence on every retry" | Retries of the **same operation** must keep the request ID for server dedup |
| "Adding a sequence number automatically delivers in order" | Requires buffering logic, missing/reorder policy, and windows |
| "Getting an ACK means a durable commit" | Know the **ACK contract**; ACK RECEIVED is not COMMITTED |
| "Retrying runs exactly once" | Retries can cause repeated execution without dedup/idempotency |
| "In-RAM server dedup gives exactly-once" | Crashes/failover lose state; requires durable transactional design |
| "1-second socket timeout means 1-second total request time" | Each receive has its own timeout; need an overall request deadline |
| "Retry as fast as possible when ACKs drop" | Worsens congestion; need RTO/backoff/jitter/caps |
| "ACK with matching source IP/port is trustworthy" | Source IP/port is not cryptographic authentication |
| "When the overall deadline expires, the request definitely failed" | Outcome is **unconfirmed**; reconcile |
| "`long` sequence numbers never collide" | Requires session namespace/lifetime; `long` is still finite |
| "A UDP client can only run one request at a time" | Can multiplex many requests, with an ACK demultiplexer and state management |
| "Every datagram must have an ACK" | Depends on protocol; real-time streams often drop stale data instead of retrying |

## 15. Testing error scenarios and boundary conditions

Beyond the happy path, include cases for:

1. **Server omits first ACK while request arrived:** client times out; retries same ID; server applies only once; duplicate ACK returned.
2. **DATA lost before reaching server:** client times out; retry is the first time server sees the ID; operation applies once.
3. **Late ACK:** client correlates ACK with the old request and does not apply it to a newer request with another ID.
4. **ACK with wrong version/type/sequence:** rejected; does not cut short the deadline or reset retry counters.
5. **ACK from a different source endpoint:** must not be accepted merely for matching payload.
6. **Payload changed while keeping request ID:** server rejects conflict instead of executing the new operation under the old ID.
7. **Two clients using the same sequence:** dedup scoped by client/session ID, not sequence alone.
8. **Reordering:** send seq N+1 before seq N; system applies explicit policy (reorder buffer or independent processing).
9. **Duplicate after restart/failover:** verify persistent dedup state if business requirements demand it.
10. **TTL expiration:** define what happens when an old ID returns; reject out-of-window replays.
11. **Deadline vs. per-receive timeout:** continuous mismatched ACKs must not extend the overall request forever.
12. **Retry overload:** simulate many clients timing out together to verify exponential backoff, jitter, and rate limiting.
13. **Malformed/truncated packet:** too short, wrong length/byte order/version → reject before business logic.
14. **Invalid nonce/MAC when secured:** reject data without updating dedup/ACK as if authenticated.
15. **Non-idempotent operations:** duplicates must not repeat side effects; track applied/duplicates metrics separately.
16. **Cancellation:** if the client cancelled the request, a late ACK must not silently revert to success without policy.

Section 9 specifically tests **dropped first ACK + retransmission + dedup**. Remaining cases require additional test harnesses, fault injection, or protocol-layer simulation; **do not claim they were executed merely because the loopback demo passed**.

## 16. Practice with answers

**Question 1.** Client sends a money transfer request; `receive()` throws `SocketTimeoutException`. Can we conclude the transfer did not happen?

**Answer:** **No**. The server may have committed while the ACK was lost or delayed. Return **unconfirmed** status, query by request ID, and use server-side idempotency/dedup.

**Question 2.** When retransmitting the same operation, should sequence change from 42 to 43?

**Answer:** **No**, if sequence serves as the operation ID. Retries keep the same ID; new requests take new IDs, with session and namespace clearly scoped.

**Question 3.** Why does `setSoTimeout(500)` not guarantee the entire task takes at most 500 ms?

**Answer:** It bounds **one blocking `receive` call**. Multiple receives/retries can exceed 500 ms; enforce a separate overall deadline using `System.nanoTime()` or library deadline support.

**Question 4.** The server applied the command, then the ACK was lost. When the duplicate request arrives, what should the server do?

**Answer:** Check ID and payload; if it is a valid duplicate, **do not apply again**, and return the stored ACK or result per contract. Critical operations must persist result/dedup atomically.

**Question 5.** `ACK(seq=42)` arrives from a different address yet has valid byte formatting. Should it be accepted?

**Answer:** **No** under known-endpoint policy; furthermore, matching IP/port is **not enough** when cryptographic authentication is needed. Use a secure protocol to prevent spoofed ACKs and replays.

**Question 6.** Can we pick a 50 ms timeout and infinite retries for all Internet clients?

**Answer:** **No**. That can trigger retry storms and congestion collapse. Use RTT estimates or appropriate timers, max attempts/deadlines, exponential backoff, jitter, and congestion control per RFC 8085 or standardized protocols.

**Question 7.** Is an ACK sent after enqueueing a request in RAM a durable guarantee?

**Answer:** **No**. That ACK may only mean ACCEPTED; if the server crashes before persisting/processing, work can be lost. The ACK contract must specify which stage was confirmed.

**Question 8.** Are two requests with sequence `42` from two different clients duplicates?

**Answer:** **Cannot conclude from sequence alone**. Trusted client/session identity and request IDs are required to distinguish them.

**Question 9.** The server sends duplicate ACKs for a retry; should the client apply the outcome twice?

**Answer:** **No**. The client must map ACKs to pending requests and complete only once, handling duplicate/late ACKs in its state machine.

**Question 10.** If an app emits telemetry every 100 ms, must it retry every single sample until delivered?

**Answer:** **No**. Data can go stale quickly; retransmitting old samples wastes bandwidth and risks congestion. Choose "latest only" or another transport depending on protocol needs.

**Completion criteria:** you can identify the three layers **per-receive timeout, application deadline, ACK semantics**; pick request IDs and preserve IDs on retry; explain dedup/idempotency, invalid/stale ACK handling, and never claim "exactly once" from UDP alone.

## 17. Applicable official sources

- [Java SE 15 – DatagramSocket](https://docs.oracle.com/en/java/javase/15/docs/api/java.base/java/net/DatagramSocket.html): `send`, `receive`, `setSoTimeout`, `SocketTimeoutException`, and UDP socket characteristics.
- [Java SE 25 – DatagramSocket](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/net/DatagramSocket.html): current contract, timeout not closing socket, and `PortUnreachableException` caveats.
- [Java SE 25 – DatagramPacket](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/net/DatagramPacket.html): `getData`, `getOffset`, `getLength`, `getAddress`, `getPort`, and remote endpoint.
- [Java SE 25 – System.nanoTime](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/System.html#nanoTime()): measuring elapsed time with a high-resolution source, not as a wall-clock timestamp.
- [IETF RFC 768 – User Datagram Protocol](https://www.rfc-editor.org/rfc/rfc768): UDP is a simple datagram protocol with no reliability guarantees.
- [IETF RFC 8085 – UDP Usage Guidelines](https://www.rfc-editor.org/rfc/rfc8085): reliability when needed, retransmission, RTT/RTO, exponential backoff, congestion control, and duplicate handling; current document obsoleting RFC 5405.
- [IETF RFC 8899 – Datagram Packetization Layer Path MTU Discovery](https://www.rfc-editor.org/rfc/rfc8899): avoiding fragmentation and sizing packets when designing UDP protocols.
- [IETF RFC 9000 – QUIC: A UDP-Based Multiplexed and Secure Transport](https://www.rfc-editor.org/rfc/rfc9000): example of a modern standardized protocol providing reliability, streams, congestion control, and security over UDP.
- [IETF RFC 9002 – QUIC Loss Detection and Congestion Control](https://www.rfc-editor.org/rfc/rfc9002): in-depth reference on RTT, timeouts, loss recovery, and congestion control in QUIC; do not copy isolated algorithm pieces out of protocol context.

**Remember:** UDP has no built-in ACK at the `DatagramSocket` level. When business logic requires it, **timeouts + sequence/request ID + ACK + dedup + controlled retries** form an application-layer design. **Timeout only means the outcome is unknown**, retries keep the **same ID**, and an ACK only confirms what the **ACK contract** defines. For sensitive tasks, add peer authentication, anti-replay, durable dedup state, and reconciliation, or choose a suitable existing protocol.