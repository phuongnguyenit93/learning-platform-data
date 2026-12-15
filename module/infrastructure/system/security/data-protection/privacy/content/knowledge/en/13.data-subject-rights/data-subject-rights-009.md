# Right Not to Be Subject to Solely Automated Decisions

> **Chapter:** Data Subject Rights  
> **Module:** SECURITY_DATA_PROTECTION_PRIVACY — protecting privacy across the entire personal data lifecycle: purpose specification, collection minimization, transparent notice, exercising individual rights, sharing controls, retention, erasure, and privacy impact assessments.

## Learning Objectives

After this lesson, learners can:

1. Explain the concept of **decisions based solely on automated processing**, and the difference between automated processing, profiling, and systems **with meaningful human involvement**.
2. Identify decisions capable of producing **legal effects or similarly significant effects on individuals**, rather than assuming every automated recommendation triggers the same right.
3. Understand the reference framework on the **right not to be subject to certain solely automated decisions**, potential conditions and exceptions; avoid turning a rule from one legal system into a universal claim across all countries.
4. Design **mechanisms for human intervention, expressing one's point of view, and contesting/requesting review** when relevant rights and safeguards apply.
5. Connect rights workflows to data sources, models, decision points, notices, access rights, retention/erasure, and vendors.
6. Test whether a "human-in-the-loop" process is truly independent, competent, and empowered to alter outcomes, or merely **pro-forma rubber-stamping**.

## 1. Opening Scenario: Computer Denies Learning Opportunity

A training platform serves a large number of learners. To assist scholarship application processing, the system uses a model predicting course completion likelihood. The model outputs a score from 0 to 100 based on practice results, progress, access timestamps, and certain behavioral data.

Initial workflow:

1. Learner submits an application and completes an online assessment.
2. Software computes the model score.
3. Learners below threshold automatically receive an email: **"Ineligible for Scholarship"**.
4. Account transitions to a state blocking further enrollment for that round.
5. Accountable staff only view a summary list after emails have been sent; they hold no permission to alter or review individual cases.

A learner reports that progress data was wrong because they studied offline. Support replies: "The machine decided; no one can intervene."

This scenario raises major questions around **data subject rights, transparency, and accountability for automated decisions**. Exact rights depend on the applicable legal framework, yet by design the workflow created risk: an uncertain predictive signal directly eliminated an important opportunity without giving the individual any mechanism for review.

Using machine learning models is not inherently wrong. The issue lies in **purposes, processing conditions, consequences, degree of automation, safeguards, and accountability**.

## 2. Three Concepts to Distinguish

### 2.1. Automated Processing

**Automated processing** means data processed by software according to rules, algorithms, or models, potentially without human action at every step. Examples:

- Auto-saving completed lessons to display progress.
- Auto-filtering spam or detecting anomalies to raise alerts.
- Auto-sorting recommended lessons.
- Auto-grading multiple-choice answers against answer keys.

Automated processing **does not automatically mean** a decision within scope of the right not to be subject to solely automated decisions. Examine **how outputs are used, who makes the final call, and the impact on the individual**.

### 2.2. Profiling

**Profiling** is automated processing of data to evaluate or predict personal aspects relating to an individual, such as interests, performance, behavior, reliability, or support needs.

For example, a model infers **"learner at risk of dropping out"** from activity history. This output can be personal data when linked to an account, and may be wrong or lack context.

Not every profiling activity directly generates a significant decision. Yet profiling still requires governance under purpose, legal basis, necessity, privacy, and other relevant obligations.

### 2.3. Decisions Based Solely on Automated Processing

In a **solely automated** process, a decision affecting an individual is produced from automated processing **without meaningful human decision-making involvement**.

Examples:

- System auto-rejects applications and sends immediately effective results.
- Rule engine automatically blocks users from accessing an essential service.
- A model score automatically alters fee tiers or a significantly impactful benefit.

If staff merely stamp "Approved" **lacking ability to evaluate independently, inspect context, or alter outcomes**, human presence does not necessarily make the process meaningfully human-reviewed.

### 2.4. Comparison Table

| Scenario | Automated processing? | Profiling involved? | Solely automated decision with significant impact? |
| --- | --- | --- | --- |
| System saves completed lesson | Yes | Usually no | Usually no |
| Learning page suggests a review lesson user can ignore | Yes | Possibly | Usually no, check context |
| Model predicts support needs, shown only to advisors to weigh | Yes | Yes | Depends on whether advisors meaningfully assess and make final call |
| System auto-rejects scholarships on model score with no human review | Yes | Possibly | Likely requires close evaluation |
| System auto-calculates varying service fees per personal profile | Yes | Possibly | Depends on impact severity and legal scope |
| Fraud alert algorithm; authorized person investigates before deciding | Yes | Possibly | Must inspect quality of human review, not just diagram |

This table is a **risk-triage tool for discussion**, not a legal ruling for individual cases. Impact levels and right applicability must be verified against specific laws and facts.

## 3. How Is the Right Understood in a Typical Legal Framework?

A widely known reference framework is **Article 22 of the EU General Data Protection Regulation (GDPR)**. Within GDPR scope, this article addresses the right not to be subject to **a decision based solely on automated processing, including profiling, which produces legal effects or similarly significant effects on the individual**, alongside specific exceptions and safeguards.

