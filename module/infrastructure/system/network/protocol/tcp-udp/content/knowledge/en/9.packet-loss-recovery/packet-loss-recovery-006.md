# RACK and Time-Based Packet Loss Detection

TCP must detect lost segments to retransmit data and restore the byte stream. Traditional methods typically rely on duplicate ACKs: the receiver receives data beyond a gap and repeats the ACK waiting for the missing byte. This works well in many cases, but can be slow to detect loss when little data is in flight, when the last packet of a stream is lost, or when packets are reordered.

**RACK (Recent ACKnowledgment)** is a packet-loss detection mechanism based on transmission timestamps and evidence that newer data has been acknowledged. RACK checks which packets were recently delivered, which packets sent earlier remain unacknowledged, and the elapsed time between them. This mechanism is specified alongside **TLP (Tail Loss Probe)** in the RACK-TLP algorithm, helping TCP handle packet loss in many scenarios without waiting for an overly long RTO.

RACK-TLP is specified in RFC 8985. Exact timer details and reordering policies may vary across TCP stack versions; this lesson focuses on the core principles and how to read symptoms on a TCP stream.

After this lesson, you will be able to:

- Explain why duplicate ACKs do not always detect packet loss quickly.
- Describe how RACK uses transmission timestamps and ACKs/SACKs to infer lost packets.
- Explain the role of the reordering window when packets arrive out of order on the network.
- Distinguish RACK loss detection, TLP probes, and retransmission timeouts (RTO).
- Read a simple timeline to determine why RACK marks a packet as lost.
- Analyze the limitations of packet captures and TCP metrics when diagnosing RACK.

## 1. Why Is Time-Based Packet Loss Detection Needed?

### 1.1. Duplicate-ACK-Based Detection

In the traditional TCP model, the receiver sends cumulative ACKs for the next expected byte. If a segment is lost while later segments arrive, the receiver can send multiple duplicate ACKs with the same acknowledgment number. The sender uses the duplicate ACK stream as a sign that a byte range is missing.

For example, the sender transmits:

```text
Seq=1000, Len=500   bytes 1000-1499
Seq=1500, Len=500   bytes 1500-1999   <-- lost
Seq=2000, Len=500   bytes 2000-2499
Seq=2500, Len=500   bytes 2500-2999
```

The receiver receives the first segment, then receives two segments after the gap. The cumulative ACK stays at `1500`; the repeated ACKs can help the sender trigger fast retransmit.

This approach has several limitations:

- If only one or two segments follow the lost region, the sender may not receive enough duplicate ACKs to trigger fast retransmit.
- If the last segment of a burst is lost, there is no trailing data to generate duplicate ACKs.
- If packets arrive out of order, duplicate ACKs can appear even when no packet was lost.
- Lost or delayed ACKs can make observed signals difficult to interpret.

RACK supplements detection with a transmission-time perspective, helping detect packet loss in cases lacking enough duplicate ACKs.

### 1.2. ACKs/SACKs Indicate Which Data Was Delivered

TCP ACKs acknowledge contiguously received bytes. If SACK is negotiated, the receiver can also report byte blocks received out of order. The sender gains additional information about which data regions arrived even while the cumulative ACK is still waiting on a gap.

RACK uses this delivery evidence to update the most recently acknowledged packet and correlates that evidence with packet transmission times. If an earlier-sent packet remains unacknowledged after a later-sent packet has been acknowledged, the older packet is likely lost.

## 2. RACK Principles

### 2.1. RACK Tracks Transmission Timestamps

The TCP sender can store metadata for each transmitted packet or data range, including its transmission timestamp. This is internal state of the TCP stack, not a new sequence number field in the TCP header.

When an ACK or SACK indicates a packet was delivered, RACK records the transmission time of the newly acknowledged packet. The packet with the most recent transmission timestamp among acknowledged packets becomes the reference point for comparing packets still awaiting ACKs.

If an older packet remains unacknowledged after there is evidence that a later-sent packet arrived, RACK can treat the older packet as lost once the elapsed time difference is sufficiently large per the **reordering window**.

### 2.2. High-Level Timing Condition

You can picture the simple inference condition as follows:

