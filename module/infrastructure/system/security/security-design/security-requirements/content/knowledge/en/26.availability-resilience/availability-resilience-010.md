# Retry budget

## 1. From resilience to incident-amplification risk

In the **Availability and resilience** chapter, a retry budget is a cap limiting the additional work a system may generate through retries. The goal is enabling recovery from transient errors while protecting resources, dependent services, and serving capacity for other requests.

Retries can help a request get past a brief connection glitch. However, when a dependent service is overloaded, many clients retrying simultaneously can worsen the situation: new requests keep arriving, retries add load, latency rises, timeouts increase, and still more retries spawn. This is a feedback loop requiring control via measurable security requirements.

A requirement like "the system must auto-retry on errors" is insufficient. You must answer: where retries happen, for which errors, how many at most, sharing budgets with whom, within what time limit, and how they stop when budgets exhaust.

After this lesson, learners should be able to:

- Distinguish per-operation attempt limits from retry budgets for a traffic group.
- Choose verifiable quantities, scopes, and budget algorithms.
- Combine retry budgets with deadlines, backoff, idempotency, and resource limits.
- Link load-amplification risks to architectural requirements, logging, and test cases.

Thresholds and durations in this lesson are **examples for a hypothetical system**, and must be calibrated to load measurements, threat models, and service targets of the actual system.

## 2. Standardizing terminology and counting

A **logical operation** is work a caller wants completed, such as generating a report or fetching a balance. One operation can produce multiple **executions**, also called attempts.

Within a call to a dependent service:

- **Initial attempt:** the first call of the operation at the boundary under review.
- **Retry attempt:** an additional call re-executing the operation after an outcome or state permitted by retry policy.
- **Hedged attempt:** an additional call sent while a previous attempt still runs, hoping one copy finishes sooner.
- **Retry budget:** a shared cap on additional calls across a chosen scope.
- **Per-operation attempt limit:** maximum attempts for a single operation, including or excluding the initial attempt per contract; documentation must state explicitly.

For example, "max 3 attempts" is typically specified as 1 initial call plus at most 2 retries. Saying "retry 3 times" can mean 4 total attempts. Do not use these two phrasings interchangeably.

In this lesson, when budgeting, **additional calls** include both retries and hedging if present. This prevents implementations from switching to hedging to generate identical load while dodging retry counters.

Counting boundaries must be defined: this lesson examines application-level calls from service A to dependency B. Re-established TCP connections that have not issued an application call are not automatically counted as application retries; connection resources still require separate limits.

## 3. Why per-request retry limits are not enough

### 3.1. Many operations retrying together

Suppose 1,000 initial operations each allow 2 retries. If all fail, the dependency can receive:

```text
1,000 initial attempts + 2,000 retry attempts = 3,000 attempts
```

A cap of 2 retries/operation still lets total load triple. When a dependency already suffers degraded capacity, that extra load can prevent recovery.

A shared budget lets us state: "Although each operation may retry at most 2 times, the entire traffic group may generate only a bounded amount of retries." Both limits complement each other.

### 3.2. Multi-layer retries

Consider the chain:

```text
Client -> API -> Service -> Dependency
```

If three layers retry independently and each permits up to 3 attempts per call it manages, one root operation can generate up to:

```text
3 × 3 × 3 = 27 attempts reaching the bottom layer
```

This is the worst case when calls reach the bottom layer and outer layers still meet retry conditions. The number does not mean every operation generates 27 attempts, yet shows how local limits multiply.

Hidden retries in SDKs, proxies, service meshes, or message-reprocessing consumers must also be inventoried. Setting a budget at one layer does not automatically control extra sends spawned inside another layer.

### 3.3. Threat modeling perspective

Risks do not arise solely from buggy clients. An actor can intentionally issue expensive operations, trigger repeated failures, swap identities, or exploit uncontrolled retry paths to drive up costs.

