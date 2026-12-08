# Fairness of resource allocation

## 1. Fairness is a business security objective

A system can suffer no data leaks, prevent price tampering, and never exceed total inventory, yet still allocate resources very unfairly. One user can hold nearly all registration slots using multiple accounts, send requests at high frequency, or repeatedly extend reservations. Everyone else can still reach the application, yet have virtually no chance of using the resource.

In the **Security Objectives** chapter, fairness of resource allocation is the objective of ensuring that:

> Resources are granted to eligible subjects according to a defined allocation policy, and callers cannot gain an unfair advantage against policy by varying account counts, request counts, call order, or submission timing.

Resources here may include:

- Limited goods, tickets, or registration slots.
- Medical appointment slots, consultation times, or support turns.
- Promotional budgets and benefit redemption counts.
- Workers, connections, storage capacity, or processing time.
- Quotas of a service shared across multiple tenants.

"Fairness" does not necessarily mean everyone receives an equal share. A system may prioritize pre-approved users, split by contractual weights, or reserve a portion for a defined group. The security objective is enforcing that exact policy, even when someone attempts to abuse it.

After this lesson, you should be able to:

1. Write an allocation policy with clear subjects, resources, scope, and limits.
2. Translate the policy into testable invariants.
3. Distinguish preventing total-resource overcommit from preventing one party from seizing another's share.
4. Design reservations, queues, quotas, and idempotency that support the same policy.
5. Test scenarios involving bulk reservations, multiple accounts, and concurrent contention.

## 2. How does fairness differ from availability, authorization, and integrity?

| Objective | Core question | Example |
| --- | --- | --- |
| Availability | Can users reach the functionality? | Registration page and API still respond. |
| Authorization | Is the subject allowed to perform this action on this object? | Only eligible users may register for the campaign. |
| Business integrity | Do data and state transitions obey rules? | Never confirm more than 100 slots when only 100 exist. |
| Fairness of allocation | Does the share of resources received match the sharing policy? | Each eligible subject receives at most two slots, regardless of how many requests they send. |

These objectives support one another but do not replace one another.

For example, all 100 slots are granted to one person across 100 accounts:

- The system may still be available.
- Each account may have logged in validly.
- Total confirmations may still equal 100, so capacity is not oversold.
- The "at most two slots per person" policy is still broken if those accounts belong to the same subject.

Conversely, properly limiting each person to two slots does not stop total confirmations from exceeding 100 when concurrent requests race. Both the **total limit** and the **per-subject limit** must be protected simultaneously.

## 3. Start with an explicit allocation contract

A requirement like "do not let bots take all slots" is not enough to implement. It is necessary to define what constitutes a subject, how many slots are granted, and what advantages are permitted.

### 3.1. Mandatory questions

| Policy component | What must be defined |
| --- | --- |
| Resource | One slot, one item unit, one processing minute, or one benefit claim? |
| Allocation subject | Account, verified customer, organization, tenant, or a group of related entities? |
| Scope | Per campaign, item, day, tenant, or system-wide? |
| Eligibility conditions | Who may enter the queue and who is eligible to receive resources? |
| Limits | Maximum held, received, or used within a time window? |
| Ordering | First-come, lottery, round-robin, weights, or verified priority levels? |
| Reservation | How long held, whether extensions are allowed, and how expirations are reclaimed? |
| Exceptions | Who may grant extra; from which budget; and with what audit trail? |
| Unknown outcomes | Is the resource retained or released when an external system times out? |

In particular, distinguish:

- **Concurrency limit:** at most how many can be held at a given moment.
- **Cumulative limit:** how many have been received across the entire campaign or period.
- **Frequency limit:** how many new reservations may be created within a window.
- **Occupancy duration limit:** how long each reservation or each subject may hold the resource.

A concurrency limit of two does not stop someone from holding two slots, letting them expire, and immediately reserving them again continuously. Thus quantity limits may need to be paired with hold durations and creation frequency limits.

### 3.2. Running illustrative policy

A program has 100 registration slots:

1. Only eligible customers may participate.
2. Each verified allocation subject has at most two slots counted across **currently held plus confirmed** in the campaign.
3. Reservations are valid for 120 seconds and are not extended by resending the same request.
4. Each subject may create at most three accepted new reservations within a 10-minute sliding window.
5. Ordering is evaluated by a server-managed queue among currently eligible entries.
6. A confirmation must belong to the right subject, remain unexpired, and not be canceled.
7. Cancellation or expiration must return resources exactly once via a valid state transition.

