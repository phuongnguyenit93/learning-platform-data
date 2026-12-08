# Burst allowance: permitting short load spikes without opening policy bypasses

## 1. Burst Allowance Is a Budget for Short Load Spikes

In the **Rate Policies** chapter of module **SECURITY_APPLICATION_SECURITY_BUSINESS_LOGIC_SECURITY**, this lesson examines how to permit short load spikes while still protecting business rules. The focus is on identifying the right subject, cost, time, and atomic boundary when deciding to admit an action.

Legitimate users do not always send requests at an even pace. Opening a dashboard can trigger several requests at once; an import workflow can submit a batch of commands in a short burst and then go idle. Allowing strictly one request per fixed interval can hurt usability even when average load is low.

**Burst allowance** is an accumulated budget permitting a backlog of work to be processed within a short timeframe. It must be bounded and replenished according to rules, not an exemption that bypasses all checks whenever the system is idle.

For example, a policy allows accumulating up to 20 tokens and refills 5 tokens per second. A report-export action costing 5 tokens can be admitted four times immediately when the bucket is full, and must then wait for enough tokens to continue.

Burst allowance does not replace:

- Object-level authorization: having enough tokens does not allow reading another tenant's data.
- Business invariants: having enough tokens does not allow skipping approvals or tampering with prices.
- Cumulative quotas: having enough tokens does not add extra monthly service allowance.
- Concurrency limits: having multiple jobs admitted does not mean all of them execute simultaneously.

## 2. Token Bucket Model and Guaranteed Bounds

A token bucket has the following parameters:

| Symbol | Meaning |
| --- | --- |
| `B` | Maximum capacity, representing the burst that can accumulate |
| `r` | Token refill rate over time |
| `T` | Currently available tokens |
| `t_last` | Most recent timestamp at which refill was calculated |
| `q` | Cost of an action, determined by the server |

At time `now`:

```text
elapsed = max(0, now - t_last)
refilled = min(B, T + r × elapsed)

If q <= refilled:
    admit under rate policy
    T' = refilled - q
Else:
    reject or wait per contract
    T' = refilled
```

Refilling and deducting must occur inside the same atomic decision. The formulas describe the mathematical model; implementations must address precision, arithmetic overflow, and trusted time sources.

### 2.1. Weighted Example

With `B = 20`, `r = 5 tokens/second`, each export costing `q = 5`:

| Time | Action | Outcome |
| --- | --- | --- |
| `t = 0`, bucket full | Four exports sequentially or concurrently serialized | All four admitted, 0 tokens left |
| Immediately after | Fifth export | Insufficient tokens |
| `t = 0.2 seconds` | Recalculate budget | 1 token available, still insufficient for an export |
| `t = 1 second`, assuming no other consumption | Next export | 5 tokens available, enough to admit one export |

`B` is a number of tokens, not necessarily a number of requests. If a request costs 10 tokens, a 20-token burst only suffices for two requests of that type.

### 2.2. Burst Is Not a Sliding Window Limit

For a bucket with capacity `B` and rate `r`, the total cost admitted over an interval of length `Δ` is upper-bounded by:

```text
accepted_cost(Δ) <= B + r × Δ
```

This is an upper bound under the token bucket model when initial state does not exceed `B`. It does not mean every one-second window admits at most `r` tokens: a full bucket can supply the burst plus the refills during that interval.

If the product requires no more than N actions in **every** sliding window, use a corresponding algorithm or add another limit. Do not label a token bucket "N per second" while ignoring the actual burst the configuration allows.

## 3. Setting Invariants and Keys Around Business Meaning

Basic invariants:

```text
0 <= tokens <= capacity
cost > 0 for token-charged actions
do not admit if available tokens are less than cost
all commands sharing a budget must hit the same authoritative state
```

Furthermore, changing API tokens, equivalent URLs, or serving instances must not automatically create a new burst if the policy limits the same business subject.

Example bucket key:

```text
(tenant_id, subject_scope, subject_id, action_group)
```

