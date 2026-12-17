# Measuring RTT, One-Way Delay, and Time Synchronization Requirements

## 1. Opening Scenario: Low RTT Yet the Application Is Still Slow

An application at a branch office calls an API in the data center. Running `ping` from the client to the server IP shows an **RTT of around 22 ms**, yet HTTPS requests occasionally take **700–900 ms** to receive the first byte. The operations team opens two `tcpdump` captures: one taken on the client, one on the server. When subtracting the timestamps between the two files, several packets yield a **negative 4 ms one-way delay**. One technician concludes the network is "going back in time"; another divides RTT by two and reports a client → server delay of 11 ms.

All three conclusions lack sufficient basis:

- **ICMP Echo RTT** is not HTTPS request completion time, because requests also involve DNS, TCP, TLS, proxies, queues, and application processing.
- **RTT/2** can only be an **estimate assuming symmetry**, not an independent measurement of the forward direction when paths and queueing can differ from the return direction.
- **Negative one-way delay** between two captures is usually a sign of **unnormalized clocks or timestamp points**, incorrect packet matching, or measuring at different layers, rather than packets actually traveling backward in time.

This lesson belongs to the **Network Performance** chapter of the `NETWORK_TROUBLESHOOTING` module. Following module objectives, we start from symptoms and blast radius, measure DNS/IP/routing/TCP/TLS/HTTP, and inspect packets and logs to isolate the cause **before making speculative configuration changes**.

### What Will You Be Able to Do After This Lesson?

1. Distinguish **round-trip time (RTT)**, **one-way delay (OWD)**, **response time**, **RTT across different layers**, **jitter/packet delay variation**, and **packet loss**.
2. Compute RTT from a single clock and compute OWD from **two clocks with known synchronization data**; recognize clock offset and drift.
3. Properly read the four-timestamp NTP/TWAMP formula, understand the **symmetric path assumption**, and recognize limits when inferring one-way delay from handshakes.
4. Select **ICMP, TCP, UDP, QUIC, curl, packet capture, and flow log** measurements suited to the question and traffic direction.
5. Inspect synchronization health using **chrony/NTP, Windows Time, and PTP** and evaluate clock offset, jitter, root distance, and time since last sync.
6. Explain measurement error caused by **software/hardware timestamping, NIC/offload, buffers, NAT, proxies, and ECMP/asymmetric routing**.
7. Build a measurement plan with **baselines, percentiles, sample counts, loss, load verification, change scope, and rollback**, along with a handover-ready report.

> **Safety:** Addresses `192.0.2.0/24`, `198.51.100.0/24`, `203.0.113.0/24`, and `2001:db8::/32`, and the name `api.example.test` are illustrative only. Run commands only on systems you are authorized to access. Do not run flood pings or saturating `iperf` on production, do not alter NTP/PTP or system clocks, and do not enable full packet captures containing sensitive data solely for testing.

## 2. Definitions and Measurement Boundaries: RTT Is Not OWD

### 2.1. RTT — Round Trip (There and Back)

**RTT (Round-Trip Time)** is the time from a send event at point A until A receives the corresponding reply/ACK used for that measurement. Examples:

- **ICMP Echo RTT:** from when the host sends an Echo Request until it receives the corresponding Echo Reply.
- **Approximate TCP handshake RTT:** interval from when the client sends SYN until it receives SYN-ACK; also includes stack/server SYN processing and the return path.
- **TCP data/ACK RTT sample:** from sending a data segment until seeing the associated ACK, depending on ACK rules, delayed ACK, retransmission disambiguation, and capture point.
- **Application request-response round trip:** from client sending a request to receiving a response, **including backend/proxy processing time and potentially multiple packets/streams**.

**Do not call all of these the same "RTT" number.** A `ping` to a router does not measure TCP RTT to a backend. A `curl time_total` is not raw network RTT.

### 2.2. OWD — A Specific Single Direction

**OWD (One-Way Delay)** from A to B is the time a packet takes to travel from the **send measurement point at A** to the **receive measurement point at B**. Delay B → A is a distinct quantity.

If the timestamp when A sends the packet is \(t_{A,send}\) and B receives it at \(t_{B,recv}\), physically:

\[
D_{A\to B} = T_{B,recv}-T_{A,send}
\]

Where \(T\) represents **physical time on a common reference frame**, not just two timestamp numbers logged on arbitrary hosts. When A and B use different clocks, you must **adjust for clock offset and clock error** to estimate this quantity.

**Direction is part of the result.** "OWD=12 ms" is incomplete without stating A→B or B→A, timestamp layer, flow, time window, synchronization method, and uncertainty.

### 2.3. Two Directions Can Be Asymmetric

~~~mermaid
flowchart LR
    A["Client A"] -->|"A → B: 8 ms"| X["Forward Path<br/>VPN/ISP-1"]
    X --> B["Server B"]
    B -->|"B → A: 32 ms"| Y["Return Path<br/>ISP-2/firewall queue"]
    Y --> A
~~~

With the same two endpoints and an ideally instantaneous response:

\[
RTT \approx D_{A\to B}+D_{B\to A}=8+32=40\text{ ms}
\]

**RTT/2 = 20 ms** in this example **equals neither** the forward OWD (8 ms) nor the return OWD (32 ms). In practice, ping RTT also includes time to generate/enqueue the reply and measurement overhead; thus even the sum of two OWDs may differ from RTT measured at another layer.

### 2.4. Metric Differentiation Table

| Metric | Unit | Requires Synced Clocks Between Two Hosts? | What It Answers |
| --- | --- | --- | --- |
| ICMP Echo RTT | ms | **No**, if measured on one sender clock | Round-trip echo along ICMP path |
| TCP RTT sample at sender | ms | **No** when measured on one host | Segment/ACK round trip per TCP stack |
| TCP connect time | ms | No when measured on one client | TCP establishment time, may include OS/proxy overhead |
| OWD A→B from two-end timestamps | ms/µs | **Yes**, or sufficiently accurate clock relationship estimate | Delay of one direction alone |
| OWD B→A | ms/µs | **Yes** | Delay of reverse direction |
| DNS lookup time | ms | No if measured by client | DNS resolver/request path, may hit cache |
| TLS handshake duration | ms | No if measured by one client | TLS exchange rounds and crypto processing |
| HTTP time to first byte (TTFB) | ms | No if measured by one client | Transport + proxy/server processing + first response |
| Packet delay variation | ms/µs | Depends on method; OWD variation needs good timestamps/clocks | Delay variability, not synonymous with packet loss |
| Packet loss rate | % | Not necessarily | Fraction of packets/probes not received per definition and window |

### 2.5. Separating Layers in Observations

Example:

~~~text
ICMP Echo RTT p50:                  22 ms
TCP connect time p50:               26 ms
TLS connection establishment p50:   73 ms
HTTP TTFB p50:                     420 ms
HTTP total p50:                    790 ms
~~~

These metrics belong to different measurements and may be **cumulative or nested depending on the tool**; do not sum them straight to "1,331 ms" and call it total latency. In `curl`, `time_connect` is a milestone **from the start of the transfer**, and `time_appconnect` is also cumulative, not the standalone duration of TLS. Take **differences between appropriate milestones** to estimate individual phases.

## 3. Latency Components: Avoid Blaming Everything on Propagation

A packet traversing a hop experiences multiple delay sources:

\[
D_{\text{hop}} \approx D_{\text{processing}} + D_{\text{queueing}}
+ D_{\text{serialization}} + D_{\text{propagation}}
\]

- **Propagation:** time for the signal to travel across copper/fiber/wireless; depends on path length and propagation speed in the medium.
- **Serialization/transmission:** time to clock a frame's bits onto the wire; depends on packet size and link rate.
- **Queueing:** time waiting for resources at a router/NIC/firewall/tunnel; varies heavily with load.
- **Processing:** classification, policy inspection, routing, crypto, and device/stack packet handling.

This formula is a conceptual model; real networks involve **overlap/pipelining**, buffering, retransmissions, and multiple hops.

### 3.1. Calculating Serialization to See Why Slow Links Matter

For 1,500 bytes, considering only the 12,000 bits:

\[
D_{\text{serialization}} = \frac{12\,000\ \text{bit}}{\text{link rate bit/s}}
\]

| Link | Time to Serialize 1,500 B (approx.) |
| --- | ---: |
| 10 Mb/s | 1.2 ms |
| 100 Mb/s | 0.12 ms |
| 1 Gb/s | 0.012 ms |
| 10 Gb/s | 0.0012 ms |

