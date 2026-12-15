# Purpose changes and re-review requirements

Within the **Purpose Limitation** chapter of module **SECURITY_DATA_PROTECTION_PRIVACY**, a system may have collected personal data for a clearly defined purpose, yet business, product, and technical needs evolve over time. When that happens, the question is not just **"we already have the data, can we reuse it?"**, but **"is the new purpose appropriate given the original processing scope, applicable basis, data subjects' expectations, and required rights and safeguards?"**

For example, a learning platform collects lesson completion progress to display results and issue certificates. Later, the product team wants to use this history to recommend study support; marketing wants to combine scores with ad data; recruiting wants to use it to rank candidates. All three proposals reuse existing data, yet their **purposes, consequences, and recipient scopes differ**, so they cannot share a single decision.

This lesson guides how to recognize purpose changes, conduct a **purpose change review**, make evidence-backed decisions, and update controls under **Privacy by Design**. Review must span source data, newly generated data, sharing flows, transparent notices, data subject rights, retention periods, and privacy impact assessments.

> **Practical principle:** Having data access or technical ability to compute outputs does not mean having permission to use data for a new purpose. Re-evaluate prior to deployment; record decisions, conditions, and accountable people; verify implementation stays within approved scope.

## 1. Learning objectives

After this lesson, learners can:

1. Explain **purpose limitation** and distinguish a purpose change from a technical change that does not alter purpose.
2. Recognize signs of **purpose creep**: purposes gradually expanding without proper decision and notice.
3. Evaluate a reuse activity by its link to the original purpose, collection context, nature of data, consequences for individuals, and safeguards.
4. Identify when to re-examine **legal basis, transparency, user choices, recipients, retention limits, and data subject rights** under applicable law.
5. Build records and approval workflows for purpose changes with clear status, decision-makers, and deployment conditions.
6. Translate review outcomes into technical mechanisms: purpose-scoped permissions, field restrictions, data flow maps, pipeline separation, retention schedules, and post-release checks.
7. Recognize cases needing a privacy impact assessment (PIA/DPIA) and handling residual risks.

## 2. What is purpose limitation?

A **personal data processing purpose** is the specific outcome an organization seeks to achieve when collecting, using, creating, storing, or sharing data relating to a person. The purpose must be concrete enough for accountable owners to determine **which data is needed, which actions are permitted, and when the activity must stop**.

**Purpose limitation** requires processing to tie to specified purposes aligned with applicable conditions and regulations. Reusing data for another purpose must be assessed upfront: relatedness, compatibility, legal basis, transparency duties, and individual rights may change.

A description like "collect all data to improve experience, business analytics, and other future purposes" is typically **too broad to support minimization decisions and concrete controls**. Good descriptions state clear features or benefits, data scope, and recipient groups, such as "record lesson completion state to display progress to learners and determine certificate eligibility."

### 2.1. Purpose, processing activity, and feature

| Concept | Question | Example |
| --- | --- | --- |
| **Purpose** | Why process data? | Display learning progress and issue certificates. |
| **Processing activity** | How is data processed? | Collect events, write to database, compute rates, display. |
| **Technical feature** | Which component executes it? | Progress API, event store, learner page. |
| **Legal basis** | Which condition/basis permits the activity under applicable law? | Must be determined per specific purpose and context. |
| **Recipients** | Who accesses or receives data? | Learners, authorized instructors, providers when needed. |

**Replacing one database with another** may be a technical change yet still create storage, processing-location, and security risks. **Changing neither API nor database tables while using reports for recruiting** can be a major purpose change. Thus, examine **the nature of the activity and its impact**, not merely whether source code changed.

### 2.2. Distinguishing types of change

| Change type | Example | How to review |
| --- | --- | --- |
| **Technical adjustment** | Migrating progress store to new infrastructure under same purpose. | Review security, processing location, recipients, retention; may not introduce a new purpose. |
| **Expanding activity within specified purpose** | Adding a progress chart for the learner themselves. | Check data scope, viewers, and current notices; record change. |
| **Reusing for a different related purpose** | Using completed lesson counts to suggest matching study materials. | Assess compatibility, basis, transparency, choices, impact, and generated data. |
| **Significantly distinct secondary purpose** | Using learning results to rank candidates for employers. | Full review; may require new purpose/basis and extra conditions, or not deploy. |
| **Sharing with new recipient** | Transferring learning history to an ad platform. | Concurrently assess purpose change, recipient, accountability, and sharing obligations. |
| **Creating new inferred data** | Labeling "dropout risk" from behavior. | Assess inference purpose, reliability, impact, retention, and related rights. |

