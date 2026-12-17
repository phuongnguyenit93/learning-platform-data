# Sending Rate Control and Congestion Response

## Lesson objectives

After this lesson, you will be able to:

- Explain why UDP does not automatically adjust its sending rate when the network is congested.
- Distinguish congestion control from flow control and receiver application processing limits.
- Estimate bitrate, packet rate, and data volume transmitted over time.
- Design an application-layer feedback loop to slow down upon detecting packet loss, rising latency, or ECN congestion notifications.
- Use pacing and rate limiting to avoid excessive bursts, while understanding why a simple token bucket is not adaptive congestion control.
- Recognize challenges in regulating UDP unicast, multicast, and real-time traffic.
- Measure and diagnose sending behavior using packet captures, socket metrics, and application statistics.

## 1. UDP does not perform congestion control automatically

UDP provides a simple datagram service. It has no congestion window, cumulative ACKs, retransmissions, or automatic backoff algorithm when network overload is detected. An application can send datagrams as fast as it generates them, provided the operating system accepts data into the socket and local limits permit.

That does not mean UDP applications are free to send without limits. When multiple flows push data faster than routers or links can forward, network queues grow, latency climbs, and packets are dropped. If senders keep transmitting at the same rate, they worsen congestion and degrade other traffic sharing the path.

Because UDP provides no protocol-level congestion control, UDP applications on IP networks must implement appropriate rate regulation themselves or run over a higher-layer transport/protocol that includes congestion control. This is essential over the Internet, even when the application tolerates datagram loss.

~~~mermaid
flowchart TD
    A[Application creates datagrams] --> B[UDP sends at application-requested rate]
    B --> C[Queues at router / bottleneck]
    C --> D{Arrival rate exceeds service capacity?}
    D -->|No| E[Datagrams forwarded]
    D -->|Yes| F[Queue grows, RTT rises, or packets drop]
    F --> G[Application receives feedback]
    G --> H[Reduce bitrate / packet rate and pace smoothly]
    H --> B
~~~

Application-layer regulation requires a feedback loop. Setting a fixed static rate cap can help avoid oversending under normal conditions, but it cannot adapt when available bandwidth shifts or competing flows appear.

## 2. Distinguishing congestion control, flow control, and rate limiting

These three concepts are related but address different bottlenecks:

| Mechanism | What does it protect? | Common signals or limits |
|---|---|---|
| Congestion control | The network path, especially bottlenecks and router queues | Packet loss, RTT/queueing delay, ECN, delivery rate, or receiver feedback |
| Flow control / receiver backpressure | Receiving application's intake and processing capacity | Free buffer space, queue depth, processing rate, pause messages, or receiver-advertised limits |
| Rate limiting | Enforces a configured transmission policy | Bytes or packets per time interval, token bucket, or quota |

In TCP, flow control uses the Receive Window and congestion control uses the congestion window. UDP has neither window at the UDP layer. If a UDP application needs to avoid overwhelming a receiver, it must design its own feedback messages or policies. If it needs to protect the network, it requires path-adaptive congestion control.

A slow receiver does not necessarily mean the network is congested. Conversely, packet loss along the path does not necessarily mean the receiving application is overloaded. When troubleshooting, collect both application metrics and path metrics.

## 3. Measuring rate: bitrate, packet rate, and bursts

Regulating UDP requires tracking at least two quantities:

- **Bitrate:** amount of data transmitted per second, typically in bits/s or bytes/s.
- **Packet rate:** number of datagrams transmitted per second, typically in packets/s.

Two flows with the same bitrate but different datagram sizes can generate vastly different packet rates and processing overhead. Beyond the payload, every datagram carries a UDP header, IP header, and link-layer overhead. When comparing against link capacity, distinguish payload bitrate from wire rate.

For example, an application sends 1,200-byte UDP payloads at 20 Mbit/s:

`packet rate = 20,000,000 bit/s ÷ (1,200 bytes × 8 bit/byte)`

`packet rate ≈ 2,083 datagrams/s`

If spaced evenly, the average interval between datagrams is roughly 0.48 ms. The wire rate will exceed 20 Mbit/s once headers and other overhead are included.

### Bursts and pacing

If an application sends 100 datagrams back-to-back and then waits a long interval, its 1-second average bitrate may stay within limits, yet in a tiny window it creates a large burst. Bursts can fill router or NIC queues and cause packet drops.

**Pacing** spaces datagrams out over time so transmission aligns smoothly with the target bitrate. In the 2,083 datagrams/s example, the sender schedules roughly one datagram every 0.48 ms instead of sending hundreds at once. Pacing does not determine the right bitrate; it only smooths transmission cadence at the chosen rate.

