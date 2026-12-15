# What is purpose specification?

**Chapter:** Purpose Limitation  
**Module:** SECURITY_DATA_PROTECTION_PRIVACY — protecting privacy throughout the personal data lifecycle: purpose specification, data minimization, transparent notice, data subject rights, sharing management, retention, deletion, and privacy impact assessment.

An online learning platform asks users to provide their email, phone number, and date of birth, then explains that the data is collected to "improve service quality." This description sounds positive, but it does not indicate which field is needed for which activity, who will use it, and what learners can expect. When the analytics team wants to use learning history to predict dropout risk, they also lack a sufficiently clear reference point to determine whether this is a previously specified purpose or a new use.

**Purpose specification** is the step of turning a business desire into a **clear, specific, explainable, and verifiable purpose for processing personal data**. This step takes place before or at the time the collection decision is made, and is reviewed whenever the way data is used changes. It is the starting point of the **purpose limitation** principle.

> **Legal note:** Different legal systems may use different phrasing and conditions regarding a "specific, explicit, legitimate" purpose, further processing, and exceptions. This lesson introduces a design-thinking framework for product design and does not replace determining the legal basis, scope of rights, notice obligations, or compatibility rules under applicable law.

## 1. Learning objectives

After this lesson, learners can:

1. Define **purpose specification** and explain why purposes must be determined before selecting data fields or collection tools.
2. Distinguish between **business objective**, **processing purpose**, **legal basis for processing**, and **privacy notice**.
3. Write a purpose description specific enough to assess necessity, limit access, define sharing scope, and set retention periods.
4. Recognize signs of overly broad purposes, newly emerging purposes, and cases requiring further-use evaluation.
5. Design a **purpose record** that can link to the data inventory, systems, processing roles, individual rights, and impact assessments.

## 2. What does specifying a purpose mean?

A **processing purpose** answers the question: **"What specific outcome is the organization processing this personal data to achieve?"**. Purpose specification is the activity of **articulating, separating, recording, and maintaining** that answer at a level clear enough for affected individuals to understand and for operators to verify.

One purpose may involve multiple operations: collection, storage, access, analysis, transfer to a service provider, and deletion upon completion. Conversely, a single data field may serve **multiple different purposes**. Therefore, one cannot attach a generic label to a data table and automatically assume every operation on that table shares the same purpose.

For example, a learner's email may serve to:

- Create an account and support login.
- Send an account recovery link when the learner requests it.
- Send mandatory notices about account security changes.
- Send course materials or invoices related to a transaction.
- Send newsletters promoting new courses under an appropriate processing mechanism.

Five activities use the same data but differ in **desired outcome**, necessity, recipients, applicable conditions, choice mechanisms, and retention periods. Each significant purpose must be described and assessed accordingly.

### Purpose specification and purpose limitation

| Term | Core question | Role |
|---|---|---|
| **Purpose specification** | **What, and how specifically**, are we processing the data for? | Sets the initial boundary for collection and use. |
| **Purpose limitation** | Is current collection and use—especially subsequent further use—**within permitted boundaries**? | Prevents unjustified expansion of data use; requires change assessment. |
| **Data minimization** | For the finalized purpose, **which fields and level of granularity are truly needed**? | Reduces the scope of collected and retained data. |
| **Storage limitation** | **Until when** does data need to be kept for the purpose and valid obligations? | Enables expiration, deletion, or anonymization when appropriate. |
| **Transparency** | **How and when** are individuals informed? | Helps them understand processing activities and corresponding rights/choices. |

The relationship is very practical: **one cannot assess "minimal collection" without knowing minimal for which purpose**, nor is it easy to finalize a deletion schedule without knowing when that purpose is fulfilled.

## 3. Distinguishing four commonly conflated layers

The following statements do not mean the same thing:

| Layer | Example | Meaning |
|---|---|---|
| **Business objective** | "Increase learner course completion rate." | Indicates the outcome the business wants to achieve; does not clearly describe data processing. |
| **Processing purpose** | "Use progress on assigned lessons to display study reminders to the learner themselves while they remain enrolled." | States how data is used and the specific outcome for the individual/operation. |
| **Legal basis for processing** | Basis determined under applicable regulations for providing the study-reminder feature. | Answers why the processing activity is permitted; must be assessed separately. |
| **Privacy notice** | "We use your assigned course progress to send study reminders; you can view information on how to manage notifications at..." | Explains the activity in language the relevant individuals can understand. |

