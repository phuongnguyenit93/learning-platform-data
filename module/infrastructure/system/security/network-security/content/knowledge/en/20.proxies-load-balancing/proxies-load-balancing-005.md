# Health Checks and Their Availability Impact on Proxies, Reverse Proxies, and Load Balancers

An API system runs three application servers behind a load balancer (LB). One server still accepts TCP connections on port `8080`, yet its application requests return `500` because worker threads are wedged. If the LB checks only TCP reachability, it will keep routing traffic to that broken server. Conversely, if the health check probes every dependency too aggressively, a shared database hiccup can cause **all three servers to be marked unhealthy simultaneously**, even when the app could still serve cached pages or unaffected endpoints.

A **health check** is a mechanism that observes an endpoint or backend against predefined conditions to decide **whether to keep routing traffic to it**. It directly affects **availability, latency, error rates, capacity, failover, and recovery speed**. Well-designed health checks isolate genuinely broken nodes; poorly designed ones can trigger a larger outage than the initial fault.

Within the **Proxies, Reverse Proxies, and Load Balancing** chapter, this lesson belongs to the **SECURITY_NETWORK_SECURITY** module: defense-in-depth networking, segmentation, firewalls, VPNs, IDS/IPS, connection authentication, monitoring, and secure architecture. Health checking is not user authentication or an IDS, yet it sits right on the **traffic-forwarding boundary** and affects the reliability of security infrastructure itself. An over-exposed health endpoint or manipulated probe can misroute LB traffic; a health checker blocked from reaching backends can knock healthy servers out of service.

After completing this lesson, you will be able to:

1. Distinguish **active and passive health checks**, **liveness**, **readiness**, **startup**, and **synthetic end-to-end checks**.
2. Choose probes across TCP, HTTP/HTTPS, gRPC, and app logic; interpret `200` status codes, timeouts, TCP connects, and TLS certificate validation.
3. Explain how `interval`, `timeout`, **failure threshold**, **success threshold**, slow start, and hysteresis shape fault detection and recovery.
4. Design side-effect-free health endpoints that leak no secrets, enforce clear timeouts/budgets, and reflect genuine serving readiness.
5. Understand how LBs remove backends from **new connections/requests** while active connections require dedicated **draining/graceful shutdown**.
6. Keep services resilient across single-node faults, zone failures, overload, or shared-dependency outages while avoiding **cascading failures**.
7. Read HAProxy, NGINX, and Kubernetes probe examples and recognize behavioral differences across platforms and cloud providers.
8. Evaluate availability via capacity planning, SLI/SLOs, monitoring, runbooks, and positive/negative lab testing.

> **Conventions:** IP addresses `10.20.40.x`, `.example.test` hostnames, and `/live`, `/ready`, `/startup` paths are illustrative for learning. Sample configs are starting points; never copy them to production without verifying product versions, network paths, authentication policies, backend capacity, and rollback plans.

## 1. Where Do Health Checks Fit in Architecture?

A reverse proxy or L7 load balancer accepts client requests, selects a backend from a **pool/target group**, and forwards the request. An L4 load balancer picks targets for TCP/UDP flows or product-defined forwarding units.

```mermaid
flowchart LR
    C["Clients"] -->|"HTTPS requests"| L["Reverse proxy / LB"]
    L -->|"New traffic if healthy"| A["App node A"]
    L -->|"New traffic if healthy"| B["App node B"]
    L -->|"New traffic if healthy"| D["App node C"]
    L -.->|"Active probes"| A
    L -.->|"Active probes"| B
    L -.->|"Active probes"| D
    A --> S["Shared dependencies<br/>DB / Cache / Queue"]
    B --> S
    D --> S
    M["Metrics / logs / alerts"] -.-> L
    M -.-> A
```

With active checks, the LB polls periodically and tracks per-target **health state**. When a target fails criteria, the LB stops picking it for new traffic. However:

- Health checks do not fix broken applications by themselves.
- Healthy status **does not guarantee every request succeeds**.
- Unhealthy status does not mean the host powered off; the LB itself may have lost network access or a dependency failed.
- Existing connections may continue, reset, or drain depending on protocol and LB behavior.
- Each LB/controller instance may maintain independent health state; nodes do not always observe identical health at the exact same instant.

### 1.1. A Health Check Is a Measurement, Not "Absolute Truth"

When an LB sends `GET /ready`, it tests **one condition from one vantage point** at a point in time. It does not verify every API route, tenant, database query, or client HTTPS path.

For example:

```text
LB → App :8080 /ready = 200 OK
Client → LB → App /orders/checkout = 500
```

This happens if `/ready` checks only the event loop/HTTP handler while `/orders/checkout` calls a broken payment provider. No single probe covers everything; combine **target health, request error metrics, and end-to-end synthetic monitoring**.

### 1.2. Service Availability Differs from Process Status

A process can be:

1. **Alive:** running and able to answer a basic check.
2. **Ready:** capable of accepting traffic for a defined set of capabilities.
3. **Serving successfully:** live requests meet error and latency SLOs.
4. **Healthy from a specific LB:** that LB's probes reach it across its network path.

These four states are related yet distinct. An app may be alive yet unready; ready yet slow or failing business logic; or completely healthy locally while an LB marks it down because a firewall blocks the health checker's IP.

## 2. Health Check Types to Distinguish

### 2.1. Active Health Checks

An **active check** is a **proactive** periodic test executed even with zero user traffic.

```text
          t=0        t=5s       t=10s       t=15s
LB        GET /ready GET /ready  GET /ready  GET /ready
App A       200        200         503         503
App B       200        200         200         200
```

**Pros:** detects dead or unready backends even during low traffic; inspects exact paths, status codes, TLS, and response bodies where supported.

**Limitations:** adds periodic probe load; captures only point-in-time snapshots; misleads if the probe path diverges from real app paths; long intervals delay detection.

### 2.2. Passive Health Checks

A **passive check** observes **live traffic outcomes** sent to backends: connection errors, timeouts, resets, or configured HTTP errors.

Example:

```text
Client 1 ──> LB ──> App A : connection refused
Client 2 ──> LB ──> App A : timeout
Client 3 ──> LB ──> App A : timeout
                         └─> LB may mark App A unavailable
```

**Pros:** reflects real traffic without needing a separate probe endpoint; catches failures that shallow probes miss.

**Limitations:**

- Without live traffic, there is no signal to detect failures or trigger recovery.
- Business statuses like HTTP `409`, `422`, `429`, or even `500` carry varying meanings per API.
- If the LB counts all `5xx` as backend failures, a shared DB error can **evict every target from the pool**.
- Penalty durations, retries, probation, and failure counts vary widely by product.

### 2.3. Combining Active + Passive

A resilient design often:

- Uses active checks for **new-traffic eligibility**.
- Uses passive signals for **live-request failures**, tuned carefully to error semantics.
- Tracks SLIs/service metrics for **request success rates and latency**.
- Runs external synthetic probes from one or more vantage points to catch issues invisible to internal LBs.

Never assume active + passive is automatically superior: if both emit uncoordinated false positives, combining them poorly can increase flapping.

### 2.4. Liveness, Readiness, and Startup

| Type | Core question | Typical action | What to avoid |
|---|---|---|---|
| **Liveness** | Can the process keep running, or is it wedged and needing restart? | Orchestrator restarts container after threshold failures | Coupling directly to a flaky shared DB and restarting every Pod |
| **Readiness** | Can this instance **accept new traffic** per criteria? | LB/orchestrator removes target from endpoint list | Reporting ready before critical initialization finishes |
| **Startup** | Has the app finished initial startup? | Delays liveness/readiness evaluation during startup | Setting window too short, causing restart loops on slow boots |
| **Synthetic end-to-end** | From a user's perspective, do business flows succeed? | Alerts/SLO tracking; optional policy triggers by design | Executing real side-effecting production transactions without test isolation |

**Liveness is not readiness.** If the database blips for a few seconds while the app can recover, mass-restarting processes adds connection storms just as the DB comes back.

### 2.5. Who Holds Authority Over Health State?

Kubernetes runs its own probes, cloud LBs run target health checks, service meshes run endpoint discovery and outlier detection, and apps expose internal metrics. `Ready=True` in Kubernetes **does not guarantee** the cloud LB sees the target healthy; propagation across services/endpoints/controllers and probe cycles adds lag.

When debugging, record **which system's check failed, which target, which path/port/scheme, and at what timestamp**.

## 3. Layer 4, Layer 7, and Business-Logic Health Checks

### 3.1. TCP Connect Check

A TCP probe attempts to connect to `10.20.40.11:8080`:

```text
LB → TCP SYN → Backend
LB ← SYN/ACK ← Backend
```

A successful handshake proves **the port accepts TCP connections right then**. It **does not prove**:

- Application handlers process requests properly.
- Databases or queues are healthy.
- TLS certificates are valid.
- HTTP status codes or bodies are sane.
- The backend is not stalled on specific request queues.

TCP checks suffice only when **accepting connections matches the SLO of a simple service**, or as a supplementary signal. For HTTP APIs, TCP-only checks are usually too shallow.

### 3.2. TLS Handshake Check

Some LBs perform a **TLS handshake** to backends. Verify:

- Does SNI match the service hostname?
- Does the LB actually **validate the CA chain and hostname/SAN**, or merely complete a handshake?
- Is an mTLS client certificate required?
- Do TLS versions, ciphers, and ALPN match production backend traffic?

**A successful TLS handshake does not prove application requests succeed.** Also, depending on the product, an "HTTPS health check" may follow different certificate-verification rules than normal backend traffic; never assume parity automatically.

### 3.3. HTTP/HTTPS Check

An HTTP check typically sends:

```http
GET /ready HTTP/1.1
Host: app.internal.example.test
```

