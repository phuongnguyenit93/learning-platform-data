# RTT, Retransmission Timeout, and Timers

When transmitting data over a network, the sender cannot assume every packet will arrive immediately. Packets can be delayed in queues, lost in transit, or have their returning ACKs delayed. TCP must decide when to resend unacknowledged data. If it waits too long, the connection recovers slowly; if it waits too briefly, TCP may retransmit a segment still on its way to the destination, increasing network load.

Three closely related concepts are **RTT (Round-Trip Time)**, **RTO (Retransmission Timeout)**, and **timers**. RTT is the measured duration from sending a segment until receiving its corresponding ACK. RTO is the duration TCP estimates it should wait before treating an unacknowledged segment as likely lost and retransmitting it. A timer is the mechanism tracking that wait period inside the TCP stack.

TCP does not simply use the most recent RTT as the RTO. Following the estimation method in RFC 6298, TCP maintains a smoothed average RTT (SRTT) and RTT variation (RTTVAR), then calculates RTO from both. When a timeout occurs, TCP doubles RTO (exponential backoff) to reduce retransmission rate under potentially congested network conditions.

This lesson belongs to the **TCP and UDP** chapter in the computer science system foundations track. Learners will measure RTT, compute SRTT/RTTVAR/RTO, follow the retransmission timer lifecycle, understand Karn's algorithm and exponential backoff, distinguish RTO from fast retransmit and other TCP timers, and observe connection states with Linux tools.

## 1. How Do RTT, RTO, and Timers Differ?

| Concept | Meaning | Question Answered |
|---|---|---|
| RTT | Round-trip time measured from sender until ACK returns | How long did one send and acknowledgment take? |
| SRTT | Smoothed average RTT estimate | What is the typical recent RTT level? |
| RTTVAR | Estimated RTT fluctuation | How much does RTT vary? |
| RTO | Wait interval before retransmitting | How long without an ACK before treating as packet loss? |
| Retransmission timer | Timer tracking unACKed TCP data | When does the timer expire? |

RTT is a measurement; RTO is a timeout decision based on that measurement and its variance. RTO is usually larger than RTT because it must leave a safety margin for jitter and abnormal delays.

For example, if measured RTT is around 100 ms, RTO does not necessarily equal 100 ms. If RTT fluctuates heavily or the timer has coarse granularity, RTO can be considerably larger. The goal is to balance loss recovery speed against avoiding premature retransmissions.

## 2. How Does an RTT Measurement Happen?

The TCP sender transmits a segment containing new data and records the send timestamp. Upon receiving the ACK confirming the corresponding bytes, the sender can compute one RTT sample from the time difference.

~~~mermaid
sequenceDiagram
    participant A as TCP sender
    participant N as Network
    participant B as TCP receiver
    A->>N: Segment containing data
    N->>B: Deliver segment
    B->>N: ACK confirming bytes
    N->>A: Deliver ACK
    Note over A: RTT sample = ACK receipt time - send time
~~~

The RTT sample is measured at the sender. It includes multiple components: transmission time on links, queuing time at routers/switches, processing time at the receiver, ACK return time, and other factors. RTT does not necessarily equal twice the one-way delay because paths and loads in the two directions can be asymmetric.

## 3. What Causes RTT to Change?

RTT is not a constant. Common causes include:

- Geographic distance and hop count along the path.
- Link transmission speed and segment size.
- Queuing delay at routers, switches, modems, or end hosts.
- Link utilization and competing traffic flows.
- Operating system scheduling delay and endpoint processing time.
- Delayed ACK at the TCP receiver.
- Wi-Fi retransmissions or link-layer frame retries.
- Route changes or asymmetric paths.

An idle LAN connection may have a low, stable RTT. When the path gets busy, queuing delay can raise and fluctuate RTT. TCP must adapt to those changes instead of applying one fixed timeout for every network.

## 4. Why Not Use the Latest RTT Sample Directly as RTO?

Suppose recent RTT samples are 40 ms, 45 ms, 42 ms, 180 ms, and then 43 ms. If RTO always equaled the latest sample, after the 180 ms sample the timeout could be set too long; after the 43 ms sample the timeout could become too short if the path is still fluctuating.