The table **excludes L2/PHY overhead, framing, inter-frame gap, and queueing**. On a congested 10 Mb/s link, queueing can vastly exceed 1.2 ms. Do not look at one large packet and conclude all 100 ms of delay is serialization.

### 3.2. Propagation Does Not Explain Every p99 Spike

In optical fiber, signal propagation speed is roughly **200,000 km/s**, so 1,000 km of ideal fiber corresponds to about **5 ms one-way** for propagation alone. Real cables wind geographically and traverse routers and WAN overlays; do not use straight-line map distance to declare a 5 ms SLA.

If normal RTT is 22 ms yet p99 hits 250 ms during peak traffic, **queueing, retries, CPU scheduling, or path changes** are far more likely suspects than the speed of light "slowing down at peak".

### 3.3. In Applications, Response Time Spans Many Layers

~~~mermaid
flowchart LR
    C["Client"] --> D["DNS / route / TCP / TLS"]
    D --> P["Edge / proxy queue"]
    P --> A["App handler / DB"]
    A --> R["Response serialization / transport"]
    R --> C
~~~

An HTTP request taking 700 ms while TCP RTT stays steady at 20 ms may result from **server processing, DB locks, connection pool waits, proxy buffering, or retries**, not large WAN OWD. To conclude, correlate **request IDs, TCP timings, proxy upstream timings, and application traces**.

## 4. Simple RTT Measurements and Limits of ICMP Ping

### 4.1. Linux: Bounded Measurement and Distribution Stats

~~~bash
# 20 Echo Requests, 200 ms interval; only run against authorized targets
ping -4 -n -c 20 -i 0.2 203.0.113.30

# Test IPv6 if the system has an appropriate IPv6 route/address
ping -6 -n -c 20 -i 0.2 2001:db8:2::20
~~~

`-n` avoids reverse DNS lookup noise in display, `-c` caps count. Output typically includes min/avg/max/mdev (exact labels vary by version). This is **ICMP Echo RTT**, not OWD. `mdev` is the tool's summary of sample dispersion, **not automatically jitter under any single standard**.

Interpretation caveats:

- ICMP may be **denied/rate-limited/deprioritized** on the control plane.
- Echo replies generated by kernel/router have different processing costs than TCP/HTTPS.
- You can see **ICMP loss while TCP/443 works fine**, or vice versa.
- DNS, route, and source interface can differ between ping and the application.
- Test IPv4 and IPv6 separately; hostnames have different A/AAAA records and CDN edges.

A 20-packet `ping` is useful as a **quick baseline**, not enough to confirm hourly p99 or SLA stability.

### 4.2. Windows: Corresponding Syntax

~~~powershell
# Windows: -n is packet count, not no-DNS as on Linux ping
ping -4 -n 20 203.0.113.30
ping -6 -n 20 2001:db8:2::20

# Only verifies TCP connection to port; does not measure OWD
Test-NetConnection -ComputerName api.example.test -Port 443
~~~

The `-n` flag has **different meanings** on Windows and Linux. A successful `Test-NetConnection` is a TCP connectivity check result; do not turn a Boolean into a standard RTT metric. To measure TCP/TLS/HTTP latency, use tools with proper timestamps against the exact endpoint.

### 4.3. Do Not Compare RTT to a Router with RTT to a Backend

Suppose:

~~~text
Client -> LAN gateway:       ping RTT 1 ms
Client -> VPN peer:          ping RTT 15 ms
Client -> api.example.test:  ping RTT 30 ms
Client -> application TLS:   connect/handshake varies
~~~

These packets **differ in destination, return path, ICMP responder type, and queues**. Do not subtract 30−15=15 ms and claim "the gateway→API segment has OWD=15 ms". Pings to intermediate routers also encounter **control-plane rate limiting**, making hop RTT unrepresentative of forwarding delay.

### 4.4. traceroute/MTR Cannot Turn Hop RTTs into Additive OWDs

~~~bash
# Use when authorized and installed; metrics are per-hop probe RTTs
tracepath -n 203.0.113.30
traceroute -n 203.0.113.30
~~~

Traceroute probes rely on TTL/Hop Limit and ICMP Time Exceeded (or other probe types); each hop has a **different return path and ICMP scheduling**. Do not subtract hop N−1 RTT from hop N RTT to measure exact one-way transit time between two routers. A hop returning high RTT or asterisks while subsequent hops stay low may simply be a router **deprioritizing its control plane**, not data-plane packet loss.

## 5. TCP RTT and How It Differs from ICMP

### 5.1. Measuring from One Sender via the TCP Stack

On Linux, socket info can display estimated RTT and retransmissions:

~~~bash
# Read-only view of TCP sockets in the current namespace
ss -ti state established

# Focus on one destination if needed, filter output accordingly
ss -ntoi state established
~~~

Some `ss -i` outputs include fields like `rtt:18.4/3.1`, `rto`, `retrans`, `cwnd`, and `pacing_rate` depending on kernel/iproute2 and socket. `rtt` is typically the **TCP stack's smoothed estimate**, not the RTT of just the last packet; the number after `/` is not always "max RTT". Check the definition and version. If the app runs in another pod/namespace, `ss` on the host may **not see the right sockets**.

### 5.2. TCP SYN → SYN-ACK Is a Conditional Sample

~~~mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    C->>S: SYN (t=0 ms at client)
    Note over S: Process SYN, SYN cookies/backlog if applicable
    S-->>C: SYN-ACK (t=35 ms received at client)
    C->>S: ACK
    Note over C: SYN-to-SYNACK approx. 35 ms on client
~~~

The 35 ms includes **forward path, server TCP processing, and return path**, not guaranteed to equal pure network RTT minus processing. SYN retransmissions, SYN cookies, TCP Fast Open, and firewall SYN proxies can alter this pattern; a SYN-ACK can be generated by a middlebox instead of the real server.

Use the same network endpoint/port as the application whenever possible rather than substituting ping to a different IP as TCP RTT.

### 5.3. TCP Data-to-ACK Samples Are Not Always Propagation RTT

If a data packet is ACKed after 60 ms, that delay can include:

- Forward propagation + queueing;
- Receiver-side processing/ACK generation;
- **Delayed ACK** per TCP stack;
- Return propagation + queueing;
- Sender capture/scheduling uncertainty.

Wireshark's `tcp.analysis.ack_rtt` and TCP analysis labels are **estimates based on captured packets** and can be wrong if packets are missing from the capture, or if there are retransmissions, GRO/GSO, reordering, or asymmetry. Do not claim `ack_rtt=60 ms` means forward OWD=30 ms.

### 5.4. TCP Retransmissions Inflate App Latency Even When Baseline RTT Is Low

An API with a 20 ms p50 RTT can hit random loss, triggering RTO/fast retransmit and spiking p99 response times. Performance reports must therefore combine **RTT distribution + loss/retransmissions + queue/CPU + response time**, not just average RTT.

## 6. Other Protocols: UDP, QUIC, DNS, TLS, and HTTP

### 6.1. UDP Echo or Application Ping

A UDP service may reply to a probe datagram. The sender measures **round-trip elapsed time** using **one clock**. That is RTT per the probe's semantics and may include service processing. Do not turn it into one-way UDP OWD without synchronized clocks or a measurement protocol designed for it.

### 6.2. QUIC/HTTP/3

QUIC runs over UDP and has an RTT estimator in loss recovery based on ACK frames and adjustments like ACK delay as defined by QUIC. Administrators can inspect `qlog` or endpoint diagnostics when authorized. Some connections enable the **spin bit** for passive RTT estimation if endpoints enable it and the path observes it, but the spin bit is **optional** and can be disabled/hidden; it cannot be relied upon across all QUIC sessions.

The QUIC RTT estimator does not measure client→server OWD. NAT rebinding/migration, PMTU, packetization, UDP ACLs, and server-side ACK handling can make direct RTT comparisons with TCP non-equivalent.

### 6.3. DNS

An application reporting "DNS took 200 ms" may be experiencing:

- Resolver selection, cache miss, retries, UDP→TCP fallback;
- Search domains, DNSSEC validation;
- DoH/DoT over TLS, proxy paths;
- Authoritative server latency or packet loss.

If DNS is cached, another measurement run may report near 0 ms. Do not attribute every DNS time difference to **network OWD**. Record the exact resolver path and query type.

### 6.4. TLS

