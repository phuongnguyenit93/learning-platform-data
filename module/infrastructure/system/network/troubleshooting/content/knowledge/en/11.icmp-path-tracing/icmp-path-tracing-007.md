# Interpreting Traceroute or MTR Output When the Path Changes

## Lesson Objectives

In the **ICMP and Path** chapter of the **NETWORK_TROUBLESHOOTING** module, this lesson explains how to read `traceroute`, `tracert`, and `mtr` output when the same destination displays different hops across runs or probe methods. The goal is to **distinguish real routing changes, load-balancing path shifts, ICMP reply limits, and upper-layer issues**, then combine packets, route tables, and logs to isolate causes with evidence.

After this lesson, you will be able to:

- Explain the traceroute mechanism based on **TTL (IPv4)** or **Hop Limit (IPv6)** and ICMP Time Exceeded.
- Correctly read hop, RTT, `*`, Loss%, Snt, Last, Avg, Best, Wrst, and StDev fields in common outputs.
- Understand why **a silent hop does not prove a broken hop**, high RTT at one hop does not prove higher transit delay, and a changing traceroute path is insufficient to prove a router fault.
- Distinguish **flow-based ECMP**, per-packet load balancing, asymmetric routing, target IP shifts from DNS/CDN, and failover/convergence path changes.
- Compare measurements using the same source, target IP, protocol, port, time window, and VPN/route context; evaluate across multiple hops instead of blaming a single line.
- Use `traceroute`, `mtr`, `ping`, `ip route get`, `tcpdump`, `curl`, `tracert`, and logs to produce reproducible incident reports.

**Core principle:** `traceroute` and `mtr` tell you **which routers answered the specific probe sent at measurement time**. They are not an absolute map of all application packets traversing the network, nor do they directly measure HTTP/TLS service health.

## 1. Why Trace Paths?

An HTTPS application works from office A but times out from office B. Hosts at both locations may resolve the same IP address and have valid default gateways. Along the path to the server, IP packets also cross L3 switches, routers, firewalls, NAT, VPNs, multiple carriers, and load balancers.

```text
Client A --- GW-A --- R1 --- R3 ----+
                                    +--- Server 203.0.113.80
Client B --- GW-B --- R2 --- R4 ----+

Paths A and B traverse different hops; errors at B may involve:
  - forward path B -> server
  - return path server -> B
  - B's firewall/NAT/VPN policy
  - target DNS/IP or application, TCP, TLS, HTTP
```

Traceroute **asks a sequence of per-hop questions**: from the test source, which routers reply to a probe with TTL/Hop Limit 1, 2, 3…, and what reply RTT is observed? When before/after measurements differ, a routing change may need checking. Yet how probes are crafted also shapes the observed path, so you must know what the tool actually sends.

### 1.1. Distinguishing Three Types of Paths

| Path Type | Meaning | Why Distinguish Them? |
|---|---|---|
| **Probe path** | The path UDP/ICMP/TCP probes from traceroute/mtr actually take per policy and ECMP | May differ from the app's TCP 443 / UDP 443 path |
| **Application traffic path** | Connection with real source/dest IP, port, protocol, DSCP, NAT/proxy, and state | Diagnosing service errors requires testing the application connection layer |
| **ICMP reply path** | Return path taken by ICMP Time Exceeded / Echo Reply back to the measuring source | RTT and hop visibility depend on the return path as well |

A hop answering ICMP over a circuitous return path may show high RTT even while traffic transiting **through** that router is forwarded fast. A router may prioritize transit forwarding while throttling traceroute-triggered ICMP generation.

## 2. How Does Traceroute Work?

### 2.1. TTL and Hop Limit Create a Per-Hop "Window"

In IPv4, routers decrement **Time To Live (TTL)** when forwarding. In IPv6, the equivalent mechanism is **Hop Limit**. When this field reaches zero and cannot be decremented further to forward, the router drops the packet and typically sends **ICMP Time Exceeded** back to the source, policy permitting.

Traceroute sends probes with incrementing TTL/Hop Limit values:

```text
Source C         Gateway G1       Router R2       Router R3       Target D
  | TTL=1  -------->|   X          |               |               |
  |<-------- ICMP Time Exceeded   |               |               |
  |                               |               |               |
  | TTL=2  -------------> G1 ---->|   X           |               |
  |<------------------- ICMP Time Exceeded         |               |
  |                                               |               |
  | TTL=3  -------------> G1 ---> R2 ------------>| X             |
  |<-------------------------------- ICMP Time Exceeded           |
  |                                                               |
  | TTL=4  -------------> G1 ---> R2 ---> R3 --------------------> D
  |<------------- reply depends on probe method and target policy |
```

Each hop line on screen usually comprises multiple probes, not necessarily a single packet. On some implementations, default traceroute sends **UDP to high destination ports**; at the target, ICMP Port Unreachable can signal arrival. On Windows, `tracert` normally uses **ICMP Echo Requests** and awaits Echo Replies. Linux can switch to ICMP Echo or TCP SYN via flags.

