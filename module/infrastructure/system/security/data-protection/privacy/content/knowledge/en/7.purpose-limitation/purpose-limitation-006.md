# Preventing function creep in products

An online learning app initially stores progress so learners can resume an unfinished lesson. Months later, the product team wants to use interaction history to recommend courses; HR wants to use that data to rank performance; a partner proposes receiving all events to develop another service. **The data may still be the exact same set of records, yet the purpose and impact have shifted markedly.**

The phenomenon where a feature, system, or dataset is gradually used beyond its original purpose and scope is commonly called **function creep**. It is a core risk to the **purpose limitation** principle: personal data should be processed for specified, grounded, and properly governed purposes, rather than becoming an arbitrary resource usable whenever a new idea appears.

This lesson belongs to the **Purpose Limitation** chapter of module **SECURITY_DATA_PROTECTION_PRIVACY**, helping build responsible products across the entire personal data lifecycle: from purpose specification, minimal collection, transparent notice, and data subject rights to *Privacy by Design*, sharing, retention, deletion, and privacy impact assessment.

## 1. Learning objectives

After this lesson, you can:

1. Explain function creep and distinguish it from normal feature evolution and **purpose creep**.
2. Recognize signs that a feature, dataset, or access permission is crossing specified processing boundaries.
3. Write purpose descriptions specific enough to verify product requirements, input data, recipients, outputs, and retention limits.
4. Evaluate a proposed new data use against necessity, user expectations, legal basis, risks, and impact.
5. Embed controls into discovery, design, release, operations, partner integration, and AI feature development.
6. Design lower-data alternatives and document decisions to avoid silent purpose expansion.

## 2. How does function creep occur?

### 2.1. Core concept

**Function creep** is the process by which a feature or system is gradually expanded in usage, intervention scope, or exploitation capability, potentially exceeding the purposes, expectations, or boundaries set when originally built. In privacy, function creep often involves data being **collected more broadly, linked further, retained longer, analyzed deeper, or used to make new decisions about individuals**.

Examples:

- An attendance system designed to record presence gradually becomes a tool tracking detailed location and work behavior.
- Profile photos used for account recognition are later fed into an emotion-analysis system without corresponding purpose review.
- Error logs used to diagnose incidents are later used to classify individual customers by business risk level.
- An anti-fraud tool collects device signals to protect transactions, then uses the same signals to track users across multiple products.

Notably, each expansion step may be described as "small" or "convenient," yet the aggregate of multiple steps can create a data-processing system radically different from the original.

### 2.2. How function creep and purpose creep differ

These two terms are closely related and sometimes overlap. They can be distinguished for sharper analysis:

| Concept | Focus | Example |
| --- | --- | --- |
| **Function creep** | A product's feature or capability gradually expands beyond original scope and expectations. | An attendance feature becomes a productivity scoring tool. |
| **Purpose creep** | Data collected for one purpose is gradually used for another purpose without proper review. | Login history for authentication is used for personalized ad targeting. |
| **Scope creep** in project management | Work scope or development requirements grow beyond plan. | Project adds a new screen after requirements lock; not necessarily involving personal data. |

Function creep can lead to purpose creep, yet a new feature **is not automatically** a privacy violation. The issue lies in how changes are assessed, notified, constrained, and executed under applicable obligations.

### 2.3. Boundaries are hard to see because data keeps the same name

A team might think: "We are only reading an existing table, collecting no new data, so there is no problem." Yet risks can still emerge if:

1. **Purpose changes:** from service operation to behavioral evaluation or decision-making.
2. **Recipients change:** from the user to managers, advertisers, or partners.
3. **Granularity changes:** from aggregate reports to individual profiles.
4. **Data is linked:** joining learning logs with HR records or external sources.
5. **Retention changes:** keeping indefinitely to await future analytics opportunities.
6. **Impact changes:** from learning support to affecting performance reviews, benefits, or career opportunities.

From a data subject's perspective, **who knows what about them and what it is used for** can matter more than whether the organization added a new column in the database.

## 3. Three warning signals: surprise, exceeding necessity, lack of accountability

### 3.1. Users would be surprised by the new use

A learner can anticipate progress being used to mark completed lessons. They might not anticipate that data being combined with access schedules to rank employees. **Reasonable expectations in context** are an important signal when assessing risk, even though they do not replace determining legal basis and statutory obligations.

