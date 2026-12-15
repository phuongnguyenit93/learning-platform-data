# Retention of audit logs

## 1. How long should audit logs be kept?

An employee views a customer profile at 09:00. The system records who viewed it, which profile was viewed, what action was taken, what the outcome was, and when it occurred. That record helps investigate unauthorized access or verify process execution. However, if user IDs, IP addresses, and access history are stored **forever**, the auditing system itself becomes a personal data repository at risk of abuse or leaks.

**Retention of audit logs** is the policy and mechanism determining **which audit records to store, for what purpose, for how long, where, who may access them, and when they must be deleted or disposed of at end of lifecycle**. Retention durations must be sufficient to meet audit, investigative, security, and applicable obligations while avoiding keeping data longer than necessary.

In the **SECURITY_DATA_PROTECTION_PRIVACY** module, this topic ties directly to protecting privacy across the entire personal data lifecycle: purpose limitation, collection minimization, transparent notice, data subject rights, Privacy by Design, controlled sharing, data deletion, and privacy impact assessment. Retention is a decision to embed into system design from the start, not a cleanup job when disks fill up.

### After this lesson, you will be able to

- Distinguish audit logs from application logs and security telemetry; understand why audit logs can contain personal data.
- Build justified retention policies based on **purpose, event type, obligations, risk level, and storage locations**.
- Design the lifecycle from collection → hot storage → restricted archive → deletion, including copies, exports, and backup data.
- Handle exceptions such as incident investigations or evidence preservation requests without turning exceptions into indefinite retention.
- Measure, monitor, and demonstrate that retention policies are enforced.

## 2. What is an audit log, and which data inside is sensitive?

Audit logs record events needed to build an **accountability trail**: logins, permission changes, data access, data exports, profile deletions, security config edits, approvals, or denials of an action. They answer questions like **who, did what, to which object, when, with what outcome, under what authority**.

Audit logs differ from other log forms:

| Data form | Typical purpose | Examples | Retention implications |
| --- | --- | --- | --- |
| **Audit log** | Trace and account for critical actions | Employee A viewed profile B; admin edited permissions | Needs integrity, strict access controls, duration driven by obligations and investigative needs |
| **Application/debug log** | Troubleshoot bugs and monitor software behavior | Connection errors, response codes, execution duration | Can usually be kept shorter; prevent accidental logging of sensitive request/response data |
| **Security telemetry** | Detect and respond to threats | Failed login attempts, network addresses, devices | Duration tied to detection/investigation windows; IPs and device IDs may be personal data |
| **Business transaction record** | Record official business events | Transactions, receipts, approvals | May face separate retention mandates; do not conflate business record policy with technical logs |

An audit log entry can still be **personal data** even if it omits full names. Account IDs, customer IDs, IP addresses, session IDs, behavioral traces, and data combined from other systems can identify or link to an individual. Hashing a user ID with an ordinary algorithm does not automatically render the record anonymous; pseudonyms remain linkable and require protection.

To reduce risk, audit logs normally **do not need** to record: passwords, access tokens, OTPs, full account numbers, profile contents, raw request bodies, health data, copies of ID documents, free-form form inputs, or content returned to users. Logging *viewed profile with ID X* usually satisfies traceability far better than logging *the entire contents of profile X*.

## 3. Two requirements to balance

**Retain enough to maintain accountability.** If logs are deleted before fraud or improper access is detected, the organization may lose the ability to reconstruct events, prove administrative actions, or satisfy audit requirements. In particular, permission changes, sensitive data access, and data exports must be assessed by risk.

**Do not keep longer than necessary.** Each extra month of storage expands the scope of potentially exposed data, the number of staff or vendors with potential access, storage costs, and difficulty fulfilling personal data requests. Retention cannot simply be determined by "longer is safer."

The right duration has no single number across all systems. It depends on log type, applicable national/industry regulations, contractual commitments, audit requirements, incident detection windows, risk level, and data processing design. **Numbers in the examples below only illustrate how to structure a policy, not legally or standard-mandated durations.**

A decision can be stated as follows:

> Retain access logs for sensitive profiles for the approved duration to detect and investigate improper access. Store only fields serving that purpose, restrict viewers, and automatically delete after expiration, except for documented, justified, and reviewed exceptions.

## 4. Building a retention table by event category

Do not pick a single TTL for all logs before inventorying them. First, group events, purposes, and storage locations.

