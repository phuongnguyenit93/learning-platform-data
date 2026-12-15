# Reliability Limits, Ordering, and Duplication Risks in UDP (Java 15+)

> **Parent topic: UDP and Datagrams.** UDP (*User Datagram Protocol*) is a **best-effort per-datagram** transport protocol, not a reliable byte stream. A successful `DatagramSocket.send()` **does not mean** the receiver has read or processed the packet. UDP **does not guarantee** that a packet arrives, arrives in order, arrives only once, or elicits a response. If an application needs those properties, the upper-layer application/protocol must build them itself, or choose a protocol with suitable guarantees.

This lesson focuses on current Java APIs (`DatagramSocket`, `DatagramPacket`, and application-layer mechanisms), following modern Java SE documentation and IETF RFC 8085. The three standalone examples below use Java 17+ and run on **loopback** to illustrate boundaries clearly, without relying on random Internet packet loss.

## 1. Learning Objectives

After studying this lesson, you will be able to:

1. State UDP's limits accurately: **packets can be lost, delayed, arrive out of order, or be duplicated**; there is no automatic ACK/retransmission/ordering/dedup.
2. Distinguish **each call to `send()`**, **a datagram delivered to the receiving socket**, and **a business operation executed**: these are not three equivalent events.
3. Understand why `DatagramSocket.receive()` receives **one datagram at a time**, has no TCP-style stream, yet can still **truncate** a payload when the buffer is insufficient.
4. Use sequence numbers, message/request IDs, receive windows, and an application-layer reorder buffer to detect late, duplicate, and out-of-order packets.
5. Explain ACKs, timeouts, retries, retry-backoff, and why **a lost ACK also causes retransmission of an already processed request**.
6. Place idempotency/dedup at the right business boundary, without claiming "exactly once" from UDP + ACK alone.
7. Handle sessions/epochs, sequence number overflow/wrap, memory bounds, cache expiration, replays, and source identity verification.
8. Test with **deliberately constructed** scenarios, without assuming loopback always reorders or drops packets.
9. Know when to choose **TCP/QUIC** instead of writing a new reliable-UDP protocol.

## 2. What Does UDP Actually Provide?

UDP carries **individual messages** over IP. Each datagram has a UDP header containing source port, destination port, length, and checksum; the payload is an arbitrary application byte sequence. Two normal `send()` calls create two datagrams; they are not writes into a single byte stream stitched back together by TCP.

Per the UDP standard and RFC 8085 implementation guidelines:

| Property | Provided by UDP? | Consequence for Application |
| --- | --- | --- |
| Source–destination IP/port of datagram | Transport info provided | Receiver sees the endpoint reported by the socket; **does not self-authenticate identity** |
| Message (datagram) boundaries | Yes | Each `receive()` reads one datagram; does not merge bytes across datagrams like TCP |
| Delivery guarantee | **No** | May be lost or dropped at routers/firewalls/socket buffers |
| Send–receive ordering guarantee | **No** | Packet `seq=3` can arrive before `seq=2` |
| Duplicate suppression | **No** | Multiple copies of a message may be received |
| Automatic ACK | **No** | Confirmation must be built at the protocol layer |
| Automatic retransmission on loss | **No** | Retries require designing timeouts, dedup, and retry limits |
| Flow/congestion control | **No** | Application must rate-limit, back off, and avoid congestion |
| Basic integrity protection | UDP checksum per IP/VM and protocol rules | Does **not** provide authentication, encryption, or anti-spoofing |
| Connection handshake | **No** | `DatagramSocket.connect()` is not a TCP-style connection handshake |
| Exactly-once business effect | **No** | Transactions/idempotency must be designed at the business layer |

**UDP does not reorder or deduplicate automatically.** RFC 8085 Section 3.3 explains that packets can experience significant delay, reordering, and duplication; an application needing ordering must restore order itself, and one needing reliable delivery must build an appropriate mechanism.

### 2.1. Three Layers Commonly Confused

~~~text
Layer 1: Sender calls socket.send(datagram)
    -> Handed off via API/OS (or encounters send error)
    -> NO confirmation that receiver processed it.

Layer 2: Receiver calls socket.receive(packet)
    -> One datagram is dequeued from the receive queue
    -> NO confirmation that parser, service, or database succeeded.

Layer 3: Business handler completes side effect
    -> E.g., database write, balance credit, order creation.
    -> If ACK is lost, sender may retry and create a duplicate request.
~~~

Therefore:

- A normal return from `send()` **does not equal** "successfully delivered".
- `receive()` does not mean the data is trustworthy or already processed.
- "Sent once" **does not equal** "seen by receiver exactly once".
- "ACK received" only means whatever the **protocol defines ACK to mean**: ACK on socket receipt? On processing completion? On transaction commit? Be explicit.

## 3. Where Do Loss, Reordering, and Duplication Come From?

### 3.1. Packet Loss

A datagram may fail to reach the receiver because:

- Queues at the sender, network interface, or router are full.
- Congestion, poor wireless/radio link quality, or temporary disconnect.
- Firewalls, NAT, ACLs, or network rules drop the datagram.
- IP fragmentation/reassembly fails; **losing one fragment drops the entire datagram**.
- Receiver is overloaded and the kernel socket receive buffer overflows.
- The application reads too slowly or uses an unsuitable buffer.

There is no default UDP mechanism to resend datagrams. If the sender needs to know the outcome, the protocol must define timeouts/ACKs/retries, or use a reliable higher-layer protocol.

### 3.2. Out-of-Order Delivery (Reordering)

~~~text
Send order:
    [seq=1] ---> [seq=2] ---> [seq=3]

A possible receive order:
    [seq=2] ---> [seq=1] ---> [seq=3]
~~~

Packets may take different routes or experience uneven delays. Because UDP carries no standard sequence number in its header, applications needing ordering must **place sequence numbers in the payload** and define delivery rules.

