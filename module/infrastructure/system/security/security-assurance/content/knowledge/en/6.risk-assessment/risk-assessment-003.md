# Qualitative Methods in Security Risk Assessment

## 1. What is a qualitative method?

**Qualitative risk assessment** is a way of identifying, analyzing, and prioritizing risks using **criterion-based descriptors** such as *Low*, *Medium*, *High*, or *Very High*. Instead of trying to precisely estimate probabilities and financial loss figures, the assessment team uses system context, subject-matter expertise, threat information, current control posture, and **observable evidence** to reach an explainable judgment.

For example, an API with a test-confirmed authorization flaw may be rated **Likelihood: High** and **Impact: High** if unauthorized access is easy to perform and can expose sensitive data. The team does not need to invent a figure like "73% probability" when lacking data to defend that estimate.

In the **Risk Assessment** chapter of the **SECURITY_SECURITY_ASSURANCE** module, qualitative methods are used to:

1. Describe **risk scenarios** tied to specific assets and security objectives.
2. Evaluate likelihood and consequences using a **consistent, explainable scale**.
3. Identify *security controls* to implement or verify.
4. Indicate which **assurance evidence** supports, limits, or refutes current judgments.
5. Prioritize remediation, present to authorized decision-makers, and **reassess** upon changes.

Qualitative does not mean "gut-feeling guessing." A sound qualitative conclusion must **trace its basis, assessor, timestamp, scope, and level of uncertainty**.

> Qualitative risk assessment produces a **priority level for decision-making**, not a certificate of absolute safety. A "Low" label only holds meaning relative to the organization's scale, context, evidence, and risk acceptance thresholds.

## 2. When to use and limitations of the method

Qualitative methods fit when an organization needs to screen many systems or make relatively quick decisions while lacking sufficient incident-frequency, financial-loss, and control-effectiveness data for reliable quantitative estimates.

| Use case | Value of qualitative assessment |
| --- | --- |
| New service architecture review | Identifies risk scenarios before operational data exists |
| Threat modeling in API design | Compares attack paths and decides required security requirements |
| Triaging pentest/audit findings | Sets priorities within data and business context |
| Release approval | Presents residual risk, evidence, and conditions to satisfy |
| Major change review | Evaluates impact when adding endpoints, roles, integrations, or providers |
| Executive reporting | Communicates critical risks in decision-oriented language |

**Strengths:** low dependence on historical statistics; easy to start; brings together product, engineering, operations, and security knowledge; supports contextual prioritization.

**Limitations:** scales are ordinal rather than representing arithmetic intervals; assessors may disagree; one team's "High" is not automatically equivalent to another's; matrices can obscure extreme-impact, low-likelihood risks; assumptions about control effectiveness may remain unproven.

For major investment decisions, catastrophic-impact risks, or business cases comparing costs and losses, deeper scenario analysis or **quantitative assessment** with proper data may be needed. Both approaches can complement each other.

### 2.1. Distinguishing qualitative, semi-quantitative, and quantitative

| Approach | Typical inputs/outputs | Interpretation |
| --- | --- | --- |
| **Qualitative** | Descriptive scales *Low / Medium / High*, rationale, evidence, and confidence | Relative ranking against defined criteria |
| **Semi-quantitative** | Assigns ordinal scores, e.g., 1–5 for likelihood and impact, then applies classification rules | Scores are usually **level codes**; not inherently probabilities or loss units |
| **Quantitative** | Probability/frequency ranges and impact distributions estimated from grounded data | Can support expected-value and sensitivity analysis, but depends on data/model quality |

Multiplying two ordinal scores **3 × 4 = 12** does not create "12 units of risk" in any physical sense. When using multiplication for screening, publish the rules and avoid treating small score differences as exact differences in risk.

## 3. Structure of a qualitative risk assessment

The unit of assessment should be a **risk scenario**, not merely the name of a vulnerability or asset.

A strong risk scenario answers:

- **Asset:** which data, function, service, or objective is impacted?
- **Threat source and threat event:** who/what can cause the event, and via which path?
- **Weakness and conditions:** what state must the system be in for the event to occur?
- **Consequences:** what is the effect on confidentiality, integrity, availability, privacy, finances, or operations?
- **Existing controls:** what prevents, detects, or reduces impact? Is there evidence of effectiveness?
- **Ownership:** who is accountable for the risk, and who owns the control and remediation?
- **Scope and timeframe:** which version, environment, dataset, and time period are evaluated?

