# Reusing data outside its original purpose

> **Chapter:** Purpose Limitation  
> **Scope:** Assessing and governing the reuse of personal data for a purpose different from the one specified at collection. This lesson applies to feature design, data analytics, cross-service sharing, retention, exercising data subject rights, and privacy impact assessment.

## Learning objectives

After this lesson, learners can:

1. Explain **purpose limitation** and distinguish processing for the original purpose from **secondary/further use**.
2. Recognize data reuse activities in analytics, marketing, personalization, model development, fraud prevention, customer support, and partner sharing.
3. Execute an evaluation process: describe the new purpose, check necessity, assess relation to the original purpose, examine legal basis and statutory obligations, impacts on individuals, and safeguards.
4. Design **Privacy by Design** to control data per purpose rather than treating database read access as a license for every use case.
5. Build transparency mechanisms, preference/rights management, data minimization, bounded sharing, retention, and deletion when multiple processing purposes coexist.
6. Identify situations requiring a privacy impact assessment (PIA/DPIA) and decide whether to **deploy, adjust, or halt** a reuse proposal.

## 1. The problem: "Data is already available" does not mean "permitted for everything"

Suppose an online learning platform collects email to create accounts, progress so learners can resume lessons, and login logs to protect sessions. After a few months, an internal team proposes:

- Using emails and learning history to send ads for partner courses.
- Using login counts to assign a "dropout risk" label to each person.
- Combining exercise history with customer support data to infer learners' psychological states.
- Sending full event records to an external AI service for model training.
- Retaining all data for years "in case we want to analyze more later."

These ideas may bring business value, yet the **new purposes** differ from why the data was originally collected. The fact that engineering can query tables, the system uses encryption, or users created accounts **does not automatically confer the right to process data for any new purpose**.

> **Core principle:** When collecting personal data, an organization must specify a concrete, explicit, and legitimate purpose. Further use must be evaluated against the specified purpose, legal basis, and applicable regulations; do not assume validity merely because data already exists.

In practice, one dataset may serve multiple legitimate purposes, including new purposes specified later. The issue is not "banning all reuse," but **having sufficiently clear reasons, conditions, and boundaries for each processing activity**.

## 2. Three concepts to distinguish

### 2.1. Original purpose

The purpose specified when starting data collection or processing, accompanied by context, notices, legal basis, and decisions on necessary data.

Examples:

| Data | Specified original purpose | Minimal necessity |
| --- | --- | --- |
| Email | Account registration and essential service communications | Email address and appropriate verification status |
| Lesson progress | Enable resuming study, display results | Learner ID, lesson ID, completion status |
| Payment history | Record transactions, support payments, and related duties | Fields needed for transactions, reconciliation, accounting records |
| Security logs | Detect anomalous login behavior | Timestamp, event type, and necessary security signals |

Do not specify overly broad purposes like "provide and improve all current, future, and partner services." That phrasing fails to show which data is needed for which activity and limits users' ability to understand or exercise control.

### 2.2. Supporting processing to fulfill the specified purpose

Not every technically new processing step constitutes a **new purpose**.

For example, `Learning Service` passing lesson completion status to `Progress Service` to sync progress across devices may remain within the purpose "display and maintain learning progress." Taking backups for system recovery can also be a technical activity needed to protect data within managed bounds.

Still, "supporting" does not exempt checking minimal data, access, transparency, processing locations, retention limits, and recipients. A new technical service may introduce a processor or extra copy, triggering separate review requirements.

### 2.3. Further processing / secondary use

Occurs when data is processed to produce an outcome **significantly different** from the specified purpose, for example:

- Learning progress data for running courses → ranking individual "reliability" for partners.
- Email for sending account info → delivering personalized third-party advertising.
- Attack-prevention logs → building detailed consumer profiles.
- Support tickets for resolving requests → using chat content as training data for another system.

New uses can occur **within the very same company**, **on the same database**, **by staff with valid technical permissions**, or when generating derived datasets. Neither external data sharing nor a security breach is required for an activity to count as further use.

