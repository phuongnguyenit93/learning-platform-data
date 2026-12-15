# Responsibilities of Legal and Compliance

A learning platform plans to add an AI course recommendation feature. Engineering expects to use lesson viewing history, login timestamps, quiz results, and workplace department info. Product says: **“Ask Legal to approve the privacy policy, and we will build the rest.”** Legal replies that the purpose, processing basis, AI vendor role, and impact on learners must be established first. Compliance additionally asks who will verify that the live system enforces approved conditions after launch.

This scenario shows that **Legal and Compliance are not merely a sign-off desk before release**. They hold distinct yet tightly coordinated responsibilities to translate privacy requirements into governance rules, grounded decisions, execution evidence, and monitoring mechanisms across the entire data lifecycle.

This lesson belongs to the **Roles and responsibilities** chapter of module **SECURITY_DATA_PROTECTION_PRIVACY**. Within the scope of learning privacy protection from purpose specification, collection minimization, transparent notice, subject rights, *Privacy by Design*, sharing, retention, deletion, and impact assessment, it clarifies **what Legal does, what Compliance does, who they partner with, what outputs are required, and when decisions must escalate**.

> **Legal boundary:** The structure of Legal, Compliance, DPO/data protection officers, decision rights, and compliance obligations varies by applicable law, sector, size, and organizational role. No single org chart or statute fits every country. Examples, deadlines, and record templates below are illustrative; real decisions must rely on effective regulations, processing context, and defined authority.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **Legal** and **Compliance** functions within a personal data protection program.
2. Explain the distinct roles of the **DPO/privacy focal point**, processing purpose deciders, vendors, security, and implementation teams.
3. Define Legal/Compliance duties at each stage: feature proposal, basis identification, design, implementation, operations, rights handling, retention, and deletion.
4. Design a product change review process with **inputs, decision gates, release conditions, owners, and evidence**.
5. Build RACI matrices, purpose–basis dossiers, obligation registers, risk registers, deviation reports, and remediation plans.
6. Distinguish **legal assessment**, **operational compliance checking**, **independent oversight**, and **risk-acceptance decisions**.
7. Analyze scenarios where a learning platform shares data with AI, exports engagement scores to HR, and handles deletion requests.

## 2. Why Separate Legal and Compliance Clearly?

### 2.1. Legal Focuses on Interpreting and Applying Regulations

The **Legal** team typically helps establish:

- Which laws, regulations, contractual duties, and regulatory guidance actually apply.
- Roles of the organization and parties in each processing activity.
- Which purposes and **processing bases** are appropriate, with what conditions, limits, and evidence.
- Obligations regarding notice, choice, subject rights execution, retention, deletion, sharing, and transfers.
- When impact assessments, consultations, or notifications to authorities are required under applicable rules.
- Terms with vendors, customers, partners, and liabilities during disputes or incidents.
- Uncertainties needing research, specialist opinions, or escalation to authorized decision-makers.

**Legal’s output** is not merely an “OK,” but a scoped analysis with conditions, exceptions, legal risks, and required implementation paths.

### 2.2. Compliance Focuses on Making Obligations Executable and Verifiable

The **Compliance** team typically designs or coordinates:

- Obligation registers, policies, standards, and internal controls.
- Change intake workflows, pre-release reviews, and post-release checks.
- Evidence catalogs: who approved, who implemented, what was tested, and results.
- Training, internal communications, and accountability assignment.
- Control monitoring, sample testing, deviation detection, and opening corrective actions.
- Compliance metrics, action deadlines, governance reporting, and escalations.
- Readiness for internal or external audits and inspections.

**Compliance’s output** is the ability to answer: “Which controls implement the requirement, are they working, who owns them, and where is the evidence?”

### 2.3. Neither Can Fully Replace the Other

| Question | What Legal Leads | What Compliance Leads |
| --- | --- | --- |
| Which rules apply? | Analyze laws, roles, and scope. | Map identified obligations into registers and tracking mechanisms. |
| Which data may a feature process? | Assess bases, boundaries, and conditions. | Verify conditions are implemented and tested. |
| What must the privacy notice state? | Check statutory duties and legal accuracy. | Manage versions, approvals, display timing, and evidence. |
| Which terms must vendor contracts contain? | Draft/review legal liabilities and conditions. | Track assessment requirements, re-checks, and execution evidence. |
| Does a deletion request have exceptions? | Evaluate rights and retention duties. | Track workflows, delete tasks, verification, replies, and deadlines. |
| Did an operational control fail? | Assess resulting legal obligations/consequences. | Log findings, assign owners, track fixes, and retest. |

Team names vary; in small organizations one person may hold both duties. **Dual-hatting does not remove the need to separate duties, approval authority, and independent checking where required.**

## 3. An Organization’s Legal Role Differs From Department Names

Having a “Legal” department does not automatically make an organization the controller of all data it receives. Establish the **actual roles of legal entities and processors** under applicable legal frameworks.

### 3.1. Entities Deciding Purposes and Means of Processing

In some legal systems, distinctions analogous to **controller** and **processor** apply. For instance, the party deciding purposes and essential means bears different duties from one processing on instructions. Multiple parties may also decide jointly, or a vendor may process for its own purposes.

Legal must work with business/engineering to determine:

1. Who decides **why** data is used?
2. Who decides **essential means**?
3. Who merely processes on instructions and within what scope?
4. Which parties establish new independent purposes?
5. Who handles notices, rights intake, recipient management, and transfer checks?

**Never infer roles solely from contract wording** if real behavior differs. Nor treat controller/processor terms from one legal regime as mandatory labels everywhere.

### 3.2. Legal Does Not “Own” All Data

Product owners decide features within authority; data owners manage source data; engineering runs infrastructure; security manages many controls; leadership holds accountability for delegated decisions.

Legal helps define **legal boundaries**, yet rarely holds permission or capability to inspect every API payload. Compliance monitors controls, yet does not rewrite backend logic unless assigned and verified properly.

### 3.3. DPO or Data Protection Focal Point Requires Separate Consideration

Some rules require or encourage appointing a **DPO (Data Protection Officer)** or equivalent role with specific tasks and independence criteria. A DPO does not automatically equate to the head of Legal, Compliance, or CISO.

Points to examine under applicable law:

- Whether designation is mandatory; who qualifies?
- Advisory, oversight, training, and regulator/subject liaison tasks.
- How specialist independence, freedom from conflicts of interest, and resources are protected.
- Whether engaged early in data-related decisions.
- How advisory/oversight differs from **the organization’s responsibility for compliant processing**.

**Never use a DPO as an “indemnity signer”** to ship activities lacking required conditions.

## 4. Three Lines of Accountability to Distinguish

A useful governance model distinguishes:

1. **Activity owners and control executors:** product owners, business units, engineering, data owners, vendors by role.
2. **Requirement setters and compliance monitors:** legal, compliance, privacy office, or DPO within mandate.
3. **Independent assurance:** internal audit or functions tasked with independent verification where fitting.

This is a reference organizational model, **not a mandated rigid “three lines” blueprint**. Actual responsibilities and independence levels must be defined by the organization and applicable law.

### 4.1. Why Not Let Implementers Self-Certify Everything?

A dev team might code consent withdrawal and self-declare “fully compliant” without testing queues, partners, or restores. Bias and blind spots grow if **no separate reviewer examines real evidence and actual purposes**.

### 4.2. Who Decides Residual Risk Acceptance?

Legal states legal conditions; privacy/compliance evaluates control effectiveness; product owners state needs; authorized governance leaders decide per policies and delegation. **No one may “accept” non-compliance with a mandatory obligation merely due to schedule pressure.**

If bases remain unverified or risks exceed allowed thresholds, it may be necessary to **halt, narrow, or delay deployment** and escalate for further review.

## 5. Work Across the Entire Data Lifecycle

| Stage | Legal Responsibility | Compliance Responsibility | Primary Executor |
| --- | --- | --- | --- |
| Purpose specification | Analyze purpose conditions and bases. | Ensure purpose dossier and approval gate exist. | Product, business, data owner. |
| Collection design | Evaluate required info, conditions, sensitive data. | Track minimization/schema controls. | UX, frontend, backend. |
| Notice/choice | Check notice and consent duties where applicable. | Check versions, placement, evidence, and choice states. | UX/content, engineering. |
| Use and analytics | Check for new purposes, inferences, automated decisions. | Monitor changes, policy gates, and testing. | Product, analytics, AI team. |
| Sharing/partners | Review roles, agreements, transfers, onward use. | Manage vendor lifecycle, evidence, and drift detection. | Procurement, vendor manager, engineering. |
| Rights fulfillment | Interpret rights/exceptions, statutory deadline calculation. | Operate SLAs, track statuses, and verify. | DSAR team, support, engineering. |
| Retention/deletion | Evaluate lifetimes, legal holds, erasure rights. | Monitor retention register, jobs, restore tests, exceptions. | Data, SRE, operations. |
| Risk/incidents | Assess legal duties and statutory notifications. | Track incidents, fixes, reporting, and lessons. | Security/incident response, business. |
| Periodic review | Monitor legal changes and new interpretations. | Audit controls, evidence, KPIs. | Control owners. |

Legal need not manually clear every routine transaction. The aim is **defining stable rules**, clear escalation triggers, and trustworthy oversight.

## 6. Building an Obligation Register and Applicable Law Map

### 6.1. Start From Concrete Activities

Before writing “we comply with all personal data laws,” establish:

- What services does the organization provide, and to which groups?
- Where is data collected, from whom, and where does it go?
- Does the organization decide purposes or process on another party’s instructions?
- Is children’s, employee, health, or heightened-protection data involved?
- Are there vendors, affiliates, or cross-jurisdiction data transfers?
- Which behaviors generate decisions significantly affecting individuals?
- How are notice, choice, proof, deadline, and subject rights obligations triggered?

**Applicable law should not be inferred solely from server location**, as roles, subjects, markets, relationships, and other legal factors may apply.

### 6.2. Obligation Register

| Field | Meaning |
| --- | --- |
| Obligation ID | Stable reference for an identified requirement. |
| Regulatory source & version | Effective law/basis plus update history. |
| Applicable scope | Legal entity, region, activity, subject category, data. |
| Required action | Obligation translated into concrete actionable requirement. |
| Conditions/exceptions | Triggers, exemptions, assessment criteria. |
| Legal owner | Person accountable for maintaining interpretation. |
| Control owner | Team executing corresponding operations. |
| Evidence | Artifacts, logs, tests, decisions, replies, or matching records. |
| Review frequency | Periodic or upon legal/feature/recipient changes. |
| Status | Assessed, pending implementation, active, non-conforming, needs review. |

### 6.3. Do Not Mistake Article Numbers for Working Controls

An obligation register saying “must notify appropriately” is only step one. Compliance must trace through to **product notice placement, copy version, network test results, and real user access**.

A “green tick” in an obligation spreadsheet unattached to execution evidence creates **false compliance assurance**.

### 6.4. Managing Legal Changes

Legal needs a mechanism to intake and assess changes in laws, guidelines, standard contracts, or interpretations. Compliance must identify **which rules, systems, and owners** must update, set internal deadlines, verify rollout, and document gaps when unapplied.

Never treat the website policy’s “last updated” date as proof that all systems updated.

## 7. Validating Purpose, Processing Basis, and Necessity

### 7.1. An Activity Cannot Share One “Company-Wide” Basis

For example, the same learner email might serve:

- Account authentication.
- Necessary course notifications.
- Newsletters promoting new courses.
- Ad audience creation.
- Linking study history to workplace attendance scores.

These are **purposes potentially carrying distinct conditions and bases**. Legal defines per-activity assessment rules; compliance ensures records are not replaced by a generic `consented=true` flag.

### 7.2. Questions to Record

1. Is the purpose concrete enough, or merely “improve experience”?
2. Which data is genuinely required for the intended outcome?
3. Which processing basis applies and which conditions must be met?
4. If consent-based, is choice genuine, granular, easy to withdraw, and properly evidenced?
5. If another basis applies, how are related obligations and rights assessed?
6. Is sensitive data, children’s data, employee data, or power imbalance present?
7. Are there indirect sources or third parties inside uploaded documents?
8. Does data reuse create a new purpose beyond original scope?
9. Is there a **zero-collection or lower-data option** achieving the goal?
10. Who owns re-review if the product changes purpose?

### 7.3. Do Not Push Everything Into Asking Consent

A checkbox cannot replace evaluating necessity, accuracy, rights, retention, and impact. Conversely, not every activity must rest on consent. Legal and compliance must help products **rely on substantive bases**, not whichever basis seems fastest to ship.

