# Data Use Rules

> **Chapter:** Policy Governance  
> **Scope:** Establishing and operating rules for personal data use by purpose, data category, access permission, recipient, and lifecycle. This lesson connects policy governance with Privacy by Design, Privacy by Default, purpose limitation, minimization, transparency, consent and choice, data subject rights, retention, deletion, sharing, and privacy impact assessments.

## Learning Objectives

After this lesson, learners can:

1. Explain what **data use rules** are, distinguishing policies, standards, procedures, approval decisions, and technical controls.
2. Analyze a data use activity using the questions: **who**, **which data**, **which purpose**, **which conditions**, **where**, **how long**, **shared with whom**, and **what rights the data subject has**.
3. Classify usage as **permitted within approved scope**, **permitted only after meeting conditions**, **not permitted**, or **requires further review**, avoiding the simplistic formula “having DB read permission means permission to use.”
4. Design rules for directly collected data, inferred data, aggregated data, analytics, AI, vendors, sensitive data, children’s data, and data received from third parties.
5. Link rules to the processing register, purpose-to-field map, data catalog, sharing register, retention schedule, privacy notice, and consent/preference where applicable.
6. Establish RACI, exception review processes, purpose changes, policy versioning, verification, and violation handling.
7. Practice expressing policies in YAML, SQL, and illustrative Java/Spring Boot classes following the principle **deny-by-default for unapproved activities** without breaking independently grounded essential activities.
8. Propose tests and evidence demonstrating that rules are **enforced in the real system**, not just signed on paper.

## 1. Why Are Data Use Rules Needed?

A learning platform may collect email to send account info, store progress to help learners resume study, generate logs to protect the system, use analytics to measure content effectiveness, and partner with an email sender.

An engineer with database access can easily run:

```sql
SELECT *
FROM learner_profile
JOIN learning_progress USING (learner_id);
```

However, **technical ability to query does not equal permission to use data for any purpose**. Using progress data to support learners can be completely different from exporting study history to advertising firms or using it as input to train external models.

Data use rules answer questions that pure technical access control cannot solve:

- **For which purposes** may an authorized user use the data?
- Can a field collected for a transaction be reused for marketing?
- Is identifiable data needed for statistics when only counts are required?
- When may data be transferred to a partner, and how far may the partner reuse it?
- Do copies in logs, caches, backups, and analytics warehouses share the same rules or have separate restrictions?
- When a new request has no rule, who decides, who verifies, and who has authority to stop it?
- If a subject withdraws a choice or exercises a right, which activities must stop?

**Working Definition:** Data use rules are the set of conditions, limits, and accountabilities established by an organization to determine **how a piece of data may be collected, accessed, combined, analyzed, shared, retained, reused, and disposed of at end-of-lifecycle** within specific activities and contexts.

Rules may originate from laws, contracts, published commitments, internal decisions, or controls. **An internal policy does not create a legal basis for an activity** if the law requires different conditions.

### 1.1. Quick Comparison Examples

| Action | May Be Valid Use When… | Signs Requiring Block or Review |
| --- | --- | --- |
| Send lesson confirmation email | Email serves an assessed account/service, with right recipient and necessary data | Includes list of other learners or out-of-scope promotional content |
| Generate completion count report | Report meets an actual need and uses only needed fields | Exports email, address, and personal history when only totals are needed |
| Support agent opens profile | Valid assigned ticket and views only needed fields | Curiosity-driven lookup of celebrities, acquaintances, or unassigned records |
| Use study history to train AI | Appropriate purpose, basis, notice, rights, vendor, and risk assessment | Pulling all data simply because it exists in the warehouse |
| Send list to partner | Recipient, role, contract, purpose, fields, and conditions reviewed | Sharing with an unlisted party or uncontrolled secondary use |
| Keep logs for investigation | Appropriate fields and retention period, restricted access | Logging full requests containing IDs/tokens and keeping forever |

## 2. Distinguishing Policy, Standard, Procedure, and Control

A rule stating “Do not share unnecessary data” provides direction, yet does not tell an engineer **which fields** must not be shared.

| Governance Layer | Question | Example |
| --- | --- | --- |
| **Policy** | What does the organization commit to or prohibit? Who is accountable? | Process data only for specific purposes with approved basis and scope |
| **Standard** | What are the mandatory criteria or control benchmarks? | Every sharing activity requires purpose ID, recipient ID, field allowlist, retention ref |
| **Procedure** | Who does what step and when? | Vendor change request → Data Owner assesses → Privacy/Legal reviews → test → approve |
| **Control** | How do systems/users enforce it? | DTOs, object authorization, consent gate, time-bound access, retention job |
| **Record/Evidence** | How do we know the rule worked? | HTTP tests, assessment records, minimal event logs, partner deletion confirmation |

**Goal:** establish a traceable path **policy → standard → procedure → control → evidence**.

If an organization writes only policies without controls, compliance depends on human memory. If only code exists without policy decisions, engineers may inadvertently hardcode false assumptions about purpose, rights, or law.

### 2.1. Policy Is Not a Privacy Notice

A **privacy notice** explains processing activities and rights to data subjects per applicable requirements. A **data use policy** is usually an internal governance rule regarding who may do what. Both documents must align, yet serve different readers and functions.

For example, a policy may state “The ticket delivery vendor may only receive email and ticket data.” The notice informs registrants that email is used to deliver tickets and provides recipient details per regulations. Neither document substitutes for the other when obligations differ.

## 3. Eight Dimensions of a Data Use Decision

Before allowing an activity to read or transfer data, define:

| Dimension | Question | Metadata Example |
| --- | --- | --- |
| **Actor** | Which person, service, group, or vendor will use it? | `principal`, `service_id`, `recipient_id` |
| **Purpose** | What specific job is being performed? | `deliver_ticket`, not generic `business` |
| **Data** | Which fields or datasets? | `attendee_email`, `registration_ref` |
| **Operation** | Read, update, analyze, export, share, delete? | `read`, `send`, `aggregate` |
| **Conditions** | Which basis, choice, rights scope, or obligations? | `lawful_basis_review_ref`, `consent_scope` when needed |
| **Scope** | How many people, orders, tenants, time window? | One authorized registration, not all customers |
| **Recipient/Geography** | Where does data go, and may it be reused? | Approved ticket email provider, reviewed processing region |
| **Lifecycle** | How is data retained, rectified, deleted, and rights-handled? | `retention_policy_ref`, `rights_workflow_ref` |

Not every task needs an eight-column table inside every HTTP request. Decisions can live in a **policy catalog** and be referenced during checks. Still, a rule completely lacking purpose or recipient info is hard to justify.

### 3.1. Example of a Well-Specified Use Policy

> “Ticket Service may use the registrant’s email and registration reference to send tickets via the approved mail provider; limited to records for the relevant event, within the defined active window, with retention, notice, and subject rights per verified policy. Do not use the same data for promotional newsletters without meeting independent applicable conditions.”

This statement defines far clearer boundaries than “Event Team may access customer data.”

## 4. Decision Levels: Allowed, Conditional, Denied, Review

A practical policy can classify requests as follows:

| Decision | Meaning | System Behavior |
| --- | --- | --- |
| **ALLOWED** | Activity falls within approved scope and meets conditions at use time | May proceed after authz, field limits, and applicable controls |
| **CONDITIONAL** | Requires an additional practical step, e.g., valid consent or special approval | Do not execute before conditions are verified |
| **DENIED** | Activity is prohibited or exceeds defined limits | Block, log appropriate reason, provide new-request workflow |
| **REVIEW_REQUIRED** | Law, purpose, data, recipient, or conditions are unclear | Do not assume permission; route to authorized owner for review |

**Do not equate `REVIEW_REQUIRED` with a violation already having occurred.** It means there is insufficient basis to open a new flow. Likewise, `ALLOWED` does not bypass object-level authorization checks, record limits, or choice state at execution time.

### 4.1. Scoped Deny-by-Default