**Consent**, when used as an appropriate basis, is also **not the purpose itself**. Writing "purpose: consent obtained" does not explain what the data is processed to do. Conversely, a clear purpose does not automatically establish a valid legal basis or prove that notice obligations have been met.

**Technical activities** such as "sending data to the data warehouse" or "collecting click events" describe the **means**. Without explaining why that operation is needed, who benefits, and how the output is used, the documentation still lacks a purpose.

## 4. What characteristics should a good purpose have?

There is no single wording formula. However, a practically useful description typically has the following characteristics:

| Characteristic | Check question | Weak description | Better description |
|---|---|---|---|
| **Specific** | Which feature or process, and what outcome? | "Improve experience." | "Use lesson ID and completion state to display a progress bar to the learner." |
| **Clear and understandable** | Do users and engineering teams understand it the same way? | "Optimize operations with analytics." | "Count error occurrences during assignment submission to detect faulty UI steps." |
| **Pre-determined** | Was it recorded before collecting or using data? | "Collect first, analyze later." | "Collect defined error events to assess stability of the assignment submission feature." |
| **Scope-bounded** | Who, which data, which channel, which context? | "Track customer behavior." | "Record lesson-page open events during a logged-in session to resume the lesson in progress." |
| **Verifiable** | Is there a way to determine whether an activity stays within the purpose? | "Serve all business needs." | "Use completion state only to send one study reminder for an active enrolled course." |
| **Transparently explainable** | Can an accurate notice be written without vague wording? | "Partners may use information." | "The email provider processes recipient addresses to deliver course notices under our instructions." |
| **Legally and policy aligned** | Are processing conditions, limits, and safeguards in place? | "Allowed because we already have the data." | "Purpose is assessed alongside its basis, notice, rights, and risks prior to deployment." |

A helpful phrasing template is:

> "We process **[data categories]** of **[individual groups]** within **[context]** in order to **[perform activity and achieve specific outcome]**, using **[methods/significant recipients]**, within **[scope and boundaries]**."

This is a **writing aid template**, not a compliance guarantee or complete notice wording. Legal basis, retention conditions, rights, and risks must still be reviewed separately.

### Neither too generic nor needing to describe every SQL statement

The level of detail should suffice to distinguish uses that have **different needs, impacts, or processing conditions**. For instance, "sending registration confirmations" and "sending personalized advertisements" must be separated because they differ in purpose. However, it is not necessary to create a new purpose for each time an email is processed by a queue or each identical event record if all fall within the same described and controlled activity.

## 5. Process for turning a product idea into a processing purpose

Let us start from the requirement: "Increase engagement with the learning platform."

**Step 1 — Identify the business problem.** Learners drop off mid-lesson because they forget where they left off, making it hard to return.

**Step 2 — Describe the user-facing action.** Upon logging back in, the platform displays "Resume from your last lesson."

**Step 3 — Identify necessary data.** Learner ID, course ID, last lesson ID, and completion state. There is no default need to collect precise location, off-app browsing history, or family member data.

**Step 4 — Describe the purpose.** "Store the last lesson position and completion state of learners with an account, to allow the learner themselves to resume the lesson when returning to an enrolled course."

**Step 5 — Define boundaries.** Data is used within the resume-learning experience; it is not automatically shared with marketing or used to infer personal traits. Any use for another purpose requires separate evaluation.

**Step 6 — Check validity and lifecycle.** Identify the processing basis, notice, authorized accessors, retention period or criteria, handling upon account cancellation, and learner rights requests.

~~~mermaid
flowchart TD
    A["Business need"] --> B["Specific outcome for user/process"]
    B --> C["Subject groups and truly necessary data"]
    C --> D["Bounded purpose description"]
    D --> E["Assess basis, transparency, rights, and risks"]
    E --> F["Record in registry and map to systems"]
    F --> G["Deploy with limits, verify, and review"]
    G -->|"New use proposed"| D
