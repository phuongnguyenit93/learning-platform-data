# Retention boundary: data retention and usage boundaries

## 1. Objectives and scope

In the **Privacy Rules** chapter, a retention boundary defines which data may still be stored, for which purposes it may still be used, until what point in time, and how it must be handled upon expiration.

A system does not protect privacy merely by running a nightly deletion job. If expired data can still be searched, exported to reports, or dispatched by a stale job, business rules are still violated.

Within business logic security, at least three things must be protected:

1. Do not continue using data beyond the purpose and duration permitted by policy.
2. Do not delete or mutate data in ways that break active business invariants.
3. Do not let expired or processed data reappear through retries, replays, synchronization, or restores.

This lesson focuses on technical design. Illustrative durations do not define a specific organization's retention obligations; real durations must come from policies established by authorized owners.

After this lesson, you can specify a complete retention boundary, enforce it across read and asynchronous processing paths, build stateful purge workflows, and test resistance against data resurrection.

## 2. Three boundaries that should not be conflated

### 2.1. Use boundary

**Use boundary** answers: at the current moment, may the data still be used for the requested purpose?

For example, contact details once used to handle a support case do not automatically remain exportable to a customer-care outreach list after that purpose's duration ends.

Still storing a piece of data does not mean it may still be used for every activity.

### 2.2. Storage and deletion boundary

**Storage boundary** answers: which data copies still exist, where, and until when under each storage tier's policy?

Distinguish between:

- Usage expired.
- Eligible to begin deletion.
- Ordinary access blocked.
- Removed from online systems.
- In-scope copies handled, including backup lifecycles.

These milestones may differ, yet their differences must be documented and controlled. Do not use the phrase “deleted” for every milestone.

### 2.3. Authority boundary

**Authority boundary** answers: who may set, alter, extend, pause deletion, or confirm completion?

If any employee can push `retained_until` far into the future, a technically sound purge workflow no longer protects policy.

Changing retention is a sensitive business operation. It requires appropriate permission, scope, reason, versioning, and auditing.

| Question | Control example |
|---|---|
| May it still be used for support? | Check purpose and expiration on read paths |
| May deletion be delayed? | Hold with owner and approved scope |
| Removed from search yet? | Confirmation from indexing component |
| Do backups still contain data? | Track backup lifecycle and restore procedures |
| Did anyone alter retention periods? | Audit policy and metadata changes |

## 3. Specifying a complete retention boundary

A rule stating only “retain for 30 days” omits critical details.

### 3.1. Required components

| Component | Question to answer |
|---|---|
| Object | Which record, data field, file, event, or related group? |
| Subject and tenant | Which permission scope does the data belong to? |
| Purpose | Why is it being retained or used? |
| Start anchor | Measured from creation, case closure, or a specific state transition? |
| Time rule | Absolute duration or calendar-based? Which time zone? |
| Usage expiration | When must usage for that purpose stop? |
| Deletion conditions | When is it eligible for purge, and what exceptions exist? |
| Copies | Which databases, caches, indexes, queues, artifacts, logs, and backups apply? |
| Hold | Who may place, lift, and review it? |
| Enforcement mechanism | Which synchronous gates, background jobs, propagation, and reconciliation? |
| Evidence | Confirmation to what level, within what scope? |
| Failure policy | What to do when metadata is missing or status cannot be checked? |

A single object may contain multiple field groups with different lifecycles. For instance, fields needed for reconciliation may require different handling than free-form notes or attachments containing personal data.

Do not default to taking the longest period and keeping every field of the object unchanged.

### 3.2. Technical contract example

Suppose internal policy selects the following for a support case type:

```text
Reference anchor:
  closed_at recorded by server when case validly closes

Support content usage period:
  use_until = closed_at + 30 absolute days

Convention:
  now < use_until  -> usable if other authorization conditions also hold
  now >= use_until -> not usable for ordinary support purpose

Purge:
  starts once erase_eligible_at is reached,
  no active hold exists, and processing conditions are met

Scope:
  primary content, attachments, caches, indexes, and related exports

Backups:
  follow published separate lifecycle;
  every restore must prevent expired data from re-entering service
```

“Usable” does not mean “unconditionally permitted.” Callers still need permission on the case, matching tenant, and matching purpose.

The 30-day figure is an illustrative assumption. It is not a universal duration for all data types.

