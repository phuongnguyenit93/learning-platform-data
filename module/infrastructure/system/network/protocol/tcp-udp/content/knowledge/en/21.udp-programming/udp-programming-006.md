# Managing Sequence Numbers, Duplicates, and Expired Data

UDP transfers independent datagrams. Datagrams can be lost, arrive out of order, or be delivered multiple times; UDP has no transport-layer sequence number, reordering buffer, or duplicate suppression mechanism for applications. If message ordering and data freshness matter, the application protocol must manage them itself.

Three mechanisms commonly work together:

- **Sequence number** indicates a message's position within a data stream.
- **Duplicate suppression** identifies messages that have already been processed to avoid repeating execution.
- **Expiry/deadline** determines until when a message remains valid; stale data can be discarded even if it was never received before.

Not every application needs all three. For latest-state telemetry, a sequence number and a drop-stale policy may suffice. For control commands requiring confirmation, you also need a message ID, deduplication, and result ACKs. For real-time audio/video, deadlines are often more important than attempting to recover every packet.

## 1. Why Does UDP Need Application-Layer Sequence Numbers?

The UDP header contains only source port, destination port, length, and checksum. It has no sequence number field to order application datagrams. IP also does not provide delivery ordering for independent datagrams.

Suppose a sender emits three state updates:

```text
Sender sends:     seq=100  position A
                  seq=101  position B
                  seq=102  position C

Receiver gets:    seq=102, seq=100, seq=101
```

If processed strictly in arrival order, the receiver would apply state C and then overwrite it with older states A and B. Sequence numbers allow the receiver to recognize that `102` is newer and discard older updates.

Sequence numbers also help detect gaps. If the receiver gets `100` and then `102`, it knows `101` has not appeared in the observed stream yet. However, a gap does not necessarily mean permanent loss: datagram `101` might just be delayed and arrive later.

## 2. Designing an Application Header for Datagrams

A simple header can carry the following fields:

| Field | Purpose |
| --- | --- |
| `session_id` or `epoch` | Distinguishes one sending session from a previous one, especially after a process restart |
| `sequence_number` | Numbers messages within a logical stream |
| `message_id` | Uniquely identifies a request for deduplication; may share a role with sequence under suitable rules |
| `sent_at` or `ttl` | Data age information if the protocol needs to evaluate freshness |
| `message_type` | Distinguishes updates, commands, ACKs, or other message types |
| `payload_length` | Validates size and framing inside the datagram |

Conceptual message example:

```text
version=1
session_id=0x8A31...
sequence_number=102
message_type=POSITION_UPDATE
ttl_ms=250
payload={x: 12.5, y: 7.0}
```

Both endpoints must agree on the size and byte order of binary fields. With UDP, each datagram already has its own boundary; the application header adds metadata to manage message streams and application state.

Sequence numbers should be tracked independently per logical stream and per sending direction. If multiple senders send to one receiver, pair the sequence with the sender identity/session ID; never compare sequences from two different senders as if they belonged to one stream.

## 3. Choosing Sequence Number Width and Handling Wraparound

Sequence numbers can be 32-bit or 64-bit integers. A 32-bit integer saves four bytes but wraps around after `2^32` values. A 64-bit integer makes wraparound unlikely within the practical lifetime of many applications at the cost of a larger header.

With 32-bit integers, after `0xFFFFFFFF` the next value wraps back to `0`. Therefore, you cannot always use ordinary integer comparison to decide which sequence is newer.

A common serial-number arithmetic rule considers `a` newer than `b` if their modulo `2^32` distance lies in the first half of the number space:

\[
0 < (a-b)\bmod 2^{32} < 2^{31}
\]

This rule only distinguishes ordering when the active sequence window is smaller than half the number space. If two values are separated by exactly half the space, their ordering is undefined under this rule.

Example:

```text
... 0xFFFFFFFE, 0xFFFFFFFF, 0x00000000, 0x00000001 ...
```

After `0xFFFFFFFF`, `0x00000000` is the next sequence, not stale data. For new protocols, a 64-bit sequence number is often simpler if the header overhead is acceptable. Regardless of width, you need a session/epoch to distinguish repeated sequence numbers after a sender restarts.

## 4. Distinguishing Duplicate Packets from Duplicate Messages

A datagram can appear multiple times because the sender retried after missing an ACK, the network duplicated a packet, or the application re-sent a request. The receiver must determine whether two datagrams represent the same message.