**There is no automatic rule** that every new purpose is banned or every seemingly "useful" purpose is allowed. Conclusions must rest on circumstances, legal framework, and evidence of safeguards.

## 3. When must re-review be triggered?

A purpose-change request rarely arrives labeled "new purpose." It may hide inside a data analytics proposal, a partner request, or a new config line in a pipeline.

Key warning signals include:

1. **Different users:** previously used only by the learning team, now marketing, recruiting, or a new partner wants access.
2. **Different output or action:** previously only displayed progress, now used to classify, evaluate, or automatically decide benefits.
3. **New data sources:** joining learning profiles with ad identifiers, payment history, or public data.
4. **Different granularity:** moving from aggregate stats to individual tracking; from monthly data to per-second events.
5. **New inferred data:** computing scores, features, behavioral profiles, or predictions absent from initial design.
6. **Longer retention:** data originally needed for a course is now kept indefinitely "for future research."
7. **New recipients or regions:** pushing data to vendors, AI models, or stores in another location.
8. **Old notice/consent/conditions no longer match:** initial notice did not mention the new use.
9. **Shifted benefits and risks:** activity shifts from assisting users to surveillance, scoring, or denying benefits.

Upon noticing a significant signal, open a **change review record** before deploying the new flow to production. For simple changes, this may be a short review archiving evidence; for high-risk changes, deeper evaluation is required.

## 4. Criteria set for evaluating a new purpose

To examine compatibility or suitability of further processing, five practical lenses can be used. This is a **questioning framework**, not a substitute for concrete legal criteria in each jurisdiction.

### 4.1. Link between new and original purposes

- Does the new purpose directly help fulfill the need specified at collection?
- Without the new purpose, does the original feature still function fully?
- Is the new purpose merely presenting existing info differently, or creating **new decisions and consequences**?
- Can a separate dataset, aggregate data, or newly scoped collection be used instead of reuse?

For instance, moving from learning progress to **the learner's own progress chart** has a clearer link than moving from learning progress to **credibility scoring sent to employers**.

### 4.2. Collection context and reasonable individual expectations

- How was the original purpose explained to learners?
- Was data provided mandatorily to use the service or voluntarily chosen by the user?
- What privacy expectations does the user–organization relationship create?
- Is there an imbalance in bargaining power, dependency, or a group needing special protection?
- If users learned of the new use, would they view it as natural or a major surprise?

Reasonable expectations do not replace legal basis, yet reveal **transparency, fairness, and risk to individuals**. Do not rely on long, obscure terms to assume users anticipated any arbitrary data combination.

### 4.3. Nature and sensitivity of data

- Is there children's, health, financial, sensitive identifier, or legally protected attribute data?
- Is data directly identifying, pseudonymous, or linkable back to a person?
- Could combining sources reveal attributes not collected directly beforehand?
- Is the newly generated output an objective metric or a fallible prediction?

Internal IDs and pseudonymization **do not automatically make data anonymous**. Uncertain inferred labels can still be personal data when used to evaluate someone.

### 4.4. Consequences of new processing for data subjects

Determine:

- Does the new processing merely change ignorable suggestions?
- Does it increase tracking, personalized advertising, or external sharing?
- Does it affect pricing, access rights, performance reviews, educational opportunities, employment, or other benefits?
- Does it introduce bias, discrimination, loss of control, or sensitive inferences?
- Are there ways to explain, challenge, and review decisions when needed?

The greater the consequences, the deeper the review and stronger the required safeguards. High prediction accuracy on test data **does not suffice to justify using the prediction**.

### 4.5. Practical safeguards

Measures that can mitigate risk:

- Reduce field count, granularity, or frequency of use.
- Separate identifiers; restrict access by duty and purpose.
- Use aggregate stats or substantive anonymization when needs are met.
- Limit duration, user scope, recipients, and processing regions.
- Provide processes for notices, choices, rights requests, and decision reviews.
- Test on mock data and run impact assessments before live execution.
- Verify correction, deletion, and copy handling across dependent systems.

**Risk-reduction measures do not create a legal basis on their own.** A well-encrypted flow can still be impermissible if the purpose, usage conditions, or sharing are inappropriate.