## 3. Why purpose limitation matters

Purpose limitation helps users know how their data is used while curbing surveillance and inference capabilities as organizations accumulate data over time.

### 3.1. Preventing "function creep"

Initially a system records access history to assist learners; then various teams start using it for ads, scoring, performance monitoring, pricing, and ad hoc research. Each step seems small, yet the cumulative result can drift far from what users were notified of and expect.

### 3.2. Reducing data-linkage and adverse-inference risks

A progress table alone may seem low-sensitivity, yet when joined with login counts, location, study hours, and payment history, the system can infer details about an individual's personal life or capabilities. **Derived data** can still be personal data if linkable to that person.

### 3.3. Curbing unnecessary proliferation and retention

When teams reuse data without evaluating purposes, data easily spreads to analytics warehouses, notebooks, CSV exports, test copies, vendors, and AI pipelines. These copies become hard to govern, delete, or account for.

### 3.4. Clarifying accountability

A product team can assess business value; engineers define flows and technical controls; privacy/legal teams evaluate applicable requirements; security governs safety. **No single party alone can determine the full appropriateness** of a processing purpose.

## 4. How should a reuse activity be assessed?

An assessment can be structured around seven questions before writing code, opening access, or exporting datasets.

### Step 1 — Concretely describe the new purpose

Avoid writing "growth," "optimize experience," or "apply AI" as the sole purpose. Describe the intended **decision or action**.

**Insufficient:** "Use behavioral data to improve the product."

**Clearer:** "Calculate drop-off rates per step in the registration flow to identify screens with UX bugs; reports display only sufficiently large groups."

If building an individual-level model, specify who views results, whether outputs affect users, and which data is fed in.

### Step 2 — Identify the original purpose and collection context

Locate processing records, notices applied at collection, individual choices, data categories, sources, and recipients. Avoid relying solely on one product team's notes: past notices and processing conditions may have differed.

### Step 3 — Examine the link between old and new purposes

Does the new purpose directly serve the old purpose or create another benefit/activity? Could users in the original context reasonably anticipate this activity? Does processing change who uses the data, how it is combined, or its level of impact?

Sharing the same **data field name** does not prove two purposes are compatible. The same email can verify an account and serve partner advertising, yet the purposes and individual expectations differ.

### Step 4 — Evaluate legal basis and applicable rules

There is no single legal "answer template" for every organization. Accountable teams must assess:

- What is the appropriate legal basis for the proposed activity?
- Do applicable rules require a **compatibility assessment of further use**? What are the exact criteria and exceptions?
- Are supplemental notices, valid consent, or opt-out/objection mechanisms required?
- Do sensitive data, children, automated decision-making, data transfers, or external sharing carry specific requirements?

**Do not assume that simply asking for blanket consent legitimizes every activity**, nor assume every new purpose strictly requires consent. Where applicable law permits further use based on a compatibility assessment, its steps and conditions must be followed properly. Without an appropriate basis, change the design or do not process.

### Step 5 — Check necessity and less intrusive alternatives

Ask: can the objective be achieved using aggregate data, reduced-granularity data, synthetic data, de-identified test samples, or processing within existing services without exporting individual records?

For example, to know "how many people completed Course A per month," dashboards normally do not need every email or detailed interaction log. Totals and percentages may suffice; re-identification risks must still be checked if groups are very small or many cross-filters exist.

### Step 6 — Assess consequences and safeguards

Consider consequences if processing works as planned yet produces wrong inferences, unfair classification, excessive monitoring, or unexpected sharing. Encryption and access controls reduce leakage risks, but **do not resolve harm caused by the purpose or processing decision itself**.

### Step 7 — Record the decision and execution conditions

Outcomes may be:

- **Conditionally approved:** purpose has an appropriate basis; narrow fields, recipients, retention limits, update transparency, and establish monitoring.
- **Redesign required:** use aggregate data, drop sensitive fields, do not send to partners, restrict automated decisions.
- **Not deployed yet:** missing legal basis, impact assessment, or required rights mechanisms.
- **Do not execute:** purpose is inappropriate or risks cannot be mitigated to an acceptable level under applicable rules.

