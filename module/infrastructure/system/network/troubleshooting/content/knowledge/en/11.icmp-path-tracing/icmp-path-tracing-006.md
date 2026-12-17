# Evaluating ICMP Rate Limiting and Router Reply Priority

## 1. Why Does a Hop Show "80% Packet Loss" While the Application Runs Normally?

When running `traceroute` or `mtr`, you may see an intermediate router fail to answer 8 out of 10 probes while subsequent hops and the target host reply cleanly. A hasty conclusion is "this router is dropping 80% of traffic." In practice, **a router failing to return ICMP messages it must generate itself does not mean it drops user packets it forwards**.

Hypothetical example:

~~~text
Host: app.example.test (198.51.100.20)
                           Loss%   Snt   Last   Avg   Best   Wrst
 1. 192.0.2.1                0.0%    50    1.0   1.2    0.8    2.5
 2. 203.0.113.1             76.0%    50    4.2  45.1    3.3  300.0
 3. 203.0.113.9              0.0%    50    8.0   8.4    7.5   10.6
 4. 198.51.100.20           0.0%    50   10.3  10.5    9.2   13.0
~~~

The hop 2 router may **rate-limit** or deprioritize router-generated ICMP; hop 3 and the destination still receive all probes meant for them. The `Loss%` column at hop 2 here is **the percentage of ICMP replies from hop 2 not received by the measuring host**, not a direct measurement of data packets transiting hop 2.

In the **NETWORK_TROUBLESHOOTING** module, learners use measurements, logs, and path analysis to isolate causes instead of altering firewalls or routes just because asterisks appear in traceroute. This lesson in the **ICMP and Path** chapter shows how to read signals of router ICMP rate-limiting and processing priority, then verify with independent measurements.

### Learning Objectives

- Distinguish the **control plane** from the **forwarding/data plane**, especially for ICMP packets destined to the router vs. packets forwarded by it.
- Explain how `ping`, `traceroute`, `mtr`, and `pathping` take measurements and why they can differ from real TCP/HTTPS traffic.
- Recognize signs of **ICMP rate limiting**, **Control Plane Policing (CoPP)**, low CPU priority, ICMP filtering, and round-trip path differences.
- Interpret `Loss%`, `Last`, `Avg`, `Best`, and `Wrst` cautiously, including when hops appear contradictory.
- Build a verification workflow using the final target, real applications, router/switch logs, and captures at proper vantage points.
- State the limits of conclusions and avoid overloading production networks with aggressive ICMP probing.

> Illustrative hostnames and IPs belong to `example.test`, `192.0.2.0/24`, `198.51.100.0/24`, `203.0.113.0/24`, or `2001:db8::/32`. They are for syntax demonstration, not load-testing servers. Measure only on authorized networks/devices, using low probe rates and bounded sample counts.

## 2. Two Distinct Jobs Inside a Router

### 2.1. Forwarding a Normal Packet

A router receives an IPv4 packet with a valid TTL, looks up the outbound route, applies ACL/QoS policies, and forwards it out the destination port. On modern devices, most forwarding is handled in **forwarding hardware/ASICs** or fast-path pipelines.

For example, a TCP/443 packet from client to server crosses a router with TTL > 1. Unless special handling is triggered, the packet is forwarded without involving the control CPU to generate an ICMP reply.

### 2.2. Generating an ICMP Reply from the Router Itself

The following cases may require the router to **exception-handle (punt)** a packet or generate a notice in the control plane:

- **ICMP Echo Request** addressed to the router's IP: the device generates an **Echo Reply** if policy permits.
- A packet routed toward a remote target whose **TTL/hop limit expires** at the router: the router may generate **ICMP Time Exceeded**.
- The router hits a condition where it cannot forward under specific rules: it may generate **Destination Unreachable** or a related code.
- Other protocol and control functions requiring dedicated CPU/queue resources.

Emitting these replies can be subject to **policing, rate limiting, CPU caps, security policy filtering**, or lower scheduling priority than normal packet forwarding.

~~~mermaid
flowchart LR
    C["Client sends packet to server"] --> R{"Router receives packet"}
    R -->|"TTL valid; route/policy allow"| D["Forwarding/data plane<br/>forwards packet"]
    R -->|"TTL expired or packet addressed to router"| E["Exception/control plane<br/>creates ICMP reply if allowed"]
    E --> P{"CoPP / rate limit / priority?"}
    P -->|"Processed"| I["ICMP Time Exceeded<br/>or Echo Reply"]
    P -->|"Limited/blocked"| X["No probe reply received"]
    D --> S["Next hop / target host"]
~~~

**Core insight:** a router can forward TCP packets and probes intended for downstream hops **normally**, while returning only a fraction of the ICMP Time Exceeded or Echo Reply packets it must generate itself.

Simplified diagram: how control plane, ASICs, queues, and punt paths are implemented depends on the router model and OS. Some platforms generate ICMP replies in hardware, while others punt to CPU or enforce limits across multiple layers. Never assume all routers share one architecture.

### 2.3. What Do CoPP and Rate Limits Protect?

