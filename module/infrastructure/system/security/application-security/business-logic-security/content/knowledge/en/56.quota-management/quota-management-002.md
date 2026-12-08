# Quota allocation — Safe limit allocation

## 1. What is quota allocation?

**Quota allocation** is the process of allocating a portion of a limit from an authoritative source to an authorized subject: a tenant, group, project, user, or workload. It determines who may use up to how much of a resource, within what scope, and over what period.

For example, an organization is allowed up to 1,000 report generations per month. An administrator allocates 300 to project A, 400 to project B, and leaves 300 unallocated. Having permission to generate reports does not mean a user has permission to increase their project's share or grant another 1,000 runs to a new project.

In the **Quota Management** chapter of the `SECURITY_APPLICATION_SECURITY_BUSINESS_LOGIC_SECURITY` module, this lesson focuses on protecting allocation rules against business logic abuse: tampering with limits, claiming unauthorized quota sources, crossing object-level authorization boundaries, bypassing approvals, submitting duplicate requests, and exploiting concurrency to allocate beyond the budget.

Quota allocation differs from quota consumption. Allocation earmarks a budget for a subject; consumption records usage against that budget. The two processes are closely linked but require separate invariants, especially when reducing or reclaiming an allocated share.

After this lesson, you will be able to:

- Choose an allocation model matching the resource type and product policy.
- Express invariants between the source quota, allocated shares, and used or reserved amounts.
- Design authorization, transactions, and idempotency for granting or modifying limits.
- Handle quota transfers, period changes, and allocation across multiple services.
- Test scenarios involving duplicate grants, over-allocation, or improperly reclaiming actively used capacity.

## 2. Lock down quota type and unit before allocating

### 2.1. Not all quotas behave the same way

| Quota type | Quantity limited | Meaning when work ends |
| --- | --- | --- |
| Periodic cumulative quota | Total runs or volume allowed in a period | Consumed portion does not normally return |
| Concurrency quota | Number of active tasks or resources | Slots may be returned once the resource is confirmed stopped |
| Capacity quota | Total occupied storage/capacity | May be freed upon actual deletion or capacity reduction |
| Rate quota | Request volume in a window or admission rate | Depends on the chosen window model or throttling mechanism |

For instance, completing a report charged against monthly quota does not reset the used count to 0. Conversely, finishing a task can return a concurrency slot once the system confirms it is no longer running.

Do not take a concurrency slot's "return on expiration" mechanism and apply it directly to cumulative usage. Doing so can allow already consumed quota to be reused.

### 2.2. Full identifying key of a budget

A quota source is typically identified by dimensions such as:

```text
tenant_id + pool_id + quota_unit + period_id
```

The receiving subject also has a type and identifier, such as `PROJECT / project-A`. Exact dimensions depend on the product, but you must not omit attributes that affect entitlement to spend the budget.

Do not add 100 report runs and 100 GB of storage into 200 generic resource units. Nor should you treat unused quota from another tenant or a previous period as available budget if policy does not permit rollover.

A client may request a target subject, but the server must verify that the subject belongs to the right tenant and is eligible to receive that quota share. A `period_id` or plan name in JSON is not proof that the quota source exists.

## 3. Two commonly confused models

### 3.1. Hard allocation: budget is exclusively earmarked

With **hard allocation**, each granted share occupies part of the source budget. Until validly reclaimed or reduced, that share cannot be granted to another subject.

Example:

```text
Source: 1,000 runs / period
Project A: 300
Project B: 400
Unallocated: 300
```

Shares A and B are guaranteed by their earmarked budgets, subject to remaining product conditions. A having used zero runs does not automatically allow B to consume A's share.

### 3.2. Shared cap: child limits are not earmarked shares

Another model lets A have a cap of 700 and B have a cap of 700 while the entire organization may only spend 1,000 in total. A sum of child caps equal to 1,400 does not by itself prove over-allocation, because the caps are not two exclusively reserved budgets.

In this model, every consumption admission must protect both the child cap and the shared source total. Two requests must not together exceed the total of 1,000 just because each project remains below 700.

