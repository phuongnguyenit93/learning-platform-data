# What Is Storage Limitation?

> **Chapter:** Storage and Retention  
> **Module:** `SECURITY_DATA_PROTECTION_PRIVACY` — protecting privacy across the entire personal data lifecycle: purpose specification, collection minimization, transparency, data subject rights, Privacy by Design, sharing governance, retention periods, deletion, and impact assessment.  
> **Focus:** Understanding the **storage limitation** principle and turning it into defensible decisions about **what is kept, why, for how long, in what form, where, under whose control, and what must happen when the need ends**. Do not equate retention with setting a database TTL or clicking a “Delete” button.

## Learning Objectives

After completing this lesson, learners can:

1. Define **storage limitation** and explain how this principle protects individuals from keeping identifiable data for too long, even when collection initially had a valid purpose.
2. Distinguish **storage limitation**, **purpose limitation**, **data minimization**, **security**, **accuracy**, and the **right to erasure**, recognizing that they complement rather than replace one another.
3. Understand that the **necessary retention period** is determined by purpose, obligations, and context, rather than solely by storage cost or technical capability.
4. Design a **retention schedule** containing data, purpose, clock start trigger, end condition, exceptions, action, accountable owner, and evidence.
5. Distinguish **deletion, anonymization, pseudonymization, restricted storage, processing restriction, UI hiding, and backups**, without claiming these states are equivalent.
6. Handle events such as user account closure, course completion, consent withdrawal, contract expiration, data rights requests, and regulatory record-keeping obligations.
7. Apply policies across **databases, object storage, logs, telemetry, queues, caches, search indexes, warehouses, file exports, vendors, and backups**.
8. Design enforcement using **TTLs/deletion jobs, lifecycle policies, approved legal holds, restore controls, tombstones, and idempotency**.
9. Select and record execution evidence at an **appropriate level of assurance**: scheduled, deleted at source, reconciled across copies, and remaining exceptions.
10. Build tests, KPIs, and practical scenarios for an online learning SaaS service.

## 1. Opening Scenario: Data Whose Purpose Has Ended Is Still Retained

A hypothetical online learning platform, **LearningHub**, offers short courses. A learner completes a course, stops using the service, and asks to close their account. The Product team hides the account from the UI. They assume the data has been handled because the user can no longer log in.

However:

- The `learner_profile` table still retains email, phone number, and several attributes that are no longer needed.
- The `lesson_events` table keeps every lesson view for years without a clear purpose or review cycle.
- The warehouse keeps raw event copies for “future analysis”.
- The search index still holds the learner's name and course history.
- CSV report files still sit in an export bucket.
- Crash logs contain tokens or URLs carrying personal data.
- The analytics vendor retains pseudonymous installation IDs and derived data.
- Backups store snapshots on a different cycle from the primary DB.

The fact that **login has been disabled** does not prove that personal data has been deleted or is no longer kept in an identifiable form. Conversely, one cannot conclude that all data must be deleted immediately: there may be specific record-keeping obligations, legitimate disputes, or another grounded processing need.

> **Foundational question:** For each category of data, **does a valid purpose still exist, is identifiable data still necessary for that purpose, and is there a less intrusive measure than keeping the full record?**

Storage limitation is the principle that requires us to answer this question **throughout the lifecycle**, not only when a user clicks “Delete Account”.

## 2. Definition: What Is Storage Limitation?

**Storage limitation** requires that personal data not be kept **in a form that permits identification of individuals for longer than is necessary for the purposes for which the data is processed**, under applicable regulations.

Within the scope of **GDPR, Article 5(1)(e)**, this principle is expressed as keeping personal data in a form permitting identification of data subjects **for no longer than is necessary for the purposes for which the personal data is processed**. The GDPR also sets conditions for certain cases of longer retention, such as processing solely for archiving purposes in the public interest, scientific or historical research, or statistical purposes, in accordance with **Article 89(1)** and subject to appropriate safeguards.

### 2.1. Five Components of the Principle

| Component | Core Question |
| --- | --- |
| **Personal data** | Which field/record/feature/log is in scope? Can it identify or be linked to a person? |
| **Purpose** | For which defined processing purpose is the data being kept? |
| **Necessity** | To fulfill that purpose, is it necessary to keep identifiable data and the current level of granularity? |
| **Duration** | When does the need begin, end, or require re-evaluation? |
| **End-of-life action** | How is deletion, effective anonymization, processing restriction, or retention under an established basis/exception carried out? |

**There is no single universal retention period applicable to all types of data.** “Keep for 30 days”, “7 years”, or “indefinitely” can only be asserted in a concrete context with a clear purpose, obligation, and decision authority.

### 2.2. What Storage Limitation Does **Not** Mean

- It does not mean all personal data must be deleted immediately after collection.
- It does not allow keeping data forever just because it “might be useful in the future”.
- It does not mean data must reside in a specific country.
- It does not prove compliance solely through encryption or access locks.
- It does not automatically make data anonymous by replacing email with a random code.
- It does not mean a single deletion request can instantaneously erase every backup and external copy.
- It is not merely a disk capacity issue: **it is a decision about privacy, purpose, and time**.

## 3. Why Does Keeping Data Too Long Increase Risk?

As data lifetime grows, **the opportunities for data to be used beyond its purpose, combined, exposed, or become inaccurate** also increase.

### 3.1. Impact on Individuals

- Prolonged behavioral profiles enable detailed inferences about habits and preferences.
- Old data may no longer reflect current reality yet still influence decisions.
- A forgotten copy in a backup or export can continue exposing information after the user believes their account was closed.
- Sensitive data, children's data, or old contact details may be misused when personnel with access change.
- Long-term datasets create higher identity linkability than isolated events.
- Exercising individual rights becomes harder once data has spread across many services and vendors.

### 3.2. Impact on the Organization

- Expands incident blast radius and investigation cost during a breach.
- Makes data mapping, erasure reconciliation, and compliance proof difficult.
- Increases storage, backup, recovery, and governance costs.
- Encourages unreviewed reuse of data outside its original purpose.
- Risks violating retention commitments in contracts or policies.
- Creates risk when snapshot restoration resurrects data or permissions that have since changed.

**Conclusion:** Deleting or minimizing data at the right time can be a stronger privacy and security control than merely adding encryption or access controls to data that is no longer needed.

## 4. Distinguishing Storage Limitation from Related Principles

| Principle | Distinct Question | Relationship to Retention |
| --- | --- | --- |
| **Purpose limitation** | What is the data used for, and may it be reused? | When a purpose ends, the need to retain must be revisited. |
| **Data minimization** | Is collecting and keeping that exact amount/granularity needed? | Aggregates may be kept instead of raw events when sufficient for the purpose. |
| **Storage limitation** | How long must data still be kept in identifiable form? | Drives triggers, durations, and end-of-life actions. |
| **Accuracy** | Is the data still accurate or in need of update? | Stale data can mislead; retention duration affects risk. |
| **Integrity & confidentiality** | How is data protected against unauthorized access or modification? | Retained data still needs security, but security does not justify indefinite retention. |
| **Transparency** | How are individuals informed about retention periods or criteria? | The retention schedule must support an understandable notice. |
| **Accountability** | Can policy and execution be demonstrated? | Requires owners, evidence, monitoring, and exception reviews. |
| **Right to erasure** | Under what conditions can an individual request deletion? | May trigger processing earlier than standard retention; subject to statutory exceptions. |

### 4.1. Data Minimization Over Time

Minimization is not just keeping fewer columns. You can reduce:

- **Time:** stop retaining raw events once no longer needed.
- **Granularity:** move from per-second timestamps to daily aggregates.
- **Linkability:** remove unnecessary identifiers.
- **Number of copies:** avoid creating raw copies in every service.
- **Usage rights:** move records from operational zones to restricted storage when a valid basis exists.

### 4.2. Storage Limitation Does Not Replace Collection Basis Assessment

An organization that collects data unlawfully and deletes it after one day does not make the collection lawful. **Purpose, processing conditions, minimization, and storage limitation** must all be satisfied within the scope of applicable law.

## 5. Retention Period Is Not One Number Attached to the Whole System

A **retention period** is the duration for which data is kept under a defined purpose or policy. However, many activities have **different start and end events**.

