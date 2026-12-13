# Audit retention

## 1. What does audit retention protect?

**Audit retention** defines which audit data must be kept, until when, where, who can access it, and when controlled disposal is allowed. It covers retention duration, continued readability of evidence, and verifiable deletion workflows.

In business logic security, audits explain how an action unfolded: who modified a price, who approved, what state the object was in, which permission policy applied, which transaction actually committed, and which requests were merely retries.

That evidence might not be used immediately. A refund dispute, signs of privilege abuse, or a duplicate-processing bug may only surface weeks later. If data has already been deleted, operations teams may lose the ability to reconstruct the decision chain. Conversely, retaining indefinitely raises costs, increases the volume of sensitive data exposed to leaks, and expands the access scope requiring control.

A retention policy must simultaneously satisfy three goals:

1. Retain enough evidence to explain actions within the defined time window.
2. Ensure evidence remains intact, discoverable, and interpretable.
3. Dispose of data under proper conditions, verifiably, across managed copies.

Audit retention cannot fix a bypassed business rule. It supports detecting, investigating, and reconciling the enforcement of those rules.

## 2. Running scenario: refund approval history

Suppose refund R-420 has the event sequence:

~~~text
REFUND_REQUESTED
    -> REFUND_APPROVAL_DENIED
    -> REFUND_APPROVED
    -> PAYMENT_SUBMITTED
    -> PAYMENT_CONFIRMED
~~~

The first attempt was denied because the creator attempted self-approval. Afterward, an independent authorized party approved it. The worker sent the payment command, timed out, and retried with the same business identifier. Finally, the system confirmed one effective payment.

Two months later, the customer reports being refunded the wrong amount. To investigate, the system may need:

- Amount and currency at request time and approval time.
- Creator, actual operator, and represented subject, if any.
- Object state and version when each decision was made.
- Tenant-level and object-level permissions and policy version used.
- Links among approval decision, payment command, retries, and commit outcome.
- Facts explaining why the denied attempt and accepted attempt differed.

Keeping only `PAYMENT_CONFIRMED` tells the system money moved, yet makes explaining who authorized that amount difficult. Keeping only HTTP logs means a success response still does not prove the transaction committed. If records remain yet decryption keys were lost, investigative capability is still broken.

What must be retained is therefore not merely isolated log lines. It includes the links and context needed to understand the business decision chain.

## 3. Distinguishing retention from related mechanisms

| Concept | Purpose | Relationship to audit retention |
|---|---|---|
| Application log | Operational diagnostics and technical errors | May have its own lifespan; not automatically complete business evidence |
| Audit record | Record actions, decisions, and outcomes | Primary data requiring classification and lifecycle management |
| Archive | Move data to less-frequently accessed storage tier | Data is still retained and still requires read access, integrity, and recoverability |
| Backup | Restore systems after incidents | Does not replace audit lookup capability; may also hold data due for expiration |
| Outbox | Hold events for consistent forwarding after commit | Delivery component; outbox cleanup window differs from final evidence retention |
| Idempotency store | Prevent or detect reprocessing the same command | Lifespan may differ from audits; purging audits must not break deduplication invariants |
| Business ledger | Store authoritative state or journal entries | May carry distinct retention requirements; never treat as temporary logs |
| Event store | Source to reconstruct state in event sourcing | Must not be deleted like auxiliary audits if the application relies on that history |
| Hold | Temporarily block disposal of a data scope for a defined reason | Can block deletion even after normal retention expires |

**Retention** answers "keep until when." **Archive** answers "store in which tier." **Backup** answers "how to recover." The three questions relate but do not substitute for one another.

An archive file is insufficient if nobody knows how to decrypt it or lacks the schema to read it. A full backup does not guarantee locating a single refund's history within the required investigation timeframe.

## 4. Building policies by evidence type

Do not apply a single TTL across every table and every event type.

An effective approval record, a failed permission attempt, and a debug log carry different investigative value, sensitivity, and dependency relationships. Policies must derive from business requirements, windows for detecting misconduct, dispute-resolution needs, data requirements, and operational capabilities.

### 4.1. Classification matrix