### 4.6. Assessment matrix

| Criterion | Core question | Signals requiring deep study |
| --- | --- | --- |
| Purpose link | Is there a substantive link to the original purpose? | Using learning data for recruitment ranking or unrelated marketing. |
| Context/expectations | Could individuals reasonably predict this processing? | Notice mentions only issuing certificates while data is sold externally. |
| Nature of data | Is it sensitive or prone to deep inference? | Children's data, combining multiple sources, health inferences. |
| Consequences | Does the activity have significant or hard-to-reverse impacts? | Denying benefits via prediction scores, scoring people. |
| Safeguards | Can data be reduced, scope bounded, and rights exercised? | Unknown destinations, missing retention schedules, no edit/delete path. |

The matrix only helps organize questions. Conclusions such as "may proceed within permitted scope," "must establish new conditions," "redesign required," or "do not deploy" must carry **documented rationale**, not be derived by counting checkmarks.

## 5. Legal basis, transparency, and choice when purpose changes

When purpose changes, the organization must review **each processing activity** under the applicable legal framework. Distinguish three questions:

1. **Does the new purpose align with purpose limitation and original data-use conditions?**
2. **Is there a valid legal basis for the specific activity?**
3. **What are affected individuals informed of and to what extent can they choose, object, withdraw consent, or exercise other rights?**

The three questions are linked yet **do not replace each other**. An activity needs an appropriate basis while still meeting other obligations on purpose, transparency, minimization, security, rights, and retention. An inappropriate purpose cannot be fixed merely by adding a line to a policy or renaming data.

### 5.1. Must consent always be re-requested?

**No blanket answer applies to every legal system and activity.** When consent is the applicable basis and the new purpose exceeds the scope of prior valid consent, evaluate requesting fresh consent before further processing, along with rules on how it is given and withdrawn. Where an activity rests on another basis, determine whether that basis applies to the new purpose and check corresponding rights/conditions.

Avoid two wrong practices:

- **Assuming asking consent is enough:** if processing is unnecessary, prohibited, or cannot meet voluntariness/transparency conditions, an agree button does not fix it.
- **Assuming the new purpose is "similar enough" to skip review:** changes in data, consequences, recipients, or expectations can still be significant.

### 5.2. What should updated notices cover?

Notices are designed so users understand real operations, not merely list tech names. When relevant changes occur, consider explaining:

- New purpose and its relationship to the original purpose.
- Data types used and generated data such as labels or scores.
- Recipient groups or involved organizations if shared.
- Significant consequences of profiling or automated decisions when applicable.
- New retention period or criteria for determining retention.
- Individual choices and rights along with exercise channels.
- Effective date of changes, and handling of previously collected data when relevant requests arise.

**Illustrative notice example:**

> "We plan to use recent learning progress to suggest support when you might encounter difficulty in a course. This output is used for support recommendations and does not automatically determine your course access rights. You can view details on used data, retention, and related rights in the Privacy section."

The template fits only when reflecting the **exact live implementation**, already assessed for purpose and applicable conditions. If results are sent to managers, used in hiring, or used to deny benefits, the notice must honestly describe those activities.

## 6. Purpose change review workflow from proposal to decision

A **purpose change review** should be a step in product development, data governance, and vendor approval workflows. Seven steps below help produce an auditable record.

### Step 1 — Record the current state

Identify:

- Original purpose and notified content.
- Data categories, collection source, collection timing, and relevant subject groups.
- Legal basis established for the current activity under applicable rules.
- Storage systems, recipients, retention limits, and existing choices/limits.
- Prior conditions/approvals attached to the data.

Never start with "this table exists, just take a copy" without knowing data origins and purpose boundaries.

### Step 2 — Describe the new purpose and expected outcome

Write the **business outcome or user benefit** in one concrete sentence; then write the processing activity achieving it.

Example: "Predict learners who may need support to display a voluntary tutoring invitation in the UI" is more concrete than "leverage AI to boost engagement."

Also state output actions: suggest, notify, adjust pricing, rank, or exclude. Do not hide user impact behind a generic model name.

### Step 3 — Map new data and flows

List source fields, transformations, derived data, consuming systems, authorized accounts, copies, recipients, frequency, processing locations, and retention periods. Cross-check **data flow maps and data lineage** to see how far impact spreads.

### Step 4 — Evaluate suitability and legal conditions

