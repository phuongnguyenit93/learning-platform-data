# Recovering Multiple Lost Segments with SACK

In a TCP connection, multiple segments can be in transit simultaneously. If a single segment is lost, cumulative ACKs and duplicate ACKs usually provide enough signal for the sender to retransmit. However, if multiple segments within the same transmission window are lost, cumulative ACKs alone cannot describe which trailing data segments arrived successfully. The sender may have to retransmit multiple times or wait for timeouts without knowing which parts are still missing.

**Selective Acknowledgment (SACK)** supplements this information. The receiver still sends cumulative ACKs for the next missing byte, while placing byte ranges received out of order into TCP options. The sender uses these SACK ranges to track arrived data and focus on retransmitting the missing gaps. This mechanism is especially useful when multiple segments are lost within the same window.

Within the NETWORK_PROTOCOL_TCP_UDP module, SACK ties together sequence numbers, cumulative ACKs, duplicate ACKs, retransmissions, and congestion control. After this lesson, you will be able to explain how SACK is negotiated, read SACK blocks, track the sender-side scoreboard, trace multi-hole recovery, and analyze traces using Wireshark.

## 1. Why Do Cumulative ACKs Struggle When Multiple Segments Are Lost?

TCP numbers every byte in the stream. A cumulative ACK indicates the next byte the receiver is expecting. If the receiver has contiguously received bytes up to 1500, the ACK is 1501. If bytes 1501–2000 are lost while later bytes arrive, the ACK remains 1501.

Suppose the sender transmits five segments, each carrying 500 bytes:

| Segment | Sequence Number | Data Bytes | Outcome at Receiver |
|---|---:|---|---|
| A | 1001 | 1001–1500 | Arrived |
| B | 1501 | 1501–2000 | Lost |
| C | 2001 | 2001–2500 | Arrived out of order |
| D | 2501 | 2501–3000 | Lost |
| E | 3001 | 3001–3500 | Arrived out of order |

Because B was lost, the receiver cannot contiguously acknowledge past byte 1500. The cumulative ACK stays at 1501 even though C and E arrived. Looking only at the ACK number, the sender knows there is a gap starting at 1501, but does not know for certain which trailing segments were received.

With cumulative ACKs and no SACK, the sender may have to rely on duplicate ACKs, timeouts, and recovery heuristics to infer state. When multiple segments are lost, inference becomes harder: one retransmission may fill only one hole, and the ACK still fails to advance because another hole remains.

## 2. What Information Does SACK Add?

SACK preserves the meaning of the acknowledgment number. It does not replace cumulative ACKs; it adds blocks describing byte ranges successfully received beyond the contiguously acknowledged range.

For example, the receiver is expecting byte 1501, yet has received bytes 2001–2500 and 3001–3500:

~~~text
Cumulative ACK = 1501

SACK block 1 = [3001, 3501)
SACK block 2 = [2001, 2501)
~~~

Ranges are written in half-open form [start, end): inclusive of the start byte, exclusive of the end byte. Thus [2001, 2501) describes bytes 2001 through 2500.

Meaning:

- The receiver is still missing bytes from 1501 onward; the cumulative ACK remains 1501.
- Block [2001, 2501) indicates bytes 2001–2500 arrived.
- Block [3001, 3501) indicates bytes 3001–3500 arrived.
- Unreported intervals between the cumulative ACK and SACK blocks are candidates for recovery.

SACK lets the sender avoid blindly retransmitting segments the receiver already has. The sender can prioritize filling the gaps and retain SACKed data in memory until it becomes cumulatively acknowledged.

## 3. Both Endpoints Negotiate SACK Capability

SACK is a TCP option, so both endpoints must negotiate support during the handshake:

- One endpoint can send the SACK-Permitted option in its SYN to indicate it can receive and process SACK.
- The other endpoint must also permit SACK in its SYN.
- Once both permit it, the data receiver can include SACK options in ACKs to report received blocks.

SACK-Permitted appears only in SYN segments; SACK blocks appear in ACK segments after the capability has been negotiated. If one endpoint does not support or permit SACK, the connection can still operate using cumulative ACKs and other TCP recovery mechanisms.

TCP options have limited header space. A SACK option can carry multiple blocks, though the maximum number of blocks in one segment depends on remaining TCP header length and other options present. Therefore, a single ACK does not necessarily describe every out-of-order range received; subsequent ACKs can update which blocks are reported.

## 4. The Sender Scoreboard Tracks Received Data

Upon receiving SACK blocks, the sender records the byte ranges reported by the receiver. This collection of state is commonly called the **SACK scoreboard**. The scoreboard helps the sender distinguish:

- Data that has been cumulatively acknowledged.
- Data reported as received via SACK, but sitting behind a gap.
- Data sent with no acknowledgment yet.
- Data ranges likely lost and needing retransmission.

