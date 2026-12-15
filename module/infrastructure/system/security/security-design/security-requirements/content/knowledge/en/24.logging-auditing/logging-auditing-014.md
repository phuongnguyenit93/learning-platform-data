# Audit record retention — Audit record retention and expiration specification

## 1. Purpose and scope

Audit record retention consists of policies and mechanisms defining why audit records are kept, for how long, where they reside, who may use them, and when access or recoverability must terminate within committed scope.

"Retain logs for 90 days" is insufficient for implementation or acceptance. You must know from which milestone the 90 days start, which event types it covers, and whether it includes indexes, copies, backups, exports, and hold records.

In the **Logging and Auditing** chapter of the `SECURITY_SECURITY_DESIGN_SECURITY_REQUIREMENTS` module, this lesson turns information security goals and threat models into concrete, measurable, and verifiable retention requirements. Content connects data policies with authentication, query authorization, logging, storage architecture, and recovery.

The durations, schemas, and workflows below are **illustrative designs**, not universal durations applicable to every organization. Implementation teams must select policies aligned with their purpose, risks, and independently determined obligations.

## 2. Running scenario and threat model

A learning platform serves multiple organizations, where each organization is a `tenant`. The system logs authentication failures, privilege changes, export accesses, and audit-store administration.

Events pass through buffers, queues, collectors, hot stores, archives, search indexes, and backups. Investigators may export event subsets for internal cases.

The team must balance retaining sufficient evidence against preventing sensitive data from persisting without purpose or access controls.

| Risk ID | Situation | Consequence |
| --- | --- | --- |
| R-01 | Deleting too early, on wrong tier, or from wrong anchor | Evidence lost before required retention ends |
| R-02 | Infinite retention or implicit extension via copies and replays | Increases exposed data and unnecessary investigative scope |
| R-03 | Deleted from primary store while remaining in indexes, backups, exports | Expiration commitments violated in practice |
| R-04 | Data-privileged users alter policies or erase traces | Conceals actions and breaks integrity |
| R-05 | Investigative holds ignored, over-scoped, or kept too long | Evidence loss or retention beyond purpose |
| R-06 | Snapshot restores resurrect expired data into queryable state | Reappearance of stale data and old query permissions |
| R-07 | Clocks, timestamps, or late events handled wrongly | Premature deletion or improper extension |
| R-08 | Undetected expiration job failures, full stores, or lost ledgers | Incomplete deletion or logging degradation |
| R-09 | Events kept while deleting policies, roles, or keys needed for interpretation | Evidence becomes unreadable or unintelligible |

Long-retained records do not automatically become trustworthy evidence. Source quality, integrity, semantics, and interpretability still require protection.

## 3. Distinguishing commonly conflated concepts

| Concept | Core question | Example |
| --- | --- | --- |
| Retention | How long must or may data be kept per policy? | Retaining privilege-change events for a defined window |
| Queryability | How quickly can records be searched and read per commitment? | Older data requires hydration time from archive |
| Tiering | Which storage tier holds the data? | Moving from hot store to archive |
| Backup | Which copies exist for disaster recovery? | Scheduled audit-store snapshots |
| Hold | Which dataset has deletion suspended by authoritative decision? | Preserving events linked to an internal case |
| Logical deletion | Data no longer appears in routine query flows? | Marking expired status or removing docs from search indexes |
| End of recoverability | Do any copies or keys still permit restoring scoped data? | Snapshots holding expired data finish their lifecycle |
| RPO/RTO | Maximum acceptable data loss and recovery time? | Operational targets when stores fail |

14 days in hot storage plus 90 days total retention does not mean keeping 104 days. The first 14 days are part of the 90-day total window.

Backups are not automatically queryable audit stores. If objectives require answering queries within a set time, test query or archive-hydration paths rather than merely proving snapshots exist.

Deleting from indexes does not prove source data, old versions, and backups are no longer recoverable.

## 4. Defining policies by data class

### 4.1. Illustrative retention matrix

