# Pacing, ACK Clocking, and Traffic Burstiness

TCP commonly uses returning ACKs to pace when subsequent data is transmitted. This self-synchronizing mechanism is called the **ACK clock**: as ACKs return to the sender, they confirm earlier data was received and open additional sending capacity in the window. However, ACKs can arrive in clumps due to delayed ACKs, return-path queues, or ACK compression. If the sender emits data immediately in lockstep with clumped ACKs, traffic can form bursts.

**Pacing** addresses transmission timing by spacing segments out over time based on a target sending rate. Pacing smooths traffic and curbs short packet bursts, while still obeying the congestion window, receive window, and actual data available from the application.

This lesson belongs to the **NETWORK_PROTOCOL_TCP_UDP** module and focuses on TCP congestion control, ACKs, RTT, and packet analysis. It explains how to distinguish ACK clocking from pacing, understand sources of burstiness, and verify whether bursts originate at the sender, on the wire, or only in packet captures.

## Objectives

After this lesson, you will be able to:

- Explain the ACK clock and TCP's self-clocking mechanism.
- Distinguish ACK clocking, pacing, and fixed rate limiting.
- Describe how ACK compression, delayed ACKs, and batching produce bursts.
- Explain how pacing rate relates to `cwnd`, RTT, `rwnd`, and queued outbound data.
- Estimate inter-packet spacing given packet size and pacing rate.
- Recognize how burstiness affects queueing delay, packet loss, and fairness across flows.
- Use Wireshark, tcpdump, and socket statistics to investigate pacing.
- Distinguish genuine on-wire bursts from apparent bursts caused by TSO/GSO/GRO or capture placement.

## 1. What Is the ACK Clock?

TCP sends data as a byte stream with sequence numbers. As the receiver receives in-order data, it sends ACKs indicating the next expected byte. ACKs are typically cumulative: a single ACK can confirm many contiguous bytes received, not necessarily just one segment.

The sender uses these ACKs to update how much data is acknowledged and how much more can be sent. When an ACK arrives, space in the sending window opens up. The sender can inject more data into the network if outbound data is waiting and TCP limits allow it.

This is the basis of the **ACK clock** or **self-clocking**: network feedback cadence helps the sender regulate new data injection. If packets traverse the network at a relatively steady cadence and ACKs return at a matching cadence, the sender can emit subsequent data in rhythm with the ACKs.

~~~text
TCP sender                  Network                  TCP receiver
    |                          |                          |
    |---- Segment 1 ---------->|------------------------->|
    |---- Segment 2 ---------->|------------------------->|
    |---- Segment 3 ---------->|------------------------->|
    |                          |                          |
    |<-------------------------- ACK for received data ---|
    |                          |                          |
    | update ACKed bytes       |                          |
    | send more if window allows                          |
    |---- Next segment ------->|------------------------->|
~~~

The ACK clock is not an independent timer field in the TCP header. It describes the natural feedback loop between transmitted data and returning ACKs. ACK cadence is shaped by RTT, delayed ACKs, the reverse path, the receiver, routers, and the congestion control algorithm.

### An ACK Does Not Mean the Application Has Read the Data

A TCP ACK indicates data was accepted in order by the receiving TCP stack. It does not prove the receiving application process has called `recv()` or processed the message. Receiver consumption capacity is conveyed separately via the receive window (`rwnd`).

Thus, the ACK clock lets the sender pace data using TCP feedback, but does not directly measure business-logic processing speed in the receiving application.

## 2. cwnd, rwnd, and Bytes in Flight

To understand the ACK clock, distinguish the sending limits:

- **Congestion window (`cwnd`):** managed by the sender; caps unacknowledged in-flight data to avoid overloading the network.
- **Receive window (`rwnd`):** advertised by the receiver; caps how much data the sender may send without overflowing the peer's receive capacity.
- **Bytes in flight:** bytes sent but not yet ACKed.
- **Send queue:** application data handed to the kernel but not yet completely transmitted.

Bytes in flight generally must not exceed an effective limit roughly equal to the smaller of `cwnd` and `rwnd`:

\[
\text{flight size} \leq \min(cwnd, rwnd)
\]

This is a high-level model. The sender is also governed by application data availability, pacing, socket limits, and other TCP rules.

~~~text
Application data
      |
      v
TCP sender: cwnd, rwnd, bytes in flight
      |
      v
