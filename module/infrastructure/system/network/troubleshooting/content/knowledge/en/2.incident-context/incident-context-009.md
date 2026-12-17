# Establishing Baselines and Synchronizing Time Across Evidence Sources

A system intermittently returns HTTP 504. Application logs record an error at `10:14:08`, the firewall logs a drop at `10:14:11`, and a packet capture on the load balancer shows SYN at `10:14:09`. Can you conclude the firewall drop caused the HTTP 504? **Not yet.** If hosts use different timezones, clocks skew by a few seconds, or logs emit *ingestion time* rather than *event occurrence time*, the sequence on screen may not reflect reality. Even once timestamps align properly, two simultaneous events are only **correlation**, not automatic proof of causation.

This lesson belongs to the **Incident Context** chapter of the `NETWORK_TROUBLESHOOTING` module. To diagnose networks from DNS, IP, and routing through TCP, TLS, and HTTP, we need two foundations: a **baseline** answering "how does this system normally behave under equivalent conditions?" and a **reliable timeline** answering "which event happened before or after which, on which hop?". Both must be established **before** rushing to alter configurations over a single anomalous metric.

## 1. Learning Outcomes

After this lesson, you will be able to:

- Design a baseline with explicit **source/destination, network path, time, load condition, and sample size**; separate normal levels per site, IP family, endpoint, and time window.
- Choose metrics capable of distinguishing DNS failures, TCP handshakes, TLS handshakes, HTTP response times, and packet loss instead of relying on a single `ping`.
- Read and normalize **UTC, offsets, timezones, NTP/chrony/Windows Time**, distinguishing wall clocks from monotonic clocks.
- Perform **read-only** time-sync checks and recognize limitations of `chronyc`, `timedatectl`, `w32tm`, and packet capture timestamps.
- Adjust multi-host timelines using a **signed offset definition**, preserving uncertainty bounds rather than over-ordering events when clocks are not trustworthy enough.
- Correlate app logs, reverse proxies, firewalls/NAT, routing, DNS, and pcaps using **request IDs, 4-tuples, and packet sequences**, writing evidence-backed conclusions with clear limits.

## 2. "Normal" Must Be Defined in Context

A baseline is not a fixed magic number like "ping under 10 ms is good" or "HTTP under 200 ms is normal." It is **a dataset of expected service behavior under defined conditions**. For the exact same API, a client in the same data center might see 1–3 ms RTT, while a client over an inter-region VPN sees 50–90 ms RTT; both can be normal.

A useful baseline definition must answer:

| Context dimension | What to record | Why does it matter? |
| --- | --- | --- |
| **Source** | Host/pod, network namespace, subnet/VLAN, site, VPN/proxy, IPv4/IPv6 | Two sources may traverse different routes, firewalls, and DNS |
| **Destination** | URL/hostname, actual IP, port, cluster/backend, SNI, health endpoint | Hostnames may resolve to multiple A/AAAA records and LB picks different nodes |
| **Path** | Default gateway, VRF/route table, NAT, firewall, LB, peering | RTTs and policies across differing paths cannot be lumped casually |
| **Time window** | Timezone, weekday/weekend, peak hours, maintenance windows | Periodic traffic patterns shift the baseline |
| **Volume** | Requests/second, concurrency, payload size, sample count | 10 idle requests do not represent 10,000 peak-hour requests |
| **Measurement method** | Tool/version, probe vs live request, timeouts, interval, TLS verify, proxy | Changing measurement method alters metrics even when the system did not change |
| **Deployment version** | App/LB/firewall policy, DNS records, certs, routing changes | A valid change can make an old baseline obsolete |

**Scope is the unit of comparison.** A baseline across "all requests from all clients" can mask an incident affecting only IPv6, one AZ, or one VPN exit. Group before computing percentiles: `source_site × service × protocol/IP family × path/region × time_window`; you do not need every dimension if volume is tiny, yet you must know which groups were combined.

### 2.1. Baseline Differs from SLA, SLO, and Alert Thresholds

- **Baseline**: actual measured data under conditions considered normal; has a distribution and variance.
- **SLO**: service quality target an organization commits to aiming for, such as success rate or latency over a period.
- **SLA**: contractual service commitment with customers/partners, if applicable.
- **Alert threshold**: anomaly detection rule, which may rely on baseline, SLO, rate of change, or system events.

A 500 ms HTTP p95 over the past week **does not mean 500 ms meets the SLO**; it may simply be the baseline of an already slow system. Conversely, p95 jumping from 30 to 60 ms can be a significant anomaly even while still below SLO.

### 2.2. What When Historical Data Does Not Exist?

Do not invent "standard values." Take a short, controlled sample, label it clearly as a **provisional baseline**, and compare against healthy source groups/paths and matching time windows. When multi-day monitoring data exists, prefer **multiple load cycles** (such as both peak and off-peak hours). Durations like 24 hours or 7 days are **design suggestions**, not universal standards for every service: it depends on traffic cycles and clean data availability.

## 3. Selecting Metrics That Isolate Layers of Cause

