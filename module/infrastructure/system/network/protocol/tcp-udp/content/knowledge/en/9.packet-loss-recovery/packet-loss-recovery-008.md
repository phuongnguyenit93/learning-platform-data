# Spurious Retransmission Due to Reordering or Variable Latency

TCP retransmits data when it believes a segment was lost. However, not every segment marked as a retransmission was actually lost. A segment may simply arrive later than trailing segments, or the return ACK may be delayed or lost. When the sender retransmits while the original is still in transit or has already been received by the receiver, that event is called a **spurious retransmission**.

Spurious retransmissions waste bandwidth and can cause TCP to reduce its sending rate as though the network were dropping packets. If this happens frequently, throughput drops and latency rises even though the path is not actually losing much data. To diagnose accurately, you must distinguish genuine packet loss from reordering, RTT variance, delayed ACKs, and capture-point limitations.

After this lesson, you will be able to:

- Explain why out-of-order segments can trigger retransmissions even when the original was not lost.
- Distinguish spurious fast retransmit, spurious retransmission timeout (RTO), and genuine packet loss.
- Describe the impact of variable RTT, ACK delay, and packet reordering on loss detection mechanisms.
- Recognize DSACK, TCP timestamps/Eifel, F-RTO, and RACK in detecting or reducing unnecessary retransmissions.
- Read captures to verify whether the original and retransmitted segments share the same sequence range.
- Investigate using Wireshark, `tcpdump`, and OS-level TCP metrics without drawing conclusions solely from a single analysis label.

## 1. Retransmission Does Not Mean Confirmed Packet Loss

TCP cannot directly see where packets are on the network. The sender infers packet loss from signals such as duplicate ACKs, SACK, retransmission timer expiration, or time-based loss detection signals. These signals can also appear when data is merely delayed or reordered.

A **genuine retransmission** occurs when the original data fails to reach the receiver (or cannot be used) and the sender must resend it to fill a gap in the byte stream.

A **spurious retransmission** occurs when the sender retransmits even though the original data actually arrived at the receiver or is still on its way. The sender makes a reasonable decision based on incomplete information, yet in hindsight that decision was unnecessary.

For example, the sender transmits a segment carrying bytes 1000–1999. That segment traverses a network queue slower than expected. Subsequent segments reach the receiver first, causing the receiver to emit multiple repeated ACKs for byte 1000. The sender interprets those ACKs as packet loss and retransmits bytes 1000–1999. Moments later, the original arrives too. The receiver discards the duplicate bytes, yet extra bandwidth was consumed for the retransmission.

## 2. Packet Reordering Can Look Like Packet Loss

Packet reordering occurs when packets transmitted in one order arrive at the receiver in a different order. Causes can include:

- Packets traversing different paths or queues.
- Load balancing distributing flows or packets across paths with different latencies.
- Wireless retransmissions or link quality changes delaying one packet relative to the next.
- Tunnels, multipath, or intermediate devices processing individual packets with varying latencies.
- CPU scheduling, interrupt moderation, or packet batching altering observation timing at endpoints.

### 2.1. Example: First Segment Arrives Late

Suppose the sender transmits three consecutive segments:

| Segment | Sequence Range | Send Order |
|---|---|---:|
| A | 1000–1999 | 1 |
| B | 2000–2999 | 2 |
| C | 3000–3999 | 3 |

Due to differing path latencies, the receiver receives B and C before A:

```text
Sender sends:       A --------> B --------> C -------->
Receiver receives:              B --------> C --------> A

Cumulative ACK:                1000       1000       4000
                              (dup)      (dup)     (advances)
```

The receiver has received B and C, but is still missing bytes starting at 1000, so the cumulative ACK remains 1000. Those repeated ACKs can trigger the sender to fast retransmit A. If A arrives shortly thereafter, the retransmission was unnecessary.

TCP cannot immediately know that A was merely slow. It must decide based on ACK counts, SACK, timing, and its loss-detection algorithm. The more sensitive the detection threshold is to loss, the higher the risk of false reactions when the network frequently reorders packets.

