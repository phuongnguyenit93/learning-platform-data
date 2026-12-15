# Legal impact: Legal consequences of processing and protecting data

A data incident is not merely a technical matter. When an API leaks customer profiles, logs retain sensitive information unexpectedly, or data copies persist beyond their necessary retention period, an organization may face **obligations, disputes, remediation costs, and legal consequences**. Conversely, not every security alert automatically constitutes a legal violation: the event, scope, applicable rules, and each party's responsibilities must be verified.

That is the focus of **legal impact** in the **Security Impact** chapter of the **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION** module. The module guides designing data classification and minimization policies from inventory and sensitivity labeling to defining processing purposes and sharing scopes, while practicing masking, collection limits, retention, deletion, and protection of logs, copies, and test data throughout the lifecycle.

After this lesson, learners will be able to:

- Explain how legal impact differs from technical security impact, compliance risk, and a legal violation finding.
- Identify obligation categories that may be affected when data is collected, processed, shared, retained, or deleted improperly.
- Link **data assets, purposes, classification, data flows, collection sources, and copies** to legal impact assessment.
- Produce an assessment record capturing events, evidence, stakeholders, uncertainty levels, remediation actions, and decision-makers.
- Coordinate security owners, data owners, privacy/legal, engineering, and incident response teams without blurring authority boundaries.
- Design controls and tests that lower the risk of legal impact from the outset.

> **Scope limitation of this lesson:** Examples only illustrate how to assess and design systems. Notification duties, retention periods, penalties, and processing or data-transfer conditions depend on applicable laws, industry rules, contracts, and jurisdictions. Do not use this lesson to conclude a violation occurred, calculate fines, or set statutory deadlines for a live case; confirmation from qualified specialists and authorities is required.

## 1. What is legal impact?

**Legal impact** in data protection refers to legal consequences or obligations that may arise from **how data is collected, accessed, used, shared, protected, retained, or deleted**, or from a data-related incident. Consequences can include having to investigate and remediate an event, respond to data subject or partner requests, resolve disputes, execute corrective measures, or bear penalties or other liability if a violation is established.

A crucial point: **potential legal impact does not equate to a finding that a violation occurred**. Determinations must rest on proven facts, applicable processing conditions, obligation scope, and evaluation by qualified authorities.

### 1.1. Distinguishing key concepts

| Concept | Core question | Example |
|---|---|---|
| **Security impact** | How does the event affect confidentiality, integrity, and availability? | Exposed token can grant unauthorized access |
| **Privacy/data protection impact** | How might individuals and their data be affected? | Leaked transaction history exposes private details |
| **Compliance risk** | Is there a risk of failing required obligations or controls? | Logs lack required retention despite policy mandates |
| **Legal impact** | Which legal obligations, liabilities, disputes, or legal consequences could arise? | Must evaluate notice duties, remediation, and contractual liability |
| **Legal conclusion** | Under specific law, does conduct constitute a breach and trigger penalties? | Must be determined by qualified legal/authority in concrete context |

Legal impact can emerge **even without a cyberattack**. For instance, collecting unnecessary fields, sharing with recipients outside approved purposes, or failing to complete valid deletion requests can create data-handling obligation risks.

Similarly, a technical flaw caught early and blocked before unauthorized access occurs still warrants logging and review, yet actual impact differs from an incident confirmed to have exfiltrated data.

## 2. Sources of obligations to check in an assessment

No single legal checklist fits every system. Security owners and data owners must collaborate with legal/privacy teams to identify **which rules and commitments actually apply**.

| Source group | Examples of issues to check | Clarifications needed |
|---|---|---|
| Personal data and privacy regulations | Collection conditions, purpose transparency, subject rights, data safeguards | Which subjects, data, roles, and jurisdictions apply? |
| Information security / cybersecurity laws | Security controls, incident response, reporting duties within scope | Are the system and organization covered entities? |
| Sector-specific rules | Finance, healthcare, telecom, or specialized industries | Are there special secrecy, evidence-preservation, retention, or sharing rules? |
| Contracts and data processing agreements | Purpose limits, recipients, security, breach notice, post-contract handling | Which party committed to what standard and timeline? |
| Recordkeeping / transaction / evidence laws | Minimum retention duties, traceability, legal holds | Must certain records be kept for a specified window? |
| Commitments to users/partners | Published notices, request rights, sharing terms | What promises were made, and is there compliance evidence? |
| Cross-boundary data transfer policies/rules | Transfers to other recipients or jurisdictions | Are extra conditions required for roles, countries, or vendors? |

