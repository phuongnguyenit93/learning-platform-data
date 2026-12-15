# Data Disclosure Differs from Data Access

**Chapter:** Data Sharing and Disclosure  
**Module:** SECURITY_DATA_PROTECTION_PRIVACY — protecting privacy across the entire personal data lifecycle, from purpose specification and collection minimization to transparent notice, data subject rights, Privacy by Design, sharing governance, retention, deletion, and privacy impact assessments.

An enterprise administrator at LearnHub has an account authorized to view progress on company-assigned courses. In a new release, the reporting endpoint accidentally returns **self-purchased** course history, support request notes, and a predicted "dropout risk" score. Logs do not show anyone clicking "Download," yet those fields were returned in the response to the administrator's browser. Is this **data access**, **data disclosure**, or both?

Another engineer needs to read security logs to investigate a login incident. They are granted temporary access and only read error codes within the ticket's scope. Someone claims "whenever anyone accesses data, data has been disclosed externally." That conclusion is also inaccurate.

**Data access** and **data disclosure** (revealing or providing data to a recipient) are closely related and can occur simultaneously, yet they represent **two distinct perspectives on a processing flow**:

- **Access** asks: **which actor can or did read, retrieve, modify, or use which data, through which permissions/channels, in what context?**
- **Disclosure** asks: **which data was revealed, transmitted, published, or made available to which recipient, for what purpose, and under what scope/conditions?**

Controlled internal access **does not automatically constitute third-party disclosure**. Conversely, when a server returns excess data to a recipient, **provision/disclosure may already have occurred even without a separate file download action**. Exact boundaries of these terms, what qualifies as a "recipient," and when legal obligations arise depend on **applicable law and the actual roles of the parties**.

> **Legal Notice:** Under many data protection regimes, *access*, *disclosure by transmission*, or *making data available* can all constitute forms of **processing personal data**, though specific definitions and legal consequences vary. "Disclosure" does not automatically mean a *violation*, *data breach*, *sale of data*, *cross-border transfer*, or *universal consent requirement*. This document is an educational and governance framework, not legal advice or a determination of controller/processor status under relevant law.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Define and distinguish **access entitlement**, **access event**, **disclosure**, **sharing**, **transmission**, **public publication**, **recipient**, and **data breach**.
2. Analyze cases involving **access only**, **access with disclosure**, **disclosure occurring without visible read logs**, and **unauthorized access/disclosure**.
3. Understand why **RBAC/least privilege/need-to-know** are necessary but **insufficient** to govern recipients, purposes, payloads, and copy lifecycles.
4. Establish rules for **internal, B2B/B2C, API, SDK, analytics, vendor, file export, email, AI, and inferred data** flows.
5. Distinguish a **data subject's right of access** from an employee's technical access permissions.
6. Build **data flow/recipient maps, purpose–data–recipient matrices, pre-disclosure controls, audits, and decision records**.
7. Identify **privacy harms** from out-of-context disclosure, even without an external attack or system breach.
8. Test UIs, APIs, downstream data, and copies; recognize when to escalate to **Privacy/Legal, Security, PIA/DPIA, or incident response**.

## 2. Data Access: Three Meanings to Separate

In operations, "access" is used for three distinct things:

| Usage | Meaning | Example | Evidence to Seek |
|---|---|---|---|
| **Access entitlement / capability** | A subject **has permission or ability** to access. | Support role has permission to read course status. | RBAC/ABAC policy, grants, validity, scope. |
| **Access attempt** | A request **is sent to** the system to access. | Agent calls profile API outside a ticket. | Request logs, allow/deny decisions, correlation. |
| **Actual access / retrieval** | Data **is retrieved, returned, or used**. | Endpoint returns enrollment status to support agent. | Responses, access events, queries, resource/field scope. |

You cannot conclude someone "read all data" solely from having **SELECT permission**. Conversely, UI click logs alone cannot prove data never entered a **response, cache, batch job, or export**.

### Access Is More Than Viewing with Eyes

Access can include API queries, database reads, cache retrievals, automated service processing, SDK reads, opening files, or retrieving data for computation. The recipient need not see a rendered table: **machines can also access and process personal data**.

### Access Rights Must Always Be Scoped

A permission like `learner.read` does not by itself resolve **which records, which fields, which tenant, which purpose, when, and who may receive results downstream**. These conditions must be verified when the system enforces permissions.

## 3. Data Disclosure: "To Whom Is Data Made Available?" Is the Core Question

In this lesson, **disclosure** is used practically: **an activity making information transmitted, revealed, published, or available to an identified recipient or group of recipients**, covering both intentional activities and certain unintended cases. Exact legal classifications follow applicable law.

Common forms include:

- **Structured transmission:** API sending profiles to a service/partner, B2B reports, webhooks.
- **UI delivery:** dashboard returning information to an authorized user.
- **Copy export:** CSV, PDF, emailed reports, downloaded files, or files pushed into another party's storage.
- **Publication:** profiles/columns exposed on a public page, bucket, or link.
- **Verbal or written disclosure:** Support sending screenshots or forwarding tickets with private content.
- **Making data available:** granting broad share permissions to a folder containing data; evaluate whether data was already disclosed under specific law/facts or merely exposed to access risk.
- **Unintended disclosure:** API returning excess fields, misdirected recipient, cross-tenant report, or logs sent to an unauthorized party.

**No "download" event is needed for disclosure to occur.** If a response contains inappropriate fields and is sent to a recipient's browser, a data-provision flow has already occurred. However, **unused access capability** and **whether the recipient actually viewed/collected it** are distinct events; avoid unverified inferences in assessments.

## 4. Direct Comparison: Access vs. Disclosure

| Dimension | Data Access | Data Disclosure |
|---|---|---|
| **Core question** | Who or which service can/did access the data? | Which data is provided/made available to which recipient? |
| **Focus** | Permissions and resource-access behavior. | Recipient boundaries, disclosed content, and provision purpose. |
| **Typical events** | SQL query, GET API, file read, opening ticket. | API response to client, sending email, CSV export, sharing link, vendor webhook. |
| **Not strictly required** | Does not require a **new or external** recipient. | Does not require a separate download or click-to-read action. |
| **Prominent controls** | Authentication, authorization, scope, JIT, least privilege. | Purpose/recipient review, field minimization, contracts, channels, transfers, retention. |
| **Typical evidence** | Access grants, decision logs, resource IDs, role expiry. | Data flows, recipient lists, payloads, delivery logs, share permissions, export inventory. |
| **Characteristic risks** | Wrong person reading, excessive privileges, insider abuse. | Wrong recipient sharing, out-of-purpose exposure, uncontrolled copies. |
| **Legal relationship** | Can be a processing activity requiring appropriate conditions. | Can be a processing activity carrying distinct recipient, notice, contract, or transfer duties. |

**Key point:** access and disclosure are **two complementary lenses**, not mutually exclusive sets. An employee reading learner data via an API can simultaneously represent making data available to an internal recipient under certain legal interpretations. In practice, describe **who learned what information, through which flow, and who controls it before and after** rather than arguing over a single label.

## 5. Four-Scenario Matrix to Avoid Confusion

| Scenario | Access | Disclosure | Analysis |
|---|---|---|---|
| Engineer is assigned a log-reading role but has run no queries. | **Entitlement exists**, actual access unconfirmed. | Insufficient evidence of a concrete data-provision flow. | Check if permission is necessary and assess exposure risk. |
| Support opens the right ticket and receives minimal course status. | **Controlled actual access**. | Data provided in an internal support flow; disclosure classification depends on context/law. | Control task, purpose, fields, and recipient. |
| B2B API returns out-of-scope AI scores to client. | **Retrieval/delivery occurred**, even if UI hides the score. | **Information placed in response to recipient**, risk of out-of-scope disclosure. | Inspect raw payload, client/cache, and consequences. |
| Personal data is placed on a public page, unknown who visited. | Specific reads unproven. | Data **made available to the public**; assess event/law. | Do not use "no download seen" to conclude harmlessness. |
| Data processed into valid aggregate results and shared within verified limits. | System accessed source to aggregate. | **Results** shared; data nature and duties depend on identifiability/context. | Check small groups, filters, and re-identification. |
| Learner views their own profile. | Actual access under permissions. | System provides data to the learner themselves; cannot be labeled "unauthorized disclosure" by default. | Verify identity and ensure others' data is not returned. |