For normal flows without active holds, the platform selects:

| Class | Purpose | Base duration | Hot tier | Post-eligibility deletion behavior |
| --- | --- | --- | --- | --- |
| AUTH_FAILURE | Analyzing authentication failures | 30 days | First 7 days | Stop normal queries and delete active copies by deadline |
| PRIVILEGE_CHANGE | Investigating privilege changes | 90 days | First 14 days | Expire alongside required historical references |
| SENSITIVE_EXPORT_ACCESS | Tracing export accesses | 90 days | First 14 days | Expire across matching copy scope |
| OPERATIONAL_DIAGNOSTIC | Sanitized supplemental diagnostics | 7 days | Per design | Never use audit labels to keep debug logs indefinitely |
| RETENTION_EXECUTION_EVIDENCE | Proving lifecycle jobs and admin decisions | 180 days | Per query needs | Retain minimal metadata without retaining source payloads |

In the example, a "day" equals **24 hours**, measured in defined UTC. Never switch arbitrarily to calendar months or the querying user's local timezone.

Matrices require owners, versions, applicable tenant sets, purposes, data levels, and change-approval authorities. This is far more than a single table's TTL setting.

### 4.2. Sufficient evidence does not mean keeping all data

Passwords, tokens, cookies, auth contents, and unnecessary sensitive payloads must be stripped before entering audits. A short retention period does not make logging secrets acceptable.

Classify by content and purpose, not solely index name. Mixing debug and audit records in one object can keep diagnostics longer than intended.

Aggregates or pseudonymous references also need dedicated classes and purposes. Deleting raw events does not automatically make derived data anonymous.

### 4.3. Do not let clients choose retention periods

Tenants or clients may send suggested event types, yet trusted sources must assign `retention_class` and `policy_version` per contract.

Never let senders pick ultra-short durations to erase traces, infinite classes to fill stores, or self-apply hold flags. Configuration requests must go through administrative permissions and defined workflows.

## 5. Anchors, late-arriving data, and versions

### 5.1. Selecting an authoritative anchor

The illustrative design uses `first_accepted_at`: when an authoritative collector first accepted the event into the system's audit pipeline.

```text
base_expires_at = first_accepted_at + duration(retention_class, policy_version)
```

This anchor differs from `occurred_at`, which is the source-recorded occurrence time. Systems must disclose that choice so they do not promise an event-time history window while actually expiring by ingestion time.

Other systems may select different anchors, provided provenance, trust levels, and anomaly handling are clear. Never use unverified client timestamps to drive deletion.

### 5.2. Replays and copies must not reset the clock

Retransmitting the same event preserves `event_id` and original `first_accepted_at`. Tier transitions, reindexing, restores, or copies must never restart retention timers.

Sources and collectors need duplicate-identification mechanisms and proper provenance. Never trust an "original timestamp" header sent by arbitrary clients.

Imported historical data or migrations from other systems need approved migration rules: which timestamps are trusted, which policies apply, and how indeterminate records are handled. Never automatically grant a fresh full window to all legacy data.

### 5.3. Anomalous timestamps

Late events, future timestamps, or skewed clocks must be detected. If classification info is insufficient, hold in restricted scope and handle under deadline-bound rules rather than guessing anchors to delete or retain forever.

Choosing `first_accepted_at` also does not eliminate managing collector clocks. Time accuracy and failure responses must appear in specifications.

### 5.4. When policies change

For example, reducing `PRIVILEGE_CHANGE` from 90 to 60 days requires explicit decisions on:

- Applying only to new events or existing data as well.
- Which data is under holds or storage locks preventing shortening.
- Deadlines for processing newly eligible sets.
- Approval authority, impact review, and rollout evidence.

Extending retention is also a change in data-storage purpose and scope needing review, not an arbitrary operational tweak to stop records from expiring.

Every expiration recalculation must keep `policy_version` and decision provenance. Never silently overwrite so investigators cannot explain why two identical-type records expired differently.

