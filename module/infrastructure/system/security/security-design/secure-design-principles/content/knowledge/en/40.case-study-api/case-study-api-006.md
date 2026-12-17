# Rate Limiting and Quotas

A multi-tenant API allows users to look up orders, generate reports, and export data. The development team sets a limit of "100 requests/minute per IP address" and considers abuse handled. However, thousands of users behind the same NAT may get falsely blocked, while an attacker distributing requests across multiple IPs, accounts, or API keys can still bypass the limit to enumerate resource IDs. Even worse, a single `POST /exports` request can spawn work reading millions of rows, whereas 100 `GET /health` requests consume negligible resources. Counting requests without accounting for **identity, action, resource, and cost** is both unfair and ineffective at protecting the system.

The lesson **"Rate Limiting and Quotas"**, in the **API Case Study** chapter of module `SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES`, uses a practical API scenario to apply **least privilege**, **secure defaults**, **defense in depth**, **fail-secure error handling**, **trust boundary identification**, and **attack surface minimization**. The focus is not merely picking an RPS number, but designing policies, enforcement points, distributed handling, and tests so limits genuinely reduce security risk without introducing new availability failures.

Rate limiting is an abuse-prevention and resource-protection control; **it does not replace authentication, authorization, input validation, or access scoping**. An unauthorized request must be denied even when quota remains, and an authorized request can still be deferred when the resource budget is exhausted.

## 1. Learning Objectives

After this lesson, learners can:

1. Distinguish rate limits, burst limits, quotas, concurrency limits, payload limits, cost budgets, and context-aware anti-abuse controls.
2. Identify the right measurement unit and authoritative identity to limit by API key, user, tenant, IP, action, resource, or workload.
3. Choose among token bucket, leaky bucket, fixed/sliding window, or budget reservation mechanisms based on business properties.
4. Design multi-layer controls across gateway, API, workers, queues, databases, and downstream services without relying on a single middleware.
5. Handle distributed counters, retries, idempotency, cache outages, network partitions, clock skew, and over-limit behavior fail-securely.
6. Test races, bypasses, bursts, abnormal loads, fairness, and ensuring quota responses do not leak sensitive data.
7. Produce an API design with policies, observability metrics, rollout plans, and safe limit-tuning runbooks.

## 2. Distinguishing Mechanisms Often Lumped Together as "Rate Limits"

| Mechanism | Question Answered | Illustrative Example | What It Does Not Solve |
| --- | --- | --- | --- |
| **Rate limit** | How many actions at most within a time interval? | 60 request creations/minute per API key | Individual request costs can vary widely |
| **Burst limit** | How many operations may accumulate immediately? | Up to 10 concurrent requests accepted in a short spike | Does not cap total daily consumption |
| **Quota** | How many units may be consumed over a billing/time cycle? | 20 GB exported data/tenant/month | Does not protect against a 1-second traffic spike |
| **Concurrency limit** | How many tasks may run simultaneously? | Max 3 active export jobs per tenant | Does not cap total completed jobs per month |
| **Payload / cardinality limit** | How large can a single request be? | Max 1,000 items per batch | Does not limit continuous repeated calls |
| **Cost budget** | What is the estimated or actual total resource cost? | Each GraphQL query consumes points by depth and object count | Estimates can drift if query plans change |
| **Adaptive protection** | Should thresholds tighten when the system degrades? | Reduce concurrency when database saturates | Does not prove the caller is authorized |

A mature API combines multiple barriers. For instance, report exports require limits on job-creation requests, active concurrent jobs, max records/file size, monthly exported bytes, and data access permissions. A single `requests_per_minute` cannot replace all of them.

### 2.1. Quotas Differ from Access Permissions

The permission `customer.export` answers **whether the user may export this data**. A quota answers **how much of their allocated budget the user/tenant has consumed**. Someone without permission cannot "buy" access by holding a high quota, and a permitted tenant can still be rejected from exporting once business limits are reached.

### 2.2. Rate Limits Differ from Capacity Planning

Limits shape demand and curb abuse, yet do not magically increase CPU, database connections, bandwidth, or third-party service quotas. Good thresholds must derive from **measured capacity**, request profiles, resource allocation, and product requirements—not simply a popular number copied from the Internet.

## 3. Threat Model: Which Assets Do Limits Protect?

API system assets include availability, acceptable latency, personal data, metered resources, third-party budgets, transaction state, and cross-tenant fairness. When drafting policies, analyze at least these scenarios:

| Scenario | Entry Point | Consequence | Complementary Controls |
| --- | --- | --- | --- |
| Password/OTP brute force | `/login`, `/verify-otp` | Account takeover, elevated messaging costs | Per-account and source-signal rate limits, MFA, fraud detection |
| Enumeration/IDOR | `GET /users/{id}` | Disclosing existence or data | Object-level authz; anti-scan limits are secondary |
| Request flood | Public API, webhooks | Worker/connection exhaustion, 5xx spike | Edge filtering, concurrency, queues, appropriate autoscaling |
| Expensive queries | Search, GraphQL, analytics | CPU/DB saturation from few requests | Complexity budgets, pagination, data bounds |
| Bulk exports | `POST /exports` | Data exfiltration or resource exhaustion | Authz, tenant/byte quotas, concurrency, and audit |
| Self-inflicted retry storms | Client SDKs, workers | Amplifies downstream failures | Backoff, jitter, idempotency, bounded retries |
| Billing/resource exhaustion | APIs calling SMS/email/AI/third parties | Costs exceed projections | Per-subject budgets, per-operation limits, alerts |
| Noisy neighbor | One tenant generates heavy load | Other tenants lose availability | Per-tenant fairness, resource isolation |
| Leaked credentials | Stolen API key | Calls API within key scope, drains quota | Narrow scopes, rotate/revoke, anomaly detection |

**Assumptions to state explicitly:** an attacker may hold legitimate accounts, rotate IPs, own multiple keys, send parallel requests, trigger client retries, or exploit direct paths to workers. Do not treat caller-supplied `X-Forwarded-For` as trusted identity, and do not assume all high-volume traffic is malicious; legitimate batches may need dedicated quotas.

## 4. API Diagram and Trust Boundaries

Example SaaS platform with a public user API and internal task-processing components:

```mermaid
flowchart TD
    C[Client / API consumer] --> E[Edge / WAF / LB]
    E --> G[Gateway: identity and coarse limits]
    G --> A[API: AuthN and AuthZ]
    A --> L[Rate / quota decision service]
    L --> K[(Counter store)]
    A -->|Permitted| S[Business handler]
    S --> D[(Database / storage)]
    S --> Q[(Job queue)]
    Q --> W[Worker with dedicated identity]
    W --> B[Concurrency / cost budget]
    B --> D
    L --> T[(Telemetry and audit)]
    W --> T
```

Paths carry distinct responsibilities:

- **Client → edge:** coarse traffic, connection, and malformed-request limits. An IP is only a signal, not a trustworthy customer identity.
- **Gateway → API:** verify tokens/audience/scope; if the gateway supplies identity context, the API must receive it across a protected boundary, not from unverified external headers.
- **API → limiter:** use **server-verified** principal, tenant, action, endpoint class, and cost. Callers must never self-declare a higher quota tier.
- **API → storage/DB:** limits never replace authorization and tenant controls at the data layer.
- **Queue → worker:** jobs carry verified provenance and scope; workers enforce concurrency/cost alongside execution-time permissions.
- **Observability:** record investigative telemetry while avoiding API keys, tokens, customer payloads, or IPs beyond approved purposes.

Drawing a diagram does not automatically make a limiter secure: verify deployment points, bypass routes, service identities, counter consistency, and recovery behavior when a layer fails.

