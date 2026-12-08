# Invariant migration

## 1. When new rules meet legacy data and programs

In the **Security Invariants** chapter of the **Business Logic Security** module (`SECURITY_APPLICATION_SECURITY_BUSINESS_LOGIC_SECURITY`), **invariant migration** is the process of moving a system from an old way of expressing or enforcing an invariant to a new one while maintaining control over data correctness and actions throughout the transition.

Changes may involve:

- Strengthening guarantees: from "has approval" to "approved for the exact content version."
- Changing the data model: from a boolean flag to a decision object with scope and evidence.
- Changing enforcement location: from a single-service transaction to multi-service coordination.
- Changing business rules: from a single full refund to multiple partial refunds sharing a limit.

The difficulty is not merely adding columns. The system may still hold data insufficient to prove the new rule, old workers still processing, already-emitted messages, and external side effects irreversible via database rollback.

The objective to achieve is:

> Target rules have clear semantics; data is classified honestly; every action during the transition period carries defined guarantees; cutover creates no opportunity to bypass authorization, approvals, limits, or uniqueness.

Completing a schema migration alone does not prove the new invariant holds.

## 2. Distinguish what is changing

### 2.1. Invariant, representation, and enforcement mechanism

| Element | Example | Risk when confused |
| --- | --- | --- |
| Invariant | Confirmed orders must have approval matching exact content | Changing data while keeping vague old claims |
| Representation | `approval = true` becomes `approvedRevision` and evidence | Populating new data without actual basis |
| Enforcement mechanism | Domain guards, constraints, locks, or version control | Assuming a new column protects all write paths automatically |
| Consistency boundary | One transaction or multi-service protocol | Losing atomicity when moving responsibilities |
| Applicability scope | All new actions from cutover, or all data | Calling unverified historical data compliant with the new rule |

A migration can change one or several elements. The plan must specify what stays unchanged, what changes, and why.

### 2.2. Is the rule strengthened or only re-represented?

If only re-representing, prove the new data preserves the same semantics as the old data.

If strengthening the rule, do not assume every previously valid state satisfies the new rule.

Example:

```text
Old data:
    approved = true

New rule requires:
    valid approver
    exact target object
    exact content version
    trustworthy decision provenance
```

A single boolean lacks enough information to deduce all of those elements.

If policy is intentionally relaxed, record the authority change and conditions explicitly. Dropping checks merely to let legacy data pass without a business decision is not evidence of a safe migration.

### 2.3. New invariants can apply by cutoff time or object set

There are two distinct targets:

```text
Forward-looking target:
    Every confirmation under the new policy from cutover onward
    uses approval evidence matching exact content.

Full-dataset target:
    Every order within the declared data scope,
    including history, proves the new rule.
```

A forward-looking target can be achieved while unverified historical records remain. In that case, represent scope honestly, protect subsequent actions, and manage the remainder properly.

Never use a "legacy" label to skip rules for a new action where policy already requires the new invariant.

## 3. Running example: from approval flag to revision-bound approval

### 3.1. Legacy model

Suppose the system stores:

```text
Order
    tenantId
    orderId
    status
    approved
    total
    updatedAt
```

Confirmation relies primarily on `status = APPROVED` and `approved = true`.

Some orders have approval history with reliable snapshots. Others only have the boolean flag or logs insufficient to tell which content the approver reviewed.

This is a hypothetical model for educational purposes, not a claim about any real codebase.

### 3.2. Target model

The new model adds:

```text
contentRevision
approvalEvidence
approvedRevision
approvedBy
approvalModelVersion
rowVersion
```

Where:

- `contentRevision` increments whenever content affecting approval decisions changes.
- `approvedRevision` indicates which revision the decision actually covers.
- `approvalEvidence` links to evidence of trustworthy provenance.
- `rowVersion` detects concurrent updates by design.
- `approvalModelVersion` distinguishes representation semantics, controlled by the system.

Decision-relevant fields such as quantity, price, discount, currency, or recipient must be defined per workflow policy.

### 3.3. Target invariant

For a confirmation under the new policy:

```text
CONFIRM accepted
⇒ exact tenant and object
   ∧ actor authorized to confirm
   ∧ source status permits transition
   ∧ valid approval evidence exists
   ∧ approvedRevision = contentRevision being confirmed
   ∧ creates no extra outcome for the same obligation outside policy
```