Using the byte stream example above:

~~~text
Byte range: 1001      1501      2001      2501      3001      3501
            |----------|----------|----------|----------|----------|
Data:       [   A    ] [   B    ] [   C    ] [   D    ] [   E    ]
Receiver:      got       LOST       got        LOST       got

Cumulative ACK = 1501
SACK blocks     = [2001,2501), [3001,3501)
~~~

At the sender side, the scoreboard can represent:

| Byte Range | Status per Current Information |
|---|---|
| 1001–1500 | Cumulatively ACKed |
| 1501–2000 | Unacknowledged; first gap |
| 2001–2500 | Reported received via SACK |
| 2501–3000 | Unacknowledged; next gap |
| 3001–3500 | Reported received via SACK |

From this information, the sender can schedule retransmissions for B and D. With cumulative ACKs alone, the sender would not get a clear picture of C and E.

The scoreboard is internal TCP state at the sender, not a single field in the TCP header. Implementation details and rules for marking a segment as lost depend on the recovery algorithm in use.

## 5. Recovering When Multiple Gaps Exist

Consider a simple trace where B and D are lost, while C and E arrive:

~~~text
Sender                                          Receiver
  |                                                |
  | Seq=1001 Len=500 (A)                            |
  |----------------------------------------------->|
  | Ack=1501                                       |
  |<-----------------------------------------------|
  |                                                |
  | Seq=1501 Len=500 (B)                            |
  |---------------------- X                         |
  |                                                |
  | Seq=2001 Len=500 (C)                            |
  |----------------------------------------------->|
  | Ack=1501, SACK=[2001,2501)                      |
  |<-----------------------------------------------|
  |                                                |
  | Seq=2501 Len=500 (D)                            |
  |---------------------- X                         |
  |                                                |
  | Seq=3001 Len=500 (E)                            |
  |----------------------------------------------->|
  | Ack=1501, SACK=[3001,3501), [2001,2501)         |
  |<-----------------------------------------------|
~~~

The sender knows C and E have arrived. It does not need to retransmit the bytes belonging to C and E just because the cumulative ACK remains 1501. SACK-based loss recovery algorithms use the scoreboard alongside loss-detection rules to identify which ranges need retransmission.

A high-level sequence:

1. The receiver sends cumulative ACKs and SACK blocks when out-of-order data arrives.
2. The sender updates its scoreboard with the received blocks.
3. The sender identifies unacknowledged ranges likely to be lost.
4. The sender retransmits the missing bytes while continuing to obey receive window and congestion control limits.
5. Once the first gap is filled, the cumulative ACK can advance past data previously reported via SACK.
6. If another gap remains, the cumulative ACK stalls there until that gap is filled as well.

SACK makes multi-loss recovery more efficient, though it does not mean the sender instantly knows every lost packet upon receiving one ACK. Distinguishing packet loss from delayed or out-of-order arrival still requires algorithmic rules and observation time.

## 6. How Does the ACK Advance After Retransmission?

Continuing the example where B and D are lost: when the sender retransmits B and the receiver receives bytes 1501–2000, the first gap is filled. Because C is already present, the cumulative ACK can jump from 1501 to 2501. However, D is still missing:

~~~text
Before retransmitting B:
ACK = 1501
SACK = [2001,2501), [3001,3501)

After B arrives:
ACK = 2501
SACK = [3001,3501)

After D is retransmitted and arrives:
ACK = 3501
~~~

The new ACK acknowledges a larger contiguous byte range. The SACK block for E is no longer needed once the cumulative ACK advances past E. SACK blocks are updated according to the data state currently held by the receiver.

Note that ACKs may advance differently if a segment arrives late, another data range is lost, or the receiver no longer holds previously SACKed data. The example above is a model to understand the scoreboard, not a guarantee that every TCP implementation will emit the exact number of ACKs or retransmissions shown.

## 7. SACK-Based Loss Recovery and Fast Retransmit

Classic fast retransmit uses a fixed number of duplicate ACKs (typically three) as a signal to retransmit a suspected lost segment. SACK-based loss recovery adds detailed information about received ranges, helping the sender handle multiple lost segments within one window.

A recovery algorithm can utilize:

- Cumulative ACKs to know the contiguously acknowledged boundary.
- A SACK scoreboard to track blocks that arrived out of order.
- Duplicate ACKs and changes in SACK blocks to detect progress.
- Retransmission timers to handle cases lacking sufficient ACKs or loss signals.
- An estimate of data still in flight on the network (e.g., a pipe variable) to decide whether more data can be sent or retransmitted without exceeding limits.

