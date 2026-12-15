# Timeout budget in authorization: controlling latency without opening permissions on failure

## 1. Learning objectives

An endpoint can enforce permission logic accurately and still cause outages if every permission check waits too long on a database, cache, or policy service. A **timeout budget** is how you specify the **maximum total time** a request, an authorization step, and each dependency call are allowed to spend; these bounds combine into a shared **deadline** so the system responds or fails in a controlled manner.

The **Performance** chapter of the **SECURITY_AUTHORIZATION_FUNDAMENTALS** module treats performance as part of authorization design along **subject – action – resource – context**. Learners must distinguish identity authentication from authorization decisions and ensure RBAC, ABAC, object-level, and tenant permissions remain enforced server-side even when a request is nearly out of time.

After this lesson, learners can:

- Distinguish *request timeout*, *deadline*, *timeout budget*, *remaining budget*, *latency SLO*, and *retry budget*.
- Decompose an end-to-end budget across gateway, authentication, PIP, PDP, service, database, and response; compute the critical path when steps run in parallel.
- Propagate deadlines and cancellation signals through permission-checking calls, avoiding waits or retries past remaining time.
- Choose **fail closed** behavior when PIP/PDP is slow or failing, while distinguishing `DENY` from `UNAVAILABLE/TIMEOUT`.
- Evaluate trade-offs among permission caching, membership refresh, timeouts, availability, and stale-permission risk.
- Design metrics, traces, logs, and load/fault tests for tail latency, retry storms, cache misses, and permission revocation.

## 2. What is a timeout budget?

Suppose an API has a 300 ms limit to serve a request. If authentication middleware takes 80 ms, authorization takes 150 ms, and the business query takes 120 ms, total processing time already exceeds 300 ms before preparing the response. Merely setting `timeout=300ms` on **each** downstream call allows a request to wait multiple 300 ms intervals and miss the overall limit.

| Concept | Practical meaning |
| --- | --- |
| **Latency** | Observed processing time, e.g., from when the gateway receives a request until it returns the response. |
| **SLO** | Service-level objective, e.g., "99% of valid requests complete within 300 ms" at a defined measurement point. An SLO is a statistical target, not a guarantee that every request completes. |
| **Deadline** | The final timestamp until which an operation may continue; deadlines should propagate across components. |
| **Timeout** | Wait limit for one operation, e.g., at most 40 ms to fetch membership from the DB. |
| **Timeout budget** | Time slice allocated to a request or phase; e.g., authorization gets at most 80 ms out of 300 ms total. |
| **Remaining budget** | Duration from now until the deadline after accounting for time already spent. |
| **Safety margin** | Reserve for execution scheduling, returning responses, and minor jitter; not permission to auto-extend deadlines. |
| **Retry budget** | Cap on retry attempts/cost to avoid multiplying load and blowing the deadline. |

Measuring time with a **monotonic clock** within the same process:

~~~text
remaining_ms = max(0, deadline_at_ms - monotonic_now_ms)
child_timeout_ms = min(remaining_ms, dependency_limit_ms)
~~~

If `remaining_ms = 0`, do not start any new queries or potentially slow policy evaluations. When passing deadlines over the network, use protocol/library mechanisms expressing remaining time or clock-skew-aware deadlines; never subtract absolute timestamps across two machines with unsynchronized clocks.

### 2.1. Request timeouts do not replace authorization timeouts

- **Gateway timeout:** how long the gateway waits on upstream; may return `504 Gateway Timeout` if upstream misses it.
- **Application deadline:** cap for all backend processing, including queue wait time and dependencies.
- **Authorization budget:** the slice of the overall deadline reserved for attribute lookups, role/membership fetches, and policy evaluation.
- **Dependency timeout:** specific cap for a database, HTTP call, or policy engine, typically shorter than the authorization budget.
- **Client timeout:** clients may stop waiting earlier; servers should detect cancellation and halt unneeded work when possible.

These levels must be configured consistently. One layer should never have a timeout far exceeding the request's actual deadline and keep running after the result is no longer usable.

## 3. Dividing the end-to-end budget

Suppose a team sets a **design target** for `GET /tenants/{tenantId}/documents/{id}` of at most **300 ms** under defined conditions. These are **illustrative numbers** for learning budget allocation, not benchmarks or recommendations to copy verbatim in every environment.

