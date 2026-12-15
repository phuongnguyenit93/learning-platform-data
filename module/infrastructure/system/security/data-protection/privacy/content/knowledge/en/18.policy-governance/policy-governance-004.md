# New Purpose Approval Process

Within the **Policy Governance** chapter of the **SECURITY_DATA_PROTECTION_PRIVACY** module, a critical decision must be made **before an organization starts using personal data for a new purpose**: is that purpose necessary, aligned with what was previously defined and disclosed, backed by appropriate processing conditions, protective of individual rights, and operable within proper boundaries?

For instance, a learning platform collects progress data to let learners see completed lessons and earn certificates. Over time, other teams want to use the same data to **recommend materials, measure teaching effectiveness, screen job candidates, or supply segments to marketing partners**. Such proposals cannot automatically be considered valid merely because data already sits in the warehouse. They carry vastly different **intended outcomes, beneficiaries, recipients, impact levels, and learner expectations**.

The **new purpose approval process** is a governance mechanism to identify, evaluate, decide, and control the addition or modification of personal data processing purposes. It links **business proposals** to **purpose limitation, processing basis/conditions, minimization, transparency, data subject rights, vendors, retention/deletion, information security, and privacy impact assessments**. The output is not merely a signature, but **testable and enforceable conditions** in the product.

> **Foundational Principle:** Having data does not mean freedom to use it for any purpose. Rewriting a notice paragraph or adding a consent button does not by itself legitimize a new purpose. Decisions must rest on **actual processing activities and applicable conditions**, followed by implementation and verification.

**Scope of This Lesson:** Rules on purpose, processing basis, compatibility assessment, consent, subject rights, and PIA/DPIA vary by country, organizational role, and circumstance. This lesson provides a **reference governance process**; it does not prescribe universal conditions, timelines, or legal bases for all jurisdictions. Examples labeled “approved” illustrate conditional governance decisions, not legal conclusions for real scenarios.

## 1. Learning Objectives

After this lesson, learners can:

1. Explain what a **processing purpose** is and why new purposes must be reviewed **before processing live data**.
2. Distinguish **new purpose**, **purpose expansion**, **change of processing means**, **change of recipients**, and **wording clarification**.
3. Identify changes that serve as **triggers** for review: data sources, inferred data, AI, partners, retention periods, subject groups, rights, and consequences.
4. Prepare a **new purpose proposal** covering the business problem, required data, sources, subjects, basis/conditions to assess, data flows, and less-intrusive alternatives.
5. Execute evaluation steps for **purpose limitation, reuse compatibility, necessity, proportionality, transparency, and individual rights** within the applicable legal framework.
6. Delineate responsibilities across **proposing unit, data owner, Product, Privacy/Legal, Security, Engineering, Data, Vendor management, and approvers**.
7. Design a workflow with **statuses, blocking gates, decision records, versioning, accountable owners, and post-approval testing**.
8. Translate approval outcomes into **data contracts, APIs, SDKs, warehouses, IAM, consent, retention, and rights mechanisms**.
9. Recognize cases requiring **narrowing, deferring, further assessment, or rejection** of proposals rather than legitimizing them on paper.
10. Re-evaluate decisions when actual operations change, monitor drift, and ensure accountability.

## 2. What Is a Personal Data Processing Purpose?

In privacy governance, a **processing purpose** describes **why an organization performs one or more operations on personal data**. Purposes should be specific enough for users, approvers, and engineers to understand which outcome is sought and which boundaries apply.

Examples:

- Authenticating learners to grant course access.
- Recording completed lessons to display progress and evaluate certificate eligibility.
- Sending necessary operational notifications about courses a learner enrolled in.
- Supporting users to resolve account errors.
- Detecting login behavior posing intrusion risks within an assessed security scope.
- Analyzing course completion rates to improve training content.
- Recommending next content based on specified learning data.

Overly broad descriptions such as **“for business purposes”**, **“to optimize experience”**, or **“may use data for any future improvements”** are usually insufficient to bound processing behavior or write test criteria. One must clarify **which improvement, which data, which outcome, which recipients, and who is impacted**.

### 2.1. Purpose Differs From Feature

One feature can involve **multiple processing purposes**: an online learning page needs account authentication, progress saving, security logging, operational emails, and potentially optional analytics. Activities within a feature should not be lumped into one undifferentiated purpose.

Conversely, one purpose can span **multiple systems**: displaying progress may involve frontend, API, event bus, database, and reporting. Thus, a purpose approval record must cover the **end-to-end processing flow**, not just one screen.

### 2.2. Purpose Differs From Means

**Purpose** answers “why”; **means** answers “how.” Migrating a database from A to B might not alter purpose, yet can still change recipients, processing locations, risks, or retention—requiring appropriate review.

Changing purpose from “displaying learning progress” to “scoring employability” alters outcomes and impact, even if using **the exact same database and the exact same columns**.

### 2.3. Purpose Is Not a Technical Label

A config value `purpose_id = analytics` does not prove a purpose is valid. It requires a **business description, assessed basis/conditions, data constraints, permission scope, approver, version, and execution evidence**.

## 3. What Counts as a New Purpose?

A proposal may fall into these categories:

| Change Type | Example | What Must Be Reviewed |
| --- | --- | --- |
| **Substantively new purpose** | From tracking progress to recruitment evaluation. | Purpose, basis/conditions, expectations, rights, impact, and pre-processing limits. |
| **Purpose expansion** | From in-course tips to recommendations across unrelated services. | Exceeds assessed scope; adds sources/recipients/consequences? |
| **Reuse of already collected data** | Using old progress events to train a predictive model. | Compatibility, new conditions, rights, historical data, and retention. |
| **Change of technical means** | Switching databases or processing tools. | Changes processing location, recipients, security, copies, or rights? |
| **Adding a vendor** | Sending data to a new AI/email service. | Recipient role, purpose, data, contract, transfers, and retention. |
| **Creating inferred data** | Generating a “dropout risk” score. | New data category, accuracy, consequences, users, and rights. |
| **Changing retention/granularity** | Keeping clickstreams 3 years instead of short-term counts. | Necessity, retention limits, and impact. |
| **Wording clarification only** | Refining terms to describe an approved activity more accurately. | Verify reality and version notices; do not assume a new purpose automatically. |

**Do not classify based on lines of code or word count in a notice.** A one-line SDK config change can send data to a new recipient; rewriting ten paragraphs of help text might leave processing untouched.

### 3.1. Safe Starting Rule

When unsure whether a proposal expands purpose, **open a review request** rather than assuming “no change.” The final conclusion may be “no new purpose, yet vendor controls needed” or “not an expansion, just update notice”; still record the rationale.

## 4. When Must the Process Trigger?

Triggers should appear right inside intake, PRDs, change tickets, pull requests, and procurement/integration workflows.

1. **New business objective:** data is used to make different decisions or deliver a different service.
2. **New consumer:** internal team or external partner wants access to the data.
3. **New source:** receiving data from schools, vendors, devices, or other profiles.
4. **New data:** adding fields, increasing granularity, frequency, or sensitive data.
5. **Inferred data/AI:** generating labels, embeddings, profiles, rankings, or automated decisions.
6. **Combining datasets:** joining learning data with employment, financial, care, or behavioral data.
7. **Expanding subjects:** moving from adult learners to children or non-direct service users.
8. **Changing recipients/regions:** SDKs, vendors, reports to schools or recruiters.
9. **Changing retention:** keeping longer, retaining raw instead of aggregates, adding backups.
10. **Changing rights/choices:** new feature needs consent or objection handling differing from prior setup.
11. **Reuse for research, marketing, or commercial use:** differing from original purpose.
12. **Shifting product model:** data previously used for assistance now gates opportunities.
13. **Research/performance evaluation programs:** potentially impacting subjects or re-identification.
14. **Audit/incident findings:** discovering actual activity diverges from approved scope.