Apply criteria from section 4, then review legal basis, transparency duties, and arising rights under applicable law. High-risk or legally complex cases require specialist review; engineering should not infer legal conclusions from data-query capability.

### Step 5 — Design less intrusive alternatives

Before approving, compare against achieving the goal with less data:

- Use aggregate stats instead of per-person profiles.
- Use only completion events instead of tracking every click.
- Offer support invitations instead of automatically restricting course rights.
- Collect supplemental data when users engage the feature, where conditions fit.
- Do not share identifiable data if outputs can be generated internally.

If a lower-risk option meets needs, state reasons when not choosing it.

### Step 6 — Decide and define conditions

Practical outcomes:

| Conclusion | Action meaning |
| --- | --- |
| **May proceed within reviewed scope** | Record rationale, conditions, measures, and minor updates needed. |
| **Deploy only after meeting supplemental conditions** | Finalize basis, transparency, choices, contracts, minimization, controls, or PIA/DPIA when needed. |
| **Redesign required** | Reduce consequences, drop data, alter purpose, or restrict destinations, then re-evaluate. |
| **Not approved** | Do not execute new flow due to missing conditions or unacceptable risks. |
| **Insufficient information** | Hold in pending state; not an approval; assign verification of sources, vendors, or legal requirements. |

**Approvals must be scoped:** accepted purpose, data fields, users, actions, duration, recipients, rights scenarios, and review dates. Never treat "analytics data use approved" as a license for all future cases.

### Step 7 — Implement, verify, and monitor changes

Prior to release, reconcile code, configs, permissions, pipelines, and notices against the approved scope. Post-release, monitor whether new flows generate off-design data or recipients; check retention schedules, choice handling, rights requests, and incidents.

~~~mermaid
flowchart TD
    A["Proposal to use data for new purpose"] --> B["Confirm original purpose and data sources"]
    B --> C["Describe new purpose, impact, and data flow"]
    C --> D["Assess link, context, data, consequences, safeguards"]
    D --> E["Review legal basis, notices, rights, and PIA if needed"]
    E --> F{"Sufficient conditions and evidence?"}
    F -->|"Missing info"| G["Gather evidence / keep pending"]
    G --> E
    F -->|"Inappropriate"| H["Reject or require redesign"]
    H --> C
    F -->|"Conditions met"| I["Approve concrete scope and measures"]
    I --> J["Configure controls, update notices, test"]
    J --> K["Release and monitor"]
    K --> L["Scope changed? Re-review before change"]
    L --> C
~~~

The diagram is an illustrative governance framework. Approval authority, legal conditions, and assessment depth must align with concrete governance systems and law.

## 7. End-to-end example: Four proposals to reuse learning data

Suppose a platform records **learner ID, course, completion state, and completion timestamp** to display progress and assess certificate eligibility. At collection, the platform established relevant purposes and processing conditions per initial design.

### 7.1. Case A — Adding a progress chart for the learner themselves

**Proposal:** compute weekly completion rates and display on the learner's personal page.

**Initial assessment:** closely linked to displaying progress; data closely matches current sources; recipient remains the learner themselves. Still verify calculations, retention, copies, and notices fit; do not auto-approve if a new sharing flow is added.

**Risk-reducing design:** compute from source data or store only needed metrics; avoid recording extra micro-activity logs; protect view rights per account.

**Illustrative study decision:** likely aligns with the original purpose if real conditions and notices cover the activity; still document the review.

### 7.2. Case B — Predicting support needs

**Proposal:** use progress history to evaluate who may need tutoring, then show a dismissible support invitation.

**Initial assessment:** relates to learning yet generates **new inferred data**. Scores can err, causing differing treatment; need to understand input data, reliability, validity window, and viewers.

**Risk-reducing design:** use minimal features, neutral labels like "may need support"; do not automatically downgrade or exclude learners; restrict viewers and retention; provide channels to explain/correct source data.

**Illustrative conclusion:** requires full workflow review, evaluating purpose and legal basis, transparency, rights, and risks prior to deployment. Cannot conclude validity merely because the new purpose "benefits learners."

### 7.3. Case C — Pushing data to an ad platform

**Proposal:** send emails, progress, and behavioral segments to an ad unit to personalize campaigns.

**Initial assessment:** purpose differs substantially from certificate issuance; adds external recipients, data combination, and tracking capability; users may not expect this.

