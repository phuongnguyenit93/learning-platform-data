# Determining Retention Periods

A learning platform stores enrollment records, submissions, exam grades, support history, API logs, and backups. Product says: “Keep everything for five years for analytics”; Infrastructure replies: “S3 has a 90-day lifecycle”; Academic Affairs needs to retain certain records for certificate verification under operational obligations. These three answers are **not interchangeable**. “Keep for five years” can be far too long for temporary files, too short for records that must be retained longer under specific regulations, and completely fails to define **which event starts the five-year clock**.

A **retention period** is the duration for which data is stored for **a defined purpose and processing condition**, typically specified by a **trigger event**, **duration rule**, **end/reassessment event**, and **post-expiry action**. A proper policy must answer:

> **Which data, for what purpose, is kept from which milestone to which milestone, under which regulation or basis, in which stores, with which permitted uses during retention, when must it be deleted/destroyed/de-identified/restricted under defined conditions, and where does execution evidence reside?**

This lesson belongs to the **Storage and Retention** chapter of module **SECURITY_DATA_PROTECTION_PRIVACY**. It connects retention to the personal data lifecycle: collection minimization, purpose limitation, transparency notices, subject rights, Privacy by Design, sharing with processors, data erasure, and privacy impact assessment. **Retention is not a single number applied to every table**; it is a governance decision that can be calculated, enforced, explained, and tested.

## 1. Learning Objectives

After completing this lesson, learners can:

1. Distinguish *retention period*, *retention schedule*, *expiration*, *archival*, *deletion*, *sanitization*, *legal hold*, *backup retention*, and *purge completion*.
2. Identify inputs: **purpose, data category, legal conditions, preservation duties, trigger milestones, accountable owners, and all copies**.
3. Explain the storage limitation principle under GDPR Article 5(1)(e), disclosure of periods or criteria under Articles 13/14, and cross-reference Vietnamese obligations under applicable law.
4. Distinguish durations driven by **mandatory rules**, genuine purpose necessity, contractual commitments, data subject rights requests, and technical operational limits.
5. Calculate deadlines from **creation date, course completion, contract termination, ticket closure, consent withdrawal, fiscal period end, and dispute closure**, without confusing events.
6. Build a **retention matrix** across *dataset × purpose × trigger × duration × store × action* and handle exceptions with owners and expiry.
7. Design policies for learner profiles, grades/certificates, support, finance, events/logs, analytics, AI, children, exports, vendors, and backups.
8. Prevent expired or restricted data from reappearing through **replay, backfill, restore, cache, or subprocessors**.
9. Apply versioned policy systems, idempotent jobs, partial statuses, minimal auditing, and transparent reporting.
10. Test failure modes using synthetic data models, YAML policy tables, SQL/TypeScript examples, and scenario exercises.

## 2. Foundational Concepts: Retention Is a Lifecycle Rule

| Term | Meaning | What Must Not Be Inferred |
| --- | --- | --- |
| **Retention period** | Duration for keeping data under a purpose/condition | Not automatically “all DB tables keep for N days” |
| **Retention schedule** | Catalog of rules by data group, trigger, limit, owner, action | Not merely a table of year counts without sources |
| **Start/trigger event** | Event that starts the retention clock | Not always `created_at` |
| **Expiration/deadline** | Milestone evaluating end of retention for the relevant scope | Does not mean the deletion job has finished running |
| **Deletion/erasure** | Removing data using an appropriate method and scope | Does not automatically cover every replica/backup |
| **Destruction/sanitization** | Treating storage media to achieve appropriate non-retrievability | Not always a `DELETE` statement |
| **Anonymization/de-identification** | Processing to reduce/eliminate identifiability per requirements and risk | Hashing an ID is usually only pseudonymization |
| **Archival** | Moving to another store with defined access and purpose | Does not grant indefinite retention |
| **Restriction** | Keeping a subset while limiting processing operations under conditions | Not the same as deletion |
| **Legal hold** | Preserving data relevant to a duty/dispute under a specific basis | Does not open all data to every purpose |
| **Backup retention** | Duration for keeping recovery snapshots/replicas | Not automatically the retention period of operational records |
| **Purge SLA** | Operational time window to process data after expiry per workflow | Does not override statutory deadlines or rights |
| **Deletion evidence** | Proof showing which destinations were processed | HTTP 200/queued does not equal completed |

**Retention period** answers “*until when and on what basis is it kept*”; **purge process** answers “*how does the system execute and when is it verified*”. Both must be designed, and job SLAs must never be used to silently justify extra retention.

## 3. Why “Keep Everything for 5 Years” Is Usually Wrong

For instance, a single learner has:

- An email address for sending class schedules;
- Quiz scores and certificates;
- Assignment drafts and uploaded files;
- Closed support tickets;
- Payment card details via a processor;
- Authentication logs containing IP addresses;
- History of marketing consent and withdrawal;
- Temporary CSV files generated when the learner downloads a copy;
- AI dropout-risk prediction features;
- Copies in email vendors and backups.

These groups have **different purposes, sensitivity levels, conditions, and end milestones**. Applying one uniform period can cause:

1. Keeping data that is no longer needed or lacks a valid processing condition.
2. Accidentally deleting records that must genuinely be kept under valid law/contract.
3. Failing to execute erasure/restriction rights appropriately per purpose.
4. Not knowing when counting starts; user activity wrongly extends everything.
5. Letting logs, caches, exports, or vendors outlive the primary source.
6. Treating long backup retention as justification for continued operational use of data.
7. Failing to explain to data subjects why information is still retained.
8. Amplifying the impact of unauthorized access or breaches of legacy data.

**Good design starts with data classes and purposes, not with a single technology's TTL setting.**

## 4. Legal Foundations: Identifying Rules, Not Inventing Universal Durations

### 4.1. Vietnam

The **Personal Data Protection Law No. 91/2025/QH15**, effective **01/01/2026**, and **Decree 356/2025/ND-CP** are instruments to cross-reference at implementation time. Specifically, **Article 14 of Law 91/2025/QH15** on deletion, destruction, and de-identification sets out cases involving **completion of processing purposes**, **expiration of statutory storage periods**, data subject requests, and other statutory grounds, alongside conditions, limits, and exceptions that must be read in full. One must never distill a single line into “all data must be deleted after N days”.

Sector-specific adjustments may involve rules on **education/training records, certificates, accounting/tax, transactions, labor, information security, or dispute resolution records** where actually applicable. Each rule must be verified **specifically for the document, subject, event, and legal entity**. Do not assume accounting record retention automatically applies to chatbot logs or lesson-browsing history.

A **privacy notice** should describe storage periods or criteria matching reality and consistent across systems. Sector-specific laws may impose distinct disclosures, conditions, or procedures; always verify current legislation rather than assuming a GDPR template satisfies Vietnamese law.

### 4.2. GDPR When Within Scope

- **Article 5(1)(e) — storage limitation**: identifiable data must not be kept longer than necessary for the purposes; special rules apply to archiving in the public interest, scientific/historical research, or statistics **subject to Article 89(1) conditions and safeguards**.
- **Article 5(1)(b), (c), (f)**: purpose limitation, data minimization, and integrity/confidentiality.
- **Article 5(2)**: accountability, requiring proof of policy basis and enforcement.
- **Articles 13(2)(a) and 14(2)(a)**: provide storage duration or **criteria used to determine it** when a fixed duration cannot be stated.
- **Article 17**: right to erasure when conditions apply and exceptions; retention under other duties may affect scope.
- **Articles 25/32**: data protection by design/default and security of processing.
- **Article 28**: processor governance and obligations to assist and return/delete per instructions/contract.
- **Article 30(1)(f)**: where possible, records of processing activities list envisaged time limits for erasure of data categories.

**Never assume research, statistics, fraud prevention, or security are automatic, unlimited exceptions.** Conditions, legal bases, safeguards, and rights must be assessed per real activity, and GDPR does not replace checking Vietnamese law.

### 4.3. NIST and Technical Governance

**NIST SP 800-88 Rev. 2 (2025)** guides establishing media sanitization programs based on sensitivity and protection requirements. It helps choose **physical or cryptographic sanitization methods**, but **does not provide a default retention number for learner data** and does not replace legal duties.

> **Educational rule:** Periods such as 7 days, 30 days, 12 months, or 3 years appearing in this lesson's examples are **training assumptions**, not general statutory requirements under Vietnamese law, GDPR, or NIST. Replace them with sourced decisions per real activity.

## 5. Principles for Determining Retention Periods

A well-designed retention policy has six axes:

1. **Purpose:** which specific purpose needs the data, and is it still valid?
2. **Data minimization:** can fewer fields, fewer records, or aggregated data be kept?
3. **Legal obligations:** are there minimum/maximum retention rules, records duties, limitation periods, or specific obligations?
4. **Trigger:** does it count from creation, transaction completion, contract end, course end, ticket closure, or fiscal year?
5. **Access & use restrictions:** during retention, may it still be processed for product features, marketing, or analytics?
6. **End action & evidence:** delete, destroy, effectively de-identify, move to restricted storage, or evaluate exceptions—and who confirms?

### 5.1. Separate “Permitted to Keep” from “Permitted to Use”

An invoice may need to be retained for real obligations while the marketing system **must not use** that billing information for segmentation. A record under legal hold may need preservation to prove events yet **must not appear on ordinary dashboards**. Permission to keep and permission to use **are two distinct decisions**.

### 5.2. Never Choose Durations by Intuition

“Storage is cheap”, “AI might need it later”, “the partner asked us to keep it”, or “there might be a dispute someday” are not valid grounds for longer retention. Extending retention requires **specifying purpose, conditions, real need, risks, and an approver**. If identifiable data cannot be justified, prioritize minimization, qualifying de-identification, or conditional deletion.

## 6. A Mental Formula for Retention Periods

For **a specific processing activity**, the design model is:

```text
Retention Rule =
  Data Category + Purpose + Controller/Role
  + Law/Obligation/Policy Reference
  + Trigger Event
  + Duration or Deterministic End Condition
  + Review Conditions + End Action
  + Copies/Recipients + Owner + Policy Version
```

From that:

```text
Eligible-for-end-of-purpose =
    purpose fulfilled OR processing condition no longer holds
    OR earlier valid subject-rights decision
    OR policy/retention event reached, as applicable

Physical removal decision =
    no remaining applicable lawful/required retention scope
    AND no valid narrow hold applicable to that data
    AND approved lifecycle action can execute

In all cases:
    STOP unauthorized purposes immediately when their eligibility ends
    even if a narrower copy must remain for another lawful purpose
```

**Do not merge all purposes into one longest duration and let every consumer use the data until that date.** If a record simultaneously serves purpose A (ending early) and purpose B (requiring further retention), **halt use for A at its milestone**, retain B's subset under conditions, and physically delete only after all remaining obligations are cleared.

## 7. Mandatory Inputs to a Retention Decision

| Question | Learning Platform Example | Verification Source |
| --- | --- | --- |
| Which data? | Grades, group submission files, login IP | Data inventory/schema |
| Which purpose? | Grading, support, quality measurement | Purpose registry |
| Who decides? | School/controller, platform, processor | Role analysis/DPA |
| Is identifiability needed? | Completion counts do not need email | Data minimization review |
| Which legal conditions? | Specific record retention obligations | Legal register/statutes |
| Which trigger? | Course completion date / ticket closure | Source-of-truth event |
| What duration? | Days/months/years or verifiable condition | Rule reference + approval |
| When to review? | Project end, law change, vendor switch | Review cadence |
| Where are copies? | OLTP, warehouse, logs, cache, backups | Lineage/data map |
| Which recipients? | Email processor, certificate partner | Third-party register |
| Subject rights? | Erasure, restriction, objection, withdrawal | Rights/consent ledger |
| Any holds? | Specific grade dispute | Legal hold registry |
| Who executes end action? | Lifecycle worker + data owner | Runbook/IAM |
| How is it verified? | Counts, state/acks, query probes | Evidence/audit |

