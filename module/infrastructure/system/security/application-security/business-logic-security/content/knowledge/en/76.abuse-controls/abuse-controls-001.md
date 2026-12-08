# Feature abuse threshold

## Lesson objectives

In the **Abuse Controls** chapter, a feature abuse threshold is a threshold used to detect and control the exploitation of a feature beyond an acceptable level of usage. The focus is on business impact: a user can send syntactically valid requests with a valid login session and still use the feature to drain budget, harass recipients, or consume another user's resources.

This lesson falls within business logic security: thresholds must work together with business invariants, state machines, object-level authorization, transactions, and idempotency. A well-configured threshold still fails to protect the system if a user can change an object ID to bypass authorization, skip an approval step, or send multiple concurrent requests before the counter is updated.

After this lesson, you will be able to:

- Identify what a feature needs to measure, on which subject, and over what time window.
- Distinguish feature abuse thresholds from product quotas, mandatory business rules, and HTTP rate limits.
- Design quota checking and consumption safely in the presence of retries, asynchronous processing, and concurrent requests.
- Choose appropriate responses, measure impact on legitimate users, and test threshold bypass techniques.

## 1. When valid requests still cause damage

Suppose a platform allows authorized employees to issue promotional codes to customers. Each issuance can pass all standard checks:

- The employee is logged in and belongs to the correct organization.
- The campaign is active.
- The denomination is in the allowed list.
- The campaign budget is sufficient.

A compromised account can repeatedly issue small codes to many attacker-controlled accounts. Each individual request is valid, yet the aggregate behavior drains the budget and disrupts normal operations.

There are two distinct layers of defense here:

1. **Mandatory rules:** do not issue outside authorized permissions, outside allowed states, or beyond the approved budget.
2. **Abuse controls:** block, delay, or require verification when the rate, count, total value, or distribution pattern of codes becomes abnormal.

The second layer must never relax the first layer. Completing a CAPTCHA or additional verification does not grant issuance permission and does not allow exceeding the budget.

One request per second may be low traffic for an API, yet it is a very high rate for a high-value operation. Therefore, merely counting requests per IP or per endpoint often fails to reflect the actual business risk.

## 2. Distinguishing types of controls

| Control | Question to answer | Example |
|---|---|---|
| Object-level authorization | Is this subject allowed to act on this exact object? | An employee of organization A must not issue codes from organization B's campaign. |
| Business invariant | What must always hold true after every transaction? | Total issued value plus reserved value does not exceed the approved budget. |
| State machine | Is this transition allowed from the current state? | A campaign pending approval must not issue codes. |
| Product quota | What are the customer's entitlements or contractual limits? | A service plan allows up to a certain number of campaigns. |
| Feature abuse threshold | At what usage level should intervention occur to curb abuse? | An employee creates too many codes for new recipients within a short period. |
| Infrastructure rate limit | Does serving capacity need protection from excessive traffic? | Limit the number of requests to an API per second. |
| Concurrency limit | How many jobs are allowed to run at the same time? | An organization only has a limited number of data export jobs processing simultaneously. |
| Idempotency | Does retrying the same operation create additional business impact? | Resending with the same idempotency key does not issue another code. |

The same counting mechanism can serve multiple purposes, but its semantics and operational behavior differ. If a limit is a product commitment or a mandatory rule, it must not be silently altered based on a risk score. If it is an abuse threshold, there must be a way to tune it, explain it, and monitor false positives.

## 3. Define the business unit before setting numbers

### 3.1. Name the protected action

Do not start with the question "how many requests per API should be allowed?". First describe the action that is meaningful to the product, such as:

- Issuing a promotional code to a recipient.
- Attempting to apply a promo code to an order.
- Sending an invitation to a new recipient.
- Creating a refund request.
- Launching a data export job.

An action may be invoked via REST, GraphQL, an admin UI, or a background job. All call paths that execute the same business capability must go through a common control point at the service layer. Blocking one endpoint while letting another call path consume the same resource unchecked creates a bypass.

