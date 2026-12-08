# State Persistence

An order changed to `APPROVED` in memory does not mean the approval decision has been durably saved. A succeeding status-update query is also insufficient if the approval snapshot was not saved alongside it, or if another writer can overwrite it with stale data.

**State persistence** is representing and storing business state so the system can reload, resume processing, and preserve rules across concurrency, process crashes, or restarts. In business logic security, what must be persisted is not merely a state name, but the facts that give that state meaning.

Within the **Domain State** chapter, this lesson focuses on persisting states, versions, decisions, and commitments properly. The running example is an order requiring approval before payment, combining transactions, object-level authorization, idempotency, and asynchronous processing.

## 1. In-Memory State Differs from Accepted Persisted State

A change can pass through multiple milestones:

```text
Create or load object in memory
→ check conditions and compute new state
→ send write command
→ transaction commits
→ another system receives information
→ external side effect is confirmed.
```

These milestones are not synonymous.

| Milestone | What Can Be Asserted | What Is Not Automatically Asserted |
|---|---|---|
| Setter or domain method ran | Object changed in process memory | Change was persisted |
| Write or flush executed | Data entered the persistence path per mechanism | Final transaction committed |
| Commit confirmed | Local change accepted under configured storage durability | All replicas, caches, and other services updated |
| Message sent | Delivery was attempted or acknowledged per protocol | Consumer applied it exactly once |
| Provider confirmed effect | Protocol evidence exists for that effect | All local state has been reconciled |

Understand your database's actual durability guarantees in production configuration. Never assume all acknowledged writes offer equal resilience against hardware faults, network loss, or failover.

### 1.1. Success Reported to Callers Must Have Clear Semantics

If an API returns "approved," the contract must specify whether the decision committed or was merely accepted for later processing.

If it was only accepted, describe that state accurately. A premature success label can lead users or consumers to perform the next step before authority is established.

Conversely, a lost response does not prove the transaction failed. Data may have committed right before the connection dropped; retries must recognize the existing operation.

## 2. What Must Be Persisted for State to Have Meaning?

Suppose an order has these states:

```text
DRAFT
→ PENDING_APPROVAL
→ APPROVED
→ PAYMENT_PENDING
→ PAID
```

A single `status` field cannot answer:

- Which tenant and buyer does the order belong to?
- Which content revision was approved?
- Who had authority to approve, and under which policy?
- What amount, currency, and terms are authorized for execution?
- Which payment intent is in progress?
- Which capture backs the `PAID` state?
- Which version is a writer updating against?

Persisted data can be grouped into categories:

| Group | Example | Role |
|---|---|---|
| Identity and scope | Tenant, order ID, creator | Preserve relationships and object-level permissions |
| Current content | Line items, quantities, authoritative price, currency | Describe current business content |
| Lifecycle state | Draft, pending approval, approved | Determine permitted next actions |
| Versioning | Content revision, aggregate version | Bind decisions and detect stale writes |
| Decisions | Approval, snapshot, principal, policy | Prove authority for specific content |
| Commitments and effects | Payment intent, operation, provider reference | Resume processing and avoid duplicate execution |
| Traceability | Audit and causal links | Explain changes that occurred |
| Forwarding | Outbox or equivalent mechanism | Publish post-commit work durably |

Everything does not have to live in one table. Ensure the storage model can represent and enforce the required relationships.

## 3. Writing Invariants for Persisted State

In the example, rules include:

| Code | Invariant | Possible Violation |
|---|---|---|
| P1 | Every object and sensitive relationship preserves tenant scope | Order in tenant A references approval in tenant B |
| P2 | Approved state has an authoritative decision for matching content | Writing `status=APPROVED` without a decision |
| P3 | Material content changes update revision and decision validity per policy | Editing quantity while keeping old approval |
| P4 | Writers never silently overwrite newer changes with stale data | Full-object save restores outdated state |
| P5 | Locally coupled changes commit or roll back under the same contract | State updated without required snapshot or outbox |
| P6 | Retries do not create extra objects or effects for the same operation | Lost response leads to creating a second intent |
| P7 | Unknown-outcome data is never interpreted as unexecuted | Timeout resets order to a state allowing fresh capture |
| P8 | Reloading and recovery never automatically replay effects | Loading an order from storage resends payment request |

Invariants must hold at defined boundaries, typically local state after commit and corresponding execution decisions.