### 5.1. Examples of Retention Types

| Data Type | Hypothetical Purpose | Required Start Milestone | Required End Milestone |
| --- | --- | --- | --- |
| Active account | Authentication, maintaining learning | Upon account creation | Account closure or condition change per policy |
| Course progress | Resuming study, issuing certificates, valid reporting | Enrollment, completion, or relevant event | Based on academic, contractual, and actual obligations |
| Auth tokens | Maintaining session | Token issuance | Expiration/revocation and cleanup process |
| Raw click events | Analytics under approved purpose | When event is collected | When raw detail is no longer needed |
| Report aggregates | Measuring usage trends | When aggregate is generated | When reporting need or condition ends |
| Invoices/transaction records | Fulfilling transactional and financial obligations | Transaction occurrence or statutory milestone | Per applicable retention obligation, without copying arbitrary year counts |
| Support tickets | Resolving requests/reconciliation | Ticket creation or closure, per policy | When need and assessed preservation duties end |
| Security audit | Detection/investigation, system protection | Event creation | Based on threat model, obligations, and policy |
| Backups | Recovery capability | Snapshot creation | Per backup lifecycle and restore conditions |
| File exports | Delivering reports/fulfilling rights | Artifact creation or delivery | Based on delivery need, rights, and appropriate storage |

**This table does not set statutory retention periods.** Concrete milestones and durations must be approved by the processing activity owner and authorized teams.

### 5.2. One Record Can Serve Multiple Purposes

A learner's email may be used for login, class notifications, and an optional marketing purpose. When the marketing purpose ends, **do not delete the email used for login by default** if a valid processing condition remains; however, copies and marketing flows tied to the ended purpose must stop.

### 5.3. Do Not Use “Wait Until Customer Requests” as the Sole Policy

Storing data indefinitely unless deletion is requested generally cannot substitute for a **predefined and reviewed retention period**. Users may not even know which copies their data has spread to.

## 6. Determining the “Necessary” Retention Duration

A sound retention schedule does not start with “how long do other companies keep it?” but with analyzing **purpose and evidence**.

### 6.1. Questions to Answer

1. Which **purpose** with an established legal/processing condition does the data serve?
2. Does that purpose remain active when the user stops using the service?
3. Is there a **specific statutory or contractual obligation** requiring retention of a record type?
4. Must **identifiable raw data** be kept, or are aggregated figures sufficient?
5. Does it need to stay in **frequently accessed storage** or only in restricted preservation?
6. Can the period extend indefinitely as users generate new activity?
7. Is the data used for high-impact profiling or inference?
8. Does it involve children's data or sensitive groups requiring closer review?
9. When the purpose ends, should we **delete, effectively anonymize, restrict storage, or evaluate an exception**?
10. What mechanism verifies that the decision was executed?

### 6.2. Justifying Why Each Data Group Is Needed

**Unclear:** “Keep all logs to support debugging and product development.”

**Clearer:** “Keep error categories and latency distributions for an approved period to detect per-release regressions; full URLs, tokens, or individual learner click histories are not needed in the final report.”

For detailed data used in security investigations, specify **incident types, detection capabilities, the genuinely needed level of identifiability, and access limits**, rather than slapping a “security” label on every log.

### 6.3. Re-evaluate When Purpose Changes

Using an old report for a new marketing purpose may require reviewing data reuse, processing conditions, and new retention rules. **Do not silently extend retention just because a new product exists.**

## 7. Retention Schedule: An Enforceable Decision Record

A **retention schedule** is an inventory of decisions on how long and how data is handled by category, purpose, system, and obligation. It should serve as the **operational source of truth** for Engineering, Privacy, Data Owners, and Operations.

### 7.1. Required Fields

| Field | Function |
| --- | --- |
| `processing_activity_id` | Links to the processing activity and purpose record. |
| `dataset/data_category` | Identifies fields/records and sensitivity level. |
| `subject_group` | Learners, children, employees, customers, etc. |
| `purpose_id` | Purpose for keeping the data. |
| `lawful_condition_ref` | Applicable processing condition/basis decision. |
| `retention_trigger` | When counting begins, e.g., event or case closure. |
| `duration_or_criteria` | Duration or deterministic criteria. |
| `end_action` | Delete, effectively anonymize, restrict storage, or other decision. |
| `exceptions/legal_hold` | Conditions for longer retention, approval authority, and review. |
| `system_locations` | DB, index, broker, warehouse, vendor, backups. |
| `owner` | Person accountable for the policy. |
| `executor` | Service/job executing the rule. |
| `verification_evidence` | Test results, reconciliation, audit. |
| `review_on_change` | Triggers for re-evaluation. |

### 7.2. Illustrative Schedule Example

| Data | Purpose | Illustrative Trigger | End Action | Decision Points |
| --- | --- | --- | --- | --- |
| Raw interaction events | Approved feature analytics | When event is collected | Delete raw or build appropriate aggregate | Approved raw period; handling still-linkable identifiers |
| In-flight progress | Maintaining learning experience | By enrollment/account status | Review when course/account ends | Certificates, academic obligations, and contracts |
| Support attachments | Ticket resolution | Ticket closure or other policy milestone | Delete attachment when no longer needed | Whether a case/dispute or valid exception exists |
| Security login events | Protection and investigation | When event occurs | Delete when purpose ends | Threat model and related obligations |
| Export artifact | Delivering report to recipient | File creation or delivery | Link expiry and handling of managed file copies | Whether recipient needs to retain under purpose/law |
| Backup snapshots | Data recovery | Snapshot creation time | Delete per backup lifecycle | Restore/tombstones and approved exceptions |

This table avoids arbitrary numbers. In production, **“under review” does not count as an approved retention period**.

### 7.3. Do Not Force One Schedule Across All Tenants If Obligations Differ

A SaaS serving multiple customers and jurisdictions may need schedules matching **data types, legal roles, contracts, and applicable regulations**. Use a shared policy only after verifying it meets every required scope; otherwise split the rules.

## 8. Start Milestones and Retention Calculation

The wrong start milestone can cause data to be deleted prematurely or retained past expiry.

### 8.1. Trigger Types

- **Creation-based:** counted from when the record was created.
- **Event-based:** counted from when an event occurred, e.g., a security access event.
- **Closure-based:** counted from ticket closure or contract termination.
- **Completion-based:** counted from course completion or certificate issuance.
- **Account-lifecycle:** based on account activity or account closure.
- **Supersession-based:** when a value is replaced by a newer value.
- **Review-based:** requires periodic review when a simple fixed duration cannot be set.
- **Legal decision-based:** based on a separately prescribed or assessed milestone.

### 8.2. Example Timeline

~~~text
T0  Learner starts a course
T1  Completes course and receives certificate
T2  Closes account
T3  A specific record-keeping obligation ends (if any)
T4  Retention job verifies no remaining basis to retain
T5  In-scope data is deleted/anonymized or moved to restricted processing
T6  Downstream systems and backups are reconciled per policy
~~~

There is no universal rule that T2 always starts every retention clock. One record type may count from T1 or T3; an analytics copy might not need to survive until T2.

### 8.3. Avoid Indefinite Retention Resets

If every login automatically refreshes the retention clock for all historical events, data may live forever while the account remains active. Define explicit rules: **which records are extended, when, why, and whether extension is genuinely necessary**.

### 8.4. Technical Time Definition

In distributed systems, use standardized timezone-aware/UTC timestamps by convention, documenting effective dates/cutoffs and how daylight saving time and late events are handled. Distinguish `occurred_at`, `ingested_at`, and `last_updated_at`; do not automatically use ingestion timestamps to extend retention when events arrive late.

## 9. Data States That Must Not Be Confused

| State or Action | Meaning | Does Identifiable Data Still Exist? |
| --- | --- | --- |
| **Hide/UI removal** | No longer displayed | Usually still present in the system. |
| **Deactivate/close account** | Stops account usage | Records, backups, and logs may still remain. |
| **Archive** | Moved to another store | Full personal data may still remain intact. |
| **Restrict processing** | Limits permitted operations | Data is typically still retained per scope. |
| **Pseudonymize** | Replaces/hides direct identifiers while preserving conditional linkability | Usually still constitutes personal data. |
| **Encrypt** | Readable only with appropriate decryption capability | Data may still constitute personal data. |
| **Aggregate** | Statistical grouping | May still be re-identifiable in small groups or via linkage. |
| **Anonymize effectively** | Reduces re-identification likelihood to a level meeting applicable standards/assessments | Requires practical assessment; not just renaming fields. |
| **Logical delete/soft delete** | Marked inactive | Data still exists at source; requires retention controls. |
| **Physical/secure delete** | Removes data from managed resources using a defined method | Proven only within the scope of checked resources/backups/copies. |