| Stage | Illustrative budget | Component |
| --- | ---: | --- |
| Request ingress, routing, queue, and gateway | 30 ms | Gateway/ingress |
| Token or session authentication | 35 ms | Authentication middleware |
| **Authorization** | **80 ms** | PIP, PDP, policy adapter |
| Business processing, data queries/reads | 115 ms | Service/repository |
| Serialization and sending response | 20 ms | API/response |
| **Reserve** | **20 ms** | Minor variance, scheduling |
| **Total** | **300 ms** | End-to-end deadline |

~~~mermaid
flowchart LR
    R[Request: 300 ms] --> G[Gateway 30 ms]
    G --> A[Authn 35 ms]
    A --> Z[Authz 80 ms]
    Z --> B[Business 115 ms]
    B --> O[Response 20 ms]
    O --> M[Reserve 20 ms]
~~~

**Important limitation:** the numbers above are a **design allocation**, not probabilistic proof that total request p99 equals the sum of component p99s. Latencies correlate, queue, and run in parallel branches; measure **real request p95/p99** and major processing paths. Summing budgets to the deadline sets bounds, whereas SLOs are confirmed only through observed measurements.

If authn takes 10 ms instead of 35 ms, the request has more total time remaining; yet authorization should still have its **own ceiling** so a hung PIP cannot consume the service's share. Conversely, if gateway/queueing took too long and the shared deadline is nearly exhausted, the PIP must not consume its full hardcoded 80 ms.

### 3.1. Subdividing the 80 ms for authorization

For multi-tenant documents, an authorization decision might need to check the verified principal, fetch the object to learn tenant/owner, look up current membership/roles, fetch ABAC attributes, and run the PDP.

| Task | Illustrative cap | Time relationship |
| --- | ---: | --- |
| Input validation and context normalization | 10 ms | Before dependency calls |
| Read object and membership/attributes from PIP | 40 ms on critical path | Two independent queries can run in parallel, subject to correctness |
| Policy evaluation via PDP | 12 ms | After required data arrives |
| Write/push audit per design requirements | 5 ms | If synchronous, sits on critical path |
| Internal reserve | 13 ms | For short variance |
| **Total authorization budget** | **80 ms** | Must not exceed parent deadline |

Suppose two independent queries start together after normalization: object lookup takes 35 ms, membership takes 28 ms. Critical-path duration of the two queries is **roughly 35 ms** plus overhead, not 63 ms. However, the condition for parallelism must be valid: if the true tenant is unknown before checking membership, you may query membership by the route tenant to optimize, **yet must cross-check the route tenant against the server-read object's tenant** before permitting access.

~~~mermaid
flowchart TD
    S[Verified principal] --> N[Normalize request]
    N --> R[Read resource and real tenant]
    N --> I[Read membership for requested tenant]
    R --> V[Cross-check tenant and attributes]
    I --> V
    V --> P[PDP: RBAC / ABAC / object]
    P -->|PERMIT| X[Proceed with business logic]
    P -->|DENY| D[Block]
    P -->|ERROR or TIMEOUT| E[Deny access, handle error]
~~~

If the policy needs an extra lookup depending on a prior query's result, that step is **sequential** and needs its own budget on the critical path. Never optimize by dropping tenant, owner, document state, or membership checks.

## 4. Placing deadlines correctly in the authorization flow

A typical architecture:

~~~text
HTTP request
  -> authn: verify issuer, signature, audience, expiry
  -> authz entry: remaining deadline + subject + action
     -> PIP: resource (tenantId, ownerId, state)
     -> PIP: current membership/roles/attributes
     -> PDP: evaluate(subject, action, resource, context)
     -> decision: PERMIT | DENY | UNAVAILABLE
  -> PEP: run business logic only if PERMIT and request still valid
  -> DB/action + audit + response
~~~

Implementation principles:

1. **Set the deadline once** at request entry or ingress, after accounting for queue time if any. Every sub-layer uses only **remaining** time.
2. **Enforce both total and dependency caps:** `min(remaining deadline, PIP/PDP cap)`.
3. **Propagate cancellation signals** through HTTP clients, DB drivers, PDP clients, and processing tasks; verify which drivers genuinely support cancellation.
4. **Never retry on fixed timeouts** when remaining budget is insufficient for another attempt, or when retries could amplify load into an outage.
5. **Check permissions before business side effects**; once the deadline expires, never "assume ALLOW" to finish the request.
6. **Record decision states clearly:** policy denial differs from PIP timeout. Separate the two for accurate error responses, metrics, and investigations.

