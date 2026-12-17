# Designing Repeated Checks with Timestamps and Execution Conditions

A user reports: "The application occasionally has connection errors—roughly every few minutes a request fails." An engineer runs `ping` once, gets a reply, and concludes the network is normal. Two hours later, the incident repeats right when a backend is replaced, a BGP route flips, or a load balancer selects a different IP address. Because **intermittent failures** may exist only in a very short window or under a specific set of conditions, a single test rarely provides strong enough evidence.

This lesson teaches how to **design repeated checks with timestamps and execution conditions**: measure the exact application flow, record reliable timestamps, capture network state and configuration alongside each sample, distinguish real failures from measurement-tool errors, and bound the impact on the system. Instead of running commands continuously on a hunch, learners will form a **measurement experiment with hypotheses, control samples, outcome criteria, sampling schedules, a request budget, and stop rules**.

This is a lesson in the **Intermittent Failures** chapter of the **NETWORK_TROUBLESHOOTING** module. The practical scope runs from identifying symptoms, source/destination, and impact, through DNS, IP/routing, TCP, TLS, and HTTP/gRPC; combining logs, packet captures, and metrics to isolate the issue. The overarching principle is: **measure and verify first—do not change configuration by guesswork**.

> **Operational safety:** test only against authorized services, sources, and endpoints. Prefer `GET /health` or an action **confirmed by the owner to have no side effects**. Set maximum counts, duration, concurrency, timeouts, and total traffic; do not scan ports/subnets, download large files, create repeated orders/transactions, flood production services, or run path-disruptive tests. Logs must store only necessary metadata; avoid URLs with tokens, Authorization headers, cookies, personal data, or unapproved private IPs/hostnames. Example IPs use documentation ranges and illustrative outputs, not real systems.

## 1. Learning Outcomes

After this lesson, you will be able to:

1. Translate "intermittent failure" into an **observable definition** with source, destination, protocol, conditions, and time window.
2. Formulate **falsifiable hypotheses** and choose repeated measurements to distinguish DNS, IP/routing, TCP, TLS, HTTP, and application layers.
3. Build a **traffic matrix** and execution-condition table: source IP/node/namespace, destination hostname/IP, IPv4/IPv6, proxy, interface, route, Wi-Fi/VPN, load, version, backend.
4. Design measurement schedules using **fixed intervals, bounded jitter, event triggers**, and stratified sampling, with timeouts and stop rules.
5. Record **UTC wall-clock time**, monotonic time for durations, timezones, clock synchronization, and timestamp accuracy.
6. Structure CSV/JSONL logs as **one record per attempt**, separating exit code, DNS time, TCP connect, TLS, TTFB, HTTP status, peer IP, and network context.
7. Use `curl`, `getent`/`dig`, `ip`, `ss`, `ping`, `tcpdump`, or PowerShell according to permissions and understand each tool's limitations.
8. Establish **controls** at the same time across multiple sources/destinations, comparing resolved IP/backend, new vs. reused connections, IPv4/IPv6, proxy paths, and different layers.
9. Analyze error rates, confidence intervals, burst/run lengths, temporal patterns, latency percentiles, and warnings about sampling bias.
10. Correlate test sequences with server/proxy logs, DNS records, route changes, conntrack, packet captures, deployments, and the incident timeline.
11. Present conclusions with **evidence levels and limitations**, avoiding inferring "no error" just because a failure sample was not caught.
12. Hand over a repeatable, approved measurement plan with a time limit, cost budget, and proper rollback/cleanup.

## 2. How Do Intermittent Failures Differ from Continuous Failures?

**Continuous failure:** nearly every equivalent test fails; a capture during the incident is very likely to observe it. **Intermittent failure:** success/failure varies over time, by flow, or by system state. A user may experience a small yet very disruptive error rate: 1 in 50 transactions failing, or a 10-second timeout after every leader election.

| Failure Pattern | Example | What Must Be Designed in Measurement? |
| --- | --- | --- |
| Random/rare | 1–2% TCP connect timeout | Many samples, clear denominator, and confidence interval |
| Burst | 20s of errors every 15 minutes | Long enough observation, detailed timestamps, window around events |
| Per-endpoint | Only backend B has a wrong TLS cert | Log `remote_ip`, backend identity, load balancer decision |
| Per-source | Only Pods on node X or Wi-Fi AP Y | Synchronized testing across multiple vantage points |
| Per-family | IPv6 fails, IPv4 succeeds | Record A/AAAA, `-4`/`-6` when permitted |
| Per-size | Small GET succeeds, large response hangs | MTU/PMTUD, TCP retransmits, exact body size |
| Per-session | New TLS handshake fails, pooled connection works | New vs. existing connections, cert/CA rotation |
| Per-load | Peak hours 503/504, off-peak 200 | Concurrency/backend queues, request rate |
| Per-change | Errors during deploy, failover, rekey | Correlate timeline events with attempts |
| Per-DNS/cache | Only after TTL expiry, another resolver returns a bad IP | Resolver/TTL/answer, query vs. connection behavior |

**A single 200 result or good ping does not disprove a low-rate incident.** Conversely, a single 503 does not prove transport network failure: it could be an upstream app or gateway error.

## 3. Reasoning Flow: From a Bug Report to an Evidence Chain

```mermaid
flowchart TD
    S["Report: occasional timeout"] --> O["Lock flow, symptom, and window"]
    O --> H["Distinguishable hypotheses"]
    H --> D["Design schedule + controls + budget"]
    D --> R["Each attempt: timestamp + context + outcome"]
    R --> C["Correlate metrics, logs, route/DNS/deploy events"]
    C --> E{"Do failures show a pattern?"}
    E -->|Yes| P["Isolate layer/hop/condition with evidence"]
    E -->|Not yet| L["State limitations, adjust design safely"]
    P --> A["Hand off to owner + post-change verification"]
    L --> A
```

**Sound reasoning path:** "In 120 read-only GETs from Pod A, 8 had TCP connect timeouts, all 8 coincided with DNS resolving to backend B's IP, while Pod B calling IP A succeeded" is concrete evidence; one must still rule out proxy/route issues and check backend B logs to name the root cause. Saying "the network works sometimes and fails sometimes" is not reproducible.

## 4. Locking the Unit of Observation: What Does One Attempt Mean?

An **attempt** is a single test with its own identity, initial conditions, start timestamp, final outcome, and timeout budget. Avoid calling "one command" "one attempt" when the command performs internal redirects or retries.

For example:

- A single `curl` invocation can trigger a DNS query (or use cache), a TCP connection, a TLS handshake, an HTTP request, and redirects if `-L` is enabled.
- HTTP clients have automatic retries; one app request may generate **multiple upstream attempts**.
- In HTTP/2, a single TCP/TLS session can carry many streams; a new request does not mean a new connection.
- A proxy/gateway may generate an HTTP response on behalf of the app.
- Java/Go/curl DNS cache behaviors differ; if intending to test a fresh DNS lookup, you must actually invoke a resolver/tool and record cache state.

An experimental definition should separate:

1. **Probe run**: a single script/observation execution with a unique `run_id`.
2. **Scheduled slot**: the planned execution timestamp.
3. **Client attempt**: an API call/command invocation with its own `attempt_id`.
4. **Network connection attempt**: each SYN/TLS handshake if the client opens a new one.
5. **HTTP upstream attempt**: the number of proxy/client retries to the backend, if any.
6. **Response observation**: the final outcome seen by the client.

One record per client attempt does not automatically represent the full retry chain; record retry config/attempt counts if known.

## 5. Traffic Matrix: Measure the Exact Flow That Failed

| Field | Example | Why It Matters |
| --- | --- | --- |
| Run ID | `IF-TEST-001` | Separates test runs and control datasets |
| Client/source | `checkout-0`, namespace `shop` | Fixed vantage point |
| Source node/interface | `worker-a/eth0` | Distinguishes node/path issues |
| Source IP / VRF | `10.244.1.20` / tenant-VRF | Route/policy/source selectors |
| Destination DNS | `payments.shop.svc.cluster.local` | Need to know resolver/answer |
| Actual destination IP | `10.96.5.17` or `10.244.9.31` | Service VIP, proxy, selected peer |
| Port/protocol | TCP/443/HTTPS | Do not equate ping with HTTPS |
| HTTP method/path | `GET /health` | Approved read-only endpoint |
| IP family | IPv4, IPv6 | Happy Eyeballs/AAAA/routes differ |
| Proxy path | Direct/egress proxy/mesh sidecar | Different TLS peer and route |
| Expected backend | v2, zone B | Detects misrouting |
| Retry/pool | Disabled in probe / unknown | Keeps HTTP attempt denominator meaningful |
| Test trigger | 10 seconds / event-aligned | Sampling strategy |
| Success criterion | HTTP 200 + body/expected result | Not just TCP "open" |
| Time window | UTC begin/end | Correlates route/deploy/log events |

**If you only test from a jump host while users fail inside a Pod**, the results are not equivalent. Vantage point, DNS resolver, source IP, proxy variables, policy, and route must all be recorded explicitly.

## 6. Formulating Testable Hypotheses

Every good hypothesis predicts **a distinct observation**:

| Hypothesis | Prediction If True | Control to Rule Out |
| --- | --- | --- |
| H1: DNS returns a bad IP | Failures cluster when resolved IP = B | Query each IP with proper Host/SNI; check app B logs |
| H2: IPv6 route flaps | IPv6 attempts fail while IPv4 succeeds in the same window | `curl -4` / `-6` when permitted |
| H3: LB selects an unhealthy backend | 5xx/RST tied to upstream host or zone | LB logs, approved direct backend test |
| H4: Stateful firewall/conntrack full | New TCP SYNs fail when insert_failed/drop counters rise | Existing connections stay healthy, firewall/CT logs |
| H5: TLS cert renewal drifts across replicas | New handshakes to replica B fail PKIX | Cert fingerprint/SNI per peer, pooled vs. new |
| H6: MTU black hole | Small GETs succeed, large responses hang | Packet size/MSS/ICMP PTB, server logs |
| H7: BGP/failover convergence | Failures align with route change/next-hop shift | Time-correlated FIB/BFD/BGP/pcaps |
| H8: App queue/DB | TCP/TLS succeed; TTFB spikes before 504 | Backend traces, queue/CPU/database metrics |

Do not pack multiple changing variables into a single test and treat the result as causal. When proving one factor, try to **hold the remaining conditions constant** or record them to stratify the data.

## 7. Execution Conditions Must Be Recorded at the Same Time

"Network conditions" are not just the server IP. The following factors can change right before each attempt:

- Node/Pod/container version and network namespace, interface, Wi-Fi SSID/BSSID, VPN connected state (if applicable).
- Active resolver, A/AAAA answer, DNS TTL/cache, search domain.
- Source/destination IP, port, IP family, route next hop, VRF/table, redacted proxy variables.
- TLS SNI/ALPN/version, certificate fingerprint/serial, mTLS identity (only permitted metadata).
- Backend instance/pod/zone/load balancer target, upstream pool version.
- Connection reuse/new connection and HTTP/2 multiplexing, retry policy.
- Application release/config revision, feature flag, rolling deploy.
- Host CPU, memory, GC pauses, file descriptors, conntrack counts if relevant.
- Network loss/RTT/queue, BGP/BFD/SD-WAN route, firewall deny counters.
- Time of day, traffic peak/off-peak, cron jobs, certificate refresh, DHCP/lease expiry.

Everything cannot be collected **every second** without the measurement tool affecting the workload. Split into **run-fixed context**, **attempt-varying context**, and **change-only events**. If a context field cannot be observed, record `unknown`—do not guess.

## 8. Standard Log Schema: One Line per Attempt

For comparability, each record should have a consistent schema and clear units:

```json
{
  "schema_version": 1,
  "run_id": "IF-TEST-001",
  "attempt_id": 17,
  "scheduled_at_utc": "2026-12-08T09:15:00.000Z",
  "start_at_utc": "2026-12-08T09:15:00.042Z",
  "end_at_utc": "2026-12-08T09:15:02.058Z",
  "duration_ms_monotonic": 2016,
  "source_id": "checkout-0@worker-a",
  "destination_name": "payments.shop.svc.cluster.local",
  "destination_port": 443,
  "protocol": "https",
  "ip_family": "ipv4",
  "resolver_answer": "10.96.5.17",
  "actual_remote_ip": "10.96.5.17",
  "connection_mode": "new",
  "proxy_mode": "direct",
  "http_status": null,
  "tool_exit_code": 28,
  "failure_stage": "tcp_connect_timeout",
  "dns_ms": 6,
  "tcp_connect_ms": null,
  "tls_handshake_ms": null,
  "ttfb_ms": null,
  "result": "fail",
  "context_revision": "netctx-09",
  "notes": "connect timeout; not an HTTP status"
}
```