To isolate instead of fixing the wrong layer, collect data from **successive hops**:

~~~mermaid
flowchart LR
    S["Actual source<br/>app/pod/VM"] --> DNS["DNS<br/>A/AAAA, latency"]
    DNS --> IP["IP/Route/NAT<br/>source, next hop, loss"]
    IP --> TCP["TCP<br/>connect, retrans, RST"]
    TCP --> TLS["TLS<br/>handshake, verify"]
    TLS --> HTTP["HTTP<br/>TTFB, total, status"]
    HTTP --> BE["Backend<br/>queue, app/database"]
~~~

| Layer | Minimum baseline | Questions when deviating |
| --- | --- | --- |
| **DNS** | Lookup success rate, lookup latency, returned A/AAAA, TTL/caching context | Resolver timing out or changed IP/region? Does app DNS match probe DNS? |
| **IP/route** | Source IP, route/next hop, NAT egress, interface counters, gateway/path | Did path change, ACL block, L2/MTU issue, or return path diverge? |
| **ICMP (auxiliary)** | Echo loss %, min/median/p95 RTT, sample count, interval | Is ICMP filtered/rate-limited? Does it correlate with actual TCP errors? |
| **TCP** | Connect success/fail, handshake time, SYN retransmits, RST, timeouts | SYN lost forward, SYN/ACK lost return, listener, or firewall? |
| **TLS** | Handshake success, handshake time, SNI, cert/issuer/expiry, verify errors | Wrong SAN/chain/clock or just one TLS termination node? |
| **HTTP/app** | Status codes, 5xx rate, TTFB, total latency, request ID, upstream/backend time | Fast TCP/TLS yet backend queues, proxy timeout, or large payload? |
| **Load and changes** | Request rate, concurrency, CPU, queues, deploy/change events | Do failures appear only under high load or right after a rollout? |

**Never substitute ping for TCP/TLS/HTTP.** Ping measures round-trip ICMP Echo, which may be prioritized differently. **TCP established does not mean HTTP succeeded**; TLS handshake PASS does not prove the database responds fast.

### 3.1. Distinguishing Cumulative Timings from Per-Phase Durations

For example, many `curl -w` timing variables are **cumulative timestamps from request start**, not standalone stage lengths:

| curl variable | General meaning |
| --- | --- |
| `time_namelookup` | From start until name lookup finishes |
| `time_connect` | From start until TCP connect finishes |
| `time_appconnect` | From start until TLS/SSL handshake finishes, if applicable |
| `time_pretransfer` | From start until ready to begin transfer |
| `time_starttransfer` | From start until first byte of response |
| `time_total` | From start until transfer completes |

To **estimate per-phase durations** on a direct, fresh connection:

~~~text
DNS                 ≈ time_namelookup
TCP after DNS       ≈ time_connect - time_namelookup
TLS after TCP       ≈ time_appconnect - time_connect
First-byte wait     ≈ time_starttransfer - time_pretransfer
Total completion    = time_total
~~~

This is a **curl-milestone breakdown**, not a formula that reflects every connection perfectly. Proxies, redirects, Happy Eyeballs, connection reuse, HTTP/2 multiplexing, and app-side retries can prevent these intervals from matching a fresh TCP/TLS session. Always record measurement settings; to control routing to a specific IP while preserving hostname/SNI, use `curl --resolve` on an authorized endpoint.

## 4. Choosing Statistics and Measurement Window Lengths

### 4.1. Never Report Only the Mean

Suppose a group of 10 requests has latencies (ms):

~~~text
31, 32, 33, 33, 34, 35, 36, 37, 38, 480
~~~

- **Mean:** `(31+32+33+33+34+35+36+37+38+480)/10 = 78.9 ms`.
- **Approximate median/p50:** average of the two middle values `(34+35)/2 = 34.5 ms`.
- **Max:** `480 ms`, exposing a latency tail very different from most requests.

With only **10 samples**, p99 means little and depends heavily on interpolation method; do not report a p99 figure as if you reliably measured the "1% tail." At larger scale, p50, p95, p99, and threshold breach rates are useful when accompanied by **sample count** and consistent calculation methods across systems.

**Error rate** over a window is calculated as:

\[
\mathrm{Error\ Rate} = \frac{N_{\mathrm{failed}}}{N_{\mathrm{total}}}\times100\%.
\]

For example, 18 failed requests out of 600 is `3%`. Yet 1 failed out of 4 is 25% with **insufficient basis** to conclude the service fails 25% long-term. Include counts and confidence intervals in formal statistical analysis.

### 4.2. Do Not Mix Fundamentally Different Request Types

| Metric | Group by | Avoid invalid comparisons |
| --- | --- | --- |
| HTTP p95/p99 | Endpoint/operation, payload size, site/region, client type/code | Very fast `GET /health` vs heavy `POST /report` |
| TCP connect | Dest IP/port, source site, IPv4/IPv6, proxy/direct | VPN client vs client in the same LAN |
| DNS | Resolver path, A vs AAAA, cache-hit/cache-miss | Cache hit latency vs authoritative lookup |
| ICMP RTT/loss | Source/destination pair, payload/interval, time | Mixing router ICMP rate-limiting with TCP data |
| TLS | SNI, TLS termination point, client/library, resumption/new connection | Full handshake vs resumed session |
| Log events | Event type, logging point, event time vs ingestion time | Ordering app and firewall logs by raw time strings |

