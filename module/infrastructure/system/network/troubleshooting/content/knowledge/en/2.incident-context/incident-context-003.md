# Distinguishing Persistent, Intermittent, and Load-Dependent Failures

In network troubleshooting, the first question should not be "which service needs a restart?" but rather **what pattern do the errors follow, for whom, where, and when?** A connection failing on every attempt needs a different investigation path than one that drops packets occasionally; both differ from a system that stays healthy under light traffic yet times out as load rises. Identifying the failure pattern accurately helps pick measurements capable of testing hypotheses and avoids speculative configuration changes.

This lesson belongs to the **Incident Context** chapter of **NETWORK_TROUBLESHOOTING**. Its goal is to establish how symptoms are described and classified before tracing sequentially through DNS, IP addressing, routing, TCP, TLS, and HTTP. By the end, learners can:

- Distinguish **persistent**, **intermittent**, and **load-dependent** failures using timestamped data and explicit measurement conditions.
- Design repeated checks that capture error rate, latency, connection targets, load levels, and impact scope.
- Recognize valid signals at each layer while avoiding false conclusions from a single `ping`, `curl`, or HTTP status code.
- Propose how to isolate, verify the cause, and prove the incident is resolved.

## 1. Three Manifestation Patterns: Defined by Observation Conditions

A single failed request is **not enough** to classify the failure pattern. Before classifying, lock down or record at least: test source, target, protocol, IP version, access path, operation type, time window, and load at test time.

| Pattern | Observed behavior | Questions to ask | Initial testing direction |
| --- | --- | --- | --- |
| **Persistent** | Under the same conditions, most or all attempts in the measurement window fail; may fail steadily for **one user group** without being system-wide. | Do all requests from the same source / to the same target fail? Which change immediately preceded it? | Check DNS, addresses, routes, listening ports, ACL/firewall, certificates, and service config. |
| **Intermittent** | Successes and failures alternate, in bursts or periodically; the same action may return different results. | Do errors match one node, one path, IP rotation timing, failover events, or packet-loss intervals? | Repeat timestamped probes; compare nodes/IPs/regions/ISPs; correlate logs and infra events. |
| **Load-dependent** | Error rate or latency rises sharply when a load metric crosses a zone, returning to normal when load drops. | Which metric rises before errors: requests/s, concurrent connections, packets/s, queues, CPU, memory, bandwidth, or service limits? | Overlay load–error–latency graphs; check queues, connection limits, retransmissions, rate limits, resources, and upstream. |

**Key point:** these three labels describe *how the failure manifests*, not *root causes*. They are also not strictly mutually exclusive:

- A misconfigured DNS record can cause **persistent** failures for one network zone while appearing completely normal in another.
- One unhealthy member in a load balancer pool can make requests **intermittent** at low traffic; under high traffic when the balancer sends more requests to that member, the error rate may climb.
- **Load-dependent** errors often look like **intermittent** errors over time if traffic fluctuates. Only call it "load-dependent" when evidence correlates failures with load, ideally with controls under matching conditions.
- Strictly hourly periodic errors are not necessarily caused by load: certificate rotation, token regeneration, DNS rotation, cron jobs, or maintenance can produce a similar pattern.

Hypothetical example: over 10 minutes, host A calls `https://app.example.com/health` 60 times and all fail, while host B succeeds 60/60. For **host A and A's access path**, the incident is persistent; the report cannot state "the entire service is down." Scope is part of the definition.

## 2. Standardizing Measurements Before Labeling

### 2.1. Define the Failure Unit and Success Criteria

Agree on what "one attempt" means: one DNS query, one TCP handshake, one TLS session, one HTTP request, or one multi-API user transaction. Do not mix these units into a single error rate.

For an HTTP endpoint, you can define:

- **Success:** receiving the expected HTTP status/business result for that feature within the specified deadline. HTTP 200 is not necessarily a successful transaction if the returned body reports an error.
- **Transport error:** DNS resolution failure, TCP connection failure, TLS handshake failure, connection reset, or timeout.
- **HTTP/application error:** receiving HTTP 429, 502, 503, 504, other 5xx codes, or an invalid application response. Status 429 typically reflects rate limiting; 503 may come from a proxy or backend and does not by itself prove "network congestion."
- **Slow:** the request still completes but exceeds the latency threshold defined for the measurement. Separate "slow" from "failed" so degradation signals before timeouts occur are not lost.

