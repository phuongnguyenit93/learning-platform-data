# API Versioning, Rate Limiting, and Backend Overload Protection on Alibaba Cloud

In the **CLOUD_PROVIDERS_ALIBABA** module, learners study how to build and operate applications on Alibaba Cloud, from account/RAM governance, VPC, ECS, OSS, RDS, ACK, and serverless to event integration, security, monitoring, and cost control. This lesson in the **API and Workflow Orchestration** chapter focuses on three tightly coupled concerns: **API version management**, **appropriate traffic limiting (rate limiting)**, and **protecting backends when demand exceeds serving capacity**.

Running scenario: an online learning platform runs **Spring Boot** on **Alibaba Cloud Container Service for Kubernetes (ACK)**, stores orders in **ApsaraDB RDS**, uses **Tair/Redis** for caching, and **ApsaraMQ** for asynchronous jobs. Web/mobile clients call `GET /api/v1/courses`, `POST /api/v1/enrollments`, and `POST /api/v1/orders`. The app needs to roll out API v2 without breaking v1 clients, prevent one tenant from monopolizing QPS, block bots sending thousands of requests/second, and mitigate cascading failures when RDS slows down.

Three questions must be answered before declaring thresholds:

1. **Which version** and contract do clients call? Is it a breaking change or must compatibility be preserved?
2. **Who/which request type** is allowed how many resources within a time window or concurrently?
3. When **downstream nears overload**, where does the system return `429`, `503`, or enqueue work, how do clients retry, and how do we prevent duplicate payments/enrollments?

> **Scope and updates:** Alibaba Cloud offers **Cloud-native API Gateway**, **Traditional API Gateway**, **Microservices Engine (MSE) Cloud-native Gateway/Microservices Governance**, **Application Load Balancer (ALB)**, and **Web Application Firewall (WAF 3.0)**. **They do not share a single UI or feature set**: version management, throttling scopes, response codes, and deployment models differ by product, version, Region, edition, and time. Examples reflect documentation verified through **29/11/2026**; QPS/SLO numbers in this lesson are **assumed lab values**, not Alibaba Cloud quotas or SLAs.

## 1. Learning objectives

After this lesson, learners can:

1. Distinguish **API contract versions**, **gateway release versions**, **backend deployment revisions**, and **TEST/PRE/RELEASE environments**.
2. Decide when an API needs v2 versus an implementation upgrade keeping v1, and write a **backward-compatibility policy**.
3. Describe versioning via **path/query/header**, OpenAPI contracts, deprecation/sunset, and multi-version routing.
4. Explain differences between **Cloud-native API Gateway** and **Traditional API Gateway** in versioning/history/traffic management.
5. Distinguish **QPS/RPS, quotas, bursts, concurrency, in-flight requests, queues, latency, throughput**, and rate-limiting algorithms.
6. Design limits by **API/route, authenticated tenant, application, user, IP**; avoid trusting self-declared client headers.
7. Configure **Traffic Control, Concurrency Control, Circuit Breaking** in Cloud-native API Gateway and understand the default `429` status.
8. Distinguish **gateway-local throttling** from **global/distributed rate limiting** as gateway replica counts grow.
9. Use `429 Too Many Requests`, `Retry-After`, consistent error bodies, and client exponential backoff + jitter.
10. Protect Spring Boot/RDS via **bounded concurrency, connection pools, timeouts, bulkheads, circuit breakers, queues/outbox, and caching**.
11. Prevent **retry amplification** and **duplicate side effects** on `POST /orders` with idempotency keys and transactional outbox.
12. Combine **WAF/ALB/ACK/HPA/CloudMonitor/SLS** at the proper functional layers without blindly stacking policies.
13. Measure and tune thresholds from **p95 latency, error budgets, backend capacity, RDS pool saturation, and load tests** rather than guessing numbers.
14. Practice publishing v1/v2, setting route-level rate/concurrency limits, verifying HTTP statuses, canarying, and rolling back in a lab environment.
15. Write runbooks for traffic spikes, bot traffic, slow backends, open gateway circuits, or v2 regressions.
16. Build a **security–performance–cost** matrix for each control layer and report verifiable outcomes.

## 2. Architectural overview: API Gateway does not replace the application

### 2.1. Typical request flow

~~~mermaid
flowchart LR
  C["Web / Mobile / Partner"] --> DNS["Domain + TLS"]
  DNS --> WAF["WAF 3.0 if needed for bot/HTTP flood"]
  WAF --> GW["Cloud-native API Gateway"]
  GW --> AUTH["Authenticate + identify tenant"]
  AUTH --> LIMIT["Rate / concurrency / circuit policies"]
  LIMIT --> ROUTE["Route v1 / v2 + canary"]
  ROUTE --> ACK["Spring Boot on ACK / ECS / SAE"]
  ACK --> RDS["ApsaraDB RDS"]
  ACK --> CACHE["Tair / Redis"]
  ACK --> MQ["ApsaraMQ / EventBridge"]
  GW -.-> OBS["CloudMonitor + SLS + tracing"]
  ACK -.-> OBS
~~~

This is a **reference architecture**, not a mandate to put WAF and every gateway layer on every path. Some systems use **ALB Ingress**, others use MSE gateway and service governance; **avoid chaining multiple gateways on the same path without clear benefit**, as that increases latency, failure points, and cost.

### 2.2. Which product protects against which problem?

| Service/Layer | Good at protecting/coordinating | Does NOT handle automatically |
| --- | --- | --- |
| **Cloud-native API Gateway** | API lifecycle/versions, routes, auth, per-route traffic/concurrency/circuit policies, plugins, observability | Business idempotency and RDS transactions |
| **Traditional API Gateway** | API groups/stages, release history, throttling by API/App/User/custom parameters | Runtime Spring Boot bulkheads and schema compatibility |
| **MSE Microservices Governance** | Service-level Sentinel throttling, isolation, circuit breaking for HTTP/RPC dependencies | Public edge WAF, root tenant auth |
| **ALB** | Load balancing/health checks, basic request-rate limits | WAF-style content/bot detection, full API governance |
| **WAF 3.0** | HTTP floods, bot abuse, custom rate/security rules | Post-auth fair-share business quotas |
| **ACK HPA** | Scale pods from observed/custom metrics | Instant admission control, DB capacity guarantees |
| **RDS/Redis/SMQ** | Database/cache/queue primitives | Replacing gateway authentication or client contracts |
| **Application code** | Business auth, idempotency, cost/order limits, graceful degradation | Blocking DDoS before requests enter the VPC |

### 2.3. Responsibilities across both gateway and backend

- **Gateway** drops excess traffic early, cutting QPS hitting RDS/ACK.
- **Backend** still validates tokens/tenants, prevents duplicates, and bounds dependency concurrency because internal callers/consumers may **bypass the public gateway**.
- **Database** has finite connections, CPU, IOPS, and transaction throughput; adding Pods does not give RDS infinite scale.
- **Clients** must understand 429/503/`Retry-After`, retry with backoff, and supply idempotency keys; immediate tight retries can lock the gateway into overload.
- **Observability** must separate proactive gateway rejections from backend failures caused by downed downstreams.

## 3. API version: contract differs from deployment revision

### 3.1. Four often-confused types of "version"

| Type | Example | Meaning |
| --- | --- | --- |
| **Client-visible API contract version** | `/api/v1/orders`, `/api/v2/orders` | Request/response/schema/semantics contract clients call |
| **Gateway configuration release** | `release-2026-11-29-01` | Published snapshot of route/policy/backend mappings with release history |
| **Backend build revision** | `orders-service:2.7.3`, Git SHA | Deployed code artifact; may serve both v1 and v2 |
| **Environment/stage** | `TEST`, `PRE`, `RELEASE` or gateway instances | Traffic, credentials, and backend URLs per environment |

**When API v1's contract stays unchanged and you deploy service 2.7.3**, clients do not need to move to `/v2`. Conversely, a backend can simultaneously serve two contract versions **v1/v2** from one deployment or two deployments. **API version is not a Kubernetes image tag.**

### 3.2. When is a change breaking?

| Change | Usually compatible? | Notes |
| --- | --- | --- |
| Add optional JSON response field | Usually yes, if clients ignore unknown fields | Strict generated decoders can break; run contract tests |
| Add new endpoint | Usually yes | Update access policies/version discovery |
| Add optional query parameter preserving old default | Usually yes | Must retain legacy request semantics |
| Remove/rename response field | **No** | Breaks clients parsing old field |
| Change `amountMinor` from number to string | **No** | Schema/type contract changed |
| Switch pagination from offset to mandatory cursor | **No** | Requires migration/dual support |
| Change `POST /orders` creation to background `202` | Potentially breaking | HTTP status and workflow contract changed |
| Tighten auth/scope requirements | Potentially breaking | Security changes need rollout and notice |
| Add new enum value | Potentially | Exhaustive client switch statements may fail |
| Change default sort or status semantics | Potentially breaking | Semantics matter as much as JSON shape |
| Cut rate quota 1000→100 RPS | **Client-visible behavioral change** | Even if OpenAPI schema is unchanged, clients may get 429 |
| Fix bug aligning output to spec | Needs assessment | Clients might rely on old out-of-spec behavior |

**Safe rule:** version when **two behaviors cannot coexist compatibly**; write a **migration guide** rather than slapping `v2` into URLs lightly. For public/partner APIs, maintain v1 through a sunset window backed by usage tracking and owners.

### 3.3. Version placement: path, header, or query

~~~http
# (1) Path versioning, explicit for clients/debugging:
GET /api/v1/courses?limit=20 HTTP/1.1
Host: api.example.test

# (2) Header versioning:
GET /api/courses?limit=20 HTTP/1.1
Host: api.example.test
X-API-Version: v2

# (3) Query versioning:
GET /api/courses?api-version=v2&limit=20 HTTP/1.1
Host: api.example.test
~~~

| Option | Pros | Cons |
| --- | --- | --- |
| **Path** | Visible in logs/CDN/caches, easy routing and docs | URL changes; multiple routes to maintain |
| **Header** | Stable resource URL, cleanly isolates version in headers | Requires proper `Vary` cache and proxy headers; harder to test in browsers |
| **Query** | Easy to debug, explicit version | Cache key/query normalization differences, longer queries |
| **Media type/content negotiation** | Versions the representation itself | Higher complexity, no default UI support |

For a learning API serving diverse clients, **path `/api/v1` and `/api/v2`** is usually easiest to operate—pick **one consistent standard**. Never mix styles ad hoc or silently change the default version when omitted.

### 3.4. Illustrative v1 and v2 contracts

**v1**:

~~~json
{
  "courseId": "course-1001",
  "price": 1299000,
  "available": true
}
~~~

**v2**:

~~~json
{
  "id": "course-1001",
  "price": {
    "currency": "VND",
    "minorUnits": 1299000
  },
  "enrollmentStatus": "OPEN"
}
~~~

Renaming `courseId` to `id`, turning `price` from a number into an object, and changing boolean `available` into an enum are **breaking changes**; serve both contracts via versioned routes during the migration window. If RDS stores `price_minor_units` as source of truth, v1 and v2 can simply project **two distinct DTOs** without duplicating business transactions.

### 3.5. Version policy and compatibility testing

Example policy:

- Public APIs use major `v1/v2` for breaking contract changes.
- Nonbreaking changes ship within the same major version alongside OpenAPI specs and contract tests.
- Support **v1 for at least 90 days after v2 becomes available** once partners are notified; 90 days is an **internal sample**, not an Alibaba Cloud standard.
- Any quota/auth change includes release notes and impact analysis even without a major version bump.
- Clients send `User-Agent`/client version or app identity sufficient to measure v1 adoption without logging raw PII.
- Define **deprecation**, sunset dates, and notification channels. Consider standard HTTP `Deprecation`/`Sunset` headers where appropriate, never relying on headers as the sole communication channel.
- Enforce an **OpenAPI diff gate** in CI and test v1/v2 concurrently via staging contract + integration tests.