The core of the migration is bringing data and write paths to the point of enforcing this predicate.

### 3.4. Do not fabricate evidence by copying current state

A dangerous backfill shortcut:

```text
If approved = true:
    contentRevision = 1
    approvedRevision = 1
```

After assignment, the two numbers match. Yet if content was modified after the old approval, manufactured equality proves nothing about a genuine decision.

Similarly, hashing current content only identifies that content. It does not prove an authorized person approved it in the past.

## 4. Inventorying data, write paths, and authority

### 4.1. Classify by evidence

| Data group | What is known | Possible handling |
| --- | --- | --- |
| Not yet approved | No prior decision needs preserving | Initialize revision and continue under new flow |
| Approval evidence with snapshot; current content matches | Grounds exist to translate decision semantics if other conditions hold | Migrate with verification and store provenance |
| Approval evidence exists; current content differs | Decision does not prove current content | Invalidate prior authority for new actions; require appropriate handling |
| Flag only or insufficient evidence | Cannot prove new condition | Mark unverified; require re-approval or handle per policy |
| External obligation or effect already occurred | Cannot pretend it never happened | Reconcile, protect next steps, remediate with audit trail |

"Has logs" does not always mean "has evidence." Logs must sufficiently link decision maker, object, and decided content per requirements.

Matching snapshots also requires meaningful representations and trustworthy historical sources. Do not compare only a `total` column if decisions also cover recipients or other fields.

### 4.2. Do not treat executed orders as drafts

If an order is already confirmed and payment captured, do not reset it to draft to force re-approval and accidentally re-run execution.

You may need historical classification, restricting further actions, verification, or adjustments. The approach depends on accrued obligations and policy for missing evidence.

Retaining historical data for investigation does not mean allowing it as grounds for arbitrary new actions.

### 4.3. Inventory every path able to write

```text
User APIs
Admin APIs
Scheduled jobs
Consumers and retry workers
Data import flows
Repair scripts
Partner integrations
Other migrations or backfills
Still-deployed older versions
```

If one price-editing path fails to increment `contentRevision`, the new invariant can be broken even after all primary APIs are updated.

### 4.4. Audit authority to select the model

Callers must never send `approvalModelVersion = 1` to choose legacy rules.

Authority over active model version, legacy classification, and migration state must belong to authoritative components. A SQL constraint checking only when version equals 2 fails if clients or legacy writers can downgrade the version.

## 5. Defining guarantees for the transition period

### 5.1. You need a transition contract

Let:

```text
I_old: legacy rules and representation.
I_new: target invariant.
I_bridge: mandatory conditions during coexistence.
```

You cannot require merely "able to read both schemas." Specify which actions are accepted on each data group and from what point `I_new` must apply.

An `I_bridge` for this example may include:

1. Never fabricate approval evidence without sufficiently trustworthy sources.
2. From the new enforcement cutoff, all relevant confirmations traverse the decision path enforcing `I_new`; ineligible records must not confirm via boolean fallback.
3. Records migrated to new semantics cannot be mutated by old writers in ways skipping revision updates.
4. Migration never re-executes an already completed obligation or effect.
5. Unresolved objects have explicit status and assigned owners.
6. Business identities, tenants, and evidence links cannot be altered out of process.

Cutoffs can be system-wide or per server-controlled tenant cohort. Scope per wave must be explicit and disallow callers from picking weaker rules.

### 5.2. Choosing how to handle legacy paths

Depending on deployment capabilities, you may need:

- Compatibility builds that read old shapes while enforcing new rules on sensitive writes.
- Routing through a shared protected decision path.
- Holding actions that cannot execute safely during transition.
- Revoking write access of unsupported workers or tools.
- Migrating data cohorts after relevant writers are ready.

If an old program retains permission to mutate content without participating in the revision protocol, adding columns or feature flags in new code does not stop it.

Read compatibility and write compatibility are distinct requirements.

### 5.3. Do not use averages to claim guarantees

"99% of orders backfilled" does not prove every new action is safe. Even a small unmigrated slice remains an accessible target.

Readiness must examine:

```text
Which cohorts meet criteria?
Which cohorts remain held or restricted?
Are there paths bypassing those conditions?
Which writers remain active?
```

Counts aid operations; acceptance criteria determine guarantees.

## 6. Schema expansion and compatible rollout

### 6.1. Add new fields without inventing meaning for old data

The expansion phase can add needed columns or tables allowing explicit expression of "unverified."

