# Testing Rate Limits and Flood Protection

In the **SECURITY_NETWORK_SECURITY** module, defensive layers such as firewalls, VPNs, IDS/IPS, network segmentation, DNS protection, and cloud infrastructure must be **tested under abnormal load**. Even well-authenticated systems can suffer outages if connection creation rates, query rates, or resource consumption go unchecked. Conversely, overly aggressive thresholds block legitimate users during traffic peaks.

This lesson, **“Testing Rate Limits and Flood Protection,”** belongs to the *Network Security Testing and Verification* chapter and guides planning, executing, and evaluating **controlled** load checks to verify excess-traffic rejection while preserving quality for legitimate requests. Exercises run in lab/staging environments or owner-approved systems with predefined bounds on time, rate, connection counts, and stop conditions.

## 1. Learning Outcomes

After this lesson, learners can:

1. Distinguish rate limiting, connection limiting, traffic shaping, flood detection, and DDoS resilience.
2. Explain **RPS/QPS, CPS, PPS, bps, concurrency**, bursts, and identity/address scoping.
3. Compare fixed window, sliding window, token bucket, and leaky bucket behaviors.
4. Design bounded over-threshold, burst, sustained-load, connection-cap, and multi-principal tests safely.
5. Evaluate firewall/WAF/API gateway/IDS/IPS, VPN, DNS, and anti-flood mechanisms across layers.
6. Interpret HTTP 429, 5xx, p95/p99 latency, CPU, memory, queues, conntrack, and false rejection of legitimate requests.
7. Identify blind spots from NAT, reverse proxies, IPv6, CDNs, multi-node deployments, and client retries.
8. Write reproducible test reports stating observation limits and remediation recommendations.

## 2. Defining Mechanisms and Load Types to Distinguish

### 2.1. What Is Rate Limiting?

**Rate limiting** caps how often an action may occur within a time interval. For example, an admin API may cap requests per account, SSH/VPN may throttle failed auth attempts, a DNS resolver may limit queries per source, or a firewall may cap new session rates.

Limits may be keyed by:

- IP address, subnet, tenant, user, API key, session, or authenticated device.
- API route, operation cost (read vs. write), port, or protocol.
- Scope: global, regional, per-node, per-user, or multi-dimensional combinations.
- Priority tiers: standard users, automation, internal services, and emergency paths.

**Rate limiting is not authentication.** An allowlisted IP can still be compromised and send excessive traffic. Conversely, one public IP behind NAT may represent hundreds of legitimate users; harsh per-IP blocking causes *collateral damage*.

### 2.2. Floods and DoS/DDoS

A *flood* is a surge in traffic or operations threatening to exhaust bandwidth, connection state tables, queues, CPU, memory, or backend application resources. Not all spikes are attacks: product launches, promotions, buggy sync jobs, or retry loops can also drive extreme load.

| Phenomenon | Pressured Resource | Defensive Need | Typical Control Layer |
|---|---|---|---|
| **Volumetric traffic** | Bandwidth and perimeter links | High packet/byte volume on WAN | ISP/CDN, upstream filtering, DDoS scrubbing, geo/zone limits |
| **L3–L4 packet/session flood** | Packet-processing CPU, SYN backlog, conntrack, session table | Surge in packets or new sessions | Stateful firewall, SYN protection, ACLs, queue/connection controls |
| **L7 request flood** | Web/API workers, DB pools, caches, CPU | High HTTP, DNS, or auth query volume | WAF/API gateway, route/identity rate limits, caching |
| **Slow/long-lived connections** | Connection slots, workers, file descriptors, timeouts | Long-held connections trickling data | Connection caps, read/idle timeouts, resource isolation |
| **Retry storm** | Services and downstream dependencies | Clients retrying simultaneously after 429/503 | Jittered backoff, `Retry-After`, circuit breakers, retry budgets |

**DoS** degrades or halts availability; **DDoS** originates from distributed sources. Per-IP rate limiting curbs single-source abuse yet **cannot stop** distributed DDoS floods or link saturation upstream of the limiter.

### 2.3. Rate, Concurrency, and Capacity Are Not Equivalent

| Symbol | Unit | What It Measures | Use Case |
|---|---|---|---|
| RPS / QPS | Requests or queries/second | Application-layer arrival frequency | APIs, DNS resolvers |
| CPS | Connections/second | New connection creation rate | Firewalls/VPNs, TCP/TLS |
| PPS | Packets/second | Packet arrival rate | Network devices/IPS |
| bps | Bits/second | Bandwidth consumption | Routers, ISPs, WAN links |
| Concurrent connections | Simultaneous open connections | Active state pressure | Reverse proxies, firewalls, load balancers |
| Concurrent requests | In-flight operations | Worker/database pressure | Web/API/service meshes |