Returning ACKs ----> update acknowledged data
      |                         |
      |                         v
      |                 congestion control
      |                         |
      |                         v
      +----------------> pacing rate / send schedule
                                |
                                v
                       Packets emitted smoothly
                                |
                                v
                             Network
~~~

If the receiver advertises a zero window, the sender cannot keep transmitting normal data merely because ACKs returned. If congestion control shrinks `cwnd`, the sender must obey the new cap as well. Pacing only schedules when packets permitted under current sending capacity are emitted.

## 3. Why Can the ACK Clock Create Bursts?

Under ideal conditions, ACKs return to the sender fairly evenly at the cadence data traversed the path. In practice, ACKs can bunch up or stretch apart.

Common causes include:

- **Delayed ACK:** the receiver intentionally holds off ACKing briefly or ACKs after receiving a group of segments instead of ACKing every segment.
- **ACK compression:** ACKs queue up or get delayed along the reverse path and then arrive at the sender in a tight cluster.
- **ACK aggregation:** the receiver or an intermediate device coalesces multiple acknowledgments into fewer ACKs or ACKs covering larger byte spans.
- **Unstable reverse path:** ACKs traverse queues, asymmetric links, or paths with fluctuating load.
- **Sender batching:** the sender or kernel batches multiple segments and pushes them to the network interface together.
- **Batch application writes:** the application generates a large chunk of data briefly; all data becomes ready simultaneously.
- **CPU scheduling and interrupt moderation:** the sender may process many ACK events in one batch once CPU execution resumes.

If the sender reacts strictly to ACK arrival times by immediately sending all newly opened window space, a clump of arriving ACKs can trigger a fresh burst of outbound data.

### ACK Compression Example

Suppose the receiver receives three data segments and emits three relatively evenly spaced ACKs. On the return path, those ACKs get queued. Once the queue drains, all three ACKs reach the sender nearly back-to-back.

The sender sees a large byte span acknowledged in a very short window. If it immediately injects replacement data for the entire newly opened window, many segments can leave the host in one burst. The forward path must absorb that sudden clump, potentially building a fresh queue.

~~~text
ACKs on return path before compression:
ACK 1 ---- ACK 2 ---- ACK 3 ----> Sender

ACKs after compression:
ACK 1 ACK 2 ACK 3 --------------> Sender
                                  |
                                  v
                         Sender emits data burst
~~~

ACK compression does not necessarily lose data. The main problem is a distorted feedback rhythm: the sender receives valid acknowledgment info, yet arrival timing no longer reflects the rate data traversed the network.

## 4. Delayed ACKs and Their Effect on Sending Cadence

Delayed ACK is a technique where the receiver briefly delays sending an acknowledgment so it can confirm multiple segments with one ACK or piggyback the ACK onto reverse-direction data. This can reduce ACK packet count and processing overhead.

However, delayed ACKs also make ACK cadence sparser or more uneven. If a sender relies heavily on ACK clocking, its emission cadence can shift with the receiver's delayed ACK policy.

Delayed ACK does not mean the receiver ignores data or fails to acknowledge. TCP still requires data to be acknowledged within protocol timing bounds; the receiver cannot delay ACKs indefinitely.

In certain interactive workloads, delayed ACKs can interact with Nagle's algorithm. Nagle restricts sending multiple small segments while unacknowledged data remains in flight; delayed ACKs delay those returning ACKs, causing applications to perceive extra latency. This is a different interaction from pacing, though all three influence when packets appear on the wire.

Do not disable delayed ACK or Nagle by default solely because ACKs look uneven. Measure application latency and inspect packet captures before toggling options.

## 5. What Is Pacing?

**Pacing** is a scheduling technique that spreads packet transmissions evenly over time at a target rate, rather than firing all permitted data at once whenever window space opens.

When the sender has a large backlog of sendable data, pacing schedules each segment at appropriate intervals. The goal is to smooth traffic injection into the network and curb short bursts.

Pacing rate is typically selected based on congestion control state, window size, RTT, and algorithm policy. One conceptual model divides the data transmittable per RTT by RTT:

\[
\text{pacing rate} \approx \frac{\text{target flight size}}{RTT}
\]

Here, target flight size may relate to `cwnd`, though real algorithms can apply scaling factors, pacing gains, startup behavior, or custom policies. No single universal formula applies to all TCP congestion control implementations.

### Inter-Packet Spacing

