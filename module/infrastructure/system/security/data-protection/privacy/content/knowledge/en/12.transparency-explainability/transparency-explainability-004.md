# Right-Sized Explanations for Each Audience

**Chapter:** Transparency and Explainability  
**Module:** SECURITY_DATA_PROTECTION_PRIVACY — protecting privacy across the entire personal data lifecycle, from purpose specification and collection minimization to transparent notices, exercising data subject rights, Privacy by Design, sharing controls, retention, data deletion, and privacy impact assessments.

An online learning platform predicts which learners are at risk of not completing a course. When a learner asks "Why did I get this study reminder?", a hundred-page description of the machine learning model does not help them understand. Yet replying "Because the system assessed that you need support" fails to show what data the system used, who receives the result, or what the learner can do if information is inaccurate. Meanwhile, engineers need algorithm versions and feature sources to debug issues; Privacy teams need purposes, processing grounds, and impacts; and corporate administrators should only view data within defined permission scopes.

**Right-sized explanations for each audience** means designing transparency content tailored to the recipient's **role, right to know, action goals, and comprehension level**. "Right-sized" **does not mean hiding mandatory disclosures**. It means delivering **accurate, understandable core information**, structured into layers, adding depth for those needing to act or audit, while protecting other individuals' personal data, system security secrets, and authorization boundaries.

> **Scope note:** Specific duties regarding notices, automated decision explanations, individual rights, security, and responding to authorities vary by law and context. Some regimes like the GDPR carry specific requirements for processing disclosures and certain automated decisions; do not assume every system or every AI recommendation carries identical duties. This lesson provides design and governance guidance and does not replace reviewing applicable legal requirements for your organization.

## 1. Learning Objectives

After this lesson, learners can:

1. Distinguish **transparency**, **explainability**, **auditability**, and **actionability**.
2. Identify distinct explanation-recipient groups and their specific needs and boundaries.
3. Design a **shared core of facts** alongside **supplementary explanation layers** without distorting content or omitting mandatory duties.
4. Draft suitable explanation examples for learners, enterprise customers, support, engineering, and privacy teams.
5. Present limits of AI explanations, uncertainty, input data, consequences, and ways to request correction or review where applicable.
6. Verify explanation quality using practical questions, access controls, lifecycle transparency, and operational evidence.

## 2. How Is "Right-Sized" Evaluated?

An explanation is sufficient when it **matches actual operations**, the recipient **understands essential points**, **is not led to false conclusions**, and can **take action or verify accountability** appropriate to their role.

| Criterion | Verification Question | Example |
|---|---|---|
| **Accurate** | Does content match real data and live operations? | Do not claim "we do not share" if the system sends progress to vendors or authorized admins. |
| **Complete within scope** | Are any purposes, data, recipients, retention, rights, or key required facts omitted? | State that learning data generates suggestions, rather than only saying "AI improves experience." |
| **Understandable** | Can the recipient rephrase it in their own words? | "Your most recently completed lesson" is clearer than "`completion_state` variable." |
| **Relevant** | Does content help resolve the specific question or responsibility? | Engineers need data sources, model versions, and logs instead of slogans like "Fair AI." |
| **Actionable** | Does the recipient know next steps or support/rights channels? | Indicate where to fix progress, change preferences, submit requests, or contact support. |
| **Within permission scope** | Does it leak personal data, security secrets, or out-of-authority info? | Enterprise A's manager must not see Enterprise B's learners just because they need a report. |
| **Verifiable** | Are sources, owners, versions, and evidence backing major claims? | Incident reports cite verified decisions, timestamps, and outcomes instead of asserting "deleted everywhere." |

**There is no single standard word count.** A 40-word explanation may suffice for a simple feature toggle; a decision affecting learning opportunities or employment may require deeper context, review processes, and feedback channels. Length never substitutes for quality.

### Two Extremes to Avoid

- **Too little:** "The system decides algorithmically," "We keep data as needed," or "You failed due to low score" without stating scope, verifiable cause, and resolution paths.
- **Too much, unstructured:** dumping entire data specs, logs, or model formulas onto users; they cannot locate essential answers while risking data leaks or confusion.

Layered design avoids both: **core content is always present**, while deeper technical or procedural details go to those with matching need and authorization.

## 3. Four Concepts to Distinguish

| Concept | Question | Illustration |
|---|---|---|
| **Transparency** | Which data categories does the org process, why, by whom, how long, and with what rights? | Privacy notice explaining use of learning progress to recommend next lessons. |
| **Explainability** | How did processing or a specific result form, within feasible and necessary limits? | "Reminder generated because course deadline nears and final section completion isn't recorded." |
| **Auditability** | Can events, rules, data, and versions that generated the outcome be verified? | Storing event IDs, rule versions, timestamps, and job results for investigation. |
| **Actionability** | What should the recipient do when data is wrong or they disagree with an outcome? | "Check progress under Learning or submit a support request if already completed." |