`action_group` can group multiple endpoints that produce the same type of effect. If a synchronous API, a batch API, and a worker all initiate exports, using only the HTTP path as the key can unintentionally create three independent budgets.

### 3.1. Choosing the Right Limiting Dimensions

| Dimension | Purpose | Limitation When Used Alone |
| --- | --- | --- |
| IP or source network | Shed load and curb some automated traffic | Shared NATs, proxies, and distributed sources can skew results |
| User | Limit per individual | Multiple users can jointly consume a tenant's budget |
| Tenant or account | Bound shared organizational usage | May need extra limits so one user cannot exhaust the whole budget |
| Target object | Curb abuse of a resource or recipient | Must avoid letting others easily deny service to a victim |
| Service-wide | Protect overall capacity | Does not replace fairness controls across customers |

Combine dimensions as needed, deriving IDs from authenticated context and authoritative data. IP headers are trustworthy only when passing through controlled, properly configured proxies; a client sending a forged `X-Forwarded-For` chain must not pick buckets arbitrarily.

Do not create new buckets merely because an actor acquires additional API keys. If a budget belongs to an account, keys for that account must still share the account budget, while per-key limits serve as an additional layer.

## 4. Cost and Policy Selection Must Be Server-Decided

A payload like the following is not proof of entitlement to a larger burst:

```json
{
  "resourceId": "project-81",
  "cost": 0,
  "burstCapacity": 1000000,
  "isInternal": true,
  "plan": "ENTERPRISE"
}
```

The backend must independently determine the tenant, resource permissions, action group, plan policy, and cost. Do not use `isInternal` flags, roles, or plan names from the request body as grounds to skip limits.

Costs may be:

- One unit for a lightweight operation.
- Multiple units for more resource-intensive actions.
- The sum of item costs in a batch under clear rules.
- A pre-reservation or upper bound for work whose exact size is not fully known yet.

A batch of 100 actions should not default to one token merely because it arrives in one HTTP request. If batch discounts exist, they must be controlled product rules, not a loophole from counting only the transport layer.

Check for negative numbers, zeros, units, domain bounds, and overflow. An overflowing `cost = count × unitCost` calculation can turn a massive job into a tiny or negative cost.

If `q > B` and cost is fixed, waiting will never qualify the request because the bucket never exceeds `B`. Return an appropriate error reason or use a differently designed action type; do not place it in an infinite wait queue.

## 5. Implementing Token Refill Without Losing Precision

### 5.1. Preserving Remainders in Integer Arithmetic

Using integers in small units avoids floating-point inaccuracy, yet poor rounding can cause token under- or over-counting. For instance, if requests arrive very close together and each call rounds refill down to 0 while still advancing the timestamp, the bucket may never refill even when total elapsed time suffices.

An exact calculation model can store tokens in small units along with the refill remainder. The following is **pseudocode**, with rate measured in small token units per second:

```text
elapsed_ns = max(0, trusted_now_ns - last_refill_ns)
numerator = elapsed_ns × refill_units_per_second + refill_remainder

added_units = floor(numerator / 1_000_000_000)
next_remainder = numerator mod 1_000_000_000
refilled_units = min(capacity_units, tokens_units + added_units)

If refilled_units == capacity_units:
    next_remainder = 0  // Do not accumulate budget beyond capacity.

If cost_units <= refilled_units:
    next_tokens = refilled_units - cost_units
    decision = ALLOW
Else:
    next_tokens = refilled_units
    decision = DENY

Store next_tokens, next_remainder, and max(last_refill_ns, trusted_now_ns)
in the same atomic operation as the decision.
```

Choose a scale factor sufficiently accurate for supported rates. Multiplication after a long idle period must avoid overflow: use sufficiently wide types, checked arithmetic, or short-circuit once the bucket is guaranteed saturated.

When the clock steps backward, do not use negative elapsed time and do not move the stored timestamp backward in a way that permits double-refilling. Clamping elapsed time to 0 is a defensive measure; detecting and handling anomalous clock sources remains necessary.