```text
Packet A: sent at t=10 ms, unacknowledged
Packet B: sent at t=20 ms, acknowledged

If B is acknowledged and sufficient reordering tolerance has elapsed,
RACK can mark A as lost.
```

A conceptual representation:

\[
TransmitTime(A) \leq TransmitTime(B) - ReorderingWindow
\]

Where B is an acknowledged packet sent after A, and A remains unacknowledged. This formula illustrates only the core time comparison and does not replace the full algorithm or timer management conditions in a TCP stack.

RACK does not simply mark every older packet as lost the instant a newer ACK arrives. It must consider transmission timestamps, acknowledgment state, and a tolerance window to avoid mistaking reordered packets for genuinely lost packets.

### 2.3. Timeline Example

Suppose the sender transmits three consecutive packets with TCP payload:

| Packet | Send Time | Byte Range | Outcome at Receiver |
|---|---:|---|---|
| A | 10 ms | 1000–1499 | Unacknowledged |
| B | 20 ms | 1500–1999 | Arrived and acknowledged via SACK while gap A still exists |
| C | 30 ms | 2000–2499 | Arrived and acknowledged |

If B or C is acknowledged while A remains unacknowledged, the sender has evidence that later-sent data arrived. Once the wait time dictated by the reordering window has elapsed, RACK can mark A as lost and enter byte range 1000–1499 into recovery.

If A was merely delayed and arrives within the reordering window, RACK can wait longer instead of retransmitting prematurely. The goal is to balance fast loss detection against avoiding unnecessary retransmissions.

### 2.4. RACK Operates on Packets, While TCP Still Guarantees a Byte Stream

RACK detects loss at the packet/segment level based on transmission timing. However, TCP still manages data via sequence numbers and byte ranges. When recovery is needed, TCP retransmits the unacknowledged data; resegmentation may differ from the initial transmission.

Accordingly, do not think of RACK as a packet-numbering mechanism replacing sequence numbers. Sequence numbers still identify bytes in the stream; RACK adds timing information to decide when an outstanding packet is likely lost.

## 3. Reordering Window: Tolerance for Out-of-Order Packets

### 3.1. Why Is Tolerance Needed?

Networks do not guarantee every packet follows the exact same path or experiences identical processing time. Two packets sent in the order A then B may arrive at the receiver in the order B then A. This is **packet reordering**.

If the sender retransmitted A the moment it saw B acknowledged, it could produce a redundant retransmission: A was not lost, just traveling slower than B. The reordering window lets RACK wait a period before concluding the older packet was lost.

### 3.2. Adaptive Reordering Window

RACK can adjust its tolerance based on observed evidence of packet reordering. If the connection has observed reordering, TCP can maintain an appropriate tolerance interval to reduce the risk of premature retransmission.

At a high level:

- Tolerance too small: detects fast, but easily retransmits packets that were merely delayed or reordered.
- Tolerance too large: fewer redundant retransmissions, but slower detection of genuine loss.
- Adaptive tolerance: uses observed history to balance recovery speed and accuracy.

The exact value and update logic for the reordering window depend on the TCP algorithm and implementation version. Do not assume every operating system uses the same constant or policy.

### 3.3. Reordering Is Not the Same as Loss

| Phenomenon | Symptom | Meaning |
|---|---|---|
| Packet loss | A byte range never reaches the receiver; later-sent packets may arrive | Missing data needs recovery. |
| Packet reordering | A packet arrives later than a packet sent after it | Data may still arrive completely, just in a different arrival order than send order. |
| ACK loss | Data may have reached the receiver, but acknowledgment does not reach the sender | The sender may not know the data was received. |
| ACK delay | ACK arrives late due to delayed ACK or slow return path | Insufficient basis to conclude data or ACK loss. |

RACK focuses on distinguishing older unacknowledged packets from newer acknowledged packets while using the reordering window to reduce false positives from reordering.

## 4. RACK Compared to Duplicate ACK and SACK

### 4.1. Duplicate ACK Is an Indirect Signal

Duplicate ACKs indicate the receiver is still waiting for the same initial byte. If many trailing segments arrive, the sender can infer the gap is data loss. However, if insufficient trailing data follows, duplicate ACKs do not appear in large enough numbers to trigger fast retransmit.