In real-time applications, a late packet is sometimes **no longer useful**; dropping late packets can be preferable to waiting to reorder everything. For data with strict ordering dependencies, a buffer/retransmission mechanism or an ordered reliable stream protocol is required.

### 3.3. Duplicate Packets (Duplication)

A datagram can be duplicated in transit, or the same request can be sent multiple times due to **sender retries** after timeout. Even if the network never duplicates packets, **reliability mechanisms added by the application itself** can cause the receiver to see duplicate requests:

~~~text
Client                 Server
  | ---- request 42 ---> |
  |                      | receive, commit task 42
  | <-- ACK 42 -- X      | ACK lost / not sent
  | ... timeout ...      |
  | ---- request 42 ---> | request 42 appears a second time
  |                      | without dedup -> second side effect
  | <---- ACK 42 --------|
~~~

**Timeouts cannot distinguish** "request never arrived" from "request processed but ACK never arrived". That is why **retries must be paired with idempotency/dedup**, never retries alone.

### 3.4. Packets Sent Differ from Business Messages

One logical request can span multiple datagrams—for instance, a large message chunked by an upper-layer protocol. Conversely, a single datagram can carry a batch of multiple logical events. **Deduplication IDs must be attached to the exact unit requiring idempotency**, rather than simply using "number of `send()` calls" as the business ID.

## 4. Current Java APIs You Need to Know

| API | Role | Key Notes |
| --- | --- | --- |
| `DatagramSocket` | UDP socket for sending/receiving datagrams | No built-in ACK, retry, ordering, or dedup |
| `DatagramPacket` | Holds buffer and metadata of a datagram | `getData()` may be larger than actual payload; read `getOffset()` and `getLength()` |
| `DatagramSocket.send(packet)` | Sends datagram via socket | Returning does not prove delivery |
| `DatagramSocket.receive(packet)` | Waits to receive one datagram into buffer | If datagram exceeds receive capacity, it may be **truncated** |
| `DatagramSocket.setSoTimeout(ms)` | Bounds blocking duration of `receive()` | Expiration throws `SocketTimeoutException`; socket remains usable |
| `InetSocketAddress` | IP address + port | Not an authenticated identity |
| `InetAddress.getLoopbackAddress()` | Local endpoint for testing | Reduces network noise, **does not simulate real loss/reordering** |
| `ByteBuffer` | Serialize/parse sequence numbers and binary fields | Agree on endianness/format in the protocol |
| `DatagramChannel` | NIO API for datagrams/selectors | Does not turn UDP into reliable transport either |

### 4.1. A Send May Fail or Succeed Without the Remote Receiving

~~~java
// Illustrative snippet; socket/target/payload already created.
socket.send(new DatagramPacket(payload, payload.length, target));
~~~

A successful call proves one step in the **local I/O path** completed; it does not prove the remote process is running, received the datagram, or committed a database change. Network errors may be reported depending on OS/network behavior, or not reported to the sender at send time at all.

### 4.2. Timeout Is a Receiving-Socket Event, Not Proof of Loss

~~~java
// Illustrative code snippet inside a method, not a full program.
socket.setSoTimeout(500);
try {
    socket.receive(packet);
} catch (java.net.SocketTimeoutException ex) {
    // Within 500 ms no datagram matching receive criteria arrived.
    // Still unknown whether the remote processed the request!
}
~~~

A `receive()` timeout **does not close the socket**. However, you should not retry endlessly at tiny intervals; uncontrolled retries can increase congestion and worsen packet loss rates.

### 4.3. `connect()` on UDP Does Not Turn It Into TCP

`DatagramSocket.connect(remote)` sets a default destination for sending and filters incoming datagrams by endpoint. It **does not perform a TCP-style handshake**, does not authenticate that the remote exists, creates no reliable stream, and provides no ordering or exactly-once guarantees.

If the application needs sender authentication, do not use "UDP connected" as proof of identity. Use a protocol with appropriate authentication/integrity (such as DTLS or QUIC when requirements fit), and still separate authentication from authorization.

## 5. Example 1 — Receiving Out-of-Order and Duplicate Data: Reordering at the Application Layer

This example **deliberately sends** sequences in the order `2, 1, 2, 4, 3`. The purpose is to test **receiver logic under this input order**, **not to claim loopback/UDP naturally reorders packets**. To keep stdout deterministic for testing, the program sends one datagram then receives one datagram repeatedly.

Receiver rules:
- Deliver sequentially starting from sequence `1`.
- Packets whose sequence is not yet due are stored in a waiting `TreeMap`.
- When a gap-filling packet arrives, deliver contiguous available sequences.
- Packets with sequence lower than `next` or already in the pending map are duplicates.

### 5.1. Complete Code — `UdpOrderDuplicateDemo.java`

~~~java
import java.net.DatagramPacket;
import java.net.DatagramSocket;
import java.net.InetAddress;
import java.net.InetSocketAddress;
import java.nio.ByteBuffer;
import java.nio.charset.StandardCharsets;
import java.util.Map;
import java.util.TreeMap;
import java.util.StringJoiner;

public class UdpOrderDuplicateDemo {
    record Message(int sequence, String text) {}

    static byte[] encode(int sequence, String text) {
        byte[] body = text.getBytes(StandardCharsets.UTF_8);
        return ByteBuffer.allocate(4 + body.length)
                .putInt(sequence).put(body).array();
    }

    static Message decode(DatagramPacket packet) {
        if (packet.getLength() < 4) {
            throw new IllegalArgumentException("Missing sequence");
        }
        int sequence = ByteBuffer.wrap(
                packet.getData(), packet.getOffset(), 4).getInt();
        String text = new String(packet.getData(),
                packet.getOffset() + 4, packet.getLength() - 4,
                StandardCharsets.UTF_8);
        return new Message(sequence, text);
    }

