# Rate limiting: controlling request frequency and cost to mitigate DoS in injection prevention

## 1. What is rate limiting?

**Rate limiting** is a mechanism that caps the **number of requests or work units** a subject may execute within a time window. The subject may be a user, API key, tenant, IP address verified through trusted proxies, endpoint, operation type, or specific resource.

For example, a reporting service can limit an account to a set number of PDF exports per minute while simultaneously capping **concurrent active exports**. When over budget, the system can return a controlled rejection, apply bounded delays, or enqueue work appropriately for the product.

In the `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION` module, rate limiting plays a distinct role because attackers repeatedly submit exploit payloads targeting SQL/NoSQL, OS commands, LDAP, XPath, templates, XSS, or prompt injection to probe behavior, overload backends, or amplify damage. However, hold fast to this rule:

> **Rate limiting is an abuse- and resource-depletion defense; it does not fix injection mechanisms.** A single malicious request remains dangerous if the sink interprets input as commands or syntax.

Unsafe code example:

~~~python
# Still vulnerable to SQL injection even at 1 request/minute.
query = "SELECT * FROM invoices WHERE id = '" + user_id + "'"
cursor.execute(query)
~~~

The root fix remains value binding and authorization:

~~~python
cursor.execute(
    "SELECT * FROM invoices WHERE id = %s AND tenant_id = %s",
    (invoice_id, actor.tenant_id),
)
~~~

Rate limiting is deployed **alongside** safe API construction to curb brute force, scanning, repeated expensive queries, and resource exhaustion.

### 1.1. Learning objectives

After this lesson, you will be able to:

1. Distinguish **rate limits**, quotas, concurrency limits, timeouts, body-size limits, and admission control.
2. Explain fixed window, sliding window log/counter, token bucket, leaky bucket, and GCRA algorithms.
3. Choose limiter keys by actor, API key, tenant, IP, and endpoint without letting attackers pick keys.
4. Design limits around actual costs of SQL queries, regexes, GraphQL, exports, uploads, LLMs, and background workers.
5. Understand race conditions, atomic counters, clock handling, and distributed deployment pitfalls.
6. Design HTTP 429/`Retry-After` responses and contract-compliant client retry/backoff.
7. Prevent bypasses via proxy headers, multiple replicas, caching, retries, batching, and rotating credentials.
8. Select fail-open vs fail-closed policies based on risk and availability needs.
9. Write unit, integration, and load tests for bursts, boundaries, concurrency, and zero side effects.
10. Measure impact with telemetry to avoid accidentally blocking legitimate users behind NAT or in multi-tenant environments.

### 1.2. Lesson scope

Chapter **"Performance and DoS"**, topic **"Rate limiting"**. Focuses on **designing, implementing, testing, operating, and applying rate limiting across injection-prone operations**. Sink-level defenses still require parameterization, output encoding, typed validators, authorization, least privilege, query complexity guards, and sandboxing.

## 2. How are injection and DoS connected?

An injection flaw produces different impacts depending on the interpreter. Not every bug leads to remote code execution; many lead to **expensive queries, oversized results, CPU-burning loops, or queue exhaustion**.

| Context | Abuse path | Resource characteristics |
| --- | --- | --- |
| SQL/NoSQL search | Repeated queries or costly conditions | DB CPU, I/O, locks, connection pool |
| Regex/ReDoS | Patterns/inputs with unpredictable evaluation time | CPU, threads/event loops, latency |
| GraphQL | Nested fields, aliases, batching | Resolver calls, downstream DB/N+1 |
| Template/expression | Heavy expressions or repeated template compiles | CPU, memory, resource access |
| OS commands | Repeated converter/process invocations | Process slots, memory, FS, egress |
| Uploads/archives | Many files, huge decompression/parsing | Storage, disk, CPU, decompression ratio |
| Login/reset | Brute force, enumeration, email flooding | Auth store, messaging, external sends |
| RAG/LLM tools | Long prompts, repeated tool calls | Tokens, GPU/API spend, backend requests |
| Webhooks | Retries or flooded event ingress | Queue depth, worker slots, DB writes |
| HTML/PDF export | Continuous complex document rendering | Worker CPU, memory, artifact storage |

### 2.1. Limiting frequency differs from limiting work

A limit of 10 requests/second fails if each request runs a 30-second query holding a connection. You also need **query timeouts, complexity budgets, concurrency limits, and capacity controls**.

### 2.2. A single request can still cause damage

If users can invoke an unsafe command once, rate limiting never prevents that first call. When triaging an injection report, never treat "the endpoint has a rate limiter" as proof the root cause is fixed.

### 2.3. Availability is a system property

Even when every request satisfies business schemas, aggregate traffic can overwhelm shared DBs or starve other tenants. Rate limiting must address **fairness, blast radius, and resilience**, not merely blocking bad inputs.

## 3. Distinguishing five core limit types

| Mechanism | Question | Example | What it does not cover |
| --- | --- | --- | --- |
| Rate limit | How many requests per unit time? | 60 calls/minute | One overly expensive request |
| Quota | Total usage over a longer period? | 1,000 exports/day | Instant bursts without burst limits |
| Concurrency limit | How many tasks running at once? | 4 active exports/tenant | Many fast sequential requests |
| Cost/complexity budget | How many "units" may one request spend? | Query cost ≤ 200 | Aggregate volume without global budgets |
| Timeout/resource limit | How long/much may one task use? | 10s/query, 64MB/body | Fairness across multiple users |

**In practice, combine multiple limits:** per-tenant rate + per-actor burst + per-operation cost + DB concurrency + timeouts + server-wide protection.

### 3.1. Admission control

Admission control decides whether to accept work **right now** based on tokens, quotas, concurrency, and load. Decisions should occur **before allocating expensive resources** such as DB connections, file parsers, or worker processes.

### 3.2. Backpressure

Backpressure signals upstream callers that downstream is busy—returning 429/503 per contract, slowing reads, capping queue depths, or throttling consumer concurrency. An unbounded queue merely **shifts the bottleneck**, never curing overload.

### 3.3. Long-period quotas

Daily/monthly quotas govern fair use and spend. They require clear accounting windows, time zones/billing cycles, resets, retry handling, failure refunds, and multi-region consistency. Quotas do not replace burst controls.

## 4. Threat model: who can monopolize which resource?

Before picking "100 requests/minute," answer:

1. **Source:** anonymous clients, authenticated users, API keys, compromised integrations, or webhook senders?
2. **Key:** which actor identity is trustworthy? Can clients spoof IP or tenant headers to shift buckets?
3. **Operation:** is the endpoint auth, search, export, upload, template rendering, or an LLM tool?
4. **Cost:** CPU, memory, I/O, network, DB connections, billed tokens, or provider quotas?
5. **Shared resources:** can one tenant slow down other tenants?
6. **Burst profile:** what bursts do legitimate clients produce?
7. **SLA:** target throughput, latency, error budgets, and real downstream limits?
8. **Attack surface:** batching, retries, parallel sockets, alternate routes, and worker consumers?
9. **Failure mode:** what happens if the limiter datastore goes unreachable?
10. **Evidence:** which logs, metrics, and load tests calibrate limits and detect bypasses?

### 4.1. Example threat statement

> An account in Tenant A can submit many PDF report requests. If each spawns a heavy rendering process without concurrency limits, Tenant A can saturate the worker pool and degrade other tenants. Mitigations require per-actor bursts, per-tenant rates, per-tenant active-job caps, global worker capacity, bounded queues, and process timeouts.

This is a **resource isolation** problem. In parallel, report IDs still require resource authorization and process argv must use safe APIs.

### 4.2. Not all high traffic is an attack

Mobile reconnects, post-outage recovery, scheduled batch jobs, and partner integrations create legitimate spikes. Evaluate patterns, cost, actors, and operational calendars—never label every 429 an "attacker."

## 5. Where to place limiters

~~~mermaid
flowchart TD
    A["Internet / partner clients"] --> B["CDN / edge rate limit"]
    B --> C["API gateway / WAF"]
    C --> D["Authentication + actor context"]
    D --> E["Application limiter: actor/tenant/action"]
    E --> F["Input schema + query cost"]
    F --> G["Operation concurrency/bulkhead"]
    G --> H["Safe sink + authorization"]
    H --> I["DB / queue / file / tool"]
    I --> J["Timeout + capacity controls"]
    K["Distributed state store"] -. "Atomic limits" .-> E
    L["Observability"] -. "Metrics/events" .-> B
    L -. "Metrics/events" .-> E
    L -. "Metrics/events" .-> J
~~~

### 5.1. Edge/CDN

Sheds traffic before reaching the app; suited for request volumes, coarse IP/network patterns, and volumetric floods. Edge layers often lack authenticated actor/tenant context, SQL cost, or active job counts.

### 5.2. API gateway

Can limit by API key, route, or gateway-verified claims while managing client identities and HTTP semantics. Never trust raw `X-User-ID` or client-supplied `X-Forwarded-For` headers as authority.

### 5.3. Application/service

Post-auth, the app knows actor, tenant, role, operation, and cost, enabling **business-semantic policies**. Check limits before acquiring DB connections or enqueueing jobs.

### 5.4. Worker/database/downstream

Background jobs and downstream services need independent concurrency, timeouts, and quotas because internal callers often bypass HTTP gateways. Global DB pools and job queues need limits so no single service or tenant takes over.

### 5.5. Layered does not mean counters compose trivially

If the edge allows 100 req/min and the app allows 60, effective behavior gets subtle under retries, batching, and geo-distribution. Document keys, units, layers, bursts, and charging rules clearly so clients understand rejections.

## 6. Choosing identity and rate-limit keys at the right boundary

Limits attach to **keys**; if an attacker controls the key freely, they can rotate keys to bypass or cause collateral damage.

| Candidate key | When to use | Risks to manage |
| --- | --- | --- |
| Authenticated user ID | Per-user fairness | Multiple accounts, compromised accounts |
| Verified tenant ID | Shared tenant budget | One noisy user consumes whole tenant budget |
| Verified API key ID | Partner integrations | Key rotation bypasses, shared keys |
| Trusted client IP | Pre-auth controls | NAT/VPN/proxies, IPv6, botnets |
| IP prefix/range | Countering small address rotation | Collateral blocks, IPv6 sizing |
| Operation/route ID | Protecting heavy endpoints | Alternate routes / batch calls |
| Resource ID | Preventing spam on one resource | Does not replace global/actor budgets |
| Hashed email/phone | Auth reset/notification abuse | Privacy, enumeration, distributed attempts |
| Global pool | Protecting shared capacity | One tenant impacts all others |

### 6.1. Actor/tenant keys must come from server authentication

~~~python
# ANTI-PATTERN: client picks its own limiter key.
key = request.headers["X-Tenant-ID"]

# Conceptually correct:
key = f"tenant:{trusted_actor.tenant_id}:export"
~~~

`trusted_actor` must originate from verified authentication middleware or authenticated service-to-service channels—never from client-supplied headers or request bodies.

### 6.2. Anonymous clients need pre-authentication limits

Login, password reset, and public search lack authenticated user identities. Combine trusted IPs, endpoints, policy-governed device/credential signals, hashed target identifiers, and global caps. Never lock solely by unverified username, as attackers can cycle usernames endlessly.

### 6.3. NAT and shared networks

A single IP can represent thousands of users behind corporate, campus, or carrier NATs. Overly tight per-IP caps lock out legitimate users. Tune thresholds, upgrade to trusted account identities post-auth, use adaptive policies, and provide clean recovery paths.

### 6.4. Key cardinality is also a resource risk

If every URL path or query parameter creates a distinct key, attackers can grow limiter store memory unboundedly. Use **known route templates**, bounded normalized IDs, TTLs, and strict key namespaces—never raw URLs, query strings, or arbitrary headers.

### 6.5. Hashing sensitive data carefully

When limiting by email or phone, never log raw values; consider server-managed keyed hashes (HMAC) with canonicalization per contract plus privacy/retention controls. Plain unsalted hashes of emails are vulnerable to dictionary attacks, and HMAC key rotation requires planning.