**Consequence:** a network blocking high-port UDP may turn default traceroute into `*` while TCP 443 still connects smoothly. A TCP 443 probe can show a different path than UDP traceroute due to ACLs/firewalls/ECMP.

### 2.2. Three Packets at One Hop Can Differ

Example output (hypothetical):

```text
traceroute to 203.0.113.80, 30 hops max
 1  192.0.2.1       1.1 ms   0.9 ms   1.0 ms
 2  198.51.100.1    5.2 ms   5.1 ms   6.0 ms
 3  *               *        *
 4  198.51.100.65  15.7 ms  14.8 ms  16.1 ms
 5  203.0.113.80   19.0 ms  18.6 ms  19.4 ms
```

How to read it:

- **Hop 1**: IP of the router/device answering the first TTL/Hop Limit expiry probe, observed RTT ~1 ms.
- **Hop 2**: an intermediate hop replies, RTT around 5–6 ms.
- **Hop 3**: none of the three probes produced an acceptable reply within the timeout.
- **Hops 4 and 5**: downstream hops still reply; thus **you cannot conclude hop 3 drops all transit packets**.
- **Target at hop 5**: the measurement reached an endpoint replying per traceroute mechanics, though HTTPS service health remains unproven.

`*` means **no matching reply arrived before timeout**, not "router is dead." Possible causes include firewalls, ICMP rate limiting, the ICMP return path, suppressed ICMP generation, dropped probes, or diverging paths.

### 2.3. Hop RTT Is Not Forwarding Time Through That Hop Alone

RTT (round-trip time) on a line is the time from sending a probe until receiving the reply, spanning both **the forward path to the router** and **the ICMP return path**. It may include queueing while the router generates ICMP and CPU/control-plane scheduling priority.

Thus, if hop 4 reports 120 ms while hop 5 reports 25 ms, **you cannot claim segment 4→5 has negative latency**, nor conclude hop 4 slows application traffic. The router may generate ICMP slowly while forwarding packets normally.

## 3. Reading mtr: More Measurements, More Metrics, Still Many Limits

**MTR** (My Traceroute) combines ping and traceroute ideas: it sends repeated probes to hops and summarizes stats over a window. It helps with intermittent issues or suspected loss/latency, yet **intermediate-hop** stats must be read carefully.

A hypothetical report:

```text
Host                    Loss%   Snt   Last   Avg   Best   Wrst   StDev
1. 192.0.2.1              0.0%   100    1.0   1.2    0.8    3.2     0.3
2. 198.51.100.1          58.0%   100    4.9   5.1    3.9    8.0     0.7
3. 198.51.100.65          0.0%   100    9.0  10.0    8.5   13.0     1.2
4. 203.0.113.80           0.0%   100   17.3  18.2   16.4   22.1     1.5
```

| Common Column | Meaning | Limitation |
|---|---|---|
| **Host** | IP or name of the router/target replying at that TTL | Can shift with ECMP, NAT, ICMP source interface, and reverse DNS |
| **Loss%** | Ratio of probes to **that hop** missing timely replies | Middle hops often cap ICMP; does not equal transit data loss |
| **Snt** | Number of probes sent to that hop during observation | Small sample counts cause sharp swings |
| **Last** | RTT of the most recent reply | Can fluctuate due to CPU/control plane |
| **Avg** | Mean RTT of answered probes | Skewed by ICMP return path and reply sampling |
| **Best/Wrst** | Min/max RTT among received samples | A single large value does not prove sustained problems |
| **StDev** | Standard deviation of RTT in the sample | Consider sample count and loss; do not equate to app jitter |

**Reading the sample above:** hop 2 missed 58% of **ICMP replies addressed to itself**, while hop 3 and the destination had 0% loss on probes aimed at them. This **aligns with ICMP rate limiting or reply-handling differences at hop 2**, not proof hop 2 drops 58% of transit data.

### 3.1. When Loss at the Target Also Rises

Another example (hypothetical):

```text
Host                    Loss%   Snt   Last   Avg   Best   Wrst   StDev
1. 192.0.2.1              0.0%   100    1.2   1.1    0.8    2.0     0.2
2. 198.51.100.1           0.0%   100    4.7   5.0    4.1    7.4     0.6
3. 198.51.100.65         14.0%   100   21.0  22.0   15.0   42.0     8.0
4. 203.0.113.80          16.0%   100   22.0  24.1   16.8   50.0     9.0
```

Reply loss continues at the **destination**, while RTT variance climbs past hop 2. This is a **worthwhile signal to investigate** for the segment past hop 2 or target processing. Still, you cannot conclude the fault lies strictly **between hop 2 and hop 3**, because each hop may traverse different paths, handle ICMP differently, or the target may throttle replies. Add TCP tests to the app port, two-ended captures, multi-window comparisons, and log reviews.