If a packet has size \(L\) bytes and the pacing rate is \(R\) bits/second, the ideal interval between two equal-sized packets is approximately:

\[
\Delta t = \frac{8L}{R}
\]

For example, a packet with 1,460 bytes of payload at a pacing rate of 10 Mbit/s:

\[
\Delta t = \frac{8 \times 1460}{10\,000\,000}
= 0.001168 \text{ seconds}
\]

That is roughly 1.17 ms between packets at this target rate. On a live path, frame headers, link overhead, packet scheduling, and timer resolution affect actual spacing.

### Pacing Is Not a Fixed Rate Limit

Pacing spreads packets over time. Rate limiting typically imposes a hard maximum rate cap on a flow or interface. Both mechanisms can coexist:

- Congestion control decides how much data the sender may place in the network.
- Pacing decides how that data is spaced over time.
- Rate limiters or QoS can impose additional caps at the socket, host, or network layer.

Pacing does not increase `cwnd`, open `rwnd`, or allow sending beyond TCP limits. It strictly orchestrates how existing send opportunities are used.

## 6. How ACK Clocking and Pacing Work Together

The ACK clock provides feedback on data received. Congestion control uses that feedback to update sending state. Pacing uses the current state to schedule upcoming packets at a smoother cadence.

Conceptual flow:

~~~text
Application data
      |
      v
TCP sender: cwnd, rwnd, bytes in flight
      |
      v
Returning ACKs ----> update acknowledged data
      |                         |
      |                         v
      |                 congestion control
      |                         |
      |                         v
      +----------------> pacing rate / send schedule
                                |
                                v
                       Packets emitted smoothly
                                |
                                v
                             Network
~~~

The ACK clock remains valuable because it reflects transmission progress. Pacing adds a timing layer so the sender does not have to fire all new data instantaneously when multiple ACKs arrive together.

A congestion control algorithm may compute the pacing rate itself and pass it to the kernel. The host packet scheduler then paces segments at that rate. Exact integration depends on the OS, qdisc, NIC driver, and congestion control algorithm.

## 7. What Does Burstiness Cause?

Burstiness is the degree to which arriving data concentrates into brief intervals separated by quiet gaps. Two flows with the exact same average throughput can still exhibit very different burst characteristics.

For example:

- Flow A transmits steadily at 10 Mbit/s.
- Flow B also averages 10 Mbit/s, yet sends a huge clump every 10 ms followed by silence.

Long-term averages match, yet Flow B places a much higher instantaneous load on router or NIC queues.

### Queueing Delay and Bufferbloat

When packets arrive at a queue faster than it can drain, the queue grows. Packets wait before transmission, raising queueing delay. If queues stay large, latency spikes even without packet loss.

Pacing can trim short-term traffic peaks and help stabilize queues. However, pacing cannot fix a bottleneck whose capacity is lower than sustained offered load. If average offered load exceeds link speed, queues will still grow or packets will still drop.

### Packet Loss

A burst can overflow a queue briefly, causing drops even when long-term average throughput stays below link capacity. Dropped packets trigger duplicate ACKs, SACKs, retransmissions, and congestion window reductions.

Pacing reduces the odds of many packets hitting a queue simultaneously, though effectiveness still depends on pacing rate, queue location, number of competing flows, and bursts from other sources.

### Fairness Across Flows

If one sender emits huge bursts while another sends smoothly, the bursty flow can momentarily occupy much of the queue. This can add latency or trigger drops for other flows. Pacing smooths load and can improve resource sharing, though fairness still depends on congestion control, RTT, AQM, QoS, and network policy.

## 8. Why Packet Captures Can Show Artificial Bursts

A crucial diagnostic detail: a packet capture taken on a host does not always reflect the exact timing of individual frames leaving the physical wire.

Common offload mechanisms:

- **TSO (TCP Segmentation Offload):** the kernel passes a large buffer down to the NIC; the NIC splits it into MTU-sized TCP frames during transmission.
- **GSO (Generic Segmentation Offload):** the kernel keeps data aggregated and segments it later along the transmit path.
- **GRO (Generic Receive Offload):** the kernel coalesces multiple incoming packets into a larger buffer for efficient processing.
- **Interrupt moderation/coalescing:** the NIC batches interrupts to cut CPU overhead; software packet timestamps can differ from actual wire arrival times.

Consequently, a capture right on the sender may show one oversized packet or multiple packets sharing the exact same timestamp even when the NIC paced frames out differently on the wire. Receiver-side captures can similarly show coalesced packets.

