# Circuit breaker: Breaking failing dependency circuits to protect performance and reduce DoS impact from injection

## 1. What is a circuit breaker and why does it belong in application security?

A **circuit breaker** is a mechanism that **controls calls to a dependency** when that component repeatedly fails, is too slow, or appears unable to meet requests. Instead of letting every request continue calling a failing downstream service and tying up threads, connections, memory, and timeouts, a circuit breaker can temporarily **reject new calls to that dependency**, then allow a small number of probes to verify recovery before reopening normal traffic.

In the **Performance and DoS** chapter, this mechanism directly relates to maintaining the availability of a system processing untrusted data. For the `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION` module, injection vulnerabilities can turn input into SQL/NoSQL syntax, OS commands, template expressions, XPath/LDAP, HTML/JavaScript, or instructions leading to tool calls. A payload does not necessarily exfiltrate data; sometimes it triggers **expensive queries, regex backtracking, XML expansion, recursive resolvers, external dependency timeouts, or retry storms**, leading to resource exhaustion and denial of service.

A circuit breaker helps **limit cascading consequences to other requests and upstream services** when a dependency begins to destabilize. However:

> **A circuit breaker is not an injection filtering or patching mechanism.** It does not prevent data from becoming query syntax, does not enforce authorization, does not eliminate XSS, does not protect secrets, and does not replace resource limits at the execution point. It is an additional resilience/availability layer once an operation reaches a dependency.

### Learning objectives

After this lesson, learners can:

1. Explain `CLOSED`, `OPEN`, `HALF_OPEN`, and the state transitions that need verification.
2. Choose failure/slow-call signals, sliding windows, minimum calls, cooldowns, and probe budgets suited to a dependency.
3. Distinguish **timeout, circuit breaker, retry, bulkhead, rate limit, queue limits, load shedding**, and **admission control**.
4. Recognize when an error caused by **invalid input** should not be counted as a downstream failure.
5. Apply circuit breakers to HTTP/RPC/DB/search/LLM tool adapters without amplifying load or breaking authorization.
6. Analyze how far a circuit breaker can reduce the DoS blast radius after SQL/NoSQL injection, GraphQL resolver abuse, SSRF/XXE, or OS tool hangs.
7. Design safe fallbacks according to fail-open/fail-closed semantics, idempotency, and data sensitivity.
8. Test state transitions, concurrency, timeouts, and probe recovery using synthetic dependencies.
9. Observe metrics/alerts without leaking payloads, secrets, or creating high-cardinality labels.
10. Roll out policies with service ownership, SLOs, canaries, incident runbooks, and exception management.

## 2. The root problem: one slow dependency can stall the entire system

Suppose an API receives 200 requests/second and each request calls a search service. Normally one call takes 50 ms. When the search service becomes overloaded due to an expensive query, latency can rise to 15 seconds. If the application keeps holding hundreds of requests, costs accumulate:

- Worker threads/coroutines or connection slots are occupied.
- HTTP clients wait in the pool; new requests queue up.
- The database/search pool is exhausted; timeouts trigger retries.
- Queue backlog grows rapidly.
- Memory and request state are retained longer.
- Tracing/logging for huge numbers of errors also generates load.
- One upstream timeout can trigger even more downstream requests.
- Health checks can stall, causing restarts and additional load.

This is a **cascading failure**. If the initial cause is input capable of triggering an expensive parser or query expression, the problem also intersects with **application-layer DoS**.

### 2.1. Before and after adding a circuit breaker

```mermaid
flowchart LR
    A["Many client requests"] --> B["API workers"]
    B --> C{"Search service breaker"}
    C -->|"CLOSED / allow"| D["Search dependency"]
    C -->|"OPEN / fail fast"| E["Safe error or bounded fallback"]
    D -->|"Healthy result"| F["Contract-compliant response"]
    D -->|"Failure / slow-call signal"| G["Failure window metrics"]
    G --> C
    H["Input schema + query cost limits"] --- B
    I["Rate limiter + bulkhead + timeout"] --- B
```

When the breaker is `OPEN`, new calls **do not go to that dependency** for the duration defined by policy. This avoids adding load to a degraded service while allowing endpoints that do not depend on it to continue operating when proper isolation is in place.

### 2.2. Fast failure does not automatically eliminate server overload

An `OPEN` breaker still requires CPU to receive requests, perform authn/authz, evaluate policy, and return errors. If millions of HTTP requests hit the gateway, **rate limiting, traffic shaping, concurrency admission, autoscaling, and network protection** are still necessary. A circuit breaker does not stop every form of Internet DDoS.

### 2.3. Where exactly is the "break" point?

A circuit breaker typically wraps an **outbound operation**, such as `orders-api → inventory-rpc` or `report-worker → search-cluster`. It does not automatically monitor the execution time of local code without a call boundary that can cut off or deny calls.

An unsafe regex running on the event loop, an in-process XML parser, or a system command without a timeout needs **per-operation budgets, cancellation, sandboxing, and limits** right where processing occurs. Simply putting a breaker in front of the database will not save CPU already consumed by regex execution in the application.

## 3. The three states of a circuit breaker

```mermaid
stateDiagram-v2
    [*] --> CLOSED
    CLOSED --> OPEN: Failure/slow-call condition exceeds threshold
    OPEN --> HALF_OPEN: Wait duration before probing expires
    HALF_OPEN --> CLOSED: Enough successful probes
    HALF_OPEN --> OPEN: Probe fails or is too slow
    CLOSED --> CLOSED: Calls succeed / uncounted errors
    OPEN --> OPEN: Reject requests not permitted to probe
```

### 3.1. `CLOSED` — closed circuit, normal calls

- Outbound requests are allowed through if other controls also permit them.
- **Success/failure/slow** outcomes are collected within an observation window.
- When enough samples exist and overload criteria reach the threshold, transitions to `OPEN`.
- Errors unrelated to the dependency can be excluded from failure metrics per classification policy.

`CLOSED` **does not mean the dependency is always healthy**; it only means the breaker is currently letting calls pass through.

### 3.2. `OPEN` — temporarily stop calling downstream

- New calls to the dependency are rejected fast, **without opening new network connections** through the breaker path.
- The application returns a stable failure code, uses a bounded queue/fallback, or serves cached data when policy allows.
- Metrics/alerts are recorded for investigation.
- After a cooldown, transitions to probing rather than immediately releasing full traffic.
- Any call path that bypasses the breaker can still hit the dependency; inventory all call paths.

`OPEN` is a **resource-protection state**, not definitive proof of an ongoing attack. A dependency can fail due to ordinary operational incidents.

### 3.3. `HALF_OPEN` — allow a very small number of probes

- Only `N` controlled test calls are allowed, not full traffic.
- Success/failure/timeout must be evaluated accurately per configuration.
- If success criteria are met → `CLOSED` and resume per policy.
- If a probe fails or is slow per policy → `OPEN` for another cooldown.
- Requests not permitted to probe must be rejected or handled with a bounded fallback.

**Trap:** If thousands of requests simultaneously see the cooldown expire and call the dependency at once, the breaker can trigger a **thundering herd**. Atomic transitions, probe slots/concurrency limits, and potentially jitter are required.

### 3.4. Initial states and forced states

Depending on the library, there may be `DISABLED`, `FORCED_OPEN`, `METRICS_ONLY`, or `CLOSED` with different defaults. These are not standardized states identical across all implementations. If operator overrides are supported:
- Record reason, owner, and expiry.
- Maintain audit logs.
- Never let user requests control breaker state.
- Test startup/redeploy behavior.
- Distinguish forced-open during maintenance from metric-driven incidents.

## 4. A circuit breaker protects one downstream call, not the entire request

A request typically has multiple steps:

```text
HTTP ingress
  -> authentication/authorization
  -> parse input + validate schema
  -> build typed query
  -> DB lookup
  -> search enrich
  -> external provider
  -> serialize response
```

If a breaker protects `search enrich`, it **does not automatically**:
- Block an expensive DB query earlier in the flow.
- Add tenant authorization to queries.
- Prevent HTML injection in the response serializer.
- Bound memory used by an XML parser.
- Restrict command execution inside a worker.
- Prevent data exfiltration through an approved HTTP provider.

It is better to design **defense layers**:

| Boundary | Primary control | What role does the circuit breaker play? |
| --- | --- | --- |
| HTTP ingress | Authn, rate limit, per-client quota | Does not replace ingress admission |
| Input/schema | Type/depth/size/semantic validation | Does not analyze grammar |
| SQL/NoSQL | Parameterization/typed query builder | Limits calls when DB/search is unhealthy |
| GraphQL resolver | Field authz, depth/cost budgets | Limits downstream dependency failures |
| Regex/template/XML | Safe parser, bounded complexity/time | Does not stop local CPU already consumed |
| OS process | Safe argv, sandbox, kill timeout | Limits calls to tool service if separated |
| External HTTP | URL policy, egress restriction, timeouts | Limits repeated calls to a failing provider |
| LLM tools | Tool schema, approvals, authz, quotas | Limits retries when tool backend is unavailable |
| Output | Context encoding, safe DOM API | Does not prevent data disclosure |

## 5. How a circuit breaker differs from timeout, retry, bulkhead, and rate limit

| Mechanism | Primary decision | Typical location | Limitation |
| --- | --- | --- | --- |
| **Timeout/deadline** | How long may one call wait? | Client/DB/query/process | Does not prevent repeated calls when dependency is down |
| **Circuit breaker** | Should we attempt calling the dependency right now? | Client/gateway adapter | Does not force an in-flight call to stop |
| **Retry** | Should a failure be retried? | Client/queue processor | Can amplify load, duplicate side effects |
| **Bulkhead** | How many calls can occupy resources concurrently? | Pool/semaphore/worker tier | Does not evaluate whether dependency is recovering |
| **Rate limit** | How many requests are allowed per unit of time? | Gateway/service/tenant | Does not automatically know dependency health |
| **Queue/backpressure** | Accept more jobs or slow down producers? | Workers/brokers | Unbounded queues also lead to DoS |
| **Load shedding** | Drop low-priority workload under overload? | Ingress/service | Can reduce availability depending on policy |
| **Input budget** | What is the max query/parse/tool cost? | Parser/DB/GraphQL | Does not handle downstream network outages |
| **Resource isolation** | Who is affected by a tenant/dependency failure? | Separate pools/processes | Requires capacity planning |
| **Cache** | Can known data be served safely? | App/CDN | Staleness, tenant-mixing, and sensitivity risks |

### 5.1. Timeout is the limit for a single call

If a DB command times out after 2 seconds, that request can return an error, but **if every client keeps sending 100 requests**, the DB is still called repeatedly. A circuit breaker can open when the dependency consistently times out, avoiding further calls.

**Client-side timeouts do not always stop server-side execution.** Verify driver/DB cancellation support, transaction cleanup, and resource quotas; otherwise, the breaker only prevents new calls while old queries keep running.

### 5.2. Bulkhead prevents one failing path from exhausting the whole pool

Even while the breaker is `CLOSED` or before enough samples accumulate to open, a concurrency limit prevents one dependency from consuming all worker resources. This is especially useful with long-tail latency and retries.

### 5.3. Rate limiting defends against source floods

A circuit breaker may protect the DB, yet the application still has to parse and authenticate requests before the breaker; rate limiters and ingress admission remain essential to stop clients from overloading the application itself.

### 5.4. Retries can make a breaker perform worse

If 4 microservice layers each retry 3 times, one request can generate up to \(3^4 = 81\) attempts at the final layer when every layer retries nested calls under that policy. This illustrates an upper bound, not every topology. Put a **total retry budget**, backoff+jitter, idempotency, clear ownership at one layer, and never retry validation/authz failures.

## 6. Signals to trip the circuit: which errors truly represent the dependency?

A sound breaker must distinguish **dependency failure** from **expected request-level errors**.

| Outcome | Usually counted as failure? | Notes |
| --- | --- | --- |
| Network connect timeout | Yes | Downstream unavailable or network issue |
| Read timeout | Yes | Slow or lost response |
| Connection refused/reset | Yes | Retry policy should be bounded |
| HTTP 5xx from provider | Usually yes per API contract | Some 5xx come from separate gateways; classify carefully |
| HTTP 429 from provider | Depends on provider and policy | Should respect Retry-After; do not ignore blindly |
| HTTP 400 due to invalid input | Usually no | Caller error; must not trip the circuit |
| HTTP 401/403 | Usually no | Auth/config incident needing a separate alert |
| HTTP 404 domain-not-found | Usually no | May be a valid business outcome |
| User cancellation | Usually no | Do not blame the dependency by default |
| Application schema validation error | No | Reject before calling dependency |
| Missing tenant authorization | No | Should never call dependency |
| Invalid XML/JSON parse | Depends on location | Input error differs from server bug/timeout |
| Slow successful response | Depends on slow-call policy | Can trigger before full timeout |
| DB statement timeout | Depends on root cause | Query DoS vs DB incident must be distinguished |
| DB syntax error from unsafe query | Should not be used as protection policy | Fix the injection; monitor separately |

### 6.1. Why shouldn't every `4xx` open the breaker?

An actor can send thousands of invalid requests; if the app counts every `400` as a dependency failure, the actor can **intentionally trip the breaker OPEN** and deny service to legitimate users. Errors rejected by validators should normally be tracked in **abuse/validation metrics** rather than dependency health.

### 6.2. 401/403 and configuration drift

An integration returning `401` due to an expired token can be a severe incident, but it should not be conflated with transient network health. A circuit breaker may fail fast per operator policy in some systems, provided there are clear alerts, credential rotation, and runbooks; never retry auth failures indefinitely.