A TLS handshake may require additional network round trips and incurs CPU/crypto/certificate validation costs. TLS 1.3, session resumption, TLS 1.2, and mTLS differ in round trips. A 100 ms TLS handshake over a 20 ms TCP RTT path **does not mean** 50 ms one-way. Compare version, session reuse, SNI, ALPN, cert chain, and termination point.

### 6.5. HTTP/1.1, HTTP/2, and gRPC

HTTP/2 multiplexes multiple streams over one connection; gRPC RPC deadlines experience **queueing, server processing, flow control, backpressure, and retries**. End-to-end HTTP TTFB or gRPC latency is not raw network RTT. A proxy may terminate the client connection and open a new upstream connection: RTT on the **client→proxy** leg and **proxy→backend** leg are two independent measurements.

## 7. OWD from Two Timestamps: You Must Understand Clock Offset

Suppose the same packet is observed on two machines:

- A records \(a_s\): timestamp when the packet is sent at capture point A.
- B records \(b_r\): timestamp when the packet is received at capture point B.
- Let \(\Delta = C_B-C_A\): the offset between B's clock and A's clock **at the relevant time** (B is ahead of A if \(\Delta>0\)).

The raw difference from the two logs is \(b_r-a_s\). It contains both true delay and offset:

\[
b_r-a_s \approx D_{A\to B}+\Delta
\]

Therefore the one-way estimate is:

\[
\boxed{\widehat D_{A\to B}=(b_r-a_s)-\widehat{\Delta}}
\]

Where \(\widehat{\Delta}\) is the **estimated clock offset appropriate for the measurement time**, not simply seeing "both hosts run NTP" and setting \(\Delta=0\).

### 7.1. Example Producing a Negative OWD

~~~text
A sends packet at timestamp A = 12:00:00.100
B receives packet at timestamp B = 12:00:00.096

Naive subtraction: -4 ms
B's clock is 20 ms behind A:
  Delta = C_B - C_A = -20 ms

Corrected OWD:
  (-4 ms) - (-20 ms) = 16 ms
~~~

**Assumed fact:** B is genuinely 20 ms behind A according to an independent sync check. The 16 ms result is meaningful only if both packet records match the exact same event/hook definition and clock offset is sufficiently stable. Without knowing \(\Delta\), you **cannot** assert OWD is −4 ms or 16 ms.

### 7.2. Measurement Error Is Not Just in the Clock

Using software timestamps at application send and kernel receive can cause the estimate to include:

- App/OS scheduler queues;
- Kernel stack, socket buffers, NIC queues;
- Different timestamp placement between TX and RX;
- Packet capture buffering or timestamp resolution;
- Clock-offset estimation error;
- Timestamp clock rate drift, steps, or different clock domains.

Therefore, **OWD must be defined at clear measurement points**: application→application, kernel TX→kernel RX, NIC hardware TX→NIC hardware RX, or wire-side TAP→wire-side TAP. Two OWD measurements taken at different timestamp hooks may differ even on the same path.

### 7.3. If Clocks Are Unsynchronized, What Should You Measure Instead?

When there is no quality assurance on synchronization, you can **measure RTT using a single clock** at the sender or place both timestamps on a single device/common clock domain. You can correlate **inter-packet gaps** or relative delay variation under additional assumptions, but you cannot produce **reliable absolute OWD** from two unsynchronized PCAP files alone. Report the limitation instead of "fixing" negative values by arbitrarily taking absolute values.

## 8. NTP-Style Four Timestamps: Measuring RTT and Estimating Offset

A two-way timing exchange typically uses four timestamps:

~~~mermaid
sequenceDiagram
    participant A as Client A clock
    participant B as Time peer B clock
    A->>B: Request sent at t1 (A clock)
    Note right of B: Received at t2 (B clock)
    B-->>A: Reply sent at t3 (B clock)
    Note left of A: Received at t4 (A clock)
~~~

- \(t_1\): A sends request per clock A.
- \(t_2\): B receives request per clock B.
- \(t_3\): B sends response per clock B.
- \(t_4\): A receives response per clock A.

If clock offsets do not change during the short exchange, you can compute **round-trip network delay minus B's processing time**:

\[
\boxed{\delta = (t_4-t_1)-(t_3-t_2)}
\]

Computing \(\delta\) uses two intervals measured **on each clock separately**; constant offset between the two clocks cancels out. However, clock rate error and timestamping placement still apply.

Estimating **B's offset relative to A** assuming roughly symmetric forward/reverse delays:

\[
\boxed{\theta = \frac{(t_2-t_1)+(t_3-t_4)}{2}}
\]

Sign of \(\theta\): positive means **B is ahead of A** under this example's convention. NTP uses sample-selection/filtering algorithms and quality disciplines far more complex than calculating on a single exchange.

### 8.1. Numerical Example with Assumed Symmetric Path

Using milliseconds:

~~~text
t1 = 1000 ms  A sends
t2 = 1012 ms  B receives
t3 = 1014 ms  B sends
t4 = 1027 ms  A receives
~~~

Then:

\[
\delta=(1027-1000)-(1014-1012)=27-2=25\text{ ms}
\]

\[
\theta=\frac{(1012-1000)+(1014-1027)}2
=\frac{12-13}{2}=-0.5\text{ ms}
\]

If **forward and reverse propagation really are nearly symmetric** and errors are small, estimated OWD A→B is around \(12-(-0.5)=12.5\) ms and B→A is \(13+(-0.5)=12.5\) ms. This is an **assumption-based estimate**, not an independent measurement of each direction proven by four timestamps.

### 8.2. When the Path Is Asymmetric, the Offset Estimate Is Biased

Suppose:

~~~text
t1=1000 ms A
t2=1021 ms B
t3=1023 ms B
t4=1042 ms A
~~~

Compute:

\[
\delta=(1042-1000)-(1023-1021)=40\text{ ms}
\]

\[
\theta=\frac{(1021-1000)+(1023-1042)}2=1\text{ ms}
\]

Without knowing the asymmetry, the offset formula gives **1 ms**, yet another physical scenario that matches the exact same four timestamps is **B actually ahead of A by 5 ms**, forward delay **16 ms**, and reverse delay **24 ms**. Because:

\[
1021=1000+16+5,\qquad
1042=(1023-5)+24
\]

This is a fundamental limitation: from a single round-trip exchange alone, **true clock offset cannot be separated from path asymmetry** without extra assumptions/references. Thus using NTP over an asymmetric WAN and claiming 1 µs OWD accuracy has no basis.

### 8.3. NTP Four Timestamps Are Not Two Arbitrary PCAP Timestamps

NTP/TWAMP have well-defined semantics for origin/receive/transmit/return times. Two arbitrary `tcpdump` files may timestamp at kernel hooks inside different buffers; they cannot simply substitute for \(t_1,t_2,t_3,t_4\) of a timing protocol. Always state capture points and directions when applying the formulas.

## 9. Clocks: Offset, Drift, Jitter, Step, and Reliability

### 9.1. Clock Offset

**Offset** is the difference between two clocks at an instant. For example, if B is 3 ms ahead of A, an A→B packet with 10 ms physical delay will naively compute to 13 ms if offset is uncorrected.

Offset **is not guaranteed to be zero** even when both clocks display UTC and run NTP. A "synchronized" status means the clock is disciplined per configuration, not that error is small enough for an arbitrary SLO.

### 9.2. Clock Drift and Skew

**Clock skew** is a difference in clock tick rate; **drift** can refer to offset changing over time. For instance, if a clock has a frequency error of **10 ppm** relative to a reference clock:

\[
10\ \text{ppm}=10\ \mu s/\text{s}=0.01\text{ ms/s}
\]

If left uncorrected, after **60 seconds** the offset can drift by another:

\[
60\times0.01=0.6\text{ ms}
\]

After 10 minutes, it can reach about **6 ms** under a steady model. For an OWD target requiring sub-1 ms reliability, **you cannot use an offset measured 10 minutes earlier and ignore drift rate**.

### 9.3. Clock Step vs. Slew

- **Step:** the system jumps the clock forward or backward to correct offset. Two wall-clock timestamps on the same host can appear out of order if the clock steps backward.
- **Slew:** gradually adjusts clock frequency; monotonic elapsed intervals may differ from wall-clock intervals, avoiding sudden backward jumps.
- **Leap second/leap smear:** systems may handle UTC leap seconds differently, introducing temporary clock divergence during the event window.

