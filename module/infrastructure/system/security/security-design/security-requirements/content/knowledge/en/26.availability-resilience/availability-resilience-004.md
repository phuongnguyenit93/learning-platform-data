# Rate limiting

## 1. From overload risk to security requirement

In the **Availability and resilience** chapter, rate limiting is a mechanism that caps the amount of work a principal or group of principals may introduce into a system within a time interval. A principal may be an account, tenant, integrating application, network address, or all traffic to a feature.

An API can authenticate and authorize accurately yet still lose availability if a client sends too many valid requests. Rate limiting protects processing capacity, preserves resources for other users, curbs harmful automation, and controls costs. When specifying security requirements, the key is turning "must stop spam" into a policy with clear scope, thresholds, handling behavior, and test evidence.

After this lesson, learners should be able to:

- Link resource-abuse risks to concrete rate limiting requirements.
- Choose limit units, identifier keys, and algorithms suited to the business flow.
- Specify behavior when thresholds are exceeded, when the limiter component fails, and across multiple replicas.
- Build test criteria, logs, and metrics proving the policy works correctly.

Numbers in this lesson are **design examples for a hypothetical system**, and must be calibrated using threat modeling, load measurements, and service quality targets of the real system.

## 2. What does rate limiting protect?

Consider a report export service with 10 workers. If each job occupies a worker for 20 seconds, ideal throughput is only about 0.5 jobs/second before accounting for coordination overhead and failures. One client sending 100 requests/second can rapidly grow the queue even if that client is authorized to export reports.

Risks go beyond raw request counts:

| Business flow | Harmful behavior or incident | Affected resources | Requirement specification direction |
|---|---|---|---|
| Login | Automated password guessing or request bursts | Password-verification CPU, identity service | Throttle attempt cadence using multiple signals; provide suitable recovery mechanisms |
| OTP delivery | Repeated sends for harassment or inflating bills | SMS/email budget, recipient experience | Limit by recipient, calling principal, and shared overall budget |
| Search | Continuous heavy queries | CPU, memory, database | Limit by caller and query cost |
| Report export | Creating jobs faster than processing speed | Workers, queues, storage space | Combine job intake rate, running jobs, and queue depth |
| Partner integration | Clients retrying concurrently upon errors | Connection pools, dependent services | Control bursts, guide retries, and apply backpressure |

A useful requirement must show the relationship between **threat behavior → protected resource → control policy → verification criteria**. Simply writing "the API must have rate limiting" does not tell us which resource needs protection or what counts as passing.

### 2.1. Distinguishing related mechanisms

| Mechanism | Controlled quantity | Example |
|---|---|---|
| Rate limit | Count or work units over time | Maximum 5 jobs/minute/tenant on a sliding window |
| Concurrency limit | Units of work executing simultaneously | Maximum 2 running report jobs/tenant |
| Quota | Total usage within a period | Maximum 10,000 reports/month/tenant |
| Timeout | Maximum duration an operation may hold resources | Terminate job after 60 seconds per task cancellation policy |
| Queue bound | Count or total cost of queued work | Maximum 100 queued jobs |
| Load shedding | Work rejected when the system is under pressure | Reject additional jobs when queue is full |

Rate limits do not automatically bound in-flight requests. Accepting 10 requests/second where each request takes 30 seconds can yield roughly 300 concurrent requests in steady state. This is an estimate when arrival rates and durations are relatively stable, not a hard safe bound in all situations.

Similarly, a single request uploading a massive file or running an extremely heavy query can still cause overload despite low request counts. Requirements must combine size, complexity, duration, concurrency, and queue-capacity limits appropriate to each resource type.

Rate limiting also does not replace authentication, authorization, or defense against link-saturating network attacks. If traffic saturates network connections before reaching the application, an in-application limiter cannot protect that segment.

## 3. Starting from business flows and threat models

Before choosing an algorithm, describe the usage and abuse cases:

1. **Actors:** legitimate users with buggy clients, unauthenticated bots, compromised accounts, or integrating partners.
2. **Capabilities:** single IP or multiple IPs, single account or multiple accounts, ability to rotate API keys or open parallel connections.
3. **Resources:** CPU, database, OTP service, connection pools, workers, or third-party budgets.
4. **Impact:** degraded service quality, rising costs, queue exhaustion, or blocking other users' access.
5. **Legitimate serving needs:** normal bursts, users behind shared NAT, large tenants, batch operations, and incident-time access needs.