### 9.1. Soft Delete Is Only an Intermediate State Without a Clear Retention Duty

A `deleted_at` field can be useful for halting active use and scheduling deletion, but without a purge step the system may retain data forever. **Do not record “fully deleted” merely because `deleted_at` is populated.**

### 9.2. Restricted Storage Does Not Make Retention Valid by Itself

Moving data to an `archive_database` with narrow permissions can be a safeguard when a valid basis to retain exists, **not a way to bypass storage limitation**. It still requires purpose, duration, review, and end action.

### 9.3. Anonymization Must Account for Linkability

Keeping the same installation ID across years while dropping email does not automatically create anonymity; rare courses and granular timestamps can allow re-identification. An anonymization approach may require evaluating small-cell thresholds, auxiliary data, and irreversibility in the real context.

## 10. Exceptions and Reasons for Longer Retention: Must Not Be Self-Invented

There are cases where data must be kept beyond day-to-day feature needs, such as **statutory retention obligations, valid legal claims/disputes, archiving/research/statistical activities under prescribed conditions**, or another separately justified purpose.

### 10.1. Distinguishing Exceptions by Decision Source

| Need | Questions to Clarify |
| --- | --- |
| **Statutory obligation** | Which legal instrument, which record type, scope, start milestone, and duration under which rule? |
| **Dispute or legal hold** | Which matter, which authority, which data needs preservation, and when is it reviewed? |
| **Security/investigation** | Which threat/task, which detailed data is needed, and what duration is justified? |
| **Research/statistics** | Which processing conditions, can data be anonymized/minimized, and what safeguards apply? |
| **Contract and service delivery** | Which active obligations remain, and does data need to be identifiable? |
| **Audit/accountability** | Which decision evidence is needed, and can metadata replace payloads? |

### 10.2. GDPR Does Not Allow “Research” as an Indefinite Retention Label

GDPR Article 5(1)(e) provides for longer storage for certain purposes **subject to conditions and appropriate safeguards**, linked with Article 89(1). One must not conclude that adding a “research” dashboard allows all data to be kept forever.

### 10.3. Do Not Confuse Contractual Retention with All Statutory Obligations

A customer may request a custom data retention policy; the organization must assess its compliance with law, purpose, and party roles. A clause saying “customer wants indefinite storage” does not automatically legalize every operation or waive individual rights where applicable.

### 10.4. Legal Holds Must Have a Lifecycle

A `legal_hold=true` flag that anyone can toggle and no one ever reviews can become a permanent retention channel. It requires **case reference, scope, authorized owner, review schedule, release condition, and audit**.

## 11. Right to Erasure and Storage Limitation Are Related but Not Identical

Storage limitation is a **proactive, continuous** principle. The right to erasure is a mechanism by which individuals may request processing actions under law in specific circumstances.

### 11.1. Three Scenarios to Distinguish

**Scenario A — Automatic retention expiration:** no one requested deletion, yet the data has exceeded its need and approved period. The system must execute the end-of-life action.

**Scenario B — User requests deletion:** requires verification, determining rights, scope, copies, and statutory exceptions. The outcome may differ from the default retention period.

**Scenario C — Withdrawal of consent for analytics:** requires stopping processing based on the withdrawn consent within applicable scope; previously processed data and activities with independent legal bases must be evaluated separately. **Do not automatically assume all account data must be deleted.**

### 11.2. Self-Service “Delete Account” Is Not Necessarily a Complete DSAR

An account deletion button may disable login and trigger operational data cleanup. If a user exercises statutory rights, additional verification, scope determination, formal response, and evidence may be required. **Do not claim all rights are fulfilled solely from UI state.**

### 11.3. Other People's Data

A support ticket or group assignment may contain data belonging to multiple individuals. When handling one person's request, avoid deleting or improperly disclosing another person's data; design record/object-level scoping aligned with applicable law.

## 12. Retention Lifecycle Architecture: Many Places, Many Responsibilities

~~~mermaid
flowchart LR
    UI["Web / Mobile / Admin"] --> API["Application API"]
    API --> PRIMARY[("Primary DB")]
    API --> OBJ[("Object Storage / Exports")]
    API --> LOG["Operational / Security Logs"]
    API --> BROKER["Queue / Event Broker"]
    PRIMARY --> REP[("Replica / Search Index")]
    PRIMARY --> BAK[("Backups / Snapshots")]
    BROKER --> WH[("Warehouse / Feature Store")]
    BROKER --> VEN["Approved Vendor"]
    POL["Retention Schedule<br/>Purpose + Criteria"] --> ORCH["Retention Orchestrator"]
    LEG["Legal Hold / Exception Registry"] --> ORCH
    ORCH --> PRIMARY
    ORCH --> OBJ
    ORCH --> LOG
    ORCH --> BROKER
    ORCH --> REP
    ORCH --> WH
    ORCH --> VEN
    ORCH --> BAK
    ORCH --> AUD[("Minimal Evidence + Reconciliation")]
    AUD --> REV["Review / Incident / Rights Workflow"]
~~~

The diagram shows that no single `DELETE FROM users` operation automatically covers all copies. Each system needs **a retention/end-action mechanism, an operator, access controls, and a verification method**.

### 12.1. Not Every Location Can Be Deleted via the Same API

- Database: delete or update data per policy and constraints.
- Object storage: lifecycle/expiry and versioned object cleanup.
- Queue/DLQ: TTL, replay handling, message expiration.
- Warehouse: scheduled purge, partition retention, derived data.
- Logs: TTL/index lifecycle and eliminating unnecessary data at source.
- Search index: delete/update propagation.
- Vendor: scoped instructions and outcome reconciliation.
- Backup: snapshot retention and post-restore state protection.

### 12.2. Do Not Let Evidence Become a Full Copy

To prove data cleanup, you typically need **dataset, policy, counts/target reference, timestamp, outcome, and exceptions**, rather than copying all PII back into audit logs.

## 13. Retention Policy-as-Code: An Example Without Arbitrary Durations

A retention policy can be represented as versioned configuration approved prior to enforcement.

~~~yaml
retention_policy:
  policy_id: learner_event_retention
  version: "2026.11"
  processing_activity_id: optional_product_analytics
  purpose_id: feature_usage_measurement

  data:
    sources:
      - client_analytics_collector
      - event_broker
      - analytics_warehouse
    classification: PERSONAL_DATA_WHILE_LINKABLE
    permitted_fields:
      - event_category
      - occurred_at
      - approved_subject_reference

  clock:
    trigger: event_occurred_at
    timezone: UTC
    duration_ref: APPROVED_DURATION_REQUIRED
    late_event_policy_ref: APPROVED_LATE_EVENT_RULE_REQUIRED

  end_of_life:
    raw_events: DELETE_AFTER_APPROVED_PERIOD
    derived_aggregates: SEPARATE_ASSESSMENT_REQUIRED
    linkable_identifiers: REMOVE_WHEN_NOT_NEEDED
    legal_hold_check: REQUIRED
    vendor_instruction: REQUIRED_IF_VENDOR_RECEIVED_DATA

  execution:
    job_owner: analytics_data_platform
    deny_unreviewed_extension: true
    idempotent_task: true
    failed_delete_retry: true
    tombstone_or_deny_reingestion: REQUIRED
    reconciliation: REQUIRED

  governance:
    approved_by_ref: APPROVED_OWNER_REQUIRED
    applicable_legal_review_ref: REVIEW_REQUIRED
    review_on:
      - new_purpose
      - new_vendor
      - new_identifier
      - new_data_source
      - retention_extension
      - legal_requirement_change

  evidence:
    record_policy_version: true
    record_per_target_outcome: true
    avoid_full_personal_payload: true
~~~

Values like `APPROVED_*` and `REQUIRED` are **decision placeholders**, not a finished policy. Never auto-deploy a policy without verified durations and authority.

