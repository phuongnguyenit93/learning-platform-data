# Rate Limiting

## Learning Objectives

After this lesson, you will be able to:

- Explain **rate limiting** as an **availability design** control that protects resource budgets and reduces the ability of a user, workload, or attacker to degrade the service.
- Distinguish **rate limits, quotas, concurrency limits, connection limits, request size limits, backpressure, load shedding**, and **capacity planning**; understand why they complement rather than replace one another.
- Select counting units, partition keys, refill rates, and burst capacities based on **SLOs, resource consumption, fairness, and trust boundaries**.
- Analyze **fixed window, sliding window, token bucket, and leaky bucket** algorithms; state their trade-offs in burst handling, memory cost, and distributed implementation.
- Place control layers across **edge, gateway, API, task execution points, queues/workers, and downstream services**, including when attackers try to bypass the gateway.
- Design limits by **IP, verified identity, tenant, API key, endpoint, action, and workload** while avoiding trusting self-asserted headers or unfairly penalizing users sharing a network.
- Handle **HTTP 429, Retry-After, timeouts, retries, idempotency, queues, and cancellation** without triggering retry storms or leaking extra information.
- Design **atomic/distributed rate limiting**, understanding eventual consistency, Redis/scripts, clock skew, hot keys, and the risk of a shared limiter becoming a single point of failure.
- Build a **threat model, test matrix, fault-injection plan, metrics, and checklist** to evaluate effectiveness and side effects before deployment.

## 1. What Is Rate Limiting, and What Does It Protect?

**Rate limiting** determines **how many units of activity a subject may perform within a time window**, according to a defined policy. For example, an API may allow a tenant to create at most a fixed number of export jobs per minute, or an authentication endpoint may cap credential checks per account and access source.

Beyond stopping attacks, rate limiting allocates **finite resources** fairly among legitimate principals, reduces the chance of a large tenant monopolizing workers, and helps systems preserve predictable operational behavior under rising load.

Within the **Secure Design Principles** module, rate limiting supports:

1. **Availability:** reduces risk of exhausting CPU, memory, connections, disk I/O, database pools, queues, or external service quotas.
2. **Attack-surface reduction:** shrinks how often an actor can invoke expensive operations, notably exports, search, password guessing, and data-returning APIs.
3. **Least privilege / minimized sharing:** bounds how much shared resource a single caller can consume—yet never replaces authorization.
4. **Defense in depth:** layered limits so a single gap at the gateway does not expose the DB or workers completely.
5. **Fail secure:** limiter or dependency failures must never turn into an uncontrolled default-open privilege path.

> **Core point:** Rate limiting controls **velocity and consumption budgets**, not proof that a user is allowed to access a resource. A request within quota still requires authentication and authorization.

### Opening Scenario

A multi-tenant invoicing SaaS lets tenants search and export reports. One tenant fires 10,000 export requests within seconds. Each request creates a job, reads thousands of DB rows, writes a ZIP file, and calls object storage.

Without limits, the queue swells, DB connections run dry, workers saturate CPU, and other tenants cannot download invoices.

A secure solution is more than "block 10,000 requests." You must establish:

- Has the tenant been **accurately** identified?
- Which operations actually consume heavy resources?
- Can limits be **enforced before creating a job**?
- Are **concurrent in-flight** limits needed in addition to requests/minute?
- On `429`, do clients **retry under control**?
- If the Redis store holding counters fails, what behavior avoids becoming allow-all or needlessly halting every endpoint?

## 2. Rate Limits vs. Quotas, Concurrency, and Backpressure

Misusing terminology leads to guarding the wrong resource.

| Mechanism | What it bounds | Example | Key reminder |
| --- | --- | --- | --- |
| **Rate limit** | Activity volume per unit time | 20 requests/sec/user | Controls velocity; may permit bursts |
| **Quota** | Cumulative consumption over a period | 10 GiB exported/tenant/month | Does not stop multi-second bursts alone |
| **Concurrency limit** | Simultaneously active/running tasks | Max 3 running exports/tenant | Protects pools/CPU/workers; requires slot release |
| **Connection limit** | Open network connections | 50 concurrent connections/client | Useful prior to HTTP parsing or DB access |
| **Size/complexity limit** | Size or cost of a single request | Upload <= 50 MiB, query depth <= 8 | Even one request can be a DoS |
| **Queue capacity** | Waiting jobs | Max 1,000 pending jobs | Prevents unbounded queue growth |
| **Backpressure** | Signals upstream to slow based on downstream load | Pause admission when workers saturate | Requires signaling and compliant retry behavior |
| **Load shedding** | Rejects or drops lower-priority load under saturation | Drop non-essential endpoints | Protects critical paths |
| **Timeout/deadline** | How long a resource can be held | DB query max 2 seconds | Does not replace arrival velocity caps |
| **Circuit breaker** | Stops calling failing/overloaded dependencies | Temporarily trip slow provider | Protects dependencies and local resources |
| **Autoscaling** | Scales execution capacity up/down | Add workers under load | Does not stop unbounded usage or runaway bills |

**Example:** a 100 requests/minute limit cannot stop 100 simultaneous requests from launching 100 ten-minute jobs. That calls for **rate limits + concurrency limits + quotas + bounded worker pools**.

### Three Budgets to Verify Regularly

```text
Admission budget:
  How many requests are admitted within a time window?

Execution budget:
  How many tasks are running, and how much CPU/DB/IO do they consume?

Total consumption budget:
  How much resource does a tenant/actor consume over a period?
```

A design having only an admission budget without an execution budget can still be overwhelmed by expensive requests.

## 3. Threat Model: Defending Against Whom, Protecting Which Assets?

Rate limiting works best once you identify **load sources**, **exhaustible targets**, and **acceptable blast radius**.

### Threat Actors

- **Legitimate clients:** heavy peak-hour usage or buggy retry configurations.
- **Noisy-neighbor tenants:** legitimate tenants over-consuming shared resources.
- **Unauthenticated bots:** flooding public endpoints.
- **Authenticated attackers:** cycling through multiple tokens or accounts to evade per-credential limits.
- **Distributed attackers:** spreading traffic across many IPs, devices, or network origins.
- **Buggy internal workloads:** tight retry loops or jobs spawning unbounded child jobs.
- **Asymmetric-cost attackers:** small requests triggering complex queries, OCR, KMS, email, or massive exports.

### Protected Assets and Targets

| Asset | Exhaustion mode | Outcome to prevent |
| --- | --- | --- |
| API CPU and memory | Payload parsing, serialization, crypto verification | Worker exhaustion / dropping legitimate requests |
| Database | Connections, queries, locks, I/O | Cascading timeouts, deadlocks |
| Login service | Password hashing, MFA providers | Authentication DoS or password guessing |
| Search/index | Overly broad queries, wildcards, deep pagination | Search outage for peer tenants |
| Object storage | Read/write throughput, signed URL issuance | Cost spikes, exhausted provider limits |
| Queues | Pending jobs, DLQs, retries | High latency, unintended data retention |
| Export/OCR workers | CPU, RAM, temp disk | Legitimate jobs starved |
| Email/SMS/providers | Mass sending | Rising costs, hitting third-party caps |
| KMS/signing services | Excessive signing/decryption | Security-critical operations slowed |
| Audit/logging | Event floods and high cardinality | Lost security telemetry or memory exhaustion |

**Limits must align with the true bottleneck**, not merely raw request counts. A search scanning a million rows should not share the same "cost" as a simple health check.

## 4. Setting Objectives Before Picking Numbers

No universal "60 requests/min" rule fits every product. Policies must stem from:

1. **SLOs:** target latency and success rates for critical flows.
2. **Capacity tests:** actual CPU, DB, I/O, memory, and storage cost per operation type.
3. **Fairness:** how much shared capacity one tenant may occupy.
4. **Legitimate peaks:** batch uploads, end-of-day settlement, monthly accounting runs.
5. **Risk profile:** login/password reset, full-data exports, KMS signing, public APIs.
6. **Retry behavior:** whether client SDKs auto-retry and use exponential backoff/jitter.
7. **Operations:** safe monitoring and rollback if policies trigger false positives.
8. **Key trustworthiness:** whether users, tenants, and real workloads are reliably distinguishable.

### Illustrative Budget Math

Suppose the backend reliably handles about **200 work units/sec** under test configuration. Reading metadata costs 1 unit; creating an export request costs 20 units *estimated admission cost*, excluding downstream worker time.

Granting all 200 units to one caller risks starving others. A starting policy can reserve budget for critical paths, cap per-tenant consumption, and enforce a hard export concurrency ceiling.

**This is a qualitative example**, not proof of production capacity. Real costs vary with dataset size, cache hit rates, query shapes, and dependency slowdowns.

### Evidence-Backed Policy Example

