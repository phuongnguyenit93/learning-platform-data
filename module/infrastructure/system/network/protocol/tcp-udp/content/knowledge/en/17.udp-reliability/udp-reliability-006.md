# Message Fragmentation and Resource-Bounded Reassembly

UDP preserves datagram boundaries but does not guarantee that datagrams arrive completely, in order, or only once. When an application message exceeds the datagram size suitable for the network path, the application can split the message into smaller datagrams. The receiver must then reassemble the fragments into a complete message.

Splitting and reassembling at the application layer requires an explicit protocol: message ID, fragment index, fragment count or offset, total message length, and rules for handling duplicate or out-of-order fragments. More importantly, the receiver must cap the number of in-flight assemblies, bytes held in memory, fragments per message, and state retention duration. Otherwise, a buggy or malicious sender can force the receiver to hold incomplete messages indefinitely and exhaust memory.

After this lesson, you will be able to:

- Distinguish IP fragmentation from application-layer message fragmentation.
- Design fragment headers using message ID, fragment index/offset, and total length.
- Choose datagram sizes based on MTU and avoid relying on IP fragmentation.
- Reassemble out-of-order fragments, discard duplicates, and handle conflicting metadata.
- Bound memory, concurrent assemblies, fragment counts, and wait timeouts.
- Evaluate complete-message loss probability when all fragments are required.
- Add ACK/retransmission, authentication, and anti-replay when reliability is required.
- Inspect fragmentation/reassembly using Wireshark, tcpdump, and application metrics.

## 1. Why fragment UDP messages?

UDP sends one datagram per logical send. If an application message exceeds the UDP payload size that fits the path MTU, IP may have to fragment the packet, or the packet may be dropped if it exceeds path limits.

IP fragmentation splits an IP packet into fragments for reassembly at the destination. Applications have no direct control over those fragment boundaries, and losing a single fragment prevents the entire IP datagram from being reassembled. With IPv6, routers do not fragment packets on behalf of senders; the source must size packets appropriately, typically using Path MTU Discovery.

Application-layer message fragmentation is different: the application constructs multiple UDP datagrams, each carrying a piece of the message and metadata so the receiver can reassemble it. This lets the receiver know which piece belongs to which message, measure missing pieces, enforce resource limits, and selectively retransmit if supported by the protocol.

| Characteristic | IP fragmentation | Application-layer message fragmentation |
|---|---|---|
| Who splits? | IP layer at source or IPv4 routers per protocol rules | Application or protocol above UDP |
| Fragment metadata | IP fragment offset/identification/flags | Application-defined message ID, index/offset, total length, and metadata |
| What does the app see? | Usually only the datagram after successful IP reassembly | Sees each fragment datagram and reassembles the message itself |
| Missing fragment handling | IP does not deliver an incomplete datagram up to UDP | Application can time out, request retransmission, or drop the assembly |
| Resource limits | Managed by the IP stack | Application must bound state and memory itself |

Splitting at the application layer does not automatically make data reliable. UDP can still lose, duplicate, or reorder individual fragments; recovery logic must be designed separately.

## 2. Choosing fragment size based on MTU

MTU (Maximum Transmission Unit) is the maximum link-layer packet size that can be carried over a link. On standard Ethernet, the IP MTU is typically 1500 bytes, though tunnels, VPNs, PPPoE, overlays, and other paths can reduce the MTU.

The application payload size inside a UDP datagram must account for all headers:

\[
UDP\ payload \leq Path\ MTU - IP\ header - UDP\ header - App\ fragment\ header
\]

With IPv4 and no IP options, the IP header is typically 20 bytes; the UDP header is 8 bytes. If Path MTU is 1500 bytes and the application fragment header is 12 bytes, the maximum fragment payload by simple subtraction is 1460 bytes. That is only the limit for a path with that MTU; tunnels or extension headers shrink the available budget.

When exact Path MTU is unknown, many Internet-facing UDP protocols pick a conservative datagram payload around 1200 bytes or lower depending on overhead and compatibility goals. That number is a pragmatic choice for some environments, not a universal MTU. Measure or use proper PMTU discovery when high performance is required.

Avoid targeting the theoretical maximum UDP size and assuming every path can carry it. Oversized datagrams risk fragmentation or being dropped by networks that block fragments. Multiple IP fragments also increase the probability that the entire datagram is lost if just one fragment fails to arrive.