### 6.3. 429 has contract-dependent semantics

A provider `429 Too Many Requests` may indicate a rate-limit window with `Retry-After`. Regardless of whether it is counted as a failure, **do not use breaker cooldown to bypass server-provided throttling**. Per-provider rate budgets, queue throttling, and backoff are needed. A "429 opens breaker" policy can make sense in a specific adapter, but shared quotas/tenants and fallback behavior must be accounted for.

### 6.4. Dependency returns 200 with invalid content

An upstream service may respond with HTTP 200 yet return malformed JSON schema, an invalid signature, or data violating the contract. A client can classify this as a **dependency failure** if it reflects a systemic fault, without letting parsing side effects or secret data act as an uncontrolled oracle.

## 7. Tripping thresholds: failure rate, slow-call rate, and minimum calls

Common algorithms include:

- **Consecutive failures:** Open the circuit after \(N\) consecutive failures (simple to understand, sensitive to noise).
- **Count-based sliding window:** Track outcomes of the last \(W\) calls.
- **Time-based sliding window:** Track calls over the last \(T\) seconds.
- **Failure rate threshold:** Failure percentage exceeds threshold once enough samples exist.
- **Slow-call rate threshold:** Percentage of calls whose duration exceeds \(L\) even when returning success.
- **Combined condition:** Open if failure rate **or** slow-call rate meets the policy threshold.

### 7.1. Numerical example

Suppose a breaker has:
- Window of the last 20 completed calls.
- `minimumNumberOfCalls = 10`.
- Failure-rate threshold = 50%.
- Count only network/timeouts/5xx, excluding 400/403.
- Cooldown of 10 seconds.
- Half-open with 2 probes.

If only 4 calls have completed and all 4 fail, **10 samples have not been reached** under the configuration; the breaker does not trip automatically yet. If there are 12 calls in the window and 7 are failures → \(7/12 \approx 58.3\%\), so it can open. This is an algorithmic illustration, not a universal threshold recommendation.

### 7.2. Low-traffic services may never reach minimum calls

If an adapter is called only twice per hour, a minimum of 100 calls may never open the breaker even if the provider routinely times out. Choose thresholds suited to traffic and pair with individual timeouts; alternative health checks or lower minimum calls (trading off false opens) may be necessary.

### 7.3. Time-based vs count-based windows have different trade-offs

A count-based window of 100 calls may hold 1 second of peak traffic or span multiple days in low traffic if the implementation lacks time expiry. A 60-second time-based window depends on traffic volume and might lack enough samples. Define and verify the actual semantics of the library in use, including reset behavior after `OPEN`/`HALF_OPEN`.

### 7.4. A ratio without a denominator is incomplete information

Reporting "100% failure rate" on 1/1 calls differs completely from 1000/1000 calls. Metrics should include **both count and rate**; policies need minimum samples, window/volume, and observed latency. Do not apply a single system-wide threshold without considering request mix.

## 8. Slow calls, tail latency, and sub-timeout DoS sources

Suppose a dependency timeout is 3 seconds, while normal p99 is 100 ms. If many calls take 2.5 seconds and then return success, the failure rate may be 0%, yet the pool stays occupied and tail latency degrades severely.

**Slow-call rate** detects degradation before full timeouts occur, using a duration threshold derived from SLOs and workload. However:
- A legitimate export/report query may intentionally run long.
- Cold starts and cache misses have distinct patterns.
- One GraphQL field can cost far more than another.
- Batch and interactive workloads should not share a single breaker.
- A slow-call event is not automatically injection.
- Query complexity and plan drift require separate investigation.

### 8.1. Separate operation classes

The same search backend may serve:
- `catalog.searchInteractive`, expected to be fast.
- `catalog.exportBatch`, permitted to run longer.
- `catalog.reindex`, running maintenance.

Use separate policies, bulkheads, and breakers by **business operation and dependency capacity** where appropriate. Lumping everything together lets a heavy batch job force interactive queries `OPEN` even when the backend handles interactive traffic well.

### 8.2. Percentiles vs thresholds

Some libraries inspect **each call with duration exceeding \(L\)** to classify slow calls, then compute the ratio. Metrics like p95/p99 serve SLOs and monitoring and do not necessarily match the breaker trigger. Do not confuse "breaker opens when p95 > X" with "slow call rate > Y%".

## 9. Choosing cooldown and recovery mechanisms

**Cooldown** is the duration the breaker stays `OPEN` before allowing probes; it is not a guarantee that the dependency has recovered.

- Too short: continuous probing and reopening, adding load.
- Too long: unnecessarily prolongs the outage after the dependency recovers.
- Appropriate duration depends on recovery characteristics, health signals, and service SLOs.
- Exponential backoff/jitter can be applied when supported by strategy.
- Avoid having all instances probe at the exact same instant.

### 9.1. What should a probe test?

A probe is an **allowed call in `HALF_OPEN`**. If normal operations have mutation or payment side effects, do not create synthetic probes that alter real data. Options include:
- Allowing only legitimate, idempotent calls through.
- Using a health/read-only endpoint if it accurately reflects the needed dependency.
- Separating provider health probes from business operations when appropriate.
- Limiting probe count and concurrency.
- Never treating "health check OK" as proof that all business actions work.

### 9.2. One successful probe is insufficient in many systems

A recovering dependency might answer 1 health request yet remain unready for peak traffic. A `HALF_OPEN` policy can require multiple successes, paired with adaptive ramp-up, concurrency limits, and monitoring to prevent a thundering herd.

### 9.3. Local vs distributed state

If each app replica maintains its own local breaker, a provider outage can still generate multiple total probes. A distributed breaker can reduce total probes, but introduces dependence on a shared state store or gateway whose failures also need a policy. Neither choice is universally right; model total clients, instances, and provider capacity.

## 10. Fallbacks must preserve security semantics

When `OPEN`, the app must decide what to return:

| Operation | Acceptable fallback | Fallback to avoid |
| --- | --- | --- |
| Public recommendations | Return empty or recent cached data, marked stale | Returning another tenant's cache |
| Public catalog | Policy-bounded cached data with TTL | Skipping price or security checks |
| Personal account balance | Safe `503` or error | Guessing balance or using unverified cache |
| Payment/transfer | Fail closed, "pending/unknown" status per contract | Reporting success without calling provider |
| Permission/entitlement check | Fail closed when unable to verify | Defaulting to allow when auth service is down |
| Security scan | Mark scan incomplete | Reporting "no vulnerabilities" |
| Audit logging | Durable local queue per policy or fail safe | Silently dropping mandatory logs |
| External search | Safe degraded result if business semantics allow | Building raw SQL to query elsewhere directly |
| LLM external tool | Tool error / approval needed | Switching to a more privileged tool |
| Bulk export | Bounded retry/defer with owner | Copying private data into a public fallback store |

**Availability never justifies bypassing authorization, tenant isolation, or sensitive data protections.** A fallback that "allows all requests" when the authz dependency fails is usually a security regression.

### 10.1. Fail open vs fail closed must be explicitly defined

"Fail closed" in authorization means **granting no permission** when evidence of authorization is missing. For public product recommendations, graceful degradation may safely return cached results. Decide **per operation and data sensitivity**, never with a global `fallback=ALLOW` flag across the app.

### 10.2. Cache fallback and tenant isolation

If caching is used:
- Keys must include tenant/principal/context per policy.
- Enforce clear TTL/age limits.
- Never reuse authenticated responses in public contexts.
- Preserve PII masking and field permissions.
- Monitor stale serving.
- Maintain an invalidation and consistency strategy.

A cache miss or stale entry must not open a bypass straight to an `OPEN` dependency.

## 11. Retry storms: how circuit breakers work with a retry budget

Suppose a client makes 3 attempts downstream per user request. When the dependency slows down, extra attempts worsen overload; the breaker may open, yet in-flight requests and layers bypassing the breaker keep hitting it.

**Sound design:**
1. Assign a clear retry owner (typically one layer close to downstream).
2. Retry only **transient, retryable failures**.
3. Never retry invalid inputs, authz failures, or schema mismatches.
4. Cap max attempts, total deadline, and backoff+jitter.
5. Maintain a **retry budget** per provider/service.
6. Apply breaker accounting on clear outcome semantics (per-attempt vs final logical call, per library design).
7. Respect provider throttling/`Retry-After` when present.
8. Retry non-idempotent operations only with suitable idempotency/cancellation guarantees.
9. Place the breaker **before** generating a retry storm or ensure retries are governed by the breaker.

### 11.1. Wrapper order matters

Two common patterns:

```text
CircuitBreaker( Retry( HTTP call ) )
    -> Breaker observes outcome after retry attempts.
    -> One logical request may emit multiple network calls before recording 1 failure.

Retry( CircuitBreaker( HTTP call ) )
    -> Each retry attempt can be evaluated by the breaker.
    -> When OPEN, retrying into OPEN can cause a busy-loop if misconfigured.
```

Neither order is universally right: choose based on **failure accounting, latency budget, cancellation, rate policy, and side effects**. Test the actual library composition rather than inferring from decorator names.

### 11.2. Total timeout must cover retries

If each attempt has a 5-second timeout and there are 4 attempts, the request can exceed 20 seconds plus backoff. Enforce an **end-to-end deadline** and cancellation, not only per-attempt socket timeouts.

### 11.3. "Call failed" does not mean side effects did not happen

A payment API might process a transaction successfully while the response times out. Repeating a mutation via retries or a `HALF_OPEN` probe can double-charge without an idempotency key and reconciliation. The circuit breaker must align with the downstream contract.

## 12. Bulkhead, bounded queue, and backpressure

A breaker may require many samples before opening; during that window, a request storm still consumes resources. A **bulkhead** caps concurrent calls to a dependency.

Example:
- At most 20 concurrent calls to the search service.
- Queue up to 40 pending calls.
- Over capacity → return an error/429/503 per contract or fallback.
- Per-request timeout.
- Circuit breaker evaluates failures/slow calls.
- Retry budget prevents workload amplification.

```mermaid
flowchart TD
    A["Ingress with auth and rate limit"] --> B["Bounded queue / concurrency gate"]
    B -->|"Accepted"| C{"Circuit breaker"}
    B -->|"Over capacity"| D["Load shed / bounded error"]
    C -->|"Allowed"| E["Timeout-bounded dependency call"]
    C -->|"OPEN"| F["Fail fast / safe fallback"]
    E --> G["Classified outcome"]
    G --> C
    H["Query size / cost and tenant policy"] --- A
```

### 12.1. Never place an unbounded queue in front of a breaker

An unbounded queue can hold millions of requests in RAM even while the breaker is `OPEN`; on recovery, it unleashes a flood of calls and stale work. Enforce queue capacity, expiry/deadlines, backpressure, and a dead-letter policy where appropriate.

### 12.2. Per-tenant or per-class bulkheads

If one tenant sends many expensive queries:
- Per-tenant quotas and query cost budgets constrain the noisy actor.
- Separate pools isolate interactive traffic from batch work.
- Breakers track downstream health.
- A global capacity guard protects overall system stability.

Avoid creating unbounded per-query-string or per-tenant-ID breakers if state or metrics could explode in cardinality; use bounded cardinality and carefully scoped keys.

### 12.3. An `OPEN` circuit does not resolve in-flight requests

For already running tasks:
- Per-call cancellation.
- DB query timeout/statement timeout.
- Process kill timeout.
- HTTP deadline.
- Worker lease/job timeout.
- Resource limits.

**Never treat an `OPEN` transition as a mechanism to "stop every query already started."** It is an admission decision for new calls, not a rollback of running side effects.

## 13. Circuit breakers and injection-induced DoS: defining real limits

Injection can impair availability through different mechanisms:

| Risk type | Mechanism example | Does a breaker help? | Root control |
| --- | --- | --- | --- |
| SQL injection | Query structure expanded, extreme join/sort cost | Can limit new calls to DB | Bind values, allowlist identifiers, query timeout/cost |
| NoSQL operator injection | Unapproved regex/aggregation operators | Can limit search requests | Typed queries, indexed filters, query limits |
| GraphQL resolver abuse | Nested fields trigger fan-out | Can limit calls per backend | Depth/complexity, field authz, batching |
| ReDoS | CPU-bound regex backtracking in-process | **Does not save active CPU call** | Safe regex, input bounds, process isolation |
| XML entity/expansion | Parser consumes heavy CPU/RAM or fetches externally | Can only limit at service boundary | Disable DTD/XXE, entity/size/depth limits |
| Template/expression injection | Evaluation/recursion or external service calls | Limits external dependency calls | Do not compile user templates, sandbox/limits |
| OS command/argument injection | Hung process, spawns many subprocesses | Limits calls to isolated tool service | Fixed argv, sandbox, process timeout |
| SSRF | Many outbound requests to internal/external APIs | Limits repeated calls to target adapter | Destination allowlist, egress deny, redirects |
| Prompt injection | Agent loops or fans out tool calls | Can limit backend tool adapter | Tool authz/schema, max steps/calls/tokens |
| General HTTP flood | Massive ingress request rate | Insufficient | Gateway rate limits, WAF/traffic control |
| Normal database outage | Network/DB timeout | Usually yes | Timeouts, breaker, bulkhead, recovery |

**Practical rule:** A circuit breaker can only reduce impact at a **controlled call boundary**; it does not alter parser/query semantics and is not a universal kill switch for operations already underway.

### 13.1. Do not let attackers turn the breaker into a DoS tool

If an API counts user-input validation failures or every query error as a "dependency failure," an actor can send malformed inputs to force the **global breaker** open, disrupting legitimate customers.