A single RTT sample can also be skewed by:

- A transient network queue.
- A delayed ACK.
- Busy receiver CPU.
- A recent route change.
- Measurement noise or timer resolution.

TCP uses a smoothing filter to capture the RTT trend while simultaneously tracking variation. Consequently, RTO does not overreact to a single sample yet still grows when RTT fluctuates.

## 5. SRTT — Smoothed Round-Trip Time

**SRTT (Smoothed Round-Trip Time)** is an RTT estimate updated from new samples. It uses an exponentially weighted moving average (EWMA), where newer samples have influence while history is retained.

When a prior SRTT already exists:

\[
SRTT_{\text{new}}=(1-\alpha)\times SRTT_{\text{old}}+\alpha\times R
\]

Where:

- \(R\) is the new RTT sample.
- \(\alpha\) is the smoothing factor; RFC 6298 uses \(\alpha=1/8\).
- Old SRTT carries weight \(7/8\), and the new sample carries weight \(1/8\).

Thus SRTT does not jump immediately to the new sample. If RTT spikes suddenly, SRTT rises gradually; if RTT drops, SRTT also decreases gradually.

## 6. RTTVAR — RTT Variation

**RTTVAR (RTT Variation)** estimates the difference between a new RTT sample and SRTT. The larger the value, the more RTT fluctuates and the larger the safety margin RTO needs.

Given a new sample \(R\), the update formula is:

\[
RTTVAR_{\text{new}}=(1-\beta)\times RTTVAR_{\text{old}}+
\beta\times |SRTT_{\text{old}}-R|
\]

RFC 6298 uses \(\beta=1/4\). Note that RTTVAR is updated using the **old SRTT**, before updating SRTT with the new sample. Using the new SRTT inside the absolute value produces a different result.

RTTVAR is not statistical variance in the sense of dividing by sample count; it is a variation estimator used inside the RTO algorithm.

## 7. RTO Calculation Formula per RFC 6298

Once SRTT and RTTVAR are obtained:

\[
\boxed{RTO=SRTT+\max(G,4\times RTTVAR)}
\]

Where \(G\) is the granularity of the clock/timer used to measure and trigger timeouts. The \(4\times RTTVAR\) term adds a margin proportional to fluctuation; \(\max(G,\ldots)\) ensures the margin is not smaller than timer granularity.

If RTT is very stable, RTTVAR is small and the margin may be dominated by G. If RTT fluctuates widely, a large RTTVAR increases RTO.

~~~mermaid
flowchart TD
    SAMPLE["New RTT sample"] --> SR["Update SRTT"]
    SAMPLE --> VAR["Update RTTVAR using old SRTT"]
    SR --> RTO["RTO = SRTT + max(G, 4 × RTTVAR)"]
    VAR --> RTO
    RTO --> FLOOR["Apply minimum bound per RFC"]
    FLOOR --> TIMER["Start / reset retransmission timer"]
~~~

## 8. Initializing Estimators with the First RTT Sample

When no previous RTT sample exists, TCP initializes:

\[
SRTT=R
\]

\[
RTTVAR=R/2
\]

Then:

\[
RTO=SRTT+\max(G,4\times RTTVAR)
\]

For example, if the first sample is 600 ms:

\[
SRTT=600\text{ ms},\quad RTTVAR=300\text{ ms}
\]

If \(G=1\) ms:

\[
RTO=600+\max(1,1200)=1800\text{ ms}
\]

A connection's initial RTO before any RTT sample is recommended by RFC 6298 to be set to 1 second. Once a sample is available, RTO is computed from the estimators and applicable bounds.

## 9. Example Updating SRTT, RTTVAR, and RTO

Suppose the first RTT sample is 600 ms and the second sample is 700 ms. Use \(\alpha=1/8\), \(\beta=1/4\), \(G=1\) ms.

**After the first sample:**

\[
SRTT_1=600\text{ ms}
\]

\[
RTTVAR_1=600/2=300\text{ ms}
\]

