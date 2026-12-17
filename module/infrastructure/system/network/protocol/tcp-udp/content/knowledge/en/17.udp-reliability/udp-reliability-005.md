# Message Reordering and Bounded Wait Timeouts

UDP sends each datagram independently. Datagrams may arrive in order, late, duplicated, or be lost completely. UDP has no transport-layer sequence numbers, ACKs, or retransmission timers to fix these situations. When an application needs to process messages in order or know when to stop waiting, it must define those rules at the application layer.

Two common tools are **sequence numbers** to identify logical order and **timeouts** to bound waiting time. Receivers can use sequence numbers to detect gaps, temporarily buffer out-of-order messages, and drop duplicates. Senders can use timeouts to decide whether to resend, mark a message lost, or finish the operation. Specific handling depends on the goal: file transfer requires complete ordered data, while real-time audio may drop an overly late packet.

This lesson covers building ordering and timeout mechanisms over UDP, including receive windows, reorder buffers, application-layer ACKs, RTT estimation, retransmission, resource bounds, and diagnostics with packet captures.

## 1. Why must UDP applications manage ordering themselves?

UDP preserves individual datagram boundaries, but it does not guarantee delivery order. Suppose a sender transmits three messages:

~~~text
Sender sends:     A(seq=100)  B(seq=101)  C(seq=102)
Receiver gets:    A(seq=100)  C(seq=102)  B(seq=101)
~~~

If the receiver processes upon arrival, the application may execute C before B. For some workloads, this does not matter—independent telemetry samples can be processed in arrival order. For others, ordering is essential: device state updates, control commands, or chunks of a file must be applied in exact sequence.

UDP can also lose a datagram:

~~~text
Sender sends:     A(seq=100)  B(seq=101)  C(seq=102)
Receiver gets:    A(seq=100)              C(seq=102)
~~~

The receiver sees sequence 102 after 100 and recognizes a gap at 101. However, it does not yet know whether B was lost or merely took a slower path. If B arrives later, ordering can resume; if B never arrives, the receiver needs a timeout rule to decide whether to keep waiting, request retransmission, or skip the gap.

### Sequence numbers do not automatically reorder data

A sequence number is just a label attached to a message by the application protocol. It helps the receiver identify:

- Which message comes next in logical order.
- Which message was already received and may be a duplicate.
- Which sequence range is missing.
- Which message is too old relative to the current receive window.

The receiver still needs logic to hold early-arriving datagrams, deliver data to the application, handle gaps, and drop duplicates. Simply adding a sequence number field without defining these rules can still cause out-of-order processing or unbounded memory retention.

## 2. Designing sequence numbers for application protocols

A UDP message can carry an application header containing version, stream identifier, sequence number, and payload:

~~~text
+----------------+----------------+----------------+----------------+
| Version        | Message type   | Session ID     | Sequence       |
+----------------+----------------+----------------+----------------+
| Payload length | Flags          | Request ID     | Payload ...    |
+----------------+----------------+----------------+----------------+
~~~

This is an illustrative layout. Real protocols must specify field widths, byte order, authentication, and handling of invalid values. Avoid using a single global sequence number across all clients when data streams are independent; typically each session or logical stream has its own counter.

### Should sequence numbers increment per message or per byte?

For application-layer UDP protocols, the simplest approach increments the sequence number by one per logical datagram:

~~~text
seq=0, seq=1, seq=2, seq=3, ...
~~~

If a large message is split into multiple datagrams, the protocol can use two fields: a message ID identifying the large message and a fragment index identifying each piece inside it. Total fragment count or total length is also needed so the receiver knows when all data has arrived. Application-level reassembly must enforce size and lifetime limits to avoid exhausting memory when a fragment is missing.

Byte-based sequence numbers can be useful for bulk block-transfer protocols, provided the mapping from sequence numbers to data offsets is clearly defined. Regardless of the unit chosen, sender and receiver must agree on increment rules, wraparound handling, and how different sessions are separated.

### Wraparound and sequence comparison

Because sequence numbers have finite width, they wrap back to 0 after reaching their maximum value. For example, with 16-bit numbers:

~~~text
65534 -> 65535 -> 0 -> 1 -> 2
~~~

Standard integer comparisons fail in general. After wraparound, 0 is newer than 65535 within the same stream. The protocol needs modular comparison rules and a window constrained to less than half the number space so ordering stays unambiguous.