A lagging projection is not necessarily a violation of P2 if the authoritative source holds full data. However, using a lagging projection to grant a new side effect without proper guarantees creates a different vulnerability.

## 4. Persist State and Evidence with Explicit Relationships

An illustrative relational model:

```text
orders
  tenant_id, order_id
  status
  content_revision
  row_version
  current_total_minor, currency
  active_approval_id
  active_payment_intent_id

order_approvals
  tenant_id, order_id, approval_id
  content_revision
  approved_total_minor, currency
  approver_id
  policy_reference
  decided_at
  validity_information

payment_intents
  tenant_id, order_id, intent_id
  approval_id, content_revision
  amount_minor, currency
  operation_reference
  execution_state
```

This is a conceptual structure, not a complete schema. A product may store content snapshots elsewhere or use a different data model.

### 4.1. Decisions Must Reference Content That Cannot Be Mutated Underneath

If an approval references only "the current order," editing the order erases what the approver actually saw.

Persist an immutable snapshot or reference an immutable revision. That data must remain readable for as long as decisions need to be explained.

Never maintain two copies both treated as authoritative without a consistency mechanism. If copying totals into approvals and intents, specify which copy locks the terms and which ones must match it.

### 4.2. Tenant Scope Must Be Part of Relationships

If IDs are unique only per tenant, primary and foreign keys must express that scope. Even when IDs are globally unique, keeping tenant relationships explicit aids policy enforcement and auditing.

A foreign key proves a target row exists per declared relation. It does not prove the approver had permission, the approval remains valid, or content satisfies policy.

## 5. Distinguish Content Revision from Write Version

Two concepts are frequently conflated:

- **Content revision:** identifies the content version affecting business decisions.
- **Row version or aggregate version:** detects changes and controls concurrent writes per storage protocol.

Example:

| Action | Content Revision | Aggregate Version |
|---|---|---|
| Submit content rev 7 | Stays 7 | Increments on change |
| Approve rev 7 | Stays 7 | Increments |
| Edit quantity | Becomes 8 | Increments |
| Record intent for valid rev | Matches permitted rev | Increments |

Exact increment conventions are a modeling choice. What matters is that all relevant writers follow the convention consistently.

### 5.1. Revisions Do Not Prove Authority by Themselves

A revision number supplied by a client is merely an expectation to check against. It does not prove that revision was approved.

Even when revision numbers match, ensure every material content change actually updates the revision. An import path modifying data without incrementing the number renders comparisons meaningless.

### 5.2. Versions Do Not Replace Object-Level Authorization

Knowing the current version number does not grant permission to modify an order. The server must still authenticate, establish tenant scope, and authorize the action on the specific object.

Conditional updates should include both scope and version rather than relying solely on an ID and version known to the caller.

## 6. Transaction for a Complete State Transition

Suppose an approver approves an order in `PENDING_APPROVAL`. A transaction may include:

```text
BEGIN
  Load order within verified scope.
  Verify permissions and approval preconditions.
  Create decision snapshot for the reviewed content.
  Transition order to APPROVED using conflict-protection protocol.
  Write mandatory audit record.
  Write outbox entry if decision must be published.
  Write idempotency outcome per contract.
COMMIT
```

If inserting the snapshot succeeds yet updating the order fails because the version changed, the snapshot and coupled records must roll back per chosen contract.

A transaction protects only resources truly inside its boundary. Two repositories backed by independent data sources do not become atomic merely by being called inside one method.

### 6.1. Never Publish Committed Facts Before Commit

If an "order approved" message is sent before commit, consumers may trigger the next step even though the transaction later rolls back.

If you commit first and send afterward via an unreliable step, the process may crash in between and lose the message. An outbox or equivalent protocol couples state mutation with work to be forwarded.

### 6.2. In-Memory State After Rollback

An object mutated in memory by a domain method no longer reflects persisted state if the transaction fails.

Do not place that object into cache or use it to return success. On retry, reload and re-evaluate within an appropriate processing boundary instead of trying to save the stale snapshot as-is.

## 7. Preventing Overwrites with Stale Data

A common bug:

```text
T1 reads order in PENDING_APPROVAL, version 12.
T2 cancels request or edits content, saving version 13.
T1 saves the entire loaded object and sets APPROVED.
Result: T2's change can be overwritten if conflict detection is absent.
```

Use an appropriate coordination mechanism, such as locking, optimistic locking, or conditional updates.

### 7.1. Conditional Update Illustration

