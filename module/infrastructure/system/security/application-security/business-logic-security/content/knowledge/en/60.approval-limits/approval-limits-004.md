# Threshold aggregation: Aggregating values to enforce approval limits

## 1. Why checking each request individually is not enough

A system specifies that a level-1 manager can approve up to 100 million VND. If the API only compares each individual request's value against 100 million, a user can split a 120 million transaction into three 40 million requests to pass through the lower approval flow.

Each request is valid in format, API call permission, and individual value. However, the sequence of actions violates the intent of the policy.

**Threshold aggregation** is the summation of transactions within a defined business scope, then using that total to select the required approval authority or workflow.

This mechanism must simultaneously protect:

- The total is calculated over the right subjects and the right time window.
- Splitting, switching accounts, or changing identifiers cannot evade aggregation.
- Concurrent requests cannot all consume the remaining portion of the limit.
- Value edits, cancellations, refunds, or retries do not corrupt the total.
- Approvals bind to exact content and do not remain valid after significant changes.

In this lesson, limits are internal application policies. Illustrative figures are neither legal regulations nor financial advice.

## 2. Define "total" before writing a SUM query

"Sum requests in the day" leaves many decisions unspecified:

| Component | Questions to answer |
| --- | --- |
| Subject | Aggregate by initiator, legal entity, unit, project, or counterparty? |
| Purpose | Which requests belong to the same need or contract? |
| Time | Business day, month, sliding window, or full lifecycle? |
| State | Include pending approval, approved, or in-execution requests? |
| Value | Before tax, after tax, shipping fees, or converted value? |
| Sign | Are refunds subtracted from the total? |
| Boundary | Does equaling the threshold require the higher tier? |
| Approval level | Check per transaction, cumulative total, or both simultaneously? |
| Decision point | Evaluate on submit, on approve, or right before execution? |
| Changes | Does changing recipient, amount, or period invalidate approval? |

Illustrative policy example:

~~~text
Scope:
  tenant + legal_entity + requester_group + business_day + currency

Value:
  sum of positive values executed in the period
  + values pending approval or approved but not yet executed

Boundary:
  total <= 100.000.000 VND: L1 tier can approve
  total > 100.000.000 VND: requires at least L2 tier

Additional conditions:
  must still satisfy per-transaction limit
  and permissions on unit, project, and beneficiary
~~~

This is one specific contract. Another system might require the higher tier at exact equality or aggregate by contract rather than by day. Reflect those differences in policy data and tests.

Never let the request supply a precomputed aggregation key. The server must resolve the scope from authoritative data.

## 3. Distinguishing flow-based aggregation from committed-exposure aggregation

Two sums can use the same monetary amounts yet serve different goals:

| Total type | Meaning | Effect of cancellation or refund |
| --- | --- | --- |
| Gross positive total in period | Measures executed or requested activity in the period | Refunds do not automatically erase executed activity |
| Committed exposure | Measures currently active obligations | May decrease when an obligation is genuinely released |
| Need/contract total | Measures all work for the same purpose | Splitting across days or documents does not reduce the total |
| Absolute-value total | Measures two-way activity volume | Positive and negative amounts do not offset each other |

If the goal is anti-splitting, using a net total can create a loophole:

~~~text
Positive transaction: 90 million
Refund request:      -80 million
Next positive tx:    90 million

Net total = 100 million
Gross positive total = 180 million
~~~

The refund request might not even be completed or might be unrelated to the original transaction. Never let a client-declared negative number unlock additional approval authority.

This lesson uses an aggregate model consisting of:

~~~text
aggregate =
  gross_executed
  + reserved_pending
~~~

Where:

- `gross_executed` holds positive values already executed within the period scope.
- `reserved_pending` holds values of submitted requests still occupying commitment.
- Upon successful execution, transfer the value from pending to executed; the total does not increase again.
- Upon valid rejection or cancellation before execution, release pending exactly once.
- After execution, refunds go through a separate workflow; they do not automatically decrement this policy's gross figure.

If business rules choose another definition, invariants, state machine, and reconciliation must all change accordingly.

## 4. Preventing splitting with appropriate business scopes

### 4.1. Per-user may not be enough