Explainability does not always mean disclosing source code or model coefficients. Conversely, a neat model diagram does not prove the system is transparent regarding purposes, processing bases, recipients, or learner rights.

**Related artifacts:** a privacy notice typically describes **processing activities**; a case explanation describes **what happened in one instance**; an audit report describes **rules and evidence to verify accountability**. All three may share facts while differing in structure, depth, and audience.

## 4. Mapping Recipient Groups and Need-to-Know Boundaries

"Audience" means more than job titles. Consider **relationship to data**, **authority**, **impact exposure**, **comprehension capacity**, and **request objective**.

| Recipient Group | Common Questions | Priority Content | Boundaries to Enforce |
|---|---|---|---|
| **Learners / individual users** | How is my data used? Why did I get this suggestion/alert? | Purpose, data categories, outcome, recipients, retention/criteria, rights, and how to fix or get help. | Never expose other learners' profiles. |
| **Representatives / guardians where applicable** | What data of a child or represented person is processed? | Age-appropriate language, impacts, rights, support channels, representative verification. | Do not assume every relative has viewing rights. |
| **B2B customer admins** | Why was this report generated and who is in scope? | Training purpose, report fields, program/tenant scope, retention, responsibilities, sharing limits. | Never show B2C data or other tenants outside defined permissions. |
| **Support teams** | How should we explain an issue or individual request? | Processing status, verified answers, remediation steps, escalation paths. | No blanket right to view all fields or state unverified guesses. |
| **Product/Business Owners** | What outcome does the feature serve and what impacts arise? | Purpose, target users, needed data, UX, choices, and quality metrics. | Never use marketing copy in place of privacy assessments. |
| **Engineers, Data/AI, SRE** | Which rules, versions, and data sources drive processing? | Flow diagrams, schemas, feature lineage, events, access, tests, bounded logs, and retention. | Role-based access; avoid logging redundant personal data. |
| **Privacy/Legal/DPO or equivalent** | Are basis, transparency, minimization, and rights aligned? | Activity records, basis assessments, recipients, applicable laws, risks, rights, and evidence. | Need-to-know access; do not inspect full private content by default. |
| **Security/Incident Response** | Was there a breach, who is affected, what actions were taken? | Scope, timing, systems, propagation paths, and technical evidence needed for investigation. | Protect exploit details and third-party data; follow notification workflows when obliged. |
| **Authorized auditors/regulators** | Is there evidence substantiating operations and decisions? | Processes, controls, logs, versions, assessments, and outcomes within mandate. | Provide only scoped, justified evidence; avoid unconditional broad access. |
| **Vendors/processors under instruction** | What must be done and what uses are prohibited? | Contracted purpose, minimal data, instructions, security, retention/deletion, and reporting. | Never repurpose received data into an asset for own purposes without valid assessment. |

**Note:** this table does not confer legal rights onto any role. Being a "manager," for instance, does not grant automatic access to all employee data. Access must be determined by law, contract, purpose, role, and specific processing context.

## 5. One Shared Truth Core, Multiple Explanation Layers

Layering explanations does not mean inventing different "truths" for different audiences. Every layer must derive from the **same actual processing activity** without contradiction.

### Layer 1 — Fast, Context-Aware Answer

Inside product screens or direct messages, prioritize: **what is happening**, **why**, **which main data**, and **what the person can do**. Example:

> You received a study reminder because course PRIV-101 is nearing its deadline and your progress does not yet show completion. We use completion status and course deadlines to send reminders. If your progress looks wrong, check the Learning page or contact support.

This is a **hypothetical example**. Never send detailed progress data over channels that fail to verify the proper recipient.

### Layer 2 — Processing Activity and Privacy Explanation

Users can expand details to view: data types, sources, purposes, legal basis where required, recipients, retention criteria, rights/choices, support channels, and request handling status. This layer can take the form of an activity table, privacy page, or feature-linked explainer.

### Layer 3 — Specific Case or Decision Explanation

When someone asks "Why did **I** get this alert?" or contests an outcome, they may need an explanation of **relevant inputs, rules/models, timing, and limits of the conclusion**, aligned with rights and applicable law. Content must separate **verifiable facts** from **uncertain inferences**.

### Layer 4 — Role-Restricted Internal Evidence and Specs

Engineering, Privacy, Security, and audits need data maps, logic versions, policies, events, tests, decisions, and remediation records. Never use this layer as an excuse to deny **personal information individuals are entitled to receive** in earlier layers.

