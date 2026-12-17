# Distinguishing Temporal Correlation from Verified Causation

## 1. Opening scenario: deployment at 10:05, network errors spike at 10:06

A `billing-api` service calls `payment-gateway` over HTTPS. Between 10:06 and 10:16 UTC, the timeout rate rises from 0.2% to 4%. The change log records a deployment at 10:05. The monitoring dashboard also shows the autoscaler scaling up the Pod count at 10:06; the partner service reports an overload condition at 10:07; on the source node, TCP retransmissions increase starting at 10:06.

Someone concludes: **"The 10:05 deployment caused the network errors; rolling back immediately will definitely fix it."** That conclusion lacks sufficient evidence. A deployment can introduce connection fan-out or a bug, but several other possibilities exist:

- **Increased load** triggers HPA scale-out, raises concurrent connections, and also overloads the partner. The deployment merely coincides in time.
- **Route/NAT/conntrack** issues in one zone cause timeouts; deployment and autoscaling are consequences of load or independent events.
- **HTTP 429/503** responses from the partner lead to a retry storm, which in turn increases TCP connections and retransmissions; the jump in retransmissions is an **effect**, not necessarily the initial cause.
- **A certificate or DNS change** affects a subset of clients; other requests remain healthy.
- **Telemetry delay/clock skew** makes the event order on the dashboard differ from the actual execution order.

To tell them apart, you must turn "occurring together" into a **hypothesis with a mechanism, flow-matched evidence, and falsification tests**.

~~~text
Illustrative example (not production data):
09:50–10:04  Total checkout calls=20,000, timeout=40 (0.20%)
10:05        Deploy billing-api v2.8.1 -> v2.8.2 starts
10:06        HPA 10 -> 24 replicas; connect attempts/s rises 4x
10:06–10:16  Total calls=25,000, timeout=1,000 (4.00%)
10:07        Remote gateway reports overload and HTTP 429
10:08        NAT allocation failures increase in zone-b, not in zone-a
10:12        Canary 2 Pods with limited retry/fan-out; errors drop in canary
10:16        Rollback 50% Pods, but total traffic also drops 45%
~~~

**You must not conclude** that rollback reduced the errors when **load also dropped** at the same time. You need to compare cohorts/zones/load and verify the causal path: deploy → change in call rate/connection behavior → NAT/remote saturation → timeout probability. If the mechanism does not match the packet traces, the hypothesis must be downgraded in confidence.

This lesson belongs to the **Intermittent Failures** chapter of the **NETWORK_TROUBLESHOOTING** module and trains a diagnostic workflow moving from symptoms and blast radius across DNS, IP, routing, TCP, TLS, and HTTP using measurement tools, packet captures, and logs. The key takeaway: **do not change configuration simply because two graph lines move together**.

### Learning objectives

After completing this lesson, learners can:

1. Distinguish **temporal correlation, temporal precedence, mechanistic association, and verified causation**.
2. Read timelines accounting for **event-time, wall-clock offset, log ingestion lag, histogram buckets, sampling, retries, and aggregation**.
3. Select **baselines and affected/control cohorts**, normalize error rates, and eliminate confounders caused by traffic, route, region, version, proxy, or client.
4. Formulate DNS/IP/routing/TCP/TLS/HTTP hypotheses with **predicted signatures, falsifying signatures, and layers to measure**.
5. Correlate **traces, metrics, application/proxy/firewall/DNS logs, socket states, and packet captures** by source/destination/5-tuple/UTC time.
6. Use independent observations, controlled experiments, and canary/rollback to distinguish **root cause, intermediate mechanism, downstream effect, and common cause**.
7. Write an RCA with confidence levels **OBSERVED/LIKELY/VERIFIED/UNKNOWN** and matching safe actions.

> **Scope and safety:** The IP ranges `192.0.2.0/24`, `198.51.100.0/24`, `203.0.113.0/24`, and `2001:db8::/32` are documentation addresses. The read-only commands below are for authorized hosts/Pods only. Do not intentionally drop packets, disable TLS/NetworkPolicy, reset routes, flush conntrack, restart entire gateways, or run unbounded load tests to "prove the cause." Before any canary/rollback, ensure there is an owner, approval, defined scope, and recovery plan; logs/pcaps may contain sensitive data that must be protected.

## 2. Four levels of claims: concurrent, preceding, explainable, proven

### 2.1. Temporal correlation

Two metrics change within the same time window:

~~~text
X = deployment events per minute
Y = HTTP timeout rate per minute

10:05: X rises, 10:06: Y rises
~~~

This is a **temporal association**. It can be useful to open a line of investigation, but it does not prove X causes Y because **concurrent load, a third-party incident, a shared route, or sampling lag** could affect both.

### 2.2. X occurring before Y is a necessary condition for causation, not a sufficient one

If cause X produces effect Y, X generally must occur **before** Y or exert part of its impact beforehand, under the proper temporal model. However, many events preceding Y do not cause Y: systems experience deployments, backups, certificate rotations, DNS updates, and autoscaling every day. **Post hoc ergo propter hoc** is the fallacy of "after event A, therefore because of A."

You must also verify accurate timestamps: an alert fires after Y, a log reaches the collector after Y even though the real event happened earlier, or a transaction timeout starts before the exception timestamp is logged.

### 2.3. Plausible technical mechanism

A strong claim has an observable mechanistic chain:

~~~text
Client library upgrade
  -> stops reusing HTTP/2 connections
  -> connection attempts/s spikes
  -> NAT source-port allocation failures for hot destination
  -> some new TCP SYN cannot leave egress
  -> connect timeouts in affected zone
~~~

This is still only a **hypothesis mechanism**, not self-evident truth. Each arrow must be checked: app connection reuse metrics, conntrack/NAT counters, pre/post-NAT captures, request traces, and server-side missing SYNs with confirmed capture coverage.

### 2.4. Verified conclusion

A conclusion is trustworthy when supported by converging evidence:

- **Plausible before-and-after ordering** with accurate clocks and time windows;
- **Differential exposure:** only Pods/versions/zones actually traversing the suspect component fail;
- **Failure layer matches prediction:** SYN retransmissions when suspecting the TCP path, SSL alerts when suspecting TLS, backend lock waits when suspecting the server;
- **Data from multiple independent vantage points** pinpointing the first failing boundary;
- **Ruling out competing hypotheses** through controls or evidence;
- **Controlled canary/rollback/change**, when safe and appropriate, yielding consistent results under comparable load;
- **Reproducibility/scope:** errors appear and disappear under the predicted conditions, not just for a single request.

**Not every incident can be experimentally reproduced**: WAN links, SaaS partners, and historical outages often do not allow safe replay. In such cases, a **LIKELY conclusion with explicitly stated evidence** is better than declaring VERIFIED without basis.

## 3. Causal thinking diagrams: common cause, confounder, mediator, and reverse causation

### 3.1. Four graphs with different meanings

~~~mermaid
flowchart TB
  subgraph S1["Direct causal hypothesis"]
    A["Library change"] --> B["New connections/s"] --> C["NAT allocation failures"] --> D["Connect timeout"]
  end
  subgraph S2["Common cause"]
    E["Traffic spike"] --> F["HPA scale-up"]
    E --> G["Upstream latency/errors"]
  end
  subgraph S3["Reverse direction"]
    H["Backend timeout"] --> I["Retry storm"]
    I --> J["NAT connection pressure"]
  end
~~~

- **Common cause:** increased load simultaneously triggers HPA scale-out and upstream overload. Two graphs move together, yet HPA does not necessarily cause the overload.
- **Confounder:** a variable associated with both exposure and outcome—for example, zone-b receives heavier request types and happens to run more Pods on the new version.
- **Mediator:** when a deployment genuinely reduces connection reuse, `new_connection_rate` is the intermediate link between the deployment and NAT pressure; verifying it confirms the mechanism.
- **Reverse causation:** timeouts drive up retries; the connection count rises **after the errors** rather than being the initial trigger.

### 3.2. An increasing counter can be an effect of the failure

For example, `TcpRetransSegs` increases alongside HTTP 504. It could be:
1. **Cause:** packet loss/retransmissions delay responses and cause 504s;
2. **Effect:** retries/concurrency surge, forcing more connections into retransmission while the backend is already overloaded;
3. **Common cause:** packet drops at the NIC queue due to saturation cause both;
4. **Unrelated flow:** the node-wide counter belongs to a different application.

You need the **TCP 5-tuple of the failed request, ACK/SYN timing, and proxy/server logs** to tell them apart. Do not assume a host-wide counter reflects drops on the payment flow itself.

### 3.3. A signal can act as a collider

If you only select requests that **timed out**, comparing "failed requests with retries" versus "failed requests without retries" can introduce selection bias because both a slow backend and network loss can push a request into the timeout bucket. You must inspect **all eligible attempts/requests** and select successful controls rather than analyzing only an outcome-sampled subset of errors.

### 3.4. A causal chain must respect technical ordering

A root cause of "slow DNS" can rarely explain `SocketRead timed out` on an **already reused** TCP socket, unless a secondary request or application-level DNS lookup occurred in another phase. If the TCP handshake completed before certificate verification failed, a clear TLS trust failure cannot be blamed on SYN timeouts. If HTTP 429 reached the client, the issue for that request **cannot simply be packets failing to reach the server at every hop**.

## 4. Evidence strength: from hint to verified cause

| Level | Proper phrasing | Example |
| --- | --- | --- |
| **OBSERVED** | Describes what was measured without assigning cause | "Zone-b experienced 120 connect timeouts in 5 minutes." |
| **CORRELATED** | Two events varied together within a window | "Timeouts increased within 1 minute after rollout." |
| **SUPPORTED/LIKELY** | Mechanism has supporting evidence, missing a link or control | "SYN retries at source and ACL DENY on the same flow support a policy block." |
| **VERIFIED** | Has boundary evidence, mapping, and reasonable control exclusions; canary consistent if run | "Policy blocks the exact 5-tuple; canary rule change restores new connects for same source/dest." |
| **UNKNOWN** | Missing discriminating data, cannot confirm yet | "Trace shows timeout, but socket reused/new state and flow mapping are unknown." |

**VERIFIED does not mean permanently invariant.** An RCA may verify why one cohort of requests failed in a specific window without explaining every error across all regions or clients. State the **scope of claim** explicitly.

### 4.1. Evidence ladder for network incidents

~~~mermaid
flowchart LR
  A["Same timestamp"] --> B["Reproducible association"]
  B --> C["Mechanism and correct source/path"]
  C --> D["Two-sided capture / policy / backend evidence"]
  D --> E["Controlled change and consistent counterfactual"]
~~~

These rungs are not a rigid mandatory sequence for every incident. You can verify a drop solely from two-sided packet captures and matching firewall rule/counter hits without running a canary if changing policy is risky. Conversely, a fast-recovering rollback **does not by itself verify the exact mechanism** if the rollback simultaneously refreshes DNS, TCP pools, routes, processes, and load.

### 4.2. Independent sources matter more than dashboard count

Three dashboards built from the same `nginx error.log` are **one source of evidence presented three ways**, not three independent pieces of evidence. Independent data should come from **client traces/OS sockets**, **network policy/packet captures**, **proxy upstream logs**, and **server request processing** as needed.

### 4.3. Falsifiability makes a hypothesis valuable

Every hypothesis should record:

~~~text
H1 (specific):
  Route table changed, causing SYN-ACK return packets to be dropped.
Predict:
  Server receives SYN, emits SYN-ACK;
  client never receives SYN-ACK on affected subnet;
  routing/policy logs show return next-hop/deny.
Falsify:
  client receives SYN-ACK and completes TCP handshake for failing flow;
  request later fails in TLS or HTTP processing.
Known gap:
  no server capture yet; confidence LIKELY, not VERIFIED.
~~~

A vague hypothesis like "flaky network" without flow, time window, boundary, and falsification conditions **is not useful for an investigation**.

## 5. Standard timeline: event time is not when the log is seen

### 5.1. At least six types of timestamps