```yaml
# Illustrative policy; DO NOT copy numbers blindly to production.
resource: invoice-export
scope: verified-tenant
budget:
  admission:
    algorithm: token-bucket
    refill_per_minute: 6
    burst_capacity: 3
    request_cost: 1
  concurrency:
    max_running_jobs: 2
  queue:
    max_pending_jobs: 10
failure_policy:
  on_authorization_error: deny
  on_limit_store_unavailable: protected-cap-or-reject
owner: billing-platform
evidence:
  - load-test
  - cross-tenant-isolation-test
  - limiter-outage-test
```

Numbers only illustrate policy structure; validate against real demand, including large tenants with legitimate batch needs.

## 5. Choosing Limit Keys: Who Spends the Budget?

The **key** determines which requests share a counter. Picking the wrong key either lets attackers bypass limits or harms innocent users.

| Key | When to use | Risks/considerations |
| --- | --- | --- |
| **Source IP** | Pre-auth layer; dampen general single-source floods | NAT/shared IPs, proxies, botnets, IPv6 rotation |
| **Verified principal/user ID** | Bound per-user actions post-authn | Attackers create multiple accounts; legitimate users hold multiple devices |
| **Verified tenant ID** | Multi-tenant SaaS resource fairness | Large tenants need tailored quotas; one user can exhaust the whole tenant's share |
| **API client/credential ID** | Partner APIs with dedicated keys | Key rotation/multiplication to evade; never log raw credentials |
| **Workload identity** | Internal APIs / service-to-service | A service acting on behalf of many users needs extra job/tenant scoping |
| **Action/route class** | Search, login, export have unequal costs | Self-declared routes, alternate-path bypass |
| **Target account** | Guard against password/MFA brute forcing | Attackers may try locking out a victim's account |
| **Resource ID** | Prevent excessive writes to one object | Attackers distribute load across many objects |
| **Global pool** | Protect overall service capacity | Unfair if used as the sole limit |
| **Composite key** | Tenant + action, user + route, workload + downstream | Keep keys safe, bounded cardinality, namespaced |

### Distinguishing Verified Sources from Client-Asserted Claims

```text
Do not trust as authority keys:
  request.headers["X-Tenant-Id"]
  request.json["userId"]
  request.headers["X-Forwarded-For"] from clients outside the boundary
  request.json["isAdmin"]

More trustworthy once verified:
  authenticated_principal.subject_id
  authoritative_membership.tenant_id
  verified_workload.service_id
  trusted_gateway_client_ip (per explicit proxy chain config)
```

If using `X-Forwarded-For`, accept it only across a **trusted proxy chain** and strip/block spoofed headers at the outer perimeter. Attackers can forge headers if the application trusts raw client headers directly. Verify IPv4/IPv6 normalization and multi-hop parsing.

### IP Is Not User Identity

Many users share NAT IPs in offices, campuses, or mobile networks; aggressive IP rate limits cause **collateral DoS**. Conversely, botnets span many IPs effortlessly. Pair **edge IP controls** with **post-auth user/tenant budgets** instead of treating IP as individual proof.

For IPv6, limiting `/128` addresses individually is easy to bypass by rotating addresses, whereas grouping too broad a prefix impacts many users. Base grouping on actual network topology and testing rather than assuming every `/64` is one actor.

## 6. Fixed Window Algorithm

A **fixed window counter** divides time into fixed buckets, such as calendar minutes. Each key gets up to N requests within the current window.

### Example

```text
Limit: 100 requests / calendar minute / key

12:00:00 to 12:00:59  -> max 100
12:01:00 to 12:01:59  -> resets to max 100
```

**Pros:** simple, minimal state, easy to implement using counters with TTLs.

**Cons:** *boundary burst*. A caller can send 100 requests right at the end of 12:00 and 100 more right at the start of 12:01—landing **nearly 200 requests in a tiny span** without violating either window.

```mermaid
flowchart LR
    A["12:00:59: 100 req"] --> B["Window boundary"]
    B --> C["12:01:00: 100 req"]
    C --> D["Nearly 200 req in a short span"]
```

Avoid fixed windows if downstream **cannot tolerate boundary bursts** without concurrency caps or supplementary controls.

## 7. Sliding Window

**Sliding window** tracks request volume over a moving interval—such as the *past 60 seconds*—instead of fixed calendar boundaries.

### Common Variants

| Variant | Mechanism | Pros | Trade-offs |
| --- | --- | --- | --- |
| **Sliding log** | Stores each request timestamp, evicting expired entries | Accurate count over the window | Memory/CPU scales with request volume |
| **Sliding window counter** | Weights current and previous fixed window counts by elapsed overlap | Lower cost, smooths boundaries | Approximate; test edge-case bursts |
| **Bucketed window** | Divides window into fine sub-buckets and sums active buckets | Balances accuracy and cost | Small quantization error at bucket edges |

A common approximation:

\[
estimated = count_{current} + w \times count_{previous}
\]

Where \(w\) is the remaining overlap fraction of the prior window given current progress into the new window. **This formula is an approximation**, not an exact per-request log.

### What to Verify

- Are counters updated **atomically** when multiple instances touch the same key?
- Across multiple nodes/regions, what is the authoritative time source?
- How do state size and cleanup behave if an attacker generates massive key cardinality?
- What happens if state is lost on restart or cache eviction?
- Does approximation error impact SLOs or protection of sensitive endpoints?

## 8. Token Bucket: Sustained Rate and Burst Allowance

**Token bucket** is widely chosen when short bursts should be allowed while enforcing a long-term average rate.

Each key tracks:

- **Capacity \(B\):** maximum tokens accumulated.
- **Refill rate \(r\):** rate at which tokens regenerate over time.
- **Cost \(c\):** tokens spent per request/action.
- **Current tokens \(T\):** tokens available at evaluation time.

When a request arrives at time \(t\), after adding refill since the last update:

\[
T_{new} = \min(B, T_{old} + r\Delta t)
\]

Admit only if \(T_{new} \ge c\). Deduct \(c\) if admitted; otherwise reject or delay per contract.

### Illustrative Example

```text
B = 20 tokens
r = 5 tokens/second
c = 1 token/request

After sufficient idle time: bucket holds up to 20 tokens.
40 requests arrive simultaneously:
  20 requests may be admitted immediately
  20 remaining requests are rejected/delayed
  (assuming atomic updates, same key, and negligible refill during burst)
```

**Do not confuse a burst of 20 with 20 requests per second**: the bucket accumulates up to \(B\) tokens while long-term refill stays at \(r\). It also does not guarantee active concurrent workers remain <= 20; admitted requests can run for a long time.

### Weighted Token Costs

Not all requests cost the same:

```text
read_metadata        cost = 1
search_small         cost = 2
search_complex       cost = 5
request_export       cost = 10
download_large_file  cost = usage-dependent policy
```

Costs can reflect payload size, complexity, or projected work. **Never take cost from a client-supplied field**. Cap maximum per-request cost and adjust accounting once actual cost is known; avoid letting attackers declare a request light while triggering heavy execution.

### Avoiding Clock Risks

An in-process token bucket can use a **monotonic clock** for elapsed intervals. In distributed systems across nodes with skewed clocks, shared stores require consistent time semantics, atomic updates, and zero trust in client timestamps.

## 9. Leaky Bucket and Request Pacing

**Leaky bucket** represents queueing incoming load into a bounded "bucket"/queue and **draining/forwarding at a steady pace**, or pacing dispatches on a smooth schedule.

| Algorithm | Burst behavior | Best fit |
| --- | --- | --- |
| Fixed window | Strong bursts at boundaries | Simple APIs tolerant of bursts |
| Sliding window | Smooths total counts across rolling windows | Strict adherence to "N per 60s" |
| Token bucket | Allows bursts up to stored tokens | APIs needing snappy short bursts |
| Leaky bucket/pacing | Smooths execution rate | Downstreams requiring steady arrival flow |
| Concurrency semaphore | Caps simultaneous tasks | Long tasks, DB pools, OCR/exports |

Do not confuse **request-counting** algorithms with **physical queueing**. If implementing a leaky bucket with a real queue, enforce **capacity, deadlines, and cancellation**; otherwise attackers can bloat the queue indefinitely, inflating latency and memory even though the drain rate is capped.

### Choosing by Objective

- Want flexibility for small bursts: token bucket.
- Need tight bounds over a sliding window: sliding log/window.
- Want simplicity/low state and tolerate boundary bursts: fixed window.
- Need to smooth downstream load: pacing/leaky bucket with a bounded queue.
- Need to prevent long-task saturation: **concurrency cap** alongside rate limits.

**No single algorithm solves distributed DDoS or resource exhaustion alone.** Match to real bottlenecks, threat models, and operational cost.

## 10. Multi-Layer Rate Limiting

Secure architectures typically enforce **multiple admission decisions** serving distinct goals.