### 7.4. Assessment Dossiers Must Tie to Live Data

Store:

- Activity ID and version.
- Reviewed basis/conditions.
- Actual data fields and sources.
- Processing flows, recipients, consequences.
- Notice, rights, and choice conditions.
- Retention/deletion rules.
- Reasoning, participants, and unresolved items.

Dossiers must update when **APIs, SDKs, data sources, partners, or purposes** change—not only when legal copy gets edited.

## 8. Transparent Notices and Consent Management

### 8.1. Legal Defines Disclosure Conditions

Legal reviews what must be disclosed, when, where, and to whom under regulations—covering controller identity, purposes, data types, bases, recipients, retention/criteria, rights, and contact channels.

Do not review only a generic policy page; **collection moments can live in forms, SDKs, APIs, devices, and indirect flows**.

### 8.2. Compliance Checks Consistency and Execution

Useful evidence includes:

- Notice versions and effective dates.
- Notice placement in signup, file upload, and feature opt-in flows.
- Accessibility/comprehension tests and supported languages.
- Cross-checking copy against payloads, vendors, SDKs, and metadata.
- Managing choices, evidence, and withdrawal when consent is required.
- Reassessment triggers when new purposes or recipients appear.

### 8.3. Do Not Let Legalese Hide Reality

Saying “we process under appropriate interests to optimize operations” fails to tell learners whether video watch history scores employee performance.

Legal ensures **accurate wording**, yet must partner with UX/content for **plain language matching reality**. Compliance tests whether users see and grasp disclosures in context.

### 8.4. Children and Representatives

If services involve children, examine age/capacity thresholds, who holds representative authority, consent scope, children’s rights, and proportional verification. **Never apply one age threshold to all jurisdictions or assume any self-declared “parent” holds unlimited authority.**

## 9. Data Subject Rights: From Interpretation to Execution

### 9.1. Role of Legal

Legal defines which rights apply to requests, conditions, exceptions, deadlines, deadline counting, and required explanation content—paying close attention to:

- Access requests containing third-party data.
- Rectifying inferred data or decision-impacting profiles.
- Deletion when part of the data carries retention obligations.
- Objecting to marketing or other activities per basis.
- Withdrawing consent when processing genuinely relies on that basis.
- Requests from representatives, children, or non-account holders.
- Multiple rights in one message or disputed rights.

### 9.2. Role of Compliance

Compliance organizes or oversees the workflow:

1. Recognize requests across appropriate channels.
2. Log **actual receipt time**, not just ticket creation date.
3. Verify proportionally, avoiding default collection of sensitive IDs.
4. Classify rights and scope per purpose/data.
5. Calculate deadlines using assessed statutory rules.
6. Assign source lookup, execution, and recipient coordination.
7. Monitor statuses, dependencies, and pre-deadline alerts.
8. Verify system changes and prepare factual replies.
9. Retain minimal evidence with restricted access and expiry schedules.

**“Pending verification” or “awaiting vendor” statuses do not automatically pause statutory clocks.** Each event’s effect on deadlines must match applicable regulations.

### 9.3. Do Not Merely Close Tickets

A deletion request can span tasks in databases, caches, search indexes, warehouses, queues, and partners. A system returning `HTTP 202 Accepted` may only mean **task queued**, not deleted.

Compliance requires evidence of **verified execution within decision scope**, not just UI statuses.

### 9.4. Responsibility Split Pattern

| Step | Primary Team | How Legal/Compliance Participates |
| --- | --- | --- |
| Intake | DSR/support | Compliance sets timestamping, routing, and deadline rules. |
| Verification | Support/security | Legal checks representative authority/exceptions as needed; compliance audits collection level. |
| Rights assessment | Privacy/legal | Legal defines conditions, exceptions, and authorized decisions. |
| Locate data | Data owner/engineering | Compliance verifies inventory and completeness evidence. |
| Execution | Engineering/vendor | Compliance tracks tasks; legal handles complex cases. |
| Verification | QA/DSR/privacy | Compliance verifies scope; legal reviews complex reply wording. |
| Response | DSR/support | Legal checks mandatory disclosures; compliance tracks deadlines and trails. |

## 10. Contracts, Vendors, and Data Transfers

### 10.1. Why Is Vendor Management a Shared Duty?

A SaaS vendor may receive emails, study history, assignments, tokens, logs, and inferred data. **A solid contract paired with an API leaking extra fields** still creates risk. Conversely, strong TLS and permissions do not settle the recipient’s usage purpose and legal role.

### 10.2. Legal Must Clarify

- Does the recipient actually process on instructions or define its own purposes?
- Which data types, purposes, operations, durations, and locations are permitted?
- Security, rights-support, retention/deletion, and contract-exit obligations.
- Are subprocessors or onward recipients allowed, under what conditions?
- Are there cross-jurisdiction transfers, and what mechanisms/conditions apply?
- Notification, coordination, and liability terms during incidents.
- Which audit rights or evidence are needed for live operations.

Never equate “DPA signed” with “all flows compliant.” Terms must **align with real services, roles, data, and applicable duties**.

### 10.3. Compliance Must Monitor

- Register of vendors, contract owners, services, and received data.
- Pre-connection vetting status and mandatory completion conditions.
- Authorized sources, endpoints, or SKUs permitted to transmit data.
- Periodic review findings, recipient policy updates, subprocessors.
- Workflows to pass rights requests, halt processing, or delete/return data.
- Scoped completion confirmations, not just “request acknowledged.”
- Contract expiration, renewal, or offboarding tasks remaining.

### 10.4. Cross-Border Data Transfers

Never conclude an activity is lawful or unlawful merely from vendor name or server location. Legal must evaluate **applicable law, transfer types, party roles, and transfer conditions**, while compliance verifies safeguards are deployed and active.

When a vendor adds a processing region or new subprocessor, fire an appropriate **review trigger**, rather than waiting for annual audits if impact is significant.

## 11. Retention Limits, Deletion, and Retention Exceptions

### 11.1. Legal Defines Rationale and Limits for Retention

Foundational questions:

1. For which purpose is data kept?
2. Which obligation sets the duration or termination criteria?
3. Does the clock start at collection, course end, contract end, or another event?
4. Are there evidence-preservation duties or valid exceptions?
5. Which data can be erased or anonymized once the purpose ends?
6. Do individual erasure rights apply and what exceptions exist?
7. When an exception expires, who reviews and disposes of it?