Multiple sources can govern one data asset simultaneously. For example, account data collected in a consumer app, sent to a support service, and backed up in another region may involve personal-data laws, vendor contracts, and internal retention policies alike.

**Never apply one generic notification deadline, retention period, or penalty amount** across all organizations. Those derive from legal analysis per jurisdiction and scenario, never merely from a data classification label.

### 2.1. Accountability depends on actual roles

In many data governance frameworks, you must clarify whether the organization **determines purposes and means of processing**, **processes solely on another party's instructions**, or holds another role under applicable law. Terminology, boundaries, and accompanying duties vary across jurisdictions.

Technically, vendor relationships usually require answering: who decides purpose, who operates the data, who can read plaintext, whether data flows to sub-processors, who handles breach notices, and how copies are deleted when contracts end.

Never assume using cloud services or contractors transfers all liability to the vendor.

## 3. Types of legal impact that can arise

Legal impact is more than “getting fined.” During assessments, separate **potential triggered obligations**, **confirmed consequences**, and **indirect effects**.

| Impact type | Illustrative scenario | Evidence/items to verify |
|---|---|---|
| **Orders to remediate, restrict, or halt processing** | Collection flow lacks sufficient legal basis | Activity scope, purpose, origin, and applicable basis |
| **Notification/reporting duties** | Data potentially accessed by unauthorized parties | Incident verification, affected subjects, roles, and timestamps |
| **Inquiries and accountability demands** | Authorities or stakeholders request evidence | Audits, policy records, decisions, and processing logs |
| **Contractual liability** | Vendor handles data outside permitted terms | Contracts, data transfer scope, breach evidence, and harm |
| **Complaints/disputes/claims** | Individuals or partners allege processing caused harm | Conduct, damages, causation, and applicable mechanisms |
| **Sanctions or regulatory actions** | Competent authority establishes a violation | Rules, liability scope, and formal authority decision |
| **Preservation/evidence duties** | Dispute or investigation touches records | Scope of data to preserve, legal holds, authorized leads |
| **Compliance and audit expenses** | Must inspect all copies and tighten controls | System scope, staffing, tooling, timeline, remediation conditions |

Effects such as reputational loss, business disruption, or churn may **accompany** legal impact without automatically constituting legal liability. Record them as separate dimensions in risk registers to avoid double-counting or claiming beyond evidence.

## 4. Legal impact across the entire data lifecycle

Each stage creates distinct risk scenarios. Assessments must follow real data flows rather than inspecting a single database.

```mermaid
flowchart TD
    A["Define purpose and processing conditions"] --> B["Collect minimal data"]
    B --> C["Classify, record lineage, and store data"]
    C --> D["Access, reuse, and share"]
    D --> E["Logs, caches, ETL, backups, and copies"]
    E --> F["Purpose ends / deletion request arrives"]
    F --> G["Handle retention and valid exceptions"]
    G --> H["Delete, de-identify, or retain per obligation"]
    H --> I["Verify, audit, and review"]
    C -. "Incident or deviation" .-> J["Assess security + legal impact"]
    D -. "Incident or deviation" .-> J
    E -. "Incident or deviation" .-> J
    G -. "Flawed retention" .-> J
    J --> K["Isolate, verify, coordinate responsibilities"]
```

### 4.1. Over-collection or missing specific purpose

Suppose a form needs only an email to send alerts yet asks for date of birth, street address, and ID documents. Even without a breach, the organization must assess **unnecessary collection or misalignment with defined scope**.

Mitigations: bind `field + purpose`, enforce API schema checks, block excess fields, and audit SDKs collecting data silently. When dropping a form field, also check legacy data in databases, logs, and copies instead of stopping at UI edits.