| Question | Hard allocation | Shared cap |
| --- | --- | --- |
| Does a child share occupy source budget upon grant? | Yes | Not necessarily |
| May sum of child shares exceed source? | No, by hard invariant | Yes, if policy allows |
| Is the child guaranteed its full granted share? | By earmarked budget | Not by default |
| What must be protected during usage? | Child budget and related conditions | Both shared source total and child cap |

Do not run checks for one model while advertising guarantees of the other. Subsequent examples use hard allocation for periodic cumulative count quotas, unless noted otherwise.

## 4. Invariants of the hard allocation model

### 4.1. Relationship between source and child shares

Assume the source is not spent directly and only grants to child shares:

```text
pool_limit = unallocated + SUM(committed_allocation_amount)
unallocated >= 0
committed_allocation_amount >= 0
```

`committed_allocation_amount` includes shares committed against the budget, including those pending activation or draining and not yet eligible to be returned. Do not sum only rows labeled `ACTIVE` and forget budget still held for orchestration.

If the source allows direct consumption or other earmarked holds, include those terms in the equation. Omitting one usage path makes totals look valid while actual resources have been promised multiple times.

### 4.2. Relationship inside a leaf child share

For periodic cumulative quota:

```text
allocated = used + reserved + available_to_use
used >= 0
reserved >= 0
available_to_use >= 0
```

- `allocated`: total budget earmarked for the subject in the period.
- `used`: amount consumed per product rules.
- `reserved`: amount held for accepted work not yet settled.
- `available_to_use`: amount still available to admit new work.

For example, if A is allocated 300, has used 120, and is reserving 30, then 150 remains available to use. To reduce A's share, the new limit must not be less than 150 in a model that disallows overdraft or quota debt.

The maximum immediately reclaimable amount is:

```text
maximum_reclaim = allocated - used - reserved
```

Merely being "unused" is not sufficient basis for reclamation, because `reserved` is also committed to ongoing work.

### 4.3. Do not double-count the same obligation

If a 1,000 source has earmarked 300 for A and 400 for B, the unallocated portion remains 300 even if A has used 120. Do not compute:

```text
unallocated = 1,000 - 300 - 400 - 120
```

The 120 used units are already inside A's 300 share. Subtracting them again double-counts and corrupts the budget.

Conversely, do not add 120 back to the source just because work completed. With cumulative quota, the consumed portion remains part of the period's obligation, not free capacity for reallocation.

### 4.4. Multi-level allocation

In an organization → group → project tree, each level must protect its budget against its direct children. Do not sum every row across all depths into one total, because a project's share is already contained within its group's share.

If an intermediate node only delegates downward, reducing its budget must also account for commitments made to its children. Do not inspect only aggregated usage, because a child might have zero usage yet still hold the right to admit work against its granted share.

Rules for leaf shares and rules for intermediate nodes must be defined separately when the schema supports multiple levels.

## 5. Quota grant permissions and approval boundaries

### 5.1. Permission to use does not equal permission to allocate

A member may be allowed to consume project quota without being allowed to raise the project limit. A project admin may allocate within their project without drawing budget from another group.

Authorization checks must determine:

```text
Who is making the request?
Which quota source is within their managed scope?
Does the recipient belong to the valid source and tenant?
Is the caller allowed to grant this quota type and amount?
Does the change exceed thresholds requiring approval?
```

Admin paths, imports, internal APIs, scheduled jobs, and support tools must all enforce these invariants. An "internal" label does not replace service authentication or object-level authorization.

### 5.2. Do not trust client-supplied limits and approvals

Dangerous fields if the backend accepts them directly in decisions:

```json
{
  "poolLimit": 999999999,
  "plan": "ENTERPRISE",
  "approved": true,
  "skipQuotaCheck": true,
  "tenantId": "another-tenant"
}
```

The server retrieves the source, unit, period, plan limits, and permissions from authoritative data. Target subjects in the request must have their relationships verified, not merely their ID existence checked.

If policy requires approval for quota increases, the approval evidence must bind to the exact source, subject, unit, period, and delta. Do not allow reusing an approval for 300 to grant 3,000 or applying it to a different project.

When data changes after approval, verify that the approval scope still matches. Simply storing `approved = true` on a multi-field mutable entity is not enough to protect the meaning of the decision.

### 5.3. Delegation limits