When verifying pacing on the wire:

1. Prefer capturing via a network TAP or proper switch mirror located downstream of the sender NIC.
2. Synchronize clocks and compare against sender/receiver captures.
3. Note whether TSO/GSO/GRO and interrupt moderation are enabled or disabled.
4. Disable offloads only in controlled test environments, as doing so can impact performance.
5. Distinguish kernel software timestamps from NIC hardware timestamps if available.

Seeing a burst in Wireshark on the sending host is not enough to prove the NIC emitted a matching burst onto the wire.

## 9. Observing Pacing and ACK Clocking in Wireshark

When inspecting a TCP stream, focus on timing and the sequence/ACK progression:

- Check when data segments leave the sender.
- Check when ACKs return to the sender.
- Compare how many bytes each ACK acknowledges.
- Look for intervals where ACKs arrive clumped together.
- Check for clusters of data segments emitted right after clumped ACKs.
- Measure inter-packet gaps rather than looking solely at packets-per-second averages.

Useful display filters:

- `tcp` — all TCP traffic.
- `tcp.analysis.duplicate_ack` — duplicate ACKs.
- `tcp.analysis.retransmission` — segments flagged as retransmissions.
- `tcp.analysis.fast_retransmission` — fast retransmissions.
- `tcp.analysis.ack_rtt` — ACK timing analyzed by Wireshark.
- `tcp.window_size` — receive window after applying window scaling if present.
- `tcp.len > 0` — TCP segments carrying payload.

Wireshark provides no universal header field confirming the true pacing rate across every OS. Use packet timestamps, internal TCP telemetry, and captures taken at an appropriate vantage point to infer behavior.

### Measuring Inter-Packet Gaps

Given packet timestamps \(t_1, t_2, \ldots, t_n\), the gap between consecutive packets is:

\[
\Delta t_i = t_{i+1} - t_i
\]

Do not inspect only the mean. Examine the distribution of gaps, clusters with tiny \(\Delta t\), and long idle pauses. A smoothly paced flow exhibits relatively consistent spacing within a steady-rate phase; bursty traffic shows clumps of tightly spaced packets separated by large gaps.

Results also depend on packet size. If packet sizes vary, per-interval bit rates must account for byte counts:

\[
\text{rate}_i = \frac{8 \times \text{bytes}_i}{\Delta t_i}
\]

Select a measurement interval long enough to avoid drawing conclusions from timestamp jitter or a few small packets.

## 10. Checking Sender State with OS Tools

### Linux

On Linux, `ss -ti` can display internal TCP metrics depending on kernel and iproute2 versions, such as RTT, congestion window, retransmissions, and pacing rate.

~~~bash
# Detailed TCP info for sockets
ss -ti

# Inspect qdisc attached to an interface
tc qdisc show dev eth0
~~~

Some Linux systems use the `fq` qdisc to support TCP traffic pacing. Having an appropriate qdisc alone does not prove packets are paced as desired; inspect pacing rate, qdisc configuration, drivers, offloads, and on-wire captures.

### Windows and Other OSes

Windows provides performance counters, ETW, and TCP diagnostic tools to inspect RTT, retransmissions, throughput, and interface activity. Pacing visibility varies by OS version and tooling.

BSD/macOS use their own TCP scheduling and management mechanisms. Do not infer Linux pacing behavior from a macOS or Windows capture. Check platform documentation and measure at the actual packet emission point.

## 11. Practical Example: Clumped Returning ACKs

Suppose a sender transmits a window of 12 segments. The receiver sends ACKs, yet queueing on the reverse path causes ACKs to reach the sender in two tight clumps instead of smoothly.

**Without pacing:** the sender may rapidly fire many segments immediately upon receiving the first ACK clump. Forward queues spike suddenly; if queues are already nearly full, drops or delay spikes can follow.

**With pacing:** the sender still updates ACKed bytes, yet schedules permitted segments according to its pacing rate. Segments are spread over a longer interval, trimming burst peaks.

Verification steps:

1. Capture at both sender and receiver simultaneously.
2. Check whether ACKs arrive at the sender in clumps.
3. Compare when data segments are emitted following those ACKs.
4. Inspect `cwnd`, `rwnd`, bytes in flight, and pacing rate on the sender.
5. If sender capture shows bursts while downstream capture does not, check TSO/GSO and capture placement.
6. Measure RTT, queueing delay, and loss before/after pacing is enabled or tuned.

