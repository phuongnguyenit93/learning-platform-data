# Datagram Loss, Duplication, and Reordering

UDP transmits data as independent datagrams. The protocol preserves message boundaries, yet does not guarantee that datagrams will arrive, arrive only once, or arrive in send order. A datagram can be lost in transit or at the receiving host; a message can appear multiple times due to application retries after timeout; and a datagram sent later can arrive before one sent earlier.

These three phenomena—**loss**, **duplication**, and **reordering**—affect applications in different ways. UDP does not automatically detect and recover from them using ACKs, sequence numbers, or retransmissions. If business requirements demand reliability, the application must design mechanisms for message identification, acknowledgment, retransmission, deduplication, and late-data handling. For real-time applications, dropping overly late data is sometimes better than waiting for every single datagram.

## 1. UDP Does Not Guarantee Delivery, Uniqueness, or Ordering

Each UDP send creates a datagram with a payload and destination address. UDP provides a checksum to detect certain data errors, but it lacks the transport fields and state needed to guarantee delivery like TCP:

- **No delivery guarantee:** datagrams may be dropped before reaching the receiving socket. UDP does not automatically resend them.
- **No uniqueness guarantee:** an application may receive multiple datagrams carrying the same message. UDP has no sequence numbers or state memory to automatically filter duplicates.
- **No ordering guarantee:** a datagram arriving later may be delivered to the application before an earlier one. UDP does not reorder them by send order.

This does not mean UDP always loses, duplicates, or reorders packets. On a stable link, datagrams may arrive consistently and in order. The crucial point is that an application must never rely on stability observed during a test run as a protocol guarantee.

Suppose an application sends three datagrams:

```text
Datagram A: sequence = 100
Datagram B: sequence = 101
Datagram C: sequence = 102
```

The receiver can observe any of the following outcomes:

| Outcome | Meaning |
|---|---|
| A, B, C | All arrived and in order |
| A, C | B was lost or not received by the application |
| A, B, B, C | B appeared twice |
| B, A, C | A and B were reordered |
| C, A | B lost; C arrived before A |
| No datagrams | Entire burst lost or receiver could not receive |

Sequence in this example is an application-defined field in the payload; the UDP header has no sequence number field.

## 2. Where Are Datagrams Lost?

Datagram loss can happen at many points from sender to receiving application. Not every case is caused by a router dropping packets.

### At the Sender

- The application sends to the wrong destination address or port.
- Send fails due to closed socket, OS buffers, or resource limits.
- Datagram exceeds socket/API limits or is incompatible with MTU.
- The application sends without checking API return values and errors.

### In Transit

- Queues on routers, switches, access points, or NICs fill up and drop packets.
- Wi-Fi experiences interference, attenuation, or roaming; some frames are dropped after link-layer retries.
- Firewalls, ACLs, NAT, or security appliances drop datagrams by policy.
- MTU mismatch; packet or a fragment is dropped, or Packet Too Big / Fragmentation Needed notifications do not reach the sender.
- Routing path changes, link failures occur, or the path is temporarily disrupted.

### At the Receiver

- UDP receive buffer or socket queue is full.
- The application reads the socket too slowly or stops reading for an interval.
- Datagram arrives at a port with no matching socket.
- Datagram with a corrupted checksum is discarded.
- IP fails to reassemble a fragmented datagram due to a missing fragment or reassembly timeout.

Therefore, "the sender called `sendto()` successfully" only indicates data was accepted at one stage of the local stack; it does not prove the datagram reached the destination host, was queued by the socket, or was processed by the application.

## 3. Impact of IP Fragmentation on UDP Loss

UDP does not fragment payloads at the transport layer. If a UDP datagram exceeds the Path MTU, IP may have to fragment it or the packet may be dropped with an error:

- With IPv4, packets can be fragmented at the source or by routers if the DF flag does not forbid fragmentation. The destination host must receive all fragments and reassemble them before delivering the UDP datagram.
- With IPv6, routers do not fragment packets along the path. The source may use a Fragment Header, though Path MTU Discovery normally helps select an appropriate size; routers can send ICMPv6 Packet Too Big.

If a datagram is split into multiple fragments and just one fragment is lost, the destination host cannot reassemble the complete datagram. The application will usually not receive a partial payload as a valid UDP datagram. Consequently, a large datagram can be lost entirely because a single fragment went missing.

For example, suppose a datagram requires four fragments. If the independent loss probability of each fragment is 1%, the probability that all four fragments arrive is about $0.99^4$, or roughly 96.06%. The probability that the datagram fails to reassemble is roughly 3.94%. This is only an illustrative model assuming independent loss; in real networks, packet loss is often correlated in bursts and queues.

