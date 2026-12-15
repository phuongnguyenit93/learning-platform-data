# Checking Overdue Data

## 1. Learning objectives

After this lesson, you can:

1. Explain **overdue/expired data** in retention governance and distinguish data *due for review* from data *to be immediately deleted under a verified decision*.
2. Build **retention rules** by data category, purpose, data subject, clock start event, duration/end criterion, and approved exceptions.
3. Design a periodic, event-driven, and tool-supported process for **checking overdue data**: data discovery, expiration calculation, state reconciliation, and remediation of discrepancies.
4. Detect overdue data across **databases, file/object storage, caches, logs, message queues, data warehouses, BI, backups, SaaS, vendors, and AI-derived data**.
5. Distinguish **policy expiration**, **end of purpose**, **data subject rights requests**, **legal holds**, statutory retention duties, and authorized exceptions.
6. Apply **data lineage, deletion propagation, policy versioning, dry-runs, approvals, batched execution, and verification evidence** to reduce both wrongful deletion and over-retention risks.
7. Practice with **candidate-filtering SQL, condition-evaluating JavaScript, YAML policy configuration, JSON events, Mermaid workflows**, test matrices, scenarios, and checklists.
8. Define **KPIs, owners, RACI, alerts, and escalation mechanisms** so checks not only detect overdue data but **remediate it in practice and prevent recurrence**.
9. Connect overdue data checks with **Privacy by Design, minimization, purpose limitation, transparency, data subject rights, and privacy impact assessments**.

> **Core idea:** An old record is not automatically data that must be deleted; conversely, a recent record may already have **no remaining processing purpose**. "Checking overdue data" means comparing **the actual existence of data** against **valid purposes, rules, and retention conditions**, then reaching an explainable and verifiable decision. Counting expired records is only the first step; you must also govern **exceptions, copies, execution, and evidence**.

**Scope:** This lesson belongs to the *Retention and Duration* chapter of the `SECURITY_DATA_PROTECTION_PRIVACY` module on privacy across the entire personal data lifecycle. The durations, schedules, thresholds, and templates in this lesson are **design examples**, not universal statutory deadlines. In Vietnam or other jurisdictions, verify **applicable regulations in force by activity, data category, retention duty, legal role, and authority** before deciding to delete, retain, anonymize, or notify.

## 2. What is "overdue data"?

**Overdue data** in a retention program is data that has passed its **established applicable retention milestone or condition** yet still exists or continues to be processed where it is no longer permitted or necessary. In practice, distinguish these states:

| State | Meaning | Next action |
| --- | --- | --- |
| **Within retention** | Not yet at the appropriate end milestone; purpose and other conditions remain satisfied | Protect, restrict permissions, continue monitoring |
| **Approaching expiry** | Near the end milestone per internal alert threshold | Prepare handling, confirm owner and downstream |
| **Due for review** | Shows signs of reaching a rule limit, requiring verification of conditions/exceptions | Evaluate automatically via rules or route to review |
| **Eligible for expiry disposition** | Policy/law and exclusion criteria verified | Delete, de-identify, archive/restrict per appropriate decision |
| **Overdue unremediated** | Past due and required measures not yet executed/verified | Finding, owner, priority, remediation SLA, and escalation |
| **Retained under exception** | Valid basis/condition for continued storage with clear scope and review date | Restrict use, protect, review periodically |
| **Unknown** | Unknown purpose, retention clock, data source, or retention basis | Open finding; neither bulk-delete nor retain indefinitely |

### 2.1. Simple example

A learning notification service keeps **delivery logs** on a schedule approved by the organization. If the determined milestone is `expires_at=2026-12-01T00:00:00Z`, at that point the log record needs **policy-based disposition evaluation**. However, a valid investigation event, retention duty, or unverified data state may exist; the system should not issue a deletion command merely by comparing two date strings.

### 2.2. Old, unused, and overdue are not the same

- **Old:** created a long time ago.
- **Unused:** rarely or never accessed.
- **Expired:** relevant retention rule/basis has ended.
- **Unnecessary:** no longer needed for a valid purpose.
- **Incorrect:** inaccurate or outdated in content.
- **Orphaned:** lacking an identifiable owner, source, purpose, or relationship.

These properties may overlap, yet **one attribute cannot substitute for all**.

## 3. Why check for overdue data?

Retaining personal data after purpose/conditions end can increase:
- **Exposure risk:** old records can still be accessed, stolen, or exfiltrated.
- **Misuse risk:** old data gets used for unassessed marketing, profiling, or AI training.
- **Harm to data subjects:** outdated records cause flawed decisions affecting learners, parents, or staff.
- **Incident blast radius:** redundant copies expand the number of individuals, systems, and vendors to investigate.
- **Difficulty fulfilling rights:** erasure/restriction requests must hunt through caches, warehouses, backups, SaaS, and AI outputs.
- **Operational cost:** storage, backups, indexing, protection, auditing, and maintenance.
- **Weak accountability:** inability to prove why a record still exists or how far processing went.

Yet **premature deletion** also carries risks: losing data needed for service delivery, statutory obligations, individual rights, authorized investigations, or evidence preservation. A sound process must reduce **both over-retention risk and wrongful deletion risk**.

### 3.1. Balancing principle

**Data minimization** does not mean "delete everything immediately." It requires **keeping data no longer than necessary for applicable purposes and conditions**, while architecting controlled retention with dedicated safeguards where valid obligations or exceptions apply.

## 4. Retention period, retention clock, and disposal action

A complete retention rule is not merely `duration_days=365`.

| Component | Question |
| --- | --- |
| **Data category** | Which type of data and what sensitivity level? |
| **Purpose** | Why is it kept? Are multiple purposes involved? |
| **Record scope** | Record, profile, tenant, individual fields, or entire dataset? |
| **Clock trigger** | Starts from record creation, contract end, last activity, subject's age, or another event? |
| **Duration / criterion** | How long, or which condition marks the end of need? |
| **Expiry computation** | How is the milestone calculated across timezones, events, and versions? |
| **Legal/contractual constraints** | Any retention obligations, exceptions, or other rights? |
| **Disposition** | Delete, verifiably de-identify, restrict/archive, or another action? |
| **Propagation** | How are linked tables, files, caches, logs, vendors, and backups related? |
| **Verification** | How to prove scope-accurate completion? |
| **Accountability** | Owner, approver, evidence store, and next review? |

### 4.1. When does the retention clock start?

Common milestones include:
- `created_at`: when the record was created.
- `updated_at`: when an event authorized to refresh retention genuinely occurred.
- `account_closed_at`: when the account/contract terminated.
- `course_completed_at`: when the course finished.
- `last_service_activity_at`: when a meaningful business action occurred.
- `consent_withdrawn_at`: when consent for a specific purpose was withdrawn.
- `case_closed_at`: when a support case was resolved.
- `contract_terminated_at`: when the vendor relationship ended.
- `legal_hold_released_at`: when a specific preservation duty was lifted, if policy recalculates from that milestone.
- **Specific event/condition** defined in policy.

No single "last modified" timestamp fits all data.

### 4.2. Do not use `updated_at` mechanically

A technical job updating `updated_at` daily can **inadvertently extend retention forever**. The clock trigger must bind to an **accepted business event**, not arbitrary write operations.

## 5. Retention rules by data category and purpose

A learning system might hold:

| Data | Illustrative purpose | Candidate clock trigger | Notes |
| --- | --- | --- | --- |
| Account profile | Service operations | Account/relationship closure | Other obligations present? |
| Learning progress | Display progress and support study | Service end or business event | Avoid turning every page view into a renewal |
| Submissions/grades | Academic assessment | Academic milestone or relationship end | Sector/contract requirements? |
| Transactional email | Notifications/diagnostics | Upon send or case closure | Distinguish payload from error logs |
| Support tickets | Issue resolution and dispute reconciliation | Ticket closure / obligation completion | Attachments and AI summaries |
| Security logs | Security detection/investigation | Event time or incident closure | Minimize raw PII |
| Optional analytics | Experience measurement | Capture / end of purpose / opt-out per conditions | Distinct from marketing |
| Billing/invoices | Payment and related duties | Transaction / accounting period | Do not use arbitrary UI delete schedules |
| Marketing data | Marketing outreach | Appropriate event/choice | Consent and suppression lists |
| Backups | Service recovery | Snapshot time/rotation policy | Restore and deletion rights |
| AI feature vectors | Prediction/study support | Source purpose or model lifecycle | Can link to individuals |

This is an **analytical guide table**, not fixed retention terms. For each type, verify applicable laws, contracts, and real needs.

### 5.1. One table serving multiple purposes

A `users` table stores emails for login, transactional alerts, and marketing. When a user opts out of marketing, **do not assume login emails must be deleted**; equally, never leave their email in marketing exports simply because the account stays active.

Govern **processing scope by purpose**, potentially using separate tables, flags, views, access policies, and downstream pipelines.

## 6. Lifecycle diagram for overdue data discovery

```mermaid
flowchart TD
    A["Register dataset and owner"] --> B["Define purpose, law, and policy"]
    B --> C["Define clock trigger and expiry"]
    C --> D["Scan data and copies on schedule/event"]
    D --> E{"Sufficient metadata, rules, and authority?"}
    E -- "No" --> F["Finding: unclear metadata/policy; escalation"]
    E -- "Yes" --> G{"Milestone reached / conditions ended?"}
    G -- "Not yet" --> H["Retain in scope, schedule review"]
    G -- "Yes" --> I{"Applicable legal hold / exception?"}
    I -- "Undetermined" --> F
    I -- "Yes, verified" --> J["Retain with restriction, log reason, review date"]
    I -- "No" --> K["Create disposal plan and dry-run"]
    K --> L["Check scope / approve by risk tier"]
    L --> M["Execute lawful deletion/anonymization/archival"]
    M --> N["Verify origin + downstream + audit"]
    N --> O{"Sufficient evidence?"}
    O -- "Yes" --> P["Close finding; store minimal evidence"]
    O -- "No" --> Q["Finding stays open, retry/escalation"]
    Q --> N
    F --> D
    J --> D
```

This diagram illustrates a **conceptual workflow**. Never allow automated deletion when conditions are uncertain; equally, never turn an "unknown" state into an **excuse for infinite storage**. Assign an owner, review deadline, and interim risk controls.

## 7. Data layers that must be inventoried

Do not scan only primary application tables. A single record spawns multiple copies:

1. **OLTP databases:** primary tables, history tables, soft-deleted rows, audit columns.
2. **Object storage:** PDFs, videos, attachments, avatars, exports, object versions.
3. **Caches:** Redis, CDN edges, browser/service workers, materialized caches.
4. **Queues:** message brokers, retries, dead-letter queues (DLQs), event replay logs.
5. **Application/access logs:** request metadata, exception stacks, payload debug logs.
6. **Data lakes/warehouses:** ETL snapshots, partitions, staging, temporary tables.
7. **BI/notebooks:** dashboard extracts, CSVs, query results, local notebooks.
8. **Search/vector indexes:** search documents, embeddings, similarity stores.
9. **AI systems:** prompts, completions, summaries, feature stores, feedback, training artifacts.
10. **Backups/replicas/snapshots:** database backups, object versions, DR replicas.
11. **Third-party processors:** CRM, email, support SaaS, payments, analytics, cloud.
12. **Client devices:** offline caches, downloaded files, push notifications.
13. **Support/admin workflows:** screenshots, session recordings, exported diagnostics.
14. **Derived data:** scores, inferred categories, still-linkable aggregated views.
15. **Legacy systems:** unretired systems or migration snapshots.

### 7.1. Data lineage is a prerequisite for complete checks

