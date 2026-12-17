# Assessing Likelihood and Impact

In information security risk governance, a scenario can only be prioritized properly when the organization understands two things: how likely the scenario is to occur and the severity of its consequences if it occurs. One vulnerability may be easy to exploit yet affect only a low-value asset; another event may be rare yet disrupt an essential service or expose sensitive data at scale. Assessing likelihood and impact places both aspects within a single methodology to compare, prioritize treatment, and make decisions.

**Likelihood** is the level of probability that a risk event will occur within a defined timeframe and context. **Impact** is the severity of consequences for the organization's objectives, assets, people, customers, and obligations if the event occurs. Both factors must be evaluated based on a specific scenario, appropriate data and evidence, and approved scale definitions.

Within the SECURITY_GOVERNANCE_RISK module, this practice connects asset identification, scenario description, threat and weakness analysis, control evaluation, determination of inherent and residual risk, and comparison against risk appetite. The goal is to produce an explainable, repeatable assessment rather than intuitive guessing.

## 1. Practice Objectives and Deliverables

Upon completion, learners can:

- Describe a risk scenario using cause, event, and impact.
- Define scope, assessment timeframe, and assumptions.
- Assess likelihood using indicators of threats, exposure, exploitability, and control effectiveness.
- Assess impact across confidentiality, integrity, availability, financial, operational, legal, customer, and reputational dimensions.
- Apply rating scales and risk matrices using consistent rules.
- Distinguish inherent risk, actual residual risk, and target residual risk.
- Document evidence, confidence levels, data limitations, and rationale for selected ratings.
- Propose actions, owners, timelines, and reassessment conditions.

Practice deliverables include a complete risk record, likelihood/impact scoring sheet, risk rating matrix, assessment rationale, appetite comparison result, and treatment plan.

## 2. Capstone Scenario

An online service enterprise operates a customer portal for viewing profiles and transaction history. The portal uses an API to retrieve data by profile ID. The data is classified as Confidential, containing customer identifying details and transaction history. The service operates continuously and is used by multiple business units.

During testing, the development team discovered the API accepts a profile ID from the request without adequately verifying user ownership of each profile. Authenticated users can attempt changing the profile ID to access data outside their authorization. The API enforces token authentication, encrypted connections, and a WAF; however, these measures do not prove that per-profile authorization is properly checked.

Assumed scenario facts:

- The API is accessible over the Internet and serves customers across multiple regions.
- An attacker requires a valid account or must compromise a valid account to submit requests.
- Security testing uncovered missing authorization checks on several endpoints in the same functional group.
- No evidence currently confirms unauthorized customer data access has occurred in this scenario.
- Current logs record logins and partial requests, yet are insufficient to verify full profile access history per principal.
- The engineering team can add service-layer authorization checks, cross-account access tests, and improved logging.

This is a simulated scenario for practice. Facts, thresholds, and scoring results below apply only to this example; real-world work must substitute organizational data.

## 3. First Step: Define Context and Scope

Do not score immediately before clearly identifying the subject, objectives, and assessment timeframe. The same scenario may carry different likelihood and impact between a test system and production, or between a subset of customers and the entire customer base.

### Context Information to Define

| Component | Question to Answer | Simulated Scenario |
|---|---|---|
| Business objective | Which activity must be protected? | Customers access only profiles they own |
| Assets | Which data, systems, or services are affected? | Profile API, customer portal, transaction database |
| Owner | Who is accountable for the asset and risk? | Customer service owner |
| Scope | Which environments, endpoints, users, and data are in scope? | Production API and profile retrieval endpoints |
| Timeframe | Over what period is the assessment conducted? | Next 12 months, or until a material change occurs |
| Boundaries | Which systems are in/out of scope? | External identity service is a related dependency |
| Obligations | Are there legal, regulatory, or contractual requirements? | Data protection obligations and customer terms require verification |
| Assumptions | What remains unconfirmed? | No evidence of actual unauthorized access yet |

### Why Define a Timeframe?

Likelihood is always tied to a timeframe. "Likely to occur" carries different meanings across one month, one year, or an entire system lifecycle. When comparing risks, use the same timeframe or explicitly record conversion rules.

Impact generally describes consequences if an event occurs, yet still requires stating conditions regarding scale and duration. For example, a 15-minute outage has a different impact than a 24-hour outage.

## 4. Write the Risk Scenario Before Scoring