| Data category | Question determining duration | Data to keep alongside or keep referenceable |
|---|---|---|
| Permission denials or invariant violations | How long do we need to detect abuse-attempt patterns? | Verified actor, action, scope, reason, and request link |
| Approvals and state transitions | How long must decisions remain explainable or reconcilable? | State, version, decision facts, and actor context |
| Price or limit changes | When might consequences of changes surface or need handling? | Needed before/after values, units, policy, and reason |
| Payment commands and deduplication | How long must actual effects and retries be reconciled? | Business reference, command ID, link to original result |
| Permission or delegation changes | Must we explain authority for subsequent actions? | Grant scope, version, effective time, and revocation |
| Diagnostic data | How long is needed to resolve technical issues? | Only fields required for diagnostics |
| Disposal records | How long must execution of retention policies be proven? | Policy version, scope, outcome, and executing user or service |

The matrix does not demand keeping every field forever. Detail can be reduced or sensitive parts separated under their own policies, provided the remainder still fulfills its defined purpose.

### 4.2. A policy needs more than a day count

For example, a policy for the REFUND_DECISION group must define:

- Policy owner and applicable event scope.
- Policy version, effective date, and applicability to older data.
- Starting timestamp milestone and time unit.
- Minimum retention period required for the data group.
- Business dependencies capable of blocking deletion.
- Hold conditions and scope.
- Online lookup duration, archive duration, and recovery objectives.
- Disposal conditions, allowed cleanup lag, and completion confirmation method.
- Handling of replicas, indexes, caches, backups, and exported data.
- Protection of read permissions, encryption keys, and schema interpretation info.

If data cannot yet be classified or retention metadata is invalid, never treat it as "expired." Route it to a monitored exception workflow to determine policy while avoiding silent indefinite retention with nobody responsible.

## 5. Choosing the right starting timestamp

An event typically carries multiple timestamps:

| Timestamp | Meaning |
|---|---|
| occurredAt | When the action or event supposedly occurred |
| acceptedAt | When the authoritative audit store accepted the event |
| recordedAt | When the record was saved in a specific tier or store |
| caseClosedAt | When a related business case closed |
| archivedAt | When moved to archive |
| purgedAt | When disposal completed within the recorded scope |

No single milestone fits every policy. The starting point must be explicitly defined and its source trusted.

### 5.1. Do not let clients dictate retention deadlines

If retention is calculated from a client-sent `occurredAt`, an attacker could send a very old timestamp so the record immediately qualifies for deletion. A timestamp far in the future could also cause unintended data accumulation.

An audit-service-controlled `acceptedAt` can serve as the baseline for an event group. If policy must use business timestamps, verify the source, check skew, and define how late-arriving events are handled.

Preserve late-arriving event info when needed for investigation, but never equate self-declared timestamps with verified timestamps. Re-importing archives or migrating storage must not arbitrarily reset retention clocks.

### 5.2. Retention calculation example

Suppose an illustrative scenario selects:

~~~text
Baseline milestone: acceptedAt determined by audit service
Total retention duration: 90 days, each day is 24 hours
Online lookup: first 14 days
Archive: remaining duration
~~~

With `acceptedAt` equal to 2026-01-01T00:00:00Z:

~~~text
Planned tier transition: 2026-01-15T00:00:00Z
Must not delete before: 2026-04-01T00:00:00Z
~~~

These numbers serve only as calculation examples. Actual durations must derive from requirements of the specific evidence type and system.

"90 days" and "3 calendar months" are two different rules. If a policy uses calendar months, define the calendar, time zone, and month-end handling. Never substitute a fixed number of seconds for a month and assume results always match.

### 5.3. Expiration timestamp is not an immediate delete command

At 2026-04-01T00:00:00Z, the record in the example has only passed the time condition. It may still be ineligible for deletion if under hold, having open business dependencies, or awaiting uncompleted evidence forwarding obligations.

Policies must also define cleanup lag. For example, a batch job may run after eligibility; measure that lag instead of claiming data disappears at an exact second the architecture does not guarantee.

## 6. Invariants of the retention lifecycle

Deletion-planning eligibility can be modeled as:

~~~text
timeEligible =
    now >= effectiveDeleteNotBefore

purgeCandidate =
    timeEligible
    AND noActiveHold
    AND requiredEvidenceDependenciesResolved
    AND requiredDeliveryObligationsCompleted
    AND effectivePolicyIsKnown
~~~

This is candidate-generation criteria. It does not replace authorization checks, current-state re-verification, and concurrency control at the actual purge-authorization step.

### 6.1. Effective deadline must account for dependencies

If a policy has both a baseline window and a window starting at case closure, a model might be:

~~~text
baseDeadline = trustedAcceptedAt + baseWindow
caseDeadline = trustedCaseClosedAt + windowAfterClosure

effectiveDeleteNotBefore = max(baseDeadline, caseDeadline)
~~~

This formula is meaningful only once milestones are defined and the policy genuinely uses both conditions. If a case remains open, never fabricate `caseClosedAt` or substitute current time. Represent unresolved dependencies explicitly.

An indefinite hold should likewise not be replaced with an arbitrary distant date. It is a distinct blocking condition with its own ID, scope, reason, and management lifecycle.

### 6.2. Invariants to preserve

1. Never dispose of data before its effective deadline.
2. Never dispose of a scope under an active hold.
3. Never delete input evidence while policy still requires it to explain a dependent decision.
4. Never clean up an outbox entry whose forwarding obligation is incomplete merely because it is old.
5. Never report disposal complete after deleting only one replica within the required scope.
6. Never grant retention jobs authority to edit decisions or re-create business effects.
7. Never let restores bring policy-disposed data back into user service without processing disposal state.
8. Never silently alter retention policies or metadata to hide trails.

Invariants must be enforced through system state and permissions, not merely written in runbooks.

## 7. Holds and policy changes

### 7.1. Holds must have a defined scope

A hold may be placed on a disputed case, transaction group, or investigation scope per organizational needs. Where legal requirements apply, holds must follow them; this lesson does not prescribe legal durations for any industry or jurisdiction.

Hold management data should include:

- Hold ID and protected data scope.
- Reason, case reference, and authorizing person or system.
- Effective timestamp and state version.
- Owner responsible for tracking.
- Review conditions and release details when permitted.

Permissions to place, modify, and release holds must be checked at object scope. An operations staff member in tenant t-a must not release a hold in tenant t-b by swapping IDs in the API.

Do not allow someone under investigation to release their own hold by default. Sensitive actions may require separation of duties or approvals per the system's governance model.

### 7.2. Releasing a hold does not reset every clock

In the 90-day example, suppose a hold was placed on 03/25 and released on 04/10. Data must not be deleted on 04/01 while the hold remained active.

Once the hold is released, the system must recompute active conditions. If the deadline has passed and no other dependencies remain, data becomes eligible for disposal. Do not automatically "keep another 90 days from hold release" unless the policy specifies that.

Conversely, releasing one hold does not guarantee all other holds are gone. Evaluate every active hold covering the same scope.

### 7.3. Policy changes require migration rules

If retention is extended, block deletion under old deadlines during the rollout, then recalculate affected records. Updating config for new events does not automatically protect old records already sitting in purge queues.

If retention is shortened, explicitly identify which datasets apply, check holds and dependencies, and run through a monitored disposal flow. A configuration change should not immediately trigger a job deleting bulk data without scope assessment.

Audit records may keep the retention policy version from intake. The current effective deadline can live in separate, version-controlled management metadata with change history. There is no need to alter sealed business event contents to apply a new policy.

Distinguish:

- **Decision policy version:** the policy that decided to allow or deny the business action.
- **Retention policy version:** the policy governing how long evidence of that action is kept.

The two versions answer two different questions.

## 8. From capture to archive and disposal

~~~mermaid
flowchart TD
    A["Durable audit capture and classification"] --> B["Store in online lookup tier"]
    B --> C{"Reached tier transition time?"}
    C -- "Yes" --> D["Archive and verify readability"]
    C -- "No" --> E["Track deadlines and dependencies"]
    D --> E
    E --> F{"Eligible to plan deletion?"}
    F -- "No" --> E
    F -- "Yes" --> G["Create candidate with policy and hold versions"]
    G --> H{"Re-verify and authorize disposal"}
    H -- "Conditions changed" --> E
    H -- "Valid" --> I["Dispose by scope and track every copy"]
    I --> J{"Full scope verified?"}
    J -- "No" --> K["Controlled retry or exception handling"]
    K --> J
    J -- "Yes" --> L["Record disposal receipt and complete"]
~~~

### 8.1. Archives must remain usable evidence

Before deleting online copies after archiving, verify according to system requirements:

- Data was written completely at the destination.
- Content or manifests can be verified for integrity.
- Data remains searchable by identifiers needed for investigation.
- Decryption keys and schema info remain managed.
- Archive access permissions are no broader than authorized scope.
- Restore workflows genuinely read the data within the required time.