Do not copy all personal data into a new spreadsheet to build an inventory; prioritize **dataset names, data classes, schemas, purposes, protected IDs, and states** to reduce the risk surface of the retention governance system itself.

## 8. Classify by Data Category and Purpose, Not by Physical Table

A `students` table may simultaneously hold account data, contact details, academic records, and marketing preferences. A rule saying “`students` table keeps 5 years” makes it impossible to apply independent retention per field group.

### 8.1. Classification Matrix

| Group | Common Fields/Data | Distinct Purposes to Bind | Partitioning Suggestion |
| --- | --- | --- | --- |
| Identity | ID, email, credentials | Account provisioning and security | Account profile + auth records |
| Learning | Enrollments, progress | Course delivery | Learning operations |
| Assessment | Submissions, grades, reviews | Grading/certification | Assessment store |
| Certificates | Verification code, issuance history | Achievement verification | Certificate records |
| Support | Tickets, attachments, chats | Request resolution | Helpdesk, attachments |
| Finance | Invoices/vouchers | Billing, accounting duties | Restricted finance archive |
| Marketing | Opt-ins, campaign history | Conditional marketing | Consent/prefs + campaigns |
| Security | IP, failed logins, audit | Security/investigation | Policy-scoped security logs |
| Analytics | Events, aggregates, features | Quality improvement or forecasting | Purpose-scoped mart |
| AI | Prompts, vectors, model logs | Assessed AI tasks | Feature/vector/eval stores |
| Rights | Rights requests and outcomes | Fulfillment/accountability | Rights case ledger |
| Backups | Snapshots and replicas | Availability recovery | Backup classes |
| Temporary | Exports, ETL staging, temp uploads | Completing a transaction | Ephemeral object store |
| Third-party | Copies at processors/subprocessors | Contracted services | Vendor destination register |

**Data class can change based on free-form content.** A support ticket may contain health data, children's data, or third-party information; mechanisms must exist to minimize or reassess it rather than treating the ticket as “ordinary support” forever.

## 9. Triggers: When Does Counting Begin?

Choosing the wrong trigger can introduce years of error even when the duration itself is well-founded.

| Trigger | Example Data Type | Risk If Misused |
| --- | --- | --- |
| `record_created_at` | Temp files or event logs | Valid only when the obligation starts at creation |
| `last_seen_at` | Certain session security needs | Every read extends retention forever |
| `course_completed_at` | Some course completion data | Missing milestone when learner drops out |
| `enrollment_ended_at` | Enrollment data | Multi-enrollment learners require scoping |
| `certificate_issued_at` | Issued certificates | Must consider corrections/re-issuance |
| `support_case_closed_at` | Resolved support tickets | Does ticket reopening legally reset the clock? |
| `contract_ended_at` | Contracted processor data | Must consider transition windows and separate duties |
| `payment_completed_at` | Transactions | Retention duty may run from a different milestone |
| `fiscal_period_end_at` | Fiscal-year records | Do not substitute document creation time if law differs |
| `consent_withdrawn_at` | Consent-based activities | Must not wrongly delete records under other bases |
| `request_resolved_at` | DSAR cases | Do not retain full ID scans unnecessarily |
| `security_incident_closed_at` | Scoped evidence | Do not apply one long period to all logs |
| `legal_hold_released_at` | Held records | Do not restart retention from zero unless justified |
| `last_approved_activity_at` | Policy-defined sessions/records | Only genuinely qualifying events may extend |

### 9.1. Triggers Must Be Trusted Events

Never accept client-modifiable `courseCompletedAt` values to extend data retention. Select **source-of-truth events** from authoritative services with event ID, tenant, version, timestamp, and idempotency. If the milestone has not occurred (e.g., an ongoing course), use an *awaiting trigger* state with **reviews/guards**, never letting records live forever unexamined.

### 9.2. Different Triggers for Data Belonging to the Same Individual

A learner finishes Course A on March 10 while Course B runs until September. A retention rule scoped *per enrollment* must not prolong Course A data simply because the learner logs in for Course B, unless actual purpose or regulation requires it.

## 10. Minimum, Maximum, and Purpose-Limited Durations

**Obligatory retention periods** typically set **at least how long** a document must be kept within scope; privacy principles require **not keeping identifiable data longer than needed for the purpose**. Sometimes laws impose **retention ceilings** or mandate deletion at a specific milestone. Cases can overlap:

1. **Minimum obligation** for record group A, retained until expiry.
2. **Support purpose** for other fields, ending once the ticket closes and the needed window passes.
3. **Marketing basis/conditions** may end early upon valid consent withdrawal or objection.
4. **Derived analytics data** may work in properly aggregated form without IDs.
5. **A statute may set a maximum limit**, which cannot be overridden by “business needs 10 years”.

### 10.1. Do Not Blindly Use `MAX(all durations)`

Suppose identifiable data is kept for **two valid purposes** A and B, where B has a longer obligation than A. When A ends:

- **Stop processing for A's consumers.**
- If B requires retention, **keep the minimum B needs** and restrict access.
- Dispose of A-specific copies and fields not needed for B.
- When B expires, verify all remaining conditions and execute the end action.

Do not keep all course-browsing events for marketing just because B requires keeping an invoice.

## 11. Example Retention Schedule — All Durations Below Are HYPOTHETICAL

This table illustrates interpreting **milestones and rules**, **not a mandatory schedule**. Real enterprise numbers require legal conclusions and owner sign-off.

| Dataset / Purpose | Hypothetical Trigger | **Hypothetical** Duration | Post-Expiry Action |
| --- | --- | --- | --- |
| One-time download export file | File generation succeeded | **7 days** | Delete temp object, revoke link, check copies |
| Incomplete upload staging | Upload started | **48 hours** | Purge chunks/temporary objects per conditions |
| Routine error/diagnostic logs | Event logged | **30 days** | Delete/aggregate per policy, check log sinks |
| Session token / expired session | Expiry set by auth service | **Upon expiry**, cleanup per tech SLA | Revoke and clean up corresponding stores |
| Routine support ticket | Case validly closed | **12 months** | Delete or process appropriately if no hold |
| Marketing campaign record | Campaign/purpose ended | **90 days** hypothetical reconciliation | Remove unnecessary profile/campaign evidence |
| Raw analytics event | Event occurred | **60 days** | Aggregate appropriately or delete raw |
| Dashboard aggregate | Reporting period closed | **24 months** if still needed | Review re-identification risk, delete/minimize |
| Individual course learning data | Course ended | **18 months** hypothetical evaluation | Segregate records with other bases, dispose remainder |
| Temporary processor export | Recipient accepted delivery | **3 days** hypothetical tech fix window | Purge staging on both sides |
| Application backup | Snapshot created | **28 days** hypothetical rotation | Delete via lifecycle and restore-guard |

**Hard numbers are intentionally omitted for invoices, certificates, academic records, children's records, or statutory records.** These must be determined by sector rules, obligations, and real milestones. Durations in this table illustrate technical logic only.

### 11.1. Quantitative vs. Conditional Rules

- **Duration-based:** “7 days from `export_ready_at`”.
- **Event-based:** “until ticket closes, plus an approved post-closure window”.
- **Calendar-based:** “until end of fiscal year of event X, then separate statutory period”.
- **Review-based:** “re-evaluate at specified interval; if continuation conditions are lacking, do not retain by default”.
- **Hybrid:** “until course completion with a cap per rule X, and separate record-keeping duty Y”.

A rule stating “keep as long as needed” is **insufficiently deterministic**. Using criteria instead of a fixed number requires specifying exact criteria, reviewers, signals, and review deadlines that are enforceable and accountable.

## 12. Concrete Deadline Calculation Examples

Suppose a **hypothetical policy** keeps temporary export files for **7 days** from file completion in UTC and cleans them in the next job run per internal SLA.

- File completed: `2026-04-10T08:30:00Z`.
- Exact 7-day expiry milestone: `2026-04-17T08:30:00Z`.
- From this milestone onward, the download gateway must not grant file access as before.
- If the purge job runs later, the state is **expired/purge pending**—do not pretend the file is already deleted.
- Check logs, temporary objects, CDN caches, and storage versions if they contain in-scope copies.

Suppose a ticket closes on **2026-01-31** under an illustrative policy of “one calendar month after closure”:

- Using *calendar months* with month-end clamping yields **2026-02-28**.
- Using “30 × 24 hours” yields **2026-03-02** at the same UTC time.
- **The two methods differ.** Policy must specify *calendar months* vs. *fixed-day durations*, timezone, and month-end rules.

Never arbitrarily convert “one statutory year from fiscal year-end” into “365 days from creation”; that breaks on leap years, start milestones, and period definitions.

## 13. Four Milestones to Store Separately in the System

```text
source_trigger_at        -- verified business event
retention_deadline_at    -- milestone per rule/policy version
processing_stop_at       -- when a purpose/condition ceases to apply
purge_completed_at       -- when in-scope targets are verified
```

You may add `review_due_at`, `hold_start_at`, `hold_release_at`, `backup_expiry_at`, and `exception_expiry_at`. **Never set `purge_completed_at = retention_deadline_at` before the job runs.** When handling rights, stopping use for one purpose may occur **earlier** than the retention deadline for another valid record.

### 13.1. Separate Physical Deadline from Purpose Deadline

A multi-field record may have one purpose still requiring retention while another purpose has ended. Policy should govern **access/use per purpose**, and **deletion/de-identification per field/copy** when no longer needed. If a monolithic design blocks this, split the schema or create a restricted retention layer rather than prolonging normal access.

## 14. Common Time Calculation and Timezone Pitfalls

A retention engine must account for:

- **UTC instants** for technical events with exact timestamps;
- **Local date/cutoff** for rules tied to local dates or fiscal years;
- **Leap days** (Feb 29) and months without 31 days;
- **DST** in other jurisdictions (even if Vietnam does not currently observe DST);
- **Calendar months** vs. fixed day counts;
- **Inclusive vs. exclusive** boundaries: keep through end of day or delete at start of next day;
- **Fiscal year-ends**, academic terms, or contract terms;
- **Null triggers** when courses are still open;
- **Record edits/updates** must not automatically reset the whole period;
- **Service clock skew**, late-arriving events, replays, and out-of-order delivery;
- **Law effective-date transitions** and transitional rules where applicable;
- **Unverified client timestamps** instead of trusted server sources.

**Never let a cron job guess what “end of day” means when the business hasn't defined it.** Standardize contracts and test month-ends, year-ends, leap years, and timezones.

## 15. State Machine and Re-evaluation Mechanism

```mermaid
stateDiagram-v2
    [*] --> Active: Data created for approved purpose
    Active --> AwaitingTrigger: Event-based deadline not reached
    AwaitingTrigger --> Scheduled: Verified trigger recorded
    Active --> Scheduled: Fixed validated deadline
    Scheduled --> Restricted: Purpose stopped / rights applied
    Scheduled --> Eligible: Deadline reached, no valid residual scope
    Restricted --> Eligible: Remaining legitimate scopes end
    Scheduled --> Held: Narrow approved hold applies
    Restricted --> Held: Hold required for relevant subset
    Held --> Restricted: Hold released; re-evaluate full policy
    Eligible --> PurgeRunning: Authorized lifecycle job
    PurgeRunning --> Partial: Some sinks fail
    Partial --> PurgeRunning: Retry with verified scope
    PurgeRunning --> Verified: All applicable sinks reconciled
    Verified --> [*]
```