## 4. Alibaba Cloud API Gateway: version and release specifics

### 4.1. Cloud-native API Gateway: Shared API vs Instance-scoped API

**Manage REST APIs** docs updated **10/08/2026** describe two API types:

- **Shared API**: API definition publishable to selected gateway instances/domains; supports API version management and canary releases by weight/content/tag per product UI.
- **Instance-scoped API**: defined/managed inside a single gateway instance; supports scoped operation publishing and routing per config.
- **Important:** **Add Version** in Cloud-native API Gateway per current docs **applies only to Shared APIs**. Do not look at a Shared API Console path and assume Instance-scoped APIs offer it too.
- Shared API version identifiers support `Path`, `Query`, or `Header`, with paths formatted like `/{base_path}/{version}/{operation_path}`; the version sits right after the API base path rather than automatically applying to every route type.
- When publishing, the **right domain, gateway instance, and backend service association** determine where traffic flows.

### 4.2. Traditional API Gateway: TEST/PRE/RELEASE and history switching

**Traditional API Gateway** offers **TEST, PRE, RELEASE** (plus supported custom environments). The same API definition can target different backend URLs per environment; callers select stages via **domain bindings** or the `X-Ca-Stage` header when configured.

**Version management** docs updated **26/08/2026**:

1. Edit the API definition and **Save**—changes do **not automatically apply to production**.
2. Run **Compare differences** against the previous published config.
3. Publish to the target environment, starting with TEST/PRE.
4. **Release History** keeps records of version, environment, publish time, and remarks.
5. You can **Switch to this version** to replace the active release in that environment.

**Note:** "version" in **Release History** refers to **configuration/release history**, not necessarily v1/v2 client-visible business contracts. Rolling back a gateway route **does not** roll back RDS migrations, message schemas, or committed side effects.

### 4.3. Canary rollout is not an API major version

~~~mermaid
flowchart LR
  API["/api/v2/courses"] --> G["Gateway publish"]
  G -->|"95% requests"| V2A["Backend revision v2.1 stable"]
  G -->|"5% requests"| V2B["Backend revision v2.2 canary"]
  V2A --> RDS["RDS schema compatible"]
  V2B --> RDS
  OBS["p95 / 5xx / 429 / business metrics"] -.-> G
~~~

**Canary** splits traffic across two **deployment revisions sharing the same contract**, e.g., 5% → 25% → 100%. Cloud-native API Gateway docs describe **By Percentage (Multi-service), By Content (Multi-service), By Tag** modes, where percentage weights must sum to 100. Never call a 5% canary "v2 API" if both backends implement `/api/v1`.

**Never randomly canary mutating POSTs with traffic mirroring** (as opposed to traffic splitting), because mirroring can **deliver the same write request to both backends**. Traffic replication is safer for **read-only** paths or isolated side-effect-free mirrors.

### 4.4. Backward-compatible database strategy

When API v2 changes price/enrollment data:

1. **Expand** the RDS schema first: add new columns/tables compatibly without dropping v1 columns still in use.
2. Deploy backends capable of compatible read/write and mapping both v1/v2 response DTOs.
3. Canary a small cohort, verifying RDS/Redis/ApsaraMQ payload compatibility.
4. Backfill/migrate data and shift client usage while measuring telemetry.
5. **Contract**: drop v1 columns/endpoints only after sunset once zero consumers depend on them.
6. Gateway/backend rollbacks must never fail because the DB schema moved forward; avoid irreversible migrations during canary windows.

### 4.5. Release and rollback checklist

| Step | Required evidence |
| --- | --- |
| Versioned API contract | OpenAPI `v1`, `v2`, and changelog |
| Threat/abuse model | Auth, tenant identity, rate policies, request complexity |
| TEST/PRE or staging gateway | Isolated backend and test data, never touching production RDS |
| Diff comparison | Changes to paths/methods/hosts, policies, upstreams, timeouts/retries |
| 1–5% Canary | Appropriate sample clients/tenants, no broken payment workflows |
| Observability | Gateway vs backend status distribution, latency, QPS, business errors |
| Rollout | Clear exit criteria for 5→25→100% |
| Rollback | Release version + prior backend revision + DB compatibility |
| Sunset | Client adoption metrics, announcement, deadline, fallback |
| Audit | Owner, approver, RAM/route/policy changes, timestamps, evidence |

## 5. Rate limit, quota, concurrency: three distinct metrics

### 5.1. Definitions with units

| Concept | Definition | Example |
| --- | --- | --- |
| **QPS/RPS** | Requests received or served per second | `GET /courses` 200 RPS |
| **Rate limit** | Max requests per time unit, usually per client/key/route | 10 req/s/user, burst 20 |
| **Quota** | Total usage volume over a longer cycle | 10,000 req/day/app |
| **Burst capacity** | Localized spike of requests allowed through | 20 reserved tokens |
| **Concurrency** | Requests **actively executing at once**, not per second | Max 50 in-flight POSTs |
| **Backend throughput** | Requests completed/second within SLA latency | 150 successful orders/s |
| **Latency p95/p99** | 95%/99% of requests finish within threshold | 95% under 300ms |
| **Queue depth/wait** | Requests/tasks waiting for service | 40 waiting for DB connections |
| **Load shedding** | Early rejection when resources run low | Return 429/503 before RDS dies |

A service taking **100 RPS** where each request holds a resource for **2 seconds** carries roughly **200 in-flight requests**, whereas 100 RPS at 100 ms holds only ~10 in-flight under steady state. Hence **rate limits alone do not protect backends against slow long-running requests**.

### 5.2. Little's Law for concurrency budgeting

In steady state, we can approximate:

\[
L=\lambda W,
\]

where `L` is average concurrent requests in the system, `λ` is throughput (requests/s), and `W` is average residence time (seconds). For instance, **120 RPS × 0.25s = 30 in-flight requests**. If RDS slows down and `W` climbs to 2s, the same 120 RPS produces **240 in-flight**, saturating thread pools and DB connections.

**This is an average-case formula**, not a substitute for p95/p99, burst distributions, or load tests. Concurrency caps need headroom; never tune mechanically from the formula alone.

### 5.3. Why IP-only limiting falls short

Many students at the same campus or company share **one public NAT IP**; throttling 10 req/s/IP can block an entire classroom. Conversely, botnets with thousands of IPs bypass IP-only quotas effortlessly. Prefer:

- **Authenticated consumer/application IDs** for customer/partner caps.
- Trusted **Tenant IDs** from verified tokens (never raw `X-Tenant-Id`).
- **User IDs** for intra-tenant fairness.
- **Source IP** strictly as a supplementary layer for abuse detection or protecting anonymous endpoints.
- **Global route/backstop caps** as a safety net when key-level policies miss.
- Dedicated **concurrent request/cost-unit caps** on heavy endpoints rather than a single flat QPS across everything.

Behind a CDN/WAF/ALB, `X-Forwarded-For` can list multiple proxy hops; configure the **trusted proxy chain** to extract real client IPs reliably instead of trusting raw Internet headers.

## 6. Rate-limiting algorithms and fairness/burst trade-offs

### 6.1. Token bucket

A **Token bucket** refills at rate `r` tokens/second up to capacity `B`. Each request spends 1 token (or more if cost-weighted); requests proceed if tokens exist, otherwise they are **rejected or bounded-queued**.

~~~mermaid
flowchart LR
  R["Refill: r tokens/s"] --> B["Bucket: max B tokens"]
  REQ["Incoming request"] --> CH{"Token available?"}
  B --> CH
  CH -->|"Yes"| OK["Consume token, forward"]
  CH -->|"No"| STOP["Reject 429 or bounded wait"]
~~~

Example: `r=20 req/s` and `B=40`; after an idle period, a client can burst up to 40 requests immediately, then continue at the refill rate. **It is not strictly 20 requests in every 1-second window**: buckets let clients spend accumulated credits, suiting bursty human traffic.

**Traditional API Gateway docs note (08/2026):** default throttling plugins at **second-level** use token bucket and may queue requests; `blockingMode: QUICK_RETURN` enables **fail-fast 429** instead of waiting for tokens. Minute/hour/day limits use **fixed windows** per docs. Never assume every gateway/plugin runs the same algorithm.

### 6.2. Fixed window, sliding window, and leaky bucket

| Algorithm | Principle | Strengths | Weaknesses |
| --- | --- | --- | --- |
| **Fixed window** | Count requests in calendar windows, reset on boundaries | Simple, cheap | Up to ~2x limit spike across two adjacent windows |
| **Sliding window log** | Track timestamps over true rolling window | Fair/accurate | Memory/state overhead per request |
| **Sliding window counter** | Weighted interpolation across 2 windows | Compact state | Approximate error |
| **Token bucket** | Refill tokens, admit bursts up to B | Fits bursty user traffic | Must bound burst and concurrent pressure |
| **Leaky bucket** | Drain queue at steady rate | Smooths traffic | Adds latency or memory risk if queue unbounded |
| **Concurrency semaphore** | Allow at most N in-flight slots | Stops slow requests exhausting resources | Does not cap requests/minute |
| **Cost-weighted tokens** | Heavy endpoints consume more tokens | Fair-share by CPU/IO or AI tokens | Requires cost profiling; less simple |

**Never assume a local sliding-window limiter automatically enforces a global cap**: with 10 gateway instances each holding local tokens, aggregate traffic can be far higher.

### 6.3. Multiple layers instead of one site-wide QPS

Illustrative lab plan:

| Layer | Sample policy | Why |
| --- | --- | --- |
| Global gateway `/api/v2/**` | 500 RPS | Protect overall gateway & backend |
| Route `GET /courses` | 300 RPS, reasonable burst | Relatively light, cacheable reads |
| Route `POST /orders` | 60 RPS route-wide | RDS writes + payment workflows with side effects |
| Authenticated tenant | 30 RPS/tenant, plan-based | Cross-tenant fairness |
| Anonymous IP | 5 RPS/IP | Curb scraping/brute force, minding shared NAT |
| Heavy export | 3 concurrent exports/tenant | Curb long requests and RAM/IO pressure |
| RDS write dependency | Max 40 concurrent SQL write flows | Stay within connection/lock budget |
| Async enrollment queue | Bounded capacity, DLQ, and retries | Avoid holding HTTP connections on slow workflows |

Numbers are **sizing examples**, not auto-inferred gateway policies or published Alibaba Cloud limits. A request may hit multiple policies; always know **which policy rejected it** to support clients. Never key tenant quotas off unauthenticated client `X-Tenant-ID` headers.

### 6.4. Rate limits do not replace authorization or billing quotas

- **Rate limiting:** manages burst/velocity over short windows to protect system stability.
- **Quota:** caps cumulative usage per plan/contract (daily calls, records, tokens).
- **Authentication:** proves who the caller is.
- **Authorization:** decides which resources/tenants the caller may access.
- **Billing/accounting:** meters valid contractual units; explicitly define whether retries/429s count.
- **WAF:** blocks abusive HTTP patterns; may block pre-auth and lacks application tenant awareness.

Never use short-TTL Redis rate limiters as **billing/credit ledgers**. Financial deductions, paid quotas, and reservations require a transactional authoritative store or reliable atomic mechanism.

### 6.5. Bursts and RDS connection pools

A client can send 40 requests in 100 ms and pause. A token bucket with burst 40 lets all 40 through; if each holds an RDS connection for 500ms, 40 concurrent DB calls can saturate the pool. Pair rate limits with independent **concurrency caps**, bounded worker queues, and timeouts. Rate limits govern **arrival rate**; concurrency caps govern **work in progress**.

## 7. Cloud-native API Gateway: configuring Throttling, Concurrency, Circuit Breaking

### 7.1. Gateway policies in 2026

Per **Configure throttling policies** (23/06/2026), Cloud-native API Gateway supports **route-level**:

1. **Traffic Control:** caps overall QPS; returns `Web Fallback Behavior` when exceeded.
2. **Concurrency Control:** caps **simultaneous in-flight requests**; blocks new requests at the threshold.
3. **Circuit Breaking:** trips when **slow-call ratio or exception ratio** exceeds thresholds given minimum request volume, stays open for a duration, then half-opens to probe recovery.

When configuring **Return Specific Content**, the default HTTP status for all three is **429** (configurable). Redirects exist for certain web flows, though **never redirect payment POSTs to another URL** as overload protection.

### 7.2. Critical detail: gateway-level QPS can be split per node

Cloud-native API Gateway docs state **gateway-level overall QPS** thresholds are divided by gateway node count and **rounded up** per node.

Documented example: route QPS=**1001** across **2 gateway nodes** ⇒ each node enforces **501 QPS**; actual aggregate can reach **1002** under even balancing without a separate global limiter.

\[
q_{\text{node}}=\left\lceil \frac{q_{\text{gateway}}}{N_{\text{nodes}}}\right\rceil.
\]

This is the **documented policy semantics**, not a promise of exact cluster-wide fairness across every plugin/algorithm. Implications:

- Skewed traffic hitting one node can trigger early 429s while another node sits idle.
- Scaling 2→3 nodes recalculates local thresholds; do not promise exact 1001 billing/business caps.
- Alert on both **per-node and aggregate** metrics; record node count during load tests.
- When needing a **strict global quota**, use a central/distributed limiter rather than summing local counters.
- **Circuit-breaker state is also maintained independently per gateway node** per API policy docs; one node may open its circuit while another still passes traffic.

### 7.3. Console configuration (Cloud-native)

1. Open **Cloud-native API Gateway Console → API** and select Region/API. For **External API**, choose target gateway instance or All Instances.
2. Go to the API's **Routes** and pick a route like `POST /orders`.
3. Select **Configure Policy → Inbound Processing → Enable Policy/Plug-in**.
4. Add **Traffic Control**, setting Overall QPS Threshold grounded in load tests.
5. Add **Concurrency Control**, setting Overall Concurrency Threshold from RDS/Hikari/thread budgets.
6. For unstable dependencies, add **Circuit Breaking**: statistical window, minimum requests, slow-call RT or exception ratio, breaker duration.
7. Configure a consistent JSON body with status `429` (or policy-appropriate code) and a clear client reason code.
8. **Publish** to the appropriate instance/environment per Shared/Instance-scoped model; verify route binding and propagation.
9. Send test traffic **through the staging gateway only**, observing `429` responses and metrics; use canary/approvals in production.
10. Log a change record and rollback/disable switch; never tweak production limits ad hoc.

**Internal APIs** follow **Instance → target instance → API → route → Configure Policy**; the UI may differ from External APIs. Never fabricate real environment API IDs, domains, or instances.

### 7.4. Illustrative planned configuration (not an official YAML import)

~~~yaml
# Lab policy model, NOT an Alibaba Cloud CLI/API payload.
api: learning-orders
route: POST /api/v2/orders
gateway_policy:
  traffic_control:
    overall_qps: 60
    reject_status: 429
    reject_code: "RATE_LIMITED"
  concurrency_control:
    max_inflight: 40
    reject_status: 429
    reject_code: "CONCURRENCY_LIMITED"
  circuit_breaking:
    statistical_window_seconds: 30
    minimum_requests: 100
    slow_call_rt_ms: 500
    slow_call_ratio_percent: 60
    open_seconds: 20
  security:
    require_authentication: true
    tenant_key_source: "verified identity; never arbitrary client header"
observability:
  compare_gateway_and_backend_status_codes: true
  capture_latency_and_reject_reasons: true
~~~

**Why not treat this as a real policy JSON?** Console/API parameters evolve across versions and products. Keep **design values** separate from **implementation schemas** and consult official docs when applying.

### 7.5. Circuit breaking: nodes do not necessarily open together

~~~mermaid
stateDiagram-v2
  [*] --> Closed
  Closed --> Open: Slow-call/error ratio exceeds threshold
  Open --> HalfOpen: Break duration elapsed
  HalfOpen --> Closed: Probe healthy
  HalfOpen --> Open: Probe fails
~~~

MSE/Cloud-native API Gateway have product-specific algorithms and parameters. Do not assume a circuit breaker shares a single global Redis lock across the whole gateway. **Measure** slow-call/error ratios and minimum sample sizes so a single low-traffic error never trips the breaker.

### 7.6. Why 429s from circuit breakers need distinct explanation

Cloud-native gateway defaults to **429** across traffic control, concurrency, and circuit breaking, yet their **application semantics differ**:

- `RATE_LIMITED`: caller exceeded rate/quota; slow down.
- `CONCURRENCY_LIMITED`: resources are saturated; retry later on schedule.
- `CIRCUIT_OPEN`: downstream is unhealthy; immediate retries won't help.
- `BACKEND_UNAVAILABLE`: if upstream returns 503 or gateway maps to 503, callers must also back off/trip client circuits.

Looking at raw HTTP 429 alone hides whether the issue is quota abuse or an unhealthy downstream; inspect **gateway response flags, reason codes, and logs/metrics**.

## 8. Traditional API Gateway and plug-ins: do not mix configurations

### 8.1. Official throttling dimensions

Traditional API Gateway **Throttling plug-in** docs (10/08/2026) support:

| Dimension | Meaning | Example |
| --- | --- | --- |
| **API** | Calls across an API bound to the plug-in | 5000 calls/min |
| **APP** | Per application credential calling APIs under the policy | 50000 calls/hour/app |
| **User** | Account owning apps, aggregate across all its apps | 500000 calls/day/user |
| **Custom parameters** | Based on configured request fields/parameters | Tenant/customer tier if identity trusted |

API/App/User thresholds can be set together, though Traditional enforces **hierarchy rules**: user-level thresholds cannot exceed API-level, and app-level cannot exceed user-level (within the same configured logic/scope). For tenant-plan quotas, use parameter-based plugins and verify schema/rules instead of stretching App/User meanings.

### 8.2. Token bucket vs fixed window and 429 codes

Traditional API Gateway defaults to token bucket for **SECOND** windows; MINUTE/HOUR/DAY use fixed windows per docs. Token bucket queues waiting for tokens; `blockingMode: QUICK_RETURN` lets requests **fail fast with 429** instead of waiting.

Common pitfalls:

- Once a **throttling plug-in** is bound to an API, legacy Console **throttling policies** no longer take effect as expected; check precedence/plugin overrides.
- Raising the old UI limit does nothing if a newer plugin overrides it.
- Never equate App quota = tenant quota if multiple tenants share an App credential.
- **API group/instance** caps can reject traffic before API-level plugin thresholds are reached.
- Default **test second-level domains** carry separate low quotas and must not benchmark production; bind a **custom domain** for published APIs.

### 8.3. Throttling error codes

Traditional API Gateway emits **HTTP 429** error codes such as:

| Sample code | Alibaba Cloud meaning |
| --- | --- |
| `T429IN` | Instance-level flow control |
| `T429GR` | API group flow control |
| `T429PA` | API-level throttling policy |
| `T429PR` | Throttling plugin rule |
| `T429ID` | Default test domain quota |
| `T429MR` | Custom throttle description |

If load tests hit 429 below expected QPS, read error codes/logs to pinpoint **which policy blocked traffic** instead of blindly raising every threshold.

## 9. Fine-grained rate limiting: key-rate-limit and global quotas

### 9.1. `key-rate-limit` in Cloud-native API Gateway

The **key-rate-limit** plug-in (09/09/2026) extracts a key from an **HTTP header** or **query parameter**, enforcing `query_per_second/minute/hour/day` rules on routes/domains.

Documented structural example:

~~~yaml
# Illustrative key-rate-limit plug-in syntax from docs.
# Use this header ONLY if a trusted component verified and set its value.
limit_by_header: x-ca-key
limit_keys:
  - key: tenant-lab-42
    query_per_second: 10
  - key: tenant-lab-99
    query_per_minute: 100
~~~

**Security warning:** header `x-ca-key` is **not inherently trustworthy**. Clients can forge `x-ca-key: tenant-vip` to evade quotas unless the gateway verifies tokens and **overwrites/strips** external headers. In real setups, verify the **authentication → identity mapping → trusted limiter key** execution order; otherwise use built-in authenticated consumer context or backend limiters.

### 9.2. Global/distributed limiters vs single-node key limiters

With 6 gateway replicas, setting 10 RPS per node can permit roughly 60 RPS aggregate for the same key (routing-dependent). A **cluster-consistent limiter** needs shared state/coordination:

- Redis/Tair token buckets or atomic counters keyed by verified tenant.
- Centralized rate-limit service (needs its own availability/timeout/circuit policies).
- Gateway plugins supporting Redis-backed distributed coordination per docs.

**Throttling plug-ins** (09/2026) lists **`cluster-key-rate-limit`**: Redis-backed cluster-level throttling across multiple **Higress Gateway instances**. This is **not** a guarantee of plug-and-play availability on every edition or exact global quotas during Redis/network partitions. Verify version/plugin dependencies, Redis clustering, fail-open/fail-closed behavior, and HA.

### 9.3. Fail-open vs fail-closed when the limiter store fails

| Endpoint type | When Redis/global limiter is unavailable | Why |
| --- | --- | --- |
| Public course catalog | Can **fail-open with global/local QPS backstop** | Preserves read availability with bounded risk |
| Login/password reset | **Fail-closed or strict fallback** | Never open doors to brute force when limiter dies |
| Payment/order submission | Policy + idempotency dependent, often **bounded fail-closed** if capacity unprotected | Avoid exceeding DB/payment quotas and duplicates |
| Private health/metrics endpoints | Separate policies and private networks | Prevent public limiters from breaking liveness |
| Internal queue consumers | Dedicated concurrency/backpressure | Independent of IP throttling |

Neither fail-open nor fail-closed fits every API. **Document the threat model, data integrity, and availability SLOs.** Under fail-closed, distinguish "limiter dependency outage" from "client genuinely exceeded quota."

### 9.4. Cardinality and quota-key explosion

If a limiter creates a Redis key per arbitrary token/JWT, user-agent, or query param, attackers can generate millions of keys and trigger RAM/cache evictions. Bound dimensions via **verified identities, key normalization, sensible TTLs, and max-cardinality budgets**, never logging raw tokens. For anonymous callers, combine IP reputation/WAF with coarse global rate caps.

## 10. HTTP response contract: 429, 503, Retry-After, and client retries

### 10.1. Which status code when?

| HTTP | Common meaning | What clients should do |
| --- | --- | --- |
| **200/201** | Request succeeded per API contract | Do not retry same action if side effects completed |
| **202 Accepted** | Asynchronous processing intent durably accepted | Poll job/status endpoint or await callback; do not resubmit |
| **400** | Malformed payload/validation | Fix request; never retry blindly |
| **401/403** | Unauthenticated/unauthorized | Fix credentials/permissions; no retry loops |
| **409 Conflict** | Reused idempotency key with different payload or state conflict | Reconcile state and key |
| **422** | Unprocessable business validation | Do not retry unless state changes |
| **429 Too Many Requests** | Throttling/quota/concurrency exceeded | Honor `Retry-After`/backoff, lower concurrency |
| **502** | Proxy/gateway received invalid upstream response | Controlled retry depending on error and method |
| **503 Service Unavailable** | Backend/gateway overloaded, temporarily unavailable | Back off, retry only if idempotent |
| **504 Gateway Timeout** | Gateway waited too long for upstream | Outcome **may be uncertain** for POST; query status before retrying |

**Never assume every Alibaba Cloud throttle returns 429**: Cloud-native API Gateway policies default to 429 and Traditional throttles usually return 429, yet WAF docs (10/2026) state **ALB rate limiting returns 503 by default**. WAF returns action/rule-specific codes. SDKs must inspect **status, response body, and gateway/source logs**.