For example, 50 RPS at 20 ms latency exerts much lower concurrency pressure than 50 RPS where each request holds a worker for 5 seconds. In steady state, Little's Law approximates `L = λ × W`: average in-flight work `L` equals throughput `λ` times mean residence time `W`. Under overload, queues grow continuously, invalidating steady-state safety assumptions.

## 3. Rate-Limiting Algorithms and Behaviors to Test

### 3.1. Fixed Window

Each key holds a counter per fixed calendar bucket, e.g., max 60 requests per minute. Simple to implement, yet allows nearly 120 requests in a short span straddling two windows: 60 at the end of minute one and 60 at the start of minute two.

**Testing:** send a small, controlled burst across a window boundary to check for unintended doubling; watch clock synchronization between client and server.

### 3.2. Sliding Window

Limits over a rolling interval relative to the current timestamp (logs/counters or weighted approximation), smoothing boundary bursts. Memory cost and accuracy depend on implementation.

**Testing:** compare acceptance under steady pacing vs. clustered bursts; check cross-node consistency in distributed setups.

### 3.3. Token Bucket

A *bucket* holds up to `B` tokens and refills at `r` tokens/second. Valid actions consume tokens (usually 1); insufficient tokens trigger rejection or policy handling.

Suppose a full bucket has capacity **B = 6 tokens**, refills at **r = 3 tokens/second**, and each request costs 1 token:

- Initially, an immediate burst of up to 6 requests can succeed.
- When idle, the bucket takes roughly 2 seconds to refill from 0 to 6 tokens.
- Sustained 5 RPS exceeds the 3 RPS refill rate, so after draining the burst, excess requests get throttled.

Model:

\[
T(t) = \min\left(B,\;T(t_0)+r(t-t_0)\right)
\]

A request of cost `c` passes when `T(t) ≥ c`, decrementing tokens by `c`. Real implementations may allow fractional tokens, quantize time, queue requests, or weight routes differently. Thus tests should verify **allowance boundaries and protection goals**, rather than demanding an exact 429 ratio without knowing algorithm internals.

### 3.4. Leaky Bucket, Queues, and Backpressure

*Leaky bucket* commonly smooths outflow from a queue into steady pacing, though library definitions vary. Without **queue length and timeout caps**, latency and memory grow unbounded when overloaded.

**Backpressure** signals upstream components to slow down when downstream falls behind—via 429/503 responses, concurrency caps, or pausing intake. Testing must examine queue depth, wait times, and impact on valid requests.

### 3.5. Choosing the Rate-Limit Key

| Limit Key | Best Suited For | Risks or Blind Spots |
|---|---|---|
| Client IP | Unauthenticated traffic, public endpoints | Shared NATs, rotating IPv6, proxies hiding real IPs |
| Authenticated user/tenant | Fair per-identity and tier quotas | Compromised accounts; authentication itself consumes CPU |
| API key/service identity | Machine-to-machine automation | Widely shared keys, rotation gaps, over-privileged accounts |
| Route/endpoint | Separating costly ops from cheap ones | Bypass via route aliases or alternate API versions |
| IP + user + route | Multi-dimensional protection pre- and post-auth | Higher complexity; define precedence when limits overlap |
| Global/cluster | Protecting shared capacity ceilings | Noisy neighbors impacting other tenants without fairness |

Strong designs layer **multiple limits**: edge pre-auth IP/subnet caps, post-auth user/tenant quotas, tight caps on expensive routes, and global ceilings protecting backends.

## 4. Where Defenses Sit and What to Observe

```mermaid
flowchart LR
    C["Valid client / controlled test load"] --> U["ISP / CDN / DDoS protection"]
    U --> E["Edge router / firewall / IPS"]
    E --> L["Load balancer / WAF / API gateway"]
    L --> A["Application / DNS / VPN service"]
    A --> D["Database / cache / upstream"]
    O["Monitoring + logs + tracing"] -.-> U
    O -.-> E
    O -.-> L
    O -.-> A
    O -.-> D
```

| Layer | Protection Goal | Test Telemetry |
|---|---|---|
| ISP/CDN/upstream anti-DDoS | Keep WAN un-saturated before packets hit firewall | bps, pps, upstream drops, external latency |
| Router/firewall | Protect session tables, forwarding CPU, sensitive flows | CPS, PPS, session-table/conntrack use, drops, CPU |
| IDS/IPS | Detect/drop suspicious patterns without becoming a bottleneck | Alert rate, policy hits, false positives, CPU, latency |
| WAF/API gateway | Throttle requests by route/identity and curb abuse | RPS, 2xx/429/5xx, key, route, rule, backend latency |
| DNS service | Preserve valid queries; curb anomalous query/reply bursts | QPS, latency, SERVFAIL, cache hits, client spread |
| VPN gateway | Protect logins/sessions without locking out valid staff | Auth attempts, timeouts, CPS, session count, login errors |
| Backend | Preserve resources and recover cleanly under load | CPU, RAM, worker pools, DB connections, queues, p95/p99 |

