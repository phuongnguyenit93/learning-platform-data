# Ordering Differences, Packet Loss, and DTLS Handshake States (Java 9+)

## Goal

This lesson explains why **Datagram Transport Layer Security (DTLS)** must handle **out-of-order packets (reordering)**, **packet loss (loss)**, and **duplicate packets (duplication)**; how DTLS maintains **handshake** state before carrying application data; the differences between DTLS 1.2 and DTLS 1.3; and how Java drives `SSLEngine` when DTLS runs over a datagram transport such as UDP.

Applicable standards scope: **DTLS 1.2 — RFC 6347**, **DTLS 1.3 — RFC 9147**, and the **JSSE/SSLEngine** interface in modern Java. Do not use legacy DTLS versions as implementation examples. One crucial compatibility point: **RFC 9147 defines DTLS 1.3, yet whether a given JDK supports DTLS 1.3 must be verified per provider**. Oracle SunJSSE documentation for JDK 24 lists `DTLSv1.2`, not `DTLSv1.3`; the runnable example below intentionally uses **DTLSv1.2** and covers DTLS 1.3 only at the protocol level.

## 1. On what transport properties does DTLS differ from TLS?

Ordinary TLS runs over a reliable, ordered byte stream (such as TCP); DTLS protects records over a datagram medium, commonly UDP. UDP does not guarantee every datagram arrives, does not guarantee ordering, may deliver duplicates, and may experience transient connectivity loss.

| Scenario | TLS over TCP | DTLS over UDP |
| --- | --- | --- |
| A network segment is lost | TCP handles retransmission and feeds an ordered byte stream to TLS. | A DTLS record may not arrive; the **handshake** requires retransmission orchestrated by DTLS/application. |
| Two data units arrive out of order | TCP reorders them before TLS consumes the stream. | DTLS carries sequence numbers and handshake metadata to decide which record/fragment to process or buffer. |
| Duplicate copy received | TCP never exposes duplicate bytes past the reconstructed stream. | DTLS enforces replay protection using epoch/sequence numbers, depending on version and policy. |
| Message larger than MTU | TCP segments across the stream. | DTLS handshake includes its own fragmentation/reassembly; applications must account for datagram/PMTU size. |
| Post-handshake application data | TCP guarantees ordered byte delivery or connection failure. | DTLS protects confidentiality and integrity, yet **does not turn UDP into a reliable, ordered message channel**. |

Therefore, when a datagram is lost, ask **was the lost datagram a handshake packet or application data?** During a handshake, a missing message can block key establishment; DTLS must detect and retransmit it. For application data, DTLS can skip a lost datagram and keep decrypting later datagrams; the application is responsible if business logic needs retries, ordering, ACKs, or gap detection.

Even though DTLS inherits many cryptographic mechanisms from TLS, **you cannot reuse a TCP socket read/write loop directly for UDP**. When working with DTLS, think in datagrams, key epochs, record sequences, and message sequences rather than stream byte offsets.

## 2. Two kinds of "ordering" not to confuse

### 2.1. Record ordering (record sequence) and epoch

DTLS ties record ordering to an **epoch** so the active key state is unambiguous. In principle:

- **Epoch** distinguishes cryptographic key phases, such as before and after handshake/application keys take effect. A datagram protected by an old epoch's keys may arrive late after the receiver has switched to a new epoch.
- **Record sequence number** identifies records within each epoch, helping handle duplicates, overly stale packets, and protecting integrity/anti-replay.
- The receiver can maintain an anti-replay window. Records outside the window, duplicates, or unauthenticated records may be dropped. Do not interpret "discarded" as meaning the lower layer will retransmit automatically.
- Bit layout and sequence encoding **differ across versions**. RFC 9147 specifies epoch and sequence numbers for DTLS 1.3; do not apply 1.2 header decoding rules to 1.3.

**A record with a higher sequence number does not mean its handshake message may be processed before an earlier required message.** Record ordering and handshake ordering are two distinct problems.

### 2.2. Handshake message ordering (`message_seq`)