Subordinate managers must not raise the source they allocate from. The system must distinguish permission to modify `pool_limit` from permission to split shares within an existing limit.

Increasing the source generally requires a basis such as a plan upgrade, contract, or authorized adjustment. A request to allocate quota to a project must not become an indirect way to raise the organization's own limit.

## 6. Data and allocation lifecycle

### 6.1. Reference model

```text
quota_pool
  tenant_id, pool_id
  quota_unit, period_id
  effective_limit, unallocated
  policy_version, status, version

quota_allocation
  tenant_id, allocation_id, pool_id
  recipient_type, recipient_id
  quota_unit, period_id
  amount, used, reserved
  state, generation, version

quota_allocation_operation
  tenant_id, operation_id, operation_kind
  pool_id, source_allocation_id, target_allocation_id
  amount_before, amount_after, delta
  actor_id, authorization_ref, approval_ref
  reason_code, policy_version, recorded_at
```

This model illustrates leaf child shares; multi-level trees require additional parent–child relationships and commitment checks at each node. Do not assume all aggregate columns are fresh enough to make allocation decisions without coordination.

Reference constraints include same-tenant, matching-pool, matching-unit, and matching-period relationships; unique keys for the recipient within the same allocation role; and non-negative quantity constraints. The exact business key must reflect how many independent shares a subject may hold.

### 6.2. Committing budget while pending activation

```mermaid
stateDiagram-v2
    [*] --> DRAFT: Draft request not yet committed
    DRAFT --> PENDING_ACTIVATION: Accept and reserve source budget
    PENDING_ACTIVATION --> ACTIVE: Activation succeeded
    PENDING_ACTIVATION --> RELEASED: Confirmed safe to cancel commitment
    ACTIVE --> DRAINING: Stop accepting new work to reduce or reclaim
    DRAINING --> ACTIVE: Adjustment of remaining valid share completed
    DRAINING --> RELEASED: Eligible for full release
    RELEASED --> [*]
```

`DRAFT` does not permit resource usage and occupies no budget yet. `PENDING_ACTIVATION`, `ACTIVE`, and `DRAINING` may still occupy budget according to their currently committed amounts.

For cumulative quotas, consumed portions may render full release within the period invalid. The `DRAINING` state does not automatically erase `used`. Reductions may be limited to what remains above obligations, or wait for period end per policy.

If a `SUSPENDED` state is added, blocking consumption does not automatically return budget to the source. A separately checked reduction or release decision is required.

### 6.3. History is not deleted upon release

A closed allocation must still remain traceable for what was granted, what was consumed, prior modifications, and the basis for reclamation. Do not delete rows to make it appear as though budget was never allocated.

Generations or new allocation identifiers distinguish a fresh grant from a previous one. Stale reclamation messages must not accidentally reduce a newly re-granted share.

## 7. Transactions for granting and increasing quota

### 7.1. Race condition when checking then granting separately

The source has 300 remaining. Two concurrent requests both try to grant 200 to two projects. If each reads 300 and updates independently, both may be accepted even though the total requested is 400.

Wrapping statements in a transaction without protecting the source condition can still allow over-allocation, depending on read and update semantics. An atomic mechanism is required for the decision "the source has enough remaining to commit this share."

### 7.2. Conditional update

The following SQL illustrates creating a new allocation by reserving budget at the source:

```sql
BEGIN;

UPDATE quota_pool
SET unallocated = unallocated - :amount,
    version = version + 1
WHERE tenant_id = :tenant_id
  AND pool_id = :pool_id
  AND quota_unit = :quota_unit
  AND period_id = :period_id
  AND status = 'ACTIVE'
  AND unallocated >= :amount;

-- Must check that exactly one row was affected.
-- Otherwise: ROLLBACK; do not create an accepted allocation.

INSERT INTO quota_allocation (
    tenant_id, allocation_id, pool_id,
    recipient_type, recipient_id, quota_unit, period_id,
    amount, used, reserved, state, generation, version
) VALUES (
    :tenant_id, :allocation_id, :pool_id,
    :recipient_type, :recipient_id, :quota_unit, :period_id,
    :amount, 0, 0, 'PENDING_ACTIVATION', 1, 1
);

-- Record operation, idempotency result, and outbox if needed,
-- also within this transaction.

COMMIT;
```

