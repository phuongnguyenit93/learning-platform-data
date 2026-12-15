# Audit retention

## 1. Retention is a lifecycle policy, not just a day count for keeping logs

**Audit retention** is defining and enforcing the duration, scope, storage method, and disposal conditions for audit data. In IAM, this data can record logins, token issuances, password changes, permission grants or revocations, and privileged administrative activities.

A retention policy must answer:

- Which event types are stored, and for what purpose?
- From which milestone is the retention period measured?
- During that period, who may retrieve it and how long does it take to find evidence?
- Is data kept complete, semantically intact, and tamper-detectable?
- When must deletion be paused to preserve evidence?
- Upon expiration, which copies must be processed and how is completion verified?

Setting a "keep 180 days" config on the search store is insufficient if backups retain indefinitely, exported files are copied everywhere, or stored data becomes unreadable. Conversely, storing for a very long time without being able to trace needed events also fails audit goals.

Specific periods must be determined from purpose, risk, and requirements actually applying to the organization. Numbers in this article are design examples, not default periods or conclusions about obligations applying to any specific system.

## 2. Identifying the data scope to manage

An IAM event can exist in multiple places along the processing path:

```text
Emitting source
    -> buffer / outbox / queue
    -> ingestion store
    -> search store
    -> long-term archive store
    -> replicas / backups / export files
```

Retention must cover places that actually store data, not just the main query UI.

| Storage location | Common role | Retention questions |
| --- | --- | --- |
| Source buffer or outbox | Hold data while waiting to ship | After successful emission, how long kept and how are errors handled? |
| Queues | Transport, retries, replays | Where do events remain after receivers process them? |
| Search store | Fast queries and detection | When do events expire from direct search? |
| Archive store | Hold evidence at appropriate cost | Can data be restored and read throughout committed period? |
| Replicas and backups | Recovery capability | How is expired data processed or prevented from reappearing? |
| Investigative export files | Analysis or evidence handover | Who owns, who receives, and when does retention end? |

Aggregated metrics, traces, and caches must also be reviewed if they still hold subject-linkable information or copies of audit contents. Do not assume data moved to another tool falls outside management responsibility.

## 3. Classifying before choosing durations

Not every log line has the same value or sensitivity. Classify by event type, privilege level, resource, tenant, and usage purpose.

Examples:

- Successful or failed authentication events.
- Changes to accounts, MFA methods, or recovery channels.
- Granting, editing, and revoking roles or policies.
- Privileged administrative activities.
- Accessing or exporting audit data itself.
- Technical logs serving pipeline error handling.

A structured policy can capture:

```text
policyId: iam-privileged-change-retention
policyVersion: 4
scope: privileged change events in designated environments
purpose: investigation and access governance verification
timeAnchor: initial ingestion milestone established by the system
searchablePeriod: per approved query requirements
totalRetention: per duration defined for this category
holdHandling: check preservation status before deletion
deletionScope: primary store, archive, replicas, and managed exports
owner: unit accountable for the policy
```

This is a descriptive model, not a mandatory product schema. Policies need accountable owners and versions to explain why a group of events was kept or deleted at a given time.

Storing longer does not automatically make data better. If logs contain passwords, tokens, or secrets that should not be logged, extending retention only increases how long the risk persists. Minimize unnecessary data right at event creation.

## 4. Choosing time anchors and handling late events

An event typically has multiple timestamps:

| Milestone | Meaning |
| --- | --- |
| `occurredAt` | Time the event was recorded as occurring by the source |
| `recordedAt` | Time the source finished writing the audit record |
| `firstAcceptedAt` | Time the managed pipeline first accepted the event |
| `archivedAt` | Time moved or copied into archive |
| `expiresAt` | Time eligible for retention disposal consideration per policy |

Policies must explicitly choose the anchor for calculating duration. Calculating from occurrence time suits some purposes, yet late-arriving events or wrong source timestamps can cause data to be deleted immediately upon ingestion. Calculating from ingestion time has different properties and should not be mistaken for the same rule.

Example of a system choosing initial ingestion established by a trusted pipeline:

```text
expiresAt = firstAcceptedAt + totalRetention
```

If an event is redelivered due to retries, do not reset `firstAcceptedAt` each time and extend its retention indefinitely. Identify the same event via corresponding ID and source, preserving the milestone per chosen policy.

Do not use client-declared timestamps as the sole basis to decide evidence deletion. Handle invalid, overly old, future, or source-inconsistent timestamps. Timezone and clock management also affect queries and expiration checks.

