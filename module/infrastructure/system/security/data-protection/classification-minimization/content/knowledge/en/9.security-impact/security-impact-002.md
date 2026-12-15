# Integrity impact

## 1. How important is integrity?

A learning platform stores test scores, progress, course completion status, and certificate issuance records. If an attacker alters a score, a sync bug mistakenly writes a `COMPLETED` status, or an analytics pipeline miscalculates the number of eligible learners, the data may still remain **confidential** and the system may still be **available**, yet decisions made from that data are no longer trustworthy.

**Integrity impact** is the consequence that occurs when data, state, or processing results are modified, added, deleted, replaced, reordered, or misinterpreted contrary to defined rules and authoritative sources. Consequences can include issuing incorrect certificates, failing to record learning outcomes, miscalculating invoices, missing deletion requests, or making adverse decisions affecting individuals.

In the `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION` module, data governance is not solely about preventing leaks. **Inventory, classification, purpose definition, collection reduction, sharing limits, masking, retention, deletion, and protection of logs, copies, and test data** must also keep data **accurate, consistent, and verifiable** when needed. Good minimization shrinks the data surface requiring protection, whereas careless minimization can discard information essential for verifying correctness.

### Learning objectives

After this lesson, learners will be able to:

1. Distinguish integrity impact from confidentiality impact and availability impact.
2. Recognize deviation modes: tampering, input errors, overwrites, duplicate processing, lost events, clock/timing skew, aggregation errors, and stale data restoration.
3. Assess integrity impact severity by affected subjects, business decisions, scope, detectability, and recoverability.
4. Explain how classification and minimization affect the trustworthiness of data flows and derived products.
5. Place controls at points of input, write, transformation, transmission, sharing, storage, deletion, and recovery.
6. Apply constraints, transactions, versioning, idempotency, reconciliation, and auditing to protect integrity in context.
7. Design an example for managing learning outcomes, detecting discrepancies, and recovering with evidence.

## 2. Integrity in the CIA triad

In information security, **CIA** is commonly used to distinguish three properties:

| Property | Question | Incident example |
| --- | --- | --- |
| **Confidentiality** | Who is authorized to know the data? | Learner emails are sent to an unauthorized person |
| **Integrity** | Has data or an operation been altered without authorization, corrupted, or lost correctness? | A score is changed from 60 to 90 or assigned to the wrong person |
| **Availability** | Are data and services available when needed? | Learning results cannot be accessed during an exam period |

An incident can affect multiple properties. For instance, an attacker compromising an admin account can simultaneously view sensitive data, alter scores, and disrupt services. During analysis, separate each type of consequence to select appropriate controls.

**Integrity does not just mean “nobody modifies data.”** Many modifications are completely legitimate, such as a learner updating their display name or an instructor adjusting a grade after a re-evaluation. What must be protected is **the correctness of the operation, authorized actors, state transition rules, data sources, and change evidence**.

### 2.1. Dimensions of data integrity

| Dimension | Verification question | Example |
| --- | --- | --- |
| **Accuracy** | Does the value reflect the true event or authoritative source? | A score of 85 must be the confirmed grading result |
| **Completeness** | Are any mandatory records or events missing? | No valid submissions are dropped |
| **Consistency** | Do related tables and systems follow shared rules? | A certificate does not read “issued” if criteria are not met |
| **Validity** | Does the value match data types, ranges, and business rules? | Score within 0–100 per the defined grading scale |
| **Authenticity/provenance** | Which actor, system, and process produced the data? | Completion event emitted by an authorized learning service |
| **Timeliness** | Is the data current enough for the present decision? | Delivery address must be the confirmed address for the latest order |
| **Traceability** | Can we explain who changed it, why, and the before/after versions? | Grade appeal has a decision ID, approver, and timestamp |

These dimensions are interrelated but not interchangeable. A value with a valid checksum can still be **business-incorrect** if the source entered the wrong input; a table containing every record can still lack correctness if records are attributed to the wrong learner.

### 2.2. Technical integrity vs. semantic integrity

- **Technical integrity:** Data is not altered unexpectedly during storage, transit, or a rule-based transformation; e.g., checksum verification, digital signatures, database constraints.
- **Semantic/business integrity:** Data carries the right meaning, applies the right rules, and reflects true real-world state; e.g., “course completed” must be computed according to approved criteria.

A valid digital signature proves the data corresponds to the signing key and the signed content has not changed under the verification mechanism; **it does not prove the original data is true**. Likewise, a successful database transaction guarantees certain transactional properties, not that the certificate issuance logic is bug-free.

## 3. Why data discrepancies lead to security impact

Impact depends on **what decisions rely on the data**, who bears the consequences, and whether discrepancies propagate to other systems.

### 3.1. Asset-based scenarios

