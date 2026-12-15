# Classification and Handling Rules

**Chapter:** Policy Governance  
**Module:** SECURITY_DATA_PROTECTION_PRIVACY — protecting privacy across the entire personal data lifecycle, from purpose specification, collection minimization, transparency notices, and data subject rights to Privacy by Design, sharing, retention, deletion, and privacy impact assessments.

A product team exports a learner progress report for a corporate administrator. The file is named `progress-public.csv` because it contains no passwords or payment details, so the operator assumes it can be sent via a shared link. In reality, the file includes employee IDs, names, login timestamps, personal courses, and a predicted “dropout risk” score. Even without any field labeled “secret,” this combination can identify learners, reveal behavior, cause misjudgment of capability, and exceed the corporate reporting scope.

The issue is not merely **mislabeling**. The organization has not translated classification into **handling rules**: which data falls within purpose scope, who may view it, to whom it may be exported or shared, what protection level is required, when it expires, and how individuals can exercise their rights.

**Classification and handling rules** form a controlled decision system to **identify the nature and context of data**, attach appropriate **governance labels/attributes**, and apply **restrictions and handling safeguards** throughout the data lifecycle. Classification is useless if a system can still send data beyond authorized scope simply because a file is named “internal.”

> **Legal Boundary:** “Personal data,” “sensitive data,” categories with heightened protection, processing bases, notice obligations, data transfers, and data subject rights must be determined under actually applicable laws. The PUBLIC / INTERNAL / CONFIDENTIAL / RESTRICTED levels in this lesson are **illustrative internal security label models**, not a universal legal classification system. Internal labels must never be used to decide unilaterally which data may be processed or to skip legal requirements. This lesson provides design and governance guidance and does not replace legal review.

## 1. Learning Objectives

After this lesson, learners can:

1. Distinguish **data classification** from **handling rules** and from **assessing legal processing basis/scope**.
2. Identify direct personal data, indirect personal data, inferred data, combined datasets, documents containing personal information, and high-impact data.
3. Design a **multi-dimensional** classification model covering identifiability, contextual sensitivity, purpose, recipients, source, and lifecycle.
4. Build a control matrix for **collection, storage, access, sharing, data export, logging, analytics, retention, and deletion**.
5. Understand how to manage **exceptions, policy conflicts, Owners, label changes, and B2B/B2C authorization**.
6. Translate policies into **data contracts, metadata, rule tests, and evidence** to verify correct system enforcement.
7. Apply rules in a LearnHub scenario, spot common errors, and select safeguards aligned with Privacy by Design.

## 2. Why Must Classification Go Hand in Hand With Handling?

A label like `CONFIDENTIAL` signals that data needs protection, yet **does not by itself answer**:

- Is there an established **basis and purpose** for processing this data?
- Is it **necessary** to collect this field to fulfill the feature?
- May it be used for a **secondary purpose** newly proposed by the analytics team?
- May an administrator of Enterprise A view data on learners’ **self-purchased courses**?
- Should logs, BI, exports, and partners **receive the same level of data**?
- Until **what event/criterion** is data kept, and what substantiated exceptions apply?
- When an access, rectification, or deletion request arrives, **which locations must be checked**?

Good policy follows the chain **classification → handling decision → technical/operational controls → evidence**.

| Component | Question | Example |
|---|---|---|
| **Classification** | What properties and risk levels does the data carry? | Email is identifiable; inferred scores may impact learner opportunities. |
| **Purpose** | What is the data used for? | Sending reminders for corporate-assigned courses. |
| **Permission Scope** | Which subjects, recipients, and conditions are involved? | Only administrators authorized for the assigned program and tenant. |
| **Handling Rules** | Which actions are allowed/must be restricted? | Reporting API does not return personal course history or support tickets. |
| **Enforcement Safeguards** | Where are controls placed? | Record-level authorization, field allowlists, retention jobs. |
| **Evidence** | How do we know the rule is effective? | API/export tests, schema snapshots, vendor traceability, and access checks. |

**Do not equate “permitted to read under a security label” with “permitted to use for a new purpose.”** A data analyst may have warehouse access for operations, yet not be authorized to use all records for marketing or HR evaluation.

## 3. Three Governance Tiers: Principles, Policies, and Operational Rules

An organization can separate documents so policies do not become empty slogans:

| Tier | Function | Example |
|---|---|---|
| **Organizational principles/rules** | State overall commitments and boundaries. | Personal data is processed only for specific purposes under suitable conditions; collection is limited to what is necessary. |
| **Data policies and standards** | Define classification levels, roles, minimum controls, and exceptions. | RESTRICTED data requires narrow access permissions and evidenced export controls. |
| **Operational rules / data contracts / runbooks** | Convert requirements into testable conditions. | Reporting endpoint returns only `course_assignment_id` and `completion_state` for the authorized tenant. |

Tiers must remain **consistent**: policy cannot nullify law, and technical rules cannot expand scope beyond approved policy.

### Example of a Common Gap

**Principle:** “We protect learner privacy.”  
**Policy:** “Learning data is CONFIDENTIAL.”  
**Yet the API:** returns full learning history to every administrator sharing the same email domain.

This is a failure of **purpose and authorization enforcement**, which cannot be fixed merely by changing a label to RESTRICTED in a document.

## 4. Do Not Classify Along a Single Dimension

Data is not simply “sensitive or not.” Consider at least five dimensions:

1. **Identifiability and linkability:** direct, indirect, pseudonymized, derived, aggregated, or proven anonymous in context.
2. **Contextual impact/sensitivity:** what consequences could disclosure cause to individuals and the organization; are legally heightened-protection groups involved?
3. **Purpose and processing conditions:** which feature the data serves, and how basis and reuse limits are assessed.
4. **Recipient/access boundaries:** data subject, need-to-know staff, B2B customers, partners, vendors, external parties.
5. **Lifecycle and state:** newly collected, active use, combined/inferred, archived, exported, pending deletion, held under exception, or disposed.

You may add **source, storage location, processing country, contract, retention period, related rights, systems/copies, and Owner**. This is governance metadata—not a permanent “good/bad” tag for all data.

### Example of a Multi-Dimensional Record

A course completion score can simultaneously be:

- **PERSONAL_INDIRECT:** tied to a learner ID linkable to identity.
- **CONFIDENTIAL:** internal access-restriction label.
- **PURPOSE=TRAINING_PROGRESS:** serving progress tracking.
- **TENANT=A / PROGRAM=P1:** scoped to an assigned program.
- **RECIPIENT_SCOPE=AUTHORIZED_TRAINING_ADMIN:** group permitted to receive under verified conditions.
- **RETENTION=POLICY_REF_PENDING:** no approved retention rule yet; must be resolved before enabling the activity.

Having labels does not mean those conditions are **validly approved**. Missing or wrong metadata must trigger review rather than implicitly allowing processing.

## 5. Distinguishing Personal Data From Internal Security Labels

**Personal data** does not necessarily contain a name or national ID number. In many contexts, information identifying a person **directly or indirectly**, or linkable to that person by reasonable means, still needs to be governed as personal data.