    public static void main(String[] args) throws Exception {
        InetAddress local = InetAddress.getLoopbackAddress();

        try (DatagramSocket receiver = new DatagramSocket(
                     new InetSocketAddress(local, 0));
             DatagramSocket sender = new DatagramSocket(
                     new InetSocketAddress(local, 0))) {

            receiver.setSoTimeout(2000);
            int[] sequence = {2, 1, 2, 4, 3};
            String[] text = {"two", "one", "two", "four", "three"};
            Map<Integer, String> pending = new TreeMap<>();
            int next = 1;

            for (int i = 0; i < sequence.length; i++) {
                byte[] bytes = encode(sequence[i], text[i]);
                sender.send(new DatagramPacket(
                        bytes, bytes.length, local,
                        receiver.getLocalPort()));

                // One send, then one receive: input order is controlled.
                DatagramPacket packet =
                        new DatagramPacket(new byte[128], 128);
                receiver.receive(packet);
                Message m = decode(packet);

                if (m.sequence() < next ||
                        pending.containsKey(m.sequence())) {
                    System.out.println("recv=" + m.sequence()
                            + " duplicate");
                    continue;
                }

                pending.put(m.sequence(), m.text());
                StringJoiner delivered = new StringJoiner(",");
                while (pending.containsKey(next)) {
                    pending.remove(next);
                    delivered.add(Integer.toString(next));
                    next++;
                }

                if (delivered.length() == 0) {
                    System.out.println("recv=" + m.sequence()
                            + " buffered");
                } else {
                    System.out.println("recv=" + m.sequence()
                            + " delivered=" + delivered);
                }
            }
            System.out.println("complete=" +
                    (next == 5 && pending.isEmpty()));
        }
    }
}
~~~

**Compile and run from the directory containing the file:**

~~~bash
javac --release 17 -encoding UTF-8 UdpOrderDuplicateDemo.java
java UdpOrderDuplicateDemo
~~~

**Stdout verified on JDK 24, loopback:**

~~~text
recv=2 buffered
recv=1 delivered=1,2
recv=2 duplicate
recv=4 buffered
recv=3 delivered=3,4
complete=true
~~~

### 5.2. Detailed Analysis

**`recv=2 buffered`:** The receiver expects `next=1`, but receives `seq=2`. It **does not deliver** packet `2` immediately; it buffers it in the map. This is an application policy, not a property of UDP.

**`recv=1 delivered=1,2`:** When `1` arrives, the gap is filled; the receiver can deliver `1` then `2` in order.

**`recv=2 duplicate`:** `2` was already delivered, so its later arrival is discarded. An application performing "order placement", "money transfer", or "event logging" can prevent duplicate side effects via appropriate IDs/dedup.

**`recv=4 buffered`:** `3` is still missing. Waiting forever creates *self-inflicted application head-of-line blocking*. Production systems need timeouts, gap-handling policies, buffer limits, and retransmission requests where applicable.

**`recv=3 delivered=3,4`:** Packet `3` arrives, releasing the sequence in order. `complete=true` reflects that **inputs `1..4` were deliberately supplied in full in the example**, not that UDP inherently guarantees every packet arrives.

### 5.3. Intentional Limitations of the Demo

- No Internet transmission; loopback keeps learning convenient to run. The program **deliberately selects the send order** rather than measuring real routes.
- No sender authentication, session ID, sequence-wrap handling, TTL, receive-window/max-memory limits, rate limiting, or application-level checksums.
- `ByteBuffer` defaults to big-endian. If client and server span multiple languages, byte order for `sequence` must be specified explicitly.
- Negative or oversized `sequence` values and invalid payloads are not validated. Production code should reject or quarantine protocol-invalid inputs before allocating buffers.
- Comparing `seq < next` is fine for a simple session, but must not be used directly with an `int` counter that wraps after many packets.
- `Map<Integer, String>` resides only in RAM, appropriate for an ordering example; it is not a durable dedup database for business effects.

## 6. Designing Ordering: Sequences, Windows, Gaps, and Late Arrivals

### 6.1. Fields to Include in a Protocol

Example of an application-level datagram format:

~~~text
version             1 byte
messageType         1 byte
sessionId          16 bytes (or ID of equivalent uniqueness)
sequenceNumber      8 bytes unsigned / protocol-defined counter
requestId          16 bytes if a business action needs idempotency
payloadLength       4 bytes with bounds check
payload             bytes
authenticationTag   per security mechanism (do not roll custom crypto)
~~~

This is an **illustrative model**, not a standard wire format. Field sizes depend on the application; turning it into a production protocol requires specifying endianness, versioning, access control, and ID generation sources.

`sessionId` separates sequences across different sessions. `sequenceNumber` orders datagrams; `requestId` binds to a **business operation** to prevent duplicate execution. A message split across multiple datagrams also needs a `messageId` and separate chunk indexes.

### 6.2. Never Let the Reorder Buffer Grow Unbounded

A naive receiver that merely calls `pending.put(seq, payload)` and waits for every smaller sequence can:
- Retain memory indefinitely when a gap is never filled.
- Be exploited by a malicious sender sending huge sequence numbers to exhaust resources.
- Stall delivery of still-useful data over an obsolete packet.
- Repeatedly process duplicates of an already-rejected packet.

A practical design should include:
1. **Bounded window:** Only accept `next ≤ seq < next + windowSize` after safely handling overflow/wrap.
2. **TTL/gap timeout:** After an appropriate interval, retransmit, skip, or fail the session per business rules.
3. **Total byte and datagram limits:** Do not bound only the number of map entries.
4. **Session/epoch separation:** Prevent packets from an old session from being misread in a new session.
5. **Deduplicate both pending and delivered:** Duplicates arriving before or after delivery never trigger repeated work.
6. **Operational alerts:** Reorder rate, missing gaps, queue depth, age of oldest gap, rejects.
7. **Rate limiting and source authentication:** Prevent untrusted senders from exhausting memory and CPU.

### 6.3. Sequence Wrap-Around

A signed Java `int` sequence wraps after `Integer.MAX_VALUE`. If an application transmits an unsigned counter on the wire:
- Do not simply compare `seq < next` when wrapping is possible.
- Choose an appropriate counter width and session lifetime, with vetted modular-arithmetic rules.
- Block reuse/replay of old IDs within the same epoch.
- When resetting sequences is necessary, establish a new `sessionId/epoch` per protocol with proper authentication.