Avoid default values that cause:

```text
no evidence yet
```

to be interpreted as:

```text
approved at the right version.
```

For example, an initial revision for the new model may be initialized controllably. Doing so must not implicitly populate `approvedRevision` and approval evidence.

### 6.2. Separate representation version from check-bypass authority

`approvalModelVersion` describes how data is interpreted. It is not a parameter clients can downgrade to invoke old flows.

If constraints enforce rules only on new-version rows, you still need controls over creating or editing old-version rows after cutover.

A conditional constraint does not protect a rule if actors can change the condition themselves to escape the constraint.

### 6.3. Define the source of truth during dual writes

If maintaining both old and new fields temporarily, define:

```text
Which source determines content?
Which source determines approval validity?
Where are legacy fields derived from?
If the two representations diverge, which actions are permitted?
```

Within one database, related writes typically belong in the same decision transaction.

When writing across two services, do not assume two separate writes are atomic. Outbox and sync can propagate changes durably, yet lag and intermediate states exist. Decision paths must account for them.

### 6.4. Prevent dual reads from becoming a downgrade path

A dangerous fallback:

```text
If approvedRevision is missing:
    use approved = true to allow confirm.
```

This fallback preserves the exact weakness the migration aims to eliminate.

You may read old fields to display history or classify records. Permitting a new action must rely on policy and evidence suited to that action.

## 7. Evidence-based backfill with concurrency control

### 7.1. Each record requires a migration decision

A workflow can be:

```text
1. Load object within the exact tenant.
2. Read content and needed historical evidence.
3. Cross-check decision-relevant fields.
4. Classify:
       sufficient evidence to migrate;
       requires re-approval;
       requires reconciliation or manual handling.
5. Write outcome conditionally on expected state and version.
6. Save evidence provenance and migration run identifier.
```

Classification must remain consistent and auditable. Never pick "approved" merely to hit a high completion rate.

### 7.2. If content changes during backfill

Suppose:

```text
A reads snapshot and finds it matches old decision.
B modifies content.
A writes approvedRevision for current content without detecting B.
```

The migration just forged an invalid decision.

Use appropriate locking or conditional updates. The example below illustrates only the branch with sufficient evidence and a validly determined baseline revision:

```sql
UPDATE purchase_order
SET content_revision = :baseline_revision,
    approved_revision = :verified_approved_revision,
    approval_evidence_id = :verified_evidence_id,
    approval_model_version = 2,
    row_version = row_version + 1
WHERE tenant_id = :tenant_id
  AND order_id = :order_id
  AND approval_model_version = 1
  AND row_version = :expected_row_version;
```

"Verified" parameters must come from protected verification steps, never from requests or blind copying.

Zero affected rows means preconditions no longer match; re-read or route to appropriate handling. Never drop conditions and overwrite just to keep a batch moving.

Critical requirement: every writer able to change verified data must participate in versioning or an equivalent coordination protocol. If old writers do not increment `rowVersion`, version checks alone fail to detect their edits.

### 7.3. Backfills must tolerate re-runs and partial failures

A migration job should know:

```text
Which objects are complete?
Which conversion rules and version were applied?
Which evidence source was used?
Which objects conflicted or lacked sufficient info?
If re-run, will it duplicate decisions or events?
```

Checkpoints help resume work without replacing per-record correctness. A batch may commit partially before a process stops.

Do not re-run payments, refunds, or shipments simply because a job is "rebuilding data" for migration. Distinguish normalizing history from executing new effects.

### 7.4. Data lacking evidence needs a real handling path

For orders without final obligations, you can require re-approval or hold actions until conditions are met.

For orders with external effects already emitted, reconcile and decide appropriate remediation. When adjusting, retain links to original transactions rather than erasing incomplete history.

Never assign a system user as approver just to satisfy a constraint when no corresponding decision existed.

## 8. Update all write paths before relying on the new revision

### 8.1. Content changes must be detected consistently

A command altering meaningful content must:

```text
Verify permissions and status.
Compute content and totals from authoritative sources.
Increment contentRevision.
Invalidate decisions that no longer match.
Update compatibility representations if required.
Persist consistently and emit events per chosen mechanism.
```

An approval command must bind the decision to the revision reviewed by the approver. A confirm command must re-verify and guard the decision against contention.

Admin tools or jobs must not directly mutate `total`, `recipient`, or `status` while skipping those steps.