| Example | What to Examine? | Practical Conclusion |
|---|---|---|
| Full name and personal email. | Direct identification and account linkage. | Typically personal data. |
| Internal learner ID. | Is there a lookup table, API, or other system to identify the person? | Usually still linkable personal data. |
| IP address, cookie ID, device ID. | Can it link sessions, devices, accounts, or users? | Must be assessed in context; never assumed anonymous. |
| Completion status and exam scores. | Tied to account ID or individual reporting? | May be personal data on learning outcomes. |
| AI dropout risk score. | Tied to an individual and affecting treatment? | Inferred data can be high-impact personal data. |
| Support ticket. | Contact details, personal circumstances, or attachments? | Classify both the document and fields inside. |
| Aggregate report of completion counts. | Small groups, filter combinations, or re-identification paths? | Can reduce risk, but must check inference risks. |
| Hashed or substituted pseudonym. | Does a mapping table or join capability exist? | Not anonymous by default. |
| Table with name column removed. | Do remaining columns suffice to identify via another source? | “No name” does not prove non-personal. |

**A document labeled PUBLIC may still contain personal data** (e.g., profile photos made public for a specific purpose). That info is public **does not create a right to reuse it for all purposes**.

## 6. Heightened-Protection Data: Law and Consequences

Legal regimes may designate categories requiring special processing conditions or safeguards, though **lists differ across countries**. When applicable, consult the exact definitions and requirements.

Beyond statutory categories, organizations must assess **contextual harm**:

| Category / Processing Reality | Risks to Weigh | Classification / Routing Approach |
|---|---|---|
| Health data in support tickets. | Private disclosure, discrimination, psychological harm. | Check statutory protected categories; restrict viewers and ticket exports. |
| Financial/payment info. | Fraud, transaction exposure, impersonation. | Narrow permissions, field minimization, check sector/related obligations. |
| Identity documents or verification proof. | Impersonation, long-term harm if leaked. | Do not demand arbitrarily; restrict access/retention, delete once unneeded. |
| Authentication data, passwords, tokens. | Account takeover or system compromise. | Dedicated secrets controls; exclude from analytics, logs, or normal tickets. |
| Children’s / special-protection data. | Comprehension/guardian authority, long-term impact. | Assess regulations, purposes, and heightened risks per activity. |
| Capability predictions or dropout risk scores. | Labeling, lost opportunities, false conclusions. | Assess impact, recipients, and correction/explanation rights; not just field names. |
| Location, schedules, or detailed contact info. | Stalking, harassment, or physical safety risks in specific contexts. | Reduce precision/frequency, limit exports and retention. |

**Do not automatically call all RESTRICTED-labeled data “legally sensitive data.”** Internal security labels may be broader than or different from statutory definitions; the two taxonomies must align without conflation.

## 7. Illustrative Four-Tier Internal Security Model

Many organizations use tiers like PUBLIC, INTERNAL, CONFIDENTIAL, RESTRICTED. The table below illustrates **governance labeling** only; it neither alters legal obligations nor grants processing permission.

| Tier | Internal Meaning | Example in LearnHub | Reference Controls |
|---|---|---|---|
| **PUBLIC** | Content approved for publication to a defined audience. | Public course catalog, feature guides. | Change control; do not insert personal data outside publication scope. |
| **INTERNAL** | Operational info intended only for authorized internal staff. | Internal SOPs without personal records. | Organizational authentication and bounded sharing. |
| **CONFIDENTIAL** | Data whose improper disclosure could cause significant harm. | Account profiles, identifiable progress, learner rosters. | Need-to-know access, protection in transit/at rest, export/sharing monitoring. |
| **RESTRICTED** | Requires heightened risk-based controls, e.g., highly sensitive verification or high-impact inferences. | ID verification docs, health info in tickets, sensitive analytics outputs. | Narrow access, special approvals, copy restrictions, access tracking, and expiry. |

**Three mandatory notes when applying:**

1. **Classify based on actual content and context, not merely file names, folder labels, or storage location.**
2. **PUBLIC does not exempt personal data rules**; published for one purpose does not permit free scraping and reuse.
3. **RESTRICTED does not forbid all processing**; necessary activities with proper conditions and proportionate controls may run under verified processes.

## 8. Decision Workflow for Classifying New Data

Before labeling, understand what the data actually is and how it is used.

~~~mermaid
flowchart TD
    A["New field / dataset / document / output discovered"] --> B["Identify source, subjects, and purpose"]
    B --> C{"Identifiable or linkable to a person?"}
    C -->|"Yes or unsure"| D["Attach personal-data attributes and review"]
    C -->|"Proven not in context"| E["Document basis and anonymization/aggregation terms"]
    D --> F["Check legal, contextual, and harm sensitivity"]
    E --> F
    F --> G["Assign internal security tier"]
    G --> H["Attach purpose, tenant, recipients, retention, Owner"]
    H --> I{"Processing conditions and rights verified?"}
    I -->|"No"| J["Block unapproved processing; complete review"]
    I -->|"Yes"| K["Issue collection, use, sharing, retention, deletion rules"]
    K --> L["Enforce and test across API, pipeline, export, vendor"]
    L --> M["Monitor changes and reclassify"]
~~~

### Application Steps

1. Identify the **unit being classified**: field, record, dataset, document, dashboard, screenshot, model output, export, or backup.
2. Clarify **linkability to individuals**; do not rely on whether a name is present.
3. Examine **purpose, recipient types, power dynamics, and misuse consequences**.
4. Flag categories needing legal condition assessment or heightened protection.
5. Select the **internal restriction tier** and corresponding rules, recording rationale.
6. Assign **Owner, systems, retention period/criteria, sharing terms, and related rights**.
7. Test real behavior and revisit whenever data is combined or reused.

When foundational info is missing, policies should define a **REVIEW_REQUIRED** state or apply proportionate interim controls. Never assume data is “safe” just because an automated classifier detected no keywords.

## 9. When Must Classification Be Upgraded or Reviewed?

Classification is not a one-time task. A dataset can change character when **combined, inferred, or shared**.

| Change | Why Re-Review? |
|---|---|
| Adding email or learner ID to a statistics table. | Increases ability to tie reports to individuals. |
| Joining two datasets on a shared ID. | Can create a deep behavioral profile even if each table alone seemed low-sensitivity. |
| Combining B2B data with B2C course history. | Alters purpose/recipients, creating out-of-scope risk. |
| Generating AI scores from logs. | Creates inferred data with distinct harms and use conditions. |
| Enabling export/download or link sharing. | Spawns external copies where access and retention are harder to control. |
| Adding an SDK or vendor. | Introduces new recipients/purposes/processing locations. |
| Changing user audience or applicable laws. | Transparency, rights, heightened protections, or transfer rules may shift. |
| Data aggregated/anonymized under a reviewed method. | May change identifiability, yet needs evidence and re-evaluation if context shifts. |

**Conditional inheritance principle:** copies or combined results must not automatically “downgrade” merely by changing format. Conversely, not every aggregated product must carry every source’s label forever; an approved assessment method covering **re-identification risk, purpose, recipients, and harm** is required before downgrading.

## 10. One Dataset May Contain Multiple Field Types

File-level classification alone can be **too coarse**, while column-only classification can **miss combination risks**.

### Example Learner Table

