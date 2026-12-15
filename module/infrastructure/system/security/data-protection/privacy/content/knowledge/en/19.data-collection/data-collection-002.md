# Third-Party Data Collection

A partner school sends an online learning platform a CSV file containing a list of learners: full name, email, phone number, date of birth, prior-term grades, and advisor notes. The school only wants to enroll learners in a refresher course, yet the product team proposes importing the entire file into the CRM to send promotions for new courses. The engineering team assumes "the partner transferred the data, so we can use it." **This is a dangerous inference:** the right to *receive* a dataset, the right to *store* it, and the right to *use* it for each purpose do not automatically arise just because another party holds a copy.

This lesson belongs to the **Data Collection** chapter of the **SECURITY_DATA_PROTECTION_PRIVACY** module. Its focus is **third-party / indirect personal data collection**: identifying provenance, distinguishing roles, verifying legal conditions, purpose, consent where applicable, transparency notices, data quality, technical controls, providers, data subject rights, and the retention–deletion lifecycle. These principles connect with *Privacy by Design*, data minimization, sharing governance, lawful basis, rights request handling, and privacy impact assessments.

> **Principle:** "The provider says the data is valid" **is not enough to conclude the recipient is permitted to process it**. Answer and retain evidence for five questions: **Whose data is it? From which source and through what chain? Which party is accountable? Used for which specific purpose under which legal condition? How can the data subject be informed and exercise their rights?**

## 1. Learning Objectives

After this lesson, you can:

1. Distinguish direct collection from the subject, third-party collection, data transfers between controllers, and engaging a processor to collect under instructions.
2. Identify indirect data sources: schools, enrollment partners, service providers, API integrations, public data, broker-purchased data, inferred data, and migrated records.
3. Determine **provenance**, transfer chains, each party's role, original purpose, and receiving purpose.
4. Analyze collection conditions under Vietnam's Personal Data Protection Law and compare with GDPR, especially information obligations when not collected directly.
5. Audit a "consent already obtained" claim: scope, purpose, recipients, timestamp, verifiability, consent change/withdrawal, and limitations.
6. Design a **data intake gate** checking legal–business–technical criteria before admitting data into core systems.
7. Execute data minimization, data classification, accuracy verification, duplicate handling, and preventing mis-merging individuals.
8. Build sharing/intake agreements, vendor due diligence criteria, audit records, and exception handling schedules.
9. Design APIs, schemas, bounded staging/quarantine, idempotency, lineage, retention, access control, and consent-state synchronization.
10. Test scenarios where a file is syntactically valid yet wrong in purpose, wrong in subject, lacking evidence, from an untrustworthy provider, or based on misunderstood public sources.

## 2. What Is Third-Party Collection?

**Direct collection**: the organization receives data provided by the subject themselves via forms, calls, submissions, or in-product interactions. **Third-party collection**: the organization receives data relating to an individual from another entity—such as a partner school, exam organizer, employer, payment partner, data provider, or another system that previously processed the data.

Typical examples:

- School A sends a learner roster so Platform B can create course accounts.
- An examination body sends verified results so B can assess certificate eligibility.
- A sponsoring company sends details of tuition-funded recipients.
- A recruiting partner sends candidate data for program invitations.
- A CRM vendor migrates contact history when the organization switches systems.
- B imports information from an instructor's public profile page.
- An AI service returns predicted labels linked to learner IDs from received data.

**Collection is not merely "downloading a file."** Calling an API, receiving a webhook, subscribing to a topic, syncing contacts, copying from SaaS, or loading data into a warehouse can all constitute processing activities. A single file may contain information created by multiple different subjects.

### 2.1. Distinguishing Data Directions

| Processing Direction | Example | Key Question |
| --- | --- | --- |
| Learner → Platform | Learner enters email | Transparency and direct collection conditions |
| Partner school → Platform | School sends learner list | Do both parties have rights to share/receive, and for which purpose? |
| Platform → Email processor | Platform sends service email recipient list | Processing instructions, scope, security, retention |
| Processor → Platform | Processor sends data per contract | Executed strictly per instructions and scope? |
| Platform → Another controller | Platform shares scores with recruiters | What independent responsibilities does the recipient have? |
| Third party → Platform's AI/warehouse | Exam results used for inference | Which new purposes, derived data, and risks arise? |

This lesson focuses on the **data-receiving direction**, while still requiring checks on **the sender's right to transfer** and **the recipient's right to process further**.

## 3. Why Do Third-Party Sources Create Risk Easily?

When a subject provides data on a transparent form, the platform has a chance to explain before collecting. With indirect data, the recipient may:

- Not know how the data was originally collected;
- Not know which recipients the individual was informed about;
- Not know whether consent or processing conditions remain valid;
- Be given more fields than the purpose requires;
- Encounter inaccurate, stale, duplicate, or mis-attributed records;
- Receive children's data, sensitive data, or out-of-program individuals;
- Lack a channel for users to access, rectify, restrict, or request erasure;
- Unilaterally expand purposes from enrollment to advertising/profiling;
- Easily copy data across files, logs, backups, and multiple consumers prior to approval.

**Third-party sources widen the gap between the person the data is about and the data user.** To close that gap, design **provenance, accountability, and subject communication** from the start.

## 4. Classifying Collection Sources Before Designing Integrations

| Source | Example in a Learning Platform | Risks to Analyze |
| --- | --- | --- |
| Educational institution | Class rosters, exam scores | Task scope, accuracy, children's data |
| Employer/sponsor | Scholarship recipient employee roster | Purpose, power imbalance, sharing scope |
| Enrollment partner | Course prospect list | Evidence of collection manner and marketing purpose |
| Service provider | Contact/ticket export from legacy CRM | Processor role, contract, and subject rights |
| Exam/certification body | Results, verification codes | Authoritative source, history, result correction |
| Data broker | Commercial profile datasets | Hard to verify lawful provenance/consent, scope-inflation risk |
| Public source | School website, instructor profile | Publicly visible does not equal usable for all purposes |
| Ecosystem data | Partner APIs, webhooks, events | IDs, purposes, recipients, and copies |
| Derived data | Externally calculated prediction scores | Potential bias, lack of explainability, significant impact |
| Individual via intermediary | Registration form operated by an intermediary | Roles, notice, and how collection conditions are proven |

A source trusted for **quality** (e.g., exam scores issued by an official exam body) does not automatically prove **usage rights** for every purpose.

## 5. Subject, Controller, Processor, and Third Party

Before receiving data, describe the **actual roles** of the parties; contract labels are insufficient if actual operations differ.

| Role in Context | Example | Responsibilities to Clarify |
| --- | --- | --- |
| Data subject | Learner or instructor | To be informed / applicable statutory rights |
| Data controller | School deciding class-management purposes | Determines basis, purpose, disclosure scope |
| Controller and processor | Platform both decides purposes and directly processes | Controls conditions, activities, rights, and risks |
| Processor acting on instructions | SaaS importing rosters on behalf of the school | Instruction scope, rights support, and security |
| Independent controller | Partner using data for its own purposes | Needs independent basis/conditions and accountability |
| Joint decision-makers | Two entities jointly determining program/purposes | Define joint relationship, notice, and statutory responsibilities |

### 5.1. Two Situations with Identical UIs but Different Obligations

**Situation A — platform is processor:** The school selects learners, courses, and purposes; the platform processes solely under agreed instructions. If the platform unilaterally uses the list to advertise its own courses, it may exceed that role.

**Situation B — platform is controller for its own purpose:** The platform actively chooses to use the list for product development; conditions and obligations for that purpose must be assessed independently. One cannot rely merely on a "provide services to school" contract to legitimize the new purpose.

**Do not label all external parties as processors.** Examine who determines essential purposes and means, who may process further, and who answers data subjects.

## 6. Data Flow: From Source to Point of Use