The DTLS handshake also includes **`message_seq`** to identify a message's logical position in the handshake. For instance, in a hypothetical flight:

```text
Logical order: Handshake M0 -> Handshake M1 -> Handshake M2

Actual UDP:       M2 -------->
                  M0 ------>
                  M1 ------------->

Receiver: may buffer M2, process M0, then M1, and only then process M2.
```

DTLS 1.2 includes `message_seq`, `fragment_offset`, and `fragment_length` fields in handshake headers; they enable handling out-of-order records and reassembling fragmented messages. DTLS 1.3 retains message sequences and corresponding handshake fragmentation. Each **datagram** does not necessarily hold exactly one **handshake message**: a large message may be fragmented, and a single datagram can carry multiple records.

Distinguish three cases:

1. **Reordering:** a fragment arrived but cannot yet be consumed because an earlier message is missing; it may be buffered within limits.
2. **Loss:** a fragment has not arrived; wait or trigger retransmission through the handshake mechanism.
3. **Duplication/replay:** a duplicate copy arrived; detect whether it was already processed and avoid re-applying handshake side effects.

Out-of-order messages **do not equate to corruption or an attack**; ordinary UDP networks cause them. Conversely, accepting arbitrary ordering without validating epoch, keys, integrity, and sequence numbers breaks the state machine.

## 3. What is a "flight" and why must handshakes retransmit?

A **flight** is the group of handshake messages one side sends before waiting for the next response/ACK. A simplified illustration:

```text
Client                           Server
  | ---- ClientHello ---------->  |
  |                               |
  | <------ [server flight] ------|
  |                               |
  | ---- [client final flight] -> |
  |                               |
  | <------- [ACK if needed] ---- |   (DTLS 1.3)
  v                               v
     Both sides move to application key state
```

This is a **conceptual diagram**, omitting full certificates, `CertificateVerify`, `Finished`, cookies, 0-RTT, or per-version cipher details.

If a datagram carrying a server flight fragment is lost:

```text
Client                           Server
  | ---- ClientHello ---------->  |
  | <--- ServerHello -----------  |
  | <--- fragment A -----------   |
  |       fragment B (LOST)  X    |
  | <--- fragment C -----------   |
  |                               |
  | [incomplete message]          | [awaiting response]
  |                               |
  | <-- retransmit needed part -- | (depends on version/mechanism)
```

**DTLS 1.2 (RFC 6347):** retransmits based on **flights and retransmission timers**. When a timeout expires without progress, the sender retransmits the needed flight. The receiver can buffer early fragments until reassembly completes. Tuning timeouts/backoff and retry caps is crucial to avoid infinite loops.

**DTLS 1.3 (RFC 9147):** adds **ACK records** for handshakes. ACKs report which handshake records were received and processed/buffered; the sender can identify unacknowledged parts for more targeted retransmission. RFC 9147 still uses flights/timers and does not turn every datagram into reliable TCP. This ACK is a **DTLS 1.3 mechanism**; never assume every DTLS 1.2 `SSLEngine` generates or exposes such ACKs to the application.

Upon receiving the next flight, the sender can usually infer the prior flight was implicitly acknowledged per protocol rules; in DTLS 1.3, the final flight and certain post-handshake messages require ACKs per the RFC. Do not build custom "ACK every UDP packet" timers at the application layer for handshake traffic: rely on the DTLS library's mechanism.

## 4. Handshake states at the protocol level and in Java

There are **two state descriptions** serving different purposes.

### 4.1. Logical DTLS 1.3 states in RFC 9147

The RFC describes a retransmission state machine with these states:

```text
PREPARING
   | prepare and save flight
   v
SENDING
   | send flight and arm timer
   v
WAITING ---- timer expired / incomplete ACK ----> SENDING
   |                                                ^
   | received next flight / suitable ACK            |
   v                                                |
PREPARING (next flight) ----------------------------+
   |
   v
FINISHED
```

**Practical interpretation:**