### 2.2. Why Are Duplicate ACKs Not Absolute Proof?

Duplicate ACKs indicate the receiver is still waiting for the same initial byte while later data arrives. That matches segment loss, yet it equally matches reordering. Three duplicate ACKs is the classic threshold to trigger fast retransmit in TCP Reno; modern implementations may tune thresholds or use SACK and other algorithms.

If a path frequently reorders packets, the sender may retransmit before the original arrives. A SACK-capable receiver can report blocks received out of order, giving the sender a clearer view of arrived ranges, though SACK alone does not eliminate all false loss detections.

## 3. Variable Latency and Retransmission Timeout

TCP uses retransmission timeout (RTO) to handle cases where no ACK arrives within the expected timeframe. RTO must be long enough to cover actual path latency, yet short enough to recover when packets are genuinely lost.

RTT (Round-Trip Time) is the round-trip duration of data and ACK. RTT can fluctuate with network load, queueing, wireless retries, routing changes, and endpoint processing time. If RTT spikes suddenly or varies widely, the timer can expire while the original segment or ACK is still in transit.

### 3.1. SRTT and RTTVAR

TCP estimates Smoothed RTT (`SRTT`) and RTT variance (`RTTVAR`). The basic RTO formula per the standard algorithm has the form:

\[
RTO = SRTT + \max(G, 4 \times RTTVAR)
\]

Where `G` is the clock/timer granularity. TCP enforces minimum and maximum RTO bounds per specification and implementation. When a timeout occurs, RTO is typically backed off exponentially for subsequent attempts.

Meaning of the formula:

- `SRTT` estimates typical round-trip latency.
- `RTTVAR` reflects variability, giving RTO extra margin when the path is unstable.
- If RTT fluctuates sharply before estimates adapt, RTO may be shorter than the actual latency of a single transmission.

Do not rely on a single RTT value to conclude whether a timeout was justified. Inspect the RTT series, retransmissions, ACKs, and load at both endpoints.

### 3.2. Example: ACK Arrives After RTO

Suppose the sender transmits segment A. The receiver receives A and sends an ACK, but the ACK sits in a queue on the return path. The sender's RTO expires before the ACK arrives, so the sender retransmits A. Afterward, the ACK for the original arrives.

```mermaid
sequenceDiagram
    participant S as Sender
    participant R as Receiver
    S->>R: Segment A (SEQ 1000)
    R->>S: ACK 2000 (delayed on return path)
    Note over S: RTO expires before ACK arrives
    S->>R: Retransmit A (SEQ 1000)
    Note over R: A already received; retransmit is duplicate data
    R->>S: ACK 2000
```

This is a spurious RTO. It differs from genuine segment loss: under genuine loss, the receiver lacks the data and the retransmission actually fills the gap.

## 4. Consequences of Spurious Retransmissions

Spurious retransmissions can have consequences beyond extra bandwidth consumption:

1. **Wasted bandwidth:** the sender resends bytes the receiver already has or is about to receive.
2. **Higher endpoint overhead:** both sides must process additional segments, ACKs, and bookkeeping.
3. **Congestion window reduction:** congestion control may interpret retransmissions as packet loss and shrink `cwnd`, even though the true cause was reordering or delayed ACKs.
4. **Reduced throughput:** a smaller send window reduces the amount of data kept in flight.
5. **Increased latency:** recovery and retransmission processing can stall the byte stream, particularly when application-critical data sits behind a gap.

Exact reactions depend on how TCP detects loss and the congestion control algorithm. Fast retransmit/fast recovery, RTO, and modern mechanisms do not necessarily reduce the window identically. However, repeated spurious retransmissions can make the sender react overly conservatively relative to actual packet loss.

## 5. Distinguishing Event Types

