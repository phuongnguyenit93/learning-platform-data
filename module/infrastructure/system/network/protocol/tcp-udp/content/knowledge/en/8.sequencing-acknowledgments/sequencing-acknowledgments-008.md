# Duplicate ACKs and the Meaning of Data Gaps

TCP numbers every byte in the data stream. The receiver uses the **Acknowledgment Number (ACK number)** field to report the next byte it expects. When segments arrive out of order, the receiver can hold early-arriving bytes in a buffer, but it cannot yet deliver a contiguous stream to the application. The missing byte range forms a **data gap**. In traditional TCP, the receiver typically resends the same ACK number to report that it is still waiting for the missing data; these repeated responses are called **Duplicate ACKs (Dup ACKs)**.

Duplicate ACKs are an important signal for TCP to detect potential segment loss and trigger fast retransmit. However, they do not by themselves prove that the network dropped data: a segment may simply have arrived late or been reordered. To diagnose accurately, you need to read the ACK number, sequence numbers, out-of-order data, SACK blocks, and retransmissions within the same TCP stream.

## 1. Sequence Numbers and Cumulative ACK

TCP provides a byte stream, so `Sequence Number` indicates the position of the first byte in the segment's payload. If a segment starts at sequence number `1000` and carries 500 bytes of data, it contains the bytes in interval `[1000, 1500)`. The next segment in the stream can start at `1500`.

`Acknowledgment Number` typically acknowledges the **next byte the receiver expects**. If the receiver has contiguously received every byte up through `1499`, the ACK number will be `1500`. This is a **cumulative ACK**: a single ACK acknowledges the entire contiguous byte range preceding that ACK number, rather than acknowledging just an individual segment.

For example:

| Contiguously received data | ACK number sent |
|---|---:|
| No bytes received from starting position `1000` | `1000` |
| Received `[1000, 1500)` | `1500` |
| Contiguously received `[1000, 2000)` | `2000` |
| Contiguously received `[1000, 3000)` | `3000` |

ACK numbers count bytes, not segment sequence numbers or packet counts. Sequence numbers and ACK numbers are 32 bits long; when advancing past the end of the number space, they wrap around modulo `2^32`. Examples in this lesson use simple numbers for easy tracking without crossing the wraparound point.

## 2. How Does a Data Gap Form?

Suppose the sender transmits three consecutive segments:

- Segment 1 carries bytes `[1000, 1500)`.
- Segment 2 carries bytes `[1500, 2000)`.
- Segment 3 carries bytes `[2000, 2500)`.

If segment 1 is lost while segments 2 and 3 arrive, the receiver has data from byte `1500` onward but is still missing `[1000, 1500)`. It cannot advance the cumulative ACK past this gap. The ACK number remains `1000`, which is the first missing byte.

```mermaid
flowchart LR
    A[Bytes 1000–1499<br/>missing] --> G[Gap at 1000–1499]
    B[Bytes 1500–1999<br/>arrived] --> H[Buffer out-of-order data]
    C[Bytes 2000–2499<br/>arrived] --> H
    G --> D[Cumulative ACK stays at 1000]
    H --> D
```

A TCP receiver typically holds out-of-order segments in an out-of-order buffer. When the missing segment arrives, the receiver can stitch the buffered byte regions into a contiguous range, then advance the ACK number across all newly contiguous data. An application reading from the TCP socket still receives an ordered byte stream; it does not see individual segments or gaps as part of the stream interface.

## 3. How Are Duplicate ACKs Generated?

When the receiver receives a segment with data lying beyond the expected byte, it cannot advance the cumulative ACK yet. It can send another ACK with the same ACK number to remind the sender that the first missing byte still has not arrived. This repeated ACK is called a Duplicate ACK.

Continuing the example above:

| Event at receiver | First expected byte | ACK number | Meaning |
|---|---:|---:|---|
| No segments received yet | 1000 | 1000 | Waiting for byte 1000 |
| Segment `[1500, 2000)` arrives early | 1000 | 1000 | Gap `[1000, 1500)` exists; repeated ACK |
| Segment `[2000, 2500)` arrives next | 1000 | 1000 | Gap unfilled; another repeated ACK |
| Segment `[2500, 3000)` arrives next | 1000 | 1000 | Gap still remains; one more repeated ACK |
| Segment `[1000, 1500)` is retransmitted and arrives | 3000 | 3000 | Byte range contiguous through 2999; ACK advances |

