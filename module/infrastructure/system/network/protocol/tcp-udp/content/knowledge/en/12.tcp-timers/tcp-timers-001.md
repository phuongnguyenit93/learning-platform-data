# RTT Samples, SRTT, and RTT Variation

TCP needs to estimate how long it takes for a segment to reach the other end and for the ACK to return in order to set an appropriate **Retransmission Timeout (RTO)**. If the timeout is too short, the sender may retransmit when the original packet is merely delayed; if it is too long, packet loss recovery becomes slow. TCP therefore measures **Round-Trip Time (RTT)** samples, smooths them into **Smoothed RTT (SRTT)**, and tracks variation using **RTT Variation (RTTVAR)**.

An RTT sample is an individual measurement; SRTT is a smoothed estimate from multiple samples; RTTVAR represents the degree of fluctuation of the samples around the estimate. These three concepts are related but not synonymous. Understanding how they are measured and updated helps explain RTO, retransmission, ACK delay, and TCP behavior when the network has jitter.

## 1. What is RTT?

**Round-Trip Time (RTT)** is the time from when one side sends data until it receives the corresponding response from the other side. For TCP, an RTT sample is usually obtained by measuring the time from when the sender transmits a segment until the sender receives an ACK acknowledging the data in that segment.

```mermaid
sequenceDiagram
    participant S as TCP sender
    participant R as TCP receiver
    S->>R: Segment with sequence number X
    Note over S: Start measuring time
    R-->>S: ACK acknowledging data (ACK number = X + payload length)
    Note over S: Stop measuring; RTT sample = elapsed time
```

RTT includes several components:

- Transmission and propagation time along the path from sender to receiver.
- Packet processing time at the receiver and the operating system.
- Waiting time for the ACK, including delayed ACK if the receiver delays the ACK according to TCP policy.
- Transmission and propagation time on the return path of the ACK.
- Effects of queueing, scheduling, asymmetric paths, and intermediate devices.

Therefore, RTT is not just the physical propagation time of the link. Nor is it equal to one-way latency; in an asymmetric network, the two directions have different delays. TCP measures the round-trip time observed by the sender.

## 2. How is an RTT sample taken?

The sender records the time a segment is sent and the time the ACK acknowledging the corresponding bytes is received. The difference between the two timestamps forms an RTT sample `R`:

```text
R = time ACK received - time segment sent
```

For example, the sender sends a segment at 10:00:00.000 and receives the ACK acknowledging that segment at 10:00:00.080. The RTT sample is 80 ms.

Not every ACK produces an unambiguous RTT sample. TCP uses cumulative ACKs: a single ACK can acknowledge multiple segments at once. If multiple segments are in flight on the network, the sender needs to know which transmission that ACK corresponds to in order to measure accurately. Delayed ACK, coalesced ACKs, or packet reordering can also require care when selecting samples.

### Why can an ACK acknowledge multiple segments?

The TCP ACK number indicates the next byte the receiver is expecting. If the receiver receives multiple segments consecutively before sending an ACK, one ACK can acknowledge that entire contiguous byte range. In that case, looking only at the ACK number may not identify exactly which segment produced the round-trip time being measured.

The TCP Timestamp option can provide additional information for measuring RTT, but without information distinguishing transmissions, the sender must avoid taking samples from retransmitted segments.

## 3. SRTT: smoothing RTT samples

RTT changes over time due to network queues, system load, routing, scheduling, and delayed ACKs. If RTO were set strictly according to the single most recent RTT sample, an anomalous sample could cause the timeout to swing too sharply.

**Smoothed RTT (SRTT)** is an RTT estimate smoothed over time. Instead of completely replacing the old value with the new sample, the algorithm retains most of the previous estimate and incorporates only a fraction of the new sample. This makes SRTT more stable against short-term fluctuations.

According to the RTT estimator algorithm in RFC 6298, for the first RTT sample `R`:

```text
SRTT   = R
RTTVAR = R / 2
```

For each subsequent RTT sample, SRTT is updated using an exponentially weighted moving average:

```text
SRTT = (1 - alpha) × SRTT_old + alpha × R
```

Where `alpha = 1/8`. This means SRTT retains 7/8 of the old value and takes 1/8 of the new sample. This is a smoothing filter; the new sample has an effect without causing the estimate to jump completely to a single measurement.