## 7. Overview of rate-limiting algorithms

| Algorithm | Idea | Bursts | Memory cost | Key considerations |
| --- | --- | --- | --- | --- |
| Fixed window counter | Counts inside fixed intervals | Can burst across window boundaries | Low | Boundary amplification |
| Sliding log | Stores timestamps inside moving window | Accurate per window | Scales with event count | High cost under heavy traffic |
| Sliding-window counter | Combines current and previous window counts | Relatively smooth | Low | Approximate, not exact |
| Token bucket | Tokens refill over time | Controlled bursts | O(1) per key | Atomic refill and consume |
| Leaky bucket / queue | Serves at fixed rate from bounded queue | Smooths traffic | Queue/virtual time | Queue latency and overflow |
| GCRA | Tracks theoretical arrival time | Configurable burst | O(1) per key | Consistent time and atomic state |
| Concurrency semaphore | Caps active parallel operations | Not rate-based | Active state | Lease cleanup and timeouts |

No algorithm wins everywhere. Choose based on **required precision, latency, memory, node count, cost model, and user behavior**.

### 7.1. Document limit units explicitly

"10 requests/second" differs from "10 concurrent jobs" and "10 compute units/second." Every threshold needs an explicit **unit, key scope, time window, and burst allowance**.

### 7.2. Test limits against legitimate clients

Before locking in configs, measure peak traffic, fan-out, and real client workflows. A single UI page load might fire 20 parallel calls; mobile SDKs may retry in parallel after transient network drops.

## 8. Fixed window counter

Suppose policy allows `L=100` requests per `W=60 second` window:

~~~text
12:00:00 — 12:00:59: window A, count <= 100
12:01:00 — 12:01:59: window B, count <= 100
~~~

State can be `key + window_id → count`. On arrival, atomically increment and admit if under the limit. Simple to implement with low memory when paired with TTLs.

### 8.1. Boundary bursts

A client can send nearly 100 requests at the end of window A and 100 at the start of window B. Across a few seconds straddling the boundary, total throughput approaches `2L` while each fixed window stays compliant. That is a **structural trait of fixed windows**, not necessarily a counter bug.

### 8.2. Atomic increments are mandatory

If two instances both read `count=99` and each writes `100`, both proceed even though actual count is 101. Use atomic increments, transactions, or scripts inside the shared store—never read-modify-write in application memory.

### 8.3. Window alignment

Flooring UTC timestamps vs starting windows per key changes bursts and load distribution. Keep alignment consistent across all nodes, manage clock skew, and align TTLs properly.

### 8.4. When is it appropriate?

Good for coarse budgets and low implementation overhead; unsuitable when a 2x boundary burst would overwhelm downstream dependencies. You can pair a fixed-window daily quota with a per-second token bucket.

## 9. Sliding window log

Stores timestamps of **recent requests** inside `[now-W, now]`. On each request:

1. Prune timestamps older than `now-W`.
2. Count remaining entries.
3. If below limit, record the new timestamp and admit.
4. Otherwise deny and estimate when a slot frees.

### 9.1. Example

Limit 3 requests in 10 seconds. Requests at `t=0`, `t=3`, `t=8` succeed; a request at `t=9` is rejected because the window still holds all three timestamps.

### 9.2. Advantages

Enforces the limit across **every sliding window**, eliminating double-bursts across fixed boundaries. Valuable where short bursts are dangerous.

### 9.3. Cost

Storing per-event timestamps drives memory and write amplification at high traffic or high key counts. Enforce TTLs, pruning, caps, and atomic coordination—especially with distributed sorted sets.

### 9.4. Race conditions

Counting and appending in two separate commands lets concurrent requests slip past the cap. Use atomic scripts/transactions or store primitives.

### 9.5. Window boundary convention

Define clearly whether `now-W` is inclusive or exclusive, and test exact boundary timestamps. Off-by-1ms differences flake tests unless time sources are deterministic.

## 10. Sliding-window counter (approximate)

Combines **counters from the current and previous windows**, weighted by elapsed overlap:

\[
\operatorname{estimatedCount}
\approx C_{\mathrm{current}}
+ C_{\mathrm{previous}}\left(1-\frac{e}{W}\right)
\]

Where `e` is elapsed time into the current window and `W` is window length.

### 10.1. Example

15 seconds into a 60-second window, `previous = 40`, `current = 12`:

\[
12+40(1-15/60)=42
\]

The estimate 42 does not mean **exactly** 42 events occurred in the trailing 60 seconds, because exact timestamps inside the previous window are unknown.

### 10.2. Pros and cons

Uses far less memory than sliding logs while smoothing fixed-window boundary spikes. However, it is an **approximation**; avoid it when policy demands strict exact counts over arbitrary windows.

### 10.3. Atomic updates still apply

If current and previous counters update or read inconsistently across nodes, accuracy drifts further. Define consistency models and test under concurrency.

### 10.4. Combining across layers

A sliding counter at the gateway and a fixed daily quota in the app can complement each other, provided client-visible `Retry-After` semantics accurately match whichever limit rejected.

## 11. Token bucket: controlled bursts

A **token bucket** has capacity `B` tokens and refill rate `r` tokens/second. A request of "cost" `w` tokens succeeds if at least `w` tokens remain, subtracting `w`.

During idle intervals, tokens refill up to `B`. Clients can spend accumulated bursts without sustaining rates above `r` long-term.

### 11.1. Formulas

Given `T_old` tokens at `t_old` and a request arriving at `t`:

\[
T_{\mathrm{refilled}}=\min\left(B,\ T_{\mathrm{old}}+r\max(0,t-t_{\mathrm{old}})\right)
\]

If `T_refilled >= w`, allow and store `T_new = T_refilled - w`. Otherwise deny/defer and retain state per policy.

Minimum wait to accumulate enough tokens for cost `w` (when `r > 0`):

\[
\operatorname{wait}=\frac{\max(0,w-T_{\mathrm{refilled}})}{r}
\]

### 11.2. Example

Capacity 10, refill 2 tokens/second. A client holding 10 tokens can burst 10 cost-1 requests immediately; afterward, 1 idle second refills roughly 2 tokens.

This does not guarantee the backend survives **10 heavy exports simultaneously**. Pair token buckets with concurrency/bulkhead limits whenever requests run long.

### 11.3. Advantages

- Intuitive burst capacity tuning.
- Compact state (`tokens`, `last_refill`).
- Straightforward wait-time calculation.
- Natural support for **weighted requests** via cost `w`.
- Suits APIs with legitimate occasional bursts.

### 11.4. Common pitfalls

- Double-refilling due to races across instances.
- Unchecked backward/forward clock jumps.
- Initializing every new key with a full bucket, enabling bypasses via identity churn.
- Setting capacity higher than downstream concurrency tolerance.
- Charging cost only after expensive work finishes.
- Retaining keys without TTLs until memory exhausts.
- Permitting `cost > capacity` with infinite retries (requests can never succeed).

### 11.5. When to charge

Policies may charge **upon admission** or reserve upfront and settle actual usage upon completion. Define refund rules strictly, as refunding errors carelessly lets attackers trigger costly work for "zero quota."

## 12. Leaky bucket and bounded queues

**Leaky bucket** typically models a buffer/queue absorbing bursty arrivals and draining at a steady rate. Some implementations use virtual scheduling instead of a physical queue; terminology varies, so check **your exact library's semantics**.

~~~text
Incoming requests -> bounded queue -> constant/controlled service rate
                        |
                        +-- overflow: reject or backpressure
~~~

### 12.1. Advantages

Smooths bursts before steady-rate downstreams: email senders, export builders, queue writers, or third-party APIs with strict QPS contracts.

### 12.2. Limitations

Deep queues inflate **latency** and consume memory. If sustained arrival rates exceed service rates, any finite queue eventually fills—queues cannot invent missing capacity.

### 12.3. Overflow policy

When full, fail fast, drop by priority, or instruct clients to retry. Never silently accept and discard side-effecting requests.

### 12.4. Queued work still needs authorization

A queued webhook or job may arrive while a token is valid yet execute hours later. Re-validate schemas, resource permissions, idempotency, and job expiries at execution time—never treat "already queued" as permanent authorization.

### 12.5. Choosing between leaky bucket and token bucket

When downstreams demand steady pacing, bounded queues/leaky scheduling fit well. When bursts are desirable within a capped average rate, token buckets are more intuitive. Both can operate at different layers.

## 13. GCRA: limiting via theoretical arrival time

**Generic Cell Rate Algorithm (GCRA)** tracks a **theoretical arrival time (TAT)**, expressing rate and burst policies with compact per-key state.

Given ideal interval `I` between requests and burst tolerance `τ`:

- A request arriving at `t` is compared against `TAT - τ`.
- If too early, it is rejected.
- If admitted, the theoretical time updates to `max(t, TAT) + I` for a cost-1 request.

### 13.1. When is GCRA useful?

When you want smooth rate enforcement with minimal state (a single timestamp) updated atomically in a shared store.

### 13.2. Mind burst parameter conventions

Exact mapping between `I`, `τ`, and "burst size" depends on implementation convention. Never copy token-bucket thresholds straight into GCRA without verifying via boundary tests.

### 13.3. Clocks and consistency

Nodes with skewed local clocks make conflicting decisions. Use server-side time from the shared store with atomic updates whenever multiple nodes share keys.

### 13.4. Avoid unnecessary complexity

If a low-traffic API needs only coarse limits, an atomic fixed window may suffice. Choosing GCRA or token buckets purely for sophistication adds no security by itself.

## 14. Concurrency limits: capping simultaneous in-flight work

Rate limiting governs **arrival rate**, while concurrency limiting governs **active in-flight work**. They are related yet non-interchangeable.

Given average arrival rate `λ` and average processing time `W`, average in-flight work relates via **Little's Law**:

\[
L=\lambda W
\]

This is a steady-state average relation, not a hard guarantee for bursts or tail latency.

### 14.1. Example

An export averages 10 seconds. Even 3 requests/second averages ~30 concurrent jobs without queues/concurrency caps. If the worker pool holds 8 slots, cap **active exports** and apply backpressure.

### 14.2. Bulkheads

**Bulkheads** partition resources by tenant, operation, or priority class—e.g., separating interactive search pools from PDF export pools so heavy jobs cannot starve login DB connections.

### 14.3. In-process semaphores

An in-process semaphore bounds concurrency inside **one process**; across 10 replicas, total concurrency multiplies by 10. Use distributed coordination or per-replica budgets sized to cluster capacity.

### 14.4. Distributed leases

Using Redis/DB as a distributed semaphore requires managing lease ownership, TTLs, renewals, crash cleanup, and **late workers** after lease expiry. A counter incremented at start and never decremented on crash locks out the service; an overly short TTL lets overlapping workers run concurrently.

### 14.5. Timeouts and cancellation

Client cancellation does not guarantee the backend stopped the query or renderer. Propagate cancellation where supported and release leases only when **work genuinely stops holding resources**.

## 15. Daily/monthly quotas and spend ceilings

Short-window rate limits do not replace **periodic quotas**, such as 5,000 document renders/day or 2 million LLM tokens/month per tenant.

### 15.1. Policy questions to settle

- Does reset follow UTC day, calendar month, rolling 24h, or billing cycle?
- Do failed operations count against quota?
- Do retries carrying the same idempotency key double-charge?
- Do admins/superusers have separate budgets?
- How do global pool caps and tenant quotas interact?
- Are critical workflows granted bounded grace allowances?
- Are grace/tier plans verified from trusted billing state?
- If the quota store lags, does policy keep budgets non-negative?

### 15.2. Avoid post-completion-only charging

For costly jobs, checking quota upfront and charging only at completion allows parallel requests to overshoot. Use **atomic reservation** or an admit/commit/refund lifecycle.

### 15.3. Refunds must be conditional

Refund only when work definitively **consumed negligible resources and produced zero side effects**, tied to idempotency keys. Clients causing repeated timeouts must not gain infinite "free retries" after burning backend capacity.

### 15.4. Estimated cost vs actual cost

