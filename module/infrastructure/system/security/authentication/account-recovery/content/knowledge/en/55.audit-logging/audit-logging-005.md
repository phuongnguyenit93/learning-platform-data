# Audit event retention — Retaining audit events in account recovery

An account takeover incident is often discovered only after the recovery flow has ended. By that time, tokens may have expired, recovery sessions may have been deleted, and short-lived operational data may be gone. Audit events help determine who performed which action, how the system accepted evidence, and what changes were applied to the account.

**Audit event retention is the policy and mechanism for keeping audit events long enough, sufficiently intact, and retrievable when needed, and then disposing of data when there is no longer a retention basis.** Simply setting a TTL on a table solves only a small part of this problem.

This lesson focuses on account recovery when users lose their password, MFA, passkey, or authenticator device. The models and durations below are illustrative designs; actual retention periods must derive from policies defined by the organization for the data type and applicable scope.

## 1. What questions does retention serve?

A useful audit trail must support reconstructing events such as:

- At what time was the recovery request received?
- Which verification method did the system select and why?
- Was evidence accepted, rejected, or sent for manual handling?
- Which support agent approved an exception and under what authority?
- How did the password, MFA, passkey, or recovery contact information change?
- Was session revocation merely requested or actually completed?
- Was a security alert generated and routed to which delivery channel?

If only the line "recovery succeeded" is kept, investigators struggle to know which verification step was abused. If every request and response is kept verbatim, the audit store can become a concentration point for tokens, OTPs, and sensitive identifying data.

Retention design must balance three goals:

| Goal | What must be ensured |
| --- | --- |
| Accountability | Sufficient sequence of events to explain decisions and account changes |
| Integrity and availability | Events are protected, readable, and retrievable throughout the retention period |
| Data minimization | Do not collect or retain unnecessary content for extended periods |

