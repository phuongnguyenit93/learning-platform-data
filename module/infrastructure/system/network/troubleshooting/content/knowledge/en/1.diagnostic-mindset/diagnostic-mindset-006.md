# Latency, Packet Loss, Jitter, and Throughput in Incident Descriptions

## 1. Why Describe Incidents with Measurements?

When users say "the network is slow", "video calls are choppy", or "file downloads alternate between fast and slow", we only know the **symptom**, not the cause. Four metrics commonly help turn vague complaints into verifiable evidence:

- **Latency:** how long data takes to travel from one point to another; ping tests typically report Round-Trip Time (RTT).
- **Packet loss:** the fraction of packets sent that are not received at the measurement point under the test conditions.
- **Jitter:** the variation in latency across packets over time, especially critical for real-time audio and video.
- **Throughput:** the amount of data successfully transferred per unit of time.

These metrics **complement**, rather than replace, one another. A path with low average RTT can still suffer brief bursts of packet loss; a high-bandwidth link can still distort voice calls due to jitter; an API can respond slowly due to server processing even when network transport is healthy.

**Learning objectives:** after this lesson, you will be able to define and distinguish all four metrics, choose measurements aligned with symptoms, interpret results with their limitations, and write an incident description containing timestamps, scope, metrics, hypotheses, and the next verification step.

## 2. What Do the Four Metrics Measure?

| Metric | Common Units/Representations | Question It Helps Answer | Limitations to Remember |
| --- | --- | --- | --- |
| Latency | ms, average RTT, p50, p95, p99 | Is a single exchange fast or slow? Are there sudden spikes? | Ping measures ICMP replies, not full application processing time directly. |
| Packet loss | lost packets / sent packets × 100% | Do packets reach the target per the test? Is loss steady or bursty? | Network devices may rate-limit ICMP replies while forwarding traffic fine. |
| Jitter | ms, delay variation as defined by the tool | Do packets arrive evenly? Will audio/video playback buffers starve? | Tools use different jitter formulas; never compare numbers across methods mechanically. |
| Throughput | bit/s, kbit/s, Mbit/s, Gbit/s | What actual data rate is achieved over this path? | Not synonymous with advertised link rate or useful application rate. |

### 2.1. Latency: RTT, One-Way Delay, and Percentiles

**RTT (Round-Trip Time)** is the time from when the source sends a probe packet until it receives the reply. For instance, ping reporting 40 ms RTT means one request-and-reply round in that test took 40 ms; **you cannot automatically conclude one-way delay is 20 ms**, because forward and return paths can differ.

One-way delay can only be measured reliably when clocks on both ends are synchronized accurately enough and tools define exact timestamping points. In routine operations, RTT is the more practical metric.

Averages hide stutters. Suppose 100 measurements yield mostly 25–35 ms, yet a few exceed 500 ms. The average may still look acceptable while users experience freezes. Therefore also inspect:

- **p50:** 50% of observations do not exceed this value (median).
- **p95:** roughly 95% of observations do not exceed this value; slow tails remain visible.
- **p99 and max:** reveal rare slow events, though very sensitive to sample size and measurement duration.

For example, recording p50 = 31 ms, p95 = 120 ms, p99 = 480 ms is far clearer than writing "average ping 45 ms". With small sample counts, p99 is unstable; always state sample count and observation duration. **RTT to the default gateway, DNS resolver, and application server are three separate measurements**—do not lump them into one statement about "the network".

For HTTP, user-perceived time typically includes DNS lookup, TCP connect, TLS handshake, Time to First Byte (TTFB), content transfer, and browser processing/rendering. Low RTT alone does not guarantee this entire chain is fast.

### 2.2. Packet Loss: Rate and Distribution Pattern

Measured packet loss rate in a test:

**Packet loss (%) = (packets sent − packets received) / packets sent × 100%.**

If 200 packets are sent and 196 are received, loss is **4/200 = 2%** during the observation window. This figure must include source, destination, protocol, direction, and timestamp. An evenly spaced 2% loss does not necessarily feel the same as 4 consecutive lost packets in a voice call: **burst loss** causes much more noticeable audio dropouts.

