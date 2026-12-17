# Identifying Rate Limiting or Quality of Service (QoS) on the Network Path

## 1. Opening Scenario and Lesson Objectives

A group of staff sends files over VPN from an office to an internal service. The Internet circuit is marketed at **200 Mb/s** and host NICs show **1 Gb/s**, yet each connection reaches only ~**20–25 Mb/s**. When three users upload simultaneously, aggregate throughput sometimes remains stuck around 25 Mb/s while voice calls stutter and latency climbs from 20 ms to 180 ms. Operations suspects "the ISP is throttling bandwidth" and considers raising TCP timeouts. Another engineer assumes QoS priorities are misconfigured. Both are still **hypotheses**.

Finding the cause requires separating multiple concepts: physical interface speed, **contracted/provisioned bandwidth**, where throughput/goodput is measured, **per-flow vs. aggregate** limits, shaping/policing, queue congestion, QoS prioritization, packet loss, Wi‑Fi retries, and endpoint processing capacity. Performance problems can occur even when DNS, routing, TCP handshakes, TLS, and HTTP all "succeed".

This lesson belongs to the **Network Performance** chapter of the `NETWORK_TROUBLESHOOTING` module. The goal is practicing a diagnostic workflow from symptoms and blast radius down to DNS/IP/routing/TCP/TLS/HTTP measurements, packet captures, and logs to isolate root causes **instead of guessing configuration changes**.

After this lesson, you will be able to:

1. Distinguish **link speed, capacity, committed/peak information rates, throughput, goodput, utilization, latency, jitter, and loss** from application limits.
2. Recognize indicators of **rate caps, shaping, policing, congestion, bufferbloat, QoS starvation, and Wi‑Fi/physical impairments**, while stating what cannot yet be concluded.
3. Understand the **classifier → marker → queue/scheduler → shaper/policer** pipeline, DSCP/ECN roles, and trust/remarking boundaries along the path.
4. Design authorized tests identifying **upload/download direction**, TCP stream counts, durations, payloads, protocols, baselines, background traffic, and safe load caps.
5. Interpret evidence from Linux `ip`, `ethtool`, `tc -s`, `ss -ti`, Windows `Get-NetAdapter`, and device/cloud telemetry.
6. Compare TCP, UDP/QUIC, and HTTP/gRPC across VPNs/overlays; separate network caps from TCP receive windows, RTT, CPU, disk, proxies, and servers.
7. Write reports containing timelines, counter deltas, flow/traffic classes, controlled comparisons, competing hypotheses, and minimal remediation paths.

> **Principle:** Observing a rate lower than advertised **does not automatically prove** ISP throttling or broken QoS. You must locate the **enforcement point, direction, limited target, queue/drop footprints, and falsifying tests**.

Ranges `192.0.2.0/24`, `198.51.100.0/24`, `203.0.113.0/24`, and `2001:db8::/32` are documentation examples; `api.example.com` is illustrative. Run active load tests only on authorized systems, interfaces, peers, and windows. Never stress/flood, saturate production links, or alter QoS, MTU, and firewalls unapproved.

## 2. What Does "Speed" Actually Mean?

Seeing `1.0 Gbps` in adapter status usually indicates **negotiated link speed between the NIC and its immediate peer**, not end-to-end bandwidth to a distant API. A 200 Mb/s ISP circuit may have lower upload than download; a VPN tunnel adds encapsulation lowering application payload below line rate; a server may read disk slower than the network.

### 2.1. Eight Quantities to Keep Distinct

| Quantity | Meaning and Typical Units | Data Source / Measurement | Must Not Infer |
| --- | --- | --- | --- |
| **Link speed** | Nominal bit rate of physical/logical link, e.g., 1 Gb/s Ethernet | NIC `ethtool`, Windows Adapter Status, switch port | WAN path and apps definitely reach 1 Gb/s |
| **Provisioned/contracted bandwidth** | Service tier per direction/contract/SLA, possibly CIR/PIR | ISP/service contract, SD-WAN/edge config | Automatically equals link speed or goodput |
| **Capacity/path bottleneck** | Max usable rate of constraining hop under conditions | Controlled tests, interface counters, device configs | One single test gives exact capacity |
| **Throughput** | Data successfully crossing a layer over an interval, typically bit/s | Interface counters, `iperf` receiver, transport stats | Equals app goodput or raw wire bitrate |
| **Goodput** | **Useful application data** received/completed per second, excluding overhead/retries | Apps, file transfers, layer-defined `iperf` | Equals wire throughput |
| **Utilization** | Ratio of current rate / reference capacity at same layer and direction | Counter delta divided by link or shaper rate | 30% link means 70% free end-to-end |
| **Latency / RTT** | One-way or round-trip time, ms | Ping/TCP RTT/tracing; one-way needs synced clocks | Rising RTT always means firewall |
| **Jitter / loss** | Delay variation; packet loss/drops per definition | RTP/UDP counters, `iperf3` UDP, QoS/NIC/Wi‑Fi metrics | Tools share identical loss/jitter definitions |

**Units:** `Mb/s` is megabits/s (typically base-10), `MB/s` is megabytes/s. Before overhead:

~~~text
100 Mb/s ÷ 8 = 12.5 MB/s
200 Mb/s ÷ 8 = 25.0 MB/s
1 Gb/s   ÷ 8 = 125 MB/s
~~~

A file copy displaying 20 **MB/s** does not mean "only 20 **Mb/s**"; it corresponds to ~160 Mb/s goodput before accounting for measurement mechanics, compression, caching, and app bytes.

### 2.2. Different Layers of "Bytes"

~~~text
L1/L2 on wire: Ethernet framing, optional VLAN, FCS,
               preamble/IFG, and physical overhead
IP:            IP packet bytes, potentially including outer tunnel IP
TCP/UDP:       segments/datagrams, retransmissions, QUIC overhead
TLS/HTTP:      encrypted records/frames/headers or plaintext
Application:   file bytes, response bodies, gRPC messages
~~~

**Do not subtract every overhead twice.** If a tool measures **IP throughput**, do not add L2 FCS into that figure; when reporting **application goodput**, account for retransmissions, TLS/HTTP, VPN/encapsulation, and sometimes compression. A 100 Mb/s circuit **never guarantees** an app receives exactly 12.5 MB/s.

### 2.3. Transfer Direction Is Mandatory

~~~text
Client C                         Backend S
192.0.2.10                       203.0.113.20
    |                                 |
    | HTTP upload / TCP C→S           |
    |-------------------------------->|
    |                                 |
    | Download / TCP S→C              |
    |<--------------------------------|
~~~

At the client, **upload/egress** leaves the machine; at the server, the very same packet is **ingress**. An asymmetric 20 Mb/s upload / 200 Mb/s download WAN makes C→S slow while S→C stays fast. On network devices, QoS shaping normally sits on interface/queue **egress**, though limits can sit elsewhere; always state **enforcement point and direction from the device's perspective**.

## 3. Classifying Symptoms Before Running Measurements

Never start by firing a heavy speedtest. Scope the symptom with questions:

- Slow **always** or only at peak hours? One site or all sites?
- Slow on **upload**, **download**, both, or only one protocol/port?
- Is a single TCP stream slow, and do multiple streams add up?
- Does aggregate throughput across multiple users hit a **steady flat ceiling**?
- Does latency climb **under load** or stay high even while idle?
- Do packet drops/losses at interfaces, queues, QoS classes, or receivers rise in the same window?
- Do voice/video suffer worse than file transfers, or does only one app fail?
- Do Wi‑Fi clients show high retries/weak signal, fluctuating PHY rates, and how does an **Ethernet control** perform?
- Is the slowdown **network-wide** or isolated to app/browser/cache/proxy/backend/disk?

### 3.1. Symptom and Hypothesis Matrix

| Symptom | Priority Hypothesis to Test | Do Not Jump To |
| --- | --- | --- |
| One TCP stream 20 Mb/s, four streams total 80 Mb/s | RTT/window, per-flow fairness/rate cap, app/socket limit | ISP definitely caps entire circuit at 20 Mb/s |
| One and four streams both total ~25 Mb/s; multiple users total ~25 | Aggregate shaper/policer, path bottleneck, 25 Mb/s uplink | Rate limit definitely sits at the ISP |
| Steady 25 Mb/s upload, 180 Mb/s download | Asymmetric access tier, egress shaper, tunnel direction, server RX | Duplex mismatch before inspecting NIC |
| Idle latency 15 ms, upload latency 200 ms with low loss | Queue build-up/bufferbloat, AQM, upload bottleneck | Zero loss means zero congestion |
| Oscillating throughput and rising loss near an interface | Congestion/queue drops, wireless retries, policer, receiver overload | Physical link loss without checking layer counters |
| Only voice degrades when backups run | QoS classification/scheduler, congestion, RTP/codec jitter buffer | Setting DSCP EF in app guarantees priority |
| Link negotiates 100 Mb/s instead of 1 Gb/s | Cable/PHY/auto-negotiation, switch port config | ISP WAN is throttled |
| TCP/HTTPS slow yet UDP test normal | TCP window/RTT, app/receiver, traffic-class difference | TCP is exclusively "throttled" |
| Low-rate UDP clean, high-rate UDP heavy loss | Policer, queueing/bottleneck, kernel/NIC/socket drops | Policer proven without seeing counters |
| Only one app/CDN/region slow | Backend, TLS/HTTP/proxy/CDN, route, QoS class | Entire Internet path is slow |

There is no universal "good jitter threshold" across all apps. VoIP, gaming, file transfer, and gRPC streaming each have distinct SLOs; use **published service objectives** and live observations rather than invented thresholds.

## 4. Mapping the Path and Potential Enforcement Points

A flow can pass through multiple policy points:

~~~text
Wi-Fi Laptop
  (radio retries, PHY/MCS, airtime)
     |
     v
Access Point / Switch (port speed, queues)
     |
     v
Site firewall / SD-WAN edge (classification, DSCP, shaper)
     |
     v
VPN/IPsec/WireGuard tunnel (crypto CPU, overhead, path MTU)
     |
     v
ISP WAN (CIR/PIR, policer, congestion, routing)
     |
     v
Cloud LB / VPC egress (instance quotas, NIC, QoS)
     |
     v
Proxy / API (connection pools, rate limiting, HTTP/gRPC)
     |
     v
Backend / storage (CPU, disk, workers/backpressure)
~~~

**At each point**, record:

