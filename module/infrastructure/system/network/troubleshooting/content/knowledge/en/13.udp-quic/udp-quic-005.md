# Analyzing Packet Loss, Jitter, and Data Ordering in UDP Applications

## Lesson Objectives

In the **UDP and QUIC** chapter of the **NETWORK_TROUBLESHOOTING** module, incidents involving voice, live video, gaming, DNS, telemetry streaming, or HTTP/3 are often described with terms like “packet loss,” “high jitter,” “stuttering,” and “out-of-order packets.” Those concepts **are related but not synonymous**. A packet can arrive late and become useless to a real-time application without ever being lost on the network; packets can arrive out of order and be reordered; and an application running over UDP may implement its own acknowledgments and retransmissions, as QUIC does.

This lesson guides you to observe at the right protocol layer and measurement point, cross-referencing **packet captures, interface counters, application logs, and receiver-side metrics** to isolate causes. The goal is evidence-based troubleshooting instead of increasing buffers, changing QoS, opening firewalls, or switching protocols on guesswork.

After this lesson, you will be able to:

- Distinguish **packet loss**, **jitter**, **packet reordering**, **duplicate packets**, and **late arrival** in a UDP flow.
- Explain why UDP **provides no delivery guarantee, ordering, or retransmission** at the transport layer, yet applications above it can implement those functions.
- Analyze **RTP sequence number** series, timestamps, SSRC, RTCP reports, jitter buffers, and lost/late data in real-time calls.
- Compare plain UDP applications with **QUIC**: packet numbers, ACK ranges, loss detection, PTO, reliable streams, and QUIC DATAGRAM.
- Collect evidence on Linux/Windows using read-only commands, bounded captures, and controlled active measurements.
- Distinguish wireless/radio faults, IP network faults, firewall/NAT issues, queuing, host receive buffers, and application-layer issues.
- Build an observation table, falsifiable hypotheses, and a verification plan before making configuration changes.

> **Principle:** “not seeing a packet in one pcap” is insufficient to conclude it was lost in transit; “out-of-order packets” is not data loss; and “high jitter” does not always mean packet loss occurred. You must know which side computed each metric, over what interval, and in what units.

## 1. Where Does a UDP Datagram Travel?

UDP transports **datagrams** between endpoints identified by IP and port. A typical UDP header contains source port, destination port, length, and checksum; **it has no sequence number, ACK, or sliding window like TCP**. In IPv4, UDP checksums follow specific rules, while IPv6 normally requires UDP checksums. However, a checksum only helps detect certain bit corruptions—**it does not tell which datagram in an application stream was lost**.

~~~text
Sending application
   |
   | frame / message / RTP / QUIC ...
   v
UDP socket on sender host
   |
   | IP:UDP datagram
   v
NIC / Wi-Fi / Switch / Router / NAT / Firewall / WAN
   |
   | may queue, drop packets, reorder,
   | IP fragment, or filter UDP
   v
NIC + UDP receive buffer on receiver host
   |
   | datagram reaches socket; may drop at host
   v
Receiving application
   |
   +-- recognize sequence/timestamp?
   +-- jitter buffer and deadline?
   +-- loss recovery coding / FEC?
   +-- decode, render, log, or respond?
~~~

The actual path may contain VPNs, overlays, load balancers, proxies, NAT, Wi-Fi, or multiple transport layers. Never assume **all application packets sharing an IP/port always follow the same physical path**, especially with ECMP, backup links, mobile networks, or QUIC connection migration.

### 1.1. Why Does UDP Not Automatically Detect Packet Loss?

If you send 100 UDP datagrams, the UDP layer **makes no promise** that the receiver will see all 100, in the exact order, or each only once. Therefore:

- From the UDP header alone, you **cannot** infer “datagram number 37 is missing,” because UDP has no generic sequence number.
- To detect missing or duplicate packets, the application or protocol above UDP needs an appropriate **identifier, sequence number, or transaction ID**.
- If the application uses FEC or sends redundant copies, network-level datagram loss can differ from final post-recovery data loss.
- If the application does not log sequences/timings, a pcap at **both ends** with distinguishing packet features for correlation can still verify whether specific packets departed and arrived; a single pcap is usually insufficient.

For example, DNS typically uses UDP, yet carries a **transaction ID** inside the DNS message to pair queries and responses; that **is not** a media stream sequence number. A DNS query receiving no response may also be caused by a silent resolver, firewall, lost query, lost reply, or application timeout.

### 1.2. Metrics by Layer

| Layer | Evidence Available | What Must Not Be Inferred |
| --- | --- | --- |
| L1/L2: cabling, Wi-Fi | CRC/FCS, link flaps, radio retries, RSSI/SNR, airtime | Wi-Fi retries = number of lost UDP packets |
| IP/UDP | Datagrams in capture, IP fragments, ICMP errors, UDP receive errors | UDP header natively carries sequence/loss rate |
| RTP/media | SSRC, sequence, timestamp, RTCP loss/jitter, jitter buffer | RTP loss = all viewer media data lost |
| QUIC | Packet numbers, ACKs, loss/PTO, RTT, stream/datagram metrics | One lost QUIC packet loses the same number of app bytes |
| Application | End-to-end latency, dropped video frames, audio concealment, missing game updates | All delay is network rather than decode/render/CPU |

**Always record the measurement source**: “server reports 3% packet loss by RTP sequence,” “client reports late frames in jitter buffer,” and “router reports 1,000 queue drops” are three different statements.

## 2. Distinguishing Loss, Jitter, Reordering, and Late Arrival

### 2.1. Packet Loss

A datagram is called **lost under a given measurement** when it was emitted at the sending point yet never appeared at the receiving point within a sufficient, properly defined observation window. For sequence-numbered applications, the receiver may observe a **sequence gap**. However, a gap may still be filled by a late-arriving packet, so over short intervals **do not equate a transient gap with permanent loss**.

Example:

~~~text
Sender side:    100 101 102 103 104 105
Receiver side:  100 101 103 104 105

Gap at 102 at measurement instant.
If wait window closes without seeing 102: receiver may conclude 102 is missing.
If 102 arrives after 103: that is reordering/delay, not necessarily loss.
~~~

