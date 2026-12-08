# Per account rate policy

## 1. What Does a Per Account Rate Policy Protect?

A **per account rate policy** is a policy that controls the admission rate of operations for an identified business account, rather than relying only on IP addresses, login sessions, or API keys.

For example, an organization account is permitted to request report exports at an average rate of 2 work units per second with a short burst of up to 10 units. Members, API keys, and integrated applications share that account's budget, unless the product explicitly defines separate sub-allocations.

In the **Rate Policies** chapter of module `SECURITY_APPLICATION_SECURITY_BUSINESS_LOGIC_SECURITY`, the goal is to protect business invariants against abuse such as splitting requests across multiple technical identities, calling APIs instead of the UI, using batches to disguise workload, sending duplicate requests, or bypassing controls via concurrency.

Rate limits restrict how fast impacts are created, but they do not prove each operation is valid. A request that tampers with prices or bypasses approval is still wrong even if sent only once per day. Therefore, rate policies must work together with object-level authorization, state machines, transactions, and idempotency.

After this lesson, you will be able to:

- Select the correct account and policy key from the authenticated context.
- Distinguish between rate, concurrency count, cumulative quota, and business cost.
- Design budgets with bursts, weights, and atomic updates.
- Handle multiple API keys, multiple instances, retries, and multiple limit tiers.
- Test policy bypass attempts via batching, time boundaries, and configuration changes.

## 2. "Account" Must Have Clear Business Meaning

### 2.1. Which Account Shares the Budget?

An account may be an individual account, a paid organization, or an integration principal. Do not assume an account is synonymous with a single logged-in user.

For example, organization A has three members and five API keys. If the policy promises 100 units/minute for the organization, giving each key its own 100 units creates five budgets instead of one.

| Entity | Role in the Policy |
|---|---|
| User | Acting principal, may belong to multiple accounts |
| Account or tenant | Subject sharing a budget per the product contract |
| API key | Authentication or delegation credential for an application |
| Session | Active session, not inherently a source of a new budget |
| IP | Network signal, may be shared across accounts or change per request |
| Target resource | Object requiring authorization checks, does not alone decide whose budget is charged |

Rotating an API key or logging in again must not refresh the account budget unless the policy allows it. Conversely, two independent tenants should not be merged merely because they traverse the same NAT.

### 2.2. Do Not Take the Account Directly from Client-Sent Fields

A request may contain `accountId`, a tenant in the URL, or an organization selection header. These are selections that must be verified against current identity and permissions, not proof that the caller is authorized to use that budget.

A reference policy key:

```text
(tenant_id, account_id, policy_group)
```

Components must be derived or cross-checked from a trusted context. Key encoding must avoid collisions between components; do not use ambiguous string concatenation and assume every tuple always maps to a distinct key.

Do not use `Idempotency-Key`, `User-Agent`, request ID, or an unverified account header as the budget identity. Callers can change them on every request.

### 2.3. Who Acts and Who Bears the Budget Can Differ

A support service may execute tasks on behalf of a customer. The system must record both the acting principal and the account charged under the policy, while verifying the corresponding delegation permissions.

Do not allow callers to arbitrarily pick a victim's account to drain its budget. If an operation genuinely charges the account owning a resource, verify the relationship and permissions before impacting that budget.

For unauthenticated endpoints like login, a caller-supplied username is not yet an authenticated account. Pre-authentication controls require separate policies combining multiple signals to avoid turning per-account limits into a way to lock others out of logging in.

## 3. Distinguishing Rate Limits from Other Constraints

| Mechanism | Question Answered | Example |
|---|---|---|
| Rate limit | How fast can operations be admitted? | Average 2 units/second, burst 10 |
| Concurrency limit | How many jobs are running right now? | Maximum 3 active jobs |
| Period quota | How much total can be used in a period? | 10,000 pages/month |
| Budget or credits | Is there enough balance to pay for the operation? | Each job requires 20 credits |
| Entitlement | Is the account licensed to use the feature? | Plan includes report exports |
| Object-level authorization | Is the caller allowed to act on this specific resource? | Allowed to export project P in tenant T |