### 3.2. Choose the counting subject and scope

A counting key typically has the logical form:

```text
(tenant, feature, scope_type, scope_id, metric, window, policy_version)
```

For example: counting the number of issuances by an employee, the total issued value of an organization, or the number of codes destined for the same recipient within a campaign.

| Scope | What it detects | Limitation to keep in mind |
|---|---|---|
| Acting account | An account accelerating or compromised | An attacker can split activity across multiple accounts. |
| Recipient or target object | Multiple accounts targeting the same destination | The target key must be identified and normalized correctly for the business domain. |
| Campaign or resource | Draining a specific source of value | May affect multiple legitimate users sharing the resource. |
| Organization | Distributed abuse within the same organization | Requires fairness controls across members. |
| IP or device | Additional signal about traffic origin | Shared IPs, proxies, and device rotation reduce reliability. |

Do not treat client-supplied `tenantId`, role, or actor identity as the source of truth. The backend resolves them from the authentication context and checks relationships with the resource. IPs from forwarded headers are only meaningful if those headers are processed through a trusted proxy chain.

Recipients also need a stable identifier. Prefer internal IDs if the recipient is authenticated. When using contact addresses, apply product-defined normalization rules; do not arbitrarily collapse distinct addresses merely because one provider has specific rules.

### 3.3. Choose the counted event

The following three metrics answer three different questions:

- **Attempts:** how many attempts were made to invoke the feature, including failures? Useful for detecting code guessing or harassment.
- **Accepted operations:** how many jobs have been authorized for execution, including pending ones? Useful for preventing queue overload beyond quota.
- **Completed impact:** how many codes were actually issued, notifications actually sent, or value actually transferred? Useful for measuring actual damage and outcomes.

If you only count upon job completion, thousands of pending jobs can slip past the gate before the counter changes. For limits on accepted operations, active reservations must be included in the count.

Retrying the same operation must not consume additional business-impact quota. However, each retry request can still be counted toward a traffic or attempt counter to protect the system. The two counters require separate names and policies.

## 4. Model thresholds explicitly

For a scope `s`, point in time `t`, and window length `W`, define:

```text
U(s, t, W) = total cost of operations within the active window
             including completed impact and valid active reservations

Allow acceptance if: U(s, t, W) + cost(request) <= limit(s, W)
```

In a sliding-window example, events accepted at time `t_e` can be defined as satisfying `t - W < t_e <= t`. This boundary convention must be consistent across storage, computation, and testing; `U` does not yet include the request under evaluation.

`cost(request)` does not have to equal 1:

- Operation count: one issuance has cost 1.
- Recipient count: a batch issuance has a cost equal to the number of valid accepted recipients.
- Value count: cost equals the total value calculated by the server from allowed denominations and quantities.
- Resource count: a job has an estimated cost based on row count or data size to be processed.

Do not trust client-declared `totalAmount`, `recipientCount`, or `riskCost`. For a batch of 100 recipients, limiting requests by 1 without accounting for batch size misses the actual impact. If partial batch acceptance is allowed, the response must specify which items were accepted and store per-item outcomes so retries do not create duplicate impact.

For monetary values, use appropriate integer minor units or exact decimal types suited to the business domain. Do not sum multiple currencies into a unitless number. If currency conversion is involved, define the exchange-rate source, timestamp, and rounding rules. Check for integer overflow when adding or multiplying costs.

### Illustrative policy example

The following values are for design analysis only, not recommendations for every system:

| Scope | Metric | Illustrative threshold | Window and response |
|---|---|---|---|
| Employee | Accepted issuance operations | 5 | Sliding 10 minutes; temporarily reject when exceeded. |
| Employee | Accepted issuance operations | 30 | Sliding 24 hours; handle sustained behavior. |
| Campaign + recipient | Accepted issued codes | 1 | Sliding 7 days; prevent multiple issuers from granting codes to one target. |
| Organization | Total accepted issued value | A separately configured operational cap | UTC day; route to review when exceeded. |
| Campaign | Remaining budget after reservations | Must not be negative | Mandatory business rule; no exceptions from risk verification. |

