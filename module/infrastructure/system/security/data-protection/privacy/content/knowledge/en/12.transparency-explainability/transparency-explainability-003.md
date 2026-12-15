# Explaining Automated Decisions

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **automated decisions** from simply using tools to **support human decision-making**, as well as distinguish fixed rules, predictive models, and generative systems.
2. Describe the chain of data, rules/models, thresholds, controls, and actions that produce a decision affecting an individual.
3. Design an **intelligible explanation tailored to the specific case**: what happened, which factors were relevant, what remains uncertain, and what the individual can do next.
4. Understand the limits of model explanation techniques, especially confusing correlation with causation, mistaking feature importance for a complete explanation, or using an unverified AI-generated summary.
5. Establish mechanisms for **inspection, data correction, appeals, and meaningful human review** where necessary.
6. Connect transparency and explainability to **Privacy by Design**, data minimization, purpose limitation, data subject rights, audit logging, retention limits, and privacy impact assessments.

> **Key takeaway:** A message saying "the system decided" is not an explanation. Organizations must understand **which process produced the outcome, which data was used, where limits or potential errors lie, and how individuals can verify or respond**. Required detail, explanation format, and mandatory rights depend on decision type, impact, and applicable regulations.

**Legal note:** Concepts such as *automated decision-making*, *profiling*, *human intervention*, and related rights are defined differently across jurisdictions and sectors. For example, the EU GDPR contains specific rules regarding decisions based solely on automated processing that produce legal or similarly significant effects, yet **one cannot infer that every algorithmic decision falls under the same mechanism or that every individual everywhere holds an identical right to explanation**. This lesson presents design and control methods; during implementation, you must determine actual laws, exceptions, and obligations.

## 2. What Is an Automated Decision?

### 2.1. From Input Data to an Effective Outcome

An **automated decision** is an outcome that a system generates and applies via data-processing rules or technologies, potentially without direct human review of each individual case.

Examples:

- A system automatically **withholds a certificate** when required course items are incomplete.
- A transaction filter **places an order on hold** for additional verification when anomalous signals appear.
- A platform automatically **queues a profile** for support outreach based on a predictive score.
- A system automatically **ranks priority** or recommends options per person.
- An automated workflow **rejects a service registration** if a mandatory condition is unmet.

Not all automated outcomes carry equal impact. Showing reading suggestions and rejecting a job application may both rely on algorithms, yet their risks, explanation needs, and review mechanisms differ substantially.

### 2.2. Processing Forms to Distinguish

| Form | Interpretation | Example | Questions to Ask |
| --- | --- | --- | --- |
| **Rule automation** | Decisions following predefined conditions | Final assignment unsubmitted so certificate not issued | Which rule applies, which data was checked, are there exceptions? |
| **Predictive model** | Estimates probabilities, scores, or segments | Predicted likelihood of needing support | How reliable is the model; is the output an objective fact? |
| **Classification/profiling** | Assigns labels to individuals based on data | "Low-activity" user segment | Could the label be wrong, stigmatizing, or reused for a new purpose? |
| **Recommender/ranking system** | Orders content, priorities, or opportunities | Ranking candidate profiles for recruiters | Does the ranking dictate the final decision in practice? |
| **Decision support** | Tool supplying info for a responsible human to decide | Fraud alert for a specialist | Does the human review independently or merely click confirm? |
| **Fully automated decision** | System generates and enforces outcome in workflow | Application auto-rejected by threshold | Is there substantive human intervention beforehand; what is the impact? |

An AI model might provide only **inputs** to a human, while a simple rule set might render a **final decision**. Therefore, technology labels alone cannot determine automation level or explanation duties.

### 2.3. Having a "Human in the Loop" Is Not Necessarily Meaningful Review

If a system generates a score and a staff member simply clicks "Approve" in a few seconds without context, authority, or ability to alter the outcome, that involvement may be purely nominal.

To evaluate the human role, ask:

1. Does the reviewer understand logic and limits well enough to inspect the case?
2. Can they access relevant underlying evidence rather than seeing only a score?
3. Do they have authority to **disagree** with the system's suggestion?
4. Do they have sufficient time, competence, and guidance to review?
5. Is there a record of independent rationale and instances where they overrode the outcome?

**The actual substance of the workflow** matters far more than a box labeled "Human review" on a diagram.

## 3. How Do Transparency, Explainability, and Contestability Differ?

These three goals are connected but distinct:

- **Transparency:** Data subjects know automated processing/decision-making is occurring or may occur, its purpose, and what consequences, rights, or choices exist.
- **Explainability:** Ability to present relevant factors and mechanisms to understand why a specific outcome occurred at an appropriate level.
- **Contestability / accountability:** Availability of data, accountable people, and procedures to check errors, fix data, review appeals, and adjust outcomes where appropriate.

For instance, a policy page saying "we use AI to assist fraud detection" provides only high-level general transparency. When a transaction is held, users typically need to know **transaction status, available verification steps, and support channels**. Internal control teams also need signals, thresholds, versions, and access rights to audit the decision.

### 3.1. Explaining Does Not Necessarily Mean Publishing Full Source Code

An individual needs to understand a decision affecting them, yet not every purpose requires viewing source code, model weights, other people's data, or details that would enable bypassing security controls.

Good design separates explanation layers: **user-appropriate explanations**, **sufficient evidence for reviewers**, and **technical/audit details for authorized personnel**. Disclosure limits must be balanced against transparency requirements and legal rights; never invoke "algorithmic secrecy" to deny all safely explainable information.

### 3.2. Explainability Does Not Substitute for Making a Sound Decision

A system might clearly explain "rejected due to low active days," yet that rule may be **unfit for purpose or unfair**. Explanation enables users to understand and respond; it does not prove a decision is lawful, fair, or accurate.

## 4. Why Explain Automated Decisions?

### 4.1. Privacy and Self-Determination

When a system collects data, builds profiles, and decides about users without their awareness, individuals struggle to control information used to evaluate them. A clear explanation helps them grasp **processing scope and consequences** so they can make meaningful choices where rights apply.

### 4.2. Detecting Inaccurate or Outdated Data