When reporting a loss rate, state **the denominator, formula, and time window**. “3 missing packets out of 100 expected packets in a 10-second window” is far more meaningful than an unsourced “3% loss.”

### 2.2. Jitter

**Jitter** describes the **variation in delay** between packets, not simply high latency. A path with a steady 80 ms delay can have low jitter; a path whose delay swings 10 → 120 → 20 ms can degrade a call even if average RTT is not very high.

Specify which type of jitter is meant:

- **One-way delay variation:** variation in one-way transit time between packets. Measuring absolute one-way delay requires clock synchronization at both ends; measuring inter-arrival spacing relative to send spacing can use timestamps/sequences in compatible clock units.
- **RTP interarrival jitter:** an estimate derived from the difference between arrival spacing and transmit timestamps as defined by RTP; **it is not simply the standard deviation of ping RTT**.
- **RTT variation:** round-trip time variation in ICMP/TCP/QUIC probes. This is a related metric, not a direct substitute for one-way RTP jitter.
- **Application jitter buffer delay:** extra playout buffering delay added to smooth arrival variation, which can raise total latency.

If a tool reports “jitter=10,” ask: **10 ms or 10 timestamp units?**, from RTP, iperf, or RTCP, measured on the receiver or sender, and over what window.

### 2.3. Packet Reordering

**Reordering** occurs when packets reach the receiver in a different order than sent. Example:

~~~text
Sender:    200 201 202 203 204
Receiver:  200 202 201 203 204
~~~

If the receiver can reorder 201 and 202 before the deadline, **no application data is lost**. However, if the deadline already passed when 201 arrives, real-time media may discard 201 to keep playing 202; the user still hears/sees a glitch even though packet 201 arrived.

Reordering can stem from multipathing, queuing, parallel processing, lossy measurement taps, lower-layer retransmissions, or applications emitting packets out of expected schedule. **Do not claim ECMP is the cause** merely because two sequence numbers swapped; measure the exact flow and path.

### 2.4. Late Arrival and Duplicates

- **Late arrival:** a packet arrives **after its useful application deadline**, such as after a voice frame's playout time. It may be logged as a “late discard” rather than network loss.
- **Duplicate:** the same data unit/sequence appears multiple times at the receiver. The source may intentionally resend, an upper layer may retransmit, FEC/duplication may be active, or the capture tap may duplicate packets; **not every duplicated packet on the wire is a network fault**.

Example:

| Packet | Scheduled Media Playout | Arrived at Receiver | Application Outcome |
| --- | ---: | ---: | --- |
| 10 | 100 ms | 80 ms | On time |
| 11 | 120 ms | 108 ms | On time |
| 12 | 140 ms | 165 ms | Late arrival, may be discarded |
| 13 | 160 ms | 145 ms | On time, arrived before 12 |
| 14 | 180 ms | Not seen in window | Missing within measurement window |

This is **illustrative data**. Packet 12 was not lost on the wire yet may be lost for media playout; packet 13 arrived out of order ahead of 12. For packet 14, permanent loss cannot yet be confirmed if the observation window is still open.

## 3. Jitter Buffers and Real-Time Experience

A **jitter buffer** briefly holds early-arriving packets to restore order and steady pacing, at the cost of added latency. Buffer depth may be fixed or adaptive depending on the system.

~~~text
Sender                Network (variable delay)      Receiver
RTP 1  ------ 20 ms -------------------------------> [1]
RTP 2  ------ 45 ms ----------------------------------> [2]
RTP 3  ------ 90 ms ----------------------------------------> [3] (late?)
RTP 4  ------ 25 ms -------------------------------> [4]
                                                        |
                                             jitter buffer / playout
                                                        |
                                             Play by timestamp/deadline
~~~

Increasing the jitter buffer:

- **Can reduce late-frame drops** under moderate path delay variation.
- **Can raise end-to-end latency**, degrading interactive conversations or gaming.
- Cannot fix severe packet loss, codec errors, starved CPU, expired NAT mappings, or sustained congestion.

Therefore, do not “just increase the buffer” when audio stutters. First check **packet arrival, jitter, fraction lost, late discards, concealment, and playout delay**; clarify whether metrics come from the final receiver or an intermediate gateway.

### 3.1. Network Loss Differs From Application Loss

For example, out of 1,000 valid-sequence RTP packets:

- The receiver observes 980 packets before the stats window closes.
- Among those, 20 arrive too late to play.
- Another 20 do not arrive within the window.

You may state **20 packets missing by sequence in the window**, **20 packets received but discarded as late**, and **40 packets unavailable for playout**, provided the system confirms those sets are disjoint. Do not lump all 40 into “4% network loss,” since the 20 late packets still arrived over the network; FEC/concealment can also alter perceived quality.

## 4. Analyzing RTP: Sequence, Timestamp, SSRC, and RTCP

**RTP (Real-time Transport Protocol)** typically runs over UDP for media. RTP includes **sequence number**, **timestamp**, and **SSRC** (Synchronization Source) fields. They help identify loss, duplicates, reordering, and expected playout times, provided their roles are understood accurately:

| Field | Meaning | Common Pitfall |
| --- | --- | --- |
| RTP sequence number | Increments per RTP packet from one source; typically 16-bit and **wraps around** | Treating 65535 → 0 rollover as 65,535 lost packets |
| RTP timestamp | Reflects media sampling instant/cadence according to **the payload type's clock rate** | Assuming timestamp delta always equals milliseconds or packet count |
| SSRC | Distinguishes synchronization sources in an RTP session | Mixing sequences from two SSRCs into one series |
| Payload type | Identifies media interpretation per profile/negotiation | Assuming every payload type uses the same clock rate |
| RTCP Receiver Report | Can provide fraction lost, cumulative packets lost, interarrival jitter, and other stats | Treating an aggregate report as a real-time packet-level trace |

16-bit RTP sequences require handling **rollover, restarts, SSRC changes, and late arrivals** when computing expected vs. received. Different software reporting RTP loss may use different windows and algorithms; check tool documentation before comparing two products.