The illustrative code assumes the grant amount is positive with range, permission, and approval validated, the source has a unique identifier, and the DBMS supports transactions and appropriate conditional updates. Locking semantics, isolation levels, and retry errors must be verified against the actual database.

If inserting the allocation fails due to a business key conflict, the source change must roll back in the same transaction. Never leave part of the source deducted without a corresponding allocation.

If activation is entirely local within the same transaction, it may transition directly to `ACTIVE` by design. A pending state is not mandatory when no external coordination step is required.

### 7.3. Increasing an allocated share by delta

If an allocation currently has 300 and a request sets the new target to 450:

```text
delta = 450 - 300 = 150
```

The source only needs to deduct an additional 150. Do not deduct the entire 450 again or treat this as an independent allocation when the model allows only one share per subject in a period.

The current level must be read inside the protected critical section. Two requests both setting the limit to 450 must not each deduct 150 based on a stale snapshot. Allocation and pool must be updated atomically with appropriate locks or version checks and constraints.

Arithmetic inputs must restrict types, units, and value ranges. Negative numbers, huge numbers, or integer addition overflows must not turn into budget inflation paths. If the quota supports fractional values, exact decimal types and consistent rounding rules are required.

## 8. Reducing, reclaiming, and transferring quota

### 8.1. Never reduce below existing obligations

For a leaf share, reduction must atomically enforce:

```text
new_amount >= used + reserved
reclaimed = old_amount - new_amount
```

Only after a valid reduction may `reclaimed` be added back to `unallocated` on the right source and period. If there are allocations to children, commitments to those children must also be protected under the multi-level model.

Do not check first and update later. A consumption request can increase `reserved` between the two steps. Reduction and job-admission paths must participate in the same allocation state protection mechanism, such as row locking or appropriate conditional updates.

Java example illustrating only the reclaimable calculation of a leaf allocation:

```java
long maximumReclaim(long allocated, long used, long reserved) {
    if (allocated < 0 || used < 0 || reserved < 0) {
        throw new IllegalArgumentException("INVALID_QUOTA_STATE");
    }

    long committedToWork = Math.addExact(used, reserved);
    if (committedToWork > allocated) {
        throw new IllegalStateException("QUOTA_INVARIANT_BROKEN");
    }
    return Math.subtractExact(allocated, committedToWork);
}
```

The function assumes integer quota and no overdraft. It does not check permissions, state, period, or concurrency, so it cannot serve as a complete reclamation flow on its own.

### 8.2. Transferring quota must be an atomic business operation

Source has 1,000 runs; A has 600, B has 200, and 200 are unallocated. A has used 350 and reserved 100, so it can immediately yield at most 150.

Transferring 200 from A to B must be rejected in a hard model, because A would drop to 400 while 450 are already committed. Transferring 100 is valid:

| Quantity | Before transfer | After transferring 100 |
| --- | ---: | ---: |
| Allocation A | 600 | 500 |
| Allocation B | 200 | 300 |
| Unallocated source | 200 | 200 |
| A used and reserved | 450 | 450 |
| A remaining to admit work | 150 | 50 |

Pseudocode:

```text
BEGIN
  lock pool and affected allocations in a consistent order
  verify permissions on source and destination
  verify same allowed unit, period and pool relationship
  resolve idempotency operation
  verify donor can reclaim the transfer amount
  decrease donor allocation
  increase recipient allocation
  write transfer operation and related events
  store result
COMMIT
```

Do not commit reducing A and then invoke a separate transaction to increase B. An error or retry in between can lose quota, double-grant, or let another request claim the returned capacity.

If transfers across different pools are supported, permissions and policies for both sources must be checked while protecting their respective invariants. Do not implicitly convert units or cross tenant boundaries under the guise of "quota transfer."

### 8.3. Stopping usage does not erase consumption history

For monthly quota, suspending project A does not turn 350 consumed runs into 350 fresh runs for B. You can stop accepting new work, resolve outstanding reservations, and reclaim remaining free capacity per policy; consumed units remain in the period's accounting.

If the system supports transferring project ownership or archiving closed allocations, obligations against the source must be preserved. Do not delete an allocation with `used > 0` and add its entire `amount` back to available budget.