A learner is marked "incomplete" because a submission sync event lagged. If the system shows only "ineligible," the learner cannot tell what to do. If it specifies **which assignment was not recorded**, they can verify and request a fix.

### 4.3. Controlling Model Bias and Error

Predictive scores can be skewed by missing data, shifting user distributions, proxy signals for sensitive traits, or poorly chosen thresholds. Explanations, testing, and monitoring help surface these issues.

### 4.4. Organizational Accountability

When a user appeals or an auditor/regulator seeks clarification, operations teams must know **the rule/model version, data at decision time, accountable owner, check results, and remediation steps**. If only the final score was stored without provenance, investigation may become impossible.

### 4.5. Trust and Service Usability

Focused explanations reduce confusion, give individuals concrete next steps, and avoid speculation that the system is secretly "judging people." However, never achieve this by exposing others' data or creating overly detailed personal profiles solely to explain.

## 5. Mapping the Decision Formation Chain

An automated decision is never just a model. It spans technical and business steps:

```mermaid
flowchart TD
    A["Business purpose and policy"] --> B["Source data and processing conditions"]
    B --> C["Cleaning / normalization / joining"]
    C --> D["Rules, model, or scoring"]
    A --> E["Thresholds, conditions, and exceptions"]
    D --> F["Decision mechanism"]
    E --> F
    F --> G["Action toward individual"]
    F --> H["Reasons, versions, and needed evidence"]
    G --> I["Appropriate notice / explanation"]
    H --> I
    I --> J["Fix data, appeal, or review"]
    J --> K["Verify and update outcome when appropriate"]
```

**Explanations must reflect the entire chain.** A model might score accurately while input data was wrong, thresholds were miscalibrated, or a post-processing rule dictated the result. Providing only "model feature importance" can mislead users about why the final decision occurred.

### 5.1. Separating Three Questions

| Question | Certificate Issuance Example | Evidence Needed |
| --- | --- | --- |
| **What did input data say?** | Final assignment recorded as unsubmitted | Submission record and sync timestamp |
| **What did the rule/model compute?** | All mandatory tasks must be submitted | Rule version and requirements list |
| **What did the system do?** | Withheld certificate, allowed recheck | Decision log, notice, and review flow |

These three layers pinpoint whether a fault lies in **data**, **rules**, **application**, or **messaging**.

## 6. When Should Explanations Be Considered?

### 6.1. Before System Use

During design and notice drafting, assess what information to give individuals regarding:

- The existence of automated processing or profiling within relevant scope.
- Purposes, main data categories, outcome types, and potential consequences.
- Roles of the system and of humans in decisions.
- Applicable rights or choices, contact channels, and how to request review.
- Recipients and retention periods at the required level.

**Do not wait until someone is rejected** to figure out how the system will explain itself.

### 6.2. Immediately Upon a Decision Affecting an Individual

Calibrate detail proportionally to the outcome. A simple decision may be explained by a specific condition; high-impact outcomes generally require clearer details and effective review channels.

Examples:

- "Your certificate has not been issued because practical assignment #4 is not yet recorded" is more useful than "Failed."
- "Your order is pending verification; please check payment details and contact support" is more useful than "Error 403" if security policy limits deeper disclosure.
- "Your request could not be completed because a mandatory document is missing" is more useful than "AI rejected it."

### 6.3. When an Individual Asks Questions or Appeals

Systems must support looking up the relevant decision, verifying the requester, and analyzing the data/rule basis at processing time. Responses must align with content and rights under applicable law; do not assume every request mandates handing over models or others' data.

### 6.4. When Decisions or Models Change

If rules, source data, thresholds, models, vendors, or purposes change, review **explanation content and rights/controls**. An explanation written for an older version can become inaccurate even if the UI looks unchanged.

## 7. Impact Assessment to Determine Appropriate Explanation Depth

Do not design the exact same screen and appeal flow for every automated result.

| Outcome Type | Typical Impact | Explanation Focus |
| --- | --- | --- |
| Non-binding reading suggestion | User accepts or ignores | Why suggested, how to adjust preferences |
| Content ranking | Affects information visibility | Primary signals, personalization controls |
| Assignment deadline reminder | Prompting, easily corrected | Recorded status and how to update |
| Certificate withheld | May affect education/opportunities | Criteria, missing data, recheck procedure |
| Holding a transaction | Affects account usage, security aspect | Status, verification path, support, security limits |
| Rejecting hiring or essential service | Can significantly impact rights/opportunities | Process, relevant factors, legal conditions, substantive appeal/review |
| Risk tiering in healthcare/education | Can affect safety and treatment | Evidence and limits, professional role, preventing automation bias |

**Actual impact is the starting point.** An `if/else` rule can cause severe consequences; a neural network might merely suggest reference readings. Risk does not depend solely on algorithmic complexity.

## 8. What Should an Individual Explanation Contain?

An effective explanation typically addresses the questions users care about.

### 8.1. What Happened?

Clearly state **the outcome, applicable scope, and timing**. For instance: "Certificate for Course A was not issued on date X," rather than "Your profile failed." Avoid wording that reads like a holistic judgment of the person.

### 8.2. Why Did That Outcome Occur?

Explain the criteria and data **actually relevant** to the specific decision. For simple rules, name the unmet condition. For models, distinguish **signals used** from **inference confidence** and the role of business thresholds/policies.

Never invent plausible causes just to sound persuasive. If the system cannot determine which factors truly drove the result, acknowledge the limitation and route for review rather than fabricating an explanation.

### 8.3. Where Could Data Be Wrong?

If a decision relies on **specific verifiable facts**—such as submission date, payment status, received documents, or verification address—provide ways to inspect, reconcile, and update them where appropriate.

Do not expose third-party data or confidential security signals unnecessary for fixing an error.

### 8.4. What Can the User Do?

A helpful notice includes **next steps**:

- Check or update source information.
- Supply missing documents.
- Request review by an authorized person where rights/workflows apply.
- Submit feedback or an appeal via a clear channel.
- Find information on how data is processed and relevant rights.

Notices must not say "contact support" if support actually lacks the ability to inspect, explain, or adjust decisions.

### 8.5. Structural Example