| Risk | Impact | Control requirements to consider |
|---|---|---|
| Many callers retry concurrently | Increases load on weakened dependency | Shared budget, backoff, jitter, and concurrency limits |
| Nested retries across layers | Amplifies bottom-of-chain call counts | Lock down retry-owning layer; track cross-layer attempts |
| Timeouts after creating side effects | Duplicate orders, payments, or jobs | Idempotency, reconciliation, and retry-eligible error rules |
| Tenant A triggers heavy retries | Consumes Tenant B's recovery headroom | Per-tenant budgets plus shared dependency ceiling |
| Swapping keys or restarting to get fresh budget | Breaches designed load bounds | Stable keys, shared state, and startup rules |
| New requests used to mint more retry credits | Budget scales up with attack traffic | Admission control, rate limits, and credit-granting rules |

A retry budget does not cap initial request volume. If initial traffic already exceeds system capacity, separate intake controls remain necessary.

## 4. Selecting budget models and measurement formulas

### 4.1. Defining ratios explicitly

Over an observation interval, let:

- `O`: eligible initial attempts admitted at the chosen boundary.
- `R`: additional calls actually dispatched.
- `A = O + R`: total attempts within that scope.

If policy states "retries at most 10% of initial attempts," the ratio to measure is:

```text
retry_ratio = R / O, when O > 0
```

This differs from `R / A`. When `R = 0.1 × O`, retries over total attempts are roughly 9.09%. Documentation and dashboards must use the same denominator.

When `O = 0`, never divide by zero or default the ratio to 0. Display a missing-denominator state and report absolute retry counts separately. Burst budgets or leftover credits may still allow retries when no new initial attempts arrive.

### 4.2. Observation window models

A design may cap retries against initial attempts in a recent window. When choosing this, lock down:

- Fixed window vs. sliding window, duration, and boundary rules.
- Whether a minimum or burst budget exists for low-traffic periods.
- How percentages round to attempt counts.
- Whether failed initial attempts count or only successful ones.
- Handling when initial traffic drops sharply.

For example, "10 retries per fixed clock minute" can allow 10 retries at the end of one minute and 10 right at the start of the next. It does not mean at most 10 retries in any consecutive 60-second span.

If budgets accrue only from successful calls, prolonged dependency failures drain credits faster. If accruing from every admitted initial attempt, outage behavior differs. This choice must be specified rather than omitted.

### 4.3. Initial-attempt credit bucket model

This lesson uses the following illustrative model:

- Maximum bucket capacity is `Bmax` retry units.
- Initial balance is `B0`, where `0 <= B0 <= Bmax`.
- Each eligible initial attempt grants `β` credit units.
- Each additional call consumes 1 unit.
- Credits do not refill over time automatically.
- Balances cannot go negative; credits above `Bmax` are discarded.

Logical rules:

```text
eligible initial attempt:
    credits = min(Bmax, credits + β)

retry or hedged attempt:
    permitted only if credits >= 1
    credits = credits - 1
```

With atomic updates and no other credit sources, over interval `(t1, t2]`:

```text
R(t1, t2) <= credits(t1) + β × O(t1, t2)
         <= Bmax + β × O(t1, t2)
```

The burst term means ratios over short windows can exceed `β`. Therefore, do not describe this bucket as "every window has `retry_ratio <= β`."

Example: `Bmax = 20`, `B0 = 20`, `β = 0.1`. Once the bucket drains, 100 new initial attempts grant credits for at most 10 additional calls. From initialization, given 1,000 initial attempts, the upper bound is:

```text
R <= 20 + 0.1 × 1,000 = 120
A <= 1,000 + 120 = 1,120
```

This upper bound does not guarantee all 120 retries can fire: credits can spill when the bucket is full, or operations can be stopped by deadlines, attempt caps, or other resource limits.

This model also does not automatically smooth retries over time. If retries/second caps or smaller instantaneous bursts are needed, pair with rate limits or pacing mechanisms.

### 4.4. Unequal operation costs