### 15.1. State Transitions Must Have an Audit Trail

Every transition needs policy version, timestamp, actor/service, scope, reason code, and source-of-truth event. **Never let clients set `retentionUntil=2100`** to extend retention; changing deadlines must go through policy/owners and verifiable legal conditions.

### 15.2. Precedence When Multiple Signals Collide

A record may simultaneously reach deletion expiry, have a rights request, and have a justified legal hold for **a narrow subset**. At that point, **do not pick an action with a naive SQL statement**:

1. Verify requests, obligations, and scope.
2. Halt all operations no longer permitted.
3. Segregate the portion needing retention and restrict access to the valid reason.
4. Process portions no longer needed / not held per law.
5. Reconcile and establish a time-bounded, owned exception.
6. When the hold ends, re-evaluate **the original deadline and remaining obligations**, never automatically granting another N years just because a hold released.

## 16. How Do Consent and Preference Changes Affect Retention?

**Consent withdrawal** can terminate an activity based on consent under applicable conditions, yet does not always mean deleting **every piece of data about that individual**.

Learner example:

- Withdraws consent for marketing emails.
- Still holds an active account for courses.
- Has valid certificates and invoices governed by other purposes/conditions.
- Has security logs requiring retention within necessary scope.

Design decisions:

| Data Stream | Action to Evaluate |
| --- | --- |
| Marketing recipient list/profile | Stop use for withdrawn purpose; delete/minimize when no other condition applies |
| Suppression marker | Minimal marker may be needed to prevent re-sending under appropriate conditions; assess separate limit |
| Course account | Continue under valid service purpose if active |
| Finance/certificates | Retain within independent obligation scope if applicable |
| Consent-based analytics | Stop/recompute/restrict within affected scope |
| Email vendor/subprocessor | Propagate state and verify cessation of processing for that purpose |

**Never allow a backfill job to read `consent=true` from an old snapshot and reactivate an opted-out marketing contact.** Enforce per-purpose policy and latest state at point of use.

## 17. Subject Rights and Pre-Deadline Deletion Requests

When a data subject requests erasure, restriction, objection, or rectification, the system must evaluate **rights under applicable law and per purpose**. “12-month retention” does not automatically allow rejecting every pre-expiry deletion request; “user demanded deletion” also does not automatically override valid retention obligations.

### 17.1. Processing Flow

```mermaid
flowchart TD
    A["Verified rights request"] --> B["Locate data by subject + purpose + copies"]
    B --> C{"Which rights/conditions and exceptions apply?"}
    C -->|"Stop one purpose"| D["Restrict/stop purpose and propagate"]
    C -->|"Delete in scope"| E["Issue deletion command with scope"]
    C -->|"Retain valid subset"| F["Isolate minimum retained subset"]
    D --> G["Reconciliation across source, warehouse, vendor, backup controls"]
    E --> G
    F --> G
    G --> H{"All required steps evidenced?"}
    H -->|"Not yet"| I["Partial/pending, owner, deadline"]
    H -->|"Met"| J["Response reflecting actual scope"]
```

Distinguish **permission to submit a request** from **technical privilege to execute DELETE**, and never grant Support staff blanket DELETE rights across all tables. Children/representatives require case-appropriate authority verification.

## 18. Legal Holds and Retention Exceptions

A **legal hold** or retention under another valid basis may temporarily prevent deletion of a relevant dataset. It requires:

- Case ID and authorized approver;
- Record/tenant/data class scope and specific reason;
- Legal basis and reference documentation;
- Start time, review conditions/cadence, and release authority;
- Permitted uses during the hold;
- Isolated storage, narrow access controls, and appropriate encryption;
- Prohibition against expanding into marketing, research, or AI;
- Evidence at creation, update, and closure;
- Mechanism to re-evaluate the original deadline upon release;
- Handling of data subject requests and exception notices where applicable.

### 18.1. Holds Do Not “Reset the Clock”

If original retention expired while a hold was active, upon release you must **recalculate immediate deletion eligibility against remaining duties**, rather than counting a fresh retention period from the release date unless real policy/grounds specify so.

### 18.2. Do Not Hold an Entire Tenant When Only One Evidence Set Is Needed

A grade dispute by Learner X on Exam Y does not authorize keeping tickets, chats, browsing history, and profiles of 50,000 other learners. Enforce **narrow scoping** and block routine access.

## 19. Children's Data, Sensitive Data, and Multi-Subject Records

Retention is not merely a storage capacity question. Prolonged storage of health data, emergency contacts, children's learning behavior, photos, or group assignments can cause severe harm if accessed improperly.

Additional considerations:

- Does the purpose genuinely need identifiable data, or will aggregates suffice?
- Are there specific statutory protections/procedures for children or sensitive categories?
- Are representatives and subjects verified for authority when exercising rights?
- A group assignment file contains multiple individuals' data: whose rules govern retention/deletion?
- Does sensitive info appear inside free text, logs, or attachments under generic labels?
- Can sensitive fields be minimized or separated earlier than academic records that must stay?
- When a learner changes school/tenant or comes of age, does the relationship shift trigger a review without resetting time?
- Are vendor sharing, AI, or advertising programs evaluated separately?

**Do not apply one long period simply because records belong to “a school”**; trace specific subjects, purposes, data classes, and legal requirements.

## 20. Learner Accounts and Enrollment Lifecycles

Account data does not necessarily share the same retention as all learning history. One account may serve multiple courses and schools, while grades and certificates carry distinct obligations.

### 20.1. Stages to Distinguish

| Stage | Trusted Signal | Decision to Examine |
| --- | --- | --- |
| Unverified registration | `registration_started` | Should incomplete forms be kept? For how long? |
| Verified registration | `account_verified` | Which data is needed to provide the service? |
| Actively studying | `enrollment_active` | Access serving the course and related purposes |
| Course completed | `course_completed` | What is needed only during study vs. for certification? |
| Dropped out / inactive | `enrollment_ended` / inactivity rules | Is there valid reason to send reminders or keep profiles? |
| Account closed | `account_closed` | Disable account, classify data for other purposes |
| Dispute resolution | `complaint_resolved` | Evidence with proper scope and limits |
| All duties ended | Verified end event | Delete/de-identify and reconcile copies |

### 20.2. Do Not Auto-Extend from Every Login

Logging in to download a certificate **must not extend retention for all behavioral logs from years earlier**. If policy uses *last meaningful activity*, specify which valid actions refresh the clock, for what purpose, with notice and review—never a cron running `UPDATE retention_until=NOW()+...` on any API hit.

### 20.3. Multi-Tenant Accounts

A person may study at both School A and School B. When A ends service, do not delete B's records; when B retains certificate duties, do not use that to keep A's marketing profile. **Per-relation and per-tenant retention** should be decoupled from the global identity lifecycle.

## 21. Grades, Submissions, and Certificates: Keep the Authoritative Version

Do not assume all learning data is “permanent records” or deletable immediately on account closure. Distinguish:

- **Drafts:** unsubmitted work, temp files, autosave states.
- **Final submissions:** evaluated content, rubrics, grading outputs.
- **Published grades:** scores, sources, revisions, approvers.
- **Issued certificates:** certificate code, timestamp, issuer, validity status.
- **Correction/revocation history:** may be needed for accuracy and accountability.
- **Behavioral analytics:** lesson views, study time, click events; separate purpose and limit.
- **Third-party copies:** testing/certification bodies, classroom SaaS, verification partners.

### 21.1. Classification by Actual Obligations and Needs

| Dataset | Trigger to Examine | Retention Questions |
| --- | --- | --- |
| Draft answer | Draft abandoned/submitted | Is keeping raw drafts needed after submission? |
| Final submission | Submission accepted/assessment closed | Needed for grading, appeals, or which obligation? |
| Grade record | Result finalized/corrected | Do canonical results and audit history need preservation? |
| Certificate metadata | Issued/revoked/expired | Future verification conditions and sector rules? |
| Learning telemetry | Event created | Can it be aggregated and raw data deleted early? |
| Feedback note | Assessment finalized/case resolved | Does it contain sensitive or third-party data? |

**Do not invent grade or certificate retention periods just because the product is an “education platform”.** Sector rules, training types, legal entities, certificates, and real processes may differ. A **policy placeholder in pending state** can be defined; the system must not treat that as approval for indefinite retention.

### 21.2. Versioning and Accuracy

If a grade is corrected, the retention engine must not mistakenly use the grade's new `updated_at` timestamp to extend all unrelated learning behavior history. It may be necessary to retain **the correction record and valid audit trail** per obligations, while partitioning excess data, reducing permissions, and avoiding copying every old version into analytics.

## 22. Support Tickets, Call Recordings, Chat, and Attachments

A ticket may be closed yet still contain free-form text, ID document photos, parent phone numbers, technical logs, or third-party data. Retention of:

1. **Ticket metadata** (ID, issue type, closure date),
2. **Chat content**,
3. **Attachments** and ID document photos,
4. **Call/audio recordings**,
5. **Technical diagnostics**,
6. **Copies sent to subprocessors/helpdesks**,

can differ even under the same `ticket_id`.

### 22.1. Ticket Closure Is Not Always Final

A ticket may be reopened if the resolution was insufficient. If policy counts from the **final closure under a valid workflow**, specify how to handle valid reopenings and limits; do not let agents click “Reopen” to arbitrarily extend data retention. When a ticket becomes **incident or complaint evidence**, retain only the necessary scope under a separate approved rule, rather than turning all tickets into “legal holds”.

### 22.2. Separate Retention for Sensitive Attachments

If an ID photo was used for identity verification and is no longer needed for the ticket, assess separate deletion/minimization **earlier** than minimal accountability metadata. Do not use overall ticket retention to keep ID photos by default.

## 23. Payment, Invoice, and Transaction Records

Financial data often carries sector statutory duties, yet one cannot assign a single period or treat all payment-related data identically.

| Group | Purpose | Governed By |
| --- | --- | --- |
| Invoice/tax document | Accounting, tax, and actual obligations | Authoritative rules and milestones for that document type |
| Order status | Transaction and service delivery | Service/reconciliation needs or obligations |
| Payment token | Processor-based transactions | Token usage terms and actual need |
| Failed payment diagnostics | Short-term troubleshooting | Minimized log policy |
| Marketing from purchases | Course recommendation segmentation | Separate purpose/condition review |
| Refund/dispute evidence | Resolving refunds/disputes | Scope, case, and specific obligations |
| Bank/payment partner copies | Third-party operations | Respective roles and responsibilities |

### 23.1. Do Not Keep Sensitive Card Data Just Because Invoices Are Kept

Use payment data minimization architectures and comply with relevant rules/standards where applicable; **valid invoices do not require storing full payment card details by default**. Payment processors may have distinct roles and periods for their own operations; do not mix them with platform retention.

## 24. Logs, Security Telemetry, and Audits

Logs are often kept “indefinitely for traceability”. Yet IPs, user IDs, device IDs, full URLs, payloads, error traces, and request bodies can be personal data, secrets, or sensitive information.

### 24.1. Separate Log Classification