When changing policies, define whether it applies only to new data or affects existing retained data. Save versions and application outcomes; do not silently change the meaning of calculated milestones without explainability.

## 5. Hot storage, archive, and evidence readability

Data can be tiered to balance cost and need:

- **Hot query store:** serves investigations near occurrence time and frequent queries.
- **Archive:** serves less frequent retrieval for the remaining retention period.
- **Recovery copies:** serves incident restoration, with separately managed lifecycles.

Suppose an event category has an illustrative total retention of 180 days, with the first 30 days in hot query storage and days 31–180 in archive. The total is 180 days, not 30 plus 180 days. Tier transitions do not restart the clock.

Archives must preserve enough context to interpret data: schema version, source identifiers, timestamp representations, and required mappings. A file still existing without a compatible reader, missing decryption keys, or lost field meanings may no longer be usable for auditing.

Beyond checking file existence, verify:

- Ability to locate the right tenant, subject, resource, and time range.
- Ability to restore data within defined time targets.
- Ability to read events in older schema versions.
- Ability to verify integrity per deployed mechanisms.
- Not accidentally granting read access to an entire tenant when only extracting one investigative scope.

Archive access permissions should not be broader than active storage merely because archives are rarely used. Old evidence can still reveal identity structures and sensitive operations.

## 6. Integrity and limits of tamper-resistance mechanisms

Retention only has value if retained data remains trustworthy within protective mechanism scopes. Manage permissions for writing, editing, deleting, changing policies, and administering keys.

Measures can include append-only storage, restricted edit/delete during protection windows, copies in independent admin domains, and cryptographic tamper detection. Choices depend on system requirements.

Understand limitations:

- A checksum stored alongside the file under the same edit privilege does not stop someone who can replace both.
- A signature supports checking signed data, yet does not prove all events were created and completely sent by the source.
- Append-only or delete locks do not guarantee initial content is accurate or secret-free.
- Encryption protects confidentiality but does not replace authorization, integrity checks, and retrievability.

Decryption keys, verification keys, and related metadata have lifecycles that must align with evidence retention periods. Do not delete keys still needed to read data required to be retained; nor keep data indefinitely merely because key lifecycles are unmanaged.

Immutability policies at the object or partition level also affect selective deletion. Mixing data with different retention durations and preservation conditions into one inseparable unit can make enforcing retention difficult or non-compliant with design. Consider this when choosing storage structures.

## 7. Evidence preservation and suspension of deletion

During an investigation or an authorized preservation request, a dataset may need to be kept beyond normal deletion schedules. Manage this via a **hold**, a state suspending deletion for a defined scope.

A hold must describe at least:

- Who has authority to create, modify, and release the hold.
- Rationale or work reference.
- Scope of relevant events, subjects, tenants, sources, and time ranges.
- Effective time and review mechanism.
- Where state is stored and how deletion jobs check that state.

Do not place a hold on the entire store by default if only a narrow scope is needed. Nor assume keeping one exported file suffices if evidence must include events from other sources or stages.

When a hold ends, data need not necessarily be kept for a full new cycle. Apply defined policy: it may be eligible for immediate deletion if past normal retention and no other retention conditions remain.

If applicable requirements appear to conflict regarding retention or deletion, the system needs an escalation path to policy owners. Do not automatically treat holds as valid grounds for infinite retention in all cases or self-delete to resolve undetermined conflicts.

## 8. Expiration deletion is a verifiable process

`expiresAt` is usually only an input condition for deletion eligibility, not proof data was deleted. A filter hiding events from search results also does not prove physical copies or archives ceased to exist.

A general workflow:

```text
Find data due per policy
                |
                v
Check scope, policy version, and active holds
                |
                v
Schedule deletion tasks across managed stores
                |
                v
Execute with concurrency control and error handling
                |
                v
Confirm outcomes per storage location
                |
                v
Record completion evidence or remaining backlog
```

Pseudocode for eligibility evaluation:

```text
evaluateDeletionCandidate(candidate, trustedNow):
    policy = policies.resolveApplicableVersion(candidate)
    require policy is known
    require candidate.expiryAccordingTo(policy) <= trustedNow
    require requiredRetentionConditionsSatisfied(candidate, policy)

    holdState = holds.readCurrentFor(candidate.scope)
    require holdState.isSufficientlyCurrent
    require not holdState.blocksDeletion

    return deletionCoordinator.createScopedOperation(
        candidate.reference,
        expectedPolicyVersion = policy.version,
        expectedHoldVersion = holdState.version
    )
```