Unclear example: **"SQL injection risk: High."**

Better example: "An external user can submit crafted input to the search API. If application code concatenates strings directly into SQL queries, the user can read or alter customer records beyond their authority, affecting data and business operations. Query construction on the deployed API version must be verified and tested with anomalous inputs."

**Threat**, **vulnerability**, and **risk** must be distinguished. A threat is a potential harmful source/event; a vulnerability is a weakness enabling it; risk is the potential to suffer consequences when the event affects an asset under real conditions. An unverified finding should not be phrased as an incident that already occurred.

## 4. Qualitative risk assessment process

### Step 1. Establish scope and criteria before rating

First define:

1. **System scope:** which services, APIs, data flows, environments, user groups, vendors, and versions?
2. **Objective:** assessing to design controls, prioritize remediation, approve a release, review exceptions, or prepare for an audit?
3. **Assets and value:** is data sensitive, and is the function business-critical?
4. **Time horizon:** assessing for a release, several months of operations, or a business cycle?
5. **Scales and thresholds:** definitions for likelihood, impact, priority levels, and escalation paths.
6. **Accountability:** risk owner, control owner, assessment team, and decision-maker.

If two teams use different definitions of "High," results cannot be compared. Therefore, **scales must be agreed upon beforehand**, before examining specific issues, to reduce bias toward a desired conclusion.

### Step 2. Identify potentially harmful scenarios

Combine threat modeling, data-flow diagrams, change reviews, test results, known incidents, expert interviews, and relevant threat intelligence.

Scenarios must state event, conditions, access point, and consequences. Examples:

- An authenticated user swaps an ID in a URL to view someone else's order.
- A compromised CI pipeline token causes an unauthorized artifact to be deployed.
- Backups fail to restore when the service suffers data corruption.
- Authentication depends on a single provider without an adequate recovery plan.
- An employee accidentally exports customer data to public storage.

Do not list only intentional attack scenarios. Human error, failures, process changes, and vendors also create risks requiring assessment.

### Step 3. Gather evidence before forming judgments

A grounded assessment should inspect:

| Evidence source | Questions to verify | Limitations |
| --- | --- | --- |
| Architecture and data flows | Where are access paths, trust boundaries, assets, and dependencies? | Diagrams may lag behind production |
| Configuration and source code | How are controls implemented? | May differ from the running build |
| Integration, security, pentest tests | Do permitted/denied cases behave as required? | Tests cover only executed scenarios |
| Logs, telemetry, alerts | Does the live system show anomalies or failing controls? | Absence of alerts does not prove absence of events |
| Vulnerability/dependency lists | Are there known weaknesses in used components? | Technical severity does not equal business risk |
| Past incidents, near-misses, audits | What incident/deficiency patterns have surfaced? | Past data may be incomplete or outdated |
| Credible threat intelligence | Which threat actors and techniques relate to this system type? | Cannot extrapolate general news into exact probability |

Record **version, environment, timestamp, author, and inspection scope**. If evidence is insufficient, mark **UNKNOWN / UNVERIFIED** and request follow-up; never silently assume the situation is low risk.

### Step 4. Rate likelihood

Likelihood represents **how plausible it is that the adverse scenario occurs within the examined scope and timeframe**, accounting for threat sources, accessibility, exploitation conditions, and relevant controls.

Do not rate solely on "whether a hacker could pull it off." Consider:

- Is the attack path reachable from the Internet or does it require internal/privileged access?
- Do exploitation conditions currently exist? Is there test proof or just speculation?
- How much skill, coordination, or access does the action require?
- Is there motive, precedent, or matching attack signals?
- How well do actual preventive/detective controls operate?
- Are there single points of failure, missing monitoring, or high retry capability?
- Do system scope and assessment horizon alter likelihood?

A proposed **three-level scale**, used consistently in this lesson:

| Likelihood level | Situation description | Illustrative example |
| --- | --- | --- |
| **Low** | Scenario is unlikely within scope and timeframe due to restricted access or verified appropriate controls; still possible | Internal-only function, authorization tested on running build, and appropriate monitoring |
| **Medium** | Scenario is feasible, but requires extra conditions, has mitigating controls, or evidence shows infrequent exposure | Reachable endpoint requiring special roles or multiple steps |
| **High** | Scenario is easy to execute/access, harmful conditions are present, or clear control failure evidence exists | Internet API missing object-level authorization; tests confirmed unauthorized access |