| Case | Sign | Common handling |
| --- | --- | --- |
| Identical datagram re-sent | Same session and sequence/message ID | Drop duplicate or resend stored ACK/result |
| Same sequence but different payload | Sender bug, reused ID, or spoofing | Do not treat as a valid duplicate; log protocol error and check authentication |
| Stale sequence arriving late | Sequence older than the latest window position | Discard if data is expired or outside the acceptance window |
| Two senders using the same sequence | Same sequence but different session/sender | Treat as two independent streams |

Comparing payloads alone is insufficient: two distinct valid messages can have identical contents. Use a protocol-defined stable ID to identify requests. Conversely, never trust a sequence number as proof of sender authenticity; if data arrives over an untrusted network, authenticate messages using DTLS, MAC, or an appropriate mechanism.

## 5. Duplicate Suppression with a Sliding Window

Receivers typically store only recent history rather than keeping every ID ever seen since application startup. A **sliding window** maintains the highest observed sequence along with a bitmap for a fixed number of trailing positions.

Example 8-sequence window:

```text
Highest sequence = 105

Sequence:  98  99 100 101 102 103 104 105
Seen:       .   .   1   1   0   1   1   1

102 not yet seen; 100, 101, 103, 104, 105 already seen.
```

When a sequence newer than `105` arrives, the window slides forward. Bits that fall outside the window are discarded. When a sequence within the window arrives, the receiver checks the corresponding bit: if already set, it is a duplicate; otherwise it marks the bit as seen. Sequences too old to fit in the window are usually dropped.

Python example for 32-bit sequences:

```python
MASK = 0xFFFFFFFF
HALF_RANGE = 0x80000000

def is_newer(a: int, b: int) -> bool:
    """True if a is newer than b under 32-bit serial arithmetic."""
    distance = (a - b) & MASK
    return 0 < distance < HALF_RANGE

class SequenceWindow:
    def __init__(self, width=64):
        if width <= 0 or width >= HALF_RANGE:
            raise ValueError("invalid window width")
        self.width = width
        self.highest = None
        self.bitmap = 0

    def accept(self, seq: int) -> bool:
        seq &= MASK
        if self.highest is None:
            self.highest = seq
            self.bitmap = 1
            return True

        if is_newer(seq, self.highest):
            shift = (seq - self.highest) & MASK
            if shift >= self.width:
                self.bitmap = 1
            else:
                self.bitmap = ((self.bitmap << shift) | 1) & ((1 << self.width) - 1)
            self.highest = seq
            return True

        distance_back = (self.highest - seq) & MASK
        if distance_back >= self.width:
            return False  # Too old, outside the window

        bit = 1 << distance_back
        if self.bitmap & bit:
            return False  # Sequence already received

        self.bitmap |= bit
        return True
```

`accept()` returns `True` when the sequence falls within the window and has not been recorded yet; it returns `False` for duplicates or overly old sequences. This is a deduplication filter example, not a message reorderer. It also does not authenticate the payload or session ID; in production, each sender/session needs its own window and must handle cases where the same sequence arrives with a different payload. For commands with side effects, do not mark a request complete before the operation and dedup result are recorded consistently; if processing fails mid-way, retries should be able to proceed or query a `pending` state.

## 6. Reordering and the Reorder Buffer

Sequence numbers indicate expected order, but the application must choose how to handle out-of-order datagrams.

There are two basic strategies:

- **Process immediately:** handle on arrival; suited for independent messages or latest-state updates that supersede older ones.
- **Reorder buffer:** hold early-arriving datagrams in a buffer until missing sequences arrive, then deliver in order to the application.

Example where the receiver expects `201` but receives `202`:

```text
Expected = 201
Receive 202 -> buffer temporarily in reorder buffer
Receive 201 -> deliver 201, then deliver 202
```

If `201` never arrives, the receiver cannot wait forever. A reorder timeout or deadline is required. Upon expiration, the application can skip the gap and advance from a newer sequence, flag missing data, or request retransmission if the message still matters.

The reorder buffer must have bounded capacity and a bounded sequence lookahead range. Otherwise, a sender can trigger unbounded memory growth by sending sequences far in the future or creating many gaps.

## 7. Expired Data: TTL and Deadlines

Sequence numbers answer “which message is newer than another?”, whereas expiry answers “is this message still worth processing?”. These two are not the same.