1. Actual IP/port/protocol (pre/post-NAT, VPN, proxy), interface/queue/zone.
2. Egress/ingress direction and whether that interface **actually carries the traffic**.
3. Link speed and **bandwidth policy** per interface, VLAN, tenant, application, subscriber, DSCP, or 5-tuple.
4. Byte/packet/drop/mark/queue-backlog counters for that exact traffic class.
5. Background/concurrent flows, timestamp, direction, and contracted caps.

### 4.1. End-to-End Bottleneck Is the Minimum Under Equal Conditions

Simple example for one TCP flow:

```text
Client LAN link          1000 Mb/s
Site VPN tunnel budget    120 Mb/s
WAN egress shaper          40 Mb/s
Cloud frontend           1000 Mb/s

Rough linear upper bound across all hops:
    ≤ min(1000,120,40,1000) = 40 Mb/s
```

This is an **upper-bound model** only when all four rates govern **the same traffic, direction, and units**. QoS classes, burst credits, tunnel overhead, background traffic, CPU, RTT/windows, and packet loss can push goodput below 40. Another path bypassing the 40M shaper can run faster; never say "the site is 40 Mb/s" for every app.

### 4.2. Traffic Classes and Proxy Legs

When an HTTPS client hits a reverse proxy, the proxy opens a fresh connection to the backend. QoS on **client→proxy** does not automatically apply to **proxy→backend**. Source IPs, destination ports, DSCP, TCP connections, and encryption differ; QoS classification may also inspect outer tunnel packets instead of inner app flows. Separate both legs and correlate by request ID/timestamp.

## 5. Intentional Rate Limiting: Shapers and Policers

**Traffic shaping** and **traffic policing** both enforce rate limits, yet their mechanisms and symptoms differ.

### 5.1. Shaping (Queueing to Pace Output Rate)

A shaper typically **delays** excess packets in a queue and transmits at the target rate; if the queue fills completely, drops still occur. Shapers may allow bursts depending on algorithm, bucket, and config.

```text
Traffic arriving: 80 Mb/s
                   |
                   v
          [QUEUE / SHAPER 30 Mb/s]
              |         |
              |         +-- backlog grows when input > output
              v
          Egress ~30 Mb/s

When sustained load exceeds 30 Mb/s capacity:
  queue delay rises while buffer has space;
  eventually drops/ECN or backpressure if bounded.
```

**Clues:** throughput hovers around target rate, backlog/sojourn delay rises when offered load exceeds rate, and queue counters show sent rate alongside queued/drops. **Never assume** shapers always have zero loss or always add huge latency: AQM/schedulers can keep delay low, and self-paced apps may never fill the queue.

### 5.2. Policing (Metering and Dropping/Remarking Excess)

A policer meters traffic against rate/burst limits and **drops** or **remarks** excess packets immediately rather than holding them in a shaper queue to smooth bursts. It produces burst drops/loss whenever senders overshoot.

```text
Traffic arriving: 80 Mb/s
                   |
                   v
          [POLICER 30 Mb/s]
              |           |
              |           +-- exceeds token budget:
              |               drop or remark
              v
          Conforming traffic accepted
```

**Clues:** policy counters show conform/exceed/violate, and packet drops/remarks spike when exceeding threshold; TCP retransmits and UDP loss rise. Yet **loss is not exclusive to policers**: congested queues, Wi‑Fi, NICs, and receivers drop packets too. Confirm a policer only with concurrent policy/interface/direction/traffic-class counter deltas.

### 5.3. Token Buckets: Rate and Burst Both Matter

Simple model:

```text
Rate (r):   average token replenishment, bytes/s
Bucket (B): maximum token capacity, bytes

Over interval Δt, conforming bytes approximately:
    ≤ r × Δt + B

Max burst depends on bucket size, current tokens,
minimum granularity, and actual implementation.
```

Suppose `r = 20 Mb/s` (2.5 MB/s) and `B = 1 MB`. Over a short `Δt = 0.1 s` interval starting with a full bucket, allowed bytes can reach:

```text
r × Δt + B
= 2.5 MB/s × 0.1 s + 1 MB
= 1.25 MB in 0.1 s
```

**Do not claim a shaper/policer guarantees 100 Mb/s for 0.1 s** from this model: the bucket may not start full, algorithms/clocks/granularity vary, and packet sizing or other policies constrain bursts. This explains why overly brief tests **exceed average rate caps** using burst credit rather than proving the cap "isn't working".

### 5.4. CIR, PIR, CBS, EBS, and Policy Variants

Devices/ISPs use terms like:

- **CIR** (*Committed Information Rate*): guaranteed/committed rate per policy and contract.
- **PIR** (*Peak Information Rate*): peak rate allowed under burst/excess conditions.
- **CBS/EBS** (*Committed/Excess Burst Size*): burst parameters in dual-rate algorithms.
- **Rate limits** keyed by user/tenant/subnet/DSCP/port/protocol or application identity.

Never force one token-bucket formula onto every vendor product. Some use multi-color marking (green/yellow/red), DSCP remarking instead of drops, hierarchical scheduling, or burst credits; read the **actual policy and counters**, not just a label like "QoS 50M".

## 6. Quality of Service (QoS): Prioritizing Under Contention

**QoS** creates zero new physical bandwidth. It classifies traffic and arbitrates scarce capacity, becoming decisive **under congestion**. One traffic class can achieve better latency/loss while another slows down, without raising aggregate throughput.

```text
Packets arrive at egress interface
        |
        v
Classifier: source/dest, app, VLAN, DSCP, ACL...
        |
        v
Marker: set / preserve / remark DSCP, ECN handling
        |
        v
Class queues: voice | interactive | bulk | best effort
        |
        v
Scheduler: strict priority, weighted fair, DRR, etc.
        |
        v
Shaper / AQM / Policer / physical link
        |
        v
Outbound packets
```

This is a **generalized model**; actual pipeline order varies by platform (policers may sit at ingress, parent shaper at root, AQM on child queues). Seeing a class named "voice" does not guarantee it matched real RTP or delivers zero jitter.

### 6.1. Priority Queues, Weighted Scheduling, and Starvation

| Mechanism | Characteristics | Risk If Misconfigured |
| --- | --- | --- |
| **Strict priority** | High-priority class drains first whenever packets wait | Lower classes can **starve** if priority class sustains heavy load |
| **Weighted fair / WRR / DRR** | Allocates service by weights and policy | Mistaking weights for hard bandwidth caps; ignoring totals and bursts |
| **Hierarchical QoS** | Parent shaper governs child classes | An "80 Mb/s" child cannot sustain above a 30 Mb/s parent in the same direction |
| **AQM (FQ-CoDel/CoDel/RED...)** | Controls delay/queues via proactive early drops/marks | Must fit app and deployment point; does not eliminate all loss |
| **ECN** | Marks congestion instead of solely dropping when endpoints support it | Enabling ECN at one hop does not ensure end-to-end compliance |
| **Per-class policer** | Drops/remarks class traffic exceeding its profile | Class degrades from remarks/drops even while link has spare headroom |

**Do not infer** from an aggregate throughput graph that a class has a fixed "guaranteed" rate. With weighted schedulers and idle peer classes, traffic borrows unused capacity; exact guarantees depend on configuration/implementation.

### 6.2. Symptoms of Misconfigured QoS Prioritization

- Voice/RTP suffers **rising packet loss/jitter** when backups/uploads run, despite voice needing only a few Mb/s.
- Voice queue drops climb, or voice packets land in **best-effort** instead of an interactive queue.
- One class saturates while the overall interface stays underutilized due to a **per-class policer/shaper**.
- DSCP set at the source gets **remarked to CS0** at the edge or ignored across the WAN.
- Return direction applies a different policy than request direction, causing one-way voice issues or asymmetric up/down speeds.

Still, Wi‑Fi interference, jitter buffers, codec CPU, or app bugs also break audio. Inspect receiver RTP stats and uplink queues/counters rather than trusting a DSCP label.

## 7. DSCP, ECN, and Trust Boundaries

Inside IP headers, the **DS field** normally holds **6 bits of DSCP** and **2 bits of ECN**. DSCP requests a Per-Hop Behavior per policy; ECN signals congestion notification when endpoints and networks support it.

### 7.1. DSCP Is Not Speed

| Example | Decimal DSCP | General Meaning | Limitation |
| --- | ---: | --- | --- |
| **CS0** / Best Effort | 0 | Common default | Does not mean packets always lose every queue |
| **EF** | 46 | Typically delay-sensitive traffic like voice | No priority guaranteed without matching policy |
| **AF31** | 26 | Assured Forwarding class 3, drop precedence 1 | Outcome depends on each domain's scheduler/policer |
| **CS6** | 48 | Typically reserved for network-control traffic | Never arbitrarily tag user apps as CS6 |

**Core fact:** DSCP is a **classification hint**, not an end-to-end contract. ISPs, clouds, VPNs, or firewalls may trust, rewrite, tunnel-copy, or bleach DSCP. Observing EF at the client **never proves** EF survived to the server or rode a priority queue.

### 7.2. Inspecting DSCP in Wireshark and Linux

~~~text
Wireshark display filter (IPv4 when supported by dissector):
    ip.dsfield.dscp == 46

IPv6 only if supported by version/capture:
    ipv6.tclass.dscp == 46
~~~

Verify exact field names in your Wireshark/TShark build (autocomplete/`tshark -G fields`). Inside VPNs, distinguish **inner DSCP** from **outer DSCP**; encrypted outer packets may carry copied or remarked values.

~~~bash
# Capture authorized traffic only, bounded by packet count and time.
sudo tcpdump -ni eth0 -vv -s 128 -c 80 \
  'host 192.0.2.10 and host 198.51.100.20'
~~~

`tcpdump -vv` prints ToS/traffic class, formatted per tool version. **Do not analyze DSCP using raw hex ToS labels while forgetting ECN bits**: separate the six DSCP bits from the two ECN bits via dissector fields.

### 7.3. ECN and Congestion Indication

ECN allows routers/queues to **mark congestion** rather than dropping eligible packets. Endpoints process CE marks and react at transport (e.g., TCP ECN or QUIC ECN per implementation). **Do not infer** CE marks mean packets dropped; likewise, "no CE" does not mean zero congestion—traffic may not be ECN-capable, or devices may drop without marking.

### 7.4. Wi‑Fi WMM / 802.11 QoS

On Wi‑Fi, traffic maps into **access categories** (Voice, Video, Best Effort, Background) via WMM policies; this is not a fixed 1:1 DSCP mapping across every AP/client. Airtime, signal, PHY/MCS, retries, channel contention, and AP/client queues govern latency.