### 4.3. Baseline Sampling Plan

A practical plan looks like:

1. **Select the matching baseline flow**: client/pod A calling `https://api.internal.example.test/health` via VPN exit X, TCP/443, IPv4, with/without proxy matching the app.
2. **Record measurement config**: URL, timeout, interval, count, TLS verify enabled, selected IP, request ID if present; send only authorized traffic rates.
3. **Collect normal windows** across the day and under rising load; compare equivalent hours across multiple cycles when enough data exists.
4. **Report distribution**: request count, success/error, appropriate p50/p95/p99, outliers, request rate/concurrency.
5. **Log path-changing variables**: DNS records, deploys, ingress/policies, certs, VPN/routes, client versions.
6. **Flag anomalous periods** (maintenance, prior incidents) rather than silently deleting them; if excluded from baseline, record exclusion criteria.

**Baselines must include start date, end date, and raw data or trace location**, not just a static table in a runbook. Accurate comparison is impossible without knowing whether metrics were recorded before or after enabling a proxy, migrating regions, or switching tools.

## 5. Low-Impact Measurement Toolkit on Linux

The example commands below are read-only or generate **tiny probe traffic** on authorized hosts/labs. `.test` domains, documentation IP ranges, and internal IPs are illustrative only; substitute real targets you are permitted to test.

### 5.1. Identifying Source, DNS, Route, and Time at the Source

~~~bash
# UTC time with explicit offset and local system timezone time
date -u '+%Y-%m-%dT%H:%M:%S%z'
date '+%Y-%m-%dT%H:%M:%S%z %Z'

# IP, route, neighbor, and next hop to target
ip -br address
ip route get 10.60.20.15
ip neigh show

# Resolve hostname via system resolver (if available)
getent ahosts api.internal.example.test

# DNS state via dig if installed; do not treat one query as every app's resolver
dig +time=2 +tries=1 api.internal.example.test A
dig +time=2 +tries=1 api.internal.example.test AAAA
~~~

`getent` reflects the Linux system resolver where the command runs, yet applications may use private DNS libraries/caches. `dig` queries per `dig` behavior and resolver config; its output also need not match JVM or browser caches. When a hostname returns multiple IPs, record the **IP actually chosen by the request**, not just the first record.

### 5.2. Measuring Milestones of an HTTPS Request

~~~bash
# Never use -k/--insecure: certificates must be verified
curl --silent --show-error --output /dev/null \
  --connect-timeout 3 --max-time 15 \
  --write-out 'remote=%{remote_ip} dns=%{time_namelookup} tcp=%{time_connect} tls=%{time_appconnect} pre=%{time_pretransfer} first=%{time_starttransfer} total=%{time_total} http=%{http_code}\n' \
  https://api.internal.example.test/health

# Test keeping SNI/hostname while pinning the exact node IP under investigation
curl --silent --show-error --output /dev/null \
  --resolve api.internal.example.test:443:10.60.20.15 \
  --write-out 'remote=%{remote_ip} total=%{time_total} http=%{http_code}\n' \
  https://api.internal.example.test/health
~~~

To capture timestamps of the attempt, record `date` **before and after** curl. Values in `-w` are internal test durations; do not assign the entire duration to the end timestamp and call that TCP start time. When comparing against the live application, use application request IDs/tracing; `curl` is an **independent probe**.

Example small, rate-limited loop that is easy to stop:

~~~bash
# 5 requests, ~2 seconds rest between; Ctrl+C if needed
for n in 1 2 3 4 5; do
  date -u '+start_utc=%Y-%m-%dT%H:%M:%S%z'
  curl -sS --output /dev/null --connect-timeout 3 --max-time 15 \
    --write-out 'remote=%{remote_ip} total=%{time_total} code=%{http_code}\n' \
    https://api.internal.example.test/health
  echo "curl_exit=$?"
  sleep 2
done
~~~

**This test is not a production baseline.** Five samples only validate tooling and network path. For statistical baselines, prefer collected telemetry or sufficiently representative samples; throttle load, identify flows, and save results per time window.

### 5.3. When TCP and Packet Evidence Are Needed

~~~bash
# Inspect TCP sockets along with retransmissions/RTT during measurement
ss -tinp

# Link error statistics: drops/errors on the real interface
ip -s link show dev eth0

# Cap capture at 100 packets, TCP/443 to specific IP only
# Pick the real interface and capture within authorized scope
sudo tcpdump -i eth0 -nn -tttt -c 100 \
  'host 10.60.20.15 and tcp port 443'
~~~