### 4.1. Why propagate deadlines instead of letting each layer set its own timeout?

Suppose gateway and authn already spent 170 ms of a 300 ms deadline. Entering authorization, only 130 ms remains for authorization, business logic, and response. If the PIP uses a 100 ms timeout, PDP uses 50 ms, and business uses 100 ms, the server blows past the deadline long before finishing.

Deadline propagation lets sub-components see the request is nearly out of time. Even if the PIP is configured for up to 40 ms, it must pick a smaller cap if remaining deadline is under 40 ms; the PEP must preserve room for business work while honoring the overall deadline.

### 4.2. Decision results must represent errors

Policy functions often return `PERMIT` or `DENY`; yet over the network, errors happen too:

| Internal result | Meaning | PEP action |
| --- | --- | --- |
| `PERMIT` | All conditions evaluated and granted | Proceed only if request remains valid and violates no other security constraints |
| `DENY` | Policy evaluated and denied | Do not execute business logic; typically `403` or `404` to mask existence |
| `UNAVAILABLE` / `TIMEOUT` | No trustworthy decision due to PIP/PDP/deadline error | **Do not execute business logic**; return appropriate error, e.g., `503`, or `504` at gateway |

Timing out does not mean the user lacks permissions, so never log every timeout as `DENY` in analytics. For **enforcement**, both `DENY` and `UNAVAILABLE` are **forbidden from executing**; for **observability and remediation**, the reasons must stay separated.

## 5. TypeScript example: deadlines at the enforcement point

The pseudocode below illustrates a document endpoint. `loadDocument`, `loadMembership`, `policy.evaluate`, and `verifyAccessToken` represent real, trust-configured adapters. Applications must verify the cancellation support of their database drivers and HTTP clients.

~~~ts
type AuthzDecision =
  | { kind: "PERMIT" }
  | { kind: "DENY"; reason: string }
  | { kind: "UNAVAILABLE"; reason: "TIMEOUT" | "DEPENDENCY_ERROR" };

type AuthenticatedSubject = {
  id: string;
  issuer: string;
  scopes: ReadonlySet<string>;
};

type AuthorizationInput = {
  subject: AuthenticatedSubject;
  action: "documents:read" | "documents:update";
  documentId: string;
  requestedTenantId: string;
  deadlineAtMs: number;      // performance.now() + remaining budget
  requestSignal: AbortSignal;
};

async function authorizeDocument(
  input: AuthorizationInput
): Promise<AuthzDecision> {
  const remainingMs = Math.floor(input.deadlineAtMs - performance.now());
  if (remainingMs <= 0 || input.requestSignal.aborted) {
    return { kind: "UNAVAILABLE", reason: "TIMEOUT" };
  }

  // Modern Node.js: both parent cancellation and timeout signal take effect.
  const signal = AbortSignal.any([
    input.requestSignal,
    AbortSignal.timeout(remainingMs)
  ]);

  try {
    // Safe to parallelize because membership is queried by route tenant,
    // and route tenant is cross-checked against the document's real tenant.
    const [document, membership] = await Promise.all([
      loadDocument({
        id: input.documentId,
        tenantId: input.requestedTenantId,
        signal
      }),
      loadMembership({
        issuer: input.subject.issuer,
        subjectId: input.subject.id,
        tenantId: input.requestedTenantId,
        signal
      })
    ]);

    if (signal.aborted) return { kind: "UNAVAILABLE", reason: "TIMEOUT" };

    if (!document || !membership) {
      return { kind: "DENY", reason: "NOT_ACCESSIBLE" };
    }
    if (document.tenantId !== input.requestedTenantId ||
        membership.tenantId !== document.tenantId ||
        !membership.active) {
      return { kind: "DENY", reason: "TENANT_OR_MEMBERSHIP" };
    }

    const result = await policy.evaluate({
      subject: input.subject,
      membership,
      action: input.action,
      resource: document,
      context: { tenantId: document.tenantId }
    }, { signal });

    if (signal.aborted) return { kind: "UNAVAILABLE", reason: "TIMEOUT" };
    if (result === "PERMIT") return { kind: "PERMIT" };
    if (result === "DENY") {
      return { kind: "DENY", reason: "POLICY_DENIED" };
    }
    // Never treat abnormal PDP statuses as valid policy decisions.
    return { kind: "UNAVAILABLE", reason: "DEPENDENCY_ERROR" };
  } catch (error) {
    if (signal.aborted) return { kind: "UNAVAILABLE", reason: "TIMEOUT" };
    // Log sanitized error without sensitive data in logging/monitoring layer.
    return { kind: "UNAVAILABLE", reason: "DEPENDENCY_ERROR" };
  }
}
~~~

