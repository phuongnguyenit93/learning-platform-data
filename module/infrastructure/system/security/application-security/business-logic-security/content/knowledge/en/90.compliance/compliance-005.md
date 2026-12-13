# Business data retention obligation

A user closing an account does not mean all approval evidence, captures, and refunds may vanish immediately. Conversely, keeping every request, personal detail, and copy indefinitely is not the default way to satisfy compliance either. Systems must determine which data must be retained, why it is retained, from which milestone, within which scope, and when end-of-lifecycle disposal is permitted.

In the **Compliance** chapter of the Business Logic Security module, a retention obligation is a requirement to preserve a class of records under defined conditions, including the ability to protect, retrieve, and explain those records for the required duration. For business applications, this is an abusable rule: deleting evidence after tampering with prices, shortening retention to hide unauthorized operations, or retaining data excessively by creating invalid holds.

## 1. Understanding retention obligations properly

### 1.1. Retention is part of the business lifecycle

A record may need to exist to prove:

- What content was approved by an authorized party and under which version.
- How object-level authorization was evaluated at the time of action.
- What price, currency, and conditions the server accepted when creating an obligation.
- Which requests were retries, which were rejected due to conflict, and which operations took effect.
- Which obligation a capture or refund is linked to.
- Who changed retention policies, placed holds, released holds, or requested record deletion.

Retaining the entire payload is not always necessary to answer these questions. Design minimal yet context-sufficient records while protecting sensitive information that genuinely must be retained.

### 1.2. Requirement sources are not automatically uniform

| Requirement source | Example meaning | What the system must represent |
|---|---|---|
| Applicable regulation | Record classes that must be kept within a specific organization, industry, or jurisdiction | Reference basis, applicable scope, duration, and confirmed version |
| Contract | Obligations to keep records, provide receipts, or process data upon service termination | Responsible party, data types, triggers, and handoff/deletion method |
| Organizational policy | Audit retention schedules, incident records, operational data | Owner, approval, review cadence, and change rules |
| Hold by authorized decision | Temporarily blocks disposal of records tied to a matter | Hold ID, basis, scope, effective window, placer/releaser, and review schedule |
| Business-safety requirement | Data needed to prevent double charging or reconcile unknown operations | Protocol safety horizon, obligation state, and minimal necessary data |

An internal requirement or technical parameter does not automatically become a legal obligation. Responsible teams identify bases and scope; software enforces confirmed policies, versions them, and surfaces cases that cannot yet be decided.