Never treat `Date.now()`, wall-clock timestamps, or ISO time strings as an infallible source for elapsed time. **To measure duration on one host**, use a monotonic/high-resolution timer appropriate to the language/OS; **to correlate timestamps across two hosts**, you need a common timescale, offset correction, and verified sync quality.

### 9.4. OWD Measurement Error Can Exceed the Value Being Measured

Suppose two points use software capture:

~~~text
Observed timestamp difference:     3.0 ms
Estimated clock offset:           +1.5 ms
Corrected OWD estimate:            1.5 ms

Clock offset uncertainty:         ±2.0 ms
Timestamp placement uncertainty:  ±0.5 ms (illustrative)
~~~

Even under a conservative additive error model, **a 1.5 ms result with several ms of uncertainty** cannot support claiming "exact OWD 1.5 ms" or distinguishing a 1 ms OWD from a 2 ms OWD.

State both **uncertainty and estimation methodology**. If each clock has a maximum error of \(\pm e_A\), \(\pm e_B\) against an independent standard, worst-case subtraction error can reach \(e_A+e_B\), **excluding timestamp placement**. If a sync metric already reports the **offset error between the two clocks**, do not double-count the entire bound; apply the exact metric definition.

### 9.5. Table for Selecting Clock Quality by Question

| Illustrative Operational Goal | Accuracy/Uncertainty Needed | Appropriate Measurement Approach |
| --- | --- | --- |
| WAN RTT 50–200 ms, looking for 20 ms trend | No two-host sync needed if RTT measured at one client | Ping/TCP RTT, multi-time sampling |
| WAN OWD ~50 ms, comparing 10 ms asymmetry | Clock offset error must be **well below 10 ms** | Verified sync, two-end timestamps |
| Inter-DC OWD 5–10 ms, detecting 1 ms shifts | Sync and timestamp error must be **smaller than target delta** | High-quality NTP/offset monitoring, consider PTP |
| LAN OWD of a few hundred µs | Software timestamps/WAN NTP may be insufficient | PTP with hardware timestamping + supported hardware, measure uncertainty |
| Measuring in-process latency of a few µs | Network clock sync not necessarily relevant on same host | Monotonic high-res timer, profiler |

**There is no rule that "NTP always achieves 1 ms, PTP always achieves 1 µs".** Results depend on topology, sync path, hardware, load, asymmetry, servo, and configuration, requiring **actual quality measurement**.

## 10. NTP, chrony, and Windows Time: Measuring Sync Reliability

### 10.1. Linux: Reading Current Time Sync Status

Read-only commands on machines with chrony/systemd:

~~~bash
# Quick view of clock timezone and basic NTP status
timedatectl status

# If the machine runs chronyd:
chronyc tracking
chronyc sources -v
chronyc sourcestats -v
~~~

When reading `chronyc tracking`, pay attention to:

- **Reference ID / source**: which source the clock is tracking.
- **System time**: tool's estimate of how fast/slow the system clock is relative to NTP time.
- **Last offset / RMS offset**: estimated offset quality.
- **Frequency / residual frequency**: estimated drift/discipline.
- **Root delay / root dispersion**: impact from the reference chain and uncertainty.
- **Leap status** and **update interval**: whether sources are active and samples fresh.

A small `System time` value at check time does not guarantee **all earlier packet timestamps** were equally accurate; sources could have lost sync or stepped midway. `chronyc sources` may list many sources with none selected; check selection symbols, reachability, and last update, not just names.

Do not run `chronyc makestep` or alter `/etc/chrony.conf` during a read-only check; those actions **mutate the clock**, potentially breaking logs, token TTLs, DB sequencing, and distorting captures.

### 10.2. If Using systemd-timesyncd or ntpd

`timedatectl timesync-status` provides info on systems using **systemd-timesyncd**, which may not apply if running `chronyd`. For `ntpd`, tools like `ntpq -p` exist if installed. Identify **which time sync daemon is actually active** before reading its tool; do not assume two independent sources just because two packages are present.

### 10.3. Windows: Inspecting Windows Time Status

Authorized PowerShell/CMD:

~~~powershell
w32tm /query /status
w32tm /query /peers
w32tm /query /source
~~~

You can check a stripchart over time **without changing configuration**:

~~~powershell
# Target must be an authorized time peer responding validly
w32tm /stripchart /computer:time.example.test /samples:5 /dataonly
~~~

Read the output alongside the actual time source, network reachability to the peer, check timestamp, AD/domain policy, and Windows version. **Stripchart measures offset against one peer under the assumptions/conditions of that exchange**; it does not guarantee the peer's time is exact or that application OWD is accurate to microseconds.

### 10.4. Continuous Monitoring Matters More Than Point-in-Time Snapshots

One `chronyc tracking` showing "0.2 ms offset" at 10:00 does not prove a PCAP from 09:30 fell within that bound. For recurring incidents, collect **time-series clock offset/dispersion/reach/update interval**, aligning logs and packet timestamps in the same window. Flag **clock steps, NTP source switches, loss of sync, and VM migrations**.

## 11. PTP and Hardware Timestamping: When OWD Requires High Resolution

### 11.1. How Does PTP Differ from NTP?

**Precision Time Protocol (PTP, IEEE 1588)** can combine network-aware timing, NIC/switch hardware, boundary/transparent clocks, and hardware clocks to reduce sync error. PTP can also run with software timestamps depending on deployment, so it is not automatically microsecond-accurate.

In supported environments, operation involves:

- Grandmaster/reference clock and source selection/monitoring;
- PTP message exchange and path delay measurement;
- Boundary/transparent clock support if required by topology;
- NIC **PHC (PTP Hardware Clock)** and hardware timestamping;
- Disciplining from PHC to system clock when measuring with OS clocks;
- Monitoring **offsetFromMaster, path delay, servo state, steps, and packet drops**.

**Path asymmetry can still introduce bias** even with PTP. Merely having "PTP enabled" does not guarantee two hosts share an accurate common timescale.

### 11.2. Checking NIC Hardware Timestamping Capability on Linux

~~~bash
# Read capabilities; does not alter NIC timestamp configuration
ethtool -T eth0
~~~

Depending on driver/NIC, output may report **hardware-transmit, hardware-receive, PTP Hardware Clock index**, or software timestamping only. Having the capability does not prove the capture process is using hardware timestamps or that the PHC is synchronized.

On hosts already running PTP services, read service logs per permissions:

~~~bash
# Assuming matching unit names; read-only log inspection
journalctl -u ptp4l --since "30 minutes ago"
journalctl -u phc2sys --since "30 minutes ago"
~~~

**Do not start `ptp4l` or `phc2sys` fresh just to test**, as they can affect clocks/network and require proper topology/permissions. If services are named differently or managed by appliances, pull time-sync metrics from the managed system.

### 11.3. Software vs. Hardware Timestamps

~~~mermaid
flowchart LR
    A["Application send"] --> B["Kernel network stack"]
    B --> C["NIC queue"]
    C --> D["NIC hardware TX timestamp"]
    D --> E["Network wire"]
    E --> F["NIC hardware RX timestamp"]
    F --> G["Kernel software RX timestamp"]
    G --> H["Application receive"]
~~~

**Application timestamps** can include scheduler/queues. **Kernel timestamps** are closer to packet processing, yet still removed from the wire. **NIC hardware timestamps** sit closer to link TX/RX, but require NIC/PHC clocks to be synced and accessed via proper APIs/drivers. Within one report, **do not mix A's application send with B's hardware receive** and call it pure network propagation OWD without defining the measurement and OS delays.

### 11.4. SLA Targets Must Drive Sync Methodology

If you need to know whether A→B p99 OWD rose from 3 ms to 5 ms, a sync system with ±5 ms offset uncertainty **is insufficient**. If you only need to know whether RTT rose from 50 ms to 150 ms, measuring at one sender with a monotonic clock suffices and **does not require deploying PTP network-wide**.

Choose techniques according to **the delta you need to resolve**, not the belief that more complex tools produce truer conclusions.

## 12. Clocks and Capture Placement: A Two-Way Problem

### 12.1. Define Measurement Points First

~~~text
A1: app sends HTTP request (process clock)
A2: client kernel/NIC TX (network clock)
B1: server NIC/kernel RX
B2: server application receives request (process clock)
B3: server app sends response
B4: server NIC TX response
A3: client NIC RX response
A4: client app receives response
~~~