and evaluates status codes—and optionally headers or body—per product features:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{"status":"ready"}
```

**Not every checker defaults to accepting only `200`.** Some accept ranges or custom matchers on status/body. Explicitly define **which statuses mean healthy** so `302` login redirects, `401` unauthorized, `404` wrong paths, or `503` overload are never misread as healthy.

### 3.4. gRPC Health Checking

For gRPC, the standard **gRPC Health Checking Protocol** defines unary `Check` and streaming `Watch` methods returning statuses like `SERVING` and `NOT_SERVING`. Protocol-aware proxies and orchestrators can use it directly.

Sending a plain HTTP GET `/health` to a gRPC-only endpoint can cause:

- Rejection due to HTTP version or content-type mismatch.
- LB falsely marking healthy gRPC servers down.
- An HTTP probe passing through a sidecar without confirming the gRPC app handler is ready.

Verify **ALPN/HTTP/2**, TLS/mTLS, service names, and paths. Restrict access to gRPC health endpoints appropriately.

### 3.5. Deep Health Checks: How Deep Should They Go?

Suppose `/ready` runs **a live SQL query** and **a request to a payment provider** every 5 seconds:

```text
100 app nodes × 1 check / 5s × 2 dependencies
  → 40 dependency probes/second (in a simplified example)
```

Add multiple LB nodes, retries, multi-zone checks, and autoscaling, and a "deep" check can overload an already struggling dependency. If the health endpoint calls an external API without a short timeout, probes themselves can exhaust threads and connection pools.

Guidelines:

1. **Liveness:** ultra-lightweight, focused on unrecoverable process wedging.
2. **Readiness:** measures capacity for new traffic and genuinely critical dependencies with short timeouts and clear semantics.
3. **Deep checks:** run as bounded, low-frequency synthetic monitoring with isolated test data—never inside every instance's per-second probe.

### 3.6. Never Use Health Checks with Side Effects

Never let `/ready`:

- Create a real order or charge a card to "test DB/payment."
- Create or delete customer records.
- Send emails/SMS, rotate secrets, or call destructive admin APIs.
- Run database migrations or auto-remediation per probe.
- Run unbounded, un-timeouted, or over-privileged queries.

If write validation is needed, use a dedicated low-frequency synthetic transaction with test data, cleanup/idempotency, and clear policy. **Health endpoints must be deterministic, side-effect-free, and cheap.**

## 4. Defining "Ready" for Each Application

A backend is ready when **it can serve new requests per its published service contract**, not when every dependency on earth is spotless.

### 4.1. Three Signal Categories

| Check group | Examples | Include in readiness? |
|---|---|---|
| **Process state** | HTTP server accepting requests, event loop unblocked | Usually yes |
| **Critical local state** | Startup complete, compatible migrations, routes and core config loaded | Usually yes |
| **Critical dependency** | Database essential to **every** request, required secrets/certs unavailable | Carefully, with short timeouts/caching/scoping |
| **Optional dependency** | Recommendations, avatars, analytics, fallback-capable email | Usually no—should not unready the entire instance |
| **Global dependency** | Shared DB or SaaS used by all replicas | Caution: can evict the **entire** pool simultaneously |
| **Capacity/load signal** | Local queue saturated, concurrency capped, no capacity left | Optional with hysteresis and dedicated load-shed controls |

### 4.2. When a Shared Database Fails, Should Every Server Go Unready?

There is no universal answer:

- If **no function** can meet its SLO without the DB and infra has an independent fallback tier, returning unready can steer traffic to an independent healthy region/cluster.
- If all nodes share **the exact same failing database**, marking all unready leaves the LB with zero targets, turning partial degradation into a total outage.
- If read-only/cached endpoints still work, use **per-capability health** or graceful degradation instead of dropping all traffic.
- If backends recover DB connections within seconds, triggering liveness restarts on DB blips makes recovery worse.

**Separate node-local failures from service-wide failures.** Ask the actionable question: "Does removing *this specific node* from the pool improve service for clients?" If the answer is no, adjust readiness or orchestration logic.

### 4.3. Capability-Aware Serving

An API may contain:

```text
/catalog      → cached; still serves when primary DB degrades
/checkout     → requires DB and payment provider
/health/live  → confirms process is not wedged
/health/ready → confirms instance can accept traffic per policy
```

Instead of pulling all nodes over a payment provider outage:

- Return controlled errors on `/checkout` while keeping `/catalog` up.
- Apply circuit breakers, timeouts, bulkheads, and retry budgets.
- Split services/pools by capability so health checks reflect each workload.
- Monitor user-facing SLIs per API category rather than reducing the entire product to one boolean.

### 4.4. Readiness and New Deployments

A freshly started instance may bind its socket immediately while still:

- Loading configs, secrets, and certificates.
- Opening mandatory dependency pools.
- Warming caches/JIT/classloaders and spawning thread pools.
- Initializing data models or routing tables.

Reporting ready before critical startup finishes causes 5xx spikes and tail latency. **Startup probes** or delayed readiness prevent premature traffic, yet must still time out and alert rather than hanging a broken node forever.

## 5. Interval, Timeout, Fall, Rise, and Detection Latency

A health checker balances **fast fault detection** against **stability under brief noise**.

| Parameter | Example | Meaning |
|---|---|---|
| `interval` / `inter` | `5s` | Scheduled spacing between probes per product semantics |
| `timeout` | `2s` | Max wait for a single probe response per config |
| `fall` / unhealthy threshold | `3` | Consecutive failures required to mark down |
| `rise` / healthy threshold | `2` | Consecutive successes required to mark up |
| `initialDelaySeconds` | `5s` | Delay before starting probes after start |
| `startupProbe` | Sized for slow boot | Verifies startup and suppresses liveness/readiness meanwhile |
| `slowstart` / warmup | `30s` | Gradual traffic ramp-up when a backend recovers |
| `downinter` / backoff | `10s` | Less frequent polling while a backend is marked down |

Parameter names and counting rules **depend on HAProxy, NGINX, Envoy, Kubernetes, and cloud LBs**. Never copy numbers across platforms without checking their exact semantics.

### 5.1. Estimating Detection Time

Suppose:

```text
Interval I = 5 seconds
Failure threshold F = 3
Timeout T = 2 seconds
```

If a backend fails right **after a successful probe** and subsequent probes fail quickly, failures occur roughly at `t=5s`, `t=10s`, `t=15s`. If probes hang until timeout, detection arrives later.

Simple estimate:

\[
T_{\mathrm{detect}} \approx T_{\mathrm{wait\ to\ first\ failure}} + (F-1)I + T_{\mathrm{probe}}
\]

Where:

- `T_wait to first failure` depends on scheduling phase within the probe period.
- `T_probe` is how long the final failing probe takes—near `0` on connection refused, up to `timeout` on hangs.
- Marking down is followed by **control-plane propagation delay** across LB nodes, target groups, caches, or clients.

**Never treat `F × I` as a precise detection SLA.** Products vary in parallel vs. sequential scheduling, jitter, fast intervals, timeouts, initial probe timing, and down-check intervals.

### 5.2. Why Not Set Every Threshold to 1?

If `fall=1` evicts a backend after a single brief timeout, transient events such as:

- GC pauses or JIT warmup.
- Brief local scheduler stalls.
- Micro-bursts of packet loss or network jitter.
- Minor host maintenance pauses.
- Hundred-millisecond CPU spikes.

can trigger **false downs**, shifting load onto remaining nodes and overloading them too. `fall`/`rise` provide **hysteresis**: preventing state flips on single noisy probes.

Conversely, overly large thresholds keep sending requests to dead nodes for many intervals, inflating error rates. Choose thresholds using SLOs, retry behavior, node count, capacity, and failure modes.

### 5.3. Probability and Correlation

If a single probe has a **false-failure** probability `p` and outcomes are **independent**, three consecutive false failures occur with probability roughly \(p^3\). For `p=0.02`, an illustrative figure is `0.000008` (0.0008%) for **one sequence of three probes** under independence.

In production, however, faults are **correlated**: a network flap, shared host pause, DNS hiccup, or control-plane stall can fail multiple consecutive probes at once. Never rely on independent-probability math to guarantee operational stability.

### 5.4. Hysteresis for Recovery

`rise=2` typically requires at least two consecutive healthy probes before re-enabling a target, per product semantics, preventing rapid up/down toggling on unstable nodes.

A newly recovered target may have cold caches or empty connection pools. Dumping full load immediately can overload and re-evict it. **Slow start**, weighted ramp-up, or concurrency caps on newly recovered nodes reduce this risk.

### 5.5. Health Check Flapping

```text
UP → DOWN → UP → DOWN → UP
```

Flapping often stems from:

- Overly sensitive thresholds.
- `/ready` depending on an intermittent service.
- LB health checkers traversing an unstable network/identity path.
- Nodes taking full traffic without warm-up.
- Connection limits or retries piling load back onto recovering nodes.

Diagnose using **evidence**: probe latency, failure reasons, backend saturation, dependency state, and config versions. Never mask a real outage merely by raising thresholds.

## 6. How Health Checks Affect Capacity and Availability

Evicting a failing node **reduces requests sent to broken instances**, yet simultaneously removes capacity. If remaining capacity falls short, surviving nodes absorb excess traffic and can fail too.

### 6.1. Post-Node-Loss Capacity Example

Suppose an API has:

```text
4 backend nodes
Measured steady capacity: 100 requests/second per node
Normal load:               250 requests/second
```

This linear illustration assumes relatively uniform nodes and workloads.

| State | Theoretical capacity | Utilization at 250 rps | Risk |
|---|---:|---:|---|
| 4/4 nodes up | 400 rps | 62.5% | Healthy headroom |
| 3/4 nodes up | 300 rps | 83.3% | Serving, reduced margin |
| 2/4 nodes up | 200 rps | 125% | Under-provisioned; latency/errors rise |
| 1/4 node up | 100 rps | 250% | Severe overload without load shedding |

**Health checks do not create capacity.** They only alter routing decisions. When healthy node counts drop, rely on **autoscaling, request shedding, prioritization, admission control, or traffic reduction** by design.

### 6.2. An "All Healthy" System Can Still Be Unavailable

A backend can return `200 /ready` while `/checkout` takes 20 seconds due to a queue bottleneck. The LB leaves it in the pool because `/ready` completes in 10 ms, even as user-facing latency SLOs fail.

Service availability measures **successful user-requested outcomes**, not merely green target counts. Track **request success rates**, **latency percentiles**, and **error budgets** alongside synthetic probes.

### 6.3. Common-Mode Failures Break Redundancy Assumptions

If all 4 nodes share a single database, load balancer, or identity service, running multiple nodes **does not eliminate the single point of failure**. Independent-failure math makes extra replicas look highly available, yet shared dependencies introduce correlated outages.

Classify failure domains distinctly:

- **Node failure:** single instance hang, disk failure, or crash.
- **Zone/AZ failure:** network/power loss affecting one zone.
- **Regional failure:** entire cloud/infra region degraded.
- **Shared dependency failure:** shared DB, DNS, PKI, IAM, or cache.
- **Control-plane failure:** bad LB config, endpoint discovery, or health propagation.

Putting all replicas in one AZ provides zero protection against a zone outage. Running health checks from a single zone can also cause a **false global outage** if only the prober's zone loses connectivity.

## 7. Health Checks and the Fate of Existing Connections

Marking a backend **unhealthy** primarily stops routing **new traffic**; it **does not automatically terminate all existing connections**.

### 7.1. New Requests vs. Existing Connections

```text
T0: App A healthy → LB sends new connections/requests to A
T1: App A fails consecutive health checks
T2: LB removes A from new-target selection (per state/policy)
T3: Existing connections to A:
    - may continue,
    - may be closed/reset,
    - or may drain until a deadline,
    depending on LB and protocol.