| Data/asset | Illustrative discrepancy | Potential consequences |
| --- | --- | --- |
| Test scores | Unauthorized grade modification or misattributed submission | Wrongful certificate issuance; unfairness to learners |
| Payment status | Marked paid when unpaid or vice versa | Wrong fulfillment, denied benefits, financial reconciliation errors |
| Authorization attributes | Modified role, group, or tenant ID | Unauthorized access opened, potentially leading to further data exposure |
| Classification labels | Changing `RESTRICTED` to `PUBLIC` without justification | Sharing controls weakened, increasing data exposure risk |
| Retention configuration | Extended period or wrong expiry calculation base | Over-retention or premature deletion before obligations end |
| Deletion request history | Mistakenly marked “completed” when copies remain unprocessed | Request not properly fulfilled, hard to prove and remediate |
| Delivery address | Unintended destination modification | Misdelivery, lost goods, or information disclosure |
| Analytics tables | Double counting or dropped events | Wrong product decisions and resource misallocation |
| Logs/audit trails | Deletion or alteration of access traces | Difficult investigation and accountability |
| Backups | Corrupted copies or stale state | Improper recovery, reappearance of expired data |

A minor integrity flaw on one screen can become a major impact if downstream systems treat that data as an authoritative source and act automatically. **Data lineage** and **data flow inventory** help reveal this propagation.

### 3.2. Contextual impact assessment

There is no fixed severity for every field. For example:

- A wrong forum display name may only cause minor inconvenience in one context.
- A wrong legal name on a certificate or billing record can affect entitlements and reconciliation.
- A wrong classification label on identity document data can cause severe security impact by disabling part of the controls.

You can use the following question framework, without treating it as a rigid scoring formula:

1. **Which decisions depend on the data?** Display, transactions, authorization, certification, or reporting?
2. **What harm can discrepancies cause?** Financial loss, loss of benefits, privacy intrusion, obligation breach, loss of investigability?
3. **What is the scope?** One record, one tenant, multiple systems, or all historical data?
4. **Duration and detection?** Is the discrepancy detected immediately or months later?
5. **Is proper recovery possible?** Are there authoritative sources, reliable history, and repair procedures?
6. **Does it propagate?** Which derived tables, events, caches, reports, and third parties have consumed the wrong data?

This forms the basis for impact assessment; **likelihood** is a separate dimension used in overall risk analysis. Do not conflate “unlikely” with “low consequence.”

## 4. Classifying data by integrity impact

### 4.1. Do not equate confidentiality level with integrity level

A data classification system may use aggregate labels like `PUBLIC`, `INTERNAL`, `CONFIDENTIAL`, `RESTRICTED`. However, those labels do not always reflect integrity protection needs.

For instance, a **public** published price list may not be confidentially sensitive yet requires high integrity: if altered to an unintended low price, the system may accept erroneous orders. Conversely, a private draft with little influence on business decisions may need high confidentiality but lower integrity impact.

Therefore, alongside sensitivity labels, an organization can record separate impact attributes for **C/I/A** or equivalent consequence categories.

| Illustrative asset | Confidentiality | Integrity | Rationale |
| --- | --- | --- | --- |
| Public price list | May be low | May be high | Wrong prices affect transactions |
| Public guidance content | Low if intended for publication | Moderate or high depending on role | Wrong instructions can cause unsafe or erroneous actions |
| Identity verification records | High | High | Either exposure or tampering causes serious consequences |
| Authorization rules and data labels | Content-dependent | Very high in systems with sensitive privileges | Wrong changes grant out-of-scope access |
| Test scores | Contains personal data | High if used for certification | Wrong scores affect learner entitlements |
| Generic technical error codes | May be low | Moderate depending on operations | Wrong metrics mask incidents |

These levels are examples for **practicing the methodology**, not an official classification matrix. Organizations must define criteria and thresholds based on actual functions and obligations.

### 4.2. Classification and lineage of derived data

Suppose table `course_completion_report` is generated from learning data. Column `completed_learners` might not contain emails, yet if the pipeline double-counts or filters incorrectly, the report still carries significant integrity impact.

At each transformation, verify:

- Are input sources trustworthy and the right version?
- Are filters, joins, mappings, timezones, and test-data exclusions verified?
- Is the output used for decisions or purely observation?
- Can corrupted inputs, missing events, or reruns be detected?
- Are classification labels and integrity attributes reassessed when data is aggregated or joined?

Do not automatically downgrade integrity impact when data is aggregated, hashed, or masked. **Sensitivity from disclosure** and **impact from inaccurate data** are two distinct evaluations.

## 5. Sources of integrity discrepancies

### 5.1. Unauthorized intentional manipulation

- Compromised accounts modifying profiles or transaction states.
- APIs lacking authorization checks allowing modification of other users' records.
- Insiders with overly broad privileges editing data or deleting audit trails.
- Abused pipelines or service keys emitting fake events or altering results.
- Modified label, permission, or retention configurations to conceal actions.