A rate of 2 jobs/second does not guarantee only 2 jobs are running. If each job lasts several minutes, active concurrency can still grow large. Concurrency limits are needed if resources require that protection.

Similarly, slowing down the rate does not prevent an account from exceeding a monthly quota if cumulative usage is never checked. A complete policy may require all of the following conditions to hold:

```text
authenticated
AND authorized_for_object
AND entitled_for_feature
AND within_rate_policy
AND within_concurrency_policy
AND within_period_quota
AND business_state_allows_operation
```

Combining conditions requires clear semantics when a downstream condition rejects. Do not assume all counters share the same reservation, refund, or recording behavior.

## 4. Invariants of a Per-Account Policy

### 4.1. Identity and Scope

- Every key or session belonging to the same account must share the budget when the policy requires it.
- Do not consume another tenant's permissions or budget due to missing components in the key.
- Business-equivalent entry points must pass through the same policy group or equivalent coordination mechanism.
- Users cannot self-select plans, weights, burst levels, or exemptions from checks.
- Policy administration endpoints require separate authorization and approvals when needed.

### 4.2. Quantity and Time

- Admission decisions must deduct the exact weighted cost from the budget, not merely count HTTP requests.
- Concurrent requests must not consume the same available token simultaneously.
- Multiple instances must not multiply the account limit beyond the published model.
- Clocks, TTLs, and configuration changes must not regenerate tokens outside the rules.
- Rejected requests must not execute partial business work if the API promises atomic processing.

### 4.3. Retries and Business Validity

A retry may still consume an anti-spam budget based on call count, but must not create additional tasks or charge fees again for the same idempotent operation. Distinguish between the request traffic budget and the new work admission budget.

A successful operation does not become valid merely because it acquired a token. A rate token is not a pass to bypass approvals, object-level authorization, or the state machine.

## 5. Choosing a Rate Model Based on Product Semantics

### 5.1. Fixed Window

For example, limiting to 100 requests per calendar minute. This model is easy to understand, but an account can be admitted for 100 requests near the end of one minute and another 100 at the start of the next.

If 100 requests arrive at second 59.9 and 100 arrive at second 60.1, the total can be 200 within 0.2 seconds across the boundary. This does not violate fixed-window rules, but is unsuitable if the product intends "at most 100 in any 60-second interval".

### 5.2. Sliding Window

A sliding window examines activity over the most recent interval. Exact versus approximate storage carries different costs and error bounds; lock in the required accuracy before using results to promise a hard limit.

Do not call an approximate mechanism an absolute limit if the design can still overshoot at boundaries or due to delayed updates.

### 5.3. Token Bucket

A token bucket conveniently expresses both average rate and short bursts:

```text
B: maximum bucket capacity
r: token refill rate
T: currently available tokens
c: operation cost
```

For a valid elapsed interval `dt`:

```text
T_refilled = min(B, T + r × dt)

if T_refilled >= c:
    admit and store T_refilled - c
else:
    reject, do not execute new work
```

For example, `B = 10`, `r = 2 tokens/second`, each operation costs 1 token. An account can use 10 tokens immediately when full; once depleted, after 0.5 seconds 1 additional token can become available depending on time representation and chosen precision.

This model permits bursts and is not equivalent to "at most 2 requests in every second". Given preserved state and a constant rate, the amount admitted in an interval of length `t` is bounded by the starting amount plus refills, at most `B + r × t`.

### 5.4. When Tokens Are Consumed

The policy must state clearly what a token represents:

- Each API call, including requests rejected by business rules.
- Each opportunity to admit a new job.
- A single uniquely admitted amount of work.