Try asking: "If we explain the new use in two clear sentences to affected people, will they recognize its link to the original purpose? What would surprise or concern them?"

### 3.2. Data is used beyond what the purpose requires

A feature needing only to know whether a lesson is complete may not need every click, geolocation, or search history. Hoarding events "to optimize later" makes it easy for new purposes to slip in without going through review.

Data minimization acts as a **preventive control against function creep**: data never collected or no longer kept cannot become readily available raw material for out-of-scope uses.

### 3.3. Nobody takes accountability for emerging purposes

In a large organization, collection teams, analytics teams, AI vendors, and different product groups may share one dataset. If everyone only checks "do I have table read permission?", a new processing activity can lack a business owner, legal basis, notice, or suitable retention period.

A data-use proposal must have **someone accountable for determining purpose**, someone checking impact, and someone enforcing technical boundaries.

## 4. Establishing a "purpose contract" from the start

To spot purpose expansion, one must first know **what boundaries were specified**. A vague description like "improve service" or "user analytics" is usually not concrete enough to serve as a control criterion.

### 4.1. Verifiable purpose description template

Each processing activity should answer:

| Component | Question to clarify | Example: resume unfinished lesson |
| --- | --- | --- |
| Purpose | Which task serves which interest? | Store progress so learners resume at the exact stopping point. |
| Data subjects | Who is affected? | Logged-in learners. |
| Needed data | Which fields are truly necessary? | Learner ID, lesson ID, learning position or state. |
| Legal basis | On what appropriate basis does the activity rest? | Must be determined per service model and applicable law. |
| Authorized viewers | Who needs the data to complete the task? | Learner, progress service; support staff with valid reason. |
| External recipients | Is it transferred to any vendors? | Only parties necessary for operations, under defined conditions. |
| Output | What result does the system produce? | Lesson position to resume. |
| Retention | Until when is data kept? | Per approved retention criteria for learning needs and related duties. |
| Out of scope | What is not yet permitted? | Productivity scoring or personalized ads without separate assessment. |
| Re-review triggers | When must a new check open? | Adding behavioral analytics, HR reports, or a new vendor. |

A specific purpose may have multiple supporting technical steps, yet must maintain a clear relationship between **processing activities** and the **stated outcome**.

### 4.2. Naming secondary purposes properly

Suppose the platform wants to add a lesson recommendation feature. Do not automatically treat this as a minor step of "saving progress." Document it as an activity requiring assessment:

- Purpose: suggest next content matching progress.
- Candidate data: studied topics, completion status; examine whether detailed interactions are needed.
- Output: list of recommended lessons for the learner, not HR evaluation scores.
- Viewers: the learner and departments genuinely needing it within specified scope.
- Basis, transparency, rights, retention, and risks: assess in context.

If the proposal advances to "export dropout risk scores to direct managers," that is a different change warranting separate examination.

### 4.3. Recording boundaries as governance metadata

Example purpose description in a **purpose registry**:

~~~yaml
purpose_id: learning_resume_v1
purpose_name: Tiep_tuc_bai_hoc_dang_do
description: Luu vi_tri_hoc_de_nguoi_hoc_tiep_tuc
data_subjects:
  - learners
data_fields:
  - learner_id
  - lesson_id
  - progress_state
authorized_uses:
  - restore_learning_position
out_of_scope_examples:
  - employee_performance_ranking
  - third_party_ad_targeting
recipients:
  - authorized_learning_services
retention_rule: defined_by_approved_policy
change_triggers:
  - new_inference
  - new_recipient
  - new_business_purpose
  - expanded_retention
owner: learning_product_owner
review_state: illustrative_only
~~~

This is an illustrative template, **not a compliance configuration usable as-is**. Real legal basis, retention, and recipient fields must be completed according to actual facts and applicable rules; status labels in the template hold no approval weight.

## 5. Evaluating a proposed new use

When an idea to reuse data arises, build a comparison between the **current activity** and the **proposed activity**. Avoid deciding solely because data is already available or development cost is low.

### 5.1. Seven evaluation questions

