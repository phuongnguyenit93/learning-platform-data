# Calculating RTO and Why RTO Differs from RTT

TCP needs to know how long to wait before retransmitting unacknowledged data. If it waits too short a time, TCP may retransmit a segment that is merely moving slowly; if it waits too long, the connection recovers from packet loss more slowly. TCP solves this problem with **Retransmission Timeout (RTO)**, calculated from **Round-Trip Time (RTT)** measurements and their variation.

RTT is the observed round-trip time for one transmission and response. RTO is the time threshold TCP uses to decide when unacknowledged data needs to be retransmitted. RTO is usually larger than the RTT estimate because it adds a safety margin for variation and timer granularity, while also being subject to minimum/maximum bounds and backoff mechanisms.

## 1. Distinguishing RTT, SRTT, RTTVAR, and RTO

| Term | Meaning | Role |
| --- | --- | --- |
| RTT sample (`R`) | Time from when the sender sends an eligible segment until it receives the corresponding ACK | A single observation of the path at that moment |
| SRTT | Smoothed Round-Trip Time, RTT smoothed across multiple samples | Estimate of typical round-trip latency |
| RTTVAR | RTT Variation, estimate of how much samples vary around SRTT | Measures instability of RTT |
| RTO | Retransmission Timeout | Wait interval before TCP retransmits unacknowledged data |

An RTT sample can vary from one instance to another due to:

- Path length and processing time at routers.
- Network queues growing or shrinking as load changes.
- Asymmetric forward and return paths.
- Receiver delaying ACKs or coalescing ACKs for multiple segments.
- Scheduling, CPU load, and when packets are processed at both endpoints.

Therefore, an RTT sample is not a fixed constant of a connection. SRTT smooths multiple samples to avoid overreacting to a single measurement; RTTVAR helps RTO adapt when latency fluctuates.

## 2. How is RTT measured?

Conceptually, the sender records the time a segment is sent and measures the elapsed time until it receives an ACK acknowledging that data. If a segment is sent at `10:00:00.000` and the corresponding ACK arrives at `10:00:00.120`, the RTT sample is `120 ms`.

```text
TCP sender                                TCP receiver
    |                                          |
    |--- DATA, Seq=1001 ---------------------->|
    |                                          |
    |<------------------------- ACK=1501 ------|
    |                                          |
    |  RTT sample = ACK time - send time
```

RTT includes the travel time from sender to receiver, processing/ACK wait time at the receiver, and the time for the ACK to return to the sender. It is the round-trip time of a TCP transaction; it is not purely the one-way latency of the path.

Not every ACK produces a valid RTT sample. Cumulative ACKs can acknowledge multiple segments at once, ACKs can be delayed, and when a segment has been retransmitted the sender cannot easily tell which transmission the ACK is acknowledging. TCP needs sampling rules to avoid skewing SRTT and RTO.

## 3. Formulas for SRTT, RTTVAR, and RTO

The RTO estimation algorithm is described in RFC 6298. When the first RTT sample `R` arrives, initialize:

\[
SRTT = R
\]

\[
RTTVAR = R/2
\]

\[
RTO = SRTT + \max(G, 4 \times RTTVAR)
\]

Where `G` is the clock granularity used by the timer. The `4 × RTTVAR` term provides a larger safety margin when RTT fluctuates; `max(G, ...)` prevents the margin from being smaller than the timer granularity.

For subsequent RTT samples `R'`, update in this order:

\[
RTTVAR_{new} = (1-\beta)RTTVAR_{old} + \beta|SRTT_{old}-R'|
\]

\[
SRTT_{new} = (1-\alpha)SRTT_{old} + \alpha R'
\]

Then recalculate:

\[
RTO = SRTT_{new} + \max(G, 4 \times RTTVAR_{new})
\]

Common coefficients used in the RFC 6298 algorithm are:

- `alpha = 1/8` for updating SRTT.
- `beta = 1/4` for updating RTTVAR.

**The update order is very important:** RTTVAR must use the old SRTT before SRTT is updated with the new sample. If the new SRTT is mistakenly used in the RTTVAR calculation, the result will differ from the standard algorithm.

## 4. Step-by-step RTO calculation example

Suppose the sender already has the estimates:

- `SRTT_old = 100 ms`
- `RTTVAR_old = 20 ms`
- New RTT sample `R' = 140 ms`
- Timer granularity `G = 1 ms`

**Step 1: update RTTVAR using the old SRTT.**