For instance, IP-based limiting can help with unauthenticated requests, yet an office network puts many users behind one IP. Conversely, an attacker with many IPs can bypass that limit. Policies must rest on explicit assumptions rather than equating one IP with one person.

For logins, limiting by target account curbs distributed password guessing but can also be abused to lock out legitimate account owners. Specifications must balance defense with recoverability: combine caller signals, attempt cadence, low-disclosure responses, and additional verification flows where appropriate. Never permanently lock an account solely because of high external request volume.

## 4. What elements must a rate limiting policy contain?

You can use the following template when writing requirements:

> For **flow X**, the system must limit **quantity Y** by **principal K**, at **enforcement point E**, using **algorithm A and parameters P**. When admission is denied, the system must **perform H**, under **failure condition F**, and prove compliance via **measurements or test cases V**.

A complete specification must answer these questions:

| Element | Questions to lock down |
|---|---|
| Scope | Single endpoint, endpoint group, or whole tenant? Are there multiple paths to the same business function? |
| Principal | By user, tenant, app, API credential, OTP recipient, IP, or which combination? |
| Unit | Counting requests, record counts, data volume, cost points, or accepted jobs? |
| Budget | Thresholds, refill rate, burst, cycle, and time-boundary handling? |
| Counting rule | Count all attempts, only accepted ones, or only successful ones? Is budget refunded? |
| Timing | Checked before which step, especially before resource-intensive or side-effecting operations? |
| Combination | Which independent budgets must a request pass? Evaluation and debit ordering? |
| Distributed scope | Single process, single region, or entire deployment? Maximum tolerated error? |
| Rejection | Status code, message, retry delay, and client-side behavior? |
| Failure | Fail-open, fail-closed, or switch to a bounded fallback policy? |
| Exceptions | Who may grant exceptions, scope, expiration, and audit trail? |
| Verification | Which test cases, metrics, and evidence confirm the requirement? |

Do not leave these questions as implicit decisions inside source code. Two implementations both stating "100 requests/minute" behave very differently if one uses a fixed window and the other uses a token bucket.

## 5. Choosing identifier keys and work units

### 5.1. Keys must reflect the exact protected principal

A logical key can be represented as:

```text
(policy_version, policy_id, tenant_id, actor_id, operation_group)
```

This is a data model, not a requirement to store every component verbatim in the counter store. Identifiers must come from verified sources and be normalized before key construction.

Points to specify:

- `tenant_id` must be derived from an authorization-checked access context; never trust an arbitrary client-supplied header directly.
- Unauthenticated requests must not use a self-declared `user_id` to evade pre-authentication limiters.
- If using IP addresses, define trusted proxy lists and IP extraction rules. Forwarding headers from untrusted sources must not alter caller identity.
- If limiting by API credential, rotating credentials must not accidentally bypass shared account-level or tenant-level limits when protection is required at that level.
- Normalize OTP recipients before computing keys; prevent representation variants of the same destination from creating separate budgets.
- Never include passwords, OTPs, bearer tokens, or API secrets in keys, logs, or metric labels.

If hashing personal data, consider reversal risks. Plainly hashing phone numbers or emails does not guarantee confidentiality. HMAC with a separately managed key can generate hard-to-guess internal identifiers alongside access control and retention policies.

The counter store is itself a finite resource. An attacker sending endless random identifiers can create millions of keys. Bound input sizes, set appropriate TTLs, block early, and monitor active key counts.

### 5.2. Choosing units matching cost

Request counting fits when request costs are relatively uniform. When costs vary widely, work points can be used:

```text
simple lookup: 1 point
bounded aggregate query: 5 points
large report initiation: 20 points
```

Cost points must be determined by server-side rules. Never let clients self-declare cost without verification. If cost is known only after execution, describe budget reservation, post-adjustment, or pairing with other execution limits.

For file uploads, a request-based limit still needs byte and read-duration limits. For batch processing, explicitly specify whether a batch counts as one unit or by element count.

## 6. Algorithms and their implications for requirements

### 6.1. Fixed window counter

Divides time into fixed intervals and counts events per window. Example: up to 100 requests per clock minute of the limiter.

Advantages are simplicity and small state. The limitation lies at boundaries: a client can send 100 requests right at the end of a minute and 100 right at the start of the next. Each window remains valid yet nearly 200 requests occur in a short span.