1. **What is the new purpose?** Can it be described as a concrete outcome, identifying beneficiaries and affected people?
2. **How closely does it relate to the original purpose?** Does the new use stay within specified scope or require review as a different purpose?
3. **Is the legal basis appropriate?** Does the activity satisfy legal conditions, restrictions, notice duties, and individual rights under applicable rules?
4. **Which data is truly needed?** Can the outcome be achieved with aggregate data, fewer fields, less granularity, or no personal data?
5. **What are the context and expectations of data subjects?** What processing were they told about, in what relationship, and in what position?
6. **What are potential consequences?** Could it cause misclassification, exposure, surveillance, stigma, or decisions significantly impacting people?
7. **Are there safeguards and accountable people?** Who can view it, to whom is it transferred, how long kept, how are rights exercised and outcomes proven?

Legal systems may apply **compatibility criteria for further processing** relative to the original purpose, though specific evaluation methods, exceptions, and duties vary. One cannot use a generic checklist to automatically conclude "permitted" or "not permitted" in every case.

### 5.2. Decision matrix by degree of change

| Proposal | Compared to original purpose | Handling direction |
| --- | --- | --- |
| Fix bug so progress saves more accurately | Still directly serves specified feature. | Check needed data, logs, permissions, and technical change. |
| Show learners a chart of their own progress | Related; may introduce new processing and output. | Clarify needed data, expectations, transparency, and usage scope. |
| Recommend courses based on completion history | Additional analytics and personalization. | Separately assess purpose, basis, output, risks, and appropriate choices. |
| Send learning profiles to advertising partner | Purpose and recipients change substantially. | Do not deploy until applicable conditions are identified and fully met. |
| Use learning history as input to employee scoring | Impact on individuals changes significantly. | Enhanced review, consider alternatives; check roles, necessity, and legal conditions. |

### 5.3. Do not equate consent with unlimited processing rights

When consent is required, content must match applicable conditions and the specific purpose. Consent to receive course notices does not automatically cover every subsequent analysis or sharing activity.

Conversely, **not every processing activity relies on consent**. Depending on the case, other valid bases may exist. What matters is identifying the appropriate basis per activity, checking conditions, and fulfilling remaining duties. Never use a checkbox "agree to all current and future purposes" to bypass boundary design.

## 6. Common function creep pathways in products

| Expansion pathway | Reasonable first step | Risk-inducing step | Control point |
| --- | --- | --- | --- |
| **Product analytics** | Count feature errors to improve quality. | Tie every event to an account and unnecessarily track individual behavior. | Purpose-based event catalog; granularity and retention limits. |
| **Recommendation features** | Suggest next lesson from completed topics. | Build long-term preference profiles and use for unrelated marketing. | Specify new purpose, inferred data, and rights execution. |
| **Internal reporting** | Report course completion rates at group level. | Publish individual employee rankings and access histories. | Authorization, granularity limits, impact review. |
| **Anti-fraud** | Detect anomalous logins. | Use device fingerprints to track people across multiple other services. | Purpose binding and cross-system linkage restrictions. |
| **Partner integrations** | Send necessary transactional emails. | Let provider use recipient lists to build its own profiles. | Recipient controls, contracts, further-use conditions, retention. |
| **Test data** | Reproduce a technical bug. | Copy real data into test store and reuse for another project. | Synthetic data, exception workflow, copy deletion. |
| **AI and inference models** | Summarize support requests. | Use all conversations to train models or score customers. | Separate purposes, control inputs, outputs, and vendor terms. |
| **Retention periods** | Keep logs during diagnostic window. | Keep logs indefinitely "in case we analyze later." | Purpose-based retention schedules and expiry checks. |

Not every case can be judged by feature name alone. Examine actual data, purposes, and impacts on people.

## 7. Privacy by Design: building technical fences around purpose

Paper controls are essential, yet if data is copied freely and every team holds access rights, purpose boundaries become hard to enforce. *Privacy by Design* embeds purpose limitation requirements into product design and data architecture.

### 7.1. Minimize collection at the source

- Instrument only events with specified purposes; avoid collecting "every click" if unneeded.
- Separate data serving operations, security, analytics, and marketing.
- Limit free-text fields, location data, and device identifiers when no matching need exists.
- Avoid enabling optional/conditional collection flows by default before assessment.
- Review necessity of derived data, not just user-entered data.

Example: learning which lessons have high drop-off may only require statistics by lesson and stage, not storing multi-year per-person interaction sequences.

### 7.2. Attach purpose metadata and owners

A data pipeline should describe **sources, purposes, subject groups, identifiability level, accountable owner, retention, recipients, and reuse conditions**. When creating new derived tables or models, inherit or re-evaluate constraints from sources.

