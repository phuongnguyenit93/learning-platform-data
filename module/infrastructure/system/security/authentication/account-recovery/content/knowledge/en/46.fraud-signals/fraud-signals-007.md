# Fraud signal retention

## 1. Why do fraud signals need a lifecycle?

**Fraud signal retention** is the policy and mechanism governing the storage, usage, access restriction, and deletion of signals used for fraud detection.

In account recovery, signals may include anomalous network changes, unknown devices, repeated incorrect code attempts, signs of a stolen session, or a recently changed recovery channel. These data help decide whether additional verification is needed before resetting a password, replacing MFA, or registering a new passkey.

Keeping too little data loses the context needed to detect an attack chain or explain past decisions. Keeping too much increases the impact of unauthorized access and the risk of using stale information to judge current users.

A complete policy must answer:

- What data must be collected and for what purpose?
- Until when can a signal still be used in online decisions?
- Until when is the record stored and who may view it?
- What copies, features, or derived data exist?
- When is deletion considered complete?
- How are retention holds approved, scoped, and terminated?

OWASP recommends designing logs by purpose, protecting sensitive data, and managing the destruction of logs and their copies. [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html).

This article uses a hypothetical account recovery system. Illustrative durations are design choices to explain mechanisms, not mandatory deadlines for every service.

## 2. Distinguishing usability lifetime from storage retention

That a signal still sits in the database does not mean it is still fresh enough to influence recovery.

| Concept | Question to answer | Example |
| --- | --- | --- |
| Detection window | Across what span does the detector inspect events? | Counting wrong code submissions in a recent window |
| Signal validity horizon | Is the signal still usable for a current decision? | A network assessment expires after a defined timestamp |
| Record retention period | When is data due for deletion from its store? | Keeping normalized records for a period for investigation |
| Decision audit retention | How long must historical decisions remain explainable? | Storing outcome, reason codes, and policy version |
| Deletion lag | Once due, how long does the system take to execute deletion? | Batch deletion jobs run on schedules and take time to finish |
| Backup lifecycle | When do backups no longer contain the data? | Backups expire on their own schedule |

Suppose a signal has:

```text
observedAt  = 2026-11-23T08:00:00Z
validUntil  = 2026-11-24T08:00:00Z
retainUntil = 2026-12-07T08:00:00Z
```

After `validUntil`, the record may still be viewable by authorized personnel for historical investigation. The online decision service must exclude that signal from the active set, even if the deletion job has not run yet.

At `retainUntil`, the record becomes due for handling under its retention policy. If a valid evidence hold exists, the record can be moved to a restricted store. Keeping it for investigation does not re-enable its usability in recovery decisions.

Three permissions must stay separate:

1. Permission to store a record.
2. Permission to access the record for a specific purpose.
3. Permission to use the record as a basis for a current decision.

## 3. Classifying data before choosing retention periods

Do not apply a single TTL across the entire recovery record. Different data categories have different sensitivity, purposes, and deletion mechanics.

| Data category | Possible contents | Management direction |
| --- | --- | --- |
| Raw network observations | IP, user agent, request receipt time | Keep short enough for specific purpose; restrict access |
| Normalized events | Event type, timestamp, internal ID, source quality | Clear retention schedule and provenance |
| Detection features | Attempt counts, anomaly levels, network type | Tied to calculation window and source data |
| Risk assessments | Status, reason codes, detector version, validity horizon | Block usage once expired |
| Decision audit trail | Action, outcome, accepted evidence at reference level | Store minimally to explain history |
| Separately held investigation evidence | Data portion tied to a specific incident | Separate permissions, purpose, and review schedule |
| Aggregate statistics | Alert counts, support escalation rate, latency | Reduce linkability back to individuals |
| Authentication secrets | Passwords, OTPs, tokens, TOTP seeds, recovery codes | Never place in signal stores or general logs |

Information that "a recovery code was accepted" can be useful in a decision trail. The actual value of that code never needs to appear in anti-fraud records.

Similarly, referencing a session differs from storing the session cookie or bearer token. For passkeys, a signal store does not need copies of secret data or unrelated content just to record that a new credential registration occurred.

### 3.1. Minimize data at collection time

Collect only fields required for the defined purpose. If a detector only needs network type and anomaly level, do not copy the entire request into events by default.

Raw data zones can be separated from normalized data. Support staff typically only need case progression and reason codes; authorized investigators may need detailed network information.