```mermaid
sequenceDiagram
    participant S as Sender
    participant R as Receiver
    S--xR: Segment [1000,1500) lost
    S->>R: Segment [1500,2000)
    R-->>S: ACK 1000 (duplicate)
    S->>R: Segment [2000,2500)
    R-->>S: ACK 1000 (duplicate)
    S->>R: Segment [2500,3000)
    R-->>S: ACK 1000 (duplicate)
    Note over S: Received 3 duplicate ACKs in classic example
    S->>R: Fast retransmit [1000,1500)
    R-->>S: ACK 3000 (cumulative ACK advances)
```

When the gap is filled, the receiver can advance the ACK from `1000` to `3000` because bytes `[1000, 3000)` are now contiguous. The jumping ACK does not mean the receiver just received a 2000-byte packet; it acknowledges the entire contiguous byte range present in the TCP buffer.

### Duplicate ACK by Protocol Definition

In practice, not every ACK with the same number is automatically treated as a Dup ACK. The classic TCP definition also evaluates conditions such as the ACK carrying no data, having no SYN or FIN flag, the ACK number matching the highest previously received ACK, the advertised window remaining unchanged, and the sender still having unacknowledged data in flight. These conditions help avoid treating normal repeated ACKs or window-update ACKs as segment-loss signals.

Operating systems and analysis tools may apply slightly different detailed recognition rules. Therefore, Wireshark's `TCP Dup ACK` label is a packet-capture analysis result that should be cross-checked with byte ordering and surrounding segments.

## 4. Three Duplicate ACKs and Fast Retransmit

In the classic TCP algorithm, the sender typically uses **three Duplicate ACKs** as a strong enough signal to suspect a segment was lost. Upon receiving the third Dup ACK, the sender performs **Fast Retransmit**: retransmitting the earliest unacknowledged segment rather than waiting for the retransmission timeout (RTO).

Why not retransmit immediately after the first Dup ACK? A segment can arrive out of order due to differing paths or network queuing. A single repeated ACK is not enough to distinguish data loss from reordering. Multiple repeated ACKs indicate that the receiver continues receiving data beyond a gap while the first missing byte still has not arrived, making segment loss much more likely.

Fast Retransmit reduces recovery time compared to waiting for RTO, especially when the sender has many subsequent segments already received by the receiver. Even so, the three-Dup-ACK threshold is a classic rule, not an immutable law across every TCP stack. Modern algorithms may combine SACK, timing measurements, RACK, or other signals to detect data loss.

### Fast Recovery

In classic TCP Reno, after fast retransmit, the sender typically enters **Fast Recovery**. It adjusts `ssthresh` and `cwnd` to respond to congestion while continuing to take advantage of newly arriving ACKs. When an ACK acknowledges the lost data and advances past the recovering region, the sender exits Fast Recovery according to the algorithm's rules.

Key points to remember:

- Fast Retransmit is the act of retransmitting a segment suspected lost based on repeated ACK signals.
- Fast Recovery is the mechanism for adjusting sending state and congestion window after detecting data loss.
- Both relate to congestion control, yet neither changes the meaning of cumulative ACK: ACK still acknowledges the next expected byte.

Do not assume every operating system uses exact TCP Reno. CUBIC, NewReno, SACK-based recovery mechanisms, and RACK have differing recovery behaviors. When evaluating performance, determine the system's actual TCP algorithm and configuration.

## 5. Duplicate ACKs Do Not Guarantee Packet Loss

Duplicate ACKs are often viewed as a sign of a gap, yet gaps can arise for several reasons:

1. **Lost segment:** a packet fails to reach the receiver due to link errors, congestion, queue overflow, or drops by an intermediate device. This is the case fast retransmit intends to handle.
2. **Packet reordering:** a segment with a higher sequence number arrives before a lower one. The lower segment is still in transit; when it arrives, the gap closes without needing retransmission.
3. **Duplicate segment:** the receiver receives data it already holds. A repeated ACK can be sent to remind the sender of the next missing byte or acknowledge the received data range.
4. **ACKs or data affected by asymmetric paths:** packets arrive in an unexpected order, causing the sender to observe repeated ACKs even when the root cause is not data loss in the analyzed direction.