Do not treat this as a permanent "Approve" button; changes to purpose, data scope, vendors, or models must be re-evaluated.

## 5. Compatibility assessment: practical question set

Some legal frameworks, such as the GDPR in applicable contexts, require assessing compatibility when using data for another purpose, with specific conditions and exceptions. The questions below are an **analytical tool**, not a universal legal rule or automated conclusion.

| Factor to consider | Practical question | Example |
| --- | --- | --- |
| **Link between purposes** | Is the new purpose close to or far from the original purpose? | Analyzing lesson completion bugs is closer to learning support than selling profiles to advertisers. |
| **Collection context and relationship** | Did users understand or have reasonable grounds to expect the new activity? | Data entered by learners to enroll is not automatically expected to be shared with recruiters. |
| **Nature of data** | Is data sensitive, highly identifying, or producing deep inferences? | Health records or inferred individual scores carry higher impact than aggregate counts. |
| **Consequences for individuals** | Are there risks of tracking, discrimination, benefit denial, or other harm? | A "dropout risk" score given to an advisor differs from a score used to automatically exclude learners from a program. |
| **Safeguards** | Are minimization, access restrictions, pseudonymization, aggregation, retention limits, choice, and oversight applied? | Release only group-level reports and block queries exposing individual records. |

**Note on research or statistics:** Some laws provide specific rules for public-interest archiving, scientific/historical research, or statistical purposes with appropriate safeguards. Do not deduce from the words "research" or "analytics" that any processing is exempt from review; examine the actual purpose, output usage, and applicable regulations.

### Challenge questions before concluding "compatible"

1. Would users be surprised or adversely affected upon learning data is used this way?
2. Are new recipients getting data or can new staff groups view it?
3. Is there a shift from **aggregate reporting** to **individual evaluation**?
4. Are new inferred results created that raw data did not directly express?
5. Does it extend retention duration or increase the number of copies?
6. Can the purpose be achieved with less data?
7. Do legal basis, notices, and individual rights remain appropriate?

If unanswered, do not permit running the new data pipeline merely because implementation cost is low.

## 6. End-to-end example: reusing learning progress

The platform holds `learner_id`, `course_id`, `completed_lessons`, and `last_access_at` to store account-based progress.

The product team raises four proposals:

| Proposal | Relation to original purpose | Points that must be assessed |
| --- | --- | --- |
| **A. Recommend next lesson** based on active course | Potentially close to original learning experience | Personalization scope, necessary data, transparency, appropriate choices, and retention. |
| **B. Monthly completion rate stats** for operations | Can serve service quality management | Necessity, aggregation level, small groups, viewing permissions, and disclosure. |
| **C. Send learner profiles to partner course advertisers** | Differs significantly in recipients and purpose | Separate legal basis, transparency, sharing conditions, choice, and opt-out capability. |
| **D. Score individuals to decide who gets perks or restricted access** | Can substantially change impact on individuals | Assess consequences, accuracy, fairness, automated decisions, and statutory rights. |

One cannot conclude all A/B proposals are automatically valid or all C/D proposals are definitely prohibited: facts regarding applicable law, notices and collection context, legal basis, recipients, and actual design are needed.

### 6.1. Distinguishing data levels per proposal

| Purpose | Data to consider | Data to avoid unless necessity proven |
| --- | --- | --- |
| Recommend next lesson | Active course, current progress, topic choices | Detailed IP, payment history, email, full access logs |
| Monthly completion rate | Completion count, eligible user count, reporting period | Email lists and full ID-tagged events when dashboards only need numbers |
| Service notices | Delivery address, notice type, necessary content | Sensitive data and long-term behavioral history |
| Assess learner-support trends | Specific-purpose signals, verified with retention limits | Joining all available data for unbounded speculation |

**Takeaway:** A new purpose must change decisions regarding **data fields, recipients, granularity, and retention**, rather than merely adding a SQL query onto the existing warehouse.