## 5. Limiting Units: Limiting Whom, What, and Where?

A rule can be expressed as a function of attributes:

```text
policy = f(
  verified_principal,
  verified_tenant,
  api_key_scope,
  operation_class,
  resource_id,
  risk_level,
  subscription_plan,
  trusted_network_context
)
```

Do not combine every attribute into an unbounded-cardinality cache key; choose **meaningful keys** and inherited budgets. For example:

| Scope | Advantage | Risk If Used Alone |
| --- | --- | --- |
| Normalized source IP | Works pre-auth and curbs raw floods | NAT/CDN, IPv6, proxies, and distributed IPs distort it |
| Verified user ID | Fair per account | Attackers create multiple accounts; one user holds multiple keys |
| Verified API key ID | Isolates apps/integrations | Rotating keys evades limits if tenant lacks an aggregate quota |
| Tenant/organization ID | Protects system from noisy neighbors | Large tenants need controlled sub-quota partitioning |
| Endpoint/action class | Separates cheap GETs from heavy exports | May overlook actual query cost variance |
| Resource ID | Protects expensive or heavily probed objects | High cardinality; callers can cycle resource IDs |
| Region/workload | Caps capacity at execution point | One tenant can consume across multiple regions |

### 5.1. Pre-Auth vs. Post-Auth Protection

**Pre-auth:** apply coarse edge limits using trusted network signals, request sizes, and connection counts; this prevents anonymous requests from overloading authentication services themselves. **Post-auth:** apply quotas by user, tenant, API key, scope, and actual cost. Limiting only after `authorize()` lets attackers exhaust the authz service before the limiter ever runs.

Some endpoints like login must combine limits by **target account** and **source signal**; blocking strictly by username lets malicious actors intentionally lock out or degrade victims. Escalation and recovery flows must be designed so rate limits do not become an intentional denial-of-service weapon.

### 5.2. X-Forwarded-For and Proxy Chains

Client addresses must come strictly from the connection or a specifically configured trusted proxy chain. Never use client-supplied `X-Forwarded-For` as an independent key; attackers can spoof values to evade limits or lock out others. Define trusted proxy hops, normalize IPv4/IPv6, account for NAT, and ensure direct paths to the service cannot bypass the deployed proxy.

## 6. Designing Hierarchical Policies

A single request may need to clear multiple budgets simultaneously:

```text
Global service capacity
  -> Region / deployment capacity
     -> Tenant quota
        -> Principal / API-key rate
           -> Operation cost / endpoint limit
              -> Concurrency and downstream guardrails
```

Illustrative example (not universal threshold recommendations):

| Rule | Simulated Value | Purpose |
| --- | --- | --- |
| Global admission | 10,000 cost units/second | Protects overall service capacity |
| Tenant request rate | 300 requests/minute | Mitigates noisy neighbors |
| API key burst | 30 tokens in bucket | Permits brief spikes, blocks large floods |
| Search query cost | Max 200 points/request | Prevents overly deep/expensive queries |
| Export jobs | 2 active jobs/tenant | Protects workers and database |
| Export monthly quota | 5 GB data/tenant/month | Resource and product budget |
| Authentication attempts | Custom policy by source/account/risk | Curbs brute force without harmful lockouts |

Figures must be **measured, load-tested, and risk-assessed** before rollout. Enterprise plans with higher quotas must never override hard global safety caps or bypass access policies. A request is admitted only when all **applicable mandatory budgets** pass.

### 6.1. Combining Counters Without Double-Charging

If a request requires both a tenant limit and a user limit, the decision flow must avoid deducting tenant quota only to discover the user is out of tokens without refunding the reservation. Use verified reservations, atomic multi-bucket operations where storage supports them, or explicit compensation and idempotency. Distributed architectures do not automatically provide cross-region/multi-store atomic transactions; this must be documented as an error-tolerance contract or handled via an appropriate coordination source.

## 7. Token Buckets and Burst Control

A **token bucket** tracks remaining tokens up to `capacity`. Tokens replenish at `refill_rate`, and each valid request consumes tokens matching its `cost`.

Given bucket capacity `C`, refill rate `r` tokens/second, evaluation time `t`, and previous update time `t_prev`:

\[
T_{new}=\min(C, T_{prev}+r\cdot\max(0,t-t_{prev}))
\]

A request with cost `c` is accepted if `T_new >= c`, leaving `T_new - c`. When rejected, the bucket must not mint extra tokens beyond limits. In real systems, time, cost units, floating-point arithmetic, concurrency, and key expiration must be handled consistently.

### 7.1. Concrete Example

Suppose a bucket has capacity 10 tokens, refills at 2 tokens/second, and each request costs 1 token. When full, a client can burst 10 consecutive requests; thereafter, long-term throughput is paced by the refill rate. If an operation costs 5 tokens, it cannot proceed when only 3 tokens remain. Never let clients declare `cost=0`.

### 7.2. Atomic Evaluation Pseudocode

```text
consume(bucket_key, verified_cost, now):
    require(verified_cost > 0)
    atomically:
        state = load(bucket_key) or initial_full_bucket()
        elapsed = clamp_nonnegative(now - state.last_update)
        tokens = min(capacity, state.tokens + elapsed * refill_rate)

        if tokens < verified_cost:
            save(tokens, now)
            return DENIED(retry_after_estimate)

        save(tokens - verified_cost, now)
        return ALLOWED
```

This pseudocode does not represent a complete API. **Atomically** must be enforced via transactions, compare-and-swap, or appropriate server-side atomic operations. If two instances simultaneously read `tokens=1` and write `tokens=0` unsynchronized, both requests get admitted. Adding per-process `synchronized` locks alone does not fix races across multiple instances.

## 8. Common Algorithms and Trade-Offs

| Algorithm | How It Works | Strengths | Limitations |
| --- | --- | --- | --- |
| Fixed window | Counts requests inside fixed time buckets | Simple, low state | Can admit nearly 2x threshold across adjacent window boundaries |
| Sliding log | Stores timestamps of every event in a sliding window | Exact per window | Memory/write heavy at high throughput |
| Sliding window counter | Combines current and prior window counts via weighting | Leaner than sliding log | Approximate; error bounds must be quantified |
| Token bucket | Tokens refill steadily; permits bounded bursts | Flexible for bursts and weighted request costs | Requires atomic updates and clock handling |
| Leaky bucket / pacing | Smooths output at a relatively steady rate | Useful for downstreams needing steady flow | Can add latency; queue depth must be bounded |
| Concurrency semaphore | Grants slots to active tasks | Protects finite resources | Must handle leaked slots on worker crashes |
| Cost quota ledger | Deducts budget by actual cost or reservations | Suits exports, AI/GraphQL, billing | Needs idempotency, refunds, and reconciliation |

**Fixed-window boundary bursts:** a limit of 100 requests/minute can admit 100 requests just before the minute ends and 100 right as the next minute begins, concentrating load in a short interval. If systems tolerate bursts poorly, add buckets, concurrency caps, or lower-layer limits.

**Leaky bucket** sometimes denotes a smooth-draining queue and other times a stateful counter. In designs, state the **actual runtime semantics** (admission, queuing, dropping, pacing) rather than naming the algorithm alone.

## 9. Cost-Based Quotas: One Request Does Not Equal One Unit of Work

A `1 request = 1 token` rate limit is inadequate for heavily paginated queries, nested GraphQL selections, AI inference, data exports, report computation, or multi-call fan-out APIs.

For example, `GET /orders?limit=1000` costs far more than `GET /orders?limit=10`. Letting clients send `limit=1000000` while charging one request lets them overload the system in a single call. Mitigations:

- **Input bounds:** max records, nesting depth, body size, field count, and runtime duration.
- **Cost estimation:** server-calculated cost from the parsed/validated query; never trust client `request_cost` parameters.
- **Cost reservation:** reserve budget upfront for heavy tasks, defining refunds when skipped or when actual output is smaller than estimated.
- **Execution guardrails:** timeouts, memory/CPU caps, DB statement timeouts, and downstream budgets enforced during execution.
- **Quota accounting:** track actual usage in explicit units like bytes, rows, operations, or provider credits.

### 9.1. Illustrative Cost Model

```text
search_cost = base_cost
            + page_size * row_cost
            + selected_expensive_fields * field_cost
            + bounded_join_complexity

server_side_assert(page_size <= MAX_PAGE_SIZE)
server_side_assert(search_cost <= MAX_COST_PER_REQUEST)
reserve_budget(verified_tenant, search_cost)
```

Never treat a simple estimation formula as proof that runtime cost stays bounded: data skew, bad query plans, retries, and fan-out can spike actual consumption. Cost limits must be measured and calibrated via telemetry, paired with hard caps at the execution engine.

## 10. Periodic Quotas: How Much Is Used, Who Pays, and When Does It Reset?

Quotas typically govern daily/monthly resource budgets, subscription plans, third-party limits, or data exfiltration caps. Unlike short-term rate limits, quotas must define:

1. **Budget owner:** tenant, organization, project, API key, or user; if multiple API keys share a tenant, is there an aggregate tenant quota?
2. **Unit of measure:** valid requests, actual rows read, published bytes, file counts, compute minutes, or third-party cost units.
3. **Charging point:** when request is accepted, job starts, job finishes, or output is delivered? Are failed operations charged, and how much?
4. **Reset cycle:** rolling 24 hours, UTC day, contract month, or billing cycle; time zones and reset boundaries must be explicit.
5. **Reservations and refunds:** how long reservations stay valid, and how worker crashes or retries are handled.
6. **Global scope:** does the quota span multiple regions or apply per region? Under network partitions, are temporary overages allowed or blocked?
7. **Adjustments:** who may raise quotas, under what workflow, with what audit, ceiling, and expiration?

### 10.1. Reserve–Settle–Release Model

For data export jobs:

```text
REQUESTED  -> RESERVATION_CREATED -> QUEUED -> RUNNING
                          |                         |
                          | timeout/cancel          | success
                          v                         v
                      RELEASED                 SETTLED
                                                    |
                                             usage ledger updated
```

If an estimate reserves 500 MB upfront while the job produces only 120 MB, the system needs a settlement rule for the difference. If a job cancels, reservation cleanup needs expiration and idempotency; never "refund" budget twice when two consumers process a cancel event.

### 10.2. Concurrent Accounting and Ledgers

Monthly quotas can be modeled as a **usage ledger**, where each billable event carries a unique `operation_id` and approved units. When concurrent jobs compete for remaining budget, **balance checking and reservation** must be atomic enough to prevent both from spending the same remainder. Under eventual consistency, regional escrow/quota allocations and reconciliation can be used, but acceptable oversubscription bounds must be defined; for hard safety limits, block when no sufficiently trusted decision source is reachable.

## 11. Distributed Rate Limiters: Races, Consistency, and Clocks

A limiter storing counters in per-instance memory works in single-node tests yet fails under horizontal scaling. For instance, a 100 req/min limit across 10 API instances—each granting 100 requests—can allow nearly 1,000 req/min when traffic spreads without a shared budget.

### 11.1. Deployment Models

| Model | Best Fit | Risks to Account For |
| --- | --- | --- |
| In-process counter | Local throttling, protecting instance CPU | Not a tenant-wide quota; resets on restart |
| Shared atomic store | Multi-instance rate limits per key | Latency, hotspots, failover availability and consistency |
| Sharded counters | High key counts | Key routing, rebalancing, shard shifts |
| Region-local budget | Multi-region APIs minimizing round trips | One tenant may hit multiple regions; total budget needs partitioning |
| Central quota service | Authoritative global budget decisions | Latency, failure domain, scaling capacity |
| Hybrid local admission + global quota | Fast edge protection, backend holds total budget | Allocation complexity and drift |

**Atomicity does not equal global linearizability.** An atomic update on a single storage node can be lost or overwritten during async failover or across independent regional replicas. Designs must state actual storage guarantees and maximum tolerable error bounds.

### 11.2. Clock Skew

If each API instance uses its own clock to compute TTLs, windows, or token refills, clock skew can cause over-refilling or permanently stuck quotas. Use timestamps provided by the counter store, monotonic clocks for local elapsed intervals where valid, and negative-elapsed clamping. Trusting client timestamps for quota decisions is a dangerous boundary flaw: callers can deliberately send forged timestamps.

### 11.3. Key Cardinality and Hotspots

Attackers can generate endless fake API keys, IP variants, or resource IDs to force millions of limiter keys and exhaust limiter memory. Normalize keys, reject unauthenticated identities, cap cardinality, set TTLs to expire state, and apply coarse policies to unverified traffic. Conversely, huge tenants can become hot keys; sharding strategies must preserve global quota invariants.

## 12. Identity Boundaries: IP, API Key, Tenant, and Service Identity

In the API case study, control order should reflect boundaries:

```mermaid
sequenceDiagram
    participant C as Client
    participant E as Edge
    participant A as API
    participant Z as AuthZ
    participant L as Limiter
    participant H as Handler
    C->>E: Request + token
    E->>E: Check size, connections, coarse limits
    E->>A: Forward over trusted path
    A->>A: Authenticate credential and tenant
    A->>L: Check verified principal/tenant/action/cost
    L-->>A: ALLOW / THROTTLED / UNKNOWN
    A->>Z: Check actor-action-resource permissions
    Z-->>A: ALLOW / DENY / UNKNOWN
    A->>H: Execute only when mandatory checks pass
    H-->>C: Result or job reference
```

This diagram illustrates one valid sequence; actual ordering between authz and quotas varies by check cost, privacy, and API type. What must never break is that **no sensitive handler executes without a trustworthy authz decision**; limiters must never infer roles/tenants from unauthenticated data.

### 12.1. Limits Must Not Enable Authorization Bypass

Consider `POST /tenant/B/exports` sent with tenant A's API key. Never key the limiter solely on tenant B from the URL, because a caller could drain B's budget. Before deducting a tenant's quota, verify the caller is authorized for that target tenant or charge the **actual principal**, preventing the rate limiter from becoming a denial-of-wallet weapon against victims.

### 12.2. Internal Paths Are Not Exempt by Default

A buggy internal worker can trigger a worse retry storm than external clients. Service-to-service APIs need workload authentication, limits by service identity/action, and downstream budgets. Never implement `if internal: bypass_all_limits` when "internal" rests solely on an IP or spoofable header.

## 13. Designing API Responses When Rate-Limited

For HTTP APIs, **429 Too Many Requests** is the standard response for rate-limit rejections. Servers may include wait guidance such as `Retry-After`, but should omit other tenants' quota data or sensitive fraud-detection internals.

### 13.1. Response Example

```http
HTTP/1.1 429 Too Many Requests
Content-Type: application/problem+json
Retry-After: 12
Cache-Control: no-store

{
  "type": "https://api.example.invalid/problems/rate-limited",
  "title": "Too many requests",
  "status": 429,
  "detail": "Try again after the indicated delay.",
  "request_id": "req_52a9"
}
```

This is an illustrative example: `.invalid` is not a real endpoint. `Retry-After` guides client pacing rather than guaranteeing the next request will succeed. Never expose key lists, multi-tenant thresholds, or anti-abuse algorithm internals.