```mermaid
flowchart TD
    C["Client / bot / tenant"] --> E["Edge: network/IP/connection controls"]
    E --> G["Gateway: route + verified client policy"]
    G --> A["API: verified user/tenant + action cost"]
    A --> P{"Authn/authz + business state"}
    P -->|"DENY"| R["Reject with no side effects"]
    P -->|"ALLOW"| J["Job admission + tenant queue quota"]
    J --> W["Worker: concurrency + resource budget"]
    W --> D["DB / storage / provider limits"]
    E -.-> OBS[("Minimal telemetry/audit")]
    A -.-> OBS
    W -.-> OBS
```

### Layer 1: Edge/Network

Blocks excessive connections, obviously malformed requests, traffic floods, and part of IP-level abuse before reaching costly logic. Protects **TLS handshakes, HTTP parsing, upload bytes**, and public endpoints. Against large DDoS attacks, upstream network/CDN/provider mitigation remains vital; application limiters alone saturate before counting.

### Layer 2: Gateway/API

Applies route/action policies per verified user/tenant/API client and protects user-level fairness. Must **prevent gateway bypass via direct origin access or legacy endpoints**.

### Layer 3: Application/Domain

Limits business actions such as bulk exports, download-link issuance, account creation, and password resets; checks authorization, state, idempotency, and projected cost.

### Layer 4: Queue/Worker

Stops a tenant from creating unlimited pending/running jobs; workers enforce CPU, memory, temp-disk, and provider caps. Retries and cron jobs need separate budgets where appropriate.

### Layer 5: Dependencies

Bounds connections/queries, bulkheads, and timeouts toward DBs, search, KMS, and third parties to prevent cascading failures. Keep shared dependency pools from being drained away from critical paths.

**Gateway rate limiting alone is insufficient** if workers hold unscoped storage access or public bypass routes exist. Rate limits guard capacity, while **non-bypassability and complete mediation** ensure every sensitive path is guarded.

## 11. Ordering Identity, Authorization, and Rate Limits

No single ordering fits every layer. Unauthenticated requests must be throttled **before costly verification steps**, yet user/tenant budgets become trustworthy **only after identity verification**.

### Two Complementary Paths

```text
Pre-auth:
  connection/IP/route budget
  request size and body limits
  parser/authn cost defense
  authenticated identity is not yet available

Post-auth:
  verified principal + tenant/action budget
  object/action authorization
  job/concurrency and downstream budgets
```

### Design Warnings

- Never treat client-supplied `username` or `tenantId` as **authority**. In login abuse prevention, the target account can serve as a **risk signal**, yet beware attackers deliberately locking victims out.
- Never charge a client-supplied tenant's quota before verifying membership—otherwise attackers can lock out victim tenants.
- Never skip object-level authz just because a request still has tokens in its bucket.
- Never let an unauthorized user perform a sensitive action "because they have quota left."
- Do not design endpoints so attackers can infer **user/resource existence** unnecessarily from differing rate limits or responses.

### Layers Are Not Always Fully Independent

If both gateway and API rely on the exact same Redis cluster for every counter and policy, a cluster outage takes down multiple layers together. **Defense in depth** should factor in **failure domains**: conservative local edge caps, API admission, worker concurrency, and dependency quotas need sensible independence.

## 12. Defending Against Credential Stuffing Without Self-Inflicted Account Lockout DoS

Login, OTP, password reset, and MFA endpoints carry special risk: attackers can rotate IPs or target **victim account identifiers** to lock out real users.

### Multi-Signal Approach

- Per-source/IP budget at the edge to absorb obvious floods.
- Per-account/identity-target signal in the backend to spot unusual failure spikes.
- Per-device/client fingerprint *when privacy and engineering policies allow*, never treating fingerprints as absolute identity.
- Progressive friction/risk challenges per policy instead of permanent hard lockouts easily abused.
- Bound the cost of password hashing, MFA providers, and reset emails/SMS.
- Keep responses consistent enough to avoid clear **account enumeration**.
- Separate infrastructure-protecting rate limits from account lockout policies; monitor false positives.
- Avoid allocating unbounded counter records for arbitrary fake usernames sent by attackers.

### Example of a Flawed Rule

```text
Bad:
  On 5 failed logins for username "victim@example.test"
  -> lock all logins for victim for 24 hours, regardless of source.

Risk:
  An attacker repeatedly sends 5 wrong passwords to DoS the victim's account.
```

Designs can combine **conditional cooldowns, step-up challenges, multi-dimensional rate limits, targeted-account detection, and secure recovery paths** aligned with the real threat model. No fixed magic threshold eliminates abuse on its own.

## 13. HTTP 429 and Retry-After: The Server–Client Contract

In HTTP APIs, **429 Too Many Requests** is the standard status when a client exceeds request limits. The server **may** send a `Retry-After` header indicating how long to wait before retrying.

Illustrative example:

```http
HTTP/1.1 429 Too Many Requests
Content-Type: application/problem+json
Retry-After: 5
Cache-Control: no-store

{
  "type": "about:blank",
  "title": "Too Many Requests",
  "status": 429,
  "detail": "Request budget exceeded; retry later.",
  "requestId": "req-opaque-44"
}
```

**This is a sample contract**, not a mandate that every 429 wait 5 seconds. `Retry-After` can carry integer seconds or an HTTP-date per HTTP semantics; clients must validate values, apply their own retry bounds, and never loop forever.

### Distinguishing 429 from Other Statuses

| Status | Design meaning | What to avoid |
| --- | --- | --- |
| **401 Unauthorized** | Missing or invalid authentication credentials per HTTP contract | Using 429 for every identity error |
| **403 Forbidden** | Caller lacks permission for the action/resource | Granting extra quota to bypass authz |
| **429 Too Many Requests** | Client exceeded request/admission limits | Returning 429 while still creating the job/side effect |
| **503 Service Unavailable** | Service or dependency temporarily unavailable or overloaded | Using 429 to mask every infrastructure failure |
| **408 / application timeout** | Task failed to finish within deadline | Auto-retrying without idempotency |
| **202 Accepted** | Job admitted for async processing | Equating acceptance with completed execution |

**Note:** both 429 and 503 may include `Retry-After` depending on context. During general system overload, 503 describes state more accurately than blaming a single "over-quota user." Avoid leaking exact defensive configuration details unless needed by clients.

### Auxiliary Quota Headers

APIs may expose **limit, remaining, and reset** headers per their chosen contract and implementation. Do not assume any single header set or format is universally mandatory. Exposing remaining counts helps SDKs back off cleanly, yet overly granular hints can help attackers probe boundaries.

## 14. Client Retries: Do Not Turn 429 Into a Retry Storm

Rate limiting works only when clients **do not respond by immediately retrying repeatedly**.

### Proper Client Behavior

1. On 429, inspect `Retry-After` if present and valid.
2. Apply **exponential backoff** and **jitter** to desynchronize clients.
3. Enforce a **maximum retry budget** and deadline; never retry infinitely.
4. Retry only operations whose semantics permit it; distinguish idempotent from non-idempotent operations.
5. For `POST` commands creating jobs/payments, attach an **idempotency key** and duplicate-protection contract.
6. Honor cancellation and deadline propagation; avoid spawning orphaned jobs.
7. Track total attempts including retries, not just direct user-initiated requests.

### Retry Storm

```mermaid
sequenceDiagram
    participant C as 100 clients
    participant API as Rate-limited API
    participant D as Downstream
    C->>API: Burst requests
    API-->>C: 429 Retry-After: 1
    Note over C: If every client retries at the exact same second
    C->>API: Synchronized burst 1 second later
    API-->>C: Another 429 / overload
    Note over C: Backoff + jitter + bounded retries reduce synchronization
```

### Idempotency Does Not Replace Rate Limiting

An idempotency key on `POST` prevents **creating duplicate resources** on retry, yet attackers can still flood distinct keys to burn capacity. You need **admission budgets + idempotency + queue/concurrency control**, not just one of the three.

## 15. When to Deduct Budget: Before or After the Action?

This subtle choice affects both security and correctness.

### Options

| Strategy | Advantage | Risk |
| --- | --- | --- |
| **Reserve before work** | Blocks cost before resource consumption | Requires clean refund/release if later steps fail |
| **Charge after success** | Bills only completed tasks | Attackers trigger infinite expensive errors for free |
| **Charge estimated cost** | Protects admission for expensive queries/jobs | Needs accurate estimation and error bounds |
| **Charge actual cost after run** | Fair to real consumption | Insufficient against pre-execution overload |
| **Two-phase reserve + reconcile** | Safe admission with fair accounting | Complex; must guard against double charges/rollbacks |

**For expensive endpoints**, **pre-execution admission protection** is usually mandatory, followed by accurate state-driven quota accounting.

### Authn/Authz and Error Costs