A message with a newer sequence can still be expired due to network delays or sitting in a queue for too long. Conversely, a message with a lower sequence may still be needed if it is a missing chunk of an ordered file transfer.

Ways to represent data age:

| Approach | Meaning | Notes |
| --- | --- | --- |
| Relative TTL | Message remains valid for a duration after a defined reference point | Both ends must agree on when the TTL starts |
| Absolute deadline | Final timestamp at which the message remains valid | Requires sufficiently synchronized clocks if generated by the sender |
| Receiver-local expiry | Receiver sets a deadline based on local arrival time | Easy to implement, but ignores time spent in transit |
| Sequence/version | Determines whether a message is older or newer logically | Does not replace expiration time |

For example, a player position update may have a 150 ms deadline. If the datagram arrives after the deadline, the application drops it even if its sequence number exceeds the current state. Applying an old position too late can cause a character to snap backward.

## 8. Using a Monotonic Clock and Handling Timestamps

To measure timeouts on the same machine, use a monotonic clock such as `time.monotonic()` in Python. A monotonic clock does not jump backward or forward abruptly when the system clock is adjusted.

```python
import time

received_at = time.monotonic()
deadline = received_at + 0.150  # message valid for 150 ms after receipt

def is_expired(deadline):
    return time.monotonic() >= deadline
```

This snippet sets expiry relative to when the receiver receives the message. It does not know how long the datagram spent in transit. If you need to check age since the sender transmitted, the protocol can carry timestamp or age metadata; however, comparing absolute timestamps between two machines requires synchronized clocks and accounting for clock skew.

Never send machine A's `time.monotonic()` value and compare it directly against machine B's `time.monotonic()`: each machine has its own monotonic epoch. You can use synchronized UTC timestamps with an error bound, or send relative age with clear rules for updating age across hops.

## 9. Latest-Wins Policy for State Data

For telemetry or real-time state, newer data usually supersedes older data. In this case, the receiver can retain the latest sequence/version and discard stale messages arriving late.

```python
class LatestValue:
    def __init__(self):
        self.sequence = None
        self.value = None

    def update(self, seq, value):
        if self.sequence is None or is_newer(seq, self.sequence):
            self.sequence = seq & MASK
            self.value = value
            return True
        return False
```

This policy does not wait to fill missing sequence gaps. If the receiver gets `10` and then `12`, it applies `12`; when `11` arrives late, it is dropped. This fits current position, speed, or temperature where the latest sample matters more than a complete history.

Do not use latest-wins for commands or events where every message matters. For example, `SET_MODE=ECO` can supersede an earlier mode command, whereas `DEBIT 100` and `DEBIT 200` are two distinct operations; dropping one solely because a newer sequence arrived breaks business correctness.

## 10. Combining Deduplication, Ordering, and Expiry

A receiver pipeline might process datagrams in this order:

1. Authenticate source/session and validate header structure, size, checksum/MAC, and message type.
2. Check the deduplication cache. If the request ID has already completed, resend the stored ACK/result and stop, even if the retry arrives after the initial processing window.
3. For new messages, check expiry/deadline; discard expired data.
4. Check session/epoch and the sequence window to reject duplicates or overly old sequences.
5. If ordering is needed, insert into a reorder buffer; if using latest-wins, compare versions and update state.
6. Execute side effects and record deduplication state/results consistently.
7. Send the ACK matching the defined semantics—such as receipt ACK, processing ACK, or commit result.

The exact order of steps can vary by protocol. For instance, if a retry of an already-processed request must receive the original ACK again, the receiver must consult the deduplication result before rejecting the message as too old. Specify this explicitly in the protocol specification.

## 11. Example Processing Datagrams with Sequence and TTL

The following example illustrates a receiver updating the latest state. Each datagram carries a 32-bit sequence and a relative TTL measured from arrival. This code assumes an already-authenticated session and handles a single sender stream; production code must track multiple sessions separately, enforce rate limits, and validate payloads.