The core defense is defining **which actor has permission to perform which operation on which resource in which context**, enforcing controls at the backend, retaining evidence, and separating duties for sensitive changes. Never trust a client-supplied `learnerId` or `isAdmin`.

### 5.2. Unintentional discrepancies

- Input forms lacking validation; data not normalized consistently.
- Concurrent edits overwriting each other without version checks.
- Job retries creating duplicate records or charging twice.
- Lost events when a service updates the database but fails to publish a message.
- Out-of-order data arrival; stale updates overwriting newer states.
- Pipelines using inconsistent timezones, rounding rules, or business definitions.
- Premature deletion of data; snapshot restores bringing back stale data.
- Masking or ETL altering values without clear rules, breaking reconciliation.

In these scenarios, there need not be an attacker, yet **consequences to integrity** can still be severe.

### 5.3. External sources and derived data

Data received from partners, webhooks, or batch imports can be incomplete, replayed, or undergo schema changes. Training or evaluation datasets can acquire mislabeled records, missing fields, or fail to reflect expected distributions.

A good “data contract” specifies schema, origin, sender authority, version, value definitions, idempotency keys, validity periods, and error-record handling. Every consumer must know **what form of evidence it is trusting**, rather than just “message received over HTTPS.”

## 6. How data minimization impacts integrity

Minimization is an important risk-reduction principle, but **it must not strip data essential for verifying correctness**.

### 6.1. When minimization improves integrity

- Fewer input fields reduce form errors and stale inaccurate data.
- Fewer copies lower the chance multiple systems hold conflicting versions.
- Limiting consumers leaves fewer places capable of altering or re-emitting bad data.
- Deleting expired data reduces accidental use of historical records.
- Just-in-time collection captures fresher values, such as a delivery address right before checkout.
- Forwarding only needed results prevents downstream consumers from misusing unrelated fields.

For example, if a completion report only receives aggregated metrics computed at the source, it does not need a verbatim copy of learner profiles. This reduces PII in analytics and lowers the risk of consumers processing fields outside intended purpose.

### 6.2. When over-reduction can corrupt data

| Purpose | Data that can be omitted | Data/evidence that may still be required |
| --- | --- | --- |
| Book delivery | Unrelated date of birth, occupation | Valid delivery address, order ID, delivery status |
| Age verification | Full date of birth may be omitted if permitted and alternatives exist | Verification result, context, and minimum evidence per obligation |
| Counting unique completers | Do not send emails to the dashboard | Source may need learner ID to deduplicate before aggregating |
| Investigating transaction failures | Do not log full requests containing secrets | Request ID, event ID, status, timestamp, and error code sufficient for reconciliation |
| Data recovery | Do not keep every snapshot indefinitely | Reliable recovery point within defined retention window |
| Certification | Full clickstream not needed | Completion evidence matching criteria and issuance decision |

Therefore, ask both questions simultaneously:

1. **Is this data truly needed to fulfill the purpose or verify the result?**
2. **Is there a less sensitive or less granular way that still preserves verifiability?**

Some fields are only needed in the **source processing zone** for computation, while the destination only needs the final result. Not every field influencing a calculation needs to be stored in every derived copy.

### 6.3. Masking and accuracy

Masking must fit the context. For example, displaying `******1234` can help a user recognize a registered phone number, but it cannot serve as a unique identifier because many numbers share the last four digits.

Common pitfalls:

- Using masked values for full-number equality matching → false matches.
- Overwriting source data with a `REDACTED` placeholder and breaking legitimate processes needing original values.
- Poorly designed hashing coupled with assuming all duplicates can still be checked.
- Hiding metadata needed to explain calculations, making metrics unreconcilable.

It is better to separate **protected source data** from **reduced projections for recipients**, clearly defining which data is authoritative and when raw data may be processed.

## 7. Architecture for protecting integrity across the data lifecycle

### 7.1. Control point diagram

```mermaid
flowchart LR
    U["User / external source"] --> V["API: authN, authZ,<br/>validation, anti-replay"]
    V --> S["Service: business rules,<br/>idempotency, transitions"]
    S --> DB[("DB: constraints,<br/>transactions, versioning")]
    DB --> O[("Outbox / events")]
    O --> C["Consumer: source verification,<br/>dedup, order check"]
    C --> R[("Read model / reports")]
    DB --> B[("Verified backups")]
    S --> A[("Protected audit")]
    C --> A
    R --> Q["Reconciliation / quality monitoring"]
    Q --> FIX["Investigate and repair data<br/>per procedure"]
```

This diagram is a conceptual model; not every system must use outbox or CQRS. The goal is that **every boundary where data can change has corresponding controls**: valid source, authorized operation, rule-compliant transformation, and sufficient evidence to detect and repair errors.