**Control Plane Policing (CoPP)** and control-plane protection mechanisms restrict traffic reaching the CPU/route processor. Beyond preventing abuse, they preserve resources for routing protocols, management, and essential functions. Typical mechanisms include:

- **Packet-per-second** or **bit-per-second** caps on traffic punted to the CPU.
- Limits by ICMP message type, interface, VRF, source, or traffic class.
- **Token bucket** algorithms allowing short bursts before throttling replies.
- Lower priority for generating Echo Reply or Time Exceeded compared to critical control tasks.
- Policies suppressing or capping replies to untrusted source networks.

Rate limiters may apply on the **CPU ingress path**, the **outbound ICMP generation path**, or both; the tester sees only fewer replies at the endpoint. Without access to configs/counters, you can only state "**consistent with an ICMP rate-limiting hypothesis**," not assert CoPP is definitively the cause.

### 2.4. Why Sending Too Many Pings Can Make Results Look Worse

When request rates exceed the router's ICMP allowance, the router drops or delays **replies to the measurement tool**, making `ping` or `mtr` show higher loss or RTT. This does not prove the router has low transit forwarding capacity; you may simply be measuring **the cap of its protection mechanism**.

Therefore, default to low probe rates and modest durations, and avoid running `ping -f`, packet-flooding scripts, or multiple concurrent traceroutes against production devices. **Deliberately raising probe rates to hit thresholds** is a risky load test—run it only in a lab or under an approved procedure.

## 3. ICMP, TTL, and How Traceroute Identifies Hops

### 3.1. How Does TTL/Hop Limit Decrement?

In IPv4, the **TTL** field decrements as a packet traverses each router; in IPv6, it is **Hop Limit**. When a packet reaches a router and cannot be forwarded further because TTL/hop limit expired, the router may send a **Time Exceeded** message back to the source.

`traceroute` leverages this behavior:

1. Sends probes with TTL = 1 to trigger a reply from the nearest hop.
2. Increments TTL to 2, 3, 4, ... to uncover subsequent hops.
3. Stops upon seeing a signal indicating it reached the target, or upon hitting a hop/time limit.
4. Measures RTT to **the device sending the reply** for each TTL.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant R1 as Router 1
    participant R2 as Router 2
    participant S as Server
    C->>R1: Probe TTL=1
    R1-->>C: ICMP Time Exceeded (if permitted)
    C->>R1: Probe TTL=2
    R1->>R2: Forward (TTL still valid)
    R2-->>C: ICMP Time Exceeded (if permitted)
    C->>R1: Probe with TTL enough for target
    R1->>R2: Forward
    R2->>S: Forward
    S-->>C: Reply per probe mode
~~~

Also note: a probe targeting hop 3 **is a different packet from a probe targeting hop 2**. Even if hop 2 does not answer the TTL=2 probe, it can still forward the TTL=3 probe without issue.

### 3.2. Probe Types Are Not Equivalent

| Tool / Probe Mode | Primary Mechanism | Key Caution |
| --- | --- | --- |
| `ping` to router IP | ICMP Echo Request → Echo Reply from router | Measures the router's ability to answer packets **sent to it**, not forwarding through it |
| `ping` to target | ICMP Echo Request → Echo Reply from target | Measures end-to-end ICMP; target may block ICMP even when TCP works |
| UDP `traceroute` (common on Unix) | UDP probes with incrementing TTL; intermediate hops may send ICMP Time Exceeded, target often sends ICMP Port Unreachable | Firewalls/ACLs may treat UDP differently from TCP/443 |
| `traceroute -I` | ICMP Echo probes with incrementing TTL | Routers and targets may filter/prioritize ICMP differently |
| `traceroute -T -p 443` | TCP probes toward port 443 with incrementing TTL | Closer to the service TCP path on many networks, yet still subject to TTL expiry and distinct reply handling |
| Windows `tracert` | Typically uses ICMP Echo Requests with incrementing TTL | Differs from default UDP traceroute on many Linux distros |
| `mtr` | Sends repeated probes and aggregates per hop | Intermediate hop loss does not automatically indicate forwarding loss |
| `pathping` | Combines path discovery with repeated ICMP probing | Shares the same pitfall of low-priority ICMP handling at routers |

**Target replies depend on probe mode.** With TCP traceroute, you may see SYN-ACK or RST from the target depending on port and firewall. With UDP traceroute, ICMP Port Unreachable typically signals reaching the host if that UDP port is closed. An asterisk may simply mean the router **did not emit a reply or it never returned to source**, not necessarily link loss.

### 3.3. Meaningful ICMP Message Types in Capture Analysis

| Event | IPv4 ICMP | IPv6 ICMPv6 | Notes |
| --- | --- | --- | --- |
| Echo Request | Type 8 | Type 128 | Sends probe to target |
| Echo Reply | Type 0 | Type 129 | Reply if permitted |
| Time Exceeded | Type 11 | Type 3 | Traces hops via TTL/hop limit |
| Destination Unreachable | Type 3 | Type 1 | Multiple sub-codes with distinct meanings |
| Packet Too Big | IPv4 typically uses Destination Unreachable code 4 ("fragmentation needed") | Type 2 | Essential for Path MTU Discovery; avoid blanket filtering |

