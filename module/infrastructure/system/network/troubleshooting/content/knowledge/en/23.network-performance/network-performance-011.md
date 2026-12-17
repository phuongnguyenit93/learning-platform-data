# Comparing Local, Inter-Region, and Internet Paths Under Consistent Measurement Conditions

An enterprise runs services in a local network, a data center in another region, and an endpoint accessed over the Internet. Operations measures RTT as 1 ms locally, 38 ms inter-region, and 85 ms over the Internet, then concludes: "The Internet has a problem because it is 85× slower than the LAN." That conclusion is **unfounded** without specifying **what was measured, from where to where, when, and by what method**. Internet paths are typically longer with more hops and carriers; higher RTT **does not automatically prove an incident**. Conversely, an inter-region circuit with steady mean RTT can still suffer timeouts from burst packet loss, large p99 spikes, or upload-direction bandwidth limits.

This lesson belongs to the **Network Performance** chapter of the `NETWORK_TROUBLESHOOTING` module. We design repeatable measurements to compare **LAN/local, inter-region/inter-site, and Internet** paths, using results to isolate DNS, IP, routing, TCP, TLS, and HTTP issues. The goal is separating **inherent baseline differences of each path** from **abnormal degradation relative to a valid baseline**, rather than changing MTU, firewalls, routes, or timeouts based on a single `ping`.

## 1. Learning Outcomes

After this lesson, you will be able to:

- Accurately scope **local, inter-region, and Internet paths**, including traversal across VPNs, cloud backbones, private circuits, CDNs, or proxies.
- Build a controlled comparison matrix: **measurement source, target, address family, direction, path, protocol, payload, sample count, schedule, and background load**.
- Compute and interpret **RTT p50/p95/p99, packet loss, jitter/delay variation, throughput, TCP goodput, HTTP TTFB, and total transaction time** with explicit units and denominators.
- Use `ip route`, `ping`, `mtr`/`traceroute`, `tracepath`, `ss`, `iperf3`, `curl`, and `tcpdump` within authorized scope for multi-layer diagnosis.
- Properly compare **single-stream vs. multi-stream TCP**, forward vs. reverse directions, **BDP, RTT, congestion control, MTU/PMTUD, NAT, TCP receive windows, and endpoint CPU**.
- Separate **true network bottlenecks** from DNS differences, TLS termination, CDN edges, HTTP backends, endpoint sizing, ISP routing, and measurement tool artifacts.
- Design tests with **multiple rounds, interleaved ordering, calibrated timestamps, and eliminated confounders**, stating scoped conclusions and post-remediation verification plans.

## 2. First Define What "Three Paths" Mean

Words like "local", "inter-region", and "Internet" describe **high-level connectivity types**, not fixed packet routes.

| Path Group | Typical Examples | Points Creating Differences | Never Assume by Default |
| --- | --- | --- | --- |
| **Local (LAN/on-prem/same zone)** | Client and server in same site or single VPC/zone | VLANs, switches, internal firewalls, virtual switches, overlays, host CPU | Not every "private" path is sub-1 ms |
| **Inter-region / inter-site** | Site A to Site B via MPLS, leased line, SD-WAN, cloud backbone, or VPN | Distance, peering, tunnels, routes, QoS, shaping, gateway appliances, stateful failover | "Private backbones" are not faster than the Internet at all times |
| **Internet** | Client to public API/VIP via ISPs and multiple ASes | BGP routing, peering, CDNs, congestion, traffic engineering, NAT/CGNAT, ISP policies | Public endpoints are not always farther; CDNs may sit closer to clients |

"Inter-region" may traverse **dedicated private lines** or encrypted public Internet tunnels. "Internet" may hit a CDN edge only a few hops from the client. Without knowing which routers/VPNs/ISPs a flow crosses, path labels remain **hypotheses**, not real topology maps.

### 2.1. Three Comparisons, Three Different Questions

1. **Comparing user experience:** Real clients execute **the exact same business operation** against three deployment regions. Results reflect **network + backend + CDN/proxy + data**, never pure wire performance.
2. **Comparing data-path capability:** Authorized test endpoints with matched hardware/resource sizing running identical protocols and payloads, isolating RTT/loss/throughput. Still log VPN overhead, routes, CPU/NICs, and shaping.
3. **Comparing one system over two routes:** Same source and **same destination**, tested across private vs. public routes supported by the org. This cleanly isolates **routing differences**, though public vs. private paths may alter IPs, NAT, proxies, or termination points.

Never lump all three goals into one table and declare "Path A is fastest" when **different variables were measured**.

### 2.2. Measurement Boundary Diagram

~~~mermaid
flowchart LR
    C["Test client at Site A<br/>real host/pod"] --> LAN["LAN: local switch/firewall"]
    LAN --> L["Local endpoint<br/>same site/zone"]
    LAN --> P["Private gateway / VPN"]
    P --> R["Region B endpoint<br/>private/backbone"]
    LAN --> I["ISP / Internet / CDN"]
    I --> W["Public endpoint / VIP"]
    R -. "May differ in runtime/backend" .-> W
~~~

When a reverse proxy/LB sits in the path, **client → proxy** and **proxy → backend** are two separate legs to analyze independently. Never measure TCP RTT to a proxy and blame an inter-region router for HTTP TTFB.

## 3. Principles for Consistent, Fair Measurement

A valid comparison holds **controllable conditions constant** while documenting **unavoidable differences**.

| Variable | How to Control in Test Design | Risk If Uncontrolled |
| --- | --- | --- |
| **Measurement source** | Same host/pod/namespace, NIC, VPN, VRF, outbound policy; or identically configured pool | Different source routes, firewalls, CPUs, IPs |
| **Target** | Authorized test endpoints with matched CPU/NIC/server specs; known LB/proxy/region | Weak server caps throughput on a healthy network |
| **DNS/actual IP** | Record hostname, A/AAAA, chosen IP, TTL/cache, CDN POP; pin node if authorized | Tests hit different backends or IP families |
| **Address family** | Compare IPv4 vs. IPv4, IPv6 vs. IPv6; test each family separately | IPv6 paths differ from IPv4; fallback masks failures |
| **Protocol** | Separate ICMP, TCP, UDP/QUIC, HTTPS; identical config per check | Low-priority ICMP misrepresents app TCP |
| **Direction** | Client→server and server→client; upload/download, `iperf3 -R` | Asymmetric shaping, routing, and congestion |
| **Payload** | Identical packet sizes, connection counts, bodies, TLS configs, compression/caching | Tiny requests cannot compare directly to bulk downloads |
| **Time/background load** | Close windows, interleaved rounds or controlled concurrent tests; note business peaks | Off-peak night vs. busy morning skews results |
| **Sample count/duration** | Equal rounds/probes, warm-ups, timeouts, and observation windows | Short samples destabilize p95/p99 |
| **Clocks** | UTC, NTP/chrony/Windows Time, offset/uncertainty | Misaligns packet drops with logs/thresholds |
| **Tools/versions** | Log `iperf3 -v`, `curl -V`, OS/kernel, and tool policies | Differing algorithms, TLS backends, and flags |
| **Operational caps** | Enforce rate/duration caps, egress cost awareness, test server permissions | Load tests saturate and break production |

**Fairness does not mean every path must hit identical RTT or throughput.** The goal is comparing against each path's **own valid baseline and SLO**, using a **consistent methodology** to detect anomalies.

## 4. Pick KPIs by Question—Never Assume Ping Suffices