**Never automatically assign "Low" just because no incident was seen.** If controls remain untested, record low confidence or **insufficient information**, and assign actions to gather evidence before lowering the rating.

### Step 5. Rate impact

Impact is the consequence **if the scenario occurs**. Consider credible consequences—do not default to unbounded worst-case or mildest-case assumptions.

Illustrative three-level scale:

| Impact level | Impact description | Illustrative example |
| --- | --- | --- |
| **Low** | Localized effect, recoverable through routine procedures; critical data and core services minimally affected | Brief delay to a non-sensitive internal report |
| **Medium** | Notable disruption or error affecting a department or user group; requires coordinated handling | Ordering slowed or bounded inaccuracies in one batch of transactions |
| **High** | Widespread exposure/alteration of sensitive data, major core service outage, or severe regulatory/recovery consequences | API leaks many customers' data or corrupts critical payments |

Organizations must **calibrate descriptions** to their scale, data types, and internal impact thresholds. Analyze multiple dimensions:

| Impact dimension | Questions |
| --- | --- |
| **Confidentiality / privacy** | Which data is exposed, how many subjects, sensitivity, and related obligations? |
| **Integrity / fraud** | Could data or transactions be altered improperly, and can they be reliably restored? |
| **Availability / recovery** | Which services go down, for how long, and does it breach recovery targets? |
| **Customers / contracts** | Does it affect rights, trust, or service commitments? |
| **Financial / operational** | Does it require substantial investigation, remediation, reprocessing, or lost revenue? |
| **Legal / regulatory** | Does it trigger mandatory obligations, reporting duties, or rule violations? |

You may use the **most severe dimension** to avoid masking a critical harm, provided you document **which dimension, why, and by which criteria**. Never arbitrarily sum points across dimensions or average them to hide severe consequences.

### Step 6. Combine likelihood and impact into a risk level

An illustrative **3 × 3 matrix** for the two scales above:

| Likelihood \ Impact | **Low** | **Medium** | **High** |
| --- | --- | --- | --- |
| **Low** | Low | Low | Medium |
| **Medium** | Low | Medium | High |
| **High** | Medium | High | High |

Examples:

- An Internet-reachable API **confirmed** to lack authorization on sensitive data: **High × High → High**.
- A service with verified authorization checks, though consequences if the control fails remain major: **Low × High → Medium** on the sample matrix.
- A minor feature prone to fairly frequent operator errors with limited consequences: **High × Low → Medium**.

This is an **illustrative classification rule for learning**, not a default scale for every organization. Priority for a rare but catastrophic scenario may require **special escalation** even if the matrix cell says "Medium" or lower. Mandatory legal obligations or hard non-negotiable thresholds apply **independently of the matrix**.

A matrix standardizes discussion, but **is not proof** that underlying likelihood or impact assumptions are correct.

### Step 7. Evaluate control effectiveness and residual risk

Distinguish:

- **Inherent risk:** scenario risk level **before considering controls designated in the assessment method**; scope and "pre-control" assumptions must be explicit.
- **Residual risk:** risk level after accounting for actual controls, including **proven effectiveness**.

Controls can reduce likelihood, reduce impact, or aid detection/containment. For example, object-level authorization lowers data-leakage likelihood; encryption can limit impact in certain scenarios depending on key design and attack vectors; tested backups can reduce data-loss impact.

A common mistake is writing "MFA enabled" and immediately lowering likelihood, while MFA does not cover certain service accounts or legacy login paths. Inspect **coverage, configuration, failure modes, and environment-specific evidence**.

If a new control is only proposed or in progress, record **target residual risk (expected)**, and **never equate it** with verified residual risk.

### Step 8. Decide risk treatment

Common treatment paths:

| Option | Meaning | Example |
| --- | --- | --- |
| **Mitigate** | Implement/fix controls to reduce likelihood or impact | Add object-level authorization and regression tests |
| **Avoid** | Stop or alter the risk-creating activity | Do not deploy an uncontrolled data export endpoint |
| **Transfer / share** | Shift part of consequences or contractual responsibility within appropriate limits | Insurance, vendor clauses; organizational accountability still remains |
| **Accept** | Authorized party accepts residual risk with justification and conditions | Time-bound exception approved with monitoring and review |