**Design and decision:** check necessity, purpose, and sharing conditions; explore not using identifiable learning data or using appropriate statistics; check basis, transparency, choice rights, contracts, retention/deletion, and processing location. **Do not deploy data transmission merely because the source table exists**. If conditions cannot be met, do not approve.

### 7.4. Case D — Providing learning scores to recruiters

**Proposal:** use learning data and predictive scores to rank external job candidates.

**Initial assessment:** far removed from learning support, potentially high impact on individual opportunities, creates source linkage and bias; new recipients. This signals needing **deep evaluation of necessity, appropriateness, rights, fairness, explanation, and automated decisions**.

**Illustrative decision:** do not allow this flow merely via granting recruiting read access to progress or a generic notice. Without suitable conditions and measures, halt or redesign.

### 7.5. Comparing the four cases

| Criterion | A: Personal chart | B: Support suggestion | C: Advertising | D: Recruiting |
| --- | --- | --- | --- | --- |
| Link to original purpose | Close | Related but new inference | More distant | Major difference |
| New data | Computed metrics | Inferred score/label | Combined profile | Evaluation scores and rankings |
| Recipients | Learner | Learner / authorized support staff | Ad partner | Recruiters |
| Consequences | Track progress | Affects support, may err | Tracking/targeting | Can impact job opportunities |
| Review focus | Scope, display, retention | Reliability, transparency, rights | Purpose, sharing, choice | Significant impact, fairness, usage conditions |

The table illustrates **factors to assess**, not legal conclusions for a live product. Final outcomes depend on facts, applicable rules, and implementation design.

## 8. Governing purposes in data architecture and APIs

A paper policy is hard to enforce if any service can query the entire data store. Reviewed purposes must become **enforceable controls**.

### 8.1. Separating roles, purposes, and data scope

To grant data usage permissions, evaluate concurrently:

- **Who** is accessing (staff, service, partner)?
- **What for** (which approved purpose)?
- **For which data** (field types, subject groups, record sets)?
- **For which action** (view, compute, label, export, share)?
- **Within what timeframe and channel**?
- **Which user/legal conditions and rights states** apply?

Role-based access control (RBAC) can combine with attributes (ABAC) and resource-scope conditions. A `purpose_id` field in an API request offers insufficient protection if clients assign it themselves; servers must verify **which purposes are permitted for the caller and data type**.

### 8.2. Illustrative specification for an approved purpose

~~~yaml
processing_purpose:
  id: learning_progress_display
  description: "Hiển thị tiến độ và kiểm tra điều kiện cấp chứng chỉ"
  owner: assigned_learning_product_owner
  status: approved_for_defined_scope
  data_categories:
    - learner_internal_id
    - course_id
    - completion_status
    - required_completion_time
  allowed_processing:
    - record_valid_completion
    - calculate_progress
    - display_to_authenticated_learner
  allowed_recipients:
    - learner
    - assigned_instructor_if_scoped_and_authorized
  excluded_without_new_review:
    - unrelated_marketing
    - external_employment_scoring
    - sensitive_attribute_inference
  retention_ref: approved_learning_progress_schedule
  rights_handling:
    correction_path: progress_correction_workflow
    deletion_review_path: learner_data_rights_workflow
  source_review:
    business_owner: assigned_learning_product_owner
    privacy_decision_ref: verified_review_record
~~~

This is a **structural template**, not an approved policy of a real system. Values must be generated or verified via governance processes. "Allowed" fields in config do not create validity if underlying assessments are incomplete.

### 8.3. Server-side enforcement check

~~~text
function authorizeProcessing(actor, dataset, action, declaredPurpose):
    actorContext = authenticateActor(actor)

    approvedScope = loadCurrentApprovedPurpose(declaredPurpose)

    if approvedScope is absent or suspended:
        return DENY_OR_REVIEW

    if not actorContext.isAllowedFor(approvedScope, action):
        return DENY

    if not dataset.fieldsAreWithin(approvedScope.allowedDataCategories):
        return DENY

    if not recipientAndSubjectConditionsHold(actorContext, dataset):
        return REVIEW

    if not applicablePrivacyChoicesAndRestrictionsHold(dataset, approvedScope):
        return DENY_OR_REVIEW

    return AUTHORIZE_MINIMAL_SCOPED_RESULT
~~~

Pseudocode only illustrates governance logic. In practice, **legal basis, user rights, and processing conditions** must be engineered into evaluated rules; they cannot be "checked" via an unverified boolean variable. Protect logs so auditing tools themselves do not create excess collection streams.