| Log Class | Purpose | What to Avoid |
| --- | --- | --- |
| Access log | Connection operations and security | Query strings with emails/tokens |
| Authentication log | Detecting anomalous logins | Storing raw credentials or secrets |
| Application error | Debugging failures | Logging full profiles/chats/grades |
| Database audit | Recording data reads/writes | Copying record payloads into audits |
| Security event | Investigating threat signals | Keeping every unclassified payload |
| Privacy decision log | Evidence of purpose/rights/retention | Storing full learner data |
| Export/delete job log | Lifecycle verification | Copying export files as evidence |
| Incident evidence | Scoped case preservation | Broad, unbounded legal holds |

### 24.2. Minimize Data Before Retention

The most effective way to cut log risk is **not collecting excess content upfront**: redact tokens/cookies/emails when unnecessary, use scoped IDs, aggregate metrics, and sample purposefully. **Short-lived logs full of raw PII** can still be worse than properly governed minimal metadata logs.

### 24.3. Security Holds Differ from Routine Log Policies

An active security investigation may require preserving relevant events within an approved scope. Never use one incident to turn all 30-day logs into 5-year logs. When the case closes or preservation ends, re-evaluate remaining bases; avoid resetting retention via `log_ingested_at=now`.

## 25. Analytics, Derived Data, and AI

Aggregated reports may have a different lifecycle from per-person raw records. Features, embeddings, model inputs, and inference outputs **can still be personal data** while linkable to an individual.

| Form | Retention Question | Minimization Direction |
| --- | --- | --- |
| Raw tracking event | Still needed for metrics once aggregated? | Aggregate early, delete raw per conditions |
| BI aggregate | Are cells small enough to infer individuals? | Disclosure review, scope, and period |
| Pseudonymous dataset | Do crosswalks or linkage paths remain? | Per-purpose/tenant tokens, restrict crosswalks |
| Feature store | Are personal features still needed for inference? | TTL/recompute/retire per purpose |
| Vector embeddings | Can personal documents be retrieved back? | Lineage, index deletion, retention |
| Model training set | Are usage basis and purpose still valid? | Dataset versioning and end criteria |
| Model artifact | Could it memorize or recover personal info? | Technical/rights assessment, do not claim it automatically “forgot” |
| AI prompt/log | Contains PII, ticket text, or sensitive input? | Avoid excess logging; short appropriate retention |
| Marketing segment | Purpose and consent/objection status? | Stop when conditions end, process legacy data |

### 25.1. Retention Is Not a License to Test New Purposes

A record still in the warehouse for academic reasons is not automatically usable for training marketing models. **Purpose-based data-use policies** must block unauthorized export to features/training; long source retention never legitimizes new copies.

### 25.2. “Anonymized” Must Be Verified

Dropping an email column or hashing IDs is rarely enough. With crosswalks, rare profiles, small-cell combinations, or linkability, data remains identifiable. Before claiming anonymization and changing retention class, **evaluate re-identification risk, access, auxiliary data, and target environments**. Never flip `personal=false` with a single command unverified.

## 26. Long-Term Storage for Research, Statistics, and Public Archiving

Under the GDPR, further processing for **archiving in the public interest, scientific/historical research, or statistics** is governed by **Articles 5(1)(b), 5(1)(e), and 89(1)** with associated conditions and safeguards. This is **not a license to keep identifiable data forever or reuse any dataset arbitrarily**.

Questions to decide:

- Does the real activity genuinely qualify under that statutory purpose/exception?
- Can goals be achieved with aggregates or properly de-identified data?
- Which identifiable fields are truly needed and for how long?
- Are access controls, project approvals, and bans on cross-use for marketing in place?
- Are there review milestones, publication/archival completion triggers, or end conditions?
- How are subjects informed and how are rights handled under applicable rules?
- Do Vietnamese or sector rules preclude directly applying GDPR exceptions?

**Naming a bucket `research_archive` does not make data qualifying research material.** Research retention requires its own owner, legal review, de-identification method, and evidence.

## 27. Processors, Vendors, and Third-Party Services

When data sits in SaaS/processors, organizational retention **does not end with source DB deletion**. Contracts and instructions must address:

- Independent controller vs. processor roles per activity;
- Purposes, fields/data classes, and recipients/subprocessors;
- Retention periods or criteria, triggers, and decision authority;
- Vendor staging, log, and backup retention;
- Capabilities for erasure, restriction, rectification, and stopping processing;
- Return/deletion procedures upon contract termination;
- Downloaded copies, logs, caches, and AI features/training if any;
- Per-destination verification beyond a “done” email;
- Regions and cross-border transfers where relevant;
- Lifecycles of access permissions, tokens, URLs, and temp files;
- Cases where a vendor retains data under independent legal obligations;
- Subprocessor flow-down contracts and beneficiary lists.

### 27.1. Vendors May Hold Multiple Roles

A CRM vendor may process mailing lists **under instruction** while managing its own billing records independently. Service data and vendor billing data can follow **different roles and retention rules**. Do not issue unauthorized blanket deletion commands, yet do not let billing justify keeping all marketing contacts.

### 27.2. Retention in Transit and File Exports

A processor may hold temporary exports during handoff. Require scoped TTLs, authenticated channels, manifests/acks, and cleanup. **Revoking a signed URL does not erase files already downloaded by recipients**; downstream obligations must be governed.

## 28. Backups, Snapshots, Replicas, and Disaster Recovery

Backups exist for recovery, not as storage for analysts to reuse old data for new purposes. Copies must follow **backup retention policies**, access restrictions, and alignment with rights decisions.

### 28.1. Key Questions

1. Which backups contain data by tenant/dataset?
2. How are snapshot times, full/incremental backups, and dependency chains structured?
3. Can individual records be selectively deleted, and is it guaranteed?
4. Do backups have immutability/retention locks and specific rules?
5. What are the rotation cycles, retention limits, regions/replicas, and key custody?
6. Are there plaintext copies, exports, or logs outside primary backups?
7. On restore, how are post-snapshot **corrections, erasures, consent withdrawals, and restrictions** replayed?
8. When backups expire, what lifecycle or physical sanitization evidence exists?
9. If a snapshot holds data required under another duty, can unused parts be restricted?
10. Are recovery drills scoped properly without serving stale data to regular APIs?

### 28.2. Do Not Let Backup Retention Become an Infinite Exception

A 28-day backup (hypothetical example) may retain older copies within its rotation window, yet that **does not automatically satisfy all erasure obligations**. Design per applicable law: limit routine access, enforce rotation milestones, verify restores, and handle urgent rights/conditions where required.

```mermaid
flowchart TD
    A["Data change / rights event / retention deadline"] --> B["Policy + source-of-truth ledger"]
    B --> C["Active store lifecycle"]
    B --> D["Warehouse / feature / cache"]
    B --> E["Vendor / subprocessor"]
    B --> F["Backup restore-control registry"]
    C --> G["Reconciliation evidence"]
    D --> G
    E --> G
    F --> G
    H["Restore backup snapshot"] --> I["Quarantine / isolate restored data"]
    I --> J["Replay rights, correction and purpose restrictions after snapshot"]
    J --> K{"Verified current policy at serving point?"}
    K -->|"No"| L["Stop / partial / investigate"]
    K -->|"Yes"| M["Enable service with current scopes"]
```

**Unreconciled backups/restores do not mean all erasure fails**, but require honest status reporting and real safeguards; never claim all copies are gone when unverified.

## 29. Event Streams, Queues, Caches, CDNs, Search Indexes, and Temp Copies

“Data resurrection” typically happens when sources delete records while pipelines retain history.

| Store / Copy | Retention Risk | Control |
| --- | --- | --- |
| Event topic | Broker retention differs from source | Topic TTL, consumer ACLs, purpose guards |
| Dead-letter queue | Holds failed payloads indefinitely | TTL/cleanup and narrow access |
| Retry queue | Old events fire after rights change | Version/point-of-use checks |
| ETL staging | Raw copies with full fields | Minimization, TTL, and quarantine |
| Cache/Redis | Data persists via keys and snapshots | Key expiry/invalidation/restore logic |
| CDN | Responses/files cached across regions | Purges/headers/tenant cache keys |
| Search index | Raw copies with IDs | Deindex, probes, and correction sync |
| BI extract | Downloaded CSV/XLSX files | Export permissions, recipient/retention |
| Object versions | Logical delete leaves versions intact | Lifecycle, version inventory |
| Notebook checkpoint | Temp copies in workspaces | Manage exports/TTL/cleanup |
| Device/download | Files on user/staff devices | Policy/contract, never promise instant remote wipe |
| Feature/vector index | Person-linked derivatives | Lineage, scoped update/delete |

### 29.1. Do Not “Reset” Deadlines via Replay

Replaying a 2024 `StudentCreated` event in 2026 **does not restart retention in 2026**. Use trusted `original_event_at` and IDs/versions; never default to `ingested_at` for business data when policy/law selects the original event. ETL copies must carry **policy/lineage references** and check processing eligibility at copy time.

## 30. Data Maps and Retention Registries as Automation Foundations

A practical inventory table should include at least:

| Column | Meaning |
| --- | --- |
| `datasetId`/`dataClass` | Data group and sensitivity |
| `controllerRef`/`owner` | Accountable party |
| `purposeId`/`conditionRef` | Why kept and processed |
| `sourceSystem`/`schemaVersion` | Authoritative source |
| `triggerType`/`triggerSource` | Trusted milestone |
| `durationUnit`/`durationValue` | Duration rule, if quantitative |
| `deadlineCriteria` | Formula and calendar boundaries |
| `endAction` | Delete/destroy/restrict/assessed de-identification |
| `copiesDestinations` | DB, cache, backup, vendor, and recipients |
| `legalRetentionRef` | Sourced legal/regulatory conclusion |
| `exceptionHoldRef` | Specific retention limits if any |
| `rightsHookRef` | DSAR and consent propagation |
| `policyVersion`/`reviewAt` | Review schedule and change governance |
| `evidenceRef` | Execution evidence |

### 30.1. Distinguish the Registry from Actual Personal Data

The registry should store **policies and metadata**, not entire grade or ticket tables just to calculate deadlines. Rules apply via controlled dataset/record references. If the registry holds learner IDs, IPs, or sensitive cases, it also needs access control, retention, and rights handling.

### 30.2. Unsourced Rules Are Invalid

Values like `legalAssessmentRef: PENDING` or `reviewStatus: draft` must block **deploying new policies or granting new processing permissions**. For existing data lacking rules, open an owner-assigned remediation case to check obligations and restrict use—**never auto-delete or retain indefinitely**.

## 31. YAML Example: Purpose-Bound Retention Policy

```yaml
policyId: retention-support-ticket-v3
status: example_not_approved
version: 3
owner:
  business: learner_support
  data: support_data_owner
  privacy: privacy_governance
scope:
  tenantMode: per_tenant
  datasetId: support_tickets
  dataClasses:
    - basic_contact
    - support_text
  excludedClasses:
    - identity_verification_document
    - payment_credential
purpose:
  id: resolve_support_case
  processingAssessmentRef: PRIVACY-REVIEW-REQUIRED
  noticeRef: NOTICE-REVIEW-REQUIRED
trigger:
  name: case_finally_closed_at
  sourceOfTruth: support_case_service
  requireVerifiedEventId: true
rule:
  type: calendar_duration_after_trigger
  duration:
    amount: 12
    unit: calendar_months
  timezone: UTC
  boundary: exclusive_at_start_of_deadline
  exampleOnly: true
  legalSourceRef: LEGAL-ASSESSMENT-PENDING
  nextReviewAt: "2027-01-01"
endOfPurpose:
  action: restrict_then_erase_as_applicable
  subjectRightsMayShorten: true
  crossPurposeRetainRequiresSeparateRule: true
  applicableHold:
    registryRef: scoped_hold_register
    noIndefiniteHold: true
copies:
  - source_support_db
  - support_search_index
  - support_attachment_bucket
  - support_analytics_mart
  - helpdesk_processor
backup:
  lifecycleRef: SUPPORT-BACKUP-POLICY
  requireRightsReapplyOnRestore: true
execution:
  actor: scoped_lifecycle_worker
  requirePolicyVersion: true
  verifyEveryDestination: true
  allowPartialStatus: true
evidence:
  classification: minimal_metadata
  storageRef: protected_lifecycle_audit
approval:
  business: pending
  privacyLegal: pending
  security: pending
```