This is an illustrative policy. The numbers above are not recommended configurations for every product.

"Allocation subject" in this lesson refers to the identifier used to enforce quotas. It may link multiple accounts of the same customer per a defined policy. A system cannot guarantee limits per human being if in practice it can only recognize independent accounts.

## 4. Allocation models and their security boundaries

There is no single fair algorithm suited to every resource. Choose based on goals and state the scope explicitly.

### 4.1. First come, first served

First Come, First Served prioritizes arrival order at the system as defined by the server.

Its advantage is explainability. However:

- Network latency, automation speed, and connection counts can create advantages.
- If each request gets a spot, one person can create thousands of spots.
- If participation timestamps are sent by the client, callers can claim they arrived earlier.
- A head-of-line entry that is no longer eligible can stall later entries without clear skip or removal policies.

A queue that protects ordering does not automatically create equal opportunity for everyone in the real world. Policy must acknowledge the exact definition of order the system actually enforces.

### 4.2. Equal share and round-robin

Equal sharing aims for equal portions across subjects within a scope. Round-robin can evaluate one unit per subject before cycling to the next round.

For indivisible resources, rules are needed to handle remainders and ordering across rounds. Round-robin by request rather than by subject can still be spammed with requests to seize extra share.

For permanently granted slots, one cannot implicitly take back an earlier user's portion to give to a later user. Policy must define registration phases and allocation timing.

### 4.3. Weighted sharing

In a shared service, tenants may receive shares by contractual weights. For instance, with 60 workers and three tenants all having sufficient work, weights 1:2:3 can translate to targets of 10:20:30 workers.

Additional details must be defined:

- Are we dividing concurrent workers, job counts, or processing time?
- May low-demand tenants lend out unused capacity?
- When that tenant needs its lent share back, when is it reclaimed?
- Which configuration source owns weights, and can callers modify them?

Sharing by job count may be unfair in cost if one job runs for one second while another runs for one hour. The unit of measure must match the genuinely scarce resource.

### 4.4. Batch registration followed by lottery

Collecting entries over a registration window and drawing randomly can reduce click-speed advantages, yet each subject's entry count must be controlled. If each account gets one ticket and someone creates many accounts, the advantage simply shifts from speed to identity count.

The selection process must be protected from list tampering, weight alteration, or arbitrary reruns to reach desired outcomes. Do not treat a "random" label as proof of fair allocation.

### 4.5. Priority and starvation risk

Valid priority may be based on contracts, approvals, or urgency established by an authoritative source. Callers must not decide `priority = highest` themselves.

**Starvation** occurs when a group waits excessively long or is never served despite remaining eligible. Risk can be reduced via minimum guaranteed capacity, capping priority groups, or aging priority by wait time.

These measures still depend on capacity and load profiles. If demand persistently exceeds capacity, one cannot promise every request will be served in finite time without rejection, throttling, or scaling policies.

## 5. Threat model: how is unfair advantage created?

| Abuse vector | Mechanism | Rule at risk of breaking |
| --- | --- | --- |
| Sending many requests | Same subject creates many competing chances. | One slot or allocation share per subject. |
| Using multiple accounts | One party appears under multiple allocation identities. | Limits per real customer. |
| Bulk reserving | Not buying/confirming while occupying most of the resource. | Occupancy duration and others' opportunities. |
| Extending via retries | Each resubmission resets TTL. | Hold duration limits. |
| Bypassing the queue | Calling hold or confirm APIs directly. | Server-managed allocation order. |
| Forging priority tier | Sending tier, priority, or approval fields directly. | Allocation by verified entitlement. |
| Concurrent execution | Multiple requests simultaneously see available quota. | Total resources and subject quota. |
| Splitting operations | Each request stays below threshold while total exceeds cap. | Cumulative limits at the proper scope. |
| Repeating return actions | Sending cancel repeatedly to inflate available slot count. | Resource conservation. |
| Abusing admin paths | Granting slots via imports, jobs, or internal APIs. | Shared budget and limits across all write paths. |