For **new unapproved optional purposes**, a safe default is **off**. However, do not use the same logic to shut down independently grounded essential activities—such as core service delivery or mandatory security mechanisms—when a marketing preference service fails.

Proper design **separates purposes and policy gates**:

- Transactional ticket delivery gate follows assessed transactional conditions.
- Newsletter gate follows newsletter basis/choice.
- Optional analytics gate follows its respective basis and conditions.
- Security/operations gate follows its own policy while still minimizing data.

## 5. Use Rules Start From Purpose, Not From the Database

A common mistake occurs when data collected for one purpose is later used by another team simply because “it is already in the warehouse.”

**Purpose limitation** requires processing activities to have specified and pre-assessed purposes, and further use to be evaluated against actually applicable conditions.

### 5.1. Purpose-to-Field Mapping

| Purpose ID | Fields Actually Needed | Operation | Consumer | Separate Considerations |
| --- | --- | --- | --- | --- |
| `deliver_ticket` | `email`, `ticket_ref`, `event_id` | Send ticket | Ticket Service, email provider | Recipient info, transaction, retention |
| `sms_reminder_optional` | `phone`, `event_time` | Send SMS | Reminder Service | Choice and scope, SMS provider |
| `newsletter_optional` | `email`, preference state | Send newsletter | Marketing Sender | Processing basis, evidence, and withdrawal if applicable |
| `event_counting` | `event_id`, `day`, count | Aggregate | Reporting | Is identifiable data needed? |
| `security_monitoring` | Necessary event metadata | Anomaly detection | Security Service | Minimize PII, access, and log retention |
| `student_progress` | `learner_id`, `lesson_id`, progress | Display progress | Learning Service | Properly scoped learner/instructor access |
| `public_leaderboard` | Minimal data only if approved | Publish | Frontend | Public impact, minors, choice, and risks |

**The same field may appear under multiple purposes**, but each purpose must have its own conditions and scope. An `email` lawfully collected to deliver a ticket does not automatically grant permission to use it for advertising.

### 5.2. Overly Broad Purposes Are a Policy Risk

Purposes like “optimize all operations,” “business development,” or “quality assurance” can be too broad to verify the necessity of individual fields.

Instead:

- “Deliver tickets after user registration.”
- “Count weekly lesson completions to adjust curriculum.”
- “Detect anomalous logins from approved security metadata.”
- “Send SMS reminders after the user enables the feature and meets applicable conditions.”

Specific purposes enable the Data Owner to decide **whether a field is needed**, the Privacy Owner to assess **rights and impact**, Engineering to implement **DTOs/allowlists**, and QA to test **actual flows**.

## 6. Collection Rules: Request Data Only When Needed

**Privacy by Default** directly shapes data use rules: new accounts, new forms, and first-time feature activations must not automatically collect more than needed for the current purpose.

### 6.1. Classifying Fields at Collection Points

| Field Type | Example | Rule |
| --- | --- | --- |
| **Required for chosen function** | Email for e-ticket delivery where email is needed | Collect when processing conditions and notice align |
| **Needed only when a feature arises** | Phone when enabling SMS reminders | Do not force upfront entry; request only at the moment of use |
| **Optional with separate purpose** | Event newsletter | Do not record consent automatically without valid action/conditions |
| **No clear need** | Continuous GPS for an e-ticket | Exclude from forms, SDKs, backends, and data stores |
| **Sector/statutory obligation** | Fields required under statutory procedures | Verify exact fields, restrict secondary use, and set retention |

**Not all data can be omitted**; however, data mandatory for one purpose must not be freely used for another.

### 6.2. Progressive Collection

For example, request a shipping address only when a user chooses a physical ticket. If they choose an e-ticket, do not store a home address “for convenience later.”

This mitigates privacy risk at the source, which is more effective than storing everything and building complex deletion workflows afterward.

## 7. Internal Use Rules: Read Permission Is Not Reuse Permission

An employee may have permission to open support tickets to resolve requests. That permission does not include using a customer’s phone number for personal purposes, exporting lists to another department, or training external AI models.

An internal policy should state:

1. Access data only with an **actual task assignment** and appropriate permission scope.
2. Do not extract/export/copy data to unapproved devices or services.
3. Use data only for assessed purposes and activities; new purposes require review.
4. Do not paste personal data into prompts, notebooks, analytics tools, or AI systems unless that flow has been assessed.
5. Do not send data to external parties simply because they are “in the same group” or “a close partner.”
6. Do not inspect profiles of acquaintances, celebrities, or colleagues out of curiosity.
7. High-sensitivity data requires stricter authorization, monitoring, and extra restrictions where needed.
8. Violations, misdirected sends, excess data, or overly broad permissions must be reported via designated channels.

### 7.1. Least Privilege and Purpose-Aware Authorization

Rules may require combining:

- **RBAC:** user/service roles.
- **ABAC:** tenant, department, order state, task assignment, data category conditions.
- **Object-level authorization:** permission on the specific profile/order.
- **Field-level control:** expose only fields required for the task.
- **Purpose restriction:** services/staff may perform only defined operations.
- **Time-bound access:** permissions expire when the task or session ends.

An account with `ROLE_SUPPORT` should still not automatically view every ticket. For sensitive records, access may need to be scoped to assigned tickets and logged with an access purpose.

**Key point:** authorization answers “who may view,” yet **does not prove a valid purpose or basis**. Hence, policy reviews and flow checks remain necessary.

## 8. Data Reuse Rules and New Purposes

One of the most critical decision points is **secondary use** — using data for a purpose different from the original one.

Examples:

- Ticket registration email → marketing other events.
- Learning progress → predicting dropout risk.
- Security logs → analyzing employee activity.
- Order data → training a chatbot.
- Support records → building a “likely-to-buy” customer list.
- Location used for store lookup → building travel history.

There is no universal rule that “existing data may always be reused” or “every secondary purpose requires re-collecting consent.” One must determine **applicable laws, basis, compatibility where relevant, subject rights, and processing conditions**.

### 8.1. Secondary Use Decision Table

| Question | Required Information |
| --- | --- |
| What is the specific new purpose? | Not merely “AI” or “analytics” |
| What were the original purpose and reasonable expectations? | Privacy notice, collection journey, actual processing scope |
| Which data is needed for the new purpose? | Field-level mapping and minimization options |
| Which basis/conditions apply? | Referenced Legal/Privacy review |
| Is further use compatible or permitted under law? | Analysis per legal framework and specific context |
| Are special data categories or vulnerable groups involved? | Additional conditions and associated risks |
| Are there new recipients or geographies? | Roles, data contracts, onward transfers |
| Do users need new notice or choices? | Notice/version, preferences, consent where needed |
| How are data retention and rights handled? | Separate storage, deletion, restriction, or objection |
| Is a PIA/DPIA or further assessment required? | Screening under applicable law/risk |

**If no conclusion exists yet**, keep the activity in `REVIEW_REQUIRED`; never assume a new purpose is covered by an old policy.

### 8.2. Publicly Available Information Is Not Automatically Usable for Everything

Data on social networks, websites, or public profiles can still be **personal data**. Bulk scraping, identity linking, profiling, and onward sharing can create significant risks.

Do not treat “already public” or “pseudonymized with a UUID” as grounds to skip assessing purpose, conditions, re-identification risk, and rights under applicable law.

## 9. Rules for Inferred Data, Scores, and AI

Personal data is not limited to what users directly enter. A model can generate:

- Churn likelihood scores.
- Health or financial interest segments.
- Academic outcome predictions.
- Preference clusters.
- Fraud suspicion indicators.
- Embeddings or vectors linkable to specific individuals.

**Inferred or transformed data can still be personal data.** Identifiability and linkability must be evaluated in context, not merely by checking whether email or phone appears in the schema.

### 9.1. Specific Rules for Training/Inference