Encryption protects data within the designed key model. It does not remove the need for retention limits or decryption access restrictions.

### 3.2. Hashing identifiers does not automatically create anonymous data

IP addresses and certain identifiers have value spaces or predictability that allow guessing. Direct hashing does not guarantee hiding the original source.

HMAC with a protected key can support linking within a chosen scope. However, a stable identifier still allows tracking across events and can be re-linked via other data. It still requires appropriate access and retention policies.

Statistics that strip account names yet retain rare devices, very fine-grained timestamps, and distinctive locations can still be identifiable. Aggregation must be evaluated alongside granularity and linkage risk, not merely whether a name column was dropped.

## 4. Building an owner-backed retention schedule

Each data category should have:

- A clearly described usage purpose.
- Allowed stored fields and sensitivity classification.
- The timestamp source starting the retention clock.
- Validity horizon and retention period.
- Stores and processors receiving the data.
- An accountable owner approving the policy.
- Handling for exceptions, deletion requests, and data in backups.
- Policy version to explain historical records.

A **hypothetical** schedule could be:

| Data category | Illustrative duration | Subsequent usage |
| --- | --- | --- |
| Raw network observations | 72 hours from valid observation | Due for deletion unless under separately held evidence |
| Normalized signal records | 14 days from observation | Online validity may be shorter, defined by detector |
| Minimal decision trail | 90 days from decision | For historical explanation, never as fresh auth evidence |
| De-linked statistics | 180 days from aggregation period | For effectiveness evaluation per defined purpose |
| Backups | 30 days per backup lifecycle | Block restoring deleted data into active systems |

These numbers cannot be copied into production configurations simply because they appear in an example. Responsible teams must choose durations based on purpose, incident detection timelines, sensitivity, operational feasibility, and applicable obligations.

ICO guidance on storage limitation emphasizes being able to justify data retention periods by purpose rather than keeping data indefinitely "just in case". This is a reference in the UK data-protection context; a service's applicable scope must be determined separately. [ICO: Storage limitation](https://ico.org.uk/for-organisations/uk-gdpr-guidance-and-resources/data-protection-principles/a-guide-to-the-data-protection-principles/storage-limitation/).

Policy changes must state clearly how they apply to existing data. Never silently extend durations on all old records or re-ingest deleted data.

## 5. Computing expiration from a stable anchor

A common mistake is resetting TTL on every read, rewrite, or reprocessing of an event. Frequently accessed data could then live forever even when policy claims finite retention.

In the illustrative model:

```text
validUntil  = min(observedAt + validityHorizon, sourceValidUntil)
retainUntil = retentionAnchor + storageHorizon
```

If the source does not provide `sourceValidUntil`, the policy engine applies the rule defined for that source type rather than inventing an expiration from missing data.

`retentionAnchor` is the anchor defined for the record category. For server-generated observations, observation time can be used. For decisions, decision-issuance time can be used. When receiving events from external systems, check event-time reliability and lag before choosing the anchor per policy.

Critical constraints:

1. The initial anchor does not change merely because a consumer reprocesses the event.
2. Duplicate event IDs do not create a new record with a fresh expiration.
3. Anomalously future timestamps must not be used to extend expiration.
4. Late-arriving events do not automatically receive a full new lifecycle.
5. Reformatting or migrating stores does not strip `retainUntil`.
6. Derived records must have their own policy and retain provenance for lifecycle handling.

If a signal needs refreshing, the system must create a new grounded observation or assessment. Re-reading an old record is not a new observation.

### 5.1. Derived data does not automatically stay forever

A feature may be computed from multiple events. When source events expire, determine whether the feature still needs to be kept, whether it can be linked back to an account, and whether it has its own approved schedule.

Not all derived data must share the exact retention period of source data. Yet creating a new table does not automatically create a right to keep data longer. If a feature still retains enough detail to closely reconstruct raw data, calling it an "aggregate" does not reduce protection obligations in the design.

### 5.2. Distinguishing three commonly confused timestamps

```text
Event occurred:             observedAt
System received event:      ingestedAt
Worker reprocessed event:   reprocessedAt
```

`reprocessedAt` is useful for operations, but is usually not the anchor to restart content expiration. For overly late events, the system may retain only an appropriate trace or exclude them from online processing per policy.

## 6. Enforcing validity checks on the read path

Data-store TTLs or background jobs may delete on schedules with lag. Therefore, the decision path must verify expiration itself.

Illustrative example query:

```sql
SELECT signal_id, signal_type, reason_code,
       observed_at, valid_until, detector_version
FROM fraud_signal
WHERE tenant_id = :tenantId
  AND account_id = :accountId
  AND observed_at <= :decisionTime
  AND valid_until > :decisionTime
  AND risk_use_disabled = FALSE;
```

`decisionTime` is server-determined. A separate investigation hold status does not cause this query to bypass validity conditions.

If the application reads from a cache, the cache must also check `validUntil`. An item not yet evicted from cache is not necessarily still valid.

At the final step of recovery, recheck assessment freshness alongside the account, purpose, and security configuration version. A user completing evidence after a delay may need a fresh assessment; never reuse the case-opening result indefinitely.

When no valid signal is found, distinguish:

- No observation inside the requested window.
- Observation has expired.
- Data source never provided this signal type.
- Signal service is failing or data is delayed.
- An explicit decision already came from another source.

Those situations do not all mean "low risk". Policy selects additional evidence or the appropriate path instead of turning missing data into proof of ownership.

## 7. Java example representing both lifetimes

The class below only illustrates the difference between usability validity and storage retention. It does not handle hold approvals, authorization, or actual data deletion.

```java
import java.time.Instant;
import java.util.Objects;

public final class SignalLifetime {
    private final Instant observedAt;
    private final Instant validUntil;
    private final Instant retainUntil;

    public SignalLifetime(
            Instant observedAt,
            Instant validUntil,
            Instant retainUntil) {

        this.observedAt = Objects.requireNonNull(
                observedAt, "observedAt");
        this.validUntil = Objects.requireNonNull(
                validUntil, "validUntil");
        this.retainUntil = Objects.requireNonNull(
                retainUntil, "retainUntil");

        if (!validUntil.isAfter(observedAt)) {
            throw new IllegalArgumentException(
                    "validUntil must be after observedAt");
        }
        if (retainUntil.isBefore(validUntil)) {
            throw new IllegalArgumentException(
                    "retainUntil must not precede validUntil");
        }
    }

    public boolean isUsableAt(Instant now) {
        Objects.requireNonNull(now, "now");
        return !now.isBefore(observedAt)
                && now.isBefore(validUntil);
    }

    public boolean isRetentionDueAt(Instant now) {
        Objects.requireNonNull(now, "now");
        return !now.isBefore(retainUntil);
    }
}
```

The class adopts a half-open validity convention `[observedAt, validUntil)`: right at `validUntil`, the signal is already expired. Right at `retainUntil`, the record is due for retention handling.

The constraint `validUntil <= retainUntil` fits this illustrative record type. A system with source data and derived records in separate stores needs separate models per object; never infer that raw data must live as long as every feature built from it.

Time should be passed from an appropriate server source, such as a `Clock` managed at the calling layer. The decision path uses the same instant within a single evaluation to avoid boundary conditions being evaluated against inconsistent timestamps.

The result of `isUsableAt` speaks only to time. To use the signal, still check source, account scope, access permissions, quality, and other invalidation conditions.

## 8. Deletion is a stateful process

Setting `retainUntil` only describes the deadline; it does not prove data has been deleted.

A lifecycle may include:

```mermaid
flowchart TD
    A[Used for decisions] --> B[Validity expired, retained for history if needed]
    B --> C{Retention due and no hold exception?}
    C -->|Yes| D[PURGE_PENDING]
    C -->|Valid hold exists| H[HELD_RESTRICTED]
    H --> I[End or narrow hold]
    I --> D
    D --> E[Delete from active stores and in-scope derived data]
    E --> F[Track backups and remaining copies]
    F --> G[Complete per defined scope]
```

Even if the deletion job is failing, expired signals remain blocked on the decision path. Deletion failures are never a reason to extend data usability.

### 8.1. Batch deletion jobs

A deletion worker can execute this process:

```text
1. Select a batch of records due for deletion.
2. Check tenant scope, data category, and active hold exceptions.
3. Confirm version to avoid acting on stale deletion decisions.
4. Create a deletion job with a stable identifier.
5. Delete in source store and emit events to relevant targets.
6. Collect acknowledgments or errors from each target.
7. Safely retry incomplete targets.
8. Record minimal results and remaining pending obligations.
```

Checking holds and executing deletion require proper synchronization. If a hold is approved concurrently with the deletion worker, the system must have clear ordering and outcomes rather than assuming both succeeded.