Clean wired LAN tests alongside poor Wi‑Fi tests **point toward** radio/airtime or WMM policy. Never mark all traffic DSCP EF trying to "boost Wi‑Fi"; that breaks fairness and degrades real voice.

## 8. Building an Evidence Model with Four Questions

Before any test, write down:

1. **Who/which flow is affected?** Client, subnet, VLAN, user, site, app, traffic class, hostname, port/protocol, and 5-tuple.
2. **Where?** Which interface, ingress/egress, WAN direction, VPN inner/outer, pre/post-NAT, host vs. container.
3. **When?** Peak or off-peak, background load, measurement interval, counter resets/policy rollouts, and timezone.
4. **At which layer?** NIC bytes, WAN in/out, TCP receiver throughput, app goodput, RTT/jitter/loss, and response times.

**Tests under mismatched conditions cannot be compared cleanly.** Comparing peak-hour Wi‑Fi laptop `iperf3` against off-peak wired VM speedtests fails to isolate a WAN bottleneck.

### 8.1. Controlled Comparisons: Vary One Variable

| Comparison | Hold Constant | Vary Only | What It Isolates |
| --- | --- | --- | --- |
| A ↔ B | Same client, server, port, steady background | 1 TCP stream vs. multiple streams | Per-flow cap/window vs. aggregate cap |
| A ↔ C | Same endpoints, protocol, stream count | Upload vs. download | Asymmetric route/rate policy |
| A ↔ D | Same lab TCP test, time window | Wi‑Fi vs. wired cable | Radio/airtime vs. WAN/server |
| A ↔ E | Same traffic class, endpoints | Off-peak vs. peak window | Contention/oversubscription |
| A ↔ F | Same client/server, route | TCP vs. UDP at safe rate | Transport behavior and protocol policy |
| A ↔ G | Same app request | VPN on vs. approved direct route | Tunnel overhead/MTU/crypto or alternate route |

Switching VPN or protocol **can simultaneously shift route/NAT/DSCP**, so log side-effect variables. Controlled tests **narrow hypotheses**, not always yielding a single proof alone.

## 9. Speed Measurements Must Account for Bandwidth, Throughput, and Time Window

### 9.1. Counter Deltas Beat Cumulative Snapshots

Devices keep byte/packet/drop counters since boot or reset. Reading `drop=18723` tells nothing about whether drops occur right now. Take **deltas across the test window**.

~~~text
T0 (10:00:00):
  tx_bytes = 1,000,000,000
  tx_drops = 1,000

T1 (10:00:10):
  tx_bytes = 1,300,000,000
  tx_drops = 1,120

Delta bytes  = 300,000,000 B over 10 s
Bitrate      = 300,000,000 × 8 / 10 = 240 Mb/s
Delta drops  = 120 packets over 10 s
~~~

**Illustrative example**, not a real measurement. For valid conclusions:

- Both snapshots come from the **exact same interface/queue/counter source** with no resets/wraps/restarts between them.
- Bitrate reflects **that layer's byte counter**, not automatically goodput.
- Computing drop **percentage** requires a compatible attempted/arrived denominator; `tx_drops / tx_packets` can be inaccurate depending on device/counter semantics.
- When multiple flows share the interface, 240 Mb/s is the **interface total**, not proof the API flow used 240.
- 10-second sampling can hide millisecond microbursts; use fine-grained queue drop histograms/telemetry when suspecting bursts.

### 9.2. Average Rates Hide Microbursts

A 1 Gb/s interface averaging 200 Mb/s over 60 seconds can still suffer **short microbursts** exceeding queue/egress capacity, especially when multiple ingress ports fan into one uplink. Therefore:

~~~text
Average utilization < 100%
does NOT rule out:
  queue overflow during bursts,
  per-class policers,
  egress congestion on another port,
  NIC ring/driver drops,
  apps failing to drain sockets promptly.
~~~

Inspect per-class drop/mark counters, queue occupancy/sojourn delay, high-res telemetry, or two-sided captures where authorized. Never trust a 5-minute dashboard average to prove zero congestion.

### 9.3. Percentiles and Baselines

Record per-interval throughput, median/p95/p99 RTT if sample counts suffice, app-appropriate jitter, loss/queue drops, and endpoint metrics. **Never use one universal percentile threshold**: voice/video, web, and bulk transfers have distinct SLOs. Compare baselines matching traffic type, direction, site, time of day, and user count.

## 10. Active Test: Bounded TCP `iperf3`

`iperf3` helps when both client and server are **owned/authorized for testing**. It removes HTTP backend/disk variables, yet **does not replace production application tests**. Never install `iperf3` publicly on the Internet or open firewall ports without process.

### 10.1. Lab Test Setup

~~~bash
# On authorized LAB server: bind listener to internal IP,
# open minimal firewall scope per test policy.
iperf3 -s -B 203.0.113.20 -p 5201

# On LAB client: single TCP stream, bounded short run.
iperf3 -c 203.0.113.20 -p 5201 -t 10 -P 1

# Reverse sender direction: LAB server sends to client.
iperf3 -c 203.0.113.20 -p 5201 -t 10 -P 1 -R
~~~

**Lab command illustrations only; never run outside authorized networks.** `-R` reverses **data sender/receiver** while keeping the control connection; do not treat one reverse run as testing every bidirectional routing aspect. TCP load pushes toward path limits; **never run uncapped TCP tests on sensitive production links without max-load authorization**.

### 10.2. Single vs. Multiple TCP Streams

~~~bash
# Lab / approved load budget only.
iperf3 -c 203.0.113.20 -p 5201 -t 10 -P 1
iperf3 -c 203.0.113.20 -p 5201 -t 10 -P 4
~~~

If one stream hits 20 Mb/s yet four streams total 75 Mb/s, that **suggests** no hard 20 Mb/s aggregate cap across all test traffic. Causes include per-flow fairness/rate policers, RTT/window, congestion control, CPU, or `iperf` behavior—insufficient by itself to claim "ISP caps every TCP connection at 20 Mb/s".

If both `-P 1` and `-P 4` total ~25 Mb/s, inspect **aggregate shapers, server caps, link bottlenecks, and competing traffic**. Never spawn dozens of streams just to overpower traffic; keep stream counts aligned with goals and budgets.

### 10.3. Sender vs. Receiver Bitrate

`iperf3` reports sender/receiver bitrates, TCP retransmissions, and per-interval lines. Always:

- Compare **receiver throughput** against sender rate to confirm bytes arrived.
- Record `iperf3` version, OS/TCP stack, stream count, TCP window/autotuning, host CPU, and duration.
- Inspect per-interval trends, not just the final line.
- If the server is CPU-bound, a low number does not prove low WAN capacity.
- On long paths, TCP ramp-up and congestion control may take multiple intervals, while still staying within authorized test limits.

### 10.4. Application Goodput Can Diverge from `iperf`

Slow HTTP responses despite fast `iperf3` can stem from TLS handshakes, reverse proxy buffering, connection pools, HTTP/2 flow control, backend CPU/DB, disk, WAF, or L7 rate limiting. Conversely, fast `iperf3` on port 5201 does not prove **port 443/QUIC** shares the same QoS class or route.

## 11. Active Test: UDP `iperf3` to Evaluate Rate/Loss/Jitter

UDP lacks TCP-style congestion backoff; setting sender rate past capacity causes drops. Therefore UDP tests must **explicitly cap rate within authorized limits**, inspect receiver stats, and never run `-b 0` or floods outside labs.

~~~bash
# Authorized LAB link only, sender actively capped at 10 Mb/s.
iperf3 -c 203.0.113.20 -p 5201 \
  -u -b 10M -t 10

# Step up or down ONLY with approval,
# changing one variable per run.
iperf3 -c 203.0.113.20 -p 5201 \
  -u -b 5M -t 10
~~~

**Interpreting results:** sender target rate never guarantees the network delivered that rate; receiver bitrate, lost/total datagrams, and reported jitter are key. `iperf3` UDP jitter uses the tool's algorithm and **does not substitute** for real voice app RTP jitter/packet loss. Receivers can also drop due to CPU/socket buffers rather than the network. Clock sync and pacing also affect one-way measurements.

### 11.1. Safe Stepped Testing

On a lab path expected to handle 20 Mb/s: test `-b 2M`, `5M`, `10M` as agreed, stopping once receiver/queue/drop counters approach thresholds or affect peer traffic. **Never jump to 100M/1G** just to "find the exact drop point". Capacity stress tests require dedicated change windows and alerts.

### 11.2. Why 10 Mb/s UDP Loss Does Not Automatically Mean a 10M Policer

Datagrams can drop from:

- NIC RX/TX ring overflows, driver drops, or kernel softnet backlogs.
- Socket receive buffer overflows (`RcvbufErrors`) or slow app reads.
- Firewall/policer/NAT timeouts/rate controls.
- Underlay/overlay queue overflows.
- Wi‑Fi retries/airtime/interference or MTU/fragment reassembly.
- Receiver CPU unable to keep up with datagram rate.

Inspect `ss -u -m`, `nstat`/`netstat -su`, `ip -s`/`ethtool -S`, queue counters, and **two-point** captures when needed. **Never sum drop counters across multiple layers as independent losses** if they double-count the same dropped packets.

## 12. Latency, Jitter, and Loss: Idle vs. Loaded

A path sustaining 25 Mb/s may satisfy backups while ruining voice if queueing inflates RTT. To separate:

1. Measure baseline RTT/jitter/loss at low load against authorized endpoints.
2. Measure during an **approved loaded window**, preferring existing live workloads over artificial saturation.
3. Compare ingress/egress queue backlogs, drops, ECN marks, and user QoE.
4. Compare segments (client→gateway, gateway→backend) to isolate hops.

~~~bash
# Linux: small-count ICMP Echo, no flooding
ping -c 10 -i 0.5 -W 2 198.51.100.20

# Inspect actual route to authorized endpoint
ip route get 198.51.100.20

# If tracepath exists; do not assume every hop replies
tracepath -n 198.51.100.20
~~~

**ICMP caveats:** routers/endpoints can rate-limit or deprioritize ICMP Echo, so ping loss does not automatically equal TCP/QUIC packet loss. Traceroute/`mtr` can show non-responding mid-hops due to ICMP policy while transit traffic flows cleanly. Never blame "hop 5" solely because probes to hop 5 timed out; inspect the **final destination, subsequent hops**, router telemetry, and QoS classes.

### 12.1. Jitter Has No Single Universal Formula