### 4.2. Purpose misuse and out-of-scope sharing

Emails collected for order confirmation are not automatically licensed for marketing lists or ad partners. Holding SQL access or possessing a CSV **does not establish authority to process for a new purpose**.

Before reusing data, assess compatibility between original and proposed purposes, processing conditions, recipients, and whether data reduction or masking applies. Until valid clearance exists, block or pause the new flow.

### 4.3. Incomplete classification and authorization

A sensitive field tagged `INTERNAL` instead of an appropriate protection tier can let more accounts access or export it than intended. Wrong labels create technical risk and can undermine data-protection obligations.

Examine disclosure consequences, classification provenance, label propagation across pipelines, and enforcement controls. **A labeling mistake does not automatically equal a legal violation**; conclusions depend on protection duties and actual impact.

### 4.4. Logs, backups, exports, and test data

Data masked in the main UI can still appear verbatim in:

- Request/response logs, traces, crash reports, APM tools.
- Temp files and CSVs sent over email or stored in buckets.
- Message brokers, dead-letter queues, caches, and search indexes.
- Backups, snapshots, old object-storage versions.
- Staging, tests, analytics notebooks, and CI artifacts.

If unauthorized parties can reach data in those places, assess the event and obligations **for each copy**, not solely the primary system.

### 4.5. Over-retention, incomplete deletion, or premature deletion

Keeping data too long can violate policies and time-limitation duties; faulty deletion can leave subject deletion requests unfulfilled. Yet **premature deletion** can also breach recordkeeping, evidence-preservation, or active dispute duties.

Thus, retention design must tie together purpose, clock triggers, valid obligations/exceptions, system scope, approvers, and execution evidence. Never auto-“delete everything immediately” to dodge legal risk.

## 5. What data does a legal impact assessment need?

An assessment record can start with the following questions:

| Area | Question | Example evidence |
|---|---|---|
| **Event** | What happened, when, and is it verified or suspected? | Timelines from systems and handlers |
| **Asset** | Which data is involved, classification, and sensitivity? | Data inventory, schema, classification |
| **Subjects/scope** | How many people or records may be affected? | Estimated counts with source and confidence |
| **Source and purpose** | Where was data collected, for what purpose, any onward uses? | Data map, purpose registry |
| **Access or exposure** | Who could read, download, or modify the data? | Access logs, permissions, traffic, audits |
| **Systems/recipients** | Which locations hold copies or received data? | Lineage, events, export registry, vendor map |
| **Applicable terms** | Which obligations may apply and who confirms them? | Contracts, processing-basis records, legal determinations |
| **Remediation** | What was isolated, revoked, patched, or deleted? | Tickets, test outputs, task statuses |
| **Follow-up duties** | Must notification, preservation, or request responses be evaluated? | Privacy/legal advice and timestamped decisions |
| **Uncertainties** | What lacks evidence, and who owns finding it? | Hypotheses and investigation tasks |

Records must separate **“known,”** **“suspected,”** **“ruled out,”** and **“no data yet.”** For instance, finding an overly permissive bucket differs from confirming external downloads occurred. Keep those two states distinct rather than stamping everything “breached.”

### 5.1. Multi-dimensional impact assessment

A simple governance matrix can examine three dimensions:

1. **Sensitivity and scale:** data type, identifiability, record count, source, and potentially affected groups.
2. **Access/usage status:** misconfiguration only, accessible, confirmed access, downloaded, misused, or unknown.
3. **Potentially triggered obligations:** security, notification, subject rights, contracts, transfer terms, or retention mandates.

Add **evidence confidence** and **remediability**. For example, an erroneous permission with no observed reads carries different uncertainty from an export confirmed downloaded by an unauthorized party.

Never convert this into “high score = definite violation” or invent penalty figures. Risk ratings guide triage priority; **legal conclusions** require evidence and qualified authority.

## 6. Dividing accountability when legal impact arises

To prevent delays or misreporting, clearly separate incident response, business decisions, and legal evaluation.