### 8.4. Controls at data transfer points

| Control point | Goal |
| --- | --- |
| **Source API** | Return only needed fields, scoped by subject/resource, check permissions per purpose. |
| **ETL/ELT jobs** | Use minimal data, record lineage and transformations, block unapproved purposes. |
| **Data warehouse** | Partition or separate tables/views by user scope and purpose; govern export permissions. |
| **Analytics/AI systems** | Record inputs, new outputs, model/version, recipients, retention, and usage limits. |
| **Partner APIs** | Field lists, purposes, recipients, sharing conditions, quotas, and revocation mechanisms. |
| **Logs, caches, exports** | Limit personal contents, manage access, retention schedules, and deletion methods. |
| **Choice management** | Valid status must propagate to relevant pipelines when that right applies. |

**Someone permitted to view data to handle support is not automatically permitted to export data for advertising**. Purpose and action must be checked at time of use, not just once at account creation.

## 9. How do new purposes affect the data lifecycle?

Purpose changes usually bring **changes in generated data, destinations, retention periods, and rights fulfillment**. Therefore, review must span the entire lifecycle.

| Stage | Questions when a new purpose arises |
| --- | --- |
| **Purpose specification** | Is the new purpose truly needed and concretely described? |
| **Collection** | Are extra fields, extra events, or new sources collected? |
| **Data generation** | Are new scores, predictions, segments, or personal profiles computed? |
| **Transparency** | Do notices and choices accurately reflect the new activity? |
| **Use** | Who can access and perform which actions under the new purpose? |
| **Sharing** | Are there new recipients, partners, processing regions, or contracts? |
| **Retention** | Does the new purpose genuinely require longer keeping; what is the suitable limit? |
| **Rectification** | Does wrong source data propagate to new outputs; where is it fixed? |
| **Deletion/restriction** | Which stores, caches, exports, partners, and inferred outputs need handling? |
| **Impact assessment** | Are there new risks to individuals and matching mitigations? |

### 9.1. Old data does not automatically shift into new purposes

A project may want to "apply the model to the entire 5-year history." Separately review using **data collected prior to the date the new purpose was defined**, especially if original notices/bases did not cover the new processing or choice rights changed.

Do not assume **changing the policy today** suffices to process all historical data. Systems must identify eligible subjects, periods, and data, then fulfill applicable obligations.

### 9.2. Do not extend retention periods using a generic purpose name

"Might use data for future research" does not create a reason for indefinite retention. Each purpose needs a retention schedule proportionate to needs and applicable duties; output data may have a different retention schedule from source data.

If a new purpose is rejected or ends, handle access rights, copies, and retention schedules tied to that purpose. Do not leave analytics warehouses holding data forever after a pipeline is disabled.

### 9.3. Data subject rights must follow the flow

Exercising rights to view, rectify, delete, restrict, object, or withdraw consent **depends on the legal framework and applicable conditions**. However, from a design viewpoint, flow maps must let teams identify:

- Which outputs use the requester's data.
- Which systems and partners received or created copies.
- Whether rights status changes require stopping jobs, updating features, recomputing inferences, or deleting outputs.
- Which valid retention exceptions must be documented and explained.

For instance, if a learner corrects miscalculated progress, a prediction score built from old data may need marking stale, recalculating, or halting use upon appropriate request.

## 10. Privacy impact assessment when changing purposes

A new activity can raise risks markedly even **without collecting any extra data fields**. Simply shifting usage from "display progress" to "decide whether learners stay in a program" changes the impact.

Consider a PIA/DPIA or updating prior assessments, especially when:

- Combining multiple personal datasets to build detailed profiles.
- Conducting frequent behavioral tracking, large-scale analytics, or sensitive data processing.
- Processing data of children or groups potentially vulnerable to harm.
- Using inference or automated decisions significantly affecting people.
- Sharing with third parties, complex transfers, or expanding recipient scope.
- Difficulty explaining activities, difficulty exercising rights, or lacking deletion capability.
- New activity causes users to lose control or diverges far from expectations at data submission.

### 10.1. What to document in the assessment