These conditions apply concurrently. Having remaining employee quota does not mean recipient thresholds or campaign budget can be bypassed.

Exactly at the threshold is still allowed if the policy uses `<=`: 4 used, new cost 1, limit 5 is accepted; 5 used means the next request is rejected. Do not let the product specification use one rule while the code implements another.

## 5. Choose the right window and counting method

| Mechanism | Characteristics | Considerations for business abuse |
|---|---|---|
| Fixed window | Easy to explain, resets on time boundaries | Can accept nearly twice the quota in a short span across a window boundary. |
| Sliding window log | Evaluates exact events in the recent interval | Storage and query cost grow with event count; requires proper boundary handling and cleanup. |
| Approximate sliding counter | Lower cost than a full log | Has approximation error; must evaluate whether error allows unacceptable impact to slip through. |
| Token bucket | Allows controlled bursts and steady refill rate | Parameterized by capacity and refill rate; does not inherently enforce an exact limit over every sliding window. |
| In-flight limit | Keeps concurrent jobs below a cap | Does not replace count or value limits over time. |

For example, a fixed window of 5 per 10 minutes can accept 5 right before the reset boundary and 5 right after. If ten times within a few seconds is unacceptable damage, this counting method does not meet the requirement, even if the config says "5/10 minutes".

Short windows can be combined to control bursts with long windows to control slow, sustained behavior. For cost-sensitive actions, add limits on total value and unique recipients; a plain operation-count limit can be bypassed by increasing the value per operation.

Distributed systems must not rely on the client's clock. A reliable and consistent way to determine time for window evaluation is required. Clock skew across hosts, UTC days differing from business days, and counter eviction timing can all alter actual behavior.

Window expiration and reservation expiration are two separate concerns. An expired processing job does not by itself prove that the external side effect did not occur.

## 6. Choose thresholds from impact and data

A practical process:

1. **Identify the loss to curb:** budget exhaustion, harassing messages, slot exhaustion, or bulk data scraping.
2. **Identify legitimate usage levels:** separate typical users, large customers, approved integrations, and operational tasks.
3. **Inspect the distribution:** examine counts, values, concentration on target objects, and active times; avoid relying only on averages.
4. **Choose responses by error cost:** high-value operations may require approval; lower-risk operations may be delayed or require verification.
5. **Test in observation mode:** log hypothetical decisions on live traffic, comparing legitimate and anomalous cases before enforcing.
6. **Roll out with limits:** monitor the affected cohort, false positives, and recovery procedures when a policy has issues.

Do not pick a high percentile and automatically conclude everything above it is an attack. The distribution may already contain abuse; large legitimate customers may also sit in the tail. Thresholds must be tied to acceptable loss and user support capacity.

For example, suppose 100,000 operations/day include 200 abusive operations. A policy catching 80% of them blocks 160 bad operations. If it simultaneously falsely blocks 0.5% of the 99,800 legitimate operations, it creates about 499 false blocks. In that case, most blocked attempts are legitimate even though an 80% detection rate sounds good.

This example highlights the need for labeled data, manual review, and remediation mechanisms. In practice, detection rate cannot be inferred solely from block counts without knowing the missed cases.

## 7. Place decisions where business impact is created

A suitable processing flow can be organized as follows:

```text
Receive request
  -> validate format and apply basic traffic rate limit
  -> authenticate, resolve tenant and resource from trusted data
  -> check object-level authorization
  -> identify operation via idempotency key and normalized content
  -> if operation already exists: return viewable result/status
  -> for new operation: check state, invariants, and all relevant thresholds
  -> reserve quota and create operation within the same consistency boundary
  -> execute impact or record durable job for asynchronous processing
  -> complete or reconcile outcome
```