### 13.2. Distinguishing 429, 401, 403, and 503

| Condition | Typical Response | Notes |
| --- | --- | --- |
| No valid credentials | 401 per API auth contract | May rate-limit pre-auth to stop floods |
| Valid identity lacking permission | 403 or resource-hiding status per policy | Remaining quota never turns DENY into ALLOW |
| Confirmed rate limit exceeded | 429 | Provide safe retry info; leak no other tenant data |
| Limiter or critical dependency indeterminate | 503 / contract-appropriate error | Never pretend quota was exceeded when the control system failed |
| Business/billing quota exhausted | 429 or documented business-error response | Distinguish temporary throttling from needing a plan upgrade |

Response precedence can be designed to deter enumeration and maintain consistency: sensitive endpoints may avoid leaking resource existence through differences among 403/404/429. Not every case requires the exact same status code; what matters is a **stable, safe, measurable contract**.

### 13.3. Proper Client Retries

SDKs should honor `Retry-After`, apply exponential backoff with jitter, and cap retry attempts, total deadlines, and retry budgets. Never retry infinitely, never send duplicate state-mutating `POST` calls without idempotency keys, and never synchronize retries right at window resets.

## 14. Retry Storms, Idempotency, and Quota Accounting

A request can clear the API and create a job before the network drops the response; unaware of success, the client retries. If the system charges quota and executes once per HTTP attempt, it can **double-charge budget** and spawn duplicate export jobs.

Idempotency design for resource-creating operations:

```text
POST /exports
Idempotency-Key: client-generated-unique-key
Authorization: valid-token

Server:
  1. Authenticate caller, verify tenant and permission.
  2. Scope idempotency key to principal + tenant + operation.
  3. Verify request fingerprint against existing key use.
  4. Atomically find-or-create a job and its quota reservation.
  5. Return same job reference for safe retries.
```

**Idempotency keys are not credentials**: they do not replace authn/authz; never let another tenant's key access prior results or mutate parameters while returning the old job. Set appropriate retention windows and check body fingerprints without storing unnecessary personal data.

### 14.1. Counting Requests vs. Counting Operations

Counting HTTP requests at the edge protects capacity, so retries still consume compute and count toward request rate limits. **Business quotas** like "10 completed reports/month" usually count unique operations/jobs. The two layers can follow different accounting rules; documentation must define both clearly.

### 14.2. Service-Layer Retry Budgets

Even with well-behaved clients using backoff, internal workers can amplify one request into 50 downstream calls. Each service needs deadlines, retry budgets, and circuit breakers; never allow each tier in an $n$-tier chain to retry 3 times and generate $3^n$ total attempts. Non-idempotent transactions require unique operation IDs and dedicated protection policies.

## 15. Concurrency: Protecting What Rate Limits Do Not

A 60 req/min rate limit can still accept 60 simultaneous tasks each running 90 seconds, exhausting DB connections or workers. **Concurrency limits** cap how many tasks occupy finite resources concurrently:

```text
if active_exports_for_tenant >= 2:
    reject_or_queue_with_bounded_wait()
else:
    acquire_slot_with_lease()
    run_export()
    release_slot_idempotently()
```

In distributed systems, slots need **leases/expirations** or crash-recovery coordination. Yet if a lease expires while a slow old worker is still running, both old and new workers must never write sensitive side effects concurrently: downstream receivers must check fencing tokens or authoritative job state on commit.

| Scenario | Common Bug | How to Verify |
| --- | --- | --- |
| Two workers acquire last slot simultaneously | Both observe 1 slot free | Atomic acquisition and negative concurrency tests |
| Worker crashes before releasing | Slot leaks permanently | Leases, garbage collection, and reconciliation |
| Lease expires while old worker writes | Two publishers for one job | Fencing/version checks at output sink |
| Queue fills up | Accepts jobs infinitely | Admission control, bounded queues, and backpressure |
| Other tenants starved | One tenant monopolizes workers | Fair scheduling, isolated pools, or per-tenant budgets |

Concurrency control must tie to **real resources**. Per-tenant slot caps alone fail if multiple tenants collectively saturate a shared pool; pair them with global caps and fair allocation.

## 16. GraphQL, Batch APIs, Pagination, and Fan-Out

APIs that bundle multiple operations into one HTTP call can evade coarse request counting:

- Deeply nested GraphQL queries or aliases triggering N+1 DB queries.
- REST batch endpoints packing 10,000 operations into 1 request.
- Unbounded search/pagination `limit` parameters letting one call dump huge datasets.
- Webhooks or event handlers fanning out to hundreds of downstream services from one input.
- Upload endpoints accepting huge files or compression bombs.

### 16.1. Bounding by Real Work

Enforce limits at parsers and schedulers: query depth, node counts, query complexity, `max_batch_items`, page counts, execution deadlines, output bytes, fan-out, and downstream call counts. For GraphQL, **cost derived from verified ASTs/schemas** beats byte length alone, yet DB/worker enforcement remains vital since runtime cost is not always statically predictable.

### 16.2. Testing Batching Bypasses

```text
Given: request_rate_limit = 100/minute, max_batch_items = 50.
When:  Client sends one request containing 5,000 items.
Then:  Batch is rejected prior to allocating expensive resources.
And:   Zero of the 5,000 downstream tasks are created.
```

If an API splits a 5,000-item batch into 100 jobs while charging only 1 limiter token, enforce budgets by total operations/cost or separate limits. Never treat an "internal" endpoint as safe simply because end users do not call it directly.

## 17. Noisy Neighbors and Multi-Tenant Fairness

In multi-tenant SaaS, protecting total capacity is insufficient if one large tenant hogs slots and times out everyone else. Fair allocation options include per-tenant rates, weighted fair queuing, reserved capacity, load-shedding admission, or isolated pools for risky workloads.

| Goal | Approach | Risk / Trade-Off |
| --- | --- | --- |
| Protect small tenants | Per-tenant ceilings and fair queues | Large tenants may observe lower burst throughput |
| Support enterprise contracts | Controlled weights or dedicated capacity | Never let VIPs breach global safety caps |
| Availability for critical APIs | Prioritize properly classified requests | Callers might spoof `priority=critical` if unverified |
| Protect DB | Concurrency per query class | Requires accurate query classification |
| Stop tenant-wide scraping | Unified quota across org, keys, and users | Tenant mapping must be trustworthy |

### 17.1. Avoiding Self-Inflicted Denial of Service via Quotas

Attackers can spam login attempts for a victim's username to lock out the victim. A tenant admin or compromised key could exhaust shared org quota and disrupt everyone in that tenant. Combine anomaly detection, separation of target accounts from traffic sources, graduated throttling, and protected recovery paths; never auto-lock accounts purely from unverified source counters.

### 17.2. Priority Rules Must Be Verified

Never trust `X-Priority: emergency` headers, `tier=premium` query params, or caller-supplied plan IDs. Tiers and policies must come from authoritative sources with bounded caches, versions, expirations, and safe fallbacks when out of sync. If a tenant's higher quota tier cannot be verified, never silently grant unlimited limits.

## 18. Limiter Failures: Fail Secure Without Creating Global Outages

Limiters backed by Redis, KV stores, or quota services can time out. Two opposite anti-patterns exist:

- **Unconditional fail-open:** all requests pass when the counter store dies; attackers can intentionally target the counter store to disable protection.
- **Unconditional fail-closed everywhere:** a limiter outage takes down health checks, public content, and recovery operations too.

Classify handling by **risk level** and **capability type**:

| Processing Path | When Limiter Cannot Return a Trusted Decision | Additional Controls |
| --- | --- | --- |
| Sensitive/bulk data exports | Defer/reject new jobs per policy | Authz, global caps, queue caps, audit |
| Hard-capped payment APIs | Do not exceed limits when budget cannot be verified | Authoritative transactions/ledgers |
| Login/OTP | Throttle/reject suspicious traffic per policy; never drop controls | Edge protection, abuse detection, recovery workflows |
| Low-cost public data | May serve with bounded local fallback caps | Edge throttles, circuit breakers, capacity guards |
| Authorized health/recovery | Defined narrow-scope bypass mechanism | Never key off client headers; audit and authn |
| Internal worker retries | Cap/reduce concurrency; halt unbounded auto-retries | Retry budgets, circuit breakers, queue limits |

### 18.1. Handling the `UNKNOWN` State Explicitly

```text
ALLOW    = Valid rate/quota decision with remaining budget.
LIMITED  = Valid decision that budget is exceeded.
UNKNOWN  = Cannot evaluate due to timeout, stale state, or config error.
```

`UNKNOWN` differs from `LIMITED` because operators must know the limiter failed, yet for sensitive actions **`UNKNOWN` must never turn into `ALLOW`**. Controlled local emergency budgets can support availability only when bound by global caps, TTLs, and analyzed overshoot tolerance—never create "unlimited quota" on disconnect.

### 18.2. Beware Stale Caches and Failover

When counters replicate asynchronously, another region or replica can read stale budgets and allow overshoots. Match consistency guarantees to consequences: billing quotas may tolerate reconciliation, whereas financial spend caps or hard security bounds demand strong-enough authoritative decisions. Never claim a single `INCR` on a replica guarantees exact global quotas.

## 19. End-to-End Case Study: Multi-Tenant Customer Export API

### 19.1. Context and Requirements

A SaaS system exposes:

```http
GET  /v1/customers?limit=50
GET  /v1/customers/{customerId}
POST /v1/reports
GET  /v1/reports/{reportId}
GET  /v1/reports/{reportId}/download
```

Each tenant has multiple users and API keys. `GET /customers` primarily consumes DB reads; `POST /reports` can spawn jobs scanning millions of rows and exporting personal data. Some tenants contract for higher resources yet share infrastructure. Users must access data **strictly within permissions**, tenants must not starve one another, anomalies in export volume must trigger alerts, and personal data must not leak into telemetry.

**Security goals:** zero cross-tenant reads; zero unauthorized exports; no jobs exceeding capacity; enforce export budgets and fairness; manage limiter outages; prevent retry duplication; leak no personal data in telemetry.

### 19.2. Security Invariants

```text
INV-01. The API always authenticates the actor and verifies action/resource/tenant
        before returning data or creating sensitive work.
INV-02. Requests never rely on client-declared tenant, role, cost, or plan
        to select higher quota tiers.
INV-03. Export jobs are created only after valid budgets and permissions
        are verified per defined contracts.
INV-04. Total active exports never exceed safe limits across concurrent
        API instances and workers.
INV-05. Retrying the same operation neither spawns extra reports nor
        double-charges business quotas.
INV-06. Timeouts, stale caches, or quota service outages never turn into
        unlimited data export privileges.
INV-07. Workers never exceed downstream quotas even when the gateway
        previously admitted the request.
INV-08. One tenant cannot exhaust shared capacity and starve required
        service paths for other tenants under policy.
INV-09. Sensitive denials and limit events emit monitoring signals without
        exposing secrets, tokens, or out-of-scope data.
INV-10. Threshold changes require owners, proper approvals, audit trails,
        and rollbacks that never open dangerous privileges.
```

### 19.3. Selected Limiting Layers

| Point | Protects | Budget / Inputs | Outcome |
| --- | --- | --- | --- |
| Edge | Coarse floods, sizes, connections | Normalized client network/IP; endpoint class | Blocks anomalous traffic before consuming resources |
| API authn/authz | Subject and data permissions | Authoritative principal, tenant, action, resource | Unauthorized → rejected independently of quota |
| Rate limiter | Admission by tenant/user/key | Verified keys and per-operation cost | Exceeded → 429 or domain error response |
| Quota ledger | Total bytes/reports per cycle | Tenant, operation ID, reservation | Idempotent reserve/settle |
| Queue admission | Job floods | Pending job cap, total queue depth, TTL | Stops unbounded queuing when workers lag |
| Worker | Concurrency and data scope | Workload identity, verified job, slot, budget | Blocks/defers over-capacity jobs |
| DB/storage | Resource enforcement | Query scope, statement budgets, object policies | Never rely solely on API limits |
| Telemetry | Abuse and drift detection | Policy version, decision, appropriately pseudonymized scope | Alerts, reconciliation, audits |

These layers are not strictly independent failure domains: if all depend on one shared state store and it fails, they can fail together. Analyze failure domains, fallbacks, and last-line safeguards like DB connection caps or independent cloud/storage quotas.

### 19.4. Risk-Tailored Quota Decisions

Instead of one uniform limit:

- `GET /customers/{id}`: user/tenant rate limit plus object authz; if served from cache, enforce permissions per contract.
- `GET /customers?limit=N`: cost scaled by max rows and filters; server enforces `MAX_PAGE_SIZE`.
- `POST /reports`: export authz + reservation of estimated bytes/work units + job concurrency cap + idempotency.
- `GET /reports/{id}`: resource authz and light rate limit; never trust guessable report IDs.
- `GET /reports/{id}/download`: download authz at execution, download count/byte caps, and link protection; quota never replaces permission.

Thresholds may vary by plan, yet **data access boundaries and global safety caps** apply to every plan.

## 20. Multi-Layer Admission Implementation Pattern

### 20.1. Request Processing Pseudocode

```text
handle_create_report(request, verified_session):
    actor = require_authenticated_principal(verified_session)
    tenant = resolve_authoritative_tenant(actor, request.tenant_reference)
    scope = resolve_authoritative_report_scope(tenant, request.resource_ids)

    require_authorized(actor, "report.export", scope)
    normalized = validate_and_bound_report_parameters(request)
    cost = estimate_server_side_cost(normalized, scope)

    operation = verified_idempotency_scope(
        actor, tenant, "report.create", request.idempotency_key, normalized
    )

    admission = quota_service.reserve_once(
        tenant_id = tenant.id,
        operation_id = operation.id,
        cost = cost,
        policy_version = trusted_plan_policy(tenant),
        require_fresh_decision = true
    )

    if admission == LIMIT_REACHED:
        return throttled_response()
    if admission != ALLOWED:
        return unavailable_without_creating_sensitive_effect()

    job = persist_once_with_reservation(
        operation, verified_scope=scope, deadline=bounded_deadline()
    )
    publish_via_transactional_outbox(job)
    return accepted(job.id)
```

This is **architectural pseudocode**, not a ready-made SDK API. Real implementations must ensure transactional recovery between reservation and job creation; if the quota service and database sit in separate failure domains, a single `reserve_once` call does not yield cross-system atomicity. Use state machines, outboxes, leases, and reconciliation to handle reserved-without-job or created-job-with-lost-response states.

### 20.2. Job/Quota State Machine

```mermaid
stateDiagram-v2
    [*] --> Received
    Received --> Rejected: Unauthorized / invalid input
    Received --> Throttled: Valid quota exceeded
    Received --> Pending: Budget reservation succeeded
    Pending --> Running: Slot available and permissions still valid
    Pending --> Cancelled: TTL expired / permissions revoked
    Running --> Completed: Output verified and published
    Running --> Failed: Processing failure
    Failed --> Reconciled: Settle or release per policy
    Completed --> Reconciled: Settle actual cost
    Cancelled --> Reconciled: Idempotent release
    Rejected --> [*]
    Throttled --> [*]
    Reconciled --> [*]
```

