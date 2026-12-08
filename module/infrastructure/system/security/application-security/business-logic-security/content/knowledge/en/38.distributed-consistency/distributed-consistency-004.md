# Distributed conflict resolution

## 1. Data convergence is not enough to protect business logic

In a distributed system, multiple processes or regions can process changes based on different data snapshots. **Distributed conflict resolution** is the practice of detecting and deciding how to handle those competing changes: accepting one change, rejecting a stale change, merging per rules, waiting for coordination, or escalating to separate business handling.

For business logic security, outcomes do not merely need to match across all replicas. They must also preserve permissions, state-transition conditions, and limits such as not overselling inventory or not using an approval multiple times.

Running example: two regions both see 10 units remaining for an item. Region A confirms selling 6, and Region B also confirms selling 6. After synchronization, everywhere may calculate 12 sold and -2 remaining. Data has converged, yet the invariant "only confirm quantities backed by valid inventory reservations" has been broken.

Another example: Replica A receives a permission-revocation command, while Replica B receives a profile update based on stale data. If the merge restores the entire user record from B, the revoked permission may reappear. A profile edit then becomes an unauthorized permission-restoration path.

Conflict resolution begins by defining **what is permitted to contend** and **what must be arbitrated before producing side effects**.

## 2. Types of conflicts to distinguish

| Type | Example | Why it matters |
|---|---|---|
| Same field, different values | Two regions concurrently edit a product's price | Cannot keep both active prices without a business rule |
| Different fields sharing an invariant | One place changes quantity, another changes limit | Combining fields can create an unvalidated combination |
| Competing state transitions | One place cancels an order, another confirms dispatch | Final state must reflect both conditions and side effects that occurred |
| Duplicate effect creation | Two workers reuse one approval to issue vouchers | Two records with different IDs can still be two effects of one intent |
| Update after deletion or revocation | Stale replica resends disabled account data | Can resurrect a removed object or revoked permission |
| Duplicate or out-of-order messages | Stale event arrives after newer event | Can regress state or replay side effects |
| Loss of processing ownership | Stale worker keeps writing after ownership transferred | Locks or leases are no longer enough to protect the effect boundary |

Some of the phenomena above are delivery or coordination failures rather than two independent updates. Nevertheless, they can produce the same business consequences, so designs must address both duplicate-operation detection and contention between distinct operations.

Do not look solely for "two requests modifying the same row." An invariant can span multiple rows, multiple tables, or multiple services. Two transactions updating two different rows can still jointly breach a shared quota.

## 3. Defining invariants and decision authority

### 3.1. Expressing invariants in business terms

For a sales workflow, you can define:

1. Every order confirmation must bind to a valid reserved inventory quantity.
2. Total allocated selling rights must not exceed sellable stock.
3. One ordering intent must not be executed multiple times merely due to retries or changed delivery identifiers.
4. All adjustments to price, quantity, and beneficiary must fall within the approved scope if policy requires it.
5. Permission revocation commands must not be overwritten by a stale profile record.
6. Compensation or manual handling must preserve history and not create duplicate side effects.

Invariants guide coordination boundaries. You do not need to force all data in the system to be written globally synchronously just because one field has conflicts; however, places creating side effects dependent on the same limit must be protected by an appropriate model.

### 3.2. Identify the authority for each decision

Specify which component has authority to decide available stock, current permissions, approval state, and operation outcomes. Read replicas, caches, or summary tables do not automatically possess authority to confirm a sensitive change merely because they return data quickly.

For example, the UI may display stock from a read replica, yet order confirmation must verify at the authoritative reservation boundary. Stale display data must result in explicit acceptance or rejection behavior, never be treated as a guarantee that stock was held.

If two regions are both permitted to accept the same kind of change while disconnected, explain why those changes still uphold invariants. Simply saying "we will merge later" does not answer this question.

## 4. Detecting conflicts via revisions and causality

### 4.1. Revisions managed by the authoritative source

For an object with a unified write arbiter, clients can pass `expected_revision`. The server updates only when the current revision still matches the command's precondition.

Illustrative SQL reserving inventory in an authoritative warehouse:

```sql
UPDATE inventory
SET available = available - :quantity,
    reserved = reserved + :quantity,
    revision = revision + 1
WHERE tenant_id = :trusted_tenant
  AND sku = :sku
  AND revision = :expected_revision
  AND available >= :quantity;
```

The server must validate that `quantity` is positive within allowed bounds, verify permissions, and define stock quantities per business rules. An updated row count other than 1 means reservation did not succeed; do not proceed to confirm the order as if stock were held.

The reservation record, operation identity, and quantity update must share a transaction when they form one local atomic effect. The SQL statement only illustrates the conditional check-and-write point; it does not resolve effects in a separate database.

### 4.2. Local revisions do not create a global order

If two regions independently increment revisions from the same baseline, both can produce revision 12 with different contents. Equal numbers do not prove identical history, and picking the larger number does not resolve a conflict between two branches.

Causality-tracking mechanisms can distinguish an update derived from an earlier one from two concurrent updates. For instance, version vectors can represent two branches where neither dominates the other. However, detecting "concurrent" still does not decide which branch is business-wise allowed to win.

Do not use client-supplied timestamps as authoritative ordering proof. Callers can send future timestamps to make their changes win indefinitely. Even server-generated timestamps suffer from clock skew and cannot substitute for permissions or approval preconditions.

### 4.3. Checking the full group of data holding an invariant

A per-row revision does not automatically prevent multi-row conflicts. For example, two approvers concurrently remove themselves from a group while the invariant requires at least one authorized approver to remain. Each transaction modifying a different row can still leave the group with zero approvers.

Place boundaries on aggregates, coordination records, isolation levels, or constraints suited to the DBMS and the invariant. Do not assume every transaction checking per-row revisions is safe under all concurrent execution schedules.

## 5. Choosing strategies by change semantics

| Strategy | Suitable when | Constraints to respect |
|---|---|---|
| Reject changes based on stale version | Caller must re-read or re-confirm | Do not silently bump revision and resubmit old payload unconditionally |
| Re-execute command on new state | Command has clear semantics and can be re-evaluated | Must preserve identity, permissions, invariants, and approval scope |
| Automatic merge | Changes are genuinely domain-compatible | Different fields do not imply independence |
| Arbitrate order at an authority | Sensitive effects need a unified decision | Must handle connection loss, retries, and stale reads |
| Pre-allocate execution rights | Limits can be partitioned into non-overlapping shares | Do not mint extra rights during transfers, recovery, or reallocation |
| Escalate to business/manual handling | Irreversible effects occurred or insufficient evidence | Needs explicit states, decision permissions, and audit trail |

No single strategy fits every field. UI theme colors can pick a value using a simple policy; admin permissions, approved prices, and committed stock require stronger rules.

## 6. Why does last-write-wins easily break business rules?

Last-write-wins, commonly written LWW, picks a value according to a defined write order. With a deterministic tie-breaker, replicas can pick the same result. That does not prove the chosen result is valid.

### 6.1. Lost updates and hidden side effects

Two regions both read stock 10, each sells 6 and writes `available = 4`. LWW may pick one of the two values `4`. The number looks non-negative, yet the system confirmed a total of 12 units. Picking one snapshot does not erase commitments already sent to customers.

For total quantities, switching to a mergeable counter can accurately show 12 sold. Yet an accurate count still fails to fix having committed beyond the limit of 10.

### 6.2. Permissions and state are not arbitrary values

Suppose operation A revokes admin rights, while operation B updates a phone number based on a stale record that still contains admin rights. If B writes the whole record and wins, editing a phone number can restore privileges.

Necessary countermeasures include separating commands by intent, allowing edits only to permitted fields, and using explicit contention policies for permissions. Never let a resolver treat an entire stale DTO as authoritative to re-grant rights.

A revocation-wins policy can be a conservative choice when merging permissions, yet it does not undo actions previously permitted by a stale replica. If the business requires revocation to take effect at execution boundaries, authorization checks must rely on an authority or a permission-versioning mechanism meeting that requirement.

### 6.3. Timestamps do not replace approval