Early checks save resources, but state can change after an early check. State-dependent authorization, budgets, and race conditions must be protected or re-checked at the time the operation is recorded. Never treat a stale read as proof that the current transaction is still valid.

When retrying an existing operation, still authenticate and authorize access to view the result. Do not return stored data merely because the client guessed a valid idempotency key. If access policy has changed, enforce current access rules without re-creating the business impact.

### Cost check in Java

The following Java snippet only illustrates comparison for a single integer metric; it does not perform reservation or resolve concurrency:

```java
static boolean fits(long used, long cost, long limit) {
    if (used < 0 || cost <= 0 || limit < 0) {
        throw new IllegalArgumentException("Invalid usage or limit");
    }

    // Subtract to avoid integer overflow in used + cost.
    return cost <= limit && used <= limit - cost;
}
```

`fits(4, 1, 5)` returns `true`; `fits(5, 1, 5)` returns `false`. The `cost` input must be computed from verified business data. With multiple metrics, all conditions must hold and recording must follow the chosen atomic semantics.

A common mistake is reading `used`, calling this function, and then incrementing the counter in a separate operation. The math is right, yet the overall mechanism can still fail.

## 8. Prevent threshold bypass via concurrency

Suppose 4/5 uses have occurred. Two requests both read 4, both decide `4 + 1 <= 5`, and both generate codes. The result is 6 codes even though neither request saw itself exceed the threshold.

**Checking and reserving** must have a single consistent decision point. In a design sharing a database for business state and quotas, the pseudocode flow could be:

```text
BEGIN TRANSACTION

  Arbitrate idempotency key ownership within the right tenant/actor/feature.
  If operation exists with identical content: return existing status/result.
  If same key but different content: reject with conflict.

  Lock/check versions of protected business states.
  Re-check authorization, campaign state, and available budget.

  Resolve and lock quota scopes in a consistent order.
  Read usage and valid active reservations as of evaluation time.
  Check all thresholds, including the cost of the entire new operation.

  If any check fails: do not create operation and do not reserve business quota.
  If all pass:
    Record reservations for all applicable thresholds.
    Reserve budget per business rules.
    Create unique operation bound to the idempotency key.
    Create durable job/outbox record if asynchronous processing is needed.

COMMIT
```

This is pseudocode describing a processing contract, not verbatim runnable SQL. Real implementations must handle the case where the counter or idempotency key row does not yet exist. Row-locking via a read query does not lock a non-existent row; you need unique creation, unique constraints, appropriate locking, or internal transaction retry on contention.

Lock ordering must be consistent across all flows sharing resources, not just within a single function. When deadlocks or version conflicts occur, internal transaction retries must preserve the operation identity and must not duplicate external side effects.

If one threshold fails, no reservations may be left behind on previously checked thresholds. Attempt counters may still increment under a separate policy, but must be kept distinct from accepted-operation quotas.

### When counters and business data live in separate systems

An atomic operation on a distributed counter only guarantees atomicity within the scope provided by that tool. It does not automatically make updating the business database part of the same transaction. Likewise, updating multiple keys across multiple partitions is not automatically atomic just because each key updates atomically.

The options must be explicitly evaluated:

- Bring mandatory quota decisions into the same transaction boundary as the business operation.
- Use durable reservations and a state machine to coordinate, recover, and reconcile across systems.
- Accept bounded overshoot for a soft control after quantifying impact while keeping mandatory invariants in a consistent store.

Do not use an eventually consistent counter to guarantee a non-negative budget. A traffic gate may tolerate approximation error; a mandatory financial rule requires an appropriate consistency boundary.

## 9. Idempotency, reservations, and unknown failures

An idempotency key must be bound at least to the organization, subject, and feature scope per the API design. Also store a fingerprint of the normalized business payload, including resource, recipient, denomination, and fields affecting impact. Do not hash raw JSON directly if field reordering changes the fingerprint without changing meaning.