Not every trigger leads to **full new-purpose approval**; yet **documented screening** is needed so critical conditions are not skipped.

## 5. Three Questions That Must Not Be Conflated

### 5.1. Is the Purpose Appropriate in Business Value and Impact?

The organization must define intended outcomes, real need, less-intrusive options, and benefits/effects on individuals. A large business benefit does not automatically make every processing method necessary.

### 5.2. Does the Activity Have Appropriate Processing Conditions?

This is a legal and governance question: what basis, conditions, purpose limits, notices, and rights apply under the governing legal framework? **Never pick consent as a “shortcut”** or assume already-collected data can freely be reused.

### 5.3. Can the System Enforce Those Conditions Correctly?

Even an assessed purpose should not launch if APIs/SDKs leak excess data, recipients are wrong, consent gates fail, retention is missing, or individual rights cannot execute.

**Business approval, legal conclusion, and technical readiness are three distinct layers.** The workflow must connect them and prevent one layer from being mistaken for completion of all three.

## 6. Required Policies and Governance Artifacts

An organization may embed the process into its data protection and product change policies. Regardless of exact document names, there should be:

- **Purpose limitation policy:** defines purposes, reuse rules, and review mandates.
- **Record of processing activities:** purposes, data categories, subjects, recipients, retention, owners, and status.
- **Change approval procedure:** who proposes, evaluates, decides, triggers, and release gates.
- **Minimization guidelines:** how to prove each field/source is necessary.
- **Consent/choice and notice procedures:** which activities apply, how to inform and enforce.
- **Vendor and sharing assessment procedure:** data sent, contracts, processing locations, subprocessors.
- **Retention/deletion policy:** retention purpose, schedule, exceptions, and dependent systems.
- **Subject rights procedure:** locating, accessing, rectifying, deleting, objecting, or restricting where applicable.
- **Privacy risk assessment / PIA / DPIA mechanism:** screening, assessors, safeguards, and risk approval.
- **Decision register and versioning:** recording rationale, conditions, evidence, and re-review milestones.

Ten separate governance systems are not required. One integrated workflow works, provided **information and accountability are not lost**.

## 7. Who Proposes and Who Approves?

Never let the person wanting to use the data **self-approve the entire proposal** when governance requires independent checks. At the same time, do not turn Privacy/Legal into the team writing every PRD or line of code.

### 7.1. Typical Roles

| Role | Primary Responsibility in Workflow |
| --- | --- |
| **Business sponsor/Product owner** | Describe need, value, subjects, purpose, and alternatives; carry business accountability. |
| **Data/Processing owner** | Confirm existing data, sources, quality, current purposes, and reuse boundaries. |
| **Privacy/Legal/DPO per actual role** | Assess conditions, purpose limits, transparency/rights duties, PIA/DPIA screening, and risk advice. |
| **Engineering/Architecture** | Map flows, list schemas, enforcement points, minimization feasibility, tests, and ops conditions. |
| **Security** | Assess authorization, storage, transit, logging, threat model, and incident governance. |
| **Data/Analytics/AI** | Explain feature engineering, models, inferences, accuracy, bias, and lineage. |
| **Vendor management/Procurement** | Review recipients, subprocessors, contracts, processing regions, deletion duties, and rights support. |
| **Operations/DSAR team** | Assess operational handling of retention, access, rectification, deletion, and subject communication. |
| **Authorized approver** | Make delegated decisions on sufficient basis; accountable within assigned authority. |

**Exact approver placement varies by organization.** A DPO may hold an independent oversight/advisory role; never turn a DPO by default into the sole legally liable party or business sign-off authority.

### 7.2. Condensed RACI Example

| Task | Product | Data Owner | Privacy/Legal | Engineering | Approver |
| --- | --- | --- | --- | --- | --- |
| Describe purpose and benefit | **R** | C | C | C | I |
| Verify existing data/old purposes | C | **R** | C | C | I |
| Assess processing conditions | C | C | **R** specialist | C | A per process |
| Evaluate minimization & alternatives | **R** | C | C | **R** technical | I |
| Draft data flow & technical risks | C | C | C | **R** | I |
| PIA/DPIA screening | C | C | **R/C** | C | A per process |
| Conditional purpose approval | C | C | C | C | **A** |
| Implement conditions & tests | C | C | C | **R** | I |
| Pre-live verification | **R** coordinate | C | C | **R** technical | A per gate |
| Post-change re-review | **R** | **R** | C | C | A per process |

The RACI above is a **task-division sample**, not a mandatory legal liability chart. Ensure every key decision has a **named accountable owner** and no “approval by silence.”

## 8. Proposal Record: How Must a New Purpose Be Described?

An approval request should be created **before writing code to collect live data or jobs to reuse old data**. The record need not be long, yet must expose the **actual activity**.

### 8.1. Minimum Proposal Fields

| Field | Question |
| --- | --- |
| **Request ID and owner** | Who proposes, owns accountability, and needs a decision by when? |
| **Current purpose** | Why was data collected/stored, under which approved version? |
| **Proposed purpose** | Specific intended outcome, beneficiaries, and what will not be done? |
| **Data subjects** | Who is directly/indirectly affected; are children/sensitive groups present? |
| **Data categories** | Sources, fields, precision, frequency, and inferred data? |
| **Processing operations** | New collection, re-read, join, analytics, sharing, profiling, decision-making? |
| **Systems and recipients** | Which APIs, SDKs, jobs, stores, logs, vendors, permissions, and regions? |
| **Retention and deletion** | How long kept; any copies, backups, or derived outputs? |
| **Processing conditions** | Basis assessment, compatibility, notice, consent/rights still pending? |
| **Less-intrusive options** | Can we avoid collection, drop fields, or aggregate instead? |
| **Consequences and risks** | How could individuals be affected; is PIA/DPIA needed? |
| **Test plan** | What conditions prove the system stays within scope? |
| **Decision and conditions** | Who approves, on which content version, what blocks release? |

### 8.2. Two Distinct Kinds of Gaps

**Missing facts:** unverified which fields vendor receives, retention unknown, model accuracy unknown.

**Unapproved conditions:** purpose clearly described, yet legal assessment, PIA, or contract remains pending.

Never put “N/A” for both without explanation. **Unknown** differs from **not applicable**.

## 9. Step 1: Screening Upon Proposal Intake

Screening answers: **Is this a change requiring deep purpose evaluation, or a change leaving purpose intact while requiring review of other controls?**

### 9.1. Screening Questionnaire

1. Is data used to produce a **new outcome, service, or decision**?
2. Does the affected group of individuals expand?
3. Are data types, sources, frequency, or granularity added?
4. Are inferred data, classifications, profiling, or automated actions created?
5. Are there new recipients or expanded access scopes?
6. Do rationale, retention duration, or storage regions change?
7. How does the proposed purpose differ from prior notices or assessments?
8. Does it affect user choices/consent, rights, and expectations?
9. Does it reuse historical data collected in a different context?
10. Are PIA/DPIA, children’s obligations, or sensitive-data checks triggered?

### 9.2. Three Reference Screening Outcomes

