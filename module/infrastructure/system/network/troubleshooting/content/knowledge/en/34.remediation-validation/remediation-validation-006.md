# Monitoring Latency, Errors, and Resources Under Representative Load After a Change

An HTTPS outage between an application in data center A and an API in region B was just isolated: a wrong backup route or a firewall dropping the return path. Operations applies the approved fix. At 02:00, a `curl` command returns HTTP 200 in 80 ms and dashboards show all Pods `Ready`. Is the incident resolved? Not necessarily. During business hours, new connections could exhaust NAT ports, conntrack tables could fill, gateway queues could grow, and 2% of requests could take 4–8 seconds even while the health endpoint returns 200. Changing routing might also fix A→B traffic while breaking IPv6 clients or surviving mTLS sessions.

**Post-change validation** must prove simultaneously: **the application path is right**, **error rates and latency meet targets under representative load**, **resources stay safely below saturation**, **related flows suffer no regressions**, and **observation spans enough time to catch periodic faults**. A short off-peak smoke check is only initial functional proof; it never replaces operational validation.

This lesson belongs to the **Remediation and Validation** chapter of the **NETWORK_TROUBLESHOOTING** module. Learners practice isolating symptoms and blast radius across DNS → IP/routing → TCP → TLS → HTTP/gRPC, combining packet captures, logs, metrics, resource telemetry, and app outcomes to decide whether to keep the change, extend monitoring, or trigger rollback per **pre-agreed thresholds**.

> **Safety and boundaries:** All addresses, services, figures, queries, and timelines below are training examples. Never run load/stress tests in production, disable security, raise concurrency, modify routes/firewalls/CAs, or force failovers solely to validate. Prioritize observing **existing real traffic**; if load generation is needed, use staging/labs or synthetic load only with owner approval, safe endpoints, capped RPS, max requests, duration, timeouts, concurrency caps, data retention controls, and stop rules. **Never assume GET is harmless** if an endpoint triggers side effects. Preserve TLS hostname/certificate validation, mTLS, authz, and tenant isolation in every test.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **smoke tests**, **functional checks**, **canary observation**, **representative load validation**, **stress tests**, and **soak tests**.
2. Establish **pre-change baselines** and design post-change comparisons matching source, destination, transaction type, time window, IP family, proxy, and load.
3. Define **latency**, **error rate**, **throughput**, and **resource saturation** along user journeys and per network boundary.
4. Interpret p50, p95, p99, histograms, and timeouts/censored observations; avoid summing per-hop quantiles or excluding failures from samples.
5. Characterize **representative load** by RPS, concurrent connections, new connection rate, request/response sizes, protocol mix, session reuse, zone/backend distribution, peak windows, and burstiness.
6. Verify DNS, IP/routing, TCP, TLS, HTTP/gRPC, and return paths post-change rather than relying on `ping` or HTTP 200.
7. Collect metrics for CPU, memory, GC, heap, FDs/sockets, connection pools, ephemeral ports, conntrack, NAT, NIC/qdisc, packet loss, retransmissions, WAN, and TLS gateways.
8. Interpret counters/gauges, percentile histograms, `rate`/`increase`, sampling gaps, and label cardinality correctly.
9. Design cohort canaries, observation windows, stop thresholds, rollback triggers, and confounder-free controls.
10. Correlate incidents/logs/packets/traces with changes to isolate load-triggered regressions.
11. Report with **before–after–thresholds–evidence–scope–uncertainty** and hand off to the right owners.
12. Propose thorough validation without exceeding change/production authority or marking "fixed" from one-way signals.

## 2. "Remediation" and "Validation" Are Two Separate Steps

**Remediation** changes the condition causing failure: fixing routes, distributing trusted CAs, raising approved quotas, correcting DNS, tuning pools/policies, or updating timeouts based on evidence. **Validation** measures whether objectives were met **without introducing unexpected regressions**.

| Check Type | What It Proves | What It Does Not Prove |
| --- | --- | --- |
| Config diff / applied | Change deployed under change ID | Packets/app calls traverse intended path |
| Health/readiness | Process and one probe respond properly | User transactions/large payloads are healthy |
| Single `curl` 200 | One call passed at one moment | Low error rate under peak load |
| Canary under real traffic | Affected cohort behaves well under real load | All regions/backends if coverage is narrow |
| Representative load | Performance and stability inside defined envelope | Beyond envelope; disaster/failover unless tested |
| Controlled soak test | Memory/connection leaks or periodic bugs | Unexercised paths |
| Negative security regression | Forbidden actions remain rejected | Absolute security across all policies |

**Pitfall to avoid:** "Fixed, zero errors for 5 minutes" can fail once DNS TTLs expire, certs rekey hourly, or real RPS jumps 20x after the night shift.

## 3. Defining Pre- and Post-Change Targets

Sound targets specify service/flow, load, duration, and outcome types.

**Illustrative acceptance criteria** (not a universal enterprise SLO):

- Checkout→Payments `POST /authorize` via internal gateway using valid simulated auth in staging, with request mix matching baseline.
- Measurement window at least 30 minutes at peak-equivalent load after warm-up and rollout stabilization.
- End-to-end successful-request p95 ≤ 250 ms, p99 ≤ 700 ms, while tracking all timeouts and failed-request latencies separately.
- Network/TLS/HTTP 5xx error rate over eligible request denominator ≤ 0.5% across defined windows.
- No significant rise in TCP retransmissions, conntrack `insert_failed`, NAT allocation failures, gateway queue drops, or abnormal open FDs compared to baseline at matching throughput.
- No regressions across IPv4/IPv6, critical sites/tenants/backends, new/existing connections, or TLS/mTLS negative policy tests.

Thresholds **must be confirmed by service owners, SRE, security, and change control**, never picked from a clean post-fix chart.

### 3.1. SLO, SLI, KPI, and Acceptance Criteria

- **SLI (Service Level Indicator):** how an attribute is measured, e.g., successful request ratio or p99 latency.
- **SLO (Service Level Objective):** target for an SLI over a window, e.g., 99.9% of requests over 30 days.
- **Operational KPI:** supporting telemetry like CPU, retransmissions, BGP flaps, and queue depth.
- **Post-change acceptance criterion:** threshold locked **pre-validation**, often tighter than long-term SLOs, paired with explicit load and coverage conditions.

A 30-day SLO **does not** automatically mean "100% success over 5 minutes." Conversely, 5 minutes of success does not prove a 30-day SLO. State the **measurement window** and minimum sample requirements explicitly.

## 4. Verification Path Diagram: Application, Network, Resources

```mermaid
flowchart LR
    C["Client / workload<br/>DNS, TCP, TLS, HTTP"] --> P["Proxy / LB / gateway<br/>routes, queues, TLS"]
    P --> B["Backend application<br/>CPU, threads, pool"]
    B --> D["DB / downstream dependency"]
    C -. "client timings + request ID" .-> O["Metrics / logs / traces"]
    P -. "upstream retries, drops, latency" .-> O
    B -. "GC, queue, error status" .-> O
    D -. "pool wait / query time" .-> O
```

Site-to-site VPNs add firewalls, NAT, tunnels, WAN, and return routing. Kubernetes adds Node CNI, Service VIPs, EndpointSlices, and sidecars/meshes. Java HTTPS adds runtime TLS truststores/validation. **One HTTP 200** never tests all of these; align probes and telemetry to **what changed**.

### 4.1. Data Ownership Map

| Observation Point | What It Captures | Limitations |
| --- | --- | --- |
| Client/application | DNS→connect→TLS→TTFB→total, status, request ID | Connection reuse/proxies omit early stages |
| Client node | FIB, interface errors, TCP retrans, socket/ephemeral ports | Host namespace may differ from Pod |
| Firewall/NAT/VPN | Matched rules, CT/NAT/SA counters, ESP drops, return path | Aggregate counters; SA rekeys reset epochs |
| Proxy/ingress | Upstream host, response flags, retries, routes, queues | One client call may trigger many upstream tries |
| Backend | Handler time, errors, thread/DB pools, GC | Backend timers miss LAN/WAN RTT |
| Database/dependency | Connection waits, query latency, pool saturation | Errors may come from network on **another flow** |
| Monitoring | Time series, histograms, log events | Scrape/sample gaps, clock skew, ingest lag |

## 5. Baseline: Measuring "Before" with Matching Semantics

A valid baseline records:

1. **UTC window** pre-change, workload version, host/node, network context, routing, firewall/NAT policies, proxy/ingress config revisions.
2. **Traffic characteristics:** RPS, concurrency, new TCP/TLS connection rate, GET/POST/gRPC ratios, payload distributions, regions, client versions, and cache-hit percentage.
3. **Error definitions** and denominators; separate client-visible errors from upstream attempt errors.
4. **Latency definitions:** client end-to-end vs. server processing, timeout handling, percentiles/histogram buckets.
5. **Resource metrics:** CPU, memory, FDs/sockets, conntrack, NAT ports, NIC/qdisc, queues, GC.
6. **Known confounders:** deploys, autoscale events, cert rotations, failovers, cron jobs, DB load, marketing spikes, time of day.

If pre-change baselines are missing, **never fabricate baselines** from post-fix screenshots. Use comparable historical windows, canary/control cohorts, or explicitly mark `NO_COMPARABLE_BASELINE` and fall back to absolute thresholds and coverage—never claiming an ungrounded "80% latency drop."

### 5.1. Before–After Pitfall When Load Differs

Suppose pre-change p95 was 320 ms at 800 RPS and post-change p95 is 180 ms at 90 RPS. That does not prove the fix cut p95 by 44%: **the steep load drop** could explain all of it. Compare matching load bands and request mixes or stratify via control cohorts; if impossible, state the limit instead of quoting exact improvement percentages.

## 6. What Does Representative Load Mean?

**Representative load** means more than "reaching 500 RPS." Two workloads at identical RPS with different concurrency, TLS handshakes, body sizes, or cache hit ratios place vastly different stress on networks and servers.

| Load Dimension | What to Record | Network / Resource Impact |
|---|---|---|
| Request arrival rate | 1m/5m RPS/QPS and peak bursts | Queueing, CPU, rate limits |
| Concurrent requests | In-flight calls, HTTP/2 streams | Thread/DB pools, memory |
| New connections/s | TCP SYNs, TLS handshakes, resumption | SYN backlog, ephemeral ports, conntrack, crypto CPU |
| Persistent connections | Keepalive duration, HTTP/2 multiplexing | State memory, idle timeouts |
| Protocol mix | HTTP/1.1, HTTP/2, gRPC, UDP/QUIC | Flow control, retransmissions |
| Method and endpoint | GET/POST, cacheable vs. uncacheable | Backend/DB load and side effects |
| Request/response bytes | Small vs. large, streaming | MTU/throughput/NIC queues |
| Client/source mix | Sites, AZs, tenants, versions, IPv4/IPv6 | Routes, NAT/ACLs, peers |
| Backend affinity | Sticky sessions, LB weights, canary ratios | Hotspots, tail latency |
| Time structure | Bursts/cron/peaks/troughs, ramp rates | Periodic saturation and failover |
| Errors/retries | Retry/hedge policies, client timeouts | Amplification/load feedback |
| Security mode | TLS/mTLS, cert rotation, authz | Handshake cost and policy enforcement |

Typically you want **two perspectives**: existing **live production load** via passive telemetry plus a bounded **lab/staging test** validating specific hypotheses under modeled load. Never use production to discover breaking points.

## 7. Functional, Representative, Stress, and Soak Testing

| Test Method | Objective | When Appropriate |
|---|---|---|
| Smoke/functional | Core end-to-end path works | Right after low-risk change |
| Canary under normal load | Watch a cohort under real traffic | Controlled rollouts |
| Representative load | Validate near-expected load/mix | Staging/lab; passive production |
| Capacity test | Map throughput vs. latency/errors up to envelope | Dedicated authorized test environments |
| Stress test | Push past capacity to expose failure modes | Never run unapproved in production |
| Soak/endurance | Surface leaks or rising queues/state over time | Test environments; or long passive prod watch |
| Chaos/failover drill | Verify resilience under intentional faults | Only with change/rollback approval |

Running `hey -n 10000 -c 500` **is not default validation**; it can overload targets and distort representative load. Never run load generators without approved budgets and targets.

## 8. Safe Post-Change Validation Cadence

```mermaid
flowchart TD
    A["Pre-change baseline + acceptance/rollback criteria"] --> B["Approved change applied"]
    B --> C["Safety smoke + security negative checks"]
    C --> D{"Critical smoke passes?"}
    D -->|No| R["Stop rollout / owner-approved rollback"]
    D -->|Yes| E["Canary or observe existing real traffic"]
    E --> F["Measure latency + errors + resources<br/>at representative envelope"]
    F --> G{"Within thresholds and coverage?"}
    G -->|No| H["Investigate cause; stop/roll back per policy"]
    G -->|Yes| I["Extend observation incl. peak/periodic risks"]
    H --> I
    I --> J["Document evidence and handoff"]
```

This is a decision framework, not auto-rollback logic. Define **stop/rollback rules** and authorized decision-makers upfront. Choosing **hold rollout** instead of immediate rollback can be appropriate when signals are ambiguous or traffic is thin, depending on severity and impact.