~~~mermaid
flowchart TD
    A["Processing activity with clear source and Owner"] --> B["Consistent core of facts: purpose, data, impact"]
    B --> C["Layer 1: short, contextual answer"]
    B --> D["Layer 2: notice and rights"]
    B --> E["Layer 3: specific outcome/case explanation"]
    B --> F["Layer 4: technical/audit evidence"]
    C --> G["User needs to understand and act"]
    D --> G
    E --> G
    F --> H["Authorized staff and empowered bodies when applicable"]
~~~

## 6. Explaining at the Right Moment in the Data Lifecycle

**A single policy page on a website does not solve every scenario.** Timing and channels must mirror how data is collected and used.

| Stage | When to Consider Explaining | Example Phrasing |
|---|---|---|
| **Before or at collection** | Forms, SDKs, cookies, accounts, file uploads. | "We need your email to create your account and send service notices; promotional newsletters have a separate choice where applicable." |
| **Starting purpose-based processing** | When enabling new analytics or recommendations. | "If enhanced suggestions are on, the system uses completed courses to order upcoming course recommendations." |
| **When sharing/reporting** | Data passes to support units or authorized B2B admins. | "Progress on company-assigned courses may appear in your organization's training reports within defined scope." |
| **When generating user-impacting results** | Alerts, classifications, recommendations, or automated decisions. | "Alert generated from incomplete lesson status and configured deadline; this is a support cue, not an ability verdict." |
| **Upon changing purpose/recipients** | New features, integrations, re-analyzing historical data. | Describe what changes, which data, consequences, and choices/rights if any. |
| **When individuals exercise rights** | Access, rectification, objection, consent withdrawal, deletion/restriction. | Explain processed scope, pending items, and justified exceptions where applicable. |
| **At retention expiry or post-deletion** | Account closure, retention, replica handling. | State accurately which data was deleted, what remains under obligations, and completion criteria. |

**Practical rule:** explain **early enough for affected individuals to understand impacts beforehand** when required by law, and update when activities shift. Never assume editing a notice page after a feature went live validates prior processing.

## 7. Writing for Learners or Individual Users

For learners, answers typically need to tie to **their own event**, use everyday language, note conclusion limits, and provide action paths.

### A Structured Pattern

> **What happened:** [result or message the learner sees].  
> **Why:** [relevant data and rules, accurate and verifiable].  
> **Who can see it:** [recipient groups if relevant].  
> **What you can do:** [update, change choices, request help, or exercise regulatory rights].

For example, instead of "Your account was flagged for risk by the system," write:

> We temporarily asked you to re-verify your login because the system detected an unusual access attempt. This is an account security measure, not a conclusion that you did anything wrong. If this was you, complete the verification step provided; otherwise, contact support via official channels.

It is neither always possible nor advisable to disclose all fraud signals, as doing so could expose safeguards or others' data. However, you must provide **the level of information and rights required by law**, truthful general reasons, and verification/remediation channels where appropriate—never use "security" as a blanket excuse to refuse all explanation.

### Caution on Saying "We Know"

If a system **predicts** a learner may drop a course, never write "We know you will drop out." State that it is a **data-based estimate**, prone to error, and explain how to respond within technical and legal capabilities.

## 8. Explaining to Enterprise Customers and B2B Admins

Enterprise admins typically want to know how reports are generated, data reliability, metric interpretation, and viewing scope. They **do not automatically hold rights** to inspect all personal data of employees or learners.

### Clarifying Three Boundaries

1. **Program boundary:** strictly courses and learners belonging to the defined training program.
2. **Field boundary:** strictly report columns truly needed for a justified purpose, such as program completion status; never auto-export personal support tickets or self-purchased courses.
3. **Interpretation boundary:** completion rate is a learning metric within a program, **not inherently a measure of work productivity, attitude, or employee character**.

### Report Explanation Example

**Better report notice:**

> This report aggregates completion statuses for courses assigned by your organization during the selected period. Only accounts within the program and current permission scope are included. Figures may update after learners finish syncing submissions; displayed figures do not evaluate job performance or ability outside the program.

If an admin requests full name lists, personal scores, or out-of-scope support data, **verify permissions and purpose** rather than simply writing a new query. Buying a corporate subscription does not grant access to an employee's entire learning history.

### Explaining Inter-Organizational Responsibilities

For each activity, clarify who decides purposes, who processes under instruction, sharing conditions, retention, and privacy contacts per actual roles. Terms like "controller," "processor," or other relationships must follow law and operations, not contract labels alone.

## 9. Explaining to Support and Operations Teams

Support needs **accurate, verifiable answers**, yet not every support agent needs access to every field or raw log.

### Sample Response Script

**Learner asks:** "Why does the system say I'm incomplete when I already finished the final assignment?"

**Unsubstantiated reply:**

> The system is definitely right. Please redo the assignment.

**More responsible reply:**