Distinguish three phenomena:

1. **Probe loss:** no ICMP reply received within the timeout; may result from ICMP being blocked, deprioritized, or rate-limited.
2. **Data loss on the path:** application-stream packets fail to reach the target; requires proper evidence such as interface counters, sequenced UDP streams, or captures at both ends.
3. **TCP retransmission:** sender retransmits a segment when suspecting loss; a sign worth investigating, though it can also relate to packet reordering, timeouts, or capture artifacts.

TCP usually hides packet loss from applications through retransmissions, at the cost of longer completion times or lower throughput. UDP does not automatically retransmit; apps like voice, video, and gaming handle loss via jitter buffers, error correction, or dropping frames.

**Do not assume "0% ping loss" means the application has zero packet loss.** Protocols, ports, packet sizes, QoS priorities, and paths may differ.

### 2.3. Jitter: Variability of Latency

Jitter describes **variation in packet arrival times**, yet there is no single universal formula across all tools. Some tests use the delay difference between two consecutive packets; RTP/RTCP measurements use an estimator of relative inter-packet transit time variation. When reporting jitter, include the tool and method.

For example, a voice stream sends a packet every 20 ms:

- If packets arrive steadily after ~40 ms, latency is relatively stable; the playout buffer operates predictably.
- If arrival delays swing between 20 ms, 90 ms, and 150 ms, packets arrive unevenly. The playout buffer may have to grow (adding audible lag) or discard packets arriving too late.

**High jitter does not necessarily imply IP-layer packet loss.** Packets may all arrive intact yet arrive past the application's playback deadline and become useless for real-time media. Conversely, reporting a "good" jitter value does not prove zero burst loss.

### 2.4. Throughput, Bandwidth, and Goodput

- **Bandwidth / link capacity:** maximum data rate a link can carry under defined conditions, e.g., a 1 Gbit/s Ethernet port or 100 Mbit/s access circuit.
- **Throughput:** data rate measured during a test or live flow, e.g., 65 Mbit/s.
- **Goodput:** rate of **useful application data** successfully received per second, excluding protocol overhead and retransmitted bytes.

Throughput is affected by devices, path, packet loss, RTT, congestion control, TCP receive windows, CPU, disk I/O speed, stream concurrency, and server-side limits. Therefore, a "100 Mbit/s line" **is not** a guarantee that every single download from any server will achieve 100 Mbit/s.

**State units explicitly:**

- 1 MB/s (megabyte per second) equals 8 Mbit/s in terms of unit conversion.
- A 100 MB file holds roughly 800 Mbit of data (decimal MB). At a steady goodput of 20 Mbit/s, ideal data transfer time is about 40 seconds; in practice add setup time, rate fluctuations, and application processing.
- Mbit/s and MiB/s differ in both bit/byte factor and decimal vs. binary prefixes.

## 3. Relationships Between Metrics: From Signs to Mechanisms

The four metrics often move together, yet **cause cannot be inferred from a single metric**.

| Observation Pattern | Plausible Mechanism | Reasonable Verification |
| --- | --- | --- |
| RTT surges during upload/download, stable when idle | Queue buildup, congestion, or bufferbloat | Measure RTT concurrently with load traffic; compare to idle baseline; locate the saturated segment. |
| Average RTT normal, high p99 spikes; choppy video | Sudden queue spikes, Wi-Fi interference, roaming, or background load | Measure continuously over time and at the gateway; cross-check Wi-Fi logs, interface load, and RTCP if available. |
| Intermediate router shows loss in ping/traceroute, final target shows 0% | Intermediate device rate-limits or deprioritizes ICMP replies | Compare loss at subsequent hops and **final destination**; verify with application traffic. |
| Target loss rises, heavy TCP retransmissions, slow file transfers | Congestion, physical errors, or unstable path | Check error/discard counters, interface load, captures, and test both directions. |
| Low RTT and loss, yet high HTTP TTFB | Slow application, backend, database, or processing queue | Break down DNS, TCP, TLS, TTFB, content download; correlate with server logs. |
| Slow speed in one direction, normal in reverse | Asymmetric path, shaping policy, or endpoint device limits | Run controlled tests in each direction at the same time; check CPU, interfaces, and routes. |

