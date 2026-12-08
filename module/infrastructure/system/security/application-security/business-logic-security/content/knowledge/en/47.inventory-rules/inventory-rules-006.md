# Inventory adjustment authority

## 1. Inventory adjustment is a business-impacting authority

**Inventory adjustment authority** is the set of rules determining who may propose, approve, and execute changes to inventory quantities, within which scope, and based on what evidence.

Adjustments may be needed when cycle counts uncover discrepancies, damaged goods, shrinkage, or recording errors. However, an API allowing direct edits to `on_hand` can create or erase stock without passing through receiving, shipping, or corresponding confirmation workflows.

A staff member authorized to count stock is not automatically permitted to decide every discrepancy. Someone authorized to edit SKU descriptions is not automatically permitted to increase sellable quantities. A service with database write privileges is not automatically permitted to execute any adjustment requested by a client.

Core invariant of this lesson:

```text
Every executed adjustment
  => right actor authorized to execute
  AND matching tenant, inventory owner, warehouse, and inventory object
  AND exact content approved under policy
  AND sufficient approval tier and still valid at commit point
  AND does not violate existing inventory commitments
  AND has corresponding ledger entry and reconciliation trail.
```

Role checks on an admin UI screen are insufficient. The invariant must hold under direct API calls, batch jobs, retried requests, or concurrent transactions updating inventory.

## 2. Distinguishing reality observation from ledger-editing authority

| Action | Meaning | Authority not automatically implied |
| --- | --- | --- |
| View stock | Read quantities within granted scope | Does not permit editing quantities |
| Record cycle count | Save observation of physical stock at a point in time | Does not turn observation into an approved adjustment |
| Propose adjustment | State discrepancy quantity, reason, and evidence | Does not permit execution |
| Approve | Accept specific content within quota/tier | Does not allow editing content afterward and keeping old approval |
| Execute | Write balance changes and business ledger entries | Does not permit arbitrary decisions outside approved order |
| Reverse adjustment | Create offsetting entry for a prior adjustment | Does not allow deleting history or bypassing limits |
| Transfer ownership | Shift allocation authority from one owner to another | Should not be disguised as two independent adjustments |

Receiving, shipping, returns, and reservation releases have distinct semantics. Do not lump everything into one `adjustStock(delta)` endpoint and expect a caller-sent `reason` field to enforce policy.

For example, cancelling an order usually only reduces the held portion. Using an upward `on_hand` adjustment to cancel can invent extra stock even though reserving never reduced `on_hand`.

A valid business reason does not replace permissions. The string `reason = "STOCK_COUNT"` does not prove the actor performed the count, has authority over the warehouse, or may self-approve the result.

## 3. Illustrative policy and permission scope

Consider a system with tenant `T1`, inventory owner `OWNER-A`, and warehouse `W1`. An inventory bucket is identified by tenant, owner, warehouse, SKU, and stock status; the system may add lot or serial dimensions if needed.

The policy below is strictly illustrative:

| Component | Rule |
| --- | --- |
| Counter | Permitted to record counts and submit proposals within exact scope |
| Approver | Holds approval grant for exact owner and warehouse, at appropriate tier |
| Separation of duties | Approver does not share the same personal identity as the proposer |
| Normal tier | Absolute variance at most 10 units, risk value at most 1,000,000 VND, and rolling 24-hour risk value after adjustment at most 3,000,000 VND |
| High tier | Mandatory if any normal threshold is exceeded |
| Risk value | Absolute discrepancy quantity multiplied by unit value from designated internal valuation source |
| Aggregation scope | Same tenant, owner, warehouse, and currency; summed across SKUs in 24-hour window |
| Approval validity | At most 30 minutes, bound to exact content revision and stock baseline |
| Final check point | Inside execution flow right before committing balances and ledger entries |
| Ledger guardrails | Never drop `on_hand` below reserved portion; never edit `reserved` to evade checks |

Thresholds are policy examples, not recommended values for every enterprise. Use matching units and currencies when comparing. Never add VND directly to another currency.

### 3.1. Both increases and decreases require authorization

Decreasing stock can hide unauthorized off-process removals. Increasing stock can allow accepting orders or shipping non-existent goods. Hence the example's limits use absolute value, not only downward directions.

