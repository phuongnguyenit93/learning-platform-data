# Per tenant rate policy: protecting rate limits by tenant

## 1. Why Limit by Tenant?

In the **Rate Policies** chapter, a per tenant rate policy is a rule that controls the admission rate of work for each organization or customer space. The goal is to prevent one tenant from consuming more than its allowed share of resources, impacting other tenants, or abusing business workflows through individually valid requests.

A single user can own multiple API keys, run multiple clients, and send requests to multiple instances. If you only rate-limit per key or in each instance's local memory, a tenant's aggregate traffic can still far exceed product policy.

This lesson belongs to module `SECURITY_APPLICATION_SECURITY_BUSINESS_LOGIC_SECURITY`, focusing on protecting business invariants, object-level authorization, transactions, idempotency, and logic abuse testing. The rate thresholds in this lesson are design examples, not universal configuration recommendations for all systems.

After this lesson, you should be able to:

- Identify the tenant from verified context rather than trusting client-supplied parameters.
- Distinguish per-tenant rate limits from quotas and concurrency limits.
- Design limits shared across API keys, endpoints, and instances within the proper business scope.
- Understand consistency boundaries of distributed limiters, retries, and policy changes.
- Test bypassing limits by rotating technical identities, running in parallel, or switching call paths.

## 2. Clearly Define What Is Being Limited

A rate policy needs at least these components:

```text
Subject being limited: which tenant?
Action group: which type of work?
Cost unit: requests, processing points, or another unit?
Sustained rate: how many units are replenished per time interval?
Burst: how many units can be consumed at once?
Counting point: at admission, at execution start, or at another effect?
Sharing scope: instance, region, or system-wide?
```

For example, tenant A may use the `REPORT_QUERY` group at a sustained rate of 20 points per second and a maximum burst of 100 points. A simple query costs 1 point; a heavy query can cost more according to a server-defined cost model.

The following concepts address different problems:

| Mechanism | Question It Answers | Example |
| --- | --- | --- |
| Rate limit | Should more work be admitted at this pace? | 20 points per second, burst 100 |
| Quota | Is there remaining total budget in the period? | 100,000 exported rows per month |
| Concurrency limit | Are too many jobs currently running? | Maximum 3 running exports per tenant |
| Queue bound | Can more jobs be queued waiting? | Maximum 50 queued exports |
| Authorization | Is the tenant or caller permitted to do this? | Allowed to export reports for project P1 |

A tenant might stay under 20 points per second yet still accumulate thousands of long-running tasks. Conversely, allowing only three concurrent tasks does not prevent continuously creating and canceling them. Mechanisms must be combined according to the risks and resources being protected.

The limiter permitting a request does not mean the business operation is permitted. It only confirms one traffic-admission condition; object-level authorization, state, pricing, and other invariants still need to be checked.

## 3. Running Scenario

Suppose a report analytics service runs on three instances, serving tenants A and B. Tenant A has two users, five API keys, and one integration account.

| Attribute | Illustrative Policy |
| --- | --- |
| Business group | `REPORT_QUERY` |
| Tenant A rate | 20 points/second |
| Tenant A burst | 100 points |
| Simple query cost | 1 point |
| Sharing scope | All instances and API paths in the group |
| Admitted request rule | Consumes admission points; not auto-refunded merely if later processing fails |
| Secondary limits | May also apply per actor or key, but still subject to the tenant bucket |

Desired outcomes:

- Rotating API keys within tenant A does not create another full-capacity tenant bucket.
- Switching from instance 1 to instance 2 does not grant an independent 100-point burst.
- Calling a new endpoint version within the same business group does not yield a fresh budget.
- A client of A sending `X-Tenant-Id: B` cannot use or drain B's bucket without authorization in B.
- An error response or duplicate business request does not cause the system to automatically refund admission tokens so the client can retry endlessly.

The final counting rule here is a model choice. If the product wants a class of requests exempted or refunded, there must be an explicit, verifiable rule that does not open a path for repeated submissions to bypass limits.

## 4. The Rate-Limited Tenant Must Come from a Trusted Source

### 4.1. Headers or Parameters Are Only Context Selections