Admission often relies on estimates. Combine upper bounds with runtime quotas; for LLMs, reserve based on `max_output_tokens` + prompt estimate, then settle actual usage per policy.

## 16. Multi-dimensional limits to prevent fairness collapse

Per-user limits alone fail when attackers create multiple accounts, partners rotate API keys, a tenant has many users, or one operation is extra heavy.

### 16.1. Multi-tier model

~~~text
Global service budget
  ├── Tenant A budget
  │     ├── User A1 budget
  │     └── User A2 budget
  └── Tenant B budget
        ├── User B1 budget
        └── User B2 budget

Per-operation:
  search / report-export / auth / upload / LLM
~~~

Requests must pass all applicable tiers (global, tenant, actor, operation cost) before entering expensive execution paths.

### 16.2. Charging multiple budgets needs atomic semantics

If you deduct the actor's quota and then find the tenant quota is empty, the actor loses tokens for a rejected request. Implement explicit **refund/rollback** or an atomic transaction/script checking all tiers before committing reservations.

### 16.3. Avoid "shadow success"

A limiter passing per-user checks while the global DB is out of capacity still breaks availability; enforce ordered admission and resource-pool guards. Never treat an allow decision from one limiter as waiving all downstream limits.

### 16.4. Excessive keys can DoS the limiter store

Tracking every combination of user × route × resource × source IP × header can explode memory cardinality. Use bounded namespaces, TTLs, eviction policies, and sampled metrics.

## 17. Weighted rate limiting by request "cost"

Not all API calls cost the same. `GET /health` differs from `POST /reports/export`; a 1-field GraphQL query differs from a deeply nested fan-out.

Use a token bucket deducting cost `w` computed from a **typed request model**:

~~~text
operation = list_reports          -> weight 1
operation = export_pdf            -> weight 10
operation = export_large_archive  -> weight 25
operation = llm_answer_short      -> estimated weight by tokens/tools
~~~

Weights are illustrative, **not universal recommendations**. Measure real capacity, SLAs, and resource costs.

### 17.1. Costs must be server-estimated

Never trust client headers like `X-Request-Cost: 1` to lower deductions. Derive weights from route metadata, validated DTOs, query-plan/complexity analyzers, and server-owned resource attributes.

### 17.2. Pre-execution complexity analysis

For GraphQL and query builders, inspect the **parsed AST against the grammar**, scoring depth, fan-out, and aliases before execution. Never wait for an expensive query to finish before charging.

### 17.3. Runtime cost can still exceed estimates

A seemingly cheap filter may trigger a full table scan; a few CSV rows can carry massive cells; an LLM tool call can fan out downstream. Keep statement timeouts, response-size caps, recursion/fan-out caps, and concurrency quotas active.

### 17.4. Priority classes

If all traffic shares one bucket, bulk background exports can block interactive logins. Define priority lanes and reserved capacity for critical paths instead of one global shared limit.

## 18. Rate limiting around SQL/NoSQL queries

### 18.1. Fix the query sink first

Prepared statements, validated DSLs, strict operator/identifier allowlists, and tenant predicates remain **foundational requirements**. Rate limiting never makes concatenated queries safe.

### 18.2. Dimensions to budget

- Per-actor/tenant call rate to search endpoints.
- Query complexity, ranges, date spans, and page sizes.
- Max returned rows and response bytes.
- DB statement timeouts.
- Connection pool size and active query concurrency.
- Dedicated caps for heavy aggregate/report endpoints.
- Per-tenant export/bulk quotas.
- Cached results strictly scoped by ACL/tenant.

### 18.3. API pagination

Clients requesting giant page sizes overload the DB even if billed 1 rate-limit token. Enforce schema max page sizes, proper cursor/keyset pagination, response byte limits, and indexed queries.

### 18.4. N+1 and fan-out

An endpoint issuing 100 SQL queries per HTTP request is not protected by `100 user requests/minute`. Batch queries at the data layer, account for downstream query counts, and cap concurrency.

### 18.5. Cache warnings

Caching lowers DB load, yet cache-key injection or missing actor/tenant partitioning leaks data. Never let users inject raw strings into cache keys or quota namespaces.

## 19. Regex/ReDoS: rate limits do not replace time bounds

ReDoS happens when regex patterns/inputs cause excessive engine work, typically through backtracking.

~~~javascript
// Risk candidate: arbitrary user regex evaluated on large data.
const re = new RegExp(req.body.pattern);
const found = re.test(documentText);
~~~

### 19.1. When only literal search is needed

Use plain string search or runtime-escaped literals instead of arbitrary regex syntax. When users must author regexes, bound grammar, pattern length, input length, execution time, and concurrency per engine.

### 19.2. Defense ordering

1. Parse/validate inputs and size caps.
2. Cost/complexity admission.
3. Per-actor/per-tenant rate limits.
4. Worker isolation and concurrency caps.
5. Runtime-effective timeouts/cancellation.
6. Monitor latency, CPU, and denials.

### 19.3. A single request can stall a thread long-term

Even 1 request/minute fails if one regex blocks the event loop. Enforce **per-request execution bounds** or linear-time engines.

### 19.4. Never trust a single timing benchmark

Performance shifts with engine version, input size, CPU, and JIT optimizations. Use bounded test fixtures in isolated environments rather than sending pathological patterns to production.

## 20. Uploads, archive extraction, and parser workloads

For uploads, request counts fail to reflect **bytes and processing cost**. Small wire payloads can explode into heavy CPU, RAM, or disk load after decompression, OCR, or parsing.

### 20.1. Independent limits

- Edge and app request body sizes.
- File/part counts per multipart request.
- Per-file compressed bytes.
- Decompressed bytes/ratios, nesting depth, and archive entry counts.
- Parser time/memory and PDF/OCR page counts.
- Storage quotas per actor/tenant.
- Concurrent upload/parse jobs.
- Background worker queue depths.
- Output sizes and retention/cleanup.

### 20.2. Enforce limits as early as possible

If body-parsing middleware buffers 2 GB into RAM before the rate limiter runs, "10 uploads/minute" will not stop OOM. Enforce ingress byte caps, streaming parsers, and early admission prior to heavy parsing.

### 20.3. Upload identity and resource authorization

Filenames, MIME headers, and original paths are untrusted metadata. Validate content types safely, assign server-owned storage keys, enforce tenant ACLs, and deny host filesystem access to upload workers.

### 20.4. Partial uploads and aborted connections

When clients abort mid-upload, clean up partial temp bytes, release semaphores only after work truly stops, and apply consistent quota charging rules so ghost uploads do not leak active slots.

## 21. OS commands, renderers, and template compilation

APIs generating PDFs, invoking converters, compiling expressions, or rendering templates trigger **heavy, privileged work**.

### 21.1. Root-cause injection protections

- Never concatenate raw request strings into shell commands.
- Use fixed executables and typed `argv`.
- Restrict CLI flags via enums/allowlists to block argument injection.
- Keep template sources trusted or inside reviewed restricted DSLs.
- Validate asset IDs, tenant scopes, and file permissions in the backend.

Add rate limiting **after or alongside** these boundaries.

### 21.2. Resource policy

| Resource | Control |
| --- | --- |
| Spawn count | Per-user/tenant token buckets and global active process cap |
| CPU/memory | Container/process quotas and timeouts |
| Open files | Safe temp paths/handles, per-worker limits |
| Disk usage | Artifact size caps, tenant storage quotas |
| Network | Egress policies and allowlists |
| Queue | Bounded pending jobs, deduplication |
| Output | Byte, page, and attachment limits |

### 21.3. Avoid keeping HTTP requests open for minutes unnecessarily

Long exports should spawn **asynchronous jobs** returning a job ID, paired with bounded status polling or notifications. Moving to queues does not replace rate limiting: cap both job creation and worker concurrency.

### 21.4. Reject before spawning processes

Enforce admission before `spawn`, temp file creation, or costly setup. When out of budget, deny cleanly rather than spawning processes only to kill them.

## 22. GraphQL: query complexity, depth, aliases, and batching

One GraphQL HTTP request can execute dozens of resolvers, aliases, and nested lists, so `100 HTTP requests/minute` poorly reflects backend load.

### 22.1. Conceptual example

~~~graphql
query LargeQuery {
  properties {
    units {
      leases {
        invoices {
          lineItems {
            description
            amount
          }
        }
      }
    }
  }
}
~~~

Shown to illustrate **nested fan-out**. Actual cost depends on schema, cardinality, pagination, DataLoaders, and resolver design; one cannot judge DoS from field names alone.

### 22.2. AST-based controls

- Cap query depth and selection counts.
- Score field weights, nested lists, and multiplicative fan-out.
- Cap `first`/`last`/page sizes.
- Cap aliases, operations, and HTTP query batches.
- Cap variable counts/bytes and request bodies.
- Separate mutation quotas from read query quotas.
- Enforce resolver DB timeouts, N+1 batching, and scoped caching.
- Enforce per-actor, per-tenant, and global cost budgets.

### 22.3. Never rely solely on query string length

Short queries can hit expensive fields; long queries can repeat cheap fields or fragments. AST-aware complexity analysis beats byte length, calibrated continuously via runtime metrics.

### 22.4. Introspection and schema discovery

Restricting introspection may fit your threat model, yet **does not replace authorization or complexity controls**. Costly queries need zero introspection.

### 22.5. Persisted queries

Allowlisted persisted operations curb arbitrary query structures when implemented properly, yet still need rules for variables, pagination, actor authz, and cost. Never treat a client-sent query hash as permission.

### 22.6. Gateway bypasses

Batching multiple operations in a single HTTP request bypasses request-counting limiters. Score **every operation and the aggregate batch cost**, including mutation fan-out.

## 23. LLM, RAG, and agent tool usage budgets

AI applications introduce specialized cost units: input/output tokens, model tiers, retrieved chunks, vector searches, tool calls, embeddings, external API calls, and context windows.

### 23.1. Do not count only chat messages

One massive prompt can cost far more than 100 short turns. One agent can fire dozens of search/tool calls in a **single user turn**. Budget:

- Requests per user/tenant.
- Input tokens and max context length.
- Output tokens and stop conditions.
- Tool calls per turn and tool-call depth.
- Parallel agent/tool fan-out.
- Retrieved chunk counts and bytes.
- External API requests and monetary spend.
- Concurrent long-running jobs.
- Memory writes and artifact creation.

### 23.2. Server-owned cost estimates

Never let clients or models claim `cost=1`. Use model-specific tokenizers/API estimates, set `max_output_tokens`, reserve capacity upfront, and settle actual usage from provider receipts per policy.

### 23.3. Rate limits do not stop prompt injection

Untrusted RAG text can provoke unauthorized tool calls even at 1 message/minute. Tool executors must enforce strict schemas, actor/tenant/resource authorization, approvals, and egress rules; budgets add a secondary guardrail against runaway loops.

### 23.4. Bounding agent loops

Agents can loop `reason → call tool → read result → call tool`. Cap max steps, tool-call budgets, deadlines, cost caps, and circuit breakers. Once capped, stop cleanly and report status rather than looping endlessly on "retries."

### 23.5. Fairness across tenants

In SaaS apps, one tenant calling expensive models must not drain shared provider quotas for others. Use reserved capacity or plan-weighted budgets while preventing clients from forging subscription claims.

### 23.6. Never log raw prompts/outputs unconditionally

Emit telemetry for token counts, operations, model IDs, and denial reasons without storing sensitive raw text everywhere. Apply privacy, access, and retention rules to traces.

## 24. Authentication, password resets, and enumeration

Login, OTP, password reset, and invite endpoints face brute force, account enumeration, and notification flooding.

### 24.1. A single IP limit is insufficient

Attackers rotate IPs while legitimate users share NATs. Layer signals:

- Trusted client IP/network budgets pre-auth.
- Account/credential-target budgets using contract-canonicalized identifiers.
- Global login/auth service capacity caps.
- Post-auth per-user session/token budgets.
- CAPTCHAs/challenges or risk friction where appropriate.
- OTP send caps and resend cooldowns.
- SMS/email provider quotas.
- Enumeration/failure monitoring without exposing account existence.