| KPI | Unit | Answers | Limitations |
| --- | --- | --- | --- |
| **RTT** | ms | How long for probe round trip? | Includes both ways; may differ from TCP RTT via ICMP handling |
| **p50/p95/p99 RTT** | ms | Typical latency and high-end tail? | Few samples make p99 noisy |
| **Packet loss** | lost / total probes, % | How many probes missed reply timeout? | ICMP rate limit/filtering ≠ data-path loss |
| **Jitter / delay variation** | ms | How much does packet delay fluctuate? | Multiple definitions; state formula/tool |
| **TCP throughput/goodput** | Mb/s, MiB/s | How much data moves over time? | Depends on TCP windows, CPU, RTT, server, `#streams` |
| **UDP throughput/loss/jitter** | Mb/s, %, ms | Does a capped UDP rate arrive intact and steady? | Depends on send rate, receiver socket buffers, non-TCP path |
| **DNS lookup time** | ms | How long did DNS take for this run? | Caching/CDN/resolver choice shifts results |
| **TCP connect time** | ms | Time to establish TCP to connected peer? | Proxies/reuse/Happy Eyeballs affect timings |
| **TLS handshake time** | ms | Extra time spent completing TLS? | Version, session resumption, cert chain, CPU, RTT |
| **HTTP TTFB** | ms | Wait until first response byte? | Combines network and server/proxy work |
| **HTTP total / app latency** | ms | When did full transaction finish? | Payload, caching, DB/backend, streaming |
| **Error / success rate** | % of transactions | Is service completing reliably? | Cached HTTP 200 proves nothing about origin path |

For "slow API" incidents, separate at least **DNS → TCP → TLS → request → first byte → body download**. Fast TCP connect with high TTFB points to backend; clean TTFB with slow download points to throughput, receive windows, packet loss, rate limits, or large bodies.

### 4.1. Illustrative SLO Targets

~~~text
Local:         RTT p95 <= 3 ms, TCP connect success >= 99.9%
Inter-region:  RTT p95 <= 60 ms, request p95 <= 250 ms
Internet:      HTTPS p95 <= 800 ms, HTTP success >= 99.5%
~~~

These are **purely illustrative numbers** to show how targets differ; they are not universal network standards. Real SLOs depend on geography, ISPs, services, payloads, routes, and error budgets. Never flag `RTT 90 ms` as an outage just by measuring it against a LAN threshold.

## 5. Baselines: "Normal" Requires Context

A useful baseline records both **distributions** and **conditions**, e.g., "IPv6 RTT p50/p95/p99 from site A pods to region B VIP during business hours, weekdays, over the active private route".

Never take a 02:00 ping number as the benchmark for 10:00 peak hours:

- Routing shifts during the day via failover/traffic engineering.
- Autoscaling changes endpoints; LBs pick different zones or backends.
- VPN/SD-WAN fails over when packet loss crosses thresholds.
- CDN caching/POPs shift via DNS/Anycast.
- Inter-region circuits face shaping and peak-hour contention.
- Test server CPU/GC/IO fluctuates continuously.

Record at least: **source, destination, IP family, interface/VRF, path/POP, tool, protocol, `#streams`, payload, duration, UTC window, background load, and config version**.

### 5.1. Baseline Confidence Levels

| Data Volume | How It Can Be Used |
| --- | --- |
| 3 successful pings | Basic reachability check; **cannot** evaluate p99/loss reliably |
| 30 pings | Rough p50 and obvious anomalies; **p99 is very crude** |
| 300–1,000 pings across windows | Better for p95 and loss trends; still check autocorrelation |
| Thousands of samples across days/hours | Captures tails, peak hours, and anomalous days if sampled cleanly |
| Real app telemetry with request IDs | Valuable for SLOs, yet includes backend/cache/traffic-mix confounders |

**0/100 lost packets** does not prove true packet loss is zero; it is a **sample estimate with uncertainty**. At n=30, p99 is basically the single largest sample. When consecutive samples correlate (burst loss), "1,000 pings" does not carry the statistical weight of 1,000 independent trials.

## 6. Three-Path Experimental Matrix

Assume an organization authorizes three test endpoints:

- **LAN-LAB:** `10.20.1.40`, same site as client.
- **REGION-B-LAB:** `10.60.20.40`, in Region/Site B via private backbone.
- **PUBLIC-LAB:** `198.51.100.40`, org-managed public test endpoint via ISP.

`198.51.100.40` sits in **TEST-NET for documentation only**, not a live Internet IP. Replace addresses with authorized real targets.

| Test Dimension | Local | Inter-Region | Internet |
| --- | --- | --- | --- |
| Probe RTT | 300–1,000 probes from **same client** | Same probe type, interval/timeout | Same settings, note ICMP policy |
| TCP connect | Same service/lab port | Same port, IP family, and method | Same port; log proxy/CDN/ISP |
| TCP data | `iperf3` 1 stream, 30 s + warm-up | 1 stream, 30 s + warm-up | 1 stream only if public server is **org-operated** |
| Reverse direction | `iperf3 -R` or equivalent download test | Same method | Same method, control egress costs |
| Multi-stream | `-P 4` as **supplementary** check, kept separate from 1-stream baseline | Same | Same if approved |
| UDP | Low/capped target load, e.g., 5 Mb/s | Same load, measure loss/jitter | Only if endpoint and policy permit |
| HTTPS | Identical path, body, auth/cache state, TLS verify | Same | Same; log CDN edge |
| Network telemetry | NIC/queue/router/firewall counters | Add VPN/tunnel/backbone | Add ISP/peering/CDN telemetry if available |

**Unavoidable limitation:** three endpoints in three places **are not one identical physical machine**. Even with matching VM sizes, shared CPU tenancy, disk, TLS termination, and local server congestion differ. Never label every gap "pure network difference". To isolate path-specific causes cleanly, supplement with tests hitting **one single endpoint via two routes** if topology permits.

### 6.1. Interleave Runs Instead of Always Running A → B → C

Running **LAN then Inter-region then Internet** sequentially over 45 minutes risks testing the Internet always during busier minutes. Prefer:

~~~text
Round 1: LAN → Region B → Internet
Round 2: Internet → LAN → Region B
Round 3: Region B → Internet → LAN

Keep duration, warm-up, payload, tool, and source identical.
Record UTC start/end timestamps for every run.
Repeat across representative time windows.
~~~

This is **interleaved ordering to reduce time bias**, not full statistical randomization. Running bandwidth tests simultaneously from one client **contends for that client's NIC/ISP uplink**, artificially slowing paths. Choose **sequential interleaved** runs or parallel runs **from independent sources with ample headroom**, depending on the question.

## 7. Verify DNS, IPs, Routes, and Proxies Before Measuring

### 7.1. One URL Can Reach Three Completely Different Entities

Suppose `api.example.test` publishes both `A` and `AAAA`; with the same URL a client may:

- Route IPv4 via NAT44 and IPv6 via a separate path.
- Land on different CDN POPs via geo/DNS policy.
- Use an HTTP proxy in one environment yet connect directly in another.
- Reuse connections / multiplex HTTP/2 so later requests **skip TCP/TLS handshakes**.
- Hit different DNS caches across `dig`, `getent`, browsers, or app resolvers.

Before reporting "Internet API RTT", log **remote IP, address family, hostname/SNI/Host, proxy path, and POP/region** if known. Never compare ICMP RTT to an origin against HTTP latency served by a CDN edge.

~~~bash
# Read-only / basic probes on Linux; substitute authorized hostnames/IPs
getent ahosts api.example.test
dig +time=2 +tries=1 api.example.test A
dig +time=2 +tries=1 api.example.test AAAA

# Inspect chosen route to target, within exact source/namespace
ip -4 route get 10.60.20.40
ip -6 route get 2001:db8:20::40
ip -br address
ip -br link
ip rule show