This is an **illustrative schema**, not default `curl` output. In practice some fields cannot be measured: use `null`/`unknown` instead of `0`. `duration_ms_monotonic` should be measured with a monotonic clock if supported by the tool; UTC timestamps are used to align with other logs. `tool_exit_code=28` in `curl` usually indicates a timeout, but **not every timeout is a TCP connect timeout**; without stage evidence, assign `timeout_stage_unknown`. Set `http_status=null` when no HTTP response was received—do not assign `500`.

## 9. Designing Small CSV Tables and JSONL Log Requirements

For simple logs, CSV is sufficient when fields are explicit:

```csv
run_id,attempt_id,start_utc,source,host,remote_ip,exit_code,http_code,time_dns_s,time_connect_s,time_appconnect_s,time_starttransfer_s,time_total_s,result
IF-TEST-001,1,2026-12-08T09:15:00.042Z,checkout-0,payments.shop.svc.cluster.local,10.96.5.17,0,200,0.006,0.015,0.052,0.140,0.145,success
IF-TEST-001,2,2026-12-08T09:15:10.036Z,checkout-0,payments.shop.svc.cluster.local,,28,000,0.005,0.000,0.000,0.000,2.001,fail
```

**Meaning of `curl -w` timings:**

- `time_namelookup`: timestamp when DNS/name lookup completed, measured from the start of the attempt.
- `time_connect`: timestamp when the TCP (or equivalent transport) connection completed.
- `time_appconnect`: timestamp when the TLS/SSH application-level handshake completed, if applicable.
- `time_starttransfer`: timestamp when the first response byte began arriving (TTFB per curl).
- `time_total`: total elapsed time.

These are **cumulative timestamps from the start**, not independent segment durations. If you need to isolate "TLS duration," compute `time_appconnect - time_connect` when both timestamps genuinely exist and the path has no ambiguous multi-proxy/hop behavior. A value of `0` may mean "no data / milestone not reached" depending on the field and curl version—**do not treat `0 ms` as instant TCP/TLS success**. Record `curl --version` and platform when comparing across hosts.

**JSONL** is convenient for many context fields: each line must be **one complete JSON object**, appended with a newline, without inline multiline stack traces. Avoid high-cardinality Prometheus labels for `attempt_id`/`request_id`; keep those keys in logs/traces while using bounded dimensions for metrics.

## 10. Clocks: Absolute Time and Duration Are Not the Same

To correlate two hosts, you need **UTC wall-clock time**. To measure execution duration within a single process, prefer a **monotonic clock**, because wall clock can jump during NTP adjustments, VM suspends, or operator clock changes. Do not compute latency by subtracting two UTC timestamps across two machines without proving clock sync / clock offset.

| Time Type | Used For | Risks |
| --- | --- | --- |
| UTC wall-clock `2026-12-08T09:15:00Z` | Correlating incidents, logs, deploy/BGP events | NTP steps, clock skew, timezones |
| Monotonic elapsed ms | Duration of an attempt in the same process | Cannot compare epochs across processes/reboots |
| Scheduled slot timestamp | When the run was supposed to start | Scheduler delay when CPU is busy or prior probe is unfinished |
| Actual start/end UTC | When measurement actually ran | Skew if clock changes mid-run |
| Server log timestamp | Matching requests/traces | Different server clock, log pipeline lag |

**Why record both `scheduled_at` and `actual_start`?** If you set a 5-second interval but one attempt times out at 8 seconds, a sequential script will run late. Without recording scheduling drift, an engineer might assume failures fall on an exact 5-second cadence and misjudge the periodicity.

### 10.1. Clock Synchronization Is a Measurement Condition

On Linux, if the system uses these tools, the owner can inspect:

```bash
date -u '+%Y-%m-%dT%H:%M:%SZ'
timedatectl status
# If chrony is used and permitted:
chronyc tracking
```

Not every machine has `timedatectl`/`chronyc`; in containers, the clock is usually shared with the host kernel. Never change production system time or NTP configuration just to serve a test. Record `clock_sync_status`, offset estimate, and uncertainty level. For example, if the client clock is 480 ms ahead of the server: a packet at `09:15:00.100Z` on the client and `09:14:59.700Z` on the server can still belong to the same flow.

## 11. Defining Outcome: What Is a "Fail"?

Define criteria **before running**, avoiding changing definitions after seeing the data.

| Stage | Success | Named Failure | Uncertain State |
| --- | --- | --- | --- |
| DNS | Expected A/AAAA answer per contract | NXDOMAIN/SERVFAIL/timeout | Cached DNS response, unverified resolver |
| IP/routing | Route to expected next hop and proper peer flow | Evidenced network unreachable/blackhole | Ping gets no reply but ICMP is blocked |
| TCP | SYN/SYN-ACK/ACK complete | Connect refused, SYN timeout | Tool timeout with unknown stage |
| TLS | Handshake and cert/hostname verification complete | TLS alert, PKIX, no cipher | Encrypted capture missing logs |
| HTTP | Status/body meets contract | 5xx/4xx or wrong body per contract | Unclassified 302 redirect |
| gRPC | `grpc-status=0` and valid business response | Nonzero gRPC status/deadline | HTTP 200 but trailers unchecked |
| Data/performance | Latency under defined SLO threshold | Latency above threshold, wrong body hash | Single slow run due to cold start |

**Two concepts to separate:** `availability failure` (timeout/error code) and `latency degradation` (slow but completed). During failover, both may occur. An HTTP 200 response coming from the **wrong backend/version** is also a failure if the contract requires a specific backend; record backend identity/route evidence.

## 12. Choosing Interval, Duration, and Bounded Sample Count

There is no single right interval for every incident. Choose based on the **failure's variation timescale**, SLO, and production limits:

- Failure lasting 20 seconds on an event every 15 minutes: a 10-second test has a chance of catching several samples in the burst if the schedule is not phase-locked badly.
- Very brief 200 ms failure: a 10-second probe will likely miss it; prefer existing app request logs, high-resolution telemetry, event-triggered traces, or captures instead of cranking `curl` up to thousands of RPS.
- Backend-dependent failure: testing from different sources/destinations may help more than increasing frequency from one source.
- Deploy-time failure: the schedule should span before/during/after deploy and save versions/events; no need to measure indefinitely.

### 12.1. Illustrative Sample Budget

Suppose an approved read-only GET runs **every 10 seconds** for at most 30 minutes, with a 4-second timeout, concurrency 1, and no retries:

- Maximum scheduled attempts: \(30\times 60/10=180\).
- If each response is at most 2 KiB, max response body data is ~360 KiB; TLS/TCP/DNS/log overhead must also be considered.
- If the HTTP health endpoint makes DB calls or billing side effects, backend cost can still be significant despite a small body.
- If 30 minutes show no errors, **you cannot conclude the error rate is 0** or "the service is always healthy"; samples may have missed the timing.

Timeout must be shorter than the interval if you want one attempt per sequential slot. If an attempt exceeds the interval, choose **skip missed slots** or log drift—do not build an unbounded backlog/concurrency to "catch up." In production, apply a rate budget across the **team's total probe volume**, not just one script.

## 13. Fixed Intervals, Jitter, and Aliasing

A schedule of `10:00:00, 10:01:00, 10:02:00...` can **consistently miss** a 5-second failure occurring at `hh:mm:30`. This is **temporal sampling aliasing**: an interval long enough or phase-locked with the failure can severely skew observations.

| Sampling Method | Pros | Pitfalls and Limitations |
| --- | --- | --- |
| Fixed interval | Easy comparison, predictable cost | Can phase-lock with cron/failover; misses short bursts |
| Jittered interval | Reduces risk of matching a fixed period | Loses exact timestamps; must log actual start |
| Event-triggered | Focuses on deploy/BGP flap/DNS change | No pre-event baseline unless prepared beforehand |
| Stratified sampling | Compares peak/off-peak, nodes/versions | Overall rate requires stratum weights |
| Passive traffic measurement | Low extra load and covers real requests | Sampling, proxy retries, cardinality, harder causal proof |
| Bounded burst capture | Packet analysis during anomaly | Overhead/privacy impact, easily misses if trigger is slow |

**Jitter** means varying the repeat spacing around a target value, such as 8–12 seconds for a ~10-second target. Do not use random jitter to mask or exceed the request budget: max requests, min gap, and timeout remain fixed. If you want to compare tools/vantage points **simultaneously**, align to a deliberately defined timestamp; if you want to detect periodic issues, jitter helps avoid sampling at the exact same phase.

### 13.1. Rule to Avoid Backlog

When an attempt has not finished by the next slot, safe options are:

1. **Skip the slot and log `skipped_due_to_previous_attempt`**, keeping concurrency at 1.
2. Or **terminate the attempt at the configured timeout**, then run the next slot if time remains.
3. Never spawn parallel requests automatically to make up for missed intervals.

Distinguish `scheduled`, `started`, `completed`, and `skipped`. Saving only completed attempts and dropping records of skipped slots creates **survivorship bias**: the worst periods disappear from the sample.

## 14. Chance of Detecting Rare Failures: Probability Is Not a Guarantee

Assume each trial is equivalent and independent with failure probability \(p\), over \(n\) attempts. The probability of **seeing at least one failure** is:

\[
P(\text{detect ≥1 failure}) = 1-(1-p)^n.
\]

For example, with \(p=0.01\) and \(n=100\), the probability of seeing at least one failure is approximately \(1-0.99^{100}\approx 63.4\%\). To get roughly a 95% chance of detecting a 1% failure **if independent and identically distributed**, about 299 attempts are needed. This is a **sampling model**, not an instruction to run 299 HTTP requests against production without approval.

**Assumptions that often break in networks:** failures can cluster in bursts and depend on routes, backends, GC pauses, traffic, or time of day. Attempts are then **not independent**, making the formula either overly optimistic or pessimistic. Seeing zero errors after 100 attempts only means "no errors observed in this sample/condition," not proof that the system is error-free.

### 14.1. "Zero Errors Seen" Does Not Equal Zero Failure Probability

With **0 failures in \(n\) independent, identical-probability Bernoulli trials**, the one-sided 95% upper bound by the "rule of three" is roughly \(3/n\). With 300 independent error-free samples, the upper bound is near 1%. Do not apply this rule when traffic is dependent, samples are selective, probes differ from real flows, or data is lost precisely during failures.

### 14.2. Intra-Burst Correlation

100 samples during **a one-minute outage** differ completely from 100 samples spread over **a week** in their ability to detect time-of-day issues and prove stability. Record failure clusters by timestamp and source/backend/route. To measure a user-representative error rate, prioritize **observability of real traffic** and stratify across hours/nodes rather than just increasing attempts from a single host.

## 15. Controls Must Be Simultaneous or Properly Stratified

If you suspect failures by **site, node, backend, family, resolver, or proxy**, pick **control samples** with one specific changing variable:

| Group A | Group B | Tested Variable |
| --- | --- | --- |
| Client on worker-a | Client on worker-b | Source node/path |
| IPv4 | IPv6 | Address family |
| Resolver A | Resolver B | DNS view/cache |
| FQDN with proper SNI via LB | Fixed backend IP preserving hostname | LB/backend selection |
| New TLS connection | Existing pooled connection | Handshake/CA rotation |
| Direct service IP | Service mesh/gateway path | Proxy selection (if permitted) |
| Off-peak | Peak | Load/time-of-day |
| Small payload | Approved large payload | MTU/body handling |
| Region A | Region B | WAN/provider path |
| Read-only endpoint A | Read-only endpoint B | Application/backends, different endpoint |

**Valid controls should share the same window** whenever possible. One source running at 09:00 and another at 13:00 cannot separate node factors from time/traffic. At the same time, do not let paired probes exceed the total load budget. "Direct backend IP" can **bypass Service/mesh policy and change TLS SNI**, so use it only if approved by the owner and while keeping hostname validation intact.

## 16. Layer-by-Layer Metrics: DNS → TCP → TLS → HTTP

A synthetic HTTPS probe can capture four milestones:

```text
t0: client attempt started
t1: DNS/address resolution complete
t2: TCP connect complete to actual peer
t3: TLS handshake complete (verification enabled)
t4: first response byte
t5: request completed
```

In theory:

- DNS segment ≈ `t1-t0`.
- TCP segment ≈ `t2-t1` when name lookup/connection actually occurred in the attempt.
- TLS segment ≈ `t3-t2` if it is a new connection and direct TLS.
- Server/proxy processing + wait ≈ `t4-t3`, though network latency is also included.
- Download/stream segment ≈ `t5-t4`.

