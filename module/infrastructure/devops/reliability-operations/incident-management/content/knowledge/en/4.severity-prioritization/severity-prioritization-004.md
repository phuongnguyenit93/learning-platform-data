# Assessing Data Loss, Data Corruption, and Potential Information Exposure

In service incident management, a transaction returning success is not necessarily accurate; a healthy server cluster does not mean data has been recovered; a bug affecting a single tenant is not necessarily minor if that tenant's data was exposed externally. **Data loss, data corruption, and potential information exposure** are three impact types that must be assessed separately because their detection methods, reversibility, and consequences differ.

This lesson belongs to the **Severity and Prioritization** chapter of the **DEVOPS_INCIDENT_MANAGEMENT** module. Its goal is to help on-call engineers, Incident Commanders (ICs), data owners, and security teams coordinate from detection, severity assessment, harm containment, investigation, recovery verification, and urgent communication through to blameless postmortems and runbook improvement.

> **Decision Rule:** Evaluate data incidents based on **data nature, affected subject scope, actual or credible consequences, exposure/corruption duration, recoverability, and evidence certainty**. Never use HTTP error rates, customer percentages, or record counts as the sole yardstick.

The `SEV1–SEV4` levels used below are **an illustrative scale for learning how to reason**, not a universal standard. Organizations must apply their own approved severity definitions, security incident declaration mechanisms, evidence access controls, notification obligations, and recovery procedures.

## 1. Distinguishing Three Types of Data Impact

### 1.1. Data Loss

**Data loss** occurs when content that should have been retained or retrievable is no longer available as required by the business. The impact may be permanent or temporary; "unreadable right now" does not automatically prove data was deleted.

Examples:

- A user updates a profile successfully, yet the record disappears after a rollback or failover.
- Storage accidentally deletes a set of objects; backups only cover up to 30 minutes earlier.
- A queue drops unprocessed messages; orders never reach downstream systems.
- An unreachable partition makes data currently unreadable, even though the data still exists on healthy replicas.

Distinguish **loss of accessibility** from **loss of actual content**. Before proof exists, record "data inaccessible" rather than claiming "data permanently deleted". Even so, if the chance of permanent loss is significant, never delay escalation simply because proof is incomplete.

### 1.2. Data Corruption / Incorrect Data

**Data corruption** is a state where data or business outcomes violate agreed invariants, even though records still exist and APIs may return `200 OK`.

Common forms:

| Discrepancy Type | Example | Potential Consequence |
|---|---|---|
| Wrong value | Wrong price, tax, balance, entitlement, or reward points | Transaction disputes, financial loss, hard reconciliation |
| Wrong relation/state | Payment recorded yet order remains pending | Wrong fulfillment, erroneous refunds, inconsistent user experience |
| Duplicate writes | One payment generates two ledger credit effects | Duplicate billing, inaccurate accounting records |
| Missing writes | Part of a batch was not updated while the job reported success | Incomplete reports, downstream systems making wrong decisions |
| Data stale beyond threshold | Inventory screen shows data from hours ago | Overselling, decisions made on outdated data |
| Wrong party/key | Attaching customer A's document to B's order | Both corrupt data and potential information exposure |

Systems using **eventual consistency** may temporarily show differences across replicas within their designed bounds. Treat it as an incident only when divergence exceeds business contracts, violates invariants, causes harm, or persists beyond permitted thresholds; specify the threshold and comparison timestamp.

### 1.3. Potential Information Exposure

**Information exposure** concerns confidentiality: data is displayed, transmitted, stored, or accessible beyond authorized scope. A misconfiguration creating an unauthorized access path constitutes **potential exposure**, even without evidence that anyone viewed it; never equate "no access logs seen" with "nobody accessed it".

Examples:

- An API lacks object-level authorization checks, allowing Tenant A to read Tenant B's data.
- An exported report file containing sensitive information is placed at a public URL.
- Tokens, credentials, or user data appear in broadly shared logs.
- Snapshots/backups containing sensitive information are granted improper read permissions.
- A notification email sends a document to an unauthorized recipient.

Distinguish investigation states:

| State | What Is Known | How to Phrase |
|---|---|---|
| **Vulnerability/misconfiguration detected** | Suspicious access path or config exists; not yet verified if data is readable | "Potential access outside authorized scope; verifying" |
| **Unauthorized readability confirmed** | Proven that an unauthorized account can read content | "Confirmed unauthorized access path; actual access events not yet verified" |
| **Evidence of actual access/sharing** | Logs, audits, partner reports, or other proof confirm the event | "Confirmed unauthorized access/sharing within audited scope" |
| **Not fully determined** | Missing logs, data stored elsewhere, or unknown if copies were made | "Scope and extent of access not yet fully determined" |

