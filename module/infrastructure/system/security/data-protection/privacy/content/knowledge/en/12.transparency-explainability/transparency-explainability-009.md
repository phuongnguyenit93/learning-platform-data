# Transparency About Models and Analytics

> **Chapter:** Transparency and Explainability  
> **Module scope:** SECURITY_DATA_PROTECTION_PRIVACY — protecting privacy across the entire personal data lifecycle: purpose specification, data minimization, transparent notices, exercising data subject rights, controls for sharing/retention/deletion, and impact assessments. This lesson dives into **data analytics, predictive models, recommendations, and data-driven decision-making**.

## Learning Objectives

After completing this lesson, learners can:

1. Distinguish **data transparency**, **model transparency**, **explainability**, and **contestability / result review** in analytics and machine learning systems.
2. Map a processing chain from **data sources → features → training sets → model → prediction → action → logs and retention**, including replicas and recipients invisible on the UI.
3. Determine what needs explaining to **data subjects, operations teams, outcome users, and audit teams** at suitable levels of detail.
4. Recognize limits of algorithmic explainability: correlation does not equal causation; feature importance never proves cause or fairness alone.
5. Design disclosures, explanations, and error-correction channels proportionate to individual impact; evaluate secondary uses, access rights, retention, and related rights.
6. Build a minimal **model/data card**, privacy impact assessment questions, and a test plan verifying truthfulness of disclosures.

## 1. Scenario: Why Did a Learner Receive a "Dropout Risk" Label?

An online learning platform uses lesson completion history, inactivity intervals, and practice quiz scores to estimate whether a learner may need support. The system displays **"Early outreach recommended"** to instructors.

Data science says: "The model has 85% accuracy." Product writes: "The system uses AI to deliver the best experience." Yet learners do not know:

- Which sources supplied data about them? Does it include login hours, devices, or search history?
- Is the label an **uncertain prediction** or a verdict on ability and attitude?
- Who sees the label: only the learner, the assigned instructor, or admissions staff too?
- Does the score affect tuition, class access, or how instructors treat them, or solely trigger voluntary outreach?
- If data is wrong or a learner paused for valid reasons, can they explain and request review?
- How often is the label recomputed, and where do stale labels persist?

Saying **"we use AI"** answers none of these questions. Model and analytics transparency means helping individuals understand **processing activities and potential impacts**, not merely naming an algorithm.

## 2. Distinguishing Foundational Concepts

### 2.1. Analytics, Models, and Inferences

**Data analytics** spans statistical, aggregation, or metric calculations used to understand activities—e.g., lesson completion rates per course.

A **model** is a computational structure or rule turning input data into outputs such as scores, segments, predictions, or recommendations. Models may rely on simple rules, statistics, or machine learning; not all analytics is AI.

**Inferred/derived data** is data generated from source data—e.g., support-need scores, interest clusters, or recommendations. Whenever linkable or attributable to an individual, outputs may still constitute **personal data** in context.

### 2.2. Transparency and Explainability Are Not Identical

| Dimension | Questions to Answer | Learning Platform Example |
| --- | --- | --- |
| **Processing transparency** | What is collected, from where, why, which recipients, kept how long? | Completed lesson history used to suggest review modules |
| **System/model transparency** | Is a model used, what task does it serve, who governs it, where does it run? | System computes weekly learner-support scores |
| **Result explainability** | Which factors relate to a specific outcome, and what are explanation limits? | "Suggested basics because prerequisite lessons are incomplete" |
| **Contestability and feedback** | Where can users inquire, fix wrong data, ask questions, or request review? | Submitting a progress-record verification request |
| **Accountability** | Who owns it, who verifies it, what controls and evidence exist? | Product owns content; ML team tracks performance |

A notice may accurately state a model is used yet omit channels to contest wrong results. Conversely, showing complex explanation charts without disclosing who receives data still lacks transparency.

### 2.3. Human Comprehension Differs from Technical Observability

Technical teams may need feature lineage, model versions, test stats, and prediction logs; learners typically need to know **what is happening, what outputs are used for, and what they can do**.

Never hand users a table of hundreds of coefficients and call it explained. Nor hide key facts behind "the algorithm is a trade secret." Detail levels must weigh usefulness, applicable obligations, system security, and others' rights.

## 3. Lifecycle Map of a Personal Data Analytics Model

A model involves multiple data processing points, not just when a user clicks **Get Recommendations**.