### 24.2. Avoid creating account-existence oracles

If existing emails trigger 429 while non-existent emails immediately return 200, attackers enumerate accounts. Design uniform responses, timing, and target limits to minimize information disclosure without locking out legitimate recovery.

### 24.3. Resetting counters on success?

No single rule fits all services. Resetting all failure counters on one success can let attackers abuse valid sessions to probe around limits. Separate per-credential, per-device, per-IP, and rolling-window tracking per threat model.

### 24.4. Account lockout is double-edged

Hard lockouts allow attackers to **DoS legitimate users out of their accounts**. Prefer adaptive friction, challenges, progressive cooldowns, alerts, and trusted recovery flows. Never let unauthenticated failed logins permanently lock tenants or accounts.

### 24.5. Rate limits do not replace strong authentication

Maintain proper credential hashing, MFA where appropriate, secure sessions, CSRF defenses, and authorization. Throttling slows guessing; it never fixes leaked passwords or auth bypasses.

## 25. Webhooks: rate limiting, authentication, and idempotency

Webhook receivers face traffic bursts from partners and post-outage retry waves, carrying untrusted data toward SQL/NoSQL/template/OS sinks in workers.

### 25.1. Recommended processing order

1. Cap body sizes and connections at ingress.
2. Verify sender signatures per protocol, checking replay/timestamps where applicable.
3. Resolve trusted partner/tenant identity.
4. Apply partner/tenant/operation admission quotas.
5. Parse and validate typed event schemas.
6. Deduplicate via verified event IDs / idempotency keys.
7. Enqueue into bounded queues with worker concurrency and downstream quotas.
8. Enforce safe sink APIs and authorization/resource checks during execution.

Some deployments add lightweight pre-auth throttling to protect signature-verification CPU, while **never using unverified sender headers as trusted limiter identities**.

### 25.2. Handling legitimate retries

Partners retry when responses drop; if every retry creates a new job, rate limiters will not save data integrity. Use atomic idempotency tracking to prevent duplicate side effects.

### 25.3. Avoid triggering partner retry storms

If a partner retries aggressively on 429/500, align status codes and `Retry-After` with the **partner's webhook contract** rather than assuming every sender honors `Retry-After`. Bounded intake queues can smooth spikes safely without infinite acceptance.

### 25.4. Under overload

Apply sender backpressure, bounded queues/DLQs, per-tenant fairness, bounded worker autoscaling, and overload shedding. Workers must handle cancellations, timeouts, and poison messages safely.

## 26. Background jobs and queue fairness

Returning HTTP 202 for exports still allows 100,000 enqueued jobs/minute to overwhelm storage and workers.

### 26.1. Four separate limits

- Job submissions per tenant/time window.
- Queued jobs per tenant and globally.
- Active running jobs per tenant and worker class.
- Per-job CPU, memory, time, and output size.

### 26.2. Deduplication and idempotency

Avoid spawning new jobs when retries reference an identical in-flight or completed operation per policy. Scope idempotency keys by actor, tenant, and action so clients cannot guess keys to hijack another tenant's jobs.

### 26.3. Priority classes

Urgent/security workflows must not starve behind bulk exports. Partition queues or use weighted fair scheduling, never letting tenants tag all jobs as "high priority."

### 26.4. Poison messages

Messages crashing workers must not retry forever and tie up slots. Enforce bounded attempts, backoff, DLQs, alerting, and safe schema/version migrations. **Never fall back to an unsafe permissive parser on retries.**

### 26.5. Worker-side enforcement

Even after passing HTTP limiters, workers must enforce process, concurrency, and time quotas, because internal schedulers and admin tasks enqueue jobs directly.

## 27. Client retries, exponential backoff, and jitter

When a server returns 429 and all clients retry at the exact same instant, they cause a **thundering herd**. Clients must follow server hints with jittered backoff.

### 27.1. Basic exponential backoff

~~~text
attempt 0: backoff base
attempt 1: backoff 2 * base
attempt 2: backoff 4 * base
...
cap at maximum delay
add randomized jitter
stop after retry budget/deadline
~~~

This describes the algorithm, not a blanket rule for every status code. Only retry operations safe under idempotency.

### 27.2. `Retry-After` and backoff

When a server returns a valid `Retry-After`, clients should wait at least that duration per contract, adding backoff/jitter as needed. Never treat the header as a mandate to retry if the user canceled or the overall deadline expired.

### 27.3. Operations that must not retry blindly

Non-idempotent mutations (creating contracts, payments, sending emails) may already have committed before a timeout. Use idempotency keys, status lookups, and reconciliation instead of blindly replaying on 429/503/timeout.

### 27.4. End-to-end client deadlines

If a client's overall deadline is 30 seconds, retrying 3 times with 30-second timeouts each breaks the budget. Enforce **overall deadline + per-attempt timeout + retry budget**.

## 28. Reverse proxies, Forwarded headers, and IP spoofing

A classic rate-limiter bypass reads `X-Forwarded-For` or `Forwarded` without validating the proxy chain.

~~~javascript
// ANTI-PATTERN: clients can forge this header directly.
const ip = req.headers["x-forwarded-for"]?.split(",")[0];
const key = "ip:" + ip;
~~~

If the edge fails to strip/normalize headers, attackers forge a fresh IP key on every call; conversely, picking the CDN's IP lumps all users into one shared bucket.

### 28.1. Trusted proxy chains

- Map the exact path: client → CDN → load balancer → app.
- Trust forwarded headers only from verified proxy CIDRs/identities.
- Configure the edge to sanitize client-supplied forwarded headers.
- Block direct-to-origin traffic bypassing trusted ingress.
- Configure the server/framework's trusted proxy hop count accurately.
- Test IPv4, IPv6, ports, duplicate/malformed headers, and CDN behavior.

### 28.2. Never blindly pick the "first IP" across topologies

Extracting client IP depends on trusted hops and whether proxies append or replace headers. Use your stack's verified proxy-parsing algorithm rather than `split(",")[0]`.

### 28.3. IPv6 and key normalization

Clients rotate IPv6 addresses frequently within prefixes. If grouping by prefix (e.g., `/64`), weigh fairness, privacy, and collateral impact carefully rather than choosing overly broad masks.

### 28.4. IP is not identity

Even a real IP does not verify user, admin, or tenant identity. Post-auth limits should key on verified user/tenant/API key identities, keeping IP controls as a pre-auth/anti-abuse layer.

## 29. Distributed rate limiting: shared state and consistency

Across multiple API replicas, **per-pod in-memory counters** fail to enforce global limits. With 10 pods each allowing 100 req/min, evenly balanced traffic reaches 1,000 req/min.

### 29.1. Shared state stores

Redis or datastores supporting atomic transactions/scripts commonly host shared counters and buckets, or gateways provide native distributed limiters. Regardless of vendor, verify:

- Atomic check-and-update per key.
- TTLs and bounded memory.
- Consistent time calculations.
- Cross-replica routing.
- Behavior during store lag or outages.
- Per-region vs global scope policies.
- Protection against hot keys and store DoS.

### 29.2. Strong vs eventual consistency

Eventually consistent cross-region counters allow temporary overshoots when regions admit concurrently. Where dangerous resources demand **hard upper bounds**, use stronger coordination or partitioned regional budgets, accepting the latency/availability tradeoffs.

### 29.3. Sharding

Sharding by key scales well, yet a single global key becomes a hotspot. Partition global capacity across regions/shards and reinforce downstream with local concurrency/resource caps, explicitly documenting overshoot tolerances.

### 29.4. Cross-region traffic

A tenant hitting multiple regions simultaneously can burn global quotas faster if each region holds a full bucket. Allocate **per-region sub-quotas** or use a central coordinator, documenting exact consistency guarantees instead of claiming strict global limits that do not hold.

### 29.5. Distributed clock issues

Skewed app node clocks distort refill and expiry calculations. Prefer shared-store server time for high-consistency limits, guard against backward clock jumps, use monotonic clocks locally, and verify with deterministic tests.

## 30. Atomic Redis counters: preventing check-then-set races

Anti-pattern:

~~~text
GET counter
if counter < limit:
    SET counter = counter + 1
    allow
~~~

Two concurrent requests both read `counter < limit` and both proceed. Use **atomic check-and-increment** or equivalent primitives.

### 30.1. Basic fixed-window design

Construct keys from `policy_id + trusted_identity + window_id`. Inside an atomic script:

1. Read current counter.
2. If already at/above limit, deny (without incrementing, per policy).
3. If capacity remains, increment counter.
4. Set TTL when creating the key.
5. Return `{allowed, remaining, reset}` per contract.

### 30.2. TTL is not business authorization

TTLs expire state; they never authorize callers to run operations. Enforce auth, tenant ACLs, and schema checks separately.

### 30.3. Hot keys and collisions

Global keys suffer lock/shard contention; client-chosen keys cause memory blow-ups. Use versioned namespaces, route templates, and trusted opaque IDs.

### 30.4. Do not wipe all counters on deployment

If limiter state lives in pod memory and resets on every rollout, attackers regain fresh burst budgets during deployments. Distributed stores must preserve state across rollouts with safe version/key migrations.

### 30.5. Deleted accounts and rotated API keys

Keep bounded TTLs and design policies covering reissued identities and API key rotations so rotating keys cannot mint infinite fresh quotas—for example, sharing tenant/global budgets across keys.

## 31. Redis Lua example: atomic check-and-increment

A Redis script executes **check-and-increment atomically** on a Redis primary. This snippet illustrates a fixed window for **one key**, not a full production limiter.

### 31.1. Script contract

- `KEYS[1]`: server-generated key combining policy ID, trusted actor identity, and window ID.
- `ARGV[1]`: positive integer limit.
- `ARGV[2]`: TTL in milliseconds extending slightly past the window boundary.
- Returns `{allowed, remaining, ttl_ms}`.

~~~lua
-- Atomic fixed-window admission, with trusted arguments.
local key = KEYS[1]
local limit = tonumber(ARGV[1])
local ttl_ms = tonumber(ARGV[2])

if not limit or not ttl_ms or
   limit < 1 or ttl_ms < 1 then
  return redis.error_reply("INVALID_POLICY")
end

local current = tonumber(redis.call("GET", key) or "0")

if current >= limit then
  return {0, 0, redis.call("PTTL", key)}
end

local next_count = redis.call("INCR", key)

if next_count == 1 or redis.call("PTTL", key) == -1 then
  redis.call("PEXPIRE", key, ttl_ms)
end

return {
  1,
  math.max(0, limit - next_count),
  redis.call("PTTL", key)
}
~~~

### 31.2. Why there is no check-then-set race

Redis executes Lua scripts atomically under its script execution semantics. Two concurrent requests hitting the same key/primary cannot both observe `count = limit - 1` and both get admitted. **Failover, replication consistency, timeouts, and multi-region coordination** still need separate review.

### 31.3. Constructing fixed-window keys

~~~text
window_id = floor(server_now_ms / window_ms)
key = "rl:v1:tenant:<opaque-trusted-id>:export:<window_id>"
ttl_ms = remaining_window_ms + bounded_cleanup_grace_ms
~~~

Pseudocode; never embed raw user agents, query strings, or emails in keys. Ensure TTL outlives the window. Clock skew across app nodes can cause mismatched `window_id` values; for strict caps, share a time source or use Redis `TIME` carefully per cluster rules.

### 31.4. Production review notes

- Validate `limit` and `ttl_ms` are finite integers within allowed ranges, not merely `> 0`.
- Bound namespaces, key lengths, TTLs, and total key cardinality.
- Prevent other apps from overwriting keys with incompatible types; handle Redis errors per fail-policy.
- Handle `PTTL=-1` (missing expiry) and `PTTL=-2` (missing key) accurately.
- Multi-key scripts on Redis Cluster must respect hash slots.
- Failover can lose recent writes depending on replication/durability settings.
- This script counts **requests**, lacking weighted cost, quota settlement, or concurrency leases.
- Denied events must not increment the counter; log audits/metrics separately.
- Test overload and store outages rather than assuming a Lua script solves all resilience.