| Activity | Governance Question | Safeguards Often Needed |
| --- | --- | --- |
| Internal model training | Is data permitted for this purpose? | Purpose review, minimization, provenance, retention, and rights |
| Sending prompts to external AI | Does prompt contain PII; may vendor reuse/train on it? | Vendor review, redaction, retention limits, processing region |
| Creating inference profiles | Could inferences significantly impact individuals? | Transparency, accuracy, bias checks, correction/review path |
| Automated decision-making | Does the decision have significant effects and under what legal conditions? | Human oversight where needed, legal review, PIA/DPIA |
| Sharing embeddings | Can information be linked or reconstructed? | Re-identification risk and access assessment |
| Using production data to test models | Can synthetic/mock data substitute? | Do not export production data into sandboxes freely |

**Never promise “anonymized” merely because the name column was dropped.** Persistent IDs, timestamps, interaction sequences, or vectors can still link back to real people.

### 9.2. Internal AI Policy Sample

> “Do not input personal data from production into model/AI tools, notebook environments, or new vendors without an approved processing activity, data minimization, and assessment of roles, retention, recipients, security, transparency, rights, and risks. Prefer mock or synthetic data whenever sufficient for the purpose.”

This sample is **internal guidance**; legal obligations and sector exceptions must be verified separately. Nor does it prohibit all AI work: the goal is **grounded and controllable decisions**.

## 10. Rules for Sharing With Recipients and Vendors

“Sharing” can mean sending files, calling APIs, granting access accounts, loading SDKs, syncing data, or allowing remote reads. All require assessing the actual processing flow.

### 10.1. Minimum Conditions to Examine

1. **Actual recipient** and appropriate legal role per processing activity.
2. **Purpose and basis** for sharing under applicable law.
3. **Field allowlist** and permitted record/subject scope.
4. **Timing/triggers** for sharing, avoiding unnecessary syncing.
5. **Onward use scope** and subprocessors (onward transfer).
6. **Storage/access geographies** and data transfer conditions where applicable.
7. **Retention, deletion/return**, rights handling, and incidents.
8. **Notice and choice** where obligations or conditions apply.
9. **Technical, security, and audit rights** sufficient for verification.
10. **Owner, review date**, and suspension mechanisms if conditions change.

Do not infer legal roles solely from the label “vendor” or “partner.” A party processing on instructions, a party deciding purposes independently, or joint decision-makers carry different obligations under applicable laws.

### 10.2. Distinguishing Sharing Disclosure From Sharing Permission

Writing “may share with third parties” in a privacy notice does not mean sending all data to every party. **Notices establish transparency**, whereas sharing activities require separate purposes, bases, limits, and conditions.

Adding an advertising partner to the system with a single config line `recipient=all_partners` is not governance.

### 10.3. SDK Sharing Can Happen Before Backend APIs

Browser/mobile SDKs sometimes transmit `device_id`, URLs, hashed emails, or behaviors to vendors as soon as a page loads. Therefore, **real network traffic** must be tested rather than only searching backend controllers.

If an activity requires consent or corresponding choice conditions, transmission must be blocked before a valid state exists. Showing a popup after the SDK has already fired does not undo prior transmission.

## 11. Special Access Rules: Break-Glass and Emergency Use

Some situations require emergency access to protect safety or restore service. Yet there must never be a permanent, unmonitored “emergency” account reading all data.

A **break-glass** process may include:

- Defined activation criteria and system/legal basis/conditions.
- Authorized activators, data scope, and shortest necessary duration.
- Strong authentication, reason, and incident ticket ID.
- Minimal yet accountable monitoring, alerting, and auditing.
- Automatic expiration or permission revocation.
- Independent post-event review and handling of improper access.
- Plan to maintain essential operations when normal permissions fall short.

**Break-glass is a governed operational exception, not a blanket legal exemption** to bypass purpose limitation or data subject rights.

## 12. Rules for Retention, Archiving, Backups, and Deletion

Use rules must include **when to stop using**. Governing only “who can read” without bounding data age causes risk to accumulate across copies.

| Location | Rules to Define | Control Examples |
| --- | --- | --- |
| Operational database | Which purposes still need records? What period or criteria? | Retention jobs, partitioning/disposition |
| Logs/tracing/APM | Necessary fields, viewers, retention limit? | Masking, structured logs, retention TTL |
| Caches and search | How do copies update upon rectification/deletion? | Cache invalidation, index updates |
| Queues/retry/DLQ | How long are PII payloads retained? | TTL, payload minimization, purge and dedupe |
| Warehouse/analytics | Is data identifiable, linkable, or inferred? | Projections, aggregation, access limits |
| Archive | Separate retention conditions or legal hold? | Narrow scope, reviews, access restrictions |
| Backups | How do lifecycle and restores affect rights? | Backup expiry, deletion replay after restore |
| Vendors/subprocessors | When may they retain, and how do they delete/return? | Contracts, confirmations, and verification |
| Devices/exports | Are there unmanaged copies outside the system? | DLP, download limits, retrieval/expiry where appropriate |

### 12.1. Do Not Invent Retention Periods

No single figure like “30 days for all logs” or “5 years for all transactions” holds across every context. Data Owners and Records/Legal must determine **purposes, obligations, and periods/criteria** before Engineering implements them accurately.

### 12.2. Legal Hold Is Not Indefinite Retention

Where valid evidence preservation obligations apply, isolate the relevant data/records, identify authorized decision-makers, and set review milestones. Holding a financial voucher does not automatically authorize retaining all advertising data for the same subject.

### 12.3. Restores Must Not Resurrect Stopped Processing

When restoring an old backup, deletion, restriction, or consent withdrawal states can roll back into the past. Design **replay or reconciliation** of prior decisions before reopening corresponding flows.

**Do not report “fully deleted” after deleting only the primary DB** if downstream systems or partners still hold unresolved obligations.

## 13. Use Rules Tied to Data Subject Rights

A data use policy must reflect how subjects exercise rights under applicable law, not only employee usage permissions.

| Right or Request | What Policy Must Support |
| --- | --- |
| Access/information | Know which systems and recipients hold data, deliver to the right person, protect others’ data |
| Rectification | Identify data owner, source of truth, ability to update copies, and restrict inaccurate use |
| Erasure/deletion | Purpose, retention, specific exceptions, vendors, queues, archives, and backups |
| Restriction of processing | Ability to halt in-scope operations rather than merely flagging in UI |
| Objection | Identify which activities and bases are subject to objection under law |
| Consent withdrawal | Cease future processing within scope relying on withdrawn consent |
| Data portability | Export within right scope and conditions rather than dumping all internal tables |
| Automated decisions | Transparency, explanation, or review mechanisms per applicable conditions |

**Do not encode obligations as a single boolean `allowAllRights=true` or `denyAllRights=true`.** Each right carries different conditions, limits, and exceptions by law, purpose, and data type.

### 13.1. When One Purpose Is Stopped

If a user withdraws newsletter consent, related tasks must check current state and stop sending even if queues were pre-populated. However, ticket delivery or statutory record retention may rely on independently assessed conditions: **do not automatically disable them simply because newsletter consent was withdrawn**.

Per-purpose rules prevent both over-processing and wrongly halting mandatory activities.

## 14. What Clauses Should a Data Use Policy Contain?

An internal **Data Use Policy** can be structured into:

| Section | Essential Content |
| --- | --- |
| Document purpose | Rationale, governance objectives, and accountable owner |
| Scope | Systems, employees, contractors, subsidiaries, data categories, and covered activities |
| Definitions | Personal data, processing activity, data owner, privacy owner, purpose, recipient, exception |
| Principles | Specific purpose, necessity, limitation, transparency, security, retention, rights |
| Permitted uses | Scope of approved use cases and corresponding conditions |
| Conditional uses | Sharing, analytics, sensitive data, AI, emergency access, new purposes |
| Prohibited uses | Curiosity access, out-of-scope data sales, unapproved PII exports, bypassing controls |
| Access & sharing | Owner, approval, IAM, vendor data, and onward transfers |
| Retention & deletion | Retention, legal hold, archives, vendors, backups/restores |
| Transparency & rights | Notices, choice where applicable, DSARs, request handling, and complaints |
| Controls & measurement | Technical gates, minimal logging, evidence, tests |
| Exceptions & escalation | Who may propose, approval authority, expiry, conditions, and review |
| Violations & remediation | Reporting channels, investigation, suspension, coordinated response |
| Policy lifecycle | Version, effective date, owner, review schedule, amendment notice |