Do not use the same counter while different layers interpret it with different meanings. Whether a failed request returns tokens must follow the contract; automatically refunding tokens on every error can create a loop that executes expensive work repeatedly without spending rate budget.

## 6. Weighted Costs and Batch Requests

### 6.1. One Request Is Not Necessarily One Unit

If a request generates 100 reports yet costs only one token like a single-report request, clients can use batches to multiply impact. Define policy units according to the cost or business meaning being controlled.

Example:

| Operation | Illustrative Cost |
|---|---:|
| Check status of one job | 1 unit in the read group |
| Generate one standard report | 1 unit in the report-creation group |
| Generate one heavy report | 5 units in the report-creation group |
| Batch of 8 standard reports | 8 units in the report-creation group |

The read group can have a separate budget from the creation group so status polling does not exhaust job-creation capacity. However, two endpoints that both create the same report type must not accidentally receive two independent budgets merely due to different URLs.

### 6.2. Server-Computed Costs

Clients may send the quantity to process, but the value must be checked for type, range, authorization, and batch limits. Weights come from server policy, never trusting caller-supplied fields like `cost: 0` or `priority: "INTERNAL"`.

Java example illustrating integer batch cost calculation:

```java
long costForBatch(long itemCount, long serverUnitCost) {
    if (itemCount < 1 || itemCount > 1_000) {
        throw new IllegalArgumentException("INVALID_BATCH_SIZE");
    }
    if (serverUnitCost < 1 || serverUnitCost > 1_000_000) {
        throw new IllegalStateException("INVALID_RATE_COST_POLICY");
    }
    return Math.multiplyExact(itemCount, serverUnitCost);
}
```

This function only illustrates range validation and arithmetic; it does not yet perform authorization, deduplication, or bucket updates. The limits are product examples, not universal constants for every system.

If cost is only known after execution, a conservative estimation mechanism, input limits, job splitting, or clear budget reservation model is needed. Charging one token upfront and then allowing unbounded work fails to protect the rate of impact.

### 6.3. Requests Larger Than Capacity

If `c > B`, the request can never be admitted simply by waiting for the bucket to fill. The API must return an appropriate error or support splitting per rules, rather than instructing infinite retries.

Splitting must not bypass total limits because all parts must still draw from the same account and work-group budget. For atomic batches, acquire enough tokens before starting; do not run half a batch and then fail for insufficient tokens if the contract disallows partial processing.

## 7. Atomic Bucket Updates

### 7.1. Race Conditions from Separate Read and Deduct

The bucket has 1 token left. Two requests both read 1 and both get admitted. Writing 0 twice does not mean only one request was authorized.

Similarly, an in-process mutex does not protect other instances. If each instance holds its own full bucket for the same account, the account can receive a total budget multiplied by the number of serving instances.

### 7.2. One Atomic Decision for Refill and Debit

Reference pseudocode:

```text
atomic decision for the rate key:
  load trusted policy and bucket state
  obtain authoritative time for this bucket

  dt = max(0, now - last_refill_at)
  refilled = min(capacity, tokens + refill_rate * dt)
  next_refill_at = max(last_refill_at, now)

  if cost > capacity:
      reject request that cannot fit this policy
  else if refilled >= cost:
      store tokens = refilled - cost
      store last_refill_at = next_refill_at
      return ALLOW
  else:
      store refill progress consistently
      return DENY with appropriate retry guidance
```

This is pseudocode, not an implementation for a specific database engine. Atomicity may reside in a transaction, conditional update, or a permitting service offering the same guarantee. Verify actual coordination capabilities on the chosen state store.

In the example, requests rejected due to insufficient tokens do not deduct extra tokens from the work bucket, though they may still count against a separate call-count budget. Storing refill progress upon rejection must not generate tokens outside the formula.

### 7.3. Clocks and Precision

Do not use client-supplied timestamps for refilling. Within a single process, monotonic time can be used; for shared state, an authoritative time source and skew-handling rules matching the scope of guarantees are needed.

