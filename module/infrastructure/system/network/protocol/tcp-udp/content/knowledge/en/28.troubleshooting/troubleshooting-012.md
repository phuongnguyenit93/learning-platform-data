# Truncated, Duplicated, Reordered, or Burst-Lost UDP Datagrams

UDP transmits each datagram independently and does not automatically guarantee delivery, ordering, or deduplication. Therefore, when an application receives UDP data unexpectedly, you must distinguish four phenomena: **truncated datagrams**, **duplicated datagrams**, **out-of-order (reordered) datagrams**, and **consecutive datagrams lost in a burst**. These four phenomena can stem from different layers: an application using an undersized receive buffer, retry logic, multipath routing, queue overflow during a microburst, NIC/kernel inability to keep up, or IP fragmentation.

A sequence number gap alone does not tell you where packets were lost. Packets may never have left the sender, may have been dropped on the network, reached the NIC and been dropped by the kernel, entered the socket and been discarded by the application, or simply been missed in the capture file. Combine application-layer sequence numbers, timestamps, NIC/kernel/socket counters, and captures at appropriate points to locate the first divergence.

After this lesson, you will be able to:

- Distinguish application truncation, capture truncation, and datagram loss caused by IP fragmentation.
- Detect duplicate datagrams via message IDs/sequence numbers and design safe deduplication.
- Measure and handle packet reordering using reorder windows, deadlines, and jitter buffers.
- Recognize burst loss, microbursts, queue overflow, policer drops, and receiver overload.
- Design application headers containing stream ID, sequence number, payload length, and timestamp.
- Read UDP, NIC, socket, and application counters to isolate drops.
- Diagnose using Python, Wireshark, `tcpdump`, `ss`, `ethtool`, and Windows tools.
- Choose policies for dropping stale packets, waiting for reordering, retrying, or recovering state per application semantics.

## 1. Four Symptoms to Distinguish

| Phenomenon | Symptom in the application | Possible causes |
|---|---|---|
| Truncation | A datagram arrives, but payload is shorter than sent or mismatches header length | Undersized `recvfrom()` buffer, app message limit, misunderstood IP reassembly failure, capture snap length |
| Duplication | Same message ID/sequence appears multiple times | Retry after timeout, network packet duplication, sender sending twice, multipath forwarding, or duplicate handler execution |
| Reordering | Sequences arrive like 10, 12, 11, 13 | ECMP/multipath, route change, varying queueing delays, app-layer retransmissions, or parallel worker processing |
| Burst loss | A consecutive range of sequences goes missing before traffic resumes | Queue overflow/microburst, Wi-Fi interference, policer, NIC/CPU/socket buffer drops, link flap, or congestion |

A completely lost datagram differs from a truncated datagram. If IP fragments fail to reassemble completely, the entire UDP datagram is usually not delivered to the socket. If the application calls `recvfrom()` with a buffer smaller than the datagram, the datagram can reach the socket yet excess bytes are cut off. If a capture file uses a small snap length, only the capture record lacks bytes; the application may still receive the full data.

## 2. UDP Path and Possible Drop Points

```text
Sender application
   |
   | sendto(datagram)
   v
Socket send buffer
   |
   v
UDP/IP output
   |
   v
NIC TX ring -> link -> switch/router/firewall/NAT
                            |
                            v
                    NIC RX ring / driver
                            |
                            v
                    Kernel receive path
                            |
                            v
                    IP fragment reassembly
                            |
                            v
                    UDP socket receive buffer
                            |
                            v
                    recvfrom()/recvmsg()
                            |
                            v
                    Application queue/worker
                            |
                            v
                    Sequence/reorder/dedup logic
```

Primary drop points:

- Sender fails to build/send the datagram due to socket errors, send buffer, or size limits.
- NIC/driver lacks descriptors or TX/RX queues overflow.
- Switch/router/firewall/NAT/policer drops packets.
- IP fails to reassemble all fragments of a datagram.
- Kernel drops packets due to IP/UDP errors or resource pressure.
- UDP socket receive buffer fills because the application reads slowly.
- Application queue fills or workers drop data by policy.
- Application misparses headers, rejects messages, or discards sequences as duplicate/stale.

Counters at one layer do not necessarily reflect drops at another layer. For example, packets dropped by a switch before the NIC will not increment `UdpRcvbufErrors` on the receiver. Packets entering a socket and discarded by the application due to a full work queue also will not necessarily increment UDP kernel counters.

## 3. Truncation in `recvfrom()` and `recvmsg()`

UDP preserves datagram boundaries. One receive call consumes one datagram; if the receive buffer is smaller than the datagram, excess bytes are not returned in the next `recvfrom()` call as in a TCP stream. Depending on API and platform, excess bytes are discarded and the application may not know truncation occurred unless using supporting APIs/flags.

Suppose the sender transmits 1,400 bytes, yet the receiver calls:

```python
data, peer = sock.recvfrom(512)
```

The application receives at most 512 bytes in `data`. The remainder of the datagram does not become a second datagram. If the application header contains a payload length field of 1,400, the receiver can detect the length mismatch.

### Detecting Truncation with `recvmsg()` on Supporting Systems

On Unix-like systems, Python sockets typically provide `recvmsg()`, returning flags that may contain `MSG_TRUNC`:

```python
import socket

sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
sock.bind(("127.0.0.1", 50000))

while True:
    data, ancillary, flags, peer = sock.recvmsg(2048)

    if flags & socket.MSG_TRUNC:
        print(f"truncated datagram from {peer}; received buffer is too small")
        continue

    print(f"received {len(data)} bytes from {peer}")
```

Availability and details of `MSG_TRUNC` depend on OS/socket API. Python on Windows does not expose `recvmsg()` identically to Unix across all versions. On platforms without a truncation flag API, rely on an agreed datagram limit, a sufficiently large buffer, and a length field in the application header; test specifically on your target runtime.

### How Large Should the Buffer Be?

Do not pick a buffer size arbitrarily. Determine the maximum datagram size permitted by the application protocol and allocate a receive buffer at least that large. If the application uses datagrams up to 1,200 bytes, the receive buffer should be at least 1,200 bytes plus headroom if the API/protocol adds framing outside the payload. Also reject datagrams exceeding the published limit to avoid abnormal memory usage.

The UDP length field has theoretical limits tied to IP datagrams and UDP headers; the theoretical maximum is not a size you should use over the Internet. Oversized datagrams risk IP fragmentation, drops by middleboxes, and loss of the entire message if a single fragment drops.

## 4. Distinguishing Application Truncation from Capture Truncation

Packet captures can store fewer bytes than the actual packet if the snap length (`snaplen`) is set low. In that case, packet records show a captured length smaller than the original/wire length. That is truncation of the capture file, and does not prove the application received incomplete payload.

| Sign | Application truncation | Capture truncation |
|---|---|---|
| Where it happens | Application's receive API/socket buffer | Capture tool writing the file |
| Application receives | Payload may be cut off | May still receive the full datagram |
| Evidence | `MSG_TRUNC`, length mismatch, receiver logs | Captured length smaller than original length, snaplen cap |
| Fix | Enlarge receive buffer or cap datagram size | Increase snaplen if permitted, or capture suitable metadata |

With `tcpdump`, `-s` controls snap length. In Wireshark, compare captured length and original length in packet details or packet bytes. Do not share a PCAP casually just because snaplen is small; the beginning of the payload can still contain tokens, PII, or sensitive headers.

## 5. IP Fragmentation Can Lose an Entire UDP Datagram

If a UDP datagram exceeds the path MTU, IP may fragment the packet depending on IP version and flags. The receiver must receive all required fragments to reassemble the IP datagram before UDP can process it.

- In IPv4, routers can fragment packets if DF is unset and conditions permit; fragments share the same Identification and carry different fragment offsets.
- In IPv6, routers do not fragment packets on behalf of the source. The source may use a Fragment header, though applications should normally avoid relying on fragmentation.
- If a single fragment is lost or dropped by a firewall, the entire IP datagram cannot be reassembled and the UDP socket never receives that datagram.
- A very large datagram may need many fragments; the probability of losing the entire datagram increases since losing any single fragment suffices.

For example, on a 1500-byte Ethernet MTU, a 20-byte IPv4 header and 8-byte UDP header allow up to 1,472 bytes of payload in one IP packet with no options/encapsulation. With a 40-byte basic IPv6 header, maximum UDP payload is 1,452 bytes. VPNs, tunnels, overlays, extension headers, and lower Path MTUs shrink the practical limit further.

Internet applications should generally pick UDP payloads small enough to avoid path fragmentation. For large data, split at the application layer into message chunks with IDs/indices, or consider TCP/QUIC streams.

## 6. Detecting Duplicate Datagrams

UDP does not automatically deduplicate packets. If an application receives two datagrams with identical content or the same sequence number, it must determine whether they are two distinct valid events or duplicates of the same message.

Common causes:

- Sender retries because it received no ACK, even though the initial request reached the server and the reply was lost/delayed.
- Sender emits twice due to a timer or bug.
- A packet is duplicated in a network component or forwarding path.
- The application re-reads a queue item or fires a callback multiple times.
- Multiple workers/replicas receive the same message via multicast/fan-out.

### Using Message IDs or Sequence Numbers

Each message needs a unique ID within the stream/session scope. The receiver records processed IDs within a time window or sliding sequence window. If an ID was already seen, the receiver can drop the duplicate or return a cached response without repeating side effects.

Do not deduplicate solely by hashing the payload. Two valid distinct requests can carry identical payloads—such as two heartbeats or two commands setting the same value. The ID must represent the transmission/message instance, not merely its content.

### Idempotency for Operations with Side Effects

If a UDP request triggers an action such as creating an order, debiting funds, or changing configuration, the receiver needs an idempotency key and must persist processing results consistently. When the sender retries with the same request ID, the server returns the stored result instead of executing the action again.

A dedup cache stored only in RAM is lost upon process restart. For critical operations, deduplication must tie into a database transaction/commit or durable storage.

## 7. Reordering: Packets Arriving Out of Order

UDP does not guarantee datagrams arrive in the order sent. For instance, the sender emits sequences 100, 101, 102, 103, yet the receiver sees 100, 102, 103, 101. Sequence 101 might sit in a slower queue, take a different path, or be processed by another worker.

Possible causes include:

- ECMP or multipath routing sends packets across paths with different latencies.
- Route changes or failover occur mid-stream.
- Varying queueing delays across switches, Wi-Fi, or routers.
- NIC RSS distributes flows/queues with uneven receive processing.
- The application dispatches datagrams to multiple workers; completion order differs from arrival order.
- The sender retries an older message after newer messages were already sent.

### Sequence Numbers Detect Order, They Do Not Restore It Automatically

The receiver uses sequence numbers to identify fresh, old, missing, or out-of-order packets. To restore order, the receiver must hold early-arriving packets in a reorder buffer briefly and release them in expected sequence order.

```text
Sender order:     100  101  102  103  104
Receiver order:   100  102  103  101  104

Reorder buffer:
  receive 100 -> deliver 100
  receive 102 -> hold, wait for 101
  receive 103 -> hold, wait for 101
  receive 101 -> deliver 101, 102, 103
  receive 104 -> deliver 104
```

A reorder buffer adds latency and requires memory limits. If a missing packet arrives past its deadline, the application must decide whether to drop stale packets, emit a gap notification, request a keyframe/state snapshot, or use the newest data.

## 8. Reorder Window and Sequence Number Wraparound

With a 32-bit sequence number, values count from 0 to 2^32 - 1 and wrap back to 0. Do not compare sequences with plain integer comparisons if a stream can cross wraparound.

A practical technique is modular arithmetic with a window smaller than half the sequence space. For 32-bit sequences, the comparison window must be smaller than 2^31 to distinguish ahead vs. behind unambiguously.

In production designs, explicitly define:

- Whether sequence numbers increment per message or per byte.
- Sequence reset scope: process, session, or stream.
- How new streams are distinguished from stale packets still lingering on the network.
- Maximum reorder window size.
- Timeout for holding out-of-order packets.
- Behavior when receiving out-of-window packets.

You can include a stream ID or session epoch/random nonce to prevent stale packets from a prior session from being mistaken for current data.

## 9. Burst Loss: Losing Multiple Consecutive Datagrams

Burst loss is an interval in which multiple consecutive datagrams are lost, typically appearing as a contiguous missing sequence range. It differs from scattered random loss.

Example:

```text
Sender sequence:    200 201 202 203 204 205 206 207 208 209
Receiver sequence:  200 201 202             207 208 209
Missing range:                  203-206
```

Burst loss can heavily impact real-time video/audio, game state, telemetry, and request/response protocols. A brief burst can wipe out multiple frames or a cluster of state updates; the application needs to know whether data can be skipped or must be recovered.

### Common Causes

- **Microburst:** many packets arrive within a tiny window, exceeding queue capacity even though the per-second average rate is modest.
- **Queue overflow:** switch egress queues, routers, NIC rings, kernel backlogs, or socket receive buffers fill up.
- **Policer/rate limit:** devices drop packets when traffic exceeds token bucket/rate profiles.
- **Wi-Fi interference/retry limits:** interference or poor radio quality prevents frames from succeeding within allowed 802.11 retries.
- **Congestion:** a link or uplink is saturated.
- **CPU scheduling/softirq pressure:** the host cannot process packets fast enough over a brief window.
- **Link flap or failover:** path changes drop packets during convergence.
- **Fragment loss:** losing a single fragment keeps the entire large datagram from reaching UDP.
- **Receiver pause/GC/worker stall:** the application stops reading the socket temporarily and the receive queue overflows.

### Why Can Average Bandwidth Be Misleading?

An interface with low average throughput can still receive huge microbursts. For example, traffic averaging 100 Mbit/s can arrive in 1 Gbit/s bursts lasting a few milliseconds. Small queues can overflow before a 1-second or 1-minute average reveals any problem.

Therefore, measure packet rates, queue drops, and latency at high enough resolution. A 1-minute average chart can completely hide a 2 ms burst.

## 10. Designing an Application Header for Diagnostics

A UDP application protocol should include a header that lets the receiver detect missing, duplicate, reordered, and truncated datagrams.

Example fields:

| Field | Example size | Purpose |
|---|---:|---|
| Version | 1 byte | Protocol version |
| Message type | 1 byte | Data, ACK, heartbeat, parity, or control |
| Stream ID | 4 bytes | Distinguish flows/sessions |
| Sequence | 4 bytes | Detect order and gaps |
| Message ID | 8 bytes | Deduplicate requests/events |
| Sender timestamp | 8 bytes | Measure timing or jitter if clock semantics are clear |
| Payload length | 2 bytes | Detect length mismatch/truncation |
| Payload | Variable | Application content |

Multi-byte fields must specify byte order (usually network byte order/big-endian). 64-bit timestamps need explicit epoch/unit definitions. Do not subtract wall-clock timestamps from two hosts to measure one-way delay unless clocks are synchronized accurately enough; use monotonic clocks to measure durations locally on sender or receiver.

Minimal encoder/decoder example:

```python
import struct

HEADER = struct.Struct("!BBIIQQH")
VERSION = 1
MAX_PAYLOAD = 1200


def encode(stream_id: int, sequence: int, message_id: int,
           timestamp_ns: int, payload: bytes) -> bytes:
    if len(payload) > MAX_PAYLOAD:
        raise ValueError("payload exceeds protocol limit")

    header = HEADER.pack(
        VERSION,
        1,  # message type: data
        stream_id,
        sequence,
        message_id,
        timestamp_ns,
        len(payload),
    )
    return header + payload


def decode(datagram: bytes):
    if len(datagram) < HEADER.size:
        raise ValueError("truncated application header")

    version, kind, stream_id, sequence, message_id, timestamp_ns, length = (
        HEADER.unpack_from(datagram)
    )

    if version != VERSION:
        raise ValueError("unsupported protocol version")
    if length > MAX_PAYLOAD:
        raise ValueError("payload length exceeds limit")
    if len(datagram) != HEADER.size + length:
        raise ValueError("datagram length mismatch or truncation")

    return {
        "kind": kind,
        "stream_id": stream_id,
        "sequence": sequence,
        "message_id": message_id,
        "timestamp_ns": timestamp_ns,
        "payload": datagram[HEADER.size:],
    }
```

This example omits application checksums or authentication. UDP checksums catch some random transmission errors but do not replace a MAC/signature. If data needs protection against tampering or spoofing, use proven cryptographic authentication such as DTLS or a vetted security protocol.

## 11. Detecting Gaps, Duplicates, and Reordering at the Receiver

The receiver can track sequences per stream:

- Sequence equals expected value: received in order, advance expected sequence.
- Sequence is ahead of expected but within the reorder window: hold in buffer, record temporary gap.
- Sequence is below expected or ID was already seen: likely a duplicate or late arrival.
- Sequence is far beyond the window: possible stream reset, stale packet, or massive loss; check epoch/session.

Do not mark a packet lost the instant a small gap appears. Out-of-order packets may arrive a few milliseconds later. Use a reorder timeout/deadline to decide when a gap is declared lost.

### Reorder Buffer Pseudocode

```text
expected = initial_sequence
pending = map(sequence -> datagram)
deadline = configured_reorder_wait

on_datagram(packet):
    if packet.stream_id != current_stream:
        validate_and_start_new_stream_if_allowed()

    if packet.sequence is already delivered or pending:
        count_duplicate()
        return

    if packet.sequence == expected:
        deliver(packet)
        expected += 1
        while pending contains expected:
            deliver(pending.remove(expected))
            expected += 1
        return

    if packet.sequence is ahead and within window:
        pending[packet.sequence] = packet
        start_or_keep_gap_deadline()
        return

    count_late_or_out_of_window()

on_gap_deadline:
    declare_missing_range(expected, first_pending_sequence - 1)
    apply_application_policy()
```

This is conceptual logic; real implementations require modular sequence comparison, memory bounds, per-stream timers, and wraparound handling. Do not spawn a separate timer/thread per packet; use a timer wheel, event loop, or suitable deadline scheduler.

## 12. Deduplication and Retry

A UDP request may reach the server and complete processing, yet the ACK gets lost. The sender times out and retries. The server receives the request a second time. Without deduplication, side effects can run twice.

A request/response protocol should include:

1. Unique Request ID within the client/session scope.
2. ACK/response carrying the same Request ID.
3. Timeouts and retry budgets on the sender.
4. Exponential backoff with jitter.
5. Deduplication cache or idempotency record on the receiver.
6. Dedup record retention longer than the maximum retry window.
7. Policy to return the cached response when a duplicate request arrives.

Do not retry continuously on a fixed timer across all clients. When a server is overloaded or the network is congested, synchronized retries can trigger a retry storm and worsen burst loss.

### Duplicates Are Not Always Network Errors

If the application retries under at-least-once semantics, duplicates are an expected outcome. What matters is ensuring the server does not execute unintended duplicate side effects. For telemetry or real-time state, duplicates can simply be ignored by sequence; for transactions, durable idempotency is required.

## 13. Reorder Buffer, Jitter Buffer, and Deadlines

A reorder buffer holds out-of-order datagrams briefly. A jitter buffer is typically used in real-time audio/video to absorb arrival-time variance and play out frames at a steady cadence. Both concepts can share buffering mechanics, though application goals differ.

The design should specify:

- **Maximum reorder window:** max packets held waiting.
- **Maximum wait:** max time waiting for a missing packet.
- **Playback/processing deadline:** point at which a packet is no longer useful.
- **Late packet policy:** discard, log, or use to update state if still valuable.
- **Memory cap:** total bytes held across all streams.
- **Per-client fairness:** one stream must not exhaust buffer space for other streams.

For interdependent video frames, losing a keyframe may require requesting a new keyframe. For game state, a newer packet may supersede an old snapshot. For telemetry, sequence gaps can be recorded for analysis without waiting forever.

## 14. Measuring Burst Loss, Jitter, and Reordering

Track these metrics per stream/client and per time window:

| Metric | Meaning |
|---|---|
| Expected datagrams | Expected sequence count within an interval |
| Received datagrams | Valid datagrams received |
| Missing sequence count | Sequences still absent after reorder deadline |
| Duplicate count | Previously seen message IDs/sequences |
| Reordered count | Datagrams arriving after a higher sequence |
| Late arrival count | Datagrams arriving past deadline or after a gap was closed |
| Truncated count | Datagrams with truncation flags or length mismatches |
| Burst length | Count of consecutive missing sequences in one gap |
| Inter-arrival time | Time interval between two consecutive arriving datagrams |
| Jitter | Variation in inter-arrival delay per metric definition |
| Socket drop counter | Datagrams dropped by kernel/socket due to resource pressure |
| Application queue drops | Datagrams received yet dropped by app queues |