NIST AU-11 describes retaining audit records for an organization-defined time period, consistent with records policies, investigative needs, and applicable requirements. A universal number of days for all recovery systems cannot be inferred from this control name alone. [NIST SP 800-53: AU-11](https://csrc.nist.gov/CSRC/media/Projects/risk-management/800-53%20Downloads/800-53r5/SP_800-53_v5_1-derived-OSCAL.pdf)

## 2. Do not share the same lifecycle for all recovery data

Audit events differ from artifacts that grant authority to perform recovery.

| Data category | Role | Lifecycle consideration |
| --- | --- | --- |
| Token or challenge | Permits verifying a request for a short period | Expires and is single-use per authentication policy |
| Recovery session | Limits privileges during the recovery process | May be revoked before natural expiration |
| Audit event | Records an event or decision that occurred | May need retention after challenges and sessions disappear |
| Identity verification dossier | Provides evidence for the verification workflow | Sensitive content has its own policy |
| Token/session revocation marker | Maintains an active denial decision | Must not lose effect merely because audit retention expired |
| Debug logs and traces | Supports technical diagnostics | Not the canonical audit record by default |

Deleting expired challenges must not cascade-delete the audit record of a completed MFA replacement. Conversely, retaining audit records must not extend token lifetimes or revive an old recovery session.

If the system reads the audit table to decide which tokens are revoked, data boundaries need review. Effective revocation status must be maintained as authentication state with its own lifecycle, rather than depending on whether the audit store still retains history.

Similarly, an `evidence_ref` in audit does not force document dossiers to be kept as long as audit. Outcomes, workflow types, and minimal processing trails can be retained after evidence contents have been disposed of under their own policy.

## 3. Building a policy matrix before configuring TTLs

The policy unit may be event type, tenant, deployment scope, or dossier category. Avoid applying an unjustified default across all logs.

A design matrix:

| Event group | Retention purpose | Data to restrict | Policy owner |
| --- | --- | --- | --- |
| Recovery intake and rejection | Investigate account enumeration, spam, abuse | IP, contact address, client-submitted content | Security and product owner |
| Challenge verification results | Explain accept/reject decisions | OTP, token, and raw evidence | Security and verification flow owner |
| Password/MFA/passkey changes | Reconstruct sensitive modifications | Credential secrets, private keys | Authentication system owner |
| Manual support approvals | Account for exceptions | Identity documents and free-form notes | Support operations and data governance |
| Session revocation | Reconcile post-recovery protective actions | Session bearers and access tokens | Session system owner |
| Audit reads, exports, and deletions | Monitor usage of the evidence store | Exported event contents | Audit platform owner |

Each policy should specify:

1. Purpose and data scope.
2. Anchor timestamp starting the retention clock.
3. Fast-query (hot) duration.
4. Total retention duration and extension cases.
5. Target time to complete disposal after becoming eligible for deletion.
6. Hold rules for investigations or special preservation requirements.
7. Stores and replicas subject to the same decision.
8. Roles permitted to modify policy, approve holds, and release holds.

Legal, contractual, and organizational constraints must be defined for the exact scope; a scheduler must not infer obligations from event names.

## 4. Example of a versioned policy

The configuration below only illustrates field meanings. The numbers 30 days, 180 days, and 24 hours are not general compliance recommendations.

```yaml
policyId: account-recovery-audit
version: 3

scope:
  eventClass: RECOVERY_SECURITY_EVENT

retention:
  anchor: RECORDED_AT
  hotSearchDays: 30
  totalRetentionDays: 180
  deletionCompletionTargetHours: 24

preservation:
  blockDeletionWhileHoldPending: true
  blockDeletionWhileHoldActive: true

data:
  rawRecoveryTokenAllowed: false
  rawOtpAllowed: false
  rawSessionBearerAllowed: false
  identityDocumentContentAllowed: false

owner: SECURITY_OPERATIONS
```

In the example:

```text
recorded_at            = timestamp when the event was durably recorded
hot_until              = recorded_at + 30 days
base_retain_until      = recorded_at + 180 days
earliest_delete_at     = latest milestone required by finite constraints
```

Total retention is 180 days, which already includes 30 days in fast-query storage. Do not add them to 210 days unless policy specifies doing so.

At `hot_until`, data may leave the hot index while remaining retrievable from an appropriate archive store. At `earliest_delete_at`, data becomes eligible for deletion, subject to hold checks and other dependencies.

The 24-hour deletion completion target is an operational target set in the example. It does not permit delaying when a different mandatory deadline applies.

Policy versions help explain why an event has a specific retention milestone. When a policy changes, determine its scope for existing data, record the decision, and execute a controlled change; do not let a deployment automatically recalculate and purge all history under a new default.

## 5. Keeping events concise yet context-complete

Example of an audit event for MFA replacement:

```json
{
  "event_id": "evt-7f36a2",
  "schema_version": 2,
  "event_type": "recovery.mfa.replaced",
  "occurred_at": "2026-11-24T08:20:01Z",
  "recorded_at": "2026-11-24T08:20:02Z",
  "tenant_ref": "tenant-17",
  "subject_ref": "subject-82",
  "actor": {
    "type": "USER",
    "ref": "actor-82"
  },
  "recovery_flow_ref": "flow-519",
  "verification_method": "RECOVERY_CODE",
  "decision": "ALLOWED",
  "reason_code": "RECOVERY_POLICY_SATISFIED",
  "credential_change_ref": "change-90",
  "policy_ref": "recovery-policy-v8",
  "retention_policy_ref": "account-recovery-audit-v3"
}
```

The values above are simulated identifiers, not real user data.

Distinguish the two timestamps:

- `occurred_at`: when the business event happened according to the identified source.
- `recorded_at`: when the pipeline durably recorded the event.

If only a session revocation request occurred, record an event indicating "requested". Record "completed" only upon the corresponding result. Retaining an inaccurate assertion for a long time does not produce accurate evidence.

Retention execution metadata such as holds, storage locations, and deletion status can live in a separate catalog. Original event content is protected from modification; changes to retention decisions have their own history rather than silently rewriting the event.

OWASP recommends avoiding directly logging authentication secrets and unnecessary sensitive data, while protecting logs from unauthorized reading, modification, or deletion. Long retention does not fix the mistake of having put tokens or documents into logs. [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html)

## 6. Choosing the anchor timestamp and handling late-arriving events

An event occurring on day D0 that reaches the collector on day D5 could be deleted immediately if the system applies a short retention window from `occurred_at` without accounting for latency.

In the illustrative model, `recorded_at` is used as the retention anchor to guarantee the retention duration from initial ingestion. This is a design choice, not a mandatory anchor for every record type.

Rules must specify:

- Which source is permitted to set each timestamp.
- How clock skew or timestamps far in the future are handled.
- Whether late-arriving events are retained, quarantined, or processed by a defined workflow.
- How replayed messages preserve original identity and initial recording timestamp.
- How ordering within the same recovery flow is reconciled.

Do not trust browser-submitted timestamps to calculate audit deletion dates. An attacker could declare a timestamp far in the past or far in the future.

Queue redelivery of the same event must not reset `recorded_at`, extending retention forever. The pipeline must recognize an existing event. If there is a new event regarding replay or data recovery, record that event separately for its own purpose.

Use absolute timestamps and consistent time conventions. Processing order may also require sequence numbers or business versions; a timestamp alone does not prove full causal order.

## 7. Lifecycle from hot storage to final disposal

The lifecycle can be illustrated as follows:

```mermaid
flowchart TD
    A[Event recorded] --> B[Fast-query store]
    B --> C[Confirmed long-term archive]
    C --> D{Deletion review milestone reached?}
    D -->|No| C
    D -->|Yes| E{Any hold or dependency?}
    E -->|Yes| F[Retain per managed decision]
    F --> E
    E -->|No| G[Create scoped deletion job]
    G --> H[Process replicas in scope]
    H --> I{Result confirmed?}
    I -->|No| J[Track remaining items]
    J --> H
    I -->|Yes| K[Record completion per policy]
```

Moving to archive is a storage-tier transition, not final disposal. Before dropping the copy in hot storage, the system must verify that the archive copy has been durably written and is readable.

An archive receipt can contain:

```text
archive_batch_id
tenant and time scope
event count
schema and format
object identifier and version
protected checksum or manifest
retention milestone
catalog location and decryption key metadata
```

Do not merely check "upload API returned success" and drop the source. There must be a way to verify completeness and retrievability according to the store's characteristics.

An unindexed archive can still be suitable if retrieval latency meets defined needs. A file that exists without knowing where it is, without decryption keys, or without a format reader does not fulfill the retention purpose.

## 8. Protecting integrity throughout the retention period

Retention must protect both the content and the information needed to interpret that content.

Protective layers can include:

- Separating permissions for writing events, reading for investigation, and deleting per retention.
- Restricting administrative privileges capable of altering both logs and log policies.
- Appropriate manifests, checksums, signatures, or tamper-detection mechanisms.
- Append-only stores or overwrite-resistant storage mechanisms as needed.
- Auditing reads, data exports, and retention configuration changes.
- Preserving schemas, reason code dictionaries, and version metadata needed for interpretation.

A hash stored in the same place with the same write permissions as the data is insufficient against an actor able to modify both. A signature also only helps verify what was signed; it does not prove the event describes the right person or actual action.

If hash chaining is used, design segment partitioning and anchor retention upfront. Deleting an expired segment should not render all remaining history unverifiable. Manifests of deleted segments also have their own policy; they may still contain data linkable to individuals.

Decryption keys must remain available as long as data must remain readable. Legacy signature verification info and key version history must be managed for their corresponding purposes. Do not confuse rotating keys with permission to destroy readability of all old archives.

## 9. Holds preserve evidence during investigations or special requests

A hold is a decision blocking deletion of a data scope—for example, audits of an account or recovery chain under investigation.

A hold management record should capture:

```text
hold_id
explicitly defined scope
reason and reference dossier
requester and authorized decision-maker
request timestamp
status: PENDING / ACTIVE / RELEASED / FAILED
applied stores and versions
review milestone
change history
```

A review milestone does not mean the hold expires automatically. Releasing a hold must be a valid decision with supporting basis and appropriate authorization.

### Distinguishing holds from standard retention periods

```text
If a blocking hold remains:
    not eligible for deletion
If no hold remains:
    re-evaluate active milestones and dependencies
```

Releasing a hold does not reset retention from scratch unless policy specifies it. Data may already be past its normal retention milestone; once the hold is released, the system evaluates deletion per current procedure.

As an example of a concrete mechanism, S3 Object Lock applies protection per object version. A legal hold has no automatic expiration date and is independent of the retention period; the end of one condition does not remove protection if the other remains active. Object versions must be managed properly. [Amazon S3: Object Lock](https://docs.aws.amazon.com/AmazonS3/latest/userguide/object-lock.html)

### Handling races between placing a hold and deletion

A scheduler reading "no hold" and then deleting minutes later creates a gap: a hold could be requested between those two steps.

The design needs a shared arbitration protocol between the hold-placing component and the deletion component:

1. Hold request is durably recorded in `PENDING` status and blocks new deletion jobs in scope.
2. Inventory already-authorized jobs and in-flight external operations.
3. Apply protection across relevant stores according to practical capabilities.
4. Confirm the scope is protected before reporting the hold as `ACTIVE`.

An already-executed external deletion cannot be undone merely by updating a database flag. If data is already lost or an in-flight job cannot be stopped, record the actual result; do not report the hold as fully protective.

Setting a hold in a central catalog also does not automatically protect prior exports or backups in other systems. Hold scope must follow the data map.

## 10. Deletion is a stateful multi-store workflow

Examples of places that may hold the same event:

```text
audit database
search index
object archive and versions
replicas
analytics system
investigation exports
caches
snapshots and backups
```

Deleting from a search index does not prove the archive copy was processed. Conversely, deleting an archive object does not make an export inside an analytics tool vanish on its own.

An illustrative workflow:

```text
1. Identify the cohort or event set via the catalog.
2. Lock the policy version and data scope.
3. Check retention milestones, holds, and dependencies.
4. Authorize execution under the defined arbitration protocol.
5. Build a deletion manifest with specific resource identifiers.
6. Dispatch jobs to each store.
7. Record per-store and partial outcomes.
8. Reconcile remaining items.
9. Record completion only for the confirmed scope.
```

Jobs must be idempotent. If a response is lost after a deletion call, subsequent runs verify whether the exact resource version still exists and continue with unfinished parts.

Do not use an old path name to delete a new object that replaced it. The manifest needs sufficient version identifiers or store-appropriate preconditions.

If using time-based partitions, drop an entire partition only when all data inside is eligible. A partition holding multiple tenants, multiple retention periods, or an individual hold cannot be dropped simply because the month label is old. Data may need to be organized or retained scopes separated via a prior protected workflow.

A "delete succeeded" response must also be interpreted per store contract. In a versioned store, an operation may only create a delete marker; underlying version state must be checked if the goal is disposing of that actual data.

## 11. Protecting personal data while preserving accountability

The audit store should not hold all data the application ever processed.

Design options to consider:

| Data | Consideration |
| --- | --- |
| Recovery tokens, OTPs, session bearers | Do not put credential-granting values into audit |
| Document images and biometric data | Separate into an evidence store with its own policy if required by workflow |
| Email address / phone number | Use references or minimized forms appropriate to purpose |
| IP and device information | Define necessity, granularity, and separate retention period |
| Support agent notes | Constrain fields and avoid free-form text containing secrets |
| Approver identity | Retain links needed for accountability under managed access controls |

Hashing emails does not automatically anonymize data; the value space can be guessed and correlated. Pseudonyms can also be re-linked to individuals via mapping tables or other data.

If a group of fields has a shorter retention period than the core event, separate them into an independently protected data zone by design. Do not rely on mutating locked immutable objects without verifying feasibility.

When handling personal data processing requests, cross-check applicable policies and legal bases, including valid evidence preservation requirements. Operators neither wipe all audit records via an "erase account" button nor keep data indefinitely simply because it is labeled audit.

Deleting encryption keys can be part of data disposal design, provided key copies, plaintext, caches, and data sharing keys are accounted for. Destroying a shared key could wipe events still under retention obligations. Do not treat crypto-erasure as an automatic substitute for data inventory.

## 12. Backups, exports, and data restoration

Policies must cover backups and extracted data, not just the primary audit store. OWASP notes that log lifecycle must account for copies, exports, and backups under applicable retention requirements. [OWASP: Disposal of logs](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html#disposal-of-logs)

If a backup system does not support per-event deletion, define lifecycle management, access restrictions, and post-restore handling within an organization-approved design. Do not claim "all copies deleted" when data is known to remain in backups.

A restore workflow can include:

1. Restore into an isolated environment.
2. Load policy state, holds, and required data disposal decisions from defined sources.
3. Reconcile timestamps and jobs completed after the backup point.
4. Re-apply any required disposal before opening access for normal use.
5. Record an audit trail of the restore and reconciliation outcome.

If an old backup restores an already-disposed audit record, do not reset retention from the restore date and keep it for another full term. Use appropriate identity and policy history.

Tracking maps or ledgers used to re-apply deletion decisions are themselves data requiring protection and a lifecycle. Avoid creating a permanent ledger containing all the content the system just deleted.

For the recovery application, restoring audit archives must remain separate from reactivating tokens, sessions, or credentials. Audit is historical evidence, not a source granting sign-in again.

## 13. Operational reliability and capacity control

An attacker can generate vast numbers of failed recovery requests to inflate audit event counts. If the audit store fills up, the system risks both losing evidence and impacting the primary processing path.

Measures must be decided by architecture:

- Mitigate abuse at recovery intake.
- Apply per-tenant or per-source resource limits per policy.
- Maintain headroom and alert before saturation.
- Provide durable writes or protected spooling when destinations are temporarily unavailable.
- Explicitly choose behavior for sensitive actions when durable audit writes fail.
- Do not silently sample or drop critical events just to shed load.
- Bound retries and separate transient errors from policy, hold, or access errors.

Do not adopt a blanket rule blocking every request just because the collector slows down without assessing denial-of-service risk. For operations replacing MFA or recovery methods, permissible boundaries when audit is unavailable must be clearly defined and monitored.

Long-term storage also requires maintaining readability: legacy schemas, encodings, decompression tools, catalogs, and retrieval permissions. Format migrations must preserve provenance and reconcilability; do not turn migration into an untraceable history rewrite.

## 14. Monitoring retention by actual outcomes

Operational signals should distinguish data that must still be kept from data past due and not yet processed:

| Signal | Meaning |
| --- | --- |
| Recorded events vs. events present in canonical store | Detect gaps or latency in pipeline |
| Data volume/age in hot store | Monitor tiering transitions |
| Archives missing complete receipts | Data not yet eligible to drop source copy |
| Objects past due with no hold | Processing backlog needing attention |
| Lag past effective deletion milestone | Attainment of disposal targets |
| Holds `PENDING` too long or incomplete scope | Risk of incomplete evidence preservation |
| Partially completed deletion jobs | Remaining replicas or stores with backlog |
| Archive retrieval attempts and decryption errors | Usability of data still within retention |
| Policy / admin permission changes | Activity that could affect the entire lifecycle |

The count of objects deleted in one run is insufficient to prove policy execution. It is necessary to know which scope was processed and which parts remain incomplete.

Disposal receipts can record job ID, policy version, time range, counts, and per-store results. Do not copy sensitive payloads into receipts, which would cause deletion workflows to merely move data into their own logs.

Audit access logs, hold histories, and deletion receipts each have their own policies. Recording administrative activity needs a bounded pipeline to avoid infinite self-logging loops.

## 15. Illustrative timeline

Suppose a passkey replacement event is recorded on day D0 under the example policy: 30 days hot storage, 180 days total retention.

| Time | Event | Outcome |
| --- | --- | --- |
| D0 | Event durably recorded | Identity, schema version, and policy version locked |
| D30 | Archive fully confirmed | Hot-query copy may be dropped per policy |
| D150 | Investigation hold requested | Hold `PENDING` blocks new deletion jobs in scope |
| Once sufficiently applied | Stores confirmed protected | Hold transitions to `ACTIVE` |
| D180 | Normal retention milestone reached | Retained because hold remains active |
| D220 | Hold validly released | Re-evaluate deletion eligibility; do not reset 180 days |
| Afterward | Stores processed and reconciled | Completion recorded for actual confirmed scope |

If an investigation export still exists, the export's progress must be reflected separately. Do not use database deletion results to conclude every location finished.

If the event is replayed on D225, the pipeline must recognize the prior identity and disposal decision by design. Do not recreate a new historical record with full sensitive data and restart retention from scratch.

## 16. Common mistakes

| Choice | Consequence | Design direction |
| --- | --- | --- |
| Keeping audits forever | Increases sensitive data, cost, and policy difficulty | Define clear purpose, duration, and disposal workflow |
| Deleting audits along with expired challenges | Loses trails before incidents are detected | Separate audit lifecycle from grant data |
| Using client timestamps to compute deletion dates | Risk of premature deletion or excessive retention | Use defined time sources and anchor milestones |
| Letting queue replay refresh `recorded_at` | Uncontrolled retention extension | Preserve identity and initial recording timestamp |
| Moving to archive and neglecting the catalog | Data exists but cannot be found or read | Maintain retrievability and interpretability |
| Treating a DB hold flag as protecting all copies | Copies outside the DB can still be deleted | Arbitrate and apply holds across the data map |
| Dropping whole partitions despite held records | Loses needed evidence | Verify full scope before group deletion |
| Deleting from search index and reporting fully deleted | Archives, exports, or backups still retain data | Track outcomes per store |
| Destroying a shared key to dispose of one event group | Wipes data still required to be retained | Design key domains and lifecycles upfront |
| Restoring a backup and immediately opening access | Previously disposed data can reappear | Isolate, reconcile, and re-apply required decisions |

Retention has value when audits remain complete, protected, and usable to explain recovery events while still within their permitted storage period. When data becomes eligible for disposal, the system must execute across the accurate scope and record actual outcomes, while separately preserving authentication states that remain in force.