## 4. RTTVAR: tracking RTT variation

SRTT gives the smoothed average RTT, but knowing only the average is not enough to set a timeout. Two paths with the same 100 ms SRTT can behave very differently: one path is steady around 100 ms, while the other fluctuates widely between 40 ms and 180 ms.

**RTT Variation (RTTVAR)** tracks the difference between RTT samples and the current SRTT. In RFC 6298, RTTVAR is updated using an exponentially weighted moving average of the absolute deviation:

```text
RTTVAR = (1 - beta) × RTTVAR_old
         + beta × |SRTT_old - R|
```

Where `beta = 1/4`. A large RTTVAR indicates that RTT samples fluctuate more strongly; a small RTTVAR indicates that RTT is relatively stable. RTTVAR is not a statistical standard deviation, nor is it a jitter measurement in the way every monitoring tool defines it; it is a state variable in TCP's RTT estimator.

**The update order is very important:** compute RTTVAR using `SRTT_old` first, and only then update SRTT with the new sample. If the newly updated SRTT were used to compute the deviation, the result would differ from the RFC 6298 algorithm.

## 5. Step-by-step example of calculating SRTT and RTTVAR

Suppose a connection receives three RTT samples of 100 ms, 120 ms, and 90 ms, in that order. Use `alpha = 1/8` and `beta = 1/4`.

### First sample: R = 100 ms

```text
SRTT   = 100 ms
RTTVAR = 100 / 2 = 50 ms
```

This is how the estimator is initialized when the first sample arrives.

### Second sample: R = 120 ms

Calculate the deviation against the old SRTT of 100 ms:

```text
|SRTT_old - R| = |100 - 120| = 20 ms

RTTVAR = 3/4 × 50 + 1/4 × 20
       = 37.5 + 5
       = 42.5 ms

SRTT   = 7/8 × 100 + 1/8 × 120
       = 87.5 + 15
       = 102.5 ms
```

### Third sample: R = 90 ms

This time, the old SRTT of 102.5 ms must be used to update RTTVAR:

```text
|SRTT_old - R| = |102.5 - 90| = 12.5 ms

RTTVAR = 3/4 × 42.5 + 1/4 × 12.5
       = 31.875 + 3.125
       = 35 ms

SRTT   = 7/8 × 102.5 + 1/8 × 90
       = 89.6875 + 11.25
       = 100.9375 ms
```

| Sample | RTT sample | SRTT after update | RTTVAR after update |
|---|---:|---:|---:|
| Initialization | 100 ms | 100 ms | 50 ms |
| Sample 2 | 120 ms | 102.5 ms | 42.5 ms |
| Sample 3 | 90 ms | 100.94 ms | 35 ms |

SRTT stays close to 100 ms even though the second sample rose to 120 ms. RTTVAR decreases as new samples are closer to the estimate. If subsequent samples fluctuate sharply, RTTVAR will increase and make RTO more conservative.

## 6. From SRTT and RTTVAR to RTO

SRTT and RTTVAR are used to calculate **Retransmission Timeout (RTO)**. The formula according to RFC 6298 is:

```text
RTO = SRTT + max(G, K × RTTVAR)
```

Where:

- `G` is the timer clock granularity.
- `K = 4` is the multiplier for RTT variation.
- `SRTT` is the smoothed RTT estimate.
- `RTTVAR` is the RTT variation estimate.

For the example above, ignoring `G`:

```text
RTO_raw = 100.9375 + 4 × 35
        = 240.9375 ms
```

This is the raw result from the formula. RFC 6298 specifies that a computed RTO smaller than one second should be rounded up to one second as a standard recommendation; an implementation may apply other limits or specific policies within what the standard allows. Therefore, the raw result of 241 ms should not be taken as the guaranteed actual timeout of every operating system.

RTTVAR gives RTO a safety margin suited to fluctuations. If RTT is stable, RTTVAR is small and RTO stays closer to SRTT. If RTT varies widely, RTTVAR increases and RTO is widened to reduce spurious retransmissions when a packet is merely delayed.

## 7. Why not take RTT samples from retransmitted segments?

Suppose the sender sends a segment, does not receive an ACK in time, and therefore retransmits that segment. Afterward, the sender receives an ACK acknowledging the data. This ACK could have been generated by:

- The first transmission reaching the receiver, with the ACK delayed.
- The first transmission being lost, and the retransmission reaching the receiver.

If the sender cannot tell which transmission the ACK acknowledges, the time from either transmission to the ACK is not a reliable RTT sample. Taking an invalid sample can skew SRTT and RTTVAR.

**Karn's Algorithm** solves this problem by not taking RTT samples from retransmitted segments when it cannot determine which transmission the ACK belongs to. The sender continues using the previous estimator and applies exponential backoff to RTO when timeouts repeat.

Example:

```text
t0: Send segment X for the first time
t1: RTO expires
t2: Retransmit segment X
t3: Receive ACK acknowledging X

Cannot tell whether the ACK was generated by the transmission at t0 or t2.
Do not use (t3 - t0) or (t3 - t2) as a normal RTT sample.
```

Karn's Algorithm prevents feeding an ambiguous measurement into the estimator. This is why retransmissions must be examined separately when analyzing RTT in a packet capture.

## 8. TCP Timestamps can assist RTT measurement

The TCP Timestamp option consists of `TSval` sent by the sender and `TSecr` echoing the timestamp received by the other side. When Timestamp is negotiated during the handshake, subsequent TCP segments typically carry the timestamp option.

Timestamps can help the sender correlate an ACK with a specific transmission more reliably, reducing ambiguity during retransmissions. However, `TSval` is not calendar time or UTC time; it is a TCP timestamp counter. Timestamps also do not change the principle that RTT is the observed round-trip time and must be interpreted according to the corresponding ACK.

Not every TCP connection enables Timestamps. Without timestamps or an equivalent disambiguation mechanism, the sender must follow Karn's Algorithm when an ACK after retransmission is ambiguous.

## 9. Factors that cause RTT samples to vary

An RTT sample is not a constant. Common causes include:

- **Queueing delay:** routers, switches, modems, or NICs have queues that grow under heavy traffic.
- **Path changes:** routing or load balancing can send packets over a path with different latency.
- **Asymmetric paths:** the forward and return paths have different delays.
- **Delayed ACK:** the receiver waits a short interval or waits for more data before sending an ACK, increasing the RTT sample.
- **ACK compression:** ACKs can bunch up when passing through queues or intermediate devices, causing ACK arrival times at the sender not to reflect evenly when data was received.
- **Scheduling and host load:** busy CPUs, virtual machine scheduling, or slow application processing can affect when an ACK is generated or sent.
- **Packet loss and retransmission:** packet loss delays or prevents ACKs; RTT samples may be invalid if they involve retransmitted segments.

An increase in RTT does not necessarily prove that bandwidth has decreased. RTT reflects round-trip delay; throughput also depends on bandwidth, TCP windows, packet loss, congestion control, and application processing capacity.

## 10. How do RTT, SRTT, RTTVAR, and jitter differ?

| Concept | Meaning | Usage |
|---|---|---|
| RTT sample | A single round-trip time measurement | Input to the estimator |
| SRTT | RTT smoothed across multiple samples | Represents estimated round-trip delay |
| RTTVAR | Smoothed level of variation around SRTT | Provides margin when calculating RTO |
| RTO | Timeout waiting for an ACK before retransmitting | Timer for recovering lost data |
| Jitter | Concept of delay variation, calculated differently by system/application | Evaluates stability of packet arrival times |

RTTVAR is related to jitter, but the two quantities should not be called the same thing. RTTVAR is a specific variable in the TCP RTT estimator algorithm; VoIP, RTP, or network monitoring tools may define jitter using different formulas and samples.

Plain UDP does not have a standard ACK mechanism and RTT estimator like TCP. If an application running over UDP needs to know RTT, it must measure it itself via request/response or use a higher-level protocol with its own mechanism. For example, QUIC runs over UDP but implements its own RTT measurement and retransmission management at the QUIC protocol layer.

## 11. Observing RTT in Wireshark and on the operating system

### Wireshark

In Wireshark, select a TCP stream and inspect data segments together with the ACKs acknowledging the corresponding bytes. Commonly useful display filters:

| Display filter | Purpose |
|---|---|
| `tcp.analysis.ack_rtt` | Find packets with an RTT value inferred by Wireshark from the ACK |
| `tcp.options.timestamp.tsval` | Find segments carrying a Timestamp Value |
| `tcp.analysis.retransmission` | Find segments identified as retransmissions |
| `tcp.stream eq 0` | Restrict to a specific TCP stream |