| Timestamp | Represents | Pitfall |
| --- | --- | --- |
| Application event time | When code logs the event/error | A timeout is logged upon **expiration**, not when the root cause began |
| Trace span start/end | Operation timing per SDK | A span may include queueing/async work; clock source/offset differs |
| Packet capture timestamp | When the capture hook sees the packet | Not necessarily wire time or hardware clock; capture buffering occurs |
| Firewall/flow record interval | Flow aggregation window | May reflect start/end/sampling bucket rather than exact packet instant |
| Collection/ingest time | When collector/storage receives the log | Network/exporter queue lag, batching, backpressure |
| Dashboard/alert time | When the rule evaluates/fires | Includes lookback, evaluation interval, pending period, and delay |

For example, "firewall deny log appeared at 10:08" may reflect **a packet denied at 10:06 whose log arrived late at the collector**, so do not use ingest time to conclude the deny happened after the timeout.

### 5.2. UTC synchronization and clock quality

Always record the UTC time window along with clock offset/uncertainty. A client node running +120 ms fast and a server node running -80 ms slow can create a **200 ms ordering distortion** between two hosts. Do not compute **one-way network latency** simply as `server_received_wallclock - client_sent_wallclock` unless clocks are sufficiently synchronized. Supplement with per-host monotonic durations, request IDs, and TCP RTT/packet captures on the same device.

~~~bash
# Read-only commands on authorized Linux hosts/Pods
date -u '+%Y-%m-%dT%H:%M:%SZ'
timedatectl status
chronyc tracking   # if chrony is installed and permitted

# Read log timestamps without modifying the clock
journalctl -u app-service --since '2026-12-07 10:00:00 UTC' \
  --until '2026-12-07 10:20:00 UTC' --no-pager
~~~

`journalctl -u` may require the exact service name and read permissions; `timedatectl` reporting "synchronized" does not guarantee millisecond-level precision. On Windows, you can use `Get-Date -AsUTC` in newer PowerShell versions or `(Get-Date).ToUniversalTime()` in Windows PowerShell 5.1, along with `w32tm /query /status`. Do not force clock resynchronization during the evidence collection phase.

### 5.3. Chart granularity must fit the phenomenon

A 5-minute bucket can hide an 8-second spike; conversely, a 1-second series can be very noisy at low traffic. For counters, compute **rate/delta over the window**; for histograms, check sample count and bucket definitions; for logs, use actual event time rather than ingest time.

~~~text
Raw incident:
  10:05:02–10:05:10   connect errors spike for 8 seconds
Dashboard 5-minute average:
  error rate looks almost normal
Alert fires:
  10:10 due to lookback/evaluation period
~~~

Do not conclude "the alert happened 5 minutes later so the alert caused the failure"; an alert is a **downstream reaction to the event**.

### 5.4. Before/after windows require a valid baseline

Select at least:
- **Pre-incident window** with matching time of day, load, and workload as a baseline;
- **Onset window:** earliest evidence of failure and changes;
- **Impact window** with sufficient sample size;
- **Post-remediation window** preserving traffic/source/destination comparability.

If one window has 100 requests and 5 errors (5%), and the subsequent window has 10 requests and 0 errors (0%), **that is not enough to prove a fix** because the sample size is too small. If traffic naturally fell by 90%, error reduction could also stem from load relief.

## 6. Quantifying intermittent failures: denominators, rates, and traffic structure

### 6.1. Do not compare raw error counts when traffic changes

If time A has 30 errors out of 1,000 requests and time B has 45 errors out of 10,000 requests:

\[
p_A = 30/1000 = 3\%,\qquad p_B=45/10000=0.45\%
\]

The raw error count rose 50%, yet the **error rate dropped sharply**. When reporting "errors increased," include eligible request count, error definition, source/route/tenant/zone, request type, retries, and time window. In particular, **HTTP request errors** differ from **TCP connection errors**: one HTTP/2 connection carries many requests, and retries can generate multiple outbound attempts for a single user request.

### 6.2. Separate six key denominators

| Metric | Numerator | Denominator | Reflects |
| --- | --- | --- | --- |
| End-user request error rate | Requests with failed outcome per contract | Eligible logical user requests | SLO/user impact |
| Outbound HTTP attempt error rate | Failed attempts including retries | All outbound attempts | Downstream/retry pressure |
| New TCP connection failure rate | Failed connect attempts | New TCP open attempts | DNS/connect/path/port pressure |
| Packet loss estimate | Lost/unacknowledged packets per method | Corresponding packets sent/observed | Transport-path hint, not HTTP errors |
| DNS failure rate | Resolver lookup failures | Resolver queries | Resolver/answer path, with cache nuance |
| TLS handshake failure rate | Failed handshake attempts | TLS handshake attempts | Identity/transport, not full request rate |

**One logical request may trigger three attempts**, each using an existing or new socket. If all 3 fail, the user sees 1 error—3 attempt errors are not 3 user errors.

### 6.3. p95/p99 histograms do not tell you how many users errored

A jump in p99 latency may mean 1% of requests slowed down or the traffic mix shifted. At low volume, p99 from small samples fluctuates wildly; histogram sampling and bucket definitions introduce approximation error. When comparing, check:
- Observation count, per-bucket counts, and quantile calculation method;
- p50/p95/p99 within the same **request class**/route/payload;
- HTTP/2/gRPC streaming vs. unary calls;
- Whether retries, client cancellations, and timeouts are recorded as latency samples;
- Exporter/collector drops and instance/zone skew.

Do not take the p99 of two Pods and compute an arithmetic mean to call it the fleet-wide p99; quantiles do not add linearly like averages.

### 6.4. Simpson's paradox: total rate drops while every subgroup worsens

Illustrative example with two request groups, `small` and `large`:

| Period | Small requests | Small errors | Large requests | Large errors | Total errors |
| --- | ---: | ---: | ---: | ---: | ---: |
| Before | 100 | 1 (1%) | 900 | 90 (10%) | 91/1000 = 9.1% |
| After | 900 | 18 (2%) | 100 | 15 (15%) | 33/1000 = 3.3% |

**Within every subgroup, the error rate worsened** (small 1→2%, large 10→15%), yet the aggregate **decreased** because the traffic mix shifted toward small requests. If a deployment coincides with a traffic mix shift, using the aggregate rate to conclude the deployment improved reliability can be wrong. Stratify by route, payload, zone, and client cohorts.

### 6.5. Low volume and uncertainty

If 30 requests produce 0 errors, **you cannot conclude the error probability is strictly 0**. Assuming independent Bernoulli trials and random sampling, the "rule of three" approximation places the upper 95% confidence bound at roughly \(3/n\), or ~10% when \(n=30\). This is a **simple statistical estimate** and does not apply directly to bursty or correlated requests. In intermittent incidents, samples often **cluster** by minute, connection, or Pod, making the effective sample size smaller than the raw request count.

### 6.6. Trace sampling does not replace request metrics

If a tail sampler keeps nearly all error traces but only a small fraction of success traces, the error percentage in the trace backend will be **higher than reality**. Take error rates from metrics with well-defined denominators, and use traces to pick specific failed requests and healthy controls. If metric ingestion or drops are uncertain, note missing data rather than treating missing as zero.

## 7. Choosing control groups and valid counterfactuals

### 7.1. Exposed vs. unexposed cohorts

During the same window you might observe:

~~~text
Zone-b:
  VPN egress route changed 10:05, 5% connect timeout
Zone-a:
  Route unchanged, 0.1% connect timeout

App versions:
  v2.8.2 deployed in zone-b first
  v2.8.1 remains mostly in zone-a
~~~

Here **the route change and app version are confounded**: two charts cannot tell you whether root cause is the route or the deployment. Look for **version v2.8.2 in zone-a** or **v2.8.1 in zone-b** if present, compare actual backends/paths/traffic, or gather separate packet/counter evidence.

### 7.2. A good control must match mechanistically

A control should match on:
- Same request path/method, payload class, and user cohort where permitted;
- Same source Pod/zone/node/proxy/route, varying only the **variable under test**;
- Same destination FQDN and actual target IP/port/protocol;
- Same time window, business traffic, and concurrency;
- Same app/client version when testing the network;
- Similar connection reused/new state when suspecting TCP connect.

**A tiny health check from a laptop** is not a valid control for large gRPC streaming traffic from a production Pod over IPsec.

### 7.3. Negative controls help detect confounders

- If suspecting DNS cache: requests using a **pinned IP bypassing the resolver** (on a controlled path) can serve as a negative control, while keeping Host/SNI/route accurate.
- If suspecting the route to one prefix: traffic to a destination in a **different prefix** from the same source node helps separate node-wide CPU/conntrack saturation from a route-specific failure.
- If suspecting an app version: the same version in a different zone, or the old version in the same zone, helps separate deployment from zone.
- If suspecting TLS certs: an internal plaintext HTTP test can check the TCP path, though it **does not replace** HTTPS security checks and is only run if policy permits.
- If suspecting packet size/PMTU: small vs. large payloads over the **same protocol/path/route**; large ICMP pings alone are not equivalent to TCP data.

### 7.4. Counterfactuals are not directly observed

"If we had not deployed, would the errors still have happened?" is a **counterfactual** question. We cannot run the exact same production system **both deployed and not deployed** in the same state simultaneously. We can approximate it using canary/control groups or a controlled rollback, though limitations remain due to traffic mix, path selection, caching, warm-up, and retries. Calibrate your confidence to control quality.

### 7.5. Avoid survivor bias

Inspecting only traces of requests that succeeded after rollback misses unsampled requests, client-side timeouts/cancellations, and requests that never reached the server. Count **eligible logical requests at an ingress point close to the user**, not just server-side successes; otherwise the denominator shrinks whenever failures occur before server logging.

## 8. Turning correlation into falsifiable predictive tests

### 8.1. Example H1/H2/H3 hypothesis table

| Hypothesis | Predicted if true | Falsifying evidence | Measurement source |
| --- | --- | --- | --- |
| H1: Stale DNS IP after deploy | Failing clients pick old IP and connects fail; healthy pick new IP | Failed request picked valid IP and completed TCP handshake | JVM resolver events, selected A/AAAA, SYN |
| H2: NAT port pool exhaustion | Port allocation failures spike for translated flows; no remote SYN | Failing new flow has NAT mapping and server receives SYN/SYN-ACK | NAT counters, conntrack, two-sided captures |
| H3: Backend processing timeout | TCP/TLS/HTTP request reaches server; SQL/queue wait is prolonged | Server never receives request; source TCP connect never completes | Traces, server logs, DB waits, captures |
| H4: TLS cert mismatch | TLS alert/cert verify error, handshake fails after TCP | TLS verifies and HTTP request is processed | TLS error, SNI/CA/cert, proxy |
| H5: ISP loss | Packet/ACK mismatches across source+WAN+remote captures, RTOs | Same-flow packets/ACKs complete, backend wait explains delay | Two-sided pcap, link errors |

**The distinction between "supporting" and "falsifying"** must be written down before testing to avoid retrofitting hypotheses to match whatever data appears.

### 8.2. Prefer least-invasive measurements first

A typical order should be:

1. Existing read-only application logs/traces/metrics;
2. Read-only OS socket state/route/DNS evidence;
3. Network/firewall/NAT/managed-service logs and counter deltas;
4. **Scoped** packet capture with authorization at two decisive points;
5. Approved controlled test/canary holding one variable constant;
6. Rollback/config change when evidence, risk, and owner approval align.

There is no need to "temporarily disable the firewall" to prove a firewall drop. A **DENY event matching the exact 5-tuple and timestamp** corroborated by paired captures is already compelling; opening an Internet-facing ACL can create a new security incident.

### 8.3. Define the scope of verification

H1 may be **VERIFIED for new connections from zone-b to IP 203.0.113.40:443** yet **UNKNOWN** for existing HTTP/2 connections, UDP/QUIC, or zone-a. A report must not inflate a local finding into "all 504s across the entire system."

## 9. Technical layer map: where should a predicted cause manifest?

