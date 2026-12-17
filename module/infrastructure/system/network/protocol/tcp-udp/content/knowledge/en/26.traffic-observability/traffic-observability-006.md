# Identifying Retransmissions, Out-of-Order Segments, and Duplicate ACKs

TCP numbers bytes in the data stream using sequence numbers and uses ACKs to report the next byte the receiver expects. When segments arrive out of order, the receiver can buffer later data and resend ACKs for the missing byte. When data is lost, TCP can retransmit the unacknowledged bytes. These signs often appear together in packet captures, yet they do not mean the same thing.

**Retransmission** is resending TCP data sent earlier because the sender believes it was unacknowledged or lost. **Out-of-order** describes a segment arriving out of sequence number order. **Duplicate ACK** is an ACK repeating the same cumulative ACK number, usually indicating the receiver is still waiting for a missing byte range. An out-of-order event can trigger duplicate ACKs and lead to fast retransmit, or it may simply be packet reordering on the path.

This lesson teaches how to read sequence numbers, ACK numbers, and SACK to distinguish packet loss from reordering; understand fast retransmit and retransmission timeouts; and use Wireshark, tcpdump, and socket metrics to determine whether the problem lies at the sender, receiver, or intermediate network.

## Objectives

After this lesson, you will be able to:

- Interpret TCP byte-based sequence numbers and cumulative ACKs.
- Identify out-of-order segments and missing sequence ranges.
- Explain duplicate ACKs and why ACK numbers repeat.
- Distinguish fast retransmit, RTO-triggered retransmissions, and potentially spurious retransmissions.
- Understand the role of SACK in reporting out-of-order received data blocks.
- Use Wireshark display filters and TCP Stream Graphs to analyze a flow.
- Capture packets with tcpdump and correlate captures at both ends of a connection.
- Avoid concluding packet loss solely from a single packet analyzer warning.

## 1. Sequence Numbers and ACK Numbers

TCP is a byte stream. The sequence number specifies the position of the first payload byte in a segment. Under cumulative ACK, the ACK number typically indicates the sequence number of the next byte the receiver is waiting for.

Suppose a connection's first byte in this example is numbered 1000:

| Segment | Sequence number | Payload length | Bytes carried |
|---|---:|---:|---|
| A | 1000 | 500 | 1000–1499 |
| B | 1500 | 500 | 1500–1999 |
| C | 2000 | 500 | 2000–2499 |

If the receiver has contiguously received bytes 1000 through 1499, the ACK number is 1500. This means the receiver is waiting for byte 1500 next. ACK 1500 does not mean “byte 1500 was received”; it confirms every byte before 1500 in the stream was received contiguously.

If segment B is lost while C arrives first, the receiver can buffer bytes 2000–2499 in its receive buffer. Even so, the cumulative ACK remains 1500 because bytes 1500–1999 are still missing.

~~~text
Byte sequence:
1000                 1500                 2000                 2500
 |--------------------|--------------------|--------------------|
       segment A            segment B            segment C

Receiver side:
[ A: received ]       [ B: missing ]       [ C: received, buffered ]
                       ^
                       |
                  ACK = 1500
                  next expected byte
~~~

TCP can send repeated ACKs with the same ACK number as it continues receiving data beyond the gap. When the segment containing the missing bytes arrives, the receiver can advance its ACK to confirm the entire contiguous byte span now available.

## 2. What Is Out-of-Order?

A segment is considered out-of-order when it reaches the receiver after a segment with a higher sequence number, or before earlier bytes in the stream. Arrival order at a capture point can differ from sending order.

Possible causes include:

- Different paths having different latencies, causing packets to overtake each other.
- Multipath routing or network devices distributing packets across different links.
- Certain segments queued longer at routers, switches, Wi-Fi, or middleboxes.
- A segment being lost while subsequent segments arrive, leaving the receiver with a gap.
- Packet capture recording packets incompletely or out of order due to capture placement, capture buffers, or offload handling.

Out-of-order delivery does not automatically prove packet loss. If the delayed segment still arrives before TCP needs to retransmit, the receiver can reorder the data without retransmission. In some scenarios, reordering still increases latency as the application waits for missing bytes.

### Example of Reordering Without Packet Loss

~~~text
Order sender transmitted:   A(seq=1000) -> B(seq=1500) -> C(seq=2000)
Order receiver observed:    A(seq=1000) -> C(seq=2000) -> B(seq=1500)

After A: ACK=1500
After C: ACK=1500, C held in buffer
After B: ACK=2500, byte stream is contiguous
~~~