One common risk is **Sybil**: a party creates or controls multiple identities to obtain a larger share. It cannot be fully solved by per-account quotas alone if accounts can be created without bounds.

IP addresses, devices, or contact details can aid correlation detection, but do not always equate to a single subject. Many legitimate users may share a network; one abuser may rotate IPs. Define which signals merely assist risk scoring, which actually enforce quotas, and how false merges are handled.

Security statements must be honest: the system enforces limits against the types of identities it can verify, within the scope of deployed data and linkage policies.

## 6. Translating fairness into invariants

For a fixed-capacity campaign, define:

- `C`: total allocatable slots.
- `R`: remaining free slots.
- `H`: currently held slots.
- `F`: confirmed slots.
- `H_s`, `F_s`: held and confirmed slots for subject `s`.
- `L_s`: subject limit per policy.

Invariants at commit time:

```text
I1. R >= 0, H >= 0, F >= 0
I2. R + H + F = C
I3. For all s: H_s + F_s <= L_s
I4. H = sum(H_s) and F = sum(F_s) within the same scope
I5. Each reservation transitions out of HELD only once
I6. Creating a reservation must originate from a valid granted allocation turn
```

I2 assumes no operations alter total capacity. If adding slots, withdrawing slots, or setting aside dedicated pools, extend the model and checks accordingly rather than silently mutating counters.

For the policy of three new reservations per 10-minute sliding window:

```text
Number of accepted new reservations created by s
in (now - 10 minutes, now] <= 3
```

Canceling or expiring returns the slot but must not erase history of the reservation created in this window. If each cancellation erased frequency trails, users could reserve–cancel repeatedly to bypass the policy.

### 6.1. Safety invariants and liveness objectives

Conditions like "never exceed quota" and "never double-allocate" are safety properties: bad things must not happen.

Fairness also has a liveness dimension: eligible users get a chance to be considered and are not indefinitely locked out by a single group under defined load assumptions.

A system that rejects every request may violate no quotas, yet fails allocation goals. Therefore combine:

- Data invariants to block over-allocation.
- Queue/scheduling policies to decide who is considered next.
- Monitoring wait times and service rates to detect starved groups.

One cannot prove all of fairness with a single database constraint.

## 7. Scoping quotas to the right subject and boundary

### 7.1. Per-account quota is not necessarily per-customer quota

If the policy literally states "two slots per account," per-account quotas may fit. If the policy states "two slots per customer," accounts must map to an appropriate customer identifier.

```text
authenticatedAccount
    → verified membership / profile
    → allocationSubjectId
    → campaign quota
```

`allocationSubjectId` must be established from server-verified data. Callers must not supply a different ID to get a fresh quota.

In multi-tenant systems, the key might be:

```text
(tenantId, campaignId, allocationSubjectId)
```

However, keys must match the contract. If the limit is campaign-wide across tenants, adding `tenantId` to the key as an independent partition can accidentally multiply the limit. Conversely, merging organizations entitled to separate quotas is also wrong enforcement.

### 7.2. Quotas must count pending occupancy

Counting only confirmed items misses resources currently tied up:

```text
Policy: maximum 2 slots per subject.

Wrong:
  confirmed_s + requested <= 2

Required in this model:
  held_s + confirmed_s + requested <= 2
```

Similarly, processing limits must count currently running jobs if the goal is capping concurrent worker occupancy. Counting only finished jobs does not protect capacity currently in use.

### 7.3. Changes to identity, eligibility, or limits

Define what happens when:

- Two accounts merge into the same customer.
- A customer changes organization or switches tenant.
- A subject loses participation eligibility.
- Quotas shrink while a subject holds valid reservations.

For example, merging two profiles that already received two slots each can yield four slots total for the new combined subject. Counters should not reset by default. Transition rules, reconciliation, or exception handling are needed.

If the system allows old entitlements to remain valid, state that as a scoped policy exception rather than claiming the new limit invariant holds unconditionally across all historical data.

## 8. A reservation is a time-bounded right of occupancy

Reserving moves resources from free supply into temporary allocation. During that time, others cannot receive those same resources.

```mermaid
stateDiagram-v2
    [*] --> HELD: Grant valid reservation
    HELD --> CONFIRMED: Confirm before deadline
    HELD --> CANCELLED: Valid subject cancellation
    HELD --> EXPIRED: Reclaim upon expiration
```