~~~~mermaid
flowchart TD
    U[Learner] --> A[Application / API]
    A --> DB[(Profiles, progress, events)]
    A --> T[(Telemetry / logs)]
    DB --> ETL[Extract and normalize]
    T --> ETL
    ETL --> FS[(Feature store / analytics set)]
    FS --> TR[Train / calibrate]
    TR --> REG[(Model and version registry)]
    REG --> INF[Serve inference]
    FS --> INF
    INF --> O[Score / suggestion / label]
    O --> D[Learner or outcome user]
    O --> HIST[(Prediction history / cache)]
    D --> FB[Feedback / correction]
    FB --> REV[Review and improvement process]
    REV --> TR
    ETL -. Inventory .-> MAP[Data inventory and accountability]
    TR -. Inventory .-> MAP
    HIST -. Inventory .-> MAP
~~~~

This diagram is conceptual. Live systems may add vendor model APIs, multi-tier caches, message queues, notebooks, file exports, monitoring tools, human-annotated labels, and backups.

### 3.1. Every Stage Requires a Transparency Question

| Stage | Data That May Appear | Question to Answer |
| --- | --- | --- |
| **Collection** | Email, goals, progress, logs, devices | Which sources, which purposes, and were learners properly informed? |
| **Preparation** | Multi-table joins; imputed missing values | Did joins exceed intended purposes? How are bad values handled? |
| **Feature engineering** | Days inactive, completion rate, study hours | Which features mirror real behavior and may be contextually sensitive? |
| **Training** | Historical datasets, labels, snapshots | Whose data is used, retained how long, are sources/labels biased? |
| **Evaluation** | Predicted scores and true/false outcomes | On which datasets are metrics computed, where do groups fail, does it match live use? |
| **Deployment** | Per-learner inputs, model vX, outputs | Who invokes the model, who views outputs, are reuse controls enforced? |
| **Outcome use** | Suggestion lists, support labels, rankings | Are outputs advisory only or altering individual opportunities/rights? |
| **Monitoring & updates** | Input/output logs, feedback, drift tests | Do logs hoard excess PII; how are fixes/deletion/retention handled? |
| **Decommissioning** | Datasets, feature stores, models, caches, reports, backups | Are end-of-processing, deletion/restriction per duties, and transferred data handled? |

Never infer from **"the model doesn't store emails"** that the pipeline processes no personal data. Inputs, reference keys, feature stores, logs, and account-linked outputs may still identify individuals.

## 4. Which Purposes Require Transparency?

Sometimes a single data row serves multiple activities:

1. **Saving progress:** helping learners resume from their last lesson.
2. **Content metrics:** counting completions to improve materials.
3. **Lesson recommendations:** picking next modules from history.
4. **Identifying support needs:** scoring to help instructors prioritize outreach.
5. **Product marketing:** segmenting learners to advertise other courses.

These purposes differ in **consequences, recipients, needed data, and processing conditions**. Never lump them under "enhance experience" and let every model read all data indiscriminately.

### 4.1. Purpose × Model × Recipient Mapping Table

| Purpose | Potentially Needed Inputs | Output | Recipients | What Must Be Explained? |
| --- | --- | --- | --- | --- |
| Suggest review lessons | Completed lessons, chosen topics | Next-lesson list | Learner | Why suggested; how to dismiss or give feedback? |
| Measure content efficacy | Per-lesson start/finish counts | Group rates | Content team | Aggregation scope, small-group risk, whether raw identifiers enter? |
| Early outreach | Inactivity gaps, progress, relevant signals | Uncertain support score | Authorized instructors/advisors | It is a prediction, not an attitude fact; who views and how to review? |
| Promotional outreach | Eligible traits and permitted signals | Segments or recipient lists | Marketing team / sender vendor | Distinct purpose, separate conditions/choices, reuse risks |

Building a model for **review suggestions** never automatically permits reusing its outputs to grade learners or filter marketing targets.

### 4.2. Distinguish Disclosed Purpose from Live Execution

If a product claims "suggestions just for you," while the backend pushes those same scores to a public leaderboard, the notice is incomplete or false. If intros claim only progress is used while models read location or free-text answers, audit both **data maps** and **copy**.

**Principle:** every claim needs defined scope and live flow evidence; never treat marketing promises about models as legal grounds.

## 5. Inputs and Features: Commonly Overlooked Details

### 5.1. Provided, Observed, and Inferred Data

| Category | Example | Transparency Risk |
| --- | --- | --- |
| **Learner-provided** | Study goals, answers, program choices | May be repurposed unexpectedly |
| **System-observed** | Active timestamps, lesson opens, devices, clicks | Learners may not realize granularity and frequency |
| **External sources** | Payment status or integration feeds | Unclear origin and sharing boundaries |
| **Derived** | Days inactive, average quiz scores | New data remains linkable to individuals |
| **Inferred** | Dropout risk score, inferred interests | Easily mistaken for certainty and reused elsewhere |