\[
RTTVAR_{new} = (3/4)\times20 + (1/4)\times|100-140|
\]

\[
= 15 + 10 = 25\text{ ms}
\]

**Step 2: update SRTT.**

\[
SRTT_{new} = (7/8)\times100 + (1/8)\times140
\]

\[
= 87.5 + 17.5 = 105\text{ ms}
\]

**Step 3: calculate raw RTO from the new estimates.**

\[
RTO = 105 + \max(1,4\times25) = 205\text{ ms}
\]

The result `205 ms` is the value computed from the formula before applying algorithm bounds. RFC 6298 specifies a minimum RTO of 1 second for the standard algorithm; thus, under this floor, the RTO used will not be less than 1 second. Some systems may use different timer policies or custom optimizations; when analyzing a real host, inspect the behavior and configuration of its TCP stack.

This example shows that RTO is not simply equal to RTT. Even though SRTT is `105 ms`, the raw RTO is `205 ms` due to the added buffer for RTT variation; the standard floor can make the actual RTO even larger.

## 5. Why does RTO not equal RTT?

RTT answers the question: **how long did one transmission and ACK receipt just take?** RTO answers the question: **how long should the sender wait before treating unacknowledged data as needing retransmission?** The two values serve different purposes.

| Reason | Effect on RTO |
| --- | --- |
| RTT changes over time | SRTT is only a smoothed estimate and does not predict every next ACK precisely |
| RTT has variation | RTTVAR adds a safety margin to avoid retransmitting too early |
| Timer has finite granularity | `G` provides a minimum margin for the timer clock |
| Floor requirement | RTO cannot fall below the minimum limit of the implemented algorithm |
| Consecutive timeouts | Exponential backoff increases wait time after each expiration |

If RTO were set strictly equal to the most recently measured RTT, even slight jitter, queueing, or delayed ACK could cause the sender to retransmit while the first segment is still on its way. Unnecessary retransmissions increase network load and can cause congestion control to reduce sending rate needlessly.

Conversely, an overly large RTO causes the sender to take much longer to detect genuinely lost data. Smoothing RTT, tracking variation, and applying a safety margin balances these two risks.

## 6. Initial RTO, minimum floor, and timer bounds

Before any RTT sample is available, the sender cannot yet estimate SRTT and RTTVAR from that connection. RFC 6298 recommends an initial RTO of `1 second`. Once a valid RTT sample arrives, the sender computes the estimates using the formulas and applies the minimum bound.

Key points:

- RFC 6298 specifies a minimum RTO of 1 second for the described algorithm; some stacks may implement different timers or custom optimizations.
- RTO may have an upper bound to prevent wait times from growing indefinitely.
- Timer granularity `G` depends on how the operating system and kernel implement clocks.
- RTO is a TCP sender timeout; it is not an application timeout, firewall timeout, or connection lifetime.

Therefore, you should not infer the actual RTO solely from a single RTT value shown in Wireshark. RTT is an observed measurement; RTO also depends on RTT history, RTTVAR, the floor, timer resolution, and backoff state.

## 7. Karn's algorithm: do not take ambiguous RTT samples

When the sender retransmits a segment, an ACK arriving afterward may acknowledge either the first transmission or the retransmission. Without knowing which transmission the ACK belongs to, the RTT measurement will be inaccurate.

Karn's algorithm avoids taking RTT samples from retransmitted segments. Example:

1. Sender sends a segment at `t=0`.
2. Receives no ACK within the wait window, so it retransmits at `t=1.0 s`.
3. ACK arrives at `t=1.2 s`.

The ACK may be responding to the first transmission with an RTT of `1.2 s`, or to the retransmission with an RTT of `0.2 s`. The sender cannot distinguish with certainty from a normal ACK alone, so it discards this sample when updating RTT under Karn's algorithm.

TCP timestamps can help distinguish transmissions in implementations that support timestamp-based RTT measurement. Even so, one should not assume every capture or every connection contains enough information to infer exact RTT from a retransmitted segment.

## 8. What happens when RTO expires?

If the oldest unacknowledged data is still outstanding when RTO expires, TCP retransmits that data. After a timeout, RTO is increased via **exponential backoff** to avoid retransmitting too aggressively while the path is having issues.

Illustrative model:

\[
RTO_{n+1}=2\times RTO_n
\]

If RTO before the first timeout is 1 second, subsequent wait times can grow along the sequence `2`, `4`, `8`, `16` seconds, before system maximum limits and retry policies apply. This illustrates backoff; actual values depend on the TCP stack.

