# Cross-team calibration

In information security risk management, multiple units often assess the same system or risk scenario together. The information security team may see technical exploitability, the business unit focuses on customer impact, operations pays attention to downtime, while risk management ensures results comply with shared methodology. If each team interprets rating scales in its own way, the same situation can receive vastly different ratings.

**Cross-team calibration** is the process of helping assessment teams consistently apply criteria, scales, assumptions, and evidence interpretation when conducting qualitative risk assessments. This process clarifies the reasons behind discrepancies, aligns understanding of rating levels, and improves comparability of results across units, services, and points in time.

In SECURITY_GOVERNANCE_RISK, calibration supports risk identification and assessment, impact determination, comparison against risk appetite, response selection, and residual risk tracking. It is an assessment quality governance activity; it must ensure consistency while preserving legitimate differences arising from the context of each asset or service.

## 1. What is calibration and what problem does it solve?

Calibration is typically performed when multiple individuals or teams use the same assessment methodology yet produce differing results. The goal is to determine whether those differences stem from:

- Differing interpretations of criteria or level descriptions.
- Input evidence that is dissimilar or incomplete.
- Differing assumptions about threats, vulnerabilities, controls, or timeframes.
- Differing assessment scopes.
- Assessor experience, expertise, or biases.
- Inconsistent application of rating scales.
- Genuine differences across units, assets, or operating environments.

Calibration helps separate variance caused by methodology application from actual differences in risk. If two teams assess the same scenario on the same evidence yet interpret “high likelihood” differently, definitions and benchmark examples must be clarified. If two systems differ in exposure, controls, or dependencies, differing results can be completely justified.

Calibration is not an activity forcing every team to produce the same score. Results must be consistent with criteria and evidence, while rating levels can differ when risk context differs.

### Brief example

The technical team rates the likelihood of privileged account compromise as “high” because the system has remote access paths and some accounts lack strong authentication. The business unit rates it “medium” because no incident was recorded in the past year. The two teams may be using two different bases: one looks at exploitation conditions, while the other relies heavily on incident history.

In the calibration session, parties need to confirm over what timeframe the likelihood scale requires estimating probability, based on what exposure conditions and evidence, and clarify that incident history is used as one input source rather than the sole criterion. Once aligned, teams can reassess under the same standard.

## 2. Distinguishing calibration from related activities

Calibration relates to methodology standardization, assessment review, and risk approval, yet each activity has a distinct purpose.

| Activity | Objective | Output |
|---|---|---|
| Methodology standardization | Define scales, terminology, criteria, and shared rules | Criteria set and assessment guidelines |
| Calibration | Synchronize how teams understand and apply the methodology | Shared interpretation, benchmark examples, and agreed decisions |
| Peer review | Check quality of a specific assessment | Comments, findings, and revision proposals |
| Moderation | Resolve differing viewpoints and identify the authorized decision-maker | Substantiated conclusion and disagreement record |
| Risk acceptance | Authorized decision on retaining residual risk | Acceptance decision with conditions, timeframe, and accountable party |
| Reassessment | Update risk levels when data or context changes | Updated assessment results and change history |

A calibration session may identify an assessment needing revision, yet risk acceptance decisions must still follow proper authority. Participants agreeing on how to score does not grant them authority to accept risk on behalf of the owner or management.

## 3. Why do teams often assess inconsistently?

Discrepancies across teams can emerge even when everyone acts in good faith and has expertise. Common causes include:

### Unclear level definitions

Words like “low”, “medium”, “high”, “rare”, or “critical” can be interpreted differently. Without observable descriptions, assessors easily rely on intuition or personal experience.

### Using different evidence and timeframes

One team may examine data from the past 12 months, while another relies on multi-year trends or future scenarios. Assessing likelihood without aligning on a reference timeframe typically produces incomparable results.

### Confusing inherent risk with residual risk

One team evaluates likelihood and impact before controls, while another already accounts for existing measures. The two results lack a common baseline and cannot be directly compared.

### Assessing likelihood solely on incident history

No recorded incident does not mean low likelihood. The organization may not have detected or reported events, may have too short an observation window, or the threat environment may have changed.

### Assessing impact from a functional silo perspective