**Do not copy this table verbatim into contracts or privacy notices.** Real documents must fit the organization, applicable laws, industry, scale, and technical workflows.

### 14.1. Distinguishing Three Types of Rules

**Mandatory:** “Serve user data via API only after authentication, resource-level authorization checks, and field scope enforcement.”

**Prohibited:** “Do not upload production personal data to unapproved AI tool accounts or shared drives.”

**Conditional:** “Granular data may be used for a new analysis once purpose, basis, necessity, retention, notice, rights, and risks have been reviewed per procedure.”

Rules must use phrasing precise enough to **test**. “Always use data responsibly” sounds positive but makes violations hard to detect if left standing alone.

## 15. Condensed Data Use Policy Sample

> **Teaching template – not an approved legal policy.**
>
> **Scope:** Applies to employees, services, and authorized parties processing data within organization-governed systems.
>
> **Rule 1 – Purpose:** Use data only for defined activities and purposes with appropriate processing conditions and authority.
>
> **Rule 2 – Minimization:** Collect, query, display, export, and transmit only the fields, records, and granularity actually needed.
>
> **Rule 3 – Access:** Permissions follow job duties, resources, and time limits; no curiosity access or personal gain.
>
> **Rule 4 – Secondary use:** Do not reuse data for an independent purpose without assessing conditions, transparency, rights, and impact.
>
> **Rule 5 – Recipients:** Do not share with new partners/SDKs/AI without an owner, data contract, assessment, and corresponding controls.
>
> **Rule 6 – Choice-based purposes:** For activities requiring consent or choice by law, do not process when state fails conditions; enforce withdrawal within scope.
>
> **Rule 7 – Retention & deletion:** Each dataset has appropriate retention/disposition; retention exceptions must be justified, bounded, and reviewed.
>
> **Rule 8 – Rights:** Subject requests are handled via proper channels, scope, and legal timelines; avoid blanket refusal when an exception covers only part.
>
> **Rule 9 – Evidence:** Critical controls must have owners, tests, and review schedules.
>
> **Rule 10 – Reporting:** Improper access, out-of-scope sharing, incidents, and unclear rules must be reported per procedure without concealing or expanding access.

In real deployments, each rule must link to **standards, procedures, legal/policy references, and owners**, alongside fair and accurate violation handling.

## 16. Architecture: Rules Must Flow From Registry to Runtime

```mermaid
flowchart TD
    BIZ[Business / Data Owner proposes purpose] --> REVIEW[Privacy & Legal assess conditions]
    REVIEW --> REGISTER[Processing & Purpose Register]
    REGISTER --> POLICY[Policy Catalog: field, actor, recipient, retention]
    POLICY --> PDP[Policy Decision Point]
    APP[Frontend / API / Worker] --> PEP[Policy Enforcement Point]
    PEP --> PDP
    PDP -->|Permit + constraints| MIN[DTO/Projection/Field Allowlist]
    PDP -->|Deny/Review| BLOCK[Block or route to review workflow]
    MIN --> DATA[(Data Store)]
    MIN --> VENDOR[Approved Recipient]
    PEP --> AUDIT[Minimal Decision Audit]
    DATA --> RET[Retention / Rights Workflow]
    REVIEW --> NOTICE[Privacy Notice / Choice Registry]
    NOTICE -.-> PDP
    AUDIT --> QA[Risk Review / QA / Evidence]
```

**Policy Decision Point (PDP)** evaluates rules for a request; **Policy Enforcement Point (PEP)** blocks/enforces the decision. An API may use a separate service, middleware, or in-service logic; a huge system is not mandatory. What matters is **never placing all controls solely in the frontend**, where clients can alter requests.

### 16.1. Four Limitations of a Policy Engine

1. A policy engine does not inherently know whether a purpose is **lawful** without proper decisions and input data.
2. `ALLOW` does not prove the caller is authorized for **a specific record** unless object-level authorization is checked.
3. Policy caches should not be held too long for sensitive operations, especially upon consent withdrawal or permission revocation.
4. A code exception cannot undo harm if data was already transmitted to an external party before rule evaluation.

## 17. Metadata: Expressing Policies in YAML

The example below is an **unapproved illustrative policy record** demonstrating how to separate purposes and controls. Field names do not belong to a specific framework standard.

```yaml
policy_id: data-use-event-ticket-v1
processing_activity_id: deliver_event_ticket
purpose_id: deliver_registered_ticket
status: DRAFT
accountable_processing_owner: event-product-owner
data_owner: event-registration-owner
privacy_owner: privacy-program-owner
technical_custodian: event-platform
data_subject_groups:
  - event_attendees
data_categories:
  - attendee_email
  - registration_reference
  - event_reference
permitted_operations:
  - read_for_ticket_delivery
  - send_ticket_email
permitted_actors:
  - ticket-service
permitted_recipients:
  - reviewed-ticket-email-provider
lawful_basis_review_ref: PENDING_LEGAL_CONFIRMATION
notice_ref: PENDING_PUBLISHED_NOTICE
consent_rule: evaluated-per-purpose
field_allowlist:
  - attendee_email
  - registration_reference
  - event_reference
record_scope: only_registered_event_and_authorized_subject
sharing_contract_ref: PENDING_VENDOR_REVIEW
retention_policy_ref: PENDING_RETENTION_APPROVAL
rights_workflow_ref: event-attendee-rights
risk_screening_ref: PENDING_SCREENING
effective_at: null
review_on:
  - purpose_changed
  - new_field
  - new_recipient
  - retention_changed
  - law_changed
```

**Meaning of `DRAFT`:** the policy is not yet valid to enable a new activity. `PENDING` values indicate steps to complete and must not be treated as results. In production, enforce editor/approver permissions, versioning, effective timestamps, and trusted sources.

### 17.1. Per-Purpose Rules Must Not Be Mixed Into One Global Flag

A record `data_use_allowed=true` does not specify **what may be done**. Data used for ticket delivery may be allowed under `deliver_ticket` yet disallowed for generating ads without corresponding conditions.

A sound schema specifies purpose, operations, actor, recipient, fields, scope, and conditional gates.

## 18. PostgreSQL: Schema for Policy and Activity Governance

Example schema for a registry, not a full build of an authorization system or legal evidence repository.

```sql
CREATE TABLE processing_activity (
    processing_activity_id TEXT PRIMARY KEY,
    purpose_id TEXT NOT NULL,
    business_owner TEXT NOT NULL,
    data_owner TEXT NOT NULL,
    privacy_owner TEXT NOT NULL,
    approval_state TEXT NOT NULL CHECK (
        approval_state IN ('DRAFT', 'UNDER_REVIEW',
                           'APPROVED', 'SUSPENDED', 'RETIRED')
    ),
    lawful_basis_review_ref TEXT,
    notice_ref TEXT,
    retention_policy_ref TEXT,
    approved_at TIMESTAMPTZ
);

CREATE TABLE data_use_rule (
    rule_id UUID PRIMARY KEY,
    processing_activity_id TEXT NOT NULL
        REFERENCES processing_activity(processing_activity_id),
    actor_id TEXT NOT NULL,
    operation_name TEXT NOT NULL,
    recipient_id TEXT,
    data_field TEXT NOT NULL,
    rule_state TEXT NOT NULL CHECK (
        rule_state IN ('PERMIT', 'DENY', 'REVIEW_REQUIRED')
    ),
    version_number INTEGER NOT NULL,
    effective_from TIMESTAMPTZ,
    effective_until TIMESTAMPTZ
);

CREATE TABLE data_use_decision_event (
    event_id UUID PRIMARY KEY,
    processing_activity_id TEXT NOT NULL,
    actor_reference TEXT NOT NULL,
    operation_name TEXT NOT NULL,
    rule_version INTEGER,
    outcome TEXT NOT NULL,
    recorded_at TIMESTAMPTZ NOT NULL
);
```