**If only an intermediate hop shows high Loss% while later hops and the target show 0%**, never automatically tag that hop as the source of packet loss.

## 4. Why Do Paths Change When "Nobody Changed Routes"?

Several independent reasons cause hop maps to differ between two traceroutes or among probes within a single run.

| Cause | Observable Signs | Discriminating Check |
|---|---|---|
| **ECMP / per-flow load balancing** | Probes show different hop IPs; TCP/UDP flows take different branches | Hold IP, protocol, ports/5-tuple steady; test TCP 443 probe |
| **Per-packet load balancing** | Even packets in one flow can take different branches | Device capture/policy check; inspect reordering/latency |
| **Routing convergence, link failover** | Path runs via ISP A at one time, then switches to ISP B after an event | Record timestamps, router/BGP/OSPF/link logs, route updates |
| **Policy routing / VRF / firewall** | ICMP, UDP, and TCP take different paths for the same target IP | Inspect routes by source, DSCP, protocol, port, VPN, tables/rules |
| **Asymmetric routing** | RTT and ICMP vary by return route; forward/return captures differ | Two-ended capture, route from target back to post-NAT source, firewall state |
| **DNS / CDN / target load balancing** | Traceroutes cross different carriers because the **target IP differs** | Pin target IP; record A/AAAA, hostname, and vantage point |
| **VPN / proxy / overlay** | Fewer hops or completely different hops; private IPs appear | Inspect tunnels, routes/VRF/NAT, termination points, VPN/proxy logs |
| **Throttled ICMP replies** | Hops appear/disappear, many `*`, per-hop RTT spikes | Later hops and target still reply; correlate TCP and logs |
| **Different measurement times** | Peak hours, maintenance, route changes, or CDN IP rotation | Repeat timestamped runs; correlate with system events |

A "different" path is not necessarily a "bad" path. ECMP intentionally spreads traffic to add capacity. A backup path appearing for a few minutes can be normal failover. Diagnostics must measure **service status, the application path, and real packet loss/latency signs**.

### 4.1. Per-Flow ECMP Makes Traceroute Look Like It Changes Every Time

**Equal-Cost Multi-Path (ECMP)** usually hashes flow fields like source/destination IP, source/destination port, and protocol to choose a branch. Implementations vary; some use additional fields or per-packet balancing.

For example, UDP traceroute increments the destination port per probe. Because the port changes, hashing can send probes across different branches:

```text
                +--> R2a --> R3a --+
Client --> R1 --|                  +--> Server
                +--> R2b --> R3b --+

Probe 1 (UDP port P1) -> branch a
Probe 2 (UDP port P2) -> branch b
Probe 3 (UDP port P3) -> branch a
```

When hops 2 and 3 interleave addresses from both branches, **do not chain addresses on two lines into a single physical link**. Each probe may have experienced a different branch.

Better measurements:

1. Record source/dest IP, protocol, ports, and probe type.
2. Probe the same target with TCP on the exact application port if supported.
3. On ECMP infrastructure, prefer tools/modes that **keep the flow identifier constant** (such as Paris traceroute if already present and authorized), while recognizing their remaining limits.
4. Check ECMP/router configs, flow logs, or captures on each branch before calling it a route "flap."

### 4.2. Convergence and Failover Actually Shift Paths

Unlike simultaneous ECMP, link/route shifts occur along a **timeline**: a WAN drops, VPN reconnects, BGP withdraws/receives prefixes, OSPF converges, or active/standby firewalls swap roles.

Clues to correlate:

- Traceroute before: `R1 → R2a → R3a → target`; after 09:07: `R1 → R2b → R3b → target`.
- Router logs show interface down/up, BGP neighbor reset, OSPF adjacency change, or next-hop change at the same time.
- On the client, the route to the target IP or default gateway may stay **unchanged**, because the shift happened **at a mid-path router**.
- Did TCP/TLS/HTTP latency and error rates rise during the switchover window?

If you only have two differing traceroutes without event logs, treat it as a **hypothesis** of path change rather than a confirmed cause.

## 5. Standardizing Measurements to Compare Two Paths

A valid comparison holds conditions constant. The table below is a technical checklist for every traceroute/mtr run:

| Attribute | What to Record | Why |
|---|---|---|
| Source | Host, site, VLAN, source IP, network namespace/VRF | Different sources have different routes/ACLs/NAT |
| Target | **Pinned IP** and original hostname | CDN/DNS may return different IPs across runs |
| IP family | IPv4 or IPv6 | Routes, ICMP/Hop Limit, and policies differ |
| Probe | ICMP, UDP, or TCP; destination port | Firewalls/ECMP can diverge by protocol and port |
| Time | Timestamp with timezone, cycle count, interval, and timeout | Needed to correlate route shifts and logs |
| Active path | VPN/proxy on/off, interface, route lookup, next hop | Client may choose a different egress before leaving host |
| Service check | TCP 443, TLS, HTTP status, latency, and error rate | Did the path change actually hurt the user's goal? |
| Supporting evidence | Firewall/NAT logs, router logs, packet capture | Separates ICMP policing from forwarding faults |