RACK does not rely solely on duplicate ACK counts. It uses ACK/SACK evidence together with transmission timestamps to recognize which packets were delivered and which older packets remain in the unacknowledged queue.

### 4.2. SACK Reports Received Byte Ranges

SACK reports byte blocks received out of order. This is valuable input for RACK because the sender learns which packets or byte ranges reached the receiver even when the cumulative ACK has not advanced past a gap.

SACK and RACK address two complementary aspects:

- SACK describes **which byte ranges arrived**.
- RACK uses packet **transmission timestamps** and arrival evidence to infer which unacknowledged packets were likely lost.

SACK does not by itself decide when a packet is considered lost. Nor does RACK replace ACK/SACK in the TCP header.

### 4.3. RACK and Fast Retransmit Can Coexist

RACK is a packet-loss detection algorithm that can work alongside TCP's ACK/SACK and recovery mechanisms. Modern TCP stacks can use RACK-TLP for loss detection while duplicate ACK signals remain useful for monitoring and compatibility.

Do not assume that enabling RACK stops duplicate ACKs from being sent or makes SACK unnecessary. Each plays a distinct role in reporting data state and detecting loss.

## 5. TLP: Probing for Loss at the End of a Stream

### 5.1. Tail Loss Is Hard to Detect

**Tail loss** occurs when the last packet or one of the near-last packets of a data burst is lost. With no trailing data packets arriving at the receiver to generate duplicate ACKs, the sender might have to wait for RTO to detect the issue.

Example:

```text
Sender -> Receiver
  Data A -------------------------------> received
  Data B -------------------------------> received
  Data C --------X (last packet lost)

  No trailing data left to generate duplicate ACKs.
  Sender may have to wait for RTO without another probe.
```

For request/response applications or short bursts, waiting a full RTO can significantly increase transaction completion latency.

### 5.2. TLP Sends a Probe to Elicit Evidence

**Tail Loss Probe (TLP)** is a mechanism that sends a probe when unacknowledged data sits at the end of a stream and the sender suspects tail loss. The probe is typically new data if application data is available to send; otherwise, TCP can retransmit the last unacknowledged data.

The probe's goal is to prompt the receiver to respond with an ACK/SACK. That response can provide evidence for RACK to determine that the earlier packet was lost and recover sooner than RTO.

TLP does not mean the last packet has already been declared lost. It is a controlled probe to avoid waiting for RTO in tail loss scenarios.

### 5.3. How TLP and RACK Work Together

High-level workflow:

1. The sender has sent data that remains unacknowledged.
2. No new ACK arrives within the expected timeframe, and there is no trailing data to generate duplicate ACKs.
3. The TLP timer expires prior to RTO under appropriate conditions.
4. The sender transmits a probe: new data or a retransmission of the last unacknowledged range.
5. The receiver responds with an ACK/SACK if it receives the probe or related data.
6. RACK uses the ACK/SACK evidence and transmission timestamps to determine which packet was genuinely lost; if no progress occurs, RTO remains the fallback mechanism.

TLP stimulates feedback; RACK uses that feedback and timing to detect loss. The two mechanisms complement each other in RACK-TLP.

## 6. Distinguishing RACK, TLP, and RTO

| Mechanism | Primary Role | When Is It Useful? | Is It a Retransmission? |
|---|---|---|---|
| RACK | Detects unacknowledged packets likely lost based on send time and newer ACKs/SACKs | Packet loss under reordering or when duplicate ACKs are unclear | Not a send action itself; it decides which packet/range is marked lost for recovery to handle. |
| TLP | Sends a probe to stimulate ACKs/SACKs when tail loss is suspected | Last packet of a burst is lost with no trailing data to trigger duplicate ACKs | The probe may be new data or a retransmission depending on send state. |
| RTO | Fallback timer for unacknowledged data | No advancing ACK within the timeout interval | When RTO expires, sender retransmits unacknowledged data and adjusts timer per algorithm. |

Do not confuse these three mechanisms as three names for the same retransmission. RACK is a loss detector, TLP is a probe strategy, and RTO is a timeout fallback.