Error rate over a time window is calculated as:

`error_rate = failed attempts / total valid attempts × 100%`

Always record both **numerator and denominator**. "50% errors" could be 1/2 attempts or 5,000/10,000 attempts; confidence and impact differ vastly. Report `p50`, `p95`, and `p99` for latency when sample count is sufficient; for windows with only a few requests, inspect individual requests and avoid treating percentiles as firm conclusions.

### 2.2. Record Measurement Conditions

A minimum record for each test run includes:

| Field | Illustrative example | Why it is needed |
| --- | --- | --- |
| Time and timezone | `2026-12-08T02:15:00Z` | Correlate multiple log sources and avoid timezone mismatch. |
| Source | Client in office A, ISP X network | Spot regional/ISP/VPN impact. |
| Target and action | `GET /health` to `app.example.com:443` | Avoid comparing requests for different operations. |
| Protocol and path | IPv4/IPv6, direct/via proxy, HTTP/1.1 or HTTP/2 | Distinguish different processing paths. |
| Actual target IP | IP returned by DNS and remote IP actually used | Detect DNS round-robin, dual-stack, failing nodes. |
| Result and failing phase | DNS/TCP/TLS/HTTP; error code; timeout; response code | Know whether failure occurred before or after connecting. |
| Phase timings | DNS, TCP connect, TLS, time to first byte, total | Isolate the prolonged phase. |
| Concurrent load level | RPS, open connections, CPU, queues, bandwidth | Test the hypothesis that failures occur only under increased load. |
| Correlation trace | Request ID, trace ID, processing node | Link client, load balancer, proxy, and server. |

Clocks must be synchronized with NTP, or host skews must be measured. Otherwise, a CPU spike can be mistakenly correlated with errors that happened earlier. Every measurement must record start and end times, sampling frequency, and sample count.

### 2.3. Choosing Measurement Windows and Sampling Frequency

- **Persistent failures:** run a consecutive batch of requests, then test from *another source* and via *another path* to determine scope.
- **Intermittent failures:** measure long enough to capture multiple failures, preserving individual timestamps; do not rely solely on 1-hour averages since a 30-second burst of errors can be masked.
- **Load-dependent failures:** observe during low load, rising load, and falling load. Use a window resolution matched to how fast load changes (e.g., 1-minute buckets for short spikes, or 5–10 second buckets if reliable data exists).

There is no universal attempt count or percentage threshold for every system. For rare failures, the observation window must be long enough; in production, balance probe frequency so you **do not generate additional load yourself**.

## 3. Repeatable Classification Process

### Step 1 — Lock Symptoms and Scope

Write down the observed statement: "Users in branch A accessing the login page hit timeouts since 09:10; branch B continues working." Distinguish affected users, specific endpoints, IPv4/IPv6, ISP, region, device, and proxy/VPN. Ask when it started, most recent changes, impact severity, and any verified temporary workaround.

### Step 2 — Collect the Event Sequence

Gather timestamped success/failure history alongside traffic, open connections, resources, edge/load balancer/backend logs, deployment events, DNS/certificate changes, autoscaling, and alerts. Use the **same timezone**; prefer per-request data or buckets small enough not to hide error bursts.

### Step 3 — Establish Controls

Keep the operation fixed, then vary **one factor at a time**: source network, DNS resolver, IPv4/IPv6, destination IP, backend node, time, concurrency, or request type. A test saying "works from my laptop" does not refute an incident in the data center or on user devices. If the system has multiple IPs, record the IP actually connected on each attempt.

### Step 4 — Apply a Provisional Label with Confidence

You can apply the following decision tree:

~~~mermaid
flowchart TD
    A["Collect multiple tests under the same conditions"] --> B{"Do all or nearly all attempts fail?"}
    B -- "Yes" --> C["Persistent within the measured scope"]
    B -- "No" --> D{"Do failures appear intermittently / in bursts?"}
    D -- "Yes" --> E["Intermittent"]
    D -- "No" --> F["Insufficient samples or criteria need redefinition"]
    C --> G["Compare source, path, IP, and failing layer"]
    E --> H{"Are error rate/latency clearly tied to load level?"}
    H -- "Yes" --> I["Add load-dependent label"]
    H -- "Unclear" --> J["Measure more load, periodicity, nodes, and changes"]
    I --> K["Check limits, queues, and resources"]