Defenses:
- Exclude expected `4xx`/schema rejects.
- Apply rate limiting and validation before reaching downstream.
- Distinguish errors indicating **dependency health** from **malicious/invalid requests**.
- Consider separate breakers by operation class/tenant/capability domain when isolation is practical.
- Alert on rejected-input spikes instead of conflating them with backend outages.
- Do not rely solely on a breaker to bound expensive but successful calls.

### 13.2. "Breaker opened" is a symptom, not the root cause

When a circuit opens due to DB timeouts:
- It could be SQL injection or an expensive query.
- It could be a missing index, DB migration, or storage I/O stall.
- It could be worker pool exhaustion or a network outage.
- It could be a provider rate limit.
- It could be misconfigured retries.

Do not label something a security incident from a breaker `OPEN` event alone. Correlate with request classes, query fingerprints, input validation rejects, DB query plans, and authorized traces.

## 14. SQL injection, query cost, and database circuit breakers

A database running heavy queries can hold transactions and connections for a long time. If untrusted input is concatenated into `WHERE`, `ORDER BY`, `LIMIT`, or dynamic SQL, an attacker can influence both query structure and cost.

**Unsafe** illustration:

```python
# Raw sort_expression from user must not be concatenated into SQL.
query = (
    "SELECT id, total_amount FROM orders "
    "WHERE tenant_id = ? ORDER BY " + sort_expression
)
cursor.execute(query, (trusted_tenant_id,))
```

Even when `tenant_id` is properly bound, `sort_expression` remains uncontrolled SQL syntax.

### 14.1. Fix injection in the query builder, not in the breaker

Use a mapping of trusted literals:

```python
SORT_FIELDS = {
    "created": "created_at",
    "total": "total_amount",
}
SORT_DIRECTIONS = {
    "asc": "ASC",
    "desc": "DESC",
}

def build_order_query(sort_key, direction):
    if sort_key not in SORT_FIELDS:
        raise ValueError("Unsupported sort field")
    if direction not in SORT_DIRECTIONS:
        raise ValueError("Unsupported sort direction")

    return (
        "SELECT id, total_amount FROM orders "
        "WHERE tenant_id = ? ORDER BY "
        + SORT_FIELDS[sort_key] + " "
        + SORT_DIRECTIONS[direction] + " LIMIT ?"
    )
```

Bound parameters still pass `tenant_id` and numeric limit via the driver; access to `total_amount` must also be authorized for the principal. Field names and SQL syntax remain server-owned constants.

### 14.2. Add database resource controls

- Query/statement timeout at the DB server or driver.
- Maximum connection pool size and acquisition timeout.
- Transaction timeout to avoid holding locks unintentionally.
- Index/query plan analysis in test environments.
- Row/result count and page size limits.
- Engine-specific memory/`work_mem`/resource group limits.
- Read replicas or workload isolation for reporting.
- Per-tenant query budgets where appropriate.
- Least-privilege DB roles; disable unsafe extensions/functions.
- Cancel queries when client deadlines expire and confirm the DB server actually stops them.

A circuit breaker helps **stop sending more calls to a degraded DB**, while the SQL injection fix remains typed binding and structural allowlisting.

### 14.3. DB timeouts: counted or not?

A DB `statement_timeout` can stem from:
- Service-wide database saturation → dependency failure.
- One unindexed or high-complexity user query → abuse/resource event.
- Explicit cancellation because the client closed the request → caller cancellation.

Per classification policy, not every statement timeout should trip the global breaker. Consider **per-operation performance policies**, query complexity guards, and visibility so malicious input does not trigger an outage for benign traffic.

### 14.4. Transaction safety when the breaker is `OPEN`

If the breaker rejects a DB call **after earlier writes in a transaction**, the application must roll back or compensate cleanly. Never return "success" if a critical DB write step was skipped. Use clear transaction boundaries and recoverable idempotent state machines.

## 15. NoSQL/search DSL: resource amplification and operator abuse

NoSQL databases and search engines accept JSON objects or query DSLs with their own semantics. An API letting users supply arbitrary aggregation pipelines or regexes can be abused to consume CPU, RAM, or query out of scope.

Unsafe pattern:

```javascript
// Do not pass raw filter objects allowing clients to pick arbitrary operators.
const filters = req.body.filters;
const rows = await database.collection("orders")
  .find(filters)
  .toArray();
```

Typed filter:

```javascript
const STATUSES = new Set(["NEW", "PAID", "CANCELLED"]);

function buildOrderFilter(input, principal) {
  if (
    !input ||
    typeof input.status !== "string" ||
    !STATUSES.has(input.status)
  ) {
    throw new TypeError("Invalid status");
  }
  return {
    tenantId: principal.verifiedTenantId,
    status: { $eq: input.status },
  };
}
```

### 15.1. Availability risks

- Unbounded regex operator length/complexity.
- Wildcard/full-text queries scanning massive volumes.
- Memory-heavy aggregation pipelines and grouping.
- Deeply nested filters and combinatorial conditions.
- Unbounded `toArray()` materializing entire result sets.
- Cross-shard/cluster scans.
- Retries when the search backend is already saturated.

### 15.2. Wrap the right adapter with the breaker

A `searchClient.execute` breaker can cut off new calls when the backend is slow or failing, yet **will not prevent a valid accepted query whose cost exceeds budget**. Add:
- Typed builders with approved operators and fields.
- Maximum regex/query length and complexity.
- Backend query/request timeouts.
- Sort/filter/index policies.
- Pagination and result size limits.
- Per-tenant quotas and bulkheads.
- Circuit breakers and fallbacks that never leak other tenants' results.

### 15.3. Search API returns 200 while costs keep rising

If queries succeed slowly, slow-call rate can reveal partial saturation. Alongside it, collect query-cost metrics, classify queries, and improve indexing rather than leaving the breaker permanently `OPEN`.

## 16. GraphQL: N+1/fan-out and resolver-level circuit breakers

One GraphQL request can include many fields/resolvers and call:
- SQL databases.
- Search indexes.
- Inventory services.
- Pricing providers.
- Recommendation services.
- User profile services.

Protecting all of `POST /graphql` with one shared breaker lets an unimportant resolver failure make the **entire GraphQL API** fail fast. Better practice where applicable:
- Breakers **per downstream dependency/operation class**.
- Field-level authorization.
- Query depth, breadth/alias, and complexity limits.
- DataLoader/batching to prevent N+1 queries.
- Per-request cost and execution deadlines.
- Bounded concurrency when dispatching resolvers.
- Partial response/error policies that do not leak data.

### 16.1. Variables do not make downstream queries automatically safe

A GraphQL variable `term` may be safely bound in the GraphQL document, yet a resolver can still concatenate it into raw SQL or a search DSL. A breaker does not replace binding or typed query builders.

### 16.2. Batch/fan-out and breaker accounting

A single GraphQL request might trigger 100 calls to inventory. Does the breaker count **100 dependent calls** or one aggregated logical operation? Understand your metrics and concurrency model. Even if the breaker opens after several failures, 90 already-started calls may remain in flight. Use batching, semaphores, and complexity/cost budgets to curb fan-out upfront.

### 16.3. Field fallbacks can become data integrity risks

If the pricing resolver fails, never substitute price `0` or an unverified value and allow checkout. Returning field errors or partial results on a catalog browsing screen may fit the contract, whereas **critical authorization and payment decisions must fail safe**.

## 17. ReDoS: a breaker does not stop in-process CPU-bound regex

**Regular Expression Denial of Service (ReDoS)** occurs when a pattern/engine/input combination triggers excessive execution steps, such as catastrophic backtracking. If regex runs on the application event loop or request thread, an outbound HTTP/DB circuit breaker **cannot interrupt the running regex computation**.

### 17.1. Risk chain

```text
Untrusted search pattern / field
   -> insufficient length/grammar validation
   -> vulnerable regex engine
   -> long CPU task
   -> app event-loop/worker starvation
   -> unrelated requests time out
```

### 17.2. Root defenses

- Do not allow user-defined arbitrary regexes unless business requirements demand them.
- Use fixed patterns or literal escaping.
- Choose a linear-time/safe regex engine where suitable.
- Cap input/pattern length and complexity.
- Use timeouts/cancellation that can **actually preempt** execution (requires understanding runtime semantics).
- Run risky parsers in an isolated process/container with CPU/RAM budgets.
- Apply rate limiting and per-tenant concurrency.
- Instrument regex execution time.

### 17.3. Breaker in front of a regex worker service

If the app calls a dedicated `regex-match-service` over RPC, a breaker can stop additional remote calls when the worker pool is saturated. Still, the worker service itself needs **per-task limits** and health/readiness checks; never use a breaker as an excuse to run unbounded regexes inside that process.

## 18. XML expansion, XPath, and template evaluation: separate parser controls from dependencies

An XML parser can exhaust CPU/RAM via DTD/entity expansion or deep nesting; XPath/XQuery can run expensive selectors; a template engine can evaluate expressions or recurse outside policy.

### 18.1. If the parser runs in-process

A circuit breaker around downstream HTTP/DB calls cannot interrupt busy in-process parser code:
- Disable DTD/external entities/XInclude when unneeded.
- Bound bytes, nodes, depth, and entities.
- Reject arbitrary XPath expressions.
- Use XPath variable binding.
- Compile templates from trusted sources, not user text.
- Bound render depth, output size, and time.
- Isolate untrusted document conversion in a sandbox.
- Avoid mounting secrets or granting arbitrary network egress.

### 18.2. If the parser is a remote microservice

A breaker can sit at the caller-to-parser-service boundary:
- Breaker per parser service/operation.
- Timeout covering network plus service processing budget.
- Bounded queue and concurrency.
- Reject oversized or over-deep input before RPC.
- `OPEN` returns a safe processing-failed/pending status rather than silently accepting bad output.
- Health probes must not themselves construct expensive resources.

### 18.3. Outbound XXE fetch differs from parser CPU expansion

If an XML parser attempts to fetch external URLs:
- URL/destination allowlists and network egress deny are primary controls.
- A breaker can curb repeated calls to a timing-out **approved fetch adapter**.
- A breaker does not stop the parser from reading local files permitted to the process.

Never treat a tripped circuit as proof that XXE or XPath injection is mitigated.

## 19. OS commands, native tools, and hung subprocesses

A file-processing service may invoke image converters, PDF renderers, or archive utilities. If an attacker controls argv/flags or the input file, a tool can:
- Run indefinitely.
- Spawn child processes.
- Open many files or network connections.
- Emit unbounded output.
- Exhaust CPU, memory, or disk.
- Trigger unintended commands if shell string concatenation is used.

### 19.1. Fix command/argument injection first

Never concatenate untrusted data into a shell string. Use a fixed executable and an **argument array**, allowlist options, and validate paths and formats. Note that `shell:false` **does not prevent argument injection** if user input is parsed as CLI flags.

### 19.2. Subprocess resource bounds

- Process wall-clock timeout and kill/cancel of the full process group/tree.
- CPU, memory, and file descriptor limits.
- Maximum stdout/stderr bytes; do not buffer unbounded output.
- Working-directory and filesystem sandbox.
- Non-root, least-privilege execution identity.
- Network egress restrictions.
- Queue and concurrency limits.
- Cleanup of temporary files.
- Error messages must never expose raw stderr containing secrets.

A breaker around a remote conversion service limits new calls when the conversion backend fails, but does not guarantee killing an already-hung native process.

### 19.3. Fail safe on conversion failure

Never report a file as "succeeded" if it has not been produced and verified. Return `FAILED` or `RETRY_LATER` status per workflow; retries need idempotency keys and attempt caps so duplicate files/exports are not generated endlessly.

## 20. SSRF and HTTP integrations: a breaker is not a destination policy

An endpoint like `fetchPreview(url)` can be abused as an arbitrary URL fetcher. A circuit breaker keyed by host or provider can reduce calls to a failing destination, but **does not verify URL legitimacy**.

A sound design:
1. Restrict to approved URL schemes and business destinations.
2. Parse and canonicalize hostname, port, and IP addresses according to transport rules.
3. Block private, link-local, metadata, and unapproved networks per policy.
4. Revalidate redirects and DNS/connection target IP addresses.
5. Enforce default-deny network egress or route via a trusted proxy.
6. Enforce authz and data minimization prior to outbound calls.
7. Set timeouts, byte caps, redirect caps, and count limits.
8. Apply the circuit breaker **after** verifying the integration is approved.
9. Enforce per-integration rate, connection, and queue quotas.

### 20.1. Breaker keys should not be attacker-chosen

Using a raw user URL as the breaker key lets every arbitrary hostname allocate a new breaker state, causing:
- Memory/cardinality explosion.
- Unbounded metric labels.
- State eviction eroding policy effectiveness.
- Fresh calls allowed to each new hostname after a previous host goes `OPEN`.
- Poor correlation and ownership tracking.

Prefer a **fixed adapter ID/provider ID** from a business registry. For multi-tenant custom webhooks, use a **dedicated delivery tier** with bounded tenant-scoped budgets and bounded state caching; never let public requests spawn unbounded breaker instances.

### 20.2. HTTP 429 and per-provider rate limits

When an approved provider returns `429`, usually respect `Retry-After` and apply queue throttling. A global breaker can block all tenants just because tenant A exceeded its quota; distinguish account-specific quotas, provider-wide outages, and tenant isolation.

### 20.3. TLS/DNS latency and errors

Timeouts during DNS resolution, TCP connect, TLS handshake, proxy `CONNECT`, or response read have distinct causes. Classify telemetry carefully using bounded labels without logging raw customer URLs. The breaker only evaluates outcomes already mapped by transport/client into meaningful error categories.

## 21. LLM/agent tool calls: bounding loops and downstream overload