Additions needed in practice: indexes/unique constraints, version constraints, tenants, edit/approval permissions, change history, structured recipient/field data, audit retention, validity checks, and protection of reference values. **Audit metadata can still be personal data** if linkable to individuals, so do not retain it indefinitely.

### 18.1. Query to Find Activities Marked Approved With Missing Records

```sql
SELECT processing_activity_id, purpose_id,
       business_owner, data_owner, privacy_owner
FROM processing_activity
WHERE approval_state = 'APPROVED'
  AND (
      lawful_basis_review_ref IS NULL
      OR notice_ref IS NULL
      OR retention_policy_ref IS NULL
      OR approved_at IS NULL
  );
```

This query is a **metadata check** and does not itself conclude legal non-compliance. Different activities carry different disclosure obligations; a real registry must support **justified non-applicability** rather than forcing every case to have an identical notice type.

### 18.2. Query to Find Expired Rules Still Treated as Active

```sql
SELECT rule_id, processing_activity_id,
       actor_id, operation_name, effective_until
FROM data_use_rule
WHERE rule_state = 'PERMIT'
  AND effective_until IS NOT NULL
  AND effective_until <= CURRENT_TIMESTAMP;
```

When a policy expires, the system must **stop using the old rule to permit new actions**. Timestamps stored in a registry have no effect unless runtime actually checks them.

## 19. Java/Spring Boot: Policy Decision as a Contextual Gate

The examples below use Java 17 and Spring Boot to illustrate an **architectural slice**, not a standalone compilable production application. Repositories/adapters must be defined by the real system.

### 19.1. Decision and Request

```java
import java.util.Set;

public enum DataUseDecision {
    PERMIT, DENY, REVIEW_REQUIRED
}

public record DataUseRequest(
    String processingActivityId,
    String actorId,
    String operation,
    String recipientId,
    String resourceReference,
    Set<String> requestedFields
) {}

public record DataUseResult(
    DataUseDecision decision,
    Set<String> permittedFields,
    String policyVersion,
    String reasonCode
) {}
```

**Avoid putting full personal profiles into decision requests.** Usually only metadata, verified identity, resource reference, and requested fields are needed; references themselves may be personal data requiring protection.

### 19.2. Policy Service Permits Only When the Activity Is Still Approved

```java
import java.util.Set;
import org.springframework.stereotype.Service;

@Service
public class DataUsePolicyService {
    private final ApprovedPolicyRepository policies;
    private final AuthorizedResourceChecker resources;

    public DataUsePolicyService(
            ApprovedPolicyRepository policies,
            AuthorizedResourceChecker resources) {
        this.policies = policies;
        this.resources = resources;
    }

    public DataUseResult evaluate(DataUseRequest request) {
        var policy = policies.findCurrentlyApproved(
                request.processingActivityId())
            .orElse(null);

        if (policy == null) {
            return new DataUseResult(
                DataUseDecision.REVIEW_REQUIRED,
                Set.of(), "none", "NO_APPROVED_POLICY");
        }

        if (!policy.actorAllowed(request.actorId())
                || !policy.operationAllowed(request.operation())
                || !policy.recipientAllowed(request.recipientId())) {
            return new DataUseResult(
                DataUseDecision.DENY,
                Set.of(), policy.version(), "ACTOR_OPERATION_OR_RECIPIENT");
        }

        if (!resources.isAuthorized(
                request.actorId(), request.resourceReference(),
                request.operation())) {
            return new DataUseResult(
                DataUseDecision.DENY,
                Set.of(), policy.version(), "RESOURCE_NOT_AUTHORIZED");
        }

        if (!policy.allowedFields().containsAll(
                request.requestedFields())) {
            return new DataUseResult(
                DataUseDecision.DENY,
                Set.of(), policy.version(), "FIELD_OUT_OF_SCOPE");
        }

        return new DataUseResult(
            DataUseDecision.PERMIT,
            request.requestedFields(),
            policy.version(), "APPROVED_SCOPE");
    }
}
```

`ApprovedPolicyRepository`, `AuthorizedResourceChecker`, and `policy` are **hypothetical** interfaces/types. In production, add:

- `actorId` derived from trusted service identity or session, never trusted from client input.
- Policy approval per purpose, basis, role, data category, version, and effective dates.
- Checks for tenant, object, ownership, resource state, frequency, row limits, and time bounds.
- Checks for **valid consent/preference at processing time** if the activity depends on those conditions.
- Field restrictions at query/DTO/serializer layers, rather than concluding `PERMIT` and returning full entities.
- Avoiding caches or retries that reuse stale decisions after permission revocation.
- Treating `REVIEW_REQUIRED` as **not permitted**, allowing review routing without running automatically.
- Not treating the policy evaluation service as a legal authority: Legal/Privacy must supply proper assessments.

### 19.3. Endpoint-Level Enforcement

```java
import java.util.Set;
import java.util.UUID;
import org.springframework.web.bind.annotation.*;

@RestController
@RequestMapping("/api/me/registrations")
public class RegistrationController {
    private final RegistrationService service;
    private final DataUsePolicyService policyService;

    public RegistrationController(
            RegistrationService service,
            DataUsePolicyService policyService) {
        this.service = service;
        this.policyService = policyService;
    }

    @GetMapping("/{registrationId}/summary")
    public RegistrationSummaryResponse summary(
            @PathVariable UUID registrationId,
            @CurrentActor AuthenticatedActor actor) {
        var decision = policyService.evaluate(new DataUseRequest(
            "read_own_registration",
            actor.serviceOrUserId(),
            "READ",
            null,
            registrationId.toString(),
            Set.of("registrationId", "eventTitle", "status")
        ));

        if (decision.decision() != DataUseDecision.PERMIT) {
            throw new DataUseForbiddenException();
        }
        return service.readAuthorizedSummary(actor, registrationId);
    }
}
```

`@CurrentActor`, `AuthenticatedActor`, `DataUseForbiddenException`, `RegistrationService`, and `RegistrationSummaryResponse` are examples of **custom application components**.

**Key point:** the actual service must still filter records by user/tenant and return DTOs containing only approved fields. Never return someone else’s record simply because policy permits the general `READ` operation.

## 20. Consent and Preferences Are Not “One Boolean Used Everywhere”

Some activities rely on consent, while others rest on independent bases under applicable law. Use rules must distinguish them.

Examples:

- `deliver_ticket`: ticket delivery under assessed purpose and basis.
- `newsletter_optional`: newsletter activity under separate choice/basis conditions.
- `security_detection`: system protection within its own scope.
- `share_public_profile`: publishing info only when specific conditions are met.

### 20.1. Appropriate Default State

If an activity genuinely requires consent, `NOT_ASKED`, `PENDING`, `DENIED`, `WITHDRAWN`, or `INVALID` is not `GRANTED`.

**Critical mistake:**

```java
// Wrong for consent-based purposes: missing record treated as true.
boolean allowed = consentRecord == null || consentRecord.isGranted();
```

**More appropriate mindset:**

```java
// Slice only. Must verify scope/version/evidence
// and additional legal conditions, not just a boolean.
boolean allowed = consentRecord != null
        && consentRecord.isCurrentlyValidFor(purposeId, subjectId);
```

Do not use this example to force consent onto every processing activity; independently grounded activities must have separate policy gates. Recording that a user viewed a privacy notice does not prove they consented.

### 20.2. After Withdrawal

Marketing workers must check sufficiently fresh state before sending. A user withdrawing on the web while the email provider still holds an old list is an enforcement gap, not merely a UI bug.

Rules should define **stop timing, systems to synchronize, relevant recipients, and verification evidence**, per applicable rights and conditions.

## 21. Integrating Data Use Rules Into CI/CD and Data Contracts

Per-purpose and per-field rules can be tested automatically to catch unintended changes.

### 21.1. DTO Allowlist