Do not declare "data was stolen" solely from a misconfiguration. At the same time, **lack of exploitation evidence does not mean safe**: exposure window, data type, and accessibility must still factor into assessment and escalation.

### 1.4. All Three Forms Can Occur Together

A flawed encryption change can make data unreadable, produce corrupted records, and accidentally write sensitive details into logs. A tenant-mapping bug can return wrong results to both the recipient and the data owner while disclosing information.

Do not force an incident into a single label. In the record, document **confirmed impact types**, **suspected impact types**, and **confidence level** for each. Final severity must reflect the most significant substantiated consequence and organizational exception rules.

## 2. Assessing Scope: Which Data, Whose, and Where?

### 2.1. Identify Assets and Sensitivity Levels

Operational logs with no sensitive content, payment records, medical histories, service access keys, and internal documents do not carry the same consequence when lost or exposed. Data owners must identify **classification levels** per actual organizational policy.

First questions:

1. **Data type:** User-generated content, orders, transaction history, account info, personal data, auth secrets, configuration, audit records?
2. **Data role:** System of record, cached copy, recomputable data, or once-only information?
3. **Sensitivity level:** Public, internal, confidential, restricted per policy; does it include identifying, financial, access-control, or safety data?
4. **Ownership and subjects:** How many data subjects, customers/tenants, partners, and users per group?
5. **Dependencies:** Which downstream services or systems received, copied, or used the affected data?
6. **Usage and retention deadlines:** Must the data meet any business cutoff or retention obligation?

**Never apply academic example sensitivity levels to real systems.** Only roles authorized by organizational policy confirm official classification and handling requirements.

### 2.2. Confirmed Scope vs. Potentially Affected Scope

Track at least three sets:

- **Confirmed affected:** Records/subjects proven lost, corrupt, or exposed via specific evidence.
- **Potentially affected:** Set still at risk due to sharing the same write path, permissions, error window, or data source, not yet verified.
- **Verified unaffected:** Set checked by a method with reliable coverage and concluded unimpacted.

Example: 120 invoices confirmed miscalculated; the buggy calculation rolled out across 6,000 invoices during the incident window. Do not write "only 120 affected" after checking only a subset. Report **120 confirmed wrong invoices; up to 6,000 invoices in scope requiring reconciliation**, then update once verified.

For exposure, the number of accounts able to access an object **does not equal the number of people who actually accessed it**. Record separately the accounts with potential access, confirmed access events, and periods where logs are inconclusive.

### 2.3. Appropriate Measures by Type

| Impact Type | Questions and Measures | Pitfalls |
|---|---|---|
| Data loss | Count of lost objects, unrecoverable write window, missing transaction/event IDs, actual RPO, unrecoverable user set | "We have backups" does not mean backups are complete and safely restorable |
| Data corruption | Count of invariant-violating objects, wrong transactions, monetary amount affected, detection lag, downstream spread | Counting records while missing one record governing millions of transactions |
| Potential exposure | Data types, count of potentially exposed subjects/records, who/how accessible, duration open, access evidence and copies | Equating "logs show no access" with "no access" when logs are incomplete |
| Mixed impact | Intersection of sets, dependent systems, loss of service or verification capability | Summing overlapping user sets causes inflation or undercounting |

Deduplicate by **appropriate identifiers** (subject ID, transaction ID, order ID, object ID) and protect those identifiers in incident records. Aggregate dashboards should contain only necessary counts; lists of sensitive data belong in properly access-controlled systems.

## 3. Assessing Recoverability and Irreversibility

### 3.1. Having a Copy Does Not Equal Recoverability

For data loss or corruption, verify:

- **Which origin or system of record** is trustworthy? Are there snapshots, backups, change logs (WAL/binlog/event logs), or external reconciliation records?
- **When was the copy taken** relative to error start: a backup taken after data corrupted may contain the bug itself.
- **Independence:** Does the copy sit in the same account, region, permission domain, or replication pipeline that was affected?
- **Consistency:** Does the snapshot preserve cross-table relations, message offsets, and transaction states, or only partial slices?
- **Restore duration:** How long to restore to a usable state, and will it cause new outages or lose valid changes after the restore point?
- **Verifiability:** Has restore actually been tested in an isolated environment and reconciled?

A system can have "successful" backups yet **be unrecoverable** because decryption keys are gone, objects are incomplete, copies sit in the same damaged zone, or post-backup records cannot be safely replayed.

### 3.2. Distinguishing RPO, RTO, and Actual Data Loss