*Low / Medium / High* levels are **inputs** to treatment; accepting, delaying release, or escalating must follow real risk appetite, policy, obligations, and approval authority. Testers do not accept risk on behalf of the **risk owner**.

### Step 9. Document, track, verify, and reassess

Assessments must produce an auditable record: scenario, scope, criteria, likelihood, impact, risk level, evidence, confidence, controls, residual risk, owners, actions, due dates, and closure criteria.

When code, permissions, configuration, vendors, data, threat intelligence, or incidents change, check whether **prior risk levels and evidence remain valid**. Continuous assurance requires **retesting and updating conclusions**, not maintaining a static ranking sheet.

## 5. Role of evidence and confidence in qualitative assessment

Two assessors might both rate a risk "Medium," one based on actual test results and the other on unverified descriptions. **The quality of the two conclusions differs.**

Record **confidence** separately, for example:

| Confidence level | Description | Recommended action |
| --- | --- | --- |
| **High** | Relevant, current, traceable evidence; scenarios and controls adequately tested in scope | Use as basis within stated limits; maintain checks on change |
| **Medium** | Useful evidence exists, though some environments, cases, or timeframes are missing | Add key verification checks and state limitations clearly |
| **Low** | Mostly inference, unverified docs, stale data, or major unproven assumptions | Prioritize gathering evidence; escalate when potential impact is large |

**Confidence differs from likelihood.** A risk rated "Likelihood: Low; Confidence: Low" means **we are unsure whether the low-likelihood claim holds**, not that the risk is well controlled.

### 5.1. What makes assurance evidence valid?

Every qualitative conclusion should be able to answer:

1. **Relevance:** does the evidence verify the exact scenario and security claim?
2. **Coverage:** were authorized, denied, boundary, and alternative access paths examined?
3. **Provenance:** who/which tool generated it, traceable to test run, commit, config, or log?
4. **Currency:** does it match the assessed version, environment, and configuration?
5. **Independence:** is cross-review or reviewer independence appropriate for the risk level?
6. **Reproducibility:** if needed, can the result be re-run or verified?
7. **Evidence security:** does output contain sensitive data, and are view rights and retention managed?

A policy document states that a **control is expected to exist**, whereas testing and monitoring support conclusions about **the control operating in practice**. Audit results only prove what was assessed within the declared scope, time, and criteria.

### 5.2. Handling missing data and disagreements

When data is insufficient:

- Record **Unassessed / Insufficient evidence** instead of defaulting to Low.
- Record an **assessment range** (e.g., Medium–High likelihood), stating assumptions for each case.
- Prioritize verifying assumptions that could flip the decision: permission tests, production config checks, restore drills.
- Request peer review when significant disagreement arises on impact or likelihood.
- Escalate scenarios with **very high impact**, even if likelihood conclusions remain uncertain.

Any change in risk level must explain **what changed—facts, controls, scope, or scale**. Never quietly downgrade "High" to "Medium" to meet a release deadline.

## 6. End-to-end example: qualitative assessment of a Java/Spring Boot API authorization flaw

Suppose an Orders API service uses **Java / Spring Boot** and exposes:

~~~http
GET /api/orders/841
Authorization: Bearer <token-for-user-A>
~~~

Order **841** belongs to user B, not user A. The team runs an integration test to observe what happens when A requests this resource.

### 6.1. Scenario description

| Element | Assessment in hypothetical example |
| --- | --- |
| Asset | Order and recipient information |
| Security objective | Ensure only authorized principals on an order can read its contents |
| Threat source | User with a valid account lacking permission on the target object |
| Threat event | Modifying ID to access someone else's order |
| Vulnerability | Missing object-level authorization check on a processing path |
| Scope | Public endpoint of Orders API in pre-release build |
| Consequence | Customer data exposure, privacy and reputational harm |
| Risk owner | Assigned product/risk owner |
| Control owner | Owner responsible for Orders API authorization controls |

Suppose the **test confirms the flaw**: A receives HTTP 200 with B's order payload. This is a security finding because there is evidence of unauthorized access; before running the test, it was only a threat/risk hypothesis to verify.

### 6.2. Pre-fix assessment