Unauthorized requests are not free. Attackers can abuse 401/403 responses to burn CPU or database lookups via floods of invalid calls. Budget **authentication attempts, invalid requests, policy evaluations**, and sensitive actions separately—while never letting untrusted user input act as a key that locks out another user's account.

### When Consumption Differs from Estimates

If a limiter reserved 10 tokens yet the client disconnected before execution started, returning tokens may fit the contract. However, **never issue unrestricted refunds based on client behavior**, as attackers could send and intentionally abort requests to consume parsing/verification CPU for free.

## 16. Concurrency Limits and Queues for Long-Running Tasks

Export/OCR tasks can run for minutes. A per-minute rate limit does not directly cap simultaneous running jobs.

### Two-Tier Model

```text
Admission:
  Token bucket per verified tenant/action

Queue:
  Max pending jobs per tenant, global capacity

Execution:
  Max running jobs per tenant and per worker pool
  CPU/memory/temp disk budgets
  Provider/DB connection caps

Completion:
  Release concurrency slot exactly once per execution generation
  Commit outcome and cleanup scratch
```

### Illustrative State Machine

```mermaid
stateDiagram-v2
    [*] --> REQUESTED
    REQUESTED --> REJECTED: insufficient admission budget
    REQUESTED --> PENDING: reservation succeeded and job persisted
    PENDING --> RUNNING: claim concurrency slot
    PENDING --> CANCELLED: valid cancellation
    RUNNING --> COMPLETED: commit result
    RUNNING --> FAILED: terminal error
    RUNNING --> RETRY_PENDING: retry per policy
    RETRY_PENDING --> PENDING: new job generation
    RUNNING --> CANCELLED: fenced cancellation
    COMPLETED --> [*]
    FAILED --> [*]
    CANCELLED --> [*]
    REJECTED --> [*]
```

**Critical execution rule:** concurrency slots must never leak forever after worker crashes, yet must never release early while two workers execute the same job. Use leases, heartbeats, fencing, durable state, and reconciliation as supported by your infrastructure.

### Avoiding Head-of-Line Blocking

A single global FIFO queue can let tenant A's huge jobs stall tenant B's short jobs. Consider **per-tenant queues, weighted fair scheduling, controlled priorities**, and real resource caps. High priority never lets one tenant break global caps or seize every worker.

## 17. Redis/Distributed Limiters: Atomicity and Error Bounds

A single-process implementation can keep token buckets in memory behind local locks. With multiple API replicas, per-replica counters multiply allowed bursts **by the replica count** unless intentionally designed that way.

### Common Race Condition

```text
Remaining = 1

API replica A: GET remaining -> 1
API replica B: GET remaining -> 1
A: SET remaining -> 0, allow
B: SET remaining -> 0, allow

Result: 2 requests admitted when only 1 token existed.
```

A shared backend must perform **read–refill–decide–decrement** atomically on the same key, e.g., via transactions or server-side scripts with matching semantics. Non-atomic `GET` then `SET` is insufficient.

### What Redis Does and Does Not Guarantee

Redis stores state and supports **atomic scripts/operations on a single primary**. Still, check:

- Persistence, failover, and replica semantics: updates may be lost or unavailable depending on configuration.
- Multi-region: routing every check to one region adds latency; splitting state per region permits **over-admission**.
- Hot keys: global or popular tenant keys can overload one shard.
- Key cardinality: attackers generating endless fake users/IPs/keys exhaust RAM.
- TTLs: state need not live forever; eviction or restarts require a failure policy.
- Time source: API hosts have clock skew; define an authoritative time source and monotonicity.
- Atomic scripts: prevent **negative balances, clock rollbacks**, and config-wiping bugs.

**Do not claim Redis is "globally exact" solely because each script is atomic.** Local atomicity and cross-region consistency are distinct properties.

### Limiter Guarantee Spectrum

| Deployment style | Pros | Error or weakness |
| --- | --- | --- |
| Per-process local bucket | Very fast, minimal dependencies | Total admitted rate scales with replicas |
| Shared regional limiter | Tightly tracks regional budget | Regional outage / hot keys |
| Region-allocated quotas | Avoids cross-region round-trips | Can exceed global cap during reallocation |
| Central authoritative limiter | Most centralized decision-making | Latency, availability, and central bottleneck |
| Hierarchical limits | Local edge cap + shared tenant budget | Must manage two thresholds, drift, and faults |

Choose the **required level of precision**. A public read endpoint might accept slight over-admission to prioritize availability, whereas payments or costly jobs need stronger durable reservations.

## 18. Python Example: Illustrative Token Bucket

This snippet illustrates the arithmetic and **assumption testing**. It is **not** a distributed production limiter—it lacks cross-process coordination, TTL/IAM, and HTTP framework integration.

### Local Bucket with Monotonic Clock

```python
from dataclasses import dataclass
from threading import Lock
from time import monotonic
import math


@dataclass(frozen=True)
class LimitDecision:
    allowed: bool
    remaining: float
    retry_after_seconds: float


class TokenBucket:
    def __init__(self, capacity: float, refill_per_second: float):
        if capacity <= 0 or refill_per_second <= 0:
            raise ValueError("positive capacity and refill required")

        self.capacity = float(capacity)
        self.rate = float(refill_per_second)
        self.tokens = float(capacity)
        self.last_update = monotonic()
        self._lock = Lock()

    def admit(self, cost: float = 1.0, *, now=None) -> LimitDecision:
        if not math.isfinite(cost) or not (0 < cost <= self.capacity):
            raise ValueError("invalid request cost")

        current = monotonic() if now is None else float(now)
        if not math.isfinite(current):
            raise ValueError("invalid time")

        with self._lock:
            # Never refill negative tokens if an injected clock moves backward.
            elapsed = max(0.0, current - self.last_update)
            self.tokens = min(
                self.capacity, self.tokens + elapsed * self.rate
            )
            self.last_update = max(current, self.last_update)

            if self.tokens >= cost:
                self.tokens -= cost
                return LimitDecision(True, self.tokens, 0.0)

            deficit = cost - self.tokens
            retry_after = deficit / self.rate
            return LimitDecision(False, self.tokens, retry_after)
```

### Properties of the Example

- Uses a `Lock` to prevent races across threads **within the same process**.
- Uses `monotonic()` instead of wall-clock time for local elapsed intervals.
- Restricts `cost` to positive values not exceeding capacity so no single request is permanently starved.
- Separates **burst capacity** from **long-term refill rate**.
- Rejected requests spend zero tokens, though they still incur pre-limiter processing cost.
- `retry_after_seconds` estimates wait time given current bucket state; it **does not guarantee** the next attempt succeeds under contention.

### Security Limitations to Note

- A `key -> TokenBucket` dictionary must enforce a **key cardinality cap, TTL/eviction, and concurrency control**; never let attackers allocate infinite keys.
- Separate instances maintain separate buckets; service-wide enforcement requires a shared store or justified partitioned budgets.
- Passing `now` is solely for test injection; production must never accept client-supplied `now`.
- Never treat an in-memory bucket as durable proof for **billing quotas** across restarts.
- Never emit raw floating-point `Retry-After` values to HTTP headers without rounding/policy formatting.
- Authorization must still run; `admit=True` never grants read access to an object.

### What Else Does a Real API Need?

```text
trusted identity -> normalized rate-limit key
  -> choose route/action cost
  -> local or distributed admission
  -> authz and domain invariants
  -> guarded side effect / job reservation
  -> 429 (when exceeded) + bounded retry information
  -> minimal telemetry

Important:
  endpoint authentication, authorization and storage scoping
  remain separate from the rate-limit decision.
```

## 19. Unit Testing the Token Bucket

These examples assume `TokenBucket` above is imported in the test environment. Do not expect them to run verbatim in arbitrary repositories without matching module/fixture layout.

```python
import pytest


def test_bucket_allows_initial_burst_only_up_to_capacity():
    bucket = TokenBucket(capacity=3, refill_per_second=1)
    t = bucket.last_update

    assert bucket.admit(now=t).allowed
    assert bucket.admit(now=t).allowed
    assert bucket.admit(now=t).allowed

    denied = bucket.admit(now=t)
    assert not denied.allowed
    assert denied.remaining == pytest.approx(0.0)
    assert denied.retry_after_seconds == pytest.approx(1.0)


def test_bucket_refills_up_to_capacity():
    bucket = TokenBucket(capacity=2, refill_per_second=2)
    t = bucket.last_update
    assert bucket.admit(now=t).allowed
    assert bucket.admit(now=t).allowed

    denied = bucket.admit(now=t)
    assert not denied.allowed

    assert bucket.admit(now=t + 0.5).allowed
    assert bucket.admit(now=t + 0.5).allowed is False
    # To avoid order confusion: after the two initial tokens,
    # 0.5 seconds refills only 1 token.


def test_bucket_rejects_nonfinite_or_oversized_cost():
    bucket = TokenBucket(capacity=3, refill_per_second=1)
    for cost in (-1, 0, float("nan"), float("inf"), 4):
        with pytest.raises(ValueError):
            bucket.admit(cost=cost)


def test_bucket_refill_is_capped():
    bucket = TokenBucket(capacity=5, refill_per_second=1)
    t = bucket.last_update

    assert bucket.admit(cost=5, now=t).allowed
    assert not bucket.admit(now=t).allowed

    later = bucket.admit(cost=5, now=t + 1000)
    assert later.allowed
    assert later.remaining == pytest.approx(0.0)
```