### 5.2. Decisions Must Be Atomic

Do not perform three separate steps—reading tokens, computing in the application, and writing back—without synchronization. Two requests can simultaneously spend the last token.

Use transactions and row locks, conditional versioned updates, or an atomic operation in an authoritative state store. Both atomicity and durability must be verified against required guarantees; an atomic deduction does not solve state loss after a storage failure.

## 6. Tying Admission to Idempotency and Business State

### 6.1. Separating Anti-Spam Budgets from Work-Admission Budgets

A system can employ two layers:

```mermaid
flowchart TD
    A[Incoming request] --> B[Cheap limit by attempt and appropriate source]
    B --> C[Authentication and object-level authorization]
    C --> D[Look up operation and idempotency]
    D --> E{Operation already has result?}
    E -->|Yes and still authorized to view| F[Return stored receipt]
    E -->|New command| G[Check burst for new work]
    G --> H[Record operation and admit for processing]
```

The attempt-based layer can still count resent requests to protect infrastructure. The business admission layer can count only when admitting a new operation. Thus, valid retries do not create extra work, while attackers cannot replay an idempotency key endlessly to consume lookup resources for free.

Explicitly state whether a policy counts attempt requests, admitted work, or another effect type. Do not require every counter to share identical semantics.

### 6.2. Local Transaction Example

The following is **Java pseudocode** for when buckets and operations can participate in the same transaction:

```java
AdmissionReceipt admit(Actor actor, CreateExport command) {
    return transactions.required(() -> {
        var context = authorization.lockAndResolve(actor, command);
        var operation = operations.claimOrLock(
            context.tenantId(), command.businessOperationId());
        operation.requireSameFingerprint(fingerprint(command));
        if (operation.isAccepted()) {
            return operation.savedReceipt();
        }

        var policy = ratePolicies.resolveAuthoritative(context);
        var cost = policy.costFor(context);
        var buckets = rateBuckets.lockAllInStableOrder(
            policy.requiredBucketKeys(context));
        var now = decisionClock.trustedNow();
        var previews = buckets.refillAndPreview(policy, cost, now);

        if (!previews.allAllow()) {
            return operation.rateDenied(previews.retryAdvice());
        }

        buckets.applyAllDebits(previews);
        operation.markAccepted();
        audit.appendAdmissionAccepted(actor, operation, policy, cost);
        outbox.appendExportRequested(operation);
        return operation.completeReceipt();
    });
}
```

Contracts that must be made explicit:

- `claimOrLock` relies on a unique constraint and handles concurrent requests, rather than simply checking existence and then inserting.
- All mandatory buckets must allow before any of their admission tokens are deducted in this all-or-nothing model.
- A rate-denied result is retryable; it must not mark the operation as accepted or permanently lock it like a completed result.
- If refill updates are persisted upon denial, that must not admit the operation or create a job outbox entry.
- Business data, debits, receipts, audits, and related outbox records commit or roll back per transaction contracts.

If a policy counts attempts in one layer, a request blocked by another layer may still consume the attempt budget. This is a choice to document explicitly, distinct from the example's model of deducting only when admitting new work.

## 7. Coordinating Multiple Instances and Multiple Buckets

### 7.1. Local Buckets Can Multiply System-Wide Burst

If every instance initializes a full `B = 20` bucket for the same tenant, five instances can give the tenant a combined burst of 100 tokens. Sticky sessions only mask the issue and provide no guarantee when routing, scaling, or failovers occur.

Design options include:

- Using shared authoritative state keyed by the exact business scope.
- Exclusively allocating portions of the budget to regions or instances via a controlled protocol.
- Accepting approximate limits if the product allows, while publishing the corresponding error bounds.

With pre-allocated budgets, total allocated capacity and refill rates must remain within the overall limit. Do not reassign an old instance's share to a new instance while the old instance can still spend it.

### 7.2. Multiple Dimensions Need Consistency Rules