### 8.2. Legacy messages must not silently convert into new intents

An old command might omit `expectedContentRevision`.

Do not automatically fill in the current revision and execute, because the actor may have decided on different content.

Establish policy for legacy messages: verify from trustworthy evidence, route to re-evaluation, reject with tracking, or apply a specified conversion.

Similarly, commands with unclear tenant or actor must not execute under a default tenant or full service privileges.

### 8.3. Preserve business identity and handle retries

A command completed under prior policy may be retried after migration. Identify the original effect and return the outcome per contract rather than re-executing merely because the model version changed.

If a new command requires new rules, never use an idempotency record from a command with different content or scope to skip checks.

Obligation identity and uniqueness must span old and new paths. Two tables or services deduplicating separately do not guarantee the whole system avoids executing twice.

### 8.4. Fencing old writers must be genuinely enforceable

A write generation or contract version can distinguish allowed writers. Yet a `migrationEpoch` column checked only by new code does not stop old code from ignoring it.

Fencing may need to live at shared write paths, database permissions, storage constraints, or planned shutdown and credential revocation of old consumers.

Verify that old writers truly cannot produce off-rule states within migrated scope.

## 9. Cut over on conditions, then contract legacy structures

### 9.1. Readiness criteria

A data cohort can switch to deciding solely under the new model when:

- Relevant writers participate in the new protocol or are blocked from sensitive writes.
- Data with sufficient evidence is accurately migrated.
- Data lacking evidence has handling paths or policy restrictions.
- Legacy commands and pending tasks are classified.
- Needed constraints and authorizations are active in real configuration.
- Concurrency, replays, and surviving version combinations are tested.
- Observability and post-cutover recovery procedures exist.

Not all historical data must become "verified" if a forward-looking target was chosen, yet unclear history must not automatically serve as grounds for off-rule new actions.

### 9.2. Shadow comparison observes only; it creates no authority

You can compute decisions under the new model in shadow to compare with the old model.

Comparison results reveal discrepancies, not proof that an authorized person made a missing decision. Also ensure shadow paths emit no real effects or mutate state as official decisions.

Explain differences according to policy and data. Do not tweak new rules just to make two rates match.

### 9.3. Contracting and removing legacy components

Once no valid consumers or writers rely on old representations, proceed to remove fallbacks, write privileges, and obsolete fields per plan.

Before deleting tables or supporting data, assess:

```text
How long can messages replay?
What do idempotency or tombstone records still protect?
Which evidence do investigation tools require?
Does rollback or recovery need that data?
```

Removing a component is a security-impacting change, not merely schema cleanup.

## 10. When migration moves the invariant enforcement point

### 10.1. Changing data ownership can change guarantees

Suppose refund limits previously held inside a single transaction:

```text
refundedConfirmed + refundReserved <= refundableLimit
```

After splitting services, one service manages captured amounts while another manages refund commands. Two services independently reading "enough remaining" and updating themselves do not automatically provide the old guarantee.

Determine which component or protocol holds authority to claim limit capacity and how every execution path participates.

### 10.2. Keep a single reason-able decision point

Designs can rely on:

- One authority issuing reservations against the shared limit.
- A resource-usage transfer protocol with identity and deduplication.
- Partitioning limits into independent slices where total granted slices never exceed the overall limit.
- A pending-state and coordination model suited to business requirements.

Each choice must prove its own conditions. For instance, limit partitioning holds only if issuing, revoking, and transferring slices never let two places use the same slice.

An outbox durably records intent to publish within a local transaction. It does not by itself make a check spanning two services atomic.

### 10.3. Never let two places act as independent decision authorities simultaneously

During parallel runs, old and new services may each believe they hold execution authority.

Enforce clear ownership rules:

```text
Which object is decided where?
From which checkpoint or generation?
Which side owns pending commands?
How are retries routed?
What mechanism blocks the old side from creating new effects?
```

Merely replicating data between both sides does not solve concurrent dual decision-making. Identifiers and deduplication must also span the entire obligation rather than splitting at new storage boundaries.

## 11. Verifying data and behavior during migration

### 11.1. Oracles must match applicability scope

For a forward-looking target, an oracle can state:

```text
For every accepted confirmation:
    If the object belongs to cutover scope at decision time:
        policy version must be permitted by the system;
        tenant and object must match evidence;
        confirmed content must have matching approval;
        effect count must obey business uniqueness.
```