Applications should generally avoid UDP datagrams larger than Path MTU whenever possible. Splitting messages at the application layer into smaller units with IDs and sequence numbers lets the application handle parts individually, detect missing pieces, and retransmit only what is needed. This approach is application-layer fragmentation with its own header and reassembly rules; it is distinct from IP fragmentation.

## 4. Why Can Datagrams Be Duplicated?

UDP does not retransmit on its own, yet duplicate datagrams can still appear. Common causes are application-layer retries or network behavior:

- **Application retry after timeout:** the sender does not get a timely response and resends the request. The first request may have already arrived and been processed, while the reply was lost or delayed; the receiver sees two identical requests.
- **Lost ACK/response:** the receiver processed the first datagram, but the sender does not know and resends. Without deduplication on the receiver, the action may execute twice.
- **Multi-path transmission or redundancy mechanisms:** some applications or systems transmit the same message in parallel over multiple paths, resulting in the receiver getting multiple copies.
- **Mirroring or duplication in network devices/captures:** SPAN configs, packet brokers, tunnels, or middleboxes can cause the same packet to appear multiple times in a trace. You must verify whether actual duplicate datagrams reached the socket or only appear in the capture artifact.

Do not conclude that every datagram with identical payload is a duplicate. Two independent messages can carry identical content. To identify duplicates, an application needs a message ID or unique business key, typically combined with a session/epoch to avoid confusion after process restarts.

## 5. Why Do Datagrams Arrive Out of Order?

Datagrams sent sequentially can travel through different queues or paths. A datagram sent later can overtake an earlier one when:

- Paths have different latencies due to ECMP, multipath routing, or load balancing.
- One packet waits in a longer queue than another packet.
- A wireless link performs link-layer retransmission for one frame while a subsequent frame passes through faster.
- Routing paths change or packets are processed across different CPUs/queues.
- The application emits datagrams faster than the receiver can process them, causing application-level processing order to differ from send order.

Example:

```text
Sender sends:      A(100), B(101), C(102)
Receiver gets:     B(101), A(100), C(102)
```

If the receiver processes each datagram immediately upon arrival, application state can transition through B and then revert to A. For video, audio, device state, or event streams, this can cause stuttered rendering, stale state overwriting fresh state, or incorrect order-dependent calculations.

## 6. Detecting Loss, Duplication, and Reordering with Sequence IDs

UDP provides no sequence number, so the application protocol can embed a custom header inside the payload. A simple design may include:

| Application Field | Purpose |
|---|---|
| Session ID or epoch | Distinguishes one sending session from a previous one, especially after restarts |
| Message ID | Uniquely identifies a message to detect duplicates |
| Sequence Number | Determines relative ordering of messages within a stream |
| Timestamp or send time | Estimates latency and age |
| Application deadline/TTL | Determines until when a message remains useful |
| Payload length/type | Validates format and how content is interpreted |

Example of a receiver tracking sequence numbers:

```text
Expected sequence = 100

Receive 100 -> process, Expected = 101
Receive 102 -> buffer temporarily, detect missing 101
Receive 101 -> process 101, then drain 102 from reorder buffer
```

If the receiver gets sequence 102 and 101 does not arrive before a deadline, it can:

- Report 101 as lost if the application needs statistics or asks the sender to retransmit.
- Skip 101 and move on with 102 if newer data is more valuable than stale data.
- Wait briefly if order is critical and latency permits.

Sequence numbers should be wide enough and compared using modular arithmetic upon wrap-around. With a 32-bit sequence, do not compare via naive signed integer subtraction without handling wrap-around; typically only sequences within a window smaller than half the number space are compared. Session ID/epoch helps distinguish stale sequences lingering on the network from fresh sequences after an application restart.

## 7. Reorder Buffer: Holding Early Datagrams Temporarily

A **reorder buffer** is memory at the receiver that holds datagrams arriving before preceding datagrams appear. The application tracks the next expected sequence number, buffers datagrams arriving after a gap, and hands them to business logic only once continuity is restored.

```mermaid
flowchart TD
    A[Receive UDP datagram] --> B{Message ID already processed?}
    B -->|Yes| C[Drop duplicate]
    B -->|No| D{Sequence == expected?}
    D -->|Yes| E[Process datagram]
    E --> F[Increment expected and drain contiguous packets from buffer]
    D -->|Greater than expected| G[Place into reorder buffer]
    G --> H[Start or check gap wait deadline]
    H --> I{Missing datagram arrives in time?}
    I -->|Yes| E
    I -->|No| J[Apply policy: report loss, skip, or request retransmission]
    D -->|Older than expected| K[Drop or handle per duplicate/stale policy]
```