## 9. Pre-Measurement Run Manifest and Approvals

```yaml
run_id: RV-20261208-01
service: checkout-to-payments
change_id: CHG-EXAMPLE-042
objective: Verify return route/firewall fix under representative load
owner: net-sre-and-app
window_utc:
  start: '2026-12-08T09:00:00Z'
  end: '2026-12-08T09:45:00Z'
scope:
  source_sites: [dc-a]
  dest_service: payments.internal.example
  critical_protocols: [https, grpc]
  client_groups: [ipv4, ipv6, new_tcp, pooled]
traffic:
  production_load_generation: none
  mode: passive_plus_approved_canary
  expected_peak_rps_band: '600-900'
  request_mix_reference: baseline-window-01
acceptance:
  success_contract: app_result_and_tls_validation
  latency_slis: [client_p95, client_p99]
  error_slis: [client_5xx, timeout, tls_failures]
  resource_slis: [conntrack_pressure, nat_alloc_failure, retransmits, cpu]
stop_and_rollback:
  owner_approval_required: true
  thresholds: pre-agreed-change-runbook
observability:
  source: client_proxy_backend_gateway
  time_zone: UTC
  retain: approved-short-window
  sensitive_data: redact
```

This is an **illustrative document example**, not a lab YAML or job-creation command. Replace `expected_peak_rps_band` and thresholds with **owner-confirmed** figures for real systems. Never deploy this template blindly into production.

## 10. Success and Failure Criteria by "Which Request?"

A request succeeds only beyond `TCP established`:

- DNS picks the **intended destination**/zone/record per contract.
- IP/routing and return paths satisfy firewall/NAT/VPN policies without bypassing design.
- TLS handshakes pass with certificate/hostname verification intact, valid mTLS identity, and ACLs enforced.
- HTTP status/gRPC trailers and **business payload** match contract; gateway 200 does not guarantee backend execution.
- Latency stays within user-experience budgets, not merely server handler time.
- No dangerous retry amplification or unsustainable resource pressure occurs.

**Classify failures explicitly:** `dns_failure`, `tcp_connect_timeout`, `tls_validation_failure`, `http_5xx`, `grpc_unavailable`, `request_deadline`, `bad_response`, and `unknown`. Never label TCP timeouts as HTTP 503. If a client gets 503 from a proxy due to a failing backend, record both **client-visible HTTP 503** and the underlying backend transport error rather than conflating them.

## 11. Which Latency Is Being Measured?

An HTTPS call spans multiple stages. Define start and end points before writing `p95 < 250 ms`:

```text
Client starts request
  |- DNS / hostname lookup       (if needed)
  |- TCP connect / proxy CONNECT
  |- TLS handshake / cert verify (if new connection)
  |- Request write + transit
  |- Proxy queue / upstream connect / backend processing
  |- First response byte (TTFB)
  `- Read full response / streaming complete
Client reports complete or timeout
```

| Latency SLI | Start / End | Caveats |
|---|---|---|
| Client end-to-end | App start → app result | Includes retries, DNS, network, client processing |
| DNS lookup | Query start → answer | Cached often; app/runtime resolvers differ |
| TCP connect | SYN → connected | Happy Eyeballs, proxies, SYN retries, reuse |
| TLS handshake | ClientHello → verified channel | Only on handshakes; TLS 1.3/resumption varies |
| Time to first byte (TTFB) | Request start → first byte | Blends proxy wait, backend, and network |
| Total HTTP | Initiation → body complete | Depends on payload size/streaming; streams stay open |
| Upstream service | Gateway start → upstream result | Covers proxy→backend hop, not end-to-end |
| Backend handler | App ingress → handler finish | Excludes client DNS/connect and return transit |
| gRPC unary latency | RPC start → final status/trailers | HTTP 200 alone is incomplete; check `grpc-status` |
| Long-lived stream | Per-message latency or stream duration | Never compare raw stream duration to unary RPCs |

**Never sum p99 percentiles** across DNS, TCP, TLS, proxy, and backend to estimate end-to-end p99. The quantile of a sum does not equal the sum of quantiles because tail events hit different requests at each layer. Use **per-request traces/timings sharing a request ID** to decompose stages while reporting one **primary end-to-end SLI**.

## 12. p50, p95, p99: Inspecting the Slow Tail

Across 1,000 sorted successful requests, **p95** is roughly the threshold 95% of samples do not exceed, and **p99** is near 99%. Exact interpolation depends on histogram/quantile implementation—document your metric source and aggregation.

| Observation | Meaning | Unwarranted Inference |
|---|---|---|
| Median/p50 ~50 ms | Most requests are fast | No subset of users is timing out |
| p95 climbs 120→300 ms | Slow tail widened in sample | Network is root cause without layer breakdown |
| p99 spikes, p50 flat | Subset hit queueing/retries/routes/GC | All backends are failing |
| Average drops | Mean across sample fell | Tail user experience improved |
| p99 drops as timeouts are dropped | Histogram tracks successes only | Incident is fixed |
| p99 steady while error rate climbs | Failed calls left latency metrics | No regression occurred |

**Always report error rates alongside latency**, because cutting off slow calls via a 1-second timeout makes successful-request histograms look spotless while breaking users.

### 12.1. "Latency p99" Usually Means *Conditional on Success*

If measuring only successful durations, label it `p99_success=...` and report `timeouts_total`, `failures_total`, and timeout budgets/censoring separately. A 5-second timeout has no completion latency; **never record it as 0 ms**. For SLIs like "completed under 250ms with valid response," track **good requests / eligible requests** instead of conditional p95 alone.

### 12.2. Windows and Sample Size

A p99 over 20 samples is statistically fragile; one sample shifts it wildly. Pair before/after comparisons with `n`, time windows, source cohorts, cache/reuse rates, method/payload mixes, and timeout counts. If metrics drop out or scrape intervals exceed burst durations, **do not claim stability** from a flat p99 chart.

## 13. The Mistake of Averaging p99 Across Multiple Instances

Never average backend A's and B's p99 to get service-wide p99. Example:

- Backend A serves 95% of requests at p99 = 120 ms.
- Backend B serves 5% of requests at p99 = 2 seconds.

A simple mean `(120+2000)/2 = 1060 ms` misrepresents users; even a weighted average of percentiles **is not** the mixture's percentile. With **Prometheus classic histograms**, sum `_bucket` series across matching cohorts **first**, then apply `histogram_quantile`. Ensure buckets share identical boundaries and adequate export coverage.

```promql
# Classic histogram example. Verify exact metric and labels exist in deployment.
histogram_quantile(
  0.99,
  sum by (le, service) (
    rate(http_request_duration_seconds_bucket{service="payments"}[5m])
  )
)
```

**Note:** this estimates the quantile over **recorded histogram events**, which may exclude unrecorded timeouts or client-side calls. Prometheus native histograms use different syntax (e.g., `histogram_quantile` over native histogram rates); match your type/version. Keep `le` in classic histogram aggregations.

## 14. Goodput, Throughput, Concurrency, and Connection Rate

**Throughput** measures requests/s or bytes/s; **goodput** counts contract-compliant successful work **without double-counting retries**. One client request retried three times can:

- Generate 3 upstream attempts.
- Consume backend CPU, conntrack, TLS handshakes, and sockets.
- Deliver only 1 final response to the user (pass or fail).

Track at least:

1. Incoming eligible client requests/s and completed good requests/s.
2. Proxy/upstream attempts/s and retry/hedge counts.
3. New TCP connections/s, active sessions, and TLS handshakes/s.
4. Bytes/s, packets/s, and average/p95 payload sizes.
5. Concurrent requests/streams and queue waits.

By **Little's Law**, under steady state over a balanced window:

\[
L \approx \lambda W
\]

where \(L\) is average requests in system, \(\lambda\) is arrival/completion rate (requests/s), and \(W\) is mean response time (s). This is a **steady-state mean relationship**, not a formula for p99 or permission to push production concurrency. During saturation, arrivals exceed departures, queues grow, and steady state breaks; inspect `inflight` and `queue depth` directly.

## 15. CPU Utilization: Busy Percentage Is Not Full Capacity

60% host CPU does not mean zero saturation:

- A single thread/core sits at 100% while other cores idle.
- Cgroup CPU quota throttling occurs despite spare host CPU.
- SoftIRQ/crypto CPU processing packets or NIC queues saturate.
- JVM GC or kernel scheduling latency climbs.
- VM CPU steal, noisy neighbors, or delayed autoscaling appear.
- Gateway/router ASIC dataplane saturates while control-plane CPU looks low.

| Metric | What It Measures | How to Interpret |
|---|---|---|
| CPU usage / allocated cores | Total container/node CPU | Compare against quotas/requests, not just host total |
| Cgroup throttled periods/time | CPU quota throttling | Throttling spikes p99 even at low average CPU |
| Per-core/softirq load | Hot core or network path | Check core distribution and NIC IRQ affinity |
| Run queue/scheduler latency | Wait time for CPU | Can delay TLS/HTTP handlers |
| Gateway crypto CPU | ESP/TLS handshake cost | Spikes under high new-connection rates |
| Autoscaler actions/events | Pod/node scaling and readiness | Load spikes hit cold starts/rollouts |

A solid conclusion: "At the same ~800 RPS, p99 rose post-change alongside quota throttling on the canary while the control cohort stayed flat" provides **correlating evidence**, still needing TLS/network-path checks and config diffs before naming CPU the sole cause.

## 16. Memory and GC: Leaks Surface Over Time

A 5-minute check can miss memory leaks or cache growth triggered by route changes or cert rotations. Track:

- Container RSS/working set, OOMKill events, limits, and headroom.
- Java heap used/committed, allocation rate, and GC pause duration/frequency.
- Direct/off-heap buffers (Netty), native TLS memory, and thread stacks.
- Open connections/sockets/FDs, queued requests, and body buffers.
- Proxy/gateway memory per active connection/stream.

**Rising memory is not always a leak**: caches warm up and plateau, and JVM committed heap may not shrink as used heap drops. Watch trends under steady equivalent load across multiple GC cycles. If production SLOs cover long-lived sockets, span idle timeouts and recycle intervals or mark "insufficient soak duration" rather than assuming PASS.

### 16.1. Key JVM Metrics to Correlate with p99

| Metric | Question |
|---|---|
| `jvm_gc_pause_seconds_bucket` | Do pauses align with request tail spikes? |
| `jvm_memory_used_bytes` | Does used heap climb with request count or plateau? |
| `jvm_threads_live_threads` | Abnormal thread counts or pool queues? |
| HTTP client pool leased/pending | Are callers waiting on connections? |
| Reactor/Netty event-loop pending tasks | Backpressure or event-loop blocking? |
| App request queue duration | Delays before business handler runs? |

Metric names vary by Micrometer/runtime/exporter. **Never assume exact names exist**; check enabled instrumentation per access policy. GC pauses coinciding with timeouts are clues requiring per-request correlation and gateway/network error checks.

## 17. Sockets, File Descriptors, and Ephemeral Ports

Changes to gateways, NAT, or HTTP timeouts can boost **new connection rates**, exhausting ephemeral ports or FDs well before RPS peaks. Watch:

- Active TCP sockets: `SYN-SENT`, `ESTABLISHED`, `TIME-WAIT`, accept queue/`SYN-RECV`.
- Open FDs vs. `ulimit` and process caps.
- Client ephemeral source-port ranges, local socket errors, and NAT PAT port utilization if available.
- HTTP client pool leased/idle/pending/timeouts.
- TCP retransmissions, RTOs, RSTs, and listener backlog drops.

```bash
# Read-only on the exact authorized host/namespace:
ss -s
ss -tn
ss -tin
cat /proc/sys/net/ipv4/ip_local_port_range
cat /proc/sys/fs/file-nr
```

`ss -s` is an aggregate snapshot; high `TIME-WAIT` **does not automatically mean ephemeral port exhaustion** when ranges/reuse/5-tuple headroom suffice. `file-nr` tracks system-wide allocations, not one process's FD count. Host stats may differ from Pod namespaces. **Never** alter `ip_local_port_range`, `tcp_tw_reuse`, or client pool caps in production from a single snapshot.

## 18. Conntrack, NAT/Firewall State, and Return Paths Under Load

A route/firewall fix may steer **new flows** into the right tunnel while overloading an un-sized gateway's state table. Failure modes include:

- Conntrack table pressure, `insert_failed`, or state insertion errors.
- NAT port allocation failures / port exhaustion.
- HA firewall state sync lagging behind CPS, failing only on active failover.
- Forward policy permitting traffic while asymmetric return drops replies.
- TCP SYN queue / conntrack GC saturation; UDP/QUIC idle timeouts.
- Cloud network appliance throughput/pps/session quotas hitting caps.

```bash
# Authorized Linux host, read-only; tool availability varies.
sysctl net.netfilter.nf_conntrack_count
sysctl net.netfilter.nf_conntrack_max
sudo -n conntrack -S
ip -s link
```

`count/max` are point-in-time gauges missing peaks between scrapes. `conntrack -S` exposes per-node/kernel counters requiring comparisons within **the same counter epoch** and gateway—never subtract across reboots or HA failovers. Not all platforms use Linux `nf_conntrack`: hardware firewalls, cloud NAT gateways, and eBPF dataplanes have separate counters. **Never flush conntrack** to test; you risk dropping site-wide sessions.

## 19. NIC, Qdisc, Packet Loss, Retransmissions, and WAN

As throughput climbs, NICs or queues can bottleneck even with spare app CPU. Monitor:

- Interface `rx/tx_errors`, `rx/tx_dropped`, discards, ring/driver/IRQ limits.
- Qdisc backlogs, drops, overlimits; egress shaping/policing.
- TCP retransmits/RTO, RTT, and p95/p99 RTT where instrumented.
- VPN ESP encrypted/decrypted bytes/packets, replay/auth drops, rekeys, and SA epochs.
- Provider WAN bandwidth/latency/jitter/loss, BGP/BFD flaps, route shifts.
- MTU/MSS/ICMP Packet Too Big, small vs. large payload behavior.

```bash
ip -s link
ss -tin
# If authorized to inspect qdiscs, read-only:
tc -s qdisc show
```

**Never sum NIC, qdisc, firewall, and TCP retransmit drops to calculate "total packet loss"**: these are sequential stages where one packet can count multiple times or represent capture buffer drops rather than wire loss. `tcpdump dropped by kernel` reflects collector capture limits, **not** proven WAN packet loss.

### 19.1. MTU in Validation

Large payloads may pass over private circuits yet stall over backup IPsec tunnels due to encapsulation reducing PMTU. A tiny passing smoke GET never rules out upload/stream faults. Check **payload-size cohorts**, TCP MSS, DF/ICMPv4 Fragmentation Needed, IPv6 ICMPv6 Packet Too Big, gateway ICMP policies, and app timeouts. Never generate large production transfers or tweak MSS blindly.

## 20. DNS, TTL, TLS, and HTTP Under Representative Load

Timeout spikes often align with:

- DNS TTL expiries, overloaded resolvers, or split DNS returning another backend IP.
- Rising new connections/s slowing TLS handshakes, mTLS checks, or OCSP.
- SNI/LB selecting a replica with a broken certificate chain post-rotation.
- Exhausted client connection pools queueing requests.
- Ingress proxy 503 (`no healthy upstream`), HTTP 504 (retries/deadlines), or app 500s.
- WAF/rate-limit 429s caused by canary/test load exceeding quotas (confounding results).

**Give each suspected layer its own SLI**, avoiding metric noise. When changing DNS policy, verify resolver A/AAAA answers, client peers, TTLs, and outcomes; when changing return-route firewalls, focus on TCP connects, SYN/SYN-ACK, CT/NAT drops, and TLS/HTTP under the affected cohort.

### 20.1. HTTPS Succeeding While Business Logic Fails

If proxies log HTTP 200 while gRPC returns `grpc-status=14` or business payloads fail validation, **validation FAILS** for user transactions. Record expected bodies/results, response sources, and request IDs where authorized. If restricted to `/health`, scope conclusions strictly to `/health` and supplement with passive business traces.

## 21. Choosing Load Sources: Observe Real Traffic First

In production, **observing live traffic** is usually the safest, richest evidence source:

- Downstream client request metrics: success/error counts and duration distributions.
- Ingress/gateway and client access logs carrying request/trace IDs.
- End-to-end distributed tracing with representative route/error sampling.
- Real-user monitoring (RUM) honoring privacy controls.
- Passive host/network counters, proxy errors, and drop counters.
- Reversible canary traffic from a real user/workload cohort.

Synthetic probes should only **supplement** targeted paths, never replace real traffic mixes. Before simulating peak load in staging/labs, measure **real load distributions** first so simple `/health` loops don't create false capacity confidence.

### 21.1. Open vs. Closed Generators and Coordinated Omission

**Closed-loop generators** send the next request only after the previous finishes. When backends slow down, the generator throttles itself, **shrinking load during saturation** and flattering reported latencies—known as *coordinated omission*. **Open-loop arrival schedules** model independent arrivals regardless of server speed, though queues can explode without hard caps.

| Mode | Pros | Risks |
|---|---|---|
| Closed-loop `n` clients | Simple, caps outstanding ~`n` | Arrival rate drops when slow, missing external queue wait |
| Open-loop fixed arrivals/s | Models real peak demand better | Queue/concurrency spirals if server falls behind |
| Open-loop + hard caps | Measures queueing/saturation safely | Must track dropped/late scheduled arrivals |
| Passive real traffic | Zero added load | Shifting mixes, sampling gaps |
| Canary traffic split | Compares old/new at same moment | Selection bias if cohorts span different tenants/zones |

Never "fix" coordinated omission by slamming production with uncapped requests. In owner-approved staging, define **arrival process, max inflight, max attempts/duration, timeouts, and stop thresholds**, logging any scheduled requests that failed to dispatch on time.

## 22. Designing Canaries and Control Cohorts

When a change hits a subset of gateways/Pods/zones, compare:

1. **Canary group:** receives the change and routed traffic slice.
2. **Control group:** unchanged baseline measured simultaneously under comparable load.
3. **Stratified cohorts:** tenants, regions, IP families, upstream backends, response sizes, new vs. persistent connections.
4. **Pre-change baseline:** reveals longer trends while remaining sensitive to time-of-day shifts.

If a canary serves light internal calls while the control handles heavy customer peaks, comparing raw p99 is **unfair**. Match request mixes/loads or stratify comparisons, documenting all selection biases.

### 22.1. Phased Expansion Without Auto-Ramping Unchecked

An owner-led rollout might step 1% → 5% → 25% → 100%, each gated by minimum duration, sample count, and acceptance checks. Those percentages are illustrative; **there is no universal canary schedule**. If data lags, load is unrepresentative, or error budgets burn, choose **HOLD** rather than blindly advancing. Automated rollbacks require pre-approved permissions and criteria—never hardcode ad-hoc auto-rollbacks into study scripts.

## 23. Separating Before/After Over Comparable UTC Windows

Before:

```text
Baseline period: 2026-12-08 08:00-08:30 UTC
Traffic: 720-850 client requests/s
Peak concurrent requests: 950
Request mix: 60% GET /lookup, 30% POST /authorize, 10% gRPC
Sources: 80% dc-a IPv4, 20% dc-b dual-stack
p95_success: 290ms; p99_success: 870ms
Client failures: 1.8% (eligible requests)
Gateway CT insert_failed: rising during peak
```

After change (illustrative data):

```text
Validation period: 2026-12-08 09:00-09:30 UTC
Traffic: 710-860 client requests/s
Peak concurrent requests: 970
Request mix/sources: near baseline within agreed tolerance
p95_success: 180ms; p99_success: 410ms
Client failures: 0.3%
Gateway CT insert_failed: no increase across same node/counter epoch
```

You can report **improvement correlated with the change** under this sample envelope, yet claiming a **causal fix** still requires routing/firewall/CT/per-request proof for the original fault, ruling out concurrent upstream edits, and checking controls. Should traffic later climb to 1,500 RPS, passing at 800 RPS **never guarantees** capacity there.

### 23.1. When Both Baselines and Traffic Fluctuate

Instead of cherry-picking two summary p99 numbers, inspect time series:

- Binning by RPS bands and request mix.
- Same-hour/day cohorts across periodic traffic cycles.
- Canary vs. control within the exact same minute.
- Multiple consecutive windows to confirm sustained behavior.
- Consistent timezones and scrape intervals.

Never compare `5-minute p95` directly against `30-minute p95` without noting window differences. Post-change, separate any **warm-up period** from the steady-state window so cold caches or connection ramp-up don't bias results.

## 24. Capturing Single-Call Client Timings with `curl` Without Skipping TLS

```bash
# One owner-approved read-only GET from the exact source path.
# Never add --insecure or bypass proxies/auth.
curl --silent --show-error --output /dev/null \
  --connect-timeout 2 --max-time 8 --retry 0 \
  --write-out 'remote=%{remote_ip} local=%{local_ip} code=%{http_code} dns=%{time_namelookup}s tcp=%{time_connect}s tls=%{time_appconnect}s ttfb=%{time_starttransfer}s total=%{time_total}s\n' \
  'https://payments.internal.example/health'
