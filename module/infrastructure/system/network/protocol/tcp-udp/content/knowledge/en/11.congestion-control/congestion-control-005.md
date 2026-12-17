# Timeout Reaction vs. Fast Loss Detection

TCP must detect lost data in order to retransmit it and adjust its sending rate so it does not worsen network congestion. There are two fundamental ways to detect packet loss: **Retransmission Timeout (RTO)** when no ACK arrives within the expected time, and **Fast Retransmit** when the sender receives a series of Duplicate ACKs showing the receiver is still receiving data beyond a gap. These two mechanisms differ in their signals, detection latency, and how severely the sender scales back its sending rate.

RTO is an essential fallback, especially when loss occurs at the end of a transmission burst and no trailing segments exist to generate Duplicate ACKs. Fast Retransmit usually detects lost segments earlier when subsequent data still reaches the receiver. After detecting loss, TCP must also execute **Fast Recovery** or revert to Slow Start to adjust its congestion window (`cwnd`). Modern TCP stacks may combine SACK, RACK, and Tail Loss Probe to detect and recover more efficiently.

## 1. Why Does TCP Need Both Timeouts and Fast Detection?

TCP numbers bytes in the data stream. The receiver sends cumulative ACKs indicating the next byte it expects. If one segment is lost while later segments still arrive, the receiver cannot advance its cumulative ACK past the missing range. It can send multiple ACKs carrying the same acknowledgment number, known as Duplicate ACKs.

The sender can use Duplicate ACKs to infer that an earlier segment was lost or severely delayed. However, if the final segment of a burst is lost, no trailing segments arrive at the receiver to trigger duplicate ACKs. In that case, the sender must rely on RTO.

Two classic scenarios:

- **Loss in the middle of a burst:** subsequent segments reach the receiver, generating Duplicate ACKs or SACK blocks; the sender can detect loss quickly.
- **Loss at the end of a burst:** no trailing data exists to generate Duplicate ACKs; the sender may have to wait for the timer unless a mechanism like TLP sends a probe to elicit feedback.

```mermaid
flowchart TD
    A[Sender detects unacknowledged data] --> B{New feedback from receiver?}
    B -->|Duplicate ACKs / SACK| C[Fast Retransmit or RACK detects loss]
    B -->|No sufficiently strong feedback| D[Wait for retransmission timer]
    D --> E{RTO expired?}
    E -->|No| D
    E -->|Yes| F[RTO retransmission]
    C --> G[Fast Recovery / adjust cwnd]
    F --> H[Sharper cwnd reduction, return to Slow Start]
```

## 2. RTO: Timer-Based Loss Detection

**Retransmission Timeout (RTO)** is the duration the sender waits for an ACK covering sent data. If data remains unacknowledged when RTO expires, the sender treats this as a loss signal and retransmits unacknowledged data, typically starting with the oldest unacknowledged segment.

RTO must adapt to the path's latency. If the timer is too short, the sender may retransmit while the original packet is merely delayed, adding unnecessary traffic. If the timer is too long, loss recovery stalls. TCP therefore estimates RTT from transmission and ACK arrival samples.

### RTT Estimation and RTO Calculation

TCP maintains two primary values:

- **SRTT (Smoothed Round-Trip Time):** smoothed average RTT.
- **RTTVAR (RTT Variation):** variation of RTT samples around SRTT.

Per the algorithm in RFC 6298, upon the first RTT measurement `R`:

```text
SRTT   = R
RTTVAR = R / 2
RTO    = SRTT + max(G, 4 × RTTVAR)
```

For subsequent measurements, use the previous SRTT to update RTTVAR first:

```text
RTTVAR = (1 - beta) × RTTVAR + beta × |SRTT_old - R|
SRTT   = (1 - alpha) × SRTT_old + alpha × R
RTO    = SRTT + max(G, 4 × RTTVAR)
```

Where `alpha = 1/8`, `beta = 1/4`, and `G` is timer clock granularity. RFC 6298 recommends a minimum RTO of one second in the standard algorithm; operating systems may have specific implementation details or configuration policies.

For example, if SRTT is 100 ms and RTTVAR is 20 ms, ignoring clock granularity:

```text
RTO = 100 ms + 4 × 20 ms
    = 180 ms
```

This only illustrates the formula; actual RTO is also subject to minimum bounds, ongoing RTT updates, and TCP stack policies.

### Exponential Backoff on Repeated Timeouts

If a retransmission after an RTO still receives no ACK before the next timeout, TCP increases RTO via **exponential backoff**. In the standard model, the timeout value doubles after each consecutive expiration:

```text
1st RTO: T
2nd RTO: 2T
3rd RTO: 4T
4th RTO: 8T
```

Backoff slows retransmission cadence when the path may be congested or down. Continuing to retransmit on short intervals could worsen overload.