Terminal states must never be processed again as if the reservation were still active.

| Transition | Resource changes |
| --- | --- |
| Create reservation of `q` slots | `R -= q`, `H += q`, `H_s += q` |
| Confirm reservation | `H -= q`, `F += q`, `H_s -= q`, `F_s += q` |
| Cancel/expire reservation | `H -= q`, `R += q`, `H_s -= q` |

The table assumes canceling after confirmation is a separate workflow. If the product supports it, explicitly define its impact on cumulative quotas, entitlements, and whether the resource returns to sellable/allocatable supply.

### 8.1. Time must have a trustworthy source

The server sets `expiresAt`; the client merely displays remaining time. A browser countdown timer is not an expiration mechanism.

Boundaries must be specified, for example:

```text
Can confirm when trustedNow < expiresAt.
Expired when trustedNow >= expiresAt.
```

The time source must be consistent with where state transitions are decided. When a transaction waits long for a lock, use an appropriate timestamp after acquiring the lock; do not accidentally use a stale timestamp captured before waiting.

### 8.2. Logical expiration differs from returned to inventory

A record with `expiresAt` in the past has not necessarily been reclaimed by a worker yet. If the system still counts it in `H`, another path must not simultaneously treat it as free.

Options include:

- Workers transition `HELD → EXPIRED` and update counters atomically.
- The allocation path proactively reclaims expired holds under the same protocol.
- Compute available supply using another model with equivalent consistency guarantees.

Do not mix calculations so an expired hold gets added back twice.

### 8.3. Concurrent confirmation and expiration

Two tasks can race on the same reservation:

```text
T1: subject confirms
T2: worker reclaims expired hold
```

Only one valid transition out of `HELD` commits. Reservation state and counters must update in the same transaction.

If T2 reclaimed first, T1 must not proceed to confirm based on its earlier read. If T1 confirmed validly, T2 must not return those slots to free supply.

## 9. Coordinating queues, quotas, and transactions

An analyzable architecture for this example is:

1. API accepts queue join requests.
2. Server maintains at most one active queue entry per subject per campaign.
3. Allocator selects the next eligible entry per policy.
4. Inside a protected grant decision, server re-checks eligibility, quota, frequency, and remaining slots.
5. Server creates reservation, consumes queue entry, and records outcome.
6. Client may only confirm reservations granted to themselves.

Internal reservation-granting APIs must enforce the same rules. If callers can invoke that API directly and skip turn evaluation, the queue becomes merely a UI component.

### 9.1. A queue ticket is not yet an allocated resource

A signed queue token helps prove the server issued the token. It still must bind to:

- Subject and campaign.
- Usage scope.
- Expiration and turn identifier.
- Used/unused status or equivalent replay prevention.

A signature does not itself prove it is your turn, quota remains, or slots remain. The final grant decision must still evaluate current conditions.

State clearly when ordering applies: admitting requests, selecting who gets a reservation, or completing confirmation. Issuing tickets sequentially and then letting all clients race may preserve ticket-issue order without preserving resource-allocation order.

### 9.2. Illustrating atomic reservation grant

In a shared-database model, this can be structured as:

```text
Begin transaction:

  Establish/read valid allocation turn from queue.
  Lock records in consistent application order.
  Load inventory and usage for the exact subject.

  Verify:
    subject is still eligible;
    it is their turn per policy;
    requestedQuantity is a positive integer within allowed bounds;
    new reservations in window have not hit limit;
    freeUnits >= requestedQuantity;
    heldBySubject + confirmedBySubject + requestedQuantity <= quota.

  Update inventory.
  Update subject usage.
  Create reservation with server-set expiration.
  Mark turn as granted and record frequency limit history.
  Write idempotency / outbox results if applicable.

Commit.
```

Creation, confirmation, cancellation, and expiration paths must coordinate on the same locking/update protocol. Consistent locking order lowers deadlock risk; the application still needs transaction error handling with bounded retry policies.

If the queue, eligibility, or quota lives in a separate service, a local database transaction does not guarantee atomicity across all those components. Scoped grant tokens, budget reservations/leases, or a single final decision authority must be designed depending on assurance needs.

### 9.3. Conditional update example