An "upload succeeded" response does not prove the entire chain. Checksums detect content changes but do not replace verifying origin, key protection, or readability.

If online lookup responds in seconds while archive retrieval takes hours, investigative UIs and workflows must accurately reflect that capability. Never equate "data still exists" with "immediately usable."

### 8.2. Preserve enough semantics to read old data

IDs and versions are useful only while ways to interpret them exist:

- SchemaVersion needs corresponding readers or format docs.
- PolicyVersion must point to preserved rules, if investigations rely on those rules.
- Actor identifiers need controlled resolution, or minimal snapshots sufficient for investigative goals.
- Currency units, states, and reason codes need stable meanings.

Keeping entire personal profiles or entire system configurations is not required. Select minimal evidence sufficient to explain decisions while protecting access to referenced data.

### 8.3. Append-only does not mean keep forever

During retention, audit data can be designed as append-only, tamper-resistant, or tamper-evident. Once retention conditions expire, an authorized disposal flow can still remove data per policy.

When using hash chains, deleting a historical segment can break verification of remaining segments. Design sealing boundaries, manifests, or checkpoints appropriately and retain necessary verification metadata.

Never re-link a chain and claim history was never changed. Clearly distinguish policy-authorized disposal from unauthorized tampering.

## 9. Designing deletion jobs without breaking invariants

### 9.1. Illustrative Java planning check only

The snippet below is Java-style pseudocode, not a complete deletion job:

~~~java
record RetentionSnapshot(
    String eventId,
    Instant effectiveDeleteNotBefore,
    boolean activeHold,
    boolean unresolvedEvidenceDependency,
    boolean requiredDeliveryCompleted,
    boolean effectivePolicyKnown,
    long policyRevision,
    long holdRevision
) {}

boolean canPlanPurge(RetentionSnapshot snapshot, Instant now) {
    return snapshot.effectivePolicyKnown()
        && snapshot.effectiveDeleteNotBefore() != null
        && !now.isBefore(snapshot.effectiveDeleteNotBefore())
        && !snapshot.activeHold()
        && !snapshot.unresolvedEvidenceDependency()
        && snapshot.requiredDeliveryCompleted();
}
~~~

The function name **canPlanPurge** signals its limit: returning true means only that the record may enter a candidate list at snapshot capture time.

Never cache this boolean for hours and treat it as permanent deletion authority. Policies, holds, and dependencies may have changed.

### 9.2. Execution flows need concurrency control

A disposal workflow can be structured as follows:

1. Select candidates, recording explicit scope and observed state versions.
2. At purge authorization, re-read policy, holds, dependencies, and deadlines from authoritative sources.
3. Use appropriate synchronization so purge authorization and hold placement cannot miss each other.
4. Persist purge authorization durably before executing irreversible effects.
5. Execute disposal using a stable job ID and track each storage target.
6. Verify results, writing a receipt or incomplete status.
7. Retry in ways that never delete new scopes by mistake or falsely report completion multiple times.

Define the irreversible point of disposal in the system contract. Any hold registered successfully before that point must stop disposal. Once past that point, hold-placement APIs must return an appropriate status rather than promising the data is protected.

Checking a hold in the database and then deleting an object in external storage does not form an atomic transaction. Orchestration must bridge that gap, such as a state machine governing purge authorization and authoritative command ordering. Adding just a "double-check once more" step can still leave race conditions.

Do not hold a database transaction open for hours waiting on archive or storage responses. Design with durable state, versions, or locking mechanisms fitted to real boundaries.

### 9.3. Retention service permissions must be bounded

A retention service may need rights to delete policy-scoped data, yet must never gain permission to:

- Alter refund amounts or states.
- Create new approval decisions.
- Release arbitrary holds.
- Shorten deadlines by arbitrarily editing metadata.
- Query and export sensitive data outside operational needs.

Segregate permissions for managing policies, placing holds, executing disposals, and viewing data per the system's accountability model. Every admin command also needs actor context and corresponding audits.

### 9.4. Partition-based deletion must examine every record inside

Suppose a partition holds audits for multiple tenants on the same day. One tenant's data has expired, while another tenant still has a hold. Deleting the whole partition by date could destroy protected evidence.

Purge an entire partition or bundled object only when every piece of data inside qualifies. Using the minimum deadline among records is wrong; even the maximum deadline does not replace checking holds and dependencies.

Partitioning can be designed by retention class or administrative boundary to reduce conflicts. If retained data must be split out of a bundle, use a verified preservation workflow before deleting the original bundle, not an unverified copy operation.