Do not conclude pacing succeeded merely because timestamps in one capture look smoother. Verify throughput, latency, loss, and fairness under the same workload.

## 12. Pacing Interval Calculation Example

A sender emits packets carrying 1,200 bytes of payload at a pacing rate of 20 Mbit/s. Ideal spacing between two equal-sized payload packets:

\[
\Delta t = \frac{8 \times 1200}{20\,000\,000}
= 0.00048 \text{ seconds}
\]

Or approximately 0.48 ms.

If the rate rises to 100 Mbit/s:

\[
\Delta t = \frac{8 \times 1200}{100\,000\,000}
= 0.000096 \text{ seconds}
\]

Or approximately 96 microseconds.

This is a simplified calculation based on payload bytes alone. On the wire, packets also include TCP/IP headers, Ethernet headers, preambles, inter-frame gaps, and other overhead. Packet scheduling is also imperfect; timer resolution, batching, qdiscs, and NIC behavior influence real transmission timing.

## 13. Common Misconceptions

- **"The ACK clock means one ACK always opens exactly one packet."** False. TCP ACKs are usually cumulative and can acknowledge many bytes/segments.
- **"Steady returning ACKs guarantee data packets leave the NIC steadily."** False. The sender may batch, pace, or be affected by scheduling and offloads.
- **"ACK compression means ACKs were lost."** False. All ACKs may still arrive, simply clumped together by reverse-path queues or intermediate handling.
- **"Pacing replaces congestion control."** False. Congestion control limits how much data may be in flight; pacing distributes that data over time.
- **"Pacing can transmit beyond cwnd/rwnd."** False. The sender must still obey the effective sending window and connection state.
- **"Pacing always increases throughput."** False. Pacing primarily regulates emission timing; throughput also depends on bandwidth, RTT, windows, application behavior, and congestion control.
- **"Pacing is the same as a rate limit."** Not entirely. Pacing spaces packets over time; a rate limiter enforces a maximum speed cap and may queue or drop traffic.
- **"A sender-side packet capture always reflects exact wire emission times."** False. TSO/GSO/GRO and capture vantage points can alter packet timestamps and sizes relative to physical wire frames.
- **"Burstiness only matters for average throughput."** False. Bursts create instantaneous queue load, queueing delay, and packet loss even when average throughput stays unchanged.

## 14. Self-Check

**Question 1:** What does the ACK clock describe in TCP?

**Answer:** Returning ACKs reflect progress of received data and open additional sending capacity. The sender uses this feedback along with `cwnd`, `rwnd`, and other state to decide when to send next.

**Question 2:** How can ACK compression trigger bursts?

**Answer:** ACKs are delayed or queued on the reverse path and arrive at the sender in a clump. The sender sees a large amount of data acknowledged briefly and may emit a rapid burst of new segments.

**Question 3:** How does pacing differ from congestion control?

**Answer:** Congestion control sets the limit on in-flight data to protect the network; pacing schedules how permitted packets are spaced out over time.

**Question 4:** Given 1,000-byte payload packets and an 8 Mbit/s pacing rate, what is the ideal spacing between two equal-sized packets?

**Answer:** \(8 \times 1000 / 8\,000\,000 = 0.001\) seconds, or roughly 1 ms before accounting for on-wire overhead.

**Question 5:** Why can a sender capture show bursts that do not match actual wire traffic?

**Answer:** TSO/GSO can aggregate buffers before NIC segmentation; GRO can coalesce received packets; interrupt moderation and capture location also affect timestamps. Capture downstream of the NIC via a TAP or mirror to verify.

**Question 6:** Can pacing fix a path where average offered load continuously exceeds bandwidth?

**Answer:** No. Pacing trims short bursts but does not increase link capacity. If average load still exceeds bandwidth, queues will keep growing or packets will drop.

## Key Takeaways

The ACK clock is a self-clocking feedback loop: ACKs reflect received data and open room to send more. Delayed ACKs, ACK compression, and batching can make ACK cadence uneven, causing senders to emit bursts. Pacing spaces packets over time to lower peak load and queueing delay, while still obeying `cwnd`, `rwnd`, and congestion control. When diagnosing, inspect both ACK and data sequences, measure inter-packet gaps, check sender pacing rate, and remember TSO/GSO/GRO can make host captures appear burstier than traffic on the wire.