### 7.2. At collection points

- **Type and format validation:** Check numeric types, lengths, ranges, and field structure.
- **Semantic validation:** Permit only valid business state transitions.
- **Identity and permission checks:** Is the caller authorized to create/modify this record?
- **Source verification:** Do webhooks or partner inputs have appropriate authentication and replay protection?
- **Staleness checks:** Reject updates from outdated requests/sessions that would overwrite newer states.
- **Collection boundaries:** Prevent accepting or persisting fields outside the API contract.

Annotations like `@NotNull` or format checks are only the first layer. A properly formatted email does not prove mailbox ownership; an in-range score of `95` does not prove the learner earned that score.

### 7.3. At storage

Apply appropriate controls:

- Primary/foreign keys, unique constraints, and check constraints to enforce invariants expressible in the database.
- Transactions for changes that must succeed or fail atomically.
- Optimistic locking, versioning, or suitable serialization to prevent concurrent overwrites.
- Least-privilege write permissions; separate authorization for sensitive state changes.
- Appropriate history or audit logging to trace modifications and approvals.
- Consistency verification across replication, migrations, backups, and restores commensurate with criticality.

Do not rely on a single `CHECK` constraint to replace business rules spanning multiple tables, external system state, or human approvals.

### 7.4. During event transmission and processing

Common risks are **duplicate, lost, out-of-order, or spoofed events**. Consider:

- Stable Event IDs and idempotency/deduplication at consumers.
- Versioning and per-entity/aggregate ordering rules where required.
- Schema versions and producer–consumer data contracts.
- Outbox or other consistency patterns when updating DB and emitting events.
- Permissioned and retention-bound retry/DLQ mechanisms, plus reconciliation for stuck records.
- Transport authentication and integrity protection; do not trust a “sender” field inside the payload alone.

**At-least-once delivery** can result in duplicate deliveries. Never assume each message is processed exactly once unless the architecture guarantees it; business logic must recognize and handle duplicates appropriately.

### 7.5. At derived data stores

Watch how bad data propagates rapidly through pipelines:

```mermaid
flowchart TD
    A[("enrollments<br/>source data")]
    B["Filter valid statuses"]
    C["Deduplicate learner_id"]
    D["Group by course and month"]
    E[("monthly_completion_metrics")]
    F["Dashboard / certificates"]
    A --> B --> C --> D --> E --> F
    B -.-> CHECK1["Verify status definitions"]
    C -.-> CHECK2["Verify dedup key"]
    D -.-> CHECK3["Verify timezone & window"]
    E -.-> CHECK4["Reconcile source–target metrics"]
```

At each step, record the source, calculation definition, version, and check results. A pipeline producing “schema-valid” output can still be wrong if filter conditions or data cutoff times are inconsistent.

## 8. Techniques for protecting integrity

### 8.1. SQL constraints and transactions

Example results table with basic invariants:

```sql
CREATE TABLE assessment_results (
    result_id BIGINT PRIMARY KEY,
    learner_id BIGINT NOT NULL,
    assessment_id BIGINT NOT NULL,
    score INTEGER NOT NULL,
    status VARCHAR(24) NOT NULL,
    version BIGINT NOT NULL DEFAULT 0,
    CONSTRAINT score_range CHECK (score BETWEEN 0 AND 100),
    CONSTRAINT valid_status CHECK (
        status IN ('DRAFT', 'SUBMITTED', 'APPROVED')
    ),
    CONSTRAINT unique_submission UNIQUE (learner_id, assessment_id)
);
```

Constraints depend on real design: some systems allow multiple attempts or scales other than 100, in which case the unique constraint and `score_range` must change. Do not treat illustrative SQL as a universal exam schema.

Transactions can guarantee that result changes and related status updates are recorded consistently within one database. However, if emails or external events must be sent outside the DB, consistency between the DB and external systems must be designed separately.

### 8.2. Optimistic locking against overwrites

Suppose two users open result version 7 simultaneously. The first updates the score; the second submits an update from a stale screen. Without version checking, the second operation can overwrite a valid change.

SQL pseudocode:

```sql
UPDATE assessment_results
SET score = :new_score,
    version = version + 1
WHERE result_id = :id
  AND version = :expected_version;
```

If 0 rows are updated, determine whether the record does not exist, the caller lacks permission, or the version changed before returning an appropriate error; **do not blindly retry with the new version** and bypass verifying user intent.

JPA example:

```java
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.Version;

@Entity
public class AssessmentResult {
    @Id
    private Long id;

    private Integer score;

    @Version
    private Long version;
}
```

`@Version` helps detect update conflicts in standard JPA workflows, but does not replace authorization checks, state transitions, validation, or transaction exception handling. Especially with bulk updates or custom SQL queries, ensure the versioning mechanism is actually enforced.