Reordering example: segment `[1500, 2000)` arrives before `[1000, 1500)`, so the receiver sends ACK 1000. Moments later, segment `[1000, 1500)` arrives, the gap vanishes, and the ACK advances to 2000. In this scenario, the duplicate ACK reflects packet arrival order, not necessarily packet loss.

Conversely, if the first segment does not arrive after some time, the sender may retransmit it via fast retransmit or RTO. A capture on the sender side alone sometimes cannot tell whether a segment was lost in transit or merely delayed; capturing on both ends helps distinguish them better.

## 6. SACK Supplements Information About Received Regions

Cumulative ACK only indicates the first missing byte. When there are multiple gaps, cumulative ACK does not fully describe which data regions the receiver already holds. **Selective Acknowledgment (SACK)** adds information about byte blocks received outside the cumulatively acknowledged range.

To use SACK, both endpoints advertise SACK capability using the `SACK Permitted` option in SYN. After negotiation, the receiver can include SACK blocks in TCP ACKs. Each block indicates a received byte region; the left edge is the first byte in the block, and the right edge is the byte immediately following the last byte.

Example where the receiver is waiting for byte 1000 but has received `[1500, 2000)` and `[2500, 3000)`:

| Information | Value |
|---|---|
| Cumulative ACK | `1000` |
| SACK block 1 | `[1500, 2000)` |
| SACK block 2 | `[2500, 3000)` |
| Remaining gaps | `[1000, 1500)` and `[2000, 2500)` |

The sender can use SACK blocks to avoid retransmitting ranges the receiver already received, focusing on the remaining gaps. SACK is especially helpful when multiple segments are lost within a single transmission window. However, SACK is supplementary information; cumulative ACK remains the basis for determining which portion of the byte stream has been contiguously received.

SACK blocks can change between ACKs and are constrained by TCP option space. If a receiver drops out-of-order data due to buffer exhaustion, SACK information can also differ from scenarios where all received regions are retained.

## 7. Observing Duplicate ACKs and Gaps in Wireshark

When analyzing, start with a specific TCP stream. Use `Follow TCP Stream` to view both directions, then inspect sequence number, acknowledgment number, payload length, and TCP options. These display filters are typically helpful:

| Display filter | Purpose |
|---|---|
| `tcp.analysis.duplicate_ack` | Find ACKs identified by Wireshark as duplicate ACKs |
| `tcp.analysis.out_of_order` | Find out-of-order segments per Wireshark's analysis |
| `tcp.analysis.retransmission` | Find segments identified as retransmissions |
| `tcp.analysis.fast_retransmission` | Find retransmissions identified as fast retransmissions |
| `tcp.options.sack_le` | Find the left-edge field of a SACK block |
| `tcp.stream eq 0` | Limit to a single stream (replace `0` with the target stream number) |

The `tcp.analysis.*` labels are Wireshark's inferences based on the packet capture and the recorded packet order. They are not flags transmitted directly in the TCP header. If a capture drops packets, is recorded out of order, or has offloading on the capture machine, the tool may apply misleading labels.

### Workflow for Reading a Duplicate ACK Sequence

1. Identify the first segment creating the gap using sequence number and payload length.
2. Note the repeated ACK number; that is the first byte the receiver is waiting for.
3. Check whether subsequent segments have sequence numbers greater than the ACK number and whether the receiver retains them.
4. Check the count of Duplicate ACKs and the timing of when the sender retransmits the missing segment.
5. Check whether the ACK after retransmission advances across the gap.
6. Inspect SACK blocks if present to see which data regions arrived before the gap was filled.

Do not merely count Dup ACK labels. Cross-check byte ranges, transmission direction, and timing between packets. Repeated ACKs can stem from reordering; retransmissions can stem from RTO rather than fast retransmit; and a retransmitted segment can also be a spurious retransmission due to delayed ACKs.

## 8. Diagnosing From the Command Line