# If verifying environment proxies (avoid exposing secrets)
env | grep -iE '^(http|https|all|no)_proxy='
~~~

`example.test` and `2001:db8::/32` are **documentation placeholders**; substitute managed targets. `dig` or `getent` may not be installed. A route lookup does not replace actual packet capture; policy routing, firewall marks, VRFs, namespaces, and tunnels can make shell lookups diverge from the application.

### 7.2. Pin Address Families to Prevent Dual-Stack Fallback Masking Errors

~~~bash
# Keep TLS hostname verification intact; test each family separately
curl -4 -v --connect-timeout 5 --max-time 20 \
  https://api.example.test/health

curl -6 -v --connect-timeout 5 --max-time 20 \
  https://api.example.test/health
~~~

`curl -4` passing does not mean "Internet API works" for IPv6-only clients. Conversely, if no AAAA record exists, `curl -6` failing to resolve **is not** proof of firewall packet drops. With an HTTP proxy, `-4/-6` may govern only the proxy connection; inspect proxy logs for the upstream leg.

## 8. Measurement Timing: Clock Sync and Event Timestamps

A common multi-region mistake is correlating **10:20:00** logs at site A with **10:20:00** logs at site B when the hosts sit 850 ms apart or use different timezones.

Collect timing metadata:

~~~bash
# Linux: read-only UTC clock and sync status if available
date -u '+%Y-%m-%dT%H:%M:%S.%NZ'
timedatectl status
chronyc tracking

# Tool and capture logs must record UTC start/end.
# Use existing tools only; never install/alter NTP mid-incident.
~~~

On Windows, read:

~~~powershell
Get-Date -Format o
w32tm /query /status
Get-TimeZone
~~~

**Two distinct types of timing:**

- Probe **RTT** uses a **single sender's clock/timer**, requiring no inter-host clock synchronization for round-trip elapsed time.
- **One-way delay** derived from two hosts' timestamps **strictly requires** synchronization and uncertainty bounds; if clocks drift ±10 ms, a 4 ms delay is **unreliable**.

Record timezone, clock source, offset, uncertainty, and **event time vs. ingestion time** if logs pass through collectors. In `iperf3`, sender and receiver stats may carry slight timing skew; never merge timestamps across unsynced clocks as an exact timeline.

## 9. Measuring RTT and Packet Loss with Ping: Proper Usage

Ping only endpoints **you own or have permission to test**, never arbitrary public IPs. Example:

~~~bash
# LAN, Region B, Internet: illustrative addresses
ping -4 -n -c 30 -i 1 -W 2 10.20.1.40
ping -4 -n -c 30 -i 1 -W 2 10.60.20.40
ping -4 -n -c 30 -i 1 -W 2 198.51.100.40

# IPv6 when both source and destination are authorized
ping -6 -n -c 30 -i 1 -W 2 2001:db8:20::40
~~~

Flags follow common **Linux iputils**: `-c` count, `-i` interval, `-W` reply timeout per version, `-n` skip reverse DNS. Run from **the exact client** and log IP family; if firewalls restrict ICMP or control planes rate-limit replies, **ping RTT/loss does not equal TCP data RTT/loss**.

### 9.1. Interpret Calculations Clearly

If 1,000 Echo Requests yield 996 valid replies within timeout:

\[
\mathrm{Observed\ probe\ loss}
=\frac{1000-996}{1000}\times100\%=0.4\%.
\]

This is the **fraction of probes unanswered within the test timeout and policy**, not certification that "0.4% of TCP packets drop". Pings can hit rate limits, busy ICMP responders, return-path drops, or delays past timeout.

### 9.2. RTT p50/p95/p99

Suppose 1,000 valid RTT samples are collected. Sort ascending and compute quantiles using a **stated rank/interpolation convention**:

- **p50**: ~50% of RTT samples fall at or below this value.
- **p95**: ~95% of RTT samples fall at or below this value.
- **p99**: only ~1% sit higher; especially sensitive to sample count.

Libraries differ in quantile interpolation, causing small p99 variations at low n. **Timed-out probes have no numeric RTT to enter quantiles directly**; when computing quantiles over successful replies, always report **loss rate** alongside. A clean p99 paired with 5% timeouts is still an unacceptable experience.

### 9.3. Compare "Jitter" Properly

"Jitter" has multiple meanings:

1. **RTT standard deviation**: dispersion of RTT samples around the mean.
2. **Consecutive RTT variation**, e.g., `|RTT_i − RTT_(i−1)|`.
3. **Inter-arrival/transit delay variation** per RFC algorithms or tools like `iperf3` UDP; not directly equal to RTT stddev.

Never compare ping `mdev` (RTT dispersion), `iperf3` UDP `jitter`, and `p95 RTT - p50 RTT` as the same metric. Record exact formula, sampling interval, sample count, packet direction, and tool.

## 10. Traceroute, `tracepath`, and `mtr`: Path Hints Without Blaming Individual Hops

~~~bash
# Reference path to authorized endpoint
tracepath -n 10.60.20.40
traceroute -n 10.60.20.40

# Short 30-round MTR report; avoid continuous/high-rate runs on production
mtr -n -r -w -c 30 10.60.20.40

# Probe TCP/443 path if tool mode is supported and authorized
traceroute -T -p 443 -n 198.51.100.40
~~~

Tools may be **missing** or restricted by privileges. `tracepath` typically uses UDP probes and ICMP errors; `traceroute -T` uses TCP SYN probes where supported. **Paths may differ from real TCP/TLS/HTTP** due to protocol/port-based ECMP hashing, NAT, firewalls, VPNs, and load balancers.

### 10.1. Reading "80% Loss at One Hop" Properly

Example:

~~~text
Hop 1   0% loss     RTT 1 ms
Hop 2  80% loss     RTT 3 ms
Hop 3   0% loss     RTT 4 ms
Hop 4   0% loss     RTT 42 ms  (destination)
~~~

**Never conclude hop 2 drops 80% of transit traffic**—it likely **rate-limits ICMP TTL-exceeded replies addressed from itself** while forwarding transit packets normally. If loss appears **from hop 2 onward through the destination** within the same probe mode and window, that warrants investigation—still checking load balancing/return paths, ICMP priorities, and sampling.

### 10.2. Limitations to Document

- Some routers **never reply to TTL exceeded** or rate-limit control-plane replies.
- Hops may hide behind MPLS/tunnels or shift across ECMP paths.
- Return paths from destination to source may differ from forward paths.
- ICMP/UDP/TCP probes may hit different firewall policies than TCP/443 app traffic.
- Per-hop RTT includes **forward probe transit plus that router's control-plane reply time**, not simple incremental link delay over the prior hop.

Never reroute traffic over one red `mtr` row. Use traceroute to **guide where to place captures/telemetry**, then verify with real traffic packets, queue/drop counters, paths, and timestamps.

## 11. Controlled TCP Throughput Measurement with `iperf3`

`iperf3` is a **traffic generator** between client and `iperf3` server. **Never run against unauthorized external/Internet servers**, never open firewall rules or deploy servers outside authorized scope, and never saturate production links. Prefer labs or dedicated test paths with verified CPU/NIC/network headroom.

### 11.1. Conditions for Fair TCP Comparisons

- Match `iperf3` versions where possible; log both client and server versions.
- Size test servers comparably; avoid noisy-neighbor VM throttling.
- Run **one TCP stream** first, keeping duration and omit/warm-up periods identical.
- Match address family, DSCP/QoS if used, port, and direction.
- Repeat multiple rounds, **interleaving order** and logging UTC.
- Collect CPU/NIC errors, TCP retransmits, TCP `cwnd`/window, and routes concurrently.
- Never compare 4-stream LAN against 1-stream Internet and declare the Internet 4× worse.