Technical teams may focus on affected server counts, business looks at revenue and customers, legal focuses on obligations, and privacy evaluates data types. Without aggregating impact dimensions, the rating may miss a vital part.

### Inconsistent scope and scenarios

One team assesses a standalone application, while another assesses the entire service including vendors, data, identity, and dependent systems. Different results can originate from differing assessment boundaries.

### Cognitive biases

Assessors can be influenced by recent incidents, prominent events, faith in technology, schedule pressure, leadership expectations, or a desire to avoid reporting high risk levels. These biases must be recognized and controlled.

## 4. Foundations needed before calibration

Calibration will struggle to deliver results if the organization lacks shared methodology and criteria. Before holding a working session, confirm the following components.

### 4.1. Glossary and assessment scope

Teams must align on definitions of asset, threat, vulnerability, risk event, likelihood, impact, control, inherent risk, and residual risk. Clearly specify whether an assessment examines a unit, system, service, process, or specific scenario.

### 4.2. Likelihood scale

The scale should describe each level using applicable indicators or probability ranges. If using a reference timeframe, state that timeframe explicitly.

Illustrative example:

| Level | Name | Sample interpretation |
|---|---|---|
| 1 | Rare | Unlikely within reference timeframe; requires exceptional conditions or bypassing multiple barriers |
| 2 | Unlikely | Could occur but infrequently; requires several specific conditions |
| 3 | Possible | Plausible scenario and conditions exist in current operations |
| 4 | High likelihood | Favorable conditions already exist or event could appear multiple times |
| 5 | Almost certain | Event has occurred or is occurring frequently, or conditions make the event hard to avoid |

Descriptions must be tailored to the organization's methodology. Avoid using level names lacking application criteria or mixing probability with frequency and control maturity.

### 4.3. Impact scale

Impact should be assessed across appropriate dimensions, such as:

- Financial loss.
- Service and operational disruption.
- Information confidentiality, integrity, and availability.
- Privacy and customer rights.
- Legal, regulatory, and contractual obligations.
- Reputation, trust, and partner relationships.
- Human safety where relevant.

Illustrative example:

| Level | Name | Sample interpretation |
|---|---|---|
| 1 | Negligible | Very minor effect, handled in routine operations, no significant disruption |
| 2 | Minor | Effect limited to a team or process, rapidly recoverable |
| 3 | Moderate | Significant disruption or loss within unit scope, requiring coordination |
| 4 | Major | Affects multiple units, customers, or important services; requires leadership involvement |
| 5 | Critical | Widespread or prolonged impact, potentially threatening critical objectives or creating major legal consequences |

If the organization uses quantitative thresholds like downtime or loss values, identify data sources, measurement units, and threshold approvers.

### 4.4. Score combination rules

If the methodology uses a likelihood-and-impact matrix, clearly state how the two dimensions combine to determine risk level. For instance, the organization may use a product, matrix table, or escalation rule when one dimension reaches a severe threshold.

Do not arbitrarily alter calculation methods across teams. If priority rules exist for legal, privacy, or human safety impacts, publish those rules prior to assessment.

### 4.5. Rules for evaluating controls

Specify how existing controls are evaluated: is design suitable, is the control operating, is evidence sufficient, and what is the coverage scope? Do not automatically lower scores simply because a control is documented on paper.

## 5. Preparing for a calibration session

A calibration session is effective when objectives, participants, data, and a facilitator are clearly established.

### Selecting scope

Start with one risk group or one service type involving multiple units. Avoid packing too many disparate topics into one session if participants lack time to examine evidence.

### Selecting reference cases

Prepare several representative scenarios for low, medium, and high levels, including cases that previously caused disagreement. Each case needs a unified description, scope, timeframe, data, and assumptions. Anonymized real situations or simulated cases can be used.

### Sending pre-read materials

Participants should receive in advance:

- Objectives and scope of the calibration session.
- Methodology and scale versions.
- Scenario descriptions or risk records.
- Evidence, assumptions, and data limitations.
- Template for recording rating scores and rationale.
- Disagreement resolution rules and conclusion authority.

### Participant composition