| Role | Primary responsibilities | Boundary |
|---|---|---|
| **Incident commander / response lead** | Coordinate event, prioritize containment, build timeline, assign tasks | Does not infer fines or legal duties independently |
| **Security owner / security team** | Verify vulnerabilities, permissions, data paths, CIA impacts, technical fixes | Does not replace legal authorities in finding violations |
| **Data owner** | Define assets, purposes, recipients, necessity, retention, affected subjects | Does not unilaterally certify all legal conditions |
| **Privacy/legal/compliance** | Determine applicable laws/contracts, thresholds and duties, notice content, dispute strategy | Relies on evidence-backed technical facts |
| **Engineering / operations** | Block flows, revoke permissions/credentials, patch bugs, restore, test deletion, monitor | Must not delete evidence unilaterally or bypass policy |
| **Communications/support** | Prepare consistent messaging and response channels per approval | Must not publish unverified claims |

An event may require cross-team coordination **at the suspicion stage**, because certain statutory clocks start from specific milestones under applicable law. Engineering should not wait until “the whole investigation is 100% finished” before alerting internal leads responsible for evaluating duties.

### 6.1. Illustrative RACI

Here `R` = Responsible, `A` = Accountable, `C` = Consulted, and `I` = Informed. This is an internal template requiring tailoring.

| Activity | Security | Data owner | Privacy/legal | Engineering |
|---|---|---|---|---|
| Detect, verify anomalous access | A/R | C | I | R |
| Classify data and scope copies | C | A | C | R |
| Determine notice duties and required milestones | C | C | A/R | I |
| Contain, revoke privileges, patch bug | A/C | I | C | R |
| Decide retention/exception scope | C | A | C | R |
| Prepare evidence for assessment | A/C | C | C | R |
| Approve legal notice contents | C | C | A/R | I |

Depending on org structure, risk owners and executive delegates may join. Never use a RACI to let any role accept a risk that **cannot legally be waived** under applicable rules.

## 7. Assessment and response workflow on a data event

```mermaid
flowchart TD
    A["Detect incident signal or policy deviation"] --> B["Create event ID, record timestamps and known facts"]
    B --> C["Scope data, recipients, and access paths"]
    C --> D["Contain/reduce risk and preserve needed evidence"]
    D --> E["Security verifies scope and technical impact"]
    E --> F["Data owner confirms purpose, classification, copies"]
    F --> G["Privacy/legal determines applicable obligations"]
    G --> H{"Enough info to decide?"}
    H -- "Not yet" --> I["Investigate further, update confidence"]
    I --> G
    H -- "Yes" --> J["Decide remediation, notices, preservation"]
    J --> K["Execute, record evidence, track recipients"]
    K --> L["Verify, close, and improve controls"]
```

Steps can **run in parallel**. For instance, locking down a data export path and assessing notice duties can proceed simultaneously. Whenever ongoing exposure exists, apply valid risk-reduction steps without waiting for sanction rulings.

### Step 1. Distinguish signals, events, and confirmed incidents

For example, an alert fires showing an export endpoint receiving unusual calls. Initially it may be unknown whether the caller held valid privileges or payloads held personal data. Assign an incident ID, preserve minimum needed logs, and list hypotheses awaiting verification.

### Step 2. Scope via the data map

Look up asset IDs, sensitive fields, original purpose, derived datasets, user groups, schema versions, and sharing paths. Checking only the database while missing export object storage or message brokers can badly skew scope estimates.

### Step 3. Mitigate impact and preserve evidence

Examples include revoking wrong access, disabling an export flow, rotating exposed credentials if warranted, and restricting at-risk data. Simultaneously retain evidence per approved procedures. Never delete logs or files wholesale if needed for investigation or preservation duties.

### Step 4. Determine obligations with qualified authorities

Privacy/legal needs data nature, affected subjects, timestamps, access scope, recipients, existing safeguards, and evidence confidence. From there, they determine which laws/contracts may apply, which duties trigger, and who approves actions.

### Step 5. Handle downstream systems and recipients

Deleting from a source table does not automatically clean already exported CSVs or recipient systems. Establish organizational control and remediation rights; coordinate via contractual channels and retain response evidence.