Retrying a tiny lookup vs. retrying a massive report export can differ hundreds of times in cost. When needed, budget in work points rather than attempt counts.

Then formulas, credit grants, and metrics must share the same cost unit. Never mix `R` counted in requests with credits counted in CPU points while keeping a request-ratio formula. Costs must be determined or verified server-side, never trusting client-declared numbers directly.

## 5. Conditions permitting an attempt to retry

Having credits does not automatically allow repeating every operation. A retry may fire only when all of these hold simultaneously:

1. Prior outcome falls in the policy-permitted retry category.
2. Business semantics permit safe repetition or duplicate-effect prevention exists.
3. Operation has not been canceled and sufficient deadline remains.
4. Operation has not reached its own attempt cap.
5. Dependency is not blocked by health policies or circuit breakers.
6. Rate, concurrency, and retry-budget limits all permit.

### 5.1. Classifying errors and side effects

| Situation | How to evaluate |
|---|---|
| Connection dropped before sending app call | May retry if transport confirms state; still subject to connection limits and deadlines |
| Timeout after sending request | Business outcome may be undetermined; require idempotency or reconciliation |
| Transient dependency failure | Retry only if operation contract allows and resource conditions hold |
| Rate limited | Honor wait guidance; never use retries to bypass limits |
| Bad input data, missing permissions, or invalid credentials | Never blindly repeat the exact request |
| Caller canceled or deadline expired | Stop; spawn no more attempts |
| Dependency advises do-not-retry | Stop per contract; do not override solely because credits exist |

Do not decide retries purely from an HTTP status code while ignoring operation semantics. For example, losing a response after creating an order does not prove the order does not exist. Resending a non-idempotent creation can create duplicates.

Idempotency needs key scopes, binding to tenant and payload, validity windows, and concurrent-request handling. A client-sent idempotency key guarantees no safety unless the server enforces that contract.

### 5.2. Retry budgets and other resilience mechanisms

| Mechanism | Question it answers |
|---|---|
| Per-operation attempt limit | How many total times may one operation try? |
| Retry budget | How much extra retry work may the entire traffic group generate? |
| Backoff and jitter | Once eligible, when should the next attempt run? |
| Deadline | How much useful time remains for the whole operation? |
| Rate limit | How many requests or work units may enter over time? |
| Concurrency limit | How many attempts may hold resources simultaneously? |
| Circuit breaker | When a dependency appears broken, should normal calls continue? |
| Idempotency | Does repeating create unintended extra side effects? |

An exhausted retry budget does not necessarily reject initial attempts. Initial traffic remains governed by admission control, health policies, and remaining capacity. Separate rejection reasons so not every error gets blamed on "out of retries."

Circuit breaker recovery probes need dedicated budgets or rules counting against existing budgets. If exceptions exist, lock down rate bounds, concurrent probes, and authorized issuers. Never create an unbounded retry path labeled "health check" or "probe."

## 6. Choosing budget scopes and trusted principals

A budget key may contain:

```text
(policy_version, caller_service, dependency_group, operation_class, tenant_scope)
```

Each component requires a deterministic source and normalization rules. Never use arbitrary URLs, request IDs, or rapidly rotatable API keys to spin up fresh buckets for the same protected principal.

### 6.1. Splitting and combining budgets

- Per-dependency budgets stop dependency B failures from exhausting retry capacity for calling dependency C.
- Per-operation-class budgets separate flows with distinct costs and priorities.
- Per-tenant budgets prevent one tenant from consuming all retry capacity.
- Shared dependency budgets establish aggregate caps across multiple tenants or callers.

If both tenant and shared budgets are required, retries must satisfy both. Thousands of isolated tenant budgets do not replace an aggregate load cap.

Define fairness when competing for credits. A plain shared bucket can be drained by one caller as soon as credits arrive. If critical flows need minimum recovery capacity, specify allocation or priority rules rather than inferring them from a bucket's existence.