- **Likelihood: High.** Rationale: API is Internet-accessible; user only needs to sign in and change the ID; scenario confirmed by integration test.
- **Impact: High.** Rationale: potential customer data exposure; must verify actual record counts, sensitivity, and related consequences.
- **Risk: High** on the sample matrix.
- **Confidence: High that the flaw exists on the tested build**, though system-wide exposure still requires further checks.
- **Action:** log finding, inspect similar endpoints, fix authorization, apply interim mitigations or defer feature per authority.

This conclusion is a **hypothetical example illustrating methodology**, not test results from a real system.

### 6.3. Control design and verification requirements

The proper control checks authorization right before returning data, using trusted identity and object relationship, plus policies for delegated roles. At the data layer, query **by order ID and customer ID from the authenticated context**, rather than accepting a client-supplied customer ID.

An illustrative Spring Boot integration test using **MockMvc** (assuming the test environment contains B's order and Spring Security Test is configured):

~~~java
@Test
void userAIsDeniedWhenReadingUserBOrder() throws Exception {
    mockMvc.perform(
            get("/api/orders/{id}", orderOwnedByB)
                .with(jwt().jwt(token ->
                    token.subject("user-A")))
        )
        .andExpect(status().isNotFound());
}
~~~

- This is an **illustrative snippet**, not a complete test file. It requires `mockMvc`, `orderOwnedByB`, application token-to-user mapping configuration, and fixture data truly owned by user B.
- Depending on whether existence hiding is used, the app may return **403** or **404** when unauthorized; tests must match defined policy. In all cases **B's order data must never be returned**.
- Tokens synthesized by Spring Security Test for testing **do not replace** evidence of real token validation at the gateway/production.
- Add cases for authorized users, delegated roles, other endpoints, missing/expired tokens, and queries via secondary paths.

### 6.4. Assessment after fix and retesting

Suppose the team implemented object-level authorization and **obtained passing regression test evidence on the matching version and environment**. Then evaluate:

| Factor | Before fix, test confirmed flaw | After fix, with appropriate evidence |
| --- | --- | --- |
| Likelihood | **High**: unauthorized path is feasible and proven | **Low** within tested scope, if control coverage is sufficient |
| Impact if control fails | **High**: sensitive data could leak | **High**: potential incident harm does not drop automatically |
| Risk level on example matrix | **High** | **Medium** |
| Confidence | High on observed flaw, lower on full scope | Depends on endpoint count, tests, release, and monitoring |
| Decision needed | Remediate or mitigate, escalate as needed | Risk owner/authorized party decides residual risk and release |

The key point is **never lower risk simply because a PR merged**. Evidence must show the new control is deployed and operating, and equivalent paths were checked. A **Medium** rating here may still require action or escalation depending on policy.

### 6.5. Qualitative risk record template

The YAML below illustrates a **pre-fix illustrative record**, so status is not marked complete:

~~~yaml
risk_id: "RISK-ORDERS-DEMO-003"
title: "Cross-order access via ID"
assessment_scope:
  service: "orders-api"
  version: "pre-release-build"
  environment: "integration-test"
  timeframe: "current-release-cycle"
asset: "Customer order data"
threat_event: "User A changes ID to view User B's order"
vulnerability: "Missing object-level authorization check"
security_objective: "Only authorized principals may view data"
likelihood:
  level: "HIGH"
  rationale: "Test of A accessing B's order returned data successfully"
impact:
  level: "HIGH"
  rationale: "Could expose customer data"
qualitative_risk: "HIGH"
assessment_confidence: "HIGH_FOR_TESTED_SCENARIO"
evidence:
  ref: "TEST-DEMO-ORDERS-017"
  verified_production: false
control_owner: "Orders API Team Lead"
risk_owner: "Orders Product Owner"
treatment:
  strategy: "MITIGATE"
  next_action: "Fix authorization and run regression tests"
  verification_status: "PENDING"
residual_risk:
  level: "UNASSESSED"
  reason: "No retest evidence after fix yet"
~~~

IDs, versions, and data in this template are **not real system data**. An operational record must include timestamp, assessor, link to test run, remediation commitment, due date, reviewer, and authorized decision.

## 7. Making qualitative criteria less subjective

### 7.1. Using rating anchors

For each Low/Medium/High tier, prepare examples tied to asset types and organizational scale. For example, impact:

- **Low:** small-scale internal disruption, recovered via routine procedures, no critical data affected.
- **Medium:** disruption to one customer-facing feature or requiring coordinated remediation, with bounded harm.
- **High:** widespread sensitive data exposure, alteration of critical transactions, or major impact on business continuity.

Avoid circular descriptions like **"High because very dangerous."** Each level needs observable indicators such as data type, user reach, recovery duration, or recognized loss tiers.

### 7.2. Calibrating on a shared set of scenarios

Have multiple independent groups rate sample risk scenarios, then analyze differences together:

- Did someone rate likelihood **without controls** while another rated **after controls**?
- Did someone use worst-case consequences while another used typical consequences?
- Did one group read "High" as urgent escalation, and another as technical severity?
- Was any evidence missed or applied to the wrong environment?
- Did someone fail to separate **vulnerability severity** from **business risk**?

After calibration, update rating guides and record benchmark examples. The goal is not forced artificial consensus, but ensuring **two people using the same criteria can explain clearly why their conclusions agree or differ**.

### 7.3. Separating risk level and certainty

Instead of a single label, display two pieces of information:

| Risk | Confidence | Operational meaning |
| --- | --- | --- |
| **High** | **High** | Clear evidence; prioritize treatment and follow escalation path |
| **High** | **Low** | Potentially severe with many assumptions; apply interim mitigation while urgently verifying |
| **Low** | **High** | Grounded basis to monitor at an appropriate cadence |
| **Low** | **Low** | Insufficient basis for reassurance; verify before relying on Low for approval |

Especially for systems storing critical data, **lack of evidence** should not default to a low rating.

## 8. Typical mistakes and how to avoid them

| Mistake | Problem caused | How to handle |
| --- | --- | --- |
| Rating "vulnerability X" with no scenario | Assets, attack path, and consequences unknown | Write threat event + conditions + impact |
| Using CVSS directly as business risk | Ignores data, exposure, and specific controls | Use technical severity as an **input**, assess context separately |
| Rating likelihood Low because "no incidents ever happened" | Missing observation data mistaken for safety | Check accessibility and existing evidence |
| Rating impact High in every case | Matrix loses ability to differentiate priorities | Calibrate against assets, scope, and plausible consequences |
| Multiplying ordinal scores and treating them as exact numbers | Creates false precision and hard-to-explain rankings | Use criteria, published matrix, and reasoned judgment |
| Lowering residual risk because "we bought a tool" | Control may lack full coverage or fail to operate | Require tests, configuration, and operational evidence |
| Equating "patched" with "verified" | Risk may still persist | Retest and link results to the matching version |
| Omitting uncertainty and assumptions | Approvers misunderstand reliability | Record confidence and list of unverified questions |
| Risk owner absent | Impact lacks business context and decisions lack authority | Involve product/business owner; clarify approval authority |
| Failing to update after changes | Old results become invalid | Tie reassessment triggers to CI/CD, config, incidents, and tests |

### 8.1. Avoiding "green dashboards" that hide insecurity

If an organization sets a target of "zero High risks," teams may feel pressured to relabel risks rather than fix root causes. Keep an audit trail of adjustments: who changed what, when, and which evidence or controls changed. Qualitative assessment should be a **decision tool**, not an engineering performance scorecard.

## 9. Organization and accountability

| Role | Contribution to assessment |
| --- | --- |
| **Risk owner** | Determines business impact, decides treatment/acceptance within delegated authority |
| **Control owner** | Describes controls, scope, evidence, failure modes, and remediation plans |
| **Security analyst/architect** | Analyzes threat scenarios, weaknesses, attack paths, and security criteria |
| **Developers and SRE/operations** | Provide actual architecture, configuration, tests, and logs; implement treatments |
| **Product/data owner** | Clarifies data value, customer impact, and access policies |
| **Assurance reviewer/audit** | Evaluates evidence sufficiency, highlights unverified points |
| **Security board/executive governance** | Oversees critical risks, unblocks resources, or handles escalations per authority |

For high-consequence scenarios or major disagreements, invite an independent reviewer/cross-review. Implementers of a control can supply evidence, yet cannot turn self-attestation into **independent assurance** without cross-checking.

### 9.1. Outputs and completion criteria

A qualitative assessment cycle is **procedurally complete** only when it has:

1. Specific scope, assessment period, and version.
2. Clear risk scenarios tied to assets and security objectives.
3. Likelihood, impact, risk level, and **rationale for each rating**.
4. Description of current controls, supporting evidence, coverage, and limits.
5. Distinction between inherent risk, actual residual risk, and target risk if applicable.
6. Confidence, unverified assumptions, and open items to track.
7. Risk owner/control owner/action owner, authorized decision, and due dates.
8. Remediation verification results or retest schedule, plus reassessment triggers.
9. Approval and escalation records conforming to policy.

Completing a form does not automatically **close a security finding**; findings close only upon meeting agreed remediation and verification criteria.

## 10. Qualitative risk assessment decision flowchart

~~~mermaid
flowchart TD
    A["Identify assets, objectives, and scope"] --> B["Describe concrete risk scenario"]
    B --> C["Gather evidence on threat, exposure, controls"]
    C --> D{"Is evidence sufficient to assess?"}
    D -- "No" --> E["Record UNKNOWN / low confidence, request verification"]
    E --> C
    D -- "Yes" --> F["Rate likelihood and explain"]
    F --> G["Rate impact by realistic consequences"]
    G --> H["Apply matrix and record confidence"]
    H --> I["Evaluate controls and residual risk"]
    I --> J{"Is risk acceptable within authority?"}
    J -- "No or exceeds authority" --> K["Select treatment and escalate"]
    K --> L["Implement, retest, update evidence"]
    L --> I
    J -- "Yes, approved" --> M["Record decision and monitoring conditions"]
    M --> N["Reassess on change or schedule"]
    N --> B
~~~

In practice, even when evidence is incomplete, **interim preventive measures or immediate escalation** may still be required if potential consequences are severe. The "Insufficient" branch is never a license to pause risk management.

## 11. Workshop checklist

- [ ] Agreed on system, version, environment, and assessment timeframe.
- [ ] Stated assets, security objectives, and relevant business consequences.
- [ ] Scenarios clearly describe threat, conditions, access path, and adverse outcome.
- [ ] Distinguished hypothetical events from confirmed findings or incidents.
- [ ] Likelihood/impact scales have unified descriptions and clear rating anchors.
- [ ] Recorded data and rationale for each likelihood/impact conclusion.
- [ ] Considered confidentiality, integrity, availability impact and related obligations.
- [ ] Existing controls have owners, scope, and effectiveness evidence.
- [ ] Inherent risk and residual risk use consistent assumptions.
- [ ] Included **confidence**, assumptions, and unverified open questions.
- [ ] Treatment option matches risk level and decision authority.
- [ ] Assigned implementers, due dates, closure criteria, and retests where needed.
- [ ] Defined reassessment triggers for changes or new evidence.
- [ ] Stored conclusions alongside evidence for testing, auditing, and operations.

This checklist aids process consistency; it **does not replace** deep analysis when risks, legal mandates, or real consequences demand higher assurance.

## 12. Self-check questions

1. Why should risk not be assessed solely from a vulnerability name or CVSS score?
2. How do "Low" Likelihood and "Low" Confidence differ in meaning and next actions?
3. Construct a risk scenario from an API letting user A read user B's order, naming asset, threat event, weakness, and consequence.
4. After adding object-level authorization, why might potential impact stay "High" even when likelihood drops?
5. If a pentest report applies only to a prior build, can it be used to claim residual risk on the running build is Low?
6. What can a 3 × 3 matrix miss when likelihood is Low yet impact is catastrophic?
7. A control is deployed but not yet retested. How should evidence status and residual risk be recorded?
8. How do the risk owner, control owner, and independent assessor differ in the approval workflow?
9. Name two conditions requiring risk reassessment outside the periodic schedule.
10. Why cannot "70% low risks" be interpreted as "the system is 70% secure"?

## 13. Key takeaways

**Qualitative methods** turn imperfect information about threats, weaknesses, consequences, and controls into **criterion-based, reasoned, and accountable risk judgments**. A sound assessment clearly states risk scenarios, rates likelihood and impact against calibrated scales, notes matrix limits, separates **risk level** from **confidence**, and lowers residual risk only based on verified control effectiveness. In a **continuous security assurance** program, risk decisions always pair with evidence, proper authority, remediation plans, and reassessment mechanisms as the system evolves.