**Do not treat all ICMP as "ping."** Beyond Echo, ICMP error messages (especially Packet Too Big/Fragmentation Needed) are part of normal IP operation. Blocking all ICMP can break PMTUD, causing TCP/TLS connections with large payloads to hang even while small pings still work.

## 4. Reading ping, traceroute, and mtr Metrics

### 4.1. What Quantities Are Actually Being Calculated?

For a set of probes toward a given target:

\[
\text{Loss}_\text{probe}(\%) =
\frac{N_\text{sent}-N_\text{replies received}}{N_\text{sent}}\times100
\]

The formula only measures **the missing-reply ratio for those probes**. If probes target an intermediate hop, the result also depends on whether the hop **generates and sends replies**. If probes target the destination host, the result depends on the destination's ICMP policy and the return path.

Common columns in an `mtr` report:

| Field | Basic Meaning | Do Not Infer |
| --- | --- | --- |
| `Loss%` | Percentage of probes to that hop with no reply in the sample | Packet loss rate of all traffic transiting that hop |
| `Snt` | Number of probes sent to the hop in the window | Not equal to application packet count |
| `Last` | RTT of the most recent reply received | Not necessarily the delay of packets passing through the router |
| `Avg` | Mean RTT of replies received | Can be skewed if slow replies are dropped/rate-limited |
| `Best` / `Wrst` | Minimum/maximum RTT among replies received | Cannot attribute a single high value to data-plane congestion |
| `StDev` (if shown) | Dispersion of reply RTTs | Does not replace end-to-end application jitter measurements |

When `Loss%` is high, RTT statistics are computed only from **packets that actually replied**. Thus average RTT at a rate-limited hop may not represent forwarding time. With small sample sizes, loss percentages have high statistical variance; 0/30 lost replies **does not prove** true loss is zero at all times.

### 4.2. Pattern: "High Loss at Middle Hop, Zero Loss at Target"

~~~text
Hop                 Loss% Snt  Avg
1  LAN Gateway        0.0   50    1 ms
2  Transit Router    72.0   50  120 ms
3  Transit Router     0.0   50   12 ms
4  Server             0.0   50   15 ms
~~~

**Reasonable explanation:** hop 2 router replies slowly to or rate-limits ICMP Time Exceeded; higher-TTL probes passing through the router still forward cleanly. This table provides no evidence that hop 2 drops 72% of traffic headed to the destination.

**What to check:** ping the destination and test TCP/443 in the same window; inspect forwarding counters, drops/interface errors, and CoPP if authorized. If the target and application remain healthy, hop 2 is generally not an incident priority.

### 4.3. Pattern: "Middle-Hop RTT Spikes, Target Stays Low"

~~~text
Hop                 Avg RTT     Worst RTT
1  LAN Gateway          1 ms           3 ms
2  Transit Router     250 ms         800 ms
3  Transit Router      12 ms          17 ms
4  Server              15 ms          21 ms
~~~

**You cannot** say "hop 2 adds 250 ms to the path" because probes reaching hop 3 and the server did not incur that delay. Hop 2 router may be slow **when generating its own ICMP** while forwarding valid-TTL packets via a different processing path.

Per-hop RTTs measure **to the reply sender and back along that reply's return path**, not a strictly additive cumulative chain. Return paths can vary per router, and the ICMP reply source IP may belong to a different interface than the ingress interface.

### 4.4. Pattern: "Persistent Loss Through the Target"

~~~text
Hop                 Loss% Snt  Avg
1  LAN Gateway        0.0   50    1 ms
2  Transit Router     0.0   50    7 ms
3  Transit Router    14.0   50   12 ms
4  Transit Router    12.0   50   14 ms
5  Server            12.0   50   20 ms
~~~

**Warrants investigation**, especially if ICMP to the target and real TCP requests degrade in the same window. However, **you cannot pinpoint hop 3 solely from this table**: probes for each hop still rely on self-generated replies from different devices; ECMP, asymmetric routing, filters, or return-path loss may be involved.

Next steps: measure from another vantage point, compare boundary logs/counters, and correlate with **service traffic**. A more accurate statement: "end-to-end loss signs exist; the suspect region starts around the boundary after the last clean hop and before the server," accompanied by test conditions.

### 4.5. Pattern: "Target Unpingable Yet HTTPS Works"

If ping to the target times out 100% while TCP/443 handshakes quickly and HTTP returns 200, the target or a firewall may **suppress Echo Replies**. Do not call this "100% network loss." Different traffic types face different policies; verify the exact endpoint and TCP/TLS/HTTP path.

## 5. Basic Measurement Commands: Windows, Linux, and macOS

### 5.1. Windows: ping, tracert, pathping, and TCP

In Windows PowerShell/Command Prompt:

~~~powershell
# Measure ICMP Echo to target: 30 probes at Windows default ping cadence
ping -n 30 198.51.100.20

# Trace path while skipping reverse DNS lookups per hop
tracert -d -h 20 -w 1000 198.51.100.20

# Per-hop ICMP statistics, capped at 25 queries per hop
pathping -n -q 25 198.51.100.20