- **No material purpose change identified:** record rationale, though security/vendor/retention/notice reviews may still be needed.
- **Possible purpose change or unclear:** escalate to full purpose assessment; do not activate new processing while conditions are missing.
- **Clearly a new purpose:** open full proposal, assign owner, and run required approvals.

**Screening never replaces specialist judgment.** A “no” on a form does not prove safety if the submitter did not know the real data flow.

## 10. Step 2: Reconciling Against Existing Purposes and Data

Before evaluating a new purpose, establish **what the system currently processes**. Consult:

- Record of processing activities and documented purposes.
- Data inventory: data types, subjects, sources, owners, retention schedules.
- Data flow map: systems, APIs, SDKs, ETL, recipients, processing regions.
- Published notice versions and contextual disclosures.
- Consent/choice evidence where a purpose actually relies on it.
- Vendor contracts/configs and access permissions.
- Past impact assessments and risk decisions.
- Derived data, mapping tables, caches, logs, warehouses, and backups.

### 10.1. Separating New Data From Historical Data

A new purpose may apply to **future collected data**, yet proposals often seek to analyze **data already collected under earlier disclosures and conditions**. The two cases must not be conflated.

Example:

- Collecting future progress data to recommend study materials.
- Reusing all progress data from courses completed years ago to predict employability.

**Timing, collection context, and individual expectations** can alter assessment substantially. Never use a new notice to retroactively authorize every purpose by default.

### 10.2. Systems “Already Holding Data” May Lack Good Records

If the data inventory disagrees with code, reconcile first before approving. **Never build approvals on an outdated diagram** simply to meet a tight project deadline.

## 11. Step 3: Evaluating Purpose Limitation and Reuse

Key question: **how does the proposed purpose relate to the original purpose**, and what processing conditions must be established?

### 11.1. Never Apply “Compatibility” Automatically

Some legal frameworks feature formal **further-processing compatibility tests**; others or specific activities have distinct rules/exceptions. **Never assume every jurisdiction uses one uniform test** or that a “compatible” result replaces basis, transparency, and rights.

Reviewers can weigh meaningful factors:

- **Link between original and new purpose:** do they serve the same activity and reasonable expectations?
- **Collection context:** who provided the data, under what power dynamic or dependency?
- **Data nature:** ordinary, sensitive, children’s data, free-text/inferred?
- **Consequences for individuals:** merely assisting experience vs. impacting rights, opportunities, reputation?
- **Safeguards:** data minimization, access limits, recipient limits, technical and contractual measures.
- **Source and age:** does data collected years ago fit the intended scope?
- **Initial notice and choice:** what were individuals told and what rights did they hold?

### 11.2. Contrasting Examples

**Context A:** using completion status within a course to display the next lesson to the learner themselves. Purpose and impact stay close to delivering the course, yet still warrant checking specific data, recommendation logic, basis, and rights.

**Context B:** using completion status to evaluate job applicants and send inferred scores to recruiting firms. Purpose, recipients, and consequences diverge sharply; **never rely on data availability** to presume validity.

**Context C:** using de-identified group statistics to improve course content. This may be less intrusive than individual profiling, yet still requires checking re-identification risk, purpose, source, and processing conditions.

### 11.3. Assessment Conclusions Must Be Explicit

Recording `compatible = true` is not enough. Document **data scope, rationale, assumptions, risks, applicable conditions, and approver**. When uncertainty remains, record “more information/conditions needed” instead of forcing a conclusion.

## 12. Step 4: Assessing Necessity and Proportionality

Even when a purpose has merit, ask: **which data is actually needed and is there a lower-impact way?**

### 12.1. Field-by-Field Analysis

| Field or Category | Intended Purpose | Questions to Check | Reduction Options |
| --- | --- | --- | --- |
| Internal learner ID | Tie progress to right account. | Need to send externally or keep within service? | Scoped ID or local computation. |
| Completed lessons | Recommend related content. | Need every raw event or just lesson list? | Course-level aggregate. |
| Per-click timestamps | Predict study interest. | Does it truly add value beyond progress? | Lower frequency; key events only. |
| Exact age | Build age-group recommendations. | Need birth date or age band? | Age range if sufficient. |
| Exam scores | Suggest support. | Creates adverse decisions or labeling? | Limit scope; try opt-in support. |
| Email address | Send optional newsletter. | Must it flow through analytics systems? | Keep in delivery service; separate analytics ID. |
| Location data | Study reminders. | Do reminders truly need GPS location? | Use user-set timezone/time. |
| Predicted labels | Suggest assistance. | Reliability, recipients, and consequences? | Compute just-in-time; avoid long retention. |

Do not treat an illustrative table as a pre-approved field list. **Evidence of necessity must match the specific proposed purpose.**

### 12.2. Six Minimization Dimensions

1. **Data types:** which fields can be dropped?
2. **Precision:** needed down to seconds/meters or aggregated bands?
3. **Frequency:** every event or once per milestone?
4. **Subject count:** all users or only feature participants?
5. **Recipients and copies:** who genuinely needs each specific field?
6. **Duration:** how long must raw/inferred data persist?

### 12.3. Compare at Least One Non-Collection or Lower-Data Option

Good approval workflows require proposals to list **less-intrusive alternatives** and why each was accepted or rejected. If group statistics achieve the goal, explain why individual-level profiles are still required, if they truly are.

### 12.4. Do Not Substitute Security for Minimization

Encrypting excessive data does not make its collection necessary. **Strong security is a supporting requirement**, not a substitute for deciding what data should be collected and used.

## 13. Step 5: Assessing Processing Basis and Conditions

At this step, Privacy/Legal owners and business owners must determine **which basis/conditions apply to each processing activity and whether the proposal may proceed**.

### 13.1. Distinguishing Purpose From Basis

Purpose: “Send notifications about a course the learner enrolled in.”

Basis/conditions: the legal ground permitting processing and accompanying requirements, evaluated under the applicable framework.

The two are not identical. A reasonable-sounding purpose **does not specify its basis**, and citing a basis **does not authorize every data category or every recipient**.

### 13.2. Do Not Default to Consent as the Answer

In suitable contexts, consent may be a valid processing basis; in others, different bases or additional conditions apply. Assessment must examine:

- Is consent appropriate and freely given under applicable conditions?
- Is scope specific, transparent, and recordable/withdrawable when required?
- In imbalanced relationships (learner–school or employee–employer), is special scrutiny of voluntariness needed?
- If relying on another basis, must objection, restriction, information, or other safeguards be implemented?
- Do children/guardians or sensitive data trigger separate requirements?

**Publishing a new notice or designing a modal is not proof of valid consent.** Consent to a newsletter never automatically extends to sharing progress with employers.

### 13.3. Document What Remains Unconfirmed

Never fill in “legitimate interest,” “consent,” or another legal term out of coding convenience before assessment. Record **pending_legal_basis_review** and block the activity until an approved conclusion arrives.

## 14. Step 6: Subject Rights and Transparency Notices

A new purpose can alter **what users need to know and which rights they can exercise**.

### 14.1. Disclosures to Review for Updates

- Who is accountable and processes the data.
- Data types, direct/indirect sources, and inferred data.
- New purpose and assessed conditions/basis.
- Recipient categories, vendors, and relevant transfers.
- Retention periods/criteria and major copies.
- Rights and choices under applicable law.
- Significant consequences of profiling or automated decisions when relevant.
- Contact points and request submission paths.
- Notice version, publication timing, and applicability scope.

### 14.2. Publication Differs From Meeting Processing Conditions