**Do not treat the table as an immutable legal definition.** It helps analyze **access events, provided data, and recipients**, enabling consultation against applicable rules.

## 6. Disclosure Does Not Mean Data Breach

**Data disclosure** can be a legitimate service operation—such as sending notifications to the user themselves, providing info to a processor under valid instructions, or delivering training reports within defined scope.

A **personal data breach** in legal frameworks typically ties to a **security incident** leading to consequences such as unauthorized disclosure/access, loss, alteration, or destruction of data; exact definitions and reporting duties vary by law.

| Case | Could It Be Disclosure? | Necessarily a Breach? |
|---|---|---|
| System sends minimal study reminder email to the right person under valid conditions. | Content provision activity occurred. | **No**, if within scope with needed safeguards. |
| Enterprise report includes out-of-scope self-purchased B2C courses. | Potentially inappropriate disclosure. | Requires **evaluating the event and legal definitions**; do not auto-conclude or auto-exclude. |
| Account compromised to read profiles. | Likely unauthorized access or disclosure. | May trigger incident/breach workflows; examine evidence. |
| Authorized employee uses profiles for an unassessed HR purpose. | Likely improper use/disclosure. | Not every purpose misuse is a **security breach** by the same definition; may still be a privacy violation. |
| API exposes data on an unprotected public URL. | Likely unintended availability. | Handle as a risk event; assess accessibility, data, harm, and law. |

**Do not wait for final "breach" terminology determination before stopping an ongoing leak.** Coordinate Security/Privacy to contain the flow, preserve needed evidence, and assess response duties under law/process.

## 7. Disclosure Does Not Mean Selling Data, Consent, or Cross-Border Transfer

Three common misconceptions:

1. **"Disclosure = selling data": false.** Disclosure can occur when calling a vendor API, sharing internally, returning data to a subject, or reporting to a partner, with no sale involved.
2. **"All disclosure requires consent": no such universal rule exists.** The appropriate lawful basis/processing condition must be assessed per activity, law, and actual relationship; valid consent is only one mechanism in specific contexts.
3. **"Disclosure = cross-border data transfer": false.** Disclosure can happen within the same system or the same country; cross-border transfers carry distinct conditions when they occur.

One activity can **simultaneously** be disclosure, sharing with a recipient, and a cross-border transfer; or it can simply be providing data to a learner with no overseas processor. Assess the **actual flow**, rather than attaching preset conclusions from a term's name.

## 8. Who Is the Recipient? Distinguishing Users, Staff, and Organizations

To assess disclosure, determine **to whom data is made known/available** and their role in the activity.

| Potential Recipient | Example | What to Assess |
|---|---|---|
| **The data subject** | Learner downloads their account info. | Verification, rights scope, avoiding others' data. |
| **Internal staff/department** | Support reads ticket, Finance reads transaction. | Need-to-know, purpose, role, task, and field limits. |
| **B2B customer** | Enterprise admin views training progress. | Only authorized programs, recipients, and relevant data. |
| **Service vendor** | Email vendor sends reminders, cloud hosting stores data. | Role, contract, instructions, measures, subprocessors, retention. |
| **Independent business partner** | Entity provided a dataset for its own purpose. | Basis and sharing conditions, each party's status, recipients, notice. |
| **Competent authority** | Information request under statutory procedure. | Authority, basis, scope, safeguards, and evidence. |
| **General public/Internet users** | Public page/bucket/API exposing data. | Basis for publication, reuse and misuse risks. |
| **Automated system/AI tool** | Prompt or webhook sending data to an external service. | Vendor, inputs/outputs, training storage, onward recipients. |

**Employees of the same company** do not thereby hold rights to know everything. **A service within the same system** does not automatically gain rights to use data for new purposes. Organizational, infrastructure, and legal boundaries must be documented separately to prevent false assumptions.

## 9. Controller, Processor, Recipient, and "Third Party"

In legal frameworks containing these terms, they serve **distinct functions**:

- **Controller:** entity/organization determining purposes and means of processing per relevant legal definitions.
- **Processor:** processes data on behalf of the controller under appropriate conditions and instructions.
- **Recipient:** party to whom data is disclosed/provided; some laws include specific rules and exceptions in the definition.
- **Third party:** can be a distinct legal concept, **not synonymous with every recipient** or every processor.

An organization may play different roles across **different activities**. A B2B platform vendor might process progress on instructions in one activity, yet determine purposes for its own account processing in another. **Contract titles or the label "vendor" are insufficient to conclude.**

### Comparison Examples

| Flow | Questions to Ask | What Not to Assume |
|---|---|---|
| LearnHub → email vendor | Does the vendor use data only to send mail or for its own purposes? | "Vendor" is always a processor in all activities. |
| LearnHub → report to Enterprise A | What does the enterprise decide about data, scope, and learners? | "Paying customer" gets to receive all data. |
| LearnHub → external AI tool | Are prompts/outputs stored, trained on, or sent to subcontractors? | "AI API" only reads temporarily and deletes everything. |
| LearnHub → internal Security team | What tasks and permissions do the recipients hold? | All internal handoffs are valid because it's the same org. |

**When legal roles are undetermined, do not launch a sharing flow** based on guesses. Provide Privacy/Legal with facts on **purpose, decisions, recipients, sources, contracts, and data flows** for evaluation.

## 10. Internal Flows Also Involve Disclosure or Scope Misuse

A useful rule: **"same enterprise" does not guarantee "same task/purpose."**

Examples:
- Support passes tickets containing health info to Marketing to select ad segments.
- Security provides login logs to HR to rank productivity.
- Data team exports training datasets containing private support data to another ML team.
- Product posts screenshots with real emails and exam scores into a large discussion channel.

These scenarios can make information **known or available to a new group of recipients**, while creating a new data-use activity. Inspect by **flow and purpose**, not merely which unit owns the server.

### Controls Typically Needed

- Permissions scoped by task/ticket, role, and purpose.
- Restricting fields and records prior to sharing.
- Selecting collaboration channels with appropriate permissions.
- Preventing uncontrolled copying of production into test environments.
- Reviewing permissions when employees transfer departments.
- Appropriate data use agreements/internal rules and training.
- Auditing sufficient to identify actor, action, and recipient without storing unnecessary raw payloads.

**Post-sharing audits cannot replace pre-receipt access restrictions.**

## 11. B2B/B2C: Same Email, Different Permissions and Recipients

A learner may both self-purchase B2C courses and take courses assigned by Enterprise A. The enterprise may need program status reports, yet does not automatically receive **all personal learning activity**.

### Boundary Table

| Data | Potential Provision Need | What Not to Infer |
|---|---|---|
| Completion status of A-assigned courses. | Report to authorized program A admins when processing conditions fit. | Every admin sharing an email domain has access. |
| Self-purchased B2C course history. | Serves the learner themselves in a personal service relationship. | Admin A can view because the learner is an employee. |
| Private support ticket. | Resolve the assigned request. | Forward verbatim to training managers. |
| Account security logs. | Protect access and investigate per purpose. | Use to score employee productivity. |
| AI dropout prediction score. | Assist learner if activity is assessed. | Put into HR reports as an objective fact about competence. |
| Personal payment data. | Invoicing/refunds or learner rights. | Pass to enterprise even though transaction is unrelated. |

### Where Access Differs from Disclosure

- **Access control:** verifies role `B2B_PROGRAM_ADMIN`, Tenant A, Program P1, and records genuinely belonging to P1.
- **Disclosure control:** defines **columns provided** to Admin A, **reporting purpose**, API/CSV behavior, recipient limits, and copies/retention.
- **Legal/privacy review:** determines relationships and statutory processing conditions; neither technical control replaces this review.

**A UI hiding a field does not mean the field was not disclosed.** Inspect **API responses and exported files**.

## 12. Data Journey: Where Access and Disclosure Sit in a Flow