> The system has not yet recorded a completed status for this course's final assignment. We will check your submission event and sync state within necessary scope. If an update error occurred, our team will fix it and notify you. You do not need to send your password or full personal details for us to check.

Support needs to know:

- **Which facts are verified** versus still hypothesized.
- **Data sources** they may access and the minimum level needed to resolve tickets.
- **Escalation thresholds** for Engineering, Security, or Privacy.
- **Approved explanation templates**, avoiding promises to delete everywhere or asserting uninvestigated causes.
- **Rights channels** or complaint workflows under applicable law and procedures.

**Never paste ticket contents, sensitive data, or user screenshots into public channels** to speed up troubleshooting. Use access-controlled ticketing systems and minimize data before sharing.

## 10. Explaining to Product, Engineering, Data/AI, and SRE

Technical teams need to understand **how outcomes are produced and how to reproduce bugs**, while keeping access scoped to job duties.

| Team | What Must Be Described? | Accompanying Evidence/Artifacts |
|---|---|---|
| **Product** | Purpose, expected behavior, genuinely needed data, learner risks. | Product requirements, flow maps, user-facing explanation templates. |
| **Backend/Frontend** | Data fields, APIs/events, trigger conditions, display locations, permissions, error handling. | Data contracts, schemas, functional tests, and authorization tests. |
| **Data/AI** | Target definitions, training data, features, model versions, reliability, bias. | Model cards, data lineage, performance evals, at-risk group testing. |
| **SRE/Operations** | Systems, queues, sync states, recovery, log data needed for investigation. | Runbooks, correlation IDs, audit logs, retention/restore procedures. |
| **Security** | Disclosure risks, privilege escalation, logic abuse, incident response. | Threat models, access controls, integrity verification. |

### System-Level vs. Case-Level Explanations

- **System level:** which data a model/rule typically uses, its limits, how quality is measured, who owns it, and when it is reviewed.
- **Case level:** which version, data, and events drove a specific result, when, and where the output could be wrong.

In complex AI models, **honest explanations can sometimes only describe influential factors or test findings without proving a simple causal link**. Never turn feature-importance scores into "because you did X, outcome Y happened for sure" if the method does not support that conclusion.

### Logs Must Be Sufficient to Reconcile Without Becoming a New Data Store

Store request IDs, model or rule versions, timestamps, statuses, and proper evidence links. Avoid dumping names, emails, ticket text, or detailed inputs into logs for every event. Pseudonymous IDs can still be personal data if linkable to people; logs themselves need separate access controls, security, and retention schedules.

## 11. Explaining to Privacy, Legal, Audits, and Empowered Authorities

Accountability reviewers need the ability to link **published claims** to **live operations**.

| Area to Verify | Appropriate Questions | Typically Useful Evidence |
|---|---|---|
| **Purpose and basis** | Is the purpose specific enough? What basis or conditions apply? | Activity records, basis assessments, approval decisions. |
| **Transparency** | What were users told, and when? | Notice versions, UI/choice screenshots within needed scope. |
| **Minimization** | Which fields are needed; are less intrusive options available? | Data field matrices, data contracts, review outcomes. |
| **Data and sharing** | Where does data originate, where does it go, who views it? | Inventory, lineage, contracts, and recipient lists. |
| **AI outputs / impact** | What results does the system produce; what risks affect individuals? | Model descriptions, testing, PIA/DPIA where appropriate. |
| **Retention/deletion** | Which periods/criteria, exceptions, and execution evidence? | Retention schedules, job statuses, per-replica reconciliation reports. |
| **Rights fulfillment** | How are requests verified, assessed, and answered? | Workflows, statuses, rationales, and scoped evidence. |

Not every auditor or requester is entitled to direct access to granular personal data. Apply **legal basis for disclosure, authority, need-to-know, secure transmission, and access-log controls**. At the same time, never invoke "trade secrets" as a blanket refusal for information legally required to be provided.

## 12. Explaining AI Outputs: From High-Level Overview to Case Reasons

Suppose LearnHub includes a course recommender. A learner sees "Recommended: Application Security." There are at least four distinct layers of information:

1. **Purpose:** help learners discover courses potentially matching their interests.
2. **Data used:** e.g., completed courses and learner-selected topics, if that data is actually used.
3. **General mechanism:** system ranks courses by relevance signals; it is not concluding the learner must take that course.
4. **Case explanation:** this course appeared because its topics relate to courses the learner completed or selected, **provided the system can prove and trace those corresponding signals**.

**Never invent reasons** from marketing templates. If a model cannot provide reliable case-level reasons, honestly describe general signals and explanation limits; consider adding observability, checks, or redesign if product/legal requirements demand deeper explainability.

### Levels of AI Explanation