### 13.1. Separate Retention for Sources and Derived Outputs

Raw clickstreams may not need to be retained as long as aggregated metrics. However, if aggregates rely on very small groups or contain linkable IDs, they may still be personal data and require their own policy.

### 13.2. Avoid “Automatic Policy Inheritance”

A new schema or purpose must not unconditionally inherit the longest retention period in the system. **Keep the minimum required for the purpose**, rather than defaulting to the longest period for reuse convenience.

## 14. Enforcing Retention in the Database

One technical implementation approach is storing a **policy-computed expiration timestamp** in the data or computing it from trusted milestones; a job then executes deletion when conditions are met.

### 14.1. Illustrative SQL Example

~~~sql
CREATE TABLE optional_analytics_event (
    tenant_id uuid NOT NULL,
    event_id uuid NOT NULL,
    subject_ref uuid,
    occurred_at timestamptz NOT NULL,
    expires_at timestamptz NOT NULL,
    purpose_id text NOT NULL,
    retention_policy_version text NOT NULL,
    PRIMARY KEY (tenant_id, event_id)
);

CREATE INDEX optional_event_expiry_idx
    ON optional_analytics_event (expires_at);

-- Candidate query only; does not yet check legal holds,
-- independent purposes, or execution task permissions.
SELECT tenant_id, event_id
FROM optional_analytics_event
WHERE expires_at <= now()
ORDER BY expires_at
LIMIT 500;
~~~

**Do not run bulk DELETEs in production based solely on this snippet.** You must check rules, tenant scope, authorized exceptions, consistency, lock impact, and downstream handling.

### 14.2. Execution Job Pseudocode

~~~text
function processRetentionBatch(now):
    candidates = findExpiredRecords(limit = approvedBatchSize)

    for record in candidates:
        policy = loadVersionedPolicy(record.retentionPolicyVersion)

        if policy is missing or expiredDecisionIsAmbiguous(record, policy):
            quarantineForReview(record.reference)
            continue

        if hasApprovedLegalHold(record.reference, now):
            markRestrictedAndScheduleHoldReview(record.reference)
            continue

        if otherApprovedPurposeStillRequiresThisData(record.reference):
            applyPurposeSpecificRestrictionOrDecomposition(record)
            continue

        result = executeApprovedEndOfLifeAction(record, policy)

        persistMinimalOutcome(
            record.reference,
            policy.version,
            result,
            timestamp = now
        )

        publishIdempotentDownstreamTaskIfNeeded(record, result)
~~~

This pseudocode **illustrates decision logic**, not a complete algorithm. Multi-purpose checks require pre-designed data models and policies, rather than merely trusting a `still_needed=true` flag from a caller.

### 14.3. Partitions and TTL

Time-based partitioning or database TTLs can enable fast cleanup, but require evaluating:

- Is there data under legal hold or another valid purpose in the same partition?
- Which timestamp drives the retention clock?
- Are there external indexes, search stores, warehouses, or backups?
- When dropping a partition, are recovery, audit, and derived-data handling in place?
- What latency or eventual deletion semantics does the TTL engine have?

**TTL is an enforcement tool, not a retention decision.**

## 15. Object Storage, File Exports, and Attachments

A course may involve submission files, images, certificates, CSV reports, PDFs, and verification documents. They do not live in standard relational tables yet still belong to the retention lifecycle.

### 15.1. Questions for Every Object

- For what purpose was the file created?
- Whose personal information does it contain?
- In which bucket, prefix, and version is it stored?
- What are the current download and sharing permissions?
- Are object versioning, cross-region replication, or object lock enabled?
- Does a lifecycle rule delete both the current object and **noncurrent versions**?
- Are temporary, preview, or thumbnail files stored in another service?
- Were links or email attachments sent externally?
- Is there end-action evidence commensurate with control boundaries?

### 15.2. Expired Links Differ from Deleted Files

An expired signed URL may block new downloads via that path, yet **the object still exists** until lifecycle/cleanup processes it. Conversely, deleting an object from the system does not automatically delete copies already downloaded.

### 15.3. Do Not Hide Raw Data Inside “Aggregated” Files

An XLSX file may contain hidden sheets or pivot caches with personal data. A visually redacted PDF may still contain underlying text. **Inspect file structure** before retaining or sharing, rather than relying only on visual appearance.

## 16. Logs, Telemetry, and Hard-to-See Copies

Primary data retention may work properly while logs still retain unnecessary PII.

### 16.1. Common Sources

| Source | Personal Data That May Appear | Controls |
| --- | --- | --- |
| Gateway/access logs | IP, user-agent, path, identifiers | Route templates, metadata reduction, appropriate TTL |
| App error logs | Tokens, emails, query strings, bodies | Pre-log sanitization, schema allowlists |
| Audit logs | Actor ref, resource ref, action | Log only what accountability needs, separate access and retention |
| Analytics SDK | Installation ID, UI events, device metadata | Separate purposes, minimal collection, buffer lifecycle |
| Crash monitoring | Stack traces, breadcrumbs, form inputs | Disable unnecessary autocapture, scrub at source |
| Security tooling | Access events, risk signals | Threat model, restricted roles, justified retention |
| Queue/DLQ | Message payloads, retries, failed events | Avoid stuffing full profiles, TTL, replay permissions |
| Notebook/debug | Dataframes, cell outputs, caches | Synthetic data, governed environments, cleanup |
| CI/CD artifacts | Test reports/logs with misconfigured production data | Avoid raw personal data when unnecessary |

### 16.2. “Deleting Logs to Reduce Risk” Also Requires Checking Obligations

Some logs are needed for security investigations, compliance duties, or audits. Do not delete arbitrarily when valid preservation processes exist. Maintain **purpose and retention by log category**, rather than keeping all logs for the longest period or wiping all with one switch.

### 16.3. Full Payloads Are Not Needed to Prove Deletion

A deletion audit usually only needs **policy version, protected target reference, action, outcome, timestamp, and exceptions**. Logging the entire deleted record contradicts minimization.

## 17. Queues, Caches, Search Indexes, and Event Replay

In distributed systems, data can survive longer than expected along secondary paths.

### 17.1. Late-Arriving Event Example

~~~text
Day 1: Event E is generated on device while offline
Day 4: User changes analytics preference
Day 6: Device resends E when network returns
Day 7: Event enters queue and retries
Day 9: Consumer finally processes E
~~~

When calculating retention, determine whether time runs from **event occurrence**, **system ingestion**, or another approved milestone. An unexamined calculation can keep data longer due to offline caching or retries.

### 17.2. Common Secondary System Paths

- Application cache holding deleted profiles.
- Search index retaining names/emails due to sync lag.
- Retry queue replaying old events.
- Dead-letter queue holding raw messages indefinitely.
- Unrefreshed materialized views.
- CDNs or preview caches retaining old files.
- Feature stores holding inferred data.
- Consumers creating new copies from event replay.

### 17.3. Tombstones and Preventing Resurrection

A deletion event or **tombstone** can help downstream systems know a record should not be recreated from old events. However, a tombstone itself may be linkable data; keep it minimal, purposeful, time-bounded, and access-restricted.

### 17.4. Eventual Consistency and Evidence

A primary deletion may propagate to indexes/warehouses after a delay. Define **appropriate internal SLOs or contractual commitments**, handle failures and retries, and track per-destination status; do not mark “deleted everywhere” from a primary-only result.

## 18. Backups, Disaster Recovery, and the Restore Problem

Backups serve **resilience/recovery**. They must not become an unbounded archive for data whose purpose has ended.

### 18.1. Backups Differ from Operational Data

- Snapshots may be immutable for a defined cycle.
- Deleting individual records inside a snapshot is not always technically feasible.
- Backups may exist in other regions or via vendors.
- Restoring an old backup can bring back deleted data and past permission/consent states.
- Recovery backups should not be accessed arbitrarily as analytics datasets.

### 18.2. Designing Backup Lifecycle

| Topic | Questions to Answer |
| --- | --- |
| Backup duration | How long are backups kept for DR purposes and applicable obligations? |
| Location | In which countries/regions, and are there additional copies? |
| Access | Who may restore, decrypt, and read the data? |
| Deletability | Can individual records be deleted, or do entire snapshots expire? |
| Preventing reprocessing | Does restore replay newer deletions and withdrawals? |
| Exceptions | Do valid legal holds affect specific snapshots? |
| Verification | Which backup lifecycles, restore drills, logs, and reconciliations exist? |