## 6. Lifecycle model and data records

### 6.1. Illustrative metadata schema

```json
{
  "record_ref": "audit_83f1",
  "event_id": "evt_42a7",
  "tenant_ref": "ten_opaque_a",
  "retention_class": "PRIVILEGE_CHANGE",
  "policy_version": "retention_v3",
  "first_accepted_at": "2026-11-27T09:00:00Z",
  "base_expires_at": "2027-02-25T09:00:00Z",
  "storage_manifest_ref": "manifest_64d2",
  "dependency_manifest_ref": "dependencies_90c1",
  "hold_state": "NONE",
  "lifecycle_state": "RETAINED",
  "control_revision": "51"
}
```

In this example, `base_expires_at` is computed as 90 times 24 hours from `first_accepted_at`. Metadata values alone do not prove all copies applied the right policy.

### 6.2. States must have unambiguous semantics

```mermaid
stateDiagram-v2
    [*] --> RETAINED
    RETAINED --> ELIGIBLE: Base retention ends
    ELIGIBLE --> HELD: Authoritative hold applied
    HELD --> ELIGIBLE: Released and re-evaluated
    ELIGIBLE --> DELETE_AUTHORIZED: Eligible and concurrency-checked
    DELETE_AUTHORIZED --> ACTIVE_COPIES_REMOVED: Active copy scope confirmed
    ACTIVE_COPIES_REMOVED --> RESIDUAL_COPIES_PENDING: Recovery copies remain per policy
    RESIDUAL_COPIES_PENDING --> DISPOSITION_COMPLETED: Sufficient evidence scope ended
```

This diagram simplifies the normal path. Holds may also be placed prior to expiration; hold states should be managed separately from tier and deletion execution states.

Errors or indeterminate outcomes must be represented explicitly in implementations. Never force a timed-out delete call into `DISPOSITION_COMPLETED`.

### 6.3. Expiration does not mean instant same-second deletion

In the example, once eligible and unheld, active copies must stop appearing in routine queries and finish deletion within **24 hours**.

This deadline applies to listed scopes such as active stores, query replicas, indexes, and caches. Backups follow a separate lifecycle described below.

If queryability is required across the full retention period, ensure data is not prematurely purged by tiering, compaction, or storage configs.

## 7. Mapping copies that must be managed

### 7.1. Beyond the primary store

| Location | Points to control |
| --- | --- |
| Buffers and queues | Sanitized data, max age, retries, and overload |
| Hot stores and archives | Expiry, read rights, tiering, and mixed-class objects |
| Replicas and failover regions | Expiration sync, lag, and access rights |
| Search indexes | Expired events no longer appear in results or caches |
| Object versions and storage trash | Old versions, delete markers, and restore windows |
| Backups, snapshots | Copy lifetimes, derived copies, and restore conditions |
| Quarantined messages | Must not become forgotten audit stores |
| Export files and investigation tools | Owners, scope, expiry, recipient permissions |
| Copies in integrated systems | Lifecycle contracts and evidence within control scope |

If data was exported beyond manageable boundaries, never claim deletion there simply because the primary was deleted. Define responsibilities, verification scope, and conclusion limits.

### 7.2. Partitioning aligned with expiry and holds

Mixing multiple tenants, classes, and expiration dates into one object hinders timely deletion. Deleting the whole object drops some data early; retaining until the latest date keeps other data too long.

Designs should choose storage units and partitions supporting policy compliance—such as grouping by scope, class, and expiration buckets. Measure this architectural choice against real load and object sizes.

Holding a few records must not turn into infinite holds for the entire store. If storage granularity forces broader retention, document the excess held, review it, and dispose within bounded time.

### 7.3. Reference data must stay interpretable

Privilege-change events may reference `role_version`, `policy_version`, or manifests. Retention schedules must preserve interpretability while related events remain needed.

Never retain all reference tables forever by default. Group dependencies with expiration rules and evidence confirming no retained or held records still depend on them.