Application-layer rate limiting **cannot save** a saturated WAN link. Conversely, network gear can forward cleanly while a CPU-heavy endpoint collapses under modest RPS. Choose test points based on the resource being protected.

## 5. Defining Objectives, Thresholds, and Safety Limits Before Testing

### 5.1. Scope Document and Stop Conditions

Before running tests, agree on at least:

1. **Targets:** authorized hostnames/IPs, routes, protocols, ports, zones, tenants, environments.
2. **Owners and approvals:** accountable contacts, window, communication channel, stop authority.
3. **Resource/impact budgets:** max RPS/CPS/PPS, VUs/connections, total requests, duration per run.
4. **Baseline metrics:** normal traffic, SLA/SLO, baseline p95/p99, CPU, RAM, connection tables.
5. **Stop conditions:** e.g., abnormal 5xx spike, p99 breach, unsafe CPU/conntrack levels, dependent service errors, or SOC alerts.
6. **Recovery:** rate-limit config, toggle commands, rollback steps, cooldown period, recovery sign-off.
7. **Evidence:** test ID, UTC timestamps, commit/config version, request IDs, dashboards, logs, outcomes.

Prefer staging environments mirroring production topology and policy. If production testing is approved, use **lower rates, short windows, full telemetry, and automated/manual stop triggers**. Never send unbounded traffic or saturate bandwidth merely to prove flood protection.

### 5.2. Baseline and Target Load

Suppose a staging API handles 40 RPS normally at ~90 ms p95 and 25% CPU. Policy specifies **per client**: 3 RPS, burst 6; planned total test load is 5 RPS for 15 seconds.

These numbers are **illustrative**. If a real service struggles under light load, even 5 RPS might overload it. The aim is **observing the throttling onset** within a small window—not generating massive floods—then tuning boundaries against business needs and real capacity.

### 5.3. Distinguishing Quota Limits from System Capacity

A 3 RPS/user limit does not mean the system only handles 3 RPS; 100 distinct users may send validly at once. If the backend tops out at 80 RPS, add global ceilings, bounded queues, and prioritization. Base thresholds on safe capacity testing and real traffic profiles rather than arbitrary numbers.

## 6. Test Scenario Matrix

| ID | Scenario | Bounded Illustrative Load | Expected Outcome |
|---|---|---|---|
| T01 | Below threshold | 1 RPS for 10 s, one client | Steady 2xx, no throttling on healthy path |
| T02 | Near threshold | 3 RPS for 15 s | No excessive rejections under policy spec |
| T03 | Controlled over-threshold | 5 RPS for 15 s | 429/throttling after burst; backend healthy |
| T04 | Short burst | 6 requests rapidly per lab capacity | Burst handled within limit; subsequent requests may throttle |
| T05 | Recovery | Pause/drop load, then send 1 RPS | Acceptance resumes per refill/window rules |
| T06 | Two users behind one IP | Low load per user across shared NAT | Evaluate fairness and limit-key granularity |
| T07 | One user across two sources | Low total requests split over two IPs | Per-user limit holds if keyed by identity |
| T08 | Multi-node/HA | Bounded load across LB to multiple nodes | Limits enforce at declared global/per-node scope |
| T09 | IPv4/IPv6 | Matching load on each protocol | No IPv6 bypass path |
| T10 | Expensive API route | Few simulated read/write calls | Limits and weights reflect resource cost |
| T11 | Retries after 429 | Client respects `Retry-After`/backoff | No retry storm |
| T12 | VPN/DNS/SSH auth | Few valid failed-login tests in lab | Login/query throttling works per policy |
| T13 | Policy failover | Approved node switchover test | Limit state clear; no unintended opening |
| T14 | Monitoring | Load just enough to trigger some denies | Logs/counters/alerts show right source, route, rule, time |

**Expected results depend on the algorithm.** Token buckets with bursts allow initial requests over the refill rate; clustered limiters may sync state asynchronously. Never apply a rigid 429 percentage across all devices.

## 7. Bounded HTTP Rate-Limit Testing with k6

### 7.1. Example Assumptions

Assume a lab API `http://127.0.0.1:8080/api/test` configured with gateway rate limiting by **client IP**: 3 requests/second refill, burst 6. Never target side-effect endpoints like order creation, payments, emails, or deletions. Provide a dedicated read-only test route returning a tiny payload without hitting production databases.

The k6 example below schedules **5 requests/second for 15 seconds** with bounded VUs (~75 requests total if the generator keeps pace). This is **light load for a prepared lab**, not a flood pattern:

```javascript
// rate-limit-lab.js — use only on authorized environments
import http from 'k6/http';
import { check } from 'k6';
import { Counter, Rate } from 'k6/metrics';

const accepted = new Counter('accepted_requests');
const throttled = new Counter('throttled_requests');
const unexpected = new Counter('unexpected_responses');
const throttledShare = new Rate('throttled_share');

const target = __ENV.TEST_TARGET || 'http://127.0.0.1:8080/api/test';

export const options = {
  scenarios: {
    bounded_api_check: {
      executor: 'constant-arrival-rate',
      rate: 5,
      timeUnit: '1s',
      duration: '15s',
      preAllocatedVUs: 2,
      maxVUs: 4,
      gracefulStop: '2s',
    },
  },
  thresholds: {
    checks: ['rate>0.99'],
    unexpected_responses: ['count==0'],
  },
};

export default function () {
  const res = http.get(target, {
    headers: { 'X-Test-Run': 'lab-rate-limit-011' },
    timeout: '3s',
    tags: { case: 'T03_bounded' },
  });

  const isSuccess = res.status >= 200 && res.status < 300;
  const isThrottled = res.status === 429;

  accepted.add(isSuccess ? 1 : 0);
  throttled.add(isThrottled ? 1 : 0);
  throttledShare.add(isThrottled);
  unexpected.add(!isSuccess && !isThrottled ? 1 : 0);

  check(res, {
    'response is 2xx or 429': () => isSuccess || isThrottled,
  });
}
```

Running in **lab**:

```bash
k6 run rate-limit-lab.js

# Override TEST_TARGET only for authorized environments.
TEST_TARGET=http://127.0.0.1:8080/api/test k6 run rate-limit-lab.js
```

Reading results:

- **2xx:** request served; monitor latency to ensure backends are not straining.
- **429 Too Many Requests:** rate-limit rejection. Confirm it comes from the right layer/timing; misconfigured gateways may emit another code.
- **5xx, timeouts, connection resets:** potential service, proxy, or dependency errors—investigate rather than treating them as successful rate limiting.
- **`http_req_failed` in k6:** defaults to counting HTTP 429 as failed even though 429 is **expected** here. Thus custom metrics `accepted_requests`, `throttled_requests`, and `unexpected_responses` separate them cleanly.

A 5 RPS run does not prove volumetric DDoS resilience; it checks only one policy within the tested scope and intensity.

### 7.2. Manual Testing Without k6

To verify the endpoint and status codes before automating, send **a few sequential requests**, logging HTTP status and headers:

```bash
curl --silent --show-error --dump-header - \
  --output /dev/null \
  --max-time 3 \
  http://127.0.0.1:8080/api/test
```

Repeat from the same client, then pause to verify recovery. Capture UTC timestamps per request/response alongside `Retry-After` or `RateLimit-*` headers **when published by the service**. Never rely on headers that are absent or inconsistently implemented.

### 7.3. Sample NGINX Configuration for the Lab

This snippet illustrates common NGINX HTTP module syntax, assuming a demo upstream on `127.0.0.1:9000`. Real deployments depend on config layout, sibling `location` blocks, ingresses, CDNs, and reverse proxies.

```nginx
http {
    # Refill 3 requests/sec per source IP; bucket burst 6.
    limit_req_zone $binary_remote_addr zone=api_per_ip:10m rate=3r/s;

    upstream demo_backend {
        server 127.0.0.1:9000;
    }

    server {
        listen 127.0.0.1:8080;

        location /api/test {
            limit_req zone=api_per_ip burst=6 nodelay;
            limit_req_status 429;
            proxy_pass http://demo_backend;
        }
    }
}
```

Details:

- `rate=3r/s` sets the refill rate keyed on `$binary_remote_addr`.
- `burst=6` allows short bursts above the refill rate per NGINX's leaky-bucket/queue model.
- `nodelay` forwards burst requests immediately instead of pacing/delaying them; excess requests reject immediately.
- `limit_req_status 429` returns HTTP 429 for throttled requests instead of NGINX's default 503.
- `proxy_pass` forwards admitted requests to the demo backend. Backend errors require separate investigation.

**Design note:** NGINX Open Source stores `limit_req` state in shared memory **across workers of one instance**, not globally across multiple pods/instances. Behind load balancers or proxies, `$remote_addr` may be the proxy's IP, pooling all clients into one bucket. Trust client IP headers like `X-Forwarded-For` only from **trusted proxies** with proper trust boundaries—never let Internet clients spoof headers to evade limits.

Never attach a hardcoded `Retry-After` to **every** 2xx response. Configure middleware/error handlers to emit it specifically on 429 responses with policy-appropriate wait intervals.

## 8. Testing Connection Limits and L3–L4 Flood Controls

HTTP rate limits count requests, whereas major risks also sit at connection and packet layers:

- Devices can exhaust **SYN backlogs**, conntrack/session tables, or packet buffers.
- Clients holding idle or slow-read/slow-write connections can starve workers and file descriptors.
- UDP packets lack TCP sessions; CPS limits do not directly govern UDP packets/second.
- Firewalls may apply different policies to transit traffic vs. traffic targeting the device's **management plane**.