### Computing Loss by Sequence

For a continuous-sequence stream, you can estimate:

\[
\text{loss ratio} = \frac{N_{missing}}{N_{expected}} \times 100\%
\]

Only count missing after the reorder window/deadline expires; counting immediately upon seeing a gap misclassifies reordering as loss. Handle wraparound and stream resets before computing.

### Burst Length

If consecutive missing sequences are 203, 204, 205, 206, the burst length is 4. Track a histogram of burst lengths to separate isolated drops from long bursts. Two networks with the same 1% loss ratio can behave very differently if one loses single packets randomly and the other drops packets in clusters.

### Jitter and Clocks

Inter-arrival jitter at the receiver can be computed from local monotonic receiver timestamps between packets. Measuring one-way delay between two hosts requires sufficiently synchronized clocks (PTP/NTP with known error bounds) and known timestamping points. Do not subtract `time.time()` across two hosts and treat the difference as one-way network delay without controlled clock skew.

## 15. Diagnosing Microbursts and Queue Overflow

Microbursts can overflow queues even while average throughput is low. Signs:

- NIC/driver RX missed/no-buffer counters spike in bursts.
- Switch egress queue drops or buffer discards climb.
- Packet gaps cluster inside very short windows.
- Loss happens when multiple flows burst together or backups/batch jobs run.
- Average throughput is modest yet peak packet rate is high.

Check:

- Switch/router queue counters, interface discards, and policer counters.
- NIC ring sizes and per-queue driver statistics.
- CPU/softirq load and RSS queue distribution.
- Socket receive buffers and application receive loop.
- `tc -s qdisc` on Linux if suspecting TX queue/qdisc.
- QoS/shaping/policing profiles on network devices.

Do not increase every queue at once. Identify the first queue dropping packets, then tune capacity, rate, or scheduling at that exact layer. Larger queues absorb bursts yet increase latency and memory.

## 16. Wi-Fi and Burst Loss

Real-time UDP over Wi-Fi can suffer burst loss during radio interference, client mobility, weak signal, exceeding 802.11 retransmission limits, or airtime contention. IP/UDP senders do not see individual MAC retries; they only see datagrams arriving late or missing.

Useful clues:

- Loss rises as RSSI/SNR drops or clients move.
- Burst loss coincides with roaming between access points.
- Retry rates or channel utilization climb.
- Multiple clients simultaneously lose packets on the same AP/channel.
- Wired captures on the AP uplink differ from packet counters on the wireless station.

Correlate wireless controller/AP statistics, client radio metrics, channel utilization, and captures on both wireless and wired uplink sides if supported. A server-side capture alone cannot reliably separate radio loss from downstream drops past the AP.

## 17. Policers, Rate Limits, and NAT/Firewalls

Network devices can enforce policers or rate limits by interface, source, destination, protocol, or class. When traffic exceeds the profile, packets may be dropped instead of queued. Large bursts can overflow token buckets even when long-term average rates stay low.

With UDP, the sender receives no automatic transport signal when a policer drops packets. If the protocol uses sequence numbers, the receiver detects gaps; however, confirming a policer requires device counters or comparing captures on both sides.

NAT/firewalls can drop datagrams when:

- UDP pseudo-sessions hit idle timeouts.
- Conntrack tables fill or entries are evicted.
- Fragments are mishandled by policies/state tables.
- ACLs/security policies block source/destination/port.
- Rate limits or anti-DDoS policies trigger.

Check flow tables, drop reasons, UDP timeouts, and device counters. Do not assume datagram loss is caused by sender/receiver code if host counters stay flat while captures on opposite sides of a middlebox diverge.

## 18. Linux: Tools and Counters to Check

### Interface and NIC

```bash
ip -s link show dev eth0
sudo ethtool -S eth0
sudo ethtool -g eth0
sudo ethtool -l eth0
```

- `ip -s link`: interface-level RX/TX packets, errors, and drops.
- `ethtool -S`: driver/NIC counters, including queue-specific stats if available.
- `ethtool -g`: RX/TX ring settings.
- `ethtool -l`: channel/queue counts if supported by the driver.

Driver counters are not standardized across NICs. Look up counter names for your active driver and measure deltas.

### UDP Protocol and Sockets

```bash
nstat -az | grep -E 'Udp|IpReasm|IpInDiscards'
netstat -su
cat /proc/net/snmp
sudo ss -uanmp
```

Clues:

- Rising `UdpRcvbufErrors`: receive buffer pressure may be dropping datagrams.
- Rising `UdpNoPorts`: datagrams arrived at a port with no matching socket.
- Rising `IpReasmFails`: IPv4 fragment reassembly failures.
- `ss -m`: inspect socket memory; `Recv-Q` helps reveal unread data waiting for the application depending on socket/tool.

These counters are aggregated per kernel/network namespace and do not map directly to a single socket. Correlate with PIDs/ports and application metrics.