For long-lived workloads, `long`/unsigned encoding and session epochs simplify things, yet **no integer type replaces a sequence-reuse policy**.

### 6.4. When Can Late Packets Be Dropped?

In audio/video streaming, real-time telemetry, or state snapshots:
- Newer state may supersede older state.
- Overly late packets should sometimes be dropped to avoid increasing latency.
- Not every workload requires pushing all datagrams through an ordered queue.

In audit logs, ledgers, or order-dependent business steps:
- Dropping packets creates logical gaps; recovery or a reliably ordered protocol is required.
- TCP or QUIC reliable streams are usually a much more natural choice than writing a reliable UDP protocol from scratch.

There is no one-size-fits-all ordering policy; the choice must derive from business semantics.

## 7. ACKs, Timeouts, and Retransmission: Why They Create Duplication Risks

UDP does not generate ACKs. For a sender to know a request was received or processed, the protocol must define a dedicated ACK packet.

A common flow:

~~~text
Request:
    sessionId + requestId + payload + auth
Receiver:
    validate request / replay policy / authorization
    dedup requestId
    execute business action if not yet processed
    store outcome if needed
    send ACK(requestId, status/outcome)
Sender:
    wait bounded duration for ACK matching expected peer/session/requestId
    if timeout: maybe retry with backoff, stop after limits
~~~

Distinguish **ACK meaning datagram received** from **ACK meaning side effect committed**. If an ACK is sent too early before commit, the sender may believe the request succeeded even if the server crashes. If an ACK sent after commit is lost, the sender retries an already-committed request. Therefore, ACK policy and data durability must align with requirements.

### 7.1. Stop-and-Wait Is Only One Option

Stop-and-wait sends one request, waits for an ACK, then sends the next. It is easy to understand but has poor utilization under high RTT. Using a sliding window or multiple outstanding requests requires managing:
- Request and ACK ordering, plus cumulative/selective ACKs if required by the protocol.
- Timeouts based on RTT, retry count, and exponential backoff + jitter.
- Window limits, bytes-in-flight, and congestion control.
- Deduplication across retries, clients, instances, and sessions.
- Duplicate, delayed, or forged ACKs.
- Sender crash/restart midway through steps.

**No retransmission algorithm by itself guarantees an exactly-once business effect** without business-layer state management.

## 8. Example 2 — Unsent ACK, Client Timeout, and Retry Causing Server Duplicate

The following example intentionally simulates the case where the ACK for the first send **is omitted**. This is a **deliberately controlled** application-level fault, not a claim that loopback actually dropped the ACK. The client times out and resends the exact same request ID; the server suppresses the duplicate and ACKs the second attempt.

### 8.1. Complete Code — `UdpAckRetryDemo.java`

~~~java
import java.net.DatagramPacket;
import java.net.DatagramSocket;
import java.net.InetAddress;
import java.net.InetSocketAddress;
import java.net.SocketTimeoutException;
import java.nio.charset.StandardCharsets;
import java.util.HashSet;
import java.util.Set;

public class UdpAckRetryDemo {
    record Request(String id, String action) {}

    static void send(DatagramSocket socket, InetSocketAddress target,
                     String message) throws Exception {
        byte[] bytes = message.getBytes(StandardCharsets.UTF_8);
        socket.send(new DatagramPacket(bytes, bytes.length, target));
    }

    static DatagramPacket receive(DatagramSocket socket) throws Exception {
        DatagramPacket packet =
                new DatagramPacket(new byte[256], 256);
        socket.receive(packet);
        return packet;
    }

    static String text(DatagramPacket packet) {
        return new String(packet.getData(),
                packet.getOffset(), packet.getLength(),
                StandardCharsets.UTF_8);
    }

    static Request parse(String wire) {
        String[] fields = wire.split("\\|", -1);
        if (fields.length != 2 || fields[0].isBlank()) {
            throw new IllegalArgumentException("Invalid request");
        }
        return new Request(fields[0], fields[1]);
    }

    public static void main(String[] args) throws Exception {
        InetAddress local = InetAddress.getLoopbackAddress();
        try (DatagramSocket server = new DatagramSocket(
                    new InetSocketAddress(local, 0));
             DatagramSocket client = new DatagramSocket(
                    new InetSocketAddress(local, 0))) {

            server.setSoTimeout(2000);
            client.setSoTimeout(150);
            InetSocketAddress serverEndpoint =
                    new InetSocketAddress(local, server.getLocalPort());

            Set<String> processedIds = new HashSet<>();
            int effects = 0;

            send(client, serverEndpoint, "42|publish");
            DatagramPacket first = receive(server);
            Request one = parse(text(first));
            if (processedIds.add(one.id())) {
                effects++;
            }
            System.out.println("firstRequestApplied=" + (effects == 1));

            // Deliberate simulation: server omits first ACK.
            boolean timedOut = false;
            try {
                receive(client);
            } catch (SocketTimeoutException expected) {
                timedOut = true;
            }
            System.out.println("firstAckTimedOut=" + timedOut);

            send(client, serverEndpoint, "42|publish");
            DatagramPacket second = receive(server);
            Request two = parse(text(second));
            boolean duplicate = !processedIds.add(two.id());
            if (!duplicate) {
                effects++;
            }
            System.out.println("duplicateSuppressed=" + duplicate);

            send(server, new InetSocketAddress(
                    second.getAddress(), second.getPort()), "ACK:42");
            DatagramPacket ack = receive(client);
            boolean matched = "ACK:42".equals(text(ack))
                    && ack.getAddress().equals(local)
                    && ack.getPort() == server.getLocalPort();

            System.out.println("ackMatchedEndpointAndId=" + matched);
            System.out.println("businessEffectCount=" + effects);
        }
    }
}
~~~

**Compile and run:**