The SQL below illustrates only two counters. It assumes the application has established the right subject, checked the allocation turn, and executes the remaining steps in the same transaction:

```sql
UPDATE campaign_subject_usage
SET held_units = held_units + :quantity,
    version = version + 1
WHERE campaign_id = :campaign_id
  AND allocation_subject_id = :subject_id
  AND :quantity > 0
  AND held_units + confirmed_units + :quantity <= :trusted_quota;

UPDATE campaign_inventory
SET free_units = free_units - :quantity,
    held_units = held_units + :quantity,
    version = version + 1
WHERE campaign_id = :campaign_id
  AND :quantity > 0
  AND free_units >= :quantity;
```

The application must:

- Ensure each statement affects exactly one row; otherwise roll back everything.
- Create the reservation and update the queue turn in the same transaction before committing.
- Use quota from server-established policy, not the request body.
- Define unique keys on inventory rows and usage rows; counters need `NOT NULL` and suitable non-negative constraints.
- Handle cases where the usage row does not exist yet without creating two counters for the same subject.
- Prevent integer overflow and out-of-bounds quantities.
- Ensure this update order aligns with the locking protocol of all other write paths.

Two standalone `UPDATE` statements are not the entire fairness mechanism. They preserve their part of the invariants only when properly coordinated with transactions, identity, queues, and reservation lifecycle.

If every grant locks the same inventory row, decisions serialize more easily, yet that row becomes a contention hotspot. When optimizing via sharding or pre-allocated budgets, ensure total sharded budgets never exceed capacity and global quotas are not multiplied by shard count.

## 10. Idempotency and rate limiting protect different aspects

### 10.1. Idempotency prevents retries from creating extra grants

A client loses the response after a reservation was created. Resending the same request must return the status/result of the same reservation per contract instead of creating a new one.

A design must specify:

- Key scope, e.g., campaign, subject, and operation type.
- Content fingerprint to reject the same key with a different quantity.
- Handling two requests with the same key arriving concurrently.
- Retention period and behavior once records expire.
- Permission checks before returning stored results.

Resubmission must not automatically extend `expiresAt`. If the old hold already expired, the response must reflect that state; a new hold request must be evaluated as a fresh turn per queue and limits.

Callers can rotate keys, so idempotency never replaces per-subject quotas, frequency caps, or total limits.

### 10.2. Rate limiting does not decide who deserves a slot

Rate limits reduce load and hinder automation, yet:

- A single request can still ask for an oversized quantity without business validation.
- Multiple accounts or IPs can split load to stay under thresholds.
- IP-based limits can penalize legitimate users sharing a network.
- Two requests within limits can still exceed quota together if concurrency is mishandled.

Distinguish technical limits at the API gateway from accepted reservation-creation caps. Retrying the same operation should not inadvertently consume additional business creation quota, even though it may still be subject to technical traffic limits.

Time windows must also be clear: fixed windows can allow a burst near the end of one window and another right at the start of the next. If policy says "in any rolling 10-minute period," a counter resetting on 10-minute boundaries does not express the same rule.

## 11. Limits across secondary flows and external systems

### 11.1. Every entry path must share the same budget

Users may reach resources via the app, partner APIs, imports, admin panels, or internal jobs. If each path keeps an independent counter, total allocated shares can exceed policy even when each path enforces a quota.

A slot-granting action should have explicit provenance:

```text
campaignId
allocationSubjectId
reservationId / operationId
quantity
policyVersion
admissionReference
createdBy / serviceIdentity
createdAt
```

Admin tools should not implicitly add slots beyond capacity. Where exception privileges exist, explicitly model the exception type, authorized actor, budget source used, and impact on queued entries.

### 11.2. Shared services need cross-tenant fairness

Quotas inside one tenant do not stop that tenant from occupying all workers across the whole system. Simultaneously needed may be:

- Total capacity limit.
- Per-tenant limit or capacity share.
- Per-subject limit within a tenant.
- Borrowing and reclamation mechanisms for unused capacity, if policy allows.

These are distinct limit layers. Across multiple instances, per-instance local quotas can multiply. Coordination or budget partitioning is needed so totals remain accurate.

Similarly, if callers can self-declare a job type as "lightweight" while submitting expensive workloads, job-count quotas can be abused. Cost classification must be verified or measured/bounded appropriately.