Tools and specs define jitter differently: **packet delay variation**, inter-arrival deviation, or RFC-based RTP jitter. Never compare "`iperf3` jitter 4 ms" directly against "RTP jitter buffer 4 ms" without confirming identical definitions and sampling. A path with 20 ms average RTT yet 220 ms p99 during uploads breaks interactivity despite a clean average.

### 12.2. Bufferbloat: Throughput Good Yet Latency Broken

~~~text
Idle:
  Baseline RTT ~15 ms

During continuous upload:
  Uplink shaper/bottleneck ~25 Mb/s
  Queue buffers many packets → RTT ~180–250 ms

Throughput:
  still near 25 Mb/s

Impact:
  Voice/video/game/input latency degrades,
  short gRPC deadlines may time out.
~~~

**Illustrative example.** Diagnose using RTT under real load, queue occupancy/sojourn delay, and counters. Properly tuned AQM/flow queueing cuts delay by bounding queues, yet never enable new edge qdiscs in production without design review—changes alter fairness and loss site-wide.

## 13. Linux: Verifying Links, Routes, Sockets, and Drops

### 13.1. Inspecting Interface Link Speed, Duplex, and Status

~~~bash
# Read-only; eth0 is illustrative, match actual interface.
ip -br link
ip -s -s link show dev eth0

# Link negotiation / driver, where supported
sudo ethtool eth0
sudo ethtool -S eth0

# Routes and source IP/interface selection
ip -4 route
ip -6 route
ip -4 route get 198.51.100.20
~~~

**If `Speed: 100Mb/s` appears on an expected 1 Gb/s port**, inspect the peer switch port, cable/PHY, auto-negotiation, CRC errors, collisions, and configured speed. Yet negotiated 100 Mb/s **does not prove** every app is capped at 100: WAN might still be 20, or the app might cap lower.

Never hardcode duplex/speed or disable auto-negotiation before checking both ends; mismatches worsen errors.

### 13.2. NIC Errors vs. Queue Drops

~~~bash
# Link-layer counters
ip -s -s link show dev eth0

# Driver-specific counters (names vary by NIC/driver)
sudo ethtool -S eth0

# Kernel protocol counters, if nstat is installed
nstat -az

# TCP/UDP protocol statistics, if available
netstat -s
~~~

Rising `rx_crc_errors`/`rx_length_errors` suggests physical link errors (NIC-dependent), while `tx_dropped` points to queues/drivers; `tcp retransmits` reflects transport without naming the drop hop. Counter names/accounting vary by OS/NIC, so **verify platform counter meanings**, compute deltas, and align directions. `rx_dropped` does not mean a remote router QoS policer dropped the packet.

### 13.3. Socket-Level TCP Metrics

~~~bash
# TCP connections and TCP_INFO, read-only metadata.
ss -tin

# Filter to specific peer IP, syntax depends on iproute2
ss -tin 'dst 198.51.100.20'
~~~

Some `ss -ti` builds output `rtt`, `rttvar`, `cwnd`, `ssthresh`, `mss`, `pmtu`, `retrans`, `delivery_rate`, `pacing_rate`, `rcv_space`, or similar fields. **Not all fields appear** on every kernel or congestion algorithm.

- **Low `cwnd`** at high RTT or under loss throttles single flows.
- Small **receive windows** or slow app socket reads create receiver bottlenecks.
- **Delivery rate** is a transport flow estimate, not an ISP SLA.
- **Retransmissions** reflect loss/reordering without pinpointing where packets dropped.

If a TCP flow is app-rate-limited, socket metrics can look completely clean because the app simply supplies too little data; check application bytes/s and logs.

## 14. Linux `tc -s`: Inspecting Real QoS Instead of Guessing

Linux Traffic Control implements qdiscs, classful scheduling, classifiers, policing, and shaping. Not every host relies on `tc` for all QoS; eBPF, NIC hardware offloads, CNIs, network appliances, and cloud policies sit outside `tc` visibility.

### 14.1. **Read-Only** Commands

~~~bash
# View qdiscs on all interfaces / one interface
tc -s qdisc show
tc -s qdisc show dev eth0

# View class tree and stats if qdisc is classful
tc -s class show dev eth0

# View ingress/egress filters under appropriate parents
tc -s filter show dev eth0 ingress
tc -s filter show dev eth0 egress

# If using clsact, query alternate parent
tc -s filter show dev eth0 parent ffff:
~~~

Filter syntax/visibility depends on `iproute2` version, qdisc, direction, and hardware offload; empty output **does not prove** zero QoS exists elsewhere. Any `tc qdisc add/change/del`, `tc class change`, or `tc filter replace` **modifies configuration** and is out of scope for observation.

### 14.2. Reading Illustrative Output

~~~text
qdisc tbf 1: dev eth0 root refcnt 2
 rate 25Mbit burst ... latency ...
 Sent 312500000 bytes 250000 packets
 (dropped 520, overlimits 1800 requeues 0)
 backlog 12500b 10p
~~~

Output above is **illustrative only**, not universal syntax/counter semantics across kernels. Questions to ask:

1. Is `dev eth0` the flow's actual egress interface?
2. Is `rate 25Mbit` a parent bottleneck for the class or a separate qdisc?
3. Rising `overlimits` can mean **packets waited for tokens/shaping**, **not dropped packets**.
4. Did `dropped` climb during the test or accumulate beforehand?
5. Do `backlog`, `requeues`, queue discipline, and AQM add latency?
6. Do multiple traffic sources share the qdisc, or does hardware offload bypass counters?

**Key point:** `tc -s` can prove **a 25 Mb/s local shaper is configured and active** on that interface, yet cannot prove the ISP also caps at 25 Mb/s. Measure both sides and verify the path to locate the cap.

### 14.3. Ingress Policing and Egress Shaping Are Asymmetric

On Linux, shaping normally runs on egress qdiscs; ingress policers/filters drop or redirect to IFB by design. Seeing no egress qdisc on a client **does not rule out** an inbound cap at the gateway or cloud host. Where IFB/clsact/XDP exist, map the real pipeline before interpreting counters.

## 15. Windows: Inspecting Link Speed, Counters, and QoS Policies

These PowerShell commands are **read-only**; exact property/cmdlet names and availability depend on Windows build, privileges, and modules.

~~~powershell
# Adapters and current negotiated link speed
Get-NetAdapter |
  Format-Table Name, Status, LinkSpeed, InterfaceDescription

# Traffic/error/drop statistics where driver supports
Get-NetAdapterStatistics -Name "Ethernet"

# IP and routing to verify actual path
Get-NetIPConfiguration
Get-NetRoute -AddressFamily IPv4

# Active TCP connections, not path bandwidth
Get-NetTCPConnection -State Established

# Policy-based QoS if module/Windows edition supports it
Get-NetQosPolicy
~~~

**Host-displayed Windows QoS policies do not guarantee WAN compliance**: gateways or NICs can rewrite DSCP, Group Policies or other rules may apply, or apps may miss executable/path/port matches. Many sites enforce SD-WAN/hardware QoS outside Windows visibility.

### 15.1. Windows Cross-Checks

- `LinkSpeed` is local NIC speed, not Internet bandwidth.
- `Get-NetAdapterStatistics` varies by driver; do not read `DiscardedPackets` automatically as ISP policing.
- `Get-NetQosPolicy` may be absent, empty, or partial; verify **effective policy** and actual packet markings.
- VPN virtual adapters/Hyper-V/WSL2 use distinct interfaces/logical paths from physical NICs.
- `Test-NetConnection -Port 443` tests basic TCP connectivity, **not** bandwidth/jitter/QoS.

For WMM/roaming/wireless PHY, inspect WLAN controller/client telemetry as authorized; never assume Windows showing 866 Mb/s Wi‑Fi PHY equals 866 Mb/s TCP app throughput.

## 16. Network Devices, SD-WAN, ISP, and Cloud: Read Effective Policy

Rate limits can sit at **WAN router egress**, firewall ingress, SD-WAN tunnel classes, wireless controllers, switch QoS, cloud virtual NICs, load balancers, CDNs, or subscription/tenant quotas. Seeing `permit TCP 443` confirms **traffic is permitted**, not that shaping or policing is absent afterward.

### 16.1. Counters to Request from Device Owners

| Source | What to Inspect | Diagnostic Question |
| --- | --- | --- |
| WAN physical/logical interface | Link bandwidth, in/out octets, errors, discards, directional utilization | Is uplink congested or seeing PHY errors? |
| Egress queue | Enqueued/dequeued bytes, backlog/sojourn, drops, ECN marks | Which queue experiences congestion? |
| Parent shaper | CIR/rate, burst, sent/overlimit, policy class association | Is there a 25 Mb/s aggregate cap for this site/traffic? |
| Policer | Conform/exceed/violate packets, drops/remarks | Is excess traffic dropped or DSCP-remarked? |
| Child class/priority | Matched bytes, offered rate, queue limits, drops | Which class holds RTP/HTTPS? |
| QoS marking trust | Pre/post-ingress/egress DSCP, rewrite counters | At which hop is DSCP bleached/changed? |
| VPN/SD-WAN tunnel | Outer bytes, encrypt/decrypt counters, per-tunnel classes, loss/jitter/path | Is tunnel or underlay limiting, did failover switch paths? |
| ISP/service provider | CIR/PIR, direction, shaping/policing SLA, bursts, drop/remark counters if shared | Does provisioned cap differ from contract? |
| Cloud NIC/instance | Egress bandwidth quota, burst credits, pps limits, appliance CPU | Did VM/ENI hit platform caps before the WAN? |
| Proxy/application | Concurrent requests, rate-limit responses, connection pools, upstream timings | Slow due to L7/workers instead of link? |

**Caveat:** counter names differ across Cisco, Juniper, Arista, Fortinet, Linux, cloud, ISP, and SD-WAN platforms—even identical names can have different semantics. Never invent CLI syntax for an unknown model; request **effective policy / queue / class-map counters** per vendor docs and access rules.

### 16.2. Hierarchical QoS: A Parent Cap Constrains All Children

~~~text
WAN egress interface
    |
    +-- Parent shaper 25 Mb/s
          |
          +-- Voice priority class: configured dedicated protection
          +-- Video class: weighted share
          +-- Bulk class: weighted share

Total egress still shares the 25 Mb/s parent budget;
voice+video+bulk cannot each consume arbitrary amounts independently.
~~~

If a child class config reads "bandwidth 80 Mb/s" yet an active **25 Mb/s parent shaper** wraps it, total traffic cannot sustain above 25 Mb/s in that direction. A single class can also hit a **5 Mb/s per-class policer** despite free headroom on a 200 Mb/s link. Always inspect **parent, child, direction, and classification order**.