```mermaid
flowchart LR
    S["School / Partner / Vendor"] --> G["Intake Gateway"]
    G --> E{"Provenance + Legal + Purpose Gate"}
    E -->|"Failed"| R["Reject / handle per appropriate process"]
    E -->|"Needs further verification"| Q["Permitted quarantine with TTL and narrow access"]
    E -->|"Passed"| V["Schema + Quality + Identity Review"]
    Q --> E
    V --> C[("Canonical Record / Source Registry")]
    C --> L["Learning Operations"]
    C --> W["Approved-Purpose Warehouse"]
    C --> N["Notification Processor if needed"]
    C --> D["Rights / Retention Orchestrator"]
    D --> L
    D --> W
    D --> N
```

**The verification gate must come before data is propagated.** Putting a file into "quarantine" is already processing and storing data; that zone **does not create legal authority** to receive a file lacking a legal basis. If receipt is not permitted, reject pre-intake or handle return/deletion per procedure.

### 6.1. Items to Document in the Diagram

- Provenance and original owner;
- Transferring organization and authentication method;
- Original purpose and receiving purpose;
- Fields contained in records, presence of sensitive or children's data;
- Transformations, merges, ID assignments, derived data creation;
- Data stores, regions, copies, retention, and backups;
- Involved processors, subprocessors, and independent controllers;
- Rights actions executable at each destination.

## 7. Vietnam: Key Rules for Indirect Collection

**Personal Data Protection Law No. 91/2025/QH15**, effective from **01/01/2026**, is an important reference for reviewing partner data intake in Vietnam.

- **Article 9** governs subject consent: it must be voluntary, informed as prescribed by law, expressed clearly, specifically, verifiably, and **by individual purpose**; silence or non-response **does not constitute consent**.
- **Clause 1 Article 11** provides that personal data collection must have the subject's consent **prior to collection, except as otherwise provided by law**.
- **Clause 3 Article 11** addresses organizations/individuals outside the competent authorities in Clause 2 analyzing and synthesizing personal data from data sources **permitted to be processed under law**.
- **Article 15** governs cases of providing personal data, where disclosure by a controller or controller-and-processor to another organization/individual is subject to subject consent conditions, **except as otherwise provided by law**.
- **Article 19** specifies cases where personal data processing does not require consent under statutory conditions; exceptions cannot be arbitrarily expanded simply because a contract exists with the provider.
- Subject rights, protection obligations, and specialized cases require further cross-checking when actual activities arise.

**Decree 356/2025/NĐ-CP**, effective on the same date, guides certain articles and enforcement measures of the Law. Third-party collection may also involve rules on consent, impact assessment dossiers, processing/sharing/transfer, subject rights, and sensitive data protection depending on the situation.

### 7.1. What Must Not Be Inferred from the Law?

- **There is no rule** that "every partner dataset is valid once both parties sign a contract."
- **Do not** use a vague consent checkbox at the source to infer consent for all purposes at the recipient.
- **Do not** assume every activity always requires consent if statutory exceptions apply; exceptions must be identified and proven under exact conditions.
- **Do not** equate Vietnam's legal mechanisms with the six lawful bases under GDPR.
- **Do not** turn already receiving a roster into a basis to sell, advertise, or forward arbitrarily.

When a source claims "approved by legal," the recipient needs **verifiable evidence scoped to the activity**, not just a generic confirmation email.

## 8. GDPR: When Data Is Not Collected Directly from the Subject

Under the EU **GDPR**:

- **Article 5**: principles of lawfulness, fairness, transparency, purpose limitation, data minimization, accuracy, storage limitation, integrity/confidentiality, and accountability.
- **Article 6**: processing must have an appropriate lawful basis; conditions and necessity are assessed per purpose.
- **Article 9**: special categories of data require additional specific conditions if applicable.
- **Article 14**: where personal data **have not been obtained from the data subject**, the controller must provide corresponding information—including identity, purposes/basis, data categories, recipients, rights, and **the source of the data**—unless prescribed exceptions apply.
- **Articles 26, 28**: obligations regarding joint controllers or processors as applicable.
- **Articles 30, 35**: records of processing activities and DPIAs under applicable conditions.
- **Chapter V**: rules for transferring personal data outside the EEA when within GDPR scope.

### 8.1. Information Timing Under Article 14(3)

When Article 14 applies, information must be provided within a reasonable period after obtaining data, **at the latest within one month**, considering specific circumstances; if data is used for communication with the subject, **at the latest at the time of the first communication**, or if disclosure to another recipient is envisaged, **at the latest when the personal data are first disclosed**, per the prescribed situations.

Article 14(5) contains **narrow** exceptions such as the subject already having the information or specific statutory conditions. Do not assume "data is on a partner list" or "public data" exempts notice. Check content, timing, evidence, and truly applicable exceptions.

### 8.2. Lawful Basis Does Not Automatically Travel Along the Data Pipeline

For example, a school having an enrollment basis does not prove Platform B may use learner profiles for marketing to Company C. Each party deciding its own purposes must **assess its corresponding basis** and transparency; processors must adhere to instructions/scope. Under GDPR, some activities may not rely on consent, yet **"legitimate interests" is likewise not a blanket exception for all list buying**.

## 9. Five Pre-Intake Checks

| Check | Questions to Answer | When Information Is Insufficient |
| --- | --- | --- |
| **Provenance** | Who originally collected it, where, when, via which intermediaries? | Reject unverifiable "clean source" claims |
| **Roles** | Are sender and receiver controllers, processors, or another relationship? | Review contract and actual purpose decision-making |
| **Legal conditions** | On what conditions do collection/disclosure/receipt and onward processing rest? | Halt unsubstantiated scope, escalate for assessment |
| **Purpose/minimization** | Which fields are needed and for which activity? | Drop excess fields, separate purposes, reject if unsuitable |
| **Rights/lifecycle** | How are subjects informed, and how do they rectify, object, withdraw, erase, trace source? | Add mechanisms before operation, per applicable law |

**Operational rule:** Checking "DPA signed" cannot replace the other four checks. Uncertain decisions must have an owner, deadline, and conclusion before admitting data into unassessed processing flows.

## 10. Distinguishing Initial Collection Purpose from Post-Receipt Purpose

A dataset does not carry an unlimited license.

| Purpose at Source | Proposed Recipient Purpose | Assessment |
| --- | --- | --- |
| Create sponsored course account | Enroll in that exact course | Check roles, needed data, intake conditions |
| Manage final course exam | Issue certificate from results | Check relevance, accuracy, and conditions |
| Record seminar registration | Send multi-year personalized ads | Not valid by default; requires assessing new purpose |
| Handle support request | Train vendor AI model | Cannot infer from having tickets; separate check |
| Build public professional directory | Buy to send bulk ad mailers | Public availability does not grant usage rights |
| Process payment | Join transaction history with course grades | Must assess necessity/purpose and rights |

### 10.1. Necessity Test

Ask: "Without receiving this field, can the specific feature still operate?" If yes, drop the field. For example, to create a class account, **scoped learner ID, classroom display name, and necessary contact address** may be needed, but full date of birth, grades from all prior courses, or personal advisor notes are not naturally needed.

**Necessity assessment must happen before import**, not a month later by filtering out excess columns in the warehouse.

## 11. Proving Consent: Verify Rather Than Trusting a "Yes" Label

A CSV file with a `consent=true` column does not by itself prove valid consent for the recipient's activity. When a source relies on consent, the evidence set to evaluate includes:

| Element | Verification Question |
| --- | --- |
| Subject | How is consent linked to the exact individual? |
| Timestamp | When was consent recorded, prior to which activity? |
| Displayed content | What was the individual told, in which notice/consent version? |
| Purpose | Was the specific purpose the recipient intends clearly stated? |
| Parties involved | Did the subject know the responsible party/recipients per applicable law? |
| Data categories | Do they match the actual data groups in the file? |
| Manner of expression | Was there a clear, specific, voluntary, verifiable action? |
| Separate choice | Were independent purposes bundled or was selection coerced? |
| Current status | Has it been withdrawn/changed or expired in scope? |
| Source evidence | Can the source provide verifiable records/audit logs as required? |
| Applicable law | Is consent the appropriate condition, or must exceptions/other bases be reviewed? |

If a list was built from a "Receive emails about Seminar A" form, it cannot automatically become consent for "School B shares grades with Company C for hiring."

### 11.1. Do Not Copy Entire ID Documents as "Proof"

