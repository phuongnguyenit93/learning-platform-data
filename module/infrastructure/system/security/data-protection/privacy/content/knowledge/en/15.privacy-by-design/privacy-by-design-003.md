# Embedding Privacy into the Requirements Phase

In the **Privacy by Design** chapter of the **SECURITY_DATA_PROTECTION_PRIVACY** module, privacy protection should not be "adding a consent screen" after the product has finished development. If the project team waits until APIs, databases, telemetry SDKs, and partners are fully integrated before asking whether data is genuinely necessary, changes become expensive and tend to leave behind copies or hard-to-control processing flows.

**Embedding privacy into the requirements phase** means turning privacy questions into **verifiable product decisions, functional criteria, technical constraints, and acceptance conditions right when an idea forms**. Before designing databases or writing code, the team needs to define: which purpose may be pursued, who is affected, what data is truly needed, where it comes from, what outputs are produced, how it is used and shared, how long it is kept, which rights or choices must be supported, and which risks must be resolved.

For example, a requirement to "build a smart lesson recommendation feature" does not state whether the system must capture mouse movements, store study timestamps by the second, use exam scores, analyze children's data, or share learning history with an AI vendor. A good requirements specification must establish **data processing boundaries before the architecture is locked in**.

This lesson uses a learning platform as a running case study aligned with the module scope: protecting privacy from purpose specification, data minimization, transparent notice, and consent/choice through data subject rights, sharing governance, retention, deletion, and privacy impact assessment. **Illustrative requirements are not automatically legal requirements of any particular country**; the organization must determine applicable regulations and processing conditions based on context.

> **Key message:** Privacy by Design in the requirements phase is not a "legal checked" box in a checklist. It means building purpose limits, data necessity, subject rights, and risk mitigations into **the definition of what the product will build, will not build, and what "done" means**.

## 1. Learning Objectives

After this lesson, learners can:

1. Distinguish **privacy requirements**, **information security requirements**, **legal obligations**, and **design decisions** that are related yet distinct.
2. Run a **discovery/requirements review** to identify data subjects, purposes, legal bases/conditions, data categories, recipients, and expected impacts.
3. Translate principles such as **purpose limitation**, **data minimization**, **privacy by default**, **transparency**, **sharing governance**, **storage limitation**, and **rights support** into measurable, testable requirements.
4. Write user stories, acceptance criteria, non-functional requirements, and privacy error/exception cases.
5. Identify unverified **privacy assumptions** and establish release-blocking gates before they become real-world risks.
6. Use data flow diagrams, field inventory tables, traceability matrices, and requirement record templates across Product, Engineering, Security, Privacy/Legal, Operations, and other teams.
7. Recognize when to escalate assessment, conduct a PIA/DPIA, or revisit the purpose — without turning PIA into an end-of-project formality.
8. Design a verification trail from **purpose → requirement → design → test → operations** and enforce change control when data or purposes change.

## 2. What Is Privacy in the Requirements Phase?

The **requirements phase** is when the team defines the problem to solve, users, scope, desired outcomes, constraints, and acceptance criteria. In Agile, this may happen continuously through discovery, epic refinement, user stories, and sprint planning rather than a standalone waterfall phase.

**Privacy by Design** requires assessing and reducing privacy risks **from the beginning and throughout the lifecycle**, rather than merely securing data after collection or patching notices after a feature launches.

During requirements, the team must make decisions on:

- **Purpose:** what outcome does the processing serve, and is it within the defined scope?
- **Subjects:** whose data is involved, and are children or groups needing special protection affected?
- **Data:** which categories, granularity, frequency, and scope are genuinely required?
- **Sources:** user-provided, automatically logged, received from partners, or inferred data?
- **Basis/conditions:** which processing conditions apply to the proposed activity under applicable law?
- **Pathways:** which systems, staff, recipient groups, or countries does the data reach?
- **Retention:** until when is it kept, and are deletion/restriction mechanisms suitable?
- **Rights/choices:** what information, decisions, and rights can affected individuals exercise?
- **Risks:** how could bias, excessive tracking, disclosure, re-identification, or out-of-purpose use happen?
- **Evidence:** who approves, and what checks show those conditions have been implemented?

### 2.1. Distinguishing Requirements from Promises

"We respect privacy" is a **value statement**, not an acceptable requirement.

"The service records only lesson ID, internal learner identifier, and completion status when a lesson ends; it does not record GPS coordinates or mouse movement traces for the progress display feature" is a **concrete design requirement**, testable via schema, payloads, and tests.

"Users can delete their data" is also insufficient: it is necessary to specify **data categories, submission channel, recipients, retention exceptions, sync points, verification method, and completion states** under approved law and business rules.

### 2.2. Privacy Does Not Equal Security

| Question | What security typically focuses on | What does privacy add? |
| --- | --- | --- |
| Who reads data? | Identity, permissions, encryption, and unauthorized access. | Does that person **need the data for a valid purpose**? |
| Which data is stored? | Confidentiality and integrity of data held. | Is it **necessary to collect, retain, or generate** that data at all? |
| Data used for AI? | Protecting pipelines and models. | Purpose, necessity, inferences, expectations, impact, and individual rights. |
| Data sent to partners? | Channel encryption, recipient authentication. | Which **fields, for what purpose, and for how long** may the partner receive? |
| Data deletion? | Secure erasure and storage sanitization. | When **should or must it be deleted**, which rights apply, and which exceptions require retention? |

A well-encrypted database can still hold information that is **unnecessary or used for an improper purpose**. Security is therefore necessary but not sufficient for privacy.

## 3. Why Is the Requirements Phase the Best Intervention Point?

A data field can appear very early in a product story: "Collect device info too for future analytics." If the team accepts it without evaluation, that field can flow through forms, APIs, event streams, logs, data warehouses, dashboards, exports, and third-party integrations. Removing it later requires modifying many systems.

Comparing two approaches:

| Decision | Privacy checked right before release | Privacy embedded into requirements |
| --- | --- | --- |
| New purpose | Discovered once pipelines are already built. | Explained and assessed before locking scope. |
| Excess data | Must fix SDKs, databases, and running ETL jobs. | Excluded from contracts from the beginning. |
| User declines | Must retrofit toggles after SDK already collected by default. | States and enforcement gates designed before data generation. |
| Recipients | Partner already integrated before contract review. | Recipient conditions and scope become implementation requirements. |
| Retention/deletion | Unclear where derived data and caches live. | Retention schedules and deletion paths assigned owners in data design. |
| Access/rectification rights | Must build export features afterward. | Data lineage and rights touchpoints considered when defining APIs. |
| PIA/DPIA | Post-hoc report; hard to fix major impacts. | Used early to set constraints and design choices when needed. |

The **benefit** is reducing risk and late-stage rework, though not every decision can be frozen on day one. Privacy by Design requires **re-reviewing whenever real-world info or product scope changes**.

## 4. Who Participates in Clarifying Requirements?

Privacy must be a shared responsibility, not "handing a doc to Legal and waiting."