### 4.1. Example Distinguishing Loss and Reordering via RTP

~~~text
SSRC=0x11223344 remains constant in this example.
Arrival time     RTP Seq    Transient State
00.000 s         1000       start
00.020 s         1001       in order
00.041 s         1003       1002 missing so far
00.052 s         1002       arrived later than 1003
00.060 s         1004       complete from 1000 to 1004
~~~

If the playout window for 1002 is still open when it arrives at 0.052 s, the receiver can reorder it without dropping media. If 1002's deadline already expired, the receiver may log a **late discard** even though no sequence remained missing. **A transient gap at 1002 is not enough to record network loss.**

### 4.2. RTP Interarrival Jitter Formula

For two packets `i`, `j` from the same source, RTP measures transit-time variation in timestamp units:

~~~text
S_i, S_j : RTP timestamps of packets i and j
R_i, R_j : receiver arrival times, converted to the same RTP clock units

D(i,j) = (R_j - R_i) - (S_j - S_i)

J <- J + (|D(i,j)| - J) / 16
~~~

This is the smoothed filter defined for RTP interarrival jitter. **J is normally reported in timestamp units**; converting to seconds/milliseconds requires knowing the actual clock rate. For example, at a 90,000 Hz RTP clock for a compatible video stream: `J=900` timestamp units equals roughly **10 ms**, *if* the actual clock rate is indeed 90 kHz. Never assume every audio stream uses 90 kHz.

The formula uses **differences in arrival times between packets** and differences in RTP timestamps, so it does not require absolute clock synchronization between sender and receiver like one-way absolute delay measurements. Still, clock rate and sampling data must be accurate; a packet capture at an intermediate hop measures jitter at **that hop**, not necessarily at the final receiver.

### 4.3. RTCP Reports Do Not Replace PCAPs

RTCP reports give **the receiver's perspective** and are usually interval summaries. Faults occurring after the receiver report point, in the decoder/playout, or on downstream networks may not appear fully in reports. In a call traversing multiple media relays/SFUs, verify **which two endpoints** the report measures between, which SSRC, and which time window.

If RTCP shows rising fraction lost, compare RTP packet-level traces, receiver jitter buffers, SSRC changes, roaming events, and media-server uplinks. Do not conclude “the Internet is losing 5%” if the report measures only one leg or includes app-level frame dropping policies.

## 5. Where Is UDP Packet Loss Happening? Separating Drop Points

A UDP datagram can vanish at multiple layers:

| Segment or Component | Typical Signals | Low-Impact Check |
| --- | --- | --- |
| Wi-Fi/radio | Low SNR, high radio retries, roaming, busy airtime | AP/client stats, RSSI/SNR, link logs |
| NIC/cabling/switch | CRC/FCS, link flaps, interface RX/TX drops | Counters and logs in same window |
| Router/queues/QoS | Rising drop counters, tail drops, high queue delay | Queue/ACL/QoS counters, telemetry |
| Firewall/NAT | UDP policy drops, mapping timeouts, ICMP unreachable | Firewall logs, NAT table per flow, two-ended captures |
| IP fragmentation/PMTU | Small packets pass, large payloads vanish, reassembly errors | MTU, ICMP Fragmentation Needed/Packet Too Big, captures |
| Host kernel/socket | UDP receive buffer overflow, checksum errors, full socket queues | OS UDP counters, socket memory, CPU, and app reads |
| Application | Bad sequence logic, slow processing, deadline/late discards, decoder errors | Receiver logs, timestamps, queues, dropped frames |
| Capture tool | SPAN overload, kernel pcap drops, wrong filter | Capture stats, alternate tap, offloads |

### 5.1. UDP Socket Receive Buffer and Slow Application Reads

Suppose datagrams **enter the receiver's NIC**, yet the application fails to drain them fast enough from the socket. The kernel may drop datagrams because the socket buffer is full. Then:

- A capture near the NIC **sees the packets arriving**.
- The application still reports **missing sequences**, because packets never reach the process via the socket.
- Linux counters such as `UdpRcvbufErrors` may increment.

This is not evidence that a router dropped packets. Compare **NIC, UDP counters, socket queues, and application logs**, verifying counters rise at the exact time and load; kernel counters are often **host/namespace-wide**, not automatically scoped to a single socket.

### 5.2. Firewall/NAT and UDP's “Connectionless” Nature

UDP lacks TCP's three-way handshake. Firewalls/NATs typically maintain temporary flow state when seeing datagrams pass, and **mappings can expire during idle periods**. For voice/gaming/QUIC apps, return traffic may be dropped after idle if the mapping expires.

To check:

1. Record source/destination IP:port **pre- and post-NAT** if applicable.
2. Check idle duration, NAT mapping timeout, and matching drop logs for that flow.
3. Compare packets sent from client with packets arriving at server, then server replies and client receipts.
4. Do not blindly open UDP/443 or wide port ranges on firewalls; adjust policies/keepalives only after verifying design and impact.

**An unresponsive UDP port is not necessarily “closed.”** Sending an arbitrary UDP datagram and seeing no response can be completely normal if the service expects a valid message format or if firewall/app intentionally stays silent.

### 5.3. Fragmentation and PMTU

A large UDP datagram may undergo **IP fragmentation** on some IPv4 paths (depending on DF flag, devices, and MTU), or fail when unable to fit PMTU. In IPv6, routers do not fragment packets in flight; Path MTU Discovery and endpoint handling differ from IPv4. Losing a single fragment prevents **reassembling the whole datagram**, creating apparent packet loss even though most fragments arrived.

Signs:

- Small datagrams succeed; large datagrams receive no response.
- Logs/captures show ICMPv4 Fragmentation Needed or ICMPv6 Packet Too Big if allowed through.
- Counters show IP reassembly failures, fragment drops, or captures show partial fragments.
- IP fragments face different filtering rules across firewalls/NATs.

Do not blindly lower MTU end-to-end or block all ICMP for “security” before analyzing. Certain ICMP errors are essential for PMTU; blocking them can stall large data flows.

## 6. Understanding QUIC Accurately: UDP With Upper-Layer Reliability