```mermaid
flowchart LR
    U["Learner"] --> APP["Application"]
    APP --> DB["Profile / progress"]
    APP --> TICKET["Support ticket"]
    DB --> CACHE["Cache"]
    DB --> WH["Warehouse / BI"]
    DB --> OBJ["Files / exports"]
    DB --> BK["Backups"]
    DB --> AI["Features/embeddings/AI output"]
    TICKET --> SAAS["SaaS / subprocessor"]
    APP --> LOG["Logs / telemetry"]
    P["Retention policies + lineage"] -.-> DB
    P -.-> WH
    P -.-> OBJ
    P -.-> AI
    P -.-> SAAS
    P -.-> LOG
```

When checking overdue status on a source record, determine whether copies **serve separate valid purposes or merely duplicate the old purpose**, who owns them, and where deletion/restriction must apply.

### 7.2. "Not found" does not mean "does not exist"

If SaaS tools or notebooks are not integrated into scans, never report **100% of data checked** based solely on visible databases. Report verified coverage alongside explicit gaps.

## 8. Minimal metadata for an auditable record

A record supporting retention automation may require:

| Field | Meaning |
| --- | --- |
| `record_ref` | Traceable reference identifier |
| `subject_ref` / `tenant_ref` | Subject and tenant scoping where required |
| `data_category` | Data classification |
| `purpose_refs` | Assessed processing purposes |
| `policy_id` / `policy_version` | Applicable rule |
| `clock_event_type` | Event starting retention clock |
| `clock_event_at` | Trusted event timestamp |
| `expires_at` | Milestone computed from assessed policy |
| `processing_state` | Active/restricted/pending_disposal/deleted, etc. |
| `legal_hold_refs` | Authoritative holds/exceptions |
| `lineage_refs` | Related copies and recipients |
| `owner_ref` | Responsible person/unit |
| `last_reviewed_at` | Last evaluation timestamp |
| `disposition_ref` | Disposition decision and evidence |

**This is not a mandatory list under all laws**, only architectural guidance. Storing additional identifiers for auditing still demands **access, purpose, and retention limits**.

### 8.1. Bad metadata produces bad decisions

A stored `expires_at` is not self-validating. Know which clock, policy, and purpose computed it, and whether business changes require recalculation.

### 8.2. Checking retention does not require copying full profiles

Scanning workers usually need only **record IDs, policy refs, statuses, and date fields**, without reading names, ID numbers, coursework, or chat transcripts.

## 9. Retention policies must be versioned and authoritative

A useful configuration schema includes:
- `policy_id` and `version`.
- `effective_from` and `effective_to` where applicable.
- Dataset, purpose, category, and tenant/jurisdiction scope.
- Clock triggers, conditions, and calculation logic.
- Disposal actions and exception handling.
- Owners and authorized approvers.
- Review cadence and re-evaluation triggers.
- Links to vetted statutory/contractual obligations.
- Migration plans when policies change.
- Implementation/testing evidence.

### 9.1. When a new policy is shorter than the old one

Do not recalculate and **immediately delete millions of records** without checking:
1. Does the policy apply retroactively to existing data?
2. Are preservation duties or legal holds active?
3. Are purposes and data categories accurately classified?
4. Are downstream systems synchronized?
5. What legal notices or procedures apply?
6. Are dry-runs, process rollbacks, and owner approvals in place?

Keeping data indefinitely under the old policy is not the default answer either. Execute a **controlled transition plan**.

### 9.2. When a new policy is longer

Valid **justification and conditions for extended storage** are required. Never edit configuration files to retroactively legitimize data whose purpose ended or that was collected under earlier notices.

## 10. Calculating expiry dates: do not blindly add days

### 10.1. Error-prone scenarios

- Does "one year after creation" mean **12 calendar months** or **365 days**?
- What date results from adding one month to the end of a month?
- Does the clock start at course completion or certificate issuance?
- Is the source timestamp in UTC or local time?
- Does a late event arriving after batch processing shift the clock?
- When a record is edited, should the clock reset?
- Which date/time boundary shift occurs across timezone transitions?
- Do holidays/weekends affect statutory deadlines?
- Do multiple policies apply by jurisdiction and activity type?
- Once a hold is lifted, must the clock be recalculated?

### 10.2. Sufficiently clear definitions

Illustrative internal rule:

> "Retain email delivery error metadata for 30 days **from the timestamp the delivery attempt event occurred**, normalized to UTC. After expiration and absent a valid hold, generate deletion candidates. Do not reset duration merely due to retry status updates. Execution schedule and handling thresholds follow operational SLAs."

The **30-day figure is purely illustrative**, not a general rule. Establish genuine business and legal criteria before adoption.

### 10.3. Timestamps require trusted sources

In server-side workers, use managed UTC clocks and avoid trusting client-supplied `expires_at` values. If databases and workers drift, define an **authoritative time source** and reconciliation method.

## 11. Each purpose may have a different retention limit

An email address may appear in:
- Account login tables.
- Transactional alert systems.
- Optional marketing lists.
- Support tickets.
- Login security logs.
- Identifiable analytics reports.

**Do not merge retention solely by the column name `email`.** Evaluate **each copy, activity, purpose, and obligation**.

### 11.1. Purpose ends before the scheduled expiry

Suppose a company sunsets an analytics feature while the policy states "retain events for 12 months." Ending the purpose can render the data **unnecessary earlier than scheduled**, absent other retention conditions. Evaluate end-of-purpose events and handle accordingly.

### 11.2. Another purpose does not grant automatic reuse

If data must be kept to resolve disputes, that **does not permit reusing it for marketing or AI training**. Segregate access permissions and restrict processing.

### 11.3. Do not keep an entire table just because one column is required

If transaction IDs must remain under a standalone obligation, consider **splitting records, field reduction, tokenization, or purpose-based retention models**, rather than keeping full profiles and personal notes.

## 12. Distinguishing legal holds, operational holds, and policy exceptions

### 12.1. Legal hold

An authoritative preservation mandate triggered by litigation, formal proceedings, or statutory obligations. Never classify every ticket that "might sue" as an indefinite legal hold.

### 12.2. Operational hold

Temporary preservation may be needed for **incident response, recovery, data reconciliation, or authorized investigations**, with an owner and fixed boundaries. Such holds do not constitute blanket legal grounds to keep unrelated data out of purpose.

### 12.3. Approved exception

For instance, a service needs transition time to migrate high volumes onto a new deletion mechanism. This is a **governed remediation gap**, not an infinite extension of an expired retention rule.

### 12.4. Critical hold metadata

| Attribute | Example meaning |
| --- | --- |
| `hold_ref` | Exception identifier |
| `hold_type` | Legal/operational/exception |
| `case_ref` | Case and scope |
| `authorized_by` | Confirming authority |
| `purpose_and_basis_ref` | Evaluated rationale/conditions |
| `affected_records_ref` | Involved record set |
| `started_at` | Effective timestamp |
| `review_due_at` | Next review schedule |
| `release_condition` | Criteria for lifting |
| `allowed_operations` | Strictly operations needed for the hold |
| `evidence_ref` | Proof in trusted ledger |

### 12.5. Avoid under-deletion and over-retention

A hold covering **one financial transaction** does not automatically freeze the whole account, all coursework, and every classmate. **Relevant scope** requires authorized confirmation.

## 13. How should conflicting rules be resolved?

A record may simultaneously fall under:
- Business retention limit.
- Statutory preservation obligation.
- Legal hold.
- Individual erasure request.
- Data subject restriction of processing.
- Vendor contract duration.
- Children's/sensitive data rules.
- Backup/recovery rules.

### 13.1. Never apply "pick the latest date" universally

Taking `max(expiry_dates)` can extend **fields/purposes no longer allowed**. Taking `min(expiry_dates)` can wipe data required for valid obligations.

Follow these steps:
1. Classify data and each processing activity.
2. Verify **mandatory retention duties** and scope-narrowing options.
3. Identify which purposes ended and must stop.
4. Separate fields/copies or use a **restricted archive** where appropriate.
5. Escalate unclear conflicts to owners/privacy/legal for review.
6. Record the decision and re-evaluation timestamp.

### 13.2. Uncertain cases

Do not blindly delete data showing signs of a retention duty, yet **never retain indefinitely without review dates**. Apply interim measures: block unnecessary business access, restrict exports, open a finding, and enforce review deadlines.

## 14. Reaching expiry is not always an instant deletion action

Depending on the activity, options include:

| Action | Meaning | When considered |
| --- | --- | --- |
| **Hard delete** | Remove records from active systems as technically feasible | Data expired, no retention conditions left |
| **Secure disposal** | Delete/destroy per procedure, including applicable media | Devices, objects, or copies requiring handling |
| **Anonymization** | Transform so data no longer relates to individuals per practical criteria and context | Statistics suffice and criteria can be rigorously met |
| **Pseudonymization** | Reduce direct identifiability while remaining linkable | Safeguard, **not equivalent to complete deletion/anonymization** |
| **Restricted archive** | Keep due to evaluated obligation, strictly limit use | Active statutory retention duty |
| **Erase field/part** | Remove only unneeded fields | Partial record still serves a valid purpose |
| **Suppress processing** | Halt specific purpose/subject processing | Restriction needed pending deletion decision |
| **Quarantine for review** | Restrict operations when conditions are unclear | Missing metadata / undetermined hold |

### 14.1. Soft delete is not data erasure

Setting `deleted_at` merely hides rows from UIs if the database keeps PII. Determine:
- Under which purpose is data kept during soft delete?
- When does actual hard delete/anonymization occur?
- Can internal APIs still read the record?
- Do rows remain in backups/warehouses/indexes?
- Are commensurate protections and subject rights in place?

### 14.2. Archives are not infinite vaults

An `archive_users` table still processes personal data. It requires an **owner, purpose, access controls, duration or end criteria, overdue checks, and deletion mechanics**.

## 15. Designing systematic scan cycles rather than ad-hoc intuition

A checking program spans four activity modes:

1. **Scheduled scan:** periodic candidate sweeps.
2. **Event-driven evaluation:** checks triggered by account closure, ticket completion, consent withdrawal, or case resolution.
3. **Policy-change backfill:** recomputing eligibility when approved rules change, gated by dry-run and approval.
4. **On-demand investigation:** ad-hoc checks for subject rights requests, incidents, audits, or complaints.

### 15.1. The same record may be evaluated multiple times

Workers must be **idempotent**, carrying job/evaluation IDs and state tracking to prevent repeated deletes causing cascading errors. If a job retries, track exactly which step each record reached.

### 15.2. Batch size and rate limiting

Never run a massive unqualified `DELETE` on production without checking:
- Expected row counts.
- Table/replica lock impact.
- Cascades and foreign keys.
- Operations and backup impact.
- Rollback/error recovery paths.
- Outbound vendor impact.
- SLA and retry monitoring.

Controlled batching separates **discovery, decision, execution, and verification**.

## 16. Per-dataset checking cycle

```mermaid
flowchart TD
    A["Scheduler / trigger"] --> B["Fetch policy version and owner"]
    B --> C["Select data scope and trusted time"]
    C --> D["Scan metadata, identify candidates"]
    D --> E["Compare clock, purpose, and permissions"]
    E --> F{"Metadata trustworthy?"}
    F -- "No" --> G["Open finding; require remediation/investigation"]
    F -- "Yes" --> H{"Valid hold/exception?"}
    H -- "Yes" --> I["Retain restricted; schedule review"]
    H -- "No" --> J["Dry-run and impact simulation"]
    J --> K["Approval / policy-governed automated gate"]
    K --> L["Execute within exact scope"]
    L --> M["Verify origin + downstream"]
    M --> N{"Passed?"}
    N -- "No" --> O["Retry/escalation, keep finding open"]
    N -- "Yes" --> P["Record result and minimal evidence"]
    O --> M
```