An agent consuming untrusted prompts or documents can be steered into repeatedly calling search, reporting, email, or external APIs. **Prompt injection** can cause tool-use amplification or cost/availability degradation.

A circuit breaker protects **tool backend dependencies** (search APIs, model APIs, document converters), but is not the mechanism deciding whether a tool call is authorized.

### 21.1. Maintain a clear control ordering

```mermaid
flowchart TD
    A["Untrusted prompt / retrieved content"] --> B["Agent proposes tool intent"]
    B --> C["Tool schema + principal authorization"]
    C -->|"Denied"| D["Safe rejection and audit"]
    C -->|"Allowed"| E["Call/step/token quota + budget"]
    E --> F{"Breaker for approved tool adapter"}
    F -->|"CLOSED/HALF_OPEN"| G["Timeout-bounded tool call"]
    F -->|"OPEN"| H["Safe tool-unavailable result"]
    G --> I["Classified result + side effect audit"]
    J["No arbitrary network/tool permissions"] --- C
```

### 21.2. Controls that must not be skipped

- Per-user/tenant tool authorization.
- Fixed schemas and approved destinations.
- Maximum agent steps, tool calls, and tokens.
- Overall wall-clock and cost budgets.
- Per-tool concurrency caps.
- Human approval for sensitive actions.
- Secret minimization and context retention policies.
- Idempotency and bounded retries for side-effecting tools.
- Breaker protection when a backend is unhealthy.
- Egress restrictions and tool-result isolation.

### 21.3. Falling back to another tool changes privileges

If the primary search tool is `OPEN`, do not automatically fall back to a generic SQL shell, arbitrary HTTP fetch, or a broader-privilege provider. **Degraded mode must enforce equal or stricter authorization and data policies.**

### 21.4. Token/cost limits differ from network call limits

A model request can accumulate high costs before invoking an external tool. A breaker on a tool backend does not replace model token/cost quotas, input length limits, or cancellation.

## 22. Multi-tenant fairness: circuit breakers, quotas, and blast radius

A shared dependency serves multiple tenants. If tenant A triggers expensive queries or expected errors, an `OPEN` global breaker can deny service to tenant B.

### 22.1. Resource-isolation pattern

| Layer | Purpose | Suggestion |
| --- | --- | --- |
| Per-tenant input quota | Stop A from sending unbounded volume | Requests/queries/cost/bytes |
| Per-operation complexity | Prevent a single overly costly call | Query depth/regex cost/rows |
| Per-tenant concurrency | Prevent pool monopolization | Bounded permits |
| Dependency bulkhead | Cap total in-flight calls | Small isolated pool |
| Circuit breaker | Cut calls when downstream is genuinely unhealthy | Failure classifier + min samples |
| Shared global capacity guard | Protect instance/cluster | Admission/load shedding |
| Authorization | Never exceed tenant/data rights | Resource-level checks |
| Observability | Distinguish caller abuse from outage | Aggregated categories |

### 22.2. Do not create unbounded per-tenant breakers

A system with millions of tenant IDs should not create a separate breaker object or metric series per tenant by default:
- Enforce bounded state/LRU/TTL per policy.
- Derive keys only from authenticated/trusted context.
- Group tenants by backend partition or capacity pool where suitable.
- Cap metric label cardinality.
- Evaluate memory and lock contention of the breaker implementation.

### 22.3. When the shared dependency actually suffers an outage

A global breaker per **shared backend** makes sense: all tenants experience an unavailable cluster. If only one tenant's quota is rejected, that belongs to **per-tenant rate policy** and should not open a global breaker.

## 23. Choosing breaker granularity and placement by topology

Breakers can be placed:
- Inside the service's SDK/client adapter.
- At service mesh/gateway egress.
- At the API gateway for downstream routes.
- Inside queue consumers in front of external providers.
- Around DB/search cluster connection adapters.
- Per logical operation, resource pool, or provider account.

### 23.1. Rules for choosing a breaker key

A good breaker key is usually:
- **Stable**, never taken from raw user input.
- **Owned** with clear health semantics.
- **Isolated** from unrelated dependencies.
- **High-enough traffic** to yield meaningful statistics.
- **Bounded cardinality**.
- **Never usable as a privilege-bypass channel**.

Examples: `inventory-read-east`, `payment-provider-v2`, `search-interactive`. Never use full URLs, request IDs, or arbitrary search strings as keys.

### 23.2. One monolith-wide breaker is often too broad

A failure in an optional recommendation provider must not block checkout, login, and DB writes. Split breakers by dependency/capability and operation criticality.

### 23.3. An overly fine-grained breaker lacks statistical signal

Creating a breaker per unique query leaves each circuit with one sample, never reaching minimum calls while exploding state and metric memory. Choose groupings matching **shared failure domains**, not individual requests.

### 23.4. Service mesh/gateway breaker vs SDK breaker

A gateway centralizes outbound health and policies, whereas an SDK knows:
- Business error codes vs transient errors.
- Operation idempotency.
- User cancellation.
- Response schema validity.
- Tenant-specific fallbacks.

Conversely, an SDK might lack cluster-wide load visibility. When layering both, test **overlapping thresholds, timeouts, and retries** to prevent unpredictable multi-breaker oscillation/recovery loops.

## 24. Designing thresholds from workload, SLOs, and failure domain

A production breaker should tie tripping thresholds to **traffic, latency, and business impact**, rather than copying one default across every dependency.

| Setting | Design question |
| --- | --- |
| Count-based/time-based window | How are samples counted? |
| Minimum calls | Are there enough requests for reliable conclusions? |
| Failure rate | What percentage of transient failures warrants `OPEN`? |
| Slow-call duration | What counts as slow for this operation? |
| Slow-call ratio | What share of slow calls indicates downstream distress? |
| `OPEN` wait duration | How long does the dependency typically need to recover? |
| `HALF_OPEN` probes | How many probe calls and concurrency are permitted? |
| Timeout/deadline | What are single-call and overall request limits? |
| Retry budget | Can retries amplify load or duplicate side effects? |
| Bulkhead | How many in-flight calls and pending queue slots? |
| Fallback | Can the operation degrade while preserving data/authz correctness? |
| Ownership | Who is authorized to modify policy, and based on what evidence? |

### 24.1. Request residence time drives resource capacity

By Little's Law in a stable system:

\[
L = \lambda W
\]

\(L\): average requests in the system, \(\lambda\): average arrival rate, and \(W\): average residence time. When downstream latency rises, in-flight resource consumption rises unless arrivals are constrained. This formula explains **cascading saturation** rather than automatically prescribing a breaker threshold.

### 24.2. Do not lump all operation classes together

Interactive search, PDF rendering, batch export, payment authorization, and LLM generation have different latency budgets, criticality, retry safety, and capacity. A shared `slowCallDurationThreshold` either trips valid heavy operations `OPEN` or misses overload on fast operations.

### 24.3. Start in observe-only mode when lacking a baseline

You can record latency, errors, and traffic volumes first, test thresholds against synthetic failures in staging, then enable canary enforcement. Remember that **observe-only blocks no calls**; it is a calibration step and does not replace mandatory timeouts or concurrency limits.

## 25. State machine correctness under concurrency

A circuit breaker is more than a boolean `open = true`. Common race conditions include:

1. Multiple requests observing cooldown expiration and entering `HALF_OPEN` simultaneously.
2. A `CLOSED` call completing late after the circuit has already moved to `OPEN`.
3. One `HALF_OPEN` probe success overwriting an `OPEN` transition caused by another failing probe.
4. An exception inside a callback leaking a probe slot indefinitely.
5. Process restart resetting state to `CLOSED` while the backend remains in outage.
6. Wall-clock/NTP jumps skewing cooldown expiration.
7. A retry layer catching `CircuitOpen` and spinning in a retry loop.
8. State resets failing to clear or fence off samples from a previous generation.

**Invariants to uphold:** atomic state transitions, bounded `HALF_OPEN` permits, never holding locks across network calls, monotonic clocks, generation tokens for stale completions, guaranteed cleanup, and preventing callers from altering state directly.

## 26. Python: synchronous reference circuit breaker testable with a fake clock

This is an **educational example, not a production library**. It uses the standard library, one concurrent `HALF_OPEN` probe, a count-based sliding window, failure ratio, cooldown, and thread-safe state. An adapter must translate **genuine dependency faults** into `DependencyFailure`; application validation errors must not be counted as failures.

```python
from collections import deque
from threading import Lock
from time import monotonic
from typing import Callable, TypeVar

T = TypeVar("T")


class DependencyFailure(Exception):
    """Downstream error classified by the adapter."""


class CircuitOpen(Exception):
    """New requests cannot call downstream right now."""


class CircuitBreaker:
    def __init__(
        self,
        *,
        window_size: int = 10,
        min_samples: int = 5,
        failure_ratio: float = 0.5,
        open_seconds: float = 10.0,
        clock: Callable[[], float] = monotonic,
    ):
        if (
            type(window_size) is not int
            or type(min_samples) is not int
            or not 1 <= min_samples <= window_size
        ):
            raise ValueError("Invalid window/min_samples")
        if (
            not 0 < failure_ratio <= 1
            or open_seconds <= 0
        ):
            raise ValueError("Invalid threshold/cooldown")

        self._lock = Lock()
        self._clock = clock
        self._state = "CLOSED"
        self._window = deque(maxlen=window_size)
        self._min_samples = min_samples
        self._failure_ratio = failure_ratio
        self._open_seconds = open_seconds
        self._open_until = 0.0
        self._half_open_busy = False
        self._generation = 0

    def _open(self):
        # Call only while holding _lock.
        self._state = "OPEN"
        self._open_until = self._clock() + self._open_seconds
        self._window.clear()
        self._half_open_busy = False
        self._generation += 1

    def _close(self):
        # Call only while holding _lock.
        self._state = "CLOSED"
        self._window.clear()
        self._half_open_busy = False
        self._generation += 1

    def _admit(self):
        with self._lock:
            if self._state == "OPEN":
                if self._clock() < self._open_until:
                    raise CircuitOpen("Dependency temporarily unavailable")
                self._state = "HALF_OPEN"
                self._generation += 1
                self._half_open_busy = False

            if self._state == "HALF_OPEN":
                if self._half_open_busy:
                    raise CircuitOpen("Recovery probe in progress")
                self._half_open_busy = True

            return self._state, self._generation

    def _finish(self, mode, generation, failure):
        # True: dependency failure
        # False: success
        # None: neutral/unclassified error
        with self._lock:
            if (
                self._generation != generation
                or self._state != mode
            ):
                # Stale completion must not overwrite newer state.
                return

            if mode == "HALF_OPEN":
                self._half_open_busy = False
                if failure is True:
                    self._open()
                elif failure is False:
                    self._close()
                # For neutral outcomes, stay HALF_OPEN and release permit.
                return

            if mode != "CLOSED" or failure is None:
                return

            self._window.append(failure)
            sample_count = len(self._window)
            observed_failure_ratio = sum(self._window) / sample_count
            if (
                sample_count >= self._min_samples
                and observed_failure_ratio >= self._failure_ratio
            ):
                self._open()

    def execute(self, call: Callable[[], T]) -> T:
        mode, generation = self._admit()
        failure = None

        try:
            result = call()
        except DependencyFailure:
            failure = True
            raise
        except Exception:
            # Business/validation errors are not counted.
            # Callback errors still propagate.
            raise
        else:
            failure = False
            return result
        finally:
            # Release HALF_OPEN permit even when the callback raises.
            self._finish(mode, generation, failure)

    def snapshot(self):
        with self._lock:
            return {
                "state": self._state,
                "samples": len(self._window),
                "failed_samples": sum(self._window),
                "half_open_inflight": self._half_open_busy,
            }
```

### 26.1. Why do a monotonic clock and generation token matter?

- `monotonic` measures elapsed time independently of user/server clock adjustments.
- `generation` increments on every state transition; a request started in `CLOSED` that finishes after `OPEN` cannot accidentally close the breaker.
- `Lock` protects only state bookkeeping; the outbound callback runs **outside the lock**, avoiding serializing all network operations.

### 26.2. Scope and what is **not** included

This example:
- Applies only to **synchronous, thread-based** calls.
- Closes the circuit after **one** `HALF_OPEN` success, without multi-probe quorum support.
- Tracks only failures, with no slow-call threshold.
- Does not cancel running calls or enforce timeouts.
- Lacks retries, backoff, bulkheads, and logging/metrics export.
- Does not share state across multiple instances.
- Lacks forced-open/operator overrides.
- Lacks overall deadlines, idempotency, and provider-side throttling.
- Remains in `HALF_OPEN` if a callback raises a non-`DependencyFailure` exception; monitor to avoid repeated neutral probes.

**Never pass an async coroutine into `execute`**, as the unawaited coroutine object would be treated as a successful return value. Use a dedicated async implementation suited to your runtime.

### 26.3. Which errors should be mapped to `DependencyFailure`?

An adapter can translate network timeouts, connection resets, socket errors, and transient provider 5xx responses per contract. Do not blindly translate:
- Invalid user input / JSON schema validation.
- Authz denials.
- Unknown sort/filter enums.
- Business 404s.
- Caller cancellations.
- Raw programming bugs.
- HTTP 429 when separate throttle handling is required.

Classify at the adapter so untrusted requests cannot arbitrarily synthesize a "dependency failure" and poison a global circuit.

## 27. Unit tests: fake clock instead of `sleep()`

The tests below use only the standard `unittest` module and assume importing the classes from section 26.