# Test actual service TCP; results differ from ICMP
Test-NetConnection -ComputerName app.example.test -Port 443
~~~

`-w 1000` in Windows `tracert` is the reply timeout in milliseconds. `pathping` takes longer because it sends many probes; output details vary by version. Even if it shows "loss at router," **it still depends on router ICMP replies** and must be interpreted cautiously.

`Test-NetConnection` only proves TCP setup succeeded to the tested address/port under current conditions. TCP connection success does not prove TLS, HTTP, or application functionality succeeded.

### 5.2. Linux: ping, traceroute, and mtr

~~~bash
# Standard 1-second probe cadence, capped at 30 probes
ping -n -c 30 -i 1 198.51.100.20

# Trace hops with ICMP probes; tool availability and privileges vary by distro
traceroute -n -I 198.51.100.20

# TCP probes to port 443 if traceroute supports TCP mode
traceroute -n -T -p 443 198.51.100.20

# MTR report mode, 30 cycles, 1-second interval
mtr -n -r -w -c 30 -i 1 198.51.100.20

# MTR TCP probes to port 443 (if build permits)
mtr -n -r -w -c 30 -i 1 -T -P 443 198.51.100.20
~~~

`mtr`/`traceroute` may not be installed, and certain probe modes require elevated privileges. Check local docs and `--help`; do not install software or alter policy on production hosts just to run a command.

**Differences between ICMP, UDP, and TCP probes:** choosing TCP/443 can bring path/ACL/ECMP closer to the application's TCP flow, yet intermediate hops still reply with **ICMP Time Exceeded** when TTL expires. Therefore `mtr -T` **does not completely eliminate** bias from intermediate-hop ICMP rate limiting.

### 5.3. macOS: Watch Flag Differences

On macOS, bundled flags and tools may differ from Linux:

~~~bash
# ICMP Echo to example address
ping -c 30 198.51.100.20

# Basic traceroute; ICMP mode available if build supports -I
traceroute -n 198.51.100.20

# IPv6 trace once IPv6 address/path are verified
traceroute6 -n 2001:db8::20
~~~

Do not copy every Linux flag to macOS without checking the manual. In particular, IPv4 and IPv6 traceroute results are not automatically equivalent because they can follow separate topologies and policies.

### 5.4. Measuring the Real Service with curl

Use an HTTPS tool to verify actual impact:

~~~bash
# Linux/macOS example: measure connection and HTTP response
curl --noproxy '*' --connect-timeout 5 --max-time 15 -sS -o /dev/null \
  -w 'remote=%{remote_ip} http=%{http_code} dns=%{time_namelookup}s tcp=%{time_connect}s tls=%{time_appconnect}s ttfb=%{time_starttransfer}s total=%{time_total}s\n' \
  https://app.example.test/health
~~~

On Windows:

~~~powershell
curl.exe --noproxy "*" --connect-timeout 5 --max-time 15 -sS -o NUL -w "remote=%{remote_ip} http=%{http_code} tcp=%{time_connect}s total=%{time_total}s\n" https://app.example.test/health
~~~

Curl's `time_...` values are **cumulative milestones** from request start, not durations to be summed directly. `remote_ip` shows the IP curl connected to in the test (which may be a proxy if not bypassed). `--noproxy '*'` intentionally skips proxies: if users require a proxy by architecture, measure **the proxied path too** to avoid missing the component causing errors.

**HTTP 200 on `/health` does not guarantee all APIs are healthy**; if an outage affects only one feature, test the exact affected request/endpoint within access limits without generating heavy load.

## 6. Why TTL Probes, Echo Requests, and TCP Can Experience Different Paths or Priorities

### 6.1. Routers Can Handle ICMP Differently

A router may enforce:

- Rate limits on **Echo Replies** addressed to the router's own IP.
- Separate rate limits on **Time Exceeded** when traceroute probes a hop.
- Policies suppressing ICMP or generating it at lower priority.
- ICMP limits scoped by source, interface, VRF, or CoPP class.
- An ICMP reply source IP from a different interface than the probe's ingress interface.

Thus even `ping` to a router IP and `traceroute` hitting the same router **do not have to yield the same reply rate**.

### 6.2. Hop ICMP Replies May Follow a Different Return Path Than Target Data

Each hop's RTT equals the time from sending the probe until receiving **that hop's generated reply**, including its return path. A reply from hop 2 might cross a different upstream or hit an ACL/CoPP on the return leg, whereas data packets to and from the target follow another path.

If the router emits replies using a loopback or another interface IP, return-path ACLs or routes for that source IP may also differ. Do not assume the IP shown in traceroute is the physical port the packet traversed.

### 6.3. ECMP, Flow Hashing, and Path Shifts

In **Equal-Cost Multi-Path (ECMP)** networks, devices select next hops by hashing IP addresses, protocol, ports, and other fields. Traditional traceroutes change source/destination ports across probes, causing different TTLs to probe **different ECMP branches**. A linear hop list may thus be a composite mosaic rather than any single application TCP flow's path.