~~~mermaid
flowchart LR
    A[Target rate] --> B[Pacer / scheduler]
    B --> C[Datagram 1]
    B --> D[Datagram 2]
    B --> E[Datagram 3]
    B --> F[Next datagram]
    C --> G[Transmitted evenly over time]
    D --> G
    E --> G
    F --> G
~~~

## 4. Token bucket: limiting rate and bursts

A token bucket is a common rate-limiting algorithm. The bucket accumulates tokens at a configured rate up to a maximum capacity. To send a datagram, the sender must hold enough tokens for the bytes being sent. If insufficient tokens remain, the application waits or applies a data-drop policy.

Two core parameters:

- **Refill rate:** token addition rate, e.g., 2 MB/s.
- **Bucket capacity:** maximum accumulated tokens, e.g., 64 KB; this determines the largest burst sendable after an idle period.

Token buckets govern average rate and bound bursts over a time window. They do not measure network state, detect loss or RTT, or automatically back off when the bottleneck changes. Therefore, a token bucket is a pacing/rate-limiting tool, not a complete congestion control algorithm.

Illustrative Python example of a byte-based token bucket limiter:

~~~python
import asyncio
import time

class TokenBucket:
    def __init__(self, rate_bytes_per_sec, capacity_bytes):
        self.rate = float(rate_bytes_per_sec)
        self.capacity = float(capacity_bytes)
        self.tokens = self.capacity
        self.updated = time.monotonic()

    async def consume(self, amount):
        while True:
            now = time.monotonic()
            elapsed = now - self.updated
            self.updated = now
            self.tokens = min(
                self.capacity,
                self.tokens + elapsed * self.rate,
            )

            if self.tokens >= amount:
                self.tokens -= amount
                return

            wait_seconds = (amount - self.tokens) / self.rate
            await asyncio.sleep(wait_seconds)

async def send_datagram(sock, payload, destination, bucket):
    await bucket.consume(len(payload))
    sock.sendto(payload, destination)
~~~

This is a minimal rate-limiter example, not a production-ready sender. You must validate `rate_bytes_per_sec > 0`, cap payload size, handle socket errors, handle cancellation, and synchronize if multiple coroutines share a bucket. It meters payload bytes; to bound wire rate, add appropriate header overhead. To adapt to congestion, the application must adjust the refill rate dynamically from feedback rather than leaving it static.

## 5. Application-layer congestion control feedback loop

A congestion control design for UDP generally consists of:

1. **Sender:** transmits datagrams at the current bitrate and packet rate with pacing.
2. **Receiver or measurement point:** records sequence numbers, arrival timestamps, packet loss, jitter, RTT if measurable, and ECN if supported by the network.
3. **Feedback:** sends reports periodically or upon significant path quality changes.
4. **Controller:** estimates bottleneck conditions and decides whether to increase, hold, or decrease the rate.
5. **Pacer:** enforces the updated rate smoothly over time.

~~~mermaid
sequenceDiagram
    participant S as UDP sender
    participant N as IP network
    participant R as Receiver
    S->>N: Datagrams at current bitrate
    N->>R: Datagrams arrive (may drop / delay)
    R-->>S: Feedback: loss, delay, ECN, receive rate
    Note over S: Update congestion estimate
    S->>S: Adjust bitrate and pacing
    S->>N: Datagrams at new rate
~~~

Feedback does not have to be an ACK for every single datagram. Interval-based reports reduce overhead and avoid flooding the path with control packets. However, reporting intervals must be fast enough to react to changes while avoiding oscillation from noisy measurements.

### Signals that can be used

- **Packet loss:** sender or receiver detects missing sequence gaps, or receiver reports lost datagrams over a measurement window.
- **RTT and queueing delay:** rising latency relative to baseline indicates queues are building up.
- **Jitter:** arrival-time variation helps real-time media flows; rising jitter can signal queueing or path shifts.
- **ECN:** if network devices and endpoints support it, the network can mark packets instead of dropping them; the receiver feeds back congestion marks.
- **Receiver capacity:** queue depth, buffer drops, and processing rate show whether the receiving application itself is overloaded.

No single signal suffices for every network. For example, loss on Wi-Fi may stem from wireless interference, yet Internet senders should generally react conservatively to loss unless they have reliable mechanisms to identify another cause.

## 6. Adjusting sending rate when congestion is detected

A widely used principle is **back off quickly when congestion appears and increase gradually when the path is stable**. AIMD (Additive Increase, Multiplicative Decrease) is a foundational model:

- Upon a congestion signal, reduce rate by a factor less than 1, such as multiplying current bitrate by 0.7.
- When no congestion is observed across a sufficiently long window, increase bitrate in small additive steps.
- Clamp rate between minimum and maximum bounds per application, path, and operational policy.
- Use pacing to apply the new rate evenly.