### 8.3. State machines for sensitive changes

Example grading workflow:

```mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> SUBMITTED: submit result
    SUBMITTED --> APPROVED: authorized reviewer approves
    SUBMITTED --> DRAFT: return for revision
    APPROVED --> CORRECTION_PENDING: appeal requested
    CORRECTION_PENDING --> APPROVED: revision approved
```

Do not allow a direct `APPROVED → DRAFT` update via an unauthorized command. Every transition must record who requested it, business rationale, version, and approval outcome. If a function requires dual control or electronic signatures, enforce specific requirements per policy.

### 8.4. Idempotency and duplicate handling

If a service receives the same “lesson completed” event twice, a counter aiming to count unique completers should not increment twice.

Conceptual logic example:

```text
handle(event):
    verifySourceAndSchema(event)
    beginTransaction()
    if processedEventStore.contains(event.id):
        commit()
        return ALREADY_PROCESSED

    validateBusinessTransition(event)
    updateProgressOnce(event.learnerId, event.lessonId)
    processedEventStore.insert(event.id)
    commit()
    return ACCEPTED
```

In real implementations, checking and recording idempotency keys must be concurrency-safe (e.g., unique constraint/transaction) and have an appropriate retention policy. Event IDs must also be contractually unique within scope; do not trust arbitrary IDs manipulable by untrusted sources.

### 8.5. Hashes, MACs, digital signatures, and integrity checks

| Mechanism | What can it help with? | What does it NOT prove? |
| --- | --- | --- |
| **Checksum/hash** | Detects if a file/payload differs from a trusted reference value | Does not authenticate the source; an attacker able to alter both file and hash can bypass it |
| **HMAC/MAC** | Verifies integrity and authenticity under a shared secret key | Does not distinguish individual senders within a group sharing the same key |
| **Digital signature** | Verifies content was signed by the corresponding key and unaltered after signing, if keys are managed properly | Does not guarantee the underlying information is business-accurate |
| **TLS** | Protects transit between authenticated endpoints when properly configured | Does not prevent an endpoint from sending wrong values or a consumer from mishandling them |
| **Protected audit** | Detects/traces modifications and supports investigations | Does not inherently prevent erroneous operations or restore data |

For example, when moving a backup to an external store, verify its hash against an **independently stored and protected reference value**. For webhooks, verify signatures/HMAC per the provider's official specification where available, combined with timestamp, replay, and origin checks. Do not invent your own cryptographic algorithms.

## 9. Integrity and security metadata

Business data is not the only thing with integrity impact. **Metadata controlling how the system protects data** can sometimes carry an even higher impact level.

### 9.1. Classification labels

If identity verification data is labeled `RESTRICTED` but a sync job accidentally flips it to `INTERNAL`, downstream authorization may allow inappropriate users to view the data. Label modification is an **integrity event** requiring control.

Controls:

- Labels or tags attached at an owned authoritative source.
- Appropriate control inheritance on copy; transformations trigger risk reassessment.
- Downgrading labels requires formal approval and evidence, never consumer self-selection.
- Audit classification changes and detect sensitive fields missing labels.

### 9.2. Processing purpose and sharing scope

If a record's `purpose_id` is switched from `account_verification` to `marketing` just to let a new pipeline read it, purpose has been tampered with. Purpose registries and data contracts require versioning, owners, approvals, and release checks.

An “allowed to share” decision should not be a boolean toggled by an unauthorized client or worker. Access rights must be enforced by a trusted policy point evaluating resource, action, identity, purpose, and context.

### 9.3. Retention and deletion state

Integrity flaws in deletion policies cause two-sided harm:

- **Premature deletion:** Losing data still needed for obligations or legitimate functions.
- **Late deletion / false completion:** Retaining data beyond purpose or making false claims that a request was fulfilled.

For valid deletion requests, link source data, copies, caches, indexes, logs, backups, and recipients via inventory/lineage. A `COMPLETED` status must have clear meaning: which systems finished processing, which copies remain under valid exceptions, and what evidence supports it. Never treat flipping a status field in a request table as sole proof that all copies are gone.

## 10. Protecting logs and audit trails against integrity impact

### 10.1. Logs are both evidence and a sensitive data source

Logs help identify which operation modified a record, but logging entire requests, passwords, tokens, or profile contents creates new exposure risks.

What NOT to do:

```java
// Do not log the entire object; it may contain personal data and secrets.
log.info("Updated assessment result: {}", request);
```

Replace with a schema-structured event:

```java
log.info(
    "assessment_change resultId={} requestId={} actorId={} action={} outcome={}",
    resultId,
    requestId,
    actorId,
    "APPROVE_CORRECTION",
    outcome
);
```