### 16.3. ISP: Separating Contract, Provisioned Rate, and Measured Traffic

Contracts define downlink, uplink, CIR, best-effort, contention, and bursts. An ISP may police at ingress into their core or shape at the customer edge; yet observing 25 Mb/s at a client does not pinpoint **the ISP** as the source.

Reasonable workflow:

1. Verify contracted limits per direction for the exact service/circuit.
2. Pull simultaneous counters from **CE (customer edge)** and **PE (provider edge)** when permitted.
3. Rule out local NIC/Wi‑Fi, SD-WAN/VPN/host shapers, and app limits first.
4. Test across multiple sources/dests/times, logging 5-tuple/DSCP/class mappings.
5. If data points to an ISP policer, escalate with **exact rates, counters, and test windows** instead of saying "the network is throttled".

Never demand the ISP "turn off QoS" without knowing the impact on peer tenants or protected classes.

### 16.4. Cloud/Virtualization Enforces Limits Beyond Ethernet Link Speed

Cloud VMs/instances face limits on **instance tier, virtual NICs, packets per second, aggregate/burst egress, storage/cross-zone bandwidth, load balancer capacity**, or appliance CPU. A guest OS showing `LinkSpeed: 10 Gbps` reports a virtual NIC speed, **not provider-guaranteed throughput**.

An instance pushing high pps of small packets can hit CPU/pps ceilings at low bit/s. Conversely, large TCP flows can approach link rate at low pps. Inspect **bytes/s, packets/s, softirq CPU, NIC drops, burst credits, and directional quotas** rather than relying on one metric.

### 16.5. SD-WAN Path Selection and Failover

SD-WAN switches paths based on latency/jitter/loss SLAs, traffic classes, or policy. Failing over from fiber to LTE changes:

- Provisioned uplink/downlink rates and RTT.
- Outer IP/port, NAT, MPLS/Internet routing, tunnel overhead.
- QoS class/DSCP trust, policers, and MTU.
- Packet reordering/loss during path switchover, forcing TCP/QUIC recovery.

If throughput drops **right after failover**, correlate path IDs and timestamps before blaming QoS class rules. An SD-WAN tunnel may also stripe across multiple paths so one NIC sees only part of the traffic.

## 17. Physical Limits and Wi‑Fi: Do Not Label Every Low Speed as QoS

### 17.1. Ethernet PHY/Link Negotiation

An expected 1 Gb/s Ethernet port negotiating 100 Mb/s can stem from:

- Bad cable pairs/connectors/PHY or faulty switch port.
- Forced incompatible speed/duplex or abnormal auto-negotiation.
- Substandard transceiver/cable or platform PHY/FEC errors.
- Interface physically plugged into a 100 Mb/s peer port.

Inspect **both ends of the link**: speed/duplex, link flaps, CRC/FCS, input/output errors, discards, utilization, and windowed counters. On modern full-duplex links, collision counters are often irrelevant; do not force half-duplex explanations onto modern ports.

**Indicator:** a true 100 Mb/s negotiated link imposes a local ceiling, while TCP throughput sits slightly lower due to overhead and other bottlenecks. Never force 1G manually unless hardware/cabling supports it.

### 17.2. Wi‑Fi Negotiated PHY Rate Is Not Application Goodput

Wi‑Fi shares **airtime**; client PHY speeds exclude MAC overhead, contention, retransmissions, frame aggregation, guard intervals, and neighboring devices. Real throughput tracks RSSI/SNR, MCS, channel width, interference, roaming, AP load, and power-save.

~~~text
Client UI: 866 Mb/s PHY link rate

That does NOT mean:
  866 Mb/s guaranteed TCP throughput
  or 866 Mb/s WAN bandwidth to Internet.

If RF airtime/retries degrade:
  goodput can drop dramatically;
  jitter/latency climbs with load.
~~~

Collect AP/client **RSSI/SNR, retries, rate adaptation, channel busy, airtime utilization, AP queue drops, WMM classes**. Compare wired vs. wireless **on the same uplink/path, same server, close in time**, clearly separating radio from gateway/ISP.

### 17.3. Half-Duplex Medium and Contention

Wi‑Fi cannot be treated as 1G full-duplex Ethernet. As clients contend for airtime, aggregate throughput drops, delay swings, and fairness varies by device. Stuttering voice could be queue priority or RF airtime; separate them with radio telemetry, DSCP/WMM mappings, and receiver RTP stats.

### 17.4. Cabling Faults and QoS Can Coexist

If NIC CRC/FCS errors climb alongside a 25 Mb/s policy shaper, **two issues exist**. Physical packet loss and policy caps can act together. Never pick a "single" cause just because one counter stands out; prioritize by contribution and time correlation.

## 18. VPNs/Overlays: Outer Speed Differs from Inner Speed

VPN/IPsec/WireGuard/GRE/VXLAN/Geneve add headers and encryption, lowering **inner goodput** below **outer line rate**. Never conclude a tunnel is throttled just because outer capacity is 100 Mb/s while the app gets 90 Mb/s.

### 18.1. Illustrative Tunnel Path

~~~text
Client app C: TCP/TLS payload
      |
      v
Inner tunnel interface (wg0 / IPsec policy / vxlan)
      | inner packet
      v
Tunnel encapsulation:
  outer IP + UDP/ESP/GRE + metadata + auth tag/padding
      |
      v
WAN physical interface:
  outer packet bytes exceed inner bytes
      |
      v
Remote tunnel endpoint → backend
~~~

Questions:

- Does the 50 Mb/s QoS shaper meter **outer bytes** or **inner IP bytes**?
- Is DSCP copied from inner to outer, zeroed to CS0, or remarked per VPN policy?
- Does the tunnel cross IPv4 or IPv6 WAN, adding NAT-T/ESP overhead or IP fragmentation?
- Is there a crypto CPU bottleneck, limited hardware offload, or pps cap?
- Does app traffic cross **one** tunnel or nested/chained overlays?
- Is a **PMTU black hole** forcing TCP retransmissions on large packets?

### 18.2. Outer Shapers Yield Lower Inner Goodput Than Configured Rate

For example, a shaper caps **outer IP bits/s** at 50 Mb/s while VPN/UDP/IP/TLS overheads consume 8% of outer throughput in an illustrative scenario. Inner app goodput sits below **46 Mb/s** before accounting for retransmissions/app limits. **Never treat 8% as a fixed VPN constant**: overhead varies with packet sizes, ciphers, IPv4/IPv6, padding, framing, and actual paths.

### 18.3. Classification Before or After Encapsulation?

At tunnel ingress, devices can classify using **inner 5-tuples or inner DSCP**. At ISP/underlay routers, only **outer peer IP/UDP/ESP and outer DSCP** are visible while inner HTTPS/gRPC is encrypted. If outer DSCP drops voice priority, voice rides best-effort across the WAN despite client EF markings.

**Evidence needed:** authorized header-only captures on inner/outer interfaces, QoS class match counters at both ends, DSCP trust/remark mappings, and flow/time correlation. Never collect VPN keys to read inner HTTP statuses when metadata/counters verify QoS.

### 18.4. Encryption Throughput Capped by CPU

A VPN appliance lacking sufficient CPU/crypto acceleration hits a throughput plateau when encrypting even while WAN links have spare headroom. Indicators: high crypto/softirq CPU, plateau varying by packet size/cipher, zero policer exceed counters, low link utilization. Inspect VPN endpoint telemetry before demanding higher ISP CIR.

## 19. Wireshark/Packet Capture: Available Evidence and Limits

Wireshark reveals protocols, 5-tuples, TCP seq/ACK/retransmissions, timestamps, IP DSCP/ECN, and packet sizes at **the exact capture point**. It does not directly expose **a switch's internal QoS class ID**, parent shaper rate, or ISP policer counters without matching metadata/logs.

### 19.1. Scoped Capture Filters

~~~bash
# Only on authorized host/interface and peers;
# cap packet count and snaplen to focus on header metadata.
sudo tcpdump -ni eth0 -tttt -s 160 -c 120 \
  'host 192.0.2.10 and host 198.51.100.20 and (tcp or udp)'
~~~

**Limits:** this filter misses ICMP Packet Too Big, outer NAT/VPN IPs, and traffic on interfaces other than `eth0`. When hunting MTU or pre/post-tunnel drops, add matching captures. Snaplen can truncate handshakes/inner headers, and busy collectors drop capture packets.

### 19.2. Reference Display Filters

~~~text
# TCP / QUIC candidates, choose per file & protocol
tcp.port == 443
udp.port == 443
tcp.stream == 3
quic

# TCP transport behavior
tcp.flags.syn == 1 && tcp.flags.ack == 0
tcp.flags.reset == 1
tcp.analysis.retransmission
tcp.analysis.duplicate_ack
tcp.analysis.zero_window
tcp.len > 0

# IPv4 DSCP/ECN, where supported by Wireshark build
ip.dsfield.dscp == 46
ip.dsfield.ecn == 3

# ICMPv4 Fragmentation Needed and ICMPv6 Packet Too Big
icmp.type == 3 && icmp.code == 4
icmpv6.type == 2
~~~

These are **Wireshark display filters**, **not** `tcpdump` capture filters. Lines starting with `#` are reader comments, not syntax to paste as one block; paste **one individual expression** without comments. Field names and dissector behavior vary by version.

### 19.3. TCP Retransmission Analysis Requires Both Directions

Filtering one TCP stream:

~~~text
tcp.stream == 3
tcp.stream == 3 && tcp.analysis.retransmission
~~~

`tcp.stream` is a per-file index assigned by Wireshark, not a global ID. One-way captures, missing ACKs/replies, or SPAN drops mislead Expert analysis on retransmissions/reordering. A TCP retransmission does not prove a QoS policer—loss could stem from host, Wi‑Fi, WAN, or capture drops.

### 19.4. Packet Captures Do Not Directly Measure Mid-Path Queue Delay

Synchronized timestamps at two capture points can estimate transit time across a segment, subject to clock sync, NAT matching, timestamp accuracy, and offload awareness. A single client-side capture **cannot identify** which WAN router queue delayed a packet. To prove shaping/queueing, pair **qdisc/queue counters**, receiver timings, and loaded RTT.

### 19.5. Viewing TCP Windows and Bufferbloat via Captures

A TCP flow dropping its receive window to zero signals app/receiver backpressure; a flow with climbing RTT, retransmissions, and heavy packet rates fits congestion. **Never use TCP zero receive window as proof of QoS policing.** Inspect server CPU/socket receive queues and app context.