Never apply one blanket day count across all data categories. **Multi-purpose data must have use bounded per purpose**, rather than keeping it long for one purpose and continuing to use it for every other purpose.

### 11.2. Compliance Connects Rules to Controls

Example controls:

- Retention registry per data category/purpose.
- Embedding `retention_rule_id` or policy references in systems where fitting.
- Expiry jobs, delete/anonymize actions, or restricted-hold states with dedicated statuses.
- Testing databases, files, caches, logs, queues, search indexes, and warehouses.
- Backup and restore policies preventing resurrected lawful deletions.
- Tracking exceptions/legal holds with owners and review deadlines.
- Execution/verification evidence without retaining erased contents indefinitely as proof.

### 11.3. Legal Holds Must Be Scoped

When a valid basis exists to preserve evidence under applicable law, never tag it “keep forever.” Records need **exact data, preservation purpose, approver, access permissions, end trigger, review schedule, and post-hold disposition**.

Records under legal hold must not remain usable for marketing or recommendation models merely because they sit in storage.

## 12. Risk Assessment and Privacy Impact Assessment

### 12.1. Legal’s Role in PIA/DPIA

Depending on applicable law, Legal or the DPO/privacy office helps establish:

- When a PIA/DPIA or equivalent assessment is mandatory.
- Required inputs and participants.
- Whether the activity has valid basis, purpose, and necessity/proportionality.
- Which rights and transparency, notice, deadline, and sharing duties apply.
- When prior consultation, extra decisions, or non-deployment are required.
- Approval criteria and triggers for reassessment on purpose or tech changes.

### 12.2. Compliance’s Role

Compliance ensures assessments:

- Start **early enough**, never after live data collection begins.
- Include real data maps and recipients, not just high-level pitches.
- Detail impact on human beings, not only fines or revenue.
- Document inherent risk, existing controls, proposed safeguards, and **residual risk**.
- Assign mitigation tasks, owners, deadlines, and test evidence.
- Receive release decisions/conditions from proper authority.
- Re-trigger when adding SDKs, AI, dataset joins, or changing recipients.

### 12.3. Never Substitute Risk Scores for Mandatory Obligations

A score like `Likelihood × Impact = 4` **does not establish permission to process** if the activity lacks a basis or misses mandatory requirements. Conversely, an apparently lawful activity may still require **substantial risk mitigations**.

### 12.4. Independence Oversight When a DPO Exists

Where law assigns the DPO independent advisory/oversight duties, respect that structure within DPIA workflows. Never demand the DPO certify **every deployment decision is compliant** to absolve processing decision-makers.

## 13. Personal Data Incidents

### 13.1. Security Incidents Do Not Automatically Equal All Privacy Violations

An incident may involve unauthorized access, integrity loss, or availability loss, yet privacy violations also occur from **out-of-purpose use** or sending to the wrong recipient without any attack.

Classify the event, data, affected people, and corresponding duties—avoiding hastily applying or dismissing “data breach” labels from a single technical alert.

### 13.2. Legal Responsibilities

- Define incident/breach concepts under applicable law.
- Assess notification duties, triggers, and timelines to regulators or individuals when needed.
- Examine data scope, subject groups, risk severity, and facts requiring verification.
- Review notice contents, contracts, and recipient-related clauses.
- Advise on evidence preservation, legal privilege, and dispute duties.
- Identify cases needing specialist consultation or executive escalation.

**Never hardcode 24, 48, or 72 hours universally.** Calculation, duties, and triggers must follow applicable law.

### 13.3. Compliance Responsibilities

- Ensure incident reporting channels and coordinators are defined.
- Track detection timestamps, assessment milestones, decisions, and sent notices.
- Keep minimal, permissioned evidence without exposing sensitive records.
- Log containment actions, fixes, subject outreach, and post-incident reviews.
- Track systemic root causes and lessons to strengthen controls.

### 13.4. Coordinating With Security and Incident Response

Security handles technical containment, root cause analysis, and remediation. Legal/Compliance needs **reliable, continuous updates** without obstructing urgent containment. Do not wait for full forensics to finish before opening tracking for time-bound statutory duties.

## 14. Internal Policies, Standards, and Procedures

### 14.1. Three Document Tiers Not to Conflate

| Tier | Answers | Example |
| --- | --- | --- |
| **Policy** | What principles does the org commit to and require? | Use data strictly per defined purposes and bases. |
| **Standard/control** | Which concrete criteria must be met? | Endpoints reject fields outside approved schemas. |
| **Procedure/runbook** | Who does what, when, with which tools, and which evidence? | New SDK review, deletion handling, incident runbook. |

Legal reviews content carrying legal obligations; compliance typically manages **document lifecycles, applicability, versions, owners, timing, and compliance audits**.

### 14.2. Documents Must Anchor to Architecture

A policy stating “delete when purpose ends” is insufficient if backends lack retention triggers or copy inventories. Policies should have **traceability** to standards, engineering tasks, and test results.

### 14.3. Managing Policy Exceptions

If a team cannot satisfy an internal control at a point in time, document:

- Which control is unmet and affected data scope.
- Why, for how long, and compensating controls.
- Whether mandatory legal duties are impacted.
- Authorized approver per policy.
- Expiry date, re-check, and revocation triggers.
- Whether affected individuals need notice or rights handling under law.

**Never use “exception approved” to legitimize breaching mandatory legal duties.**

## 15. Training and Building a Compliance Culture

### 15.1. Role-Behavior-Driven Training

A generic course saying “protect data security” is inadequate for API engineers, contract managers, support staff, and AI analysts. Every role must know **which decisions they may make, when to ask Legal/Compliance, and how to log evidence**.

| Group | Training Scenarios Needed |
| --- | --- |
| Product manager | New purposes, feature choices, pre-release impact assessments. |
| Backend/frontend | Minimal collection, just-in-time notices, purpose gates, logs, and SDKs. |
| Data/AI engineer | Data joins, inferences, vendors, derived data, deletion, and impact review. |
| Marketing | Marketing purposes, choice, objection, and suppression lists. |
| Support/DSR | Spotting rights requests in plain speech, proportional verification, deadlines. |
| Procurement/vendor manager | Recipients, roles, contracts, audits, and offboarding. |
| Security/SRE | Incidents, logs, backup/restore, and protecting deletion workflows. |
| Leadership | Residual risks, decision authority, resourcing, and accountability. |