A risk scenario must describe the relationship among cause, event, and impact. Reference structure:

**Due to [cause/condition], [risk event] may occur to [asset/scope], leading to [consequence for objectives].**

Scenario for this case:

> Due to the API lacking sufficient per-profile user authorization checks and being accessible from the Internet, an authenticated user or an attacker compromising an account could alter profile IDs to access other customers' data, leading to personal data exposure, incident handling obligations, and eroded customer trust.

This scenario may be split into multiple risks if endpoints, causes, owners, or consequences differ significantly. Avoid lumping unrelated events into overly broad descriptions like "API is attacked."

### Scenario Quality Checks

- Are assets and scope clearly stated?
- Is the actor or source causing the event identified?
- Are weaknesses or enabling conditions stated?
- Is a specific, observable or testable event described?
- Are consequences for objectives stated?
- Are facts, assumptions, and unknowns distinguished?

## 5. Likelihood: Assessing Probability of Occurrence

Likelihood is not just a hunch of "easy" or "hard" to happen. Assessment must combine information on threats, exposure, weaknesses, exploitability, motivation, actor capability, control effectiveness, and event history.

### Factors Affecting Likelihood

| Factor | Analytical Question | Example in Scenario |
|---|---|---|
| Threat source | Who or what could cause the event? | Abusive users, attackers compromising accounts, or automated actors |
| Threat capability | What level of skill and resources does the actor need? | Altering a profile ID in a request may not require advanced skill |
| Threat intent | What motivation or benefit drives the actor? | Personal data and transactions hold value for fraudsters |
| Exposure | From where can the system be reached? | API is publicly exposed on the Internet |
| Vulnerability | What weakness creates an exploitation path? | Missing ownership checks on several endpoints |
| Exploitability | Can it be exploited easily and repeatedly? | Authenticated users can test multiple profile IDs |
| Control effectiveness | Do existing controls prevent this exact scenario? | Valid tokens and WAF do not replace per-profile authorization checks |
| Event history | Are there findings, near misses, or similar events? | Testing detected missing controls; no confirmed real incident |
| Change and trend | Is the attack surface or condition growing? | Increasing endpoints and users may expand scope |

### Reference 5-Level Likelihood Scale

The example below uses estimated 12-month probabilities for illustration. Organizations may use qualitative descriptions when probability data is scarce, yet must define levels consistently.

| Score | Level | Illustrative 12-Month Probability Range | Qualitative Indicators |
|---:|---|---:|---|
| 1 | Rare | Under 5% | Requires multiple special conditions; no significant signs; strong, verified controls |
| 2 | Unlikely | 5% to under 20% | Possible yet requires uncommon conditions; exploitation path restricted |
| 3 | Possible | 20% to under 50% | Plausible exploitation path exists; some favorable conditions present; similar events may have occurred |
| 4 | Likely | 50% to under 80% | Significant exposure, exploitable weakness, and controls insufficiently effective |
| 5 | Almost certain | 80% or higher | Event actively occurring, repeating frequently, or exploitation conditions highly favorable |

Probability ranges are illustrative only. Do not assign precise probabilities unless supported by data. In qualitative assessments, use descriptions, evidence, and confidence levels to explain why a level was selected.

### Step-by-Step Likelihood Assessment

1. Identify the actor or source causing the event.
2. Assess exposure and asset accessibility.
3. Identify weaknesses and feasible exploitation paths.
4. Examine actor capability, motivation, and activity frequency.
5. Evaluate whether existing controls impact the specific scenario.
6. Review incidents, near misses, alerts, testing, and trends.
7. Select the likelihood level over the defined timeframe and document rationale.

Do not treat raw vulnerability counts or alert counts directly as likelihood. Determine whether they relate to the assessed scenario, are exploitable in real context, and which controls reduce that probability.

## 6. Impact: Assessing Consequence Severity

Impact is the consequence if the scenario occurs. Assessment must start from objectives and assets, then examine affected dimensions. Do not evaluate solely financial loss when systems involve personal data, legal obligations, essential services, or reputation.

### Impact Dimensions to Consider