**Always test the exact IP** when comparing. If `api.example.com` pointed to `203.0.113.80` initially and `203.0.113.81` later, two differing traceroutes are expected and **do not indicate a path issue to the same endpoint**.

### 5.1. Source-Host Route Lookup Only Shows the First Hop

On Linux:

```bash
# Check intended route, interface, and source IP to the exact IP.
ip -4 route get 203.0.113.80

# Inspect IPs/interfaces and rules that might select another routing table.
ip -br -4 address
ip -4 rule show
ip -4 route show table all
```

`ip route get` checks the kernel's intended decision in the command's context; it **does not prove** packets traverse the whole path. If errors occur only inside a container, pod, VM, or VRF, run the route lookup **where the application runs**. If the app uses a proxy, routers see the proxy's destination rather than the final endpoint; identify the true connection path.

## 6. Linux: traceroute and mtr Commands When Paths Shift

Example address `203.0.113.80` is a documentation range. Test only authorized targets. Some probe modes require raw socket/`CAP_NET_RAW` privileges; flags vary across installed builds.

### 6.1. Traceroute Across Probe Methods

```bash
# Traditional UDP; skip reverse DNS lookups.
traceroute -n -q 3 -w 1 203.0.113.80

# ICMP Echo probes (if traceroute supports -I).
traceroute -n -I -q 3 203.0.113.80

# TCP SYN to exact port 443 (Linux traceroute builds supporting -T).
traceroute -n -T -p 443 -q 3 203.0.113.80

# If the application uses IPv6, measure IPv6 separately.
traceroute -6 -n 2001:db8:30::80
```

Choosing the test:

- **UDP traceroute** reveals the path taken by the tool's UDP probes; networks may block high UDP ports.
- **ICMP traceroute** aligns closer to `ping`, though ICMP has its own handling policies.
- **TCP traceroute port 443** helps when targeting HTTPS; still, probe flow fields need not match the application socket identically, and TCP traceroute **does not verify TLS/HTTP success**.
- **IPv6 traceroute** must be run separately if clients pick AAAA/IPv6; never use an IPv4 trace to explain an IPv6-only fault.

When results vary, run **the same probe mode** multiple times under similar conditions before comparing against another probe mode.

### 6.2. mtr: Using Fixed-Sample Reports

```bash
# MTR using the build's default method, 100-cycle report.
mtr -n -r -c 100 203.0.113.80

# MTR using TCP to port 443 (if supported by build).
mtr -n -T -P 443 -r -c 100 203.0.113.80

# Use -4 / -6 to pin IP family where supported.
mtr -4 -n -r -c 50 203.0.113.80
```

`-n` disables reverse DNS so slow PTR queries do not distort reading. `-r` prints a report instead of an interactive screen; `-c 100` sets cycle/sample count. `-T` and `-P 443` send TCP probes better matching port 443 policy than defaults (build-dependent). Log sample count and probe mode in tickets for comparison.

**Avoid running mtr for too long or at too high a rate on sensitive devices** if organizational policy restricts probing. When MTR reports packet loss, verify total probe count, timeout settings, and whether loss appears at the **destination** under that probe method.

### 6.3. Measuring the Real Service to Correlate Hop Shifts

```bash
# TCP connect check to exact IP and port, if netcat is available.
nc -vz -w 3 203.0.113.80 443

# Keep TLS/HTTP hostname while forcing connection to the compared IP.
curl -v --connect-timeout 3 --max-time 10 \
  --resolve api.example.com:443:203.0.113.80 \
  https://api.example.com/

# Inspect DNS, TCP, TLS, first byte, and total timestamps.
curl -sS -o /dev/null --connect-timeout 3 --max-time 15 \
  -w 'dns=%{time_namelookup} tcp=%{time_connect} tls=%{time_appconnect} first_byte=%{time_starttransfer} total=%{time_total}\n' \
  https://api.example.com/
```

`curl -w` timing fields are **cumulative milestones**, not additive per-stage values. With a proxy, client TCP targets the **proxy IP**; with HTTP/3, traffic may travel via QUIC/UDP 443 instead of TCP 443. Check actual protocol/destination metadata and logs to confirm the test matches the application.

## 7. Windows and macOS: Do Not Compare Disparate Tests Mechanically

### 7.1. Windows

```powershell
# tracert defaults to ICMP Echo probes; -d skips reverse DNS.
tracert -d -h 20 -w 1000 203.0.113.80

# Test-NetConnection can show path and connectivity, depending on Windows version.
Test-NetConnection -ComputerName 203.0.113.80 -TraceRoute -InformationLevel Detailed

# Separate service TCP port check.
Test-NetConnection -ComputerName 203.0.113.80 -Port 443 -InformationLevel Detailed

# Check route to target on Windows, if cmdlet is available.
Find-NetRoute -RemoteIPAddress 203.0.113.80
```