**Caution:** connection reuse eliminates DNS/TCP/TLS milestones; proxy `CONNECT`, Happy Eyeballs, redirects, HTTP/2 multiplexing, and TLS resumption alter how segments split. Treat `curl -w` fields as **signals**, not automatically as isolated layer durations.

### 16.1. Curl Timing Snapshot from the Exact Source

```bash
# Owner-approved read-only GET, single shot, max 5 seconds.
curl --silent --show-error --output /dev/null \
  --connect-timeout 2 --max-time 5 --retry 0 \
  --write-out 'peer=%{remote_ip} source=%{local_ip} http=%{http_code} dns=%{time_namelookup}s tcp=%{time_connect}s tls=%{time_appconnect}s ttfb=%{time_starttransfer}s total=%{time_total}s\n' \
  'https://payments.shop.svc.cluster.local/health'
```

Read the **process exit code** in addition to output; do not treat `http=000` as an actual HTTP 000 response. By default, `curl` can return exit code 0 even on HTTP 500 because HTTP was transported successfully; **separate transport success from app success** via `http_code` or use an appropriate flag like `--fail-with-body` when supported and intentionally defining 4xx/5xx as failures. Even when measuring only the status code with `-o /dev/null`, the server still sends the body over the network; the endpoint must be lightweight.

## 17. Repeated DNS Measurement Without Misreading Cache

Intermittent DNS issues can appear at a specific resolver, A/AAAA answer, TTL refresh, search domain, or DNS policy. On Linux, `getent ahosts` exercises the host's **system resolver**, whereas applications may cache independently (JVM, runtime HTTP pool, nscd/systemd-resolved, browser) or use a different resolver inside a Pod.

```bash
# Single read, do not scan domains:
getent ahosts payments.shop.svc.cluster.local

# If dig is available and permitted, inspect TTL/answer:
dig +time=2 +tries=1 payments.shop.svc.cluster.local A
dig +time=2 +tries=1 payments.shop.svc.cluster.local AAAA
```

**Note:** running `dig` directly against a DNS server may bypass the NSS/search/caching path used by Java/curl. Record resolver IP (redacted), answer, A/AAAA type, TTL, `rcode`, query duration, and source namespace. `NXDOMAIN`, `SERVFAIL`, and DNS timeout are **three different causes**; a fast DNS cache hit does not prove upstream DNS is healthy.

### 17.1. DNS A/AAAA and "One Hostname, Multiple Backends"

When `payments.example` returns multiple IPs, a synthetic client may select A/B depending on algorithm, source, cache, and proxy. If one IP has a bad certificate or route:

- Record all answers and the actual selected peer if the tool exposes them.
- Analyze outcomes grouped by `remote_ip` and `ip_family`.
- Compare TLS SAN/cert chain/backends using the same Host/SNI.
- Do not "fix" via static hosts overrides in production without verifying the expected DNS/LB design.

**TTL does not guarantee the client re-queries every TTL seconds**; cache implementations and connection pooling can prolong reuse. Thus, DNS probes and application request probes are distinct observations and should be timestamp-aligned.

## 18. IPv4/IPv6 and Happy Eyeballs: Choosing a Meaningful Flow

A dual-stack client may try IPv6 then fall back to IPv4, or race connections via Happy Eyeballs. Final success can mask an IPv6 failure while increasing timeout/latency from trying the broken path first. When combined tests show intermittency:

```bash
# Only against approved endpoints:
curl -4 --silent --show-error --output /dev/null \
  --connect-timeout 2 --max-time 5 \
  --write-out 'ip4 peer=%{remote_ip} http=%{http_code} total=%{time_total}\n' \
  'https://payments.shop.svc.cluster.local/health'

curl -6 --silent --show-error --output /dev/null \
  --connect-timeout 2 --max-time 5 \
  --write-out 'ip6 peer=%{remote_ip} http=%{http_code} total=%{time_total}\n' \
  'https://payments.shop.svc.cluster.local/health'
```

If IPv6 is unsupported or the host lacks an AAAA record, failure on `-6` may be an **expected unsupported path**, not an incident. Do not run large concurrent batches; a couple of calls in a small lab serve as controls. `curl` defaults and Java/Go apps may select/fall back differently, so record client stack/version.

## 19. Routing and Path Transitions Over Time

When a failure coincides with BGP/BFD/SD-WAN failover, you need to know **which path each attempt actually took**, not just inspect the routing table once after the outage.

```bash
# Read-only on the exact authorized Linux source/host/router:
ip -4 route get 198.51.100.20
ip -6 route get 2001:db8::20
ip -4 rule show
ip -4 route show table all
```

These addresses are examples only. `ip route get` is a **local system expected lookup**—it does not prove packet transit across providers/ACLs, and can differ from forwarded traffic due to VRF, ingress interface, mark/PBR, or NAT. If the source is a Kubernetes Pod, a route lookup on the host node is in a different net namespace than the Pod. Record `route_context_id` by event and update when routes change rather than running thousands of route dumps that inflate I/O and logs.

### 19.1. Correlating with BGP/Overlay Changes

Keep a separate event log:

```json
{"at_utc":"2026-12-08T09:14:20.100Z","type":"route_change","source":"gateway-a","prefix":"10.30.40.0/24","old_next_hop":"private","new_next_hop":"ipsec"}
{"at_utc":"2026-12-08T09:14:23.000Z","type":"vpn_rekey","source":"gateway-a","sa_id":"redacted-ref","result":"complete"}
```

Do not infer "route change caused timeout" just because two lines are close together. You need **flow timestamps**, the exact source next-hop path, packet loss/return route/SA state, and counterevidence (whether control flows succeeded despite the route change).

## 20. TCP: New Connections, Reused Connections, and Client Pools

Failures tied to **NAT/conntrack exhaustion, SYN drops, or LB backend selection** often differ between new and existing sessions:

| Test Method | What It Observes | Pitfalls |
| --- | --- | --- |
| One `curl` process per attempt | Usually creates a new TCP/TLS session | External DNS/library caches still exist; redirects/proxies |
| One HTTP client process using keep-alive | Mirrors real pooled clients | One connection carries multiple requests |
| TCP connect-only | Isolates connectivity before HTTP | Does not prove TLS/HTTP |
| Real app transaction with tracing | Closest to user impact | Has side effects, retries, queueing |
| Passive `ss -tin`/metrics | RTT, retrans, active sockets | Does not see every namespace/process |

### 20.1. Inspecting TCP Metadata During Incidents

```bash
# Authorized Linux host/process, without modifying state.
ss -tn
ss -tin
ip -s link
```

Bounded packet capture if needed to confirm SYN/SYN-ACK/RST/FIN:

```bash
sudo timeout -s INT 15s tcpdump -i eth0 -nn -s 160 -c 60 \
  'host 198.51.100.20 and tcp port 443'
```

You must record the interface, packet filter, capture dropped count, offload/timestamps, and **capture point**. If a TCP capture shows only outbound SYNs with no SYN-ACK, that alone cannot tell whether the drop happened at a firewall, provider, or peer; use a two-point capture or firewall flow logs. Avoid full-interface/unbounded payload captures that store sensitive raw packets.

## 21. TLS: Measuring Intermittent Handshakes While Still Verifying Identity

An endpoint may fail TLS intermittently due to:

- LB replicas A/B serving different certificate chains.
- New connection handshakes failing during cert rotation while pooled sessions keep working.
- Different SNI/ALPN depending on client/proxy path.
- Expired mTLS trust bundle/cert on a subset of Pods.
- Slow OCSP/CRL responder, or inconsistent security policy.
- A TLS interception proxy substituting certificates on one egress path.

Record `tls_provider`, `SNI`, `ALPN`, peer IP, certificate serial/fingerprint when allowed, and the **TLS alert/exception reason**, rather than just `SSLHandshakeException`. Java `javax.net.debug`/`java.security.debug` can generate huge logs; enable only in a targeted way on approved labs/replicas. **Do not** use `curl -k` as a success criterion; disabling TLS verification means the test no longer reflects real client security.

## 22. HTTP/gRPC: Distinguishing the Responder from the Network Path

If a synthetic probe gets HTTP 502/503/504, record **both the HTTP code and the response origin**:

- 503 from ingress/gateway having no healthy upstream.
- 503 genuinely returned by the backend app.
- 504 gateway deadline after upstream retries.
- 429 rate limit triggered by the probe itself.
- 403 WAF/authz because the probe's headers/proxy/client identity differs from the app's.
- HTTP 200 with gRPC `grpc-status=14` (UNAVAILABLE) or deadline `grpc-status=4`.

A `GET /health` can return 200 while the business route `/checkout` fails due to DB, tenant, or authentication issues. Choose a **representative yet safe endpoint**: if real transactions cannot be tested, restrict conclusions to the health endpoint and rely on passive production traces/logs to verify business flows.

### 22.1. Synthetic Probes Can Cause False Positives

- Probe lacks authentication and gets 401/403 even though the real app has a token.
- Rate limit/WAF identifies the probe differently and blocks with 429.
- GET hits cache/CDN quickly, bypassing a failing backend.
- Endpoint only checks process liveness, not dependency readiness.
- Probe runs from a different region/node, skipping the app's mTLS/proxy path.

Do not inject production tokens into scripts/logs for convenience. Use a **dedicated synthetic endpoint** with owner-granted scope/credentials, or rely on passive traces.

## 23. System Conditions: CPU/GC/Queues/Load, Not Just the Wire

An application experiencing random timeouts may suffer from:

- JVM stop-the-world GC pauses or thread pool exhaustion.
- Database connection pool saturation, DNS thread starvation.
- File descriptor/ephemeral port exhaustion.
- Linux conntrack table pressure, TCP SYN backlog/accept queue overflow.
- NIC/qdisc drops, crypto CPU, Wi-Fi roaming, ISP microbursts.
- Kubernetes rolling deploys, readiness flips, sidecar xDS sync.

Usable metrics include:

| Source | Data | Caution |
| --- | --- | --- |
| JVM | GC pause times, thread pool queue, heap pressure | Pauses aligning with request timestamps; don't blame every timeout on GC |
| Host | CPU steal/iowait, NIC drops, `ss` states | Cumulative counters vs. gauges |
| Firewall | CT insert_failed/drops, rule hit counters | Same device/epoch, exact flow |
| Kubernetes | Pod restarts, readiness changes, EndpointSlice state | API status alone doesn't prove dataplane state |
| LB/proxy | Upstream host, retries, 5xx, queued requests | One client request can have multiple upstream attempts |
| WAN | RTT/loss/jitter, BGP/BFD events | Probe scope may differ from app flow |
| Database | Connection wait/query tail latency | An HTTP timeout can be an app dependency stall |

**Order of reasoning:** If TCP/TLS succeed and `time_starttransfer` jumps to seconds alongside a JVM GC pause, suspect app processing; still cross-check server/proxy logs rather than inferring from a single correlation. If TCP SYNs are dropped before the backend, do not tune the DB pool.

## 24. Correlating with Logs and Traces: Join on a Shared Key, Not Just the Same Second

A **Request ID/trace ID** is strong evidence if propagated across hops, though not every system preserves it. With retries, multiple upstream attempts may share the same client ID.

Example:

```text
Synthetic client:
  09:15:10.042Z attempt=17 client_request_id=if-001-017
  remote_ip=10.96.5.17 result=timeout

Source proxy:
  09:15:10.048Z if-001-017 upstream_cluster=payments-v2
  upstream_host=10.244.9.31:8443 flags=UF status=503

Destination proxy:
  no matching ID observed in sampled access log

Firewall:
  09:15:10.050Z denied TCP SYN toward 10.244.9.31:8443
```

This is a **hypothetical dataset**—you must still verify log coverage/time sync and route/proxy transformations. Do not conclude a firewall drop if a broad rule matches many flows without the exact 5-tuple/ID/time; and do not treat "missing destination log" as proof if log sampling is low. Record the **confidence level** of the log→attempt mapping.

## 25. Controlled Data Storage and Information Protection

A repeated check can generate thousands of lines containing internal addresses and TLS metadata. Before running:

1. Define an **approved storage directory with a retention TTL**; do not share raw artifacts broadly.
2. Do not log raw URL queries containing session tokens, cookies, Authorization headers, bodies, or PII.
3. Use random/unique `request_id` values in an approved namespace; do not spoof trace IDs or user identities.
4. Store only public certificate fingerprints/serials when needed; **never store private keys/cert secrets**.
5. Enforce max size, max lines, and end time; do not leave unowned scripts running overnight.
6. Record tool version/flags, source Pod/node, timezone, and config revision in **run metadata**.
7. For CSV, properly escape values containing commas/newlines; if free text is unneeded, use strictly typed fields.
8. For JSONL, enforce an explicit schema version, one record per line, and log collector failures separately.
9. Separate **client exit code**, HTTP status, and app business result.
10. Stop/clean up per procedure; running captures or enabling debug logging can itself create resource risks.

