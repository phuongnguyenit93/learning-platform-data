# Jitter Buffers, Playout Deadlines, and Dropping Overly Late Data

UDP sends independent datagrams and does not inherently guarantee delivery order. In real-time applications such as voice, video conferencing, and online gaming, packets can arrive early, late, out of order, or be lost. If an application plays each packet immediately on arrival, audio and video can suffer stuttering, silent gaps, or scrambled playback order.

A **jitter buffer** is a temporary staging buffer used to absorb packet arrival-time variation. The application holds packets briefly, orders them by sequence number or timestamp, and plays data on a steady schedule. However, a larger buffer increases end-to-end latency. Therefore, systems must choose a playout deadline and drop overly late data rather than waiting forever.

Within the NETWORK_PROTOCOL_TCP_UDP module, UDP fits low-latency workloads where the application decides how to handle loss, reordering, and late arrivals. This lesson explains jitter buffers, fixed/adaptive playout delay, deadlines, packet discard, clock handling, and the trade-offs between smoothness and latency.

## 1. What is jitter?

**Jitter** is the variation in arrival times or latency across consecutive packets. Two packets sent at a steady interval may reach the receiver with uneven spacing due to queues, routing, Wi-Fi retransmissions, scheduling, and system load.

For example, an application sends a voice packet every 20 ms. If packets arrive spaced by 18 ms, 27 ms, 12 ms, and 23 ms, the receiver cannot assume a steady 20 ms arrival cadence. One packet may arrive early, the next gets delayed, and then several arrive bunched together.

~~~text
Send cadence:
P1 ------20ms------ P2 ------20ms------ P3 ------20ms------ P4

Arrival cadence:
P1 ---18ms--- P2 --------27ms-------- P3 --12ms-- P4
~~~

Jitter is not the same as packet loss. Delayed packets can still arrive, only after the moment the application wanted to play them. By contrast, truly lost packets never arrive no matter how long the receiver waits.

Common causes:

- Network queues growing and shrinking with load.
- Packets taking different paths or experiencing varying processing times.
- Wi-Fi or cellular link-layer frame retransmissions.
- Routers, firewalls, or tunnel endpoints batch-processing packets.
- Busy CPUs or OS schedulers delaying receive or playout threads.
- Packet batching, interrupt moderation, or offloading making kernel-to-app delivery uneven.

When measuring jitter, specify whether you are measuring network delay variation, socket arrival-time variation, or application playout schedule variation. The three are related but not identical.

## 2. Why do real-time applications need a jitter buffer?

Real-time applications typically consume media on a steady schedule. For instance, a voice codec generates one audio frame every 20 ms. The receiver needs to feed those frames to the decoder in order and on cadence.

If played immediately as packets arrive:

- Early packets can be played ahead of schedule.
- Late packets cause audio dropouts or glitches.
- Out-of-order packets cause scrambled playback.
- A packet arriving after its corresponding frame has already played is useless for that slot.

A jitter buffer decouples network arrival cadence from application consumption cadence:

1. Receive packet and inspect sequence number and timestamp.
2. Place packet into the buffer by time or sequence position.
3. Choose a playout start time.
4. At each playout tick, pull the next ordered packet if present.
5. If missing at the deadline, apply the loss/late policy: concealment, drop frame, interpolation, or redundancy.

~~~mermaid
flowchart LR
    A["UDP packets arrive<br/>unevenly, possibly out of order"] --> B["Inspect sequence/timestamp"]
    B --> C["Jitter buffer"]
    C --> D{"Playout deadline reached?"}
    D -->|Packet available| E["Order and play on cadence"]
    D -->|Missing or too late| F["Conceal / drop frame / use FEC"]
    E --> G["Decoder / renderer"]
    F --> G
~~~

A jitter buffer does not make packets arrive faster and does not recover packets lost completely. It creates a time window so moderately late packets remain usable, at the cost of extra latency.

## 3. Arrival time, media timestamp, and playout time

When designing a jitter buffer, distinguish three timestamps:

- **Arrival time:** when the packet reaches the receiver or is read from the socket.
- **Media timestamp:** the temporal position of the audio sample, video frame, or data unit in the sender's media clock.
- **Playout time:** when the receiver schedules the data to be output to speakers, display, or game logic.

Arrival time reflects network and OS scheduling. Media timestamp reflects content generation cadence at the sender. Playout time is the consumption schedule chosen by the receiver.

For example, the sender produces audio frames at timestamps 0, 20, 40, 60 ms. The packet carrying timestamp 40 ms might arrive before the packet with timestamp 20 ms. The receiver uses timestamps to position them properly in the buffer and plays them sequentially along the timeline.