Points to examine carefully:

- Deadlines use `performance.now()`, which is monotonic **within a single process**. Compute deadlines from the parent request's remaining time; never pass that raw number across processes.
- `AbortSignal.any` combines client/parent cancellation with budget expiration. On older Node.js runtimes, use an equivalent tested adapter.
- Both PIP calls must **actually pass** the abort signal into adapters. Timing out only an outer Promise while letting SQL/HTTP keep running creates hidden load during slowdowns.
- `loadDocument` must filter by trusted tenant in the query, and the result is still cross-checked for tenant. Roles/memberships must come from server sources, never client bodies.
- The example grants `PERMIT` only when data is complete and policy returns a clean decision. If the PDP supports `NotApplicable` or `Indeterminate`, adapters must map them to **non-permitting** paths per contract.
- If cancellation arrives right around permission approval, handlers must still check deadline and preconditions before writing. For updates susceptible to races between check and write, use transactions or write preconditions so permissions/resource states do not change unexpectedly.

**Illustrative PEP/handler:**

~~~ts
const decision = await authorizeDocument(authzInput);

switch (decision.kind) {
  case "DENY":
    return response.sendStatus(403); // or 404 when concealing objects
  case "UNAVAILABLE":
    // Never trigger business side effects without a trusted decision.
    return response.sendStatus(503);
  case "PERMIT":
    break;
}

// Handler must still honor deadline and business policy before writing.
if (requestSignal.aborted || performance.now() >= requestDeadlineAtMs) {
  return response.sendStatus(503);
}
return documentService.executeAuthorizedAction();
~~~

This code illustrates **how to consume results and deadlines**, and is not standalone. Real applications need consistent response mapping, logging, and transactions; never arbitrarily flip `503` to `200` or enter business logic when the policy engine fails to decide. If the gateway already closed the connection on timeout, the backend must still cancel work or prevent unwanted side effects per contract.

## 6. Retries, circuit breakers, and resource limits

When authz slows down at the PIP/PDP, retries can recover from transient network blips—yet can also multiply traffic and worsen congestion. Suppose a request calls the PIP up to three times with a 40 ms timeout each: retries alone can take 120 ms, exceeding an 80 ms authz budget.

### 6.1. Bounded retry rules

1. Retry only **likely transient errors** on idempotent operations or safe retry mechanisms; never retry a policy `DENY`.
2. Enforce **attempt limits**, sensible jitter/backoff, and an overall retry budget; prevent multiple layers from retrying uncoordinatedly.
3. Before retrying, check `remaining budget`: if insufficient minimum time remains to try and respond, stop and return a safe error.
4. Never extend the parent deadline on retry. The next attempt's cap is the smaller of the per-attempt cap and remaining time.
5. Track metrics to detect retry storms, especially when the PIP holds membership data needed by every request.

~~~text
remaining = deadline - now
if remaining <= required_minimum:
    return UNAVAILABLE
attempt_timeout = min(per_attempt_limit, remaining - response_margin)
~~~

Example: authorization has 25 ms left, response margin is 8 ms, per-attempt timeout is 40 ms. The next PIP call has at most **17 ms**. If that short window cannot usefully complete, skip the retry and fail cleanly.

### 6.2. Circuit breakers and bulkheads

- **Circuit breaker:** after repeated errors/timeouts, temporarily stop calling the broken dependency and return `UNAVAILABLE` fast. It must **never** become "skip policy to keep the system up."
- **Bulkhead/concurrency limit:** cap concurrent authz calls waiting on PIP/PDP so one slow dependency cannot exhaust the API's connection pool and workers.
- **Queue timeout:** time spent queued consumes deadline too. If a request expires before reaching a worker, reject early.
- **Load shedding:** under overload, reject requests cleanly to relieve congestion; never relax permissions or disable token checks.

Be careful with **hedged requests** (sending the same query to multiple replicas to cut tail latency): suitable only for permitted read queries where replicas are sufficiently consistent for permission decisions and load is bounded. Never use it as a crutch for recently revoked permissions on unsynchronized replicas.