Depending on the topic, include representatives from information security, business owners, operations, asset or data owners, risk management, and relevant specialist functions. Participants must understand their role and have the mandate to provide evidence or confirm context.

### Facilitator role

The facilitator must remain neutral, understand the methodology, and be able to ask for rationale explanations. They manage time, ensure every perspective is heard, record unresolved points, and escalate issues beyond team authority to the right level.

## 6. Cross-team calibration process

A reference process can be carried out in ten steps.

### Step 1: Confirm methodology and version

The facilitator confirms everyone is using the same scale version, matrix, definitions, and control evaluation rules. If recent changes occurred, highlight those changes and their effective date.

### Step 2: Present the shared scenario

Read the same risk description, scope, and timeframe. Clarify assets, threats, vulnerabilities, potential events, consequences, and relevant controls. Do not let each team inject unrecorded assumptions.

### Step 3: Independent assessment

Each team independently rates likelihood, impact, and risk level under agreed criteria. Collect initial scores before discussion to reduce influence from senior-ranking individuals or whoever speaks first.

### Step 4: Compare results

Consolidate scores by dimension and display variance. Distribution tables, charts, or matrices can pinpoint where team ratings diverge. Do not compare overall scores alone, as identical overall scores can mask differences in likelihood and impact.

### Step 5: Request evidence explanations

Each team presents:

- Selected level and applied criteria.
- Supporting evidence.
- Assumptions and reference timeframe.
- Controls taken into account.
- Confidence level and missing data.

### Step 6: Identify sources of disagreement

Classify disagreement as differences in facts, scope, assumptions, criteria interpretation, calculation, confidence level, or expert opinion. Classification helps address the root cause rather than arguing solely over numbers.

### Step 7: Compare against benchmark examples

Compare the case under review with approved reference examples. If examples are no longer suitable or reveal gaps in the scale, log the need to update the methodology.

### Step 8: Align or escalate

Teams may agree on a rating after clarifying evidence and criteria. If substantiated disagreement persists, document viewpoints, reasons, and the authorized decision-maker per process. Do not force consensus just to end the meeting.

### Step 9: Record outcomes and lessons

Save initial scores, final scores, reasons for changes, evidence, assumptions, participants, decisions, and open issues. If scales or benchmark examples need updating, assign an owner and approval workflow.

### Step 10: Monitor application

Incorporate conclusions into guidance, training sessions, and subsequent assessments. Sample new assessments to confirm shared understanding is being applied consistently.

### Workflow

1. Select scope and scenarios.
2. Prepare scales and evidence.
3. Conduct independent team assessments.
4. Compare results by dimension.
5. Analyze causes of variance.
6. Match against criteria and benchmark examples.
7. Align or escalate decision.
8. Document outcomes and update guidance.
9. Monitor consistency in the next cycle.

## 7. Handling disagreements in a calibration session

Do not start by asking “which score is right?”. First identify what the teams actually disagree on.

### Disagreement on facts

For example, one team thinks privileged accounts have MFA while another says some accounts lack coverage. Inspect configurations, account inventories, and operational evidence before deciding the score.

### Disagreement on scope

One team assesses the application while another assesses the full service. Align on assessment boundaries or split into separate scenarios to avoid mixing multiple scopes.

### Disagreement on timeframe

One team examines likelihood over 12 months while another examines the system lifecycle. Apply the same timeframe per methodology. If multiple horizons must be analyzed, record them as separate assessments.

### Disagreement on level interpretation

If two teams interpret “possible” differently, compare against definitions and benchmark examples. If definitions are insufficiently clear, the methodology owner must update documentation and announce the new version.

### Disagreement on controls

One team believes a control reduces likelihood while another argues it has not been tested. Evaluate control design, coverage scope, frequency, evidence, and failure history.

### Disagreement on severity

One team looks at financial loss while another examines privacy or legal obligations. Evaluate each impact dimension per methodology, then apply the approved aggregation rule. Do not ignore a severe dimension simply because other dimensions are low.

### Persistent expert disagreement

If evidence is insufficient or specialists hold differing views, record both arguments, confidence levels, and data needed. The concluding authority must state their rationale. If inconclusive, retain a provisional conservative rating and set a re-review deadline per process.

## 8. Should assessment scores be averaged?