In this example, B was merely delayed. Once B arrives, the receiver has A, B, and C; no retransmission is needed. A packet analyzer might flag C as out-of-order and show duplicate ACKs, yet that is not proof that B was lost.

## 3. What Do Duplicate ACKs Mean?

A duplicate ACK repeats the same cumulative ACK number the receiver sent earlier. It typically occurs when the receiver gets a new segment beyond a missing byte range.

In the previous example, the receiver received A and awaited byte 1500. When C arrived, the receiver still sent ACK 1500 because B had not arrived. If subsequent segments also carry bytes beyond the gap, the receiver may keep sending ACK 1500.

~~~text
Sender                                  Receiver
  |                                        |
  |------ A: seq=1000, len=500 ----------->|
  |<---------------- ACK=1500 -------------|
  |                                        |
  |------ B: seq=1500, len=500 ----X       | B lost or delayed
  |                                        |
  |------ C: seq=2000, len=500 ----------->|
  |<---------------- ACK=1500 -------------| duplicate ACK
  |                                        |
  |------ D: seq=2500, len=500 ----------->|
  |<---------------- ACK=1500 -------------| duplicate ACK
  |                                        |
  |------ E: seq=3000, len=500 ----------->|
  |<---------------- ACK=1500 -------------| duplicate ACK
  |                                        |
  |------ retransmit B ------------------->|
  |<---------------- ACK=3500 -------------| cumulative ACK advances
~~~

The diagram illustrates classic fast retransmit with enough duplicate ACKs. Actual ACK counts and retransmission timing depend on the TCP implementation, SACK, loss-detection algorithms, pacing, and other signals.

Not every ACK carrying the same number strictly qualifies as a duplicate ACK under TCP's definition. Identification also considers conditions such as ACK payload, SYN/FIN flags, and advertised window. Packet analyzers apply their own heuristics to attach labels; inspect packet details and neighboring packets before drawing conclusions.

## 4. Fast Retransmit and Retransmission Timeout

TCP has multiple ways to detect potentially lost data. Two foundational mechanisms are fast retransmit and retransmission timeout (RTO).

### Fast Retransmit

In the classic TCP algorithm, when a sender receives three duplicate ACKs for the same byte gap, it infers a segment may be lost and retransmits early without waiting for RTO. Three duplicate ACKs show the receiver is still getting segments past the gap, so the path is still delivering traffic.

Fast retransmit reduces wait times when enough trailing segments exist to generate duplicate ACKs. However, if loss hits the end of a burst and no trailing segments remain, the sender may not receive enough duplicate ACKs. In that case, TCP may have to rely on RTO or another loss-detection mechanism.

Modern TCP algorithms can also use SACK, TCP timestamps, and time-based loss detection such as RACK. Hence, “always retransmit after exactly three duplicate ACKs” is not an absolute rule across all operating systems and connections.

### Retransmission Timeout (RTO)

The sender tracks RTT to estimate how long to wait for an ACK. RTO is calculated from estimated RTT and RTT variance; it is not a fixed constant across all connections.

When RTO expires while data remains unacknowledged, the sender retransmits unacknowledged data and typically applies exponential backoff for subsequent timeouts. This avoids flooding a congested or disconnected path with rapid retries.

Comparison:

| Mechanism | Primary signal | Characteristics |
|---|---|---|
| Classic fast retransmit | Sufficient duplicate ACKs | Can retransmit before RTO expires |
| RTO retransmission | ACK wait timer expires | Can cause longer stalls; RTO adapts to RTT and variance |
| RACK or other modern mechanisms | Time, ACK/SACK, and transmission state | Detects loss without relying solely on duplicate ACK count |

A retransmission can increase TCP stream latency. If a segment carrying early bytes of a range is lost, the receiver cannot deliver later bytes in order to the application until the gap is filled.

## 5. SACK Reveals Out-of-Order Data

Cumulative ACK only reports the next contiguous byte the receiver expects. It does not reveal all later byte ranges that have already arrived. **Selective Acknowledgment (SACK)** extends ACK feedback by reporting blocks of sequence numbers received beyond the contiguous span.

For example, suppose the receiver has received:

- Bytes 1000–1499.
- Bytes 2000–2499.
- Bytes 2500–2999.

But bytes 1500–1999 are missing. Cumulative ACK remains 1500; SACK can report that blocks 2000–2999 have been received.

~~~text
Cumulative ACK = 1500

SACK blocks:
[2000 ---------------- 3000)  received
[1500 ---------------- 2000)  missing
~~~