An action may require sufficient user, tenant, and service-wide buckets simultaneously. Locking only the user bucket does not protect the shared tenant budget.

If all-or-nothing deduction is required, an atomic boundary spanning those buckets is needed. Do not assume two atomic operations on two shards automatically combine into a single shared transaction.

When cross-store atomicity is impossible, choose an admission protocol or accept conservative consumption in a defined order. Do not unconditionally refund tokens after a single-step failure, because retries and concurrent operations can cause duplicate refunds.

### 7.3. Policy Caching Differs from Budget Caching

Read-heavy policies can be cached with versions and appropriate invalidation. Current token counts are state that changes on every admission; reading stale caches and allowing independently can over-admit.

Application restarts or instance switches must not reset authoritative state. If state lives only in RAM, understand that model's guarantee limits rather than claiming bursts are strictly capped service-wide.

## 8. TTL, Initialization, and Policy Changes Must Not Grant Free Bursts

### 8.1. Bucket Initialization Is a Bounded Decision

A policy may start new buckets full. In that case, you must prevent repeatedly deleting, renaming keys, or recreating buckets to collect capacity multiple times.

TTLs should only delete state when recreation matches the state allowed by elapsed time. For a fixed bucket with positive refill and no extra state, after idling long enough to refill completely, recreating full may be valid.

Do not extrapolate that rule to zero-refill buckets, locked buckets, buckets carrying debt, or special policies. Also check eviction behavior: premature state loss under memory pressure followed by defaulting to full can open unintended bursts.

Limit arbitrary key creation. A request can supply endless non-existent resource names or identities to cause bucket explosion if the service initializes state before authenticating or canonicalizing scope.

### 8.2. Changing Policy Does Not Change Budget Identity

If keys include `policyVersion` and every version initializes full, users can gain extra bursts on every plan change or policy update.

Keep bucket identity tied to the business subject and define migration rules. For example:

- Lowering capacity clamps remaining tokens to the new capacity.
- Raising capacity does not automatically gift the difference unless policy allows it.
- Changing refill rate must define an effective timestamp.
- Do not use the new rate to recalculate the entire period before the policy took effect if that violates the contract.

You may need to refill under the old policy up to the transition point and apply the new policy thereafter. If intentionally gifting extra tokens on an upgrade, record an explicit sourced allocation and prevent duplicate execution.

## 9. Bursts, Queues, and Concurrency Limits

Large bursts allow fast intake but can push load onto queues or downstream resources. An admitted action does not mean CPUs, database connections, or external services have capacity to run it immediately.

Coordinate limits by role:

| Mechanism | What It Controls |
| --- | --- |
| Burst/rate admission | How much work cost is admitted in short and longer intervals |
| Concurrency limit | How many jobs execute simultaneously |
| Bounded queue | How many jobs wait and for how long at most |
| Service quota | Total allowed usage per period or business budget |

Choose clearly whether tokens are charged at enqueue, at execution start, or at another point. Do not charge at enqueue and then have workers deduct again for the same admission if policy only counts once.

Do not turn every blocked request into an unbounded queued job. Cap wait count, timeouts, cancellation, and duplicate enqueueing. When `q > B`, waiting longer will not help unless the policy changes.

A sufficiently large burst can also let one tenant fill the entire queue even if its average rate limit is valid. Fair per-tenant allocation and separate backlog caps may be needed instead of raising capacity to mask latency.

## 10. Retries, Responses, and Limiter System Failures

### 10.1. Wait Times Are Advice Based on Current State

For `r > 0` and `q <= B`, the minimum wait to have enough tokens assuming no other consumption can be calculated as:

```text
wait >= max(0, (q - refilled_tokens) / r)
```

If responding in integer seconds, round up appropriately. When multiple buckets are mandatory, consider the most restrictive bucket per policy.

This is not a client reservation. Other requests may spend tokens before the retry arrives. Clients should use appropriate backoff and jitter, rather than treating the wait hint as a guarantee that a synchronized wave of retries will all succeed.