Three separate things:

1. Notice text is **approved and published**.
2. Users **receive appropriate communication** at the time/channel required by law and context.
3. New activity is **permitted to start** after corresponding conditions and controls are complete.

Never treat an “effective date” on a webpage as a blanket permit to turn on new pipelines.

### 14.3. Impact on Rights Requests

If inferred data or new recipients are added, the system must support finding and handling relevant data when access, rectification, deletion, restriction, objection, or other rights apply.

For example, when rectifying source progress, predicted scores derived from stale state may need recalculation or invalidation per policy. One cannot update a single DB row and consider all downstream effects resolved.

### 14.4. Existing Users and Historical Data

Determine whether active users, departed users, and historical data are affected. **Notifying new users does not replace conditions governing past users’ data.**

## 15. Step 7: Privacy Impact and Risk Assessment

Risks must be described from the **perspective of affected individuals**, not solely financial risk to the enterprise.

### 15.1. Potential Harms to Surface

- Over-collection or more frequent tracking than needed.
- Using data against expectations or outside original purposes.
- Mislabeling individuals via unreliable inferred profiles.
- Reduced educational/job opportunities or discrimination.
- Disclosing data to instructors, internal teams, or partners lacking need.
- Re-identification from supposedly aggregated/anonymized data.
- Inability to fulfill rights because data has proliferated.
- Extended retention increasing exposure over time.
- Disproportionate impact on children or vulnerable groups.
- Vendors using data in unreviewed ways.

### 15.2. When Is PIA/DPIA Screened?

**At proposal time**, not right before release. If an activity involves significant scale, data types, or risk, a Privacy Impact Assessment (PIA) or Data Protection Impact Assessment (DPIA) may be required under governance programs or applicable legal obligations.

Characteristics to check:

- Profiling or scoring with significant consequences.
- Automated decisions, especially affecting rights/opportunities.
- Sensitive data, children, or vulnerable populations.
- Continuous monitoring, multi-dataset linkage, or re-identification risk.
- Broad sharing, cross-border flows, or new vendor integrations.
- Difficulty explaining, rectifying, restricting, or deleting outcomes.

**No single universal list or threshold** in this lesson mandates PIA/DPIA across all systems. Apply organizational rules and governing laws.

### 15.3. Inherent Risk vs. Residual Risk

- **Inherent risk:** risk before accounting for planned safeguards.
- **Mitigations:** avoid collection, reduce detail, authorize strictly, limit recipients, retention, testing, disclosures, and rights.
- **Residual risk:** risk after safeguards are implemented and **backed by operating evidence**.

Never lower a risk score simply because a ticket titled “Implement privacy controls” was created without running tests.

## 16. Step 8: Checking Recipients, Vendors, and Transfers

New purposes often introduce **new data flows** to external recipients or processing regions.

### 16.1. Questions to Answer

1. Is the recipient an internal unit, a service processor, or an organization processing for its own purposes?
2. Which fields and inferred outputs are actually transferred?
3. Are the recipient’s purposes and data use rights bounded?
4. Are there subprocessors or SDKs auto-transmitting other fields?
5. Through which systems or geographic regions is data stored/transferred?
6. How long does the recipient retain data; can they delete/restrict and support rights requests?
7. Are there exports, logs, or auxiliary model-training uses?
8. Have contracts, technical controls, and applicable legal conditions been assessed?

### 16.2. Partners Do Not Carry a “Purpose License”

A vendor with security certifications or “privacy-friendly” marketing does not prove the organization may send them all data for a new purpose. **Assess actual roles and flows.**

### 16.3. Field Restriction at the Source

Filtering data **after** a vendor receives it does not undo prior transmission. Technical approval must enforce data contracts and prove payloads contain only permitted fields at the egress point.

## 17. Step 9: Checking Retention, Deletion, and Recovery

New purposes may lengthen retention or spawn new copies. Never write “uses existing data” and ignore lifecycle.

### 17.1. Table by Data Category

| Category | What Must Be Decided |
| --- | --- |
| Source data | Reusable, within what scope, under which retention schedule? |
| New events | Log every step or only outcomes? |
| Computed/inferred data | When generated, how updated, how long retained? |
| Warehouse and data marts | Which new copies exist, who reads them, deletion schedule? |
| Caches and indexes | TTL, invalidation triggers, post-deletion recovery? |
| Logs and traces | Contain personal payloads; who has access; retention? |
| Backups | Risk of restoring deleted data or stale consent states? |
| Exports and vendors | Who owns recall/deletion/restriction when needed? |
| Approval records | Which evidence is kept and under what access controls? |

### 17.2. Never Arbitrarily Pick Retention Periods

Never treat “90 days” or “3 years” as a universal legal rule. Determine periods/criteria from purpose, need, and applicable obligations. Developers implement the **approved policy** and flag anywhere deletion is not yet supported by design.

### 17.3. Legacy Data May Persist for Legacy Purposes

If a new purpose is rejected, that does not automatically mean source data must be deleted. Separate **each purpose, basis/condition, and retention schedule**. Conversely, never retain data merely because a new purpose is “proposed” without a decision.

## 18. Step 10: Technical Conditions and Privacy by Design

A purpose approval decision must translate into **enforceable constraints**.

### 18.1. Control Checkpoints

- **Frontend:** timely info and choices, minimal form fields.
- **API:** authn, authz, schema, source/subject IDs, field controls.
- **SDK:** config, init triggers, event inventory, recipients, choice state.
- **Event bus/queue:** consumer allowlists, TTL, replay, backlog handling.
- **ETL/warehouse:** data flows, purpose isolation, derived fields, query limits.
- **AI pipeline:** inputs, outputs, sources, reliability, output consumers, execution conditions.
- **IAM/authorization:** permissions by role, subject, resource, and purpose.
- **Retention/deletion:** TTL, batch jobs, copies, backups, rights execution paths.
- **Monitoring/logging:** drift detection without generating excess data.
- **Vendors/exports:** payload caps and recipient checks.

### 18.2. Missing Conditions Require a Gate

Do not turn on live data processing merely because code merged or part of a doc was signed. Testing with synthetic data, UI prep, or dark feature flags may proceed within allowed scope, but **the switch enabling live processing must wait until conditions are satisfied**.

### 18.3. Decisions Must Bind to Versions

A purpose may be approved with conditions: “current learners only, in-course progress data, no external transfer, retention per schedule X.” If developers add a vendor or historical data, that is a **change requiring reassessment**, not covered by the word “approved.”

## 19. End-to-End Workflow From Proposal to Operations

A ten-step reference workflow. Organizations may merge steps, yet should preserve **explicit decision gates**.

### Step 1 — Initiate Request

Business/Product states purpose, value, scope, owner, version, and target date. Even pure tech-migration requests still submit screening for data and recipient changes.

### Step 2 — Screening

Determine new/expanded purpose vs. change of means; check legal review, Privacy Risk/PIA, and vendor triggers.

### Step 3 — Verify Actual Data Reality

Data owner/Engineering confirms existing data, sources, recipients, retention, notices, and choice history. Update inaccurate data maps first.

### Step 4 — Review Purpose Limitation and Basis

Privacy/Legal and business owners assess suitability, reuse feasibility, applicable conditions, impacts on subject groups, and undecided points.

### Step 5 — Minimization and Alternatives

Compare non-processing, aggregation, precision reduction, subject/recipient caps, or other options. Record reasons for choosing and rejecting alternatives.

### Step 6 — Risks and Controls