### 19.6. Do Not Infer Line Rate from Frame Length Alone

GSO/TSO/GRO/LRO let host captures see buffers >1,500 bytes even when the NIC emits standard MTU frames. Never cite `frame.len > 1500` as proof of jumbo WAN frames or tunnel bugs; check `ethtool -k`, capture hooks, and hardware counters.

## 20. TCP Throughput: RTT, Windows, Congestion Control, and BDP

**Bandwidth–Delay Product (BDP)** is the data needed "in flight" to saturate a given capacity at a given RTT in a simple model.

~~~text
BDP (bits)  = bandwidth (bit/s) × RTT (s)
BDP (bytes) = bandwidth (bit/s) × RTT (s) / 8
~~~

### 20.1. Example: 100 Mb/s over 80 ms RTT

~~~text
Bandwidth = 100,000,000 bit/s
RTT       = 0.080 s

BDP       = 100,000,000 × 0.080 / 8
          = 1,000,000 bytes ≈ 1 MB ≈ 0.954 MiB
~~~

One TCP stream aiming for ~100 Mb/s at 80 ms RTT needs **enough bytes in flight**, constrained by congestion window, receive window, send buffers, pacing, and loss. With a 256 KiB effective window at 80 ms RTT, rough window-based upper bound:

~~~text
Throughput ≈ Window_bytes × 8 / RTT
           = 262,144 × 8 / 0.080
           ≈ 26.2 Mb/s
~~~

**Approximate model only**, not a universal predictor of any TCP implementation. Congestion control, ACK timing, segmentation, app stalls, and autotuning vary results. Takeaway: **a single TCP stream stuck around ~25 Mb/s on a 100 Mb/s link** can come from window/RTT without any 25 Mb/s policer existing.

### 20.2. Bottleneck Differentiation Table

| Evidence Pattern | Indication | Cross-Check Needed |
| --- | --- | --- |
| High RTT, small `rwnd`/`cwnd`, 1 stream slow, multi-stream faster | Per-connection transport window/CC | `ss -ti`, `TCP_INFO`, receive buffers, app read/write rate |
| Multi-stream aggregate hits same flat cap, shaper counters match | Aggregate rate limit | Parent shaper, policy class, receiver bytes/s, background load |
| TCP retransmits rise alongside policer exceed/drop counters | Policing or link congestion involved | Time sync, counter scope, multi-side captures |
| Low throughput, TCP `rcv window=0`, high receiver CPU/DB | Server/app backpressure | Socket queues, worker/DB metrics |
| Clean TCP goodput, slow HTTP downloads | L7/proxy/content source/cache | HTTP TTFB/TTLB, backend latency, TLS handshake |
| UDP/QUIC loss on large datagrams, MSS-clamped TCP passes | PMTU/UDP path, protocol QoS differences | Outer MTU, ICMP PTB, QUIC DPLPMTUD, UDP socket drops |

### 20.3. Congestion Control and Pacing

TCP congestion algorithms like CUBIC and BBR differ in window growth, pacing, and bandwidth estimation. Throughput shifting when changing congestion control **does not automatically** prove QoS policer misconfiguration, though testing alters bytes in flight, loss patterns, and queue occupancy. Never change congestion algorithms or buffer sysctls on production without change control.

### 20.4. Short TCP Flows vs. Throughput

A 50 KB transfer can finish before TCP ever reaches steady-state speed; judging it by "peak Mb/s" is meaningless. For web apps, track **DNS time, TCP connect, TLS time, TTFB, total response time, and SLOs** rather than average speed of tiny requests. For large files or backups, sustained throughput matters more.

## 21. QUIC, HTTP/2, gRPC, and Application-Layer Limits

### 21.1. HTTP/2/gRPC Multiplexing and Flow Control

HTTP/2 multiplexes streams on one TCP connection, each with stream and connection flow-control windows. A slow gRPC stream need not be the WAN:

- HTTP/2 stream window exhausted because the app has not consumed/replenished credits.
- Slow server workers, serialization, DBs, or queue consumers.
- Saturated proxy/gateway buffers, in-flight caps, or connection pools.
- Small TCP receive window and undrained kernel socket queues.
- Per-tenant or per-API TLS/app rate limits invisible to `tc`.

A TCP connection averaging 25 Mb/s across many RPCs is an aggregate; **never** claim "each RPC is rate-limited to 25 Mb/s". With encrypted HTTPS, Wireshark cannot read gRPC methods/statuses; rely on authorized endpoint telemetry.

### 21.2. QUIC/HTTP/3

QUIC runs on UDP with built-in congestion control/loss recovery, stream flow control, and PMTU probing. A healthy **TCP 443 path** never guarantees UDP 443 shares the same route or QoS class. UDP policers, NetworkPolicies, or ISP rules can differ from TCP, and QUIC may hit a different proxy/CDN path.

Inspect `qlog`/QUIC endpoint metrics where authorized: bytes sent/received, ACKs/loss, smoothed RTT, congestion window, pacing, flow control, PMTU probes, path migration, and connection close codes. Encrypted QUIC PCAPs hide HTTP/3 statuses/bodies without authorized decryption.

### 21.3. Application-Layer Rate Limiting

Apps/API gateways use token buckets returning **HTTP 429 Too Many Requests**, capping concurrent streams, throttling responses, or enforcing per-account quotas. This is **L7 rate limiting**, distinct from bit/s network shapers/policers:

~~~text
Network policer:
  may drop/remark IP packets on the path.
  App may observe TCP retransmissions or UDP loss.

API rate limiter:
  may return HTTP 429/Retry-After or queue requests.
  TCP/TLS can remain completely healthy.
~~~

Never change TCP MSS or WAN bandwidth to fix HTTP 429 when access logs show request quotas. Conversely, HTTP 504 can come from slow backends or network queue delays; separate them using upstream timings and packet/queue evidence.

### 21.4. File Transfers Depend on Disk/CPU/Cache

If file copying hits disk I/O or storage network limits, low app goodput does not reflect WAN bandwidth. Compare synthetic `iperf3` against app transfers alongside CPU/disk/network metrics on both ends—noting synthetic tests may use a **different port/QoS path**. Never run disk-filling or production-saturating perf tests.

### 21.5. When DNS/TLS Causes Slowness Instead of Bandwidth

A page "loading for 5 seconds" might spend 3 s in DNS resolution and 1.5 s in TLS handshakes for a tiny payload. Never blame bandwidth limits when the transfer phase is instant. Break down **timing phases** via browser/curl/app traces:

~~~text
DNS lookup → TCP connect → TLS handshake
       → HTTP request queued → TTFB → body transfer
~~~

A 1 KB body download is a poor test of WAN capacity. A server responding slowly and then streaming 1 MB rapidly points to **backend latency**, not QoS starvation.

## 22. Evidence-Driven Diagnostic Workflow

~~~text
Users report slow / choppy voice / low throughput
                           |
                           v
      Identify app, site, user cohort,
      direction, protocol, data size, time window
                           |
                           v
      Separate DNS/TCP/TLS/TTFB from transfer rate
                           |
                           v
      Map path and rate/QoS enforcement points
      (Wi-Fi, switch, CE, VPN, ISP, cloud, app)
                           |
                           v
      Read links/counters/policies before generating load
                           |
                           v
      Clear hard cap/rate in exact direction?
        | Yes → compare policy rate and counter deltas
        | No  → inspect TCP/window/queues/Wi-Fi/CPU
                           |
                           v
      Run safe controlled tests:
      single vs. multi-stream, up vs. down,
      wired vs. wireless, off-peak vs. peak
                           |
                           v
      Do latency/loss climb under load?
        | Yes → queueing/policing/PHY/receiver drops
        | No  → app/server/transport/valid cap
                           |
                           v
      Correlate 5-tuple/DSCP/queue counters/trace IDs
                           |
                           v
      State evidenced cause + data limits
      + minimal approved change + rollback
~~~

### Ten Field Execution Steps

1. **Specify business impact:** App/URL/protocol, site, user cohort, up/down direction, observed errors/rates, SLO, and time window. Record exact Mb/s, MB/s, sizes, and durations.
2. **Separate phases:** DNS/TCP/TLS/HTTP TTFB vs. body transfer, disk reads/writes, gRPC stream progress. Slow "loading" does not automatically mean low network bit rate.
3. **Map the true path:** Client Wi‑Fi/wired → site edge → VPN/SD-WAN → ISP → cloud LB/proxy → backend. Log NAT, inner/outer tunnels, DSCP, and enforcement points.
4. **Inspect effective configs:** NIC link speed/duplex, contracted CIR/PIR, parent/child QoS shapers/policers, queue/class mappings, IPv4/IPv6/UDP/TCP paths, cloud quotas.
5. **Collect counter deltas:** Byte/packet rates, PHY errors, per-class queued/sent/dropped/marked/exceeded, NIC RX/TX drops, CPU/socket drops. Match exact window and direction.
6. **Measure latency/loss minimally:** Idle baseline and under existing load, plus RTP/QUIC app metrics where available. Avoid ping floods or max speedtests on sensitive links.
7. **Design controlled comparisons:** Single TCP stream vs. approved multi-stream, forward vs. reverse, wired vs. Wi‑Fi, or off-peak vs. peak. Change one variable and log side effects.
8. **Correlate transport/app:** TCP `ss -ti`/retrans/window/RTT, UDP datagram loss vs. receiver drops, QUIC `qlog`, HTTP timings/429/502/504, server CPU/disk, proxy logs.
9. **Confirm the bottleneck:** Tie rate plateaus to a **specific** policy/interface/class/queue with matching counter jumps, or pivot if evidence points to TCP/app/PHY.
10. **Hand over and verify:** Propose minimal rule/policy/queue/PHY fix with owner, approval, and rollback; re-measure same source/dest/load/SLO. Never change multiple variables at once.

### 22.1. Evidence Table Structure

| Check | Data | Positive Evidence | Still Unproven |
| --- | --- | --- | --- |
| Local NIC | Speed/duplex/errors | Link negotiated only 100M | Whether WAN has other caps |
| QoS class | Rate/counter deltas | Parent shaper 25M sent and `overlimits` climb | Global ISP rate limit |
| Receiver throughput | `iperf3` / app | Sustained 24M under test conditions | Other ports/flows also hit 24M |
| Loaded RTT | Ping/transport RTT | p95 jumps 15→170 ms on upload | Which queue holds the delay |
| Queue drops | Device `tc`/policy counters | Bulk class drops rise with load | Drops cause 100% of user errors |
| App logs | HTTP trace/status | HTTP 429 from tenant quota | Network never congested |
| Cross-node/overlay | Inner/outer counters | Outer VPN CPU 100% | ISP policer active |