If the clock moves backward, do not allow negative `dt` and do not move the refill timestamp backward so the same interval gets credited again later. If the clock jumps forward, erroneous refill can still fill the bucket early; clamping negative values alone does not solve all clock issues.

Fractional tokens can be represented using fixed small integer units or an appropriately exact numeric type. Avoid accumulated rounding errors, multiplication overflow, and lost fractional refills due to unintended truncation. Once precision is chosen, use it consistently across storage, decisions, and testing.

### 7.4. TTL Must Not Reset Budgets Early

Deleting bucket state typically causes the next access to reinitialize with full tokens. If state is deleted before the bucket would naturally have refilled completely, TTL becomes a shortcut for extra bursts.

For a token bucket with `r > 0`, garbage-collecting an inactive bucket must consider enough time for full recovery plus relevant policy conditions. When `r = 0`, expiration rules for refilling buckets cannot be arbitrarily applied.

Do not let users change keys, switch endpoints, or trigger reset mechanisms to wipe state that is restricting them. Configuration changes must also handle existing state intentionally.

## 8. Coordinating Multiple Policy Layers

### 8.1. Account, User, and System Can All Have Limits

An operation may simultaneously be subject to:

```text
account limit for the report-creation group
AND per-user limit within the account so one member does not monopolize the budget
AND shared system resource limit
```

These layers serve different purposes. Per-user limits alone do not protect the overall account total, because an account can add more users. Account limits alone also do not guarantee fairness among members inside.

If the product allocates sub-budgets to specific apps or teams, allocation rules and a total cap are needed. Do not automatically create new allocations when users generate additional API keys.

### 8.2. Avoid Deducting One Layer and Neglecting It When a Later Layer Rejects

Suppose the account has 7 tokens left, the system budget has 5, and a request needs 6. The request cannot be admitted under both conditions.

If the contract requires work buckets to be deducted only when all rate conditions pass together, an atomic multi-bucket decision or equivalent coordination protocol is required. Deducting the account first and then rejecting at the system budget violates that contract.

A simpler approach is to specify explicitly that one layer counts every incoming attempt while another controls new work. In that case, consuming the first layer's budget despite a later rejection can align with policy. What matters is explicit semantics, not letting middleware order decide accidentally.

Do not refund tokens arbitrarily by plain addition lacking an operation ID and limits. Retried refunds or interleaved refills can create extra tokens. If using a reserve–commit–release scheme, design its lifecycle and deduplication separately; it is more complex than decrementing a counter.

### 8.3. Queues Do Not Replace Execution Rate Controls

An API rate limit can control job admission speed. When workers stop and then resume, a backlogged queue can drain very quickly, creating a burst against downstream providers or databases.

If execution rate needs limiting, dispatchers or workers also need corresponding policies per account and resource. Jobs must carry a verified account identifier rather than letting consumers read an unverified account from the payload.

Distinguish between admission and execution budgets. Do not accidentally take a token twice for the same semantic action simply because both the request handler and worker run through a function with the same name.

## 9. Rate Policies and Idempotency

### 9.1. Two Budgets May Need Two Counting Rules

A design often needs to separate:

- **Call-attempt budget:** limits traffic, including retries or repeated lookups.
- **New-work admission budget:** applies per admitted operation, not repeated when returning an existing result.

If retries are completely exempt from traffic control, callers can replay the same key continuously to drive lookup load. If every retry creates a new job or deducts new credits, the system violates idempotency.

### 9.2. Processing Order Must Be Intentional

Reference flow for a job-creation endpoint:

```text
authenticate and resolve trusted account
apply attempt-rate policy for incoming calls
validate request and verify object permission
resolve scoped idempotency key and fingerprint

if operation already exists:
    return authorized stored result or in-progress reference
else:
    acquire unique ownership for the new operation
    enforce work-admission rate policy
    verify quota, entitlement and business state
    create the job once
    persist result and dispatch intent
```