## 32. JavaScript Token Bucket: testable core logic

An in-memory token bucket is useful for unit tests or single-process limits, **not cluster-wide enforcement across replicas**.

~~~javascript
export class TokenBucket {
  constructor({ capacity, refillPerSecond, clockMs }) {
    if (!Number.isFinite(capacity) || capacity <= 0 ||
        !Number.isFinite(refillPerSecond) ||
        refillPerSecond <= 0 ||
        typeof clockMs !== "function") {
      throw new TypeError("INVALID_BUCKET_CONFIG");
    }

    const firstTime = clockMs();
    if (!Number.isFinite(firstTime)) {
      throw new TypeError("INVALID_CLOCK");
    }

    this.capacity = capacity;
    this.refillPerMs = refillPerSecond / 1000;
    this.clockMs = clockMs;
    this.tokens = capacity;
    this.lastMs = firstTime;
  }

  take(cost = 1) {
    if (!Number.isFinite(cost) || cost <= 0 ||
        cost > this.capacity) {
      throw new TypeError("INVALID_COST");
    }

    const now = this.clockMs();
    if (!Number.isFinite(now)) {
      throw new Error("INVALID_CLOCK");
    }

    const elapsed = Math.max(0, now - this.lastMs);
    this.tokens = Math.min(
      this.capacity,
      this.tokens + elapsed * this.refillPerMs,
    );
    this.lastMs = Math.max(now, this.lastMs);

    if (this.tokens >= cost) {
      this.tokens -= cost;
      return {
        allowed: true,
        remaining: this.tokens,
        retryAfterSeconds: 0,
      };
    }

    const missing = cost - this.tokens;
    return {
      allowed: false,
      remaining: this.tokens,
      retryAfterSeconds:
        Math.ceil(missing / this.refillPerMs / 1000),
    };
  }
}
~~~

### 32.1. Why inject `clockMs`?

Tests avoid depending on wall-clock timers or sleeps. In production runtimes, pass a process monotonic time source. Distributed limiters need shared-store time and atomic updates or explicitly documented overshoot tolerances.

### 32.2. Cost exceeding capacity

This sample rejects `cost > capacity` instead of returning an impossible wait time. Production may route exceptionally costly tasks to dedicated queues/quotas; never let clients supply arbitrary `cost`.

### 32.3. Example limitations

- No key registry, TTLs, or eviction cleanup.
- No cross-thread/cross-process synchronization.
- Floating-point precision may need care near exact boundaries.
- No quota settlement/refunds, metrics, or store failover.
- Does not replace concurrency/semaphore caps.
- Capacity and refill rates must remain server-owned.

## 33. Token bucket unit tests with fake clocks

~~~javascript
import assert from "node:assert/strict";
import test from "node:test";
import { TokenBucket } from "./token-bucket.js";

test("allow a burst then reject", () => {
  let now = 0;
  const bucket = new TokenBucket({
    capacity: 3,
    refillPerSecond: 1,
    clockMs: () => now,
  });

  assert.equal(bucket.take().allowed, true);
  assert.equal(bucket.take().allowed, true);
  assert.equal(bucket.take().allowed, true);

  const result = bucket.take();
  assert.equal(result.allowed, false);
  assert.equal(result.retryAfterSeconds, 1);
});

test("refill according to elapsed time", () => {
  let now = 0;
  const bucket = new TokenBucket({
    capacity: 2,
    refillPerSecond: 2,
    clockMs: () => now,
  });

  assert.equal(bucket.take(2).allowed, true);
  assert.equal(bucket.take().allowed, false);

  now = 500;
  assert.equal(bucket.take().allowed, true);
  assert.equal(bucket.take().allowed, false);
});

test("invalid costs are rejected", () => {
  const bucket = new TokenBucket({
    capacity: 2,
    refillPerSecond: 1,
    clockMs: () => 0,
  });

  assert.throws(() => bucket.take(3), /INVALID_COST/);
  assert.throws(() => bucket.take(0), /INVALID_COST/);
});

test("clock moving backwards grants no refill", () => {
  let now = 1000;
  const bucket = new TokenBucket({
    capacity: 1,
    refillPerSecond: 1,
    clockMs: () => now,
  });

  assert.equal(bucket.take().allowed, true);
  now = 900;
  assert.equal(bucket.take().allowed, false);
  now = 1000;
  assert.equal(bucket.take().allowed, false);
  now = 2000;
  assert.equal(bucket.take().allowed, true);
});
~~~

### 33.1. Additional tests needed

Multi-unit costs, token cap after long idle periods, exact boundaries, invalid clocks, key TTLs, and saturation. For distributed stores, test concurrent calls across multiple instances, restarts/failovers, and clock skew; unit math alone is insufficient.

### 33.2. Never treat microbenchmarks as safety proof

A fast microbenchmark of this class does not prove the real app survives SQL, GraphQL, or LLM load. Run integration/load tests monitoring downstream resources.

## 34. Express middleware: actor keys and pre-handler rejection

Assume `getActor(req)` comes from verified auth middleware and `limiter.take` is an **atomic/shared limiter**:

~~~javascript
function limitExports({ getActor, limiter }) {
  return async (req, res, next) => {
    try {
      const actor = getActor(req);
      if (!actor || !actor.userId || !actor.tenantId) {
        return res.status(401).json({
          error: { code: "AUTH_REQUIRED" },
        });
      }

      const key = [
        "export",
        actor.tenantId,
        actor.userId,
      ].join(":");

      const decision = await limiter.take({
        key,
        cost: 1,
      });

      if (!decision.allowed) {
        const retry = Math.max(
          1,
          Math.ceil(decision.retryAfterSeconds || 1),
        );
        res.setHeader("Retry-After", String(retry));
        res.setHeader("Cache-Control", "no-store");
        return res.status(429).json({
          error: {
            code: "RATE_LIMITED",
            message: "Too many requests.",
          },
        });
      }

      return next();
    } catch (error) {
      return next(error);
    }
  };
}
~~~

### 34.1. Note what this code does not yet handle

- Auth context and trusted actor IDs must be server-verified, never from client headers.
- `cost=1` fits only when policy considers requests roughly uniform.
- Missing limiter/store errors pass to the error handler rather than silently allowing.
- Per-tenant/global budgets and concurrency are omitted from this snippet.
- Strict schemas, resource authz, idempotency, and safe query/process APIs belong downstream.
- Identity keys need bounded length/namespaces; this key format is illustrative.
- Edge/ingress body-size limits must run before expensive body parsing.
- Across multiple replicas, an in-process limiter object will not enforce global limits.

### 34.2. Preserve middleware ordering

Coarse pre-auth limiting and size caps at the edge → authentication → per-actor/per-tenant limiting → cost validation before expensive sinks. Each layer has distinct goals, and gateways may generate 429s earlier.

### 34.3. Never treat 429 checks as resource authorization

Passing the limiter does not authorize access to any resource; repositories and services must still enforce user/tenant permissions. Exhausting quota and retrying later must never elevate privileges.

## 35. HTTP 429 and `Retry-After`

HTTP `429 Too Many Requests` is standard when callers exceed rate policy. Include `Retry-After` as **delta-seconds** or an HTTP-date.

~~~http
HTTP/1.1 429 Too Many Requests
Content-Type: application/json
Cache-Control: no-store
Retry-After: 5

{"error":{"code":"RATE_LIMITED","message":"Too many requests."}}
~~~

### 35.1. Distinguish status codes

| Status | Typical meaning |
| --- | --- |
| `429` | Client/actor exceeded rate policy |
| `503` | Service temporarily unavailable / overloaded |
| `413` | Request content exceeds supported size |
| `401/403` | Unauthenticated / unauthorized |
| `400/422` | Input violates contract |

Never collapse every failure into 429. HTTP parsers and proxies can emit errors before the app runs; align error contracts across layers.

### 35.2. `Retry-After` is not a reservation

Even if the server suggests 5 seconds, other clients may consume capacity before the caller returns. It is a **current-state hint**, not a guarantee the next call succeeds.

### 35.3. Client backoff and jitter

Clients should combine `Retry-After` with bounded retry budgets, exponential backoff/jitter, and overall deadlines. Never retry non-idempotent mutations blindly, especially on post-commit timeouts.

### 35.4. Caching and privacy

Actor-scoped 429 responses may need `Cache-Control: no-store` so shared caches never serve one user's 429 to another. Never leak internal limiter keys, emails/tenants, raw counters, or account-existence signals unnecessarily.

### 35.5. Clocks

HTTP-date `Retry-After` headers suffer from clock skew; `delta-seconds` is simpler for short delays. Derive values strictly from algorithm/server policy, never client inputs.

## 36. Rate-limit metadata for clients

Some APIs expose limit, remaining, and reset metadata via response headers or SDK payloads. Exact field names vary by standard, provider, and version; align contracts with your client stack when adopting a standard.

### 36.1. Minimum clarity needed

- Which budget applies (user, tenant, operation, global).
- Cost unit (requests, jobs, tokens, complexity units).
- Window, refill, and burst semantics.
- Exact meaning of retry/reset hints.
- Whether clients may batch or queue.
- Behavior when multiple policies deny simultaneously.

### 36.2. Avoid misleading displays across multiple limits

If the actor has 20 tokens left while the tenant quota is exhausted, reporting `"remaining: 20"` confuses callers. Surface the governing bottleneck without leaking excessive internal topology.

### 36.3. Avoid exposing anti-abuse internals

Do not publish full fraud heuristics, tenant quota allocations, IP reputation scores, or raw cluster capacity. Public contracts give clients enough to behave properly; detailed internals belong in access-controlled telemetry.

### 36.4. SDK parsers must tolerate missing headers

Gateway-generated 429s may omit application headers. SDKs must never crash assuming every 429 includes a valid integer delay; fall back to bounded exponential backoff per contract.

## 37. When the limiter store fails: fail-open, fail-closed, and degraded modes

If Redis or the rate-limit service times out, apps need a **pre-decided failure policy**, never an ad-hoc `catch` waving all traffic through.

### 37.1. Policy options

| Policy | Behavior | Benefit | Risk |
| --- | --- | --- | --- |
| Fail closed | Reject when budget cannot be checked | Prevents uncontrolled costly work | Lower availability |
| Fail open | Allow traffic through | Preserves availability | Easy bypass if attackers overload store |
| Bounded degraded mode | Apply emergency local caps/capacity | Balances availability and risk | Global overshoot; bounds must be explicit |
| Queue pause | Pause expensive jobs | Keeps backend stable | Backlog / user delay |
| Disable route | Shut off risky feature | Simple containment | Feature disruption |

### 37.2. Decide per operation, not by gut feeling

Login/OTP sending, PDF exports, costly LLM tools, and payment-like mutations carry high risk when limits drop. Cheap health endpoints may stay open for monitoring. Choose by **risk, downstream capacity, and SLA** rather than one blanket rule.

### 37.3. Anti-pattern

~~~javascript
// Dangerous: whenever Redis errors, every request is admitted.
try {
  return await limiter.take(request);
} catch (error) {
  return { allowed: true };
}
~~~

If attackers can help overload the shared limiter store, this fallback disables protection right when traffic is most dangerous.

### 37.4. Degraded policies need explicit bounds

An in-memory local token bucket works while a shared store is down, yet each replica tracks its own budget. Across 20 pods, total admitted load multiplies; compute the **upper bound of degraded capacity** and keep hard downstream concurrency caps active.

### 37.5. Never let timeouts hang resources indefinitely

Every call to a limiter store needs timeouts and connection limits. Circuit breakers curb cascading failures, yet when tripped must run an **operation-specific fallback policy** with alerts, metrics, and incident owners so the app never silently runs fail-open for days.

## 38. Distributed fairness: atomicity, reservations, and leases

Distributed limiters must handle far more than incrementing a number:

- Concurrent arrivals across pods and regions.
- Clock skew and consistent window math.
- Redis failovers and replication lag.
- Counter eviction or premature key expiration.
- Actor/API key rotations and tenant plan changes.
- Charging actor + tenant + global budgets atomically.
- Retries/timeouts after tokens were already deducted.
- Worker crashes leaving concurrency slots occupied.
- Leases expiring while slow workers keep running.