## 7. Caching helps performance but carries security boundaries

Caches can cut membership, resource attribute, or policy evaluation latency. However, caching a `PERMIT` decision too long can allow a user whose permissions were removed to keep acting.

| Cached item | Benefit | Risks and mandatory conditions |
| --- | --- | --- |
| Public keys/JWKS of trusted issuer | Cuts network calls for signature verification | Must honor key rotation and issuer/algorithm allowlists |
| Current membership/roles | Cuts PIP latency | Set TTLs, invalidate on permission changes, key by issuer + subject + tenant |
| Resource attributes | Cuts DB reads | Owner, tenant, classification, and state can change; require version control |
| `DENY` results | Can cut load from unauthorized requests | Mind new grants and TTLs; key with full context |
| `PERMIT` results | Cuts PDP evaluations | **Most sensitive** to role/membership revocations or object/policy updates |

For example, caching decisions solely by `subjectId` is flawed: permissions also depend on **issuer, tenant, action, resource, policy version, and context attributes**. Cache keys must include or safely bind to every decision-affecting factor, paired with TTLs and invalidation on data changes.

### 7.1. Can stale PERMIT decisions be used when PIP/PDP times out?

**Default: no.** Without an explicitly approved policy governing data freshness and validity, using a stale `PERMIT` during dependency outages is **fail open** disguised as caching.

Where delayed data is genuinely acceptable, the system must explicitly specify:

- Which action types may rely on cache and for how long at most.
- How caches bind to subject, tenant, resource, action, policy version, and revocation state.
- Conditions forbidding cache usage, such as data deletion, permission changes, sensitive exports, or locked accounts.
- How **effective revocation propagation time** is measured and tested.

Never let timeouts auto-extend TTLs. If a permission source must be fresh and PIP/PDP is unavailable, return an error and do not execute the action. Prefer caching **low-sensitivity, rule-compliant data**, prefetching, or precomputing before requests arrive; all optimizations must still uphold authorization invariants.

## 8. Measuring latency and observing timeouts

Optimizing without measurement often tunes the wrong bottleneck. When a request loses time at the gateway, authentication, or queues, raising PDP timeouts will not fix the problem.

### 8.1. Metrics to monitor

| Metric | Question answered |
| --- | --- |
| End-to-end latency (p50, p95, p99) by route and request type | Are users meeting SLOs; where is tail latency? |
| Authentication latency and token validation errors | How much budget is authentication consuming? |
| Total authorization latency, PIP and PDP separately | Which step is the bottleneck on the critical path? |
| Timeout rate / unavailable rate by dependency | Are PIP/PDP/DB running out of budget or dropping connections? |
| Deny rate by policy reason code | Is the policy denial rate shifting abnormally? |
| Cache hit/miss, evictions, invalidation lag | Does caching cut latency while respecting permission revocations? |
| Retry attempts, queue wait, active concurrency | Are there signs of retry storms or saturation? |
| Remaining budget at authz entry/exit | Is authorization receiving enough time from upstream layers? |

Define measurement cleanly: whether latency is measured at the gateway or application; whether queue wait is included; which time window and traffic mix percentiles cover; and whether timed-out requests are accurately recorded. Never evaluate performance on averages alone: a few very slow requests can time out clients and spike queues.

### 8.2. Distributed tracing

~~~text
HTTP GET /documents/{id}                 total: 248 ms
  gateway + queue                        22 ms
  authentication                         17 ms
  authorization                          68 ms
    PIP resource lookup                  32 ms ──┐ parallel
    PIP membership lookup                44 ms ──┘
    PDP evaluation                       11 ms
    adapter / validation / overhead      13 ms
  service / repository                   116 ms
  response / serialization               25 ms
~~~

Numbers in this simulated trace are illustrative. With parallel calls, child spans **can overlap**; their sum does not equal the parent span. Use real timelines to inspect the critical path, queues, retry counts, connection pool waits, and slow cancellations.

In logs/audits, record request ID/trace ID, action, policy version, effect/reason code, dependency name, `remaining_budget_ms`, and elapsed duration **safely**. Never log raw access tokens/refresh tokens, sensitive resource data, or confidential policy contents. Sensitive IDs must follow data-handling rules.

## 9. Testing timeout budgets and failure cases

Do not merely test that a slow dependency produces an HTTP error. Prove **no unauthorized action occurs before or after the deadline expires**.