### 10.2. A friendly, self-healing 429 response

~~~http
HTTP/1.1 429 Too Many Requests
Content-Type: application/problem+json
Retry-After: 3
Cache-Control: no-store
X-Request-Id: req-lab-86d2

{
  "type": "https://api.example.test/problems/rate-limited",
  "title": "Too many requests",
  "status": 429,
  "detail": "Request rate for this route exceeded the allocated quota.",
  "code": "RATE_LIMITED",
  "requestId": "req-lab-86d2"
}
~~~

This is a **proposed application response contract**, not Alibaba Cloud's default built-in JSON format. `Retry-After` accepts integer seconds or an HTTP-date per HTTP specs; never emit an overly short delay if recovery takes longer than 3 seconds. For concurrency saturation, where exact slot release times are unknown, suggest conservative backoff.

### 10.3. Retry-After, deadlines, and exponential backoff with jitter

Client pseudocode example:

~~~text
send(request, deadline, idempotencyKey):
  attempts = 0
  while attempts < maxAttempts AND now < deadline:
    response = callWithTimeout(request, idempotencyKey)
    if response is success:
       return result
    if response.status in [401, 403, 400, 422]:
       return permanent_failure
    if response is 409:
       query existing operation by idempotencyKey
    if response.status in [429, 503] or retryable_transport_error:
       wait = parseTrustedRetryAfterOrExponentialBackoff()
       wait += bounded_random_jitter
       if wait extends deadline: return RETRY_LATER
       attempts += 1
       continue
    if response is timeout/504 for state-changing POST:
       query operation status; do NOT invent new business key
    return classified_failure
  return RETRY_LATER_WITH_SAME_IDEMPOTENCY_KEY
~~~

**Critical rule:** clients may retry `POST /orders` only when the server supports idempotency keys or a safe status-lookup mechanism. If a timeout occurs after RDS commits the order, retrying with a new key creates **duplicate orders or charges**.

### 10.4. How retry amplification breaks systems

Suppose 1,000 clients each issue 1 request. The backend hits a transient blip, and **3 layers** (client, gateway, service) each allow **3 total attempts (including the initial try)** ⇒ worst case generates **3×3×3 = 27 downstream attempts** for one logical request. If each layer configures **3 retries after the first try** (**4 attempts**), the upper bound reaches **4×4×4 = 64 attempts**. Multi-layer retries push already strained services into full outage.

Solution: **designate one retry owner**, enforce bounded attempts/deadlines, backoff + jitter, retry budgets, and circuit breakers. Gateway **retry policies** require extra caution on non-idempotent POSTs: Cloud-native API Gateway retries on `5xx/reset/connect-failure/refused-stream`, which can replay an already-committed RDS write if the response was lost.

### 10.5. Response codes as contract versioning

If v1 always returned 200 while v2 returns 202 with asynchronous completion, that can be a **breaking behavioral change**, requiring contract tests and client migration. Similarly, starting to emit `429` where callers previously had unlimited access is an **operational contract change**: document quotas and retry behavior rather than springing limits abruptly on major partners.

## 11. Backend protection in Spring Boot: rate limits are not the last line

### 11.1. Overload usually starts at a slow dependency

~~~mermaid
flowchart TD
  REQ["Client burst 300 RPS"] --> GW["Gateway caps: route + tenant + inflight"]
  GW --> APP["Spring Boot pods"]
  APP --> DBPOOL["HikariCP bounded connections"]
  DBPOOL --> RDS["RDS transactions / locks / IOPS"]
  APP --> CACHE["Tair cache"]
  APP --> MQQ["ApsaraMQ async jobs"]
  RDS -->|"Latency + errors"| CB["Circuit breaker opens"]
  CB --> FAIL["Fail fast / degrade / 429 or 503"]
  CB -.-> APP
~~~

Example: gateway admits 200 RPS to 4 Spring Boot pods; each pod holds 30 DB connections—**120 total connections** can exceed usable RDS capacity (net of admin/batch/replicas), especially as HPA scales pods. If SQL queries stall, threads and connection pools queue up; **timeouts trigger retries**, creating a self-reinforcing spiral.

Defense layers needed simultaneously:

1. **Rate limits** control arrival velocity.
2. **Concurrency/bulkheads** cap active work in progress.
3. **Bounded queues** reject unbounded pending request growth.
4. **Timeouts/deadlines** release resources when work cannot finish.
5. **Circuit breakers** fail fast when dependencies degrade or error out.
6. **Backoff + retry budgets** prevent retry storms.
7. **Caches/async queues** offload cacheable or eventual workloads.
8. **Idempotency** prevents double writes on client/gateway POST retries.

### 11.2. Illustrative Spring Boot 3 concurrency filter

The snippet caps **`POST /api/v2/orders` at 40 in-flight requests *per JVM***. It is not a distributed limiter and fits **synchronous servlet** requests only; for async/streaming, hold slots until async completion or enforce limits at the service layer with proper release hooks.

~~~java
import java.io.IOException;
import java.util.concurrent.Semaphore;

import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;

import org.springframework.stereotype.Component;
import org.springframework.web.filter.OncePerRequestFilter;

@Component
public class OrderConcurrencyFilter extends OncePerRequestFilter {
    // Per JVM/pod, NOT across the entire ACK cluster.
    private final Semaphore slots = new Semaphore(40, true);

    @Override
    protected void doFilterInternal(
            HttpServletRequest request,
            HttpServletResponse response,
            FilterChain chain
    ) throws ServletException, IOException {
        boolean isOrderWrite = "POST".equals(request.getMethod())
            && "/api/v2/orders".equals(request.getRequestURI());

        if (!isOrderWrite) {
            chain.doFilter(request, response);
            return;
        }

        if (!slots.tryAcquire()) {
            response.setStatus(429);
            response.setCharacterEncoding("UTF-8");
            response.setContentType("application/problem+json");
            response.setHeader("Retry-After", "2"); // Lab hint, tune per SLO.
            response.getWriter().write(
                "{\"title\":\"Concurrency limit exceeded\","
              + "\"status\":429,\"code\":\"CONCURRENCY_LIMITED\"}"
            );
            return;
        }

        try {
            chain.doFilter(request, response);
        } finally {
            slots.release();
        }
    }
}
~~~

**Important caveats:**

- 40 is illustrative; DB pools, pod counts, transaction durations, and downstream calls dictate the true cap.
- This filter **does not work with reactive WebFlux** semantics; with Reactor use **nonblocking** semaphores/bulkheads tied to publisher lifecycles.
- Servlet async dispatch can release the filter slot early before work finishes; use `AsyncListener`/service-level bulkheads for async flows.
- Per-pod limiters scale global concurrency up when HPA scales 4→8 pods; with fixed RDS connections, aggregate load can still overwhelm the DB.
- This filter does not replace gateway auth/tenant quotas or login brute-force protection.
- Verify filter ordering against Spring Security's filter chain so auth checks are never bypassed.

### 11.3. Isolate concurrency per heavy dependency

If `GET /courses` reads Tair cache while `POST /orders` writes RDS, never share a **single global Semaphore** where slow report exports starve login and checkout slots.

**Dependency bulkheads**:

| Resource | Dedicated bulkhead | Metric |
| --- | --- | --- |
| RDS write transactions | Max active DB flows, connection pool cap | Hikari active/pending/acquire time |
| External payment provider | Max concurrent HTTP calls and timeouts | Provider p95/error rate |
| PDF/report generation | Dedicated executor/SMQ queue | Queue depth/oldest age |
| Course catalog cache | Redis concurrent ops/connection pool | Cache hit ratio, latency |
| Search service | Search request slots and query complexity caps | Search p95, rejected queries |

Think of watertight ship compartments: a degraded search backend should never sink payment processing.

### 11.4. Deadline propagation and timeout budgets

~~~text
Client request deadline: 2000 ms
  Gateway handling:        ~100 ms
  Spring auth+validation:  ~100 ms
  RDS transaction:         ~500 ms budget
  Payment provider:        ~700 ms budget
  Response/overhead:       ~200 ms
  Reserve/variance:        ~400 ms
~~~

**This budget is illustrative**, not real product latency totals. Once a dependency consumes the remaining deadline, stop issuing further downstream calls when the client has already timed out. Propagate deadlines/context across gateway → service → database/HTTP clients; cancel in-flight work where safe.

**Timeout ≠ cancelled transaction.** If the payment provider/RDS committed before the response vanished, the client faces an **unknown outcome** and must query operation status or retry with a **stable idempotency key**, never initiate a fresh payment.

### 11.5. Bounded queues and async 202

Long report/export jobs belong in an asynchronous workflow:

~~~mermaid
sequenceDiagram
  participant C as Client
  participant G as API Gateway
  participant A as Spring Boot API
  participant D as RDS
  participant Q as ApsaraMQ / workflow
  participant W as Worker
  C->>G: POST /api/v2/reports with Idempotency-Key
  G->>A: Auth + rate/concurrency admission
  A->>D: Insert job + outbox atomically
  D-->>A: Commit job ID
  A-->>C: 202 Accepted + Location /jobs/{id}
  A->>Q: Outbox publisher sends job
  Q->>W: Deliver with retries
  W->>D: Idempotent job state/result update
  C->>A: GET /api/v2/jobs/{id}
  A-->>C: RUNNING / COMPLETED / FAILED
~~~

**Return 202 only after intent is durably persisted** (DB job+outbox or confirmed queue ACK per design). Returning 202 while the job sits only in an in-memory queue loses work if the Pod crashes. **Queues still require bounded capacity, DLQs, consumer lag alerts, and idempotent workers**; when backlogs exceed capacity, gateway/API must return 429/503 rather than accepting unfulfillable promises.

## 12. Idempotency for POST: preventing duplicates on gateway/client retries

### 12.1. Why rate limits and retries directly affect data integrity

Suppose a client calls `POST /orders`, RDS commits, and the response is lost in a gateway timeout. The client sees 504 and retries—creating **two orders/charges** without deduplication. Adding rate limits does not remove this risk—it can actually **make timeouts/retries more frequent** under busy traffic.

**Design requirements:**

- Client sends a unique **`Idempotency-Key`** per **logical business operation**, keeping the same key across retries.
- Backend scopes keys by **tenant/user/endpoint** so tenant A's key never exposes tenant B's data.
- Store a **request fingerprint** so reusing a key with a different payload is rejected (409/422 per contract) rather than returning a stale mismatched result.
- Persist **order + key state + outbox event** inside one RDS transaction or equivalent atomic protocol.
- Concurrent duplicate in-flight requests return **IN_PROGRESS**/409/202 with a status URL, **never executing concurrently**.
- Completed duplicates return the stored result/canonical order status without creating a new order.
- Key retention must cover the full retry window and business correctness horizon, not a 30-second cache TTL.

### 12.2. Illustrative SQL schema