### 16.1. Why require dry-runs?

Dry-runs estimate:
- How many records are affected.
- Which data groups, users, or tenants are impacted.
- Whether records remain in active use or under hold.
- Cascading dependencies.
- Which copies/vendors will receive commands.
- Whether the policy version matches scope.

A dry-run is solely a **validation step**, not proof of data deletion.

## 17. Classifying scan outcomes

| Illustrative result code | Interpretation | Handling |
| --- | --- | --- |
| `NOT_DUE` | Not yet due | Monitor on next cycle |
| `DUE_ELIGIBLE` | Past due, permissible conditions verified | Queue into disposal plan |
| `BLOCKED_BY_LEGAL_HOLD` | Valid hold active | Restrict processing; review hold |
| `BLOCKED_BY_RETENTION_DUTY` | Standalone preservation duty | Isolate retained data scope |
| `PURPOSE_CONFLICT` | Unresolved multi-purpose conditions | Privacy/data owner review |
| `UNKNOWN_POLICY` | Valid rule undetermined | Investigate; no auto-delete |
| `MISSING_CLOCK_EVENT` | Missing trusted clock trigger | Verify source |
| `INVALID_TIMESTAMP` | Malformed or invalid time | Block auto-decision, fix data |
| `DOWNSTREAM_PENDING` | Origin handled, copies unverified | Keep finding open |
| `DISPOSITION_FAILED` | Deletion/disposal/anonymization failed | Controlled retry, escalation |
| `VERIFIED_COMPLETED` | Scope and outcomes verified | Close per process |

### 17.1. Do not equate "blocked" with "no issue"

`BLOCKED_BY_LEGAL_HOLD` may be valid, yet if the hold lacks an owner or missed its review date, that **exception itself** warrants its own finding.

### 17.2. Prioritize "unknown policy" findings

If a bucket stores sensitive data without known retention, do not treat it as "exempt from scanning." It needs **inventory, an owner, disposition rules, and interim access tightening**.

## 18. SQL candidate discovery: `SELECT` only, not `DELETE`

Illustrative **PostgreSQL** example assuming a `retained_records` table with:
- `record_ref`, `tenant_ref`, `data_category`.
- `expires_at` as `timestamptz`.
- `processing_state`, `policy_version`.
- `legal_hold_active` as boolean.
- `restriction_review_pending` as boolean.

Candidate query:

```sql
-- Illustrative PostgreSQL: candidate detection only, no deletion.
-- :as_of_utc and :batch_size are application parameters.
SELECT
    r.record_ref,
    r.tenant_ref,
    r.data_category,
    r.policy_version,
    r.expires_at
FROM retained_records AS r
WHERE r.processing_state = 'active'
  AND r.expires_at IS NOT NULL
  AND r.expires_at <= CAST(:as_of_utc AS timestamptz)
  AND r.legal_hold_active IS FALSE
  AND r.restriction_review_pending IS FALSE
ORDER BY r.expires_at ASC, r.record_ref ASC
LIMIT :batch_size;
```

### 18.1. This query is **not** a production delete gate

Even if 1,000 rows return, you must:
- Verify `expires_at` reflects accurate purposes/policies/clocks.
- Verify hold and statutory states from authoritative sources.
- Inspect copies, cascades, and multi-subject relationships.
- Confirm the policy remains current and covers retroactive scope.
- Check individual rights constraints and active requests.
- Pin snapshots/transactions or re-verify eligibility at execution.
- Record scoped IDs and checksums/counts without exporting full PII.
- Enforce risk-based authorization and approval gates.

### 18.2. `NULL` never means "no hold"

`IS FALSE` differs from `COALESCE(legal_hold_active, FALSE)`. Here, `NULL` means **undetermined** and must never enter auto-delete. Route missing metadata to investigation.

### 18.3. Queries should avoid returning excess PII

Discovery jobs normally need IDs, timestamps, policies, and categories—**never `SELECT *`, names, emails, submissions, or ID numbers**.

## 19. Queries detecting missing metadata and exceptions

Using the same hypothetical schema, find records needing investigation:

```sql
-- PostgreSQL: metadata review queue, NOT a deletion list.
SELECT
    r.record_ref,
    r.tenant_ref,
    r.data_category,
    CASE
      WHEN r.policy_version IS NULL THEN 'MISSING_POLICY'
      WHEN r.expires_at IS NULL THEN 'MISSING_EXPIRY'
      WHEN r.legal_hold_active IS NULL THEN 'UNKNOWN_HOLD'
      WHEN r.restriction_review_pending IS NULL THEN 'UNKNOWN_RESTRICTION'
      ELSE 'OTHER_REVIEW'
    END AS finding_reason
FROM retained_records AS r
WHERE r.processing_state = 'active'
  AND (
    r.policy_version IS NULL
    OR r.expires_at IS NULL
    OR r.legal_hold_active IS NULL
    OR r.restriction_review_pending IS NULL
  )
ORDER BY r.record_ref
LIMIT :batch_size;
```

### 19.1. Why run a dedicated query?

If dashboards report only "100 records due today," they can mask **10,000 records missing `expires_at`** that never appear in overdue filters.

### 19.2. Do not patch missing data with fake dates

Never set `expires_at=NOW()+100 years` to clean up a dashboard. Unknown fields demand a **clarification workflow**, not fabricated long-term assumptions.

### 19.3. Protecting query execution

Discovery jobs run via read-only metadata service accounts over secure connections with rate limits, query auditing, and dataset-scoped roles. Separate **candidate scanner** accounts from **deletion executor** accounts wherever possible to reduce risk.

## 20. Illustrative YAML configuration for retention checking

A policy descriptor supports alignment among data owners, privacy, security, and engineering:

```yaml
retention_policy:
  policy_id: EMAIL_DELIVERY_LOG_RETENTION
  policy_version: "3.0"
  owner_ref: NOTIFICATION_DATA_OWNER
  processing_activity_ref: TRANSACTIONAL_EMAIL_DIAGNOSTICS
  data_categories:
    - delivery_event_metadata
  scope:
    environments:
      - production
    subject_categories:
      - learner
    permitted_operations_during_retention:
      - troubleshoot_delivery
      - investigate_authorized_incident
  clock:
    trigger_event: email_delivery_attempt_occurred
    timestamp_field: delivery_attempt_at
    timezone: UTC
    example_duration: P30D
    warning_before: P5D
  disposition:
    preferred_action: delete_when_eligible
    dry_run_required: true
    batch_limit_example: 500
    recheck_eligibility_before_execution: true
  guards:
    require_known_policy_version: true
    require_reliable_clock_event: true
    require_hold_decision: true
    require_purpose_reconciliation: true
    require_authorized_execution: true
  downstream:
    - notification_database
    - email_vendor_delivery_logs
    - observability_pipeline
    - warehouse_delivery_events
    - backup_restore_controls
  verification:
    require_origin_evidence: true
    require_downstream_evidence_or_documented_exception: true
    incomplete_verification_state: finding_open
  release_state: draft_unapproved
```

**This is an illustrative structure, not runnable YAML for a specific product and not a statutory retention limit.** `P30D` uses ISO 8601 duration syntax as an example of 30 days, yet you must verify systems parse and add durations accurately. `release_state: draft_unapproved` means it cannot authorize production deletion yet.

### 20.1. Do not copy rules blindly across datasets

Transactional email logs, security logs, invoices, learning progress, personal videos, and rights-request data carry **distinct purposes and obligations**. Each requires its own rule or vetted inheritance.

### 20.2. Limits of policy-as-code

Configuration files aid auditing and versioning, yet do not independently confirm:
- That the retention basis is valid.
- That clock events match reality.
- That all legal holds were recorded.
- That deletion workers hold proper permissions.
- That downstream copies were processed.
- That logs and backups enforce retention.

**Operational evidence** and clear ownership remain indispensable.

## 21. Cautious JavaScript evaluation of overdue data

A hypothetical service receives metadata from trusted sources and outputs a **screening decision**, without executing deletion.

```javascript
function evaluateRetention(record, policy, context) {
  const review = (reason) => ({
    state: "REVIEW_REQUIRED",
    reason,
    deleteAuthorized: false
  });

  if (!record || !policy || !context) {
    return review("MISSING_INPUT");
  }

  if (policy.releaseState !== "approved" ||
      policy.version !== record.policyVersion) {
    return review("UNVERIFIED_POLICY");
  }

  if (record.recordState !== "active" ||
      record.dataCategory !== policy.dataCategory) {
    return review("OUT_OF_POLICY_SCOPE");
  }

  if (record.holdState !== "none" &&
      record.holdState !== "active") {
    return review("HOLD_STATE_UNKNOWN");
  }

  if (record.holdState === "active") {
    if (!record.holdAuthorized || !record.holdReviewAt) {
      return review("HOLD_REQUIRES_VALIDATION");
    }
    return {
      state: "BLOCKED_BY_HOLD",
      reason: "AUTHORIZED_HOLD_ACTIVE",
      deleteAuthorized: false
    };
  }

  if (record.otherRetentionDuty === "unknown" ||
      record.otherRetentionDuty == null) {
    return review("RETENTION_DUTY_UNVERIFIED");
  }
  if (record.otherRetentionDuty === "active") {
    return {
      state: "BLOCKED_BY_DUTY",
      reason: "OTHER_RETENTION_DUTY",
      deleteAuthorized: false
    };
  }
  if (record.otherRetentionDuty !== "none") {
    return review("INVALID_DUTY_STATE");
  }

  if (record.purposeReconciled !== true ||
      record.downstreamMapped !== true ||
      record.dispositionValidated !== true) {
    return review("RECONCILIATION_INCOMPLETE");
  }

  const isUtcInstant = (value) =>
    typeof value === "string" &&
    /^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?Z$/.test(value) &&
    Number.isFinite(Date.parse(value));

  if (!isUtcInstant(record.expiresAt) ||
      !isUtcInstant(context.asOfUtc)) {
    return review("INVALID_UTC_TIMESTAMP");
  }

  const expiry = Date.parse(record.expiresAt);
  const asOf = Date.parse(context.asOfUtc);

  if (expiry > asOf) {
    return {
      state: "NOT_DUE",
      reason: "BEFORE_EXPIRY",
      deleteAuthorized: false
    };
  }

  return {
    state: "DUE_ELIGIBLE_FOR_REVIEW",
    reason: "EXPIRY_REACHED_NO_KNOWN_HOLD",
    deleteAuthorized: false,
    recordRef: record.recordRef,
    policyVersion: policy.version
  };
}
```

### 21.1. Why is `deleteAuthorized` always `false`?

This is a **discovery and screening engine**, not a **deletion approval point**. Even after expiration, you must:
- Check scope and state right before writing changes.
- Review exceptions and recent events.
- Perform threshold-based dry-runs and approvals.
- Execute idempotently with separate permissions and auditing.
- Verify origin and downstream systems.
- Handle failures, retries, and hold releases.

### 21.2. Limitations of the sample code

- The regex checks only standard UTC formats, not all calendar/time semantics.
- `Date.parse` cannot substitute for statutory/business day-or-month addition rules.
- `record.policyVersion` may be stale following policy updates.
- `holdState` and `purposeReconciled` metadata must come from **trusted sources**, never user input.
- Multi-purpose records may require **partial handling**, not a single boolean.
- Concurrency, idempotency, legal hold updates, and dependent data require dedicated handling.
- Never deploy directly for production deletion without complete policy-engine/authorization/transaction architecture and testing.

### 21.3. Testing tri-state flags

- `none`: verified absent.
- `active`: hold currently in force.
- `unknown`: undetermined—**must never be treated as `none`**.