A request may contain `tenantId` in the URL, header, or body. That value only indicates which tenant the client wishes to act on. The server must verify identity, membership, API key binding, or delegation relationships before treating it as the authoritative tenant.

Example valid flow:

```text
Protect raw traffic at ingress
→ verify credential
→ verify selected tenant is within credential's scope
→ determine action group and cost on server
→ enforce tenant limit and other mandatory limits
→ check object authorization and execute business logic
```

The exact order of checks may be adjusted to reduce cost, but an unverified value must never select another tenant's bucket.

### 4.2. Do Not Let Callers Drain a Victim's Bucket

If the system deducts bucket B before checking whether the caller has permission in B, a user in tenant A can send floods of requests specifying B to throttle B.

Malformed or unauthenticated requests still need ingress abuse protection, such as limits by traffic source or known identity under appropriate trust assumptions. However, do not charge them to a victim tenant's business bucket merely because the victim's ID appears in the request.

If the system uses network addresses from a proxy for ingress protection, the trusted proxy chain must be defined. A client-supplied IP header does not automatically become an authoritative network identity. IP-based limits also do not replace tenant limits because many users can share a network or one tenant can have many traffic sources.

### 4.3. Integrations and Acting on Behalf of Others

An integration can act for multiple tenants. The system needs to know which tenant the request is executed for and which delegation permission authorizes it.

Two limit layers may apply:

```text
Integration application limit
AND limit of the tenant receiving the work
```

Do not default to the integration account's tenant for every task if the resources actually belong to different customers. Nor should an integration arbitrarily choose which tenant pays the cost without checking delegation.

For internal operations or support staff, any limiter bypass mechanism requires explicit permissions and scope. A header `internal=true` or knowing an internal URL is not grounds for exemption.

## 5. Bucket Keys and Sharing Scope

A bucket key may take the form:

```text
(namespace, canonical_tenant_id, business_action_group)
```

If the policy genuinely distinguishes regions or channels, that dimension can be added. However, adding a dimension to the key also splits the budget. You must prove this reflects product intent.

### 5.1. Dimensions That Should Not Accidentally Create New Budgets

Do not add the following values to the tenant bucket merely because they are handy in the request:

```text
api_key_id
user_id
instance_id
request_id
idempotency_key
full path containing resource IDs
policy_version used as a brand-new independent bucket
```

API key or user IDs can be used for secondary buckets. However, the shared tenant bucket must still exist if the policy limits the tenant total.

A path like `/reports/R1/query` must not automatically create a different bucket from `/reports/R2/query` when both fall under the same report-query limit. If every ID gets a new budget, abusers can cycle through resources to exceed the total.

### 5.2. Endpoints Must Map to Stable Business Groups

Call paths such as:

```text
GET /v1/reports/{id}/query
POST /v2/report-queries
POST /internal/query-proxy
```

can all consume `REPORT_QUERY` if they generate the same protected type of work. The group mapping must be owned by the server, not read from a client-chosen `rateGroup` field.

For batches, costs must reflect item count or processing load. A request containing 1,000 queries must not default to costing one query if the policy aims to limit actual work.

### 5.3. Keys Must Have a Canonical Representation

Use the canonical tenant identifier that has been looked up or verified. Do not let casing, aliases, or equivalent representations create multiple buckets for the same tenant.

When assembling keys, use a delimited format or unambiguous encoding. Do not concatenate arbitrary strings such that two distinct tuples can yield the same key. Limiting dimensions and cardinality also helps prevent clients from creating unbounded state in the limiter store.

## 6. Token Bucket for the Illustrative Policy

A token bucket has:

- `B`: maximum burst capacity.
- `r`: token replenishment rate per second.
- `T`: currently remaining tokens, between 0 and B.
- `c`: positive cost of the request.
- `last_refill`: timestamp used to update state.

For a valid elapsed time `dt`, state is updated as:

```text
T_refilled = min(B, T + r × dt)

If c <= T_refilled:
    allow
    T_new = T_refilled - c
Else:
    reject
    do not deduct cost for the rejected request
```

Reading state, calculating refill, checking, and deducting must be an atomic operation for a shared bucket.

The lesson model assumes `B > 0`, `r > 0`, and `c > 0`. Full blocking, exemption, or non-refilling policies need explicit separate states; do not use negative numbers or division by zero to implicitly represent them.