~~~

**How to spot the wrong order:** the engineering team is already sending all user events to an analytics tool before answering "what data is needed for what outcome." Purpose specification must participate in the collection decision, not wait until data has accumulated.

## 6. Example matrix: one platform, multiple purposes

Assume the learning platform **LearnHub** provides online learning, course purchases, notifications, and technical support. The rows below are purpose description examples only and **do not conclude the legal basis**.

| Code | Subject group | Described purpose | Data to consider | What is not automatically included |
|---|---|---|---|---|
| **PUR-01** | Account registrants | Authenticate and maintain login sessions to grant account access. | Account ID, appropriate credentials, tokens/sessions. | Behavioral advertising or sharing learner lists. |
| **PUR-02** | Learners | Store lesson state and display last learning position so they can resume courses. | Learner ID, course/lesson ID, progress state. | Evaluating employee job performance at their company. |
| **PUR-03** | Course buyers | Process payments, grant access to purchased courses, and handle refund requests. | Order ID, purchased course, transaction contact, necessary payment status. | Building ad-targeting audiences from spending history. |
| **PUR-04** | Newsletter subscribers | Send emails introducing new courses to subscribed addresses via an appropriate channel. | Email, subscription choice, unsubscribe status. | Sending content on behalf of independent partners for their own purposes. |
| **PUR-05** | Ticket submitters | Use request content and necessary account info to diagnose and respond to reported issues. | Ticket ID, contact, error details, provided data. | Using private ticket content to train models for other purposes. |
| **PUR-06** | Exam feature users | Record submitted work and calculate results to issue grades and certificates per course rules. | Learner ID, answers, scores/results. | Automated scoring of workforce capability outside the program. |
| **PUR-07** | Visitors | Measure page load errors and response times to detect and fix performance issues. | Error details, timestamps, session data as necessary. | Cross-site tracking to identify individuals for advertising. |
| **PUR-08** | Operations staff | Log admin account actions to detect anomalous access and investigate related incidents. | Admin account ID, action, timestamp, result. | Using logs as individual productivity metrics without evaluating the new purpose. |

The matrix rows show that **purpose must be accompanied by context**. A learning result may be displayed to the learner themselves, provided to a corporate program administrator within a defined scope, or fed into an analytical model. Those three activities may require different descriptions, roles, and controls.

### Examples of weak phrasing and how to fix them

**Weak:** "Collect learner information to operate, analyze, improve, research, market, and for other legitimate business purposes."

**Revised into separate purposes:** "Record opened and completed lesson progress so learners can review their learning journey"; "Aggregate completion rates by course to identify lessons with high drop-off"; "Send newsletters about new courses to newsletter subscribers."

Separating purposes does not automatically solve everything: you must still check what data is truly necessary, identification level, recipients, and the legal basis in each case. However, it is the prerequisite to begin checking those issues.

## 7. What should a purpose specification record contain?

A concise description can be included in design docs, a record of processing activities, or governance tooling. The detail must suffice for Product, Engineering, Security, Privacy, Data, and partner owners to check against actual behavior.

| Field | Question to answer | Control benefit |
|---|---|---|
| **Purpose ID / version** | Which purpose, and when was it modified? | Traceability across design revisions and processing times. |
| **Purpose description** | What is the specific outcome of processing? | Checks boundaries of data usage. |
| **Subject group / context** | Who is the data about, and in what relationship? | Avoids conflating B2B, B2C, and employee users. |
| **Data field inventory** | Which fields are needed, at what precision? | Evaluates collection minimization. |
| **Source and collection method** | User-provided, system-observed, customer-uploaded, or inferred? | Identifies notices, accuracy, and data flows. |
| **Legal basis to determine** | Which basis and conditions actually apply? | Prevents confusing naming a purpose with permission to process. |
| **Activities and outputs** | How is data used, inferred, exported, or shared? | Identifies risks and control points. |
| **Controller / processor / recipients** | Who determines the purpose, who executes it, who receives data? | Assesses responsibilities, contracts, and sharing limits. |
| **Notice and choice** | What has been explained to individuals and what rights/choices exist? | Aligns transparency with actual operations. |
| **Retention and termination** | When is it no longer needed, and where does data go afterward? | Designs time-limited valid retention, deletion, or anonymization. |
| **Access controls and restrictions** | Who may use it, and under what limits? | Translates purpose into technical access permissions. |
| **Impact assessment / Owner** | Are there significant risks; who approves and reviews? | Assigns accountability and handles changes. |