Do not pick the higher price, lower price, higher enum ordinal, or newer-timestamp record as a default rule for every conflict. A newer price might still be unapproved; `SHIPPED` does not automatically beat `CANCELLED` merely by being assigned a larger integer.

If using LWW for a low-impact attribute, explicitly document that it is a policy accepting loss of a change and ensure that attribute carries no sensitive permissions or invariants.

## 7. Automatic merge and CRDTs: valid within what scope?

### 7.1. Field-level merge still needs cross-field checks

Two users editing two different fields can merge if the changes are business-independent. Yet editing street address and postal code from two different snapshots can yield an invalid address. Similarly, changing quantity and unit price separately can exceed an approved total.

A resolver must verify:

1. Does each change have a valid origin and authorization?
2. Which baseline conditions were the changes based on?
3. Does the resulting combination uphold all relevant invariants?
4. Does merging expand the approved scope?
5. Have any side effects already occurred that the merged state cannot adequately represent?

If evidence is insufficient, leave the conflict explicit or require a fresh decision. Do not accept a combination merely because fields can be concatenated syntactically.

### 7.2. CRDTs guarantee convergence within their chosen model

CRDTs are a class of data structures designed so updates and merges satisfy conditions enabling convergence within their model. They are useful for certain sets, counters, or states with clear merge semantics.

However, "mergeable" does not mean "preserves all business constraints." A counter accurately summing two sales can still exceed inventory. A set containing both redemption IDs can still violate a single-use coupon rule.

A useful design test: if two replicas are each valid in isolation, does merging them always yield a valid state under the invariant? If the answer is no, you need coordination, restricted update rights, or a different model; adding CRDTs alone does not solve that constraint.

### 7.3. Deletion, revocation, and tombstones

Deletion in one place competing with stale updates elsewhere needs an explicit policy. Purging all traces too early allows stale replicas or messages to resurrect objects.

A tombstone is a minimal marker indicating an object or state was removed per policy. Retention duration must account for old replicas and jobs returning. You cannot purge all evidence and still guarantee indefinite recognition of a forgotten old record.

Add-wins or remove-wins policies may fit specific set types, yet must be chosen per business semantics. Re-granting a permission after revocation typically requires a new authoritative command, not merely the merge output of stale data.

## 8. Enforcing limits before side effects: coordination or pre-allocation

### 8.1. A single arbiter for sensitive invariants

Reservations and sales confirmation can be placed at a logical authority. That authority can be deployed as a cluster with replication and consensus decisions; it does not have to be a single process.

When the arbiter is unreachable, the system must choose appropriate behavior: hold orders pending, reject confirmation, or allow execution only within pre-granted rights. Never let two sides independently confirm the same resource slice hoping a merge will fix it later.

Meanwhile, an authority must also guard against retries and concurrent writes. Routing all requests to one service does not automatically guarantee atomicity if the service still performs "read quantity then write back" without proper constraints.

### 8.2. Pre-allocating bounded consumption rights

For some domains, selling rights can be partitioned so regions process locally without contending for the same resource slice. For example, 10 total units allocated as 6 selling rights in A and 4 in B.

- A confirms only within A's remaining rights.
- B confirms only within B's remaining rights.
- Unused rights, used rights, and in-transit rights must be accounted for consistently.
- If B wants to sell 6, it must request more rights or wait; it must not treat a global inventory snapshot of 10 as a fresh budget.

This is commonly described as an escrow or pre-allocated update-rights model. It trades regional acceptance capacity to preserve the global cap, rather than letting all regions consume freely.

### 8.3. Transferring and reclaiming allocations also require arbitration

When moving one unit from A to B, you must not credit B first while letting A continue using that unit due to a timeout or stale-replica recovery. A transfer protocol with identity, state, and a guarantee that both sides never hold active rights concurrently is needed.

When a region loses connectivity, do not assume you can reassign all remaining recorded rights in that region to another region. The isolated region may still be selling within its granted budget. Reclaiming or transferring rights must be proved effective under the chosen model.

Not every invariant can be partitioned this way. A single-use approval or a permission-revocation decision may require a dedicated arbitration point rather than splitting into budgets.

## 9. Retrying commands on new state without exceeding authority