## 7. Purpose, legal basis, and transparency must be managed separately

Three elements are related yet not identical:

- **Purpose** answers "what for?".
- **Legal basis** answers "under what legal condition is processing permitted?".
- **Transparency** answers "have individuals been adequately and timely informed about the processing activity?".

For instance, "sending invoices," "sending ads," and "analyzing email open rates" may all involve email, yet they are distinct activities. Sharing the same data field does not mean sharing the same basis, rights, or retention limit.

### 7.1. When processing relies on consent

If the new activity must rely on consent under applicable law, the UI must describe the exact purpose and provide a valid choice. In relevant contexts, requirements may include specific, informed, freely given consent via a clear affirmative action that can be withdrawn per regulations.

Do not treat agreeing to receive **essential service emails** as consenting to **partner personalized advertising**. If a user withdraws consent for marketing, the system must halt corresponding processing within the applicable scope and sync to relevant recipients; withdrawal does not automatically erase data still needed for an independent, valid purpose.

### 7.2. When activities do not rely on consent

Some processing may rest on other bases under applicable law, such as legal obligations, contract performance, or other permitted bases. Purpose limitation, data minimization, appropriate notice, and corresponding rights must still be fulfilled.

**Do not use "consent obtained" as a shortcut for every purpose, nor use "system operational needs" to disguise marketing or profiling purposes.**

### 7.3. Sequence when purpose changes

~~~mermaid
flowchart TD
  A["Proposal to use data<br/>for another purpose"] --> B["Specify new purpose,<br/>data fields, and recipients"]
  B --> C["Check original purpose,<br/>context, and notices"]
  C --> D["Assess applicable rules,<br/>compatibility, and legal basis"]
  D --> E{"Valid processing<br/>conditions met?"}
  E -->|Not yet| F["Narrow purpose, change processing,<br/>fulfill conditions, or stop"]
  F --> B
  E -->|Yes| G["Minimize, assess risks,<br/>rights, and retention"]
  G --> H["Update transparency/choice<br/>as needed, technical controls"]
  H --> I["Approve and monitor<br/>purpose in operation"]
~~~

The diagram is a **governance workflow**. It does not conclude by itself what the law permits; outcomes must tie to the organization's processing conditions and specific legal context.

## 8. Privacy by Design: enforcing purpose controls inside architecture

Protecting data via encryption and table access permissions alone is insufficient. A service might hold read permission on `learner_events` for one business operation, yet that does not mean any team may use the data for ad segmentation or individual scoring.

### 8.1. Embedding purpose into data contracts

A flow description helps engineering teams recognize why data crosses service boundaries.

~~~yaml
data_asset: learner_progress
data_subject: learner
owner: learning_product_team

original_processing:
  purpose_id: course_progress
  description: save_and_display_learning_progress
  approved_fields:
    - learner_ref
    - course_ref
    - completion_state
  processing_basis: see_approved_processing_record

proposed_further_processing:
  purpose_id: monthly_completion_analytics
  description: report_completion_rate_by_month
  requested_fields:
    - course_ref
    - completion_state
    - completion_month
  recipient: internal_analytics_service
  compatibility_review: required
  applicable_basis_review: required
  privacy_impact_review: assess_risk
  sharing_review: required_if_external_recipient
  retention_policy: set_after_approval

change_triggers:
  - new_data_field
  - new_recipient
  - new_model_or_inference
  - new_purpose
  - longer_retention
~~~

The values above are an **illustrative documentation template**, not an automatically enforced configuration. Approved policies, specific owners, and corresponding product enforcement mechanisms must exist.

### 8.2. Separating data flows by purpose

Separate data pipelines can be used:

~~~mermaid
flowchart LR
  A["Learning Service<br/>progress data"] --> B["Store/display progress<br/>operational purpose"]
  A --> C["Purpose and field<br/>control gate"]
  C --> D["Minimal transformation<br/>and appropriate aggregation"]
  D --> E["Evaluated internal<br/>analytics"]
  C -. "New proposal requires review" .-> F["Marketing / AI / partners"]
  G["Individual choice / rights<br/>updates"] --> C
  H["Privacy + Security review"] --> C