- **RPO (Recovery Point Objective):** Time-based data loss tolerance targeted by the organization in a recovery scenario.
- **RTO (Recovery Time Objective):** Target time to restore function/service per agreed definitions.
- **Actual recovery point:** Latest timestamp to which data can be accurately restored, verified.
- **Actual data loss:** Valid changes/objects that cannot be reconstructed or retrieved after executing the recovery plan.

Example: latest backup at 10:00; incident at 10:17; verified transaction logs suffice to replay up to 10:15. **Do not conclude 17 minutes of data were lost**, since recovery can reach 10:15; nor claim only 2 minutes were lost before reconciling and verifying log replay. RPO is not measured data-loss minutes.

Time-based estimation formula (meaningful only when writes are relatively continuous and timestamps are reliable):

```text
Potential gap =
  timestamp of last valid write needing preservation
  - timestamp of latest verified accurate recovery point

Actual loss =
  valid operations unrecoverable / non-reconstructible
  (must be confirmed via IDs and reconciliation, not mere time subtraction)
```

### 3.3. Recovery Categories for Classification

| Recovery Status | Required Evidence | Severity Meaning |
|---|---|---|
| **Verified recoverable** | Isolated restore, keyed and invariant reconciliation, data complete and safe | Basis to reduce expected consequence, while still recording impact that occurred |
| **Potentially recoverable, unverified** | Suitable backups/logs exist but untested or missing some components | Do not auto-downgrade severity just because "backups exist" |
| **Partially recoverable** | One subset recoverable; remainder unknown or unrecoverable | Quantify and transparently state incomplete portion |
| **Unrecoverable** | Confirmed lack of any reliable source or irreconcilable verification failure | Consequences may be exceptionally severe depending on data nature |
| **Actively corrupting/losing data** | Faulty write path or job still running | Containment priority very high; severity judged by real impact and credible risk |

For exposed data, **revoking access does not undo knowledge recipients may have already obtained**. Therefore, "closed the public bucket" is evidence of access-path containment, not proof that copies were recalled or no prior access occurred.

## 4. Defining Severity by Data Consequences

### 4.1. Illustrative Impact Matrix

| Reference Severity Frame | Data Loss | Data Corruption | Exposure / Suspected Exposure |
|---|---|---|---|
| **SEV1 — Exceptionally Severe** | Irreversible loss of essential data at large scale or causing exceptionally severe harm | Core state corruption causing significant, widespread, or hard-to-reverse harm | Confirmed or strongly substantiated exposure of highly sensitive data with major consequences per policy |
| **SEV2 — Severe** | Loss of an important dataset, uncertain recoverability, or severe disruption | Business data wrong causing significant impact, needing reconciliation and repair | Confirmed unauthorized access path or serious risk on sensitive set, scope under investigation |
| **SEV3 — Moderate** | Narrow loss, verified recoverable data, limited consequences | Narrow error, caught early, safely fixable, and unspread | Limited-scope misconfiguration, no evidence of sensitive content exposure after specialist review |
| **SEV4 — Low** | Error on non-critical data or regenerable copy causing no material harm | Minor display glitch, no business outcome impact and no residual effect | Event did not reach sensitive data, impact confirmed minor per policy |

This table is **a thinking framework, not an auto-scoring tool**. A single record can hold a critical access secret, so small count is insufficient to lower severity. An incident losing unrecoverable data for one customer with critical obligations can also be very severe. Conversely, losing a fast-regenerable public cache does not equal losing source data.

Do not state universal numbers like "over 100 customers = SEV1". Real thresholds must be built from data classification, user journeys, SLOs/business obligations, and approved by data owners alongside security/legal roles.

### 4.2. Signals Requiring Urgent Assessment

Do not wait for percentage thresholds when encountering:

1. **Data may be irreversibly destroyed** or a job/replication keeps destroying good copies.
2. **Personal/sensitive data or authentication secrets** may have been accessed by unauthorized parties.
3. **Wrong money, wrong ownership, or wrong party mapping** risks harm and spread across systems.
4. **Evidence is missing or audits are incomplete** during a potentially severe incident.
5. **Impact on safety, contractual obligations, or high-integrity workflows** per organizational classification.

These signals trigger **conservative triage and specialized escalation**. They do not default to the same SEV in every company. The IC confirms a provisional level per policy, assigns data/security owners to investigate, and updates as evidence arrives.

### 4.3. Separating Severity from Priority

Severity is **how serious the impact is**; priority determines **which action goes first**. Examples:

- Only 4 records confirmed miswritten by a job; current consequence may be provisionally assessed as SEV3. Yet the job is about to rerun across all customers: **safely halting the job immediately** may be P0.
- A past incident lost substantial data with peak severity SEV1. Once recovery is verified and no new risk remains, writing the postmortem/design fix can be scheduled per policy.
- A sensitive report link became public: **revoking access** may require immediate priority before concluding whether anyone downloaded the data. Severity adjusts per impact and evidence.

Record **current severity**, **peak severity**, **action priority**, **confidence**, and **incident state** separately; never erase impact history once stabilized.

## 5. Initial Triage Workflow: Preserve Evidence and Stop Harm

### 5.1. Decision Cycle

```mermaid
flowchart TD
    A["Receive signal of data loss, corruption, or suspected exposure"] --> B["Identify data source, owner, and potentially affected set"]
    B --> C["Assess sensitivity, consequences, and certainty"]
    C --> D{"Risk of ongoing data destruction/corruption or secret exposure?"}
    D -->|"Yes / suspected"| E["IC coordinates safe containment and specialist escalation"]
    D -->|"Not observed"| F["Collect evidence and assign provisional severity"]
    E --> F
    F --> G["Prove scope and recoverability; log unknowns"]
    G --> H["Mitigate and test recovery in a safe environment"]
    H --> I{"Verified accurate outcome and harm path closed?"}
    I -->|"No"| G
    I -->|"Meets runbook criteria"| J["Update status, communicate, and run postmortem"]
```

This diagram is a coordination model—**never apply the exact same recovery procedure to every data type**. If the incident shows security indicators, actual coordination/decision authority may shift to the organization's security incident workflow; technical ICs must collaborate and never act beyond their authority.

### 5.2. Five Questions of the First 10 Minutes

1. **What is confirmed?** Missing records, violated invariants, misconfigured access path, or just an alert so far?
2. **Is the harm path still active?** Is the job still writing, replication propagating corrupt data, tokens still valid, or public links still accessible?
3. **What data is involved?** Sensitivity level, system of record, data owner, tenants, dependent systems, and affected business flows?
4. **What evidence must be preserved?** Change timeline, deployed versions, permission configs, audit logs, snapshots, transaction IDs, config captures, reconciliation results?
5. **Who needs to participate?** IC, on-call, data owner, security, business, comms/legal leads per policy?

Record answers with **source and timestamp**. If user count is unclear, write "undetermined" and assign an investigator—never put `0` in the table.

### 5.3. Containment Steps by Incident Type

| Type | Measures to Consider per Runbook | Risk of Rushing |
|---|---|---|
| Ongoing data loss | Pause destructive delete/write processes, isolate resources, protect intact copies | Ongoing replication can sync the damaged state onto healthy copies |
| Ongoing data corruption | Halt buggy feature/job, restrict write operations, roll back app after evaluation | Rollback does not auto-fix already corrupt data; non-idempotent replay creates duplicates |
| Potential exposure | Narrow access permissions, disable public links, revoke/rotate secrets per security plan | Deleting logs or overwriting config without recording loses evidence |
| Mixed forms | IC sequences actions to avoid "fixing one bug, causing another" | Restoring straight into production can overwrite valid recent changes |

**Preserving evidence does not mean leaving the harm path open.** When permissions must be revoked or writes halted immediately, responsible parties must balance urgent containment with capturing necessary state/metadata. If security specialists require a dedicated evidence-preservation procedure, follow that procedure.

### 5.4. Protecting Evidence and User Information

Data incident evidence is often sensitive. Never paste raw personal data, live tokens, confidential content, or user lists into general chat channels or public status pages. Instead:

- Store evidence in locations with proper access control, encryption, and retention policies; record collector, timestamp, source, version, and transformations applied.
- Use identifiers/aggregate counts or masked data when sharing broadly; grant raw content access only to assigned personnel.
- Avoid altering original copies directly before capturing state per procedure; separate recovery steps from evidence sources so cross-checking remains possible.
- Note when telemetry is missing, truncated, or unreliable; never infer "no access" from unlogged gaps.
- Follow security, legal, and privacy procedures approved by the organization.

## 6. Investigating Data Loss: Finding Gaps and Recoverable Sources

### 6.1. Build a Timeline and Identify the System of Record

Suppose a system recorded 8,000 orders from 09:00 to 10:00. After failover, the primary database holds only 7,820 orders; some may still sit in the message broker and some are recorded at the payment gateway.

Do not take `8,000 - 7,820 = 180` and conclude 180 orders are permanently lost. Reconcile **unique business IDs** across sources:

1. Valid accepted orders per trusted source (e.g., request/event logs with IDs).
2. Orders in the post-failover database.
3. Unprocessed, processed, and safely replayable events.
4. Third-party payment transactions, if applicable.
5. List of missing IDs, duplicates, conflicting states, and evidence source for each ID.