| Impact Dimension | Analytical Question | Example in Scenario |
|---|---|---|
| Confidentiality | Which data could be disclosed and to whom? | Customer identifying profiles and transaction history |
| Integrity | Could data or transactions be altered, deleted, or corrupted? | Attackers could attempt modifying profile data if API allows writes |
| Availability | For how long and across what scope could service be disrupted? | May need to lock APIs or accounts to investigate and contain |
| Financial | Are there investigation, remediation, compensation, or revenue loss costs? | Incident handling, customer support, and recovery costs |
| Legal/regulatory | Are there notification, investigation, or penalty obligations? | Must determine applicable obligations by data type and incident scope |
| Customer | How many customers and to what degree are affected? | Customers may suffer data exposure or lose trust |
| Operational | Which processes or services are disrupted? | Customer portal may require feature restrictions during remediation |
| Reputation | Could the event harm trust and partner relationships? | Customers lose confidence in data protection capability |
| Safety | Is there risk to human health or safety? | Critical for healthcare, industrial, or essential infrastructure systems |

Not every dimension applies to every scenario. Mark "not applicable" with rationale rather than omitting silently without explanation.

### Reference 5-Level Impact Scale

| Score | Level | General Interpretation |
|---:|---|---|
| 1 | Insignificant | Very minor, localized effect, rapid recovery; creates no significant obligations or impacts |
| 2 | Minor | Limited disruption or loss, handled in normal operations, minimal customer impact |
| 3 | Moderate | Clear impact on one process/customer group, requiring extra response resources or obligations review |
| 4 | Major | Significant impact on services, many customers, or sensitive data; serious costs and obligations |
| 5 | Severe | Widespread or prolonged impact, affecting critical services, highly sensitive data, major obligations, or strategic objectives |

To make scales operational, organizations should add quantitative thresholds tailored to industry and scale, such as outage duration, customer count, loss amount, data type, or notification thresholds. No universal monetary or customer-count threshold fits every organization.

### Selecting the Overall Impact Level

If the organization's methodology lacks a specific aggregation formula, use the highest reasonable, justified level among applicable impact dimensions. This prevents a severe impact from being masked by low scores in other dimensions.

If using weights or an aggregation model, pre-define calculations and avoid directly summing non-equivalent units like outage hours, customer counts, and currency. Clearly state which dimension drives the overall level and why.

## 7. Distinguishing Likelihood, Impact, and Risk Level

Likelihood describes how probable an event is; impact describes the consequence if it occurs; risk level combines both factors per chosen methodology. Never substitute one factor for the other.

Examples:

- A high-likelihood, low-impact event may require simple operational measures.
- A low-likelihood, severe-impact event may still warrant priority due to massive potential consequences.
- An event with both high likelihood and severe impact typically requires urgent treatment and escalation.

In a 5×5 matrix, the product of both scores may serve as a ranking indicator:

\[
Risk\ Score = Likelihood\ Score \times Impact\ Score
\]

This score is an ordinal qualitative scale output, not automatically a loss probability, monetary value, or linear metric. A score of 20 does not mean twice the risk of 10. The matrix must be read alongside level descriptions, scenarios, and escalation rules.

## 8. 5×5 Likelihood × Impact Matrix

A reference matrix can divide outcomes into four zones. Colors or level names must align with organizational appetite and policies.

| Likelihood \ Impact | 1 – Insignificant | 2 – Minor | 3 – Moderate | 4 – Major | 5 – Severe |
|---|---:|---:|---:|---:|---:|
| 5 – Almost certain | 5 – Medium | 10 – High | 15 – High | 20 – Very High | 25 – Very High |
| 4 – Likely | 4 – Low | 8 – Medium | 12 – High | 16 – High | 20 – Very High |
| 3 – Possible | 3 – Low | 6 – Medium | 9 – Medium | 12 – High | 15 – High |
| 2 – Unlikely | 2 – Low | 4 – Low | 6 – Medium | 8 – Medium | 10 – High |
| 1 – Rare | 1 – Low | 2 – Low | 3 – Low | 4 – Medium | 5 – Medium |

Illustrative thresholds in the matrix:

- 1–4: Low.
- 5–9: Medium.
- 10–16: High.
- 17–25: Very High.

These thresholds are practice examples. Organizations must approve their matrix, define acceptance levels, escalation criteria, and rules for handling severe-impact cases. For instance, rules may require level 5 impacts to always undergo senior review even when likelihood is low.

## 9. Assessing Inherent Risk

**Inherent risk** is the scenario's risk level prior to accounting for control effectiveness. This assessment clarifies baseline exposure and why controls are necessary.

When scoring inherent risk:

1. Define the scenario and scope.
2. Assess likelihood excluding control effectiveness.
3. Assess impact if the event occurs.
4. Plot both levels on the matrix.
5. Record assumptions, evidence, and rationale for selected ratings.

Do not strip away all current environment context when assessing inherent risk. Context such as Internet exposure, data, architecture, and actors remain inputs; simply exclude the risk-reducing effect of controls.

## 10. Assessing Actual Residual Risk

**Actual residual risk** is the risk level after considering controls currently deployed and effective at the time of assessment. Count only controls with evidence of design, scope, and operation.

For each control, ask:

- Is the control designed to address this exact scenario?
- Does it cover all endpoints, accounts, data, and environments?
- Is it operating in production?
- Are there test results or operating evidence?
- Are there exceptions, failures, outages, or dependencies reducing effectiveness?
- Does the control reduce likelihood, impact, or both?

A detective control typically reduces detection time and may limit impact, yet does not necessarily prevent the event from occurring. A recovery control may shorten downtime yet cannot make exposed data confidential again. Accurately determine each control's effect on each dimension.

Do not count an undeployed or unverified control as if it were effective. Where evidence is lacking, record uncertainty and adopt a conservative assessment per organizational methodology.

## 11. Target Residual Risk and Treatment Plan

**Target residual risk** is the residual risk level the organization aims to achieve after completing treatment measures. This is a future target, not a current result.

A treatment plan should state:

- Measures to deploy and targeted risks/dimensions.
- Coverage scope, owner, and resources.
- Completion milestones and reassessment date.
- Acceptance criteria and evidence to collect.
- Target likelihood, target impact, and target residual rating.
- Conditions for escalation or risk acceptance if targets are missed.

In the API scenario, the target might be lowering likelihood from 4 to 2 after deploying service-layer authorization checks across all endpoints, passing cross-account access tests, and achieving logging sufficient to detect anomalies. Impact may stay at 5 because if sensitive data is exposed, consequences remain severe. Controls reducing probability do not necessarily lower maximum consequence.

## 12. Assessment Confidence and Uncertainty

Two assessors may pick the same score based on vastly different evidence. Therefore, alongside scores, record confidence levels or uncertainty.

| Confidence Level | Characteristics | Handling |
|---|---|---|
| High | Reliable data, clear scope, recent evidence, and tested | Use results per standard methodology |
| Medium | Some data exists yet assumptions remain or partial scope missing | Record assumptions, add testing, and set review date |
| Low | Missing data, unclear scope, or no operating evidence | Avoid false certainty; assess conservatively and assign data collection actions |

Sources of uncertainty may include:

- Unknown start time of the weakness.
- Missing logs or incident data.
- Unclear count of affected assets, users, or data.
- Test results not covering production.
- Threat intelligence unrepresentative of the organization's environment.
- Newly changed controls lacking sufficient observation time.

Do not express likelihood as a precise percentage if data supports only qualitative judgment. State ranges, levels, or assumptions commensurate with real precision.

## 13. Scoring Results for the API Scenario

Applying the illustrative scales above, the team evaluates as follows.

### Inherent Likelihood

Select **4 – Likely** because:

- The API is accessible from the Internet.
- Missing per-profile authorization checks is a concrete weakness.
- Any valid account can be used to try changing profile IDs.
- Exploitation technique is relatively simple if endpoints behave as described.
- Authentication, TLS, and WAF controls do not directly verify profile ownership checks.

Testing that uncovered the weakness increases confidence that an exploitation path exists. However, since no evidence confirms actual unauthorized access, we do not conclude the event has occurred.

### Inherent Impact

Select **5 – Severe** because:

- Data contains identifying details and transaction history, classified Confidential.
- If accessed in bulk, many customers could be affected.
- The organization could face investigation, remediation, customer support, and notification obligation reviews depending on actual scope.
- The event could erode customer trust and disrupt service operations.

Level 5 must be confirmed via data classification, record counts, applicable obligations, and organizational impact criteria. If data scope is smaller or data is effectively de-identified, reassess rather than defaulting to high.

### Inherent Rating

Likelihood 4 × Impact 5 = 20, corresponding to **Very High** on the illustrative matrix. This represents inherent risk before factoring in control effectiveness.

### Current Actual Residual Risk

