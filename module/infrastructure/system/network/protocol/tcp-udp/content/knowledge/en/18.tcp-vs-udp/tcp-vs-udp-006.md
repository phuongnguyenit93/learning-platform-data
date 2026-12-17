# Real-Time Audio, Video, and Online Gaming

Real-time audio, video, and online gaming all stream data continuously, yet they do not share the same requirements for latency, jitter, packet loss, and completeness. A voice packet arriving late after the listener has already passed that playback slot is usually worth less than a lost voice packet replaced by estimated audio. Conversely, an on-demand video segment or an in-game account update normally requires exact data and can wait for retransmission.

Therefore, choosing TCP or UDP must rest on **deadlines and how the application handles missing data**. UDP generally suits time-sensitive interactive streams because the application can decide to drop stale data and apply jitter buffers, FEC, or selective retransmission. TCP fits when data must arrive completely and in order, such as on-demand video downloads, logins, or in-game transactions. Modern protocols like QUIC run over UDP while providing reliable streams at the protocol layer, so “using UDP” does not mean the application must build every reliability mechanism itself.

After this lesson, you will be able to:

- Compare TCP and UDP by latency, jitter, packet loss, ordering, and data deadlines.
- Choose an appropriate transport protocol for interactive voice, video conferencing, video on demand, and online games.
- Explain the architectural roles of RTP/RTCP, SRTP, WebRTC, ICE, STUN, and TURN.
- Describe jitter buffers, packet loss concealment, FEC, deadline-aware retransmission, and bitrate adaptation.
- Distinguish raw UDP from QUIC/HTTP/3 running over UDP.
- Explain why games commonly use UDP for state updates while still needing reliability for certain events.
- Design UDP messages with sequence numbers, timestamps, and stale-data discard policies.
- Diagnose voice, video, and gaming quality using Wireshark, RTP statistics, `ping`, `traceroute`, and load-testing tools.

## 1. Network Characteristics Real-Time Applications Care About

Multimedia and gaming applications care about more than throughput. They need data to arrive fast enough and steadily enough to be used at the right moment.

| Metric | Meaning | Impact on Experience |
|---|---|---|
| Latency | Time for data to travel from source to destination; interactive apps also care about round-trip time | High latency causes conversational pauses, sluggish game controls, and unnatural interaction |
| Jitter | Variation in arrival times between packets | Uneven packet arrival forces audio/video to wait in buffers or stutter |
| Packet loss | Packets failing to reach the destination or dropped before the app can use them | Audio may drop out, video frames may corrupt, games may miss state updates |
| Reordering | Packets arriving out of send order | Apps must reorder within a time budget or discard packets that are too old |
| Throughput | Successful data volume delivered per unit time | Affects video resolution, bitrate, and state update frequency |
| Deadline | The cutoff time after which data is no longer useful | Data arriving past its deadline may be discarded even if TCP/app delivered it intact |

For example, a voice packet carries 20 ms of audio. If the packet arrives after that 20 ms playback window has passed, playing the late packet can add delay and break audio cadence. By contrast, an on-demand video chunk can be preloaded, buffered, and played later; retransmitting a lost chunk is usually more valuable than skipping it.

### Latency vs. Jitter

Latency is overall delay; jitter is the fluctuation in delay across packets. A link with a steady 80 ms latency can be easier to handle than one averaging 40 ms with spikes to 250 ms. A jitter buffer can absorb some variation at the cost of extra playback delay.

### Deadlines Determine Whether Data Remains Useful

Ask yourself: if a packet arrives 200 ms late, can the application still use it?

- For interactive voice, it is usually better to keep playing on schedule and conceal the gap than wait indefinitely for an old packet.
- For action games, a player's position from 300 ms ago is typically obsolete; a fresh snapshot is more valuable than retransmitting an old snapshot.
- For video on demand, the player can pre-buffer and wait for a lost chunk to be retransmitted.
- For item purchases or match results, data must be exact; the application needs proper confirmations and reliability mechanisms.

## 2. What Do TCP and UDP Provide?

TCP provides a connection-oriented, ordered byte stream and retransmits lost data. It uses ACKs, retransmission, flow control, and congestion control. Applications read a byte stream and must define their own framing for discrete messages.

UDP sends independent datagrams. Each send produces a datagram with its own boundary, yet UDP does not guarantee delivery, ordering, or single delivery. Nor does UDP automatically pace transmission to peer receive capacity or network congestion.