One person can have multiple accounts; a department can submit through multiple employees. If policy truly limits per unit, aggregating by `user_id` will miss splitting.

Similarly, a partner might have multiple profile IDs or display names. Standardized business identifiers with change control and governance are needed.

However, do not treat two entities as identical solely because their names look similar. Relatedness signals can be used to flag for review, while hard constraints must rely on authoritative identities or relationships.

### 4.2. Time-based scope alone may not be enough

Three requests for the same contract submitted on three different days can evade a daily threshold. If policy forbids splitting the whole contract, add a contract or purpose scope.

A design can evaluate multiple dimensions:

~~~text
required_level = highest requirement among:
  tier from individual request value
  tier from unit daily total
  tier from contract total
  tier from committed project total
~~~

In systems with complex permission groups, the result is not necessarily just a single tier number. It may require simultaneous signatures from finance and the budget owner.

### 4.3. Do not let the sender choose a favorable dimension

Fields such as project, legal entity, partner, or expense type must have their relationships and permissions verified. If merely changing `project_id` creates a fresh bucket, a user can zero out the total by swapping project codes.

Changing scope after submission must be a controlled operation that updates both old and new scopes in the same transaction and re-evaluates approval requirements.

## 5. Invariants to preserve

For each aggregation scope:

~~~text
reserved_pending >= 0
gross_executed >= 0

aggregate = reserved_pending + gross_executed

reserved_pending =
  sum of ACTIVE contributions in scope

gross_executed =
  sum of EXECUTED contributions per period policy
~~~

Authorization invariants:

1. An executed request must have sufficient approvals under the applicable policy.
2. Approvals must match the request's content version.
3. Approvers have permission on the exact legal entity, project, and target object.
4. No self-approval if policy requires separating maker and approver.
5. Authorization does not rely solely on a `required_level` field from client or cache.
6. A request contributes at most once per aggregation dimension.
7. Retries neither add commitments nor release commitments extra times.
8. Every operation altering the total follows the same concurrency protocol.

A threshold selecting an approval tier is not always a hard cap. A total of 120 million may be allowed to exist while waiting for L2. What must be forbidden is executing that total with only L1 authority.

If the application also enforces an absolute budget ceiling, check it separately. Do not confuse "needs a higher approver" with "never allowed to exceed under any circumstances."

## 6. Data model and contribution lifecycle

A minimal model:

~~~text
approval_request
  id, tenant_id
  requester_id, legal_entity_id, project_id
  beneficiary_id, business_purpose_id
  amount, currency
  content_version, content_fingerprint
  state
  submitted_at, policy_version

aggregation_bucket
  id
  tenant_id, dimension_type, scope_key, period_key, currency
  reserved_pending, gross_executed
  version

aggregation_contribution
  request_id, bucket_id
  amount
  state: ACTIVE | RELEASED | EXECUTED
  request_content_version

approval_decision
  request_id, content_version
  approver_id, authority_reference
  policy_version, decision_basis
  decision_at, outcome

idempotency_record
  tenant_id, actor_id, operation, key
  request_fingerprint, result_reference
~~~

Unique constraints are needed for bucket identity and for `(request_id, bucket_id)` in a model where each request has one contribution per bucket.

Tenant isolation must be enforced in queries and constraints. Hard-to-guess bucket or request IDs do not replace authorization checks.

~~~mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> PENDING: Submit and record ACTIVE contribution
    PENDING --> APPROVED: Sufficient approvals for current version
    PENDING --> REJECTED: Release ACTIVE
    PENDING --> CANCELLED: Valid cancellation and release ACTIVE
    APPROVED --> PENDING: Significant change or re-approval needed
    APPROVED --> EXECUTED: Transition ACTIVE to EXECUTED
    APPROVED --> CANCELLED: Cancel before execution if permitted
    REJECTED --> [*]
    CANCELLED --> [*]
    EXECUTED --> [*]
~~~

The `APPROVED -> PENDING` transition in this model does not create an extra contribution. The commitment remains held unless business rules define an explicit modification or release step.

Resubmitting a closed request may require creating a new version or a new request. Never reuse a terminal state to accidentally count twice.