## 7. Illustrative RACK-TLP Timelines

### 7.1. Losing a Packet Mid-Stream

```text
Time           Sender                         Receiver
   |              |                               |
  10 ms           |---- Packet A ---------------->| receives A
  20 ms           |---- Packet B ----X            | B lost
  30 ms           |---- Packet C ---------------->| receives C
  35 ms           |<--- ACK/SACK -----------------| reports C arrived,
   |              |                               | still missing B
   |              | RACK compares send time       |
   |              | of B with ACKed packet        |
   |              | waits reordering window       |
   |              |---- retransmit B ------------>| receives B
   |              |<--- advancing ACK ------------| acknowledges contiguous range
```

Packet C is acknowledged even though B is still missing. Once the reordering window duration elapses, RACK can mark B as lost and trigger recovery.

### 7.2. Losing the Last Packet of a Stream

```text
Time           Sender                         Receiver
   |              |                               |
  10 ms           |---- Packet A ---------------->| receives A
  20 ms           |---- Packet B ---------------->| receives B
  30 ms           |---- Packet C ----X            | C lost
   |              |                               |
   |              | no packet after C             |
   |              | no new duplicate ACKs         |
   |              |                               |
  later           |---- TLP probe --------------->| receives probe
   |              |<--- ACK/SACK -----------------| response
   |              |                               |
   |              | RACK evaluates packet C       |
   |              | and recovers if lost          |
```

If the probe or its ACK is also lost, TCP still falls back to RTO to guarantee a recovery opportunity. TLP reduces wait time in suitable cases without eliminating RTO.

## 8. Performance Impact of RACK-TLP

### 8.1. Faster Recovery in Certain Cases

RACK can detect lost packets without waiting for a fixed number of duplicate ACKs. TLP can elicit feedback for tail loss when no trailing data exists. This is particularly beneficial for connections with short bursts, request/response patterns, and streams with few packets in flight.

### 8.2. Fewer Redundant Retransmissions Under Reordering

The reordering window lets TCP wait long enough to distinguish delayed packets from lost packets. This can reduce unnecessary retransmissions in networks experiencing packet reordering.

### 8.3. Does Not Eliminate All Latency or Packet Loss

RACK-TLP does not guarantee instant detection of every packet loss. Effectiveness depends on ACKs/SACKs, sending schedule, RTT, reordering, window state, timers, and TCP stack implementation. If the path drops both data and ACKs, or probes receive no response, TCP may still have to wait for RTO.

Nor does RACK prevent the physical network from dropping packets. It improves how the sender recognizes and recovers when evidence of packet loss exists.

## 9. Analyzing RACK-TLP in Practice

### 9.1. Do Not Confuse RACK Timestamps with the TCP Timestamp Option

RACK relies on transmission timestamps recorded internally by the TCP stack for packets. This is sender metadata used in loss detection.

The TCP Timestamp option (TSval/TSecr) is an on-the-wire option that supports RTT measurement and PAWS. It is not the same field as RACK's internal transmission timestamp. A packet capture containing the TCP Timestamp option does not directly reveal the exact transmission timestamp values RACK uses to decide loss.

### 9.2. Wireshark

Wireshark helps observe sequence numbers, ACKs/SACKs, packet timestamps, retransmissions, and out-of-order deliveries. Useful display filters include:

```text
tcp.stream eq 0
tcp.analysis.retransmission
tcp.analysis.fast_retransmission
tcp.analysis.duplicate_ack
tcp.analysis.out_of_order
tcp.options.sack_le
tcp.options.sack_re
```

Replace `0` with the TCP stream being analyzed. Wireshark's analysis labels are based on the packet capture and heuristics; they do not directly prove the kernel used RACK or reveal the exact internal reordering window.

### 9.3. tcpdump

You can capture a TCP stream for offline analysis:

```bash
sudo tcpdump -ni eth0 -s 0 -w rack-analysis.pcap 'tcp and host 192.0.2.20'
```

Replace the interface and address with those of your authorized test environment. When opening the capture in Wireshark, inspect sequence ranges, SACK blocks, timing between sent packets and ACKs, and retransmissions.