Never send fonts, passwords, or internal log files containing secrets to outsiders. This lesson covers only **design and how to read the data**, not creating persistent jobs outside the learner's authorized scope.

## 26. Stopping the Check When Data Could Cause Harm or Become Invalid

Stop rules must be defined **before starting**:

- Max attempts reached or max elapsed time exceeded.
- 429/rate-limit response, WAF block, or SRE alert about probe load.
- Target/endpoint returns anomalous payloads or a changed contract.
- Probe source exceeds CPU/memory/network overhead budget.
- Significant clock drift requiring pause and owner calibration.
- Network/path changes beyond approved scope; source switches tenant/VRF.
- Credentials/PII found in logs: stop immediately and handle per procedure.
- Operator requests stop, or production incident severity escalates.

When stopping early, record **`stop_reason` and the count of unexecuted scheduled slots**, without silently deleting failed attempts. An `aborted` status differs from `success` and `failed`; failure-rate analysis requires an accurate denominator.

## 27. Illustrative Bash Script: 12 Sequential GETs with Timeout

Use this script only in a **lab or against an owner-approved read-only endpoint**. Do not run via production cron. Each attempt prints one CSV line; max 12 GETs, no retries, no parallelism.

```bash
#!/usr/bin/env bash
set -u
url='https://payments.shop.svc.cluster.local/health'
run_id='IF-LAB-001'
count=12
gap_seconds=10

printf '%s\n' 'run_id,attempt,start_utc,end_utc,remote_ip,http_code,curl_exit,dns_s,tcp_s,tls_s,ttfb_s,total_s,result'
for ((i=1; i<=count; i++)); do
  started=$(date -u '+%Y-%m-%dT%H:%M:%SZ')
  output=$(curl --silent --output /dev/null \
    --connect-timeout 2 --max-time 5 --retry 0 \
    --write-out '%{remote_ip},%{http_code},%{time_namelookup},%{time_connect},%{time_appconnect},%{time_starttransfer},%{time_total}' \
    "$url" 2>/dev/null)
  rc=$?
  ended=$(date -u '+%Y-%m-%dT%H:%M:%SZ')
  IFS=, read -r peer code dns tcp tls ttfb total <<< "$output"
  if [[ "$rc" -eq 0 && "$code" == "200" ]]; then
    outcome='success'
  else
    outcome='fail'
  fi
  printf '%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s\n' \
    "$run_id" "$i" "$started" "$ended" "$peer" "$code" "$rc" \
    "$dns" "$tcp" "$tls" "$ttfb" "$total" "$outcome"
  if (( i < count )); then sleep "$gap_seconds"; fi
done
```

### 27.1. Limitations and How to Read Output

- The gap is **10 seconds after the previous attempt finishes**, not slots spaced exactly 10 seconds apart. Record actual timestamps.
- `date` here has 1-second resolution; `time_total` is curl's own higher-resolution duration. On timeout, output fields may be empty or `0` because milestones did not complete.
- HTTP 503 can still yield `curl exit=0`; the script intentionally treats only **HTTP 200** as success per the health endpoint contract. If 204 is success in your system, redefine it before the run.
- Stderr is discarded to avoid logging secrets/URLs; when stage details are needed, run **one approved test** with redacted stderr into a secure log sink.
- Proxy environment variables can make `remote_ip` the proxy address. `curl -w` fields depend on version. The Bash loop requires Bash, not POSIX `sh`.
- The script does not write files itself; operators should store output only in authorized locations with retention. Avoid unbounded `while true` loops that fill disks or generate load.

## 28. PowerShell: UTC and Elapsed Time Without Faking Per-Layer Timings

In a Windows lab, use `Invoke-WebRequest` and `Stopwatch` to measure duration within the same process. **Do not infer separate DNS/TCP/TLS durations from `elapsed_ms`.**

```powershell
# Lab only; 8 safe GETs; no credentials.
$Uri = 'https://payments.example/health'
$RunId = 'IF-WIN-LAB-001'
$Count = 8
$GapSeconds = 10

'run_id,attempt,start_utc,end_utc,elapsed_ms,http_status,result'
for ($i = 1; $i -le $Count; $i++) {
    $start = [DateTimeOffset]::UtcNow.ToString('o')
    $watch = [System.Diagnostics.Stopwatch]::StartNew()
    $status = ''
    $result = 'fail'
    try {
        $response = Invoke-WebRequest -Uri $Uri -Method Get -TimeoutSec 5 -UseBasicParsing
        $status = [string][int]$response.StatusCode
        if ($status -eq '200') { $result = 'success' }
    }
    catch {
        # Do not log unredacted exception, proxy or credentials.
        $status = ''
        $result = 'fail'
    }
    finally { $watch.Stop() }
    $end = [DateTimeOffset]::UtcNow.ToString('o')
    '{0},{1},{2},{3},{4},{5},{6}' -f $RunId, $i, $start, $end, $watch.ElapsedMilliseconds, $status, $result
    if ($i -lt $Count) { Start-Sleep -Seconds $GapSeconds }
}
```

**Note:** Windows PowerShell 5.1 and PowerShell 7 behave differently; `Invoke-WebRequest` can throw on HTTP 4xx/5xx, causing this sample to log an empty status. To distinguish HTTP 503 from a TCP/TLS error, add version-compatible `WebException.Response` handling or use `curl.exe -w`. Do not bypass certificate verification with a global callback.

## 29. Run Manifest Must Be Locked Before Seeing Outcomes

```yaml
run_id: IF-TEST-001
objective: Distinguish DNS, TCP, TLS, and HTTP failures
owner: platform-network
approved_window_utc:
  start: '2026-12-08T09:00:00Z'
  end: '2026-12-08T09:30:00Z'
source:
  namespace: shop
  workload: checkout
  node_group: worker-a
target:
  hostname: payments.shop.svc.cluster.local
  protocol: HTTPS
  port: 443
  path: /health
  method: GET
  safe_read_only_approved: true
schedule:
  mode: after_completion
  gap_seconds: 10
  max_attempts: 180
  max_concurrency: 1
  max_connect_timeout_seconds: 2
  max_total_timeout_seconds: 5
  retries: 0
expected_result:
  allowed_http_statuses: [200]
data_policy:
  log_bodies: false
  log_credentials: false
  retention: approved-short-window
stop_on:
  - owner_request
  - observed_429
  - resource_budget_exceeded
  - max_attempts_or_window
```

This is an **illustrative run manifest**, not a lesson-state YAML. Do not create extra files in worker tasks. Lock **hypotheses, success criteria, sampling cadence, max samples, and stop rules before seeing outcomes**. If criteria must change, create a new run and document why; never edit the definition of "fail" retroactively.

## 30. Metrics, Counters, Gauges, and Histograms

| Source | Example | How to Read Properly |
| --- | --- | --- |
| Counter | `probe_attempts_total` | Cumulative; look at rate/increase/counter resets |
| Counter | `http_requests_total` | App/proxy requests may differ from client attempts due to retries |
| Histogram | `request_duration_seconds_bucket` | Latency distribution across buckets/windows |
| Gauge | `tcp_connections_active`, `conntrack_count` | Point-in-time snapshot, not an attempt count |
| Access log | Request ID, backend host, response flags | May be sampled, missing, or at the wrong proxy |
| Trace | Client→gateway→backend spans | Sampled; a missing span does not prove no packet was sent |
| Packet | TCP SYN/ACK/RST and timing | Capture point/hook dependent; cannot read encrypted HTTPS |

Do not turn `attempt_id`/`request_id` into Prometheus labels because of unbounded cardinality. Bounded dimensions such as site/family/stage/result are far more appropriate.

```promql
sum by (source_site, result) (
  increase(probe_attempts_total{job="approved-network-probes"}[15m])
)
```

This metric/query is **illustrative only**. `increase` on a counter estimates increments across scraped samples and handles resets under standard conditions; an empty query result can be due to exporter/label/scrape issues, **not 0 failures**. P95 on 12 samples is unstable; report `n`, error rate, and latency conditional on success separately.

## 31. Error Rate, Denominators, and Confidence Intervals

Given \(n\) validly classified attempts and \(x\) failures per the predefined criteria:

\[
\widehat p=x/n.
\]

For example, **7 failures out of 100 attempts** is 7% in the probe group. Assuming independent Bernoulli trials with equal probability, the two-sided 95% Wilson confidence interval is roughly **3.4%–13.8%**. In real networks, bursts, time-of-day effects, and backend correlation can make independence-based CIs too narrow.

### 31.1. Three Denominators

- **Scheduled slots**: all planned timestamps, including skipped ones.
- **Executed attempts**: commands actually started.
- **Classified attempts**: success/fail outcomes with sufficient data.

For example: 180 slots, 170 executed, 160 classified, 10 tool errors, and 10 skipped slots. If 8 failures occur in 160 classified, the failure rate of the **classified sample** is 5%. Do not report 8/180 as the user failure rate. Record missingness and the stop reason.

### 31.2. Confidence Intervals Do Not Fix Selection Bias

Probes only from healthy nodes, off-peak hours, or `/health` endpoints unrepresentative of user paths can yield a tight CI for the wrong population. To generalize, you need a sampling frame across nodes, regions, backends, time windows, user classes, and authentication. Do not increase requests just to mask sampling bias.

## 32. Burst Analysis: Consecutive Failures and Continuity

An average rate can hide an outage: 6 **consecutive** failures in 60 checks create a very different experience than 6 scattered failures. Preserve **true chronological order**, rather than sorting only by attempt ID if probes run concurrently or the scheduler lags.

Secondary metrics:

1. **Failure run length:** number of consecutive failures among classified attempts, with actual elapsed span.
2. **Time to recovery:** time from the first failure of an episode to a defined recovery milestone; document the "recovery" rule (e.g., 3 consecutive successes).
3. **Failure episodes per hour:** group failures by a predefined gap to avoid merging separate incidents.
4. **Time coverage:** intervals with no probes, skipped scheduler slots, or collector errors.
5. **Peer/backend concentration:** failures grouped by `remote_ip`, AZ/zone, or LB upstream host.
6. **Event lag:** how long before/after a BGP flap, deploy, DNS TTL, or key rotation the failures occur.

```text
09:14:50 attempt 101 success 0.12s peer A
09:15:00 attempt 102 fail    tcp connect timeout
09:15:10 attempt 103 fail    tcp connect timeout
09:15:20 attempt 104 fail    tcp connect timeout
09:15:30 attempt 105 success 0.13s peer A
09:15:31 event: gateway B route update complete
```

The `09:15:31` event **does not automatically prove** it fixed the issue at `09:15:30`. Clock skew, pipeline delay, and earlier route changes can alter the apparent order. Investigate the causal chain rather than labeling by timestamp proximity.

## 33. Testing Hypotheses with Controls, Not Just Correlation

If failure outcomes cluster when backend IP = B:

- Did B actually receive the request and return an error?
- How many requests went to A/B **in the same minute from the same source**?
- Was B selected during peak hours or located in a region experiencing packet loss?
- Does IP B have a different certificate, DNS TTL, or route?
- Did a proxy/sidecar retry to A after B failed, making the client see 200?
- Does B have matching request IDs in backend logs or packet captures, and does A have control traffic?

**Falsifying test design:** hold Host/SNI, method/path, source, time, and auth context constant; vary **one permitted variable** such as backend IP. If bypassing the LB/mesh is not allowed, analyze **traffic logs containing `upstream_host`** rather than generating unauthorized direct-to-pod traffic.

Do not cite "failures started after deploy" as root cause if a BGP flap or CA rotation occurred at the same time. Build an event timeline with **confidence-scored milestones** and gather evidence at the hop closest to the cause.

## 34. Triggering Bounded Packet Captures When Errors Occur Without Capturing Forever

A safe strategy (requires approval in production):

1. Set a fixed trigger: e.g., 2 timeouts in 3 attempts, or proxy `UF` spikes when new connections fail.
2. Snapshot route/DNS/peer, source node, relevant proxy logs, and counters (read-only).
3. Run a **bounded capture** on the exact interface/5-tuple: max duration 12 seconds, max 50 packets, snaplen 160.
4. Record `capture_start/end_utc`, interface, filter, packet drops, offload flags, and timestamp precision.
5. Capture on **both ends** when possible; if one side lacks permissions, mark `unknown/owner`.
6. Stop capture/debug cleanly and retain redacted files according to policy.