### 6.1. Small Example to Observe Contention

Using `B = 10`, `r = 2 tokens/second`, starting with 10 tokens:

| Time | Cost | Tokens Before Check After Refill | Result | Remaining Tokens |
| --- | ---: | ---: | --- | ---: |
| t = 0 | 7 | 10 | Allow | 3 |
| t = 0 | 5 | 3 | Reject | 3 |
| t = 1 second | 5 | 5 | Allow | 0 |
| t = 2 seconds | 1 | 2 | Allow | 1 |

The two requests at t = 0 must observe an atomic order. Both must not read 10 and both be admitted for a total cost of 12.

With fixed parameters and an appropriate time source, a token bucket bounds total admitted cost over an interval of length `dt` to no more than the maximum burst plus the refill amount `r × dt`. It permits bursting; it does not promise every one-second window admits the same number of requests.

### 6.2. Avoid Confusing with Fixed Window

A counter of 100 requests per calendar minute can admit 100 requests right before the minute boundary and 100 right after. That is a property of fixed windows, not automatically a programming bug.

If the product needs to limit bursts across boundaries, choose an appropriate algorithm and parameters. Do not describe a fixed-window counter as guaranteeing the same semantics as a token bucket or sliding window.

### 6.3. Time and Arithmetic Precision

Time used for refilling must come from an authoritative server mechanism, not client timestamps. For a shared state store, use a time source and skew-handling rules matching the scope of guarantees.

Do not move `last_refill` backward and grant the same elapsed interval again if the clock steps backward. If the clock jumps forward, the bucket can refill early in real time even though capped at B; therefore do not claim exact rate guarantees beyond the clock and architecture assumptions.

Scaled integer units for time and tokens can avoid cumulative rounding error. Validate value ranges, `r × dt` multiplication, addition, and rounding. A negative cost or arithmetic overflow must never turn into an operation that adds tokens.

## 7. Sharing Limits in a Multi-Instance System

### 7.1. Instance-Local Memory Does Not Create a Tenant Total Limit

If each instance initializes its own `B = 100`, `r = 20` bucket, three instances can admit a total burst of 300 and a sustained rate of 60 points/second for the same tenant. Correct configuration on each machine does not mean the aggregate policy is correct.

Several architectural options:

| Approach | What Must Be Proven |
| --- | --- |
| Shared state store with atomic operations | All instances use the same key and shared state with appropriate consistency |
| Dedicated admission service | Mandatory call path, identity controls, and clear failure policies |
| Single-owner routing per bucket | No two owners simultaneously hold authority during handoff or failure |
| Sub-budget allocation to nodes or regions | Sum of allocated shares does not exceed root budget and shares are not double-issued |

An atomic update command on a single node does not prove the whole system cannot exceed limits during failover, data loss, or split-brain processing. The guarantee scope must cover replication, recovery, and stale-state handling.

### 7.2. Regional Limits Need Clear Semantics

If each region is configured with the full 20 points/second, the global total will exceed 20 when a tenant uses multiple regions. A per-region policy can be acceptable, provided it is named and accounted for as such.

If the product needs a global total, use a single coordination point or sub-budget allocation. Pre-allocation reduces latency but must handle reallocation when an old node has not necessarily lost the ability to spend its quota.

A lease timing out on the coordinator does not prove the old node has stopped. If strict caps remain required, the enforcement mechanism must prevent concurrent use of old and new budgets or accept a bounded, explicitly calculated overshoot.

### 7.3. State Deletion Can Create Extra Bursts

If bucket state is deleted and recreated with full tokens, the tenant can receive an extra burst before refill time has passed.

For a fixed token bucket with `r > 0`, expiring state is token-safe only after an idle period long enough for the old bucket to have refilled to full under the same policy. A conservative bound is at least `B / r` since the last relevant update, with proper rounding and config-change handling.

This is not advice to use a single TTL for all policies. If parameters change, refill is disabled, or state is evicted unexpectedly, assumptions may break. A limiter store must not silently drop state and still be advertised as a strict global cap under all conditions.

## 8. Request Cost and Multiple Limit Layers

### 8.1. Server-Determined Costs