## 10. Outbox, transactions, and idempotency have separate lifecycles

### 10.1. Do not clean outbox by record age alone

Outboxes usually commit alongside business changes. If a job deletes old entries before the publisher successfully forwards them, the business change persists while the destination audit store lacks the record.

Outbox cleanup must rely on delivery status and defined obligations, not `createdAt` alone. Having sent to a broker also does not automatically equal durable persistence in the final audit store if the system contract requires that assurance.

If the outbox is purely a delivery layer, clean it up after forwarding contracts and operational support windows finish. If it also acts as the sole authoritative evidence store, manage its retention as evidence rather than treating it as a temporary queue.

### 10.2. Audit TTL is not idempotency TTL

Suppose a payment command's deduplication record expires earlier than the audit. An attacker resends an old command. The audit still showing the command was once processed does not automatically prevent re-execution, unless an authoritative check mechanism is designed for that purpose.

Conversely, purging part of the audit must not drop business constraints such as "each refund is paid only once."

Separately define:

- Retry window and storage duration for idempotency results.
- Deduplication key scope by tenant, action, and appropriate subject.
- Durable constraints on business references or business states.
- Retention period for evidence of attempts and effective results.

Key expiration does not mean an old request may produce additional effects. State machines, unique constraints, or ledgers must keep enforcing invariants per the business model.

### 10.3. Keep links rather than keeping every identical attempt

Multiple technical events may exist for one command. Policy can distinguish evidence of committed effects from duplicate deliveries, as long as their relationship remains explainable.

When compacting data, state clearly what is kept and what is dropped. Never overwrite the original event's actor with the latest caller's actor, nor aggregate in ways that lose traces of attempts rejected due to different permissions or different tenants.

## 11. Replicas, backups, and encryption keys

### 11.1. Disposal scope must be enumerated

Audit data can reside in:

- Primary tables and replicas.
- Search indexes or analytics systems.
- Archive objects and old object versions.
- Caches, temporary files, and export packages.
- Investigative data stores.
- Backups and recovery environments.

A `DELETE` on the primary table does not prove all copies vanished. Policy must specify which systems delete immediately, which expire by backup lifecycle, and how restores are controlled.

For asynchronous or eventually consistent deletion, track progress states and lag bounds. Never report "fully disposed" when only a deletion request was sent.

### 11.2. Backups must not resurrect disposed data

Not every architecture can selectively delete an event inside an immutable backup. Backup lifetimes can be managed and restores restricted, provided those limits are accurately documented.

When restoring an older snapshot, previously policy-disposed data can reappear. Recovery workflows must reconcile disposal states or re-apply disposal decisions before serving data.

This reconciliation data must also be governed: it must suffice to prevent reappearance without storing raw copies of the disposed data. Minimal identifiers and scope info per design can be used.

If data is under hold, backup and restore plans must ensure readable evidence copies remain. Never let all readable copies expire while dashboards still display an active hold.

### 11.3. Key lifecycles must match data lifecycles

Encrypted archives lose value if decryption keys are destroyed too early. Retain decryption capability for data still within retention and test key recovery as required.

Key destruction can be part of data disposal, but is appropriate only when:

- Key scope is narrow enough not to lose other data that must be kept.
- Key copies and key recovery paths are managed.
- No plaintext copies or copies encrypted under other keys exist outside handling scope.
- Holds and dependencies have been resolved.

A key shared across multiple tenants cannot be destroyed to delete one tenant without impacting other tenants.

Decryption keys and signature-verification keys play different roles. When evidence is signed, systems may need to retain public keys, algorithm version info, and manifests to verify remaining retained data. Never treat "keys rotated" as equivalent to "old data disposed" or "old evidence no longer needs verification."

## 12. Disposal receipts and retention monitoring

### 12.1. Receipts must accurately reflect outcomes

A disposal receipt can contain:

~~~json
{
  "dispositionId": "disp-2048",
  "policyId": "refund-audit-retention",
  "policyRevision": 6,
  "scopeReference": "retention-batch-351",
  "authorizedAt": "2026-04-02T01:00:00Z",
  "completedAt": "2026-04-02T01:03:12Z",
  "executorServiceId": "audit-retention-worker",
  "deletedRecordCount": 1840,
  "targets": [
    {
      "name": "primary-audit-store",
      "status": "VERIFIED"
    },
    {
      "name": "audit-search-index",
      "status": "VERIFIED"
    }
  ],
  "outcome": "COMPLETED_FOR_DECLARED_SCOPE"
}
~~~