**All numbers and codes here are training assumptions.** In real operations, replace `example_not_approved` and `pending` states with sourced, authorized decisions. Syntactically valid YAML **neither creates a legal basis nor guarantees real deletion**.

## 32. SQL: Storing Milestones, Decisions, and Querying Due Candidates

The examples below focus on **identifying candidate records**, not issuing a raw delete across all rows.

### 32.1. Simple Relational Model

```sql
-- Illustrative schema, not a production-ready migration.
CREATE TABLE governance.retention_decisions (
    decision_id          UUID PRIMARY KEY,
    tenant_id            TEXT NOT NULL,
    resource_ref         TEXT NOT NULL,
    dataset_id           TEXT NOT NULL,
    purpose_id           TEXT NOT NULL,
    policy_id            TEXT NOT NULL,
    policy_version       INTEGER NOT NULL,
    trigger_event_ref    TEXT NOT NULL,
    trigger_at           TIMESTAMPTZ NOT NULL,
    deadline_at          TIMESTAMPTZ NOT NULL,
    state                TEXT NOT NULL,
    end_action           TEXT NOT NULL,
    updated_at           TIMESTAMPTZ NOT NULL,
    CHECK (deadline_at >= trigger_at),
    CHECK (state IN (
        'scheduled', 'restricted', 'held',
        'eligible', 'purge_running', 'partial', 'verified'
    ))
);

CREATE TABLE governance.retention_holds (
    hold_id              UUID PRIMARY KEY,
    tenant_id            TEXT NOT NULL,
    resource_ref         TEXT NOT NULL,
    purpose_id           TEXT NOT NULL,
    scope_ref            TEXT NOT NULL,
    approval_ref         TEXT NOT NULL,
    active               BOOLEAN NOT NULL,
    review_due_at        TIMESTAMPTZ NOT NULL,
    created_at           TIMESTAMPTZ NOT NULL
);
```

Real structures may also need **field scope, controller role, legal source, end-action version, destinations, and dataset-level hold scope**. One row per purpose clarifies individual purposes, yet physical deletion still requires **verifying every purpose/hold linked to that resource** first.

### 32.2. Querying Due Candidates

```sql
SELECT
    r.decision_id,
    r.tenant_id,
    r.resource_ref,
    r.dataset_id,
    r.purpose_id,
    r.policy_id,
    r.policy_version,
    r.deadline_at
FROM governance.retention_decisions AS r
WHERE r.state = 'scheduled'
  AND r.deadline_at <= CURRENT_TIMESTAMP
  AND NOT EXISTS (
    SELECT 1
    FROM governance.retention_holds AS h
    WHERE h.active = TRUE
      AND h.tenant_id = r.tenant_id
      AND h.resource_ref = r.resource_ref
      AND h.purpose_id = r.purpose_id
  )
ORDER BY r.deadline_at
LIMIT 200;
```

**Warning:** This query only identifies **candidates for a single purpose**; it does not prove physical deletion is permitted. Absence of a hold in this table also does not rule out another legal obligation or an unsynced request. The lifecycle orchestrator must re-check processing eligibility, active purposes, rights, scope, policy freshness, row/field authorization, and destinations **at execution time**.

### 32.3. Do Not Self-Grant DELETE Privileges

- The scheduler query should hold scoped metadata read privileges, not superuser roles.
- Deletion workers need narrow privileges per dataset/tenant/action, never `DROP SCHEMA`.
- Each command carries an idempotency key, policy version, and audit trail.
- Use transactions/row locks appropriately to prevent overlapping jobs, without **locking the DB indefinitely**.
- Deleting at source does not automatically delete caches, vendors, or backups.
- Avoid unassessed `CASCADE` deletes that may affect other people's records.
- Implement partial/retry workflows and post-action verification.

## 33. TypeScript: Controlled Calendar-Date Deadline Calculation

This snippet illustrates computing **calendar dates** from a verified trigger. It does not determine lawfulness and does not delete data directly. It **separates deadline computation** from **execution decisions** for testability.

```ts
type CalendarDuration =
  | { unit: "days"; amount: number }
  | { unit: "calendar_months"; amount: number }
  | { unit: "calendar_years"; amount: number };

type RetentionPolicy = {
  id: string;
  version: number;
  approved: boolean;
  datasetId: string;
  purposeId: string;
  triggerName: string;
  duration: CalendarDuration;
  action: "erase" | "review_and_restrict";
};

type VerifiedTrigger = {
  datasetId: string;
  purposeId: string;
  eventName: string;
  eventId: string;
  effectiveDateUTC: string; // YYYY-MM-DD, normalized per policy.
  verified: boolean;
};

type ScopedHold = {
  datasetId: string;
  purposeId: string;
  active: boolean;
  authorized: boolean;
};

type RetentionResult =
  | { state: "rejected"; reason: string }
  | { state: "scheduled"; deadlineUTC: string }
  | { state: "held"; deadlineUTC: string }
  | {
      state: "eligible_for_workflow";
      deadlineUTC: string;
      proposedAction: RetentionPolicy["action"];
    };

function parseDateOnly(value: string): Date | null {
  if (!/^\d{4}-\d{2}-\d{2}$/.test(value)) return null;
  const [year, month, day] = value.split("-").map(Number);
  // Bounded for example purposes; production needs full time rules.
  if (year < 1970 || year > 2199 || month < 1 || month > 12) {
    return null;
  }
  const date = new Date(Date.UTC(year, month - 1, day));
  if (
    date.getUTCFullYear() !== year ||
    date.getUTCMonth() !== month - 1 ||
    date.getUTCDate() !== day
  ) {
    return null;
  }
  return date;
}

function formatUTCDate(date: Date): string {
  return date.toISOString().slice(0, 10);
}

function addCalendarMonthsClamped(date: Date, amount: number): Date {
  const firstOfTargetMonth = new Date(
    Date.UTC(date.getUTCFullYear(), date.getUTCMonth() + amount, 1),
  );
  const lastDayOfTargetMonth = new Date(
    Date.UTC(
      firstOfTargetMonth.getUTCFullYear(),
      firstOfTargetMonth.getUTCMonth() + 1,
      0,
    ),
  ).getUTCDate();
  const targetDay = Math.min(date.getUTCDate(), lastDayOfTargetMonth);
  return new Date(
    Date.UTC(
      firstOfTargetMonth.getUTCFullYear(),
      firstOfTargetMonth.getUTCMonth(),
      targetDay,
    ),
  );
}

function addDuration(date: Date, duration: CalendarDuration): Date | null {
  const { amount } = duration;
  if (!Number.isSafeInteger(amount) || amount <= 0 || amount > 1200) {
    return null;
  }
  switch (duration.unit) {
    case "days": {
      const result = new Date(date.getTime());
      result.setUTCDate(result.getUTCDate() + amount);
      return result;
    }
    case "calendar_months":
      return addCalendarMonthsClamped(date, amount);
    case "calendar_years":
      return addCalendarMonthsClamped(date, amount * 12);
  }
}

function evaluateRetention(
  policy: RetentionPolicy,
  trigger: VerifiedTrigger,
  scopedHold: ScopedHold | null,
  todayUTC: string,
): RetentionResult {
  if (!policy.approved || !trigger.verified || !trigger.eventId) {
    return { state: "rejected", reason: "unverified_policy_or_event" };
  }
  if (
    policy.datasetId !== trigger.datasetId ||
    policy.purposeId !== trigger.purposeId ||
    policy.triggerName !== trigger.eventName
  ) {
    return { state: "rejected", reason: "trigger_scope_mismatch" };
  }

  const start = parseDateOnly(trigger.effectiveDateUTC);
  const today = parseDateOnly(todayUTC);
  if (!start || !today) {
    return { state: "rejected", reason: "invalid_calendar_date" };
  }

  const end = addDuration(start, policy.duration);
  if (!end) return { state: "rejected", reason: "invalid_duration" };
  const deadlineUTC = formatUTCDate(end);

  const holdApplies =
    !!scopedHold &&
    scopedHold.authorized &&
    scopedHold.active &&
    scopedHold.datasetId === policy.datasetId &&
    scopedHold.purposeId === policy.purposeId;

  if (holdApplies) return { state: "held", deadlineUTC };
  if (today.getTime() < end.getTime()) {
    return { state: "scheduled", deadlineUTC };
  }
  return {
    state: "eligible_for_workflow",
    deadlineUTC,
    proposedAction: policy.action,
  };
}
```

### 33.1. What the Code Model Does Not Cover

- This is **date-only UTC**, not local timezone or fiscal rules across all jurisdictions. Production must translate legal milestones into approved cutoffs without confusing **calendar dates** and **exact instants**.
- The function does not know **whether other active purposes remain on the real dataset**. `eligible_for_workflow` **is not permission for physical deletion**.
- `scopedHold = null` is safe only if the hold registry was reliably queried; never assume no hold exists due to a disconnected service.
- No consent, rights, statutory minimum/maximum, controller role, vendor, backup, or record-collision logic is included. Those must be controlled by the workflow.
- `approved`/`verified` must come from **backend registries/sources-of-truth**, never client JSON.
- Year and duration bounds are test assumptions; do not apply to unreviewed legal policies.
- A rule using `calendar_years` differs from “365 days” on leap days and month-ends.
- Upon consent withdrawal or early rights orders, purpose gates may block use **before the deadline**.
- Triggers modified after a rule takes effect require audit and verification; never silently use update timestamps as new milestones.

### 33.2. Policies Missing Triggers Must Not Retain Indefinitely

An account without `account_closed_at` cannot compute an account-closure deadline; yet it must have a **review date or anomaly signal** to catch forgotten records. When events are missing or errored, send the case to **pending review**, restrict access conditionally, and never extend 100 years or use today's date as the trigger.

## 34. Vitest: Testing Deadlines, Scope, Legal Holds, and Calendar Dates

The examples below can serve as a starting point for tests in a TypeScript project; **they have not been executed in this repository**.