Windows `tracert` defaults to ICMP Echo probes, whereas many Linux `traceroute` builds default to UDP. Hence **outputs from the two OSes can differ for the exact same target IP**. Always note how probes were sent. `pathping` adds statistics yet still relies on per-hop ICMP replies and does not automatically pinpoint transit drops.

### 7.2. macOS

```bash
# Trace path to the same IPv4 target.
traceroute -n 203.0.113.80

# View route/interface to target on macOS.
route -n get 203.0.113.80

# If hostname has AAAA, test IPv6 separately with appropriate tool.
traceroute -6 -n 2001:db8:30::80
```

Specific flags vary by version; read the local tool's help when changing probe modes. When Wi-Fi, Ethernet, and VPN are active simultaneously, verify with a route lookup and the chosen interface name rather than assuming from connection icons.

## 8. When Traceroute Shows `*`, Differing IPs, or Abnormal RTT

### 8.1. One Hop All `*` While Later Hops Work

```text
1  192.0.2.1       1 ms    1 ms    1 ms
2  *               *       *
3  198.51.100.65  14 ms   15 ms   13 ms
4  203.0.113.80   20 ms   18 ms   19 ms
```

**How to read:** hop 2 generated no received reply, yet higher-TTL probes got replies from later hops and the target. Under those probe conditions, traffic **can pass through a silent hop**. Why hop 2 is silent remains unknown; it may suppress ICMP, have return ICMP filtered, or sit on a different ECMP branch.

Next check: whether the **target has abnormal loss/latency**, and whether TCP/TLS/HTTP fails. If the application stays healthy, a `*` line alone usually gives no grounds to ask for router changes.

### 8.2. High RTT at One Hop While Later Hops Stay Low

```text
1  192.0.2.1         1 ms    1 ms    1 ms
2  198.51.100.1    140 ms  160 ms  151 ms
3  198.51.100.65    11 ms   12 ms   10 ms
4  203.0.113.80     20 ms   21 ms   19 ms
```

**How to read:** high RTT appears on replies **from the hop 2 router**, which does not prove high forwarding delay across hop 2. Control-plane ICMP may be queued or deprioritized while transit packets forward swiftly. Compare target RTT, app error rates, and captures/logs before assigning blame.

### 8.3. Probes at the Same Hop Return Different IPs

```text
1  192.0.2.1         1 ms     1 ms     1 ms
2  198.51.100.10    4 ms   198.51.100.20  5 ms   198.51.100.10  4 ms
3  198.51.100.50    9 ms   198.51.100.60 11 ms   198.51.100.50 10 ms
4  203.0.113.80    18 ms   19 ms   17 ms
```

**How to read:** you may be observing **multiple ECMP branches** or devices replying to ICMP from different interfaces. Do not mechanically link one IP at hop 2 with one IP at hop 3 as a single fixed path. Hold the 5-tuple steady and cross-check device ECMP/routes and the real application.

### 8.4. Traceroute Does Not Reach Target, Yet TCP 443 Works

High-port UDP probes may be blocked while TCP 443 is permitted, or the target suppresses ICMP Echo/Port Unreachable. When `curl` finishes TLS and returns an HTTP status, concluding "no route" from a failed UDP traceroute **contradicts the TCP/TLS connection evidence**. Pick tools and protocols matching symptoms and expected traffic.

### 8.5. IPv4 Path Differs from IPv6 Path

A hostname may return both **A** and **AAAA** records. If the application picks IPv6 while the engineer runs only IPv4 traceroute, they are measuring the wrong path. Separate tests with `-4` and `-6` where supported; inspect IPv6 routes, source addresses, ICMPv6, and IPv6 Neighbor Discovery.

## 9. Verifying True Path Shifts with Multiple Evidence Sources

### 9.1. Traceroute Only Sees Hops That Answer Probes

When confirming which router or segment changed, add:

- **Client route lookup:** source IP, gateway, and interface before/after.
- **Router/VRF FIB or route table:** installed next hop for the target prefix, policy, and adjacency state.
- **Routing events:** BGP, OSPF, link state, VRRP, VPN peer, or ECMP member changes with timestamps.
- **Firewall/NAT logs:** ingress/egress interfaces for sessions, denies/drops, or altered NAT mappings.
- **Source and target captures:** presence of SYN, SYN-ACK, or UDP flows; TTL/Hop Limit changes; ICMP Time Exceeded/Unreachable.
- **Application logs and SLIs:** TCP connect times, TLS handshake, HTTP 5xx, error rates, and response latency.

Not every component has logs or capture capability. When only client-side output exists, note the **vantage-point limitation** explicitly and ask router owners to inspect hops as needed.

### 9.2. Packet Capture: Seeing Real Probes and ICMP Messages

On Linux with capture authorization:

```bash
# Capture IPv4/IPv6 ICMP messages on the active interface.
sudo tcpdump -ni eth0 -tttt -vv 'icmp or icmp6'

# When testing TCP 443 to a specific IP, retain ICMP from intermediate routers too.
sudo tcpdump -ni eth0 -s 0 -w path-check.pcap \
  '(host 203.0.113.80 and tcp port 443) or icmp'
```

Why keep **ICMP broad** in the filter: ICMP Time Exceeded/Unreachable may be sent by an **intermediate router**, so the ICMP source IP **differs from target IP** `203.0.113.80`. Filtering `host 203.0.113.80 and icmp` would miss those replies. If capturing broadly, keep capture duration short, apply display filters afterward, or narrow to specific router IPs once identified.

In Wireshark, you can filter:

```text
icmp.type == 11
icmp.type == 3
icmpv6.type == 3
tcp.flags.syn == 1 && tcp.flags.ack == 0
tcp.flags.syn == 1 && tcp.flags.ack == 1
tcp.analysis.retransmission
```

Explanation:

- **ICMPv4 type 11**: Time Exceeded (code specifies exact condition).
- **ICMPv4 type 3**: Destination Unreachable, covering codes such as network/host/port unreachable or fragmentation needed.
- **ICMPv6 type 3**: IPv6 Time Exceeded; **ICMPv6 type 1** is Destination Unreachable.
- **TCP SYN/SYN-ACK**: used to verify application-port handshakes, not inferable from ICMP traceroute.
- **Retransmission**: an investigative signal within that exact flow, not automatic proof of which hop drops packets; capture drops or reordering also affect analysis.

ICMP errors usually embed **part of the triggering packet's header**. When present, match that header against the traceroute probe sent. Across NAT/tunnels, mappings change IPs/ports across vantage points; consult NAT configs or correlate session logs.

### 9.3. Asymmetric Return Paths Make RTT Misleading

```text
                 forward path
Client A --> R1 --> R2 --> Server B
   ^                        |
   |                        |
   +------ R4 <--- R3 <-----+
              return path
```

ICMP Time Exceeded from R2 can return along a different path than application replies from B. If B sends SYN-ACK yet A never receives it, check routes from B back to **the source IP B actually sees after NAT** and stateful firewalls in both directions. Traceroute from A to B **does not directly reveal the full B→A path**.

If you have access to side B, test back from B to the real source IP (accounting for NAT, firewalls, and protocols). Reverse traceroute remains a separate measurement, yet combined with logs/captures it helps narrow down the return leg.

## 10. Diagnostic Workflow When Paths Appear to Change

### Step 1 — State End-to-End Symptoms Accurately

Replace "MTR hops are jumping, network is broken" with: "From host A to `203.0.113.80:443`, TCP timeouts rose from 0/20 to 7/20 during 09:05–09:10, coinciding with traceroute shifting to branch R2b instead of R2a. Host B on the same network has zero errors." Record exact source, target, port, protocol, timestamps, and impact.

### Step 2 — Verify You Are Comparing the Same Endpoint

Record hostname, A/AAAA, actual destination IP, HTTP proxy/VPN, source IP, and interface. If DNS/CDN returns different IPs, group measurements by IP before comparing paths.

### Step 3 — Hold Measurement Parameters Constant

Use the same probe protocol, port, cycle count, timeout, time window, and source. When comparing UDP vs. TCP, document the goal of comparing **policy/flow selection**. If ECMP is suspected, keep the 5-tuple as fixed as possible or use a compatible tool.

### Step 4 — Read Middle Hops Relative to the Target

Do not assign blame from one hop's high Loss% or RTT if downstream hops and the target remain healthy. Focus on **missing replies at the target, TCP/TLS/HTTP outcomes, and whether anomalies propagate through subsequent hops**.

### Step 5 — Separate ECMP from True Path Switching

If probes alternate IPs within one run while routes/FIB stay static, favor ECMP. If the path shifts at a specific timestamp and BGP/link logs confirm a next-hop change, favor failover/convergence. Without logs, note "suspected path change" rather than claiming "router flap."

### Step 6 — Gather Evidence at Endpoints and Accessible Hops

Inspect route tables/VRFs, interface states, firewall/NAT logs, and captures near source and destination. Pay attention to return paths, NAT, hidden MPLS/overlay hops, and ICMP policy.

### Step 7 — Rule Out Non-Routing Causes

DNS returning a different IP, blocked TCP SYNs, TLS certificate errors, HTTP 5xx, or slow backends can mimic unstable paths. Isolate **DNS → IP/route → TCP/UDP → TLS → HTTP** before finalizing conclusions.

### Step 8 — Apply Controlled Remediation and Re-Test

Only change routes, BGP/OSPF policies, VPNs, or firewalls once the system owner confirms the root cause. Save before/after configs, rollback steps, and timestamps. Re-measure **same source, same IP, same protocol/port, same method, multiple runs**, checking both the application path and service outcome.

## 11. Five Practice Scenarios

### Scenario A — MTR Reports 70% Loss at One Hop While HTTPS Works Fine