~~~

The initial label must carry a qualifying statement, such as: **"Intermittent, 18/240 requests timed out over 20 minutes from network A, over IPv6 only, load steady; no evidence of load dependency yet."** This is a verifiable description, far better than "the network works sometimes and fails sometimes."

### Step 5 — Identify the First Failing Layer

Follow the chain **DNS → IP/route → TCP → TLS → HTTP → server-side dependencies**. You do not need to inspect every layer if data already pinpoints the failure. For instance, without a valid DNS answer you cannot blame TCP; if TLS completes and the server returns 503, inspect proxy/backend logs before assuming a broken network link.

### Step 6 — Validate Hypotheses and Monitor After Fixing

A good hypothesis predicts the outcome of a test: "If one IP in the DNS pool is unhealthy, forcing requests to that IP will reproduce the error, while the remaining IPs still succeed." Change configuration only after having evidence and a rollback plan. After fixing, repeat the measurement under **identical conditions**, and observe across the duration/cycle that previously failed; for load-dependent failures, verify at an equivalent load level.

## 4. Measurement Toolkit by Incident Pattern

Examples use the documentation domain `app.example.com`; replace it with a hostname and endpoint you are authorized to test. The syntax below is primarily for Linux/macOS Bash; on Windows, invoke `curl.exe` to avoid older PowerShell's `curl` alias, and use `Resolve-DnsName` and `Test-NetConnection` where appropriate. Rate-limit probes and avoid logging tokens or personal data.

### 4.1. Recording DNS, TCP, TLS, TTFB, and Total Time

~~~bash
curl --retry 0 -sS --connect-timeout 3 --max-time 10 \
  -o /dev/null \
  -w 'http=%{http_code} remote=%{remote_ip} dns=%{time_namelookup}s tcp=%{time_connect}s tls=%{time_appconnect}s ttfb=%{time_starttransfer}s total=%{time_total}s\n' \
  https://app.example.com/health
~~~

Field meanings:

- `time_namelookup`: timestamp when name resolution completes; if cached or using an IP directly, this can be near 0.
- `time_connect`: elapsed time from request start until TCP connection completes; **not** standalone TCP handshake duration. To estimate the TCP portion after DNS, take `time_connect - time_namelookup` when the milestones are valid.
- `time_appconnect`: timestamp when TLS handshake completes, from request start; estimate the TLS portion as `time_appconnect - time_connect`. If failure occurs before TLS, this may be 0.
- `time_starttransfer`: timestamp when the first response byte arrives; subtract `time_appconnect` (for HTTPS) to estimate wait/transit after TLS, though do not attribute all of this time solely to the server.
- `time_total`: total duration of the call. `http=000` typically means no complete HTTP response was received; you must read the **exit code and stderr error** to tell DNS, TCP, TLS, or timeout apart.

The milestones are **cumulative**; do not add them together. HTTP/2 multiplexing, proxies, caching, connection reuse, or wait intervals can alter interpretation. When deeper investigation is needed, use two-sided traces/logs and authorized packet captures.

### 4.2. Separating Persistent from Intermittent with Timestamped Repeated Probes

~~~bash
for i in $(seq 1 36); do
  printf '%s' "$(date -u +%FT%TZ)"
  curl --retry 0 -sS --connect-timeout 3 --max-time 10 \
    -o /dev/null \
    -w ' http=%{http_code} remote=%{remote_ip} total=%{time_total}s' \
    https://app.example.com/health
  printf ' exit=%s\n' "$?"
  sleep 5
done
~~~

This snippet runs up to 36 attempts, spaced by at least 5 seconds after each completes; this is **not** an exact 5-second fixed schedule because a call may take up to 10 seconds. `exit=0` only indicates cURL completed the protocol exchange, **not that HTTP 2xx was returned**; check the HTTP code and business response. `--retry 0` prevents automatic retries from hiding intermittent failures. If the app/client retries at another layer, record both first-attempt and post-retry results.

When reading the probe log, ask:

1. Are errors consecutive or spread out? Is there a 5-minute or 1-hour cycle, or do they occur only during failover?
2. Do all failing attempts hit the same `remote_ip`, hostname, AZ, IP version, or node?
3. Do failing attempts stop at one phase (DNS/TCP/TLS/HTTP) or across different phases?
4. Was there a spike in requests/s, new connections/s, queues, CPU, or bandwidth right before the error timestamps?