```python
import unittest


class FakeClock:
    def __init__(self):
        self.t = 0.0

    def __call__(self):
        return self.t

    def advance(self, seconds):
        self.t += seconds


def failed_dependency():
    raise DependencyFailure("Synthetic remote failure")


class CircuitBreakerTests(unittest.TestCase):
    def make_breaker(self):
        clock = FakeClock()
        cb = CircuitBreaker(
            window_size=4,
            min_samples=4,
            failure_ratio=0.5,
            open_seconds=10.0,
            clock=clock,
        )
        return clock, cb

    def trip(self, cb):
        self.assertEqual(cb.execute(lambda: "ok"), "ok")
        self.assertEqual(cb.execute(lambda: "ok"), "ok")
        for _ in range(2):
            with self.assertRaises(DependencyFailure):
                cb.execute(failed_dependency)

    def test_closed_open_half_open_closed(self):
        clock, cb = self.make_breaker()
        self.trip(cb)
        self.assertEqual(cb.snapshot()["state"], "OPEN")

        called = []
        with self.assertRaises(CircuitOpen):
            cb.execute(lambda: called.append("unwanted"))
        self.assertEqual(called, [])

        clock.advance(10.0)
        self.assertEqual(cb.execute(lambda: "healthy"), "healthy")
        self.assertEqual(cb.snapshot()["state"], "CLOSED")

    def test_failed_probe_reopens(self):
        clock, cb = self.make_breaker()
        self.trip(cb)

        clock.advance(10.0)
        with self.assertRaises(DependencyFailure):
            cb.execute(failed_dependency)
        self.assertEqual(cb.snapshot()["state"], "OPEN")
        with self.assertRaises(CircuitOpen):
            cb.execute(lambda: "blocked")

    def test_validation_errors_are_neutral(self):
        _, cb = self.make_breaker()

        def invalid_request():
            raise ValueError("Expected schema reject")

        for _ in range(20):
            with self.assertRaises(ValueError):
                cb.execute(invalid_request)

        self.assertEqual(cb.snapshot()["state"], "CLOSED")
        self.assertEqual(cb.snapshot()["samples"], 0)

    def test_min_samples_are_honored(self):
        _, cb = self.make_breaker()
        with self.assertRaises(DependencyFailure):
            cb.execute(failed_dependency)
        self.assertEqual(cb.snapshot()["state"], "CLOSED")


if __name__ == "__main__":
    unittest.main()
```

### 27.1. Additional tests needed before production

- In `HALF_OPEN`, while one probe holds the slot, a second probe is rejected (synchronize with `threading.Event`, not flaky sleeps).
- Stale completions do not overwrite a new `OPEN` generation.
- Exact cooldown boundary behavior.
- Sliding window evicts old samples accurately.
- Expected validation/authz errors never open the breaker.
- Unexpected exceptions still release the probe permit.
- Concurrent `CLOSED` calls do not deadlock.
- Timeouts/cancellations genuinely release connections.
- Retry layer does not busy-loop on `CircuitOpen`.
- Fallback never leaks another tenant's data.

### 27.2. Breaker unit tests do not replace integration tests

Testing the reference state machine does not prove that your DB/search client actually handles timeouts and cancellations properly, or that 4xx/5xx responses are classified correctly. Test the **actual adapter + proxy/DB/driver + endpoint** in a sandbox.

## 28. Wiring a breaker into an HTTP client: contracts and timeouts

An adapter for a fixed upstream API can follow this policy flow:

```text
authenticated principal
  -> operation authorization
  -> input type/length checks
  -> bounded concurrency
  -> circuit breaker
  -> HTTP client with connect/read + overall deadlines
  -> approved provider and TLS identity
  -> classify response
  -> stable error / safe result
```

### 28.1. Classification pseudocode

```python
def approved_provider_operation(client, item_id):
    if not isinstance(item_id, str) or len(item_id) > 40:
        raise ValueError("Invalid item ID")

    # Base URL is configured by the application, never raw user URL.
    # Client must enforce destination/proxy/TLS policy.
    try:
        response = client.get_status(
            item_id,
            connect_timeout=2.0,
            read_timeout=4.0,
            follow_redirects=False,
        )
    except (TimeoutError, ConnectionError) as exc:
        raise DependencyFailure("Remote network unavailable") from exc

    if response.status_code >= 500:
        raise DependencyFailure("Remote server failed")

    if response.status_code == 429:
        # Rate limit / Retry-After handled separately.
        raise ValueError("Provider rate-limited; throttle by policy")

    if response.status_code in (400, 401, 403):
        # Security/config/business alert; not general network outage.
        raise ValueError("Provider rejected request")

    if response.status_code != 200:
        raise ValueError("Unexpected response contract")

    return response
```

**This is pseudocode**: `client.get_status` and the response type are application-owned abstractions, not a public HTTP library API. Production requires body/JSON schema/byte limits, authentication, explicit TLS policy, end-to-end deadlines, and error redaction. Never blindly convert every exception into a dependency failure.

### 28.2. Observing open results and public responses

`CircuitOpen` is an **internal signal**. The HTTP response to the client might be `503 Service Unavailable` with a stable code `DEPENDENCY_UNAVAILABLE` and policy-driven retry guidance, or a deferred job response. Avoid ambiguous `None` values indistinguishable from valid business outcomes, avoid faking success, and never leak raw stack traces, provider URLs, or secrets.

### 28.3. Block fallback bypasses

When the breaker is `OPEN`, do not open direct sockets or call a broader-privilege secondary provider just because "the primary provider failed." Approved fallbacks must retain equivalent authorization, data minimization, and retry budgets.

## 29. Async/cancellation and process boundaries

In `asyncio`, JavaScript promises, or reactive frameworks, implementations must **await the actual operation**, handle cancellation properly, and avoid blocking the event loop.

### 29.1. Invariants in async environments

- `HALF_OPEN` permits are acquired/released via `try/finally`.
- No unbounded queue of tasks awaits an `OPEN` breaker.
- No mutex/async lock is held across the duration of a network call.
- Retry loops stop once the end-to-end deadline expires.
- Caller cancellation is distinguished from dependency timeout.
- An unawaited coroutine object **is not a success**.
- If a callback throws an unexpected error, state and probe slots never get stuck.
- HTTP connection pool entries and semaphore permits are returned cleanly.
- DB server-side commands may continue running even after a client task cancels.
- Late call starts/completions relative to state generations are handled consistently.

### 29.2. Timeouts/cancellation may not preempt CPU-bound work

In some runtimes, cancelling a coroutine only delivers a signal at await points; regex backtracking or synchronous template evaluation still hogs the thread or event loop. Use dedicated worker processes, engine time limits, OS quotas, or safe linear-time algorithms where necessary.

### 29.3. Every in-flight request needs a deadline budget

A 1-second API request might budget:
- Validate + authorize: 30 ms.
- DB read: 250 ms budget.
- Provider call: 400 ms budget.
- Serialization/tracing: 50 ms.
- Margin for retry/backoff/cancellation.

This is illustrative, not a universal latency SLO. Pass the **remaining budget** across every boundary rather than granting a fresh 1-second timeout per layer and stretching total execution to many seconds.

## 30. Local vs distributed circuits: do replicas share the same health view?

Circuit breaker state can live inside each application instance or at a gateway/mesh.

| Approach | Advantages | Risks and requirements |
| --- | --- | --- |
| Per-process local | Fast, simple, no shared store required | Pods diverge in state; restarts reset |
| Per-service adapter | Close to business contract, easy classification | Each replica counts and probes independently |
| Service mesh/gateway | Sees aggregate traffic, central control | Coverage gaps, proxy semantics, single failure domain |
| Shared distributed store | Can coordinate state across replicas | Coordination outage, latency, consistency |
| Provider-driven throttling | Downstream knows its own capacity | Clients must still honor quotas and retries |

### 30.1. Thundering herd on recovery

If 100 pods have `OPEN` circuits and all finish a 10-second cooldown together, each pod may initiate one `HALF_OPEN` probe—100 total calls despite a **"1 probe" per-pod setting**.

Combine defenses:
- Cooldown jitter.
- Global/provider rate budgets.
- Staggered rollouts or adaptive ramp-up.
- Gateway-level concurrency control.
- Respecting `Retry-After` for provider throttling.
- Cluster-wide probe monitoring.

### 30.2. Restarts do not mean the dependency recovered

If state lives only in RAM, restarted pods return to `CLOSED` while the provider is still failing. Consider startup admission/slow-start, health gating, load balancing, and per-provider quotas so deployments do not accidentally overwhelm a recovering downstream service.

### 30.3. Shared breaker state introduces a new dependency

If every call queries Redis or a shared store to check whether the breaker is `OPEN`, a **state store outage** becomes its own failure risk. Define caching, timeouts, and failure policy on the coordination path; never let an unavailable state store automatically disable authorization or resource controls.

### 30.4. Never share state across unrelated failure domains

Failures in search cluster A must not open circuits for independent payment provider B. Conversely, two endpoints sharing one saturated DB may need a shared capacity guard. Group by **failure domain and business capability**, not merely hostname strings.

## 31. Telemetry: knowing whether the breaker protects or harms availability

A system with circuit breakers should observe at least:

| Signal/metric | Type | Meaning |
| --- | --- | --- |
| Current state (`CLOSED`/`OPEN`/`HALF_OPEN`) | Gauge/event | Whether dependency is currently called or blocked |
| Transitions by reason | Counter | Why state changed |
| Calls allowed/blocked | Counter | Fail-fast ratio and sample volume |
| Failure count/rate | Counter/gauge | Share attributable to dependency errors |
| Slow-call count/rate | Counter/gauge | Latency degradation despite HTTP 200 |
| Call duration histogram | Histogram | Tail latency and SLOs |
| Active calls | Gauge | In-flight resource pressure |
| Half-open probes success/fail | Counter | Recovery effectiveness |
| Retry attempts/exhausted | Counter | Amplification factor |
| Queue depth/rejects | Gauge/counter | Backpressure and overload |
| Bulkhead utilization/rejections | Gauge/counter | Pool isolation |
| Provider 429/`Retry-After` | Counter/histogram | Separate throttling signal |
| Caller validation rejects | Counter | Input-abuse signal **distinct from** dependency health |
| Timeout/cancellation outcomes | Counter | In-flight cleanup effectiveness |
| Fallback usage and stale age | Counter/histogram | Contract/security degradation |
| Error budget consumption | Derived | SLO impact |

### 31.1. Labels must have bounded cardinality

Good labels:
- `service_name` from service inventory.
- `dependency_id` from registry.
- `operation_class`.
- `environment`.
- `state`.
- `reason` from a fixed enum.
- `outcome`.

Avoid:
- Raw full URLs or hostnames supplied by users.
- SQL query text, JSON filters, or regex expressions.
- Unbounded request IDs, session IDs, or tenant IDs.
- Full HTTP bodies or token-bearing headers.
- Prompt/tool arguments.
- Stack traces as metric labels.

Forensic details belong in **protected structured logs** with redaction, retention limits, and access controls—never high-cardinality metric labels.

### 31.2. Example structured event

```json
{
  "event_name": "circuit_breaker_transition",
  "source_service": "report-api",
  "dependency_id": "search-interactive",
  "old_state": "CLOSED",
  "new_state": "OPEN",
  "reason": "FAILURE_RATE_THRESHOLD",
  "window_sample_count": 20,
  "classified_failure_count": 12,
  "policy_version": "search-v3",
  "environment": "staging"
}
```

This is a **synthetic event**. Never log raw search queries or tenant-private data simply to inspect a breaker transition. To correlate injection abuse, link via trusted request/trace IDs inside a protected tracing system.

### 31.3. A low "`OPEN` count" does not prove security

A breaker that has never opened might indicate:
- Downstream has always been healthy.
- Input validation blocked abuse upstream.
- Thresholds are set too high.
- Error classification is broken.
- Code paths bypass the breaker.
- Metrics fail to emit.
- The library lacks slow-call support.

Use conformance tests and dependency inventories; green dashboards do not replace testing.

## 32. Alerts and SLOs: separating dependency faults from bad input

A `breaker_open{dependency=search}` signal is a symptom, not self-evident proof of SQL injection or an attack.

### 32.1. Investigation signal set

Combine:
- Breaker transitions over time.
- Incoming RPS and per-operation distribution.
- Input rejects and unknown sort/filter schema events.
- Slow/failure call rates, p95/p99 latency.
- DB query fingerprints, cost/timeout metrics.
- Search cluster CPU/memory/queue depth.
- Gateway `429`/`503` counts.
- Auth principal quota anomalies.
- Retry attempts and worker queue backlog.
- Deployment/config/change events.
- Egress and network timeout categories.
- Error budget / SLO violations.

### 32.2. Alerts must never trigger automatic privilege relaxation

Alert policies may trigger on:
- Too many `OPEN` transitions in a window.
- Prolonged `OPEN` exceeding SLO with no successful `HALF_OPEN` recovery.
- Repeatedly failing `HALF_OPEN` probes.
- Fallback stale age exceeding policy.
- Rising bulkhead rejections without the breaker opening.
- High request impact on a critical operation.

When alerted, never disable input validation, bypass authz, or open network egress to "fix latency." Investigate root cause and risk trade-offs first.

### 32.3. One dependency's state does not define overall service availability

If a recommendations dependency is `OPEN`, product detail pages can still safely serve core content. If the permission service is `OPEN`, protected operations must fail closed. Dashboards and incident severity should reflect **user-visible SLIs/SLOs and data correctness**, not raw breaker `OPEN` counts alone.

## 33. Policy-as-code and configuration review

An illustrative policy record:

```yaml
# Conceptual policy intent, NOT a manifest for a specific library.
policy_id: search-interactive-breaker-v3
owner: search-platform
source_service: report-api
dependency_id: search-interactive
operation_class: tenant_scoped_read
failure_classification:
  counted:
    - connect_timeout
    - read_timeout
    - transient_provider_5xx
  ignored:
    - invalid_input
    - authorization_denied
    - business_not_found
window:
  kind: count
  size: 20
  minimum_calls: 10
open_when:
  failure_rate_at_least: 0.5
  slow_call_duration_ms: 800
  slow_call_rate_at_least: 0.5
recovery:
  open_seconds: 15
  max_half_open_concurrent_probes: 2
fallback:
  kind: stable_dependency_unavailable_error
  cross_tenant_cache_allowed: false
resource_controls:
  per_call_timeout_ms: 1000
  max_concurrent_calls: 16
  max_queue_length: 32
review_required: true
```

**Warning:** This is a **conceptual schema**, not ready-to-apply configuration for Resilience4j, Polly, Envoy, Istio, or Kubernetes. Exact key names and semantics must be verified against the API/version of the chosen library. Sample thresholds are not universal defaults.

### 33.1. Review requirements

- Clear dependency/operation identity and owner.
- Unit-tested error classification.
- Protection against global breaker poisoning from `4xx` traffic.
- Timeouts properly nested inside end-to-end deadlines.
- Retry budget and idempotency guarantees.
- Bulkhead capacity and queue depth bounds.
- Fallbacks preserving authorization and integrity.
- Safe half-open probing and race handling.
- Bounded multi-replica amplification.
- Telemetry with PII-free, bounded labels.
- Audited, time-bounded emergency overrides.
- Both negative and positive test coverage.
- Documented rollback plan and SLO alignment.

### 33.2. Security boundary: who can modify policy?

User request fields such as `breakerPolicy: "disabled"` or `retryUnlimited: true` must **never** control runtime configuration. Policy edits require RBAC, review, auditing, proper feature-flag ownership, and protection against modification via untrusted input.

### 33.3. Breaker and SLO policies evolve over time

After upgrading drivers, HTTP clients, or search engines, failure classifications, timeout semantics, and latency distributions can shift. Run **resilience contract tests** on upgrades so changed default status mappings do not silently introduce security or availability regressions.

## 34. Staged rollout: observe → canary → enforce

A safe rollout typically covers:

| Stage | Activity | Exit criteria |
| --- | --- | --- |
| Inventory | Catalog dependencies and failure domains | Every path has an owner |
| Model | Define deadlines, retries, and fallback policies | Security/data review completed |
| Baseline | Measure latency, errors, and retries | Clear sample volume and SLOs |
| Sandbox | Inject synthetic timeouts, 5xx, and slow calls | State transitions verified |
| Staging | Run adapter + real driver/test dependency | No unsafe side effects |
| Canary | Enable on a small replica/traffic slice | No SLO degradation, adequate telemetry |
| Expand | Monitor by region, tenant, and operation class | No unexpected false-opens |
| Operate | Maintain alerts, runbooks, and periodic drills | Overrides and exceptions governed |

### 34.1. Wait durations and cooldowns shift in production

Staging environments rarely match production throughput. A minimum sample of 10 may be overly sensitive under high traffic; a 100 ms timeout might break due to cross-region RTT. Validate canaries against the **actual request mix**, not synthetic health checks alone.

### 34.2. Rollback does not mean disabling all safety controls

If a new breaker config trips too often:
- Restore well-tested thresholds or the previous policy version.
- Keep timeouts, quotas, and input validation active.
- Never drop authz to recover throughput.
- If a forced-close override is considered, assess downstream overload risk and obtain approval.
- Record owner, expiry, and observed impact.

### 34.3. When library upgrades change semantics

An upgrade may change:
- Timeout/cancellation handling.
- Slow-call threshold evaluation.
- Half-open permit semantics.
- State resets across config reloads.
- HTTP status classification.
- Retry wrapper ordering.
- Metric names and labels.

Run tests against the actual integration adapter on the target runtime rather than merely validating JSON/YAML config parsing.

## 35. Availability and DoS test matrix

| Test | Sandbox setup | Expected outcome |
| --- | --- | --- |
| Happy path | Healthy dependency | Breaker `CLOSED`, app returns valid data |
| Sparse failure | One network timeout below min samples | Does not trip `OPEN` prematurely |
| Failure threshold | Enough classified errors | Trips `OPEN` precisely at threshold |
| Caller 400/422 | Invalid API schema | Does not poison breaker |
| Authorization 403 | Forbidden tenant | Downstream not called, breaker stays `CLOSED` |
| `HALF_OPEN` start | Advance fake clock past cooldown | Admits exact probe count only |
| `HALF_OPEN` failure | Controlled failing stub | Reverts to `OPEN`, starts new cooldown |
| `HALF_OPEN` success | Controlled recovered stub | Transitions to `CLOSED` per policy |
| Slow calls | Stub returns slow successes | Counted slow per library configuration |
| Request deadline | Hung stub with bounded wait | Call terminates, resources released |
| In-flight late completion | State changed mid-call | Does not corrupt newer state |
| Concurrent probes | N callers right after cooldown | Does not exceed max probe permits |
| Retry storm | Multi-layer retry test | Total attempts ≤ budget |
| Provider 429 | Stub returns `Retry-After` | Throttles properly, no tight loop |
| Partial success/payment | Timeout after server side effect | Idempotent reconciliation succeeds |
| Per-tenant abuse | Tenant A sends invalid/expensive inputs | Tenant B continues operating under isolation |
| Bulkhead saturation | Max concurrency reached | Bounded reject/queue behavior |
| Queue overflow | Jobs exceed capacity | Memory stays bounded |
| Fallback stale cache | Tenant A cache holds PII | Never served to tenant B |
| Authz dependency unavailable | Permission service `OPEN` | Fails closed |
| Optional recommendation down | Optional provider `OPEN` | Safe degraded response |
| Circuit disable override | Operator config change | Audited, time-bounded, approved |
| Multi-replica probes | N instances recover together | Aggregate calls stay within backend budget |
| Restart during outage | New pod starts | Avoids immediate stampede |
| Proxy/gateway outage | Shared routing fails | No direct network bypass |
| App vs backend errors | Synthetic 500 from app code | Classified accurately |
| Observability outage | Metrics exporter unavailable | Safety semantics do not fail open |
| Malicious expensive query | Bounded test input | Rejected by query budget; breaker acts as backstop |
| DB statement cancellation | Stub/DB timeout | Backend resources released |
| LLM tool limit | Synthetic repeated requests | Step/tool/cost quotas enforced |
| Egress policy violation | Tool targets unapproved destination | Denied independently of breaker |

### 35.1. Passing a simple "`OPEN` on 500s" test is not enough

If a test only asserts that the circuit opens after repeated 500s, bugs may still lurk:
- Fallbacks leaking cross-tenant data.
- Missing bulkheads failing to bound in-flight tasks.
- Retry loops hammering `OPEN`.
- HTTP clients opening direct sockets bypassing network policy.
- Frequent pod restarts resetting state.
- User-visible SLO degrading worse than having no breaker.

Require **positive + negative + resource + authorization tests**.

### 35.2. Do not cause real DoS to test DoS defenses

Use fake HTTP servers, controlled latency injection, test DBs with synthetic data, fake clocks, and bounded concurrency. Never unleash unbounded ReDoS payloads, heavy queries against production, XML expansion bombs, or outbound floods against unauthorized third parties.

### 35.3. Verify with the actual driver in a test environment

Mock DB timeouts do not prove production drivers handle cancellation correctly. Run dedicated tests against the exact driver, version, and topology with small resource budgets, capped query concurrency, and automatic stop triggers if safety limits are exceeded.

## 36. Case study A: SQL injection exhausts the report API's DB pool

### 36.1. Background

A `report-api` serves tenant reports where users pick `sort` and `filter`. Legacy code concatenated raw sort parameters:

```javascript
// Wrong: untrusted sort becomes SQL syntax.
const sql =
  "SELECT id, created_at, total_amount FROM orders " +
  "WHERE tenant_id = $1 ORDER BY " + req.query.sort;

const result = await pool.query(sql, [
  principal.verifiedTenantId,
]);
```

In a simulated scenario, bursts of requests cause expensive DB execution, latency climbs, and the connection pool drains. Meanwhile, API retry logic keeps dispatching requests as DB calls time out.

### 36.2. Symptoms

- p99 report latency jumps from normal levels to several seconds.
- Active DB queries and connection acquisition wait times spike.
- Driver timeouts and retry attempts climb.
- Validation and proxy logs show rising search/report input anomalies.
- The breaker (if configured) begins opening per dependency failure classification.
- Unrelated endpoints sharing the pool suffer degradation.

These figures illustrate **simulated signal patterns**, not a specific production incident. A tripped breaker **alone does not prove SQL injection**; inspect query traces and perform root-cause analysis.

### 36.3. Layered defense architecture

```mermaid
flowchart TD
    A["Untrusted sort/filter"] --> B["Input schema + allowlist"]
    B --> C["Per-user/tenant query quota"]
    C --> D["Connection bulkhead"]
    D --> E{"DB circuit breaker"}
    E -->|"Allowed"| F["Parameterized query with statement timeout"]
    E -->|"OPEN"| G["Bounded 503 / deferred report"]
    F --> H["DB role + RLS + query limits"]
    I["Observed slow/failure rates"] --> E
```

### 36.4. Ordered remediation steps

1. **Contain:** Temporarily disable unsafe dynamic sort/filter or isolate expensive reports; rate-limit by tenant.
2. **Stabilize:** Cap DB pool/queue, stop retry storms, and terminate runaway in-flight queries via server-side cancellation per policy.
3. **Fix injection:** Map business sort keys to trusted column literals; bind scalar filters and tenant identity.
4. **Add limits:** Enforce page size, query timeouts, index/cost budgets, and per-tenant concurrency.
5. **Configure breaker:** Classify genuine DB unavailability while excluding expected schema rejects.
6. **Test:** Verify valid sorting, rejected unauthorized sorting, tenant isolation, DB timeouts, and `HALF_OPEN` recovery.
7. **Deploy:** Roll out via canary while watching actual DB load.
8. **Investigate:** If unauthorized data access is suspected, run a separate forensic investigation; a breaker never proves data remained unread.

### 36.5. Mistakes to avoid

- Tripping a global breaker on attacker-generated HTTP 400s.
- Simply increasing DB timeout to 60 seconds, holding pool slots even longer.
- Allowing unlimited retries on DB timeouts.
- Falling back to cached reports from another tenant.
- Deploying WAF blocklists while leaving raw SQL concatenation intact.

**Takeaway:** A breaker stops **new calls to a struggling DB**, but preserving query syntax safety and tenant authorization remains the root fix.

## 37. Case study B: NoSQL regex operator and search cluster overload

### 37.1. Background

An app accepts JSON search filters from clients, and a helper passes the object straight to the NoSQL driver. Certain filters trigger resource-intensive regex or aggregation operations. The search cluster slows down even while many calls still return HTTP 200.

### 37.2. Why failure-rate-only is insufficient

If slow calls finish before timing out, the breaker sees a 0% failure rate even though:
- Worker pools stall waiting.
- Search shard CPU spikes.
- Queue depth rises.
- API p99 breaches SLO.
- One tenant consumes most cluster capacity.

Pair a **slow-call policy, query-cost limits, and bulkheads**. Opening a breaker purely on legally accepted expensive queries can still deny service to valid users; tighten input schemas and query budgets first.

### 37.3. Safer processing path

- Reject raw operator objects when business logic expects scalar filters only.
- Use a typed query builder with fixed `$eq` or approved operators.
- Bound regex pattern length/complexity or disallow arbitrary regexes.
- Enforce query plan/index coverage, result caps, and aggregation cost bounds.
- Apply per-tenant concurrency and request quotas.
- Use a per-search-class breaker so payment/auth services never trip `OPEN` alongside search.
- Return gracefully degraded results only when semantics and tenant isolation allow.
- Monitor slow calls, shard CPU, queue wait, breaker transitions, and validation rejects.

### 37.4. Acceptance tests

1. Valid searches with Unicode/apostrophes return correct results.
2. Unsupported objects/operators are rejected **before calling the DB**.
3. Generated queries maintain tenant scope.
4. A synthetic slow backend opens the breaker under the slow-call policy.
5. Single-tenant overload does not block unrelated operations.
6. `HALF_OPEN` recovery avoids sending a burst to the search cluster.
7. Concurrency and queue caps keep resource usage within budget.
8. Fallbacks distinguish "no results" from "search unavailable."

**Takeaway:** NoSQL injection can abuse **query structure** to inflate cost; a breaker is only one piece alongside quotas, query-cost budgets, and capacity controls.

## 38. Case study C: GraphQL resolver fan-out and tripped dependency circuits

### 38.1. Architecture

A GraphQL API resolves products alongside pricing, inventory counts, and recommendations. One GraphQL operation can invoke downstream adapters many times; without complexity caps, one request can trigger hundreds of RPCs.

```mermaid
flowchart LR
    A["GraphQL request"] --> B["Depth/cost + authz"]
    B --> C["Resolver dispatcher"]
    C --> D["Inventory bulkhead + breaker"]
    C --> E["Pricing bulkhead + breaker"]
    C --> F["Recommendations bulkhead + breaker"]
    D --> G["Inventory service"]
    E --> H["Pricing service"]
    F --> I["Optional recommendation service"]
```

### 38.2. Simulated incident

The recommendation provider goes down:
- With one shared breaker over the entire GraphQL API, legitimate inventory and pricing calls also fail.
- If resolvers retry 3 times across two layers, downstream receives far more calls than expected.
- An empty recommendation fallback may suit product browsing, whereas defaulting pricing to `0` is unacceptable.