### 15.2. Compliance Tracks Effectiveness, Not Completion Rates Alone

100% of staff clicking “complete” on a course does not prove competence. Use **job-realistic scenarios, workflow tests, drift detection, and reassessments**.

### 15.3. Legal Translates Rules Into Actionable Guidance

A long statute can become a control question:

> “Before sending learner data to AI, which purpose and basis apply, which fields are genuinely needed, does the vendor reuse data, and how do learners know and exercise rights?”

Yet concise guides must **retain critical conditions**, never oversimplifying by deleting legal exceptions or making absolute promises.

## 16. RACI: Who Is Accountable for Each Decision?

**RACI** describes task roles, not automatic statutory liability allocation.

- **R – Responsible:** executes the work.
- **A – Accountable:** ultimately accountable for decision/outcome within assigned scope.
- **C – Consulted:** consulted for specialist input.
- **I – Informed:** informed.

Good practice assigns **one clear A per task**, yet real RACI designs must reflect authority, legal roles, org models, and applicable rules.

### 16.1. Illustrative RACI Matrix

| Activity | Product/Data Owner | Legal | Compliance/Privacy Office | Engineering/Security | Authorized Leadership |
| --- | --- | --- | --- | --- | --- |
| Define need and purpose | **A/R** | C | C | C | I |
| Analyze law/basis and conditions | C | **A/R** for issuing legal opinion | C | C | I |
| Design notices and user flows | **A** | C | C | **R** (with UX) | I |
| Implement purpose gates, schemas, logs | **A** for requirements | C | C | **R** | I |
| Manage obligation register and controls | C | C | **A/R** | R for assigned controls | I |
| Operate rights requests | R business | C when needed | **A** for coordination per illustrative model | **R** technical | I |
| Vet vendors pre-integration | **A** as buyer/user | **R/C** legal | **R/C** compliance checks | C | I |
| Assess PIA/DPIA | **A** for proposed activity | C | **R** coordinate | R supply evidence | I or A per special tier |
| Approve residual risk | C | C | C | C | **A** |
| Remediate audit findings | **A** at control owner | C | **R** track | R implement | I |

**Note:** This table only illustrates *internal assignment*; it does not define statutory liable entities and can vary with an independent DPO or specific governance models. Do not let an A under “Legal” imply Legal operates all systems; nor let leadership sign off instead of mandatory legal assessments.

### 16.2. Example of Accountability Conflict

Product claims “Legal approved, no tests needed.” Legal actually confirmed conditions only if data stays strictly within policy scope and is not shared for secondary purposes.

**Resolution:** Approval records must capture **conditions**, engineering implements, compliance verifies evidence, and product ensures features do not enable before conditions are met.

### 16.3. RACI Does Not Replace Escalation

When Legal and Product disagree on a critical condition, do not edit a RACI cell and call it solved. Maintain paths to **authorized decision-makers**, documenting arguments, lower-risk options, and regulation-grounded rulings.

## 17. Pre-Release Privacy Review Process

### 17.1. Privacy Review as a Decision Gate

~~~mermaid
flowchart TD
    A["Feature idea / data change"] --> B["Product describes purpose and value"]
    B --> C["Data/Engineering maps collect, use, share, store"]
    C --> D["Legal assesses law, roles, basis, and duties"]
    D --> E["Privacy/Compliance screens risks and controls"]
    E --> F{"Unmet conditions remain?"}
    F -- "Yes" --> G["Assign fixes, scope cuts, or deep assessment"]
    G --> C
    F -- "No" --> H["Engineering/UX builds per conditions"]
    H --> I["QA tests flows and evidence"]
    I --> J{"Release conditions verified?"}
    J -- "No" --> G
    J -- "Yes" --> K["Authorized person decides release"]
    K --> L["Compliance monitors post-release and changes"]
    L --> A
~~~

The workflow shows Legal and Compliance **neither replace engineering testing** nor leadership decisions. Where concrete duties remain unmet, “readiness” must reflect live reality, not ticket flags.

### 17.2. Minimum Review Inputs

- Feature owner, business description, and user groups.
- Current and proposed processing purposes.
- Data types, sources, granularity, and linking/inference potential.
- Diagrams of APIs, SDKs, logs, queues, warehouses, AI, and destinations.
- Roles and recipients, including subprocessors or vendors with own purposes.
- Planned basis, notices, choices, rights, and retention/deletion limits.
- Individual impact risks, especially children/employees.
- System changes needing tests, owners, and rollout plans.

### 17.3. Three Review Outcomes

| Outcome | Meaning |
| --- | --- |
| **Eligible within assessed scope** | Needed conditions have evidence; changes still monitored. |
| **Conditionally approved** | Enabled only once concrete conditions finish and verify before permitted launch. |
| **Ineligible/do not deploy** | Legal, risk, or control gaps unresolved; revise and reassess. |

Never equate **“Legal reviewed”** with **“Engineering controls verified.”** Track each status separately rather than using one combined checkbox.

## 18. Legal and Control Assessment Record Templates

### 18.1. Illustrative YAML

~~~yaml
review_id: PRIV-LEGAL-COMP-006
feature_ref: ai-course-recommendation-v1
owner: learning-product-team
processing:
  purpose_id: recommend-learning-content
  data_subject_groups:
    - learners
  data_categories:
    - lesson_progress
    - selected_topics
  data_sources:
    - learning-platform
  possible_recipients:
    - reviewed_ai_service
legal_assessment:
  applicable_law_ref: pending_context_review
  processing_role_ref: pending_context_review
  lawful_basis_ref: pending_context_review
  notice_requirements_ref: pending_context_review
  consent_or_choice_analysis_ref: pending_context_review
  rights_and_retention_ref: pending_context_review
  international_transfer_review_ref: pending_if_applicable
privacy_risk:
  screening_status: pending
  impact_assessment_ref: null
compliance_controls:
  - control: approved_field_allowlist
    owner: backend-team
    verification: pending
  - control: vendor_data_use_restrictions
    owner: vendor-manager
    verification: pending
  - control: rights_and_deletion_integration
    owner: data-platform
    verification: pending
release:
  status: blocked_until_conditions_met
  authorized_decision_ref: null
review_triggers:
  - new_data_field
  - new_purpose
  - changed_vendor_terms
  - new_ai_model_or_training_use
  - changed_retention
status: illustrative_not_approved
~~~