## 3. Designing an application-layer fragment header

A minimal reassembly protocol needs to define the following fields:

| Field | Purpose |
|---|---|
| Message ID | Distinguishes large messages transmitted concurrently |
| Fragment index or offset | Identifies the fragment's position within the message |
| Fragment count or total length | Determines when all parts are received and the expected final length |
| Payload length | Validates the actual size of the fragment |
| Version/flags | Allows format extensibility and needed attributes |
| Integrity/authentication tag | Detects intentional tampering when using appropriate cryptography |

Example of a simple 12-byte header:

```text
  0               31 32       47 48       63 64              95
 +------------------+-----------+-----------+------------------+
 | Message ID (32b) | Index(16) | Count(16) | Total Length(32) |
 +------------------+-----------+-----------+------------------+
 | Fragment payload ...                                      |
 +-----------------------------------------------------------+
```

In this example, fragment index starts at 0. If every fragment except the last has a fixed payload size `chunk_size`, the fragment's position can be computed as `index * chunk_size`. If fragments have variable sizes, use explicit byte offsets and lengths to define the byte range.

Fields must be encoded in the byte order specified by the protocol, typically network byte order (big-endian). The receiver must check datagram length before reading header fields and never blindly trust sender-declared metadata.

## 4. Reassembly rules must be explicit

The receiver needs an assembly state per appropriate key, typically `(peer identity, message ID)` or an authenticated session identifier combined with `message ID`. Avoid using a global `message ID` alone if multiple senders can pick the same values.

A basic reassembly workflow:

1. Verify the datagram is long enough to contain the header.
2. Validate version, message ID, index, count, total length, and payload length.
3. Compute expected fragment count and valid size for the current fragment.
4. Look up or create an assembly within allowed count limits.
5. Store the fragment at its corresponding position; do not assume fragments arrive in order.
6. If the fragment already exists, discard identical duplicates; if metadata or content at the same position conflicts, drop the assembly or flag an error per policy.
7. Once all fragments arrive, assemble by index/offset and verify total length.
8. Delete assembly state and free memory before or immediately after passing the complete message to the next stage.
9. If the deadline expires with missing fragments, discard the assembly and record metrics.

Never pass partial messages to business logic if the protocol requires complete messages. If the application supports streaming, design explicit framing and semantics rather than treating an incomplete assembly as valid data.

## 5. Example of reassembling out-of-order fragments

Suppose a message is 2,500 bytes and the fixed fragment payload size is 1,000 bytes. The sender creates three fragments:

| Fragment | Index | Byte range | Payload length |
|---|---:|---|---:|
| A | 0 | 0–999 | 1,000 bytes |
| B | 1 | 1000–1999 | 1,000 bytes |
| C | 2 | 2000–2499 | 500 bytes |

If the receiver gets C, A, then B, it stores each piece by index. When B arrives, all three fragments are present and the receiver assembles A + B + C. Arrival order does not affect byte order in the final message.

```mermaid
sequenceDiagram
    participant S as Sender
    participant R as Receiver
    S->>R: Message 42, fragment 2/3
    Note over R: Store index 2; missing 0 and 1
    S->>R: Message 42, fragment 0/3
    Note over R: Store index 0; missing 1
    S->>R: Message 42, fragment 1/3
    Note over R: All 3 fragments received; assemble by index
    R->>R: Verify total length = 2500
    Note over R: Deliver complete message to application
```

If fragment 1 never arrives, the receiver cannot treat the message as complete. It must wait until timeout, request retransmission per protocol, or discard the assembly.

## 6. Duplicate, missing, and conflicting fragments

UDP does not eliminate duplicate datagrams. A fragment may be resent by the application, or the network/application may create duplicates. The receiver should define a policy for each case:

- **Identical duplicate:** same message ID, index, and content; ignore without counting bytes again.
- **Conflicting duplicate:** same position but different payload; treat as a protocol error or suspicious event and abort the assembly.
- **Out-of-order fragment:** store at the right position and wait for remaining fragments.
- **Missing fragment:** wait until deadline; then drop the assembly or signal retransmission.
- **Conflicting metadata:** same message ID but different count or total length; never merge two versions into the same assembly.
- **Out-of-bounds fragment:** index greater than or equal to count, offset exceeding total length, or payload exceeding limits; reject immediately.