Assess consequences, PIA/DPIA when needed, rights, transparency, vendors, retention, and security; assign safeguard owners.

### Step 7 — Governance Decision

Authorized authority decides **conditional approval, revision request, deferral, or rejection**; record rationale and blocking conditions. Avoid vague approvals lacking scope.

### Step 8 — Implement and Update Documentation

Engineering/Data/UX implement exact fields, permissions, SDKs, notices, choices, and retention; update data inventory, policies, flow maps, contracts/assessments where relevant.

### Step 9 — Readiness Testing and Scoped Activation

Verify live-data logic meets conditions, including network errors, retries, existing users, consent withdrawal, translations, caches, background jobs, and recipients. Enable only once required conditions pass.

### Step 10 — Monitor and Review Changes

Monitor actual flows, risks, purpose drift, and emergent purposes; re-review whenever fields, recipients, models, scope, or applicable laws change.

~~~mermaid
flowchart TD
    A["Proposal for new purpose or data reuse"] --> B["Screening: new purpose, risk, or new recipients?"]
    B --> C["Verify prior purpose, sources, and data flow"]
    C --> D["Assess conditions, purpose limits, and rights"]
    D --> E["Minimization, alternatives, risk/PIA when needed"]
    E --> F{"Sufficient basis and conditions to decide?"}
    F -- "Not yet" --> G["Request clarification, narrowing, or extra review"]
    G --> C
    F -- "Yes" --> H{"Authorized authority decides"}
    H -- "Reject" --> X["Do not use data for proposed purpose"]
    H -- "Revise or defer" --> G
    H -- "Conditional approval" --> I["Record decision, conditions, and owner"]
    I --> J["Implement data contract, notice, rights, and retention"]
    J --> K{"Release gate tests pass?"}
    K -- "Fail" --> L["Keep feature disabled; remediate"]
    L --> J
    K -- "Pass" --> M["Activate processing within approved scope"]
    M --> N["Monitor, detect drift, and review changes"]
~~~

This diagram depicts a **governance mechanism** and does not by itself determine the legality of any concrete activity.

## 20. Workflow Statuses to Distinguish

| Status | Meaning | Permitted to Run New Purpose on Live Data? |
| --- | --- | --- |
| **Draft** | Proposal being drafted. | Not under this status. |
| **Submitted** | Request submitted with owner assigned. | Not yet. |
| **NeedsInformation** | Missing data, purpose, or assessment details. | Not yet. |
| **UnderReview** | Teams actively evaluating. | Not yet. |
| **ConditionallyApproved** | Agreed on scope subject to specific conditions. | **Only once all pre-processing conditions are verified**; status alone is insufficient. |
| **ApprovedReady** | Decision and procedural readiness evidence complete. | May deploy within permitted scope. |
| **Active** | Processing per locked version. | Within active conditions, monitored. |
| **ChangesRequested** | Proposal needs revision. | Do not activate unready proposal. |
| **Deferred** | Postponed due to conditions/timing. | Do not activate incomplete proposal. |
| **Rejected** | Not approved. | Do not process for rejected purpose. |
| **Suspended** | Active purpose paused due to conditions/risk. | Comply with restriction/suspension decision. |
| **Retired** | Purpose ended; manage remaining data lifecycle. | Do not continue active processing. |

Governance statuses matter only when **systems enforce them**. An “Approved” badge on a dashboard does not authorize a service to run on arbitrary data.

## 21. Sample New Purpose Proposal Record

~~~yaml
new_purpose_request:
  request_id: PUR-EXAMPLE-004
  status: submitted_for_screening
  version: 1
  proposer:
    role: learning_product_owner
    accountable_business_owner: assigned_role
  current_processing:
    purpose_id: display_course_progress
    data_inventory_ref: current_inventory_to_verify
    notice_version_ref: current_notice_to_verify
    historical_data_in_scope: false
  proposed_processing:
    purpose_id: optional_course_recommendations
    description: "Recommend next lessons from current course progress"
    intended_benefit: "Help learners continue relevant content"
    prohibited_secondary_uses:
      - employment_screening
      - advertising_partner_profiles
    subjects:
      - learner
    data_sources:
      - current_course_progress
      - lesson_topic_catalog
    proposed_fields:
      - learner_scoped_reference
      - current_course_id
      - completed_lesson_ids
    inferred_outputs:
      - recommended_lesson_ids
    external_recipients: []
    processing_scope:
      product: learning_platform
      audience: enrolled_learners
      geographic_scope: requires_confirmation
  privacy_review:
    purpose_relation_review: pending
    applicable_basis_and_conditions: pending
    minimization_alternatives: to_be_documented
    transparency_and_choice: pending
    rights_and_deletion: pending
    pia_dpia_screening: pending
    residual_risk: pending
  technical_requirements:
    data_contract_ref: pending
    access_control_tests: required
    no_unapproved_field_tests: required
    job_and_retry_tests: required
    derived_data_retention_ref: pending
    vendor_flow_validation: required_if_added
  decision:
    authority: assigned_approver
    outcome: not_decided
    conditions: []
    decision_at: null
  release_gate:
    processing_activation_allowed: false
    evidence_refs: []
  review_triggers:
    - new_data_field
    - historical_data_reuse
    - new_external_recipient
    - new_model_output
    - expanded_purpose
    - changed_retention
~~~

**This is illustrative YAML, not an approved record.** `pending`, `to_be_documented`, and `false` values must be resolved or kept as blockers per workflow. Never treat a `"purpose_id"` string as automatic legalization.

## 22. Approval Decision Register (Decision Record)

The proposal record and the decision record are distinct, related artifacts.

### 22.1. What Must the Decision Record Capture?

- Request ID, version ID, and reviewed proposal content.
- Data subjects, purpose, data types, sources, recipients, retention, and scope.
- Compatibility/basis/condition assessments, alternatives considered, and risks.
- Conclusion: **conditional approval / scoped approval / revision requested / deferred / rejected**.
- Key rationale, assumptions, and residual risks.
- Conditions required **before enabling live processing**, with owners and verification evidence.
- Authorized approver/body, timestamp, and content version.
- Review milestones, change triggers, and halt/revocation criteria.
- Linked documents: PIA/DPIA, vendor review, data inventory, notice, test evidence.

### 22.2. Avoid “Blanket Approval for Any Use”

A decision saying “allowed to use learning data for AI” is too vague unless it specifies:

- What AI does and for which subject groups?
- Which source or inferred data is used?
- Whether AI only suggests or drives significant decisions?
- Whether data leaves externally or stays internal?
- Who views outputs and how long they are kept?
- When expanding models or vendors requires re-review?

**Scope is part of the decision.** Exceeding scope requires a change-assessment path.

### 22.3. Approval Does Not Mean Execution Passes

A decision record may say “approved on condition data does not leave the platform.” If an SDK still fires outbound requests, the **release gate fails** despite the approver’s signature.

## 23. Pseudocode for a Pre-Deployment Gate

Technical policy can tie `purpose_id` to approved decisions. Pseudocode:

~~~text
function canActivateProcessing(purposeRequest, deployment):
    decision = loadApprovedDecision(purposeRequest.id)

    if decision is missing or decision.outcome not approved:
        return BLOCK_ACTIVATION

    if deployment.purposeVersion != decision.approvedVersion:
        return REQUIRES_CHANGE_REVIEW

    if not allRequiredConditionsVerified(decision, deployment):
        return BLOCK_ACTIVATION

    if not dataContractMatchesApprovedFields(deployment):
        return BLOCK_ACTIVATION

    if not recipientsMatchApprovedScope(deployment):
        return BLOCK_ACTIVATION

    if not noticeAndUserRightsControlsReady(deployment):
        return BLOCK_ACTIVATION

    if not retentionAndDeletionControlsReady(deployment):
        return BLOCK_ACTIVATION

    if not applicableConsentOrChoiceEnforcementReady(deployment):
        return BLOCK_ACTIVATION

    return ACTIVATE_ONLY_APPROVED_SCOPE
~~~

Pseudocode **must not serve as a legal decision engine**. `conditionsVerified` functions must rely on human-approved records and live-system tests; never let clients or deploy scripts set `approved = true`.

### 23.1. Conditions Must Cover Batches and Existing Data

Do not block only new frontend screens. An ETL may already be scheduled on historical data; an AI job may run independently. The release gate must cover **all real flows that could launch**, including backfills, retries, jobs, vendors, and legacy app versions where applicable.

## 24. Cases Rejected or Requiring Revision

An effective workflow does not assume every proposal ends in “approved.”

### 24.1. Reasons to Halt or Narrow Scope

- Purpose is vague or need is unproven.
- Data is excessive while a less-intrusive alternative suffices.
- No appropriate processing conditions can be established under applicable rules.
- Users cannot be informed or required choices cannot be enforced.
- Impactful model lacks verified reliability/review rights.
- Unresolved risks involving children’s or sensitive data.
- Vendors receive or use data outside controllable boundaries.
- Rights, retention, or deletion cannot execute per applicable conditions.
- Indications of using initial data for an entirely unrelated activity outside assessed scope.
- Residual risk is unacceptable to authorized governance or mandatory conditions cannot be met.

### 24.2. Rejecting One Option Need Not Reject Every Solution

For instance, a team wants to send full study behavior to a recruiting partner. That processing can be rejected while exploring **non-personal formats, suitable aggregates, or learner-initiated sharing**. Still, the alternative **must be assessed separately** for its real purpose and conditions.

### 24.3. Decisions Need Clear Rationale and Feedback Paths

Proposers need to know **which condition failed, where the design can change, and whom to consult**. Avoid vague refusals like “privacy says no” when you can pinpoint which purpose, field, or safeguard remains unproven.

## 25. End-to-End Scenario A: Lesson Recommendations From Progress

**Hypothetical context:** the platform uses learner ID, lesson ID, and completion status to display progress. Product wants to suggest relevant next lessons after each completion.

### 25.1. Initial Proposal

The team proposes capturing every click, mouse movement duration, device location, and multi-year history so AI “understands learners deeply.”

Approval questions:

- Is the real outcome **appropriate next lessons**, or building long-term learner profiles?
- Would the current course and active course progress suffice?
- Is an external model needed, or are internal rules enough?
- Does it generate “weak learner” labels or decisions affecting learning opportunities?
- Is historical data permitted for reuse under this purpose?
- How are learners informed, given choices, and enabled to exercise rights under applicable conditions?

### 25.2. Reduced-Scope Alternative

The team tests an option using only **current course, topics, and completed lessons**, excluding email, location, and cursor telemetry. Recommendations can be computed when opening the screen rather than storing long-term profiles.

Assessment outcomes may include:

- Require purpose and condition review for learning recommendations.
- Keep data within current course scope.
- No external sharing without separate review.
- Define retention for recommendation outputs and updates when progress is rectified.
- Provide notice and choice mechanisms if required by applicable conditions.
- Test APIs, SDKs, jobs, caches, and learner rights.
- Enable only for approved user groups and data sources.

This is an **illustrative conditional approach**, not an assertion that such a purpose is always permitted.

### 25.3. Sample Acceptance Criteria

~~~gherkin
Feature: Lesson recommendations under approved purpose

  Scenario: Open feature with minimal data
    Given recommendation purpose for the current course is approved and conditions are met
    And the learner has access to the active course
    When the learner opens recommendations
    Then the system uses only fields and sources approved for the purpose
    And does not collect GPS, micro-clicks, or cross-course data
    And results are visible only to the authorized subject

  Scenario: Client sends fields outside the data contract
    Given a request containing advertising_identifier outside approved scope
    When the API validates the data contract
    Then the out-of-scope field is neither stored nor forwarded
    And logs do not record raw rejected field values

  Scenario: Shifting to multi-year historical analysis
    Given approval covers only current course progress
    When a job is configured to read multi-year historical data
    Then the new activity does not activate under the old approval
    And the system creates or routes a new scope review request
~~~

Tests must be translated into code and assessed real conditions; one passing UI test does not cover every path.

## 26. End-to-End Scenario B: Using Progress for Hiring Screening

**Context:** a partner company wants completion scores, study duration, and predicted labels to rank job candidates. They suggest “just add a clause in the notice and a checkbox.”

### 26.1. Why This Demands Deep Assessment

- **Purpose:** shifts from learning support to employment opportunity evaluation.
- **Recipient:** external enterprise with its own purposes.
- **Consequences:** impacts career opportunities and reputation.
- **Inferred data:** scores/labels may be inaccurate or biased.
- **Original collection context:** learners likely did not expect hiring evaluation.
- **Rights and choices:** differing legal conditions may apply depending on governing law.
- **Minimization:** learner-initiated certificate sharing could replace detailed behavioral logs.

### 26.2. A Proper Process May Reach Multiple Outcomes

- **Reject** transferring granular out-of-purpose data.
- **Require narrowing** to learner-provided items after assessment.
- **Defer** until rights, impact, and recipient conditions are complete.
- **Redesign** into a feature where learners download/verify their own certificates; still requires assessing suitability and data protection.

**Never treat a checkbox as a cure-all for risk** and never infer from this example that one option is automatically lawful everywhere.

## 27. End-to-End Scenario C: Anti-Fraud Analytics

A security team wants login logs to detect account abuse. Protecting the system differs from marketing or recommendations, yet still requires evaluating **necessary scope**.

### 27.1. Questions to Answer

- Which signals are genuinely needed to detect unauthorized access?
- Is retaining full request bodies and homework submissions necessary?
- Does log retention fit security purposes and related obligations?
- Who gets access, and can logs be reused for performance management?
- Do SIEM/APM recipients receive identifiers or personal content?
- Can detection outcomes falsely lock users out or revoke access?
- How are error correction, review requests, and applicable rights supported?

### 27.2. Crucial Distinction

Not all security processing requires consent; however, **never use the label “security” to sweep in unlimited collection**. Governance must still evaluate purpose, minimal data, rights, recipients, and retention.

## 28. Managing Change After a Purpose Is Approved

Approval is **scoped to a version**, never an unlimited expansion license.

### 28.1. Triggers Requiring Reopen

- Adding data fields, new sources, or higher granularity/frequency.
- Reusing historical data outside approved scope.
- Adding subject groups, especially children.
- Adding SDKs, models, vendors, or processing regions.
- Generating new inferred outputs or consequential decisions.
- Expanding viewers or export permissions.
- Extending retention or changing storage/backup locations.
- Changing processing basis/conditions, notices, or choice mechanisms.
- Reusing outputs for another secondary purpose.
- Discovering code processing data different from approved records.
- PIA, audit, or incident findings surfacing new risks.

### 28.2. Do Not Auto-Apply New Decisions to Old Data

Approval v2 may apply only from a certain cutover date. Specify **which data, which users, which purpose, and when**; never let backfill jobs scan all history by default.