### 6.2. When does an initial attempt grant credits?

In the illustrative model, only initial attempts permitted by admission control and recorded at the outbound boundary toward the dependency qualify to grant credits. Recording must deduplicate each credit-grant event.

Do not grant credits for:

- Unauthenticated or unauthorized requests where flows require authentication/authorization.
- Requests rejected before admission to call the dependency.
- A retry re-labeling itself as "initial."
- The same event delivered repeatedly via network glitches or telemetry reprocessing.

Credits must be recorded at a trusted enforcement point, never inferred from an untrusted caller-supplied `isRetry=false` header. Valid new requests still grow credits; thus rate limits and initial-traffic intake policies are mandatory when load risks demand them.

If a design grants credits at completion rather than intake, rewrite formulas and test cases to match. Never mix the two counting points across dashboards and enforcers.

### 6.3. Retry-owning layer and fan-out

For a call path, explicitly designate which layer owns retries per error type. Auto-retries in SDKs or proxies must be disabled, capped, or integrated into the same observable permitting mechanism.

One root request can fan out into many distinct calls. Calls required for initial work are not all retries. Yet they still create load; model fan-out and initial-work budgets separately.

Conversely, retrying an entire parent operation can re-trigger every fan-out branch. Per-dependency caps do not automatically bound total attempts for one root request.

If propagating "remaining attempts" across layers, solve two issues:

1. Context needs integrity and verification at trust boundaries.
2. Two parallel branches must not each spend the entire remaining budget as if holding it exclusively.

Split budgets per branch or use shared permitting. Simply passing a header with an integer does not prevent spending the budget twice.

## 7. Backoff, deadlines, and the lifecycle of a retry

### 7.1. Wait at the right time, not just long enough

An example of exponential backoff with full jitter for the `k`-th retry, starting at `k = 1`:

```text
upper_bound(k) = min(backoff_cap, base_delay × 2^(k - 1))
jitter_delay(k) = random_uniform(0, upper_bound(k))
```

If the dependency publishes a minimum wait before retrying, scheduling must not fire earlier than that bound:

```text
delay = max(jitter_delay, remaining_minimum_wait_time)
```

This is a policy example, not a mandatory formula for every system. Lock down value bounds, handling of invalid wait directives, and behavior when wait times exceed deadlines.

Jitter reduces synchronized retry waves, yet sets no cap on total retries. Conversely, retry budgets do not stop all attempts from bunching up at the same instant.

### 7.2. Deadlines and per-attempt timeouts

Let `Dremaining` be the operation's remaining time. Before scheduling a retry, verify:

```text
Dremaining >= delay + minimum_useful_attempt_time + processing_margin
```

When actually dispatching the attempt, re-check the deadline and cancellation state. Attempt timeout must not exceed remaining deadline minus overhead needed to process outcomes.

Never cap only individual attempt timeouts while leaving total duration unbounded. A caller that has already lost interest while a service keeps retrying spawns orphan work and holds unnecessary resources.

### 7.3. Pseudocode for the decision point

```text
on_attempt_result(operation, result):
    if not retry_policy.allows(result, operation):
        return finish_without_retry(result)

    if operation.total_attempts >= max_total_attempts:
        return finish_with_reason("attempt_limit")

    delay = compute_backoff_jitter_and_server_minimum(result)

    if not fits_remaining_deadline(operation, delay):
        return finish_with_reason("deadline")

    schedule_after(delay):
        if operation.cancelled or not has_useful_time_left(operation):
            return finish_with_reason("cancelled_or_deadline")

        if not health_and_admission_allow(operation):
            return finish_with_reason("dependency_or_capacity")

        if not retry_budget.try_consume_atomically(scope, cost=1):
            return finish_with_reason("retry_budget_exhausted")

        dispatch_next_attempt_with_bounded_timeout(operation)
```

This pseudocode expresses logical order, not real concurrency design and error handling. One successful consumption must map to at most one dispatched attempt; never use the same permit for two send branches.