```sql
UPDATE orders
SET status = 'APPROVED',
    active_approval_id = :serverCreatedApprovalId,
    row_version = row_version + 1
WHERE tenant_id = :trustedTenantId
  AND order_id = :orderId
  AND status = 'PENDING_APPROVAL'
  AND content_revision = :reviewedContentRevision
  AND row_version = :loadedRowVersion;
```

Check the affected row count. Failing to update is not a reason to drop the conditions and overwrite with higher privileges.

This statement assumes the approval was created from authoritative data, properly linked, and inside an appropriate transaction. It does not by itself perform all permission or approver-limit checks.

Every path mutating the aggregate must obey compatible versioning. A silent bulk update that skips incrementing version blinds other writers to changes.

### 7.2. Locks Must Also Have the Right Scope

Locking the order row coordinates operations on that order if other paths use compatible locking.

It does not automatically protect shared organization budgets, permissions being revoked elsewhere, or an approval being independently revoked without coordination. Identify all data participating in the decision and protect it per effective-time contract.

### 7.3. Never Blindly Retry

After a conflict, reloading and re-checking guards may yield a different outcome. If the order was cancelled or content changed, the old operation may no longer be allowed.

Retrying should never mean "keep forcing the write until it succeeds." In particular, never re-execute an external side effect as a fresh obligation merely because persisting state hit a conflict.

## 8. Java Service Illustration with Explicit Persistence Contracts

The following uses a transaction abstraction to highlight boundaries. The contract of `transactions.required` is that it returns success to the caller only when the transaction has committed per application mechanism; on failure, changes in scope roll back.

```java
public ApprovalResult approve(
        AuthenticatedActor actor,
        ApproveOrderCommand command) {

    return transactions.required(() -> {
        OrderState before = orders.loadInTenant(
                        actor.tenantId(), command.orderId())
                .orElseThrow(OrderNotVisibleException::new);

        authorization.requireMayApprove(actor, before);

        var replay = idempotency.findAuthorizedReplay(
                actor, before, command);
        if (replay.isPresent()) {
            return replay.get();
        }

        approvalPolicy.requireApprovable(
                actor, before, command.expectedContentRevision());

        ApprovalSnapshot approval = approvalFactory.create(
                actor, before, clock.instant());

        approvals.insert(approval);

        int changed = orders.approveIfUnchanged(
                before, approval.id());
        if (changed != 1) {
            throw new ConcurrentOrderChangeException();
        }

        ApprovalResult result = ApprovalResult.from(approval);
        audit.append(OrderApproved.from(actor, before, approval));
        outbox.append(ApprovalRecorded.from(approval));
        idempotency.recordResult(actor, command, result);

        return result;
    });
}
```

This illustrates application-service level code. Types, repositories, and transaction mechanisms must be implemented according to the actual application.

Underlying requirements:

- Actor and current tenant come from verified sources.
- Action permissions and state preconditions are kept distinct, even when returning a prior replay.
- The snapshot captures exact approved content without taking authority fields from payload.
- `approveIfUnchanged` enforces required scope, state, revision, and version.
- Failures writing mandatory audit, outbox, or results must not let the transaction partially commit.
- Two requests racing for an idempotency key need atomic claiming and clean rollback on conflict.
- If shared limits or permissions can change concurrently outside the order, coordinate that data.
- No payment provider calls happen inside this illustration.

Method names like `save` or `load` do not imply all guarantees. Repository contracts must specify scope, versioning, and failure-to-update semantics.

## 9. Storage Constraints Protect State but Do Not Replace All Policy

Constraints can block:

- Missing required fields.
- States outside allowed sets.
- Invalid monetary amounts or counters per model.
- Non-existent foreign references.
- Duplicate operation identifiers within defined scopes.

However:

| Constraint | What It Does Not Automatically Prove |
|---|---|
| `CHECK status IN (...)` | Whether the source-to-target transition is valid |
| `active_approval_id NOT NULL` in approval-requiring states | Whether the approval matches content and authoritative origin |
| Foreign key | Whether the principal had authority to perform the action |
| Unique operation key | Whether different keys still duplicate the same obligation |
| Positive amount | Whether the value came from an authoritative pricing source |

Constraints and application policy need clear division of duty. You do not need to duplicate every dynamic rule inside the database, yet core persistence relationships should not rely solely on every writer being careful.

Money requires explicit units and currency, sufficiently wide data types, and rounding rules if applicable. Storing a number accurately still does not stop storing prices from an untrusted source.