In practice, data fields do not automatically enforce "which purpose they can be used for." Therefore, metadata must pair with permission granting, query reviews, export checks, and change monitoring.

### 7.3. Authorize by job function and usage scope

Permission to "read a table" does not mean "usable for any purpose." You can implement:

- Separate operational stores from analytics stores appropriately.
- Use views or APIs returning only fields needed per purpose.
- Reduce identifying data in reports; restrict drill-downs to individuals.
- Grant permissions by role, business reason, and duration when appropriate.
- Control bulk export rights and connections to external systems.
- Log access and review uses diverging from approved purposes.

Technical authorization supports enforcing decisions; an accountable person must still cross-check purpose, legal basis, and obligations.

### 7.4. Reduce linkability and re-identification potential

When the goal is trend analysis, consider aggregate data, limiting rare attributes, coarsening timestamps, or separating identity keys. Pseudonymization lowers risk, yet **data can still be personal data** when re-linkable. A group-level report can also disclose an individual if the group has only one person.

Anonymization must be evaluated in the context of auxiliary sources, recipients, and relevant technology; one cannot conclude anonymization merely by removing names or hashing account IDs.

### 7.5. Constrain further use in APIs and pipelines

Conceptual control flow example:

~~~mermaid
flowchart LR
    A["Proposed data use"] --> B["Specify new purpose and owner"]
    B --> C{"Within already assessed scope?"}
    C -- "Unclear / No" --> D["Assess basis, transparency, necessity, and impact"]
    D --> E{"Applicable conditions met?"}
    E -- "Not yet" --> F["Adjust design or do not deploy"]
    E -- "Yes" --> G["Approve and update purpose catalog"]
    C -- "Yes" --> H["Verify specific data, permissions, and retention"]
    G --> H
    H --> I["Enforce boundaries in API / pipeline / reports"]
    I --> J["Monitor, review, and re-assess on change"]
~~~

The diagram describes a **decision workflow**; specialist assessment steps and approval authority must rely on actual operations and applicable regulations. No software switch can single-handedly replace full privacy evaluation.

## 8. Embedding function creep controls into the product development lifecycle

### 8.1. Product discovery: check before locking requirements

When teams propose new features, include a **"Data Processing Purpose Impact"** section in product requirements:

1. Which need does the feature solve, and for whom?
2. Does it use already-collected data for another purpose?
3. Does it create new profiles, labels, scores, or inferences about individuals?
4. Does it add new recipients, integrations, or access rights?
5. Is individual-level data needed or can aggregate data work?
6. Does it change notices, choices, retention, or subject-rights handling?
7. Are there signs requiring a privacy impact assessment or escalation to specialist teams?

These questions should be examined **before deciding to reuse data**, since changing designs at the requirements stage is easier than after wiring multiple systems together.

### 8.2. Design: turn boundaries into technical requirements

Designs should specify:

- Fields and events collected, data sources, frequency, and granularity.
- Data paths to databases, analytics warehouses, logs, APIs, models, and partners.
- Who holds access to detailed, aggregate, or derived data.
- Cases where users must be informed or make choices per regulations.
- Retention limits or criteria and deletion mechanisms per dataset.
- Checkpoints when purpose, records, or recipients change.

Architecture docs must describe **actual flows**, including copies and logs. A design claiming "statistics only" while sending every user-ID-tagged event to a third party does not satisfy that claim.

### 8.3. Pre-release: verify the implementation

| Checkpoint | Verification method |
| --- | --- |
| Event collection scope | Compare payloads/APIs and telemetry config against approved field catalog. |
| Access permissions | Test user, ops staff, admin roles, and API queries. |
| Inference features | Inspect input data, outputs, and who receives scores or predictive labels. |
| Transparency | Review info users receive prior to or at relevant collection points. |
| Recipients and integrations | Inspect endpoints, transmitted fields, processing locations, and further-use terms. |
| Retention and deletion | Verify expiry configs, deletion paths, and backup restore cases. |
| Impact assessment | Confirm required conditions/measures have been addressed per process. |

A feature lacking satisfied conditions must not be silently turned on via a *feature flag* post-release. A feature flag remains **a mechanism activating processing**, subject to matching controls.

### 8.4. In operations: detect gradual drift

Periodically review changes that may bypass major release cycles: new dashboards, ad hoc queries, new data consumer groups, increased retention, export functions, experimental integrations, or AI scripts reusing data.