```

Inspect exit codes separately. `http_code=000` means **no HTTP status arrived**, not a literal status code. `time_connect`, `time_appconnect`, and `time_starttransfer` are **cumulative milestones**, not additive segment durations. Proxies/HTTP CONNECT, TLS reuse, DNS caching, and IPv6 Happy Eyeballs shift stage timings.

To validate **real Java/gRPC behavior**, `curl` cannot replace the app's TLS provider, truststore, mTLS, retries, or connection pool. Use passive app/client telemetry, library tracing, or the service's authorized test harness. If an unauthenticated probe gets 401/403, that may reflect valid security policy rather than a transport regression.

## 25. Bounded Bash Lab Probe: Hard Request and Duration Caps

This example is **strictly for authorized lab/staging setups**. Max 12 sequential GETs spaced 10s apart post-completion, 5s max timeout each, zero retries. In production, rely on passive metrics rather than running probe loops yourself.

```bash
#!/usr/bin/env bash
set -u
url='https://payments.example/health'
run_id='RV-LAB-001'
n=12

printf '%s\n' 'run_id,attempt,start_utc,end_utc,remote_ip,http_code,exit_code,dns_s,connect_s,tls_s,ttfb_s,total_s,result'
for ((i=1; i<=n; i++)); do
  start=$(date -u '+%Y-%m-%dT%H:%M:%SZ')
  data=$(curl --silent --output /dev/null \
      --connect-timeout 2 --max-time 5 --retry 0 \
      --write-out '%{remote_ip},%{http_code},%{time_namelookup},%{time_connect},%{time_appconnect},%{time_starttransfer},%{time_total}' \
      "$url" 2>/dev/null)
  rc=$?
  end=$(date -u '+%Y-%m-%dT%H:%M:%SZ')
  IFS=, read -r peer code dns connect tls ttfb total <<< "$data"
  if [[ "$rc" -eq 0 && "$code" == '200' ]]; then outcome=success
  else outcome=fail; fi
  printf '%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s\n' \
      "$run_id" "$i" "$start" "$end" "$peer" "$code" "$rc" \
      "$dns" "$connect" "$tls" "$ttfb" "$total" "$outcome"
  if (( i < n )); then sleep 10; fi
done
```

**Script limitations:**

- **Gap-after-completion** pacing, not fixed 10-second start intervals.
- `date` logs whole seconds; inadequate for sub-second correlation without finer clocks.
- Treats only HTTP 200 as success per **lab definition**; adapt for endpoints expecting HTTP 204.
- Stderr is suppressed to avoid printing sensitive URLs/headers; real incidents must capture **redacted error reasons** securely, not exit codes alone.
- Empty/zero timing fields mean the stage didn't finish or wasn't measured—never treat failed handshakes as 0 ms.
- Behind proxies, `remote_ip` shows the proxy peer, not the backend.
- Bash loop requires Bash (not POSIX `sh`); curl flags depend on tool version/environment.
- Creates no files and holds zero production change rights; logging/retention follow owner rules.

Twelve sequential GETs **never simulate** 800 RPS production load. They illustrate a **controlled smoke probe**; never bump `n` carelessly into a stress loop.

## 26. PowerShell Total Elapsed Timing with Stopwatch

In Windows labs, measure elapsed request durations without wall-clock drift:

```powershell
# Lab only; GET endpoint is approved read-only.
$Uri = 'https://payments.example/health'
$RunId = 'RV-WIN-LAB-001'
$MaxAttempts = 8