### 28.3. Suspending or Retiring a Purpose

If conditions are no longer met, assess scoping/suspending processing, handling generated data, statutory notices/remedies, and status updates. When a purpose ends, handle retention, rights, vendors, models, and copies; **do not merely delete a UI button**.

## 29. Purpose Versioning and Technical Traceability

A decision must link to **enforced rule versions**.

| Artifact | What to Link | Why |
| --- | --- | --- |
| Purpose/scope | Purpose ID + version | Avoid applying old decisions to new activities. |
| Governance decision | Request ID, decision ID, conditions | Know who approved what. |
| Data contract | Schema/event/API version | Enforce fields and consumers. |
| Notice | Notice version/locale/audience | Track what users were told and when. |
| Consent/choice | Purpose/choice text version and state | Avoid extending old choices to new scope. |
| Vendor approval | Recipient/contract/configuration | Verify actual sharing flows. |
| Retention | Policy version and system mapping | Prevent keeping data beyond purpose. |
| PIA/risk review | Assessment ID and safeguards | Trace residual conditions/risks. |
| Test evidence | Build/deploy and scenarios | Prove implementation matches decision. |
| Change ticket | Diff and review triggers | Know when reassessment must reopen. |

### 29.1. Bidirectional Traceability

From **purpose**, locate every API, field, store, and recipient; from any **field/event/job**, trace back to an approved purpose. If a pipeline lacks a clear purpose or owner, treat it as a gap to resolve rather than tagging it “general analytics.”

## 30. Pre-Activation Testing and Acceptance

### 30.1. Critical Test Suite

| Scenario | Expected Outcome |
| --- | --- |
| No valid decision record | New processing remains blocked. |
| Decision exists but conditions unmet | Remains inactive. |
| Field added outside data contract | Not collected/stored/transferred out of scope; logs hide raw value. |
| New consumer/vendor | Triggers review before transferring live data. |
| User did not choose/declined where consent needed | Activity needing that state does not execute. |
| Consent withdrawn or choice changed | Relevant processing points update per conditions. |
| User switches accounts on device | No cross-subject mixing of choices or data. |
| Background jobs and retries | Do not rely on stale state to bypass current limits. |
| Cross-class/course access | No disclosure outside authorized resources. |
| Inaccurate inferred data | Path exists to rectify/recompute and contain consequences. |
| Retention job | Data processed per approved schedule and exceptions. |
| Backup restore | Does not reactivate stopped processing or restricted data unlawfully. |
| Locale-matched notice/choice | Accurate content and scope per user; never assume consent. |
| Data exports | Permitted fields/subjects only via secure destinations. |

### 30.2. Test Actual Flows and Permissions, Not Just Configs

A clean policy file bypassed by code is still a failure. Inspect **UI, APIs, SDKs, queues, ETLs, warehouses, models, exports, and vendors** per real architecture.

### 30.3. Evidenced Readiness Conclusion

Before switching to Active, verify:

- Which approval conditions passed, with attached evidence.
- Which tests ran on the exact deployment build.
- Whether exceptions have accountable owners and valid decisions.
- Which risks remain unresolved and whether they block release.
- Whether halt/rollback plans and monitoring are ready.

Never tick “pass” when any condition remains unverified.

## 31. Monitoring Purposes in Production

Even after approval, activities can suffer **purpose drift**.

### 31.1. Drift Signals

- Events emit fields absent from approved lists.
- ETL pulls data into a new report or model.
- A vendor SDK changes defaults and collects more data.
- Another team reads a data mart for hiring or marketing.
- Features roll out to new regions or minors.
- Data lingers past retention because cleanup jobs failed.
- Users opt out yet events continue firing.
- Notice changed while system stayed unchanged, or vice versa.

### 31.2. Appropriate Monitoring Practices

- Reconcile live schemas and consumers against data contracts.
- Audit configs, permissions, and outbound data paths.
- Monitor retention and overdue records.
- Periodically test choice states and DSAR workflows.
- Gate SDK/model/vendor updates via change review.
- Maintain risk reporting and deviation handling with owners.
- Avoid collecting excessive personal data merely to measure governance quality.

### 31.3. Use Findings to Fix Real Operations

If a job uses data out of scope, **do not simply rewrite the purpose register to match bad behavior**. Assess the activity, contain impact, check obligations, fix code/configs, and update docs only after proper decisions.

## 32. Measuring Approval Process Effectiveness

| Metric | Reference Measurement | Caution |
| --- | --- | --- |
| **% of changes screened** | Relevant changes assessed / identified changes. | Do not exclude SDKs, ETLs, models, and vendors from denominator. |
| **% of proposals with verified truth** | Requests with verified inventory/flow/owner / in-scope requests. | Attaching outdated diagrams does not count. |
| **% evaluating lower-data options** | Proposals analyzing less-data alternatives. | Measure rationale quality, not page count. |
| **Open conditional decisions** | Conditions still pending prior to activation. | Never let “approved” hide blockers. |
| **Gate pass rate** | Releases with complete tests/conditions / releases activating processing. | Verify technically, not just checkboxes. |
| **Out-of-scope fields/recipients** | Drift caught by schema/flow checks. | Rising counts may reflect better detection. |
| **% of purposes with owner & retention** | Purpose register entries with owners/schedules. | Unexplained “N/A” is invalid. |
| **Time to decision** | From complete submission to decision by change tier. | Never trade speed for skipping review. |
| **Re-reviews triggered by change** | Changes in fields, recipients, scope, PIA, rights. | Few re-reviews is not automatically good. |
| **Purpose-related rights/incidents** | Actual discovered purpose deviations. | Tie to root causes and fixes, not ticket counts alone. |

A good process is not the one approving **the most proposals**; it is the one **blocking unsuitable processing and enabling valid ones clearly within scope**.

## 33. Common Misconceptions

| Misconception | Problem | Better Practice |
| --- | --- | --- |
| **“Data already exists, so we can reuse it.”** | Original purpose and conditions may differ. | Evaluate reuse, scope, and rights. |
| **“Just update the privacy notice.”** | Text does not legalize an activity. | Review purpose, conditions, risks, and enforcement. |
| **“A consent checkbox is enough.”** | Consent is scoped and may not fit; other rights still apply. | Assess basis, transparency, choice, and safeguards. |
| **“No new collection means no review.”** | Reusing and joining existing data still carries impact. | Trigger review on new outcomes, recipients, or purposes. |
| **“Only swapping vendors, so no privacy impact.”** | Recipients and processing regions may change. | Assess vendor, data flow, and conditions. |
| **“Product wants it, so Product approves.”** | May lack specialist checks and authority. | Apply RACI and proper separation of duties. |
| **“Privacy Officer signed, so we’re done.”** | Code, SDKs, permissions, or retention may be wrong. | Separate decision from release readiness. |
| **“Analytics covers all AI.”** | Outputs, harms, and new sources may differ. | Specify concrete purposes and expansion triggers. |
| **“Keep extra data in case it’s useful later.”** | Lacks proven current need or retention limit. | Assess current purpose and minimization. |
| **“We only share hashed data.”** | Hashes can still allow linking, not true anonymity. | Check auxiliary sources, recipients, and re-identification. |
| **“One-time approval lasts forever.”** | Scope, technology, and laws evolve. | Versioned decisions and re-review triggers. |
| **“Deleting primary DB is enough.”** | Copies live in warehouses, logs, backups, vendors. | Trace full lifecycle and deletion rules. |
| **“Zero complaints means low risk.”** | Issues may be undetected or invisible to users. | Inspect actual systems, monitor, check harms. |
| **“Approved proposal means backfill everything.”** | Historical data may lie outside scope. | Separate gate for historical reuse. |

