# Karn's Algorithm and RTT Sampling After Retransmission

TCP uses round-trip time (RTT) to estimate when unacknowledged data needs to be retransmitted. However, once a segment has been retransmitted, an ACK arriving afterward could acknowledge either the first transmission or the retransmission. If the sender does not know which transmission the ACK corresponds to, the RTT measurement becomes ambiguous and can skew the retransmission timer (RTO).

**Karn's algorithm** solves this problem by not taking RTT samples from data that has been retransmitted. When RTO expires, TCP increases the wait time via exponential backoff. Once a valid RTT sample is obtained from a segment that was not retransmitted, the sender updates the RTT estimator and recalculates RTO.

This lesson belongs to the **NETWORK_PROTOCOL_TCP_UDP** module and focuses on TCP ACKs, retransmission, RTT, and timers. The content helps explain why an ACK after retransmission cannot always be used to measure RTT, how Karn avoids invalid samples, and how to read these signs in a packet capture.

## Objectives

After this lesson, you can:

- Distinguish RTT, RTO, and the time when a segment is acknowledged.
- Explain why an ACK after retransmission can produce an ambiguous RTT sample.
- Apply Karn's rule: discard RTT samples associated with retransmitted data.
- Describe exponential backoff when consecutive RTOs expire.
- Explain the relationship between Karn's algorithm and the SRTT/RTTVAR estimator.
- Recognize how TCP Timestamps can help distinguish transmissions.
- Read retransmissions, ACKs, and timestamps in Wireshark or tcpdump.
- Avoid drawing wrong conclusions about RTT from a single ACK appearing after a retransmitted packet.

## 1. How do RTT and RTO differ?

**RTT (Round-Trip Time)** is the time from when the sender transmits a segment until it receives an ACK acknowledging the corresponding data. RTT measures the response of the entire path and processing at both ends; it is not just signal propagation time on the wire.

**RTO (Retransmission Timeout)** is the duration TCP waits for an ACK before treating unacknowledged data as potentially lost and triggering retransmission. RTO is computed from the RTT estimate and RTT variation, plus boundary and backoff rules.

| Concept | Meaning | Role |
|---|---|---|
| RTT sample | A single observed round-trip time measurement | Input to the RTT estimator |
| SRTT | Smoothed RTT | Current RTT estimate |
| RTTVAR | Estimated RTT variation | Shows how much samples fluctuate |
| RTO | Wait time before retransmitting | Triggers retransmission when ACK has not arrived |
| Exponential backoff | Exponentially increasing RTO after timeout | Avoids overly aggressive retransmissions when the network is having issues |

RTT is an observed measurement. RTO is TCP's decision based on measurements and protocol rules. The two terms should not be used interchangeably.

## 2. Why does retransmission make RTT samples ambiguous?

Suppose the sender sends a segment with sequence number 1000 and 1000 bytes of payload. The next expected byte is 2000, so the cumulative ACK acknowledging this segment typically carries acknowledgment number 2000.

The sender does not receive an ACK within the RTO period, so it retransmits the same byte range:

~~~text
Sender                                      Receiver
  |                                            |
  |---- Segment Seq=1000, Len=1000 ----------->|
  |                                            |
  |       (ACK has not reached sender)         |
  |                                            |
  |---- Retransmit Seq=1000, Len=1000 -------->|
  |                                            |
  |<--- ACK=2000 ------------------------------|
  |                                            |
~~~

ACK=2000 indicates that the receiver has contiguously received data up to byte 1999. But without a way to distinguish transmissions, the sender does not know whether this ACK arrived after the receiver received:

- The first segment, whose ACK was delayed on the return path; or
- The retransmitted segment, after the first segment was lost.

Both cases produce the exact same acknowledgment number. If the sender subtracts the retransmission time from the ACK arrival time, it may calculate an RTT that is too short if the ACK actually acknowledged the first transmission. If it subtracts the initial send time from the ACK arrival time, it may calculate an RTT that is too long if the ACK actually acknowledged the retransmission.

### Example with timestamps

Suppose:

- `t_0 = 0` ms: sender transmits the segment for the first time.
- `t_1 = 1000` ms: RTO expires; sender retransmits the segment.
- `t_2 = 1100` ms: ACK acknowledging that byte range arrives at the sender.