### 11.3. Payments can alter the reservation model

The initial example treated confirmation as an internal transition with a definite outcome. If confirmation calls a payment partner, a confirming or pending-outcome state must be modeled:

```text
HELD → CONFIRMING → CONFIRMED
                 → RELEASED, when confirmed safe to release
```

During `CONFIRMING`, slots must remain counted as occupied under the chosen model. Never auto-release merely on an HTTP timeout if the partner may have captured funds.

If released too early, someone else may receive the slot; later the old transaction confirms successfully and the system lacks stock to fulfill its obligation. If held forever without reconciliation, resources stay stuck and reduce fairness for waiting users.

Stable operation IDs, retry/reconciliation workflows, operational deadlines, and exception handling paths are required. A local database transaction cannot undo payment effects in an external system.

## 12. Measuring fairness without confusing it with traffic volume

Blocked request counts are not enough to conclude resources were shared fairly. A system can block huge bot traffic yet still let a small group seize nearly all successful allocations.

Useful metrics:

| Metric | What it detects | How to interpret |
| --- | --- | --- |
| Held and confirmed slots per subject | Resource concentration, quota violations | Use correct allocation identity and campaign scope. |
| Wait time by policy group | Starved or over-prioritized groups | Compare across groups under sufficiently similar conditions. |
| Expired hold ratio by subject/group | Holding without intent to complete | Investigation signal, not automatic proof of fraud. |
| Create–cancel–recreate frequency | Alternating hoarding | Distinguish new operations from retries of the same operation. |
| Received capacity share vs. weight | Skew in contract-shared services | Evaluate when groups actually have demand and equal cost units. |
| Age of eligible queued entries | Skipped entries or starvation | Exclude withdrawn entries or those no longer eligible by policy. |
| Inventory vs. reservation ledger drift | Counting errors or double returns | Reconcile over data of the same scope and consistent snapshot. |
| Holds stuck awaiting external results | Hung resources | Correlate with operation and reconciliation jobs. |

When checking conservation equations across multiple tables, read from a consistent snapshot. Reading tables at different instants while the system mutates can trigger false drift alerts.

Audits should record grant/deny decisions, reason codes, subject, campaign, quantity, policy version, and operation ID. Logs do not replace constraints or state transition controls, yet they explain why a subject received resources.

Identity data and risk signals require clear usage scopes. Accidentally merging multiple people into one subject can also cause fairness policies to be enforced wrongly.

## 13. Testing allocation abuse scenarios

Every test should verify both responses and side effects: reservation state, campaign-wide counters, subject usage, queue entries, and external events/effects if any.

| Scenario | Action | Outcome to preserve |
| --- | --- | --- |
| Direct quota overrun | Subject with two slots requests one more. | Not granted; inventory not decremented. |
| Omitting held portion | Holding two unconfirmed slots, requests another. | Limit counts held portion too. |
| Rotating idempotency keys | Same subject sends multiple fresh keys. | Quotas and frequency limits still apply. |
| Retrying same key | First response lost, resends same content. | Same reservation/operation; does not raise quota usage or extend TTL. |
| Same key, different quantity | Changes from one to two slots in payload. | Reject conflict per contract, creates no new effect. |
| Quota race | Subject has one slot left and sends two concurrent requests. | Total granted does not exceed quota. |
| Last-slot race | Two subjects request the final slot simultaneously. | At most one granted; no negative counts. |
| Concurrent confirm and expire | Two threads transition the same reservation. | Only one valid transition; resource never both confirmed and returned. |
| Repeated cancellation | Sends multiple cancels for same reservation. | Returns resource at most once. |
| Extending hold time | Rapid retries near expiration. | Old deadline never automatically resets. |
| Repeated reserve–cancel | Creates three holds then requests again in same window. | Cannot bypass creation cap via cancellation or expiration. |
| Window boundary | Sends closely on both sides of timestamp boundary. | Behavior matches published sliding window. |
| Queue bypass | Calls hold-grant API directly. | Not granted without valid allocation entitlement. |
| Queue ticket replay | Reuses consumed ticket or transfers ticket to another subject. | Creates no new allocation outside policy. |
| Multiple accounts, known subject | Uses two accounts linked to same customer. | Shares single quota per policy. |
| Fake priority tier | Sends tier or priority from client. | Does not alter authoritative priority. |
| Alternate grant paths | Uses import or admin tool. | Shares same budget or explicitly controlled exception. |
| External system timeout | Partner may have succeeded without response. | Never re-grants slot to someone else without sufficient basis to release. |