### 3.3. Do not let unrelated activity extend the lifecycle

Using `updated_at` as a default anchor can cause the following actions to unintentionally extend data life:

- Opening a record to view it.
- Re-syncing from another system.
- Editing a technical field.
- Replaying an old event.
- Retrying case closure.

The start anchor must bind to an authoritative business event. Reopening a case, if permitted to alter retention, must follow an explicit rule rather than silently overwriting history.

## 4. Invariants to protect

### 4.1. Privacy invariants

1. Data past its usage expiration must not traverse ordinary read paths merely because purge has not run yet.
2. Holds preserve data within approved scope without granting new usage permissions.
3. Tenant and permission scope must not be taken unverified from client-supplied data.
4. Workers, exports, and data-sending tasks must check boundaries at actual usage time.
5. Copies must not retain indefinite lifecycles simply because the primary source was handled.
6. Stale events or copies must not restore expired or purged data.
7. Completion status must accurately reflect the confirmed scope.

### 4.2. Business invariants

Data deletion must coordinate with active rules, for example:

- Recorded transaction totals remain reconcilable as designed.
- A refund cannot be executed twice due to lost deduplication records.
- Relationships between approvals and approved operations remain verifiable within retainable scope.
- Canceled jobs or revoked data cannot become ready outputs written by stale workers.

Not every invariant requires retaining full personal data. Design minimal records, references, or dedicated structures aligned with active purposes.

Replacing a name with an identifier is not enough to call it anonymous. If linkability or back-tracing through other data remains possible, it still requires protection under the corresponding model.

### 4.3. Logic violation example

A history export API checks case permission but ignores expiration:

```text
if user.canRead(case):
    export(case.fullContent)
```

This check is insufficient. The gate must also evaluate purpose, active boundary, processing state, and field scope:

```text
can_access
  = matching tenant
    AND permission on object
    AND permitted for requested purpose
    AND data still within use boundary
    AND state permits returning data
```

If retention metadata is missing or inconsistent, never silently assume the data never expires.

## 5. Time, policy versions, and state transitions

### 5.1. Time conventions

Align on:

- Using server time or a controlled time source.
- Storing absolute timestamps in UTC where appropriate.
- Whether the end boundary is inclusive or exclusive.
- Acceptable clock skew.
- Policy for timestamps arriving from source systems.
- How late-arriving events are handled.

In this lesson, `use_until` is an exclusive end boundary: at that exact instant, ordinary usage is already disallowed.

“30 absolute days” and “one calendar month” are not synonymous. If policy uses calendar semantics, define the time zone and calculation rule; do not convert every case into a fixed number of seconds.

### 5.2. Store enough to explain decisions

Metadata may include:

```text
tenant_id
entity_reference
purpose_code
retention_anchor
use_until
erase_eligible_at
policy_version
lifecycle_version
retention_phase
hold_reference
```

Real data may require richer models when multiple purposes coexist. Do not cram distinct purposes into one timestamp and lose explainability.

Policy changes must specify whether they apply retroactively, which objects are affected, and how metadata is migrated. Do not treat deploying new config as proof that all old records have been updated.

### 5.3. Preventing re-opening due to clocks or replays

A record that has transitioned to an expired state must not revert to active use merely because:

- A server clock drifted backward.
- A worker read an old snapshot.
- A replay wrote an earlier policy version.
- A backup was restored.

Monotonically progressing states and versions per workflow are required. If the organization permits extension or reuse under a new decision, that must be an authoritative state transition with its own history.

Comparing timestamps on an old record alone does not provide this anti-reopening guarantee.

## 6. Retention state machine

### 6.1. Separating from primary business state

Case states like `OPEN` and `CLOSED` are insufficient to express whether content remains usable or has been deleted.

An illustrative retention model:

```mermaid
stateDiagram-v2
    [*] --> IN_USE
    IN_USE --> USE_EXPIRED: usage period ends
    USE_EXPIRED --> PURGE_PENDING: eligible for deletion
    PURGE_PENDING --> PURGING: valid claim
    PURGING --> ONLINE_PURGED: online copies processed
    ONLINE_PURGED --> ERASURE_COMPLETE: remaining scope confirmed
```

Holds should be modeled as scoped preservation conditions rather than necessarily a state replacing all others.

A record can be past usage expiration while under hold. It does not return to `IN_USE` simply because a hold is active.