## 7. Money calculation and unit normalization

Do not use binary floating-point numbers to sum money or compare thresholds. Use integers in defined minor units or exact decimals with explicit scale and rounding rules.

Example:

~~~text
amount_minor = normalized value in currency
threshold_minor = threshold in same currency and unit

projected_total = aggregate_before + new_contribution
requires_L2 = projected_total > threshold_minor
~~~

Controls needed:

- Negative numbers, zero, and out-of-range values.
- Integer overflow on addition.
- Whether taxes, fees, and discounts belong in the limit value.
- Per-line rounding versus post-summation rounding.
- Client-submitted value differing from server-computed document total.

If using `long` in Java, `Math.addExact` detects overflow; catching the error must not mean silently truncating or wrapping around and proceeding with approval.

Never directly add 50 million VND to 2,000 USD. Separate buckets by currency or use a policy currency with exchange rates from an authoritative source.

When converting, store the original amount, original currency, rate/version, timestamp, and normalized value. Specify whether values are locked at submission or re-evaluated later. Rate changes after approval can alter the required approval tier; never silently change the approval basis.

The goal here is enforcing approval policy, not merely displaying a sum on the UI.

## 8. Transactions for recording and evaluating totals

### 8.1. The read-total then write-independently bug

Suppose the current total is 80 million and L1 can approve up to 100 million:

~~~text
Request A reads 80, adds 15 => projected 95, picks L1
Request B reads 80, adds 15 => projected 95, picks L1

After both are written:
total = 110 million
~~~

With a `SUM` query followed by an insert in another step, two decisions can rely on the same stale snapshot. SQL accurately summing 110 afterward does not fix the wrongly granted authority.

### 8.2. An easily verifiable locking protocol

In a single-request-per-operation model, adopt a common ordering:

1. Lock the request row.
2. Determine buckets from locked content and authoritative data.
3. Create if missing and lock buckets in a deterministic lock order.
4. Check existing contributions.
5. Compute total and approval tier.
6. Write request, contributions, counters, idempotency, and outbox.
7. Commit.

All edit, cancel, reject, and execute paths must follow the same ordering. A background worker scanning candidates must not lock buckets first and then lock the request if the API does the reverse.

For batch operations, extend the ordering rules across all requests and buckets; do not assume single-request rules automatically hold for arbitrary batches.

Bucket rows need a unique constraint on scope identity. If a bucket does not yet exist, two transactions must not create two rows representing the same scope. Use conflict-safe insertion followed by locking the existing row, handling conflicts via the database's mechanisms.

Locking existing contribution rows does not prevent new contributions from being inserted. A stable bucket row provides a coordination point for all writers.

### 8.3. Submission pseudocode

~~~java
return transaction.execute(() -> {
    ApprovalRequest request = requests.lockForUpdate(
        principal.tenantId(), requestId
    );
    authorization.requireSubmit(principal, request);

    Optional<SubmitResult> previous = idempotency.findSameIntent(
        principal, operationKey, requestFingerprint
    );
    if (previous.isPresent()) {
        return previous.get();
    }

    request.requireDraft();
    request.validateContentAndAmount();

    Policy policy = policies.resolveImmutableVersion(request);
    List<ScopeKey> keys = scopeResolver.resolveFromTrustedData(
        request, policy
    );
    List<Bucket> buckets = bucketRepository.lockOrCreateInOrder(keys);

    contributions.requireNotAlreadyRegistered(request.id());

    for (Bucket bucket : buckets) {
        Money contribution = policy.amountFor(request, bucket);
        bucket.reserve(contribution);
        contributions.addActive(request, bucket, contribution);
    }

    ApprovalRequirement requirement = policy.evaluate(
        request, buckets
    );

    request.submit(requirement, policy.version());
    requests.save(request);
    bucketRepository.saveAll(buckets);

    SubmitResult result = SubmitResult.pending(request.id(), requirement);
    idempotency.save(operationKey, requestFingerprint, result);
    outbox.addSubmitted(request);

    return result;
});
~~~

The types and functions above are pseudocode. The totals in `buckets` already include the new contribution, so `policy.evaluate` must not add the request amount a second time.