- `PREPARING`: constructs the flight and required structures.
- `SENDING`: transmits messages/fragments; if partial ACKs exist, already-acknowledged fragments may be omitted.
- `WAITING`: awaits ACKs or the next flight; retransmits on timer expiry; must also cap retries and total handshake duration.
- `FINISHED`: no longer waiting to complete this flight. Notably, RFC 9147 specifies rules for responding to retransmissions of the final flight when one side finishes before the other.

These state names are **not Java enum names**. They represent the protocol standard model for reading network behavior and designing operations.

### 4.2. `SSLEngineResult.HandshakeStatus` API states in JSSE

Java uses `javax.net.ssl.SSLEngine`, an API that does not read/write UDP directly. The caller moves bytes between the engine and `DatagramSocket`/`DatagramChannel` while running an event loop across these states:

| Value | What the application should do |
| --- | --- |
| `NEED_WRAP` | Call `engine.wrap(...)` to generate a DTLS packet and send the produced bytes over the datagram transport. |
| `NEED_UNWRAP` | Wait/receive a datagram from the peer, then call `engine.unwrap(...)` so the engine processes it. **When a DTLS handshake timer expires, you may need to call `wrap(...)` even while still in `NEED_UNWRAP`** so the provider retransmits the previous flight. |
| `NEED_UNWRAP_AGAIN` | Call `unwrap(...)` again to process **data already buffered inside the engine**; do not wait for a new datagram for this step. |
| `NEED_TASK` | Fetch `engine.getDelegatedTask()` and execute all tasks per the API, then resume the state loop. |
| `FINISHED` | Returned in the `wrap/unwrap` result when the handshake finishes. Typically not a long-lived state returned by `getHandshakeStatus()`. |
| `NOT_HANDSHAKING` | Engine is not handshaking; inspect outcomes, negotiated session, and application prerequisites before exchanging data. |

Alongside `HandshakeStatus`, each `wrap/unwrap` call returns `SSLEngineResult.Status`: `OK`, `BUFFER_OVERFLOW`, `BUFFER_UNDERFLOW`, `CLOSED`. Handle **both**, not just the handshake enum.

- `BUFFER_OVERFLOW`: destination buffer too small; grow per `SSLSession.getPacketBufferSize()`/`getApplicationBufferSize()` and configured caps, avoiding infinite loops.
- `BUFFER_UNDERFLOW`: not enough input bytes for a unit to decode. With datagrams, determine whether the datagram was truncated on receipt or lacks a valid component; do not treat UDP as a TCP stream by concatenating unrelated datagrams.
- `CLOSED`: shut down the engine and transport channel cleanly rather than continuing the handshake.

**Very common mistake:** `NEED_UNWRAP_AGAIN` does not mean packet loss and is not a request to receive UDP. It signals the engine still holds internally buffered handshake data from an out-of-order arrival. If the event loop blocks waiting on the socket, the handshake can stall even though the required data is already inside engine memory.

## 5. Runnable example: generating DTLS 1.2 ClientHello and triggering retransmission

This is a **real JSSE test** of handshake states and `wrap` output, opening no UDP ports and needing no external server. The program creates a client DTLS engine, emits `ClientHello`, simulates **dropping the first outbound datagram** (never sending it to a server), and calls `wrap` again to simulate a timer signaling that the previous flight may have been lost.

**Observation limits:** the program only verifies the client produces a handshake packet and a retransmission packet; it **does not** prove a full DTLS session completed, **does not** simulate server-side reordering, and **does not** replace a two-peer integration test.

Save file **`DtlsHandshakeStateDemo.java`**:

```java
import java.nio.ByteBuffer;
import javax.net.ssl.SSLContext;
import javax.net.ssl.SSLEngine;
import javax.net.ssl.SSLEngineResult;
import javax.net.ssl.SSLEngineResult.HandshakeStatus;

public class DtlsHandshakeStateDemo {
    private static final ByteBuffer EMPTY = ByteBuffer.allocate(0);

    private static void check(boolean yes, String what) {
        if (!yes) throw new AssertionError(what);
    }

    private static SSLEngineResult outbound(SSLEngine engine, ByteBuffer network)
            throws Exception {
        network.clear();
        SSLEngineResult result = engine.wrap(EMPTY.duplicate(), network);
        check(result.getStatus() == SSLEngineResult.Status.OK, "wrap status");
        return result;
    }

    public static void main(String[] args) throws Exception {
        SSLContext context = SSLContext.getInstance("DTLSv1.2");
        context.init(null, null, null);

        SSLEngine client = context.createSSLEngine("example.invalid", 4433);
        client.setUseClientMode(true);
        client.setEnabledProtocols(new String[] {"DTLSv1.2"});
        client.beginHandshake();

        System.out.println("after begin: " + client.getHandshakeStatus());
        check(client.getHandshakeStatus() == HandshakeStatus.NEED_WRAP,
                "expected initial NEED_WRAP");

        ByteBuffer packet = ByteBuffer.allocate(
                client.getSession().getPacketBufferSize());

        SSLEngineResult hello = outbound(client, packet);
        System.out.println("after ClientHello wrap: " + hello.getHandshakeStatus()
                + ", packet produced=" + (hello.bytesProduced() > 0));
        check(hello.bytesProduced() > 0, "no ClientHello datagram");
        check(client.getHandshakeStatus() == HandshakeStatus.NEED_UNWRAP,
                "expected NEED_UNWRAP");

        // Transport intentionally drops the first outbound datagram.
        // This demonstrates loss; no server receives the packet.
        SSLEngineResult retry = outbound(client, packet);
        System.out.println("after timer-triggered wrap: " + retry.getHandshakeStatus()
                + ", packet produced=" + (retry.bytesProduced() > 0));
        check(retry.bytesProduced() > 0, "no retransmit datagram");

        System.out.println("PASS retransmission produces a DTLS packet");
    }
}
```

Run with a **JDK whose SunJSSE supports DTLS 1.2**, such as JDK 17 or JDK 24:

```bash
javac -encoding UTF-8 --release 17 DtlsHandshakeStateDemo.java
java DtlsHandshakeStateDemo
```

Stdout observed on SunJSSE/JDK 24:

```text
after begin: NEED_WRAP
after ClientHello wrap: NEED_UNWRAP, packet produced=true
after timer-triggered wrap: NEED_UNWRAP, packet produced=true
PASS retransmission produces a DTLS packet
```

Meaning:

1. `beginHandshake()` transitions the client engine to needing handshake output.
2. `wrap(EMPTY, packet)` produces DTLS bytes for the UDP layer to send. `packet.clear()` prepares the destination buffer for each turn; for real transmission call `flip()` and send only the newly written slice.
3. Because no packet arrives from the server, the client stays in `NEED_UNWRAP`. That is a peer-waiting state, **not proof of an error**.
4. In a production loop, when the timer expires, the application layer calls `wrap` to ask the provider to resend needed handshake packets even while handshake status is `NEED_UNWRAP`. The example makes a direct `wrap` call to illustrate the timeout trigger; **it does not implement timers, backoff, or real UDP**.
5. `bytesProduced() > 0` confirms a DTLS packet was generated; it does not assert identical bytes across both calls or delivery to a server.

Some providers may support other versions, use different state ordering, or apply different retransmission rules. In real code, inspect `context.getSupportedSSLParameters().getProtocols()` or `engine.getSupportedProtocols()` and test against the target provider/JDK rather than expecting identical stdout across all environments. Do not configure `DTLSv1.3` on a provider that only has `DTLSv1.2`.

## 6. What must a real Java event loop handle?