### 6.2. Meaning of each state

| State | Meaning |
|---|---|
| `IN_USE` | May still be used if unexpired and other permissions pass |
| `USE_EXPIRED` | Ordinary usage paths must deny |
| `PURGE_PENDING` | Scheduled for processing; deletion not yet claimed |
| `PURGING` | Executing deletion or transformation steps |
| `ONLINE_PURGED` | Declared online scope confirmed |
| `ERASURE_COMPLETE` | Completion criteria met across entire committed scope |

If backups still contain data, do not report that all copies are deleted merely because the primary database lacks the row.

Coordination info or anti-resurrection markers may be kept for their own dedicated purpose. The “complete” scope must explicitly state this; never claim all identifiers were eliminated if linkable metadata remains.

### 6.3. State transitions must be conditional

Example of claiming a purge:

```text
claim succeeds only if:
  phase == PURGE_PENDING
  AND lifecycle_version == expected_version
  AND no active hold exists
  AND current time and active policy permit purge

on success:
  phase = PURGING
  lifecycle_version increments
  record purge_attempt_id
```

Checking holds and claiming purge must be synchronized via transactions or an equivalent mechanism within the authoritative boundary.

If placing holds and claiming deletions happen in two places without coordination, one side can report “held” while the other deletes.

### 6.4. Hold arriving after purge has begun

You cannot guarantee retaining already-deleted data just by writing a hold flag afterward.

Define when a hold takes effect and what happens if the request arrives too late. The system must not report a full-integrity hold as successful when it can no longer be fulfilled.

This scenario requires a conflict response or escalation via an authoritative workflow, together with purge progress info. Never auto-restore to “fix” it without an appropriate decision and safety mechanism.

## 7. Enforcing boundaries on read and processing paths

### 7.1. Background tasks do not replace synchronous gates

Suppose data expires at 10:00 while purge runs at 02:00 the next day. That waiting window must not become extended usage permission.

Read paths must block by boundary even while data remains in storage:

```text
load within right tenant and permission scope
read authoritative retention metadata
check purpose and use_until
check phase and lifecycle_version
return only permitted fields
```

Conditions must exist across all corresponding access paths, not just the main UI:

- Detail APIs and search APIs.
- Exports and reports.
- Internal support tools.
- Analytics or notification tasks.
- Admin endpoints.
- Event processing and sync pipelines.

Never place all protection in hiding UI buttons.

### 7.2. Illustrative Java evaluator

This example only expresses retention decisions for an ordinary purpose. It does not replace permission checks, tenant checks, or atomic state enforcement.

```java
import java.time.Instant;
import java.util.Objects;

public final class RetentionBoundary {
    public enum Phase {
        IN_USE,
        USE_EXPIRED,
        PURGE_PENDING,
        PURGING,
        ONLINE_PURGED,
        ERASURE_COMPLETE
    }

    public record Snapshot(
            Instant useUntil,
            Instant eraseEligibleAt,
            boolean holdActive,
            Phase phase,
            long lifecycleVersion) {

        public Snapshot {
            Objects.requireNonNull(useUntil);
            Objects.requireNonNull(eraseEligibleAt);
            Objects.requireNonNull(phase);

            // Simple contract of this example:
            // not eligible for purge before usage expires.
            if (eraseEligibleAt.isBefore(useUntil) || lifecycleVersion < 0) {
                throw new IllegalArgumentException("Invalid retention snapshot");
            }
        }
    }

    public record Decision(
            boolean ordinaryUseAllowed,
            boolean purgeCandidate) {
    }

    public static Decision evaluate(Snapshot snapshot, Instant serverNow) {
        Objects.requireNonNull(snapshot);
        Objects.requireNonNull(serverNow);

        boolean ordinaryUseAllowed =
                snapshot.phase() == Phase.IN_USE
                && serverNow.isBefore(snapshot.useUntil());

        boolean phaseCanBeClaimed =
                snapshot.phase() == Phase.IN_USE
                || snapshot.phase() == Phase.USE_EXPIRED
                || snapshot.phase() == Phase.PURGE_PENDING;

        boolean purgeCandidate =
                phaseCanBeClaimed
                && !serverNow.isBefore(snapshot.useUntil())
                && !serverNow.isBefore(snapshot.eraseEligibleAt())
                && !snapshot.holdActive();

        return new Decision(ordinaryUseAllowed, purgeCandidate);
    }
}
```