Classify results into **recovered**, **reconstructible**, **unknown**, and **confirmed lost**. Use these categories when reporting impact to avoid exaggeration or hidden gaps.

### 6.2. Illustrative SQL Reconciliation

Suppose two normalized tables both contain `order_id`, where `accepted_orders` is the set of validly accepted requests and `recovered_orders` is the recovered set. A **read-only** query to find accepted IDs absent from the recovered set:

```sql
SELECT a.order_id
FROM accepted_orders AS a
LEFT JOIN recovered_orders AS r
       ON r.order_id = a.order_id
WHERE r.order_id IS NULL;
```

Do not run directly on production without appropriate authority/approval, if query volume could cause load, or if tables do not yet represent the system of record. **Query output is only an investigation list**, because an "accepted" request might have been validly canceled, stored in another partition, or transitioned per business rules. Verify invariants before concluding data loss.

### 6.3. Restoring and Replaying

A safe recovery path typically includes:

- Selecting a **restore point prior to the corruption/deletion timestamp** and testing the backup in an isolated environment.
- Verifying schemas, decryption keys, data constraints, foreign keys, and reference data.
- Comparing IDs, counts, object-set checksums, and business invariants; **matching checksums do not guarantee semantic accuracy** if the source itself was flawed.
- Replaying bounded events/logs with idempotency and handling for duplicate or out-of-order messages.
- Designing a merge plan for valid changes occurring after the restore point before writing back to serving systems.
- Testing, reviewing changes, and obtaining authorized sign-off before promoting to production per runbook.

**Never overwrite production simply because you found a snapshot.** The snapshot may lack recent transactions or already contain corruption; uncontrolled execution can cause secondary data loss.

## 7. Investigating Data Corruption: Identifying Violated Invariants

### 7.1. Defining Correct/Incorrect via Business Outcomes

Sample invariants:

| Journey | Invariant | Violation Signal Example |
|---|---|---|
| Payment | One capture effect attaches to the right order and amount; retries do not create unauthorized duplicate captures | One order has multiple successful captures against policy |
| Inventory | Current stock matches valid inbound, outbound, reservation, and adjustment events | Illegal negative stock or overselling |
| Account | Users only hold permissions over their own records | Account A's data attached to Account B |
| Report reconciliation | Aggregates match source at the same timestamp and filter rules | Report totals differ from ledger or omit transaction cohorts |
| Event processing | Every valid event produces accurate effects per policy and no duplicate effects | Event acked yet projection missing data |

Before running reconciliation, verify **timestamps, source-target consistency, currency units, timezones, and valid exceptions**. Otherwise, expected differences from sync lag can be mistaken for corruption.

### 7.2. Tracing the Scope of a Corrupt Change

When a bug is found in a table or API, ask:

- Which code/config version began producing wrong data? From when until disabled?
- Is the bug only in **display** or written into the system of record?
- Did any job, queue, cache, or data export **propagate wrong values**?
- Did users take actions based on wrong data that cannot be automatically reversed?
- Must the entire dataset be reconciled, or can a slice be proven unaffected?

For example, a pricing table was wrong for 7 minutes yet cached for another 30 minutes on mobile: **the impact window** is wider than 7 minutes, and the number of miswritten records may be smaller than the number of users who saw wrong prices. Both consequences must be recorded separately.

### 7.3. Verifying Root Cause and Residual Data Repair

Rollback only stops bad code from running further. To verify correctness is truly restored:

1. Preserve the list of potentially corrupt objects and trace how the list was generated.
2. Prevent new discrepancies via a verified measure.
3. Identify an **independent trusted source** and repair rules per discrepancy type.
4. Dry-run the repair on a sample or safe environment; assess idempotency and rollback feasibility for the repair itself.
5. Reconcile post-repair, check downstream impact, and review user actions taken on bad outputs.
6. Log residual cases, owners, due dates, and communication decisions if immediate repair is impossible.

If data repair requires business owner or security approval, the IC must never bypass authority just to hit "incident resolved" faster.

## 8. Investigating Potential Exposure: Accessibility vs. Actual Evidence

### 8.1. Assessing Four Questions

**Who could view it?** Cross-tenant users, internal accounts, unauthenticated users, third parties with links, services holding exposed tokens?

**What could be viewed?** Names, emails, identity data, profile content, transaction history, auth secrets, backups, or entire datasets? Are fields encrypted, tokenized, or masked—and what is **the practical decryptability**?

**How long and how far was the access path open?** Since when did the permission bug exist, across which regions/APIs/objects, are there CDN/cache/exported copies, and is the access path truly closed now?