| Feature | TCP | UDP |
|---|---|---|
| Model | Connection-oriented, byte stream | Connectionless datagrams |
| Message boundaries | Does not preserve `send()` boundaries | Preserves each datagram's boundary |
| Ordering | Delivers bytes to app in order | No ordering guarantee across datagrams |
| Packet loss | Retransmits to restore the byte stream | Does not auto-retransmit |
| ACK | TCP ACKs confirm data | No ACKs in base UDP |
| Flow control | Receive window | App designs its own if needed |
| Congestion control | TCP has congestion control | App/upper protocol must control rate appropriately |
| Delay on packet loss | May wait for retransmission and earlier bytes to preserve order | App can proceed with newer datagrams, drop old data, or recover selectively |
| Typical fits | File downloads, APIs, completeness-critical content, HTTP VOD | Interactive voice/video, game state, real-time telemetry |

UDP has a smaller header and fewer protocol mechanisms than TCP, but that does not mean every UDP app is always faster than TCP. Latency also depends on RTT, congestion, application processing, buffering, encryption, routing, and loss handling. A poorly designed UDP application can perform worse than TCP.

## 3. Why Can TCP Cause Head-of-Line Blocking?

TCP must deliver a byte stream strictly in order. If a segment carrying bytes mid-stream is lost, TCP may receive later bytes yet cannot deliver them past the gap. The sender retransmits the missing piece; the receiver waits for the missing bytes to restore a contiguous stream.

This is **head-of-line blocking (HOL)** at the byte-stream level. For real-time applications, fresh data can be held back simply because an older piece has not arrived, even when the fresh data is already at the receiver.

```text
Sender sends:    [A][B][C][D]
Network delivers:[A]    [C][D]
                       B is lost

TCP receiver:    Delivers A, buffers C and D
                 Waits for B to be retransmitted
                 Only after B arrives does it deliver B, C, D in order
```

If A/B/C/D are sequential parts of one byte stream, TCP must maintain order. The application cannot ask TCP to “skip B and deliver C and D first” on the same TCP stream.

This does not mean TCP cannot carry video. Video on demand typically maintains a playback buffer and can wait for lost chunks. HTTP/2 over TCP can incur TCP-level HOL across streams because all streams share one TCP connection. HTTP/3 uses QUIC to separate reliable streams, reducing the chance that packet loss on one stream stalls delivery on another at the transport layer.

## 4. Real-Time Voice: Prioritizing Playback Cadence Over Recovering Every Packet

In an interactive voice call, the goal is keeping conversation natural with low latency. Audio is usually encoded into small codec frames—for instance, each frame representing 10 or 20 ms of audio. Several frames are packed into an RTP packet and sent over UDP in common real-time deployments.

UDP fits because the application decides how to treat lost or late packets:

- If a packet arrives on time before its deadline, decode and play the audio.
- If a packet arrives slightly out of cadence, a jitter buffer can briefly hold and reorder it.
- If a packet arrives too late, drop it rather than adding playback delay.
- If a frame is missing, the codec or receiver can apply packet loss concealment (PLC) to synthesize replacement audio.
- When configured appropriately, the sender can transmit redundancy or FEC so the receiver recovers some lost data without waiting for a retransmission.

### 4.1. Jitter Buffer

A jitter buffer temporarily stores unevenly arriving packets, sorts them by sequence number/timestamp, and plays them out on a steady media clock. A larger buffer absorbs greater jitter at the cost of higher latency. A buffer too small lowers latency but risks underruns when packets arrive late.

An adaptive jitter buffer expands or shrinks its depth based on network fluctuations. It balances two goals: reducing late/lost packets at playout time while keeping interactive latency acceptable.

```text
Packets arriving unevenly:
P1 ---- P2 -------- P3 -- P4
        |             |
        v             v
   +-----------------------+
   | Jitter buffer         |
   | reorder / wait deadline|
   +-----------------------+
              |
              v
        Decoder -> Speaker
        steady playout cadence
```

### 4.2. Packet Loss Concealment (PLC)

PLC is a technique used by the receiver or codec to mask missing audio gaps. Depending on the codec, it may repeat or interpolate previous samples, generate a predictive signal, or apply more sophisticated concealment. PLC keeps calls smoother under minor packet loss, though it cannot perfectly reconstruct lost speech.