| Level | Typical Recipient | Example |
|---|---|---|
| **Disclosing whether AI is used** | Users | "Recommendations are ordered automatically from in-app learning info." |
| **Data sources and purpose** | Users, Privacy | "Uses completed courses and selected topics to suggest next courses." |
| **Factors related to outcome** | Users as needed, Support | "This suggestion relates to topics you chose"—only say when data truly supports it. |
| **Limits and uncertainty** | Affected users, Product | "This is a suggestion and may not fully reflect your needs or preferences." |
| **Model and data evaluation** | Data/AI, Security, Privacy | Test methods, data distributions, errors, bias, versions. |
| **Specific decision evidence** | Authorized staff within scope | Timestamps, case input data, versions, and audit trails. |

### Explaining Predictions Is Not Confirming Causality

A model may show "days without login" correlates with dropout risk scores. That **does not prove** missing logins directly cause a learner to quit. Distinguish **correlation**, **model importance**, **rule-based reasons**, and **causal conclusions**, or recipients will misread system capabilities.

### Decisions with Significant Effects

If automated outputs seriously affect rights, opportunities, or personal evaluations, review **legal conditions for automated decisions**, meaningful explainability, safeguards, review channels, and feedback mechanisms. Never assume an ordinary course suggestion and a rejection from training/employment share the same consequences or obligations.

## 13. End-to-End Scenario: One Result, Multiple Explanations

**Hypothetical context:** Enterprise A's training team uses LearnHub to assign a Data Protection course. The system automatically sends study reminders when a deadline nears and the final section is unrecorded. Some learners experience delayed progress syncing.

### Explanation for the Learner

> You received a reminder because this course's deadline is approaching and the system has not yet recorded completion of the final assignment. You can open Progress to check. If you already submitted it, let support know; progress may take time to sync. This message is not an evaluation of your work performance.

**Why is this good?** States the event, verifiable reason, limitation, and action steps. Omits other learners' names and unnecessary internal data.

### Explanation for the Enterprise Admin

> Study reminder reports are generated for learners in Enterprise A's assigned training program. The rule checks completion status and course deadlines; figures may update after submission events sync. Reports exclude personal courses outside the program and should not be treated as productivity evaluations.

**Why is this good?** Clarifies tenant scope, rule nature, sync lag risks, and interpretive boundaries. Leaks no out-of-scope data.

### Explanation for Support

> Check course ID, final assignment ID, submission timestamp, and sync status via role-restricted workflow. If a submission event exists while status hasn't updated, escalate the ticket to Learning Backend. Do not ask learners for passwords or full device logs.

**Why is this good?** Specifies workflow and fields to check, avoiding blaming the learner prematurely.

### Explanation for Engineering/SRE

> Reminder rule: before configured deadline, check completion status in Learning DB. Sync latency risks exist between Submission Service and Progress Projection. Reconcile correlation IDs, event timestamps, consumer states, and rule versions, without logging full assignment submissions.

**Why is this good?** Points to investigation targets, conditions, and data limits. System names are scenario examples.

### Explanation for Privacy/Audit

> Reminder generation uses completion status and course deadlines within assigned program scope to assist training completion. Verify processing basis, notices, B2B access permissions, log retention schedules, and discrepancy handling. Rules, versions, and remediation outcomes must trace through access-controlled evidence.

**Why is this good?** Connects purpose, data, sharing, rights, and accountability without confusing audit docs with learner messages.

### Summary Matrix

| Recipient | Must Answer First | Do Not Provide by Default |
|---|---|---|
| Learner | Why did I get this, could it be wrong, what do I do? | Full schemas, others' logs. |
| B2B Admin | Who does this report count, what are its limits? | Personal data outside the program or permissions. |
| Support | What to check and who to escalate to? | Full databases or secret keys. |
| Engineering | Which rule/event produced the result, where is the bug? | Identifiers unnecessary for debugging. |
| Privacy/Audit | Purpose, basis, transparency, limits, evidence? | Raw data exceeding investigation scope or authority. |

## 14. Protecting Privacy Within Explanations Themselves

An explanation can **cause a privacy incident itself** if it accidentally exposes third-party data or security details.

### Checkpoints

- **Verify recipients:** avoid sending learning progress, scores, or transaction details to unverified email addresses.
- **Scope by tenant, purpose, and permissions:** never embed other learners' names in reports just because someone asks "why is the average score low?"
- **Do not expose secrets:** strip passwords, tokens, API keys, and details enabling security bypass.
- **Avoid copying excess personal data:** an explanation message does not need an entire profile or log dump attached.
- **Check small-group inference:** a dashboard for a cohort of one can reveal personal info even without names.
- **Do not use security to refuse everything:** separate mandatory disclosable facts from restrictable details and find compliant delivery methods.

### Boundary Example