### Karn's Algorithm and Post-Retransmission RTT Samples

If a sender retransmits a segment and then receives an ACK, it may not know whether the ACK confirms the original transmission or the retransmission. Hence, the corresponding RTT sample is ambiguous. **Karn's Algorithm** avoids updating the RTT estimator using ambiguous RTT samples from retransmitted segments unless a mechanism like TCP Timestamps disambiguates the transmission attempt.

## 3. Fast Retransmit: Detecting Loss from Duplicate ACKs

When the receiver receives a segment whose sequence number lies beyond the byte it is waiting for, it can send a repeated ACK with the same ACK number. The sender continues receiving duplicate ACKs as segments after the gap arrive.

In classic TCP, the sender typically triggers **Fast Retransmit** upon receiving three Duplicate ACKs. The sender retransmits the first unacknowledged segment without waiting for RTO to expire.

Example where the sender transmits consecutive byte ranges:

| Segment | Byte range | Outcome at receiver |
|---|---|---|
| 1 | `[1000, 1500)` | Arrives |
| 2 | `[1500, 2000)` | Lost |
| 3 | `[2000, 2500)` | Arrives, receiver still ACKs 1500 |
| 4 | `[2500, 3000)` | Arrives, receiver keeps ACKing 1500 |
| 5 | `[3000, 3500)` | Arrives, receiver keeps ACKing 1500 |

After three Duplicate ACKs in the classic example, the sender retransmits `[1500, 2000)`. Once the missing range arrives and buffered data becomes contiguous, the receiver can advance its ACK to `3500`.

```mermaid
sequenceDiagram
    participant S as Sender
    participant R as Receiver
    S->>R: Segment [1000,1500)
    R-->>S: ACK 1500
    S-xR: Segment [1500,2000) lost
    S->>R: Segment [2000,2500)
    R-->>S: ACK 1500 (Dup ACK 1)
    S->>R: Segment [2500,3000)
    R-->>S: ACK 1500 (Dup ACK 2)
    S->>R: Segment [3000,3500)
    R-->>S: ACK 1500 (Dup ACK 3)
    S->>R: Fast retransmit [1500,2000)
    R-->>S: ACK 3500
```

Fast Retransmit is generally faster than RTO because the sender does not wait for a timer. However, it requires enough packets behind the gap to reach the receiver to generate duplicate ACKs. If no trailing data exists, this signal may not appear.

## 4. Fast Recovery and Congestion Window Changes

Loss detection is also a congestion signal. TCP must retransmit lost data and adjust the amount of data in flight. Two commonly referenced variables are:

- `cwnd` (congestion window): the limit on data the sender puts onto the network managed by congestion control.
- `ssthresh` (slow-start threshold): the threshold separating Slow Start and Congestion Avoidance in traditional TCP algorithms.

### Reaction During Fast Retransmit

In classic Reno, when loss is detected via three Duplicate ACKs, the sender sets `ssthresh` to roughly half of `FlightSize` (data sent but not yet ACKed), with a typical minimum of two SMSS. The sender retransmits the lost segment and enters **Fast Recovery**.

In the simplified Reno model:

1. Set `ssthresh = max(FlightSize / 2, 2 × SMSS)`.
2. Set `cwnd = ssthresh + 3 × SMSS` upon entering Fast Recovery to account for the three Duplicate ACKs indicating trailing segments have left the network and reached the receiver.
3. For each additional Duplicate ACK during recovery, Reno can inflate `cwnd` by one SMSS to keep transmitting data if permitted.
4. When an ACK confirms the lost data and exits Fast Recovery, `cwnd` is set back to `ssthresh` per Reno rules.

These numbers describe classic TCP Reno/NewReno. CUBIC, SACK-based recovery, and modern TCP stacks may adjust windows and recovery state differently. Do not use Reno formulas to deduce exact `cwnd` across every system.

### Reaction When RTO Expires

A timeout is generally viewed as a more severe loss signal because the sender received no advancing ACK over an entire RTO interval. In classic TCP Reno, the sender:

1. Updates `ssthresh` based on in-flight data, typically half of `FlightSize` but no lower than two SMSS.
2. Drops `cwnd` to the **Loss Window**, typically one SMSS per RFC 5681.
3. Retransmits the oldest unacknowledged segment.
4. Returns to Slow Start to ramp `cwnd` cautiously up to `ssthresh`, then transitions to Congestion Avoidance.
5. Applies exponential backoff if subsequent RTOs occur.

Thus, Fast Recovery preserves more sending capacity while recovering from fast-detected loss. RTO causes the sender to cut its window much harder because there was insufficient ACK feedback to show later packets were still reaching the receiver.

## 5. Comparing Timeout vs. Fast Detection Reactions