**Is there evidence of access or copying?** Audit logs, object access logs, database queries, export activity, third-party indicators. **Record log completeness**: was logging active during the bug window, sampled, or missing certain access paths?

### 8.2. Separating Capability, Confirmed Readability, and Access Evidence

Suppose a sensitive file download path was public for 42 minutes.

- If only misconfigured permissions exist, you can state **a public access path existed**.
- If a controlled test confirms the file is readable, you can state **unauthorized readability was confirmed**.
- If audits show unauthorized downloads and logs are reliable, you can state **access evidence exists** within log scope.
- If logging was off for the first 20 minutes, **you cannot conclude zero downloads occurred** during the unrecorded gap.

Closing permissions after 42 minutes is **containment**, yet does not prove no copies exist on downloader devices, CDNs, proxies, or forwarding channels. Notification scope and remediation are decided per organizational policy and security/legal specialists, never inferred from user percentages.

### 8.3. When Auth Secrets Appear in Logs

If tokens or credentials appear in unauthorized locations, assess whether the token **is still active, its permission scope, issue/expiry times, systems that read the logs, retrievability from copies, and impact if used**. Containment may include revoking or rotating per security procedures, auditing access, and restricting log read permissions.

Never paste real tokens into incident channels or study reports; use masked reference IDs. Never automatically conclude "the token was used" solely from appearing in logs.

### 8.4. Coordinating Security and Privacy Responsibilities

A suspected data exposure incident may trigger dedicated procedures for security investigation and notifying customers, partners, or authorities. **Specific obligations and timelines vary by data type, contracts, jurisdictions, and policy**, so on-call responders must never impose a generic timeline or publish unverified conclusions.

The IC must establish clear liaison points with security, legal/privacy, and communications leads. Technical records may contain more sensitive detail than general updates; separate viewing permissions and avoid sharing details that could increase risk.

## 9. Worked Classification Scenarios

### Scenario A — Accidental Deletion with Unknown Backup Completeness

An unexpected cleanup job deletes 28,000 order history records across 3 tenants. Last night's backup exists, yet restore has not been tested; some transactions occurred after the backup timestamp.

- **Impact type:** Confirmed data loss in current store; permanent loss possibility undetermined.
- **Scope / consequence:** 28,000 records across three tenants, including historical data needed for customer care and reconciliation.
- **Illustrative severity:** **Provisional SEV2**, potentially higher if unrecoverable records or critical obligations are breached. Do not lower to SEV3 just because a backup exists.
- **Priority:** Halt delete path, protect intact copies/logs, test restore in isolated environment.
- **Recovery verification:** Check ID sets, post-backup updates, order invariants, and downstream; clearly record unrecovered portion.

### Scenario B — Only a Few Transactions Have Wrong Amounts

The system detects 18 transactions where recorded amounts differ from customer-approved amounts. Total discrepancy is significant; records were already sent to reconciliation.

- **Impact type:** Correctness, with financial and downstream data consequences.
- **Scope:** 18 transactions **confirmed**; must inspect all transactions routed through the buggy version.
- **Illustrative severity:** Could be **SEV2 or SEV1** depending on value, reversibility, harm, and organizational obligations; do not default to SEV3 just because count is low.
- **Priority:** Block corrupt writes and further spread, reconcile independently, act per payment owner authority.
- **Recovery verification:** No new discrepancies; wrong transactions fixed/completed per procedure; downstream synchronized and user impact addressed.

### Scenario C — One Tenant Views Another Tenant's Documents

A permission change allows Tenant A users to see some document names and download paths belonging to Tenant B. Application logs lack fields to prove whether contents were downloaded.

- **Impact type:** Potential information exposure; confirmed authorization bug.
- **Scope:** Set of documents accessible under faulty permissions; actual downloaded count undetermined.
- **Illustrative severity:** **Provisional SEV2 or higher** depending on data type, accessibility, and security policy; immediate security escalation required.
- **Priority:** Close wrong access path, preserve evidence, check related paths and caches; avoid announcing "nobody downloaded anything".
- **Containment verification:** Unauthorized accounts can no longer read or obtain valid URLs; exposure scope and consequences continue under investigation.

### Scenario D — Cache Corrupted, Source Data Intact

A cache-write bug generates 5,000 wrong recommendation results over 4 minutes. The system of record is unchanged; cache was invalidated and re-checked with accurate results, and no impact on core transactions was found.