If increasing by 800,000 VND and then decreasing by 800,000 VND, adjustment exposure within the policy window is 1,600,000 VND, not 0. Netting signed numbers can conceal action chains that should require a higher approval tier.

Unit valuation must come from a policy-designated source with a version or effective timestamp. Never take client-sent selling prices or default to 0 when the valuation service times out.

### 3.2. Permissions must match the full object and action

A grant may carry semantics:

```text
(tenant, owner, warehouse, action, approvalTier)
```

Do not check owner sets and warehouse sets separately and combine them into ungranted permissions. Holding approval rights for A–W1 and B–W2 does not automatically grant approval rights for A–W2.

Service principal execution rights also need scoping. Internal endpoints must not accept an arbitrary `ownerId` and write balances merely because the caller has a service role.

### 3.3. Separation of duties by the right principal

Comparing the creator's account against the approver's account protects only at the account level. If one person holds multiple accounts, person-level separation of duties requires a managed personal identifier and trusted linkage source.

Do not treat matching emails or display names as sufficient proof of the same person. If the system only has account identifiers, recognize the limits of that guarantee.

## 4. Proposal and approval state machine

```mermaid
stateDiagram-v2
    [*] --> DRAFT: Create proposal
    DRAFT --> SUBMITTED: Finalize content for approval
    SUBMITTED --> APPROVED: Sufficient tier and separation of duties
    SUBMITTED --> REJECTED: Reject
    SUBMITTED --> CANCELLED: Cancel proposal
    APPROVED --> EXECUTED: Final check and atomic write
    APPROVED --> EXPIRED: Validity expired
    APPROVED --> CANCELLED: Cancel before execution
```

This model disallows directly editing already-submitted content. If edits are needed, create a new revision in draft state and require re-approval; old revisions do not automatically transfer approval to new revisions.

### 4.1. What content must be approved together?

A finalized content revision may include:

```text
request_id, revision
target: tenant, owner, warehouse, SKU, stock status, lot if any
mode: DELTA or cycle-count result already converted to delta
delta and unit
baseline balance, baseline bucket version
reason and evidence reference
valuation source, valuation version, unit value, currency
proposer and submission timestamp
```

Approvals must reference the exact revision or a fingerprint of all meaningful content. When using a fingerprint, use canonical encoding with explicit structure and data types, not ambiguous string concatenation.

A fingerprint only detects content mismatches. It does not by itself prove who approved, whether they held authority, or whether count evidence is valid. Approval records still need approver identity, tier, expiration, and authority source.

Never treat `approved=true` in an HTTP request or a mass-assignable field as proof of approval. State transitions must occur solely through server-authorized actions.

### 4.2. Changes forcing re-evaluation

- Changing bucket, owner, warehouse, SKU, stock status, or lot.
- Changing sign, magnitude, or unit of delta.
- Changing reason or evidence affecting the decision.
- Changing count baseline or balance version.
- Changing valuation source or valuation data per policy.
- Cumulative adjustments in the window raising the required approval tier.
- Revocation of relevant permissions or expiration of approval.

Never silently edit an approved proposal's content to "fit the new situation". Re-evaluate conditions and required approval tiers.

## 5. Absolute cycle counts and deltas do not share the same semantics

### 5.1. Example of a baselined cycle count

Suppose a bucket has:

```text
on_hand = 10
reserved = 4
version = 41
accepted count at count milestone = 7
```

The proposed variance is `delta = 7 - 10 = -3`, bound to baseline 10 and version 41. With a unit valuation of 250,000 VND, risk value is 750,000 VND.

If no related changes occurred, after adjustment `on_hand = 7`, `reserved = 4`, leaving 3 available. This is a balance adjustment, not an operation cancelling existing reservations.

### 5.2. Why not execute `SET on_hand = countedQuantity` at arbitrary times?

If 2 units are received after the count milestone, balance becomes 12 and version changes. Overwriting to 7 erases the 2 newly received units, even though the original proposal only explained a variance of 3.

Applying the old delta to reach 9 may fit a reconciliation model that accounts for all post-count movements, yet is not automatically right in all cases. The illustrative policy takes the strict route: if baseline version changed, halt execution and require reconciliation and an appropriate revision.