### 4.3. FEC and Redundancy

Forward Error Correction (FEC) sends extra redundant information so the receiver can recover certain data when packets drop. Another technique packs part of previous audio into subsequent packets (redundancy). These methods increase bitrate and may add processing delay, yet avoid waiting a full RTT for retransmission.

FEC works well when loss is predictable and the application has bitrate headroom. Under heavy loss or long burst losses, FEC may not suffice to recover everything.

## 5. RTP, RTCP, and SRTP in Media Streaming

UDP provides only datagrams. To carry media with timestamps and sequence numbers, systems commonly run RTP (*Real-time Transport Protocol*) over UDP.

Key fields in a basic RTP header include:

- **Sequence Number:** increments per RTP packet, helping detect packet loss and reorder out-of-order packets.
- **Timestamp:** marks the media sampling instant at the payload format's clock rate for steady playout.
- **Payload Type:** identifies the payload/codec format per session configuration.
- **SSRC:** identifies the RTP synchronization source within a session.

RTP does not guarantee delivery, retransmit, or provide congestion control on its own. It supplies metadata for media applications to manage ordering, synchronization, and loss.

**RTCP (RTP Control Protocol)** adds quality reports and control metadata. Receiver reports can carry packet loss rate, highest sequence number, interarrival jitter, and timing fields. Senders can use these metrics to adjust bitrate, FEC, or packetization.

**SRTP (Secure RTP)** protects RTP media cryptographically, providing confidentiality, authentication, and replay protection as configured. In WebRTC, media is typically secured with SRTP, with keys negotiated via session security procedures, commonly DTLS-SRTP.

An RTP sequence number differs from a TCP sequence number: RTP sequence numbers count RTP packets and are 16 bits wide; TCP sequence numbers count bytes in a stream and are 32 bits wide.

## 6. WebRTC: Interactive Media Typically Uses UDP

WebRTC supports interactive voice, video, and data between browsers or applications. A WebRTC session commonly uses:

- **ICE (Interactive Connectivity Establishment):** discovers usable connectivity paths between peers.
- **STUN:** helps endpoints discover their NAT-visible external address/port in suitable scenarios.
- **TURN:** relays traffic when direct paths cannot be established or are disallowed by network policy.
- **DTLS:** establishes security keys for media/data channels per WebRTC architecture.
- **SRTP:** secures RTP media.
- **SCTP over DTLS:** commonly used for WebRTC DataChannels, offering reliable/ordered or partial-reliability modes depending on channel configuration.

ICE prefers direct UDP paths when available. When networks block UDP or NATs/firewalls prevent direct paths, TURN can relay over UDP or TCP/TLS depending on configuration and deployment capabilities. Falling back to a TCP/TLS relay improves connectivity across restrictive networks, though it can alter latency and packet-loss behavior.

Do not assume “WebRTC always uses direct UDP.” WebRTC includes path discovery, relaying, and fallback to operate across diverse networks. Nor should you confuse WebRTC DataChannels with RTP media: DataChannels run SCTP over DTLS and can be configured for reliable/ordered or partially reliable delivery.

## 7. Real-Time Video vs. Video on Demand

Video has distinct usage patterns with different requirements. Even though both carry video, a two-way video call and an on-demand movie can choose different transports.

### 7.1. Interactive Video or Low-Latency Livestreams

Interactive video requires low latency so participants can react naturally to speech and actions. Systems may use RTP/UDP, WebRTC, or other real-time media protocols.

When packets drop:

- The receiver can discard packets that arrive too late.
- The decoder can conceal errors inside affected frames.
- FEC or deadline-bounded retransmissions can recover data still arriving in time.
- The sender can lower bitrate, resolution, or frame rate when the network degrades.
- Keyframes help resynchronize decoders, though they demand higher bitrate and must be paced to avoid bursts.

Video codecs commonly rely on inter-frame dependencies. Losing part of a reference frame can corrupt subsequent frames until a recovery point arrives. Consequently, applications may prioritize protecting key packets or request a keyframe when decoder desynchronization is detected.

### 7.2. Video on Demand (VOD)

VOD typically segments content into chunks and uses HTTP adaptive streaming such as HLS or MPEG-DASH. The player pre-fetches content into a playback buffer; if a chunk is lost, TCP or QUIC can retransmit to complete the data before playback.

Advantages of a reliable transport:

- The player receives complete, ordered bytes per stream.
- The app does not have to handle individual IP-level media packet loss.
- CDNs, caches, HTTP, and adaptive bitrate mechanisms leverage standard web infrastructure.

Conversely, if the path slows down or drops packets, chunks arrive late and the playback buffer can drain. Players usually step down to a lower bitrate, grow the buffer, or switch quality tiers to prevent rebuffering.

VOD can run over HTTP/2 on TCP or HTTP/3 on QUIC. QUIC runs over UDP yet supplies reliable, ordered streams. Hence, the practical distinction is not merely “TCP vs. UDP”; identify the upper protocol and the semantics delivered to the application.

### 7.3. Video Transport Selection Table

| Video Type | Key Requirement | Common Choice | Reason |
|---|---|---|---|
| Two-way video call | Low latency, manageable jitter, stale packets low value | WebRTC/RTP over UDP | Can drop late packets, use jitter buffers/FEC, and adapt bitrate |
| Interactive livestream | Low-to-moderate latency, multi-viewer distribution | WebRTC or suitable live streaming protocol; may use low-latency HTTP-based protocols | Choice depends on scale, target latency, and delivery infrastructure |
| VOD / on-demand movies | Complete content, bufferable, steady throughput | HLS/DASH over HTTP/2 TCP or HTTP/3 QUIC | Chunks can be retransmitted and players adapt bitrate |
| Near-real-time surveillance video | Balance latency, reliability, and archiving | RTP/UDP, WebRTC, or reliable transport depending on needs | Live view favors latency; archive favors completeness |

There is no rigid rule that all livestreams use UDP or all video uses TCP. Define target latency, audience size, buffering allowance, loss tolerance, and CDN/relay infrastructure before deciding.

## 8. QUIC and HTTP/3: Reliable Protocols Running Over UDP

QUIC runs over UDP while providing many features applications expect from a transport: an integrated TLS 1.3 security handshake, reliable streams, congestion control, and packet-loss recovery. HTTP/3 runs over QUIC.

Crucially, QUIC supports multiple independent streams. Packet loss on one stream generally does not force the application to wait for data on other streams, unlike TCP-level HOL on a single connection. Still, packet loss delays the affected stream; QUIC does not make packet loss disappear.

QUIC also supports the DATAGRAM extension for unreliable data that is not retransmitted like reliable streams. An application can use streams for data requiring completeness and datagrams for deadline-sensitive updates, provided both endpoints support and negotiate the extension.

Therefore:

- **Raw UDP:** the application or upper protocol defines its own reliability, ordering, and congestion behavior.
- **QUIC streams:** run over UDP while delivering reliable, ordered byte streams per stream.
- **QUIC DATAGRAM:** runs over QUIC while keeping unreliable datagram semantics for data needing no retransmission.

Do not choose QUIC merely expecting “faster UDP.” QUIC has its own handshake, encryption, congestion control, and semantics; select it based on application needs and deployment support.

## 9. Online Gaming: Newer State Usually Beats Old State

Action and multiplayer games frequently transmit updates for position, orientation, velocity, animation state, and player inputs. These updates have tight deadlines. If an older position snapshot is lost, a newer snapshot arriving soon after is usually enough to represent current state.

UDP fits many state-update streams because:

- It does not force receivers to wait for retransmissions of old snapshots before processing new ones.
- It preserves datagram boundaries, neatly encapsulating a snapshot or event batch.
- Applications can number, timestamp, drop old packets, and interpolate between snapshots.
- Updates can be sent frequently with small payloads.

However, games cannot treat all data as “loss-tolerant.” Actions like item purchases, match results, inventory changes, or persistent commands require reliability and deduplication. Games may use TCP/QUIC or build selective reliable messaging over UDP with sequence numbers, ACKs, bounded retries, and deduplication.

### 9.1. Snapshots and Interpolation

An authoritative server typically broadcasts periodic state snapshots. The client keeps a small window of recent snapshots and renders slightly behind live server time so it has enough data to interpolate smoothly.

For example, a client receives:

| Snapshot | Server Time | X Position |
|---|---:|---:|
| S100 | 10,000 ms | 100 |
| S101 | 10,050 ms | 105 |
| S102 | 10,100 ms | 111 |

If S101 is lost while S102 arrives, the client can interpolate or extrapolate between S100 and S102 per game logic. When S103 arrives, state corrects. A severely delayed S101 can be discarded because it no longer improves rendered state.