| Event category | Retention purpose | *Hypothetical* policy example | Accompanying controls |
| --- | --- | --- | --- |
| Logins and auth changes | Detect anomalous access, investigate incidents | 90 days frequent lookup + 275 days restricted store = 365 days total | Mask/coarsen network identifiers when possible, restrict per-person searches |
| Sensitive personal data access or export | Account for who accessed or exported data | 90 days frequent lookup + 275 days restricted store = 365 days total | Log action code, target reference, and outcome; never log raw data |
| Permission and security config changes | Trace accountability and investigate unauthorized edits | 365 days, assess longer if genuinely justified | Integrity protection, delete permission controls, admin separation of duties |
| Low-risk routine app operations | Operational diagnostics | 30 days | Minimal data fields, regular automated deletion |
| Debug logs containing identifiable data | Short-term bug fixing | 7 days or less if purpose is met | Filter data at ingestion; never use logs as a data copy store |
| Data deletion request fulfillment events | Prove request handling workflow | Per approved compliance-evidence retention period | Log status, timestamp, reference ID; do not retain the deleted data |

The example above illustrates three **distinct** decisions: total duration, storage location/access tier by stage, and permitted data types. Do not infer that a duration is right for your organization merely because it appears in an example.

A **retention register** should record at a minimum:

1. Event category name, logging purpose, and responsible owner.
2. List of data fields and assessment of how identifiable they make an individual.
3. Applicable legal basis/obligation or approved business justification; source documentation and review date.
4. Retention start anchor, per-stage durations, final deletion deadline, and exception rules.
5. Primary stores, search indexes, caches, exports, observability systems, vendors, and backups.
6. Access controls, integrity protection methods, deletion methods, and how execution evidence is collected.

Security, data protection, legal, and business leads should jointly review policies when legal obligations or sensitive data are involved. Never unilaterally interpret every industry retention rule as applying to every log type.

## 5. Lifecycle: from event emission to deletion

~~~mermaid
flowchart TD
    A[Application emits event] --> B[Normalize and strip sensitive fields]
    B --> C[Apply policy by event category]
    C --> D[Frequent query / hot store]
    D --> E{Transition deadline reached?}
    E -->|No| D
    E -->|Yes| F[Restricted / archive store]
    F --> G{Deletion deadline reached?}
    G -->|No| F
    G -->|Yes| H{Valid preservation exception?}
    H -->|Yes| I[Restrict, isolate, and review exception]
    I --> J{Exception ended?}
    J -->|No| I
    J -->|Yes| K[Secure deletion]
    H -->|No| K
    K --> L[Record completion evidence without original logs]
~~~

### 5.1. Purposeful collection and upfront data minimization

Events should follow a predefined schema. Example:

~~~json
{
  "eventId": "evt-84d2",
  "occurredAt": "2026-06-15T03:10:00Z",
  "ingestedAt": "2026-06-15T03:10:01Z",
  "eventType": "customer.record.view",
  "actorRef": "staff-182",
  "subjectRef": "customer-42",
  "outcome": "allowed",
  "purposeCode": "SUPPORT_CASE",
  "correlationId": "req-f31a",
  "retentionClass": "SENSITIVE_ACCESS"
}
~~~

In practice, reference IDs must still be governed as data linkable to individuals. Omit names, phone numbers, emails, and profile contents if the audit purpose does not need them. Reject free-form `details` string fields lacking filters and data classification rules.

**Classifying retention at write time** helps systems enforce policy consistently. Deletion deadlines can be metadata computed by a trusted service, yet must be re-evaluated when policies change or misclassifications are found. API callers must not be allowed to self-select a longer retention label to evade deletion.

### 5.2. Hot storage and restricted storage

**Hot** storage serves frequent queries or near-real-time alerting. **Archive** storage serves infrequent, slower retrieval and typically carries tighter access restrictions. Moving from hot to archive **does not reset** the retention clock: if total retention is 365 days from the valid event timestamp, that limit governs the record across both stores.

Controls to apply across stages:

- Encrypt data in transit and at rest; manage keys and decryption rights appropriately.
- Role- and purpose-based access control, least privilege, separation of duties between operators and exception approvers.
- Integrity protection: restrict edit/delete permissions, monitor access, sign or generate verification markers when needed; never confuse **immutability during the required retention window** with **keeping forever**.
- Do not forward all logs to third parties by default; verify contracts, processing locations, access rights, deletion capability, and related obligations before sharing.