The example declares completion only for the declared scope. If backups remain awaiting policy expiration, status and reports must reflect that per the data governance contract.

Never copy disposed actor contexts, payloads, and personal data into the receipt. Doing so merely moves the data to a new store and calls it "deleted."

Disposal records have their own retention policy. Avoid infinite chains where deleting a receipt creates another full copy of it.

If a process crashes after storage deletion yet before writing `COMPLETED`, subsequent runs must reconcile state and finish the same `dispositionId`. Never delete a new scope or record a separate disposal simply because the job retried.

### 12.2. Operational metrics must answer concrete questions

| Metric | What to detect |
|---|---|
| Eligible records awaiting processing | Cleanup job stalled or stopped |
| Age of oldest overdue candidate | Data class left out of lifecycle |
| Records with undetermined policy | Classification bug or schema change |
| Candidates blocked by holds or dependencies | Volume of evidence requiring continued retention |
| Archive write and read-back errors | Data exists yet risks being unusable |
| Replicas with unverified disposal | Uneven completion across stores |
| Outbox backlog | Forwarding obligations may be incomplete |
| Restore outcomes applying disposal state | Risk of data reappearing |
| Anomalous policy or hold modifications | Lifecycle admin privilege abuse |

Monitoring long-lived holds for owner review does not mean auto-releasing holds by age. Release only when corresponding conditions and authority are met.

## 13. Test scenarios during implementation

The following scenarios are for designing tests on a real system; illustrative code in this lesson is not an executed implementation.

| Scenario | Outcome to verify |
|---|---|
| `now` immediately before deadline | No deletion authorization created before permitted time |
| `now` exactly at deadline | Passes time condition only; holds and dependencies still checked |
| Client sends very old `occurredAt` | Record not made immediately deletable via self-declared timestamp |
| Late-arriving event or archive re-import | Retention clock follows policy; not accidentally shortened or extended |
| Job picks candidate then hold arrives | Hold accepted before irreversible point must block deletion |
| Release one of multiple holds | Remaining active holds still protect the data |
| Policy extended while job runs | Does not delete under stale deadline snapshot |
| Partition contains held records | Entire partition not deleted merely because most data expired |
| Incomplete or undecryptable archive write | Readable copy not deleted before tier-transition checks pass |
| Delete record referenced by another decision | Does not break explainability while dependency must remain |
| Old outbox entry with incomplete delivery | Events requiring forwarding are not lost |
| Idempotency key expires then old command arrives | Does not re-create effects violating business invariants |
| Worker crashes after deleting one target | Retries same disposition, tracks unfinished targets |
| Search index retains data after table deletion | Does not report completion beyond verified scope |
| Backup restore contains disposed data | Disposal state applied before serving data |
| Encryption key shared across scopes | Key not destroyed causing loss of data still required |
| Tenant t-a swaps ID to release t-b's hold | Blocked by object-level permissions |
| Payload contains credentials or excess data | Excluded from audits and disposal receipts |

Reconcile business state, evidence stores, and retention job state. Checking "job succeeded" is insufficient if archives are unreadable, holds were bypassed, or backups resurrect data.

## 14. Checklist for designing an audit retention policy

Before deploying for price edits, approvals, payments, or permission changes, determine:

1. Which evidence types must be retained to explain decisions and committed effects?
2. Which timestamp starts the clock for each type, and who confirms that timestamp?
3. Are deadlines, time units, and allowed disposal lag clearly defined?
4. Are actor contexts, schemas, policies, and necessary links preserved throughout investigative windows?
5. Under which permissions are holds placed, released, and checked; how is contention with disposal resolved?
6. When policies change, how are existing data and pending deletion candidates handled?
7. Are archives searchable, readable, and verifiable with appropriate permissions and keys?
8. Do outboxes, idempotency stores, and ledgers have distinct lifecycles while maintaining business invariants?
9. Do all managed replicas, backups, indexes, and exports have expiration or handling procedures?
10. Do receipts accurately reflect completion scope without copying back data slated for disposal?

An audit retention policy is valuable when the system both keeps required evidence and explains why any piece of data remains or was disposed of. That requires time rules, object-level permissions, state machines, transactions, and deduplication mechanisms to all adhere to defined business conditions.