~~~mermaid
flowchart LR
    U["B2C/B2B Learner"] --> APP["Web/App"]
    APP --> AUTH["Identity + authorization"]
    APP --> LS["Learning Service"]
    LS --> DB["Progress DB"]
    LS --> EVENT["Approved event schema"]
    EVENT --> BI["Analytics / warehouse"]
    LS --> NOTI["Notification service"]
    NOTI --> VEN["Delivery vendor"]
    BI --> REP["B2B reporting API"]
    REP --> ADM["Authorized enterprise admin"]
    DB --> RIGHTS["Rights / retention workflow"]
    BI --> RIGHTS
    VEN --> RIGHTS
    REP --> RIGHTS
~~~

**Access points** might be the app reading progress, Data jobs reading events, Support querying the DB, or admins calling APIs. **Disclosure points** require distinct scrutiny whenever data **moves to a new recipient or is made available**: notification vendors, admin reports, CSV exports, analytics tools, and integrated services.

### Questions for Every Arrow

1. **What data** moves? Fields, records, identifiers, and inferences?
2. **What is the purpose** of the flow and relevant legal conditions?
3. **Who are the actor and recipient**? Is there a controller/processor relationship or independent recipient?
4. **What access scope** restricts the right person/tenant/program?
5. **What disclosure scope** restricts payloads, recipients, and forwarding?
6. **Are notices/choices** appropriate and deployed at the right time where needed?
7. **Where does data reside afterward**, who keeps it, for how long, and how are rights handled?
8. Are there new **copies/caches/logs/AI outputs** requiring assessment?
9. What happens if **misdirected**, and who is accountable for responding?

**Drawing data arrows without recording recipients/purposes is still insufficient for a disclosure review.** Conversely, a written sharing policy does not prove actual payloads.

## 13. An API Response Can Be Disclosure Even When the UI "Does Not Show It"

A common application flaw is the backend returning a **full entity** while the frontend picks only a few fields to display.

~~~json
{
  "program_learner_ref": "L-102",
  "assigned_course_ref": "SEC-PRIV-01",
  "completion_state": "IN_PROGRESS",
  "private_b2c_purchases": ["PERSONAL-COURSE-A"],
  "support_note": "Sample sensitive free-text",
  "dropout_risk_score": 0.81
}
~~~

In an enterprise reporting dashboard, the **first three fields** may serve an evaluated purpose; the last three **are not automatically appropriate**. If the JSON above is transmitted to the enterprise admin's client, data has been **provided via the response**. Rendering only `completion_state` in the UI cannot serve as evidence that no disclosure of the other fields occurred.

### Remediation Approach

- Enforce a server-side **response allowlist** per use case and recipient.
- Check row/tenant/program scope before querying/returning results.
- Separate DTOs/endpoints by purpose; avoid returning full profiles to every role.
- Test using **network inspectors, integration tests, and contract tests**, not just UI screenshots.
- Check caches, GraphQL queries, batch APIs, and CSV exports for repeated excess fields.
- When out-of-scope disclosure has already occurred, coordinate incident/privacy contacts to **assess and contain impact**, not merely patch the UI.

## 14. Unused Access Grants and Unclicked Share URLs

Distinguish two levels of evidence:

- **Capability/exposure:** a permission exists or a URL/file was made available to a group with potential access.
- **Confirmed retrieval:** evidence of a request, response, download, or specific content receipt.

### Three Cases

1. Permissions to a profile folder are mistakenly granted to a large group; logs show nobody opened it. The organization **must assess availability risk and exposure**, rather than claiming "no disclosure" simply because read logs are empty.
2. A signed URL containing personal data is emailed to the wrong address; the recipient has not clicked yet. **The link and access capability may already have been disclosed**; harm depends on usability, content, and evidence; revoke the link and escalate for assessment.
3. An API returned a body with excess fields to a client. Even if the client did not render them, there is **delivery evidence** at the response level, so it cannot be dismissed as merely "theoretical access."

**Avoid both extreme conclusions:** "no click means zero risk" and "anyone with access definitely read every record." Gather proportionate evidence and classify risk honestly.

## 15. Exports and Downloads Create a New Data Lifecycle

Dashboard access usually stays inside a system with sessions, authorization, and audits. **Exporting** puts data into files that can persist on devices, email, shared drives, or other vendors, even after roles are revoked.

| Step | Access Control to Check | Disclosure Control to Check |
|---|---|---|
| User opens dashboard. | Role, tenant, record, field. | Which data is provided on screen/response? |
| Clicks Export CSV. | Is there a separate **export permission**? | Are columns/rows minimized, and recipient/purpose right? |
| Background file generation. | What can the job/service account retrieve? | Do joins add extra fields, or is the file written to a broad bucket? |
| Issuing download URL. | Does the URL have proper scope, TTL, and authentication? | Does it make the file available to other parties? |
| File is forwarded. | App roles may no longer control the file. | New recipients, contracts, conditions, and harms? |
| Purpose ends. | Revoke link/file access where feasible. | Retention, copy deletion, rights handling, and evidence. |

**Role `report.read` should not automatically imply `report.export` or `report.share_external`.** Exports require policies per **action, recipient, and disclosed data**.

## 16. Service Vendors: Technical Access and Disclosure Must Be Governed Together

When LearnHub integrates email, hosting, analytics, or support services, vendors may **access** data via APIs/systems or **receive** data pushed to them. Technical permissions are only part of the picture; examine purpose, legal roles, and full lifecycle.

### Pre-Flow Questions

| Question Group | Example to Answer | Potential Evidence Needed |
|---|---|---|
| **Purpose** | Does the vendor send course reminders or perform its own customer analytics? | Feature docs, data flows, service scope. |
| **Data categories** | Are destination email, template, course needed; are grades/notes needed? | Field allowlist, request/response schemas. |
| **Party roles** | Does the vendor process on instructions or have its own purpose? | Privacy/Legal review and appropriate clauses. |
| **Technical permissions** | What can the API key/service account read/write? | Scopes/permissions and tests. |
| **Disclosure** | Which fields are actually sent/made available? | Minimized payload traces, integration tests. |
| **Sub-parties** | Do subprocessors or other services receive data? | Recipient chain list and notice/change mechanisms. |
| **Locations** | Where is it processed/stored, and are there transfers needing specific conditions? | Data location/transfer review per law. |
| **Retention/rights** | How long does the vendor keep data, and how does it handle erasure/rectification or termination? | Retention, DPA/contract, workflows, and verification. |
| **Incidents** | Who notifies, isolates, and supplies evidence upon misdelivery? | Incident/escalation contacts and contract terms. |

### Data Minimization for Notification Services

A hypothetical payload:

~~~json
{
  "delivery_template": "ASSIGNED_COURSE_REMINDER",
  "destination_ref": "VERIFIED_DESTINATION_REFERENCE",
  "course_display_label": "Data Protection",
  "due_date": "2026-12-15"
}
~~~

Do not automatically send `full_learner_profile`, `support_ticket_content`, `risk_score`, or full exam answers to a mail vendor. **Every provided field expands the disclosure scope requiring justification**.

### Do Not Stop at the Contract

An appropriate contract **does not guarantee an SDK or API is compliant**. An agreement may be signed for sending emails while a library sends IPs, device IDs, and out-of-schema events. **Inspect actual network traffic, SDK permissions, events, and retention**, especially after upgrades.

## 17. API Keys, SDKs, and Automated Access Can Expose Data

**Machine data access is still access.** An SDK or service account can silently receive and transmit personal information unseen by users.

### Three Scenarios

1. **Product analytics:** An SDK captures lesson-open times, device IDs, and click events, sending them to an external platform. There is client-side access, network transmission, and disclosure to configured recipients.
2. **AI API:** An employee pastes a ticket containing health info into an external tool's prompt. Data is provided to a new recipient regardless of whether it is labeled an "assistant."
3. **Internal reporting:** A warehouse service token can read many tables, yet a scheduled job computes aggregates and sends results to a dashboard. Assess **source access**, while checking whether **provided dashboard content** is re-identifiable.

### Required Controls

- **Dedicated service principals** per environment/function, least privilege.
- **Event and data allowlists**, separating distinct purposes.
- Review **when SDKs initialize** and processing conditions for optional activities where required.
- Never accept unverified client claims about tenant/role.
- Minimize data in logs, retry queues, dead-letter queues, and observability tools.
- Test **payloads before/after SDK updates**; establish vendor review triggers.
- Review data reuse, training/retention terms, and subject rights when AI is involved.
- If processing conditions are unmet, **do not enable the flow** just because the systems can connect.