### Kernel Backlog, CPU, and Queues

```bash
cat /proc/net/softnet_stat
cat /proc/interrupts
cat /proc/softirqs
tc -s qdisc show dev eth0
```

Compare counters across CPUs and time. Qdisc stats reflect TX queues; softnet stats reflect receive processing. Do not confuse the two directions.

### Packet Capture

```bash
sudo tcpdump -ni eth0 -nn -s 0 -w udp-test.pcap 'udp and port 50000'
```

`-s 0` requests full packet capture within tool/interface limits; files can contain sensitive payloads and grow quickly. Use only on lab/authorized traffic, cap duration and size, and protect PCAPs. If only metadata is needed, consider a smaller snaplen, remembering snaplen is not redaction.

## 19. Windows: Adapters, UDP, and Packet Monitor

PowerShell:

```powershell
Get-NetAdapterStatistics -Name "Ethernet"
Get-NetUDPStatistics | Format-List *
Get-NetUDPEndpoint
```

Inspect received errors/discards on the adapter and UDP receive errors/datagrams. Property names may vary by Windows build and driver; inspect the full output before scripting monitors.

PktMon can help trace packets across host components and report drop reasons on supported Windows versions:

```powershell
pktmon help
pktmon counters
```

Read `pktmon help start`, `pktmon help filter`, and `pktmon help etl2pcap` before capturing since syntax varies across versions. Wireshark can analyze PCAPNG after export. Host captures still do not show packets dropped on external switches/routers.

## 20. Wireshark: Detecting Truncation, Duplicates, Reordering, and Gaps

Useful display filters:

| Filter | Purpose |
|---|---|
| `udp` | All UDP datagrams |
| `udp.port == 50000` | Packets with source or destination port 50000 |
| `udp.length < 8` | UDP Length smaller than minimum header if dissected |
| `ip.flags.mf == 1` | IPv4 fragments with More Fragments flag |
| `ip.frag_offset > 0` | Non-initial IPv4 fragments |
| `icmp.type == 3` | ICMP Destination Unreachable on IPv4 |
| `icmpv6.type == 2` | ICMPv6 Packet Too Big |

Wireshark does not automatically understand custom application-protocol sequence numbers without a dissector. Use Decode As or a custom dissector if appropriate, or export payload fields in a known format.

### Comparing Two-Ended Captures

1. Capture at the sender before packets leave the host.
2. Capture at the receiver on the receiving interface.
3. Use stream IDs/sequence numbers to match datagrams rather than relying solely on timestamps.
4. If the sender has sequences that the receiver lacks, capture mid-path or check switch/LB counters to narrow the drop segment.
5. If the receiver capture sees datagrams yet the application misses them, check socket buffers, receive APIs, truncation, and app queues.
6. If the receiver logs datagrams yet handlers fail to process them, check validation, deduplication, reorder timeouts, and worker errors.

Clock synchronization aids timestamp comparison, yet sequence numbers remain more reliable evidence for identifying missing/reordered packets. Captures themselves can drop packets; check capture drop statistics before concluding network loss.

## 21. Example Receiver Tracking Sequence Gaps and Duplicates

The following example illustrates a simple UDP receiver with a 32-bit `sequence` and 64-bit `message_id` header. It tracks duplicates, gaps, and late arrivals. This is lab code for understanding the logic; production requires wraparound handling, stream IDs, bounded dedup windows, and concurrency handling.

```python
import socket
import struct
import time

HEADER = struct.Struct("!IQH")  # sequence, message_id, payload_length
MAX_DATAGRAM = 1200
HOST = "127.0.0.1"
PORT = 50000

seen_ids = set()
expected_sequence = None
late_count = 0
duplicate_count = 0
gap_count = 0


def main() -> None:
    global expected_sequence, late_count, duplicate_count, gap_count

    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
        sock.bind((HOST, PORT))
        print(f"listening on {HOST}:{PORT}")

        while True:
            data, peer = sock.recvfrom(MAX_DATAGRAM)
            received_at = time.monotonic()

            if len(data) < HEADER.size:
                print("drop: shorter than application header", peer)
                continue

            sequence, message_id, payload_length = HEADER.unpack_from(data)
            payload = data[HEADER.size:]

            if payload_length != len(payload):
                print("drop: payload length mismatch", peer, sequence)
                continue

            if message_id in seen_ids:
                duplicate_count += 1
                print("duplicate", sequence, message_id, peer)
                continue

            seen_ids.add(message_id)

            if expected_sequence is None:
                expected_sequence = sequence + 1
            elif sequence == expected_sequence:
                expected_sequence += 1
            elif sequence > expected_sequence:
                missing = sequence - expected_sequence
                gap_count += missing
                print("gap", expected_sequence, "..", sequence - 1)
                expected_sequence = sequence + 1
            else:
                late_count += 1
                print("late or reordered", sequence, "expected", expected_sequence)

            print("received", sequence, len(payload), "at", received_at)


if __name__ == "__main__":
    main()
```

Limitations of the example:

- `seen_ids` grows unboundedly; production must use a bounded cache/window with expiry.
- `sequence > expected_sequence` does not handle 32-bit wraparound.
- The example flags a gap immediately upon seeing a higher sequence; production should wait for a reorder deadline before declaring loss.
- `received_at` is a local monotonic timestamp valid only for comparisons within the same process/host.
- No message authentication; production must validate peers/protocol and guard against spoofing/replay.

## 22. Recovery by Application Type

Not all UDP loss requires retransmission. Policy depends on data semantics and deadlines.

| Application | Truncation | Duplicate | Reordering | Burst loss |
|---|---|---|---|---|
| Real-time audio | Reject bad frame, use PLC/FEC if available | Drop by sequence/timestamp | Short jitter buffer | Concealment/FEC, adjust bitrate |
| Real-time video | Reject incomplete datagram/frame | Deduplicate by frame/packet ID | Reorder within deadline | Request keyframe, FEC, or lower bitrate |
| Game state | Reject bad-length payload | Drop already-applied update | Discard stale state, prefer newer snapshot | State resync/new snapshot |
| Telemetry | Increment invalid-message counter | Deduplicate by event ID | May reorder when aggregating by timestamp | Bounded buffer/batch or accept gaps |
| Critical request/response | Reject incomplete request | Idempotency key and cached response | Correlate response by request ID | Bounded ACK/retry, backoff, and durable dedup |

### Drop or Wait?

- If data has a tight deadline, packets arriving past deadline are usually worthless; drop stale packets.
- If strict order is mandatory, use a bounded reorder buffer and report gaps after timeout.
- If one lost packet invalidates an entire message, consider FEC or selective retransmission.
- If messages represent transactions, do not rely on raw best-effort UDP; design reliability/idempotency or pick an appropriate transport.

## 23. Rate Control and Reducing Burst Loss

UDP senders must control pacing. Never emit bursts larger than the path or receiver queues can absorb.

Measures:

- Pace packets smoothly instead of blasting in a tight loop.
- Cap packet rate and bitrate.
- Use congestion control suited to traffic type and environment.
- Lower bitrate when loss/jitter climbs.
- Add random jitter to heartbeats/retries to prevent client synchronization.
- Cap retry budgets and use exponential backoff.
- Classify traffic with QoS where networks are managed and policies allow.
- Keep datagrams small to avoid IP fragmentation.
- Use bounded queues and deadline-based drop policies.

UDP has no automatic TCP congestion control. An overly aggressive sender can harm competing flows and cause its own traffic to suffer heavier drops.

## 24. End-to-End Troubleshooting Workflow

When users report truncated, duplicated, reordered, or burst-lost UDP datagrams, proceed in order:

1. **Confirm semantics:** check message IDs, sequences, stream IDs, payload lengths, and expected datagram sizes.
2. **Classify symptoms:** truncation, duplication, reordering, or burst loss; one message stream can exhibit several at once.
3. **Check the sender:** log `sendto()` return byte counts, generated sequences, and send buffer errors.
4. **Check the receiver API:** buffer size, `MSG_TRUNC` if available, length validation, and socket timeouts.
5. **Check IP fragmentation/PMTU:** UDP datagram size, IPv4 fragments, ICMP Fragmentation Needed/IPv6 Packet Too Big, and tunnel overhead.
6. **Check NIC/driver:** RX missed/no-buffer, per-queue drops, ring sizes, and link errors.
7. **Check kernel/sockets:** softnet drops, `UdpRcvbufErrors`, `Recv-Q`, socket memory, and namespaces.
8. **Check the application:** receive loop, worker queues, processing latency, duplicate caches, and reorder timeouts.
9. **Check the network between both ends:** switch queues/policers, Wi-Fi retries, firewall/NAT timeouts, and route changes.
10. **Correlate captures:** compare sender/receiver/middlebox captures by sequence, checking capture drops and snaplen.
11. **Measure over time:** loss ratio, burst length, inter-arrival jitter, duplicate/reorder rates, and counter deltas.
12. **Change one factor:** buffer, pacing, MTU, queue, or timeout; repeat the same workload and compare.

Do not enlarge buffers, alter MTU, and change retry timers simultaneously. If behavior changes, you will not know which adjustment fixed the issue or introduced a regression.

## 25. Common Misconceptions

- **"If a UDP datagram is truncated, the rest arrives in the next recv call."** False. Excess bytes of a truncated datagram do not become a new datagram.
- **"A short captured length proves the application received incomplete data."** False. Snaplen may simply truncate the capture file.
- **"Losing one IP fragment only leaves the payload partially missing."** Typically false. IP cannot reassemble the full datagram, so the entire UDP datagram is discarded.
- **"UDP guarantees packets arrive in the order sent."** False. Applications need sequence numbers and a reorder policy when order matters.
- **"Packets with identical payloads are duplicates."** Not necessarily. Two distinct events can share identical payloads; use message IDs.
- **"Retrying is always safe."** False. Retries can execute side effects twice unless the server deduplicates/enforces idempotency.
- **"A sequence gap immediately means packet loss."** False. Packets may arrive slightly late; wait for the reorder deadline before declaring loss.
- **"A low loss ratio means experience is always good."** False. Burst loss can break whole frames or state updates despite a low overall ratio.
- **"Low average throughput means microbursts cannot happen."** False. Brief bursts can overflow queues despite low averages.
- **"Increasing `SO_RCVBUF` solves all burst loss."** False. Drops can happen in NICs, kernel backlogs, switches, or application queues; large buffers also cannot fix sustained overload.
- **"UDP checksum authenticates the sender."** False. Checksums detect some random errors, not spoofing/replay.
- **"A receiver capture alone suffices to locate drops."** False. Correlate sender, receiver, and mid-path points whenever possible.
- **"UDP `connect()` creates a reliable connection."** False. It only sets a default peer in the socket API/kernel.

