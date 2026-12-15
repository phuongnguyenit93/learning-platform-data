# Resource exhaustion in applications

> **Module:** `SECURITY_NETWORK_SECURITY`  
> **Chapter:** DDoS  
> **Topic:** Application resource exhaustion — recognizing when excessive requests exhaust application resources, distinguishing application-layer DDoS from normal capacity issues, and designing defense-in-depth from WAF/CDN and access limits to protecting runtimes, databases, and downstream dependencies.

## Learning objectives

After this lesson, learners can:

1. Explain **application-layer DoS/DDoS** and how it exhausts CPU, memory, threads, connections, queues, database pools, egress bandwidth, service quotas, or cloud spend.
2. Distinguish **request rate** from **processing cost per request**, and use concurrency, queue depth, latency, and saturation metrics to diagnose bottlenecks.
3. Detect HTTP/API overload signals across WAFs, CDNs, load balancers, IDS/IPS, application metrics, distributed traces, and database logs.
4. Design defenses using **rate limits, concurrency limits, request budgets, backpressure, timeouts, cancellation, load shedding**, and identity/resource-aware quotas.
5. Evaluate the roles of caching, queues, circuit breakers, autoscaling, egress restrictions, network segmentation, and edge offloading controls.
6. Build a safe response playbook and controlled test suite protecting availability without falsely blocking legitimate users.

## 1. What is application-layer resource exhaustion?

**Resource exhaustion** occurs when one or more finite resources are depleted or held too long, preventing an application from serving legitimate requests within acceptable time bounds. Affected resources can include:

- CPU time, memory/heap, garbage collection, file descriptors, and sockets;
- worker threads, event loops, goroutines/tasks, request slots, and concurrent connections;
- task queues, thread pools, and database or cache connection pools;
- query capacity, disk I/O, and east-west microservice bandwidth;
- external service quotas (APIs, email, SMS, payments), cloud spend, or regional limits.

**Denial of Service (DoS)** is an incident degrading or destroying availability. When traffic or impact originates from many coordinated sources, it is called **Distributed Denial of Service (DDoS)**. In practice, proving "coordination" from logs alone can be difficult: genuine user waves, crawler bots, buggy retry loops, or independent clients can also create overload.

**Application-layer DDoS**, commonly tied to OSI Layer 7, targets HTTP, APIs, and backend business operations. It differs from simply saturating **network bandwidth** or **packet-forwarding hardware**, though multi-vector attacks can happen simultaneously.

**Core idea:** A tiny HTTP request can demand immense server-side work; raw request volume is not the sole gauge of severity.

### Opening example

A `GET /reports/monthly?tenant=...` API receives valid requests. Each request joins multiple tables, aggregates data, renders a file, and calls a storage service. Under heavy concurrency, requests hold database connections and workers for prolonged periods. Legitimate users begin timing out even while overall Mbps remains modest.

The engineering problem is **controlling processing cost**, **allocating resources fairly**, and **supporting graceful degradation**. A firewall seeing only TCP/443 cannot tell which request builds a heavy report hundreds of times costlier than fetching a static page.

## 2. Distinguishing application-layer DDoS from other overload causes

| Scenario | Observable symptoms | Initial way to distinguish |
|---|---|---|
| **L3/L4 volumetric DDoS** | Sharp rise in perimeter bandwidth, packets/sec, or connection states | Inspect interfaces, upstream, SYN/UDP, flows, and scrubbing telemetry |
| **Application-layer DDoS** | CPU/DB-heavy endpoints spike latency, 5xx errors, and queue/worker saturation | Check by route, principal, cost, request pattern, and origin metrics |
| **Legitimate traffic surge** | Requests climb alongside business events with valid user sessions | Correlate with campaigns, user/session health, and real usage patterns |
| **Retry storm** | Clients/services auto-retry after timeouts, multiplying load | Inspect trace/correlation IDs, retry policies, and error onset |
| **Code regression** | CPU/DB/query times spike post-deploy at unchanged RPS | Compare pre/post release, profilers, and query plans |
| **Degraded dependency** | Requests stall waiting on DB, cache, or external APIs; threads block | Check pool wait times, downstream latency, timeouts, and circuit breakers |
| **Crawler or automation traffic** | Repetitive browsing patterns, high cache miss ratios, bot traits | Check identity, permissions, crawl schedules, and WAF signals |
| **Internal bug exhaustion** | Memory leaks, FD leaks, deadlocks, stuck queues | Inspect runtime metrics and thread/heap dumps |

Sometimes **a code bug and abuse coexist**: an unbounded endpoint poses severe risk once request rates climb. Separating "attack vs. bug" aids investigation, yet the core engineering fix remains **enforcing resource budgets and behavioral bounds**.

**Never conclude solely from 4xx/5xx rates.** `429 Too Many Requests` may show rate limiters actively shielding the system; `503 Service Unavailable` may reflect deliberate load shedding. Conversely, an app still returning `200` while p99 latency jumps tenfold is already severely hurting user experience.

## 3. How an HTTP request consumes resources

Consider a simplified request path:

```mermaid
flowchart LR
    C["Client / Bot / Browser"] --> E["CDN / DDoS edge"]
    E --> W["WAF / API Gateway"]
    W --> L["Load balancer / Ingress"]
    L --> G["Admission: rate + concurrency + budget"]
    G --> A["Application workers / Event loop"]
    A --> DB[("Database pool")]
    A --> CA[("Cache")]
    A --> Q["Job queue / Worker"]
    A --> EXT["External service / SaaS"]
    A -. "Metrics / Traces / Logs" .-> OBS["Observability / SOC"]
    W -. "Request / Challenge / Block logs" .-> OBS
    L -. "HTTP errors / Connection metrics" .-> OBS
```

Each tier has **distinct limits**:

| Tier | Finite resources | Saturation signs |
|---|---|---|
| CDN/edge | Bandwidth, inspection/challenge capacity, contracted quotas | Edge throttling, origin bypasses, spikes on uncached endpoints |
| WAF/API gateway | Request parsing, policy evaluation, connection/request rates | Queuing, gateway latency, high flagged-request volume |
| Load balancer/ingress | Connections, active streams, workers, upstream slots | 502/503/504s, pending requests, connection errors |
| Application | CPU, heap, threads/tasks, sockets, concurrent work | Saturation, GC pauses, p95/p99 latency, full thread pools |
| Database | Connection pools, transaction locks, CPU, IOPS | Pool waits, long queries, lock waits, timeouts |
| Cache | Hit ratio, memory, command throughput | Miss storms, evictions, rising backend traffic |
| Async queue | Queue depth, backlog age, worker concurrency | Delayed jobs, growing disk/storage, dead-letter spikes |
| External dependencies | API quotas, rate limits, latency, billing | Downstream `429`/`5xx`s, retry storms, cost surges |

**Defending one tier can shift pressure onto another.** For instance, offloading heavy jobs to a queue lets HTTP calls return fast, yet without job-creation limits, queues and workers still fill up.

## 4. Capacity models: arrival rate, duration, and concurrency

### 4.1 Little's Law

In a stable system using consistent time units, **Little's Law** relates steady-state averages:

\[
L = \lambda W
\]

Where:

- `L`: **average number of requests/jobs inside the system**;
- `λ` (lambda): steady arrival/completion rate, e.g., requests/second;
- `W`: average time each request spends in the system (waiting plus processing).

**Illustrative examples:**

- If a system steadily processes `200 requests/second` with an average residence time of `0.4 seconds`, average in-flight requests are roughly `200 × 0.4 = 80`.
- If a slow dependency pushes residence time to `2 seconds` while throughput **still holds** at `200 requests/second`, average in-flight count jumps to `400`. When real capacity falls short, queues grow unbounded and the system is **no longer stable**; do not keep applying the formula as a forecast during overload collapse.

This illustrates how **latency** drives **in-flight resource retention**, not that every request requires a dedicated OS thread. Event-driven services handle many I/O-bound requests on fewer threads, yet still retain memory, sockets, DB sessions, or quotas.

### 4.2 Concurrency, throughput, and utilization differ

- **Throughput:** completed requests per second.
- **Concurrency:** requests currently waiting or executing simultaneously.
- **CPU utilization:** fraction of time CPUs are busy; misses DB saturation or queue waits.
- **Queue depth:** pending tasks; steady growth proves arrivals exceed service pace.
- **Latency p50/p95/p99:** latency percentiles; tail latency climbs steeply near resource saturation.

A server at 35% CPU can still fail requests if a DB pool holds only a few slots or a lock blocks threads. Conversely, 85% CPU does not prove DDoS if the system operates within planned budgets.

### 4.3 Service demand and practical limits

An operation consumes:

```text
request cost ≈
    CPU work
  + memory retained
  + database queries / locks
  + disk and network I/O
  + downstream API work
  + queued background jobs
```

This is a qualitative model—**do not add quantities with incompatible units into one raw sum** without normalization. In practice, enforce separate budgets for CPU time, DB query count/time, output bytes, job counts, request bodies, and concurrent requests.

**Rule of thumb:** an API that looks "cheap" in HTTP bytes can be extremely "expensive" in CPU, microservice fan-out, queries, or cloud dollars.

## 5. Forms of application-layer resource exhaustion

### 5.1 CPU-bound work

Applications burn CPU parsing/validating complex inputs, rendering templates, compressing/decompressing, processing media, computing reports, running complex filters, or evaluating unbounded expressions. Operations scaling super-linearly with input size carry amplified risk.

**Defenses:** bound input size/depth, expression complexity, item counts, CPU time, and per-endpoint cost; offload heavy jobs onto quota-bound queues.

### 5.2 Memory-bound work

Accepting huge bodies, buffering entire files on the heap, queuing unbounded requests, loading huge DB result sets into memory, or holding unbounded session/cache state leads to GC pressure and out-of-memory crashes.

**Defenses:** stream payloads where feasible, cap upload/body sizes, paginate, cap result counts, bound queue sizes, enforce memory budgets, and configure cache eviction. Never rely solely on request counts.

### 5.3 Thread, socket, and connection exhaustion

Slow or long-lived requests tie up worker threads, connections, or sockets. Even in async runtimes, each request retains state and may hold downstream connections. Trickling requests, slow response streaming, generous keep-alives, and long timeouts inflate open connections.

**Defenses:** set header/body read timeouts, idle timeouts, request deadlines, and connection/stream/concurrency caps per tier; manage streaming and long-lived sockets as separate workload classes.

### 5.4 Database connection / query exhaustion

Endpoints may run expensive queries, miss indexes, allow unbounded filters, or hold open transactions. Once pools saturate, incoming requests stall while multi-tier retries worsen load.

**Defenses:** query budgets, timeouts, proper indexes and plans, pagination, pool isolation for critical paths, circuit breakers/backpressure, and eliminating N+1 queries.

### 5.5 Disk, storage, cache, and queue exhaustion

Temp upload files, report generation, excessive logging, archive extraction, simultaneous cache misses, or TTL-less queued jobs fill disks, object stores, and workers.

**Defenses:** per-user/tenant quotas, pending job limits, capacity checks, safe cleanup, idempotency, TTLs, and bounded log/payload retention.

### 5.6 Downstream quota and cost exhaustion

A single request can trigger paid emails, SMS, AI inference, geocoding, payment calls, storage writes, or metered external APIs. Without strict caps, moderate request rates can cause **quota depletion or runaway bills**.

**Defenses:** per-account and per-operation quotas, request budgets, fan-out caps, idempotency keys, caching, credential protection, and billing alerts. This poses a **resource consumption** risk even when app CPU remains low.

## 6. Why applications exhibit "cost amplification"

"Amplification" here does not necessarily mean network-level UDP reflection. In application-layer exhaustion, **backend processing effort can vastly exceed the caller's effort to emit a request**.

Defensive examples:

| Feature | Why cost is high | Limits to enforce |
|---|---|---|
| Free-text search | Large table scans, complex regex/filters | Allowed filter fields, max rows, query timeouts, indexes |
| Report exports | Multi-query joins + PDF/CSV rendering + uploads | Job quotas, async processing, bounded date ranges |
| API aggregation | Single request fans out across many microservices | Fan-out caps, deadlines, circuit breakers |
| Upload/parsing | Large bodies, decompression, metadata/AV scans | Size/count/expansion caps, streaming, sandboxing |
| Login/credential checks | Password hashing and IdP round-trips | Identity/IP rate limits + account-safe backoff |
| Image/video processing | CPU/GPU, memory, storage overhead | Per-account budgets, max resolution/duration |
| Resource listing | Unbounded offsets/pagination | Max page sizes, cursor pagination |
| Webhook creation | Enqueues tasks and triggers outbound calls | Per-tenant quotas, bounded queues, destination validation |