A model might assign costs as:

```text
Simple query: 1 point
Query with large aggregation groups: 5 points
Batch: calculated by admitted item count and processing tier
```

These are only examples. Costs must derive from server-normalized and server-bounded classification or inputs. Clients must not send `cost = 0`, `cost = -1`, or self-select a cheaper tier.

If using item counts as cost, validate how many items the batch actually contains, any sub-processing paths, and size caps. Simply reading a client-declared `itemCount` field creates a business logic vulnerability.

A request costing more than B will never fit that bucket no matter how long it waits. Reject that work shape, split it per an allowed contract, or route it to a separate flow; do not return a finite wait time and tell the client to retry forever.

### 8.2. Tenant, Actor, and Service-Wide Limits

A request may need to pass simultaneously:

```text
Appropriate ingress limit
AND service-wide or resource-pool limit
AND tenant limit
AND actor or API key limit if applicable
AND concurrency and queue limits if applicable
```

For example, 10 points/second per key does not replace a 20 points/second tenant bucket. Creating ten keys must not turn into 100 points/second if the product only grants 20 to the tenant.

A service-wide limit also does not guarantee fairness among tenants. Tenant A can consume nearly all shared capacity if per-tenant limits or fair scheduling are missing.

### 8.3. Multiple Buckets Are Not Implicitly Updated Atomically Together

If you deduct the service-wide bucket first and then the tenant bucket, the first bucket may already be debited when the second rejects. Such conservative consumption can be acceptable if defined and if it does not allow effects past limits.

If all-or-nothing deduction is required, atomic operations across the involved state or a suitably designed admission protocol are needed. Buckets in two independent stores do not automatically share a transaction.

Do not arbitrarily refund tokens to simulate rollback. A retried refund, or a refund occurring after state has already refilled and changed, can mint unintended budget. If a refund mechanism exists, it must bind to a specific admission, a finite amount, and an exactly-once terminal state.

## 9. Pseudocode for Atomic Admission

The snippet below describes a shared token bucket. It does not depend on a specific library or storage technology.

The function receives a verified tenant, action group, and cost determined by an authoritative server layer. Reading policy, handling version changes, and updating the bucket must reside within the limiter service's appropriate consistency domain.

```java
public AdmissionResult admit(TrustedAdmission request) {
    var key = BucketKey.of(
        request.namespace(),
        request.verifiedTenantId(),
        request.serverActionGroup()
    );

    return bucketStore.atomic(key, tx -> {
        var policy = tx.loadAuthoritativePolicy();
        var state = tx.loadOrInitializeUnderPolicy(policy);
        var now = tx.trustedTime();

        // If the policy changed, migrate state under controlled rules.
        // Do not create a fresh full bucket merely because version changed.
        state = policyMigration.applyIfNeeded(state, policy, now);
        state.refillBoundedUsingCheckedArithmetic(policy, now);

        long cost = request.validatedCostUnits();
        require(cost > 0, "INVALID_COST");

        if (cost > policy.capacityUnits()) {
            tx.save(state);
            return AdmissionResult.unsupportedCost(policy.version());
        }

        if (state.tokensUnits() < cost) {
            var estimate = retryEstimator.fromCurrentState(
                policy, state, cost
            );
            tx.save(state);
            return AdmissionResult.throttled(
                policy.version(), estimate
            );
        }

        state.consumeExact(cost);
        tx.save(state);

        return AdmissionResult.allowed(
            request.serverAdmissionId(),
            key,
            cost,
            policy.version(),
            state.version()
        );
    });
}
```

Assumptions that must be upheld in reality, not just written into method names:

- `atomic` genuinely serializes decisions on the shared bucket according to the chosen guarantee level.
- `TrustedAdmission` is not constructed directly by binding the request body. Tenant, group, and cost were verified by a server layer.
- `loadOrInitializeUnderPolicy` creates new state only under valid conditions. It does not let clients recreate buckets via self-chosen keys or versions.
- Time sources and refill math have rules for precision, overflow, and clock anomalies.
- Policy changes transition at an authoritative timestamp rather than applying new rates retroactively across old intervals unintentionally.
- Server-generated admission IDs represent a single entry into the system, bound to tenant, group, and cost. They are not reusable passes for multiple business requests.
- The code does not yet depict deduplication when the RPC to the limiter is retried. If needed, add idempotency receipts for the same admission as discussed next.