If you want **network OWD**, select A2→B1 and B4→A3 with clear timestamp definitions and clock synchronization. If you select A1→B2, the result is **app-to-app one-way elapsed**, including local stack, queueing, and scheduling. Do not confuse the two, especially in containers/VMs with scheduler jitter.

### 12.2. Packet Capture on Linux

~~~bash
# Specific interface, capped packet count
sudo tcpdump -ni eth0 -tttt -vv -c 160 \
  'host 203.0.113.30 and tcp port 443'

# Focus on TCP/443 while still needing proxy/TLS endpoint logs
sudo tcpdump -ni eth0 -s 160 -c 200 \
  -w /tmp/lab-network-performance.pcap \
  'host 203.0.113.30 and tcp port 443'
~~~

`-tttt` displays human-readable timestamps; it **does not synchronize two hosts**. PCAP timestamp source, resolution, and clock correctness must be checked separately. `-s 160` limits payload exposure for sensitivity, yet may truncate complex transport options/headers or ICMP quoted payloads.

A capture with capture drops, a wrong BPF filter post-NAT, or `-i any` duplicating hooks **cannot be used directly** to infer packet-by-packet OWD.

### 12.3. NIC Checksum/GSO/GRO and Packet Identity

GSO/TSO makes host-side captures see large skbs before segmentation; GRO/LRO can coalesce received packets. If one side sees one super-packet and the other sees multiple wire packets, there is **no 1:1 mapping** between packet records. Correlate TCP sequence ranges, NIC counters, and post-offload points if needed instead of grabbing the nearest-timestamp packet to compute delay.

### 12.4. NAT and Full Proxies

Across NAT, original IPs/ports can change; match packets using NAT translation logs. Across a full proxy/TLS termination, the upstream TCP connection has its **own 5-tuple/sequence/clock**; do not subtract the client SYN timestamp from the backend SYN timestamp and call it that packet's OWD. You can measure **proxy processing/queueing time** via logs and traces, but label it separately from network one-way latency.

### 12.5. ECMP, Asymmetry, and Directional Queueing

Traffic A→B may traverse a different VPN/ISP path than B→A, or source/dest ports may change due to NAT, QUIC migration, or LB hashing. A `ping` to a literal IP may still select a different route/traffic class than the application's TCP/443. Record **route/source/interface/DSCP/ECN/transport/5-tuple** and verify capture points sit on the actual path.

## 13. Correlating Two Packet Captures to Measure OWD Properly

### 13.1. Conditions Before Subtracting Timestamps

To call the timestamp difference between two machines **one-way delay**, verify:

| Condition | Verification | If Ignored |
| --- | --- | --- |
| Same packet | 5-tuple, TCP seq range, flags, NAT map, timestamps | Mismatched retransmissions |
| Same measurement layer | Defined NIC TX→NIC RX, kernel→kernel, or app→app | Mixes queueing/scheduling with network |
| Clock relationship | Offset B−A, uncertainty, time source at test time | Negative or biased OWD |
| Stable clocks | No large step/source change/drift | Prior offset becomes invalid |
| Complete capture | Correct BPF, interface/namespace, low capture drops | Missing packets mistaken for loss |
| Flow representation | NAT, tunnel, proxy, offload, IP family | No 1:1 record mapping |

If quality is insufficient, use **single-sender RTT**, app/proxy traces, or label OWD explicitly as an **unverified estimate**.

### 13.2. Example with Two Different Directions

Suppose clock B is ahead of A by **3 ms** per an independent lab sync measurement:

~~~text
A TX packet: tA1=1000 ms
B RX packet: tB2=1012 ms
B TX reply:  tB3=1018 ms
A RX reply:  tA4=1040 ms
offset B-A = +3 ms
~~~

\[
D_{A\to B}=(1012-1000)-3=9\text{ ms}
\]

\[
D_{B\to A}=(1040-1018)+3=25\text{ ms}
\]

B holds the request for 6 ms. Total exchange RTT at A is 40 ms = 9+6+25. **RTT/2=20 ms equals neither OWD.** If offset uncertainty is ±2 ms, both OWDs must be reported with uncertainty, not absolute precision.

### 13.3. The Same TCP Sequence May Be a Retransmission

~~~text
A TX #1 seq=8001:9449 at 10:00:00.100
A TX #2 seq=8001:9449 at 10:00:00.350
B RX    seq=8001:9449 at 10:00:00.370
~~~

If B received TX #2, matching against TX #1 creates a **false** ~270 ms delay. Cross-check IP ID where helpful, TCP timestamps, ACK/SACK, packet length, intermediate captures, and retransmission timelines. If the exact transmission cannot be disambiguated, mark it an **ambiguous sample** and exclude it from the OWD distribution.

### 13.4. NAT, Proxy, Tunnel, and Offload

Across NAT, original 5-tuples become translated 5-tuples; NAT mappings are required. Across tunnels, inner TCP becomes outer UDP/ESP and may undergo segmentation/fragmentation. Across full proxies, upstream and downstream TCP are **two connections with distinct sequence spaces**, not the same packet. With GSO/TSO/GRO, one host record can correspond to multiple wire frames; never match by packet count. ECMP and asymmetric routing also require confirming the right interface per direction.

### 13.5. Example Across SNAT

~~~text
Client NIC TX:
  10.20.1.12:51024 -> 203.0.113.30:443 TCP seq=9001
  tA=10:00:00.100

Edge NIC RX:
  198.51.100.20:42011 -> 203.0.113.30:443 TCP seq=9001
  tB=10:00:00.116

NAT logs: original -> translated tuple confirmed
Clock offset B-A: +2 ms +/-0.5 ms
~~~

Estimated OWD A→B \(=16-2=14\) ms, with **uncertainty of at least ±0.5 ms** from offset plus timestamp placement uncertainty. Valid only if both packets are accurately matched and both capture points sit on the same flow.

## 14. Active, Passive Measurement, OWAMP, and TWAMP

### 14.1. Active Probes

**Active measurement** uses packets with known sequence/size/timing: ICMP Echo, TCP connect, UDP reflector, HTTP health checks, and OWD probes. Pros: control over sample interval, payload, DSCP, endpoints; cons: **probes may take a different path** than the app under ECMP/QoS/VPN or encounter different responder processing. Do not flood production; establish scope and permissions first.

### 14.2. Passive Traffic Measurements

**Passive** uses TCP SRTT, QUIC qlog, PCAP, flow logs, proxy timings, and NIC counters on real traffic. Note that packet capture can suffer sampling/drops, multi-interface duplicates, NAT/proxy transformations, or TLS encryption. Passive OWD across two machines **still requires adequate clock sync**, not just two PCAPs and subtraction.

### 14.3. OWAMP

**OWAMP (One-Way Active Measurement Protocol)** uses session sender/receiver, sequences, and timestamps to measure one-way delay/loss. It standardizes measurements, yet **does not eliminate offset/drift error**: endpoints still need sufficiently synchronized clocks, known timestamp points, and uncertainty checks.

### 14.4. TWAMP and TWAMP-Light

**TWAMP (Two-Way Active Measurement Protocol)** uses sender/reflector and timestamps for two-way measurement. Over short exchanges with stable clock rates, round-trip intervals can be computed despite clock offset differences. **Separating directional OWDs still requires a reliable clock relationship** or explicit path-symmetry assumptions.

Vendor **TWAMP-Light** and simplified responders vary in timestamps/fields; do not assume any device's `one-way delay` output automatically meets SLA accuracy.

### 14.5. QUIC Spin Bit

Some QUIC connections enable the spin bit to assist passive RTT estimation; this is **optional**, can be disabled, and has flow migration/sampling limits. Absence of a spin bit does not mean RTT=0. Use endpoint `qlog` or QUIC ACK RTT estimators when authorized.

## 15. Jitter, Packet Delay Variation, and Percentiles

### 15.1. "Jitter" Must Be Defined

- **RTT variation:** variation in RTT samples, e.g., mdev or standard deviation.
- **IP packet delay variation (IPDV):** OWD difference between two specified packets, can be signed.
- **RTP interarrival jitter:** estimator based on relative transit times for real-time media.
- **QUIC RTT variance:** component of loss recovery, not automatically voice jitter.

A dashboard reporting `jitter=5 ms` without protocol, direction, estimator, and sample window is insufficient to evaluate an SLA.

### 15.2. Signed IPDV

Suppose OWD A→B: `10, 18, 12, 17 ms`. Delay differences between consecutive packets are:

\[
\Delta D_2=+8\text{ ms},\quad
\Delta D_3=-6\text{ ms},\quad
\Delta D_4=+5\text{ ms}
\]

This is **signed** IPDV, not automatically equivalent to another standard jitter metric. Clock drift/steps between samples corrupt variation.

### 15.3. p50/p95/p99 and Loss

~~~text
RTT p50: 18 ms
RTT p95: 29 ms
RTT p99: 190 ms
Probe loss: 0.4%
Successful samples: 10000 / 10 minutes
~~~

Always document sample count, percentile algorithm, payload, timeout treatment, and time window. **p99 from 20 samples is unreliable** for concluding tail SLOs; complete packet loss can cause an RTT distribution computed only over successful replies to **underreport tail impact**.

Statistically, in general:

\[
p95(X+Y)\ne p95(X)+p95(Y)
\]

Do not add forward p95 OWD and reverse p95 OWD to get p95 RTT. Samples may not belong to the same exchange or be independent, and RTT also includes responder processing.

### 15.4. Measuring Under Load

| Window | RTT p50 | RTT p99 | Loss | Uplink Load |
| --- | ---: | ---: | ---: | ---: |
| Idle | 18 ms | 25 ms | 0% | 10% |
| Peak | 24 ms | 240 ms | 1.2% | 95% |
| Post-peak | 19 ms | 31 ms | 0.1% | 25% |

This example supports **queueing, congestion, or shaper pressure**, yet still requires checking router queues, link drops, Wi-Fi airtime, CPU, and DSCP policy. Do not tweak NTP to "fix RTT" that genuinely rose on a single sender clock.

## 16. Separating DNS, TCP, TLS, and HTTP with curl

### 16.1. Timing Milestones in curl

~~~bash
# /health endpoint is illustrative; test must be authorized and side-effect free
curl -sS -o /dev/null \
  -w 'remote=%{remote_ip} code=%{http_code} dns=%{time_namelookup} connect=%{time_connect} tls=%{time_appconnect} pretransfer=%{time_pretransfer} ttfb=%{time_starttransfer} total=%{time_total}\n' \
  'https://api.example.test/health'
~~~

`time_namelookup`, `time_connect`, `time_appconnect`, `time_pretransfer`, `time_starttransfer`, and `time_total` are usually **cumulative milestones from transfer start in seconds**, not standalone durations. Connection reuse, HTTP/2, TLS resumption, proxies, and HTTP/3 change behavior.

### 16.2. Computing Milestone Differences

~~~text
dns=0.010
connect=0.040
tls=0.090
pretransfer=0.091
ttfb=0.450
total=0.800
~~~

Estimated DNS 10 ms, TCP +30 ms, TLS +50 ms, pretransfer→TTFB ~359 ms, body ~350 ms. **359 ms includes request path, proxy/server work, and return path**, not OWD.

### 16.3. Pinning an HTTPS Endpoint's IP During Comparisons

~~~bash
curl --resolve api.example.test:443:203.0.113.30 \
  -sS -o /dev/null \
  -w 'remote=%{remote_ip} total=%{time_total}\n' \
  'https://api.example.test/health'
~~~

`--resolve` preserves Host/TLS SNI per the URL while choosing a specific IP. Do not use `-k` to bypass certificate verification as a production "fix". Record IPv4/IPv6, source route, and proxy/connection reuse.

On Windows use `curl.exe`, output sink `NUL`, and appropriate PowerShell syntax; do not confuse the `curl` alias with `Invoke-WebRequest`.

## 17. Diagnostic Matrix from RTT, OWD, and Applications

| Observation | Hypothesis to Check | Next Test |
| --- | --- | --- |
| ICMP RTT 20 ms yet HTTP TTFB 600 ms | Backend/DB queue, proxy time | Curl phases, request trace |
| RTT p99 climbs with uplink load | Congestion/queueing/shaping | Queue counters, traffic class, and loss |
| Traceroute hop 200 ms yet destination 30 ms | ICMP control-plane low priority | End-to-end HTTP/TCP, forwarding counters |
| Low TCP SRTT, gRPC deadlines fail | Server queue, HTTP/2 flow control, retries | gRPC/proxy/app trace |
| OWD from two PCAPs negative | Offset/step or packet mismatch | Clock sync logs, seq/timestamp/NAT |
| Properly measured A→B 9 ms, B→A 25 ms | Directional routing/QoS asymmetry | Per-direction path/queue capture |
| PTP enabled yet high OWD noise | PHC sync/servo, timestamp placement | PTP time series, hardware capability |
| IPv4 RTT good, IPv6 RTT high | Different CDN/path/PMTU/QoS | A/AAAA, actual IP/route |
| HTTP/3 slower than HTTP/2 | Different UDP/QUIC/NAT/path | qlog, UDP/443, same endpoint |
| SYN/SYN-ACK RTT increases | Network, SYN proxy, server backlog | SYN captures at both ends |

**The matrix is a hypothesis generator, not proof of root cause.** Only rely on metrics when endpoint/protocol/direction/capture quality fit the question.

## 18. Eight Evidence-Based Diagnostic Scenarios

### Scenario A — Negative OWD Due to Clock Behind by 20 ms

**Symptom:** Capture A records TCP TX at 12:00:00.100, capture B records RX of the same segment at 12:00:00.096. Operator reports "network latency −4 ms".

**Control data:** During that window, an independent sync check shows B lags A by **20 ms**; no clock step occurred; the flow is matched on exact 5-tuple, TCP seq/len, and capture interface.

**Calculation:** \(\widehat D_{A\to B}=(-4)-(-20)=16\) ms, **excluding clock/timestamp error**. If offset measurement lacks precision, report this as an **estimated 16 ms**, not an exact figure.

**Conclusion:** Negative time in logs comes from the two clocks not sharing the same reference frame; there is no evidence of packets traveling backward in time or routing errors.

### Scenario B — NTP Offset Estimator Biased by Asymmetric Path

**Symptom:** NTP client reports offset near 0; team wants to halve RTT and report equal bidirectional OWDs.

**Data:** Request A→B traverses VPN/ISP1, reply B→A traverses ISP2 with heavy queueing. Four exchange timestamps can match multiple combinations of **true offset + directional delays**.

**Inference:** Exchange RTT (minus server processing) can be measured with two short-term stable clocks, yet NTP offset assuming **symmetric forward/reverse delays** can be biased. Without an independent trusted clock reference, **directional OWDs cannot be measured independently** from one exchange.

**Next step:** Verify sync quality independently, compare bidirectional routes, or scope conclusions to RTT and response time.

### Scenario C — Good RTT, High HTTP TTFB p95 Due to Backend

**Symptom:** ICMP RTT p50 ~25 ms, TCP connect ~28 ms, yet HTTP TTFB p95 ~850 ms.

**Evidence:** Proxy logs show upstream connect ~30 ms and backend traces for slow request IDs show queue wait ~600 ms, DB query ~160 ms; no corresponding transport RTT spike.

**Conclusion:** Most time sits in **proxy/app/DB**, not a 425 ms OWD from dividing TTFB/2. Prioritize app queue and DB instrumentation. Keep TCP RTT/loss as a baseline while fixing the app.

### Scenario D — Traceroute Hop 200 ms, Destination Only 30 ms

**Symptom:** Traceroute hop 4 replies in 200 ms; hop 5 and destination reply in 30 ms, and the app works normally.

**Evidence:** Hop 4 rate-limits ICMP Time Exceeded generation, forwarding counters show no significant transit drops; TCP RTT to destination is low.

**Conclusion:** Hop 4 may be **deprioritizing control-plane ICMP**. Do not infer hop 3→4 adds 170 ms OWD or needs router replacement. Measure data-plane traffic across that boundary before blaming the network.

### Scenario E — Bufferbloat Inflating Tail RTT When Uplink Is Busy

**Symptom:** Idle RTT ~18 ms; during sustained uploads p99 RTT climbs to ~280 ms; voice/video stutters.

**Evidence:** Uplink is near capacity, interface queue length/drops rise simultaneously; RTT returns to baseline when load stops, while packet sizes/routes remain fairly steady.

**Conclusion:** Queueing/congestion/shaping is a priority suspect. Check QoS/AQM, pacing, and capacity via approved tests; **do not tweak NTP to "fix RTT"** since RTT is measured on one client clock.

### Scenario F — TCP Request Through Full Proxy Mislabeled as 70 ms OWD