Fingerprints do not replace definition contents. Decryption keys needed for reading archives and relevant verification materials also have dedicated lifecycles per defined permissions and purposes.

## 8. Investigative holds and races with deletion commands

### 8.1. A hold is a scoped decision

Here, a hold preserves data for investigations or defined internal purposes. Records require:

- `hold_ref` and referenced case file.
- Requester, authoritative decision-maker, and executing principal.
- Tenant scope, data classes, time range, and record selection criteria.
- Request time, protection-confirmed time, and uncovered portions.
- Purpose, owner, and review schedule.
- Release conditions and closure evidence.

Never log full case details or sensitive data lists into admin logs when references suffice.

### 8.2. Holds do not grant read permissions

Holds block deletion within confirmed scope. They do not grant requesters rights to read everything, reopen expired events to routine queries, or extend out-of-scope exports.

In the example, records past base retention under hold are accessible only via authorized investigative flows. Routine app queries continue enforcing expiration policies.

### 8.3. Do not equate "request received" with "hold active"

A queued hold request may not yet block a deletion job. Define states like `REQUESTED`, `ACTIVE`, `PARTIAL`, `RELEASED`, or `TOO_LATE` per contract.

Holds report `ACTIVE` only once the system confirms scoped data is protected before irreversible deletion steps. For already-deleted or unknown portions, surface limits rather than promising recovery by flipping a field.

### 8.4. Resolving races at the same coordination point

"Check hold then call delete" still leaves race windows if a hold arrives between steps.

Designs must coordinate hold decisions and delete authorizations through the same revisioned state source or equivalent. Once deletion authorization begins, arriving holds must await cancellation confirmation or receive `PARTIAL`/`TOO_LATE` rather than immediately reporting `ACTIVE`.

Deletion workers must check stale commands and active execution authority. If storage lacks required atomic conditions, design coordination mechanisms or explicit bounds rather than treating metadata DB transactions as global across object storage.

Storage-level automatic TTLs must also respect holds. An app job honoring holds cannot protect data if an independent storage lifecycle rule deletes blindly.

### 8.5. Release does not reset the clock

After release, re-evaluate `base_expires_at` and remaining active holds. If base retention passed and no holds remain, data enters expiration processing under the specified release deadline.

Never grant another 90 days from release by default. When a new retention purpose is needed, that is a separate policy decision with evidence.

In the example, holds are reviewed at least every **30 days**. Overdue reviews trigger alerts and handling—never auto-delete protected data simply because an owner has not replied, nor leave holds forgotten indefinitely.

## 9. Deleting active copies, backups, and ending recoverability

### 9.1. Distinct confirmation levels

| Confirmation level | Proves | Does not prove |
| --- | --- | --- |
| Hidden from queries | Users no longer see records via tested paths | Data deleted from source |
| Active copies deleted | Copies in active manifest processed and verified per contract | Zero snapshots or exports remain |
| Storage versions handled | Versions, trash, or recovery tiers handled per scope | All external copies expired |
| Recovery copies ended | No recoverable copies remain in verified manifest | Every physical sector overwritten by an unmeasured method |
| Decryption capability destroyed | Required decryption material handled per scope and conditions | No plaintext, key copies, or alternate access paths exist |

Status names must match evidence. One delete marker does not assert all object versions were deleted.

### 9.2. Backups have separate lifecycles that must not be hidden

For example, snapshots are retained up to **35 days from creation**, and snapshot copies inherit the original snapshot's expiry.

For an unheld record whose active copy deletion is confirmed at time T, snapshots holding that record may persist per lifecycle, yet recoverability within committed scope must end **no later than T + 35 days**, provided:

- No new snapshots include the record from active sources after confirmed deletion.
- Copies or replication never reset expiry.
- No recoverable copies or exports outside manifests were missed.
- Snapshot lifecycles and dependent recovery tiers process properly.

If active copies delete within 24 hours after base day 90, this example may still hold recoverable copies until day 126 from anchor. Never advertise that every copy vanishes on day 90.