For concurrency quota, slots may be returned only when there is evidence that usage has stopped or been blocked from continuing by the enforcement mechanism. A response timeout does not prove the external resource has been freed.

## 9. Idempotency and recognizing allocation intent

### 9.1. APIs should distinguish setting a level from adding delta

The following two requests have different semantics:

```text
Set allocation A to 450.
Add 150 to allocation A.
```

Setting a target level helps express desired state, but still requires version and source protection. Adding delta easily produces repeated effects when retried, so it needs stable operation IDs and duplicate protection.

Example target-setting API:

```http
PUT /quota-allocations/allocation-A/limit
Idempotency-Key: set-allocation-A-450-91
Content-Type: application/json

{
  "targetAmount": 450,
  "expectedVersion": 7,
  "expectedPeriodId": "period-2026-12",
  "reasonCode": "PROJECT_CAPACITY_REVIEW"
}
```

The server retrieves the source and current limit from the verified allocation. Do not accept `targetAmount` and overwrite directly while ignoring the delta that must be drawn from or returned to the source.

### 9.2. Scope and fingerprint

A reference key scope:

```text
(tenant_id, authenticated_subject_id, operation_type, idempotency_key)
```

The fingerprint must include target, period, unit, and relevant business options. Using the same key while changing 450 to 900 or changing the recipient must be rejected as a conflict.

Keys and results should be stored in the same transaction that mutates the budget when in the same database. Duplicate requests must return the existing operation after authorization checks, without re-executing the addition or transfer.

If a retry arrives after the allocation changed periods or received a newer adjustment, the old result still binds to the original operation. Do not use an old key to revert a current allocation back to what an old request once asked for.

### 9.3. Different keys must still not create duplicate shares violating the model

Two requests creating an allocation for the same project might use two different keys. If the model allows only one allocation per project in a pool and period, business key constraints must prevent creating two independent shares by mistake.

If the product allows multiple shares from multiple sources, the key must distinguish the source and role accurately. Neither blindly forbid every second allocation nor let creating an extra child object multiply the root budget.

Increasing a source based on a plan-upgrade event also requires deduplication by business event. An arbitrary client-supplied request ID is not enough to prevent the same plan upgrade from crediting the source multiple times.

## 10. Quota periods and source changes

### 10.1. Periods are authoritative data

For periodic quotas, effective intervals must be clearly defined, such as:

```text
[period_start, period_end)
```

Do not assume a monthly period is always 30 days long. Use the policy's calendar and time zone, storing explicit boundaries so all services agree on the same cutoff.

Users must not pick a new `period_id` to get a fresh budget. Creating a project, renaming an account, or moving a group also must not implicitly open a new period if the quota source still belongs to the same organization and period.

### 10.2. Do not accidentally reset obligations from the old period

A job accepted at the end of a period may report usage after the new period begins. Related reservations, usage, and allocations must retain their original period reference or follow defined cross-period transition rules.

Do not set `used = 0` on the same row and let stale callbacks deduct from or refund into the new budget. A traceable structure creates a new period identifier, preserves old period data, and explicitly specifies which work may continue across the boundary.

An expired reservation does not mean consumed portions are refunded. When unused portions carry over to the next period, there must be a rollover policy, cap, and deduplicated operation; do not treat it as an automatic side effect of opening a new period.

### 10.3. Increasing or decreasing the source due to plan changes

Increasing `effective_limit` requires authorization and concurrently updating unallocated budget by the exact delta. Do not raise the source while forgetting available capacity, or raise both by the full new limit.

If a source currently has 750 committed while the new plan only allows 700, do not simply write `effective_limit = 700` and claim the hard allocation invariant still holds.

Policy options include scheduling the reduction for the next period, reducing eligible shares before applying the new source limit, or following an explicitly defined transition mechanism. Usage already incurred in the period cannot be treated as non-existent merely to fit the new limit.

A pending reduction request may pause new allocations under policy. If the product allows transition exceptions, the exception's scope and basis must be recorded rather than silently treating negative balances as normal.

## 11. Allocation across multiple services

### 11.1. Record commitment before enabling usage