Rather than only blocking "too many requests," bound **expensive operations**. For example, a user may get generous cached-read budgets while being limited to a handful of concurrent exports.

**Never treat every expensive request as an attack.** Legitimate events like financial closes, bulk imports, backups, or marketing pushes spike load too. Systems should allocate capacity fairly, report overload cleanly, and degrade gracefully.

## 7. Signals revealing resource exhaustion

### RED and USE

Two complementary metric frameworks:

- **RED:** *Rate*, *Errors*, *Duration* — request rate, errors, and response latency.
- **USE:** *Utilization*, *Saturation*, *Errors* — resource usage, queuing/saturation, and errors.

Apply them per route/service and per resource rather than only cluster-wide.

| Observation | Likely meaning | What to correlate |
|---|---|---|
| Sudden RPS jump on one route | Traffic surge or automation | Cache hit ratio, real users, campaigns, bot signals |
| p95/p99 climbs ahead of 5xxs | Tail latency and queuing worsening | DB waits, thread pools, GC, downstream calls |
| High CPU + thread pool not full | CPU-bound workload | Profiling, endpoint costs, recent deploys |
| Low CPU yet full DB pool | Waiting on connections/locks/queries | DB metrics, active transactions, N+1 queries |
| Rising heap + long GC pauses | High object retention, leaks, large bodies | Memory profiles, in-flight payloads, caches |
| Queue depth/age climbing steadily | Enqueue rate > worker throughput | Producer rates, worker capacity, TTLs |
| Dropping cache hit ratio | Key churn, miss storms, invalidations | Origin RPS, cache policies |
| Rising 429s | Rate limits engaging | Affected cohorts, fairness, error budgets |
| Rising 503s with saturation | Load shedding / overload | Rejected request counts, service health |
| Rising WAF challenges/blocks | Suspicious flows or rule false positives | Rule IDs, routes, user journeys, edge vs. origin |
| Rising egress/downstream API calls | Fan-out or cost exhaustion | Quotas, billing, jobs, service accounts |

**Maintain baselines by hour/day and business cycle.** Peak business hours differ wildly from overnight traffic. Never alert on DDoS off one static RPS threshold.

### Essential log/trace metadata

```text
time=2026-11-28T10:00:00Z
request_id=req-demo-008
route=/reports/export
principal=tenant-demo / role=report-viewer
response_status=429
waf_action=allow
admission_decision=rate_limited
app_processing_ms=0
source_zone=internet-via-edge
trace_id=trace-example-008
```

Illustrative records should log only metadata sufficient for investigation. **Never log raw tokens, passwords, personal data, or full payloads** into broadly readable logs. When recording IPs, user agents, or device IDs, apply privacy controls and retention policies.

## 8. Rate limiting: throttling by the right entity

**Rate limiting** caps requests or work "credits" over a time window across CDNs, WAFs, API gateways, reverse proxies, and applications.

### 8.1 Defining "who" is limited

Common limiting keys:

- **Authenticated user/account ID** for logged-in flows;
- **API key, client ID, or service identity** for integrations;
- **Tenant/project** for cross-customer fairness;
- **Session/device** where trustworthy and policy-aligned;
- **Source IP/CIDR** as a supplementary guardrail for unauthenticated traffic.

**An IP rarely maps to one user**: NAT/CGNAT, proxies, mobile carriers, VPNs, and public Wi-Fi collapse many users onto one IP. Tight per-IP limits risk locking out whole offices or neighborhoods. Conversely, keying off an unverified client-supplied header invites trivial spoofing.

When reading `X-Forwarded-For` or `Forwarded`, trust only entries set/verified by **trusted proxies** along an explicit proxy chain. Never trust arbitrary client headers for privilege or quota decisions.

### 8.2 Token bucket

Token buckets allow steady average traffic plus bounded bursts:

- The bucket holds at most `B` tokens.
- Tokens refill at `r` tokens/second.
- Each request consumes `c` tokens; costlier operations can cost more tokens.
- If tokens are insufficient, requests are rejected, briefly delayed, or handled per policy.

Token count update across interval Δt:

\[
tokens_{new} = \min(B,\ tokens_{old} + r \Delta t)
\]

**Example:** with max `20` tokens, refill `2 tokens/second`, and 1 token per lightweight request, a client can burst up to 20 requests from a full bucket yet cannot sustain above ~2 requests/second over time. This is an **educational example**, not a universal API setting.

### 8.3 Common algorithms

| Mechanism | Strengths | Limitations |
|---|---|---|
| **Fixed window counter** | Easy to explain and implement | Permits bursts across window boundaries |
| **Sliding window** | Smoother rate enforcement | Higher state storage or estimation error |
| **Token bucket** | Allows controlled bursts and weighted token costs | Requires consistent state and refill math |
| **Leaky bucket / queue shaping** | Smooths outbound processing pace | Adds latency; needs bounded queues |
| **Adaptive rate limit** | Adjusts dynamically to backend health | Requires reliable signals to avoid oscillation or false blocks |

With **multiple replicas**, independent per-node buckets multiply effective cluster capacity. Shared quotas require atomic counters, suitable consistency, or node-partitioned budgets. If the quota store fails, define **fail-open vs. fail-closed** per route criticality and safety needs.

### 8.4 Semantically accurate HTTP status codes

- **`429 Too Many Requests`:** client/principal exceeded rate policy. May include an appropriate `Retry-After`.
- **`503 Service Unavailable`:** system temporarily overloaded or under maintenance; may include `Retry-After` when recovery is estimable.
- **`413 Content Too Large`:** request payload exceeds server size limits.
- **`408 Request Timeout`** or equivalent connection closure: client failed to finish sending within server limits; exact code depends on layer.

No single HTTP code covers all defenses. **Client retries must use jitter, exponential backoff, finite attempts, and deadlines**; immediate universal retries turn transient overload into retry storms.

## 9. Concurrency limits, backpressure, and load shedding