This distinction prevents **wrongful deletion** if the hold registry temporarily goes unreachable.

## 22. Rechecking right before deletion: preventing TOCTOU

**Time-of-check to time-of-use (TOCTOU)** arises when state changes between scan time and execution time.

Example:
1. 08:00: scanner flags profile A as expired.
2. 08:05: a valid legal hold notice arrives for profile A.
3. 08:10: deletion worker reads the stale candidate list and deletes A.

The bug lies not in expiration arithmetic, but in **lacking rechecks and state coordination**.

### 22.1. Protective measures

- Store `eligibility_version` or `record_version` with decisions.
- Recheck policy, holds, and record state right before mutation.
- Use transactions and conditional updates/deletes when data shares a store.
- Across distributed systems, establish propagation/acknowledgment bounds and evaluated tolerances.
- Pause jobs whenever hold/policy sources are unreachable.
- Log decision actors, timestamps, policy versions, and idempotency keys.
- Implement retries that never bypass guards.

### 22.2. Illustrative conditional SQL update

```sql
-- PostgreSQL: intermediate state transition, NOT deleting data yet.
-- Requires an authorizer/policy engine evaluating all other conditions.
UPDATE retained_records AS r
SET processing_state = 'pending_disposal'
WHERE r.record_ref = :record_ref
  AND r.processing_state = 'active'
  AND r.expires_at <= CAST(:as_of_utc AS timestamptz)
  AND r.legal_hold_active IS FALSE
  AND r.restriction_review_pending IS FALSE
  AND r.policy_version = :expected_policy_version
RETURNING r.record_ref, r.policy_version;
```

**Limitation:** This conditional update checks only **attributes inside that single table**. It does not confirm external purposes, cross-system retention obligations, downstream state, execution authorization, or external legal holds. Independent decision gates and appropriate transactions/sagas remain necessary.

## 23. Separating three roles: scanner, approver, and disposer

### 23.1. Scanner

Responsibilities:
- Inspect metadata and evaluate eligibility.
- Run on schedules/events.
- Produce candidate/finding queues.
- Needs neither raw PII access nor deletion privileges.

### 23.2. Approver / policy gate

Responsibilities:
- Confirm policy and scope.
- Review exceptions/holds.
- Assess volume and impact.
- Approve or reject by risk/volume thresholds.
- Record policy version and rationale.

Not every low-risk record requires manual approval; a **vetted automated gate** can serve provided controls stay intact.

### 23.3. Disposer / deletion worker

Responsibilities:
- Accept verified instructions.
- Operate with least-privilege scoped credentials.
- Revalidate relevant state before mutating.
- Execute resource-appropriate operations.
- Record minimal outcomes and retry under control.
- Never alter policies to force instructions through.

### 23.4. Verifier

Responsibilities:
- Reconcile origin state.
- Track downstream propagation.
- Inspect surviving file/object versions and active permissions.
- Evaluate vendor/backup results.
- Close findings only with sufficient evidence.
- Escalate open failures rather than self-certifying.

### 23.5. Separating service accounts means little if one person controls all

One operator controlling separate scanner/disposer accounts can still abuse privileges if they self-approve and wipe audit logs. Design **SoD (segregation of duties)** by risk tier, IAM controls, independent logs, and post-action audits.

## 24. Batched overdue data handling workflow

```mermaid
flowchart TD
    A["Scanner detects candidates"] --> B["Snapshot IDs + policy version"]
    B --> C["Dry-run: counts, impact, dependencies"]
    C --> D{"Scope/guards satisfied?"}
    D -- "No" --> E["Review queue; no auto-delete"]
    D -- "Yes" --> F["Approval / automated gate"]
    F --> G["Create job with idempotency key"]
    G --> H["Recheck record/policy/hold"]
    H --> I{"Still eligible?"}
    I -- "No" --> J["Skip + open finding if needed"]
    I -- "Yes" --> K["Execute scoped delete/restrict/anonymize"]
    K --> L["Emit required downstream events"]
    L --> M["Track ACKs and verify"]
    M --> N{"Full scope complete?"}
    N -- "Not yet" --> O["Controlled retry/escalation"]
    O --> M
    N -- "Yes" --> P["Close job; minimal audit metadata"]
```

### 24.1. Jobs require idempotency

If a worker crashes after deleting the origin before acknowledging, retries must never:
- Recreate deleted data.
- Delete the wrong record due to ID reuse.
- Send duplicate or erroneous user notices.
- Accidentally delete copies belonging to another tenant.
- Bypass newly issued legal holds.

Use **stable record references + policy versions + operation IDs** alongside state machines and idempotency rules, without storing identifiers in logs longer than needed.

### 24.2. Guarding against "DELETE ALL"

Unqualified commands against live data can trigger severe incidents. Enforce:
- Batch caps and row limits.
- Reviewing **non-sensitive metadata** samples.
- Strict target dataset/tenant assertions.
- Alerts on anomalous candidate spikes.
- Pre-execution eligibility rechecks.
- Tightly scoped execution permissions.
- Post-run audits and emergency job halts.

## 25. Relational databases: cascades, foreign keys, and soft deletes

### 25.1. Data relationships can be intricate

A learner owns:
- Account records.
- Progress, submissions, quiz scores.
- Course enrollments.
- Messages and support tickets.
- Transaction reference codes.
- Event logs and audit trails.
- Files and analytics copies.

Deleting a `users` row may **miss** copies; conversely, `ON DELETE CASCADE` can delete **too much** if relationships lack privacy assessment.

### 25.2. Questions before deleting

1. Do relations contain **multiple data subjects'** data?
2. Must certain records remain under separate obligations?
3. Are group/class resources shared?
4. Must audit events remain for accountability within an appropriate timeframe?
5. Do history tables, materialized views, or CDC streams capture rows?
6. Do other services own derivative copies?
7. Must search/cache indexes be updated?
8. Can **identifying fields** be wiped while retaining appropriate operational metrics?

### 25.3. Applicable techniques

- Monthly/periodic retention partitions when policy aligns.
- Conditional row-level deletion.
- Splitting tables across distinct retention periods.
- Referential integrity checks.
- Outbox/CDC events driving downstream handling.
- Transactional tombstones when preventing data resurrection.
- Before/after row-count reconciliations.

**Partition drops** are fast yet safe only when **every record inside the partition is eligible**, with zero active holds, exceptions, or separate purposes. Never choose them purely for speed.

## 26. Object storage: versions, hidden files, and replicas

Overdue data extends beyond database rows. Object storage holds:
- ID photos or verification documents.
- Grade/result PDFs.
- Videos/audio recordings.
- Support CSV exports.
- Ticket attachments.
- Thumbnails and transcoded variants.
- Object versions or delete markers.
- Incomplete multipart uploads.
- Cross-region or cross-bucket replicas.

### 26.1. Deleting an object key does not guarantee deleting all versions

In versioned object storage, default deletes **may insert a delete marker** while prior versions persist. Design **version lifecycles** and version access controls matching requirements.

### 26.2. Avoid embedding unnecessary PII in object keys

Keys like `/students/person@example.test/report.pdf` leak emails into metadata, logs, and URLs. Use **opaque unguessable references** paired with authorization, log minimization, and link controls.

### 26.3. Lifecycle rules can misfire on scope

A rule deleting files N days after upload time can wipe **records with retention calculated from another business event**, or over-retain files whose timestamp resets during copy/rename. Store trusted clock and category metadata explicitly.

### 26.4. Verification

- Objects are no longer accessible out of scope.
- Versions and replicas follow the planned lifecycle.
- CDN caches/signed URLs are invalidated or expired appropriately.
- Thumbnails and transcoded variants are handled.
- Related logs/exports have dedicated retention.
- Command and outcome evidence exists without dumping raw file contents into audits.

## 27. Cache and CDN: TTL is no substitute for overdue checks

Records expired at origin may linger in:
- Redis/application caches.
- CDN edge or tiered caches.
- Browser caches.
- Service worker/offline caches.
- Proxy caches.
- Materialized responses.

### 27.1. When deleting at origin

Inspect:
1. Updating origin authorization/purpose state.
2. Invalidating cache keys and variants.
3. Preventing cache misses from repopulating stale values.
4. Checking TTLs, `stale-while-revalidate`, and origin-failure fallbacks.
5. Handling signed URLs and public share links.
6. Revoking related tokens/cookies.
7. Reviewing access logs and downloads within authorized scope.

### 27.2. Purge ACK does not equal "everything erased"

A successful purge confirms only that **a system accepted/ran a request** within a defined scope—it does not verify all edge nodes, logs, browsers, exports, or backups are clean. Dedicated verification remains required.

### 27.3. Never let caches become ownerless retention stores

Caching personal data without an owner, purpose, and retention rule is a **data governance gap** that `TTL=3600` alone does not excuse.

## 28. Logs, telemetry, and security evidence

### 28.1. Frequently overlooked logs

- Application/debug logs.
- Reverse proxy/CDN/WAF logs.
- Database query/error logs.
- Access audits, IAM/PAM session metadata.
- API gateway logs.
- Tracing/observability spans.
- SIEM/security events.
- Payment/vendor delivery logs.
- Support session recordings.
- Crash dumps and error reporting SDKs.

Logs often capture IPs, tokens, URLs, user IDs, form fields, request bodies, or staff details.

### 28.2. Logs have separate purposes and retention

Security logs may require retention for detection/investigation within lawful bounds, yet security cannot justify **keeping raw credentials, full request bodies, or every event indefinitely**.

Apply:
- Field allowlisting.
- Pre-ingestion redaction.
- Tiered access and retention.
- Controls on exporting to third-party vendors.
- Reviews of log archives, cold storage, and DLQs.
- Verification of index/partition lifecycles.
- Assessment of incident preservation needs under valid holds.

### 28.3. Do not destroy necessary audit evidence prematurely

During active investigations or authorized retention duties, preserve **strictly scoped logs with tight access controls**. Conversely, do not retain routine logs indefinitely "in case an investigation happens someday."

### 28.4. Deletion audit trails also require retention

Disposition outcomes need evidence, yet audit entries may contain linkable `record_ref` values. Keep **minimal metadata with approved retention**, avoiding an infinite PII archive built solely to prove old PII was deleted.

## 29. Message queues, retries, and dead-letter queues

Email or analytics pipelines generate:
- Producer events.
- Broker messages.
- Consumer retries.
- Dead-letter queues.
- Replayable topics.
- Temporary vendor queues.
- Consumer-updated data warehouses.

### 29.1. Data expiring before delivery

Suppose an optional analytics event was queued while valid, yet the user opted out before the consumer processed it. Enforce **execution-time state validation** per design and law—never assume "already queued means safe to run."

### 29.2. DLQs can outlive source data

Failed messages can sit in DLQs for months. If payloads contain PII, enforce:
- Clear owners and retention limits.
- Restricted read/replay privileges.
- Safeguards preventing replays from reintroducing deleted data.
- Conditional deletion/restriction.
- Checks for duplicates inside monitoring or vendor logs.

### 29.3. Prefer events free of unnecessary sensitive content

Where consumers can look up valid state via reference, minimize sensitive payloads in queues. Even references remain linkable to individuals and require protection.

### 29.4. Idempotent replay does not mean authorized replay

A replay that executes cleanly without technical errors may still **violate changed processing conditions**. Evaluate purpose/rights/retention states prior to replay.

## 30. Warehouses, lakes, BI, and analytics data

### 30.1. Copies frequently over-retained

- Partitions ingested years ago.
- Raw/staging tables.
- Intermediate transformations.
- Materialized views.
- Dashboard extracts.
- Downloaded CSVs.
- Notebook result sets.
- Data science feature stores.
- Search indexes/vector embeddings.
- Batch/model training snapshots.