| Test scenario | Expected |
| --- | --- |
| Valid token, fast PIP/PDP | Permissions evaluated accurately, valid request finishes within budget |
| Missing scope/role or cross-tenant | Policy `DENY`; never flipped to `PERMIT` for optimization |
| PIP times out before returning membership | Access denied; PEP returns error or safe denial per contract |
| PDP timeout | Never defaults to `ALLOW`; zero business execution |
| Deadline already expired before authz | No new PIP queries started; returns safe error |
| Client cancels request while waiting on PIP | Cancellation propagates to adapters; stops unneeded work |
| PIP retry with only a few ms left | No retry past deadline; attempts stay within cap |
| Stale PERMIT cache after role removal | Stops granting access past defined revocation SLA |
| Cache key missing tenant/action/resource | Tests catch cross-context decision reuse |
| Missing or wrong-type attribute data | Access denied; clear reason, zero side effects |
| DB grants permission then hangs on write | No infinite non-idempotent repeats; transaction/state handled per contract |
| Traffic surge and connection pool exhaustion | Timeout rate alarms; authz never disabled to shed load |

### 9.1. Example test with fake clocks

The Vitest pseudocode confirms authz does not grant access when the PIP fails to reply. Fixtures can be implemented with fake dependencies that **honor AbortSignal**; real systems also need integration tests against real adapters/drivers.

~~~ts
it("fails closed when membership lookup exceeds the deadline", async () => {
  // Fixture simulating a lookup that never finishes before abort.
  const h = createAuthzHarness({
    membership: ({ signal }) => new Promise((_resolve, reject) => {
      signal.addEventListener(
        "abort",
        () => reject(new Error("aborted")),
        { once: true }
      );
    })
  });

  const result = await h.authorizeWithBudget({
    subject: "user_42",
    action: "documents:update",
    documentId: "doc_A1",
    tenantId: "tenant_A",
    budgetMs: 20
  });

  expect(result.kind).toBe("UNAVAILABLE");
  expect(h.businessWrites.count()).toBe(0);
});
~~~

This example uses a very short deadline to test logic; tests may need **fake clocks or scheduler control** to avoid CI wall-clock flakiness. Every test should clean up listeners/timers and ensure no dangling background work. To prove real faults cause zero side effects, add endpoint integration tests against test DBs and policy adapters rather than unit-testing a timer wrapper alone.

### 9.2. Load tests and chaos/fault injection

1. **Baseline:** measure p50/p95/p99 for permitted and denied requests, separating cache hits and misses.
2. **Ramp load:** increase concurrency and QPS safely; watch queueing, connection pools, PDP/PIP latency, and timeouts.
3. **Deliberate fault injection:** inject 30/60/120 ms delays in PIP or PDP, drop connections, return 5xx, simulate recently revoked tokens/memberships.
4. **Verify behavior:** over-budget requests never write unauthorized data; retries never grow unbounded; circuit breakers never bypass policy.
5. **Tune:** pick timeouts and concurrency limits from real distributions and business risk, then re-run the exact workload to compare.

Isolate test data and dependencies; never use production admin credentials or real tokens. For sensitive endpoints like role changes, exports, and deletions, prioritize safety invariants over trying to sustain throughput with stale permission decisions.

## 10. Common timeout design mistakes

**Mistake 1 – setting an independent 300 ms timeout in every service.** Multiple layers can wait sequentially, stretching a single request to several seconds. **Fix:** use one shared deadline, capping each call at `min(remaining, per-dependency cap)`.

**Mistake 2 – defaulting to allow on timeout.** PIP is slow so the handler runs business logic because "it couldn't check in time." **Fix:** `UNAVAILABLE/TIMEOUT` must block side effects and be recorded separately.

**Mistake 3 – multi-layer retries.** Gateway retries API, API retries PDP, and PDP retries PIP, multiplying traffic during outages. **Fix:** designate retry ownership, cap attempts, and enforce an overall retry budget.

**Mistake 4 – caching PERMIT without context bounds.** Same subject across different tenants/resources reuses old outcomes. **Fix:** key and invalidate caches by all permission-affecting attributes; test revocations.

**Mistake 5 – timing out a Promise without cancelling I/O.** HTTP responses return faster yet DB queries and connections keep running, exhausting pools. **Fix:** pass cancellation down to drivers, measure post-abort work, and bound concurrency.