Seemingly harmless features can act as indirect indicators of sensitive conditions. Late-night logins might reflect shift work or family duties; never infer a learner "lacks discipline" from one behavioral pattern.

### 5.2. Proxy Variables

Models may exclude direct sensitive fields yet include features strongly correlating with personal traits or protected circumstances. Geographic areas, device types, active hours, or interaction histories can act as proxies.

This prompts two questions:

1. **Necessity:** does the feature genuinely serve the task, or merely add slight accuracy with steep risk?
2. **Impact:** do outcomes or errors diverge across user groups, disadvantaging anyone?

Never conclude a model is fair solely because one sensitive column was dropped from the dataset.

### 5.3. Pseudonymization vs. Anonymization

Replacing emails with account IDs does not anonymize data if keys still link back. Even aggregate reports can reveal individuals in tiny cohorts or overlapping filters. When claiming **anonymity**, assess re-identification risks against context, methods, and applicable rules.

## 6. Explaining a Model Result: What Level Is Helpful?

Not everyone needs source code or full weights. An explanation typically helps when showing affected people:

- **What the outcome is:** score, suggestion, segment, or decision?
- **What it is used for:** reordering lessons or triggering high-impact actions?
- **Which factor groups contributed:** e.g., incomplete prerequisites, recent progress, selected goals.
- **Uncertainty and limits:** predictions can err, lag behind syncs, or miss personal context.
- **How to intervene:** update data, provide feedback, or request review per applicable rights and workflows.

### 6.1. System-Level (Global) Explanations

Global explanations describe **which signal types models generally use**, what task they were trained/tested for, limits, and monitoring. Example:

> "The system recommends review lessons based on your chosen goals and completed lessons. This is a content-discovery tool, not a competency certification."

This orients users generally yet does not explain why a specific lesson ranked first.

### 6.2. Result-Level (Local) Explanations

Local explanations target one specific prediction or suggestion:

> "'Basic Fractions' was recommended because its prerequisite is not yet marked complete and you selected math review goals."

This phrasing is valid only if those conditions actually drove the recommender. Never emit "because you enjoy this subject" if the model never used interest selections.

### 6.3. Do Not Equate Explanation Styles

| Explanation Style | Helpful For | Limits to State Clearly |
| --- | --- | --- |
| **Transparent rules** | "Suggest review if prerequisite incomplete" | May under-explain when extra rules interact |
| **Feature-group descriptions** | Letting users see which data shapes suggestions | Does not quantify exact weight in one specific case |
| **Feature importance** | Helping devs see which variables correlate under one metric | Does not prove causality or valid variable usage |
| **SHAP/LIME-style attributions** | Estimating local contributions in models/scores | Depends on method, background set, correlated vars, stability; not true causation |
| **Counterfactuals** | Showing hypothetical input shifts changing model output | May propose infeasible, unfair, or non-causal changes |
| **Human-written reasons** | Explaining operational decisions and human accountability | May differ from model cues; separate decision origins |

**Never assume complexity equals better explainability.** Rendering technical charts does not prove readers understand or can respond.

### 6.4. Correlation Is Not Causation

Suppose a model finds 11 p.m. logins correlate with lower completion. That **does not prove** late logins cause poorer learning; shift work or course difficulty may be responsible.

Responsible explanations avoid:

> "You are at risk of dropping out because you lack discipline and study too late."

Instead, verify feature accuracy, observed model contribution, and inference bounds:

> "The model noted lower recent learning activity on your account compared to earlier periods; this signal may not reflect your full situation."

If used to offer support, frame it as a **fallible suggestion**, not a character verdict.

## 7. Understanding Performance Metrics and Certainty

Claiming "our model is 90% accurate" misleads without measurement context. Metrics must reflect task, evaluation dataset, and how outputs are applied.

### 7.1. Support-Need Prediction Example

Suppose 100 learners exist; 10 genuinely struggle per validation labels, 90 do not. A model **always predicting nobody struggles** hits 90% overall accuracy while missing all 10 learners needing help.

Alongside **accuracy**, inspect appropriate metrics:

- **Precision:** among those flagged for support, how many truly matched the evaluation label?
- **Recall:** among those truly needing support per labels, how many did the model catch?
- **False positives / false negatives:** who gets mislabeled or missed, and what follows?
- **Calibration:** does a predicted probability match real-world frequency under test conditions?
- **Per-group and temporal performance:** does quality drop or diverge across demographics, courses, or contexts?

