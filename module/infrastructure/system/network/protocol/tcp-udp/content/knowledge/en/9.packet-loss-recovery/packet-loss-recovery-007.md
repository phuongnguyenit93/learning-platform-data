# Tail Loss Probe and Packet Loss at the End of a Flight

When TCP transmits a series of consecutive segments, losing a middle segment usually leaves trailing segments arriving at the receiver. Those later segments create a data gap and can cause the receiver to send multiple **Duplicate ACKs**. The sender uses this signal to detect packet loss early. However, if the lost segment is the last segment of a transmission flight, no trailing data remains to trigger Duplicate ACKs. The sender may have to wait for a **Retransmission Timeout (RTO)** to learn that the final data never arrived.

**Tail Loss Probe (TLP)** addresses that situation by proactively sending a probe packet when data remains unacknowledged past an expected duration. The probe elicits feedback from the receiver, helping the sender detect data loss earlier than RTO. In modern TCP stacks, TLP is typically paired with **RACK (Recent ACKnowledgment)** to identify lost segments based on send timestamps and received feedback. TLP does not replace cumulative ACKs, SACK, or RTO; it adds a way to elicit feedback when a transmission ends with a loss gap.

## 1. Why Is Packet Loss at the End of a Flight Hard to Detect?

TCP numbers bytes in the data stream. The receiver sends cumulative ACKs to report the next byte it expects. If a middle segment is lost while segments with higher sequence numbers arrive, the receiver holds the out-of-order data and repeats the ACK number at the missing byte. The sender may receive enough Duplicate ACKs to trigger Fast Retransmit.

Packet loss at the end of a flight differs because no newer segments follow to arrive at the receiver. If the final segment is lost, the receiver receives nothing new to trigger Duplicate ACKs. The sender only knows the data remains unacknowledged; without another signal, it must wait for the RTO timer.

For example, the sender transmits three segments:

| Segment | Byte Range | Outcome |
|---|---|---|
| 1 | `[1000, 1500)` | Reaches receiver |
| 2 | `[1500, 2000)` | Reaches receiver |
| 3 | `[2000, 2500)` | Lost |

The receiver has contiguously received up to byte 2499, so the ACK number is `2500`. Since segment 3 is the final data in the flight, no segment follows it to generate additional repeated ACKs. The sender cannot rely on a Duplicate ACK sequence as it could when segment 2 was lost and segment 3 still arrived.

```mermaid
sequenceDiagram
    participant S as Sender
    participant R as Receiver
    S->>R: Segment 1 [1000,1500)
    R-->>S: ACK 1500
    S->>R: Segment 2 [1500,2000)
    R-->>S: ACK 2000
    S-xR: Segment 3 [2000,2500) lost
    Note over S,R: No trailing segment reaches receiver to generate Duplicate ACKs
    Note over S: Without a probe, sender may have to wait for RTO
```

This is **tail loss**: one or more final packets of a transmission burst are lost. It can happen at the end of an HTTP response, a socket write, a file transfer, or anytime an application pauses sending after pushing data onto the network.

## 2. RTO and the Limitation of Waiting Solely for Timeout

RTO is the timer TCP uses to retransmit unacknowledged data when no ACK arrives within the estimated duration. RTO must be long enough to avoid premature retransmissions when the network merely has high latency. Thus, it is a necessary fallback, yet it can make tail loss recovery slower than a normal RTT.

When the final segment is lost with no packets following it, the sender can sit waiting for an ACK until RTO expires. Then the sender retransmits the unacknowledged data. If the ACK for the retransmission arrives, the TCP stream continues normally.

RTO remains necessary because the probe itself can also be lost, the receiver may be unresponsive, or the link may be disrupted. TLP lets the sender try eliciting early feedback; if the probe fails to produce useful feedback, RTO remains the final recovery mechanism.

## 3. How Does Tail Loss Probe Work?

TLP sets a probe timer for a connection that has data awaiting acknowledgment. If no ACK arrives before this timer expires, the sender transmits a **probe packet** to create another opportunity for receiver feedback. Depending on data availability, the probe can be:

- **Retransmitting the last unacknowledged data segment:** used when the sender has no suitable new data to send. If the final segment was genuinely lost, the retransmission can reach the receiver and advance the cumulative ACK.
- **Sending a new data segment:** used when the application has fresh data ready to send and transmission limits allow. If earlier data was lost, the new segment can arrive past the gap and prompt the receiver to respond with repeated ACKs or SACK blocks.