**QUIC** operates over UDP, yet it is not “plain un-ACKed UDP.” QUIC implements **packet numbers, ACK frames, loss detection, RTT estimation, congestion control, information-level retransmission, and streams**. HTTP/3 normally uses QUIC, though you cannot infer every UDP/443 packet is HTTP/3; it may be another QUIC app or another protocol using UDP/443.

~~~text
HTTP/3 or QUIC application
   |
   +-- QUIC streams (reliable, ordered byte delivery per stream)
   +-- QUIC DATAGRAM (if supported: payload without guaranteed retransmission)
   |
   v
QUIC transport: packet numbers, ACKs, loss recovery, crypto
   |
   v
UDP / IP / NIC / network
~~~

### 6.1. QUIC Packet Numbers Differ From RTP Sequences

- QUIC numbers packets within separate **packet number spaces** per protocol rules, such as Initial, Handshake, and Application Data in QUIC v1.
- Packet numbers normally **increase and are never reused within the same number space**. When information must be resent, QUIC creates a **new packet with a new packet number** rather than simply resending “a duplicate with the same packet number.”
- ACK frames can carry **ranges** acknowledging received packets, enabling gap detection.
- Un-ACKed packets can be **declared lost** by packet-threshold/time-threshold algorithms; **PTO (Probe Timeout)** sends probes when progress stalls, which does not automatically mean the original packet was lost.

Illustrative example:

~~~text
QUIC Sender                QUIC Receiver
PN=100  -----------------> received
PN=101  ------X           (not received before deadline)
PN=102  -----------------> received
        <---------------- ACK ranges for 100 and 102
PN=103  -----------------> carries needed info from PN 101
        <---------------- ACK for 103
~~~

Do not interpret `PN=103` as a byte-for-byte duplicate of `PN=101`. QUIC recovers **the information from ack-eliciting frames that need recovery**, while ACK/PADDING/DATAGRAM and other frames follow their own rules. QUIC does not retransmit a QUIC packet under the same packet number the way TCP retransmits sequence byte ranges.

### 6.2. QUIC Streams and Ordering

QUIC streams provide **reliable, ordered byte streams within each individual stream**. Two streams deliver application data independently in order; losing a QUIC packet carrying Stream A data **does not necessarily stall Stream B**, avoiding cross-stream head-of-line blocking found on a single TCP connection. However, streams still share congestion control, network path, and resources; heavy packet loss can degrade performance across multiple streams.

**HTTP/3** uses QUIC streams for requests/responses and control streams per its specification. If audio/video uses QUIC DATAGRAM or WebTransport, application-level reliability/loss behavior differs from an HTTP response on a reliable stream.

### 6.3. QUIC DATAGRAM Is Not Guaranteed Retransmission

The QUIC DATAGRAM extension, when supported by both ends, carries application datagrams **without automatic QUIC retransmission like reliable stream data**. A DATAGRAM frame may sit inside an ACK-eliciting QUIC packet, yet **acknowledging that packet does not turn DATAGRAM frames into a reliable application delivery protocol**.

Accordingly:

| Payload Type | If the Packet Carrying It Is Lost | Impact to Check |
| --- | --- | --- |
| QUIC STREAM | Unacknowledged stream data can be resent in a new QUIC packet via loss recovery | Stream byte delay, throughput, app-set stream deadlines |
| QUIC DATAGRAM | QUIC does not retransmit lost DATAGRAM frames by default | App decides whether to drop, apply FEC, or use custom recovery |
| RTP over UDP | UDP does not retransmit RTP; app may use NACK/RTX/FEC per profile | Late packets, jitter buffer, media concealment |
| Custom UDP messages | Depends on whether app defines sequences/ACKs/retries | Read actual protocol spec and logs |

Do not take `QUIC lost packets = X` and claim “X HTTP requests were lost.” An HTTP/3 request may live in a stream whose data recovered cleanly, with only increased latency or a missed app deadline.

### 6.4. Encrypted QUIC: What Can a Packet Capture See?

QUIC encrypts most transport and application metadata; an ordinary pcap can identify **UDP 5-tuple, length, timing, certain header fields, and packet types depending on QUIC version/dissector capability**, yet typically **cannot read ACK ranges, STREAM frames, or DATAGRAM payloads** without appropriate decryption capability.

- Do not assume Wireshark automatically displays full **QUIC packet numbers** or ACKs for encrypted data from a raw UDP capture.
- When authorized and using proper key export/telemetry mechanisms, deeper QUIC inspection is possible; collecting key logs **is highly sensitive**, must follow security procedures, and must never be uploaded to public channels.
- Prefer authorized **qlog, QUIC transport metrics, and client/server logs**, where supported, to analyze packet loss, PTO, RTT, and streams/datagrams.
- QUIC can use Connection IDs to maintain sessions across certain address/port changes (connection migration); do not correlate flows strictly by 5-tuple when migration occurs.
- The **spin bit** (if present and enabled) provides only a rough RTT estimate in certain cases, is not guaranteed to be present, and does not directly reveal jitter or media loss.

**Do not confuse** TLS over TCP with TLS integrated inside QUIC: commands built for TLS-over-TCP cannot directly test QUIC/HTTP/3 handshakes. QUIC performs a TLS 1.3 handshake inside QUIC CRYPTO frames, not over a TCP/443 stream.

## 7. From Packet Loss to User Experience: RTP vs. QUIC

| Question | Real-Time RTP/UDP | QUIC/HTTP/3 or QUIC App |
| --- | --- | --- |
| How is missing data detected? | RTP sequence/SSRC, receiver stats, RTCP | QUIC packet numbers/ACK ranges; stream offsets and app metrics |
| Is there automatic retransmission? | Not in UDP; RTP profile/app may use NACK/RTX/FEC | QUIC recovery for reliable data; not by default for DATAGRAM |
| What if data arrives late? | Jitter buffer may discard frames past playout deadline | Streams can still deliver all bytes though past app deadline; DATAGRAM depends on app |
| How is jitter measured? | RTP interarrival jitter, playout stats, and timing | QUIC RTT/RTT variation, app-specific arrival timing; no single universal “RTP jitter” across all QUIC |
| Out-of-order packets? | Receiver reorders via RTP sequence/timestamp | QUIC handles packet reordering and orders stream bytes by offset; DATAGRAM handled by app |
| Is a capture enough to inspect? | Unencrypted RTP is readable; SRTP encrypts media yet leaves some metadata visible depending on format | Most transport frames are encrypted; need authorized logs/keys for details |
| End symptom | Audio/video glitches, concealment, freezes, voice delay | Slow/timed-out HTTP/3, stream stalls, real-time app datagram loss |