Thus, "no more than 100 requests in any consecutive 60-second span" cannot be satisfied by an ordinary 60-second fixed window alone.

### 6.2. Sliding window log and sliding window counter

**Sliding window log** records timestamps of counted events, discards those outside the window, and checks the remaining count. This accurately enforces counts within a defined sliding window, at higher memory and operational cost under heavy traffic.

**Sliding window counter** typically combines counts from adjacent windows to estimate traffic across the sliding span. It reduces state but introduces estimation error depending on algorithm and request distribution. If choosing estimation, the requirement must state maximum acceptable error or verified behavior bounds; naming the algorithm is insufficient to infer accuracy.

Example of a clear boundary convention: at time `t`, count only admissions whose timestamps fall in `(t - 60 seconds, t]`. An admission exactly at `t - 60 seconds` has expired.

### 6.3. Token bucket

A token bucket has maximum capacity `B` and refills at rate `r` tokens/second. A request with cost `c` is admitted only when at least `c` tokens exist, consuming that amount.

For example, with `B = 20`, `r = 5`, and every request costing 1 token:

- When full, it can admit an instantaneous burst of up to 20 requests.
- Once tokens are depleted, the system admits further requests only at the refill rate.
- Without traffic, the bucket refills up to 20 tokens rather than accumulating indefinitely.

With continuous refill and atomic updates, total admitted cost over a long interval `Δt` is upper-bounded by `B + r × Δt`. This bounds total work including burst, and does not mean every one-second slice admits at most `r` requests.

Specifications must lock down initial state, time resolution, rounding rules, and behavior when a request has `c > B`. Cases where cost exceeds bucket capacity must be rejected or routed to a flow with an appropriate budget; waiting for refill will never resolve them.

### 6.4. Leaky bucket and pacing mechanisms

The name leaky bucket applies to multiple variants. One variant queues work in a bounded queue and drains at a fixed pace; another tracks accumulated level to decide rejections. Describe concrete behavior rather than just naming the pattern.

If a queue exists, requirements must specify capacity, maximum wait time, expiration cancellation, and fairness across principals. Unbounded queues simply convert overload into higher latency and memory exhaustion.

### 6.5. Choosing by objective

| Objective | Selection direction | What must be verified |
|---|---|---|
| Allow small bursts while capping long-term rate | Token bucket | Burst capacity, refill, atomic updates |
| Strictly cap count in a sliding window | Sliding window log | Boundary convention and state cost |
| High volume, approximation acceptable | Sliding window counter or approximate distributed counter | Error bounds, load distribution, and bound-exceedance behavior |
| Smooth egress rate toward dependencies | Pacing mechanism with bounded queue | Drain rate, latency, capacity, and cancellation |
| Coarse periodic quota, insensitive to bursts | Fixed window | Boundary bursts and complementary controls |

## 7. Enforcement architecture and multi-layer policies

A typical flow can be organized as follows:

```text
Client
  -> Edge: coarse network-source limits and basic size checks
  -> Gateway: credential authentication, app or tenant limits
  -> Service: authorization and business policy checks
  -> Admission control: concurrency limits, queues, and job intake
  -> Worker / Database / Dependent services
```

Placing limits early reduces the cost of processing rejected requests. However, the edge often lacks full user, tenant, or business-cost visibility. Controls must therefore be layered with clear per-layer responsibilities.

A request may need to satisfy simultaneously:

```text
per-user budget
AND per-tenant budget
AND operation-group budget
AND system-wide budget
AND running or queued work limits
```

Per-user limits promote fairness among users. Per-tenant limits prevent creating multiple users to inflate total usage. System-wide budgets protect shared capacity as tenant counts grow or during widespread attacks.

The sum of per-tenant ceilings may exceed total system capacity. A ceiling is the maximum permitted usage when resources exist, not automatically reserved capacity. If contracts promise minimum guarantees per tenant, separate allocation and priority policies are needed.

Every path reaching the same business function must be reviewed: legacy API versions, alternative endpoints, admin interfaces, webhooks, and internal flows. A limit on a public endpoint can be bypassed if another call path creates the same work without equivalent controls.

## 8. Distributed systems: atomicity, error bounds, and restarts

### 8.1. Check and update must be a single decision

The pseudocode below illustrates a logical token bucket operation. All of reading state, refilling, deciding, and consuming must execute atomically where state lives:

```text
consume(key, cost, now):
    require cost > 0
    atomically:
        state = load_or_initialize(key, tokens=B, last_refill=now)
        elapsed = max(0, now - state.last_refill)
        available = min(B, state.tokens + r * elapsed)

        if cost > B:
            return DENIED_IMPOSSIBLE_COST

        if available < cost:
            save(tokens=available, last_refill=now)
            return DENIED, retry_after=(cost - available) / r

        save(tokens=available - cost, last_refill=now)
        return ALLOWED
```

The pseudocode assumes `r > 0`, a non-decreasing clock, no contention assumed for the next attempt, and omits TTLs, numeric precision, timeouts, or multiple budgets. Computed wait time is the earliest time sufficient tokens could exist assuming no other requests consume them first, not a guarantee of admission.

If two instances both read "1 token left" and both admit, the policy can be breached. Requirements must specify atomic operations matching the chosen state store; a transaction in the business database does not automatically protect counters in another store.

### 8.2. Local limits differ from global limits

If each replica locally allows 100 requests/minute and 5 replicas run, total admissions can reach 500 requests/minute. Autoscaling changes this behavior without coordination.

Three common approaches exist:

- **Shared state:** easier to express shared budgets, but depends on latency and availability of the counter store.
- **Budget slicing per replica:** reduces shared-store hits, but requires defining slice lifecycle, reallocation, replica loss, and error bounds.
- **Intentional local policy:** suited to certain coarse defense layers, provided documentation states the exact scope and shared budgets exist where needed.

Across multiple regions, choosing strong consistency vs. partitioned budgets affects latency and disconnected behavior. Phrases like "global limit" must state enforcement mechanisms and overshoot bounds during network partitions.

### 8.3. Time and state lifecycle

Within one process, use monotonic clocks to compute elapsed intervals where supported. With shared state, instances must use an agreed clock source or time rule; never arbitrarily mix monotonic clocks from different machines. If clocks can step backward, maintain observed watermarks to avoid double-refilling tokens for the same interval.

TTLs must be compatible with the algorithm. Evicting a depleted bucket early and recreating a full bucket grants extra unbudgeted capacity. Restarts, evictions, identifier key changes, and policy version changes can create similar effects unless specified.

### 8.4. Multiple budgets and undetermined outcomes

A request may consume a token from the user counter and then be rejected by the tenant counter. Decide whether to keep the consumed token or refund it. Keeping it can be valid when counting every attempt, provided it is explicitly stated. Refunding must avoid over-crediting under retries or race conditions.

Counter timeouts can occur after tokens were debited but before the service received the result. Blindly retrying can double-charge. Requirements must specify how to handle uncertain results, such as short-lived decision IDs or conservative fallback policies.

Business idempotency does not automatically make token consumption idempotent. Distinguish anti-abuse budgets per attempt from budgets per actually created job.

## 9. Exceedance responses and retry behavior

For HTTP, `429 Too Many Requests` is appropriate when a request is rejected due to rate-limiting policy. If the service cannot accept work due to general capacity failure or failing dependencies, a response like `503 Service Unavailable` may reflect the cause better. API contracts must distinguish these two situations.

Example response for a tenant limit:

```http
HTTP/1.1 429 Too Many Requests
Content-Type: application/json
Cache-Control: no-store
Retry-After: 12

{
  "code": "RATE_LIMIT_EXCEEDED",
  "message": "Report creation limit reached. Please try again later.",
  "retryAfterSeconds": 12,
  "requestId": "req-example-001"
}
```

`Retry-After: 12` indicates a 12-second wait in this example. The server must define rounding rules so clients do not retry early just because fractional seconds were truncated down. When recovery time cannot be determined, avoid giving an unfounded exact duration.

When multiple limits apply simultaneously, published retry delays should reflect known blocking limits. Even then, competing traffic or capacity changes may still cause retries to be rejected.

Client requirements should include:

- Respecting server-published wait times when provided.
- Applying backoff and jitter to avoid synchronized client retries.
- Enforcing maximum attempt counts or retry durations, plus an overall operation deadline.
- Automatically retrying side-effecting operations only when the idempotency contract permits.
- Never opening extra parallel connections to compensate for a rate-limited request.

Messages must not disclose whether an account or OTP recipient exists. Remaining-count fields, internal policy names, and limit scopes must be evaluated against client needs and threat models before exposure.