### 38.1. Reserve upfront, settle afterward

For operations whose exact cost is unknown beforehand:

~~~text
1. AuthN + validate typed request
2. Estimate bounded maximum cost
3. Atomically reserve budget
4. AuthZ + execute authorized operation
5. Observe actual usage
6. Commit/settle or restricted refund
7. Audit outcome by idempotency key
~~~

In real flows, run authorization early **before any side effect**, and re-verify at time-of-use if resource state can change. Reservation never grants authorization.

### 38.2. Restrict refunds to prevent abuse

If every timed-out request received full token refunds, attackers could repeatedly launch heavy jobs and disconnect to burn free CPU. Define exact charge/cancel/settle rules backed by backend telemetry rather than client claims.

### 38.3. Leases and fencing

If Worker A's lease expires while A keeps running, Worker B may acquire a concurrent slot. For stateful writes, enforce **fencing tokens or version checks downstream**. Distributed semaphores alone never guarantee "at most one active writer."

### 38.4. Overshoot budgets

Eventually consistent regional counters can briefly exceed global limits. Document acceptable overshoot tolerances and backstop with DB/worker pool caps. Where strict caps are mandatory, use tighter coordination or partitioned regional allocations, accepting latency/availability tradeoffs.

### 38.5. Hot keys and cardinality

Global keys hit every request become hotspots; overly granular keys blow memory. Combine coarse early throttling, route normalization, bounded key TTLs, sharding/partitioning, and limiter store monitoring.

## 39. Observability: measure both denials and downstream cost

The goal is not merely driving 429 counts up. Good limiters **protect resources and fairness** while minimizing false positives.

| Metric | Question answered | Notes |
| --- | --- | --- |
| Allowed/denied decisions | How many requests are admitted? | Slice by policy/operation, not raw users |
| Denial reason | Tenant, actor, global, or cost budget? | Never expose anti-abuse internals to clients |
| `Retry-After` distribution | What delays are clients receiving? | Hint only, not a reservation |
| Limiter store errors/latency | Is the limiter healthy? | Alert on fail-mode triggers |
| Active workers/processes | Are concurrency caps holding? | Watch for leaked leases |
| Queue depth / oldest age | Is backlog causing starvation? | Measure by class and tenant tier |
| DB QPS/latency/timeouts | Did heavy queries drop? | Track by query shape/class |
| GraphQL complexity | Are cost weights accurate? | Include policy version |
| LLM token/tool spend | Spend and runaway agents? | Minimal privacy-safe fields |
| HTTP 4xx/5xx | UX regression vs overload? | Separate 429 from auth errors |
| Rate-limit key count | Is state cardinality exploding? | Monitor TTLs/evictions |
| Idempotency retries | Duplicate attempts/side effects? | Track via trusted events |
| Per-tenant fairness | Is Tenant A degrading Tenant B? | Avoid high-cardinality public labels |

### 39.1. Protect logs and metrics from DoS

Using raw URL paths, emails, API keys, or `User-Agent` strings as metric labels lets attackers create infinite time series. Use **route templates**, policy IDs, response classes, and bounded tenant tiers; store per-actor forensics in access-controlled audit logs where needed.

### 39.2. Structured logs and privacy

Log trusted request IDs, operations, policy versions, normalized decisions, estimated/actual costs, and latencies. Never dump raw secrets, cookies, `Authorization` headers, chat prompts, or full files into logs just to debug rate limits.

### 39.3. Zero 429s does not prove zero attacks

Injection can succeed in a single request. Linters/SAST, authz tests, DB/OS audits, input validation, and injection-safe APIs remain necessary even when rate limiters see normal traffic.

### 39.4. SLOs and error budgets

If tight limits trigger frequent 429s for legitimate traffic, availability and UX suffer. Track denial rates and tail latencies across service tiers against SLOs and capacity rather than total throughput alone.

## 40. Adaptive rate limiting and policy tuning

Thresholds can adjust based on observed load, risk signals, or subscription plans, subject to **hard bounds and governance**.

### 40.1. Appropriate signals

- Trusted plan/role/tenant tiers from backend state.
- Downstream saturation, CPU, queue depth, and latency.
- Measured query/job/token costs.
- Known scheduled batch windows.
- Audited incident states and operator overrides.
- Verified traffic baselines reducing false positives.

Never trust client-sent `X-Priority: high` or `X-Plan: enterprise` headers to raise quotas.

### 40.2. Adaptive thresholds must never remove hard caps

Under low load, policies may permit larger bursts while retaining hard caps on input size, query complexity, active jobs, and sink safety. Never let an adaptive controller inflate budgets unboundedly from short metric dips.

### 40.3. Client feedback loops

If 429s cause immediate retries, traffic climbs and adaptive limiters tighten further, creating retry storms. Pair `Retry-After`/backoff/jitter guidance with SDK retry budgets and test against realistic traffic-generating simulators.

### 40.4. Shadow mode before enforcement

Running a new policy in **observe-only mode** estimates how much legitimate traffic would be denied. Shadow mode does not shed real load—never rely on it as containment during an active outage.

### 40.5. Policy versioning and rollback

Changes to thresholds, identity keys, or algorithms need versioning, monitored rollouts, and safe rollbacks. When rolling back, avoid re-opening known bypasses—keep emergency caps active instead of reverting to an unsafe config.

## 41. Rate-limiting test matrix

Suites must verify math, identity resolution, concurrency, distributed behavior, downstream resource effects, and client behavior.

| Scenario | Expected |
| --- | --- |
| Requests under budget | Admitted with accurate counts |
| Request at exact limit | Follows documented boundary rule |
| Request over budget | Denied before reaching expensive sinks |
| Token bucket burst | Capped at initial capacity |
| Refill after elapsed time | Never exceeds capacity |
| Fixed-window boundary | Matches documented boundary-burst semantics |
| Sliding-window cutoff | Expired events pruned accurately |
| Heavy weighted cost | Deducts exact weight |
| Cost exceeding capacity | Rejected/routed per policy, no infinite retry |
| Invalid cost / NaN / negative | Policy validation fails |
| Concurrent requests on same key | Atomic limit respected within tolerance |
| Multiple replicas | Shared aggregate policy enforced |
| API key/user/tenant key switching | Tenant/global budgets still hold |
| Spoofed `X-Forwarded-For` | Fails to mint fresh trusted identity |
| Anonymous NAT users | Collateral denials stay within tolerance |
| Oversized body before limiter | Edge size cap protects memory |
| GraphQL aliases/batching | Charged by total complexity |
| LLM agent tool loop | Max tool calls/steps enforced |
| Expensive regex | Timeout/concurrency bounds hold |
| Export jobs | Bounded queue and active jobs |
| Slow DB query | Statement timeout prevents pool starvation |
| Unauthorized actor | AuthZ denies with zero operation |
| Limiter datastore timeout | Configured fail-policy runs |
| Redis failover/restart | Recovery/overshoot matches policy |
| Clock moving backward/forward | No invalid token refills |
| Invalid queue message | No unbounded retry storm |
| Client retrying 429 | Bounded backoff and jitter |
| Concurrent idempotent mutation | Single intended side effect |
| Zero side effects on deny | Zero DB jobs, files, or emails |
| Metrics cardinality | Bounded labels and keys |
| Tenant A heavy load | Tenant B protected within SLO |

### 41.1. Use fake clocks for deterministic algorithm tests

Never put `sleep(1000)` inside unit tests. Inject clocks, test exact timestamps, and assert boundary behavior. For distributed tests using Redis `TIME`, run against a real test store or test-scoped time abstraction.

### 41.2. Do not assert only HTTP 429

If middleware ran **after** enqueueing a report job, HTTP 429 proves nothing about side effects. Spy on DBs, queues, process runners, storage, and outbound HTTP clients at the appropriate boundaries.

### 41.3. Positive tests prevent overly aggressive policies

Test legitimate bursts, mobile reconnects, partner batches, and tenant quotas. Returning 429 to every request stops DoS technically while breaking the product.

### 41.4. Never run malicious load against production

Run load, concurrency, and fuzz tests in isolated staging or controlled environments with synthetic tenants and observers. Never fire pathological regexes, massive uploads, or floods at live services.

## 42. Integration tests and chaos scenarios

### 42.1. Multiple clients sharing one key

Run N concurrent synthetic requests for one actor/tenant across multiple replicas; verify admitted requests stay within policy tolerance and **created jobs/processes match**.

### 42.2. Multiple keys inside one tenant

Create multiple valid users/API keys under one tenant and verify per-tenant caps hold. Even if key rotation grants per-key bursts, the tenant budget must cap aggregate volume.

### 42.3. Proxy bypass tests

Send spoofed `X-Forwarded-For` headers and direct-to-backend requests in a lab; confirm the app trusts only authenticated ingress, proxies strip/normalize headers, and direct origin traffic is blocked per policy.

### 42.4. Datastore outages

Simulate Redis timeouts, network partitions, or failovers in staging; observe latency, error responses, emergency budgets, allow/deny ratios, and downstream load under concurrent requests—do not test only a unit `catch` block.

### 42.5. Restarts, autoscaling, and blue/green deployments

Scale replicas mid-load; verify in-memory resets do not hand out fresh global quotas outside documented policy. During blue/green rollouts, align namespaces/algorithms or migrate state safely.

### 42.6. Clock skew

Test arrivals right on fixed-window boundaries, skewed node clocks, and time-source shifts. If scripts use Redis `TIME`, verify time behavior inside the actual backend scripts rather than local fake clocks alone.

### 42.7. Queue crashes and retries

Kill a worker mid-job: verify concurrency slots/leases clean up, and retries neither duplicate artifacts nor double-charge quotas. Test idempotency and orphaned job recovery.

### 42.8. Client retry storms

Simulate SDKs receiving 429s and retrying together, comparing jitter vs no-jitter under bounded synthetic load. Check peak load, latency, and eventual completion before deadlines.

### 42.9. Authorization invariance

Never weaken authN/authZ when the limiter fails; bypassing limits must never grant permissions. Every admitted request still passes resource policies and safe query APIs.

## 43. Case study: protecting a multi-tenant SaaS reporting system

A rental-management platform serves three caller groups: API customers, internal report staff, and partner webhooks. Architecture:

~~~text
Client/API key
   -> CDN/edge
   -> Gateway/auth
   -> App report service
   -> SQL/NoSQL read queries
   -> Export queue
   -> PDF/CSV workers
   -> Object storage / download link
~~~

Operations include invoice listing, report filtering, PDF exports, and job status polling.

### 43.1. Two separate issues

**Injection risk:** the endpoint lets users choose a raw `sort` field concatenated into SQL `ORDER BY`. Fix by switching to an **enum-to-identifier map** and bound scalar values.

**DoS risk:** multiple users within one tenant submit thousands of export jobs, saturating workers; each user stays under a few requests/second, defeating a per-user limiter.

### 43.2. Threat model

Attacker controls: request bodies/queries, multiple sessions/API keys within a tenant, concurrency, and retry timing on 429. Attacker **cannot choose** trusted actor/tenant IDs or backend worker priorities.

Protected resources: SQL connection pools, renderer CPU/memory, queue depth, temporary storage, notification quotas, and sibling tenants' SLOs.

### 43.3. Illustrative policy

| Layer | Key / operation | Example limit | Purpose |
| --- | --- | --- | --- |
| Edge | Trusted client IP, public routes | Coarse burst budget | Shed floods pre-auth |
| API | Actor + `list_reports` | Token bucket | Interactive fairness |
| API | Tenant + `export_report` | Weighted rate budget | Shared quota across tenant users |
| Service | Global active export admissions | Concurrency cap | Prevent worker overload |
| Queue | Pending jobs per tenant | Finite capacity | Prevent unbounded backlogs |
| Worker | Active jobs per tenant | Semaphore/lease | Cross-tenant fairness |
| SQL | Query timeout/row limit | Hard execution bound | Protect database |
| Storage | Artifact bytes per tenant | Quota | Prevent disk exhaustion |
| Client | Retry/backoff/deadline | SDK policy | Prevent retry storms |