### 8.1. What to Check Before Raising Load

Inventory and verify:

1. Max **concurrent connections** and **new connections/second** on load balancers, firewalls, and servers.
2. Timeouts for idle connections, TLS handshakes, and header/body reads per service.
3. SYN protections where supported: backlog sizing, SYN cookies, SYN proxies, and telemetry impacts.
4. Conntrack/session table capacity, baseline utilization, and early-warning alerts.
5. Separate limits for VPN logins, tunnel/SA tables, NAT states, and DNS transactions.
6. Failover resilience and post-switchover state-creation spikes.

**Recommended test:** in a lab, open low, stepped connection counts held for fixed durations while measuring counters and latency on a parallel valid-request group. Stop at the approved cap. Never spoof packets or run heavy floods merely to verify a **connection cap** works.

### 8.2. Linux Observation Commands

These read-only status checks generate no test traffic:

```bash
# TCP socket summary; inspect session states rather than guessing from HTTP codes.
ss -s

# Kernel TCP stats; field names vary slightly by OS/kernel.
nstat -az | grep -Ei 'Listen|Syncookies|Retrans|Reset'

# Conntrack utilization if enabled and exposed.
cat /proc/sys/net/netfilter/nf_conntrack_count
cat /proc/sys/net/netfilter/nf_conntrack_max

# Inspect listening sockets on a managed host.
ss -lntup
```

Files under `/proc/sys/net/netfilter` may not exist if conntrack is unloaded or absent in a namespace—never interpret absence as “unlimited.” On dedicated firewalls, prioritize vendor metrics: active/max sessions, denied new sessions, dataplane/control-plane CPU, buffer drops, and interface utilization.

### 8.3. When Upstream Protection Is Mandatory

If incoming traffic saturates the Internet link, an API gateway rate limiter **behind the WAN** cannot keep legitimate users reachable. This requires ISP, CDN/Anycast, scrubbing services, and edge routing controls. A few hundred lab requests verify downstream policy logic, not DDoS resilience requiring dedicated provider exercises under strict bounds.

## 9. Testing DNS, VPN, IDS/IPS, and Management Services

### 9.1. DNS

For DNS resolvers or authoritative servers, distinguish:

- **Client query rate limits:** cap queries reaching resolvers per source, tenant, or query type.
- **Response rate limiting (RRL):** technique on authoritative servers curbing amplification-prone responses.
- **DNS caching:** shields upstreams without preventing all resource-exhaustion patterns.

Safe scenario: send approved low-rate queries to a **controlled test domain**, measuring QPS, latency, response rate, cache hits, timeouts, and SERVFAIL. Check whether legitimate clients behind shared NAT suffer collateral drops. Never spoof sources or hammer public resolvers.

Throttled DNS does not emit HTTP 429; packets may drop, delay, or return server-specific codes. Define acceptance criteria per the DNS server's documented behavior.

### 9.2. VPN and Service Authentication

Login rate limits on VPN/SSH/admin portals should:

- Slow credential guessing and protect auth backends from exhaustion.
- Avoid locking out entire offices sharing one public NAT IP.
- Differentiate limits by account, IP, device, and risk, pairing with MFA where possible.
- Alert on failed-login spikes, anomalous account lockouts, and policy edits.

Test using **authorized test accounts**, low attempt counts, and ready unlock plans—avoid real user accounts or unplanned lockouts. Inspect AAA logs, auth latency, 429/lockout/challenge behavior, and impact on valid sessions.

### 9.3. IDS/IPS and Firewalls

An IDS only detects and alerts, whereas an IPS can drop per policy; never claim “IDS stopped the flood” without active blocking. Compare:

- Traffic seen at the sensor vs. traffic reaching backends.
- Rule hits, detect/drop/rate-limit actions, block counts, and alert latency.
- Sensor CPU/packet drops: defensive gear must not become an unintended bottleneck.
- False positives on valid VPN, DNS, backup, or monitoring flows.

Replaying **small authorized PCAP samples in a lab** validates rules and logging without generating live floods or service disruptions.

## 10. Blind Spots in Distributed and Proxied Systems

### 10.1. NAT/CGNAT and Reverse Proxies

When 200 clients share one public NAT IP, a `10 RPS/IP` rule forces everyone to share 10 RPS regardless of low individual usage. Conversely, trusting client-supplied IP headers lets attackers rotate keys and bypass limits.

Clarify:

1. Which source IP does the limiter actually see?
2. Which proxies are trusted to append/overwrite forwarding headers?
3. How are untrusted client headers stripped if traffic bypasses trusted proxies?
4. Should limits key by **authenticated principal**, tenant, and route for fairness?