RFC 6675 describes a SACK-based loss recovery algorithm for TCP. Operating systems may implement this algorithm or other variants; you should not assume every system uses an identical duplicate ACK threshold or retransmission order.

When packet loss is detected, TCP must also adjust congestion control. Retransmission is not a license to send unlimited extra data: packet loss is commonly a congestion signal, so the sender must follow the rate/window reduction rules of the active algorithm.

## 8. Retransmission Timeout Remains Necessary

SACK does not eliminate retransmission timeouts (RTO). There are scenarios where the sender does not receive enough duplicate ACKs or SACKs to detect loss before the timer expires:

- So many segments are lost that no trailing segments remain to generate repeated ACKs.
- Return ACKs are also lost.
- The transmission window is small, with only a few segments in flight.
- The network link is disrupted for an extended period.
- Intermediate devices drop or delay control packets.

When RTO expires, TCP retransmits unacknowledged data per retransmission timeout rules and typically reduces its sending rate in response to potential congestion. Afterward, new ACKs/SACKs help the sender continue updating state.

SACK supports fast, selective recovery; RTO remains a critical fallback when feedback information is insufficient.

## 9. SACK Reneging: Why Must the Sender Still Keep the Data?

A subtle detail is that SACK blocks are not equivalent to a final cumulative ACK. A receiver may temporarily report having received an out-of-order block, yet under certain low-memory conditions it can discard buffered out-of-order data before the gap is filled. This behavior is called **SACK reneging**.

Because of possible reneging, the sender must not delete its copy of data just because a SACK block reported receipt. Data is only considered firmly acknowledged once the cumulative ACK advances past it. If the receiver later no longer has a previously reported block, the sender must still be able to retransmit the corresponding data.

This explains why the scoreboard must distinguish SACKed data from cumulatively acknowledged data. These two states carry different meanings:

| State | Meaning for the Sender |
|---|---|
| Cumulative ACK has passed the bytes | Bytes are contiguously acknowledged; corresponding retransmission copy can be freed |
| Only a SACK block covers the bytes | Receiver reported having those bytes, but sender must retain retransmission capability until cumulative ACK passes them |

## 10. Duplicate SACK (D-SACK)

**D-SACK (Duplicate SACK)** is a SACK extension enabling the receiver to report that it received duplicate data. For instance, the sender retransmits a segment thinking the original was lost, when in fact the original merely arrived late. The receiver may receive both the original and the retransmission; D-SACK helps report the byte range received in duplicate.

D-SACK can assist in diagnosing:

- Whether a retransmission occurred due to genuine data loss or ACK loss.
- Out-of-order or delayed segments.
- RTOs that are too short relative to actual latency.
- Network packet duplication or path changes.

D-SACK does not replace regular SACK. It adds duplicate-data reporting so the sender can re-evaluate the reason for a retransmission. D-SACK support depends on the TCP capabilities and implementations of both endpoints.

## 11. Distinguishing Data Segment Loss from ACK Loss

A retransmission does not automatically prove the initial data segment was lost. There are at least two cases:

**Case A — data segment lost:** the receiver lacks that byte range, while later segments may arrive. The cumulative ACK stalls at the gap and SACK reports trailing blocks.

**Case B — ACK lost:** the receiver received the data and sent an ACK, but the ACK failed to reach the sender. The sender may retransmit the data because it saw no acknowledgment. The receiver may receive duplicate bytes again and use ACK/D-SACK to report the condition.

| Observation | Data Segment Lost | ACK Lost |
|---|---|---|
| Does receiver have original bytes? | No, if segment was genuinely lost | Yes |
| Cumulative ACK at receiver | Stalls before the gap | May have already advanced past the data |
| Sender retransmits | May retransmit the missing range | May retransmit due to missing ACK |
| D-SACK | Does not necessarily appear | May appear when retransmission arrives duplicating the already-received original |
| What to inspect | Outbound segments and returning SACK/ACK | Reverse-direction ACKs and retransmitted data |

To distinguish them, observe both directions of the flow and ideally capture packets at both ends. A capture at the sender shows which segments/ACKs left the host; a capture at the receiver shows which packets actually arrived. Looking at only one side is often insufficient to pinpoint where packet loss occurred.

## 12. Analyzing SACK in Wireshark

In Wireshark, select a TCP stream and expand the Transmission Control Protocol section. Check:

- Acknowledgment Number: the next expected byte.
- TCP Options: whether SACK-Permitted is present in SYN segments.
- SACK blocks: byte ranges reported as received out of order.
- Duplicate ACK, retransmission, and out-of-order annotations.
- Window size and timestamps when ACKs are emitted.

Useful display filters:

~~~text
# View only one TCP stream; replace N with the stream number
tcp.stream eq N

# Segments carrying data
tcp.len > 0

# Repeated ACKs identified by Wireshark
tcp.analysis.duplicate_ack