> **Outcome:** Certificate request for Course A is not yet complete.
>
> **Factors used:** Current policy requires completing all mandatory practical tasks. Task #4 has not yet been recorded.
>
> **What you can check:** Open your Progress page and verify Task #4's status. If you have submitted it, submit a submission-record check request.
>
> **How to request review:** Use "Request Result Check" so the responsible team can verify and update if an error is found.

This illustrates rule transparency, not a legal template for every decision. The aim is stating **what actually led to the outcome**, without attributing traits or character flaws to the learner.

## 9. Three Explanation Layers for Three Distinct Audiences

### 9.1. User Layer

Plain language tailored to the recipient, avoiding cryptic numbers and unnecessary technical terms. Notices should convey the outcome, main factors, notable limits, correctable data, and feedback channels.

### 9.2. Business Reviewer Layer

Requires sufficient context for **independent assessment**:

- Relevant data and its source/reliability.
- Rules/thresholds or model outputs, timestamps.
- Applied conditions, exceptions, and policies.
- Processing history and prior changes.
- Means to correct data, recompute, or override outcomes within authority.

Never hand a specialist a single score and ask them to perform a "manual review."

### 9.3. Technical, Audit, and Governance Layer

May require model versions, configs, feature sets, data transformations, error evaluations, decision logs, tamper-resistance, test records, and access controls. Details must remain access-controlled, purpose-limited, and appropriately retained.

**Not all technical details belong in individual-facing explanations.** Conversely, engineering must not be left with only user-friendly summaries unable to verify correctness.

## 10. Explaining Clear Rules vs. Explaining Predictive Models

### 10.1. Deterministic Rules

For a rule like "issue certificate once mandatory tasks are complete," you can log **which condition failed** and which source was checked. This is usually easier to verify than a complex predictive model.

Yet rule intelligibility does not guarantee fairness: thresholds may be misset, data may be missing, and exceptions may remain unbuilt.

### 10.2. Predictive Models

With predictive models, outputs may be:

- A **score**.
- An **estimated probability**, not automatically well-calibrated.
- A **classification label** via threshold.
- A **priority rank** from sorting results.

When explaining, separate:

1. **What is the model estimating?**
2. **Which data and time window were used?**
3. **How do business rules translate model outputs into actions?**
4. **How were uncertainty, error rates, and limits evaluated?**
5. **Where do humans participate and with what authority?**

For example, `risk_score=0.72` does not mean "the individual definitely exhibits risky behavior," and a `0.70` threshold is neither a moral boundary nor an objective truth. You must know what the score represents, how it was calibrated/tested, and why that threshold was chosen.

### 10.3. Avoid Labeling People

Avoid messages like "You lack motivation" when a model merely predicts declining active days. Phrase accurately: "The system estimates extra support may help, based on permitted activity signals." If outputs are unreliable for individual presentation, build inspection channels instead of asserting definitive labels.

## 11. Model Explanation Techniques and Their Limits

| Method / Concept | What Information It Provides | What Should Not Be Inferred |
| --- | --- | --- |
| **Interpretable rules** | Explicit conditions leading to an outcome | That clear rules mean sound policy or accurate data |
| **Global feature importance** | Variables generally influencing a model across a dataset | That they caused every individual decision |
| **Local feature importance** | Estimates of which variables influenced one case's output | That it constitutes a complete legal explanation or proven causality |
| **LIME / SHAP and similar tools** | Approximations/attributions under specific methodology | That values are always stable, baseline-independent, or assumption-free |
| **Nearest examples** | Comparisons to cases with similar features | Permissibility of exposing others' real data or proving fairness by similarity |
| **Counterfactuals** | Illustrate hypothetical changes altering output | That the change is feasible, recommended, or causal |
| **Natural language descriptions** | Translate technical facts into readable prose | That fluent text means facts were verified |
| **Model cards / documentation** | Intended purpose, data, testing, general limits | That general documentation explains every specific decision |

### 11.1. Global vs. Local Explanations

**Global:** "During testing, the model generally used completion levels, recency of activity, and approved signals." This is a general description.

**Local:** "In this case, an unrecorded submission strongly contributed to flagging the profile for review." This ties to a specific person.

Both are useful, yet **global explanations do not replace case-specific explanations**. Moreover, local output from an approximation tool is not necessarily the exact internal mechanism or true real-world cause.

### 11.2. Correlation Does Not Mean Causation

Suppose historical data shows evening learners have lower completion rates. That does not prove evening study **causes** lower completion; work schedules, network conditions, or other factors may explain it.

If an explanation states "You failed because you studied in the evening," the system asserts unproven causation and risks unfair treatment. Separate statistical signals, decision inputs, and proven causes.

### 11.3. Counterfactuals Must Be Realistic and Non-Harmful

A message like "if you increase your income by X, the outcome changes" can be offensive, infeasible, or imply individuals control factors outside their control. Counterfactuals must be vetted for **actionability, causality, consistency, and impact on vulnerable groups**.

Specifically avoid suggesting individuals alter sensitive attributes or submit false details to game rules. When offering actionable steps, stick to **fixing wrong data, supplying valid documents, or requesting review**.

### 11.4. Generative Models Make Misleading Explanations

A chatbot can produce a persuasive summary of reasons ungrounded in actual decision data—or even **hallucinate criteria**. Never let a generative model guess reasons from a bare score or disconnected fields.

If using generative tools to phrase explanations, inputs must be **verified evidence from source systems**; enforce content constraints, review, and fallback handling when evidence is insufficient. Uncertain explanations must be flagged or routed to human review rather than presented as fact.

## 12. Explanation Accuracy Must Tie to Source Data

### 12.1. Data Lineage and Data Point-in-Time

To answer "why did the system produce this result?", you need to know what steps data went through:

- Did data originate from forms, business systems, SDKs, or partners?
- How were values normalized, cleaned, joined, or inferred?
- Were records sync-delayed, missing fields, or on differing versions?
- When was the decision computed, and over what historical window?
- Was any personal data no longer fit for purpose or required to stop being used?
- Are post-decision changes incorporated when recomputing?