This is a clearly disclosed residual-retention policy. If objectives require unrecoverability at an earlier date, alter architecture or backup durations to comply.

### 9.3. Immutable storage must be configured upfront

Time-locked tamper-resistant storage supports evidence protection. However, excessive lock periods or overly broad objects can block timely expiration and policy tightening.

Inspect storage capabilities for changing retention, holds, versions, and admin rights before selection. Never promise instant shortening of locks the storage platform forbids shortening.

Immutability during required retention and timely end-of-lifecycle deletion are twin requirements needing coordination.

### 9.4. Key destruction is not a universal delete button

If using cryptographic erasure, prove key scope, key copies, wrapped keys, backup copies, and all decryption paths.

A key shared across many records can destroy data still required or held. Conversely, destroying one key copy fails if another system holds usable copies or plaintext.

Key granularity must match retention and hold units. Never assume all encrypted data can be safely individually deleted by one operation.

## 10. Lifecycle execution, evidence, and admin permissions

### 10.1. Design-level workflow pattern

```text
for candidate in selectByAuthoritativeExpiry():
    decision = authorizeDisposition(
        candidate,
        currentPolicyRevision,
        currentHoldRevision,
        currentStorageManifestRevision
    )

    if decision is HELD or UNRESOLVED:
        retainWithinRestrictedAccess()
        recordBoundedStatusAndEscalateWhenRequired()
        continue

    result = executeOnlyAuthorizedDisposition(decision)
    receipts = verifyDeclaredCopyScopes(result)
    recordMinimalExecutionEvidence(decision, receipts)
```

`authorizeDisposition` must implement race-resolution contracts as in the hold section, not merely one metadata read. Past irreversible steps, new hold requests must handle actual outcomes.

Jobs require IDs, manifests, checkpoints, and idempotent reruns. Storage timeouts hold indeterminate status until verified rather than auto-marking completion.

### 10.2. Minimal deletion evidence

You may record:

```json
{
  "event_type": "RETENTION_EXECUTION_RECORDED",
  "run_ref": "run_4d72",
  "manifest_ref": "disposition_73a1",
  "policy_version": "retention_v3",
  "control_revision": "58",
  "scope_ref": "scope_tenant_a_class_privilege",
  "eligible_count": 1250,
  "active_removed_count": 1240,
  "held_count": 8,
  "unknown_count": 2,
  "residual_manifest_ref": "backup_residual_62b8"
}
```

Counts must share definitions and reconcile. This record does not prove 1,250 records finished across all copies: held, unknown, and residual recovery copies remain referenced.

Never store deleted payloads inside "deletion evidence." `record_ref`, hashes, or manifests can still link to individuals and need their own retention schedules.

Lifecycle evidence itself has retention limits. Use batching and summaries per policy to prevent detailed metadata chains from growing infinitely with every expiration run.

### 10.3. Separating read, policy-edit, hold, and delete permissions

| Permission | Scope to control |
| --- | --- |
| Read audits | Tenant, purpose, data class, and detail level |
| Edit retention policy | Content, version, retroactive impact, and approval rights |
| Place or release holds | Scope, case file, authority, and confirmation status |
| Execute deletion | Authorized manifests and decisions only |
| Storage/key administration | Dedicated sensitive rights with usage evidence |
| Restore | Isolated environments and access-opening preconditions |

Log readers do not automatically gain rights to extend, delete, or export all data. Deletion-job principals must also never release holds themselves to finish jobs.

Sensitive admin actions require verified identities, duty-based authorization, step-up authentication where policy requires, and auditing. Never log tokens or auth secrets in evidence.

### 10.4. Capacity and operational errors

Capacity estimation must consider:

```text
base_capacity ≈ event_rate × event_size × retention_duration

actual_need ≈ base_copies + replicas + indexes + backups + buffers + held_data
```

Compression, partitioning, and archiving affect costs without changing policy semantics.