# Retransmissions identified by Wireshark
tcp.analysis.retransmission

# Segments arriving out of order
tcp.analysis.out_of_order

# TCP segments containing SACK option
tcp.options.sack

# SYN containing SACK-Permitted option
tcp.options.sack_perm
~~~

Filter field names may vary across Wireshark versions. If a filter is not recognized, expand TCP Options in packet details or use Wireshark's autocomplete to find the matching field.

Analysis workflow:

1. Filter a stream and identify data direction.
2. Record sequence numbers, TCP segment lengths, and byte ranges of each segment.
3. Locate the first ACK that fails to advance and subsequent duplicate ACKs.
4. Expand TCP options on ACKs to record SACK blocks.
5. Compare blocks across consecutive ACKs to see which additional ranges the receiver received.
6. Locate retransmissions and identify which gaps they fill.
7. Check whether the cumulative ACK advances past the SACKed blocks.
8. If D-SACK is present, inspect whether a retransmission arrived duplicating previously received data.

Wireshark flags retransmissions or out-of-order packets using heuristics. When analyzing a real connection, inspect sequence ranges and neighboring packets rather than relying solely on tool-inferred labels.

## 13. Example of Diagnosing Multiple Lost Segments

A TCP file transfer is unusually slow. In the trace, the sender transmits segments continuously, while the receiver returns stagnant ACKs accompanied by multiple SACK blocks.

Suppose the trace shows:

~~~text
Receiver -> Sender:
Ack = 5001
SACK = [6001,7001)

Receiver -> Sender:
Ack = 5001
SACK = [8001,9001), [6001,7001)

Receiver -> Sender:
Ack = 5001
SACK = [10001,11001), [8001,9001), [6001,7001)
~~~

Possible interpretation:

- Byte 5001 is the next missing byte.
- Blocks 6001–7000, 8001–9000, and 10001–11000 have been received.
- Intervals between these blocks have not been reported as received; they are candidates for investigation.
- The sender can use its scoreboard to retransmit the missing ranges instead of resending all data after byte 5001.

Next steps:

1. Check whether segments whose sequence ranges cover the missing gaps actually left the sender.
2. Verify whether retransmissions reach the receiver.
3. Check whether subsequent ACKs/SACKs change.
4. Compare dual-end packet captures to determine whether loss occurs in the data direction or ACK direction.
5. Inspect retransmission timeouts, congestion window, and signs of congestion.

If SACK blocks keep appearing while cumulative ACK does not advance, a hole may still remain unfilled. If the ACK advances after retransmission, recovery is making progress. If retransmissions continue without fresh ACKs/SACKs, inspect the path, peer, and potential packet/ACK filtering.

## 14. Common Misconceptions

- **SACK does not replace cumulative ACK.** Cumulative ACK still defines the first next missing byte.
- **SACK blocks describe received data, not lost data.** The sender infers gaps from unacknowledged regions.
- **SACKed is not the same as cumulatively acknowledged.** The sender must retain SACKed data until cumulative ACK passes it.
- **SACK does not eliminate RTO.** Without sufficient return feedback, TCP still needs retransmission timeouts.
- **Multiple duplicate ACKs do not by themselves identify every lost segment.** Scoreboards, SACK blocks, and loss recovery algorithms are needed together.
- **A retransmission does not prove the initial data segment was lost.** ACKs may have been lost or delayed.
- **SACK does not cause applications to receive out-of-order data.** TCP still delivers a contiguous byte stream in strict order.
- **Congestion control still applies during SACK recovery.** Retransmissions must respect window limits and react to congestion.

## Self-Check

1. Cumulative ACK is 4001, and SACK block is [5001, 6001). Which byte is the receiver expecting, and which bytes have been reported as received?
2. Two segments are lost within the same window. Why does SACK help the sender recover more efficiently than cumulative ACKs alone?
3. A SACK block reported receipt of a byte range. Can the sender immediately delete its copy of that data from the retransmission buffer? Why or why not?
4. The sender retransmits a segment, then receives a D-SACK for that exact byte range. What might this suggest?
5. Does SACK eliminate the need for retransmission timeouts? Explain.

**Answer Hints:** (1) The next expected byte is 4001; bytes 5001–6000 were received, while the 4001–5000 interval remains the first hole. (2) SACK indicates later ranges arrived, helping the scoreboard identify multiple missing intervals and avoid retransmitting already-received data. (3) No; data is firmly acknowledged only when the cumulative ACK passes it because the receiver may renege. (4) The original may have already arrived while the ACK was lost/delayed, causing the sender to retransmit and the receiver to receive duplicate data. (5) No; RTO is still required when insufficient ACKs/SACKs arrive to detect loss or when the path goes silent.
