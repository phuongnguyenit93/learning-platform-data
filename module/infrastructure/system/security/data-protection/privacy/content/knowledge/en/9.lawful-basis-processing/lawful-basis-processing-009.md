# Documenting Lawful Basis Alongside Purpose

A learning platform may process the same email address to create an account, send course notifications, reply to support requests, or promote new products. **Identical data does not mean processing activities share the same purpose or the same lawful basis.** If an organization only writes one line—"have email, consented"—it will struggle to explain why each activity occurs, which data is needed, how learners were informed, and what must change when purposes expand.

This lesson belongs to the **Lawful Basis for Processing** chapter of the **SECURITY_DATA_PROTECTION_PRIVACY** module. The focus is how to **document lawful basis alongside purpose** in a record that can be audited, updated, and used in product design. This connects to privacy protection across the entire data lifecycle: purpose specification, data minimization, transparent notices, exercising data subject rights, *Privacy by Design*, sharing, retention, deletion, and impact assessment.

> **Scope note:** Lawful bases, usage conditions, exceptions, and evidentiary duties vary across legal systems, data types, data subjects, activities, and organizational roles. This lesson teaches **governance and documentation methodology**; legal examples are illustrative only and do not substitute for verifying currently effective regulations applying to a real system.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **processing purpose** from **lawful basis**, understanding why both must be documented for each activity.
2. Identify mandatory contextual details: data subjects, data types, organizational roles, sources, recipients, and related legal conditions.
3. Build a **record of processing activities** linking purpose, basis, selection rationale, and evidence.
4. Avoid using "has consent" as a blanket label for all processing; understand consent management duties when that basis is used.
5. Identify reassessment triggers when adding data fields, new purposes, new recipients, or changing rights and retention periods.
6. Apply documentation practices to a learning platform scenario processing the same learner data for multiple purposes.

## 2. Two Questions That Cannot Replace Each Other

### 2.1. Purpose: "What Is the Data Processed For?"

**Processing purpose** describes the concrete outcome an organization aims to achieve from processing personal data.

Relatively specific examples:

- Authenticating an account to allow learners access to enrolled courses.
- Saving current learning position so learners can resume an interrupted lesson.
- Sending confirmation notifications when a course is completed.
- Resolving technical support tickets created by learners.
- Detecting anomalous login behavior to protect accounts.

Phrases like "enhance experience," "grow the business," or "optimize data" are usually too broad to assess necessity per field or bound usage. A sufficiently clear purpose answers: **what is the output, for whom, from which data types, and in what context?**

### 2.2. Lawful Basis: "On What Ground Is It Carried Out?"

**Lawful basis** is the ground permitted or recognized by applicable law for a specific processing activity, subject to conditions that must be met. A basis is not established merely because an activity is useful, because the system already collected the data, or because staff have permission to read it.

For example, a system may be permitted to process certain info to deliver a user-requested service under a suitable basis in a legal framework, yet out-of-scope marketing must be **evaluated separately**. Never infer "they have an account, so all marketing activities are allowed."

### 2.3. Distinction Table

| Element | Processing Purpose | Lawful Basis |
| --- | --- | --- |
| Question | Why and to achieve what outcome? | On what ground, under which conditions? |
| Example description | "Store completion status so learners can view certificates." | "Identified basis, with conditions analyzed under applicable law." |
| Assessment inputs | Business need, scope, minimal data, impact. | Regulations, roles, data types, context, individual choices, and basis conditions. |
| Evidence | Requirements docs, data flows, feature specs. | Legal input, assessment outcomes, notice/consent records where applicable. |
| When to revisit | Changing output, usage, recipients, granularity, or subjects. | When purpose/context/basis or applicable conditions change. |

**Principle:** Recording only "purpose: learning management" without a basis is insufficient. Recording only "basis: consent" without specifying **for which activity** is equally insufficient.

## 3. There Is No Single Universal Legal Basis for Every System

### 3.1. Commonly Referenced Groups of Bases

Certain legal frameworks, such as the **European Union's GDPR**, prescribe categories of bases for processing personal data, including consent, necessity for contract performance, compliance with a legal obligation, protecting vital interests, performing a task in the public interest or official authority, and legitimate interests when relevant conditions are satisfied.

This list **is not an automatic list applying in Vietnam or every country**. A system subject to multiple legal frameworks may require different analyses for the same data flow. Dedicated rules exist for sensitive data, children, employment data, specific services, data transfers, or particular processing operations.

To learn how to document, distinguish **types of scenarios commonly needing verification**:

| Scenario | Analytical Questions, Not Default Conclusions |
| --- | --- |
| Individual opts in for a purpose | Is consent an appropriate basis? How do voluntariness, specificity, informedness, and withdrawal apply? |
| Providing service per request/contract | Is the specific data genuinely necessary to deliver that service component or obligation? |
| Fulfilling statutory obligations | Which rule imposes the duty, who is obligated, which data types must be kept? |
| Protecting life / vital interests | Which circumstances satisfy the strict conditions of this basis under applicable law? |
| Performing a public task | Does the organization hold the exact role and legal authority? |
| Protecting legitimate interests | Does the legal framework permit it? Were necessity, stakeholder interests, and individual rights assessed? |

**Do not choose a basis by product convenience.** The basis must fit the activity and factual conditions; if unclear, mark status **undetermined**, route to specialist contacts, and withhold launching the activity needing that basis.

### 3.2. Consent Is Not Always Right

An app should not build checkboxes for every operation just to "have consent." In some contexts, processing genuinely necessary to deliver a service or fulfill an obligation may have another basis under applicable law. If an organization relies on consent, it must also satisfy that basis's requirements, including clarifying scope and handling withdrawal when mandated by law.

Conversely, one cannot invoke another basis merely to bypass an individual's refusal or consent withdrawal. When assessing a basis change, verify **substantive validity**, notice duties, expectations, and rights of the data subject—never edit a database label to legitimize processing that already happened.

### 3.3. Highly Sensitive Data May Carry Additional Conditions

A general personal data processing basis may not satisfy every condition for health data, biometrics, or categories receiving heightened protection under applicable law. Similarly, data of children, dependents, employment relationships, or third-party data may require dedicated analysis.

Accordingly, basis records should include an **"additional conditions / exceptions to examine"** field and links to evidence, rather than a single tag implying "all obligations done."

## 4. Unit of Documentation: Each Processing Activity Paired with Purpose

A learner account may involve multiple processing purposes:

| Processing Activity | Specific Purpose | Why Keep a Separate Record? |
| --- | --- | --- |
| Account creation / login | Grant service access and authenticate users. | Processing nature differs from marketing. |
| Saving progress | Resume unfinished lessons and track status. | Fields and retention may differ from account profile. |
| Sending system alerts | Transaction or course status updates. | Must separate essential notices from promotional content. |
| Lesson recommendations | Personalize content suggestions. | May create behavioral profiles or new inferred data. |
| Sending marketing newsletters | Introduce new courses or other programs. | Purpose, choice mechanism, and recipients may differ. |
| Monitoring anomalous logins | Detect account risks. | May require dedicated technical signals, permissions, and retention. |
| Management reporting | Summarize training effectiveness appropriately. | Recipients and employee impact can shift easily. |

One need not create a record for **every SQL query** or **every endpoint** if they jointly serve one activity with uniform purpose, context, and conditions. Yet never merge distinct purposes under a generic label to avoid assessment.

### 4.1. Clarifying Many-to-Many Relationships

- **One data field** such as email may serve multiple purposes.
- **One purpose** may require multiple activities and multiple fields.
- **One activity** may have to satisfy multiple distinct obligations.
- **One system** may face multiple legal frameworks or roles depending on subjects and context.

Therefore, create stable **processing activity IDs** and **purpose IDs**, then attach bases reviewed per applicable context. Models must not force all fields of an account under the same processing basis.

## 5. Fields Needed in a Register

A *purpose & lawful-basis register* is a table or record structure enabling accountable persons to trace the rationale, decisions, and evidence of processing activities.

### 5.1. Recommended Minimum Structure

| Group | Suggested Fields | Meaning |
| --- | --- | --- |
| Identification | `activity_id`, `purpose_id`, version | Maintains stable references across integrations and changes. |
| Owners | Business team, approver, privacy contact | Who defines the purpose and who owns the decision. |
| Purpose | Description, outputs, out-of-scope limits | Allows comparing new requests against reviewed scope. |
| Subjects | Data subject group, direct/indirect source | Knows who is affected, including non-account holders. |
| Data | Data types, necessity, sensitivity level | Foundation for minimization and identifying extra conditions. |
| Legal scope | Country/framework, actual party roles | Avoids applying one basis label everywhere. |
| Lawful basis | Basis type, cited provision, selection rationale | Explains the basis per specific activity. |
| Conditions | Specific conditions, extra assessments | E.g., consent conditions or specific constraints. |
| Evidence | Record ID, link to decision, effective date | Proves contents were actually reviewed. |
| Transparency | Applicable notice and version | Reconciles what the org actually does vs. what it disclosed. |
| Subject rights | Rights and response methods suited to activity | Supports intake and valid requests. |
| Recipients | Internal teams, partners, subprocessors | Tracks sharing and coordination duties. |
| Lifecycle | Retention rules, deletion/anonymization, exceptions | Prevents unbounded storage or missed copies. |
| Risk | Screening outcomes, impact assessment where needed | Links mitigations to the activity. |
| Changes | Review date, reassessment triggers, history | Stops reusing old decisions for new purposes. |