Do not filter only rows carrying the new version and declare safety. An old writer might create old-version rows post-cutover; that is precisely what you need to catch.

If targeting the full dataset, run matching checks across the entire declared scope, including history. That goal requires a plan for records lacking evidence.

### 11.2. Test matrix

| Scenario | Outcome to prove |
| --- | --- |
| Unapproved order migrated | Gets valid revision without auto-receiving approval |
| Matching approval snapshot with full data | Migrates decision and provenance accurately |
| Snapshot differs from current content | Does not attach prior approval to modified content |
| Only boolean `approved` exists | Does not fabricate evidence with default revisions |
| Two tenants share colliding local IDs | Does not cross-match or overwrite wrong evidence |
| User edits order during backfill | Does not assign approval from stale snapshot |
| Old writer lacking revision support tries to write | Blocked or handled under transition contract without corrupting new data |
| Client picks legacy model version | Does not downgrade enforced rules |
| Backfill stops mid-way and restarts | Does not duplicate decisions, events, or effects |
| Backfill and approve run concurrently | Does not overwrite newer decisions or content |
| Old reader encounters unverified row | Does not use legacy flags to authorize forbidden new actions |
| Legacy message lacks revision | Does not apply intent blindly to current content |
| Retry of command completed pre-migration | Does not trigger a second confirmation or payment |
| Old and new paths receive same obligation | Only policy-permitted effect count occurs |
| Historical confirmed order lacks evidence | Neither re-executed as new nor baselessly marked verified |
| Failure between dual compatibility writes | Never decides from inconsistent representations |
| Shadow runs alongside main flow | Produces no real business effects |
| Cohort-by-cohort cutover | Exact cohort enforced; no path chooses a weaker cohort |
| Rollback after new data exists | Old code does not overwrite new semantics erroneously |
| Restore backup then replay | Does not forget already-occurred external effects |
| Drop legacy tables or fields | Does not lose needed evidence or replay protection |
| Migration complete | Valid flows still create, approve, and confirm properly |

This matrix is an illustrative plan, not results executed against a repository.

### 11.3. Verify at multiple levels

Unit tests fit data classification, snapshot mapping, and guards.

Integration tests are required for constraints, transactions, locks, optimistic locking, and concurrent updates.

Contract tests cover combinations of cross-version readers, writers, producers, and consumers.

Recovery tests cover checkpoints, partial failures, replays, and external effects.

A backfill test passing with zero traffic does not prove correctness under concurrent writers.

### 11.4. Verify real execution privileges and configuration

If the plan relies on old writers losing write access, verify their actual permissions or paths.

If relying on constraints, verify constraints are active across relevant tables and effect paths.

If relying on versions, identify which writers increment versions and which statements could skip them.

Never test under a restricted role while running production under a role able to bypass policies without evaluating the difference.

## 12. Rollback, roll-forward, and limits of undoing

### 12.1. Code rollback does not reverse data semantics

Older code may read the `approved` column without understanding:

```text
contentRevision
approvedRevision
unverified evidence markers
revision-bound commands
legacy classification rules
```

If allowed to write again, it can destroy links created by the new migration.

Rollback plans must state which versions still preserve guarantees, which write paths stay fenced, and which data cannot revert cleanly without losing semantics.

### 12.2. Do not restore bypasses just to cut error rates

Post-cutover, some objects may be blocked for lacking evidence. Re-enabling boolean fallback lets them pass while downgrading committed guarantees.

Distinguish implementation bugs from genuinely ineligible data. Remediate by fixing code, supplying valid evidence, requiring re-approval, or resolving through an authorized exception process.

Exceptions must also be scoped and never fabricate past decisions.

### 12.3. External effects require separate reconciliation

Restoring an old backup does not undo captures, refunds, or shipments.

If internal data rolls back prior to an effect, identify original obligations and reconcile before re-enabling processing that could trigger new effects.

Preserving stable IDs, necessary history, and deduplication mechanisms is part of recovery planning—not just backing up the new schema.

### 12.4. Roll-forward can preserve more information

When new records already hold full evidence and links, fixing bugs via a forward-compatible release may beat forcing data back into lossy legacy shapes.

If data or ledger adjustments are needed, keep links and adjustment rationales per the business model.

Choosing rollback versus roll-forward should rest on invariant preservation, effect state, and tested plans.

## 13. Tracking progress and completion criteria

