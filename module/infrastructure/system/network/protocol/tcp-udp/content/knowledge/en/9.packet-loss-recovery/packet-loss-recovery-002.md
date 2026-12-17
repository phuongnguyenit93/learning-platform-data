# Retransmission on Timeout

TCP provides a reliable byte stream by tracking transmitted data and waiting for acknowledgments from the peer. If data is not acknowledged within the expected timeframe, TCP may conclude that the segment or its ACK was lost and **retransmit** the data. This mechanism is governed by the **Retransmission Timeout (RTO)**.

RTO enables TCP to continue operating when packets are lost without requiring the application to resend every byte itself. However, a timeout that is too short can trigger unnecessary retransmissions when the network is merely slow, while a timeout that is too long increases recovery time when a packet is genuinely lost. TCP therefore estimates the round-trip time (RTT), adapts RTO based on measured history, and increases the wait time exponentially after each consecutive timeout.

## 1. Why Does TCP Need a Retransmission Timeout?

When the sender transmits data, TCP records information about unacknowledged bytes. The receiver uses ACKs to indicate the next byte it expects. When the ACK advances, the sender knows a contiguous range of bytes has been received and can release the corresponding data from its send queue.

Packets can be lost at many points:

- Data segments lost on the path from sender to receiver.
- Return ACKs lost on the path back to the sender.
- Routers or firewalls dropping packets due to congestion, errors, or filtering policies.
- Temporary link disruptions or overloaded network devices.

The sender cannot directly know whether a packet was dropped or is merely delayed. TCP uses a timer to bound how long it waits for an ACK. When the timer expires while the oldest data remains unacknowledged, TCP retransmits that data.

```mermaid
sequenceDiagram
    participant A as TCP sender
    participant B as TCP receiver
    A->>B: Segment Seq=1001, Len=500
    Note over A: Waiting for ACK; RTO timer running
    B-xA: ACK=1501 lost
    Note over A: RTO expires
    A->>B: Retransmission Seq=1001, Len=500
    B->>A: ACK=1501
    Note over A: Data acknowledged
```

In this example, the receiver received the first segment and sent an ACK, but the ACK was lost. Unaware of this, the sender retransmits the same byte range. The receiver recognizes it already has these bytes, does not deliver duplicate data to the application, and sends its current ACK once more.

## 2. How Does RTO Track Unacknowledged Data?

TCP typically manages a retransmission timer for data awaiting acknowledgment. Conceptually:

1. When new data is transmitted and no suitable retransmission timer is currently running, TCP starts the timer.
2. When an ACK advances acknowledgment state, TCP updates unacknowledged data tracking. If outstanding data remains, the timer continues tracking the oldest unacknowledged data; if no outstanding data remains, the timer is stopped.
3. If RTO expires while unacknowledged data still remains, TCP retransmits the segment containing the oldest unacknowledged data.
4. TCP increases RTO for the next attempt using exponential backoff and continues waiting.

You should not picture TCP as necessarily starting an independent timer for every packet in flight. The traditional retransmission timer model tracks the oldest unacknowledged data; exact implementation details may vary across TCP stacks.

ACKs are typically cumulative. For example, if the sender transmitted bytes `1001` through `2500` and receives `ACK=1801`, the sender knows the receiver has contiguously received up through byte `1800`. Bytes starting from `1801` onward still require tracking. If the ACK does not advance, the sender cannot treat the newer data as acknowledged.

## 3. Measuring RTT and Estimating Timeout Duration

**Round-Trip Time (RTT)** is the time from when a packet is sent until the corresponding response is received. RTT varies with propagation delay, router queues, network load, and the actual path taken.

TCP should not use a single RTT measurement as a fixed timeout. Instead, it maintains smoothed estimates:

- **SRTT (Smoothed RTT):** a smoothed average RTT estimate.
- **RTTVAR (RTT Variation):** an estimate of RTT variance.
- **RTO:** the retransmission wait duration computed from SRTT and RTTVAR.

According to the algorithm described in RFC 6298, once the first RTT sample (R) is obtained, initialization can be performed as:

\[
SRTT = R
\]

\[
RTTVAR = R/2
\]

\[
RTO = SRTT + \max(G, 4 \times RTTVAR)
\]