### 5.3. Deletion and proof of deletion

At expiration, records must be removed from query stores, archives, indexes, caches, system-managed exports, and in-scope copies by design. Hiding in a UI or excluding from search results is not data deletion.

For block-storage systems or backup mechanisms that do not support per-record deletion, policy must specify **maximum copy lifetime**, restricted access rights, restore-exclusion methods, disposal upon backup end-of-life, and post-restore checks. Never claim "all deleted" while recoverable copies remain without remediation controls.

Distinguish clearly:

| State | What happened? | Can it be called deletion complete? |
| --- | --- | --- |
| Hidden in UI | Not returned in standard query screens | Not yet |
| Expired in search index | Search engine no longer shows it | Not yet, if primary store or copies remain |
| Deleted from primary store | Data is gone from primary store | Must verify in-scope copies/recovery paths |
| Deleted across defined lifecycle | Stores, indexes, and copies handled per policy and verified | Can record completion within documented scope |

**Deletion evidence** should be aggregate operational information: log category name, time window, count of records/blocks processed, execution timestamp, outcome, and job run ID. That evidence must not copy the deleted audit log contents. The evidence record itself also needs a purpose-bound retention period.

## 6. Anchoring retention timelines consistently

Distinguish three timestamps:

- **occurredAt:** when the action was recorded as happening;
- **ingestedAt:** when the system ingested the log into storage;
- **retention deadline:** when the record must expire per policy.

For event logs, a common practice is anchoring to `occurredAt` after verifying the time source. However, some systems receive delayed logs, experience clock skew, or include supplemental investigative entries. The anchoring rule must be **defined in policy**, never automatically picking the latest timestamp to extend retention indefinitely.

Example: an event occurs on Jan 01 and is uploaded from an offline device to the server on Jan 10. If policy stipulates keeping 90 days from occurrence, Jan 10 does not grant another 90 days. The system should detect late records, validate timestamps, apply deadlines from the approved anchor, and handle cases that have already expired.

Some obligations may require anchoring to **case closure, contract termination, or another legal event**, rather than `occurredAt`. Specify exact trigger conditions, data scope, final deadline, and approver. Avoid vague anchors like "keep until no longer needed" without a review workflow.

## 7. Exceptions: investigations, disputes, and evidence preservation

If a valid investigation is underway before deletion time, the organization may need to **temporarily hold a specific set of logs** on an appropriate basis. This mechanism is often called a **legal hold** or **investigation hold**, though authority and conditions must be defined by organizational context and applicable law.

A controlled hold requires:

1. Case ID, specific purpose, justification, requester, and authorized approver.
2. Narrowest possible scope: event types, time range, involved subjects or objects.
3. Start date, periodic review schedule, owner, and termination condition; never auto-extend indefinitely.
4. Isolated hold store or restricted access permissions, logging every lookup or export for the investigation.
5. **Hold release** and immediate deletion process once records are past normal retention and no valid reason remains to keep them.

If storage uses immutability or infrastructure minimum retention, design it to protect integrity during the required period while still permitting timely end-of-life disposal. Never use permanent storage locks merely for operational convenience.

**Example:** 100,000 access records for the month reach deletion time, but 12 records relate to an incident under an approved hold. Do not retain all 100,000 records if the 12 needed records can be reliably isolated. In partition-based deletion stores, copy the 12 records to an audited, reconciled separate hold store **before** deleting the original partition; avoid half-done operations that lose evidence.

## 8. Implementing policy through verifiable mechanisms

### 8.1. Illustrative configuration sample

~~~yaml
# EXAMPLE ONLY: not mandatory durations
policyVersion: "2026-01"
classes:
  SENSITIVE_ACCESS:
    timestampBasis: occurredAt
    hotDays: 90
    totalDays: 365
    archiveAccessRole: audit-investigator
  APP_OPERATION:
    timestampBasis: occurredAt
    hotDays: 30
    totalDays: 90
    archiveAccessRole: ops-investigator
  DEBUG:
    timestampBasis: ingestedAt
    hotDays: 7
    totalDays: 7
    archiveAccessRole: none
~~~

In real deployments, configuration files require version control, change approval, validation checks, and clear mapping to event categories. Any duration change should assess impact on already-recorded data, legal timeframes, replicas, indexes, and open holds. Never inadvertently create gaps where the system does not know which logs to delete.

### 8.2. Automated deletion workflow