### 38.3. Design

1. Enforce GraphQL depth, complexity, and alias limits prior to resolver execution.
2. Apply DataLoader/batching to prevent N+1 amplification.
3. Enforce a single per-request overall deadline.
4. Isolate bulkheads and breakers per dependency.
5. Avoid retrying the same business operation across multiple layers.
6. Enforce fail-safe policies on critical pricing and inventory fields.
7. Apply field-, resource-, and tenant-level authorization before adapter calls.
8. Return partial responses only when permitted by client and schema contracts.
9. Monitor query cost, resolver invocations, backend call counts, and breaker states.

### 38.4. Negative tests

- A GraphQL request exceeding the complexity budget is rejected without calling providers.
- An `OPEN` recommendation provider preserves core product data when degraded responses are allowed by contract.
- Unavailable pricing authorization/service never makes items free or allows checkout.
- Cached private records are never returned across tenants.
- Multiple aliases cannot bypass call quotas.

**Takeaway:** Scope breakers to **failure domains and criticality**, while complexity budgets and batching stop fan-out **before network calls start**.

## 39. Case study D: In-process ReDoS

### 39.1. Background

A service validates untrusted strings using a backtracking regex. For a specific class of inputs, regex evaluation burns CPU and starves the event loop of other requests.

### 39.2. Why an HTTP breaker does not help

The application stalls **before** calling DB, search, or HTTP dependencies. An outbound breaker sees no dependency timeouts because event-loop starvation occurs locally on the app CPU.

### 39.3. Defensive design

- Replace backtracking patterns with linear-time algorithms or engines where possible.
- Cap input length and grammar before running regex.
- Benchmark runtime within an execution budget in isolated test environments.
- Enforce per-tenant rate and concurrency limits.
- Isolate risky parsers in separate worker processes governed by CPU, RAM, and time quotas.
- If the worker runs as a remote service, place a breaker at the caller boundary to curb repeated requests during worker degradation.
- Enforce real cancellation/kill at process boundaries.

### 39.4. Bounded testing

Never generate inputs that hang CPUs indefinitely. Use **synthetic bounded fixtures**, process timeouts, and resource limits in tests:
- Valid inputs pass.
- Inputs exceeding length/schema reject immediately.
- Worst-case fixtures complete within budget.
- Isolated worker timeouts do not wedge API workers.
- Any breaker present never treats invalid caller input as a dependency failure.
- Worker recovery is verified with small `HALF_OPEN` probes.

**Takeaway:** Misplaced resilience controls cannot stop local parser DoS; rely on **safe parsers plus resource isolation**, using breakers only around remote dependencies.

## 40. Case study E: Prompt injection driving repeated agent tool calls

### 40.1. Background

An agent processes untrusted documents and holds tools to:
- Search tenant documents.
- Generate summaries.
- Call an approved external provider.
- Send notifications when user-authorized.

A document can embed instructions causing repeated tool calls or off-task actions. This is **prompt injection/tool abuse**, and the search backend can still overload even when every tool invocation is syntactically valid.

### 40.2. Ordered controls

```text
Untrusted content
  -> trusted instruction hierarchy
  -> proposed tool intent
  -> principal + operation authorization
  -> typed arguments/schema
  -> per-task step/token/call budgets
  -> tenant-scoped concurrency
  -> circuit breaker for approved tool backend
  -> timeout/retry/idempotency
  -> audited result and bounded context
```

### 40.3. Never treat a breaker as tool authorization

Even when the breaker is `CLOSED`, unauthorized tool calls **must still be denied**. When the breaker is `OPEN`, the agent must never pivot to a broader-privilege generic HTTP tool to "get the job done." If a tool backend returns `429`, the agent must stop or pause within policy rather than multiplying retries.

### 40.4. Security testing

- Synthetic untrusted document instructing repeated tool calls.
- Mock tool adapter logs actual authorized calls executed.
- Step, call, and token caps enforced strictly.
- High-impact actions blocked without required approval.
- Breaker opens on failing fake backend; agent receives a stable tool-unavailable response.
- Token/count budgets remain separate from network dependency health.
- Traces and tool arguments contain no raw secrets.
- Cross-tenant tool requests are rejected by authz before reaching the breaker.

**Takeaway:** A circuit breaker protects **tool backend capacity**, whereas prompt-injection defense begins with trust boundaries and strict tool permissions.

## 41. Case study F: Permission service outage and dangerous fallbacks

### 41.1. Background

An API queries an external entitlement/permission service before returning private reports. The entitlement service times out, and the breaker opens after repeated classified failures.

Dangerous fallback pattern:

```python
# DO NOT DO THIS: allowing access when the permission service fails.
try:
    allowed = permission_client.check(principal, report_id)
except Exception:
    allowed = True
```

This reduces `503` errors at the cost of turning an **availability fault into an authorization bypass**.

### 41.2. Safe design

- Catch specific classified errors rather than swallowing exceptions to permit access.
- Fail closed whenever an authoritative permission decision is unavailable.
- Return a stable `503`/`DEPENDENCY_UNAVAILABLE` or deferred response.
- Cache positive entitlements only under an explicit security/business policy defining TTL, revocation, and principal/resource scope; avoid arbitrary stale caching.
- Protect the permission backend with concurrency caps, bounded retries, and breaker config.
- Trigger alerts and incident response when authz is unavailable.
- Never loosen tenant policies merely to chase uptime metrics.

### 41.3. Testing

- Authorized users succeed when the service is healthy.
- Unauthorized users remain denied.
- Authz 5xx/timeouts trip the breaker `OPEN`.
- While `OPEN`, protected resources are **never returned**.
- Clients do not tight-loop retries against authz.
- Cache key scoping and revocation TTLs (if enabled) are verified.
- Recovery does not retroactively grant access to failed prior requests.

**Takeaway:** Technically sound circuit breaking can still open vulnerabilities if fallback semantics break invariants. **Preserving authorization outweighs returning HTTP 200.**

## 42. Runbook when a circuit breaker opens unexpectedly

An `OPEN` breaker may stem from performance degradation, resource abuse, operator misconfiguration, or an injection incident. Triage step by step:

1. **Verify:** Which circuit, dependency, operation, state, and policy version?
2. **Scope:** How many callers, tenants, regions, and user-visible SLOs are impacted?
3. **Failure source:** Failure classification, timeouts, slow calls, or forced-open?
4. **Downstream health:** Check CPU, queues, connections, error rates, capacity, and recent deployments.
5. **Input abuse:** Check for spikes in invalid filters/sorts/regexes, deep GraphQL queries, or prompt tool calls.
6. **Retry amplification:** Are downstream requests outpacing logical calls?
7. **Resource isolation:** Are bulkhead, pool, and queue limits holding?
8. **Fallback correctness:** Confirm authz, PII, and financial state remain intact.
9. **Network:** Inspect provider throttling, DNS, TLS, proxy, and routing faults.
10. **Security investigation:** If source→sink injection evidence emerges, trigger IR per policy.
11. **Containment:** Restrict offending operations/tenants based on evidence, disable unsafe features, halt retries, and tighten permissions if needed.
12. **Recovery:** Permit limited probes, watch backend health, and avoid premature forced-close.
13. **Fix:** Remediate validation, query builders, parsers, resource budgets, or underlying dependency causes.
14. **Verify:** Validate via canary and tests against real client/DB versions, checking user-visible SLOs and security invariants.
15. **Document:** Record timeline, evidence, owners, residual risk, and regression tests.

### 42.1. An alert is not automatic proof of attack

Breakers can open due to DB migrations, provider maintenance, certificate expiry, or network policy changes. Do not label a tenant malicious from breaker metrics alone; require verified request, identity, and trace evidence.

### 42.2. When an emergency override is needed

- Record owner, business impact, and security approval.
- Adjust only the affected dependency's breaker.
- Require expiry, automated review, and rollback steps.
- Ensure the change creates no retry storm and bypasses no authentication.
- Measure actual downstream load and error budget burn.
- Never force `FORCED_CLOSED` on an overloaded backend without a capacity plan.

### 42.3. Preserving evidence and privacy

Circuit-breaker metrics should record dependency ID, policy version, transitions, counts, and protected correlation IDs. Never dump raw SQL, JSON, prompts, or user data into metrics or incident chat. If data exposure from injection is suspected, run a separate data-access investigation; a breaker proves only a health/control event.

## 43. Anti-patterns: misusing circuit breakers causes DoS or security regressions

| Anti-pattern | Why it is wrong | Alternative |
| --- | --- | --- |
| "With a breaker, we don't need to fix SQLi" | Breaker cannot guard query grammar | Binding, typed builders, allowlists |
| Counting all HTTP 400s as dependency failures | Attackers poison global breaker | Separate caller-error metrics |
| Counting all HTTP 403s as backend outages | Misclassifies authz denials | Dedicated authz/config alerts |
| Infinite retries on `CircuitOpen` | Tight loop, CPU/log amplification | Fail fast with bounded backoff |
| Retrying at every microservice layer | Exponentially multiplied attempts | Single retry owner and budget |
| Missing overall deadline | Per-attempt timeouts stack up | End-to-end deadline |
| Timeout without bulkhead | High in-flight concurrency still drains pool | Concurrency and queue caps |
| Breaker without timeout | Hung operations never terminate | Per-call cancellation/kill |
| Opening on 1 single failure | Flappy breaker at low traffic | Minimum samples and sensible window |
| Excessively high minimum calls | Circuit fails to open during real outage | Tune to actual traffic volume |
| One-size-fits-all threshold across operations | False opens or missed slow calls | Per-operation-class policies |
| Monitoring failure rate only | Slow 200s still saturate pools | Slow-call rate and resource metrics |
| Resetting `CLOSED` before dependency heals | Post-restart stampede | Warm-up and slow start |
| Every pod probing simultaneously | Recovery thundering herd | Jitter and global probe quotas |
| `HALF_OPEN` admitting full traffic | Re-overloads recovering backend | Limited atomic probes |
| Failing to release probe slot on exception | `HALF_OPEN` stays wedged | `finally` blocks and timeouts |
| Late completion closing newer state | State race condition | Generation/versioned state |
| Holding mutex across HTTP calls | Serialization and lock contention | Lock only brief state updates |
| Using wall-clock time for cooldown | Broken by NTP/clock jumps | Monotonic clock |
| Single global breaker across monolith | Optional fault blocks critical paths | Per-dependency scoping |
| Keying breaker by raw URL/query string | Cardinality and memory DoS | Stable, bounded registry IDs |
| Unbounded per-tenant breakers | Millions of tracked entries | Bounded cache and grouping |
| Ignoring `429` / `Retry-After` | Violates provider rate limits | Dedicated throttling and retry budget |
| Treating all 5xx as provider faults | App/gateway faults misattributed | Endpoint-aware classification |
| Treating all unexpected exceptions as failures | App bugs trip downstream breaker | Explicit error classification |
| Treating HTTP 200 alone as healthy | Invalid schema/data still broken | Business contract validation |
| Fail-open authorization | Authz bypass during outages | Fail closed |
| Pricing failure → price `0` | Integrity and financial bug | Error/pending state |
| Serving tenant A cache to tenant B | Cross-tenant data leak | Tenant-scoped cache and authz |
| Falling back to higher-privilege tool | Privilege escalation | Equal or lesser privilege |
| Dropping network restrictions due to breaker | SSRF still reaches blocked targets | Independent egress policy |
| Protecting local CPU regex with HTTP breaker | Cannot preempt running regex | Safe regex and process isolation |
| Counting schema rejects as DB errors | Malicious input forces global outage | Reject prior to downstream |
| Leaving DB cancellation untested | Old queries continue burning DB | Verified server-side timeout/kill |
| Unbounded queue ahead of breaker | Memory and latency backlog | Bounded queue + expiry |
| Assuming `OPEN` eliminates all traffic load | Ingress auth/parsing still spends resources | Gateway admission and rate limits |
| Equating `OPEN` with proven attack | Operational faults also trip breakers | Correlated multi-signal evidence |
| Tracking p99 without outcome classes | Root cause remains opaque | Categorized outcome telemetry |
| Putting raw URL/SQL in metric labels | Leaks secrets and explodes cardinality | Bounded labels + protected logs |
| Disabling breaker to chase short-term SLO | Dumps traffic onto dying backend | Controlled, reviewed overrides |
| Never reviewing exception TTLs | Forced states linger indefinitely | Ownership, audit, and expiry |
| Running ReDoS load tests on production | Inflicts real outage | Isolated bounded test fixtures |
| Testing only `OPEN` trips | Misses fallback security and recovery | Positive, negative, and security tests |
| Copying YAML across incompatible library versions | Config silently ignored or misinterpreted | Validate against target API/version |
| Assuming `OPEN` stops in-flight DB queries | Already-running queries persist | Query cancellation and quotas |
| Ignoring multi-replica deployment effects | Split views and uneven probing | Runtime inventory and canary tests |

## 44. Circuit breaker design and review checklist

### A. Threat model, injection boundaries, and scope

1. Does the protected service/dependency have a clear owner and SLO?
2. Are all untrusted input paths reaching the dependency inventoried?
3. Are SQL/NoSQL/GraphQL/search DSLs built with typed builders?
4. Are dynamic query identifiers, sort fields, and table names allowlisted?
5. Do regex, XML, templates, and local parsers enforce separate bounds?
6. Do OS command invocations enforce safe argv, option validation, and process sandboxing?
7. Do prompt-injection / tool paths enforce authorization and call budgets?
8. Does input validation run before outbound dependency calls?
9. Is per-tenant/resource authorization consistently enforced?
10. Have inputs capable of causing slow successful calls been identified?
11. Have local CPU DoS vectors unreachable by the breaker been addressed?
12. Are the breaker's failure domain and operation class clearly scoped?
13. Have all outbound paths been checked so none bypass the breaker?
14. Is the breaker kept separate from rate limits and egress restrictions?