- **Impact type:** Incorrect display results, bounded to cache.
- **Scope:** 5,000 returned responses, not equivalent to 5,000 users; assess affected users.
- **Illustrative severity:** **SEV3**, potentially lower if impact is proven minimal per policy.
- **Priority:** Prevent cache from regenerating wrong data; monitor for recurrence.
- **Recovery verification:** Check results across user cohorts; confirm no source data or transactions were altered.

### Scenario E — Uncertain Restore and Replication Propagating Corruption

A schema migration writes wrong reference keys on primary. Replicas are copying the corrupt state; a new snapshot was taken after the bug started, while an earlier snapshot has not been tested.

- **Impact type:** Data corruption risking loss of healthy recovery sources.
- **Scope:** Not yet fully known; timeframe and affected tables under investigation.
- **Illustrative severity:** Classify **conservatively at an appropriately high level**, as integrity loss can spread and reversibility is unclear.
- **Priority:** IC coordinates with DB owner on isolation/preserving good copies, halting corrupt writes, and protecting evidence per runbook.
- **Recovery verification:** Test pre-error snapshot in isolated environment, check data relations, plan safe cutover, and verify invariants.

### Scenario F — Public Permissions Opened, No Accesses Seen Yet

An object containing sensitive data received public permissions for 12 minutes. Audit logs are complete for the last 8 minutes showing zero downloads, while the first 4 minutes were unlogged.

- **Impact type:** Confirmed public readability for 12 minutes; actual access **inconclusive**.
- **Scope:** Dataset within the object, subjects inside, and any related copies/distributions.
- **Illustrative severity:** Must not be auto-lowered because "nobody downloaded"; provisionally assess per sensitivity, log gap, and security policy.
- **Priority:** Revoke permissions, check copies/caches, preserve logs, and coordinate with specialized teams to determine handling obligations.
- **Containment verification:** Access path closed; record still preserves the missing-log gap and conclusion uncertainty.

## 10. Incident Documentation and Honest Communication

### 10.1. Structured Record Template

The template below is for discussion and training, not a mandatory format for an incident tool:

```yaml
incident_id: INC-DATA-EXAMPLE
state: investigating
severity_current: SEV2
severity_peak: SEV2
severity_confidence: medium
impact_types:
  confirmed: [incorrect_data]
  suspected: [data_loss, information_exposure]
assets:
  owner: "data-platform"
  classification: "Per internal policy"
scope:
  confirmed_affected_records: 120
  potentially_affected_records: 6000
  affected_tenants_confirmed: 2
  evidence_window: "09:00-09:25 ICT"
recovery:
  verified: false
  last_known_good: "Unverified"
containment:
  action: "Halted corrupt write job"
  verified: true
open_questions:
  - "Which copy holds accurate data?"
  - "Were there downstream exports or authorization errors?"
owners:
  incident_commander: "On-call IC"
  data_validation: "Data owner"
  security_review: "Security lead"
next_update: "After initial batch reconciliation"
```

Figures here are examples only. In real reports, flip values to `confirmed` or `verified` **only with evidence**, record the verifier, and link to access-controlled evidence storage. Never copy raw data or tokens into broadly shared YAML.

### 10.2. Structure of an Internal Update

A useful update separates **confirmed**, **suspected**, **actions underway**, and **next update time**:

> **10:18 ICT — Data Incident Under Investigation**
>
> - **Confirmed:** 120 invoices had wrong values in the 09:00–09:25 window; faulty job has been halted.
> - **Scope under verification:** Up to 6,000 invoices processed through the buggy version; final wrong invoice count not yet confirmed.
> - **Other risks:** Checking potential miswrites to downstream exports; no evidence of information exposure so far.
> - **Severity:** Provisional SEV2 per hypothetical internal policy; IC will re-evaluate if irreversible harm is discovered.
> - **Actions / Owners:** Data team reconciling by transaction ID; app team verifying accurate write path; business owner evaluating invoice handling.
> - **Next update:** After reconciliation results for the 6,000-invoice cohort.

For users or external parties, prioritize **verified** statements and never present investigation guesses as fact. If exposure is possible, coordinate through security/legal/comms approval workflows; on-call staff must never publish details that aid data access or make unverified commitments.

### 10.3. Update Cadence and Adjusting Classification

Severity may change as evidence clarifies consequence type and scale. Each upgrade/downgrade should record **when, from what data, who decided, and who was notified**. Preserve the historical peak for statistics and postmortems. When severity remains uncertain, log the provisional label, verification owner, and re-evaluation checkpoint per IC cadence.

Never wait to finish debating "SEV1 or SEV2" before executing an authorized safe containment step when data is actively being lost or exposed.

## 11. Verifying Recovery: A Healthy Service Is Not Enough

### 11.1. Recovery Verification Layers