This is a **learning template**, not proof a product can launch. `pending` values must be replaced with real assessments, never auto-flipped to “approved” by clicking a button.

### 18.2. Translating Conditions Into Verifiable Controls

**Legal condition:** “Do not use individual assignments for model training without proper basis and conditions.”

**Technical control:** configure vendor and outbound flow so only approved fields transfer; restrict onward use via contract and technical safeguards where feasible.

**Verification evidence:** payload inventories, network traces, vendor configs, permission checks, and negative condition tests.

**Post-release checks:** detect SDK/model swaps, vendor term updates, or added data fields.

A generic sentence “AI used safely” **is not a clear enough control criterion**.

### 18.3. Decision Log Template

~~~json
{
  "decision_id": "PRIV-DEC-DEMO-006",
  "review_ref": "PRIV-LEGAL-COMP-006",
  "decision_scope": "optional-ai-course-recommendation",
  "legal_review": {
    "status": "pending",
    "conditions_ref": null
  },
  "compliance_verification": {
    "status": "pending",
    "evidence_refs": []
  },
  "risk_assessment": {
    "status": "pending",
    "residual_risk_ref": null
  },
  "release_decision": {
    "status": "not_authorized",
    "authorized_by": null,
    "recorded_at": null
  },
  "example_only": true
}
~~~

The record intentionally **denies authorizing** an activity from description alone. `legal_review`, `compliance_verification`, and `release_decision` stay separate to prevent conflating duties.

## 19. End-to-End Case: Learning Platform Adding AI and Leaderboards

### 19.1. Context

A learning platform currently stores learner IDs, emails, progress, and quiz results for instruction. Product proposes:

1. Using lesson watch behavior to compute an **engagement score** per employee.
2. Exporting scores to an HR manager dashboard.
3. Sending study history and assignments to an AI vendor to predict dropout risk.
4. Retaining granular event data longer as it may benefit future projects.

Product wants to launch fast, assuming data was lawfully collected for learning so updating the privacy policy suffices.

### 19.2. What Must Legal Ask?

| Topic | Legal Questions |
| --- | --- |
| Purpose | Are lesson suggestions, employee scoring, and AI training the same original purpose? |
| Basis | For each purpose, which processing basis and conditions genuinely apply? |
| Affected persons | What workplace impact and power imbalance exist for employees? |
| Transparency | Are learners informed of scoring, recipients, inputs, and consequences? |
| Rights | Are rights to object, access, edit, delete, or human review applicable? |
| AI vendor | Role, reuse terms, subprocessors, logs, retention, training, and transfers? |
| Retention | Why keep granular events longer, under what rule, and how erased? |
| Impact | Is PIA/DPIA screening or specialist approval required? |

While unanswered, Legal must not mark “approved” merely after reading feature slides.

### 19.3. What Must Compliance Check?

- Did Product request review before data moved to new sinks?
- Did the data owner supply flow diagrams, field lists, and actual recipients?
- Do bases/conditions have written legal opinions still within scope?
- Does backend enforce purposes, permissions, and export limits?
- Is there evidence out-of-allowlist fields are rejected?
- Was the AI vendor vetted with proper reuse/deletion terms?
- Were notices, choices, and rights-fulfillment paths reviewed?
- Were employee and inferred-data risks evaluated?
- Do retention limits, deletion rules, and anti-resurrection controls exist?
- Did authorized roles approve release conditions and residual risks?

### 19.4. Risk-Reduction Options Before Discussing Approval

Cross-functional teams can evaluate:

**Option A — No individual scoring:** use appropriate group statistics to improve programs. Still check small-group and re-identification risks.

**Option B — In-platform lesson recommendations:** use strictly necessary suggestion fields, keeping HR data and assignment content in-house where unneeded externally.

**Option C — High-impact processing only post-assessment:** if individual scoring is genuinely needed and grounded, establish recipients, impacts, bounds, accuracy, explainability/rights, and live controls prior to launch.

**Option D — Hold external AI stream:** until recipients, onward purposes, transfer conditions, and rights executability are clear.

Remember: **Legal and compliance need not “figure out how to approve every proposal.”** They must help the organization choose grounded, lower-risk options—including **not deploying** a data use.

### 19.5. Illustrative Decision

~~~text
Review: PRIV-LEGAL-COMP-006
Scope: Individual evaluation scores and external AI integration
Legal assessment: Insufficient info to conclude applicable conditions
Compliance verification: Incomplete control evidence
Action:
  - Do not enable HR score export pipeline
  - Do not send individual assignments to new AI recipient
  - Evaluate group-statistics-only option
  - Clarify purpose, basis, rights, partner, and retention limits
Release: NOT AUTHORIZED for the new processing scope
~~~

This is an **illustrative lesson conclusion**, not a legal ruling for a live business. Current learning features also require governance under their own policies.

### 19.6. What If Engineering Enabled the Pipeline Before Review?

Handle as a **deviation or incident per appropriate workflow**, determining transferred data, recipients, purposes, consequences, and potential legal obligations. Contain ongoing flows, evaluate fixes, and record evidence; **never backdate approvals** to make files look compliant.

## 20. Handling Disagreements Among Business, Legal, and Compliance

### 20.1. Do Not Use Signatures to Shift Responsibility

**Scenario:** Product says “We just need Legal to own it.” Legal says “We haven’t seen real payloads.” Engineering says “Procurement holds the vendor contract.” Compliance says “Insufficient evidence to close actions.”

Without coordination, each team thinks someone else owns it.

**Approach:** split the questions:

1. Which legal question remains undecided? — Legal leads analysis.
2. What are real data and flows? — System owner supplies, QA verifies.
3. Which control condition is missing? — Compliance tracks with owners.
4. What scope-reduction options exist? — Product and engineering propose.
5. Who holds decision rights once conditions pass? — Per actual delegation.
6. What if mandatory duties remain unmet? — Never use risk acceptance to skip law.

### 20.2. Escalation Triggers

- Disagreement on party roles or applicable law scope.
- Unclear basis paired with urgent launch demands.
- Sensitive data, children, employees, or high-impact decisions.
- Vendor alters onward use or transfers data beyond planned scope.
- Inability to execute erasure/objection in designed systems.
- Potential incident notifications or regulatory responses.
- Approaching rights request deadline with unresolved exceptions.
- Control owner proposing an exception impacting mandatory obligations.

Record **content, accountable owners, deadlines, and decisions**, avoiding endless verbal debates while the product runs quietly in production.