`tcpdump -tttt` displays date/time timestamps **as configured by the tool/system**, usually without a timezone offset per line. Record the capture timezone and timestamp source separately, or store PCAPs with metadata and normalize during analysis. Packet capture timestamps rely on the capture host's clock—not "when the packet truly reached the destination"—and include error from NIC/timestamping, buffering, offloads, or tap placement.

If SYN does not appear in a capture, check interface/namespace and proxies/NAT before concluding no traffic occurred. Even read-only checks like `ss`, `ip`, and `tcpdump` require authorization and can expose sensitive IPs/ports; filter strictly and protect logs.

## 6. Time Synchronization: Not Merely "Same Timezone"

**Timezone** governs how a timestamp is formatted; **clock synchronization** governs whether two systems agree on the *actual instant*. Two machines both displaying `+07:00` can still be 3 seconds apart. Two machines—one in UTC and one in `+07:00`—can be completely synchronized when converted properly.

### 6.1. Wall Clock vs. Monotonic Clock

| Clock | Purpose | Analysis pitfalls |
| --- | --- | --- |
| **Wall clock** (system date/time) | Tie events to UTC timestamps, align logs across hosts | Can jump/slew via NTP adjustments, manual edits, timezone mismatch |
| **Monotonic clock** | Measure durations inside the **same host/process** unaffected by calendar clock adjustments | No shared UTC epoch across hosts; never compare raw monotonic timestamps between machines |
| **Event time** | When the event occurred or was observed at source | Must know which clock and which step logged the event |
| **Ingestion time** | When collector/queue/index received the record | Can lag event time by seconds/minutes due to buffering and backlog |
| **Packet capture time** | When capture host/device timestamped the packet | Depends on capture clock and observation point; can differ from app events |

Many libraries use a **monotonic clock** for elapsed durations/retry timeouts and a **wall clock** for log timestamps. This is good design: NTP adjustments will not skew monotonic durations the way wall clocks can. **Never subtract process A's `monotonic_ns` from process B's** to compute cross-host latency.

### 6.2. Use UTC ISO 8601 with Explicit Offset and Precision

In reports, standardize on a format such as:

~~~text
2026-12-08T03:14:08.250Z
2026-12-08T10:14:08.250+07:00  (the exact same instant)
~~~

These two lines represent **the exact same instant** when converting `+07:00` to UTC by subtracting 7 hours. A log showing only `10:14:08` without date, timezone, or daylight-saving transitions (DST) cannot be reliably compared with other systems. Some systems print microseconds/nanoseconds, yet **display resolution does not equal true clock accuracy**.

Keep these fields separate:

- `event_time_utc` (if provided by source) and raw `raw_timestamp`.
- `timezone/offset` used to parse.
- `observed_clock_offset` and `uncertainty` by measurement method.
- `ingest_time_utc` if recorded by pipeline.
- `source_host`, `clock_source`, and `measurement_method`.

### 6.3. NTP, chrony, Windows Time, and PTP

**NTP** lets hosts reference network time sources; `chronyd`, `systemd-timesyncd`, and Windows Time Service are sync implementations with different mechanisms and accuracy characteristics. **PTP** is commonly used when higher sync precision is required and hardware supports timestamping. No single option fits all diagnostics; inspect the **actual active time source**, sync quality, drift/offset, and organizational policy.

NTP can misestimate temporarily due to asymmetric delay, packet loss, clock stepping, VM host time drift, or unstable upstream sources. `synchronized=yes` is a positive signal, not a promise that "every timestamp is accurate within 1 ms."

## 7. Checking Time Synchronization on Linux (Read-Only)

Do not change date/time, run `chronyc makestep`, or restart time services while gathering evidence unless approved; altering the clock makes correlating old and new logs harder.

~~~bash
# System date/time, timezone, and NTP state
date -u '+%Y-%m-%dT%H:%M:%S.%NZ'
date '+%Y-%m-%dT%H:%M:%S%z %Z'
timedatectl status

# If the host uses chrony
chronyc tracking
chronyc sources -v

# If the host uses systemd-timesyncd; may not be supported on all installs
timedatectl timesync-status
~~~

In `timedatectl` output, look for `NTP service` or `System clock synchronized` where supported by the distribution. An active NTP service does not guarantee it is receiving trustworthy samples. `chronyc tracking` typically shows fields such as:

| chrony field | Practical reading |
| --- | --- |
| `Reference ID / Reference time` | Source/time `chronyd` references; check whether it updated recently |
| `System time` | Estimated difference between system clock and NTP clock per chrony's display convention |
| `Last offset` | Estimated offset at last update; **do not assume** this is the absolute error of every log |
| `RMS offset` | Estimated variation across sample offsets as computed by the tool |
| `Frequency / Residual freq` | Clock drift rate adjustment/estimate, not a direct point-in-time offset |
| `Root delay / Root dispersion` | Path delay to reference source and accumulated uncertainty |
| `Leap status` | Leap/synchronization state signal per `chronyd` |

**Take sign conventions from the tool's actual documentation/output**, rather than copying signs blindly from examples. `chronyc tracking` uses wording like "system clock is X seconds fast/slow of NTP time"; to apply the correction formula below, convert it into the consistent definition `Δ = clock − reference`.