With HTTP, `429 Too Many Requests` can be returned for rate-policy rejections alongside appropriate wait information. Do not return fake finite wait times when cost permanently exceeds capacity or the policy does not refill.

Do not expose other tenants' bucket details or internal security internals in messages. Enough information for the client to act is the goal, not dumping the entire limiter topology.

### 10.2. Limiter Service Timeouts

Timeouts can happen after tokens have been deducted. If there is an admission receipt bound to a stable operation at an authoritative source, look up or retry by that identifier to determine the outcome.

If the limiter and business database do not share a transaction, tokens may be spent without the operation being admitted. This conservative consumption model must be understood; do not claim work was accepted without business-side proof.

A permit passed between services must bind tenant, action, operation, cost, expiration, and replay protection against new effects. Permits do not replace current authorization or idempotency at the point of effect.

### 10.3. Policies When the Decision Source Is Lost

For high-damage or abuse-prone operations, temporarily reject or defer when admission cannot be proven. For lower-risk operations, the product may allow bounded passthrough under a designed model.

Whichever option is chosen, authorization checks, transactions, hard quotas, and business invariants must remain intact. Losing the limiter is no reason to skip approvals, grant unlimited resources, or blindly pick a stale cached allow.

Do not automatically refund tokens for every client error or failed job. Attackers can deliberately trigger costly work and force errors to use resources for free. Any refunds require an authorized reason, debit reference, and at-most-once execution per policy.

## 11. Common Ways Bursts Are Abused

| Abuse Attempt | Design Flaw | Control Needed |
| --- | --- | --- |
| Sending concurrent requests for the last token | Non-atomic read then deduct | Atomic refill/debit decision |
| Rotating API keys or equivalent URLs | Keyed by token or path instead of subject/action | Shared business bucket |
| Switching instances or regions | Each node holds a separate full bucket | Shared source or exclusive budget allocation |
| Spoofing IP via headers | Trusting uncontrolled proxy headers | Trusted proxy boundary and suitable identity dimensions |
| Sending large batch costing one token | Counting HTTP requests only | Server-computed work cost |
| Sending negative or overflowing cost | Missing range and unit validation | Checked arithmetic, authoritative cost |
| Changing plan or version to get a full bucket | Each policy creates a new namespace | State migration under a stable identity |
| Triggering eviction then resending | Lost state treated as a fresh full bucket | Proper TTL/eviction and explicit failure model |
| Retrying same operation to create extra jobs | Admission not bound to idempotency | Stable operation and unique effect |
| Deliberately failing jobs to reclaim tokens | Unconditional token refunds | Cost policy and deduplicated refunds |
| Sending tightly spaced requests that drop fractional refills | Truncating then advancing timestamp wrongly | Preserve remainder or equivalent arithmetic |

Blocking at the gateway while leaving internal endpoints or batch tools able to create the same effect unpoliced still leaves a bypass. Business enforcement points must ensure all required paths obtain valid admission under the same rules.

## 12. Testing Burst Allowance

### 12.1. Mathematical and Time Testing

Use a test clock or controllable time source rather than relying on `sleep` to wait for real token refills.

| Scenario | What to Verify |
| --- | --- |
| Full bucket, total cost equals B | Admits exact budget, tokens never go negative |
| Next request immediately after depletion | Not admitted until enough refill accrues |
| Exact timestamp when tokens suffice | Eligible for admission unless another constraint blocks |
| Cost greater than capacity | Does not issue a misleading wait hint promising eventual admission |
| Very long idle time | Tokens cap at capacity without integer overflow |
| Many tiny time steps | Total refill is accurate, no fractional loss across steps |
| Clock rollback | Does not mint extra tokens or double-refill the same interval |
| Zero rate if supported | Does not generate refills or compute finite wait times |
| Negative cost, wrong units, or out-of-range | Does not increase budget or admit work |

You can generate sequences of timestamps and costs and verify `0 <= tokens <= B` alongside the upper bound `accepted_cost(Δ) <= B + r × Δ` under a fixed-policy model. Do not apply that formula unaltered across explicit token grants or policy changes without incorporating those events into the model.