### 9.2. Inputs and Prediction

Clients can send inputs tagged with sequence numbers. The server confirms processed inputs via state updates or dedicated ACKs. Clients predict movement locally for responsive feedback, then reconcile against authoritative server state.

If an important input drops, the app can resend it or bundle unacknowledged inputs into subsequent packets. The server must track sequence numbers so the same action is not applied twice.

### 9.3. Reliable vs. Unreliable Channels

A game might classify messages as follows:

| Data Type | Typically Suitable Policy | Examples |
|---|---|---|
| Periodic position snapshots | Unreliable, favor newest data | Coordinates, velocity, look direction |
| Repeatable inputs | Sequence numbers and deduplication; deadline-aware retries | Movement, held control keys |
| Critical gameplay events | Reliable, explicit confirmation, and duplicate protection | Item purchases, match completion, inventory updates |
| Chat / lobby | Reliable ordered usually fits | Text messages, rooms, party invites |
| Real-time telemetry | Unreliable or batched depending on goals | Ping, transient positions, frame metrics |

Not all games use UDP. Some use TCP, QUIC, or custom protocols; the choice depends on gameplay, platform, NAT traversal, anti-cheat, server architecture, and operational needs.

## 10. Selective Reliability Over UDP

UDP does not provide built-in ACKs or retransmissions, yet applications can implement reliability selectively for messages that require it. Do not blindly retransmit every datagram: an old packet may become worthless before arrival.

An application protocol can add:

- **Sequence numbers:** track ordering and detect duplicates or gaps.
- **Timestamps:** determine data age and deadlines.
- **ACKs or selective ACKs:** confirm messages requiring reliability.
- **Retry limits/deadlines:** cap retry count or total retry duration.
- **Deduplication:** prevent executing an action more than once.
- **FEC/redundancy:** recover data without waiting an RTT.
- **Congestion control/rate adaptation:** throttle sending when congestion signals appear.

For instance, position snapshots may be sent every 50 ms without retransmission. Meanwhile, a “buy item” command carries a transaction ID, receives an ACK, and retries up to a bound. The server persists processed transaction IDs so retransmitted packets never charge currency or grant items twice.

### Pseudocode: Dropping Stale Snapshots

```python
last_sequence = None

def handle_snapshot(sequence, timestamp, payload):
    global last_sequence

    if last_sequence is not None:
        # Compare sequence numbers modulo field size if wrap-around occurs.
        if not sequence_is_newer(sequence, last_sequence):
            return  # Drop stale or duplicate packet

    last_sequence = sequence
    update_world_state(payload, timestamp)
```

`sequence_is_newer()` must follow the sequence field bit width and serial-number arithmetic rules; do not use plain integer comparisons when sequence numbers wrap around. This pseudocode only illustrates a stale-snapshot discard policy, not a complete protocol.

## 11. Congestion Control Is Still Required With UDP

Base UDP has no congestion control. If an application blasts datagrams at a fixed rate regardless of loss, RTT, or queuing delay, it can worsen network congestion and starve other flows.

Real-time applications need appropriate rate-adaptation mechanisms, such as:

- Monitoring packet loss, RTT, jitter, and ECN if available.
- Reducing video bitrate, frame rate, or resolution when the path degrades.
- Adjusting packetization or redundancy based on loss levels.
- Using congestion control algorithms suited to the media type and deployment environment.
- Avoiding large bursts on keyframes or when multiple streams start simultaneously.

WebRTC typically applies media congestion control driven by RTCP/transport feedback to adapt bitrate. A custom UDP application must design or adopt proper congestion control; merely adding sequence numbers and ACKs is not enough.

## 12. Packet Size, MTU, and Packetization

Oversized packets risk IP fragmentation or silent drops when paths do not support required fragmentation. With UDP, losing one fragment invalidates the entire IP datagram. Real-time applications therefore keep datagrams below the Path MTU or use proper path MTU discovery.

Conversely, overly tiny packets inflate header overhead, packets-per-second rate, and processing cost. Applications must balance payload size, latency, loss impact, and MTU limits.

For media, the packetization interval governs how much audio time fits in one packet. Larger packets reduce overhead, but losing one discards more audio duration and increases packetization delay. Smaller packets reduce audio lost per packet while increasing header overhead and packet rate.