If `chronyc` prints `506 Cannot talk to daemon`, the host may not use `chronyd` or the daemon is stopped; that **does not by itself prove the clock is wrong**. In standard Kubernetes, containers share the node kernel's wall clock, yet logs may be formatted per process timezone and ingested by collectors later; verify the **actual node and runtime environment**.

### When Hosts Are VMs, Containers, or Cloud Nodes

- **VM:** time sync may be managed by hypervisor agents, guest NTP, or cloud mechanisms; if multiple sync mechanisms run, check policy so steps/drifts are not misattributed.
- **Container:** standard Linux containers share the node kernel's wall clock, though timezone files/env vars and logging behaviors vary. Do not treat `date` inside one pod as proof all Kubernetes nodes are synchronized.
- **Appliance/LB/firewall:** may have its own NTP settings and log buffers; check clock health on the **device itself** via its read-only interface.
- **Capture TAP/sensor:** timestamps may come from a sensor/hardware clock separate from the router's clock, even on the same link.

## 8. Checking Time Synchronization on Windows (Read-Only)

Run in PowerShell on the **Windows host running the app or collecting logs**:

~~~powershell
# Local wall clock and UTC formatted with timezone offset
(Get-Date).ToString('o')
(Get-Date).ToUniversalTime().ToString('o')

# Windows Time source status
w32tm /query /status
w32tm /query /source
w32tm /query /peers

# If authorized to sample against the organization's time server (example name)
w32tm /stripchart /computer:time.internal.example.test /samples:5 /dataonly
~~~

`w32tm /stripchart` takes network samples against the specified server **without resetting the clock**. Sampled offsets reflect the network path and server used; they do not prove millisecond accuracy across every cluster member. Domain-joined Windows hosts may follow a different time hierarchy than standalone hosts.

**Do not run** `w32tm /resync`, change the time source, or edit the NTP registry during evidence collection unless assigned a change: those are **state-mutating actions**. When large offsets appear, record the untouched state, capture logs, and open time-sync remediation via change control.

## 9. Normalizing Timelines Across Evidence Sources

Suppose you must align logs from an **application (APP)**, **gateway packet capture (GW)**, and **reverse proxy (PROXY)**. These illustrative systems already log UTC, yet still exhibit **clock offsets**. Define:

\[
\Delta_i = C_i - T
\]

Where `C_i` is the wall-clock time recorded by source `i`, and `T` is the reference time (estimated true UTC). Thus:

\[
T_{\mathrm{estimated}} = C_i - \Delta_i
\]

- **`Δ > 0` (fast clock):** raw timestamp is **greater than** reference time, so **subtract offset** when adjusting.
- **`Δ < 0` (slow clock):** raw timestamp is **less than** reference time, so **add the magnitude back** when adjusting.
- Offset is an **estimate with uncertainty**, not a day-long constant; if clocks drift or step, measure near the incident window.

### 9.1. APP – GW – PROXY Correlation Example

Suppose three offsets are measured close to the incident time:

| Source | Offset per `C−T` definition | Assumed uncertainty |
| --- | ---: | ---: |
| APP | **−800 ms** (slow clock) | ±20 ms |
| GW | **+250 ms** (fast clock) | ±10 ms |
| PROXY | **+1,300 ms** (fast clock) | ±30 ms |

Values below are **simulated numbers** for skill practice, **not derived from a specific NTP config**:

| Log/event | Raw timestamp (source UTC) | Adjustment | Estimated UTC time |
| --- | --- | --- | --- |
| APP: started request `r-701` | `12:00:09.200` | `+0.800 s` | **12:00:10.000** |
| GW: saw SYN to proxy | `12:00:10.270` | `−0.250 s` | **12:00:10.020** |
| PROXY: saw ingress SYN | `12:00:11.330` | `−1.300 s` | **12:00:10.030** |
| PROXY: emitted HTTP 504 after upstream timeout | `12:00:13.400` | `−1.300 s` | **12:00:12.100** |
| APP: received HTTP 504 | `12:00:11.340` | `+0.800 s` | **12:00:12.140** |

If you sorted raw logs, you might think APP received 504 **before** PROXY emitted 504 because `11.340 < 13.400`. After adjusting per source, the expected sequence makes sense: the proxy emitted the error at `12:00:12.100`, and the client received it at `12:00:12.140`.

**Valid conclusion from this dataset:** request start, SYN, and HTTP 504 align into a **temporally consistent** timeline. You **cannot yet conclude** whether routing, firewall, or backend caused it from this table alone; upstream logs, packet flows, result codes, and request IDs are needed.

### 9.2. Do Not Turn Estimates into Absolute Truth

If APP has ±20 ms uncertainty, an adjusted event at `12:00:10.000` represents an approximate interval from `12:00:09.980` to `12:00:10.020` under the assumed error model. A GW event at `12:00:10.020 ±10 ms` overlaps APP's range; these two timestamps alone cannot **prove absolutely** which happened first without packet-ordering or ID evidence.