If the protocol uses byte offsets instead of indices, define how overlapping regions are handled. The simplest and safest rule is rejecting the assembly when overlapping fragments mismatch or metadata is inconsistent, rather than letting the outcome depend on arrival order.

## 7. Resource limits are mandatory

A receiver must never allocate memory based on packet-declared `total_length` or `fragment_count` before validating limits. If a datagram claims a multi-gigabyte message or millions of fragments, direct allocation can exhaust process RAM.

Recommended limits:

- **Maximum message size:** cap on the assembled message size.
- **Maximum fragment count:** cap on fragments per message.
- **Maximum assembly count:** cap on concurrently assembling messages.
- **Per-peer quota:** cap on active assemblies and buffered bytes per peer.
- **Global memory budget:** total fragment bytes buffered across all peers.
- **Idle timeout:** how long an assembly may go without receiving a new fragment.
- **Maximum lifetime:** maximum age since the first fragment arrived, even if a sender trickles fragments to keep the assembly alive.
- **Rate limit:** cap on new message ID creation and incoming fragments from a peer or source group.
- **Bounded completed-message queue:** prevent shifting pressure from reassembly into an unbounded application queue.

When limits are reached, the receiver needs a consistent policy: reject new assemblies, evict expired or least-active assemblies, throttle the sender if feedback exists, or drop by priority. Record aggregate metrics; avoid logging every bad packet because a log storm can overload the host further.

### 7.1. Why are both idle timeout and maximum lifetime needed?

Idle timeout frees an assembly when no new fragment arrives for a period. However, a sender could trickle one small fragment periodically just before the idle timeout expires to keep state pinned forever. Maximum lifetime caps total assembly survival time from creation.

Timeouts must align with RTT, sending rate, fragment count, and application requirements. Too short falsely drops slow messages; too long retains memory for messages that will never finish.

## 8. Python example: fragmenting with a fixed header

The following code creates fragments with Message ID, index, count, and total length. It uses a fixed payload chunk size to calculate fragment offsets, allowing the receiver to verify expected sizes.

```python
import math
import struct

HEADER = struct.Struct("!IHHI")  # message_id, index, count, total_length
CHUNK_SIZE = 1000
MAX_FRAGMENTS = 256
MAX_MESSAGE_SIZE = MAX_FRAGMENTS * CHUNK_SIZE


def fragment_message(message_id: int, data: bytes):
    if len(data) > MAX_MESSAGE_SIZE:
        raise ValueError("message too large")

    count = max(1, math.ceil(len(data) / CHUNK_SIZE))
    if count > MAX_FRAGMENTS:
        raise ValueError("too many fragments")

    packets = []
    for index in range(count):
        start = index * CHUNK_SIZE
        part = data[start:start + CHUNK_SIZE]
        header = HEADER.pack(message_id, index, count, len(data))
        packets.append(header + part)

    return packets
```

`CHUNK_SIZE=1000` is only an example leaving room for UDP, IP, and application headers over common MTU paths. Production systems must size chunks based on actual Path MTU and real overhead, rather than treating 1000 as universally optimal.

## 9. Python example: bounded reassembly

The example below illustrates key checks: size/count limits, global and per-peer assembly caps, total retained bytes, duplicates, conflicting metadata, and timeouts. This is an educational sample; production systems require fragment authentication, metrics, eviction policies, and testing under load.