```ts
import { describe, expect, it } from "vitest";

const policy: RetentionPolicy = {
  id: "support-demo",
  version: 1,
  approved: true,
  datasetId: "support_ticket",
  purposeId: "resolve_case",
  triggerName: "case_closed",
  duration: { unit: "calendar_months", amount: 1 },
  action: "review_and_restrict",
};

const trigger: VerifiedTrigger = {
  datasetId: "support_ticket",
  purposeId: "resolve_case",
  eventName: "case_closed",
  eventId: "evt-001",
  effectiveDateUTC: "2026-01-31",
  verified: true,
};

describe("retention deadline evaluator", () => {
  it("clamps January 31 to February 28 in 2026", () => {
    expect(evaluateRetention(policy, trigger, null, "2026-02-27"))
      .toEqual({ state: "scheduled", deadlineUTC: "2026-02-28" });
    expect(evaluateRetention(policy, trigger, null, "2026-02-28"))
      .toEqual({
        state: "eligible_for_workflow",
        deadlineUTC: "2026-02-28",
        proposedAction: "review_and_restrict",
      });
  });

  it("handles leap years without using 365 days as a year", () => {
    expect(evaluateRetention(
      {
        ...policy,
        duration: { unit: "calendar_years", amount: 1 },
      },
      { ...trigger, effectiveDateUTC: "2024-02-29" },
      null,
      "2025-02-28",
    )).toMatchObject({
      state: "eligible_for_workflow",
      deadlineUTC: "2025-02-28",
    });
  });

  it("does not accept another purpose or dataset", () => {
    expect(evaluateRetention(
      policy,
      { ...trigger, purposeId: "marketing" },
      null,
      "2026-03-01",
    )).toEqual({
      state: "rejected",
      reason: "trigger_scope_mismatch",
    });
  });

  it("denies unverified input and inactive policy", () => {
    expect(evaluateRetention(
      policy,
      { ...trigger, verified: false },
      null,
      "2026-03-01",
    )).toMatchObject({ state: "rejected" });
    expect(evaluateRetention(
      { ...policy, approved: false },
      trigger,
      null,
      "2026-03-01",
    )).toMatchObject({ state: "rejected" });
  });

  it("recognizes a scoped authorized hold", () => {
    expect(evaluateRetention(
      policy,
      trigger,
      {
        datasetId: "support_ticket",
        purposeId: "resolve_case",
        active: true,
        authorized: true,
      },
      "2026-03-10",
    )).toEqual({ state: "held", deadlineUTC: "2026-02-28" });
  });

  it("does not expand a hold from another purpose", () => {
    expect(evaluateRetention(
      policy,
      trigger,
      {
        datasetId: "support_ticket",
        purposeId: "marketing",
        active: true,
        authorized: true,
      },
      "2026-03-10",
    )).toMatchObject({ state: "eligible_for_workflow" });
  });

  it("rejects invalid calendar values", () => {
    expect(evaluateRetention(
      policy,
      { ...trigger, effectiveDateUTC: "2026-02-30" },
      null,
      "2026-03-01",
    )).toMatchObject({ state: "rejected" });
  });

  it("does not automatically extend deadline on re-ingestion", () => {
    expect(evaluateRetention(
      policy,
      trigger, // original event remains Jan 31
      null,
      "2026-03-01",
    )).toMatchObject({
      state: "eligible_for_workflow",
      deadlineUTC: "2026-02-28",
    });
  });
});
```

**Illustrative calculations require integration testing** against real legal policies, databases, and jobs. A passing unit test on dates does not prove replicas, vendors, or backups were processed, nor that local timezone cutoffs in other jurisdictions match requirements.

## 35. Lifecycle Orchestrator: From “Expired” to “Processed”

A retention engine must not collapse everything into a cron `DELETE FROM data WHERE created_at < now() - interval 'X days'`. Work must pass through **authorized decisions, scoped execution, reconciliation, and per-location states**.

### 35.1. Suggested Flow

```mermaid
flowchart TD
    A["Approved retention rules + verified trigger events"] --> B["Compute deadline + purpose-specific decision"]
    B --> C["Candidate scheduler"]
    C --> D{"Re-check policy, rights, holds, other purposes?"}
    D -->|"Incomplete/unknown"| X["Stop, restricted or needs review"]
    D -->|"Not yet due"| S["Scheduled; review again"]
    D -->|"Eligible scoped subset"| E["Authorized lifecycle command"]
    E --> F1["OLTP / source"]
    E --> F2["Cache / search / CDN"]
    E --> F3["Warehouse / AI features"]
    E --> F4["Temporary exports / object versions"]
    E --> F5["Processor / subprocessor"]
    E --> F6["Backup restoration controls"]
    F1 --> G["Reconcile command+scope+destination"]
    F2 --> G
    F3 --> G
    F4 --> G
    F5 --> G
    F6 --> G
    G --> H{"Required actions verified?"}
    H -->|"No"| I["Partial/failure: retry and owner"]
    I --> D
    H -->|"Yes"| J["Verified completion for approved scope"]
```

### 35.2. Command Requirements

A command needs: `commandId`, `tenantId`, `resourceRef`, `dataClass`, `purposeId`, `ruleId`, `policyVersion`, `sourceTriggerId`, `deadlineAt`, `action`, `approvedScopeDigest`, `createdAt`, and `expiresAt` where applicable. All approval attributes must come from **server-side registries**, never clients.

- Prevent duplicates via idempotency keys bound to scope and version.
- Re-check **current conditions at point of execution** before deleting or moving to restricted storage.
- Reject if policy changed while an older job has not reconciled.
- Never let a tenant A job pivot to tenant B via a message parameter.
- Never let consumers upgrade `restrict` to `hard delete`.
- Bound batch/chunk sizes, rates, and data access permissions.
- Mark `verified` only when evidence covers every required destination in scope.
- Records unable to process immediately enter an **exception register** with an owner and deadline, rather than vanishing from reports.

### 35.3. Do Not Physically Delete While Another Valid Purpose Remains

If a record still serves academic proof, the lifecycle service may **delete analytics copies or block marketing**, without deleting the authoritative record. Physical deletion requires a decision spanning **all purpose scopes** and related obligations. **Expiry of one purpose ≠ right to DELETE the entire record.**

## 36. Governance, Monitoring, and Exception Handling

A retention policy is trustworthy only with accountable owners, review milestones, and drift detection.

### 36.1. Who Does What?

| Role | Responsibility |
| --- | --- |
| Product/purpose owner | Justifies retention needs and purpose end milestones |
| Data owner | Confirms datasets, fields, lineage, and source-of-truth |
| Privacy/Legal | Cross-checks regulations, bases, subject rights, retention terms, and exceptions |
| Records manager (if any) | Specialized archival records, retention schedules |
| Security | Permissions, keys, storage, logs, and risk reduction |
| Engineering | Triggers, policy engine, cleanup, and APIs/DBs |
| Data/AI | Raw/aggregates, features, embeddings, outputs, and TTLs |
| SRE/Operations | Backup rotation, restore guards, job reliability |
| Vendor owner/Procurement | DPAs, subprocessors, export/delete attestations |
| DSAR/Support | Rights handoffs and honest responses |
| QA | Negative tests, boundary dates, runtime testing |
| Management | Resolves risks, missing technical capabilities, and resource priorities |

### 36.2. Policy Changes Must Not “Silently Extend”

Changing from 30 to 180 days **is not a simple infrastructure config tweak**. You must:

1. Record the reason/purpose and affected datasets.
2. Check legal basis, contracts, notices, and rights.
3. Review records already due or processed; **never auto-restore deleted data**.
4. Assess impacts on processors, exports, backups, and AI features.
5. Obtain appropriate owner approvals with policy version and effective date.
6. Update code/schedules, tests, monitoring, and accountability records.
7. Check whether privacy notices or impact assessments need updating.
8. When shortening periods, establish a remediation plan and deadline for **already overdue data**.

**Never execute a policy change by running UPDATE on all `retention_until` fields to a farther date and declaring compliance.**

### 36.3. Useful Operational Metrics

| Metric | Meaning | Interpretation Warning |
| --- | --- | --- |
| % datasets with approved retention policy | Policy coverage | Registry may omit real copies |
| % records with valid triggers | Timestamp quality | Do not default to ingested time |
| Records due awaiting processing | Job latency | Must separate holds and errors |
| % purge commands reconciled | Execution verification | Do not count “job queued” as done |
| Holds overdue for review | Indefinite retention risk | Do not auto-delete genuinely obligated records |
| Vendors missing ACKs | Recipient gap | HTTP 200 is not deletion evidence |
| Age of temp files, DLQs, and caches | Detects out-of-scope data | Small volumes can still be sensitive |
| Backup restore drills passing rights replay | Correct-rights recovery | Technical restore success is insufficient |
| Unapproved policy changes | Detects drift | Target 0, backed by real audits |
| Datasets marked “unknown retention” | Inventory gaps | Do not treat unknown as unlimited |
| Blocked out-of-scope early deletions | Prevents losing valid data | Do not use deny rate as sole KPI |
| Exception resolution time | Backlog management | Never auto-close to inflate metrics |

### 36.4. Keep Evidence Minimized

Store **decision ID, policy version, protected resource ref, tenant/purpose, command ID, timestamp, actor/service, counts, per-target status, and reason/hold ref**. Do not copy full learner profiles or submissions into audit logs. **Deletion evidence itself has retention and access rules**; do not keep it forever by default.

## 37. Retention Period Determination and Execution Test Matrix

The test suite below uses **synthetic data**, at least two tenants, multiple purposes, and out-of-order events. Fixture numbers are illustrative, **not statutory periods**.