If clock skew is **1.3 seconds** while the failure lasts **50 ms**, ignoring offsets can completely invert event ordering. Conversely, if both sources are tightly synced yet one log has a **200 ms queue flush delay**, accurate clocks still are not enough: you must know whether timestamps reflect **event occurrence** or **batch log flush**.

### 9.3. When Reliable Adjustment Is Impossible

Do not assume `Δ=0` for a host lacking time data. Instead:

1. Preserve **raw timestamps** and original timezones.
2. Note which sources lack time-sync evidence, provide conservative bounds if known, or mark "unknown."
3. Rely on **intrinsic causal order** such as matching TCP 4-tuple, sequence/ACK numbers, request/trace IDs, HTTP exchanges, and logs on the **same host**.
4. Compare **broader** time windows instead of concluding down to milliseconds.
5. State "correlated within window X; exact ordering between the two sources unverified" where appropriate.

## 10. Link Events by Exact Transaction Flow, Not Just Same Second

Even with perfectly synced clocks, a proxy can handle thousands of requests per second. **Two logs sharing a timestamp are not guaranteed to be the same flow.**

~~~mermaid
flowchart LR
    C["App request ID r-701<br/>source IP:ephemeral port"] --> F["Firewall/NAT<br/>pre-/post-NAT 4-tuple"]
    F --> P["Ingress/Proxy<br/>request ID, connection ID"]
    P --> B["Backend<br/>trace/span ID"]
    C -. "Correlate UTC event + uncertainty" .-> P
    F -. "TCP seq/ACK, timestamp" .-> B
~~~

Correlation keys ranked by practical strength:

| Source | Correlation key | Warning |
| --- | --- | --- |
| App/HTTP | Request ID, trace ID/span ID, URL/operation, remote peer | One request may retry, opening multiple TCP connections |
| TCP/pcap | Source IP:port ↔ dest IP:port, protocol, TCP sequence/ACK, TCP timestamps if present | NAT/LB alters tuples; ports get reused later |
| Firewall/NAT | Session/connection ID, original/reply tuple, NAT mapping, rule ID | Session **close** logs emit at close time while summarizing earlier packets |
| DNS | Query ID, qname/qtype, resolver, TTL, answer, client | DNS caching may prevent a query from occurring at request time |
| Routing | Prefix, VRF, next hop, neighbor, add/delete/replace events | A RIB route change does not always change the FIB immediately |
| TLS | SNI, cert fingerprint, handshake outcome, connection ID/endpoint | TLS 1.3 encrypts many handshake fields; captures alone cannot verify chains |
| HTTP proxy/LB | Upstream address, request ID, `upstream_time`, status, retry count | One request may trigger multiple upstream attempts; match each attempt |
| Centralized logs | Source host + event timestamp + ingestion timestamp | Index time never replaces event time |

**Correlate by flow first, then align time.** For instance, a firewall log `DROP tcp src 10.50.1.22:52346 dst 10.60.20.15:443` links much more strongly than `DROP tcp dst 10.60.20.15:443` without a source port when 2,000 concurrent connections exist. When NAT rewrites source IP:port, match the translation mapping in the exact time window; never match pre-NAT tuples directly against post-NAT tuples as if they were identical.

### Do Not Forget the Monitoring Pipeline's Own Clock

Prometheus/collector metrics carry the **scrape** or exporter timestamp, which can differ from actual packet times. Late alerts caused by evaluation intervals do not mean the incident started when the alert fired. Log shippers can buffer for minutes; distributed traces may record start/end per process clock and break when nodes drift. Record time sources and **sampling intervals** rather than forcing every datapoint onto a falsely unified timestamp.

## 11. Investigation Example: Baselines Prevent Misattributing Network Faults

An API has telemetry scoped to **app clients at site A → specific VIP over VPN X**, same version and request type. The table below is **completely simulated**:

| Metric | Same-hour baseline (p95) | Incident window (p95) | Notes |
| --- | ---: | ---: | --- |
| DNS lookup | 18 ms | 20 ms | No significant change in sample |
| TCP connect phase | 35 ms | 40 ms | Similar to baseline; no clear handshake issue |
| TLS phase | 70 ms | 75 ms | Measured minus TCP mark per defined test |
| HTTP first-byte wait | 150 ms | 3,500 ms | Sharp increase |
| HTTP 5xx rate | 0.1% | 8.0% | Clear anomaly |
| Request rate | 120 req/s | 130 req/s | Nearly equal load, though concurrency still needs checking |

Interpretation:

1. **DNS/TCP/TLS milestones show no major rise**, so do not edit DNS records, firewall rules, or certificates just because HTTP is slow.
2. **TTFB/HTTP errors jumped sharply** → prioritize proxy/backend queues, upstream timeouts, retries, DB, and resource counters; still verify whether packet loss/data retransmissions happened **after the TCP handshake**.
3. If the proxy logged 504 at `12:00:12.100Z` while the backend logged a slow query at `12:00:13.000Z`, **synchronize clocks** before ordering them. A backend log timestamped later due to ingestion lag or clock skew may actually have occurred earlier.
4. If site B stays healthy at the same time, compare A vs. B sources/routes/proxies and backend selection. Do not conclude all sites are failing from one group.