A system allowing milestone-based reconciliation must clearly define the count timestamp, included movement set, double-counting prevention, and evidence approving the result. Do not call it the same proposal merely because the request ID stayed unchanged.

### 5.3. Never break committed stock

If a proposal leaves `on_hand` at 3 while `reserved = 4`, the balance invariant is violated. Do not use a high approval tier to arbitrarily set `reserved = 3` or delete a random reservation.

A dedicated shortage workflow is needed: record the discrepancy, identify affected commitments, reallocate, or resolve orders under appropriate permissions. Recording an observation that the warehouse is short does not require the system to lie about physical reality; it requires distinguishing observations, committed balances, and resolution of existing obligations.

## 6. Java example: determining approval tier and checking approver

The example uses Java 17, evaluating decisions solely on server-normalized data. Records are not DTOs accepted directly from clients. Stock version, approval expiration, and transaction execution are checked in later steps.

```java
import java.math.BigDecimal;
import java.util.Objects;
import java.util.Set;
import java.util.UUID;

public final class AdjustmentApprovalPolicy {
    private static final BigDecimal NORMAL_QUANTITY =
        new BigDecimal("10");
    private static final BigDecimal NORMAL_VALUE =
        new BigDecimal("1000000");
    private static final BigDecimal NORMAL_ROLLING_VALUE =
        new BigDecimal("3000000");

    public enum Tier {
        NORMAL,
        HIGH
    }

    public record Grant(UUID ownerId, UUID warehouseId, Tier tier) {
        public Grant {
            Objects.requireNonNull(ownerId);
            Objects.requireNonNull(warehouseId);
            Objects.requireNonNull(tier);
        }
    }

    public record Approver(
        UUID tenantId, UUID personId, Set<Grant> grants
    ) {
        public Approver {
            Objects.requireNonNull(tenantId);
            Objects.requireNonNull(personId);
            grants = Set.copyOf(grants);
        }
    }

    public record Proposal(
        UUID tenantId,
        UUID ownerId,
        UUID warehouseId,
        UUID proposerPersonId,
        long delta,
        BigDecimal unitValuation,
        String currency,
        boolean submitted
    ) {
        public Proposal {
            Objects.requireNonNull(tenantId);
            Objects.requireNonNull(ownerId);
            Objects.requireNonNull(warehouseId);
            Objects.requireNonNull(proposerPersonId);
            Objects.requireNonNull(unitValuation);
        }
    }

    public record Decision(boolean allowed, Tier required, String reason) {}

    public static Decision evaluate(
        Approver approver,
        Proposal proposal,
        BigDecimal executedAbsoluteValueLast24h
    ) {
        Objects.requireNonNull(approver);
        Objects.requireNonNull(proposal);
        Objects.requireNonNull(executedAbsoluteValueLast24h);

        if (!proposal.submitted() || proposal.delta() == 0
                || !"VND".equals(proposal.currency())
                || proposal.unitValuation().signum() <= 0
                || executedAbsoluteValueLast24h.signum() < 0) {
            return new Decision(false, null, "INVALID_POLICY_CONTEXT");
        }
        if (!approver.tenantId().equals(proposal.tenantId())) {
            return new Decision(false, null, "TENANT_MISMATCH");
        }
        if (approver.personId().equals(proposal.proposerPersonId())) {
            return new Decision(false, null, "SELF_APPROVAL");
        }

        // Convert before abs to avoid long overflow for Long.MIN_VALUE.
        BigDecimal quantity = BigDecimal.valueOf(proposal.delta()).abs();
        BigDecimal absoluteValue =
            quantity.multiply(proposal.unitValuation());
        BigDecimal rollingAfter =
            executedAbsoluteValueLast24h.add(absoluteValue);

        boolean highRequired =
            quantity.compareTo(NORMAL_QUANTITY) > 0
            || absoluteValue.compareTo(NORMAL_VALUE) > 0
            || rollingAfter.compareTo(NORMAL_ROLLING_VALUE) > 0;
        Tier required = highRequired ? Tier.HIGH : Tier.NORMAL;

        Grant highGrant = new Grant(
            proposal.ownerId(), proposal.warehouseId(), Tier.HIGH);
        Grant normalGrant = new Grant(
            proposal.ownerId(), proposal.warehouseId(), Tier.NORMAL);

        boolean authorized = approver.grants().contains(highGrant)
            || (required == Tier.NORMAL
                && approver.grants().contains(normalGrant));

        return new Decision(
            authorized,
            required,
            authorized ? "APPROVAL_AUTHORIZED" : "APPROVAL_SCOPE_REQUIRED"
        );
    }
}
```