Limitations to understand:

- `ordinaryUseAllowed=true` passes only retention; callers still need permissions and right purpose.
- Holds do not turn `ordinaryUseAllowed` true.
- `purgeCandidate=true` is an input to state transition workflows, not an immediate delete command.
- Real data missing a snapshot must follow the failure policy; never skip the gate.
- Special access permissions to handle holds, if any, belong to a separate flow with dedicated permissions and auditing.
- Snapshots and decisions must bind to versions; data must not change out of band between check and use.
- When expiration is detected, the system must persist the state transition so stale snapshots or backward clocks cannot reopen access.
- The condition `eraseEligibleAt >= useUntil` is this example's contract, not a formula for every data model.

This example uses Java 17 record syntax. It does not persist phase updates or resolve races between reads, holds, and purges.

### 7.3. Long-running work needs explicit usage contracts

A job started before expiration does not automatically gain permission to process data indefinitely after expiration.

Define checkpoints before querying, writing outputs, and publishing artifacts. If work must halt at the boundary, workers must re-check and cancel unpublished results.

For long transfers, policies must state the effective boundary for halting transmission, check intervals, and data potentially in transit. Bytes already delivered to recipients cannot be taken back.

## 8. Extending boundaries to copies and derived data

### 8.1. Mapping data

Completion cannot be confirmed without knowing where data went.

A data map may include:

| Where data resides | What to handle |
|---|---|
| Primary database | Fields, rows, relationships, and retention metadata |
| Read replicas | Replication lag; read paths have matching gates |
| Caches | Entries, TTLs, invalidation, and in-app copies |
| Search indexes | Content, snippets, autocomplete, and result filters |
| Object storage | Original files, object versions, and export artifacts |
| Queues, outboxes, dead-letter queues | Payloads, expirations, and replayability |
| Logs, traces, crash dumps | Data accidentally copied during observability |
| Analytics stores | Table copies, temp tables, and report outputs |
| Backups, snapshots | Lifecycle and restoration workflows |
| Derived data | Remaining identifiability or linkability |

Deleting at the source does not automatically propagate to deletion everywhere. CDC can carry delete events, yet consumers still need to understand them, handle retries safely, and confirm state.

### 8.2. Cache TTL is not a complete privacy contract

TTLs help clean up data, but verify actual component semantics:

- Can expired entries still be returned under stale-while-revalidate mechanisms?
- Do clients or other cache tiers retain copies?
- Does a read automatically refresh TTL?
- Do caches store full sensitive fields?
- Can invalidations arrive late or be lost?

Never assume “TTL expired” means every copy is gone or no read path still returns content.

Authoritative gates must protect usage boundaries. For payload-bearing caches, metadata sufficient to check expiration and version must be handled properly; never let cache hits bypass policy.

### 8.3. Search and artifacts often create secondary read paths

Search can keep showing info via snippets even after detail pages deny access.

A CSV or PDF report may combine data from multiple objects with differing expirations. Do not bind file expiration solely to creation time while ignoring source data boundaries.

You may need:

- Artifact lifetimes bounded by related data and purposes.
- Marking artifacts unpublishable when sources expire or permissions change.
- Regenerating a report with invalid data excluded.
- Gates on download paths, not solely on report-generation APIs.

An active signed URL can still permit access per storage semantics. Changing database status alone may not revoke the URL.

If online retention checks are required, the file-serving component must participate in enforcement, or an appropriate revocation mechanism must exist. Short TTLs reduce risk without creating instant revocation guarantees.

### 8.4. Derived data is not implicitly out of scope

Summary tables, metrics, embedding vectors, or pseudonyms may still be linkable to individuals or objects.

Define the purpose, linkability, and lifecycle of derived datasets. Never merely rename a field to `anonymous_id` and drop all controls.

If an organization chooses to produce non-identifiable data per established criteria, dedicated methodology and verification are required. Simple identifier hashing does not prove this.

## 9. Queues, replays, and preventing old data resurrection

### 9.1. Late messages must check current state

Example:

```text
Day 1: create support case and emit event containing content.
Day 40: content expires and is purged online.
Day 45: an old message in the dead-letter queue is replayed.
```

If a consumer performs an `upsert` of the entire payload without checking lifecycle, data can reappear.