When a learner asks "Why wasn't my class opened?", do not reply "Because learners X, Y, and Z had low scores and haven't paid." An answer can state **class-opening criteria and verified general status** without exposing others' private situations. If individuals hold statutory rights to specific information about themselves, handle that request properly rather than giving only generic replies.

## 15. Explaining Rights, Retention, and Request Statuses

"Right-sized" means recipients understand **actual rights/choices** and **remaining pending work**. Some notices must never be compressed into falsehoods.

| Situation | Problematic Statement | More Accurate Phrasing |
|---|---|---|
| **Marketing consent withdrawal** | "We deleted all your data." | "Recorded your opt-out from newsletters; we are syncing the request across related systems. Data for other purposes is handled under separate bases and schedules." |
| **Account closure** | "All data vanished immediately." | "Account deactivated; data categories eligible for deletion follow our deletion workflow, while certain records may be retained under valid obligations." |
| **Progress correction** | "Scores updated everywhere." | "Score in Learning DB updated; we are verifying report synchronization across downstream systems." |
| **Access request** | "Here is all your data" when exporting only account profile | "Here is account data within the defined request scope; if other data groups need searching, we will process per workflow." |
| **Request denied due to exception** | "Company policy prohibits it." | "Request evaluated under conditions/exceptions applicable to this data category; we provide rationale and appeal paths within permitted and required bounds." |

Any retention exception requires **basis, scope, duration or termination criteria, and a review owner**. Never invoke "for compliance" as a blank check to retain all data forever.

### Communicating Status Across Multiple Systems

When multiple replicas exist, distinguish:

- **Request received** — workflow just started.
- **Verifying/assessing** — scope or exceptions not yet concluded.
- **In progress** — tasks created, though some systems/recipients have not yet confirmed.
- **Completed within defined scope** — backed by reconciliation evidence.
- **Partially completed / pending** — transparently state what remains and next steps, per applicable requirements.

Never report "completed" simply because an API returned a success code while a vendor task remains queued.

## 16. Process to Design Audience-Specific Explanations

### Step 1 — Identify the Specific Activity and Event

Is it a study-reminder rule, an AI output, a sharing activity, or a deletion request? Without pinning down **what actually happened**, content collapses into unverifiable generalities.

### Step 2 — Identify Recipients, Needs, and Permissions

Is this person a data subject, verified representative, B2B admin, Support agent, or auditor? Do they need information to **decide, exercise rights, troubleshoot, or verify accountability**? How far are they authorized to see?

### Step 3 — Assemble the Fact Core

Establish purpose, data types, sources, systems/recipients, outcome rules, timestamps, retention scope, and rights. Tag which facts are **verified**, **unknown**, **disputed**, or **merely inferred**.

### Step 4 — Write a Short Version in the Recipient's Language

Prefer active voice, concrete examples, and explained terms. Do not open with a lengthy AI primer if a learner asks why their account was locked.

### Step 5 — Build Detail Layers and Action Paths

Link full notices, case reasons, data-fix channels, or rights workflows where justified. Internally, link to role-restricted model cards, data contracts, audit logs, or runbooks.

### Step 6 — Check Accuracy, Completeness, and Disclosure Risk

Cross-check against source data and real records; verify the explanation does not invent causality, omit mandatory disclosures, or leak other people's records.

### Step 7 — Maintain Versions and Review After Changes

When adding data fields, changing purposes, tuning algorithms, adding recipients, or altering retention rules, review whether **every explanation layer** has gone stale.

~~~mermaid
flowchart LR
    A["Specific activity/outcome"] --> B["Recipients, goals, and permissions"]
    B --> C["Verifiable fact core"]
    C --> D["Short, plain-language explanation"]
    C --> E["Detail layer and role-restricted evidence"]
    D --> F["Check comprehension, accuracy, completeness, safety"]
    E --> F
    F --> G{"Passed?"}
    G -->|"Not yet"| C
    G -->|"Passed"| H["Publish/respond and manage versions"]
    H -->|"Activity changes"| A
~~~

## 17. Internal Structure Template and YAML Example

To ensure explanation layers share one source of truth, maintain an **explanation specification** per activity or outcome type. The sample below is illustrative and does not replace legal review or real content approval.

~~~yaml
explanation_spec_id: EXPL-REMINDER-01
version: draft_1
service_name: SECURITY_DATA_PROTECTION_PRIVACY
activity: course_deadline_reminder
status: DRAFT_NOT_FOR_PUBLICATION
purpose:
  code: TRAINING_REMINDER
  description: remind_learner_of_assigned_course_deadline
data_categories:
  - course_assignment
  - due_date
  - completion_status
data_sources:
  - authorized_training_program
  - learning_progress_service
result_type: reminder_not_personnel_assessment
claim_limits:
  - sync_delay_possible
  - not_proof_of_learner_intent