### 10.2. Multi-Node, Autoscaling, and State Stores

If 4 pods each enforce an **independent** `3 RPS/IP` bucket, load-balanced clients can exceed a single-instance ceiling. That is acceptable if policy intends **per-node** limits, but fails a “3 RPS cluster-wide” requirement.

Implementation patterns:

- **Local limiter:** fast, minimal dependencies, good for node protection; accepts cross-node variance.
- **Shared/distributed limiter:** coordinates state via Redis or similar; trades off latency, fault tolerance, and consistency.
- **Hierarchical limits:** local node safety caps + per-user/tenant or global limits.

Define **fail-open** (risks overload) vs. **fail-closed** (risks blocking valid users) when the state store fails, plus fallback thresholds. Test reconnect recovery, pod restarts, rerouting, and multi-region setups within approved staging environments.

### 10.3. IPv6, Secondary Paths, and Route Aliases

IPv4-only limiters miss IPv6 flows. APIs exposing both `/v1/search` and `/v2/search` or alias hostnames may enforce inconsistent quotas. Map all paths: CDN → ingress, private endpoint → service mesh, VPN → admin API, IPv4/IPv6, and direct-to-origin bypasses.

**Critical control placement:** rate limiting only at the CDN fails if the origin IP is directly reachable. Test via owner-approved access points and lock down origins to authorized edge sources/paths.

## 11. Measurement, Analysis, and Acceptance Criteria

### 11.1. Monitor Both Client and Server Sides

| Metric | Interpretation | Warning Signs |
|---|---|---|
| Tool-sent RPS | Volume **actually transmitted** | Generator lacking VUs may fall short of target rate |
| 2xx and 429 | Served vs. throttled split | Reconcile against threshold, burst, and limit key |
| 5xx, timeouts, resets | Unexpected failures | Backend/proxy overload or crashes |
| p50, p95, p99 latency | Latency percentiles | p99 climbs before 5xx spikes appear |
| CPU/RAM | Service/device resource load | Limiter placed too deep lets backend burn CPU |
| Queue length / active workers | Unprocessed backlog | Queues grow unbounded when intake exceeds capacity |
| Conntrack/session table | Network state headroom | Near exhaustion even at modest RPS |
| 429 by key/route | Throttle distribution | One tenant or NAT subnet disproportionately impacted |
| Login/VPN/DNS errors | Impact on security services | Operational tooling must not be blocked |
| Upstream bandwidth/drops | Perimeter congestion | L7 limiters cannot fix upstream link saturation |

**Metric note:** `p99` is meaningful only with enough samples across a homogeneous population; mixing fast 429 rejections with 2xx replies can make aggregate p95/p99 look “better” while user experience worsens. Separate **accepted-request latency**, throttled-request latency, and error rates by route/tenant.

### 11.2. Sample Staging API Acceptance Criteria

For a **3 RPS/client, burst 6** policy:

| Condition | Expected Passing Outcome |
|---|---|
| Below threshold with healthy backend | Almost all requests accepted; no significant unexpected 429s |
| Above threshold within test bounds | Excess requests throttled per policy |
| Valid requests from a different key | Served normally without collateral impact |
| After load stops | Bucket/window recovers; valid requests succeed again |
| Backend telemetry | Stays under agreed CPU, queue, conntrack, and latency caps |
| Headers/responses | Clear 429 format; `Retry-After` reasonable if implemented |
| Logging | Includes test ID, UTC timestamp, rule/key, and reconcilable counts |
| IPv6, HA, proxies | Policy enforced across committed paths; no unintended bypasses |

Seeing a few HTTP 429s does not prove rate limiting works well. The gateway might emit 429 only after heavy backend work ran, or throttle valid users sharing a NAT IP.

### 11.3. Capacity Analysis via Queueing Model

Suppose a backend sustains `μ = 80` requests/second while admitted traffic arrives at `λ = 110` requests/second. Before backpressure or capping engages, the queue grows roughly as:

\[
\Delta Q \approx (\lambda-\mu)\Delta t
\]

Over `Δt = 10` seconds, backlog grows by roughly **300 requests** assuming constant rates and no drops/timeouts. This is an intuitive model—not an exact predictor given finite workers, bursty traffic, and feedback loops. Measure **actual queue depth**, latency, and timeouts to calibrate earlier admission caps or scaling.

## 12. Log Observation and Investigation Verification

Good rate-limit logs link client, gateway, and backend:

```json
{
  "timestamp_utc": "2026-11-28T09:00:00.250Z",
  "test_run_id": "lab-rate-limit-011",
  "component": "api-gateway",
  "route": "/api/test",
  "client_ip_at_policy": "192.0.2.25",
  "principal_id": "test-user-01",
  "limit_policy": "api-per-user-3rps",
  "decision": "throttle",
  "response_status": 429,
  "request_id": "req-example-042",
  "upstream_called": false
}
```