**Do not store copies of real personal data inside the register** to prove assessment. Typically only data categories, sources, record IDs, and references to controlled evidence stores are needed.

### 5.2. Illustrative YAML Template

~~~yaml
activity_id: learning-progress-v1
purpose_id: resume-learning
purpose_description: >-
  Save current learning position so learners resume where they stopped.
processing_role: to_be_determined_for_actual_service
jurisdiction_scope: confirm_applicable_requirements
data_subjects:
  - enrolled_learners
data_categories:
  - account_reference
  - lesson_id
  - progress_state
necessity_rationale:
  account_reference: link_progress_to_authenticated_learner
  lesson_id: identify_lesson
  progress_state: restore_position
lawful_basis:
  status: pending_contextual_legal_review
  candidate: not_assigned
  legal_reference: to_be_verified
  justification: to_be_documented
  conditions: []
  evidence_ref: null
transparency:
  notice_ref: pending
  notice_version: pending
recipients:
  - authorized_learning_platform_services
retention:
  rule_ref: to_be_defined
  deletion_path_ref: pending
rights_handling:
  procedure_ref: pending
privacy_risk:
  screening_ref: pending
owner: learning_product_owner
review:
  status: draft_not_approved
  triggers:
    - new_business_purpose
    - new_data_category
    - new_recipient
    - changed_retention
    - new_inference_or_automated_decision
~~~

The template above is **not yet a valid record for deployment** because legal and process fields remain *pending*. That is intentional: never invent a basis or cite legal clauses without knowing the service, subjects, roles, and applicable legal framework.

### 5.3. JSON Template for Governance Systems

~~~json
{
  "activity_id": "course-announcement-v2",
  "purpose_id": "notify-course-completion",
  "purpose_description": "Send course completion notifications to learner accounts",
  "data_fields": ["account_reference", "delivery_address", "course_label"],
  "basis": {
    "status": "requires_review",
    "code": null,
    "legal_reference": null,
    "reason": null,
    "evidence_id": null
  },
  "notice": {
    "version": null,
    "reference": null
  },
  "retention_rule_id": null,
  "owner": "learning_product",
  "change_reason": "new_transactional_notification_flow"
}
~~~

In a real system, add *effective date*, approver, approved status, and role-based access controls. Never let `requires_review` run an activity as if sufficient basis existed.

## 6. Documenting Rationale, Not Just Labels

A `lawful_basis: consent` field fails to explain what consent covers, when it was given, how, and whether applicable conditions were met. Similarly, `lawful_basis: contract` does not prove **all data the organization wants to process is necessary** to deliver the service.

### 6.1. Five Elements Needed in Justification

1. **Activity and purpose:** specify which data creates which concrete outcome.
2. **Context and roles:** data subjects, relationship to organization, collection source, and party roles.
3. **Candidate basis and conditions:** which legal framework applies, which basis fits, and which criteria must be met.
4. **Necessity and boundaries:** why each data group is needed for the purpose; which lower-data option exists.
5. **Evidence and decision:** legal memos, notices, assessments, approvers, timestamps, and re-review conditions.

### 6.2. Weak vs. Better Explanations

**Weak:**

> Basis: user agreed to terms. Purpose: provide and improve service.

**Better structurally (not yet a legal conclusion):**

> Activity: save learning progress of logged-in accounts. Purpose: help learners resume where they paused. Planned data: account ID, lesson ID, and state. Lawful basis: requires evaluation under applicable legal framework; selection record must explain why the activity meets basis conditions. Marketing or employee evaluation sits outside this description's scope.

The second structure lets reviewers pinpoint concrete legal questions, spot excess data, and block out-of-scope reuse.

## 7. When Using Consent: What Must Be Recorded?

If an activity relies on **consent**, do not merely store a boolean `consent=true` at the account level and apply it across all purposes.

Depending on applicable law, consent records may need to capture:

- **Subject and scope:** who made the choice, for which purpose, which data or processing types.
- **Information provided:** notice content and terms version at the time of choice.
- **Affirmative action:** user gesture and conditions establishing genuine intent.
- **Timestamp and source:** date, channel, and system capturing the choice.
- **Voluntariness / choice availability:** whether context created pressure, bundled purposes, or misled users.
- **Withdrawal or change:** intake method, effective time, and systems required to halt processing where applicable.
- **Special conditions:** age groups, valid representation, or extra statutory conditions.

### 7.1. Example Purpose-Based Choice Model

~~~json
{
  "subject_reference": "DEMO-LEARNER-001",
  "purpose_id": "optional-course-marketing",
  "notice_version": "marketing-notice-v3",
  "choice": "opt_in",
  "recorded_at": "2026-11-30T09:00:00+07:00",
  "source": "account-preferences",
  "withdrawn_at": null
}
~~~

This is only a **mock record for learning structure**. The `choice` field or timestamp alone does not prove consent conditions were satisfied. If the user withdraws per applicable workflows, update status, halt corresponding flows, and coordinate recipients where needed.

### 7.2. Two Particularly Dangerous Mistakes

**Bundling multiple purposes:** an option reading "I agree to receive updates, behavioral analytics, and partner sharing" may fail specificity/voluntariness requirements in context. Assess separating distinct purposes.

**Silently switching basis after withdrawal:** when users stop wanting marketing, an organization should not switch the label to "legitimate interests" to continue the exact same activity without proper analysis and conditions. A basis must be determined from factual content and context—not to nullify individual choice.

## 8. When Not Relying on Consent: Evidence Is Still Required

Processing records must state the **identified basis**, rationale for meeting conditions, and supporting sources suited to the concrete case.

| Scenario to Verify | Example Evidence or Question |
| --- | --- |
| Contract / service performance | Which contract or service spec? Why is the field necessary to perform that obligation? |
| Legal obligation | Which exact rule mandates processing? Who is the obligated party? Scope and duration? |
| Protecting vital interests | Which emergency event and special conditions make this basis applicable? |
| Performing public task | Which rule vests the task or authority? Does the agency/org hold the right role? |
| Legitimate interests where permitted | Which specific interest, is processing necessary, how is impact on individuals weighed? |
| Other regulatory basis / exception | What are the clause, applicability scope, and supplemental safeguards? |

A "legal obligation" label without naming the obligation is insufficient for audit. A "legitimate interests" label where applicable law does not recognize it or conditions fail cannot grant processing authority either.

**Do not infer from an existing database.** "That table already exists" is a technical fact, not a legal basis.

## 9. Linking Purpose, Basis, and Data Flows

Recording bases in a governance table while leaving live pipelines unconstrained creates a gap between policy and operations.

~~~mermaid
flowchart TD
    A["Feature request or processing activity"] --> B["Define specific purpose"]
    B --> C["Identify subjects, sources, and minimum data"]
    C --> D["Assess basis under applicable legal framework"]
    D --> E{"Required conditions met?"}
    E -- "No / unclear" --> F["Adjust or hold deployment; route for review"]
    E -- "Yes" --> G["Record purpose + basis + evidence + approver"]
    G --> H["Cross-check notice, rights, recipients, and retention"]
    H --> I["Enforce across APIs, pipelines, and access control"]
    I --> J["Monitor actual purposes and changes"]
    J --> K{"Data, purpose, recipients, or retention changed?"}
    K -- "Yes" --> B
    K -- "No" --> J
~~~

The diagram depicts the governance cycle. Specific legal steps and approval authorities must follow real regulations and policies. **A purpose "approved" on paper does not replace checking live requests, logs, stores, and integrations.**

### 9.1. Linking to the Data Inventory

Information can be organized into three parts:

- **Purpose registry:** catalog of purposes, owners, scopes, and assessed bases.
- **Data inventory / map:** tables, fields, logs, files, transfer flows, recipients, and retention periods.
- **Evidence references:** notices, assessment docs, approval records, choice logs, and impact assessments.

These parts can reside in one tool or multiple systems, provided **stable reference IDs** and maintenance owners exist. Avoid duplicating sensitive values inside governance records when references suffice.

### 9.2. Linking to Applications and APIs

For instance, a progress update endpoint accepts only needed fields; middleware identifies the account from an authenticated session; authorization rules verify which progress the user may modify. The data map links the endpoint to activity `learning-progress-v1`. If Product wants to stream granular events to an analytics tool, that change requires cross-checking purpose and basis **before opening the stream**.

Purpose IDs aid design checks, yet **are not automatic protections**: real permissions, pipeline configs, and outbound payloads must be verified.