**Granularity rule:** one record per **sufficiently distinct purpose**, not necessarily one record per database row. If one purpose involves multiple processing systems, the record must specify those systems and recipients, or link to a version-controlled flow diagram.

### Reference YAML template

~~~yaml
purpose_id: PUR-02
version: 1
title: Tiep tuc bai hoc dang do
description: >
  Luu ma bai gan nhat va trang thai hoan thanh cua hoc vien
  de ho co the tiep tuc khoa hoc dang tham gia khi dang nhap lai.
subject_group: registered_learners
processing_context: self_service_learning
data_fields:
  - learner_id
  - course_id
  - last_lesson_id
  - completion_state
source: learning_application
processing_actions:
  - record_progress
  - retrieve_progress_for_learner
purpose_boundaries:
  - no_unrelated_marketing_use
  - no_employer_performance_scoring_without_separate_review
recipient_categories:
  - authorized_learning_services
access_scope: learner_and_authorized_service_roles
legal_basis_review: pending_context_specific_assessment
privacy_notice_ref: to_be_confirmed
retention_rule_ref: to_be_confirmed
rights_workflow_ref: privacy_requests
owner: learning_product_team
review_trigger:
  - new_recipient
  - new_data_field
  - new_processing_purpose
  - revised_retention_rule
~~~

The YAML content only illustrates **how to record metadata**, not a legal configuration or approved policy. Values marked "to_be_confirmed" indicate missing decisions that require an accountable Owner to complete **before deploying the corresponding activity**. The `learner_id` can still be personal data if it traces back to a learner.

## 8. Purpose is the foundation of data minimization

Only after specifying the purpose can the design team justify each data field. Suppose the product requirement is "let learners resume their current lesson."

| Proposed field | Needed for resuming study? | Rationale |
|---|---|---|
| `learner_id` | Usually a way to link to the account is needed. | Identifies the right learner's progress; use internal identifiers where appropriate. |
| `course_id` | Needed. | Identifies the enrolled course. |
| `last_lesson_id` | Needed. | Knows the resumption point. |
| `completion_state` | May be needed. | Avoids suggesting completed lessons again. |
| Full date of birth | Normally not needed. | Does not help identify the lesson in progress. |
| Precise GPS location | Normally not needed. | The resume feature does not depend on precise location. |
| External browsing history | Normally not needed. | Exceeds the feature's needs. |
| Health data | Normally not needed. | Carries higher risk with no necessary link to the requirement. |

If the team proposes adding a field, they must answer: **"How does this field change the outcome of the specified purpose? Is there a less intrusive way?"**. Do not use "we might need it later" to justify over-collection.

Minimization also concerns **granularity**, **frequency**, **duration**, and **identification level**. For example, calculating course completion rates can use suitably designed aggregate statistics rather than giving full individual behavior to every analytics group. Check the risk of inferring individuals in small statistical groups.

## 9. If the purpose is clear, can data be used for something else?

A common question: "We already have learning history to show progress; can we now use it to recommend courses, measure employee productivity, or run ads?" This is the issue of **further processing (using data for another purpose)**.

Before using data for a new activity, perform the analysis steps:

1. **Identify the original purpose** recorded at collection and the information provided to individuals.
2. **Describe the new purpose accurately**, including outputs, recipients, identification level, and impact.
3. **Determine whether it is the same purpose.** Merely changing implementation technology may still serve the old purpose; creating individual evaluation profiles may be a different purpose.
4. **Assess further-processing conditions** under applicable regulations, including compatibility if required by the legal regime, appropriate basis, transparency, and subject rights and choices.
5. **Update safeguards:** minimal data, accessors, recipients, retention limits, contracts, risk analysis, and purpose record.
6. **Deploy only once required conditions are satisfied**; avoid treating a broad purpose at the end of a notice as an unlimited license for any reuse.