Even with strong metrics, **ground-truth labels** may lack objectivity: measuring "dropout risk" via missed logins misses learners studying offline. That is a problem definition and data-quality flaw, not an algorithm tuning issue.

### 7.2. Phrasing Probabilities

If a model outputs **0.72**, never call it **"72% certain the learner will drop out"** if the value is an uncalibrated raw score. State accurately what the measure represents, reference cohorts, forecast horizon, and uncertainty.

Outcome users also need reminders that predictions are **not observed facts**, and classification thresholds are design choices shifting who gets flagged.

## 8. Automated Decisions and Impacts on Individuals

A low-impact lesson recommender requires different explainability than models auto-blocking course enrollments, adjusting tuition, or grading learners.

| Usage | Possible Consequence | Design Requirements to Consider |
| --- | --- | --- |
| Review lesson suggestions | Learners see altered content order | Simple explanation, ability to dismiss and give feedback |
| Advisor cues | Learners may receive support outreach | Limit viewers, explain label meaning, prevent prejudice |
| Auto-segmentation for ads | Learners receive differing promos | New purpose, processing conditions, choices, recipients, impact review |
| Decisions restricting access | Can affect rights/opportunities | Strict checks on basis, reliability, fairness, added safeguards |

### 8.1. Distinguish Decision-Support Tools from Human Decisions

Having a **human in the loop** does not guarantee decisions are non-automated or low-risk. If humans blindly click **Approve** without understanding outputs, holding authority to override, or regularly rubber-stamping suggestions, oversight may be nominal.

Clarify:

1. Who is authorized to view outputs and act?
2. Do they have info, time, training, and authority to overrule the model?
3. Are overrides/corrections logged and reflected in real outcomes?
4. Where can data subjects inquire, respond, add context, or request review under applicable rights?

Special duties regarding automated decisions, profiling, or explanations **depend on law, scope, and actual consequences**. Never assert every AI model worldwide owes identical explanations or guarantees unconditional opt-outs.

### 8.2. Do Not Equate "AI-Assisted" with "Zero Impact"

An "advisory only" score can still anchor how staff perceive individuals. Inspect **live operational workflows**, not just UI disclaimers.

## 9. Audience-Specific Explanations

Transparency must serve multiple audiences without dumping raw engineering docs onto public UIs.

| Reader | Needs to Know | Helpful Format |
| --- | --- | --- |
| **Data subjects** | Which data, purpose, how outputs affect them, rights/choices, feedback paths | Short inline copy, expandable explainers, detailed notices |
| **Internal business users** | Score meaning, error rates, confidence, permitted uses, disallowed conclusions | Operational guides, do/don't examples, inline warnings |
| **Engineering and data teams** | Datasets, pipelines, features, labels, metrics, drift, versions, tests, retention | Model cards, data sheets, changelogs, technical dashboards |
| **Privacy/Legal/Security** | Purpose, basis, sources, recipients, impacts, duties, copies, rights, controls | Data inventory, PIA/DPIA, policies, evidence registers |
| **Authorized auditors/regulators** | Reproducibility of decisions, review evidence, permissions, exception logs | Controlled docs, version records, check results |

Good design uses **layered information**:

**Layer 1:** "We suggest next lessons based on your progress."  
**Layer 2:** "Which data categories are used, how suggestions may err, and where to give feedback."  
**Layer 3:** "Full processing notice, recipients, conditions, retention, rights, and required details."

Layers must stay **consistent**; short layers cannot say "used only inside your account" if live systems share outputs externally.

## 10. Model Transparency Templates: Model Card + Data Card

Model cards capture **purpose, data sources, limits, tests, user groups, and accountability**. They support governance—never self-certifying legal compliance.

### 10.1. Recommended Fields

| Information Group | Contents to Define |
| --- | --- |
| **Identity & ownership** | Model ID, version, business and technical owners |
| **Permitted purposes** | Model task and what outputs must **not** be used for |
| **Subjects & impacts** | Whose data, who uses outputs, individual consequences |
| **Sources & features** | Fields, data sources, time windows, joins, sensitive categories |
| **Labels/outputs** | Definitions of scores, labels, probabilities, thresholds, real meaning |
| **Training & evaluation** | Datasets/snapshots, splits, dates, metrics, limits |
| **Reliability & bias** | Failure modes, group disparities, data shifts |
| **Recipients & access** | Authorized people/services, APIs, exports, onward sharing |
| **Lifecycle** | Retention/criteria for raw data, features, logs, outputs, model artifacts |
| **Transparency & rights** | Notices, feedback paths, data correction, rights handling |
| **Monitoring** | Drift, incidents, model updates, approvers, review triggers |