Three conditions must be analyzed **together**:

1. There is **a decision** about an individual, not merely an unused internal calculation.
2. The decision is **based solely on automated processing**, judged by the reality of the entire process.
3. The decision produces **legal effects or similarly significant effects** on the individual.

**Do not overgeneralize:** "In every country, individuals always have the right to reject every algorithm" or "a chatbot making suggestions is prohibited." Such claims misrepresent the thresholds and conditions of the reference framework.

### 3.1. What Are Legal Effects?

Legal effects may concern creating, altering, or affecting an individual's legal status or legal rights/obligations in specific circumstances.

A training example would be an automated decision stripping a learner's right to join a program under valid legal terms. Not every UI change should be called a legal effect.

### 3.2. What Are Similarly Significant Effects?

Even without a narrow legal effect, a decision may strongly impact someone's circumstances, behavior, choices, or opportunities. Examples to evaluate:

- Being denied or losing access to employment, education, finance, or essential services.
- Fee levels or access terms changing significantly.
- Decisions causing profound or lasting impact on an individual.
- Situations where vulnerable people suffer heavier consequences from identical processing.

**"Significant" cannot be inferred from technology type alone.** A practice-lesson suggestion normally carries different weight than auto-excluding candidates from scholarships; yet even a recommender can become significant if used to restrict opportunities users cannot bypass.

### 3.3. Inspecting the Entire Decision Chain

One model may output only a score while another system uses that score to decide. Evaluate **who generates the score, who relies on it, how strongly decisions depend on it, and who has real review opportunities**.

Labeling it "only an advisory tool" fails if the score practically dictates final eligibility. Likewise, outsourcing scoring to a vendor does not remove responsibility to examine workflows and individual rights.

## 4. Exceptions and Safeguards: Do Not Claim the Right Is Absolute

Where **GDPR Article 22** applies, decisions within Article 22(1) may be permitted under Article 22(2), such as when:

1. Necessary for entering into, or performance of, a contract between the individual and data controller.
2. Authorized by Union or Member State law applicable to the controller, laying down suitable measures to safeguard rights, freedoms, and legitimate interests.
3. Based on the individual's **explicit consent** under corresponding conditions.

**These are not three automatic exemptions.** "Necessary" must be demonstrated in context; a self-written contract clause does not make automation necessary. A checkbox does not automatically ensure valid explicit consent. Legal authorization exceptions must check exact statutes and required safeguards.

Under GDPR Article 22(3)'s structure, in cases (a) and (c) of paragraph 2, the controller must implement suitable measures, including at least **the right to obtain human intervention, express one's point of view, and contest the decision**. For law-based cases under (2)(b), safeguards follow requirements of the authorizing law.

For **special categories of personal data** within GDPR Article 22(4) and related provisions, additional limits and conditions apply. Never assume ordinary consent or a general basis always suffices.

### 4.1. Reading Exceptions Properly

| Question | Why does it matter? |
| --- | --- |
| Which law applies to the processor and individual? | Avoids importing one region's rules onto every system |
| Does the decision cross the "solely automated + significant impact" threshold? | Avoids mistaking every algorithm for a restricted decision |
| If threshold crossed, which permitted ground genuinely applies? | Never substitute "legitimate business" for concrete legal conditions |
| Are special data categories or heightened protections involved? | Conditions may be far stricter |
| Which safeguards must be implemented? | A valid ground does not waive related rights and protections |
| Are there new data, purposes, or recipients? | Real-world changes may require reassessment |

**Legal note:** this explains a reference framework, not legal advice. Rules on rights, exceptions, deadlines, and procedures vary by legal system, time, and context. For Vietnam or elsewhere, verify current statutes, guidance, and relevant sectors before making commitments.

## 5. When Is "Human in the Loop" Meaningful Involvement?

A human box on a flowchart does not automatically turn a decision into human-reviewed. Verify **actual authority, information, and operation**.

### 5.1. Five Signs of Meaningful Review

1. **Involved before the decision takes effect**, where needed so it is not solely automated, or via intervention workflows aligned with applicable rights and safeguards.
2. **Able to understand** input data, meaning of predictive scores, model limits, and personal context.
3. **Given appropriate evidence** and sufficient time to evaluate, never pressured into bulk approvals.
4. **Holds actual authority** to uphold, modify, overturn, or escalate a decision.
5. **Exercises independent judgment**, able to explain reasoning rather than blindly following machine suggestions.

Distinguish two workflows:

- **Human decides substantively prior to final decision:** may alter whether the process is "solely automated", depending on reality.
- **Automated decision already took effect and user requests review afterward:** this mechanism may serve as a safeguard or related right, yet **does not prove** the initial decision wasn't solely automated.

### 5.2. "Rubber-Stamping" — Pro-Forma Approval

Suppose a dashboard displays thousands of applications with only an **Approve All** button; reviewers cannot see source data, cannot override models, and are KPI-scored on approval throughput. A human is present yet exercises no **independent judgment**.

Signals to inspect:

| Signal | Risk |
| --- | --- |
| Near-100% agreement with suggestions | May indicate blindly following the model; do not conclude from metric alone |
| Reviewer cannot view grounds | Difficult to check accuracy and context |
| No control to alter outcome | Lacks real intervention authority |
| No evaluation time or guidelines | Encourages habitual approvals |
| System sends rejection emails before review | Decision already took effect in automated step |
| No logging of reasons to amend/reject | Hard to audit and improve |