Checking the budget close to dispatch avoids holding credits idle during backoff. Never spawn unbounded waiting tasks, timers, or queues for scheduled retries; these resources also need caps and must be freed on cancellation.

In this example, if credit is consumed and then canceled before sending, credit is not refunded. This is a conservative choice: lower utilization, zero extra load. If a design supports refunds, refund at most once and only upon proving the attempt never fired.

When already sent and the response drops, do not auto-refund credits. Undetermined outcomes do not mean the dependency took no load.

## 8. Correctness in distributed systems and under faults

### 8.1. Credit grants and consumption must be atomic

If two replicas both read "1 credit left" and both send retries, the budget is breached. Reading, checking, and debiting must execute atomically across the committed budget scope.

Similarly, one initial-attempt event processed twice can grant double credits. Designs need event IDs, deduplication, or equivalent update boundaries.

Small integer units can represent fractional credits. For example, with `β = 0.1`, each initial attempt grants 1 micro-unit and each retry costs 10 micro-units. Specify rounding rules, numeric limits, and behavior when parameters change.

### 8.2. Local budgets vs. shared budgets

If each replica has `B0 = 20` and 10 replicas run, initial total credits can reach 200. Adding replicas or restarting can keep minting fresh credits if state lives only in per-process memory.

If requiring `B0 = 20` for an entire dependency group, that figure must be shared or sliced from a single common source. Never describe 20 credits/replica as 20 credits system-wide.

Implementation choices can include:

- Shared state store with atomic permitting operations.
- Slicing budgets to replicas from a pre-deducted total budget.
- Local budgets with a proven aggregate ceiling permitted by requirements.

When slicing budgets, lock down slice lifecycles, replica-loss handling, and safe reuse timing. Reclaiming credits while an old replica still holds spend rights can allow duplicate spending.

Slow aggregated metrics work for observation yet fail as accurate enforcers when requirements forbid overshoots. Distributed error margins, if allowed, need explicit bounds and applicability conditions.

### 8.3. Uncertain outcomes and failure modes

A caller can time out requesting credit after the store successfully deducted it. Under conservative models, callers send no retry if permits remain undetermined. Never re-request and send twice on two late responses.

If using permit IDs for reconciliation, specify expirations, consumption steps, and replay prevention. Without that, losing some credits better preserves load ceilings than guessing refunds.

Example failure policy for expensive dependencies:

> When budgets cannot be determined, dispatch no new retries. Initial attempts remain governed by admission control and active health policies. Running attempts keep defined timeouts and cancellation mechanics.

Another policy may use pre-allocated fallback budgets, yet must state aggregate ceilings and durations. Never silently switch to "each replica self-grants 20 extra retries" while claiming the system-wide bound holds.

### 8.4. State expiration, startup, and configuration changes

Buckets in this model do not time-refill. Yet leftover credits could linger indefinitely without expiration rules. Specify:

- How long state persists without traffic.
- Which balance initializes on reset and which events may initialize.
- Whether restarts, evictions, or policy-version swaps wipe or re-grant credits.
- When lowering `Bmax`, how balances clamp down.
- When changing `β`, from which point new parameters take effect.
- Who may alter configs, grant exceptions, and audit change trails.

If every reset re-grants `B0`, bound formulas must add reset-granted credits. To keep original bounds, prevent re-grants outside authorized initialization events.

## 9. Security requirement specification example: calling the report service

### 9.1. Context and risk

Service A calls dependency B to fetch report processing status. Read flows are confirmed by contract to cause no business side effects. Risk `R-RB-01` is that when B slows or fails, A spawns many extra attempts, hindering B's recovery and exhausting A's connection pool.

This example chooses one shared budget at the A-to-B boundary for the `report-status-read` operation group. Other auto-retries in SDKs or proxies along this path must be disabled or integrated into the same permitting mechanism.

### 9.2. Illustrative requirement set