Identifiers like `actorId` or `resultId` still require protection scoping and can constitute personal data when linkable to users. Audit logs should hold sufficient metadata for investigation (who, action, resource, timestamp, outcome, version, decision reference), **without storing unnecessary raw content**.

### 10.2. Ensuring the integrity of the audit trail itself

- Restrict log edit/delete permissions; separate application accounts from log administration accounts.
- Forward critical events to an independently controlled sink or architecturally tamper-resistant mechanism.
- Synchronize clocks per policy; record source and correlation IDs for cross-checking.
- Alert on missing events or sudden log stream drops.
- Maintain retention sufficient for investigation without keeping logs indefinitely “just in case.”
- Test reconstructing history from events and backups rather than relying solely on UI displays.

Append-only or tamper-evident mechanisms aid detection of alterations, yet still require governing privileged access, keys, policy-driven deletion, and monitoring for dropped events.

## 11. Backups, restores, and data integrity

### 11.1. A backup “file existing” is not a trustworthy backup

Ask at least four questions:

1. Can the copy be read and decrypted via authorized procedures?
2. Is the file/object intact compared to when it was created?
3. Is the data internally consistent across tables, transactions, and related systems?
4. Does the restored copy reflect the **intended recovery state**, including permission changes, labels, retention, and deletion requests occurring after the snapshot?

**A matching hash is insufficient** to answer questions 3 and 4: it only confirms content integrity relative to a trusted reference checkpoint.

### 11.2. Risk of data resurrection after restore

Suppose a deletion request was executed in the primary database today, while last week's backup still holds the data. Restoring after an incident can bring back the old state.

Recovery procedures need a mechanism to reconcile changes **after the snapshot timestamp**, including deletion/restriction requests, authorization updates, bad-data corrections, token revocations, and retention policies. This does not mean every immutable backup can delete individual records immediately; backup expiry, access permissions, and procedures to bring restored data into compliance before reuse must be governed.

### 11.3. Restore testing is part of verification

Conduct checks appropriate to criticality:

- Verify checksums/signatures as designed.
- Perform test restores in controlled environments; verify constraints, row counts, and consistency.
- Reconcile business invariants, not merely whether the database boots.
- Test reapplying post-snapshot changes or replay/reconciliation mechanisms.
- Ensure test/restore datasets are protected and deleted per lifecycle rules.

Do not run test restores containing sensitive production data in weakly protected environments without proper assessment and controls. Synthetic data and dedicated test suites can validate many integrity objectives without production copies.

## 12. Practical scenario: erroneous certificate issuance from duplicate events

### 12.1. Context

A learning platform has the following components:

- `learning-service` updates lesson outcomes.
- `progress-db` stores individual learner progress.
- `event-bus` delivers `lesson_completed` events.
- `certificate-service` evaluates course completion eligibility.
- `analytics` counts completers.
- `audit-service` receives change events.

One day, the queue retries after a network glitch. Several `lesson_completed` events are delivered and processed twice. The analytics consumer increments its counter twice; `certificate-service` also processes duplicates and issues a certificate to a learner who has not yet met policy criteria.

### 12.2. Integrity analysis

| Component | What can go wrong? | Consequences | Control points to verify |
| --- | --- | --- | --- |
| Learning service | Emits event before transaction commits | Event does not match source state | DB–event consistency design |
| Event bus | At-least-once delivery; replays occur | Consumers receive duplicates | Event ID, retention, delivery contract |
| Certificate consumer | Advances progress on duplicate event | Erroneous certificate issuance | Idempotency, eligibility criteria, source record check |
| Analytics consumer | Counts events instead of unique learners | Inflated reports | Metric definition, dedup, reconciliation |
| Audit | Drops event ID or omits issuance decision | Hard to explain root cause | Sufficient, controlled event/decision audit |
| Backup/restore | Restores prior to state correction | Discrepancies reappear | Post-restore replay/reconciliation |

The key is distinguishing **receiving an event** from **a new business outcome occurring**. A duplicate message does not mean a learner completed the lesson another time.

### 12.3. Step-by-step controls

**Step 1 — Define the source of truth.** Specify which progress DB and certificate rules are authoritative; “eligible” status must rest on required completion evidence, not merely event receipt counts.

**Step 2 — Define idempotency.** Each event carries a reliable ID; consumers record processed IDs transactionally or via concurrency-safe equivalents.

**Step 3 — Protect state transitions.** Never issue a certificate without verified eligibility; perform state transitions only through authorized services with versioning and audit.

**Step 4 — Reconcile.** Compare issued certificates against eligible learners at the source per period, criteria version, and relevant point-in-time data.

**Step 5 — Limit shared data.** Certificate service may need `learner_id` and progress evidence; analytics may need only aggregated metrics. Do not include unnecessary emails, addresses, or verification documents in every event.