### 10.2. Internal Model Card Example

~~~~yaml
model:
  id: lesson_recommender
  version: demo-v1
  status: draft_not_approved
  owner:
    business: learning_product
    technical: data_science
  intended_purpose:
    - suggest_next_practice_lesson
  prohibited_use:
    - deny_course_access
    - rank_learner_character
    - target_unrelated_marketing
  input_categories:
    - learning_goal
    - completed_lessons
    - practice_results
  output:
    type: ranked_lesson_suggestions
    meaning: recommendation_not_a_grade
  recipients:
    - authenticated_learner
  training_data_review: pending
  lawful_basis_review: pending
  privacy_impact_review: pending
  group_performance_review: pending
  retention_review: pending
  notice_review: pending
  actual_runtime_verified: false
~~~~

Fields marked **`pending`** and **`false`** matter greatly: this template is unverified draft material. Never invent regulatory names, retention days, or performance scores just to make a record look finished.

### 10.3. Feature Data Card Example

| Feature | Source | Purpose | Potential Sensitivity | What to Check |
| --- | --- | --- | --- | --- |
| **`completed_lesson_count`** | Account progress table | Review suggestions | Reflects learning behavior | Accurate when studying offline? |
| **`days_since_activity`** | Activity timestamps | Resume-study nudges | May correlate with personal circumstances | Never frame as lack of effort |
| **`practice_accuracy`** | Practice exercises | Find review topics | Can err due to test design | Calculation method and suitable audience? |
| **`device_category`** | Telemetry | Unclear | Potential proxy for personal circumstances | Genuinely needed for suggestions? |

If you cannot justify why a feature is needed, consider **dropping or coarsening it** before writing lengthy rationales.

## 11. Data Minimization in Analytics and ML

Model training creates temptation to hoard maximum data. More data does not automatically mean more appropriate data.

### 11.1. Minimize by Purpose and Granularity

- Collect only fields serving defined tasks with proper processing bases/conditions.
- Avoid pushing **entire profiles** onto event streams when consumers need only lesson ID and completion status.
- Consider daily aggregates instead of exact timestamps if tasks do not need precision.
- Separate raw data for authorized processing from aggregated reports viewed widely.
- Govern notebooks, exports, snapshots, feature stores, prediction logs, and vendor copies.
- Never keep input/output histories forever just "for future training."

### 11.2. Transparency Regarding Training Data

Users may interpret "use progress to recommend" as real-time inference, yet systems may also **retrain models on multi-user histories**.

These two activities can differ in data, purpose, recipients, retention, and impact. Assess and disclose them properly per applicable rules, rather than assuming everyone consented to arbitrary AI reuse.

### 11.3. Sensitive Data and User-Uploaded Content

Speaking-practice audio contains voices, personal disclosures, or third-party details. Free-text boxes can capture sensitive info absent from schemas.

For text/audio/image models, consider:

1. Actual content types received and accompanying metadata.
2. Whether external vendors or systems process it.
3. Whether data solely answers current requests or also trains/improves models.
4. Whether raw inputs, transcripts, embeddings, outputs, and logs must be kept.
5. Whether out-of-purpose data can be constrained or filtered.

### 11.4. Embeddings and Models Are Not "Out of Data Scope"

Embeddings, feature vectors, or model weights **do not guarantee anonymity**. Linkability, memorization, or reconstruction risk depends on model type, data, access controls, and threat models. Never conclude "no raw text saved means no personal data" while storing vectors tied to accounts and query logs.

## 12. Rights and Feedback Mechanisms: Explanations Must Enable Action

Helpful explanations go beyond "what the model thought." They tell subjects **what they can do** when inputs are wrong or results affect them.

Capabilities to evaluate under applicable laws and workflows:

- View or edit source data within user rights.
- Know related processing activities and purposes.
- Report inaccurate, missing, or context-blind inputs.
- Request inspection or review of high-impact outcomes where rights apply.
- Adjust preferences or withdraw consent for activities relying on it, where applicable.
- Request restriction, erasure, or handling within relevant scopes and exceptions.

### 12.1. Separate Fixing Data from Changing Model Outcomes

If systems misrecorded "incomplete lesson," fixing source status may be needed. Yet fixing source data does not automatically purge stale predictions from **caches, reports, history tables, or recipients**.

Workflows must clarify:

1. Where is authoritative source data corrected?
2. When are features and inferences recomputed?
3. Under what rules are stale predictions retracted, access-restricted, or re-logged?
4. Must prior outcome users be notified or re-evaluate actions?