| Role | Needed contribution |
| --- | --- |
| **Product owner/Business** | Problem to solve, purpose, users, value, and use cases; data-reduction choices. |
| **UX/Research** | Transparent experience, notice wording, understandable rights and choices, accessibility. |
| **Engineering/Architecture** | Available data, API/event/storage flows, dependencies, feasible controls, failure scenarios. |
| **Data/Analytics/AI** | Event collection, feature engineering, inferred data, models, result consumers, granularity reduction. |
| **Security** | Authorization, identity, encryption, logging, incident detection, threat risks. |
| **Privacy/Legal/Compliance** | Legal frameworks, processing bases/conditions, rights, notices, retention/sharing duties, and impact assessments. |
| **Operations/Support/DSAR** | Lookup capabilities, rights execution, incident handling, deletion or correction duties. |
| **Procurement/Vendor management** | Vendors, contracts, subprocessors, processing regions, deletion/reconciliation methods. |
| **Business sponsor/Approver** | Approving scope and residual risks within defined authority. |

A small project may have fewer people wearing multiple hats, yet must still clarify **who decides and who verifies**. A single developer should not be left to decide legal bases just for implementation convenience.

### 4.1. Questions to Bring into Refinement

- What problem does the feature solve, and how is success measured with the **least intrusive** outcome?
- Who is impacted despite **not directly clicking a button**?
- Can it work without collecting personal data?
- Which fields are **mandatory**, and which are merely conditional?
- Could newly generated or inferred data create disadvantage or harm?
- If a user opts out of optional features, does the core function still work?
- Is the user informed before processing that requires notice/choice occurs?
- Does data flow to staff, other classes, or vendors?
- Is there a way to audit all copies and delete per purpose?
- Was a similar activity already approved, or is this a **new purpose**?

## 5. Inputs Needed to Start Discovery

Do not demand "deliver every document first" and start too late. Use a **minimal input kit** to open discussion and surface gaps.

### 5.1. Product Brief

- Feature name and user problem.
- Outcomes, scope, main behaviors, and success metrics.
- User groups and affected data subject groups.
- Feature boundaries: behaviors **that will not be performed**.
- Existing systems, data to reuse, and planned partners.
- Internal design/release milestones.
- Decision owner.

### 5.2. Existing Data Inventory

An inventory shows where data is already collected, recorded purposes and retention periods, access permissions, and change history. **Existing data must never be assumed free to reuse for a new purpose.** If records are unclear or stale, mark "verification required."

### 5.3. Known Constraints

Includes assessed legal obligations, contractual requirements, internal standards, service limits, security requirements, user requirements, and prior PIA/DPIA findings if directly applicable.

Constraints can conflict. For instance, analytics wants raw events kept long-term while privacy requires bounded retention; this is **an architectural/business decision to resolve**, not a blank to fill in later.

## 6. Start with Purpose, Not a Field List

A systematic approach is writing purpose in the form:

**To [achieve a specific outcome for whom], the system needs [bounded processing activity] on [minimal data] within [context/timeframe], and must not use it for [out-of-scope purposes].**

Example:

> "To let learners track completed lessons in their enrolled course, the system records internal learner ID, lesson ID, and completion status when a valid completion event occurs. Data must not be used for third-party advertising profiling merely because it is stored in the progress service."

This is an **illustrative statement of product intent**, not confirmation that a legal basis has been approved.

### 6.1. Specific Purposes Constrain Design

| Vague proposal | Purpose requiring clarification | Why does it matter? |
| --- | --- | --- |
| "Improve experience" | Recommend the next lesson from completed lessons. | Helps identify minimal fields and algorithm. |
| "Analyze users" | Measure course completion rates using appropriate aggregate data. | Does not assume tracking every interaction. |
| "Keep data for the future" | Define concrete need, phase, and retention basis. | Avoids indefinite storage for unclear purposes. |
| "Share for collaboration" | Share class X progress with authorized instructors. | Defines subjects, resources, and access permissions. |
| "System security" | Detect suspicious logins from necessary signals. | Does not default to logging full payloads and study content. |

### 6.2. Forbidden Purposes Must Also Be Specified

For example, a progress dashboard requirement can explicitly state:

- Do not include other people's personal data in a learner's results.
- Do not send progress data to advertising SDKs.
- Do not use completion status to infer health conditions or evaluate staff performance.
- Do not extend retention for "potential future use" without assessment.
- Do not write exercise content into technical logs unless genuinely necessary.

**Negative requirements** help QA and architecture catch unintended processing paths.

## 7. Mapping Data Subjects and Contexts

A product may serve multiple groups, each with different rights and usage contexts:

- Adult learners creating their own accounts.
- Minor students enrolled by a school or parent.
- Instructors permitted to view partial class progress.
- Parents/guardians or representatives within valid scope.
- Support staff authorized to look up records per request.
- Visitors who have not created an account.
- People mentioned in support content or assignments even if they do not directly use the service.

### 7.1. Why Product Personas Are Not Enough

A "learner" persona usually describes UX needs, whereas **data subjects** may include indirectly affected people. For instance, a learner uploads an assignment mentioning someone else; an AI system analyzing that content could process third-party personal information.

A good requirement must identify both **direct interactors** and **individuals whose data is processed**.

### 7.2. Exceptions to Surface Early

- Children and legal representatives: check conditions under applicable law and context rather than assuming a universal age threshold.
- Sensitive data: assess genuine necessity, suitability of free-text inputs, and supplementary conditions.
- Users lacking devices or needing accessibility support.
- Users withdrawing consent, objecting, or submitting deletion/restriction requests.
- Subjects whose data is imported from schools, partners, or other sources.

Do not let these scenarios appear for the first time in a post-release bug report.

## 8. Minimizing Data Directly in the Requirements Table

For every field planned for collection or generation, document **necessity rationale**, granularity, source, timing, and lower-data alternatives.

### 8.1. Field-Level Table Template

| Field / data group | Purpose | Genuinely needed? | Minimal granularity | Source | Decision |
| --- | --- | --- | --- | --- | --- |
| Internal learner ID | Link progress to the right person. | Needed if no other suitable option exists. | Internal ID not exposed externally arbitrarily. | Account system. | Keep within necessary scope. |
| Lesson ID | Identify completed lesson. | Needed. | Lesson ID. | Completion event. | Keep. |
| Completion status | Display progress. | Needed. | Defined status. | Learning service. | Keep. |
| Completion timestamp | Reconciliation or course deadline. | Depends on business rules. | Sufficient precision. | Learning service. | Verify before requiring. |
| GPS coordinates | Display progress. | Unjustified. | Not needed. | Device SDK. | Exclude from scope. |
| Millisecond mouse movement | Display progress. | Unjustified. | Not needed. | Analytics SDK. | Exclude from scope. |
| Email | Login or functional contact. | Depends on account design. | Valid address. | User or verified source. | Omit from progress events if internal ID suffices. |
| Predicted "needs support" score | Recommend materials if assessed. | New purpose. | Appropriate output, freshness, and clear limits. | Inference pipeline. | Not yet included in approved requirements. |

This illustrative table is **not a mandatory field list**. In real products, assess necessity, processing conditions, retention duties, dependencies, and alternatives.

### 8.2. Six Dimensions of Minimization

- **Data categories:** which fields can be dropped?
- **Granularity:** is exact location needed or just region? millisecond timestamp or date?
- **Frequency:** is every click needed or only completion events?
- **Subject count:** all learners or only feature users?
- **Recipients and copies:** which parties actually need the field?
- **Duration:** how long must raw data stay, and can it be aggregated earlier?

The definition of "minimal" must be **judged against the actual purpose and conditions**, not a single uniform number across all products.