### Step 6. Verify outcomes and update policies

After remediation, retest permissions, masking, export paths, logs, retention, and deletion. Fill metadata gaps, remove excess collection points, and build alerts to prevent recurrence.

## 8. Managing evidence and uncertainty

An incident record serving legal evaluation needs **consistency, traceability, and protection**. Avoid recording definitive conclusions based solely on automated alerts.

Principles:

- **Clear timestamps and timezones:** distinguish occurrence, detection, verification, internal escalation, and remediation times; use synchronized clocks.
- **Evidence provenance:** document log-producing systems, queries, config snapshots, collectors, timestamps, versions, and verification methods.
- **Minimize duplication:** keep only truly necessary evidence; avoid dumping raw sensitive records into tickets, chats, or broad tools.
- **Integrity and access control:** govern viewers, versions, and storage; apply integrity checks and access audit trails where appropriate.
- **Originals and working copies:** preserve originals per procedure, using minimized copies for routine analysis.
- **Chain of custody:** where situations may require it, log who received, handled, transferred, and why; avoid enforcing one rigid “chain of custody” format where inapplicable.
- **Bounded retention:** preserve evidence per substantiated duties; never cite “investigation” to keep all data from every system indefinitely.

Example phrasing: “On Day T, a bucket configuration permitting out-of-scope access was detected; permissions were closed at T+15 minutes; no evidence confirms data was downloaded; checking access logs and recipients across the relevant window.” This is far more accurate than announcing “all data was stolen” without proof.

## 9. Sample legal impact assessment record

Below is a **hypothetical internal record** to support coordination. `under_assessment` is not a legal conclusion.

```yaml
assessment_id: LEGAL-IMPACT-EXAMPLE-009
incident_id: INC-DATA-EXPORT-042
assessment_state: under_assessment

event:
  detected_at: "2026-11-30T03:20:00Z"
  observed_at: "2026-11-30T03:10:00Z"
  summary: "Report export path may return contact fields out of scope"
  verified_facts:
    - "Export endpoint returned a file in production"
    - "File included contact_email column unnecessary for report"
  uncertainties:
    - "Full list of downloaders and download counts not yet verified"
    - "All downstream copies not yet identified"

data_scope:
  source_asset: commerce/order-reports
  source_purpose: monthly_order_statistics
  classification: RESTRICTED
  affected_fields:
    - contact_email
    - order_month
  estimated_records: unknown
  possible_destinations:
    - reporting-downloads
    - third-party-reporting-client

candidate_impact:
  - unauthorized_excessive_disclosure
  - contractual_sharing_scope
  - notification_obligation_review
  - remediation_and_evidence_preservation

responsibilities:
  incident_commander: security-response-lead
  data_owner: commerce-data-owner
  legal_reviewer: privacy-legal-team
  engineering_owner: reporting-platform

actions:
  - description: "Temporarily block export containing out-of-scope fields"
    status: completed
  - description: "Verify download logs and copies"
    status: in_progress
  - description: "Assess obligations against actual scope"
    status: pending_legal_review

evidence_refs:
  - "restricted://incident/INC-DATA-EXPORT-042/access-review"
  - "restricted://incident/INC-DATA-EXPORT-042/schema-diff"

decision:
  legal_conclusion: not_yet_determined
  notice_required: not_yet_determined
  reviewed_at: null
  next_review_trigger: evidence_update
```

URLs in `evidence_refs` are **illustrative identifiers**, not real access paths. In production records, use controlled evidence stores and avoid embedding customer emails or contents directly in YAML.

Crucially, **acknowledge unknown data**. Never write `notice_required: false` merely because investigation is unfinished; equally, do not assume `true` before verifying conditions in context.

## 10. Linking legal impact with classification and minimization

Legal impact drops when organizations **do not collect or keep** unneeded data. Data never collected cannot leak from the organization's stores; still, verify it does not enter logs or side channels.