When stores fill, never auto-delete protected data or shorten retention to hide incidents. Use early alerts, headroom, and bounded logging degradation policies. Mandatory audit events must never silently degrade to sampling merely due to storage cost.

## 11. Restores must not resurrect expired data

### 11.1. Snapshots may contain old policies and states

A pre-deletion snapshot may hold expired records, released holds, old query permissions, and outdated expirations.

Never open queries or connect consumers immediately post-restore. First bring the system into a restricted environment and reconcile against current policies, holds, and lifecycle ledgers.

Historical audit events must not act as re-grant commands. Post-restore data viewing permissions must verify current state.

### 11.2. Deletion ledgers and expiration overlays

To recognize data that must not return to query paths, systems may use protected disposition ledgers or manifests alongside current expirations and holds.

That metadata also carries retention and sensitivity. Retain it long enough to cover still-recoverable snapshots rather than keeping every identifier forever by default.

If ledgers are lost or states indeterminate, keep restored data quarantined. Do not open everything and wait for TTL jobs afterward. Assign owners, exception deadlines, and alerts so indeterminate states do not become unmanaged infinite retention.

### 11.3. Conditions before reopening

Before opening access:

1. Verify clock sources, policy versions, and data scopes.
2. Apply current expirations, dispositions, and holds.
3. Strip disallowed data from query paths.
4. Check rebuilt copies, indexes, and caches.
5. Verify query and archive-retrieval permissions against current posture.
6. Record reconciliation evidence and unresolved portions.

Test restores must obey these rules too. Test environments are not places to hold expired data indefinitely.

## 12. Sample security requirements set

The requirements below apply to the illustrative audit platform.

| Code | Requirement and measurement criteria | Risks | Enforcement point, owner |
| --- | --- | --- | --- |
| AR-01 | Each audit class has purpose, base duration, anchor, copy scope, owner, and `policy_version`; zero unclassified production classes | R-01, R-02 | Catalog and collector; data team |
| AR-02 | Collectors assign class and `first_accepted_at` from trusted sources; clients never shorten, extend, or apply holds | R-04, R-07 | Ingress, schema, policy engine; platform team |
| AR-03 | Replays, copies, tiering, reindexing, and restores keep original anchors; migrations and retroactive edits have separate decisions, versions, and evidence | R-02, R-07 | Dedup, migration, lifecycle; data team |
| AR-04 | Never delete before active retention ends; normal queries return zero base-expired records without dedicated authorized flows; eligible active copies disposed within 24 hours | R-01, R-02 | Query, index, cache, expiration workers; storage team |
| AR-05 | Manifests cover in-control buffers, replicas, archives, versions, backups, quarantines, and exports; completion never ignores recoverable copies | R-03 | Inventory and reconciliation; infrastructure team |
| AR-06 | Snapshots have max 35-day retention in example, copies keep original expiry; residuals disclosed and end no later than active deletion T + 35 days under stated conditions | R-02, R-03 | Backups and snapshot copies; operations team |
| AR-07 | Holds have authority, scope, coverage status, owners, and max 30-day review schedule; holds never grant read rights | R-04, R-05 | Hold control plane and investigation APIs; security team |
| AR-08 | Holds and delete authorizations coordinate consistently; never report ACTIVE before securing scope; deleted or unknown portions surfaced clearly | R-01, R-05 | Control revisions, workers, storage; platform team |
| AR-09 | Releases re-evaluate expiry and remaining holds without resetting clocks; expired unheld data disposed within 24 hours of effective release | R-02, R-05 | Hold workflow, lifecycle; data team |
| AR-10 | Every lifecycle command carries ID, policy/hold revision, manifest, and per-copy outcomes; unknown timeouts never marked complete | R-01, R-03, R-08 | Workers and receipt verifiers; operations team |
| AR-11 | Read, policy-edit, hold, release, delete, restore, and key-admin rights defined separately; sensitive actions have minimal secret-free audits | R-04, R-06 | IAM and admin APIs; authorization team |
| AR-12 | Restores quarantined until current policies, holds, dispositions, and query rights apply; never expose expired data first and wait for TTL | R-06 | Runbooks and access gates; operations team |
| AR-13 | Needed role/policy history, manifests, and read/verification materials align lifecycles with retained records; interpretation limits disclosed | R-01, R-09 | Dependency manifests and archives; data team |
| AR-14 | Monitor backlogs, eligible record age, overdue holds, unverified copies, and job freshness; reconcile at least hourly during normal ops | R-02, R-05, R-08 | Health signals and reconciler; operations team |
| AR-15 | Full stores or job failures never auto-delete protected data, shorten retention, or switch mandatory audits to sampling; approved degradation exists | R-01, R-08 | Capacity, logging pipeline, alerts; platform team |