**Note:** these tests cover a single instance. Real distributed tests must verify **atomicity under 100 concurrent requests on the same key**, replica scaling, failover, clock skew, and global ceilings. Never cite bucket unit tests as proof that a production API is protected.

## 20. Distributed Policy: Key Space, State, and IAM

A shared limiter must protect its own counter store, because that store acts as an **availability control plane**.

### Namespaced Key Model

```text
rate:<environment>:<policy_revision>:<scope_type>:<opaque_scope_id>:<action>

Logical example:
  rate:prod:p12:tenant:tenant-A:invoice-export

Avoid:
  rate:<raw-user-email>:<raw-authorization-header>
```

If using hashed or pseudonymous IDs to keep emails out of Redis keys/logs, weigh linkability risks, key management, and cardinality. An unguessable key ID **does not replace access control** on Redis itself.

### Limiter Store Permissions

- APIs/workloads may access only their required key namespaces.
- Never allow clients or low-trust services to run `FLUSHALL`, alter limit configs, or delete another tenant's counters.
- Separate policy-administration identities from checker/producer identities by risk.
- Audit significant threshold changes without logging raw credentials or unnecessary full user IDs.
- Configure deliberate TTLs/eviction; never let storage exhaustion become a bypass path.
- Monitor hot keys, new keys/sec, memory usage, and atomic operation latency.
- If policies update dynamically, enforce versioning, ownership, approvals, and tested rollbacks.

### Policy Drift

If the gateway enforces 10 req/s while the application enforces 10 req/min from outdated docs, behavior becomes unpredictable. Maintain a **single authoritative policy source with versioning and change control**, plus contract tests catching drift across layers.

## 21. When the Limiter Fails: Fail-Open or Fail-Closed?

This is a **security and availability** decision with no blanket answer for every endpoint.

If Redis fails and all requests are allowed, attackers can exploit the limiter outage to generate heavy load. If all requests are blocked, a Redis glitch takes down the entire service even when the backend is healthy.

### Classifying by Sensitivity

| Operation type | When limiter store is unavailable | Decision direction |
| --- | --- | --- |
| CPU-heavy or abuse-prone public endpoints | Do not default to allow-all | Conservative local cap or controlled rejection |
| Login/password reset/MFA | Do not drop brute-force protection | Fallback local throttling, cost caps, and UX guards |
| Exports/large queries/bulk decryption | Protect workers/DB/providers | Alternate local/global guard, concurrency cap, or pause admission |
| Health checks/critical control endpoints | May use a dedicated bounded path | Do not let a general limiter outage block safety controls |
| Very light metadata reads by verified users | May have a bounded degraded-mode policy | Decide based on capacity and risk |
| Mandatory security audit/incident logging | Must not silently discard all evidence | Durable/reconciled path per policy |

**Principle:** never turn an unknown error into **unbounded permission**. Pick a **bounded degraded mode** or reject by resource class with deadlines and alerts.

### Degraded Mode Example

```text
Normal:
  Shared regional limiter -> scoped tenant + action budget
  Plus per-process emergency concurrency limit

Limiter backend unavailable:
  Reject expensive export admissions
  Keep bounded read-only critical requests via local caps
  Keep authn/authz checks mandatory
  Emit minimal outage evidence and alert
  Recover through controlled policy, not global allow-all
```

**Note:** local caps across 20 replicas still sum up to 20 times the single-instance cap. Degraded budgets must account for **maximum replica counts** rather than pretending to match global limits.

### Preventing Cascading Failures

- Use short, sensible timeouts on the limiter store so requests do not hang on Redis forever.
- Apply circuit breakers/backoff on dependency errors rather than tight retries.
- Protect the limiter's worker threads and connection pools.
- Isolate hot keys or heavy workloads from control paths that must stay available.
- Avoid emitting huge log events on every 429 to prevent self-inflicted log floods.
- Drill failover scenarios prior to production instead of relying on theoretical runbooks.

## 22. Multi-Region Consistency Trade-Offs

When traffic enters multiple regions, enforcing a global per-tenant cap involves trade-offs:

- **Central coordination:** tighter budget enforcement, at the cost of cross-region latency and network dependency.
- **Per-region allowance:** fast and resilient against inter-region disconnects, yet risks **over-admission** if traffic shifts unevenly.
- **Token leasing:** distributes small quota slices to each region with reconciliation and epoch bounds.
- **Eventual accounting:** works where small drift is acceptable, not as a hard guarantee for high-risk actions.

### Regional Split Budget Example

```text
Global target: 100 requests/second for tenant A

Region 1 allocated 50/s
Region 2 allocated 50/s

If all traffic fails over to Region 1:
  Region 1 still allows 50/s unless reallocation triggers
  or an approved emergency ceiling policy exists.
```

If each region independently assumes it owns 100/s, combined traffic can reach 200/s. **Document the maximum acceptable over-admission** and failover reallocation rules; never label independent local counters "global."

### Clocks and Consistency

Client-supplied timestamps are untrusted. Clocks across backend hosts drift; timestamp-based algorithms must be tested for **clock skew, rollbacks, leaps/jumps, and delays**. Authoritative time should live on the backend; do not rely on unanalyzed per-caller wall clocks in shared stores.

## 23. Rate Limiting GraphQL, Search, Exports, and Uploads

APIs whose **per-request cost varies dramatically** should never be limited solely by raw request counts.

### GraphQL/Search

A deep GraphQL query or wildcard search should not carry the same cost as a simple lookup. Consider:

- Query depth/complexity limits and response size caps.
- Weighted admission cost computed from the **validated AST/query plan**, never client-declared cost.
- Timeouts and bounded pagination.
- Scoped caching for authz and resource versions where appropriate.
- Per-tenant and per-route/query-class budgets.
- DB concurrency and connection pool caps.

### Uploads

A single request can stream a massive file. Beyond requests/sec, enforce:

- Max body size, bytes/sec, or per-tenant upload quotas.
- Max concurrent uploads and network connections.
- Temp disk/storage quotas and scan/parse budgets.
- Multipart part counts and file-descriptor caps.
- Policy-driven timeouts against intentionally slow uploads.
- Cleanup of unfinished uploads and staged data on failure.

### Exports/Batch Jobs

- Bound **created**, **pending**, **running** job counts and **actual resource cost**.
- Never accept a request and create a job before checking limits.
- Give each job a server-owned ID, actor/action/resource scope, and idempotency key.
- Enforce leases/fencing on cancelled/retried jobs so they do not run indefinitely.
- Keep output artifacts private, governed by dedicated download authorization and distinct TTL/retention from the queue.

### Password Recovery and Notifications

Throttle email/SMS velocity and provider spend without letting attackers use target email addresses to lock out accounts or enumerate users. Pair user-independent responses with risk signals and approved recovery workflows.

## 24. Rate Limiting vs. Billing and Consumption Accounting

**Rate limiting** typically relies on short-lived state and tolerates minor inaccuracy. **Billing/usage quotas** govern entitlements or charges, requiring **durable and accurate** tracking.

For example, "10,000 API calls/month" used for billing should not depend solely on an ephemeral Redis token bucket vulnerable to failover loss.

### Separating the Two Concerns

```text
Admission limiter:
  fast, approximate when acceptable, protects immediate resources

Usage accounting/quota:
  durable, idempotent, reconciled, auditable,
  contractually defined billable events
```

Whether rate-limited rejections count toward billing, or whether admitted requests that fail downstream refund quota, **must be defined up front** to avoid "free error spam" loopholes or billing disputes.

### Pricing Requests by Real Data Size

Fetching 100 objects costs more than fetching 1; yet if cost is computed only after the DB query, the limiter failed to protect the DB during peak work. Enforce **bounded pre-execution cost estimates**, then reconcile/settle actual usage within permitted margins.

## 25. Do Not Turn Rate Limiting into Targeted Denial of Service

Attackers may intentionally push others over thresholds, burn a tenant's budget, or get a shared NAT IP blocked.

### Design Pitfalls