## 18. Purpose and Basis: "Allowed to Read" Does Not Mean "Allowed to Disclose"

An organization may hold personal data **validly for Purpose A**, yet providing it to a recipient for **Purpose B** still requires separate assessment.

| Data | Initial Purpose | New Proposal | Questions to Verify |
|---|---|---|---|
| Email | Login/account recovery. | Transfer to ad partner. | Purpose, basis, recipient, transparency, choice, and applicable law? |
| B2B progress | Deliver training program. | Provide to HR managers for disciplinary scoring. | Impact, employment context, proportionality, new conditions? |
| Security logs | Incident detection. | Working-hours reporting. | Is there a new purpose and employee protection duties? |
| Support tickets | Resolve inquiries. | Train third-party AI model. | Unexpected/sensitive data, recipient role, basis, data reduction? |
| AI scores | Recommend study support. | Export to enterprise as competence evaluation. | Reliability, rights, consequences, automated decisions where relevant? |
| Transaction data | Billing/receipts. | Share with marketing mail provider. | Is the exact same data truly needed, plus basis and scope? |

### Two Common Logical Errors

**Error 1:** "The engineer has SELECT permission, so they can send data to the partner." — Technical permissions **do not create new processing purposes or lawful bases**.

**Error 2:** "Customers agreed to the Terms of Service, so every disclosure is valid." — Examine **subjects, disclosures, nature of consent when used, specific purposes, rights, and applicable law**; do not treat one checkbox as an unlimited license.

## 19. Transparency: What Must Users Know About Disclosure?

A transparent design must help individuals **understand which data is processed, purposes, recipient categories, and related rights** per statutory requirements and operational reality.

### Content to Verify

1. **Data:** relevant fields, categories, or inferred information.
2. **Purpose:** why provision to the recipient is necessary, and whether multiple purposes merit separation.
3. **Recipients:** types of organizations/departments/partners and details meeting legal standards.
4. **Lawful basis/processing conditions:** aligned with the activity and applicable law, not invented.
5. **Timing:** information appears beforehand or in context when required.
6. **Choice:** consent/opt-out/withdrawal mechanisms or other controls where appropriate.
7. **Retention and rights:** where data may reside, retention criteria, how to exercise rights.
8. **Changes:** if significant recipients or purposes are added, when notices/reviews must update.

### Layered Notices

Use concise summaries near collection or sharing points linking to detailed notices. For example, beside an enterprise reporting toggle:

> "Completion status for courses assigned by your enterprise may be visible to authorized program administrators. Courses you purchase yourself are excluded from this report."

This is an **illustrative UX statement**; the organization must ensure wording matches **applicable law, contracts, actual audience, and real payloads**. If the API still returns personal course history, this notice is **untrue**, regardless of how clearly written.

## 20. Consent and Disclosure: Do Not Use One Status for Everything

When an activity **genuinely relies on consent** under applicable law, systems must manage consent within specific scope, changes/withdrawals, and sync with processing points. Yet **not all disclosures rely on consent**, and consent must not be forced where inappropriate.

| Scenario | What to Determine | Error to Avoid |
|---|---|---|
| Receiving optional third-party newsletters. | Purpose, recipient, consent conditions where applicable. | Bundling with sign-up and pre-enabling all choices. |
| Sending essential service emails. | Lawful basis/conditions suited to service delivery. | Labeling all notices as marketing or assuming all activities need consent. |
| Withdrawing consent for optional analytics. | Which activities depend on that state, how to stop per law. | Turning off UI while SDK/queue keeps sending. |
| B2B program reporting. | Organizational relationship, basis, recipient scope, transparency. | Assuming paying enterprises or an employee checkbox grants full-history access. |
| Statutory disclosure request. | Authority, purpose, scope, and relevant rules. | Demanding consent for every request or disclosing unconditionally. |

**Status `CONSENT_GRANTED` does not replace authorization.** It does not let any employee or vendor read data out of scope. Conversely, permission `report.export` does not replace consent when an activity genuinely requires consent.

## 21. Data Subject Access Rights Differ from Technical "Data Access"

The phrase "data access" also appears in **a data subject's right to access their personal data** (*right of access*, in legal regimes providing it). This is an **individual's legal right**, not a `SELECT` permission in IAM.

| Context | What Does "Access" Mean? | Control/Output |
|---|---|---|
| **Employee role** | Which resources an employee/service may read or act upon. | RBAC/ABAC/ReBAC, sessions, tickets, field filtering. |
| **Enterprise admin** | B2B actor viewing information within valid scope. | Tenant/program/recipient-purpose controls. |
| **Learner using product** | Accessing their own account and progress. | Authentication, record ownership, safe API responses. |
| **Data subject rights request** | Individual requesting related information/copies under law. | Intake, verification, data discovery, exceptions, response, third-party protection. |

### A Rights Request Can Trigger Valid Disclosure

When LearnHub provides a data copy to the learner upon a verified request, this is a **data-provision activity**—entirely different from Support reading a profile to resolve a ticket. Protect **the exact recipient**, preventing impersonators or unauthorized viewers if download links are insecure.

**Do not deny a valid rights request merely because internal data is labeled RESTRICTED.** Apply statutory conditions/exceptions and use a secure delivery channel.

## 22. When Handling Erasure/Rectification, Downstream Recipients Still Matter

If data has been provided to other systems or recipients, rectifying/deleting at the source **does not automatically fix all copies**.

### Example

A learner spots an inaccurate course progress record and requests correction. LearnHub updates the Learning DB, yet a B2B report exported yesterday and a BI table still hold the old status. The learner can still suffer impact from **past disclosure or stale derived data**.

### Process to Evaluate

1. Verify the request and proportionate rights scope.
2. Identify **source data**, cause of inaccuracy, and records to update.
3. Identify relevant **recipients and copies**, not just who viewed the UI.
4. Assess duties to notify/update downstream based on law, relationships, and feasibility.
5. Execute rectification/erasure/restriction within approved scope; reconcile results.
6. For already-issued exports, determine **how to handle/notify recipients** per procedure.
7. Respond accurately regarding completion, partial status, or justified exceptions.
8. Store minimal evidence without creating unnecessary private-data copies.

**Never promise "deleted everywhere" when only the primary database was deleted.** Simultaneously, do not delete documents or records subject to valid retention obligations; evaluate each data category separately.

## 23. Disclosure and Retention: New Destinations Create New Lifecycles

Sharing data can create additional **retention schedules, copies, logs, caches, and coordination duties**.

| Where Data Goes | Lifecycle Risk | What Is Needed |
|---|---|---|
| Recipient browser/client. | Caches, extensions, downloads, screenshots. | Minimize payloads, render/return only needed data, cache policy. |
| Downloaded CSV files. | Saved on hard drives, emailed, loss of access control. | Limit fields/rows, retention terms, and copy-handling instructions. |
| BI warehouse. | Multiple analysts, identity joins, retention differing from source. | Dataset access, purpose, TTL/criteria, and lineage. |
| Email vendor. | Queue logs, send schedules, subcontractors. | Contracts, minimization, retention, rights, and incident processes. |
| Analytics SDK. | Capturing extra identifiers/events beyond core features. | Schema/purpose gating, network and copy inspection. |
| AI tools/models. | Saved prompts, derived outputs/embeddings, training use. | Vendor assessment, purpose, lineage, retention, and rights. |
| Shared drives. | Unintended inherited permissions, public links. | Roles/ACLs, access reviews, revocation, and copy deletion. |
| Backups. | Restoring erased data or restricted information. | Restore rules, retention, permissions, and policy-state checks. |

**Security metrics go beyond "encrypted."** Encrypted data at a vendor can still be processed/used for the wrong purpose or kept too long; govern both **processing rights** and **access rights**.

## 24. Cross-Border Data Transfers: Distinct Questions Upon Disclosure

A flow may send data to recipients or infrastructure in another country, yet **do not equate every remote access with a single legal conclusion about transfer**. Laws carry distinct definitions, mechanisms, and conditions.

### Fact Sheet to Supply to Privacy/Legal