AR-04 and AR-06 are two distinct commitments covering active copies and recovery copies. Product documentation and evidence must reflect both clearly.

AR-08 requires testing ordering and confirmation timing, not merely `hold=true` flags. AR-13 forbids holding all dependencies infinitely; lifecycles must be able to terminate.

## 13. Acceptance and evidence matrix

Use synthetic data, controlled test clocks, and test storage. Never alter production clocks to run expiration tests.

| Case | Conditions and actions | Expected outcome | Requirement |
| --- | --- | --- | --- |
| AT-01 | Send event types, unclassified events, and self-declared classes | Assigned right class per policy; invalid data handled with bounds, never self-choosing retention | AR-01, AR-02 |
| AT-02 | Check before, at, and after expiry milestone on unheld records | No premature deletion; query visibility and deletion deadlines match contract | AR-04 |
| AT-03 | Replay, reindex, change tier, and copy records | Anchors and expirations never implicitly reset | AR-03 |
| AT-04 | Future timestamps, late events, and legacy data migrations | Exception policies clear; never delete or extend by untrusted inputs | AR-02, AR-03 |
| AT-05 | Delete primary store while replicas, indexes, versions, and caches remain | Conclusions limited to verified scopes; remaining copies detected | AR-05, AR-10 |
| AT-06 | Create, copy, and restore snapshot holding expired records | Snapshots keep original expiry; residuals stay within commitments; restores never reopen invalid records | AR-06, AR-12 |
| AT-07 | Place hold before expiry, then run deletion job | Data protected within exact scope; read rights never auto-expanded | AR-07 |
| AT-08 | Trigger hold concurrently with or after deletion authorization starts | ACTIVE/PARTIAL/TOO_LATE outcomes match evidence; never promise protection for lost data | AR-08 |
| AT-09 | Release one hold while another remains; then release final hold | No deletion while protected; clock not reset; release deadline honored | AR-09 |
| AT-10 | Worker crashes or storage times out after sending delete command | Controlled rerun, unknown states reconciled, zero fake completions | AR-10 |
| AT-11 | Reader tries editing policy; worker tries releasing hold; Tenant A reads B | Blocked per permissions; sensitive actions leave matching evidence | AR-11 |
| AT-12 | Restore snapshot predating deletion and query-permission revocation | Data remains quarantined until current overlays and permissions verified | AR-12 |
| AT-13 | Active-retention event whose role/policy or archive decryption key nears lifecycle end | Interpretability or readability preserved within committed scope | AR-13 |
| AT-14 | Expiration job halts, backlogs grow, and holds go overdue | Health and reconciliation detect issues; missing logs never treated as complete | AR-14 |
| AT-15 | Near-full store, overloaded buffer, or admin-audit failure | Never deletes early, loosens permissions, or holds unmanaged forever; degradation status emitted | AR-15 |
| AT-16 | Attempt shortening policy while storage holds active immutability locks | Constraints detected; impossible deadlines never promised | AR-01, AR-03, AR-05 |
| AT-17 | Attempt destroying key shared with retained or held records | Protected data preserved; key and copy scopes accurately verified | AR-07, AR-13 |
| AT-18 | View expiration execution evidence and investigative exports | Contains no deleted payloads; carries dedicated owners, permissions, and lifecycles | AR-05, AR-10, AR-11 |