Existing controls include token authentication, TLS, WAF, and partial request logging. However, they do not demonstrate capability to prevent cross-profile access. Logs are insufficient to verify full access history. Thus, the team lacks basis to significantly lower likelihood or impact for this specific scenario.

Current evaluation remains **Likelihood 4, Impact 5, Residual rating Very High** until per-profile authorization controls are deployed and verified. This is a critical point: having many controls does not mean controlling the exact scenario.

### Target Residual Risk

After service-layer authorization checks are fully deployed, cross-account test cases pass, logging is enhanced, and monitoring operates, the organization targets:

- Likelihood: **2 – Unlikely**.
- Impact: **5 – Severe** if the event still occurs.
- Target residual score: 2 × 5 = 10, rated **High** on the illustrative matrix.

Target remains High because potential consequences of exposing sensitive data remain severe. The organization must check appetite and may need extra controls, data scope limits, or impact-reduction mechanisms.

## 14. Summary Assessment Table

| State | Likelihood | Impact | Matrix Score | Rating | Explanation |
|---|---:|---:|---:|---|---|
| Inherent | 4 | 5 | 20 | Very High | Public API, missing profile authorization checks, sensitive data |
| Current actual residual | 4 | 5 | 20 | Very High | Existing controls do not address cross-access path |
| Post-treatment target residual | 2 | 5 | 10 | High | Authorization checks deployed and verified; max impact remains severe |

This table must accompany rationale, owners, assessment dates, and confidence levels. Do not merely save three score pairs while omitting rationale and conditions for reaching target.

## 15. Comparing Against Risk Appetite

Risk appetite is the type and level of risk the organization is willing to accept to pursue objectives. Risk tolerances or thresholds specify concrete limits for warning and escalation. A target rating does not automatically prove risk sits within appetite.

For example, suppose policy dictates that risks involving unauthorized customer data access must not exceed Medium without a special decision from authorized leadership. Then:

- Inherent and current actual residual are Very High, breaching limits.
- Target residual at High still breaches appetite.
- The plan needs additional measures to reduce likelihood, limit exposed data scope, or boost detection and containment.
- If risk cannot be brought within limits, escalate and decide to continue, restrict, or halt activity per authority.

Never lower impact ratings merely to make results fit appetite. Any change to scales, thresholds, or appetite requires approval and change history.

## 16. Selecting Treatments Based on Likelihood and Impact Results

Measures must target factors driving likelihood or impact. A control only holds value when clearly linked to the scenario.

| Factor to Reduce | Measures to Consider | Verification Method |
|---|---|---|
| Likelihood – missing authorization checks | Add service-layer authorization check per profile | Test user A accessing profile B is denied |
| Likelihood – unclear endpoint scope | Build endpoint inventory and review all data access paths | Coverage report and architecture review |
| Likelihood – account abuse | MFA, session protection, login limits, and token revocation | Authentication testing and config checks |
| Impact – data scope | Minimize returned fields, rate-limit bulk queries, and partition permissions | Response, query, and scope-limit testing |
| Impact – slow detection | Log per principal/resource, alert on anomalous access, and monitor | Simulate event and verify alerts reach right team |
| Impact – slow response | Procedures for locking accounts, revoking tokens, and incident handling | Exercises and response-time measurement |

If a measure only reduces likelihood, do not automatically lower impact. Reducing impact requires measures that genuinely restrict scope, duration, or consequences of the event.

## 17. Sensitivity Analysis and Consistency Checks

Assessments should be challenged by asking "if assumptions change, do scores change?". Sensitivity analysis identifies which factors drive results.

Example with the API scenario:

- If the API is accessible only via private network without external user accounts, likelihood may decrease.
- If data is solely public information, impact may decrease.
- If logs are incomplete and scope cannot be determined, confidence drops; do not assume low impact.
- If authorization controls are deployed across only 70% of endpoints, scenario likelihood may remain high.
- If authorization controls cover 100% of endpoints yet lack independent testing, record uncertainty and hold off rating effectiveness high.

### Challenge Questions During Score Review

1. What evidence supports the selected likelihood level?
2. Could any factor make occurrence more likely than initially assessed?
3. What is the maximum plausible impact and is it reasonable within scope?
4. Have any customers, data, systems, or obligations been missed?
5. Do counted controls genuinely address the exact scenario?
6. Is the same control or impact being double-counted?
7. If an assumption proves false, how does the outcome change?
8. Could another assessor reproduce the result from existing records?