\[
RTO_1=600+\max(1,4\times300)=1800\text{ ms}
\]

**After the second sample \(R=700\) ms:**

First update RTTVAR using the old SRTT:

\[
RTTVAR_2=0.75\times300+0.25\times|600-700|
=250\text{ ms}
\]

Then update SRTT:

\[
SRTT_2=0.875\times600+0.125\times700
=612.5\text{ ms}
\]

New RTO:

\[
RTO_2=612.5+\max(1,4\times250)
=1612.5\text{ ms}
\]

The RTT sample rose from 600 to 700 ms, yet SRTT increased only to 612.5 ms. RTTVAR fell from 300 to 250 ms because the new sample was not excessively far from the old SRTT. RTO reflects both the RTT level and its variability.

## 10. Minimum and Maximum Bounds for RTO

RFC 6298 provides recommendations to prevent RTO from being too small or too large:

- Before obtaining an RTT sample, the initial RTO is recommended to be 1 second.
- When calculating RTO, if the result is less than 1 second, it SHOULD be rounded up to 1 second.
- TCP may apply an upper bound; the RFC recommends the maximum value should not exceed 60 seconds.

These bounds are guidelines for TCP RTO per RFC 6298; operating systems and TCP versions may have specific implementation details or additional mechanisms. Do not assume every socket's RTO is always exactly 1 second: RTO can exceed 1 second when RTT and RTTVAR are large enough, or after backoff following timeouts.

## 11. Which Data Does the Retransmission Timer Track?

TCP provides a reliable byte stream. The sender keeps data sent but not yet ACKed in a retransmission buffer. TCP's timer normally tracks the oldest outstanding data, i.e., the first unacknowledged byte/segment.

~~~mermaid
flowchart LR
    APP["App writes bytes"] --> SEND["TCP sends segments"]
    SEND --> FLIGHT["Outstanding data"]
    FLIGHT --> ACK{"New ACK confirms data?"}
    ACK -->|"Yes, unACKed data remains"| RESTART["Reset timer for oldest remaining unACKed data"]
    ACK -->|"All data ACKed"| STOP["Stop retransmission timer"]
    ACK -->|"No ACK before deadline"| EXPIRE["RTO expires"]
    EXPIRE --> RETX["Retransmit oldest unACKed segment"]
~~~

TCP uses cumulative ACKs: the ACK number typically indicates the next byte the receiver expects. As the ACK advances, a range of bytes is confirmed and no longer needs retransmission. If outstanding data remains, the timer continues tracking the unacknowledged portion.

## 12. Retransmission Timer Lifecycle

According to the timer model in RFC 6298, this can be summarized as:

1. When the sender transmits new data and the retransmission timer is not running, start the timer for the outstanding data.
2. When an ACK confirms new data and no outstanding data remains, stop the timer.
3. If outstanding data remains, restart the timer to track the oldest unacknowledged data.
4. If the timer expires, retransmit the oldest unACKed segment.
5. After timeout, double RTO via exponential backoff and restart the timer.

Duplicate ACKs do not confirm new bytes and are not treated like advancing ACKs. Mechanisms such as fast retransmit can handle packet loss before RTO expires.

## 13. What Does TCP Do When RTO Expires?

When the retransmission timer expires:

- The sender assumes the oldest unacknowledged segment may have been lost.
- The sender retransmits the corresponding data.
- RTO is doubled so the next wait interval is longer.
- The timer is restarted for the outstanding data.
- TCP applies a congestion control response appropriate for a timeout.

A timeout does not prove with certainty that the segment was lost. The ACK may merely be delayed or lost on the return path. TCP chooses to retransmit because it has waited longer than an acceptable expected bound.

## 14. Exponential Backoff

If retransmitting still yields no ACK, repeatedly retransmitting at the same short interval can worsen a congested network. TCP therefore doubles RTO after each consecutive timeout:

\[
RTO_{\text{next}}=\min(2\times RTO_{\text{current}},RTO_{\max})
\]

Example with an initial RTO of 1 second and assuming a 60-second ceiling:

| Wait Attempt | RTO |
|---|---:|
| Initial | 1 second |
| First timeout | 2 seconds |
| Second timeout | 4 seconds |
| Third timeout | 8 seconds |
| Fourth timeout | 16 seconds |
| Fifth timeout | 32 seconds |
| Subsequent | 60 seconds if 60s ceiling applies |

~~~mermaid
flowchart TD
    T1["RTO = 1 s"] -->|"Timeout"| T2["RTO = 2 s"]
    T2 -->|"Timeout"| T3["RTO = 4 s"]
    T3 -->|"Timeout"| T4["RTO = 8 s"]
    T4 -->|"Timeout"| T5["RTO = 16 s"]
    T5 -->|"Timeout"| T6["RTO keeps growing up to limit"]
~~~

Exponential backoff reduces retransmission frequency when the path is unresponsive. When a valid new RTT sample becomes available, TCP can recompute RTO from SRTT and RTTVAR; it should not immediately clear backoff effects upon receiving an ACK that cannot serve as a valid RTT sample.

## 15. Karn's Algorithm and Ambiguous RTT Samples

Suppose the sender transmits segment X, receives no ACK before RTO, and retransmits X. Then an ACK for X arrives. This ACK could be a response to:

- The delayed first transmission.
- The newly arrived retransmission.

The sender does not know which transmission the ACK corresponds to. Taking the elapsed time from either the first send or the retransmission as an RTT sample can distort the measurement.

**Karn's algorithm** specifies not taking RTT samples from retransmitted segments when it is ambiguous which transmission the ACK acknowledges. This prevents corrupting SRTT and RTO.

~~~mermaid
sequenceDiagram
    participant S as Sender
    participant R as Receiver
    S->>R: Segment X (attempt 1)
    Note over S: No ACK before RTO
    S->>R: Retransmit X (attempt 2)
    R-->>S: ACK for X
    Note over S: Unclear if ACK confirms attempt 1 or attempt 2
    Note over S: Discard ambiguous RTT sample per Karn
~~~

Karn's algorithm is especially critical after a retransmission timeout. If ambiguous samples enter the estimator, RTO can be miscalculated and trigger unnecessary retransmissions.

## 16. TCP Timestamps and Measuring RTT After Retransmission

The TCP Timestamp option (described in RFC 7323) can help identify which transmission an ACK corresponds to via the echoed timestamp. When timestamp information eliminates the ambiguity, the sender can take RTT samples even for retransmitted segments.

Not all TCP connections enable timestamps. Without information distinguishing transmissions, Karn's rule must still be followed and ambiguous samples discarded.

TCP timestamps also serve to support PAWS (Protection Against Wrapped Sequence numbers); measuring RTT is another use of the timestamp option.

## 17. RTO and Fast Retransmit Differ

TCP can detect a lost segment before the retransmission timer expires:

- **Fast retransmit:** the sender receives enough duplicate ACKs indicating the receiver is missing a byte range while still receiving subsequent data. Traditional implementations typically use a three-duplicate-ACK threshold.
- **RTO retransmission:** the timer expires because no advancing ACK arrived within the wait interval.

| Criterion | Fast Retransmit | RTO |
|---|---|---|
| Signal | Duplicate ACKs or SACK/loss detection info | Timer expiration |
| Timing | Can be earlier than RTO | After wait interval expires |
| Reaction | Retransmits suspected lost segment and enters congestion recovery | Retransmits oldest unACKed data and backs off RTO |
| Weakness | Can be affected by packet reordering | Slow recovery if RTO is long |

~~~mermaid
flowchart TD
    LOSS["Segment lost"] --> DUP["Later segments reach receiver"]
    DUP --> ACKS["Receiver sends duplicate ACK / SACK"]
    ACKS --> FAST{"Sufficient early detection signal?"}
    FAST -->|"Yes"| FR["Fast retransmit"]
    FAST -->|"No"| TIMER["Wait on retransmission timer"]
    TIMER --> RTO["RTO expires and retransmits"]
~~~