Do not set rigid quotas like "overturn at least 5% to prove human review". Meaningful review is proven through **capability and practice of case-by-case evaluation**, not mechanical override rates.

### 5.3. Transparency for Assigned Reviewers

Review staff must understand:

- Permitted purposes of the model and **prohibited uses**.
- Which inputs can be wrong, delayed, or missing.
- Meaning of scores, thresholds, false positives/negatives, and confidence.
- How to verify alternative evidence and consider learner context.
- Data viewing permissions and privacy safeguards.
- How to log independent conclusions and when to escalate.

Training only "if model returns RED, reject" is not independent-review training.

## 6. Workflow for Exercising Rights and Reviewing Decisions

When an individual believes they are impacted by an automated decision, organizations need ways to **intake, triage, verify, resolve, and respond** within applicable rights scope.

### 6.1. Workflow Diagram

~~~~mermaid
flowchart TD
    A[Individual requests explanation / review] --> B[Intake via suitable channel]
    B --> C[Verify requester proportionately]
    C --> D[Identify decision, version, impact]
    D --> E{Within scope of right / request?}
    E -->|Unclear| F[Assess legal and factual scope]
    F --> E
    E -->|Outside scope| G[Explain scope and other relevant rights]
    E -->|Within scope / action needed| H[Temporarily protect state if appropriate]
    H --> I[Independent assessment by authorized human]
    I --> J[Receive viewpoint and extra evidence]
    J --> K[Uphold / amend / overturn / escalate decision]
    K --> L[Sync outcome to related systems]
    L --> M[Respond and record minimally]
~~~~

Not every request follows this exact diagram; deadlines, sequence, exceptions, and notice duties vary by legal framework. This is a **reference design workflow**, not a fixed statutory timeline.

### 6.2. Classifying Requests Accurately

A message **"The system flagged me ineligible"** may touch multiple rights or tasks:

| Request content | Flow to inspect |
| --- | --- |
| "I want to know what data the decision used." | Transparency, access to info, appropriate explanation |
| "My lesson status was recorded wrong." | Check accuracy, rectify data, recompute results when needed |
| "I want an authorized person to review." | Classify automated-decision rights/safeguards |
| "I object to using data this way." | Assess objection or restriction rights per basis and applicable law |
| "I withdrew consent for purpose X." | Inspect consent-based activities and withdrawal impact |
| "I want related info deleted." | Check erasure conditions, scope, exceptions, and data locations |

Requests may be **handled in coordination**, never forcing individuals to know statutory citations or exact terms first to receive assistance.

### 6.3. Identity Verification Without Over-Collection

Organizations must prevent leaking outcomes or dossiers to unauthorized requesters. However, avoid demanding sensitive ID documents by default for every simple question.

Verification should be **proportionate to risk and existing info**, using secure account channels where suitable, governing verification data, and avoiding unneeded copies.

### 6.4. Substantive Responses

An answer stating only "the system processed accurately per algorithm" fails to tell learners what happened. Depending on rights and context, replies may need to:

- Identify the decision and impact.
- Describe relevant data categories and factors meaningfully.
- State whether any source data was corrected or supplemented.
- Present the substantive review outcome and changes made.
- Explain limits, exceptions, or next steps per relevant workflow.

Do not assume full source code, trade secrets, or others' data must be disclosed. Information limits must be weighed against applicable duties and rights, never using "secret model" as an excuse to avoid all needed explanation.

## 7. Privacy by Design: Reducing Risk Before Decisions Are Made

Exercising rights should not merely be handling complaints after harm occurs. Designing upfront reduces unnecessary solely automated consequential decisions.

### 7.1. Questions Before Automating

1. **Purpose:** why make this decision and which purposes are permitted?
2. **Necessity:** can the model suggest support without auto-denying benefits?
3. **Data:** sources, fields, accuracy, sensitivity, and inferred data?
4. **Consequences:** lost opportunities, service restrictions, lasting effects, or vulnerable groups?
5. **Basis & conditions:** are processing and decision-making permitted under applicable law?
6. **Human involvement:** is independent review prior to decision needed and feasible?
7. **Transparency:** do individuals know the level of automation and how outputs affect them?
8. **Feedback paths:** how to flag wrong data, state viewpoints, and request review?
9. **Retention:** how are inputs, scores, logs, queues, exports, and model artifacts governed?
10. **Monitoring:** who tracks impact, errors, and misuse?

### 7.2. Architectural Changes to Reduce Risk

**Initial design:**

~~~~mermaid
flowchart LR
    A[Learner profile] --> B[Model computes score]
    B --> C{Below threshold?}
    C -->|Yes| D[Auto-reject scholarship]
    C -->|No| E[Auto-accept]
    D --> F[Email / change account state]
    E --> F
~~~~

**Design with control gate before final decision:**

~~~~mermaid
flowchart TD
    A[Learner profile] --> B[Validate data and purpose]
    B --> C[Model suggestion / alert]
    C --> D[Review dossier with suitable evidence]
    D --> E[Authorized person assesses independently]
    E --> F{Grounded decision}
    F -->|Accept| G[Notify outcome]
    F -->|Request more info| H[Collect needed info per workflow]
    H --> E
    F -->|Reject| I[Notify reasons and review channel]
    G --> J[Log / control lifecycle]
    I --> J