**Step 6 — Remediate discrepancies.** Identify erroneous certificates, pause further impact if needed, assess affected individuals, adjust via business process, and preserve evidence. Never silently erase history to cover up wrongful issuance.

**Step 7 — Check residual paths.** Old events in DLQs, snapshots, caches, and derived tables can keep causing discrepancies if replayed; enforce versioning and post-fix reconciliation.

### 12.4. Classification and minimization analysis

| Question | Recommended decision |
| --- | --- |
| Keep full original payload in every consumer? | No; select fields per each consumer's purpose |
| Remove `learner_id` everywhere? | No if the source/consumer verifies or deduplicates per individual; omit from summary reports |
| Mask `learner_id` before computing certificates? | Only if the replacement mechanism still uniquely identifies accurately and is properly designed |
| How long to keep event IDs? | Match possible replay/retry windows, reconciliation needs, and policy; do not set an arbitrary number of days |
| Log failures when fixing data? | Record sufficient evidence to explain changes without logging unnecessary sensitive payloads |
| Which integration points have high integrity impact? | Certificate issuance decisions, progress updates, and data used to verify eligibility |

### 12.5. Acceptance testing

A test suite can include:

1. Resending the same event ID multiple times; business outcomes do not double-increment.
2. Sending two events with different IDs representing the same business action; verify semantic deduplication rules.
3. Reordering status update events; system does not revert illegally to an older state.
4. Disconnecting the broker right after database commit; pipeline still emits or reconciles the event.
5. Rerunning last month's batch with identical inputs and versions; numbers match deterministically.
6. Updating certificate criteria; impact analysis flags results needing recalculation or review.
7. Restoring an older snapshot; verify modified or deleted data is not brought back into service against policy.
8. Verifying no passwords, tokens, ID documents, or unnecessary data appear in logs, events, or test suites.

These can be executed with synthetic data and isolated test flows; copying real learner production data is unnecessary to test duplicate event logic.

## 13. Measuring, monitoring, and responding to integrity incidents

### 13.1. Useful metrics

| Metric | What issue does it detect? |
| --- | --- |
| Validation failure rate | Faulty input sources or schema drift |
| Version conflicts during updates | Concurrent writes, stale UI screens, or access flow issues |
| Duplicate events processed / prevented | Idempotency and retry behavior |
| Lag and unprocessed DLQ count | Stuck events, missing downstream data |
| Source–report metric discrepancies | Formula bugs, lost/duplicated events, timezone mismatches |
| Records violating business invariants | State transition gaps or write logic flaws |
| Out-of-process label/permission/retention changes | Governance metadata tampering risks |
| Successful restore tests with reconciliation | Ability to recover accurate data |
| Time to detect and remediate with evidence | Consequence response capability |

A high error count may reflect improved detection rather than rising risk. Interpret metrics with context, scope, and severity.

### 13.2. Process for handling suspected data discrepancies

```mermaid
flowchart TD
    DETECT["Detect discrepancy / anomalous edit"] --> TRIAGE["Identify asset, scope, and affected decisions"]
    TRIAGE --> CONTAIN["Stop further propagation or bad writes"]
    CONTAIN --> EVIDENCE["Preserve minimum evidence and control access"]
    EVIDENCE --> SOURCE["Reconcile with authoritative source, lineage, audit"]
    SOURCE --> PLAN["Approve repair plan and notify stakeholders"]
    PLAN --> REPAIR["Fix records / replay / recompute outputs"]
    REPAIR --> VERIFY["Verify invariants, downstream, and copies"]
    VERIFY --> FOLLOWUP["Fix root cause and update controls"]
```

Depending on severity, the process may involve data owners, security, operations, legal/privacy, and business teams. Do not automatically “overwrite with the latest value” before establishing which source is trustworthy or what data was tampered with.

### 13.3. Evidence and privacy during investigations

Integrity investigations often require comparing before/after states, event origins, and user actions. However, this does not license collecting all personal data outside scope. Retain needed records, versions, filtered metadata logs, reference IDs, and links to evidence in permissioned storage.

If broader collection or extended retention is required for a specific case, apply a bounded exception review process with an accountable owner. Simply tagging data as `incident` does not automatically make any processing appropriate.

## 14. Common misconceptions