SACK tells the sender which data arrived so it can focus retransmissions on the missing gap rather than resending everything after the ACK. Both sides negotiate SACK capability during SYN/SYN-ACK; the sender uses SACK only when supported by the peer.

SACK does not replace cumulative ACK and does not confirm the application read the data. It only supplies extra information about byte blocks that reached the TCP receiver.

## 6. Retransmissions Are Not Always Caused by Network Packet Loss

When a segment is retransmitted, the sender believes prior data was not acknowledged on time or was detected as lost. However, the original segment may have reached the receiver while the ACK was lost or delayed, or packets were heavily reordered. Thus, a retransmission does not prove a router or link dropped a packet.

Several cases exist:

- **True loss:** the segment or ACK was discarded in transit.
- **ACK loss:** the receiver got the segment, but the returning ACK never reached the sender.
- **Reordering:** the original segment arrived late after the sender already retransmitted.
- **Capture artifact:** the packet capture missed packets or observed traffic incompletely due to buffers/offloads.
- **Spurious retransmission:** the sender retransmitted even though the original data had already arrived or was still on its way to the receiver.

A spurious retransmission still adds load and affects congestion control even though the data arrives intact. Some TCP implementations use DSACK or timestamps to detect unnecessary retransmissions and adjust behavior.

### Distinguishing Loss and Reordering with Two Capture Points

If you can capture at both sender and receiver:

- Sender capture shows the original segment while receiver capture does not: possible loss in between or receiver capture dropped the packet.
- Receiver capture shows the original segment arriving late after the sender already retransmitted: strong evidence of reordering or spurious retransmission.
- Receiver sees the segment but sender never sees the corresponding ACK: check the reverse ACK path, sender capture, and firewalls.
- Only one capture shows a gap: insufficient to pinpoint where packets were lost.

Two-ended captures still require reasonably synchronized clocks and awareness of offloads. When clocks are unsynchronized, comparing absolute timestamps can mislead; sequence numbers and ACK progression are usually more reliable.

## 7. Reading an Example Packet Trace

Suppose Wireshark displays the following lines, with sequence numbers shown as relative values for readability:

| No. | Direction | Seq | Len | Ack | Interpretation |
|---:|---|---:|---:|---:|---|
| 1 | Client → Server | 1000 | 500 | — | Sends bytes 1000–1499 |
| 2 | Server → Client | — | 0 | 1500 | Acknowledges A |
| 3 | Client → Server | 1500 | 500 | — | Segment B |
| 4 | Client → Server | 2000 | 500 | — | Segment C |
| 5 | Server → Client | — | 0 | 1500 | Receiver still expects byte 1500 |
| 6 | Client → Server | 2500 | 500 | — | Segment D |
| 7 | Server → Client | — | 0 | 1500 | Next duplicate ACK |
| 8 | Client → Server | 1500 | 500 | — | Retransmission of range B |
| 9 | Server → Client | — | 0 | 3000 | ACK advances once data is contiguous |

One point needs verification: packet 3 could have been lost, delayed, or missed by the capture. From a single-sided trace alone, we cannot confirm which occurred. If packet 8 appears after enough duplicate ACKs, it may be a fast retransmit; if it appears after a long pause without enough duplicate ACKs, it may be an RTO retransmission.

The ACK in packet 9 is 3000 because the receiver has contiguous bytes from 1000 through 2999. If bytes from 3000 onward have not arrived, it will continue expecting byte 3000.

## 8. Analyzing in Wireshark

Capture on the right interface and save the trace for inspection:

~~~bash
sudo tcpdump -ni eth0 -s 0 -w tcp-recovery.pcap \
  'host 192.0.2.20 and tcp port 443'
~~~

Substitute the interface, host address, and port for the connection under investigation. When capturing at an endpoint, remember checksum offload and segmentation offload can make packet analyzers show oversized segments or incomplete checksums at capture time.

Open the capture file in Wireshark, find the relevant TCP stream, and apply display filters:

| Display filter | Meaning |
|---|---|
| tcp.stream == 4 | View only one specific TCP stream; replace 4 with the stream index. |
| tcp.analysis.retransmission | Segments identified by Wireshark as retransmissions. |
| tcp.analysis.fast_retransmission | Retransmissions identified as fast retransmissions. |
| tcp.analysis.spurious_retransmission | Retransmissions Wireshark considers potentially unnecessary. |
| tcp.analysis.out_of_order | Segments identified as arriving out of order. |
| tcp.analysis.duplicate_ack | ACKs identified as duplicate ACKs. |
| tcp.analysis.lost_segment | Wireshark infers a missing segment gap in the capture. |
| tcp.options.sack | Shows packets carrying the SACK option when decoded. |