Operational metrics can include active purpose count, unowned flows, off-catalog changes, excess permissions, expired data, and new usage requests awaiting evaluation.

## 9. Locking down sharing scope and recipients

A partner hired to send transactional emails is not automatically permitted to use email lists to build its own advertising service. Similarly, an internal team having view rights for customer support does not mean it can transfer data to another project.

Before a new sharing or transfer flow, determine:

1. Who is the recipient and what is their actual role in determining purposes, means, and executing processing?
2. Which data do they need at the field, granularity, and timeframe level?
3. Is the receiving purpose compatible and does it satisfy applicable processing conditions?
4. Are there subprocessors, transfers across legal jurisdictions, or potential reuse for their own purposes?
5. Can only aggregate outputs, reduced-granularity data, or constrained APIs be sent?
6. Who verifies retention, return, deletion, or copy handling when collaboration ends?

Contracts, technical configs, vendor assessments, and transfer checks must reflect the exact same scope. **A generic contract clause is insufficient if real pipelines transmit more data than necessary.**

## 10. Function creep in AI and advanced analytics features

AI advances make data reuse effortless: support chats can become training datasets, behavioral logs into model features, and aggregate reports into predictive scores per account.

### 10.1. Where purposes can shift

| Component | Original purpose | Expansion potential needing review |
| --- | --- | --- |
| Support conversations | Answer and resolve requests. | Train or evaluate models on real people's content. |
| Learning history | Show progress, confirm completion. | Score turnover risk or prioritize career opportunities. |
| Security logs | Detect anomalous events. | Build cross-product behavioral profiles. |
| Uploaded documents | Analyze document per specific request. | Retain long-term in shared search index for other purposes. |
| Embeddings/features | Support search or suggestions within specified feature. | Reuse to infer new traits about individuals. |
| Model responses | Display output to the user. | Store inferred outputs in personal profiles and share with other teams. |

**Embeddings**, pseudonymous IDs, and inferred outputs can still relate to identifiable people. Technical representations should not be assumed non-personal.

### 10.2. Controls before reusing data for AI

- Separately specify purposes for **inference upon user request**, **quality evaluation**, **logging**, **model training/improvement**, and **providing outputs to others**.
- Check input data sources and types, especially third-party info in files, images, or chats.
- Assess vendor conditions: who accesses data, is it used for their own purposes, retention periods, and deletion capability.
- Reduce identifiability and sensitive content if unneeded for the task.
- Identify who can view prediction scores, classification labels, and model-assisted decisions.
- Evaluate quality, bias, explainability, and impact of feeding inferred outputs into decisions.
- Record changes to data sources, purposes, recipients, or model capabilities; re-assess when needed.

A promise that "we only use data to improve AI" is overly broad without clarifying which feature is improved, with which data, under what scope and conditions.

## 11. Transparency and data subject rights

Data subjects need to understand significant processing activities at the level and manner required by applicable rules. When purposes change, the organization must examine whether supplemental notice or conditions must be met **before** executing the new use.

Notices should help answer essential questions:

- Which information is used and for what specific purpose?
- How do processing results affect experiences or decisions concerning the individual?
- Who can receive the data and how long or by what criteria is it kept?
- What choices and rights apply, and where are contact channels?
- When purposes change, what information was updated?

Under applicable law, individuals may hold rights to know, access, rectify, request erasure, restrict, object to certain activities, withdraw consent, or other rights. These rights carry corresponding conditions and exceptions; organizations need procedures to intake, verify, check across relevant systems, respond timely, and retain suitable evidence.

Do not use overly long yet vague policy texts to legitimize every future data use. **Transparency matters when readers can understand actual uses.**

## 12. Retention periods and deletion as barriers against expansion

The longer data is kept, the greater the chance new unintended purposes appear. Retention rules reduce the accumulation of data vulnerable to arbitrary reuse.

### Control points

| Situation | Recommended control |
| --- | --- |
| Dataset serving only an open transaction | Define termination event and appropriate retention rule. |
| Diagnostic logs no longer needed | Delete, reduce granularity, or handle per approved schedule. |
| Analytics team wants longer retention | Require describing new purpose, basis, impact, and retention criteria. |
| Data transferred to vendor | Assign accountability for termination, deletion, or return; control secondary copies. |
| User requests deletion | Review valid rights and exceptions; process across relevant systems. |
| Data placed in warehouse, cache, backup | Have plans for expiry, restore, and preventing reappearance of data requiring deletion. |