### 8.3. Collectible Does Not Mean Necessary

An SDK can provide hundreds of fields; an AI vendor can accept entire assignments; an API can export entire profiles. **Technical capability is an input to evaluate, not a justification for use.**

Establish a rule from requirements onward: new data enters only with a **verified purpose and accountable owner**, never collected automatically by default.

## 9. Identifying Generated, Inferred, and AI Data

Privacy requirements must examine **new data outputs**, not only incoming data.

A model might use progress, scores, or access times to generate a "dropout risk" label. This label can relate to an individual, be inaccurate, and affect how they are treated, even though the user never supplied it directly.

### 9.1. Requirements for Inferred Data

- Specific purpose and users/teams permitted to view outputs.
- Input data types and necessity rationale.
- Uncertainty, quality testing, and usage limitations.
- Consequence of the label: optional suggestion only, or influencing significant decisions?
- Refresh cadence, retention period, and handling of stale results.
- Explainability of outputs and exercising related rights where applicable.
- Review for unexpectedly inferred sensitive attributes.
- Mechanisms preventing reuse of outputs for advertising or out-of-scope decisions.

### 9.2. Less Intrusive Alternatives

Before demanding a model that predicts every person in detail, evaluate alternatives:

- Recommend based on the currently viewed lesson without storing long-term history.
- Use aggregated progress instead of logging micro-behaviors.
- Let learners pick topics of interest themselves.
- Compute on demand without persisting inferred scores longer than needed.
- Use group-level statistics if the goal is merely improving curriculum.
- Give users control over optional features where conditions apply.

Do not put "AI must automatically predict everyone" into the backlog without evidence of need and impact assessment.

## 10. From Principles to Functional and Non-Functional Requirements

### 10.1. Functional Requirements

Behaviors the system must execute, for example:

- Emit completion events only when a lesson is confirmed complete.
- Do not initialize optional SDKs before checking processing conditions.
- Deliver progress reports only to the relevant learner or authorized instructors.
- Allow users to reach the data request channel per workflow.
- When source data is updated, trigger review or refresh of dependent derived metrics.
- Execute expiry or deletion per schedule and approved retention exceptions.

### 10.2. Non-Functional Requirements

Quality constraints and controls:

- Traceability of purposes and data from source to downstream stores.
- Default limits on visibility, granularity, and retention.
- Integrity and freshness of choice states.
- Privacy notices accessible, language-appropriate, and device-friendly.
- Logs free of excess personal payloads.
- Ability to detect fields or recipients outside approved schemas.
- Deletion/restriction actions verifiable within permitted scope.

**Non-functional requirements still need measurable/testable criteria.** "Must protect well" is insufficient for acceptance.

### 10.3. Principle-to-Requirement Conversion Matrix

| Principle | Implementable requirement | Acceptance method |
| --- | --- | --- |
| **Purpose limitation** | Each field/event maps to a `purpose_id` and approved consumer list. | Cross-check schemas and configs; block unreviewed purposes. |
| **Minimization** | Do not collect GPS/micro-clicks for progress. | Test payloads, SDK configs, logs, and downstream flows. |
| **Privacy by default** | Optional analytics stays in an appropriate state prior to valid choice. | Test new users, declines, changes, and offline/disconnections. |
| **Transparency** | Purpose and data info shown at required touchpoints. | UX testing and matching against data flow map. |
| **Consent/choice** | If purpose relies on consent, process only with valid state; support withdrawal. | Test UI, APIs, SDKs, jobs, and recipients. |
| **Sharing limits** | Return data scoped to valid class/course and role. | Test cross-class access, revoked access, and exports. |
| **Storage limitation** | Each dataset has a retention schedule/criteria, owner, cleanup, and exceptions. | Inspect TTLs, batch jobs, recipients, and restores. |
| **Subject rights** | Channels for intake, verification, lookup, and appropriate response. | Test access/rectify/delete across scope and exceptions. |
| **Accountability** | Decisions, versions, and test evidence linked to requirements. | Audit traceability matrix prior to release. |

**Do not assume a `purpose_id` or a schema flag automatically satisfies legal duties.** Those are technical mechanisms supporting an accountable human assessment.

## 11. Writing Privacy User Stories by Role and Goal

User stories put privacy into the backlog instead of leaving it in a legal appendix.

### 11.1. Writing Template

**As a [role/subject], I want [control or protective behavior], so that [goal and benefit]**, accompanied by acceptance criteria specifying normal, declined, error, and exception scenarios.

Example:

> **As a learner**, I want only instructors assigned to my enrolled course to view my necessary progress data, so that learning data is not accessed by people outside scope.

This requirement also needs checks for: learners taking multiple courses, instructors switching classes, suspended accounts, CSV exports, reporting APIs, and whether caches retain stale permissions.

### 11.2. Illustrative User Stories

**Story A — Minimal collection:** As the progress service owner, I want the event contract to contain only fields approved for progress recording, so that we do not automatically ingest unnecessary location or behavioral data from SDKs.

**Story B — Transparency:** As a learner, I want to see a clear description of what data is recorded when completing a lesson before using the related feature, so that I understand the processing scope and can find the rights channel.

**Story C — Scoped sharing:** As a learner, I want class reports to expose authorized data only to that course's instructor, so that teachers in other classes cannot view my progress.

**Story D — Withdrawing choice:** As someone who enabled optional analytics (where processing relies on consent), I want to change my choice and have the system stop collecting events for the withdrawn purpose under applicable conditions.

**Story E — Retention:** As a data owner, I want each event store to have an approved retention limit and expiry workflow, so that unnecessary raw data does not accumulate.

**Story F — Rights support:** As a learner, I want to submit requests to view or correct progress data via a controlled channel, so that I do not have to provide more ID documents than necessary or risk sending data to the wrong person.

### 11.3. Not Every Requirement Must Be a User Story

Some controls are **system constraints** or **design requirements**:

- Reject payload fields outside the evaluated allowlist.
- Support tracing lineage of derived data.
- Encrypt or restrict stores commensurate with risk.
- Never store authentication secrets in logs.
- Handle copies appropriately during deletion or recovery.

These still belong in the backlog and acceptance criteria, never omitted just because no UI persona clicks them directly.

## 12. Acceptance Criteria: Verifiable Conditions

Good acceptance criteria answer: **given specific inputs and state, what must the system do and not do?**

### 12.1. Given–When–Then Template

~~~gherkin
Feature: Minimal lesson completion event collection

  Scenario: Normal lesson completion
    Given the learner is logged in and studying a valid lesson
    When the system confirms the lesson is completed
    Then the progress event contains only fields approved in the contract
    And the event contains no GPS, mouse-hover traces, or advertising identifiers
    And receiving systems access only fields needed for approved purposes

  Scenario: Client sends out-of-contract fields
    Given a client sends an event containing an unapproved field
    When the API validates the event schema
    Then that field is neither stored nor forwarded out of scope
    And the system handles errors per contract and logs without private values

  Scenario: Instructor requests out-of-class data
    Given an instructor holds permissions only for course A
    When they request reports for course B
    Then the API denies access to course B data
    And includes no personal content in error responses or logs
~~~

This illustrates how to write tests, not an approved feature set. In practice, required fields, processing conditions, and invalid-payload handling must be formally specified.

### 12.2. Criteria Must Not Be Vague