**Remember:** HTTP-phase p95 is computed over a specific request set and its durations; if per-phase percentiles come from **different requests**, you cannot add them to derive total-request p95. Percentiles are **not additive** that way.

## 12. Hands-On Practice: Building a Baseline and Adjusting Three Log Sources

### Part A — Short Baseline from Simulated Data

Suppose 10 total HTTP duration values (ms) fall in a normal window:

~~~text
90, 95, 96, 97, 98, 99, 102, 104, 110, 390
~~~

During the incident window:

~~~text
95, 96, 98, 100, 110, 280, 310, 330, 2_800, 3_600
~~~

Answer:

1. What are the medians of the baseline and incident windows? Should the single 390 ms value be treated as "baseline is always 390 ms"?
2. Can you report p99 for both 10-sample sets as a reliable threshold?
3. If `GET /health` and `POST /report` are mixed in both lists, is concluding "the network is slow" reliable?

**Suggested answers:**

- Baseline median = `(98+99)/2 = 98.5 ms`; incident median = `(110+280)/2 = 195 ms`. The distribution appears shifted; collect more same-type samples/groups to verify.
- 390 ms is an outlier in the baseline list; record max/tail and context rather than picking it as the sole "normal value."
- With 10 samples, p99 is unstable; separate by operation/payload/site before computing and verify on a representative dataset.

### Part B — Fixing Log Order Using Clock Offsets

Suppose:

~~~text
APP clock slow by 0.800s (Delta_APP = -0.800s), uncertainty ±20ms
GW clock fast by 0.250s (Delta_GW = +0.250s), uncertainty ±10ms
PROXY clock fast by 1.300s (Delta_PROXY = +1.300s), uncertainty ±30ms

APP    12:00:09.200  request r-701 started
GW     12:00:10.270  SYN seen
PROXY  12:00:11.330  SYN seen
APP    12:00:11.340  HTTP 504 observed
PROXY  12:00:13.400  HTTP 504 emitted
~~~

Questions:

1. Reorder the events using adjusted time.
2. Why does raw `APP 12:00:11.340` not mean the client received HTTP 504 before the proxy emitted it?
3. Can you conclude the SYN traveled APP → GW → PROXY from those three timestamps alone without matching 4-tuples?
4. If the gateway timestamp uncertainty were ±400 ms instead of ±10 ms, could you assert GW definitely saw SYN before PROXY?

**Suggested answers:**

- APP started `12:00:10.000Z` → GW saw SYN `12:00:10.020Z` → PROXY saw SYN `12:00:10.030Z` → PROXY emitted 504 `12:00:12.100Z` → APP received 504 `12:00:12.140Z`.
- APP is 0.8 s slow; PROXY is 1.3 s fast. Raw marks are not on the same reference axis.
- Proving it is the **same SYN** requires 4-tuple/sequence/packet data or NAT mappings and request IDs. Moreover, 20–30 ms gaps with uncertainty bounds can overlap, so fine ordering still needs flow evidence.
- With ±400 ms uncertainty on GW, you **cannot** prove GW vs. PROXY ordering at a 10 ms scale from timestamps alone; captures/causal links and reliable time sources are required.

### Part C — Drafting the Incident Record

Write 5–8 sentences covering: *observation*, *normal baseline*, *change during incident*, *clock confidence*, *competing hypotheses*, and *next test*. A solid summary statement:

> **Observation:** At site A, requests to the same endpoint saw median latency rise from 98.5 ms to 195 ms across two 10-sample windows. Three log sources were adjusted using hypothetical offsets; the proxy logged HTTP 504 before the client received it. **Limits:** small sample count, overlapping clock uncertainties for closely spaced events, and 4-tuple/trace IDs not yet fully correlated. **Next steps:** match request IDs against upstream logs, TCP retransmissions, and queue/backend timings before modifying network policies.

## 13. Common Analysis Mistakes