~~~

The control component need not be a physical gateway; it can combine policies, schema controls, authorization, approval workflows, and runtime checks. The goal is that **a reuse flow cannot be opened simply by having read access to raw data**.

### 8.3. Technical and operational measures

| Issue | Feasible measure | Limitation to remember |
| --- | --- | --- |
| Multiple teams can read source data | Separate service identities and permissions by purpose; grant minimal fields | Technical permissions do not prove a legal basis. |
| Events contain full profiles | Schemas with field allowlists; review new consumers | Topics and dead-letter queues can still retain copies. |
| Data reused in warehouse | Purpose-tagged catalog, dataset-level permissions, export controls | Analysts still need to understand purpose and usage conditions. |
| Derived data emerges | Record source and lineage, result consumers, retention, quality checks | Individual scores or labels can still be personal data. |
| Marketing choices out of sync | Manage choice state per purpose and sync to relevant systems | A single boolean flag for all purposes easily causes mistakes. |
| New purpose extends retention | Retention per dataset/purpose, TTL, deletion jobs | Must handle copies, backups, and retention holds. |
| New partner added | Assess recipient, contracts, location, fields, rights, and deletion | TLS transport does not replace privacy assessment. |

### 8.4. Pseudocode example for purpose verification

~~~text
function requestData(actor, subject, fields, purposeId):
    assertAuthenticated(actor)
    assertAuthorizedForSubject(actor, subject)

    approved = lookupApprovedPurpose(purposeId)
    if approved is missing or not active:
        return DENY("purpose not approved")

    if not approved.allows(actor, fields):
        return DENY("fields or actor outside approved scope")

    if not currentProcessingConditionsPermit(subject, purposeId):
        return DENY("conditions for processing not met")

    return readOnlyApprovedFields(subject, fields)
~~~

This is merely **pseudocode to convey the concept**. Do not assume checking a client-sent `purposeId` suffices: the system must bind purpose to trusted workflows/identities, prevent spoofing, check permissions server-side, update applicable conditions, and monitor data use after grant.

## 9. Data reuse in analytics, research, and AI

### 9.1. Aggregate analytics

For instance, using learning progress to compute average monthly completion rates. Aggregation can lower risk compared to providing individual records, yet purpose, basis, context, and **re-identification potential** in small groups or across multiple queries must still be examined. "Aggregated" does not mean every reuse is automatically valid.

### 9.2. Model training and evaluation

When using customer support logs or learning history to train AI systems, ask further:

- How does the training purpose relate to the original purpose?
- Does the data contain sensitive info or third-party details?
- Can data enter model weights, embeddings, vector indexes, prompt logs, caches, or provider systems?
- Can the model memorize, reveal, or infer information about individuals?
- Can mock data, de-identified data, or purpose-built datasets be used?
- Are there limits on retention, access, rights handling, and risk evaluation for outputs?
- Are proper contracts and conditions in place if sharing with an AI provider?

**That a model "only learns general patterns" is insufficient to conclude no personal data remains or no purpose review is needed.** Input data, architecture, identifiability, and inferable outputs must be examined.

### 9.3. Research and testing data

Using production data to test new algorithms can send personal data onto developer machines, notebooks, staging services, or observability tools. Experiments must start from the goal, check mock or suitable synthetic data options first, and only then consider real data under approved conditions.

If a research/statistical purpose qualifies for specific rules under law, the organization must still fulfill those rules' safeguards and conditions. Do not name a folder `research` to bypass checks.

## 10. Sharing data externally is a critical review point

Internal department access for a new purpose already warrants review. Sending data externally requires additionally assessing **recipient roles and rights**, processing locations, subprocessors, and the ability to fulfill data subject rights.

For example, an email provider sending study alerts may only need an email and notification template. If marketing wants to include score history, study frequency, and dropout predictions for that provider, that is a **change in purpose, data fields, and sharing scope**, not just an API payload expansion.