If **Paris traceroute** or a tool controlling flow identifiers is available, keeping flow IDs constant reduces one source of skew. Record probe mode and ports; results are still subject to route changes over time, NAT, load balancers, or ICMP policy.

### 6.4. MPLS, Firewalls, and Middleboxes

MPLS tunnels, hop-hiding devices, IPsec/VPNs, NAT, firewalls, and load balancers can prevent traceroute from listing every device or cause ICMP replies from unexpected IPs. An asterisk does not prove **a physical device is missing**; traffic may still pass normally across silent devices.

When paths change over time, two differing traceroute reports can both be valid. To compare fairly, log timestamp, source, destination, probe protocol, and routing design.

## 7. Separating ICMP Rate Limiting from Real Forwarding Failures

No single symptom proves rate limiting without supporting logs/counters. Combine independent signals:

| Observation | Matches Rate-Limiting or Low ICMP Priority? | Proves Normal Forwarding? |
| --- | --- | --- |
| Hop 4 loses 70% of replies while hops 5, 6, and target lose 0% | **Strongly consistent** | Not absolute; yet zero evidence of loss to target in that ICMP sample |
| Hop 4 RTT 300 ms, hop 5 and target RTT 15 ms | **Consistent** with slow reply generation/delivery at hop 4 | Not directly, yet cannot add 300 ms to data path |
| Router drops ping to itself while TCP through it works | Consistent with Echo filtering/priority | Proves one specific TCP flow works, not all traffic |
| Loss from hop 4 through target concurrently with rising TCP retransmissions | Requires forwarding or return-path investigation; **not just** ICMP | No; shows end-to-end anomaly |
| CoPP "ICMP punt/drop" counter climbs during probe window, target healthy | **Strong evidence** of control-plane/reply capping | Does not replace app tests, yet explains hop ICMP behavior |
| Interface CRC/FCS, discards, or queue drops rise alongside falling TCP throughput | Points toward data-plane/media/congestion issues | No; check policy/direction and failure point |
| Lab 1 pps ICMP sees less loss than high-rate probing | May reflect token-bucket/rate-limiting | Not by itself; depends on load, path, scheduling; confirm with logs/counters |
| Traceroute shows asterisks yet HTTPS 200 and latency remain steady | May reflect blocked/deprioritized ICMP | Positive evidence for HTTPS under test conditions |

**Principle:** the strongest conclusion pairs at least one **end-to-end or service check** with observations **at the suspect boundary**. Never make intermediate-hop loss alone the "root cause."

### 7.1. Separating Intentional Capping from Real CPU Exhaustion

The same symptom—"router replies slowly to ICMP"—can come from:

1. **Intentional policy:** CoPP/ICMP rate-limiting drops excess replies while forwarding stays healthy.
2. **CPU/route-processor overload:** control-plane tasks lag, potentially threatening management or routing protocols.
3. **Return-path loss:** ICMP replies are created yet lost before reaching the caller.
4. **Data-plane network failure:** probes or replies drop in transit.

Distinguish them using logs/counters, CPU utilization, control-plane drops, routing adjacency status, interface errors, return routes, and application tests. **Without access to inspect CoPP**, record a conditional hypothesis instead of claiming "the router has a 100 pps CoPP rule" without evidence.

### 7.2. Criteria to Stop Investigating an Intermediate Hop

If all of the following hold during the incident window:

- High ICMP loss/RTT appears only at one or a few middle hops;
- Later hops and the target remain stable, or the target intentionally suppresses ICMP while TCP/HTTPS stays stable;
- Users experience no matching symptoms;
- No related interface/forwarding errors or abnormal logs exist;

then **do not spend effort tuning that hop merely to make traceroute look clean**. Document that ICMP reply limits are a plausible explanation, adding evidence if available. When users genuinely suffer impact, focus scoping on the real flow.

## 8. Controlled Measurement Workflow Without Skewing Results

~~~mermaid
flowchart TD
    A["Record symptoms, source/dest, time, protocol, VPN/proxy path"] --> B["Test target and real app: TCP/TLS/HTTP"]
    B --> C["Run bounded ICMP traceroute/mtr samples"]
    C --> D{"Loss only at middle hop?"}
    D -->|Yes| E["Compare later hops/target; consider rate-limit, CoPP, return path"]
    D -->|No, target also fails| F["Verify end-to-end and data plane"]
    E --> G["Cross-check probe mode, ECMP, logs/CoPP/counters"]
    F --> G
    G --> H{"Evidence of impact on app flow?"}
    H -->|No| I["Document ICMP limit, monitor if needed"]
    H -->|Yes| J["Isolate boundary; check two-sided logs/captures/flows"]
    I --> K["Report observations, hypotheses, and unproven items"]
    J --> K
~~~

### Step 1 — Define the Problem Before Probing Hops

Good report example:

> Between 10:03–10:17 (UTC+7), branch B users connecting via HTTPS to app.example.test see timeouts on ~15% of requests, only over VPN. Access from DC does not reproduce it. Currently measuring TCP/443, ICMP, and gateway/VPN vantage points over the same window.

Poor report: "Hop 5 ping drops packets." That omits **who is impacted**, **which protocol**, and **what needs fixing**.