There are two interpretations:

| Which transmission did the ACK acknowledge? | Calculated RTT |
|---|---:|
| First transmission | `t_2 - t_0 = 1100` ms |
| Retransmission | `t_2 - t_1 = 100` ms |

The same ACK can yield two vastly different RTT samples. Without enough information to pick the right one, that sample is unsafe for updating the RTT estimator.

This is the **ambiguity** problem that Karn's algorithm handles.

## 3. Karn's rule

The core rule of Karn's algorithm is:

> Do not take an RTT sample from a segment that has been retransmitted.

When the sender retransmits a segment due to a timeout or another loss detection mechanism, an ACK acknowledging that byte range must not be used to measure RTT if it cannot determine which transmission it acknowledges.

The sender continues taking samples from new segments that have never been retransmitted. When a valid sample is obtained, the RTT estimator can be updated and RTO recalculated.

### Transmission sequence example

~~~text
Time          Event                           Take RTT sample?
----------------------------------------------------------------
0 ms          Send segment A first time       Can measure
100 ms        Send segment B first time       Can measure
...           Segment A RTO expires           Not a sample
...           Retransmit segment A            No
...           ACK for A arrives               Discard sample due to ambiguity
...           Send new segment C              Can measure
...           ACK for C arrives               Use valid RTT sample
~~~

A new segment that has not been retransmitted can still provide a valid RTT sample, even if an earlier segment on the same connection was retransmitted. What must be avoided is sampling from data that has multiple transmissions which the ACK cannot distinguish.

### Cumulative ACKs must be read carefully

TCP ACKs are normally cumulative. One ACK can acknowledge multiple consecutive segments, including both retransmitted data and new data. If you cannot tell which byte range produced the RTT sample and its corresponding transmission, do not arbitrarily pick a timestamp and treat it as a definitive RTT.

In practice, a TCP implementation manages transmission state and RTT measurement according to its stack rules. When analyzing via capture, the reader should apply the same cautious principle: an advancing ACK does not automatically mean RTT can be measured for every preceding segment.

## 4. Exponential backoff when RTO expires

Karn's algorithm goes hand in hand with the rule for increasing wait time when timeouts repeat. If RTO expires and the sender retransmits, RTO is increased exponentially, usually by doubling the current value before the next wait interval.

Illustrative example with an initial RTO of 1 second:

| Timeout occurrence | RTO used for the next wait interval |
|---|---:|
| Initial | 1 second |
| Timeout 1 | 2 seconds |
| Timeout 2 | 4 seconds |
| Timeout 3 | 8 seconds |
| Timeout 4 | 16 seconds |

The values above illustrate the doubling mechanism. Actual RTO is subject to minimum/maximum limits and operating system policies. Not every system starts at exactly 1 second or enforces the same bounds.

### Why back off?

If the network is dropping packets or overloaded, a sender retransmitting continuously with short wait intervals can worsen the situation:

- Increasing load on an already unstable path.
- Creating additional queueing and resource contention.
- Increasing duplicate copies of the same data in the network.
- Adding processing pressure on the receiver and intermediate devices.

Exponential backoff spaces out retransmissions when there is no response yet. When the sender receives an appropriate ACK and obtains a new valid RTT sample, RTO can be recalculated from the RTT estimator according to TCP rules.

### Fast retransmit does not equal an RTO timeout

Fast retransmit is usually triggered when the sender receives enough duplicate ACKs or an equivalent loss signal. This is an early loss detection mechanism, not an RTO expiration. Therefore, one should not infer that every fast retransmit doubles RTO. The backoff rule is tied to retransmission timeouts; congestion control algorithms may adjust the window separately upon fast retransmit.

## 5. The RTT estimator: SRTT and RTTVAR

TCP does not use a single RTT sample to set RTO. RTT changes with network load, path, queues, and how the receiver sends ACKs. A smoothed estimator avoids swinging RTO too sharply based on an individual sample.

The calculation is commonly described by the Jacobson/Karels algorithm and standardized in RFC 6298.

Notation:

- `R`: new valid RTT sample.
- `SRTT`: smoothed RTT estimate.
- `RTTVAR`: RTT variation estimate.
- `G`: timer clock granularity.
- `RTO`: retransmission timeout.