### 13.1. Concurrency tests must force interleavings

If a bug lies in "both read available quota," the test suite should use synchronization barriers so two threads reach that phase together before continuing. Firing two requests back-to-back quickly does not reliably reproduce race conditions.

Guarantees around locks, conditional updates, and unique constraints must be tested at the integration level with a real database. Mock repositories do not prove two competing transactions preserve invariants.

Rollback testing is also needed: injecting a failure after updating usage but before creating the reservation must cancel all uncommitted changes.

### 13.2. Testing timing and liveness

Controllable clocks can be used in tests to evaluate:

- Immediately before, exactly at, and immediately after `expiresAt`.
- Request waiting on a lock until the reservation expires.
- Reprocessing the same expired entry.
- Expiration worker pausing and resuming.
- Priority entries arriving continuously while normal groups wait.
- A tenant borrowing capacity when the owning tenant begins having demand.

Verify not only "no wrong grants," but also that the allocator continues considering eligible entries per policy when serving capacity is available.

## 14. Example analysis from requirement to mechanism

Initial requirement:

> Maximum two slots per customer, first-come first-served, do not let one person hoard all spots.

Translated into an evaluable design:

| Specific requirement | Corresponding mechanism | Test evidence |
| --- | --- | --- |
| Two slots per verified customer | Map account to allocation subject; shared campaign quota. | Two accounts under same subject receive at most two total. |
| Count occupied share | Usage includes held plus confirmed. | Unconfirmed holds still cannot exceed quota. |
| Never exceed 100 slots | Inventory and reservations updated atomically. | Concurrent requests for last slot never exceed capacity. |
| Evaluated in valid server turn | One active queue entry per subject; grant bound to turn. | Cannot bypass or replay used turn. |
| Hold at most 120 seconds | Server-set deadline; never reset on retry. | Resubmission does not prolong occupancy right. |
| No infinite reserve–cancel | Cap new reservations in sliding window. | Cancellations do not erase consumed history. |
| Never double-credit back | Conditional terminal transition in same transaction as counters. | Repeated cancel/expire never inflates free supply. |
| No orphaned hung resources | Workers, reconciliation, and state-age metrics. | Transient errors have verified recovery paths. |

This design does not prove every customer has equal real-world opportunity. It proves the specific properties to which the system committed. If the goal is reducing network latency or arrival-timing advantages, consider a different allocation policy, such as collecting entries over a window and selecting by published rules.

## 15. Applied exercise

A system has 50 consultation slots, at most one slot per account. Reservations last 15 minutes. A retry endpoint refreshes the expiration. The expiration worker simply adds back to free slots without checking current status. Users can create multiple accounts.

Answer:

1. Is the policy limiting by account or by customer? Which goal does the system have enough data to enforce?
2. What occupancy advantage do retries create?
3. What happens if confirmation and the expiration worker run simultaneously?
4. Which invariants are needed for total resources and quotas?
5. How must queue admission and reservation grant paths be linked?
6. Pick two metrics to detect bulk hoarding and one way to examine them without concluding every expiration is fraud.

Self-assessment hints:

- Recognize that per-account quotas do not automatically become per-person quotas.
- Never allow retries to arbitrarily extend occupancy rights.
- Every return must bind to a valid state transition occurring at most once.
- Accept that rate limiting, quotas, queues, and subject identification solve distinct parts of the problem.
- Test concurrency and timing via final persisted data, not just HTTP status codes.

## 16. Key takeaways

Fairness of allocation begins with an expressible policy: **what resource is shared, for which subjects, in what order, within which scope, and under what limits**.

Protecting total quantity alone is insufficient. The system must also prevent one subject from seizing more than their share via multiple requests, multiple identities, or multiple entry paths. Quotas must accurately count occupied shares; reservations need an explicit lifecycle; idempotency must preserve the same effect across retries; transactions must conserve counters under contention.

Objectives around wait times and fair consideration require queues/scheduling paired with proper operational metrics. A measure is considered to protect fairness only when it connects directly to a concrete allocation rule and observable test evidence.