Field names and analysis rules can change between Wireshark versions. If a filter is unrecognized, check autocomplete or the field list for your version.

### Inspecting Packet Details

Select a segment and expand Transmission Control Protocol. Focus on:

- Sequence number and sequence number range.
- Acknowledgment number.
- TCP segment length.
- Flags, especially ACK, SYN, FIN, and RST.
- Window size and window scaling.
- SACK blocks if present.
- TCP timestamps if negotiated.

Use Analyze → Follow → TCP Stream to inspect endpoints and unencrypted application content. Use Statistics → TCP Stream Graphs, particularly Time-Sequence (tcptrace), to plot sequence numbers over time. Gaps or retransmission points on the graph highlight regions needing deeper inspection.

### Reading ACK Progression

A practical approach is building a chronological table:

1. Record the sequence range of each transmitted segment.
2. Record ACK numbers from the receiver.
3. Mark the first point where ACK stops advancing.
4. Locate the segment whose sequence range fills the gap.
5. Check SACK blocks to see whether later data arrived.
6. Determine whether the sender retransmitted before/after receiving enough duplicate ACKs or after RTO.
7. Verify whether ACK advances after the retransmission.

Do not just count flagged packets. Match byte ranges and ACK numbers; TCP can retransmit the same byte range using different segment sizes.

## 9. Using tcpdump and Socket Metrics for Correlation

You can display absolute TCP sequence numbers using `-S` when reading text output:

~~~bash
sudo tcpdump -ni eth0 -nn -tttt -S -vv \
  'host 192.0.2.20 and tcp port 443'
~~~

Or write a pcap and analyze it with Wireshark or tshark:

~~~bash
sudo tcpdump -ni eth0 -s 0 -w tcp-recovery.pcap \
  'host 192.0.2.20 and tcp port 443'
~~~

Filter TCP indicators in tshark:

~~~bash
tshark -r tcp-recovery.pcap \
  -Y 'tcp.analysis.retransmission || tcp.analysis.out_of_order || tcp.analysis.duplicate_ack'
~~~

On Linux, the following command provides internal TCP information for active sockets:

~~~bash
ss -ti
~~~

Depending on the kernel and iproute2 version, output may include RTT, RTO, congestion window, retransmission counts, or pacing info. These reflect live socket state at query time and do not replace historical packet captures.

## 10. Isolating the Root Cause

When seeing retransmissions or duplicate ACKs, inspect in order:

### Step 1: Identify the Exact Flow

Record IP addresses, ports, protocol, and TCP stream. Make sure you are not mixing packets from another connection or a later connection reusing the same port.

### Step 2: Identify the Suspected Byte Range

Use sequence numbers and payload lengths to determine the unacknowledged byte range. Do not rely solely on Wireshark packet numbers, as packet numbers reflect capture order rather than TCP sequence numbers.

### Step 3: Inspect ACK and SACK

If ACKs repeat the same value while SACK shows later blocks arrived, the receiver is likely awaiting a missing byte range. If ACKs stall without new trailing segments, the sender may have no further data to trigger duplicate ACKs.

### Step 4: Distinguish Fast Retransmit and RTO

Compare retransmission timing against duplicate ACKs, RTT, and RTO. Enough duplicate ACKs suggests fast retransmit; a longer stall without duplicate ACKs suggests RTO. Modern algorithms may use other signals, so treat this as trace-based classification rather than absolute proof of internal algorithm state.

### Step 5: Correlate Both Sides

Capture at both sender and receiver if possible. Verify whether the segment left the sender, arrived at the receiver, whether the ACK returned to the sender, and whether the retransmission reached the receiver. Check forward and return paths separately because routing can be asymmetric.

### Step 6: Check Load and Devices

Inspect interface error/drop counters, Wi-Fi retries, queue congestion, CPU load, firewall counters, NAT state, and capture drop counters. If only one application is affected, inspect socket buffers, receive window, slow application reads, and resource limits.

## 11. Scenarios That Easily Cause Misinterpretation

### Mid-Connection Capture Start

If capturing begins after a flow has already transferred data, Wireshark misses earlier segments. An initial observed segment with a high sequence number may be mistaken for missing data even though the capture simply started late.

### Capture Packet Drops

If the capture host cannot keep up with packet rates, the capture engine can drop packets. Wireshark will see gaps in the trace and may label lost segments or retransmissions even when the real network lost nothing. Check capture drop statistics and increase buffers if needed.

### TCP Offload