Storage-agnostic pseudocode example:

~~~text
for each retentionClass in approvedPolicy:
    cutoff = calculateCutoff(policy, trustedClock)
    candidates = findExpiredRecords(retentionClass, cutoff)

    for each boundedBatch in candidates:
        verifyBatchScopeAndPolicyVersion(boundedBatch)
        held = findValidHolds(boundedBatch)
        verifyHeldRecordsArePreserved(held)
        deletable = boundedBatch excluding held

        deleteFromPrimaryAndManagedIndexes(deletable)
        recordAggregateDeletionReceipt(
            retentionClass,
            policyVersion,
            timeWindow,
            count,
            outcome
        )

    reconcileArchiveAndBackupLifecycle(retentionClass)
    alertIfFailuresOrOverdueRecordsRemain()
~~~

In production, this flow must handle consistency and failures between steps. For example, if a job deletes from indexes but fails to delete from the primary store, records still exist and the job must re-run safely. If a new hold is approved while the job is preparing deletion, synchronization must prevent accidentally deleting preserved records.

Desired properties of deletion jobs:

- **Idempotent:** re-runs do not delete out of scope or emit false receipts.
- **Dry-run capable:** forecasts record counts, scope, and holds, especially during policy changes.
- **Batch-bounded:** avoids locking stores or disrupting monitoring systems.
- **Separated privileges:** policy editors cannot automatically delete audit history arbitrarily.
- **Observable:** tracks lag, failure rates, overdue record counts, gaps, and replica states.
- **Controlled recovery:** if restoring data from backup, reapply current retention and active holds before serving queries.

### 8.3. Technical pitfalls

| Pitfall | Consequence | Mitigation |
| --- | --- | --- |
| Setting TTL only on search indexes | Raw data remains in object storage or data lakes | Map all stores and their corresponding lifecycles |
| Archiving by copying then forgetting source deletion | One event has multiple copies, expanding risk surface | Reconcile stage transitions; delete source and unneeded copies |
| Using `ingestedAt` for all late logs | Some records are kept longer than originally intended | Define policy-based anchors and handle lateness |
| Partition deletion wiping held records | Loss of evidence or retaining far too much | Reliably isolate holds before dropping partitions |
| Treating hashes as complete anonymization | Individual behavior remains linkable | Classify as identifiable data; manage keys/mappings and access rights |
| Restoring backups without reapplying expiration | Expired data reappears | Post-restore filters, policy checks, and reconciliation workflows |
| Keeping deletion receipts forever as "logs of logs" | Creates a new unbounded personal data layer | Aggregate receipts without payloads, also with their own retention |

## 9. Data subject rights and transparent notice

An individual may ask how their personal data is processed or request deletion within rights granted by applicable law. **You cannot simply answer "audit logs are always exempt from deletion,"** nor can you automatically wipe every trace upon receiving a request if retention obligations or other valid bases apply.

Workflow requirements:

- Identify which data in audit logs relates to the requester, including linkable pseudonyms.
- Cross-check specific rights and retention obligations under applicable jurisdiction; document decision rationale.
- If retention must continue, restrict access and confine use to permitted purposes; never use logs for behavioral analytics or marketing without a valid purpose/basis.
- If deletion is required, execute across primary stores, search systems, exports, and backup schedules per policy; provide accurate feedback on scope and exceptions.
- When fulfilling access requests, consider the rights and privacy of **other people** present in the same records.

Privacy notices and internal documentation should clearly state at an appropriate level: logged event categories, purposes, who can access them, sharing locations, retention principles, and data subject rights. Logging performed to protect systems does not eliminate transparency and purpose limitation requirements.

## 10. Monitoring the retention mechanism itself

A documented policy that is not enforced creates a false sense of security. The system must monitor **both the ability to retain needed logs and the ability to delete on time**.

| Signal | Meaning | Action on anomaly |
| --- | --- | --- |
| Overdue record count by class | Logs persist past deadline without a valid exception | Inspect deletion jobs, queues, and policy mappings |
| Age of oldest unprocessed record | Detects backlog or overlooked stores | Analyze per-store lag and plan remediation |
| Last deletion run / failure rate | Operational health of deletion mechanism | Alert and re-run in a controlled manner |
| Hold count and overdue review dates | Exceptions risk dragging on indefinitely | Require owner review or release hold |
| Growth in archive and backup volume | Signs of unexpected copying/long storage | Reconcile sources and lifecycle scope |
| Audit log access/export counts | Insider abuse risk | Review permissions, detect anomalous access |
| Events lacking valid `retentionClass` | Logs may fall outside deletion workflows | Quarantine/tag for rapid classification; do not keep forever by default |