### 18.3. Restore Must Apply Current Rights State

~~~mermaid
sequenceDiagram
    participant O as Operations
    participant B as Backup Store
    participant R as Restored Environment
    participant P as Retention / Rights Ledger
    participant G as Policy Gate
    O->>B: Select snapshot per runbook
    B-->>R: Restore data into restricted zone
    R->>G: Request reopening service
    G->>P: Reconcile newer deletions, withdrawals, holds, policies
    P-->>G: Newer states and tasks to replay
    G->>R: Apply permissions/expiry/deletions per policy before serving
    R-->>O: Reconciliation results
    O->>G: Review and confirm service opening
~~~

This diagram is an illustrative architecture. Feasibility depends on product and technology. **Do not create an unbounded “delete ledger” containing full personal data** just to govern restores; the ledger itself requires data minimization and its own policy.

### 18.4. Backup Exceptions Do Not Waive All Duties

Technical limits and legal exceptions may apply to immediate deletion in every backup copy; the organization must still **restrict use, access, duration, and ensure no policy-violating resurrection**. Do not say “it's in backups so we keep it forever”.

## 19. Processors and Subprocessors: Retention Does Not Stop at Company Boundaries

When data flows to vendors, retention must be governed across both recipients and relevant subprocessors.

### 19.1. Items Required in Agreements and Instructions

- Processing activities, purposes, and data categories received by the vendor.
- Coverage of **raw data, derived data, logs, caches, and backups**.
- Retention periods or criteria, broken down by category if needed.
- Instructions to stop processing and delete/return upon contract end.
- Mechanisms to execute scoped rights requests.
- Obligations/conditions for subprocessors and recipient changes.
- Handling when law requires retention of specific record groups.
- APIs or processes for task receipt, verification, and outcome reporting.
- Evidence and appropriate audit/review rights.
- Accountability when a vendor fails to act or responds incompletely.

### 19.2. A 202 Response Is Not Deletion

| Status | Provable Meaning |
| --- | --- |
| `REQUESTED` | The organization created the request. |
| `DISPATCHED` | Sent to the vendor channel. |
| `RECEIVED` | Channel acknowledged receipt. |
| `ACCEPTED` | Vendor accepted for processing. |
| `APPLIED_AT_PRIMARY` | Executed on primary source per evidence. |
| `APPLIED_AT_DOWNSTREAM` | Outcomes confirmed at relevant targets. |
| `EXCEPTION_RECORDED` | Assessed exception/retention applies. |
| `VERIFIED_IN_SCOPE` | Reconciliation complete within stated scope and method. |

**HTTP 202 Accepted** is only an API communication signal; it does not prove data has been deleted everywhere.

### 19.3. Exit and Service Termination

Contract termination may trigger **data return, processing cessation, copy deletion, API key revocation, and backup checks** per agreement/law. Do not equate disabling an integration with data disappearing from the vendor.

## 20. Legal Holds and Concurrent Retention Bases

A record may serve both an operational purpose and a specific preservation duty. For example, a transaction record containing a learner's email may still need to be kept under applicable law even after the user closes their account.

### 20.1. Separating Records or Fields by Purpose

If only part of a transaction needs retention, do not keep the full profile, click history, and support threads for that same long period by default. You can:

- Separate transaction records from learning profiles.
- Retain only the fields needed to prove the obligation.
- Restrict access to a dedicated storage area.
- Stop using that data for unrelated marketing or analytics.
- Set separate review triggers/durations.
- Define an end action when the obligation expires.

### 20.2. Minimal Legal Hold Template

~~~yaml
hold_id: HOLD-EXAMPLE-013
case_reference: approved-case-ref
authority_reference: authorized-reviewer-ref
data_scope:
  tenant_ref: school-a
  record_categories:
    - approved_transaction_evidence
    - relevant_support_correspondence
  subject_scope_ref: restricted-subject-ref
reason_category: APPROVED_LEGAL_OR_DISPUTE_BASIS_REQUIRED
created_at: "2026-11-30T04:00:00Z"
review_trigger: ON_CASE_STATUS_CHANGE_OR_APPROVED_INTERVAL
permitted_actions:
  - preserve_for_defined_case
  - restricted_access_for_authorized_review
prohibited_actions:
  - marketing_reuse
  - unrelated_product_analytics
release_conditions_ref: APPROVED_RELEASE_RULE_REQUIRED
evidence_access: restricted
~~~

This is an educational template, **not a valid preservation record**. It requires proper authority, legal conditions, and defined scope—never allow arbitrary hold creation by anyone.

### 20.3. Legal Holds Must Be Reviewed and Released

Once a dispute concludes, a hold should not remain active by default. Workflows should distinguish **`ACTIVE`, `UNDER_REVIEW`, and `RELEASED`**; upon release, re-evaluate remaining applicable retention rules.

## 21. Anonymized, Pseudonymized, and Aggregated Data

An organization may wish to retain statistical knowledge longer than detailed personal records. That requires clear methodology.

### 21.1. Three Data Layers

**Directly identifiable data:** email, phone number, account, name, or identity documents.

**Pseudonymous data:** direct IDs replaced by codes, yet still linkable or identifiable through combinations. Still requires assessment as personal data in relevant contexts.

**Effectively anonymized data in the applicable context:** no longer identifiable by means reasonably likely to be used as evaluated. This goes far beyond deleting an email column.

### 21.2. Re-identification Scenario

A “completion rate by class” report has a class with only one learner. Even without an email, someone knowing the class can infer that person's outcome. Apply **appropriate group thresholds, filter limits, differencing protections, and data reduction**.

### 21.3. Anonymization Is Not a Paperwork Afterthought

If an organization claims data is anonymized, it should document **methodology, assumptions, linkability assessment, tests, and reviews when context changes**. A stable hash across thousands of events does not suffice on its own.

### 21.4. Keeping Statistics Instead of Raw Events

You can compute weekly completions at source, drop detailed events once no longer needed, and retain only aggregated reports for an assessed purpose. This is a valuable data minimization choice, provided **outputs do not inadvertently expose individuals**.

## 22. Privacy by Design: Keeping Less from the Architecture Up

Storage limitation is easiest when systems **do not create unnecessary copies in the first place**.

### 22.1. Early Design Choices

- Do not enable analytics SDKs unnecessary for the feature.
- Do not log full request/response bodies.
- Separate data by purpose instead of an unbounded “user profile” table.
- Use event schema allowlists and minimum granularity.
- Restrict broker destinations and consumers.
- Use aggregated reports instead of raw data exports.
- Design object storage with TTLs and owners from creation.
- Set `expires_at` fields or policy-driven retention metadata where helpful.
- Assign owners and data lineage before vendor integration.
- Build deletion/reconciliation mechanisms before go-live, not after millions of rows exist.

### 22.2. Do Not Build an Unbounded “Data Lake for Future Research”

The possibility that a team might want raw data later is not a sufficiently specific purpose or valid retention justification. Build a **new use-case approval workflow** and reassess needed data rather than hoarding everything just because storage is cheap.

### 22.3. Privacy by Default

For optional data, default choices and processing conditions must be designed appropriately. When a purpose does not require server-side storage of details, process locally, truncate, or avoid collection. However, **local processing does not automatically exempt an activity from data protection obligations**.

## 23. Retention Execution and Reconciliation in Distributed Systems

A retention orchestrator can dispatch tasks to multiple targets, but requires proper state tracking and permissions.

~~~mermaid
sequenceDiagram
    participant POL as Retention Policy
    participant ORC as Orchestrator
    participant DB as Database
    participant IDX as Search / Warehouse
    participant VEN as Vendor
    participant BK as Backup Policy
    participant AUD as Evidence & Reconciliation
    POL->>ORC: Due records + scope + policy version
    ORC->>ORC: Check legal hold and other valid purpose
    alt Allowed to apply end-of-life action
        ORC->>DB: Delete / minimize by approved rule
        DB-->>ORC: Applied at primary
        ORC->>IDX: Propagate scoped action
        IDX-->>ORC: Applied / exception
        ORC->>VEN: Authorized instruction
        VEN-->>ORC: Accepted then applied outcome
        ORC->>BK: Check snapshot lifecycle / restore safeguards
        BK-->>ORC: Policy outcome / exception
        ORC->>AUD: Per-target evidence + open gaps
    else Valid retention hold or unresolved basis
        ORC->>AUD: Restrict and record exception/review
    end
    AUD-->>POL: Review and reconcile without raw payload