## 10. When the limiter component fails

Neither fail-open nor fail-closed suits every flow:

| Failure policy | Benefit | Risk | What must be specified |
|---|---|---|---|
| Fail-open | Preserves availability when counter store fails | May overload downstream resources | Scope, duration, and fallback bounds |
| Fail-closed | Admits no work without an allow decision | Limiter becomes a service outage point | Recovery flow and acceptable impact level |
| Bounded degraded mode | Continues partial service using fallback budgets | Error bounds and fairness shift | Total ceiling, budget split, and return conditions |

For example, an SMS-sending flow with direct monetary cost may refuse new sends when budgets cannot be determined. A low-cost data-read API may be allowed a short-lived local fallback limit. Decisions must stem from agreed risks and serving targets.

For fallback modes, do not merely write "100 requests/second/instance." Doubling instances doubles the total budget. Cap the number of instances allowed to draw that budget or pre-allocate bounded total budgets. If overshoot bounds cannot be proven, the specification must acknowledge that limitation.

Operational requirements must define decision timeouts, mode-switch thresholds, alerts, recovery conditions, and post-reconnect state handling. Never silently ignore limiter errors and log them as normal allows.

## 11. Verifiable specification example: report creation

### 11.1. Context and objective

A hypothetical system provides `POST /reports` to multiple tenants. Each report is a resource-expensive job. Risk `R-AV-04` is that a tenant or buggy client creates too many jobs, exhausting workers and increasing wait times for other tenants.

The goal is to limit accepted new jobs, keep the queue bounded, and return clear responses. Authentication, data-access authorization, and input format validation remain independent preconditions.

### 11.2. Illustrative requirement set

| ID | Requirement |
|---|---|
| SEC-RL-01 | Each tenant may have at most 5 new jobs accepted within the sliding window `(t - 60 seconds, t]`, using server-determined acceptance time. |
| SEC-RL-02 | Requests without a valid tenant or lacking report-creation permission must not create jobs or launch report tasks. |
| SEC-RL-03 | A new job is accepted only after passing tenant budget and queue limits. At any time, the system holds at most 100 queued jobs total; each tenant has at most 2 running jobs. |
| SEC-RL-04 | When exceeding the per-tenant rate limit, the API returns `429`, a stable error code, and a window-based retry delay. Rejected requests create no job. |
| SEC-RL-05 | When the shared queue is full or the system cannot decide safely, the API admits no new jobs; capacity or dependency failures are reflected with `503`, with retry guidance when determinable. |
| SEC-RL-06 | The policy applies across all replicas within deployment scope; concurrent requests must not breach SEC-RL-01 or queue bounds. |
| SEC-RL-07 | When the rate-limit decision store is unavailable, report creation rejects new job intake; decision step deadline is 100 ms. Never execute report export prior to the decision. |
| SEC-RL-08 | Within a 24-hour idempotency protection window from acceptance, retries of an accepted job with the same valid key return the same job without creating another job or consuming additional new-job budget. All attempts still face gateway anti-abuse limits. |
| SEC-RL-09 | Measure allow, deny, and error decisions separately by policy; under design-scope load testing, p99 limiter decision latency does not exceed 20 ms. |
| SEC-RL-10 | Changing thresholds or granting exceptions requires actor identity, scope, reason, timestamp, expiration if an exception, and an audit trail. |

The 20 ms milestone is a normal-operation latency budget in the example. The 100 ms milestone is the decision-step deadline when the dependency is unresponsive, excluding client network transit time. The two milestones serve different conditions and must be measured separately.

"All replicas" here includes every job-creation path within the specified deployment scope. If the product operates across multiple regions, explicitly state whether tenants are limited cross-region or allocated per-region budgets.

### 11.3. Counting and job-acceptance rules

To keep the requirements above consistent, design must also lock down:

1. A new job is counted when intake rights and the job record are durably established per design.
2. Jobs that later fail during processing still count as accepted jobs in the window; do not automatically refund budget based on processing outcomes.
3. Requests rejected prior to acceptance do not consume the 5-job budget, but still count toward attempt limits at the gateway.
4. Retries with the same idempotency key must be verified for matching tenant and operation payload before returning the existing job. Same key with different payload is rejected per API contract.
5. When acceptance outcome is uncertain due to network failure, the system must reconcile via the idempotency key rather than creating a new job just because the client missed the response.
6. After the idempotency protection period expires, clients must not assume an old key still prevents creating a new job; API contracts must specify reconciliation and out-of-window retries.