### 12.2. Never Offer Fake Choices

A **"Don't use AI"** toggle is transparent only when real scope is clear and backends honor it. If it merely hides UI suggestions while systems keep feeding progress into training for another purpose, evaluate and explain that separately—never claim "you turned off all AI processing."

### 12.3. Feedback Handlers Need Guidance Too

Support staff or instructors may need procedures to inspect features, verify sources, capture new context, and escalate complex cases. Never answer appeals with **"AI decided so we can't change it"** when processes permit error resolution or rules mandate review.

## 13. Honest Explanations Without Creating New Risks

Transparency must balance against protecting others' privacy and security. Over-disclosure can leak training data, secret keys, others' personal info, or attack vectors.

### 13.1. Boundaries on Technical Sharing

Organizations can disclose:

- Data categories and purposes.
- Outcome generation workflows at user-understandable depth.
- Limits, impacts, rights, and feedback channels.
- How outputs factor into decisions.

Meanwhile, access to others' personal logs, PII-bearing training sets, or security-weakening parameters may need restriction. Restricting sensitive technical details **never justifies hiding required disclosures**.

### 13.2. Never Let Explanations Hallucinate

Chatbots or text generators can emit persuasive "recommended because..." lines unconnected to actual model factors. Test **explanation faithfulness**: does it reflect true model logic/rules/evidence rather than post-hoc rationalization?

For consequential outputs, test explanations on synthetic or authorized data, checking against live pipelines and decisions. When exact causes cannot be established, admit limits rather than inventing reasons.

## 14. Model Privacy Impact Assessments

When models process personal data at scale, generate sensitive inferences, or affect opportunities/rights, consider a privacy impact assessment (PIA/DPIA where appropriate) and added statutory obligations.

| Dimension | Assessment Question | Controls to Consider |
| --- | --- | --- |
| **Purpose** | Specific purpose or out-of-scope reuse? | Purpose/basis review; block unauthorized expansion |
| **Data sources** | Origins, user awareness, third parties? | Data lineage, contextual notices, source limits |
| **Necessity** | Which features truly serve the task? | Drop fields, reduce granularity, aggregate |
| **Identifiability & sensitivity** | Linkable to people or inferring sensitive traits? | Controlled pseudonymization, access control, re-id checks |
| **Recipients** | Who views inputs, outputs, logs, exports? | Purpose-scoped permissions; vendor/consumer controls |
| **Bias & reliability** | Who gets misflagged or missed? Context-fit metrics? | Cohort evals, label and drift tests |
| **Impact** | Light suggestion or opportunity-altering decision? | Usage limits, human oversight, appeal workflows |
| **Explainability** | Enables affected people to understand and act? | Layered explanations, comprehension and faithfulness tests |
| **Lifecycle** | How long are datasets, features, outputs, caches, logs, artifacts kept? | Retention, deletion/restriction, preventing resurrection |
| **Residual risk** | What remains uncontrolled; who owns it? | Sign-off records, release gates, review schedule |

### 14.1. Never Use Performance Metrics Instead of Impact Assessments

A high-accuracy model can still overuse data, share out of purpose, discriminate, or cause unexplained harms. PIAs must examine **affected individuals and misuse risks**, not just technical metrics.

## 15. Case Study: Recommender and Early-Alert System on a Learning Platform

### 15.1. Context

A platform plans two features:

- **Learning recommendations:** suggest review modules to learners.
- **Early alerts:** signal advisors when a learner might need support.

Available data: self-chosen goals, completed lessons, practice scores, activity timestamps. Data teams want to add device type and hourly access schedules. Analytics runs via an external vendor. Results are cached and logged to reports.

### 15.2. Purpose-Based Analysis

| Question | Learning Recommendations | Early Alerts |
| --- | --- | --- |
| User value | Relevant practice content suggestions | Helps advisors spot potential support needs |
| Initial needed inputs | Study goals, completed lessons | Relevant progress and assessed signals |
| Output | List of suggested lessons | Signal/score, not definitive verdict |
| Recipients | Learner | Assigned advisor; tightly scoped |
| Impact | Display ordering of content | May influence evaluation/treatment of individuals |
| Transparency content | Why suggested, how to respond | Why alert fired at suitable depth, viewers, purpose, limits, review paths |
| Items needing further review | Data sources, vendor, rights | Cohort bias, impact, rights, human controls, retention |

### 15.3. Poorly Transparent Draft

> "AI comprehensively analyzes learner information to accurately evaluate ability, optimize workflows, and ensure better learning outcomes."