T4: App A recovers, passes rise threshold, rejoins pool
```

With HTTP/1.1 keep-alive, HTTP/2 multiplexing, gRPC streams, and WebSockets, one **connection** carries many requests or lives indefinitely. Retrying or rebalancing over an already-open connection differs from routing new requests; active in-flight streams cannot arbitrarily jump mid-flight to another backend.

### 7.2. Graceful Shutdown / Connection Draining

During deployments or maintenance:

1. Transition the app to **not ready** for new traffic.
2. LB/orchestrator observes the update and **stops selecting the node** after propagation delay.
3. App completes in-flight requests/streams within a bounded drain window.
4. App stops accepting connections, releases resources, and exits per platform lifecycle.
5. LB/controller confirms target removal; new deployments take traffic after warm-up.

**`Readiness=false` does not drain active requests automatically.** Graceful shutdown must align `terminationGracePeriod`, `preStop` hooks, LB deregistration delays, app shutdown timeouts, and connection lifetimes. Killing the process before the LB updates causes client resets and 502s even when health checks behaved "correctly."

### 7.3. Sticky Sessions and Traffic Rebalancing

With session affinity:

- Clients may stay pinned to a degrading node until eviction.
- If sessions live in **node RAM**, removing the node drops user sessions.
- Configure LB failover/redistribution policies and store sessions in shared stores or stateless tokens per business design.

Never use sticky sessions as a substitute for health checks. A valid session-routing cookie can still direct users to a dead backend if the proxy lacks health enforcement.

### 7.4. Retries and Request Duplication Risk

When a backend fails mid-request, the proxy may try another node. Yet **retries are not always safe**: if the first backend committed a write and lost the response, retrying `POST /payment` can duplicate charges without idempotency.

Best practices:

- Retry only when understanding request state, HTTP method, bytes sent, and side-effect risk.
- Use **idempotency keys** for operations requiring exactly-once business effects.
- Enforce timeouts, max attempts, retry budgets, and backoff/jitter.
- Prevent stacked retries across client, LB, service mesh, and app simultaneously.
- Separate **proxy retry policy** from **health state policy** without assuming one fixes the other.

**Good health checks shrink traffic sent to dead nodes; good retries help only under safe recovery conditions.** Both must be bounded to prevent outage amplification.

## 8. Designing Application Health Endpoints

Health endpoints should be **simple, fast, deterministic, and clear**. They serve operational signals to authorized components—never public APIs exposing internals.

### 8.1. Separating `/live`, `/ready`, `/startup`

Illustrative endpoint contract:

| Endpoint | Returns healthy when | Returns unhealthy when | Consumer |
|---|---|---|---|
| `GET /live` | Process and basic HTTP handler make progress | Deadlock or unrecoverable process state per policy | Kubernetes liveness, local process watchdog |
| `GET /ready` | App initialized and has capacity for new traffic | Draining, warming up, local resources exhausted, or **truly critical** dependency down | LB, ingress/controller, service registry |
| `GET /startup` | Initialization completed | Still starting or fatal init failure | Kubernetes startup probe, deployment orchestrator |
| `GET /health/details` | Per-component breakdown | Per semantics | **Authenticated** internal monitoring, never public LB probes |

**No universal standard mandates these three exact paths**; they are illustrative contracts. Frameworks and clouds use different defaults—align application endpoints and semantics with your actual checker.

### 8.2. Response Contract

An application may return:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{"status":"ready"}
```

When unready:

```http
HTTP/1.1 503 Service Unavailable
Content-Type: application/json
Cache-Control: no-store

{"status":"not_ready"}
```

**Never let a CDN or cache serve a cached `200 /ready`** instead of live instance state. If an L7 checker hits a cache, it misses failing nodes. Have the LB probe **per-target endpoints directly**, bypassing intermediate caches.

`503` is a common convention, yet always check the LB's matcher: if it accepts `2xx–3xx`, a `302 /login` redirect falsely passes; if it strictly requires `200`, a `204` response fails despite a working handler.

### 8.3. Why `/ready` Should Not Do Heavy Work

If each LB instance probes each backend every 2 seconds across 10 LBs and 200 backends, probe rates climb rapidly. Running an expensive SQL query on every probe can cause a **thundering herd** against dependencies.

Recommendations:

- Handlers must trigger zero side effects.
- Read locally cached/precomputed dependency health sampled on a controlled cadence.
- Enforce short deadlines/timeouts so probes answer quickly even under overload.
- Avoid grabbing contended locks or waiting behind saturated request worker pools.
- Return minimal headers/body; use status code as the primary signal.
- Distinguish **local node health** from **global dependency outages** to avoid evicting all nodes at once.
- Reserve sufficient CPU/threads so health endpoints stay responsive when the app is busy yet viable.

### 8.4. Readiness State Pseudocode Example

```text
function readiness():
    if shutting_down:
        return 503 "draining"
    if not initialization_complete:
        return 503 "starting"
    if local_worker_queue_above_safe_limit_for_sustained_window:
        return 503 "overloaded"
    if critical_local_resource_unavailable:
        return 503 "not_ready"
    return 200 "ready"
```

This is pseudocode, **not runnable framework code**. `overloaded` signals need hysteresis; if every node trips the threshold simultaneously and marks itself not-ready, the cluster suffers a total blackout. **Admission control / load shedding** is often safer than pulling all nodes from the pool.

### 8.5. Dedicated Bounded Deep Checks

Instead of heavy DB queries on every instance probe:

```text
/ready          → local readiness evaluation, zero side effects
/health/details → internal admin monitoring, scoped metadata
Synthetic job   → external test API calls verifying end-to-end SLOs
```

Synthetic checks require dedicated service identities, test data, rate limits, and cleanup. Never give a synthetic probe broad admin permissions just to check availability.

## 9. HAProxy Config Example: Active HTTP Health Checks

HAProxy supports **active health checks** in supported modes. Below is an illustrative HTTP proxy fronting two app nodes; apply only in labs, adapting ports, network policies, and security controls for production.

### 9.1. Illustrative Config

```haproxy
global
    log stdout format raw local0

defaults
    mode http
    log global
    option httplog
    timeout connect 3s
    timeout client 30s
    timeout server 30s
    timeout check 2s

frontend fe_app
    bind *:8080
    default_backend be_app

backend be_app
    balance roundrobin

    # Use HTTP checks rather than TCP connect alone.
    option httpchk
    http-check send meth GET uri /ready ver HTTP/1.1 hdr Host app.internal.example.test
    http-check expect status 200

    # 5s interval, 3 failures to mark down, 2 successes to mark up.
    # fastinter/downinter may be available depending on version.
    default-server inter 5s fall 3 rise 2

    server app01 10.20.40.11:8080 check
    server app02 10.20.40.12:8080 check
```

What this does:

1. `option httpchk` enables HTTP health checking.
2. `http-check send` sends `GET /ready` with the illustrative `Host` header.
3. `http-check expect status 200` requires HTTP status `200`.
4. `inter 5s fall 3 rise 2` defines probe cadence and hysteresis per HAProxy rules.
5. `check` on each `server` activates active probing for that target.
6. When marked down, HAProxy stops sending **new traffic** to that node; existing connections, retries, and persistence depend on separate settings.

**Important warning:** This example uses **plaintext HTTP** between proxy and backends. Where architecture requires TLS/mTLS, configure upstream TLS, CA trust, hostname/SNI verification, and transport security. Enabling `check` does not verify certificates or encrypt traffic.

### 9.2. Interpreting Results Correctly

A server accepting TCP connections yet returning `503 /ready` fails the matcher above. Returning a `302` redirect also fails `expect status 200`.

Conversely, if the app returns `200 /ready` while `/orders` fails functionally, the LB keeps the target marked healthy. Fix **application readiness semantics**, SLIs, and synthetic checks rather than tweaking HAProxy thresholds alone.

### 9.3. Hardening in Real Environments

- Restrict health endpoints to management/service networks; avoid public exposure if unneeded.
- Enable HAProxy logging/metrics and track UP/DOWN state transitions.
- Tune `rise/fall`, `fastinter/downinter`, warm-up, stickiness, and state persistence for your exact version.
- Adjust timeouts/draining to measured SLOs for long-running requests.
- Account for independent checks across **multiple HAProxy instances**; monitor health-state divergence.
- Never assume two LBs share identical health state if network paths, timeouts, or schedules differ.