This is design pseudocode, not a data deletion command. Creating a task does not mean deletion completed. Executors must guard against policy or hold changes between planning and deletion using the system's concurrency mechanisms.

If one store fails, overall status must not be recorded as fully completed. Know where data remains, which tasks need retrying, and what scope the failure affects.

Deletion evidence can include policy/version, scope, time range, task ID, outcome, and timestamp. Do not copy all deleted events into a new log, as that creates another replica of the very data whose retention was meant to end.

## 9. Backups, exports, and data reappearance

### 9.1. Backups have their own lifecycle

An immutable backup store may not support immediate per-record deletion. Retention design must account for this upfront, including backup expiration cycles, access limits, and restoration handling. Do not claim all copies were deleted if backups still hold the data.

When restoring backups, reconcile current deletion/hold policies and states before returning data to service. Otherwise, a restore can cause expired data to reappear in search stores or be replayed into pipelines.

Reconciliation logs or metadata must be designed just sufficiently to prevent out-of-policy reappearance, with their own lifecycle. Do not store raw sensitive contents indefinitely under the label "deleted list".

### 9.2. Export files are also audit data

Exports serving investigations need an owner, recipient, usage scope, and expiration. Moving files to personal machines or analytics tools does not remove the need for permission management and deletion.

An investigative evidence package may need longer retention than routine logs under defined conditions. Manage it as a dataset with a dedicated purpose and scope, not an abandoned temporary file.

### 9.3. Encryption and key destruction

In some designs, deleting keys can serve as part of a mechanism rendering data undecryptable. This is only meaningful if lifecycles and all copies of keys are genuinely controlled.

Do not assume deleting a shared key is safe selective deletion: it can destroy data that still must be kept. Nor equate temporarily revoking read permissions with deleting data or irreversibly destroying keys.

## 10. Capacity, cost, and privacy

A rough capacity estimate excluding compression or indexes is:

```text
rawBytes = events per day × average size × number of days
```

Illustrative example with 2,000,000 events/day at 800 bytes/event average:

```text
Per day: 2,000,000 × 800 = 1,600,000,000 bytes, ~1.6 decimal GB
First 30 days: ~48 GB raw data
Remaining 150 days: ~240 GB raw data
180-day total: ~288 GB raw data
```

This is not a final cost estimate. Factor in growth, spikes, indexes, replicas, backups, metadata, compression, query costs, and archive restoration. An incident can sharply spike failed events, so daily averages alone are insufficient for capacity planning.

Minimizing unnecessary data is usually more helpful than merely scaling storage: omit tokens, strip redundant payloads, keep purposeful metadata, and scope permissions properly. However, do not arbitrarily sample events required in full to prove privilege change chains or control outcomes.

Partially hiding emails or replacing user IDs with codes reduces direct exposure, yet if still linkable back to users, data is not automatically anonymous. Consider mapping tables, query permissions, and cross-source linkability.

## 11. Retention monitoring and periodic verification

Useful metrics include overdue unprocessed data, failed deletion tasks, unreviewed holds, archive transfer lag, restore failures, and exports lacking clear owners.

Retention operations themselves need auditing: who changed policies, which scope was affected, which version was used, and deletion progress. Permissions to edit policies or release holds can directly impact investigative evidence, so they should not exceed job needs.

Important verification scenarios:

| Scenario | What must be confirmed |
| --- | --- |
| Late-arriving events or wrong source timestamps | Not processed by untrusted milestones out of policy |
| Same event redelivered | Does not accidentally extend retention on each retry |
| Tier move from hot store to archive | Does not restart duration or lose reading context |
| Retrieve an old-schema event | Can be found, read, and verified per design |
| Hold becomes active while deletion task pending | Enforcement handles change per defined concurrency mechanism |
| Hold ends when data is already past expiration | Applies post-hold rule accurately, does not default to infinite retention |
| Primary store deleted while archive fails | Does not report full completion; trackable and retryable |
| Restore from old backup | Does not reintroduce expired data into service out of policy |
| Export file for investigation | Has clear owner, access permissions, and lifecycle |
| Key needed to read archive rotated | Evidence still within period remains readable per key management |
| Different policies apply across tenants | Enforced accurately by scope; no accidental deletion/retention of another tenant's data |
| System filters logs from UI | Does not confuse hiding results with deleting across all stores |

Audit retention fulfills its purpose when required evidence remains retrievable for the right duration, protected within the right scope, and disposed of through a provable process. Managing this full lifecycle enables IAM to both support investigations and avoid accumulating sensitive data without purpose.