At the business layer, appropriate authorization and state checks remain necessary:

```text
Valid admission
→ check or use sufficiently fresh authorization results
→ find or create business intent by idempotency
→ transaction protecting invariants and effects
```

A standalone limiter cannot replace transactions protecting prices, balances, approval states, or exactly-once execution.

## 10. Retries, Idempotency, and Asynchronous Tasks

### 10.1. External Request Retries Differ from Limiter RPC Retries

In this lesson's model, each external request evaluated for admission is subject to the rate policy, even if it carries the same business idempotency key. Thus, resending an already-completed command does not open an unlimited access path.

Business idempotency prevents duplicate side effects, such as not exporting another file or placing another order. It does not exempt HTTP processing, authentication, or state lookup costs.

Conversely, middleware might call the limiter, lose the response, and automatically retry that same RPC. If the prior attempt already deducted tokens, another deduction can overcharge for the same system entry.

Two approaches suit different guarantee levels:

- Accept conservative behavior and do not proceed with business logic when admission status is unknown; do not refund tokens without justification.
- Use a stable `server_admission_id` for that exact entry and store result receipts via the limiter's deduplication mechanism.

If receipts are used, the same ID with a changed tenant, group, or cost must be rejected. Clients must not replay an old admission to authorize new entries. Receipts also need explicit expiration and post-expiration handling; expired deduplication data does not prove a late retry is safe.

### 10.2. Token Consumption Is Not Atomic with the Business Transaction

The limiter can allow a request and the business transaction can then roll back. Under an admission-counted model, the tokens remain spent. This is conservative consumption aligned with the stated counting point, not automatically a bug needing a refund.

If the product wants to charge only upon completion, that is a different model requiring dedicated reservation, settlement, or usage metering. Do not use free-form token refunds after every error as a fix, as abusers can repeatedly trigger costly failures without facing limits.

### 10.3. Queueing Does Not Mean Running Work Is Bounded

An endpoint might only admit 20 points/second yet still queue work faster than long-term processing capacity. Queue bounds and per-tenant concurrency limits are needed if those resources require protection.

Specify clearly whether rate policies apply at job intake, when workers start, or at both checkpoints with two distinct budgets. Do not accidentally charge the same business point twice merely because both the request handler and worker traverse the same middleware.

If a queue redelivers the same message, the worker must retain the same operation and enforce claim permissions. Redelivery must not create an independent job merely because it came from an internal source.

If a job makes multiple outbound calls to a provider, a separate outbound limiter tied to the tenant or account bearing the work may be needed. Inbound API limiters do not prove outbound call rates are controlled.

## 11. Policy Changes Must Not Become a Way to Reset Limits

### 11.1. Policy Sources Must Be Authoritative

Policies can derive from service plans, contracts, or admin overrides. The server needs clear precedence rules among base configuration, safety ceilings, and permitted exceptions.

Do not let clients pick `plan = enterprise`, send `rate = 100000`, or self-declare a config version to gain higher tiers. A UI flag is also not grounds to raise limits.

Overrides that raise limits require authorization, scope, reason, and expiration timestamps. Do not sum or pick the maximum across all configuration sources unless policy explicitly permits doing so.

### 11.2. Keep Buckets Stable When Versions Change

A dangerous pattern is:

```text
bucket_key = tenant_id + action_group + policy_version
```

Each new version can create a fresh full bucket. Repeatedly toggling configuration or changing plans can grant extra bursts.

Keep the version in state or metadata for policy transitions while keeping the business key stable. For example, at a confirmed change timestamp:

1. Refill under the old policy up to the change timestamp per chosen rules.
2. Transition to the new capacity with `tokens_new <= capacity_new`.
3. Do not automatically top up capacity increases unless policy explicitly grants additional burst.
4. Apply the new refill rate starting from the change timestamp.
5. Record the version and transition trail.

A simple choice for token count is `min(tokens_current, capacity_new)` after processing old refills. This is an illustrative state-transition policy; each system must choose and test its own semantics, especially when lowering rates, raising capacity, or operating across regions.