Every transition requires version checks and idempotency; never refund budget twice when both a timeout and cancel event fire. For published jobs, rolling back quota does not revoke generated files or download rights; handle that via a separate data lifecycle.

### 20.3. Prevent Requests from Slipping Through Side Paths

Batch APIs, legacy endpoints, webhooks, or internal workers might invoke handlers directly to bypass gateway limiters. Place **limit enforcement right before costly capabilities** (databases, queue admission, operation services) and define clear layer ownership. A shared middleware works only when all paths traverse it; negative tests must target direct paths.

## 21. Observability, Audit, and Privacy in Rate Limiting

A rate-limit policy cannot operate safely without knowing who was blocked, on which route, and why. However, collecting excessive detail creates privacy risks or enumeration channels.

### 21.1. Illustrative Event

```json
{
  "event_type": "api.admission_decision",
  "occurred_at": "2026-12-03T04:12:00Z",
  "environment": "production",
  "service": "report-api",
  "operation_class": "report.create",
  "principal_ref": "pseudonymous_principal_71",
  "tenant_ref": "tenant_ref_14",
  "policy_id": "report-create-tenant-budget",
  "policy_version": 8,
  "decision": "limited",
  "budget_unit": "estimated_compute_points",
  "decision_source": "verified_quota_ledger",
  "request_id": "req_81c7"
}
```

This is illustrative data. Never log full API keys, `Authorization` headers, report payloads, card numbers, emails, or file contents. Per data policies, minimize identifiability of principal/tenant references and restrict read permissions. **Metric labels** must never carry API key IDs or request IDs with near-infinite cardinality.

### 21.2. Useful Operational Metrics

| Metric | Purpose | Watch-Outs |
| --- | --- | --- |
| `admission_allowed_total` by policy/operation | Track demand and admitted load | Does not mean requests succeeded |
| `admission_limited_total` | Identify who is blocked by policy tier | High 429s may stem from buggy client retries |
| `admission_unknown_total` | Track limiter failures and fallbacks | Never merge with "quota exceeded" |
| Counter store latency/errors | Spot limiter bottlenecks | Measure tail latency and failovers |
| Quota reservation/settlement mismatch | Catch budget leaks or accounting drift | Key by operation ID; reconcile |
| Job queue depth/age | Detect backlogs | Segment by risky task classes |
| Active worker slots | Measure effective concurrency | Detect leaked slots on worker crashes |
| Tenant fairness / throttled share | Check if one tenant starves others | Never expose one tenant's usage to others |
| Authz denials paired with rate-limit anomalies | Spot enumeration or leaked keys | Do not declare attacks from a single signal |
| Retry amplification factor | Spot client/worker load amplification | Bind correlation/idempotency where appropriate |

### 21.3. When to Alert?

Alert by risk: sharp throttling spikes on an account, sudden export surges, rising `UNKNOWN` rates post-deploy, excessive client retries, quota ledger discrepancies, one tenant monopolizing slots, or instances failing to pick up updated policies. Never copy arbitrary thresholds blindly across systems; measure baselines and evaluate false-positive impact.

### 21.4. Rate Limits Can Become Side Channels

If a response says "tenant X has exactly 17 requests left" before verifying access to X, attackers can infer another tenant's activity. Compute quota scope strictly from verified principals, never return another subject's usage, and keep responses consistent with unauthorized resources. Quota management endpoints themselves can be **sensitive resources requiring dedicated authorization**.

## 22. Security and Functional Test Matrix

A solid suite must verify: valid requests work, over-quota requests are throttled at the right layer, callers cannot alter identity to bypass caps, and system failures never drop controls.

| ID | Test Scenario | Oracle to Observe |
| --- | --- | --- |
| RL-01 | Valid user sends below threshold | Request processed; counter updates accurately |
| RL-02 | User exceeds threshold on same API key | Rejected per policy; zero unintended effects |
| RL-03 | Burst across two fixed-window boundaries | Secondary guardrails still protect capacity |
| RL-04 | User A spoofs `tenant_id=B` | Neither drains B's quota nor reads B's data |
| RL-05 | User A sends `tier=premium` | Server-side tier unchanged |
| RL-06 | Client spoofs `X-Forwarded-For` | Cannot bypass limiter via untrusted header |
| RL-07 | Two API keys in same tenant send high volume | Aggregate tenant quota still enforces |
| RL-08 | Requests hit two regions concurrently | Global cap obeys documented guarantees |
| RL-09 | Two workers race for the last slot | Concurrency cap never exceeded |
| RL-10 | Worker crashes prior to slot release | Lease/cleanup releases or reconciles properly |
| RL-11 | Token bucket has 1 token under parallel requests | Exactly matching count admitted per atomicity |
| RL-12 | Counter store timeout | Policy-compliant fallback; no unlimited exports |
| RL-13 | Redis/cache failover under load | No overshoot beyond committed tolerance |
| RL-14 | Clock skew across instances | No infinite refills or broken resets |
| RL-15 | Job created, client misses response and retries | Idempotency avoids duplicate jobs/quota charges |
| RL-16 | Job canceled, duplicate cancel events arrive | Reservation released exactly once |
| RL-17 | Batch exceeds max item limit | Blocked prior to downstream fan-out |
| RL-18 | Deep/complex GraphQL query | Bounded without saturating DB |
| RL-19 | Low-privilege caller still has quota | Authz still denies; zero object leakage |
| RL-20 | Heavy tenant generates load while small tenant sends valid requests | Fairness/capacity preserved per contract |
| RL-21 | Public content during limiter outage | Degrades per policy rather than failing completely |
| RL-22 | Unauthorized attempt to alter production rules | Control plane rejects and audits |
| RL-23 | Client hammers retries ignoring 429 delays | Edge and API shed load; telemetry detects |
| RL-24 | Request crosses quota TTL/cycle boundary | No miscounting or double-spending |
| RL-25 | Endpoint returning another tenant's quota info | Leaks no usage, keys, or identities |

### 22.1. The Oracle Is Not Just HTTP 429

Returning 429 **after** a handler already enqueued a job or called a billable provider is still a protection failure. Tests must inspect DB/queue/storage, active slots, reservation ledgers, and downstream calls for zero unauthorized effects. For async work, verify at the producer or via correlation IDs/reconciliation rather than assuming safety simply because no file appeared instantly.

### 22.2. Positive Controls

Never make a system "secure" by rejecting everything. Tests must verify legitimate users below thresholds, authorized tenants, and available worker slots still complete work within policy. These checks protect availability and catch overly aggressive rules before outage.

## 23. Reproducible Concurrency and Distributed Fault Testing

Firing 10,000 random requests tests load but rarely reproduces quota-deduction races reliably. For concurrency invariants, **control interleaving** at state reads and writes:

```text
Given: tenant remaining quota = 1 unit.
       API instances A and B both read state.

Step 1: Pause A and B right after loading quota.
Step 2: Release both concurrently.
Expected: at most one valid reservation succeeds.
          The other receives LIMITED or waits.
          Ledger shows no negative balance or duplicate cost events.
```

A deeper technique uses property/state-machine tests generating interleaved `reserve`, `retry`, `settle`, `cancel`, `expire`, and `reconcile` sequences, asserting total budget, state uniqueness, and documented overshoot limits.

### 23.1. Bounded Fault Injection

In safe environments, simulate:

- Quota service timeouts before/after committing reservations.
- Duplicate, out-of-order, or post-expiry settlement messages.
- Worker crashes while holding concurrency leases.
- Region A having local quota left when global quota is exhausted.
- Redis failovers dropping unreplicated writes or returning stale values.
- Policy version changes mid-request.
- Client retrying entire requests after dropped network responses.

Inspect both terminal outcomes and **states during the fault window**. A system that eventually reconciles accurately might still have permitted an expensive operation above a hard cap beforehand; when hard limits are invariants, eventual consistency alone is insufficient.

### 23.2. Property-Based Budget Tests

```text
For each tenant and generated sequence of operations:
  unique_settled_usage <= approved_budget + documented_tolerance
  no operation is settled more than once
  released_reservation cannot later be settled without valid transition
  unauthorized_operation cannot acquire a spendable reservation
  active_slots <= configured_global_and_tenant_caps
```

Specify initial conditions, idempotent replays, tolerance bounds, and model clocks. If a generator emits only schema-invalid requests returning 400, it never exercises quota logic; ensure generators traverse valid states and key failure paths.

## 24. Calibrating Thresholds Using Capacity and Real Behavior

Rate/quota thresholds should start with: **"How much work can the system sustain under our committed safety and quality targets?"** Follow this process:

1. Classify operations by execution path and consumed resources: cache, DB reads, DB writes, CPU, storage, network, third parties.
2. Measure costs at p50, p95, and p99 using representative data and request sizes—never benchmark only `GET /health`.
3. Determine max concurrency fitting DB connections, worker pools, queue age, memory, and provider limits.
4. Pick tenant/user budgets and global caps that curb noisy neighbors while serving normal legitimate traffic.
5. Rehearse bursts, counter-store outages, retry storms, and worker crashes; observe latency, errors, rejections, and budget states.
6. Run shadow/advisory mode where appropriate to measure thresholds prior to enforcement, **without replacing existing mandatory protections with shadow mode**.
7. Set evidence-backed guardrails and review post-rollout; "set and forget" thresholds go stale as workloads evolve.

### 24.1. Preliminary Capacity Calculation Example

Suppose an export pool has 8 worker slots, each job holds one slot and takes 40 seconds on average. Under a simplified model, steady-state throughput is **roughly** `8 / 40 = 0.2 jobs/second` when assumptions hold. That average guarantees neither p99 latency nor resource safety: job sizes vary, DBs are shared, and retries can spike actual runtimes. Therefore, combine **active-job concurrency caps**, **queue/age caps**, **per-tenant quotas**, and **input/output caps** rather than relying on average-throughput division as an absolute safety guarantee.

### 24.2. Distinguishing Hard Limits from Soft Limits

**Hard limits** guard mandatory invariants such as maximum spend, approved export bytes, or non-negotiable capacity ceilings. When unverifiable, avoid exceeding them. **Soft limits** serve UX/fairness and may allow brief monitored overages under tight bounds and approvals; never "soften" a core security control under operational pressure.

## 25. Rollout and Policy Change Governance

Rate-limit configuration changes impact customers as severely as code changes. Setting a limit to 1 req/min for the wrong tenant causes an availability incident; raising a global cap to unlimited strips abuse protection.

### 25.1. What Belongs in a Policy Record?

```yaml
# Design illustration, not executable YAML for a specific product.
id: reports-create-tenant
owner: api-platform-team
environment: production
operation: report.create
subject: verified_tenant
algorithm: token_bucket
capacity: 30
refill_per_minute: 10
max_concurrent_jobs_per_tenant: 2
cost_source: server_estimated
unknown_behavior: defer_sensitive_operation
max_queue_delay: policy_defined
rollback_owner: oncall-platform
review_due: policy_defined
```

Threshold values are illustrative; verify against capacity and product contracts before deployment. Real policies define **cost units**, relationships to global quotas, reset/expiry mechanics, approvers, and failure behavior. Never let consumers modify their own runtime thresholds via request payloads.

### 25.2. Phased Rollout Plan

| Phase | Action | Gate to Proceed |
| --- | --- | --- |
| Analysis | Inventory routes, costs, and baseline traffic | Zero missed API versions, workers, or direct paths |
| Definition | Document invariants, owners, thresholds, fallbacks | Clear threat model and policy |
| Testing | Unit, concurrency, fault, and load tests | Proves atomicity, fairness, no fail-open |
| Shadow mode (if apt) | Observe what policy would block without enforcing | Does not weaken existing controls |
| Canary | Enable enforcement for selected cohort | 429s, latency, queues, business errors within bounds |
| Expansion | Ramp coverage with guardrails | Global safety cap intact; minimal unintended tenant impact |
| Maintenance | Audits, alerts, threshold reviews, fallback drills | Assigned owners and incident readiness |

### 25.3. Who May Adjust Quotas?

Separate read, propose, approve, and apply roles—especially for policies affecting billing, sensitive data, or global capacity. A tenant admin may view their tenant's usage or request plan upgrades, but must never alter `global_limit` or disable other tenants' rules. Emergency overrides need scope, expiry, audit, and post-review. Never keep an uncontrolled `disable_all_limits` flag in production.

### 25.4. Rollbacks Must Never Open Bypass Paths

When a new policy falsely blocks legitimate users, roll back to a **previously verified safe policy version**, never to `unlimited`. During active overload, prioritize shedding high-cost features or pausing one operation per runbook; restoring unlimited intake can worsen the outage.

## 26. Incident Runbooks for Limiter or Quota Failures

### Scenario A: Redis / Counter Store Disruption

1. Classify affected paths: login, public API, exports, billing, or internal jobs.
2. Check whether the limiter returns `UNKNOWN`, how many policies failed over, and which fallback actually engaged.
3. Activate independent capacity guardrails (global concurrency/queue caps, circuit breakers) per tested runbook.
4. For sensitive/high-cost operations, defer or reject per design; never grant infinite budgets.
5. Investigate failover, clock skew, hot keys, traffic anomalies, and potential counter data loss.
6. Restore counter store, reconcile quota ledgers/reservations, and verify zero double-charging.
7. Run verification checks for `ALLOW/LIMITED/UNKNOWN` decisions post-recovery.
8. Conduct root-cause postmortem and update alerts, fallbacks, or load distribution.

### Scenario B: Suspected Leaked API Key Used for Bulk Exports

1. Verify anomalies using audits and trusted identity sources rather than relying solely on a single IP.
2. Restrict scopes or revoke/rotate credentials per incident severity; block at authn/authz and queues.
3. Halt new jobs; handle in-flight jobs, issued signed URLs/files, and post-export download paths.
4. Preserve evidence: request correlation IDs, principal, tenant, objects, bytes, policy version, timestamps.
5. Assess accessed/exported data, downstream costs, and any secondary credentials exposed.
6. Restore legitimate flows with fresh credentials/scopes; never fall back to suspected compromised credentials.
7. Tighten limits and abuse detection if investigation reveals policy gaps.

**Rate limits cannot recall already-transmitted data.** When leaks occur, remediate affected resources and granted permissions via incident response—not merely lowering requests per minute. Likewise, resetting quotas neither cancels in-flight jobs nor neutralizes compromised API keys.