Another option is using 32-bit or 64-bit sequence numbers so wraparound is unlikely during a session's lifetime. Even so, a session ID or nonce is still needed to prevent delayed datagrams from a previous session from being mistaken for new data after an application restart or sequence range reuse.

## 3. Receiver reorder buffer

A receiver can maintain:

- **expected_seq:** the next sequence number the application is waiting to deliver in order.
- **reorder buffer:** temporary storage holding datagrams with sequence numbers greater than `expected_seq`.
- **gap timer:** a timer started when a missing sequence number is detected.
- **receive window:** the range of sequence numbers the receiver currently accepts.

Example where the receiver expects sequence 101:

~~~text
expected_seq = 101

Arriving datagrams:
  seq=102  -> hold in reorder buffer
  seq=103  -> hold in reorder buffer
  seq=101  -> deliver 101, then deliver 102 and 103

Final state:
  expected_seq = 104
  reorder buffer = empty
~~~

When a datagram matches `expected_seq`, the receiver delivers it to the application layer and checks the buffer. While the buffer contains the next consecutive sequence, the receiver continues delivering in order until encountering a new gap.

### Receiver pseudocode

~~~text
on_datagram(packet):
    if not valid_session(packet.session_id):
        discard(packet)
        return

    seq = packet.sequence

    if seq is older_than_expected(seq, expected_seq):
        handle_duplicate_or_stale(packet)
        return

    if seq is outside_receive_window(seq, expected_seq):
        discard_or_resync(packet)
        return

    if seq == expected_seq:
        deliver_to_application(packet)
        expected_seq = next_sequence(expected_seq)

        while reorder_buffer contains expected_seq:
            next_packet = remove(reorder_buffer, expected_seq)
            deliver_to_application(next_packet)
            expected_seq = next_sequence(expected_seq)

        if reorder_buffer is empty:
            cancel_gap_timer()
        else:
            ensure_gap_timer_started()
        return

    if reorder_buffer does not contain seq:
        store_bounded(reorder_buffer, seq, packet)

    ensure_gap_timer_started()
~~~

This is illustrative logic, not production-ready code. Sequence comparison functions must handle wraparound; the buffer must cap entry count, total bytes, and retention duration; and delivery must guard against double execution on duplicate callbacks or events.

### Why is a receive window necessary?

A datagram with a sequence number far ahead of `expected_seq` could be stale, malformed, spoofed, or from an out-of-sync sender. If a receiver accepts arbitrary values and allocates buffer slots based on sequence numbers, a sender can exhaust memory.

The receive window bounds the range of sequence numbers the receiver accepts. Out-of-window datagrams can be dropped, trigger resynchronization, or fail the session depending on policy. Window size should match sending rate, latency, and allowable temporary buffering.

## 4. When to wait and when to skip a gap?

When the receiver gets `seq=102` while awaiting `seq=101`, it can buffer `102` and wait for `101`. How long to wait is an application decision.

A **gap timeout** bounds how long to wait for a missing sequence. Upon expiration, the application can:

1. Request retransmission or send a NACK for the missing sequence.
2. Mark the gap and advance to newer sequences.
3. Abort the entire message or session if complete data is mandatory.
4. Enter a resynchronization state if recovery is impossible.

No single policy fits every application:

| Application type | Typical gap-handling policy |
|---|---|
| File transfer or data replication | Bounded wait and retransmit request; never deliver incomplete or out-of-order files. |
| Device control commands | May require acknowledgment and retransmission; stale late commands must be checked before execution. |
| Periodic telemetry | Can record missing sample and continue with newer samples. |
| Real-time audio/video | Wait within playout bounds; if late past playback time, usually drop or conceal loss instead of stalling the whole stream. |

Waiting forever causes application-layer head-of-line blocking: one lost sequence stalls every newer message behind it. This may suit file transfers, but it breaks interactive workloads with tight deadlines.

### Gap timeout vs. request timeout

These two timers govern different scopes:

- **Request timeout:** bounds how long to wait for the outcome of a logical operation, such as sending a command and awaiting its response.
- **Gap timeout:** bounds how long the receiver waits for a missing sequence before deciding how to handle the gap.

A single request can span multiple sequence numbers and multiple gaps; all of them must remain within the overall request or session deadline. Do not reset the overall deadline whenever a new datagram arrives.

## 5. Application-layer ACK and NACK

UDP has no transport-layer ACKs. If the sender needs to know whether the receiver received or processed messages, the application protocol must define responses.