Exact numbers must come from **load testing the real product**. This table intentionally omits universal "magic numbers."

### 43.4. PDF export request flow

~~~mermaid
flowchart TD
    A["Authenticated actor"] --> B["Strict DTO: report ID/format"]
    B --> C["Authorize actor + tenant + report"]
    C --> D["Server computes job cost"]
    D --> E["Atomic actor/tenant admission"]
    E -->|deny| X["429 / no job"]
    E -->|allow| F["Deduplicate by idempotency"]
    F --> G["Bounded pending queue"]
    G --> H["Worker per-tenant/global semaphore"]
    H --> I["Prepared SQL + safe argv"]
    I --> J["Authorized artifact storage"]
    J --> K["Job completion + usage settlement"]
~~~

Idempotency vs admission order can vary by product semantics: retrying an **already-accepted job** may return existing status without re-charging full budget, provided idempotency key, actor, operation, and resource match—never let another tenant probe duplicate keys to read foreign jobs.

### 43.5. Common anti-pattern

~~~javascript
// ANTI-PATTERN: per-user limiter fails against tenant-wide overload.
const key = req.user.id;
await userLimiter.take(key);

// Enqueues immediately without global queue/concurrency caps.
await exportQueue.add({
  reportId: req.body.reportId,
  tenantId: req.body.tenantId, // Client-supplied!
});
~~~

Beyond missing tenant admission, this has an **identity trust bug**: workers must never trust a raw client `tenantId`.

### 43.6. Remediation steps

1. Derive trusted tenant from the authenticated actor.
2. Restrict schemas to enum `report_id`, `format`, and `sort`.
3. Enforce resource authorization before enqueueing jobs.
4. Enforce combined per-actor, per-tenant, and global admission.
5. Bound queues, active worker jobs, and deadlines.
6. Re-verify tenant/resource access at worker time-of-use.
7. Use parameterized queries, trusted SQL sort maps, and fixed executables/argv.
8. Bind storage artifacts to owners, expiries, byte caps, and authorized downloads.
9. Enforce idempotency on retries plus cancellation/refund rules.
10. Track latency, error rates, 429s, job durations, and cross-tenant fairness.

### 43.7. Acceptance criteria

- Multiple users in Tenant A cannot exceed the per-tenant budget beyond documented tolerance.
- Tenant B continues running interactive queries within SLO.
- Unknown `sort` values never reach the SQL sink.
- Invalid formats never spawn processes or jobs.
- Tenant A actors cannot export Tenant B reports.
- 429-rejected requests create zero unauthorized artifacts, emails, or DB writes.
- Queues and active workers stay within bounded capacity.
- Redis outages follow the defined fail-policy without unchecked floods.
- Retries never create duplicate jobs outside idempotency rules.
- Limiter keys and metrics contain zero secrets or PII.
- Rollouts and rollbacks never reset quotas outside documented policy.

## 44. Designing and rolling out production policies

A limiter can run the right algorithm yet fail operationally if thresholds are miscalibrated, placed at the wrong layer, or hard to maintain. Rollouts must measure **both resource protection and legitimate-user impact**.

### 44.1. Phase 1 — Inventory and load profiling

1. Catalog routes, operations, background jobs, and shared resources.
2. Identify keyable identities: anonymous IP, trusted user, tenant, API key, operation.
3. Measure QPS, burst distributions, concurrency, tail latency, query costs, and queue depth.
4. Document hard downstream limits and tenant fairness goals.
5. Rank operations by abuse impact.
6. Assign policy owners and runbooks for false positives and denials.
7. Map bypass paths: internal workers, GraphQL batches, alternate endpoints, long polling.

### 44.2. Phase 2 — Policy design

An internal declarative policy might look like:

~~~yaml
# Illustrative example, NOT a config understood by every gateway.
rate_limit_policies:
  - id: export-per-tenant-v1
    identity: authenticated_tenant_id
    operation: export_report
    algorithm: token_bucket
    capacity: 20
    refill_tokens_per_minute: 5
    cost_source: server_estimated_export_cost
    on_limit: reject_with_429
    on_store_error: fail_closed
    owner: reporting-platform

  - id: interactive-search-per-user-v1
    identity: authenticated_user_id
    operation: list_reports
    algorithm: token_bucket
    capacity: 30
    refill_tokens_per_minute: 30
    cost_source: fixed_one
    on_limit: reject_with_429
    on_store_error: bounded_degraded_mode
    owner: api-platform

  - id: report-global-active-v1
    scope: global_worker_pool
    operation: render_report
    mechanism: concurrency_semaphore
    max_active: 12
    on_limit: bounded_queue
    owner: infrastructure
~~~

Values are **illustrative, not immediate production defaults**. Derive capacities and refills from measured capacity, SLOs, and traffic, backed by compilers/adapters, validation, versioning, and tests.

### 44.3. Phase 3 — Shadow mode

Run new policies **deciding without blocking** to evaluate:

- How many legitimate requests would be denied?
- Do mobile reconnects or partner batches exhibit special bursts?
- Does shared-IP NAT suffer collateral rejections?
- Do cost estimates correlate with downstream CPU and latency?
- Can the limiter store handle key cardinality and hot keys?
- Are any queues, GraphQL batches, or internal APIs bypassing?

Shadow mode **is not containment** during an active overload; it protects zero real resources.

### 44.4. Phase 4 — Canary enforcement

Enable enforcement for selected tenant cohorts or regions with versioned metrics. Watch 429s, 5xxs, fairness, retry storms, DB/worker saturation, queue ages, and store errors. On rollback, retain hard safety caps for high-risk operations.

### 44.5. Phase 5 — Full rollout and client guidance

Verify all replicas, ingress paths, and worker routes enforce matching policies. Document HTTP errors, `Retry-After`, SDK backoff, quotas, and status checking. Monitor key cardinality, denial rates, active jobs, and datastore failure behaviors.

### 44.6. Phase 6 — Periodic maintenance

Re-review whenever adding routes, switching LLM models, resizing DBs/instances, changing pricing plans, swapping CDNs/proxies, or scaling workers. Topology or cost shifts obsolete thresholds even when limiter code stays untouched.

## 45. Common misconceptions

**"We added a rate limiter, so injection is fixed."** False. One SQL/shell/template injection request can cause a breach; safe sink APIs fix root causes.

**"Capping at 100 requests/minute is enough."** No. Request costs and concurrency vary dramatically by operation.

**"Quotas and rate limiting are identical."** No. Long-window quotas and short-window rate/burst controls address different dimensions.

**"Limiting request rate also limits active jobs."** No. Slow jobs accumulate concurrency under steady arrivals.

**"Token buckets do not allow bursts."** False. Configurable burst capacity is a core property of token buckets.

**"Token bucket is always better than fixed window or GCRA."** No. Each algorithm has memory, accuracy, and operational tradeoffs.

**"Fixed windows allow at most L requests in any W-second interval."** No. Boundary bursts can nearly double L across consecutive windows.

**"Weighted sliding-window counters are exact."** No. They approximate counts; sliding logs track exact timestamps.

**"One GraphQL HTTP request is always cheap."** No. Nested resolvers, aliases, and batching multiply backend work.

**"Rate limiting stops CPU-heavy regex inputs."** No. One request can stall an event loop or worker; enforce execution bounds.

**"Small wire uploads are always lightweight."** No. Decompression, OCR, and parsing amplify resource consumption.

**"LLM max tokens automatically limits tool loops."** No. Enforce dedicated budgets for steps, tool calls, monetary spend, and deadlines.

**"Per-IP limiters identify individual users."** No. NAT, VPNs, proxies, and rotating IPv6 addresses break 1:1 user mapping.

**"`X-Forwarded-For` is always trustworthy."** No. Only trust it across a verified proxy chain that sanitizes client headers.

**"The first IP in `X-Forwarded-For` is always the real client."** No. Depends on proxy topology and append/overwrite behavior.

**"Rotating an API key always grants a fresh quota."** Not if tenant/global budgets prevent key-rotation bypasses.

**"Clients may send `X-Tenant-ID` to select their quota."** No. Keys must derive from verified authentication claims.

**"Keying limiters by raw URL is more accurate."** It enables unbounded key cardinality and memory DoS.

**"One Redis `INCR` protects read-then-write admission."** Not if `GET` and conditional increment are separate commands; use atomic check-and-update.

**"A Lua script guarantees strict global limits across all regions."** No. Replication lag, failover, and cross-region coordination remain factors.

**"Limiter key TTLs replace authorization."** No. TTLs only manage state lifetimes.

**"Per-user buckets ensure multi-tenant fairness."** No. One tenant with many users can still monopolize shared pools.

**"Per-pod in-memory limiters enforce cluster-wide caps."** No. Each replica holds isolated state.

**"Infinite queues solve overload."** No. Unbounded queues exhaust memory/storage or push latency sky-high.

**"An in-process concurrency semaphore limits the entire cluster."** No, unless paired with distributed coordination or partitioned cluster budgets.

**"Lease expiration means the old worker stopped."** No. You may still need fencing and cancellation.

**"HTTP timeouts automatically stop backend work."** No. Downstream tasks continue unless explicitly canceled or bounded.

**"Returning 429 guarantees zero side effects."** Not if jobs or DB writes ran before admission checks.

**"`Retry-After` reserves a slot for the client."** No. It is only a timing hint.

**"SDKs will retry sensibly on their own."** No. Retry storms and duplicate non-idempotent writes need explicit contracts.

**"Hard account lockouts are always best against brute force."** Attackers can abuse them to lock out legitimate victims.

**"Limiting by target email never leaks account existence."** It can if error codes or timings diverge; design anti-enumeration policies.

**"Tenants can pass a high-priority flag in requests."** No. Priority and plan tiers must come from trusted server state.

**"Always fail open on Redis errors to preserve availability."** That creates an easy bypass during targeted attacks.

**"Fail closed on every route is always best."** It can turn a limiter outage into a total service outage.

**"Passing the rate limiter means the user can access the report."** No. AuthZ and object ACLs remain mandatory.

**"Zero 429s means no DoS is possible."** No. A single expensive query can saturate resources below rate thresholds.

**"Putting raw emails or API keys in metric labels is harmless."** It leaks sensitive data and explodes cardinality.

**"Adaptive budgets raising limits when latency rises always help."** Without guards, that pours load onto a struggling system.

**"Fake-clock unit tests prove the distributed limiter works."** No. Run multi-replica, store-outage, and bounded load tests.

**"Resetting counters on deploy is harmless."** It lets attackers bypass quotas or burst repeatedly during rollouts.

**"Rate limiting belongs only to SRE/networking."** Application teams own actor identities, tenant scopes, operation costs, and business side effects.

## 46. Rate-limiting design and review checklist

### 46.1. Threat model and placement

1. Are target operations and protected resources explicitly defined?
2. Is DoS mitigation clearly separated from root-cause injection fixes?
3. Are anonymous, authenticated, webhook, and worker sources inventoried?
4. Are legitimate burst profiles and SLAs known?
5. Are DB, CPU, memory, storage, network, and LLM costs measured?
6. Are costly single-request workloads identified?
7. Are max input sizes, complexity, and execution times enforced independently?
8. Does admission run before costly body parsing, spawning, or DB work?
9. Are responsibilities clearly divided across edge, gateway, app, and worker?
10. Are critical paths isolated from bulk-job starvation?
11. Are alternate routes, batching, and queue bypasses audited?
12. Are per-actor, per-tenant, and global capacity budgets enforced?
13. Are per-region vs global limits clearly distinguished?
14. Does every policy have an ID, version, and owner?
15. Is there an overload incident runbook?

### 46.2. Identity and fairness