### 9.4. Read-Only Observation Commands on Authorized Hosts

```bash
# Validate HAProxy syntax without starting or altering live traffic.
haproxy -c -f /etc/haproxy/haproxy.cfg

# Probe the health endpoint directly over an authorized network path.
curl --max-time 3 -i \
  -H 'Host: app.internal.example.test' \
  http://10.20.40.11:8080/ready
```

`curl` succeeding from your workstation does not prove HAProxy's checker succeeds, since HAProxy may use a different **source IP, DNS resolution, TLS/PROXY protocol, Host header, port, or network namespace**. Verify directly against HAProxy configs and logs.

## 10. NGINX: Passive Failure Detection and Active Check Limitations

NGINX is a popular reverse proxy, yet **never confuse NGINX Open Source features with NGINX Plus or third-party modules**.

In common **NGINX Open Source** HTTP upstream configs, `max_fails` and `fail_timeout` govern **passive health checks** based on observed unsuccessful attempts. NGINX Plus adds active health checks in supported contexts.

### 10.1. Upstream Passive Check Example

```nginx
http {
    upstream app_pool {
        server 10.20.40.11:8080 max_fails=3 fail_timeout=10s;
        server 10.20.40.12:8080 max_fails=3 fail_timeout=10s;
    }

    server {
        listen 8081;
        server_name app-gateway.internal.example.test;

        location / {
            proxy_pass http://app_pool;
            proxy_connect_timeout 2s;
            proxy_read_timeout 30s;
            proxy_next_upstream error timeout http_502 http_503 http_504;
            proxy_next_upstream_tries 2;

            proxy_set_header Host app.internal.example.test;
        }
    }
}
```

**Meaning and limits:**

- `max_fails=3` and `fail_timeout=10s` define **unsuccessful attempts** and cooldown semantics in NGINX, not "3 active probes per 10s."
- Which failures count depends on `proxy_next_upstream` and NGINX semantics. Never lump `http_500`, `http_502`, `http_503`, `http_504`, `http_429`, etc. together indiscriminately.
- `proxy_next_upstream_tries 2` allows failing over to another upstream under supported conditions; **it does not make retrying side-effecting POSTs safe**.
- This snippet uses plaintext HTTP; upstream TLS requires explicit CA/hostname validation settings.
- With **a single server in an upstream**, `max_fails`/`fail_timeout` handling behaves specially (effectively ignored); do not rely on it for single-backend HA.
- Exact directive behavior varies by NGINX version, build, and context.

### 10.2. Passive Detection vs. Periodic `/ready` Polling

In the example above, NGINX Open Source does not proactively call `GET /ready` when idle. An idle dead node will not surface via passive detection until real traffic hits it.

If you need active checking:

- Use a product/edition with native active health checks and verify its syntax and limits.
- Use orchestration or service discovery that publishes only **ready endpoints**.
- Or run an external health controller with consistency, propagation-lag handling, and rollback rather than ad-hoc scripts mutating upstream files.

**Never paste NGINX Plus `health_check` directives into NGINX OSS expecting them to work.**

### 10.3. Verifying Configs and Live Failures

```bash
# Validates syntax/loadability; does not prove backends are healthy.
sudo nginx -t

# Inspect an authorized target using the checker's path and expected status.
curl -i --max-time 3 http://10.20.40.12:8080/ready
```

Direct HTTP `200` does not verify `proxy_next_upstream` behavior or client→LB DNS/TLS paths. Test sequentially across **client → LB, LB → backend, and app behavior**.

## 11. Kubernetes: Startup, Readiness, and Liveness Probes

In Kubernetes, probes are executed by the node's **kubelet** against containers. They differ from cloud LB target health checks, even though readiness controls whether a Pod appears in Service endpoints.

### 11.1. Pod/Deployment Probe Example

The snippet below highlights **health probe configuration** for a simulated HTTP app. The app must actually implement these endpoints.

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: demo-api
spec:
  replicas: 3
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 1
  selector:
    matchLabels:
      app: demo-api
  template:
    metadata:
      labels:
        app: demo-api
    spec:
      terminationGracePeriodSeconds: 45
      containers:
        - name: api
          image: registry.example.test/demo-api:1.0.0
          ports:
            - name: http
              containerPort: 8080

          startupProbe:
            httpGet:
              path: /startup
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 24

          readinessProbe:
            httpGet:
              path: /ready
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
            successThreshold: 1
            failureThreshold: 2

          livenessProbe:
            httpGet:
              path: /live
              port: http
            periodSeconds: 10
            timeoutSeconds: 2
            failureThreshold: 3
```

Key takeaways:

1. **Startup probe** runs first, holding off liveness/readiness until startup passes. With `periodSeconds=5` and `failureThreshold=24`, the max startup budget is roughly **around 120 seconds**, though scheduling, image pull, and timeouts prevent treating it as an exact SLA.
2. **Readiness probe** keeps Service traffic off Pods not yet meeting criteria; failing readiness **does not restart** containers.
3. **Liveness probe** failures past the threshold cause kubelet to restart the container; transient shared DB blips must not trigger cluster-wide restarts.
4. `successThreshold` on Kubernetes liveness/startup probes cannot be tuned arbitrarily like HAProxy `rise`; check Kubernetes API schema constraints.
5. `terminationGracePeriodSeconds: 45` bounds Kubernetes shutdown timing, **without guaranteeing** external cloud LBs have finished deregistering the target before the process exits.
6. Image, registry, and endpoints are illustrative; **no real image exists** at `registry.example.test`.

### 11.2. How Readiness Drives Service Endpoints

```text
Deployment creates Pods
       |
       v
Kubelet probes /ready on each Pod
       |
       v
Pod Ready condition / EndpointSlice updated
       |
       v
Service / ingress / controller updates endpoint lists
       |
       v
Traffic routed to selected Pods
```

Readiness changes incur **propagation latency** across kubelet, API server, EndpointSlice, kube-proxy/eBPF dataplanes, and ingress controllers. When a Pod turns not-ready, open connections are not guaranteed to close immediately, nor have external cloud LBs instantly updated.

### 11.3. A Database-Dependent Liveness Probe Can Take Down the Cluster

Scenario:

```text
Shared DB latency spike
      ↓
All liveness handlers block on DB and time out
      ↓
Kubelet restarts dozens of Pods simultaneously
      ↓
Connection storm + cold caches + CPU spikes
      ↓
DB overloads further; service outage deepens
```

This is a **cascading failure** caused by misusing liveness semantics. Move dependency checks to readiness/monitoring with timeouts and circuit breakers, keeping liveness lightweight. If a DB outage breaks all APIs, return controlled errors or route to fallbacks instead of killing all Pods.

### 11.4. Readiness During Termination

Upon receiving a termination/drain signal:

- Flip **not ready for new traffic** if the app manages readiness directly.
- Wait for measured endpoint/ingress/LB propagation windows.
- Finish in-flight requests cleanly; avoid abruptly severing long HTTP/2/gRPC streams.
- Use tested `preStop`/termination hooks without blindly picking arbitrary `sleep` values as a "guarantee" that all LBs drained.
- Watch 502s, connection resets, and request durations on every deployment.

`preStop` consumes time inside `terminationGracePeriodSeconds`; if a hook uses the whole grace period, the app gets SIGKILLed with zero shutdown time. Size per workload.

### 11.5. Kubernetes Read-Only Troubleshooting Commands

```bash
# Read-only inspection in an authorized cluster.
kubectl get pods -l app=demo-api -o wide
kubectl describe pod <pod-name>
kubectl get endpointslices -l kubernetes.io/service-name=demo-api
kubectl get events --sort-by=.lastTimestamp

# Rollout status.
kubectl rollout status deployment/demo-api
```

`<pod-name>` is a **placeholder to replace**, not literal text. These commands require proper RBAC, namespace, and context; avoid reading logs/secrets of unrelated workloads. `Pod Ready=True` does not prove end-to-end Internet paths through cloud LB/ingress, WAF, TLS, and app authorization are healthy.

## 12. Cloud Load Balancers vs. Application Health

Cloud LBs use concepts like **target groups**, **backend services**, **health probes**, and **listeners**. Yet failover, target health, and all-unhealthy behavior **vary substantially** across providers and LB types.

### 12.1. Properties to Verify

| Property | Questions to ask |
|---|---|
| Health check scheme/protocol | TCP, HTTP, HTTPS, gRPC? Does the checker truly support HTTP/2/QUIC? |
| Port and path | Probing the real traffic port, management port, or dedicated port? Bypass risk? |
| Host/SNI | Which Host/SNI does the probe send? Does it verify backend certificates? |
| Source IP / security group | Which prober IP/subnet ranges are used? Do firewalls permit them? |
| Response matcher | Exact `200`, `2xx`, `2xx–3xx`, or body matcher? |
| Interval, timeout, thresholds | Time to detect up/down? Jitter or multi-prober quorum? |
| Target registration | Registration delay and slow start when adding/removing targets? |
| Cross-zone behavior | How does the LB route and count healthy targets across AZs? |
| All-unhealthy behavior | Fail closed, fail open, route to unhealthy targets, or gateway error? |
| Deregistration delay | How long do in-flight connections/requests drain? |
| Observability | Reason codes, per-target metrics, regional health, access logs, config version? |

**Never assume a cloud LB automatically fails closed when all targets are unhealthy.** Several services implement fail-open or traffic-fallback behaviors depending on LB tier; check docs and test your **exact LB product**. This directly impacts threat models and SLOs.

### 12.2. Caution with HTTPS Health Checks

A cloud LB running **HTTPS health checks** may enforce different certificate verification than data-plane traffic. Some platforms verify TLS handshakes without browser-style hostname checking; others offer separate backend-certificate-validation options.

Separate two questions:

1. Can the probe accurately judge backend **readiness**?
2. Is live LB-to-backend traffic **encrypted and identity-verified**?

Never point to a green "healthy" indicator as proof that **backend TLS verification** or anti-bypass network controls are configured properly.

### 12.3. Cross-Zone and Failure Domains

In a multi-AZ setup:

```text
                 Load balancer
                 /      |      \
             Zone A   Zone B   Zone C
              App A    App B    App C