On Linux, `tcpdump` can record an entire TCP stream to an endpoint for later analysis:

```bash
sudo tcpdump -nn -i any -s 0 -w tcp-stream.pcap 'host 198.51.100.20 and tcp port 443'
```

Replace the example address and port with the actual endpoint. `-s 0` requests capturing full packets rather than just initial headers; `-w` saves the capture to open in Wireshark. Start capturing before the incident occurs so you do not miss the gap-creating segment and initial ACKs.

You can inspect aggregate TCP statistics on Linux with:

```bash
nstat -az | grep -E 'TcpRetransSegs|TcpInSegs|TcpOutSegs'
netstat -s | grep -i retrans
```

These counters provide host-level context on retransmissions, but they cannot isolate a specific connection or prove packet loss as the cause. Combine them with per-stream packet captures, application logs, and network interface metrics.

On Windows, you can inspect aggregate TCP statistics with:

```powershell
Get-NetTCPStatistics
netstat -s -p tcp
```

Retransmission counters are high-level indicators. To find the exact gaps and Duplicate ACKs of a connection, capture packets with Wireshark/Npcap or an appropriate capture tool, then filter by address, port, and TCP stream.

## 9. Examples Analyzing Three Scenarios

### Scenario A: Segment Loss and Fast Retransmit

The receiver gets three segments behind the same gap, emitting at least three Dup ACKs with an unchanged ACK number. The sender receives enough Dup ACKs to meet the threshold of its active algorithm and retransmits the first unacknowledged segment. When the segment arrives, the cumulative ACK advances across the bytes held in the buffer. This is the classic pattern of fast retransmit.

### Scenario B: Packet Reordering

A segment with a higher sequence number arrives first, producing a repeated ACK. The reordered segment arrives shortly thereafter and fills the gap before the sender retransmits. The ACK advances normally. Looking only at Dup ACKs without checking timing and retransmissions can lead to mistakenly concluding the network dropped packets.

### Scenario C: Multiple Segment Losses

The receiver may hold multiple data regions sitting behind multiple gaps. Cumulative ACK stays at the first missing byte; SACK blocks indicate the received regions. The sender uses SACK information to select data needing retransmission. Without SACK, the sender has less visibility and may require multiple ACK/retransmission rounds to recover.

## 10. Misconceptions to Avoid

**"A Duplicate ACK definitely means a packet was lost."** Incorrect. Reordering or duplicate segments can also create repeated ACKs. Check whether the gap closes without needing a retransmission.

**"The ACK number acknowledges the packet with that number."** Incorrect. The ACK number acknowledges the next byte the receiver expects; it acknowledges contiguous bytes prior to that number.

**"Three Duplicate ACKs is a mandatory rule in every TCP."** Incorrect. It is the classic fast retransmit threshold. Modern TCP algorithms may also use SACK, RACK, timers, and other signals.

**"A receiver sending repeated ACKs means it dropped out-of-order data."** Not necessarily. TCP normally buffers out-of-order segments while waiting for the gap to fill, though behavior depends on buffers and implementation.

**"SACK replaces cumulative ACK."** Incorrect. SACK supplements received data blocks; cumulative ACK still defines the contiguous portion of the stream acknowledged.

**"Wireshark marking Duplicate ACK means the header has a Dup ACK flag."** Incorrect. TCP has no separate Dup ACK flag. This is an analysis label inferred by Wireshark from the ACK number and packet order.

## 11. Drawing Conclusions From a Packet Capture

When seeing Duplicate ACKs, determine which byte the ACK number is holding at, which segments arrived after the gap, and whether the missing segment appears as a retransmission. If the gap closes on its own via a delayed segment, reordering is likely. If the sender retransmits after a series of Dup ACKs, it may be fast retransmit; if it retransmits after a timeout interval, it may be RTO-based retransmission.

Use SACK blocks to understand which data regions arrived, and compare captures at the sender and receiver to tell which direction lost packets. Finally, combine TCP information with retransmission counters, network interface status, firewall/NAT logs, and application logs. Duplicate ACK is a useful diagnostic signal; only when placed in context with sequence numbers, ACKs, and timing can we determine whether a data gap reflects packet loss, reordering, or another phenomenon.