~~~~

The second diagram **does not by itself prove compliance**. Verify authority, review time, data quality, legal conditions, and real outcomes; a reviewer unable to diverge from the model remains pro-forma.

### 7.3. Limiting Data and Access Permissions

To decide scholarship eligibility, systems must not blindly read all logs, locations, private messages, and personal life details simply because they might correlate with grades. Select **necessary and proportionate fields**, scope access by purpose, and weigh impacts of proxy features.

Staff permission to view applications for review **does not automatically authorize** bulk-downloading learner data or feeding scores to marketing.

## 8. Technical Architecture: Separating Prediction from Effective Decisions

A key engineering choice is separating **prediction** (model signal) from **decision** (final impactful action). This separation eases governing purpose, accountability, permissions, and review mechanisms.

### 8.1. Reference Components

| Component | Responsibility | Controls to include |
| --- | --- | --- |
| **Data sources** | Store reliable progress/profiles | Quality checks, edit rights, change history |
| **Feature pipeline** | Build purpose-scoped features | Minimization, provenance, versions, latency |
| **Model service** | Produce predictive signals | Caller limits, explainability bounds, model version |
| **Decision service** | Control what executes | Purpose policies, thresholds, conditions, human review |
| **Human review workspace** | Present suitable evidence to reviewers | Independent access, evidence, override capability, audit |
| **Rights request service** | Intake related requests | Proportionate verification, triage, tracking, legal deadlines |
| **Notification service** | Communicate results and rights channels | Never send decisions before required approval gates |
| **Audit / evidence store** | Store necessary operational evidence | Limit PII, permissions, and retention |

### 8.2. Illustrative Policy Template

~~~~yaml
decision_policy:
  id: scholarship_eligibility
  version: draft-v1
  purpose: assess_scholarship_application
  model_role: advisory_signal_only
  prohibited_uses:
    - publish_risk_score
    - target_unrelated_marketing
    - auto_reject_without_required_review
  final_action:
    requires_independent_reviewer: true
    reviewer_must_have_override_authority: true
    applicant_feedback_channel: required
  data_constraints:
    minimize_features: true
    source_correction_workflow: required
  checks:
    legal_basis_and_automated_decision_assessment: pending
    rights_safeguards_review: pending
    impact_assessment: pending
    retention_review: pending
    runtime_verification: pending
  publication_status: draft_not_approved
~~~~

This is a **governance template**, neither off-the-shelf software config nor proof a system complies with law. Items marked `pending` must be verified before release.

### 8.3. Pseudocode Preventing Models from Directly Executing Rejections

~~~~python
def assess_application(application_ref, actor_context):
    application = trusted_application_store.load(application_ref)
    features = approved_feature_service.get_for_purpose(
        application=application,
        purpose="assess_scholarship_application",
    )

    prediction = model_service.predict(features)

    # Score is recorded as a signal, never auto-revoking benefits.
    case = review_queue.create(
        application_ref=application_ref,
        model_version=prediction.model_version,
        suggested_signal=prediction.signal,
        evidence_refs=features.source_refs,
    )

    # Do not send rejection email or alter final status yet.
    return {"status": "awaiting_meaningful_review",
            "review_case_ref": case.reference}


def finalize_after_review(review_case_ref, reviewer, decision):
    case = review_queue.load(review_case_ref)
    assert_authorized_independent_reviewer(reviewer, case)
    assert_recorded_reasoning_and_evidence(decision)

    final = decision_service.commit_after_review(case, decision)
    notification_service.send_result_with_relevant_information(final)
    return final
~~~~

This is **conceptual pseudocode**, not production-ready code. Real systems require legal evaluation, data protection, concurrency handling, permissions, error controls, role checks, auditing, anti-fraud, and decision-amendment flows.

## 9. Transparency and Explainability to Individuals

If a system runs automated workflows affecting users, understandable info must be provided per obligations and context:

- Which processing activities involve automation, and what is the **decision or impact**?
- Which data categories or signals inform the decision?
- Where do humans evaluate in the process—before or after the decision?
- What core logic factors and model limits can be explained meaningfully?
- How can users contact, add info, correct data, or request review?
- To whom is info shared, and for what retention period/criteria?

Within GDPR scope, certain info and access duties around automated decision-making sit in provisions like Articles 13, 14, and 15; read alongside current scope, conditions, and interpretations, **never assuming algorithm source code must always be released**.

### 9.1. Example of Insufficient Transparency

> "Your application was rejected due to a low AI score. The result is final."

This omits purpose, data categories, impact scope, and feedback channels. Claiming "final" may conflict with applicable rights or safeguards.

### 9.2. Example of Transparent Information Supporting Review

> "Your application was evaluated through a scholarship review workflow. The system uses a predictive signal from learning data to assist review; this signal may not fully reflect your circumstances. You can learn how to submit additional information or request review by an authorized person via our published channel."

This text is **appropriate only if it matches the real workflow**. If machines auto-reject without human evaluation, never write "to assist review" to mask automation. Where other specific notice duties apply, provide full details within applicable scope.

### 9.3. Explanation Is Not Post-Hoc Rationalization