| Criterion | RTO timeout | Fast Retransmit / Fast Recovery |
|---|---|---|
| Signal | No ACK received before timer expires | Sequence of Duplicate ACKs, classically 3 |
| Timing | After estimated RTO duration | Potentially within an RTT/few ACKs when trailing data arrives |
| Favorable condition | Unacknowledged data exists, including tail loss | Trailing segments after gap reach receiver to generate duplicate ACKs |
| Action | Retransmit oldest unacknowledged data | Retransmit suspected lost segment |
| Classic congestion response | `cwnd` reduced to Loss Window, typically 1 SMSS | `ssthresh` reduced; enters Fast Recovery with `cwnd` above Loss Window |
| Performance impact | Can create long stalls and cautious restart | Usually recovers faster, keeping more data in flight |
| Limitations | Waits on timer; RTT estimator/backoff govern timing | Reordering can trigger Dup ACKs without loss; tail loss may lack enough Dup ACKs |

A timeout does not prove the data packet itself was lost. ACKs on the return path may be lost, delayed, or filtered; the sender can still hit RTO even if the receiver got the data. TCP cannot know for certain which packet vanished from a timer alone, so retransmission is the safe action to restore the byte stream.

## 6. SACK and Modern Loss Detection Mechanisms

Duplicate ACKs only indicate that the cumulative ACK cannot advance past the first missing byte. When multiple segments are lost, the sender needs to know which blocks the receiver already has to avoid unnecessary retransmissions.

**Selective Acknowledgment (SACK)** allows the receiver to report non-contiguous byte blocks already received beyond the cumulative ACK point. Both ends negotiate SACK Permitted in SYN segments. The sender uses SACK blocks to track received and missing ranges, recovering from multiple losses more efficiently.

**RACK (Recent ACKnowledgment)** detects data loss based on transmission timestamps and acknowledgments of newer packets, incorporating a reordering tolerance window. RACK can detect loss without waiting for three Duplicate ACKs.

**Tail Loss Probe (TLP)** sends a probe when unacknowledged data remains at the end of a burst with no trailing segments to generate Duplicate ACKs. The probe may retransmit the last segment or send suitable new data to trigger feedback giving RACK/SACK more information. If the probe yields no useful feedback, RTO remains the fallback.

```mermaid
flowchart TD
    A[Detect unacknowledged data] --> B{Newer packet ACKed?}
    B -->|Yes| C[Duplicate ACK / SACK / RACK evaluates gap]
    B -->|No| D{At end of burst?}
    D -->|Yes| E[TLP probe if supported]
    D -->|No or no feedback| F[Wait for RTO]
    E --> G{Useful feedback received?}
    G -->|Yes| C
    G -->|No| F
    C --> H[Select data to retransmit]
    F --> I[RTO retransmission]
    H --> J[Adjust congestion state]
    I --> J
```

Modern mechanisms do not eliminate RTO. They help detect loss earlier when duplicate ACKs or newer feedback provide sufficient evidence. RTO remains necessary when early signals do not appear or are insufficient for recovery.

## 7. Duplicate ACKs Can Result from Reordering, Not Loss

Out-of-order segments can generate Duplicate ACKs even when no packet was lost. For example, segment `[2000, 2500)` arrives before `[1500, 2000)`. The receiver is waiting for byte `1500`, so it sends ACK 1500. If the reordered segment arrives right afterward, the gap closes without needing a retransmission.

If the sender reacts too early to reordering, it may retransmit unnecessarily and reduce its congestion window. Classic Fast Retransmit uses a threshold of three Duplicate ACKs to reduce false reactions to brief reordering, though this threshold does not solve every reordering pattern.

RACK considers segment transmission times and ACKs of newer packets alongside a reordering window to avoid premature loss marking. SACK tells the sender which ranges have arrived. Even so, these mechanisms remain inferences from network signals; they are not absolute proof that a specific router dropped a packet.

## 8. Tail Loss Example and Why RTO/TLP Must Exist

Suppose the sender transmits the last three segments of a response:

| Segment | Byte range | Status |
|---|---|---|
| A | `[4000, 4500)` | Reaches receiver, ACK 4500 |
| B | `[4500, 5000)` | Reaches receiver, ACK 5000 |
| C | `[5000, 5500)` | Lost |

No segment arrives after C at the receiver. Consequently, the receiver has no new data beyond the gap to generate three Duplicate ACKs. The sender cannot use classic Fast Retransmit. If TLP is supported, the sender can send a probe ahead of RTO to elicit feedback; if no feedback arrives or the probe fails, RTO retransmits the unacknowledged segment.

This shows Fast Retransmit and RTO are not mutually exclusive alternatives. Fast Retransmit handles mid-burst losses well; TLP/RACK improve tail loss detection; RTO guarantees a recovery path when early signals do not operate.

## 9. Diagnosing Timeouts and Fast Loss Detection in Wireshark