~~~bash
javac --release 17 -encoding UTF-8 UdpAckRetryDemo.java
java UdpAckRetryDemo
~~~

**Stdout verified on JDK 24 with loopback:**

~~~text
firstRequestApplied=true
firstAckTimedOut=true
duplicateSuppressed=true
ackMatchedEndpointAndId=true
businessEffectCount=1
~~~

### 8.2. Meaning of Each Line

- `firstRequestApplied=true`: The server received and executed the simulated logic on the first attempt.
- `firstAckTimedOut=true`: The client did not receive an ACK within `150 ms` because **the server intentionally withheld the ACK**. This does not tell the client whether the request was processed.
- `duplicateSuppressed=true`: The client resent request ID `42`, and the server saw `processedIds` already contained `42`.
- `ackMatchedEndpointAndId=true`: The ACK read by the client matched the simulated IP/port endpoint and request ID format. **This is not cryptographic authentication**; IP/port and text can be spoofed in real threat models.
- `businessEffectCount=1`: The request packet arrived at the server twice, yet the simulated logic incremented the side effect only once.

**Important warning:** `HashSet` lives in RAM of a single process and single thread; it is **not a production exactly-once mechanism**. On restart, the cache is lost; across multiple server nodes, state diverges. You cannot rely on `HashSet.add(id)` alone to protect real money transfers or order writes.

### 8.3. Designing Durable Idempotency

A business service may need to:
1. Give each operation a **requestId** sufficiently unique within the appropriate principal/tenant/session scope, and preserve the same ID across retries.
2. Authenticate sender/authorization **before** treating an ID as permission to access a previous result.
3. Persist records `(principal, requestId, payloadHash, state, result)` in a database.
4. Use a **unique constraint or atomic compare-and-insert** so only one worker claims execution rights.
5. Ensure the side effect and idempotency state commit consistently, ideally in the same transaction when feasible; for external side effects, use transactional outbox/saga/reconciliation as appropriate.
6. If the same `requestId` arrives with a different payload, reject it rather than arbitrarily returning the old request's outcome.
7. For completed requests, return the **stored outcome** on valid retries.
8. Enforce retention/TTL long enough for legitimate retries/replays; define a clear policy for stale requests after TTL expires.
9. Bound memory/disk usage and defend against attackers flooding request IDs.
10. Accept that if ACKs or responses are permanently lost, the client may never receive the final outcome; design status-query/reconciliation APIs where appropriate.

### 8.4. Why "At-Most-Once" and "At-Least-Once" Are Not Exactly-Once

| Model | Characteristics | Risk |
| --- | --- | --- |
| **At-most-once attempt** | Send once, no retry | May **never execute** if lost |
| **At-least-once attempt** | Retry until stop condition / ACK | May execute **multiple times** without dedup |
| **At-most-once business effect** | Dedup/transaction protects side effect | Still may produce no outcome if request never arrives |
| **Exactly-once effect (within defined scope)** | Application transaction/idempotency ensures only one valid side effect per operation ID | Not provided automatically by UDP; requires defining scope, durability, failures, and reconciliation |

A system can achieve effective exactly-once semantics **at the business transaction layer** under explicit assumptions, but cannot claim UDP transport "delivers exactly once" over an unreliable network.

## 9. Duplicate Detection: Choosing the Key and Maintaining State Properly

Deduplicating "by sequence number alone" has several traps:

- **Sequences belong to a session**; a new session may restart from `1`. You must distinguish `sessionId + sequence`.
- **Request IDs belong to operations**; one operation may span multiple datagrams/chunks.
- A sender may reset its counter on restart, causing collisions without an epoch.
- Different clients may both use `42`; scope keys by authenticated principal/tenant.
- Using timestamps as unique IDs risks clock skew and collisions causing false matches.
- When a cache is evicted or a server restarts, old requests may arrive again; business durability requirements dictate TTL.
- If an attacker knows a `requestId` and can forge packets, dedup could be abused to block legitimate requests; bind IDs to authenticated identity and payload.
- Client retries can arrive from a different endpoint due to NAT rebinding; using IP:port alone as identity or dedup key is unsafe.
- Do not treat two messages with identical payload bytes as "duplicates" if they represent **two distinct business operations**. Use an explicit operation ID.
- With multiple consumers, ensure check-and-set is **atomic across nodes** or partition routing consistently.

**Pragmatic rule:** Use a business-meaningful ID with defined scope and lifecycle, verified against authenticated content; use database transactions when effects must be guaranteed, not solely in-memory data structures.

## 10. One Datagram, One `receive()`: Truncation Risk Still Exists

UDP preserves **datagram boundaries**, unlike TCP streams. However, the receiver must supply a large enough buffer. If a datagram exceeds the length `DatagramPacket` is allowed to receive, **the excess may be discarded** and does not become the "continuation" of a subsequent `receive()`.

### 10.1. Example 3 — Datagram Longer Than Buffer

**File `UdpDatagramBoundaryDemo.java` — standalone Java 17+:**

~~~java
import java.net.DatagramPacket;
import java.net.DatagramSocket;
import java.net.InetAddress;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;

public class UdpDatagramBoundaryDemo {
    static void send(DatagramSocket socket, InetAddress host,
                     int port, String message) throws Exception {
        byte[] bytes = message.getBytes(StandardCharsets.UTF_8);
        socket.send(new DatagramPacket(
                bytes, bytes.length, host, port));
    }