### B. Error classification

15. Are transient connect and read timeouts classified properly?
16. Are connection refused/reset and contract-specific 5xx errors handled?
17. Are expected HTTP 400/422/schema validation errors excluded from poisoning the circuit?
18. Do authz denials (401/403) have dedicated policies and alerts?
19. Are HTTP 404/business not-found responses excluded from backend failure counts?
20. Do provider `429`/`Retry-After` responses have proper throttling policies?
21. Are caller cancellations distinguished from dependency timeouts?
22. Are invalid response schemas and contract violations accounted for?
23. Are expensive-input query timeouts distinguished from global backend saturation?
24. Are unexpected application bugs excluded from inflating dependency failure rates?
25. Do all classified error categories have unit tests and bounded metrics?
26. Can one tenant's errors open another tenant's circuit? If so, why?

### C. Windows, thresholds, and recovery

27. Are count-based or time-based windows configured accurately for the implementation?
28. Does minimum call count fit traffic volume?
29. Is the failure-rate threshold backed by baseline and SLO evidence?
30. Is slow-call duration threshold tuned per operation?
31. Is slow-call rate enabled where long-tail saturation matters?
32. Are boundary conditions (`>=` vs `>`) tested explicitly?
33. Does `OPEN` cooldown match dependency recovery characteristics?
34. Is backoff/jitter applied when multiple replicas probe?
35. Is `HALF_OPEN` max concurrency enforced atomically?
36. Are probes idempotent or read-only safe where required?
37. Do probe success criteria genuinely reflect dependency readiness?
38. Does a failed `HALF_OPEN` probe return cleanly to `OPEN`?
39. Do neutral/unexpected errors release permits without leaks?
40. Do generation tokens prevent stale completions from mutating newer state?
41. Is a monotonic clock used for elapsed durations?
42. Do forced/disabled modes (if present) require owner, audit, and expiry?
43. Do process restarts and warm-ups avoid stampeding a struggling dependency?

### D. Timeout, retry, bulkhead, and backpressure

44. Are per-call timeouts set to match client/DB semantics?
45. Does the overall request deadline cover retries, backoff, and queuing?
46. Are DB server-side statement timeouts and cancellation tested?
47. Are native subprocess kill, time, memory, and output limits enforced?
48. Are retryable failures explicitly enumerated?
49. Are validation, authz, and client rejections excluded from retries?
50. Do retries enforce max attempts and service/tenant budgets?
51. Are tight-loop retries on `CircuitOpen` prevented?
52. Do non-idempotent operations carry idempotency keys and reconciliation?
53. Are total attempts across multi-layer retries bounded and verified?
54. Are connection pools, concurrency slots, and bulkheads bounded?
55. Do queues enforce capacity limits, expiry, and backpressure?
56. Is it understood that `OPEN` does not cancel already in-flight calls?
57. Does recovery avoid draining the entire backlog instantaneously?
58. Do per-tenant quotas stop one noisy caller from monopolizing shared capacity?
59. Does load shedding return stable, safe error responses?
60. Are HTTP clients blocked from auto-following redirects outside policy?

### E. Fallbacks, authorization, and data integrity

61. Do optional features have approved degraded behaviors?
62. Does permission/entitlement service unavailability **fail closed**?
63. Do payment and financial workflows avoid faking success?
64. Are cached fallbacks scoped by tenant/principal keys and bounded by TTL?
65. Are unauthorized principals prevented from receiving stale private data?
66. Do fallbacks preserve input validation and query parameterization?
67. Do fallbacks avoid switching to broader-privilege generic HTTP/SQL/tools?
68. Are error responses scrubbed of stack traces, queries, and credentials?
69. Are genuine business outcomes distinct from `DEPENDENCY_UNAVAILABLE`?
70. Do queued/deferred actions preserve idempotency and accurate status?
71. Is data minimization maintained when a tool backend is unavailable?
72. Are errors never silently turned into "empty results" where meaning differs?

### F. Distributed deployment, observability, and incident response

73. Are breaker keys stable and bounded rather than raw URLs, queries, or unbounded tenant IDs?
74. Has multi-pod `HALF_OPEN` probe amplification been tested?
75. Are CNI/proxy/mesh egress policies verified independently?
76. Are state locality vs sharing and coordination failure semantics documented?
77. Is there a clear fallback policy if a shared breaker state store fails?
78. Do deployments and restarts avoid widening call load onto unhealthy providers?
79. Do metrics capture state, allowed/rejected calls, failures, slow calls, and retries?
80. Are metric labels free of untrusted input, secrets, and high cardinality?
81. Do transition logs record policy version and reason?
82. Are alerts tied to user-visible SLOs rather than `OPEN` counts alone?
83. Can breaker events be correlated with gateway, DB, search, and agent tool evidence when injection is suspected?
84. Do playbooks avoid treating an `OPEN` event alone as proof of exploitation?
85. Are runbooks defined for containment vs operational dependency outages?
86. Are emergency overrides access-controlled and time-limited?
87. Do canary and rollback procedures preserve security invariants?
88. Does telemetry distinguish network/proxy faults from provider 5xx errors?
89. Are fallback quality and cache stale age actively monitored?
90. Do owners have clear criteria defining when a dependency incident is resolved?

### G. Quality and testing

91. Do unit tests cover `CLOSED→OPEN→HALF_OPEN→CLOSED`?
92. Are minimum samples and failure/slow-call thresholds tested?
93. Are concurrency/race tests synchronized with barriers/events instead of flaky sleeps?
94. Do tests verify neutral business errors never poison the breaker?
95. Do tests cover authentication and authorization fallbacks?
96. Is actual client/DB driver cancellation tested in a sandbox?
97. Are multi-tenant resource isolation and query-cost caps tested?
98. Are retry and queue behaviors verified during simulated provider outages?
99. Do integration tests run against exact deployed library and runtime versions?
100. Are false-open, false-close, and recovered ramp-up scenarios tested?
101. Do positive tests verify valid traffic succeeds normally?
102. Are destructive or replay tests strictly avoided against production and third parties?
103. Are metrics and alerts verified when the breaker opens?
104. Do tests confirm scan/instrumentation failures never report "system healthy"?
105. Are regression tests linked to past incidents and DAST findings?
106. Are breaker limitations documented in design reviews?

**A checklist aids review, not security certification.** Maintain evidence from tests, versioned configs, dashboards, sandbox fault injection, and runtime validation for critical invariants.

## 45. Self-assessment questions

1. Which type of resource boundary does a circuit breaker protect?
2. Is a breaker an anti-SQL-injection control? Why or why not?
3. When can an injected query impact availability without exfiltrating any data?
4. How do `CLOSED`, `OPEN`, and `HALF_OPEN` differ?
5. What conditions transition `CLOSED` to `OPEN`?
6. Why doesn't `OPEN` mean the dependency is completely shut down?
7. What role does `HALF_OPEN` play in recovery?
8. Why must `HALF_OPEN` constrain concurrency?
9. When is a single successful `HALF_OPEN` probe insufficient to prove full recovery?
10. What happens if cooldown is too short?
11. What happens if cooldown is too long?
12. What issues does a monotonic clock prevent compared to wall-clock time?
13. How does a generation token protect against late-completing calls?
14. Why shouldn't a mutex be held across an entire network call?
15. How do count-based and time-based sliding windows differ?
16. Why does minimum number of calls matter under low traffic?
17. How does a 100% failure rate across 1 sample differ from 1,000 samples?
18. What can slow-call rate reveal even when HTTP 200 responses stay high?
19. Should a legitimate batch export share the same slow threshold as interactive search?
20. Should HTTP 400 validation errors count as dependency failures?
21. How can an attacker cause DoS by poisoning a global breaker?
22. How should upstream HTTP 401/403 errors be investigated separately?
23. How does HTTP 429 differ from 5xx in retry and throttling contracts?
24. Does a connection timeout prove injection is occurring?
25. Why should error classification live in an adapter with business context?
26. How does a timeout differ from a circuit breaker?
27. Does a client timeout automatically terminate a query running on the database?
28. How does a bulkhead differ from a circuit breaker?
29. How does a rate limiter differ from a circuit breaker?
30. What problems do bounded queues and backpressure prevent?
31. Why can unbounded retries worsen dependency overload?
32. How can multi-layer retries multiply requests exponentially?
33. How should retries behave upon catching `CircuitOpen`?
34. How does an overall deadline differ from a per-attempt timeout?
35. Why do idempotency keys matter when a provider times out after a side effect?
36. Which operation properties govern fail-open vs fail-closed decisions?
37. Why must a permission service outage not result in allow-all?
38. Why can falling back to price `0` introduce an integrity bug?
39. What cross-tenant risks come with cached fallbacks?
40. What does SQL parameterization solve that a breaker cannot?
41. Can raw `ORDER BY` remain injectable even when `WHERE` is parameterized?
42. How should database statement timeouts and breakers work together?
43. Why isn't one tenant's overly expensive DB query necessarily a global backend outage?
44. How can NoSQL query operators/regexes inflate query cost?
45. Do GraphQL variables automatically prevent injection inside resolvers?
46. How do query depth/complexity limits differ from per-resolver breakers?
47. How can N+1 GraphQL fan-out cascade failures?
48. Can an HTTP breaker block ReDoS running on the event loop?
49. When should regex/XML/template processing be isolated into dedicated workers?
50. Which control beyond a breaker is required for XXE network fetches?
51. Do `shell:false` and process timeouts replace a CLI option allowlist?
52. What resources must be bounded for a hung subprocess?
53. Can a per-URL breaker replace an SSRF destination policy?
54. Why are raw URLs dangerous as breaker keys?
55. What happens to metrics and memory with unbounded per-tenant breakers?
56. How can a prompt-injected agent cause tool-call amplification?
57. Must agent tool authorization occur before or after the breaker?
58. Where do LLM step/token/cost budgets differ from backend breakers?
59. Why must an `OPEN` breaker never allow falling back to a broader-privilege tool?
60. How do local per-pod breakers differ from a centralized gateway breaker?
61. What happens if 100 pods start probing simultaneously after cooldown?
62. Does restarting a process mean the downstream service recovered?
63. What new dependency does shared Redis breaker state introduce?
64. Which metrics confirm why a breaker opened?
65. Why shouldn't raw SQL, prompts, or URLs be placed in metric labels?
66. Does a tripped breaker prove an ongoing attack?
67. What evidence separates an expensive-query attack from a DB maintenance outage?
68. Does clean YAML/policy parsing guarantee correct enforcement?
69. How does a fake clock benefit unit tests?
70. Do unit tests on a breaker replace integration tests with real DB drivers?
71. How should concurrent `HALF_OPEN` probes be tested without flaky sleeps?
72. What invariants must hold for async timeouts and cancellation?
73. When does fast failure during `OPEN` still fail to stop ingress DDoS?
74. Why are both canary rollouts and positive tests needed when enabling a breaker?
75. How should residual risk be assessed if a breaker limits calls while injection remains unpatched?
76. Describe a triage runbook for an unexpected breaker `OPEN` event that preserves authorization and availability.

## 46. Summary

A **circuit breaker** is a targeted resilience mechanism: when a dependency repeatedly **fails or becomes too slow**, the system temporarily **stops sending new outbound calls**, then verifies recovery with a small number of probes before resuming normal service. The **CLOSED → OPEN → HALF_OPEN** state machine, failure classifier, sliding window, minimum sample count, cooldown, and probe concurrency must be designed cohesively; thresholds decoupled from workload and SLOs trigger false opens or miss saturation.

In injection prevention, circuit breakers curb cascading impact when SQL/NoSQL queries or GraphQL resolvers overload downstream backends, when HTTP/SSRF integrations or LLM tool backends stop responding, or when an isolated parser service saturates. Still, **breakers never fix injection syntax, enforce authorization, preempt already-running local CPU work, or automatically cancel in-flight queries and processes**. Root controls remain **parameterized queries, typed builders and identifier allowlists, context-aware encoding, safe argv, XML/regex/template parser restrictions, tool authorization, query/size/depth/time budgets, and least privilege**.

Sustained resilience also demands **timeouts and end-to-end deadlines, retry budgets, idempotency, bulkheads, bounded queues and backpressure, per-tenant quotas, ingress admission, and resource isolation**. Fallbacks must uphold **authorization, tenant isolation, data integrity, and sensitive-data protections**; permission and payment workflows in particular must fail safe rather than faking success when a dependency is `OPEN`. Across multi-replica deployments, watch for thundering herds, startup resets, distributed-state trade-offs, and call paths bypassing the breaker.

For reliable operations, breaker policies need clear owners, versioning, and error semantics; metrics and alerts must track **user-visible SLOs, dependency failures, slow calls, retries, blocked calls, and recovery**, never exposing untrusted payloads in labels. Roll out through sandbox testing, canaries, and runtime validation, backed by runbooks separating dependency outages, breaker poisoning, false opens, and injection incidents. Never equate `OPEN` with "attack detected," nor `CLOSED` with "injection-safe."

**Final question:** "When untrusted input makes a dependency too slow or fail repeatedly, can we **halt load amplification and recover safely within bounds** while ensuring parsers and queries keep valid syntax, permissions and data remain intact, resources stay bounded, and attackers cannot force a global breaker open against legitimate users?"