| ID | Requirement |
|---|---|
| SEC-RB-01 | The budget for `report-status-read` applies collectively across all A replicas in deployment scope, with `Bmax = 20`, `B0 = 20`, `β = 0.1`. No time-based refill. |
| SEC-RB-02 | Only initial attempts admitted at the B-call boundary grant credits, at most once per eligible event. Retries, pre-boundary rejections, and replayed telemetry grant zero credits. |
| SEC-RB-03 | Every retry or hedged attempt consumes 1 credit prior to dispatch. Grant and debit operations preserve `R <= B0 + β × O` from initialization, absent authorized resets or extra credits. |
| SEC-RB-04 | Each operation executes at most 3 attempts: 1 initial plus up to 2 additional. Overall deadline is 1,500 ms; per-attempt timeout never exceeds 400 ms or remaining allowable time, whichever is smaller. |
| SEC-RB-05 | Retry only transient errors listed in the operation-group policy. Never retry when caller canceled, lacks permissions, sent bad input, or lacks at least 100 ms useful attempt time plus 20 ms result processing. |
| SEC-RB-06 | Use full jitter with 100 ms base delay and 500 ms cap. If B supplies valid minimum wait times, never send earlier; stop if it misses the deadline. |
| SEC-RB-07 | When credits exhaust or permits cannot be determined, dispatch no additional attempts. Return errors per API contract with distinguishable internal stop reasons. |
| SEC-RB-08 | Restarts or autoscaling do not re-grant `B0`; eviction or state loss never auto-creates a full bucket. Until trustworthy state recovers, halt new retries. |
| SEC-RB-09 | At the A-to-B boundary, combined initial and retry attempts face a cap of at most 50 concurrent running attempts. Retry permits grant no exemption from this or other rate limits. |
| SEC-RB-10 | Every dispatched attempt links to its logical operation and internal sequence number; observability separates initial, retry, hedging, and stop reasons. |
| SEC-RB-11 | Threshold edits, resets, or exceptions require authorization, recording actor, rationale, scope, timestamp, and expiration if any. Extra granted credits are tracked in bound checks. |

The "transient error list" in SEC-RB-05 must be concretized by design against B's contract—such as confirmed-state connection errors and retry-safe dependency failures. Never assume all timeouts or server error codes are safe for every operation type.

Because this example uses read operations, safety evaluation differs from report creation, money transfer, or OTP sends. When reusing this pattern, re-evaluate operation semantics and idempotency requirements.

### 9.3. Linking to architecture and risks

| Risk or objective | Requirements | Architectural decision to prove | Evidence |
|---|---|---|---|
| R-RB-01: Retries amplify outage load | SEC-RB-01, 02, 03 | Shared permiter, deduplicated credit grants | Actual dispatched attempts and credit history |
| One operation holds resources too long | SEC-RB-04, 05, 06 | Cross-call deadline propagation, bounded timeouts, timer cleanup | Per-operation timelines and cancel tests |
| Multiple replicas spend last credit concurrently | SEC-RB-03, 08 | Atomic updates, state surviving restarts | Contention and restart tests |
| Retries breach connection pool cap | SEC-RB-09 | Admission control across all attempts | Peak concurrency and block counts |
| Unable to investigate stop causes | SEC-RB-10 | Unified metrics, traces, and reason codes | Reconciling counters with dispatch events |
| Config resets break budget bounds | SEC-RB-08, 11 | Reset permissions and audits; bound formula includes added credits | Permission-edit tests and post-reset bound checks |

## 10. Test criteria and evidence

### 10.1. Verification matrix