| Unacceptable criterion | Problem | Better criterion |
| --- | --- | --- |
| "Must comply with privacy." | Unclear what to test. | "No out-of-schema fields for the progress purpose appear in APIs or events." |
| "Has a consent screen." | Unclear basis, scope, and effect. | "Where purpose relies on consent, verify state prior to processing and halt upon withdrawal." |
| "Data is deleted regularly." | No schedule or source to verify. | "Data past its approved retention schedule is identified and handled by defined jobs/exceptions." |
| "Only authorized staff can view." | Unclear which permissions and dataset. | "Query and export paths return only classes/courses the account is authorized for at access time." |
| "Users can exercise rights." | Unclear actions and contacts. | "Intake channel, triage, proportionate verification, source lookup, and response to the right person exist." |
| "Transparent notice." | No evidence of content and timing. | "Notice reflects data/purposes/recipients matching inventory and renders at appropriate touchpoints." |

### 12.3. Mandatory Negative Scenarios to Examine

- User **not logged in or has made no choice**.
- User has **declined/withdrawn** an optional consent-conditioned purpose.
- Client sends **extra unapproved fields**.
- User's **class permissions have expired**.
- Vendor SDK defaults to **initializing before condition checks**.
- Data has **passed retention limit** yet lingers in jobs, caches, or warehouses.
- System **restores from backup** and could resurface deleted/restricted data.
- Representative requests **beyond authority scope**.
- Source data is **rectified** while inferred results remain stale.
- System **loses connection to consent/permission state sources**.

Testing only the "happy path" misses the most critical privacy risks.

## 13. Privacy by Default at the Requirements Level

**Privacy by default** means the product's default state aligns with necessary processing scope and verified conditions, without turning on extraneous activities simply because nobody changed settings yet.

### 13.1. Example Design Choices

| Feature | Default to examine | Scenarios to test |
| --- | --- | --- |
| Learner profile | Visible only to relevant parties within appropriate scope. | Others accessing URLs with guessable IDs. |
| Class reports | Do not display data outside class/permissions. | Instructor switching classes; CSV export; caching. |
| Optional tracking | Do not start processing without valid conditions. | First page load, declining, disconnection. |
| Support files | Not public to all team members. | Forwarded links, search index, attachment previews. |
| Data export | Only permitted data categories and recipients. | New addresses, expired tokens, third-party fields. |
| Event storage | Not kept indefinitely by default. | Copies and logs after expiry. |
| AI suggestions | Do not default to inferring sensitive attributes out of purpose. | Free-text inputs, new labels, output recipients. |

You cannot simply mandate "turn everything off by default" without considering core functionality, legal basis, and applicable obligations. The goal is **processing only what is necessary and permitted in the initial state**.

### 13.2. Privacy by Default Must Live Server-Side

A UI toggle is worthless if SDKs keep firing events or background jobs keep running. Requirements must specify **enforcement points**: API gateway, event producer, ETL, service permissions, data exports, job schedulers, recipients, and recovery.

## 14. Transparency and Choice Requirements at Design Time

During requirements, the team must know **what information users need and when**, rather than waiting for UX to drop a footer link.

### 14.1. Contextual Notice

If a feature uses lesson data to generate suggestions, require:

- A concise explanation of data and purpose in the appropriate context.
- A link to full details on the controller/processor, data, sources, recipients, retention, and rights per applicable requirements.
- Content suited to the learner group, language, and accessibility.
- System recording of notice versions or choice text where proof is needed.
- Update mechanisms when data, recipients, purposes, or processing conditions change.

### 14.2. Consent Only When Appropriate

Consent is **one of several possible legal bases/conditions**, not a mandatory switch for every activity under every law. Before writing a user story to "add a consent modal," the team must establish:

1. Specific processing purpose.
2. Applicable legal basis and conditions under the governing legal framework.
3. Who has authority to make the choice and its scope.
4. Understandable, non-coercive presentation.
5. How choices are stored, enforced, changed, and withdrawn where rights apply.
6. What happens to new processing, legacy data, and recipient systems.

**Do not infer "user opened the notice" means "consented."** Do not arbitrarily switch legal bases after a user withdraws consent just to bypass their choice.

## 15. Retention, Deletion, and Data Lifecycle Requirements

Retention policies should not first appear after the database is already running steadily.

### 15.1. Questions Every Data Category Should Answer

- For what purpose and in what state is data kept?
- Are there assessed retention obligations or exceptions?
- What is the specific retention period or determining criterion?
- Which event starts the retention clock: creation, course completion, account closure, or case resolution?
- Who can approve exceptions, and when do they end?
- Which copies, caches, indexes, warehouses, logs, exports, or vendors receive the data?
- How is end-of-life disposal executed and verified?
- Could backup restores bring deleted or restricted data back?

Do not invent 30/90/365-day numbers just because they are easy to schedule; periods must rest on business needs, risk, and applicable rules.

### 15.2. Illustrative Acceptance Requirement

> "Every event-producing flow has an approved `retention_policy_ref` before release. Cleanup jobs must identify eligible records, exclude valid retention exceptions, check dependent stores, and write minimal execution evidence. Upon backup restore, the system has a mechanism to reapply deletion/restriction states per the approved design."

This requirement must be tailored to real architecture; never promise immediate erasure of every byte in backups without verifying feasibility and retention duties.

## 16. Sharing Governance, Recipients, and Dependent Environments

### 16.1. Need-Based Access Control

A requirement stating "instructors can view reports" is incomplete. Specify:

- **Which classes/courses** the instructor may view.
- Which fields or outcomes are needed.
- How access changes when roles, classes, or duties change.
- Whether CSV exports and APIs enforce the **same limits**.
- Whether user data could leak via caches, search, or guessable URLs.
- Whether sharing carries notice or rights conditions under applicable law.

### 16.2. Third Parties

Before integrating analytics, email, AI, or support vendors:

- Identify data categories and recipient purposes.
- Examine roles and responsibilities between organizations per activity.
- Verify contractual terms, access rights, subprocessors, and processing regions.
- Define retention, deletion, and rights-fulfillment assistance policies.
- Check whether SDK/default configs collect beyond the planned list.
- Establish technical filtering at the source before transmission.
- Assess data transfers under applicable law.

**A generic security agreement or a vendor calling themselves "privacy-friendly" does not replace checking actual data flows.**

### 16.3. Testing and Operational Environments

Product requirements must address dev, test, staging, logs, and backups. Do not default to cloning production data into every environment for convenience. Prefer synthetic or de-identified data where appropriate, with lifecycle controls over test data.

## 17. Identifying Privacy Risks Early in Discovery

Distinguish **privacy risk** from a pure technical vulnerability list. Privacy risk describes the likelihood and consequence of **an individual being negatively impacted by data processing**, even when no system attack occurs.

### 17.1. Sample Risk Patterns