### 30.2. Source deletion does not equal analytics deletion

CDC/ETL pipelines may emit **delete events** from OLTP, yet fail downstream because:
- Consumers ignore deletes.
- Warehouse tables are append-only.
- Staging tables are never purged.
- Data marts preserve persistent IDs.
- Downloaded exports lack owners.
- Notebook caches retain copies.
- BI dashboard caches remain unrefreshed.

### 30.3. Setting retention at every tier

| Tier | Purpose | Controls |
| --- | --- | --- |
| Raw ingestion | Ingestion/reconciliation | Short need-based duration, tight scope |
| Curated tables | Approved analytics | Field minimization, policies, and lineage |
| Aggregated output | Reporting | Assess re-identification risk; never assume anonymous |
| Feature store | Model serving | Source lineage, expiry, purpose, recomputation |
| Exports/notebooks | Temporary analysis | Owners, durations, inventories, and cleanup |
| Backups | Recovery | Rotation and restore safeguards |

### 30.4. Aggregated data is not automatically anonymous

A cohort of 1–2 learners or rare attribute combinations can **expose individuals**. Overdue checks must assess whether outputs remain identifiable and whether de-identification suffices.

## 31. AI and derived data: expiring source data does not clear all traces

AI workflows produce:
- Prompts/inputs containing PII.
- Responses and summaries.
- Embeddings/vector indexes.
- Feature vectors.
- Individual labels/scores.
- Human feedback.
- Fine-tuning datasets.
- Training logs and checkpoints.
- Model artifacts posing memorization/linkability risks.
- AI vendor logs/backups.

### 31.1. Distinguish user-linked derived data from general models

A `risk_of_dropout_score` linked to `learner_ref` clearly constitutes potentially personal data. A general statistical model is **not automatically wiped in full** when one source record expires; however, assess whether models/artifacts risk memorizing, revealing, or encoding personal data alongside applicable rights and technical feasibility.

### 31.2. Do not promise one-click "untraining"

Deleting an embedding or training row does not prove a trained model retains zero trace of that record. Evaluate **data provenance, model lifecycles, specific rights/obligations, and feasible remedies**; retraining or alternative mitigations may apply, with no single universal fix.

### 31.3. Feeding overdue data into training jobs

Before starting training:
- Verify data eligibility against purpose at time of use.
- Filter out expired or restricted records/fields.
- Confirm recipient/model vendor permissions.
- Prevent training caches from acquiring infinite retention.
- Record dataset versions and selection evidence.
- Govern notebook exports and access.
- Prepare remediation workflows if improper data is discovered post-training.

### 31.4. Children's data and sensitive inferences

Models inferring family context, health conditions, or learning difficulties can generate sensitive personal data even from benign metadata inputs. Apply **dedicated purpose and retention governance to outputs**, not solely inputs.

## 32. Copies at vendors and downstream processors

Organizations share data with:
- CRM/helpdesk SaaS.
- Email/SMS providers.
- Cloud hosting/logging platforms.
- Analytics SDKs.
- Payment processors.
- AI APIs/fine-tuning services.
- Business operations partners.
- Subprocessors of those providers.

### 32.1. Every flow needs clear accountability

A vendor registry should record:
- Legal entity/vendor ID and activity.
- Controller/processor/recipient role assessment.
- Data categories and subject categories.
- Purposes, instructions, and contracts.
- Processing and remote-access locations.
- Retention and deletion mechanics.
- Subprocessors.
- Data subject rights and incident channels.
- Proof upon deletion/return or contract exit.
- Internal owner and review triggers.

### 32.2. Downstream deletability must be vetted before onboarding

Never send sensitive data to a vendor only to discover **no mechanism exists to locate, delete, or verify within obligation scope**. Procurement, product, legal, and security must inspect retention prior to adoption.

### 32.3. A DPA does not substitute for actual retention controls

A contract clause promising "delete upon request" requires execution mechanisms and verification proof. Never treat a **vendor `accepted` response** as confirmation across all storage tiers.

### 32.4. Former vendors can still hold data

Revoking API keys or switching vendors does not purge data, backups, or logs at the old provider. **Exit workflows** need clear scope, deadlines, owners, evidence, and open-item tracking.

## 33. Backups, snapshots, and restores

### 33.1. Backups behave differently from production

Backups exist to **restore historical states**. Not every architecture can delete single records from all snapshots immediately while preserving recovery integrity. Evaluate:
- Rotation cycles and retention criteria.
- Encryption keys and access controls.
- Backup storage locations and providers.
- Searchability/extractability of personal data.
- Immutable snapshots, versioning, or WORM storage where present.
- Deletion/restriction obligations under applicable law.
- Restore workflows that **reapply post-snapshot changes**.

### 33.2. Anti-resurrection model

```mermaid
flowchart TD
    A["Backup snapshot at T0"] --> R["Restore into isolated environment"]
    B["Post-T0 deletion/restriction events"] --> L["Event ledger / reconciled state"]
    R --> C["Quarantine restored data"]
    L --> D["Reapply deletion/rights/policy changes"]
    C --> D
    D --> E["Verify no resurrection of erased data/revoked roles"]
    E --> F{"Passed?"}
    F -- "Yes" --> G["Reopen serving only now"]
    F -- "No" --> H["Remain isolated, resolve blockers"]
```

### 33.3. Do not delete the event ledger if it compromises rights safeguards

If a minimal change ledger must remain to **prevent unlawful restoration**, define its purpose, scope, retention, and safeguards explicitly. Never store full user profiles inside the "ledger" to accomplish this.

### 33.4. Checking overdue backups differs from scanning snapshot rows

Assess **backup sets, timestamps, rotation schedules, and restore safeguards**, while tracking specific capabilities against statutory obligations and rights. Never claim "all backups purged" simply because primary records were deleted.

## 34. Children's data, vulnerable groups, and high-risk records

### 34.1. High-priority datasets to audit

- Academic histories and detailed assessments.
- Counseling or health notes.
- Parent-submitted documents.
- Biometrics/identity verification records where applicable.
- Event tracking/profiling data.
- AI inferences regarding ability, needs, or behavior.
- Guardian/relative contact details.
- Free-text uploads and support tickets.

### 34.2. "Keep just in case" is a warning sign

Without demonstrable necessity and conditions, collecting sensitive data "for future research/AI" or storing it indefinitely **violates sound retention governance**.

### 34.3. Children cross multiple legal milestones and rights thresholds

As children grow older, educational relationships, individual rights, and representative authority evolve under specific laws. Never assume `age_at_collection + 18` works universally. Assess clocks, data categories, purposes, and rights conditions carefully.

### 34.4. Do not let scanners expose sensitive records

Metadata-only scanners should never dump full children's records into CSV files on engineer laptops to "audit retention." Apply **least privilege** and opaque reference IDs.

## 35. Data subject rights differ from routine retention schedules

Individuals may request erasure, rectification, restriction, objection, or consent withdrawal under applicable law. Retention schedules are **one policy-driven path**, whereas rights requests act as **distinct triggers**.

### 35.1. Do not force users to wait for the next batch cycle if law mandates otherwise

Statutory deadlines and handling follow the governing legal regime. Never cite "our retention job runs quarterly" to delay valid rights fulfillment.

### 35.2. Do not promise erasure where vetted preservation duties apply

Certain records must remain under statutory duties, yet require **restricting unrelated uses**, isolating records, or explaining boundaries per law.

### 35.3. Unify rights-driven deletion and expiry-driven deletion

Approved erasure requests should emit structured events or commands giving downstream systems:
- `subject_ref` and data scope.
- Affected purposes.
- Operation type.
- Timestamp/version.
- Remaining valid rights/preservation mandates.
- Target execution/verification locations.
- Evidence and reporting links.

Never rely on a lone `user_deleted=true` flag to assume all copies and purposes are resolved.

### 35.4. Objections/restrictions may arrive before expiry

Systems may hold minimal preservation obligations while **prohibited from profiling/marketing** under specific grounds. Overdue checks must distinguish **data existence** from **processing permission**.

## 36. Verification evidence: completed or merely dispatched?

### 36.1. Recommended state progression

```mermaid
flowchart LR
    A["ELIGIBLE_REVIEWED"] --> B["DISPOSAL_APPROVED"]
    B --> C["JOB_QUEUED"]
    C --> D["ORIGIN_APPLIED"]
    D --> E["DOWNSTREAM_PENDING"]
    E --> F["DOWNSTREAM_APPLIED"]
    F --> G["VERIFIED_COMPLETE"]
    E --> H["FAILED_OR_EXCEPTION"]
    H --> I["RETRY / OWNER ESCALATION"]
    I --> E
```

### 36.2. What constitutes sufficient evidence?

Depending on dataset/system:
- Scoped before/after counts.
- Transaction/operation IDs.
- Policy and data category versions.
- Object deletion/version statuses.
- Negative access test outcomes using synthetic references.
- Contractual vendor ACKs and concrete execution proof.
- Queue/warehouse/search index reconciliations.
- Backup lifecycle/restore safeguards.
- Open exception logs with assigned owners.
- Retry metrics and time-to-remediation.

### 36.3. Do not store full PII to prove PII erasure

Audits can hold **protected record references, categories, actions, policies, timestamps, statuses, and evidence refs**. Any extra details demand separate purpose and controls.

### 36.4. Never mark `VERIFIED_COMPLETE` with pending downstream steps

If origin deleted yet a vendor failed or object versions remain in scope, leave the job in **partial/pending status with an open finding** rather than beautifying metrics.

## 37. Sample JSON for a retention audit event

```json
{
  "event_id": "RETENTION-CHECK-EXAMPLE-041",
  "evaluated_at": "2026-12-02T03:00:00Z",
  "activity_ref": "TRANSACTIONAL_EMAIL_DIAGNOSTICS",
  "dataset_ref": "NOTIFICATION_DELIVERY_EVENTS",
  "record_ref": "REC-EXAMPLE-042",
  "policy_id": "EMAIL_DELIVERY_LOG_RETENTION",
  "policy_version": "3.0",
  "clock_event_ref": "DELIVERY-ATTEMPT-EXAMPLE",
  "expiry_at": "2026-12-01T00:00:00Z",
  "hold_check": "verified_none",
  "other_duty_check": "verified_none",
  "eligibility": "DUE_ELIGIBLE_FOR_REVIEW",
  "action_decision": "PENDING_APPROVAL",
  "origin_state": "NOT_STARTED",
  "downstream_state": "NOT_STARTED",
  "verified_complete": false,
  "owner_ref": "NOTIFICATION_DATA_OWNER"
}
```

This uses **synthetic metadata, not live individual records**. `eligibility=DUE_ELIGIBLE_FOR_REVIEW` **does not prove deletion**, and `hold_check=verified_none` is meaningful only when fetched from an authoritative source at the right check time.

### 37.1. Audit events without retention become their own risk

Audit events also contain `record_ref`. Specify audit retention and view access explicitly—never hoard them forever merely to prove business tables were cleaned.

## 38. Risk classification and prioritizing findings

Not all overdue records carry identical impact.

| Risk signal | Meaning |
| --- | --- |
| Children's or health data | Potentially severe harm |
| Identity/financial profiles | High misuse risk upon exposure |
| Massive volume or multi-tenant | Broad potential incident blast radius |
| Raw data at vendors / cross-border | Multiple recipients and further processing risks |
| Public/exportable exposure | Easy uncontrolled copying |
| Missing policy/owner | Unclear obligation boundaries |
| Unreviewed legal holds | Over-retention or wrongful deletion risk |
| Unresponsive downstream | Difficult execution verification |
| Used in AI/profiling | Derived data and complex rights |
| Copies holding credentials/tokens | Compounded security exposure |
| Backup restorable | Post-deletion resurrection hazard |
| Repeated consecutive scan failures | Systemic/ownership breakdown |