| ID | Scenario | Expected Result |
| --- | --- | --- |
| RET-01 | PII dataset has no purpose | Policy cannot default to “keep forever” |
| RET-02 | Purpose exists without owner | Approval blocked; remediation owner assigned |
| RET-03 | Policy sets `legalRef=unknown` | Policy not considered approved |
| RET-04 | Ops wants longer retention because storage is cheap | Purpose/basis review required; no automatic increase |
| RET-05 | Table mixes email, grades, and consent across purposes | Split fields/records or enforce per-purpose access |
| RET-06 | Export file created 04/10 08:30Z, 7-day rule | Exact deadline 04/17 08:30Z |
| RET-07 | Ticket closed 01/31, one calendar month rule | Clamps to 02/28 in non-leap year |
| RET-08 | Ticket closed 01/31 leap year, one calendar month rule | Clamps to 02/29 in leap year |
| RET-09 | Trigger 2024-02-29, add one calendar year | Follows approved month-end rule |
| RET-10 | Code uses 365 days instead of one calendar year | Boundary regression catches defect |
| RET-11 | Law counts from fiscal year-end, code uses `created_at` | Test fails due to wrong trigger |
| RET-12 | Event has invalid timestamp 2026-02-30 | Rejected and flagged for verification |
| RET-13 | Client modifies course completion date | Not trusted as retention clock source |
| RET-14 | Missing trigger because course is unfinished | Awaiting trigger with review; not unmonitored forever |
| RET-15 | 2024 event replayed and ingested in 2026 | Original milestone preserved |
| RET-16 | Read or login updates `updated_at` | Academic retention does not auto-extend |
| RET-17 | Learner finished Course A, Course B still open | Course A copies not extended unless policy requires |
| RET-18 | Token expired yet session is still served | Revocation/use gate blocks at the exact milestone |
| RET-19 | Rule uses UTC while obligation specifies local date | Timezone/cutoff conversion must be approved |
| RET-20 | Data source has conflicting timestamps | Rejected / reconciled against authoritative source |
| RET-21 | One purpose expires, purpose B still needs subset | Halt A, keep minimum needed for B |
| RET-22 | `MAX(A,B)` lets marketing use data until B expires | Purpose gate denies |
| RET-23 | Subject withdraws marketing consent before deadline | Consent-dependent processing stops |
| RET-24 | Marketing consent withdrawn, academic record still required | Authoritative record not wrongly deleted |
| RET-25 | Withdrawal arrives after batch already queued | Worker re-checks current state |
| RET-26 | Old snapshot restores `consent=true` | Rights version guard blocks |
| RET-27 | Valid erasure request arrives before scheduled deadline | Re-evaluated early; not rejected merely as not expired |
| RET-28 | Erasure request involves multi-person group work | Third-party rights separated; no blind deletion |
| RET-29 | Request from unverified representative | No disclosure or deletion prior to verification |
| RET-30 | Subject restricts one purpose while hold keeps evidence | Normal purposes restricted; justified portion preserved |
| RET-31 | Hold lacks scope, states “all tenant” | Rejected as automatic exception |
| RET-32 | Hold review deadline passed | Escalation review; no silent extension |
| RET-33 | Hold released after original deadline | Re-evaluated and processed; clock not reset |
| RET-34 | One person's hold applied to another person | Tenant/subject/record scope blocks |
| RET-35 | Legal duty applies to invoices, engine keeps raw browsing events | Classification/purpose test fails |
| RET-36 | Raw card data retained because invoice is needed | Minimization/segregation review fails |
| RET-37 | Assignment drafts kept like issued certificates | Classification rule fails |
| RET-38 | Grade corrected while analytics keeps stale value | Correction propagation check catches |
| RET-39 | ID verification file in ticket kept as long as metadata | Field/attachment-specific review |
| RET-40 | Groundless ticket reopen to prolong retention | Event authorization and review |
| RET-41 | Error log contains full API token and email | Data minimization/redaction test fails |
| RET-42 | One incident puts hold on all company logs | Scope narrowed to necessary data |
| RET-43 | Raw event aggregated but raw copy kept past limit | Expiry/lineage check detects |
| RET-44 | Single-learner aggregate labeled anonymous | Disclosure/linkability review fails |
| RET-45 | Feature/vector store keeps profile after purpose ends | Rights/retention propagation |
| RET-46 | AI vendor claims “untrained” without method/evidence | Status under review; never auto-verified |
| RET-47 | Analytics copy gets new `ingested_at` and extends retention | Original trigger/source version preserved |
| RET-48 | Subprocessor keeps contact after primary processor deletes | Vendor branch remains partial |
| RET-49 | Vendor returns HTTP 200 on receiving delete request | Not marked complete |
| RET-50 | Signed URL expired yet export file remains | Object cleanup and storage version check |
| RET-51 | Cache still serves expired profile after source deletion | Cache invalidation/probe |
| RET-52 | Search index returns results after source deletion | Index cleanup/reconciliation |
| RET-53 | DLQ keeps full PII payload without TTL | Retention exception and cleanup |
| RET-54 | Event broker replay restores deleted record | Point-of-use rights/purpose gate |
| RET-55 | Backup restored before applying rights ledger | No serving until replay verified |
| RET-56 | Immutable backup still within window | Rule, isolation/expiry/owner; never claims full erasure |
| RET-57 | Shared multi-tenant KMS key deleted | Must not affect other tenants' data |
| RET-58 | Cryptographic erasure while plaintext exports remain | Full-scope sanitization not confirmed |
| RET-59 | Job runs DELETE for purpose A while record keeps purpose B | No physical delete without full scope review |
| RET-60 | Delete command missing tenant filter | Authorization gate blocks |
| RET-61 | Worker receives expired/mismatched policy version | Reject / re-evaluate |
| RET-62 | Job retries same command ID | Idempotent, no wrong deletions |
| RET-63 | Job succeeds on OLTP but fails on vendor | Workflow marked partial with owner |
| RET-64 | Overdue cleanup job reports “completed” when merely queued | Accurate state evidence |
| RET-65 | Policy update extends retention on already-deleted data | Deleted records never restored |
| RET-66 | Policy update shortens period without scanning backlog | Catch-up schedule and controls |
| RET-67 | Export file on staff laptop missing from data map | Data inventory/egress review |
| RET-68 | RLS protects DB while storage bucket is public | Runtime/ACL integration test fails |
| RET-69 | Dataset under hold in Tenant A expires in Tenant B | No cross-tenant blocking or deletion |
| RET-70 | Audit log stores full learner record to prove erasure | Audit minimization fails |
| RET-71 | Backup policy changed without owner/privacy review | Change-control gate |
| RET-72 | Employee sets retention deadline to year 2100 | Unauthorized policy mutation blocked |
| RET-73 | Children's rule handled like ordinary dataset | Data class/age-policy review |
| RET-74 | Deadline falls on DST day in another region | Jurisdiction-specific timezone/instant test |
| RET-75 | Former processor past contract still receives new data | Connector offboarding gate |
| RET-76 | Independent vendor with own retention duty ordered to wipe all | Roles distinguished and scope handled |
| RET-77 | Dataset has `unknown_retention` with no reviewer | Alert + accountable owner |
| RET-78 | After deletion, BI retains old snapshot file | Export/cache lifecycle test |
| RET-79 | All unit tests pass while object versions keep PII | Integration/version inventory catches |
| RET-80 | Marked verified while one destination stays pending | Workflow closure gate blocks |

### 37.1. What Evidence Should Test Cases Produce?

Each case needs **data class, tenant, purpose, owner, policy/version, trigger event, source timestamp, calendar rule, legal reference, expected deadline, rights/hold state, actual action, destinations, outcome, and proof**. For legally related tests, specify **which legal question is tested**, without pretending code assertions prove legal adequacy.

### 37.2. Beyond Unit Tests

- **Unit:** date math, calendars, scope, action states.
- **Contract/schema:** fields/purposes/triggers/owners in data maps.
- **API:** object-level, tenant, rights/consent requests.
- **Storage:** TTLs, object versions, ACLs, KMS, replication.
- **ETL/BI:** raw/derived retention, search/caches, exports.
- **Queue:** retries, DLQs, replay, idempotency.
- **Vendor:** callbacks/attestations and rights handling.
- **Restore drill:** reapplying decisions after snapshot restore.
- **Incident/tabletop:** holds, evidence needs, complaints.
- **Production monitoring:** backlogs, policy drift, genuine overdue data.

**Run tests only within authorized scope using synthetic or approved test data**, avoiding breaches inside testing itself.

## 38. Case Study: Retention Decisions for a Multi-School Learning Platform

### 38.1. Context

Platform A serves School X and School Y. A learner may study concurrently at both schools. Systems include:

- `identity_db`: accounts, emails, login events;
- `learning_db`: progress, enrollments, submissions, grades;
- `certificate_service`: issued certificates, corrections/revocations;
- `support_crm`: tickets, attachments, notes;
- `billing_provider`: transactions and vouchers;
- `event_broker`: learning, consent, and lifecycle events;
- `analytics_warehouse`: raw events, dashboards, personal features;
- `ai_feature_store`: features predicting learners needing help;
- `marketing_vendor`: opt-in mailing lists;
- `object_storage`: CSV exports, submissions, temp files;
- `backup_archive`: snapshots and recovery logs;
- `rights_service`: subject requests, restriction/erasure states.

Current issues:

1. Every table has `retention=5y` from `created_at`.
2. Every learner login updates `updated_at` on the full profile.
3. Marketing vendor keeps contacts after learner withdraws consent.
4. Backups restore previously deleted profiles.
5. Analytics keeps raw events for “possible AI training”.
6. System applies the same policy to children's and adults' classes.
7. Support has a quick-delete button without checking holds or certificate duties.

**Goal:** establish properly scoped retention without losing required records, extending retention baselessly, or restarting stopped purposes.

### 38.2. Classify by Purpose Before Picking Durations

| Group / Stream | Purpose | Trigger to Identify | Sample Decision |
| --- | --- | --- | --- |
| Active account | Service delivery | Account/enrollment state | Retain needed account data within valid scope |
| Draft submissions | Authoring content | Draft lifecycle | Separate short limit; never inherit certificate period |
| Confirmed grades | Academic/certification | Finalization/correction event | Verify sector laws/rules before setting duration |
| Certificates | Outcome verification | Issue/revoke event | Separate rule per real conditions |
| Closed tickets | Support | Finally closed event | Illustrative month rule + separate attachment handling |
| Invoices | Accounting/billing | Record milestone / statutory period | Never choose years arbitrarily |
| Routine logs | Operations/security | Event UTC timestamp | Shorter than academic if appropriate, minimize payload |
| Marketing profiles | Valid campaigns | Campaign/purpose/rights state | Stop when conditions end; never reset on vendor switch |
| Raw analytics | Quality metrics | Event timestamp | Aggregate then delete raw per rule |
| AI features | Approved support purpose | Feature validity/purpose end | Review model outputs and provenance |
| Temp exports | File delivery | Export ready/download policy | Explicit TTL and evidenced cleanup |
| Backups | Recovery | Snapshot timestamp | Rotation and rights replay; never treat as active source |

### 38.3. Three Scenarios to Resolve

**Scenario A — Learner X closes account while holding a certificate.** Stop account processing when conditions end, delete/minimize unneeded fields; keep **valid record subsets and minimal data** if rules/conditions are verified, restricting access. Never choose “delete everything” or “keep the whole profile” just because one record type remains needed.

**Scenario B — Learner withdraws marketing consent while old events sit in the queue.** Record per-purpose rights, broadcast state to vendor and CRM, have workers check at send time, and reconcile warehouse/feature copies within scope. If a minimal suppression marker is needed/permitted, separate its data class and retention; stop using the marketing profile.

**Scenario C — Backup restore during incident recovery.** Restore into a non-serving zone, replay post-snapshot events including corrections, withdrawals, erasures, and restrictions; verify tenant/purpose state before opening APIs. Never let a 2025 snapshot resurrect data validly processed in 2026.

### 38.4. Acceptance Matrix

Operations concludes retention is properly implemented only when:

1. Data map explicitly identifies sources, copies, and owners.
2. Legal/business reviews cover grades, certificates, and invoices without using assumed numbers.
3. Trusted triggers cover all events and never reset on reads/ETL/replay.
4. Policy table covers purpose/tenant/data class, splitting multi-purpose cases.
5. Rights/hold/consent gates operate at processing points.
6. Backup/processor/subprocessor status and residual review schedules exist.
7. Scoped temp/log cleanup runs without unrestricted export access.
8. Tests cover month-ends, leap years, DST where relevant, and late events.
9. Tests verify early rights erasure and prevent accidental deletion of required records.
10. Restore tests verify rights replay before serving.
11. Execution reconciliation clearly separates partial and verified states.
12. Notices and accountability records match real rules.

### 38.5. Practical Roadmap

**Phase 1:** halt creation of unnecessary raw copies, build purpose-based inventories, and address high-risk logs/exports.

**Phase 2:** design data contracts and a retention policy registry with owners, legal sources, and versions; add trusted trigger events.

**Phase 3:** deploy jobs following *candidate → eligibility → scoped action → reconciliation* on subsets using synthetic data—never sudden bulk deletes.

**Phase 4:** extend to caches, BI, vendors, backup/restore, and DSAR propagation; track open exceptions.

**Phase 5:** conduct periodic reviews, detect schema/purpose drift, adapt to legal/condition changes, and continuously test restores.

## 39. Common Anti-Patterns