This is a logical flow; it does not automatically make all steps atomic. Claiming key ownership, admission, and job creation must use a storage protocol matching the promised semantics.

If the rate limiter lives outside the business database, acquiring a token and then failing job creation can lose an admission slot. This may be acceptable if tokens count processing opportunities, but it must not be described as "only counting successful jobs" without a mechanism to guarantee that.

To commit counters and jobs together in a single data store, an appropriate transaction can be used. When split across separate stores, a coordination and recovery protocol is needed; do not assume one application transaction spans everything.

### 9.3. Keys Do Not Replace Business Identity

Idempotency keys must be scoped, such as by tenant, authenticated principal, and operation type. Same key with different content must be handled as a conflict per the API contract.

Callers may use multiple keys for the same business event. When the product allows only one effect for that event, server-controlled locks or constraints per event are also required.

Conversely, two jobs with identical content are not necessarily duplicates. Do not use payload hashes as a global ban rule if users are allowed to make two independent requests. Rate limits control the pace of two valid requests; idempotency protects one operation from executing repeatedly on retries.

### 9.4. Errors and Retries Must Not Become Free Paths

An operation can consume CPU or make external calls before failing. If every error refunds all tokens, callers can repeat expensive failing inputs to consume resources indefinitely.

Choose token consumption conditions based on budget type, combined with early input validation and dedicated limits for error flows where needed. Do not automatically refund credits, reset quotas, or skip permission checks just because a rate limiter recently rejected a retry.

## 10. Responses When Exceeding Policy

### 10.1. Return Clear Results and Do Not Run New Business Work

An illustrative response when an account temporarily lacks tokens:

```http
HTTP/1.1 429 Too Many Requests
Retry-After: 2
Cache-Control: no-store
Content-Type: application/json

{
  "code": "ACCOUNT_RATE_LIMITED",
  "policyGroup": "REPORT_CREATE",
  "retryAfterSeconds": 2
}
```

The response should not contain API keys, other account identifiers, or unnecessary internal details. Access to policy details must also match the caller's scope.

For a token bucket with a positive refill rate and a request that fits the bucket, a wait estimate can be based on:

```text
wait = ceil((cost - available_tokens) / refill_rate)
```

The estimate must use the same units and precision as the decision calculation. It does not reserve a slot for the client: other requests may consume tokens before the client retries. If multiple policies apply together, retry guidance must consider all relevant conditions, not just one convenient bucket.

### 10.2. Distinguish Insufficient Tokens from Other Situations

Do not report "wait 2 seconds" for a request whose cost exceeds capacity and can never qualify. Do not use rate limiting to mask an authorization error or an invalid business state.

If the rate limit state store is unreachable, that does not prove the account exceeded its rate either. The system needs error codes and behavior aligned with its defined availability policy, while preventing infrastructure failures from expanding access beyond commitments.

### 10.3. Bounded Client Retries

Clients should respect wait guidance, use bounded backoff, and add jitter so clients do not all retry at the same instant. The same operation should keep the appropriate idempotency key across retries.

The server must still re-check every time. A client-sent header claiming "waited long enough" does not bypass the bucket. Proper client behavior helps reduce load; it is not a security boundary.

## 11. Multiple Instances, Multiple Regions, and Configuration Changes

### 11.1. One Account Must Not Have a Full Budget at Every Instance

If four instances each give an account a burst of 10 independently, the account can receive a total burst of 40 when requests distribute across all four. Sticky sessions are also not a durable guarantee under instance changes, failures, or multiple entry paths.

Implementation options include a shared state store with atomic operations, an authoritative admission service, or hard budget partitioning per region. Each approach needs clear rules for lost connectivity or state migration.

For example, statically splitting a bucket with `B = 20`, `r = 4 tokens/second` into two regions at `B = 10`, `r = 2` each can protect the total limit under the model's assumptions and partition state. In exchange, one region can run out of tokens while the other still has some, reducing budget utilization.