```java
import java.util.UUID;

public record TicketDeliveryPayload(
    UUID registrationReference,
    String attendeeEmail,
    String eventTitle
) {}
```

The illustrative DTO prevents accidentally sending `phone`, `dateOfBirth`, `internalNotes`, or `riskScore` present on internal entities. Combine with **object-level authorization** and mapping from approved sources.

### 21.2. JUnit Payload Schema Test

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.util.HashSet;
import java.util.Set;
import java.util.UUID;
import org.junit.jupiter.api.Test;

class TicketDeliveryPayloadTest {
    @Test
    void exportsOnlyApprovedFields() throws Exception {
        var payload = new TicketDeliveryPayload(
            UUID.fromString("11111111-1111-4111-8111-111111111111"),
            "example@example.test",
            "Workshop A"
        );

        var mapper = new ObjectMapper();
        var root = mapper.readTree(
            mapper.writeValueAsString(payload));
        Set<String> fields = new HashSet<>();
        root.fieldNames().forEachRemaining(fields::add);

        assertEquals(
            Set.of("registrationReference", "attendeeEmail", "eventTitle"),
            fields);
    }
}
```

This test proves the **three-field structure**, not that those three fields are lawful, necessary, or authorized for the caller. Pair with policy reviews, integration tests, and unauthorized-caller requests.

### 21.3. Policy Decision Test

```java
// Test pseudocode: mocked repository and resource checker.
@Test
void unknownPurposeMustNotBePermitted() {
    DataUseResult result = service.evaluate(new DataUseRequest(
        "new_unapproved_advertising",
        "analytics-worker",
        "EXPORT",
        "new-ad-provider",
        "dataset-ref",
        Set.of("email", "deviceId")
    ));

    assertNotEquals(DataUseDecision.PERMIT, result.decision());
}
```

This is an **illustrative test pattern**; running it in practice requires initializing `service` with mock/fake repositories and resource checkers. Production tests also need to verify expired rules, vendor changes, missing conditions, withdrawn consent, multi-tenancy, bulk exports, SDKs, and replays.

### 21.4. Network and Log Observation Tests

An E2E scenario should verify:

1. Launching the app before any choice is made for an optional purpose.
2. Blocking/observing SDKs and outbound requests.
3. Enabling a valid choice and confirming only permitted data and recipients appear.
4. Withdrawing the choice and testing already-queued jobs.
5. Modifying a field/entity and checking that payloads do not automatically expand.
6. Attempting cross-account or cross-tenant access.
7. Checking logs, APM, DLQs, and caches to ensure payloads are not duplicated out of scope.
8. Checking deletion behavior and post-backup-restore state.

**Do not use real personal data unnecessarily in tests**; use synthetic data and mocked vendor endpoints.

## 22. Exception Management: Necessary, Yet Never Arbitrary

Data use rules may need operational exceptions or contextual decisions—such as temporary access to investigate an incident or adding data for a permitted purpose.

However, **an internal policy exception is not a legal exemption**. An organization cannot approve bypassing a legal processing basis or subject right via email when required by law.

### 22.1. Exception Review Workflow

```mermaid
flowchart TD
    REQ[Exception or new use request] --> SCOPE[Define actor, field, purpose, scope, and duration]
    SCOPE --> DO[Data Owner confirms need and less-data options]
    DO --> PRIV[Privacy/Legal assesses conditions, rights, risks]
    PRIV --> CAN{Can satisfy law and mitigate risk?}
    CAN -->|No| DENY[Deny or redesign]
    CAN -->|Conditional| CTRL[Lock limits, controls, owner, and evidence]
    CTRL --> APPROVE[Authorized authority decides]
    APPROVE --> TTL[Enforce within scope, time-bound, audited]
    TTL --> REVIEW[Review, revoke, update policy if needed]
```

### 22.2. Required Fields in an Exception Record

| Field | Why Needed? |
| --- | --- |
| Requester/processing owner | Who proposes and holds business accountability |
| New or special purpose | Not merely “urgent” |
| Data types and affected individuals | Define impact scope |
| Which rule needs an exception | Avoid vague requests |
| Verified basis and conditions | Never substitute internal docs for law |
| Minimization options tried | Prove necessity |
| Risk/PIA/DPIA review | Assess consequences for individuals |
| Decision authority | Authorized decider, avoiding self-approval |
| Start/end and revocation | Avoid indefinite exceptions |
| Evidence and review triggers | Verify real effectiveness |
| Response/notice where needed | Inform data subjects per obligations |

### 22.3. Do Not Let Exceptions Break Defaults

An emergency export case **must not turn into a permanent account able to export all data**. Grant permissions scoped by time, object, and scope; auto-revoke; audit after the event.

Avoid a global `policy_override=true` flag across services—such configs usually defeat governance.

## 23. Ownership, RACI, and Decision Authority

| Activity | Processing/Product Owner | Data Owner | Privacy Owner | Engineering/Custodian | Security | Legal/DPO per Role |
| --- | --- | --- | --- | --- | --- | --- |
| Propose new purpose | **A/R** business | C | C | C | C | C |
| Finalize needed data fields | C | **A** | C | **R** mapping | C | C |
| Verify privacy, notice, rights conditions | C | C | **A/R** process | R evidence | C | C specialist |
| Review legal basis | A business decision per delegation | C | R coordination | I | C | C per function & authority |
| Design policy registry/DTO/authz | C | C | C | **A/R** | C | I |
| Vendor/share review | **A** business | R data | R privacy | R implementation | C | C |
| Retention/disposition | C | **A** data need | C rights/privacy | **R** jobs | C | C obligations |
| DSAR record handling | I | **A** data domain | R coordination | **R** | C | C exceptions |
| Incident response | I | R data scoping | C privacy impact | R remediation | **A/R** technical response | C |
| Complex exceptions | A per approval delegation | R need | R/C controls | R execution | C | C legal conclusion |

RACI is a **learning template** and requires tailoring. **A** denotes internal accountability within task scope, not legal controller status. A DPO may have independence requirements to avoid conflicts of interest; do not give a DPO authority to decide purposes/means and then require them to oversee their own decisions if contrary to applicable law.

### 23.1. Who Decides When Teams Disagree?

For instance, Product wants to keep identifiable data long-term for deeper analytics, while Data Owner and Privacy Owner recommend aggregated metrics.

An accountable process:

1. Document the verified purpose and benefit.
2. Specify minimal data and alternative options.
3. Legal/Privacy checks processing conditions and rights.
4. Security/Engineering assesses controls.
5. Record risks to individuals and safeguards.
6. Escalate to proper authority if options remain within legal bounds.
7. Do not release before mandatory conditions are met.
8. Record the effective decision, conditions, and review triggers.

**Accepting residual risk is not a license to waive legal compliance.**

## 24. When Must Rules and Notices Be Updated?

Common triggers:

- Adding purposes, fields, or inferred data categories.
- Switching collection from UI forms to automated SDKs.
- Changing Data Owner, Privacy Owner, or processing owner.
- Changing recipients, subprocessors, or processing geographies.
- Opening search/export access or switching from private to public.
- Increasing retention or changing backup policies.
- Feeding data into AI or scoring models.
- Incidents, purpose drift discoveries, DSAR failures, or failed tests.
- Changes in verified laws, contracts, or obligations.
- System migrations, product retirements, or contract transfers.

A small code change can carry major privacy impact—for example, adding a field to a vendor DTO or an SDK on the signup page. Thus, policy reviews should tie into **change management/PR/release gates**, not only annual audits.

### 24.1. Versioning and Effective Dates

Rules should capture:

- `policy_id`, `version`, status `DRAFT/APPROVED/RETIRED`.
- Author, reviewers, and authorized approver.
- Effective timestamp and scope of applicability.
- References to purpose, data, roles, and recipients.
- Preserved content to explain historical decisions.
- Review triggers and expiration date if any.
- Migration/config plan so systems enforce **the right version**.

Do not delete policy history to “tidy up” when needed to explain why past processing occurred; yet history itself requires proper access control and retention.

## 25. Handling Violations and Incidents Differs From Normal Use Rules

An employee mis-sending a customer file, an SDK sending out-of-scope data, or a partner using data beyond contract may be a **policy violation**, **security incident**, **personal data breach**, or all at once.

Separate the steps:

1. **Contain/limit continuation:** shut off the flow, revoke permissions, or block endpoints per procedure.
2. **Preserve necessary evidence:** do not log extra sensitive data indiscriminately.
3. **Establish facts:** fields, timing, recipients, affected count, purposes, and storage locations.
4. **Assess consequences for individuals:** rights, risks, linkability, vulnerable groups.
5. **Determine obligations:** incident reporting/notification per applicable laws and context.
6. **Remediate and verify:** delete out-of-scope copies, fix permissions, adjust configs, test.
7. **Follow up outcomes:** subject rights, support, and further actions where needed.
8. **Update policy/controls:** prevent recurrence rather than merely retraining users.

**Routine sharing disclosures do not substitute for data breach notifications** where applicable laws require a separate process. Likewise, having a signed policy does not prove no incident occurred.

## 26. Integrated Example: Using Learning Progress for Analytics and Marketing

**Hypothetical context:** a learning platform holds `learner_id`, `lesson_id`, `progress`, `email`, and `session_events`. The core service needs to save progress so learners can resume. A new team wants to predict dropout risk and send automated marketing emails.

### 26.1. Decomposing Into Separate Activities

| Activity | Purpose | Data Potentially Needed | Initial Decision |
| --- | --- | --- | --- |
| `show_my_progress` | Display learner’s own progress | Learner ID, lesson, status | Within assessed service scope, check authz |
| `course_completion_report` | Count completions per course | Course, date, counts | Consider aggregation, do not export email automatically |
| `dropout_risk_prediction` | Predict dropout likelihood | Feature set requiring verification | `REVIEW_REQUIRED` for new purpose and risks |
| `marketing_email_trigger` | Market courses based on prediction | Email + choice/basis conditions | `REVIEW_REQUIRED`, do not reuse transactional data automatically |
| `share_learning_profile` | Share profile with partner | Need not proven | `DENY` or `REVIEW_REQUIRED` per policy and proposal |

**Do not lump everything under `learning_analytics`.** Aggregate analysis to improve content does not imply scoring individuals and sending ads.

### 26.2. Data Flow

```mermaid
flowchart TD
    LEARNER[Learner] --> UI[Learning Web/App]
    UI --> API[Learning API + PEP]
    API --> DB[(Progress DB)]
    API --> LOG[(Minimal Log + Trace)]
    DB --> REPORT[Aggregated Reporting]
    DB --> MODEL{New Prediction Purpose?}
    MODEL -->|Not reviewed| BLOCK[Block: REVIEW_REQUIRED]
    MODEL -->|Conditions met| PRED[Approved Model Pipeline]
    PRED --> MSG{Marketing Purpose Gate}
    MSG -->|Conditions unmet| STOP[Do not send]
    MSG -->|Conditions met| EMAIL[Approved Email Sender]
    DB --> RET[Retention / Rights Workflow]
    CATALOG[Purpose + Policy + Sharing Register] -.-> API
    CATALOG -.-> MODEL
    CATALOG -.-> MSG
    PRIVACY[Privacy/Legal + Data Owner Review] -.-> CATALOG