~~~text
Media timeline:
Timestamp:   0       20       40       60 ms
             |--------|--------|--------|

Arrival:
Packet 0     arrives 35 ms
Packet 40    arrives 55 ms
Packet 20    arrives 62 ms  (out of order)
Packet 60    arrives 78 ms

Playout:
Frame 0     plays 80 ms
Frame 20    plays 100 ms
Frame 40    plays 120 ms
Frame 60    plays 140 ms
~~~

In this example, the receiver can reorder late-arriving packet 20 before playing frame 20. If packet 20 arrives after playout time 100 ms, it is too late for the current playback schedule and is typically dropped.

## 4. What is a playout deadline?

A **playout deadline** is the cutoff time by which a packet or frame must be present to enter its scheduled playback slot. Once the deadline passes, waiting longer usually just adds latency without improving current playback.

Suppose a frame is scheduled to play at 500 ms:

- Packet arrives at 470 ms: can be buffered and played on time.
- Packet arrives at 495 ms: still makes it if decoder and renderer have sufficient time to process.
- Packet arrives at 507 ms: past the 500 ms deadline; the receiver typically drops that frame or uses concealment.

The effective deadline may be slightly earlier than physical playback time to leave budget for decoding, audio/video synchronization, and pushing data to output hardware. Define the deadline at a clear point in the pipeline.

A late packet is not always worthless in every context. If the application supports replay, recording, or post-session analytics, the data still has value. For live interactive media, however, packet value drops sharply once its playback slot passes.

## 5. Fixed jitter buffer

A **fixed jitter buffer** uses a nearly constant buffering delay. The receiver chooses a target delay, say 60 ms, and plays media offset by that delay relative to the media timeline.

Advantages:

- Predictable behavior.
- Simple to implement and test.
- Low delay variation when network conditions are stable.
- Suits environments with relatively steady jitter and clear latency targets.

Disadvantages:

- A small buffer cannot absorb large jitter spikes.
- A large buffer adds latency even when network conditions are good.
- Changing network conditions can render initial settings suboptimal.
- One static value rarely optimizes across all users and network paths.

Fixed buffers work well on controlled networks or devices where latency and jitter are predictable. On cellular or volatile Wi-Fi links, adaptive jitter buffers are generally more flexible.

## 6. Adaptive jitter buffer

An **adaptive jitter buffer** adjusts buffering delay based on observed packet arrival times, jitter levels, late packets, and late-loss rate. When the network becomes unstable, the buffer can grow to give delayed packets more time. When the network stabilizes, the buffer can shrink to lower latency.

Designs typically track:

- Arrival time of each packet.
- Difference between timestamp spacing and arrival spacing.
- Latency or jitter percentiles over a recent window.
- Count of packets arriving past deadline.
- Count of truly lost packets.
- Current playout delay relative to the media timeline.

Adaptive buffers must avoid overreacting to a single outlier packet. Expanding the buffer immediately on one spike can inflate latency unnecessarily for a long stretch. Shrinking too fast after a few good packets can cause upcoming delayed packets to drop.

### When to increase the buffer?

- Several consecutive packets arrive behind schedule.
- Late-loss rate rises.
- RTT or path variation climbs persistently.
- Connection transitions to higher-jitter Wi-Fi or cellular links.

### When to shrink the buffer?

- Packets arrive steadily over a sustained period.
- The buffer consistently holds excess margin ahead of deadlines.
- The application prioritizes lower latency and can tolerate a slight increase in late loss.

Adaptive jitter buffers normally enforce min/max bounds. Without an upper cap, a temporary bad network period can leave excessive accumulated latency.

## 7. Example of choosing buffer delay

Suppose a voice app sends a frame every 20 ms. Receiver measurements show estimated one-way delay normally sits around 35 ms, occasionally spiking by 25 ms due to jitter. The receiver wants to tolerate packets arriving roughly 20 ms slower than normal.

A target playout delay could be set around 55–60 ms from sender frame creation, assuming pipeline processing and clocks align well enough. This is an illustrative figure; real apps must measure actual delay distributions rather than guessing from a handful of samples.

| Target buffer | Jitter tolerance | Latency impact |
|---:|---|---|
| 20 ms | Low | Minimal delay, prone to late loss |
| 40 ms | Moderate | Adds margin for delayed packets |
| 60 ms | Higher | Smoother under moderate jitter, higher latency |
| 100 ms | Even higher | Absorbs wide swings, but conversation feels less natural |