To determine which recovery path TCP is taking, capture packets starting before the loss and retain both data and ACK directions. In Wireshark, these display filters are useful:

| Display filter | Purpose |
|---|---|
| `tcp.analysis.duplicate_ack` | Find duplicate ACKs identified by Wireshark |
| `tcp.analysis.fast_retransmission` | Find retransmissions identified as fast retransmissions |
| `tcp.analysis.retransmission` | Find segments identified as retransmissions |
| `tcp.analysis.out_of_order` | Find out-of-order segments |
| `tcp.options.sack_le` | Find SACK block edge info |
| `tcp.stream eq 0` | Scope to one specific TCP stream |

Not all Wireshark versions classify or label analysis events identically. `tcp.analysis.*` labels are Wireshark inferences, not flags in the TCP header. Inspect sequence numbers, ACK numbers, payload lengths, timestamps, and inter-packet gaps directly.

### Signs of Fast Retransmit

- A segment has an unacknowledged sequence range.
- The receiver sends multiple ACKs with the same ACK number while higher-sequence segments keep arriving.
- The sender retransmits the missing byte range before RTO expires.
- The ACK following the retransmission advances past the gap.

### Signs of RTO

- Data has been sent but remains unacknowledged.
- Insufficient new feedback arrives to trigger fast detection.
- After a wait consistent with the timer, the sender retransmits the unacknowledged segment.
- If ACKs still do not arrive, subsequent retransmissions may be spaced by exponential backoff.

Do not conclude RTO solely from the time gap between two packets without socket metrics or full context. A sender can retransmit for several reasons; a single-sided capture may miss ACKs or original packets.

## 10. Supporting Tools and Metrics

On Linux, capture a TCP stream for analysis:

```bash
sudo tcpdump -nn -i any -s 0 -w tcp-recovery.pcap 'host 198.51.100.20 and tcp port 443'
```

Replace the example endpoint with the actual address and port. `-s 0` captures full packets, `-w` saves the trace for Wireshark. Capture both directions whenever possible to distinguish data segment loss from ACK loss.

Socket details on Linux:

```bash
ss -ti
```

Depending on kernel and permissions, `ss -ti` can show RTT, RTO, retransmissions, congestion window, and other TCP metrics. This is useful for correlating timers with packet captures.

On Windows, view aggregate TCP statistics:

```powershell
Get-NetTCPStatistics
netstat -s -p tcp
```

Aggregate counters show host-wide retransmission trends but cannot isolate an individual connection. Use Wireshark/Npcap or an appropriate capture tool to follow a specific TCP stream.

## 11. Misconceptions to Avoid

**"RTO expiration proves the data packet was lost."** Incorrect. Either the data packet or the returning ACK could be lost, delayed, or filtered. RTO only shows the sender did not receive an ACK in time.

**"Fast Retransmit always happens after exactly three identical ACKs."** This is the common classic rule, but modern algorithms can use SACK, RACK, and other thresholds.

**"Timeout and Fast Retransmit shrink the congestion window identically."** Incorrect in classic TCP Reno. Fast Recovery keeps `cwnd` near `ssthresh` to continue controlled sending; RTO resets `cwnd` to the Loss Window and restarts cautiously.

**"Seeing no Duplicate ACKs means no packet loss occurred."** Incorrect. Loss at the tail of a burst typically lacks trailing segments to generate duplicate ACKs. That is why TLP and RTO remain necessary.

**"Duplicate ACKs always mean a packet was lost."** Incorrect. Reordering or duplicate packets can also generate duplicate ACKs. Check whether the missing segment arrives shortly after and whether the sender retransmits.

**"RTO is just a fixed constant."** Incorrect. RTO is computed from smoothed RTT and RTT variance, and can grow via exponential backoff on repeated timeouts.

## 12. Investigative Summary Workflow

When seeing a TCP stream slow down due to retransmissions, identify the first unacknowledged byte range and when the sender detected the issue. If the receiver sent multiple Duplicate ACKs or SACK blocks upon receiving data past the gap, examine Fast Retransmit, RACK, and Fast Recovery. If no early feedback arrived and the sender only retransmitted after a timeout interval, inspect the RTO estimator, RTT, RTTVAR, and exponential backoff.

Next, observe how the congestion window changes. Fast Recovery reactions and post-RTO reactions differ in classic TCP Reno; algorithms like CUBIC have their own specifics. Finally, compare dual-sided captures, socket metrics, and network state to distinguish data loss, ACK loss, reordering, and congestion.

Fast Retransmit helps TCP recover early when trailing data beyond a gap reaches the receiver. RTO ensures the sender still detects and retransmits data when insufficient ACKs or new feedback arrive, especially at the tail of a burst. SACK, RACK, and TLP add information or elicit feedback to shorten wait times, while congestion control adjusts `cwnd` to give the network time to recover.