### Factors to examine when assessing compatibility

Depending on the legal system, factors to consider may include:

| Factor | Illustrative question |
|---|---|
| **Link between original and new purposes** | Moving from showing progress to sending study reminders, or to employee performance scoring? |
| **Collection context and reasonable expectations of individuals** | Could learners reasonably expect data to be used to resume a course or be given to independent advertisers? |
| **Nature of the data** | Is the data potentially sensitive, children's data, inferred data, or detailed behavioral information? |
| **Consequences for individuals** | Is there a risk of detriment, excessive surveillance, discrimination, or loss of control over information? |
| **Safeguards** | Are there data minimization, access controls, pseudonymization, genuine anonymization where appropriate, and recipient restrictions? |

These are **assessment questions**, not an automated scorecard producing a legal conclusion. Some regimes may set specific conditions, exceptions, or separate bases for further processing. Do not assert that any "related purpose" is automatically permitted to be processed.

### Distinguishing a change in method from a change in purpose

| Change | Preliminary assessment |
|---|---|
| Moving progress storage to a new system, still serving lesson resumption. | May preserve the same purpose; must still assess processors, security, data transfers, and arising obligations. |
| Changing how the progress bar is displayed to the learner themselves. | Usually a UX change within the existing purpose, if data/uses do not expand significantly. |
| Generating an individual "dropout risk" label and sending it to corporate managers. | Likely a new purpose with different impact; requires separate assessment. |
| Combining learning history with transactions for personalized ad segments. | Clear purpose expansion beyond recording progress; check specific processing conditions. |
| Using login logs to detect intrusions, then feeding logs into an employee scorecard. | Shifts from information security to HR evaluation; should not be treated as the same purpose. |

## 10. Purpose specification and transparent notice

An **internal purpose record** is usually more detailed than a **notice to individuals**, yet the two must align on actual activities. If internal teams plan to use data for behavioral prediction while the notice only says "provide courses," the gap must be assessed and resolved before execution.

### From internal description to plain-language explanation

**Internal description:** "The system records `course_id`, `lesson_id`, completion state, and `learner_id` to restore learning progress for the logged-in account in courses the account participates in."

**User-facing phrasing:**

> We save your last lesson and completion progress so you can pick up where you left off when you return to your account.

The sentence above illustrates only the **purpose** portion of a notice and omits other potentially required components such as processor identity, legal basis, recipients, retention period, rights, and contact channels. With multiple purposes, present them so individuals can distinguish activities needed for the service from optional activities or those with significant impact.

### Do not use "open-ended purposes" to bypass limits

Phrasings to avoid or review:

- "To provide the service and **all related purposes**."
- "Use data for **any legitimate business need**."
- "For product development, research, analytics, marketing, and **our partners**" without clarifying the activities.
- "Users consent to **all current and future uses of data**."

Overly broad statements neither help users understand the scope of use nor give engineering teams concrete criteria to check a new use.

## 11. Turning purpose into technical controls: Purpose by Design

Purpose specification has value when it moves from documentation into actual design. Merely tagging a purpose on paper while every service can read and export all data makes boundaries easy to cross.

### Mapping from purpose to data flow

~~~mermaid
flowchart LR
    A["Feature: resume lesson"] --> B["PUR-02: store last learning position"]
    B --> C["Minimal fields: learner/course/lesson/progress"]
    C --> D["Authorized learning APIs and services"]
    D --> E["Display to authorized learner"]
    B --> F["Retention and deletion rules"]
    B --> G["Notice and subject rights workflow"]
    H["Request to use for ads"] --> I["New purpose: requires separate assessment"]
~~~

Commonly considered controls:

| Control | How it helps limit purpose | Limitation to remember |
|---|---|---|
| **Purpose ID in metadata** | Each data flow links to an approved purpose. | An ID does not prevent access by itself without policy enforcement. |
| **API and service-account authorization** | Only appropriate apps/staff can use necessary data fields. | Permissions must be checked in the backend and replicas, not just the UI. |
| **Data isolation by context and tenant** | Prevents misusing corporate course data for personal courses or vice versa. | Reports and exported files must also be controlled. |
| **Data contracts / schema validation** | Prevents adding new fields to events without purpose justification. | Does not catch new purposes on existing fields without a change process. |
| **Data field classification and labeling** | Supports reviewing PII, sensitivity levels, and receiving systems. | An "anonymous" label requires practical assessment of re-identification risk. |
| **Per-purpose preference management** | Enforces opt-in/withdrawal of consent when the activity relies on that mechanism. | Does not replace identifying the basis and appropriate rights for other purposes. |
| **Purpose-based retention schedules** | Reduces keeping data after the purpose or valid obligation ends. | Must review replicas, backups, BI, partners, and retention holds. |
| **Change review and decision logs** | Creates a checkpoint when adding uses, recipients, or data types. | Effectiveness depends on enforcement processes and accountable owners. |

### Pseudocode example of purpose checking

~~~text
function authorizeProcessing(actor, dataset, requestedPurpose, action):
    spec = loadApprovedPurpose(requestedPurpose)
    assert spec.isCurrent
    assert spec.covers(dataset.subjectContext, dataset.category)
    assert spec.allowedActions.contains(action)
    assert actor.hasPermission(dataset.scope, action)
    assert processingConditionsSatisfied(spec, dataset)
    assert restrictionsAndRetentionAllow(action, dataset)
    logDecision(actor, dataset.reference, requestedPurpose, action)
    return ALLOW
~~~

This is only a **mental model**. In implementation, actor permissions, legal basis, consent status where applicable, exceptions, data transfer flows, and audit controls must be designed to match the real architecture. An `ALLOW` from a technical system does not by itself replace legal assessment of the processing.

## 12. Party roles and purposes when sharing data

A purpose specified in a product does not automatically permit a partner to use data for its own purposes. Before sharing, clarify:

1. **Who the recipient is**, and their role for each activity: processing under instructions, independent control, or joint determination of purpose under applicable law.
2. **The recipient's purpose:** does it fall within the specified scope or constitute a new purpose?
3. **Which data** truly needs to be transferred; can fields be dropped, granularity reduced, or aggregates used?
4. **Basis, transparency, and choices** for data subjects: how are they determined and implemented?
5. **Retention scope, subprocessors, cross-border transfers, protection, and data deletion/return:** where are they governed?
6. **Who is responsible** for handling rights requests, purpose changes, incidents, and compliance verification?

**Example:** LearnHub hires an email provider solely to send course completion notifications. If the provider independently uses the learner list for its own advertisements, that may be a different activity requiring separate assessment of purpose, roles, and processing conditions. The label "partner" does not decide what they may do with the data.

### Data lineage helps enforce purpose specification

**Data lineage** records where data is created, which systems it passes through, where it is transformed, combined, and exported. When each path or dataset is linked to a processing purpose, engineering teams can detect:

- A collection event adding fields outside the purpose scope.
- An analytics table being used for a new purpose without an assessment record.
- A partner receiving more data fields than necessary.
- A copy still existing after retention periods or valid requests have ended.

Lineage aids inventory, but an accountable person is still needed to determine necessity, processing conditions, and safeguards.

## 13. Purpose specification and retention periods

A clear purpose description helps answer **when the processing need ends**. However, the end of a product need does not mean all data must be deleted at the exact same time: some data may have retention obligations or another processing basis that must be identified separately.

| Purpose | Signal that the purpose has ended | Decision required |
|---|---|---|
| Display progress for an active course | Course completed, discontinued, or service relationship changes per policy. | Should learners still view history; what are the retention criteria and period? |
| Process refunds | Refund workflow completed. | How long must records be kept under valid obligations; which supporting data is no longer needed? |
| Send marketing newsletters | Subscriber withdraws consent/changes choice or sending purpose ends. | Stop sending, sync with provider; handle marketing data and choice evidence per regulations. |
| Investigate a support ticket | Ticket resolved and valid post-support window expires. | Is there a retention period for handling complaints, quality assurance, or other obligations? |
| Detect anomalous access | Security need fulfilled within the policy-defined window. | Set expiration schedule for logs; check holds during active incident investigations. |