On a server or client using `DatagramChannel`, the application owns socket I/O while JSSE handles cryptography. The orchestration loop can be pictured as follows (**pseudocode**: functions like `sendDatagram`/`receiveDatagram`/`growBuffer`/`scheduleTimeout` are the application's responsibility, not built-in Java APIs):

```text
engine.beginHandshake()
start handshake deadline and retransmission scheduler

while handshake is not done:
    hs = engine.getHandshakeStatus()

    if hs == NEED_TASK:
        execute all engine.getDelegatedTask() tasks
        continue

    if hs == NEED_WRAP:
        result = engine.wrap(emptyApplicationInput, outboundPacket)
        process buffer status
        if bytes produced: sendDatagram(outboundPacket)
        continue

    if hs == NEED_UNWRAP_AGAIN:
        result = engine.unwrap(emptyNetworkInput, inboundApplicationBuffer)
        process buffer status
        continue                 # No new UDP receive here

    if hs == NEED_UNWRAP:
        if an inbound UDP datagram is available:
            result = engine.unwrap(datagram, inboundApplicationBuffer)
            process buffer status
        else if retransmission timer expired:
            result = engine.wrap(emptyApplicationInput, outboundPacket)
            process buffer status
            if bytes produced: sendDatagram(outboundPacket)
            schedule next bounded retry
        else:
            wait for network or timer
        continue

    if hs == NOT_HANDSHAKING:
        verify negotiated session, then hand off to application data
        break

if deadline/retry budget exceeded: close engine and fail handshake
```

Key requirements for a real application:

- **Do not block the entire event loop** on socket reads if it must also fire timer signals. A timed wait or scheduled event loop keeps retransmissions working.
- **Preserve datagram boundaries**: send the exact `bytesProduced()` from each `wrap`, allocate proper buffers, and pass each received datagram to `unwrap`. Never assume a single `unwrap` always consumes the entire datagram, completes a whole handshake message, or immediately produces application data.
- **Run `NEED_TASK`** before waiting on further I/O. Tasks may perform certificate validation or cryptographic operations; skipping them stalls the handshake.
- **Handle `NEED_UNWRAP_AGAIN`** even without a network event, since JSSE may already have buffered an out-of-order message.
- **Respect `SSLEngineResult.Status`** and `ByteBuffer` positions (`clear/flip/compact` in the right places). Buffer bugs can look like "packet loss" when the fault is actually in application code.
- **Bound time and resources**: total handshake time, retransmission count, buffered message size, unauthenticated session count, queue depth, and CPU per peer.
- **Verify peer identity**: configure trust/key material and appropriate peer/endpoint identification; the demo makes no connection and supplies no authentication policy. Completing all handshake flights does not prove you authenticated the right server if trust/hostname checks were skipped.
- **Do not treat `SSLEngine` as a UDP-sending API**: `SSLContext` and `SSLEngine` neither know actual datagram addresses nor manage sockets. Hostname/port hints on engine creation do not connect a socket.

### Packet size, MTU, and fragmentation

To minimize IP fragmentation, the application should understand the real path/PMTU. JSSE provides `SSLParameters.setMaximumPacketSize(int)` to configure desired packet size on supporting implementations; inspect provider docs, actual limits, and encapsulation overhead. Setting datagrams too large increases the risk of dropping whole datagrams due to IP fragmentation or unsupported paths.

Handshake messages like certificates may exceed one datagram. DTLS handshakes provide **fragmentation/reassembly** to avoid relying on IP fragmentation. Still, receiver buffer allocation must be bounded to prevent resource exhaustion from untrusted traffic.

## 7. Detailed scenarios: same network glitch, two distinct outcomes

### 7.1. Out-of-order datagrams

Suppose the server sends two handshake fragments A then B, while the network delivers B before A:

```text
Server send:     A ----------> B --------->
Client receive:         B ----------> A
Client engine:         buffer B -> process A -> process B
                         |
                  NEED_UNWRAP_AGAIN may appear
```

The engine can buffer B for later processing; there is no need to assume a broken connection or immediately resend everything. The JSSE integration must **feed both datagrams into the engine**, continue the handshake loop, and handle `NEED_UNWRAP_AGAIN`. Internal buffering/reordering is the DTLS implementation's job, not manually sorting bytes or rewriting a handshake parser in application code.

**Proper test:** reorder **valid datagrams generated by a real engine/server** and verify the handshake still finishes without violating authentication; you cannot test this by scrambling random bytes inside an encrypted DTLS record.

### 7.2. Lost handshake fragment

If B is lost:

```text
Server send:     A -----> B -X->
Client receive:  A
Client state:    awaiting missing portion
Server state:    WAITING
Timer/ACK:       retransmits needed part per DTLS version
```

**DTLS 1.2** typically relies on timers/flight retransmission; **DTLS 1.3** can ACK received records to guide resending unacknowledged fragments. Once the receiver has complete data, it advances the handshake. Duplicate packets may arrive during retransmission; they must not be treated as a new handshake.

**Proper test:** drop a datagram carrying one fragment in a network shim, record retry/timeout counts, verify handshake completion within the retry budget, and confirm no buffer/timer leaks. When dropping an entire flight with no peer response, the test must terminate with a controlled timeout failure.

### 7.3. Lost application-data datagram after handshake

```text
Application:   send(data #1) -> send(data #2) -> send(data #3)
UDP receive:       data #1           X           data #3
```

DTLS still verifies the integrity of data #3 and can deliver it to the application; it is **not TCP**, so it neither waits for data #2 nor automatically resends data #2. If business logic requires completeness and ordering, the application/upper protocol needs message IDs, ACKs, retries, deduplication, or a transport with matching guarantees.

**Proper test:** after the handshake, intentionally drop application datagram #2 and verify the application does not mistake #3 for #2. Do not judge DTLS "broken" just because application message #2 is not automatically retransmitted.

### 7.4. Receiving duplicates/replays or old-epoch records

An attacker or the network may replay a previously sent record. DTLS must check authentication tags, epochs, and the replay window per version/configuration. The application must not duplicate business side effects merely because a datagram was replayed. For legitimate late records from an old epoch, RFCs specify handling/buffering/discarding rules depending on state and version; do not assume "smaller sequence number" is the only form of out-of-order arrival.

**Proper test:** replay a valid datagram after it has been consumed; verify it causes no repeated business state mutation. Test at the wire layer where needed, without assigning protocol semantics to parse failures on arbitrarily corrupted bytes.

## 8. DTLS 1.2 and 1.3: differences to keep clear

| Aspect | DTLS 1.2 — RFC 6347 | DTLS 1.3 — RFC 9147 |
| --- | --- | --- |
| Cryptographic basis | Tied to TLS 1.2 family and its handshake model. | Tied to TLS 1.3, changing key schedule and several handshake messages. |
| Handshake loss | Flight retransmission based on timeouts and response cues. | Keeps flight/timers **plus** ACK records for handshakes, allowing selective retransmission. |
| Ordering/fragmentation | Handshake carries `message_seq`, `fragment_offset`, `fragment_length`. | Continues ordering/reassembly mechanisms with 1.3's own framing and records. |
| Epoch/record | Uses epoch and record sequence for decryption/anti-replay. | Uses epochs tied to TLS 1.3 key phases; wire format/record protection differs from DTLS 1.2. |
| Address validation, anti-amplification | Cookie mechanism in DTLS 1.2 handshake. | Uses corresponding address validation, where `HelloRetryRequest` may carry a cookie; enforces standard anti-amplification limits. |
| Java JSSE/SunJSSE (JDK 24 per Oracle docs) | `DTLSv1.2` is supported and used in the runnable example. | Do not assume `DTLSv1.3` is supported by the current provider; pick a provider/implementation that explicitly advertises it. |

Having a new RFC does not prove every Java library implements it. Always distinguish **a standardized protocol** from **support in the runtime's currently installed provider**.

DTLS 1.3 also specifies rules regarding 0-RTT, epochs, and early packet responses. Use 0-RTT only when the library/application protocol supports it properly with anti-replay policies; never assume early data is equivalent to post-handshake data.

## 9. Network and state-machine test matrix to maintain

| Test | Fault injection | Observation / acceptance criteria |
| --- | --- | --- |
| Clean baseline | Two peers exchange DTLS normally | Handshake completes, peer authenticated, both agree on appropriate protocol/cipher. |
| ClientHello lost | Drop first datagram from client | Client stays `NEED_UNWRAP` before timeout; app triggers retransmission; handshake succeeds within retries. |
| Full server flight lost | Drop all datagrams of server's first flight | Retransmission happens per version; never hangs forever; if peer is truly gone, controlled timeout. |
| Single fragment lost | Drop one datagram of a multi-fragment handshake message | Partial message is not processed; reassembles after retransmission; no unauthenticated data exposed. |
| Reordered | Hold datagram A and deliver B before A | Engine handles properly, possibly via buffering/`NEED_UNWRAP_AGAIN`; handshake finishes once complete. |
| Duplicate | Deliver the same record twice | Does not create two sessions or apply side effects twice. |
| Replay / old epoch | Replay a record after a key state change | Record is authenticated/discarded per rules; no handshake state regression. |
| Small buffer | Supply smaller buffer than required | Handles `BUFFER_OVERFLOW`/`BUFFER_UNDERFLOW` within bounds; no silent byte loss. |
| Invalid cert/key | Use untrusted peer or wrong identity | Handshake fails; never reports success merely because flights were exchanged. |
| Small MTU | Cap datagrams and send a large handshake | Valid fragmentation/reassembly; does not rely on uncontrolled IP fragmentation. |
| Lost application data | Drop a protected application datagram | DTLS does not recover it like TCP; application logic handles the gap per contract. |
| Unreachable peer | Answer no datagrams | Bounded retries, timeout, clean release of sessions/buffers/timers. |
| Multiple peers | Peers with distinct IP/port and key states | Never mix up `SSLEngine`/sessions/timers across independent connections. |

Reliability tests require a **network shim** able to drop, delay, reorder, and duplicate **valid datagrams produced by two engines**; mutating random ciphertext bytes only tests integrity failure. For DTLS 1.3, run a matching matrix against a real DTLS 1.3 implementation to verify its specific ACK/flight semantics rather than extrapolating from SunJSSE DTLS 1.2 output.

**Metrics to record:** flights and datagrams sent, timer triggers, retransmitted packets, handshake completion latency, failure reasons, records dropped due to replay/buffer/epoch, and RAM used by incomplete handshakes. These distinguish real network issues from JSSE loop bugs.

## 10. Security notes when UDP is untrusted

- **DoS/amplification defense:** a server that has not verified the client's address can be abused to reflect large responses to a spoofed address. Enforce address validation/cookies, limit bytes sent before peer verification, and apply rate limits per standard/protocol.
- **Peer verification:** handshake `FINISHED` does not automatically prove the peer has the expected business identity if trust manager or endpoint identification is misconfigured. Avoid trust-all managers in production code.
- **Anti-replay is not business deduplication:** a DTLS-layer replayed record differs from a legitimate user sending two equivalent requests. Financial or state-mutating operations still need request IDs/idempotency where appropriate.
- **Early data and epoch state:** never hand application data to handlers before session security checks complete, even if records arrive early due to network reordering. 0-RTT has its own replay contract.
- **Memory and timeout bounds:** never buffer unbounded out-of-order packets, handshake fragments, or sessions awaiting certificates. Cap datagram sizes, retries/backoff, and concurrent incomplete sessions.
- **Do not misuse nonces/sequences:** leave record numbers, epochs, and keys to the DTLS implementation; never build custom crypto transport from `SSLEngine` byte dumps.
- **Do not guess versions:** verify allowed algorithms, provider, JDK, and cipher suites. DTLS 1.3 has different requirements, states, and mechanisms—not just swapping the string `"DTLSv1.2"` to `"DTLSv1.3"`.

### Common implementation bugs

1. **Waiting forever in `NEED_UNWRAP`:** the app blocks on the socket without a timer; the peer awaits retransmissions that are never sent.
2. **Ignoring `NEED_UNWRAP_AGAIN`:** the engine holds buffered handshake fragments, yet the app only wakes on new UDP traffic.
3. **Calling `wrap` only on `NEED_WRAP`:** misses retransmission triggers while in `NEED_UNWRAP` after a timeout in JSSE DTLS.
4. **Treating `FINISHED` as a sticky `getHandshakeStatus()` value:** `FINISHED` usually appears only on the completing operation's result; afterwards status may be `NOT_HANDSHAKING`.
5. **Ignoring `SSLEngineResult.Status`:** `BUFFER_OVERFLOW`/`BUFFER_UNDERFLOW` gets misdiagnosed as network packet loss.
6. **Using a `Socket` stream to simulate UDP:** discards datagram boundaries, yielding false conclusions about reordering and loss.
7. **Assuming RFC 9147 ACKs apply to all DTLS:** DTLS 1.2 and DTLS 1.3 have non-identical retransmission mechanisms.
8. **Equating "reliable handshake" with "reliable application data":** after a successful handshake, DTLS still does not guarantee every application datagram arrives in order.

## 11. Self-check questions

1. If datagram B of a handshake message arrives before A, how do you distinguish "out-of-order" from "lost"? When should it be buffered, when waited for, and when does a timer trigger retransmission?
2. Why do `record sequence number` and `message_seq` serve two distinct purposes? What does epoch solve when a packet from an older key state arrives late?
3. When `SSLEngine` returns `NEED_UNWRAP_AGAIN`, why should the loop not wait for a new datagram? Where is the data waiting to be processed?
4. When status is `NEED_UNWRAP` and no peer response arrives, who decides the timeout and which method is called so the provider gets a chance to retransmit?
5. DTLS 1.3 uses ACK records during handshakes. Are those ACKs for every application datagram? Distinguish handshake ACKs from business-level reliability.
6. Can a DTLS 1.2 `SSLEngine` running on Java 17 automatically understand DTLS 1.3 ACKs/epochs just because RFC 9147 has been standardized? Where would you verify that capability?
7. If the handshake completes yet peer identity was never properly checked, is the connection truly trustworthy for business traffic?

## Key takeaways

- DTLS secures datagrams over a transport lacking delivery/order guarantees; **handshakes must retransmit properly**, whereas application data loss/ordering is typically governed by the application layer.
- **Record sequence/epoch** support record protection and anti-replay; **message sequence/fragment offset** reassemble out-of-order handshake messages.
- **DTLS 1.2** uses flights/timers; **DTLS 1.3** adds handshake ACK records and finer-grained retransmission rules.
- Java `SSLEngine` **does not transport UDP itself**: the application supplies sockets, timers, buffers, task execution, and the event loop.
- In JSSE, `NEED_UNWRAP_AGAIN` must be processed immediately; on timeout even while `NEED_UNWRAP`, calling `wrap` can emit retransmission packets.
- Proper tests must **drop/reorder/duplicate valid DTLS datagrams** and inspect both protocol and API states.

### Applicable standards

- [IETF RFC 9147 — The Datagram Transport Layer Security (DTLS) Protocol Version 1.3](https://www.rfc-editor.org/rfc/rfc9147.html), especially sections on record numbers/epochs, handshake flights, ACKs, timers, and retransmission.
- [IETF RFC 6347 — Datagram Transport Layer Security Version 1.2](https://www.rfc-editor.org/rfc/rfc6347.html), especially handshake sequences, fragmentation, retransmission, and replay detection — still needed for DTLS 1.2 deployments.
- [Oracle Java SE 24 — JSSE Reference Guide](https://docs.oracle.com/en/java/javase/24/security/java-secure-socket-extension-jsse-reference-guide.html), sections **SSLEngine for DTLS**, **Handling Retransmissions**, and **NEED_UNWRAP_AGAIN**.
- [Oracle Java SE 24 — JDK Providers](https://docs.oracle.com/en/java/javase/24/security/oracle-providers.html), list of DTLS versions supported by SunJSSE.
- [Oracle Java SE 21 — SSLEngine API](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/javax/net/ssl/SSLEngine.html) and [SSLEngineResult.HandshakeStatus](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/javax/net/ssl/SSLEngineResult.HandshakeStatus.html).