| Event | What Triggers It? | Did the Original Arrive? | How to Identify |
|---|---|---|---|
| Retransmission from genuine loss | Segment lost or failed to reach receiver | Not arrived or could not fill gap | Receiver capture lacks original; retransmission fills gap and ACK advances |
| Spurious fast retransmit | Duplicate ACKs/SACK suggest loss because later data arrived first | May still be in transit | Original arrives after retransmission or DSACK reports duplicate data |
| Spurious RTO | Timer expires before ACK | Often already reached receiver or ACK delayed | ACK for original data arrives after sender retransmits; timestamps/DSACK may confirm |
| Lost ACK | ACK fails to reach sender | Data likely reached receiver | Sender retransmits; receiver responds with current ACK and discards duplicate bytes |
| Reordering without retransmission | Segments arrive out of order without crossing loss-detection threshold | Yes | ACK/SACK shows out-of-order data, then the gap closes naturally |

A capture at the sender alone may not tell you whether the original reached the receiver. To distinguish more reliably, capture at both ends or use signals such as DSACK and TCP timestamps.

## 6. DSACK: Identifying Duplicate Data Received

Duplicate SACK (DSACK) is a SACK extension allowing the receiver to report that it received a duplicate range of data. DSACK can indicate:

- A retransmitted segment reached the receiver while the original had also arrived.
- Two copies of the same sequence number range were received.
- An unnecessary retransmission or duplicate delivery on the path likely occurred.

For example, the sender retransmits bytes 1000–1999. Because the receiver already has these bytes from the initial transmission, upon receiving the retransmission it can place a SACK block describing the duplicate range into a DSACK ACK. The sender receives the DSACK and gains evidence that the retransmission may have been spurious.

DSACK does not by itself explain the root cause. Duplicate data may stem from reordering, a lost ACK, an overly short timeout, or a path duplicating packets. Combine it with send timestamps, RTT, retransmissions, and dual-sided captures.

## 7. TCP Timestamps and Eifel Detection

The TCP Timestamp option can aid RTT measurement and support spurious retransmission detection. The Eifel Detection Algorithm uses timestamp information echoed in ACKs to determine whether an ACK acknowledges the original transmission or the retransmission.

Conceptual idea:

1. The sender transmits the original segment with timestamp T1.
2. Having received no ACK, it retransmits the same data with timestamp T2.
3. The receiver responds with an ACK echoing the timestamp of the segment received per timestamp rules.
4. If a subsequent ACK indicates the data was received from the original T1 transmission, the sender can detect that retransmission T2 was unnecessary.

Eifel can help detect spurious retransmissions and mitigate inappropriate congestion control reactions. Its use requires TCP timestamp support and depends on implementation. Timestamps are not synchronized wall clocks between the two hosts; values are compared relative to the connection.

## 8. F-RTO: Detecting Spurious Timeouts

Forward RTO-Recovery (F-RTO) is an algorithm that helps the sender detect certain spurious retransmission timeouts (RTOs). After an RTO occurs and the sender retransmits, F-RTO observes subsequent ACKs to see whether they acknowledge new data that had not yet needed retransmission.

If ACKs show that new data already reached the receiver, that suggests the earlier segment may not have been lost; the timeout may have been caused by a delayed ACK. The sender can avoid unnecessarily retransmitting further data and avoid reducing the congestion window as aggressively as standard timeout recovery.

F-RTO cannot identify every spurious timeout and does not eliminate retransmissions under genuine packet loss. It is a supplementary detection/recovery mechanism dependent on TCP stack support.

## 9. RACK and TLP Reduce Reliance on Duplicate ACKs

RACK (Recent ACKnowledgment) is a time-based packet-loss detection method. Instead of solely counting duplicate ACKs, the sender compares transmission times of segments against ACK arrival times for data sent later. If an older segment remains unacknowledged while newer data has been acknowledged past the reordering tolerance window, the sender can mark the older segment as lost.

RACK handles loss at the tail of a burst better, where there are not enough trailing segments to generate three duplicate ACKs. It uses a reordering window to avoid declaring loss prematurely when reordering occurs.

Tail Loss Probe (TLP) is commonly paired with RACK. If the sender has sent data without receiving ACKs at the end of a stream, TLP can send a probe to elicit an ACK and detect loss earlier than a long RTO. The probe may be a retransmission or new data depending on state and implementation.