| Field | Identifiability | Risk and Context | Rules to Evaluate |
|---|---|---|---|
| `learner_ref` | Indirect identifier, usually linkable. | Links profiles and multiple services. | Control mapping tables; record-level authorization. |
| `display_name` | Directly identifiable or via context. | Exposes course participant lists. | Show only to authorized recipients. |
| `course_ref` | Indirect when tied to an individual. | Courses may reveal interests or personal circumstances. | Separate B2B programs from personal courses. |
| `completion_state` | Individual-linked learning data. | May be interpreted as capability or performance. | Explain accurately and limit recipients. |
| `support_message` | Free text may contain diverse data. | Unexpected, sensitive, or third-party data. | Restrict readers; keyword search insufficient; handle attachments. |
| `risk_score` | Individual-linked inferred data. | Mislabeling, lost opportunities if shared with managers. | AI assessment, purpose, use limits, rectification rights. |

A three-column export may require **re-evaluating the entire set** because joined fields raise linkability. **Row-level authorization** remains mandatory even when the whole table shares the label CONFIDENTIAL.

## 11. Lifecycle Handling Rules Matrix

A label has value only when tied to action. Below is a **reference matrix** to adapt to real context, laws, and systems.

| Activity | Approved PUBLIC | INTERNAL | CONFIDENTIAL | RESTRICTED |
|---|---|---|---|---|
| **Collection** | Only with specific purpose if individual-related. | Collect per business need. | Minimize collection; appropriate notice/processing conditions. | Heightened review of necessity, conditions, and sources. |
| **Storage** | Ensure exact published content. | Prevent unintended public exposure. | Access controls, data protection, and retention limits. | Narrow access, access monitoring, heightened protection. |
| **Access** | Per actual publication scope. | Internal users with duties. | Role/record/purpose-based authorization. | Strict need-to-know permissions and review. |
| **Copy/Export** | Version control and validity on release. | Share only within needed scope. | Restrict fields/recipients, log appropriately. | Special approval per workflow and secure channels. |
| **Partner Sharing** | Does not authorize personal data reuse. | Requires need and proper terms. | Assess purpose, role, contract, transfer, minimization. | Elevated review, strict payload limits, and evidence. |
| **Analytics/AI** | Still check basis/purpose if individuals involved. | Use only within assessed scope. | Reduce fields/identifiers, inspect inferred data. | Assess impact, recipients, and usage restrictions. |
| **Retention/Deletion** | Per actual data purpose/law. | Per internal data schedule. | Per-category retention, control copies and rights requests. | Tight schedules, clear exceptions, reconcile related systems. |
| **Incidents** | Assess actual content and impact. | Assess operational risk. | Assess affected individuals, recipients, applicable obligations. | Priority escalation per harm and procedure. |

**Do not read this matrix as an automatic “permitted to process” table.** Internal access permissions and technical safeguards **do not replace** legal conditions or assessed purposes; applicable laws may require extra safeguards for data at any tier.

## 12. Collection Rules: Purpose First, Data Second

**Classification** determines protection levels, but the first question at collection must be **is processing this data necessary?**. Over-collected data does not become appropriate simply because it is encrypted and labeled.

### Joint Product and Data Workflow

1. PM describes the **specific purpose** and user value.
2. Data Owner/Engineering lists proposed **fields, sources, frequency, granularity, and recipients**.
3. Privacy/Legal assesses **basis, processing conditions, subject groups, and obligations**.
4. Security/Data Governance assigns **classification tier and safeguards**.
5. Product documents **fields excluded by design** and review triggers.
6. Engineering implements **allowlists**, validation, and payload tests at collection points.
7. Adding fields or sources triggers **change review** rather than automatically reusing old approvals.

### Example

To save the last lesson visited, course ID, lesson ID, and account-linked status may suffice; date of birth, home address, GPS, or every click are not needed by default. If a separate security feature needs IP/logs, define a **separate safety purpose**, permissions, and retention rather than bundling them into “learning progress.”

## 13. Use Rules: Purpose Does Not Follow Security Labels

A table labeled CONFIDENTIAL may serve **multiple distinct purposes**, each with different conditions and recipients.

| Data | Proposed Purpose | Questions Before Use |
|---|---|---|
| Email | Account login. | Needed for auth/service; how processed and disclosed? |
| Email | Marketing new courses. | Separate basis/choice where applicable; how does user withdraw? |
| Course progress | Resume learning. | Need per-question scores or only lesson ID/status? |
| Course progress | Enterprise program reporting. | Which program, which subjects, where are recipient boundaries? |
| Access logs | Account protection and diagnostics. | Purpose, content, reader, and retention limits defined? |
| Access logs | Measuring worker productivity. | Is this a new purpose; is it lawful and proportionate? |
| AI score | Suggesting learner support. | Reliability, output limits, and feedback path defined? |
| AI score | Personnel ranking. | Impact on opportunities, basis, rights, recipients, PIA/DPIA? |

**Owning data or being able to read it does not grant permission to use it for every purpose.** Rules should bind usage permissions to `purpose_id` or equivalent, with human review whenever purposes expand materially.

## 14. Storage and Information Protection Rules

Storage measures depend on data nature, impact level, systems, and risk. Never write a policy claiming “only RESTRICTED needs security”: personal data at other tiers still requires appropriate protection.

### Controls Commonly Evaluated

- **Partitioning and access boundaries:** production/test environments, tenants, apps, BI warehouses, ticket stores.
- **Encryption in transit/at rest where appropriate:** paired with key management and access controls, not just a config checkbox.
- **Secrets management:** passwords/tokens never stored in plain columns or general logs; use proper mechanisms.
- **Log/APM minimization:** keep IDs, support text, OTPs, and tokens out of request bodies.
- **Duty-based access:** never give all analysts, Support, or admins universal access.
- **Preventing uncontrolled copying:** downloads, email, clipboard, backups, exports, and test environments.
- **Integrity controls:** prevent stale inaccuracies from causing ongoing harm to individuals.
- **Copy and retention management:** know where data resides, who is accountable, and when disposal runs.

**Encryption and classification do not solve purpose limitation.** A team with decryption access can still use data outside assessed purposes; hence combine usage controls, training, monitoring, and governance.

## 15. Access Rules: Who Sees What, and Why?

Access must bind **role, record, tenant/program scope, purpose, and conditions**. Checking only “logged in” is insufficient.

| Recipient | May Need per Duties and Conditions | Must Not View Automatically |
|---|---|---|
| Learner | Their own learning data and choices. | Other people’s profiles, scores, tickets. |
| Enterprise A Admin | Assigned-course reporting fields in Program A per permissions. | Self-purchased B2C courses, Enterprise B data, private support tickets. |
| Support | Minimal data to resolve one case. | All accounts, verification IDs, or unrelated learning history. |
| Analyst | Analytical data at appropriate identifiability and purpose. | Identity mapping tables and sensitive records when aggregates suffice. |
| Security/Incident Response | Security evidence needed for investigation. | Unreviewed use of logs for ads or staff evaluation. |
| Email Vendor | Target address, message content, and required reference code. | Predicted scores, exam answers, verification documents. |
| Privacy/Legal/Audit | Info/evidence needed for defined functions. | Unconditional access to all raw source data. |

### Mandatory Contextual Tests