A machine learning model may weigh dozens of correlated variables and a cutoff threshold. Saying "you were rejected for lack of effort" may be pure guesswork by the writer rather than a truthful explanation.

Distinguish:

- **Observed data:** certain lessons lack completed status.
- **Inference:** model predicts support likelihood.
- **Decision:** application accepted, rejected, or asked for info.
- **Human rationale:** independent assessment against permitted criteria.

Correlation between late-night logins and grades does not prove late-night logins **caused** poor learning. Never use notices to attribute personal traits or motives.

## 10. Managing Data and Copies During Reviews

Final decisions rarely live solely in the primary profile table. Copies exist in:

- Progress tables, practice results, and imported data.
- Feature stores, training sets, or analytics datasets.
- Model outputs, decision logs, eligibility status tables.
- Recommendation caches, search indices, or instructor reports.
- Message queues, retries, dead-letter queues, and event histories.
- Notification emails, CSV exports, BI, and vendor stores.
- Backups and recovery snapshots.

When a learner submits corrected data, review **which copies need recomputation, invalidation, recall, or usage restriction**, not just updating one profile field.

### 10.1. Preventing Decision Resurrection

Suppose a reviewer restored a learner's eligibility, yet a consumer replays an old **"low model score"** event and flips the status back to **REJECTED**.

Design measures may include:

1. Separating **ModelScoreComputed** events from **FinalDecisionCommitted** events.
2. Allowing only the decision service to modify effective statuses per policy.
3. Storing decision versions and validity, blocking older events from overwriting newer decisions.
4. Defining how caches, reports, and recipients sync when outcomes are overturned.
5. Testing replays, retries, backup restores, and race conditions using test data.

Full dossiers need not be kept forever to prevent resurrection. Minimal integrity state must also carry appropriate purpose, access permissions, and retention limits.

### 10.2. Audits Are Useful Yet Must Not Create New Risk

An audit log may include: case ID, decision ID, participating actor, model/policy version, status, timestamp, and high-level reason category. Avoid dumping free-form texts, sensitive data, or full feature vectors into logs by default.

~~~~json
{
  "event": "decision_review_completed",
  "case_ref": "case-example-014",
  "decision_ref": "decision-example-07",
  "reviewer_ref": "reviewer-example-2",
  "policy_version": "review-policy-v2",
  "model_version": "model-v4",
  "outcome": "amended",
  "reason_category": "source_data_corrected",
  "recorded_at": "2026-11-30T09:00:00+07:00"
}
~~~~

Reference IDs can still link to individuals, so this is **not anonymous data**. Logs must be protected, kept strictly at needed evidentiary levels, and handled per applicable obligations.

## 11. Assessing Bias and Process Impact

Harm arises not only from hacked models. Automated decisions can cause harm via **inaccurate data, flawed labels, proxies for sensitive traits, arbitrary thresholds, or purpose misuse**.

### 11.1. Example of Misleading Accuracy

Suppose among 1,000 learners, 50 genuinely need support per ground-truth labels. A model predicting **nobody needs support** hits 95% accuracy yet misses all 50 cases.

Therefore evaluations should consider:

| Metric / check | Question |
| --- | --- |
| **Precision** | Among flagged cases, how many match verified labels? |
| **Recall** | Among those truly needing detection, how many were caught? |
| **False positive** | Who might be wrongly rejected or mislabeled? |
| **False negative** | Who might miss out on support opportunities? |
| **Calibration** | Are probability scores calibrated to reflect actual frequencies? |
| **Subgroup performance** | Do results vary significantly across user groups or usage conditions? |
| **Data drift** | Does live data diverge from training data, degrading performance? |
| **Ground-truth labels** | Are definitions of "success" and "risk" reasonable without baking in bias? |

A score of **80/100** does not automatically mean "80% certain the learner will fail". Meaning depends on score definition, calibration, data, and purpose.

### 11.2. Affected Individuals Must Be Seen in Context

A learner logging in infrequently may study offline, work shifts, or face connectivity issues. Using login hours, device types, or geographic regions can act as proxies for personal circumstances.

Assess such features for **necessity, fairness, and accuracy** before letting them impact benefits. "Not collecting sensitive fields" does not by itself prove a model causes no adverse effects on protected groups.

## 12. Legal Issues and Impact Assessments

In systems performing consequential automated decisions, privacy impact assessments (PIA/DPIA where appropriate) should examine both **the data lifecycle and review rights**.

| Aspect | Question | Potential docs / evidence |
| --- | --- | --- |
| Purpose | What purpose does the decision serve; is it reused later? | Purpose catalog, access policies |
| Legal scope | Which laws and conditions govern the activity and decision? | Vetted legal assessment |
| Automation level | Do humans intervene pre-decision, and is it substantive? | Workflow specs, reviewer permissions, tests |
| Impact level | Legal or similarly significant effects on opportunities, rights, or circumstances? | Impact analysis by audience |
| Data | Sources, sensitivity, proxy features, correction rights? | Data map, data card, schemas |
| Model | Labels, metrics, error rates, subgroup performance, limits? | Model card, evaluation reports |
| Transparency | What do users know, when, and whom can they ask? | Notices and comprehension tests |
| Safeguards | How to intervene, share views, contest, and restore benefits? | Test scenarios, request handling records |
| Recipients | Who sees scores and decisions; are vendors involved? | Access controls, contracts, dataflows |
| Retention / deletion | How are logs, inputs, outputs, and copies kept/deleted? | Retention, cache/replay/backup checks |
| Residual risk | Who owns accountability and when is re-evaluation triggered? | Approvals, monitoring, review schedule |