    public static void main(String[] args) throws Exception {
        InetAddress local = InetAddress.getLoopbackAddress();

        try (DatagramSocket receiver = new DatagramSocket(
                    new InetSocketAddress(local, 0));
             DatagramSocket sender = new DatagramSocket(
                    new InetSocketAddress(local, 0))) {

            receiver.setSoTimeout(2000);
            byte[] buffer = new byte[8];
            DatagramPacket incoming =
                    new DatagramPacket(buffer, buffer.length);

            send(sender, local, receiver.getLocalPort(),
                    "ABCDEFGHIJKL");
            receiver.receive(incoming);
            System.out.println("firstLength=" +
                    incoming.getLength());
            System.out.println("firstData=" + new String(
                    incoming.getData(), incoming.getOffset(),
                    incoming.getLength(), StandardCharsets.UTF_8));

            // Reset capacity before reusing an incoming DatagramPacket.
            incoming.setLength(buffer.length);
            send(sender, local, receiver.getLocalPort(), "OK");
            receiver.receive(incoming);
            System.out.println("secondLength=" +
                    incoming.getLength());
            System.out.println("secondData=" + new String(
                    incoming.getData(), incoming.getOffset(),
                    incoming.getLength(), StandardCharsets.UTF_8));
        }
    }
}
~~~

**Run:**

~~~bash
javac --release 17 -encoding UTF-8 UdpDatagramBoundaryDemo.java
java UdpDatagramBoundaryDemo
~~~

**Stdout verified on JDK 24 loopback:**

~~~text
firstLength=8
firstData=ABCDEFGH
secondLength=2
secondData=OK
~~~

Explanation:
- `"ABCDEFGHIJKL"` is **12 bytes** UTF-8 ASCII, but the buffer is only **8 bytes**, so the receiver only reads `ABCDEFGH`.
- The remaining `IJKL` **does not appear in the next receive**; the first datagram was consumed and the excess dropped.
- The second receive returns `OK`, i.e., the second datagram.
- `getLength()` reports the number of bytes copied into the buffer, **not the original size when truncated**.
- When reusing `DatagramPacket`, call `setLength(buffer.length)` to restore the maximum receive length for the next turn; or create a fresh `DatagramPacket` each time as in Examples 1 and 2.

**If the application requires whole messages without truncation:** Define the protocol's max datagram payload, allocate sufficient receive buffers, validate length/schema, and if large messages are required, use **framing/fragmentation/reassembly at the appropriate layer or another protocol**. Never assume `new byte[1024]` is always enough for every datagram.

## 11. Datagram Size, MTU, and Loss Amplification

Every UDP datagram is carried in IP. Practical size can be constrained by:
- UDP header (8 bytes).
- IPv4/IPv6 headers and extension/option headers.
- Path MTU (packet size supported along the path).
- Tunnels/VPNs/encapsulation adding extra overhead.
- Network, router, and firewall configurations.

A sufficiently small datagram fits in one IP packet; an oversized datagram may require fragmentation or be dropped if it cannot traverse the path MTU. If a datagram is split into multiple IP fragments, **losing one fragment can lose the entire datagram**, because UDP only passes complete data to the application after successful reassembly.

### 11.1. Do Not Pick One "Universally Safe Size" for the Internet

For example, Ethernet MTU `1500` yields a rough calculation:
- Minimum IPv4 header 20 + UDP header 8 => payload ≈ `1472` bytes with no IP options/tunnels.
- Basic IPv6 header 40 + UDP header 8 => payload ≈ `1452` bytes with no extension headers/tunnels.

That is **not** a guarantee on every path. Paths can have smaller MTUs and other overheads; message sizes must be chosen per protocol, using Path MTU Discovery/PLPMTUD when appropriate, with controlled fallbacks. RFC 8085 recommends minimizing reliance on IP fragmentation.

### 11.2. If Splitting One Logical Message Across Multiple Datagrams Yourself

The application must implement capabilities UDP lacks:
1. Split messages into `messageId + partIndex + partCount + bytes`.
2. Validate length, index, count, and total size to prevent overflow/memory exhaustion.
3. Collect parts per `(authenticated sender/session, messageId)`.
4. Enforce deadlines/reassembly timeouts and cap the number of pending messages.
5. Handle missing, out-of-order, duplicate, or cross-session parts.
6. Specify ACKs or selective retries if reliability is truly required.
7. Only parse/commit complete payloads that pass protocol integrity/authentication checks.

Do not build an unbounded fragmentation layer that lets untrusted network peers allocate arbitrary part counts.

## 12. Retransmission Must Be Paired with Congestion Control

A naive design like "every 10 ms without an ACK, keep resending" is harmful:
- When the network is congested, packet loss increases.
- The sender interprets loss as a reason to retry even faster.
- Retry traffic grows, worsening congestion in a self-amplifying feedback loop.

RFC 8085 emphasizes that UDP **has no built-in congestion control**; Internet applications must enforce rate control and avoid causing unfairness or congestion collapse.

Modern practices:
- Bound **in-flight requests**, retry counts, and total duration.
- Base timeouts on RTT and observed variance rather than tiny fixed values.
- Use **backoff with jitter** to prevent synchronized client retry storms.
- Apply pacing, rate limiting, and bandwidth budgeting.
- Reduce load upon observing loss/congestion instead of sending endlessly.
- For public network workloads, prefer a protocol with built-in congestion control rather than inventing a brand-new protocol.
- Track `sent, received, timed out, retried, duplicates, RTT, reordered, dropped` by time and endpoint to spot issues.

**Note:** Retrying is not always necessary. In telemetry or real-time updates, **dropping stale samples in favor of newer ones** can be better than retrying; that decision must come from the use case.

## 13. Security: UDP Does Not Authenticate Senders or Prevent Replay

`DatagramPacket.getAddress()` and `getPort()` return the endpoint associated with a received packet, yet IP/port is **not cryptographic proof of identity**. Depending on the network, attackers can spoof sources, alter routes, exploit NAT rebinding, replay datagrams, or flood receivers.

If a system handles important data:
- Use standard **authentication + integrity** mechanisms (DTLS/QUIC or an appropriate protocol-defined mechanism); do not invent custom crypto.
- Bind `sessionId`, `requestId`, nonces/sequences, and security fields inside authenticated data.
- Verify the principal is authorized to send and permitted for the action/resource.
- Bound request size, buffers, rates, and pending ID counts.
- Deduplicate IDs **per authenticated principal**, not IP:port alone.
- Reject malformed datagrams before expensive processing.
- Do not use a plaintext ACK like `"ACK:42"` from the demo to authorize a financial transaction.
- When logging, avoid printing user tokens, secrets, or sensitive payloads.
- Enforce lengths and bounds when deserializing strings to prevent memory exhaustion.