**Do not mix units**: RTP jitter uses timestamp clock units, QUIC RTT variance uses time units, and iperf UDP jitter uses its own measurement definition. You cannot compare “RTP jitter=900” against “QUIC RTT var=20 ms” without normalizing both definitions and units.

## 8. Safe Measurements on Linux

Documentation IP ranges such as `192.0.2.20` **are not live targets**. In practice, use the IP/port of an endpoint you are authorized to investigate, the right interface, container/VM, and application network path.

### 8.1. Reading Routes, Interfaces, and UDP Sockets

~~~bash
date -u '+UTC %Y-%m-%dT%H:%M:%SZ'

# Confirm actual interface and route selected toward peer.
ip -br link
ip route get 192.0.2.20

# Aggregate interface counters; use only to detect growth over time.
ip -s link show dev enp3s0

# Open UDP sockets (options/details vary by iproute2 version).
ss -uan

# Aggregate UDP/IP counters, when netstat/nstat utilities are installed:
netstat -su
nstat -az | grep -E 'UdpInErrors|UdpRcvbufErrors|UdpInCsumErrors|IpReasmFails'
~~~

**Limitations:** `netstat`, `nstat`, and `ss` are not guaranteed to be installed everywhere; counter names vary by kernel. Rising `UdpRcvbufErrors` or `IpReasmFails` signals a condition to investigate, **not proof** that the fault belongs to a specific UDP flow if counters are host-wide. Sample at two timestamps aligned with load.

If NIC CRC/FCS errors increase, investigate the physical link; if Wi-Fi radio retries rise, check RSSI/SNR, channel utilization, and roaming. Never conflate counters across layers.

### 8.2. Short Capture Scoped to the Exact Flow

Example for a QUIC/HTTP/3 app using UDP port 443 at `192.0.2.20`:

~~~bash
# Observe at most 15 seconds or 250 packets, bounding the tap.
# Replace enp3s0, IP, and port with verified values.
sudo timeout 15 tcpdump -ni enp3s0 -c 250 -s 128 \
  'udp and host 192.0.2.20 and port 443'
~~~

If an RTP app uses other UDP ports, **do not assume** media runs on port 443; filter by the **ports confirmed by signaling/logs**. RTP may use dynamic ports, traverse TURN/SFU/relays, or be multiplexed by custom rules; verify dynamically rather than scanning all ports.

`-s 128` trims recorded payload but does not guarantee stripping sensitive metadata/fields. UDP captures can contain hostnames, media headers, and payload bits. Never store/post pcaps containing customer data outside authorized locations.

**When the capture ends**, check tool/kernel dropped-packet statistics (if reported) and verify the interface; if the trace itself dropped packets, you cannot call missing packets network loss.

### 8.3. Using Wireshark Within Its Limits

Reference display filters:

~~~text
udp
ip.addr == 192.0.2.20 && udp.port == 443
rtp
rtcp
quic
~~~

These filters help only when dissectors recognize the protocol. Arbitrary UDP datagrams are not automatically recognized as RTP; they require port mapping, signaling, or conditional Decode As. **SRTP** streams hide media content; QUIC is encrypted, leaving many loss/ACK fields unavailable in a plain pcap.

For RTP, if supported, use **Telephony → RTP → RTP Streams / Stream Analysis** to examine sequence gaps, jitter, loss, duplicates, and clock rate. Record SSRC, payload clock rate, time window, packet count, and capture point. Cross-check results with the receiver app/RTCP rather than concluding from one stats window.

For QUIC, prefer qlog or sender/receiver telemetry for packet numbers, ACKs/loss, PTO, congestion, and stream events. Note that QUIC decryption support varies across Wireshark versions.

## 9. Tools and Measurements on Windows

In Windows PowerShell:

~~~powershell
[DateTime]::UtcNow.ToString("yyyy-MM-ddTHH:mm:ss.fffZ")

# Interfaces, adapter status, and link speeds.
Get-NetAdapter | Select-Object Name, Status, LinkSpeed

# Interface counters; replace "Ethernet" with actual adapter name.
Get-NetAdapterStatistics -Name "Ethernet"

# UDP endpoints reported by the operating system.
Get-NetUDPEndpoint |
  Select-Object LocalAddress, LocalPort, OwningProcess

# Host-wide UDP statistics.
netstat -s -p udp

# Routes and addresses to determine path to endpoint.
Get-NetIPConfiguration
route print
~~~

`Get-NetUDPEndpoint` shows local UDP sockets, not whether a peer/flow received all datagrams. `netstat -s -p udp` is an aggregate stat influenced by many apps. If packet captures are needed using organization-approved tools, restrict adapter/filter/duration and protect trace files; enabling system-wide tracing or changing NIC drivers requires approval, not ad-hoc initial diagnostics.

**Do not use `ping` alone to diagnose UDP applications:** ping uses ICMP Echo, which may be rate-limited/blocked differently from actual UDP ports. Likewise, TCP port 443 working does not prove UDP/443 or QUIC works.

## 10. Active Measurements: When Can iperf3 UDP Be Used?

When **active test hosts are available at both ends** and load generation is authorized, `iperf3` can measure UDP throughput, loss, and jitter for a **synthetic test flow**. This is not a passive test; it injects traffic and can worsen an already congested network.

Example **strictly for labs or approved maintenance windows**, where `192.0.2.20` already runs an authorized `iperf3` server on its control/test port:

~~~bash
# Illustrative only: 10 seconds of UDP at a low 1 Mbit/s target rate.
# Must confirm server, authorization, port, and baseline load before running.
iperf3 -c 192.0.2.20 -u -b 1M -t 10 --get-server-output
~~~

**Notes:** `iperf3` has its own session control, payload formatting, and metrics; UDP tests still use TCP control traffic and do not fully represent RTP/QUIC. Jitter/loss results apply strictly to **that test path, direction, bitrate, packet size, and timestamp**. Never compare `iperf3` loss with RTP loss on a different port, DSCP, size, or time and claim the application is misreporting metrics.

Before testing, define:

1. Authorized test endpoints, IPs/ports, and real VLAN/VPN/NAT.
2. Test direction **A → B**, and whether the reverse direction needs a separate test.
3. Target bitrate, payload size, duration, schedule, and max attempts.
4. Abort criteria if packet loss/latency or resource utilization spikes.
5. How results compare to live traffic and test limitations.

**Never run continuous synthetic traffic, broad UDP port scans, or packet-flood tools** during a live incident without an approved plan.

## 11. Testing HTTP/3/QUIC Rather Than Inferring From UDP/443

A server can support HTTPS over **TCP/TLS/HTTP/2** with or without **QUIC/HTTP/3**. If browsers fall back to HTTP/2, a webpage loading does not prove QUIC is functioning.

With a cURL build supporting HTTP/3 (verify features first), test a safe read request:

~~~bash
# Check whether build supports HTTP/3.
curl -V

# Example diagnostic GET; run only on authorized endpoints.
# --http3-only requires HTTP/3 without falling back per curl version behavior.
curl --http3-only --silent --show-error \
  --output /dev/null --connect-timeout 3 --max-time 12 --retry 0 \
  --write-out 'remote_ip=%{remote_ip} http_version=%{http_version} code=%{http_code} total=%{time_total}s\n' \
  'https://api.example.test/health'
printf 'curl_exit=%s\n' "$?"
~~~

If cURL **does not support `--http3-only`**, the option failure **is not** evidence of a QUIC server fault. If UDP/443 fails while TCP/443 HTTPS succeeds, investigate the UDP path, server QUIC listener, Alt-Svc, firewalls/NAT, client version, and QUIC logs. Conversely, an HTTP/3 failure can stem from TLS/QUIC handshake/ALPN or application errors rather than packet loss.

Compare identical hostnames/IPs, timestamps, HTTP statuses, and routing; **do not pass `--insecure`** to skip certificate validation. When DNS returns multiple IPs, record the IP cURL actually connected to, since HTTP/3 and HTTP/2 may pick different endpoints.

## 12. Evidence-Based UDP Incident Analysis Workflow

### Step 1 — Define the Application Symptom

Record exact **service**, endpoint, source/destination IP:port, network/VLAN/VPN, protocol over UDP (RTP, QUIC, DNS, game protocol...), security mechanism, observation point, and UTC timestamp. Distinguish whether users report **audio dropouts**, **lag**, **video artifacts**, or **disconnects**.

### Step 2 — Collect Raw Receiver-Side Metrics

Prioritize receiver logs: RTP sequence gaps, SSRC, fraction lost, jitter, late arrivals, buffer drops; or QUIC qlog/metrics: packet loss, RTT, PTO, ACKs, stream stalls, DATAGRAM drops. If the application has no sequence numbers, identify what tool/capture can correlate specific packets; never fabricate a loss rate from raw UDP byte counters.

### Step 3 — Verify Metric Types and Windows

Record **units, denominators, time windows, and computing side**. RTP J may use timestamp units; ping measures RTT; Wi-Fi retries are Layer 2 retries; QUIC lost packets reflect loss-recovery algorithms. Never plot metrics on the same axis without proper normalization.

### Step 4 — Read Routes, Interfaces, and Available Counters

Read NIC RX/TX errors, drop counters, UDP `RcvbufErrors`, AP radio/SNR, router queue/QoS, firewall/NAT logs, and CPU/app state. Compare **deltas over the same window**, rather than using weeks-old cumulative totals to explain a current outage.

### Step 5 — Short Captures and Two-Ended Correlation When Needed

If network packet loss is suspected, capture at sender and receiver over a short window; record filters, timestamps, capture drops, NAT translations, and offloads. Match datagrams or RTP sequences. If the sender sees packets that the receiver capture misses, evaluate capture completeness and intermediate links; if the receiver capture sees packets missing in the app, suspect kernel socket/app drops.

### Step 6 — Separate Loss From Reordering and Late Arrival

A transient sequence gap may fill in. Track **when late packets arrive** relative to playout/application deadlines. For QUIC, read ACKs/loss in qlog and separate reliable stream data from DATAGRAMs; QUIC's “lost packet” label does not automatically mean the app lost bytes.

### Step 7 — Pick Low-Impact Discriminating Tests

For example, to distinguish **weak Wi-Fi** from **undersized server receive buffer**:

- Compare radio retries/SNR/airtime between affected and control locations.
- Check whether receiver pcap saw datagrams arrive alongside UDP `RcvbufErrors`/socket queue stats at the exact timestamp.
- If packets reached the NIC and the kernel dropped them at the receive buffer, changing Wi-Fi channels lacks evidence.
- If loss occurs over radio with poor RSSI/SNR and rising AP counters, focus on coverage/interference/backhaul, still using controls.

### Step 8 — If Changes Are Needed, Only Modify Per Tested Hypothesis

Before changing QoS/DSCP, MTU, UDP buffers, NAT timeouts, AP channels, jitter buffers, or QUIC settings, record previous settings, scope, success criteria, rollback conditions, and approver. Change one variable at a time when possible, compare the same flow/endpoint, and re-measure **before vs. after** under equivalent conditions.

## 13. Practice Scenarios: Separating Root Causes

### Scenario A — Video Stutters: Is the Receiver Missing Sequences or Just Late?

Receiver reports:

~~~text
RTP SSRC=0x11223344, seq in arrival order:
2000, 2001, 2003, 2004, 2002, 2005

Packet 2002 arrived 48 ms after 2003
Playout deadline for 2002 had already passed on arrival
~~~