| Risk | Learning platform example | Measure to consider in requirements |
| --- | --- | --- |
| **Over-collection** | SDK logs location and every click despite needing only completion status. | Trim contract and disable unneeded fields/SDKs. |
| **Purpose creep** | Progress used for ads or employee performance scoring. | Restrict consumers; require review for new purposes. |
| **Overly granular tracking** | Continuous logging of time spent on every page. | Reduce frequency, precision, and retention window. |
| **Inaccurate inference** | "Dropout risk" label treated as certain fact. | Assess quality, rights, consequences, and usage limits. |
| **Over-broad insider access** | Instructor of class A views class B. | Resource-level authorization and cross-access testing. |
| **Re-identification** | Very small group dashboard exposes individuals. | Design suitable aggregation levels and publication thresholds. |
| **Over-retention** | Raw events persist indefinitely in warehouse. | Require retention schedule, owner, and deletion mechanism. |
| **Illusory user rights** | Opt-out toggle fails to stop background jobs. | Enforce controls end to end and test across pipelines. |
| **Unclear recipients** | SDK sends identifiers to out-of-scope partners. | Review integrations and field lists before release. |
| **Lack of transparency** | Notice says only "improve experience." | Require clear categories, purposes, recipients, and consequences. |

### 17.2. Risk Is Not Measured Solely in Bytes

One highly sensitive field shared with a wide audience can cause far greater harm than gigabytes of non-sensitive events processed strictly within scope. Assessments must consider **identifiability, sensitivity, consequences, affected people, frequency, recipients, and irreversibility**.

### 17.3. Risk Reduction Hierarchy

Ask in order:

1. Can we **avoid the processing activity entirely**?
2. Can we **reduce fields, granularity, frequency, or duration**?
3. Can we **keep data local, aggregate it, or compute only on demand**?
4. Can we **limit recipients, permissions, and purposes**?
5. Can we add safeguards, monitoring, and rights fulfillment?
6. Is residual risk acceptable under a defined approval mechanism?

Never treat "encrypt the data" as the sole answer if the collection or inference itself is unnecessary.

## 18. When Is a PIA/DPIA Needed in the Requirements Phase?

A **Privacy Impact Assessment (PIA)** or **Data Protection Impact Assessment (DPIA)**, depending on the governance framework and applicable regulations, assesses impacts and mitigations before risks harden into design.

Characteristics that can increase the need for review include:

- Large-scale or continuous behavioral monitoring.
- Sensitive data, children's data, and vulnerable groups.
- Combining multiple sources or building inferred profiles.
- Automated decisions with significant consequences.
- New technologies or purposes not yet adequately assessed.
- Multi-party sharing, complex transfers, or re-identification potential.
- Inability to exercise rights or hard-to-delete distributed data.

**Whether a PIA/DPIA is mandatory, and which thresholds and procedures apply, are contextual legal questions.** Do not infer from example tables that every recommendation feature needs the same paperwork or that anything off-list is exempt.

### 18.1. How Should a PIA Shape Requirements?

Review findings may result in:

- Dropping collection of a data category.
- Shifting from detailed tracking to on-device or contextual computation.
- Reducing recipients or withholding partner transfers.
- Adding appropriate choices/controls without treating them as a substitute for other safeguards.
- Shortening or redefining retention schedules.
- Adding requirements for explainability, validating inferences, or contestation rights.
- Delaying release until missing conditions are met.
- Canceling the feature if purpose or risk cannot be adequately resolved.

A PIA **must not be a final sign-off form** once design is frozen. It must be able to **change requirements**.

## 19. End-to-End Example: Learning Material Recommendation Feature

Suppose Product proposes: "After each lesson, suggest the next piece of content so learners do not miss knowledge."

Initially the team plans to use all click events, IP addresses, GPS locations, three years of study logs, and an external model vendor.

### 19.1. Step A — Clarify the Objective

Desired outcome: learners see **two or three relevant items to continue learning**. Success metrics could be suggestion click-through or helpfulness ratings, measured without excessive collection.

Question: Do we really need GPS, micro-clicks, and multi-year history to achieve this? Can we use **subject area, just-completed lesson, and in-course progress** instead?

### 19.2. Step B — Compare Options

| Option | Data | Impacts to assess | Notes |
| --- | --- | --- | --- |
| **Rules based on recent lesson** | Lesson ID, topic, needed completion status. | Less data, less personal inference. | May fit if quality is sufficient. |
| **Personalization on current progress** | In-course progress data, relevance metrics. | Needs explanation, recipient limits, and retention. | Requires assessment before deployment. |
| **Long-term behavioral profile** | Detailed multi-year events and identifiers. | Broad tracking, long-term linkage, inference capability. | Must prove necessity and safeguards. |
| **Send full profile to AI vendor** | Many fields, content, and scores. | Recipients, contracts, processing region, rights, retention. | Should not be default if lower-data options exist. |

Option A is not always chosen automatically; compare purpose, feasibility, law, and quality. Still, **"smart" features do not by themselves justify collecting more data**.

### 19.3. Step C — Lock In Illustrative Requirement Scope

Suppose after assessment, the team chooses recommendations based on **current course progress and lesson topics**, computed when the user opens the feature. No location, email, or ad ID is needed in the model payload.

**Requirements for the backlog:**

- **PRIV-01:** No GPS or raw mouse events in the recommendation flow.
- **PRIV-02:** Use only course progress data and approved necessary fields.
- **PRIV-03:** Each user views only suggestions for their authenticated account without exposing others' results.
- **PRIV-04:** Do not share personal data with unassessed/unapproved partners; if a vendor is used, filter fields at the source.
- **PRIV-05:** Provide transparency info and choices where processing conditions apply.
- **PRIV-06:** Define output data, accuracy bounds, lifetime, and refresh mechanisms.
- **PRIV-07:** Support workflows when progress is corrected or valid deletion/restriction requests arrive.
- **PRIV-08:** Logs exclude detailed learning payloads beyond need.
- **PRIV-09:** Shifting to long-term behavioral profiling is a **mandatory trigger to re-review purpose/PIA as needed**, never covered automatically by existing approval.

These IDs are **management examples**, not mandatory requirements for all products.

### 19.4. Step D — Feature Acceptance Criteria

~~~gherkin
Feature: Scoped learning recommendations within approved bounds

  Scenario: Recommendations from current progress
    Given the learner has access to the enrolled course
    And the recommendation feature satisfies applicable processing conditions
    When the learner opens the recommendations area
    Then the system fetches only needed progress and topic data for that course
    And collects no precise location or micro-mouse activity
    And returns recommendations solely for the authenticated subject

  Scenario: Client attempts to send out-of-scope data
    Given the API receives a recommendation payload with an out-of-contract advertising ID
    When the API validates the schema
    Then out-of-scope data is neither stored nor forwarded
    And the contract violation is recorded with minimal metadata

  Scenario: Source data is rectified
    Given recommendations depend on an inaccurate progress status
    When a source data correction request is validly processed
    Then the system handles dependent recommendations per approved policy
    And stops displaying stale results outside defined scope
~~~

These criteria must be translated into tests matching real architecture and policies. If the feature handles children's data or carries significant impact, add appropriate scenarios.

## 20. Purpose-Driven Data Contracts

A data contract specification can accompany requirements so engineering and QA share the exact scope.