| Pitfall | How attackers exploit it | Mitigation |
| --- | --- | --- |
| Keying solely on self-asserted username | Send failed logins for a victim | Multi-signal throttling; avoid hard lockouts purely on target name |
| Keying on client-supplied `tenantId` | Drain any target tenant's quota | Derive tenant from verified membership |
| Overly tight company-wide IP caps | One machine blocks an entire office | Post-auth per-user/tenant fairness |
| Single global queue with no tenant cap | Tenant A fills all slots | Per-tenant pending/running quotas |
| Fixed `Retry-After` for every client | Thousands of clients retry in lockstep | Jitter + bounded retries |
| Per-key state with no TTL | Attacker floods endless fake identities | State caps, TTLs, and admission before key allocation |
| Overly detailed 429 responses | Probes thresholds/permissions per account | Safe responses avoiding unnecessary disclosure |
| Keying on client-supplied random UUID | Every request gets a fresh bucket | Server-derived stable scope |
| Over-privileged shared limiter client | Compromised service clears another tenant's quota | IAM, separation of duties, policy auditing |
| Limiting only at the gateway | Direct origin/legacy bypass | Non-bypassability and downstream guards |

A policy is secure not just when it blocks attackers, but when it maintains an **acceptable false-positive rate** without giving attackers an easy tool to deny service to peers.

## 26. Threat Modeling Availability Rate Limits

### STRIDE and Resource Abuse Questions

- **Spoofing:** can an attacker spoof IPs, accounts, tenants, service identities, or API keys to obtain fresh quota?
- **Tampering:** who can wipe counters, raise thresholds, or introduce policy bypasses?
- **Repudiation:** is there evidence of who altered quotas or triggered overload without logging raw credentials?
- **Information disclosure:** do 429 responses, keys, or metrics leak account existence, tenant IDs, or traffic volumes?
- **Denial of service:** can an attacker exhaust RAM via key proliferation, open excessive connections, flood queues, or kill the limiter backend?
- **Elevation of privilege:** can limiter errors or 429 fallbacks bypass authn/authz?
- **Fairness:** can one legitimate user starve an entire tenant or NAT group?
- **Availability dependency:** is the limiter a single point of failure; is there a degraded mode?
- **Lifecycle:** when tokens/identities are revoked, can stale counters or quotas still be abused?
- **Distributed consistency:** do multiple regions multiply limits, or do failovers wipe counter state?

### Threat Matrix

| ID | Scenario | Threatened invariant | Control |
| --- | --- | --- | --- |
| R01 | Spoofed `X-Forwarded-For` | No source-quota spoofing | Trusted proxy chain, header sanitization |
| R02 | Spoofed `tenantId` | Cannot burn victim tenant quota | Verified tenant/context |
| R03 | Millions of synthetic keys | Limiter cannot OOM itself | State caps, TTLs, edge rate controls |
| R04 | Concurrent requests on one token | Bucket cannot be exceeded via races | Atomic updates / shared store |
| R05 | Multiple API replicas | Global budget not silently multiplied | Shared/hierarchical limiter |
| R06 | Failover wipes counters | No excessive allow-all | Failure policy, bounded local caps |
| R07 | Post-429 retry storm | Load drops rather than spikes | `Retry-After` + jitter/budget |
| R08 | Small request triggers huge query | CPU/DB stay protected | Weighted costs + DB caps |
| R09 | Admitted job runs forever | Does not occupy workers indefinitely | Concurrency caps, deadlines, cancellation |
| R10 | One tenant fills queue | Peer tenants retain service | Per-tenant quotas/fair scheduler |
| R11 | App bypasses authz due to remaining tokens | No data leaks | Explicit object/action authz |
| R12 | Limiter outage causes total downtime | Critical services keep degraded capacity | Independent emergency budgets |
| R13 | 429 endpoint leaks accounts | No user enumeration | Normalized response semantics |
| R14 | Unaudited admin quota changes | No silent privilege/policy drift | Change control and audit |
| R15 | Direct origin bypasses gateway | Alternate routes cannot skip guards | Origin isolation, app-level guards |
| R16 | Logging every 429 exposes tokens | Credentials never enter logs | Structured minimal telemetry |
| R17 | IPv6/source rotation | IP shifts do not bypass all defenses | Multi-signal identity + edge controls |
| R18 | Target-based credential stuffing lockout | Victims cannot be trivially locked out | Progressive/risk-based controls |

## 27. Functional and Security Test Suite

### Test Fixtures

Use **synthetic** identities and payloads:

- Tenant A with users A1, A2 and export workload A.
- Tenant B with user B1.
- Two clients behind the same NAT IP belonging to distinct principals.
- One client rotating IPs; one IP hosting multiple clients.
- Two API replicas sharing Redis/store in the test environment.
- Metadata read, complex search, login, export, and upload endpoints.
- Worker pool with bounded pending/running slots and slow dependency simulation.
- Simulated Redis timeouts, clock skew, failover, HTTP 429, and `Retry-After`.

### Test Matrix

| ID | Scenario | Expected result | Evidence |
| --- | --- | --- | --- |
| L01 | N requests within window threshold | Admitted per policy | Counter + API |
| L02 | Request N+1 in same budget | Rejected/delayed per contract | `429` + no side effect |
| L03 | Long-idle token bucket | Refills up to capacity, never infinite | Bucket state |
| L04 | 100 concurrent requests on one key | No over-admission past defined guarantee | Shared counter |
| L05 | Fixed-window boundary | Error/burst matches expectation; downstream stays safe | Load test |
| L06 | Two users behind one NAT IP | Not both blocked when post-auth policy applies | User/tenant budgets |
| L07 | Spoofed XFF header | Cannot mint arbitrary quota/IP buckets | Gateway logs + limiter keys |
| L08 | Client spoofs tenant B | Does not drain B's quota or read B's data | Identity + quota state |
| L09 | API key rotated | Quota scopes properly to principal/policy | Credential/limit store |
| L10 | Attacker sends many new keys | Limiter memory/entries remain bounded | Memory/metrics |
| L11 | Gateway rate limit bypassed via direct origin | Controls and authz still hold | Alternate-route E2E |
| L12 | Export rate exceeded | No job or artifact created prior to `429` | Job DB + queue |
| L13 | Export concurrency exceeded | Running jobs stay within cap | Worker state |
| L14 | Job timeout / worker crash | Slot reconciles without duplicate runs | Leases/fencing |
| L15 | Retry with same idempotency key | No duplicate job outside contract | Job table |
| L16 | `429` with `Retry-After` | SDK backs off/jitters/budgets; no storm | Client + load traces |
| L17 | Redis timeout on export | Never allow-all or exceed job caps | Failure policy |
| L18 | Redis outage on light reads | Bounded degraded path and authz still run | Local counters + API |
| L19 | Redis recovery/failover | State remains controlled | Counters + failover logs |
| L20 | Multi-region traffic shift | Over-admission stays within design bounds | Region budgets |
| L21 | Complex search cost | Billed by backend estimate, not flat light cost | CPU/query metrics |
| L22 | Single huge upload | Body/bytes/concurrency limits trigger | Upload/staging |
| L23 | Multi-IP login stuffing | Hashing/MFA protections hold | Authn cost metrics |
| L24 | Victim login lockout attack | Victim not easily locked purely by self-declared username | UX + risk policy |
| L25 | `429` on authn endpoint | No excessive account-existence leakage | Response tests |
| L26 | Policy threshold change | Versioned, owned, safe rollback | Config/audit |
| L27 | `429` flood triggers logging | Log pipeline neither overloads nor leaks tokens | Audit/log metrics |
| L28 | Noisy-neighbor tenant | Peer tenants keep target SLOs | Multi-tenant load |
| L29 | Policy `DENY` despite spare quota | Still `DENY`; zero bytes/links served | Authz + storage |
| L30 | Internal worker loops calling dependency | Bounded by internal budgets and circuit breaker | Workload/DB |
| L31 | Client aborts after reservation | Accounting/slots do not leak or double-refund | Reservation ledger |
| L32 | Retries exceed deadline | Does not continue indefinitely | Client/queue metrics |

### Given–When–Then

```text
Given: Tenant A has 1 token left in its token bucket.
When: 50 requests arrive concurrently across multiple API replicas.
Then: Admitted requests honor defined limits and error bounds.
And: Non-atomic GET followed by SET cannot produce 50 ALLOWs.

Given: User A in tenant A lacks permission to read invoice B1.
When: A has ample rate-limit tokens and requests B1.
Then: Authorization still returns DENY.
And: Zero bytes, signed URLs, or artifacts for B1 are produced.

Given: Export workers are already running tenant A's max concurrent jobs.
When: Tenant A submits another export request.
Then: The job is rejected or placed into a bounded queue per policy.
And: Tenant B retains service per fairness targets.

Given: The limiter backend is unreachable.
When: A user requests an expensive export.
Then: The system applies resource-protecting degraded policy or rejects.
And: Never flips to allow-all or skips authorization checks.
```

## 28. Illustrative Python Tests for Zero Unintended Side Effects

Below is pytest pseudocode. Production tests must run against real APIs, job stores, and limiters or high-fidelity contract fakes.