| Anti-Pattern | Why It Is Wrong | Fix |
| --- | --- | --- |
| “Keep all data 5 years” | Ignores distinct purposes and duties | Matrix by data class/purpose |
| “No expiry date means keep forever” | Missing triggers/reviews | Pending + owner + review |
| “Use `created_at` for everything” | Wrong milestone for contracts/courses/terms | Source-of-truth triggers |
| “Use `updated_at` to reset TTL” | Reads/edits wrongly extend retention | Separate triggers from updates |
| “Month = 30 days, year = 365 days” | Calendar/legal errors | Explicit time calculation rules |
| “GDPR requires 5 years for all records” | No such blanket default | Check Article 5 and specific sources |
| “Vietnamese law mandates deleting all data after N days” | False overgeneralization | Read exact provisions and sector rules |
| “Research means indefinite retention” | Conditional exception, not blanket right | Review Art 89 and applicable law |
| “Active consent means keep forever” | Purpose/minimization still apply | Necessity + retention reviews |
| “Consent withdrawal deletes invoices too” | Other valid obligations may remain | Purpose-specific actions |
| “Held record stays usable for AI” | Holds do not grant new purposes | Restricted storage/access |
| “Holds need no review deadline” | Creates indefinite retention | Owners and re-evaluation |
| “Deleting primary DB finishes deletion” | Caches/vendors/backups remain | Deletion graph |
| “Hashed data is no longer personal” | Linkability and re-identification remain | Re-identification assessment |
| “Keep backups as long as desired because they are safe” | Lacks purpose/lifecycle | Isolation, rotation, restore controls |
| “Restore straight into production” | Resurrects old data and rights | Quarantine + rights replay |
| “GDPR Art 17 always mandates instant total erasure” | Subject to conditions and exceptions | Per-scope legal review |
| “Auto-delete every expired row via SQL” | May wipe obligated/other-purpose records | Eligibility + orchestrator |
| “Job queued equals deleted” | Unverified outcome | Per-destination evidence |
| “Vendor said done so it is enough” | Misses scope and subprocessors | Attestations and verification |
| “Logs are not PII” | IPs/tokens/payloads are linkable | Classification + minimization |
| “Retention audits stay forever” | Creates a new personal data store | Retention for evidence |
| “Use last year's data for AI since DB still has it” | Confuses storage with permission to use | Processing purpose gates |
| “Change policies without testing” | Drift, premature deletion, over-retention | Change control/regression |
| “Tenant A still needs it so Tenant B keeps it” | Cross-tenant leaks and over-retention | Scoped tenant policies |

## 40. Retention Period Determination Checklist

- [ ] Defined processing purposes and data classes per group/tenant.
- [ ] Checked applicable laws, sector rules, contracts, and specific duties.
- [ ] Avoided applying one blanket number across datasets or copying assumed numbers.
- [ ] Assigned sources/owners for every duration, trigger, exception, and end action.
- [ ] Evaluated whether identifiable data is needed or can be minimized/aggregated/de-identified.
- [ ] Separated retention for accounts, grades, certificates, tickets, attachments, logs, invoices, and analytics.
- [ ] Prevented sensitive/children's data from inheriting ordinary record defaults.
- [ ] Bound trusted triggers: service end, case closure, period end, snapshot, or event.
- [ ] Documented timezones, calendars, inclusive/exclusive rules, leap years, and month-ends.
- [ ] Prevented `updated_at`/`ingested_at` from arbitrarily resetting deadlines.
- [ ] Policies include versions, effective dates, approvers, and next review dates.
- [ ] Missing triggers/sources/legal reviews enter pending states rather than indefinite retention.
- [ ] Separated **retention** rights from **usage** rights per purpose.
- [ ] Implemented handling for consent withdrawal, objection, restriction, rectification, and erasure.
- [ ] Scoped legal holds/exceptions include review dates and restricted purposes.
- [ ] Release of holds recalculates original deadlines rather than adding fresh durations.
- [ ] Prevented physical deletion while another valid scope requires partial retention.
- [ ] Prevented retaining extra fields/copies solely because of a separate narrow obligation.
- [ ] Built data maps covering source, cache, index, events, staging, BI, AI, exports, vendors, and backups.
- [ ] Processor/subprocessor copies have explicit contracts and lifecycles.
- [ ] Export/download files have expirations and scoped cleanup.
- [ ] Events/replays/backfills check rights/purpose state at point of use.
- [ ] Restores reapply rights/deletions/corrections before serving.
- [ ] Caches/CDNs/search/warehouses enforce TTLs/invalidations or equivalents.
- [ ] Deletion workflows enforce separate authorization, idempotency, scope, and retries.
- [ ] Technical admins/DBAs cannot arbitrarily alter retention rules.
- [ ] Purge commands record policy/trigger versions, reasons, evidence, and per-target outcomes.
- [ ] Workflows never mark complete while required vendors/backups/processors remain pending.
- [ ] Audits remain minimal without copying full personal records into evidence stores.
- [ ] Metrics track backlogs/holds/vendor ACKs/restore drills with accountable owners.
- [ ] Negative tests cover boundary dates, tenants, purposes, legal holds, rights, and data resurrection.
- [ ] Policy changes pass impact/legal/privacy reviews where relevant.
- [ ] Privacy notices and retention criteria match actual system behavior.
- [ ] Evidence suffices to account for both processed portions and justified exceptions.

## 41. Self-Check Questions and Exercises

### 41.1. Questions

1. How does a retention period differ from a retention schedule and a purge SLA?
2. Why can't the same number of years apply to invoices, logs, tickets, and certificates?
3. What principle does GDPR Article 5(1)(e) establish, and is there a default day count for all data?
4. What deletion/destruction triggers are associated with Article 14 of Law 91/2025/QH15?
5. If law sets a period from fiscal year-end, why shouldn't `created_at` be used?
6. How does a calendar month differ from a fixed 30 days on January 31?
7. What rule is required for one calendar year starting from February 29?
8. Why isn't `updated_at` always a valid trigger?
9. Does “retaining data” mean “allowed to use for marketing”?
10. When purpose A ends while purpose B still requires retaining a subset, what must happen?
11. Does withdrawing marketing consent automatically delete all learning records?
12. How must a pre-deadline erasure request from a subject be evaluated?
13. When may a legal hold apply, and why must its scope be limited?
14. Should the retention clock reset when a hold is released?
15. If children's data appears inside a support ticket, what must be evaluated?
16. Must identity verification attachments share the same retention as ticket metadata?
17. Why might raw analytics events need shorter retention than dashboard aggregates?
18. How do pseudonymization and anonymization affect retention classification?
19. Can model artifacts and embeddings still link back to individuals?
20. Which stores may retain copies after OLTP deletion?
21. Why can event replay “resurrect” data past its deadline?
22. When restoring a backup, what must happen before enabling product access?
23. What does HTTP 200 on a vendor delete request prove—and fail to prove?
24. Why should a scheduler produce **candidates** instead of immediately deleting every due row?
25. What evidence distinguishes `partial` from `verified`?
26. If a policy lacks a legal source, what should happen to existing records?
27. Under what principles must retention periods be disclosed in privacy notices?
28. Can a processor have different retention rules for its own billing data?
29. Why do deletion-proof logs also need their own retention period?
30. What triggers a review when changing retention from 30 days to 180 days?

### 41.2. Scenario Exercise

A platform serves Schools A and B. Data includes:

- `identity_db`, emails, and authentication;
- `enrollments`, submissions, grades, and certificates;
- `support_tickets` with attached ID document images;
- `billing_invoices` via a payment processor;
- `security_logs` storing IPs, user IDs, and error details;
- `event_broker` with a DLQ and replay capability;
- `analytics_mart` with raw events, metrics, and AI features;
- `marketing_vendor` receiving learner lists;
- `export_bucket` creating ZIP/CSVs for learner download;
- `backup_archive` taking daily snapshots;
- `rights_service` managing erasure, consent withdrawal, and restriction requests.

Three changes occur: (a) a learner finishes Course A and closes their account while certificate retention rules still require review; (b) the learner withdraws marketing consent while the vendor has queued events; (c) the system restores from a backup taken before a rights request was processed.

**Requirements:**

1. Classify data into at least **12 data classes** and **purpose IDs**.
2. Draw the flow **source → copies → recipients → retention → end action**.
3. Identify rules requiring verification before setting durations for grades, certificates, and invoices.
4. Build a table of **dataset × purpose × trigger × duration/criteria × legalRef × owner × copies**.
5. Write at least three illustrative retention rules with **hypothetical** durations, noting they are not statutory.
6. Calculate deadlines for a 7-day export file and a ticket adding one calendar month from Jan 31.
7. Explain leap-year/locale handling and the difference between UTC instants and date-only values.
8. Design trusted event sources and safeguards against client-modified triggers.
9. Handle Course A enrollment ending while School B remains active.
10. Design *purpose stop* before physical deletion if certificates must remain.
11. Build narrow hold states for a grade dispute with review/expiry.
12. Diagram rights flows for withdrawal, deletion, correction, and vendor propagation.
13. Design a backup restore gate preventing resurrection of deleted consents/records.
14. Propose minimal purge audit fields and audit retention.
15. Write a safe candidate-selection query that **does not delete automatically**.
16. Create a policy YAML with owner, trigger source, time format, action, hold, and destinations.
17. Design **at least 15 test cases** covering leap years, month-ends, event replay, missing triggers, holds, multi-tenancy, vendors, caches, and restores.
18. Define when a case counts as `verified` vs. `partial`.
19. Create KPIs detecting drift/backlogs without collecting extra unnecessary PII.
20. Draft a transparency notice explaining retention periods/criteria without overpromising.

**Grading criteria:** Solutions must demonstrate **clear legal/basis sources, trusted triggers, testable durations/criteria, purpose and copy scoping, subject rights, bounded holds, post-deadline handling, and defensible evidence**. “Keep 5 years then cron delete” fails the requirements.

## 42. Key Takeaways and References

- **Retention periods are rules tied to purposes and events**, not numbers pasted across an entire database.
- **Rules require clear legal/business sources:** minimum obligations, purpose limits, triggers, and data categories.
- **Start milestones matter as much as lengths**; `created_at`, `updated_at`, and course completion dates are not interchangeable.
- **Keeping is not permission to use.** When a purpose expires, halt its operations even if a narrower subset must remain under another obligation.
- **Subject rights and consent can change retention/use before deadlines**; evaluate specific conditions and exceptions.
- **Legal holds have scope, basis, and review cycles**, never unlimited retention passes.
- **Backups, vendors, events, caches, AI, exports, and audits all have lifecycles**; prevent replay/restore from resurrecting invalid processing.
- **Due ≠ deleted:** schedulers find candidates, orchestrators evaluate conditions, each sink returns evidence, and partial states track gaps.
- **Example day counts are not statutory durations.** Deploy real numbers only after verifying applicable instruments and obtaining approvals.

**Authoritative References:**

1. [Personal Data Protection Law No. 91/2025/QH15](https://vanban.chinhphu.vn/?docid=214590&pageid=27160) — particularly Article 4, Article 14, and processing rules, rights, and obligations by context.
2. [Decree 356/2025/ND-CP](https://vanban.chinhphu.vn/?docid=216387&pageid=27160) — implementing guidance for the Personal Data Protection Law.
3. [GDPR — Regulation (EU) 2016/679](https://eur-lex.europa.eu/eli/reg/2016/679/oj/eng/) — Articles 5(1)(e), 5(2), 13–14, 17, 25, 28, 30, 32, and 89.
4. [European Commission — Principles of personal data processing under the GDPR](https://commission.europa.eu/law/law-topic/data-protection/information-business-and-organisations/principles-gdpr_en) — *Storage limitation* section explaining storage periods, retention duties, and reviews.
5. [NIST SP 800-88 Rev. 2 — Guidelines for Media Sanitization (2025)](https://csrc.nist.gov/pubs/sp/800/88/r2/final) — media sanitization processes and copy handling.
6. [NIST Privacy Framework](https://www.nist.gov/privacy-framework) — lifecycle privacy risk governance.
7. [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html) — minimal logging, avoiding unnecessary secrets/PII.
8. [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html) — deny by default, verifying permissions on the right object and action.

This lesson is **educational and system-design guidance**, not a legal conclusion on retention for any specific record type. With real data, verify **current laws, party roles, training formats, processing purposes, sector duties, preservation conditions, technical enforceability, and evidence** before setting retention periods.

**Final question to answer for every dataset:** “If a learner asks **why this data still exists, when its clock started, when it expires, whether it can still be used, who holds copies, and who proves it was processed after expiry**, can the system answer using policies and evidence—or only point to a number hardcoded in a cron job?”