For games, small payloads fit snapshots and inputs well, yet flooding too many tiny packets adds processing overhead. Related state fields can be coalesced into a single size-bounded datagram.

## 13. Security and Anti-Abuse

Media and gaming carry sensitive data or affect user accounts. UDP neither authenticates peers nor encrypts payloads. Source IP/port fields in a datagram do not prove sender identity.

Production systems typically require:

- **SRTP/DTLS-SRTP** to protect WebRTC media.
- **DTLS or QUIC/TLS** for key establishment and data protection depending on architecture.
- Application-layer session authentication, tokens, or session keys.
- Anti-replay via sequence numbers, nonces, or proper security protocols.
- Rate limiting and datagram size validation to prevent CPU/memory abuse.
- Server-side validation of critical commands; never trust client-asserted state.

Never invent custom encryption algorithms. Use proven security protocols and libraries. In games, an authoritative server curbs client state spoofing, though application-layer authentication and validation remain mandatory.

## 14. Minimal UDP Socket Example

The following example sends a UDP datagram carrying a sequence number, timestamp, and payload. The application header lets the receiver identify packets and gauge data age. This demonstrates framing only; it lacks encryption, congestion control, authentication, retransmission, and complete wrap-around handling.

### Sender

```python
import socket
import struct
import time

DESTINATION = ("127.0.0.1", 50000)
sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)

sequence = 0
while True:
    timestamp_ms = int(time.monotonic() * 1000) & 0xFFFFFFFF
    payload = b"position-update"
    packet = struct.pack("!II", sequence, timestamp_ms) + payload
    sock.sendto(packet, DESTINATION)
    sequence = (sequence + 1) & 0xFFFFFFFF
    time.sleep(0.05)
```

### Receiver

```python
import socket
import struct

sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
sock.bind(("0.0.0.0", 50000))

while True:
    packet, peer = sock.recvfrom(1200)
    if len(packet) < 8:
        continue

    sequence, timestamp_ms = struct.unpack("!II", packet[:8])
    payload = packet[8:]
    print(peer, sequence, timestamp_ms, payload)
```

The receiver must validate minimum header length, authenticate the sender per the application protocol, and enforce sequence/timestamp rules. The timestamp here uses the sender's monotonic clock; you cannot subtract it directly from the receiver's clock unless clocks are synchronized or clock offset is estimated. Measuring true one-way delay requires synchronized clocks or appropriate measurement techniques.

Real applications must add rate limits, congestion control, security, and late/duplicate handling. Do not run this infinite send loop on shared networks; it is strictly for loopback/lab testing.

## 15. Diagnostic Workflow for Media and Gaming Quality

When users report choppy audio, frozen video, or game rubber-banding, troubleshoot from application down to network:

1. **Identify traffic type:** voice, video call, livestream, VOD, game snapshots, or reliable transactions? Clarify deadlines and actual transport.
2. **Measure baseline:** RTT, jitter, packet loss, and throughput on an idle network.
3. **Measure under load:** check whether RTT/jitter/loss spike when uplink or downlink saturates; inspect queuing delay and bufferbloat.
4. **Inspect packet sequences:** look for lost packets, duplicates, reordering, and timestamp gaps.
5. **Inspect RTP if present:** sequence numbers, timestamps, payload type, SSRC, receiver reports, jitter, and packet loss.
6. **Check application buffers:** a jitter buffer too small causes underruns; too large inflates latency.
7. **Check codecs and bitrate:** overloaded encode/decode CPU or bitrate exceeding link capacity also degrades experience.
8. **Check NAT/firewall path:** WebRTC may fall back to a TURN relay; verify the active candidate pair and transport.
9. **Compare both endpoints:** capture near sender and receiver to distinguish network drops from late application processing.
10. **Check congestion response:** verify bitrate adaptation, ECN/loss feedback, and send-rate reactions.

### Wireshark Filters and Tools

| Filter / Tool | Purpose |
|---|---|
| `udp` | Display UDP datagrams |
| `rtp` | Display packets recognized by Wireshark as RTP |
| `rtcp` | Display RTCP packets if decoded |
| `udp.stream == 0` | Isolate one UDP stream; adjust stream index for your capture |
| `tcp.analysis.retransmission` | Spot TCP retransmissions in control streams or TCP-based media |
| `tcp.analysis.duplicate_ack` | Spot TCP duplicate ACKs |
| `ip.dsfield.ecn == 3` | Find IPv4 packets with ECN CE codepoint if decoded |
| `ipv6.tclass.ecn == 3` | Find IPv6 packets with ECN CE codepoint if decoded |