Hypothetical numbers illustrate evidence structure. Reports must bind **timestamps, units, directions, traffic classes, and capture/tool versions** to each conclusion.

## 23. Twelve Practical Scenarios with Solutions

### Scenario A — 25 Mb/s Parent Shaper Mistaken for Broken 200 Mb/s ISP

**Hypothetical context:** Site WAN is contracted at 200/200 Mb/s. Three users upload concurrently and client totals stay around 24–25 Mb/s. Multi-stream downloads exceed 150 Mb/s.

**Evidence:** CE router egress policy on the uplink shows `parent shaper 25M`. Over 60 fault seconds, sent byte delta matches ~25 Mb/s while shaper `overlimit`/backlog climb; ISP ingress matches that rate and PHY counters are clean.

**Assessment:** **Aggregate upload cap at the CE is strongly supported**, rather than jumping to an ISP cap. Check policy owner/intent; if 25M is unintended, file a change request matching uplink design while preserving voice priority/headroom and rollback.

### Scenario B — Per-Class Policer Drops UDP Video

**Context:** UDP video calls start smooth, then suffer loss/jitter whenever peers on the subnet burst; TCP file transfers barely notice.

**Evidence:** Classifier mis-tags video into a class policed at 5 Mb/s. `exceed/drop` counters spike in lockstep with user glitches while total WAN utilization sits at 40%.

**Assessment:** **Per-class policing** explains video drops on an uncongested link. Confirm video mapping/entitlement and update classifier/policer per policy. Do not disable QoS site-wide.

### Scenario C — One TCP Stream 25 Mb/s, Four Streams 95 Mb/s Due to RTT/Window

**Context:** 100 Mb/s WAN path, 80 ms RTT; lab `iperf3 -P 1` gets 25 Mb/s while `-P 4` totals ~95 Mb/s.

**Evidence:** Single-flow receive window/effective inflight sits ~256 KiB (~26 Mb/s window ceiling); zero policer exceed or 25M parent shaper exists; link counters hit ~95 under four streams.

**Assessment:** Zero evidence of an aggregate 25 Mb/s cap. Prioritize **window/RTT or per-flow transport behavior**: inspect `TCP_INFO`, autotuning, and server app/drain rate. Do not ask the ISP for more CIR because one stream lags.

### Scenario D — Bufferbloat: Steady Speed Yet Voice Chops

**Context:** Backups saturate upload at ~25 Mb/s while voice/remote desktop RTT p99 climbs from ~20 to >200 ms.

**Evidence:** Egress queue backlog/sojourn climbs during backups because voice shares the bulk queue or lacks scheduler protection. Backup throughput stays near 25 Mb/s with low packet loss.

**Assessment:** **Queue delay under load** is the primary suspect. Measure app RTP jitter and queue metrics; evaluate AQM/flow fairness/QoS classification via approved changes. Never raise WAN rates blindly or dismiss congestion over "low loss".

### Scenario E — Wi‑Fi Shows 866 Mb/s PHY Yet Downloads Only 40 Mb/s

**Context:** Staff member on Wi‑Fi sees 866 Mb/s negotiated PHY; file transfers reach ~40 Mb/s with oscillating RTT. Over wired Ethernet, the same laptop gets ~170 Mb/s to the same lab server.

**Evidence:** AP telemetry logs high channel busy, retries, roaming, and weak client RSSI/SNR; wired tests on the same site/WAN run far faster. WAN QoS counters show no 40M cap.

**Assessment:** **RF/airtime/roaming** outweighs WAN shapers. Inspect placement/channels/interference/client power-save per WLAN process; never force DSCP EF onto all traffic.

### Scenario F — Interface Negotiates Only 100 Mb/s Instead of 1 Gb/s

**Context:** Backup server switch access port negotiates 100 Mb/s, capping transfers at ~90–95 Mb/s despite a 500 Mb/s WAN.

**Evidence:** Both NIC and switch port show 100M, with link flaps/FCS errors following a cable swap; app/server CPU has headroom.

**Assessment:** Clear **local link bottleneck** with PHY/cabling signs. Replace/repair cable/port during maintenance and re-verify link negotiation and FCS deltas; do not raise `iperf` streams or upgrade ISP tiers.

### Scenario G — 15 Mb/s UDP Test Drops in Receiver Buffer, Not WAN

**Context:** Lab `iperf3` UDP sends 15 Mb/s across a high-capacity path; receiver reports 8% datagram loss while router counters stay clean.

**Evidence:** Kernel `UdpRcvbufErrors` and socket drops climb on the receiver, process CPU is pinned, and input socket queues go undrained; receiver NIC captures show nearly all datagrams arrived.

**Assessment:** **Receiver processing/buffers** have strong evidence. Tune consumer/CPU/packet rate and socket sizing with the owner; never blame ISP policing when network hops show zero drops.

### Scenario H — Cloud VM Hits PPS Ceiling Before Exhausting Mb/s

**Context:** Workload emits tiny UDP datagrams, hitting loss at only 40 Mb/s; a large-packet TCP workload reaches hundreds of Mb/s.

**Evidence:** Cloud instance/vNIC telemetry reports packet-rate quota/throttling, high softirq CPU, or vNIC drops at the pps threshold while total bit/s stays under bandwidth quota.

**Assessment:** **PPS/instance/CPU ceiling**, not a WAN bit-rate cap. Inspect platform limits, dataplane, and app batching instead of just raising Mbps shapers.

### Scenario I — VPN Outer DSCP Loses Voice Call Priority

**Context:** Inner RTP voice packets carry DSCP EF, yet on the ISP underlay they land in best effort and voice jitter spikes during VPN backups.

**Evidence:** Header-only captures at tunnel ingress show inner DSCP EF while outer encrypted packets carry DSCP CS0. WAN edge class counters confirm VPN bulk and voice share one queue with rising drops/latency under load.

**Assessment:** **Trust/remark/tunnel marking** is the primary path, not the app forgetting DSCP. Design outer DSCP preservation with the network/ISP teams in an approved change; never decrypt user media to verify QoS.

### Scenario J — HTTP 429 Makes API Slow Despite Healthy WAN

**Context:** Client fires thousands of requests/second and reports "slow speeds" despite modest TCP throughput. Authorized `iperf3` to a lab server across the same edge is fast.

**Evidence:** Gateway logs show `429 Too Many Requests` with `Retry-After` for the tenant; network queue drops and TCP retransmissions stay flat; backend has spare capacity.

**Assessment:** **L7 API quota/rate limiting**, not a bit/s network shaper. Address client quotas/retry-backoff instead of opening firewalls, changing DSCP, or upgrading WAN circuits.

### Scenario K — ISP Aggregate Cap or Cloud Egress Cap?

**Context:** A cloud VM transfers to a site at max 50 Mb/s; peer sites pulling from that VM also share a 50 Mb/s total cap, yet the first site downloads from an independent source at 200 Mb/s.

**Evidence:** Cloud instance egress quota/burst credits are exhausted with matching throttling telemetry; site CE/ISP show no 50M shaper and peer sources run fast.

**Assessment:** Suspect **cloud instance/vNIC outbound constraint**, not the site's ISP. Check official cloud quotas/telemetry and evaluate instance tier/architecture upgrades with approval.

### Scenario L — SD-WAN Failover Cuts Upload and Switches QoS Class

**Context:** After failing over to LTE, remote user uploads drop from 80 to 12 Mb/s; video conferencing loss climbs while downloads stay decent.

**Evidence:** Path telemetry shows active transport moved from fiber to LTE with low provisioned uplink; the failover tunnel policy remarks DSCP and assigns a different queue class. Timestamps match the failover event.

**Assessment:** **Failover path** capacity and QoS differ from primary. Verify whether this is expected behavior or misconfiguration against failover SLAs. Do not tune the primary tunnel or raise TCP timeouts before evaluating the active path.

## 24. Report Template and Certainty Levels

~~~text
Incident/workload, user/site cohorts, and blast radius: ...
Date/time/timezone, QoS/ISP/tunnel change history: ...
Client/server/app, hostname, DNS/route, and actual protocol: ...
Source/dest, 5-tuple, TCP/UDP/QUIC, and traffic class: ...
Upload or download (client view), per-device direction: ...
Wired/Wi-Fi/VPN/SD-WAN/cloud network, active path ID: ...
Interface link speed/duplex and contracted CIR/PIR: ...
Parent/child shaper, policer, burst, QoS scheduler, DSCP map: ...
Effective policy revision and enforcement point: ...
Off-peak: bytes/s, packets/s, RTT/p95/p99, jitter/loss: ...
Peak/loaded: same metrics, background utilization: ...
T0/T1 counters: bytes, queue overlimits, drops, marks: ...
Counter source, counter reset/rollover, sampling interval: ...
TCP test: iperf version, -P, -t, -R, receiver throughput: ...
UDP test: -b target, receiver bitrate/loss/jitter, socket drops: ...
Linux: tc/ss/ethtool/IP counters or Windows equivalents: ...
Wi-Fi PHY/RSSI/SNR/retries/airtime or Ethernet CRC/FCS: ...
VPN outer/inner bits, tunnel CPU/MTU, DSCP mapping: ...
Cloud instance pps/bandwidth/burst limits if applicable: ...
Packet captures: interface, DSCP/ECN, TCP sequence/timing: ...
Application logs: DNS/TCP/TLS/TTFB/HTTP status/gRPC status: ...
Controlled comparisons and single changed variable: ...
Hypothesis 1, supporting/refuting evidence: ...
Hypothesis 2, supporting/refuting evidence: ...
Proven root cause or areas lacking evidence: ...
Minimal recommendation, approver, rollback: ...
Post-change verification metrics against same SLO: ...
~~~

### 24.1. State Certainty Levels Explicitly

| Certainty Level | Example Statement | Missing Evidence If Incomplete |
| --- | --- | --- |
| **Observation** | "Receiver logged ~24 Mb/s in 10 s C→S upload test." | Does not yet identify cause |
| **Hypothesis** | "An ~25 Mb/s shaper may sit on WAN egress." | Policy config/counter deltas at exact interface |
| **Strong evidence** | "25M shaper active; sent counter ~25M and `overlimits` climb concurrently." | Control across alternate traffic class/path |
| **Post-fix verified** | "After approved change, identical test hits 80M; queue delay drops within SLO." | Sustained monitoring and impact on peer traffic |