Example metrics:

~~~text
expired_unheld_records_count{class="SENSITIVE_ACCESS"} = 0
retention_delete_job_success{class="SENSITIVE_ACCESS"} = 1
holds_past_review_due_count = 0
unknown_retention_class_records_count = 0
~~~

Values `0` or `1` merely illustrate desired states at check time; thresholds and SLOs must fit job frequency, system traits, and approved exceptions. When aggregating metrics, avoid attaching personal IDs or profile IDs to metric labels because they generate new data stored in another monitoring system with different retention.

Periodically sample and verify that an expired test record is no longer accessible across **all in-scope stores**, with evidence showing copies were also handled. Verification evidence itself must adhere to data minimization and retention limits.

## 11. Practical scenario: customer support platform audit logs

**Context:** a platform logs every time staff view profiles, edit phone numbers, export lists, and change permissions. Data is forwarded to an analytics system, stored in a search cluster, and replicated for backup.

**Problem:** operations configured the index to delete after 90 days, yet object storage retains raw log files indefinitely; the analytics tool still holds copies containing emails and IPs. When customers request profile deletion, the system deletes the main database table while these logs remain searchable.

**Grounded remediation:**

1. Diagram data flows and inventory every log destination, field, and viewer; separate sensitive access logs from debug logs.
2. Strip emails and profile payloads at log emission; keep reference IDs, event types, timestamps, outcomes, and purposes if sufficient for audit.
3. Approve a retention register by event category and obligation. For instance, 365 days total for sensitive access and 7 days for debug **only after those timelines are assessed as appropriate**.
4. Configure automated tiering/deletion across indexes, raw stores, analytics tools, and replicas. Reconcile counts per stage and address backup restoration schedules.
5. Establish an approved hold workflow with narrow scope and review dates; restrict access to held log stores.
6. Clarify privacy request handling: some cases require policy-based deletion, while others require retention under a valid basis with usage restrictions. Document decisions and appropriate responses.

**Reflection questions:**

- If the primary store deletes after 90 days while backups keep 18 months, can the organization claim retention is 90 days? Why?
- If logs contain only account IDs, are they still considered identifiable data?
- If 15 events must be preserved for an investigation, what approach avoids keeping millions of unrelated events?
- If a backup is restored, what step ensures expired records do not re-enter active query systems?

## 12. Pre-adoption policy checklist

| Check | Acceptance criterion |
| --- | --- |
| Purpose & basis | Every audit log class has a purpose, owner, basis, and approval date |
| Minimization | Schema stores no payloads, secrets, or unnecessary personal data |
| Classification | Every event has a valid `retentionClass` and clear timestamp anchor |
| Durations | Hot, archive, indexes, caches, exports, and backups have documented retention/deletion rules |
| Access control | Querying, exporting, policy editing, hold approval, and deletion ops are properly permissioned |
| Integrity | Critical trails are protected from unauthorized edit/deletion during required retention |
| Exceptions | Holds have justification, narrow scope, owners, review milestones, and end conditions |
| Deletion | Automated, safely rerunnable, reconciled, with aggregate receipts free of raw data |
| Recovery | Mechanism exists to reapply retention post-restore, preventing expired logs from reviving |
| Monitoring | Alerts exist for job failures, overdue logs, unclassified groups, and overdue hold reviews |
| Privacy | Procedures cover data subject requests and appropriate transparent notices |
| Review | Policy is reviewed when systems, purposes, vendors, or applicable obligations change |

## 13. Key takeaways

- **Audit logs provide accountability yet remain sensitive data.** Identifiers and behavioral trails can still constitute personal data.
- **Retention is a policy driven by purpose and obligations, not a single number.** Anchors, total duration, access tiers, and deletion deadlines must all be defined.
- **Do not delete only from UIs or indexes.** Raw stores, archives, exports, monitoring tools, backups, and restore paths must all be governed.
- **Holds must have limits and accountable owners.** Preserve necessary evidence without keeping entire data stores indefinitely.
- **Privacy by Design applies across the lifecycle:** log just enough, protect integrity, enforce least privilege, provide transparent notice, support data subject rights, and verify timely deletion.