### 11.2. Illustrative Lab Commands

On an org-managed test server per lab procedure:

~~~bash
# On lab server, only when authorized to listen on TCP/5201
iperf3 -s -p 5201
~~~

From the same client:

~~~bash
# Single TCP stream client → server; 30 s total, omit initial 5 s from stats
iperf3 -c 10.60.20.40 -p 5201 -t 30 -O 5 -P 1

# Same endpoint pair, server → client direction
iperf3 -c 10.60.20.40 -p 5201 -t 30 -O 5 -P 1 -R

# Supplementary multi-stream check; keep separate from 1-stream baseline
iperf3 -c 10.60.20.40 -p 5201 -t 30 -O 5 -P 4

# Pin address family when endpoint publishes both A and AAAA
iperf3 -4 -c 10.60.20.40 -p 5201 -t 30 -O 5 -P 1
~~~

`-R` is **reverse mode**: server transmits data to client (not a "round-trip" measurement). `-P 4` opens **four parallel streams**; higher aggregate shows a single stream faced window/congestion/CPU/hash limits, **not** that the network got "fixed". `-O 5` omits initial seconds from **summary stats** per `iperf3` design; always log total duration and omitted seconds.

### 11.3. Reading `iperf3` Output

Hypothetical output:

~~~text
TCP client → region B, one stream, 30s, omit 5s
[SUM/stream] receiver rate ~ 220 Mbits/sec
sender reported 225 Mbits/sec
Retr (sender, if reported) = 8
~~~

- **Sender rate** and **receiver rate** can diverge due to buffers, time windows, or measurement mechanics—especially on short tests or abrupt resets.
- **`Retr`** in `iperf3` TCP output counts reported TCP retransmissions on supporting platforms/directions; it is not a direct packet-loss percentage.
- **220 Mb/s** is synthetic TCP test throughput under that endpoint/path/protocol setup—not exact link capacity or an HTTPS SLO.
- Plain TCP `iperf3` tests neither TLS crypto/compression, DB latency, HTTP/2 reuse, nor application responses.

**Never run `iperf3 -P 32` as a "speedtest" and promise production apps will hit that speed.** High stream counts induce congestion, starve peer traffic, and misrepresent single-connection HTTP requests.

## 12. UDP Tests: Separating Send Pacing, Packet Loss, and Delay Variation

In UDP mode, tools **actively transmit at a target bitrate**. Sending 10 Mb/s and seeing "10 Mb/s received" proves only that the path carried that test load under those conditions—it **does not find max path capacity**.

~~~bash
# Authorized lab server only, capped at 5 Mb/s target send rate
iperf3 -u -c 10.60.20.40 -p 5201 -b 5M -t 30 -O 5

# Server → client (reverse UDP), with endpoint authorization
iperf3 -u -c 10.60.20.40 -p 5201 -b 5M -t 30 -O 5 -R
~~~

Reported metrics typically include datagrams/loss, tool-estimated jitter, bitrate, and out-of-order if supported.

### 12.1. Interpreting UDP Output Properly

~~~text
Target bitrate: 5 Mb/s
Datagrams sent (hypothetical): 12,000
Datagrams received as reported: 11,952
Reported lost: 48
Observed loss: 48 / 12,000 × 100 = 0.4%
Jitter reported: 2.6 ms
~~~

**This measures datagram loss for that specific 5 Mb/s UDP test, window, and payload.** It does not automatically represent QUIC/voice/other apps because packet sizes, pacing, congestion control, receiver socket buffers, NAT timeouts, and queues differ. If the receiver saturates CPU or socket buffers, reported loss climbs **even when the network path has ample capacity**.

### 12.2. UDP Jitter Differs from RTT `mdev`

Never compare `iperf3 jitter=2.6 ms` directly with `ping mdev=2.6 ms` to conclude "both paths have identical jitter". Sampling formulas, directions, packet sizes, bitrates, and paths differ. When comparing UDP across three paths, match **bitrate, datagram length, duration, direction, and source/destination load**.

### 12.3. Avoid Overloading Beyond Target Scope

A UDP bitrate exceeding capacity creates drops/latency and disrupts peer services. Start low, step up **only in approved test environments**, stop on first impact, and record thresholds. On Internet/cloud paths, account for **egress billing**—pushing 1 Gb/s for minutes incurs serious cost and blast radius.

## 13. HTTPS Applications: Measuring DNS, TCP, TLS, TTFB, and Total Separately

Real user impact cannot be judged by `iperf3` alone. Use `curl` to log timing milestones for the exact HTTPS transaction:

~~~bash
# Authorized HTTPS endpoints only
curl -sS -o /dev/null \
  --connect-timeout 5 --max-time 20 \
  -w 'remote=%{remote_ip} dns=%{time_namelookup}s tcp=%{time_connect}s tls=%{time_appconnect}s first=%{time_starttransfer}s total=%{time_total}s code=%{http_code} verify=%{ssl_verify_result}\n' \
  https://api.example.test/health

# Test each IP family separately with identical URL/SNI
curl -4 -sS -o /dev/null -w 'remote=%{remote_ip} total=%{time_total}s code=%{http_code}\n' \
  https://api.example.test/health
curl -6 -sS -o /dev/null -w 'remote=%{remote_ip} total=%{time_total}s code=%{http_code}\n' \
  https://api.example.test/health
~~~

**`time_*` fields are cumulative elapsed times from transfer start per `curl` definitions**, not independent additive segments. Summary:

| Curl Field | General Meaning |
| --- | --- |
| `time_namelookup` | Completion timestamp of name resolution for this transfer |
| `time_connect` | Completion timestamp of TCP connect to connected peer |
| `time_appconnect` | Completion timestamp of TLS/SSL handshake if used |
| `time_starttransfer` | Timestamp first response byte starts arriving; includes server wait |
| `time_total` | Total transfer duration |
| `remote_ip` | Peer IP reported by curl; may be a proxy if configured |
| `http_code` | HTTP response status; 200 does not validate all business logic |
| `ssl_verify_result` | TLS certificate verification outcome per curl backend |

To estimate phase durations **within one transfer**, take differences:

\[
\mathrm{TCP\ phase}\approx t_\mathrm{connect}-t_\mathrm{namelookup},
\]
\[
\mathrm{TLS\ phase}\approx t_\mathrm{appconnect}-t_\mathrm{connect},
\]
\[
\mathrm{Waiting\ after\ TLS\ to\ first\ byte}
\approx t_\mathrm{starttransfer}-t_\mathrm{appconnect}.
\]

**Caveats:** connection reuse, HTTP proxies, redirects, H2 multiplexing, session resumption, DNS caching, QUIC/HTTP3, TLS backends, and request-body uploads alter phase meanings. Initial and subsequent runs may hit **different cache or connection states**. Never label `time_starttransfer - time_appconnect` purely "server processing time" when request upload and proxy transit sit inside it.

### 13.1. Keep Payload and Cache Conditions Equal

To compare endpoints/tiers fairly:

- Log method, path, headers, auth scope, content type, and response size.
- For cacheable/CDN GETs, record **cache hit/miss** or test a stable diagnostic endpoint per procedure.
- Never paste sensitive tokens into reports or PCAPs.
- Never append random cache-busting query strings unless **explicitly designed** into the test and documented.
- Separate tiny latency requests from large bulk downloads.

A fast 100-byte health check proves nothing about Internet bandwidth for 100 MB downloads; likewise, a bulk download cannot evaluate a 50 ms p99 RPC SLO.

## 14. TCP and Bandwidth-Delay Product: Long Paths Are Not Automatically "Bad"