- Enterprise A account changes `tenant_id` in request to B: does backend reject it?
- Admin exports CSV: does the export enforce the same limits as the dashboard?
- A learner has both personal and corporate courses under the same email: are they wrongly merged?
- Support accesses direct URLs or alternate APIs: can they read tickets outside their cases?
- Permission revoked: do caches, active sessions, and tokens reflect the change properly?

**Classification labels are supplementary conditions, not replacements for record-level authorization.** Even if an entire table is CONFIDENTIAL, two tenants must stay isolated.

## 16. Rules for Sharing and Transferring Data to Third Parties

When data goes to vendors or external entities, evaluate **purpose, roles, legal basis/regime, recipients, data fields, transfer conditions, and full lifecycle**.

### Checklist Before Enabling a Sharing Flow

1. **Who is the recipient?** Internal unit, B2B client, instructed processor, independent party, or subprocessor?
2. **What is each party’s role per activity?** Do not infer solely from contract titles.
3. **Specific purpose** of the recipient; are there independent uses like ads or AI training?
4. **Which fields are needed?** Can a minimal ID/attribute replace a full profile?
5. **Processing rights/basis and sharing conditions**, including data transfer requirements where applicable, assessed?
6. **Secure channel and receipt permissions**; can an authenticated portal replace emailed attachments?
7. **Retention, deletion/return, backups, subprocessors**, and coordination evidence defined?
8. If an individual exercises rights or an incident occurs, **who notifies and tracks outcomes**?

In legal regimes distinguishing **controller** (determines purposes/means) and **processor** (processes on instructions), determine roles by **actual activity**, not just contract names or tech labels. One vendor may hold different roles across different activities; sharing, instruction compliance, and rights support must be assessed accordingly.

### Flawed Scenario

Product sends an export containing all emails, scores, support history, and AI scores to a vendor solely to send study reminders. This can be **excessive for the purpose**, even if the vendor promises strong encryption.

### Better-Aligned Scenario

The notification service receives a **minimal payload per data contract**, processes under valid instructions and scope, and is verified via field allowlists, retention limits, and rights workflows. Good contracts must still be checked against real request/response behavior.

## 17. Rules for Unstructured Documents, Attachments, and Exports

Major risks hide outside metadata-tagged tables: **CSVs, Excel files, PDFs, screenshots, emails, tickets, Google/Office docs, printouts, and dashboard exports**.

### Handling Principles

- Classify **by actual content**, not file extension or user-assigned filename.
- On export, **inherit necessary constraints** on personal data, recipients, purpose, and retention; never “downgrade” simply because it became a CSV.
- Filter columns and rows **before exporting**, not merely hiding columns in the viewer UI.
- Restrict broad links, unauthenticated links, or uncontrolled expiry.
- Establish mechanisms to **revoke access, manage copies, and monitor** exports once created.
- For unstructured documents, check **embedded content, metadata, comments, version history, and images** where relevant.
- Use appropriate channels; never move real data into demo tools or unrestricted group chats.

### An Anti-Pattern

Database data is labeled RESTRICTED, yet an employee downloads it and saves it to “Team shared” as `report_public_2026.csv`. The source label **does not automatically turn into a technical control** in the destination folder; policy must govern the full chain export → transfer → storage → deletion.

## 18. Telemetry, Logs, and Derived Data Are Not “Non-Personal Data”

System-generated data can also link back to people:

| Source | Example | Classification Question |
|---|---|---|
| **Access logs** | IP, timestamp, account reference, endpoint. | Identifiable/linkable to account? Security purpose and retention? |
| **App events** | Clicks, lessons opened, device, session ID. | Creates long-term behavioral profile; is that detail needed? |
| **Analytics datasets** | Completion aggregates per program. | Are groups large enough; can individuals be inferred via filters? |
| **Search index/cache** | Partial copies of user profiles. | Do permissions, TTL, and deletion track the source? |
| **AI embeddings/scores** | Representation vectors, dropout risk scores. | Linkable to people, inferring private info, or creating impact? |
| **Training datasets** | Historical records/labels used as learning targets. | Purpose, source, recipients, retention, and rights reviewed? |

Never assume logs are “technical data exempt from privacy.” Conversely, do not assume all logs must be deleted immediately: system security may require processing limited data under appropriate basis/purpose. Distinguish **security purposes** from **behavioral tracking or employee evaluation**.

## 19. Classifying Inferred Data and AI

Models can generate **new data about individuals**, even from seemingly mundane inputs. Outputs can cause significant harm when used for decisions.

### Case: Dropout Risk Score

- **Inputs:** completion status, study timing, course deadline.
- **Output:** `dropout_risk_score` linked to learner.
- **Context:** support team uses it to send helpful prompts; later HR asks for it to select staff for advanced training.

**Two classification layers must be examined:**

1. **Data:** inferred score is linkable to a person, carries confidence limits, error risk, and impact-based sensitivity.
2. **Activity:** study support purpose differs from HR opportunity decisions; recipients and consequences differ.

### Recommended Governance Rules

- Never place scores/embeddings in `PUBLIC` merely because they are numbers or nameless vectors.
- Do not use inferred outputs for new purposes without review; a **model card** is not a legal basis.
- Record **feature sources, version, Owner, recipients, processing conditions, retention, and error feedback paths**.
- Check data quality, bias, and explainability; do not turn correlations into causal claims.
- If an activity may significantly affect individuals, assess **PIA/DPIA needs and automated decision rules under applicable law**.
- Design paths to correct source data, handle stale results, and address residual risks in BI/vendor/model outputs.

## 20. Retention: Labels Are Not Retention Periods

A flawed policy often states: “Keep CONFIDENTIAL data 3 years, RESTRICTED data 1 year.” **Security labels alone cannot determine valid retention periods**; retention schedules depend on purpose, actual need, legal conditions, data type, and exceptions.

| Data | Purpose | Milestones to Define | What to Verify |
|---|---|---|---|
| Learning progress | Resume study / program certification. | Course end, account end, or program relation per approved rule. | Certification retention duties, recipients, when need ends? |
| Transaction records | Payment/refunds and accounting obligations. | Milestones and criteria per actual obligations. | Never use voucher exceptions to keep all tickets/AI scores. |
| Security logs | Incident detection and account protection. | Diagnostic/security window and valid investigation holds. | Permissions, granularity, access logs, retention schedule. |
| Support tickets | Issue resolution. | Case closure plus criteria per valid needs. | Attachments with sensitive data and vendor copies. |
| Analytics data | Reporting per assessed purpose. | Analysis period and source/derived handling rules. | Can data be aggregated or de-identified earlier? |
| AI scores | Support per specific purpose. | Expiry of output/model utility per approved terms. | Prevent inaccurate scores from propagating into later decisions. |

### A Complete Retention Rule Needs

- Data category and purpose.
- Subjects, Owner, and systems/recipients.
- Start trigger and **approved period or criteria**.
- Substantiated exception terms, reviewer, and review date.
- End-of-term action: deletion, restriction, or appropriate anonymization.
- Execution evidence and mechanisms for copies, backups, restores.
- Re-review triggers when purpose, data type, or law changes.

**Do not insert hypothetical day counts** from classroom policies into production. `TO_BE_APPROVED` should act as a **blocker to resolve** for the relevant activity, not a valid retention schedule.

## 21. Deletion, Recovery, and Copy Handling

Data may live in **primary DBs, caches, warehouses, exports, search indexes, training sets, vendors, and backups**. Classification and retention must propagate across those paths.