| Control | Risk reduced | Implementation evidence |
|---|---|---|
| **Field minimization** | Over-collection, large incident scope | Schemas accept only approved fields; tests reject extras |
| **Purpose limitation** | Out-of-purpose reuse | Purpose registry, reuse reviews, runtime policies |
| **Classification + access control** | Sensitive leaks via overly broad permissions | Labels, policies, negative tests, audits |
| **Masking/de-identification** | Raw exposure via reports or secondary envs | Test outputs and re-identification reviews |
| **Export and recipient limits** | Uncontrolled sharing or data duplication | Approvals, contract alignment, recipient lists |
| **Retention and purge** | Over-retention or missed deletions | Job statuses, deletion lag, downstream verification |
| **Log and backup protection** | Leaks through secondary paths | Redaction tests, access rights, backup cycles |
| **Synthetic test data** | Unnecessary production cloning | Environment design, tests free of real data |
| **Change control** | Risk creep when adding fields, SDKs, vendors | Gate reviews and pipeline verification |

Yet risk reduction **does not replace meeting obligations**. Masked fields can still fall within personal data scope if re-identifiable; aggregated reports with tiny groups can still reveal individuals. Conclusions must rest on concrete evaluation.

### 10.1. Retention periods: both too long and too short carry consequences

A balanced retention policy weighs at least three factors:

1. **Actual purpose:** which functions still need the data?
2. **Applicable obligations:** which records require minimum retention or holding until a set date?
3. **End conditions and exceptions:** valid deletion requests, legal holds, disputes, timed backups, and restore workflows.

For example, transaction records may require retention under specific obligations, whereas notification email copies do not need the same window. Split them into separate assets/purposes instead of holding the entire record under the longest limit.

## 11. Practical scenario: report CSV containing customer emails

**Context:** A commerce system has a dashboard tracking monthly order counts. After an upgrade, the CSV export endpoint accidentally adds column `customer_email`. The file is downloaded by an account belonging to a BI vendor. Business-wise, the report needs only month and order count; the vendor has no need for emails.

### 11.1. Verify facts; do not jump to conclusions

Initial questions:

- What were the schemas pre- and post-update? Did it actually export emails or just an empty header?
- Which role called the endpoint, was it validly authenticated? Which access path and where are files stored?
- How many populated records, generated files, and potential viewers are confirmed?
- Do logs, caches, temporary download links, or BI copies hold those values?
- Which data category is email and what was its original collection purpose?
- Which vendor contracts and processing/sharing terms apply?
- Which security incidents, out-of-scope sharing, or legal obligations **need assessment**?

Even before confirming external downloads, engineering can **stop exporting the unneeded column** and security can restrict download privileges, while logging the timeline and preserving relevant evidence per procedure.

### 11.2. Impact categorization

| Dimension | Initial assessment | Who confirms |
|---|---|---|
| Security | Sensitive column entered unnecessary export path | Security + engineering |
| Privacy | Potential contact sharing outside reporting purpose | Data owner + privacy |
| Legal | May touch purpose limits, sharing terms, contracts, and notice duties | Privacy/legal |
| Operational | Must fix schema, check old files, recipients, and download paths | Engineering + operations |
| Retention | How long do CSVs persist, where to delete and verify? | Data owner + technical owner |

Without sufficient data, **do not conclude** notification is mandatory or sanctions apply. Output a list of items to verify and track with timestamps.

### 11.3. Remediation and verification steps

1. Pause the over-scoped export or strip `customer_email` server-side.
2. Reconcile file generation history, permissions, downloads, and recipients.
3. Coordinate with the recipient via designated channels, requesting data handling and keeping response evidence if applicable.
4. Privacy/legal checks applicable obligations and decides on notices, rights handling, or other legal steps.
5. Engineering adds contract tests ensuring CSVs contain only `month` and `order_count`.
6. Check temp files, buckets, caches, logs, BI, and retention policies; handle copies per approved scope.
7. Document outcomes, root cause, and recurrence-prevention controls.

**Lesson:** Avoiding exporting emails upfront is a far more effective minimization safeguard than hunting down and deleting copies after sharing.

## 12. Additional scenario: deletion request meets old backups

Suppose a customer requests deletion of data whose purpose ended. The primary system finishes deleting, while immutable backups retain the record within their designed cycle.

Handlers must clarify:

- Which data types, timestamps, and systems are covered by the deletion obligation?
- Do other retention duties or valid legal holds block part of the action?
- How are backups encrypted and access-restricted? What are their lifecycle and expiry dates?
- Is safe selective deletion feasible, or must approved backup rotation govern?
- Upon restore, which mechanism reapplies deletions before returning data to service?
- What response goes to the requester—staying accurate without promising beyond verification capability?

**Do not state “permanently deleted from all systems”** if recoverable copies still exist. Equally, do not assert every backup must be wiped instantly: requirements depend on applicable laws and conditions. Govern via explicit policies, restricted access, expiry schedules, and qualified review.

## 13. Embedding obligations and impacts into technical policy gates

A data policy can encode approved purposes, recipients, classifications, and conditions. On high-risk flows, a gateway or service can enforce these checks prior to exporting data.

Illustrative pseudocode only:

```text
authorizeSensitiveDataExport(actor, request, destination):
    asset = dataInventory.getVerified(request.assetId)
    purpose = purposeRegistry.getApproved(request.purposeId)

    if asset is missing or purpose is missing:
        deny("Unknown asset or processing purpose")

    if not authorization.allows(actor, asset, purpose):
        deny("Actor is not authorized")

    if not processingConditions.satisfied(asset, purpose, destination):
        deny("Required processing conditions are missing")

    if not sharingPolicy.allows(asset, purpose, destination):
        deny("Recipient or sharing scope is not approved")

    if not requestWithinApprovedFieldsAndRecords(request, asset, purpose):
        deny("Export exceeds minimum necessary scope")

    protected = readAndTransformMinimumData(request, asset, purpose)

    if not recipientControlsVerified(destination, asset.classification):
        deny("Destination security controls are not verified")

    registerDerivedAssetAndRetention(
        output = protected,
        source = asset.id,
        purpose = purpose.id,
        destination = destination
    )

    export(protected, destination)
    auditMetadataOnly(actor.id, asset.id, purpose.id, "export_allowed")
```

`processingConditions.satisfied` must enforce **policy verified by qualified authorities**, never trusting a caller's self-declared “valid” flag in the request. A `purpose_id` or `legal_basis_id` is supporting control metadata, **not an authorization grant by itself**.

Production design must also address distributed failures, partial file exports, revocable download links, secret handling, transactions, record-level access, post-transform content checks, and preventing retries from creating ungoverned copies.

## 14. Testing controls and legal impact assessment readiness

Test both **prevention** and **evidence-backed investigation readiness**.

| Test | Action | Expected result |
|---|---|---|
| Over-collection | Submit a sensitive field outside approved schema | Server rejects or handles per safe policy; not logged |
| Wrong purpose | Use transaction data in an unapproved marketing request | Data denied; decision recorded via metadata |
| Over-scoped export | Request adding email to order-count report | Denied or stripped under control; no email file created |
| Unauthorized recipient | Switch destination to an unlisted vendor | No data transmitted |
| Misconfigured access | Unqualified account accesses bucket/export | Blocked; permission-test evidence recorded |
| Sensitive logs | Trigger API error with synthetic test data | Logs/traces contain no sensitive payloads |
| Test copies | Provision staging via test-data pipeline | No out-of-scope production copies created |
| Retention | Records and exports hit deletion expiry | Tasks, retries, and downstream verification run |
| Backup restore | Restore backup containing deleted records | Deletion policy reapplied before reopening access |
| Incident assessment | Simulate overly broad bucket with no downloads | Record distinguishes misconfiguration from confirmed access |
| Evidence | Collect test logs and hand off across teams | Provenance, timestamps, permissions, and action history intact |
| Notice obligations | Simulate event needing legal review | Escalation, decision-maker, milestones, and unverified state tracked |

Run tests with synthetic or controlled data; never stage real incidents or expand collection merely to test.

### 14.1. Useful governance metrics