### 9.1. Intent-based commands beat overwriting snapshots

Rather than sending an entire object with `status`, `price`, `owner`, and stale fields, express intent via scoped commands: reserve an item quantity, request cancellation, or propose a price change.

A command can include:

```text
operation_id
business_intent_id
entity_id
expected_revision
command_type
business-meaningful parameters
approval_reference if needed
```

Tenant, permissions, and authoritative data must be determined on the server. Clients must not turn `approved=true` or a priority level in a request into authority to win conflicts.

### 9.2. Retries must re-evaluate preconditions, not just swap revisions

Conceptual flow:

```text
receive command and authenticate principal
look up existing outcome by operation identity

if a fresh execution of the command is needed:
    read authoritative state
    verify current permissions and relevant invariants
    verify baseline conditions and approval scope
    write conditionally in appropriate transaction

if a conflict occurs:
    re-read state or return re-confirmation prompt
    auto-retry only if command semantics remain valid
    preserve identity so no extra side effect is created
```

For example, reserving 2 additional units can be re-evaluated against updated stock if permissions and quantity still suffice. However, a command accepting a 500,000 quote must not silently turn into accepting a 600,000 quote just to make the retry succeed.

If changes after a conflict alter amount, beneficiary, quantity, or approved content, re-confirmation/re-approval policies apply. Do not use an internal resolver's privileges to expand a command the caller lacked permission to issue.

### 9.3. Distinguish replaying outcomes from executing new commands

An already-succeeded operation can return the old result to an authorized caller without executing the side effect again. An operation with an unknown outcome requires reconciliation before deciding to retry.

Network errors after commit do not prove failure. If the database committed while the response was lost, re-reading the revision and submitting a new operation ID can cause duplicate effects. Preserve the intent identity and check the operation log.

## 10. State machines, events, and worker authority

### 10.1. State-transition conflicts must account for side effects

Suppose an order is `APPROVED`. One command tries to transition to `CANCELLED`, another to `SHIPPING`. Conditional state/revision checks at the arbiter allow only one baseline transition to be accepted first.

The remaining command must be evaluated on the new state. If an outbound warehouse dispatch request already occurred, "cancel" may become a stop-shipment request or compensation workflow, rather than overwriting a status label.

Do not sort an enum and pick the largest status. A state machine must represent transition guards, permissions, pending states, and actual side-effect outcomes.

### 10.2. Duplicate and out-of-order events

Consumers must distinguish event identities used for redelivery detection from sequences/revisions used to understand contractual ordering. A UUID does not automatically express causal order.

If the contract provides contiguous sequences per aggregate, consumers can detect gaps, buffer within bounds, or resync from the authoritative source. Do not assume every system's revisions are contiguous, and do not skip gaps when intermediate events carry mandatory side effects.

Write the inbox event-recognition record and local effects in the same transaction when they must share the same fate. This prevents post-commit redeliveries from creating extra side effects, though it does not fix an event stream designed with flawed semantics.

### 10.3. Stale workers must not write with lost authority

Leases or distributed locks can expire while an old worker keeps running. A mechanism is needed for write destinations to verify current ownership, such as an increasing epoch managed by the authority and checked at every relevant write point.

Ownership handoff must ensure the old worker can no longer write under the chosen protocol; merely generating a new epoch in the new worker's memory has no effect if storage does not check it. For external services, this local mechanism also cannot recall already-sent calls, so identities and reconciliation remain necessary at external boundaries.

## 11. When manual decisions or compensation are needed

### 11.1. Represent conflicts as actionable records

A conflict case record can store:

| Information | Purpose |
|---|---|
| `conflict_id`, tenant, object | Identity and scope control |
| Operation IDs and fingerprints | Know which commands are contending |
| Baseline version and authoritative state | Understand preconditions each command relied on |
| Related permissions/approvals | Define bounds on what a decision may execute |
| Confirmed effects and unknown effects | Avoid picking one value and forgetting what already happened |
| Handling state and revision | Prevent two operators from resolving the same case contradictorily |
| Decision, actor, and outcome | Traceability and retry support for resolution actions |