Higher-RTT paths require more bytes "in flight" simultaneously. **Bandwidth-Delay Product (BDP)**:

\[
\mathrm{BDP\ (bytes)}
=\frac{\mathrm{Target\ bandwidth\ (bit/s)}\times\mathrm{RTT\ (s)}}{8}.
\]

For instance, sustaining **200 Mb/s** inter-region at **80 ms = 0.08 s RTT**:

\[
\mathrm{BDP}
=\frac{200\,000\,000\times0.08}{8}
=2\,000\,000\ \mathrm{bytes}
\approx1.91\ \mathrm{MiB}.
\]

This indicates ~**2 MB of in-flight data** is needed to hold 200 Mb/s ideally; it **does not** mean hardcoding a 2 MB TCP receive buffer automatically delivers 200 Mb/s. TCP `cwnd`, `rwnd` (including scaling), autotuning, packet loss, pacing, NIC/CPU, policy shaping, and endpoint performance all govern reality.

### 14.1. Why Do Single Streams Differ from Multiple Streams?

- Over long RTTs, one TCP stream can be capped by window, congestion control, or loss recovery.
- `iperf3 -P 4` opens four TCP connections, raising aggregate inflight or leveraging ECMP flow hashing.
- If multi-stream jumps from 80 Mb/s to 220 Mb/s, that **signals** a single stream hit a limit under test conditions; it **does not identify** network bottleneck vs. window/CPU config.
- HTTP/2 apps multiplex streams onto **one TCP connection**, behaving differently from four separate TCP connections.
- QUIC congestion control and UDP paths differ from TCP; never apply TCP BDP mechanically to QUIC.

### 14.2. Checking Windows/Retransmissions When Throughput Lags

~~~bash
# Inspect current endpoint TCP sockets; may show rtt/cwnd/mss/pmtu/retrans
ss -ti

# Read-only interface counters and link MTU
ip -s link show dev eth0
ip -d link show dev eth0
~~~

If sender is receive-window limited, inspect **advertised window/window scaling, app receive rate, and socket buffers**; if retransmissions climb, separate packet loss, reordering, PMTU black holes, queue drops, and capture artifacts. Never adjust production TCP buffers/MTU from one BDP calculation.

## 15. Confounding Variables That Skew Path Comparisons

### 15.1. Network and Endpoint Variables

| Confounder | Symptom | How to Distinguish |
| --- | --- | --- |
| **Mismatched server sizing** | Region B `iperf` slow despite clean RTT | Compare CPU, NIC, VM tier, noisy neighbors, server app |
| **NAT/CGNAT/Firewall** | New TCP connections fail under load | Conntrack counts, state timeouts, SNAT ports, rule logs |
| **VPN/IPsec/WireGuard** | Low goodput, high gateway CPU | Tunnel overhead, crypto CPU, outer/inner MTU, counters |
| **MTU/PMTUD** | Small packets pass, large TLS/bodies hang | ICMP Frag Needed/PTB, DF/size, two-sided packet traces |
| **QoS/shaping** | Rate plateaus at 20 Mb/s on 1 Gb/s link | Policy, token buckets, queue counters, class tests |
| **ECMP/BGP route shifts** | RTT/loss fluctuates by flow/source | Repeated traces, flow hashing, path telemetry |
| **CDN/cache/proxy** | Internet HTTP oddly fast, distant origin slow | Cache status, POP, remote IP, origin/app logs |
| **Dual-stack selection** | IPv4 healthy, IPv6 fails with browser fallback | `curl -4/-6`, IP family, RA/ND/routes/PTB |
| **Endpoint GC/CPU/disk** | High TTFB yet steady TCP RTT | Server APM/CPU/GC/IO, request IDs |
| **TSO/GSO/GRO capture** | Packets > MTU or odd packet counts | Post-segmentation/peer capture, `ethtool` features |
| **Clock skew** | Gateway logs drops after client saw replies | UTC sync/offset/uncertainty; avoid bogus OWD |
| **Restricted probes** | Ping shows 40% loss yet TCP stays healthy | Router ICMP rate limits, end-to-end data probes |

### 15.2. The Upload/Download Reversal Trap

Client→Region B and Server→Client need not share identical capability: ISP upload shaping, asymmetric routing, NAT/ACL state, cloud egress rules, and TCP receiver differences apply. If upload hits 180 Mb/s yet download hits 45 Mb/s:

- **Never** say the path "lost 75% capacity" when comparing opposing senders.
- Inspect `iperf3 -R`, sender/receiver CPU, NICs, RTT/retrans, and return paths.
- Check proxy/CDN/TLS differences between upload and download.
- If the return route crosses another firewall, stateful inspection may drop one way.

### 15.3. Throughput Tests Can Corrupt Concurrent HTTP Results

Running saturating `iperf3` while measuring HTTP p99 **creates congestion**. If your goal is "measure p99 under load X", that has value **when load X is defined and approved**; if your goal is "idle baseline", it is contamination to eliminate. Never treat a traffic generator as harmless.

## 16. Placing Packet Captures at Boundaries When Metrics Conflict

When endpoint tools disagree, run bounded, scoped packet captures:

~~~bash
# TCP to test endpoint in short window, capped packets/snaplen
sudo tcpdump -i eth0 -nn -tttt -vvv -s 160 -c 300 \
  'tcp and host 10.60.20.40 and port 5201'

# ICMP/ICMPv6 errors for PMTUD/path checks (do not filter solely on target IP)
sudo tcpdump -i eth0 -nn -tttt -vvv -s 192 -c 150 \
  'icmp or icmp6'
~~~

On SNAT/tunnel gateways:

- Capture **LAN ingress** pre-NAT and **WAN egress** post-NAT using exact private↔public mappings.
- Capture **inner IP packets** and **outer encapsulated packets** if suspecting VPN MTU.
- Sync clocks or record offsets before aligning two sensors.
- Log capture filter, interface, direction, snaplen, and **dropped by capture** counts.
- Host TX with TSO/GSO/checksum offload shows oversized packets or bad checksums **pre-NIC**; do not infer wire jumbo frames or corruption.
- Reverse proxies create **two TCP streams** with independent sequence numbers; never match across them by port alone.

### 16.1. Matrix to Prove Where Packets Disappeared

| Client TX | Gateway Ingress | Gateway Egress | Server RX | Diagnostic Direction |
| --- | --- | --- | --- | --- |
| SYN present | Missing | Missing | Missing | Client routing, L2, local firewall, or wrong capture |
| SYN present | SYN present | Missing | Missing | Gateway ACL/NAT/routing/conntrack or capture hook |
| SYN present | SYN present | SYN present | Missing | WAN/upstream/ISP/routing/server policy |
| SYN present | SYN present | SYN present | SYN present | Inspect return SYN/ACK, listener, app |
| TCP established, large data repeats | Data present | Missing post-tunnel | Missing | PMTU/ICMP PTB, queue/policy, or capture/offload |

**Not seeing a packet ≠ dropped packet** if filters, SPAN oversubscription, SNAT, or alternate routes apply. Correlate with **device counters/logs** to prove drops.

## 17. From Metrics to Diagnosis: Phase-by-Phase Logic