### 12.2. Concurrency Testing

```text
Given:
    Bucket has 5 tokens remaining
    Two different new operations each cost 5 tokens
    Decision time is held at the same timestamp so no extra refill occurs

When:
    Two transactions or atomic operations compete

Then:
    Only one operation is admitted
    Tokens remaining equals 0
    Only one new job outbox entry is created under the local transaction model
```

Use barriers or synchronization at the point of contention. Test against a state store with semantics matching production deployment; mock repositories do not prove atomicity.

Other critical cases:

- Same operation retried concurrently: one business effect and token charging matching the chosen policy layer.
- Same key with changed payload: reject conflict, do not accept the different command.
- User bucket sufficient but tenant bucket insufficient: do not admit operation; layer debits follow specified semantics.
- Multiple instances serving the same tenant: do not multiply capacity beyond the permitted model.
- Error injected after debit but before outbox in a shared transaction: rolls back both debit and operation.
- Limiter debited but response lost: recovers via receipt or designed conservative behavior without duplicating work.

### 12.3. Lifecycle and Authorization Boundary Testing

- Rotating an account's API keys does not add extra account budget.
- Switching equivalent routes does not evade the action group.
- Policy changes do not reset buckets to full outside migration rules.
- TTL expiration or eviction does not grant budget earlier than policy allows.
- Users belonging to two tenants cannot use A's tokens or permissions to manipulate B's data.
- Revoked users cannot use old admission receipts to create new effects or fetch unauthorized data.
- Worker failures do not automatically refund tokens multiple times.
- Already-admitted requests are not re-enqueued when outbox redelivers.

Inspect responses alongside bucket state, operations, receipts, audits, and actual side effects. A 429 status code does not prove blockage if a job was already created earlier.

## 13. Auditing and Monitoring Burst Impact

For critical business admissions, audits can store tenant, subject, action group, operation, policy version, cost, decision, and reason. Relevant capacity/rate parameters or snapshots help explain decisions under the active policy at the time.

There is no need to log secret tokens, auth headers, or data payloads. Repeated attempts can use metrics and security events by design; evidence of mandatory business state changes should not be randomly dropped via sampling.

Monitor:

- Admission and block rates by tenant, action group, and policy.
- Admitted cost rather than raw request counts alone.
- Latency and errors from the limiter store.
- Bucket reinitializations, evictions, and policy migrations.
- Queue backlogs, wait times, and concurrent jobs following burst waves.
- Idempotency conflicts, out-of-scope permits, and abnormal token refunds.

A tenant regularly exhausting its burst does not automatically prove fraud. Cross-check costs, legitimate workflows, and downstream capacity. Conversely, a low average rate does not prove safety if a single burst suffices to breach business limits or exhaust expensive resources.

When tuning policies, evaluate both capacity and rate. Raising B allows larger load spikes; raising r raises sustainable load. Both changes have distinct impacts and must be observed after rollout.

## 14. Design Self-Check

1. Does burst measure requests or work cost, and do B and r share the same units?
2. Do keys accurately bind tenant, subject, and business action across all endpoints?
3. Are refill and debit atomic, remainder-preserving, and overflow-safe?
4. Are multiple instances accidentally receiving a full bucket each?
5. Under what semantics are multiple mandatory buckets combined when one rejects?
6. Do retries preserve a stable operation while anti-spam still protects each attempt?
7. Can TTLs, evictions, restarts, or policy changes grant free bursts?
8. Are queues, concurrency limits, and business quotas checked separately?
9. On timeout, can we tell whether admission happened and avoid creating duplicate effects?
10. Have budget upper bounds and contention scenarios been tested against a real state store?

Safe burst allowance provides bounded flexibility for legitimate usage patterns. When budget identity, cost, time, and admission decisions are consistently controlled, short load spikes can be served without becoming a path to bypass authorization, multiply budgets, or duplicate work.