For TCP, **high RTT** raises round-trip response time and requires enough in-flight data to fill a fast pipe. A useful estimate is the **bandwidth-delay product (BDP)**:

**BDP (bytes) = bandwidth (bit/s) × RTT (seconds) / 8.**

For example, a 100 Mbit/s link with 80 ms RTT has a BDP of roughly 1,000,000 bytes, about 1 MB. To keep the pipe continuously busy, sender/receiver buffers and congestion control must allow enough data in flight. This is an explanatory model, **not an instruction to blindly raise TCP windows** without evidence.

A single dropped packet can trigger retransmissions, shrink the congestion window, and cut TCP throughput; impact depends on TCP stack, congestion control algorithm, competing flows, and loss patterns. On Wi-Fi, link-layer retries can also raise RTT/jitter even when IP-layer measurements record zero packet loss.

## 4. Structured Incident Description Before Measuring

Before running tools, record **who has the error, what the error is, where, when, and how often**. A minimal record should cover:

1. **Symptom and impact:** e.g., "video call audio cuts out for 2–5 seconds every few minutes", affected user count, failing actions.
2. **Source and destination:** device, Wi-Fi/Ethernet/VPN, network/VLAN, service, domain or IP, IPv4 or IPv6; avoid recording unnecessary personal data.
3. **Timing:** start/end timestamps with timezone, correlated events (peak hours, deployment, network switch), continuous or sporadic.
4. **Scope and controls:** one person or whole group; one app or all apps; Wi-Fi vs. Ethernet; VPN on vs. off; reproducible on another network?
5. **Measurements:** RTT p50/p95/p99 or min/avg/max; loss with sample count; jitter with tool name; throughput with direction, duration, protocol; pre-incident baseline.
6. **Confidence level:** what was directly observed, which hypothesis is being tested, what evidence is missing.

Example of a useful description:

> From 09:10 to 09:25 (UTC+7), 6/8 users on Floor 3 report choppy voice over Wi-Fi; Ethernet at the same desks has not reproduced it. From host A to gateway 192.0.2.1, 300 ICMP packets over 5 minutes lost 9 (3%), RTT p50 = 4 ms, p95 = 110 ms. Next check: inspect AP retransmission counters and channel utilization, then test the same host via Ethernet. Not yet concluding Internet or conferencing service fault.

**Note:** `192.0.2.0/24` is a documentation IP range; numbers in this example are hypothetical for practice.

Saying "Internet lags because of a weak router" is far less useful than stating exact measurements, timestamps, and controls. It mixes an unproven conclusion into the symptom.

## 5. Hypothesis-Driven Measurement Workflow

~~~mermaid
flowchart TD
    A["Define symptom, timestamp, source, and destination"] --> B["Choose tests close to the affected service"]
    B --> C["Measure continuously, recording time and system load"]
    C --> D{"Does the fault appear near the source?"}
    D -->|Yes| E["Inspect Wi-Fi, NIC, gateway, interface counters"]
    D -->|Not seen| F["Compare both directions, hops, and service target"]
    E --> G["Correlate logs, captures, or independent probes"]
    F --> G
    G --> H["Write evidenced hypothesis and confirming test"]
    H --> I["Re-evaluate after a controlled change"]
~~~

### Step 1 — Pick a representative measurement point

If staff report a SaaS app is slow, measure **from the affected network and device** to the target endpoint the app actually connects to. Pinging an arbitrary public server only provides reference context; it does not fully represent the path to the service.

Compare at least one meaningful pair: failing host vs. working host on the same network; Wi-Fi vs. Ethernet; idle vs. under load; IPv4 vs. IPv6 if both are used. Avoid changing multiple factors simultaneously.

### Step 2 — Measure RTT and loss as a time series

On Linux/macOS:

~~~bash
# Send 50 ICMP probes, record sent/lost and RTT distribution
ping -c 50 192.0.2.1
ping -c 50 app.example.com
~~~

On Windows PowerShell or Command Prompt:

~~~powershell
ping -n 50 192.0.2.1
ping -n 50 app.example.com
~~~

**How to read:** report packets sent/received, loss percentage, RTT min/avg/max, and mdev/dispersion if provided. Note that flags, calculation details, and permissions vary by OS. A 50-packet ping burst describes only that brief window. If failures happen for 5 minutes every hour, measure during the exact failure window with timestamps; do not generalize from measurements taken when healthy.

If ping gets no reply, verify whether the target permits ICMP. Do not treat a lone ICMP timeout as proof that the TCP/443 service is down.

### Step 3 — Inspect the path without misreading hops

When authorized to use the tool, on Linux:

~~~bash
mtr -r -w -c 100 app.example.com
~~~

**mtr** combines traceroute and ping ideas: listing hops and probe metrics over time. Routers can reply to ICMP differently than they forward transit packets. For example, hop 4 shows 35% loss while hops 5, 6, and the final destination show 0%: that **does not prove hop 4 drops 35% of forwarded traffic**. More concerning is abnormal loss/RTT that **persists through subsequent hops and the final target**, corroborated by application-level tests.

Some networks block or do not return TTL-expired replies; asterisks in traceroute/mtr do not automatically mean a broken link. Forward and return routes can be asymmetric; ECMP/load balancing can route probes across different branches.

### Step 4 — Separate network time from HTTP processing time

Use curl to observe a specific HTTPS request (Linux/macOS; replace URL with an authorized endpoint):

~~~bash
curl -sS -o /dev/null \
  -w 'http=%{http_code} dns=%{time_namelookup}s tcp=%{time_connect}s tls=%{time_appconnect}s ttfb=%{time_starttransfer}s total=%{time_total}s\n' \
  https://app.example.com/health
~~~

On Windows, use **curl.exe** (avoiding the legacy PowerShell alias) and output to **NUL**:

~~~powershell
curl.exe -sS -o NUL -w "http=%{http_code} dns=%{time_namelookup}s tcp=%{time_connect}s tls=%{time_appconnect}s ttfb=%{time_starttransfer}s total=%{time_total}s\n" https://app.example.com/health
~~~

Curl timestamps are typically **cumulative from request start**, not independent segment durations. For instance:

| curl Metric | Example Value | Proper Reading |
| --- | ---: | --- |
| time_namelookup | 0.012 s | Name lookup finished after 12 ms |
| time_connect | 0.040 s | TCP connect finished after 40 ms from start |
| time_appconnect | 0.095 s | TLS handshake finished after 95 ms from start |
| time_starttransfer | 1.280 s | First response byte received after 1.28 s |
| time_total | 1.310 s | Full response download finished after 1.31 s |

The gap from TLS completion to first byte is roughly **1.185 s** in this example, potentially involving application processing, upstream calls, or request/response transit. Correlate server-side logs and traces before blaming the backend. If DNS is fast and TCP/TLS are fast while TTFB is high, running more pings alone rarely reveals the cause.

Note that outputs depend on fresh vs. reused connections, proxies, caches, redirects, response sizes, and HTTP version. Measure the same endpoint under consistent conditions. The command above prints HTTP codes yet **does not automatically treat 4xx/5xx codes as curl errors**; inspect both `http_code` and corresponding content/logs.

### Step 5 — Measure throughput by exact direction and load

With **iperf3**, you need a test server controlled by you or operations and approved to generate traffic. On the test server:

~~~bash
iperf3 -s
~~~

On the client (replace address with the agreed test server):

~~~bash
# TCP: client sends to server for 20 seconds
iperf3 -c 192.0.2.10 -t 20

# TCP reverse direction: server sends to client for 20 seconds
iperf3 -c 192.0.2.10 -R -t 20

# UDP: transmit at 10 Mbit/s target rate, measure receiver-side jitter and loss
iperf3 -c 192.0.2.10 -u -b 10M -t 20
~~~