Measurements from a single source cannot justify system-wide scope. Run probes from at least one control source when feasible.

### 4.3. Separating DNS from Target IP

~~~bash
dig +time=2 +tries=1 app.example.com A
dig +time=2 +tries=1 app.example.com AAAA
dig +time=2 +tries=1 @1.1.1.1 app.example.com A
curl -4 -sS -o /dev/null -w 'ipv4 http=%{http_code} peer=%{remote_ip}\n' https://app.example.com/health
curl -6 -sS -o /dev/null -w 'ipv6 http=%{http_code} peer=%{remote_ip}\n' https://app.example.com/health
~~~

Only use `@1.1.1.1` as a control resolver if network policy permits; DNS results from a public resolver may **legitimately differ** from internal DNS or geo-routing. `-6` failing because the local host has no IPv6 does not prove the server's IPv6 is broken. If a hostname load-balances across multiple IPs, use the recorded actual IPs to compare each target individually.

~~~bash
# 203.0.113.10 is only an example IP from the documentation range.
# Replace with the real IP of an endpoint authorized for testing.
curl --resolve app.example.com:443:203.0.113.10 \
  --connect-timeout 3 --max-time 10 -v \
  https://app.example.com/health
~~~

`--resolve` forces cURL to connect to the specified IP while keeping the URL's hostname for the Host header/SNI over HTTPS; this lets you compare IPs serving the same hostname. This test can be affected by proxies or special routing, so the actual path must be noted. Never disable TLS verification with `-k` just to make requests "succeed," as it hides an entire class of critical failures.

### 4.4. Separating Routing, TCP, TLS, and HTTP Failures

~~~bash
# Check whether the TCP port can establish a connection.
nc -vz -w 3 app.example.com 443

# Check the TLS handshake with the right SNI.
openssl s_client -connect app.example.com:443 \
  -servername app.example.com -brief </dev/null

# Inspect the route to the resolved IP (Linux).
ip route get 203.0.113.10

# Capture socket summary and TCP states on a Linux host.
ss -s
~~~

Notes:

- `ping` uses ICMP; blocked or deprioritized ICMP can cause pings to time out even while HTTPS works normally. A successful ping also **does not** prove port 443 or the application is healthy.
- `traceroute`/`mtr` show hops replying to probes, but intermediate hops not replying or rate-limiting probes do not prove end-to-end packet loss. Interpret alongside destination probes and two-sided logs.
- `nc` establishing TCP does not verify TLS or HTTP. `openssl s_client` completing a handshake also does not prove the API returns valid results.
- `ss -s` is a point-in-time snapshot of one host; spotting socket exhaustion, retransmissions, or growing backlogs requires viewing **changes over time** and metrics on the actual host/container.
- If capturing packets with `tcpdump`/Wireshark, obtain approval per operational procedures; restrict interface/filter, duration, and protect sensitive data. Distinguish retransmitted SYNs, RSTs, TLS alerts, and HTTP responses from real traces; TCP retransmissions can be a symptom of overload or packet loss and do not pinpoint the faulty device by themselves.

## 5. Layer-by-Layer Signals: Patterns and Verification

| Layer | Persistent — example hypotheses | Intermittent — example hypotheses | Load-dependent — example hypotheses | Evidence to look for |
| --- | --- | --- | --- | --- |
| **DNS** | Wrong/missing record, internal resolver unreachable. | Different caches/TTLs, one failing resolver, unsynced DNS updates. | Resolver hits query limit, drops/times out as QPS increases. | `rcode` (NXDOMAIN, SERVFAIL), response time, resolver, answers/TTL over time; compare against direct IP connections. |
| **IP/routing** | Wrong route/ACL, no path to destination subnet. | Route flap, HA device failover, faulty ECMP branch. | Interface drops, forwarding device congested or state-table limit reached. | Routes/next hops, interface counters, BGP/OSPF changes, end-to-end loss, and timestamped device logs. |
| **TCP** | Port not listening, firewall rejecting, SYN never reaches target. | One node resets, path-dependent retransmissions, unstable NAT mappings. | SYN backlog, connection tracking, file descriptor/ephemeral port limits, rising retransmissions. | SYN/SYN-ACK/RST, socket states, counters, and limits on involved hosts. |
| **TLS** | Expired/wrong-hostname cert, incompatible version or cipher. | Backends hold different certs, unsynced cert rotation, node-specific handshake resets. | Overloaded TLS termination, high connection churn increasing handshake latency. | TLS alerts, cert/chain per IP, SNI, TLS version, handshake latency, CPU, and TLS termination logs. |
| **HTTP/proxy** | Wrong routing or auth rule for a specific endpoint. | One failing upstream, unstable keep-alive, errors on one subset of requests. | 429/503/504, request queues, upstream timeouts, concurrency or rate limits. | Status and status originator, upstream timing, request ID, error logs, queue depth, and limit config. |
| **Backend/dependencies** | Database/internal endpoint down. | Sporadic connection pool errors, unhealthy app node. | Pool exhaustion, slow threads/event loops, rising DB query latency. | Distributed traces, saturation, connection pools, threads, DB, queues, and dependency logs. |