The `tcp.analysis.ack_rtt` field is a Wireshark analysis calculation, not a field transmitted on the wire. Its value depends on whether the packet capture has complete packets and whether Wireshark can correctly match segments with ACKs. Single-sided captures, packet drops during recording, or offloading can make the results incomplete or inaccurate.

### Linux

On Linux, `ss -ti` can display internal TCP information such as RTT, RTT variance, RTO, retransmissions, and congestion window depending on the kernel:

```bash
ss -ti
```

To filter by endpoint, you can use `ss` filter options appropriate for the running version. Note that the metrics in `ss` reflect socket state at the time of reading; they may differ from RTT samples inferred from a short packet capture.

### Windows

On Windows, `Get-NetTCPConnection` shows endpoints and connection state, but does not provide full RTT estimator details across all versions. You can use packet capture with Wireshark/Npcap or an appropriate TCP monitoring tool to measure RTT per stream. System counters provide context but do not replace segment/ACK analysis.

## 12. Workflow for diagnosing abnormal RTT

When an application responds slowly or retransmissions happen frequently, follow these steps:

1. **Select the right TCP stream:** record the IP addresses, source/destination ports, and direction of transfer being analyzed.
2. **Collect RTT samples:** identify when a segment was sent and when the ACK acknowledging the corresponding bytes arrived at the sender.
3. **Check sample validity:** if a segment was retransmitted and it is impossible to tell which transmission the ACK belongs to, do not use that sample as a normal RTT.
4. **Compare multiple samples:** observe how SRTT and RTTVAR change over time; a single sample is not enough to conclude the link is unstable.
5. **Check ACK behavior:** check whether delayed ACK, coalesced ACKs, ACK compression, or reordering affects the measurement timing.
6. **Cross-check RTO and retransmissions:** if RTO expires frequently, inspect SRTT/RTTVAR, loss, the ACK path, and timeout backoff.
7. **Compare both ends:** if possible, capture packets at both sender and receiver to determine whether the delay is on the forward path, the return path, or endpoint processing.
8. **Cross-check application and system metrics:** examine CPU, scheduling, buffers, queueing, VPN/tunnels, and network load over the same time window.

Do not conclude that high RTT is definitely caused by the ISP or router. The ACK may be delayed at the receiver, the return path may differ from the forward path, or the server may be overloaded. Capturing at both ends and comparing timestamps helps narrow it down more effectively.

## 13. Misconceptions to avoid

**"An RTT sample is one-way delay."** False. RTT measures from sending until the ACK returns to the sender; it includes both directions and processing time.

**"SRTT equals the most recent RTT sample."** False. SRTT is a smoothed estimate that retains the influence of previous samples.

**"RTTVAR is the jitter for every application."** False. RTTVAR is a variable in TCP's RTT estimator algorithm; other systems may define jitter differently.

**"Lower RTT always means higher throughput."** False. Throughput also depends on bandwidth, congestion window, receive window, packet loss, and processing capacity.

**"Having an ACK means you can always measure RTT accurately."** False. Cumulative ACKs can acknowledge multiple segments; after a retransmission, an ACK may be ambiguous as to which transmission it acknowledges.

**"TCP Timestamp is UTC time."** False. TSval is a TCP timestamp counter, not a calendar clock.

## 14. Operational interpretation

When reading TCP metrics, separate individual RTT samples, SRTT, RTTVAR, and RTO. An RTT sample tells how long a single exchange took; SRTT gives the estimated round-trip latency; RTTVAR shows how much the samples fluctuate; RTO combines SRTT and RTTVAR to decide when to retransmit.

If SRTT increases, check actual round-trip latency and queues along the path. If RTTVAR increases sharply, RTT is fluctuating and RTO may widen to avoid premature retransmissions. If RTO expires frequently, check packet loss, the ACK path, packet reordering, and how the estimator samples RTT. For retransmitted segments, follow Karn's Algorithm or use timestamps when transmissions can be distinguished.

TCP does not set timeouts based on a fixed RTT number. It continuously learns from valid RTT samples, smooths latency and variation, and uses those estimates to adjust RTO. Understanding the relationship between RTT samples, SRTT, and RTTVAR is the foundation for understanding retransmission and diagnosing latency in TCP connections.