| Component | Practical content |
| --- | --- |
| **New purpose** | Concrete outcome and benefit, subjects benefiting. |
| **Necessity** | Why personal data is used and which less intrusive options were examined. |
| **Source and output data** | Data categories, sensitivity, identifiability, new predictions. |
| **Link/expectations** | Similarities/differences with initial collection and reasonable individual expectations. |
| **Recipients and systems** | Data flow map, contracts, processing regions, access permissions. |
| **Impact on individuals** | Bias, surveillance, loss of rights, disclosure, discrimination. |
| **Rights and transparency** | Notices, choices, how valid requests are responded to and resolved. |
| **Mitigations** | Field reduction, authorization, pipeline separation, time limits, monitoring. |
| **Residual risk** | Level, accountable owner, decision whether acceptable or not. |
| **Verification plan** | Testing, release, post-change reviews, and re-assessment timing. |

Whether a **PIA/DPIA is mandatory, when, and under what procedures** depends on law and context. This framework supports learning and preparing assessments, not certifying compliance for a specific activity.

## 11. Purpose change review request template

An internal form should be specific enough for authorized decision-makers to decide and dev teams to implement within scope.

~~~yaml
purpose_change_request:
  request_id: PCR-2026-017
  title: "Gợi ý hỗ trợ học tập từ tiến độ gần đây"
  requester: assigned_product_owner
  original_purpose:
    id: learning_progress_display
    description: "Hiển thị tiến độ và xác định điều kiện cấp chứng chỉ"
  proposed_purpose:
    id: optional_learning_support
    description: "Đưa ra lời mời hỗ trợ học tập có thể bỏ qua"
  data_sources:
    - completion_events
    - recent_activity_summary
  generated_data:
    - support_signal
    - model_evaluated_at
  recipients:
    - authenticated_learner
    - assigned_support_team_with_scoped_access
  decisions_triggered:
    - optional_support_suggestion
  prohibited_without_new_review:
    - learner_exclusion
    - external_marketing
    - employment_scoring
  review:
    connection_with_original_purpose: requires_assessment
    context_and_expectations: requires_assessment
    data_sensitivity: requires_assessment
    consequences: requires_assessment
    safeguards: requires_assessment
    applicable_basis: requires_legal_review
    transparency_and_rights: requires_review
    privacy_impact_assessment: determine_if_required
  data_lifecycle:
    retention: requires_approved_schedule
    correction_propagation: design_required
    deletion_path: design_required
  approval:
    status: pending
    authorized_decision_maker: to_be_assigned
    conditions: []
    evidence_reference: null
~~~

**The template is illustrative only**, not a real approval record. While fields sit in "pending" or "requires_assessment," the new pipeline is not yet considered reviewed.

### 11.1. Elements making decisions verifiable

A final decision needs at minimum:

- Identifiers of the proposal, original purpose, and new purpose.
- Data/flow version at the time of assessment.
- Evaluation criteria and rationale for acceptance, conditions, revision, or rejection.
- Authorized decision-maker, date, effective period, and attached documents.
- Permitted data fields, users, systems, and recipients within scope.
- Measures required prior to release; verification methods.
- Re-review trigger events: purpose shift, increased impact, changed sources, new sharing, discrepancies, or incidents.

Full personal documents need not be stored inside decision records if reference IDs and review outcomes suffice; **approval records must also follow minimization and retention principles**.

## 12. Common operational errors

| Error | Why is it risky? | How to handle |
| --- | --- | --- |
| **"Company data, so use it however."** | Access rights do not equal permission for every purpose. | Verify purpose, conditions, subject rights, and recipients. |
| **Renaming purpose too generically.** | "Experience analytics" can disguise ranking or surveillance. | Describe concrete actions and consequences. |
| **"Already encrypted, so no review needed."** | Encryption does not substitute for purpose suitability. | Review basis, transparency, choices, and minimization. |
| **"Got consent for all future processing."** | Unspecific scope may fail conditions and expectations. | Assess each purpose and matching valid mechanism. |
| **"Only changed dashboard, not data."** | Viewers and usage decisions may have changed. | Check purpose, recipients, and consequences even without API changes. |
| **"Approved pilot, then ran on all real data."** | Risk level and scope differ from initial conditions. | Constrain pilots; re-assess before expanding. |
| **"Updated notice without changing pipeline."** | Flows may fail to honor choices or data bounds. | Test enforcement at APIs, ETL, analytics tools, and recipients. |
| **"Old data always moves into new processing."** | Conditions at collection time may have differed. | Review retroactive scope and eligible data. |
| **"Ignoring inferred data and copies."** | New scores/labels can still be personal data needing deletion/edits. | Update data lineage, retention, and rights workflows. |
| **"One approval lasts forever."** | Models, recipients, or purposes can shift. | Scoped approvals and trigger re-reviews on change. |