For instance, if a sender is at 10 Mbit/s and detects congestion, it drops to 7 Mbit/s. After a stable period, it might step up by 0.2 Mbit/s until a new signal arrives or the cap is reached. These numbers merely illustrate the concept; they are not universal recommended parameters.

A real controller must factor in RTT, feedback delay, measurement reliability, and competing flows. If feedback arrives late, the sender may keep oversending while the network is already congested. If it ramps up too aggressively, it will repeatedly trigger overload cycles.

### Control loop pseudocode

~~~text
initialize target_rate to a conservative value
initialize pacer with target_rate

periodically:
    feedback = collect_receiver_and_network_feedback()

    if feedback indicates congestion:
        target_rate = max(min_rate, target_rate * decrease_factor)
    else if path has been stable for the observation interval:
        target_rate = min(max_rate, target_rate + additive_step)

    update_pacer(target_rate)
~~~

This pseudocode outlines structure, not a drop-in standard algorithm. An application must precisely define how loss, delay, ECN, stability intervals, stale feedback, and missing feedback are handled.

## 7. Feedback and detecting lost datagrams

UDP carries no sequence number in its header. To detect loss, duplicates, or reordering, the application can embed sequence numbers and timestamps in its protocol payload.

For example, each message carries:

| Application field | Purpose |
|---|---|
| Stream ID | Distinguishes streams or sending sessions. |
| Sequence Number | Detects missing gaps, duplicates, or out-of-order delivery. |
| Send Timestamp | Supports latency and jitter estimation when clocks are synchronized or interpreted properly. |
| Payload Length / Type | Helps the receiver parse message format and type. |

If the receiver sees sequence numbers 100, 101, 103, it notes that 102 has not arrived yet. However, it should not immediately declare 102 permanently lost: the packet could be delayed or reordered. Protocols need a wait window or rule before declaring loss.

Feedback can summarize statistics over an interval:

- Datagrams received and missing sequence numbers.
- Loss ratio in the most recent window.
- Jitter or arrival delay.
- ECN marks if observed.
- Queue overflows or receiver-side datagram drops.

For real-time applications, retransmission is not always helpful. An expired video frame or stale state update can be discarded; the application can lower bitrate, apply FEC, or request a new keyframe depending on the protocol.

## 8. Unicast and multicast present different feedback challenges

### UDP unicast

With unicast, the sender can usually receive direct feedback from the receiver, helping estimate path quality for that flow. However, one receiver does not necessarily reflect conditions for other flows sharing a bottleneck.

If a sender transmits to multiple receivers via separate unicast flows, each flow may need independent rate adaptation from its own feedback. Do not assume one fixed rate suits every path.

### UDP multicast and broadcast

With multicast, one sender can serve many receivers with differing paths and capacities. If every receiver sends ACKs or feedback simultaneously, the sender can suffer **feedback implosion**: massive feedback traffic overwhelms the control channel itself.

Designs typically apply techniques such as:

- Receivers transmit reports at randomized times to reduce simultaneous collisions.
- Receivers suppress their feedback if they overhear an equivalent report from another receiver in the same scope.
- Use aggregated statistics instead of per-datagram ACKs.
- Group receivers by path quality or use layered bitrates so receivers subscribe to an appropriate tier.
- When recovery is required, use suppressed NACKs or a separate unicast channel rather than having every receiver request resends at once.

A multicast sender generally needs a rate policy aligned with weaker receivers or a multi-layer design so one slow receiver does not degrade everyone else. Policy choice depends on the workload, such as live media, telemetry, or discovery.

## 9. UDP-based protocols that already include congestion control

Not every application using UDP needs to build transport control from scratch. Several protocols implement control layers on top:

- **QUIC:** runs over UDP while providing congestion control, pacing, flow control, and stream reliability. The QUIC DATAGRAM extension delivers unreliable application datagrams while sharing the QUIC connection's congestion control.
- **RTP/RTCP:** RTP carries real-time media; RTCP reports reception quality and control metadata. RTP itself does not mandate a single universal congestion control algorithm; systems must supply appropriate rate adaptation.
- **WebRTC:** uses feedback mechanisms and bitrate-adaptation algorithms for real-time media; details vary by profile, browser, and implementation.

If the application needs reliable, ordered byte streams with congestion control, QUIC streams or TCP may fit better than raw UDP. If low-latency datagrams are needed, raw UDP requires application-layer congestion control or a transport that already provides it.

## 10. Example design of an adaptive UDP sender

Suppose an application sends telemetry to a collector over UDP. A simple design could:

1. Send datagrams containing sequence numbers and timestamps.
2. Have the receiver track received datagrams, missing sequence gaps, and queue overflows.
3. Every reporting interval, send unicast feedback back to the sender.
4. Have the sender compute loss rate over the measurement window and monitor RTT/jitter.
5. If loss or delay crosses calibrated thresholds, cut bitrate via multiplicative decrease.
6. If the path remains stable over several intervals, increase bitrate in small increments.
7. Have a pacer smooth datagrams at the new bitrate; cap bursts to avoid sudden queue spikes.
8. If feedback stops arriving within a timeout, slow down or enter a safe fallback mode rather than continuing to accelerate.