## 10. Persist Commitments First, Execute Externally per That Commitment

An `APPROVED` order must not be marked `PAID` immediately just because a provider call is about to happen.

A flow can look like:

```mermaid
flowchart LR
    A[Order with valid decision] --> T[Transaction grants intent]
    T --> P[PAYMENT_PENDING and outbox]
    P --> W[Worker claims exact obligation]
    W --> E[Provider processes]
    E --> S[Confirmation or reconciliation]
    S --> D[Transaction records outcome]
```

The intent must lock the target object, amount, currency, decision, and related operation ID. Workers execute the exact intent rather than recomputing a different effect from current data that may have changed.

### 10.1. Unknown Outcomes Must Be Persisted Durably

If the provider may have processed a request while the system timed out, retain enough data to query and reconcile.

Never reset back to `APPROVED` or `NOT_STARTED` simply because an outcome could not be recorded. Doing so lets a new request trigger a duplicate charge.

### 10.2. Duplicate or Late Callbacks

Outcomes must bind to the exact intent and obligation. Applying success must deduplicate while keeping state and counters consistent.

A callback from an old execution attempt must not erroneously overwrite the current obligation. At the same time, if evidence shows a real effect occurred, persist the truth and reconcile rather than discarding it just because the expected state changed.

### 10.3. Outbox and Consumers

A publisher may send successfully then crash before marking sent, causing redelivery. Consumers must identify stable events or obligations and process duplicates safely.

Message delivery count is not business execution count. Authoritative states and identifiers must reflect that distinction.

## 11. Source of Truth, Caches, and Read Models

A system may maintain:

- Authoritative business records.
- Caches.
- Read replicas.
- Search indexes.
- Dashboards or event-built projections.

They differ in freshness and purpose. Define which source holds authority when granting new side effects.

### 11.1. Stale Data May Suffice for Display but Not for Granting Authority

A list view might temporarily show `APPROVED` while the source already revoked approval validity. If the payment command reads the authoritative source and enforces proper guards, stale display data will not by itself cause an invalid side effect.

If commands trust state supplied by the browser or cache without proper guarantees, lag turns into an abuse vector.

### 11.2. Never Update Caches as Though Transactions Always Succeed

Writing mutated objects to cache before commit can expose states that were never accepted.

Cache update or invalidation must tie to committed changes and handle retries, lag, and permission scopes. Response caches must also distinguish tenants and allowed visibility levels.

### 11.3. Reads Must Still Enforce Object-Level Authorization

Storing `tenant_id` accurately does not automatically make every query safe. Repositories and read paths must enforce the scope the acting principal is permitted to access.

Loading an entity by ID does not justify returning all fields. Cost prices, approval notes, and internal data still require appropriate output contracts.

## 12. Current-State Storage, History, and Event Sourcing

Storage can be organized in several ways:

| Model | Primary Source for Knowing State | Key Considerations |
|---|---|---|
| Current-state persistence | Current row or document | Requires versioning, links, and sufficient history for critical decisions |
| State with audit or outbox | Current row, plus trails and forwarding | Audit or outbox is not automatically enough to rebuild the entire domain |
| Event sourcing | Canonical event stream per chosen model | Concurrency-controlled appends, schema evolution, and side-effect-free replay |

Having an outbox table does not make an application event-sourced. An outbox may be pruned after dispatch and omit events needed to reconstruct full state.

### 12.1. Snapshots and Events Have Distinct Roles

In event sourcing, snapshots accelerate recovery from a specific stream position. Know which stream and version they correspond to, and how to read them when schemas evolve.

In current-state persistence, canonical records hold direct authority. Never apply assumptions from one model to the other without identifying the source of truth.

### 12.2. Replay Must Not Re-Trigger Side Effects

Reconstructing state from records or events must never call external providers again, reissue entitlements, or create new out-of-contract obligations.

Separate applying events to rebuild state from issuing execution commands. Historical decisions must also not be rewritten by evaluating current permissions and policies as if they applied retroactively.

## 13. Rehydration, Migrations, and Out-of-Band Writers

### 13.1. Reading Back Is Not Creating Anew

An already-approved order must not pass through a draft-opening factory and lose its state, approval, and operations.

Separate creation paths from rehydration paths. Unreadable data or broken relationships must be treated as data integrity issues, not silently coerced into a convenient state.

### 13.2. Migrations Must Preserve Semantics