Evidence itself can contain personal data. Use **reference, version, timestamp, purpose, status, and certifier** instead of building a store of ID photos, screen recordings, and sensitive details. When source-content verification is needed, access under authorization and store minimal bounded evidence.

## 12. Notifying Subjects on Indirect Collection

A transparent experience helps the subject know:

1. **Who receives and decides how to use the data?** Organization name/contact per applicable law.
2. **Where did the data come from?** E.g., partner school, exam body, or public source, within required disclosure scope.
3. **Which data categories?** Contact profile, enrollment, certificates, results, events, or derived data.
4. **Which purposes?** Account creation, study verification, academic advising, marketing, reporting...
5. **Which processing conditions?** Identified legal basis/conditions under law.
6. **Who else may receive it?** Processors and recipients with independent purposes where relevant.
7. **How and how long is it kept?** Retention period/criteria, backups, and corresponding rights.
8. **What can the subject do?** Access, rectify, request copy, change/withdraw, object, restrict, erase, or other applicable rights.
9. **Where to contact?** A real channel and workflow to handle requests.

### 12.1. Short Notice Template for School-Mediated Enrollment

> **Why do we have your information?** **[Providing institution]** transferred certain information related to your enrollment in **[program name]** to **[operating entity]** to create your account and manage course participation under applicable conditions. Information we receive may include **[actual data categories]**. See details on purposes, processors, retention periods, and how to exercise your rights at **[active link]**. If something is inaccurate or you have questions about the data source, contact **[actual channel]**.

This is a learning template—**never publish verbatim with placeholders**. If data is also used for marketing, AI, or independent onward transfers, disclose and evaluate those separately rather than hiding them behind "course management." Under GDPR, apply Article 14 timelines and content when conditions apply; do not use this template to replace mandatory full notices.

## 13. Data Provenance: Knowing Where Data Came From and Whose Hands It Passed Through

**Provenance** is the ability to trace source, collection method, transformations/transfers, and versions. It is vital when:

- A subject says "I never gave this organization my email."
- A learner reports an inaccurate score was sent.
- A partner revokes list-sharing authorization.
- A leaked-data source investigation occurs.
- Records from two individuals were mistakenly merged.
- A data field is used outside its initial purpose.
- An erasure or processing-restriction request must propagate to copies.

### 13.1. Basic Lineage Model

```mermaid
flowchart LR
    U["Learner"] --> F["Form at Partner School"]
    F --> SRC[("School Records")]
    SRC --> X["Batch-Coded Export"]
    X --> I["Approved-Purpose Intake"]
    I --> ID[("Identity/Enrollment")]
    ID --> OP["Course Operations"]
    ID -. "Only when conditions met" .-> AN["Analytics"]
    ID -. "No auto-expansion" .-> CRM["Marketing CRM"]
    I --> P["Provenance & Rights Registry"]
    P --> OP
    P --> AN
```

Dotted-line flows are not default-permitted paths. Every new branch requires independent assessment.

### 13.2. What Should Provenance Metadata Include?

| Field | Why Needed | Note |
| --- | --- | --- |
| `sourceOrgId` | Who supplied the record | Legal entity and role |
| `sourceSystemId` | Technical source | Multiple sources may exist in one org |
| `datasetId/batchId` | Trace exact import batch | Avoid using personal data as batch ID |
| `collectedAt` | When data was created/collected | Distinguish from receipt time |
| `receivedAt` | When recipient began processing | Cross-check conditions/notices |
| `sourcePurposeIds` | Purpose at source | Do not automatically treat as recipient purpose |
| `receivingPurposeIds` | Assessed purposes at recipient | Has owner/approval |
| `lawfulAssessmentRef` | Reference to basis/conditions | Do not attach "approved" arbitrarily |
| `consentEvidenceRef` if applicable | Source proving consent state | Do not store excess sensitive payload |
| `subjectKeyType` | Identification method | Check scope/tenant |
| `schemaVersion` | Interpret columns per version | Prevent schema drift |
| `transformHistory` | Data transformations/remappings | Support rectification/erasure/accountability |
| `retentionRuleRef` | Retention limit and end action | Enforced at sinks |
| `qualityStatus` | Source quality/evidence | Do not confuse probability with conclusion |
| `lastRightsSyncAt` | Latest rights sync outcome | Avoid acting on stale state |

Metadata itself can be personal data if linkable to a person; it requires its own access controls and retention.

## 14. Data Quality: An Authorized Source Can Still Be Wrong

Even when a source is authorized to share, data may no longer be accurate because:

- Email changed owners; phone numbers were recycled.
- School mistyped a name or grade.
- One person has multiple `studentId`s; two people share a name.
- Source entity used a different timezone or schema.
- CSV file was exported from a stale cache.
- Exam score is currently disputed.
- Third-party info appears inside free-text notes.
- Records were aggregated from multiple sources without field-level provenance.

### 14.1. Pre-Import Checks

| Check | Example | Handling |
| --- | --- | --- |
| Schema | Undeclared `personal_notes` column present | Block/assess, do not auto-ingest |
| Format | Inconsistent dates | Controlled normalization, no guessing |
| Uniqueness | Two records share an email | Do not automatically treat as same person |
| Referential integrity | Non-existent `schoolId` | Reject/reconcile with source |
| Freshness | File exported 18 months ago | Check if still fit for purpose |
| Accuracy | Score differs from signed result | Escalate to authoritative source |
| Tenant scope | Contains learners outside Org A | Drop/block, investigate sharing error |
| Sensitive fields | Health or family situation present | Review necessity, conditions, and added safeguards |
| Lineage | Unclear who collected the data | Do not assert lawful provenance |

Never use an "80% similar name and email" heuristic to auto-merge two profiles and cause mis-assigned access rights. **Identity resolution requires provenance and confidence**, especially when importing rosters from multiple schools.

## 15. Minimize Before the Point of Intake

A practical rule: **have the partner send less from the start**, rather than receiving everything and deleting excess later.

Example enrollment request:

| Field Partner Wants to Send | Needed? | Alternative |
| --- | --- | --- |
| `external_student_ref` | Possibly needed | School/program-scoped ID, not national ID by default |
| Display name | Possibly needed | Only at level sufficient for classroom |
| Contact email | Depends on login/contact method | Do not collect if invite codes suffice without email |
| Phone number | Not automatically | Add only when purpose and conditions are clear |
| Full date of birth | Not automatically | Use age/eligibility flag instead of full date |
| Grades from all prior years | Not for account creation | Do not transmit |
| Entry-requirement outcome | Possibly needed | Pass/fail flag where appropriate instead of full transcript |
| Free-text advisor notes | Not needed for enrollment | Do not send |
| ID document photo | High risk | Only with separately reviewed basis and necessity |

### 15.1. Principle: "Define Schema Before Requesting Files"

Instead of saying "send the student roster," the recipient publishes a **schema contract** with a field allowlist, identification level, purpose, retention, and transmission method. Partners cannot arbitrarily add columns that the pipeline silently dumps into a raw table forever.

## 16. Sharing Agreements and Provider Governance

Contracts should reflect **the actual processing model**, not a one-size-fits-all DPA template.

Items to clarify per case:

1. Legal identities and each party's role.
2. Purposes, data categories, subject groups, and sources.
3. Conditions enabling the provider to share and the recipient to receive/process.
4. Information provided to subjects, consent mechanism, or applicable exceptions.
5. Further-use restrictions, prohibition on selling/onward transfer out of scope.
6. Transmission method, authentication, authorization, encryption, and file controls.
7. Accuracy, update cadence, and error correction.
8. Mechanisms to communicate consent withdrawal, restriction, objection, rectification, and erasure.
9. Retention, return, destruction, and end-of-contract handling.
10. Subprocessors, processing locations/transfers if relevant.
11. Audit/inspection, incident handling, liability, and coordination contacts.
12. Required evidence without disclosing personal data beyond need.

**Classification note:** GDPR imposes specific contractual requirements on processors under Article 28; between two independent controllers, one cannot simply apply processor clauses and assume one party has no independent obligations.

## 17. Partner Due Diligence: Question and Verify