```mermaid
flowchart TD
    A[Unacknowledged data exists] --> B[Track RTO]
    B --> C{ACK advances before timeout?}
    C -->|Yes| D[Update RTT if sample is valid]
    D --> E[Update SRTT, RTTVAR, and RTO]
    E --> F{Still outstanding data?}
    F -->|Yes| B
    F -->|No| G[Stop timer]
    C -->|No| H[RTO expires]
    H --> I[Retransmit unacknowledged data]
    I --> J[Backoff RTO]
    J --> B
```

Timeout retransmission differs from fast retransmit. Fast retransmit can be triggered by duplicate ACKs before RTO expires; RTO is the fallback mechanism when ACKs do not advance within the wait period. Both signal data loss differently and can lead to congestion control adjustments.

## 9. Observing RTT and RTO in packet captures

Wireshark can estimate RTT from the time a segment is sent to its corresponding ACK. This value is typically presented in TCP analysis or related columns/fields, but it is not necessarily the kernel's internal RTO.

Useful display filters:

```text
# A specific TCP stream
tcp.stream eq 0

# Retransmissions identified by Wireshark
tcp.analysis.retransmission

# Fast retransmission
tcp.analysis.fast_retransmission

# Duplicate ACK
tcp.analysis.duplicate_ack
```

When analyzing:

1. Select the right TCP stream and identify sender/receiver direction.
2. Pick a segment with payload and its corresponding ACK to measure an RTT sample.
3. Do not use samples from retransmitted segments if you cannot determine which transmission the ACK belongs to.
4. Look at the interval from the initial transmission to the retransmission; this is an indicator of actual timeout, though it can be affected by missing packets in the capture or scheduling.
5. Observe consecutive retransmissions to recognize exponential backoff.
6. Distinguish the RTT sample visible in the capture from the RTO used internally by the kernel.

On Linux, you can inspect TCP timer information when provided by the kernel:

```bash
# View TCP connections and timers
ss -tino

# Capture traffic on the port to analyze
sudo tcpdump -nn -i any 'tcp port 443' -w rto-analysis.pcap
```

A capture at one endpoint only shows packets passing through that capture point. If you need to determine in which direction data packets or ACKs are being lost, capture at both ends or at intermediate network points.

## 10. Common diagnostic indicators

| Observation | Possible interpretation | Direction to check |
| --- | --- | --- |
| RTT increases without retransmissions yet | Queueing or network load is slowing responses | Track RTT over time, interface load, and queues |
| Retransmission appears after a short wait | RTO may be low relative to actual latency, or capture is missing packets | Cross-check kernel timers, RTT history, and two-sided capture |
| Multiple retransmissions with increasing wait intervals | RTO backoff when ACKs do not return | Check routes, firewall, link loss, and peer state |
| Wireshark sees ACK arrive after retransmission | Possibly spurious retransmission due to delayed ACK or packet reordering | Cross-check two-sided capture, timestamps, and DSACK if present |
| RTT samples are stable but RTO is large | RTO floor or prior backoff may be in effect | Check OS policy and previous retransmission state |
| Application times out before TCP finishes retransmitting | Application deadline is shorter than TCP recovery time | Compare application timeouts, RTO, and socket logs |

An isolation workflow:

1. Identify the exact flow by IP addresses, ports, and TCP stream.
2. Measure several valid RTT samples, noting which samples involve retransmissions or delayed ACKs.
3. Observe SRTT/RTTVAR/RTO if provided by the operating system.
4. Compare the wait time before retransmission against RTT and expected backoff.
5. Capture in both directions to determine whether data segments or ACKs are being lost, delayed, or filtered.
6. Cross-check with application timeouts and congestion control to determine user impact.

## 11. Key takeaways

- RTT is the measured round-trip time; RTO is the threshold TCP waits before retransmitting unacknowledged data.
- SRTT is smoothed RTT; RTTVAR represents the variation of RTT samples.
- RTO is calculated from SRTT plus a safety margin based on RTTVAR and timer granularity.
- When updating with a new sample, RTTVAR must be calculated using the old SRTT before updating SRTT.
- RTO does not equal RTT because networks have jitter, delayed ACKs, timer resolution, a minimum floor, and backoff.
- Karn's algorithm avoids using ambiguous RTT samples from retransmitted segments.
- When RTO expires, TCP retransmits unacknowledged data and increases wait time via exponential backoff.
- Wireshark can help measure RTT and identify retransmissions; internal RTO should be cross-checked with operating system timer information.