**Symptom:** Client capture sees TLS request at 10:00:00.100, backend capture sees upstream SYN at 10:00:00.170. Technician subtracts timestamps and reports 70 ms one-way network latency.

**Evidence:** The reverse proxy terminates TLS, checks auth, waits for a connection pool, and opens a **new TCP connection** to the backend.

**Conclusion:** The two packets **are not the same packet**; the 70 ms includes proxy dwell/TLS/queueing. To locate the bottleneck, correlate request IDs and measure client→edge RTT/OWD, proxy dwell, and edge→backend RTT/OWD **separately**.

### Scenario G — PTP Grandmaster Failover Creating a False OWD Spike

**Symptom:** OWD dashboard jumps +12 ms at 02:00, yet single-sender RTT probes stay ~20 ms and app latency is unchanged.

**Evidence:** PTP grandmaster switch, servo unlock/PHC step appear in logs, while packet loss and link utilization stay flat.

**Conclusion:** Suspect a **clock artifact** in the OWD measurement; there is no evidence path latency rose 12 ms. Flag samples during the unstable sync window and check timestamp sources before touching routing.

### Scenario H — Good Ping RTT Yet High QUIC Voice Jitter

**Symptom:** ICMP Echo RTT stays steady at 15–20 ms, yet voice/video over QUIC stutters during heavy Wi-Fi load.

**Evidence:** QUIC `qlog` shows rising ACK/loss/PTO and variable packet pacing; AP radio counters show airtime contention and 802.11 retries; UDP/443 uses different QoS/policy than ICMP.

**Conclusion:** Ping RTT does not represent **media packet delay variation**. Measure QUIC/UDP, AP radio QoS, jitter buffer underruns, and user experience rather than blaming TCP MSS.

## 19. Eight Guided Exercises with Solutions

### Exercise 1 — RTT and Clock Offset from Four Timestamps

~~~text
t1=1000 ms (A sends)
t2=1015 ms (B receives)
t3=1017 ms (B sends)
t4=1032 ms (A receives)
~~~

**Task:** Compute round-trip delay \(\delta\) minus peer processing time and offset estimator \(\theta\).

**Answer:**

\[
\delta=(1032-1000)-(1017-1015)=30\text{ ms}
\]

\[
\theta=\frac{(1015-1000)+(1017-1032)}2=0\text{ ms}
\]

A zero offset estimator does not prove the two real clocks have zero offset if forward/return paths are asymmetric.

### Exercise 2 — OWD with Known Offset and Uncertainty

A TX at 1000 ms on A's clock, B RX at 1013 ms on B's clock. B is 4 ms ahead of A, offset uncertainty **±1.5 ms**.

**Answer:** \(\widehat D_{A\to B}=13-4=9\) ms. Report **estimated OWD ~9 ms, offset error at least ±1.5 ms**, not counting timestamp hook/driver error. Do not round to "exact 9.000000 ms".

### Exercise 3 — Path Asymmetry Making NTP Estimator Differ from True Offset

~~~text
t1=100 ms A
t2=123 ms B
t3=124 ms B
t4=150 ms A
~~~

**Task:** Compute \(\delta\), \(\theta\), and show an asymmetric scenario.

**Answer:**

\[
\delta=(150-100)-(124-123)=49\text{ ms}
\]

\[
\theta=\frac{23+(124-150)}2=-1.5\text{ ms}
\]

One scenario still matching all four timestamps: **B is actually 10 ms ahead of A**, forward OWD 13 ms, reverse OWD 36 ms. Because \(123=100+13+10\) and \(150=(124-10)+36\), four timestamps alone cannot uniquely separate clock offset from the two OWDs.

### Exercise 4 — 10 ppm Clock Drift After 5 Minutes

A clock has a relative frequency error of 10 ppm and goes unsynchronized for **300 seconds**. How much offset error can accumulate under a steady model?

\[
10\ \mu s/\text{s}\times300\ \text{s}=3000\ \mu s=3\text{ ms}
\]

**Conclusion:** An OWD uncertainty target under 1 ms cannot rely on a 5-minute-old offset while ignoring drift and time source state.

### Exercise 5 — Median/Mean and p99 with Small Sample Size

Ten RTT samples (ms): `10, 10, 11, 11, 12, 12, 15, 20, 100, 200`.

**Task:** Compute median, mean, and state limitations if reporting p99.

**Answer:** median \((12+12)/2=12\) ms; sum 401 ms so mean **40.1 ms**. Mean is pulled upward by the tail. **p99 from 10 samples is unreliable for SLOs**, heavily dependent on extremes and percentile algorithm; larger sample counts, time windows, and loss/timeout rates are needed.

### Exercise 6 — Bidirectional OWDs from Four Event Timestamps

~~~text
A sends:   1000 ms (A clock)
B receives: 1012 ms (B clock)
B sends:   1018 ms (B clock)
A receives: 1040 ms (A clock)
B is ahead A: +3 ms
~~~

**Answer:** forward OWD \(12-3=9\) ms; reverse \(22+3=25\) ms; dwell at B is 6 ms; round-trip elapsed at A is 40 ms. Do not replace OWDs with 20 ms each way.

### Exercise 7 — Intermediate Hop Pings Drop 30%, HTTPS Endpoint Healthy

Ticket: traceroute to hop 3 shows "30% loss" on ICMP replies yet HTTP succeeds and TCP SRTT to destination stays steady ~20 ms.

**Question:** Is this enough to conclude 30% data-plane loss at hop 3?

**Solution:** **Not yet.** The router may rate-limit ICMP TTL Exceeded/control-plane traffic. Measure end-to-end TCP retransmissions, HTTP error rate, and NIC/switch drop counters for the exact flow/time window. Do not subtract hop RTTs to infer directional OWD.

### Exercise 8 — Designing OWD Measurement for an Asymmetric WAN

Problem: determine whether A→B and B→A differ by **more than 5 ms** during peak hours. Both hosts run chrony without known clock offset uncertainty, with VPN/NAT/ECMP and an L7 proxy between them.

**Task:** Propose at least ten steps without changing configuration prior to measurement.

**Suggested solution:**

1. Define source/destination and **NIC→NIC** boundaries; avoid subtracting timestamps across a full proxy.
2. Record direction A→B, B→A, 5-tuple, IPv4/IPv6, DSCP, UDP/TCP, and payload size.
3. Verify DNS, routes, tunnel/NAT mappings, LB backend selection, and ECMP.
4. Read `chrony`/PTP health on **both machines** in the same test window.
5. Quantify offset/uncertainty; if insufficient to resolve 5 ms, **do not** report exact OWD.
6. Verify timestamp source/hardware capability and align measurement layers.
7. Choose active probes with sequence IDs or passive captures with packet identity.
8. Synchronize capture start/stop, timezone, and clocks; check BPF and drops.
9. Collect baseline and peak samples safely, including packet loss/timeouts.
10. Match packets across NAT/tunnels; avoid retransmission matching ambiguity.
11. Compute corrected OWD per direction, uncertainty, and p50/p95/p99 when sample counts suffice.
12. Correlate queue counters, TCP RTT, and proxy/app traces; propose approved changes with rollback after isolating root cause.

## 20. Network Performance Troubleshooting Playbook

~~~mermaid
flowchart TD
    A["User reports slow, timeout, or jitter"] --> B["Identify endpoint, protocol, SLO, and window"]
    B --> C{"Need RTT or OWD?"}
    C -->|RTT| D["Measure on single client clock"]
    C -->|OWD| E["Check clock offset, drift, and uncertainty"]
    E --> F{"Sync sufficient for target?"}
    F -->|No| G["Note OWD limit; measure RTT/app instead"]
    F -->|Yes| H["Pick exact TX/RX timestamps, flow, and direction"]
    D --> I["Measure baseline/peak, p50/p95/p99, loss"]
    G --> I
    H --> I
    I --> J["Correlate DNS/TCP/TLS/HTTP, proxy/server traces"]
    J --> K{"Where is the latency boundary?"}
    K -->|Network| L["Measure queues, loss, route/ECMP per direction"]
    K -->|Application| M["Measure backend, DB, pools, flow control, retries"]
    L --> N["Controlled tests, authorized change and rollback"]
    M --> N
~~~

### Step 1 — Define the User Symptom

Record URL, source/destination IP:port, actual DNS A/AAAA, VPN/ISP/proxy, error/TLS/HTTP/gRPC status, request ID, time window/timezone, body size, and upload/download direction. A "network slow" ticket is too vague to choose between RTT and OWD.