**Do not use today's data to explain a past decision** if inputs or rules differed back then. Store suitable references/versions to reconstruct within permitted retention and security bounds.

### 12.2. Derived Data Also Needs Provenance

A "low-engagement learner" label may stem from counting active days. If a learner had connectivity outages and events failed to send, the label can be wrong. Systems must know which sources and calculation versions produced the label, and how to correct/recompute it.

Creating labels or embeddings from personal data **does not automatically anonymize information**. Explanation mechanisms and subject rights must consider derived artifacts still linkable to individuals.

### 12.3. Protecting Others During Explanations

If an individual's score is compared against a cohort or depends on multiple people's activity, do not expose other members' information. Use aggregates or general principle explanations where suitable, avoiding disclosures from small groups.

## 13. Designing "Reason Codes" Faithful to Decisions

### 13.1. What Is a Reason Code?

A **reason code** is a structured identifier tied to an actual condition or factor relevant to an outcome. Example:

| Reason Code | Business Meaning | Action User Can Take |
| --- | --- | --- |
| `REQUIRED_TASK_MISSING` | Mandatory task not yet recorded | Check submission status, request reconciliation |
| `DOCUMENT_INCOMPLETE` | Profile missing required workflow documents | Upload missing docs or inspect submitted items |
| `SOURCE_DATA_PENDING` | Data not yet synced/verified | Check status and submit support request |
| `MANUAL_REVIEW_REQUIRED` | Authorized human review needed | Wait or follow published contact workflow |
| `RULE_EXCEPTION_APPLIED` | Exception applied under internal policy | Request explanation/exception check if needed |

These are **example codes**, not a universal standard list. Codes need crisp definitions and versions; never let developers emit `AI_REJECTED` and call it an explanation.

### 13.2. Emit Codes Strictly from Evidence

If a record shows `missing_required_task=true`, the system may emit "mandatory task missing" when that actually governed the decision. But if an ML model outputs a score with no proof of missing documents, never fabricate `DOCUMENT_INCOMPLETE` just to display a friendly message.

**Explanation quality must be tested like decision quality**: are reasons accurate, version-matched, stable, intelligible, and free of sensitive leaks?

### 13.3. Keep Anti-Abuse Details Out of External Disclosures

A fraud detection system may need to keep specific signals and thresholds confidential to prevent gaming. Yet security concerns do not justify returning only "rejected with no path to check." Design **safely disclosable info, verification channels, and review procedures** appropriate to law and risk.

## 14. Recording Decision Trails for Future Explainability

### 14.1. Why Is a Decision Audit Trail Needed?

If systems retain only current state, operations may not know why a record was held last week. Trails aim to **reconstruct logic and processing state at decision time**, not hoard all personal data indefinitely just in case.

An illustrative record may include:

| Field | Purpose | Data Minimization Principle |
| --- | --- | --- |
| `decision_id` | Distinguish individual decision runs | Use opaque/pseudonymous IDs, avoid sensitive info inside IDs |
| `subject_ref` | Controlled link to individual | No need to repeat full name/address in every event |
| `purpose_id` | Identify processing purpose | Reference approved purpose catalog |
| `decision_type` | Categorize decision type | Avoid stigmatizing labels |
| `outcome` | Result/action enforced | Separate model score from final outcome |
| `reason_codes` | Evidence-backed reasons | Record only reasons actually applied |
| `rule_or_model_version` | Reconstruct decision mechanism | Reference stable version |
| `input_snapshot_ref` | Reconcile data at decision time | Prefer minimal references/metadata; protect snapshots |
| `decided_at` | Timestamp of outcome | Trusted time source |
| `human_review_status` | Whether reviewed again | Record status and appropriate accountability |
| `review_outcome` | Override or uphold result | Supports accountability |
| `retention_rule` | Expiry conditions | Never keep indefinitely by default |

### 14.2. Decision Event Example

```json
{
  "decision_id": "DEC-20261130-1042",
  "subject_ref": "LEARNER-1042",
  "purpose_id": "CERTIFICATE_ELIGIBILITY",
  "decision_type": "certificate_issuance",
  "outcome": "pending_requirement",
  "reason_codes": ["REQUIRED_TASK_MISSING"],
  "rule_version": "certificate-policy-v3",
  "source_snapshot_ref": "learning-state-1042-v17",
  "decided_at": "2026-11-30T03:20:00Z",
  "human_review_status": "not_requested"
}
```

All data is synthetic. Events need not repeat entire submissions or identifying profiles. `source_snapshot_ref` must point to reconcilable data within appropriate retention and security limits, not an unmanaged infinite copy.

### 14.3. Evidence Can Differ in Format from Explanations

Internal records may hold `REQUIRED_TASK_MISSING` and lesson-state refs; user explanations may read "Practical Assignment #4 not yet recorded." Maintain a **controlled mapping** between both layers so translations and UIs do not distort meaning.

## 15. Implementing an Explainable Rule Example

Suppose a platform automatically marks learners **not yet eligible for a certificate** while mandatory lessons remain incomplete. This is an illustration, not a learner-competency grading system.

### 15.1. Decision Function and Evidence

```javascript
// Illustrative example: not for determining actual legal entitlements.
function evaluateCertificate(input) {
  const requiredTasks = ["task-a", "task-b", "task-c"];

  // Accept only verified lists from a trusted source.
  const completed = new Set(input.completedTaskIds);
  const missing = requiredTasks.filter((id) => !completed.has(id));

  if (input.dataSyncStatus !== "confirmed") {
    return {
      outcome: "needs_verification",
      reasonCodes: ["SOURCE_DATA_PENDING"],
      missingTasks: [], // Do not conclude tasks are missing when data completeness is uncertain.
      policyVersion: "certificate-policy-v3"
    };
  }

  if (missing.length > 0) {
    return {
      outcome: "pending_requirement",
      reasonCodes: ["REQUIRED_TASK_MISSING"],
      missingTasks: missing,
      policyVersion: "certificate-policy-v3"
    };
  }

  return {
    outcome: "eligible",
    reasonCodes: [],
    missingTasks: [],
    policyVersion: "certificate-policy-v3"
  };
}

const example = evaluateCertificate({
  completedTaskIds: ["task-a", "task-c"],
  dataSyncStatus: "confirmed"
});
// outcome: pending_requirement
// reasonCodes: REQUIRED_TASK_MISSING
// missingTasks: ["task-b"]
```