Consumers need to know:

- Which entity and lifecycle generation the message belongs to.
- Whether the event version is still valid.
- Whether the object is still permitted to exist or be used for that purpose.
- Whether expiration or deletion markers take precedence over stale updates.

Prefer reference-carrying messages over carrying full sensitive data when architecture permits. However, references also require permission and lifecycle controls; they do not make queues safe by themselves.

### 9.2. Tombstones and generations

A tombstone is a minimal marker indicating that an entity or data generation has ended or been deleted, to reject stale updates.

Semantic example:

```text
entity_reference = E
lifecycle_generation = 4
deleted_through_version = 120

Events for E, generation 4, version <= 120:
  must not recreate data
```

A new generation may be created only by an authoritative business operation. Consumers must not interpret an old payload as a “valid new creation.”

Tombstones may remain linkable to subjects. Keep them minimal, restrict access, and establish dedicated purpose and retention; never keep all deleted data inside them.

### 9.3. Retention of anti-resurrection markers

Marker retention must cover all sources capable of reintroducing old data:

- How long messages can persist or be replayed.
- Lifecycles of restorable backups and snapshots.
- Re-sync windows from external systems.
- Duration for executing and reconciling restores.

If tombstones are deleted before these sources lose the ability to re-emit old data, the system needs another mechanism to block resurrection.

Do not pick durations by guesswork. Analyze all replay paths and define policies for anti-resurrection metadata itself.

## 10. Retention of idempotency and business history

### 10.1. Deleting deduplication records can reopen effects

Suppose a refund operation uses an idempotency key to prevent paying twice. Deleting the deduplication record while old commands can still be resent can cause the system to treat them as new operations.

This is a design tension between data reduction and invariant preservation, not an excuse to keep every payload indefinitely.

Specify separately:

- How long requests remain accepted.
- Idempotency scope and duration.
- Business constraints persisting after detailed data is deleted.
- Minimal data needed to prove an operation ran.
- Behavior after key expiration.

### 10.2. Do not store full requests solely for deduplication

You may not need entire notes, addresses, attachments, or old responses to know an operation already executed.

Depending on the business, deduplication records may include operation reference, well-designed fingerprint, status, and minimal result reference. These fields still require classification and protection.

A payload digest can still permit linkage or guessing if inputs have low entropy. Do not assume it is anonymous data.

When returning results for retries, check current permissions and content boundaries. Idempotency does not grant permission to re-read expired data.

### 10.3. When deduplication contracts expire

Do not use client-asserted timestamps as proof that a request is fresh.

If old commands must be blocked after deduplication records expire, server-managed command identifiers, verified expiration proofs, or remaining business constraints may be needed to reject them.

A deleted record must not be recreated through an update endpoint merely because the system uses `upsert` for convenience. Creation must go through creation conditions and permissions.

Solutions must fit the business domain; no single idempotency TTL fits all operation types.

## 11. Holds and multiple retention purposes

### 11.1. Holds are scoped preservation rights

A hold may require:

```text
hold_reference
authorized_owner
reason_code_or_case_reference
covered_entities_or_fields
effective_from
review_due_at
release_authority
policy_version
audit_reference
```

Never let clients send `hold=true` to evade purge. Never use an ownerless “special” label to retain data indefinitely.

Detailed reasons can also be sensitive. Audits should store references and minimal info rather than copying extra personal content.

### 11.2. Holds do not mean continuing all usage purposes

Content past ordinary usage expiration but preserved under hold must be isolated from:

- Search serving ordinary users.
- Bulk exports.
- Analytics for purposes no longer allowed.
- Notification tasks reusing stale content.

If special access exists to service the hold's purpose, it must have a dedicated access path, permission checks, and auditing.

Lifting a hold does not delete immediately if other conditions remain; it lets the purge evaluation workflow proceed.

### 11.3. Multiple purposes do not mean keeping everything for the longest date

For example, a transaction structure may still need a minimal field set for reconciliation while free-text contact info and support files have expired.

Handling approaches include:

- Separating field groups and data classes.
- Restricting usage purposes.
- Discarding parts no longer needed.
- Keeping appropriate minimal references.
- Maintaining invariant verifiability without keeping excess copies.

Do not mechanically apply “take the maximum date across all policies” to the entire object.