In two-way calls, both sides maintain separate buffers. Total interactive delay also includes capture, encoding, outbound network, jitter buffer, decoding, output device, and return path. Adding 40 ms of buffer on each side can make conversation noticeably sluggish.

## 8. Distinguishing packet loss and late loss

These two have different manifestations:

- **Network loss:** the packet never reaches the receiver.
- **Late loss:** the packet arrives, but after its playout deadline so the application cannot use it for that scheduled slot.

To the listener, both can produce a missing frame. Yet diagnosis and remediation differ.

| Indicator | Network loss | Late loss |
|---|---|---|
| Does the packet appear at the receiver? | No | Yes, but late |
| Does increasing the jitter buffer help? | Cannot recover lost packets | Can help if packets arrive within the expanded buffer |
| Common root causes | Drops, link errors, queue overflow | Jitter, link-layer retransmissions, scheduling delays |
| Metrics to track | Sequence gaps, packet loss rate | Late packet count, late-loss rate, arrival delay |
| Mitigations | FEC, redundancy, network repair, or concealment | Adaptive buffer, deadline tuning, and scheduler fixes |

A packet can count as lost against an application deadline even though it shows up later in a packet capture. Therefore, media quality telemetry should separate network loss from late loss.

## 9. Handling out-of-order packets

UDP does not reorder datagrams. Applications commonly use media-layer sequence numbers to restore order:

1. Receive packet and read sequence number.
2. Compare against the next sequence awaiting playback.
3. If earlier than playback point, handle per late/stale rules.
4. If ahead of playback point, hold in buffer and wait for the gap while time remains.
5. If a packet fills the gap before deadline, resume ordered playout.
6. If the deadline passes with the gap still open, mark the packet missing and advance the timeline per policy.

For example, packets 101, 103, 102 arrive in that order. The receiver holds 103 in the buffer while waiting for 102. If 102 arrives before deadline, the application plays 101, 102, 103. If 102 arrives after deadline, the application drops 102 and plays 103 on schedule or applies concealment.

Sequence numbers can wrap around, so comparisons must account for field width and valid windows. Never compare sequence numbers as unbounded integers when the protocol uses finite-width fields.

## 10. Dropping overly late data

When a packet arrives after its deadline, the receiver must decide whether to drop it or process it out-of-band. For interactive media, dropping late packets is usually better than letting latency grow without bound.

Common policies:

- **Drop immediately:** discard as soon as the packet is known to be past deadline.
- **Drop on playout:** hold until the playback tick; if still missing, mark lost and discard any late arrival afterward.
- **Late repair window:** keep briefly if useful for error recovery or logging without delaying playout.
- **Decode with concealment:** drop the late packet from the timeline and synthesize replacement output from adjacent frames.
- **Skip to live edge:** if buffer backlog builds excessively, discard a chunk of older data to jump back near real time.

No single policy fits every data type. A late audio frame is rarely useful because playing it slows down the call. A video keyframe carries more value than delta frames, yet if it arrives way behind the timeline it can also be dropped to prevent latency bloat.

## 11. Packet Loss Concealment (PLC)

**Packet Loss Concealment (PLC)** is how a receiver generates substitute output when a media frame is lost or too late. For audio, the codec or application may:

- Repeat part of the previous waveform or frame.
- Interpolate from neighboring signals.
- Generate comfort noise or smoothly attenuated audio.
- Use codec models to predict missing content.

PLC does not reconstruct the exact original audio; it merely masks the perception of interruption. When multiple consecutive frames drop, concealment quality degrades.

For video, applications can freeze the previous frame, mask missing macroblocks, use the next frame, or wait for a fresh keyframe. For games, applications can extrapolate or interpolate positions briefly, while avoiding over-predicting because simulation state can diverge.

## 12. Forward Error Correction and deadline-aware retransmission

Some applications add **Forward Error Correction (FEC)** or redundancy to recover from packet loss:

- FEC sends redundant parity data capable of reconstructing some lost packets without waiting for a round trip.
- Redundancy repeats critical data inside subsequent packets.
- NACK/RTX requests retransmission of missing packets, provided enough time remains before the deadline.

For interactive media, retransmission only helps if the resent packet arrives before the playout deadline. If RTT plus processing exceeds remaining time, retransmission adds network traffic without improving the current playback slot.

| Mechanism | Advantage | Trade-off |
|---|---|---|
| PLC | Zero network wait | Output is only an approximation |
| FEC | Fast recovery without round trip | Adds overhead and bandwidth usage |
| Redundancy | Simple; recovers isolated losses | Sends duplicate data |
| NACK + retransmission | Recovers exact missing data | Effective only with deadline slack; adds RTT and load |
| Larger jitter buffer | Tolerates later packets | Increases latency |