Before enabling a sharing flow, verify:

1. **Actual purpose** of the recipient: sending on the organization's behalf, analyzing under instructions, or exploiting data independently?
2. **Necessary fields:** can reference IDs, statistics, aggregated outputs, or less granular metrics be used?
3. **Processing conditions:** have legal basis, compatibility, transparency, and user choices been reviewed?
4. **Contractual limits:** can the recipient use data for its own purposes or pass it to subprocessors?
5. **Locations and transfers:** are storage/backup regions and related legal duties clear?
6. **Retention and rights:** who handles deletion/rectification/restriction and verifies outcomes?
7. **Security controls:** are authentication, encryption, key management, authorization, and monitoring adequate?

An HTTPS call may be secure in transit yet still inappropriate under purpose limitation if the sharing purpose has not been assessed.

## 11. Managing multiple purposes on the same data

One email may validly serve login, invoicing, and marketing communications under different conditions. Systems should therefore manage **processing purposes** as separate entities rather than attaching one status to the entire record.

### Example purpose management table (illustrative)

| Purpose | Data used | Basis/conditions | Recipients | When it terminates |
| --- | --- | --- | --- | --- |
| Account | Email, account ID | Per approved processing record | Account Service | When account closes and appropriate retention conditions end |
| Service info | Email, necessary notices | Per approved processing record | Notification Service / processor | When delivery finishes and flow retention expires |
| Optional marketing | Email, relevant preferences | Per approved processing conditions and choices | Marketing Service / suitable partner | When basis ends, purpose finishes, or individual exercises an effective right |
| Operational reporting | Minimal progress or aggregate metrics | Per purpose/context review | Analytics Service | Per approved retention policy |

There is no universal "default 30-day period" or "all data must be deleted immediately after consent withdrawal" across all contexts. Retention limits and exceptions depend on purpose, legal duties, data categories, and applicable regulations.

### 11.1. Stopping one purpose does not necessarily delete the whole record

When a user withdraws marketing consent (where processing relies on consent), the system must halt using the email for that purpose within the applicable scope. The email may still be needed for the account or mandatory notices on an independent basis. This calls for **purpose-scoped restriction of use**.

Conversely, if data was collected solely for a purpose that has ended with no remaining basis to keep it, an appropriate deletion/anonymization plan is needed. One cannot cite "a future purpose might arise" to retain indefinitely.

### 11.2. Derived data also requires purpose governance

A prediction score generated from access history does not automatically escape privacy requirements. Record its source, generating purpose, viewers, lifespan, and handling when individuals exercise rights; evaluate appropriateness of using results for new decisions.

### 11.3. Copies and secondary storage systems

Track reuse flows to warehouses, logs, object storage, event buses, retries/DLQs, caches, search indexes, dashboards, CSV exports, backups, and vendors. Changing purpose often changes **where data resides**, so data maps and deletion workflows must be updated.

## 12. Data subject rights during reuse

Specific rights depend on law and context, potentially including being informed, access, rectification, erasure, restriction/objection to processing, withdrawal of consent, or data portability where applicable. A multi-purpose system must identify **which processing flows each right affects**.

### Example: learner objects to marketing recommendations

A workflow may include:

1. Receive the choice or request via UI/support channel.
2. Identify the requester and the purpose to which the choice applies.
3. Update purpose-control state in the authoritative source of truth.
4. Halt marketing jobs or block data retrieval for that purpose.
5. Sync changes with the marketing platform, processors, or related systems.
6. Handle copies and derived data per appropriate basis/exceptions.
7. Log minimal evidence, monitor failed tasks, and reply with the outcome.

Updating a checkbox to "Off" while a batch job still sends data is **incomplete execution**. Conversely, do not delete information the system remains validly obligated to retain for an independent purpose.

### Handling requests across multiple services