Here, the missing-task notice is **derived from the exact condition producing the outcome**, not guessed afterward by a language model. `dataSyncStatus` distinguishes **truly missing** from **unsynced**, preventing false rejections caused by incomplete data.

### 15.2. What Else Is Needed Before Production?

The example above is intentionally simplified. Real systems also need:

- Purpose specification and appropriate processing basis/conditions.
- Verification of permissions, sources, and integrity of submitted data.
- Versioning requirements per course and enrollment date.
- Handling valid exceptions, e.g., learners formally exempted from a task.
- Protecting identifiers and progress data from unauthorized access.
- Mechanisms for users to reconcile and request correction of inaccurate data.
- Storing decision trails with proper retention and access controls.
- Avoiding turning `pending_requirement` into a judgment of learner attitude or overall ability.

### 15.3. Structured Notification Template

```json
{
  "status": "pending_requirement",
  "summary": "Certificate not yet issued because a required item is not yet recorded as complete.",
  "details": [
    {
      "requirement_id": "task-b",
      "message": "Practical Task B is not yet recorded as complete."
    }
  ],
  "next_steps": [
    "Check your Progress page.",
    "Request verification if you have already completed this task."
  ]
}
```

This content is appropriate only when `task-b` is a lesson the user is authorized to see and genuinely caused the status. Do not reuse the same template for predictive models or unsynced source data.

## 16. Explaining Predictive Scores: A Harder Scenario

An online learning platform runs a model predicting which learners **may need additional support** based on activity history assessed for an appropriate purpose. The system outputs `support_score` from several signals.

### 16.1. What Must Be Defined First

- **What is the output?** A 0–1 score, priority tier, or validated probability?
- **What is the model's target?** Predicting support need, completion likelihood, or another behavior?
- **Which data is used?** Task results, login frequency, voluntary feedback, missing data?
- **What is the decision rule?** When a score crosses a threshold, does the system only queue for review or automatically restrict privileges?
- **Who is affected?** Children, learners on weak connections, disadvantaged users?
- **What is its reliability?** Error rates, discrimination across cases, calibration, quality drift over time?
- **Is there a less intrusive option?** Letting users proactively request help or pick suitable content?

### 16.2. Example Requiring Careful Phrasing

Avoid saying:

> "AI concluded you lack effort, so you were placed in the at-risk group."

Consider more neutral phrasing, **only if those signals and purposes are genuinely verified**:

> "The system noted some recent lessons are not yet recorded as complete and may suggest additional support. This is an activity-based suggestion, not a definitive assessment of your ability. You can check your progress or speak with a support advisor."

If the tool provides only an opaque score with no evidence of incomplete lessons, **do not use this explanation**. Verify the actual decision mechanism and data before rendering UI text.

### 16.3. Do Not Automate Adverse Consequences from Uncertain Predictions

A support-outreach list might serve **voluntary, non-stigmatizing assistance**, whereas automatically denying scholarships or learning opportunities based on that score carries far higher risk.

When changing purposes or output uses, re-evaluate **processing basis, necessity, transparency, bias, rights, human involvement, and legal obligations**. Good wording cannot legitimize harmful use.

## 17. Role of Reviewers and Appeal Procedures

### 17.1. Review Must Be Meaningful

Where human review is required or designed in, reviewers must be able to:

1. Access permitted source information and decision evidence.
2. Understand score/model nature, error margins, and uncertainties.
3. Receive new information or individual feedback.
4. Assess independently, **not merely rubber-stamp**.
5. Fix data, trigger recomputation, or change outcomes within authority.
6. Record rationale for conclusions, both when upholding and when reversing decisions.
7. Communicate outcomes and further appeal/check options where applicable.

If staff lack information or authority to alter outcomes, adding a "manual approval" step may simply mask an effectively automated workflow.

### 17.2. Designing Feedback Channels

A useful channel should:

- Be easy to find inside or beside the decision notice.
- Let users describe wrong data or facts needing review.
- Avoid demanding sensitive documents when less-intrusive verification works.
- Show request status and expected turnaround per policy.
- Route requests to someone capable of inspecting **the specific case**, not just a chatbot repeating old conclusions.
- Avoid unreasonable barriers, especially for children and users facing accessibility hurdles.

Specific response deadlines, rights to review, or remedies depend on sector and applicable law; do not invent one universal statutory deadline.

### 17.3. Review Flow Diagram

```mermaid
flowchart TD
    A["Individual receives decision and explanation"] --> B["Requests check or data correction"]
    B --> C["Proportionate request verification"]
    C --> D["Retrieve data/rules/model at decision time"]
    D --> E["Authorized person conducts independent review"]
    E --> F{"Error found or change needed?"}
    F -- "Yes" --> G["Fix data, recompute, or adjust outcome"]
    F -- "No" --> H["Record rationale to uphold and feedback"]
    G --> I["Notify outcome and update downstream systems"]
    H --> I
    I --> J["Store necessary trail and quality review"]
```

Some requests may require extra measures by law, such as suspending an action while under review. Whether and how that applies must be determined case by case.

## 18. How Do Data Subject Rights Relate?

Individual rights may relate to **information on decision-making, source data, inferred profiles, correction or erasure, objection or restriction of processing, and human review of outcomes** under statutory conditions.

### 18.1. Right to Be Informed

Depending on applicable requirements, individuals may need to know that automated processing/profiling is used, key purposes and consequences, and how to exercise rights. Notices should not obscure this behind jargon or sweeping claims like "all decisions may be AI-assisted."

### 18.2. Access and Rectification

If an evaluation relies on a wrong birthdate, corrected order status, or unsynced lesson, individuals may need ways to request source-data checks. Systems need **data lineage** to identify which outputs and decisions depend on modified sources.

### 18.3. Objection, Restriction, Erasure, and Choice Withdrawal