## 34. Practical Exercise: Reviewing a Proposed Purpose

**Prompt:** A learning platform wants to use lesson completions, login durations, and support notes to compute a “career suitability index,” then send rankings to a recruiting partner. Product frames the benefit as “helping learners find jobs”; engineering notes it is quick because the data already exists. The team proposes adding a clause to the notice and an “I agree” button.

### 34.1. Question Groups to Raise

**Purpose:** Is the true output helping individuals choose jobs, or ranking candidates for third parties? Who uses results to decide?

**Data:** Are support notes really needed? Do they contain sensitive details, third parties, or unrelated context? Could learner-shared certificates suffice?

**Sources and timing:** Under what disclosures/conditions was old data collected? Is retroactive use being requested?

**Basis and rights:** Which processing conditions, restrictions, transparency, and choices apply under governing law? Would proposed consent meet validity conditions given the platform–learner relationship?

**Consequences:** Could predicted scores carry errors, bias, harm opportunities, or create adverse labels?

**Recipients:** For what purpose does the partner use scores, how long do they keep them, may they share onward, and can they honor rights?

**Technical:** Which flows compute scores, who accesses them, and are accuracy checks, minimization, retention, rectification, and rollback designed?

**Approval:** Is a PIA/DPIA or specialist review needed? Who holds authority to decide? Which conditions must complete before release?

### 34.2. Sample Conditional Conclusion

Do not approve the proposal **as currently described** merely because data exists and a checkbox is offered. Instead:

1. Require **clarifying the exact purpose** and decision-makers.
2. Hold any flow sending data to recruiters until conditions are met.
3. Evaluate a less-intrusive design, such as learners actively sharing certificates.
4. Assess source data, basis, rights, risks, and vendors in context.
5. If redesigned, submit a fresh review; **never treat an alternative as automatically valid**.

This conclusion illustrates **grounded decision-making and preserving the release gate**, without confirming specific legal obligations.

## 35. Self-Check Questions

**Q1.** Does adding a new UI screen using data for the exact old purpose always constitute a new purpose?

*Hint:* Not necessarily. Examine actual outcomes, data, recipients, rights, and impact; changing means can still trigger other reviews.

**Q2.** May data validly collected for learning progress be used automatically for recruitment?

*Hint:* No. Must assess differing purpose, reuse conditions, recipients, consequences, transparency, and rights.

**Q3.** If all users click “I have read the notice,” does that mean everyone consented to a new purpose?

*Hint:* No. Notification and consent are distinct, and consent is valid only under applicable conditions.

**Q4.** Is RACI a mandatory legal liability chart identical across all organizations?

*Hint:* No. It is a task-division tool requiring tailoring to each organization and real legal obligations.

**Q5.** Why must approval bind to data versions and scope?

*Hint:* To prevent applying one narrow decision to out-of-scope fields, recipients, purposes, or historical data.

**Q6.** May live processing jobs start when status is “ConditionallyApproved” before rights and retention tests finish?

*Hint:* Not based on status alone. Pre-processing conditions must be completed and verified per workflow.

**Q7.** When should PIA/DPIA screening happen?

*Hint:* At proposal time, based on law, data, scale, technology, consequences, and risk; never wait until right before release.

**Q8.** Does using an already-contracted vendor automatically cover a new purpose?

*Hint:* No. Must examine contracts, roles, transferred data, purposes, regions, and new conditions.

**Q9.** Why must deletion/retention be evaluated before approving a purpose?

*Hint:* Data spreads to warehouses, AI models, logs, backups, and recipients; without upfront lifecycle design, rights become hard to enforce.

**Q10.** A purpose is active, and an SDK begins collecting an extra field. What must happen?

*Hint:* Treat as a change trigger, compare against approved scope, contain impact if needed, review, and test before allowing out-of-scope processing.

## 36. Pre-Decision and Pre-Release Checklists

### 36.1. Before Signing the Decision

- [ ] Purpose stated **specifically, with boundaries and observable outcomes**.
- [ ] Proposer, owner, reviewers, and authorized decision-maker identified.
- [ ] Original purpose, new purpose, and relationship between them documented.
- [ ] New data, historical data, indirectly received data, and inferred data separated.
- [ ] Data inventory and data flow map reconciled with actual systems.
- [ ] Subject groups identified, including children or protected groups where present.
- [ ] Processing conditions and reuse feasibility assessed under applicable law.
- [ ] Consent not used as a shortcut or substitute for transparency.
- [ ] Necessity, proportionality, and lower-data alternatives analyzed.
- [ ] Data types, precision, frequency, recipients, and retention specified.
- [ ] AI/inferred models, reliability, consequences, and automated decisions assessed.
- [ ] Vendors, recipients, and relevant transfers reviewed.
- [ ] Rights, notices, and choices to support defined.
- [ ] PIA/DPIA screening or risk assessment conducted as warranted.
- [ ] Residual risks have supporting evidence/assumptions and accountable owners.
- [ ] Approval record states scope, version, conditions, owner, and re-review triggers.
- [ ] Unverified items explicitly marked **pending**, never treated as passed.

### 36.2. Before Enabling the New Purpose on Live Data

- [ ] Decision is active and matches deployed **version, subjects, purpose, data, and recipients**.
- [ ] Data contracts/schemas introduce no out-of-scope fields.
- [ ] APIs, SDKs, jobs, ETLs, warehouses, and vendors enforce controls at proper checkpoints.
- [ ] Access and export permissions tested at resource level.
- [ ] Notices/contextual disclosures match actual operations and are published/delivered where required.
- [ ] If purpose relies on consent, state is checked before processing and changes/withdrawals are supported per conditions.
- [ ] Retention, data lineage, rectification/deletion, and copies have proper design/tests.
- [ ] Historical data is not automatically backfilled past approved scope.
- [ ] Vendors receive only assessed fields, regions, and purposes.
- [ ] Error, retry, offline, and restore cases do not bypass conditions.
- [ ] Test evidence, drift monitoring, ops owner, and response runbook exist.
- [ ] Blockers resolved or properly decided; status flags never flipped to hide gaps.
- [ ] Scoped halt or restriction plan exists if conditions cease to hold.

## 37. Summary

The **new purpose approval process** ensures a business need **does not automatically become a license to use personal data**. Organizations must compare old and new purposes, inspect collected data, reuse compatibility, necessity, processing basis/conditions, transparency, rights, recipients, retention, and individual impact before introducing new activities into production.

A strong workflow features **clear inputs, delineated roles and authority, screening, specialist evaluation, less-intrusive options, PIA/DPIA when needed, conditional decisions, release gates, testing, and change monitoring**. Outcomes must not remain on paper: every condition must trace to **APIs, SDKs, jobs, data stores, choices, notices, recipients, deletion, and operations**.

Within **SECURITY_DATA_PROTECTION_PRIVACY**, purpose governance anchors **Privacy by Design** across the entire data lifecycle: **establish why data is needed first, minimize collection, explain honestly, enforce rights and sharing/retention limits, and re-evaluate whenever purposes or risks change**.

**Key conclusion:** A new purpose should activate only when **an authorized decision exists, applicable conditions are met, and systems prove they process data strictly within approved scope**. If any of the three is missing, the right response is not “rewrite policy to fit,” but **clarify, redesign, defer, or halt the new activity**.