When introducing new states, revisions, or snapshots, account for how old and new writers coexist.

Never backfill all approval-lacking orders as "auto-approved" merely so a new schema passes checks. Provide conversion policies, evidence sources, and proper handling states for under-substantiated records.

Unrecognized state values must never be arbitrarily mapped to `DRAFT` or `APPROVED`. That can erase history or wrongly grant authority.

### 13.3. Restoring from Backups

After a restore, local data may lag behind external effects that already occurred. A payment capture may have completed after the backup timestamp without the restored database knowing.

Reconcile operations, external sources, and dispatch positions before re-executing uncertain obligations. Never wipe idempotency tables or reset states merely to make jobs run again.

Restored outbox or deduplication tables can also cause messages to resend. Guarantees must be evaluated across the entire recovery chain, not a single table.

### 13.4. Operational Tools and Direct Writes

Clean APIs are insufficient if scripts, batch jobs, or support accounts can mutate states arbitrarily without preserving revisions and links.

Restrict write privileges, use contract-bound admin commands, enforce storage constraints, and audit appropriately. Your assurance scope must reflect the principals that can actually alter data or controls.

## 14. Testing State Persistence Under Concurrency and Mid-Flight Faults

| Scenario | Guarantee to Verify |
|---|---|
| Valid approval | State, snapshot, and references match after commit |
| Wrong object or tenant | No out-of-scope reads or writes |
| Two writers on same version | No silent overwrites; conflicts handled per contract |
| Content edit racing with approval | No decision applied to wrong content |
| Insert approval succeeds, order update fails | Partial decision is never treated as effective |
| Fault after state change before mandatory audit or outbox | Changes in same transaction roll back |
| Committed but response lost | Retries correlate to existing outcome without new effects |
| In-memory object mutated but transaction failed | Stale state never cached or returned as success |
| Publisher sends then crashes before local ack | Redelivery produces no extra out-of-contract effects |
| Worker times out after external call | Retains sufficient state and IDs for reconciliation |
| Duplicate or late callbacks | Outcomes never misapplied or doubled |
| Reading from lagging source | Stale read cannot bypass effect-granting guards |
| Rehydrating persisted data | Preserves exact state and never replays side effects |
| Legacy schema or unknown status | Never defaults to a higher-privilege state |
| Restoring from backup | Never assumes effects absent from backup did not occur |
| Batch or admin tools | Still preserve versions, scopes, and invariants |

Unit tests suit state transitions and snapshot contents. Integration tests are needed for transactions, conditional updates, locks, and database constraints.

Crashes or mid-flight faults should be reproduced in a clearly observable test environment. Do not merely assert that a repository method was called; inspect actually committed data and effects across boundaries.

Beyond responses, compare states, versions, approvals, intents, audits, outboxes, and execution counts against simulated or sandbox external components.

## 15. Observability and Designing Persistence Contracts

Signals worth monitoring include:

- Orders in approval-requiring states lacking matching relationships.
- Current content mismatching active snapshots.
- Intents lacking authoritative provenance or with broken links.
- Operations lingering in unknown states.
- Abnormal spikes in write conflicts.
- Stalled outboxes or unreadable messages.
- Writers bypassing version protocols or orphaned records left by admin tools.

Monitoring requires consistent data and clear observation checkpoints. Never equate a lagging projection with a violation in the canonical source; conversely, zero alerts does not prove all write paths are covered.

For a new state transition, follow this sequence:

1. Identify which data is authoritative and what the state means.
2. List content, decisions, and commitments that must persist together.
3. Choose revision and versioning protocols for writers.
4. Enforce object-level authorization within the right scope.
5. Lock down transaction boundaries and conditional write clauses.
6. Bind audit, idempotency, and forwarding to committed changes.
7. Separate local commits from external side effects.
8. Model unknown outcomes, retries, and reconciliation.
9. Separate creation, rehydration, replay, and recovery.
10. Test under concurrency, lost responses, and mid-step faults.

A concrete contract might read:

> When approving an order, the system persists the decision for the exact content and transitions state using version conditions within the same transaction as required records. Writers holding stale data cannot overwrite newer changes. Post-commit, work forwards durably; retries and recovery must preserve obligation identity and never automatically re-execute effects.

Persisting business state means preserving truth and authority across time, concurrency, and failures. When states, versions, evidence, and commitments are stored with clear relationships, the system can resume safely without skipping rules or repeating past effects.