Fast retransmit and RTO complement each other. If multiple segments are lost or insufficient subsequent data exists to trigger duplicate ACKs, RTO remains the fallback recovery mechanism.

## 18. Packet Reordering Can Cause Spurious Retransmissions

The network may deliver segments to the receiver out of send order. The receiver gets later segments while still waiting for missing bytes, so it sends duplicate ACKs. The sender may mistake reordering for loss and retransmit prematurely.

Mechanisms such as SACK (Selective Acknowledgment) let the receiver clearly report blocks of data received out of order. TCP loss recovery can use SACK to decide which segments need retransmission. Even so, reordering remains a challenge for loss detection.

RTO is computed conservatively enough to avoid overreacting to brief delays, yet an overly long RTO slows recovery when packets are genuinely lost.

## 19. How Do Delayed ACKs Affect RTT?

A TCP receiver may delay an ACK briefly to reduce ACK count or piggyback ACKs onto reverse-direction data. Delayed ACKs cause the sender's RTT sample to include the time the receiver waited before sending the ACK.

A delayed ACK does not mean the ACK was lost. The sender must account for this behavior in its RTT estimator. Certain interactions between delayed ACKs and sending algorithms can increase latency, especially with low-volume or small request/response workloads.

## 20. RTO and Congestion Control

A timeout is a strong signal that the network may be congested or disconnected. If the sender kept retransmitting at its previous rate, queues and losses could escalate.

TCP therefore pairs RTO with congestion control:

- Reduces sending rate or congestion window per the active algorithm.
- Retransmits unacknowledged data.
- Applies exponential backoff to the timer.
- Ramps rate back up cautiously when new ACKs indicate data is getting through.

RTO is not just a "retry clock." It is part of reliability and network load control. The exact congestion window update depends on the TCP algorithm and OS version; do not apply one fixed number to all modern implementations.

## 21. Distinguishing the Retransmission Timer from Other TCP Timers

TCP has multiple timers serving different purposes:

| Timer | Purpose |
|---|---|
| Retransmission timer (RTO) | Detects sent data that has not yet been ACKed |
| Persist timer / zero-window probing | Probes when the receiver advertises a receive window of 0 |
| Keepalive timer | Checks peer on an idle connection if application enables keepalive |
| TIME-WAIT timer | Holds TIME-WAIT state to handle old segments and close cleanly |
| Delayed ACK timer | Caps how long the receiver delays an ACK |

Do not use RTO to explain every socket wait. For instance, if the receiver advertises window 0, the sender cannot send new data even though the network is working; the persist mechanism probes for the window reopening. This is not a lost ACK for outstanding segments.

## 22. Socket Timeouts and Application Deadlines Are Not TCP RTO

Applications can set timeouts on socket read/write operations or set deadlines for an entire request. These serve different purposes from RTO:

- TCP RTO controls when data is retransmitted at the TCP layer.
- SO_RCVTIMEO/SO_SNDTIMEO can limit how long certain blocking socket calls wait for I/O.
- poll/select/epoll timeouts limit how long to wait for readiness events.
- Application deadlines limit total time the application allows for a request to complete.

A request can hit an application deadline even if TCP has not retransmitted once. Conversely, TCP can retransmit several times while the application is still waiting. Applications should propagate deadlines across layers and avoid letting each retry reset a full timeout from scratch.

## 23. Timers in the Operating System

A timer is a mechanism asking the kernel to wake up or run an action when an interval or deadline arrives. In practice, timers usually do not guarantee a callback runs at the exact requested instant:

- Clocks have finite resolution.
- The kernel may coalesce timers to save power.
- The CPU may be busy or under heavy load.
- The scheduler may run the thread only after the timer expires.
- Timer interrupts and softirq processing may be delayed.

Thus, a timeout is a threshold for action, not a hard real-time guarantee. A timer set for 100 ms may be processed later than 100 ms under system load.

## 24. Monotonic Clock vs. Wall Clock

When measuring elapsed time or computing deadlines, use a monotonic clock. The wall clock can jump due to NTP synchronization, manual time changes, or timezone adjustments.