Averaging team scores can yield a neat number yet often hides the cause of disagreement. For example, one team rates likelihood at 1 and another at 5; the average is 3, yet it fails to explain why the two assessments are far apart.

Before aggregating scores:

1. Confirm teams assessed the same scenario and same timeframe.
2. Verify each score has rationale and applies the right scale.
3. Determine whether variance reflects genuine differences.
4. Resolve or document disagreements.
5. Use aggregation only if the methodology specifies it clearly and it suits the scale type.

With ordinal scales like low, medium, high, do not assume equal intervals between levels to compute arithmetic means. If the organization uses statistical methods to measure inter-rater agreement, choose methods appropriate to rater count, scale type, and sample size; statistical metrics support analysis but do not replace expert review.

When multiple impact dimensions exist, preserve per-dimension scores and the aggregation method. A single overall score should not erase information on legal, privacy, human safety, or critical service impacts.

## 9. Techniques to improve consistency

### Anchor examples

Build sample situations for each rating level. Examples must be concrete enough for assessors to recognize conditions, evidence, and rating rationale. Each example must state assumptions and applicability scope.

### Independent rating before discussion

Collect initial assessments separately before revealing group results. This uncovers genuine differences and reduces bandwagon or seniority effects.

### Dimension-by-dimension calibration

Discuss likelihood, impact, and control effectiveness separately before examining overall scores. This helps pinpoint the exact dimension causing variance.

### Boundary case analysis

Select situations sitting between two levels or near threshold transitions. These are typically where definitions are unclear or teams apply them differently.

### Role-based training

Assessors must understand the methodology and possess relevant competence. Training should use realistic scenarios, asking learners to explain why a level was chosen and what evidence could change the result.

### Data-driven calibration

Compare assessments against incidents, testing, audit findings, and operational data. Historical data can reveal patterns of systematic under-scoring or over-scoring, though detection capability and threat environment shifts must be factored in.

### Scale version management

Each criteria set needs a version code, effective date, owner, change history, and transition guidance. When changing definitions, assess impact on open records or prior results.

## 10. Measuring consistency across teams

Organizations can track consistency using quantitative metrics and qualitative reviews.

| Metric | Interpretation | Considerations |
|---|---|---|
| Exact agreement rate | Percentage of cases where teams pick the exact same level | Easy to understand but treats a 1-level gap the same as a multi-level gap |
| Adjacent agreement rate | Percentage of results differing by no more than one level on an ordinal scale | Must be paired with tracking severe discrepancies |
| Inter-team confusion matrix | Shows which team tends to score higher or lower than others | Useful for detecting systematic tendencies |
| Score dispersion | Degree to which ratings vary within the same scenario group | Must account for scale nature and number of ratings |
| Post-calibration revision rate | Shows how often initial results need clarification or adjustment | High rate may reflect unclear scales or complex scope |
| Unresolved disagreement rate | Number of cases still holding differing views after session | Needs owner, deadline, and decision escalation path |
| Substantiated record rate | Degree to which results link to evidence, assumptions, and rationale | Measures quality, not just consensus rate |

Absolute consensus should not be targeted for every case. High agreement lacking evidence may signal groupthink. Conversely, substantiated disagreement may show teams identified distinct impacts that belong in the record.

If using statistical agreement coefficients, record scale type, rater count, sampling method, and interpretation limits. Do not compare coefficients from differently designed datasets without examining conditions.

## 11. Roles and responsibilities

Calibration requires a methodology owner, assessment participants, and a decision mechanism when disagreements cannot be resolved at team level.

| Role | Typical responsibilities |
|---|---|
| Risk methodology owner | Maintains scales, glossary, benchmark examples, and calibration rules |
| Risk management function | Coordinates schedules, consolidates results, tracks variance, and reports trends |
| Information security | Provides technical evidence; assesses threats, vulnerabilities, and controls |
| Business / service owner | Confirms scope, impact, objectives, and operational dependencies |
| Asset / data owner | Provides information on value, sensitivity, access rights, and obligations |
| Operations / IT | Provides configurations, logs, control performance, and recovery capability |
| Legal / compliance / privacy | Clarifies relevant specialist impacts and obligations |
| Facilitator | Ensures fair process, records disagreements, and keeps discussion criteria-focused |
| Authorized authority | Concludes issues exceeding team authority and approves changes per charter |
| Internal audit | Independently assesses methodology and evidence; does not replace assessment owners |