- Same key, same content, in progress: return current status per the API contract.
- Same key, same content, completed: return authorized result; do not reserve again.
- Same key, different content: reject as conflict; do not mutate the old key into a new operation.
- New key, same abusive intent: still subject to subject, target, and value thresholds.

Idempotency prevents repeating a single operation; it does not prevent an attacker from creating many new operations.

### Reservation lifecycle

```text
RESERVED -> PROCESSING -> SUCCEEDED
                 |
                 +----> FAILED_CONFIRMED
                 |
                 +----> UNKNOWN -> reconcile -> SUCCEEDED or FAILED_CONFIRMED
```

| Scenario | Quota handling |
|---|---|
| Accepted, job still pending | Hold the reserved amount so other jobs do not slip past the gate. |
| Impact completed | Convert reservation to used; do not add a second time. |
| Confirmed no impact occurred | May release impact quota per policy; attempt counts remain if needed. |
| Connection lost or timeout after external request sent | Keep unknown state and reconcile; do not assume failure. |
| Worker receives the same job again | Deduplicate by operation/event ID; do not issue another code or deduct quota again. |

Quota refund rules depend on what is being measured. If the threshold limits accepted resource-consuming jobs, a failed job may still have to count. If the threshold limits successful impact, it can be released once proven the impact never happened.

Do not automatically refund the entire quota solely on timeout. Attackers can deliberately trigger timeouts to reclaim quota while the actual side effect still succeeds. Lease expiration only allows considering reclaiming execution authority; old workers must be prevented from continuing to create impact and external state must be reconciled before concluding a refund is safe.

An outbox helps durably store work alongside the business transaction, but by itself does not guarantee an external side effect happens only once. The receiver or provider must support deduplication/idempotency, or the system must have proper reconciliation.

Idempotency record retention must cover the retry and asynchronous job lifecycle. After the record expires, durable business constraints must still prevent duplicate effects disallowed by the product.

## 10. Choose the response when a threshold is hit

Not every threshold should lead to account locking:

| Response | When it may be appropriate | Conditions to preserve |
|---|---|---|
| Log for observation | New policy, insufficient evidence | Clearly distinguish un-enforced monitoring from active protection. |
| Throttle or queue | Resource can be paced over time | Queues must be bounded and accepted jobs must be counted. |
| Temporary rejection | Count/rate exceeded over a clear window | Provide appropriate retry guidance; retries must not create duplicate impact. |
| Step-up verification | Elevated risk but insufficient evidence of abuse | Verification must bind to the exact operation and never replace authorization or invariants. |
| Route to approval | High-value operation needing human judgment | Pending approval creates no prior impact; approval must not allow arbitrary payload edits. |
| Targeted feature suspension | Strong evidence or active damage | Suspension scope and recovery mechanism must be clear. |

A verification challenge must be bound to the subject, feature, resource, operation content, expiration, and proof consumption. If a reusable "verified" flag is granted indefinitely, an attacker will verify once and resume abusing.

For HTTP APIs, `429 Too Many Requests` fits rejections based on request rate or count over time. Do not map every risk decision to 429; approval requirements, missing permissions, and state conflicts need their own response contracts. `Retry-After`, if provided, should reflect when a retry is allowed by policy and must not promise success when multiple conditions still apply.

Do not return internal risk score details or full internal thresholds to the client. Users still need helpful messages such as when they can retry or how to request review. Internally, stable reason codes are needed for operations and support.

For requests rejected prior to acceptance, specify clearly whether the rejection result is stored against the idempotency key. If not persisted long-term, the client can reuse the key with the same content once retries are allowed. If rejections are stored, API documentation must explain how to start a new attempt to avoid trapping clients in a cached rejection.

## 11. Threshold bypass vectors to anticipate