### 13.1. Business-meaningful metrics

Track:

| Signal group | Purpose |
| --- | --- |
| Object counts by classification | Know verified, re-approval-needed, and reconciliation-needed slices |
| Backfill conflicts | Detect live mutations and retry behavior |
| Rejected legacy writers | Confirm remaining un-migrated writers or misrouted traffic |
| New actions using legacy representation | Detect post-cutover downgrade paths |
| Divergence between dual representations | Check dual writes or mapping rules |
| Backlogged commands by version | Plan handling and deprecation |
| Invariant or constraint violations | Catch invalid data or behavior |
| Duplicate or unknown effects | Keep control over external obligations |
| Age of evidence-missing records awaiting action | Prevent unresolved groups from being forgotten |

Metrics need proper scope and observation checkpoints. While live data changes, comparing counts at two timestamps cannot prove missing or duplicated records.

### 13.2. Reconcile from authoritative sources

Check relationships among:

```text
Confirmed content or snapshot
Approval evidence
Representation version and applied policy
Commands and outcomes
External effects or obligations
Migration history
```

Matching row counts across two tables does not prove evidence links to the right order or approver.

Verification processes must avoid mutating data just to make two sides look identical while erasing clues about root causes.

### 13.3. Completion criteria must state exact scope

A migration reaches its chosen completion milestone when:

1. Every action within target scope is enforced by target rules and mechanisms.
2. No writer remains able to bypass mandatory conditions.
3. Data is classified and handled per policy; unverified data is neither misrepresented nor misused.
4. Uniqueness, tenant boundaries, and business identities hold across old and new paths.
5. Backlogged messages, replays, and recovery have defined handling.
6. Evidence exists for concurrency, version combinations, and key failure branches.
7. Legacy parts are retained or retired per defined criteria.
8. Remaining exceptions and risks have owners and review criteria.

If only a forward-looking goal was targeted, reports must state that explicitly. Never relabel it "all history meets the new invariant" when old records still lack evidence.

### 13.4. Practices that commonly cause migrations to fail security

| Practice | Consequence |
| --- | --- |
| Filling `approvedRevision` from current revision for all `approved` orders | Creates false alignment between decision and content |
| Using client model version to choose rules | Opens a downgrade bypass |
| Dual writing without a clear decision authority | Two representations can yield conflicting conclusions |
| Relying on `rowVersion` while old writers skip incrementing it | Fails to catch concurrent updates |
| Protecting only primary endpoints | Jobs and admin tools can break invariants |
| Minting new obligation IDs during system move | Loses recognition of already-occurred effects |
| Resolving legacy records by re-running workflow | Can charge, refund, or ship a second time |
| Purging deduplication data too soon | Old replays look like new commands |
| Rolling back code while re-opening old write rights | New data corrupted under incompatible semantics |
| Measuring only backfill percentage | Misses whether actions outside migrated cohorts bypass controls |

## 14. Invariant migration plan template

```text
Migration name:
Scope and owners:

Legacy invariant:
Target invariant:
Representation changes:
Enforcement location changes:
Forward-looking or full-dataset goal:

Data and evidence:
Data classifications:
Sufficient criteria to migrate:
Unprovable records:
Policy for accrued obligations:
Provenance to retain:

Transition contract:
Enforcement cutoff:
Remaining writers and readers:
Held or restricted actions:
Version-downgrade prevention:
Preserving tenants and permissions:

Technical plan:
Schema expansion:
Decision authority during dual write:
Dual-read rules:
Concurrency protocol:
Backfill and checkpoints:
Partial-failure and re-run handling:
Legacy commands, retries, and idempotency:

Cutover:
Readiness criteria:
Migration cohorts:
How legacy writer fencing is verified:
Required constraints and config:
Fallback and legacy removal plan:

Verification:
Oracle:
Control datasets:
Concurrency:
Version combinations:
Replay and recovery:
Evidence and conclusion limits:

Rollback or roll-forward:
Permitted conditions:
Irreversible data:
External effects requiring reconciliation:

Operations:
Metrics and alerts:
Reconciliation:
Exception owners:
Completion criteria:
Remaining risks and review criteria:
```

In the revision-bound approval example, what must be proven post-cutover is that modified content cannot be confirmed using flags or prior decisions lacking sufficient evidence. Unclear historical records must continue to be governed honestly, while all write paths and recovery flows preserve that exact guarantee.