### Step 2 — Confirm End-to-End Performance Using the Exact Protocol

Before blaming network hops, verify:

- Actual target IP from DNS A/AAAA and the IP the client connected to (can differ with CDN/proxy).
- TCP connectivity to the exact application port, success/failure rate, and connect latency.
- TLS handshake, HTTP codes, TTFB, and request duration.
- Compare an affected host against a healthy control host concurrently; note VPN and proxy paths.

If TCP/443 from the affected host succeeds steadily while traceroute shows loss at hop 3, there is **currently no evidence** hop 3 causes user impact. If HTTP TTFB is high while TCP connect is fast, inspect the application/backend rather than blaming intermediate-hop RTT.

### Step 3 — Run ICMP and Path Probes at Moderate Load

On Linux, limit probes to a few dozen in the test window:

~~~bash
ping -n -c 30 -i 1 198.51.100.20
mtr -n -r -w -c 30 -i 1 198.51.100.20
~~~

On Windows:

~~~powershell
ping -n 30 198.51.100.20
tracert -d 198.51.100.20
~~~

Do not automatically raise probe frequency when seeing loss, as that can worsen ICMP reply rate limiting. When comparing runs, hold **probe count, cadence, timeout, and packet length** constant. Different probe modes need not match because policies differ.

### Step 4 — Compare Downstream Hops and Target Instead of Reading One Line Alone

Answer these questions:

1. Is the hop showing loss generating Time Exceeded replies?
2. Do subsequent hops reply more completely?
3. Does the final target show abnormal loss/RTT **within the exact same measurement window**?
4. If the target blocks ICMP, are TCP/HTTPS measurements normal?
5. Are there differences across ICMP, UDP, and TCP traceroutes due to ACLs/ECMP?

If hop 2 shows 75% loss while hop 3 and the target show 0%, prioritize the hypothesis that **hop 2's replies are limited**, rather than inferring 75% of app requests fail.

### Step 5 — Gather Boundary Evidence from Devices

If authorized to read switches/routers, collect:

- **Interface counters:** ingress/egress errors, CRC/FCS, discards, queue drops, bandwidth utilization over time.
- **Control-plane policy stats:** matched packets, policed/dropped counts, ICMP class counters where exposed.
- **CPU/control-plane load:** overload, punt drops, control-plane events, or related route flaps?
- **Routing/ECMP:** which branch the flow takes; route changes, tunnel status, and return direction.
- **Firewall/ACL logs:** are ICMP replies filtered or service TCP/UDP filtered; record exact source/destination/port.

Illustrative **read-only status commands** on some Cisco IOS/IOS-XE devices include:

~~~text
show interfaces
show logging
show policy-map control-plane
show processes cpu
~~~

Command names, availability, and CoPP structures vary by model/OS; lacking CoPP output does not prove ICMP limits are absent. If a device does not expose counters, document that visibility limit. **Never alter policers, disable CoPP, or clear counters in production just to make traceroute look cleaner.**

### Step 6 — Capture Only When Needed to Discriminate

On an authorized Linux host, for example:

~~~bash
# Confirm the real interface first; capture only relevant packets in bounded count
sudo tcpdump -ni eth0 -c 100 'icmp or (tcp and port 443)'
~~~

Inspect ICMP Echo Request/Reply, Time Exceeded, destination unreachable, and TCP SYN/SYN-ACK/retransmissions. At the **source** capture point, missing ICMP Time Exceeded only proves **the source did not observe replies**; it does not prove the router failed to emit them. Determining whether they left the router or dropped on the return path requires logs/captures near the router or intermediate devices, with synchronized clocks.

When measuring on hosts with VPN, NAT, containers, or offloading, packets captured per interface may already be transformed; note interface, timestamp, direction, and filter. Captures can contain sensitive data, so gather the minimum necessary and safeguard files per procedure.

## 9. Five Fully Reasoned Analysis Cases

### Case A — Middle Hop Shows 85% Loss While API Is Normal

**Context:** monitoring runs 60 `mtr` cycles to a service host; hop 5 shows 85% loss, hop 6 and target show 0%. `curl` from the same source returns HTTP 200 with steady connect latency.

**Reasoning:**

1. Hop 5's loss measures **ICMP Time Exceeded replies emitted by hop 5**, not direct forwarding across hop 5.
2. Higher-TTL probes still reach hop 6 and the target, supporting normal forwarding through hop 5.
3. If CoPP drop counters for Time Exceeded rise in the same window, the rate-limit hypothesis strengthens further.
4. No route/firewall changes are warranted when user impact and data-plane anomalies are absent.

**Valid report:** "Hop 5 replies to ICMP incompletely, consistent with rate-limiting/low priority; target and HTTPS showed zero loss in this measurement. No forwarding fault proven."

### Case B — Hop 4 RTT Spikes to 700 ms While Target RTT Is 18 ms

**Context:** hop 4 RTT varies from 20–700 ms. Hop 5 stays steady at 14 ms, target at 18 ms, with zero application timeouts.