```

If Zone B fails:

- LB health checkers must mark App B unhealthy.
- Cross-zone routing and target registration must steer traffic to A and C per design.
- **A and C must have enough capacity** for the added load, or failure spreads.
- Shared DBs, DNS, or PKI must not harbor an overlooked single point of failure.
- DNS failover / global steering introduces TTL/cache and propagation delays; it is never instantaneous when a target goes down.

### 12.4. Two Independent Health Layers: Cloud LB and Ingress

Requests may flow:

```text
Client → Cloud LB → Kubernetes Ingress Controller → Service → Pod
```

The cloud LB checks **Ingress Controller pods/nodes**, while the Ingress Controller routes only to ready **application Pod endpoints**. Consequently:

- Ingress healthy while all app Pods unready: cloud LB may still report ingress healthy.
- App Pods ready while ingress routes/discovery fail: clients still get 502s.
- Cloud LB cannot reach ingress health port: targets marked down even when app Pods are healthy.

Use **end-to-end synthetic checks** to measure user experience and per-layer logs to pinpoint where availability broke.

## 13. When Health Checks Cause an Outage

### 13.1. Cascading Failure from Sequential Evictions

```mermaid
flowchart TD
    A["One backend slows down"] --> B["Health checks time out"]
    B --> C["LB evicts node from pool"]
    C --> D["Traffic shifts to remaining nodes"]
    D --> E["Queues grow; latency & timeouts spike"]
    E --> F["More nodes marked unhealthy"]
    F --> G["Pool lacks capacity; 5xx surge"]
    G --> H["Retries amplify total request volume"]
    H --> E
```

To break this loop:

- Maintain **capacity headroom** and per-zone failover capacity.
- Cap concurrency, queue depth, request timeouts, and retries.
- Use **load shedding** instead of unbounded queues.
- Decouple liveness from dependency health; keep readiness lightweight with hysteresis.
- Consider slow start / weighted ramp-up.
- Monitor **application latency** and backend saturation, not just probe pass rates.

### 13.2. Shared Dependency Failure and "All-Unhealthy"

If `/ready` queries one shared Redis/DB on every backend, a Redis outage knocks all targets down. In some architectures this is intentional if the service is totally unusable; in others it causes a self-inflicted blackout when cached or read-only routes still work.

When zero healthy targets remain, products may:

- Reject immediately from the LB/ingress.
- Switch to a fallback or backup target group.
- Fail over to another region per policy.
- Fail open and send traffic to unhealthy targets.

**All-unhealthy behavior is an explicit architectural decision** that must be tested, documented, and monitored. Never guess user experience from an `unhealthy` label alone.

### 13.3. Probe Overload

Another design flaw: probing frequently while each probe queries DBs and internal services. When autoscaling from 20 to 200 instances, probe volume scales up with both checker count and target count.

Prevention:

- Calculate a **probe budget** (frequency × targets × checkers).
- Keep endpoints fast with tight resource caps.
- Read locally cached/precomputed dependency status rather than probing dependencies live on every request.
- Enable probe jitter/staggering where supported.
- Never configure `fall=1, interval=100ms` on services unbuilt for that probe rate.

### 13.4. False Unhealthy States from Network Paths

A healthy node can fail checks if:

- Firewalls/security groups omit the health checker's source IP.
- Checkers probe **IPv6** while the backend listens only on IPv4 (or vice versa).
- Probes send the wrong Host header/SNI, failing TLS matching.
- Routes/ACLs between LB and backend changed.
- Kubernetes NetworkPolicy blocks the health port.
- Backends expect PROXY protocol while checkers send plain TCP/HTTP.
- Health checks resolve stale DNS or hit an inactive address family.

Test **from the same network namespace or source path** as the real checker—never run `curl localhost` on the backend and declare the network path healthy.

### 13.5. Monitoring Green While Users Fail

An LB can show `/ready` healthy while:

- Public TLS certificates expired.
- Client DNS points to a stale VIP.
- Firewalls block client traffic on port 443.
- JWT/SSO tokens expire or API authorization breaks.
- HTTP/2/gRPC upstream versions mismatch.
- CDN static assets fail.

This is why **end-to-end synthetic monitoring and SLIs** must complement LB health checks. Health checking is only one slice of overall availability.

## 14. Security Concerns Around Reverse Proxy Health Checks

An uncontrolled health endpoint can leak internal topology or become an attack vector. In **SECURITY_NETWORK_SECURITY**, design health endpoints alongside firewalls, segmentation, TLS, IAM, and intrusion monitoring.

### 14.1. Never Expose Internal Details on Public Endpoints

A public endpoint returning:

```json
{
  "status": "UP",
  "database_host": "prod-db-01.internal.example.test",
  "connection_string": "postgres://user:secret@db/internal",
  "all_components": ["vault", "payment", "admin-api"]
}
```

is **insecure**: it leaks topology, dependency names, and even credentials. LB health endpoints should return minimal data (status code or terse status), never secrets, stack traces, internal service inventories, or system internals.

**Never put the sample JSON above into real apps**; the secret string is synthetic illustration only.

### 14.2. Authentication and Network Restrictions for Probes

Options:

- Bind `/ready` exclusively on **private interfaces/subnets** reachable by the LB.
- Allowlist the **actual health checker IPs/subnets** in firewalls/security groups, denying Internet access.
- When authentication is required, use mechanisms the checker supports: scoped managed tokens, mTLS, or service identity—never interactive login forms or user bearer tokens.
- Keep **read-only `/health/details`** for internal monitoring behind RBAC, never public.
- Validate TLS certificates where checkers and backends support it; never `skip verify` just to turn checks green.

**Limitation:** many cloud LB probes cannot send custom auth headers or client certs. Secure the **network path** and strip sensitive data from probe responses rather than assuming unsupported checker capabilities.

### 14.3. Never Let Users Control Health State

Dangerous anti-patterns:

- Public query parameter `?healthy=true` forcing `/ready` to return `200`.
- Client-supplied headers causing the app to skip dependency checks.
- Health endpoints accepting `POST /reset` to bounce DBs or flush caches.
- Probes hitting CDN caches and returning stale cached `200`s instead of live instance state.
- Weak trust boundaries letting one service spoof another backend's health response.

Health state must derive solely from **trusted internal signals**, while drain/pause/override actions require separate authorization and auditing. Never mix read-only health endpoints with mutating admin APIs.

### 14.4. Management Path vs. Client Data Path

Some backends put health endpoints on a separate management port to shrink the public attack surface. While helpful for security, note:

- A healthy management port **does not prove the application listener is serving**.
- Divergent routes/policies can let management probes pass while the data plane is broken.
- Probes hitting a separate node agent can go stale relative to the app process.

Ideally, probes reflect the **real request-serving path** sufficiently while restricting information disclosure and source access.

### 14.5. Security Monitoring for Health Checking

Watch for:

- External sources hitting `/ready` or `/health/details` unexpectedly.
- Multiple targets flipping state simultaneously after a policy/config change.
- Non-LB IPs probing health endpoints and receiving detailed responses.
- Health checker credentials/certificates failing or holding excessive privileges.
- App audits showing health requests mutating state.
- LB marking nodes down while synthetic monitors see them serving over alternate paths.

Never accept client-sent `healthy=true` assertions into orchestration in place of authorized checker verification.

## 15. Health in Java/Spring Boot and Other Frameworks

In Java applications, health endpoints usually rely on framework libraries or custom HTTP handlers. What matters most is the **status contract** and **external system behavior**, not the library name.

### 15.1. Spring Boot Actuator: Liveness and Readiness

With Spring Boot **Actuator** on versions supporting availability probes, an illustrative configuration:

```yaml
# application.yml - configuration for managed environments.
management:
  endpoint:
    health:
      probes:
        enabled: true
      show-details: never
  endpoints:
    web:
      exposure:
        include: health
```

When supported and enabled, Spring Boot exposes health groups such as:

```text
GET /actuator/health/liveness
GET /actuator/health/readiness
```

Spring Boot may auto-enable availability probes inside Kubernetes depending on version; setting `probes.enabled: true` makes intent explicit across environments. **Verify your exact Spring Boot/Actuator version, management port, base path, and security filter chain** before wiring these URLs into Kubernetes probes or LB paths.

**Warning on separate management ports:** A probe hitting a separate management port can pass even when the main listener cannot accept traffic. If the goal is measuring data-plane readiness, consider exposing availability paths on the **same application port** per framework capabilities while restricting network/source access.

### 15.2. Never Couple Liveness to a Shared Database

In Spring Boot, putting a database health indicator inside the **liveness group** causes DB outages to trigger orchestrator Pod restarts—worsening DB availability rather than helping.

Similarly, putting every optional dependency inside **readiness** triggers all-unhealthy collapses when a non-critical service drops. Configure health groups by **serving purpose** and verify live outcomes.

### 15.3. Illustrative Custom Local Readiness Indicator

Java/Spring Boot example representing **local-state-only** readiness:

```java
import java.util.concurrent.atomic.AtomicBoolean;

import org.springframework.boot.actuate.health.Health;
import org.springframework.boot.actuate.health.HealthIndicator;
import org.springframework.context.event.ContextClosedEvent;
import org.springframework.context.event.EventListener;
import org.springframework.boot.context.event.ApplicationReadyEvent;
import org.springframework.stereotype.Component;

@Component("localCapacity")
public class LocalCapacityHealthIndicator implements HealthIndicator {
    private final AtomicBoolean acceptingNewWork = new AtomicBoolean(false);

    @EventListener(ApplicationReadyEvent.class)
    public void whenStarted() {
        acceptingNewWork.set(true);
    }

    @EventListener(ContextClosedEvent.class)
    public void whenStopping() {
        acceptingNewWork.set(false);
    }