~~~mermaid
flowchart TD
    A["Users see slowness / errors on one path"] --> B["Pin source, destination, family, proxy, time"]
    B --> C["Collect baselines per path type with equivalent tests"]
    C --> D{"Which phase diverges from baseline?"}
    D -->|"DNS / resolve"| E["Resolver, A/AAAA, cache, CDN/POP"]
    D -->|"Route / handshake"| F["Route, TCP SYN/reply, ACL, NAT, asymmetric path"]
    D -->|"RTT/loss/jitter"| G["Ping vs. TCP/UDP, mtr, queues, capture, ICMP policy"]
    D -->|"TCP throughput"| H["1-stream vs. multi, reverse, BDP/window, CPU, shaping"]
    D -->|"TLS / TTFB / HTTP"| I["TLS cert/SNI, proxy, backend, cache, request logs"]
    E --> J["Align timestamps, packets, counters, and change events"]
    F --> J
    G --> J
    H --> J
    I --> J
    J --> K{"Evidence pinpoints the hop?"}
    K -->|"Yes"| L["Propose narrowly scoped, approved change"]
    K -->|"No"| M["Design same-endpoint/path control, gather more evidence"]
    L --> N["Re-measure under same conditions and confirm SLO"]
~~~

### 17.1. What Never to Do

Never tweak DNS to "cut RTT", set MTU to 9000 over low `iperf`, disable IPv6 over one `curl -6` failure, open all firewall ports, slash TCP timeouts globally, or alter QoS before knowing **the real target, route, drop location, and what the measurement tool actually tested**.

## 18. Analyzing a Simulated Dataset

Assume all three targets are **authorized lab endpoints**. Same client, same IPv4, tests interleaved in equivalent hours, client/server CPUs unsaturated per telemetry. Each path runs **1,000 ping probes**, **6 rounds of 30 s 1-stream TCP `iperf3`**, and **500 small HTTPS requests** (matched method/path/body/cache state where feasible); data below is **illustrative**, not an SLO standard.

| Metric | Local LAN | Inter-Region | Internet |
| --- | ---: | ---: | ---: |
| Ping RTT p50 | 0.8 ms | 34 ms | 86 ms |
| Ping RTT p95 | 1.5 ms | 48 ms | 128 ms |
| Ping RTT p99 on replies | 2.3 ms | 65 ms | 190 ms |
| Ping probes lost / sent | 0/1000 | 2/1000 | 7/1000 |
| TCP receive goodput median, 1 stream | 820 Mb/s | 205 Mb/s | 72 Mb/s |
| TCP receive goodput median, 4 streams (extra check) | 880 Mb/s | 290 Mb/s | 135 Mb/s |
| HTTPS TTFB p95 (500 requests) | 32 ms | 155 ms | 290 ms |
| HTTPS total p95 (500 requests) | 48 ms | 190 ms | 420 ms |
| TCP connect success (500 tries) | 500/500 | 498/500 | 493/500 |

### 18.1. Calculating Probe Loss Rates

- LAN: `0/1000 = 0%` observed, **not proof future loss will stay 0**.
- Inter-region: `2/1000 = 0.2%`.
- Internet: `7/1000 = 0.7%`.

Remember these reflect timeouts under that probe policy, not TCP retransmission rates or HTTP failure rates. If Internet pings hit ICMP rate limits, 0.7% reflects reply policy rather than quantifying data-path loss.

### 18.2. Why Not Call the Internet "Broken" Over Higher RTT?

Internet p50 is 86 ms vs. LAN 0.8 ms. That gap reflects **geography and hop count**, not a fault. The right questions are:

- Does Internet **p50/p95/p99** diverge from the **Internet path's own baseline**?
- What is the real Internet request SLO and is the error rate breaching?
- Do **tail latency** or burst losses correlate with timeouts and queue drops?
- Should we slice by IPv6, ISP/POP, or other public endpoints?

A nearby CDN POP can give Internet RTT **lower** than a distant private region; **there is no universal ordering LAN < inter-region < Internet** in every topology.

### 18.3. Reading `p95−p50` as Orientation, Never Official Jitter

- LAN: `1.5−0.8=0.7 ms`.
- Inter-region: `48−34=14 ms`.
- Internet: `128−86=42 ms`.

`p95−p50` is a **simple measure of RTT tail spread**, not every tool's jitter definition. The Internet leg shows wider tail spread in simulation; inspect **time series** and load to check for burst clustering.

### 18.4. Four TCP Streams Beat One Stream: What Does It Tell Us?

Median speedup from 1→4 streams:

- LAN: `880/820 ≈ 1.07×`.
- Inter-region: `290/205 ≈ 1.41×`.
- Internet: `135/72 ≈ 1.88×`.

This **suggests** a single stream on longer paths may hit TCP window/`cwnd`/loss caps, per-flow shaping/hashing, or host limits, without identifying which one. Inspect `ss -ti`/`iperf` retrans/receive windows, endpoint CPU, shaping policies, routes, and packet captures; never claim "Internet requires 4 TCP streams to reach true bandwidth".

### 18.5. TCP Connect Failures and HTTP Failures Change the Denominator

Internet connect success is 493/500 = **98.6%**. If the HTTP metric only counts **successful requests**, table HTTP p95 shows **conditional latency**; pairing it with the 7 failed connects reveals full user experience. Never write "HTTP p95 is 420 ms, so 100% of requests finish fast" when 7 attempts **failed to connect**.

### 18.6. Uncertainty in the Numbers

Repeated samples on the same host/path **correlate in time**. Medians across 6 `iperf` runs fluctuate with schedulers, CPU, and routing; 500 requests are too few for SLA-grade p99 stability. On Internet and inter-region paths, repeat across hours/days, retain raw samples, report failures, use confidence intervals/bootstrapping where needed, and avoid calling tiny millisecond shifts statistically certain.

## 19. Six Practical Scenarios and Diagnostic Paths

### Scenario A — LAN Steady, Inter-Region RTT Jumps After VPN Rollout

**Symptom:** LAN unchanged; inter-region RTT p95 climbs 35→75 ms after a VPN gateway upgrade. Single-stream TCP goodput drops from 230 to 90 Mb/s.

**Evidence needed:** same source/destination/load window, pre/post private routes, VPN crypto CPU, tunnel MTU/PMTUD, TCP retransmissions, queue/drop counters, and active users on the gateway.

**Proper conclusion:** VPN change correlates with the incident, **insufficient** to blame MTU automatically. If large DF packets drop with blocked ICMP Frag Needed, PMTU strengthens; if gateway CPU pins 100% alongside minor retrans, check crypto/processing capacity.

### Scenario B — Internet Ping Loses 20%, HTTPS Stays Healthy

**Symptom:** MTR shows 20% loss at an intermediate hop while destination loses little or nothing; HTTPS p95 is steady.

**Likely explanation:** intermediate router **rate-limits ICMP TTL exceeded**, forwarding data normally. Never call that "20% packet loss at hop".

**Next steps:** test end-to-end with app protocol/port, inspect destination loss, TCP seq/retrans/ACKs, and ISP queue telemetry. Only expand upstream investigation if loss reaches the destination alongside app slowdowns.

### Scenario C — Inter-Region `iperf3` 1-Stream Low, `-P 4` High

**Symptom:** 1 TCP stream hits 80 Mb/s while 4 streams hit 300 Mb/s at 70 ms RTT; LAN 1-stream nears line rate.

**Hypotheses:** BDP/window/`cwnd`, per-flow policer, packet loss, or TCP stack/endpoint limits. **Does not prove** inter-region capacity is exactly 300 Mb/s or that `iperf` created extra capacity.

**Next steps:** check `ss -ti`, autotuning, receive windows, retrans/RTT, CPU, and path policies. Compare against the real app: if an API uses one HTTP/2 TCP flow, 4 `iperf` streams do not represent that workload.

### Scenario D — Internet HTTP Slow Yet TCP RTT and `iperf` Look Normal

**Symptom:** TCP RTT to public VIP is steady and `iperf` in the same ISP lab runs smoothly; HTTP TTFB p95 triples.

**Evidence:** proxy logs show rising upstream response times; cache misses or slow DB queries align in time with zero notable retransmissions on failing flows.