**Reasoning:** hop 4 may take longer to process **its own ICMP reply**, or its ICMP reply returns via another path. Hop 4's RTT is **not** a mandatory surcharge on transit packets headed to the target. Inspect policy/CPU/logs only if users have matching symptoms; do not claim "hop 4 congestion" solely from the worst RTT value.

### Case C — Loss Persists Through Target and TCP Retransmissions Rise

**Context:** for 15 minutes, the target drops 10% of ICMP replies; TCP transfers also see retransmissions and lower throughput. Multiple hops past a boundary show loss in the same window.

**Reasoning:**

1. There is evidence of **end-to-end service degradation**, so do not dismiss everything as ICMP rate-limiting.
2. Define the exact flow: source/dest IP, port, VPN, and forward/return directions.
3. Check drops/counters and logs on both sides of the suspect boundary; capture TCP retransmissions on client/server where authorized.
4. If a router on one ECMP branch shows rising queue drops and the service flow uses that branch, congestion is strongly supported.

**Limitation:** you cannot declare the fault sits exactly at hop 3 merely because "hop 3 first showed loss." ICMP TTL probes and TCP flows can take different paths, and ICMP replies have their own return paths.

### Case D — Ping to Router Times Out, Ping Through Router to Target Works

**Context:** pinging router R's interface IP receives no reply. Pinging a server behind router R has 0% loss; TCP/443 to the server works.

**Reasoning:** the router may block Echo Requests addressed to itself or rate-limit Echo Replies. This is **different** from forwarding packets through R. If design requires the router to answer monitoring pings, inspect control-plane policy and monitoring source IPs, rather than treating it as a LAN forwarding failure.

### Case E — Blocking ICMP Packet Too Big Hangs HTTPS on Large Payloads

**Context:** small pings and traceroute work; small HTTPS payloads succeed, yet large transfers over VPN hang.

**Collectable evidence:** captures show large TCP transfers needing MTU adjustment, while ICMPv6 Packet Too Big or IPv4 fragmentation needed fails to reach the source as expected; an intermediate device blocks ICMP errors.

**Reasoning:** "ICMP is unimportant for data" is a misconception. ICMP **Time Exceeded** and **Echo Reply** may be capped to protect CPU, whereas **Packet Too Big/Fragmentation Needed** messages are required by PMTUD. Identify exact **ICMP types/codes** before proposing policy rules; never disable all ICMP to block ping.

**Next tests:** monitor MTU/PMTUD, inspect exact rules and counters, compare VPN vs. non-VPN paths, and coordinate controlled policy updates with the network team.

## 10. Common Interpretation Mistakes

| Hasty Conclusion | Why It Is Incorrect | Better Mindset |
| --- | --- | --- |
| "Hop 3 loses 70%, so 70% of TCP drops there." | Only measures ICMP replies from hop 3 | Check target loss, TCP app behavior, forwarding counters |
| "Cannot ping router so it isn't routing." | Echo Replies to the router follow control-plane policy | Test transit traffic through the router to a target |
| "Hop 4 RTT 300 ms, hop 5 RTT 20 ms is impossible." | Each hop has its own reply generation and return path | Hop RTTs do not sum linearly; check target RTT |
| "Asterisks in traceroute definitely mean a broken link." | Router may suppress Time Exceeded | Check downstream hops and target results |
| "`mtr -T` removes all ICMP pitfalls." | TTL-expired hops still reply with ICMP Time Exceeded | Interpret middle hops carefully; cross-check app |
| "Faster ping is more accurate." | Can trigger rate-limits and add load | Use moderate sample counts, steady pacing, authorized scope |
| "ICMP is useless traffic; block it all for safety." | PMTUD and IP error handling depend on ICMP | Classify message type/code and set granular policy |
| "MTR shows loss at hop X, so the link after X is broken." | ECMP, return path, and CoPP skew hop placement | Probe/log both sides of boundary and compare real flow |
| "TCP connects so the app is healthy." | TLS/HTTP/DB can still fail | Test exact URL, status, TTFB, and logs |
| "High router CPU definitely causes ICMP loss." | Correlation is not causation; many factors raise CPU | Check control-plane counters, timing, end-to-end tests |
| "Loss at target is always intermediate infra." | Target may also cap Echo or return path may fail | Compare TCP/UDP service, target logs, two-way routes |
| "One 0/20 loss run proves zero packet loss." | Short window has statistical variance and load swings | Measure during issue reproduction with adequate samples and controls |

## 11. Practice Analyzing Metrics and Designing Tests

### Exercise 1 — Which Hop Needs Investigation First?

Given hypothetical report:

~~~text
Hop                Loss%     Avg RTT    Snt
1  LAN gateway       0%       1 ms       40
2  ISP edge         65%      80 ms       40
3  ISP core          0%       9 ms       40
4  App server        0%      13 ms       40
HTTPS /health     100% HTTP 200, TCP connect stable
~~~

**Question:** Can you claim the ISP edge drops 65% of traffic? What extra evidence is needed?

**Hint:** no. Hop 2 appears to limit or deprioritize ICMP replies. Check downstream hops and target concurrently (here stable), test real TCP/HTTPS, and inspect CoPP/interface counters if needed. Do not change routes based solely on hop 2's row.