- **ACK:** receiver confirms receipt of a message or sequence range.
- **Cumulative ACK:** confirms all sequences up to a given point have been received contiguously.
- **Application-layer Selective ACK (SACK):** explicitly reports out-of-order sequences or ranges received.
- **NACK:** asks the sender to retransmit one or more missing sequences.

Example:

~~~text
Sender sends:     10, 11, 12, 13
Receiver gets:    10,     12, 13

Cumulative ACK:   10
App SACK:         12-13
App NACK:         11
~~~

An ACK only means what the protocol defines it to mean. An ACK can confirm that a datagram reached the socket, passed validation, was persisted durably, or finished processing. These confirmation levels differ. For operations with side effects, the sender needs to know which stage the ACK represents.

If the receiver sends an ACK and that ACK is lost, the sender may retransmit the message. The receiver must detect the duplicate and avoid executing the action twice. Thus, ACKs usually carry session ID and sequence/request ID, and the receiver must retain state long enough to recognize resends.

### Cumulative ACK and selective ACK

Cumulative ACK is simple: it states that every sequence before a point arrived contiguously. However, when multiple datagrams arrive out of order, a cumulative ACK cannot describe datagrams received after a gap. Selective ACK informs the sender which pieces arrived so only missing pieces are retransmitted.

SACK designs must cap the number of reported ranges, define encoding, and specify state retention time. Avoid sending unbounded lists because ACK packets themselves consume bandwidth and can be abused.

## 6. Designing timeouts and retransmission

The sender typically starts a timer when sending a message requiring acknowledgment. If a valid ACK arrives before expiration, the attempt succeeds. Upon expiration, the sender decides whether to retransmit or terminate according to its deadline and retry budget.

A baseline policy may use:

- Initial timeout based on expected RTT.
- Increasing backoff after each timeout.
- Adding jitter when multiple senders might retry concurrently.
- Bounding maximum retransmissions and total duration.
- Stopping retries once the request deadline expires.

### Avoid setting one overly short timeout for all networks

If the timeout is shorter than actual RTT, the sender retransmits even when the datagram or ACK is merely delayed. This creates duplicates and increases load. If the timeout is too long, the application detects packet loss slowly and responsiveness suffers.

A protocol can measure RTT from send time to ACK receipt:

\[
RTT = t_{ack} - t_{send}
\]

RTT samples can then update smoothed RTT and variance estimates. A TCP-style formula often takes the form:

\[
RTO = SRTT + \max(G, 4 \times RTTVAR)
\]

Where `SRTT` is smoothed average RTT, `RTTVAR` is estimated RTT variance, and `G` is clock granularity. This serves as a reference design formula; an application UDP protocol must specify its own sampling rules, min/max bounds, and retransmission handling.

If a sender retransmits a message and then receives an ACK, it may not know whether the ACK corresponds to the original send or the resend. This is the RTT measurement ambiguity problem. A simple approach avoids updating RTT from ACKs of retransmitted messages, or attaches attempt IDs/timestamps in a carefully designed protocol.

### Exponential backoff

Timeouts can grow progressively to avoid aggressive retries when the network or server is overloaded:

\[
T_n = \min(T_{max}, T_{base} \times 2^{n-1})
\]

Example with `T_base = 200 ms` and `T_max = 2,000 ms`:

| Retry attempt | Max timeout/backoff |
|---:|---:|
| 1 | 200 ms |
| 2 | 400 ms |
| 3 | 800 ms |
| 4 | 1,600 ms |
| 5 onward | 2,000 ms |

Multiple clients sharing a fixed schedule may retry in lockstep. **Jitter** spreads retry times. With full jitter, the wait duration is chosen randomly between 0 and the attempt's maximum backoff.

Before retransmitting, the sender must check the remaining deadline. If the wait plus a new attempt cannot finish before the deadline, stop and report an appropriate error. Do not resend just because a local timer fired if the caller has already canceled the request.

## 7. Preventing duplicate execution and handling late datagrams

A datagram may arrive after the sender has already retransmitted. The receiver may get both the original and the resend. If every arrival triggers execution, a command could be applied twice.

To prevent duplicates, application protocols generally need:

- Session ID or authenticated client identity.
- Message ID or sequence number unique within the session scope.
- A table recording processed messages.
- A retention period for duplicate state.
- A rule to resend ACKs for duplicates without repeating side effects.

For example, the receiver gets a `SET_MODE` command with sequence 55, executes it, and saves the result. When sequence 55 arrives again, the receiver detects the duplicate and returns the previous ACK/result without re-executing.