Rate limits govern **arrival rate**, not **simultaneous resource retention**. Slow endpoints can pile up thousands of active requests even at modest RPS. Combine them with:

### 9.1 Concurrency limits

Cap active in-flight requests/jobs globally, per route, per tenant, or per dependency. Once saturated, new requests receive `429`/`503` or wait briefly in a **bounded queue** depending on design.

- Lightweight report viewing can use a separate pool from CPU-heavy report generation.
- Incident-management traffic may warrant a **reserved capacity pool** so operators stay in control under load.
- Background workers can cap concurrency tightly for DB-heavy tasks.

### 9.2 Backpressure

**Backpressure** signals from saturated consumers back to producers to slow work creation. For instance, when a bounded job queue nears capacity, the submission API rejects new jobs rather than appending into an infinite queue.

**Infinite queues add zero processing capacity.** They merely delay failures, bloat memory/storage, and push latency past tolerable bounds. Monitor both **queue depth** and **oldest-item age**.

### 9.3 Load shedding

**Load shedding** intentionally drops a portion of traffic during overload to shield critical requests and avoid cascading collapse. It should be **predictable and fair**:

- Preserve service health and operational control.
- Prioritize essential flows per approved business policies.
- Reject early, before requests grab DB connections and trigger downstream calls.
- Return concise, consistent errors with safe retry guidance where appropriate.
- Measure shed rates per tenant/route to spot unfairness.

### Request admission flow model

```mermaid
flowchart TD
    A["Request hits gateway/app"] --> B{"Valid input and identity?"}
    B -- "No" --> X["Reject per validation/auth policy"]
    B -- "Yes" --> C{"Rate / cost budget available?"}
    C -- "No" --> R["429 / quota response + log"]
    C -- "Yes" --> D{"Concurrency / downstream budget available?"}
    D -- "No" --> S["503 or bounded wait / load shedding"]
    D -- "Yes" --> E["Admit request, set deadline"]
    E --> F{"Dependencies healthy?"}
    F -- "No" --> G["Fallback/circuit breaker or controlled error"]
    F -- "Yes" --> H["Execute within resource caps"]
    H --> I["Complete / release all permits"]
    G --> I
```

This diagram is conceptual; when coordinating rate and concurrency budgets across layers, ensure **token/permit release and reservation rollback** run cleanly on every error path to prevent control-resource leaks.

## 10. Timeouts, cancellation, and hard caps

### 10.1 Multi-layer deadlines

Align deadlines consistently across tiers:

- Edge/load balancer: header/body/idle timeouts and total wait limits.
- API gateway: request timeouts plus body and stream caps.
- Application: service-level deadlines and task cancellation.
- Database: query timeouts, transaction timeouts, connection acquisition timeouts.
- Downstream HTTP: connect/read/overall timeouts and retry budgets.

If the gateway times out after 10 seconds yet the backend runs the job for 90 seconds because cancellation never propagated, resources remain tied up **after the client stopped waiting**. Propagate deadlines across services and honor cancellation wherever supported.

**Overly short timeouts cause outages too**, especially for uploads, streams, valid reports, or slow links. Classify endpoints and measure real serving times.

### 10.2 Input size and complexity bounds

| Bound type | What it protects against | Risk if missing |
|---|---|---|
| Max request body / upload size | Oversized bodies and retained memory | Parser/heap/temp-disk exhaustion |
| Max header size/count | Excessive header parsing cost | Edge/proxy memory/CPU pressure |
| Max JSON nesting/array size | Huge parsed objects | Excessive CPU, recursion, and allocations |
| Max page size / result count | Massive queries and payloads | DB/memory/network exhaustion |
| Max graph/search depth | High-complexity operations | Fan-out and query explosion |
| Max archive expanded size | Decompression bombs | Disk/memory exhaustion |
| Max active uploads/streams | Fair socket/worker sharing | Socket/file-descriptor exhaustion |
| Max jobs / tenant | Unbounded async queues | Queue/worker/storage cost exhaustion |
| Downstream fan-out cap | Single call multiplying backend calls | Cascading overload and cost spikes |

Not every bound fits in a WAF: for instance, "total DB query cost" is known only inside the app or data tier. Place controls **where sufficient context exists**.

## 11. Caching, CDNs, and serving when backends saturate

**CDNs and caching** absorb huge volumes of identical requests without touching the origin. Yet caching has blind spots:

- Endpoints serving personal data, cookies/tokens, or writes generally **must not be publicly cached**.
- Varying URL query strings explode cache keys and trigger cache misses.
- Overly short or synchronized cache TTL expirations trigger **thundering herds** onto backends.
- CPU-heavy one-off responses rarely benefit from caching.
- Stale data may be unacceptable for financial statements or auth checks.

### Supporting techniques

- **Context-aware cache controls:** set `public`/`private`/`no-store`, cache keys, and TTLs per data rules.
- **Request coalescing / single-flight:** collapse concurrent misses for the same key into one backend fetch where safe.
- **Stale-while-revalidate / stale-if-error:** serve bounded stale copies for eligible content when backends slow down.
- **Pre-computation:** generate costly reports on schedule or on data change instead of per live request.
- **Graceful degradation:** temporarily hide non-essential widgets/analytics to preserve core login and transactions.

**Caching never replaces rate limiting.** Callers can request unique keys or uncacheable endpoints; keep monitoring origin RPS, cache hit ratios, and cost per request.

## 12. Circuit breakers, retries, and avoiding cascading overload

One slow dependency easily triggers cascading failure:

```mermaid
sequenceDiagram
    autonumber
    participant U as Client
    participant A as API
    participant D as Database / Downstream
    participant Q as Queue / Worker
    U->>A: Legitimate request
    A->>D: Query / call
    Note over D: Dependency slow / pool near full
    D-->>A: Delay or timeout
    A->>A: Unbudgeted retry (anti-pattern)
    A->>D: Sends extra calls
    Note over A,D: In-flight piles up, pressure spreads
    A-->>U: Timeout or error
    Note over A,Q: Defenses: deadlines, circuit breakers, bounded queues
```

A **circuit breaker** trips open when downstream error rates or latency breach policy, temporarily blocking new calls so the dependency can recover. After a cool-down interval, it enters half-open state to probe with limited test calls.