~~~mermaid
flowchart TD
    A["Source record and policy metadata"] --> B["Primary DB"]
    A --> C["Events / warehouse"]
    A --> D["Search / cache"]
    A --> E["Vendor / export"]
    A --> F["Backup / restore"]
    G["Retention or rights request"] --> H["Determine scope and valid exceptions"]
    H --> B
    H --> C
    H --> D
    H --> E
    H --> F
    B --> I["Reconcile outcomes and evidence"]
    C --> I
    D --> I
    E --> I
    F --> I
    I --> J["Respond with accurate status"]
~~~

### Required Controls

1. Copies must carry **source, purpose, Owner, processing scope, and retention schedule** or links to source rules.
2. When a purpose ends, run deletion/restriction/anonymization **within assessed scope**, including synced destinations.
3. Backups may involve different technical/legal constraints; apply **access/use limits, retention periods, and decision re-application on restore** where appropriate.
4. Never claim “deleted everywhere” solely because the primary DB API returned success.
5. Retention exceptions must be **specific and substantiated**, not turned into “keep indefinitely for compliance.”

**Data deletion is a purpose- and law-driven handling rule, not merely changing a security label from CONFIDENTIAL to ARCHIVED.**

## 22. Data Subject Rights and Classification Labels

Users may have rights to information, access, rectification, erasure, restriction, objection, consent withdrawal, or other rights **under applicable regimes**. Internal security labels **are not automatic grounds to refuse** a valid rights request.

| Request | How Classification Helps | Additional Work Needed |
|---|---|---|
| **Access/information** | Locates stores holding personal data and protection level for delivery. | Verify identity, assess rights/scope, protect third-party data. |
| **Rectification** | Finds source tables and derived data potentially affected. | Verify accurate info, sync, and reconcile recipients. |
| **Erasure** | Traces data across sources/purposes/copies. | Check basis, valid retention exceptions, job state, honest response. |
| **Consent withdrawal** | Finds flows relying on purpose/consent state. | Stop corresponding processing where applicable; sync SDKs/queues/vendors. |
| **Objection/restriction** | Identifies systems able to limit usage. | Check legal conditions, rights, and downstream effect. |
| **Explanation of outcomes** | Locates model inputs/outputs, version, Owner. | Meaningful explanation, uncertainty, and rights where required by law. |

**The right to know and security confidentiality must be balanced under law**: technical details or others’ data may be withheld, yet RESTRICTED cannot be used as a blanket excuse to deny all mandatory disclosures.

## 23. Classification and Handling Metadata Sample

A `data_catalog` or `data_contract` should hold enough metadata for operations teams to know **labels, rationale, purposes, recipients, retention, and accountability**. The YAML below is an **unapproved illustrative model**, not an effective policy.

~~~yaml
dataset_id: learnhub_assigned_course_progress
service_name: SECURITY_DATA_PROTECTION_PRIVACY
governance_status: DRAFT_REQUIRES_REVIEW
data_owner: learning_data_owner
policy_owner: privacy_governance
description: progress_for_assigned_training_programs
identifiability:
  type: PERSONAL_INDIRECT
  linkage: learner_reference_maps_to_account
internal_security_classification: CONFIDENTIAL
sensitivity_review:
  context: employment_learning_record
  special_category_under_law: REVIEW_REQUIRED
data_subject_groups:
  - assigned_program_learners
processing_purposes:
  - id: TRAINING_PROGRESS
    justification: deliver_assigned_program
  - id: TRAINING_REPORTING
    justification: report_assigned_program_only
legal_basis_review: PENDING_CONTEXTUAL_REVIEW
data_fields:
  - learner_reference
  - tenant_reference
  - assigned_program_reference
  - course_reference
  - completion_state
excluded_from_this_dataset:
  - private_support_messages
  - personal_purchase_history
  - biometric_data
allowed_recipient_scopes:
  - learner_self
  - authorized_training_admin_in_assigned_program
allowed_uses:
  - resume_learning
  - report_assigned_program_completion
prohibited_without_new_review:
  - employee_performance_scoring
  - third_party_advertising
  - unrelated_model_training
retention:
  trigger: APPROVAL_REQUIRED
  duration_or_criteria: APPROVAL_REQUIRED
  exception_policy_ref: APPROVAL_REQUIRED
rights_workflow_ref: PRIVACY_REQUESTS
access_policy_ref: VERIFIED_ROW_LEVEL_AND_TENANT_SCOPE
sharing_review_ref: B2B_REPORTING_REVIEW
downstream_systems:
  - learning_db
  - authorized_reporting_pipeline
review_triggers:
  - new_field
  - new_recipient
  - purpose_change
  - model_training_request
  - retention_change
  - new_legal_context
~~~

### How to Read the Sample

- `PERSONAL_INDIRECT` indicates data linkable to individuals via identifiers.
- `CONFIDENTIAL` is an internal security tier; **it does not indicate legal basis**.
- `TRAINING_PROGRESS` and `TRAINING_REPORTING` are **two distinct purposes requiring assessment**, not unlimited reuse licenses.
- `APPROVAL_REQUIRED` and `PENDING_CONTEXTUAL_REVIEW` are **unready states**, not production values.
- `allowed_recipient_scopes` requires **record/program-level technical enforcement**, not mere prose descriptions.
- Adding an AI model requires reviewing purpose and outputs rather than inheriting old approvals.

## 24. Machine-Enforceable Rules: Supporting, Not Replacing, Assessment

Many safeguards can be encoded as **policy-as-code**, such as limiting field visibility, testing allowed consumers, or blocking cross-tenant exports. Yet **machines cannot independently determine the legal basis for every case**.

### Pseudocode Controlling an Export Request

~~~text
function authorizeExport(request, dataset, policy):
    if not authenticated(request.actor):
        return DENY("unauthenticated")

    if policy.governance_status != "APPROVED":
        return REVIEW("policy_not_approved")

    if not purposeAllowed(request.purpose, policy):
        return DENY("purpose_not_allowed")

    if not authorizedForTenantAndProgram(
        actor=request.actor,
        tenant=request.tenant,
        program=request.program
    ):
        return DENY("scope_not_authorized")

    if not recipientAllowed(request.recipient, request.purpose, policy):
        return DENY("recipient_not_allowed")

    allowedFields = approvedFieldsForPurpose(
        policy=policy,
        purpose=request.purpose,
        recipient=request.recipient
    )
    if not subset(request.requestedFields, allowedFields):
        return DENY("fields_outside_allowlist")

    if requiresSpecialReview(dataset, request):
        return REVIEW("human_review_required")

    return ALLOW_WITH_OBLIGATIONS(
        audit=minimizedAuditMetadata(request),
        transport=approvedSecureChannel(request),
        expiration=approvedExportRetention(request)
    )
~~~

**Pseudocode is not production code.** Real systems require session/delegation management, IDOR/BOLA defenses, request-context integrity, row-level authorization, permission revocation, error handling, secure auditing, and proper authority for decision-makers. Never allow clients to assert that Legal approved a request.

### Key Understanding

The `purposeAllowed` rule can only work if the organization has **defined and approved purposes** through proper processes. A machine returning `ALLOW` **does not automatically mean all legal obligations are met**.