Evidence may include manifests, storage receipts, control-plane states, test queries, and deadline metrics. A single "delete succeeded" log is insufficient without knowing which copies were deleted, which versions remain, and where evidence came from.

Do not test solely by setting ultra-short TTLs on primary stores. Test recovery paths, holds, copies, and state bounds when operations cannot confirm.

## 14. Operations, exception handling, and conclusion evidence

### 14.1. Metrics to separate

Track eligible record counts, active-deleted counts, held counts, unknown counts, backup residuals, and exception ages.

Never use records vanishing from queries as counts of unrecoverable records. Never use storage-usage drops as proof the right objects were deleted.

Metrics use finite dimensions like class, status, and approved tiers. `record_ref`, case IDs, or personal info must not become unbounded metric labels.

### 14.2. When jobs do not complete

Identify causes: missing permissions, storage locks, unclear holds, missing manifests, operation timeouts, untrusted clocks, or unresolved historical dependencies.

Keep protected data retained and restrict access accordingly. Assign owners and handling deadlines, alerting on overdues. Never mark success just to turn dashboards green or bypass holds to free disk space.

If data was deleted by mistake, halt further deletions and assess recoverable copies per authority. Never promise recovery before verification; nor return expired data to routine access merely for investigations.

### 14.3. Concluding within exact scope

Lifecycle execution reports must state policy, scope, timestamps, verified copies, holds, and unknowns. Out-of-scope systems or unconfirmed exports must be shown separately.

When correcting evidence or reconstructing outcomes, log provenance, supplementation times, and limits. Never fabricate history as if outcomes were known upfront.

## 15. Common design mistakes

| Mistake | Why non-compliant | Fix |
| --- | --- | --- |
| Writing only "keep 90 days" | Missing anchors, classes, copies, holds, and deadlines | Scoped matrix with acceptance conditions |
| Adding hot-tier days to total retention | Retains longer than intended | Separate tiers from base windows |
| Replays resetting ingestion time | Old data stays fresh indefinitely | Preserve original anchors and trusted provenance |
| Deleting indexes and reporting complete deletion | Sources, versions, and backups still hold data | Per-scope manifests and outcomes |
| Assuming hold received means protected | Deletion job may already have started | Explicit states and race coordination |
| Release granting a fresh retention window | Implicit extension without new purpose | Re-evaluate base expiry |
| Keeping backups without disclosing residuals | Commitments conflict with reality | Separate snapshot lifecycles and recovery deadlines |
| Destroying one key assumed to delete all copies | Key copies may remain or other records break | Scope keys, copies, and protected records |
| Restoring then running TTL later | Expired data becomes re-queryable | Quarantine and overlay before opening queries |
| Keeping all dependencies forever | Creates endless secondary data stores | Dependency groups and clear disposal schedules |
| Disk full triggers deleting oldest regardless of holds | Loses protected evidence | Capacity planning, alerts, and degradation policies |

## 16. Applied exercise

A system states "audits kept 90 days." Hot stores purge after 14 days; archives keep another 90 days. Backups copy monthly and each copy resets snapshot age. Holds are only a UI label ignored by TTL jobs. After restores, the system opens queries first and waits for TTLs to run.

Develop:

1. A matrix of classes, purposes, anchors, base durations, and copy scopes.
2. A state model separating expiry, holds, active deletion, and recovery copies.
3. A hold protocol racing against deletion commands, including too-late outcomes.
4. Six requirements with IDs, deadlines, enforcement points, and evidence.
5. Tests for replays, snapshot copies, hold/release, storage versions, and restores.
6. Conclusion reports never equating query invisibility with end of recoverability.

When self-evaluating, check that every time milestone has a trusted source, every copy has an owner, every exception has a lifecycle, and every conclusion has evidence within defined scope. Retention policies must simultaneously protect still-needed evidence and achieve committed retention termination.