```

### 26.3. Risks to Examine

- **Purpose creep:** study data shifting to marketing beyond learner expectations.
- **Profiling:** risk scores may be inaccurate or impact learning opportunities.
- **Re-identification:** aggregated data in very small cohorts can expose individuals.
- **Vendor drift:** model or email providers using info for their own purposes.
- **Inaccurate data:** learners misclassified due to faulty logs.
- **Rights gap:** users unable to rectify, object, or withdraw choice within applicable scope.
- **Retention gap:** predictions stored longer than source data without a separate decision.

Only from this analysis can the team decide whether PIA/DPIA, new notices/choices under applicable law, technical changes, and data reduction options are needed.

## 27. Measuring Data Use Rule Effectiveness

Do not merely count read-receipt acknowledgments. Examine actual operations:

| Metric | Question | Limitation |
| --- | --- | --- |
| % of processing activities with owner/purpose | Is someone accountable for explaining the data? | Having a name does not prove valid purpose |
| % of fields mapped to purposes | Which fields lack a use rationale? | Mapping must match code and data |
| Open/overdue policy exceptions | Are temporary flows becoming permanent? | Must inspect risk, not just count |
| Outbound recipients matching sharing register | Does data go only to reviewed destinations? | SDKs/subprocessors may be missed |
| Excess fields caught via contract tests | Are DTOs/projections working? | Tests do not cover every path |
| % of rights requests fully processed | Can rights be traced and executed? | Queue ACK does not mean completion |
| Logs containing PII beyond policy | Are systems duplicating data? | Must test safely with synthetic data |
| % of retention jobs completed and verified | Does data stop being kept on time? | Job success does not prove every copy |
| Unresolved `REVIEW_REQUIRED` cases | Is governance bottlenecked or bypassed? | Do not classify automatically as violations |
| % policy version matching runtime | Do configs actually run the approved version? | Matching policy ID does not prove every condition holds |

Green metrics while the system **sends data to an unlisted SDK** are a governance quality warning, not a success.

## 28. Privacy by Design and PIA/DPIA for Use Rules

Data use rules belong in **product design**, not only at annual audits.

During a PIA/DPIA or equivalent impact assessment when required by law/risk, teams can ask:

1. Which purposes exist? Are two independent purposes merged under one label?
2. Is every data field truly necessary? Can less granular or aggregate data work?
3. Before the user configures anything, what are SDKs, APIs, sharing, and public defaults doing?
4. Are there new recipients, regions, subprocessors, or secondary uses?
5. What impacts do inferred data, profiling, or automated decisions carry?
6. Are vulnerable groups, children, or special data categories affected?
7. Do transparency and choices reflect **actual flows**?
8. How are access, rectification, deletion, restriction, objection, or withdrawal executed?
9. How will retention, backups, archives, and vendors be handled when the purpose ends?
10. Which controls have **evidence**, and which are merely planned?
11. What are residual risks to individuals and less-intrusive options?
12. Are there specific legal requirements mandating pre-processing review or approval?

**A PIA/DPIA is not a permission-granting form.** If an activity lacks a basis or mandatory condition, one cannot “accept risk” to proceed. Nor does an internal risk score determine statutory DPIA thresholds.

## 29. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| “Anyone with DB access can use the data” | Exceeds purpose and duties | Policy by purpose + actor + scope + field |
| “Everything falls under service improvement” | Cannot verify necessity | Split specific purposes and map fields |
| Writing only a PDF policy | No protection when code or SDKs change | Standards, workflows, runtime controls, tests |
| Using internal policy as a legal basis | Confuses document roles | Legal/Privacy review of actual conditions |
| Privacy notice authorizes all sharing | Transparency misused as a license | Evaluate separate purpose/basis/recipients |
| One global consent for the whole system | Cross-purpose use, broken withdrawal | Per-purpose/scope consent and separate bases |
| Returning JPA entities as vendor payloads | New fields leak when models change | DTOs/allowlists and exact-field tests |
| Pasting production data into personal AI tools | Creates unreviewed recipient/purpose | Synthetic data, vendor/AI review |
| Calling UUIDs or hashed emails anonymous | Linkage and re-identification risk | Realistic assessment and minimization |
| Collecting every field “just in case” | Raises risk without purpose | Progressive collection, drop unused fields |
| Logging request bodies by default for debugging | Duplicates PII in APM/logs | Minimal metadata, masking, and TTL |
| “Vendor signed an NDA so they can get everything” | Ignores roles, purposes, and field limits | Data contract + review + authz |
| Not knowing where SDKs send data | Off-register sharing, inaccurate notices | Network inspection, recipient inventory |
| Keeping data indefinitely by default | Unbounded retention | Schedule by purpose and obligations |
| Non-expiring break-glass exceptions | Shortcut becomes permanent broad access | TTL, approval, audit, revocation |
| Changing purpose while keeping old policy | Runtime allows out-of-scope use | Versioning, change triggers, review |
| Marking `APPROVED` from client requests | Bypasses workflow and authority | Trusted registry, approval authorization |
| Treating `REVIEW_REQUIRED` as `ALLOW` | Runs ungrounded activities | Fail closed for unapproved flows |
| Testing only UI toggles | Backends/queues/vendors keep processing | E2E/network/send-time tests |
| Closing DSAR right after job creation | Recipients/backups still hold data | Track and verify per system |
| Accepting risk to bypass the law | Mandatory obligations unmet | Stop/redesign/assess law |

## 30. Practice Exercises

### Exercise 1 — Ticket Email and Newsletter

**Context:** An app collects email to send e-tickets. Marketing wants to send newsletters automatically, arguing “we already have the email so we aren’t collecting anything new.”

**Task:** Write two purpose IDs, identify needed fields, conditions to review, and proper sender behavior when users opt out or withdraw consent if consent-based.

**Hint:** Do not merge transactional email with marketing email; verify state at send time and prevent stale queued messages.

### Exercise 2 — Support Agent Browsing Profiles Freely

**Context:** Staff with `ROLE_SUPPORT` can view any account and download lists via `/api/customers/export`, even without an assigned ticket.

**Task:** Write rules covering actor, purpose, resource, fields, record count, and duration. List three integration tests.

**Hint:** Enforce ticket assignment, tenant, object-level authorization, field filtering, and export limits; do not just hide the Export button.

### Exercise 3 — External Analytics SDK

**Context:** A new SDK sends `deviceId`, URL, hashed email, and usage events on splash-screen load before appropriate notice/choice.

**Task:** Classify as `ALLOW/CONDITIONAL/DENY/REVIEW_REQUIRED`; design the review flow and network tests.

**Hint:** Inventory payload/recipients, determine basis/conditions, linkability risk, and aggregate alternatives; block transmission until satisfied.

### Exercise 4 — Learning Data Used to Train AI

**Context:** The AI team wants to export all learner progress, scores, and emails to an external model, though the original task was only displaying progress.

**Task:** Build a decision matrix covering purpose, fields, actor, recipient, rights, retention, and PIA/DPIA screening. Propose at least two lower-data alternatives.

**Hint:** Avoid full profiles; consider aggregation, synthetic data, or local computation; assess minors/sensitive data and vendor roles.

### Exercise 5 — Abused Emergency Exception

**Context:** An employee was granted read access to sensitive records for a two-hour incident investigation. Six months later, the permission still works and is used for personal lookups.

**Task:** Design break-glass rules, TTL, evidence, and violation handling.

**Hint:** Scope, authority, rationale, auto-revocation, monitoring, independent review, and proper incident flow.

### Exercise 6 — Unclear Retention Periods

**Context:** Draft profiles, transaction data, analytics, and logs are kept indefinitely because no team confirmed retention.

**Task:** Create a responsibility table for Data Owner/Privacy/Records/Engineering, distinguish data with retention obligations, and propose disposal and restore mechanisms.

**Hint:** Do not invent day counts; verify obligations, minimize data, set retention per purpose, and test post-restore behavior.

### Exercise 7 — Sharing With a New Partner

**Context:** A shipping partner wants to add email, date of birth, and full order history to “improve experience,” whereas only address and contact channel for the assigned order are needed.

**Task:** Write a data contract, field allowlist, object authorization, and notice/basis/geography review steps.

**Hint:** A partner has no right to take everything just because an existing contract exists; separate the new purpose.

### Exercise 8 — Policy Cache Bug

**Context:** A user withdraws newsletter consent, yet the worker reads a 15-minute-old policy/consent cache and keeps sending emails.

**Task:** Design withdrawal event handling, send-time checks, idempotency, vendor reconciliation, and response status.

**Hint:** Separate approved purpose policies from individual preferences; never treat a stale cached permit as valid evidence.

### Exercise 9 — Purpose Changed Without an Owner

**Context:** Product adds location analytics, the former Data Owner left the company, and the policy register still shows `APPROVED` without any review of GPS data.

**Task:** Propose a governance review, owner update, purpose update, and triggers on schema/SDK changes; specify which activities must pause.

**Hint:** Do not assume old approval covers every field. Assign accountability, consult Legal/Privacy where appropriate, and test before release.

## 31. Pre-Approval Checklist for Data Use Activities

- [ ] Specific **processing activity and purpose** confirmed by the business owner.
- [ ] Laws and processing conditions reviewed per applicable country, timing, role, sector, and data type.
- [ ] Data Owner, Processing Owner, Privacy Owner/review lead, and Technical Custodian assigned.
- [ ] Every field has a specific purpose and necessity; options to reduce collection, precision, and frequency were reviewed.
- [ ] Directly collected, third-party received, inferred, and linkable data are distinguished.
- [ ] Actor, operation, resource/tenant, and activity scope are defined.
- [ ] Internal access follows task need; object- and field-level permissions are tested.
- [ ] No new purpose is opened solely because data already sits in the database.
- [ ] Analytics/AI, training, profiling, or automated decision activities have appropriate review.
- [ ] Special data and vulnerable groups received separate condition/risk assessments where needed.
- [ ] Recipients, subprocessors, processing locations, and onward transfers are inventoried and controlled.
- [ ] Data contract specifies field allowlist, purpose, authz, scope, retention, and reuse limits.
- [ ] Privacy notices and contextual disclosures reflect **actual processing flows** per applicable obligations.
- [ ] Consent/preferences (where required) have scope, evidence, withdrawal capability, and enforcement gates.
- [ ] Policy registry tracks version, effective date, approval, and review triggers.
- [ ] Runtime PEP does not treat `REVIEW_REQUIRED` or missing policy as `PERMIT`.
- [ ] Backend never returns internal entities; DTOs/projections include only assessed fields.
- [ ] Logs, traces, queues, caches, warehouses, archives, backups, and exports are treated as data locations.
- [ ] Retention has approved periods/criteria, owner, deletion workflow, and specific exceptions.
- [ ] Legal holds/exceptions have scope, authority, duration, and review dates.
- [ ] Workflows exist for access, rectification, deletion, preference withdrawal, and recipient requests.
- [ ] Privacy risk screening or PIA/DPIA completed when required by law/risk.
- [ ] Tests cover APIs, IAM, network/SDK, consent, sharing, retention, and restores.
- [ ] Audit metadata is sufficiently accountable without copying excessive personal data.
- [ ] Incident/violation workflow exists to block, assess, and remediate rule breaches.
- [ ] Release gate verifies **actual conditions**, not merely an `APPROVED` flag in a file.
- [ ] Named owner reviews when purposes, data, vendors, laws, or technology change.

## 32. Summary

1. **Data use rules bridge business purpose, individual rights, legal conditions, and technical behavior.** Holding data or having DB access does not confer permission to use it for every purpose.
2. **A clear rule carries context:** actor, purpose, fields, operation, resource, recipient, conditions, duration, and lifecycle.
3. **Policies need controls.** Standards, procedures, registries, DTOs, authz, purpose gates, consent checks, and retention jobs turn promises into testable behavior.
4. **Secondary use is never automatically valid.** Analytics, ads, and AI require evaluating purpose/basis, necessity, transparency, rights, and recipients.
5. **Per-purpose rules avoid two extremes:** over-processing when conditions are missing, and wrongly shutting down activities with independent obligations/bases.
6. **You cannot write a policy and forget it:** changing fields, SDKs, vendors, retention, subjects, technology, or laws can render rules obsolete.
7. **Good governance is accountable:** who decided, who enforced, who tested, where data actually went, and how individuals exercise their rights.

> **Closing Design Review Question:** “For *this data field*, who may use it, for *which specific purpose*, under what conditions and decisions, where may it be sent, how long is it kept, how do data subjects exercise their rights — and **what technical evidence** proves the system truly enforces those boundaries?”