~~~yaml
privacy_requirement:
  id: PRIV-RECO-001
  feature: course_learning_recommendations
  status: draft_requires_approval
  purpose: suggest_relevant_learning_content_in_current_course
  responsible_owner: assigned_learning_product_owner
  subjects:
    - learner
  authorized_processing_review: pending
  data_sources:
    - current_course_progress
    - lesson_topic_catalog
  allowed_data_categories:
    - learner_internal_reference
    - current_course_id
    - completed_lesson_ids
    - lesson_topic_ids
  prohibited_without_new_review:
    - precise_location
    - unrelated_device_identifiers
    - advertising_profile
    - raw_mouse_movements
    - unrelated_support_notes
  derived_data:
    - scoped_recommendation_result
  recipients:
    - authenticated_learner
    - approved_recommendation_service
  retention:
    reference: approved_recommendation_retention_required
    deletion_or_expiry_mechanism: required
  rights:
    source_correction_propagation: required
    request_handling_reference: approved_rights_process_required
  transparency:
    notice_version_reference: pending
    choice_or_consent_rule: determine_from_applicable_basis
  privacy_review_triggers:
    - new_purpose
    - new_field_or_data_source
    - long_term_profile
    - new_model_output_or_decision
    - new_external_recipient
    - extended_retention
~~~

This template intentionally leaves **pending/required** values to illustrate unmet prerequisites. Never deploy it straight to production or treat variable names like "authorized" as real approval.

## 21. Requirements Traceability Matrix

A Privacy Requirement Traceability Matrix (PRTM) links every requirement to **purpose, risk, accountable owner, design, tests, and evidence**.

| ID | Source / driver | Specific requirement | Owner | Verification method |
| --- | --- | --- | --- | --- |
| **PRIV-01** | Progress data minimization. | Do not log GPS/micro-clicks in recommendation flow. | Engineering/Data. | Schema tests, suitable payload scans, SDK review. |
| **PRIV-02** | Purpose and access limits. | Use only current course progress. | Product/Engineering. | Contract and out-of-course access tests. |
| **PRIV-03** | Individual protection. | Learners cannot view others' results. | Security/Engineering. | Subject/resource authorization tests. |
| **PRIV-04** | Sharing governance. | Block unassessed vendors; filter outgoing fields. | Vendor owner/Engineering. | Recipient list, configs, and flow testing. |
| **PRIV-05** | Transparency and choice. | Info/conditions before relevant new processing. | UX/Privacy/Product. | UX tests, notice text, state tests. |
| **PRIV-06** | Inferred data governance. | Outputs have bounds, freshness, and retention. | Data/AI. | Pipeline review, expiry/recompute tests. |
| **PRIV-07** | Subject rights support. | Source edits/deletions handle dependent outputs. | Data/Operations. | Data lineage and DSAR tests. |
| **PRIV-08** | Log reduction and security. | Logs omit raw learning data beyond need. | SRE/Security. | Config audit and test log inspection. |
| **PRIV-09** | Change management. | Expanding purpose/data triggers re-review. | Product/Privacy. | Change-control gates and decision records. |

This sample omits some columns; real products should track **version ID, status, priority, dependencies, test type, results, evidence, and approver**. Unverified requirements must not be marked "Pass" merely because code merged.

### 21.1. Traceability Is Bidirectional

- From a **purpose/risk**, locate controlling requirements and tests.
- From a **new field/SDK/API**, locate the requirement and decision permitting that source.
- From a **test failure**, identify the risk and owner responsible for remediation.
- From a **change in law or purpose**, identify affected stories and processing points to update.

Keeping a checklist in a standalone doc unlinked to the backlog and tests leaves high risk of requirements being forgotten during implementation.

## 22. Privacy-Conditioned Definitions of "Ready" and "Done"

### 22.1. Definition of Ready (DoR)

A story handling personal data is **ready for development** when appropriate clarity exists on:

- Specific purpose and business scope.
- Data subjects, sources, and expected field categories.
- Processing conditions/legal bases assessed or explicitly flagged for approval before activation.
- Data reduction alternatives and rationale for chosen fields.
- Sketched data flow, recipients, and expected inferred outputs.
- Identified risks and mitigations, plus PIA/DPIA if applicable conditions require.
- Privacy-protective acceptance criteria and owners for remaining gaps.
- Unresolved items recorded as blockers/decisions, never assumed satisfied.

A story displaying public text does not need the same dossier as an AI feature processing children's data; effort must be **proportionate to risk**.

### 22.2. Definition of Done (DoD)

A story with personal data is not complete just because the UI works. Require:

- Schemas/APIs/events match approved fields without over-collecting.
- Access permissions, recipients, and defaults tested.
- Notices/choices, where relevant, match actual processing behavior.
- Logs, background jobs, and vendors do not bypass processing conditions.
- Retention and deletion/restriction paths designed or tracked as explicit non-ignored dependencies.
- Inferred data has update policies and usage bounds.
- Data flow docs and owners updated.
- Test evidence linked to requirements.
- Deviations approved or held at a release-blocking state as needed.

**DoD does not prove full legal compliance**; it is a project checkpoint ensuring assessed decisions actually manifest in the system.

## 23. Prioritization and Dependency Management

Teams can use MoSCoW, risk levels, or release-blocker tags, but must never **demote data protection obligations to "nice-to-have" features just because they do not directly generate revenue**.

### 23.1. Reference Buckets

| Bucket | Example |
| --- | --- |
| **Pre-processing blockers** | Unassessed purpose/basis, unvetted vendor, flow collecting out-of-scope data. |
| **Pre-release test gates** | Resource-level authorization, no excess payload logging, SDK blocked until conditions met. |
| **Must complete within feature scope** | Transparency channels, retention schedules, rights paths, data inventory, and dependent systems. |
| **Continuous improvement** | Copy refinement, monitoring dashboards, automated drift checks — never use this tag to defer fixing high-risk violations. |

Labels must reflect **risk, obligations, and dependencies**, not engineering hours.

### 23.2. Build in Parallel Without Early Activation

Code can be developed while processing conditions remain under review, provided **data collection/sharing is never claimed or allowed to start** until conditions and controls are satisfied. Use feature flags, test data, and deployment gates to prevent unintended live activation.

## 24. Change Control: Privacy Requirements Are Not Static

Requirements evolve with UX, vendors, technology, or law. When changes happen, revisit existing decisions.

### 24.1. Common Triggers

- Adding data fields or increasing precision/frequency.
- Adding SDKs, analytics tools, AI models, or vendors.
- Adding recipients or transferring data to new regions.
- Reusing data for a new purpose.
- Creating new inferred labels, profiling, or automated decisions.
- Expanding subject groups, especially children.
- Extending retention or changing deletion/backup practices.
- Altering rights/consent or transparency mechanisms.
- Discovering live systems collect data differing from the PRD.
- Changes in PIA/privacy assessments or applicable laws.

### 24.2. Change Process

1. Proposer documents diffs between old and new scope.
2. Trace back to purpose, field inventory, systems, and recipients.
3. Assess risks, legal basis/conditions, and data-reduction options.
4. Identify requirements and acceptance criteria needing updates.
5. Update notices, choices, retention, DSAR, and PIA where needed.
6. Test before deployment, including data generated under prior versions.
7. Approve and record decisions, versions, and appropriate evidence.
8. Monitor for post-release drift.

**Never assume a UI-off feature flag keeps SDKs from running**, or that a field added "just for debugging" skips review.