No single retention day-count suits every activity. Periods and exceptions must rely on specific purposes, duties, and regulations. **Never auto-extend retention simply because a dataset might be useful someday.**

## 13. End-to-end scenario: learning progress turns into HR evaluation scores

### Context

An enterprise runs an internal learning platform. Initially the platform uses:

- **Learner ID and lesson ID:** identify the lesson being studied.
- **Completion status:** help learners resume and confirm completion.
- **Completion timestamp when needed:** record evidence per training requirements.

After some time, the product team puts forward three proposals:

**Proposal A:** generate lesson suggestions based on topics the learner completed.

**Proposal B:** compute a "dedication index" from login times, video scrub counts, and quiz history, then share it with managers.

**Proposal C:** transfer all learning events to an analytics vendor to build a multi-customer shared product.

### 13.1. Evaluating the changes

| Criterion | A — Content suggestions | B — Dedication index | C — Export data to partner |
| --- | --- | --- | --- |
| Relation to original purpose | Related to learning experience, yet a use needing review. | Shifts to evaluating behavior and people; impact changes markedly. | New purpose and recipient, usage scope unclear. |
| Minimal data | Likely only topics and completion status. | Plans to collect/mine far more signals; must prove necessity and reliability. | Full export normally exceeds a concrete task's needs. |
| Affected individuals | Learners receiving suggestions. | Learners facing potential impact on career evaluations. | Learners whose data leaves the organization. |
| Transparency and basis | Must cross-check purpose and applicable conditions. | Requires enhanced review, checking expectations and proportionality. | Must determine roles, purpose, legal conditions, and contracts. |
| Lower-risk option | Suggest based on chosen topics and milestones without tracking every interaction. | Focus on concrete learning outcomes rather than vague character inference scores. | Share suitable statistical results or data-bounded APIs if needs are met. |
| Preliminary decision | **Requires review before expanding.** | **Do not deploy lacking assessment and needed conditions.** | **Do not transfer while purpose and safeguards remain unclear.** |

This is a risk-analysis example using hypothetical facts, **not a legal conclusion** for every training platform.

### 13.2. Why is metric B particularly concerning?

Video watch time or login counts do not necessarily reflect motivation or competence. Someone may study offline, hit connectivity issues, or already know the material. Turning a technical signal into a judgment on human character both changes processing purpose and creates false-conclusion risks.

If outputs are used for HR decisions, impacts, rights, and individuals' ability to respond must also be examined. **One cannot assume a score is valid simply because a computer calculated it.**

### 13.3. Adjusting design under minimization

Rather than logging every mouse action to serve all three proposals, the team can test recommendations using fewer attributes:

~~~json
{
  "learner_id": "L-TEST-007",
  "completed_topic_ids": ["privacy-basics", "data-lifecycle"],
  "requested_feature": "next_lesson_recommendation"
}
~~~

IDs in the example are mock IDs. In a real system, learner IDs can still link to a person, so records still require appropriate governance if identifiable.

Better test performance does not automatically permit changing purpose. The team must still determine legal basis, transparency, rights scope, retention, and impact of the proposed feature.

## 14. When must a privacy impact assessment be conducted?

Impact assessments help organizations see **impacts on individuals**, rather than merely estimating business benefits or technical difficulty. Whether an assessment is mandatory, along with its criteria and format, depends on law, policy, and activity characteristics.

Signals to include in risk screening:

- New purpose differs significantly from the notified purpose.
- Collecting high-sensitivity data, involving vulnerable people, or at large scale.
- Continuous behavioral tracking or combining data from multiple contexts.
- Profiling, scoring, or supporting decisions significantly affecting individuals.
- Expanding recipients, data transfer conditions, or vendor further-use capabilities.
- Increasing retention duration, granularity, or number of authorized viewers.
- Difficulty explaining the activity to affected people or exercising their rights.

An appropriate assessment should record purpose, necessary scope, affected people, data sources, processing flows, potential harm, alternatives, mitigations, residual risks, and decision-making accountability. Unresolved risks must go through specialist handling, not merely be checked off as "reviewed."

## 15. If function creep is already detected, how to handle it?