| Layer | Verification Question | Evidence |
|---|---|---|
| **Harm source** | Has the faulty job/version/config stopped and will it not recur? | Action output, metrics, audits, write-path/permission checks |
| **Source data** | Is the origin accurate, complete, consistent, and retrievable? | ID reconciliation, recovery testing, business invariants |
| **Dependent systems** | Do projections, caches, reports, queues, and third parties match accurate results? | Point-in-time and ID reconciliation, backlog/replay verification |
| **Users** | Can affected users complete journeys and receive accurate outcomes? | End-to-end checks, business feedback/verification |
| **Security** | Is the unauthorized access path closed; does access persist in copies? | Permission, token/link, log checks, and specialist investigation results |
| **Residual** | Are there unrecovered records, consequences to remediate, or follow-up obligations? | Residual list, owners, deadlines, approval decisions |

### 11.2. Distinguishing Containment, Recovery, and Resolution

- **Containment:** Blocking the ongoing harm path. Example: stopping a corrupt write job, closing public access.
- **Recovery:** Returning functionality and data to an acceptable state via verified measures. Example: restoring, reconciling, fixing records, and verifying downstream.
- **Resolution:** Confirming incident closure criteria per policy. Some organizations close only when zero residual data impact remains; others allow converting long-term remediation into owned, separately tracked work items.

A system returning HTTP 200 again proves only **partial availability**. You cannot conclude from it that data is accurate, no records are missing, or external parties lost every copy of exposed information.

## 12. Blameless Postmortems, Runbooks, and Drills

In a postmortem, rather than asking "Who deleted it by mistake?" or "Who forgot to check permissions?", trace the conditions that made the error possible and hard to detect:

- Which controls allowed a write/delete job to run without scope limits, approval, or dry run?
- Were backups **periodically restore-tested and reconciled**, or did monitoring only report backup job success?
- Were correctness detection metrics (duplicate charges, wrong balances, missing events) in place before customers reported?
- Were access permissions tested at tenant/object level and reviewed during system changes?
- Were logs/audits sufficient to distinguish "potentially exposed" from "accessed", and protected against modification/deletion?
- Why was the timeline of faulty versions, data migrations, or feature flags incompletely recorded?
- Did the "resolved" condition require reconciling residual consequences, or rely solely on health checks?

Turn findings into work items with **owners, deadlines, and acceptance criteria**: write-permission guardrails, independent copy recovery tests, ID-based reconciliation, tenant authorization checks, permission-drift alerts, log protection, updated communication cadence, and emergency drills.

Three useful tabletop scenarios:

1. **Data loss:** Backups exist but restorability is unknown; require a plan to prove the recovery point and handle valid post-backup writes.
2. **Data corruption:** API is healthy yet a wrong-amount batch propagated to three downstream systems; require stopping new errors, scoping affected records, and planning reconciliation.
3. **Potential exposure:** Sensitive file went public with 10 minutes of missing audit logs; require separating accessibility from access evidence and coordinating appropriate communications.

The drill goal is testing **how the response team decides when evidence is incomplete** and separating responsibilities among IC, data owner, security, and business—not judging people using information only revealed afterward.

## 13. Severity Assessment Checklist for Data Incidents

- [ ] Distinguished **data loss, data corruption, potential exposure**, and multi-type impact scenarios.
- [ ] Identified **data type, sensitivity level per policy, system of record, and owners**.
- [ ] Recorded separately **confirmed scope, potentially affected scope, and verified unaffected scope**.
- [ ] Evaluated **degree of harm, reversibility, business obligations, and downstream systems**.
- [ ] Did not equate **having a backup** with recoverability; verified recovery point, invariants, and safe replay.
- [ ] For exposure, recorded **potentially accessible, confirmed readable, or access evidenced**, alongside audit limits.
- [ ] Stopped **ongoing harm paths** per runbook and preserved evidence under access controls.
- [ ] Provisional severity, confidence, **action priority**, decision owner, and update checkpoint are clearly logged.
- [ ] IC coordinated **data owners, business, security, and comms/legal** where appropriate.
- [ ] Recovery verification rests on **accurate/complete data, proper access controls, dependent systems, and users**, not HTTP codes alone.
- [ ] Postmortem yields **runbook/telemetry/authorization/backup improvements** with owners and verification criteria.

**Key takeaway:** Data loss asks *what remains and can be recovered*; data corruption asks *which outcomes violate invariants and how far they spread*; potential exposure asks *who could reach what, for how long, and what evidence shows it*. Incident classification must rest on consequences and certainty—prioritizing stopping ongoing harm, then verifying data integrity and confidentiality before declaring recovery.