The example uses `BigDecimal` for multiplication and comparisons, avoiding `double` or `Math.abs(long)` on uncontrolled numeric ranges. The input layer still must bound quantity magnitude, precision, and scale per business domain; being classified as `HIGH` tier does not make absurdly huge quantities valid.

Zero unit valuation is rejected in the illustrative policy. If a business has items genuinely carrying no recorded value, a dedicated rule is needed; never let missing-valuation errors become a threshold bypass.

This function does not prove the 24-hour aggregate was read atomically, grants are still active, or the proposal has valid evidence. It also does not record the approval. Callers must create an approval record bound to the exact revision after full verification.

## 7. Preventing request splitting to evade limits

Consider a proposal decreasing 3 items valued at 250,000 VND each. Individual value is 750,000 VND, below the single-proposal threshold. Yet if the same scope previously executed 2,500,000 VND of adjustments in 24 hours, the post-adjustment total is 3,250,000 VND and requires high-tier approval per policy.

If only individual requests are checked, users can split a large adjustment into many small proposals. Switching SKUs or alternating increases/decreases can also bypass an overly narrow counter.

### 7.1. Defining the aggregation window and scope

The example policy sums absolute values of adjustments executed within 24 hours across the same tenant, owner, warehouse, and currency. Spanning SKUs prevents splitting across items in that warehouse.

If risk must be capped across multiple warehouses or multiple acting accounts, widen the aggregation scope accordingly. A per-warehouse quota does not stop splitting into another warehouse where the actor also holds permissions.

Do not use signed sums or group solely by proposer if policy needs to control total impact on an owner's stock. Multiple accounts can impact the same stock segment together.

### 7.2. Re-checking at the execution point

Two proposals may both be approved at normal tier while the cumulative sum is low. Then the first executes, pushing the second into requiring high tier. Old approval is not a ticket to bypass limits at commit time.

One coordination pattern uses a stable guard record for the aggregation scope. Every adjustment execution flow must lock the guard, sample server time per convention, read the executed sum, and add the current proposal before writing.

If the required tier increases, halt the balance mutation and require appropriate approval for the same content or needed revision. Never auto-upgrade the tier on an old record, and never execute first and request approval later in normal flows.

Alternatively, quota can be reserved immediately upon approval, which requires accounting for held quota, expiration, release, and duplicate-hold prevention. Choose one clear protocol instead of mixing counters across two milestones.

## 8. Executing adjustments in controlled transactions

### 8.1. Data to verify at the final point

An already-approved command still needs checks:

- Request and revision are executable, not cancelled, not expired, and not yet executed.
- Current content matches approved content, including target and balance baseline.
- Executing actor holds permission for exact scope and action.
- Required approvals are valid, obey separation of duties, and meet tier.
- Under the illustrative policy, the approver's corresponding authority remains valid at execution; revocations must be reflected per the chosen protocol.
- Policy version remains compatible with approval; material changes cannot silently reuse old approvals.
- Cumulative adjustment value at commit time does not leave the approval tier insufficient.
- Delta does not violate balances, reservations, data bounds, or units.

If authority sources, adjustment history, or valuation cannot be read, there is insufficient evidence to execute. Never default missing data to 0 or assume permission.

### 8.2. Execution transaction framework

The pseudocode below assumes request, approval, balance, adjustment ledger, and guard can be coordinated within one transaction boundary.