| Abuse technique | Why simple thresholds miss it | Control direction |
|---|---|---|
| Splitting across multiple accounts | Each account stays under the limit | Combine per-recipient, per-resource, and per-organization limits; use correlation signals when justified. |
| Rotating IPs or using proxies | Counters bound only to network origin | Rely additionally on business identities; never treat IP as sole identity. |
| Targeting a single victim | Multiple senders have valid permissions | Set recipient-side limits on target objects and detect abnormal concentration. |
| Splitting one large amount into many small ones | Each operation stays below value cap | Limit total value, count, and time window together. |
| Packing many items into one batch | One request causes multiple impacts | Compute cost from batch contents and cap batch size. |
| Sending concurrently | Multiple reads see the same remaining allowance | Atomic check-and-reserve across all relevant scopes. |
| Sending around reset boundaries | Two independent windows still allow a large burst | Use sliding windows or combine multiple time intervals. |
| Retrying after timeout | Creates new operation while old one succeeded | Idempotency, unknown state, and reconciliation. |
| Switching APIs or admin paths | Policy lives only in one controller | Enforce at shared business service; exceptions require authorization and audit trails. |
| Spoofing tenant/object identity | Client-chosen counting key uses wrong scope | Derive subject server-side and enforce object-level authorization. |
| Deliberately causing errors for quota refunds | All errors treated as having no impact | Only refund when defined conditions for that quota type are met. |
| Low-and-slow activity over long periods | Never trips short windows | Add long windows, total value metrics, and target concentration checks. |

No single threshold covers every abuse pattern. Combining multiple scopes must be paired with false-positive evaluation; do not automatically treat all users sharing an IP, device, or organization as the same attacker.

## 12. Safe operation during outages or policy changes

### 12.1. When the threshold evaluation component is down

Choose behavior per feature and consequence:

- For operations that can cause irreversible value loss, pause acceptance or route to pending review.
- For lower-impact features, use a fallback mechanism with tighter local limits and log for reconciliation.
- Never treat "unable to read counter" as "usage equals 0".

Per-host local limits do not equal a system-wide limit. If there are N hosts and each independently allows L operations, the total can reach N × L. Accepting a fallback must account for this cumulative impact.

Whichever option is chosen, threshold service failures must never disable authorization, state, or mandatory budget checks. In-flight operations must also be distinguished from new unaccepted operations.

### 12.2. When modifying thresholds

Policies require a version, scope, approver, and effective timestamp. Record the version used to explain why a decision happened, and determine whether pending operations require re-evaluation at execution time.

Do not put `policy_version` in the counter key and accidentally reset all usage on every configuration change. If changing a threshold mid-window, read relevant prior usage or define an explicit migration plan. Lowering a limit below current usage generally means stopping further acceptance, not automatically voiding completed impacts.

Exceptions for large customers or operations must be scoped, time-bound, and audited. Never use a client-set header or a non-expiring flag to bypass all controls.

## 13. Observe whether thresholds are working

A decision should carry enough data for explanation and reconciliation:

- Operation ID or correlation ID.
- Feature, tenant, and control scope.
- Policy version, window type, and evaluation timestamp.
- Decision: allow, reject, delay, verify, or pending approval.
- Reason code and relevant decision metrics.
- Reservation, completion, quota refund, or unknown outcome status.

Minimize logging of personal data; never log tokens, OTPs, or full sensitive payloads. Pseudonymous identifiers or hashes can still be sensitive data. For high-cardinality inputs, avoid creating metric labels per email, IP, or recipient; use access-controlled logs for detailed investigation and aggregated metrics for monitoring.

Useful metrics include intervention rate by user cohort, support-confirmed false positives, confirmed abuse value, approval wait time, and backlog of `UNKNOWN` operations. Also monitor actual overshoot under contention, unresolved reservations, and age of stuck jobs.

An increased rejection rate does not by itself prove better control. It may reflect increased attacks, overly tight configuration, or a legitimate customer cohort launching a major campaign. Correlate with business outcomes and reliably reviewed sample cases.