```python
# Pseudocode: fixtures, exceptions, and types are illustrative.
def test_rejected_export_creates_no_job(
    export_api, tenant_a, limiter, job_store, queue
):
    limiter.exhaust_budget(
        principal=tenant_a,
        action="invoice:export",
    )
    jobs_before = job_store.count_for_tenant(tenant_a.id)
    messages_before = queue.count_messages()

    response = export_api.request_export(
        principal=tenant_a,
        invoice_ids=["A1"],
    )

    assert response.status_code == 429
    assert job_store.count_for_tenant(tenant_a.id) == jobs_before
    assert queue.count_messages() == messages_before


def test_wrong_tenant_header_does_not_spend_victim_budget(
    api, user_a, limiter
):
    before_b = limiter.remaining("tenant-B", "invoice:search")
    api.search(
        authenticated_user=user_a,
        headers={"X-Tenant-Id": "tenant-B"},
        query="fake",
    )
    after_b = limiter.remaining("tenant-B", "invoice:search")

    assert after_b == before_b


def test_limiter_timeout_does_not_turn_export_into_allow_all(
    api, limiter, job_store, authorized_export_user
):
    limiter.simulate_timeout()
    before = job_store.count()

    response = api.create_export(
        principal=authorized_export_user,
        invoices=["A1"],
    )

    assert response.is_rejected_or_controlled_degraded()
    assert job_store.count() == before
```

**Limitations:** `is_rejected_or_controlled_degraded()` is a placeholder helper not found on standard HTTP clients. Real tests must assert exact policy behavior. Crucially, single-process token-bucket unit tests **do not prove** distributed consistency or IAM data-path safety.

### Performance and Mixed-Load Testing

Exercise at least:

- Short bursts on single and multiple keys.
- Sustained load long enough to verify refill and stability.
- Legitimate large tenants alongside an overloading tenant.
- Lightweight reads mixed with expensive exports/searches.
- Rapid traffic spikes during autoscaling/failover.
- Slow dependencies, Redis failover, network partitions, and worker crashes.
- Realistic SDK client retries, not single `curl` invocations.
- High-cardinality `429` floods while watching limiter-store memory/CPU.

Measure **P95/P99 latency and legitimate-flow success rate**, not just blocked request counts. A limiter blocking 99% of traffic while locking out real users is a failed design.

## 29. Observability, Auditing, and SLOs

Rate limiting needs enough telemetry to distinguish **abuse**, **insufficient capacity**, **misconfiguration**, and **dependency incidents**.

### Recommended Metrics

| Metric | Meaning | Note |
| --- | --- | --- |
| Allowed/denied requests by policy/action | Shows whether budgets are taking effect | Never put raw users/tokens in labels |
| `429/503` rates | Distinguishes caller over-budget from service overload | Slice by route class and environment |
| Limiter decision latency | Checks whether limiting slows down the API | Track P95/P99 and timeouts |
| Limiter backend errors | Redis/sidecar/policy unavailable | Alert before capacity collapses |
| Token/remaining distribution | Checks threshold fit | Use aggregated/bucketed histograms |
| Concurrent jobs/pending queue | Guards workers and fairness | Report tenant distributions without leaking PII |
| Retry amplification | Attempts triggered per logical operation | Captures client/SDK behavior |
| Rate-limit false positives | Impact on legitimate traffic | Cross-check incidents, support tickets, and SLOs |
| Resource utilization | CPU, DB pools, I/O, memory, disk | Correlates limits with real resource relief |
| Per-tenant fair share | Checks for noisy-neighbor pool hoarding | Protect ID/tenant metadata |
| Policy change events | Who changed thresholds and when | Audit control plane; omit credentials |
| Cost/usage reconciliation | Admission budget vs. actual consumption | Never treat Redis counters as sole billing truth |

### Filtered Event Example

```json
{
  "event_type": "request.admission.denied",
  "event_id": "evt-opaque-931",
  "occurred_at": "2026-12-03T04:00:00Z",
  "workload_ref": "billing-api/prod",
  "request_ref": "req-opaque-331",
  "scope_type": "verified-tenant",
  "scope_ref": "tenant-pseudonymous-A",
  "action": "invoice:export",
  "policy_revision": "rate-p12",
  "decision": "RATE_LIMITED",
  "reason_code": "BURST_BUDGET_EXCEEDED",
  "retry_after_seconds": 5
}
```

Never log `Authorization`, raw API keys, passwords, raw queries, or signed URLs. Even `scope_ref` can be sensitive metadata; enforce query permissions and retention.

### Alerts and SLOs

- Alert on sudden spikes in `429`s on legitimate traffic, especially post-policy change.
- Alert when limiter-backend errors, timeouts, memory, or key growth pass thresholds.
- Alert when queues/concurrency breach SLOs silently despite clean rate-limit counts.
- Define **user-journey** SLOs—e.g., valid invoice reads succeed within bounds—rather than watching CPU alone.
- Track **error budgets and rollback triggers** instead of turning limits off globally at the first unusual `429` spike.

## 30. Safely Rolling Out Limit Changes

### Phased Rollout

1. **Inventory:** list endpoints, actors, capacities, dependencies, and bypass routes.
2. **Shadow mode:** evaluate decisions without blocking (where safe operationally) to measure distributions and false positives; keep sensitive paths actively guarded.
3. **Define owned policy:** algorithm, key, refill/burst, cost, concurrency, failure behavior, review date.
4. **Load test:** bursts, concurrency, mixed workloads, and failure injection in a representative environment.
5. **Canary rollout:** enable on a traffic/tenant subset while watching SLOs and fairness.
6. **Enforce + monitor:** watch `429`s, queues, downstream pools, retry amplification, and resource utilization.
7. **Support clients:** publish `429`/`Retry-After` contracts, backoff/jitter, and idempotency guidance.
8. **Data-driven tuning:** adjust keys/thresholds from telemetry rather than blindly raising caps per ticket.
9. **Audit secondary paths:** direct origin, cron, workers, admin tools, backup jobs, third parties.
10. **Outage drills:** Redis unavailable, region failover, clock skew, stale counters, cache eviction.

### Rollback Procedure

If an overly strict threshold blocks legitimate users:

- Pinpoint the offending **policy version and endpoint**.
- Apply bounded changes with owner sign-off.
- Prefer **restoring a previously tested threshold** or carving out a verified scope instead of disabling all limiters.
- Keep worker concurrency, IAM, and authz intact while adjusting rate policies.
- Monitor downstream pressure after rollback; raising limits does not magically add capacity.
- Audit the policy change and rationale.

**"Temporarily allow everything"** system-wide is not recommended as an open-ended rollback strategy.

## 31. Illustrative ADR: Rate Limiting for an Invoicing SaaS

```yaml
# Illustrative ADR, not a production configuration.
decision_id: ADR-AVAILABILITY-RATE-003
title: layered-rate-limits-for-multi-tenant-invoice-saas
status: proposed
objectives:
  - protect-availability-under-abuse
  - preserve-tenant-fairness
  - prevent-expensive-request-amplification
trust_boundaries:
  - untrusted-client-to-edge
  - edge-to-authenticated-api
  - api-to-job-store-and-queue
  - worker-to-database-storage-and-providers
policies:
  - pre-auth-ip-connection-and-request-size-limits
  - verified-tenant-per-action-token-buckets
  - per-user-authentication-abuse-controls
  - bounded-export-pending-and-running-jobs
  - downstream-query-and-provider-budgets
  - explicit-authorization-independent-of-rate-limits
algorithm_choices:
  ingress: layered-edge-controls
  api: token-bucket-for-bursty-actions
  long_running_jobs: concurrency-plus-queue-cap
  heavy_search: weighted-admission-plus-query-timeout
identity_sources:
  - verified-principal
  - authoritative-tenant-membership
  - trusted-proxy-source-ip
distributed_consistency:
  - atomic-regional-bucket-updates
  - documented-multi-region-overadmission-bound
failure_behavior:
  - protect-expensive-work-when-limiter-unavailable
  - bounded-degraded-policy-for-critical-light-reads
  - never-bypass-authn-or-authz
client_contract:
  - 429-with-appropriate-retry-guidance
  - backoff-with-jitter
  - bounded-retries-and-idempotency
verification:
  - concurrent-atomicity-tests
  - spoofed-ip-and-tenant-tests
  - redis-outage-and-failover-tests
  - noisy-neighbor-load-tests
  - no-side-effects-on-rejection-tests
  - worker-concurrency-and-retry-tests
residual_risks:
  - distributed-botnets-and-identity-rotation
  - approximate-cross-region-accounting
  - privileged-limiter-store-compromise
  - false-positives-from-shared-nat-ip
owners:
  - platform-team
  - security-team
  - billing-service-owner
```

An ADR alone does not prove enforcement. Verify against edge/gateway/backend configs, store setup, worker scheduling, IAM, SDK retries, and live tests.