Case records do not necessarily need to copy all sensitive request data. Retain sufficient evidence within the scope handlers are authorized to read.

### 11.2. Keep pending states meaningful

States like `CONFLICT_PENDING` or `MANUAL_REVIEW` can signal a decision is needed. Yet a pending label does not automatically freeze all effects: relevant write paths must enforce the configured states or guards.

If independent fields remain editable, define the scope explicitly. Do not hold database locks across hours of human waiting; instead persist durable state and re-check revisions when applying decisions.

### 11.3. Resolution decisions are also privileged commands

Operators need permissions on the tenant, object, and action type. If changing prices or expanding quantities requires approval, the conflict-resolution path must not waive that condition just because it is an admin tool.

When applying a decision:

```text
begin transaction
    verify scope and current resolution authorization
    check conflict case and current data version
    establish resolution command identity
    verify invariants and approvals for the chosen option
    apply changes, record decision and event-publishing intent if needed
commit
```

If data changed since the operator viewed the case, re-evaluate; do not drop version checks to force the old choice to win. Submitting the same decision twice after a lost response must not create duplicate side effects.

### 11.4. Already-occurred effects require business compensation

If two orders were both confirmed or a parcel already shipped, picking one final record does not make the remaining effect vanish. Determine cancellation, adjustment, makeup delivery, or customer handling options per policy.

Compensation is a new business operation, with its own identity and current preconditions. It must be deduplicated and retain audit links back to the original effect. Do not reset balances or stock to an old snapshot because that can erase valid changes made afterward.

For external effects, pending or unknown states may exist. Outbox durably records intents within local transactions, yet does not create cross-system rollback. Monitor until sufficient evidence of outcomes exists or transition to appropriate handling workflows.

## 12. Conflict abuses to prevent

| Abuse or false assumption | Consequence | Control |
|---|---|---|
| Sending future timestamp to win LWW | Attacker's value overrides valid changes | Do not use client-asserted time as authority; verify permissions and semantics |
| Issuing two concurrent requests against same stock | Overselling or exceeding quotas | Arbitrate at reservation boundary or use pre-allocated consumption rights |
| Rotating nonces/operation IDs for same approval | Creates extra effects while each request looks new | Bind to business intent/approval, not just delivery identity |
| Submitting stale DTO after permission revocation | Restores old permissions or owners | Use intent-specific commands, restrict editable fields, and separate permission policies |
| Fetching new revision then resending entire stale snapshot | Overwrites newer changes via seemingly valid retry | Re-evaluate command and invariants, not just update `expected_revision` |
| Using resolver tool as a privileged bypass | Skips approvals or object-level permissions | Verify permissions and business preconditions on resolution decisions |
| Purging tombstones to save space | Old records or permissions resurrect during sync | Retention policy matching window for returning stale replicas/messages |
| Picking highest enum as final state | Treats as shipped or cancelled despite different real effects | Use state machines and effect evidence |
| Stale worker keeps writing after lease expiry | Overwrites new owner's results | Verify current write authority at effect-creation points |
| Resetting all conflicts and batch-replaying | Creates duplicate effects and loses evidence | Classify each operation, keep identities, and reconcile unknown outcomes |
| Letting two regions use same budget after disconnect | Double-spends allocated rights | Identified right-transfer/reclamation protocol preventing dual ownership |

Legitimate callers can also deliberately induce contention to probe limits. Therefore, never treat conflicts solely as rare network glitches. Decision conditions must live server-side and be enforced even when multiple requests arrive concurrently.

## 13. Testing correctness under contention

Tests should control execution schedules: have two workers read the same baseline, pause before writing, reorder messages, drop responses after commit, or expire leases while an old worker is still running. Do not just send two sequential requests and conclude contention is handled.