- Receiving organization/party and role in each activity.
- Source, destination, storage locations, remote access or support locations.
- Data categories and subject groups, sensitivity, volume/frequency.
- Purpose, basis, contractual relationships, and onward recipients.
- Transmission channels, technical/organizational measures, rights, and retention.
- Subject rights, response capability, and incident handling.
- Relevant jurisdictions/legal regimes and planned changes.

**Never approve a transfer merely because the transport uses TLS.** TLS protects communications; it does not replace statutory transfer rules, contracts, recipients, or out-of-purpose restrictions.

## 25. Disclosure to Competent Authorities and Statutory Requesters

Requests for data may arrive from government agencies, courts, or competent bodies under legal procedures. Distinguish a **request** from the **conditions requiring or permitting provision**.

### Procedural Principles

1. Verify the request source and **legal authority** under applicable law.
2. Escalate to authorized **Legal/Privacy/Security** contacts for review.
3. Determine **purpose, data scope, timeframe, and affected accounts/persons**.
4. Assess whether to **limit fields, records, periods**, or seek clarification.
5. Use an **appropriate delivery channel**, restrict recipients, and preserve evidence.
6. Assess notice duties to subjects and confidentiality/statutory exceptions.
7. Check retention schedules for request records and copies of disclosed data.
8. Preserve required evidence; never alter or destroy data to evade a valid request.

**Do not assume every request bearing an "agency" label is valid**; nor automatically refuse a mandatory order simply because internal contracts bar disclosure. Decisions must come from authorized personnel following actual procedures.

## 26. Inferred Data and AI: Recipients Need to Understand Output Limits

AI generates scores, labels, or inferences attached to individuals. Data **not directly provided by users** can still be personal data and cause harm when disclosed to recipients.

### Case: `dropout_risk_score`

Initially, LearnHub used the inferred score to **suggest study-reminder support for learners**. Later, an enterprise customer wants to include the score in HR reports.

| Issue | Access Lens | Disclosure Lens |
|---|---|---|
| Viewers | Who has the role to read model output tables? | Are HR/managers authorized recipients for this purpose? |
| Data | What learner IDs and input features link to model output? | Need individual scores or only aggregate results/other options? |
| Purpose | Analysts reading to evaluate model quality? | Is HR reporting a new purpose/context with different consequences? |
| Reliability | Do users/analysts see version, confidence, and limitations? | Might recipients interpret the score as "this person lacks competence"? |
| Rights | How do learners fix source data or request review where applicable? | How are scores already sent to recipients updated/restricted if inaccurate? |
| Retention | How long does the model store keep outputs? | How do warehouses/HR exports retain and reuse them? |

**Correlation is not causation.** A model predicting dropout risk does not prove a learner's attitude, competence, or workplace performance. Before disclosing to recipients holding power over individuals, **review purpose, necessity, harms, usage limits, and PIA/DPIA where conditions apply**.

## 27. Aggregate Reports Still Require Inference Checks

Sometimes individual data need not be disclosed; **aggregate** reports can meet the goal and lower risk. However, not every table "without names" is genuinely anonymous.

### Example

Enterprise A has a **three-person** learning cohort. A dashboard lets admins filter by branch, department, and course, returning "2/3 incomplete." Combined with known assignment lists, an admin can deduce **the remaining individual**. Overlapping filters increase this risk.

### Review Rules

- Does aggregation have **sufficient group size**, without relying on one universal threshold for every context?
- Can multiple reports be combined to **re-identify** individuals?
- Does the recipient hold **external information** enabling individual deduction?
- Do filters create cohorts of just a few people?
- Can dimensions be reduced, precision coarsened, or periods merged while meeting the purpose?
- Does the recipient have rights to reuse/build new analyses?
- When data changes, does the dashboard allow a "difference attack" comparing two runs?

**Do not claim data is anonymous** simply by dropping the email column. Assess identifiability in light of the recipient's context, techniques, and purpose.

## 28. Pre-Deployment Disclosure Decision Matrix

A **disclosure review** focuses on different questions than a routine **access request**.

| Field | What to Record | Decision Question |
|---|---|---|
| `processing_activity` | Specific activity and purpose. | What purpose does disclosure serve; is there a new purpose? |
| `data_subjects` | Who is affected? | B2C, B2B, employees, children, or third parties? |
| `data_categories` | Fields, inferences, identifiability level. | Can data and granularity be reduced? |
| `source_and_lineage` | Where data originates and what transforms occurred? | Is downstream reuse aligned with conditions? |
| `recipient` | Who or which recipient category. | Roles of parties, access rights, independent purposes? |
| `legal_review` | Statutory bases/conditions and contracts. | Are notice, consent, agreements, or other mechanisms needed? |
| `access_scope` | Actor, role, tenant, records, fields/actions. | Are JIT, SoD, or separate export permissions needed? |
| `disclosure_method` | API, report, file, email, SDK, link. | Is there forwarding or broad-sharing risk? |
| `location_and_transfer` | Relevant processing/storage points. | Are there transfer conditions requiring evaluation? |
| `retention` | Periods/criteria, copies, deletion workflows. | Where does data persist post-disclosure? |
| `rights_and_correction` | Access/rectification/erasure/choice withdrawal where relevant. | Can downstream coordination occur? |
| `risk_and_mitigation` | Harm pathways and safeguards. | Is a PIA/DPIA or specialist review needed? |
| `verification` | Tests, evidence, owner, version. | Do actual payloads and recipients match documentation? |

### Approval Rule

An access grant may be approved for **an employee's task**; disclosure to a **new recipient or purpose** may require a **separate review**. Never use an unscoped `APPROVED=true` flag across all activities, tenants, vendors, and versions.

## 29. YAML Data Contract for a Disclosure Flow

The template below illustrates linking **purpose, data, recipients, access, and lifecycle**. This is a **DRAFT**, not an approved policy.

~~~yaml
flow_id: LEARNHUB_ASSIGNED_PROGRESS_TO_B2B_V1
service_name: SECURITY_DATA_PROTECTION_PRIVACY
governance_state: DRAFT_REQUIRES_REVIEW
source_service: learning_progress_service
purpose:
  id: ASSIGNED_TRAINING_REPORTING
  description: report_completion_for_authorized_enterprise_program
data_subjects:
  - learners_in_assigned_programs
data_categories:
  - program_learner_reference
  - assigned_course_reference
  - completion_state
excluded_from_this_flow:
  - personal_b2c_course_history
  - support_ticket_content
  - raw_login_events
  - payment_details
  - dropout_risk_score
access_control:
  actor_role: B2B_PROGRAM_ADMIN
  tenant_scope: server_verified_delegation
  program_scope: server_verified_program_membership
  record_check: required
  field_allowlist: required
recipient:
  category: authorized_enterprise_training_admin
  controller_processor_assessment: PENDING_CONTEXTUAL_REVIEW
  purpose_restriction: assigned_program_only
disclosure_channel:
  type: authenticated_reporting_api
  csv_export: separately_permissioned_and_reviewed
legal_privacy_review: PENDING_APPLICABLE_LAW_REVIEW
notice_review: PENDING
transfers_and_vendor_review: REVIEW_IF_APPLICABLE
retention:
  source_policy_ref: TO_BE_APPROVED
  export_policy_ref: TO_BE_APPROVED
rights_workflow_ref: PRIVACY_REQUESTS
audit:
  decision_and_scope: required
  raw_personal_payload_in_logs: prohibited_by_default
release_gate: BLOCK_UNTIL_REQUIRED_CONDITIONS_AND_TESTS_PASS
review_triggers:
  - add_data_field
  - new_recipient
  - new_purpose
  - new_ai_output
  - change_tenant_scope
  - change_export_policy
  - retention_change
~~~

### Reading the Template Properly

- **Access policy** allows task-assigned admins to retrieve exact records and fields.
- **Disclosure policy** defines the dataset provided to recipients, **purpose, and conditions**.
- **Privacy/Legal review** evaluates statutory conditions, not an optional comment to skip.
- `PENDING` / `TO_BE_APPROVED` / `BLOCK_UNTIL_REQUIRED_CONDITIONS_AND_TESTS_PASS` denote states **not ready for release**.
- The contract must be enforced across APIs, CSVs, batches, caches, and live routes; YAML **does not protect data** if code still returns full profiles.