A probe is not a separate TCP control message with a new flag. It is a data-carrying TCP packet sent with the goal of eliciting an ACK response. Choosing between a retransmission and new data depends on send state, available application data, and the TCP implementation.

```mermaid
flowchart TD
    A[Sender still has unacknowledged data] --> B[Wait for ACK during TLP interval]
    B --> C{ACK arrives before timer expires?}
    C -->|Yes| D[Continue normal transmission]
    C -->|No| E[Send a probe packet]
    E --> F{How does receiver respond?}
    F -->|ACK advances| G[Data acknowledged]
    F -->|Repeated ACK or SACK reports gap| H[Detect potentially lost data range]
    H --> I[RACK or recovery mechanism selects data to retransmit]
    F -->|No useful ACK| J[Continue waiting for RTO]
    J --> K[RTO retransmission if still unacknowledged]
```

TLP is typically designed to send the probe before RTO expires. The timer is computed from RTT estimates and algorithmic bounds, though exact values depend on implementation and configuration. Do not apply a single fixed timeout value across all operating systems or connections.

## 4. Two Examples of Post-Probe Responses

### Case A: Final Segment Was Lost, Probe Retransmits That Segment

The sender transmitted segment `[2000, 2500)` but received no ACK. When the TLP timer expires, the sender retransmits the last segment. The receiver receives the missing data, merges it into the contiguous stream, and sends ACK number `2500`. The sender knows the data is acknowledged without waiting out the full RTO.

```mermaid
sequenceDiagram
    participant S as Sender
    participant R as Receiver
    S->>R: Segment [1000,1500)
    R-->>S: ACK 1500
    S->>R: Segment [1500,2000)
    R-->>S: ACK 2000
    S-xR: Segment [2000,2500) lost
    Note over S: TLP timer expires before RTO
    S->>R: TLP probe: retransmit [2000,2500)
    R-->>S: ACK 2500
```

In this case, the probe directly recovers the lost tail segment. The ACK advances because the receiver has received all contiguous bytes through the end of that data range.

### Case B: Probe Is New Data and Elicits Gap Feedback

Suppose the sender has new data `[2500, 3000)` after segment `[2000, 2500)` was lost. The probe can carry this new data. The receiver receives the new data while still missing `[2000, 2500)`, so the cumulative ACK stays at `2000`. If SACK was negotiated, the receiver can report that range `[2500, 3000)` arrived. The sender gains additional information to identify and recover the missing range.

```mermaid
sequenceDiagram
    participant S as Sender
    participant R as Receiver
    S-xR: Segment [2000,2500) lost
    Note over S: TLP timer expires; new data available
    S->>R: TLP probe: data [2500,3000)
    R-->>S: ACK 2000 (may include SACK [2500,3000))
    Note over S: Feedback indicates probe arrived while gap persists
    Note over S: RACK can mark older segment lost after checking reordering window
    S->>R: Retransmit range [2000,2500)
    R-->>S: ACK 3000
```

Without SACK, the receiver can still send a repeated ACK at `2000`, though the sender has less information about which new data range arrived. With SACK, the sender more clearly distinguishes received ranges from missing ranges.

## 5. How Do TLP and RACK Coordinate?

**RACK (Recent ACKnowledgment)** is a loss-detection mechanism based on packet transmission timestamps and feedback showing that a later-sent packet was received. Rather than only counting Duplicate ACKs, RACK compares transmission times of unacknowledged packets against a newer acknowledged packet, while accounting for a tolerance window for packet reordering.

TLP and RACK have complementary roles:

- **TLP elicits feedback:** when no trailing packets exist to generate repeated ACKs, TLP sends a probe so the receiver has an opportunity to respond.
- **RACK evaluates data loss:** if the probe or a newer packet is acknowledged while an older packet remains unacknowledged past the appropriate reordering window, RACK can mark the older packet as lost and request retransmission.
- **SACK reports received ranges:** when negotiated, SACK informs the sender which bytes the receiver holds beyond the contiguously acknowledged cumulative ACK range.

RACK avoids treating every out-of-order packet as immediately lost. If the older packet is merely delayed within reordering limits, the sender can wait longer rather than retransmitting unnecessarily. Once timing evidence is strong enough, RACK marks the loss and TCP retransmits the data.