| Scenario | What to verify |
| --- | --- |
| Two commands with same `expected_revision` at one authority | Cannot both overwrite from one baseline; rejected command gets clear outcome |
| Two regions try to consume beyond total rights | Valid total commitments do not exceed protected budget |
| Each region respects local limit using global snapshot | Test catches broken shared invariant, never passes merely on convergence |
| Two transactions edit different rows of one invariant | Aggregate boundary/constraints still protect shared limit |
| Same intent, different nonce or operation ID | Does not create extra effects outside business scope |
| Price or quantity changes after approval | Retry does not silently expand approved content |
| Permission revocation racing profile update | Profile does not restore permissions; execution path enforces required permissions |
| Update racing deletion | Does not resurrect object violating policy |
| Client timestamp in the future | Does not automatically grant winning rights or skip preconditions |
| Merging two dependent fields | Resulting combination is validated, not just syntactically joined |
| Duplicate or out-of-order events | Does not regress state or replay effects; gaps handled per contract |
| Stale worker still running after ownership transfer | Cannot write with lost authority at protected points |
| Response lost after commit | Old operation is lookable; no ID swap to re-create side effect |
| Sales-right transfer times out between regions | Neither budget holds active rights simultaneously for the transferred share |
| Two operators handle same conflict case | Only valid decision for current version is applied |
| Compensation retried after crash | Does not reverse one effect multiple times |
| Restoring from stale data backup | Does not treat spent rights or live external effects as un-happened |
| Disconnection from authority | Waiting/rejection/pre-allocated scope behavior matches design |

Assertions must measure active effects, current permissions, total allocated rights, approval links, and dependency states. Every replica having the same checksum only proves they match at inspection time; it does not prove that content upholds invariants.

For scenarios with external side effects, tests must verify receiver-side references or simulations of that boundary. Local DB rollbacks in tests must not mask an external effect that already occurred.

## 14. Design example: two regions selling the same item

### 14.1. Faulty design

Both A and B snapshot `available = 10`. Each region confirms selling 6 and writes `available = 4`. After sync:

- LWW may report stock 4 while hiding one consumption.
- Additive counters may show 12 sold and -2 left, reflecting total effects yet failing to hold the cap.
- Relabeling one order `CONFLICT` does not recall confirmation notices sent to customers.

All three symptoms show the confirmation boundary must change, not merely the algorithm picking the final value.

### 14.2. Single-reservation-authority option

All sales confirmations require a reservation at the authority. Two requests consuming 6 contend on total 10; only one is eligible to reserve per protocol. The other must wait, reduce quantity if accepted by the user, or be rejected.

Each reservation binds to an ordering intent and operation identity. If the response is lost after commit, the client looks up the same operation instead of reserving another 6 with a new ID. Cancelling or expiring reservations also needs a state protocol so stock is not simultaneously released while the old order still confirms.

### 14.3. Pre-allocated selling-rights option

A receives budget 6, B receives 4. A can confirm 6 within its budget. B must not confirm a request for 6 when it holds only 4 selling rights, even if a replica once displayed total stock as 10.

If B needs 2 more, it must request a rights transfer or await coordination. When safe transfer cannot be proved, never self-credit budget. This is a chosen acceptance bound to preserve the invariant.

### 14.4. When an old bug already created two confirmed orders

Reconcile actual physical stock, reservations, warehouse dispatch effects, and customer commitments. Decisions to cancel, backorder, or adjust are conditional business operations, not picking one row to delete.

After remediation, keep links between contending commands, original effects, and compensating actions. That prevents retries, investigations, and late syncs from resurrecting handled effects.

## 15. Questions to answer before implementation

- Which invariants must always hold before producing side effects, and which tolerate temporary intermediate states?
- Where does decision authority reside, and are all write regions genuinely arbitrated together?
- Within what scope is a revision globally meaningful versus merely a local counter?
- Do two individually valid changes always merge into a valid state?
- Do retries preserve intent identity and re-verify permissions, baseline conditions, and approvals?
- How are revocations, deletions, or cancellations racing new updates handled?
- During disconnection, does the system wait, reject, or use pre-granted rights within what bounds?
- Where else can workers that lost authority and stale messages still produce side effects?
- How are irreversible or unknown-outcome effects reconciled and compensated?
- Do conflict-resolution tools prevent duplicate retries, verify versions, and retain audits?

Distributed conflict resolution must bind to command semantics, permissions, and side effects. Properly detecting contention, choosing suitable arbitration boundaries, and verifying outcomes against invariants lets data converge without turning merging into a bypass of business rules.