TSO/GSO on the sender can make host captures show a large buffer before the NIC splits it into segments. GRO/LRO on the receiver can coalesce multiple segments into a large unit. Checksum offload can also make checksums in pre-NIC captures appear invalid. Compare against off-host captures or temporarily disable offloads in a controlled test environment when verification is needed.

### Path Reordering

A delayed segment can trigger duplicate ACKs and fast retransmit before the original segment arrives. When the original segment shows up after the retransmission, the trace contains two copies of the same byte range. That does not mean the application received duplicate data; TCP deduplicates bytes by sequence number.

### ACK Compression or Delayed ACK

ACKs can be delayed or arrive in bursts due to the receiver, network, or middleboxes. Observed ACK timing does not always reflect the exact moment the receiver got each segment. Analysis must consider both directions and TCP state.

## 12. How Do Retransmissions Affect Performance?

Packet loss and retransmissions can increase request completion time, reduce throughput, and alter the congestion window. When TCP detects congestion, it may reduce its sending rate to avoid overloading the network.

Typical effects:

- **Latency:** the receiver may have to wait for missing bytes before delivering ordered data to the application.
- **Throughput:** retransmitted data consumes bandwidth; congestion control may shrink the sending window.
- **CPU:** packet processing, checksums, and retransmissions increase load on endpoints or middleboxes.
- **Buffering:** out-of-order data must be held in the receive buffer.
- **Timeouts:** if ACKs do not arrive and fast recovery signals are insufficient, the sender may wait for RTO.

Not every retransmission has the same impact. A single retransmission on a low-RTT link may cause only a brief hiccup; consecutive losses or RTOs on a high-RTT path can push requests past deadlines. Measure actual latency and throughput rather than extrapolating from a single retransmission count.

## 13. Symptom and Investigation Table

| Indicator | May indicate | Needs verification |
|---|---|---|
| Repeating ACK number | Receiver waiting for missing bytes or reordering | Segment sequence range, SACK, and later arrivals |
| Out-of-order segments | Packets arriving out of sequence | Both-end captures, routing path, multipath, and capture drops |
| Fast retransmission | Sender inferred loss from duplicate ACKs/SACK | ACK count, SACK blocks, and TCP algorithm |
| Retransmission after a long pause | Possibly RTO | RTT/RTO, ACK loss, and bidirectional captures |
| Spurious retransmission | Original segment arrived late or ACK was delayed | DSACK/timestamps if present and receiver-side capture |
| ACK advances after retransmission | Missing byte range filled and cumulative ACK grew | Verify whether receiver got all expected data |
| Duplicate ACK with SACK | Data beyond the gap has arrived | Identify the missing byte range |
| Retransmissions rise under load | Possibly congestion, queue drops, or host overload | Interface counters, queues, CPU, and network metrics |

## 14. Common Misconceptions

- **Out-of-order means a packet was lost.** False; the segment may simply be delayed and arrive later.
- **Duplicate ACKs are buggy or meaningless duplicate packets.** False; they can signal that the receiver is still awaiting a specific byte range.
- **Three duplicate ACKs is always the sole condition for retransmission.** False; that is the classic fast-retransmit rule, whereas modern TCP stacks can use SACK and other loss-detection algorithms.
- **A retransmission proves a router dropped a packet.** False; ACKs can be lost, segments reordered, or the capture could have dropped packets.
- **ACK 1500 confirms byte 1500 was received.** False; cumulative ACK 1500 states the next byte expected by the receiver is 1500.
- **SACK replaces cumulative ACK.** False; SACK adds information about blocks received beyond the contiguous span.
- **Wireshark labeling a retransmission is absolute proof.** False; labels are inferred from the capture and can be affected by capture loss, offloads, or vantage point.
- **TCP retransmissions deliver duplicate bytes to the application.** Normally no; TCP deduplicates bytes by sequence number before delivering the stream to the application.
- **A single client-side capture is enough to pinpoint where packets were lost.** False; compare captures at both ends, counters, and intermediate device state.

## Conclusion

Sequence numbers mark byte positions in the TCP stream; cumulative ACK indicates the next byte the receiver expects. Out-of-order describes arrival order, duplicate ACK shows cumulative ACK has not advanced, and retransmission is the sender resending previously transmitted data. These signs are related but do not prove the same root cause: reordering can generate duplicate ACKs, ACK loss can cause retransmissions, and incomplete captures can trigger false analyzer warnings. Read sequence ranges together with ACK/SACK, distinguish fast retransmit from RTO, capture at both ends, and correlate socket/interface metrics before concluding.