~~~mermaid
sequenceDiagram
  participant U as Learner
  participant P as Privacy/Preference Service
  participant A as Account Service
  participant M as Marketing Service
  participant W as Analytics/Derived Data
  participant V as External Processor
  U->>P: Change choice / submit request
  P->>P: Verify, identify rights and purpose
  P->>A: Update relevant state
  P->>M: Stop use per purpose
  P->>W: Handle eligible copies/derived data
  P->>V: Sync request where applicable
  A-->>P: Confirm
  M-->>P: Confirm
  W-->>P: Confirm/exceptions
  V-->>P: Confirm/exceptions
  P-->>U: Respond with outcome
~~~

The diagram illustrates a coordination design and does not assert every request is granted in full. Outcomes must reflect actual scope of rights, exceptions, and statutory timelines.

## 13. When is a privacy impact assessment needed?

A **Privacy Impact Assessment (PIA)** or **Data Protection Impact Assessment (DPIA)** helps identify impacts on individuals, verify necessity/proportionality, and assess risk-reduction measures. Whether a DPIA is mandatory depends on applicable rules and criteria; it is also a useful governance tool when purposes change significantly.

Consider early assessment if a reuse proposal:

- Combines multiple data sources originally collected for distinct purposes.
- Conducts detailed behavioral tracking, profiling, or inference of private attributes.
- Classifies individuals to make decisions with significant consequences.
- Uses sensitive data, children's data, or vulnerable groups.
- Shares detailed data with vendors or moves to new processing regions.
- Feeds personal data into model training or evaluation.
- Extends retention periods or adds hard-to-delete copies.
- Reduces individuals' ability to understand, object, or exercise control.

### Sample risk table

| Proposal | Risk to individuals | Mitigations to consider |
| --- | --- | --- |
| Use learning history to rank capability for recruitment | Unexpected evaluation, wrong conclusions, impact on opportunities | Check separate purpose/basis; restrict scope and recipients; assess accuracy, consequences, and rights. |
| Combine email, views, and payments for partner ads | Deep tracking, unexpected sharing, loss of control | Do not expand without basis; separate purposes, minimal data, transparency, and appropriate choices. |
| Aggregate analytics to improve lectures | Re-identification via small groups or multiple filters | Group thresholds, query controls, reduce dimensions, restrict permissions and retention. |
| Train AI from support tickets | Exposure of private content, data memorization, misuse | Review purpose/basis, suitable de-identification, narrow dataset, control vendors and outputs. |
| Extend retention of all events | Increased exposure/purpose-drift risk, harder to fulfill rights | Purpose-based retention rules, limit copies, delete/anonymize past approved milestones. |

**Residual risks must be documented.** One cannot use "encryption enabled" to conclude an individual profiling activity has no privacy impact.

## 14. Common mistakes and how to spot them

| Misleading statement | Problem | Proper approach |
| --- | --- | --- |
| "Data belongs to our system, so we can analyze anything." | Confuses operational access with permission to process for any purpose. | Specify purpose, basis, necessity, and boundaries. |
| "Same department, no review needed." | Reuse can occur entirely internally. | Check new purposes even without changing receiving organization. |
| "Got consent at signup." | A generic choice may not cover the new purpose. | Check scope, validity, and withdrawal mechanism where applicable. |
| "It's encrypted, so privacy is enough." | Encryption does not decide whether data should be used. | Assess impact, transparency, and purpose limitation. |
| "Hashed IDs, no longer personal." | May still be re-identified or linked via hashed IDs. | Assess linkability and re-identification in context. |
| "It's statistics, so no need to check purpose." | Statistics can still disclose or exploit outside appropriate scope. | Assess context, small-group risks, and applicable rules. |
| "One-off test needs no review." | Tests can create copies or send data to vendors. | Minimize and approve even in test environments. |
| "We have future analytics purposes, so keep forever." | Vague purpose and unbounded retention. | Set period/criteria; delete or anonymize once basis ends. |
| "Deleting in source DB is enough." | Copies remain in warehouse, events, logs, caches, vendors, backups. | Map all destinations; coordinate deletion per capability and applicable exceptions. |

## 15. Data-reuse proposal review checklist