Deletion jobs should be idempotent: re-running must not corrupt other data or fail merely because a record is already absent. Each target must still distinguish "deleted," "already absent," "pending," and "failed".

Never delete the entire account or credentials when the target is merely an expired signal record. Deletion scope must bind to the exact entity and data category.

## 9. Tracking all stores containing data

A record can exist in multiple places. Deleting a row in the primary database addresses only part of the scope.

| Data store | Risk if missed | Mechanism to define |
| --- | --- | --- |
| Primary database and read replicas | Services still read stale data | Replication handling, read permissions, and deletion confirmation |
| Cache | Expired entries still used or displayed | Check validity on read and invalidate per policy |
| Search index | Deleted data remains searchable | Reference-based deletion jobs and target confirmation |
| Feature store | Old features continue influencing evaluations | Feature lifecycle, provenance, and revocation mechanism |
| Queues and dead-letter queues | Old events reprocessed as new data | Preserve original deadlines, limit retention, and check on consume |
| Analytics stores or exports | Copies exist outside primary deletion schedule | Target inventory, owners, and separate policy |
| Operational logs | Payloads copied during error reporting | Log reference IDs, never raw sensitive data |
| Backups and cold storage | Restores bring deleted data back | Backup lifecycle and filtering before returning to service |
| Other processors | Unaware whether data was deleted | Lifecycle contracts, deletion requests, and confirmation status |

Each downstream target receiving data should also receive necessary lifecycle metadata. Moving a record to cold storage must not reset its retention deadline. A consumer picking an event back up from a dead-letter queue must also check data age before generating a signal.

### 9.1. Backups and restores

An immutable backup may not support selective per-record deletion. The design must describe that case explicitly:

1. Backups have an approved finite lifetime.
2. Access is restricted and not used as a daily investigation store.
3. Deletion requests or restore-suppression records are managed under a separate policy.
4. During restore, the system reapplies expiration timestamps and deletion requests before serving traffic.
5. Restored data must not automatically re-enter training or analytics pipelines.
6. Reporting status reflects backups still awaiting lifecycle expiration if that is the reality.

A receipt can state `ONLINE_PURGED_BACKUP_PENDING` instead of claiming all data has vanished. Completion time depends on the defined scope and actual confirmation from targets.

Logical deletion must also be distinguished from removal from physical storage media. Data-store mechanics, compaction schedules, and encryption models must be examined in the concrete architecture; never assume a DELETE statement made every byte unrecoverable.

### 9.2. Encryption and key destruction

In an appropriate architecture, destroying a key dedicated to a dataset can help render data undecryptable. This is only meaningful if key copies, wrapped keys, key caches, and readable data copies are also within control scope.

You cannot destroy a tenant-wide shared key to delete a single record without impacting other data. "Encrypted" and "deleted" are two distinct states.

### 9.3. Data used for models

A training dataset or feature fed into a model requires a separately defined purpose, provenance, and lifecycle. Do not default to exporting raw records to training as a way to retain data indefinitely.

If data was used in a model, evaluate how related requests are handled across both datasets and derived artifacts according to model characteristics. Deleting a row from the source store does not by itself prove the model removed all influence of that row.

## 10. Controlled evidence holds

A specific incident may require holding part of the data longer than the normal schedule. Retention holds should be managed objects, such as:

```text
EvidenceHold
  holdId
  caseReference
  purpose
  scopedRecordReferences
  approvedBy
  approvedAt
  reviewAt
  plannedEndAt
  accessPolicy
  state
```

Designs must enforce these bounds:

- Hold only relevant and necessary datasets.
- Have an approver and specific purpose.
- Have a review schedule and termination mechanism.
- Have access permissions separate from the online decision service.
- Never extend a signal's `validUntil` just because the record is held.
- When narrowing or ending a hold, recompute remaining deletion obligations.

An "under investigation" label is insufficient to retain all data for all users forever. If an extension is needed, it requires justification and a fresh authorized decision.

Cases involving legal holds or deletion requests are handled per applicable scope and procedures for the service. Data deletion workers must not unilaterally decide how to resolve an unapproved conflict.

### 10.1. Preserving explainability without copying all data

A minimal decision trail can record:

```text
decisionId
recoveryCaseReference
purpose
outcome
decidedAt
policyVersion
detectorVersions
reasonCodes
acceptedEvidenceCategories
signalReferences
decisionSnapshot
```