## 10. Purpose Changes: Do Not Edit Labels to Legitimize Reuse

A product evolves often: adding reports, AI, partner integrations, or export features. When purpose, scope, or conditions change substantially, create a fresh assessment or new version rather than rewriting history to make the new activity appear covered by the original basis.

### 10.1. Triggers for Reassessment

| Event | Questions to Check |
| --- | --- |
| Adding recommendation feature | Is this a new processing purpose? Is new inferred data generated? |
| Using security logs for marketing analytics | How do original and new purposes relate? Is a further-use basis appropriate? |
| Sending data to an AI provider | Who is the recipient; do they have own purposes or train models? |
| Building management reports | Have recipients, granularity, or employee impacts changed? |
| Extending retention from support window to indefinite | What are the new purpose and conditions for keeping data? |
| Collecting sensitive or children's data | Are there extra conditions and dedicated obligations? |
| Expanding activity to new country/audience | Do legal frameworks, rights, and transfer limits change? |
| Changing consent intake / withdrawal flows | Are proof logs, processing pipelines, and subject rights updated? |

### 10.2. Before-and-After Comparison Form

~~~text
Current activity ID:
Current purpose:
Recorded lawful basis and conditions:
Current data, subjects, and recipients:

Proposed change:
New or expanded purpose:
New fields and resulting inferred data:
New recipients, processing locations, and retention:
Impact on individuals:
Lower-data alternatives:
Bases/conditions requiring reassessment:
Notices and rights to review:
Impact assessment screening outcome:
Accountable owner and approver:
Outcome: redesign / hold / conditionally permitted
Next review date:
~~~

Completing the form **does not create a valid basis on its own**. Records must drive substantive decisions, clear boundaries, and post-deployment verification.

## 11. Transparency and Data Subject Rights Based on Purpose Records

When an organization knows each purpose, it can explain things more clearly to data subjects:

- Which info is used, for what task, and under which appropriate basis/conditions.
- Who processes it, which recipients participate, and how long or by what criteria it is retained.
- Which choices apply, how to contact, and under which circumstances rights are exercised.
- If purposes change, what requires disclosure or extra review.

**Never treat one long, generic notice as sufficient proof for all activities.** Records must map purposes documented in the product to actual disclosures individuals receive.

### 11.1. Consent Withdrawal Requests

When an activity genuinely relies on consent and the data subject withdraws per applicable rules, the organization must identify **which flows rely on that basis**. Where a separate purpose and distinct valid basis exist, delineate cleanly so flows neither stop arbitrarily nor continue out of scope.

For example, stopping marketing newsletters does not automatically require deleting records necessary for a transaction or valid retention obligation. Conversely, marketing cannot continue merely because the email remains on the service account profile.

### 11.2. Access, Rectification, or Deletion Requests

A purpose register helps locate:

1. Which data categories exist and in which systems.
2. Which processing activities use that data and under which identified basis.
3. Which recipients received the data.
4. Which portions may require correction, deletion, restriction, or retention under applicable conditions/exceptions.
5. Who owns coordination and timely response.

Account for rights, exceptions, requester identity, and others' privacy. Never automatically return an entire file containing multiple people's data when one person requests access.

## 12. Recipients and Vendors: Recording Basis by Actual Role

An infrastructure provider may process data on instructions; another partner may independently determine processing purposes. **Actual roles** govern responsibilities, agreements, and applicable rules—not merely labels in a contract.

Before transferring data, ask:

1. Does sharing serve an already recorded purpose or a new purpose?
2. Which processing step does the recipient execute, and do they use data for their own purposes?
3. Have lawful basis and sharing conditions under applicable law been established?
4. Can less data or only aggregate reports checked for re-identification risk be sent?
5. Where does data go, who has access, and are there subprocessors?
6. How are subject rights requests, retention, deletion, and offboarding coordinated?

**A vendor contract does not make every data use lawful.** Reconcile purposes, bases, sharing conditions, and actual data flows.

## 13. Retention Periods Tied to Purpose and Basis

A basis record must not be separated from deciding **until when data is kept**. Two purposes using the same email may have different durations and expiry handling depending on needs and rules.

| Illustrative Purpose | Retention Question |
| --- | --- |
| Account authentication | Which info stays while service is active and after account closure? |
| Course completion | Is there an obligation or approved policy duration to retain completion proof? |
| Optional marketing notifications | When users change preferences, how are mailing lists and vendors updated? |
| Security and incident investigation | What duration is needed for detection/investigation and applicable obligations? |
| Aggregate learning reports | Is keeping individual-level records still needed after generating reports? |