### 11.3. Bad Configuration Must Not Grant Unlimited Access

Validate domains for capacity, refill rate, max cost, TTL, and special states. If configuration is missing or unreadable, do not default to unlimited unless the product intentionally chose that behavior.

Instances holding stale policy caches can enforce different limits during rollouts. If strict transitions are required, the admission service must verify the current version or use an appropriate rollout protocol. Config TTLs only bound staleness; they do not synchronize changes simultaneously across all nodes.

## 12. Rejection Outcomes, Retry Times, and Infrastructure Errors

### 12.1. Return Semantically Accurate Results

When certain a request is constrained by a rate policy, the API can return status 429 with a product error code and retry guidance. Illustrative example:

```http
HTTP/1.1 429 Too Many Requests
Retry-After: 2
Content-Type: application/json

{
  "code": "TENANT_RATE_LIMITED",
  "requestId": "req_77",
  "retryAfterSeconds": 2
}
```

For a bucket with `r > 0` and cost not exceeding B, the missing-token wait at the current snapshot can be estimated as:

```text
wait ≈ (cost - tokens_available) / refill_rate
```

Round per the response contract and appropriate time units. This is an estimate assuming no further competing traffic, not a guarantee the request will succeed at that exact moment.

If blocked by multiple limits, the result must reflect all genuinely relevant conditions. If cost can never fit capacity, do not return a finite refill-based estimate as if waiting would suffice.

### 12.2. Do Not Pretend Quota Is Exhausted When the Limiter Is Unreachable

When the limiter store loses connectivity, the system cannot necessarily know the bucket is empty. Return an appropriate temporary service error, such as 503 in the illustrative contract, and record the infrastructure cause separately.

Failure policies must balance resource protection and availability by action type:

| Option | What It Protects |
| --- | --- |
| Reject when admission cannot be verified | Prevents admitting work beyond capacity or limit commitments |
| Use a pre-allocated fallback budget | Total fallback budget cannot be double-issued and has clear bounds |
| Accept bounded degraded throughput | Do not label it a strict global limit if nodes can admit independently |

A fallback giving every instance a full tenant limit can multiply the total by instance count. If accepting that trade-off, calculate and monitor the overshoot rather than letting it emerge as hidden error behavior.

### 12.3. Avoid Triggering Retry Storms

Clients should wait and spread retries according to the contract. Server-side, do not let workers or gateways rapidly loop when receiving rate-limited responses.

Status-check endpoints and error notifications also consume resources. A blocked business command must not spawn thousands of uncontrolled polls or an infinite retry queue.

## 13. Observability, Auditing, and Policy Governance

Monitor allows, rejections, infrastructure errors, admitted cost, limiter latency, and policy staleness along bounded dimensions. Do not use full URL paths or arbitrary client-supplied IDs as unbounded metric labels.

A useful decision record might include:

```text
request_id or server_admission_id
verified tenant
action_group and cost
policy_version
outcome: allow, throttled, unsupported_cost, or unavailable
bucket_version or appropriate checkpoint identifier
handling instance or region
timestamp and reason_code
```

Do not log raw access tokens or secret API keys in audit logs. If tracing keys, use an appropriate internal identifier.

Policies and exceptions require separate audits: who changed them, before/after values, effective time, and scope. Permission to view statistics does not grant permission to raise limits or create bypasses.

Per-tenant rate data can also reveal usage activity. Admin APIs, analytics pages, and response payloads must respect viewing permissions. Do not return another tenant's exact traffic merely because the caller guessed its ID.

Abuse signals include rotating multiple keys after throttling, switching endpoints for the same business action, tampering with declared tenants, abnormally costly batches, or traffic spikes timed with policy updates. Alerts aid investigation; buckets and authorization checks must still block directly at intake.

## 14. Testing Limit-Bypass Scenarios