~~~

### 23.1. Status per Destination

A task object may look like:

~~~json
{
  "retention_task_id": "RET-EXAMPLE-104",
  "policy_version": "2026.11",
  "subject_scope_ref": "restricted-ref-104",
  "purpose_id": "optional_product_analytics",
  "status": "PARTIALLY_APPLIED",
  "targets": [
    {"system": "primary_events", "outcome": "APPLIED"},
    {"system": "search_index", "outcome": "APPLIED"},
    {"system": "analytics_vendor", "outcome": "ACCEPTED_PENDING"},
    {"system": "backup_lifecycle", "outcome": "POLICY_APPLIES_PENDING_EXPIRY"}
  ],
  "raw_personal_payload_logged": false
}
~~~

This is a synthetic example. `PARTIALLY_APPLIED` must keep the workflow active per policy rather than falsely reporting full success.

### 23.2. Idempotency and Retries

Deletion tasks may retry; avoid uncontrolled duplicate work or data resurrection. Use `task_id` scoped by tenant and version, while preventing tenant A's task from being accessed via tenant B's ID.

### 23.3. Failure Paths

If a vendor temporarily stops responding or a deletion job fails:

- Record explicit `FAILED_RETRYABLE` or `NEEDS_REVIEW` states.
- Retry per policy without unsupervised infinite retries.
- Escalate when thresholds are exceeded.
- Store evidence of completed parts and open items.
- Never substitute “hide in UI” to close the task.

## 24. Retention Boundaries Across Legal Entities and Jurisdictions

Data may be stored or processed across regions. Retention is an obligation spanning copies and recipients within the applicable scope.

### 24.1. Contractual Retention May Differ by Tenant

An institutional customer may have specific learning record retention terms, yet still requires assessing **purpose, statutory conditions, data categories, and roles**. Do not let one tenant's requirement extend retention for all other tenants.

### 24.2. Region Does Not Substitute for Retention

A database in Singapore with a proper TTL does not prove a data warehouse in another region, vendor logs, or backups share that TTL. Data mapping and per-destination checks are required.

### 24.3. Cross-Border Transfers Are Not Solved by Early Deletion

Cross-border transfer conditions are a separate compliance assessment under applicable law. **Shorter retention** reduces risk but does not automatically satisfy transfer, sharing, contractual, or notice duties.

### 24.4. When Multiple Laws Apply

Legal/Privacy must determine data groups, roles, statutory scope, minimum/maximum retention duties or specific exceptions, and conflict-resolution mechanisms. Engineering must not pick “the longest period to be safe”, as that can violate storage limitation for other purposes.

## 25. Retention and User State-Change Events

### 25.1. Account Closure

Determine:

- Data needed to **disable access**.
- Progress/certificate data that may require handling under contract, rights, or exceptions.
- Which marketing profiles/analytics no longer have a processing basis.
- Copies in support tools, indexes, warehouses, and vendors.
- Exports already delivered to recipients and recall limits.
- Minimal evidence needs when resolving the request.

Do not treat `account_status=CLOSED` as proof that data has reached retention expiry.

### 25.2. Consent Changes

If a user withdraws consent for optional analytics, define how collection/processing stops, how existing buffers/queues, historical data, vendors, and statutory retention are handled. Do not mix this with data processed under an independent legal basis.

### 25.3. User Changes Email or Account Details

Old emails may need deletion from unnecessary copies, while certain audit/transaction records follow separate rules. Avoid keeping all historical values forever merely because a table has a `previous_email` column.

### 25.4. User Switches School or Tenant

In multi-tenant SaaS, control and retention may change when a learner switches institutions. Do not automatically copy data from the old tenant to the new tenant without proper authorization/conditions, and do not mix retention duties between the two parties.

## 26. Audits, KPIs, and Retention Evidence

Claiming “the policy has a TTL” does not prove the system deletes the right data. Technical effectiveness and backlog risk must be measured.

### 26.1. Sample Audit Event

~~~json
{
  "retention_action_id": "RET-ACTION-EXAMPLE-209",
  "processing_activity_id": "optional_product_analytics",
  "dataset_ref": "analytics_raw_events",
  "tenant_scope_ref": "school-a",
  "policy_version": "2026.11",
  "action": "DELETE_EXPIRED_RECORDS",
  "trigger": "APPROVED_RETENTION_REACHED",
  "job_started_at": "2026-11-30T02:00:00Z",
  "job_finished_at": "2026-11-30T02:00:30Z",
  "candidate_count": 250,
  "applied_count": 246,
  "held_count": 2,
  "failed_count": 2,
  "outcome": "PARTIAL",
  "evidence_ref": "restricted-reconciliation-ref",
  "full_personal_payload_logged": false
}
~~~

This synthetic record **must not be labeled ALL_DONE**, as two failures and two holds remain. `held_count` must also feed valid reviews rather than implying indefinite retention.

### 26.2. Suggested Operational Metrics

| Metric | Meaning | Pitfall to Avoid |
| --- | --- | --- |
| **% datasets with policy/owner** | Governance coverage | Counting empty/placeholder policies as complete |
| **Overdue unprocessed records** | Retention backlog | Hiding exceptions or miscalculating triggers |
| **Time from overdue to completion** | Execution latency | Equating internal lag with universal legal rules |
| **% downstream reconciled** | Copy coverage | Checking only the primary DB |
| **% vendor tasks still Pending** | Unconfirmed risk | Treating Accepted as Applied |
| **Legal holds overdue for review** | Prevents indefinite preservation | Auto-releasing holds without authority |
| **Tables/logs with unknown retention** | Gaps to resolve | Filling in arbitrary durations |
| **Restore drills passing deletion checks** | Resilience against resurrection | Testing restore without reconciliation |

### 26.3. Do Not Use Metrics as Comprehensive Legal Proof

A “99% jobs successful” rate can mask one sensitive dataset retained indefinitely. Evaluate by **impact level, purpose, data category, and open gaps**, not just aggregate percentages.

## 27. RACI: Who Decides and Who Enforces Retention?

| Deliverable | Suggested A | Suggested R | Consulted |
| --- | --- | --- | --- |
| Retention purpose/need | Processing Owner | Product + Data Owner | Privacy, Legal |
| Statutory obligations and exceptions analysis | Legal/Privacy Owner | Legal + Privacy | Processing Owner |
| Retention schedule approval | Authorized Data/Processing Owner | Data Governance | Legal, Privacy |
| Building TTL/delete rules and data limits | Engineering/Data Platform Owner | Engineering + Platform | Security, Privacy |
| Cleanup of logs, files, caches, and exports | Respective Service Owner | Operations + Engineering | Data Owner |
| Backup and restore controls | Infrastructure Owner | SRE/Platform | Privacy, Security |
| Vendor/processor retention | Vendor Relationship Owner | Vendor Operations | Legal, Privacy |
| Rights request/withdrawal orchestration | Privacy Rights Owner | Rights Team + Service Owners | Legal |
| Legal hold and release | Authorized Legal Owner | Legal Operations | Privacy, Data Owner |
| Testing, evidence, and reconciliation | Control Owner | QA + Engineering + Operations | Privacy |
| Retention failure incident | Incident Owner | Security + Privacy + Service Owners | Legal |

This table is an illustrative coordination model and **does not transfer the organization's legal obligations to an individual employee**. Explicit accountability is needed for every dataset, task, and vendor.

### 27.1. Who Approves Retention Extensions?

Infrastructure operators must not increase TTLs because “disk space is free”, nor should Product retain detailed histories for hypothetical new features. Extensions require corresponding **purpose, basis, impact assessment, owner, and review**.

### 27.2. Executors Should Not Mutate Legal Bases

A job with `DELETE` privileges must not decide on its own which records require dispute preservation. Conversely, Legal approving a hold should not have arbitrary operational write access outside scope.