    @Override
    public Health health() {
        return acceptingNewWork.get()
                ? Health.up().build()
                : Health.down().build();
    }
}
```

**Important caveats:**

- This is an educational pattern for signaling health, **not a complete graceful shutdown mechanism**.
- A custom indicator **does not automatically join the readiness group**; explicitly map groups per your Spring Boot version without altering global health into readiness indiscriminately.
- `ContextClosedEvent` fires during shutdown, often too late for LBs to drain traffic before exit. Implement a drain phase **before shutdown** or integrate with orchestrator lifecycles.
- An `AtomicBoolean` does not inspect queues, DBs, or networking, so it is **insufficient alone** for full readiness across all apps.
- This snippet does not enforce access control on Actuator; reverse proxies, firewalls, and security filters must still protect detailed endpoints.

When standard Kubernetes liveness/readiness suffices, prefer built-in availability state and tuned health groups over reinventing health infrastructure in app code.

### 15.4. Deadlines and Avoiding Thread-Pool Starvation

In Java web servers, readiness handlers must not block on un-timeouted I/O or rely on an already-saturated request thread pool. Under overload, an unresponsive handler isn't always a deadlock; check CPU, request queues, connection pools, and downstream latency.

**Check timeouts must be shorter than or aligned with the checker's deadline**: if the LB times out at 2 seconds while the endpoint waits 5 seconds before returning `200`, the checker consistently marks the probe failed.

## 16. Observability: From Health State to SLI/SLO

A dashboard showing "3/3 targets healthy" cannot validate availability alone. Observe both **health state** and **real user-request impact**.

### 16.1. SLIs to Monitor

| SLI / metric | Meaning | Alert when |
|---|---|---|
| `healthy_target_count` | Targets considered healthy by LB at a given instant | Drops below capacity required for load |
| `health_check_failures` | Probe failures by reason/path/zone | Spikes on a single node or across the pool |
| `health_check_latency` | Probe latency and near-timeout ratio | Creeps upward prior to eviction |
| `target_state_transitions` | UP/DOWN flip counts and flapping | Exceeds baseline, especially post-deploy |
| `request_success_rate` | Successful user-facing request ratio | Breaches SLO even while targets read healthy |
| `5xx_rate` | Server/backend/gateway errors | Spikes after target eviction or route change |
| `request_latency_p95/p99` | Tail latency percentiles | Degrades even when mean looks normal |
| `in_flight_requests` | Active requests/streams executing | Climbs abnormally, signaling saturation |
| `upstream_connect_errors` | Network/TLS/connect errors to backends | Node/zone failure or trust/route mismatch |
| `active_connections` | Per-backend / per-LB-node load | Uneven rebalancing or sticky skew |
| `available_capacity/headroom` | Ability to absorb losing a node or zone | Headroom drops below failover target |
| `rollout/target_drain_duration` | Time to exit pool and finish requests | Reset/502 spikes during deployments |

Metric names above are **logical descriptions**, not universal names in Prometheus, HAProxy, NGINX, or cloud telemetry. Map them to your product's actual metrics with units, labels, sources, and scrape delays documented.

### 16.2. Defining Availability from the Customer's Viewpoint

Sample SLI:

\[
\mathrm{Availability\ SLI}
 = \frac{\text{valid requests served successfully}}
        {\text{total valid requests in measurement window}}
\]

Define **valid requests** explicitly—for instance, whether malformed requests, policy-denied callers, or health probes are excluded from the denominator. An API returning `403` correctly under access policy is **a security success**, yet fails a synthetic check expecting authorized access.

For a 99.9% SLO over a fixed window, the **error budget** reflects allowed failing requests/disruption per that SLI/SLO definition. Never equate a request-based SLO with "exactly 0.1% wall-clock downtime" when traffic varies sharply by hour.

### 16.3. A Useful Health-State Event Record

```json
{
  "timestamp": "2026-11-28T08:30:00Z",
  "checker_id": "lb-zone-a-01",
  "target_id": "app-zone-b-02",
  "address": "10.20.40.12:8080",
  "probe": "GET /ready",
  "previous_state": "UP",
  "current_state": "DOWN",
  "reason": "HTTP_STATUS_503",
  "consecutive_failures": 3,
  "policy_version": "health-policy-7",
  "deployment_id": "release-42"
}
```

This is a **synthetic illustrative schema**, not a guaranteed native log format from every proxy. Real platforms may not emit `consecutive_failures` or `checker_id` directly; never fabricate log fields as evidence.

Capture where supported:

- Checker/LB instance, region/zone, and source IP.
- Target ID/IP/port, service/pool, and health rule version.
- Timestamp, latency, reason code, HTTP status, or TLS outcome.
- State transition and consecutive counts triggering the change.
- Nearby deployments, config changes, or autoscaling events.
- Correlation to request errors, queues, CPU/memory, and app logs.

### 16.4. Disagreement Across Multiple LB Nodes

Example:

```text
LB zone A sees App X = UP
LB zone B sees App X = DOWN
```

Causes include **diverging network paths**, security groups, connection caps, checker source IPs, shared backend routes, or un-converged health state. Never rely solely on an aggregated "global target healthy" view and ignore per-checker states.

If a Zone C backend looks down to Zone A's checker, verify whether it is **backend failure**, **A→C path failure**, or **checker A failure**—crucial before shifting regional traffic.

### 16.5. End-to-End Synthetic Monitoring

From an authorized vantage point, a synthetic test can:

1. Resolve the public hostname.
2. Complete HTTPS/TLS with full certificate validation.
3. Authenticate with a least-privilege test account/service identity where needed.
4. Call a read-only API or isolated test transaction.
5. Assert response/latency and record the correlation ID.

Synthetic tests must not **call public `/ready` and claim user-experience monitoring**. They must exercise layers invisible to LB health checks: DNS, CDN, WAF, TLS, SSO, ingress, routing, and the application.

## 17. Troubleshooting: Target Marked Unhealthy with Unknown Root Cause

### 17.1. Layered Diagnostic Flow

```mermaid
flowchart TD
    A["LB reports target UNHEALTHY"] --> B{"Right target ID/port/zone/policy?"}
    B -- No --> C["Inventory, target registration, routing/service discovery"]
    B -- Yes --> D{"Checker reaches network path?"}
    D -- No --> E["Firewall/SG, ACL, routing, IPv4/IPv6, NetworkPolicy"]
    D -- Yes --> F{"TCP/TLS handshake succeeds?"}
    F -- No --> G["Listener, connection limits, TLS SNI/CA/mTLS"]
    F -- Yes --> H{"HTTP/gRPC response matches policy?"}
    H -- No --> I["Host/path, redirects, auth, app health semantics"]
    H -- Yes --> J{"Timeouts/thresholds/routing state valid?"}
    J -- No --> K["Latency, interval, fall/rise, checker disagreement"]
    J -- Yes --> L["Check propagation, target draining, and user SLIs"]
```

### 17.2. Non-Destructive Linux Observation Commands

```bash
# Is the target listening on the application port?
ss -ltn

# Relevant addresses, routes, and interfaces.
ip -br address
ip route
ip -6 route

# Local HTTP check (tests local handler only, not the LB probe path).
curl -i --max-time 3 http://127.0.0.1:8080/ready

# Test from an authorized bastion/host sharing the checker's network path.
curl -i --max-time 3 \
  -H 'Host: app.internal.example.test' \
  http://10.20.40.11:8080/ready
```

`localhost` passing while LB checks fail points toward **network paths, listener binding (`127.0.0.1` vs. `0.0.0.0`), firewalls, Host headers, TLS, or checker source IPs**—or the checker probing a different path/port/version altogether.

For HTTPS backends, keep certificate verification active:

```bash
# Run from an authorized network using a valid test CA bundle.
curl -i --max-time 5 \
  --cacert ./approved-internal-ca.pem \
  --resolve app.internal.example.test:8443:10.20.40.11 \
  https://app.internal.example.test:8443/ready