A reorder buffer must be bounded:

- **Count and memory bounds:** prevent a sender from forcing unbounded allocations by sending a sequence far in the future.
- **Wait-time bounds:** never wait on a gap indefinitely; every datagram should have a deadline or maximum wait time.
- **Policy when a gap is not filled:** drop overly stale data, report loss, request retransmission, or mark the stream discontinuous.
- **Policy when the buffer is full:** evict the oldest datagram, newest datagram, or by business priority; the choice depends on data type.

A reorder buffer adds latency because the application has to wait for prior datagrams. For interactive voice/video, waiting too long is usually worse than dropping a frame or concealing missing audio. For file transfers or transactions, waiting for complete data and requesting retransmissions may be more appropriate.

## 8. Deduplication and Idempotency

**Deduplication** is detecting and discarding messages that have already been processed. The receiver stores a set of recent Message IDs or a sequence-number window to recognize repeated datagrams. When seeing an already-processed ID, the receiver can discard the payload and resend the cached response if the protocol requires it.

Do not store every ID forever. Deduplication storage must be bounded by count or time; retention should exceed the maximum duration a sender might retry. In distributed systems, saving the ID and processing result may need to be atomic with the business update to avoid crashing between executing the action and recording the ID.

**Idempotency** adds another layer of protection: processing the same request multiple times yields the same business outcome as processing it once. For example, "set device state to ON" can be idempotent; "increment balance by 100" is not idempotent without a transaction ID or duplicate check.

A reliable design typically uses both:

1. The sender attaches a unique Request ID to the operation.
2. The receiver checks whether the Request ID has already been processed.
3. If already processed, the receiver returns the stored result instead of executing again.
4. If not, the receiver executes the operation and safely persists the result alongside the Request ID.
5. The sender retries with the exact same Request ID on timeout; it does not generate a new ID for the same logical operation.

Deduplication does not guarantee ordering on its own. A message may never have been received before, yet its sequence is already stale relative to current application state. The receiver must decide separately how to handle stale and out-of-order messages.

## 9. Application-Layer ACKs, Retries, and Timeouts

If an application needs to know a datagram was processed, it must define an application-layer reply. An application ACK may confirm that:

- The datagram reached the socket.
- The message passed validation.
- The request was processed.
- The business outcome was committed.

These are different levels of confirmation. An ACK sent immediately upon reading the datagram does not necessarily mean the business operation finished. The protocol must define clearly what an ACK confirms.

When an ACK is not received before timeout, the sender can retry. However, a timeout does not prove the first request was lost: the datagram or the ACK may simply have been delayed. Therefore, retries must be paired with Request IDs/deduplication to avoid executing the same operation multiple times.

Key principles:

- Set timeouts based on actual latency and business deadlines; avoid setting them too short and causing spurious retries.
- Use exponential backoff and jitter so many clients do not retry simultaneously after an outage.
- Limit retry count and total retry duration.
- Preserve the same Request ID across retries of the same operation.
- Return the cached result when receiving a retry of an already-processed request.
- Stop retrying once the deadline expires or an unrecoverable error occurs.

```text
delay = min(initial_delay * 2^attempt, max_delay)
delay = random_between(0, delay)  # full jitter
```

This pseudocode only illustrates jittered backoff; a real algorithm needs attempt limits, deadlines, and error-type policies.

## 10. Choosing a Policy by Application Type

There is no single universal policy for all UDP applications. Goals around latency, reliability, and the value of stale data dictate how to handle these events.

| Application Type | Loss | Duplicate | Reordering |
|---|---|---|---|
| Real-time voice/video | Conceal, interpolate, or drop frames past deadline | Drop by sequence ID | Short buffer, prioritize deadline |
| Periodic state telemetry | Tolerate losing a sample if a later sample sends full state | Filter by ID | Keep latest value by version/sequence |
| Device control | Bounded ACK and retry; safety-critical actions need clear confirmation | Request ID and idempotency | Check sequence/epoch to avoid applying stale commands |
| File or bulk data transfer | Detect gaps and request missing parts | Dedup by block ID | Reorder buffer or block reassembly |
| Interactive games | Drop stale state updates, prioritize fresh state | Drop duplicate packets | Short buffer or apply latest snapshot |