When an individual exercises a right or withdraws valid consent for a purpose, identify **downstream pipelines, copies, models, or subsequent decisions** affected within legal scope. Never treat source-data requests as merely flipping a UI flag.

### 18.4. Exercise Caution Regarding a "Right to Explanation"

The phrase **"right to explanation"** is used in diverse academic, governance, and legal senses. Avoid claiming every AI system must expose source code or identical individualized explanations, or that one statute universally confers an absolute right to explanation.

Under the GDPR, for example, providing meaningful information about logic involved, significance/envisaged consequences, and safeguards for certain automated decisions must be read within **the exact scope of those articles and context**. Additional duties may arise from sector rules, data rights, contracts, operational standards, and local laws.

## 19. Transparency Without Creating New Privacy Risks

An explanation workflow can inadvertently increase risk by:

- Saving every input and replica "to explain at any time."
- Exposing real profiles of other people as comparison examples.
- Sending sensitive user data to external generative models solely to draft explanations.
- Granting support staff access to unrelated private histories.
- Retaining explanation logs indefinitely.
- Disclosing overly detailed security logic that enables control bypass.
- Asserting unproven causes, compounding harm from bad inferences.

### 19.1. Data Minimization Options

| Need | Risky Approach | Options to Consider |
| --- | --- | --- |
| Reconstruct decisions | Copying full personal records into all logs | Store IDs, versions, and controlled data references |
| State reasons | Using a chatbot to guess from scores | Generate messages from verified reason codes |
| Compare cases | Showing users similar profiles | Aggregate statistics or suitable rule descriptions |
| Explain via partners | Sending full raw data to third parties | Send only minimal evidence with valid basis and safeguards |
| Track appeals | Recording all conversations permanently | Keep only relevant content, retention, and access per need |
| Monitor model drift | Accumulating everyone's full behavior | Design aggregate test metrics and controlled data samples |

**Privacy by Design** requires useful explanations built from necessary data, not an unbounded new privacy repository.

## 20. Data Sharing and Third-Party Decisions

A decision may depend on:

- Scores assessed by a vendor.
- SDKs collecting or processing usage signals.
- Models invoked over APIs.
- Business rules inside your organization.
- A partner performing verification and returning statuses.

During design, determine **which entity determines purposes, who processes under instructions, who supplies models, and who bears accountability for final outcomes** under applicable laws and contracts.

### 20.1. Pre-Integration Vendor Assessment

Ask:

1. Which outputs does the vendor return and how are they defined?
2. Is there documentation on usage conditions, error rates, affected groups, and limits?
3. Can results be reconstructed by model version, inputs, and timestamp?
4. Does the vendor supply reliable reason codes or appeal-support mechanisms?
5. Is data sent to them minimal, purpose-fit, protected, and retention-bound?
6. Do they reuse data to train, improve their own products, or share onward?
7. If models or terms change, who re-evaluates explanations and impacts?
8. Who handles remediation when a third-party result is wrong yet the organization used it to reject a user?

**"The vendor won't share the algorithm so we can't explain anything"** is a design risk that must be caught before integration, especially for high-impact decisions. Alternatives, auditability clauses, or restricting the model to advisory roles may be required.

## 21. Fairness, Bias, and Explaining to Vulnerable Groups

### 21.1. Bias from Data and Targets

A model predicting "low engagement" may flag users with low access because of **shared devices, shift work, weak connectivity, or accessibility needs**. If the system equates that label with low motivation and automatically cuts support, it creates unfair impacts.

Evaluate accuracy, target appropriateness, indirect proxy signals, and real-world effects across user groups.

### 21.2. Do Not Explain Using Sensitive Attributes Without Valid Need and Conditions

An explanation must not volunteer or infer health status, family life, financial condition, or protected traits merely because a model can infer them. If such factors relate to a decision, carefully evaluate necessity, processing basis, impact, and safe explanation design.

### 21.3. Children and Users with Varying Accessibility Needs

A message like "You are in the low-forecast group" can cause psychological harm, especially to children. Prefer **neutral, non-stigmatizing** language offering support and dialogue. Representation rights, age-appropriate notices, and autonomy must align with laws and context; never assume parents automatically get to view all private details of a child.

### 21.4. Measuring Explanation Usefulness

Test whether recipients understand **the decision, relevant data, limits, and next steps**. Test accessibility, language, readability, and support channels. Never collect unnecessary sensitive data merely to measure how well users "understood."

## 22. Privacy Impact Assessments (PIA/DPIA)

### 22.1. When to Screen for Deep Assessment

Notable triggers include:

- Automated decisions capable of significantly affecting rights, opportunities, finances, or service access.
- Large-scale monitoring, profiling, or combining multiple data sources.
- Inferring sensitive information or using children's data.
- Using health, biometric, or specially protected data under applicable law.
- Deploying new models, shifting thresholds, or integrating partner models.
- Using predictions to make decisions rather than merely suggesting support.
- Expanding viewers, processing locations, or decision-record retention.
- Signs of bias, complaints, or model quality degradation.

Mandatory duties for a **PIA, DPIA, or equivalent review** depend on legal regime and context. An impact assessment does not substitute for establishing a processing basis/conditions and cannot make improper processing lawful.

### 22.2. Key Questions

| Area | Questions |
| --- | --- |
| **Purpose** | Why is the decision automated? Is automation at this level truly needed? |
| **Processing basis** | Do source data and inferences meet applicable processing conditions? |
| **Sources and quality** | Where does data come from; what are error rates, missingness, or latency? |
| **Outputs and impact** | What is the final action? Who is affected and to what degree? |
| **Explainability** | Can it be explained truthfully, concretely, and understandably? |
| **Contestability** | Can individuals fix errors, respond, and receive authorized review? |
| **Bias** | How are accuracy and impacts evaluated across different user groups? |
| **Minimization** | Can we avoid profiling, reduce data, or use less intrusive rules? |
| **Security/sharing** | Who views data/models; what do vendors receive and do with it? |
| **Lifecycle** | How are logs, replicas, model outputs, and derived data retained/deleted? |
| **Monitoring** | Who tracks complaints, model drift, and explanation effectiveness? |

### 22.3. Post-Deployment Evaluation