An ad hoc report may have been saved unexpectedly, a pipeline may have sent data to a new vendor, or an AI tool may have ingested unreviewed chat transcripts. When discovered, **contain the impact and determine the actual processing scope**, rather than merely renaming the purpose in documentation.

### Handling workflow

1. **Identify and record the incident:** which feature or activity used data out of scope; sources, recipients, and start time?
2. **Prevent spread if needed:** restrict access, pause flows or new uses under authorized process while assessing.
3. **Assess data and impact:** subject groups, data types, inferred data, duration, copy locations, and potential harm.
4. **Check processing conditions:** purpose, basis, transparency, necessity, partner duties, and individual rights.
5. **Select remediation actions:** narrow or halt processing, fix flows, revoke permissions, delete out-of-scope data per rules, add disclosures or procedures as needed.
6. **Review incident obligations:** if unauthorized disclosure, access, or transfer occurred, apply incident response procedures and related duties.
7. **Prevent recurrence:** update purpose catalog, approval workflows, automated payload checks, export permissions, and change management.

Do not arbitrarily delete evidence that must be legally preserved; decisions to retain, delete, or restrict processing require grounds and an accountable owner.

## 16. Accountability and evidence for long-term control

| Role | Contribution to preventing function creep | Typical evidence |
| --- | --- | --- |
| **Product/business owner** | Defines purpose, feature scope, and rationale for changes. | Product requirements, purpose descriptions, scope decisions. |
| **Software/data engineers** | Enforces limits in events, APIs, pipelines, access, retention, and deletion. | Schemas, configs, payload checks, data flow docs. |
| **Analytics/AI teams** | States data sources, inferred outputs, recipients, reliability, and impact. | Model/analytics docs, feature tables, assessment records. |
| **Privacy/legal team** | Advises on basis, purpose, transparency, rights, and impact assessment when needed. | Reviews, remediation requirements, assessment records. |
| **Security** | Restricts access, sharing, and detects uncontrolled flows. | Access reviews, control logs, incident records. |
| **Vendor management** | Assesses recipient roles, further-use conditions, and termination of processing. | Partner catalog, contracts, audit findings. |
| **Operations/support** | Identifies emerging requests and intakes feedback from data subjects. | Tickets, rights-handling procedures, remediation records. |

Actual org structures may vary. What matters is that every processing purpose has an owner and major changes have an accountable decision-maker.

### 16.1. Purpose-change assessment form template

~~~text
Current purpose:
Proposed purpose:
Requesting feature/team:
Benefits and affected individuals:
Data sources and necessary fields:
Newly created or inferred data:
Relation to current purpose:
Legal basis and applicable conditions:
Notices/choices/rights to review:
Recipients, integrations, and processing locations:
Retention, copies, and deletion mechanisms:
Risks and lower-data alternatives:
Impact assessment screening result:
Technical measures and implementer:
Approver per process:
Outcome: Approved / Redesign / Not deployed
Re-evaluation triggers:
~~~

A form alone does not create processing permission. Its value is forcing new proposals to establish **purpose, criteria, accountable owners, and evidence**, rather than quietly tacking on another pipeline.

## 17. Operational metrics and signals needing review

Trackable depending on context:

- Percentage of processing activities with clear purpose descriptions, owners, and used data.
- Number of new telemetry events not yet linked to a reviewed purpose.
- Number of tables, models, reports, or APIs using personal data for new purposes without a decision.
- Number of new data recipients, export permissions, or cross-system flows appearing off-catalog.
- Number of datasets past retention limits or lacking expiry criteria.
- Percentage of purpose-change requests that evaluated lower-data alternatives.
- Completion rate of risk mitigations identified in impact assessments.
- Actual audit findings comparing published policies, registered purposes, and transmitted payloads.

Metrics are detection tools. **Having many approved forms does not prove the system is safe** if real data flows have not been inspected.

## 18. Common misconceptions