RACK/TLP enables faster, more adaptive recovery across diverse loss patterns, yet it does not make the network lossless. Reordering exceeding the tolerance interval or RTT spikes can still cause a segment to be treated as lost before the original arrives.

## 10. Observing Spurious Retransmissions in Wireshark

Useful display filters:

```text
tcp.analysis.retransmission
tcp.analysis.fast_retransmission
tcp.analysis.spurious_retransmission
tcp.analysis.duplicate_ack
tcp.analysis.out_of_order
tcp.options.timestamp
tcp.options.sack
```

Some field names may vary across Wireshark versions. If a filter is not recognized, select a packet in the Packet List and expand TCP Analysis or TCP Options to view the corresponding fields.

When inspecting a retransmission:

1. Identify the TCP stream and transmission direction.
2. Record `SEQ`, payload length, timestamp, and flags of the initial transmission.
3. Locate the retransmitted segment covering the same sequence range.
4. Check whether the original appears in the receiver-side capture before the retransmission.
5. Inspect duplicate ACKs, SACK blocks, DSACK, and when the ACK advances.
6. Measure the elapsed time between the initial send, retransmission, and ACK.
7. Look for reordering or an RTT spike right before the event.

Wireshark may flag a segment as a spurious retransmission when the capture contains evidence that the original data already arrived. If the capture missed packets, started mid-session, or was affected by GRO/LRO/TSO, analysis labels may be incomplete. Never draw conclusions based solely on colors or labels in the Packet List.

## 11. Capturing with tcpdump and Viewing OS Metrics

On Linux, you can save a connection capture for analysis:

```bash
# Capture all TCP traffic for destination host and example port 443
sudo tcpdump -nn -i any 'host 198.51.100.20 and tcp port 443' -s 0 -w spurious-retransmit.pcap

# Quick view of sequence, ACK, timestamps, and TCP options
sudo tcpdump -nn -S -vvv 'host 198.51.100.20 and tcp port 443'
```

Several TCP statistics on Linux help identify retransmissions at the system level:

```bash
nstat -az | grep -E 'TcpRetransSegs|TcpExtTCPTimeouts|TcpExtTCPSackRecovery'
```

Counters are aggregated per namespace/kernel and may span multiple connections. They do not independently identify whether a specific retransmission was spurious. Compare counter deltas over the same time window alongside captures and application metrics.

On Windows, you can view summary TCP statistics:

```powershell
netstat -s -p tcp
```

To analyze sequences, ACKs, timestamps, SACK, and per-segment timing, use Wireshark or an equivalent packet capture tool. Aggregate OS metrics do not replace per-connection captures.

## 12. Example of Investigating a Spurious Retransmission

A file transfer service over a VPN suffers low throughput. Wireshark on the client shows many fast retransmissions. The operations team initially suspects severe packet loss.

Closer investigation reveals:

1. Server-side capture shows the original segments were transmitted.
2. Client-side capture shows some later segments arriving before lower-sequence-number segments.
3. The client sends duplicate ACKs and SACKs for blocks received out of order.
4. The server sends retransmissions before the original segments reach the client.
5. The original segments arrive afterward, and the receiver discards duplicate bytes; ACKs/DSACK confirm the data ranges were received.

The findings show that at least part of the retransmissions resulted from reordering rather than genuine packet loss. The next step is inspecting multipath, load balancing, tunnels, wireless retries, or device queues. You should also check whether congestion control shrank the window after those events.

Do not simply raise the duplicate ACK threshold or lengthen RTO to mask symptoms. Such tuning can slow down detection of genuine packet loss. Identify the source of reordering and evaluate the current TCP algorithm before changing parameters.

## 13. Investigation Workflow

When retransmissions spike and it is unclear whether genuine packet loss is occurring:

1. **Confirm scope:** select the correct TCP stream, transmission direction, and time window.
2. **Locate original and retransmission:** compare sequence ranges and payloads.
3. **Check arrival order:** look for trailing segments arriving early, duplicate ACKs, and SACKs.
4. **Check timing:** compare RTT/SRTT, ACK timestamps, RTO, and inter-send intervals.
5. **Look for duplicate evidence:** inspect DSACK or Eifel/timestamp signals if supported by the stack.
6. **Compare both ends:** determine whether the original reached the receiver before retransmission or if the sender capture simply missed packets.
7. **Assess impact:** inspect `cwnd`, throughput, RTO backoff, and application latency.
8. **Identify network cause:** examine reordering, multipath, wireless retries, queueing, tunnels, and load balancers.
9. **Verify after changes:** measure genuine/spurious retransmissions, RTT, throughput, and application errors under identical load conditions.

| Symptom | Hypothesis | Evidence to Look For |
|---|---|---|
| Duplicate ACKs rise, original appears after retransmission | Reordering triggered spurious fast retransmit | Receiver capture, SACK/DSACK, and chronological ordering |
| Retransmission occurs immediately after an RTT spike | RTO too short for actual latency at that moment | RTT trace, late-arriving ACK, timestamps, or DSACK |
| DSACK reports duplicate data range | Receiver received multiple copies of the same sequence range | DSACK ACK and dual-sided captures |
| Only sender capture sees retransmission; receiver lacks prior original | Likely genuine packet loss | Receiver capture and post-retransmission ACK/SACK |
| Retransmissions spike when using multipath or VPN | Reordering or queue variance along path | Compare individual paths, tunnels, and capture points |

## 14. Measures to Reduce Spurious Retransmissions

Mitigations should address the root cause:

- **Reduce network reordering:** review per-packet load balancing, multipath, tunnels, and queues with differing latencies. When possible, preserve per-flow packet ordering.
- **Ensure accurate RTT measurement:** investigate queueing delays, wireless retries, and load bursts causing sudden RTT spikes.
- **Use a modern TCP stack:** algorithms like RACK/TLP, DSACK, and spurious recovery detection improve distinguishing packet loss from reordering.
- **Do not tune RTO arbitrarily:** an overly short RTO causes spurious retransmissions; an overly long RTO slows recovery from genuine loss.
- **Evaluate congestion control:** inspect how `cwnd` reacts after retransmissions and choose an algorithm suited to the environment per operational policy.
- **Improve observability:** capture at both ends, synchronize clocks adequately, and correlate with OS TCP counters.

There is no single optimal reordering threshold or RTO for every network. Tuning must be based on RTT distributions, reordering levels, link type, and latency/throughput goals.

## 15. Common Misconceptions

- **"Wireshark flagging a retransmission means the earlier packet was lost."** The original may simply be delayed, or the ACK was delayed/lost.
- **"Three duplicate ACKs always prove packet loss."** Reordering can also produce duplicate ACKs and trigger fast retransmit.
- **"RTO expiration means the receiver has not received the data."** The receiver may have received the segment while the ACK did not return in time.
- **"DSACK fixes retransmission errors."** DSACK provides evidence of duplicate data; it does not fix the underlying cause of reordering or ACK delay.
- **"Increasing RTO is always better."** An overly long RTO slows genuine loss recovery and prolongs wait times.
- **"Disabling retransmissions avoids duplicate sending."** Retransmission is essential for TCP to provide a reliable byte stream; disabling it breaks reliability.
- **"Host retransmission counters show the exact number of lost packets."** Counters typically aggregate multiple event types and do not cleanly separate spurious retransmissions from genuine loss.

## 16. Summary

Spurious retransmissions occur when TCP resends data even though the original has already arrived or is merely delayed. Packet reordering can generate duplicate ACKs and trigger fast retransmit; variable RTT or delayed ACKs can cause RTO to expire prematurely. These extra transmissions waste bandwidth and can cause congestion control to slow down unnecessarily.

DSACK, TCP timestamps/Eifel, and F-RTO help identify certain spurious retransmissions; RACK/TLP improve loss detection using timing and probes. When investigating, compare sequence ranges, send/receive timestamps, ACKs/SACKs, and captures from both ends. Only after distinguishing reordering, ACK delay, and genuine packet loss should you adjust TCP configurations or algorithms.