| Topic | Questions for the Provider | Evidence to Obtain |
| --- | --- | --- |
| Source | Who originally supplied/collected the data? | Description of source and processing chain |
| Purpose | What was it originally collected for? | Notice/purpose records |
| Basis/conditions | Why is it permitted to be provided to us? | Verifiable assessment, not mere assertions |
| Consent if applicable | Did subjects know this recipient/purpose? | Version, scope, timestamp, and method |
| Rights | Is there a mechanism for withdrawal/rectification/erasure? | Runbook, two-way notification channel |
| Quality | How fresh is the data, how is it checked? | Quality rules, timestamps |
| Sensitive/children | Any present? Additional safeguards? | Classification and controls |
| Onward recipients | Who else has it been shared with? | Recipient/data-flow map |
| Region/transfer | Where will the data reside? | Map of regions and processors |
| Security | Who can access and export? | Appropriate IAM/assurance |
| Retention | What happens when the processing purpose ends? | Rule/contract, completion evidence if any |
| Incidents | Response and coordination mechanism? | Contacts, timelines, tested playbooks |

### 17.1. Red Flags

- "All internet users already consented" with no evidence.
- "Data is public so privacy doesn't apply."
- "We bought it from another partner and don't know the original source."
- "Consent to share with current and future affiliates for all purposes."
- Refusal to specify concrete data types or who the controller is.
- No mechanism to communicate consent withdrawal, complaints, or erroneous data.
- Selling sensitive/minor data with unclear basis.
- Inability to return/delete/restrict post-contract.
- Proposing to send files via personal accounts or public chat.

**Never conclude "vendor reviewed" based solely on an unevaluated self-attestation form.**

## 18. Public Data and Data Brokers: Public Is Not an Unlimited License

An instructor has a public page listing name, work email, and specialty. While easily found, collecting this to **publish an instructor profile with official coordination** differs from scraping thousands of emails to sell advertising lists.

Distinguish:

- **Publicly accessible:** viewable by the public in a specific context.
- **Permitted to collect:** collection activity meets legal conditions.
- **Permitted to process further:** purpose, data, role, and specific conditions assessed.
- **Permitted to re-share:** must also assess recipients and respective limits.
- **Anonymized:** must assess identifiability, not merely deleting names.

If an organization uses automated tools to gather public data, assess source, legal conditions, risk level, impact, and transparency. **Do not assume access-level public-domain data is free to use for all personalization activities.**

### 18.1. Purchasing Marketing Lists

Before looking at price or lead volume, ask:

- Which purposes and recipients did the source explain to the individuals?
- Is there valid evidence for this specific recipient's use?
- Does the list contain children or sensitive data?
- Are opt-out/withdrawal statuses updated?
- Can genuinely interested people be distinguished from inferred records?
- If erasure is requested, can source and recipient coordinate?

If these fundamentals are missing, **do not import into CRM just to "test it out."**

## 19. APIs, Webhooks, and Batch Files: Same Principles, Different Controls

| Method | Prominent Risks | Recommended Controls |
| --- | --- | --- |
| CSV via upload portal | Extra columns, wrong tenant file, copy sprawl | Schema allowlist, source auth, TTL, file controls |
| API pull from partner | Fetching too many fields, incomplete pagination, overly broad tokens | Scoped tokens, field filtering, rate limits, audit |
| Webhook push | Source spoofing, replay, unexpected payloads | Signatures, timestamp/nonce, schema/version |
| Event subscription | New consumers, topic retention, DLQ | ACLs, purpose binding, data contracts, TTL |
| Data warehouse share | Out-of-purpose joins, broad BI permissions | Row/column-level policies, lineage, retention |
| SaaS export/import | Lost provenance, mismatched IDs | Migration plan, mapping, and reconciliation |
| Secure file transfer | Inability to revoke already downloaded copies | Encryption, checksums, access rights, deletion limits, confirmation |

**API authentication** only proves a request came from an identified source; it **does not prove** every field in the payload is permitted for the recipient's purpose.

## 20. Designing a Layered *Intake Gate*

A secure ingestion flow may have these states:

```mermaid
flowchart TD
    A["Propose data source and intake purpose"] --> B["Review roles, provenance, lawful conditions"]
    B --> C{"Intake permitted?"}
    C -->|"No"| D["Do not collect / reject and handle per workflow"]
    C -->|"Needs clarification"| E["Request evidence or redesign before collection"]
    E --> B
    C -->|"Yes"| F["Configure endpoint + schema allowlist"]
    F --> G["Securely receive, attach source/batch/purpose"]
    G --> H{"Data passes schema, tenant, quality?"}
    H -->|"No"| I["Reject, fix at source, or bounded quarantine"]
    I --> J["Error notice without leaking excess data"]
    H -->|"Yes"| K["Attach provenance + retention + rights state"]
    K --> L["Route to approved sink/purpose only"]
    L --> M["Monitor drift, rights sync, and reconciliation"]
```

### 20.1. Non-Interchangeable Layers

1. **Legal/purpose gate:** checks whether the activity is permitted and within scope.
2. **Identity/source gate:** knows who transferred and which person/tenant records belong to.
3. **Schema gate:** only permitted fields, proper types/versions.
4. **Quality gate:** freshness, authoritative source, duplicates, discrepancies.
5. **Security gate:** authentication, authorization, channels, and logs.
6. **Lifecycle gate:** consent/rights status, retention, deletion, and processors.
7. **Runtime monitoring:** post-deployment checks to detect drift.

Never turn a `no lawful basis` failure into a "missing column" error and edit the file to accept it. **Technical checks do not legitimize an invalid source.**

## 21. Versioned Data Intake Record Template

The following example uses purely synthetic information:

```yaml
intakeId: PARTNER-COURSE-ENROLLMENT-DEMO
source:
  organizationRef: school-partner-demo
  sourceSystemRef: approved-school-enrollment-api
  roleReviewRef: ROLE-REVIEW-022
data:
  subjectGroups:
    - enrolled_learners
  classes:
    - scoped_external_student_ref
    - display_name
    - account_contact
  excludedFields:
    - full_date_of_birth
    - free_text_adviser_notes
    - unrelated_grades
purposes:
  sourcePurpose: school_training_enrollment
  receivingPurpose: course_account_provisioning
  unrelatedPurposeNotAuthorized:
    - personalized_marketing
legalReview:
  jurisdiction: VN
  lawfulConditionRef: LEGAL-REVIEW-TO-BE-VERIFIED
  consentEvidenceRequiredIfApplicable: true
  status: pending_approval
notification:
  sourceNoticeRef: school-notice-version-under-review
  recipientNoticeRef: platform-notice-version-under-review
  owner: privacy_operations
transport:
  method: authenticated_api
  schemaVersion: "enrollment-v3"
  tenantScope: partner-tenant-demo
  rejectUnknownFields: true
lifecycle:
  retentionRuleRef: enrollment-retention-policy
  rightsSyncChannelRef: partner-rights-channel
  downstreamRecipients:
    - authorized-learning-service
governance:
  dataOwner: enrollment-team
  privacyReviewer: privacy-governance
  securityReviewer: security-team
  changeTriggers:
    - new_field
    - new_purpose
    - new_source
    - consent_rule_change
    - new_recipient
    - retention_change
```

**This is a governance model, not a legal license.** A `status: approved` field supplied by a client or present in a file cannot replace an evidence-backed approval decision. With real data, references to identities, consent records, and sources must be protected.

## 22. Data Contracts: Checking Schema Before Import

A data contract should contain:

- Dataset name and version;
- Source owner and recipient owner;
- Purpose IDs and legal assessment refs;
- Allowed field list, types, constraints, meanings;
- Identifiers and tenant scope;
- Personal/sensitive data classification;
- Rules rejecting new fields;
- Freshness, quality, deduplication;
- Retention and deletion hooks;
- Mechanisms coordinating rights/rectification/consent withdrawal;
- Access permissions at each sink and recipient obligations;
- Schema changes must undergo review before expanding the flow.