Wireshark may require enabling RTP decoding or selecting **Decode As** when RTP runs on dynamic ports not auto-detected. Use RTP Stream Analysis to inspect packet loss, jitter, sequence numbers, and timestamps when sufficient packets are captured. Endpoint captures can be affected by NIC offloading; compare captures at multiple points when unsure.

Load tools like `iperf3` help measure TCP throughput and UDP loss/jitter between endpoints in a lab. For UDP tests, start with controlled bitrates and step up gradually; never run saturating tests on production networks.

## 16. Situational Protocol Selection Examples

### Scenario A: Two-Way Voice Call

Speakers expect natural conversational turn-taking. Old voice packets have strict deadlines; retransmitting hundreds of milliseconds later rarely helps. RTP/SRTP over UDP with a jitter buffer, PLC, FEC, and congestion control matches this goal. If the network blocks direct UDP, WebRTC can fall back to a TURN relay over an allowed transport, trading off latency.

### Scenario B: Watching Movies on Demand

Viewers accept buffering a few seconds upfront for smooth playback. HTTP adaptive streaming over TCP or HTTP/3/QUIC fits because chunks must arrive intact and can be retransmitted. Players step down bitrate when throughput drops to prevent buffer exhaustion.

### Scenario C: Multiplayer Action Game

Positions and aim directions require rapid updates. UDP lets receivers consume the newest snapshot and discard stale packets. Events such as purchases, match results, or inventory mutations need reliability, idempotency, and confirmation at the application layer or over a dedicated reliable transport.

### Scenario D: Downloading a Game Patch

Update files must be complete and hash-verified. TCP or reliable QUIC streams fit far better than raw UDP. If data drops, retransmission is mandatory; download speed can slow down, yet bytes must never be silently skipped.

## 17. Quick Decision Table

| Question | If Answer Is “Yes” | Selection Direction |
|---|---|---|
| Is lost or late data useless? | Yes, newer state supersedes old state | UDP/datagrams or QUIC DATAGRAM, with deadlines and congestion control |
| Must every byte arrive completely and in order? | Yes | TCP or QUIC stream |
| Must the app selectively choose which packets to retransmit? | Yes | UDP with selective reliability or specialized media protocol |
| Can content be buffered prior to playback? | Yes | TCP or QUIC stream is usually practical |
| Need low interactive latency and can conceal packet loss? | Yes | RTP/WebRTC over UDP usually fits |
| Does the network block direct UDP? | Yes | Use suitable relay/fallback; assess latency and network policy |
| Does data carry transactions or critical state mutations? | Yes | Use a reliable transport or app-level reliability with confirmation/deduplication |

These are decision guidelines, not rigid rules. Measure on the target network and evaluate infrastructure, NATs, firewalls, user scale, security, and operability before finalizing the architecture.

## 18. Lab Exercises

1. **Compare loss and deadlines:** simulate a game snapshot stream every 50 ms. Deliberately drop one snapshot and send the next. Compare outcomes when the receiver waits to retransmit the old snapshot versus skipping it and applying the new snapshot.
2. **Measure jitter:** generate a UDP stream with sequence numbers and timestamps in a lab. Record arrival times at the receiver, compute inter-packet differences, and observe jitter as network load varies.
3. **Inspect RTP:** during a permitted WebRTC call, capture RTP/RTCP packets and examine sequence numbers, timestamps, SSRC, packet loss, and jitter reports.
4. **Compare TCP vs. UDP with `iperf3`:** measure TCP throughput, then run UDP at a low bitrate, stepping up incrementally while recording loss/jitter. Stop once loss climbs noticeably; do not overload the link.
5. **Simulate framing/reliability:** send UDP datagrams with transaction IDs. Implement ACKs for critical events, deadline-bounded retries, and receiver deduplication. Contrast with non-retransmitted snapshots.
6. **Compare VOD and real-time:** outline the same video delivered as reliable HTTP chunks vs. RTP/UDP. Document how each handles packet loss, buffering, and latency.
7. **Inspect WebRTC path:** check ICE candidate pair statistics or browser diagnostics to determine whether a session uses direct UDP or a TURN relay. Compare RTT and media quality.