'run,attempt,start_utc,end_utc,elapsed_ms,http_status,result'
for ($i=1; $i -le $MaxAttempts; $i++) {
    $start = [DateTimeOffset]::UtcNow.ToString('o')
    $watch = [System.Diagnostics.Stopwatch]::StartNew()
    $status = ''
    $result = 'fail'
    try {
        $response = Invoke-WebRequest -Uri $Uri -Method GET -TimeoutSec 5 -UseBasicParsing
        $status = [string][int]$response.StatusCode
        if ($status -eq '200') { $result = 'success' }
    } catch {
        # Avoid logging tokens/URLs or raw exceptions without redaction.
        $result = 'fail'
    } finally { $watch.Stop() }

    $end = [DateTimeOffset]::UtcNow.ToString('o')
    '{0},{1},{2},{3},{4},{5},{6}' -f $RunId,$i,$start,$end,$watch.ElapsedMilliseconds,$status,$result
    if ($i -lt $MaxAttempts) { Start-Sleep -Seconds 10 }
}
```

This does not give stage timings. Windows PowerShell 5.1 and PowerShell 7 behave differently on HTTP 4xx/5xx/TLS and `-UseBasicParsing`; the `catch` block above **loses the HTTP status code when throwing**. Use `curl.exe -w` or controlled exception parsing to distinguish HTTP 503 from connect timeouts. Never set a global certificate validation callback trusting all certs.

## 27. Load Generation Tools: Choosing Safely Without Creating Outages

Teams may use k6, JMeter, Gatling, Locust, wrk, vegeta, hey, or native harnesses. This lesson **never asks you to install or run** these on production. When given an authorized test environment:

| Test Plan Requirement | How Tool Config Must Enforce It |
|---|---|
| Authorized target | Host, source, method/path, test identities/tokens via secrets manager |
| Arrival schedule | RPS, burst patterns, ramps, jitter, max duration |
| Concurrency hard cap | Max inflight, max virtual users, no unbounded queues |
| Client behavior | Keep-alive/HTTP2, retries, DNS, TLS validation, mTLS, caches, redirects |
| Request mix | Weighted endpoints, payload sizes, protocol mix, think time |
| Result definitions | HTTP/gRPC app statuses, timeout and TLS failure classes |
| Measurement | p50/p95/p99, error rates, achieved RPS, dropped iterations |
| Stop rules | 429/overload, response time, resource saturation, owner halt |
| Context | Test origin/region, load-generator CPU/network limits |
| Artifacts | Time sync, redacted raw summaries, run IDs and versions |

If the load generator's CPU or network saturates first, metrics reflect a **client bottleneck**, not service capacity. Track generator CPU, actual dispatched RPS, late/aborted iterations, and network paths. Never confuse "target VUs" with actual completed RPS.

## 28. PromQL Metrics: Availability and Timeouts Need the Right Denominator

Suppose instrumentation exports counter `client_requests_total` labeled `result=success|http_error|timeout|tls_error` (illustrative names). 5-minute error ratio:

```promql
sum(rate(client_requests_total{service="payments",result!="success"}[5m]))
/
clamp_min(sum(rate(client_requests_total{service="payments"}[5m])), 1e-9)
```

**Requirement:** the exporter must count **every client request exactly once**, including timeouts. Counting only requests **reaching the server** drops pre-server connect timeouts from the denominator and fakes high availability. With proxy HTTP 5xx, count client outcomes rather than double-counting upstream retries.

### 28.1. gRPC Protocol

In gRPC, HTTP status 200 can accompany non-zero `grpc-status` trailers. Base gRPC result metrics on **RPC status** rather than HTTP status alone. Measure long-lived streams via defined per-message or per-RPC semantics instead of open stream count alone.

### 28.2. Queries During Downtime and Missing Data

With no samples, queries return empty results. **Empty is not 0% errors.** With tiny sample counts and denominators near zero, `clamp_min` prevents division by zero mathematically without proving SLO compliance. Validation must check sample coverage, target `up` status, scrape gaps, and minimum eligible requests.

## 29. PromQL Metrics: p95/p99 on Classic Histograms

```promql
histogram_quantile(
  0.95,
  sum by (le, service) (
    rate(client_request_duration_seconds_bucket{service="payments"}[5m])
  )
)
```

```promql
histogram_quantile(
  0.99,
  sum by (le, service) (
    rate(client_request_duration_seconds_bucket{service="payments"}[5m])
  )
)
```

**Never assume these metric names exist**; verify exact names, labels, `le` buckets, and whether histograms record successes only or all completed calls. `histogram_quantile` **estimates quantiles from buckets**, sacrificing accuracy if buckets are coarse, samples are sparse, or sampling drops outliers.

### 29.1. Plotting Throughput and Outcomes Together

```promql
# Overall client request rate
sum(rate(client_requests_total{service="payments"}[5m]))

# Successful client request rate
sum(rate(client_requests_total{service="payments",result="success"}[5m]))

# Example upstream retry ratio: only if retries counter and source align
sum(rate(proxy_upstream_retries_total{service="payments"}[5m]))
/
clamp_min(sum(rate(client_requests_total{service="payments"}[5m])), 1e-9)
```

Proxy retry counters and client request metrics may originate from different scopes/exporters with mismatched sampling; interpret only when semantics align. Pair histogram p99 with throughput, success/error rates, timeout counts, and minimum sample size.

## 30. Resources Under Load: Same Counter Epoch and Same Node

Read counters as **deltas within the same node, interface, and SA epoch**, especially after restarts or HA failovers:

- Rising `node_network_receive_drop_total`/`transmit_drop_total` must tie to exact interfaces and windows.
- `nf_conntrack_insert_failed` (names vary) must tie to the exact gateway/node/namespace without mixing hosts.
- IPsec SA encrypted/decrypted/replay counters **reset on rekey** or active HA member switch.
- Proxy `upstream_rq_retry` and `upstream_cx_connect_fail` counters reset on process restarts.
- JVM GC cumulative counts reset across restarts and runtime upgrades.

For example, pre-change gateway A1 showed `ct_drops=10000`, and post-HA-failover A2 shows `ct_drops=50`. Never claim "drops fell 99.5%" across **two different counter epochs**. Likewise, two `conntrack_count=2000` snapshots miss a 200,000 spike in between because it is a gauge.

### 30.1. Headroom and Stop Thresholds

No single "CPU under 80%" fits every service. Ultra-low-latency services may degrade at 70% single-core CPU, queued event loops, or 90% conntrack, while batch jobs run fine at 95% CPU. Base **resource headroom thresholds** on capacity models, SLOs, autoscaling/queueing behavior, and approved risk tolerance. Breaching resource headroom can trigger **HOLD** even while HTTP returns 200, because spikes lack safety margin.

## 31. Multiple Observation Windows: Warm-Up, Steady State, and Peak

Checking only one moment misses **load- or cycle-triggered faults**. Split windows cleanly:

1. **T0 – Pre-change baseline:** gather failure-state telemetry if safe and available.
2. **T1 – Deployment/transition:** log timestamps for route/config/CA/Pod/HA shifts and mark metrics "transition"; never use as steady-state baseline.
3. **T2 – Safety smoke:** a handful of safe synthetic checks plus TLS/mTLS/security negative tests; halt on critical faults.
4. **T3 – Warm-up:** caches, JIT, JVM pools, DNS, and TLS sessions stabilize; still log errors rather than ignoring real outages.
5. **T4 – Representative load:** confirm RPS, request mix, and connection rate sit inside the envelope while monitoring all SLIs and resources.
6. **T5 – Peak or risk trigger:** if peak does not coincide with the change window, observe passively during the next peak per runbook instead of forcing artificial load.
7. **T6 – Extended follow-up:** TLS cert rotation, BGP/SA rekeys, idle socket timeouts, GC cycles, daily crons; explicitly flag limits if uncovered.

**Never mark PASS and skip T5/T6** if the original incident occurred solely during peak hours or hourly jobs. Report `FUNCTIONAL_VALIDATION_PASS, REPRESENTATIVE_LOAD_PENDING`—far more honest than `FIXED` with missing coverage.

## 32. Synchronized Event Timelines for Reading Charts

Events that commonly distort conclusions:

- Route/BGP/BFD/SD-WAN preference flips on failover/failback.
- Firewall/NAT rule deploys and session state migrations.
- CA/truststore updates, cert rotations/rekeys, mTLS policy edits.
- Kubernetes rollouts, EndpointSlice/Service health changes, sidecar/xDS updates.
- Autoscaling, JVM GC pauses, and client pool/retry edits.
- Traffic peaks, batch jobs/crons, DB failovers.

```text
09:00:00Z  Baseline ends; 800 RPS, 1.9% failure
09:02:10Z  Change CHG-042 applied to canary gateway
09:02:50Z  Canary proxy config ACK observed
09:03:20Z  Smoke accepted, security negative test still rejects
09:05:00Z  Representative window begins at 790 RPS
09:12:00Z  Large response latency rises; backend pool pending grows
09:16:00Z  Canary HTTP 504 rate exceeds predefined guardrail
09:16:10Z  Rollout HOLD, incident owner investigates/initiates planned response
```

This is a **hypothetical timeline**, not an auto-rollback trigger. Synchronize cross-node timestamps via NTP/clock offsets; never compute one-way latency by subtracting clocks across unsynchronized hosts. Seeing "HTTP 504 rose post-change" shows temporal association, requiring request IDs, upstream reasons, queues, and routes to confirm causality.

## 33. Stop and Rollback Thresholds: Predefined, Never Post-Hoc

Every threshold specifies **subject, window, denominator, level, and authority**:

| Illustrative Guardrail | Scope | Governance Action |
|---|---|---|
| TLS/PKIX validation errors > 0 in valid canary cohort | Any critical auth flow | Immediate HOLD; owner checks trust/CA/SNI |
| Network connect timeout > 1% over 5 min with adequate `n` | Canary eligible attempts | HOLD; owner checks routing/NAT |
| Client request error > 0.5% across two 5m windows | Request contract | Evaluate/roll back per change policy |
| Successful p99 > 700ms across 2 windows with adequate samples | 600–900 RPS equivalent load | HOLD or roll back per runbook |
| Conntrack `insert_failed` rising on same flow/scope | Critical gateway path | HOLD; network owner reviews capacity |
| CPU throttling/queues steadily climbing to capacity cap | Canary tier | STOP expansion, review resources |
| Insufficient telemetry/representative traffic | Low `n` or exporter down | INCONCLUSIVE/HOLD, never PASS |

**All thresholds above are examples.** Demanding "0 TLS failures" may fail on public endpoints with stale external clients; scope it to **expected-valid canary calls**. Isolated blips can be noise; severity and stop/rollback rules scale with business risk. Change execution always stays with the change owner/on-call.

### 33.1. Three Decision States

- **PASS:** meets guardrails with sufficient coverage and confidence, zero security regressions, and critical flows intact.
- **HOLD/INCONCLUSIVE:** sparse samples, non-representative load, missing metrics, concurrent changes, or conflicting signals.
- **FAIL/ROLLBACK_REQUIRED:** pre-agreed trigger fired with evidence of serious impact or guardrail breach; owner executes rollback per procedure.

Never write `PASS` when dashboards lack data or log streams drop; `up=0` on an exporter does not equal zero failures.

## 34. Security Regressions Must Be Checked Alongside Performance

A firewall/VPN/TLS/CA edit can lower error rates simply by **widening access improperly**. Technical success requires safe "negative tests":

- Authorized source subnets/protocols still pass.
- Unauthorized sources/ports **stay denied** per policy (using logs/rule audits or labs—never scanning production without authorization).
- TLS certificate/hostname verification remains on; no `curl -k` or TrustAll.
- mTLS client certs remain required/validated; expired/untrusted certs rejected (negative tests in lab only).
- Proxies/WAF/NetworkPolicies preserve tenant/zone isolation.
- DNS does not route intended private traffic over the public Internet.
- Return paths do not bypass stateful security or introduce unintended asymmetry.

**Separate function from security:** HTTP 200 from valid clients never proves unauthorized clients stay blocked. If security testing lacks authorization, mark `SECURITY_VALIDATION_PENDING` rather than "temporarily disabling policy to test."

## 35. Stratifying Data to Avoid Simpson's Paradox

A change can improve **aggregate p95** merely because traffic shifted toward cheaper endpoints while every important backend worsened. Example:

- Before: 30% lightweight GET, 70% expensive POST.
- After: 80% GET, 20% POST.

Overall mean/p95 can drop even as **POST p95** climbs, driven purely by request mix shift. Therefore:

1. Stratify by **endpoint/method**, response size, and auth/tenant class.
2. Stratify by **source region/site, IP family, backend zone, and proxy route**.
3. Separate **new vs. pooled TCP/TLS connections**.
4. Apply consistent traffic weights when normalizing before/after totals.
5. Never select cohorts by outcome ("successful requests only") to judge overall effect.

Simpson's paradox is why **request mix** belongs inside your validation contract instead of trusting aggregate lines alone.

## 36. Confidence Intervals, `n`, and Bursty Failures

Measured error rate \(\widehat p=x/n\) carries uncertainty. For instance, 2 failures/100 requests = 2%, yet with small `n` confidence intervals are wide and cannot prove error budgets are "definitely below 0.5%." With 0 failures in 300 independent Bernoulli trials, the **rule of three** yields a ~1% one-sided 95% upper bound—still insufficient to prove a long-term 99.9% SLO.

**Independence assumptions frequently fail:** faults cluster around deploys, rekeys, GC, burst loads, and backend hotspots; samples inside the same 10 seconds are correlated. Inspect **error episodes/run lengths**, duration coverage, and cohorts rather than extrapolating 1 second of high `n` into day-long stability.

### 36.1. Do Not Keep Watching Until the Chart Looks Good

Testing repeatedly and stopping the moment you find one clean 5-minute window causes **optional stopping / cherry-picking**. Lock minimum duration, minimum sample size, max observation, guardrails, and run IDs upfront. Until `n` suffices, status stays inconclusive rather than forcing `PASS` at shift handoff.

## 37. Two-Sided Captures When Validating Ongoing Intermittent Faults

After adjusting a return route, you may need to confirm SYN/SYN-ACK traverse the right path during **remaining live occurrences**. Use read-only firewall flow logs and bounded captures at:

1. Client/source: SYN, SYN-ACK, TLS records, HTTP timings (never decrypting payloads).
2. Site A gateway: ingress, selected egress, NAT/SA counters.
3. Site B gateway: WAN ingress/ESP decrypt, post-decrypt/ACL routing.
4. Backend: request ingress, reply egress.
5. Return path: policy/state/route back to client.

```bash
# Strictly in lab or owner-approved capture windows.
sudo timeout -s INT 12s tcpdump -i eth0 -nn -s 160 -c 50 \
  'host 198.51.100.20 and tcp port 443'