### 9.4. Observing TCP State on Linux

The `ss` command can display socket-level TCP statistics:

```bash
ss -ti dst 192.0.2.20
```

Output varies by kernel and iproute2 version; it may include RTT, retransmissions, RTO, congestion window, and other TCP fields. Not every version directly exposes RACK state or all related counters. Use these metrics alongside packet captures and documentation for the running kernel.

### 9.5. Investigation Workflow

1. Identify the TCP stream and sending direction experiencing retransmissions.
2. Record sequence ranges, payload lengths, and initial transmission timestamps.
3. Locate ACKs/SACKs acknowledging packets transmitted later.
4. Identify which older packets remain unacknowledged.
5. Check delays between transmissions and ACKs; consider packet reordering before concluding loss.
6. Check whether a TLP probe appears at the end of a burst, and whether the probe triggers a new ACK/SACK.
7. If retransmissions appear only after a long timeout, check whether RTO fired.
8. Compare captures at both sender and receiver if needed to determine where packets or ACKs were dropped.
9. Cross-check with socket statistics and TCP stack version; a single capture cannot definitively prove which internal algorithm made the decision.

## 10. Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| RACK only counts duplicate ACKs | RACK uses transmission timestamps and ACK/SACK evidence to infer loss. |
| RACK immediately retransmits every packet older than a newly ACKed packet | RACK evaluates acknowledgment state and the reordering window to avoid concluding too early. |
| TLP and RACK are the same algorithm | TLP sends probes; RACK uses ACKs/SACKs and timing to detect lost packets. |
| TLP only retransmits the last packet | Probes can be new data if data is available to send, or a retransmission of the last unacknowledged range. |
| RACK makes RTO unnecessary | RTO remains the timeout fallback when no progress occurs or probes fail. |
| The TCP Timestamp option is the timestamp RACK uses | RACK uses internal transmission-time metadata; the TCP Timestamp option is a wire field for other purposes. |
| Wireshark labeling a retransmission means packet loss is confirmed | Labels are capture-based analyses; reordering, capture drops, and offloading can affect results. |
| Out-of-order packets are always packet loss | Packets may simply be delayed; the reordering window helps reduce redundant retransmissions. |

## 11. Self-Check

**Scenario 1:** The sender transmits packet A before packet B. B is acknowledged while A remains unacknowledged. What information will RACK inspect before marking A as lost?

**Hint:** RACK inspects the transmission times of A and B, their ACK/SACK state, and the reordering window. If A has been unacknowledged long enough beyond the tolerance, A can be considered lost.

**Scenario 2:** A burst ends with packet C being lost. There are no packets after C to generate duplicate ACKs. Which mechanism can help the sender obtain feedback earlier than RTO?

**Hint:** TLP can send a probe to stimulate an ACK/SACK. That response provides additional evidence for RACK to evaluate the last packet.

**Scenario 3:** Packet A is sent before B, yet arrives after B. Why is the reordering window important?

**Hint:** It provides a tolerance window giving A a chance to arrive before the sender marks A as lost, reducing redundant retransmissions caused by reordering.

**Scenario 4:** Wireshark shows the TCP Timestamp option in a packet. Can you read that value as RACK's internal transmit timestamp?

**Hint:** No. The TCP Timestamp option is an on-the-wire field; RACK uses internal TCP stack transmission-time metadata.

**Scenario 5:** A capture only shows retransmissions after a long pause. Can you conclude RACK is disabled?

**Hint:** No. Captures do not directly show internal TCP stack configuration or state. You must inspect kernel settings, socket metrics, timers, and dual-end captures.

## Conclusion

RACK detects packet loss by combining packet transmission timestamps with ACK/SACK evidence showing that later-sent packets reached the receiver. The reordering window prevents mistaking reordered packets for lost packets. TLP sends probes to elicit ACKs/SACKs when the end of a burst may be lost with no trailing data to generate duplicate ACKs. RTO remains the fallback mechanism if no progress is made. When diagnosing, correlate sequence ranges, ACKs/SACKs, transmission times, retransmissions, and TCP metrics; the on-the-wire TCP Timestamp option is not the internal transmit timestamp used by RACK.