This table lists **testable hypotheses**, not a one-to-one mapping from symptom to cause. For example, an HTTP 504 might happen because upstream took too long, upstream never answered on the network, or the proxy timeout was set too short; proxy logs, upstream traces, and TCP state are required to tell them apart.

## 6. When Can You Conclude "Load-Dependent Only"?

Peak-hour correlation alone is not enough. You must identify **meaningful load variables** and event ordering:

- **Throughput:** requests/s, transactions/s, packets/s, bytes/s. Bandwidth load is not equivalent to request count; many small requests can fill connection tables long before Mbps capacity is saturated.
- **Concurrency:** in-flight requests, concurrent connections, TLS handshakes/s. Two systems at the same RPS but different processing times will have different concurrency.
- **Saturation and queues:** CPU, memory pressure, thread/worker pools, queues, SYN backlog, conntrack, file descriptors, NAT limits, DNS query limits, DB pools, rate-limit counters.
- **Outcomes:** error rate, timeouts, HTTP 429/503/504, TCP resets/retransmits, p95/p99 latency, SLO burn rate.

Suppose an endpoint yields the following metrics under identical configuration and request type:

| Observed traffic | In-flight requests | p95 latency | Errors / 1,000 requests | Notes |
| --- | ---: | ---: | ---: | --- |
| 40 req/s | 15 | 90 ms | 1 | Normal zone in this hypothetical sample. |
| 100 req/s | 55 | 170 ms | 3 | Latency rises without an error spike yet. |
| 180 req/s | 200 | 1,400 ms | 85 | Queues grow, timeouts appear frequently. |
| 50 req/s post-peak | 17 | 100 ms | 2 | Recovers as load drops. |

This **supports** a load-dependent hypothesis, but does not yet reveal whether the bottleneck is network or application. You must inspect queue depths, pool limits, interface drops, TCP retransmissions, and downstream traces concurrently. Watch causality: if the backend slows down first, rising concurrency can be a **consequence** of latency rather than the initial trigger. If error rates started climbing after a deployment coincided with peak hour, software changes must also be examined.

### Controlled Load Testing

Prefer observing **live traffic** and production telemetry first. Only generate active load in test environments or approved maintenance windows, with safety limits and designated owners. Staging k6 example:

~~~javascript
import http from 'k6/http';
import { check, sleep } from 'k6';

export const options = {
  stages: [
    { duration: '1m', target: 5 },
    { duration: '2m', target: 20 },
    { duration: '1m', target: 0 },
  ],
  thresholds: {
    http_req_failed: ['rate<0.01'],
    http_req_duration: ['p(95)<500'],
  },
};

export default function () {
  const response = http.get('https://staging.example.com/health');
  check(response, { 'HTTP 200': (r) => r.status === 200 });
  sleep(1);
}
~~~

This is an illustrative example, not a mandatory SLO: the `<1%` error threshold and `p95 <500 ms` must be replaced with real targets. VU (*virtual user*) count **is not synonymous with RPS**; record achieved throughput, response-time distribution, connection counts, and actual saturation. Ramp load in steps, record measurements at each step, and ramp down to 0 at any danger sign. A test hitting only `/health` does not reflect business workflow load; pick representative requests and safe test data.

When possible, verify after load drops: do errors disappear, or is there recovery lag or lingering pool exhaustion? After fixing, reproduce the load level that previously triggered failures to confirm the result rather than testing only while idle.

## 7. Three Practical Scenarios

### Scenario A — Persistent Failure from One Network