### Illustrative RACI

RACI stands for Responsible (executes), Accountable (ultimately accountable), Consulted (provides input), and Informed (kept updated).

| Activity | Risk management | Information security | Business / operations | Methodology owner | Authorized leadership |
|---|---|---|---|---|---|
| Maintain scales and benchmark examples | R | C | C | A | I |
| Select calibration scenarios | R | C | C | A | I |
| Independent assessment | C | R | R | I | I |
| Variance analysis | R | C | C | A | I |
| Conclude expert disagreements | R | C | C | A or escalate | I |
| Approve methodology changes | C | C | C | R | A per charter |
| Monitor consistency levels | R | C | C | A | I |

The matrix must be tailored to organizational structure. Facilitators do not automatically hold authority to alter scores or accept risk; authority must be explicitly defined.

## 12. Evidence to retain after calibration

Calibration records must enable others to understand why teams initially had differing results and what rationale led to the final conclusion.

A record should contain:

- Objectives, scope, and execution date.
- Methodology, scale, and matrix versions used.
- List of participants and roles.
- Scenarios, data, assumptions, and reference timeframe.
- Initial independent scores by dimension.
- Evidence and rationales from each team.
- Root-cause analysis of variance.
- Aligned results or escalation decisions.
- Final scores and reasons for adjustment.
- Remaining dissenting opinions, decision-maker, and rationale.
- Changes required to methodology or benchmark examples.
- Accountable owners and action deadlines.
- Re-review or application-check dates.

Records must be stored per organizational security and retention policies. If scenarios contain customer data or sensitive information, minimize sensitive data in calibration documents and restrict access.

### Calibration logging table template

| Field | Content to record |
|---|---|
| Calibration session ID | Working session identifier |
| Risk scenario ID | Link to risk record |
| Methodology version | Applied scales and matrix set |
| Scope / timeframe | Target subjects and reference period |
| Initial scores | Per-team scores for likelihood, impact, and relevant dimensions |
| Rationale | Evidence and assumptions |
| Cause of variance | Facts, scope, criteria, controls, or specialist perspective |
| Conclusion | Aligned level or escalation decision |
| Final score | Result after review |
| Dissenting notes | Remaining differing viewpoints and reasons |
| Actions | Owner, deadline, and expected outcome |

## 13. Practical example: calibrating privileged account risk assessment

An organization has multiple teams assessing the scenario “an attacker compromises a privileged account and accesses customer data”. The scenario covers remote admin accounts, identity systems, the customer data repository, and authentication and logging measures.

### Initial assessment results

| Team | Likelihood | Impact | Initial rationale |
|---|---:|---:|---|
| Information security | 4 – High | 5 – Critical | Accounts lack strong authentication and customer data is centralized |
| IT operations | 2 – Unlikely | 4 – Major | No incidents recorded and an account management process exists |
| Business | 3 – Possible | 5 – Critical | If access succeeds, many customers could be affected |

Initial scores show significant disagreement on likelihood. Impact also varies slightly, though all three teams recognize major consequences.

### Clarifying evidence

During the calibration session, teams confirm they are assessing the scenario over 12 months and evaluating residual risk after existing controls. Operations provides account inventories, MFA configurations, and review results. Information security provides privilege testing results and data on remote access paths. Business confirms data scope and potentially affected customer counts.

Findings show the provisioning process exists yet missed several legacy accounts; logging exists yet alerts were not thoroughly tested. An absence of recorded incidents is insufficient to rate likelihood as low.

### Post-calibration results

Teams re-apply shared likelihood definitions and evaluate control effectiveness based on evidence. The illustrative outcome aligns at likelihood 3 – Possible and impact 5 – Critical. The final score still requires confirmation by the risk owner per organizational methodology.

If one team still believes likelihood is higher due to unverified technical information, that opinion is recorded and assigned a verification task. Once new evidence arrives, the record can be reassessed.

### Post-calibration actions