~~~mermaid
flowchart TD
    A[Sender transmits datagrams with sequence numbers] --> B[Receiver collects loss, delay, jitter, queue drops]
    B --> C[Receiver sends periodic feedback]
    C --> D[Sender updates congestion estimate]
    D --> E{Congestion signal present?}
    E -->|Yes| F[Decrease target bitrate]
    E -->|No, stable| G[Gradually increase target bitrate]
    F --> H[Update pacer]
    G --> H
    H --> A
~~~

This is an illustrative architecture, not a complete algorithm or protocol standard. Production implementations must specify loss calculation, window intervals, feedback timeouts, feedback authentication, anti-spoofing, rate caps, fairness, and recovery when path conditions change.

## 11. Diagnosing sending rate and congestion

When a UDP application drives up packet loss or latency for other services, measure sender, receiver, and network simultaneously.

### Sender-side metrics

- Payload bitrate and estimated wire rate.
- Packet rate and datagram size.
- Burst size, pacing interval, and pacer delay.
- Datagrams sent, socket errors, and feedback arrival times.
- Current target bitrate and adjustment history against congestion signals.

### Receiver-side metrics

- Datagrams received and missing/duplicate/out-of-order sequences.
- Receive queue depth, socket drops, and queue overflows.
- Inter-arrival time, jitter, and RTT if measurable by the protocol.
- Application processing success rate.

### Inspecting packets and OS counters

On Linux, check UDP and socket statistics with:

~~~bash
ss -u -a -m
netstat -su
~~~

Output varies by kernel and tool version; look for receive errors, buffer errors, packet receive errors, or socket memory counters. Rising counters can show the host cannot keep up, but cross-check with captures and application metrics.

In Wireshark, useful display filters:

| Filter | Purpose |
|---|---|
| `udp` | Display UDP datagrams. |
| `udp.port == 5000` | Filter traffic on UDP port 5000. |
| `ip.flags.mf == 1 || ip.frag_offset > 0` | Find certain IPv4 fragments. |
| `icmp.type == 3` | Find ICMPv4 Destination Unreachable, which can include UDP-related errors. |
| `icmpv6.type == 1` | Find ICMPv6 Destination Unreachable. |

Wireshark cannot deduce packet loss from a single one-ended capture alone. Detecting loss requires application sequence numbers or comparing sender and receiver captures. RTT and jitter also need valid timestamps; clock skew between hosts skews one-way delay measurements.

Isolation workflow:

1. Determine the sender's actual bits/s, packets/s, and maximum burst size.
2. Check if the receiver drops packets in socket buffers or overloaded workers.
3. Compare two-ended packet captures or use sequence numbers to estimate loss.
4. Track RTT/jitter over time to detect queueing delay.
5. Check ECN if supported end-to-end and observable in feedback.
6. Compare against competing traffic and rates of concurrent TCP flows on the same bottleneck.
7. Verify the sender slows down upon receiving congestion feedback; if not, inspect controller and pacer logic.

## 12. Common misconceptions

- **“UDP is fast so it doesn't need congestion control.”** UDP has low protocol overhead, but excessive sending rates still fill queues, drop packets, and hurt other flows.
- **“A token bucket is congestion control.”** A token bucket caps rate/bursts; it neither measures congestion nor adapts to changing network conditions.
- **“Packet loss always means a weak receiver.”** Loss can occur in routers, wireless links, NICs, socket buffers, or capture drop points; locate the actual drop point.
- **“Having the receiver ACK every datagram is best.”** Excessive feedback creates overhead and feedback implosion, especially in multicast.
- **“A low average bitrate guarantees no bursts.”** A sender can transmit many datagrams at once and go silent; inspect packet timing and pacing.
- **“If the receiver reports no loss, the network isn't congested.”** Delay and queues can grow before packets drop; monitor delay/ECN where available.
- **“QUIC is just UDP.”** QUIC runs over UDP yet supplies transport mechanisms like congestion control and flow control; raw UDP has none of those.

## Summary

UDP does not automatically throttle itself when the network congests. Applications must regulate bitrate and packet rate, use pacing to avoid bursts, gather feedback on loss, delay, jitter, ECN, and receiver capacity, and adjust rates via an adaptive algorithm. Token buckets cap average rate and bursts but do not replace congestion control. With multicast, mitigate feedback implosion via randomized reports, suppression, or aggregated statistics. Over the Internet, use a UDP-based protocol with built-in congestion control such as QUIC or build an appropriate control loop—never transmit datagrams at a fixed rate regardless of network conditions.