```python
import time

MASK = 0xFFFFFFFF
HALF_RANGE = 0x80000000

def is_newer(a, b):
    distance = (a - b) & MASK
    return 0 < distance < HALF_RANGE

class StateReceiver:
    def __init__(self):
        self.latest_seq = None
        self.latest_state = None
        self.latest_expiry = None

    def receive(self, seq, state, ttl_ms):
        received_at = time.monotonic()
        if ttl_ms <= 0:
            return "expired"
        expires_at = received_at + ttl_ms / 1000.0

        seq &= MASK
        if self.latest_seq is not None and not is_newer(seq, self.latest_seq):
            return "duplicate_or_stale"

        self.latest_seq = seq
        self.latest_state = state
        self.latest_expiry = expires_at
        return "applied"

    def current_state(self):
        if self.latest_expiry is None or time.monotonic() >= self.latest_expiry:
            return None
        return self.latest_state
```

TTL in this example starts when the receiver gets the datagram; `current_state()` stops returning the state once this local duration expires. This only bounds how long data is retained after receipt, without knowing how long the datagram spent on the network. If the requirement is to reject data older than a threshold since the sender emitted it, add protocol-defined age/timestamp fields and handle clock skew.

## 12. Session Restarts, Replays, and Security

If a sender restarts its sequence numbers at `0` while the receiver still holds old session state, the receiver may mistake new messages for stale ones. To avoid this, generate a new `session_id` or `epoch` whenever the sender begins a session. The receiver tracks separate sequence windows per session and enforces expiration rules for old sessions.

Sequence numbers alone are not a complete anti-replay mechanism. An attacker can spoof datagrams with newer sequences if messages are unauthenticated. For sensitive data or control commands, protect origin authenticity and integrity with DTLS, MACs, or suitable safeguards. Deduplication is also only effective within the state retained by the receiver; across restarts, anti-replay state may be lost unless persisted.

## 13. Observing Sequences, Duplicates, and Expiry

Packet captures can reveal duplicate datagrams, arrival order, and inter-packet gaps, though interpreting sequence/TTL values depends on the application header.

In Wireshark, filter UDP by port:

```text
udp.port == 9001
```

If payloads contain sequence numbers in a known format, use an appropriate dissector or Decode As to inspect fields. If payloads are encrypted, use application telemetry/logs to record:

- Sender/session ID and sequence number.
- Send time, receive time, and message age.
- Outcome: applied, duplicate, stale, expired, or rejected.
- Reordered message count, gap count, and reorder buffer size.
- Duplicate rate, estimated loss, and deadline misses.

On Linux, you can capture datagrams and inspect sockets:

```bash
sudo tcpdump -nn -i any 'udp port 9001' -w udp-sequence.pcap
ss -unap
```

A capture at the receiver only shows datagrams reaching the capture point. To distinguish lost packets from packets never sent, correlate sender logs, receiver logs, and captures at appropriate points.

## 14. Common Design Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| No sequence numbers | Cannot detect reordering or gaps | Add per-logical-stream sequence numbers |
| Global sequence shared across senders | Streams overwrite each other or look like duplicates | Pair with sender/session ID and per-stream windows |
| Comparing 32-bit sequences with plain `>` | Fails on wraparound | Use serial arithmetic and keep windows below half the range |
| No epoch after restart | New-session messages treated as stale or replays | Generate a new session ID/epoch |
| Storing all message IDs forever | Unbounded memory growth | Use a sliding window or bounded retention |
| Reorder buffer without timeout | A single gap can stall data forever | Set deadlines, buffer bounds, and skip/retry policies |
| No expiry | Old data overwrites newer state | Use TTL/deadlines and latest-wins where appropriate |
| Comparing sender monotonic clock on receiver | Wrong deadlines due to differing clock epochs | Use synchronized timestamps or well-defined age metadata |
| ACKs without deduplication | Retries can repeat side effects multiple times | Use request IDs, deduplication, and idempotency |

## 15. Takeaways

- UDP has no transport-layer sequence numbers; applications add sequences to detect ordering and gaps.
- Sequences should be scoped to sender/session and logical stream; add epochs to disambiguate across restarts.
- Duplicate suppression uses message IDs or bounded sliding windows; never store unbounded history.
- 32-bit sequences require serial arithmetic to handle wraparound; the active window must stay below half the number space.
- Reorder buffers restore order but must have timeouts and memory bounds.
- Expiry/deadlines determine whether data is still valid; a newer sequence can still be expired.
- Use a monotonic clock for local timeouts; never compare raw monotonic timestamps across two machines.
- Latest-wins fits replaceable state; it does not fit every command or event.
- ACKs, deduplication, and idempotency must work together so retries never duplicate side effects.
- When diagnosing issues, combine packet captures with logs of sessions, sequences, message ages, and processing outcomes.