| Test case | Setup and stimulus | Expected outcome |
|---|---|---|
| T01 — Bounded balance | Test permiter with 20 credits, zero extra grants; request 21 retry permits | Only 20 succeed; balance never negative |
| T02 — Credit grants | Starting at 0, record 100 eligible initial attempts then request permits | Grants 10 permits; zero time-based refill |
| T03 — Bucket cap | Balance at 20; record many more initial attempts | Balance never exceeds 20; zero off-bucket credit hoarding |
| T04 — Racing last credit | Only 1 credit remains; 50 callers across replicas concurrently request permit | At most 1 caller allowed to dispatch retry |
| T05 — Aggregate ceiling | From start, run 1,000 initial attempts and retryable failures on schedule, no resets | Actual dispatched retries never exceed 120, even if operations still have attempts left |
| T06 — Deduplicated grants | Send identical initial-attempt event repeatedly | Credits granted only once |
| T07 — No self-crediting | Dispatch retries and admission-rejected requests | These events grant zero credits |
| T08 — Deadlines | Backoff or B-dictated wait exceeds deadline | Zero retries outside useful time; clear stop reason |
| T09 — Per-op cap | Budget plentiful; B keeps returning retryable errors | Zero 4th attempts for the same operation |
| T10 — State loss | Restart replicas, add replicas, or make state store unreachable | Zero fresh startup credits; zero unpermitted retries dispatched |
| T11 — Cancellation | Cancel operation during backoff and right before dispatch | Timers cleaned; zero attempts fired once cancel observed pre-dispatch |
| T12 — Side effects | On an idempotent write flow, drop response post-dependency processing | Zero extra business outcomes outside idempotency contract |
| T13 — Hidden retries | Trace all egress points; inject errors in SDK or proxy | Every in-scope additional call has a permit; catches unbudgeted retry configs |
| T14 — Concurrency limit | Initial and retry operations arrive together at A-to-B boundary | Never exceed 50 active attempts |
| T15 — Counting bypass | Vary headers, request IDs, client keys, or equivalent endpoint names | Creates no out-of-scope budget; credits never grow from client-declared labels |

T01–T04 can unit-test the permiter directly with controlled state and clocks. Integration cases must reconcile permits with real send events, not merely how often a retry helper ran.

In T05, 120 is an upper bound rather than a required target count. If credits spill on a full bucket, or deadlines, attempt caps, and concurrency caps intervene first, actual counts can be lower.

T12 is a mandatory additional test when applying policies to write operations; it does not turn the prior status-read example into a write operation.

### 10.2. Failures at uncertainty points

Include fault scenarios targeting these intervals:

- Store deducted credit yet caller never received response.
- Caller received permit yet canceled before sending.
- Request sent yet response has not arrived.
- A credit-grant event replayed after reconnect.
- Old replica still runs while part of its budget gets reclaimed and given to another replica.
- Configuration changes between an initial attempt and its next retry.
- Backoffs for many operations expire almost simultaneously after an error wave.

To declare pass, record policy scope, replica counts, initial states, event schedules, and counting sources. Where error bounds are permitted, compare against approved error bounds. "Most retries were blocked" does not prove budget requirements.

Separately measure latency and resource costs when controls are active. A mathematically sound budget spawning millions of wait timers or hot state-store locks can still introduce availability risks.

## 11. Logging, metrics, and operational handling

Minimum metrics should distinguish:

```text
initial_attempts_admitted_total
additional_attempts_dispatched_total{kind=retry|hedge}
retry_budget_grants_total
retry_budget_denied_total
retry_credit_events_total
retry_budget_state_errors_total
retry_stop_total{reason}
attempts_in_flight
scheduled_retry_tasks
```

These are example metric names. Use only controlled value sets for labels like dependency group, operation class, and reason code. Never attach unbounded request IDs, user IDs, or tenant IDs to all metric labels.

Detailed data belongs in logs or traces with suitable access and retention policies:

- Internal request or operation reference.
- Dependency, policy ID, and version.
- Attempt type, sequence number, and retry reason.
- Wait time, remaining deadline, and applied timeout.
- Budget decision and stop reason.
- Attempt outcome, latency, and cancellation state.

Never log credentials, bearer tokens, OTPs, or sensitive payloads solely to prove retries. Log storms during outages can exhaust the exact resources under protection, so lock down sampling, aggregation, and log volume ceilings.