**The UDP checksum is not a MAC or digital signature.** It helps detect data corruption under protocol rules, not prove sender trustworthiness or prevent replay.

## 14. How to Test Loss, Reordering, and Duplication Reliably

Never write a unit test claiming:
> "Send 10 UDP datagrams over loopback; surely one packet will be dropped or reordered."

Loopback is usually very stable. The fact that an environment does not spontaneously cause loss or reordering **does not** prove UDP guarantees order or reliability.

### 14.1. Separate Three Types of Tests

| Test Type | How to Check | Goal |
| --- | --- | --- |
| **Pure unit test of reorder/dedup logic** | Call the state machine directly with input `2,1,2,4,3` | Deterministic logic testing, independent of OS/network |
| **Loopback integration test** | Use real `DatagramSocket`, inject controlled input ordering and deliberate ACK omission | Verify serialization, receive, timeout, ACK, and socket close |
| **Fault-injection/network emulation test** | Proxy or network emulator with controlled loss/delay/duplication/reordering in an isolated environment | Test recovery, retry/backoff, timers, and congestion behavior |

Tests must explicitly document at which layer faults are **injected**. A "lost ACK" deliberately omitted by the server differs from a real network dropping an ACK; both can produce the same client timeout behavior.

### 14.2. Recommended Negative Test Matrix

| Input / Event | Expected Outcome |
| --- | --- |
| Packets `1,2,3` arrive intact | Delivered in order, no duplicates |
| Packets `2,1,3` | Buffer `2`, deliver `1,2,3` |
| `1,1,2` | Drop duplicate `1`, side effect once |
| `3` arrives, `1` and `2` never arrive | Do not block forever; apply gap timeout/window policy |
| Request committed but ACK lost | Client can retry; receiver deduplicates and returns outcome |
| Stale ACK for a different `requestId` | Sender ignores stale ACK |
| Same `requestId` with different payload | Reject collision/mismatch per protocol |
| Sender resets counter without resetting session | Do not misaccept old packets into new session |
| Very large or negative sequence | Reject outside receive window; do not hold unbounded memory |
| Datagram longer than receive buffer | Truncated per API; do not treat truncated payload as a complete message |
| Duplicate arrives after cache TTL | Clear policy to avoid duplicate side effects within risk window |
| Unauthenticated sender sends forged ACK | Never accept as business confirmation |
| Congested link / heavy retries | Bounded retries/backoff; no flood or unbounded load increase |
| Socket `receive()` times out | Service classifies timeout; does not assume remote failed |

### 14.3. Testing Business Exactly-Once Effects

Set up a database with a unique key `(tenantId, requestId)`. In an isolated test:
- Have two or three workers concurrently receive the same request ID.
- Ensure only **one** transaction is allowed to commit the side effect.
- If a worker crashes after commit but before sending ACK, a retry must receive the stored outcome without re-executing the effect.
- If a `requestId` repeats with a different payload, reject and alert rather than silently reusing it.
- Test database/service restarts per policy and verify retention, not solely in-RAM state.

An integration test like this protects business correctness far better than merely asserting the count of received UDP packets.

## 15. When to Choose UDP and When Not To

| Requirement | Usually Suitable Choice |
| --- | --- |
| Telemetry where occasional sample loss is acceptable and newer samples supersede old ones | UDP can fit with validation and rate limiting |
| Real-time media with dedicated jitter, FEC, sequence, and congestion mechanisms | UDP via a purpose-built protocol |
| Transactions needing a simple reliable ordered byte stream | TCP is usually easier |
| Reliable multiplexed streams, security, and modern congestion control | QUIC over UDP, using a standard implementation |
| Unreliable UDP messages needing transport security | DTLS or an appropriate standardized protocol |
| Financial operations needing idempotency/durable outcomes | Even over TCP/QUIC, business idempotency and authorization are still required |
| Application needing unreliable datagrams with session/security | QUIC DATAGRAM if supported by protocol/implementation, though delivery remains unguaranteed |

"UDP is always faster than TCP" is false. UDP has lower header overhead and no connection setup, yet effective latency depends on loss, congestion, retry volume, path MTU, security, and workload. Rebuilding ACKs, retries, and ordering from scratch is often both harder and more error-prone than using a proven reliable protocol.

## 16. Common Mistakes

| Misconception | Why Is It Wrong? | Fix |
| --- | --- | --- |
| `send()` didn't throw, so remote surely received it | UDP does not ACK delivery | Use protocol-level ACKs if needed; understand limits |
| `receive()` timed out, so request wasn't processed | ACK may be lost after server committed | Retry with idempotency ID and durable state |
| UDP guarantees ordering | No sequence/order in UDP header | Sequences and reorder policy at upper layer |
| UDP never delivers duplicates | Network duplication or retries can duplicate | Scope dedup by `requestId`/sequence properly |
| Retry indefinitely without rate limits | Can trigger congestion collapse | Backoff, jitter, rate limiting, and retry budgets |
| Using IP:port as strong identity | NAT/rebinding/spoofing | Authentication and principal-bound IDs |
| Treating `DatagramSocket.connect()` as a TCP handshake | UDP remains connectionless in transport semantics | Do not infer reliability or identity |
| Treating all of `getData()` as payload | Buffer may hold extra bytes | Read `getOffset()` and `getLength()` |
| Forgetting to reset `DatagramPacket.setLength()` before reuse | Receive capacity may stay stuck at a small length | Create a new packet or reset length |
| Assuming long payloads arrive across multiple `receive()` calls | Truncation does not create TCP-style continuations | Allocate sufficient buffers or add application framing when needed |
| Unbounded reorder map | Missing-packet gaps grow memory without bound | Window, TTL, max bytes, and skip/retry policy |
| Using an ever-increasing `int` sequence | Wrap-around breaks order comparisons | Choose counter/session epoch and modular policy |
| Deduplicating in a `HashSet` and claiming exactly-once | Crash/multi-node/state loss | Database unique key + transaction/outbox |
| Deduplicating solely by payload | Two distinct operations can share identical payloads | Use protocol-defined `requestId` |
| Counting packets received as success metric | Packet count does not reflect business commits | Track accepted/deduped/committed/outcome metrics |
| Assuming UDP checksum authenticates sender | Checksum is not a MAC/signature | Use proper authentication/integrity |
| Stable loopback tests mean UDP is reliable | Loopback does not represent the Internet | Fault injection, metrics, and controlled experiments |