**Symptoms:** staff at branch A cannot reach `portal.example.com` for 20 minutes, while users on mobile data can. Probes at A fail 40/40; probes over mobile succeed 40/40. Operators have changed no configurations yet.

**How to isolate:**

1. Check DNS from both networks, recording rcode, resolver, and returned IP. If A returns NXDOMAIN while mobile returns a valid record, the failure stops at A's name resolution step.
2. Compare internal DNS and authoritative DNS zones per access permissions; check whether A uses split-horizon DNS or a special resolver proxy.
3. If both resolve correctly, test TCP 443/TLS from both sources and compare firewall/routing rules. Do not guess "DNS is broken" merely because a webpage will not open.

**Example conclusive evidence:** the internal resolver at A returns NXDOMAIN for the hostname due to a missing internal record; querying the same hostname through an approved backup resolver yields a valid result. Once the proper record is added and negative cache expires/is cleared per procedure, probes at A succeed. The report concludes **persistent failure scoped to branch A**, specifically caused by internal DNS configuration; do not label this a system-wide outage.

### Scenario B — Intermittent Timeouts from One Node Behind a Load Balancer

**Symptoms:** from the same test host, 120 requests over 10 minutes yield 17 timeouts and 103 successes. Load and average CPU are steady. Two backends, A and B, are load-balanced.

**How to isolate:**

1. Record timestamp, request ID, and upstream IP/node per attempt in load balancer logs; do not inspect only the final status if the client retries.
2. Compare error rates by node. Suppose 17/50 requests to B fail while 0/70 to A fail.
3. Check health checks, socket states, network errors, and B's logs at those exact timestamps. If possible and permitted, test direct routing to A and B separately with appropriate hostname/SNI.
4. Use packet captures or TCP counters on B and the load balancer to see whether timeouts occur before TCP, during TLS, or during backend processing.

**Provisional evidence-backed conclusion:** failure is **intermittent by request distribution** and **concentrated on B**. Find events on B before choosing a fix. Temporarily draining B from the pool may restore service per procedure, but B's root failure (e.g., backlog, firewall, or hung application) still requires investigation. Do not conclude "network issue" from timeouts alone.

### Scenario C — Fails Only at Peak Hours, HTTP 503 Spikes

**Symptoms:** after 18:00, RPS climbs from 40 to 180; p95 rises from 90 ms to 1.4 seconds; 503 errors increase. When RPS falls, metrics return to normal. Some users see timeouts while others receive 503.

**How to isolate:**

1. Distinguish whether 503 is generated by the gateway or returned directly by the backend via upstream status and error logs.
2. Measure request queues, active upstream connections, worker pools, CPU, memory, DB pools, retransmissions, and interface drops on the same timeline.
3. Suppose the gateway logs `upstream timed out`; traces show the backend waiting on the DB pool, which reached saturation before p95 climbed, while TCP retransmissions/interface drops barely changed.
4. Inspect changes near the start time; re-measure once pool/performance is addressed and traffic returns to the ~180 req/s range.

**Example conclusion:** **load-dependent** incident, with the illustrated bottleneck at the DB connection pool slowing upstream and causing the gateway to return 503/504. This is not evidence of congested network gear; the HTTP manifestation layer can differ from the causal layer. If instead interface drops and retransmissions rose simultaneously, shift focus to the corresponding network link and devices.

## 8. Common Misconceptions That Misclassify Failures

| Hasty claim | Why it lacks sufficient basis | How to fix |
| --- | --- | --- |
| "Ping drops packets so the web fails due to network." | ICMP may be blocked/rate-limited; ICMP and HTTPS paths do not reflect identical behavior. | Measure TCP/TLS/HTTP end-to-end alongside counters and logs. |
| "One successful access means the error is gone." | Intermittent failures may be rare, periodic, or confined to one node. | Repeat probes long enough; group by node and source. |
| "It happened at peak hour so it must be overload." | Peak hour can coincide with deploys, crons, DNS TTLs, or token refreshes. | Correlate load with errors, inspect event ordering, and use controls. |
| "HTTP 500/503 is a link failure." | 5xx belongs to HTTP and may originate from proxy, app, or downstream dependencies. | Correlate request ID, upstream status, traces, and TCP metrics. |
| "Error rate is only 0.1%, negligible." | Very high request volume can affect many users; errors may concentrate on a small subgroup. | Report absolute counts, breakdowns, SLOs, and real impact. |
| "cURL exited 0 so there must be no error." | By default cURL can exit 0 even on HTTP 4xx/5xx. | Inspect `http_code`, response body, and business criteria; use `--fail-with-body` when supported and appropriate. |
| "Adding more retries will fix it." | Retries mask symptoms and amplify load on a degraded backend. | Measure initial vs post-retry errors; use proper backoff/jitter in client design and fix root cause. |
| "High p95 means slow network." | TTFB includes server/upstream processing; p95 on small samples misleads easily. | Split phases, inspect server traces, and collect enough samples. |