~~~mermaid
flowchart TD
    A["Symptom: intermittent timeout/5xx"] --> B["Source workload and actual request path"]
    B --> C{"DNS answer and route known?"}
    C -->|No| D["Resolver/cache, A/AAAA, policy route, proxy"]
    C -->|Yes| E{"New TCP/UDP handshake succeeded?"}
    E -->|No| F["SYN/ACK, ACL, conntrack, NAT, QUIC UDP path"]
    E -->|Yes| G{"TLS negotiation succeeded?"}
    G -->|No| H["SNI, cert, mTLS, TLS records/alerts, PMTU"]
    G -->|Yes| I{"HTTP request reached server?"}
    I -->|No or unknown| J["Proxy pool/queue, request write, CNI/mesh logs"]
    I -->|Yes| K{"Response complete and bytes received?"}
    K -->|No| L["Server processing, HTTP2 flow control, stream/reset, read timeout"]
    K -->|Yes| M["Compare result/control, not network outage"]
    D --> N["Hypotheses, controlled check and confidence"]
    F --> N
    H --> N
    J --> N
    L --> N
~~~

### 9.1. Prerequisites along the chain

- **DNS failure** typically precedes TCP connect unless cached or using a reused socket.
- **TCP connect failure** generally will not produce a server HTTP span; however, missing spans can also be caused by sampling or logging gaps.
- **TLS alert/cert mismatch** proves TCP was already established to a peer; do not blame SYN drops for that same attempt.
- **HTTP 429/503/504** are L7 outcomes from a server/proxy; packets traveled at least most of the path, though this alone does not prove the full path is healthy.
- **TCP ESTABLISHED** is a socket state, not proof that the server handler received the HTTP request.
- **HTTP 200 headers** do not guarantee body streaming completed to the client.

### 9.2. Retries alter flow counts and causal links

A single `POST /checkout` request may make 3 outbound retries. If attempt #1 gets a 429 from SaaS, attempt #2 hits a connect timeout from NAT pressure, and attempt #3 retries to a healthy backend and succeeds, the final error/success hides the full path. Record:
- User request ID vs. attempt IDs;
- Destination per attempt;
- Connection reused/new per attempt;
- Source 5-tuple and proxy upstream attempt;
- Timeout owner, error code, retry delay, and total deadline.

## 10. Intermittent windows, event ordering, and correlation lag

### 10.1. Lag correlation is a heuristic, not a verdict

Suppose series A (connection attempts/s) rises 5 seconds before series B (allocation errors/s). That is **consistent** with A driving NAT pressure until B fails. Yet an external traffic surge C could drive both, and log ingestion/aggregation can shift the observed lag. **Do not call a cross-correlation peak causal identification** without checking confounders and path evidence.

### 10.2. Choose expected lags based on mechanism

| Mechanism | Plausible lag to inspect | Common mistake |
| --- | --- | --- |
| DNS TTL expiry → new lookup failure | Per cache TTL, query cadence, and per-client resolver | Expecting every client to fail exactly 1 second after DNS change |
| TCP SYN drop → connect timeout | Per retransmission schedule + client deadline | Treating exception timestamp as when the first SYN dropped |
| NAT port allocation exhaustion → connect errors | Per new flow rate, mapping lifetime, and quota | Using HTTP request rate instead of connection rate |
| TLS cert rollover → handshake failure | At new TLS handshakes, not on reused sockets | Assuming existing pooled connections fail immediately |
| Backend lock → HTTP 504 | Per queue/timeout budget, possibly several seconds | Seeing 504s lag behind the lock and calling them "random" |
| Router failover → packet loss | Involves convergence/BGP timers/caches and route asymmetry | Equating route log arrival with FIB update time |
| Retry storm → rising load | Retry backoff/timeout schedule | Mistaking retries for the initial cause when they follow errors |

### 10.3. Sliding windows can multiply one spike into several alerts

An 8-second outage falls inside multiple sliding 1-minute/5-minute query windows; alerts firing at 10:06, 10:07, and 10:08 are not necessarily three incidents. Group by **failure onset, source/destination, and causal event** rather than raw alert count.

### 10.4. Retention/sampling can erase the opening phase

Suppose a config update occurred at 10:00, packet drops started at 10:02, and app errors began at 10:04. If only app logs and 5-minute dashboards remain, you might see "first error at 10:04" and mistakenly assume routing changed afterward; record evidence quality, missing-data windows, raw timestamps, and event-order uncertainty.

### 10.5. Optimize collection over short, well-bounded windows

A 200 ms failure may vanish inside 1-minute counter snapshots, yet capturing all traffic for an hour is costly and risky. Use **trigger-based limited captures** scoped to the exact source/destination (if tooling supports it), or safely repeat a test within a supervised window without causing unintended overload.

## 11. DNS/Service Discovery: is a concurrent record change the cause?

### 11.1. Mechanisms for intermittent DNS failures

DNS can affect only a subset of requests when:
- Resolver caches have **differing TTLs**, stale/negative caches, or JVM-level caching;
- DNS returns multiple A/AAAA records where only one backend IP is unreachable;
- Kubernetes endpoint rollouts leave the Service VIP healthy while one Pod endpoint is unready;
- Split-horizon DNS between on-prem/VPN and cloud returns different IPs;
- Clients use Happy Eyeballs with differing IPv4/IPv6 paths;
- An HTTP proxy resolves hostnames on the client's behalf, so `dig` inside a Pod is not representative.

**"DNS record changed at 10:05, errors at 10:06"** is only a temporal fit. Proving it requires the actual **IP selected by clients on failed attempts**, cache/TTL state, resolver logs, socket tuples, and backend/path outcomes.

### 11.2. Gather read-only evidence

~~~bash
# On the authorized source host/netns; do not change DNS servers yourself
getent ahosts api.internal.example.test
dig api.internal.example.test A
dig api.internal.example.test AAAA
ip route get 10.58.3.27

# Inspect netns resolver config; do not assume this is the JVM's resolver behavior
cat /etc/resolv.conf
~~~

`dig` queries DNS directly while `getent` goes through NSS; Java/Go/curl/proxies may behave differently. **Do not treat a healthy lookup right now as proof that yesterday's failure could not be DNS.** Check historical DNS answers/EndpointSlices, client library caches, host/version, and time.

### 11.3. Example of sound reasoning

~~~text
10:05 CNAME changed to new backend
10:06 Failed client JVM A still selects 10.58.3.19; SYN timeout
10:06 Healthy JVM B selects 10.58.3.27; TCP/TLS/HTTP 200
10:08 JVM A resolver cache expires and selects 10.58.3.27
10:08 JVM A new connects succeed
~~~

With matching logs/socket evidence and identical route/policy, this is a **well-supported stale-target mechanism**. Still, verify why the old IP became unreachable and how the client actually cached it—do not infer solely from the public DNS record TTL.

### 11.4. Counterexample

If the failed trace **reused an established socket** to the new IP and the backend already spent 5 seconds processing the HTTP request before timeout, a DNS change at 10:05 is unlikely to be the direct cause of a **read timeout on that socket**. Pivot to backend/HTTP/proxy unless the app triggers an auxiliary DNS call.

## 12. Routing, BGP, VPN, and failover: same timestamp is not enough

### 12.1. Control plane and data plane have different timelines

- **A BGP session event** is control-plane; FIB/route programming may follow later or affect a different node/route table.
- **A VPN SA rekey/DPD event** does not automatically prove the data plane stopped; check ESP packet/byte/drop counts and tunnel routes.
- **Cloud route table edits** can propagate unevenly across subnets/gateways.
- **ECMP/SD-WAN path selection** depends on 5-tuples, health checks, and policy; some flows are affected while others remain unaffected.
- **Return paths** can differ from the forward direction, letting SYNs reach the server while SYN-ACK/data never return.

### 12.2. Collect events and flow evidence on the same path

~~~bash
# Linux read-only on the exact source host/netns
ip route get 203.0.113.40
ip -4 route show
ip -6 route show
ip -s link show

# If iproute2 is available and read-permitted, inspect socket state only
ss -tni dst 203.0.113.40
~~~

Seeing a route via gateway A right now **does not prove** failed packets 10 minutes ago traversed gateway A. You need route audit/history/BGP logs (at true event-time), flow logs, and two-sided captures where available. `traceroute`/`mtr` may use ICMP/UDP/TCP across different protocols and hit CoPP/rate limits; do not treat missing replies at intermediate hops as forward packet drops.

### 12.3. Clear return-path example

~~~text
10:06 Route failover moves return path from ISP1 to ISP2
10:06 Client sends TCP SYN and retransmits
10:06 Server capture sees SYN and emits SYN-ACK
10:06 Client capture does not receive SYN-ACK
10:06 ACL on return ISP2 path denies translated source
~~~

When flow/NAT tuples and timestamps align, this establishes a much stronger **causal chain of return-route/ACL → failed TCP connect** than "BGP changed before errors." **Falsify** it if the client receives SYN-ACK, completes the TCP handshake, and fails later during TLS.

### 12.4. MTU and fragmentation as distinct causes

A route failover can lower underlay PMTU: small pings succeed while large TLS/HTTP payloads stall. Check:
- Inner vs. outer IP family/MTU and ESP/NAT-T/GRE overhead;
- IPv4 DF flag and ICMP Type 3 Code 4 Fragmentation Needed;
- IPv6 ICMPv6 Packet Too Big Type 2;
- Outer fragmentation/reassembly drops and TCP retransmissions on the same path;
- MSS clamping applies only to TCP, not UDP/QUIC.

Do not conclude "route change caused an MTU issue" if same-sized packets succeed while server CPU/HTTP 503 rises. You need a **packet-size threshold and path evidence**.

## 13. TCP, NIC, conntrack, NAT: concurrent counter spikes are not enough

### 13.1. Connect failures and read failures have different prerequisites

A **connect timeout** usually corresponds to a new TCP socket failing to complete the handshake before deadline. A **read timeout** can occur on an established connection without emitting a new SYN. A **pool acquisition timeout** can stall waiting for a connection slot before any network attempt occurs.

| Error source | Technical evidence to look for | Pitfall |
| --- | --- | --- |
| DNS/lookup | Resolver failed/selected wrong IP | Running `dig` from a different source |
| Local ephemeral port | `EADDRNOTAVAIL` before SYN, socket allocation | Mislabeling as cloud NAT port exhaustion |
| TCP SYN/drop | SYN retries, no SYN-ACK, route/policy | Failing to separate forward vs. return drop |
| TCP RST/refused | Fast RST/refusal, listening/backlog/proxy | Calling this "connect timed out" |
| TLS handshake | TCP established, ClientHello/alert, cert/SNI | Raising TCP connect timeout |
| Pool acquisition | active=max, pending↑, no lease | Assuming a network SYN occurred |
| NAT allocation | SNAT gateway errors by flow/destination/quota | Using total active flows instead of per-destination quota |
| Conntrack full | `insert_failed`/drop in node netns/firewall | Adding cloud NAT IPs when drops happen before the gateway |
| TCP read timeout | Socket established, request/response progress, server processing | Blaming packet loss reflexively |

### 13.2. Read-only Linux socket/counter inspection

~~~bash
# Exact source host/network namespace and time window
ss -s
ss -tan state syn-sent
ss -tan state established
ss -ti dst 203.0.113.40

# Cumulative host/netns counters, not per-request
nstat -az | grep -E 'TcpRetransSegs|TcpExtTCPTimeouts|IpFragFails|IpReasmFails'
cat /proc/sys/net/ipv4/ip_local_port_range

# When conntrack module/tools and read permissions are present
cat /proc/sys/net/netfilter/nf_conntrack_count
cat /proc/sys/net/netfilter/nf_conntrack_max
~~~

Not every system provides `nstat`, `/proc/sys/net/netfilter`, or identical counter sets. `nf_conntrack_count/max` is a **snapshot**, not telling you which packets failed or the connection creation rate; `TcpRetransSegs` may span all apps. To infer **connections/s or drops/s**, compute deltas over the target window paired with tuple-level events when available.