## 30. Pseudocode: Disclosure Checks Do Not Stop at Roles

~~~text
function discloseTrainingProgress(actorContext, request):
    actor = verifyTrustedIdentity(actorContext)
    if actor is null:
        return safeDeny("AUTH_REQUIRED")

    grant = activeGrantFromAuthority(actor)
    if not grant.allows("report.read_completion"):
        return safeDeny("ACTION_NOT_ALLOWED")

    activity = approvedProcessingActivity("ASSIGNED_TRAINING_REPORTING")
    if activity is null:
        return safeReview("PROCESSING_NOT_APPROVED")

    recipient = trustedRecipientForActor(actor)
    if not activity.allowsRecipient(recipient):
        return safeDeny("RECIPIENT_NOT_ALLOWED")

    program = trustedProgramService.get(request.programRef)
    if program is null:
        return safeDeny("RESOURCE_UNAVAILABLE")

    if not authorizedForTenantAndProgram(actor, program):
        return safeDeny("RESOURCE_UNAVAILABLE")

    fields = approvedDisclosureFields(activity, recipient)
    records = queryAssignedProgramProgress(
        program=program,
        scope=actor.serverVerifiedScope,
        fields=fields
    )

    if request.action == "EXPORT":
        if not grant.allows("report.export_completion"):
            return safeDeny("EXPORT_NOT_AUTHORIZED")
        if not approvedExportChannelAndRetention(activity, recipient):
            return safeReview("EXPORT_CONDITIONS_MISSING")

    minimizedAudit(
        actorRef=actor.auditRef,
        activityRef=activity.id,
        recipientRef=recipient.id,
        resourceScope=program.ref,
        fieldSetRef=approvedFieldSetReference(fields),
        outcome="ALLOWED"
    )

    return safeResponse(records)
~~~

**Pseudocode is not production code or a legal decision engine.** Add error handling, transactions, per-record authorization, BOLA/IDOR prevention, policy caching, batch job handling, expirations, non-disclosure of out-of-scope record existence, injection prevention, purpose-bound auditing, and downstream testing. **Never trust client-declared recipient/purpose/tenant** without verifying against trusted authoritative sources.

## 31. Auditing Access vs. Auditing Disclosure: Two Evidence Lenses

**Access logs** show who or which service called a resource, with what authorization decision and result. **Disclosure evidence** must clarify which data was provided **to which recipient, through which channel, and under what scope**. Both types of evidence may sit in the same system, yet cannot fully substitute for each other.

| Evidence | Access Lens | Disclosure Lens | Privacy Note |
|---|---|---|---|
| Actor reference. | Who sent the request? | Which actor represents the recipient? | Do not log extra names/PII if reference IDs suffice. |
| Permission/policy version. | Which permission allowed or denied? | Which disclosure/sharing rule applied? | Do not record tokens/secrets. |
| Resource identifier/scope. | Which record, tenant, or program was accessed? | Which recipient/program records were emitted? | Use protected reference IDs. |
| Action. | Read, export, share, update? | Response, file, email, webhook, or public link? | Action name alone does not prove payload. |
| Field set/schema. | Which data was queried? | Which columns/fields were actually provided? | Store allowlist version instead of raw data. |
| Purpose/activity. | Which task requested access? | Which assessed purpose did disclosure serve? | IDs must link to real processing records. |
| Recipient/endpoint. | Target service or actor? | Who can receive and forward? | Limit exposing recipient details in logs. |
| Timestamp/correlation. | When was it accessed? | When was it sent/received/link issued? | Clear retention and log-view permissions. |
| Delivery state. | Was the request answered? | Delivery succeeded, vendor ACK, or link active? | ACK does not prove human reading. |
| Export reference. | Which file was created, by whom? | Where did copies go, how do they expire? | Never attach entire files to audits. |

### Evidence Must State Precision Honestly

- **"Permission granted"** does not prove a download occurred.
- **"HTTP 200 and body contains field X"** can prove the response carried field X, not that a human visually read it.
- **"Email provider accepted"** does not prove the recipient opened the message.
- **"Public link active"** proves an exposed/available state; who downloaded it is a separate question.
- **"Primary DB deletion succeeded"** does not prove exported files or vendors deleted copies.

Do not record **full personal payloads** just to prove disclosure when **schema/version, field-set reference, scope, correlation, record count, and bounded evidence** suffice. Even hashes can assist re-linkage in certain contexts, requiring access and retention controls.

## 32. When Suspecting Improper Disclosure: Responsible Response

A report that "Admin A saw B2C personal course data" should not be closed as a UI bug before verifying **payload and recipient**.

~~~mermaid
flowchart TD
    A["Out-of-scope data detected"] --> B["Contain flow, revoke access/links where appropriate"]
    B --> C["Preserve necessary logs, schemas, and evidence"]
    C --> D["Identify data, subjects, recipients, and timeframe"]
    D --> E["Separate capability, actual delivery, and confirmed retrieval"]
    E --> F["Privacy/Legal/Security assess obligations and harms"]
    F --> G["Fix API, roles, fields, recipients, and downstream"]
    G --> H["Reconcile copies, vendors, exports, and rights requests"]
    H --> I["Notify/respond under proper authority if required"]
    I --> J["Postmortem, regression tests, and re-verification"]
~~~

### Eight Questions

1. **What data** was provided: names, emails, self-purchased courses, tickets, AI scores, sensitive info?
2. **Who received or could receive it**: B2B admins, vendors, public links, internal staff?
3. **What evidence exists** of delivery, retrieval, download, or forwarding? With what certainty?
4. **How do approved purposes and recipients** differ from reality?
5. **What harms** could learners face: loss of autonomy, reputation, opportunities, safety?
6. **Which copies and downstream points** must be contained, updated, or handled?
7. **Who holds authority** to assess notification duties, complaints, evidence holds, and responses?
8. **Which controls** fix the root cause instead of merely hiding UI fields?

Do not delete evidence needed for investigation, nor copy private data into numerous chat channels "for illustration." Use permissioned incident channels with reasonable retention and minimal data. **Improper disclosure does not require a hacker**; it can stem from an invalid purpose, overly broad roles, excess-field DTOs, or misshared links.

## 33. RACI: Who Governs Access vs. Disclosure?

The following matrix is an **internal role-assignment example**; it does not establish controller/processor status or DPO powers. **R** = Responsible, **A** = Accountable within workflow, **C** = Consulted, **I** = Informed.

| Task | Product/Business | Data Owner | Privacy/Legal | Engineering/IAM | Security/Vendor Ops |
|---|---|---|---|---|---|
| Define feature purpose. | **A/R** | C | C | C | I |
| Select minimal data and business recipients. | **R** | **A** on data | C | C | C |
| Assess basis, notices, rights, transfers, contracts per law. | C | C | **A/R** per authority | C | C |
| Design actor roles, tenant, row/field access. | C | C | C | **A/R** | C |
| Design API/export/webhook data contracts. | **A** product readiness | C | C | **R** implement | C |
| Vet vendors and subprocessors. | C | C | C/R legal | C | **A/R** per org structure |
| Test access, payloads, recipients, and downloads. | **A** product | C | C | **R** | R/C |
| Downstream retention and rights. | C | **A** data | C | **R** | R operations |
| Respond to improper disclosure or incident. | C | C | C/A on duties when assigned | R fix | **A/R** coordinate |
| Review when adding recipients/purposes/AI/SDKs. | **R** initiate | C | **A/R** specialist | R/C | C |

When a major activity involves multiple A's, decompose it into sub-decisions with **clear single-owner accountability**. RACI cannot shift an organization's statutory duties onto one employee or waive mandatory conditions.

## 34. Case Study: Out-of-Scope Disclosure in LearnHub

### 34.1. Context

LearnHub offers B2C courses and B2B training programs. Enterprise A has an admin authorized to view **completion status of courses assigned by A**. Learner H also self-purchased a sensitive personal-life course and once sent a support ticket asking how to correct their name. The Data team is testing an AI "dropout risk" score.

A new release replaces the lean DTO by serializing the full `LearnerProfile` into the dashboard response. The UI renders only **course name and status**, yet the JSON carries self-purchased courses, ticket notes, and the AI score.

### 34.2. Access View