### 12.1. Do Not Use a DPIA as a Rubber Stamp

Having a PIA/DPIA report does not automatically certify every decision as permitted. Verify **recommendations were implemented and tested**, residual risks are owned responsibly, and assessments update whenever purposes or systems change.

### 12.2. Changes That Should Trigger Review

- Shifting purpose from content recommendations to scholarship decisions or account suspension.
- Changing automated decision thresholds.
- Adding sensitive data, features, or external sources.
- Changing AI vendors or score recipients.
- Removing human approval steps to speed processing.
- Changing rights, appeal workflows, or retention periods.
- Changes in laws, guidance, or covered target audiences.

## 13. End-to-End Case Study: Scholarship Review on an Online Platform

### 13.1. Initial System

A scholarship program receives 3,000 applications. The data team builds a model from prior years using completed lessons, practice scores, inactive days, and device type to predict course completion likelihood.

System flow:

| Step | Current state | Issue |
| --- | --- | --- |
| Intake application | Collects registration info, tests, and telemetry | Must clarify which data is actually needed for scholarships |
| Compute score | Model outputs 0–100 | Unverified reliability, provenance, and proxies |
| Decide | Score < 60 auto-sets status `REJECTED` | Likely a solely automated decision with significant impact |
| Notify | Email says "failed AI standards" | Fails to explain score meaning, rights, and feedback paths |
| Reviewer | Sees only end-of-day total application count | No meaningful intervention |
| Storage | Scores exported to BI and queued events | Risk stale versions affect decisions post-correction |

### 13.2. Questions to Resolve Before Release

**Legal and business questions:**

- What consequences does scholarship eligibility have on individuals under which legal jurisdictions?
- Does the decision meet thresholds for automated-decision rights or similar duties?
- What are the legal basis/conditions, purpose, and corresponding safeguards?
- Are sensitive data or proxies present?
- Was using interaction history for scholarship decisions properly specified and disclosed?

**Technical questions:**

- Is the score a calibrated probability or merely a ranking metric?
- Could delayed-sync profiles be falsely marked as lacking progress?
- Can learners fix data or submit offline study evidence?
- Could consumers, caches, or reporting tables reapply old thresholds after a reviewer amends an outcome?
- Does any vendor store inputs, outputs, or reuse data for model training?

### 13.3. Improved Design

**Step 1 — Reduce data scope:** review necessary features; drop device type rather than keeping it just because telemetry captures it. Verify progress accuracy.

**Step 2 — Change model purpose:** use scores as **review-assistance signals** rather than auto-rejection, where business and legal assessment choose that approach. Communicate purpose and consequences accurately.

**Step 3 — Meaningful human review:** reviewers view suitable evidence, hold authority, time, and independent-assessment guidelines; can amend/overturn suggestions.

**Step 4 — Feedback workflow:** learners can easily find where to submit extra evidence, request decision review, and exercise rights per applicable conditions.

**Step 5 — Separate model and decision:** only final decision events emitted by authorized services alter application status.

**Step 6 — Lifecycle governance:** sync outcomes post-rectification, bound recipients, govern logs, queues, caches, data warehouses, and retention properly.

**Step 7 — Monitor and re-evaluate:** measure error rates, reliability, overturned decisions, appeals, feature drift, and impacts across learner groups.

### 13.4. Distinguishing Three Possible Outcomes

| Handling outcome | What happens next? | Risk to check |
| --- | --- | --- |
| Model flags alert, reviewer hasn't decided | Route dossier to reviewer and gather relevant info | Alert must not be treated as effective rejection |
| Reviewer finds basis to accept | Update final status via valid authority | Block stale score events from overwriting |
| Reviewer rejects after independent check | Communicate outcome and feedback channel per workflow | Grounded explanation preserving relevant rights |

A **human-reviewed** design must still be tested in substance, never assumed from feature names.

### 13.5. Acceptance Criteria

1. Model cannot directly execute final actions where policy mandates independent review.
2. Reviewers genuinely access needed evidence, hold override authority, and follow accountability trails.
3. System accepts wrong-data requests, reviews, responds, and updates outcomes per applicable rights.
4. Notices distinguish **predictive signals** from **effective decisions**, avoiding characterizing scores as personal character judgments.
5. Data used for scholarships never silently shifts into marketing.
6. All components receiving outputs are inventoried, access-controlled, and retention-governed.
7. Replays, retries, caches, and restores cannot revert amended decisions outside permitted workflows.
8. Risk assessments and legal duties are verified before release.

## 14. Testing Rights and Review Workflows

Testing goes beyond checking whether the UI renders a "Request review" button. Verify **handlers, permissions, real effects, and copies**.