For commands with side effects, recording deduplication state and executing business logic must be consistent. If the server executes the command but crashes before recording the processed ID, a later retransmission could run the command again. Transactions, idempotency keys, or durable result persistence may be necessary.

Late datagrams also need clear handling. If the receiver skipped sequence 101 after a gap timeout and advanced `expected_seq` to 102, a late-arriving datagram 101 can be dropped as stale. If the application allows recovering late data, it must define how to update results without overwriting newer state.

## 8. Bounding buffers, lifetimes, and receive windows

Reorder buffers and deduplication tables both consume memory. A buggy or malicious sender can send widely spaced sequence numbers to force the receiver to retain excessive state.

Receivers should limit:

1. Maximum datagrams in the reorder buffer.
2. Maximum total bytes per session and across the entire process.
3. Maximum sequence distance beyond `expected_seq`.
4. Lifetime of buffered datagrams and deduplication entries.
5. Concurrent sessions and new session creation rate.

When limits are hit, the receiver can drop out-of-window datagrams, reject the session, request resynchronization, or apply load shedding. Behavior must be consistent so the sender can recover.

### Sequence numbers and session IDs

Sequence numbers alone are insufficient to separate data across two sessions. For instance, an application restarts and resets its sequence to 0; a delayed datagram from the old session could be mistaken for a new message.

A random session ID or fresh nonce per session separates generations of data. Receivers accept sequences only for the active session and drop datagrams with stale session IDs. Session IDs do not replace authentication: if a sender can guess or spoof IDs, the protocol still requires message authentication.

### Data lifetime

A datagram may be valid by sequence number yet too old in business terms. For example, a temperature or position control command might be meaningless after a few seconds. Protocols can carry timestamps or expiration times and discard expired messages.

When comparing timestamps across two hosts, account for clock skew. Alternatively, use relative session lifetimes or receiver-managed deadlines. Never rely on packet arrival time as reliable proof of when the sender transmitted it.

## 9. Choosing policies by application type

Not every UDP application needs ordered delivery or retransmission:

| Application | Goal | Potentially suitable policy |
|---|---|---|
| Periodic sensor telemetry | Receive latest sample; losing a sample may be fine | Sequence numbers to detect loss; drop old samples; do not retransmit stale samples. |
| Live audio/video | Keep playback latency low | Short jitter buffer; wait within playout bounds; drop overly late packets and use concealment if available. |
| File transfer | Complete bytes, exact order | Reorder buffer, application ACK/SACK, retransmit missing parts, and verify integrity. |
| Control commands | Neither duplicate nor out-of-order execution | Session ID, request ID, explicit-stage ACK, timeouts, and idempotency. |
| Real-time games | Latest state usually matters more than old state | Sequence numbers, timestamps, drop stale updates; retransmit only critical events. |

For real-time media, waiting too long for a lost packet adds latency to all subsequent packets. For file transfers, skipping a sequence can corrupt the entire file. Timeout policies must reflect product goals rather than an arbitrary default.

## 10. Observability and diagnostic tools

### Wireshark

Display filters for UDP:

~~~text
udp
udp.port == 9000
ip.addr == 192.0.2.10 && udp
~~~

If sequence numbers reside in the application payload and Wireshark does not automatically decode the protocol, use Decode As or a matching dissector, or inspect the payload according to the defined layout. Packet captures show packet order at the capture point; to conclude the application processed data out of order, correlate sequence numbers with receiver logs.

### tcpdump

Example capturing UDP traffic to a test port:

~~~bash
sudo tcpdump -nn -s 0 -i any 'udp port 9000'
~~~

Save capture for later analysis:

~~~bash
sudo tcpdump -nn -s 0 -w udp-ordering.pcap 'udp port 9000'
~~~

When troubleshooting, note timestamps, source and destination IPs/ports, datagram lengths, and payload message IDs/sequences. If the sender capture shows `seq=10, 11, 12` while the receiver sees `10, 12, 11`, that proves datagrams arrived out of order at the capture point. If the receiver sees `10, 12` and never sees `11`, capture at intermediate points and inspect timeouts/retries to separate packet loss from late arrival.

### Application logs and metrics

Useful log fields:

- Session ID, message ID, and sequence number;
- Send, receive, ACK, and retransmission timestamps;
- RTT samples, SRTT, current RTO, and attempt count;
- Counts of duplicate, late, out-of-window, or dropped datagrams;
- Bytes and entries in the reorder buffer;
- Gap timeouts, request deadlines, and termination reasons.