Rebalancing budget shares must preserve authorized tokens and rates. Do not reallocate a region's entire share merely due to lost contact while that region can still admit requests. Leases or generations only work if enforcement points actually stop using expired authorizations.

### 11.2. Post-Hoc Synchronization May Not Protect Hard Limits

If each region admits locally and sums counters afterward, the system can detect overruns but cannot prevent requests already accepted.

An approximate policy may suit some load-shedding goals, but the possible overshoot bounds must be known. Do not describe an approximate mechanism as an exact guarantee for business flows requiring hard caps.

If the rate limit store fails and each instance falls back to a full local bucket, the total budget can be multiplied. Choose to reject, defer, or use a bounded fallback allocation per product goals; do not let fallbacks silently establish a larger limit.

### 11.3. Changing Plans or Versions Must Not Reset Buckets

If the state storage key includes `policy_version` and every deployment creates a new full-token key, accounts will receive unintended bursts whenever configuration changes.

Keep the policy group identity stable and store the applied version inside state, or use another migration procedure that preserves budget balance. Intentionally granting a fresh burst must be a justified policy decision, not a side effect of renaming keys.

When lowering capacity, define how remaining tokens are capped. When changing the refill rate, do not apply the new rate retroactively to the entire elapsed period if that violates policy; calculate the intervals before and after the effective timestamp appropriately.

Configuration changes require separate authorization, scope checks, and audit history. Do not let users self-declare a higher plan or send a bypass flag. Configuration consumers must also prevent older version events from overwriting newer configurations.

## 12. Auditing and Observing Abuse Behavior

A significant rate limit decision should be traceable to account, tenant, policy group, applied version, cost, outcome, and related operation when applicable. There is no need to log authentication tokens or sensitive payloads to investigate rates.

Useful signals include:

- One account rotating multiple API keys or sessions to increase total throughput.
- Multiple equivalent endpoints unexpectedly receiving independent budgets.
- Batches growing sharply while admission cost remains flat.
- Total admissions scaling up with the number of serving instances or regions.
- Many retries with the same key generating load despite not creating new operations.
- Buckets reinitializing abnormally after TTL expiration, errors, or configuration changes.
- Rising lookup latency, unknown decisions, and fallback rates.
- Worker execution rates exceeding targets even while job admission rates stay low.

Reconciliation must distinguish observed requests, token acquisition attempts, unique operations, created jobs, and execution attempts. These quantities are not always equal; differences must be explainable by policy.

A rejected request must not leave behind jobs or new side effects violating the contract. Conversely, a lost response after an operation committed does not mean creating another job. Correlation IDs and idempotency history help distinguish the two cases.

When inspecting multi-source data, account for observation timestamps and lag. Do not conclude an overrun solely from two replicas read at skewed times, nor use lag as an excuse to ignore persistent discrepancies.

## 13. Logic Attack Test Scenarios

The following cases are test designs for this lesson, not run results on a specific system. Observe admission decisions, bucket state, operations, and business effects together.