### 22.1. Concise JSON Schema Example

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "title": "Partner enrollment intake",
  "type": "object",
  "additionalProperties": false,
  "required": [
    "sourceStudentRef",
    "tenantRef",
    "courseRef",
    "displayName"
  ],
  "properties": {
    "sourceStudentRef": { "type": "string", "minLength": 1 },
    "tenantRef": { "type": "string", "minLength": 1 },
    "courseRef": { "type": "string", "minLength": 1 },
    "displayName": { "type": "string", "minLength": 1 },
    "contactEmail": { "type": ["string", "null"], "maxLength": 254 }
  }
}
```

This schema **does not prove the email was validly collected**, does not verify the email belongs to the right person, and does not replace backend tenant authorization. In real products, receiving/transferring fields also depends on purpose and processing conditions.

## 23. Staging and Quarantine: For Inspection, Not Hoarding

A staging area can be useful **after a valid basis exists to receive and inspect**. Good design requires:

- Encryption and very narrow access rights;
- Default TTL and automated deletion/return mechanisms;
- No direct connections to CRM, AI, or warehouse;
- Logging **minimal metadata** instead of full payloads;
- Separating production/data-science accounts from inspection zones;
- Never putting real files in tickets/chat or on personal laptops;
- Procedures for wrong-source, wrong-person, over-fielded, or out-of-scope files;
- Evidence of status and inspection results.

**Quarantine is not a solution for holding a dataset with unclear conditions indefinitely.** If a source is rejected, handle the received copy per workflow and applicable obligations—never quietly convert it into a "test dataset."

## 24. SQL Example: Scoped Ingestion and Duplicate Prevention

PostgreSQL example illustrating **metadata recording** into an ingestion table after business/legal conditions are approved. Do not use SQL to unilaterally judge that a source is lawful.

```sql
-- Hypothetical table/keys. Do not write emails or sensitive data to audit.
INSERT INTO authorized_partner_imports (
    intake_id,
    partner_id,
    approved_tenant_id,
    approved_purpose_id,
    source_batch_id,
    schema_version,
    received_at,
    ingest_status
)
VALUES (
    :approved_intake_id,
    :authenticated_partner_id,
    :server_tenant_id,
    :approved_purpose_id,
    :source_batch_id,
    :schema_version,
    CURRENT_TIMESTAMP,
    'validated_for_ingestion'
)
ON CONFLICT (intake_id, source_batch_id)
DO NOTHING;
```

**Assumed conditions:** `intake_id` has a valid review record, partner token is authenticated, tenant and purpose originate from the server, and `source_batch_id` is not reused for different content. `ON CONFLICT DO NOTHING` helps limit duplicate imports but does not prove the entire pipeline is idempotent if downstream sinks already received data.

### 24.1. Do Not Use SQL to Force Everything onto One Person

When two records share an email, do not run `UPDATE accounts SET ... WHERE email = ...` without identity verification. Require source/tenant-scoped keys, evidence-backed mapping, and conflict handling—not guessed identity merging.

## 25. TypeScript Example: Default Deny Scope Expansion Intake Policy

The code below illustrates a **technical gate**: allowing through only when an authenticated backend decision exists and the payload matches the allowlist. It **does not create a legal basis** or human conclusion.

```ts
type ApprovedIntake = {
  intakeId: string;
  sourceOrgId: string;
  tenantId: string;
  approvedPurposeId: string;
  allowedFields: readonly string[];
  allowedDataClasses: readonly string[];
  policyVersion: number;
  reviewStatus: "approved" | "suspended" | "pending";
  expiresAt: number;
};

type InboundBatch = {
  authenticatedSourceOrgId: string;
  targetTenantId: string;
  purposeId: string;
  fieldNames: readonly string[];
  schemaVersion: string;
};

type Decision =
  | { allow: true; policyVersion: number }
  | { allow: false; reason: string };

function checkIntake(
  policy: ApprovedIntake,
  batch: InboundBatch,
  nowMs: number,
): Decision {
  if (policy.reviewStatus !== "approved") {
    return { allow: false, reason: "review_not_approved" };
  }
  if (nowMs >= policy.expiresAt) {
    return { allow: false, reason: "policy_expired" };
  }
  if (batch.authenticatedSourceOrgId !== policy.sourceOrgId) {
    return { allow: false, reason: "source_mismatch" };
  }
  if (batch.targetTenantId !== policy.tenantId) {
    return { allow: false, reason: "tenant_mismatch" };
  }
  if (batch.purposeId !== policy.approvedPurposeId) {
    return { allow: false, reason: "purpose_mismatch" };
  }
  const allowed = new Set(policy.allowedFields);
  if (batch.fieldNames.some((f) => !allowed.has(f))) {
    return { allow: false, reason: "unknown_or_unapproved_field" };
  }
  return { allow: true, policyVersion: policy.policyVersion };
}
```

**Limitations:**

- `ApprovedIntake` must be fetched from a signed/internally authorized registry, never submitted by the partner.
- `authenticatedSourceOrgId` must be verified via a trusted channel (e.g., appropriate mTLS/OAuth token), not just a name in JSON.
- `batch.fieldNames` must be extracted from a safely parsed payload, not just sender metadata.
- Does not yet check content, sensitive data types, size limits, consent/exception evidence, subject mapping, quality, schema version, and actual retention.
- Do not use `expiresAt` as a substitute for legal conditions, retention periods, or consent validity windows.
- Being "approved" for purpose A does not allow consumer B to use data for a new purpose.
- Processing conditions not requiring consent (if present and valid) still require assessment; never turn this gate into "if consent=true, allow all fields."

### 25.1. Illustrative Unit Tests

```ts
import { describe, expect, it } from "vitest";

const policy: ApprovedIntake = {
  intakeId: "INTAKE-001",
  sourceOrgId: "school-demo",
  tenantId: "tenant-A",
  approvedPurposeId: "course_enrollment",
  allowedFields: ["sourceStudentRef", "courseRef", "displayName"],
  allowedDataClasses: ["student_reference", "course_enrollment"],
  policyVersion: 4,
  reviewStatus: "approved",
  expiresAt: 2000000000000,
};

const valid: InboundBatch = {
  authenticatedSourceOrgId: "school-demo",
  targetTenantId: "tenant-A",
  purposeId: "course_enrollment",
  fieldNames: ["sourceStudentRef", "courseRef", "displayName"],
  schemaVersion: "v4",
};