Never write "ISP throttling confirmed" from a 25 Mb/s speedtest alone. Never write "QoS healthy" from 30% average utilization while per-class drops or microbursts occur.

### 24.2. Safety Rules When Testing

- Run `iperf3`/UDP/packet captures only against **organizationally owned or authorized peers**, in approved windows/load budgets.
- Never saturate production WANs, expose listeners publicly, or run floods, high-rate generators, or port scans.
- Never edit `tc`, DSCP, firewalls, routing, NIC speed/duplex, MTU, congestion control, or cloud quotas during **read-only diagnosis**.
- When changing shapers/policers, assess per-class impact and voice/video QoS, prevent starvation, prepare rollback, and verify afterward.
- Stats/captures may expose topology, private IPs, user IDs, DNS, HTTP headers, or payloads; minimize retention, redact secrets, and restrict access.
- To avoid test-induced incidents, **log generated load** and abort immediately if user impact or agreed thresholds trigger.

## 25. Self-Check Questions

**Question 1.** NIC shows `1 Gb/s`, yet the app transfers only 20 Mb/s. Can you conclude the ISP caps at 20 Mb/s?

**Answer:** No. 1 Gb/s is usually local link speed, while the path includes WAN/VPN/QoS, TCP/RTT, and app/CPU/disk bottlenecks. Measure each hop and traffic class.

**Question 2.** 100 Mb/s equals how many MB/s before overhead?

**Answer:** `100 ÷ 8 = 12.5 MB/s`. Application goodput is usually lower due to overhead and path conditions.

**Question 3.** One TCP flow reaches 25 Mb/s; four flows total 95 Mb/s. Does this definitively rule out all rate caps?

**Answer:** No. It rules out a **hard 25 Mb/s aggregate cap over that exact flow set**, yet per-flow policies/RTT/windows, QoS classes, or caps at another rate may still exist.

**Question 4.** How do shapers and policers differ mechanically?

**Answer:** Shapers normally **queue/delay** packets to pace output; policers normally **drop/remark** excess traffic beyond rate/burst profiles. Both impact throughput/loss depending on implementation.

**Question 5.** When `tc -s` shows rising `overlimits`, are those dropped packets?

**Answer:** No. On many shaping qdiscs, `overlimits` counts packets delayed by rate/token limits; inspect `dropped` separately per qdisc semantics.

**Question 6.** In an ideal token bucket, why can a 100 ms test exceed average CIR?

**Answer:** Accumulated tokens allow bursting per `r×Δt+B`; real results also depend on packetization/bucket/implementation.

**Question 7.** Does 30% average interface utilization rule out congestion?

**Answer:** No. Microbursts, per-class shapers/policers, queue drops, pps caps, or bottlenecks at other hops can still occur.

**Question 8.** What decimal value is DSCP EF? Does it guarantee voice always gets priority?

**Answer:** EF is **46**. DSCP applies only per each domain's QoS trust/remark/scheduler policy; it never guarantees end-to-end priority.

**Question 9.** Does observing an ECN CE bit mean that packet was dropped?

**Answer:** No. CE marks congestion when supported, unlike drops. Transport endpoints still must react per protocol.

**Question 10.** Voice stutters during backups while aggregate throughput stays ~25 Mb/s and RTT climbs. What do you suspect?

**Answer:** Queue delay/bufferbloat, QoS classification/scheduling, airtime, or per-class bottlenecks. Inspect queue counters, RTP jitter/loss, and loaded RTT baselines.

**Question 11.** Why measure upload and download separately?

**Answer:** Provisioned rates, egress interfaces/QoS, routes, NAT, tunnels, and host receive/send limits differ. "200M download" says nothing about 200M upload.

**Question 12.** What is `iperf3 -R` used for?

**Answer:** Reverses the **data sender** (server sends to client) during the test; still verify exact endpoint/path and authorized load.

**Question 13.** What does `iperf3 -P 4` beating `-P 1` prove?

**Answer:** Under test conditions, multiple streams aggregated higher than one stream. It points toward per-flow/window/CC behavior without identifying ISP vs. server as root cause.

**Question 14.** Does UDP sender `-b 10M` mean the receiver definitely receives 10 Mb/s?

**Answer:** No. The sender targets 10M; inspect receiver bitrate/loss, network, and socket/kernel drops.

**Question 15.** `UdpRcvbufErrors` climbs alongside UDP receiver loss. Does that prove an ISP policer?

**Answer:** No; it points to receiver endpoint socket-buffer pressure. Add NIC and intermediate hop counters/captures.

**Question 16.** RTT climbs 15→200 ms during uploads with minimal loss. What does this manifest?

**Answer:** Likely queue backlog/bufferbloat. Correlate loaded latency, queue occupancy/sojourn delay, shapers, and peer app metrics.

**Question 17.** What is the BDP of a 100 Mb/s path at 80 ms RTT?

**Answer:** `100e6×0.08/8 = 1,000,000 bytes` ≈ 1 MB (decimal), ~0.954 MiB.

**Question 18.** Effective 256 KiB TCP window and 80 ms RTT yield roughly what upper bound?

**Answer:** `262,144×8/0.08 ≈ 26.2 Mb/s`, before other transport/app limits.

**Question 19.** How do HTTP 429 and network policer drops differ?

**Answer:** 429 is an L7 HTTP/API quota response; network policers drop/remark IP packets. TCP/TLS remain healthy when an API returns 429.

**Question 20.** Why can a VPN tunnel deliver lower inner goodput than an outer shaper rate?

**Answer:** Outer headers/crypto metadata/padding and retransmissions consume wire bytes; shapers meter at a defined layer/direction, not inner app payloads.

**Question 21.** Inner DSCP is EF yet outer encrypted VPN carries CS0. What impact can this have?

**Answer:** WAN routers inspecting outer DSCP may treat voice as best-effort; review tunnel trust/marking and QoS class mappings without decrypting user media.

**Question 22.** A cloud virtual NIC shows 10 Gb/s. Is the VM guaranteed 10 Gb/s egress?

**Answer:** No. Instance/ENI quotas, pps caps, burst credits, CPU/virtual appliances, and paths still constrain it.

**Question 23.** Does 866 Mb/s Wi‑Fi PHY guarantee 866 Mb/s TCP app goodput?

**Answer:** No. Wi‑Fi airtime contention, retries, MAC overhead, signal/interference, and WAN/app limits restrict goodput.

**Question 24.** Does `tcp.analysis.retransmission` in Wireshark prove a network QoS drop?

**Answer:** No. It is a capture heuristic; loss/reordering, capture drops, offloads, or endpoint/network events can all trigger it.

**Question 25.** Parent shaper is 25M, child bulk class says "bandwidth 100M". Can bulk continuously exceed 25M through that parent?

**Answer:** Normally no for sustained rates in that shared direction/parent; child traffic cannot exceed the hard parent cap aside from brief bursts or differing unit/policy specifics.

**Question 26.** Link is at only 40% total utilization yet the video class policer drops packets. Contradiction?

**Answer:** No. Per-class policers drop traffic exceeding the class limit regardless of spare aggregate link capacity.

**Question 27.** Host capture shows `frame.len > MTU`. Did oversized frames hit the wire?

**Answer:** Not necessarily. TSO/GSO/GRO/LRO, capture hooks, and tunnel encapsulation alter observed host sizes vs. wire frames.

**Question 28.** When can you conclude "QoS policy is the proven root cause"?

**Answer:** When matching the exact flow/class/direction/enforcement point, policy rate/scheduler/drop behavior aligns with concurrent counter deltas, major competing hypotheses are ruled out/separated, and authorized verification/changes confirm it.

## 26. Integrated Practical Exercises

In a **lab or approved measurement environment**, set up client C, test server S, and gateway G with readable interface/QoS counters. Never hit production with max-rate `iperf3`; use agreed load levels, durations, and protocols.

### Exercise A — Separating Aggregate Caps from Per-Flow Caps

Run **single TCP stream** and **multiple TCP streams at approved load**, recording per-interval **receiver** throughput, RTT, host CPU, TCP `ss -ti`, and gateway interface byte counters. Present at least two hypotheses if `-P 1` is below `-P 4` total; use BDP/receive window math to test one hypothesis.

### Exercise B — Reading Shapers, Policers, and Queues

Given a simulated policy or cleaned `tc -s` output, identify parent rate, child classes, `Sent`, `overlimits`, `drops`, and `backlog`. Compute delta bytes/s between two timestamps, marking where **shaping delay** appears vs. **packet drops**. Never label `overlimits` as lost packets.

### Exercise C — Latency Under Load

Compare low-load baseline RTT samples against the same endpoint during **authorized existing background load**. Report median/p95 with sufficient samples, queue counters, and load levels, then explain why throughput stays steady while voice glitches. Never flood traffic to force queues full.

### Exercise D — DSCP and Tunnels

On header-only traces or simulated packet timelines, compare **inner DSCP** of voice apps against **outer DSCP** of encrypted VPN tunnels and WAN class counters. Pinpoint where **trust/remarking** breaks QoS and propose verification without decrypting payloads.

### Exercise E — Not the Network: Comparing HTTP and `iperf3`

An HTTP app suffers response delays while TCP probes to an authorized lab server run cleanly. Combine DNS/TCP/TLS/TTFB/body transfer, HTTP 429/502/504, and backend CPU/DB logs to separate L7 bottlenecks from bit-rate caps. Note synthetic tests may ride different QoS classes and prove nothing about the entire path.

### Exercise F — Falsifiable Root Cause Report

Build a matrix covering at least three hypotheses: **aggregate shaper/policer**, **TCP window/RTT**, and **receiver/app bottleneck**. For each:

1. Write **expected observations** at receiver, gateway queues, and TCP/host metrics.
2. Pick a **low-impact test** capable of falsifying it.
3. Record source/target IPs, protocol, direction, stream count, traffic class, time window, and Mb/s/MB/s units.
4. State missing evidence if policy/counter access is unavailable.
5. Propose a **single-variable** change with owner/approval/rollback and SLO verification.

**Completion criteria:** Learners distinguish **link speed vs. goodput**, **shaping vs. policing**, **congestion/queueing vs. rate caps**, **DSCP marking vs. QoS forwarding behavior**, **TCP window/RTT vs. aggregate bandwidth**, and **network bottlenecks vs. app rate limits**. Conclusions must bind to **exact hop, direction, class, timing, and data sources**, never a single speed graph or speedtest score.