## 28. End-to-End Storage Limitation Test Matrix

| Scenario | Expected Outcome |
| --- | --- |
| New dataset without policy/owner | Do not auto-assign generic retention; open review / apply appropriate guardrails |
| Raw event past approved deadline | End action runs per rule; not kept just for “later use” |
| Late-arriving event from offline device | Clock follows policy, no infinite reset |
| Same subject with two independent purposes | Handled per purpose without over-deletion or arbitrary retention |
| Analytics consent withdrawn | Stop related processing; assess historical data and vendors |
| User closes account | Separate access revocation from retention/deletion workflows |
| Support ticket closed | Attachments follow approved trigger; exceptions assessed |
| Token expired | No longer usable; stored copies follow appropriate policy |
| DB TTL deleted primary | Search/warehouse/cache/vendor tasks remain reconciled |
| Queue retry carries expired event | Not re-ingested or processed outside policy |
| Consumer replays deleted record | Tombstone/authoritative state prevents resurrection |
| DLQ contains expired raw messages | Cleanup and separate retention operate |
| Object versioning | Old versions and copies handled per lifecycle |
| PDF/CSV export past need | Managed links, artifacts, and copies handled |
| Signed URL expired | Not equated with object deletion |
| Crash log contains email or token | Sanitization and log retention tests catch it |
| Valid legal hold active | No improper purge; access restricted and review scheduled |
| Legal hold released | Re-evaluate retention and run end action |
| Vendor API returns HTTP 202 | Not marked Verified without execution outcome |
| Vendor holds derived data | Policy/reconciliation covers linkability and purpose |
| Backup snapshot expired | Lifecycle runs with appropriate evidence |
| Snapshot restored from before erasure | Does not serve data ended by newer valid decisions |
| Tenant A has different policy from Tenant B | Durations and access do not bleed between tenants |
| Cross-region read replica | Retention/backup and sharing conditions reviewed separately |
| Anonymization pipeline | Re-identification assessed, not just hashing or dropping email |
| Single-learner class aggregate | Not automatically treated as anonymous |
| User requests erasure | Identity/scope/exceptions/reconciliation follow workflow |
| Retention job fails mid-batch | Idempotent retry; never reports ALL_DONE |
| New service logs by default | Data map and policy added before release |
| KPI reports 100% success | Reconciled against data inventory and external copies |
| Retention audit contains raw payload | Prevent logs from creating copies of deleted data |
| Backup contains stale consent | Restore reconciles newer decisions |
| Unclear dispute | Escalate before deleting or keeping; avoid ad-hoc choices |

### 28.1. Invariants to Include in Tests

~~~text
INVARIANT 1:
  Every personal-data store or relevant derived-data store
  has an identified owner, purpose, retention rule and review trigger.

INVARIANT 2:
  Retention is based on approved purpose and obligations,
  not on an unbounded "might be useful later" exception.

INVARIANT 3:
  UI hide, account deactivation, encryption and pseudonymization
  are not automatically treated as erasure or anonymization.

INVARIANT 4:
  A change in event ingestion time or a queue retry does not
  silently extend retention beyond approved policy.

INVARIANT 5:
  A deletion completion claim must be supported by per-target
  evidence or disclose outstanding targets and lawful exceptions.

INVARIANT 6:
  A legal hold has authorized scope and review/release controls;
  it is not a permanent universal bypass.

INVARIANT 7:
  Restoring a snapshot must not automatically reactivate data
  or processing already ended by newer valid decisions.

INVARIANT 8:
  Audit evidence itself is minimized and subject to retention.
~~~

These are **testing principles**, not uniform retention periods or statutory requirements across all organizations.

## 29. Integrated Scenario: Designing Retention for LearningHub

### 29.1. Context

LearningHub operates Web, Mobile, Learning API, Certificate Service, Support Center, Analytics Collector, Search, Warehouse, and vendors. Organizational customers manage learners across multiple tenants. Each function has distinct **purposes, access permissions, and data**.

Initially, the company stated: “Keep all data at least ten years to be safe, unless a user requests deletion.” This policy is **overbroad and disconnected from purposes and copies**.

### 29.2. Step 1 — Separate Data

| Dataset | Purpose | Data Types | Derived Data / Copies |
| --- | --- | --- | --- |
| Account & authentication | Login and account management | Email, status, session metadata | IAM, auth logs |
| Learning progress | Resuming study and academic reporting | Enrollment, completion, grades | Search, warehouse |
| Certificate records | Verifying issued certificates | Identifiers/certificate | PDFs, verification endpoint |
| Support cases | Resolving requests | Email, message content, attachments | Helpdesk vendor, exports |
| Optional analytics | Feature analytics if conditions met | UI events, installation ID | SDK buffer, event broker, vendor |
| Security monitoring | Anomaly detection | IP, auth events, audit refs | SIEM, logs, incident artifacts |
| Transactions | Transactional activity and related duties | Invoices, payment status | Finance system, processor |
| Backups | Recovery | Mixed snapshots | DR copies and archives |

### 29.3. Step 2 — Define Retention Criteria

The team examines each dataset with these questions:

- How long does the purpose remain active?
- Which specific retention obligations must cite authoritative sources?
- Once details are unnecessary, can metrics or less identifiable forms replace them?
- Is the right trigger an event, closure, completion, or account state?
- Which exceptions have approvals and review dates?
- Which copies and vendors require coordinated end actions?
- What evidence shows the rule was executed?

The team **does not invent day/year counts out of habit**; before production, every rule requires an authorized decision.

### 29.4. Step 3 — Design Enforcement Layers

**Learning DB:** schema carries retention metadata or trusted time sources, deleting within approved scope.  
**Analytics:** raw events time-bounded by purpose; independently assessed aggregates generated.  
**Search:** deleted/refreshed from authoritative source; indexes do not retain stale profiles.  
**Object storage:** lifecycle and versioning rules for PDFs, CSVs, and attachments.  
**Logs:** PII reduced at source and TTL applied by log type.  
**Broker/DLQ:** retries/replays prevented from resurrecting data past processing eligibility.  
**Warehouse:** deletion/minimization policies across raw and derived tables.  
**Vendor:** scoped instructions, per-target outcomes, subprocessors, and retention terms.  
**Backup:** snapshot expiration and restore reconciliation.

### 29.5. Step 4 — Learner Account Closure Scenario

Learner `L-24` requests account closure:

1. UI accepts the request without immediately claiming “everything is deleted”.
2. Workflow verifies the requester and active purposes/conditions.
3. Sessions/account access are restricted per procedure.
4. Rights/retention service separates deletable data, data requiring retention under independent grounds, and copies.
5. Optional marketing/analytics are evaluated separately from core learning and security.
6. Orchestrator dispatches approved tasks to DB, index, warehouse, vendors, and object storage.
7. Legal holds/retention exceptions are identified with restricted access.
8. System reconciles `APPLIED`, `PENDING`, and `EXCEPTION` per target.
9. Backups follow lifecycle rules and post-restore safeguards against reprocessing.
10. Learner receives a response **accurate to the verified scope** and applicable legal conditions.

### 29.6. Hypothetical Incident

After a successful primary DB cleanup, LearningHub discovers an ETL job from an old backup re-ingested 20,000 expired learning events into the warehouse.

The response team must not simply re-delete the 20,000 events and mark `SUCCESS`. They must:

- Halt or restrict the ETL pipeline causing resurrection.
- Identify data categories, tenants, purposes, and copies created.
- Assess privacy/processing risk, incident status, and regulatory notification duties.
- Determine why restore/replay bypassed authoritative retention state.
- Fix and test tombstone/reconciliation mechanisms before any replay.
- Audit tasks or vendors that downstream-received the resurrected data.
- Update monitoring, evidence, and runbooks.
- Never claim “deleted everywhere” while targets remain unreconciled.

### 29.7. Illustrative Progress Assessment Table

| Control | Hypothetical Status | Accurate Conclusion |
| --- | --- | --- |
| Retention schedule for operational data | Approved | Rules active within defined scope |
| TTL for raw analytics | PASS in test environment | Still requires production/downstream verification |
| Search index deletion | PASS for defined tests | Evidence exists within test scope |
| Vendor API | ACCEPTED | Insufficient to conclude APPLIED |
| Backup restore | FAIL | Lifecycle cannot be considered complete |
| Legal hold reviews | PENDING | Requires authorized decision and follow-up |
| Audit evidence | Excludes full payload | Avoids creating copies, yet audit still needs retention |
| Warehouse replay guard | Not implemented | Blocker for cross-system deletion claims |