**Conclusion:** prioritize **application/backend/CDN paths**; an alternate `iperf` server does not clear every network path, yet evidence argues against touching firewalls/MTU. Measure client→proxy and proxy→backend independently.

### Scenario E — IPv4 Healthy, IPv6 Fails on Large Responses

**Symptom:** `curl -4` succeeds; `curl -6` finishes TCP connect yet hangs on TLS responses/downloads; small IPv6 pings succeed.

**Evidence:** large inner IPv6 packets exceed VPN PMTU; router emits ICMPv6 PTB Type 2 Code 0, return firewall drops PTB, and sender retransmits oversized packets.

**Provisional conclusion:** **IPv6 PMTUD blocked**, not "Internet is slow" generally. Re-test IPv6 separately with ICMP PTB, two-sided captures, and TLS verification; MSS clamping helps TCP only, not QUIC/UDP.

### Scenario F — Concurrent Speedtests Cause the Incident

**Symptom:** During peak hours, staff launch three parallel `iperf3 -P 8` runs saturating site A's uplink. Simultaneously, Internet HTTP p99 spikes with queue drops.

**Conclusion:** the test design itself **created background load** and invalidated the idle baseline. Abort per plan, log generated load, re-measure off-peak or rate-limited in labs, and never blame "ISP slowed down" when tests flooded the circuit.

## 20. Lab: Building a Path Comparison

### 20.1. Design Exercise

You are tasked with finding why **a service in Region B has higher p99 than the identical service on LAN**. All lab endpoints are org-managed. Draft a plan answering:

1. Which **pod**, namespace/VRF, and active route will act as source?
2. Compare branches using **identical IPv4 or IPv6**? Test the other family separately?
3. Must test endpoint CPU/NIC/configs be matched?
4. Which **DNS → TCP → TLS → HTTP** test will you pick, with what payload/headers/cache controls?
5. When measuring throughput, are **1 TCP stream** and **reverse** required? Does `-P 4` belong in baseline or as a supplement?
6. Which ping probe/sample window makes p95/p99 meaningful?
7. Do you need `mtr`/`tracepath` to guide capture placement, and how will you interpret them?
8. Can tests run concurrently without contending for the client's uplink?
9. How will you log UTC clocks, tool versions, and source/destination tuples?
10. When spotting a gap, what evidence is needed before changing routes/MTU/firewalls?

**Answer framework:** Single source on real path, matched IP family; matched endpoint specs with CPU/NIC telemetry; multiple interleaved rounds across comparable hours; 1-stream/reverse primary, 4-stream supplementary; ample ping samples with loss and timestamps; `curl` matching URL/method/cache with TLS verification; log IPs/routes/clocks/CPU; use `mtr` only for guidance; boundary captures and counters before deciding changes.

### 20.2. Short Quantitative Lab with Answers

Given one measurement round:

~~~text
LAN Path:
  RTT p50=1 ms, p95=2 ms, 0/300 ping timeouts
  1 TCP stream receiver goodput=800 Mb/s

Inter-region Path:
  RTT p50=40 ms, p95=65 ms, 3/300 ping timeouts
  1 TCP stream receiver goodput=160 Mb/s

Internet Path:
  RTT p50=90 ms, p95=145 ms, 6/300 ping timeouts
  1 TCP stream receiver goodput=50 Mb/s

Inter-region TCP test:
  4 streams aggregate receiver goodput = 270 Mb/s

All values are hypothetical lab results; endpoint capacity and CPU unverified.
~~~

**Q1.** Compute observed ping timeout % for inter-region and Internet.

*Answer:* Inter-region `3/300×100=1%`; Internet `6/300×100=2%`. Do not automatically treat as TCP packet loss.

**Q2.** Compute `p95−p50` for all three paths.

*Answer:* LAN `2−1=1 ms`; inter-region `65−40=25 ms`; Internet `145−90=55 ms`. This is **not** an official jitter definition.

**Q3.** Does Internet p50 90 ms mean the network is broken?

*Answer:* Insufficient data; need baselines/SLOs reflecting distance, ISP, workload, and endpoint.

**Q4.** How much did inter-region 4-stream improve over 1-stream (270 vs. 160 Mb/s)?

*Answer:* `270/160=1.6875×`, a **68.75%** rise in aggregate receiver goodput during the test. Proves neither exact link capacity nor that MTU broke one stream.

**Q5.** For 160 Mb/s target and 40 ms RTT, roughly what is ideal minimum BDP?

\[
\frac{160\,000\,000\times0.04}{8}=800\,000\ \mathrm{bytes}
\approx0.76\ \mathrm{MiB}.
\]

*Answer:* ~800 KB decimal, 0.76 MiB; not directly a socket buffer value to hardcode.

**Q6.** With 6 lost pings out of 300 on the Internet, does p99 over the 294 replies guarantee 99% of requests return?

*Answer:* No. Conditional p99 over replies **excludes timeouts**; report loss and HTTP success rates separately.

**Q7.** If `iperf3` ran against a different endpoint than the API target, can you declare the API path congestion-free?

*Answer:* No. Routing/peering, port/QoS, servers/proxies, and protocols may differ. Test directly or pull telemetry on the API path.

**Q8.** Measuring LAN at 01:00 and Internet at 09:30 peak—what is wrong with the table?

*Answer:* Not arithmetic error; **uncontrolled time/load comparison**, so differences cannot prove path-type behavior. Run interleaved/controlled concurrent rounds and log background utilization.

**Q9.** Why is 70% loss at an intermediate router in `mtr` with 0% at the endpoint insufficient to blame 70% data drops on that router?

*Answer:* Routers may rate-limit ICMP replies from themselves while forwarding transit traffic cleanly; check destination loss and TCP/app flows.

**Q10.** Which variables can cause DNS time/TTFB differences across three regions?

*Answer:* Resolver/cache/CDN POP, TCP RTT, TLS session reuse, proxies, backends/databases, body/cache behavior, and load—not just routes.

**Q11.** What must be recorded alongside `curl -4/-6` for fair comparison?

*Answer:* Resolved/remote IP, address family, source/network namespace, proxy, SNI/URL, TLS backend, request headers/cache state, timings, status, timestamps, and attempt counts.

**Q12.** Upload 200 Mb/s, download 40 Mb/s. Can raising client TCP MSS fix it?

*Answer:** No. Check directional shaping, asymmetric routing, TCP window/sender CPU, queues/retrans, NAT/firewalls, and PMTU first. MSS governs TCP segment sizing, not a bandwidth throttle switch.

## 21. Ten-Step Field Execution Workflow

1. **Frame the exact question:** Comparing user experience, transport path, or one endpoint across two routes? Set SLOs/thresholds per path type.
2. **Pin endpoints:** source host/pod/VRF, hostname and real IP, IPv4/IPv6, proxy, NAT, VPN, CDNs/LBs, protocol/port.
3. **Map paths:** route per family, next hops, inner/outer tunnels, forward/return paths, recent changes.
4. **Build a consistent matrix:** tool/version, payload, `#streams`, duration/warm-up, direction, sampling interval, timeouts, and background load.
5. **Gather lightweight baselines:** DNS, TCP connect, small HTTPS requests, bounded ping/`mtr`; never assume ICMP matches TCP policy.
6. **Gather authorized throughput:** `iperf3` single-stream, reverse, then multi-stream supplement if approved; optionally rate-capped UDP.
7. **Log full timing:** start/end UTC, NTP/clock offsets, interleaved rounds, and mid-test route/endpoint shifts.
8. **Analyze distributions and context:** RTT/loss/jitter, p50/p95/p99, HTTP phases/errors, throughput/goodput, BDP/window, CPU/NIC/queue counters.
9. **Isolate anomalous segments:** packet captures pre/post-gateway, TCP seq/ACK, ICMP PTB, NAT state, upstream/backend logs, and ISP/route telemetry.
10. **Propose and re-evaluate:** narrowly scoped approved changes with rollback; re-measure under **identical conditions**, check negative policy tests, and monitor across hours.