```

`--resolve` targets the specific IP while keeping the hostname for SNI and hostname validation. Never pass `-k`/`--insecure` to declare an HTTPS backend healthy for security purposes.

### 17.3. Packet Captures and Firewall Logs

Where authorized:

```bash
# Capture TCP traffic on the live interface over a short controlled window.
sudo tcpdump -ni eth0 'host 10.20.40.11 and tcp port 8080'
```

Captures at the target distinguish:

- **No SYN observed:** blocked upstream or routed elsewhere before reaching the target.
- **SYN arrives without SYN/ACK:** listener, kernel, local firewall, or resource limits.
- **TCP established, no timely HTTP response:** app handler stall, overload, or HTTP parsing mismatch.
- **TLS alert:** trust, protocol, or mTLS failure—inspect TLS logs rather than staring at ciphertext.

**A single packet capture never proves traffic is absent everywhere.** With NAT, proxies, or multiple NICs, match filters carefully and protect pcaps containing sensitive addresses or metadata.

### 17.4. Separating LB Health from Application Health

| State | LB | Local app | User requests | Likely causes |
|---|---|---|---|---|
| A | Down | Ready | Errors or rerouted | Broken checker→app path or policy mismatch |
| B | Up | Not ready | Partial errors | Probe too shallow, wrong path, or stale state |
| C | Up | Ready | Errors | Dependency/app/authorization or client path fault |
| D | Down | Not ready | Rerouted or outage | App truly unready; evaluate remaining capacity |
| E | Up per node A, down per node B | Ready | Zone-specific errors | Path asymmetry / checker disagreement |

Never resolve discrepancies by forcing `always healthy` or infinite timeouts. Correlate states at the **same timestamp** along the **actual path**.

### 17.5. Lost Route After Deployment Is Not an App Crash

A new Deployment reports readiness `200`, yet the cloud LB marks targets unreachable. Possibilities:

- Service selector / EndpointSlice label mismatch.
- Pods healthy, yet ingress/controller lacks a Host/path route.
- NetworkPolicy blocks ingress or LB source traffic.
- Security group / target group registered the wrong port or node mode.
- IPv6 VIP forwarding to a backend listening only on IPv4.
- Connection draining / deregistration delays lagging actual traffic state.

Always start with the **end-to-end path and component identities** rather than restarting the whole cluster.

## 18. Eight Real-World Incident Scenarios

### Scenario A — Backend TCP Healthy, API Returning Continuous HTTP 500

**Symptoms:** LB TCP checks pass, yet every request to one node returns `500`.

**Likely cause:** Worker pool or app logic crashed while the listener still accepts TCP.

**Remediation:** Switch to HTTP readiness, track per-target error rates, drain traffic off the broken node, and fix the app. Never blindly run heavy DB/transaction probes in health checks.

### Scenario B — Slow Shared Database Triggers Cluster-Wide Pod Restarts

**Symptoms:** DB latency spike → mass liveness timeouts → Pod restart storm.

**Cause:** Liveness ran a DB query instead of checking process health.

**Remediation:** Separate liveness and readiness, add dependency timeouts/bulkheads, measure app recovery, bound retries, and define fallbacks. Restart containers only when the process itself cannot recover.

### Scenario C — One LB Zone Marks Target Down While Another Reports Up

**Symptoms:** High error rates in one region while traffic succeeds from the other.

**Likely cause:** Cross-zone differences in ACLs/routes, checker source IPs, NAT, DNS, or network paths.

**Remediation:** Compare `checker_id`, source IPs, target ports, firewall logs, and captures across both zones; never force manual health overrides before understanding the network divergence.

### Scenario D — Health Checks Fail Immediately After Enabling Backend mTLS

**Symptoms:** LB data plane presents a valid client cert, while the health checker lacks one and gets rejected by backend TLS.

**Remediation:** Check checker capabilities, trust, SNI, policy, and whether a dedicated, network-protected health path is warranted. **Never disable mTLS across the whole backend** just to make probes pass.

### Scenario E — New Deploy Causes Brief 502s

**Symptoms:** Old Pods take time leaving the pool, the app exits immediately on SIGTERM, and in-flight connections reset.

**Remediation:** Align readiness/draining/terminationGracePeriod with ingress/cloud LB deregistration delays using real measurements; stop accepting new requests while finishing in-flight work. Test HTTP/2, gRPC, and WebSockets if used.

### Scenario F — Autoscaling Adds Nodes While Latency Worsens

**Symptoms:** New nodes report ready right as sockets open; cold caches/JIT make them respond slowly.

**Remediation:** Gate readiness on critical initialization, size startup probes properly, and enable slow start or weighted ramp-up with bounded cache warm-up.

### Scenario G — Monitoring Shows "All Targets Unhealthy" While Traffic Still Flows

**Symptoms:** Monitoring reports zero healthy targets, yet the LB occasionally forwards requests.

**Likely cause:** Product-specific **all-unhealthy fail-open** or fallback behavior, stale health telemetry, existing keep-alive connections, or an alternate traffic path.

**Remediation:** Read exact product policy, inspect per-node state, traffic logs, and routes. Never assume "down" automatically halts all packets.

### Scenario H — Instance Marked Unhealthy Due to 302 Redirect to Login

**Symptoms:** LB HTTP probe requests `/ready`, while the app redirects unauthenticated requests to `/login`.

**Cause:** Auth middleware intercepts the health path and the checker lacks credentials; matcher requires `200`.

**Remediation:** Isolate a minimal health endpoint on the management network, safely exempt it from interactive login flows, restrict sources via firewall/routing, and disclose zero details. Never switch the matcher to "accept any 3xx" blindly.

## 19. Lab: Proving Health Checks Actually Improve Availability

### 19.1. Topology and Assumptions

Build an isolated lab with HAProxy (or equivalent LB) fronting three app instances:

```text
                  Load Generator / Client
                            |
                            v
                    HAProxy :8080
                    /      |       \
                   /       |        \
                  v        v         v
             App A      App B       App C
          10.20.40.11 10.20.40.12 10.20.40.13
               |          |          |
             /ready     /ready     /ready
               \          |          /
               Optional Shared Dependency
```

Goals:

1. Verify the LB evicts App B when App B turns unready while A and C keep serving.
2. Measure **detection time**, **recovery time**, request errors, and load shift onto surviving backends.
3. Verify health checkers do not manufacture an outage on brief blips or shared-dependency slowdowns.
4. Test **graceful draining** and safe pool re-entry.
5. Verify **direct access** and unauthorized health endpoint access from client networks are **blocked**.

Keep test load **below A+C's combined capacity**; otherwise evicting B triggers capacity starvation that obscures test goals.

### 19.2. Test Application Contract

Each App exposes:

```text
GET /ready
  200 if instance is ready for new requests
  503 if actively draining or locally unready

GET /live
  200 while process makes progress

GET /work
  200 + instance ID under normal operation
  Can simulate controlled latency/errors in authorized lab
```

Do not point health probes at `/work` while injecting faults to simulate specific failures; keep roles distinct. All **fault injection** must stay inside an authorized lab with bounded duration/load and rollback.

### 19.3. Test Matrix

| Test ID | Lab action | Expected outcome | Evidence |
|---|---|---|---|
| **HC-01 Baseline** | A/B/C all ready; send valid requests | LB distributes per chosen algorithm | Per-target counts, status, latency |
| **HC-02 One-node failure** | B returns consecutive `503 /ready` | B evicted after threshold; A/C absorb new traffic | Health events, target state, user errors |
| **HC-03 Recovery** | B resumes `200 /ready` | B returns UP after success threshold | State transition, latency, traffic distribution |
| **HC-04 Transient timeout** | One random probe to B times out in lab | Stays UP when threshold requires multiple failures | Consecutive failure count, no state flip |
| **HC-05 Slow startup** | One App boots slowly | Receives no early traffic; honors startup policy | Deployment events, ready timestamp |
| **HC-06 Shared dependency** | Shared dependency slows down in test env | No restart storm or unintended all-unhealthy outage | Pod restarts, health states, user SLIs |
| **HC-07 Wrong health path** | LB probes `/missing` instead of `/ready` | Checker rejects per matcher; alert flags path/config | Probe HTTP status, config version |
| **HC-08 Host/SNI mismatch** | Wrong Host/SNI in HTTPS lab | Probe fails explicitly; trust never weakened | TLS error, certificate identity |
| **HC-09 Firewall blocks checker** | Block health checker test IP per lab policy | LB sees path failure while other paths stay up | Firewall logs, TCP observations |
| **HC-10 Graceful drain** | Mark B draining during long-running request | B gets no new requests; active request finishes within deadline | In-flight requests, 5xx/resets |
| **HC-11 Insufficient capacity** | Drop healthy nodes while raising bounded test load | Measures latency/5xx and triggers load shed/autoscale per policy | Capacity, request SLI, queue |
| **HC-12 Checker disagreement** | Test differing source paths in lab | Exposes health divergence across paths/zones | Per-checker logs, sources, routes |
| **HC-13 Health endpoint exposure** | Client outside trust boundary calls `/health/details` | Internal metadata/secrets inaccessible | Firewall/access logs and HTTP status |
| **HC-14 Idle passive-only target** | NGINX passive proxy with zero traffic to B | No automatic active probe detects B dead | Proxy metrics/logs, state |
| **HC-15 Retry safety** | Simulate side-effecting request losing response in lab | No duplicate business execution beyond idempotency policy | Request IDs, idempotency store, app logs |
| **HC-16 Full-path synthetic** | External probe hits API over DNS/TLS/LB | Catches failures invisible to target health | Synthetic result, correlation ID |

**HC-15** must use **synthetic, non-production mock transactions only**. Never intentionally retry live financial, email, or destructive production operations to test idempotency.

### 19.4. Timing Definitions and Calculations

Record:

```text
t0 = time backend fault begins (injected)
t1 = time checker observes first failure
t2 = time LB marks target DOWN
t3 = time target stops receiving NEW requests
t4 = time application begins recovering
t5 = time LB marks target UP
t6 = time target receives NEW requests again
```

Illustrative metrics:

\[
T_{\mathrm{detect}} = t_2 - t_0
\]

\[
T_{\mathrm{reroute}} = t_3 - t_0
\]

\[
T_{\mathrm{return}} = t_6 - t_4
\]

Never collapse these into "health interval" or start timing only when an app logs a crash. If LB state flips at `t2` while an existing keep-alive connection keeps sending requests to B, analyze connection reuse to explain `t3`.

### 19.5. Sample Lab Report

```text
Test: HC-02 - One node becomes not ready
Environment: isolated lab
Proxy: HAProxy / be_app
Target: app02 / 10.20.40.12:8080
Check: GET /ready, status=200
Policy: inter=5s, fall=3, rise=2

Expected:
  App02 excluded from new traffic after failed checks.
  App01/App03 serve requests within configured SLO.
  No unexpected duplicated side-effect operations.

Evidence:
  [ ] HAProxy state transitions with timestamp
  [ ] App02 readiness responses
  [ ] Per-target traffic distribution
  [ ] Client error rate and latency
  [ ] Rollback/recovery observation