## 25. Conflicts Between Multiple Handling Rules

In practice, one record may face **multiple simultaneous conditions**: laws, contracts, security policies, purposes, subject requests, retention exceptions, legal holds, or B2B program restrictions.

### Resolution Method

1. Identify **mandatory legal requirements** and exact applicable sources; never assume internal policy can waive them.
2. Examine the **requester’s purpose and rights**, not only the data security tier.
3. Reconcile **contracts/party relationships** within lawful bounds.
4. Determine **data reduction or usage restriction safeguards** that satisfy concurrent requirements.
5. Escalate unclear conflicts to **Privacy/Legal/Data Owner** rather than applying a rigid fixed precedence formula.
6. Record the **decision, basis, scope, approver, and review triggers**.

### Example: Account Deletion and Transaction Vouchers

An individual requests deletion. Learning progress and ticket content may follow different schedules than transaction vouchers still under valid retention obligations. One must not conclude “because it is RESTRICTED, do not delete” or “because deletion was requested, destroy all vouchers immediately.” Assess **each category, basis, period, and exception**; retained parts must have restricted purposes and access permissions.

### Example: Incident Investigation

Logs needed for investigation may have a separate retention basis, yet that never permits reusing logs for marketing or staff monitoring. A valid `legal_hold` or exception must carry **conditions, scope, and review timing**, not an indefinite flag.

## 26. Policy Exceptions: Never Let Them Become Permanent Shortcuts

Occasionally, special access is needed to handle incidents, recover data, or fulfill substantiated requests. Exceptions must be **governed and bounded**, not excuses to ignore classification.

| Exception Field | Required Content |
|---|---|
| **Request and context** | Which action cannot follow standard rules, and why? |
| **Data and purpose** | Categories, records, systems, duration, specific purpose. |
| **Requester and approver** | Roles, authority, and conflict-of-interest checks. |
| **Legal and rights review** | Are there non-waivable mandatory conditions or restrictions? |
| **Alternatives** | Can mock, aggregate, reduced-identifiability, or narrower access suffice? |
| **Expiry and termination terms** | Until when does temporary access last, and who revokes it? |
| **Additional controls** | Monitoring, export blocks, secure channels, minimal evidence logging. |
| **Post-check** | Were permissions revoked, temp copies disposed, and root cause reviewed? |

**Manager approval cannot legalize unlawful processing.** If an exception conflicts with mandatory conditions, redesign or reject the activity rather than setting `APPROVED_EXCEPTION`.

## 27. Incident Classification and Harm to Individuals

A data incident should not be graded solely by system value or record count. Assess **how individuals could be affected**, especially via content exposure, inaccurate inferences, out-of-context sharing, or lingering data.

| Hypothetical Event | Why a Single Label Falls Short | Needed Action |
|---|---|---|
| Email list leaked from a sensitive course. | Even as emails only, course attendance may reveal private circumstances. | Assess recipients, linkability, and harm. |
| AI scores mistakenly exported to HR. | Incident can be **wrong recipient/purpose**, not a hack. | Block sharing, assess harm, run appropriate response flow. |
| ID verification file mis-sent. | High risk of impersonation and lasting harm. | Escalate to Security/Privacy, protect data, evaluate statutory notification duties. |
| Account logs kept past schedule. | May not involve leakage yet increases exposure/reuse risk. | Assess retention, sources, copies, and remediation. |
| Small-group dashboard exposes individual scores. | “Aggregated data” still carries re-identification risk. | Tighten granularity/filters, review access and published content. |

Do not infer breach notification duties solely from a RESTRICTED label; legal processes must inspect **the event, data, harm, applicable law, and triggers**. Likewise, never wait for user complaints before addressing an ongoing risk.

## 28. RACI in Classification and Handling Governance

The matrix below is an example of internal role assignment; real accountability must be approved by the organization. **R** = Responsible; **A** = Accountable within internal governance; **C** = Consulted; **I** = Informed.

| Task | Data Owner / Business | Privacy / Legal | Security / Governance | Engineering / Data | Product / Ops |
|---|---|---|---|---|---|
| Define purpose, value, needed data categories. | **A** | C | C | R/C | **R** |
| Assess legal basis, rights, and protected categories. | C | **A/R** per authority | C | C | C |
| Define taxonomy and handling policy. | C | C | **A/R** | C | C |
| Label datasets, assign Owners. | **A/R** | C | C | **R** technical support | C |
| Implement access, schemas, exports, logs, retention. | C | C | C | **A/R** | C |
| Approve exceptions within authorized scope. | C/A per case | C/A on legal conditions | **R** coordination | C | I |
| Test handling conditions and evidence. | C | C | **R** controls | **R** technical | **A** readiness within authority |
| Track rights requests and copy handling. | C | C/conditions | C | R per system | **R** coordination |
| Review when purposes or laws change. | **A** on purpose | **R** legal | **R** policy | C | R on features |

**RACI must never be used to shift organizational legal duties onto an unauthorized employee.** For concrete cases, clarify who decides releases, approves bases, or orders processing halts.

## 29. Policy Changes and Version Management

Data evolves as products evolve. Governance needs review paths when:

- Adding fields or data sources.
- Shifting from support purposes to analytics or marketing.
- Adding enterprise reports, recipients, or permission groups.
- Deploying new models, embeddings, scoring, or inferences.
- Adding SDKs, vendors, subprocessors, or data transfer endpoints.
- Entering new markets/legal regimes.
- Changing retention rules, deletion criteria, or backup states.
- Discovering authorization flaws or mis-sharing incidents.
- Receiving user complaints on notices, rights, or automated decisions.
- Aggregating, de-identifying, or requesting label downgrades.

### A Change Record Should Contain

| Field | Effect |
|---|---|
| `policy_version` / `dataset_version` | Identifies which rules applied at a given time. |
| `change_reason` | Why the change occurred and which feature needs it. |
| `data_scope_diff` | New fields, records, sources, or identifiability level. |
| `recipient_scope_diff` | New recipients/consumers/tenants. |
| `legal_privacy_review` | Processing conditions requiring reassessment. |
| `security_controls_diff` | Access, transit, logs, exports, security. |
| `retention_and_rights_impact` | Copies, periods, deletion, and subject rights. |
| `tests_and_owner` | Evidence, implementer, and procedural approvals. |
| `rollback_or_mitigation` | How to contain risk if rollout fails. |

**Never “downgrade a label” to bypass export approvals.** Reclassification requires grounded decisions, not just editing YAML or dragging files into another folder.

## 30. Testing Policies Rather Than Only Inspecting Documents

A 100-page policy still fails to prove APIs, reports, SDKs, or vendors comply. Build **test cases along real data processing paths**.