~~~mermaid
flowchart TD
    A["Product proposes feature/change"] --> B["Identify purpose, subjects, and data"]
    B --> C["Sketch data flow and consumers"]
    C --> D["Assess necessity, conditions, and risks"]
    D --> E{"Sufficient info and conditions met?"}
    E -- "Not yet" --> F["Reduce scope, clarify, assess further, or stop"]
    F --> B
    E -- "Yes" --> G["Write privacy requirements and acceptance criteria"]
    G --> H["Assign owner, traceability, and tests"]
    H --> I["Design/implement with privacy by default"]
    I --> J["Test failure cases and dependencies"]
    J --> K{"Meets release conditions?"}
    K -- "Not yet" --> L["Remediate; do not activate unmet flows"]
    L --> I
    K -- "Yes" --> M["Release within approved scope"]
    M --> N["Monitor and re-review on change"]
~~~

## 25. Privacy Requirements Record Template

A compact yet complete template helps teams review from day one.

~~~yaml
privacy_requirements_review:
  feature_id: learning_recommendations_v1
  feature_owner: assigned_product_owner
  status: discovery
  problem_statement: "Suggest materials after a lesson"
  intended_outcome: "Help learners continue studying relevant content"
  data_subjects:
    - learner
  purpose:
    id: scoped_course_recommendations
    description: "Recommend learning materials for the current course"
    prohibited_secondary_uses:
      - external_advertising
      - employment_scoring
  applicable_processing_conditions:
    legal_privacy_review: pending
    consent_or_other_choice_assessment: pending
  data_inventory:
    inputs:
      - current_course_progress
      - lesson_topic_catalog
    observed_events:
      - lesson_completed_event
    inferred_outputs:
      - scoped_recommendation
    excluded:
      - precise_location
      - advertising_identifier
      - raw_mouse_movement
  data_flow:
    source_owner: assigned_learning_service
    destinations:
      - approved_recommendation_service
    external_recipient_review: required_if_added
  safeguards:
    access_scope: authenticated_learner_only
    logging_policy: no_raw_learning_payload_in_logs
    retention_ref: pending_approval
    derived_data_update_ref: pending_approval
    rights_support_ref: pending_approval
    notice_ref: pending_approval
  risk:
    initial_assessment: pending
    pia_dpia_screening: pending
    residual_risk_owner: assigned_accountable_role
  testing:
    contract_test: required
    access_control_test: required
    negative_path_test: required
    retention_test: required
    rights_dependency_test: required
  release_gate:
    privacy_requirements_approved: false
    unresolved_blockers:
      - processing_conditions
      - retention
      - transparency
~~~

**This is an illustrative structure**, not an approval decision or deployable config. Replace `pending`/`required` values with substantiated conclusions, or keep unconditioned items disabled.

## 26. Measuring How Well Privacy Is Embedded in Requirements

Good metrics do not merely count meetings held or checklists signed.

| Metric | How to measure | Interpretation caveat |
| --- | --- | --- |
| **% of data-handling stories with verified purpose** | Stories with reviewed purpose / in-scope data-handling stories. | Denominator must include SDKs and background jobs, not just UI. |
| **% of fields with necessity rationale** | Assessed fields / total identified fields. | "Unassessed" does not equal "necessary." |
| **Late-discovered changes** | New purposes/fields/recipients surfaced after development gate. | May initially rise as detection improves. |
| **% of stories with negative-path acceptance criteria** | Stories tested for refusal/error/exception paths / relevant stories. | Test count means nothing if tests target the wrong risk. |
| **% of flows with retention and owner** | Flows with assessed schedule and owner / total flows. | Must include derived data and copies. |
| **Post-release PRD–data flow drift count** | Live fields, purposes, or recipients diverging from requirements. | Signals investigation needed, not merely updating docs. |
| **% of traceable requirements** | Requirements linked to decisions/tests/evidence / in-scope requirements. | Do not treat a link to a closed issue as passing test evidence. |
| **% of change reviews before activation** | Privacy-relevant changes reviewed before live processing / total relevant changes. | Uninventoried changes cannot be assumed risk-free. |

A goal of "100% checkboxes ticked" can turn performative. Evaluate **rationale quality, system accuracy, and gap resolution**.

## 27. Common Mistakes

| Mistake | Why it is problematic | Better approach |
| --- | --- | --- |
| "Privacy is Legal's job right before launch." | Caught late when APIs and stores are already fixed. | Review from discovery/refinement and at every major change. |
| "Adding a consent modal solves it." | Consent is not the sole basis and does not replace minimization or rights. | Define purpose, basis, notice, and enforcement. |
| "The data already exists so we can reuse it." | New purposes may fall outside original scope. | Review purpose and reuse conditions. |
| "Strong encryption means no privacy issues." | Data can still be over-collected, kept, or shared. | Assess necessity and individual impact. |
| "More data always improves AI accuracy." | Increases tracking, inference, and dependent data without proven benefit. | Compare lower-data options and evaluate quality vs. necessity. |
| "Optional fields can be left blank so no review needed." | Once filled, they are processed data and potentially sensitive. | Define purpose, notice, source, rights, and retention. |
| "Privacy requirement = 'must comply with law'." | Cannot write tests or assign owners. | Translate into concrete behaviors, conditions, and evidence. |
| "Only happy-path testing is needed." | Misses declines, sync failures, cross-user access, backups. | Write negative-path acceptance criteria. |
| "Deleting from primary DB is enough." | Warehouses, logs, caches, backups, and recipients may retain data. | Define lineage and downstream handling in requirements. |
| "Swapping SDKs doesn't need PRD edits." | SDKs can add fields, recipients, and scope. | Trigger change reviews prior to integration. |
| "Only logged-in users are data subjects." | Data from schools and third parties may be processed. | Inventory indirect sources, children, and third parties. |
| "Doing PIA later causes less friction." | Design is hard to fix and risks stay high. | Screen and assess at the right stage when needed. |
| "An approved doc means the system passes." | Docs may not match implementation. | Enforce traceability and end-to-end testing. |
| "Residual risk can be ignored for business goals." | Does not resolve legal duties or real impact. | Mitigate and approve within authority/conditions; stop if insufficient. |

## 28. Practice Scenarios

### Scenario A — Registration Form Adds Date of Birth

Product wants date of birth to "personalize experience," though immediate functionality only needs a login email.

**Question:** In the requirements phase, what should the team do?

**Hint:** Demand a specific purpose, whether exact age/precision is actually needed, options to omit or collect conditionally, subject groups (any children?), recipients, retention, transparency, and basis/conditions. Do not add fields just because "we might use it later."

### Scenario B — Analytics SDK Sends All Events by Default

Engineering says: "The SDK only grabs metadata; we can filter in the warehouse later."

**Question:** Does this demonstrate minimization by design?

**Hint:** Check the collection point, specific fields, and vendor. **Filtering after transmission/collection** may fail to prevent out-of-scope processing. Specify source filtering/blocking, schemas, SDK configs, and pre-collection condition tests.

### Scenario C — Instructors Need to View Progress

The PRD states: "All teachers can view learners' progress to support learning."

**Question:** What is missing?

**Hint:** Specify **which class/course, which fields, for what purpose, when, and how representatives or assigned instructors are authorized**, plus permissions upon class change, exports, caches, and learner rights. "Teachers" is not a concrete access scope.

### Scenario D — New Purpose on Legacy Data

The organization wants to use historical progress data to score employability.

**Question:** Is adding a user story and a new line in the notice enough?

**Hint:** No. Reassess purpose, processing conditions, compatibility and user expectations, necessity, recipients, consequences, inferred data, rights, and PIA/DPIA where needed. Some designs may have to stop or change completely.