| Clock Type | Characteristics | When to Use |
|---|---|---|
| Wall clock / realtime | Represents calendar date and time; can jump | Logging event timestamps |
| Monotonic clock | Increases monotonically, unaffected by calendar adjustments | Measuring durations, timeouts, and deadlines |
| CPU time clock | Measures CPU time consumed by process/thread | Analyzing CPU time usage |

For a 5-second timeout, compute an absolute deadline using the monotonic clock and on each wakeup compute remaining time. This avoids restarting a fresh 5-second timeout on every EINTR or event loop wakeup, which would cause total wait time to exceed expectations.

## 25. Timer Granularity and Scheduling Jitter

Timer granularity is the time resolution the system uses to manage timeouts. A system with high-resolution timers can manage deadlines finer than a traditional tick, yet actual execution time still experiences scheduling jitter.

Factors include:

- Kernel configuration and timer implementation.
- Timer interrupt frequency or high-resolution timer usage.
- CPU idle states and wakeup latency.
- System load, interrupts, and softirqs.
- How runtimes or event loops coalesce multiple timers.

High resolution does not guarantee callbacks always run right on schedule. In network measurement, separate actual RTT, ACK processing delay, and endpoint clock/timer inaccuracies.

## 26. Timer Cancellation and Races Between ACKs and Timeouts

An ACK can arrive almost simultaneously with retransmission timer expiration. The kernel must coordinate ACK handling and timers so it neither retransmits already-acknowledged data nor corrupts retransmission state.

Conceptually:

1. The ACK advances and confirms outstanding data.
2. The kernel updates send state and adjusts/cancels the corresponding timer.
3. If the timeout callback is already running, the kernel must recheck outstanding data state before retransmitting.

A timer should not be imagined as an independent thread blindly resending data without checking connection state. Timer handling and ACK processing are synchronized inside the TCP stack.

## 27. UDP Has No Built-In Retransmission Timer

UDP provides connectionless datagrams with no delivery, ordering, or deduplication guarantees. Basic UDP has no protocol-layer ACKs or RTO.

If an application needs reliability over UDP, the application or an upper-layer protocol must design:

- Sequence numbers or request IDs.
- ACKs or confirmation responses.
- Timeouts waiting for responses.
- Retransmission rules.
- Exponential backoff and jitter.
- Maximum retry counts and overall deadlines.
- Duplicate detection to avoid executing side effects twice.
- Congestion control suited to the path.

~~~mermaid
sequenceDiagram
    participant A as UDP application A
    participant N as IP network
    participant B as UDP application B
    A->>N: Datagram + request ID
    N->>B: Datagram
    B->>N: ACK / response
    N--xA: ACK lost
    Note over A: Application-layer timeout
    A->>N: Retransmit with same request ID
    N->>B: Duplicate datagram
    Note over B: Check request ID to avoid second side effect
    B->>N: Resend response
~~~

If an application sends one-way UDP without replies, it has no ACK-style RTT samples to compute RTO. Timeouts only have meaning if the application protocol defines the response event being awaited.

## 28. Designing Retries Over UDP and at the Application Layer

A retry strategy should specify:

1. Initial timeout.
2. Backoff factor, typically exponential.
3. Random jitter so many clients do not retry in lockstep.
4. Maximum retry count or total deadline.
5. Stable request ID so the server recognizes retried duplicates.
6. Handling late responses arriving after the client timed out.
7. Congestion control and send rate limits.

Illustrative policy example:

~~~text
timeout = 500 ms
for attempt in 1..4:
    send(request_id, payload)
    wait for response until deadline
    if response arrives:
        return success
    timeout = min(timeout * 2, 4000 ms)
    add random jitter
return timeout_error
~~~

Do not copy TCP RTO verbatim for every UDP application. Applications should pick timeouts aligned with SLAs, expected RTT, variance, server load, and operation semantics.

## 29. Idempotency and Duplicate Requests

When a client times out, it does not know whether the server never received the request, received it but has not processed it, or finished processing while the response was lost. Resending the request can trigger duplicate side effects.

Ways to mitigate the risk:

- Use unique request IDs and store processing results keyed by ID.
- Design operations to be idempotent when possible.
- Have the server check for duplicate IDs before performing side effects.
- Keep deduplication records for an appropriate retention period.
- Define clearly how clients handle late responses.

A timeout does not mean the server-side operation failed. This is vital in payments, order creation, email sending, and data updates.

## 30. QUIC and PTO Are Not TCP RTO

QUIC runs over UDP yet provides ACKs, loss detection, and congestion control at the protocol layer. QUIC uses concepts like an RTT estimator and Probe Timeout (PTO). PTO is used to send probes when ACKs have not arrived within expected time; it follows its own rules and should not simply be called TCP RTO.

This illustrates that UDP has no built-in reliability, yet protocols running on UDP can build reliability themselves. Distinguish:

- Basic UDP datagrams: no ACKs or retransmission.
- TCP: ACKs, retransmission timer, and RTO per TCP.
- QUIC: ACKs, loss detection, and PTO per QUIC.
- Custom application over UDP: timeout/retry defined by the application.

## 31. Observing RTT and RTO on Linux

On Linux, the ss command can display internal TCP info for active connections:

~~~bash
ss -ti
ss -tin dst 192.0.2.10
~~~

Depending on the kernel and iproute2 version, the TCP info section may display:

- rtt: current estimated RTT and variance.
- rto: current retransmission timeout.
- retrans: retransmission counts or reported retransmission state.
- cwnd: congestion window.
- pacing_rate or delivery_rate on supporting kernels.

192.0.2.10 is a documentation address; replace with the actual peer. Some fields appear only when matching connections exist or when the kernel exposes that info.

Packets can be observed with:

~~~bash
sudo tcpdump -i any -nn 'tcp port 443'
~~~

In the capture, examine sequence numbers, ACK numbers, when the same segment is resent, and the intervals between transmissions. Packet captures show on-the-wire behavior; they do not necessarily expose the kernel's internal SRTT/RTTVAR values directly.

System-wide counters can be checked with:

~~~bash
nstat -az | grep -i retrans
~~~

These are aggregated system-level counters, and field names depend on the kernel. Do not use a global counter alone to conclude a specific connection is retransmitting.

## 32. Lab Exercise: Observing Retransmissions

On a Linux machine in a lab environment:

1. Start a sufficiently long TCP transfer between two processes or two machines.
2. Use ss -ti to observe RTT, RTO, and retransmission state while the connection is active.
3. Use tcpdump to inspect sequence/ACK numbers and retransmit timing.
4. Compare an idle network against controlled background load.
5. Record observed RTT samples, displayed RTO, and retransmission counts.
6. Explain why RTO does not necessarily equal RTT and why a timeout can cause RTO to grow.

If simulating delay/loss with netem, use dedicated network namespaces and virtual interfaces for the lab. Do not apply qdisc changes to an active network interface used for work or remote access; changes on a live interface can drop your connection.

### Analysis Questions

1. Why is a single RTT sample insufficient to pick a stable RTO?
2. Why is RTTVAR updated with the old SRTT before updating SRTT?
3. When retransmission occurs, why does Karn's algorithm discard the RTT sample?
4. Why does exponential backoff help a network recover during congestion?
5. How does fast retransmit differ from RTO retransmission in detection signal?
6. Why can delayed ACKs make RTT samples larger?
7. Why can an application deadline expire before TCP RTO?
8. What components does UDP need if the application wants reliable retries?

## 33. Common Misconceptions