Systems shift due to new users, fresh data, or real-world behavioral divergence. Monitor false positives/negatives, review-request rates, override rates, unexplainable cases, drift alerts, and events affecting vulnerable groups. Perform at an **appropriate aggregate level** where sufficient for governance.

## 23. Practical Scenario: Learning Platform and Certificate Issuance

### 23.1. Context

An online training platform uses automated rules to issue certificates after completing mandatory tasks. A learner finished all tasks yet received no certificate. The UI simply displays "Ineligible" with no resolution path.

The system comprises:
- Primary progress table.
- Queue updating submission results.
- Rule requiring completion of all mandatory tasks.
- Certificate-eligibility cache.
- Learner notification tool.

### 23.2. Questions to Investigate

1. Which task did the system record as incomplete?
2. Does the learner have submission proof or a recent action awaiting sync?
3. Which version of rules and mandatory-task lists applied?
4. Is there a valid exemption, extension, or adjustment workflow?
5. Is cached data stale?
6. Why did the notice omit next steps?
7. Who is authorized to inspect and adjust status when data is wrong?

### 23.3. Solution

- Separate statuses: "incomplete," "sync pending," and "needs review."
- Generate reason codes directly from decision conditions.
- Show missing requirements when the user is authorized to view them.
- Allow requesting a submission-record check.
- Log rule versions and trails for corrections/recomputations.
- Invalidate/check caches and update downstream systems after decision changes.
- Set retention and access controls for explanation logs instead of copying entire submissions everywhere.

**Scenario takeaway:** Transparency improves through clear rules and data lineage without needing complex AI. Explanation workflows must enable **spotting errors and fixing real outcomes**.

## 24. Practical Scenario: Predictive Learner-Support Score

### 24.1. Context

A platform deploys a model predicting support needs from learning progress and recent activity. Initially, scores were used solely to **suggest teachers reach out with help**. Later, a team proposes automatically disqualifying learners from scholarships if `support_score` exceeds a threshold.

### 24.2. Why Is This a Major Change?

| Dimension | Support Outreach | Automatically Restricting Opportunities |
| --- | --- | --- |
| **Purpose** | Allocate assistance resources | Render outcomes affecting entitlements |
| **Consequences** | May open extra support options | May harm opportunities |
| **Errors** | Can be checked and adjusted by teachers | Errors can trigger automated adverse results |
| **Explainability** | Explain why help is offered | Requires clearer criteria and stronger appeal procedures |
| **Human role** | Teachers proactively assess needs | Requires meaningful review evaluation and legal checks |
| **Privacy** | Data serving assistance | Risks reusing data beyond original purpose |

Never treat changing a threshold or adding one auto-reject line of code as a "minor change" when consequences to individuals have shifted.

### 24.3. Responsible Approach

1. **Pause using scores for adverse decisions** until purposes, basis, impacts, and applicable conditions are assessed.
2. Analyze reliability, error rates, proxy signals, and impacts across learner groups.
3. Define independent, transparent, appropriate scholarship criteria rather than defaulting to support-need scores.
4. If using a model in an appropriate role, limit it to **advisory** or controlled assistance; authorized people must understand data and decide independently.
5. Design safe notices and feedback mechanisms, avoiding labeling learners "incapable" based on model scores.
6. Re-examine collection, retention, replicas, sharing, and related data subject rights.

**Lesson:** A well-explained model can still be misused for an inappropriate purpose. Explainability must pair with **purpose governance and outcome action governance**, not algorithm quality alone.

## 25. Practical Scenario: Transaction Verification and Protecting Security Rules

A financial app temporarily holds an anomalous transaction for verification. A user asks "Why was my transaction blocked?" Security worries that explaining every detection threshold would let attackers evade controls.

### 25.1. Two Needs to Balance

- **Transparency and appeal needs:** Users need status, verification steps, appropriate timing or support channels, and ability to fix wrong data.
- **Security needs:** Avoid exposing fraud signals, others' data, or details degrading control effectiveness.

### 25.2. Designing Multi-Layer Explanations

**For users:** "Your transaction is awaiting additional verification under security procedures. You can verify transaction details and complete verification in the app or contact support via official channels." Use this wording only when that is genuinely the system state.

**For authorized reviewers:** Store internal reason codes, needed features, data sources, rule/model versions, and verification evidence.

**For audits:** Document purposes, processing conditions, control effectiveness, error rates, false holds, and correction/recovery mechanisms where needed.

No single disclosure level fits all financial decisions. Sector-specific notification duties or explanation rights must be evaluated before deciding what information may be withheld.

## 26. Automated Decision Explanation Design Checklist

- [ ] **Final decisions** and individual impacts are identified, not just algorithm/model names.
- [ ] Rules, predictive models, advisory prompts, and fully automated decisions are distinguished by **actual role**.
- [ ] Purpose, processing basis/conditions, data sources, and output usage have been assessed.
- [ ] Only necessary fields are collected, used, and stored; no redundant profiles or logs created solely to explain.
- [ ] A diagram maps source data, transformations, thresholds, rules/models, and final actions.
- [ ] Data/rule/model versions enable reconciling past decisions within permitted retention bounds.
- [ ] Reason codes, when used, originate from **actual conditions/evidence**, not AI-guessed prose.
- [ ] Explanations distinguish facts, inferences, probabilities, and limits.
- [ ] Causation is never claimed when only correlation or feature importance exists.
- [ ] Notices include outcome, relevant factors, inspectable data, and next steps.
- [ ] Explanations are readable and suited to language, accessibility, and recipient groups.
- [ ] Information is layered across users, reviewers, and audits with per-layer access control.
- [ ] Mechanisms exist for data correction requests, appeals, or **meaningful** human review when needed.
- [ ] Reviewers have evidence, training, time, and authority to change outcomes where appropriate.
- [ ] Bias, missing data, latency, model drift, and impacts on children/vulnerable groups are considered.
- [ ] Coordination workflows exist with model vendors, processors, and business teams when decisions are contested.
- [ ] Data disclosed in explanations is bounded to avoid exposing others' info or breaking safeguards.
- [ ] Retention, access control, replicas, derived data, and deletion of decision logs are managed.
- [ ] Needs for PIA/DPIA or equivalent review are assessed when risk or impact rises.
- [ ] Decision owners, model owners, and periodic explanation review schedules are assigned.