```bash
# Example short trace in a lab; do not apply the filter blindly to production.
sudo timeout -s INT 12s tcpdump -i eth0 -nn -s 160 -c 50 \
  'host 198.51.100.20 and tcp port 443'
```

Packet pcaps over TLS/IPsec usually do not show HTTP payloads. "No SYN-ACK seen" in one capture does not prove the peer did not reply: check capture filter, interface, kernel drop count, NAT/tunnel path, and clocks first. Avoid unlimited full-packet captures that could record tokens/cookies/PII.

## 35. Logging Conditions via Context Revisions Instead of Dumping Every Second

Capturing full `ip route show`, `kubectl get pods`, `ss`, or firewall rules before every HTTP attempt adds overhead and high-cardinality logs. Instead:

- **Run start:** snapshot `ctx-001`: source identity, tool versions, resolver/proxy, route/VRF, workload version, sampling plan, and clock sync.
- **Per attempt:** log `context_revision`, actual peer IP, IP family, status/exit code, stage/timings.
- **When changed:** snapshot `ctx-002` when a DNS answer/route/backend/pod revision change is detected.
- **Unknown context:** log `ctx-stale` or `null` and the reason missing; never reuse an old snapshot as current state.

One run might produce 180 attempts but only 4 context revisions—enough to group failures by network/policy version if revisions are recorded promptly. This **does not guarantee** context didn't shift between snapshots; combine with event telemetry or state the temporal resolution limit.

### 35.1. Recording Reasons for "Not Measured"