Data is illustrative; not every gateway emits every field. In real deployments:

- Use **UTC** to align timelines with firewalls, CDNs, VPNs, DNS, and SIEM; sync clocks across components.
- Log limit keys **safely for analysis**; never log passwords, raw access tokens, or unnecessary PII.
- Record hit/drop counts, policy state, route, zone, IP at the enforcement point, and request/correlation IDs.
- Distinguish **blocked at edge** from **reached backend** to pinpoint enforcement location.
- Sample/rate-limit excessive logging so the log pipeline itself does not bottleneck.
- Alert on abnormal 429/5xx spikes, single-tenant impact, near-full session tables, or disabled policies.

During flood investigations, events from different sources may arrive at the SIEM late. Never sort solely by `ingest_time` to infer causality; check `event_time` and clock offsets.

## 13. Common Implementation and Testing Mistakes

| Mistake | Impact | Check/Fix |
|---|---|---|
| Capping RPS only, ignoring long connections | Exhausts slots/workers even at low RPS | Add concurrency caps and tight timeouts |
| Limiting only at origin when WAN saturates | Service remains unreachable | Add upstream mitigation layers |
| Using proxy IP as rate-limit key | Thousands share one bucket | Extract client IP from trusted proxies; add identity keys |
| Trusting `X-Forwarded-For` from the Internet | Clients spoof headers to bypass limits | Trust headers only from verified proxies |
| Per-node state instead of cluster-wide | Effective limit scales with pod count | Define local vs. global explicitly; test HA and autoscaling |
| Testing IPv4 only | IPv6 path left unthrottled | Test IPv4, IPv6, and secondary interfaces |
| Rate limiting after DB queries | Backend overloads before 429 fires | Enforce admission as early as possible |
| Retrying immediately on 429/503 | Feedback loop amplifies load | Exponential backoff, jitter, retry budgets |
| Treating 429 as infra failure | Misreports test goals | Separate expected throttles from 5xx/timeouts |
| Treating any 429 as success | Misses collateral blocking of valid users | Test fairness across users, tenants, and NAT |
| Not checking actual sent RPS | Under-provisioned load generator | Verify generator drops/iterations and server counts |
| Enabling limits without rollback | Prolonged prod outage on bad config | Stage first; keep commit/rollback and on-call ready |
| Watching only average RPS | Misses microbursts and p99 spikes | Measure short windows, bursts, latency, and queues |

## 14. Practice Scenario: Testing an Admin API Behind VPN

A simulated enterprise runs a network-device configuration API. Engineers connect via admin VPN, then a bastion or API gateway. Security wants to verify two objectives:

1. Each admin account is capped per policy; one noisy account does not degrade others.
2. The gateway sheds excess requests before backends while keeping network controls and IDS/IPS/firewall/VPN monitoring healthy.

**Lab assumptions:**

- Gateway enforces **3 RPS/account**, burst 6, plus an overall ceiling matched to backend capacity.
- Two test accounts `admin-a` and `admin-b` share one VPN public NAT IP.
- A read-only `/api/test` endpoint with no side effects and request IDs is available.
- `admin-a` runs 5 RPS for 15 seconds while `admin-b` sends steady 1 RPS concurrently.
- Dashboards track 2xx/429/5xx, upstream RPS, CPU, p95/p99, and logs by user and test ID.

**Execution steps:**

1. Baseline each account independently at 1 RPS, confirming zero false throttling.
2. Run `admin-a` at 5 RPS in a short approved window while `admin-b` holds 1 RPS.
3. Confirm 429s hit `admin-a` post-burst while `admin-b` continues getting 2xx per policy.
4. Inspect IP and principal logs. If both throttle under one bucket, policy is likely keying on the **shared NAT IP** instead of account identity.
5. Check backend RPS, CPU, and latency. If CPU climbs despite 429s, check whether the limiter sits after expensive work.
6. Stop `admin-a`'s load, continue low-rate queries, and verify bucket recovery.
7. Test IPv6, route aliases, and multi-node in **staging** within allowed request budgets.
8. Save evidence, recommend key/architecture fixes, and retest all scenarios afterward.

**Sample observations to analyze:**

| Observation | Initial Conclusion | What to Verify |
|---|---|---|
| `admin-a` gets some 429s; `admin-b` stays 2xx | Per-account isolation works | Is it keyed by principal or also bounded by a shared cap? |
| Both accounts get 429 over shared VPN NAT | Suspect NAT-IP throttling | Check logged policy keys and limiter order |
| Gateway returns 429 yet backend CPU spikes | Late throttling or separate backend load | Check tracing, upstream request counts, DB metrics |
| Switching pods raises allowed count sharply | Limiter state may be local | Requirement global vs. per-node? |
| Dropping to 1 RPS still stays blocked long after | Slow window recovery or secondary policy | Check TTLs, algorithm, logs, and config |