### 13.3. Failures increasing after retries: reverse causation

~~~text
10:05:20 Remote SaaS HTTP 429 rate limit begins
10:05:21 Client retries every 50 ms without jitter
10:05:24 New connection attempts/s rises 8x
10:05:30 NAT allocation errors begin
10:05:35 TCP connect timeouts rise
~~~

This may be a **two-stage causal chain**: SaaS throttling triggers the problem, and the retry policy amplifies it into NAT pressure and connect errors. Looking only from 10:05:30 onward wrongly casts NAT shortage as the **sole root cause**. Record trigger, amplifier, immediate failing boundary, and impact across each request subset.

### 13.4. Measuring per-destination hotspots accurately

A cloud NAT may enforce port allocation per **source VM/egress IP/destination IP:port/protocol** depending on the product. Seeing 50,000 gateway-wide connections does not prove "almost out of ports" if actual quotas vary by destination and NAT IP pool. Check **provider metric definitions, port allocation errors, translated source port histograms, and backend target**, aligning by time and flow. Add public IPs only after verifying how the product scales capacity, remote allowlists, routing, and cost.

### 13.5. Do not confuse local TIME_WAIT with cloud NAT occupancy

`ss` shows host TCP states such as `TIME-WAIT`, `ESTAB`, and `SYN-SENT`; cloud NAT mappings have idle retention and allocation rules distinct from OS local ephemeral ports. On `EADDRNOTAVAIL`, inspect source socket bind/ephemeral ranges and exact syscalls before blaming the cloud gateway. On `conntrack insertion failures`, packets may drop **on the node** before ever reaching public NAT; adding NAT gateway IPs will not fix that.

## 14. TLS and certificate rotation: "around deploy time" yet only new handshakes fail

### 14.1. Distinguishing traits of a TLS handshake failure

When a certificate, CA, SNI, or mTLS policy changes, **new TCP/TLS connections** may fail while previously authenticated pooled HTTP/2 connections continue working. Consequently, the error rate may climb gradually after certificate rotation due to connection reuse and pool recycling, **not all in a single minute**.

~~~text
10:00 certificate rotation starts
10:01 existing HTTP2 sockets continue carrying requests
10:04 new pods/connects create new TLS handshakes
10:04 some clients report SSLHandshakeException
10:06 older pool connections close, errors spread
~~~

This temporal lag is **compatible** with a cert issue, but you still need `certificate verify failed` exceptions, issuer/subject/expiry/SNI/mTLS identity details, and server TLS logs—not just the rotation event alone.

### 14.2. Which layer do TLS errors belong to?

| Observation | Consistent with | Inconsistent with |
| --- | --- | --- |
| TCP SYN/SYN-ACK/ACK complete, TLS `unknown_ca` alert | Trust chain, CA/cert config | TCP connect never succeeded |
| TCP established, ClientHello receives no reply | TLS proxy/PMTU/peer queue, path loss | Cert mismatch claimed without cert/alert evidence |
| Explicit SSL hostname mismatch | SNI/hostname/certificate SAN | DNS timeout as immediate cause |
| mTLS access denied after handshake/policy | Client identity/authz | SYN blocked |
| Read timeout on reused TLS socket with no new handshake | Backend/read/network | Immediate cert rotation impact unless renegotiating/reconnecting |

Never bypass certificate verification with `curl -k` or an insecure JVM trust manager just to verify; use authorized logs and certificate inspection with the exact Host/SNI and CA store.

### 14.3. Certificate rotation events can be confounders

If certificate rotation and server restarts share the same change window, restarts can simultaneously:
- Close all existing connections, triggering TCP/TLS churn;
- Reset application pools and caches;
- Alter target backends, routes, or endpoint readiness;
- Cause CPU spikes from mass new handshakes;
- Break certificates only for a subset of clients.

If rolling back to the "old certificate" also restarts servers and reassigns IPs, recovery alone does not isolate the certificate as the cause. Keep or measure each variable separately.

## 15. HTTP/proxy/gRPC: L7 failures can mimic network drops

### 15.1. HTTP statuses and timeouts mean different things

- **HTTP 429:** the remote/proxy received and processed enough to return a rate-limit response; SYNs were not blocked for that attempt.
- **HTTP 503:** service unavailable/no healthy upstream/overload depending on which tier returned it.
- **HTTP 504:** gateway/proxy timeout waiting for upstream; could be slow upstream server, connect path failure, or proxy queue.
- **HTTP 413:** request body exceeded size limit; not MTU fragmentation caused by a large body.
- **gRPC DEADLINE_EXCEEDED:** total RPC exceeded its deadline across some layer; could be channel wait, server queue, TCP loss, or stream flow control.
- **HTTP 200 headers:** body streaming can still fail after headers arrive.

An HTTP 504 trace is a **starting point for scoping**, not proof that "the gateway is definitely broken" or "the firewall is definitely dropping packets."

### 15.2. Reused connections and multiplexing create temporal patterns

HTTP/2 and gRPC carry multiple requests/streams over one TCP socket. A new socket opened after an idle timeout or certificate rotation may fail while older pooled sockets stay healthy; errors therefore appear **sporadic and tied to connection recycling times**. Seeing no SYN during the trace window can be completely normal. When computing connection error rates, use **new connection attempts** rather than HTTP request counts.

### 15.3. Service meshes/proxies have independent pools and retries

~~~mermaid
flowchart LR
    A["Java client / pool"] --> B["Sidecar downstream"]
    B --> C["Sidecar upstream pool + retries"]
    C --> D["CNI / NAT / route"]
    D --> E["Remote ingress / proxy"]
    E --> F["Backend service / DB"]
~~~

An Envoy HTTP 503 `no healthy upstream` can occur without the proxy **ever sending a TCP SYN to the backend** for that request. A proxy timeout on upstream connect differs from a timeout after the request reached the backend and hit a DB lock. Inspect upstream cluster, selected host, retry reason, response flags, connect/response timings, and server request IDs.

### 15.4. Per-attempt and per-stream data are required

One client request might involve 2 retries and 1 final response. If attempt #1 gets HTTP 429, #2 hits a TCP connect timeout, and #3 succeeds, **error attribution** differs from looking only at final success. Under HTTP/2 multiplexing, a single TCP retransmission can stall multiple streams; do not attribute a single packet to a trace without stream ID/per-connection mapping. Separate **logical request, attempt, upstream connection, and stream**, and ask targeted questions at each layer.

### 15.5. Packet drops and slow servers leave distinct evidence signatures

~~~text
Case A (possible network):
  source TCP SYN retries
  server-side capture has no SYN with adequate coverage
  CNI/firewall DENY matches source/dest/protocol/time

Case B (possible backend):
  TCP established, request data ACKed
  server request ID exists
  DB query/lock wait ~4s
  no meaningful TCP retransmissions
  proxy gateway timeout at 5s
~~~

Both cases can yield HTTP 504, yet **remediation is completely different**. Do not lump every HTTP 504 into "network" simply because the intermittent errors occurred during a network maintenance window.

## 16. Correlating traces and network data: do not turn nearby timestamps into the same flow

### 16.1. One request is not one socket

~~~text
User request ID req-42
  -> client HTTP/2 stream #5 (reused TCP connection)
  -> proxy upstream retry attempt #1 to backend A
  -> proxy upstream retry attempt #2 to backend B
  -> one logical request, two upstream transport attempts
~~~

If a packet capture shows a TCP RST at 10:06:01 and a failed trace also ends at 10:06:01, **that does not prove the RST belonged to the failed request**. The RST could belong to another socket of the same service or an earlier retry that finished before the final error. You need **request/trace ID, instance/connection ID, stream ID, attempt index, timestamps, and per-hop 5-tuples**.

### 16.2. Four correlation key groups

| Key group | Includes | Common mistake |
| --- | --- | --- |
| Application | `trace_id`, `request_id`, span/attempt IDs | Treating one trace as one TCP flow |
| Workload | Pod UID, container/node, process, app version, zone | Inspecting current Pods instead of incident-time Pods |
| Network | L4 protocol, source IP:port, dest IP:port, IP family, capture hook, NAT translation | Treating pre-SNAT and post-SNAT tuples as unrelated flows |
| Time | UTC event window, clock offset, sampling/capture coverage | Matching packets solely by the same 1-second bucket |

For TLS/HTTP/3, `traceparent` lives inside the encrypted payload, so pcap alone will not show trace IDs. With full L7 proxies, TCP sequence numbers differ before and after the proxy; link them using proxy downstream/upstream connection IDs and request IDs rather than raw TCP sequence numbers.

### 16.3. Per-hop mapping table for one flow

~~~text
Trace ID: 4bf92f...  (example)
Request: POST /checkout, attempt=2
Source: app Pod UID x, IP 10.42.7.18
Destination logical: payments.example.test:443
Actual target: 203.0.113.40:443

Client socket:
  10.42.7.18:50822 -> local sidecar:15001 TCP (if interception)
Proxy upstream:
  10.30.0.12:58022 -> 203.0.113.40:443 TCP
Public SNAT:
  198.51.100.12:40110 -> 203.0.113.40:443 TCP

Need actual logs/conntrack to VERIFY these translations.
~~~

These tuples are illustrative only. Never assume sidecars always listen on port 15001 or that all egress traverses public NAT; verify actual CNI/mesh configuration and routes. **IPs and ephemeral source ports get reused**, so retain connection lifetimes and exact event times.

### 16.4. Span end time is not when the packet dropped

A `client HTTP` span might start when the caller waits 800 ms in a pool queue, spend 50 ms on TCP connect, wait 4 seconds on server processing, and time out at 5 seconds. A packet retransmission near the end does not prove packet loss caused the entire 5-second duration. Look for stage-level events: pool acquire, DNS, connect, TLS, request sent, headers/body bytes, and cancellation; if missing, record `UNKNOWN_INSIDE_CLIENT_SPAN`.

## 17. Two-sided packet captures: finding the first boundary that stops making progress

### 17.1. Choosing observation points

~~~mermaid
flowchart LR
    A["P1: app netns<br/>socket/inner packets"] --> B["P2: node / CNI<br/>policy, DNAT/SNAT"]
    B --> C["P3: proxy/NAT/underlay<br/>translated packets"]
    C --> D["P4: backend ingress<br/>TCP and app logs"]
~~~

Not every incident needs all four points. If source pcap already shows the TCP handshake completed and backend logs show a SQL lock, **there is no need to turn on broad WAN captures**. If the source sends SYN and the server never sees it, pick the nearest authorized intermediate checkpoint (CNI flow verdict, firewall/NAT metrics, proxy) to narrow where packets vanish.

### 17.2. Read-only Linux TCP state and route checks

~~~bash
# Run inside the exact authorized node/Pod network namespace
ss -s
ss -tani state syn-sent
ss -tani state established
ss -ti dst 203.0.113.40
ip route get 203.0.113.40
ip -s link show
~~~

`ss -ti` shows RTT/RTO/retransmissions and cwnd for the **socket**, not a specific HTTP request when multiplexed. `ss` is only a point-in-time snapshot; a 200 ms failure may be gone if you run the command afterward. With sidecars, the app socket and proxy upstream socket are two separate endpoints.

### 17.3. Scoped packet capture at source and destination

~~~bash
# Interface eth0 is an example only; verify the actual interface/netns
sudo tcpdump -ni eth0 -tttt -s 160 -c 200 \
  'tcp and host 203.0.113.40 and port 443'

# When suspecting path MTU or ICMP errors; filter does not require fixed router IPs
sudo tcpdump -ni eth0 -tttt -s 160 -c 100 \
  'icmp or icmp6'
~~~

**Study material—do not run blindly in production:** captures require authorization, host/port/time scoping, retention limits, and metadata scrubbing. TCP offloads like GSO/TSO/GRO can make captured segments appear larger than the wire MTU; `tcpdump -i any` may show duplicate frames across veth/tunnels. For UDP/QUIC, change the filter—do not look for TCP SYN/ACK.

### 17.4. Four packet patterns with distinct interpretations