Key notes:

- Circuit breakers do not cure bad downstream data/logic; pair them with **fallbacks or graceful errors**.
- Retry only when operations are **safe/idempotent or carry an idempotency key** and deadline budget remains.
- Enforce retry budgets and backoff with jitter; prevent stacked retries across multiple layers.
- Cancel downstream work when callers disconnect or time out where feasible.
- Trim error payloads; avoid stack traces and verbose logging under high load.

An autoscaled tier still fails if the database or partner API **cannot scale alongside it**. Adding API replicas can actually **accelerate** database connection exhaustion unless guarded.

## 13. Roles of WAFs, CDNs, firewalls, IDS/IPS, and segmentation

No single layer stops all forms of resource exhaustion.

| Layer | What it helps with | What not to expect from it |
|---|---|---|
| **CDN / DDoS provider** | Absorbs volumetric floods, caches, edge rates/challenges | Knowing exact DB query costs or business authorization |
| **WAF** | HTTP inspection, per-route rules, bot signals, limits, challenges | Reliably separating costly vs. valid calls without app context |
| **L3/L4 firewall / ACL** | Zone boundaries, protocols, IPs/ports, sessions | Evaluating complexity of `/reports/export` |
| **API gateway** | Quotas, per-client policies, auth, payload limits, concurrency | Preventing DB saturation if backends lack budgets |
| **IDS/NDR** | Network behavior visibility, anomalies, correlation | Proving DDoS from one isolated signature |
| **IPS** | Inline drops/blocks per policy | Blocking valid-looking overload requests or zero false positives |
| **DNS security** | Protects resolvers, controls target names, detects indicators | Stopping HTTP overloads against public endpoints |
| **NAC / VPN / Wi-Fi** | Ties sources to identities/zones; segments guest/staff | Stopping authorized users from abusing heavy APIs |
| **Cloud network controls** | SGs/NACLs, routes, private endpoints, egress controls | Automatically bounding app CPU/DB costs |
| **Runtime / application** | Cost budgets, concurrency, validation, timeouts, authorization | Absorbing volumetric floods exceeding the uplink |
| **Database / queues** | Query budgets, pool caps, worker/job quotas | Stopping threats ahead of the application |

**Restricting origin reachability:** if services should only flow via CDN/WAF, use network source rules, origin auth, or tunnels to stop **direct-to-origin bypasses**, while preserving authorized management, health-check, and incident-response paths.

### HTTP/2, HTTP/3, and encrypted traffic

- **HTTP/2** multiplexes streams on one connection; cap concurrent streams/requests rather than counting TCP sockets alone.
- **HTTP/3/QUIC** runs over UDP; TCP-only L4 controls miss full request semantics.
- A WAF inspecting HTTP payloads must sit where requests can be inspected post-decryption per TLS architecture and policy.
- Proxies/NATs funnel many requests down shared connections; per-IP blocking causes collateral harm.
- Private/CDN/alternate edges require full inventory and **origin reachability** testing.

## 14. Detection: spotting overload before total collapse

Avoid alerting solely on one fixed "RPS > N" rule. Combine **resource utilization**, **service quality**, **per-route/principal anomalies**, and **business context**.

### Signals along the chain

```text
Edge / WAF:
  request rate per route/identity
  bot/challenge signals and rule hits
  cache hit/miss and origin requests

Load balancer / App:
  active and queued requests
  p50/p95/p99 latency and error rate
  429/503 counts and admission decisions
  CPU, heap, GC, worker/event loop utilization

Database / Dependencies:
  connection pool active/idle/waiters
  query latency, lock waits, slow queries
  downstream timeouts and retry counts

Business / Security:
  successful transactions and login rates
  affected tenant/user cohorts
  network flow patterns and egress
  config/deploy and on-call change windows
```

### Useful alert combinations

| Correlated condition | Analytical action |
|---|---|
| Rising RPS + rising p99 + high DB pool waits | Isolate costly endpoints and queries/transactions |
| Flat RPS + rising latency right after deploy | Investigate regression/dependencies instead of assuming DDoS |
| Heavy edge challenges with calm origin | Evaluate edge rule effectiveness and false positives |
| 503 spikes + rising queue age | Check admission/backpressure; shed low-priority tasks |
| Cache hit plunge + rising origin CPU | Inspect cache keys, TTLs, invalidations, dynamic routes |
| Single tenant burning excess jobs/cost | Audit fairness and enforce contractual quotas |
| Many clients retrying after downstream errors | Break retry storms; enforce deadlines and backoff |
| Sensors/metrics go silent mid-incident | Investigate telemetry gaps; "no alerts" never proves safety |

**High 429 rates can indicate defenses working**, yet if real users are locked out, that is also an outage to resolve. Always monitor **legitimate user success rates**, not just block counts.

## 15. Root-cause triage map

When alerts fire, start from the saturated resource:

| Symptom | First question | Remediation path |
|---|---|---|
| Network saturated | Is the uplink/edge full, or the origin? | Engage provider/CDN/scrubbing and network team |
| CPU saturated | Which route/function burns CPU time? | Profile, cut per-call cost, cap concurrency/rate |
| Heap/GC saturated | Are bodies/caches/queues holding excess data? | Size caps, streaming, lower in-flight work, memory diagnostics |
| Thread/connection pool full | What are requests waiting on? | Deadlines, connection caps, investigate downstream |
| DB connections exhausted | Are pool waits and slow queries rising? | Query budgets, lower concurrency, indexes/timeouts |
| Queue backlog growing | Do producers outpace workers? | Backpressure, quotas, bounded queues |
| External quota/cost climbing | Which endpoint drives fan-out? | Per-operation cost caps, IAM/API rate limits |
| Response bytes surging | Which endpoint returns huge payloads? | Pagination, size caps, caching, authorization |
| Login latency climbing | IdP, password hashing, or bot load? | Layered auth rate limits, reserved capacity, anti-abuse |

**Evidence to preserve:** time-aligned traces/metrics, WAF and gateway policies, recent releases, flow logs, authenticated principals, DB metrics, and redacted sample request IDs. Never capture full sensitive request bodies purely for quick triage.

## 16. Incident response procedure when application-layer DDoS is suspected

### Phase 1 — Confirm and triage