## 13. Practice scenarios

### Scenario 1 — Aggregate stats for course improvement

From lesson completion events, the content team wants stats on where people drop off in each section to improve course design. Results only need sufficiently large group stats; the team does not need a list of learner names.

**Question:** What should be considered prior to processing?

**Hint:** Clarify the content-improvement purpose and its link to collection purpose; check basis, transparency, and applicable rights; see if truly aggregate data can be used and source retention limited. Do not assert all stats are anonymous, especially for very small groups.

### Scenario 2 — Marketing wants to use learning results

Marketing has read access to some reporting tables. They want to extract emails of learners who finished an advanced course to run an ad campaign from an external system.

**Question:** Is report read permission enough to deploy?

**Hint:** No. This is a new purpose and recipient requiring separate evaluation of necessity, data scope, legal basis, transparency, choices, sharing conditions, retention/deletion, and learner rights. Block the flow until conditions are met.

### Scenario 3 — Support model accidentally becomes a grading tool

Initially the "may need support" model only recommended study materials to learners. Later, management wants to use this score to exclude some people from a scholarship program.

**Question:** Is the purpose unchanged because the model didn't change?

**Hint:** No. **Consequences and actions changed substantially**. Re-evaluate the entire purpose, reliability, fairness, impact on opportunities, processing conditions, and decision-review paths. Halting or redesigning the proposal may be needed.

### Scenario 4 — Using logs to evaluate employees

Application logs were originally recorded to investigate incidents and protect the system. A manager proposes using employee system access counts to rank job performance.

**Question:** Can this be treated as an extended security function?

**Hint:** Do not assume so. Evaluating performance differs from incident investigation; logs may lack context and yield false conclusions. Examine the new purpose, expected context, accuracy, consequences, rights, transparency, and applicable basis.

### Scenario 5 — Pilot project expanded

A content-suggestion pilot with aggregate data and 100 test profiles was approved within bounded scope. The team later switches to analyzing detailed histories of every learner and sharing outputs with a new vendor.

**Question:** Is a re-review needed?

**Hint:** Yes. People scope, granularity, recipients, and impact differ from pilot terms. The old approval does not auto-expand; update the data flow map, assess legal conditions, notices, retention, safeguards, and PIA/DPIA if applicable.

## 14. Pre-purpose-change checklist

- [ ] Original purpose and notice/legal basis content are identified.
- [ ] New purpose describes **outcomes, actions, and affected people** concretely enough.
- [ ] Link to old purpose and expectations in the collection context are analyzed.
- [ ] Data categories, sensitivity, inferred data, and individual linkability are identified.
- [ ] Potential impacts, bias, discrimination, or automated decisions are evaluated.
- [ ] Lower-data or lower-impact alternatives are compared.
- [ ] Legal basis, transparency duties, consent/choices, and rights under applicable law are reviewed.
- [ ] Map of source → transformation → output → consuming systems → recipients/copies is built.
- [ ] Vendors, roles, sharing conditions, and new processing locations are assessed.
- [ ] Access permissions are defined by purpose and action, without blanket default grants.
- [ ] Retention schedules updated for source and new data; paths for rectification, deletion/restriction fit.
- [ ] PIA/DPIA or assessment update considered when risk levels change.
- [ ] Decisions, approvers, conditions, evidence, and re-review schedules are recorded.
- [ ] APIs, ETL, configs, notices, and user rights are tested prior to release.
- [ ] Purposes lacking met conditions stay pending or undeployed.

## 15. Key takeaways

**Purpose limitation** requires personal data to be processed for specified purposes aligned with applicable conditions. **A purpose change** can occur without new data fields or major code changes: merely shifting data users, recipients, or **consequences of use** suffices.

During re-review, answer: **how the new purpose links to the original purpose; what individuals can expect; how sensitive or inferred the data is; what consequences may occur; which measures truly reduce risk; which basis, transparency, and rights apply**.

In **SECURITY_DATA_PROTECTION_PRIVACY**, the **Privacy by Design** approach turns purpose decisions into concrete data scopes and controls across systems that collect, store, process, share, and delete. **Every expansion of data use needs an evidence-backed decision prior to processing, and verification mechanisms ensuring implementation does not exceed the reviewed scope.**