| Misconception | Proper understanding |
| --- | --- |
| "Data was collected validly, so it can be used for any future feature." | Further-use purposes still require evaluation, including basis, scope, transparency, and applicable rights. |
| "No new columns added, so no risk." | Changing recipients, inferences, retention, or impact can raise risks even with existing columns. |
| "Every product change is bad function creep." | Changes can be reasonable if specified, assessed, and deployed under appropriate conditions. |
| "The feature only runs internally, so no privacy review needed." | Internal use can still impact individuals and exceed purposes. |
| "Having technical access means permission for a new purpose." | Technical permissions do not replace legal basis and purpose limitation. |
| "Just adding a generic sentence to the policy suffices." | Transparency must match actual use; other obligations and conditions must still be met. |
| "The user consented once, so it lasts forever." | Content, scope, and validity of legal basis must be evaluated per specific activity. |
| "Pseudonymization makes data non-personal." | If linkability remains, data is typically still personal data. |
| "AI only learns patterns, so inputs have no privacy issues." | Inputs, features, models, and outputs can relate to individuals; further-use purposes need review. |
| "Keep data as long as possible since it might help later." | Retention requires purpose and basis; unbounded storage invites purpose expansion. |

## 19. Self-check exercises

**Question 1.** An app collects login timestamps to detect anomalous access. The business team wants to use the same logs to classify each customer's purchase interest. Is this a sign of function creep?

**Hint:** Yes. Data from a security purpose is proposed for business behavioral classification; separate evaluation of purpose, basis, necessity, expectations, and impact is needed.

**Question 2.** Why is "use data for product development" insufficient to control purpose expansion?

**Hint:** Too broad to know which features, data, recipients, and impacts are within scope; a concrete, verifiable description is needed.

**Question 3.** A platform stores course completion states. Can it immediately use them to publicly rank individual employees because the data already exists?

**Hint:** Not by assumption. Usage, recipients, and impact change; processing conditions, necessity, transparency, and lower-risk options must be examined.

**Question 4.** An analytics team wants to predict platform-wide dropout rates. Why consider aggregate reports rather than exporting detailed per-person histories?

**Hint:** If the purpose only needs overall trends, suitable aggregate data can reduce individual exposure, limit who accesses detailed data, and curb out-of-purpose reuse.

**Question 5.** Why can extending retention periods also facilitate function creep?

**Hint:** Retaining data longer increases opportunities for unintended new purposes, data linkage, and expanded recipients; durations must be assessed and justified.

**Question 6.** A new feature flag enables sending learner data to an external service before any new UI is released. Is privacy review needed before flipping the flag?

**Hint:** Yes. Activation already changes processing and data recipients; the decision does not depend on whether a new UI is visible.

**Question 7.** The AI team wants to use support chats to train models. Which purposes must be distinguished?

**Hint:** Processing chats to resolve requests, operational storage, quality review, model training/improvement, sharing with providers, and using inferred outputs are activities that may carry distinct conditions.

## 20. Anti-function-creep checklist for a product change

Before deploying a new feature or data use, check:

- [ ] New purpose is concretely described, stating benefits and affected individuals.
- [ ] Compared against current purposes, highlighting differences in data, outputs, recipients, and impact.
- [ ] Legal basis and applicable legal conditions are assessed.
- [ ] User expectations, notices, and choice mechanisms where needed are reviewed.
- [ ] Every data field and granularity level is proven necessary for the purpose.
- [ ] Options using less data, aggregate data, or alternative designs are evaluated.
- [ ] Inferred labels, prediction scores, and decisions impacting individuals are reviewed.
- [ ] Access permissions, export flows, and new recipient terms are defined.
- [ ] Retention limits or criteria and deletion/copy mechanisms are established.
- [ ] Data subject rights execution capability is examined.
- [ ] Risk screening performed and impact assessment conducted when needed.
- [ ] Purpose catalog, data map, and accountable owners are updated.
- [ ] Actual payloads, pipelines, reports, and feature flags are tested.
- [ ] Re-evaluation triggers and post-release verification evidence are defined.

The checklist helps teams spot gaps and assign work; it **does not replace specialist assessment or serve as a legal compliance certificate**.

## 21. Conclusion

Function creep rarely starts with one big decision. It usually grows from small changes: adding an event, keeping data longer, opening an access right, integrating a vendor, or reusing analytics outputs. When these steps go unreviewed, a product can drift into processing data beyond its original purpose and beyond data subjects' expectations.

Within **SECURITY_DATA_PROTECTION_PRIVACY**, preventing function creep means **clearly specifying purposes, minimizing collection, designing technical boundaries, maintaining transparency, governing subject rights, controlling sharing, setting retention and deletion, and assessing impacts prior to significant changes**.

**Whenever an idea arises to reuse data, ask: "Does the new purpose truly fall within already evaluated scope, which data is necessary, who is affected, and how can we prove this decision?"**