| Scenario | How to Set Up | Guarantee to Verify |
|---|---|---|
| Swapping account in request | Send ID not belonging to caller's permissions | Does not use or drain the unauthorized target account's budget |
| Rotating API keys | Use multiple valid keys of the same account | Still shares the account budget per policy |
| Multiple users in org | Send concurrently from different members | Does not multiply the total account limit |
| Switching equivalent endpoints | Alternate between APIs that create the same report | Does not gain a new budget just for using a different path |
| Multi-item batch | Send 8 units when only 5 remain | Rejects whole batch if atomic contract; does not create partial work upfront |
| Tampering with weight | Send `cost: 0` or internal flags | Uses server cost and legitimate permissions |
| Cost exceeding capacity | Send `c > B` | Responds that it cannot fit policy, does not instruct infinite wait retries |
| Contending for last token | Two threads both need the final token | At most one admission succeeds |
| Multiple instances | Distribute same-account requests across nodes | Total budget matches model, not limit multiplied by node count |
| Window boundary | Send just before and after minute marks | Results match chosen model, without confusing fixed and rolling windows |
| Clock rollback or jump | Control test time source | Does not double-refill the same interval; handles skew per design |
| Premature TTL expiration | Lose state before bucket would naturally be full | Does not generate extra bursts outside rules |
| Lost-response retry | Commit job then drop response and resend key | Does not create a second job or charge twice |
| Continuous replay of same key | Send many retries of an old operation | Call-attempt budget still controls load |
| Multiple applicable buckets | Account has enough but another budget lacks | Does not create work; counter effects match chosen semantics |
| Rate limit store failure | Disconnect state store | Does not silently fall back to multiple full buckets outside policy |
| Config version change | Deploy new policy while bucket is depleted | Does not reset to full outside authorized decisions |
| Stale config replay | Deliver older version event after newer one | Does not downgrade protections with outdated configuration |
| Worker burst draining | Accumulate queue then spin up many workers | Execution rate policy holds if product requires it |

Concurrency tests need synchronization points so requests genuinely overlap at the decision. Refill and boundary tests should use controllable clocks rather than relying on `sleep` and hoping scheduling creates the exact condition.

For shared stores, integration tests against real atomic primitives are more valuable than mocks that always serialize calls. For multi-region setups, also test network partitions, budget transfers, restarts, and authorized-but-unknown outcomes.

## 14. Applied Exercise and Design Criteria

Account A has two API keys K1 and K2 sharing a token bucket:

```text
Group: REPORT_CREATE
Capacity B = 10 tokens
Refill r = 2 tokens/second
Standard report costs 1 token
Heavy report costs 5 tokens
Bucket starts full
```

Consider the scenarios:

1. At the exact same moment, K1 sends 7 standard reports and K2 sends 7 standard reports.
2. After the bucket is empty, no other requests arrive and time advances by exactly 0.5 seconds.
3. The bucket currently has 4 tokens; the client sends an atomic batch containing one heavy report.
4. A heavy report creation operation was admitted, but the response was lost; the client retries with the same key.
5. Operations adds an instance or updates the policy version while the bucket is empty.

In scenario 1, if all unit requests evaluate refill at the same timestamp with no additional tokens arriving during the test interval, total admitted requests do not exceed 10. How results split between K1 and K2 depends on arbitration order and fairness policy, but it must not be 7 plus 7.

In scenario 2, the bucket can recover 1 token per the defined model and precision. It must not grant another 10 merely because a new login session or API key appeared.

In scenario 3, the cost is 5, so the batch is not admitted yet. At 2 tokens/second, missing 1 token corresponds to a theoretical 0.5-second wait; returned guidance must round per protocol units and not promise a reservation.

In scenario 4, the operation must not execute a second time. The retry may still count against a call-attempt budget; returning the stored result is not a new heavy job that deducts the work budget again under a unique-operation counting model.

In scenario 5, instance count and version names do not create budgets. State must be shared or migrated according to the chosen rules.

A design can be evaluated through this chain of questions:

```text
Which account is authoritative and who may use its budget?
    -> Which keys, users, and entry points share the policy?
    -> Are we counting requests, admission opportunities, or unique jobs?
    -> What are the burst, refill, window, and weight models?
    -> Where are concurrent decisions arbitrated atomically?
    -> Under what semantics do retries and multiple limit layers interact?
    -> Can failures, TTLs, multiple regions, or config changes grant extra budget?
    -> What evidence links admission to business effects?
```

A per-account rate policy is effective when budgets track the true business subject and are enforced consistently across all impact-creating paths. Identity, cost, time, concurrency handling, and idempotency must all work together to protect that meaning.