In the report, **never write “DDoS protection passed”** from a 5 RPS test. A proper conclusion is: *“Identity-keyed application rate limiting operated per policy under tested bounds; L3/L4 overload and upstream DDoS resilience require separate assessment.”*

## 15. Sample Test Report

```yaml
test_id: "NS-RT-011-T03"
environment: "staging"
service: "admin-api-lab"
approved_scope: "127.0.0.1:8080/api/test"
test_window_utc:
  start: "2026-11-28T09:00:00Z"
  end: "2026-11-28T09:00:15Z"
traffic:
  configured_arrival_rate_rps: 5
  planned_duration_seconds: 15
  max_vus: 4
  actual_requests: "<record post-run>"
policy:
  key: "authenticated-principal"
  refill_rate_rps: 3
  burst_capacity: 6
results:
  accepted_2xx: "<measured>"
  throttled_429: "<measured>"
  unexpected_5xx_or_timeout: "<measured>"
  accepted_p95_ms: "<measured>"
  accepted_p99_ms: "<measured>"
  backend_cpu_peak_pct: "<measured>"
  user_b_unexpected_throttle: "<measured>"
observability:
  gateway_log_ref: "<evidence path/ID>"
  backend_metrics_ref: "<evidence path/ID>"
decision: "PASS/FAIL/INCONCLUSIVE"
limitations:
  - "Did not evaluate high-volume floods or WAN saturation"
next_action: "<recommendation and owner>"
```

Mark **PASS** only when all agreed acceptance criteria are evidenced; **FAIL** on criteria breaches; **INCONCLUSIVE** when logs, clocks, counters, or sample counts are insufficient. Record config state and test timestamps for reproducibility, preserving raw measurements and any changes applied.

## 16. Exercises and Self-Check Questions

### Exercise 1 — Token Bucket

A policy sets `rate = 4 requests/second`, `burst capacity = 8`, starting full. If 8 requests arrive nearly simultaneously and all pass, how many tokens remain? After 1 idle second, roughly how many tokens refill?

*Suggested answer:* 0 tokens right after the burst if each request costs 1 token; after ~1 second, roughly 4 tokens depending on clock/algorithm granularity.

### Exercise 2 — Shared NAT

One VPN IP fronts 50 employees each sending 1 RPS. The gateway caps 10 RPS/IP. Explain why valid users get blocked and how to improve without dropping pre-auth protection.

*Suggested answer:* Combined 50 RPS under one IP key exceeds 10 RPS, throttling everyone together. Layer authenticated-principal limiters, route/tenant tiers, and upstream bounds while keeping sensible IP caps for unauthenticated traffic.

### Exercise 3 — Misleading Metrics

After enabling rate limiting, overall p95 latency drops from 400 ms to 100 ms while 429s make up 40% of replies. Did user experience improve?

*Suggested answer:* Not necessarily. Fast 429 rejections pull overall p95 down. Separate 2xx latency, valid-request rejection rate, 5xx counts, retries, and affected user cohorts.

### Exercise 4 — Multi-Node Distribution

Three independent pods each limit 3 RPS/IP; policy requires **3 RPS/IP cluster-wide**. Explain why live traffic can exceed the policy and how to test in staging.

*Suggested answer:* Each pod holds a separate bucket, so balanced traffic across pods consumes three local quotas. Use shared state or cluster-wide rate-limit architecture, then send light load across multiple nodes while checking per-key and gateway counters.

### Exercise 5 — Layered Anti-Flood Plan

Design separate test matrices for a DNS resolver, VPN gateway, firewall, and API gateway. For each layer, state **protected resource**, **metrics**, **controls**, **stop thresholds**, and **PASS/FAIL evidence**. Explain why HTTP 429 testing cannot prove upstream bandwidth flood resistance.

### Self-Check Questions

1. How do rate limiting and connection limiting address different risks?
2. Why can a fixed window admit bursts above intended limits at window boundaries?
3. In a token bucket, what roles do refill rate and bucket capacity play?
4. When does per-IP rate limiting create false positives for legitimate users?
5. Why must `X-Forwarded-For` never be trusted from arbitrary clients?
6. Which metrics prove requests are rejected **before** expensive backend work runs?
7. How do HTTP 429s differ from 5xx and timeouts when evaluating policy?
8. Why can independent per-pod rate limits violate cluster-wide quotas?
9. What mechanisms must work together when a WAN link saturates?
10. Under what conditions should a test be scored **INCONCLUSIVE**?

Good flood protection **limits at the right layer**, **keys fairly by principal**, **protects downstream resources**, and **recovers cleanly** once load subsides. Testing has value only when scope, safety bounds, metrics, PASS/FAIL rules, and evidence are crystal clear; small load tests verify policy mechanics, while large-scale resilience requires dedicated controlled exercises.