**Mistake 6 – relying solely on p50 or averages.** Most requests are fast while a slow p99 times out clients. **Fix:** measure tail latency, queues, cache misses, and critical paths per request type.

**Mistake 7 – conflating `403` and `503`.** Monitoring fails to distinguish policy denials from permission-service timeouts. **Fix:** separate effect/reason codes; map errors per contract while ensuring neither grants access.

**Mistake 8 – returning 503 while still writing data.** Outer handler times out after a write was already enqueued. **Fix:** check deadlines before writes, propagate cancellation, use transactions, and guard against duplicate writes on retry.

## 11. Practice exercise: designing a budget for a multi-tenant API

**Problem:** A document read/update API has a **300 ms** request latency target. Tokens/sessions are verified server-side; policies require subject, action, resource, tenant membership, and context. Tenants A and B must stay isolated, and editors may only edit objects they own. When PIP/PDP is unresponsive, the system must fail in a controlled manner.

**Tasks:**

1. Diagram the request path from gateway to response, marking every step required before concluding `PERMIT`.
2. Start from the Section 3 budget table; substitute measurements from a test system and explain which steps run sequentially vs. in parallel.
3. Add `requestDeadline` and `authorizationDeadline` to the handler. Compute remaining time before every PIP/PDP call and abort when budget is exhausted.
4. Implement cancellation in dependency adapters and cap retries; prove a cancelled request leaves no runaway background queries.
5. Design membership or policy decision caching if needed, specifying keys, TTLs, invalidation, and committed revocation propagation time.
6. Write tests for PIP timeout, PDP timeout, client abort, removed role, cache miss, and valid requests within budget.
7. Run a controlled load test; record p50/p95/p99, timeout rates, and counts of policy denials vs. dependency errors.

**Quick calculation:** Authorization has 80 ms left. Normalization takes 10 ms, parallel resource and membership PIP calls take 31 ms and 39 ms respectively, PDP takes 12 ms, and synchronous audit takes 5 ms. Ignoring other overhead, critical-path time is:

~~~text
10 + max(31, 39) + 12 + 5 = 66 ms
80 - 66 = 14 ms reserve
~~~

If the two PIP calls had to run sequentially, time becomes **10 + 31 + 39 + 12 + 5 = 97 ms**, exceeding 80 ms. Investigate whether they can be combined or parallelized **safely per business rules**, reduce round trips, or speed up attribute sources; **never** drop permission checks just to make the budget fit.

### Self-check questions

**1. Why must a PIP timeout never return PERMIT?** Because the system lacks trustworthy data to establish permission. Timeouts must take a non-permitting path.

**2. Authz has an 80 ms budget, yet parent deadline only has 25 ms left; may it wait the full 80 ms?** No. The real ceiling is the request's remaining time, minus any margin needed for processing/response.

**3. Two parallel PIP calls take 30 ms and 45 ms; do they add up to 75 ms?** No—if truly independent and launched together, critical-path query time is roughly 45 ms plus overhead.

**4. A PERMIT decision was just cached, then the admin role was revoked; can the next request reuse it?** Only if the security contract accepts that revocation delay and the cache enforces versioning/TTL/invalidation. Sensitive actions needing high freshness must never default to stale cache fallbacks.

**5. Why distinguish timeouts from policy DENYs in metrics?** Root causes and fixes differ: missing/insufficient permissions vs. overloaded dependencies; both must prevent unauthorized operations.

## 12. Key takeaways

A timeout budget imposes **coordinated time bounds** across the entire request and especially along the permission verification path. A proper design propagates deadlines, tracks remaining time, bounds dependency calls/retries, cancels unneeded work, and keeps **RBAC, ABAC, object-level, and tenant** checks server-side. Whenever a trustworthy authorization decision is unavailable due to errors or timeouts, the PEP must **prevent business execution**. Every performance gain via caching, parallelism, circuit breakers, and bulkheads holds value only as long as security invariants and revocation commitments remain intact.

### References

- [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html) — server-side permission checks and default deny.
- [gRPC — Deadlines](https://grpc.io/docs/guides/deadlines/) — deadlines and propagating remaining time across service calls.
- [OpenTelemetry — Traces](https://opentelemetry.io/docs/concepts/signals/traces/) — observing execution paths and dependency latencies.
- [Node.js — AbortSignal](https://nodejs.org/api/globals.html#class-abortsignal) — cancellation and timeout signals in supported APIs.