### Step 2 — Choose the Right Metric and Clock Domain

- **RTT:** measured at one sender with suitable timing; does not require tight peer clock sync.
- **OWD:** measures the same flow's packet at two defined timestamp points; requires clock relation + error bound.
- **Application latency:** record DNS, connect, TLS, TTFB, body, proxy/app/DB time.
- **Jitter/loss:** specify protocol, definition, count, and direction.

Do not adjust NTP/PTP just because users report slow HTTP without first checking response phases.

### Step 3 — Check Clocks If OWD Is Needed

Collect time source, last update, offset, residual frequency/drift, dispersion, leap/servo state, and clock steps from **the exact incident time**. Verify software/hardware timestamp point. If uncertainty exceeds the target, do not claim "exact OWD=1.3 ms" even if PCAP prints many decimal places.

### Step 4 — Measure Empirically with Adequate Samples

Collect baseline/peak using the same source/target/protocol/traffic class without flooding probes. Record packets sent, replies, loss/timeouts, valid samples, percentile method, and instrument uncertainty. ICMP/control-plane is just one probe; compare against real TCP/UDP flows.

### Step 5 — Combine Cross-Layer Data

If RTT is steady while TTFB is high, inspect proxies/backends. If RTT p99 climbs with uplink utilization, inspect queues/softirq/shapers. If OWD climbs only on the return path, check return routing/QoS **and also check clocks/captures**. If QUIC is slow while TCP is healthy, inspect UDP/QUIC endpoints, NAT, and TLS/ALPN.

### Step 6 — Propose Evidence-Backed Changes

| Verified Finding | Direction to Consider | Conditions |
| --- | --- | --- |
| Queueing p99 climbs at uplink during peak | AQM/QoS, pacing/shaping, capacity | Queue counters, canary/rollback |
| Clear loss/retransmission on one segment | Physical/link, ACL, policer, routing | Two-sided capture and NIC counters |
| Route B→A longer/congested | ISP/ECMP/VRF policy | Directional OWD with verified sync |
| Proxy/backend dominates TTFB | Pooling, app/DB queries, backpressure | Request-correlated traces |
| Clock sync inadequate for OWD | Improve NTP/PTP design/monitoring | Time source/servo/clock step risk |
| High ICMP hop RTT yet healthy app | Adjust metric/monitoring interpretation | End-to-end data-plane check |
| High QUIC real-time jitter | WLAN RF/QoS/UDP path | qlog, AP telemetry, and QoE |

**Every change must have approval, rollback, and post-change re-measurement under equivalent conditions.**

## 21. Misconceptions That Corrupt Reports

| Premature Claim | Why It Is Wrong |
| --- | --- |
| "RTT/2 always equals one-way OWD." | Forward/return delays and queueing can be asymmetric |
| "Low ping RTT guarantees fast HTTP." | App/proxy/DB/TLS have their own timings |
| "Negative OWD means packets traveled back in time." | Offset/step/capture matching error |
| "Both hosts run NTP so clock offset=0." | Sync has uncertainty, drift, and asymmetric paths |
| "PTP enabled means µs-accurate timestamps." | Software timestamps, PHC discipline, servo, and topology vary |
| "One NTP exchange finds two independent OWDs." | Offset cannot be separated from path asymmetry without assumptions |
| "Clock offset checked at 12:00 validates 11:00 PCAP." | Clock steps/drift/source switches |
| "Subtracting two ISO timestamps measures OWD." | Lacks clock relation and measurement points |
| "SYN/SYN-ACK RTT is pure network propagation." | Includes server TCP processing, SYN proxy/backlog |
| "Wireshark ack_rtt is true RTT of every packet." | Delayed ACK, capture loss, retransmission ambiguity |
| "Traceroute hop RTT is per-link latency." | ICMP control-plane and different return paths |
| "30% ICMP reply loss at mid hop means 30% transit loss." | Router may rate-limit replies |
| "Curl total is network RTT." | Includes DNS/TCP/TLS/server/body |
| "Adding connect+TLS+TTFB+total gives total latency." | Curl outputs cumulative milestones |
| "Measuring across a full proxy tracks one packet end-to-end." | Proxy creates a separate upstream connection |
| "HTTP/3 uses TCP SYN RTT." | QUIC runs over UDP |
| "p99 from 20 probes suffices for SLA evaluation." | Tail sample size is far too small |
| "Forward p95 plus return p95 equals p95 RTT." | Quantiles do not add linearly |
| "Jitter is always max RTT − min RTT." | Multiple definitions exist |
| "Capture drop is network packet loss." | Drops can occur inside capture pipeline |
| "Normal idle RTT proves peak is fine." | Queueing under load inflates the tail |
| "Fixing NTP clocks will fix congestion RTT." | Single-clock RTT does not depend on inter-host clock offset |

## 22. RTT, OWD, and Time Synchronization Investigation Template

~~~text
Incident ID, impact/SLO, owner:
Start/end time, timezone, baseline and peak:
Client/edge/server, source/destination IP:port, protocol:
DNS A/AAAA, IPv4/IPv6, VPN/proxy/LB/NAT/ECMP route:
Metric type: ICMP RTT / TCP SRTT / OWD A->B / OWD B->A:
Measurement point TX/RX: app/kernel/NIC/wire, direction:
Payload size, DSCP/ECN, probe interval and packet count:
Tool/version, capture formats, snaplen/filter/clock resolution:
Time reference A, offset, drift, update age, leap/servo state:
Time reference B, offset, drift, update age, leap/servo state:
Clock offset B-A estimate, bound and timestamp uncertainty:
Clock steps/source changes occurred in measurement window?:
NAT original/translated 5-tuples, TLS/proxy request IDs:
Matching method across same packet/retransmissions:
Capture path/quality: interface, kernel drops, offload, timestamp:
RTT p50/p95/p99/min/max, count of successful replies:
OWD A->B distribution and uncertainty (if qualified):
OWD B->A distribution and uncertainty (if qualified):
Jitter definition, metric and window:
Loss/timeout count, packet queue/drop counters, link utilization:
DNS/connect/TLS/TTFB/total, HTTP/gRPC status:
Proxy/backend/DB timings for same request IDs:
Hypotheses H1/H2 and supporting/refuting data:
Measurement limits: sync, sampling, route, capture, uncertainty:
Next distinguishing test:
Approved proposal, risk/rollback:
Post-change re-measurement under same conditions, owner, monitoring:
Raw pcap/log location, privacy/access controls, retention:
~~~

A statement like **"OWD A→B p95 ~14 ms with uncertainty ±2 ms, over 10 minutes, n=20,000 packets, no clock steps, packet matching and NAT mapping verified"** is far more valuable than **"network 14 ms"**. Still, specify which bound ±2 ms represents and state the measurement layer so recipients evaluate it accurately.

## 23. Key Takeaways

- **RTT** is round-trip time per probe semantics; **OWD** measures A→B or B→A separately between two defined measurement points. **RTT/2 does not automatically equal OWD.**
- **Single-clock RTT** does not require synchronized clocks across hosts. **Two-host OWD** requires offset, clock drift, sync uncertainty, and suitable timestamp quality.
- The four-timestamp formula measures network round trip minus peer processing and estimates offset, yet **path asymmetry biases the offset estimator**.
- NTP/chrony/PTP are not mere checkboxes: inspect **time source, reach, last offset, RMS/dispersion, servo lock, steps, and timestamp layer** within the right window.
- **Software vs. hardware timestamps**, NIC offload, kernel queueing, packet capture drops, and NAT/tunnel/proxy boundaries can all skew OWD.
- **ICMP RTT, TCP RTT, QUIC RTT, TLS time, HTTP TTFB, and total response time** measure different things; align URL/flow/route and request IDs when comparing.
- Report **median/p95/p99, sample count, packet loss, jitter definition, and uncertainty** at both baseline and peak; do not let short-term averages hide latency tails.
- Do not add/subtract traceroute hop RTTs to derive inter-router OWD; routers may rate-limit ICMP.
- Only propose changes to routing, QoS, proxy/backend, or time-sync after **pinpointing the exact latency boundary**, with change authorization, rollback, and before/after measurements.

**Final principle:** Before answering "how many milliseconds is the one-way network delay?", specify **which packet, which direction, which two timestamp points, how far apart the clocks are, what the measurement error is, and how much is network vs. application processing**. If you lack those answers, measure further and verify rather than halving RTT or tuning systems by guesswork.