### Voice and Video

Messages have tight deadlines. A frame arriving after its playback timestamp has passed is usually no longer useful. The receiver can use sequence numbers and timestamps to detect gaps, keep a short reorder buffer, then discard overly late frames and apply packet loss concealment or move to the next frame.

### Telemetry

If each datagram carries complete state such as current temperature or latest position, the application can drop older samples once a newer sequence arrives. If datagrams carry deltas that must be applied in exact order, losing one sample can corrupt state; sequence tracking and a snapshot/resync mechanism are needed.

### Control Commands and Transactions

Never retry commands with side effects without a Request ID and idempotency rules. If an ACK is lost, the sender does not know whether the command was executed. The receiver needs to store results keyed by ID to respond consistently upon retries.

## 11. Loss, Duplication, and Reordering Can Happen Together

These three phenomena are not mutually exclusive. A burst can lose datagram 101, deliver datagram 102 before 100, and then deliver two copies of datagram 103 due to sender retry. The receiver might observe:

```text
Sender:   100, 101, 102, 103
Network:  100, [101 lost], 102, 103, 103 (retry duplicate)
Receiver: 100, 102, 103, 103
```

A receiver with sequence tracking will:

1. Process 100 and expect 101.
2. Hold 102 and 103 in the reorder buffer.
3. Receive the second copy of 103, recognize its Message ID/sequence is already present, and drop the duplicate.
4. If 101 does not arrive before the deadline, report a gap or request retry.
5. When 101 arrives, process 101, then drain 102 and 103 in order from the buffer.

If 101 never arrives, the receiver must apply its application policy: skip the gap, request a fresh snapshot, or fail so the sender can recover. Never hold subsequent datagrams indefinitely.

## 12. UDP Loss Is Not Measured by Packet Capture Alone

Packet captures show packets appearing at the capture point. They do not prove the application received and processed the datagram. To isolate issues, combine:

- **Sender metrics:** send call counts, bytes/datagrams sent successfully, socket errors, and application-layer retries.
- **Receiver metrics:** datagrams read, socket errors, buffer overflows, sequence gaps, duplicate IDs, and late packets.
- **Network metrics:** interface drops, queue drops, Wi-Fi retries, firewall counters, MTU/fragmentation, and device statistics.
- **Packet captures:** compare captures at sender egress and receiver ingress to pinpoint which segment dropped the datagram.

On Linux, you can inspect aggregate UDP statistics:

```bash
netstat -su
nstat -az | grep -i udp
```

These counters typically include received datagrams, receive errors, checksum errors, or buffer errors, though exact names and granularity depend on the kernel. They are host-wide metrics, not necessarily tied to a single socket.

To inspect UDP sockets and queue memory:

```bash
ss -u -a -m
```

`ss` helps inspect bound sockets and memory/queue details depending on the system. If the receive queue grows or the socket shows signs of overflow, inspect the application's read rate, socket buffers, and CPU load.

On Windows, `Get-NetUDPEndpoint` lists UDP endpoints; `Get-NetAdapterStatistics` provides some interface error/drop counters. Use Wireshark/Npcap to capture packets and compare against application sequence ID logs. Interface counters do not replace socket or application metrics.

## 13. Analysis in Wireshark and `tcpdump`

Wireshark can filter UDP by endpoint:

| Display Filter | Purpose |
|---|---|
| `udp` | Display UDP datagrams |
| `udp.port == 5000` | Filter datagrams where either end uses port 5000 |
| `ip.addr == 192.0.2.25 && udp` | Filter UDP where one end is the specified IPv4 address |
| `udp.length > 1200` | Find datagrams with UDP Length greater than 1200 bytes |
| `ip.flags.mf == 1 || ip.frag_offset > 0` | Find IPv4 fragments related to datagrams |
| `ipv6` | Filter IPv6 and inspect extension headers in Packet Details |

UDP has no standard sequence number for Wireshark to automatically flag gaps, duplicates, or reordering at the transport layer like TCP. If the application places a sequence ID in the payload and Wireshark lacks a custom dissector, inspect the payload or export data to correlate sequence IDs. Do not rely on frame numbers in a capture file as application sequence numbers.

On Linux, capture a UDP flow:

```bash
sudo tcpdump -nn -i any -s 0 -w udp-flow.pcap 'udp and host 192.0.2.25 and port 5000'
```