```python
import math
import struct
import time

HEADER = struct.Struct("!IHHI")
CHUNK_SIZE = 1000


class BoundedReassembler:
    def __init__(self):
        self.max_message = 256 * CHUNK_SIZE
        self.max_fragments = 256
        self.max_assemblies = 1024
        self.max_assemblies_per_peer = 32
        self.max_bytes_global = 16 * 1024 * 1024
        self.max_bytes_per_peer = 512 * 1024
        self.idle_timeout = 3.0
        self.max_lifetime = 10.0
        self.items = {}
        self.bytes_global = 0
        self.bytes_by_peer = {}

    def _remove(self, key):
        state = self.items.pop(key, None)
        if state is None:
            return
        peer = key[0]
        self.bytes_global -= state["bytes"]
        self.bytes_by_peer[peer] = self.bytes_by_peer.get(peer, 0) - state["bytes"]
        if self.bytes_by_peer[peer] <= 0:
            self.bytes_by_peer.pop(peer, None)

    def expire(self, now=None):
        now = time.monotonic() if now is None else now
        expired = [
            key for key, state in self.items.items()
            if now - state["last"] > self.idle_timeout
            or now - state["created"] > self.max_lifetime
        ]
        for key in expired:
            self._remove(key)

    def add(self, peer, packet, now=None):
        now = time.monotonic() if now is None else now
        self.expire(now)

        if len(packet) < HEADER.size:
            return None

        message_id, index, count, total = HEADER.unpack_from(packet)
        payload = packet[HEADER.size:]

        if total > self.max_message or count < 1 or count > self.max_fragments:
            return None
        expected_count = max(1, math.ceil(total / CHUNK_SIZE))
        if count != expected_count or index >= count:
            return None

        offset = index * CHUNK_SIZE
        expected_size = min(CHUNK_SIZE, total - offset)
        if total == 0:
            expected_size = 0
        if len(payload) != expected_size:
            return None

        key = (peer, message_id)
        state = self.items.get(key)

        if state is None:
            peer_count = sum(1 for existing in self.items if existing[0] == peer)
            if len(self.items) >= self.max_assemblies:
                return None
            if peer_count >= self.max_assemblies_per_peer:
                return None
            state = {
                "count": count,
                "total": total,
                "parts": {},
                "bytes": 0,
                "created": now,
                "last": now,
            }
            self.items[key] = state
        elif state["count"] != count or state["total"] != total:
            self._remove(key)
            return None

        previous = state["parts"].get(index)
        if previous is not None:
            if previous != payload:
                self._remove(key)
            return None

        peer_bytes = self.bytes_by_peer.get(peer, 0)
        if self.bytes_global + len(payload) > self.max_bytes_global:
            if state["bytes"] == 0:
                self._remove(key)
            return None
        if peer_bytes + len(payload) > self.max_bytes_per_peer:
            if state["bytes"] == 0:
                self._remove(key)
            return None

        state["parts"][index] = payload
        state["bytes"] += len(payload)
        state["last"] = now
        self.bytes_global += len(payload)
        self.bytes_by_peer[peer] = peer_bytes + len(payload)

        if len(state["parts"]) != count:
            return None

        message = b"".join(state["parts"][i] for i in range(count))
        self._remove(key)
        if len(message) != total:
            return None
        return message
```

In this example, `peer` must be a hashable identifier such as the `(source_ip, source_port)` tuple from the socket. `message_id` must be generated so it does not collide with active messages from the same peer. The sample counts payload bytes; real implementations must also budget for dictionaries, objects, and per-fragment metadata. The sample lacks sender authentication and does not cache completed message IDs; production requires authentication, rate limiting, and a bounded replay/deduplication window so stale fragments cannot recreate an assembly or replay an already-processed operation.

A production implementation should also avoid scanning all assemblies on every packet at scale; an expiry heap/timing wheel and per-peer structures can be used. Check for race conditions if multiple threads update the same reassembler concurrently.

## 10. Calculating multi-fragment message loss probability

If a message requires all `n` fragments and each fragment has loss probability `p`, assuming independent losses, the probability of receiving all fragments is:

\[
P(complete) = (1-p)^n
\]

Thus the probability of an incomplete message is:

\[
P(incomplete) = 1 - (1-p)^n
\]

For example, if each fragment has a 1% loss probability and a message requires 20 fragments:

\[
P(incomplete) = 1 - 0.99^{20} \approx 18.2\%
\]

This is a simplified model assuming independent loss and no retransmission. Real packet losses can correlate in bursts or congestion, so actual rates may differ. Nonetheless, the core conclusion holds: the more fragments required, the greater the chance at least one fragment goes missing.

Therefore, keep messages as small as possible, avoid over-fragmenting, and only use reassembly when the benefit of large messages outweighs state overhead, latency, and single-fragment loss risk.

## 11. Adding reliability: ACK, retransmission, and deadlines

If the application requires messages to arrive completely, the receiver can send an application-layer ACK once all fragments are received and validated. The sender retains the message for a bounded period and retransmits unacknowledged fragments or the entire message depending on the protocol.