## 14. Testing based on logic attack scenarios

### 14.1. Boundary and cost tests

| Scenario | Expected outcome to verify |
|---|---|
| 4/5 used, add cost 1 | Accepted and usage becomes 5. |
| 5/5 used, add cost 1 | Rejected, no new code or new business reservation. |
| 3/5 used, submit batch of cost 3 | Entire batch rejected if exceeding; if partial acceptance is supported, verify exact per-item contract. |
| Negative cost, zero cost, or quantity multiplication overflow | Handled by input validation; does not decrement counters. |
| Event exactly at window boundary | Included or excluded strictly per published convention. |
| Mid-window threshold change | Does not unintentionally reset usage; decision traces to policy version. |

### 14.2. Concurrency tests

Given limit 5, initial usage 0, and 20 distinct operations competing within one scope. Synchronize start timing to maximize the likelihood that requests genuinely run concurrently. When all other checks pass, no infrastructure errors occur, and policy rejects immediately when full:

- Exactly 5 operations are accepted.
- The remaining 15 operations create no business impact or reservation.
- Total used plus reserved does not exceed 5.
- If each operation emits one outbox event, there are only 5 corresponding business events.

Do not check only HTTP status codes; verify persistent state and final impact. Test against the real storage mechanism being protected, because mocking a counter rarely exposes race conditions.

Repeat with two scopes: employee still has quota while recipient is already full. After rejection, no business quota should be lost on the employee. When testing deadlocks or transaction retries, verify the final operation is still recorded only once.

### 14.3. Idempotency and recovery tests

1. Send 20 concurrent requests with the same key and same content: at most one operation and one impact; remaining responses follow the in-progress or completed-result contract.
2. Reuse the key but alter the recipient or denomination: conflict, no extra code created.
3. Lose response after commit then retry: returns prior status/result without consuming extra impact quota.
4. Worker crashes after external side effect occurs but before saving result: job must not auto-refund quota or re-issue; deduplication or reconciliation resolves the outcome.
5. Worker receives an already-completed event again: no extra impact and no second conversion from reserved to used.
6. Lease expires while old worker is still running: verify duplicate-processing prevention and reconciliation rules before refunding.

### 14.4. Authorization and bypass tests

- Change `tenantId`, `campaignId`, or recipient to an unauthorized object: rejected before creating impact.
- Call the same feature via another API, background job, and admin UI: same policy, unless an explicitly authorized exception exists.
- Distribute across multiple accounts to the same recipient: recipient threshold still holds.
- Send before and after reset boundary: outcomes match the chosen window algorithm.
- Use a flood of new idempotency keys: still subject to aggregate subject and target thresholds.
- Stop the threshold evaluation component: fallback behavior matches policy and never bypasses invariants.

Tests should assert what must not occur in business state, such as "no sixth code is accepted" or "no two impacts for one operation", rather than merely asserting that a code branch executed.

## 15. Design self-check checklist

Before deploying a threshold into production, you should be able to answer:

1. Which feature is protected, what specific loss is addressed, and are all call paths covered?
2. Is it counting attempts, accepted operations, completed impact, total value, or concurrent jobs?
3. From which trusted source are identity and scope derived?
4. Are the window, time zone, time boundaries, and cost units clearly defined?
5. Are all relevant thresholds checked and reserved within a consistent boundary?
6. Do retries, batch processing, and job redelivery cause duplicate consumption or impact?
7. How are timeouts, unknown errors, and quota refunds resolved?
8. Is the response when hitting the threshold proportionate to the risk and legitimate users?
9. Do policy changes, exceptions, and component outages reset or disable protections?
10. Is there data to measure false positives, missed abuse, and lingering reservations?

A feature abuse threshold is effective when it both limits abusive impact and preserves proper authorization, state, and consistency of business operations. The numeric limit is only part of the design; event semantics, transaction boundaries, and operation lifecycle determine whether that number is actually enforced.