`decisionSnapshot` contains only minimal values permitted to be retained to explain the outcome. Never stuff full IPs, requests, tokens, or verification documents back into an uncontrolled JSON field.

After raw data is deleted, the system can explain that the decision rested on the signal types and values stored in the snapshot. It may no longer be able to replay the exact full computation from original raw inputs. That is a limit that must be acknowledged when designing investigation capabilities.

A hash value can support integrity checks while data remains available for comparison; it does not by itself restore deleted evidence or prove the original source was trustworthy.

## 11. Do not let signal deletion wipe out required security state

The fraud signal store differs from the authentication-control state store.

For example, the system may need to manage separately:

- Consumed state of a recovery token.
- Attempt-limit counters for a challenge.
- Revocation state of a session or refresh token.
- Removed or replaced credentials.
- Current security version of an account.

Those objects follow lifecycles dictated by their respective security mechanisms. Deleting an expired analytics record must never re-enable a consumed token or reset anti-brute-force counters to a fresh state.

Conversely, do not keep all anti-fraud logs solely because a small revocation state is needed. Design minimal control stores with their own purpose, duration, and permissions.

Authenticate and authorize deletion requests that affect accounts. Outsiders must not be able to send a recovery request that causes the system to delete anti-abuse evidence for a victim.

## 12. Example lifecycle of a signal in a recovery case

Lan requests to replace TOTP after losing her phone. The system observes a new network source, multiple incorrect code entries, and creates a risk assessment for the case.

A hypothetical lifecycle:

| Time or event | Action |
| --- | --- |
| At observation | Record minimal data, time source, policy version, and expiration timestamps |
| At initial decision | Use only still-valid signals alongside appropriate verification evidence |
| When Lan returns after a wait | Check freshness; generate a new assessment if the prior result is no longer usable |
| When raw network data expires | Delete on schedule unless under an approved hold exception |
| When normalized signal expires | Delete from store and handle in-scope derived records |
| During decision-trail retention | Only authorized personnel view minimal trail to explain history |
| When backups reach end of life | Fulfill the obligation portion tied to those copies |
| When decision history expires | Delete or handle under its separately defined schedule |

If a search index fails during deletion, the system records the pending job and retries. It still never uses expired signals to decide Lan's new requests.

If an incident requiring an evidence hold is detected, only the data in exception scope moves to restricted mode. The hold decision is recorded; holding data grants no one extra permission to replace MFA.

If restoring from an old backup, the process must strip expired or deletion-requested data before bringing the store back online. It does not restart the 14-day clock simply because data was just restored.

## 13. Observing policy enforcement

A retention schedule is only meaningful if the system can execute it and detect drift.

Metrics can include:

- Count of due but undeleted records per target.
- Age of the oldest deletion job and deletion lag past deadline.
- Rate of failed, retried, or unconfirmed jobs.
- Count of read-path rejections of expired signals.
- Count of evidence holds past their review date.
- Count of datasets without an owner or retention schedule.
- Count of restored copies without deletion policies reapplied.
- Volume of sensitive data by retention tier and purpose.

Deletion job logs need only enough detail to track scope, policy, timing, and outcome. If deletion logs reproduce the entire deleted payload, the deletion job itself creates an unintended new copy.

Receipts, tombstones, and restore-suppression identifiers may also remain linkable. They need their own purpose, access controls, and retention schedule; they must not exist indefinitely by default.

NIST SP 800-92 treats log management as organizing both infrastructure and operational processes across an enterprise. For recovery systems, this suggests coordinating detector owners, authentication services, data stores, and incident response teams to enforce the chosen lifecycle. [NIST SP 800-92: Guide to Computer Security Log Management](https://csrc.nist.gov/pubs/sp/800/92/final).

## 14. Principles to uphold

1. A stored signal does not equal a still-valid signal.
2. Each data category needs its own purpose, owner, and schedule.
3. Never store authentication secrets in general signal stores.
4. Retries, replays, store migrations, and restores do not restart expiration clocks.
5. Read paths must block expired data even while physical deletion is pending.
6. Deletion must track in-scope copies and derived data.
7. Evidence holds have scope, separate permissions, and review schedules.
8. Missing or expired data is not evidence of a legitimate user.
9. Deleting analytics history must not weaken authentication-control state.
10. Completion reports must reflect targets actually processed and portions still pending.

A sound retention mechanism preserves enough context for detection and investigation while preventing stale data from lingering or continuing to influence recovery privileges beyond its defined purpose.