If quota must be provisioned in an external resource service, the local source must reserve the budget before the recipient is allowed to spend it. If two parties rely on new configs before the source commits, multiple allocations can contend for the same available capacity.

Reference flow:

```text
Local transaction:
  reserve source budget
  create PENDING_ACTIVATION allocation
  write operation, idempotency, and outbox
  commit

Worker:
  send provisioning command with stable operation ID
  verify result
  mark ACTIVE against current version
```

An outbox does not make delivery exactly-once. Provisioning commands and consumers must handle retries safely. If the provider lacks appropriate deduplication, design reconciliation instead of assuming requests run only once.

On timeout after a provisioning command, do not immediately return the full budget to the source. The external system may have activated the allocation while the response was lost; returning early would let capacity already in use be re-granted.

### 11.2. External limit reductions require intermediate state management

If an allocation is reduced locally and budget is returned before the external service enforces the reduction, the old recipient and a new recipient can both consume the reallocated capacity.

Identify when the reduction is actually enforced. While evidence is lacking, keep potentially spendable capacity in a committed or draining state. Only return the permitted amount to the source once confirmed safe.

Late stale commands must not overwrite newer configurations. Messages should identify the allocation, period, generation, and version; the enforcer needs mechanisms to reject or reconcile outdated commands under the real protocol.

### 11.3. Partitioning budgets for local admission

A central service may pre-allocate budget chunks to regions or workers to avoid calling the source on every use. This remains hard allocation: delegated budget continues occupying the source until eligible for reclamation.

Do not let every region spend up to the full root limit and aggregate stats later if the product promises a hard cap. Asynchronous syncing later may detect an overrun, but cannot prevent admissions already granted.

When using finite leases, lease expiration is sufficient to re-grant capacity only if the enforcement mechanism ensures the stale holder cannot continue admitting or using expired portions. This may require checked fencing versions, time limits, and proper reconciliation workflows.

With cumulative quotas, usage already incurred does not disappear when a lease expires. Consumed portions must be preserved and uncertain amounts resolved; never return the entire delegated chunk based solely on a clock.

## 12. Auditing and reconciling allocations

### 12.1. Arithmetic and structural checks

For the hard model in this lesson, verify on a consistent data slice:

```text
pool.effective_limit
  = pool.unallocated
  + sum of child budgets still committed according to lifecycle

for each leaf allocation:
  used + reserved <= amount
```

Reconcile by exact tenant, pool, unit, and period. In multi-level trees, verify parent–child relationships at each level; do not double-count shares already contained in a parent budget.

A job that reads the pool before a change and allocations after commit can raise false discrepancy alerts. A consistent snapshot per DBMS capabilities or an appropriate watermark mechanism is needed when data spans multiple sources.

### 12.2. Matching balances do not yet prove valid allocation

Violations can still exist even when total allocated budget does not exceed the source:

- A user granted quota to a project outside their managed scope.
- Budget was drawn from the wrong pool type or period.
- An operation exceeded a threshold without approval.
- An external provisioning command allowed more usage than locally committed.
- A modification wiped out another subject's allocation or inflated the source.

History must connect the requester, permission, approval, source, target, before/after amounts, delta, period, version, and orchestration outcome. Quota report read endpoints must also enforce tenant-scoped access control.

### 12.3. Useful operational signals

Monitor rejections due to insufficient source budget, version conflicts, business key collisions, allocations stuck in pending activation, unconfirmed reclaims, and drift between external configurations and internal budgets.

Many new projects repeatedly receiving default quota can indicate limit-evasion if the total source is not checked. Rate-limiting project creation only slows abuse; it does not replace total-budget invariants.

When remediating errors, distinguish corrupted projections from invalid allocation operations. Projections may need rebuilding from verified sources; invalid operations require authorized compensating or adjustment commands. Never grant extra quota to mask an unexplained discrepancy.

## 13. Logic attack test cases

The cases below are test designs for this lesson, not execution results against a specific system. Observe responses, sources, allocations, operations, reservations, and external configs if applicable.