| P1 source | P4 backend | Best explanation | Further checks |
| --- | --- | --- | --- |
| SYN sent, no SYN-ACK | No SYN received | Drop before server or wrong capture/tuple | CNI, route, NAT, ACL, clock |
| SYN sent, no SYN-ACK | SYN received, SYN-ACK sent | Return-path/ACL/NAT asymmetry | Paired reply capture / translated tuple |
| TCP established, request data ACKed | Request received, slow processing | Backend/app/DB queue | Server traces, SQL/CPU, proxy |
| TCP established, server sends response, client missing bytes | Response packets lost or window/proxy reset | Two-sided TCP seq/ACK, zero-window, RST sender |

**Absence of a packet in a capture is not automatic proof of a drop** unless filter, capture hook, time window, clock offset, capture drops, and connection reuse have been verified.

### 17.5. Compute counter deltas and per-instance rates correctly

A firewall showing `drops=100000` does not say whether those 100,000 drops happened during the incident or last week. Compute:

\[
\mathrm{dropRate}\approx \frac{C(t_2)-C(t_1)}{t_2-t_1}
\]

When counters reset or processes restart, negative deltas must be handled rather than interpreted as "negative drops." Host-wide counters may reflect unrelated traffic; filter by **dest/source/workload/protocol/port/hook** or compare with paired captures. **Port allocation failures** on a NAT resource must be mapped to the exact egress source, target, quota, and time window.

### 17.6. Avoid measurement overhead that alters the failure

Enabling full packet logging, TLS debug logging, flow mirroring, or packet capture on a high-throughput NIC can spike CPU/IO and cause packet loss; when measuring, always document **measurement overhead, dropped packets, and sample completeness**. Prefer existing sampled flow records and counters, increasing detail only **for short windows with an assigned owner**.

## 18. Tools and alternative data sources on Windows, Kubernetes, and cloud

### 18.1. Windows PowerShell

~~~powershell
# Read-only, on the exact Windows machine running the client/service
Get-NetTCPConnection -State SynSent |
  Select-Object LocalAddress, LocalPort, RemoteAddress, RemotePort, OwningProcess
Get-NetTCPConnection -State Established |
  Select-Object LocalAddress, LocalPort, RemoteAddress, RemotePort, OwningProcess
Get-NetRoute -AddressFamily IPv4 |
  Select-Object DestinationPrefix,NextHop,InterfaceIndex,RouteMetric
Resolve-DnsName payments.example.test
Test-NetConnection payments.example.test -Port 443 -InformationLevel Detailed

# Time sync status; read-only
w32tm /query /status
~~~

`Test-NetConnection` only checks TCP from **the test host's context**; it does not substitute for SSL/SNI/HTTP/2 or Pod source context. `pktmon` and ETW exist on certain Windows versions, but packet tracing can produce sensitive artifacts requiring OS-build-specific procedures, permissions, and an approved collection plan.

### 18.2. Kubernetes and source identity

~~~bash
# Read-only, substitute valid namespace/Pod names in an authorized cluster
kubectl config current-context
kubectl get pods -n shop -o wide
kubectl get svc -n shop payments -o wide
kubectl get endpointslice -n shop \
  -l kubernetes.io/service-name=payments -o wide
kubectl logs -n shop deploy/billing-api --since=20m --timestamps --tail=300
~~~

`kubectl logs deploy/...` may pick just a single Pod/replica depending on implementation rather than aggregating all 30 replicas; query the logging backend by Pod UID. Current `EndpointSlice` state is not evidence of endpoints at the time of a pre-rollout incident. `kubectl exec` and debug containers have separate RBAC; a fresh debug Pod often has a different source IP, NetworkPolicy posture, and mesh identity, so it may not represent the original failing Pod.

### 18.3. Cloud provider flow logs and managed NAT

Flow logs differ across AWS/Azure/GCP/CNI in aggregation intervals, sampling, action verbs, and resource IDs. For a 504, clarify:
- Which egress gateway did the app/proxy actually traverse?
- Which SNAT public IP and which destination hotspot were involved?
- Do allocation/drop counters belong to the exact NAT resource and window?
- Were packets dropped at the node/ENI/CNI before reaching the gateway?
- On which IP/port did the remote server receive SYNs/requests?
- An absent provider metric is **unknown**, not zero.

**ACCEPT** is a verdict at a hook, not HTTP success. Never take identically named metrics across cloud providers and assume identical definitions or quotas.

### 18.4. Document observation limitations

~~~text
Trace sampling and collector drops:
Log event time vs ingest time:
Proxy log coverage and request ID propagation:
Node/Pod UID and history:
TCP 5-tuple at capture point:
Time synchronization uncertainty:
Capture filter/snaplen/drops/offloads:
Cloud flow log aggregation:
Unobserved layers (managed VPN/NAT/service mesh):
Impact on measurement:
~~~

A credible RCA explicitly calls out **unobserved regions**. If remote logs are unavailable because a SaaS vendor will not share them, you cannot prove the exact packet loss hop; you can state "client connect failed" is verified and specify what vendor evidence is required.

## 19. From observation to safe canary/rollback

### 19.1. A canary must vary exposure while holding other factors comparable

Example testing the hypothesis "v2.8.2 opens more TCP connections than v2.8.1":

~~~text
Zone-b, same backend IP/port/protocol and load class:
  Canary group: 2 Pods v2.8.2 with fixed connection pooling
  Control group: 2 Pods v2.8.2 unchanged
Measure:
  new connections/s per logical request
  NAT port allocation error rate (if same egress resource scope)
  HTTP connect timeout rate / eligible request count
  response latency and 5xx rate
  retries and actual upstream destination
~~~

If canary and control use **two different NAT gateways**, or the canary receives less traffic or smaller payloads, the result is confounded. Compare group labels, source zone, request mix, traffic profile, concurrency, and backend assignments.

### 19.2. Change one variable; do not treat rollout/rollback as magic

Rolling back an app deployment usually changes **code, client libraries, process lifetimes, DNS caches, sockets, pools, and Pod placements** all at once. If errors disappear, the rollback **supports an association with the deployment package** but **does not isolate the single mechanism**. To verify, link stage-level metrics (such as new connection rate), packet data, version-specific behavior, or a controlled test isolating one variable.

### 19.3. "Rechallenging" carries risk and is not mandatory by default

Re-enabling a bad route, deploying a known bug, or intentionally dropping production packets to reproduce an outage creates user impact and security risk. You do not need to prove causality by recreating an outage if path/counter evidence already suffices. For regression checks, use staging/lab environments or a narrowly scoped, authorized canary with abort criteria—never attack or inject packet loss into systems you do not own.

### 19.4. Stop thresholds and rollback guardrails

A canary should have:
- Approval, owner, and a unique change ID;
- Expected mechanism: which measurements should change;
- Scope ≤ approved Pod/zone/request budget, with fixed routing/proxy;
- Abort conditions: 5xx, connect timeouts, p99 latency, retry fan-out, or CPU/NAT drops exceeding guardrails;
- Rollback plan accounting for in-flight TCP/TLS sessions or BGP convergence;
- Pre/post windows with sufficient samples and comparable load;
- Post-change verification including unaffected controls.

Do not expand a canary just because the first 3 requests return 200 when an intermittent bug has a 0.5% rate: **too small a sample will miss the failure**.

### 19.5. Interpreting canary results properly

**Canary healthy while control fails** under the same route, destination, and load strengthens the case for the change's effect—especially if the **mediator metric** shifts as predicted and return-path evidence agrees. However, if the canary happens to land on healthier backend instances, check for **selection bias**. **Both canary and control failing** may point to a shared root cause at the remote SaaS or ISP; it does not necessarily mean the local change has no effect.

## 20. Pre/post analysis and difference-in-differences as supporting tools

### 20.1. Why simple pre/post comparisons easily mislead

~~~text
Before deployment:
  traffic 2,000 req/s
  error 2.0%

After rollback:
  traffic 400 req/s
  error 0.2%
~~~

Recovery might be due to rollback, or it could be due to the **80% traffic drop**, backend recovery, or the remote vendor incident ending. Record traffic load, route cohort, source versions, and availability alongside it. A single time-series chart never proves a counterfactual.

### 20.2. Using two cohorts to reduce common time shocks

Simple calculation in **percentage points** comparing an affected group (T) and a control group (C):

| Period | T: zone-b error rate | C: zone-a error rate |
| --- | ---: | ---: |
| Before | 1% | 1% |
| After | 5% | 2% |

Change in T = +4 percentage points; change in C = +1 percentage point; difference-in-differences (DiD) calculation:

\[
\Delta_{\mathrm{DiD}} = (5-1)-(2-1) = 3\text{ percentage points}
\]

You can interpret this as **T experiencing a 3-percentage-point greater increase in errors than the control**, which **does not by itself prove the route change caused those 3 points**. Causal inference via DiD relies on assumptions (such as **parallel trends**, no spillover, and stable group composition); inspect pre/post trends, load, destinations, and policy differences. In networks sharing a NAT gateway or backend, the two groups can interfere with each other, invalidating DiD.

### 20.3. Pre/post order plus DiD still do not replace packet evidence

If DiD shows zone-b got worse, yet CNI counters/pcaps show TCP is healthy and DB lock waits spiked exclusively in zone-b, the root cause may be **server placement or data skew** rather than the WAN. **Technical-boundary evidence** is essential for picking the right remediation.

### 20.4. Correlation coefficient differs from causal effect

A high Pearson/Spearman coefficient between `retry_rate` and `tcp_errors` only measures co-movement across observed windows; it cannot distinguish:
- Retries causing TCP pressure;
- TCP failures driving retries;
- External load driving both;
- Log sampling introducing lag or aliasing.

When two series trend upward over time (**non-stationary**), they can exhibit spurious correlation even when unrelated. Never cite `r=0.95` as causal proof without flow, mechanism, and control verification.

### 20.5. Appropriate role of statistics

Statistics help **prioritize hypotheses, quantify blast radius, evaluate canary outcomes, and express uncertainty**. Pinpointing which component to fix still requires concrete technical data: actual DNS answers, routes, TLS alerts, TCP SYN/retransmissions, NAT mappings/drops, proxy request outcomes, and server execution records.

## 21. Decision tree: from "two similar graphs" to an accountable claim

~~~mermaid
flowchart TD
    A["Intermittent error spike near an event"] --> B["Fix UTC event-time, scope, denominator, route and version"]
    B --> C{"Event precedes failed operation within technical latency?"}
    C -->|No/unknown| D["Check ingestion lag, clock skew, alternate causes"]
    C -->|Yes| E["Write causal H1 and alternative H2"]
    E --> F{"Exposure distinguishes affected from controls?"}
    F -->|No| G["Stratify by zone/Pod/IP/route/payload/protocol"]
    F -->|Yes| H["Map trace -> actual source/target/socket/NAT hops"]
    G --> H
    H --> I{"Evidence at predicted failure boundary?"}
    I -->|No| J["Targeted logs/pcap/flow verdict; do not overclaim"]
    I -->|Yes| K["Attempt to falsify H1 using independent evidence"]
    D --> J
    J --> L["Confidence LIKELY/UNKNOWN; measure more"]
    K --> M{"Safe canary/control or historical replay evidence?"}
    M -->|Yes| N["Compare same path/load; verify mediator and user impact"]
    M -->|No| O["State verified scope and remaining uncertainty"]
    N --> P["RCA: verified scope / confidence / owner / rollback"]
    O --> P
    L --> P
~~~

### 21.1. Ten questions to answer before saying "caused by"

1. **Subject:** which requests failed, from which source Pod/host, to which destination, port, and protocol?
2. **Denominator:** is the rate over eligible requests, retries, connection attempts, or packets?
3. **Time:** how do event timestamp, log ingest timestamp, clock skew, and bucket interval differ?
4. **Exposure:** did the failed requests actually traverse the changed component?
5. **Control:** what happened for the same request class and load without that exposure?
6. **Mechanism:** through what exact technical pathway could the change produce the failure?
7. **First failure boundary:** across DNS/connect/TLS/request/read, where did progress first stall?
8. **Independent evidence:** do app traces, proxy/server logs, CNI/NAT counters, and two-sided packets agree?
9. **Falsification:** what observation, if found, would disprove the favored explanation?
10. **Remediation validation:** if making a change, what are the canary/rollback criteria and post-change verification metrics?