Do not assign one blanket retention period to the entire `users` table if different record types or purposes have distinct rules. Account for copies in analytics warehouses, support tools, exported files, caches, backups, and partners; deleting in the UI alone is insufficient to claim completion across the full scope.

## 14. When is a privacy impact assessment needed?

Purpose specification is a critical input to a **Privacy Impact Assessment (PIA)** and, where required by applicable law, a **Data Protection Impact Assessment (DPIA)**. Not every minor change automatically requires a DPIA, but careful review is warranted when a new purpose is likely to significantly change the impact on individuals.

Early review signals:

- Collecting or inferring sensitive information for an activity not included in prior purposes.
- Tracking behavior at high granularity or combining data from multiple contexts.
- Using model outputs to classify, score, or make decisions with significant effects on people.
- Sharing personal data with a new partner, especially when the recipient determines its own purpose.
- Shifting data from operational functions to employee monitoring or personalized advertising.
- Extending processing to children or groups at risk requiring enhanced protection.

PIA/DPIA helps verify **necessity**, less intrusive alternatives, risk levels, and mitigation measures. Yet a completed assessment does not automatically legitimize an unjustified or inappropriate processing purpose.

## 15. Practical scenario: from recording progress to predicting dropout

**Context:** LearnHub stores `learner_id`, lesson ID, completion state, and last study timestamp so learners can resume enrolled courses. The initial record states:

> PUR-02 — Record last learning position and state so logged-in users can resume enrolled courses.

Three months later, the Data team wants to train an AI model predicting "dropout risk," send individual results to corporate managers buying training packages, and transfer event history to a model provider.

### Change analysis

| Aspect | Recorded purpose | New proposal | Matters to assess |
|---|---|---|---|
| **Outcome** | Learner resumes from last lesson. | Predict dropout risk per individual. | Is this a new purpose, and what are the further-processing conditions? |
| **Output recipient** | The learner themselves. | Corporate training managers. | What are access permissions, expectations, and learner notices? |
| **Data** | Lesson position and completion state. | Detailed events, timestamps, scores, and possibly tickets. | Which fields are truly necessary; can granularity be reduced or fields dropped? |
| **Recipients** | Internal learning services. | Model provider and corporate administrators. | Roles, contracts, recipient's own purposes, data transfers? |
| **Risks** | Incorrect progress display. | Inaccurate predictions, adverse classification, unexpected surveillance. | Is PIA/DPIA, quality control, and impact review needed? |
| **Retention** | Follows learning progress lifecycle. | Training data, model, and prediction outputs. | What new copies and retention/deletion rules arise? |

One cannot simply edit the text from "resume lesson" to "resume and analyze all behavior" and consider it resolved. The team must define **PUR-09 — dropout risk prediction purpose** if appropriate after assessment, clarifying every field, output, recipient, condition, and learner choice.

### Example of a new purpose description submitted for assessment

> "Analyze completion state and study pace in courses assigned by an enterprise to estimate learners at risk of not completing on time, in order to assist training coordinators in proactively offering support; prediction results are provided only to approved groups within the program scope and do not automatically determine disciplinary action or HR evaluation."

This description is **better** because it states outputs, data, context, and boundaries, yet it does not prove deployment is permitted. Legal basis, responsibilities between LearnHub and enterprise customers, accuracy, risks, notices, retention, and processing conditions with the AI provider still need assessment. Purpose documentation is an **input to a decision**, not a substitute approval.

### What if the enterprise proposes expanding further?

Suppose managers want to use those prediction scores to **score employee productivity**. Even though the data and model already exist, this use has different outputs and impacts: it cannot automatically be treated as part of the learning support purpose. A new proposal must be documented, separately assessing the employment relationship, individual expectations, processing conditions, and decision-making risks.

## 16. Common mistakes in purpose specification