### Scenario E — Keeping Raw Events for Three Years for Convenience

The Data team requests keeping every click for three years to experiment with an undesigned model.

**Question:** How should the retention requirement be written?

**Hint:** Define purpose, necessity, and lower-data alternatives; base retention on assessment outcomes, separate raw vs. aggregated data, assign an owner, cleanup schedule, dependent systems, and review triggers for new purposes. Never authorize long retention just because "it might be useful."

### Scenario F — Analytics Turned Off Yet Jobs Keep Running

UX designed an opt-out toggle for optional analytics, but the ETL job has no awareness of user state.

**Question:** What is missing from requirements?

**Hint:** Missing **enforcement mechanisms** at each processing point and test criteria for declined/withdrawn states, offline, disconnects, queued jobs, and recipients. UI alone is insufficient.

### Scenario G — Source Data Corrected Yet AI Output Unchanged

A learner corrects a lesson completion timestamp, yet the "falling behind" label built from stale data remains on the advisor dashboard.

**Question:** Which requirements need to be added?

**Hint:** Data lineage, mechanisms to invalidate/recompute dependent outputs, freshness rules, access scope, rectification propagation paths, and stale-output testing.

### Scenario H — Pulling Real Data into Test Environments

Developers say they need a full copy of learner profiles in staging to easily test edge cases.

**Question:** Which alternatives and controls should be set in requirements?

**Hint:** Synthetic data, scoped test fixtures, reduced identifiability where appropriate, access/region controls, deletion schedules, copies, and requirements to test without real data. If real personal data is genuinely unavoidable, assess purpose, conditions, and risks.

### Scenario I — Feature for Children

Product wants a study recommender using the camera to "estimate student attention levels."

**Question:** What should privacy requirements review focus on?

**Hint:** Assess necessity and camera-free alternatives, sensitive/inferred data generated, accuracy and impact, age rules, representation, transparency, rights/choices, retention, recipients, risks, and PIA/DPIA screening. Never assume a checkbox solves everything.

### Scenario J — Changing Vendors Right Before Release

One week before release, the AI vendor changes storage region and adds a subprocessor receiving data.

**Question:** Must privacy requirements be reopened?

**Hint:** Yes — processing location and recipients changed, triggering review. Check contracts, data categories, transfer conditions, rights, retention, notices, PIA, and necessary release blockers. Never assume unchanged API names mean unchanged risk.

## 29. Self-Check Questions

**Q1.** Why is "comply with privacy" not a good acceptance criterion?

*Hint:* It lacks verifiable state, behavior, scope, or test method; translate it into specific technical/business conditions grounded in assessment results.

**Q2.** Can an existing database field be freely reused for a new purpose?

*Hint:* No. Evaluate purpose limitation, compatibility, basis/conditions, transparency, and rights before reuse.

**Q3.** Why must privacy also be assessed on derived data?

*Hint:* Computed/inferred outputs can still be personal data and affect how learners are treated.

**Q4.** A feature has an opt-out toggle yet fires events before checking choices. Does it satisfy privacy by default?

*Hint:* Not if the activity requires prior conditions while the system still collects/sends. Enforce at the origin and recipients.

**Q5.** Why must an access-control story also test CSV exports and caches?

*Hint:* Data can leak through paths outside the main UI; permissions must be enforced consistently across all channels.

**Q6.** How do privacy and security differ in the questions they ask?

*Hint:* Security asks how to protect data; privacy also asks whether data should be collected/created/used/shared/kept for that purpose at all.

**Q7.** When should PIA/DPIA be considered?

*Hint:* When law, scale, data type, technology, inference/decision-making, or risk level demands it; screen during requirements so design can still change.

**Q8.** Do all new requirements need consent?

*Hint:* No. Identify the legal basis and processing conditions under applicable law; consent is neither the sole basis nor always appropriate.

**Q9.** What makes a privacy requirement traceable?

*Hint:* Linked to identified purposes/risks, owner, design, acceptance criteria, tests, and corresponding evidence.

**Q10.** Why consider retention and subject rights during the requirements phase?

*Hint:* Once data scatters across warehouses, logs, caches, backups, or recipients, locating storage and fulfilling rights can become very hard to retrofit.

## 30. Checklist for Refinement or Requirements Approval

- [ ] Product problem, users, and **specific purpose** documented without generic labels like "improve experience."
- [ ] Data subject groups identified, including indirectly affected people and groups needing special protection if any.
- [ ] New processing scope checked against existing purposes and data; reuse never assumed automatically.
- [ ] Legal basis/processing conditions under applicable law assessed by accountable roles or clearly flagged pending approval.
- [ ] List of fields to collect/receive/generate compiled with purpose, source, granularity, and necessity rationale.
- [ ] Options examined to drop/reduce data, frequency, copies, and retention before locking architecture.
- [ ] Inferred data, profiling, AI, and potential consequences for individuals reviewed.
- [ ] Preliminary data flow map covers APIs, SDKs, ETL, warehouses, logs, caches, backups, exports, and relevant recipients.
- [ ] Users and staff access only data needed per purpose, role, and resource.
- [ ] Vendors, recipients, data scope, and processing regions assessed prior to actual integration.
- [ ] Privacy by default specified at collection and enforcement points, not just in UI.
- [ ] Transparency notices, rights channels, and choices/consent defined per applicable conditions.
- [ ] Declined/withdrawn choices have blocking paths across APIs, SDKs, jobs, and recipients where relevant.
- [ ] Retention/expiry or keeping criteria, owners, exceptions, and copy handling plans defined.
- [ ] Workflows support data subject rights within applicable scope, including derived data and related sources.
- [ ] Scenarios for other users, expired access, network failures, background jobs, caches, and backup restores considered.
- [ ] Privacy risks identified with impact levels, mitigations, and accountable owners.
- [ ] Screened for PIA/DPIA or additional assessments when activity nature requires.
- [ ] Every requirement has an ID, owner, priority, status, acceptance criteria, and test method.
- [ ] Unverified assumptions documented explicitly, never treated as approved claims.
- [ ] Definition of Ready/Done and genuine processing blockers defined if critical conditions are missing.
- [ ] Change control covers new fields, purposes, vendors, recipients, AI, retention, and rights.
- [ ] Mechanisms exist to verify live implementation matches PRD, notices, and assessed purposes.
- [ ] Plan exists to monitor post-release drift and update docs/controls when operations change.

## 31. Summary

**Embedding privacy into the requirements phase** means turning data protection principles into **clear product decisions, concrete functional/non-functional requirements, testable acceptance criteria, and traceable approval conditions**. It starts from purpose, subject groups, data categories, and minimization alternatives, then extends to access control, recipients, transparency, choices, retention, deletion, and inference risks.

An effective privacy requirement does not merely say **"protect users"**, but defines **what the system will not collect, which data it will process within what boundaries, who has access, when it stops, and what evidence proves it**. When purposes or data flows change, requirements, design, notices, and tests must be revisited.

Within **SECURITY_DATA_PROTECTION_PRIVACY**, this is how **Privacy by Design** is operationalized across the data lifecycle: **think right before collecting, bound before sharing, design rights before data scatters, and plan deletion before data accumulates**.

**The key measure is not how many privacy checkboxes sit in the PRD, but whether the product built and operated genuinely processes less unnecessary data, stays truer to its purpose, and remains explainable and verifiable.**