If an essential question cannot be answered yet, **do not fabricate evidence**. Document the missing data and confidence level, then collect targeted measurements.

### 21.2. Translating unsupported claims into accurate RCA statements

| Unsupported claim | Better statement |
| --- | --- |
| "The new deployment broke the network." | "Timeouts rose after deploy; cohort comparison and connection reuse/route evidence are still needed." |
| "BGP flap caused the 504s." | "BGP event occurred in the same window, but there is no proof failed HTTP requests traversed the changed path yet." |
| "NAT ran out of ports because connections increased." | "New connections/s increased; allocation-error counters and translated tuple mappings are still missing." |
| "Server span is empty, so packets were dropped." | "Server span is absent; need to verify sampling/log coverage and ingress TCP packets." |
| "Fixing the firewall eliminated the errors." | "Canary policy change allowed affected flows to succeed; control stayed stable and flow-deny counters dropped." |
| "Rollback fixed it 100%." | "Errors declined after rollback; traffic, routes, and backend state also changed, so causal attribution remains limited." |

## 22. Ten intermittent failure investigations: separating correlation from causal proof

### Case A — Deploy and HPA scale-up together: root cause is retry fan-out, not the version label

**Symptoms:** `checkout-v4` deployed at 10:05; HTTP 504s increased at 10:06; HPA scaled from 10→30 Pods at 10:06. Several dashboards auto-flagged the deployment as "likely cause."

**Data:** app spans showed v4 **immediately retried the remote API three times per request**, whereas v3 made one attempt (due to a changed retry policy). Control v3 requests in the same source zone to the same backend showed no spike in attempts. NAT allocation errors rose alongside new connections/s and 504s toward the hot remote destination. The backend was healthy for requests that arrived. A canary disabling the retry burst on two v4 Pods reduced new-connection rates and allocation errors under comparable load and request mix.

**Conclusion:** there is strong evidence for **version change → retry fan-out → egress NAT pressure → a subset of connect timeouts**, not merely "deploy at 10:05." **HPA scale-out was an amplifier** and likely a load consequence rather than the default root cause. Measure the exact port allocation model, local conntrack, and remote SaaS 429s to assess remaining errors. **Falsification:** identical new attempts/s between v3 and v4, or failed flows already having NAT mappings and SYN-ACKs.

### Case B — DNS record changed at the same time, but the failure was a DB lock

**Symptoms:** DNS CNAME updated at 09:00; HTTP 504s began at 09:02; many responders wanted to roll back DNS.

**Data:** failed requests used **reused TCP/TLS sockets** established before the DNS change; server request IDs appeared in logs and `pg_stat_activity` showed 4.8 s lock waits. TCP retransmissions were near zero; the HTTP gateway timeout was 5 s. The new DNS answer affected only new connects, whereas the failing cohort predominantly reused sockets.

**Conclusion:** **the DNS change is a temporal correlation and does not fit the mechanism of failed reused requests**. For the verified cohort, **DB lock wait** is the immediate cause. If any new connects also failed, investigate them separately instead of applying one RCA to all 504s.

### Case C — New v2 app fails only in zone-b due to identity-based network policy

**Symptoms:** errors spiked right after deploy, affecting only v2 Pods in zone-b with TCP connect timeouts.

**Data:** traces mapped source Pod UID and destination PodIP, and CNI flow verdicts showed DENY matching the exact policy identity, 5-tuple, and timestamp; source SYNs were transmitted while the backend received none. The v2 rollout created a new ServiceAccount in zone-b whose identity was not yet allowed by the policy; v2 in zone-a used a different policy and remained healthy.

**Conclusion:** there is strong evidence of **policy incompatibility caused by rollout changing workload identity**. Specify the exact policy rule and identity rather than saying "deploy broke the network." A canary applying the narrow allowance restored TCP SYN/SYN-ACK and app success on the same route. **Falsification:** failing flows showing ACCEPT verdicts and completed TCP handshakes.

### Case D — BGP failover coincides with 504s, but SYN-ACK returns on the wrong path

**Symptoms:** VPN BGP reconverged at 14:10; a branch site experienced intermittent DB/HTTPS loss starting at 14:11.

**Data:** branch source showed SYN retransmissions; remote server pcap captured incoming SYNs and sent SYN-ACKs, which the branch pcap never received. The WAN return route shifted through ISP2 where an ACL denied the translated source CIDR; reverse-path flow logs showed matching denies. Current post-recovery routes differed from incident-time routes.

**Conclusion:** **return-path routing/ACL after failover** caused TCP connect failures for the mapped flow scope, not merely "BGP flap." Policy/route changes require network-owner approval and a rollback plan, followed by bidirectional verification. **Falsification:** branch TCP handshakes succeeding while 504s originate from the HTTP backend.

### Case E — TLS cert rotation "delayed by 5 minutes" due to connection reuse

**Symptoms:** cert rotation ran at 12:00; SSL errors began on 10% of requests at 12:05, leading on-call engineers to rule out the certificate because it was not in the same minute.

**Data:** existing HTTP/2 connections kept serving traffic, while new TLS handshakes after pool recycling threw `SSLHandshakeException: hostname verification failed` for endpoint `api-new`; SNI and cert SAN mismatched. There were no SYN drops and TCP connects succeeded. The error rate applied to **new TLS handshake attempts**, not total requests.

**Conclusion:** cert/SNI mismatch provides a causal mechanism explaining the temporal lag; fix the mapping with approval and verify bidirectional reconnects. **Falsification:** TLS verifying cleanly and HTTP requests succeeding on errors attributed to TLS.

### Case F — TCP retransmission counter spikes, but not on the payment flow

**Symptoms:** HTTP 504s rose at 16:00 while node `TcpRetransSegs` also climbed. An engineer blamed NIC packet loss.

**Data:** captures of the payment flow showed no abnormal retransmissions; the node was running a backup job sending hundreds of megabytes over TCP on a different path with RTO spikes, while payment server traces revealed database lock waits. The node-level aggregate counter lacked per-service labels.

**Conclusion:** the generic retransmission metric was a **wrong-entity correlation**, not the network root cause for payment requests. Inspect per-socket 5-tuples and server locks. **Falsify** this if packet evidence on the payment flow itself shows significant ACK loss.

### Case G — Remote SaaS 429 triggers a retry storm that exhausts NAT

**Symptoms:** gateway 503/504s and connect timeouts rose together with NAT port allocation failures, prompting the team to add egress IPs.

**Data:** remote HTTP 429s began at 11:10 (L7 requests were reaching the SaaS). Client retries without jitter started at 11:10:02, boosting attempts/s by 12x, and NAT allocation failures started at 11:11. Some outbound connects failed before reaching server ingress. After a canary capped retries and added backoff, allocation errors and 504s dropped even with unchanged gateway IPs.

**Conclusion:** **SaaS rate limiting was the trigger**, **retry storm was the amplifier**, and **NAT allocation pressure was the immediate cause** for one subset of connect failures. Recommend retry budgets and idempotency fixes before adding capacity, while still verifying per-destination quotas. This is a multi-factor causal chain, not a single simplistic "root cause."

### Case H — IPsec path switch causes a PMTUD black hole, not HTTP 413

**Symptoms:** 10 MB uploads failed after SD-WAN failover; small requests to the same host succeeded, and errors appeared near a security policy update.

**Data:** failed TCP data segments retransmitted above a size threshold. Underlay MTU shrank after tunnel failover, and ESP/NAT-T overhead made outer DF packets too large; ICMP Fragmentation Needed Type 3 Code 4 messages were blocked on the return path to the VPN endpoint. The remote server never received the large payload; the HTTP app did not return 413 because the body never arrived.

**Conclusion:** **outer PMTUD feedback failure** is backed by packet-size, flow, and path evidence—not an "HTTP upload limit." Fix scoped PTB allowance or inner effective MTU (noting MSS clamping only helps TCP) with approval, and retest UDP/IPv6 if applicable. **Falsify** if the proxy explicitly returns HTTP 413 while TCP remains healthy.

### Case I — Rollback succeeds only because traffic drops at the same time

**Symptoms:** v3 deployed at 17:00; errors spiked at 17:05; rollback ran at 17:20; errors dropped near 0 at 17:22.

**Data:** traffic fell 80% as a flash sale ended at 17:19. Both v3 and v2 failed whenever concurrency exceeded 2,000; pre-17:20 v2 controls showed rising p99 under equivalent load, alongside near-saturated backend DB CPU and growing connection pool wait queues. Safe staging replay at matching load reproduced failures on both versions.

**Conclusion:** rollback coincided with recovery, but **evidence does not support v3 as the primary cause** of saturation. Investigate capacity, DB queues, and connection holding times instead. **Falsification:** v3 showing higher error rates than v2 under identical controlled traffic mix and path.

### Case J — Alert timestamp misleads ordering due to ingest delay

**Symptoms:** firewall DENY entries appeared on the dashboard at 09:07 while app errors were logged at 09:05, so the team argued "the firewall couldn't cause the errors because the deny came afterward."

**Data:** the true firewall event time was 09:04:58, but log batches reached the collector at 09:07; client SYNs at 09:05 hit DENY at the hook. Client node clock was +70 ms and firewall clock was -30 ms; timestamps were normalized accordingly. Paired source/capture data, CNI verdicts, and the route change confirmed the first-failure boundary.

**Conclusion:** **the firewall drop may well have preceded the app timeout**, even though dashboard ingestion occurred later. Track event-time and ingest-time separately along with clock uncertainty and flow mappings. **Falsify:** if the DENY event time occurred after the request already succeeded or fails to match the 5-tuple, do not attribute it.

### 22.1. Analyzing incidents with multiple mechanisms

A single incident can simultaneously involve HTTP 429/remote overload, NAT port exhaustion, and telemetry sampling gaps. Classify **trigger, mediator/amplifier, immediate failed stage, and user impact** per request subset. A **VERIFIED conclusion on one subset** does not automatically explain **100% of intermittent errors**.

## 23. Ten practice exercises with worked solutions

### Exercise 1 — True error rate when traffic surges

**Prompt:** 10:00–10:05 had 1,000 requests and 20 errors. 10:05–10:10 had 10,000 requests and 60 errors. An engineer remarks, "Errors tripled after the deploy, so the deploy caused a regression."

**Solution:**

\[
p_{\mathrm{before}}=20/1000=2\%,\quad
p_{\mathrm{after}}=60/10000=0.6\%
\]

Absolute errors rose, yet the **error rate dropped**. There is no evidence yet that the deploy caused errors because the denominator changed. Stratify by the same route/zone/payload, check server/packet logs, and determine why traffic spiked. If user-impact SLOs measure logical requests, use that denominator rather than outbound attempts.

### Exercise 2 — Coincident charts are not a mechanism

**Prompt:** Cloud NAT `active connections` and HTTP 504s both rise at 13:00; there are zero NAT port-allocation failures, and HTTP 504 proxy logs show backend SQL timeouts. Can we conclude NAT ran out of ports?

**Solution:** **No.** Rising active NAT connections may simply reflect higher load, while 504s stem from server waits. You lack `allocation failures` metrics, per-destination port/quota data, translated tuples, and SYN drop evidence. To falsify the backend hypothesis, you would need to show the backend never received the flow's requests or timeouts preceded server arrival; here SQL waits have stronger evidence. Do not add NAT IPs based solely on active connection counts.

### Exercise 3 — Fixing ordering when log ingestion lags

~~~text
Client event time: 10:05:20.000 UTC, connect starts
Client error log time: 10:05:23.050 UTC
Firewall packet event time: 10:05:20.015 UTC
Firewall log ingest time: 10:07:50 UTC
Collector dashboard visible: 10:07:51 UTC
~~~