1. Identify affected **services, routes, and user cohorts**.
2. Check baselines and business calendars: campaigns, events, backups, deploys, scheduled jobs.
3. Read edge/WAF, ingress, app, DB, and dependency metrics—not just IP addresses.
4. Check network/routing: is this upstream volumetric saturation or backend resource exhaustion?
5. Assign severity based on real impact and confidence; never label "confirmed DDoS" without evidence.

### Phase 2 — Preserve critical paths and shed load

- Protect essential transaction routes and management access.
- Enable/tune **rate/concurrency/cost limits** at the right tier per approved playbooks.
- Apply **scoped** WAF/CDN challenges or bot rules; avoid blanket blocks on huge NAT IPs.
- Move heavy processing async into **bounded queues**, or temporarily disable secondary features per procedure.
- Tune timeouts, circuit breakers, and retry budgets to stop cascading collapse.
- When network bandwidth saturates, coordinate upstream ISP/DDoS providers; origin rules cannot clear pre-origin congestion.
- Before scaling replicas, verify DB/cache/queue bottlenecks and financial quotas.

### Phase 3 — Monitor collateral impact

After every rule change, check:

- Legitimate transaction success rates: login, checkout, core APIs.
- 429/403/503s by route, tenant, and authorized client types.
- p95/p99, worker/DB pools, queue age, memory, cache hit ratios.
- WAF challenge pass/fail rates and potential origin bypasses.
- Any falsely blocked teams/cohorts, while keeping log PII protections intact.

If a new rule worsens the incident, execute change-controlled rollback. Record exactly who changed what, when, why, and scope.

### Phase 4 — Recovery and post-incident learning

- Confirm recovery via **application health and business metrics**, not simply "lower RPS."
- Gradually relax quotas and remove temporary emergency measures while preserving proven baseline caps.
- Reconcile traces, logs, and change events to identify the **true resource bottleneck**.
- Review code, proxy configs, pools, queues, caching, autoscaling, and dependencies.
- Update playbooks, policy ownership, rollback procedures, and controlled capacity-test schedules.

## 17. Case study: summary reports saturating the database pool

**Synthetic scenario:** a reporting service exposes three routes:

- `GET /health`: returns lightweight status, barely touches DB.
- `GET /reports/summary`: cached; queries DB only on cache miss.
- `POST /reports/export`: builds large reports via multiple queries and file writes.

Normally the system serves ~`200 requests/second` across all routes with `0.4 seconds` average residence time. During a heavy wave including concurrent exports, latency climbs to `2 seconds`.

### Illustrative quantitative analysis

Assuming steady-state throughput **holds at `200 requests/second`**:

\[
L_{before}=200\times0.4=80
\]

\[
L_{after}=200\times2=400
\]

Average in-flight waiting or active requests jump **5x** even at identical completion throughput. In reality, once the DB pool fills, throughput drops and queues grow without bound, breaking steady-state assumptions. Also measure **pool waiters, queue age, and DB query times**.

### Mitigation design

| Control point | Change | Goal |
|---|---|---|
| API gateway | Per-tenant/API-key and per-route rate limits | Prevent one customer from monopolizing shared resources |
| Application | Cap concurrent exports and enforce request deadlines | Reduce heavy tasks pinning DB connections |
| Export jobs | Bounded async queue, max pending per tenant | Prevent unbounded queue growth |
| Database | Query timeouts, pool budgets, indexes, query tuning | Shrink connection hold times |
| Cache | Caching/single-flight for eligible summaries | Eliminate redundant identical queries |
| WAF/CDN | Edge filtering of clear automated abuse | Trim junk reaching origin |
| Observability | Route-level latency, export queues, DB waits, business success | Pinpoint real impact and verify fixes |

**Tradeoff:** setting export limits too tight may block finance teams during month-end close. Tie quotas to SLAs, tenants, and job states, returning job status and fair retry schedules rather than opaque errors.

### Signs confirming the fix worked

- Database pool waits fall with no continuously growing queue.
- p95/p99 on core transactional routes return within SLO targets.
- Export creation returns progress/status IDs instead of holding HTTP connections open excessively.
- Task completion rates and cross-tenant fairness improve.
- Legitimate users do not suffer runaway 429/503 errors.

## 18. Designing admission control inside the application

**Admission control** decides whether an incoming request may start resource-intensive work—vital when WAFs lack deep backend context.

### Service-layer pseudocode

```text
onRequest(request):
    identity = authenticate(request)
    resource = authorize(identity, request)

    estimatedCost = classifyOperation(resource, request.route)
    enforceInputLimits(request)
    enforceTenantQuota(identity.tenant, estimatedCost)

    if not rateBudget.tryAcquire(identity, estimatedCost):
        return 429 with safe retry guidance

    permit = concurrencyBudget.tryAcquire(request.route, identity.tenant)
    if permit is unavailable:
        return 503 or 429 according to overload policy

    try:
        deadline = chooseDeadline(request.route)
        result = executeWithDeadlineAndResourceCaps(request, deadline)
        return result
    finally:
        release(permit)
        recordSafeMetricsAndDecision()
```

`tryAcquire`, `release`, and `enforce...` are **pseudo-interfaces**, not a specific library. Production implementations must handle quota-store failures, permit leaks, cancellation, reservations, and retries. Never refund "spent tokens" inconsistently or let callers swap identity keys arbitrarily.

### Java: minimal concurrency gate

This snippet focuses solely on **bounding concurrent execution**, not a full HTTP filter, rate limiter, or distributed coordinator.

```java
import java.util.concurrent.Semaphore;

public final class ExportAdmissionGate {
    private final Semaphore slots = new Semaphore(8, true);

    public <T> T runIfCapacity(CheckedTask<T> task) throws Exception {
        if (!slots.tryAcquire()) {
            throw new CapacityRejectedException("Export capacity is full");
        }
        try {
            return task.run();
        } finally {
            slots.release();
        }
    }

    @FunctionalInterface
    public interface CheckedTask<T> {
        T run() throws Exception;
    }

    public static final class CapacityRejectedException
            extends RuntimeException {
        public CapacityRejectedException(String message) {
            super(message);
        }
    }
}
```

**Limitations of this snippet:**