```

In practice, NAT/proxies rewrite 5-tuples across boundaries; log mapped tuples and exact interfaces/hooks. Missing SYN-ACK in PCAP A **does not prove** server B didn't send it. Check capture drops, filters, offloading, timestamps, and coverage. Never run unbounded full-packet captures or log bodies/tokens.

## 38. Read-Only Routing and DNS Sanity Checks

Post route/firewall fix, verify the real application path beyond HTTP 200:

```bash
# Run on the exact authorized source namespace/host with example IPs.
getent ahosts payments.internal.example
ip -4 route get 198.51.100.20
ip -6 route get 2001:db8::20
ip -4 rule show
ip -4 route show table all
ss -s
```

`ip route get` is a local host lookup and **never proves packets traversed WAN/VRF/PBR/firewalls or returned properly**. Container Pod routing differs from node hosts; IPv4 passing never proves IPv6 routing works. Cross-check **DNS resolvers/actual peer IPs**, proxy paths, BGP/failover state, and app logs within the exact UTC window.

**If DNS changed:** verify A/AAAA answers, TTL/caches, selected peers, TLS SNI/SAN, and connection reuse. Never flush DNS caches production-wide for cleaner tests; natural cache expiry is itself part of validation.

## 39. Validating Intermittent Faults: Observe Full Cycles

If the original failure struck every 60 minutes during VPN SA rekeys, observing 15 minutes right after the change **misses the trigger**. If failures only appeared at 800–1000 RPS, validating at 200 RPS proves nothing about peak.

Match duration to root trigger:

| Old Trigger | Required Validation Condition |
|---|---|
| DNS TTL/refresh | At least one relevant refresh cycle plus real client cache behavior |
| TLS cert/CA rotation | New handshakes and rollout phases, not just pooled connections |
| VPN SA rekey | Telemetry across an observed rekey event within the same SA epoch |
| BGP failover/failback | Passive live events, or separately approved drills |
| GC/DB pool under peak | Representative RPS/concurrency windows |
| NAT port exhaustion | New connection rate, max concurrent flows, and available ports |
| Wi-Fi roaming | Real client source/AP roaming events logged within window |
| Kubernetes rolling deploy | Endpoint readiness, config propagation, and reconnect behavior |
| Long-lived gRPC | Both existing and new streams, idle timeouts/deadlines |

Never manually trigger production failovers, rekeys, gateway restarts, or repeated deploys solely to "cover cycles" without explicit change approval. Mark `PENDING_TRIGGER_OBSERVATION` and hand off follow-up monitoring cleanly.

## 40. Reporting "Fixed" Must Separate Three Evidence Tiers

**A. Configuration evidence:** rule/route/policy applied to exact target, active member state, and propagation event.

**B. Dataplane evidence:** exact source/5-tuple packets traverse forward and return paths cleanly; NAT/conntrack/SA/drop counters show zero recurrence in window.

**C. Experience evidence:** clients pass **business contracts**, latency/error/resource guardrails hold under representative load, and zero regressions appear.

With only **A**, status is `CHANGE_APPLIED, NOT_VALIDATED`. With **A+B** plus a light smoke check lacking load, status is `FUNCTIONAL_PASS, LOAD_VALIDATION_PENDING`. Only with **A+B+C** across adequate coverage and zero security regressions should you report **validation PASS within scope/time window**. Never claim "will never fail again" or "every path fixed" when measurements cover only selected cohorts.

## 41. Scenario A — GET Passes Post-Firewall-Fix, Yet Peak Still Fails

**Context:** Site B's stateful firewall was updated to pass TCP/443 replies from Payments to Checkout. At 02:00, smoke GET returns 200; operator proposes closing immediately.

**Hypothetical data:**

```text
02:00Z: 50 RPS, HTTP 200, p95_success 110ms, CT insert_failed=0
09:00Z: 850 RPS, new connections 3,200/min,
        p95_success 210ms, p99_success 1,200ms,
        1.9% TCP connect timeout, CT insert_failed increases
Control site: 830 RPS, 0.2% timeout, no CT insert_failed increase
```

**Reasoning:** The smoke check tested one low-load flow. As load and **connection creation rate** rise, firewall/conntrack shows state-capacity exhaustion, though aggregate counters must still map to exact gateway/epoch/5-tuples. Do not equate high p99 solely with firewall limits if backend queues/GC also contribute.

**Additional measurements:** source cohorts, new vs. pooled connections, NAT allocation failures, rule/session counters on that exact gateway, CPU/qdisc, two-sided SYN/SYN-ACK, return routes, and app error IDs. **Verdict:** illustrative `LOAD_VALIDATION_FAIL/HOLD` under peak load, not "fixed."

**Lesson:** always set representative load and guardrails for **CPS/conntrack**, not only RPS and HTTP status.

## 42. Scenario B — p99 Drops While Error Rate Rises Because Timeouts Dropped Out

**Context:** Lowering an app deadline from 8 seconds to 1 second drops dashboard "successful request" p99 from 1,800 ms to 450 ms.

**Data:**

| Period | p99 on Successes | Timed-Out Requests | Eligible Client Requests |
| --- | ---: | ---: | ---: |
| Before | 1,800 ms | 15 | 10,000 |
| After | 450 ms | 350 | 10,000 |

**Reasoning:** The new setting **sheds slow calls out of the success pool earlier**, flattering `p99_success` while driving timeouts from 0.15% to 3.5%. If business deadlines require valid responses, the change **worsened user experience**.

**Additional measurements:** good-within-budget ratio, total error rate, actual service processing/queues, client retries, abandoned backend work, and retry risks. **Never** report "p99 improved 75%" as an overall win when **the success sample was selection-biased**.

**Lesson:** always pair latency with failure distributions over the same denominator; never log timeouts as 0 ms or hide them out of histograms.

## 43. Scenario C — 45% Average CPU Yet One Core Saturated by TLS Handshakes

**Context:** A new network gateway handles mTLS at ~45% node-average CPU. Yet peak p99 for new connections spikes 10x while existing keep-alive sockets stay fast.

**Data:**

```text
Gateway host CPU average: 45%
One crypto/softirq core: 100% sustained
New TLS handshakes: 450/s (vs 80/s baseline)
TLS handshake p99: 700ms (vs 65ms)
Pooled HTTP requests p99: 105ms
Handshake queue length: rising
```

**Reasoning:** Host average CPU hides per-core/crypto bottlenecks. TLS termination, security policies, or broken session resumption may drive handshake CPU. Never jump to "add more CPU" before checking whether client libraries disabled pooling or NAT altered paths.

**Additional measurements:** TLS versions/resumption, new connection rate, per-core/softirq, crypto queues, cgroup throttling, client pool settings, and gateway logs. **Validation:** stratify by new vs. pooled rather than aggregate p99.

## 44. Scenario D — Post-Change Load Is Lower, Producing Fake p95 Gains

**Context:** A route change seemingly drops p95 from 300 ms to 160 ms, yet RPS shifted dramatically.

**Data:**

```text
Before: 880 RPS, 70% expensive POST, p95=300ms
After:  190 RPS, 20% expensive POST, p95=160ms
No control cohort, no matching load window
```

**Reasoning:** Insufficient proof **the change improved latency**. Both throughput and request mix dropped; p95 may snap back to 300 ms at peak. Compare latencies by method within matching load bands; absent peak data, status stays **INCONCLUSIVE/PENDING_PEAK**.

**Additional measurements:** matched pre/post RPS, endpoints, payloads, source regions, new TLS connections, simultaneous canary/control, and backend traces. Never push 880 artificial RPS into production; wait for organic peak or run approved staging load.

## 45. Scenario E — Canary HTTP 200 Yet Broken IPv6 Return Route

**Context:** Site-to-site firewall updated for `10.10.0.0/16→10.30.0.0/16`; all IPv4 smoke tests pass. Dual-stack clients at another site still intermittently time out when DNS returns AAAA.

**Data:**

```text
Canary IPv4 GET: 1,000/1,000 success
Canary IPv6 GET: 23/100 connect timeouts
Destination server IPv6 SYN received; SYN-ACK return missing at client
IPv6 route/FW policy not included in change
```

**Reasoning:** The fix works within **IPv4 scope** yet leaves IPv6 broken. Never disable IPv6 network-wide to force canary pass; check intended IPv6 support, AAAA, source policy/return FIB, ICMPv6 PTB/ACLs, and endpoint SNI. Even if IPv6 is out of design, client address-selection config needs clarifying.

**Validation:** stratify by IP family, actual peer IP, route/5-tuple, and mixed-family fallback; state exact scope rather than "all site-to-site links healthy."

## 46. Scenario F — NAT/Conntrack Exhaustion Spikes from Retry Amplification

**Context:** After fixing packet loss, HTTP client retries were raised to "be safe." User-visible 5xx drops while gateway NAT ports and backend CPU surge at peak.

**Data:**

| Metric | Before | After |
|---|---|---|
| Eligible client requests/s | 800 | 810 |
| Upstream attempts/s | 840 | 1,700 |
| New outbound connections/s | 190 | 820 |
| User-visible error rate | 0.7% | 0.3% |
| NAT port allocation failures | 0/min | 25/min |

**Reasoning:** Retry/connection amplification created **a new bottleneck** even as surface errors dipped. Never treat 1,700 upstream attempts as 1,700 user requests. Inspect retry budgets, timeouts, idempotency, backend saturation, NAT port consumption, and peer reuse.

**Decision:** per approved resource headrooms, **HOLD** expansion to prevent deeper peak regressions rather than marking "PASS because 0.3% < 0.7%."

## 47. Scenario G — LB Canary Receives Easier Request Mix Than Control

**Context:** Gateway canary gets 5% of traffic, mostly `GET /health`/cache hits, while control carries heavy `POST /authorize` DB traffic.

**Data:**

```text
Canary: 90% GET, 10% POST, 400 RPS, p99 90ms
Control:  30% GET, 70% POST, 790 RPS, p99 500ms
```

**Reasoning:** Lower canary p99 **does not prove** the gateway fix succeeded; mix and RPS differ. Compare identical cohorts like `POST /authorize` from the same source/zone/payload, or use mix-weighted comparisons with adequate `n`.

**Lesson:** canaries are not randomized controlled trials if LB routing or tenant stickiness skews traffic. Never bump a canary to 100% just to "clean up numbers."

## 48. Scenario H — Flat Dashboard Because Exporter Died, Not Because Errors Vanished

**Context:** A proxy config edit breaks Prometheus scraping of the metrics exporter. The HTTP 5xx chart flattens to 0%, and the operator thinks the fix worked.

**Data:**

```text
09:04Z: exporter scrape failed (up=0)
09:04Z-09:12Z: no request-duration/error samples
09:07Z: application logs report 503 from some requests
09:13Z: exporter restored; metrics appear again
```

**Reasoning:** Missing metrics when an exporter is down **are not zero errors**. Empty PromQL vectors or UI zero-fallbacks never prove health.

**Additional measurements:** target `up`, scrape durations/gaps, missing-telemetry fraction, client/app access logs, and tracing. **Verdict:** `INCONCLUSIVE/HOLD` over the blind window; never treat missing data as zero errors in denominators.

## 49. Scenario I — Pooled TLS Returns 200, New Handshakes Hit PKIX Errors

**Context:** Gateway serves a new cert post-change. Pre-rollout keep-alive probes keep returning 200, while Java services opening new sockets throw `SSLHandshakeException: PKIX path building failed` intermittently.

**Hypothetical data:**

```text
Existing TLS sessions: 500 HTTP requests, 500 success
New TLS sessions to ingress A: 80/80 success
New TLS sessions to ingress B: 25/100 PKIX failures
Ingress B: served chain missing new intermediate
Client Java runtime: approved root trusted; SNI correct
```

**Reasoning:** Smoke tests riding reused sessions skip fresh certificate chain validation. Inspect **server-sent chains per replica**, Java TrustManager/truststores, and SNI—never importing leaf certs blindly or disabling hostname verification.

**Validation:** same client JDK/SSLContext across new and pooled cohorts, exact Host/SNI, TLS error rates/handshake p99, all active LB backends, trust anchors, and negative mTLS tests. Mark `PASS` only once all intended paths pass.

## 50. Scenario J — Small GETs Healthy While Large Files Fail on Backup VPN PMTU

**Context:** Traffic shifted from a private circuit onto an IPsec backup; health GET returns 200. Customers report 2 MiB report exports hang occasionally and download p99 climbs.

**Data:**

```text
GET /health 512B response: 600/600 success, p99 130ms
GET /report 2MiB response: 28/50 success, 22 timeouts
IPsec route selected for affected site
TCP data retransmissions spike after initial TLS success
ICMPv4 fragmentation-needed blocked on return policy (hypothesis)
```

**Reasoning:** **Size/path-dependent** failures fit PMTU/MSS/ICMP blackholes, yet could also reflect backend streaming, gateway buffers, or policing. Never conclude the entire path is healthy from a smoke GET. **Never** run repeated large downloads in production to reproduce; use passive size cohorts and bounded lab transfers.

**Validation:** check SYN MSS, effective MTU, DF/PTB evidence, server send/ACKs, qdisc drops, response-size latencies, and IPv4/IPv6 policies. Only adjust MSS clamping, ICMP, or firewalls under change approval.

## 51. Scenario K — Counters "Drop Sharply" Because Active HA Node Switched

**Context:** Post-change, active gateway fails over A1→A2. Dashboard "total retransmits/drops" falls from 2,000,000 to 250, and an operator celebrates a 99.99% drop.

**Data:**

```text
Before: device=A1, uptime=35d, counter_epoch=A1-boot
After:  device=A2, uptime=3d,  counter_epoch=A2-boot
App error rate: still 1.2% for one tenant
Route/SA members: changed
```

**Reasoning:** Those are **two unrelated counter sources** and cannot be subtracted directly. Across HA events, TCP/conntrack/SA counters reset or move. The 99.99% improvement claim is false.

**Proper approach:** match device/member/SA SPI/epoch, compute windowed rates, and cross-check client errors at matching traffic. Verify state sync and post-HA return paths; never clear stats just to get "clean starting numbers."

## 52. Scenario L — Gateway 504 Caused by Backend DB Queue, Not the Fixed Network Path

**Context:** Post-NAT fix, TCP connects and TLS pass, yet peak client p99 stays 9 seconds with rising gateway HTTP 504s. The network team prepares another route edit.

**Data:**

```text
DNS p95 2ms; TCP connect p95 14ms; TLS p95 27ms
Gateway upstream connect: fast
Backend request processing p99: >8s at 900 RPS
DB connection pool pending: 1,500
Gateway HTTP 504 deadline: 8s
```

**Reasoning:** DNS/TCP/TLS to the gateway look healthy in the sample; backend pools/DB are the primary suspect. Inspect gateway upstream response codes and backend traces rather than blaming every HTTP 504 on WAN loss.

**Validation:** separate **network remediation validation** from **end-to-end service validation**. Route fixes may have solved TCP drops while user SLOs keep failing on another dependency; report both facts honestly instead of guessing route tweaks.

## 53. Scenario M — "Improvement" Achieved by Disabling Certificate Verification

**Context:** Clients hit PKIX failures after a CA update. An engineer switches a canary's HTTP client to an all-trusting `TrustManager`; TLS errors drop to 0 and p99 recovers.

**Reasoning:** This is a **severe security regression**: clients skip PKI identity/chain validation and become vulnerable to MITM. Never mark it successful despite clean p99/5xx charts.

**Conclusion:** `SECURITY_VALIDATION_FAIL` per guardrails; restore verification per change policy and fix the true cause—missing intermediates, wrong truststores, SAN/SNI, expired certs, or mTLS. Never use `curl -k`, `verify=false`, or disabled authz as a production patch.

**Proper validation:** TLS chain, approved truststore/SSLContext, SAN, hostname verification, client cert checks, lab negative tests, and zero out-of-scope policy widening.

## 54. Scenario N — Failback One Hour Later Fails Despite Passing 30-Minute Window

**Context:** A route fix passes 30 minutes right after failing over from private circuit to VPN. An hour later, the private circuit recovers and traffic fails back—immediately breaking long-lived TCP/gRPC sessions.

**Data:**

```text
09:00-09:30Z: VPN active, p99_success=280ms, errors=0.1%
10:00Z: BGP preferred route moves back to private at A
10:00:08Z: B return FIB still VPN; stateful firewall drops replies
10:00-10:01Z: gRPC stream resets and connect timeouts
```

**Reasoning:** Initial validation **held while VPN was active**, yet failed to cover **failback transitions and live sessions**. Do not treat the early check as invalid; document its scope/time limits and add failback coverage.

**Proper approach:** inspect forward/return policies on both sites, BGP/BFD timelines, firewall/NAT/conntrack states, old/new connection cohorts, and gRPC deadlines. Never force production failbacks without authorization; rely on passive event data or approved drills.

## 55. Scenario O — Saturated Load Generator Wrongly Blamed on Backend

**Context:** In staging, a load tool targets 1,000 RPS. It only reaches 650 RPS while p99 spikes and connect timeouts appear. Backend CPU sits at 30% with normal gateway queues.

**Data:**

```text
Generator CPU single core: 100%
Generator open file handles: near limit
Actual dispatched RPS: 650 (target: 1,000)
Generator local ephemeral ports: high TIME_WAIT
Backend ingress: 640 RPS, low error rate
```

**Reasoning:** The bottleneck **sits inside the client load generator**, providing zero evidence the backend fails at 1,000 RPS. "Target RPS" does not guarantee actual arrival rates, and client timers include local scheduler waits. Check generator CPU, FDs, socket availability, queues, dropped scheduled arrivals, and the path to target.

**Validation:** state whether the traffic envelope was actually achieved. If tools fail to drive 1,000 RPS, report `INCONCLUSIVE – LOAD_NOT_ACHIEVED`—neither failing the backend nor certifying capacity. Scaling generators also respects staging approvals and budgets.

## 56. Scenario P — Connection State Leak Appears Only After Soak

**Context:** After raising client read timeouts, HTTP errors and latency look fine for 10 minutes. Two hours later, gateway idle sockets and memory climb, triggering p99 spikes and 503s.

**Hypothetical data:**

```text
00:10 after change: p99 240ms, errors 0.2%, RSS 2.2GiB
01:00 after change: p99 270ms, errors 0.3%, RSS 3.0GiB
02:00 after change: p99 1.6s, errors 2.4%, RSS 5.8GiB
Open sockets: 8k -> 19k -> 42k under similar RPS
Connection pool idle eviction failures observed
```

**Reasoning:** The first 10 minutes miss **long-lived resource accumulation**; suspect connection leaks, idle-timeout mismatches, buffer retention, pool bugs, or cleanup failures, while checking caches/GC/autoscaling before confirming a leak.

**Proper approach:** separate used/committed heap from native memory, track per-connection lifetimes, idle vs. active sockets, GC/FD quotas, process uptime/restarts, request mix, and sustained RPS. Never raise memory caps or tune kernel keepalives blindly to mask leaks. Run controlled soak tests or guardrail-protected passive production monitoring.

### 56.1. Summary of the 16 Scenarios (A–P)

| Case | Validation Failure Pattern | Signal You Must Not Miss |
|---|---|---|
| A | Smoke 200 yet peak CT fails | Connect timeouts, new CPS, CT errors |
| B | Short deadline flatters p99 | Rising timeout rate |
| C | Low avg CPU, full crypto core | Per-core / handshake queue |
| D | Lower RPS flatters p95 | Matched load / request mix |
| E | IPv4 PASS, IPv6 fails | Family-specific route / ACL |
| F | Retries hide errors while NAT exhausts | Client vs. upstream attempts |
| G | Canary gets easier traffic | Stratified comparison |
| H | Metrics 0 because exporter died | Scrape coverage and logs |
| I | Pooled TLS works, fresh handshake PKIX fails | Per-replica cert chains |
| J | Small GET works, large payload fails | PMTU/MSS/packet traces |
| K | Drop counters "fall" post-HA | Node / counter epoch |
| L | Network fix holds, DB queues 504 | Per-hop latency / provenance |
| M | TLS passes via TrustAll | Security regression |
| N | Delayed failback breaks | Long-lived sessions / return path |
| O | Generator misses target RPS | Actual dispatched rate / tool bottleneck |
| P | Resource leak hours later | Sockets/RSS vs. duration |

## 57. Comprehensive Lab: Validating a Return-Route/Firewall Fix Under Representative Load

### 57.1. Environment, Objectives, and Boundaries

**This lab uses simulated data; no production load testing is needed.**

Assume a topology:

- **Client:** `checkout` in site A calls `https://payments.internal.example/authorize` via TLS/mTLS and gateway.
- **Transit:** private site-to-site WAN primary, IPsec VPN backup, stateful firewalls/NAT at both sites.
- **Backend:** `payments-api` in site B; proxy terminates TLS, handler calls DB.
- **Original fault:** at peak, after a route flip, some TCP SYN-ACKs returned via the wrong interface and dropped.
- **Change:** network owner updates return-route tracking and stateful firewall policy under an approved change ID.
- **Goal:** lower connect timeouts and end-to-end tail latency **without widening security boundaries**, under traffic and resource envelopes matching baseline.