| Misconception | Why it is wrong | Correct understanding |
| --- | --- | --- |
| “Encryption guarantees data integrity.” | Encryption primarily addresses confidentiality per mechanism; apps can still write wrong data | Authentication, validation, business rules, and reconciliation are needed |
| “Matching hashes mean the data is right.” | Hashes confirm alignment with a reference checkpoint, not source truth | Verify source, transformations, and business meaning |
| “Integrity is only broken by hackers.” | Race conditions, retries, ETL, and restores also corrupt data | Evaluate both intentional and unintentional discrepancies |
| “Minimization means deleting all extra fields.” | Some fields are needed for deduplication, verification, or reconciliation | Retain the minimum data still sufficient for the task |
| “Summary reports have no integrity impact.” | Wrong metrics lead to wrong decisions | Verify pipelines and metric definitions |
| “Masking always makes data safe and accurate.” | Masked values may not suffice for exact matching | Apply masking appropriately without corrupting the source |
| “The more detailed logs are, the better.” | Sensitive payloads create exposure risk and can themselves be altered | Capture minimal sufficient audit data and protect log integrity |
| “If a backup exists, recovery works.” | Backups can be corrupted, inconsistent, or hold stale state | Test and run restore drills, reconcile after recovery |
| “Deletion completed means no data exists anywhere.” | Caches, queues, exports, and backups may still hold copies | Track each location and report status honestly |
| “Locking tables removes the need for permission checks.” | Broad privileges and flawed logic can still corrupt data | Authorization, transactions, versioning, and audit complement one another |
| “Changing a data classification label is a minor doc edit.” | Labels govern access and sharing controls | Protect the integrity of governance metadata |

## 15. Applied exercise

A book delivery and online course service stores `order_id`, `learner_id`, `delivery_address`, `payment_status`, `shipment_status`, `course_completion_status`, and `certificate_issued_at`. Update events can arrive from payment webhooks, shipping partners, Learning Service, and Certificate Service. The product team wants to minimize data in all messages and purge records based on retention.

Perform the following:

1. Classify each field by **confidentiality impact** and **integrity impact**, explaining why the levels are not always identical.
2. Identify consequences if `payment_status` is wrong, `delivery_address` is altered, or `certificate_issued_at` is written before completion criteria are met.
3. Design invariants and state transitions for payment, delivery, and certification.
4. Identify which events require event IDs, signatures or source authentication, replay protection, and idempotency.
5. Select the minimum fields each consumer needs to receive; distinguish fields used for verification at source from fields needing sharing.
6. Design a reconciliation check between the operational DB and the dashboard table.
7. Explain how to mask addresses when staff only need to confirm the region, versus when full addresses must be viewed for delivery.
8. Write a plan to verify data when restoring from an older snapshot, accounting for transaction states and intervening deletion requests.
9. Define the minimum log fields sufficient to investigate unauthorized modification of `payment_status` without logging card details or secret payloads.
10. Propose alert metrics and a response workflow if many orders erroneously transition to `SHIPPED`.

**Reference hints:** Payment and certificate states have high integrity impact because they govern entitlements, money, and business decisions. Delivery addresses require both confidentiality and integrity protection. Dashboards may need only order counts by status, not full addresses. Webhooks need authentication per provider protocol and duplicate processing protection. Restores must reconcile post-snapshot events, especially data corrections and retention/deletion changes.

### Integrity review checklist for a dataset or flow

- [ ] Purpose and business decisions using the data are defined.
- [ ] Separate integrity impact assessment exists, not inferred solely from confidentiality.
- [ ] Authoritative source and data owner are clearly defined.
- [ ] Schemas, validation, constraints, and state transition rules are enforced.
- [ ] Every write operation has authentication, authorization, and resource scoping.
- [ ] Mechanisms exist for concurrent writes, retries, duplicate events, and ordering when needed.
- [ ] Derived data pipelines have lineage, versioning, checks, and reconciliation.
- [ ] Masking, aggregation, and minimization do not remove information essential for verification.
- [ ] Classification labels, permissions, purpose, and retention metadata are integrity-protected.
- [ ] Logs/audit suffice for investigation without capturing unnecessary sensitive payloads.
- [ ] Backups are checked and restore-tested, handling post-snapshot state changes.
- [ ] Caches, queues, DLQs, exports, test copies, and partner data have been reviewed.
- [ ] Alert metrics, accountable owners, and evidence-backed remediation procedures exist.

## 16. Conclusion

**Integrity impact is the consequence when data or processing state is no longer accurate, complete, consistent, or trustworthy for its purpose.** It can stem from attacks, human error, software bugs, third-party inputs, analytics pipelines, or improper recovery. Encryption and confidentiality alone do not resolve these failures.

Within `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION`, combine **inventory and source-of-truth definition → security impact classification → sufficient collection → write and transformation controls → sharing limits and masking → lineage reconciliation → verified retention/deletion → log, backup, and test data protection**. The goal is that every retained piece of data has a valid reason, is trustworthy for its purpose, and can be detected, traced, and corrected when wrong.

**Directional references:** NIST SP 800-53 for integrity, audit, access, and recovery control families; NIST SP 800-60 for impact categorization of information and systems; NIST Privacy Framework for personal data risk governance; OWASP Logging Cheat Sheet for what to include and exclude in logs. Assessment tables and code snippets in this lesson are illustrative; official impact levels and controls must be determined according to the specific system, organizational policy, and applicable obligations.