A design can include:

- A `message ID` unique within the session scope.
- Fragment bitmap or SACK-like ranges to report received fragments.
- Authenticated ACK/NACK to prevent forged packets from manipulating the sender.
- Retransmission timer with exponential backoff and attempt limits.
- Message deadline to discard expired data.
- Idempotency key so retries do not execute business actions multiple times.
- Congestion control/rate control so retransmissions do not worsen congestion.

Avoid ACKing individual fragments without an overarching policy: ACKs can be lost, and duplicates or reordering still happen. Clearly specify whether the ACK confirms “buffered,” “fully reassembled,” or “processed successfully.” Those three states carry different meanings.

If real-time data has expired, retransmitting can cause more harm than dropping the piece. For example, an old video frame may be useless once a newer frame has arrived. For transactions or control commands, higher reliability and application-layer confirmation are required.

## 12. Protecting reassembly against malicious packets

Reassembly is an easy target for abuse because the receiver must hold state for incomplete data. A sender can fabricate many message IDs, send a single fragment per ID, and abandon the rest. Without limits, the receiver accumulates many nearly empty assemblies and exhausts memory.

Protections:

1. **Authenticate early:** verify MAC/AEAD on fragments before allocating long-lived state when the protocol permits; or use DTLS/QUIC appropriately.
2. **Enforce size bounds:** reject out-of-range `total_length`, count, index, and payload immediately while parsing headers.
3. **Per-peer and global quotas:** prevent a single source from exhausting memory while also defending against distributed sources.
4. **Two-tier timeouts:** idle timeout plus maximum lifetime to avoid holding state forever.
5. **Rate limits:** limit new message IDs and fragments per untrusted peer or source group.
6. **Never allocate from untrusted metadata:** store only actual received fragments and assemble once complete; avoid allocating gigabytes based on `total_length`.
7. **Do not trust source IP alone:** UDP source addresses can be spoofed in some networks; use session authentication or cookies/tokens where appropriate.
8. **Bound post-assembly work:** completed messages must still pass through bounded queues and format validation.

If fragments include an authentication tag, the tag must cover at least critical headers and payload so attackers cannot modify message ID, index, count, or total length. UDP checksums alone do not protect reassembly state against intentional tampering.

## 13. Analysis with Wireshark and tcpdump

For application-layer fragmentation protocols, Wireshark by default sees only UDP datagrams unless a dissector exists for the custom format. Without a dissector, inspect payloads in hex or use Decode As where appropriate.

Basic filters:

```text
udp.port == 9000
udp.length > 1000
ip.flags.mf == 1
ip.frag_offset > 0
```

The last two filters relate to IPv4 fragmentation, not application-defined fragment headers. To trace application fragments, read Message ID, index/count, or offset in the payload.

When investigating:

- Filter by peer and message ID.
- Sort datagrams by timestamp, then check fragment indices.
- Look for missing indices, duplicates, or conflicting metadata.
- Compare captures on sender and receiver.
- Correlate with application timeout/reassembly-drop metrics.
- Check whether UDP datagram sizes exceed Path MTU and trigger IP fragmentation.

On Linux, save a capture:

```bash
sudo tcpdump -nn -i any 'udp port 9000' -s 0 -w udp-reassembly.pcap
```

Captures alone cannot prove the application successfully reassembled a message. Reassembler logs or metrics are needed, such as `assemblies_started`, `assemblies_completed`, `fragments_duplicate`, `fragments_invalid`, `assemblies_expired`, `reassembly_bytes`, and `reassembly_drops`.

## 14. Design and troubleshooting workflow

When building or investigating a UDP message fragmentation protocol:

1. **Define message limits:** choose maximum message size based on business needs and memory budget.
2. **Determine Path MTU:** calculate max payload after IP, UDP, and application headers; avoid IP fragmentation.
3. **Define fragment header:** version, message ID, index/offset, count/total length, and authentication tag if required.
4. **Define semantics:** duplicates, out-of-order, missing, conflicting overlaps, and completion conditions.
5. **Set quotas:** per-peer, global, max assemblies, max fragments, memory bytes, and completed queue.
6. **Set timers:** idle timeout, maximum lifetime, and message deadline.
7. **Protect state:** authentication, rate limiting, anti-replay, and never allocating from untrusted metadata.
8. **Measure loss:** use sequence/message IDs and sender/receiver metrics.
9. **Test faults:** inject loss, duplicates, reordering, spoofed fragments, colliding message IDs, and bursts in a lab.
10. **Verify:** check memory, assembly expiry, completion rate, retransmissions, latency, and throughput.