TLP does not by itself identify which exact packet was lost in every scenario. Its primary goal is to generate fresh feedback. RACK, SACK, and TCP recovery rules use that feedback to decide the next step. Detailed coordination depends on the TCP stack; RFC 8985 specifies RACK-TLP.

## 6. When Does TLP Help and When Does It Not?

TLP is most useful when a connection has unacknowledged data awaiting ACK, yet no trailing packets follow to generate loss feedback. Examples include:

- The final packet of a server response is lost right before the server stops sending.
- The last write of a file transfer is lost while the application temporarily has no new data.
- One or a few trailing segments of a burst are lost, stalling the cumulative ACK with no segments after the gap.
- Connections with relatively stable RTT, allowing the probe timer to elicit feedback before RTO without excessive sensitivity to reordering.

TLP does not guarantee every packet loss is recovered immediately. Limiting situations include:

- **The probe is also lost:** the sender receives no useful feedback and ultimately falls back to RTO.
- **No unacknowledged data exists:** there is no tail data to probe; TCP does not need to send a probe just to check an idle connection.
- **The application has no new data:** the sender may have to retransmit the last unacknowledged data instead of sending a new probe.
- **Packets are merely reordered:** the probe may expose a gap, but RACK must evaluate the reordering window to avoid premature retransmission.
- **The path is disconnected or ACKs are filtered:** the probe cannot elicit a response if the receiver or return path is down.

TLP does not replace TCP keepalive. Keepalive checks an idle connection according to its own policy; TLP handles data awaiting ACK at the end of a transmission burst. Nor is it a zero-window probe: persist/zero-window probing handles situations where the receiver advertises a receive window of 0 and the sender must check when the window reopens.

## 7. Comparing TLP, Fast Retransmit, and RTO

| Mechanism | Trigger Signal | Primary Action | Typical Scenario |
|---|---|---|---|
| Fast Retransmit | Sufficient Duplicate ACKs per algorithm, typically 3 in classic TCP | Retransmit unacknowledged data early | A middle segment is lost, trailing data reaches receiver |
| Tail Loss Probe | TLP timer expires while data remains unacknowledged | Send probe via retransmission or new data to elicit ACK | Final segment or tail of a burst is lost |
| RACK | Timing evidence from a newer acknowledged packet exceeding reordering window | Mark older packet as lost for recovery | Time-based loss detection, commonly paired with SACK/TLP |
| RTO | Retransmission timer expires while data remains unacknowledged | Retransmit unacknowledged data and adjust congestion state per algorithm | Fallback mechanism when no early feedback arrives |

Fast Retransmit relies on repeated ACKs. TLP proactively creates another chance to receive an ACK. RACK uses send timestamps and recent feedback to detect data loss. RTO is the fallback mechanism when early recovery signals are insufficient.

## 8. Observing Tail Loss and TLP in Packet Captures

When investigating recovery delays, start capturing before the burst begins and capture both data and ACK directions. A capture started only after RTO has occurred can miss the initial cause.

In Wireshark, the following display filters can help locate relevant signs:

| Display Filter | Purpose |
|---|---|
| `tcp.analysis.retransmission` | Finds segments Wireshark identifies as retransmissions |
| `tcp.analysis.fast_retransmission` | Finds retransmissions identified as fast retransmissions |
| `tcp.analysis.duplicate_ack` | Finds repeated ACKs before or during recovery |
| `tcp.stream eq 0` | Restricts view to a specific TCP stream |

Not every Wireshark version analyzes retransmission events identically. You can consult the display filter list in your running version or search `tcp.analysis` directly in filter autocomplete. TLP has no dedicated flag in the TCP header, so you cannot filter on a `TLP` flag to definitively identify a probe. You must infer it from send timing, sequence numbers, ACK/SACK responses, and retransmission behavior; a retransmission after a long wait may relate to RTO, though timestamps and socket metrics should be cross-checked to confirm.

### Analysis Workflow

1. Identify the data burst and the last unacknowledged segment.
2. Record the sequence number, payload length, and the last ACK number received by the sender.
3. Check whether newer segments arrived at the receiver to generate Duplicate ACKs/SACKs. If not, this may be tail loss.
4. Observe the elapsed time from the final packet to the probe or next retransmission.
5. Determine whether the probe is a retransmission of the final segment or new data using sequence numbers and payloads.
6. Check the ACK response: advancing ACK, repeated ACK, or ACK with SACK blocks.
7. Observe whether the sender retransmits the missing range via RACK or eventually waits for RTO.