- Percentage of data assets with verified **purpose, owner, classification, and retention**.
- External sharing flows lacking recipient mapping or condition review.
- Fields caught over-collected relative to approved schemas.
- Policy-compliant deletion completion rate and unverified copy count.
- Time from data-event detection until both security and privacy/legal receive notice.
- Share of incidents recording timelines, evidence, and uncertainty levels.
- Vendors with data flows lacking defined notice/deletion responsibilities.
- Overdue retention exceptions or legal hold reviews.
- Share of incident drills archiving obligation determinations, remediation steps, and post-checks.

Never measure quality solely by “zero violations reported,” as that can indicate **blind spots in detection, classification, or internal reporting**, rather than low risk.

## 15. Common mistakes

1. **Equating a technical incident with a legal breach conclusion.** Ignores verification of facts, law, scope, and qualified authority.
2. **Focusing solely on fines.** Overlooks remediation, notifications, contracts, subject rights, and evidence preservation.
3. **Applying one breach-notice deadline across all countries and organizations.** Deadlines and triggers must be verified under applicable law.
4. **Deleting data or logs immediately during an incident.** Can destroy needed evidence or breach preservation duties; follow coordinated workflows.
5. **Keeping all data forever “in case of disputes.”** Retention requires valid basis, scope, and reviewed duration.
6. **Checking only the source database.** Misses exports, caches, logs, BI, vendors, backups, DLQs, or test environments.
7. **Failing to separate accessible data from downloaded data.** Causes overclaiming in reports or under-scoping assessments.
8. **Assuming encryption or masking guarantees compliance.** Purpose, sharing permissions, and retention duties still require assessment.
9. **Delegating all legal questions to security engineers.** Security verifies technical impact, not authoritative legal duties.
10. **Not knowing vendor responsibilities upfront.** Contracts and processing roles must be clear before incidents happen.
11. **Pasting all affected personal data into investigation tickets.** Creates another uncontrolled sensitive datastore.
12. **Scoring risk with mechanical formulas.** No formula replaces mandatory obligations or evidence-based conclusions.
13. **Failing to review post-remediation.** The same root cause may linger in other endpoints or unmanaged copies.

## 16. Applied exercise

**Context:** A booking platform collects name, email, appointment time, and free-text notes to confirm appointments. The stack includes an API, database, notification service, analytics warehouse, logs, backups, and staging. During a change, an SDK begins logging note contents; a reporting team also exports CSVs with emails to a partner. Recently, the CSV bucket was found to have overly broad permissions. Unknown whether unauthorized people downloaded files.

Act as the impact assessment team and complete the following:

1. List **known facts**, **suspected items**, and **missing information**; do not claim data was stolen.
2. Build an inventory of assets, data types, classification labels, collection origins, purposes, and relevant copy locations.
3. Identify obligation categories privacy/legal may need to review: purpose, sharing, contracts, safeguards, retention, notification, and data rights.
4. Separate technical, privacy, potential legal, operational, and reputational impacts; propose evidence for each.
5. Prioritize containing logs/buckets, gathering evidence, contacting the partner, fixing pipelines, and post-checks without destroying needed evidence.
6. Assign owners for each action: security owner, data owner, engineering, privacy/legal, and incident commander.
7. Draft a concise YAML record with `assessment_state`, `verified_facts`, `uncertainties`, `candidate_impact`, `actions`, and `decision`.
8. Propose at least five anti-recurrence tests: field minimization, log redaction, bucket permissions, blocking email exports, retention checks, and post-backup-restore handling.

**Solution guidance:** Block logging free-text notes and tighten bucket/export permissions while preserving timelines and relevant evidence per procedure. Lacking download confirmation, write “access unverified” rather than “no access” without sufficient logs. Privacy/legal must assess applicable laws and contracts, determining notice obligations, timelines, and recipients. Data owners verify purpose and minimum fields; engineering builds changes and tests; security scopes the incident and copies. Update final conclusions as new evidence arrives.

**Remember:** *Legal impact* captures consequences arising from obligations and liabilities tied to processing or protecting data. Good assessments never guess violations or penalties; they **verify facts, scope data and copies, connect applicable duties to qualified authorities, and track remediation with evidence**. Collection minimization, purpose limitation, classification, masking, bounded sharing, retention, deletion, and protecting logs, backups, and tests cut risks right in system design.