**Question:** Did the firewall event happen before or after the client timeout? What data is still needed?

**Solution:** By event time, the firewall event happened **after connect started and before the timeout**. Ingestion at 10:07 is not packet time. You still need **clock offset, firewall rule/action, source/dest tuple, and capture interface and coverage** to confirm the firewall deny belonged to this exact request and caused the timeout. Do not claim an exact 15 ms one-way latency unless clocks are tightly synchronized.

### Exercise 4 — Distinguishing a DNS event from a reused TCP socket

~~~text
10:00 DNS record updated
10:03 application read timeout
Trace: reused HTTP/2 TCP socket opened at 09:40
Backend request ID found, SQL lock wait 5s
No new DNS query and no new TCP SYN for this request
~~~

**Solution:** For this mapped failed request, the DNS update is not a direct explanation for the read timeout; **server SQL lock** is the stronger hypothesis. Still inspect client caches and new connects for any other failing cohort rather than claiming "DNS could never be involved in the incident." Do not revert DNS merely because both fell within 3 minutes.

### Exercise 5 — Simpson's paradox in error rates

**Prompt:** Before: small requests 100 (1 error), large 900 (90 errors). After: small 900 (18 errors), large 100 (15 errors). Did the overall error rate drop or rise? What happened in each group?

**Solution:** Before \(91/1000=9.1\%\); after \(33/1000=3.3\%\): overall rate dropped. However, small rose \(1\%\to2\%\) and large rose \(10\%\to15\%\): **both subgroups worsened**. Concluding "the newer version is better" purely from the aggregate rate can be wrong due to the traffic mix shift. Keep route/payload strata separate when comparing deployments or fixes.

### Exercise 6 — TCP SYN/return path vs. BGP hypothesis

**Prompt:** After a BGP event, client traces show connect timeouts. Source pcap shows SYN retransmissions; server pcap shows incoming SYNs and outgoing SYN-ACKs; source never sees SYN-ACK. An engineer says the server "never received the request."

**Solution:** The HTTP handler never received a request because the TCP handshake never completed, yet the **server kernel did receive the SYN**. Suspect return-path routing, NAT, firewall, or asymmetry rather than backend HTTP; check two-sided tuple mapping, time sync, ACL/drop counters, and route changes. If the client had received full SYN-ACKs, you would pivot to TLS/HTTP. Do not blame a specific router solely from source-side loss.

### Exercise 7 — Separating a retry storm from the triggering cause

~~~text
11:10:00 SaaS starts HTTP 429
11:10:02 SDK retries same POST 5x with no jitter
11:10:07 new TCP connects/s increases 10x
11:10:15 NAT allocation failures > 0
11:10:20 connect timeouts rise
~~~

**Solution:** This represents a **causal chain hypothesis**: 429 trigger, unbounded retry amplifier, and NAT allocation pressure as the immediate cause for a group of new connections; verify with flow, counter, and remote evidence. Do not label NAT shortage the sole initial cause. Retrying `POST` may not be idempotent, so retry fixes require idempotency/budget contracts, jittered backoff, and canary rollout.

### Exercise 8 — What assumptions does difference-in-differences require?

**Prompt:** Before: zone-b 1% errors, zone-a 1%. After: zone-b 5%, zone-a 2%. Compute DiD and explain why you cannot automatically conclude "routing caused 3% errors."

**Solution:**

\[
(5-1)-(2-1) = 3\text{ percentage points}
\]

This measures zone-b's **excess change** relative to the control, not automatic causation. It requires parallel pre-trends, no spillover, and comparable group composition, traffic, and backends, plus packet/policy/route evidence for affected flows. If zone-b serves heavy requests while zone-a handles `healthz`, DiD is unreliable.

### Exercise 9 — Designing a safe canary to test source-port exhaustion

**Prompt:** After a client library upgrade, new connections/s spiked and connect timeouts appeared on one NAT destination. You want to test HTTP connection pooling tuning without altering cloud routes or blasting load at the SaaS.

**Solution:**

1. Select canary and control source Pods in the **same zone and egress NAT resource**, hitting the same remote IP:port, protocol, and request class; if impossible, note the confounder.
2. Capture baselines: logical requests, attempts/s, `new connections/s`, active pool size, NAT allocation failures, and connect timeout rate.
3. Have the canary **modify only reuse/pool behavior** with approval, keeping retries and traffic comparable.
4. Measure the predicted mediator: new connections per request drop, and NAT allocation errors drop for the matching resource and window.
5. Monitor user 5xx/p99, upstream 429s, node conntrack, FDs, and payload throughput.
6. Abort/rollback immediately if 5xx, latency, or resource guardrails trip.
7. If the canary looks good while the control hits different backend routing or load, downgrade confidence and re-investigate.

A single `curl 200` is insufficient for an intermittent bug under a 1% error rate.

### Exercise 10 — Writing a report when evidence is insufficient

**Prompt:** A 2% error spike lasted 10 minutes. Deployment happened at 09:00, router maintenance at 09:01, and client HTTP 504s at 09:02. There are no per-request traces, source pcaps, or gateway flow logs—only 5-minute aggregate counters. Leadership demands you "name the root cause."

**Model answer:**

> "**OBSERVED:** HTTP 504s increased during 09:02–09:12 UTC; a deployment and router maintenance occurred near that window. **UNKNOWN:** it is not yet known whether failing requests traversed the changed route, and proxy/server processing, NAT/conntrack, DNS/IP/certs, and sampling remain unverified. There is insufficient basis to attribute causation to either the deployment or the router. **Next steps:** verify UTC event vs. ingest timestamps; gather source/destination cohorts and route history, full exceptions/traces, proxy upstream errors, server logs, and source-side SYN/retrans/capture evidence; formulate H1 router return path and H2 backend delay with explicit falsification criteria. Only afterward propose an approved change or canary."

**Unacceptable:** "The router maintenance happened right before, so it definitely caused the 504s; disable the firewall and reset networking." That is **post hoc** reasoning coupled with a dangerous change.

### 23.1. Self-assessment rubric

A practice response is high quality when it:
- Computes accurate rates and denominators instead of comparing raw error counts;
- Separates event time from ingest and alert times;
- Chooses a control matching request class, source, route, and load—or calls out differences;
- States a concrete mechanism with falsifiable measurements;
- Uses appropriate data-plane evidence to establish the first-failure boundary;
- Reports calibrated confidence without turning unknown into verified;
- Defines scope while protecting production data and rollback safety.

## 24. Investigation worksheet and RCA templates: separating OBSERVED, EXPLAINED, and VERIFIED

### 24.1. Per-incident data collection worksheet

~~~text
INCIDENT ID / severity / owner / UTC time window:
User-visible symptom and error class:
Eligible logical request count, error count/rate:
Time series granularity, sampling, missing buckets:
Source app/service, version, Pod UID/VM/node/zone:
Request path/method/payload class, protocol/IP family:
Destination logical hostname and actual IP:port:
Proxy/sidecar/mesh/NAT route and per-hop identities:
Client TCP connection reused or new; attempt/stream ID:
Timeline event time vs log ingest/alert time:
Clock offset/uncertainty, time sync source:
Changes near incident (deploy/feature flag/route/SA/cert/DNS/HPA):
Which changed component was actually in failing flow path?
Baseline cohort and comparable control cohort:
Traffic rate, concurrency, retry rate, requests per connection:
DNS selected A/AAAA and cache/TTL evidence:
Effective source/return routes, BGP/route history:
Client pool acquisition, connect, TLS, response timings:
Client exception with full nested causes, request/trace IDs:
TCP SYN/SYN-ACK/ACK, retrans/RTO, RST and sender:
Source/server capture points, netns, filters, packet drops:
CNI/firewall flow verdicts and matched source/dest/port/time:
Conntrack count/max/insert failures and NAT allocation failures:
Original/translated tuple evidence and NAT resource ID:
TLS SNI/certificate/ALPN/mTLS alert:
HTTP/gRPC status, proxy upstream flags, retries:
Backend request arrival, processing/DB lock/wait events:
Request/response body bytes and stream completion:
H1 predicted mechanism, supporting/falsifying observations:
H2 predicted mechanism, supporting/falsifying observations:
Common cause/confounders/reverse causation considered:
Last confirmed successful boundary:
First confirmed failed/unknown boundary:
Immediate failure, trigger and amplifying factors:
Confidence OBSERVED/LIKELY/VERIFIED/UNKNOWN and exact scope:
Change proposed and evidence for target component:
Change owner/approver, canary cohort, stop conditions:
Rollback plan and possible state disruptions:
Before/after same-source/path/load, sample size and result:
Data sensitivity, access controls, redaction and retention:
Unresolved gaps, next action and owner:
~~~

### 24.2. Timeline table template with source quality

| Event time (UTC) | Ingest/alert time | Event | Source | Confidence |
| --- | --- | --- | --- | --- |
| 10:05:00.000 | 10:05:01 | Rollout v2.8.2 begins | Deployment audit | VERIFIED event, not yet causal |
| 10:05:35.000 | 10:05:38 | New TCP connect attempts rise | Client telemetry | OBSERVED, needs per-instance view |
| 10:05:40.000 | 10:06:20 | NAT port allocation errors rise | NAT metrics 1-min | LIKELY, sampled/aggregated |
| 10:05:41.050 | 10:05:41.120 | Client SYN with no SYN-ACK | Source pcap | VERIFIED at source |
| 10:05:44.000 | 10:05:45 | Connect timeout logged | App log | VERIFIED caller outcome |
| 10:06:00.000 | 10:06:20 | Control zone shows no new errors | Metrics | OBSERVED, source cohort matched |

**Do not turn the word "VERIFIED" on two individual rows into automatic verified causality**; you still need source/dest/translated tuple mapping and a mechanism linking to the failure boundary. Timelines help track gaps and overlaps.

### 24.3. Example scoped VERIFIED conclusion

> "Between 10:05 and 10:16 UTC, new TCP connections from `billing-api` v2.8.2 in zone-b to `203.0.113.40:443` surged after a retry policy change rolled out. App telemetry confirms each logical request generated more attempts than v2.8.1; the exact zone-b NAT egress resource recorded rising allocation failures alongside port pressure, source pcaps showed affected connects failing to reach the peer, and a remote-side capture (with verified coverage) lacked SYNs for those mapped attempts. A canary capping retry fan-out under the same route and load reduced new connects/s and allocation failures while the control continued failing. **Conclusion:** retry fan-out is the verified driver of NAT pressure and connect timeouts for **this subset of new connections from zone-b to this destination**. Remote HTTP 429s were also present and require a separate RCA for the initial trigger. Not all HTTP 504s across other zones are claimed to be NAT-related."

A strong conclusion separates **trigger (SaaS 429), amplifier (retries), failure boundary (NAT allocation), and user outcome (connect timeout/504)** while stating what cohorts remain uncovered.

### 24.4. Example LIKELY conclusion when remote capture is missing

> "HTTP connect timeouts spiked after a 12:20 UTC route failover in subnet branch-a. Source pcap shows SYN retransmissions, cloud route audit confirms a next-hop change, and CNI/firewall drop counters rose in the same window. Remote ingress captures and complete translated tuple mappings are unavailable; a **return-path/policy issue is a supported hypothesis**, though the exact dropping hop is not yet verified. Next steps: correlate firewall deny records by source/dest/port and capture at the remote side during an authorized reproduction window. Opening all ports is not recommended."

### 24.5. Example conclusion falsifying an appealing correlation

> "A DNS record changed at 09:00 and HTTP 504s increased at 09:02. However, failing requests used pre-existing reused TCP/TLS sockets; the backend received the exact request IDs, server traces showed ~4.8-second DB lock waits, and the proxy hit its 5-second deadline. For the **correlated request subset**, the DNS change does not explain the failing stage; **backend transaction lock wait** has a much stronger mechanism and evidence. Any new TCP connections outside this traced subset will be investigated separately if errors persist."

### 24.6. When remote evidence is inaccessible