```text
executeAdjustment(actor, requestId, revision, idempotencyKey):
    begin transaction

    load request in actor's authorized scope
    authorize actor to execute this type of adjustment
    claim idempotency key bound to request and revision
    if same intent already committed:
        return stored result after access checks
    reject conflicting reuse of the key

    acquire request, authority and aggregation guards
        using the system's consistent lock order
    lock request and its approved revision
    verify state, content fingerprint and policy compatibility

    choose server decision time under the coordination protocol
    verify approval validity and separation of duties
    recheck executor and required approver authority
    load complete executed adjustment history for the risk window
    recompute required approval tier for this execution
    reject if the available approval tier is insufficient

    lock the exact inventory bucket
    verify tenant, owner, warehouse, SKU and stock status
    verify base version and base on_hand
    verify resulting on_hand is within allowed bounds and >= reserved

    update on_hand with a conditional statement
    write the immutable business ledger entry
    mark this revision EXECUTED
    persist idempotent result and publication event
    commit
    return persisted result
```

Every execution path, including batches and operational tools, must participate in the same aggregation and authorization protocol. A guard does nothing if another job updates balances and writes ledger entries outside that protocol.

Concurrent permission revocation also needs a corresponding coordination point if immediate revocation effect is required for new commits. Reading permissions once before the transaction or waiting for cache TTL does not prove that requirement.

If the baseline balance changed, do not update the proposal inside the transaction and treat the old approval signature as still valid. Halt execution and trigger reconciliation, a new revision, or re-approval per policy.

### 8.3. Conditional update example with PostgreSQL 17

Assume `inventory_balance` has the example's columns and constraints `on_hand >= 0`, `0 <= reserved <= on_hand`, with non-null scope keys. Parameters come from the approved revision and server configuration, not from an arbitrary balance-editing DTO.

```sql
UPDATE inventory_balance
SET on_hand = (
        on_hand::numeric + CAST(:delta AS numeric)
    )::bigint,
    version = version + 1
WHERE bucket_id = :bucket_id
  AND tenant_id = :tenant_id
  AND owner_id = :owner_id
  AND warehouse_id = :warehouse_id
  AND sku_id = :sku_id
  AND stock_status = :stock_status
  AND version = :base_version
  AND on_hand = :base_on_hand
  AND CAST(:delta AS numeric) <> 0
  AND on_hand::numeric + CAST(:delta AS numeric)
      BETWEEN reserved::numeric AND CAST(:max_on_hand AS numeric)
RETURNING bucket_id, on_hand, reserved, version;
```

`:-prefixed` identifiers illustrate parameter binding. `delta` must be a validated integer. `max_on_hand` is a trusted upper bound not exceeding the column's `bigint` domain. Intermediate addition uses `numeric` so it does not rely on an integer addition that could overflow before comparison.

Only when exactly one row is returned did the balance update succeed in the current transaction. Never announce success before commit. Zero returned rows is never a reason to strip owner, version, or `reserved` conditions and retry.

The statement does not alter inventory owner, stock status, or reservation quantities. It only applies the approved delta on the right bucket. Changing other attributes is separate business content requiring corresponding authorization and approval.