| Scenario | Expected result | What it proves |
| --- | --- | --- |
| Low model score without reviewer yet | Does not move to final rejected state when policy requires human review | Signals do not auto-become decisions |
| Reviewer lacks permission to see grounds | System refuses to treat review step as validly completed | Assessment needs suitable info |
| Reviewer holds evidence to overturn suggestion | Can record different decision and trigger corresponding action | Real intervention authority |
| Learner profile has wrong progress | Allows data correction flow and recomputation when needed | Ability to fix input errors |
| Learner submits review request | Request received, classified, and handled per applicable rights/conditions | Rights workflow operates |
| Another customer tries viewing feedback dossier | Access denied | Data protection inside rights workflows |
| Consumer replays stale score after outcome change | Does not overwrite valid final decision | Anti-decision-resurrection |
| Marketing account tries exporting score list | Denied if outside purpose/permissions | Secondary-use bounds |
| Model updates version while notice describes old data | Triggers review before deploying relevant changes | Syncs transparency and reality |
| Someone bulk-approves without inspecting dossiers | Flagged as risk; workflow audited beyond mere user ID presence | Anti-rubber-stamping |

### 14.1. Post-Test Questions

- **At what exact point** does a decision take effect—before or after authorized human evaluation?
- Are learners properly informed and given a **channel to share viewpoints and evidence**?
- Does the workflow genuinely change real outcomes when reviewers disagree with models?
- Are override rates, errors, and complaints analyzed without over-collecting data?
- Do overturned decisions linger in caches/BI/reports causing others to act on stale results?
- Is an owner assigned to trigger reviews when changing models, policies, thresholds, or vendors?

## 15. Common Misconceptions

**"Every AI suggestion violates the right not to be subject to solely automated decisions."**  
False. Assess whether there is a decision, degree of sole automation, and effects under the applicable framework. Low-impact activities still carry other privacy duties.

**"Just having one human click Approve means it's no longer solely automated."**  
Not guaranteed. Examine whether that person has information, competence, override power, and independent judgment, or merely follows the machine.

**"Staff reviewing an end-of-day list counts as pre-decision involvement."**  
No. If decisions were already sent and took effect, post-hoc audits are a separate step and do not change the nature of initial decision-making.

**"Vendor scores are not our decisions."**  
Assess how scores operate inside the decision chain. Outsourcing scoring does not strip accountable parties of their duties.

**"Creating an account gives explicit consent to all automated decisions."**  
No. Consent conditions and applicable exceptions must be evaluated separately; never infer from mere service usage.

**"Avoiding sensitive fields guarantees the model cannot discriminate."**  
Proxy variables, biased labels, imbalanced training data, or output usage can still cause adverse impacts.

**"95% accuracy is good enough to auto-reject every case."**  
No. Aggregate metrics miss severe errors, necessity, legal bases, and individual rights.

**"Offering an appeals channel lets systems automate any decision freely."**  
No. Appeal or review channels do not substitute for valid legal grounds and mandatory safeguards.

**"Deleting scores from the final table erases every trace."**  
Scores may persist in feature stores, queues, caches, reports, logs, exports, and backups with separate lifecycles.

**"Explaining a decision means publishing the entire source code."**  
Disclosure duties follow legal scope and rights; useful explanation does not automatically require exposing every technical detail or others' data.

## 16. Practical Exercise

An online admissions app has these components:

1. Registration form and transcripts submitted by applicants.
2. Activity logs, device data, and login timestamps recorded by the system.
3. A model predicting **"program completion likelihood"**.
4. An API automatically setting applications to **REJECTED** if scores fall below threshold.
5. Managers viewing dashboards after results are sent, with no edit rights.
6. An external AI service provider sent certain input fields for processing.
7. Score summary tables exported to the marketing team to promote other programs.
8. Applicants can email complaints yet typically receive "cannot intervene" replies.

### Tasks

1. Demarcate boundaries between **automated processing, profiling, scoring, and final decisions**.
2. Explain why managers viewing dashboards **post-decision** does not make decisions meaningfully human-involved.
3. Analyze which factors can make rejections produce legal or similarly significant effects, and why applicable law must be verified.
4. List **legal questions** needing answers before invoking an exception permitting decisions within GDPR Article 22 scope (where applicable).
5. Propose a workflow accepting viewpoints and additional evidence, enabling authorized persons to review and amend outcomes where appropriate.
6. Point out potential **proxy data** and copy locations needing inventory when fixing data or overturning decisions.
7. Propose five functional/privacy test cases proving users receive substantive protection.
8. Rewrite the notice **"AI evaluated accurately so you have no right to feedback"** into clear wording without promising unverified rights or deadlines.

<details>
<summary>Reference Hints</summary>

- The model processes data to produce scores; the API switching status to REJECTED generates the decision. Without independent pre-decision evaluation, consider whether the decision is solely automated.
- Managers viewing dashboards post-result is not pre-decision involvement. Lacking view-and-edit authority means lacking final judgment power.
- Rejection can cost educational opportunities and cause significant effects; right/exception conditions depend on legal scope, program nature, and real impact.
- Determine legal framework, Article 22 thresholds, legal basis, permitted exceptions if any, special data, safeguards, transparency, and related rights. Never assume one checkbox satisfies explicit consent.
- Separate model service and decision service; hold applications in pending-review status, grant reviewers access to needed evidence, hear applicants, amend or reject suggestions, log decisions, and update related systems.
- Device types, login hours, and locations can act as proxies for personal circumstances. Check databases, feature stores, model logs, event queues, caches, BI, export files, notification emails, vendors, and backups.
- Tests may cover blocking auto-rejects, reviewers actually amending outcomes, intake of requests, denying unauthorized access, preventing stale score replays from overwriting, and checking model/notice alignment.
- A cautious draft: "Applications are evaluated through a process utilizing data analytics tools. We provide information on how results are used and channels to submit related requests; review availability and specific rights depend on applicable regulations and conditions." Publish only if accurately describing the live system.