## 18. Practice Worksheet Template

Learners can use the following template for another risk scenario. Every field must be populated using scenario data with explanations.

| Field | Required Content |
|---|---|
| Risk ID / Title | Risk code and name |
| Business objective | Business objective to protect |
| Asset / Data | Assets, data, and classification level |
| Scope / Time horizon | Scope and assessment timeframe |
| Risk scenario | Cause – event – impact |
| Threat source | Actor or source causing event |
| Vulnerability/condition | Weakness or enabling condition |
| Existing controls | Existing controls and evidence |
| Likelihood rationale | Basis for assessing likelihood |
| Likelihood score | Level 1–5 on chosen scale |
| Impact dimensions | Applicable impact dimensions and reasons |
| Impact rationale | Basis for selecting overall impact level |
| Impact score | Level 1–5 on chosen scale |
| Inherent rating | Pre-control matrix outcome |
| Actual residual rating | Outcome after effective controls |
| Confidence/uncertainty | Confidence level and missing data |
| Appetite comparison | Within, near, or outside appetite |
| Treatment / Target | Actions, target levels, and deadlines |
| Risk owner / Action owner | Accountable persons |
| Evidence / Review date | Evidence and reassessment date |

### Score Justification Templates

**Likelihood:** "Selected level [x] over [timeframe] due to [exposure level], [weakness/exploitation path], [actor capability or motivation], and [control effectiveness]. Evidence includes [sources]. Confidence level is [high/medium/low] because [reasons]."

**Impact:** "Selected level [y] because if the scenario occurs, [assets/data/services] could suffer [consequences] across [CIA/financial/legal/operational/customer] dimensions. Overall level is driven by [most severe dimension or aggregation rule]. Evidence/assumptions include [sources]."

## 19. Capstone Completion Process

Execute sequentially to ensure traceable results:

1. Read the scenario and identify business objectives.
2. List assets, data, owners, and scope.
3. Write a specific risk scenario following cause – event – impact.
4. Define assessment timeframe and assumptions.
5. Assess inherent likelihood and record rationale.
6. Assess inherent impact across applicable dimensions.
7. Use the chosen matrix to determine inherent rating.
8. Verify existing controls via evidence and assess actual residual risk.
9. Set target residual risk following planned actions.
10. Compare against appetite, identify gaps, and determine escalation tier.
11. Propose treatment, owners, deadlines, success criteria, and evidence.
12. Peer review to verify assumptions, scores, consistency, and reproducibility.

```mermaid
flowchart TD
    A[Select objective and scope] --> B[Write risk scenario]
    B --> C[Assess inherent likelihood]
    C --> D[Assess inherent impact]
    D --> E[Lookup matrix and record inherent rating]
    E --> F[Verify existing controls]
    F --> G[Assess actual residual risk]
    G --> H[Set target residual risk]
    H --> I[Compare with appetite/tolerance]
    I --> J[Select treatment, owner, and deadline]
    J --> K[Review evidence and approve]
```

## 20. Submission Quality Criteria

| Criterion | Meets Requirements When |
|---|---|
| Scenario | Clearly states cause, event, asset, and impact |
| Context | Includes scope, timeframe, owner, facts, and assumptions |
| Likelihood | Score justified via threat, exposure, vulnerability, controls, and history |
| Impact | Examines appropriate dimensions, not solely financial |
| Matrix | Correctly applies chosen scale version and thresholds |
| Inherent/residual | Clearly distinguishes inherent, actual residual, and target residual |
| Evidence | Includes source, date, scope, and data limitations |
| Appetite | Clear conclusion on whether within or outside appetite/tolerance |
| Treatment | Actions have owners, deadlines, verification criteria, and evidence |
| Presentation | Others can understand and reproduce the assessment |

A submission fails if it merely records two scores without explanation. Scores are the output of reasoning and evidence, not substitutes for them.

## 21. Common Mistakes When Assessing Likelihood and Impact