## 21. Controls and Evidence: From Paper to Systems

### 21.1. Legal Cannot Validate Invisible Data

A document may state “collect only needed data,” while the API still accepts full profiles with phone numbers, photos, and unneeded attributes. Legal needs conditions and technical descriptions; compliance must verify **systems enforce allowlists/schemas or matching measures**.

### 21.2. Balanced Evidence

| Obligation/Control | Useful Evidence | Insufficient Alone |
| --- | --- | --- |
| Purpose limitation | Purpose register, schemas, data flow checks. | One generic policy paragraph. |
| Minimal collection | API contracts, allowlists, extra-field rejection tests. | Statement “we minimize data.” |
| Just-in-time notice | Approved mocks, versions, UX/network tests. | Only a website policy page. |
| Consent when applicable | Choice configs, per-purpose records, withdrawal tests. | Blanket checkbox or `consent=true` flag. |
| Subject rights | Request logs, rule-based deadlines, tasks, outcomes. | Ticket `closed` without backend execution. |
| Vendor sharing | Contracts, data maps, payload tests, deletion proofs. | Signed DPA without knowing sent fields. |
| Retention/deletion | Retention register, minimal job logs, restore tests. | TTL configured on one table. |
| Risk/DPIA | Scenarios, controls, owners, test results, decisions. | A “medium” score without rationale. |
| Incidents | Timeline, decisions, remediation/notice evidence when needed. | Only a security ticket marked `resolved`. |

### 21.3. Avoid Creating Sensitive Data Just to Prove Compliance

ID photos, user emails, full request copies, AI prompts, and privacy records can flood audit stores. Use **reference IDs, test results, synthetic samples, and masked artifacts** where sufficient. Set evidence retention limits, access controls, and deletion methods.

## 22. Compliance and Risk Monitoring Metrics

A compliance program must measure **coverage, control effectiveness, backlogs, and outcomes for data subjects**.

| Metric | Detects | Limitation |
| --- | --- | --- |
| % of activities with reviewed purpose/basis records | Processing record gaps. | Records alone do not prove matching runtime behavior. |
| New SDKs/APIs lacking privacy review | Unvetted data flows. | Must check live payloads for true risk. |
| % of vendors with assessments and data maps | Ungoverned recipients. | Contracts may diverge from live configs. |
| Overdue rights requests | Coordination/deadline issues. | Must calculate statutory deadlines accurately and inspect real results. |
| % of fulfilled rights verified | Ticket-vs-system drift. | Uninventoried sources may remain unchecked. |
| Data persisting past retention | Deletion/restriction failures. | Requires valid retention policies before scoring. |
| Policy exceptions past review date | Exceptions becoming permanent. | Weigh true risk and live duties. |
| % of PIA/DPIA actions completed and tested | Unaddressed residual risks. | Closing actions does not self-prove effectiveness. |
| Repeat deviations post-audit | Weak controls or ownership. | Rising new findings can reflect better monitoring. |
| Post-restore/replay data resurrections | Lifecycle/deletion flaws. | Separate from lawfully retained records. |
| Staff accuracy on training scenarios | Practical training impact. | Do not count only video completions. |

### 22.1. Do Not Game Metrics at the Expense of Rights

Targets like “100% of rights tickets closed before deadline” can incentivize **hasty denials, hiding tickets, or marking erased right on enqueue**. Good metrics separate **timely responses, valid decisions, accurate execution, and resolved complaints/drift**.

### 22.2. What Executive Reporting Needs

Instead of one green indicator:

- Which obligations and controls show material deviations?
- Which user groups and data could be impacted?
- Which risks lack owners or have overdue actions?
- Which safeguards rolled out and how far are they verified?
- Should features stop/limit or receive more resources?
- Which decisions belong to leadership, and what evidence is needed beforehand?

## 23. Audits, Inspections, and Handling Findings

### 23.1. Compliance Prepares Evidence Without Replacing Independent Audit

Audits may request:

- Catalogs of purposes, bases, recipients, and retention rules.
- Policies, procedures, versions, and approvers.
- Rights request samples and verification outcomes.
- Reviews of new SDKs, AI, vendors, or products.
- Control change logs, tests, deviations, and fixes.
- Training records and ownership assignments.

Compliance must ensure evidence is **findable, complete in scope, protected, and tamper-free**. Never fabricate docs, backdate approvals, or hide findings for tidy reports.

### 23.2. Legal’s Role When Deviations Surface

Legal assesses whether deviations trigger legal obligations/procedures; supports evaluating impact, recipients, subject communications, evidence holds, and policy/contract amendments. Compliance coordinates actions and tracks evidence.

### 23.3. Root Causes Matter More Than Patching One Ticket

If SDKs repeatedly collect before notices, the root cause may be **a release process lacking inventory and network checks**, not one engineer forgetting copy updates. Remediation plans should fix **the root workflow**, not just patch the broken notice.

## 24. Guidance for Handling Tough Cases

### 24.1. Legal Lacks Technical Details

**Do not:** sign “legally approved” on descriptions missing fields, sources, recipients, or flows.

**Do:** specify missing info, assumptions, and conditions; ask owners for diagrams and tests. Record status **insufficient data to conclude**.

### 24.2. Compliance Finds a New Data Field Post-Release

**Do not:** just add a line to a checklist to rubber-stamp it.

**Do:** assess purpose, basis, and impact; check if flows must halt/shrink; update mappings, notices, controls, and evidence; review incidents/duties if needed.

### 24.3. Vendor Changes Data Usage Terms

**Do not:** assume old terms cover all changes.

**Do:** evaluate data scope, onward purposes, subprocessors, transfers, retention, rights, and exit/reconfig options. Embed review triggers into the vendor lifecycle.

### 24.4. Third-Party Data Inside Support Tickets

**Do not:** assume because the sender saw a notice, everyone in uploaded photos/chats was notified or consented.

**Do:** determine indirect sources, others’ data, necessity, access controls, reduction/masking, and statutory duties.

### 24.5. Conflict Between Evidence Preservation and Deletion Requests

**Do not:** wipe everything immediately or keep everything forever.

**Do:** Legal identifies valid hold portions and review dates; engineering isolates/restricts access; compliance tracks deleting the rest and closing exceptions.

### 24.6. Metrics Show “On Time,” Yet Reply Content Is Wrong

**Do not:** treat timely email delivery as completion if the email misstated scope.