Avoid setting one default retention day count across all situations. Record **rules, start events, exceptions, decision-makers, and deletion/anonymization methods**.

Deletion may need to cover databases, caches, logs, backups, analytics warehouses, export files, and vendors. Where valid retention obligations apply, record the rationale and restrict usage within permitted scope—neither deleting recklessly nor keeping indefinitely just in case data proves useful later.

## 14. Privacy Impact Assessment When Risk Rises

Documenting purpose and basis is an important prerequisite for conducting a *Privacy Impact Assessment* when needed, yet **does not replace an impact assessment**.

Screening signals include:

- Large-scale behavioral tracking or combining data across multiple contexts.
- Sensitive data, children, or vulnerable persons.
- Scoring, classification, or decisions significantly affecting individuals.
- Purpose shifts beyond data subjects' reasonable expectations.
- Broad sharing, moving data to new environments or recipients.
- Extending retention or increasing granularity enabling re-identification.
- Difficulty providing transparency, exercising rights, or halting processing.

Assessments should examine **necessity, proportionality, risks to individuals, mitigations, and residual risks**. Mandatory triggers, format, and approvers must follow applicable rules/policies.

## 15. Case Study: Documenting Lawful Basis for a Learning Platform

### 15.1. Context

An organization operates a course platform for employees and retail customers. Features include login, progress saving, completion notices, course newsletters, department reports, and anomalous access detection.

Product proposes storing one field on the users table:

~~~json
{
  "user_id": "DEMO-481",
  "agreed_to_terms": true,
  "processing_allowed": true
}
~~~

**Problem:** two booleans fail to state which purpose is active, which rights apply, which basis fits employment vs. consumer relationships, or whether a purpose was even disclosed.

### 15.2. Separating into Activities for Assessment

| Activity | Specific Purpose | Candidate Data | Basis / Condition Issues to Clarify |
| --- | --- | --- | --- |
| Login | Authenticate and grant access. | Account ID, needed auth credentials. | Service role, appropriate basis, protection and retention duties. |
| Resume learning | Save position or learning state. | Account ID, lesson ID, progress. | Link to provided service, necessity, notice. |
| Completion notification | Notify a learning transaction event. | Recipient address, course ID, status. | Distinguish operational notice from marketing; corresponding conditions. |
| New course newsletter | Send optional promotional content. | Recipient address, relevant choice. | Basis and choice management, refusal/withdrawal capability where applicable. |
| Department report | Assess training progress at needed level. | Group, completion rate; individual data may be unneeded. | Recipients, granularity, employment context, small-group risk. |
| Account security | Detect anomalous logins. | Timestamp, suitable technical signals. | Dedicated security purpose, necessity, log protection and duration. |

**Do not fill in a specific basis in the table** merely because an activity name sounds familiar. The basis must be determined after knowing the legal framework, subjects, roles, service terms, design, and actual processing.

### 15.3. Documenting Two Activities

**Activity A — Resuming Lessons**

- Purpose: learner returns to where they paused.
- Proposed data: account ID, lesson ID, position or state.
- Out of scope: scoring individual employee productivity without separate assessment.
- Basis: determined by accountable person with recorded rationale under applicable rules.
- Notice: describes progress saving and other required info.
- Retention: per approved rule for learning purposes.
- Change triggers for review: adding per-click tracking, AI recommendations, or new recipients.

**Activity B — Promotional Newsletter**

- Purpose: introduce new courses, distinct from completion confirmations.
- Candidate data: recipient address and preference; full learning history unneeded if content is non-personalized.
- Basis: separate review; if using consent, apply statutory proof and choice-management conditions.
- Workflow: user has a preference channel; mailing lists and vendors receive accurate statuses.
- Retention: tied to purpose and handling duties when preferences change.
- Out of scope: selling email lists or using for unassessed partner purposes.

### 15.4. Change Scenario: From Department Rates to Employee Rankings

HR currently receives **completion rates by department**. Later they request **individual employee rankings by login time and video watch duration**.

Re-examine the entire chain: purpose, data, affected persons, granularity, basis, transparency duties, employment impact, recipients, retention, and impact assessment where needed. Never treat the new activity as "still training purpose" to bypass significant changes.

A lower-data option could be group-level completion rates avoiding granular records or small cohorts that reveal individuals. Yet **even aggregate reports** must be assessed for identifiability, purpose, and sharing conditions.

### 15.5. Record Relationship Map