If a SaaS partner provides no packet captures or logs, you can still state:
- VERIFIED **client-observed connect timeout** or client-received HTTP 429;
- LIKELY if local NAT allocation metrics/port pressure align with flow and time;
- UNKNOWN exact dropping router/hop without remote-side visibility;
- Clear next steps asking the vendor for traces by source public IP, timestamp, destination, and connection ID.

**Never fabricate server logs or claim the vendor received packets** simply because local flow logs show ACCEPT.

## 25. Safety checklist when remediating intermittent failures

### 25.1. Actions NOT to take simply because events "happened at the same time"

~~~text
Do not run without verified hypothesis and approved change:
- Disable firewall/NetworkPolicy/SG/NACL broadly
- Reset production routes/BGP peers or tear down VPN tunnels
- Flush conntrack / NAT mappings or restart every gateway
- Disable TLS certificate checks or mTLS
- Scale all Java connection pools to arbitrary max sizes
- Increase every TCP/read/request timeout to minutes
- Change DNS TTL to zero or flush all caches everywhere
- Disable IPv6 or QUIC fleet-wide to hide one path
- Turn on full-payload capture/logging on all production traffic
- Launch unbounded traffic generators at external SaaS or DB
- Restart all Pods before saving incident evidence
~~~

Such actions can disrupt healthy in-flight connections, destroy tracking state, introduce security risk, and make RCA impossible because **many variables changed simultaneously**.

### 25.2. Minimum rules for approved changes

1. **Object scope:** a specific NAT gateway/route, source namespace, TCP MSS rule, client pool, DNS cache lifecycle, or backend SQL query.
2. **Owner and approval:** who owns the business/network/security risk and whether testing is authorized.
3. **Baseline:** error rate, eligible traffic count, per-stage latency, connection attempts, and drops/counters for the same source/destination.
4. **Expected causal mediator:** fixing a rule must lower **DENY** on the exact flow; changing retry policy must reduce **new connection attempts**; fixing a backend lock must reduce DB waits.
5. **Canary and control:** matched load, route, protocol, and payload, with adequate samples and failure criteria.
6. **Abort threshold:** if 5xx/p99/user impact breaches guardrails, revert immediately per the approved playbook.
7. **Rollback side effects:** route/SA/cache/socket resets can break in-flight sessions; plan draining accordingly.
8. **Aftercare:** cross-check other flows, IPv4/IPv6, TCP/UDP, zones, and long-lived sessions.

### 25.3. Measuring before and after under matching conditions

~~~text
BEFORE:
  time window, source workload UID, version, zone:
  logical request rate and error rate, confidence/sample count:
  route, target actual IP:port, protocol, source/NAT IP:
  connection new/reused ratio, retries per request:
  stage metrics DNS/TCP/TLS/HTTP and proxy upstream:
  NAT/conntrack/CNI/firewall/capture evidence:
  backend processing and business outcome:

CHANGE:
  exact object/config and owner/approval:
  expected mediator metric and narrow target:
  canary cohort/control cohort and stop condition:
  incidental restart/route/DNS/backend placement effects:

AFTER:
  same source/dest/route/protocol/load/request class:
  user errors, attempts, connect/TLS/read failures:
  predicted mediator change and packet evidence:
  controls and unaffected services:
  remaining unknown/error groups and rollback decision:
~~~

A 0% post-change error rate is trustworthy only with enough samples under comparable conditions. Going from 10,000 requests before to 20 requests after gives no basis to claim "permanently fixed." When a change lowers retries at the expense of raising HTTP p99, evaluate user outcomes and availability rather than optimizing a single NAT counter.

### 25.4. Security hygiene for logs, traces, and pcaps

- Filter by route, instance, and time window; never log all payloads just to catch one flow.
- Redact Bearer tokens, cookies, HTTP query strings, SQL literals, user IDs, and sensitive IPs per policy.
- Keep records of capture hooks, permissions, time sync, dropped packets, and sampling.
- Never post raw pcaps, JFRs, or heap dumps into public channels; store them in access-controlled storage with retention limits.
- Perform read-only triage before enabling high-verbosity debug/trace logging or load tests that could impact production.
- Never trust client-supplied trace IDs as authentication tokens; they are spoofable correlation metadata.

## 26. Thirty misconceptions about correlation and causation in troubleshooting

| Misconception | Why it is wrong and what to measure |
| --- | --- |
| "Event A happened one minute before error B, so A caused B." | Temporal precedence is necessary, not sufficient; verify mechanism and confounders |
| "Two series have 0.98 correlation, so there must be causation." | Shared trends, common causes, or reverse direction create high correlation |
| "The alert fired after the failure, so it doesn't reflect failure data." | Alerts are downstream; evaluation and ingest delays differ from packet event time |
| "The firewall log hit the collector after the timeout, so it couldn't cause it." | Compare event time and clock offset, not ingest time |
| "Errors dropped after rollback, proving a code bug." | Rollback alters sockets, caches, routes, and load together |
| "Canary looked better, so the change is definitely right." | Check load, zone, backend, route, and selection bias |
| "Two identical dashboards count as two independent proofs." | Both may draw from the same upstream metrics/logs |
| "HTTP 504 during a BGP flap must be the router." | Need proof the exact flow used that route plus packet/return-path evidence |
| "DNS changed, so every open connection will fail." | Reused TCP/TLS sockets may not re-resolve |
| "One clean `dig` right now rules out a DNS incident." | Historical caches, TTLs, and answers may differ |
| "Hikari pool timeout proves DB TCP connects failed." | Callers may wait on leases due to SQL locks/leaks without issuing a SYN |
| "Read timed out proves packet loss." | Backend may not have sent bytes due to processing or queueing |
| "Total TCP retransmissions spiked, so this request lost packets." | Node-wide counters may belong to another flow |
| "No SYN in the trace window means a firewall blocked it." | HTTP/2/gRPC pooled sockets may have been reused |
| "One trace ID corresponds to one TCP socket." | Reuse, multiplexing, retries, and proxies create many-to-many mappings |
| "Missing server span means packets never reached the server." | Could be sampling, header propagation, exporter loss, or missing instrumentation |
| "Flow log ACCEPT means the backend returned HTTP 200." | Hook verdicts are not end-to-end delivery or application outcomes |
| "Total Cloud NAT connections over 65k guarantee port exhaustion." | Quotas per destination, source, NAT IP, and product have distinct semantics |
| "Lots of TCP `TIME_WAIT` proves NAT source-port exhaustion." | Local host TCP states differ from NAT mapping lifetimes |
| "HTTP 429 is always caused by a slow network." | A rate-limit response already reached L7; it can still trigger a retry storm |
| "gRPC `DEADLINE_EXCEEDED` is always a connect timeout." | Could be channel wait, stream queue, backend, transport, or overall deadline |
| "TCP established means TLS and HTTP are guaranteed healthy." | SNI, certs, proxies, and backends can still fail |
| "TLS handshake errors after cert rotation are always the cert." | Route, PMTU, proxy, or CPU issues can stall handshakes; check the alert |
| "Small pings OK means large HTTPS uploads OK." | PMTU/fragmentation and TCP/HTTP/TLS behave differently from small ICMP |
| "Zero errors in 10 requests means the intermittent bug is gone." | Sample size is far too small; check uncertainty, load, and time comparability |
| "Higher absolute errors prove worse reliability." | Denominators, rates, and request mix may have shifted |
| "Fleet p99 equals the mean of Pod p99s." | Quantiles do not average linearly; aggregate raw histograms properly |
| "No trace/log means no request occurred." | Sampling, retention, exporter, or instance scope gaps may omit it |
| "DiD of 3% proves the change added 3% errors." | Requires parallel trends, no spillover, comparable cohorts, and mechanism |
| "To prove causation, we must recreate the outage in prod." | Observational evidence and safe canaries can verify without harming users |
| "Lowering timeouts makes the system healthier." | Failing faster does not automatically improve user success, latency, or resource health |
| "Raising every timeout fixes intermittent failures." | Can hold threads and connections open longer, amplifying overload |
| "All errors in one incident share one root cause." | Triggers, amplifiers, network drops, and backend 503s can coexist |
| "Without knowing the exact router hop drop, we can't report anything." | Can report VERIFIED client failure, LIKELY boundary, and next needed evidence |
| "One HTTP 200 after a change is enough verification." | Must verify logical request class, source, route, adequate samples, load, and time |
| "Logs sharing the same timestamp belong to the same TCP flow." | Need 5-tuple/per-hop mappings, connection/attempt IDs, and clock quality |

### 26.1. Using phrasing that stays grounded in data

**Avoid:** "Caused by DNS," "caused by network," "caused by deploy," or "caused by NAT" when all you have are overlapping charts.

**Prefer:** "DNS update overlapped the window; client-selected IPs remain unknown," or "Source emitted SYN, server capture with verified coverage saw none, and a CNI DENY verdict matched the exact flow; the blocking boundary is verified."

If multiple hypotheses remain plausible, list them **in priority order alongside next measurements** rather than forcing a single tidy narrative in the ticket. Even after verifying root cause for one cohort, keep unexplained errors separate.

## 27. Summary and quick-reference sheet for your next on-call shift

### 27.1. Four questions to separate correlation from causation

1. **Same time?** Normalize UTC event-times, sampling, and bucket resolution to determine whether the association is real or a dashboard artifact.
2. **Same path?** Map exact source, destination, zone/version, DNS-selected IP, socket/attempt, and proxy/NAT tuples to prove the flow encountered the change.
3. **Same mechanism?** If H1 is true, TCP SYN/ACK, TLS alerts, backend waits, NAT allocations/drops, or HTTP errors **must exhibit the predicted signature**; hunt for falsifying data.
4. **Any alternative explanation?** Check matched controls, traffic/retries, routes, server state, and safe canaries. State confidence scoped strictly to verified cohorts.

### 27.2. Distinguishing trigger, amplifier, point of failure, and outcome

~~~mermaid
flowchart LR
    A["Trigger<br/>Remote HTTP 429"] --> B["Amplifier<br/>Aggressive retries"]
    B --> C["Resource pressure<br/>New TCP connections"]
    C --> D["Failure boundary<br/>NAT allocation errors"]
    D --> E["Outcome<br/>Connect timeout / HTTP 504"]
~~~

An RCA may span multiple layers. Changing retry policy reduces NAT errors while the SaaS rate limit remains; adding NAT capacity helps connects succeed while the retry storm still hammers the remote service. Choose remediations targeting the **cause and mechanism**, not just the final symptom.

### 27.3. Pocket cheat sheet for the incident bridge

~~~text
WHAT: exact error/symptom, source and destination, rate/denominator
WHEN: UTC event window and clock/ingest quality
WHO: affected and matched healthy cohorts
WHERE: DNS -> route -> TCP/UDP -> TLS -> HTTP/proxy -> backend
WHY H1: predicted mechanism and first failure boundary
WHY NOT H2: disconfirming evidence and remaining gaps
EVIDENCE: request/attempt/connection IDs, 5-tuple, logs/capture
CONFIDENCE: OBSERVED / CORRELATED / LIKELY / VERIFIED / UNKNOWN
ACTION: smallest safe change, owner/approval, canary/rollback
VERIFY: same source/path/protocol/load, sample count, mediator + user outcome
~~~

### 27.4. The core takeaway

**Temporal correlation is a signal telling you which questions to ask and where to measure—not a causal answer.** A credible cause must satisfy **exact request/flow alignment**, a plausible mechanism, independent network/application evidence, falsification of alternatives, and sound post-change verification. Whenever evidence falls short, the right conclusion is **scoped UNKNOWN or LIKELY**, paired with a safe, specific next measurement.

**Final principle:** before declaring "this event caused the intermittent network failure," ask: **"Which failing requests actually traversed the changed component, what packet/socket/proxy/backend event preceded the timeout, did the predicted causal chain appear, which hypotheses were falsified, and what control ruled out load shifts, timing lag, or a separate incident?"** Modify configuration only when boundary-matched data supports the answer; until then, keep measuring instead of guessing.