If configured rules conflict, the system must detect them and route to a resolution workflow with owners, deadlines, and alerts. Never silently extend usage rights or delay indefinitely to avoid deciding.

## 12. Backups and restoration workflows

### 12.1. Online deletion and backup lifecycles

Some backup mechanisms do not allow selective per-record deletion. In such cases, describe honestly:

- Which backups may still hold data.
- When those backups reach end of life.
- Who may access them.
- For which purposes data may be used.
- Which procedure prevents restores from bringing expired data back into service.

Never report `ERASURE_COMPLETE` for a scope covering backups if those completion criteria have not been met.

### 12.2. Restores must happen in an isolated zone before serving

An illustrative workflow:

```text
1. Restore into an isolated environment.
2. Load current policy versions and retention states.
3. Apply deletion logs, tombstones, and permission changes after the backup point.
4. Recompute boundaries where needed using approved rules.
5. Clean or lock data no longer usable.
6. Check accompanying indexes, artifacts, and pending tasks.
7. Open traffic only after verification conditions pass.
```

Never bring the system live first and wait for background purge to “catch up.” In that gap, old data can be read, exported, or transmitted.

If deletion logs needed to apply post-backup decisions are missing, never treat the restored instance as eligible for live service.

### 12.3. Role of encryption and key destruction

Encryption protects data yet does not automatically shorten retention.

Key destruction meets cryptographic erasure goals only if the model genuinely guarantees target records can no longer be decrypted. Account for key copies, key backups, plaintext caches, shared keys, and recovery paths.

Deleting an application key while plaintext remains in caches or artifacts does not prove all data is handled. Key destruction also requires checking holds and authority just like any other purge action.

## 13. Distributed purge workflows and completion evidence

### 13.1. Component-by-component plans

Multi-system purges rarely fit inside one transaction.

An orchestration manifest may be needed:

```text
purge_request_id
entity_or_scope_reference
lifecycle_version
policy_version
required_components
component_statuses
attempt_history
verification_status
```

Each component needs safely retryable operations. Redelivered delete requests must not mistakenly delete a newer data generation or corrupt metrics.

A component reports completion only after meeting its own criteria, e.g., content is no longer served and in-scope data copies are removed per storage semantics.

Never extrapolate from “API returned 200” to “every copy is gone.”

### 13.2. Separating usage blocking from data cleanup

As soon as the use boundary expires, read paths must deny per policy.

Cleanup workflows can then continue per component. If one component fails:

- Keep status incomplete.
- Retry with bounds and alerts.
- Do not reopen usage permissions.
- Do not report full deletion.
- Escalate overdue work to reconciliation with an accountable owner.

If a component still has a direct serving path outside the main gate, controls must live at that component itself. A flag in an orchestrator does not protect an accessible public URL.

### 13.3. Minimal yet verifiable auditing

Evidence may store:

- Applied policy and version.
- Component scope.
- State transition timestamps.
- Per-step results.
- Authoritative actor or service.
- Error and reconciliation references.

Never keep a full copy of just-deleted data in logs to “prove deletion.”

Audits, manifests, and tombstones also have their own lifecycles. Viewing rights must be scoped appropriately because they can reveal object existence or relationships.

### 13.4. Operational metrics

| Group | Suggested metric |
|---|---|
| Usage enforcement | Blocks due to expiration; detected gate-bypass paths |
| Progress | Objects past usage expiration not yet fully processed |
| Latency | Time from purge eligibility to per-scope completion |
| Copies | Unconfirmed components, orphaned artifacts, leftover indexes |
| Holds | Hold count, hold age, overdue reviews |
| Policy quality | Missing anchors, undefined versions, conflicting rules |
| Anti-resurrection | Rejected stale messages, reappeared objects, restore drill results |
| Auditing | Completion statuses missing evidence or mismatched scope |

“Many records deleted” does not prove boundaries are enforced. Also measure whether expired data can still be used.

## 14. Test suite scenarios