| Scenario | How to set up | Required guarantee |
| --- | --- | --- |
| Swap tenant or pool | Send source ID outside managed scope | Reject; target budget unchanged |
| Tamper with source limit | Send higher `poolLimit` or plan name | Client data never confers authority to raise source |
| Misuse approval | Use small approval for larger amount or different target | Reject out-of-scope approval |
| Negative or overflow | Send negative, huge, or wrong-precision amount | Never inflates source or creates invalid allocation |
| Concurrent grants | Source has 300 left; two requests grant 200 each | Only one succeeds; source never negative |
| Concurrent target sets | Two threads both set 300 to 450 | Do not both deduct delta 150 twice |
| Retry after lost response | Commit then drop response | Same key returns old operation; no extra grant |
| Same key, different payload | Change target or amount with used key | Conflict; no new effect |
| Different keys, duplicate target | Create duplicate allocation violating business key | Does not produce two independent shares outside model |
| Reduction racing consumption | Increment `reserved` concurrently with lowering `amount` | Always maintains `used + reserved <= amount` |
| Transfer exceeding free | Attempt to transfer used or reserved capacity | Reject according to donor obligations |
| Failure mid-transfer | Fail after reducing A, before increasing B | Roll back entire transfer |
| Delete project with used quota | Archive or delete project with `used > 0` | Does not refund consumed units back to source |
| Forge new period | Send new `period_id` or spawn many projects | Does not re-claim source outside policy |
| Stale period callback | Usage arrives after new period opens | Applied to right period or defined rollover rule |
| Activation timeout | External system applies change but response drops | Does not return budget and re-grant uncertain share |
| Late stale reduction | Deliver stale-version message after new increase | Does not overwrite current config out of generation |
| Stale region lease | Let old region continue operating after reallocation | Enforcement blocks using expired budget |

Concurrency tests require synchronization points so requests actually overlap at source checks or allocation updates. Sequential calls do not prove resistance to over-allocation.

Transactions and constraints require integration tests on a real DBMS. Periods and leases require controllable clocks; external systems require simulating uncertain outcomes, duplicate messages, and out-of-order delivery.

You can generate random sequences of grants, increases, reductions, transfers, reservations, settlements, and retries. After each step, verify chosen invariants while ensuring the check does not double-count across tree levels.

## 14. Practice exercise and design criteria

An organization has a hard quota of 1,000 report runs in a period:

```text
A is allocated 400, has used 250, and is reserving 100.
B is allocated 350, with 0 used and 0 reserved.
Unallocated source: 250.
```

Evaluate each scenario independently from the initial state:

1. Grant 300 to project C.
2. Transfer 100 from A to B.
3. Transfer 50 from A to B.
4. Two concurrent requests grant 200 to C and 200 to D.
5. A request granting 200 to C commits but loses its response, then retries with the same key.
6. A plan downgrade lowers the desired source limit to 700.

Scenario 1 must be rejected because the source only has 250 left. Scenario 2 must be rejected because A can only yield `400 - 250 - 100 = 50`.

Scenario 3 is valid given sufficient permissions and no concurrent changes: A drops to 350, B rises to 400, and unallocated source remains 250. A has no free capacity left for new work, while existing obligations remain intact.

In Scenario 4, only one request may commit successfully; afterward, total allocated is 950 and the source has 50 remaining. Do not accept both and rely on a reconciliation job to reclaim the overrun.

In Scenario 5, the retry returns the original operation and does not deduct from the source a second time. If the retry arrives after a new period's allocation exists, it also must not grant extra budget into the new period.

In Scenario 6, total committed budget is 750, exceeding 700. Apply the defined limit-reduction policy, such as adjusting eligible shares before the lower limit takes effect or scheduling for the next period. Never erase `used` or record a negative source balance as if complete.

An allocation design can be evaluated through this chain of questions:

```text
Which quota source is authoritative, in what unit and period?
    -> Are we earmarking hard budget or only setting shared caps?
    -> Who may allocate to which subject and up to what level?
    -> What commitments already exist before increasing, reducing, or transferring?
    -> Which transaction protects the source together with related shares?
    -> How are retries and duplicate requests identified?
    -> How are external configurations or delegated budgets revoked?
    -> What evidence enables reconciliation and recovery?
```

Safe quota allocation preserves the relationship between real budget and promised usage rights. Authorization checks, delta math, concurrency control, allocation lifecycles, and period data must enforce that relationship uniformly across every allocation path.