audiences:
  learner:
    primary_question: why_am_i_receiving_this
    detail_level: plain_language_with_next_steps
  b2b_admin:
    primary_question: who_is_in_report_scope
    detail_level: program_scope_and_metric_definition
  support:
    primary_question: where_to_check_sync_error
    detail_level: approved_ticket_runbook
  engineering:
    primary_question: which_rule_and_events_fired
    detail_level: versioned_trace_and_data_contract
  privacy:
    primary_question: is_processing_justified_and_transparent
    detail_level: purpose_basis_rights_retention_review
access_policy_ref: APPROVED_SCOPE_BASED_ACCESS
privacy_notice_ref: REVIEW_REQUIRED
retention_ref: REVIEW_REQUIRED
rights_workflow_ref: PRIVACY_REQUESTS
decision_owner: training_product_team
review_triggers:
  - new_data_field
  - new_recipient
  - algorithm_change
  - new_purpose
  - retention_change
~~~

Values `DRAFT_NOT_FOR_PUBLICATION` and `REVIEW_REQUIRED` indicate verification must be completed. Never publish unverified explanations or describe non-existent features as active. **Note:** `explanation_spec_id` is a governance reference; personal data attached to live execution events must still enforce access control and retention limits.

### Data Contract for an Explanation Message

A learner-facing message might receive:

~~~json
{
  "explanation_type": "course_reminder",
  "message_version": "v2",
  "course_ref": "PRIV-101",
  "rule_ref": "deadline_rule_v3",
  "status": "REMINDER_ISSUED",
  "reason_codes": [
    "DEADLINE_APPROACHING",
    "COMPLETION_NOT_RECORDED"
  ],
  "action_codes": [
    "OPEN_PROGRESS",
    "CONTACT_SUPPORT"
  ]
}
~~~

This is synthetic data. Real systems must **authenticate the right recipient** and use an approved content layer to translate reason codes into plain sentences. Never inject other individuals' personal data into payloads, avoiding turning explanation messages into full learning-profile copies.

## 18. Measuring Explanation Quality: Beyond Clicking "Got It"

Surveys or acknowledgment buttons can boost clicks without improving actual comprehension. Combine content testing with live system behavior checks.

| Metric / Check | How to Perform | Warning |
|---|---|---|
| **Recipient can rephrase** | Ask testers: "What data did the system use? What does the outcome mean? What do you do if wrong?" | Repeating buzzwords like "AI optimization" means they did not understand. |
| **Essential info findability** | Measure ability to find purposes, recipients, retention, and rights channels in content. | Information that exists yet stays buried still lacks real transparency. |
| **Accuracy** | Compare explanations against APIs/events, data flows, and rule versions. | Text must never contradict live operations. |
| **Access controls** | Test B2B cross-tenant isolation, third-party data, Support access, and unverified accounts. | A great answer that leaks data to the wrong person is a failure. |
| **Actionability** | Test correction paths, consent withdrawal, support, appeals, or rights requests under applicable conditions. | A "Request review" button with nobody processing it is performative. |
| **Model limits** | Check whether text asserts unproven causality or false certainty. | Presenting predictions as personal facts. |
| **Version consistency** | Compare UI, notices, help center, FAQs, runbooks, model cards, retention. | One channel says deleted while another says kept indefinitely. |
| **Accessibility** | Test mobile devices, screen readers, language, and user literacy levels. | Writing clearly only for people who know technical jargon. |

### A Simple Litmus Test

Select three test participants: a non-technical learner, a new Support agent, and an engineer responsible for the flow. Give them **the same reminder scenario** and their corresponding explanation layers. Ask them:

1. What actually happened?
2. Which data is involved and who can receive the outcome?
3. What is certain, and what might be wrong or unverified?
4. If wrong data is spotted, what must they do?
5. Is any critical information **needed for their role missing**?

Analyze answers to refine structure rather than merely asking "Is this easy to read?" Legal requirements still require separate review by qualified specialists.

## 19. Common Mistakes

1. **"Right-sized means as short as possible."** Risks omitting purposes, data, recipients, rights, or mandatory disclosures.
2. **One text for every audience.** Users fail to understand technical jargon; engineers lack verifiable evidence.
3. **Creating conflicting versions.** Screens say progress only, while AI docs reveal tickets and transaction data are used.
4. **Using "AI decided" as an explanation.** Omits data, output type, limits, and feedback paths.
5. **Fabricating case reasons.** Generating "because you like topic X" when the model lacks proof of that preference.
6. **Turning predictions into facts.** Calling dropout risk scores proof a learner lacks willpower.
7. **Using security to deny all info.** Failing to separate sensitive details from personal info individuals are entitled to know.
8. **Disclosing too much data.** Attaching others' names, scores, or logs to an unauthorized admin.
9. **Equating B2B roles with full visibility.** Crossing program or tenant boundaries.
10. **Promises without execution paths.** Saying "You can correct it" with no intake workflow or replica updates.
11. **Omitting pending status.** Claiming deletion completed when only one system executed it.
12. **Keeping only technical specs.** Providing no plain-language explanation for affected individuals.
13. **Forgetting accessibility.** Using English jargon, long sentences, or content unreadable by assistive tools.
14. **Failing to revisit when algorithms change.** Old explanations become false with new features or recipients.
15. **Using blanket consent instead of transparency.** Clicking agree does not mean individuals understood all processing or waive explanation duties.