To run anything in a dedicated practice environment, secure service-owner-approved read-only/synthetic endpoints, test identities, RPS/concurrency/duration caps, and owner oversight. **Never send real payment authorizations** in load scripts, and never force production VPN failovers.

### 57.2. Illustrative Acceptance Criteria

```text
RUN_ID=RV-LAB-20261208
Change ID=CHG-EXAMPLE-042
Source=checkout site A, same version/source VLAN/VRF/tenant
Target=payments.internal.example:443, same SNI, TLS verification ON
Traffic envelope: 750-850 client requests/s, mix 60% GET, 30% POST, 10% gRPC
Window: 30min at representative steady state after transition
Success contract: business response OK; TLS/mTLS and authz valid
Guardrails (illustrative only):
  client failure ratio <=0.5% with adequate denominator/coverage
  successful request p95 <=250ms, p99 <=700ms
  no sustained CT insert_failed/NAT port allocation errors
  no significant NIC/qdisc loss/retrans spike vs matched baseline
  CPU/GC/socket/FD/DB queue retain pre-agreed headroom
  unauthorized flows remain denied; TLS verification not bypassed
Rollback/HOLD owner: network SRE and application on-call
```

These numbers belong solely to the exercise, not company SLOs. In the lab, `POST` and gRPC metrics come from **provided passive traffic data**, not learner-generated transactions.

### 57.3. Measurement Flow Diagram

```mermaid
flowchart LR
    A["Checkout A<br/>client SLI"] --> G1["Firewall/NAT A<br/>FIB, conntrack"]
    G1 --> W["Private or VPN WAN<br/>loss/RTT/MTU"]
    W --> G2["Firewall/NAT B<br/>reply state"]
    G2 --> P["Payments ingress<br/>TLS/503/504"]
    P --> B["Payment app<br/>CPU/GC/pools"]
    B --> D["DB dependency"]
    A -. "request ID/timings" .-> O["Observability"]
    G1 -. "state/drop counters" .-> O
    G2 -. "reply path/SA counters" .-> O
    P -. "upstream latency/status" .-> O
    B -. "queue and business outcome" .-> O
```

The primary source of truth for client-visible failures is the **client/proxy downstream SLI**, not `HTTP requests completed at backend`, since calls failing prior to the backend generate no backend metrics. Gateway counters may aggregate across apps; never attribute all drops exclusively to `checkout`.

### 57.4. Dataset A — Before/After at Matching Load

| Metric | Before 08:00–08:30 UTC | After 09:00–09:30 UTC |
| --- | ---: | ---: |
| Client eligible requests | 1,440,000 | 1,440,000 |
| Average RPS | 800 | 800 |
| Request mix | 60/30/10 | 60/30/10 |
| Client failures | 25,920 | 4,320 |
| Client error rate | 1.8% | 0.3% |
| p95 successful end-to-end | 310 ms | 190 ms |
| p99 successful end-to-end | 880 ms | 420 ms |
| Client connect timeouts | 18,000 | 800 |
| Gateway CT `insert_failed` delta | 420 | 0 |
| NAT allocation failure delta | 110 | 0 |
| Gateway CPU p95 | 66% | 65% |
| TCP retransmit rate | 2.4% | 0.8% |
| Security negative controls | PASS | PASS |

**Answer Q1 — Observed improvement:** failures fell from 1.8% to 0.3%, a **1.5 percentage point** drop (~**83.3% relative**). `p95_success` dropped 120 ms and `p99_success` dropped 460 ms. Still, this is an **observational comparison**, not proof routing was the sole cause: verify control cohorts, concurrent config changes, and dataplane evidence.

**Answer Q2 — Denominator:** 4,320 / 1,440,000 = 0.3% over contracted eligible client calls, excluding upstream HTTP retries from client attempts. `1,440,000 / 1,800s = 800 RPS`, matching average RPS.

**Answer Q3 — Resources:** CT insertion and NAT allocation errors stayed flat across the matched epoch; p95 CPU stayed steady. This supports stability, yet still verify peak transients, queues/concurrency, and exact nodes/epochs. Never say "zero network loss" from low interface drops while TCP retransmits sit at 0.8%.

**Answer Q4 — Decision:** if canaries/controls, sample coverage, and negative security tests are complete, SLIs meet illustrative thresholds, giving **PASS within this cohort, load, and window**. Lacking path/return verification or with unexplained concurrent edits, report **FUNCTIONAL_PASS, CAUSAL_ATTRIBUTION_LIMITED** instead of certain root fix.

### 57.5. Dataset B — Skewed Post-Route Mix Prevents Comparison

```text
Before:
  800 RPS, 70% POST /authorize, 30% GET /lookup
  p95_success=300ms, p99_success=880ms, errors=1.1%

After:
  190 RPS, 15% POST /authorize, 85% GET /lookup
  p95_success=170ms, p99_success=330ms, errors=0.1%
No matched control cohort; no peak observation
```