| Test ID | Scenario | Expected Result |
|---|---|---|
| **POL-01** | Table has learner IDs without names. | Still recognized as linkable to individuals; never defaults to PUBLIC. |
| **POL-02** | Adding AI score to a report. | Triggers purpose, harm, and recipient review; does not auto-inherit old approval. |
| **POL-03** | Enterprise A admin exports B’s courses. | Backend blocks cross-tenant access; CSV stays within scope. |
| **POL-04** | Learner has B2C and B2B courses under one email. | B2B report excludes out-of-scope self-purchased history. |
| **POL-05** | API shows three fields, yet response includes phone number. | Allowlist test detects and rejects excess data. |
| **POL-06** | Email vendor receives full learner object. | Policy blocks or enforces payload reduction and review. |
| **POL-07** | Dataset lacks Owner or retention rule. | Never auto-marked “approved”; routed to review queue. |
| **POL-08** | User withdraws consent for optional purpose. | Flows relying on that purpose apply changes per applicable conditions. |
| **POL-09** | Primary DB deletion succeeds while BI and vendor retain data. | Keep pending status, reconcile, do not report full completion. |
| **POL-10** | CSV file labeled PUBLIC contains learner data. | Content scan flags, reclassifies, and prevents out-of-scope sharing. |
| **POL-11** | Staff uses security logs to score productivity. | Purpose/approval controls detect out-of-scope use. |
| **POL-12** | Two small-group exports can be joined to infer individuals. | Review thresholds/filters and re-identification risk. |
| **POL-13** | Temporary access exception expires. | Access revoked, temp copies disposed per rule with evidence. |
| **POL-14** | Backup restored after deletion request. | Workflow re-applies data decisions within appropriate scope. |

**Never use real personal data in tests when mock/synthetic data suffices.** When real data is genuinely needed for testing, assess purpose and dedicated safeguards separately.

## 31. Monitoring Policy Effectiveness

A governance dashboard should surface **gaps between labels, purposes, and behavior**. Never treat “100% of datasets labeled” as sufficient.

| Metric | Governance Question | Warning |
|---|---|---|
| % of datasets with clear Owner, purpose, and source. | Can accountability and necessity be traced? | Auto-tagging does not prove content accuracy. |
| % of new fields passing review. | Are schema/event changes missed? | Review ticket counts do not replace test results. |
| Count of payloads exceeding allowlists. | Are APIs/SDKs/exports over-transmitting? | One critical leak can outweigh many minor bugs. |
| Cross-tenant and record-permission defects. | Is data disclosed to wrong recipients? | Zero defects found may mean missing tests. |
| Datasets lacking retention or with expired policies. | Is indefinite storage occurring? | Never assign one generic period per label tier. |
| Recipients/vendors lacking purpose verification. | Where does data go and who uses it? | Signed contracts do not prove correct payloads. |
| Unassessed new AI activities. | Are there unreviewed inferences or new purposes? | Do not count models alone. |
| Downstream pending DSAR outcomes. | Can data be rectified/deleted reliably and answered truthfully? | Ticket closed does not mean all copies handled. |
| Overdue exceptions. | Are temp permissions and copies persisting indefinitely? | Assess harm, not just counts. |
| Notice–system mismatches. | Are individuals accurately informed of real processing? | A technical change can invalidate old wording. |

### Periodic Risk-Sampled Reviews

Instead of merely ticking every checkbox, pick a dataset with **extensive downstream fan-out or B2B/AI sharing**, and trace from source to export, retention, vendors, and rights requests. Record **execution evidence**, Owners, and remediation; prioritize by harm to individuals, not just ease of fixing.

## 32. Case Study: Classifying LearnHub Reporting

**Hypothetical context:** LearnHub serves B2C individual accounts and B2B training programs. Enterprise client A requests a report of “all employee learning activity to optimize HR.” Product already has a dataset containing learner ID, email, courses, status, quiz scores, login timestamps, support tickets, and AI dropout risk scores.

### 32.1. Separating Purposes and Data

| Category | Potentially Related Purpose | Initial Decision |
|---|---|---|
| Completion status of corporate-assigned courses. | Program reporting within authorized scope. | Consider providing under verified conditions and data contract. |
| Self-purchased B2C courses. | Personal service delivery. | Do not include in enterprise report automatically. |
| Per-question quiz scores. | Learning assessment for specific purpose. | Not needed by default for completion reporting. |
| Detailed login history. | Security/telemetry for separate purpose. | Do not reuse automatically for productivity scoring. |
| Support tickets. | Resolving personal issues. | Do not export automatically to program admins. |
| AI dropout risk score. | Support/prompts if validly deployed. | Assess impact, bias, recipients, and basis separately. |

### 32.2. Multi-Dimensional Classification

The source dataset holds **personal data**, some fields carry high impact, and multiple **purposes/recipients** exist. Thus, **do not export the raw dataset**, slap `CONFIDENTIAL` on it, and send it to Admin A. Redesign the report for the **permitted purpose**, tenant, program, columns, retention, and rights.

### 32.3. Target Handling Policy

- Endpoint returns only **learners belonging to authorized Program A**; backend never trusts client-supplied `tenant_id`.
- Include only fields assessed as necessary, e.g., program-scoped learner ID and completion status.
- Exclude B2C courses, tickets, security logs, and AI scores from default exports.
- If file downloads exist, enforce secure channels, recipient limits, and reasonable copy controls.
- Define retention for reports, export jobs, BI, and recipient contracts.
- Explain to learners what data is reported in corporate contexts and associated rights.
- If the enterprise wants productivity evaluation, that may constitute a **distinct purpose** requiring separate assessment; do not expand simply because data exists.

### 32.4. Execution Path

~~~mermaid
flowchart TD
    A["Source dataset: multiple fields and purposes"] --> B["Policy: purpose + tenant + field classification"]
    B --> C{"Valid permission and reporting purpose?"}
    C -->|"No"| D["Do not export; review new need"]
    C -->|"Yes"| E["Filter records by granted program"]
    E --> F["Allowlist required columns"]
    F --> G["Controlled B2B report"]
    G --> H["Secure export and copy tracking"]
    H --> I["Retention, DSAR, and reconciliation"]
~~~

### 32.5. Verification

Test with a sample account holding personal courses and courses from two enterprises; test API and CSV, tamper with IDs in requests, inspect vendor payloads, delete/restrict within substantiated scope, and check learner notices. If the dashboard is right yet CSV exports leak B2C data, **handling rules still fail**.

### 32.6. Deciding When Information Is Incomplete

Suppose the team has not yet confirmed whether Company A is entitled to detailed individual scores or lacks a retention rule for export files. **Do not approve a “temporary” release simply because labels exist**. PM and Data Owner must narrow scope, Privacy/Legal assess conditions, Engineering update contracts and tests, and release authority follow organizational governance.

## 33. Common Misconceptions

1. **“CONFIDENTIAL means we have a legal basis to collect.”** Security labels do not create lawful processing conditions.
2. **“No full name means anonymous.”** IDs, cookies, IPs, histories, and field combinations can re-identify.
3. **“A PUBLIC file can be used by anyone in any way.”** Publicly available personal data still carries processing bounds and obligations.
4. **“Encrypted data needs no purpose review.”** Security does not replace usage controls.
5. **“One table needs only one label.”** Different fields and combined data create new risks.
6. **“Technical data is outside privacy.”** Logs, events, and telemetry can tie to individuals.
7. **“Once classified, never changes.”** Joins, AI, vendors, and purpose shifts trigger review.
8. **“Warehouse access means permission to analyze for any goal.”** Technical access does not authorize unlimited reuse.
9. **“Paying B2B customers can view all data.”** Must stay bounded by program, tenant, purpose, and rights.
10. **“Hiding a column in the UI is enough.”** APIs, CSVs, caches, and logs may still transmit it.
11. **“Vendor signed a contract so we’re done.”** Must inspect payloads, roles, recipients, retention, and actual processing.
12. **“RESTRICTED requires no response to access requests.”** Labels do not waive valid rights obligations.
13. **“Retention depends only on security tier.”** Purpose, law, and exceptions govern retention.
14. **“Deleting the primary DB deletes everywhere.”** Copies, warehouses, vendors, backups, and derived sets remain.
15. **“Any manager can approve any exception.”** Legal conditions cannot be waived internally.
16. **“Classifier found no sensitive keywords so it’s safe.”** Contextual content, inferences, and data combinations still carry risk.
17. **“AI scores are just numbers so not sensitive.”** Outcomes can affect an individual’s reputation/opportunities.
18. **“Having a YAML file is proof.”** Metadata must match API/event/export/job behavior.
19. **“Small-group aggregates are anonymous.”** Combined filters can expose individuals.
20. **“Adding a policy only slows engineering down.”** Clear rules prevent costly redesigns and align teams consistently.