If the threshold only selects the approval route, an over-threshold request can commit in a pending state awaiting higher authority. If another hard cap is violated, the entire reservation must roll back or enter a non-committed state per an explicit contract.

Idempotency records need a unique constraint scoped by operation. On duplicate from two concurrent requests, roll back the new write completely before returning the existing result. Never retain incremented counters merely because an old key was found.

## 9. Evaluation at approval time and before execution

An approval route computed at submission can become stale. In the illustrative model, the system re-checks approval requirements at approval time and at the moment execution is authorized.

Example:

| Step | Total after step | Consequence |
| --- | --- | --- |
| A submits 40 million | 40 million | L1 can satisfy |
| B submits 40 million | 80 million | L1 can satisfy |
| C submits 40 million | 120 million | Total requires L2 |
| A still awaits execution | Current total 120 million | Cannot rely solely on the L1 label computed at submission |

Under this contract, an earlier L1 approval is insufficient to execute if the current total at the decision point requires L2. The system can proactively return the request to pending approval, yet the execution path must still check even if a route-refresh job has not run yet.

Earlier validly executed transactions are not automatically reversed. When C pushes the total over the threshold, C and unexecuted requests are evaluated under current rules.

This is a policy choice with operational implications. Another design might grant a per-version reservation-and-approval entitlement, shielding it from later submissions. When choosing that approach, model the granted entitlement, reserved capacity, and expiration conditions; never store just a `approved = true` flag.

At approval time:

- The request's own contribution is already in the total; do not add it again.
- The approver must hold sufficient authority for the total and relevant dimensions.
- The signature or decision binds to `content_version` and policy scope.
- Delegation, authority expiration, and maker/approver separation are checked per contract.
- Return success only after the decision is atomically persisted.

Before execution, re-check content version, state, approval authority, and required conditions inside the data-protecting transaction.

If execution happens entirely within the database, pending can transition to executed in the same transaction. If calling an external system, an intermediate state and appropriate outbox/idempotency protocol are required. Never release the commitment as soon as an external command is sent; unknown outcomes must keep tracking to avoid reusing the same limit.

## 10. Edits, cancellations, rejections, and retries

### 10.1. Editing the amount

For an active contribution:

~~~text
delta = new_amount - old_amount
reserved_pending_new = reserved_pending_old + delta
~~~

The update must execute inside a transaction locking the request and all relevant buckets. The new amount is server-verified; never use a client-supplied `delta`.

Significant changes increment `content_version`, re-evaluate approval requirements, and invalidate approvals no longer matching the content. Increasing from 40 to 140 million must never retain an approval for 40 million.

Decreasing the amount also needs policy: it might permit a lower route, yet must not silently alter content the approver signed.

### 10.2. Changing scope

Moving projects or legal entities may require releasing the old contribution and recording a new one. Lock both old and new buckets in a deterministic order and perform everything in one transaction.

Check permissions at both source and destination. Do not allow changing purpose codes arbitrarily to evade contract totals.

### 10.3. Cancelling or rejecting

Only `ACTIVE` contributions can be released. Transition `ACTIVE -> RELEASED` and decrement pending once.

Cancel retries, two concurrent rejections, or concurrent worker runs must not decrement further. If the request was already executed, never use a pre-execution cancel path to erase gross.

### 10.4. Retrying execution

Transitioning a contribution from active to executed must not add the value to both parts:

~~~text
reserved_pending -= amount
gross_executed += amount
aggregate unchanged
~~~

Retries after commit return the old result. If the first attempt rolled back, the next attempt re-reads current data and conditions. Never infer from a lost response that the transaction did not occur.

## 11. Aggregation periods, policies, and distributed systems

### Periods must be server-determined

Business days must be computed using a defined clock source and timezone. An arbitrary `business_day` field in the request must not create a new bucket.

Explicitly decide whether the day is assigned at submission, approval, or execution. If assigned at submission, store the period and prevent clients from shifting to another period.

A daily threshold may validly reset on a new day. Yet if the intent is preventing splitting across the same contract, merely changing days must not erase the contract aggregation dimension.

### Unfinished commitments do not vanish at midnight