Test only on machines and networks you control. Never generate high-rate UDP traffic on shared networks. When recording results, state the actual transport, bitrate, packet size, loss, jitter, RTT, and late-data policy.

## 19. Common Misconceptions

- **“UDP is always faster than TCP.”** False. Latency depends on path, congestion, processing, and buffering; UDP simply has fewer built-in transport mechanisms.
- **“Real-time applications never need reliable data.”** False. Some data has tight deadlines, while critical events still require confirmation and duplicate protection.
- **“When packets drop, UDP must retransmit.”** False. Base UDP does not retransmit; applications may drop, conceal, apply FEC, or selectively retry.
- **“TCP cannot be used for video.”** False. VOD and many streaming platforms use HTTP over TCP or QUIC because they buffer and need intact chunks.
- **“All video uses UDP.”** False. Video calls, interactive livestreams, and VOD have distinct requirements; transport depends on latency, scale, and architecture.
- **“QUIC is raw UDP.”** False. QUIC runs over UDP yet provides reliable streams, congestion control, security, and optional datagram extensions.
- **“RTP guarantees delivery.”** False. RTP supplies sequence numbers, timestamps, and media metadata; it does not guarantee delivery itself.
- **“Larger jitter buffers are always better.”** False. Larger buffers reduce underruns at the cost of higher latency.
- **“Retransmitting is always better than dropping packets.”** False. Packets arriving past their deadline can degrade experience more than missing data masked by concealment.
- **“UDP needs no congestion control.”** False. UDP applications must adapt rates appropriately to avoid causing network congestion.
- **“Games use UDP, so every event is unreliable.”** False. Games typically separate state updates from critical events and apply distinct reliability policies.
- **“A packet visible in a capture was definitely processed by the app.”** False. Firewalls, socket buffers, parsers, decoders, or deadlines can discard a packet before use.

## 20. Mastery Checklist

Before concluding the TCP vs. UDP comparison topic, check whether you can answer:

- [ ] How do latency, jitter, packet loss, and deadlines differ?
- [ ] Why does interactive voice usually fit RTP/UDP?
- [ ] How do jitter buffers and PLC handle late or lost packets?
- [ ] How does FEC differ from retransmission in recovery time and overhead?
- [ ] What information do RTP and RTCP provide?
- [ ] What problems do WebRTC's ICE, STUN, and TURN solve?
- [ ] Why can VOD typically use TCP or QUIC streams?
- [ ] QUIC runs over UDP, yet what semantics does it provide?
- [ ] Why do games drop old snapshots while keeping reliability for critical transactions?
- [ ] How do you build selective reliability over UDP without executing an event twice?
- [ ] Why do UDP applications still need congestion control?
- [ ] How do you use Wireshark/RTP analysis to distinguish loss, jitter, reordering, and buffer issues?

You have mastered this topic when you can choose a transport based on deadlines and data requirements, explain how apps handle loss/jitter, distinguish raw UDP from QUIC, and design sound reliability policies for media or gaming.

## Key Terms

| Term | Meaning |
|---|---|
| Latency | Time for data to travel from source to destination; interactive apps also examine RTT |
| Jitter | Variation in packet arrival times |
| Deadline | Cutoff time after which data is no longer useful to the application |
| Head-of-line blocking | Later data held back because earlier data has not arrived or been delivered in order |
| Jitter buffer | Buffer that reorders and plays media smoothly while absorbing arrival-time variance |
| PLC | Packet Loss Concealment; masking missing media segments |
| FEC | Forward Error Correction; redundant data enabling recovery of some errors/losses without retransmission |
| RTP | Protocol carrying real-time media with sequence numbers and timestamps |
| RTCP | Control and quality-reporting companion protocol for RTP |
| SRTP | Cryptographically protected RTP |
| WebRTC | Real-time communications technology suite for web and applications |
| ICE / STUN / TURN | Mechanisms for path discovery, NAT address discovery, and traffic relaying |
| QUIC | Transport running over UDP supporting reliable streams, congestion control, and security |
| QUIC DATAGRAM | Extension carrying unreliable datagrams within QUIC |
| Snapshot | Point-in-time state update, commonly used in games |
| Interpolation | Estimating intermediate states between received snapshots |
| Selective reliability | Confirming/retransmitting only those messages for which the application requires reliability |