**Observation:** 2002 arrived **out of order and late**, yet did reach the receiver. **Proportional conclusion:** late discard can explain a dropped frame; do not log 2002 as network packet loss when it appeared at the receiver. Next checks: jitter buffer, transit delay variation, Wi-Fi/queues, and timestamps; consider adaptive buffering with evidence, mindful of conversational latency.

### Scenario B — App Misses Packets, Yet Receiver Capture Has All of Them

~~~text
Capture on receiver NIC: sees RTP seq 5000..5999
Application reports 3% missing sequences in that range
UdpRcvbufErrors on receiver rises during the exact window
Application CPU / receive queue high
~~~

**Interpretation:** signals indicate packets **reached the host yet were lost in the kernel/socket/app segment**. Verify capture completeness and exact flow matching; inspect socket buffers, CPU, scheduler, app read behavior, and logs. **Do not conclude** a router dropped 3% solely from application counters.

### Scenario C — Weak Wi-Fi and Rising RTP Loss

A Wi-Fi call sees RSSI drop as a user walks into a conference room, radio retries spike, and media jitter and late discards climb; the same device near the AP works smoothly.

**Hypothesis:** radio signal/airtime instability may delay or drop frames, leading to late media. **Controls:** track the same BSSID/channel, SNR, airtime, backhaul, receiver sequences, and timestamps; separate Wi-Fi Layer 2 retries from RTP packet loss. Do not immediately boost transmit power or force the whole network onto 2.4 GHz.

### Scenario D — QUIC Detects Lost Packets, Yet HTTP/3 Still Delivers Full Content

Client QUIC qlog records some packets marked lost, ACK ranges confirm others, and transport recovers stream info in new packets; the HTTP/3 response completes, though total duration increased.

**Interpretation:** **recovery succeeded** for stream data, while lost/delayed packets likely contributed to latency. Do not log “HTTP response lost” just because QUIC lost packets. Next checks: analyze RTT/PTO/congestion and stream timeline, server processing time, and request ID; determine how much delay came from network vs. backend.

### Scenario E — UDP/443 Fails After an Idle Period

A QUIC app connects cleanly on launch, yet after an idle period, return packets fail to reach the client. Firewall/NAT logs show the UDP mapping expired.

**Priority hypothesis:** UDP mapping idle timeout or return-path policy. **Next steps:** compare NAT flows pre/post-idle, 5-tuple, Connection ID/migration, QUIC transport logs, and policy; adjust keepalives/NAT timeouts only per system requirements, resource limits, and rollback plan. Never open all UDP/443 simply because one flow hit idle expiry.

### Scenario F — Small Packets Succeed, Large Packets Vanish

UDP telemetry with small payloads crosses the WAN cleanly, while large datagrams vanish; packet captures show fragments or routers report PMTU, and the receiver logs reassembly failures.

**Hypothesis:** fragmentation/PMTU/ACL affecting fragments or large packets. **Further evidence:** actual IP packet sizes, DF/MTU, ICMP Fragmentation Needed/Packet Too Big, fragment loss, reassembly counters, and tunnel overhead. Do not lower MTU on every interface before locating the bottleneck hop.

### Scenario G — QUIC DATAGRAMs Drop While Reliable Streams Stay Healthy

A WebTransport/QUIC app sends control data on reliable streams and real-time events via DATAGRAMs. Streams arrive completely in order, yet the app sees missing DATAGRAMs.

**Conclusion:** lost/delayed DATAGRAMs do not contradict reliable stream completion, because the two payload types use different delivery semantics. Inspect application datagram IDs/deadlines, QUIC metrics, and receiver logs; never use stream ACK rates to infer how many DATAGRAMs the app received.

### Scenario H — iperf3 Shows Low Jitter, Yet Calls Still Stutter

A UDP `iperf3` test in the server room reports low jitter, while Wi-Fi users in a meeting room report high RTP jitter/late discards during meetings.

**Limits:** the two measurements differ in location, port, packet size, time, protocol, and airtime. There is no contradiction. Measure on **the actual user device/path** using RTP receiver logs, radio stats, and short controlled tests; never use a server-room `iperf3` run to prove user Wi-Fi is fault-free.

## 14. UDP/QUIC Evidence Report Template

~~~text
Incident ID / recorder:
UTC timestamp and impact window:
Application / symptom / verbatim error message:
Protocol over UDP: RTP / SRTP / QUIC STREAM / QUIC DATAGRAM / DNS / custom:
Client/source IP:port, server/destination IP:port, IPv4/IPv6:
VLAN, Wi-Fi BSSID, VPN, NAT, overlay, proxy/relay:
Sender / receiver / gateway observation points and clock sync:
Flow identifier: RTP SSRC, RTP seq / QUIC CID, stream ID, or app ID:
Metric units, loss formula, jitter formula, late-drop definition, window:
Packet counts expected / received / missing / duplicate / late / reordered:
RTP clock rate / RTCP report / jitter buffer stats if any:
QUIC RTT, ACK ranges, loss, PTO, stream/dgram metrics if any:
NIC errors/drops, kernel UDP receive errors, CPU/socket buffer:
Wi-Fi RSSI/SNR/airtime/retries, network queue/ACL/NAT logs:
MTU/fragmentation/reassembly and ICMP errors if any:
Two-ended captures: filters, packet counts, drop stats, clocks:
Observations E1/E2/E3, sources, and timestamps:
Hypotheses H1/H2, falsifiers, confidence level:
Next low-impact test, limits, and approver:
Changes made, prior config, rollback steps:
Re-measurement results under equivalent conditions:
Scoped conclusion and next steps:
~~~

A careful report should state:

> Between 02:10–02:12 UTC, the receiver of Call A logged 12 RTP sequence gaps out of 1,200 expected packets; 5 of those packets arrived late and were discarded by the jitter buffer before playout. Client and receiver captures lack sufficient evidence for the remaining 7 packets. Data shows media impact from missing/late packets at the receiver, though whether the 7 dropped on the network or host is undetermined. Need two-ended correlation for the same SSRC plus UDP receive buffer and RF stats inspection.