### 11.1. Reading numbers in the right scope

Dashboards must state clearly whether ratios are `R/O` or `R/(O+R)`, observation windows, and dependency scopes. With burst buckets, directly comparing short-window ratios against `β` can trigger false alarms.

Verification bounds over an interval must include starting balances:

```text
R_interval <= credits_at_interval_start + β × O_interval
```

If starting interval balance is unknown, `Bmax` serves as a conservative bound. Where resets, exception grants, or credit refunds exist, include those sources per policy.

Issued permits can exceed dispatched retries when callers cancel after consumption. Keep both figures separate to explain differences. Never treat successful retry counts as load-generating retry counts.

Canceling losing hedged attempts also does not prove the server halted all work. Dependency-observed load and resource hold times still need measurement.

### 11.2. Signals requiring action

- Retries rising alongside timeouts and dependency latency: check for load-amplification loops.
- Budgets exhausting frequently: check dependency faults, overly tight thresholds, misconfigured policies, or futile retries.
- Very low retry success rate: review retry-eligible error types and wait intervals.
- Dispatched retries exceeding issued permits: investigate hidden retries or observation-boundary bugs.
- Credits rising with zero eligible initial attempts: investigate resets, duplicate grants, or unstable identifiers.
- Pending task counts climbing despite low dispatched retries: check backoff queues and cancellation mechanics.

Never raise budgets solely to silence low-credit alerts. Check whether dependencies can handle extra load and which operations generate retries.

With asynchronous queues, message reprocessing requires a parallel model: redelivery caps, max work age, shared budgets, and dead-letter routing when unable to proceed. Manual replays or redeliveries must never turn old work into unbudgeted credit sources.

## 12. Common specification mistakes

| Phrasing or assumption | Consequence | How to fix |
|---|---|---|
| "Each request may retry 3 times" | Total attempts unclear; no group-wide ceiling | Specify total attempts and shared budgets |
| "Max 10% retries" | Denominator, window, and burst unclear | State formula, units, and initial state |
| "We have backoff so load is safe" | Retries can still be huge or synchronized | Combine budgets, jitter, and resource ceilings |
| "Timeout means unprocessed" | Creates duplicate side effects | Define unknown states, idempotency, and reconciliation |
| "Per-process budget is system-wide" | Totals grow with replicas and restarts | Match enforcement scope to commitments |
| "SDK auto-retries need no counting" | App budgets misrepresent true load | Bring all extra send points under policy |
| "Hedging isn't retrying so it's exempt" | Creates unbudgeted load path | Define additional-attempts group and bounded exceptions |
| "Refund credits on every failure" | Dependency took load yet budget never shrinks | Refund at most once only upon proof never sent |
| "Policy version bump creates full bucket" | Resets become off-formula credit mints | Define state migration and audit extra credits |
| "Credits left means must retry" | Retries past deadlines, caller cancels, or permanent errors | Check all necessary conditions simultaneously |

## 13. Practice exercise

You own a service sending report-creation requests to an asynchronous dependency. The dependency occasionally accepts jobs successfully yet responses drop. Write a specification covering:

1. Load-amplification risks and duplicate-job risks; list affected resources.
2. Boundaries of initial attempts, retries, redeliveries, and reconciliation actions.
3. Budget scope, formula, initial state, and credit-granting conditions.
4. Total attempts, deadlines, backoff, retry rules, and idempotency contract.
5. Behavior on budget exhaustion, state-store loss, restarts, or caller cancellation.
6. At least one concurrency test, one lost-response test, and one config-reset test.
7. Traceability chain from risks to requirements, architectural decisions, and test evidence.

Self-check: can an independent implementation team determine **when the next attempt may fire**, and can an independent test team prove **total extra load never exceeds committed bounds**? If counting rules, scopes, or credit sources must be guessed, requirements remain underspecified.