**Do:** inspect decision accuracy and execution evidence; when drift appears, open remediation and related response duties.

### 24.7. DPO and Product Decision-Maker Disagree

**Do not:** edit RACI roles to strip independent advice or make the DPO own product risk.

**Do:** preserve advisory/oversight opinions, clarify obligations and statutory decision-makers, log decisions, conditions, remediation deadlines, and escalate as needed.

## 25. Self-Check Questions

**Q1.** Legal established conditions restricting data sent to an AI vendor. Who must enforce them?

**Hint:** Product and engineering/data owners implement within scope, QA verifies; compliance tracks evidence, legal reviews legal issues. Legal review does not write code.

**Q2.** Can Compliance declare a purpose fully lawful because a checklist is fully ticked?

**Hint:** No. Requires analyzing legal basis/conditions and real activities, decided by proper authority. Checklists only assist oversight.

**Q3.** Why should a DPO not be assumed identical to Legal or Compliance?

**Hint:** Some laws define distinct DPO tasks, independence, and conflict-of-interest rules; evaluate actual applicable models and conditions.

**Q4.** The vendor contract is signed. Can the API send entire learner profiles?

**Hint:** Do not infer. Check purpose, necessary fields, recipient role, sharing conditions, and actual payloads.

**Q5.** Why is one `parent_consented=true` flag insufficient for all uses of children’s data?

**Hint:** Verify representative authority, each purpose, statutory conditions, notice version, choice scope, and withdrawal paths.

**Q6.** A rights request arrives on the weekend yet the ticket is logged days later. Which timestamp must be recorded?

**Hint:** Actual receipt timestamp, calculating deadlines per applicable statutory rules; never treat ticket creation date as the legal start.

**Q7.** A deletion API returns HTTP 202. Can Compliance close the request as deleted?

**Hint:** HTTP 202 may mean async task accepted; track execution and verification evidence within required scope.

**Q8.** Can a “low risk” rating waive a mandatory notice duty?

**Hint:** No. Risk ratings and mandatory obligations are two separate questions.

**Q9.** When Product wants to use study progress to rank employees, what must Legal/Compliance do first?

**Hint:** Assess new purpose, basis, impact, transparency, recipients, rights, retention, and potential impact assessments; ensure grounded controls and release decisions.

**Q10.** Why is a Data Processing Agreement not the entirety of vendor compliance?

**Hint:** Must check payloads, subprocessors, purpose changes, rights/deletion execution, and evidence.

**Q11.** May data under a legal hold automatically continue being used for marketing?

**Hint:** No. Evidence preservation never authorizes unrelated purposes; restrict access/purpose and review exceptions.

**Q12.** When must issues escalate rather than letting one team click “approved”?

**Hint:** Missing basis, material disagreement, high-impact risks, vendor purpose changes, or unverified mandatory controls.

**Q13.** Does a 100% training completion rate prove an effective compliance program?

**Hint:** No. Test scenario-based decision-making and real operational deviations.

**Q14.** Why must an obligation register link to control owners and evidence?

**Hint:** To turn interpreted rules into implemented, monitored, and verifiable operations rather than static text.

## 26. Legal and Compliance Accountability Checklist

Before approving or continuing any personal data processing activity:

- [ ] Legal scope, entities, roles, and real purpose deciders are identified.
- [ ] Duties of Legal, Compliance, DPO/privacy office, product, data owners, security, and engineering are separated.
- [ ] Clear owners exist for regulatory interpretation and authorized release decisions.
- [ ] Obligation register tracks sources, versions, scopes, conditions, exceptions, owners, and verification.
- [ ] Each activity has an assessed specific purpose, necessary data, basis, and conditions.
- [ ] Purpose creep, inferred data, employees, children, and third-party data are evaluated where relevant.
- [ ] Just-in-time notices, detailed notices, and consistency with live APIs/SDKs are reviewed.
- [ ] Consent/choice mechanisms stay distinct from notices and other bases; revocation works when applicable.
- [ ] Subject rights workflows track receipt timestamps, statutory deadlines, proportional verification, and multi-system execution.
- [ ] Vendors and recipients have defined roles, sharing/onward-use/transfer terms, retention/deletion, and coordination proofs.
- [ ] Retention, expiry, legal hold, and deletion rules attach to real systems.
- [ ] PIA/DPIA screening and residual risk records exist when needed.
- [ ] Legal conditions convert into clear technical/UX/process controls with named owners.
- [ ] Controls are tested across APIs, queues, logs, warehouses, AI, backups, and recipients within scope.
- [ ] Missing controls or evidence block transitioning status to “approved.”
- [ ] RACI clearly names responsible, accountable, consulted, and informed roles, with escalation on disputes.
- [ ] Policy exceptions record rationale, expiry, approver, and review schedules; never used to bypass law.
- [ ] Incident reporting channels and statutory notification evaluations follow applicable rules.
- [ ] Role-based training exists and tests effectiveness via practical scenarios.
- [ ] Dashboards track obligations, rights, vendors, retention, audit findings, and remediation plans.
- [ ] Compliance evidence is minimized, access-controlled, and retained appropriately.
- [ ] Review triggers fire on purpose, AI, SDK, data, region, recipient, retention, or legal changes.
- [ ] Decisions to launch, delay, or halt record basis, scope, and authorized deciders.
- [ ] Unclear cases remain flagged pending assessment, never self-asserted lawful or risk-free.

This checklist helps prevent dropped responsibilities; **it is not standalone proof of full statutory compliance or completed specialist legal review**.

## 27. Conclusion

**Legal’s responsibility is helping the organization accurately understand legal duties, conditions, and boundaries for personal data processing. Compliance’s responsibility is turning those duties into operational mechanisms with owners, controls, evidence, monitoring, and remediation.** Both must collaborate with product owners, engineering, security, data governance, support, vendor management, and leadership; signing one document never guarantees privacy.

In module **SECURITY_DATA_PROTECTION_PRIVACY**, lifecycle privacy protection requires Legal and Compliance to examine **purpose, minimal collection, processing basis, transparency, subject rights, Privacy by Design, sharing, retention, deletion, and residual risks** together. A sound decision must be **legally grounded, technically implementable, and operationally verifiable**.

**Before labeling a product “Legal & Compliance cleared,” ask: “Which legal conditions did Legal define, who implemented them, which evidence did Compliance verify, and who is accountable if live behavior diverges from the approved dossier?”**