describe("third-party intake checks", () => {
  it("rejects a new field not in the contract", () => {
    expect(checkIntake(policy, {
      ...valid,
      fieldNames: [...valid.fieldNames, "familyHealthNotes"],
    }, 1900000000000)).toEqual({
      allow: false, reason: "unknown_or_unapproved_field",
    });
  });

  it("rejects cross-tenant or new-purpose imports", () => {
    expect(checkIntake(policy, {
      ...valid,
      targetTenantId: "tenant-B",
    }, 1900000000000)).toMatchObject({ allow: false });
    expect(checkIntake(policy, {
      ...valid,
      purposeId: "personalized_marketing",
    }, 1900000000000)).toMatchObject({ allow: false });
  });

  it("does not accept a suspended review", () => {
    expect(checkIntake({
      ...policy,
      reviewStatus: "suspended",
    }, valid, 1900000000000)).toEqual({
      allow: false, reason: "review_not_approved",
    });
  });
});
```

These tests verify only a **small slice of the technical gate**. End-to-end tests must confirm data reaches only the right sink, no extra fields appear in logs, nothing auto-shares to CRM, and rectification/erasure/restriction work under applicable rights.

## 26. Synchronizing Updates, Consent Withdrawal, and Rights After Receipt

A dataset permitted at time T may no longer be usable for the same activity at time T+1.

Example:

1. Partner school sends learner details for account provisioning.
2. Learner discovers an email error and requests rectification.
3. School fixes it at the source; platform must assess and execute per role.
4. A campaign or optional activity the learner consented to experiences a consent change/withdrawal.
5. Data remains in queues and processors; updating only the source without notifying destinations leaves activities running on stale state.

### 26.1. Rights Sync Contract

| Event | Impact to Evaluate |
| --- | --- |
| `SourceDataCorrected` | Update canonical record and necessary copies |
| `SubjectRightRequested` | Receive/verify, classify right and scope |
| `ConsentChanged` | Assess validity by purpose/basis; update points of use |
| `ProcessingRestricted` | Restrict pipelines within applicable scope |
| `ErasureApproved` | Delete/restrict/retention exception on corresponding destinations |
| `SourceDatasetRevoked` | Assess ongoing receipt/use rights, halt unsubstantiated flows |
| `PartnerContractEnded` | Close connections, return/delete data, and handle valid retention |

Event names are technical suggestions; do not use an event name to conclude law mandates deleting all data in every case. **Independent analysis of rights, purposes, and obligations is required.**

### 26.2. Stale State from Queues and Snapshots

A messaging job queued before consent withdrawal can run late; an old import can overwrite corrected status. Use **versions, effective timestamps, point-of-use checks, replay controls, and idempotency** to prevent resurrecting improper processing.

## 27. Subject Rights When Recipients Are Unknown

When a user asks "Where did you get my phone number?", avoid a vague answer like "from a partner." A provenance record enables:

- Identifying source/batch and receiving purpose;
- Providing info per statutory rights and applicable law;
- Verifying the record belongs to the right person before disclosure;
- Identifying the responsible party if data is wrong;
- Fulfilling access, copy, rectification, restriction, objection, withdrawal, or erasure when conditions are met;
- Forwarding requests to processors/relevant parties per roles;
- Not disclosing other subjects' data from the same file.

### 27.1. Beware Multi-Subject Files

A school sends a "Class Roster" containing names and emails of 40 learners. When A requests access, do not export the entire CSV back to A. Identify only data about A and permissible related information; account for others' data, security, and response format.

### 27.2. Missing Provenance Is a Gap to Remediate

If a batch's source is unknown, do not fill in "trusted partner source" in the audit log. Record **unresolved**, reduce/restrict processing when needed, investigate lawfully, and update controls. Being unable to prove the source differs from proving a valid source.

## 28. Retention, Backups, and Source Termination

Third-party sources commonly create extra copies:

- File received at portal;
- Staging/import table;
- Canonical record;
- Search index and cache;
- Analytics warehouse/feature store;
- Export files for support/BI;
- Queues, dead-letter queues, and logs;
- Backups/snapshots;
- Downstream receiving providers.

### 28.1. Lifecycle of a Data Batch

| Stage | Controls |
| --- | --- |
| Pre-receipt | Basis, purpose, schema, contract, retention |
| Receipt | Source auth, malware checks, quotas |
| Verification | Quality, provenance, tenant, and excess data |
| Use | Access control, purpose binding, notice, downstream controls |
| Sync | Rectify/withdraw/erase/restrict per conditions |
| Termination | Delete/return/restrict what must be handled; retain obliged parts |
| Backup/restore | Restore does not reintroduce out-of-scope rights-processed data |
| Audit | Minimal evidence, separate retention for evidence |

**Do not retain raw source files indefinitely just "for proof."** Evidence can be batch/schema/source/policy metadata and controlled confirmations rather than keeping every personal record. Conversely, do not destroy data required to be kept under valid obligations; evaluate each data category and purpose.

## 29. Cross-Border Transfers and Onward Recipients

An organization in Vietnam may receive data from overseas partners or process via foreign vendors/clouds. Check:

- Where subjects reside and which laws apply in scope;
- Who acts as provider, recipient, processor/independent controller;
- Storage, processing, backup, and remote support locations;
- Onward recipients/subprocessors and cross-border access permissions;
- Transfer conditions, dossiers, exceptions, or safeguards under applicable law;
- Transparency to subjects, rights, and coordination when needed;
- Request/erasure handling when contracts terminate.

**Do not infer from using TLS, "certified" data centers, or a DPA that all data transfer conditions are satisfied.** GDPR Chapter V and Vietnamese law have distinct mechanisms/conditions; specific dossiers or procedures must be assessed against actual operations.

## 30. Privacy Impact Assessment for Third-Party Sources

A structured assessment should be triggered when:

- Receiving a new dataset or previously unvetted source;
- Expanding from learning accounts to grades, health, children, or sensitive data;
- Buying broker data or conducting large-scale scraping;
- Combining data from multiple schools/partners to build unified profiles;
- Using source data to train AI or make decisions with significant impact;
- Adding processors, receiving controllers, or changing processing regions;
- Changing purposes, retention periods, or rights-fulfillment mechanisms;
- Data quality is poor yet affects scholarship/certificate eligibility;
- Provenance/consent cannot be proven or complaints have occurred.

In Vietnam, review obligations for a **Personal Data Processing Impact Assessment dossier** under Law 91/2025 and Decree 356/2025 where applicable. Under GDPR, evaluate **DPIA requirements under Article 35** when processing is likely to result in high risk; do not treat the two procedures as identical.

### 30.1. Illustrative Risk Matrix

| Risk | Consequence to Subject | Mitigation |
| --- | --- | --- |
| Source cannot prove conditions | Data used without basis | Reject intake, source/evidence review |
| Undisclosed secondary purpose | Loss of control, unexpected ads | Purpose registry, notice, sink gates |
| Excess children's/sensitive data | Severe impact, increased exposure risk | Allowlists and case-specific safeguards |
| Mis-merged identity | Exposure of someone else's grades/account | Tenant-scoped identity, manual conflicts |
| Stale/inaccurate data | Inaccurate academic decisions | Source-of-truth, quality/correction flow |
| Unsynchronized consent withdrawal | Continued out-of-scope processing | Events/versions, point-of-use checks |
| Raw file copied widely | Uncontrolled copies | Upload portal, TTL, access limits |
| Vendor uncooperative on rights | Incomplete edit/deletion across targets | Contracts, evidence, and reconciliation |
| Backfill resurrects data | Rights requests rendered ineffective | Deletion/restriction registry, restore tests |

A risk table is insufficient without **owners, deadlines, evidence, and residual-risk decisions**.

## 31. Post-Connection Monitoring

Even approved integrations can drift: partners add columns, SDKs change payloads, schema versions mismatch, consent registries change, or sources expand audiences.

Monitor:

- Batch counts by source and purpose;
- Rejections due to out-of-allowlist fields;
- Out-of-tenant data and duplicate/unverified records;
- Changes in data types or sensitivity;
- Sources missing metadata or with expired legal reviews;
- Consent/status mismatches;
- Percentage of records with verifiable provenance;
- Rights requests untraceable to source;
- New recipients/regions or retention changes;
- Exception handling times and remediation evidence.

**Avoid using privacy monitoring to log extra personal content.** Favor metadata statistics, synthetic test data, permissioned sampling, and audit outcomes.

### 31.1. Connection Kill-Switch Rules

Have an owner and **pause/suspend** conditions upon detecting:

- A source sending data without valid conditions;
- Sensitive fields violating the contract;
- Provider sending data to an unreviewed recipient;
- Cross-tenant leakage;
- Loss of rights-fulfillment mechanisms within mandatory scope;
- Processing purpose changed while data flow keeps running;
- Critical evidence unverifiable and risk requires blocking per process.

Halt the necessary flow and preserve minimal evidence; never arbitrarily delete data needed for investigation or other obligations.

## 32. Third-Party Collection Test Matrix

| ID | Scenario | Expected Result |
| --- | --- | --- |
| THIRD-01 | Partner sends in-scope roster from approved source | Only approved fields enter appropriate sink |
| THIRD-02 | Missing provenance record | Do not ingest to production; open review |
| THIRD-03 | Contract exists but purpose unclear | Do not treat contract as lawful condition |
| THIRD-04 | CSV adds undeclared health column | Block field/batch, assess risk |
| THIRD-05 | Record has `consent=true` without version/scope | Do not allow processing on that flag alone |
| THIRD-06 | Consent for Seminar A used to market Course B | Block purpose mismatch, separate review |
| THIRD-07 | Subject withdrew consent for target purpose | Apply effective state |
| THIRD-08 | Source shares under statutory exception | Assess exact conditions/limits, do not fake consent requirement if inapplicable |
| THIRD-09 | Silence marked `agreed` by source | Do not recognize as valid consent |
| THIRD-10 | Partner supplies children's data | Check protective conditions and representative authority |
| THIRD-11 | File contains DOB/grades unneeded for enrollment | Minimize at source, do not import excess fields |
| THIRD-12 | One batch mixes two tenants | Reject/split per approved process; no cross-import |
| THIRD-13 | Two learners share same email | Do not auto-merge identities |
| THIRD-14 | Old email reassigned to a new person | Verify freshness and authoritative source |
| THIRD-15 | Score from partner conflicts with certifier source | Record conflict, require reconciliation |
| THIRD-16 | Free-text notes contain third-party info | Do not dump entire note into learner profile |
| THIRD-17 | Partner API token spoofed | Reject unauthenticated source |
| THIRD-18 | Webhook repeats same batch | No duplicate rows/unneeded copies |
| THIRD-19 | Expired webhook replay | Detect timestamp/nonce/signature where applicable |
| THIRD-20 | API fetches only first page, drops rest | Mark partial status, do not declare sync complete |
| THIRD-21 | New schema version adds field | Gate requires prior review |
| THIRD-22 | Worker switches purpose from enrollment to CRM | Server-side policy blocks |
| THIRD-23 | New consumer reads source topic without review | ACL/purpose policy blocks |
| THIRD-24 | Data sent via vendor with unclear region | Require assessment of location/relevant transfers |
| THIRD-25 | Import enters staging with no TTL | Retention test fails |
| THIRD-26 | Full payload logged in error log | Limit logs/redaction before emission |
| THIRD-27 | Public directory used to buy leads | Check source/purpose/conditions, not valid by default |
| THIRD-28 | Data broker does not know original source | Keep out of production, review/drop source |
| THIRD-29 | Subject asks where phone number came from | Trace provenance and reply within scope |
| THIRD-30 | Access request for one learner | Do not export entire class roster |
| THIRD-31 | Subject updates email at source | Sync per responsibility, do not overwrite with old email |
| THIRD-32 | Source updates consent, queue not yet updated | Point-of-use guard checks current valid state |
| THIRD-33 | Erasure completed at source but remains in CRM | Reconcile applicable sinks before concluding |
| THIRD-34 | Backup restore resurrects erased/restricted data | Restore applies post-snapshot rights rules |
| THIRD-35 | Sender reports "deletion request sent" | Do not confuse with recipient completion |
| THIRD-36 | Processor and independent controller roles conflated | Accurately review each party's responsibilities |
| THIRD-37 | Vendor contract terminates | Close endpoints, return/delete/retain per conditions |
| THIRD-38 | GDPR Art. 14 applies without source in notice | Flag missing info and delivery timing |
| THIRD-39 | New purpose approved but old file lacks suitable source | Reassess ongoing usability, do not infer expansion |
| THIRD-40 | Unit tests pass yet network shows out-of-scope sharing | Runtime test fails; block and remediate |
| THIRD-41 | Partner sends wrong checksum or corrupted file | Reject, investigate rather than guessing fixes |
| THIRD-42 | Recipient cannot look up records by subject ID on request | Require mapping/rights solution pre-launch |
| THIRD-43 | Data warehouse holds only pseudonyms | Assess linkability, do not assume anonymous |
| THIRD-44 | Data content trained into AI for another purpose | Block/assess dataflow, vendor, and rights separately |
| THIRD-45 | Batch has duplicates but idempotency keys on email | Fix dedupe by source/batch/tenant and version |
| THIRD-46 | Org accepts unqualified file and leaves in "permanent quarantine" | Reject unconditioned intake practice |
| THIRD-47 | Rights request spans multi-party data | Coordinate per roles, do not expose others |
| THIRD-48 | Report claims 100% batch success while 1 source lacks provenance | Do not declare full compliance; fix blind spot |

**How to execute:** test using synthetic data and mock tenants, documenting preconditions, policy/version, expected sink, runtime flow, evidence, and remediation steps. An HTTP 200 code or valid CSV parse **does not prove lawful intake**.

## 33. Case Study: School Sends Learner Roster to Provision a Refresher Course

### 33.1. Context

School X contracts with online learning platform A for a skills course. The school sends a file containing:

- `schoolStudentId`;
- Full name, email, and phone number;
- Full date of birth;
- Prior-year subject grades;
- Notes on health and family circumstances;
- A column "shared consent = YES."

The platform's primary business need: **create accounts, enroll in the course, send schedule notices, and issue certificates**. Marketing wants to use phone/email to send promo offers. The Data Team wants to join grades with ad profiles to predict future course purchases.

### 33.2. Properly Scoped Analysis

| Element | Question | Proposed Decision for Assessment |
| --- | --- | --- |
| Role | Does A process under X's instructions or decide its own purposes? | Differentiate per activity; do not lump together |
| Enrollment purpose | Which fields are needed? | Only school-scoped ID, name/email if truly needed |
| Date of birth | Is age or full date needed? | Do not accept full DOB without need/conditions |
| Prior-year grades | Needed to provision a skills-course account? | Do not transmit for enrollment purpose |
| Health notes | Sensitive data? | Do not send by default; evaluate separately if needed |
| Consent = YES | Who consented, to what, when? | Insufficient evidence; verify proper proof/exceptions |
| Marketing | Separate purpose? | Do not use by default from imported file |
| AI/analytics | Detailed personal data needed? | Separate purpose, use mock/synthetic data for testing |
| Notice | Do learners know who receives data? | Verify transparency/rights channels per law |
| Lifecycle | When course ends, how is data handled? | Retention/rights per purpose and contract |

### 33.3. Improved Design

1. X receives a **schema** containing only course-serving fields, plus purpose and tenant.
2. Both parties define roles, transfer–receipt conditions, and required evidence.
3. A builds an intake gate and **does not grant Marketing read access to raw imports**.
4. If the file has health or out-of-program fields, block/exclude from import and record proper handling.
5. Records carry provenance, keyed by source and tenant; no auto-merging by email.
6. Subject notices and rights channels are organized per truly applicable law.
7. Email vendor (if used) receives only necessary fields under corresponding obligations.
8. Marketing/AI data is added only upon **separate assessment and conditions**.
9. X and A maintain sync workflows for rectification, choice changes, restriction, and erasure/retention per responsibilities.
10. Runtime, backup/restore, and end-of-course reconciliation tests are in place.

### 33.4. When Can Intake Be Declared Ready?

**Not** when the file "imports without errors." Evidence is needed that **source, purpose, roles, processing conditions, schema, destinations, notices, rights, and retention** were reviewed and mandatory gates passed. New purposes like ads or AI must not "piggyback" on the enrollment decision.

## 34. Anti-Patterns to Avoid

| Anti-Pattern | Consequence | Replace With |
| --- | --- | --- |
| "Partner sent it so it's permitted" | Ignores provenance and intake rights | Provenance and legal/purpose review |
| "Having a DPA means we can market" | Confuses processor with controller/purposes | Role separation and per-activity review |
| "Partner asked consent somewhere" | Unknown scope/timing | Consent evidence if relying on that basis |
| "Consent=true suffices" | Easily forged/stale or lacks purpose | Notice version, scope, status, mapping |
| "Public data is exempt from governance" | Collected and reused out of context | Purpose/condition/notice analysis |
| "Purchased clean data is anonymous" | May remain linkable to individuals | Identifiability and technical assessment |
| "Take everything just in case" | Overcollection and retention | Schema allowlist at source |
| "Quarantine permits any handling" | Holding data without basis | Pre-intake checks; TTL when permitted |
| "Encrypted file isn't personal data" | Ignores obligations and rights | Proper classification, data minimization |
| "Email is a unique ID" | Mis-merging people and cross-tenant leaks | Scoped ID, verified mapping |
| "Imported files can stay forever" | Unbounded copies and exposure | Retention/return/delete policy |
| "Fixing the main table is enough" | Cache/warehouse/vendors stay wrong | Data lineage and reconciliation |
| "Turning off UI consent toggle suffices" | Queues/workers keep using data | Policy enforcement at point of use |
| "Vendor acknowledged = deleted" | Wrong status conclusion | Verification and reconciliation |
| "GDPR Art. 14 applies identically everywhere" | Confuses legal frameworks | Map applicable law and conditions |
| "Check only schema validity" | Lacks lawfulness and fairness | Multi-layer intake gate |

## 35. Checklist Before Third-Party Data Collection

- [ ] Identify activity type and data flow direction: from which source, to which organization.
- [ ] Verify original provenance and transfer chain to the required depth.
- [ ] Delineate controller/processor/independent controller and recipient roles.
- [ ] Separately assess conditions for **sender to share** and **receiver to collect/process**.
- [ ] Define specific purpose, necessity, and distinction from source purpose.
- [ ] Verify appropriately scoped consent or statutory exceptions/other bases where applicable, without guessing.
- [ ] Provide subject information per law, data source, and contact channels.
- [ ] Perform additional assessment for sensitive data, children, and vulnerable groups where relevant.
- [ ] Request only necessary fields; enforce schema allowlist and reject new columns.
- [ ] Maintain data contract, source ID, tenant ID, version, and provenance.
- [ ] Check accuracy, freshness, identity linkage, and duplicate records.
- [ ] Secure transmission channel with source auth, authorization, encryption, and replay protection where suitable.
- [ ] Keep out-of-scope data out of logs, tickets, laptops, and analytics stores.
- [ ] Staging/quarantine operates only when valid, with narrow permissions and TTL.
- [ ] Downstream destinations approved per purpose; no auto-opening to CRM/AI.
- [ ] Support access, rectification, restriction, objection, withdrawal, and erasure/retention per conditions.
- [ ] Contracts with sources/vendors cover cooperation, incidents, retention, and onward transfers.
- [ ] Review storage locations, regions, backups, and cross-border data where relevant.
- [ ] Able to trace a record backward from a rights request to its source/batch.
- [ ] Events/versions synchronize rights and data changes downstream.
- [ ] Runbook exists for unknown sources, missing evidence, or out-of-scope payloads.
- [ ] Privacy risk assessment / impact dossier exists when law or risk requires.
- [ ] Runtime monitoring detects schema drift, new recipients, and purpose misuse.
- [ ] Exceptions and uncertainties have owners, status, and decisions pre-launch.
- [ ] Tests cover cross-tenant, unknown fields, consent scope, vendors, restore, and DSAR.

## 36. Self-Check Questions and Exercises

### Questions

1. What is the difference between direct collection and third-party collection? Why can't you inspect only the recipient's form?
2. Does a contract between a school and a platform automatically allow using the learner roster for advertising?
3. What does Article 11 of Law 91/2025/QH15 require for personal data collection, and are there statutory exceptions?
4. Why does a `consent=true` column fail to fully prove data usage rights?
5. In GDPR, how does Article 14 differ from Article 13 regarding data source?
6. When GDPR Article 14 applies, what are the baseline timeframe and communication/disclosure triggers?
7. Why does data being public on a website not automatically mean it can be used to buy/sell lists?
8. Distinguish a processor from an independent controller at a service receiving data from a school.
9. Which provenance metadata helps locate the source when a learner asks "Where did you get my phone number?"
10. A record matches the schema format yet has outdated exam scores. What type of error is this?
11. Why is restricting fields in the schema better than ingesting everything and deleting later?
12. Does quarantine automatically authorize storing data that lacks valid collection conditions?
13. Why must tenant scope be checked when importing class rosters from two schools?
14. A learner withdraws marketing consent after a job is already queued. What mechanism protects at point of use?
15. What must be examined when partner data is fed into AI or a feature store?
16. Why is deleting from the import table insufficient if warehouse and backups still hold data?
17. Should valid accounting records be deleted automatically when a user only asks to stop receiving ads?
18. Name three risks of using a data broker whose original source cannot be verified.
19. How can proper evidence be designed without retaining entire personal records in audit logs?
20. When a provider contract ends, which systems and recipients must be reviewed?

### Practical Exercise

Platform A is preparing to receive data from **two partner schools**, an examination provider, and a CRM vendor. Proposed data includes:

- Enrollment roster with `externalStudentId`, name, email, date of birth, phone number;
- Exam scores and certificate codes;
- Advisor notes, possibly containing health info;
- CRM leads with a `consent=true` column lacking notice version;
- A warehouse containing pseudonymous IDs linked to learning activity.

Marketing wants to run ads immediately, Data wants to load everything into one store to test predictive models, while Product only needs to provision accounts for one course.

Perform the following:

1. Draw a **source → intake → validation → target systems** diagram showing data direction and each party's role.
2. Build a table of **source → data class → original purpose → receiving purpose → lawful assessment → owner**.
3. Separate three purposes: course operations, achievement verification, and ads/AI; indicate minimal fields for each.
4. List evidence to request from the schools/CRM regarding source, notice, consent, or other conditions.
5. Design a data contract permitting only appropriate fields and blocking unapproved health columns.
6. Define an identity mapping workflow when two users share an email or one user has two IDs.
7. Diagram workflows for email rectification, consent withdrawal, and erasure requests across relevant destinations.
8. Write at least **eight test cases**, including wrong tenant, spoofed source, marketing purpose, GDPR Article 14 where applicable, duplicate batch, sensitive data, unresponsive vendor, and restore.
9. Design minimal provenance evidence, import file retention limits, and audit structure.
10. State conditions for **bounded acceptance**, **hold**, or **full batch rejection** when evidence is insufficient.
11. Draft a short notice for learners explaining why the platform holds their data, how to contact, and usage scope.
12. Propose one *Privacy by Design* change preventing a newly connected source from automatically becoming available to all consumers.

**Evaluation Criteria:** Solutions must demonstrate **provenance and purpose are proven, data is minimized pre-collection, subjects are informed with rights mechanisms, recipients are clearly bounded, subsequent processing is enforced, and verifiable evidence exists**.

## 37. Key Takeaways and Reference Sources

- **Third-party collection is still personal data processing.** Already receiving a file cannot be treated as proof of permission to use it.
- **Both directions must be assessed:** the source's right to transfer and the recipient's right to receive/use further.
- **Provenance, purpose, and roles matter more than a "trusted partner" label.** Having a contract is not enough for new purposes.
- **Consent does not carry unlimited rights.** When relying on consent, require evidence of purpose, parties, timing, and active status.
- **For Vietnam, Articles 9, 11, and 15 of Law 91/2025/QH15 are key starting points** to examine consent, collection, and data provision.
- **For GDPR, Article 14 imposes specific information obligations** when not collected from the subject, per prescribed timeframes and exceptions.
- **Public does not mean free to reuse.** Data brokers and public-source data require independent review.
- **Minimizing data at the source and attaching provenance from the start** reduces quality, sharing, and rights-fulfillment risks.
- **Quarantine is not a legal license; encryption does not strip data of its personal nature.**
- **Verification must span downstream:** CRM, queues, analytics, AI, processors, backups, and restores.

**Legal and Guidance References:**

1. [Personal Data Protection Law No. 91/2025/QH15](https://vanban.chinhphu.vn/?docid=214590&pageid=27160) — especially Article 9 (consent), Article 11 (collection, analysis, synthesis), Article 15 (provision of data), and Article 19 (cases processed without consent).
2. [Decree 356/2025/NĐ-CP](https://vanban.chinhphu.vn/?docid=216387&pageid=27160) — implementing regulations for the Personal Data Protection Law.
3. [GDPR — Regulation (EU) 2016/679](https://eur-lex.europa.eu/eli/reg/2016/679/oj/eng/) — especially Articles 5, 6, 9, 12–14, 26, 28, 30, 35, and Chapter V.
4. [European Data Protection Board — Transparency guidelines](https://www.edpb.europa.eu/our-work-tools/general-guidance/gdpr-guidelines-recommendations-best-practices_en) — official guidelines and instruments relating to information obligations, fairness, and sharing.
5. [NIST Privacy Framework](https://www.nist.gov/privacy-framework) — system- and lifecycle-based privacy risk management framework.

This is educational/design content and **does not replace legal assessment for specific sources, activities, or providers**. In real deployments, verify current enactments, party authorities, category-specific conditions, and sectoral obligations.

Ask yourself before clicking "Import": **"If tomorrow a learner asks why we hold their data, can we prove the source, purpose, processing conditions, recipients, and how to exercise rights without guessing?"**