**Symptom:** Monitoring reports "ISP outage" because hop 3 in `mtr` shows Loss% = 70; hops 4–6 and the target show 0%, and `curl` returns 200 quickly.

**Analysis:** Loss at hop 3 reflects **probes failing to receive ICMP from that specific hop**, not 70% of transit packets being dropped. Because subsequent hops and the service work, prioritize rate limiting or control-plane deprioritization.

**Next steps:** Log sample count, probe type, timestamp; check TCP 443, target RTT/loss, and firewall/logs if available. Do not ask the ISP to replace a router solely from one mtr row.

### Scenario B — Traceroute Alternates Between ISP A and ISP B

**Symptom:** To the same `203.0.113.80`, traffic ran via R2a before 09:07 and via R2b after 09:07; some requests dropped connections during the transition.

**Hypotheses:** WAN failover, BGP/OSPF change, ECMP, or routing policy.

**Tests:** Pin the exact IP and TCP port, run repeated traces; check router BGP neighbor/interface logs, convergence time, route/FIB, and TCP SYN/SYN-ACK/HTTP outcomes. If logs confirm link A went down and routes switched to B at 09:07, there is solid basis to confirm a **real path switch**; still verify policies/NAT along path B and recovery duration.

**Avoid jumping to conclusions:** "Path changed so BGP is definitely broken" from two differing traces alone without logs or service correlation.

### Scenario C — Traceroute Shows Two IPs at the Same Hop

**Symptom:** Repeated UDP traceroutes to the same IP alternate between R2a and R2b; TCP 443 stays stable with zero interruption.

**Explanation:** If UDP probes vary destination ports, ECMP hashing can place probes on different branches. This does not prove routers are changing routes every second.

**Measurement approach:** Try TCP probes to port 443, record 5-tuple where possible; re-test with the same tool/source; inspect router ECMP policy. Escalate only if application packets drop or routing state changes. One ECMP branch may have different latency from another while still meeting application requirements.

### Scenario D — UDP Traceroute Shows All `*`, Yet API 443 Connects Normally

**Symptom:** Default Linux traceroute stalls at hop 2 with rows of `*`, while `curl --resolve` to the exact IP completes TLS and gets HTTP 200.

**Explanation:** UDP probes or ICMP replies may be blocked or throttled; the application's TCP 443 packets may follow a different policy.

**How to proceed:** Run TCP traceroute to port 443 for comparison, inspect firewall rules/logs, keeping the same IP and time window. Report "UDP traceroute received no replies past hop 2; TCP/TLS/HTTP to target works" instead of "route lost at hop 2."

### Scenario E — Target Begins Dropping Packets After Path Change, Asymmetric Return

**Symptom:** After failover, TCP mtr to `203.0.113.80` shows loss at the target; client sees repeated SYNs, while the server sometimes receives SYN and sends SYN-ACK.

**Method:**

1. Run mtr with the exact IP/port and real TCP tests on the client; record timestamps and failure rate.
2. Capture at client and server (if authorized) to check whether SYN reaches B, whether SYN-ACK leaves B, and whether it returns to A.
3. Inspect the route from B back to **the source IP seen by B**, NAT state, and stateful firewall policies along the new path.
4. Correlate failover logs and router routes/FIB; do not rely solely on high-Loss% hops.
5. If SYN-ACK leaves B yet never reaches A, split the return path into observable segments; if B sees no SYN, focus on the forward path; if TLS/HTTP fails after TCP, move up the stack.

**Appropriate conclusion:** "End-to-end connection loss occurred after failover; return path or stateful firewall is a hypothesis requiring verification" until logs/drops or captures prove the exact failing segment.

## 12. Mistakes to Avoid

- **Seeing `*` and concluding the router is dead.** ICMP may be blocked or throttled; if downstream hops reply, that conclusion is even weaker.
- **Treating middle-hop Loss% as transit packet loss.** MTR measures probe replies to each hop; inspect downstream hops and the target.
- **Equating high hop RTT with high forwarding latency.** Routers may generate ICMP slowly while forwarding packets rapidly.
- **Assuming hops listed in two tests must represent one shared data path.** ECMP and varying probe ports create distinct branches.
- **Confusing route changes with DNS target IP changes.** Same hostname does not guarantee the same IP, especially behind CDNs or dual-stack.
- **Forgetting source IP, VPN, VRF, or containers.** An app inside a Pod may pick a different path than a command run on the host.
- **Ignoring the return path.** TCP timeouts can occur because SYN-ACK takes the wrong route or is dropped by a stateful firewall.
- **Ignoring probe mode.** ICMP, high-port UDP, TCP 443, and QUIC UDP 443 can face different policies.
- **Forgetting IPv6.** An app may choose AAAA while tools measure only IPv4.
- **Hunting for "the broken hop" from a single trace.** Compare with pinned IP/port, multiple samples, and router logs/captures, especially for intermittent loss.
- **Changing routes/firewalls before measuring.** A premature tweak may hide symptoms temporarily while erasing evidence or breaking other flows.