**Key takeaway:** Storage limitation requires **valid purpose, justified duration, designed end actions, and cross-copy evidence**. A successful primary deletion job is insufficient if replay or vendors can still keep the data.

## 30. Hands-On Exercises

### Exercise A — Distinguish Things That Look Like “Deletion”

For each case, explain whether personal data remains, which purposes might remain, and what controls are needed:

1. Setting `account_active=false`.
2. Setting `deleted_at` without purging.
3. Moving profiles to an encrypted archive.
4. Hashing emails while keeping full behavioral history under the same hash.
5. Keeping only completion rates for a class with a single learner.
6. Deleting primary records while leaving the search index intact.
7. Revoking a signed URL while the object stays in the bucket.
8. Vendor returning HTTP 202 to a deletion request.
9. Restoring an old snapshot after deletion.
10. Deleting all raw events while keeping audit logs with full payloads.

### Exercise B — Design a Retention Schedule

A platform has datasets: `learner_profile`, `course_progress`, `lesson_events`, `support_attachments`, `security_login_events`, `certificate_pdf`, `billing_records`.

Build a table containing:

- Purpose.
- Subject group.
- Retention trigger.
- Criteria or duration **requiring approval**.
- Legal/contractual sources to check.
- Granularity reduction / anonymization feasibility.
- End action and exceptions.
- Related data stores and vendors.
- Owner, executor, evidence, and review triggers.

**Do not invent statutory retention year counts.** The exercise evaluates reasoning and decision-record design.

### Exercise C — Reading Task Status

A retention workflow produces:

~~~json
{
  "primary": "APPLIED",
  "search_index": "APPLIED",
  "warehouse": "FAILED_RETRYABLE",
  "vendor": "ACCEPTED",
  "backup": "POLICY_EXCEPTION_PENDING_REVIEW"
}
~~~

Answer:

1. Can you report “deleted everywhere”?
2. Which destination needs retry and what evidence?
3. Which destination has only acknowledged the request?
4. Who has authority to review the backup exception?
5. When may the workflow close under approved criteria?
6. What information should audit retain without creating new raw copies?
7. What tests ensure data does not resurrect on replay?

### Exercise D — Reviewing a Proposal

Product wants to keep all learners' clickstreams and device IDs indefinitely for “future AI development”. Build a critique addressing:

- Whether the purpose is sufficiently specific.
- Re-identification risk.
- Whether synthetic data, sampling, or aggregates could work.
- Rights, consent, and applicable legal conditions.
- Children's or vulnerable-group data.
- Data flows to vendors and other regions.
- Retention criteria, reviews, and end actions.
- Risks in model outputs and embeddings.
- Technical safeguards to prevent unbounded accumulation.

## 31. Storage Limitation Implementation Checklist

### Purpose and Decisions

- [ ] Every personal data category has a defined processing purpose.
- [ ] Assessed whether identifiable data remains necessary for the purpose.
- [ ] “Might be useful in the future” is never used as a basis for indefinite retention.
- [ ] Retention schedule exists by dataset, purpose, subject group, and trigger.
- [ ] Durations/criteria have owners, decision sources, versions, and reviews.
- [ ] Operational, audit, transactional, security, analytics, and backup data are separated.
- [ ] Separate retention duties and authorized exceptions are assessed.
- [ ] When multiple purposes apply, copies are not all extended to the longest duration.

### Data and Engineering

- [ ] Inventory covers primary DB, replicas, search, cache, warehouse, queues, logs, files, backups, and vendors.
- [ ] Clear end actions exist: deletion, effective anonymization, or justified restriction.
- [ ] Soft delete, hiding, deactivation, encryption, or hashing are not treated as completed erasure.
- [ ] TTLs or jobs bind to trusted timestamps and policy versions.
- [ ] Late events, offline buffers, retries, DLQs, and replays do not silently extend retention.
- [ ] Search indexes, derived features, and export artifacts are reconciled.
- [ ] Object lifecycles cover versioning, temporary files, and scoped links.
- [ ] Backup restores do not reactivate changed data or withdrawn consents.
- [ ] Logs and audits minimize PII at source and have separate retention.
- [ ] Monitoring detects failed deletions and overdue unprocessed data.

### Rights, Vendors, and Exceptions

- [ ] Erasure and withdrawal workflows handle nuances appropriately rather than treating all cases identically.
- [ ] Legal holds include case, scope, authority, review schedule, and release conditions.
- [ ] Vendor contracts/instructions cover raw, derived, logs, retention, and subprocessors.
- [ ] `ACCEPTED` is never equated with `APPLIED` or `VERIFIED`.
- [ ] Statutory retention exceptions use restricted access rather than arbitrary retention.
- [ ] On service termination, return/deletion, access revocation, and reconciliation occur.
- [ ] Copies in other regions are governed under applicable retention obligations.
- [ ] Children's/sensitive data and AI usage undergo impact assessments where required.

### Evidence and Quality

- [ ] Per-target outcomes, completed/pending counts, owners, and reviews are tracked.
- [ ] Audits do not copy processed personal records.
- [ ] Negative tests cover stale policies, over-deletion, over-retention, and legal holds.
- [ ] Restore, replay, failover, vendor timeout, and data lineage are tested.
- [ ] Metrics track backlogs, exceptions, and retention policy coverage.
- [ ] Anonymization is verified whenever used as an end action.
- [ ] Change reviews trigger when adding purposes, fields, vendors, regions, or durations.
- [ ] Notices/contracts reflect actual retention and criteria where legally required.
- [ ] “Deleted” claims always state the exact verified scope.

## Guidance References

- **GDPR — Regulation (EU) 2016/679:** [Official text on EUR-Lex](https://eur-lex.europa.eu/eli/reg/2016/679/oj/eng/). Refer to Article 5(1)(e) on storage limitation, Article 5(2) on accountability, Article 17 on the right to erasure within applicable conditions, Article 25 on data protection by design and by default, Article 28 on processors, Article 32 on security of processing, and Article 89(1) on safeguards for specified purposes.
- **European Data Protection Board (EDPB):** [Guidance and documents](https://www.edpb.europa.eu/) on data protection principles, right to erasure, controller–processor roles, and impact assessments when GDPR applies.
- **NIST Privacy Framework:** [NIST documentation](https://www.nist.gov/privacy-framework) for linking data inventory, lifecycle, controls, and privacy risk governance.
- **ISO/IEC 27001 and ISO/IEC 27701:** Reference frameworks/practices on asset management, retention and disposal policies, accountability, data protection, and evidence; verify applicable versions and scope.
- **Technology vendor documentation:** Version-specific docs on TTLs, object lifecycles, backup/replication, queue retention, restore, and deletion semantics. Never infer that one TTL feature covers all copies.
- **Vietnam:** Check the **Personal Data Protection Law No. 91/2025/QH15**, implementing regulations, and sector rules **in force at the time of processing**. Retention/deletion obligations vary by data category, purpose, sector, data subject, and legal entity; never copy a year count from generic examples.

These references are for **educational guidance**, not legal advice for a specific operation. Retention periods and exceptions must be determined based on **actual regulations, organizational roles, purposes, contracts, risks, and individual rights**.

## Key Takeaways

**Storage limitation is the principle of not keeping personal data in an identifiable form for longer than necessary for the processing purposes, except where valid grounds for continued retention apply.** Decide **purpose → needed data → clock trigger → duration/criteria → end action → exceptions → owner → evidence** from the design phase. **UI hiding, account locking, encryption, pseudonymization, or soft delete do not automatically equal erasure or anonymization**; a record deleted from primary storage can still persist in logs, queues, warehouses, vendors, or backups. Design authoritative retention schedules, data-aware TTLs and cleanup, replay/restore controls, legal hold reviews, per-target reconciliation, and honest reporting of verified scope. **Keeping less and keeping it only for the right duration is part of Privacy by Design**, while supporting security, transparency, rights execution, and accountability across the entire data lifecycle.