Use this checklist before opening queries, adding consumers, or approving a new analytics purpose.

### Purpose and basis

- [ ] New purpose is concretely described with intended outcomes and actions.
- [ ] Collection context, notices, original purpose, and related rights/choices have been traced.
- [ ] Relationship between old and new purposes has been checked under applicable rules.
- [ ] Appropriate legal basis, supplemental conditions, and transparency/choice requirements (if any) are identified.
- [ ] Sensitive data, children, automated decisions, or relevant legal exceptions have been evaluated where applicable.

### Data and systems

- [ ] Each field is proven necessary; aggregation, reduced granularity, or source processing was considered.
- [ ] Sources, derived data, services, consumers, stores, vendors, and copies are recorded.
- [ ] Access permissions are restricted by user, role, task, and purpose.
- [ ] API/event payloads, logs/traces, exports, and test environments have been checked.
- [ ] Purpose-based retention and appropriate deletion/anonymization or restriction workflows exist.
- [ ] Syncing of choices and data requests to all relevant recipients is designed.

### Assessment and operations

- [ ] Consequences for individuals are analyzed and PIA/DPIA performed when needed.
- [ ] Recipients, contractual terms, processing locations, and cross-border transfers (if any) are assessed.
- [ ] Decision has an accountable owner, scope, conditions, and appropriate evidence.
- [ ] Re-evaluation triggers exist when changing purpose, fields, models, recipients, or retention.
- [ ] Mechanisms exist to detect out-of-purpose use and handle deviations.

## 16. Practice scenario

**Prompt:** An online learning platform collects `lesson_opened` and `lesson_completed` events to display progress and provide technical support. Marketing proposes using all events tagged with `learner_id` to predict learners likely to buy advanced courses, then sending the list to an external marketing company. Engineering notes that events are encrypted, only authorized staff can access them, and the vendor uses HTTPS.

Analyze:

1. How do the original purpose and new purpose differ?
2. Which risks does current security address, and which privacy questions remain missing?
3. Which data could be reduced or replaced if only interest levels in advanced courses are needed?
4. What needs checking regarding legal basis, compatibility, transparency, and individual rights?
5. If the proposal proceeds for review, which nodes/edges/copies must enter the data map?
6. When an individual requests stopping marketing use or deleting eligible data, which systems must be handled?
7. What signals indicate an impact assessment should occur before deployment?

### Guided solution

- **Different purposes:** using data to save progress/support differs from marketing segmentation and sharing lists of likely buyers externally.
- **Security is only part of the picture:** encryption and access control reduce unauthorized access risks; they do not prove the new purpose is valid or that learners were properly notified.
- **Minimization:** assess whether aggregate course-demand metrics or voluntary preference selections suffice; avoid sending full learning histories.
- **Processing conditions:** review original purpose, compatibility, legal basis, notices, choices, and rights under applicable law. Never assume "we have the data so we can use it."
- **Data map:** at minimum include Learning Service, event broker/topics, retry/DLQ, analytics/warehouse, model scoring, marketing platform, vendor, logs/traces, backups, and exports.
- **Rights and retention:** manage the marketing purpose separately, sync valid requests to destinations, check derived data, failed jobs, and retention holds.
- **Impact assessment:** combining behavioral data, predictive profiling, and external transmission are signals to examine risks to individuals; whether DPIA is mandatory must be determined in context.

**Reasonable outcomes may differ** depending on law, notices, legal basis, processing scope, and actual design options. The exercise builds systematic questioning rather than making legal conclusions without facts.

## Key takeaway

**Reusing data outside its original purpose is a new processing decision requiring evaluation, not merely an operation reading old data.** Before using data for analytics, personalization, marketing, research, AI, or external sharing, establish the concrete purpose, relation to the original purpose, basis and conditions under applicable law, necessary data level, impact on individuals, and full lifecycle of all copies. **Privacy by Design** turns those decisions into data contracts, purpose-scoped permissions, transparent notices, retention limits, and actionable data subject rights in software systems.