For example, AU-11 in [NIST SP 800-53, Revision 5.1](https://csrc.nist.gov/CSRC/media/Projects/risk-management/800-53%20Downloads/800-53r5/SP_800-53_v5_1-derived-OSCAL.pdf) uses an organization-defined audit retention period aligned with policy to support investigations and meet relevant requirements. You cannot read that control and deduce a single universal number for every system.

### 1.3. Both retention minimums and deletion conditions exist

Retention is not merely “do not delete before day X”. Purpose, data minimization, permitted usage rights, and end-of-retention obligations must all be considered.

Where GDPR applies, Article 5(1)(e) states the principle of limiting retention of personally identifiable data to what is necessary for its purposes; Article 17(3)(b) and (e) set out exceptions related to legal obligations and legal claims within the conditions of the regulation. This illustrates why neither “delete immediately” nor “keep forever” can be applied mechanically. See the [GDPR text on EUR-Lex](https://eur-lex.europa.eu/eli/reg/2016/679/oj/eng/).

This lesson does not prescribe statutory years for any specific organization. Durations in the examples below are **hypothetical test fixtures**, not recommended compliance periods.

## 2. Distinguishing frequently conflated concepts

| Concept | What does it guarantee or perform? | What must not be inferred |
|---|---|---|
| Retention period | Duration a record must be kept under a rule | That all copies share the same config or auto-delete upon expiration |
| Immutability/WORM | Restricts edits/deletes of protected bytes or versions | That data is complete, business-accurate, or properly classified |
| Archive | Moves to another storage/retrieval tier | That data was deleted or retention obligations ended |
| Backup | Supports recovery from a point in time | That it is itself an indexed per-record evidence store |
| Legal/preservation hold | Blocks disposition within a defined scope and effective window | That data may be used for all purposes or applied indefinitely to all tenants |
| Soft delete | Hides or marks deleted in application flows | That originals, old versions, indexes, exports, and backups are purged |
| Anonymization | Makes data no longer identifiable per appropriate criteria | That removing a name field or hashing email alone achieves it |
| Disposition | End-of-lifecycle action: delete, transfer, or archive per policy | That a single `DELETE` batch is the entire workflow |

Preserving files while losing schemas, decryption keys, or links to approvals can render records unusable. Retention obligations must go hand-in-hand with readability and accurate interpretation within required scope.

## 3. Running model: order confirmation records

Suppose order ORD-742 belongs to tenant T1 and was approved at version 7 for a total of 195,000 VND. Confirmation creates operation OP-63, a reservation, a `PaymentRequested` outbox entry, and an idempotency mapping. The provider may have already captured funds while the local result remains unknown.

In the fixture, the organization approved these hypothetical rules:

| Data group | Hypothetical rule | Purpose in fixture |
|---|---|---|
| Decision and business-effect records | Keep at least 90 days from a valid `BUSINESS_CASE_FINALIZED` event | Explain approvals, authorization, amounts, and reconciled effects |
| Detailed diagnostic logs | Evaluate deletion after 30 days from creation unless held for a specific reason | Limit excess operational data |
| Idempotency response cache | 24-hour TTL per hypothetical API contract | Speed up replays; durable deduplication lives in another layer |
| Artifacts under an active hold case | Block disposition until hold is validly released | Preserve evidence scoped accurately to the case |

“Evaluate deletion” means checking all conditions, not blindly deleting once the date arrives. A log entry selected as an artifact of a case may become subject to a different rule than routine diagnostic logs; reclassification requires basis and an audit trail.

### 3.1. Invariants to protect

```text
R1: Never destroy records while a valid retention obligation or active hold applies.
R2: Never use unauthorized retention/holds to extend data storage.
R3: Retained records must remain retrievable and interpretable within required scope.
R4: Cache eviction or TTL expiration must not permit re-executing an already-effective obligation.
R5: Disposition decisions must bind to the exact tenant, record class, version, and policy.
R6: Never report deletion complete while targets remain pending, unknown, or unverified.
R7: Restored backups must not automatically reintroduce disposed data into active flows.
```

These invariants form the technical model of the lesson. Real policies must define record classes, bases, scopes, and corresponding preconditions before implementation.

### 3.2. Do not lock in triggers merely on HTTP success

In the fixture, `BUSINESS_CASE_FINALIZED` is emitted only after the operation is reconciled and obligations belonging to the case meet published terminal conditions. HTTP 202, a payment timeout, or account closure does not by itself finalize the case.

If a capture is still unknown or a refund is still pending, the system must recognize an unresolved obligation. Do not let an “auto-close stale orders” job start the retention clock from order creation date and purge evidence needed for recovery.

## 4. Building an executable retention schedule

### 4.1. A rule needs more than a day count

A retention schedule should describe at least:

- **Record class and fields:** which records are authoritative copies to retain, and which are merely copies/working copies.
- **Applicable scope:** tenant, organization, region, business type, contract, or case.
- **Basis and owner:** confirmed reference, accountable owner, and approver.
- **Trigger:** which event starts the clock, which sources are trusted, and how missing/corrected events are handled.
- **Time calculation:** calendar days versus fixed duration, timezone, end-of-period rules, and boundary semantics.
- **Hold/delete conditions:** minimum retention, end-of-retention review milestones, holds, unresolved workflows, and disposition action.
- **Copy locations:** databases, object versions, indexes, warehouses, backups, exports, and relevant processors/providers.
- **Retrievability:** schemas, decryption keys, interpretation docs, and contractual retrieval SLAs.
- **Versioning and effective dates:** activation date, rules for legacy data, migration plans, and testing.

If a rule cannot yet be determined, assign an exception state with an owner and review deadline. Never auto-fill the shortest default TTL or keep data indefinitely with no accountable owner.

### 4.2. Multiple obligations on one record

For a set of confirmed minimum-retention requirements **simultaneously applying** to a record, the earliest eligible disposition review time cannot precede the latest date among those requirements:

```text
earliest_disposition_at = max(retain_until across valid minimum-retention obligations)
```

This formula does not by itself resolve processing limits, deletion rights, differing field scopes, or conflicting bases. Never take the `max` across every policy in the entire company and apply it to all personal data.

If two requirements cannot both be satisfied simultaneously, record the conflict, scope, and required decision for authorized resolution. It may be necessary to separate the minimal retained record from fields whose purpose has expired, rather than keeping every column simply because they share one database row.

### 4.3. Do not base record age on client-controlled data

Fields like `clientTimestamp`, `requestedFinalizedAt`, folder names, or export `lastModified` do not prove business triggers. Client timestamps can be altered to make records appear expired or perpetually “fresh”.

The server must determine valid events, versions, actors, and timestamps per contract. Preserve original events alongside correction history rather than silently altering triggers to achieve a desired deletion outcome.

## 5. Computing time accurately without letting retries reset record age

### 5.1. Triggers belong to business milestones, not every write

If the rule is 90 days from `BUSINESS_CASE_FINALIZED`, a read, request retry, storage migration, or index backfill must not reset the clock. Conversely, if policy defines an event reopening an obligation that changes the schedule, represent that event explicitly.

Store at least the trigger event ID, event time, system ingestion time, and rule version used. For late or corrected events, recalculation needs a decision record and rationale; never replace it with `updatedAt + duration`.

### 5.2. Calendar dates differ from fixed durations

“One year”, “365 days”, “end of fiscal year plus N years”, and “N days after completion” can yield different results. Define the business milestone's timezone, leap years, DST transitions if applicable, and end-date inclusivity.

At the execution layer, schedules can normalize to a UTC instant calculated from the corresponding calendar rules. Never let the batch runner's local host timezone implicitly decide expiration for every tenant.

### 5.3. Missing triggers and untrusted clocks

Missing events or metadata do not mean expiration has occurred. Route the record to an exception queue, block destruction, and resolve it within a defined operational SLA. This mechanism needs alerting so metadata bugs do not silently turn into indefinite retention.

Jobs use system-controlled time, with injectable clocks in tests. Large clock skew, stale policy snapshots, or unreachable control services are grounds to halt destruction decisions within the unverified scope while logging backlog and owner.

## 6. Holds have their own scope, authority, and lifecycle

### 6.1. One boolean flag is not enough

One record may belong to multiple holds. Releasing HOLD-A does not release HOLD-B, and releasing a hold does not erase an active minimum-retention requirement.

Each hold should carry an ID, case/reference, confirmed basis, placer, scope selector/version, request timestamp, application state, review owner, and release history. Scope must bind to the exact tenant/objects; it may need to include records created after hold placement if they belong to the same matter.

```text
Illustrative hold lifecycle:
    REQUESTED -> APPLYING -> EFFECTIVE -> RELEASE_REQUESTED -> RELEASED

Exception:
    APPLYING may detect missing or unprotectable targets;
    must record errors/coverage rather than reporting full EFFECTIVE.
```

Release timestamps and rationales must be recorded, yet `review_due_at` is not an auto-release timestamp. Overdue reviews must trigger policy escalations, not silently drop protection.

### 6.2. Controlling races between holds and purges

If a purge reads “no hold” and deletes seconds later while a hold became effective in between, the system violates R1. Checking holds only when building the candidate list is insufficient.

The design needs a provable coordination boundary for holds and disposition per record/scope. For example, a coordinator and storage protection together control permission to perform irreversible deletes; workers must not use stale plans/tokens after a hold or policy generation changes.

Across multiple stores lacking a shared transaction, document when a hold is considered effective, how new purges are blocked during application, how in-flight attempts are handled, and how coverage is verified. A single DB read right before a network delete call still leaves a race window without downstream coordination.

If deletion became irreversible before the hold intake boundary, record the lost target and raise an exception. Evidence cannot be magically restored merely by resetting database state.

### 6.3. A hold is not permission to read all data

Someone authorized to place an evidence hold is not necessarily allowed to inspect sensitive payloads, edit policies, or release holds. Separate permissions by function and object; enforce scope across APIs, admin jobs, and bulk tools.

For high-risk operations, apply policy-defined approval workflows, version checks, and requester/approver audits. Break-glass paths, if present, also need scope, rationale, and dedicated records; never assume tenant admins have authority to shorten obligations for all records.

### 6.4. Example of storage-layer lock boundaries

Per [Amazon S3 Object Lock documentation](https://docs.aws.amazon.com/AmazonS3/latest/userguide/object-lock.html), retention periods and legal holds apply to object versions; holds are independent of retention periods. Removing a hold does not remove an active retention period, and an expired period does not lift a hold. These are semantics of one product, not a universal definition for every application hold mechanism.

Accordingly, map business holds to the exact object versions and verify application results. An object name, latest state, or a flag in an orders table does not prove every related copy is protected.

## 7. Modeling retention decisions in applications

### 7.1. Separating control metadata from retained payloads

Payloads hold business records; control data describes rules, triggers, holds, and disposition states. Control data also needs protection from unauthorized edits and its own retention lifecycle rather than implicitly existing forever.

The JSON example is a **synthetic fixture record**, not a legal config or mandatory schema:

```json
{
  "fixture_only": true,
  "tenant_id": "T1",
  "record_id": "REC-742",
  "record_class": "order_decision_and_effect_proof",
  "business_reference": {
    "order_id": "ORD-742",
    "operation_id": "OP-63"
  },
  "policy_refs": ["PROOF-90D@3"],
  "trigger": {
    "event_id": "FINAL-31",
    "type": "BUSINESS_CASE_FINALIZED",
    "event_time": "2026-11-23T00:00:00Z",
    "verified": true
  },
  "time_rule": {
    "kind": "ELAPSED_DAYS",
    "days": 90,
    "boundary": "eligible_at_or_after"
  },
  "minimum_retain_until": "2027-02-21T00:00:00Z",
  "active_hold_ids": ["HOLD-A"],
  "retention_revision": 12,
  "business_resolution": "FINALIZED",
  "disposition_state": "BLOCKED_BY_HOLD",
  "copy_inventory_ref": "INVENTORY-742@5",
  "last_decision_ref": "RETDEC-83"
}
```

`minimum_retain_until` is the computed minimum date for the fixture rule, not an automatic license to delete. If other obligations, holds, data-processing requests, or conflicts apply, the decision must evaluate those too.

### 7.2. Evaluation functions only produce decisions, not deletions

The code below is **Java pseudocode**, not a standalone runnable program. It illustrates a planner's guards after policies are resolved; the disposition execution protocol in section 8 is separate.

```java
Decision evaluate(Record r, Context ctx, Instant now) {
    if (!ctx.canEvaluate(r.tenantId(), r.recordClass())) {
        return Decision.deny("OUT_OF_SCOPE");
    }
    if (!ctx.controlStateIsCurrentAndReliable()) {
        return Decision.review("CONTROL_STATE_UNVERIFIED");
    }
    if (r.hasUnresolvedPolicyConflict()) {
        return Decision.review("POLICY_CONFLICT");
    }
    if (r.hasActiveOrApplyingHold()) {
        return Decision.keep("HOLD_BLOCKS_DISPOSITION");
    }
    if (!r.hasVerifiedTrigger()) {
        return Decision.review("MISSING_OR_UNVERIFIED_TRIGGER");
    }
    if (!r.businessObligationsAreResolved()) {
        return Decision.keep("BUSINESS_OBLIGATION_UNRESOLVED");
    }
    if (now.isBefore(r.minimumRetainUntil())) {
        return Decision.keep("MINIMUM_RETENTION_NOT_REACHED");
    }
    if (!ctx.hasApprovedDispositionFor(r)) {
        return Decision.review("DISPOSITION_NOT_RESOLVED");
    }
    return Decision.eligibleForCoordinatedDisposition(
        r.recordId(), r.retentionRevision(), ctx.policyGeneration()
    );
}
```

An `eligible` result is only a conditional candidate. Never treat it as an indefinite license to destroy or bypass execution authorization, generation, and hold checks at the coordination boundary.

Review branches must have owners, reasons, and resolution deadlines. If data has passed policy-mandated disposal deadlines, alert and obtain an authorized decision; do not let a silent backlog pile up merely because the function did not return eligible.

## 8. Disposition is a stateful, evidence-producing workflow

### 8.1. From candidate to a properly scoped plan

An illustrative workflow:

```text
RETAINED / HELD / NEEDS_REVIEW
    -> ELIGIBLE_CANDIDATE
    -> PLAN_VALIDATED
    -> DISPOSITION_IN_PROGRESS
    -> VERIFIED_COMPLETE

Other branches:
    BLOCKED, PARTIAL, EFFECT_UNKNOWN, FAILED_REVIEW_REQUIRED
```

Plans must bind tenant, record/version, policy generation, retention revision, inventory version, action, and specific targets. Targets may require different actions: deleting an export, preserving a minimal record in an archive store, or clearing fields whose retention purpose expired.

Never substitute a broad filter like “tenant closed over 90 days ago” for per-record-class checks. Unfinalized records, held records, or records under other obligations must follow their own conditions.

### 8.2. Coordination boundaries must include decision changes

Before execution, the system must prove the plan remains valid and has not been invalidated by a new hold or policy. Claim/lease mechanisms distribute work among workers, but a lease alone does not solve races with holds or deletions in external storage.

Design options depending on the system include coordinators with fencing/generations, per-record coordination queues, storage retention/holds, and irreversible-action authorization gates. Test a hold arriving while an attempt is in flight; do not claim atomicity across DB and object storage if they lack such a protocol.

If a hold can only become EFFECTIVE after in-flight attempts settle, the state contract must say so explicitly; during APPLYING, block new attempts in scope. If protection must hold from the moment a hold request is accepted, intake and the delete gate must enforce that earlier boundary.

### 8.3. Each target has its own outcome

Store job/attempt ID, target identity/version, action, timestamp, response, and verification outcome. Use stable identifiers so retries target the exact item; avoid deleting by reusable object keys that might hit a newer version.

| Target outcome | Meaning | Next step |
|---|---|---|
| VERIFIED_REMOVED | Verified target was processed per action within supported scope | Record evidence and roll up plan state |
| RETAINED_BY_POLICY_OR_HOLD | Destruction not yet permitted | Retain reason, re-evaluate when conditions change |
| REQUEST_ACCEPTED | Storage/provider accepted asynchronous request | Track terminal outcome; do not treat as complete yet |
| EFFECT_UNKNOWN | Lost response or insufficient observability | Query/reconcile per protocol; do not auto-report success |
| FAILED | Confirmed operation failure | Retry or intervene per policy while plan remains valid |
| NOT_FOUND_WITH_CONTEXT | Target absent in read within specific scope | Evaluate read permissions, version, inventory, and limits before concluding |

A “not found” response under insufficient read permissions or a delete marker does not prove every version was destroyed. Succeeding in the database does not prove warehouses, indexes, and exports were handled.

### 8.4. No shared rollback for multi-copy deletion

If the database deleted successfully but object storage failed, the state must be PARTIAL or equivalent, with clear recovery paths and remaining targets. Never mark the entire plan COMPLETE merely because the first step had no error.

Retries must re-evaluate preconditions and coordinate per protocol while preserving identifiers of already-executed steps. If a hold arrives after an irreversible deletion step, accurately record what remains, what was lost, and timestamps. Never simulate a “successful rollback” by restoring a metadata row when the payload is already gone.

### 8.5. Scoped completion evidence

A completion report should specify the inventory and verified targets, copy types governed by separate schedules, exceptions, and verification methods. Never label something “completely deleted” if only one group of stores was checked.

Keep minimal decision/execution receipts proving who authorized, which rules applied, and which targets were processed. Receipts themselves may contain data linkable to individuals; give them their own policy and never log the full payload marked for deletion just to create deletion proof.

## 9. Retention must not break transactions, idempotency, or state machines

### 9.1. Cache TTL is not the obligation lifecycle

In the fixture, the idempotency response cache expires after 24 hours while business records live longer. After a cache miss, the API must consult durable state and the request validity contract; never treat “key not found in cache” as a brand-new intent.

Layers to distinguish:

- Cache used for fast response replay.
- Key/fingerprint mappings used to spot replays within the published window.
- State machines and per-order/obligation constraints preventing re-execution of effects.
- Operation/payment ledgers used for reconciliation and outcome proof.

Do not default to keeping every request body as long as accounting records or decision proof. You can store fingerprints and minimal necessary data, provided it suffices for conflict detection and carries an appropriate lifecycle.

### 9.2. Never purge recovery trails while outcomes are unknown

A provider having captured funds while the worker has not yet persisted the result is a realistic state. If cleanup deletes the operation, external key, or required outbox/inbox at this time, a retry may double-charge or lose the ability to reconcile.

Retention paths must inspect unresolved obligations, not only creation dates. If a retention policy turns out shorter than the required callback/recovery window, that is a design and policy conflict to fix—not an excuse for workers to keep all data forever.

External keys also have provider-side guarantee windows. Keeping a key in the database longer does not extend external deduplication guarantees; when outcomes remain unknown past that window, reconcile or intervene per protocol.

### 9.3. Ending the lifecycle without recreating old objects

When purging detailed records becomes permitted, define how the API handles old requests. IDs must not be reused such that a retry affects a new object; end-of-lifecycle objects must not silently recreate merely because a lookup came up empty.

Tombstones or minimal result records can help block re-execution, though they too are data needing scope, expiration, and basis. Define the full safety horizon and rejection behavior for expired requests; “permanent tombstones” is not a substitute for lifecycle design.

## 10. Copies, archives, backups, and recovery data

### 10.1. Inventory must follow data flow

Records may exist in many places:

```text
OLTP + version history
    -> audit/outbox/inbox
    -> object archive + object versions
    -> search index/cache
    -> warehouse/lake/CDC stream
    -> report exports + working copies
    -> backups/snapshots/replicas
    -> processors or providers receiving data
```

Not every location holds the same field set or shares the same rules. Inventories must document lineage, authoritative sources, linkage, and obligation enforcement paths per location. Do not copy all PII into an archive “just to have a complete record” if a narrower field set suffices.

For external providers/processors, record responsibilities and real capabilities per applicable agreements. Sending a deletion request does not equal completion; track acknowledgments, terminal states, and data retained by that party under its own identified obligations.

### 10.2. Archives must remain readable

Test retrieving the exact record by tenant/order/operation, parsing old schemas, interpreting policy/approval versions, and verifying integrity when required. Retrieval latency must meet confirmed requirements, not just storage-cost targets.

Losing decryption keys, mappings, or currency-unit documentation can render records useless even if bytes survive. During key rotation or format changes, ensure retained data remains accessible and transformation history stays auditable.

Cryptographic erasure (key destruction) to render data unreadable must be evaluated against key scope, key copies, plaintext copies, and accepted disposal criteria. Never call a key-deletion action “compliant deletion” while retained records still depend on that key or plaintext copies remain readable.

### 10.3. Backups are not an automatic exemption

Do not assume every backup is exempt from data-processing obligations, nor assume you can selectively delete one record inside every backup. Design must define backup retention, access scope, restore procedures, and conflict handling with applicable obligations.

A safe restore path may require:

1. Restoring into an isolated environment before admitting live traffic or normal exports.
2. Reconciling against the latest retention/hold/disposition decisions from a control source that was not rolled back with the backup.
3. Reapplying usage restrictions and corresponding deletion decisions per design.
4. Verifying downstream/indexes/caches do not re-emit already-disposed data.
5. Recording results before opening the restored environment to production use.

A delete/hold ledger supporting this step must survive and remain verifiable long enough for the designed restore window, with its own policy. Restoring an old ledger alongside the backup and trusting it as current state can bring deleted data back to life.

### 10.4. Storage locks do not perform disposition on their own

In [S3 Object Lock considerations](https://docs.aws.amazon.com/AmazonS3/latest/userguide/object-lock-managing.html), AWS notes that delete markers do not delete underlying versions and lifecycle policies cannot delete protected versions. Therefore, verify versions and operation semantics rather than inferring a purge merely because an object disappears from standard reads.

Protection expiration means only that one barrier lifted; policy preconditions, holds, authorization, and disposition workflows still apply. Conversely, setting storage retention too long can block future data disposal, so review schedules and mutability before enabling unshortenable lock modes.

## 11. Policy changes and abuse paths to block

### 11.1. Policies are versioned governance data

Changing 90 days to another duration in the fixture requires recording basis, approver, effective date, affected cohort, and how existing records are handled. Never assume a new policy applies retroactively or only to new records without explicit specification.

Run a dry-run to see how many records become candidates, get extended, hit hold/obligation conflicts, or encounter storage locks. A dry-run does not grant deletion authority; before execution, validate plans against current policy/generation.

If shortening, never assume all older records become eligible for destruction. If extending, records validly destroyed earlier cannot be restored simply via a metadata migration. Report the gap and check supplemental retention bases instead of writing a future `retainUntil` and claiming all data has coverage.

### 11.2. Business attack paths

| Behavior | Invariant at risk | Required controls and assertions |
|---|---|---|
| Client modifies `finalizedAt` to make a record appear expired | R1, R5 | Triggers must come from verified events; never accept arbitrary record ages from requests |
| Swapping tenant/record ID when calling purge or hold | R1, R2, R5 | Object- and scope-level authorization in both API and workers |
| Sending hold-release repeatedly or releasing one hold among many | R1 | Idempotency per hold operation; other holds and retention periods remain intact |
| Creating fake holds to keep others' data indefinitely | R2 | Authority, basis, scope, and review owner; never treat holds as client-settable flags |
| Reclassifying record class to one with a shorter TTL | R1, R5 | Sourced, versioned, audited classification; strict reclassification controls |
| Closing account then retrying payment after cache eviction | R4 | Durable obligations and state machine still block re-charging |
| Deleting audit before tampering with price or self-approving | R1, R3 | Duty segregation, record protection, and independent admin audit |
| Using a plan approved before a hold took effect | R1 | Fence/block stale plans and generations per coordination protocol |
| Marking COMPLETE after only database deletion finished | R6 | Aggregate per-target outcomes and scoped evidence |
| Restoring a backup to recover deleted data | R7 | Restore gate, latest control ledger, and pre-open verification |

## 12. Testing retention obligations and operational evidence

### 12.1. Minimal test matrix

Cases use synthetic data and controllable clocks. Never run destruction operations on real records merely to test lesson rules.

| Case | Setup / action | Expectation |
|---|---|---|
| Just before retention boundary | Evaluate immediately before `minimum_retain_until` | Not eligible |
| Exact defined boundary | Evaluate at exact instant under `eligible_at_or_after` | Becomes candidate only if all other preconditions hold |
| Missing trigger | Old record lacking a valid final event | `NEEDS_REVIEW`, never substitutes `createdAt` |
| Retry / archive migration | Send retry or migrate storage after finalization | Original trigger and record age are not arbitrarily reset |
| Unknown operation | Very old case, provider outcome still undetermined | Reconciliation data is not purged; exception has owner/deadline |
| Two holds | Release HOLD-A while HOLD-B remains active | Disposition remains blocked |
| Hold applying | Not all targets protected yet | New attempts in scope blocked; does not report full coverage |
| Hold racing purge | Coordinate hold and worker right at irreversible delete boundary | Outcome respects ordering contract; stale worker cannot bypass effective hold |
| Stale plan | Policy generation or retention revision changes | Stale plan cannot execute as still valid |
| Wrong tenant / unauthorized | Caller or bulk job targets out-of-scope record | Rejected, payload/hold/retention unchanged |
| Partial deletion | One target deleted, another times out | `PARTIAL`/`EFFECT_UNKNOWN`; never `VERIFIED_COMPLETE` |
| Worker crash then retry | Kill after processing one target | Resumes exact target/version without touching new objects |
| Cache key expired | Retry paid order after response cache TTL | No new charge obligation created |
| Old backup restore | Restore snapshot predating delete or hold decision | Latest state reapplied before reopening use |
| Clock skew / calendar rules | Test leap years, timezones, day boundaries, anomalous clocks | Matches rules; halts destruction if conditions unverifiable |
| Unreadable archive | Remove schema or key in fixture | Detects retrievability violation; never reports retention KPI met |
| Keep/delete conflict | Two unresolved applicable obligations | Logs conflict and scope; never picks shortest TTL or `max` across all fields |

### 12.2. Scenario: hold arrives after plan creation

```text
Given:
    record meets age per fixture with no pending obligations
    worker built a plan with retentionRevision=12
    has not crossed the irreversible delete boundary

When:
    valid hold is accepted via the coordination mechanism
    system blocks new attempts per defined contract
    stale worker tries to execute plan revision 12

Then:
    stale plan cannot cross the delete gate
    protected payloads/versions survive
    hold reports clear coverage before claiming full effectiveness
    audit captures ordering, generation, and block reason
```

The test must verify real gates/protections, not merely invoke the planner function a second time. Add the reverse schedule where deletion became irreversible before the hold could be accepted; results must record limitations/data loss per contract rather than fabricating a successful hold report.

### 12.3. Scenario: primary deleted while backup still exists

```text
Given:
    policy disposition processed active data in inventory
    backup has confirmed retention schedule and usage-restriction mechanisms
    latest control ledger records decisions to reapply upon restore

When:
    restore a backup predating that decision in an isolated environment

Then:
    do not admit traffic solely because database restore succeeded
    reconcile against current ledger and reapply appropriate disposition/holds
    verify indexes/exports/downstreams before reopening use
    report distinguishes active deletion from backup lifecycle
```

This fixture tests the technical restore gate; it does not by itself certify that a particular backup approach satisfies all legal requirements.

### 12.4. Evidence and metrics to monitor

Decision/execution records should link tenant/record class, policy/rule version, trigger event, hold revision, plan/job/attempt, and target version. Keep reason codes, outcomes, verification methods, and acting person/service; avoid copying sensitive payloads into admin logs.

Useful metrics include:

- Records missing triggers, unclassified, or in policy conflict.
- Holds stuck in `APPLYING`, incomplete coverage, and overdue hold reviews.
- Deletion candidates/decisions backlogged past policy deadlines.
- Attempts blocked by stale plans, invalid permissions, or storage retention locks.
- Targets in `PARTIAL`/`EFFECT_UNKNOWN` and reconciliation duration.
- Archive retrieval success rate, retrieval latency, and decryption/schema failures.
- Restore drill results verifying reapplication of the latest control ledger.

Bytes retained or deleted do not by themselves prove compliance. Reconcile against the exact obligations, scope, timelines, and actual data protected or disposed.

## 13. Practice exercises

1. For an order flow involving approval, payment, and refund, classify records to retain, diagnostic logs, caches, and copies; specify the minimal data needed to prove each decision.
2. Write a hypothetical retention rule including trigger, calendar calculation, scope, modification permissions, holds, and disposition. Point out which fields a client could tamper with under a flawed design.
3. Given two simultaneous minimum-retention obligations alongside an unresolved data-disposal request, explain why taking `max(retainUntil)` alone is insufficient to order a purge or keep every field intact.
4. Trace the execution timeline of a hold racing a purge under two orderings; identify when the hold becomes effective and when actions become irreversible.
5. Suppose the idempotency cache expires past TTL and the provider sends a late callback. Demonstrate how the system still recognizes the prior obligation, avoids double-charging, and preserves reconciliation trails.
6. Design a restore test for a backup containing previously disposed records. Specify the authoritative control-state source, pre-traffic blocking step, and verification evidence.

An acceptable solution must show **what is kept, on what basis, until which condition, who can change it, where copies live, and what evidence proves the workflow executed within scope**.