## 13. Report Template When Paths Fluctuate

Purely hypothetical example:

```text
Incident          : HTTPS API had 7/30 TCP connect timeouts after 09:07
Time window       : 2026-12-08 09:05–09:15 ICT (UTC+07:00)
Source            : Client A, site B, VLAN 20, source IP logged internally in ticket
Pinned target     : 203.0.113.80:443 (hostname api.example.com)
Initial path      : GW-B -> R2a -> R3a -> target
Path after 09:07  : GW-B -> R2b -> R3b -> target (via TCP traceroute)
Method            : traceroute -n -T -p 443, 3 probes/hop; mtr TCP 443, 100 cycles
MTR evidence      : Target Loss% 12/100, samples and RTT attached
TCP evidence      : Repeated SYNs in client capture during failed attempts
Router log        : Link R2a down 09:07; route/FIB switched to R2b
Control           : Site A to same IP and port saw zero errors in same window
Hypothesis        : Path switch coincided with incident; new path needs verification
Unconfirmed       : Whether packets drop on forward path, return path, or firewall
Next steps        : Compare target-side capture, return route to post-NAT source IP,
                    firewall state/NAT logs on branch R2b
Post-change       : Repeat identical tests from A/B; verify TCP/TLS/HTTP and path
```

Do not post sensitive data such as tokens, session cookies, or raw PCAPs into broad channels. Reports should capture **what was observed, what is inferred, and the next test**. One traceroute output alone cannot indict a specific device without independent evidence.

## 14. Self-Check Questions and Exercises

### Exercise 1 — High Loss at One Hop, 0% at Target

MTR displays:

```text
Hop 1  Loss 0%    Snt 100
Hop 2  Loss 65%   Snt 100
Hop 3  Loss 0%    Snt 100
Target Loss 0%    Snt 100
```

**Question:** Can you conclude hop 2 drops 65% of application traffic?

**Answer:** Not yet. MTR only proves 65% of probe replies **targeted at hop 2** were not received. Zero loss at later hops and the target suggests the router may rate-limit/deprioritize ICMP. TCP/HTTP outcomes and logs/captures are needed.

### Exercise 2 — When Alternating Hops Appear

UDP traceroute to the same target alternates between R2a and R2b; TCP port 443 trace stays steady and the application has no errors.

**Question:** Which two hypotheses should be prioritized, and how do you distinguish them?

**Answer:** Flow-based ECMP hashing is the top hypothesis; routers may also apply different policies by protocol/port. Compare with probes keeping flow identifiers constant and inspect router ECMP/policy; insufficient basis to claim a route flap.

### Exercise 3 — `*` at Hop 3 While Hop 4 and Target Reply

**Question:** Is hop 3 definitely why the user cannot open the website?

**Answer:** No. A silent hop may simply suppress ICMP or reply along an unobserved path. If HTTPS fails, proceed with TCP/TLS/HTTP checks, target loss measurements, routes, and logs; if HTTPS works, an isolated `*` is not an incident.

### Exercise 4 — Real Path Change or DNS Changing IP?

At 09:00 traceroute to `api.example.com` goes via ISP-A; at 10:00 it goes via ISP-B.

**Question:** What details must you log before concluding BGP changed routes?

**Answer:** Record source IP, **target IP of each run**, A/AAAA DNS records, probe type/port, VPN/proxy, timestamps, route lookups, BGP/link logs, and application flows. If target IP changed due to DNS/CDN, the two tests did not compare the same endpoint.

### Exercise 5 — Return-Path Loss

Capture on side B shows TCP SYN arriving from A and B sending SYN-ACK; side A sees only repeated SYNs.

**Question:** What did traceroute from A to B prove, and what is the next check?

**Answer:** Traceroute only showed which hops answered probes from A; it does not prove the B→A return path. Check routes at B to the post-NAT source IP, firewall state/NAT logs, and captures along the return path.

### Exercise 6 — Writing a Grounded Conclusion

You observe:
- UDP traceroute shows many `*`;
- TCP traceroute port 443 gets replies near the target;
- `curl` returns HTTP 200 with normal response times;
- zero packet loss at the target across 100 TCP mtr samples.

**Sample conclusion:** "UDP probes received incomplete ICMP replies from several hops; TCP 443 and HTTP tests currently succeed. No evidence of application connectivity loss or routing faults; continue monitoring if symptoms recur." Do not write "ISP network down" based solely on `*`.

---

**Key takeaway:** When `traceroute` or `mtr` shows a changing path, the right question is not "which hop is red?" Ask: **"Am I measuring the same destination IP, same source, and same traffic type? Are differing hops ECMP branches, real routing shifts, or just differing ICMP reply behavior? Are TCP/TLS/HTTP and the return path actually affected?"** Combining route lookups, consistent probes, packet captures, logs, and end-to-end tests is how you establish a verifiable cause.