**Solution:** post-change numbers look better yet run at much lower load and lighter request mix. Improvements cannot be attributed to the change. **HOLD/INCONCLUSIVE for representative-load validation**, even if functional smoke/security tests pass. Wait for passive peak traffic or stratify by endpoint load buckets; never pump 800 artificial RPS into production just to fill gaps.

### 57.6. Dataset C — Aggressive Timeouts Flatter `p99_success` While Hurting Users

```text
Before: 20,000 eligible requests
        30 timeouts, p99_success=1,400ms, timeout budget=8s
After:  20,000 eligible requests
        500 timeouts, p99_success=350ms, timeout budget=1s
Backend queue work continues despite client timeout
```

**Solution:** pre-change timeout ratio = 0.15%; post-change = 2.5%. Error rate jumped 2.35 percentage points while `p99_success` fell 1,050 ms simply by **dropping slow calls earlier**, not making the service faster. Against a ≤ 0.5% failure acceptance gate, **FAIL**. Inspect deadlines, retries, backend queues, and wasted work—not latency histograms alone.

### 57.7. Dataset D — Good Canary Missing Metrics Mid-Peak

```text
09:00-09:10Z: 800 RPS, errors=0.2%, p99_success=440ms
09:10-09:20Z: exporter up=0, request metric missing
09:13-09:18Z: app logs mention TLS timeout and 503 bursts
09:20-09:30Z: 820 RPS, errors=0.3%, p99_success=420ms
```

**Solution:** two clean 10-minute slices do not make "30 error-free minutes." The middle window is **UNKNOWN** and app logs show TLS/503 bursts. Verdict: **HOLD/INCONCLUSIVE**; restore telemetry, correlate logs, and confirm workload coverage. Never count missing metrics as zero errors.

### 57.8. Dataset E — Resource Saturation Right as Canary Expands

| Metric | Canary 5% | Canary 25% |
| --- | ---: | ---: |
| Effective RPS to canary | 40 | 200 |
| Successful p99 | 210 ms | 620 ms |
| Client error ratio | 0.1% | 0.4% |
| CPU average | 35% | 57% |
| Crypto-core busy | 48% | 98% |
| TLS handshake queue depth | 4 | 280 |
| Connection pool pending | 0 | 75 |
| Conntrack `insert_failed` delta | 0 | 0 |

**Solution:** error ratio and p99 **haven't breached illustrative thresholds yet** (p99 620 < 700, errors 0.4% < 0.5%), yet the crypto core sits near 100% with queues climbing; **headroom is insufficient** to expand safely to 100%. Action: **HOLD expansion** per resource guardrails and owner capacity review. If no pre-agreed rule existed, do not invent a post-hoc "98% CPU ⇒ immediate rollback" rule on the spot; document the risk assessment and get the owner's decision.

### 57.9. Practice Decision Summary

| Run | Functionality | Representative Load | Error / Latency | Resources | Coverage | Verdict |
|---|---|---|---|---|---|---|
| Dataset A | PASS | PASS | PASS | PASS | Assumed complete | Scoped PASS |
| Dataset B | PASS | **No** | Incomparable | Insufficient | Missing peak | HOLD/INCONCLUSIVE |
| Dataset C | Partial | PASS | **FAIL** | Queue risk | Complete | FAIL / owner rollback review |
| Dataset D | Uncertain | Partial PASS | Missing middle window | Missing | **FAIL coverage** | HOLD |
| Dataset E | PASS | Canary 25% | Within limits | **Low headroom** | Needs more | HOLD expansion |

This is a **decision exercise based on a hypothetical runbook**, not an automated production policy.

### 57.10. Lab Handoff Worksheet

```text
RUN_ID / CHANGE_ID / approved scope / owner:
Before baseline period and source cohorts:
After validation window, warm-up and peak coverage:
Actual RPS / concurrency / new connections / protocol mix:
Eligible request denominator, retries and upstream attempts:
Client success/error/timeout counts by source/backend/family:
p50/p95/p99_success and completion-budget SLI:
Request duration histogram instrumentation and bucket layout:
DNS/TCP/TLS/TTFB/stage measurements and limitations:
CPU per-core/quota throttling, memory/GC, FDs/pools:
NAT/conntrack and firewall counters with device/epoch:
NIC/qdisc/TCP retrans/MTU, gateway/VPN route changes:
Control cohort and simultaneous confounders:
Clock sync/UTC events and scrape gaps:
Security negative controls and authz/mTLS integrity:
Which guardrail passed/failed/not measurable:
Observed cause boundary, counterexamples and unknowns:
Decision PASS / HOLD / FAIL within scope; who approved:
Rollback or follow-up observations; retention and cleanup:
```

**Lab passing criteria:** never claim PASS across mismatched loads, never sum per-hop p99s, never set timeouts to 0 ms latency, never treat missing telemetry as zero, never use all-trusting TLS managers, and enforce pre-agreed thresholds/actions. Learners must explain **why the numbers support or fail to support each verdict**.

## 58. Self-Check Exercises with Answers

### Exercise 1 — Does One HTTP 200 Prove the Fix?

**Answer:** No. It proves one client call succeeded at one moment and path. Validation needs representative load, error rates, latency, resource headroom, affected sources/targets, and security regression checks.

### Exercise 2 — How Does "Change Applied" Differ from "Validated"?

**Answer:** Applied means config exists; validated requires dataplane proof for the flow and user-visible SLIs under defined conditions. Config diffs never guarantee routing or firewalls behave properly.

### Exercise 3 — Peak-Only Fault Checked at 03:00 AM?

**Answer:** Valid as an initial smoke check, yet insufficient for representative load. Wait for passive peak windows or run approved staging load; mark `LOAD_VALIDATION_PENDING`.

### Exercise 4 — Before 800 RPS p95=320ms, After 100 RPS p95=150ms

**Answer:** Do not attribute the 170ms drop causally to the change because RPS/mix changed. Compare matching-load cohorts/controls or mark inconclusive.

### Exercise 5 — Does Representative Load Only Mean Matching RPS?

**Answer:** No. Account for concurrency, new-connection/TLS handshake rates, request mix, payload sizes, cache ratios, IP families, regions, and retries.

### Exercise 6 — Goodput vs. Throughput?

**Answer:** Throughput counts all work/bytes/attempts; goodput counts **contract-compliant successful work**. Retries raise upstream throughput without boosting user goodput.

### Exercise 7 — Counting One Client Request Retried 3 Times by Proxy

**Answer:** Client denominator remains 1 eligible request; upstream attempts equal 3, logging retries, added latency, and resource cost separately.

### Exercise 8 — Summing Per-Hop p99s for End-to-End p99?

**Answer:** No. The quantile of a sum does not equal the sum of quantiles because tail delays hit different requests at each hop. Measure end-to-end distributions and per-request traces.

### Exercise 9 — Recording HTTP Timeouts as 0ms in Histograms?

**Answer:** No. Timeouts didn't complete, so durations are censored; track error/timeout ratios and deadline budgets separately rather than artificially deflating p99.

### Exercise 10 — Why `p99_success` Falls After Tightening Deadlines

**Answer:** Slow calls time out earlier and drop out of the successful set. If timeout rates rise, user experience likely worsened.

### Exercise 11 — Averaging p99 Across Two Backends?

**Answer:** No. Aggregate histograms or weighted raw samples properly; the mean of percentiles is not the mixture's percentile.

### Exercise 12 — Which Label Must Classic Prometheus Histograms Keep?

**Answer:** Preserve `le` inside `sum by (le,...)` when calling `histogram_quantile`, ensuring compatible bucket layouts and sample coverage.

### Exercise 13 — Prometheus Returns Empty While Exporter Is Down

**Answer:** Empty does not equal zero errors. Check `up`, scrape gaps, app logs, and minimum eligible sample sizes; status is usually HOLD/INCONCLUSIVE.

### Exercise 14 — Does HTTP 200 Always Mean gRPC OK?

**Answer:** No. HTTP/2 can return 200 with a non-zero `grpc-status` trailer. Track service-level RPC outcomes.

### Exercise 15 — Measure Average CPU or Per-Core CPU?

**Answer:** Both depending on bottlenecks. Single hot cores, crypto/softirq, and cgroup throttling saturate well before node average CPU peaks.

### Exercise 16 — Container CPU at 50% While p99 Spikes

**Answer:** Check quota throttling, event-loop queues, GC pauses, TLS crypto cores, DB queues, and networking; 50% host average never rules out saturation.

### Exercise 17 — Rising Committed Heap Always Means a Leak?

**Answer:** No. Warmed JVM/caches keep committed memory high. Track live heap post-GC, native RSS, socket lifetimes, and steady-load trends over sufficient time.

### Exercise 18 — Rising `TIME-WAIT` Always Means Ephemeral Port Exhaustion?

**Answer:** No. Check local source port ranges, 5-tuples, reuse rules, actual allocation failures, connection churn, and NAT translation capacity.

### Exercise 19 — Conntrack `count/max` Looks Low Post-Incident

**Answer:** Snapshot gauges miss peaks. Check time-series counts, `insert_failed`/drop counters within the exact node/epoch, and new-flow outcomes.

### Exercise 20 — Drop Counters Fall After HA Failover

**Answer:** Likely switched to another node/counter epoch; never subtract across HA members. Track device/member/SPI/boot/rekey epochs and normalized rates.

### Exercise 21 — Is `tcpdump dropped by kernel` Equal to WAN Loss?

**Answer:** Usually that reflects capture-path packet drops, not WAN loss. Check capture buffers, filters, CPU, and two-point network evidence.

### Exercise 22 — Zero NIC Errors Proves the Network Is Faultless?

**Answer:** No. Faults happen at upstream ISPs, firewall policies, NAT, tunnels, TCP, TLS, or backends. Measure at the exact failing boundary and flow.

### Exercise 23 — Small GET Healthy, Large Response Fails

**Answer:** Suspect PMTU/MSS/ICMP PTB, queues/streaming, and size-specific loads. Measure packet sizes/ACKs/retransmits/tunnel MTUs rather than altering MTU blindly.

### Exercise 24 — Why Separate IPv4 and IPv6?

**Answer:** DNS A/AAAA, routes, ACLs, and PMTU differ. Validating IPv4 alone leaves dual-stack traffic unverified.

### Exercise 25 — New TLS Sessions Fail While Pooled Ones Keep Returning 200

**Answer:** Suspect cert chains/CAs/SNI/rotation/TLS handshakes or new-connection resource limits; stratify cohorts, keep verification active, and inspect JSSE/ingress logs.

### Exercise 26 — Use `curl -k` to Get a Green Smoke Test?

**Answer:** No. Bypassing cert/hostname validation violates the security contract; passing is not validation PASS. Fix chains/trust/SAN with the owner.

### Exercise 27 — Why Include Negative Security Controls?

**Answer:** To prove firewall/PKI edits didn't unintentionally permit forbidden sources/protocols or weaken mTLS/authz. If lacking test permissions, mark pending rather than scanning production.

### Exercise 28 — 5% Canary Has Fewer Requests Than Control

**Answer:** Ensure adequate sample size/duration and match request mixes, load, and regions. Never compare raw p99 across mismatched workloads to claim success.

### Exercise 29 — Simpson's Paradox in Performance?

**Answer:** Overall p95 can drop when light requests surge, even while heavy POST p95 degrades. Stratify by endpoint/method and normalize mixes.

### Exercise 30 — Delete Warm-Up Errors from Logs?

**Answer:** No. You can exclude warm-up from steady-state metrics per pre-defined plan while still reporting error impacts—never hide real outages inside warm-up.

### Exercise 31 — When Should Rollouts HOLD?

**Answer:** Missing telemetry, unrepresentative load, tiny samples, pending security checks, or tight resource headroom even when latency still passes. Lock thresholds and owners upfront.

### Exercise 32 — Proxy 503 vs. Backend 503?

**Answer:** Both appear as client-visible HTTP 503 yet originate at different layers. Check response flags, upstream hosts/retries, and backend logs/request IDs to separate them.

### Exercise 33 — Must Validation Wait for BGP Failback?

**Answer:** If the original fault occurred on failback, cover it via passive monitoring or approved drills; until observed, mark `PENDING_TRIGGER_OBSERVATION`.

### Exercise 34 — Exporter Down Mid-Peak: Treat Window as 0% Errors?

**Answer:** No. That is missing data—app logs may hold errors. Log coverage gaps and mark status inconclusive.

### Exercise 35 — Risk of Open-Loop Generators?

**Answer:** When targets slow, arrivals keep coming, spiraling queues and concurrency; enforce hard caps, timeouts, and stop triggers. Never blast production to bypass coordinated omission.

### Exercise 36 — Do Closed-Loop Generators Always Cover Peak Capacity?

**Answer:** No. As latency climbs, generator arrival rate drops (coordinated omission), masking bottlenecks. Measure achieved vs. target RPS and dispatched/late/skipped iterations.

### Exercise 37 — Do 0 Failures in 300 Requests Prove Error Rate < 0.1%?

**Answer:** No. Under independent Bernoulli trials, the one-sided 95% upper bound is ~3/300 = 1%—and bursty failures break independence anyway.