- Does Admin A hold an active `B2B_PROGRAM_ADMIN` role? **Yes**.
- Is the admin allowed to view Program A progress? **Yes**, within assessed scope.
- Did the API filter tenant/program/records properly? **Incompletely**.
- Was there a backend field allowlist? **No**.
- Are there logs of the admin downloading CSV? **None yet**; however, the response was sent.

**Conclusion:** A valid role does not prove access was scoped to the right records, fields, and purpose.

### 34.3. Disclosure View

- **Recipient:** Enterprise A admin's browser/session.
- **Information:** program progress plus B2C courses, tickets, and AI scores.
- **Original purpose:** reporting assigned training, excluding excess fields by default.
- **Channel:** JSON API response, requiring no download click.
- **Ongoing risks:** client cache, copying network body, exports, forwarding, downstream AI/BI.
- **Is it a breach/legal violation?** Privacy/Legal/Security must assess data, evidence, consequences, and applicable law.

### 34.4. Remediation Design Matrix

| Item | Before | After |
|---|---|---|
| Course A completion status. | In response. | Retain exact field where purpose/rights fit. |
| Self-purchased B2C courses. | Sent inside profile. | Isolate from B2B queries/reports. |
| Support tickets. | Inside serialized object. | Exclude from dashboard; restrict by role/case. |
| AI score. | Returned as available field. | Do not export by default; separate review if proposed. |
| B2B permissions. | Global role, missing scope. | Backend tenant/program/record authorization. |
| CSV export. | Reused full object. | Separate permission and schema; govern copies/retention. |
| Auditing. | Only "opened dashboard." | Field schema/version, recipient scope, delivery state. |
| Privacy notice. | Describes program reporting. | Verify live code matches published wording. |

### 34.5. Required Actions

1. Contain the excess-disclosure flow as needed via authorized procedure.
2. Preserve minimal evidence: API version, response schema, actor/tenant, timeframe, related exports.
3. Analyze **actual delivery** rather than looking solely at roles and CSV download counts.
4. Engage Privacy/Legal/Security to assess harm, law, and notifications where applicable.
5. Fix queries and DTOs: exact program rows and field allowlist only.
6. Check BI, caches, vendors, scheduled reports, and already-issued exports.
7. Add regression tests with learners holding B2C/B2B courses, tickets, and AI scores.
8. Add release gates so **new fields/recipients/purposes** trigger review.

### 34.6. Lesson

A system can be **"access allowed" under RBAC yet "disclosure out of scope" under purpose and recipient**. Thus **authorization tests** and **payload/recipient reviews** must work together. Finding zero download logs is **insufficient** to assert data was not provided.

## 35. Access and Disclosure Test Suite

Use synthetic/mock data where possible; tests must verify **bodies, field sets, scope, recipients, and downstream state**, not just UI screenshots.

| ID | Scenario | Expected Outcome |
|---|---|---|
| **AD-01** | Unauthenticated call to progress API. | Backend denies, returns no profiles. |
| **AD-02** | Learner swaps ID to another user. | Record-level permissions block BOLA/IDOR. |
| **AD-03** | Admin A switches `tenant_id` to B. | Returns no Tenant B data. |
| **AD-04** | Learner has both B2C and B2B courses. | Only authorized fields/programs in response. |
| **AD-05** | UI hides ticket while API returns ticket. | Contract test detects and blocks. |
| **AD-06** | Read role calls export API. | Requires separate export action/policy. |
| **AD-07** | CSV built from full database object. | Field allowlist blocks out-of-scope columns/rows. |
| **AD-08** | Signed report URL misdirected. | Revocation path, recipient and incident assessment. |
| **AD-09** | Public link with no click logs. | Distinguishes exposure from confirmed retrieval. |
| **AD-10** | API carries excess fields unrendered by UI. | Identified as delivery, not merely display bug. |
| **AD-11** | Email vendor receives full learner profile. | Minimize payload per purpose; assess conditions. |
| **AD-12** | SDK update adds device ID. | Change review and network/schema regression. |
| **AD-13** | Optional analytics still fires after consent withdrawal where applicable. | Sync SDK/events/queues/vendors per conditions. |
| **AD-14** | Marketing and service notices bundled. | Separate purposes, bases, and relevant choices. |
| **AD-15** | Data team uses Support tickets to train AI. | Assess new purpose, data, and recipient. |
| **AD-16** | New AI score exported to HR. | Block until conditions/harms are assessed. |
| **AD-17** | Dashboard group of two people with many filters. | Check inference/re-identification risk. |
| **AD-18** | Learner requests data copy. | Verify identity, right scope/channel, protect third parties. |
| **AD-19** | Learner corrects progress; BI/exports stay stale. | Reconcile downstream per appropriate obligations. |
| **AD-20** | Deleted at source while vendor has not responded. | Do not misreport "deleted everywhere." |
| **AD-21** | Request logs contain private data. | Minimize logs, protect permissions and retention. |
| **AD-22** | Revoked vendor token still works. | Revoke and verify live access paths. |
| **AD-23** | Adding subprocessor/storage in another country. | Review contract, recipient, transfer where needed. |
| **AD-24** | Unverified legal disclosure request claiming authority. | Do not auto-send; escalate to Legal/Privacy. |
| **AD-25** | Only permission logs exist, missing field-set evidence. | Record uncertainty and improve evidence. |
| **AD-26** | Staff posts screenshot in wide group chat. | Minimize data/channels, handle sharing incident. |
| **AD-27** | Role persists after employee leaves. | Revoke and verify tokens/sessions/downstream. |
| **AD-28** | Security logs used to score productivity. | Detect purpose mismatch and review. |
| **AD-29** | API adds fields without updating notice. | Review activity and test data flow/UX. |
| **AD-30** | Audit logs only "HTTP 200" without field schema. | Record minimal evidence defining provision scope. |

**PASS** must rely on real behavior, not a "policy reviewed" checkbox. If a test FAILS, specify **harm to individuals, source, recipient, and recurrence prevention**.

## 36. Monitoring Effectiveness of Disclosure Controls

Good metrics measure **boundary and evidence quality**, not merely "fewest disclosures," since valid/authorized provision may be needed for service delivery or individual rights.

| Metric | What It Checks | Note |
|---|---|---|
| Flows missing recipient, purpose, or owner. | Are there inventory blind spots? | Metadata presence does not prove payload accuracy. |
| Out-of-allowlist fields in APIs/SDKs/exports. | Is excess data being sent? | One sensitive field can outweigh many minor bugs. |
| Cross-tenant/program access blocked/detected. | Are there B2B/B2C data leaks? | Zero detections may mean insufficient testing. |
| Exports lacking retention and clear recipients. | Are copies uncontrolled? | Not all exports are unlawful by default. |
| Vendor/SDK changes bypassing review. | Are there new recipients or purposes? | Minor code updates can alter data flows. |
| Notices mismatching live processing. | Are users accurately informed? | Clear prose cannot compensate for buggy APIs. |
| DSARs pending downstream. | Are we finding/updating/deleting in the right places? | Closed tickets do not prove copies were handled. |
| Risk/PIA/DPIA reviews with open blockers. | Are high-impact activities shipping early? | Check applicable law and conditions. |
| Ability to distinguish capability/delivery/retrieval. | Can investigations stay truthful? | Raw PII is not required for evidence. |
| Expired export/access grants. | Do recipients keep unneeded permissions? | IAM is only one part of disclosure governance. |

## 37. Common Confusions and Anti-Patterns