PostgreSQL 17 describes how contending updates re-evaluate conditions on the new row version under `Read Committed` in the [Transaction Isolation documentation](https://www.postgresql.org/docs/17/transaction-iso.html). Balance update conditions only guard part of the flow; cumulative history and authority validity still require separate protocols.

### 8.4. Data constraints as an additional defense layer

Relationships across requests, approvals, ledgers, and buckets should be protected with keys, scoped foreign keys, and appropriate uniqueness. For instance, one proposal revision may create at most one successful adjustment effect; a unique key on the revision ID in the adjustment ledger can enforce this per the model.

Do not use `CHECK` to assume cross-row adjustment sums or actor permissions are enforced. PostgreSQL distinguishes row-level constraints from key-enforced relationships in the [Constraints documentation](https://www.postgresql.org/docs/17/ddl-constraints.html).

When multiple objects must be locked, all flows must use a consistent order and appropriate conflict retries. Principles of row locking and deadlock avoidance via lock ordering are presented in the [Explicit Locking documentation](https://www.postgresql.org/docs/17/explicit-locking.html).

## 9. Idempotency, reversals, and batches

### 9.1. Same intent must not create two ledger entries

After a transaction commits, the response may be lost. Retries with the same key and fingerprint must return the old result without applying the delta again.

Beyond keys, the `EXECUTED` state and revision constraints must prevent using a new key to execute the same proposal again. Request-level idempotency does not replace business-level state machines.

When a timeout leaves commit status unknown, look up the result via a stable identifier. Never assume rollback and create another proposal with the same delta for a "quick retry".

Access checks still must execute when returning stored results. Knowing an idempotency key does not grant permission to read another owner's adjustment.

### 9.2. Reversal is a new authorized action

If a `-3` adjustment executed in error, fixing it usually requires an offsetting `+3` proposal referencing the original entry, reason, and evidence. Do not delete ledger rows or edit old deltas to 0 to erase history.

Offsetting proposals still require checks on permissions, current balances, and quotas. Under an absolute-sum policy, both the original adjustment and the offsetting entry count toward the window's adjustment activity. Never use a `REVERSAL` label to bypass all checks.

A dedicated error-correction workflow with different approval tiers may exist, but must be modeled explicitly. Offsetting an error does not automatically restore commitments made after the error.

### 9.3. Batches must not drop per-object checks

A file can contain multiple owners, warehouses, and SKUs. Checking permissions on the first row or the net value of the entire file is insufficient.

You must ensure:

- Each row references the exact approved request, revision, and scope.
- Approval tier applies to actual effects, including anti-splitting scope aggregation.
- Explicitly choose all-or-nothing vs. partial success.
- Each row's outcome has a stable identifier so retries do not re-execute.
- Never publish success notices for uncommitted parts.

If partial execution is allowed, one row raising the cumulative total can push a subsequent row into requiring a higher approval tier. Do not evaluate one stale sum for the whole batch and assume every row is authorized.

## 10. Emergency exceptions and unbypassable boundaries

Systems may need emergency authority to resolve a specific incident. This authority should be a separate capability scoped by tenant, owner, warehouse, action, expiration, limits, and incident reference.

If policy allows taking a special approval route, explicitly record that route and authority evidence. Post-facto review does not substitute for emergency authority granted before acting.

Never implement this via client flags like `force=true`, `skipApproval=true`, or a generic role that disables all invariants. Emergency authority never automatically permits:

- Changing a bucket's owner outside transfer workflows.
- Dropping reservations or order commitments without business handling.
- Deleting audit trails or editing historical ledger entries.
- Reusing someone else's approval for new content.
- Executing the same revision multiple times.

When damaged stock is discovered, distinguish moving from sellable to quarantined versus actual destruction or shrinkage. The two operations can affect physical ledgers differently. A reason code must not obscure that stock still exists in a different condition.

If ownership must move from A to B, use a two-sided transfer operation with corresponding permissions. Decrementing A and incrementing B via two unlinked adjustments can bypass transfer controls.

## 11. Multi-service architectures and admin tools

### 11.1. Execution commands must point to verified decisions

In an architecture separating approval and inventory services, an `approved=true` message is insufficient. Commands need proposal ID, revision, approved content or fingerprint, target object, approval tier, and expiration per contract.

Consumers must authenticate the sender and verify the command is not cancelled, expired, or already executed. If state can change after an event is emitted, a validity-check mechanism or execution grant with explicit commitment semantics is needed.

A late event does not restore a revoked approval. Duplicate events do not create new ledger entries. Different event IDs also do not permit the same revision to take effect twice.

### 11.2. Do not assume cross-service transactions

If approvals, balances, and 24-hour activity totals live in three separate databases, a chain of HTTP calls does not protect them atomically.

Identify the service owning the commit point and invariants. Conditional grants, quota holds, state confirmations, or compensation protocols can be used. Each option must define ordering between cancelling approval, holding quota, and updating stock.

Eventually synchronized data may suit dashboards, yet cannot enforce real-time limits across all write regions. Never let each instance maintain an independent local counter for the same policy scope.

Result events should publish after commit or via an outbox. Never hold database locks while waiting on approvers, users, or long external service calls.

### 11.3. Admin screens and routes do not replace server checks

Hiding an approve button improves UX, yet APIs still must check actor and object permissions. Internal routes, imports, and support tools must uphold the same rules.

Never bind HTTP requests directly into entities containing `approvedBy`, `approvalTier`, `executedAt`, or `state`. DTOs for each action should accept only valid intents for that action; decision fields are set by the server.

Viewing proposals, evidence, and history also requires proper scoping. A staff member of A must not read B's balances, valuation figures, or cycle-count records merely by guessing an adjustment ID.

## 12. Scenarios for testing authority

Tests must observe responses alongside balances, request state, approvals, ledger entries, and committed events. UI rejection is insufficient if a ledger entry was still written behind the scenes.

| Scenario | Setup or action | Expected result |
| --- | --- | --- |
| Direct API call | Counter-only user calls execute endpoint | No balance change or ledger write |
| Self-approval | Proposer approves their own revision | Rejected per policy's personal identity rule |
| Two accounts, same person | Two accounts linked to same person ID propose and approve | Does not bypass separation of duties |
| Wrong tenant or owner | Swap bucket or request ID | No unauthorized mutation or disclosure |
| Cross-combined permissions | Holds A–W1 and B–W2, approves A–W2 | Does not synthesize permission from two independent sets |
| Mass assignment | Send extra `state=APPROVED`, `approvedBy`, or `force` | Does not create server-side authority |
| Edit after approval | Change delta, evidence, or target owner | Old approval no longer suffices for new content |
| Quantity threshold | Absolute variance of 10 and 11 units | 10 qualifies for normal tier if other checks pass; 11 requires high tier |
| Value threshold | Value of 1,000,000 and 1,000,001 VND | Latter requires high tier |
| Large upward adjustment | Positive delta exceeding threshold | Does not skip approval simply because it is not a decrease |
| Splitting | Multiple proposals each below threshold, 24h sum exceeds | Required tier rises per cumulative policy |
| Consecutive reversals | Increase then decrease same value | Does not cancel out absolute-value sum |
| Switch SKU in batch | Spread operations across SKUs in same scope | Cross-SKU risk sum still counted |
| Missing valuation | Timeout or invalid unit value | Does not substitute 0 to pass |
| Spoofed currency | Use another currency against VND thresholds | Does not compare directly or accept client conversion |
| Absolute-value overflow | Delta at numeric type's extreme magnitude | Does not turn into small or negative value to evade thresholds |
| Expired approval | Execute at or after validity timestamp | Does not use expired approval; boundary per contract |
| Approver authority revoked | Revoke before commit point | Halts per active-authority policy |
| Baseline balance changed | Receipt/shipment/hold changed version | Does not overwrite with stale count |
| Drop below reserved | Result `on_hand < reserved` | Does not reduce or delete reservations to force through |
| Two concurrent proposals | Two normal-tier proposals contend near cumulative threshold | Both do not reuse stale sum to evade higher tier |
| Two executions of same revision | Same or different idempotency keys | At most one effect succeeds |
| Rollback after balance update | Error writing ledger after changing balance | Transaction leaves no unlogged balance adjustment |
| Lost response after commit | Retry same intent | Returns old result, does not apply delta twice |
| Unauthorized reversal | Actor uses reversal label to skip approval | Offsetting entry still requires authority |
| Mixed-scope batch | First row valid, later row belongs to another owner | Does not apply first row's permission to whole file |
| Stale event after cancellation | Approval cancelled, execute command arrives late | Does not restore invalidated authority |

### 12.1. Concurrency tests must create real contention

Use synchronization points in the test environment so two transactions reach the aggregation-read step together and then contend for the guard. Inspect committed outcomes, not merely request log order.

For two normal-tier proposals near the cumulative threshold, both must not execute using the stale sum if the second now requires high tier. When blocked, it must leave no partial delta, ledger entry, or success event.

Similarly, pit a receiving operation against a proposal based on an old version. Results must uphold snapshot policy: a mismatched version must not execute simply because the lock was later acquired.

Use database engines and isolation levels matching deployment to test constraints, locks, and rollbacks. Mock repositories returning a fixed approval cannot prove these guarantees.

### 12.2. Invariants to verify after tests

```text
Each EXECUTED revision has exactly one successful ledger effect.
Each ledger adjustment references the matching revision and approval.
Balance after = balance before + approved delta, in the corresponding transaction.
Owner, warehouse, SKU, and stock status are never silently altered.
Reservations are not deleted or reduced by ordinary quantity adjustments.
Approval tier meets the required level at the commit point.
Rejected requests never alter balances.
Retries do not increase effects for the same revision.
```

With concurrent valid receiving/shipping updates interleaved, reconcile balances using the full ledger and commit order rather than taking two arbitrary point-in-time reads to declare a delta wrong.

## 13. Authority audit trail and reconciliation

### 13.1. Store enough to explain who authorized what

An adjustment record should allow tracing:

- Proposer, approver, and executing actor or service.
- Tenant, owner, warehouse, bucket, SKU, stock status, and unit.
- Request, revision, fingerprint, and policy version.
- Baseline balance, delta, resulting balance, and related versions.
- Evidence, reason, valuation source, and currency.
- Granted tier, required tier, decision timestamp, and expiration.
- Idempotency, ledger, event, and offsetting entry references if any.

Audit data helps explain decisions, yet logs alone never make an unauthorized adjustment valid. Controls must execute before granting side effects.

Ordinary applications should expose no path to edit or delete ledger entries to conceal history. To fix a mistake, use a referenced, authorized supplementary entry. Immutability must be backed by write permissions and storage design; a lone hash column does not stop a user with full data-edit access.

Do not log access tokens or unnecessary personal data in count records. Photo evidence, valuation data, and personnel lists need appropriate read permissions, not exposure to every warehouse user.

### 13.2. Signals to monitor

Useful metrics include self-approval denial rate, post-approval content edits, stale proposals, insufficient-tier execution attempts, and adjustments clustering near thresholds. Repeated requests just under quotas can indicate splitting or a policy misaligned with actual operations.

Reconciliation should detect `EXECUTED` requests lacking ledger entries, ledger entries lacking matching authority, and entries mismatching buckets. System-wide total stock being right does not prove each owner or warehouse was adjusted with proper authority.

If a step fails after calling an external service, mark the uncertain state and reconcile by stable identifier. Never issue an arbitrary compensating adjustment just to make a screen show the desired number.

## 14. Implementation patterns that easily create vulnerabilities

| Implementation pattern | Why guarantees are missing | Design direction |
| --- | --- | --- |
| `STOCK_ADMIN` role edits any balance | No object, action, or value bounds | Scope grants by object and authority tier |
| Recording cycle count immediately edits stock | Observations become decisions without control | Separate observation, proposal, approval, and execution |
| Relying solely on `approved=true` | Flag can be reused for different content | Bind approval to revision and finalized content |
| Checking thresholds per request only | Splitting evades approval tiers | Aggregate by risk window and scope |
| Summing signed deltas for limits | Increases/decreases cancel out, hiding activity | Use absolute values per policy |
| Taking client-sent unit price | Lowering price evades thresholds | Use versioned internal valuation source |
| Overwriting current stock with old count | Erases post-count receipts/shipments | Enforce baseline lock or explicit movement reconciliation |
| High tier allowed to bypass `reserved` | Breaks order commitments | Handle shortages and allocations in separate workflows |
| Idempotency key alone blocks duplicate writes | Rotating keys still re-executes same revision | Add state machine and revision uniqueness |
| Reversals require no permissions | Offsetting entries become arbitrary stock-edit paths | Treat reversals as newly authorized actions |
| All fields in internal events trusted | Opens insufficient or expired execution paths | Verify source, content, and command validity |
| Deleting ledger entries on mistakes | Balances become unexplainable | Controlled offsetting entries and history |

## 15. Applying this when reviewing stock adjustment features

Start by asking who can observe, who can propose, who can approve, and who can execute on each stock segment. Then identify which impact levels require which approval tiers, how values are calculated, and how totals aggregate to block splitting.

Trace a proposal from creation to commit, verifying finalized content, links to count evidence, balance baselines, approval validity, and current permissions. Trace a retry or offsetting entry, verifying intent identifiers and duplicate-effect prevention.

A well-protected inventory adjustment authority feature preserves proper authorization when clients call APIs directly, modify content after approval, submit many small proposals, replay events, or contend with other warehouse movements. That is how object-level permissions, approvals, state machines, transactions, and idempotency come together into one verifiable business invariant.