16. Do actor keys derive from trusted authentication?
17. Are tenant and API key IDs verified server-side?
18. Do anonymous endpoints enforce pre-auth protections?
19. Are proxy chains and header normalization properly configured?
20. Are direct-to-backend bypass paths blocked?
21. Are IPv4, IPv6, NAT, and shared-IP impacts tested?
22. Are legitimate-user false positives monitored and minimized?
23. Are per-tenant budgets enforced alongside per-user budgets?
24. Do global budgets protect shared DBs and worker pools?
25. Are clients blocked from self-reporting cost, priority, or plan tier?
26. Do keys use route templates and opaque IDs?
27. Are key lengths, cardinality, and TTLs bounded?
28. Are raw API keys and PII excluded from limiter state/logs?
29. Are API key rotation and multi-account abuse addressed?
30. Are arbitrary headers and raw query strings excluded from keys?

### 46.3. Algorithms, storage, and consistency

31. Does the chosen algorithm match burst, window, and precision goals?
32. Are units, capacities, refill rates, and reset semantics documented?
33. Are cost inputs validated within finite allowed ranges?
34. Are requests exceeding bucket capacity handled cleanly without infinite retries?
35. Are sliding/fixed window boundaries tested?
36. Are clock skew and backward clock jumps handled safely?
37. Is shared-store admission atomic?
38. Are concurrent requests tested across multiple replicas?
39. Is overshoot tolerance explicitly documented?
40. Is there a shared/global coordinator or partitioned regional allocation?
41. Are store failover and replication behaviors tested?
42. Are TTLs, memory cleanup, and hot-key controls implemented?
43. Is state migration safe across policy updates?
44. Are quota reservations, settlements, and conditional refunds clear?
45. Are idempotency and deduplication enforced?
46. Are multi-budget charges atomic or cleanly rolled back?
47. Do concurrency leases recover after worker crashes?
48. Does fencing protect stateful writes against stale workers?
49. Are queues bounded per tenant and globally?
50. Are worker/job timeouts, byte caps, and CPU limits enforced?

### 46.4. HTTP, clients, and failure modes

51. Are 429, 503, 413, and auth errors cleanly separated?
52. Are `Retry-After` and client guidance included where appropriate?
53. Is `Retry-After` derived from policy state rather than raw inputs?
54. Do SDKs apply bounded backoff, jitter, and overall deadlines?
55. Are post-outage retry storms prevented?
56. Do non-idempotent operations have clear replay/reconciliation policies?
57. Do rate-limit responses enforce cache-control and privacy headers?
58. Do rejections avoid leaking raw keys, counters, or account existence?
59. Are fail-open/closed/degraded policies chosen per operation?
60. Do limiter store calls have timeouts and circuit breakers?
61. Are degraded local budgets bounded across pods?
62. Do alerts and metrics fire when fallback modes activate?
63. Are positive tests verifying legitimate traffic passes?
64. Do denied-request tests assert zero unintended side effects?
65. Are AuthN/AuthZ never replaced by limiter checks?

### 46.5. Injection-prone workloads

66. Are SQL queries parameterized with allowlisted dynamic identifiers?
67. Do NoSQL filters enforce typed schemas and operator controls?
68. Does GraphQL enforce depth, fan-out, alias, and batch budgets?
69. Are DB statement timeouts, pool caps, and row limits active?
70. Do regexes enforce literal escaping, complexity limits, or execution timeouts?
71. Are template/expression code-vs-data boundaries enforced?
72. Do OS commands use fixed executables and structured argv?
73. Do CLIs enforce option allowlists and path authorization?
74. Do uploads bound compressed, decompressed, and parser limits?
75. Do RAG/LLM flows enforce token, tool, step, and spend budgets?
76. Do LLM tool executors enforce authz, approvals, and egress rules?
77. Do background workers re-validate stored inputs at time-of-use?
78. Is resource owner/tenant scope verified before job creation?
79. Are output encoding and safe error messages enforced?
80. Are caches and artifact storage tenant-isolated?

### 46.6. Testing, rollout, and monitoring

81. Are fake-clock unit tests covering edge cases?
82. Are weighted-cost and invalid-policy tests present?
83. Are distributed races and atomicity tested?
84. Are Redis/store outages and failovers tested in staging?
85. Are IP and proxy-header spoofing tests present?
86. Are bounded load tests run in authorized environments?
87. Are queue crashes, backlogs, retries, and idempotency tested?
88. Do metrics capture admitted, denied, store latency, and error rates?
89. Do metrics capture downstream CPU, DB load, queues, and active jobs?
90. Are metric label cardinality and retention governed?
91. Are shadow, canary, and full rollout plans documented?
92. Do rollbacks avoid wiping counters or re-opening bypasses?
93. Are thresholds re-evaluated after scaling, model, or route changes?
94. Is there an incident-to-policy feedback loop?
95. Is evidence tracked separately for "limiter works" vs "injection fixed"?

**Acceptance:** Every critical item requires policy, code path, runtime configuration, test assertions, metrics, or a runbook. Seeing `100/min` in a config file alone proves nothing about key integrity, atomicity, or backend safety.

## 47. Practice exercises

### Exercise 1 — Rate limit vs quota

A tenant may export 1,000 reports/day yet submits 100 jobs in a single second.

**Task:** design the daily quota, burst limit, active-job cap, and bounded queue.

### Exercise 2 — Fixed-window boundary

Limit is 10 req/60 seconds; a client sends 10 requests at the end of minute 1 and 10 at the start of minute 2.

**Task:** explain the burst and when sliding windows or token buckets are needed.

### Exercise 3 — Token bucket

Capacity 6, refill 2 tokens/second, initially full; three cost-2 calls arrive at `t=0`.

**Task:** calculate remaining tokens at `t=0` and the decision for a cost-2 request at `t=0.5` seconds.

### Exercise 4 — Weighted cost

`list_reports` costs 1, `export_pdf` costs 8, bucket capacity 12.

**Task:** trace a request sequence and admission outcomes without letting clients declare cost.

### Exercise 5 — Sliding log

Limit 3 requests/10 seconds; arrivals at `t=0, 3, 8`.

**Task:** evaluate requests at `t=9` and `t=11` under explicit cutoff conventions.

### Exercise 6 — Sliding counter

Previous count=40, current count=12, elapsed=15/60 seconds.

**Task:** compute the estimate and explain its approximation error.

### Exercise 7 — GCRA

A team wants to migrate from token bucket to GCRA.

**Task:** define arrival intervals/tolerances and write boundary/burst tests prior to rollout.

### Exercise 8 — Little's Law

Exports average 8 seconds at 4 requests/second arrival.

**Task:** calculate steady-state average in-flight jobs and design concurrency/bulkhead controls.

### Exercise 9 — Multi-replica limiter

12 pods each limit at 100 requests/minute per user.

**Task:** design an atomic shared-store limit and multi-pod load test.

### Exercise 10 — Redis race

Code executes `GET`, checks count, then issues a separate `INCR`.

**Task:** analyze the race, replace with an atomic script, and verify TTL/window handling.

### Exercise 11 — Redis failover

Some acknowledged updates are lost during failover.

**Task:** describe possible overshoot and downstream safeguard layers.

### Exercise 12 — Forwarded header spoofing

Clients rotate `X-Forwarded-For` on every request.

**Task:** design a trusted proxy chain, direct-origin restriction, and NAT fairness test.

### Exercise 13 — Tenant fairness

A tenant creates 100 users, none exceeding individual limits.

**Task:** add per-tenant/global budgets and cross-tenant fairness metrics.

### Exercise 14 — GraphQL cost

One request uses aliases and deeply nested lists.

**Task:** design AST complexity/depth/page/alias/batch controls and N+1 resolver tests.

### Exercise 15 — SQL performance

An API parameterizes SQL yet allows huge page sizes.

**Task:** add row/byte/time/query-cost caps and performance regression tests.

### Exercise 16 — ReDoS

One very expensive regex request is permitted per minute.

**Task:** explain single-request DoS and propose safe literal/regex engines plus timeout/cost policies.

### Exercise 17 — Decompression bomb

A tiny ZIP extracts into massive numbers of entries.

**Task:** design compressed, decompressed, entry, depth, time, storage, and concurrency bounds.

### Exercise 18 — Agent runaway

An LLM assistant invokes search and export tools repeatedly.

**Task:** design step/tool/token/spend limits alongside strict tool authz and approvals.

### Exercise 19 — Login enumeration

Password reset receives bursts targeting the same email.

**Task:** design layered throttling avoiding account-existence oracles and hard lockout DoS.

### Exercise 20 — Webhook retry storm

A partner replays bursts of events after an outage.

**Task:** design signature verification, idempotency, queue caps, partner limits, and retry contracts.

### Exercise 21 — Store outage

Redis drops offline while export requests keep arriving.

**Task:** choose the fail-policy, calculate multi-pod emergency budgets, and keep downstream guards active.

### Exercise 22 — HTTP 429

Server returns `Retry-After: 5` on a mutating API.

**Task:** design SDK backoff/jitter/deadlines and handle cases where the mutation already committed.

### Exercise 23 — Zero-side-effect admission

Controller calls `queue.add` before checking rate limits.

**Task:** fix the ordering and write a spy test proving denied requests enqueue zero jobs.

### Exercise 24 — Concurrent reservations

Two concurrent requests see 1 token left and both run.

**Task:** design atomic check-and-consume plus idempotency/refund/settlement rules.

### Exercise 25 — Adaptive limiter

Thresholds scale up on low CPU and tighten on high CPU.

**Task:** design min/max floors/ceilings, stability dampers, canaries, and anti-retry-feedback safeguards.

### Exercise 26 — Metrics cardinality

A team plans to put full URLs, raw emails, and API keys in metric labels.

**Task:** switch to route templates, bounded labels, and private audit lookups.

### Exercise 27 — Canary rollout

Shadow policy shows 12% of mobile users would hit 429 on app launch.

**Task:** analyze legitimate bursts, tune capacity/refill, and align SDK guidance.

### Exercise 28 — Multi-tenant SaaS

Design limits for search, PDF export, GraphQL, and webhooks sharing one DB.

**Task:** list edge, app, tenant, global, cost, concurrency, idempotency, queue, and authZ controls.

### Exercise 29 — Injection incident

A public endpoint has SQL injection and is hit thousands of times/minute.

**Task:** distinguish temporary containment via rate limiting from the root-cause parameter-binding patch and closure criteria.

### Exercise 30 — Comprehensive review

A system's Redis token bucket returns 429 properly, yet report workers lack timeouts, queues are unbounded, and the API uses raw SQL `ORDER BY`.

**Task:** identify the three missing boundaries and write a verification test plan.

## 48. Summary

**Rate limiting** bounds the volume of requests or work units an actor, tenant, API key, or endpoint can trigger over time, curbing brute force, scraping, repeated heavy queries, notification flooding, and resource exhaustion. Yet **no rate-limiting algorithm fixes SQL/NoSQL, shell, template, XSS, or prompt injection** when untrusted input can become syntax or privilege.

Production designs layer **multiple dimensions and units**: pre-auth edge controls, trusted user/tenant/operation budgets, weighted costs for SQL/GraphQL/LLMs, concurrency/bounded queues for workers, and input-size/time/complexity caps at interpreters. Fixed windows are simple yet allow boundary bursts; sliding logs track exact windows at higher memory cost; token buckets model bursts and refills cleanly; leaky buckets and GCRA smooth pacing. At distributed scale, atomic updates, consistency, time/TTLs, failovers, and key-cardinality controls require deliberate engineering.

Rate limiting must rely on **server-verified identity and cost**, never client-supplied `X-Forwarded-For`, tenant, plan, or cost headers. Admission must run before costly work; denied requests must leave zero unauthorized side effects; clients need bounded jittered retries; datastore outages need reviewed fail-open/closed/degraded policies. Verification spans fake-clock unit tests, concurrency races, proxy headers, queues, and backend resource measurements.

Within `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION`, the key takeaway is separating **bounding resource consumption** from **controlling how data is interpreted**. Parameter binding, typed schemas, contextual encoding, authorized tool execution, and least privilege defend injection boundaries; rate limits, quotas, timeouts, concurrency, and backpressure defend availability and fairness. Combining both stops repeated abuse while keeping systems responsive for legitimate users.