| Scenario | Test Setup | Guarantee to Prove |
| --- | --- | --- |
| Multiple API keys | Same tenant rotates multiple keys | Total still shares the common tenant bucket |
| Multiple users | Different actors send for tenant A | Actor buckets do not replace A's total limit |
| Multiple instances | Call concurrently across instances | Does not multiply capacity or refill by instance count outside policy |
| Spoofed tenant | Client A sends unauthorized tenant B | Does not use or drain B's bucket |
| Tenant aliases | Use equivalent representations of one tenant | Resolves to same canonical ID and shared bucket |
| Switching endpoints | Call v1, v2, and proxy for same business action | Shares rate group if policy specifies so |
| Switching resources | Rotate through many report IDs | Does not automatically create a new budget per path |
| Large batch | One request contains many sub-items | Cost follows server rules, not just HTTP request count |
| Spoofed cost | Send cost 0, negative, or huge | Does not add tokens or overflow; uses valid cost only |
| Cost exceeding burst | Cost greater than capacity | Rejects with right category, no misleading finite wait hint |
| Bucket race | Two requests both read nearly empty tokens | Total admitted does not exceed atomic state allowance |
| Policy change | Bump version repeatedly or switch plans | Does not mint a new full bucket outside migration rules |
| Expired state TTL | Request arrives after state deleted | Does not grant burst earlier than refill semantics allow |
| Eviction or failover | Lose or restore old state | Behavior matches promised guarantees and chosen fallback |
| Limiter RPC timeout | Debit may have committed before response lost | Does not proceed unchecked or refund tokens without basis |
| Retry with same idempotency key | Replay an already-completed command | No extra business effect; repeat traffic still subject to rate per contract |
| Business error after admission | Trigger failure after admission | Does not auto-refund admission tokens to create a free loop |
| Clock jump or rollback | Simulate anomalous time source | Does not re-grant same refill interval or use client timestamps |
| Rapid queue growth | Many long jobs admitted | Queue and concurrency bounds hold if resources need protection |
| Multi-tenant integration | Integration account acts for A and B | Enforces proper delegation scope and charges the right work bucket |

### 14.1. Testing Algorithms with a Controllable Clock

Use a test time source to fix initial state, refill intervals, and admission order. There is no need to wait a real minute just to verify refill math.

With B = 10, r = 2, and two requests costing 7 and 5 at the same timestamp, only a valid total cost is admitted. One second later, the new state must reflect the actually admitted cost, not a stale prior read.

Test boundaries: 0 tokens, exact cost match, full capacity, very long idle times, oversized costs, and arithmetic near data-type limits. Testing algorithm logic in one process does not prove multi-instance guarantees; test the shared-state path separately.

### 14.2. Testing Concurrency and Multiple Instances

Use independent connections or processes with synchronization barriers so requests genuinely contend on the same bucket. Sum admitted cost across all instances and compare against the defined time, capacity, and refill model.

Simultaneously rotate API keys or endpoints while keeping the same tenant and business group. If total admitted increases with key or instance count, the key or sharing scope deviates from policy.

Do not use an assertion like "at most 20 requests in every second" to test a bucket allowing a burst of 100. Expectations must match the algorithm and cost model, otherwise tests can flag valid designed behavior as errors.

### 14.3. Testing Recovery and Configuration Changes

Drop connections after the limiter updates but before returning a response; update policies while few tokens remain; fail over bucket ownership; and leave one node on an old policy for a controlled interval.

Verify that fallbacks, admission receipts, and state transitions do not mint budget beyond the published scope. Document test limits if the architecture permits bounded overshoot during failures; never extrapolate absolute caps solely from normal-path runs.

## 15. Design Self-Assessment

1. Where is the tenant used for rate calculation verified, and can invalid requests drain a victim's bucket?
2. Which bucket enforces the aggregate limit when a tenant has many keys, actors, endpoints, and instances?
3. What work does cost reflect, and can clients alter it via self-declared parameters?
4. How does the algorithm permit bursts and refills, and does that match the product contract?
5. What consistency level does shared state hold during failover or across multiple regions?
6. How are limiter RPC retries, HTTP retries, and business idempotency distinguished?
7. Can policy changes, state deletion, or TTL expiration accidentally grant a fresh full bucket?
8. When the limiter fails, does the system block, use a fallback budget, or accept a specific bounded overshoot?

A secure per-tenant rate policy ties traffic to the verified tenant and the same business budget across all relevant processing paths. Canonical keys, atomic updates, clear cost models, and bounded recovery policies prevent rotating technical identities or exploiting system errors to exceed allowed resource shares.