| Scenario | Result to verify |
|---|---|
| One time unit before `use_until` | Retention gate may pass, yet permissions and purpose still required |
| Exactly at `use_until` | Ordinary usage denied |
| Background purge has not run yet | Expired data still blocked on read paths |
| Cache still holds payload | Cache hit does not bypass boundary |
| Search index not yet deleted | No content leaked via results or snippets |
| Export starts before expiration, runs past expiration | Checkpoint contract enforced; no out-of-policy release |
| Signed URL still valid after revocation | Verify actual enforcement or accepted latency window |
| Clock moves backward after expiration recorded | Usage phase does not automatically reopen |
| Replaying stale event | Does not extend anchor or resurrect content |
| Retrying case closure | Does not overwrite expiration anchor with retry timestamp |
| Hold placed concurrently with purge claim | Consistent outcome and clear effective timing |
| Hold placed after partial deletion | Does not report full-integrity hold if unfulfillable |
| Lifting hold by unauthorized user | Denied and audited appropriately |
| Stale worker writes output after lifecycle change | Versioning or fencing prevents release |
| Old message runs `upsert` | Does not recreate terminated generation |
| Duplicate deletion event received | Does not mis-delete or corrupt state transitions |
| New object has different generation | Old deletion marker does not delete new data |
| Idempotency expired yet old command resent | No duplicate business effects outside contract |
| Retrying old result-read request | Does not return expired content merely because key matches |
| One purge component fails | Full completion not reported; retried and reconciled |
| Old backup restored | Current state applied before opening traffic |
| Deletion log needed for restore missing | System does not open as if data were valid |
| Policy version change | Retroactive impacts and legacy metadata handled per plan |
| Payload edits tenant or retention limit | Scope or expiration unchanged without authority |
| Deleting detailed transaction data | Reconciliation, permission, and deduplication invariants preserved per design |
| Audit holds excessive data | Sensitive copies outside permitted scope detected |

Integration tests must cover real read paths, caches, indexes, workers, and relevant stores. A unit test comparing timestamps does not prove all copies are protected.

Rehearse an end-to-end chain: create data, close business flow, expire, retain stale cache, replay messages, partially purge, restore backup, and attempt reads or exports again.

## 15. Common design mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Cron deletion only | Data remains usable between expiration and cron run | Synchronous gate at usage point |
| Using `updated_at` as anchor for all data | Replays or technical edits extend lifecycle | Authoritative business event |
| Single timestamp for all purposes | Cannot explain which data remains usable | Model purposes and field groups |
| Holds revive read permissions | Preservation turns into new usage permission | Separate holds from permissions and purpose |
| Deleting primary database only | Caches, exports, and indexes still leak data | Copy map and per-component plans |
| Calling every state “deleted” | Operators misunderstand completion scope | Explicit states and criteria |
| Deleting tombstones too early | Replays or restores bring data back | Match recovery windows and fallback controls |
| Deleting idempotency records ignoring protocol | Old commands can re-trigger effects | Design retention and business constraints |
| Allowing all updates to recreate records | Upsert bypasses deletion decisions | Distinguish creation, update, and generation |
| Restoring first then purging later | Window where expired data is served | Isolate and verify before opening |
| Writing full payload to deletion audit | Creates unmanaged secondary data store | Minimal evidence with its own lifecycle |
| Hashing identifiers and calling it anonymous | Misses linkability risks | Separate classification and verification |
| Delaying conflict resolution indefinitely | Boundaries lose meaning | Owners, resolution SLAs, and alerts |

## 16. Applied exercise

You are responsible for a multi-tenant customer support platform. Case content includes attachments, search indexes, caches, CSV reports, and periodic backups. Some case resolutions involve refunds.

Design the retention boundary by answering:

1. Which field groups and copies are in scope?
2. Where are purpose, anchor, usage duration, and purge conditions established?
3. At the exact expiration time, what will detail APIs, search, and exports do?
4. Can a job created before expiration but executed afterward continue, and under what contract?
5. Who places, lifts, and verifies holds? How do holds affect usage permissions?
6. How does the state machine resolve races between holds, purges, and stale workers?
7. What must be retained so refund retries do not cause double payouts without over-storing personal content?
8. By what mechanisms are stale messages and old backups prevented from resurrecting data?
9. When may `ONLINE_PURGED` be reported, and when `ERASURE_COMPLETE`?
10. What does the minimal audit contain, and how long is the audit itself retained?
11. Which metrics and drills detect expired data reappearing?
12. If one component fails to finish purging on schedule, who handles it and what can users still access?

A complete design must explain both when usage stops and the lifecycle for handling copies. Boundaries must be enforced through permissions, states, time, and anti-replay mechanisms; a single deletion schedule is not enough to uphold this business rule.