Where (G) is the clock granularity used for the timer. For subsequent RTT samples (R'), values are updated using smoothing factors:

\[
RTTVAR = (1-\beta)RTTVAR + \beta |SRTT-R'|
\]

\[
SRTT = (1-\alpha)SRTT + \alpha R'
\]

Then RTO is recomputed:

\[
RTO = SRTT + \max(G, 4 \times RTTVAR)
\]

Commonly used values in the RFC algorithm are \(\alpha=1/8\) and \(\beta=1/4\). When updating RTTVAR, the previous SRTT must be used before updating SRTT. This estimator allows RTO to increase when RTT fluctuates and gradually decrease when the network stabilizes.

RFC 6298 recommends an initial RTO of 1 second and sets a minimum floor of 1 second for the standard algorithm described in the RFC. Operating systems and versions may use different algorithms or practical bounds; when diagnosing a specific machine, observe timers and packet captures rather than assuming every system shares identical values.

### Example RTO Calculation

Suppose the system currently has the estimates:

- `SRTT = 100 ms`
- `RTTVAR = 20 ms`
- `G = 1 ms`

Then:

\[
RTO = 100 + \max(1,4\times20)=180\text{ ms}
\]

This example illustrates the calculation from existing values. A stack enforcing a minimum RTO threshold may apply a floor higher than the computed result.

## 4. What Does TCP Do When RTO Expires?

When the timer expires, the sender treats the oldest unacknowledged data as needing retransmission. TCP resends the corresponding segment and applies backoff to the next RTO.

```mermaid
flowchart TD
    A[Sender has unacknowledged data] --> B[Monitor retransmission timer]
    B --> C{ACK advances before timeout?}
    C -->|Yes| D[Update outstanding data and RTT if sample is valid]
    D --> E{Unacknowledged data remains?}
    E -->|Yes| B
    E -->|No| F[Stop retransmission timer]
    C -->|No| G[RTO expires]
    G --> H[Retransmit oldest unacknowledged data]
    H --> I[Increase RTO via exponential backoff]
    I --> B
```

For example, the sender sends segment `Seq=1001, Len=500`. If `ACK 1501` does not arrive before RTO, it retransmits the same byte range `1001–1500`. If still no ACK arrives, the next timeout typically waits longer before retransmitting again.

TCP does not create new bytes when retransmitting. It resends the same data within the same sequence space. The receiver uses sequence numbers to detect duplicate bytes and delivers an ordered byte stream to the application only once.

## 5. Exponential Backoff: Increasing Wait Time After Timeouts

If the network is congested or a link is disrupted, repeatedly retransmitting with the same short RTO can worsen the situation. TCP therefore increases the wait duration exponentially after each timeout-triggered retransmission.

Simple model:

\[
RTO_{n+1}=2\times RTO_n
\]

Example with an initial RTO of 1 second:

| Wait Interval | Illustrative RTO |
| ---: | ---: |
| Before first timeout | 1 second |
| After first timeout | 2 seconds |
| After second timeout | 4 seconds |
| After third timeout | 8 seconds |
| After fourth timeout | 16 seconds |

This illustrates backoff rather than a fixed schedule across all operating systems. Actual RTO is also subject to maximum caps, retry limits, and TCP stack policies. Once valid ACKs resume, TCP updates state and fresh RTT samples can help compute RTO for subsequent data.

## 6. Karn's Algorithm and Ambiguous RTT Samples

A problem arises when a segment is retransmitted: if an ACK later arrives, the sender does not know whether that ACK acknowledges the original transmission or the retransmission. Consequently, it cannot accurately compute RTT from either send timestamp.

**Karn's algorithm** resolves this ambiguity by not taking RTT samples from retransmitted segments, unless another mechanism can unambiguously identify which transmission is being ACKed. TCP timestamps can help measure RTT accurately in appropriate cases.

Example:

1. Sender transmits a segment at `t=0`.
2. No ACK arrives, so it retransmits at `t=1`.
3. An ACK arrives at `t=1.2`.

The ACK could be a delayed response to the `t=0` transmission, or a response to the `t=1` retransmission. It is impossible to be certain whether the RTT is `1.2` seconds or `0.2` seconds. Sampling the wrong value would skew SRTT and RTO. Karn's algorithm avoids using such ambiguous samples and applies backoff to RTO.

## 7. Timeout Retransmission vs. Fast Retransmit

TCP can detect data loss before RTO expires. Two mechanisms should be distinguished:

| Mechanism | Trigger Signal | Typical Timing | Action |
| --- | --- | --- | --- |
| RTO retransmission | No advancing ACK received within the RTO duration | Upon timer expiration | Retransmit oldest unacknowledged data; apply backoff |
| Fast retransmit | Sufficient duplicate ACKs received for the same missing point; classic algorithm uses a threshold of three duplicate ACKs | Can occur before RTO | Retransmit suspected lost segment without waiting for timeout |

Fast retransmit enables rapid recovery when the sender still receives repeated ACKs from later arriving segments. If the entire path goes silent or return ACKs are lost, the sender may not receive enough duplicate ACKs and must wait for RTO.

After detecting packet loss, congestion control also adjusts the sending rate. Loss detected via RTO is generally treated as a more severe signal than duplicate ACKs alone; TCP typically reduces the congestion window aggressively and returns to a conservative sending phase. Exact details depend on the active congestion control algorithm.

## 8. ACK Loss and Retransmission Do Not Necessarily Deliver Duplicate Data to Applications

Suppose the receiver receives the initial segment completely, but the ACK is lost. The sender retransmits the same sequence range. The receiver sees those bytes are already in the receive stream and does not deliver them a second time to the application. The receiver simply sends its current ACK indicating the next byte needed.

This is why a TCP-layer retransmission does not mean the application receives duplicate data. However, if the connection resets and the application itself resends the entire request over a new connection, the application layer may process the request twice unless deduplication is implemented. Critical transactions should use request IDs, idempotency keys, or appropriate business-level confirmation mechanisms.

## 9. Analyzing Timeout Retransmissions with Wireshark

When opening a capture, select the relevant TCP stream and inspect sequence numbers, ACKs, and time deltas between packets.

Useful display filters:

```text
# Retransmissions identified by Wireshark
tcp.analysis.retransmission

# Fast retransmissions
tcp.analysis.fast_retransmission

# Duplicate ACKs
tcp.analysis.duplicate_ack

# A specific TCP stream
tcp.stream eq 0
```

In packet details, pay attention to:

- Two packets with the same sequence range and payload length may indicate a retransmission.
- A time gap before a repeated packet can indicate the sender waited for a timeout.
- Does the ACK advance after the retransmission?
- Did the receiver send duplicate ACKs prior to the retransmission?
- Are there SACK blocks showing the receiver already received segments beyond the missing byte range?
- After a timeout, is there an observable change in sending cadence or window size?

Wireshark may label packets as `TCP Retransmission`, `TCP Fast Retransmission`, `TCP Spurious Retransmission`, or attach other analysis warnings. This analysis is based solely on the packets the tool sees in the capture; if the capture is one-sided or started mid-session, labels may not reflect all network events accurately.

## 10. Capturing Packets and Inspecting State with System Tools

On Linux, use `tcpdump` to record traffic for a specific stream or port:

```bash
# Capture TCP to or from port 443
sudo tcpdump -nn -i any 'tcp port 443' -w tcp-443.pcap

# View TCP connections and timers if provided by the kernel
ss -tino
```

Open `tcp-443.pcap` in Wireshark and filter for retransmissions. When comparing with `ss`, match the exact local and remote addresses/ports, as a host may have multiple connections to the same service.

On Windows, you can use Wireshark to capture directly or `netstat -ano` to view endpoints and PIDs. Capture tools should be run at both ends if you need to determine whether packets are dropped before reaching the receiver or ACKs are lost on the return path.

## 11. Common Causes and Investigation Steps

| Symptom | Possible Cause | What to Check |
| --- | --- | --- |
| Retransmission after a long wait | Segment or ACK lost; link disrupted | Dual-end captures, routing, interface errors, firewalls, and link state |
| Multiple consecutive retransmissions with growing wait intervals | Sustained network packet loss or unresponsive peer | RTO/backoff, RTT, destination host state, and congestion |
| Sender retransmits even though receiver already received data | Return-path ACK lost or capture missed ACK | Capture at receiver, check return path and ACLs |
| Duplicate ACKs observed prior to retransmission | Possible segment loss or out-of-order delivery | Sequence ranges, SACK, and fast retransmit |
| Wireshark flags spurious retransmission | Delayed ACK, reordered packets, or missing packets in capture | Compare timestamps, dual-end captures, and actual ACKs |
| Application times out before TCP RTO expires | Application-layer timeout shorter than TCP recovery time | Compare application deadlines with retransmission timestamps and socket errors |

Diagnostic workflow:

1. Identify the flow by IP/port pair and `tcp.stream`.
2. Locate the first segment whose sequence range remains unacknowledged.
3. Determine whether duplicate ACKs/SACKs occurred before the timeout.
4. Measure the time delta from transmission to retransmission; compare against observed RTO.
5. Check whether the ACK arrived at the receiver or sender in the other capture point.
6. Verify whether subsequent timeouts show backoff and congestion responses.
7. Correlate with application logs to see when the application timed out, retried, or closed the socket.

## 12. Key Takeaways

- TCP retransmits data when no appropriate ACK arrives before RTO expires.
- RTO is calculated from SRTT and RTTVAR, reflecting RTT and path variance.
- After a timeout, TCP retransmits the oldest unacknowledged data and typically increases RTO via exponential backoff.
- Karn's algorithm avoids taking ambiguous RTT samples from retransmitted segments.
- Fast retransmit relies on duplicate ACKs and can recover before RTO; timeout retransmission applies when ACKs do not arrive in time.
- ACK loss can cause the sender to resend data the receiver already has; TCP discards duplicate bytes before delivering to the application.
- RTO retransmissions impact congestion control and typically cause TCP to reduce its sending rate.
- When diagnosing, combine sequence/ACK numbers, RTT, retransmission intervals, duplicate ACKs, SACK, dual-end captures, and application logs.