### Exercise 2 — Loss Continuing to the Target

Hypothetical table:

~~~text
Hop                Loss%     Snt
1  LAN gateway       0%       50
2  Router A          0%       50
3  Router B         16%       50
4  Router C         14%       50
5  Server           14%       50
TCP/443: timeout rate rises in the same window; application affected.
~~~

**Question:** Write one **conditional** hypothesis, two next measurements, and one thing you still cannot conclude.

**Hint:** hypothesis: end-to-end degradation occurs along a segment/direction between source and server, possibly near the boundary past Router A. Next: compare two-ended TCP captures/flows, inspect interface/queue/CoPP drops and flow route/ECMP; test from a control source. You cannot yet state "Router B is broken" simply because loss first appeared on its line.

### Exercise 3 — Why Does Router Show 400 ms While Target Shows 17 ms?

**Data:** pinging an intermediate router's IP gives p95 400 ms; traceroute to the target server shows ~17 ms RTT; HTTP TTFB is 60 ms.

**Question:** Explain at least three plausible reasons.

**Hint:** low priority/queueing for control-plane Echo Replies; router's return path differs from the server's return path; ICMP rate-limiting or CPU scheduling; samples taken at different times. Never sum per-hop RTTs as independent segments.

### Exercise 4 — ICMP Rate Limit or True CoPP?

On an authorized test device:

~~~text
CoPP class ICMP exception:
  matched: 1250 packets
  conform: 400 packets
  drop: 850 packets
In the same window:
  router hop RTT/loss looks bad, server TCP/443 has no errors.
~~~

**Question:** what has direct evidence, and what still needs checking?

**Hint:** CoPP stats show control-plane policy dropped packets in that class; if class definition and timing match the probes, that strongly explains missing ICMP replies. Still check all traffic covered by that class, data-plane counters, and the scope of HTTPS success; never claim CoPP explains every user complaint.

### Exercise 5 — Designing a Non-Overloading Lab/Field Plan

You are asked to "run mtr to prove the ISP drops packets." Write a safe plan covering:

1. Record source IP, destination IP, protocol/port, VPN/proxy, timestamp, and symptoms.
2. Run a small ping set to the **final target** plus real TCP/HTTPS tests.
3. Run mtr for a few dozen cycles at ~1 probe/second, saving sent/received counts per hop.
4. Compare middle hops with downstream hops and the target; if the target suppresses ICMP, rely on TCP/HTTPS.
5. If end-to-end impact appears, inspect boundary counters/logs/captures rather than automatically raising ICMP frequency.
6. Document two competing hypotheses and a test that distinguishes them.

**Pass criteria:** the plan avoids unreasonable load, avoids confusing ICMP reply loss with forwarding loss, and produces handoff-ready evidence.

## 12. ICMP and Path Diagnostic Report Template

~~~text
Incident ID, symptoms, affected users/scope:
Measurement source (device, IP/interface, LAN/VPN/proxy):
Target (hostname, A/AAAA IP, protocol, port):
Time window, timezone, system load during test:
Ping conditions: count, interval, timeout, payload:
Traceroute/mtr conditions: ICMP/UDP/TCP probe, port, count, interval:
Responding hops and non-responding hops:
Sent/received probes, Loss%, RTT per hop:
End-to-end loss/RTT at target and confidence level:
TCP connect, TLS/HTTP/TTFB, or application metrics:
Forward and return path (if known), ECMP/VPN/VRF:
Verified CoPP/rate-limit/filter policies (if available):
CPU/router interface/queue/CRC/drops counters and timestamps:
Firewall flows, router logs, capture points, ICMP type/code:
Concurrent control tests and same source/target comparisons:
Verified observations:
Primary hypothesis and supporting evidence:
Alternative hypotheses and unproven items:
Next discriminating test and owner:
Approved changes (if any), re-verification, and residual impact:
~~~

The report must clearly separate **missing ICMP from an intermediate hop**, **missing ICMP from the target host**, and **user-facing TCP/HTTP errors**. All three can coincide yet are not equivalent.

## 13. Key Takeaways and Decision Rules

- **A router forwarding user packets** and **a router generating ICMP replies** are two distinct paths that may carry different protections and priorities.
- **Loss/RTT at a single `traceroute` or `mtr` hop** mainly describes probe replies from that hop. When subsequent hops and the destination remain healthy, **you cannot immediately blame** the middle hop for forwarding loss.
- **CoPP, rate limits, CPU scheduling, ACL/ICMP filtering, return paths, and ECMP** can all make traceroute look bad without hurting applications; verify against timestamped logs/counters.
- **Not all ICMP can be blocked safely**: Time Exceeded, Echo, and Packet Too Big serve distinct functions; filtering PMTUD messages breaks real services.
- To decide whether network remediation is needed, prioritize **end-to-end evidence from DNS/IP/TCP/TLS/HTTP and users**, then use traceroute to isolate boundaries. Never "fix" a hop by altering routes, disabling CoPP, or sending faster pings without grounds.

Good troubleshooting **measures what users actually experience, treats ICMP replies as supporting signals, respects the limits of those signals, and seeks independent evidence before concluding**.