If pending items must continue occupying committed exposure, buckets or dimensions for open obligations are required. Never reset a total variable to zero and forget old requests.

For submission-day policies, specify whether requests waiting across a period boundary can still be approved, expire, or require re-evaluation. Never let an old approval become an unchecked execution path.

### Policy changes

Store the policy version or immutable evidence sufficient to reproduce the decision. When thresholds change, specify whether pending requests keep the old version or must be re-evaluated.

Do not include `policy_version` in the bucket key in a way that automatically splits totals in half on every config update. Two policy versions do not represent two independent economic scopes.

### Multiple services or regions

If a service only holds a lagged replica of totals, it must not grant authority based on that total when strong consistency is required.

Options include centralizing decisions in one authoritative place, coordinating atomic updates appropriately, or explicitly allocating quota slices per region. Each approach must prove it cannot over-commit under policy.

Caches serve display and route hints; execution authority must rely on protected data. Totals on a dashboard are not sufficient evidence for a new decision.

## 12. Testing abuse scenarios

| Scenario | Required proof |
| --- | --- |
| Request just below, equal to, and just above threshold | Boundary operator matches policy |
| Three 40M requests against a 100M threshold | 120M total is recognized and requires sufficient authority |
| Two requests concurrently read 20M remaining, each adds 15M | Decisions are serialized; both do not obtain authority from a 95M total |
| Splitting across multiple accounts in the same unit | Still aggregates by the policy-defined subject |
| Renaming partner or using alias | Does not create a new scope for the same business identity |
| Submitting same contract across multiple days | Contract dimension remains active if policy requires |
| Multiple pending requests | Pending items are not omitted from total and jointly approved |
| Retrying submission with same key | One contribution per bucket |
| Same key but changed amount or request | Rejected |
| Editing amount after approval | Old approval version does not suffice for new content |
| Changing scope concurrently with approval | No lost contribution and no out-of-scope authority |
| Two cancellations or rejections on same request | Released only once |
| Unfinished refund or fake negative value | Does not unlock extra approval authority |
| Concurrent execution and cancellation | Only one valid final outcome; counters consistent |
| FX rate or policy version changes | Follows lock/re-evaluation contract with audit |
| Concurrent creation of first bucket | Only one bucket per scope identity |
| Error after writing contribution before commit | Counters, request, idempotency, and outbox all roll back |
| Stale cache or service reading replica | Stale totals are not used to grant authority |
| Client changes tenant, bucket, date, or approver | Does not bypass permissions or alter total basis |

Concurrency tests must use independent transactions and coordinate ordering via latches/barriers or equivalent mechanisms. After transactions complete, verify both contributions and counters, not just responses.

With randomized sequences of create, edit, cancel, approve, and execute, reconcile ledger sums against buckets after every committed sequence. The expected-value oracle must be derived from policy, not by calling the same implementation to compute expected results.

## 13. Audit, reconciliation, and explainability

A decision should be able to explain:

~~~text
request_id, content_version
actor_id, approver_id, authority_reference
policy_version
used scope_keys and period_keys
contribution value per dimension
before and after totals or corresponding ledger reference
required approval tier or set
decision_at, outcome, reason_code
correlation_id, idempotency_reference
~~~

Do not write unnecessary personal data to logs. Provide sufficient references to durable evidence and appropriate access controls.

Monitor signals:

- Frequency of requests clustering just below thresholds.
- Multiple related requests within short timeframes.
- Scope changes, cancel-and-recreate patterns, or switching initiators.
- Route-refresh lag and frequency of re-approval triggers.
- Discrepancies between buckets and contribution sums.
- Contention, deadlocks, or retries on hot buckets.

Anomaly signals aid review; they do not replace atomic constraints on the write path.

Reconciliation requires a consistent snapshot or proper locking protocol. Reading ledger and buckets at different times during active writes can raise false alarms. Corrections require audit history and must not arbitrarily add or subtract while other transactions mutate the same scope.

Safe threshold aggregation combines exact scope definition, normalized amounts, tracking relevant commitments, concurrency coordination, and version-bound authority checks. Summation is the easy part; the security-critical part is ensuring no business path stands outside the defined totals and approval workflow.