Systems can combine approaches: buffer absorbs small jitter, FEC recovers moderate loss, NACK runs only when deadline permits, and PLC masks whatever remains unrecovered.

## 13. RTP, sequence numbers, and timestamps

In many UDP media applications, **RTP (Real-time Transport Protocol)** supplies sequence numbers and timestamps so receivers can order packets and restore media cadence.

Key fields:

- **Sequence Number:** increments per RTP packet, enabling loss and reordering detection.
- **Timestamp:** marks the sampling instant of the first media sample in the packet according to the payload clock rate.
- **SSRC:** identifies the synchronization source in an RTP session.
- **Payload Type:** identifies the payload encoding format per session configuration.

Sequence numbers track packet order; timestamps position media on the timeline. One RTP packet can carry multiple audio samples or part of a video frame, so timestamps do not necessarily increment by one per packet.

RTP does not guarantee reliable delivery, repair all packet losses, or dictate jitter buffer logic. Applications or media frameworks combine RTP fields with RTCP and playout policies to manage timing.

## 14. RTCP and jitter estimation

**RTCP (RTP Control Protocol)** accompanies RTP in many systems to report quality and session metadata. Receiver reports can include fraction lost, cumulative packets lost, extended highest sequence number, interarrival jitter, and timing data.

RTP interarrival jitter is calculated from the difference between packet arrival spacing and corresponding RTP timestamp spacing, expressed in RTP timestamp units. A standard estimator updates via a smoothed moving average to react gradually rather than jumping wildly per packet.

RTCP jitter measures arrival-time variation as defined by RTP. It is neither the optimal jitter buffer size directly nor one-way latency. Applications must combine jitter, RTT, late loss, playout delay, and interactivity targets to size buffers.

## 15. Sender and receiver clocks can drift

Sender and receiver can run on different hardware clocks or clock domains. Even on a jitter-free network, media clock rates at the two ends can drift slightly. If the receiver plays one frame every 20 ms while the sender generates frames slightly faster, the buffer slowly fills; if the sender runs slower, the buffer can underflow.

This phenomenon is called **clock drift**. Long-running jitter buffers must monitor occupancy trends and make subtle adjustments via consumption rate, audio resampling, or tiny playout speed shifts to stay synchronized.

Handling techniques:

- Use timestamps and clock mapping rather than relying solely on packet arrival times.
- Estimate relative clock skew over time.
- Apply audio resampling to compensate for clock drift.
- Adjust playout delay smoothly to avoid audible glitches.
- Synchronize audio and video against a common receiver clock.

Do not confuse clock drift with short-term jitter. Jitter is packet-to-packet arrival variation; clock drift is cumulative clock-rate divergence over time.

## 16. Separating audio and video in the same session

Audio and video have different playout sensitivities. Audio is sensitive to interruptions and requires steady cadence; video can tolerate holding or dropping frames to maintain audio sync.

Receivers can use timestamps and synchronization mechanisms to:

- Maintain a shared playout timeline.
- Use audio as the synchronization reference in calls.
- Drop overly late video frames to keep latency bounded.
- Prevent audio from drifting too far ahead of or behind video.
- Handle keyframes and dependent frames per codec structure.

If a video frame depends on an earlier lost frame, simply dropping a late packet may render subsequent frames undecodable. The decoder may need to wait for a keyframe or request a frame refresh per the protocol.

## 17. Pseudocode for a deadline-aware jitter buffer

The example below illustrates a simple buffer using sequence numbers and deadlines. This is pseudocode explaining the concept, not a complete implementation for RTP or any specific codec.

~~~text
on_packet(packet, arrival_time):
    if packet.sequence < next_sequence:
        drop(packet)                 # already past playback position
        late_count += 1
        return

    if packet.sequence already buffered:
        drop(packet)                 # duplicate
        duplicate_count += 1
        return

    buffer[packet.sequence] = packet
    record_arrival(packet.sequence, arrival_time)

on_playout_tick(playout_time):
    if next_sequence exists in buffer:
        packet = buffer.remove(next_sequence)
        decode_and_play(packet)
    else:
        conceal_missing_frame()
        loss_or_late_count += 1

    next_sequence += 1

    discard buffered packets whose deadlines have expired
~~~

A real implementation must use modular sequence numbers, timestamps, bounded buffer capacity, duplicate handling, multiple media sources, clock drift compensation, codec frame dependencies, and audio/video synchronization. Packet removal must be thread-safe when receive and playout threads run concurrently.

## 18. Measuring jitter buffer quality

To verify whether a buffer performs well, track these metrics:

| Metric | Meaning |
|---|---|
| Network packet loss rate | Fraction of packets that never reach the receiver |
| Late packet rate | Fraction of packets arriving past playout deadline |
| Reorder rate | Fraction of packets arriving out of sequence |
| Jitter estimate | Degree of arrival-time variation |
| Current/target playout delay | Active and target buffer delay |
| Buffer occupancy | Number of packets or media duration currently buffered |
| Concealment rate | Fraction of frames requiring PLC or replacement data |
| Retransmission/FEC recovery rate | Fraction of data recovered via error recovery |
| End-to-end latency | Time from content creation to receiver playout |

Averages can hide poor user experience. Inspect percentiles such as p50, p95, and p99 of arrival delay and playout delay, segmented by Wi-Fi, cellular, region, and device.

If network loss is low while late loss is high, expanding the buffer or tuning thread scheduling can help. If network loss is high and packets never arrive, larger buffers only worsen latency; examine FEC, path quality, or network policies instead.

## 19. Real-world scenarios

### Voice call over Wi-Fi

The app sends voice frames every 20 ms. Several packets get delayed by Wi-Fi retransmissions. The jitter buffer holds moderately late packets, orders them by RTP sequence number, and plays them at the right timestamp. If a packet misses the deadline, the codec applies PLC to soften silence gaps. An adaptive buffer can expand slightly if late loss persists.

### Video conferencing over cellular networks

Cellular networks experience latency swings under load and cell handoffs. The receiver raises target playout delay during high-jitter periods while enforcing an upper bound so the call stays interactive. Video frames past deadline are dropped; audio keeps playing with PLC and timeline sync.

### Real-time games

Player positions are sent over UDP. The receiver keeps a tiny buffer to interpolate between snapshots. Stale snapshots are dropped because newer state has already arrived. Waiting for every lost snapshot would make the game sluggish and unresponsive.

### Streaming can buffer longer

An on-demand video player can buffer several seconds because smooth uninterrupted playback matters more than instant interactivity. Late packets can still arrive before the buffer drains. The same buffering mechanism serves a different goal than voice calls: streaming trades higher latency for fewer stalls.

## 20. Common misconceptions

- **Jitter means packet loss:** incorrect. Jitter is arrival-time variation; packets can arrive late without being lost.
- **Increasing jitter buffer always improves quality:** incorrect. Larger buffers reduce late loss at the expense of higher end-to-end latency.
- **Late packets must always be played:** incorrect. Past the playout deadline, playing stale packets delays current media.
- **UDP orders packets by sequence number automatically:** incorrect. The application or media protocol like RTP must do this.
- **RTCP jitter equals one-way latency:** incorrect. It estimates interarrival variation in RTP clock units.
- **Absence of a packet in capture means the app didn't receive it:** capture point placement, offloading, or upstream drops can affect visibility; correlate endpoints.
- **FEC and retransmission always beat PLC:** incorrect. FEC consumes bandwidth; retransmissions can miss deadlines; PLC can fit better when ultra-low latency is required.
- **One fixed buffer suits all networks:** incorrect. Jitter varies by path, device, and time; bounded, stable adaptive buffers often perform better.
- **Clock drift is jitter:** incorrect. Jitter is short-term arrival variation; clock drift is cumulative clock-rate divergence.

## 21. Key takeaways

- Jitter is arrival-time variation; packet loss is a packet never arriving. Late loss is a packet arriving past its playout deadline.
- Jitter buffers absorb variation and reorder packets, at the cost of added latency.
- Arrival time, media timestamp, and playout time are three distinct timestamps that must be managed cleanly.
- Fixed buffers are predictable; adaptive buffers track jitter and late-loss rate but require min/max limits and damping against oscillation.
- Playout deadline defines the last moment a packet remains useful for its scheduled playout slot.
- Overly late packets are usually discarded or repurposed out-of-band; PLC can conceal missing frames.
- FEC, redundancy, and retransmission can recover data, though retransmission helps only if it beats the deadline.
- RTP sequence numbers detect loss/reordering; RTP timestamps place data on the media timeline.
- RTCP interarrival jitter measures arrival variation, not one-way delay or optimal buffer size.
- Clock drift must be handled separately via clock mapping, resampling, or playout adjustments.
- Track network loss, late loss, reordering, buffer occupancy, concealment, and end-to-end latency separately to pinpoint root causes.

When designing real-time media over UDP, determine the maximum latency users tolerate, measure arrival-time distributions, and set appropriate playout deadlines. A jitter buffer should be large enough to absorb typical variation while still dropping overly late data, maintaining steady playback without making interaction sluggish.