## 27. Common Misconceptions

**"Using AI guarantees a fully automated decision."** Incorrect. AI may only assist; simple rules can also render final decisions. Examine the human role and real consequences.

**"Having an approve button removes automated decision-making."** Not by default. Without authority, time, or evidence to review independently, human involvement may be nominal.

**"Explaining a model means publishing full source code."** Not necessarily. Determine what information users genuinely need to understand outcomes and exercise rights, while protecting others' data and legitimate interests.

**"SHAP or LIME reveals the true cause of a decision."** Not automatically. These are explanation approximations with assumptions/limits; attributions do not prove causality.

**"High-accuracy models need no explanation."** Incorrect. Evaluate per-group/contextual reliability, impact, data sources, rights, and error-correction paths.

**"A risk score is a fact about a person."** Incorrect. Scores are computed/inferred outputs, prone to error, and must not become definitive personal labels.

**"Having a reason code in the database means the user understands."** Incorrect. Translate codes into accurate, readable, contextual explanations backed by support channels.

**"Using a chatbot to write explanations is always friendly and accurate."** Incorrect. Chatbots can fabricate reasons unless strictly grounded in verified evidence.

**"Automated decisions carry identical explanation rights in every country."** Incorrect. Specific duties vary by law, sector, impact level, and processing type.

**"Transparency requires revealing all fraud thresholds."** That does not follow. Balance explanation/rights duties with security protection and sector rules where applicable.

**"Keeping all records forever improves explainability."** Incorrect. Traceability must pair with minimization, retention limits, and data protection.

**"If a model states clear reasons, the decision is definitely fair."** Incorrect. A decision can be explainable yet rest on unsuitable purposes, data, or criteria.

**"Appeals just mean re-running the model on old data."** Insufficient. Consider new data, errors, exceptions, purposes, and independent human override authority when needed.

## 28. Self-Check Questions

1. Distinguish an **advisory tool** from an **automated decision process** by actual outcome. Why examine the human role?
2. A system withholds a certificate. Which details do you need to accurately explain the reason to the learner?
3. Why store rule/model versions and data references at decision time instead of viewing only today's state?
4. How do global and local explanations differ?
5. A tool outputs a high SHAP value for evening study. Can you state evening study **causes** poor results? Why or why not?
6. If a model predicts support need at 0.72, why avoid saying the learner is "definitely weak"?
7. From what source must reason codes be generated to stay faithful to decisions?
8. A chatbot produces "you are missing Assignment 4," yet the pipeline never uses assignment counts. What is the flaw?
9. A user submitted an assignment, yet the system flags it missing. Which components should you inspect?
10. What characteristics make human review meaningful rather than nominal?
11. Why distinguish user explanations from audit evidence?
12. What actions should an appeal workflow support beyond displaying a static message?
13. When a predictive score originally used for support invitations is repurposed to auto-reject scholarships, what must be reassessed?
14. How do you explain a transaction under verification while protecting confidential security signals?
15. Can decision logs and input profiles be kept indefinitely for future explanations? What must be evaluated?
16. When a model vendor cannot provide reliable reasons, what options should the organization evaluate?
17. Why test impacts on users with weak Internet, children, or differing accessibility conditions?
18. In what ways can explanations increase privacy risk?
19. Does a privacy impact assessment replace establishing a legal basis for processing?
20. Name the minimum components of a decision notice enabling individuals to know **what happened, why, and what to do next**.

**Answer Hints:**

1. Suggestions need not be final outcomes, whereas automated decisions may apply direct effects; participants must have substantive review/override capability to count as decision-makers.
2. Status of mandatory tasks, submitted records, rule version, sync lag, exceptions, and verification channel.
3. Sources/rules change over time; current data cannot automatically explain past decisions.
4. Global describes general behavior; local describes factors for a specific case.
5. No. Feature contribution/approximation does not prove causal relationships.
6. Scores are estimates with error/limits, not comprehensive conclusions about a person.
7. From actual evidenced conditions, data, and applied steps tied to the decision version.
8. The explanation fabricated a cause, potentially misleading users and blocking fixing the real issue.
9. Progress source, queues, rule version, cache, timestamps, and submission events.
10. Information, training, time, authority to disagree, independent assessment, and rationale trails.
11. Users need plain info and actions; audits need protected, reproducible technical details.
12. Data correction, submitting valid evidence, routing to authorized staff, receiving outcomes, and workflow follow-up.
13. Purpose, basis, consequences, error rates, fairness, rights, and human review requirements.
14. State status and verification channel; keep internal detection details restricted to authorized staff.
15. Not by default; requires retention purpose, basis, duration, minimization, access control, and rights handling.
16. Demand evidence/audits, restrict to advisory use, choose alternatives, or avoid deploying for high-impact decisions.
17. Missing data or proxy signals can skew models and cause disproportionate harm.
18. Logging excess data, leaking others' info, sending to external generators, over-retaining, or exposing sensitive signals.
19. No. PIA/DPIA evaluates impact; it does not create legal grounds.
20. Outcome and timing, main evidenced factors, notable limits, and how to inspect/fix/request review.

## 29. Key Takeaways

- **Automated decisions** must be evaluated by **actual role and consequences** for individuals, not merely whether AI is used.
- **Helpful explanations** accurately state the outcome, relevant data/criteria, model limits, and next steps; never use plausible-sounding prose unbacked by evidence.
- **Technical explainability does not equal causation.** Scores, labels, and feature importance are not definitive truths about people.
- **Meaningful appeal and review** require data, accountable people, and authority to alter outcomes where appropriate; a nominal approve button is insufficient.
- **Transparency must pair with Privacy by Design**: limit source data, protect logs/replicas, avoid exposing others' info, and govern recipients and data lifecycles.
- **Specific obligations depend on law and impact**, especially for solely automated processing, children, sensitive data, or decisions with significant effects.
- Final check question: **"Can an affected person understand what was decided, why, which data might be wrong, and what they can actually do to request verification or correction?"**