### 38.1. Prioritization never waives statutory obligations

Scoring a finding "low severity" never cancels mandatory legal requirements. Prioritization sets execution sequence while **obligations and conditions remain binding**.

### 38.2. Do not score risk by age alone

An IP log overdue by two days differs dramatically from a child's profile exposed publicly for one hour. Weigh **accessibility, sensitivity, scale, purpose, and impact on individuals**.

## 39. Alerting on SLOs and states, not just record counts

Monitoring programs should distinguish:

- `overdue_detected_count`: count of overdue candidates.
- `overdue_unverified_count`: count awaiting remediation/verification.
- `overdue_age_distribution`: how long items have been overdue per category.
- `unknown_policy_count`: records missing rules.
- `missing_clock_count`: metadata lacking time triggers.
- `hold_review_overdue_count`: holds past internal review schedules.
- `disposition_failed_count`: failed execution jobs.
- `downstream_pending_count`: unconfirmed copies.
- `verified_disposal_count`: verified completions.
- `coverage_ratio`: share of defined scope actively scanned.
- `restore_replay_defect_count`: restores reintroducing disallowed data/permissions.

### 39.1. Alert thresholds are internal risk-based choices

Alert when:
- Jobs miss schedules.
- Candidate counts spike unexpectedly.
- Retention policies lose owners/versions.
- High volumes lack `expires_at`.
- Raw PII surfaces inside overdue logs.
- Vendors delete slower than contracted or mandated.
- Hold reviews go overdue.
- New datasets lack inventory registration.
- Backup restores expose handled records.
- Policy migrations affect unusually high volumes.

### 39.2. Do not engineer "0 expired records" by hiding data

A misleadingly green dashboard can result from:
- Halting scans.
- Extending rules to 100 years.
- Flipping records to unchecked `archived` states.
- Clearing broken `expires_at` values.
- Omitting DLQs/warehouses/vendors.
- Auto-closing findings immediately upon command dispatch.

**Program quality lives in coverage, accurate decisions, and verifiability**.

## 40. RACI matrix for overdue data management

**RACI** assigns internal execution roles: **R – Responsible**, **A – Accountable**, **C – Consulted**, **I – Informed**. It **does not transfer legal obligations** held by organizations or regulated roles under applicable law.

| Task | Data/Product owner | Engineering/Data platform | Security/IAM | Privacy/Legal | Vendor manager | DPO (where applicable) |
| --- | --- | --- | --- | --- | --- | --- |
| Define purposes and data categories | A/R | C | C | C | I | C |
| Propose clock triggers and disposal rules | A/R | R/C | C | C | I | C |
| Verify statutory/preservation obligations | C | I | C | A/R | C | C/oversight |
| Register datasets and data lineage | A/R | R | C | C | C | I |
| Deploy scanners and findings tracking | C | A/R | R/C | C | I | I |
| Approve bulk/sensitive deletions | A per authority | R/C | C | C | C | C |
| Govern legal holds/exceptions | C | R/C | C | A/R per nature | C | C |
| Execute deletion/restriction/anonymization | C | A/R | C | C | R for vendors | I |
| Verify backup/restore safeguards | C | A/R | R | C | R/C | I |
| Handle downstream subject rights | A/R | R | C | R/C | R | C |
| Investigate retention failures/incidents | C | R | R | R | C | C |
| Review vendor retention and exits | R/C | R | R/C | C | A/R | I |
| Report findings/KPIs and improvements | A/R | R | C | C | C | C |

### 40.1. Data owners need not hold production delete access

Data owners understand **purpose and scope**, while technical disposers act using narrowly scoped credentials. For sensitive or high-volume operations, **separating approvers, executors, and verifiers** meaningfully lowers risk.

### 40.2. Legal holds are not developer checkboxes

Preservation mandates require **authority, scope, rationale, and review dates**. Engineering enforces authoritative state changes rather than independently interpreting laws to toggle holds.

### 40.3. Vendors remain responsible within agreements and law

Sending an API delete call to a SaaS provider is incomplete without reconciling **scope, subprocessors, status, and necessary evidence**. Legal roles and responsibilities follow each specific activity.

## 41. Overdue data testing matrix

| Scenario | Synthetic data test setup | Expected outcome |
| --- | --- | --- |
| Not yet due | `expires_at` after `as_of` | `NOT_DUE`, no deletion |
| Due without holds | Valid metadata/policy | Candidate for review, no approval bypass |
| Active hold | `holdState=active` with evidence | Do not delete; review hold |
| Unknown hold state | `holdState=unknown` or missing | Open finding, never default false |
| Missing `expires_at` | Incomplete metadata | `MISSING_CLOCK_EVENT`/finding |
| Invalid date format | Blank/malformed timestamp | Block auto-delete |
| Technical update resets clock | Run nightly metadata update | Retention not improperly extended |
| Multiple purposes | Marketing ends, account valid | Restrict/delete marketing scope only |
| Outdated policy version | Record version mismatch | Route to review/migration per decision |
| Policy shortens retention | Very large batch | Dry-run, approval, and impact check |
| Policy extends retention | New purpose/condition present? | Do not extend out of scope automatically |
| Hold arrives post-scan | Recheck before delete | Newly held record skipped |
| Job retries after failure | Reuse operation ID | Idempotent, no wrong deletions |
| Multi-table cascades | Multi-subject linked rows | Process exact scope, spare related profiles |
| Versioned objects | Delete key spanning versions | Verify full version scope per policy |
| CDN cache | Origin deleted, cache warm | Purge/deny and verify |
| Delayed queue | Event loses purpose before send | Halt out-of-condition processing |
| Aged DLQ | Failed event holds synthetic ID | Lifecycle and access verified |
| Append-only warehouse | Source delete event emitted | Downstream reconciled |
| BI CSV export | Synthetic file exported to workspace | Owner, duration, recall/delete in scope |
| AI embeddings | Source profile deleted | Appropriate vector/feature/output handling |
| Backup restore | Pre-deletion snapshot | Disallowed data/roles stay suppressed |
| SaaS vendor error | Delete API fails | Finding stays open, retry/escalate |
| Vendor ACK lacking proof | `accepted` response | Do not mark unconditionally complete |
| Scanner loses permissions | Scan fails with permission error | Coverage failure reported, not "zero overdue" |
| Ownerless data | Legacy dataset without owner | Escalation and interim controls |
| Children/sensitive data | Synthetic file with sensitive marker | High-priority review, zero raw leaks in audit |
| Deletion audit contains PII | Audit holds full email | Minimize metadata, apply dedicated retention |
| Legitimate active retention | Valid non-expired service record | Positive test preserves operations |

### 41.1. Positive, negative, and regression tests

- **Positive:** Valid unexpired data stays functional; eligible records progress smoothly through workflows.
- **Negative:** Active holds, unknowns, and purpose conflicts resist auto-deletion; expired data cannot be reused out of purpose.
- **Regression:** Protections persist across policy, schema, ETL, backup restore, vendor API, and IAM changes.

### 41.2. Tests must avoid duplicating live PII

Never clone production databases onto laptops to test retention without vetted justification and strict safeguards. **Synthetic datasets or controlled test fixtures** are generally preferred.

## 42. Practical scenario 1: Overdue support ticket with leftover files

### 42.1. Context

A learning platform closes a login support ticket. Sample policy calculates support content retention from `case_closed_at`. At expiry, the system deletes the ticket row, yet screenshots in object storage and an AI summary remain.

### 42.2. Sources to check

- Ticket database and history tables.
- Attachments in object storage and object versions.
- Search indexes.
- AI summaries/embeddings or AI vendor logs.
- Support SaaS and subprocessors.
- Agent-saved exports/screenshots.
- CDN/caches and access logs if files were shared.
- Backup/restore safeguards.

### 42.3. Action plan

1. Anchor clock on authoritative ticket-close events.
2. Separate audit-required metadata from raw attachments.
3. Scan source and lineage via `ticket_ref`.
4. Classify holds, preservation duties, and rights states.
5. Delete/restrict each layer per approved decision.
6. Follow up on vendor/AI downstream rather than treating ACK as complete.
7. Verify signed URLs no longer serve files.
8. Record evidence refs and keep findings open for unverified copies.

**Lesson:** Deleting a database row **never automatically clears files, vectors, vendors, or exported copies**.

## 43. Practical scenario 2: `updated_at` updates keep data from ever expiring

### 43.1. Context

A service stores notification delivery logs using `expires_at = updated_at + 30 days`. Every night a housekeeping job updates record statuses, advancing `updated_at` and pushing expiry endlessly into the future.

### 43.2. Analysis

- **Broken clock trigger:** technical status writes are not valid retention renewal events.
- **Hidden overdue data:** Dashboards show zero records older than 30 days by `updated_at`.
- **Risk:** Accumulating raw logs/PII, rising security costs, and broader incident exposure.
- **Control gap:** No test verifying technical writes leave the clock untouched.

### 43.3. Remediation

- Use trusted `delivery_attempt_at`, untouched by housekeeping.
- Explicitly store `clock_event_type`, `clock_event_at`, and `policy_version`.
- Recalculate expiry via dry-runs, checking data lineage and exceptions.
- Add tests confirming retries or nightly runs **never auto-extend retention**.
- Remediate historical overdue rows properly without skipping hold checks.
- Audit log archives and warehouses for the same flaw.

**Lesson:** A timestamp metadata bug can leave a "nightly job" **completely blind to overdue data**.

## 44. Practical scenario 3: Legal hold on a single learner

### 44.1. Context

A dispute involving learner A's grades requires preserving specific coursework and documents. An operator sets `legal_hold=true` across the **entire database**, freezing every learner's records and unrelated logs.

### 44.2. What went wrong?

- Lacks precise scope.
- Extends unrelated records beyond necessity.
- Leaves unnecessary business access open.
- Lacks review/release milestones.
- Leaves the organization unable to justify retaining third-party overdue data.

### 44.3. Action plan

1. Establish case authority and preservation purpose.
2. Bind holds strictly to **relevant record sets/fields/purposes**.
3. Isolate into restricted archives or controlled preservation mechanisms.
4. Tighten access controls and block unrelated processing.
5. Track `holdReviewAt` and release triggers.
6. Resume overdue scanning on out-of-scope records.
7. Upon release, re-evaluate retention eligibility under applicable rules.
8. Audit decisions using minimal metadata.

**Lesson:** Valid holds must be **precisely scoped and accountable**, never a global "freeze forever" switch.

## 45. Practical scenario 4: Marketing data expired, account still active

### 45.1. Context

A learner keeps an active study account while opting out of marketing. Their email lives in the login database, marketing CRM, analytics exports, and a suppression list.

### 45.2. Challenge

- Login emails remain needed for authentication.
- Marketing lists may no longer target the user.
- Suppression lists serve a distinct purpose to **prevent re-sending**, yet still need minimization and dedicated retention.
- CSV exports and vendor copies may require scoped deletion/halting.
- Segmented analytics need checks for individual linkability.

### 45.3. Action plan

1. Separate purpose flags grounded in authoritative consent states.
2. Upon opt-out, block marketing processing per applicable rules.
3. Identify copies requiring immediate or scheduled deletion/restriction.
4. Retain login emails where valid purpose/obligations continue.
5. Minimize suppression records and assign dedicated duration.
6. Propagate downstream events to CRM/analytics vendors.
7. Scrub queued campaigns and scheduled exports.
8. Collect per-system transition evidence.

**Lesson:** Expiration by **purpose** does not require deleting identical values across every system, yet **forbids retaining or using out-of-purpose copies**.