## 22. Pre-Publication Checklist

| Question to Answer | Yes/No/Notes |
| --- | --- |
| Do tests share the same host/namespace/VRF/interface? | |
| Are targets either the same service or verified equivalent endpoints? | |
| Were IP family, remote IP, CDN POP, proxy, and NAT mapping saved? | |
| Were upload/download and 1-stream vs. multi-stream TCP kept separate? | |
| Were UTC timestamps and background load logged, with interleaved runs? | |
| Are latency distributions, loss denominators, and success/error rates included? | |
| Is sample size adequate for p95/p99, or is a wider window needed? | |
| Are bits/s, bytes/s, MB/MiB, and time denominators accurate? | |
| Were endpoint CPU/NIC/tunnel/queue metrics collected alongside throughput? | |
| Was ICMP rate-limiting separated from TCP data loss? | |
| Were offloads/capture drops/MTU/NAT/firewalls checked for packet anomalies? | |
| Are separate baselines and real SLOs maintained for LAN, Region B, and Internet? | |
| Are measurement limits and open hypotheses explicitly stated rather than guessed? | |

## 23. Three-Path Performance Report Template

~~~text
Incident / benchmark ID, owner, UTC date, and timezone:
Goal: user experience / pure-ish network path / alternative route:
Source: host/pod/namespace/VRF/interface/VPN, OS, kernel:
Target LAN / inter-region / Internet, endpoint CPU/NIC/app equivalence:
Hostname, DNS A/AAAA, actual remote IP, region, CDN POP:
IPv4/IPv6, proxy, LB, NAT/SNAT, routing/ISP/ECMP:
Routes and tunnel MTU/PMTU, QoS/shaping policies if known:
Tools/versions, sampling plan, warm-up/duration:
Direction client→server/server→client, parallel stream count:
Payload/packet size, HTTP method/body/cache, TLS verify:
Round order, UTC start/end, background utilization:
RTT n, p50/p95/p99, min/max, timeout count/loss %:
UDP target bitrate, received bitrate, loss and jitter definition:
TCP receiver goodput, sender rate, Retr, CPU/RAM/queue/NIC counters:
HTTP DNS/connect/TLS/TTFB/total p50/p95/p99, HTTP error rate:
Application request/trace IDs and upstream/backend timings:
TAP/PCAP points, snaplen/filter, capture drops, offload state:
Path delta / same-hour/week baseline and confidence/uncertainty:
Evidence supporting network/endpoint/policy/app hypotheses:
First point packet lost, boundary, and matching counters/logs:
Scoped conclusion; unmeasured factors; sample/time-window dependencies:
Approved change proposal/rollback and blast radius:
Post-change validation under same conditions and sign-off:
~~~

### Example of Conclusion Phrasing Without Speculation

> **Test scope:** From a test pod at Site A, tests ran over IPv4 across all three paths to authorized lab endpoints across interleaved rounds with matching durations and `iperf3` client versions; endpoint capacity was monitored yet exact hardware parity is unproven.
>
> **Observations:** LAN RTT p50/p95 = 0.8/1.5 ms; inter-region 34/48 ms; Internet 86/128 ms. Differences partly align with physical distance/routing. Internet logged 7/1,000 ping timeouts (0.7%), without proving corresponding TCP packet loss. Internet HTTP TTFB p95 was 290 ms for the tested workload and pinned IP.
>
> **Issue needing investigation:** In one specific hour window, Internet RTT tails exceeded same-route baselines alongside rising TCP retransmissions and egress gateway queue drops. Captures straddling the gateway, ISP/CDN POP checks, and background traffic logs are needed to confirm the bottleneck.
>
> **Provisional conclusion:** Evidence shows time-correlated degradation on the Internet branch, yet **higher Internet RTT than LAN is not itself a fault**. Zero evidence justifies altering MTU or firewalls. Collect additional data inside the exact fault window and re-verify against the same target afterward.

## 24. Common Mistakes

| Flawed Inference | Why Wrong | Right Approach |
| --- | --- | --- |
| "Internet RTT > LAN RTT so Internet is broken" | Distance/routing naturally differ | Compare each path's own baseline/SLO over time |
| "Small pings pass so large HTTPS transfers are fine" | PMTU/TLS/HTTP/data differ from ICMP | Test TCP/TLS/HTTP and real packet sizes |
| "One fast speedtest means the network is always fast" | Load, routes, endpoints, and time vary | Multiple rounds/windows, distributions, and errors |
| "80% loss at MTR hop 3 = 80% packet drop" | Hop may rate-limit ICMP | Check destination/data flows and counters |
| "Clean p99 means zero errors" | Timeouts were excluded from RTT replies | Report loss/errors alongside percentiles |
| "TCP goodput = link bandwidth" | TCP windows/congestion/server limits | Separate capacity, throughput, `#streams` |
| "4 TCP streams faster proves route improved" | Streams alter behavior/load | Compare 1 vs. 4 separately; inspect windows/loss/shapers |
| "`iperf3` default direction = download" | Default client sends; `-R` reverses | Log exact sender/receiver directions |
| "UDP loss = TCP loss" | Protocol/bitrate/pacing/queues differ | Test separately; state target/load |
| "Compare midnight LAN with noon Internet" | Background load/time effects mismatch | Interleave or control time/CPU |
| "`curl time_connect` equals ICMP RTT" | TCP connect differs from ICMP/proxies/reuse | Log exact milestones and TCP conditions |
| "HTTP 200 confirms healthy origin and VPN" | CDN/cache/proxy may answer | Check POP, cache, upstream/request IDs |
| "One hostname IP represents all dual-stack" | A/AAAA, CDN/Happy Eyeballs differ | Force IPv4/IPv6 and log remote IP |
| "Packets > MTU in TX PCAP = wire jumbo frames" | TSO/GSO/GRO offload | Capture post-segmentation/peer |
| "Missing packet at egress = firewall drop" | Could be NAT, alternate route/capture | Verify mappings and two captures/counters |
| "BDP=2 MB so set 2 MB socket buffer for speed" | `cwnd`, `rwnd`, TCP autotuning, and loss | Collect TCP state, CPU, and capacity first |
| "Full-rate production `iperf3` is harmless" | Saturates links and triggers incidents | Authorized tests only, rate/time bounded |

## 25. Key Takeaways

**Comparing three path types is meaningful only when measurement conditions are explicitly described and controlled.** Using the same tool is not enough: match source/target selection, address family, direction, payload, sampling duration, time of day, and statistical methods while accounting for endpoint/proxy/tunnel limits. **Local, inter-region, and Internet paths have distinct baselines**, so absolute RTT/throughput differences never prove a fault by themselves. **p50 reflects typical behavior and p95/p99 reflect tails**, always paired with timeouts/loss; **throughput** depends on TCP/UDP, `#streams`, and intervals; **application latency** spans many more steps than raw network transit.

Field workflow: **define the question and real path → build a consistent condition matrix → inspect DNS/routes and multi-sample RTT/loss → run bounded directional TCP/UDP tests → split HTTPS DNS/TCP/TLS/TTFB/total → align routes/packets/counters and app logs in UTC → rule out CPU, CDN, NAT, MTU, offloads, and proxies → compare against per-path baselines/SLOs → propose changes only with boundary evidence and verify afterward using identical tests**.