## 32. Practical Exercise: Protecting an Export API from Noisy Neighbors

**Context:** an invoicing SaaS has 50 tenants, an API gateway, Redis, DB, queue, and 8 export workers. Each export reads multiple files, builds a ZIP, and sends email. The gateway enforces a fixed window of 100 requests/min/IP. Office users share NAT. Workers receive `jobId` yet run under a service account able to read all storage. One tenant's bot keeps registering fresh accounts to submit exports; every `429` makes the SDK retry immediately. When Redis fails, code returns `ALLOW`. The queue has no depth cap, and logs capture raw bearer tokens from `Authorization`.

### Requirements

1. **Draw a DFD and trust boundaries** from client through edge, authn, API, jobs, and workers to DB/storage/email.
2. **List at least ten flaws:** NAT IP sharing, account rotation, fixed-window boundary bursts, Redis outage allow-all, unbounded queue, missing concurrency cap, SDK retry storm, shared worker IAM, token logging, missing endpoint cost weighting.
3. **Define SLOs and resource budgets:** cross-tenant fairness, max pending/running, query timeouts, and priority operations.
4. **Select keys:** pre-auth IP budgets and post-auth verified tenant + action/user budgets; explain anti-header-spoofing controls.
5. **Compare algorithms:** fixed window, sliding window, and token bucket; explain why rates/bursts must come from load tests rather than example values.
6. **Design layered controls:** gateway IP/connections, API tenant action, queue capacity, worker concurrency, storage/provider caps.
7. **Specify the HTTP `429` and `Retry-After` contract**, plus SDK retry policy with jitter, deadlines, and idempotency.
8. **Design the Redis failure policy** avoiding unlimited exports while preserving critical light paths per policy.
9. **Build a test matrix >= 12 cases** covering concurrency races, NAT, tenant spoofing, direct origin, key cardinality, queue side effects, worker crashes, Redis outages, and multi-region failover.
10. **Analyze residual risks:** botnets, multi-account abuse, cost-estimation errors, false positives, worker host compromise, and data leaks independent of rate limits.
11. **Write an ADR** with owners, policy version, rollback path, and acceptance evidence.

### Solution Hints

- Move from IP-only fixed windows to **multi-tier budgets**; stop penalizing office peers sharing a NAT.
- Use **verified tenant/action** post-auth; ignore client-supplied tenant headers/bodies.
- Enforce export limits **before enqueueing**, adding pending/running caps and job deadlines.
- Ensure `429` produces zero jobs or artifacts; clients use backoff + jitter + bounded retries, and `POST` uses idempotency.
- When Redis fails, **never allow-all exports**; use conservative local/emergency caps or reject admission by policy.
- Enforce IAM and object authorization at workers and storage; rate limiters never replace permissions.
- Test the same key concurrently across replicas to catch lost updates; measure fairness/SLOs under mixed load.
- Never log raw tokens, and avoid metric labels containing emails, raw tenant IDs, or per-request IDs.

## 33. Common Misconceptions

**"Rate limiting is complete DDoS protection."** No. Distributed attackers can saturate networks/proxies before the app; edge/provider mitigation, capacity, and layered controls are essential.

**"Once rate-limited, we don't need authorization."** False. Requests within quota can still attempt unauthorized data access.

**"60 requests/min means strictly one request per second."** Not true for fixed windows or token buckets; burst shape depends on the algorithm.

**"Putting a limiter at the gateway is enough."** Not if direct origin access, workers, cron jobs, or dependencies offer bypasses or cost amplification.

**"An IP address equals a user."** No. NATs, mobile carriers, botnets, and IPv6 break 1:1 user-to-IP assumptions.

**"Atomic Redis scripts guarantee exact global enforcement."** Not across multi-region splits, failovers, state loss, or per-replica budgets.

**"When the limiter fails, always fail-open to keep availability."** That invites abuse right under stress. Design risk-tiered degraded modes aligned with capacity.

**"When the limiter fails, block every request on every endpoint."** That can self-DoS critical paths; local safety caps and operation classification often work better.

**"429 should be retried immediately since it's transient."** Synchronized immediate retries worsen load; use `Retry-After`, backoff/jitter, and retry budgets.

**"Every request costs the same."** False for exports, search, GraphQL, uploads, and cryptography; enforce cost/complexity limits.

**"A token bucket caps running jobs at B."** No. It caps admission bursts, not active execution lifetime; add concurrency caps.

**"Any actor hitting quota is an attacker."** False. It could be a legitimate batch or a retry bug; inspect context and false positives.

**"Just raise thresholds to clear 429 support tickets."** Blindly raising limits can overload backends; tune from capacity telemetry under versioned policy.

**"Quotas can bill directly off in-memory counters."** Unreliable across restarts and failovers; billing accounting needs durable storage and reconciliation.

## 34. Pre-Deployment Rate-Limiting Design Checklist

- [ ] Identified assets needing protection: CPU, DB, workers, queues, I/O, storage, providers, login, and audit.
- [ ] Threat model covers unauthenticated bots, noisy-neighbor tenants, heavy legitimate actors, botnets, and retry-looping services.
- [ ] Thresholds grounded in SLO/capacity tests rather than guesswork.
- [ ] Distinguished rates, quotas, concurrency, connections, request sizes, backpressure, and load shedding.
- [ ] Each policy defines owner, version, action/resource class, key, algorithm, burst/refill, and failure behavior.
- [ ] Pre-auth budgets trim parser/authn cost; post-auth budgets use verified principals/tenants/workloads.
- [ ] Untrusted `X-Forwarded-For`, `X-Tenant-Id`, `userId`, or `isAdmin` never trusted; proxy chains and header sanitization verified.
- [ ] IP/NAT/IPv6/account rotation evaluated for false positives and bypasses.
- [ ] Targeted accounts cannot be trivially locked permanently via forged failed logins.
- [ ] Fixed/sliding/token/leaky bucket chosen per burst needs, precision, state cost, and real capacity.
- [ ] Limiter state updated atomically where required, tested across concurrent replicas.
- [ ] Time sources, clock skew, key cardinality, TTLs/eviction, and Redis hot keys have policies.
- [ ] Multi-region over-admission bounds and failover contracts are explicitly documented.
- [ ] Redis/limiter-backend outages trigger bounded degraded mode or controlled rejection, never unintentional allow-all.
- [ ] Limiter introduces no unmitigated single point of failure.
- [ ] Gateway, direct origin, legacy routes, and workers reviewed for bypass paths.
- [ ] Rate limits do not replace object-level authorization, verified identity, or IAM least privilege.
- [ ] Expensive endpoints enforce weighted admission, query/size/depth caps, and timeouts.
- [ ] Queues bound max pending, workers bound concurrency, and cancellations/leases/reconciliation exist.
- [ ] Rejected requests spawn zero jobs, signed URLs, artifacts, or unauthorized side effects.
- [ ] HTTP responses distinguish `429` from `401/403/503` and give appropriate retry guidance.
- [ ] Client SDKs apply exponential backoff + jitter, retry budgets/deadlines, and idempotency on `POST`.
- [ ] Durable billing/quota usage accounting separated from approximate admission state when accuracy is required.
- [ ] Metrics track `429` rates, Redis errors, request latency, backend load, job queues, and false positives.
- [ ] Logs/traces contain zero raw user data, API keys, tokens, signed URLs, or high-cardinality labels.
- [ ] Threshold edits and limiter administration audited; application roles cannot wipe the entire store.
- [ ] Positive tests verify legitimate bursts; negative tests cover over-limit, spoofing, direct origin, policy outages, and retry storms.
- [ ] Tests measure impact on peer tenants and legitimate users under mixed load—not merely blocked-request percentages.
- [ ] Unverified paths marked `UNKNOWN` with owners rather than falsely marked PASS.
- [ ] ADR, versioned policy rollback, and re-review triggers defined for endpoint, worker, capacity, region, SDK, or dependency changes.

## Conclusion

**Rate limiting** is an **availability design** tool that guards resource budgets and shares processing capacity fairly while reducing API abuse and expensive-request impact. Effective policies start from **SLOs, threat models, execution cost, trust boundaries, and verified identity**, then select fixed/sliding window or token/leaky bucket mechanics and calibrated thresholds. Layer controls across **edge -> API -> domain actions -> queues/workers -> dependencies**, alongside **concurrency limits, quotas, timeouts, retries/backoff, idempotency, and distributed fault handling**. Rate limiting **never replaces authentication or authorization**, nor eliminates DDoS or guarantees availability alone; it works when non-bypassable, equipped with safe degradation, tested under realistic load, and monitored for impact on legitimate users. Within Secure Design Principles, it unites **least privilege, secure defaults, fail secure, complete mediation, minimized sharing, and defense in depth** so systems stay resilient even when callers send demand far past legitimate needs.