### First valid RTT sample

For the first sample `R`:

\[
SRTT = R
\]

\[
RTTVAR = \frac{R}{2}
\]

\[
RTO = SRTT + \max(G, 4 \times RTTVAR)
\]

### Subsequent samples

For a new RTT sample `R'`, commonly recommended coefficients are:

\[
\alpha = \frac{1}{8}, \qquad \beta = \frac{1}{4}
\]

Update RTTVAR using the old SRTT first:

\[
RTTVAR = (1-\beta)RTTVAR +
\beta |SRTT_{\text{old}} - R'|
\]

Then update SRTT:

\[
SRTT = (1-\alpha)SRTT_{\text{old}} + \alpha R'
\]

RTO is calculated as:

\[
RTO = SRTT + \max(G, 4 \times RTTVAR)
\]

The update order matters: RTTVAR uses the old SRTT value, and only then is SRTT updated.

### Simple numerical example

Suppose the first valid RTT sample is 100 ms and timer resolution is smaller than 50 ms:

\[
SRTT = 100 \text{ ms}
\]

\[
RTTVAR = 50 \text{ ms}
\]

\[
RTO = 100 + 4 \times 50 = 300 \text{ ms}
\]

If the next sample is 120 ms:

\[
RTTVAR = 0.75 \times 50 + 0.25 \times |100-120|
= 42.5 \text{ ms}
\]

\[
SRTT = 0.875 \times 100 + 0.125 \times 120
= 102.5 \text{ ms}
\]

\[
RTO = 102.5 + 4 \times 42.5
= 272.5 \text{ ms}
\]

This is an illustrative estimator calculation, not a recommendation to set the actual RTO to 272.5 ms. RFC 6298 specifies requirements for rounding, minimum values, and implementation behavior; many operating systems may apply custom bounds or optimizations.

According to RFC 6298, a computed RTO is rounded up to a minimum of 1 second; an implementation may choose a larger value. Therefore, the arithmetic result of the estimator is not necessarily the final RTO value used by the operating system.

## 6. Karn and Jacobson/Karels complement each other

The two mechanisms solve two different parts of the same problem:

| Mechanism | Problem addressed | Approach |
|---|---|---|
| Karn's algorithm | Ambiguous RTT sample after retransmission | Discard samples from retransmitted segments |
| Exponential backoff | Repeated timeouts with no ACK received | Increase RTO exponentially |
| Jacobson/Karels estimator | RTT changes over time | Smooth SRTT and estimate RTTVAR |
| RFC 6298 RTO rules | Combining estimator and timeout in TCP | Provides rules for calculation, initialization, backoff, and RTO bounds |

Karn does not calculate RTO itself. It decides which samples must not be fed into the RTT estimator. Jacobson/Karels computes SRTT and RTTVAR from valid samples. Exponential backoff adjusts the wait time when RTO expires.

One way to remember it:

1. Only measure RTT when it is clear which transmission the ACK acknowledges.
2. On timeout, retransmit and increase the wait time using backoff.
3. When a valid RTT sample arrives, update the estimator and recalculate RTO.

## 7. How can TCP Timestamps reduce ambiguity?

TCP has a **Timestamp** option negotiated in SYN/SYN-ACK. Segments can carry:

- **TSval:** timestamp inserted into the segment by the sender.
- **TSecr:** timestamp echoed back by the receiver from a received segment.

If the sender uses timestamp echo to measure RTT, it can identify which transmission of the data the ACK reflects. For example, the initial transmission and the retransmission have different TSval values; TSecr echoing the corresponding value helps distinguish them.

~~~text
Sender                                      Receiver
  |                                            |
  |-- Seq=1000, TSval=10 --------------------->|
  |                                            |
  |-- Retransmit Seq=1000, TSval=20 ---------->|
  |                                            |
  |<-- ACK=2000, TSecr=20 ---------------------|
  |                                            |
  | Can associate ACK with TSval=20 send       |
~~~

Timestamps do not automatically eliminate every RTT measurement difficulty. Both ends must negotiate and use the option properly; the capture must show the timestamp fields and the implementation must follow the echo rules correctly. Without sufficient information to distinguish transmissions, Karn's safe principle remains discarding ambiguous samples.