If the counter and job store live in different systems, a coordinating design preserving these invariants is needed—such as reserving an intake slot, confirming, and recovering hung reservations. Calling a counter and pushing to a queue in two separate steps does not by itself prove correctness under failures.

Direct paths into workers or queues bypassing admission control must also be blocked. Queue write permissions and policy modification permissions are part of this mechanism's security requirements.

## 12. Test criteria and evidence

### 12.1. Example verification matrix

| Test case | Setup and stimulus | Expected observable outcome |
|---|---|---|
| T01 — Within threshold | Tenant A creates 5 jobs in 10 seconds; queue has space | All 5 jobs accepted; none rate-limited |
| T02 — Exceeding threshold | After T01, send 6th job request before first acceptance leaves window | Returns `429`; A's total new jobs remain 5; no job-creation side effects |
| T03 — Window boundary | Oldest job at second 0; test once at 59.999 s and once at 60.000 s using test clock | Blocked before boundary; at boundary, job at 0 s no longer counts per `(t - 60, t]`, unless another limit blocks |
| T04 — Concurrency | 50 distinct valid job requests from A simultaneously across multiple replicas; empty history, queue has space, dependencies healthy | Exactly 5 jobs accepted in window; remaining attempts rate-rejected |
| T05 — Tenant isolation | A exhausted budget; B sends request while shared capacity remains sufficient | B is not rejected solely because A exhausted its budget |
| T06 — Concurrency limit | A has multiple accepted jobs, workers healthy | Never more than 2 running jobs for A simultaneously |
| T07 — Full queue | Create state with 100 queued jobs then send another request | No new job accepted; response matches specified capacity error |
| T08 — Counter store failure | Force decision operation to time out | No new job created; decision finishes within deadline; metrics record error and handling mode |
| T09 — Restart | A exhausted budget; restart a replica then keep sending | No fresh bucket or window granted to A simply because a replica restarted |
| T10 — Idempotency | Within 24 hours, retry same key and same payload for an accepted job | Returns same job; does not increase new job count or debit extra job budget |
| T11 — Source spoofing | Alter untrusted tenant or IP headers | Does not shift budget onto an arbitrary client-chosen principal |
| T12 — Latency | Measure limiter at defined load and key distribution | p99 stays within budget; metrics separate normal, denied, and error decisions |

To keep tests reproducible, record replica count, load level, tenant distribution, initial state, clock source, and measurement duration. A test sending sequential requests to one replica does not prove system-wide requirements.

For T03, build history with 5 active jobs before the first probe and control the clock to avoid depending on test-host scheduling. For T04, synchronize load dispatch and prevent the window from sliding past older jobs' expiration mid-test.

Response observation must pair with reconciling job records or durable intake events; counting `429` codes alone does not prove no unintended jobs were created.

### 12.2. Fault and lifecycle testing

Beyond normal paths, verify:

- Two concurrent requests racing for the last token or last queue slot.
- Timeouts occurring after updating budget but before the caller receives the outcome.
- Eviction or TTL expiration, policy changes, and key-version transitions.
- Partial connectivity loss, adding or removing replicas, counter store recovery.
- Bursts of valid traffic, multiple users behind NAT, and skewed load across replicas.
- Generating many random identifiers to grow key count, store size, and metric cardinality.
- Synchronized client retries right as the service recovers.

Each case must have expected results tied to the actual architectural choices. Where distributed error margins are permitted, verify errors remain within committed bounds rather than substituting "most requests were blocked."

## 13. Logging, metrics, and operations

Decision logs should provide enough facts for investigation without becoming an overload source or data leak:

```text
request_id
policy_id, policy_version
operation_group
decision = allowed | denied | error
reason = budget_exhausted | dependency_timeout | invalid_identity | ...
subject_ref = controlled internal identifier
retry_after_seconds if deterministically grounded
limiter_latency_ms
mode = normal | fallback
```

Do not log every allowed request in full if traffic is huge. Aggregated metrics and sampling may serve routine logs, while configuration changes and critical events must obey locked audit rules. Even millions of blocked requests must not fill disks due to unbounded logging.

Useful metrics typically include:

- Allowed, denied, and error request rates by policy group.
- p50, p95, p99 latencies of decision operations.
- Fallback mode transitions and duration spent in fallback.
- Active key count, state-store memory, and eviction counts.
- Pending jobs, running jobs, oldest job age, and dependent-service utilization.

Avoid attaching user IDs, IPs, or API keys as unbounded metric labels. Per-principal detail belongs in controlled logging or analytics systems.

Rising `429` rates may stem from attacks, buggy clients, overly tight policies, or legitimate demand growth. Correlate alerts with latency, error rates, queues, and dependency health. Never raise thresholds solely to reduce rate-limited responses without understanding the root cause.

Operational processes need least-privilege configuration access, version tracking, pre-apply validation, rollback capability, and expiration bounds on exceptions. When updating policies, state whether existing state is preserved or migrated; accidentally refilling all buckets can trigger huge bursts.

## 14. Linking requirements to risks, architecture, and the development lifecycle

A minimal traceability chain for the reporting example:

| Risk or objective | Related requirements | Architectural decision | Verification evidence |
|---|---|---|---|
| R-AV-04: One tenant consumes job intake capacity | SEC-RL-01, 03, 06 | Shared sliding window; admission control | T02, T04, T05, T07 and actual jobs created |
| Loss of control on counter store failure | SEC-RL-05, 07 | Reject new jobs after decision deadline | T08 and post-state-write fault tests |
| Retries create extra jobs or double-charge budgets | SEC-RL-08 | Tenant- and payload-bound idempotency; outcome reconciliation | T10 and lost-response tests |
| Limiter adds out-of-budget latency | SEC-RL-09 | Load-appropriate enforcement point and state store | T12, latency percentiles, and overhead measurements |
| Threshold changes disable controls | SEC-RL-10 | Authorized, versioned, audited configuration | Permission-change, exception-expiry, and rollback tests |

During design, lock down protected resources and invariants. During implementation, translate them into atomic decisions, normalized keys, and error handling. During testing, inspect both responses and side effects. During operations, compare real usage against initial assumptions and update policies under control.

Do not record only a tool name in requirement documents. Tools are implementation choices; requirements must retain meaning even if you swap gateways, counter stores, or worker allocation schemes.

## 15. Common specification mistakes and fixes

| Ambiguous specification | Problem | Better phrasing |
|---|---|---|
| "Each API max 100 requests/minute" | Missing principal, window, and distributed scope | State API group, key, algorithm, parameters, scope, and exceedance criteria |
| "Limiting by IP is enough" | Ignores NAT, proxies, and distributed bots | Choose signals per threat model; combine with post-auth budgets |
| "Queue when threshold reached" | Can create unbounded queues | Decide whether to reject or queue; if queuing, state capacity and wait bounds |
| "Fail open if counter store fails" | No resource upper bound during incidents | Define explicit fail-open scope or fallback budgets |
| "Token bucket prevents all overload" | Heavy requests and long tasks still consume resources | Combine concurrency, cost, timeout, and queue-bound limits |
| "429 means zero side effects" | Jobs may have been created prior to checking | Place admission decision before side effects and verify via real data |
| "System-wide limit" | State may live only per process | Specify coordination mechanism and overshoot bounds across replicas or regions |
| "Retries with idempotency key are always free" | Can be abused to drive unlimited lookup load | Separate new-job budgets from all-attempt limits |
| "Log everything for investigation" | Logs become a resource exhaustion point and leak sensitive data | Lock down fields, sampling, retention, and access permissions |

## 16. Practice exercise

Suppose you are designing an OTP-sending API for a multi-tenant application. Write a requirement set covering:

1. Resources to protect, actors, and at least two abuse patterns, including one using multiple IPs.
2. Budgets by recipient, caller, tenant, and whole system; explain why each tier is needed.
3. Normalization and protection of identifiers without revealing whether recipients exist.
4. Algorithm, illustrative parameters, and counting rules for failed send attempts or undetermined send outcomes.
5. Responses on budget exhaustion, behavior when the OTP provider fails, and protection against retries sending duplicates.
6. Three boundary tests, one concurrency test, one outage test, and evidence of no unintended messages.

Self-check your specification with this question: **Can an independent implementation team build the exact same behavior from this document, and can an independent test team decide pass or fail?** If keys, counting rules, windows, or failure behaviors still have to be guessed, the requirements need further clarification.