- **Scoring before writing the scenario:** unclear what event is being assessed.
- **Not defining a timeframe:** likelihood lacks comparative meaning.
- **Confusing vulnerabilities with likelihood:** having a vulnerability does not automatically tell occurrence probability.
- **Using alert counts as probability:** failing to check whether alerts relate to the scenario.
- **Assessing impact solely financially:** overlooking data, customers, legal, operations, and reputation.
- **Averaging scores for impact:** can mask a severe consequence dimension.
- **Treating matrix scores as probabilities or monetary loss:** misinterpreting ordinal scales.
- **Counting undeployed controls:** artificially deflates residual risk.
- **Failing to distinguish actual from target:** reporting targets as already achieved.
- **Rating low due to no prior incidents:** lack of observed events does not prove zero likelihood.
- **Omitting uncertainty:** creates false certainty despite missing data.
- **Not evaluating controls per scenario:** having many controls yet missing the specific risk path.
- **Not updating upon changes:** reusing old scores after architecture, data, or threats change.
- **Lowering scores to fit appetite:** distorts assessments and conceals decision needs.

## 22. Roles and Responsibilities

| Role | Responsibility in Assessment |
|---|---|
| Risk owner | Confirms scenario, scope, assessment, and treatment plan within assigned scope |
| Business/asset owner | Provides asset value, business impact, and endurance timeframes |
| Information Security | Analyzes threats, vulnerabilities, exposure, and security control effectiveness |
| System/service owner | Provides architecture, configuration, logs, dependencies, and operational state |
| Data owner/Privacy | Identifies data types, subject scope, and privacy impacts |
| Legal/Compliance | Confirms legal, regulatory, and contractual obligations |
| Risk/GRC | Maintains methodology, scales, matrices, consistency checks, and reporting |
| Control owner | Provides evidence of control design, scope, and operating effectiveness |
| Management/risk authority | Reviews out-of-appetite risks, approves resources, or accepts risk per authority |
| Internal Audit | Independently evaluates suitability and effectiveness of methodology, records, and controls |

Technical assessors should not unilaterally decide entire business impacts or legal obligations without appropriate expertise and authority. Coordinate with owners so results reflect full context.

## 23. Evidence and Records to Retain

Assessment records should allow reviewers to follow how facts lead to scores and decisions.

Evidence may include:

- System, asset, data descriptions, and data flow diagrams.
- Risk scenarios, threat models, and test results.
- Weakness lists, exposure levels, and relevant threat intelligence sources.
- Logs, alerts, incidents, near misses, and inspection results.
- Data classification and business impact assessments.
- Legal, regulatory, contractual requirements, and specialist opinions.
- Control lists, owners, scope, and effectiveness test results.
- Scales, matrices, methodology version, and assessment date.
- Rationale for likelihood, impact, inherent, and residual ratings.
- Assumptions, confidence levels, data limitations, and assessment disagreements.
- Treatment decisions, exceptions, risk acceptances, and action plans.
- Change history, assessors, reviewers, and reassessment dates.

Information regarding vulnerabilities, architecture, and customer data may be sensitive. Classify records, restrict access rights, and store evidence per organizational policy.

## 24. Alignment with Frameworks and Methodologies

The following standards and methodologies support likelihood/impact assessment and risk management. Cross-check organizational versions and applicability scope.

- **ISO/IEC 27001** requires organizations to define risk assessment and acceptance criteria, perform information security risk assessments and treatments, and retain documented information on results.
- **ISO/IEC 27005** provides guidance on information security risk management, supporting context establishment, identification, likelihood/impact analysis, evaluation, treatment, and monitoring.
- **NIST SP 800-30** guides risk assessments, examining threats, vulnerabilities, likelihood, impact, and uncertainty.
- **NIST Cybersecurity Framework 2.0** supports governing and managing cybersecurity risk aligned with organizational context, objectives, and risk profiles.
- **FAIR (Factor Analysis of Information Risk)** provides a quantitative approach to analyzing loss event frequency and loss magnitude when the organization possesses suitable data and capability.

Qualitative matrices and quantitative methods serve distinct purposes. Do not mix qualitative scores with monetary values or quantitative probabilities without an explicit conversion model and clear assumptions.

## Conclusion

Assessing likelihood and impact is a structured reasoning process grounded in scenarios, context, data, and control effectiveness. Likelihood must reflect the probability of an event occurring over a specific timeframe; impact must examine potential consequences affecting assets, data, customers, services, obligations, and organizational objectives.

Matrices assist prioritization yet never replace evidence or explanation. Distinguish inherent risk, actual residual risk, and target residual risk; document uncertainty; compare against appetite; then assign actions with owners, deadlines, and verification criteria. When others can reproduce results from records, the organization has a stronger basis for prioritizing resources, approving decisions, and monitoring information security risks.