To determine if packets were lost on the wire, capture simultaneously on sender and receiver with sufficiently synchronized clocks, then correlate the tuple, payload/message ID, and timestamp. If the sender capture contains the datagram while the receiver capture does not, loss occurred between the two observation points or the packet never reached the receiver interface. If the receiver capture contains the datagram yet the application did not record it, inspect IP reassembly, UDP socket queue, buffer truncation, bound port, and read rate.

### Avoiding Confusing Real Duplicates with Capture Artifacts

A packet can appear twice in a capture file due to:

- Capturing simultaneously on multiple interfaces or using overlapping SPAN mirrors.
- Observing the packet at multiple points and merging captures without deduplicating.
- TSO/GSO/GRO or host capture hooks representing packets differently from actual frames on the wire.
- Capture tools recording the same packet across multiple OS hooks.

To confirm application-layer duplicates, check Message IDs at the receiver or socket read logs. Compare source/destination IPs, ports, payloads, IP IDs (for IPv4), and timestamps; do not rely solely on identical payload contents.

## 14. Designing Resilient UDP Protocols

If business requirements demand delivery or ordering, an application protocol over UDP should clearly define these components:

1. **Message ID:** uniquely identifies a logical request or message.
2. **Sequence Number:** tracks order within a stream; includes wrap-around rules and session/epoch handling.
3. **ACK semantics:** specifies whether an ACK confirms packet receipt, payload validation, or business commit.
4. **Timeouts and retries:** includes backoff, jitter, max attempts, and deadlines.
5. **Deduplication/idempotency:** prevents an operation from running multiple times due to retries.
6. **Reorder buffer:** bounds memory and wait time; defines gap-handling policy.
7. **Congestion control/rate limiting:** adjusts rate when the network shows signs of overload; never retries infinitely.
8. **Security:** source authentication, spoofing/replay protection, and resource limits for ID tracking/buffers.

Not every application needs every component. A telemetry stream may only need sequence IDs and a "keep latest state only" policy; a transaction needs clear ACKs, Request IDs, and idempotency; a media stream needs a bounded-deadline reorder buffer and the ability to skip late frames.

## 15. Misconceptions to Avoid

**"UDP always delivers datagrams exactly once."** False. UDP guarantees neither delivery nor uniqueness; datagrams can be lost or the application can receive duplicates due to retries or duplication.

**"UDP always preserves send order."** False. Datagrams arriving via different paths or queues can be reordered.

**"Checksums detect loss, duplication, and reordering."** False. Checksums detect certain bit errors within a datagram; they do not identify lost, duplicated, or out-of-order datagrams.

**"A successful `sendto()` means the receiver got it."** False. Success usually only means data was accepted locally by the OS for transmission.

**"Identical payloads are duplicates."** Not necessarily. Two distinct logical messages can share identical contents. A Message ID or business key is required.

**"Retries solve all packet loss."** False. Retries can create duplicates, increase network load, and repeat business side effects. Request IDs, idempotency, backoff, jitter, and retry limits are needed.

**"The bigger the reorder buffer, the better."** False. Large buffers increase latency and memory consumption. Sizing must match actual reordering and application deadlines.

## 16. Troubleshooting Workflow

When a receiver reports missing, duplicate, or out-of-order datagrams, follow this sequence:

1. Log Message ID, Sequence Number, session/epoch, and send/receive timestamps on both ends.
2. Compare sender logs against egress captures to confirm the application sent the datagrams.
3. Compare sender and receiver captures to determine whether packets were lost in transit or reached the interface.
4. Check the receiver socket queue, buffers, checksum errors, IP fragment reassembly, and application read rate.
5. If sequences jump, check whether gaps are filled before deadlines; distinguish loss from reordering.
6. If the same ID appears multiple times, determine whether retries, packet replication, or capture artifacts caused it; verify deduplication.
7. If retries occur, check timeouts, backoff, jitter, attempt limits, and operation idempotency.
8. Check send rates, congestion control, interface drops, and queues so retries do not worsen overload.

A solid conclusion should state the exact observation point and evidence level: "Sender emitted Message ID 101; packet appeared in sender capture but is absent in receiver capture" differs from "receiver received the packet but the application failed to read it." Separating these two cases points straight to the faulty layer.

UDP gives applications control over how messages are handled, in exchange for requiring the application to decide what happens when datagrams are lost, duplicated, or reordered. Sequence IDs help detect issues, reorder buffers sort within bounds, deduplication/idempotency protect operations from repeated retries, and controlled ACKs/retries enable recovery when necessary. Policies must fit data deadlines and value: sometimes you should wait and retransmit, and sometimes you should drop stale datagrams to preserve a real-time experience.