~~~mermaid
flowchart LR
    U["Learner data: email, ID, progress"] --> P1["Purpose: authentication"]
    U --> P2["Purpose: resume lesson"]
    U --> P3["Purpose: marketing newsletter"]
    U --> P4["Purpose: reporting"]
    P1 --> B1["Basis record + conditions 1"]
    P2 --> B2["Basis record + conditions 2"]
    P3 --> B3["Basis record + conditions 3"]
    P4 --> B4["Basis record + conditions 4"]
    B1 --> E["Notices, evidence, rights, retention limits"]
    B2 --> E
    B3 --> E
    B4 --> E
~~~

The diagram illustrates separating records. One dataset may serve multiple purposes, yet those activities require proper analysis and boundaries; **never copy the same basis label across every arrow**.

## 16. Organizing Responsibilities and Approval Workflows

| Role Group | Typical Responsibility | Audit Evidence |
| --- | --- | --- |
| Product / Business Owner | Describe purpose, outputs, needed data, and change rationale. | Business requirements, purpose description, scope decisions. |
| Privacy / Legal Lead | Assess basis, conditions, notices, rights, and applicable legal issues. | Review memos, assessment outputs, approval conditions. |
| Software / Data Engineers | Bind activity IDs to APIs, schemas, pipelines, permissions, and lifecycle. | Flow maps, configs, request/log/retention checks. |
| Security | Access controls, secrets protection, authorization, and incidents. | Permission review results, safeguards, incident records. |
| Operations / Support | Execute notices, preferences, and subject requests as applicable. | SOPs, tickets, handling outcomes. |
| Vendor Management | Review recipients, roles, purposes, and transfer conditions. | Contracts, recipient lists, end-of-processing confirmations. |
| Approval Authority | Decide per organizational hierarchy after conditions are assessed. | Version, approval date, limits, and re-review triggers. |

**Do not dump the whole task onto one person filling a form.** Business owners must state actual purposes, engineering must verify live data flows, and specialists must assess basis conditions. Exact division depends on organizational structure.

### 16.1. Governance Statuses Should Carry Real Meaning

A lifecycle can use:

- **Draft:** purpose description being drafted.
- **Under review:** assessing basis and conditions.
- **Approved with conditions:** completed corresponding workflow, with enforceable conditions attached.
- **Active:** activity processing within defined scope.
- **Suspended:** activity paused when conditions fail or issues need remediation.
- **Retired:** purpose inactive; handle remaining data per obligations and expiry rules.

Statuses are governance examples, **carrying no legal validity on their own**. Never promote Draft to Active simply because an admin account typed the word "consent."

## 17. Checkpoints in the Product Development Lifecycle

### 17.1. Before Building a Feature

- Is the purpose concrete enough to verify?
- Have basis and conditions under applicable law been evaluated?
- Which fields are strictly needed, and are lower-data options available?
- Are people mentioned without directly using the service affected?
- Are notices, choices, or impact assessments needed before processing?

### 17.2. Before Release

- Do purpose and basis records hold a deployable status per workflow?
- Which fields do APIs and SDKs actually collect compared to the catalog?
- Do logs, caches, queues, or analytics stores create extra copies or secondary purposes?
- Do recipients, vendors, and processing locations match records?
- Are rights, transparency, retention, and deletion implemented?

### 17.3. During Operations and Change

- Which new features, events, or reports appeared?
- Is source data used to train AI or make inferences about people?
- When users change preferences or exercise rights, which flows must update?
- Is there expansion to new countries, audiences, or data categories?
- Are old records still used even though the purpose ended?

### 17.4. At End of Processing

- Are the basis or purpose still valid?
- Which data still requires retention due to valid obligations or exceptions?
- How are primary systems, copies, logs, test environments, and vendors handled?
- Is there completion evidence and an activity retirement date?

## 18. Common Mistakes

| Mistake | Why Incorrect | How to Fix |
| --- | --- | --- |
| "Being in the database is enough basis to process." | Existence of data does not prove lawfulness of a new purpose. | Specify each activity, purpose, basis, and conditions separately. |
| "One shared checkbox covers all purposes." | Hard to prove scope and choice conditions. | Assess separated purposes and suitable choice records. |
| "Just use consent because it's easy to explain." | May not fit context or fail applicable conditions. | Identify true basis per context and current effective law. |
| "If withdrawn, swap basis label to continue." | Relabeling does not create a valid basis. | Assess basis pre-processing; handle withdrawal within scope and duties. |
| "Only record purpose, no evidence needed." | Cannot prove conditions were examined. | Store rationale, references, accountable persons, and versions. |
| "One account has only one lawful basis." | Different activities may have differing purposes and conditions. | Link basis to activity/purpose ID, not solely user ID. |
| "Valid basis means collect any info." | Necessity, minimization, transparency, security, and duties remain. | Bind minimal data and lifecycle assessment to records. |
| "Vendor signed contract so can use data freely." | Purpose, roles, basis, and recipient conditions still need review. | Explicitly document sharing flows and reuse limits. |
| "Register approved so system needs no checks." | Live pipelines and APIs can exceed recorded scope. | Verify payloads, permissions, reports, and execution flows. |
| "Last year's decision applies forever." | Purposes, laws, tech, and recipients evolve. | Set triggers, versioning, and suitable review cadences. |