### Exercise 38 — Good Post-Change p99 Achieved with TLS Verification Off

**Answer:** Security regression **FAIL**; never declare PASS. Restore cert/hostname checks per approved PKI policy and re-validate.

### Exercise 39 — Gateway CT `insert_failed` Rises While Errors Stay Flat

**Answer:** Early capacity warning worth investigating; may involve background flows or counter epochs. Check that exact gateway, traffic groups, drop semantics, and headroom; HOLD if guardrails breach.

### Exercise 40 — How to Write Conclusions Before Peak Load Arrives

**Answer:** "Config applied, functional smoke and security controls PASS under low load; representative-load validation remains incomplete until peak occurs. Latency/errors/resources at peak are unverified; passive monitoring continues per runbook, owner, and stop criteria." Never write "completely resolved."

## 59. Operational Q&A While Monitoring Post-Change

### 59.1. If One HTTP GET Returns 200, Why Keep Measuring?

One GET 200 proves one call along the current path. Many faults emerge only under peak CPS/RPS, fresh TLS handshakes, IPv6, large payloads, conntrack/port pressure, or rekeys/failbacks. Validation must cover **the original incident scope** and regression risks, not just a health endpoint.

### 59.2. Where Do p95/p99 Thresholds Come From?

Draw from **SLOs/service contracts, matched historical baselines, capacity models, and change risk acceptance** agreed upfront by owners. Never set thresholds slightly above measured numbers just to force PASS.

### 59.3. Should We Track Averages or Percentiles?

Both help, yet tail bugs demand p95/p99 paired with **error/timeout rates and sample sizes**. Low `p99_success` while 5% of requests time out does not mean fast service.

### 59.4. Is a p99 from 30 Samples Reliable?

Extremely weak for inference. A single outlier dictates the tail; ensure adequate `n`, bucket resolution, data completeness, cohort alignment, and observation duration. Never claim long-term p99 SLO from 30 health probes.

### 59.5. Should We Stress-Test Production to "Be Certain"?

Never as a standard step. Stress tests can overload services, DBs, or NAT and trigger new outages. In production, rely on **passive live traffic/canaries**; active load tests belong in approved environments with strict caps and stop rules.

### 59.6. Does 5 Error-Free Minutes Prove a 99.99% SLO?

No. Check measurement duration, eligible request counts, sample independence/selection, and long-term trigger coverage. Zero errors in small samples still permits upper bounds exceeding the SLO.

### 59.7. How Do We Compare Latency When Request Mix Shifts?

Stratify by endpoint/method/payload/region/backend/connection reuse inside matching load bins, or document normalized weighting. Never attribute raw aggregate p95 drops to a change when cohorts shifted.

### 59.8. If 504s Appear, Did the Network Fix Fail?

Not automatically. Gateway upstreams or backend DBs may be slow despite healthy TCP/TLS. Still, **end-to-end acceptance** can fail if 504s breach limits. Report **network remediation validated** separately from **application SLA failing**, handing off to the right owner.

### 59.9. Why Measure Resources Post-Change When Error Rates Are Low?

Resource headroom flags approaching saturation under higher or sustained load: crypto CPU, CT/NAT ports, FDs/pools, memory leaks, and queue backlogs. Low errors for 10 minutes do not guarantee 2-hour stability.

### 59.10. How Long Must We Measure Periodic Faults?

Depends on the trigger: DNS TTL, VPN rekey, BGP failback, cron, GC, or autoscaling. If the window hasn't spanned a key trigger, report **pending observation** rather than assuming cycles are healthy.

### 59.11. Why Do Gateway HTTP Statuses Differ from Client Statuses?

Gateways retry, reply locally, time out, or transform responses. One client request can trigger multiple upstream attempts; track client-visible outcomes separately from origin details.

### 59.12. How Can TLS Latency Spike at Low Total CPU?

Hot single cores, CPU throttling, crypto queues, high handshakes/s, or client connection churn saturate before host-average CPU looks high. Stratify new vs. pooled sockets and check per-core resources.

### 59.13. Does Lower `conntrack_count` Post-Restart Mean the Bug Is Fixed?

No. It is a gauge and restarts/HA drop state and cut sessions. Check exact nodes/epochs, `insert_failed`/drop trends, app outcomes, and representative load.

### 59.14. Must Firewall Validation Test Blocked Flows Too?

Yes, within **security-approved** scopes/methods. Confirm policies didn't widen unexpectedly via config/rule audits, logs, or approved negative lab tests. Never disable firewalls as a "control."

### 59.15. What If No Pre-Change Baseline Exists?

Never invent before–after gains. Evaluate against approved SLOs/thresholds, comparable historical data if valid, and canary/control cohorts, marking `NO_COMPARABLE_BASELINE`. Limit conclusions to current acceptance rather than causal percentage improvements.

### 59.16. When Can Validation Be Declared Complete?

When configs match, dataplanes verify, user contracts pass under representative load/windows, resources hold guardrails, security stays intact, and telemetry coverage suffices. If peak/rekey/failback remains pending, report partial pass/pending per runbook; "finishing paperwork" differs from "production validated."

## 60. Post-Change Validation and Handoff Report Template

Reports must show reviewers **pre-change state, post-change measurements, load equivalence, clear PASS/HOLD/FAIL evidence, and who owns action if metrics degrade**.

```text
INCIDENT_ID / CHANGE_ID / RUN_ID:
SERVICE_NAME=NETWORK_TROUBLESHOOTING
Business symptom and affected cohorts:
Change objective, exact scope and approved owner:
UTC before baseline and after windows; clock uncertainty:
Change activation and route/config propagation timestamps:
Rollback plan and authorized decision-maker:
Source site/node/Pod/VRF, expected and observed route:
Destination DNS A/AAAA/peer, service port/protocol, TLS SNI:
Proxy/mesh/gateway route and backend selection:
Security contract: TLS verification/mTLS/ACL negative controls:
Traffic envelope: eligible client RPS / peak / concurrency:
New TCP/TLS handshakes, pooled sessions, retry/hedge behavior:
Method/endpoint/payload/family/source/tenant request mix:
Controls: canary vs unchanged cohort; confounders:
Warm-up/measurement/peak/follow-up/periodic trigger coverage:
SLI definitions, eligible request denominator and sample n:
Before vs after: goodput, HTTP/gRPC errors, timeouts, TLS failures:
Before vs after: p50/p95/p99 successful end-to-end latency:
Timeout/censored latency treatment, histogram/source details:
Client DNS/TCP/TLS/TTFB and gateway/backend durations:
Resources: per-core CPU/quota, GC, RSS, FDs, pools/queues:
NAT/conntrack/ephemeral ports and insertion/allocation failures:
NIC/qdisc/TCP retransmissions/MTU/WAN/SA counters:
Metric source/labels/epoch/member and scrape coverage:
Request IDs/proxy response details/packet points/clock sync:
What changed vs what remained constant:
Guardrail threshold, measured value, pass/fail/missing:
Missing evidence/unsupported paths/uncertainty:
Security regression assessment/PKI-owner confirmation:
Decision: PASS / HOLD / FAIL / PENDING_TRIGGER_OBSERVATION:
Owner signature/change ticket and next scheduled checkpoint:
Rollback triggers, follow-up monitoring and data retention:
```

### 60.1. Example Evidence-Backed Scoped Conclusion

> "Following `CHG-EXAMPLE-042` updating return routing/firewalls, two 30-minute windows were compared at **800 eligible client requests/s** across the exact source site/VRF and 60/30/10 mix. Client failures dropped **1.8%→0.3%**, `p99_success` dropped **880→420 ms**, TCP connect timeouts fell, CT `insert_failed` stayed flat within the same gateway/counter epoch, and approved TLS/mTLS/ACL checks showed zero regressions. Gateway A/B flow logs and packet captures confirmed SYN/SYN-ACK traversed expected paths. **Validation PASSES within the tested cohort, load, and 30-minute window**; failback and loads above 850 RPS remain unverified. Network owner continues monitoring for failback events and executes rollback if agreed guardrails breach."

This conclusion states **improvement magnitude, sample scopes, dataplane sources, and explicit limits**—never claiming "permanently fixed" or "all users tested" from 30 minutes.

### 60.2. Unacceptable Report Example

> "Updated firewall, curl `/health` 200. Dashboard p99 is 100 ms, so done. If anyone hits errors, restart all gateways."

Lacks baselines, representative load, error denominators, end-to-end outcomes, security checks, and resource headroom. "Restart all gateways" is guesswork that drops state and risks outages.

### 60.3. Handing Off to Owners by Boundary

| Open Evidence or Risk | Appropriate Owner | Data Package to Send |
|---|---|---|
| DNS/actual peer/TTL discrepancy | DNS/platform | A/AAAA, source resolver, timestamps |
| Unverified route/BGP/failback | Hybrid network/ISP | FIB A+B, BGP/BFD timeline, return path |
| Firewall/NAT/conntrack pressure | Network security/firewall | Tuples, rule IDs, member/epoch/counters |
| TCP retrans/MTU/queues | Network transport/host | SYN/ACK, MTU/PTB, NIC/qdisc metrics |
| TLS certs/handshakes | PKI/Java/gateway | SNI/SAN, truststore path, chain/alert, cohorts |
| Proxy retries/upstream 5xx | Edge/service mesh | Request IDs, upstream hosts/reasons, retry budgets |
| App p99/DB queue/GC | App SRE/DB | Handler/GC/DB waits, per-transaction traces |
| Canary bias/low sample | Release owner/data/SRE | Cohorts, sample `n`, request mix, coverage |
| Missing telemetry/clock skew | Observability/platform | `up`, scrape gaps, clock offsets, collector logs |
| Failed security negative check | Security owner | Policy diff, affected identities, controlled test outcomes |

Owners lacking clearance for raw packets/secrets must request **redacted** evidence from authorized personnel rather than escalating access or copying certificates, private keys, or production tokens.

## 61. Validation Completion Checklist and Core Message

A network change touching DNS, routing, firewalls/NAT, VPNs, TCP, TLS, or HTTP can only be certified within its measured scope when:

1. **Original symptom and proven cause recorded:** source/dest/port/protocol, impact, last-seen boundary, change ID, and fix hypothesis.
2. **Valid baseline captured** or lack of comparable baseline explicitly noted; never invent pre-change data.
3. **Representative load defined:** RPS, concurrency, new connections/s, payloads/methods, source/site/IP family, retries/cache/pools.
4. **Acceptance SLIs/SLOs and action thresholds locked pre-review:** error ratios, p95/p99, resource headroom, security constraints.
5. **Traffic contract preserved:** TLS hostname/cert validation, mTLS, authorization, and tenant isolation; never accept bypass results.
6. **Denominators properly defined:** eligible client requests kept distinct from upstream proxy retries, with errors/timeouts retained.
7. **End-to-end user latency paired with error rates:** p50/p95/p99_success, timeouts/censored data, business outcomes, and gRPC trailers.
8. **Relevant layers verified:** DNS, IP/FIB, TCP SYN/ACK, TLS, HTTP/proxy, return paths matching the remediated fault.
9. **Resources monitored under load:** per-core/quota CPU, memory/GC, FDs/sockets/ports, conntrack/NAT, NIC/qdisc, TCP retransmits, gateway/DB queues.
10. **Counters/gauges/epochs respected:** exact device, HA member, SA SPI, uptime, and scrape intervals; never subtract across resets.
11. **Equivalent before/after compared:** matching sources, destinations, load bands, request mixes, warm-up/peak windows, and canary controls.
12. **Stratified against bias:** by backend, endpoint/method, region, IPv4/IPv6, large payloads, and new/pooled connections.
13. **Zero inferences from missing data:** verify `up`/scrape coverage, log sampling, clock sync, and `n`; mark unknown honestly.
14. **Original cycles observed:** DNS TTL, SA rekeys, BGP failback, cert rotation, long-lived sessions, soak, and peak where applicable.
15. **Synthetic load bounded:** strictly owner-approved endpoints, max attempts/RPS/concurrency/timeouts; never stress production outside plan.
16. **Canary/rollback policy ready:** PASS/HOLD/FAIL, risk thresholds, owner authority, and approved backout plans.
17. **Security regressions checked:** unauthorized traffic stays blocked, PKIX/mTLS/ACLs intact, no overly broad NAT/routes.
18. **Multi-layer evidence correlated:** config diff + dataplane path + client SLI + resource metrics + app/proxy logs.
19. **Conclusion limits stated:** cohorts, loads, windows, unobserved triggers, confidence, and missing evidence.
20. **Clean handoff:** change/incident/run IDs, owners, remaining risks, observation checkpoints, and retention/cleanup.

**Core takeaway:** **A single HTTP 200 post-change is merely an initial signal.** Rigorous validation requires **matching application flows and representative load**, measuring **p95/p99 latency alongside properly denominated error rates**, watching **resources and saturation signs**, correlating **forward/return paths, TLS/HTTP, and logs/packets** over time, and verifying security boundaries stayed tight. That is the **NETWORK_TROUBLESHOOTING** standard: establish baselines, state hypotheses and acceptance gates, **measure before concluding**, and keep or revert changes solely on evidence and owner sign-off.