| Field | Valid Values | Do Not Record |
| --- | --- | --- |
| `dns_answer` | `10.96.5.17`, `null`, `unknown` | `0.0.0.0` when unmeasured |
| `http_status` | `200`, `503`, `null` | `500` for a TCP timeout |
| `tls_duration` | duration if fresh handshake occurred, `null` | `0 ms` for a reused connection |
| `packet_seen` | `true`/`false`/**unknown coverage** | `false` when capture wasn't running |
| `remote_ip` | actual observed IP, `null` | expected Service VIP when unobserved |
| `capture_dropped` | counter with source/epoch, `null` | `0` if the tool didn't report it |
| `clock_sync` | `synchronized`/`degraded`/`unknown` | `"NTP OK"` from checking the time once |

## 36. Distributed Timestamps: Don't Invert Order Due to Clock Skew

Suppose a client wall-clock is 500 ms fast relative to the server and the central log pipeline lags by 3 seconds. Sorting by ingestion time or unadjusted timestamps can make it appear the server "replied before the client sent." Keep distinct milestones separate:

| Timestamp | Purpose | Limitation |
| --- | --- | --- |
| Client event timestamp | When the client started the request | Follows client clock |
| Server event timestamp | When the server received/processed | Follows server clock |
| Ingestion timestamp | When the log reached the collector | Batching/transport delay |
| Monotonic duration | Elapsed time inside one process | Not directly comparable to another process's epoch |
| Packet capture timestamp | When the packet was observed at interface | Host clock and capture engine |

To link events, use request IDs, trace IDs, connection 5-tuples, TCP sequence numbers, same-process durations, and clock-offset estimates. If alignment is only known to ±1s, state "within the same 1-second window" rather than claiming microsecond precision. With TLS 1.3, packet captures alone do not show full certificates/HTTP; rely on TLS/app logs.

## 37. Scenario A — DNS Alternates with One Failing IP

**Report:** roughly 10% of HTTPS requests fail, yet pinging the Service VIP and a single `curl` succeed.

**Test design:** 2 source Pods, each sending up to 60 read-only GETs with a 10-second gap and 5-second timeout, no retries; record DNS A/AAAA per window, actual `remote_ip`, URL Host/SNI, HTTP status, and latency. Also use LB access logs to identify upstream backends without bypassing the production gateway.

**Simulated data:**

```text
remote_ip=198.51.100.21: 52 attempts, 52 HTTP 200
remote_ip=198.51.100.22:  8 attempts,  8 TCP connect timeouts
DNS answers: both IPs in A RRset; cache behavior varies per Pod
```

**Bounded conclusion:** failures **concentrate on peer IP B**, pointing to B's node/path/firewall rather than proving the DNS server is wrong. If DNS lists B as healthy, the issue could be health selection or the peer path. Cross-check TCP SYN at source, ingress B, LB health, and backend logs. If a source uses a proxy, `remote_ip` may be the proxy; verify the actual backend identity before concluding.

**Design trap:** querying `dig` each time while `curl` uses a cached connection to A will miss testing IP B; always log the attempt's actual peer.

## 38. Scenario B — IPv6 Fails While Happy Eyeballs Masks the Error

**Report:** users occasionally experience an extra 1–2s delay, ending in HTTP 200. Some apps prefer IPv6 while others do not.

**Design:** from the same source node and time window, run a small number of `curl -4` and `curl -6` probes with the same hostname and SSL verification; log A/AAAA answers, family, connect time, TCP retransmits, and per-family route lookups. Passively collect app timings to compare client implementations.

```text
IPv4: 30/30 success, median connect 15ms
IPv6: 12/30 connect timeout, 18/30 success
Default dual stack: 30/30 HTTP 200, 12 runs >1s
```

**Interpretation:** the IPv6 path has a real issue worth investigating, even though dual-stack requests succeed via fallback. Do not infer exact Happy Eyeballs behavior solely from total duration; inspect traces and address-family selection. Do not disable IPv6 across production as a "fix" if IPv6 is required; hand off to the owner to inspect IPv6 routes/ACLs/PMTUD.

## 39. Scenario C — 20-Second Burst After a BGP Route Flap

**Report:** every few hours users experience 2–4 consecutive connection timeouts.

**Design:** lightweight probe every 10s within an approved window, paired with gateway route event logs and BGP/BFD telemetry; collect source/dest IP family and return route snapshots. Configure event-triggered packet metadata captures of up to 12 seconds on both gateways if permitted.

```text
09:15:00 BFD down
09:15:03 A FIB switched to backup
09:15:05 attempt 18 connect timeout
09:15:15 attempt 19 connect timeout
09:15:18 B return FIB switched to backup
09:15:25 attempt 20 HTTP 200
```

**Interpretation:** failures coincide with a **forward/return convergence mismatch**; however, without two-end captures or ACL logs, you cannot prove which device dropped packets. Do not tweak BGP metrics/hold-down timers by guesswork; owners produce the route timeline and controlled changes.

**Trap:** running `ip route get` once at 09:15:30 and claiming "it was on backup the whole time" is hindsight bias.

## 40. Scenario D — One LB Backend Serves an Old TLS Chain After Rotation

**Report:** after certificate renewal, Java fails PKIX randomly even though `curl` on a laptop succeeds.

**Design:** do not trigger hundreds of handshakes without approval. Collect passive Java `SSLHandshakeException` logs with timestamps, peer IP/SNI, JDK/runtime, TLS provider, and new-vs-pooled connection status; from the exact source container, run bounded read-only `keytool`/`openssl s_client` against each owner-approved peer.

```text
Backend A, certificate serial 0A2: 30 new handshakes, 30 success
Backend B, certificate serial 098: 12 new handshakes, 12 PKIX fail
Pooled connections created pre-rotation: still process HTTP 200
```

**Interpretation:** per-backend certificate chain drift/rollout is a strong hypothesis. Compare served intermediates, actual truststores/SNI/chains, and LB config. Never import the old leaf to "fix" it or disable hostname verification. Probes using keepalive might skip new handshakes and miss the failure entirely.

## 41. Scenario E — MTU Black Hole Appears Only on Large Responses

**Report:** `GET /health` always returns 200, but downloading ~200 KiB over VPN occasionally hangs.

**Design:** do not download large files repeatedly in production. Passively collect per-request sizes, TCP MSS/retransmissions, tunnel MTU/ESP overhead, and ICMPv4 Fragmentation Needed / ICMPv6 Packet Too Big. If the owner provides a safe lab/endpoint, test **a few approved sizes** to locate the threshold.

**Hypothetical evidence:** 25 responses under 1 KiB all succeed; 8/12 responses over 64 KiB time out when active path=IPsec backup; TCP data retransmits occur, and ICMP PTB fails to reach the sender per firewall logs.

**Interpretation:** correlation by size and backup path matches a **PMTUD/MTU issue**, not DNS. Verify actual packet sizes/PMTU, app streaming/queues, and path. Do not change MSS/MTU cluster-wide from a single measurement or increase load to force failures.

## 42. Scenario F — New TCP Fails While Pooled HTTP/2 Succeeds

**Report:** APIs using long-lived gRPC connections stay healthy, while some new clients fail to establish sessions.

**Design:** split into **new connection** and **existing connection** cohorts with the same source/backend/time; log TCP SYN outcomes, TLS handshakes, conntrack `insert_failed`, NAT port allocation, client pool age, and retries. Do not open excessive new connections during testing.

```text
Pooled HTTP/2 streams: 40/40 success
New TLS connections: 7/25 fail on TCP SYN timeout
Gateway conntrack insert_failed counter: increases in same window
```

**Interpretation:** suggests state/resource exhaustion affecting **new flows** (conntrack/SYN backlog/NAT port pressure), though aggregate counters must be tied to the exact gateway/epoch and flow before concluding. Lowering keepalive or restarting all clients to test could amplify the outage.

## 43. Scenario G — DNS TTL and Cache Phase-Locked with Cron

**Report:** near the start of every minute users report brief timeouts, yet a per-minute probe always returns 200.

**Design:** record `scheduled_at` and `actual_start`, add approved mild jitter around 10 seconds, and capture resolver answers/TTLs and backend selection. Compare against the `hh:mm:30` cron job and DNS refresh behavior. Do not force-flush DNS caches to reproduce production.

**Data:** fixed probes running at `:00` each minute all returned 200; passive app metrics showed timeouts at `:30–:35`; jittered probes caught 3 failures in that exact window; DNS logs showed resolver refresh/answer changes.

**Interpretation:** the fixed schedule suffered from **aliasing**. Verify DNS backend/route/time correlation before claiming DNS refresh caused the failure. Never confuse "detected via jitter" with "jitter caused the failure."

## 44. Scenario H — Source Node Fails Only During Wi-Fi Roaming

**Report:** employees on laptops experience frequent reconnects, which cannot be reproduced from DC servers.

**Design:** choose a lightweight probe from the laptop with permission, recording Wi-Fi SSID/BSSID, RSSI/roaming events, DHCP/IPv4/IPv6, local gateway RTT, DNS, and HTTPS timing; place controls on a peer laptop on the same network and a wired source. Do not scan wireless channels or send high-rate packets.

**Data:** 6 TCP timeouts in 80 probes; 5 occurred within ±3 seconds of a BSSID change; gateway ICMP and Wi-Fi adapter logs recorded 2–3s disassociations; the wired laptop succeeded in the same window.

**Interpretation:** evidence shows Wi-Fi/access roaming contributes to the errors, though captive portal/DHCP renewal/VPN rekey/proxy settings must still be checked. Do not blame AP Y purely from matching timestamps if clocks are skewed.

## 45. Scenario I — Rolling Deploy Changes EndpointSlice Right at Timeout Time

**Report:** during a 3-minute deploy, 503 or connect timeouts spike briefly then vanish.

**Design:** log Pod/deployment revisions, readiness and EndpointSlice events, per-request backend IP, source node, proxy routing config/health counters, and request IDs. Rely primarily on passive logs; if active testing is permitted, run low-rate read-only GETs before, during, and after rollout.

```text
10:02:10 deployment begins, Pod v1 terminating
10:02:12 EndpointSlice ready=false for v1
10:02:13 source proxy on worker-a still chooses old endpoint
10:02:13–10:02:18 six requests: 503 UF
10:02:19 proxy endpoint update acknowledged
10:02:20 requests: 200 via v2
```

**Interpretation:** points to **endpoint programming/route sync lag** or a termination/drain race; requires proving the proxy actually picked the removed endpoint alongside backend/proxy state. Do not alter Service selectors or restart the entire mesh without an xDS/EndpointSlice timeline. "Deployment coincided with errors" is not automatically causal if infrastructure changed simultaneously.

## 46. Scenario J — HTTP 503 Caused by the Probe Itself Hitting Rate Limits

**Report:** initial probes succeeded; after increasing from 1/min to 10/s, 429 then 503 appeared; real users reported no prior errors.

**Design:** stop synthetic load immediately, save the altered schedule/config, request rate, 429/WAF rule counters, and compare production error rate and server queues. **Do not reproduce by flooding.**

**Interpretation:** the probe itself became a **confounder** or degraded the system. A 429 can be a **policy-correct response**, not a network failure. Lesson: stop rules, max concurrency, and a sum-of-all-probes budget must exist upfront; once observer effects appear, mark the run invalid/suspect.

## 47. Scenario K — Site-to-Site VPN Rekey and Brief Packet Loss

**Report:** roughly every hour, a few gRPC deadline-exceeded errors occur for one site only.

**Design:** from site A's app client and site B's control, run lightweight telemetry logging tunnel peer/CHILD SA SPI, DPD/rekey events, encrypted/decrypted packet counters per SA epoch, route/BGP events, and app deadlines. Do not reset the SA to "get evidence."

**Dataset:** site A failures occur 4–7 seconds around SA rekey; site B sees none. Tunnel A counters switch to a new SPI while B decrypt lag or replay errors rise in the same window; app TCP retransmits.

**Interpretation:** evidence indicates rekey/data-plane transition is **involved**, though asymmetric return paths, sampling gaps, and counter epoch differences must be ruled out. Do not subtract counters across an SPI rekey and report that as quantitative packet loss; compare within the **same SA epoch** using per-flow traces.

## 48. Scenario L — Peak Hours: App Backend Slow While TCP Stays Healthy

**Report:** HTTPS occasionally returns 504 after 8 seconds while `ping` shows zero packet loss.

**Design:** lightweight read-only synthetic GET with client timing stages, plus passive app request traces, upstream proxy timeouts, JVM GC, worker queues, DB pool wait time, and CPU. Measure off-peak vs. peak and exact backend ID; do not add stress load.

```text
Successful request: DNS 2ms, TCP 10ms, TLS 22ms, TTFB 100ms
Failed request:    DNS 2ms, TCP 11ms, TLS 25ms, TTFB not received, total 8s
Proxy: upstream request timeout; DB pool wait peaked at 7s
```

**Interpretation:** packet transport, connect, and TLS phases are healthy in this dataset, making **backend queue/DB** the top lead. However, if the backend fails while calling a downstream dependency over another network, isolate that **new flow**. Do not blame the WAN for HTTP 504 solely based on status code.

## 49. Scenario M — Logs Lost Exactly During Failures: Survivorship Bias

**Report:** statistics show only 2 failures in 100 CSV records, yet users report far more timeouts.

**Design:** audit script scheduled slots, actual attempts, collector CPU/disk/permissions, buffer flushes, and log pipeline drops. Log separate `collector_error` and `skipped_due_to_previous_attempt` records rather than only successful command outputs.

**Dataset:** 120 scheduled slots; 100 completed CSV rows; 12 attempts unlogged because the script was killed on timeout, 8 skipped due to backpressure. Computing 2/100 = 2% applies **only to recorded rows**, not the 120 slots.

**Interpretation:** the true failure count for the 20 missing slots/attempts is unknown. Before concluding a "2% error rate," fix the **measurement harness** in a lab or rely on passive app telemetry; never turn missingness into success.

## 50. Scenario N — HTTP/2 Multiplexing and Retries Mask Backend Errors

**Report:** client logs show 100 requests, all 200, while gateway upstream 5xx counters increased by 40.

**Design:** inspect request IDs, upstream request attempt counts/retry reasons, response origin, backend host/zone, and pooling; never assume one request = one TCP connection. Run a controlled, non-retrying read-only synthetic client (if needed) as a control alongside the retrying app.

**Data:** 100 downstream requests, 140 upstream attempts due to 40 retries, 40 upstream 503s, yet 100 final HTTP 200s. Backend calls could still cause side effects if the method is non-idempotent.

**Interpretation:** **downstream user success** and **upstream instability/retry amplification** can both be true at the same time. Do not add upstream 5xx into 40 user-visible failures; equally, do not claim the system is fully healthy when retries inflate load and latency.

## 51. Scenario O — Container Node Conntrack Exhaustion in Clusters

**Report:** only Pods on `worker-a` suffer connect timeouts whenever a batch job runs; `worker-b` is unaffected.

**Design:** simultaneously take lightweight measurements from A and B, conntrack `count/max` snapshots, `insert_failed`/drop counters per exact node/epoch, host qdisc/NIC and SYN outcomes, and container/Pod versions. If using a managed CNI/eBPF CT, read its native counters instead of assuming Linux `nf_conntrack` reflects all traffic.

**Data:** 8/80 new TCP attempts fail on `worker-a` precisely as CT `insert_failed` rises; `worker-b` shows 0/80; existing TCP streams on A keep transferring data.

**Interpretation:** **new-flow state exhaustion** is a strong hypothesis, requiring firewall/kernel flow counters and packet evidence. Never run `conntrack -F` or raise `nf_conntrack_max` by guesswork: it impacts the whole host, memory, and other tenants.

## 52. Scenario P — Clock Skew Misleads Diagnosis of Scheduled Probes

**Report:** client attempt logs at 09:10:00.500, backend logs request at 09:09:59.900; team concludes the backend log is an old request and the new one never arrived.

**Design:** collect NTP/chrony status, client/server clock offset estimates, request/trace IDs, and TCP 5-tuples; measure elapsed time with a process monotonic clock rather than cross-host wall-clock subtraction for one-way latency.

**Data:** client clock is +700 ms fast, server clock is −100 ms slow, matching request ID appears in both logs; centralized log ingestion lagged 2 seconds.

**Interpretation:** the backend did receive the request; absolute timestamp ordering was inverted by **clock skew**. Do not file an incident claiming "backend didn't receive request" just from timestamp order. Report correlation with an uncertainty interval, and have the time-sync owner fix drift if beyond operational bounds.

### 52.1. Summary of the 16 Scenarios A–P

| Case | Main Error/Phenomenon | What Must Be Logged in Repeated Tests |
| --- | --- | --- |
| A | One bad DNS/LB IP | A/AAAA answers, actual peer IP, backend |
| B | IPv6 fails, IPv4 fallback | Family, connect time, AAAA, route |
| C | Brief route/BGP failover | UTC events, bidirectional FIB, packets |
| D | Cert rotation drift across replicas | SNI, cert serial/chain, new connections |
| E | Payload-dependent MTU/PMTUD | Size, active path, TCP retransmit/PTB |
| F | Conntrack/new TCP failure | New vs. pooled, CT errors, SYN |
| G | Fixed schedule misses bursts | Scheduled/actual, jitter, cron/DNS TTL |
| H | Wi-Fi roaming | SSID/BSSID, source/clock, WLAN logs |
| I | Deploy/EndpointSlice change | Revision, endpoint readiness, proxy sync |
| J | Probe triggers rate limit | Rate budget, 429/WAF, stop reason |
| K | IPsec rekey | SPI/counter epoch, clocks, app errors |
| L | High backend queue | DNS/TCP/TLS/TTFB, app traces |
| M | Log data loss | Scheduled/executed/classified denominators |
| N | Retries mask upstream 503 | Client/downstream vs. upstream attempts |
| O | Host conntrack pressure | Source node, new flows, CT insert_failed |
| P | Clock skew | UTC offsets, trace IDs, monotonic elapsed |

## 53. Synthesis Lab: Designing and Analyzing Repeated Checks

### 53.1. Objectives and Constraints

**This exercise does not require production access.** The data below simulates a `payments` service with two backends. Learners are given a **read-only** `GET /health` endpoint in a lab environment; do not create payments/orders, use production credentials, or alter DNS/routes or load balancers to "force errors."

Objectives:

1. Register a run before knowing the outcome.
2. Sample on a bounded schedule and record actual start/stop.
3. Record **conditions**: source node, IP family, DNS answer, actual peer, proxy, backend version, run context revision.
4. Distinguish HTTP 200, HTTP 503, TCP timeout, and collector errors.
5. Determine **error rate by backend and over time**, without counting missing data as success.
6. Correlate with proxy/route logs, stating hypotheses and limitations.
7. Write a handoff report so an owner can reproduce the measurement without guessing.

### 53.2. Simulated Topology

```mermaid
flowchart LR
    A["Source checkout<br/>worker-a"] --> D["DNS payments.svc"]
    D --> L["Service VIP / gateway"]
    L --> B1["Backend v2-A<br/>10.244.8.17"]
    L --> B2["Backend v2-B<br/>10.244.9.31"]
    W["Source checkout<br/>worker-b"] --> D
    L -. "logs include upstream_host" .-> O["Observability"]
```

Both A and B run TCP/443 with normal certificate/host validation by design. When traffic traverses a mesh sidecar/ingress, the client's `remote_ip` may be the gateway/Service VIP; **backend host** must come from proxy `upstream_host` or traces. Separate `remote_ip` from `upstream_host` before analyzing.

### 53.3. Sample Run Manifest

```text
run_id=IF-LAB-20261208-01
window=2026-12-08T09:00:00Z..09:05:00Z
source=checkout on worker-a
target=payments.shop.svc.cluster.local:443
method=GET /health; approved read-only; expected HTTP 200
expected family=IPv4; proxy=mesh sidecar
schedule=fixed 10s planned slots, max 30 slots
connect_timeout=2s; max_total_timeout=5s; retries=0
concurrency=1; no redirects; no cache bypass; request ID per slot
context revision=ctx-001; app version=checkout-v7
log schema=one row per scheduled slot, including skips/errors
stop_on=max_slots,owner_request,429,resource_budget
```

You can **simulate the outcomes** without issuing 30 live requests. If running in an approved lab, use the appropriate tool from Sections 27/28 and note that a "gap-after-completion" script **differs from fixed slots** in this manifest. Do not conflate them in your report.

### 53.4. Dataset A — 12 Attempts with HTTP Errors and TCP Timeout

```csv
attempt,start_utc,source,backend,ip_family,exit_code,http_status,tcp_s,total_s,result
1,2026-12-08T09:00:00Z,worker-a,A,ipv4,0,200,0.016,0.145,success
2,2026-12-08T09:00:10Z,worker-a,B,ipv4,0,503,0.015,0.080,fail
3,2026-12-08T09:00:20Z,worker-a,A,ipv4,0,200,0.017,0.152,success
4,2026-12-08T09:00:30Z,worker-a,B,ipv4,28,, ,2.001,fail
5,2026-12-08T09:00:40Z,worker-a,A,ipv4,0,200,0.014,0.144,success
6,2026-12-08T09:00:50Z,worker-a,B,ipv4,0,503,0.017,0.079,fail
7,2026-12-08T09:01:00Z,worker-a,A,ipv4,0,200,0.016,0.149,success
8,2026-12-08T09:01:10Z,worker-a,B,ipv4,0,200,0.016,0.160,success
9,2026-12-08T09:01:20Z,worker-a,A,ipv4,0,200,0.014,0.143,success
10,2026-12-08T09:01:30Z,worker-a,B,ipv4,0,503,0.014,0.078,fail
11,2026-12-08T09:01:40Z,worker-a,A,ipv4,0,200,0.015,0.148,success
12,2026-12-08T09:01:50Z,worker-a,B,ipv4,0,200,0.016,0.158,success
```

**Intentional detail:** row 4 has `exit_code=28` and an empty `http_status`; `tcp_s` has no measurement—do not default connect time to 0. The illustrative CSV contains a space-padded cell; in real data, normalize missing cells to empty or `null` and validate schema. Upstream hosts A/B are provided by the lab; a TCP timeout connection may not yet have selected a backend, so row 4's `backend=B` is the **expected assignment per proxy route log/attempt**, not proof that B received a packet.

### 53.5. Dataset A Questions and Answers

**Question 1. How many attempts, failures, and HTTP responses occurred?**

There are 12 attempts; failures at 2, 4, 6, 10 = **4/12 = 33.3% failure rate in the synthetic sample**. Of these, 3 are HTTP 503 (attempts 2, 6, 10) and 1 is a curl timeout (attempt 4). 11 attempts received an HTTP response (HTTP 200 or 503). Do not classify the timeout as HTTP 503.

**Question 2. Are failures correlated with backend B?**

6 attempts were assigned to backend B, with 4 failures and 2 successes; backend A had 6/6 successes. This is a **strong asymmetry in a small sample**, though it does not prove "backend B is broken": an HTTP 503 could be proxy-generated, and backend B on the timeout is an assignment rather than confirmed packet ingress. Inspect `response_flags/details`, actual upstream host, and backend logs.

**Question 3. Does `HTTP 503` mean TCP failed?**

No. Attempts 2, 6, and 10 returned `exit_code=0` and HTTP 503, proving the client reached an HTTP responder; you must determine whether it was a proxy-local 503 or an upstream app-generated 503. Attempt 4 had `exit=28` with no HTTP response; calling it a TCP connect timeout requires sanitized curl stderr/verbose output or packet evidence.

**Question 4. Why shouldn't you report "33.3% user failure rate"?**

Because these are **12 artificial probes** from `worker-a` over two minutes, intentionally alternating A/B in a lab. User traffic may differ in backend weighting, retries, auth, and response paths. Moreover, the sample is tiny and not distributed across time or nodes.

### 53.6. Dataset B — Same Minute, Multiple Sources

```text
09:05:00Z..09:10:00Z:
  worker-a → backend A: 30 attempts, 0 failures
  worker-a → backend B: 30 attempts, 8 failures
  worker-b → backend A: 30 attempts, 0 failures
  worker-b → backend B: 30 attempts, 1 failure

Backend B HTTP errors:
  worker-a: 6 local proxy 503 / 2 TCP timeouts
  worker-b: 1 backend HTTP 503
```

**Answer:** failures **vary by both source and backend**, suggesting an interaction such as source-node route/proxy/NetworkPolicy → backend B rather than proving B is completely down. To clarify, compare source proxy config/logs on `worker-a` vs. `worker-b`, backend B ingress, return path/conntrack, and telemetry matched by exact request IDs. If the two sources did not run simultaneously, time-of-day remains a confounder.

### 53.7. Dataset C — Clock Skew and Reconnection After Failover

```text
Client clock offset relative to UTC: +700ms (estimate ±100ms)
Gateway clock offset relative to UTC: -100ms (estimate ±50ms)

Client:
  09:10:02.700Z attempt 41: TCP connect timeout (monotonic elapsed 2000ms)
Gateway:
  09:10:01.950Z route changed private→VPN
  09:10:02.050Z incoming SYN forwarded (same flow tuple)
Server:
  09:10:02.100Z SYN received, SYN-ACK sent
Client:
  no SYN-ACK observed at its capture point
```

**Answer:** you cannot compute one-way latency by subtracting `09:10:02.100−09:10:02.700` due to clock skew. Key evidence: the server **received the SYN and sent the SYN-ACK**, while the client did not observe the reply at its capture point; isolate **return path/NAT/state/firewall/post-failover routing** and examine gateway egress/peer captures. Do not claim "the server never received it" simply because the server's log timestamp is earlier than the client's.

### 53.8. Dataset D — Collector Fails During a Production Outage

```text
Scheduled slots: 30
Started probes: 26
Received classified outcomes: 22
  successes: 19
  failures: 3
Collector errors: 4
Skipped due to prior slow attempt: 4
Observation time coverage: missing during peak traffic
```

**Answer:** the failure rate on **classified synthetic attempts** is `3/22≈13.6%`. Do not report 3/30 = 10% as the "true error rate," nor classify the 4 collector errors as network failures. Missingness aligned with peak traffic is likely **not random**, introducing selection bias. Fix the collector/observability in a lab and raise tool timeouts **only if** owner-approved without violating the request budget.

### 53.9. Learner Worksheet

```text
RUN_ID:
Incident question / affected population:
Hypothesis H1/H2/H3 with predicted observations:
Expected source(s), IP family, route, proxy:
Approved target, method, side-effect assessment:
Scheduled slots vs executed vs classified counts:
Actual UTC start/end and timing precision:
Clock synchronization/offset uncertainty:
Expected HTTP status and app body contract:
Timeouts, retries, concurrency, redirects:
Per attempt: peer IP / response code / exit / timings:
Run context revisions (route/DNS/deploy/CA/proxy changes):
First failure / last failure / cluster length:
Two-sided packet/log evidence available or missing:
Competing explanations and counterexamples:
Request budget, stop reason and data retention:
Claim confidence and owner for next measurement:
```

### 53.10. Lab Pass Criteria

A passing report must:

1. Not conflate timeouts with HTTP 503.
2. State exact denominators and distinguish classified/unknown/skipped.
3. Include actual UTC timestamps, source/destination, peer/backend, and connection mode.
4. Distinguish H1 (backend-dependent) from H2 (source-dependent); avoid claiming causality from a small set.
5. State limits of aggregate counters, proxy retry/HTTP 503 provenance, and clock skew.
6. Propose a **safe, falsifiable** measurement for open hypotheses.
7. Include stop rules, max time/requests, owner approval, retention, and no stripped TLS/security checks.

## 54. Self-Check Exercises with Answers

### Exercise 1 — Why doesn't one successful `ping` prove the network is healthy?

**Answer:** the failure may be intermittent, affect only TCP/443 or a specific backend/source, and not occur at the moment of the ping. Design a bounded repeated test matching the app flow, logging time/context and controls.

### Exercise 2 — Choosing the unit of observation

A single `curl` command involves three redirects and one proxy retry. **Answer:** one client attempt does not equal one upstream request. Log the client attempt ID, redirect/retry policy, and upstream attempt count if known; do not use backend log line counts as client request counts.

### Exercise 3 — How does a scheduled slot differ from actual start?

The prior attempt times out after 8 seconds on a 5-second schedule. **Answer:** the scheduler may lag or skip; record both planned slot and actual start. Do not spawn an unbounded parallel backlog to "catch up."

### Exercise 4 — Why must UTC be used?

**Answer:** it aligns logs across timezones and events. Clock sync/offset is still needed; UTC alone does not guarantee host clocks match.

### Exercise 5 — What is a monotonic clock used for?

**Answer:** measuring elapsed duration within the same process without wall-clock steps. Never compare monotonic timestamps across two different machines as a shared epoch.

### Exercise 6 — When should `http_status=null` be recorded?

**Answer:** when no HTTP response was received, such as on connect timeout or TLS failure. Do not assign HTTP 500/503 when the server never returned a status.

### Exercise 7 — Curl exit code 0 but HTTP 503

**Answer:** `curl` considers HTTP response transport successful. Under a contract where only 200 is success, this attempt is an **app/HTTP failure**, not a TCP failure; log the HTTP 503 origin.

### Exercise 8 — Does `time_connect=0` always mean ultra-fast TCP?

**Answer:** no. The field may be unmeasured due to reuse, an incomplete connect, or version/tool behavior. Mark stage unknown/null without valid evidence.

### Exercise 9 — The `time_appconnect` milestone

**Answer:** typically the timestamp when TLS/app connect completed from the start of the curl attempt, not a TLS-only duration. Given a new TCP connection and valid milestones, TLS duration can be approximated as `time_appconnect-time_connect`.

### Exercise 10 — Why shouldn't you sum DNS + TCP + TLS + TTFB + total?

**Answer:** those are typically **cumulative timestamps**, so adding them double-counts elapsed time. Compare valid milestones within the same request.

### Exercise 11 — `curl -4` succeeds while `-6` fails

**Answer:** suspect an IPv6-specific DNS/routing/firewall/TLS path if IPv6 is supported. If the endpoint has no AAAA or IPv6 isn't required, failure may be expected; note the contract and family.

### Exercise 12 — How does DNS `SERVFAIL` differ from `NXDOMAIN`?

**Answer:** `SERVFAIL` indicates resolver processing failure; `NXDOMAIN` states the name does not exist in that response view. DNS timeout means no answer arrived; do not lump these three outcomes under "DNS broken."

### Exercise 13 — `dig` returns the new IP, yet the app still calls the old IP

**Answer:** the app may cache DNS or reuse an existing TCP/TLS connection. Inspect actual peer IP in app/traces, resolver/cache behavior, and connection age; `dig` does not represent every stack.

### Exercise 14 — What if one backend accounts for all failures?

**Answer:** that is strong correlation in the sample, but verify the actual upstream host, same time/source, and counterexamples. A proxy may emit local 503s before hitting the backend, so inspect response flags/details and backend logs.

### Exercise 15 — What is random jitter useful for?

**Answer:** it lowers the risk of fixed sampling phase-locking with periodic errors, though it does not guarantee catching rare errors. Still log actual starts and keep the rate budget.

### Exercise 16 — Failure lasts 5s at `:30`, probe runs every minute at `:00`

**Answer:** the fixed schedule can miss every failure (temporal aliasing). Use jitter/phase shifts or passive logs/event triggers rather than declaring the service healthy.

### Exercise 17 — Do 100 error-free probes mean failure rate = 0?

**Answer:** no. Under independence with p=1%, the chance of seeing zero errors in 100 tries is still ~36.6%. Do not assume all times/nodes are healthy.

### Exercise 18 — Detection probability calculation

With independent p=1% and n=100, what is the chance of seeing ≥1 failure? **Answer:** \(1-(0.99)^{100}\approx63.4\%\); state the independence and constant-probability assumptions explicitly.

### Exercise 19 — How does the "rule of three" apply?

**Answer:** 0 failures in 300 independent Bernoulli trials gives a ~95% one-sided upper bound of 3/300 = 1%. Do not apply to bursty/correlated samples or missing data.

### Exercise 20 — 7 failures / 100 probes

**Answer:** observed failure rate is 7%; the two-sided 95% Wilson CI is roughly 3.4–13.8% if Bernoulli trials are independent and stationary. Do not extrapolate to the whole system if probes do not represent user traffic.

### Exercise 21 — 180 slots, 170 started, 160 classified, 8 classified failures

**Answer:** rate in the classified sample is 8/160 = 5%. Report the 10 skips and 10 unknown/tool errors separately; do not report 8/180 as the "user failure rate."

### Exercise 22 — Why must controls run in the same time window?

**Answer:** if `worker-a` runs at 09:00 and `worker-b` at 13:00, source-node effects cannot be separated from traffic/time-of-day. Run simultaneously within budget or stratify clearly.

### Exercise 23 — One HTTP request triggers multiple upstream attempts

**Answer:** retries/hedging can produce multiple backend log entries with the same ID. Track client/downstream vs. proxy/upstream counters separately; never double-count user failures.

### Exercise 24 — HTTP 200, gRPC status = 14

**Answer:** gRPC still returned UNAVAILABLE in trailers; HTTP 200 does not guarantee RPC success. Use gRPC-aware clients/telemetry.

### Exercise 25 — 429 appears after increasing probe frequency

**Answer:** rate limiting may be protecting the system per policy, meaning the probe caused interference. Stop per stop rules, record the probe rate change and WAF/proxy counters; do not raise concurrency to defeat rate limits.

### Exercise 26 — Health endpoint returns 200 while business transactions fail

**Answer:** `/health` may not exercise dependencies/auth/tenants/large bodies. Scope conclusions to `/health`, and use passive production traces for business flows or an owner-approved dedicated synthetic endpoint.

### Exercise 27 — New TLS sessions fail while existing HTTP/2 streams stay healthy

**Answer:** suspect the new-connection path, cert rotation/mTLS, or conntrack/NAT/SYN backlog; stratify by connection age and gather peer/cert/context metadata. Do not tear down production pools to provoke failures.

### Exercise 28 — Server certificate chains differ across replicas

**Answer:** log per-peer IP/SNI/cert serial/issuer/chain and JDK trust mode, not just FQDN. The TLS terminator owner must verify uniform deployment.

### Exercise 29 — Small GET works, large response hangs

**Answer:** suspect PMTU/MSS, fragmentation/ICMP PTB, queueing, or app streaming; collect size-correlated TCP traces. Do not flood production file downloads to force errors.

### Exercise 30 — Failure coincides with a BGP flap

**Answer:** this is a hypothesis to test: source/return FIB, route event order, two-point packets/ACLs, clock offsets. Do not change metrics/BFD timers without bidirectional data.

### Exercise 31 — Proxy `UF` rises alongside connect timeouts

**Answer:** suspect upstream connection failure, but an aggregate `UF` counter can span many flows. Join request ID, upstream host, peer, timestamp, TCP captures, and proxy logs.

### Exercise 32 — Request not found in backend logs

**Answer:** the request may not have arrived, or log sampling/retention dropped it. Check log coverage and proxy/packet evidence before claiming the network dropped the packet.

### Exercise 33 — Packet capture shows no SYN-ACK

**Answer:** this only means none was observed at that point/hook/filter/window. Check capture drops/offload/interface/timestamps, plus backend egress and return routing.

### Exercise 34 — Pcap reports `dropped by kernel=100`

**Answer:** usually reflects packet loss in the capture pipeline, not necessarily WAN loss. Narrow capture scope/overhead, check kernel capture counters, and compare two-end sequences.

### Exercise 35 — Conntrack count is low after the outage

**Answer:** a current gauge does not rule out table exhaustion between probes. Inspect time series/`insert_failed`/drop counters for the exact node/epoch; do not flush conntrack to test.

### Exercise 36 — Collector is killed on timeout

**Answer:** this creates missing-not-at-random data; failed attempts can vanish from logs. Mark slot/attempt outcomes as unknown, log collector errors and stop reason, and never treat missing data as success.

### Exercise 37 — Client clock is +700 ms fast

**Answer:** do not subtract client UTC and server UTC for one-way latency; use clock offset estimates, request/trace IDs, TCP tuples, and same-process monotonic timings.

### Exercise 38 — Why log context revision?

**Answer:** avoids dumping route/DNS/proxy state on every request while tracking when config/route/node/version changed. If a context snapshot is stale, mark unknown instead of assuming nothing changed.

### Exercise 39 — When should measurement stop?

**Answer:** max attempts/time reached, 429s, overload/resource budget hit, credential exposure, unexpected side effects, owner request, or incident priority shift. Log stop reason and skipped slots.

### Exercise 40 — After an owner fix, is one failure-free run enough?

**Answer:** no. Compare the same source/target/Host/SNI/family/proxy/time/load, including high-risk cohorts and negative security tests, error rates/latency, active vs. pooled connections, remaining missingness, and rollout/rollback. Scope conclusions strictly to the tested conditions and window.

## 55. Frequently Asked Questions When Designing Repeated Checks

### 55.1. How often is often enough?

There is no fixed interval for all incidents. Know **how long the failure lasts, its periodicity, whether the endpoint tolerates probing**, and the strength of proof required. A 200 ms glitch won't fit 10-second `curl` probes; use passive traces/high-resolution metrics or event-triggered captures rather than firing hundreds of requests/s.

### 55.2. Should we run continuously for 24 hours to catch a rare failure?

Only with **approval, a rate/impact budget, retention, stop rules, and operational ownership**. In many environments, real-traffic telemetry and event-based sampling beat a `while true` loop and distort the system less. Every run's report must note coverage and missed windows.

### 55.3. Does zero failures in 100 checks mean the service is healthy?

No. With independent 1% failure probability, the chance of missing all errors in 100 tries is still ~36.6%. Moreover, synthetic probes may miss production load, session reuse, node/backend/region diversity, and real user transactions.

### 55.4. Should we disable proxy/TLS verification to isolate the issue?

Not in production without owner/security approval. Bypassing proxy/mesh or certificate checks alters the network path and security contract; a "success" obtained that way does not prove the real path works. Prefer metadata from actual routes/SSLContext/proxy logs and controlled comparisons.

### 55.5. Should I record HTTP status or tool exit code?

**Both**, while understanding the difference: exit code reflects tool/protocol/connect errors, while HTTP status reflects the HTTP responder. `curl exit=0, HTTP 503` is still an HTTP-level failure per endpoint contract; `exit=28, status=null` does not prove the server emitted an HTTP status.

### 55.6. Is `time_total` enough to isolate TCP/TLS?

No. `time_total` covers the whole attempt, which may include DNS, proxy, TCP, TLS, server processing, and redirects/download. Use valid stage timestamps, connection reuse/retry metadata, and server logs. Subtracting invalid milestones leads to false conclusions.

### 55.7. Why log both scheduled and actual start?

Because schedulers, CPU load, and earlier timeouts cause probes to **drift off-slot**. Logging only attempt ID and assuming 10-second spacing can misdiagnose BGP/DNS/certificate rotation periods.

### 55.8. Should DNS answers be logged on every attempt?

Depends on goal and cost. If time-varying DNS is suspected, record answers/rcodes/resolvers on relevant probes, noting `dig` can bypass app DNS caching. Recording the **actual peer IP** and resolver/TTL context revision is what ties DNS to real requests.

### 55.9. Can proxy retries distort the failure rate?

Yes: upstream 503 attempts can occur even while the final downstream request returns 200. Report **user-visible success** and **upstream error/retry amplification** separately, without double-counting source and destination reporters.

### 55.10. Should a 429 probe response count as a network error?

Usually this is **HTTP rate limiting**, which may be expected protective behavior. If the probe's own rate triggered 429, stop and mark experiment interference—do not raise concurrency to "power through" rate limits.

### 55.11. If no packet appears in `tcpdump` during an error, where was it lost?

Cannot be determined yet. It might have used another interface/namespace, missed the filter, been dropped by capture, been rewritten by TLS/IPsec/middleboxes, or never left the client. Two-point captures and logs/counters prove last-seen boundaries far better than absence in one capture.

### 55.12. Do UTC timestamps eliminate clock skew?

No. UTC provides a consistent representation, but local wall clocks can drift via NTP/steps; log ingestion lag can also invert order. Record clock offset/uncertainty, and use request IDs plus same-process monotonic durations.

### 55.13. Users hit failures while synthetic probes succeed—why?

Probes may differ in source/node, proxy, auth, URL/path, payload size, cache, request rate, backend selection, or connection pooling. Build **controls matching the same conditions** and inspect passive user traces. Never dismiss an incident just because a health endpoint returns 200.

### 55.14. How many logs are enough to prove root cause?

There is no fixed line count. You need a sound evidence chain from **specific attempt → condition/peer → failure boundary → downstream logs/packets** while ruling out major competing hypotheses. One request ID correlated across hops is worth more than 10,000 console lines lacking source/time.

### 55.15. When should the issue be handed off to another owner?

Once the boundary is clearly isolated: DNS resolver, CNI/route, firewall, LB/proxy, TLS/PKI, app/JVM/DB, or Wi-Fi/VPN provider. Report the **last observed point, next unknown, UTC, source/dest, and the exact measurement the owner needs to run**—do not transfer a ticket saying only "network is flaky."

## 56. Report and Handoff Template for a Measurement Experiment

This template lets peers verify **what was measured, when, under what conditions, whether samples were missed, and which cause is supported**:

```text
INCIDENT_ID / RUN_ID:
SERVICE_NAME=NETWORK_TROUBLESHOOTING
Problem statement / user impact / affected percentage:
Hypothesis H1/H2/H3 and predictions to falsify:
Approved scope, endpoint owner, change/control ticket:
Source workload/Pod/host, namespace, node, site, source IP:
Destination name, intended service/port/protocol and method/path:
Proxy/service mesh/egress settings, TLS/mTLS/SNI/ALPN:
DNS resolver/view and A/AAAA answers, actual peer IP family:
Expected backend/zone vs observed upstream host:
Run UTC start/end, timezone, clock sync/offset/uncertainty:
Tool name/version, command/flags (secrets redacted):
Scheduled cadence and jitter, actual attempt start/end:
Max attempts, max duration, timeout, retries, max concurrency:
Success criterion and stage-specific failure classification:
Scheduled slots / executed attempts / classified outcomes:
Success, HTTP errors, network errors, skipped, collector errors:
Confidence interval assumptions and sampling frame:
Run context revisions (routes, DNS, deployments, versions):
Result distribution by source/peer/family/backend/time window:
Latency p50/p95/p99 with n and treatment of timeouts:
Burst/episode times, consecutive failure lengths:
Backend/proxy logs/trace IDs and response provenance:
Packet capture points/filter/time/size/dropped counts:
BGP/BFD/NAT/conntrack/firewall/CPU/GC/queue event overlay:
Observed facts vs supported hypotheses vs counterexamples:
Missing telemetry, sample-selection bias, probe-induced effects:
Stop reason, data handling, retention and cleanup:
Owner of suspected boundary, next bounded measurement:
Approved fix/change ID, rollback and post-change validation:
Overall claim confidence and population/time limitations:
```

### 56.1. Passing Report Example: Source- and Upstream-Dependent Failure

> "Run `IF-LAB-20261208-01` monitored HTTPS `GET /health` from `worker-a` and `worker-b` via Service `payments`, with UTC start/end, 5s total timeout, and 60 approved attempts per source. Across 120 classified attempts, `worker-a→backend B` had 8/30 failures, `worker-b→B` had 1/30 failures, and both cohorts to backend A had 0/30. Source proxy logs linked actual upstream host B to most errors; several failures were proxy-local 503s while others were TCP timeouts lacking stage-level data. This provides evidence of a **source-path × backend interaction**, without proving backend B or a firewall is the sole cause. Network/mesh owners need to supply read-only route/ACL/conntrack data and two-end captures for one failing flow; do not change Service selectors or disable TLS. Note the sample reflects a synthetic health endpoint in this window, not the overall user failure rate."

### 56.2. Failing Report Example

> "Ran `curl` 500 times and got 3 errors, so the network is 99.4% stable. Restarting the gateway to test."

Invalid because it omits source, destination, timestamps, success criterion, collector gaps, proxy retries, conditions, traffic impact/budget, and root cause. A "99.4%" rate is unrepresentative if sampling is flawed; restarting a gateway is a risky change that destroys state.

### 56.3. Handoff by Boundary

| Boundary with Evidence | Owner | Minimum Evidence |
| --- | --- | --- |
| DNS answer/rcode/TTL | DNS/platform | Resolver/source, A/AAAA, per-attempt answer/time |
| Source IPv4/IPv6 route | CNI/network | Source IP/VRF, FIB changes, captures |
| Gateway firewall/conntrack | Security/network | Tuple, rule/state, drop counters/epoch |
| LB/backend selection | Edge/platform/app | Upstream host, response flags, request ID |
| TLS chain/SNI/PKIX | PKI/gateway/Java team | SNI/SAN, chain, runtime truststore, cert timing |
| Wi-Fi roaming/DHCP | Workplace/network | BSSID/SSID, link events, traffic loss window |
| VPN/BGP failover | Hybrid network/ISP | Route events, SA/return path, two-end packets |
| JVM/DB queues | App/SRE | TCP/TLS success, TTFB, traces/GC/DB pool |
| Observability gaps | Telemetry/platform | Skipped/collector errors, time-sync/retention |

If you lack permission to view firewall tables or DNS resolver logs, explicitly mark **UNKNOWN** so the owner can narrow it further. Never elevate privileges, alter routes, or disable policies just to produce a "clean" report.

## 57. Completion Checklist and Final Principles

A repeated check for **intermittent network failures** is properly designed when:

1. **Symptom and scope are locked:** source, destination, protocol/port, business symptom, affected cohort, and testable hypotheses.
2. **Attempt unit is exact:** client attempts, connections, upstream retries, and response outcomes are never mixed.
3. **Endpoint and success contract are pre-locked:** read-only action, expected HTTP/gRPC result, TLS hostname validation, timeout policy.
4. **Run manifest is recorded before outcomes:** owner, UTC window, max attempts/duration/concurrency, tool version, and cleanup plan.
5. **Every attempt is timestamped:** scheduled, actual start/end UTC, and monotonic elapsed where available; no arbitrary cross-host clock subtraction.
6. **Relevant context is captured:** source node/IP/namespace, resolver, A/AAAA, actual peer, family, route/VRF/proxy, backend, TLS/HTTP client mode.
7. **Schedule matches the goal:** fixed interval/jitter/event trigger, evaluating aliasing, detection probability, and overhead.
8. **Impact is bounded:** total request budget, timeouts, retry=0 in synthetic labs, bounded concurrency, stop-on-429/overload.
9. **Outcomes are split by layer:** DNS, IP/routing, TCP, TLS, HTTP/gRPC, user contract; never turn a timeout into an HTTP code.
10. **Missing data is logged:** skipped slots, collector errors, stale context, pcap drops; never treat unknown as success.
11. **Controls match time and traffic path:** source A/B, IPv4/IPv6, backend, new/pooled connections, off-peak/peak, payload size if permitted.
12. **Logs/metrics/traces/captures are correlated:** request ID, upstream host, route events, packet boundary, backend response provenance.
13. **Numbers are read properly:** counter vs. gauge, retries vs. client requests, error ratio with denominator and sample coverage.
14. **Bursts and tail latency are examined:** failure run length, event windows, p95/p99 with sample `n` and timeout treatment.
15. **Causality is not inferred from correlation alone:** look for counterexamples, clock skew, selection bias, workload/proxy shifts, and telemetry gaps.
16. **Security is never weakened:** do not bypass TLS/mesh/firewall/PKI, scan/flood production, or log tokens/passwords/PII.
17. **Conclusions follow evidence:** last observed point, next unknown boundary, confidence, population/time limits, exact owner.
18. **Post-change verification is approved:** compare same conditions/run design, both positive/negative security tests, sources/backends/families, and rollback—not just one HTTP 200.

**Core takeaway:** a repeated check is only valuable when **every attempt records when it ran, from where to where, over which path, under what conditions, which layer the outcome belongs to, and what other evidence it correlates with**. Seeing zero errors does not mean zero errors exist; seeing one timeout does not prove the transport network is broken. In the **NETWORK_TROUBLESHOOTING** module, **design safe measurements, preserve UTC and context, separate DNS → IP/routing → TCP → TLS → HTTP, run controls, and falsify hypotheses**, changing configuration only once sufficient evidence and approval exist.