## 27. Common Design Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Rate-limiting solely by IP | NAT users falsely blocked; distributed IPs evade | Edge IP signals + post-auth identity/tenant |
| Trusting client `X-Forwarded-For` | Attackers rotate limiter keys | Trust only configured proxy chains and protected ingress |
| Using body `tenant_id` as quota key | Drains victim's quota or evades limits | Derive tenant from server-verified context |
| Pricing all endpoints at `1 request` | Heavy queries/exports exhaust resources | Cost, payload, concurrency, and downstream budgets |
| Fixed window without burst control | Traffic spikes across window boundaries | Add token buckets, burst caps, or concurrency limits |
| Per-instance in-memory counters | Horizontal scaling multiplies effective quota | Shared counters or verified partitioned budgets |
| Non-atomic check-then-write | Two instances spend the same last token | Atomic reservations / CAS / transactions |
| Quota service error allows all requests | Guardrails vanish right when abused | Risk-based fallbacks preserving global hard caps |
| Quota service error rejects all APIs | Unnecessary self-inflicted outage | Classify endpoints; degrade safely |
| Rotating keys/users resets tenant limit | One tenant exceeds total budget | Aggregate tenant quotas alongside per-key limits |
| Client sends `cost=0` or `tier=premium` | Elevates resource privileges | Compute cost/tier server-side from trusted data |
| Skipping authorization while quota remains | IDOR/BOLA and data leaks | Authorization is an independent control |
| Retrying `POST` without idempotency | Spawns duplicate jobs and charges | Bind reservations/jobs to operation IDs |
| Limiting API only without limiting workers | Queues/jobs still overload backend | Backpressure, concurrency, and execution-time cost |
| Issuing download URLs before throttling | 429 fails to prevent side effects | Enforce admission prior to side effects, outputs, and storage |
| Exposing another tenant's exact quota | Leaks usage, enables enumeration | Authorize quota APIs; omit out-of-scope details |
| Testing only HTTP 429 | Unsure if DB/queue mutated anyway | Oracles verifying zero side effects and audits |
| Unaudited quota increases | Silent bypasses or capacity outages | Change control, owners, alerts, rollback criteria |

## 28. Hands-On Exercise: Fixing an Insecure Limiting System

### 28.1. Scenario

A SaaS platform serves 500 tenants. The gateway limits `100 requests/minute` by IP using per-pod in-memory counters across 12 pods in two regions. The gateway trusts client-supplied `X-Forwarded-For`, and clients can self-declare `plan=enterprise`. Every request deducts one token regardless of endpoint.

Tenants can call `POST /reports` to export up to 2 million rows; the endpoint creates the job immediately before checking quota. The report worker runs with credentials reading all tenants and zero concurrency limits. Client retries spawn duplicate jobs; download URLs last 24 hours. When Redis (planned as the new store) times out, developers propose `catch { return ALLOW; }` to protect availability. The team tracks only HTTP 429 counts and has no principal/tenant-scoped audits.

### 28.2. Requirements

1. Draw trust boundaries across client, edge, gateway, authn/authz, limiter, queue, worker, DB, and object storage.
2. List at least **ten attack paths or design flaws**, grouped by identity spoofing, bypass, capacity, quota consistency, fail secure, and data leakage.
3. Write at least **eight security invariants** covering access rights, resource caps, tenant fairness, and side effects.
4. Select limiting units for `GET /reports/{id}`, `POST /reports`, login, and GraphQL search; explain why thresholds differ.
5. Design multi-layer rules: global, tenant, API key, operation, concurrency, and output data; propose **purely hypothetical** threshold examples.
6. Choose algorithms for burst and monthly quotas; explain synchronization guarantees required across two active regions.
7. Propose a state machine for reservations, jobs, and settlements; show how retries avoid double-charging business quotas.
8. Design 429 responses, `Retry-After`, `UNKNOWN` handling, and counter-store partition behavior.
9. Write at least **12 negative tests**, covering spoofed IP/tier headers, tenant swapping, oversized batches, two requests racing on the last token, Redis outage, job replay, signed URLs, and invalid permissions.
10. List at least five metrics and one runbook for a tenant occupying 80% of worker slots or suspected API key compromise.
11. Draft a rollout plan covering canaries, guardrails, quota-change approvers, and pre-production stop conditions.

### 28.3. Reference Guidance

Replace easily evaded per-pod/IP counters with limits keyed by **trusted provenance** and server-side identity, combined with coarse edge throttling. Aggregate quotas must bind to verified tenants; enterprise tiers never bypass global safety caps. `POST /reports` must verify permissions before queuing, reserve budget idempotently, enforce concurrency/queue caps, and have workers recheck scope. Large reports need cost computed from validated parameters plus byte/row caps. When the limiter cannot decide, sensitive export paths never auto-permit; lightweight public endpoints may continue under controlled degradation. Disabling new jobs does not revoke existing signed URLs; manage download lifecycles independently. Acceptance must verify side effects, runtime rights, and budget consistency—not just HTTP 429.

## 29. Architecture Review and Verification Checklist

- [ ] Every API operation is classified by sensitivity, cost, and downstream resources.
- [ ] Rate limits, bursts, quotas, concurrency, and payload sizes are clearly distinguished.
- [ ] Inventory covers legacy routes/versions, batches, workers, webhooks, and direct call paths.
- [ ] Pre-auth and post-auth identities have trusted provenance; `X-Forwarded-For` is trusted only from configured proxies.
- [ ] Tenant, user, API key, role, tier, and cost derive from server-verified context.
- [ ] Limiters never replace authn/authz by actor, action, resource, tenant, and purpose.
- [ ] Policies enforce global caps, tenant fairness, and high-cost operation limits.
- [ ] Both bursts and sustained rates are controlled beyond IP-based fixed windows.
- [ ] Distributed counters/ledgers provide atomicity and consistency commensurate with impact.
- [ ] Multi-region operation, failover, clock skew, hot keys, key cardinality, and TTLs are addressed.
- [ ] Hard limits constrain batches, query complexity, pagination, CPU/memory/time, and output bytes.
- [ ] Sensitive exports/operations use reservations, idempotency, and settlement/reconciliation.
- [ ] Retry budgets, backoff, and jitter are enforced for both clients and internal services.
- [ ] Queues have bounded admission; workers have concurrency caps and leases/fencing where needed.
- [ ] No job/file/URL is created or billable downstream called prior to admission checks.
- [ ] Limiter `UNKNOWN` states have risk-aligned fallbacks and never become unlimited.
- [ ] 429/`Retry-After` responses follow a clear contract and leak no other tenants' quotas.
- [ ] Negative tests cover spoofed IP/tier/tenant, races, bypasses, last-token races, and duplicates.
- [ ] Fault injection covers timeouts, network partitions, failovers, worker crashes, and clock skew.
- [ ] Positive tests confirm valid requests still succeed without self-inflicted outages.
- [ ] Telemetry tracks ALLOW/LIMITED/UNKNOWN, queue depth, slots, latency, fairness, and budget mismatches.
- [ ] Logs exclude API keys, tokens, export contents, and excessive identifying attributes.
- [ ] Policy changes have owners, approvals, audits, canaries, guardrails, and safe rollbacks.
- [ ] Runbooks for limiter outages and suspected key leaks check impacts on old jobs/data.
- [ ] Every threshold and tolerance is justified by capacity/risk rather than convenient round numbers.

## 30. Key Takeaways

**Rate limits and quotas control resource consumption, not access rights.** A secure API design knows **who** is calling from a verified identity, **which action** they are permitted to perform, **which resource** is targeted, **how much it costs**, and **where** limits must be enforced. Short-term rate limits, periodic quotas, concurrency caps, input bounds, and downstream guardrails solve different problems and typically work together.

In distributed systems, the token-bucket formula is only step one. Ensure atomic updates, risk-appropriate budget consistency, idempotency on retries, job limits, and explicit behavior on limiter failures. Defense in depth and least privilege ensure one bypassed path cannot topple the system; fail secure ensures a cache failure never becomes "unlimited rights." Ultimately, a design is trustworthy only when negative tests, fault injection, audits, and live observability prove that **valid operations proceed within budget while unauthorized or over-limit requests stop before causing irreversible effects**.