</details>

## 17. Checklist for Product, Engineering, and Privacy Teams

Before launching decision workflows using personal data:

- [ ] Decision **purpose** defined specifically and isolated from unrelated secondary uses.
- [ ] Distinguished **scoring, profiling, suggestions, and effective decisions**.
- [ ] Assessed whether decisions are **solely automated** or have meaningful human involvement.
- [ ] Identified **legal effects or similarly significant impacts** in specific context.
- [ ] Verified **applicable legal framework**, right conditions, exceptions, and safeguards without overgeneralizing globally.
- [ ] Reviewed sensitive data and **proxy features**, data quality, bias, and necessity.
- [ ] Where human involvement is required, reviewers hold **information, time, competence, and authority to alter decisions**.
- [ ] Never dispatch **final decisions** before required approval steps in design complete.
- [ ] Data subjects accurately informed about **automation degree and impact**, not just "AI used".
- [ ] Channels exist to receive and handle **viewpoints, wrong data, feedback, or review requests** per applicable rights/conditions.
- [ ] Rights channels **actually work**, not merely placeholder addresses or buttons in docs.
- [ ] Requester verification is **proportionate**, avoiding leaking others' records or collecting excess IDs.
- [ ] Policy separates **model outputs** and **final decisions**, controlling services permitted to change statuses.
- [ ] Model/decision versions, source data, and rationale categories governed **sufficiently for auditing** with minimal logs.
- [ ] Caches, queues, retries/DLQs, data warehouses, reports, exports, backups, and recipients included in data maps.
- [ ] Tested **data correction, decision reversal, sync, and replays**, preventing stale decisions from reapplying.
- [ ] Evaluated **precision, recall, subgroup errors, calibration, and drift** against impacts, not accuracy alone.
- [ ] Conducted privacy impact assessments and PIA/DPIA duties where appropriate; dossiers have owners and residual risk tracking.
- [ ] Score consumers trained on **model limits, thresholds, and permitted purposes**.
- [ ] Review triggers defined upon changes to **purposes, thresholds, data, models, vendors, recipients, rights, or laws**.

## 18. Key Terms to Remember

| Term | Brief meaning |
| --- | --- |
| **Automated processing** | Processing data via software, rules, or automated models |
| **Profiling** | Evaluating or predicting aspects relating to an individual via automated processing |
| **Solely automated decision-making** | Making decisions solely from automated processing without meaningful human decision involvement |
| **Legal effect / similarly significant effect** | Legal consequences or comparably significant impact assessed by scope and context |
| **Meaningful human involvement** | Involvement with competence, information, authority, and independent judgment |
| **Rubber-stamping** | Pro-forma approval where humans automatically accept machine outputs |
| **Explicit consent** | Explicit consent meeting relevant legal conditions; not any arbitrary checkbox |
| **Safeguards** | Measures protecting individual rights, freedoms, and interests per applicable requirements |
| **Right to contest / human intervention** | Capabilities to dispute results and request human intervention where guaranteed by applicable law/conditions |
| **Prediction / decision** | Model signal / effective decision action |
| **Model card / data card** | Documentation of purpose, origin, limits, evaluations, and accountability of models/data |
| **Decision lineage** | Ability to trace back data, models, policies, reviewers, and final actions |
| **Decision resurrection** | Old decisions reapplied from events, caches, or copies after being amended/overturned |
| **PIA / DPIA** | Privacy / data protection impact and risk assessment in applicable contexts |
| **Privacy by Design** | Embedding rights controls, transparency, and individual protections into design upfront |

**Remember:** the right not to be subject to certain **solely automated decisions** does not ban all algorithms. Examine **what impact the decision creates, whether humans are meaningfully involved, which rules apply, and which safeguards must run**. A system respecting individual rights must explain appropriately, accept viewpoints, fix wrong data, and alter decisions when warranted—never merely slap a "human-checked" label onto a workflow that cannot actually intervene.

### Reference Materials

- [GDPR — Regulation (EU) 2016/679](https://eur-lex.europa.eu/eli/reg/2016/679/oj) — especially Article 22, and related provisions on transparency, information access, and processing conditions. Applies only where relevant scope is met.
- [European Data Protection Board (EDPB)](https://www.edpb.europa.eu/) — guidance and interpretations on data protection, including profiling and automated decisions; verify version and validity before use.
- [NIST AI Risk Management Framework](https://www.nist.gov/itl/ai-risk-management-framework) — evaluating risk, performance, impact, and accountability for AI systems.
- [NIST Privacy Framework](https://www.nist.gov/privacy-framework) — managing privacy risks from design through operations.
- [OECD AI Principles](https://oecd.ai/en/ai-principles) — principles for trustworthy AI, transparency, explainability, and accountability.

> **Application note:** this article provides technical knowledge and privacy governance guidance, not legal advice for specific cases. Concepts, thresholds, exceptions, intervention rights, and procedures may differ by law, time, sector, and real impact. Never make promises regarding rights, deadlines, processing grounds, or decision validity without verifying applicable rules and inspecting corresponding system flows.