- Review and remove unnecessary privileged accounts.
- Complete MFA and session management across all in-scope accounts.
- Test alerts and retain operational evidence.
- Update benchmark examples for the corresponding likelihood level.
- Train teams on evaluating controls and historical data.
- Sample new assessments to confirm consistent application by teams.

This example shows how calibration improves outcomes by clarifying criteria and evidence. It also uncovers control gaps and turns assessment findings into governance actions.

## 14. Calibration schedule and trigger events

Organizations can run calibration periodically or when significant changes occur. Frequency depends on risk levels, number of teams, pace of change, and methodology maturity.

Events that may trigger calibration include:

- Issuance or revision of scales, matrices, and criteria.
- Expanding assessments to new units, countries, or domains.
- Discovering large cross-team variances across multiple cycles.
- Major incidents or audit findings tied to assessment practices.
- Shifts in threat landscape, technology, or operating model.
- Changes in risk appetite or acceptance criteria.
- Introducing new assessment tools or data sources.
- Many assessments getting adjusted after independent review.

Calibration findings must be fed back into methodology docs and training. Do not merely run workshops without turning lessons into actionable guidance for future assessments.

## 15. Metrics for tracking calibration effectiveness

Several metrics help monitor quality and effectiveness:

- Exact agreement rate across teams on reference scenario sets.
- Rate of results differing by more than one level.
- Rate of assessments requiring post-review adjustment.
- Count of unresolved disagreements and backlog aging.
- Rate of records with complete evidence, assumptions, and rationale.
- Rate of teams completing methodology training.
- Number of scale or benchmark example updates triggered by detected ambiguity.
- Rate of post-calibration assessments still misapplying criteria.
- Recurrence rate of the same disagreement type across cycles.

Metrics should be analyzed by risk group, unit, and criteria type. If one team consistently scores higher than others, examine both specialist differences and the possibility they are spotting risks other teams miss.

## 16. Common mistakes

- **Forcing teams to match scores:** creates artificial consensus and loses genuine difference information.
- **Averaging to end debate:** masks wide variances and their underlying causes.
- **Failing to align scope:** comparing assessments covering different scenarios or timeframes.
- **Using level names without criteria:** leaves outcomes dependent on personal intuition.
- **Relying solely on historical incident counts:** ignores vulnerabilities, exposure, and undetected incidents.
- **Letting senior officials steer scores:** undermines independence of initial ratings.
- **Ignoring actual control execution:** lowering scores based on controls existing only on paper.
- **Omitting impact dimensions:** loses visibility into data, customer, obligation, and operational impacts.
- **Failing to log dissenting views:** leaves future readers unaware of why decisions were made.
- **Fixing scores without updating methodology:** allows the exact same disagreement to recur.
- **Measuring effectiveness solely by agreement rate:** encourages groupthink instead of evidence-based assessment.
- **Skipping post-workshop application checks:** leaves unknown whether calibration improved real outcomes.

## 17. Checklist for a calibration session

Before and after a working session, the facilitator can verify:

- Objectives, scope, and scenarios are defined.
- All teams use the same methodology version.
- Definitions of likelihood, impact, and risk level are clear.
- Assessment timeframe and assumptions are agreed upon.
- Evidence is prepared and sourced.
- Teams rated independently prior to discussion.
- Divergent scores are examined dimension by dimension.
- Causes of disagreement are categorized.
- Conclusions rest on criteria and evidence.
- Unaligned viewpoints are logged and escalated when needed.
- Final scores and reasons for changes are recorded.
- Methodology updates, training, and follow-up actions have owners.

## 18. Conclusion

Cross-team calibration helps organizations apply qualitative risk assessment methodology consistently. This process clarifies criteria, scope, assumptions, and evidence, thereby explaining and addressing discrepancies across teams. Good calibration improves comparability of results, supports governance decisions, and raises record quality for oversight and audit.

To sustain effectiveness, organizations need clear scales, reference examples, independent assessment procedures, disagreement moderation mechanisms, conclusion authority, and solid evidence. Calibration outcomes must translate into methodology improvements, training, and application checks in subsequent cycles. Thus, risk assessments across the organization can stay methodologically consistent while accurately reflecting differences in each context.