On Linux, you can capture a TCP stream using `tcpdump`:

```bash
sudo tcpdump -nn -i any -s 0 -w tail-loss.pcap 'host 198.51.100.20 and tcp port 443'
```

Replace the example endpoint with your actual authorized address and port. While testing on Linux, `ss -ti` can display internal TCP metrics such as RTT, RTO, retransmissions, and congestion window depending on the kernel. Some kernels provide statistical counters related to loss probes/RACK via `nstat`; counter names and availability vary by version.

Example for viewing some counters if supported by the kernel:

```bash
nstat -az | grep -E 'TcpExtTCPLossProbes|TcpExtTCPTimeouts|TcpExtTCPFastRetrans'
```

Host-wide counters only indicate machine-level trends and do not identify a probe on a specific connection. Correlate them with packet captures, socket metrics, and application logs.

## 9. Example of Reading a Tail Loss in Practice

Suppose a server sends a response consisting of four segments. The receiver ACKs the first three segments, but never sees the last segment. The server then stops sending because it has finished writing the response.

| Relative Time | Event | Interpretation |
|---|---|---|
| T0 | Segments 1, 2, and 3 are sent and received | Receiver ACK advances along the byte stream |
| T1 | Segment 4 is lost | ACK remains at the starting byte of segment 4 |
| T2 | No trailing segment reaches the receiver | No Duplicate ACK sequence from trailing data |
| T3 | TLP timer expires | Sender transmits a probe |
| T4 | Probe reaches receiver | Receiver responds with advancing ACK or ACK/SACK showing the remaining gap |
| T5 | Sender receives feedback | TCP acknowledges data or recovers the missing range per the active mechanism |

If the probe is a retransmission of segment 4 and arrives, the ACK can advance past the entire response. If the probe is new data after segment 4, the receiver can send a repeated ACK at segment 4's starting byte along with SACK for the probe range. RACK can use that evidence to determine segment 4 was lost after checking for reordering.

If the probe does not arrive or the response does not return to the sender, the sender still needs RTO. In that case, the capture may show a longer pause between the final data transmission and the next retransmission.

## 10. Misconceptions to Avoid

**"TLP is a separate TCP flag."** Incorrect. TLP is a strategy for sending probe packets at the TCP layer; the probe packet is still a normal TCP segment carrying data.

**"TLP always retransmits the final segment."** Incorrect. Depending on state, the probe may retransmit the last unacknowledged data or send new data if the application has data ready.

**"TLP replaces RTO."** Incorrect. TLP aims to elicit an ACK earlier; RTO remains the fallback mechanism if the probe yields no useful feedback.

**"TLP itself pinpoints exactly which packet was lost."** Incorrect. The probe elicits feedback. RACK, SACK, and TCP recovery mechanisms use that information to evaluate missing ranges and decide retransmissions.

**"Seeing no Duplicate ACKs means no packet was lost."** Incorrect. Losing the last segment of a burst leaves no trailing data to generate Duplicate ACKs. That is precisely the case TLP targets.

**"TLP, keepalive, and zero-window probes are the same kind of probe."** Incorrect. TLP handles data awaiting ACK; keepalive checks idle connections; zero-window probing handles a zero receive window.

## 11. How to Conclude When Diagnosing

When observing a long pause after the last segment of a burst, first verify whether the sender still has unacknowledged data. If so, check whether the receiver received any segments after the gap to generate Duplicate ACKs/SACKs. If no trailing packets exist, tail loss is a possibility to examine.

Next, locate the probe sent before RTO, determine whether it carried new data or a retransmission, and inspect the returning ACK/SACK. If the response provides evidence of a gap, check whether RACK or the recovery mechanism retransmits the missing range. If no useful response arrives, check the RTO timestamp and fallback retransmission. Compare dual-end captures to distinguish a lost probe, a lost ACK, and a merely delayed packet.

Tail Loss Probe improves recovery when the final packet of a transmission flight is lost and no trailing data exists to trigger Duplicate ACKs. It proactively elicits feedback before having to wait for RTO, while RACK/SACK help interpret that feedback and identify which data ranges need recovery. Properly distinguishing each mechanism's role helps explain unusual pauses in TCP without confusing tail loss with mid-burst loss, reordering, or an idle connection.