This report **avoids attributing all 12/1,200 = 1% to network loss** when late arrivals are known and two-sided proof is incomplete.

## 15. Practice Exercises and Answers

### Exercise 1 — Does the UDP Header Have a Sequence Number?

An app sends 100 UDP datagrams and the receiver gets 96. Can you inspect the UDP header directly to identify which four datagrams are missing?

**Answer:** no. UDP has no generic sequence number field. You need application-protocol identifiers like RTP sequences, custom message IDs, readable QUIC packet numbers, or two-ended captures for correlation.

### Exercise 2 — Reordering or Loss?

Sender transmits RTP sequences 101, 102, 103; receiver observes 101, 103, 102 within the reorderable window. What should you report?

**Answer:** **reordering** occurred, with no evidence of network loss since all three arrived. If 102 misses its playout deadline, an application-layer **late discard** may also occur; keep both metrics separate.

### Exercise 3 — Jitter vs. Average RTT

Path A has a steady 80 ms RTT; Path B has RTT fluctuating 15, 100, 25, 120 ms. Can you claim Path A has worse jitter because its average RTT is higher than Path B?

**Answer:** no. Jitter reflects **delay variation**, not average latency. Also avoid substituting RTT variation directly for one-way RTP interarrival jitter across differing measurement methods.

### Exercise 4 — Converting RTP Clock Rate

RTCP reports RTP interarrival jitter as 900 timestamp units. If that payload uses a 90,000 Hz clock rate, what is the approximate value in milliseconds?

**Answer:** `900 / 90000 = 0.01 s`, i.e., **10 ms**. If the payload has another clock rate, the conversion differs; never assume every RTP stream runs at 90 kHz.

### Exercise 5 — Does a QUIC Lost Packet Mean Lost Stream Data?

A QUIC client marks PN=201 lost, later sends PN=205 carrying the stream info to recover, and the server acknowledges it. The HTTP/3 response finishes.

**Answer:** no. QUIC can resend stream info in a packet carrying a **new packet number**; application data completes despite higher latency. Distinguish QUIC packet loss from final HTTP byte loss.

### Exercise 6 — Does QUIC DATAGRAM Auto-Retransmit?

A packet carrying a QUIC DATAGRAM frame is lost. Does QUIC automatically retransmit that frame by default like STREAM data?

**Answer:** **no**. QUIC DATAGRAM does not provide reliable retransmission by default; applications implement custom recovery if needed. Packet ACKs do not guarantee the app receives DATAGRAMs by deadline.

### Exercise 7 — App Reports Loss, Yet Host Capture Sees Packets

Receiver NIC capture sees all matching packets, yet `UdpRcvbufErrors` rises and the app reports missing sequences. What do you check first?

**Answer:** likely **kernel/socket drops** from receive buffers or slow process reads, alongside capture quality and CPU. There is no evidence a router dropped packets.

### Exercise 8 — Ping Works, UDP App Times Out

ICMP ping to the server succeeds, yet the UDP/5000 app times out. Does that prove the network permits UDP/5000?

**Answer:** no. ICMP Echo and UDP/5000 follow different policies and app logic. Verify valid UDP messages, server listeners, firewalls/NAT, logs, and flow packet captures.

### Exercise 9 — Changing the Jitter Buffer

Calls experience many late discards; a colleague proposes raising the jitter buffer across all devices. Should you deploy that immediately?

**Answer:** not yet. Evaluate arrival delay distributions, playout deadlines, jitter, RTT, packet loss, CPU, and latency requirements. Larger buffers reduce late discards at the cost of higher conversational delay; if testing, run a canary with criteria, limits, and rollback.

### Exercise 10 — Large Packets Drop, Small Ones Pass

An app sends 200-byte UDP smoothly, yet 2,000-byte datagrams fail through a tunnel. Which hypothesis comes first?

**Answer:** inspect **effective path MTU, IP fragmentation/reassembly, ICMP Fragmentation Needed or Packet Too Big**, and tunnel/firewall drop counters. Do not assume all UDP is blocked.

## 16. UDP and QUIC Isolation Checklist

- [ ] Recorded **exact UDP flow, endpoints, IP:port, UTC timestamp, network/VLAN/VPN/NAT**, and application protocol.
- [ ] Distinguished **packet loss, reordering, duplicates, late arrival, jitter, and application discards**.
- [ ] Avoided looking for sequences in UDP headers; used RTP/app IDs, QUIC metrics, or two-ended captures.
- [ ] When measuring RTP, inspected **SSRC, sequence rollover, timestamp clock rate, RTCP, and jitter buffer**.
- [ ] Recorded jitter units, loss rate denominator/direction; avoided mixing RTP jitter with RTT variation or iperf jitter.
- [ ] Understood QUIC has **ACKs/loss recovery/streams**, while QUIC DATAGRAM does not retransmit by default.
- [ ] Distinguished QUIC's **new packet numbers** during data recovery instead of calling them retransmitted old packet numbers.
- [ ] Accounted for QUIC/SRTP encryption and pcap limits; prioritized qlog/receiver metrics where needed.
- [ ] Checked NIC/radio/queue/firewall/NAT/socket buffers and measured **deltas** over the incident window.
- [ ] Checked large packets/MTU, fragmentation/reassembly, and ICMP errors when indicated.
- [ ] When locating loss, aligned sender/receiver captures, clocks, and capture drop stats.
- [ ] Selected **low-impact** measurements, avoided sustained production UDP tests, and protected sensitive data.
- [ ] Separated UDP transport issues from DNS, IP routing, TLS/HTTP, and backend faults.
- [ ] Stated evidence and limits in conclusions, keeping prior configs/rollback ready before changes.

**Lesson summary:** In UDP-based applications, a packet failing to arrive, arriving late, arriving out of order, or being discarded by the app can all produce similar symptoms yet require different remedies. RTP exposes sequence numbers and jitter at the media layer, while QUIC adds acknowledgments, loss detection, and reliable data recovery in new packets. For grounded isolation, measure **the right receiver, flow, unit, and window**, cross-reference packets with logs/network counters, and only then decide whether to tune buffers, QoS, NAT, MTU, or application configuration.