Result: PASS / FAIL / INCONCLUSIVE
Reviewer: ...
```

If per-target evidence or new-vs-existing request separation is missing, record **INCONCLUSIVE** for the unverified portion. Never stamp the entire data path healthy just from UI "green/red" dots.

## 20. Runbook When Multiple Targets Flip DOWN Simultaneously

### 20.1. Confirm Impact and Scope

1. **Confirm scope:** one target, one zone, one pool, or the whole service?
2. **Check user SLIs:** HTTP 5xx, latency, synthetic probes, gRPC statuses—not just healthy target counts.
3. **Correlate timeline:** recent config/deploys, cert rotations, firewall edits, dependency incidents, scaling events.
4. **Inspect checker source:** LB instance/zone, source IP, protocol/path/port, response matcher.
5. **Separate local vs. shared faults:** if all targets fail together, inspect shared dependencies and the control plane before restarting apps one by one.
6. **Evaluate remaining capacity:** can read-only/degraded mode or traffic shedding preserve core functionality?
7. **Protect data and access:** never open firewalls to `0.0.0.0/0` or disable mTLS/auth just to make checks turn green.
8. **Controlled recovery:** roll back breaking changes, scale capacity, fix dependency/path/trust, or tune policy with evidence.
9. **Monitor recovery:** healthy counts, traffic balance, error rates, SLOs, cold starts, retries, caches.
10. **Post-incident review:** root cause, false positives/negatives, detection/recovery times, preventive actions.

### 20.2. Dangerous Reactions to Avoid

**Never** reflexively:

- Hardcode all health checks to return `200` to "fix" an outage.
- Disable liveness/readiness cluster-wide and mute alerts.
- Set massive timeouts while backends are genuinely dead.
- Drop `fall=1` everywhere without checking false-positive risk.
- Restart all Pods during a shared DB outage.
- Enable unlimited proxy retries to mask 5xx responses.
- Open `0.0.0.0/0` in firewalls/SGs to health or admin ports.
- Disable backend TLS verification or mTLS so probes pass.
- Fail open to arbitrary targets without understanding whether the platform handles it safely.

Any emergency exception requires **narrow scope, expiration, approval, monitoring, and rollback**. Restoring uptime by dismantling security controls often triggers a worse incident.

### 20.3. When to Proactively Drain a Backend

A backend suffering a memory leak or local CPU saturation can be drained proactively to protect clients. Before draining, verify:

1. Does the remaining pool have enough healthy capacity?
2. Does the backend hold long-lived connections?
3. Does the app hold local session state needing migration or shared stores?
4. Has the LB observed draining status and stopped new requests?
5. What logs, heap dumps, or diagnostics must be preserved before restart?
6. Will the returning node need warm-up / slow start?

Even a **justified** eviction will breach SLOs if surviving nodes saturate. Tie readiness eviction to capacity and circuit-breaking strategy.

## 21. Review Exercises and Design Thinking

### Q1. TCP health check passes while `/checkout` consistently returns 500. Why?

**Hint:** TCP checks only verify socket accepts; app handlers or dependencies may be broken. Use proper HTTP/gRPC readiness semantics and request SLIs.

### Q2. Should liveness run a SQL query every 5 seconds?

**Hint:** Usually no. Shared DB blips can restart all Pods simultaneously, worsening load and prolonging outages. Liveness should focus on unrecoverable local process hangs.

### Q3. Does `fall=3`, `inter=5s` guarantee fault detection in exactly 15 seconds?

**Hint:** No. Timing depends on probe phase, timeouts, scheduling, jitter, fast/down intervals, and control-plane propagation. Estimate only with exact LB semantics.

### Q4. Why configure `rise` instead of re-enabling targets after one passing check?

**Hint:** To prevent flapping and stabilize recovering nodes. Pair with slow start/ramp-up, while avoiding thresholds so high they needlessly delay recovery.

### Q5. An API has 4 nodes at 100 rps each under 250 rps load. What happens if 2 nodes fail?

**Hint:** Theoretical capacity drops to 200 rps, below 250 rps demand; the system needs load shedding, autoscaling, or traffic reduction—health checks do not invent capacity.

### Q6. All Pods sharing a DB flip not-ready when the DB slows down. Does this always help?

**Hint:** No. Without independent backends or fallbacks, all-unhealthy knocks out even working endpoints. Design around business capabilities and SLOs.

### Q7. Does `Readiness=false` guarantee a Pod finished all in-flight requests?

**Hint:** No. Readiness drives endpoint routing; graceful shutdown requires app draining, grace periods, and ingress/LB synchronization.

### Q8. Why might a cloud LB report healthy while users cannot resolve the public hostname?

**Hint:** LB target health tests the backend path; public DNS lives at another layer. Add external synthetic end-to-end monitoring.

### Q9. Does a passing HTTPS health probe prove backend TLS certificates are properly verified?

**Hint:** Not necessarily. Some LBs apply different verification rules to probes vs. data traffic; verify CA/SAN/SNI enforcement on both probe and data planes.

### Q10. Does NGINX Open Source with `max_fails` on two servers actively poll `/ready` when idle?

**Hint:** Not by default in passive mode. Distinguish passive checking from NGINX Plus active checks or external service discovery.

### Q11. Why can a `302 /login` redirect break an HTTP health check?

**Hint:** The checker expects `200` while auth middleware intercepts the probe path. Isolate a minimal network-restricted health endpoint instead of accepting all `3xx`.

### Q12. A backend has valid TLS/mTLS, yet a firewall blocks the health checker. Is the backend "broken"?

**Hint:** Not necessarily. Reachability from the checker's path differs from local health; inspect source IPs, security groups, routes/ports, and real client paths.

### Q13. A restarted node rejoins, immediately overloads, and drops again. What helps?

**Hint:** Warm-up readiness, slow start, concurrency limits, capacity planning, and curbing retries/cold-cache spikes—not merely inflating thresholds.

### Q14. Why can 5xx-based passive health checks evict all nodes during a DB outage?

**Hint:** Every backend returns 5xx due to the shared dependency even though local processes are fine. If 5xx marks every target unhealthy, zero targets remain; separate local faults from shared dependency errors and tune matchers.

### Q15. Should `GET /ready` expose database hosts, connection strings, and stack traces?

**Hint:** No. Keep responses minimal, restrict detailed diagnostics behind authenticated admin endpoints, omit secrets from bodies/logs, and lock down probe paths.

### Q16. When both cloud LB and Kubernetes run health checks, what must be verified?

**Hint:** Kubernetes readiness/EndpointSlices and cloud LB target health check different layers; map propagation delays and test user-facing synthetic paths.

### Q17. Is it safe for a proxy to retry `POST /payment` to another backend after a timeout?

**Hint:** Never assume so. The first backend may have committed before the response dropped. Use idempotency keys, careful retry policies, and bounded attempts.

### Q18. Does `HTTP 200 /ready` mean the service achieved 99.9% availability?

**Hint:** No. Health checks probe one endpoint; availability SLIs measure valid user requests over a window, capturing DNS, TLS, auth, and app failures invisible to probes.

## 22. Safe Health Check and Availability Design Checklist

- [ ] Complete diagram covers client → CDN/WAF → LB → ingress/mesh → backend → dependencies with trust boundaries.
- [ ] Every layer documents **which health check runs, targeting what, from which source, and for what decision**.
- [ ] Clearly separates active vs. passive checks without assuming every proxy enables active probing by default.
- [ ] Separates liveness, readiness, and startup; liveness avoids unnecessary dependence on shared DBs/networks.
- [ ] Probe protocol/port/path/Host/SNI/TLS/mTLS match real data paths and checker capabilities.
- [ ] HTTP/gRPC status matchers enforce accurate semantics (`302`, `401`, `503` explicitly handled).
- [ ] `/ready` reflects genuine capacity for **new traffic**, not a hardcoded 200.
- [ ] Health handlers are fast, bounded by timeouts, side-effect-free, and avoid heavy per-probe dependency queries.
- [ ] Optional dependencies do not mark entire instances unready when core features still work.
- [ ] Policies cover **shared dependency failures** and tested **all-unhealthy / fail-open / fail-closed** behavior.
- [ ] `interval`, timeout, failure/success thresholds, startup windows, and hysteresis match SLOs and noise profiles.
- [ ] Capacity headroom survives node or zone loss; health checks never replace autoscaling or load shedding.
- [ ] Slow start/warm-up or load ramp-up protects newly added or recovering nodes.
- [ ] Graceful shutdown/draining handles in-flight requests, HTTP/2, gRPC, WebSockets, and sticky sessions.
- [ ] Retry policies bound timeouts, attempts, idempotency, and retry budgets without amplifying dependency outages.
- [ ] Distinctly tracks Kubernetes probes, EndpointSlices, ingress/cloud LB target health, and propagation delays.
- [ ] Monitors cloud LB per-zone checker state, cross-zone routing, target registration, and health reason codes.
- [ ] NGINX OSS/Plus, HAProxy, and orchestrators configured per **verified real capabilities and versions**, never copy-pasted syntax.
- [ ] Health endpoints enforce network restrictions and auth where supported; public endpoints never leak topology/secrets.
- [ ] Never disable backend TLS verification, CA/SAN/SNI checks, or firewalls just to make probes pass.
- [ ] Tracks `healthy targets`, probe failures/latency, state transitions, 5xx, per-target latency, capacity, and deploy events.
- [ ] Runs synthetic end-to-end checks verifying DNS/TLS/LB/app beyond `/ready`.
- [ ] Logs capture timestamps, checker IDs, targets, reasons, policy versions, and correlation IDs per product support.
- [ ] Playbooks cover single-node, multi-zone, shared dependency, false-positive/negative, and all-unhealthy scenarios.
- [ ] Negative tests verified: wrong path/Host/SNI, firewall blocks, invalid certs, target down, and flapping.
- [ ] Tested zero-healthy-target behavior, active connections, and sticky session failover.
- [ ] Deployments use staged rollout/canary, rollback, out-of-band management, and post-change observation windows.
- [ ] Validation records PASS/FAIL/INCONCLUSIVE from concrete evidence, never UI colors or lone HTTP 200s.
- [ ] Health policy changes undergo security, capacity, and incident-response review—not just app-team review.

**Remember:** A health check is a **traffic-steering signal**, not absolute proof that an application works flawlessly. It improves availability when it **accurately detects unservable nodes**, excludes them cleanly over an appropriate window, and shifts traffic to nodes **with sufficient headroom**. It degrades availability when overly sensitive, coupled to shared dependencies, triggering restart storms, causing all-unhealthy blackouts, or dropping in-flight connections. Strong designs combine **sound health semantics, hysteresis, graceful draining, capacity headroom, protected health endpoints, multi-layer observability, and synthetic SLO tests** to keep services both available and secure.