~~~sql
-- Approved lab DB ONLY, MySQL 8.x.
CREATE TABLE api_idempotency (
  tenant_id VARCHAR(64) NOT NULL,
  operation VARCHAR(80) NOT NULL,
  idempotency_key VARCHAR(128) NOT NULL,
  request_hash BINARY(32) NOT NULL,
  state VARCHAR(20) NOT NULL,
  resource_id VARCHAR(64) NULL,
  created_at TIMESTAMP(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
  PRIMARY KEY (tenant_id, operation, idempotency_key)
) ENGINE=InnoDB;

CREATE TABLE api_orders (
  order_id VARCHAR(64) NOT NULL PRIMARY KEY,
  tenant_id VARCHAR(64) NOT NULL,
  course_id VARCHAR(64) NOT NULL,
  status VARCHAR(16) NOT NULL,
  created_at TIMESTAMP(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6)
) ENGINE=InnoDB;
~~~

The app relies on **unique constraints** to block two concurrent requests racing with the same key; execute `INSERT`/`SELECT ... FOR UPDATE` inside a transaction per SQL driver semantics, verify the hash, and **commit order + idempotency DONE** atomically. Append outbox rows inside the same transaction when emitting events.

**Never** run `SELECT EXISTS` followed by `INSERT` without a unique constraint expecting race safety; two concurrent threads can both see "not found." **Never** hold a DB transaction open while calling an external payment API without clear compensation/locks, as that ties up locks and connections.

### 12.3. Response when retrying with the same idempotency key

~~~http
POST /api/v2/orders HTTP/1.1
Host: api.example.test
Authorization: Bearer <lab-token>
Idempotency-Key: order-attempt-lab-7c9a
Content-Type: application/json

{"courseId":"course-1001"}
~~~

If the request already completed earlier:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{"orderId":"order-lab-1001","status":"CREATED","duplicate":true}
~~~

**This is an application-defined API contract**; the gateway does not inject `duplicate:true` automatically. If payment outcome remains unknown, return true status rather than masking ambiguity with a fake 200. Backends must still enforce authorization when returning existing order state.

### 12.4. Gateway retry policies must align with idempotency

Cloud-native API Gateway supports retrying select `5xx/reset/connect-failure/refused-stream` errors. For idempotent GETs, bounded retries work well. For `POST` order creation, enable retries only when the **API contract enforces idempotency keys**, deadlines permit, and actions have reversible side effects. Otherwise **set `Retry Times = 0`** on POST routes and let applications/clients reconcile safely via operation IDs. **Never just toggle Disable** assuming retries become zero: Cloud-native API Gateway retry docs warn that disabling the policy can fall back to **default retry config (default 2 retries)**; always verify effective behavior on your version.

## 13. WAF, ALB, MSE, and ACK: picking the right overload-protection layer

### 13.1. WAF 3.0 and ALB: attack mitigation vs tenant quotas

**WAF HTTP flood protection** docs (12/10/2026) distinguish:

- **ALB request-rate limiting:** typically global/per-source-IP QPS; **returns HTTP 503 by default** when exceeded and does not inspect deep request semantics.
- **WAF:** inspects URL/paths, headers, parameters, and bot/behavioral patterns; supports custom rate-limiting rules and actions per edition/billing.
- **WAF does not automatically block high-rate traffic** unless appropriate rules are configured; understand HTTP flood templates, custom rules, and detectors.
- Behind proxies/CDNs, declare **trusted upstream proxies** to extract real client IPs reliably instead of trusting arbitrary XFF headers.
- WAF can return codes other than 429 depending on action; logs must identify rule IDs and reasons.

**Never use WAF as a business tenant quota engine**; paid student/partner quotas bind to verified identities/accounts at the gateway/backend, while WAF adds edge IP/bot security.

### 13.2. MSE Microservices Governance: service-to-service protection

**MSE Traffic protection** docs (16/06/2026) describe:

- **Throttling rules** by QPS for applications/services.
- **Isolation rules** capping concurrent threads/interfaces to shield services.
- **Circuit breaking rules** for slow/error-prone dependencies.
- **Hot parameter throttling** for request keys creating hotspots.
- Canary/gray routing and traffic tagging within MSE.

Suppose `course-api` has a 300 QPS gateway route cap while calling a failing `pricing-service` (RPC). **Gateway route caps do not automatically throttle internal RPC retry loops.** MSE/service-level isolation and circuit breakers, paired with Spring Boot timeouts/bulkheads, contain internal blasts.

### 13.3. ALB/ACK HPA scaling does not replace admission control

When HPA adds Pods, CPU grows, yet RDS keeps the same max connections and IOPS. Ensure:

- Autoscale on metrics reflecting real bottlenecks (CPU, concurrency, custom queues), not pod counts alone.
- Scale-down uses **connection draining** and graceful shutdown to prevent 502/504s.
- Tune **pod readiness** carefully for RDS outages without letting liveness probes kill all Pods during transient DB blips.
- Size per-pod HikariCP pools relative to total max pods.
- Implement **load shedding** immediately when queues fill or pool waits breach thresholds.
- Account for per-replica overhead and route-local policies when scaling gateways.

**Goal:** scale capacity where viable, and shed excess load gracefully before backends destabilize.

### 13.4. Appropriate architectures by scale

| Scale / Purpose | Recommended architecture | What NOT to do |
| --- | --- | --- |
| Small Spring Boot lab | Cloud-native API Gateway → 1 lab backend | Deploying WAF+ALB+3 gateways just to test 429 |
| Public API with bot risk | WAF (rules) → gateway auth/limits → ACK services | Relying solely on IP limits against abuse |
| Private microservices | MSE/service governance + app bulkheads | Exposing public endpoints for internal services |
| B2B multi-tenant | Gateway app/consumer auth + verified tenant quotas + backend limits | Trusting client-supplied `X-Tenant-ID` |
| Compute-heavy exports | Gateway concurrency limit → ApsaraMQ/worker | Holding HTTP open 10 minutes with unbounded queues |
| Payments/orders | Gateway QPS/concurrency → app idempotent TX + outbox | Gateway auto-retrying non-idempotent POST |
| AI inference API | AI Gateway supporting token-based quotas when needed | Counting requests alone when token costs vary wildly |

**AI Gateway** is a specialized branch of API Gateway: 20/08/2026 docs describe quotas across **request count, concurrency, and token consumption** by consumer/header/IP/model. Choose it for AI/LLM endpoints rather than forcing AI token quotas onto ordinary course CRUD REST APIs.

## 14. Monitoring and error budgets: data-driven thresholds

### 14.1. Dashboards linking gateway and backend

| Layer | Metrics to capture | Question answered |
| --- | --- | --- |
| **Gateway inbound** | RPS/QPS, PV/UV, request size, route/version | Where is traffic surging? |
| **Gateway reject** | `429`, `RL` response flag, limiter reason, circuit-open | Intentional rejection or misconfiguration? |
| **Gateway/backend status** | Gateway status vs upstream status 4xx/5xx | WAF/gateway issue or service failure? |
| **Latency** | Gateway RT p50/p95/p99, upstream p95 | Slow at proxy or app/dependency? |
| **Circuit** | Open/half-open/closed counts, slow/error ratios | Is a dependency persistently degraded? |
| **Gateway resources** | CPU/memory, nodes/instance, network bytes | Is the gateway itself saturated? |
| **Backend app** | Pod CPU/memory, thread pool, executor queue, HPA | Enough CPU and worker slots? |
| **RDS** | Hikari active/pending, DB connections, QPS, IOPS, lock wait | DB bottleneck? |
| **Redis/Tair** | Cache hit ratio, latency, evictions | Cache bypass or thundering herd? |
| **MQ/outbox** | Queue depth, oldest age, DLQ, worker throughput | Async backlog breaching SLA? |
| **Business** | Orders created once, enrollments, payment success | Are business outcomes succeeding? |
| **Version adoption** | Calls/clients by v1/v2, error rate per version | Ready to sunset v1? |
| **Security** | WAF rule hits, bot signals, auth failures, policy changes | Attack or false positives? |
| **Cost** | Gateway billed traffic, WAF rules, logs, RDS/ACK | Abnormal billing from scaling/protection? |

**Cloud-native API Gateway monitoring** (09/2026) reports QPS, success rates, RT, CPU/memory, and status distributions. Viewing **REST API/operation monitoring** requires a gateway instance, published APIs, and **log delivery enabled** per prerequisites; an empty dashboard does not prove zero traffic.

### 14.2. Good 429s vs bad 429s

A **"good" 429** rejects an abusive or unfair spike per approved policy while **legitimate users' backend p95 and success rates stay healthy**. A **"bad" 429** blocks valid callers under overly tight policies while the backend has ample headroom.

Never set an SLO saying "429 must always be 0." Separate:

- `429 rate-limited abusive traffic` vs `429 legitimate authenticated traffic`.
- `429 circuit open` vs `429 quota exceeded`.
- `502/503/504 from gateway` vs `5xx returned by backend`.
- App API `4xx business validation` vs service health errors.

**Increasing 429s can be healthy to keep backends alive**, provided rejections hit the right traffic and legitimate users retain fair QoE/plan headroom.

### 14.3. Observability tagged by release version

When shipping API v2, include **request_id, api_version, gateway_release_id, backend_revision, tenant_tier, route, limiter_reason, upstream_status** in structured logs/traces. **Never log raw JWTs, API keys, access tokens, or payment payloads.** Record enough to answer: which policy throttled customer A, on which release, across how many gateway nodes?

### 14.4. Deriving thresholds from load tests

Assumed staging baseline:

| Load scenario | RPS | Backend p95 | RDS pool pending | Conclusion |
| --- | ---: | ---: | ---: | --- |
| Idle/warm-up | 20 | 90ms | 0 | Normal |
| Expected peak | 100 | 180ms | 0–2 | Healthy headroom |
| Stress 1 | 150 | 400ms | 8 | Approaching limits |
| Stress 2 | 220 | 1800ms | 50 | Overloaded |
| With route cap 130 + concurrency 35 | 220 incoming | 230ms for accepted | 0–5 | Proactive load shedding |

**This is a synthetic table teaching methodology**, not executed benchmarks or Alibaba Cloud specifications. Learners must run their own lab tests measuring **accepted RPS, rejected RPS, accepted-only p95, retry traffic, and order correctness**. Never report 230ms as an observed result without running the test.

### 14.5. Actionable alerts

- **Gateway 429 rate** for legitimate clients exceeds baseline for 5 minutes → inspect policies/traffic identities.
- **Gateway/backend 5xx** rise together → check circuits, RDS/Redis health, upstream connections.
- **Sustained RDS pool pending >0** → lower concurrency, optimize SQL/cache, verify RDS headroom.
- **Outbox oldest pending age** breaches SLO → MQ/dispatcher incident; never delete pending rows.
- **v2 error rate > v1** in canary → roll back route/revision; check schema compatibility.
- **WAF false positives**: students sharing a NAT IP get blocked → adjust rule scopes.
- **Billing anomaly**: WAF advanced rules or SLS logs spike → review retention and selective logging.

## 15. Security, change governance, and cost

### 15.1. Identity drives rate-limit keys

- Use **signed/verified JWTs/API keys** or official auth plugins checking audience/issuer/expiry/scopes.
- Post-verification, derive tenant/user identity from **trusted claims** or backend lookups, never raw `X-User-ID`.
- If using `limit_by_header`, ensure trusted components **strip/overwrite** external headers in the right plugin order.
- Enforce **RAM least privilege** separating API publishers, throttling editors, log readers, WAF operators, and RDS admins.
- Issue partner APIs dedicated app credentials/certs and quotas; revoke immediately on leak.
- Enforce TLS at the edge and private upstream; prevent public backend access bypassing the gateway.
- WAF/bot protection differs from auth: callers holding valid API keys can still abuse resources.

### 15.2. Rate-limit fairness across client groups

- **Shared-NAT fairness**: students on campus Wi-Fi share one IP; use authenticated per-user/tenant limits.
- **Tenant bursts**: enterprise plans may allow burst credits without breaching global backend caps.
- **Priority traffic**: protect/reserve slots for payments and logins so exports/batches cannot starve them.
- **Anonymous access**: IP/coarse WAF limits + CAPTCHA/bot detection where supported, plus global caps.
- **Retry abuse**: failing clients must not amplify load beyond baseline traffic.
- **Cost quotas**: AI inference and report exports should use weighted request costs or token/compute budgets rather than raw QPS alone.

### 15.3. Key misconfiguration risks

| Mistake | Harm | Mitigation |
| --- | --- | --- |
| Keying quotas off client-set headers | Tenant plan bypass | Authenticate first, use verified keys |
| Per-gateway-node limits only | Aggregate QPS exceeds budget | Distributed quotas/backstops and multi-node load tests |
| No concurrency caps | Slow requests exhaust DB pools | Bulkheads/semaphores, timeouts |
| Unbounded queues | OOM/tail latency explosion despite few 429s | Bounded queues, fast rejection |
| Multi-layer 5xx retries | Amplification and duplicate POSTs | Retry budgets, idempotency |
| Canarying routes without DB compatibility | Code rollback breaks on new schema | Expand-contract rollouts |
| Overly strict WAF IP rules | Students behind NAT blocked | Trusted real IP, identity-aware controls |
| Changing gateway releases without backups | Failed rollbacks | Diffs/history, IaC exports |
| No per-version observability | v2 regressions go unseen | `api_version`/release labels |
| Logging raw tokens/PII | Secret exposure | Redaction, least privilege, retention |
| Excessive rules/advanced WAF features | Runaway bills | Billing alerts, rule inventories |

### 15.4. Total cost analysis

\[
C_{\text{API stack}}=
C_{\text{gateway capacity/requests}}+
C_{\text{WAF/ALB}}+
C_{\text{ACK compute}}+
C_{\text{RDS/Redis/MQ}}+
C_{\text{monitoring/logs}}+
C_{\text{operations}}.
\]

Actual bills depend on **Region, gateway edition, node count, traffic, bandwidth, TLS, WAF rule tiers, and CloudMonitor/SLS retention**. Proper rate limiting can **prevent RDS overprovisioning/overload**, while HA gateways, Redis distributed limiters, or advanced WAF rules add cost. Check **Billing/Cost Center** rather than assuming fixed savings.

**Never leave pay-as-you-go lab API Gateways, ALBs, WAFs, ACKs, and RDS instances running overnight.** Use a scoped cleanup checklist avoiding shared VPCs, RAM roles, or production domains.

## 16. Lab: API v1/v2, throttling, and overload protection on Cloud-native API Gateway

### 16.1. Safety guardrails and prerequisites

Run strictly on an **approved lab gateway/ACK backend/DB**; never use production domains, production credentials, or real payment tables.

| Component | Illustrative lab config |
| --- | --- |
| Region | Match instance/backend Region, e.g., `ap-southeast-1` if SKU available |
| Gateway | **Cloud-native API Gateway**, Shared REST API if using Console Add Version |
| API | `learning-catalog-lab`, base path `/api`, versions `v1` and `v2` |
| Backend | Spring Boot on lab ACK/ECS, isolated from production DBs |
| v1 endpoint | `GET /api/v1/courses` returning `courseId, price, available` |
| v2 endpoint | `GET /api/v2/courses` returning `id, price:{currency,minorUnits}, enrollmentStatus` |
| Lab write endpoint | `POST /api/v2/orders` with idempotency key on lab RDS |
| Route limit | `GET /courses`: 5 QPS **lab only** |
| Concurrency | `POST /orders`: 2 in-flight **lab only** |
| Circuit | Configured on a test route safely simulating slow/5xx |
| Auth | Narrow test credentials with server-verified tenant identity |
| Monitoring | Gateway access logs/operation QPS/status + backend p95 and RDS metrics |
| Cleanup | Delete/terminate **only** lab-dedicated APIs, routes, gateways, pods, and credentials upon approval |

**Cost:** Cloud-native API Gateway, ACK/ECS, ALB, lab RDS, and SLS/CloudMonitor/log delivery can bill even for a handful of requests. Set budget alerts and verify resource ownership before provisioning.

### 16.2. Step 1 — Design and validate OpenAPI contracts

Two abbreviated OpenAPI snippets illustrating the **schema change**:

~~~yaml
# v1 — contract sample, not a full import payload.
openapi: 3.0.3
info:
  title: Learning Catalog
  version: "1.0"
paths:
  /api/v1/courses:
    get:
      operationId: listCoursesV1
      responses:
        "200":
          description: Course list in v1 shape
          content:
            application/json:
              schema:
                type: array
                items:
                  type: object
                  required: [courseId, price, available]
                  properties:
                    courseId: {type: string}
                    price: {type: integer}
                    available: {type: boolean}
~~~

~~~yaml
# v2 — illustrative new schema (excludes full components/security).
openapi: 3.0.3
info:
  title: Learning Catalog
  version: "2.0"
paths:
  /api/v2/courses:
    get:
      operationId: listCoursesV2
      responses:
        "200":
          description: Course list in v2 shape
          content:
            application/json:
              schema:
                type: array
                items:
                  type: object
                  required: [id, price, enrollmentStatus]
                  properties:
                    id: {type: string}
                    price:
                      type: object
                      required: [currency, minorUnits]
                      properties:
                        currency: {type: string, example: VND}
                        minorUnits: {type: integer}
                    enrollmentStatus: {type: string}
~~~

**Note:** these snippets are **partial examples** missing `servers, securitySchemes, examples`; before real imports, complete the OpenAPI specs per gateway/version rules, validate endpoints, and test SDK generation. Never bump major versions just for a new Java build.

### 16.3. Step 2 — Build v1/v2 handlers on the lab service

The backend can expose **two handlers** returning different DTOs from the same business source:

~~~java
// Spring Boot 3 — illustrative DTO/Controller code.
record CourseV1(String courseId, long price, boolean available) {}
record PriceV2(String currency, long minorUnits) {}
record CourseV2(String id, PriceV2 price, String enrollmentStatus) {}

@RestController
@RequestMapping("/api")
class CourseLabController {
    @GetMapping("/v1/courses")
    List<CourseV1> v1() {
        return List.of(new CourseV1("course-lab-1001", 1299000L, true));
    }

    @GetMapping("/v2/courses")
    List<CourseV2> v2() {
        return List.of(new CourseV2(
            "course-lab-1001",
            new PriceV2("VND", 1299000L),
            "OPEN"
        ));
    }
}
~~~

**Authentication and business rules are omitted here**: the lab controller merely demonstrates two DTO contracts. Production requires Spring Security, tenant authorization, validation, caching, and RDS mapping; do not treat this as a complete API.

**Keep the lab inside the proper VPC** and route through the gateway per Console. Do not expose the backend publicly just to test routes when private gateway VPC routing works.

### 16.4. Step 3 — Create Shared API and versions

In the **Cloud-native API Gateway Console**:

1. Select Region, create/open the lab gateway instance and custom lab domain as supported.
2. **API → Create REST API**, name `learning-catalog-lab`, appropriate base path, enable **Version Management** with **Usage: Path**.
3. Add `GET /courses` operations under v1 and v2, mapping to corresponding backend routes.
4. Per Console docs (2026), **Add Version supports Shared APIs only**; verify API type before looking for the menu.
5. Publish v1 and v2 to the **lab gateway instance**, never production.
6. With path versioning, confirm actual URLs match `/{base_path}/{version}/{operation_path}`, e.g., `/api/v1/courses`.
7. If using Instance-scoped APIs or Traditional API Gateway, **do not copy Add Version steps**; use that product's routing/stage/release mechanisms.
8. Record `api_id/route_ids/gateway instance ID` in lab audit notes (never credentials).

### 16.5. Step 4 — Smoke test v1/v2 independently

Replace the placeholder domain with your **approved lab domain**; never paste real Authorization tokens in public terminals:

~~~bash
# Run in terminal with curl. Never execute against production domains.
curl -i "https://api-lab.example.test/api/v1/courses"
curl -i "https://api-lab.example.test/api/v2/courses"
~~~

**Expected JSON shapes (not pre-recorded test output):**

| Contract | URL | Fields |
| --- | --- | --- |
| v1 | `/api/v1/courses` | `courseId, price, available` |
| v2 | `/api/v2/courses` | `id, price.currency, price.minorUnits, enrollmentStatus` |

**PASS:** v1 keeps legacy fields while v2 returns the new schema without falling through to the wrong handler. On 404/401/403, inspect route publishing, domain binding, and auth/scopes without relaxing production auth policies.

### 16.6. Step 5 — Set route-level QPS 5 and concurrency 2

In **Cloud-native API Gateway → API → Routes → target route → Configure Policy → Inbound Processing**:

- `GET /courses`: enable **Traffic Control**, Overall QPS=**5** for easy testing; Return Specific Content, status **429**, JSON reason `RATE_LIMITED`.
- `POST /orders` or a **slow lab endpoint**: enable **Concurrency Control** threshold **2**, status **429** reason `CONCURRENCY_LIMITED`.
- Remember the gateway may divide overall QPS across nodes and round up, so do not assert an exact cap of 5 if multiple nodes run.
- If v1/v2 share routes/scopes or policy inheritance, confirm policies attach to the intended operations/versions after publishing.
- Never attach a test circuit breaker to a production endpoint; test separately on a simulated slow/5xx lab route.

**PASS:** below thresholds, requests succeed; above thresholds, the gateway rejects early and **backend load stops scaling with rejected requests**.

### 16.7. Step 6 — Safe 429 testing

Use **k6, JMeter, hey**, or an approved load tool. Run only a **tiny, deadline-bounded, iteration-capped test**, e.g., 30 requests at concurrency 5 for 10 seconds against the lab gateway.

Example k6 skeleton (if k6 is installed):

~~~javascript
import http from "k6/http";
import { check, sleep } from "k6";

export const options = {
  vus: 5,
  iterations: 30
};

export default function () {
  const res = http.get("https://api-lab.example.test/api/v2/courses");
  check(res, {
    "responded 200 or 429": (r) => [200, 429].includes(r.status)
  });
  sleep(0.05);
}
~~~

**Qualitative expectation:** 429s appear if total request rate exceeds policy, though k6 iteration timing and node count may prevent crossing the threshold; never fabricate 429 counts. Separate **user-level/tenant-level** keys when testing fairness and avoid shared-IP noise. **Never point k6 at real public domains** or ramp unbounded load.

### 16.8. Step 7 — Testing concurrency against a slow endpoint

Create a lab route with a simulated 1–2 second delay **without hitting production RDS**, then fire 5 concurrent requests against cap=2. Expect **only a subset in-flight admitted**, with excess returning gateway 429 per policy; exact counts depend on gateway node count and arrival timing.

Observe:

- Actual **concurrent admitted requests per gateway node**.
- Correct status/reason codes on rejected calls.
- Backend thread pools/DB connections **do not grow linearly with total incoming requests**.
- Once the slow endpoint recovers, requests resume flowing normally.
- Neither gateway nor backend builds an unbounded waiting queue.

### 16.9. Step 8 — Canarying a backend revision within API v2

Publish the v2 route splitting **95% stable and 5% canary** via **By Percentage (Multi-service)** where supported, ensuring weights sum to 100. Then:

1. Observe gateway/backend status codes and request distribution.
2. Compare v2 p95 and 4xx/5xx/429 per backend revision.
3. Run contract tests on both stable and canary.
4. On regression, zero the canary weight or roll back via publish history per product.
5. **Never mirror POSTs** to two backends sharing side effects.
6. Keep DB schemas backward-compatible throughout the rollback window.

**Do not equate 5% of requests with 5% of tenants**: high-volume customers skew samples. For B2B tenant validation, use content-based canarying with allowlists and representative cohorts.

### 16.10. Step 9 — Before/after measurement and evidence

| Metric | Unthrottled | Throttled | Assessment |
| --- | --- | --- | --- |
| Incoming RPS | Measure | Measure | Same workload |
| Accepted RPS | Measure | Measure | Within capacity |
| Rejected 429 RPS | Measure | Measure | Not network errors |
| Backend p95/p99 | Measure | Measure | Latency protected |
| Legitimate client success rate | Measure | Measure | No false blocks |
| RDS pool pending | Measure | Measure | No pool saturation |
| Gateway CPU/memory | Measure | Measure | Gateway has headroom |
| Tenant fairness | Measure | Measure | Did one tenant starve others? |
| Downstream retries | Measure | Measure | Retry amplification controlled |
| Cost per 1,000 successful calls | Measure | Measure | No unreasonable spike |

**Never claim "90% lower latency" without real measurements.** Hold workload and scenario constant, keeping request IDs and gateway release configs for reproducibility.

### 16.11. Step 10 — Clean up lab resources accurately

- Unpublish/remove **only the lab's Shared API, versions, routes, and policies** once approved; never delete shared routes.
- Delete or release the lab gateway instance/domain if **dedicated solely to the lab**; confirm no shared services depend on it.
- Clean up ACK/ECS demo services/namespaces, lab RDS tables, Tair test keys, and SLS logs per retention/ownership.
- Remove test WAF rules, load generators, and test alerts; retain non-sensitive audit reports.
- Review Billing: gateway, ALB/WAF, ACK nodes, log delivery, and lab Redis/RDS. **Never delete shared VPCs, RAM roles, or shared secrets.**

## 17. Troubleshooting and backend overload runbook

### 17.1. Quick symptom lookup table

| Symptom | Possible cause | Check/Fix |
| --- | --- | --- |
| API v2 404 while v1 OK | Version unpublished, wrong route/path | Shared API version usage, base path, operation path |
| Config changed yet RELEASE unchanged | Not republished | Release history/Compare differences |
| `X-Ca-Stage` has no effect | Different Traditional env config/domain | Verify product, stage/domain mapping |
| Gateway only sees v1 | Client missing version header/query/path | Check binding/version selector |
| Canary returns wrong schema | Backend revisions break contract | Contract tests, disable canary, roll back |
| 429 despite idle backend CPU | Route/IP/App quota too low | `RL` reason/T429*, separate legitimate traffic |
| 429s shift when scaling gateway nodes | Per-node threshold rounding/traffic skew | Check node count, local vs distributed policy |
| VIP tenant wrongly blocked | Keyed on raw header or bad auth order | Verified identity mapping, fix plugin chain |
| Whole campus gets 429 | IP-based quota + shared NAT | Add authenticated user/tenant limits, tune WAF |
| Valid 429s yet clients hammer nonstop | Clients ignore `Retry-After`, retry storm | Client backoff/jitter, server hints |
| 429 after enabling circuit breaker | Slow/error threshold too low or failing backend | Per-node breaker metrics, dependency health |
| 503 at ALB limits | ALB default throttling status | Inspect ALB rate policies; gateway isn't down |
| 403/405 from WAF | Security/HTTP flood rule hit | WAF logs/rule ID, investigate false positives |
| 502 from gateway | Upstream reset/invalid response | Gateway access log, backend endpoint/protocol |
| 504 on POST after order written | Response timed out after DB commit | Query by idempotency key; do not POST with a new key |
| RDS connections exhausted | HPA pods × Hikari pool too large | Per-pod pool cap, bulkheads, RDS monitoring |
| Backend slow below gateway QPS cap | SQL/caching/locks, request complexity | APM spans, RDS slow queries, concurrency |
| High gateway CPU, healthy backend | Heavy TLS/logging/plugins/route rules | Gateway resource metrics, plugin overhead |
| Tair/global limiter outage | Rate limit state unavailable | Follow documented fail-open/fail-closed fallback |
| Broken WAF IP filtering | Wrong trusted proxy/XFF config | Configure trusted real-IP chain |
| Rate limit fails to curb bursts | Token bucket capacity/queue/window algo | Tune burst/`QUICK_RETURN` or cap concurrency |
| Async queue/backlog keeps growing | Low consumer throughput/throttling | Oldest age/DLQ, scale workers, reject new work |
| 5xx retries multiply backend load | Client+gateway+service all retrying | Pick one retry owner, bounded budget |
| Errors persist after version rollback | Non-backward-compatible RDS schema/async events | Expand-contract rollback plan |
| No operation monitoring | Log delivery off or API unpublished | Gateway monitoring prerequisites |
| Sudden billing spike | Advanced WAF rules/logs/HPA instances | Cost Center, logs/route inventory |

### 17.2. 15-step overload incident runbook

1. Identify Region, gateway product, instance, domain, route, **API contract version, and release revision**.
2. Assess business impact: are login, enrollment, or payment failing or duplicating POSTs?
3. Separate incoming QPS from accepted/rejected RPS; pinpoint 429/503/504 source (gateway/ALB/WAF/backend).
4. Compare gateway status distribution against **upstream/backend statuses**, response flags, and request IDs.
5. Check for bots/HTTP floods or traffic shifts by user/tenant/IP/route; do not block whole NAT IPs blindly.
6. Inspect RDS Hikari active/pending, DB CPU/IOPS/locks, Redis latency, and MQ backlog.
7. When backend headroom vanishes, protect **critical routes** via QPS/concurrency caps and bounded queues; stop accepting unservable work.
8. When dependencies fail, cut timeout/retry amplification and apply calibrated circuit breakers.
9. Never drop protections or raise all limits simultaneously without load-test evidence.
10. If a recent v2/canary shipped, compare stable vs canary metrics and **roll back the route/release** on regression.
11. If legitimate clients hit 429, examine per-IP/per-user/per-tenant keys and tune fairness.
12. If Redis/global limiter fails, follow documented fail-open/fail-closed policy without bypassing auth.
13. For payment/order POST timeouts, check **idempotency keys/ledger/outbox** before replaying.
14. Confirm backend p95, error rate, pending queues, and accepted throughput recover; verify client retry behavior.
15. Write postmortem: trigger, bad thresholds, business impact, legitimate 429 count, actions, RPO/duplicates, cost.

### 17.3. Things you must NEVER do

- Never disable auth/ACL to "fix 429s."
- Never expose backends publicly bypassing gateway/WAF for real clients.
- Never raise gateway QPS endlessly when RDS pools are full.
- Never resend the same non-idempotent POST with a new key after a 504.
- Never assume node-local policies act as exact global quotas.
- Never rewrite 429s to 200 just to make dashboards look green.
- Never enable broad WAF rules blocking shared NAT without testing legitimate clients.
- Never allow unbounded 5xx retries across client, gateway, and service simultaneously.
- Never drop DB schemas or alter API versions without rollback and contract tests.
- Never leave credentials, JWTs, or raw payment payloads in access logs.

## 18. Case study: course enrollment API overloaded on launch day

### 18.1. Enterprise context

An online training platform on ACK operates:

- `GET /api/v1/courses` serving legacy mobile apps; `GET /api/v2/courses` moving price to `price.minorUnits` and adding `enrollmentStatus`.
- `POST /api/v2/orders` creating RDS transactions, charging via a partner, and emitting ApsaraMQ events.
- `POST /api/v2/reports` generating 15–30s reports previously handled inline inside the HTTP request.
- Baseline 200 RPS surging to **2,000 RPS for 2 minutes** at launch; 30% is bot traffic cycling accounts/IPs, the rest real students.
- **6 Spring Boot pods**, each with Hikari max pool **20**; RDS usable headroom sits below 120 connections due to batch jobs/replicas/maintenance.
- `POST /orders` normally runs p95 **250 ms**, rising to **2.5 seconds** when RDS is busy.
- Cloud-native API Gateway runs **3 gateway nodes**. Route overall QPS threshold 901 divides per node as **ceil(901/3)=301**.
- API v2 is in 5% canary as 429s spike; backend p95 and gateway CPU have not been analyzed separately yet.
- Clients hitting 504 retry `POST /orders` with **fresh Idempotency-Keys**, risking duplicate orders.

Numbers are **assumed design-exercise inputs**, not Alibaba Cloud performance claims.

### 18.2. Design questions to solve

1. Distinguish the **v2 client contract**, canary backend revision, gateway release, and ACK deployment.
2. Determine if changing `price` from number to object is breaking and plan v1 retention.
3. Diagram the request path across WAF, Cloud-native API Gateway, Spring Boot, RDS, Tair, and MQ.
4. Why does 901 QPS split across 3 nodes as 301/node, and why isn't the sum an exact global quota?
5. If one gateway node receives 500 RPS while the other two get 100 RPS each, what happens to fairness/limits?
6. Compute Little's Law for `POST /orders` at 100 accepted RPS comparing 0.25s vs 2.5s mean duration.
7. Propose a concurrency cap based on RDS pool **with headroom**, rather than treating 6×20 as 100% usable.
8. Define at least three layers: global/route QPS, tenant fairness, DB-dependent concurrency.
9. Should the 30% bot traffic be handled at WAF or backend business tenant quotas? Explain how they work together.
10. If students on dorm Wi-Fi get blocked by IP, how do you redesign rate limiting?
11. Contrast token bucket vs fixed window when spikes cluster around minute boundaries.
12. Explain why merely doubling ACK pods from 6 to 12 can trigger an RDS connection storm.
13. Convert `POST /reports` to `202 Accepted` + RDS outbox/SMQ worker; note the breaking API contract for clients expecting synchronous output.
14. Design `Retry-After` and JSON error bodies distinguishing `RATE_LIMITED` from `CIRCUIT_OPEN`.
15. Why is a 504 on `POST /orders` an **unknown outcome**, and how do stable idempotency keys protect it?
16. If gateway and client each make up to **3 attempts (including the first)**, how many downstream requests can hit a logical operation lacking dedup?
17. Plan a v2 canary targeting test tenants/clients with route rollback and backward-compatible RDS.
18. Build dashboards tracking **legitimate 429 rate** and **gateway vs backend statuses** separately.
19. Design staging-only fault tests: slow RDS, gateway throttling, unavailable limiter store, consumer queue backlog.
20. Assess costs: gateway nodes, advanced WAF rules, HPA/RDS, Tair distributed limiter, SLS logs, and ApsaraMQ.

### 18.3. Initial capacity calculation (not a final conclusion)

Little's Law:

\[
L=\lambda W.
\]

At **100 RPS** and `W=0.25s` ⇒ **25 in-flight** on average. At `W=2.5s` while still admitting 100 RPS ⇒ **250 in-flight** on average; thread pools and DB connections saturate quickly without bounded concurrency and load shedding.

Gateway overall 901 QPS across 3 nodes ⇒ **301/node per Cloud-native doc formula**, theoretical sum up to **903 QPS** if all nodes saturate simultaneously; actual behavior depends on traffic distribution, sampling, backend health, and stacked limiters. This is **not an exact global token ledger**.

Suppose RDS reserves **50 concurrent transactions** for `POST /orders` after batch/other workloads; 6 pods can start with **8 concurrency slots per pod** (48 total) or use a distributed/centralized admission budget. Benchmark saturation in staging to calibrate accurately and adjust pool sizes whenever HPA scales. Never treat **8** as a mandatory Alibaba Cloud configuration.

### 18.4. Recommended solution

- **API v1/v2:** version the contract, preserve v1 for legacy mobile apps, announce sunset using client adoption telemetry; roll out v2 via 5→25→100% canary gated on SLOs.
- **Anonymous traffic:** WAF 3.0 and coarse IP/cookie/bot rules guarding against IP spoofing/false positives; keep auth for business logic.
- **Tenant fairness:** verified-identity per-tenant rate limits paired with overall route/global caps and a Redis distributed limiter if global hard caps are required.
- **Dependency isolation:** concurrency/bulkheads on order writes, async reports, and capped retry amplification.
- **Safe APIs:** POST uses stable `Idempotency-Key`, RDS transactions + outbox; treat 504 as an unknown outcome.
- **Client behavior:** honor `Retry-After` + jitter/deadlines on 429/503; never change payloads under the same key.
- **Operations:** gateway logs include `api_version, release, limiter_reason`; CloudMonitor/SLS, RDS/Hikari/HPA, and business metrics correlate via trace IDs.
- **Governance:** TEST/PRE/canary and rollback per gateway type; backward-compatible DB schemas, audited changes.
- **Cost:** budget headroom and cleanup; never trade transaction correctness for lower CPU spend.

### 18.5. Solution evaluation matrix

| Criterion | Passing evidence |
| --- | --- |
| Versioning | v1/v2 contracts in OpenAPI with compatibility tests |
| Gateway features | Correctly differentiates Cloud-native Shared API/Add Version from Traditional release history |
| Throttling scope | Overall/route/tenant/IP QPS with clear key sources and bursts |
| Global vs local | Understands per-node ceil, cluster coordination, and Redis failover |
| Concurrency | Limits grounded in RDS/pools/bulkheads, not QPS alone |
| Resilience | Timeouts, circuit breakers, bounded queues, retry budgets |
| HTTP | 429/503/504, `Retry-After`, JSON error codes, idempotent POST |
| Security | WAF/bot protection, non-spoofable auth/tenant IDs |
| Performance | p95/p99 + accepted/rejected RPS and canary comparison |
| Business correctness | 0 duplicate orders/payments, outbox event consistency |
| Rollout | Canary, DB expand-contract, rollback, and sunset plan |
| Operations | Dashboards, traces, alerts, runbooks, cost/cleanup |

## 19. Self-check questions

1. Is client-visible API v2 the same as a gateway release version?
2. When deploying a new container image with an unchanged JSON contract, must you create `/v2`?
3. Why is changing a response field from numeric `price` to an object a breaking change?
4. Does Cloud-native API Gateway currently support Add Version for Shared APIs or all API types?
5. With Shared APIs, which three version-selection mechanisms are supported?
6. How does Traditional API Gateway use TEST/PRE/RELEASE and Release History?
7. How does Compare differences/publish differ from merely editing an API definition?
8. Does a 5% canary of a deployment revision mean API contract v2?
9. Why doesn't rolling back a gateway route roll back database migrations?
10. How do QPS and concurrency differ in units and impact?
11. Under Little's Law, how many in-flight requests result from 80 RPS × 500ms average duration?
12. How does a token bucket permit bursts?
13. What boundary-burst risk does a fixed window have across two adjacent windows?
14. Where should rate limits and long-term quotas be separated?
15. Why can IP-only throttling cause false positives on campus networks?
16. Can a client-supplied `X-Tenant-ID` be trusted as a limiter key?
17. How does Cloud-native gateway divide Overall QPS=1001 across 2 nodes per node?
18. Does adding gateway nodes automatically give an exact global quota?
19. What resource backs `cluster-key-rate-limit` and what trade-offs apply?
20. When a Redis limiter fails, how do fail-open and fail-closed differ in risk?
21. What three route-level policy groups does Cloud-native gateway provide?
22. How does an open circuit breaker differ from an exhausted rate-limit quota?
23. What is the default HTTP status code for route-level Traffic Control?
24. Which status code can ALB rate limiting return by default per 2026 docs, unlike Cloud-native gateway?
25. Why doesn't WAF replace business tenant quotas?
26. When backend p95 hits 2 seconds, does a 100 QPS cap prevent 200 in-flight requests?
27. How do bounded queues and bulkheads stop cascading failures?
28. What risk arises if HPA doubles Pods while RDS max connections stay fixed?
29. How do `429` and `503` differ in purpose under backend overload?
30. What value formats can `Retry-After` carry?
31. Why is a `504` after `POST /orders` an unknown outcome?
32. How does a stable `Idempotency-Key` prevent duplicate orders?
33. If an API has a unique idempotency key but inserts the order in a separate transaction, can races still occur?
34. With client + gateway + service each allowing up to **3 attempts including the first**, what is the max possible downstream attempts?
35. Why is gateway retrying GET generally safer than retrying non-idempotent POST?
36. When Cloud-native gateway returns 429 due to an open circuit, which metrics must you inspect?
37. Why shouldn't an SLO mandate "429 always equals 0"?
38. Which logging prerequisite is required for API/operation monitoring in Cloud-native gateway?
39. Before deprecating v1, what client/partner usage and notices are needed?
40. What extra costs arise when enabling advanced WAF rules, SLS logs, and distributed limiters?

**Answer hints:** (1) no; (2) no; (3) type/schema/consumer parsing changed; (4) Shared; (5) path/query/header; (6) separate envs and switchable release history; (7) edits don't take effect until published; (8) no; (9) database/app state aren't inside gateway configs; (10) req/s vs in-flight count; (11) 40; (12) accumulates tokens up to capacity; (13) double volume across window boundaries; (14) long-term budget vs short-term rate; (15) NAT; (16) no; (17) 501; (18) no; (19) Redis, availability/consistency costs; (20) availability vs abuse/protection; (21) traffic, concurrency, circuit; (22) unhealthy downstream vs client rate; (23) 429; (24) 503 default; (25) lacks verified tenant/business context; (26) no, needs concurrency caps; (27) bounds work in progress; (28) connection pool exhaustion; (29) client over quota vs service temporarily unavailable; (30) seconds or HTTP-date; (31) DB may have committed; (32) stable unique key + transaction; (33) races still possible; (34) 27; (35) GET is typically idempotent; (36) slow/error ratios, per-node breaker state; (37) may reflect intentional protection; (38) log delivery; (39) telemetry/client communication/sunset window; (40) gateway/WAF/Redis/log/operation bills.

## 20. Summary and references

### 20.1. Core principles

**A resilient API must remain compatible with existing clients while protecting itself whenever demand exceeds available resources.**

1. **API contract versions** differ from gateway releases and backend deployment revisions; avoid gratuitous v2s or silent breaking changes in v1.
2. **Cloud-native API Gateway** and **Traditional API Gateway** have different version/stage models; Add Version in 2026 Cloud-native docs applies strictly to **Shared APIs**.
3. **Rate limits** govern arrival rate, **concurrency** governs work in progress, and **circuit breaking** isolates slow/failing dependencies.
4. Gateway **node-local policies** do not guarantee exact global quotas; account for totals, traffic skew, and distributed limiters when truly needed.
5. **Authentication/verified identity** must precede tenant quotas; never trust client headers or rely solely on IP behind shared NAT.
6. **429/503/504** carry distinct operational meanings; clients need `Retry-After`/backoff/jitter and **idempotency** for POSTs.
7. **WAF/ALB/MSE/ACK/RDS/Tair/MQ** each mitigate distinct risks; adding HPA Pods or gateway QPS never scales RDS automatically.
8. API v1/v2 rollouts need **contract tests, canarying, DB expand-contract, and rollback plans**; be cautious with mirroring write traffic.
9. Thresholds must come from **load tests, p95/p99, RDS pool headroom, accepted/rejected RPS, legitimate traffic, and cost**—never copied blindly from examples.
10. An intentional `429` keeping the backend healthy can be **proper design**; what matters is who was rejected, why, when they can safely retry, and whether business data stays consistent.

### 20.2. Official Alibaba Cloud sources — Cloud-native API Gateway

- [Cloud-native API Gateway — Manage REST APIs, Add Version, Shared API scope (10/08/2026)](https://www.alibabacloud.com/help/en/api-gateway/cloud-native-api-gateway/user-guide/manage-rest-apis)
- [Cloud-native API Gateway — REST API lifecycle management](https://www.alibabacloud.com/help/en/api-gateway/cloud-native-api-gateway/getting-started/api-lifecycle-management)
- [Cloud-native API Gateway — Create an API and add an operation](https://www.alibabacloud.com/help/en/api-gateway/cloud-native-api-gateway/user-guide/create-an-api-and-add-an-operation)
- [Cloud-native API Gateway — Configure throttling policies (23/06/2026)](https://www.alibabacloud.com/help/en/api-gateway/cloud-native-api-gateway/user-guide/configure-a-throttling-policy)
- [Cloud-native API Gateway — Configure an operation-level policy](https://www.alibabacloud.com/help/en/api-gateway/cloud-native-api-gateway/user-guide/add-policy)
- [Cloud-native API Gateway — Key-rate-limit plug-in (09/09/2026)](https://www.alibabacloud.com/help/en/api-gateway/cloud-native-api-gateway/user-guide/key-rate-limit-plugin)
- [Cloud-native API Gateway — Throttling plug-ins and cluster-key-rate-limit (21/09/2026)](https://www.alibabacloud.com/help/en/api-gateway/cloud-native-api-gateway/user-guide/flow-control/)
- [Cloud-native API Gateway — Routing policies and WAF integration](https://www.alibabacloud.com/help/en/api-gateway/cloud-native-api-gateway/user-guide/routing-policy/)
- [Cloud-native API Gateway — Configure retry policy, retry times, and default behavior](https://www.alibabacloud.com/help/en/api-gateway/cloud-native-api-gateway/user-guide/configure-retry-policy)
- [Cloud-native API Gateway — API/operation monitoring and log delivery](https://www.alibabacloud.com/help/en/api-gateway/cloud-native-api-gateway/user-guide/view-the-monitoring-data-of-apis-and-operations)
- [Cloud-native API Gateway — Gateway monitoring](https://www.alibabacloud.com/help/en/api-gateway/cloud-native-api-gateway/user-guide/view-gateway-monitoring-data)
- [Cloud-native API Gateway — 429/502/503/504 troubleshooting](https://www.alibabacloud.com/help/en/api-gateway/cloud-native-api-gateway/support/faq)
- [Cloud-native API Gateway — Features and capabilities (03/06/2026)](https://www.alibabacloud.com/help/en/api-gateway/cloud-native-api-gateway/product-overview/functions-and-features)

### 20.3. Official Alibaba Cloud sources — Traditional API Gateway

- [Traditional API Gateway — Version management and Release History (26/08/2026)](https://www.alibabacloud.com/help/en/api-gateway/traditional-api-gateway/user-guide/version-management)
- [Traditional API Gateway — TEST/PRE/RELEASE environments (19/08/2026)](https://www.alibabacloud.com/help/en/api-gateway/traditional-api-gateway/user-guide/configure-different-environments-for-an-api-operation)
- [Traditional API Gateway — Throttling plug-in, API/App/User and algorithms (10/08/2026)](https://www.alibabacloud.com/help/en/api-gateway/traditional-api-gateway/user-guide/throttling-2)
- [Traditional API Gateway — Error codes including T429*](https://www.alibabacloud.com/help/en/api-gateway/traditional-api-gateway/support/api-gateway-error-code-table/)

### 20.4. Official Alibaba Cloud sources — MSE, WAF, ALB, AI Gateway

- [MSE Microservices Governance — Traffic protection, isolation, circuit breaking (16/06/2026)](https://www.alibabacloud.com/help/en/mse/user-guide/traffic-protection/)
- [MSE — What is Cloud-native Gateway? (11/03/2026)](https://www.alibabacloud.com/help/en/mse/product-overview/what-is-cloud-native-gateway)
- [WAF 3.0 — Configure HTTP flood protection (12/10/2026), ALB vs WAF throttling](https://www.alibabacloud.com/help/en/waf/web-application-firewall-3-0/configure-http-flood-protection-rules-to-defend-against-http-flood-attacks)
- [WAF 3.0 — Configure custom rate limiting rules](https://www.alibabacloud.com/help/en/waf/web-application-firewall-3-0/configure-custom-rules-to-defend-against-specific-requests)
- [WAF 3.0 — Editions and features](https://www.alibabacloud.com/help/en/waf/web-application-firewall-3-0/editions)
- [API Gateway — AI Gateway throttling by tokens, requests, concurrency (20/08/2026)](https://www.alibabacloud.com/help/en/api-gateway/ai-gateway/user-guide/current-limiting)

### 20.5. Further reading

- [HTTP Semantics — 429/503 and Retry-After (HTTP RFC documentation)](https://www.rfc-editor.org/rfc/rfc9110.html)
- [Too Many Requests — RFC 6585](https://www.rfc-editor.org/rfc/rfc6585.html)
- [Problem Details for HTTP APIs — RFC 9457](https://www.rfc-editor.org/rfc/rfc9457.html)
- [OpenAPI Specification](https://spec.openapis.org/oas/latest.html)

**Note on applying:** Cloud-native API Gateway, Traditional API Gateway, WAF, ALB, and MSE continue to evolve. Before production deployment, verify **current Regions/editions/Console UIs, service quotas, SDKs, policy precedence, and billing**, then run canary/load tests in an authorized environment.