- `8` is purely illustrative; calibrate from measured capacity rather than hardcoding in production.
- A `Semaphore` bounds concurrency **within one JVM instance**; across 10 replicas, total slots reach 80 without cluster-wide coordination.
- The code omits deadlines, authentication, per-tenant fairness, HTTP status mapping, tracing, and async handoffs.
- Hanging tasks hold permits forever without internal timeouts/cancellation.
- Never block indefinitely waiting for a permit; non-blocking `tryAcquire()` enables fast rejection.
- If `task` spawns downstream async work, permits must guard the **true resource lifecycle**, not merely job submission time.

### Placing rate limits thoughtfully

| Location | Available context | Recommended controls |
|---|---|---|
| CDN/WAF | IP/ASN/bot signals, URLs, edge capacity | Burst protection and edge anomaly/challenge rules |
| API gateway | Authenticated principal, tenant, API key, route | Per-client/route quotas and rate caps |
| Application | True operation cost, permissions, jobs | Concurrency, per-operation budgets, deadlines |
| Database | Queries/transactions, connection pools | Timeouts, query cost caps, pool isolation |
| Job workers | Pending jobs, per-tenant queues, external quotas | Bounded queues, worker slots, token budgets |

Never place **every limit in one tier**: WAFs alone do not know DB query cost; backend-only limits act too late when upstream saturates.

## 19. Safe testing without causing real outages

Evaluate resilience via **unit/integration tests, quota simulations, low-capacity checks, and isolated staging**, rather than blasting heavy traffic across the Internet or production.

### Behavioral test scenarios

```gherkin
Feature: Application resource budgets protect availability

  Scenario: Expensive requests have a tenant quota
    Given tenant A has consumed its permitted export budget
    When tenant A requests another export
    Then the new export is rejected with the documented quota response
    And no database-intensive export begins
    And the decision is recorded without sensitive payloads

  Scenario: Lightweight requests remain available
    Given the export concurrency gate is full in a test environment
    When an authorized user requests a lightweight status endpoint
    Then the status endpoint is served within its defined budget
    And no export slot is required for that endpoint

  Scenario: Input size is bounded
    Given the API accepts report filters with a documented maximum size
    When a request exceeds that maximum size
    Then validation rejects the request before expensive processing
    And no unbounded job or query is created

  Scenario: Downstream timeout releases capacity
    Given a stubbed downstream dependency does not respond
    When an admitted task exceeds its deadline
    Then the task returns a controlled failure
    And its concurrency permit is eventually released
    And a timeout metric is emitted

  Scenario: Retry behavior is bounded
    Given a dependency returns a retriable temporary error
    When the client retry policy runs in the test
    Then the configured retry budget and deadline are enforced
    And no unbounded retry loop is created
```

### Passing criteria

- Over-quota requests never spawn unintended heavy DB queries or jobs.
- Full queues/pools **fail fast** with clear responses instead of queuing infinitely.
- Permits/connections release cleanly on success, failure, timeout, and cancellation.
- Essential routes retain capacity while secondary features saturate in tests.
- Error messages and shared logs leak zero sensitive data.
- All test thresholds are declared upfront and run in **authorized, load-capped environments**.

### Building repeatable test suites

1. Use fake clocks or simulators to verify token buckets, fixed windows, and retry budgets.
2. Inject controlled latency via downstream stubs to test deadlines and circuit breakers.
3. Use small test DBs and mock queries to verify pagination, row caps, and max concurrency.
4. Test per-tenant isolation with synthetic IDs, verifying no tenant bypasses quotas by forging untrusted headers.
5. Compare metrics before/after policy updates, including legitimate user pass rates.
6. Record WAF policy, gateway policy, and app build versions alongside results.

Never exceed authorized test capacity or send heavy traffic at unapproved systems. Controlled behavioral simulations verify **nearly all policy logic**; full-scale capacity drills require dedicated runbooks, owners, abort limits, and recovery plans.

## 20. Threat modeling resource exhaustion

A concise threat statement:

> A reporting API allows any account to trigger multiple complex jobs concurrently without per-tenant quotas, job caps, or deadlines. If workload arrivals exceed capacity, database pools and queues fill up, slowing or failing legitimate transactions. Mitigate via per-tenant cost/concurrency controls, bounded queues, query timeouts, ingress WAF/rate limiting, and business SLO monitoring.

### STRIDE across trust boundaries

| STRIDE category | Relation to resource exhaustion | Relevant defenses |
|---|---|---|
| **Spoofing** | Clients forge identities or IPs to evade quotas | Authentication, scoped tokens, trusted proxy chains |
| **Tampering** | Altering limit, queue, WAF, or autoscaling configs | RBAC, IaC code review, policy auditing |
| **Repudiation** | Inability to trace who spawned jobs or raised quotas | Request IDs, principal audits, change tracking |
| **Information Disclosure** | Overloaded app leaks paths, tokens, or stack traces in errors | Clean error handling, log redaction, disable debug dumps |
| **Denial of Service** | Exhausting CPU, DB, memory, queues, sockets, or spend | Admission control, timeouts, cost caps, CDN/WAF |
| **Elevation of Privilege** | Abusing app logic or broad cloud IAM to alter quotas/permissions | Authorization, identity isolation, least privilege |

**Resource exhaustion is an availability threat**, yet tightly intersects identity and network controls. Requests from a VPN or shared subnet are not automatically benign: insiders, compromised services, or buggy jobs can overload apps too.

### Asset-based risk evaluation

A real-time reporting endpoint on a payments platform carries higher **impact** than a non-critical catalog search. Severity also depends on:

- Business SLOs and critical operating windows;
- Resource isolation across routes and tenants;
- Sensitive data exposure or disruptions to auth/recovery flows;
- Recovery time once jobs, queues, or databases saturate;
- Scaling speed and financial cost under autoscaling;
- Whether shedding mechanisms negatively impact legitimate users.

## 21. Common misconceptions

**"DDoS always requires massive Mbps."** False. Costly operations can exhaust DB connections or CPU at modest network bandwidth.

**"Just adding replicas solves resource exhaustion."** Not always. Shared DBs, caches, queues, or downstream quotas often bottleneck—and scaling APIs can saturate them faster.

**"Enabling a WAF blocks all heavy requests."** WAFs see HTTP surfaces without full DB query or transaction costs. Applications still need cost budgets and concurrency limits.