Problems:

1. "Comprehensively" hides data types.
2. "Accurately evaluate ability" turns predictions into facts.
3. Fails to separate **recommendations** from **alerts**.
4. Omits who sees or uses outputs.
5. Ignores bias risk, retention, choices, and feedback paths.
6. Hides external vendors and data replicas.

### 15.4. Training-Draft Information Templates for Further Vetting

**Short layer at lesson suggestions:**

> "The system suggests review lessons based on your goals and completed lessons. Suggestions may not fit every need; learn more about data used and give feedback under feature info."

**Early-alert description:**

> "The platform may surface cues to advisors about learners who could benefit from support outreach, based on defined progress indicators. Signals are estimates, not conclusions about your effort or ability. Authorized viewers, usage, retention, and review channels are detailed in feature information."

These are **training templates**. Before production use, confirm models genuinely rely only on listed sources, verify recipient roles, processing conditions, choices, retention, and real feedback paths; they never replace complete legal notices.

### 15.5. Implementation Controls

1. Separate pipelines and access policies for recommendations vs. alerts; avoid defaulting to full profiles.
2. Question whether device type and hourly timestamps are needed; drop unmotivated or over-risky features.
3. Scope advisors strictly to assigned learners; never let marketing read alerts by default.
4. Clarify scores, labels, metrics, and error rates; ban using alerts as disciplinary evidence.
5. Reconcile notices against APIs, models, feature stores, caches, reports, logs, vendors, and replicas.
6. Build channels for learners to flag wrong data and request human review when outputs carry effects.
7. Set retention for training data, features, models, logs, and outputs; verify edits/deletions and replays.
8. Conduct impact assessments matching risk and obligations; record owners and sign-offs.

### 15.6. Acceptance Criteria

- Learners distinguish **self-entered data** from **system-observed events and inferred results**.
- Each purpose has separately assessed recipients, data, and processing conditions.
- Predictive scores are described truthfully with metrics and limits, never as certain verdicts.
- Advisors understand labels never replace context verification and respect usage bounds.
- Systems enforce access, retention, and replica controls for inputs/outputs per purpose.
- Published feedback or rights channels function in practice.
- Short-layer notices and detailed docs match live deployed model versions.
- Processes evaluate and update info whenever models, features, recipients, or impacts change.

## 16. Practical Exercise

An admissions app for online programs plans to use a **"course completion likelihood"** model. Inputs include login counts, access hours, device types, practice quiz scores, and learner feedback. The model scores 0–100. Developers want to publish a public leaderboard and use scores to prioritize scholarships.

The notice page reads only:

> "We use high-accuracy artificial intelligence to help improve training quality. Data is anonymized and does not affect your rights. You agreed when creating your account."

### Tasks

1. Separate purposes: content suggestions, public ranking, and scholarship priority. Can they merge into "improve training"?
2. Spot at least **six transparency gaps or unsubstantiated claims** in that paragraph.
3. Sketch minimal data flow from sources → features → training → inference → outputs → recipients → retention/deletion.
4. Explain why device type and access hours heighten risks or act as proxies.
5. Draft short-layer learner copy and list items requiring **further review** before using scores for scholarships.
6. Name metrics beyond accuracy to examine, and explain why a score of 80 does not automatically mean "80% certain."
7. Design three explanation test cases, including at least one wrong progress record and one learner review request.
8. Identify model card owners, output access rules, and reassessment triggers.

<details>
<summary>Reference Hints</summary>

- The three purposes differ in recipients and impacts. Public rankings and scholarships carry far greater consequences than lesson suggestions; one "improve quality" label cannot skip separate reviews.
- Gaps: missing data, sources, and recipients; fails to separate observed vs. inferred; "high-accuracy AI" lacks metrics/test sets; "anonymized" lacks linkability check; "does not affect rights" contradicts scholarships; sign-up doesn't automatically prove valid consent; omits rights, choices, retention, and decision impacts.
- Devices and login hours correlate with personal circumstances, connectivity, shift work, or accessibility; test necessity, accuracy, and group disparities.
- Before scholarship use, assess purpose/basis/conditions, necessity, sensitive/proxy data, fairness, metrics, rights, substantive human oversight, appeal channels, disclosures, and impact assessment duties.
- Check recall, precision, false positives/negatives, calibration, label quality, and cohort/condition performance. A score of 80 may simply be an uncalibrated internal index.
- Tests: verify explanations match actual features; fix wrong completion records, recompute, and handle stale outputs; test learner review requests verifying staff can adjust outcomes/actions when warranted.
- Model cards need technical and business owners plus scoped privacy/legal/security review; shifts in sources, models, purposes, recipients, thresholds, outcomes, or regulations trigger reassessment.