## 34. Exercises With Solutions

### Exercise 1 — Nameless Columns

**Scenario:** `learner_ref`, course ID, and scores sit in a table without email/name. An analyst wants to publish the table as non-personal.

**Hint:** Check linkability via mapping tables, persistent IDs, and external data. It may still be indirect personal data. Classify by **context and recipients**, not merely missing name columns.

### Exercise 2 — Security Label and New Purpose

**Scenario:** Security logs are CONFIDENTIAL. HR wants to read them to evaluate working hours.

**Hint:** Labels do not determine purpose suitability. This may be a new use requiring review of basis, proportionality, employment relationship, transparency, recipients, and harm. Do not grant access simply because HR holds internal accounts.

### Exercise 3 — Vendor Sending Reminder Emails

**Scenario:** A vendor only needs to send emails, yet the API sends full profiles including phone numbers, exam scores, and tickets.

**Hint:** Design a purpose-scoped payload allowlist. Assess vendor role, sharing terms, transit security, retention, and rights. Contract signatures do not justify excess fields.

### Exercise 4 — Combining Two Datasets

**Scenario:** A dashboard aggregates in groups of 3 and includes class/session filters allowing individual scores to be inferred.

**Hint:** Re-identification risks can emerge even when initial tables look low-detail. Review thresholds, filters, recipients, publication, and evidence of proper aggregation.

### Exercise 5 — Self-Downgrading Labels

**Scenario:** A dev team changes `classification: RESTRICTED` to `INTERNAL` so an export path skips approval.

**Hint:** This is control evasion. Re-evaluate based on content, linkability, harm, purpose, recipients, and authorized governance; never downgrade labels merely to widen access.

### Exercise 6 — Retention by Label Tier

**Scenario:** A PM proposes keeping all CONFIDENTIAL data for 3 years for easy configuration.

**Hint:** One blanket period may mismatch individual purposes/obligations. Build a retention schedule by data category, trigger, law, and exceptions, including systems/copies.

### Exercise 7 — Learner Requests Deletion

**Scenario:** Data was deleted in the Learning DB, yet inferred scores remain in BI and a vendor has not responded.

**Hint:** Trace handling rules end to end, assess rights scope and exceptions, reconcile downstream; never claim completion while items remain pending. Labels do not replace workflows.

### Exercise 8 — AI Scores and Employers

**Scenario:** Dropout risk scores were initially used to prompt learners; an enterprise client asks to use the scores for disciplinary tracking.

**Hint:** New purpose/recipient/consequence; assess basis, necessity, harm, model, transparency, rights, and PIA/DPIA where appropriate. Never inherit approval just because the field stays CONFIDENTIAL.

### Exercise 9 — Identity Verification

**Scenario:** A system demands photo ID from users asking general questions on how to withdraw consent.

**Hint:** Indicates excessive collection and verification. General guidance can be given without deep ID verification; for sensitive actions, check risk proportionality and legal conditions.

### Exercise 10 — Auto-Classification Error

**Scenario:** An auto-classifier misses personal info in free-text notes, tags it PUBLIC, and syncs it to a public help page.

**Hint:** Never rely on auto-classification as a final legal decision. Control content, review uncertain items, separate internal docs/environments, and test publishing flows.

## 35. Checklist for Implementing Classification and Handling Rules

- [ ] Clear **internal label taxonomy** established and distinguished from statutory personal/sensitive data definitions?
- [ ] Classification applied at **field, dataset, document, copy, and derived-data** levels where needed?
- [ ] Examined **direct, indirect, pseudonymized, linked, aggregated, and re-identification** aspects?
- [ ] Every dataset has an identified **Owner, source, purpose, subject groups, and recipients**?
- [ ] Collected fields and events have **necessity justification**, never kept “just in case”?
- [ ] New purposes, AI, or new recipients have **separate review**, never auto-inheriting old labels?
- [ ] Assessed relevant **legal bases/conditions**, rather than treating classification as a processing license?
- [ ] **Privacy by Default** rules and restrictions on optional activities enforced where required by law?
- [ ] **Record-, tenant-, program-, and duty-level authorization** enforced server-side?
- [ ] APIs, events, logs, exports, and vendors have **field allowlists** and live payload tests?
- [ ] Exports and unstructured documents enforce **content, recipient, channel, and retention controls**?
- [ ] **Inferred data, embeddings, AI outputs, and training sets** tracked in inventory?
- [ ] Vendors have appropriate contracts/terms, with **purpose, data, subprocessors, and deletion paths** assessed?
- [ ] Retention defined by **purpose, obligations, and triggers**, not merely security labels?
- [ ] Copies across **DB/BI/cache/search/export/vendor/backup** have Owners and reconciliation on handling?
- [ ] Individual rights designed with **intake, verification, discovery, rectification/deletion/reconciliation** per applicable conditions?
- [ ] Processes exist for **conflicts, legal holds, temporary exceptions, and permission revocation**?
- [ ] Defined **RACI, policy versions, change triggers, and audit evidence**?
- [ ] Tests cover **cross-tenant, field leakage, SDKs, AI, retention, policy exceptions, and restores**?
- [ ] Metrics measure **actual effectiveness and harm to individuals**, not just % of datasets tagged?
- [ ] No activities released lacking **mandatory approvals, Owners, purposes, or needed safeguards**?
- [ ] Uncertain cases tagged **REVIEW_REQUIRED** and routed to owners rather than downplaying risk?

## 36. Takeaways

**Classification and handling rules** are not a color chart or file-naming scheme. They form the mechanism connecting **data nature and potential harms** to **assessed purposes, permitted recipients, safeguards, retention periods, and rights execution**. Internal labels help organizations apply controls consistently, yet never establish legal basis, erase individual rights, or replace contextual evaluation.

Use this chain of thought: **What data → linkable to whom → sensitive in what context → processed for what purpose → who receives it → which controls apply at each stage → how kept/deleted → what evidence proves the system does it right**. Whenever a change adds data, AI outputs, vendors, or purposes, **re-examine both labels and handling rules** instead of editing metadata alone.

**Final takeaway:** Policy governance matters only when Privacy by Design is enforced across APIs, data flows, authorization, notices, reports, vendors, and storage/deletion systems — delivering **the right data, for the right purpose, to the right person, at the right time, verifiably**.