**"Per-IP rate limits are always fair."** No. One IP can front many users via NAT/CGNAT/VPNs, and source IP is not authenticated identity.

**"Timeouts only belong at the gateway."** No. If backends keep running after the gateway times out to the client, resources stay pinned. Propagate deadlines and cancellation across tiers.

**"Queuing everything prevents DDoS."** Unbounded queues exhaust memory/storage and delay jobs indefinitely. Enforce bounds, TTLs, quotas, and backpressure.

**"Returning 429 means the system is safe."** Rate limiters protect capacity while breaking user experience if keys or thresholds are wrong. Measure business success and false positives.

**"No IDS alerts means no DoS."** False. Legitimate load spikes, cache miss storms, or costly endpoints can topple apps without matching packet signatures.

**"Blocking suspicious IPs is enough."** Attacks span many sources or shared IPs; edge policies should fuse identity, behavior, route, and cost to avoid collateral damage.

**"Infinite autoscaling is a resilience strategy."** No. Provider quotas, upstream links, data-tier limits, and cloud budgets are finite; enforce cost guardrails.

## 22. Comprehensive exercise with suggested answers

**Prompt:** `document-service` exposes three operations:

- View metadata (lightweight, usually cached).
- Full-text search (potentially CPU/DB heavy).
- Export PDF (CPU-, memory-, and storage-heavy; queued asynchronously).

One morning, `/search` requests spike and p99 latency hits 8 seconds. App CPU sits at 45%, yet the DB connection pool is nearly full and pending export jobs are piling up. The WAF shows no clear volumetric attack signs.

### Questions

1. Why can't you conclude "there is no DDoS" just because CPU is 45% and WAF alerts are low?
2. Which two resources show clear saturation signs?
3. Where should rate, concurrency, and quota controls be placed across tiers?
4. Propose two short-term mitigations and three long-term architectural improvements.
5. How do you ensure legitimate users still complete essential actions?
6. What evidence is needed to separate a legitimate surge, retry storm, regression, and abuse?

### Suggested answers

**(1)** CPU does not reflect every bottleneck; DB pools and job queues can fill independently. WAFs lack visibility into search/export costs, and syntactically valid traffic can still exhaust backends.

**(2)** Database connection/pool wait times and the export queue backlog. Also measure DB wait durations, queue age, and active worker counts.

**(3)** Edge/WAF filters blatant invalid traffic; API gateway enforces per-tenant/identity quotas; application bounds search depth, query time, and export concurrency; DB enforces pool/query budgets; workers enforce bounded queues.

**(4)** Short-term: tighten search/export concurrency and enable graceful load shedding for secondary features; audit client retries. Long-term: optimize queries and indexes, add caching/single-flight where valid, enforce quota-bound async jobs with idempotency, and build per-tenant cost dashboards.

**(5)** Reserve isolated resources for essential routes, differentiate thresholds by operation cost and contracts, return clear errors with safe retry guidance, and track conversion/success across user segments.

**(6)** Per-route and per-principal traces/metrics, DB slow-query/pool stats, gateway RPS, WAF signals, release/change tickets, retry logs, cache hit ratios, marketing schedules, and sensor coverage. Never declare "attack" from a single spike.

## 23. Resource exhaustion defense checklist

- [ ] Catalog endpoints alongside their **processing costs** (CPU, memory, DB, I/O, jobs, downstream calls).
- [ ] Baseline RPS, p95/p99 latency, 429/503s, CPU/GC, connection pools, queue age, and business success.
- [ ] Key rate limits on user/API-key/tenant identity rather than IP alone whenever trusted identity exists.
- [ ] Enforce global, per-route, and heavy-operation concurrency caps.
- [ ] Bound large/complex inputs with body size, depth, page size, result count, and query time caps.
- [ ] Bound job queues with max depth, max age/TTL, per-tenant quotas, idempotency, and worker budgets.
- [ ] Align timeouts, cancellation, circuit breakers, and retry budgets across gateway, app, DB, and dependencies.
- [ ] Support graceful degradation or deferral of secondary operations to shield critical services.
- [ ] Configure cache/CDN keys, TTLs, access rules, single-flight, and safe stale policies properly.
- [ ] Test WAF/CDN rate limits and challenges to avoid harming shared NATs or real users.
- [ ] Prevent direct or private bypasses around edge policies toward origins.
- [ ] Account for HTTP/2 streams, HTTP/3/QUIC, IPv4/IPv6, VPN split tunneling, and cloud routes.
- [ ] Align ingress/egress controls, firewalls, NAC, DNS, IDS/IPS, segmentation, and cloud IAM with app budgets.
- [ ] Maintain escalation procedures with upstream DDoS providers for pre-origin saturation.
- [ ] Maintain per-route/tenant dashboards, log redaction, saturation alerts, and missing-telemetry alerts.
- [ ] Assign owners, rationale, versions, review dates, and rollback plans to all limits, policies, and exceptions.
- [ ] Validate in lab/staging including negative tests, cancellation, quota-store failures, and tenant fairness.
- [ ] Maintain triage runbooks, authorized load-shedding steps, comms templates, and post-incident reviews.

## Conclusion

**Application resource exhaustion** threatens availability without necessarily saturating network links. Effective defense starts by understanding **how much work each request creates**, which resources are finite, and what breaks when users, bots, or internal bugs exceed serving budgets. Resilient architectures combine **WAFs/CDNs, firewalls and segmentation, authentication, rate/cost/concurrency limits, bounded queues, deadlines, caching, circuit breakers, budgeted autoscaling, and multi-layer telemetry**. The ultimate objective is not merely blocking suspicious traffic, but **keeping critical services available and allocating resources fairly to legitimate users**.

**Further reading:** OWASP *Denial of Service Cheat Sheet* and OWASP API Security Top 10 **API4: Unrestricted Resource Consumption**; NIST SP 800-61 (*Incident Response*), NIST SP 800-94 (*Intrusion Detection and Prevention Systems*); RFC 9110 (*HTTP Semantics*), RFC 6585 (including HTTP `429`), RFC 9113 (HTTP/2); operational references on RED/USE, backpressure, and Little's Law. Specific thresholds must be measured, tested, and calibrated against your organization's actual runtimes, cloud providers, reverse proxies, data patterns, and SLOs.