</details>

## 17. Pre-Use Checklist for Models or Analytics on Personal Data

- [ ] **Specific purposes**, affected groups, and how outputs will be used are defined.
- [ ] **Provided, observed, derived, and inferred data** plus sources are mapped.
- [ ] **Processing basis and conditions** are evaluated rather than inferred from sign-up or checkboxes.
- [ ] **Sensitive features, proxies**, necessity, and lower-data options are reviewed.
- [ ] **Training, evaluation, inference, monitoring, and reuse** are separated by purpose.
- [ ] Recipients of inputs/outputs—vendors, consumers, business teams, viewers—are identified.
- [ ] Model/data cards include **owners, versions, sources, purposes, limits, and review statuses**.
- [ ] Metrics are explained relative to task, test sets, groups, timeframes, and uncertainty.
- [ ] Scores are never framed as **facts or causes** when merely predictions/correlations.
- [ ] **Individual impacts** and safeguards are evaluated, especially where opportunities/rights are affected.
- [ ] Explanations remain **faithful to the model**, not merely plausible prose.
- [ ] Users understand **which data is used, why, who views it, and where to respond** per applicable rights.
- [ ] Human review workflows, if present, are **meaningful and capable of altering outcomes/actions**.
- [ ] Caches, events, prediction logs, feature stores, datasets, backups, and exports carry matching retention/access controls.
- [ ] Tested **fixing data, recomputing predictions, handling stale outputs, and preventing data resurrection** where applicable.
- [ ] Short and full notices match **live model versions and real data flows**.
- [ ] Privacy impact assessments and PIA/DPIA obligations addressed where appropriate, never replaced by AI metrics.
- [ ] Mechanisms exist for **drift monitoring, error reporting, bias checks, incidents, and change reviews**.

## 18. Key Terms to Remember

| Term | Meaning |
| --- | --- |
| **Analytics** | Statistical, aggregation, measurement, and data analysis activities |
| **Model / inference** | Computational structure generating outputs / running a model on input data |
| **Transparency** | Openness about data, purposes, systems, outputs, recipients, lifecycle, and rights |
| **Explainability** | Ability to provide meaningful explanations of a model or specific outcome |
| **Global / local explanation** | Explaining overall model behavior / explaining one specific case's outcome |
| **Faithfulness** | Degree to which an explanation reflects actual model mechanisms, signals, or evidence |
| **Feature / feature store** | Input variable used by a model / governed repository of features |
| **Model card / data card** | Documentation of purpose, data, limits, testing, and ownership for models/datasets |
| **Proxy variable** | Variable indirectly standing in for or correlating with other sensitive info |
| **Calibration** | Alignment between predicted probabilities and observed real-world frequencies under test conditions |
| **Drift** | Shifts in data or relationships compared to when a model was built/evaluated |
| **Counterfactual explanation** | Hypothetical explanation showing input changes that alter model output |
| **Profiling** | Processing to analyze or predict personal traits, behaviors, or preferences |
| **PIA / DPIA** | Privacy or Data Protection Impact Assessment where appropriate |
| **Privacy by Design** | Embedding privacy into purposes, data, architecture, operations, and changes from the start |

**Takeaway:** transparency about models and analytics goes far beyond saying **"AI is used."** Data subjects need to understand relevant sources, purposes, uses and limits of outputs, who views them, and how to respond upon error. System builders must substantiate those disclosures using **data lineage, model cards, testing, access controls, and data lifecycle governance**.

### Guiding References

- [NIST AI Risk Management Framework](https://www.nist.gov/itl/ai-risk-management-framework) — risk and accountability governance framework for building, deploying, and using AI systems.
- [NIST Privacy Framework](https://www.nist.gov/privacy-framework) — privacy risk management for data processing activities.
- [OECD AI Principles](https://oecd.ai/en/ai-principles) — guiding principles for trustworthy AI, including transparency and explainability.
- [GDPR — Regulation (EU) 2016/679](https://eur-lex.europa.eu/eli/reg/2016/679/oj) — example legal framework on personal data processing, transparency, and certain automated decisions; applies only when scope and conditions are met.

> **Application note:** this lesson supplies technical and privacy-by-design methods, not legal opinions or compliance certifications for specific models. Requirements for notices, explanations, legal bases, rights, automated decisions, retention/deletion, and impact assessments depend on law, contracts, data types, party roles, and real consequences. Reconcile all examples and notices against live systems, recipients, and current evidence before publication.