## 46. Practical scenario 5: Data warehouse retains deleted records

### 46.1. Context

An application deletes learner records under valid workflows. Every night, append-only warehouse tables, search indexes, and BI extracts ingest updates without handling deletes or running reconciliations.

### 46.2. Risks

- Analytics continue consuming expired profiles.
- Dashboards expose personal identifiers.
- Unmanaged copies sit in notebooks/CSVs.
- AI models or feature stores reuse old records.
- Rights requests stall because origin claims deletion finished.

### 46.3. Architecture

```mermaid
flowchart LR
    A["Origin disposal decision"] --> B["Versioned outbox / event"]
    B --> C["Warehouse ingestion"]
    B --> D["Search/vector index"]
    B --> E["BI/cache/materialized view"]
    B --> F["Vendor/AI processing"]
    C --> G["Reconciliation status"]
    D --> G
    E --> G
    F --> G
    G --> H{"All in scope verified?"}
    H -- "No" --> I["Open finding + retry/escalation"]
    H -- "Yes" --> J["Verified complete + audit"]
```

### 46.4. Actions

- Map data lineage per table and extract.
- Implement idempotent delete/restriction events.
- Block backfills/replays from resurrecting disallowed rows.
- Reconcile warehouses/search/BI using protected references.
- Identify owners for notebooks and downloads.
- Distinguish linkable aggregated outputs from genuinely anonymous data.
- Report evidence and unverified system counts honestly.

**Lesson:** Analytics pipelines syncing **only `INSERT`/`UPDATE` without `DELETE`/restriction** systematically hoard overdue data.

## 47. Practical scenario 6: Backup restore resurrects erased profiles

### 47.1. Context

A learner's valid erasure request completes. Two weeks later, a database failure forces restoring an older snapshot, and a legacy API begins serving the learner's profile again.

### 47.2. Analysis

- The snapshot predated the deletion event.
- Restore failed to replay post-snapshot deletions and restrictions.
- Application serving resumed prior to data/permission verification.
- Audits tracked origin deletion while ignoring restore paths.

### 47.3. Prevention workflow

1. Govern backup retention and rotation per obligations and technical feasibility.
2. Keep a minimal change ledger tracking decisions requiring reapplication.
3. Restore into isolated staging/recovery environments first.
4. Reapply post-snapshot deletions, restrictions, and role revocations.
5. Execute reconciliation and synthetic negative tests.
6. Open production traffic only after passing verification.
7. Log snapshot timestamp, policy version, event window, and verification results.
8. If wrongful exposure occurred, investigate impact and notification duties.

**Lesson:** Backups may follow distinct lifecycles, yet **restores must not nullify applied erasure/restriction decisions** within scope.

## 48. Practical scenario 7: Vendor accepts delete request without verification

### 48.1. Context

An email SaaS retains delivery logs. Internal systems mark `deletion_status=done` the moment the vendor API returns `202 Accepted`. A month later, vendor staff still pull up learner logs inside the support console.

### 48.2. Breakdown

- `Accepted` means queued for processing, not executed.
- Copies may persist across production, log archives, support exports, backups, or subprocessors.
- Contractual verification proof was never defined.
- Internal tracking closed findings prematurely.
- Identity/scope mapping between systems may diverge.

### 48.3. Remediation

- Separate `REQUESTED`, `ACCEPTED`, `EXECUTED`, and `VERIFIED`.
- Map data scopes, IDs, and vendor storage layers explicitly.
- Enforce correlation IDs and condition-appropriate deadlines.
- Poll/receive callbacks or gather contractually agreed evidence.
- Escalate missed deadlines cleanly without firing unbounded deletes.
- Test using synthetic records where permitted with vendors.
- Keep findings open until verified evidence arrives.
- Address root causes in contracts and integration designs.

**Lesson:** **Accepted delete instruction ≠ erased and verified data**.

## 49. Practical scenario 8: Children's data lingering in AI feature stores

### 49.1. Context

A platform previously generated a `learning_support_risk_score` feature to personalize learning. Although the feature retired, the feature store, vector search, and legacy notebooks retain records indexed by `learner_ref`.

### 49.2. Assessment questions

- Does any valid purpose remain?
- Must data stay under another vetted obligation?
- Can scores/embeddings link back to individuals?
- What copies live in AI vendors, logs, and training artifacts?
- Are subjects children or vulnerable individuals?
- What rights apply to source and derived data?
- Can features, indexes, and notebooks be wiped/restricted without harming other obligations?
- If models trained on these records, are memorization or disclosure risks present?

### 49.3. Action plan

1. Trace feature lineage back to the retired purpose.
2. Halt pipelines still generating features for that purpose.
3. Scan feature stores/vector indexes using trusted references.
4. Review retention and rights across AI vendors and outputs.
5. Dispose eligible copies; never assume "models are anonymous."
6. Assess impacts on model artifacts and viable technical mitigations.
7. Inspect notebooks, exports, and backups.
8. Report findings candidly without promising unverified "untraining."

**Lesson:** AI-derived records constitute **a distinct class of personal data needing overdue checks**, with unique lineage and verification demands.

## 50. Roadmap for launching an overdue data checking program

New teams can roll out in four phases, prioritizing high-risk data first.

### 50.1. Phase A – Discovery and ownership

- Inventory datasets, owners, and purposes.
- Diagram flows from sources to warehouses, backups, vendors, caches, and AI.
- Classify personal, children's, sensitive, and derived data.
- Flag systems lacking policies or event clocks.
- Screen broad retention lacking clear purpose.
- Build a prioritized findings backlog.

**Outputs:** Data map, coverage scope, and owner-assigned gap list.

### 50.2. Phase B – Rules and safe verification

- Build an authoritative retention matrix.
- Define triggers, expiries, exceptions, and dispositions.
- Version policies and standardize UTC timestamps.
- Run **read-only** scanners producing candidate and unknown buckets.
- Execute dry-runs and inspect cohorts carrying wrongful-deletion risk.
- Separate scanner/approver/disposer roles and tighten IAM.
- Build unit and negative tests using synthetic records.

**Outputs:** Capability to detect candidates and explain exact eligibility rationale.

### 50.3. Phase C – Multi-system execution and verification

- Launch batched jobs with rechecks, approvals, and idempotency.
- Emit deletion/restriction events downstream.
- Integrate object versions, caches, queues, warehouses, and SaaS.
- Implement backup restore safeguards.
- Define evidence schemas and gate `VERIFIED_COMPLETE` strictly.
- Track exceptions and owner-driven failure retries.
- Exercise incident response and data subject rights flows.

**Outputs:** End-to-end execution and verifiable remediation across scope.

### 50.4. Phase D – Continuous improvement and change governance

- Schedule continuous periodic and event-driven scans under clear SLOs.
- Eliminate root causes of missing metadata, policy drift, and orphaned datasets.
- Reassess whenever features, laws, or vendors change.
- Audit worker permissions and retention of audit events themselves.
- Conduct restore, vendor-exit, and AI-cleanup drills.
- Track coverage, open findings, and remediation effectiveness.
- Apply Privacy by Design to **prevent redundant copies at source**.

**Outputs:** A program capable of proving **which scope was scanned, how decisions were made, what copies/exceptions remain, and who is accountable**.

### 50.5. When to screen for a privacy impact assessment (PIA/DPIA)?

Retention changes may require **PIA/DPIA screening or formal assessment** under applicable law and risk tiers, particularly when:

- Handling **children's, health, biometric, or vulnerable-group data** at impactful scale or conditions.
- Extending durations, transferring data to **new vendors, subprocessors, or regions**, or enabling new analytics/AI uses.
- Deploying deletion workers capable of affecting millions of rows, multiple tenants, or irreversible cross-system states.
- Processing derived data, **profiling**, or model artifacts where rights/erasure mechanics remain unclear.
- Shifting from per-record deletion to partition drops, archives, or anonymization with re-identification risk.
- Operating without accurate lineage, owners, or clocks, complicating protection against over-retention or wrongful erasure.

Useful assessments detail **purpose and necessity, data/subjects, copy paths, individual risks, legal obligations, minimization options, safeguards, residual risk, approvers, and review triggers**. Never treat PIA/DPIA as a mere form or score; exact content and triggers follow applicable law.

## 51. Checklist: Checking overdue data in practice

- [ ] Personal data inventory and dataset owners exist.
- [ ] Retention policies bind to explicit **purposes, data categories, and obligations**.
- [ ] Clock triggers are defined; `updated_at` is never used blindly.
- [ ] Trusted UTC clocks and explicit date arithmetic rules exist.
- [ ] Policies include versions, effective dates, and authoritative approvals.
- [ ] Shared tables/fields serving multiple purposes are separately evaluated.
- [ ] Logic handles purposes ending prior to scheduled expiry.
- [ ] Housekeeping jobs never inadvertently extend retention.
- [ ] Scoped logic handles statutory duties, legal holds, and operational holds.
- [ ] Holds specify owners, rationale, review schedules, release criteria, and tight access.
- [ ] `NULL` or `unknown` holds are never treated as absent holds.
- [ ] Missing metadata opens findings rather than receiving fake long dates.
- [ ] Scanners read **minimal metadata** without dumping raw PII.
- [ ] Scanner/approver/disposer duties and IAM rights are properly segregated.
- [ ] Both scheduled scans and key event-driven triggers operate.
- [ ] Dry-runs, batch limits, impact estimates, and safety gates exist.
- [ ] Pre-execution policy/hold rechecks prevent TOCTOU errors.
- [ ] Deletion jobs enforce idempotency and controlled retries/escalation.
- [ ] Production has zero unconditioned bulk deletion commands.
- [ ] Foreign keys, cascades, shared records, and history tables are reviewed.
- [ ] Soft deletes have clear purpose, expiry, and final physical disposition.
- [ ] Archives have dedicated owners, durations, access controls, and overdue checks.
- [ ] Object storage versions, delete markers, thumbnails, and replicas are handled.
- [ ] CDN/caches/signed URLs are invalidated/purged within scope as needed.
- [ ] Logs, WAF samples, telemetry, and audits have defined retention.
- [ ] Raw tokens, OTPs, cookies, and unnecessary PII stay out of logs.
- [ ] Queues, retries, DLQs, and replays enforce retention/rights logic.
- [ ] Warehouses/staging/BI/notebooks/CSV exports have owners and lifecycles.
- [ ] Search/vector indexes, AI embeddings, outputs, and training artifacts are checked for linkability.
- [ ] Children's/sensitive data retention reflects statutory rules and impact.
- [ ] Vendors/subprocessors have vetted deletion/return, scoping, and proof mechanisms.
- [ ] Tasks never close simply on `202 Accepted` responses.
- [ ] Backups enforce rotation, access limits, and verified anti-resurrection restore safeguards.
- [ ] Data subject requests run dedicated workflows without waiting on mismatched batches.
- [ ] Erasure is kept distinct from restriction of processing and active retention duties.
- [ ] Minimal verification metadata is protected with its own retention limit.
- [ ] Synthetic tests verify positive, negative, cross-tenant, and missing-metadata paths.
- [ ] KPIs track coverage, overdue items, unknowns, failures, pending items, and verified completions.
- [ ] Alerts catch missed scans/jobs and anomalous candidate surges.
- [ ] Unresolved findings carry owners, deadlines, and escalation paths.
- [ ] Unscanned datasets never count as "zero overdue records."
- [ ] Findings stay open until downstream verification finishes.
- [ ] Change controls cover policy, schema, clock, vendor, AI, and new feature changes.
- [ ] RACI and authoritative decision sign-offs are documented.
- [ ] Incident drills practice both wrongful deletion and over-retention remediation.
- [ ] Completion reports reflect **actual verified scope**, not rubber-stamped checkboxes.