| Symptom | Possible cause | Remediation |
|---|---|---|
| Many assemblies expire, each missing a few fragments | Packet loss or sender failed to send all fragments | Capture both ends, measure loss, and check ACK/retries |
| Reassembly memory grows continuously | Missing timeouts/quotas or too many new message IDs | Enforce per-peer/global limits and maximum lifetime |
| Same message ID has differing count/total length | Sender bug, ID collision, or spoofed packet | Drop assembly, authenticate headers, and verify ID scope |
| Fragments arrive repeatedly | Retransmissions or duplicate delivery | Ignore identical duplicates; drop assembly on conflicting content |
| Datagrams get IP-fragmented | Application payload exceeds Path MTU | Reduce fragment payload and check PMTU |
| Low completion rate despite small packet loss | Single message requires too many fragments | Reduce fragment count, improve recovery, or use an appropriate transport |
| High CPU during reassembly | Too many assemblies, copies, or timeout scans | Bound state, use efficient expiry structures, and batch processing |

## 15. When should you avoid building fragmentation/reliability yourself?

A custom fragmentation protocol adds significant complexity: framing, reassembly, timeouts, ACKs, retransmissions, congestion control, authentication, replay protection, and state management. If the application needs large, ordered, reliable data transfers, TCP is usually a simpler choice.

If multiplexing, encryption, loss recovery, and congestion control over UDP are needed, evaluate QUIC. If you need UDP datagram security with appropriate semantics, DTLS may fit. For real-time streaming, RTP and suitable feedback/recovery mechanisms may be better than designing an entire protocol from scratch.

Application-layer UDP fragmentation makes sense when:

- Datagrams are small, tightly bounded, and need explicit message semantics.
- The application requires custom deadline control, drop policies, or selective retransmission.
- Quotas, authentication, and congestion response can be fully designed and tested.
- Protocol complexity is acceptable and operational telemetry is in place.

## 16. Common misconceptions

- **“Splitting a message into fragments makes UDP reliable.”** Fragmentation only enables reassembly; loss detection and recovery are still needed for reliability.
- **“IP fragmentation and application fragmentation are the same.”** The IP stack reassembles IP fragments; the application reassembles datagrams by message ID/index.
- **“Only fragment count is needed.”** You must define message ID, index/offset, total length, valid sizes, and duplicate rules.
- **“Out-of-order fragments are an error.”** They can be stored by index and assembled in order once all pieces arrive.
- **“Allocate `total_length` as soon as the first fragment arrives.”** Untrusted UDP metadata can demand huge memory; validate limits first and prefer storing only received pieces.
- **“Timeouts alone protect memory.”** You also need limits on active assemblies, global bytes, per-peer quotas, and maximum lifetime.
- **“UDP checksums protect fragments from tampering.”** Checksums are not cryptographic authentication; use MAC/AEAD or secure transports when needed.
- **“A packet capture showing all fragments means the application reassembled them.”** Verify via reassembler metrics/logs and processing queues.
- **“Smaller fragments are always safer.”** More fragments increase header overhead and the chance that at least one fragment is lost.

## 17. Key takeaways

Application-layer UDP message fragmentation requires a header defining message ID, index/offset, count or total length. Receivers must handle out-of-order, duplicate, missing, and conflicting-metadata fragments. Size payloads to Path MTU to avoid IP fragmentation; more fragments raise overhead and incomplete-message probability.

Reassembly must enforce limits on message size, fragment count, concurrent assemblies, global and per-peer memory, idle timeout, and maximum lifetime. Never allocate from untrusted metadata and never treat UDP checksums as authentication. If reliability is required, add ACK/retransmission, deadlines, congestion control, and idempotency—or select an established transport such as TCP, QUIC, or DTLS. Use sequence/message IDs, two-ended captures, and reassembler metrics to pinpoint missing pieces and drop locations.