## 20. Practical Exercises with Solutions

### Question 1 — Overly Technical Explanation

**Scenario:** A learner asks why a new course was suggested. The system replies "The learning-to-rank model uses 768-dimensional embeddings with CTR features and latent factors."

**Hint:** This reply fails to explain **purpose, data categories, recommendation meaning, or actions** in learner language. Describe actual data and signals used, recommendation limits, and relevant choices; keep embeddings inside role-restricted technical documentation.

### Question 2 — Overly Vague Explanation

**Scenario:** A user asks why their email was sent to a vendor; Support replies "To improve the experience."

**Hint:** Identify the specific purpose—e.g., sending course notifications under instruction—which data was transferred, recipient role, retention periods/criteria, and applicable rights. Never invent grounds or claim unverified purposes.

### Question 3 — Out-of-Scope B2B Reporting

**Scenario:** A corporate admin asks to view all courses an employee purchased personally outside the program to explain a low completion rate.

**Hint:** Do not infer such rights from admin status. Check purpose, law, corporate relationship, and permissions within program scope; explain completion rates using permitted data without exposing out-of-scope personal courses.

### Question 4 — Uncertain Model Reasoning

**Scenario:** The system predicts learner dropout risk at 0.72. Product wants to write "You will definitely drop out because you rarely log in."

**Hint:** Inappropriate: 0.72 is a contextual model output, proving neither causation nor certainty. Describe it as an error-prone estimate, cite verified signals, and explain how learners can respond. If used for high-impact decisions, assess added obligations.

### Question 5 — Deleted "Everywhere"?

**Scenario:** Account data was deleted from the primary database, though the BI warehouse and vendors have not confirmed yet. CS plans to say "All your data has been permanently deleted."

**Hint:** Do not say that. State outcomes **within verified scope**, pending locations, valid retention exceptions, and next steps; track reconciliation so final updates reflect reality.

### Question 6 — Children or Represented Individuals

**Scenario:** A system serves only a complex English notice to all learners, including children where law mandates special protections.

**Hint:** Review applicable laws, age-appropriate comprehension, language formats, authorized representatives, and suitable explanation channels. Never assume guardians get unrestricted access to all data without verifying representative authority.

## 21. Checklist for Building Right-Sized Explanations

- [ ] **Specific activity/outcome**, data, and rules that genuinely produced the result are identified?
- [ ] Recipients are classified by **role, right to know, impact exposure, and action needs**?
- [ ] A **consistent core of facts** aligns UI, privacy notices, help centers, technical docs, and audit records?
- [ ] User-facing versions answer **what happened, why, which main data, who receives it, and what to do next** within needed scope?
- [ ] Legally mandatory disclosures are **not omitted** simply to keep text brief?
- [ ] **Uncertainty and limits** are explained when outcomes derive from predictions or inferences?
- [ ] No statements **claim causality or certainty** unsupported by rules/models?
- [ ] Detail layers and evidence exist for **Support, Engineering, Privacy, Security, and audits** by role?
- [ ] **Cross-tenant boundaries, third-party data, sensitive data, representative rights, and system security** are checked before publishing?
- [ ] Linked to **purpose, processing basis, minimization, recipients, retention/deletion, and individual rights**?
- [ ] Request statuses are accurately phrased, distinguishing **received, in progress, partially complete, and verified**?
- [ ] Real **action channels** exist for fixing info, getting help, withdrawing consent, or exercising rights under applicable conditions?
- [ ] **Comprehension, accessibility, API/event accuracy, and cross-version consistency** have been tested?
- [ ] **Owner, versions, and review triggers** exist when purposes, data, algorithms, recipients, or retention change?
- [ ] **Risks and PIA/DPIA needs** have been reviewed for inference processing or high-impact decisions where appropriate?

**Takeaway:** **Right-sized explanation does not mean minimal explanation**; it means **accurate and sufficient explanation so recipients understand, act, and verify within their authorized scope**. The same processing activity may require a simple reply for learners, report context for B2B clients, runbooks for Support, technical details for Engineering, and accountability evidence for Privacy/audits. When every layer rests on the same facts, enforces access bounds, and stays maintained across the data lifecycle, transparency becomes an operational part of **Privacy by Design** rather than a UI promise.