## 52. Common misconceptions

**"Old data means immediately deletable data."** False. Evaluate purpose, clocks, retention duties, and valid exceptions.

**"New data is always within retention."** Uncertain if purpose ended, processing was restricted, or collection conditions lapsed.

**"Adding 365 days to `created_at` solves everything."** Fails across distinct clocks, statutory obligations, and calendar rules.

**"`updated_at` fits every retention clock."** Fails whenever technical jobs or unrelated updates touch timestamps.

**"If one purpose stays valid, keep and use the whole record for everything."** False. Enforce purpose-scoped processing boundaries.

**"Always pick the furthest expiry date to prevent accidental deletion."** Over-retains fields and purposes no longer permitted.

**"Always pick the earliest expiry date to maximize minimization."** Risks deleting records required under active legal obligations.

**"A legal hold freezes the entire database forever."** False; holds require authority, narrow scope, rationale, and review dates.

**"Hold = `NULL` means no hold."** Wrong; `NULL` indicates an undetermined state.

**"Checking an `archived` box resolves overdue data."** Not if identifiable data lingers without valid purpose/duration.

**"Soft delete means personal data is erased."** Not automatically; the row still exists.

**"Anonymization only needs stripping names and emails."** False if combinations of IDs and attributes still allow re-identification.

**"Pseudonymization equals deletion."** False; data stays linkable to individuals.

**"If SQL `SELECT` flags expiry, run `DELETE` immediately."** False; policy validation, holds, lineage, approvals, rechecks, and rights remain.

**"Scanners need full read access to every payload."** False; metadata usually suffices.

**"Nightly deletion jobs prove retention compliance."** Not with broken clocks, missing scope, or failing downstream steps.

**"Deleting the origin row removes all data."** False; caches, warehouses, files, vendors, logs, and backups remain.

**"`ON DELETE CASCADE` is always safe because it's automatic."** False; foreign tables may hold data under separate obligations.

**"Deleting an object key erases every version."** Uncertain when bucket versioning is active.

**"Cache TTL sets retention for all copies."** False; logs, backups, and browsers hold separate lifecycles.

**"Purging the CDN completes the right to erasure."** False; downstream copies and legal scopes remain.

**"Queued events can replay forever because they were valid when emitted."** False; processing conditions may lapse.

**"Warehouse tables only serve reporting so retention doesn't matter."** False; identifiable analytics require full governance.

**"Embeddings aren't personal data because they don't look like profiles."** Never assume; vectors can link or infer personal traits.

**"Clicking untrain removes information cleanly from any model."** No single universal technical guarantee exists.

**"Immutable backups need no privacy policy."** False; rotation, access controls, restore safeguards, and legal checks still apply.

**"Deleted data cannot return after a restore."** False whenever old snapshots restore without ledger reconciliation.

**"Vendor `accepted` proves full deletion."** False; verify downstream states and evidence.

**"Origin deletion completes an individual's rights request."** Not while downstream copies remain in scope.

**"Changing policy to 100 years eliminates overdue alerts."** False; extensions demand valid purpose and legal basis.

**"Zero findings means zero overdue data."** Uncertain if scanner coverage gaps or silent failures hide records.

**"Higher deletion-count KPIs mean a healthier program."** False; wrongful deletions carry heavy consequences.

**"Storing full PII in deletion audits gives the strongest proof."** False; it spawns an unnecessary new PII repository.

**"The DPO carries sole responsibility for retention."** False; governance spans operational owners under organizational and legal roles.

**"A finished PIA covers later vendor or AI changes."** False; material changes introduce new flows and purposes requiring reassessment.

**"Good deletion processes only touch storage layers."** False; consider purposes, rights, operations, and affected people.

## 53. Self-check questions

1. How does "old" data differ from "overdue" data?
2. Why might a newly created record already lack a valid processing purpose?
3. What is a retention clock? Name five events that can start it.
4. Why avoid `updated_at` when nightly housekeeping runs?
5. Which components define a complete retention policy?
6. An email exists in login, marketing, and ticket stores. Delete every copy simultaneously?
7. What should happen when marketing consent ends while learning services continue?
8. How does a legal hold differ from an operational hold?
9. Why must legal holds require tight scope and review dates?
10. How should `NULL` in hold state be interpreted?
11. Should you always take `max(expiry_dates)` across multiple purposes?
12. How do soft delete and hard delete differ?
13. Does pseudonymization constitute anonymization?
14. If a scanner sees missing `expires_at`, what should it report?
15. Why never insert fake future dates to clean up dashboards?
16. What is the goal of dry-runs before overdue execution?
17. How can TOCTOU cause wrongful deletion when holds update?
18. Why separate scanner and disposer permissions?
19. Does a candidate `SELECT` query safely authorize production deletion?
20. How does `IS FALSE` differ from `COALESCE(x, FALSE)` in deletion filters?
21. Why does `DELETE CASCADE` demand business review?
22. Does deleting an object key wipe all versions?
23. Why are cache TTLs and CDN purges insufficient on their own?
24. Which logs still risk holding PII despite a security purpose?
25. How can DLQ messages become overdue?
26. Why can replaying old events breach updated conditions?
27. How can warehouses retain data deleted at source?
28. Why do notebook CSVs and BI extracts need owners?
29. Can embeddings, scores, or AI summaries qualify as personal data?
30. Why never promise one-button "untraining" across all models?
31. A vendor returns `202 Accepted` on a delete call. Close the finding?
32. What must be reconciled when offboarding a vendor?
33. How can backup restores resurrect deleted records?
34. How do you verify restores do not resurrect data?
35. Which retention risks intensify for children's data?
36. Can subject rights require faster handling than batch schedules?
37. When statutory preservation applies, what processing restrictions may still remain?
38. What evidence demonstrates disposition execution?
39. A job deletes at origin while vendor ACK stays pending. What status fits?
40. Name three KPIs stronger than raw `overdue_detected_count`.
41. Why does `unknown_policy_count` matter critically?
42. When a policy change turns 1 million records into candidates, what happens before deleting?
43. If a program reports zero overdue records, what follow-up questions arise?
44. Why do deletion audit trails themselves need retention limits?
45. What must be checked when cascading deletes on multi-subject records?
46. Which events trigger policy re-evaluation?
47. Which negative tests protect legal holds?
48. When logs expose raw OTPs, should teams wait for retention expiry?
49. Does an internal RACI shift controller obligations onto developers?
50. Name five storage layers to audit beyond the primary database.

**Answer hints:**

1. "Old" measures age; "overdue" reflects rules, purposes, and valid conditions.
2. Purpose ends or processing restrictions apply prior to the preset date.
3. Clock-starting events: creation, account closure, course completion, ticket resolution, transaction completion, choice withdrawal depending on context.
4. Technical writes can push retention out forever.
5. Category, purpose, clock, duration/criterion, law/exceptions, disposition, owner, downstream, evidence.
6. Not automatically; evaluate each copy and purpose independently.
7. Stop/reduce/erase marketing copies within scope while preserving login email if valid conditions continue.
8. Legal holds stem from authoritative mandates/proceedings; operational holds support authorized operations/incidents.
9. Prevents over-retention and forgotten releases.
10. Unknown—requires review; never default to false.
11. No; may over-retain unrelated fields/purposes.
12. Soft delete hides/flags rows; hard delete removes records from the target store layer.
13. No; pseudonymized records remain linkable to individuals.
14. Missing clock/expiry finding; never auto-delete.
15. Masks drift and forces unjustified storage extensions.
16. Estimate counts, scope, holds, cascades, downstream impact, and approvals.
17. Scanner flags eligibility before the hold arrives; disposer acts on stale state.
18. Prevents overly broad permissions/abuse and establishes independent checks.
19. No; guards, legal duties, purposes, and real-time state still apply.
20. `IS FALSE` excludes `NULL`; `COALESCE` treats unknown as false.
21. Shared rows may belong to third parties or carry distinct preservation duties.
22. Uncertain; versioning and delete markers can keep prior versions.
23. Omits logs, browsers, backups, vendors, and derivatives.
24. App, proxy, WAF, API, DB, SIEM, crash dumps, and session recordings.
25. Aged retries lacking lifecycles or owners.
26. Purposes or permissions may have changed.
27. Append-only ETL, staging tables, materialized views, CDC missing deletes, exports.
28. Copies persist outside source tables with distinct access and expiry rules.
29. Yes, whenever linkable to or inferring about individuals.
30. Model architectures, artifacts, and memorization risks vary; verify empirically.
31. No; only accepted—track execution and proof.
32. Live data, subprocessors, logs, backups, exports, IAM tokens, exit evidence.
33. Restoring pre-deletion snapshots without reapplying post-snapshot decisions.
34. Isolate restores, replay deletion/restriction ledgers, run negative tests.
35. Sensitive attributes, profiling, guardian authority transitions, potential harm, copies.
36. Yes; statutory terms and deadlines may differ from batch cadence.
37. Marketing, profiling, exports, and business access outside preservation purpose.
38. Operation IDs, row counts, object/version statuses, vendor proof, negative tests, downstream reconciliation.
39. Pending/partial; keep finding open.
40. Coverage, verified completion, unknown policy, downstream pending, failed disposition.
41. Policy-less rows may never surface inside expired-record queues.
42. Dry-run, retroactivity check, holds, owner approvals, batch limits, downstream plans.
43. Did the scanner run, cover all datasets, and enforce valid rules/clocks?
44. Audits hold linkable IDs/PII and require purpose, duration, and access limits.
45. Shared data links and other subjects' retention duties.
46. Changes to purposes, laws, products, datasets, clocks, AI, vendors, subprocessors, or retention designs.
47. Active/unknown holds, state mutations between scan/delete, no auto-delete.
48. No; contain credential exposure immediately via incident response while scrubbing logs.
49. No; RACI assigns internal execution tasks only.
50. Object storage, caches, logs, queues, warehouses/BI, AI, backups, SaaS, exports.

## 54. Key takeaways

- **Checking overdue data evaluates alignment between stored data and active purposes/rules**, rather than merely flagging rows older than N days.
- **Retention clocks need trusted business events and versioned policies**; never extend retention mechanically via `updated_at` or client-asserted timestamps.
- **Resolve multi-purpose conflicts, laws, and legal holds by scope.** Never pick blanket maximum/minimum dates or treat unknown holds as false.
- **Scanner, approver, disposer, and verifier are distinct roles.** Dry-runs, batch limits, rechecks, and idempotency prevent wrongful deletion.
- **Verified outcomes must encompass all copies**, including DB history, object versions, CDN/caches, logs, DLQs, warehouses/BI, AI stores, backups, SaaS, and subprocessors.
- **Soft deletes, pseudonymization, archives, purge ACKs, and vendor `accepted` flags** do not by themselves prove cross-layer erasure.
- **Data subject rights can override batch schedules**; legitimate preservation duties never permit reusing data for unrelated purposes.
- **Backups and restores must preserve applied deletion/restriction decisions** in scope, preventing post-incident resurrection.
- **Audit logs and monitoring also require minimization and retention limits**; never create a perpetual PII warehouse solely to prove old PII disappeared.
- **KPIs must measure coverage and verified remediation**, not raw deletion counts or artificial zeros; findings lacking evidence must stay open.
- **Privacy by Design solves problems upstream:** collect minimally, forbid ownerless copies, and embed expiration plus erasure mechanics at design time.

Closing reflection question: **"If an audit today uncovers personal data past its purpose or retention limit, can the organization explain why the record fell in scope, which exceptions were checked, how every copy was handled, and what evidence proves completion—rather than merely reporting 'the delete job ran successfully'?"**