1. **"Access and disclosure are identical."** They relate closely yet ask different questions.
2. **"Having a role permits sharing."** Roles do not create new purposes or recipients.
3. **"No Download click means no disclosure."** APIs, emails, webhooks, or public links can make data available.
4. **"Read permission means certainly read."** Capability differs from confirmed retrieval.
5. **"Disclosure is always a breach."** Valid disclosures exist; duties depend on event/law.
6. **"Every disclosure needs consent."** Determine the appropriate processing basis.
7. **"Disclosure means selling data."** Many service/rights flows are not sales.
8. **"Only external parties are recipients."** Internal teams also need recipient/purpose bounds.
9. **"Processor always means third party."** Legal concepts have distinct scopes.
10. **"Vendor uses TLS so any field can be sent."** Security does not replace minimization.
11. **"TLS suffices for transfers."** Statutory rules, contracts, purposes, and recipients remain.
12. **"UI hides it, so no disclosure."** APIs/bodies/caches may contain it.
13. **"CSV equals dashboard."** Exports create copies and new recipients.
14. **"B2B customer pays, so they can view everything."** Program scoping is required.
15. **"Same email merges B2C/B2B."** Can misroute to the wrong recipient.
16. **"Security logs are technical data, so HR can use them."** Different purpose requires assessment.
17. **"Hiding email makes it anonymous."** IDs, small groups, and external sources allow re-identification.
18. **"AI scores are just numbers."** Outputs tied to people can cause major harm.
19. **"DPA signed, so the SDK can send anything."** Test payloads and subprocessors.
20. **"Deleting primary DB deletes all copies."** Exports/BI/vendors/backups may persist.
21. **"Access logs suffice for disclosure investigations."** Fields, recipients, and delivery evidence are needed.
22. **"No read logs means zero risk."** Exposure must be assessed independently.
23. **"DSAR requires giving staff full DB access."** Retrieval can be case-scoped.
24. **"A well-written privacy notice is enough."** It must match live processing.
25. **"Aggregate tables are automatically safe."** Small cohorts can deduce individuals.
26. **"Only record counts matter."** One sensitive record exposed to the wrong party can cause harm.
27. **"A signed contract completes disclosure review."** Technical and operational reality must match.
28. **"Low risk waives mandatory conditions."** False.
29. **"No complaints means no improper disclosure."** Users may simply not know.
30. **"If files cannot be retracted, why govern exports?"** All the more reason to minimize before export.

## 38. Worked Exercises

### Exercise 1 — Permission Granted but Never Queried

**Scenario:** An engineer holds permission to read a log store containing IPs; no query logs exist.

**Suggested solution:** This is an **access entitlement**, insufficient to prove actual retrieval. Review necessity, scope, and expiry; do not claim the person read or disclosed all logs.

### Exercise 2 — UI Shows One Column Only

**Scenario:** A B2B admin sees only completion state, yet JSON carries personal emails and B2C courses.

**Suggested solution:** Evidence shows data **was provided via the API response**. Implement server-side field/row filtering, assess impact and downstream; hiding UI elements is insufficient.

### Exercise 3 — Vendor Receives Excess Fields

**Scenario:** To send mail, a vendor receives full learner profiles, tickets, and AI scores.

**Suggested solution:** Review purpose, recipient/processor type, data contract, minimization, retention, and applicable law. Encryption does not justify excess data.

### Exercise 4 — Link Has Zero Clicks

**Scenario:** A personal-data report sat at a public URL for hours with no download logs.

**Suggested solution:** Does not prove who read it, yet represents **exposure/availability** requiring response and assessment. Revoke link, preserve evidence, and review impact/obligations.

### Exercise 5 — HR Wants AI Scores

**Scenario:** A customer wants to use `dropout_risk_score` for disciplinary decisions.

**Suggested solution:** Likely a new purpose/recipient. Review harms, reliability, learner rights, legal conditions, and PIA/DPIA where appropriate. Admin roles do not authorize this disclosure.

### Exercise 6 — Support Reads Assigned Ticket

**Scenario:** An agent is assigned a ticket and opens only the data needed to resolve it.

**Suggested solution:** Controlled internal actual access; not an external breach by default. Check task, need-to-know, permissions, and auditing. Exact disclosure classification depends on legal context.

### Exercise 7 — Learner Requests a Copy of Data

**Scenario:** A learner asks to receive stored information about themselves.

**Suggested solution:** This is a **data subject right of access** under law, not a staff permission. Verify identity, scope, others' data, and delivery channel.

### Exercise 8 — SDK Adds Device Identifier

**Scenario:** An updated SDK automatically sends device IDs to a partner.

**Suggested solution:** The disclosure flow changed. Review schema/network, purpose, recipient, notice/consent where required, contracts, retention, and copies.

### Exercise 9 — Report on a Two-Person Group

**Scenario:** Dashboard states 1/2 incomplete, and the manager knows both employees.

**Suggested solution:** Individual deduction is possible; assess re-identification, filters, aggregation level, and whether per-person viewing is needed. Do not assume non-personal.

### Exercise 10 — Source Fixed, Export Stale

**Scenario:** DB fixed progress, yet the B2B export was never reconciled.

**Suggested solution:** Check recipients and downstream; evaluate correction/update duties, copy handling, and accurate status replies.

### Exercise 11 — Security Logs Passed to HR

**Scenario:** HR wants security login logs to score productivity.

**Suggested solution:** Permission to read logs for security does not authorize a new purpose. Review employee processing conditions, log reliability, and less intrusive options.

### Exercise 12 — Email Claiming to Be an Authority Requests Data

**Scenario:** Sender asks for all learner records without verified authority.

**Suggested solution:** Escalate to Legal/Privacy; verify source, purpose, and scope; neither send immediately nor refuse unconditionally. If permitted/compelled, minimize data and protect the channel.

## 39. Pre-Disclosure Checklist

- [ ] Separated **access entitlement, actual access, delivery, and confirmed retrieval**?
- [ ] Know **which data is provided, to which recipient, via which channel, and why**?
- [ ] Identified personal data categories, inferences, and linkability/re-identification risks?
- [ ] **Purposes/bases/legal conditions** assessed per activity?
- [ ] **Party roles, contracts, and recipients** clear?
- [ ] Have a **purpose–data–recipient matrix** and field allowlist?
- [ ] Data sources and lineage, especially AI data, identified?
- [ ] Attempted **field reduction, aggregation, or granularity limits**?
- [ ] RBAC/ABAC/ReBAC, row/field/tenant/program checks enforced at backend?
- [ ] Separated read, export, share, and link-creation permissions?
- [ ] Prevented out-of-purpose reuse simply because an actor holds a role?
- [ ] **APIs, JSON, events, SDKs, CSVs, and caches** tested against real payloads?
- [ ] Personal **B2C** data prevented from entering enterprise reports?
- [ ] Tickets, logs, AI scores, and sensitive data barred from reaching new recipients automatically?
- [ ] Notices, consent/choices/withdrawals (where applicable) match live flows?
- [ ] Vendors/subprocessors reviewed for contracts, conditions, payloads, and retention?
- [ ] Cross-border processing flows assessed for transfers under relevant law?
- [ ] Competent authority requests verified via proper procedure?
- [ ] Signed URLs, shared folders, and exports have appropriate scope/channels/TTL?
- [ ] Owners and **retention** defined for sources and copies/downstream?
- [ ] Mechanisms exist to handle access/rectification/erasure/restriction at recipients?
- [ ] Harm to individuals assessed if recipients **misinterpret or misuse** data?
- [ ] Reviewed PIA/DPIA needs where context and law require?
- [ ] Audits capture recipients, field schemas, scope, and delivery states without excess raw PII?
- [ ] Can distinguish granted permissions, sent data, and actual reading?
- [ ] Incident playbook exists for improper disclosure, containment, evidence, and remediation?
- [ ] Negative tests cover wrong tenant, wrong person, excess fields, public links, SDK updates, and exports?
- [ ] RACI, release gates, and blocker-resolution owners clearly assigned?
- [ ] Adding recipients/purposes/models/fields/locations triggers re-review?
- [ ] Never conclude safety solely from valid roles or missing download logs?

## 40. Summary and Key Takeaways

**Data access** looks at **actors and access capability/behavior**. **Data disclosure** looks at **data revealed, provided, or made available to recipients**, along with the flow's purpose and consequences. The two concepts **can overlap**; accurate assessment requires concrete events, evidence, and applicable law—not merely RBAC roles or download buttons.

Practical chain of questions: **Who has permission? → Who actually accessed it? → Which data was returned/sent/made available? → Who is the recipient? → Are purpose and conditions valid? → Is the payload minimal? → Where do copies go and how long are they kept? → How do individuals exercise rights/fix errors? → What evidence confirms the outcome?**

**Final message:** A privacy-protecting system does not stop at "the viewer has a valid role." It must ensure **the right person accesses, the right data is disclosed to the right recipient, for the right purpose, within the right scope, at the right time, with verifiable evidence across the personal data lifecycle**.