Read **sender/receiver**, traffic direction, duration, retransmits if reported, bitrate, and UDP loss/jitter. For UDP, depending on iperf3 version, receiver-side jitter/lost datagrams are the values to watch; the 10 Mbit/s target rate is only the requested send rate, not a guarantee the path achieves it. TCP and UDP behave differently, so never equate "loss" across both tests as the same definition.

**Operational caution:** throughput tests can generate heavy load and disrupt other services. Choose bounded rates/durations, safe testing schedules, and safe paths; never expose an `iperf3` server openly to the public Internet. Results represent only the **path to the iperf3 server** at test time, not direct proof every application reaches that speed.

### Step 6 — Correlate metrics with lower-layer evidence and logs

When device access is permitted, inspect NIC/switch/router counters (errors, discards, drops), port utilization, link status, and route change logs; on Wi-Fi check signal strength, retries, roaming, and heavily used channels. For TCP, inspect retransmissions, socket RTT estimates, and congestion windows; for voice/video, inspect session quality reports (e.g., application-reported loss, jitter, round-trip).

If packet capture via tcpdump/Wireshark is needed, capture only the minimum needed for investigation and protect data that may contain sensitive info. **Single-ended capture shows what that end observed**, insufficient to pinpoint which router dropped packets; synchronized captures at both ends or network counters help solidify conclusions.

## 6. Three Illustrative Diagnostic Scenarios

### Scenario A — Choppy Meeting Calls Over Wi-Fi

**Symptom:** 5 users in Zone A hear broken audio, while Ethernet users in the same office report no issues.

**Example data:** during the incident hour, a Wi-Fi host pings the gateway 300 times, losing 9 packets (3%), p50 = 5 ms, p95 = 95 ms; an Ethernet host also pinging the gateway loses 0/300 packets, p95 = 2 ms. Call telemetry shows jitter spikes coinciding with audio dropouts.

**Interim inference:** signs appear right on the Wi-Fi group's leg to the gateway; prioritize inspecting wireless conditions, roaming, channel load, retries, or client devices. Insufficient evidence yet to blame the access point alone.

**Next step:** check AP retry and channel utilization metrics, place a test host in the same physical spot using Ethernet, and compare data over the same time window. Do not alter channel plans or QoS across the board by guesswork.

### Scenario B — Slow API Despite "Great" Ping

**Symptom:** A lookup API takes over 1 second for some requests.

**Example data:** ping to the endpoint shows 28–34 ms RTT with 0% loss over 200 samples. Curl measures DNS = 0.01 s, TCP = 0.04 s, TLS = 0.09 s, TTFB = 1.25 s, total = 1.29 s. Application logs for the matching request ID record a database query taking nearly 1 second.

**Interim inference:** probes show no glaring anomaly during connection setup; post-TLS processing time and query logs are stronger leads. "Good ping" is only one piece of evidence, not proof every network layer is flawless.

**Next step:** correlate p95/p99 processing time and DB time by request ID, concurrency, cache hits, and upstream dependencies. After tuning, re-measure the exact endpoint under comparable load patterns.

### Scenario C — File Downloads Slow in Only One Direction

**Symptom:** Downloading data from headquarters to a branch is slow, yet pushing data in the reverse direction is fairly fast.

**Example data:** iperf3 TCP from branch to HQ reaches 72 Mbit/s; `-R` from HQ to branch reaches only 12 Mbit/s during the same test window; baseline RTT is ~65 ms. Inspecting the slow-direction flow shows heavy retransmissions and rising discard counters on a receiving-side interface.

**Interim inference:** directional anomaly exists, yet the bottleneck is not firmly pinpointed. You cannot conclude "ISP throttles downloads" from two standalone tests.

**Next step:** inspect load, shaping, and errors/discards on devices in both directions, test during off-peak hours, and log actual interfaces and routes; apply changes only after verifying control tests.

## 7. Common Interpretation Traps