## 17. Self-Check Exercises (with Answers)

**Q1.** `DatagramSocket.send()` returns without error. Can an order be marked as "received by server"?

**Answer:** No. You only know the local API send completed in its own sense. UDP does not guarantee delivery or processing. An acknowledgment mechanism with clear semantics and business state persistence are needed.

**Q2.** Sender sends `seq=1,2,3`; receiver observes `2,1,3`. Did UDP violate its contract?

**Answer:** No. UDP does not guarantee order. If ordered processing is needed, the receiver must buffer/sort or use a reliable ordered protocol.

**Q3.** Receiver receives `seq=1` twice. Should the business side effect run twice?

**Answer:** Not if it is the same logical operation. Use a `requestId`/idempotency record with appropriate scope and policy. However, two messages with identical payloads may not be the same operation; do not deduplicate arbitrarily by content.

**Q4.** Client sends a money-transfer request, server commits, then ACK is lost. Client times out. Is retrying safe?

**Answer:** Only if the system has idempotency/durable state and keys bound to an authenticated principal. A naive retry can transfer funds twice.

**Q5.** After `setSoTimeout(300)`, `receive()` throws `SocketTimeoutException`. Is the socket closed? Does it prove the remote disconnected?

**Answer:** The socket remains usable; timeout only indicates no matching datagram was obtained within the wait period. It does not prove the remote is dead or the request was not processed.

**Q6.** A 12-byte datagram is sent into a receiving `DatagramPacket` with an 8-byte buffer. Does the next `receive()` read the remaining four bytes?

**Answer:** No. The first datagram may be truncated to 8 bytes and the excess does not become a subsequent message. You need a large enough receive buffer or well-defined application framing.

**Q7.** Why does a reorder buffer need a window and timeout?

**Answer:** If a sequence never arrives, later packets could wait forever and memory could grow unbounded. Windows, TTLs, and gap policies bound resources and latency.

**Q8.** Is deduplicating with `Set<Integer> seenSequence` enough if two clients both use `seq=42`?

**Answer:** No. Sequences must be scoped per trusted session/sender; business request IDs also need principal/tenant scoping and policies to prevent collisions or replays.

**Q9.** Does `connect()` on `DatagramSocket` create a TCP-like reliable ordered stream?

**Answer:** No. It sets a default peer and filters datagrams in the API, without a handshake confirming the remote or providing delivery/order/dedup guarantees.

**Q10.** What can happen if un-ACKed requests are resent every 5 ms forever?

**Answer:** Worse congestion, higher packet loss, and even unfairness or congestion collapse. Retry budgets, backoff, rate limits, and congestion control are needed.

**Q11.** If a streaming app only needs the latest state, must it reorder every datagram and retry old packets?

**Answer:** No. Late/stale packets can be dropped under real-time semantics. Ordering/reliability choices depend on application requirements, not UDP's default behavior.

**Q12.** When should you use TCP/QUIC instead of building ACKs, sequences, and retransmissions yourself?

**Answer:** When the application needs reliable ordered delivery/congestion control and has no strong business reason to use raw UDP. Standard TCP or QUIC implementations greatly reduce design-bug risk.

## 18. Takeaways

- **UDP is best-effort:** no guarantees for **delivery**, **order**, **exactly once**, **ACKs**, **retries**, or **congestion control**.
- **Late, duplicate, and out-of-order packets must be tolerated by the protocol.** Sender and receiver define sequences, reorder windows, dedup, and gap policies.
- **Lost ACKs also trigger retries of already-processed requests.** Timeouts do not tell whether the server already committed.
- **Idempotency is a business boundary:** scoped request IDs with durable/atomic state persistence where needed; the `HashSet` in the demo is illustrative only.
- **Datagrams have boundaries yet can truncate.** Always read `getLength()`/`getOffset()`, allocate sufficient buffers, and reset `setLength()` on reuse.
- **Retries must pair with backoff and congestion control.** Never push unbounded traffic into a congested network.
- **UDP checksums and IP:port are not authentication.** Important data requires trustworthy cryptography/protocols and authorization.
- **Test actively:** design tests with lost, out-of-order, and duplicate inputs; never infer from a stable loopback run that UDP is reliable.
- **If reliable ordered transport is needed**, consider TCP/QUIC before implementing the entire mechanism yourself.

## Current Reference Documentation

- [Java SE 25 — `DatagramSocket` Javadoc](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/net/DatagramSocket.html)
- [Java SE 25 — `DatagramPacket` Javadoc (getLength, receive buffer, truncation)](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/net/DatagramPacket.html)
- [Java SE 25 — `DatagramChannel` Javadoc](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/channels/DatagramChannel.html)
- [IETF RFC 8085 — UDP Usage Guidelines, especially `3.1` congestion and `3.3` reliability](https://www.rfc-editor.org/rfc/rfc8085.html)
- [IETF RFC 768 — User Datagram Protocol](https://www.rfc-editor.org/rfc/rfc768.html)
- [IETF RFC 9000 — QUIC: A UDP-Based Multiplexed and Secure Transport](https://www.rfc-editor.org/rfc/rfc9000.html)
- [IETF RFC 9147 — Datagram Transport Layer Security (DTLS) 1.3](https://www.rfc-editor.org/rfc/rfc9147.html)