| Mistake | Why it is wrong | Right approach |
| --- | --- | --- |
| "30 ms RTT is higher than 10 ms, so network is broken" | No baseline for matching source/dest/path and load cycle | Compare distributions for the same flow/site/time window |
| "Five passing requests are a baseline" | Too few samples; misses tails and bursts | Report `n=5`, treat as smoke test; gather representative data |
| "Every machine logs `+07:00`, so they are synced" | Timezone does not reflect clock offset | Check NTP/chrony/Windows Time and actual skew |
| "Just convert to UTC to order events" | Clock drift and event-vs-ingest lag can still invert order | Record offsets/uncertainty, event-time semantics, and causal keys |
| "`chronyc` says synchronized, so offset is 0 ms" | NTP estimation/adjustment has uncertainty; sources/polls vary | Read tracking/source health and error bounds near failure time |
| "Log timestamps have 6 decimals, so accuracy is microsecond" | Display precision does not guarantee system clock accuracy | Measure/record uncertainty and timestamp source |
| "p95 DNS + p95 TCP + p95 TLS = p95 total" | Percentiles come from different requests and do not add like means | Compute total per request, then percentile across the same set |
| "Two events in the same minute mean one caused the other" | Lacks flow correlation, clock sync, and boundary evidence | Match request IDs, 4-tuple/NAT, packet sequences, and per-hop logs |
| "Firewall session-close log time is when the first packet dropped" | Many logs are summary/close events | Check event type/time fields, rule counters, and pcaps |
| "No SYN in capture means SYN was never sent" | Could be wrong NIC, namespace, filter, offload, or time window | Verify capture point/route/proxy and capture concurrently |
| "Got HTTP 200 so every network layer is healthy" | Only one request, possibly via a different IP/proxy | Record remote IP, SNI, source, route, and expand controlled tests |
| "Adjust clock mid-investigation to align logs easier" | Alters time evidence and can disrupt applications | Capture current state first; adjust via change process and re-verify |

## 14. Evidence Collection Checklist and Template

### Pre-Conclusion Checklist

1. **Scope:** pinpointed exact source host/pod/namespace, hostname, actual destination IP, port, IPv4/IPv6, proxy/VPN, site, and request group.
2. **Baseline:** matching reference window, `n`, request rate, p50/p95/p99 when sufficient samples exist, error rate, RTT/loss, and DNS/TCP/TLS state.
3. **Time:** UTC ISO 8601 with offset; time-sync source and status on every involved host/device.
4. **Timestamp semantics:** event time or log ingestion time? Which device timestamped the packet capture? Did duration use monotonic or wall clock?
5. **Uncertainty:** offset/uncertainty recorded per source; can closely spaced events overlap within error bounds?
6. **Flow identifiers:** request ID/trace ID, TCP 4-tuple, NAT translation, SNI, DNS answer, backend node.
7. **Failing layer:** DNS/route/TCP/TLS/HTTP; which last hop has proof of success, and where did failure begin?
8. **Post-remediation check:** re-tested with identical method and context without unrecorded condition changes.

### Reusable Incident Timeline Template

~~~text
Incident ID / owner / open-close timestamps (UTC):
Symptom, scope across client/site/VPN/protocol:
Endpoint: hostname/URL, remote IP, port, SNI, backend/region:
Baseline period (UTC), measurement method, sample count, workload type:
Baseline DNS / TCP / TLS / HTTP / loss / route / error rate:
Incident measurement period (UTC), n, p50/p95/p99, error rate:
Source host/node, timezone, NTP source/status, offset, and uncertainty:
Application: raw event time, event vs ingestion, request ID:
Proxy/LB: raw time, UTC-normalized, upstream IP, status, retries:
Firewall/NAT: session ID, original/reply tuple, rule, event time:
Router: prefix, next hop, VRF, route/BFD events, clock source:
Packet capture: interface, host clock, raw timestamp, 4-tuple, TCP seq:
Normalized timeline, confirmed ordering, and uncertain ordering:
Last hop with success evidence; first hop observed failing:
Hypotheses and evidence refuting/supporting each hypothesis:
Approved change, post-fix verification method, rollback:
Missing data points, owner, conclusion with confidence level:
~~~

### Transparent Conclusion Report Example

> **Baseline:** Over 7 normal days for the same endpoint/site/time-of-day and request type, HTTP total p95 was 180 ms and HTTP 5xx rate was 0.1%; preserve `n` and raw dashboard sources.
>
> **Incident:** From `2026-12-08T03:12:00Z` to `03:17:00Z`, p95 rose to 3.5 seconds and 5xx climbed to 8%. DNS/TCP/TLS phases did not rise proportionally within the same group; routing and TLS are not ruled out absolutely, yet lack evidence as the primary cause.
>
> **Time correlation:** APP, GW, and PROXY have different clock offsets. The timeline adjusted for offsets/uncertainties near the incident window shows the proxy logged HTTP 504 before the app received the error. Events closer together than uncertainty bounds are not strictly ordered.
>
> **Next step:** Use request/trace IDs to link proxy 504s with backend queues, retries, and TCP captures; inspect retransmission/route counters if data loss remains plausible. Only propose routing, firewall, or timeout edits once the failure boundary is established.

## 15. Key Takeaways

A **reliable baseline** must be a metric distribution in the **exact context**: source, destination, path, load, time window, tool, and sample size. A **reliable timeline** must include **timestamps, timezones, clock sync state, offset definitions, uncertainty bounds, and transaction correlation keys**. Missing either one can make an operator "find the root cause" solely by comparing mismatched groups or sorting skewed logs.

Concise practical workflow: **lock flow and scope → build DNS/IP/TCP/TLS/HTTP baseline → check NTP/chrony/Windows clocks per source → save raw timestamps and normalize UTC/offsets → correlate request ID/4-tuple/packets → flag uncertain intervals → compare against normal metrics → draw evidence-backed conclusions and re-verify post-fix**. This is the foundation for isolating network faults instead of changing configs by guesswork.