Metrics should track estimated loss rate, reorder rate, duplicate rate, retransmission rate, RTT percentiles, deadline expirations, and buffer utilization. A sudden spike in retransmission rate can indicate packet loss, overly aggressive timeouts, or a slow-responding server.

## 11. Workflow for building ordering and timeout mechanisms

When adding reliability to a UDP protocol, specify each layer in order:

1. **Delivery goal:** require every message in order, only detect loss, or only need latest state?
2. **Sequence scope:** separate counter per session or logical stream? Define width, wraparound, and session ID.
3. **Receive window:** select accepted sequence range, reorder buffer size, and memory caps.
4. **Gap rule:** how long to wait, send NACKs, or skip missing sequences?
5. **ACK semantics:** confirm receipt, persistence, or execution? Cumulative or selective ACK?
6. **Timeout and retry:** RTT estimation, backoff, jitter, max attempts, and request deadline.
7. **Duplicate suppression:** store processed message IDs and return appropriate results upon retransmission.
8. **Data expiration:** drop old or overly late messages per business policy.
9. **Load control:** bound sending rate, buffers, session counts, and message sizes.
10. **Fault testing:** simulate loss, duplication, reordering, delay, burst loss, lost ACKs, and sender/receiver restarts.

A useful test is deliberately sending sequences `1, 3, 2`; sending duplicate sequence `2`; delaying sequence `4` past the gap timeout; and then sending sequence `4` after the receiver has skipped it. Observe `expected_seq`, the reorder buffer, ACK/NACKs, and application outcomes to verify policy behavior.

## 12. Common misconceptions

| Misconception | Correct understanding |
|---|---|
| UDP preserves order because each datagram is a separate unit. | Datagrams preserve boundaries but can arrive out of order. |
| Having sequence numbers automatically gives retransmission. | Sequence numbers detect order and gaps; the sender still needs ACKs, timeouts, and resend logic. |
| ACK means the application finished processing. | ACK meaning must be defined by the protocol; it may confirm only receipt at an earlier stage. |
| Short timeouts always detect packet loss faster. | Overly short timeouts trigger spurious retransmissions during simple network delays, adding load and duplicates. |
| Receivers should wait indefinitely for missing sequences. | Waiting indefinitely causes head-of-line blocking; gap timeouts and per-application policies are needed. |
| Every out-of-order datagram can be buffered until complete. | Reorder buffers must cap sequence span, bytes, entry count, and lifetime. |
| Retransmission cannot cause duplicate execution because UDP is connectionless. | A resend can arrive alongside the original; receivers need message IDs and deduplication. |

## 13. Key takeaways

- UDP does not guarantee ordering, delivery, or uniqueness; sequence numbers are application-defined mechanisms.
- Reorder buffers hold early datagrams so receivers can deliver data in order once gaps fill.
- Gap timeouts decide when to stop waiting for a missing sequence; request deadlines bound the entire operation and must not reset per datagram.
- ACKs, NACKs, and SACKs must be defined at the application layer, including the exact meaning of confirmation.
- Timeouts should adapt to RTT and variance, incorporate backoff/jitter, and cap retransmission counts.
- Message IDs, session IDs, and deduplication state prevent executing an operation multiple times when datagrams or ACKs are resent.
- Reorder buffers, receive windows, deduplication tables, and session counts must all have resource limits.
- Real-time applications may drop overly late data; file transfers typically require full, ordered recovery.
- Packet captures show packet order at the observation point; application logs show how sequences were actually delivered and processed.

### Self-check

1. The sender transmits sequences 20, 21, 22, but the receiver gets 20, 22, 21. How does a reorder buffer help the receiver deliver data in order?
2. Why does a receiver need a gap timeout after receiving sequence 22 while still missing 21?
3. Distinguish request timeout from gap timeout. Why should the request deadline not reset when a new datagram arrives?
4. The sender retransmits sequence 30 due to a lost ACK, and the receiver gets both the original and the resend. What mechanism prevents executing the operation twice?
5. Why should RTT-based timeouts include backoff and jitter when many clients talk to one server?
6. A video stream receives an old packet past its scheduled playback time. Why can dropping the packet be better than waiting for retransmission?
7. If a 16-bit sequence number wraps from 65535 to 0, what rule does the receiver need to avoid mistaking 0 for stale data?