TCP Timestamps also serve other purposes such as supporting PAWS (Protection Against Wrapped Sequences). Do not confuse the timestamp option with the two hosts' clocks being synchronized to real time; TSval is a TCP timestamp value, not proof that two hosts share the same timezone or wall-clock time.

## 8. How to read retransmissions and RTT in Wireshark

Select the right TCP stream, then follow sequence numbers, acknowledgment numbers, and timestamps in chronological order.

Useful display filters:

- `tcp.analysis.retransmission` — segments identified by Wireshark as retransmissions.
- `tcp.analysis.fast_retransmission` — segments analyzed as fast retransmissions.
- `tcp.analysis.duplicate_ack` — duplicate ACKs.
- `tcp.analysis.ack_rtt` — ACK timing field analyzed by Wireshark.
- `tcp.options.timestamp` — segments containing the TCP Timestamp option if the version supports this field.
- `tcp.stream == 0` — filter down to the identified stream.

Exact timestamp field names may vary by Wireshark version. You can expand TCP Options in Packet Details to inspect TSval and TSecr, or use Display Filter autocomplete to find the corresponding field.

### Analysis workflow

1. Identify the first data segment and its sequence number range.
2. Identify when the segment was retransmitted and why Wireshark flagged it as a retransmission.
3. Find the advancing ACK that acknowledges that byte range.
4. Check whether the ACK could be acknowledging the original transmission or the retransmission.
5. If the transmission cannot be distinguished, do not use that time as a definitive RTT sample.
6. Find a new, non-retransmitted segment and its corresponding ACK to observe a valid RTT sample.
7. If TCP Timestamps are present, compare TSval/TSecr to see whether the implementation can distinguish transmissions.

Wireshark can estimate ACK RTT from a packet capture, but the result depends on the capture point, missing packets, offloading, capture order, and how the tool pairs segments with ACKs. The ACK RTT field does not mean every displayed value is a sample the TCP stack actually used for RTO.

## 9. Observing with tcpdump and OS tools

You can save a TCP flow for detailed analysis:

~~~bash
sudo tcpdump -ni eth0 -s 0 -w karn-rtt.pcap 'host 192.0.2.10 and tcp'
~~~

The address `192.0.2.10` belongs to a documentation range; replace it with your test machine's address in an authorized environment. Open the capture file in Wireshark and filter by stream.

On Linux, `ss -ti` can display internal TCP statistics depending on the kernel and iproute2 version, such as RTT, RTO, retransmissions, congestion window, and connection state:

~~~bash
ss -ti
~~~

Values in `ss` reflect the state of the TCP stack at the moment of sampling. They may differ from RTT inferred from a capture because the capture measures timing at one observation point, while the TCP stack applies its own sampling rules.

When investigating repeated timeouts, record:

- RTT and RTO reported by the operating system.
- Number of retransmissions.
- Time intervals between timeouts.
- Sequence numbers of retransmitted segments.
- ACKs/SACKs returning after each transmission.
- Whether the TCP Timestamp option is negotiated and used.

## 10. Example: investigating a connection with repeated RTOs

An application transmits data to a server. The capture shows a segment being sent, then retransmitted, and then retransmitted again after a longer interval.

Possible interpretation:

- The sender has not received an ACK acknowledging the expected byte range.
- The first timeout triggers a retransmission.
- RTO is backed off, so the next wait interval is longer.
- An ACK arriving after retransmission may acknowledge the original transmission or the retransmission; if indistinguishable, that RTT sample is discarded under Karn's rule.
- A valid ACK for a new, non-retransmitted segment can allow the estimator to update SRTT/RTTVAR and recalculate RTO.

### Do not conclude the network is slow solely from a large RTO

A large RTO after multiple timeouts can be the result of exponential backoff, not necessarily that the actual RTT has increased to that same level. Distinguish between:

- Observed RTT samples.
- SRTT and RTTVAR in the TCP stack.
- Current RTO after backoff.
- Actual elapsed time between retransmission packets.

If you simply look at the gap between two retransmissions and call it RTT, your conclusion will be wrong.

## 11. Limitations when analyzing captures

A packet capture may fail to observe every segment or ACK. For example:

- Capture started after the connection was already active.
- Packets dropped right at the capture host or NIC.
- Single-sided capture missing the full ACK direction.
- TSO/GSO/GRO altering how packets are represented on the host.
- Packet timestamps having limited resolution or accuracy.
- NAT, proxies, or load balancers creating separate TCP legs.
- TCP Timestamp option not negotiated or handled unexpectedly by middleboxes.

To evaluate RTT and Karn's algorithm more reliably:

1. Capture packets at both sender and receiver if possible.
2. Synchronize capture clocks if comparing two hosts; keep in mind hardware timestamps and host clocks may differ.
3. Identify the exact TCP stream and sequence number range.
4. Distinguish timeout-based retransmissions from fast retransmits.
5. Do not sample from retransmitted segments if the ACK cannot distinguish transmissions.
6. Cross-check the capture with TCP stack statistics such as `ss -ti`.

## 12. Common misconceptions

- **"An ACK after retransmission always measures the RTT of the retransmission."** False. The ACK may acknowledge a delayed initial transmission; if indistinguishable, the RTT sample is ambiguous.
- **"Karn's algorithm skips all RTT samples in a connection after a single retransmission."** False. The discard rule applies to retransmitted data and ambiguous ACKs; new, non-retransmitted segments can still yield valid samples.
- **"Exponential backoff means RTT has doubled."** False. Backoff increases RTO after a timeout; it is not a new RTT measurement.
- **"Fast retransmit always doubles RTO."** False. Fast retransmit is triggered by early loss signals and does not mean a retransmission timeout has expired.
- **"The same ACK number proves the ACK belongs to the same transmission."** False. Cumulative ACKs acknowledge a byte range; the same ACK number can appear after the first send or a retransmission.
- **"RTO and RTT are the same value."** False. RTT is a measured/estimated round-trip time; RTO is the deadline to wait for an ACK before retransmission.
- **"TCP Timestamp is a real-time clock synchronized between two machines."** False. TSval/TSecr are TCP timestamp values used for protocol purposes and do not guarantee wall-clock synchronization.
- **"The larger the RTO, the slower the network path."** Insufficient evidence. RTO can be large due to backoff after prior timeouts.
- **"Wireshark showing ACK RTT means the TCP stack used that exact sample."** False. Wireshark infers from the capture; the TCP stack may apply Karn's rule and its own estimator.

## 13. Self-check

**Question 1:** Why can an ACK arriving after retransmission create an ambiguous RTT sample?

**Answer:** A cumulative ACK acknowledges received bytes without necessarily indicating whether it acknowledges the initial transmission or the retransmission. The two interpretations yield different RTT durations.

**Question 2:** What is Karn's main rule?

**Answer:** Do not take an RTT sample from a segment that has been retransmitted if it cannot be determined which transmission the ACK belongs to.

**Question 3:** Can the sender take an RTT sample from a new segment after a previous segment was retransmitted?

**Answer:** Yes. If the new segment has never been retransmitted and the corresponding ACK clearly acknowledges it, that RTT sample can be used.

**Question 4:** Which quantity does exponential backoff change?

**Answer:** It increases RTO after a retransmission timeout expires, typically doubling the wait time for the next attempt. It does not claim that actual RTT has doubled.

**Question 5:** What are SRTT and RTTVAR used for?

**Answer:** SRTT smooths the RTT estimate; RTTVAR estimates variation. TCP combines them to calculate RTO with an appropriate safety margin.

**Question 6:** How do TCP Timestamps help reduce ambiguity?

**Answer:** Timestamp echoes can tell the sender which transmission the receiver is responding to, provided the option was negotiated and the implementation uses TSval/TSecr for RTT measurement.

## Key takeaways

After a retransmission, an ACK can acknowledge either the initial transmission or the retransmission. If they cannot be distinguished, Karn's algorithm requires discarding that RTT sample. When RTO expires, TCP retransmits and increases RTO via exponential backoff to avoid sending too aggressively. Valid RTT samples are fed into the SRTT/RTTVAR estimator to compute a new RTO. TCP Timestamps can help distinguish transmissions via TSval/TSecr, but only when both ends negotiate and use the option appropriately. When reading captures, keep RTT samples, RTO, and intervals between retransmissions separate; they are different quantities.