Another critical point is **partitioned failures**: system-wide green traffic can hide a broken IPv6 user group, ISP, region, or API route. Dashboards need breakdowns by source, path, node, endpoint, and status within permitted data-collection boundaries.

## 9. Quick Diagnostic Log Template

Use this template in tickets/on-call handoffs so others can continue investigating without re-guessing:

~~~text
INCIDENT: [ID / description of user behavior]
STARTED: [timestamp + timezone]     STATUS: [ongoing / resolved]
SCOPE: [source, region, ISP, IPv4/IPv6, service, endpoint, user group]
REPRODUCTION CONDITIONS: [client, path, action, timeout, count, and frequency]
METRICS: [x/y failed requests, p50/p95/p99 latency, error codes, window]
CONCURRENT LOAD: [RPS, concurrency, network throughput, saturation, queue]
FAILING PHASE: [DNS / route / TCP / TLS / HTTP / backend / undetermined]
TRACES: [request ID, logs, destination IP, upstream, trace, and aligned timestamps]
PROVISIONAL CLASSIFICATION: [persistent / intermittent / load-dependent; scope and confidence]
HYPOTHESIS 1: [testable prediction]
CONTROL EXPERIMENT: [what is kept fixed, what changes, expected outcome]
CHANGE / ROLLBACK: [actions taken, approver, reversibility]
VERIFICATION: [before–after re-measurement, matching duration and load]
OPEN ITEMS: [unproven causes, missing data, owner]
~~~

Declare "resolved" only when:

1. The previously failing test now passes with the same source, endpoint, IP version, and appropriate conditions.
2. Error rates, latency, and logs have returned to expected ranges; related alerts do not recur over a meaningful observation window.
3. The originally affected user group—not just the tester—has been verified. For periodic issues, observe across that period; for load-dependent issues, verify at the load level that previously triggered failures.
4. Evidence explains the link between the change and the outcome; if root cause is still unproven, record it as **service restored, root cause under investigation**.

## 10. Self-Check Exercises

**Exercise 1.** A company reports 100% of users in office X hit timeouts calling an API, while mobile users succeed. How do you classify this, and what are the first three measurements?

*Suggested answer:* Provisionally classify as **persistent within office X**. Record DNS answers/resolvers on both networks; test TCP/TLS connectivity to the same hostname and IP; compare routes, proxy/VPN, and source-based firewall rules. Do not extrapolate to the entire service.

**Exercise 2.** Over 10 minutes there are 200 requests and 20 errors. Errors cluster on one IP out of three returned by DNS, and load did not increase. What should this be called and where do you check next?

*Suggested answer:* **Intermittent by IP distribution**, with no evidence of load dependency. Correlate actual IPs, request IDs, and logs for the corresponding node; test each IP individually using the same hostname/SNI; inspect health checks and TCP/TLS/application status on the failing node.

**Exercise 3.** HTTP 504 errors rise after requests/s triple, while network devices show no interface drops and TCP retransmissions do not rise. What conclusion is justified?

*Suggested answer:* Evidence of **load dependency**, but insufficient to blame bandwidth or network hardware. Inspect gateway upstream timing, backend queues, thread pools, and downstream dependencies; compare when saturation started against when 504s started.

**Exercise 4.** After a config change, an engineer calls the API 3 times, all succeed, and closes an incident described as "intermittent once every 20 minutes." What step is missing?

*Suggested answer:* Insufficient observation window and control measurement. Probes/logs must span multiple 20-minute cycles under the affected user group and conditions before confirming resolution.

The core discipline in troubleshooting is always being able to write one testable sentence: **"During window T, from source S to target D, under load L, X/Y attempts failed at phase P; errors did/did not align with change C."** This statement guides the entire diagnostic flow from symptom to evidence and verification.