## 19. Self-Check Questions

**Question 1.** A platform stores email to create accounts. Marketing wants to use that email immediately for newsletters. Why is a separate assessment step needed?

**Guidance:** Account creation and marketing are distinct purposes; must determine basis and conditions for marketing, transparency, choices/rights, and recipients if any.

**Question 2.** Why is `processing_allowed=true` insufficient as a lawful basis record?

**Guidance:** Does not show which activity, purpose, basis, legal framework, decision-maker, conditions, notice, evidence, or retention limit applies.

**Question 3.** If a system uses the same learner ID for login and saving progress, must two activities be recorded?

**Guidance:** Distinguish corresponding purposes and activities if they differ in scope, conditions, data, or consequences; never unify bases merely for sharing an ID.

**Question 4.** Why cannot GDPR's six-basis list serve as the default list for any arbitrary service?

**Guidance:** Legal systems, roles, subjects, data categories, and specific rules may differ; must verify applicable law and factual conditions.

**Question 5.** A user withdraws newsletter consent. What does the purpose record help handle?

**Guidance:** Identifies which marketing flows rely on that consent, where preferences sit, recipients, and tasks to halt/update; avoids blindly deleting data of independent purposes holding valid bases.

**Question 6.** Product shifts from general completion rate reports to scoring individual employees. What must be reassessed?

**Guidance:** Purpose, individual impact, basis, new data, recipients, reliability, transparency, retention limits, and impact assessment where needed.

**Question 7.** When writing "basis: compliance with a legal obligation," what extra info is required?

**Guidance:** Specific obligation/rule, obligated entity, necessary data scope, duration, and assessment evidence.

**Question 8.** A partner processes data on the organization's instructions. Why must the sharing flow still appear in the purpose record?

**Guidance:** To establish roles, purpose, data scope, responsibilities, sharing conditions, subject rights, retention/deletion, and practical auditability.

## 20. Checklist to Complete a Purpose and Lawful Basis Record

- [ ] Activity and purpose described concretely with an accountable owner.
- [ ] Data subjects, collection source, organizational roles, and applicable legal framework identified.
- [ ] Data categories and necessity rationale per group documented.
- [ ] Lawful basis determined accurately for context; no default labels used.
- [ ] Reasoning, applicable conditions, and suitable evidence references included.
- [ ] If relying on consent, demonstrable proof and choice/withdrawal management exist per rules.
- [ ] Supplemental conditions for special data types or subject groups verified.
- [ ] Transparency notice matches actual processing and is versioned.
- [ ] Data subject rights and response workflows defined.
- [ ] Recipients, vendors, transfer flows, and reuse restrictions recorded.
- [ ] Retention duration/criteria and deletion or anonymization methods specified.
- [ ] Risk screening and impact assessment performed where needed.
- [ ] APIs, pipelines, logs, reports, and integrations reconciled against recorded purposes.
- [ ] Real approval status, version history, and reassessment triggers exist.
- [ ] If conditions are unmet, marked not-deployed with an owner resolving open issues.

Checklists help uncover gaps; **they are not legal compliance certificates** without proper evaluation under currently effective law.

## 21. Conclusion

**Purpose tells what data is processed to do; lawful basis explains why that specific activity is permitted under conditions of applicable law.** Both must be documented together, accompanied by required data, involved subjects, roles, cited bases, notices, recipients, individual rights, retention limits, evidence, and accountable owners.

In the **SECURITY_DATA_PROTECTION_PRIVACY** module, the purpose and lawful basis register connects business decisions, *Privacy by Design*, transparency, sharing governance, retention, deletion, rights execution, and impact assessment. Good records surface purpose creep early and verify the system processes strictly what the organization established.

**Before every activity using personal data, ask: "What is the exact purpose, which lawful basis genuinely fits, what evidence proves the conditions, and who owns it if the purpose changes?"**