| Hasty Conclusion | Why Wrong or Incomplete | Right Approach |
| --- | --- | --- |
| "Ping works so the app is healthy." | ICMP success tests neither ports, TLS, HTTP, nor backend. | Measure the exact service protocol and business result. |
| "One mtr hop shows loss, so that hop is broken." | Routers may rate-limit probe replies. | Check loss at downstream hops/target and verify with app traffic. |
| "0% loss in 10 pings means zero packet loss." | Sample size is small and may miss the failure window. | Measure long enough during the failure window; report sample count. |
| "30 ms average RTT means no stutter." | Rare high spikes and burst loss get averaged out. | Check p95/p99, time series, and timeouts. |
| "866 Mbit/s Wi-Fi means downloads must hit 866 Mbit/s." | Wi-Fi link rate is nominal PHY rate with overhead and airtime contention. | Measure actual goodput, signal quality, retries, and channel load. |
| "15 ms UDP jitter is good/bad for every service." | Depends on codec, playout buffer, quality target, and tool jitter formula. | Compare against app thresholds, baseline, and user impact. |
| "Low throughput is always the network." | Could be CPU, disk, server caps, TCP window, or app limits. | Check both ends, run comparative tests, and read system logs. |
| "Might as well tweak DNS/QoS/MTU right away." | Changing config before isolating muddies evidence and risks wider impact. | State hypothesis, choose one verification test, record before/after results. |

"Good" or "bad" thresholds depend on the application, SLA/SLO, geographic distance, and baseline. For example, 100 ms RTT may be acceptable for file transfers yet jarring for interactive remote control. Never apply a single threshold to all systems.

## 8. Practice Exercise: Measure and Write a Short Report

**Hypothetical context:** a group using an internal web app at Branch B reports slow operations around 14:00–14:20; outside that window it feels normal. You are authorized to measure from one affected host and one control host.

**Tasks:**

1. Record the tested endpoint, IP version 4/6, connection path (VPN/Wi-Fi/Ethernet), timestamp, and timezone. State at least **two competing hypotheses**, such as branch network saturation vs. elevated backend processing.
2. Within the failure window, run ping with adequate samples to gateway and endpoint; report lost over total sent, and min/avg/max or percentiles if provided by the tool. Note explicitly if the endpoint does not answer ICMP.
3. Use curl to measure DNS/TCP/TLS/TTFB/total for the **same URL**, repeating enough times to see distribution; compare against the control host while also checking HTTP status codes.
4. Only when link capacity testing is needed and a suitable test server exists, run bidirectional `iperf3` within agreed limits; observe throughput, retransmits, and jitter/loss if using UDP.
5. Write a conclusion using the template below and propose **one next test capable of distinguishing the hypotheses**. Do not alter configs during evidence gathering.

**Ready-to-use report template:**

~~~text
Symptom and impact:
Source/destination, protocol, connection path:
Time window (timezone), number of affected users:
Control comparison and baseline:
RTT (sample count, p50/p95/max or min/avg/max):
Loss (lost/sent packets, method):
Jitter (value, tool, and measurement method):
Throughput/goodput (direction, protocol, duration):
HTTP (DNS/TCP/TLS/TTFB/total, status code):
Direct observations:
Hypotheses and confidence levels:
Missing evidence / next discriminating test:
Post-verification outcome:
~~~

**Self-check your conclusion:** if two hosts sharing a gateway both ping steadily yet only one URL has high TTFB, prioritize the processing component/path to that URL. If RTT to the gateway spikes under upload load and packet loss occurs simultaneously across many services, prioritize the local access link, queuing load, and related devices. These are investigation directions, not final root-cause verdicts.

## 9. Takeaways for On-Call Incident Shifts

A solid incident description answers: **what was measured, from where to where, when, how many samples, in which direction, under what load, and affecting which application**. Latency measures response speed; packet loss measures delivery completeness within test scope; jitter measures regularity; throughput measures successful data rate. Comparing them against one another, the baseline, and symptom timestamps enables sound isolation.

When confirming data is missing, write "suspected" and list the next test. Reliable network diagnostics is a cycle of **observation → hypothesis → discriminating measurement → correlation → confirmation**, not tweaking configurations until symptoms temporarily vanish.