1. **RTT equals twice the one-way delay:** forward and return paths and loads may be asymmetric.
2. **RTO equals the latest RTT:** RTO also depends on SRTT, RTTVAR, timer resolution, and bounds.
3. **RTTVAR is standard statistical variance:** it is a variation estimator defined for the RTO algorithm.
4. **RTTVAR uses the new SRTT:** the update formula uses the old SRTT before updating SRTT.
5. **RTO is always 1 second:** 1 second is the RFC-recommended initial/minimum value; actual RTO can be higher.
6. **ACKs arriving after retransmission always yield valid RTT samples:** the ACK might confirm either the first send or the retransmission.
7. **All retransmissions are triggered by RTO:** fast retransmit and other loss detection mechanisms can retransmit before timeout.
8. **Timeouts prove a packet was lost:** the ACK may simply be delayed or lost.
9. **RTO only handles reliability:** timeouts also trigger congestion control responses.
10. **Persist timer is the same as RTO:** persist handles zero receive windows, not outstanding data missing an ACK.
11. **Socket timeout is TCP RTO:** socket API timeouts and application deadlines belong to a different layer.
12. **UDP automatically retransmits lost datagrams:** basic UDP has no ACKs or retransmission.
13. **Retrying a request is always safe:** the server may have already executed side effects even if the response was lost.
14. **Timer expiration means the callback runs instantaneously:** scheduler and system load can delay execution.

## 34. Self-Check Exercises

**Exercise 1.** The first RTT sample is 200 ms. Calculate initial SRTT and RTTVAR.

**Exercise 2.** Given old SRTT = 200 ms, old RTTVAR = 100 ms, and new sample = 300 ms, calculate new RTTVAR, new SRTT, and raw RTO. Use \(\alpha=1/8\), \(\beta=1/4\), \(G=1\) ms.

**Exercise 3.** A connection has a current RTO of 1 second. If three consecutive timeouts occur without hitting the upper ceiling, what are the subsequent RTO values?

**Exercise 4.** A sender transmits a segment, retransmits after timeout, and then receives an ACK. Why cannot it simply take the time from retransmission to ACK as an RTT sample?

**Exercise 5.** A UDP application sends an order-creation command, but the response is lost. Why can a retry create a duplicate order, and what design avoids this?

### Suggested Answers

1. \(SRTT=200\) ms; \(RTTVAR=100\) ms.
2. \(RTTVAR=0.75\times100+0.25\times|200-300|=100\) ms. \(SRTT=0.875\times200+0.125\times300=212.5\) ms. Raw RTO \(=212.5+\max(1,400)=612.5\) ms; per RFC 6298's 1-second minimum recommendation, RTO is rounded up to 1 second.
3. 2 seconds, 4 seconds, 8 seconds.
4. The ACK may acknowledge the first transmission or the retransmission; without distinguishing them, the sample is ambiguous and violates Karn's algorithm.
5. The server may have created the order while the response was lost. Use stable request IDs, deduplication, and idempotent operations so retries do not repeat side effects.

### Standard References for Further Reading

- RFC 6298 — Computing TCP's Retransmission Timer: rules for estimating SRTT, RTTVAR, RTO, timers, and backoff.
- RFC 5681 — TCP Congestion Control: congestion control reactions upon detecting data loss.
- RFC 7323 — TCP Extensions for High Performance: TCP timestamps, window scaling, and PAWS.
- RFC 9002 — QUIC Loss Detection and Congestion Control: QUIC's RTT estimator and Probe Timeout.

## 35. Key Takeaways

RTT is the time from when a sender transmits a segment until it receives the corresponding ACK. TCP uses SRTT to smooth RTT and RTTVAR to estimate variation. Per RFC 6298:

\[
RTO=SRTT+\max(G,4\times RTTVAR)
\]

On the first sample, \(SRTT=R\) and \(RTTVAR=R/2\). Subsequent samples update RTTVAR using the old SRTT, then update SRTT. RTO has an RFC-recommended initial/minimum level and doubles after each retransmission timeout. Karn's algorithm discards ambiguous RTT samples after retransmissions; TCP timestamps can help disambiguate transmissions.

RTO is a recovery mechanism when no timely ACK arrives; fast retransmit can detect loss earlier. Timeouts also trigger a congestion response. Persist, keepalive, TIME-WAIT, socket timeouts, and application deadlines are distinct timing mechanisms. Basic UDP has no RTO; applications or upper-layer protocols must design their own ACKs, timeouts, retries, backoff, deduplication, and congestion control.

**Distinguish the RTT measurement from the RTO decision, understand how timers evolve across ACKs and timeouts, and inspect both TCP state and application deadlines when analyzing network incidents.**