## 26. Lab Exercises

1. **Reproduce truncation:** send a 1,000-byte datagram and receive with a 256-byte buffer. Compare `recvfrom()` results with `recvmsg()`/`MSG_TRUNC` on Linux. Confirm the remainder does not appear in the next receive call.
2. **Reproduce capture truncation:** capture lab packets with a small snaplen and compare captured length vs. original length. Verify whether the application still receives the full payload.
3. **Generate duplicates:** have the sender transmit two datagrams with the same message ID. Build a deduplicating receiver and verify the handler runs only once.
4. **Generate reordering:** send sequences 10, 12, 11, 13. Record arrival order and test a reorder buffer with a short deadline.
5. **Test sequence wraparound:** simulate sequences approaching `0xffffffff` and wrapping to 0. Write modular comparisons and test a window smaller than half the sequence space.
6. **Simulate burst loss:** in a lab environment or authorized network emulator, drop a contiguous range of packets. Measure burst length, loss ratio, and recovery time.
7. **Observe socket drops:** run a deliberately slow UDP receiver, send datagrams at a gradually rising low rate, and monitor `UdpRcvbufErrors`, `ss -m`, and application queue drops.
8. **Test fragmentation:** send datagrams exceeding MTU in the lab and capture IPv4 fragments/IPv6 behavior. Then lower payload size to avoid fragmentation and compare loss.
9. **Compare two capture points:** capture the same flow at sender and receiver; correlate by stream ID/sequence rather than merely counting packets.
10. **Test retry/idempotency:** drop an ACK response in the lab, have the sender retry with the same request ID, and confirm the server returns the cached result instead of repeating the side effect.

Test only on machines and networks you control. Use small payloads, cap packet rates, timeouts, and retry counts; never generate bursts or packet floods on production networks.

## 27. Mastery Check

Before finishing this topic, answer for yourself:

- [ ] How does `recvfrom()` truncation differ from capture truncation?
- [ ] Why is `recvmsg()`/`MSG_TRUNC` useful on platforms that support it?
- [ ] How does losing a single IP fragment affect a UDP datagram?
- [ ] Why should UDP payloads be bounded by Path MTU?
- [ ] What problem does using a message ID solve compared to a sequence number?
- [ ] Why can retries create duplicates even when the network does not duplicate packets?
- [ ] How must deduplication and idempotency work together?
- [ ] How do the reorder window and deadline decide when a gap counts as loss?
- [ ] How must sequence number wraparound be handled?
- [ ] How does burst loss differ from random loss in impact and metrics?
- [ ] How can microbursts happen despite low average bandwidth?
- [ ] Which counters indicate NIC, kernel backlog, UDP socket, or application queue drops?
- [ ] Why must sender/receiver captures be correlated by sequence and capture drop stats?
- [ ] When should you discard stale packets, wait to reorder, retry, or request a fresh snapshot?

You have mastered this topic when you can accurately classify a datagram that is truncated, duplicated, out of order, or lost in a burst; present evidence at the right layer; and choose a recovery strategy matching application deadlines and semantics.

## Key Terms to Remember

| Term | Meaning |
|---|---|
| Datagram truncation | A datagram delivered into a buffer smaller than the datagram, cutting off payload at the receive API |
| Capture truncation | A capture file storing fewer bytes than the original packet due to snap length or capture limits |
| IP fragmentation | Splitting an IP packet into fragments; losing a fragment can prevent reassembling the whole datagram |
| Duplicate | The same message/event received multiple times by ID or sequence |
| Deduplication | Detecting and discarding duplicates or returning the prior result for an already-processed message |
| Reordering | Datagrams arriving in a different order than sent |
| Reorder buffer | A buffer holding early-arriving datagrams while waiting for missing sequences |
| Reorder window | The range of sequences or packet count allowed to be held for reordering |
| Burst loss | Multiple consecutive datagrams lost within a short interval |
| Microburst | A very brief traffic burst whose instantaneous rate exceeds queue processing capacity |
| Sequence number | An application sequence counter used to detect gaps, reordering, and stale packets |
| Message ID | Identifier for a message/request used to correlate replies and deduplicate |
| Idempotency key | Key enabling the server to recognize retries of the same business operation |
| Jitter buffer | A buffer absorbing arrival-time variance, commonly used for real-time media |
| Inter-arrival time | Elapsed time between two consecutively received datagrams |
| Path MTU | Maximum packet size fitting across the entire network path |
| `MSG_TRUNC` | Flag indicating truncation in certain message-receive APIs such as `recvmsg()` |
| `UdpRcvbufErrors` | Linux counter tracking datagrams dropped due to insufficient receive buffer space |
| `IpReasmFails` | Counter tracking IPv4 fragment reassembly failures |