1. **Writing overly broad purposes:** "operations, improvement, and other purposes." Provides no real boundary to check new uses.
2. **Describing only technology:** "using Kafka, data lake, dashboards, and AI." These are processing means; they do not state outcomes for personal data.
3. **Confusing purpose with legal basis:** "the purpose is contract performance" without explaining the feature or processing outcome.
4. **Confusing purpose with consent:** "customer ticked the checkbox so we can use the data." Consent conditions and purpose scope must still be examined.
5. **Lumping distinct purposes together:** putting login emails, invoicing, ads, and anti-fraud under one "account management" label.
6. **Collecting first and justifying later:** teams sending events to an analytics partner before deciding what data is actually needed.
7. **Failing to separate B2B/B2C contexts:** self-purchased course history used in progress reports for an enterprise funding a corporate account.
8. **Not documenting recipient boundaries:** a provider receiving data under instructions independently using it for another purpose without assessment.
9. **Not updating when functionality changes:** using old data to predict, monitor, or evaluate individuals without reviewing the new purpose.
10. **Setting purposes without system enforcement:** teams still able to export entire data tables for any ad hoc task.
11. **Not linking purpose to retention:** data and copies persist indefinitely even after the original function has ended.
12. **Treating pseudonymized or aggregated data as always out of scope:** pseudonymized data can still link to individuals; small statistical groups can be re-identified.

## 17. Self-check exercise with answers

**Scenario:** An app requests name, email, date of birth, GPS location, and click logs to "personalize learning." The product team actually wants to implement three features: save unfinished lessons, recommend courses matching completed ones, and send emails introducing new courses.

**Question 1:** Should a single "personalize learning" purpose be kept?

**Suggested answer:** At least uses with different outputs and conditions should be separated: saving progress to resume learning, in-app course recommendations, and sending marketing content via email. Only after separating can necessary data, legal basis, access rights, retention, and appropriate choice mechanisms be determined.

**Question 2:** Which fields can be removed for the save-unfinished-lesson feature?

**Suggested answer:** Date of birth and precise GPS location are usually unnecessary; detailed click logs are also usually unnecessary if the last lesson ID and progress state already exist. Actual necessity must be assessed before collection.

**Question 3:** Does a sufficiently specific purpose description guarantee processing is permitted?

**Suggested answer:** No. Purpose is one of the elements to determine; one must still assess the legal basis and related conditions, notice, data subject rights, safeguards, and party responsibilities.

**Question 4:** After progress data exists, a provider proposes using it to train an advertising model. Can this be deployed immediately?

**Suggested answer:** Not by default. The new purpose must be clearly documented, and further-use conditions, data types, recipients, risks, contracts, notices, choices, and options to minimize or avoid transferring data must be evaluated.

## 18. Checklist for writing a purpose specification

Before finalizing a form, feature, event-collection API, or personal-data sharing agreement:

- [ ] Is the purpose **recorded prior to collection or deployment** of the corresponding use?
- [ ] Does it articulate a **specific outcome**, instead of merely using terms like "analytics," "improvement," or "business purposes"?
- [ ] Are purposes with **different outputs, recipients, conditions, and impacts** separated?
- [ ] Have **data subjects, B2C/B2B/employee/partner context**, and data sources been identified?
- [ ] Does every field and granularity level have a **necessity rationale** for the recorded purpose?
- [ ] Have the **legal basis**, notice, and choice/consent mechanisms where needed been determined under applicable rules?
- [ ] Are **controllers, processors, recipients**, transfer flows, and data usage limits documented?
- [ ] Are there **permissions, API controls, contracts, or system rules** to prevent out-of-purpose use?
- [ ] Are **retention periods or criteria**, exceptions, and handling of copies, deletion, or anonymization where appropriate defined?
- [ ] Is there a mechanism to receive and fulfill **data subject rights** tied to each activity?
- [ ] Do new purposes or changes in data, recipients, or users have a **re-assessment process**, checking PIA/DPIA needs?
- [ ] Does the record include **Owner, version, review date, and links** to policies, data flows, and related assessments?

**Remember:** Purpose specification is answering **"what specific outcome is personal data processed to achieve?"** with enough clarity for all parties to understand, verify, and constrain. A well-specified purpose is the foundation for selecting minimal data, providing honest notices, controlling sharing, evaluating further use, and ending the retention lifecycle on time. Purposes must be maintained alongside the product and data flows, not written once and forgotten.
