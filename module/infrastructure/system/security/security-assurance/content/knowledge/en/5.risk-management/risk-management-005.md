# Likelihood: Estimating Risk Occurrence Probability in Security Assurance

## Learning Objectives

After this lesson, learners will be able to:

1. Explain **likelihood** of a **specific risk scenario** and distinguish it from impact, event frequency, vulnerability severity, and estimate confidence.
2. Clearly define the **event to assess, asset/scope, conditions, timeframe, and associated consequences** before scoring likelihood.
3. Gather evidence on exposure, threat activity, exploitability, security control effectiveness, and historical events.
4. Apply **qualitative, semi-quantitative, and quantitative** methods with clear boundaries to estimate likelihood.
5. Distinguish between **inherent/initial** likelihood and **residual** likelihood after controls, while presenting assumptions, uncertainty, and evidence limitations.
6. Organize testing, audits, indicator tracking, and likelihood reassessment within a continuous security assurance program.

In the **SECURITY_SECURITY_ASSURANCE** module, estimating likelihood bridges **risk analysis → security requirements → security controls → testing/audits → findings and remediation**. The value of an assessment lies not in a number that merely looks precise, but in a **well-defined scenario, verifiable rationale, and treatment decisions suited to uncertainty**.

## 1. What Is Likelihood?

**Likelihood** is an assessment of **how plausible it is for an event or risk scenario to occur within a defined context**. Organizations may express this judgment via qualitative levels like *Low/Medium/High*, expected frequencies, probability ranges, or probability over a timeframe.

For example, "The API is at high risk" is not a testable likelihood assessment. A clearer scenario:

> Within the **next 12 months**, an authenticated user can modify an invoice code on the query API, exploiting an object-level authorization flaw to read **at least one invoice not belonging to them** in the production environment.

A likelihood assessment must answer **how likely or at what level that scenario is to occur**, based on endpoint status, accessible object count, authorization enforcement, test evidence, observed events, planned changes, and adversary capability.

### 1.1. Likelihood Is Not Impact

| Term | Question to Answer | Example |
|---|---|---|
| **Likelihood** | How likely is the scenario to occur within the review period? | Can a user exploit the cross-invoice access bug within the next 12 months? |
| **Impact / consequence** | If the event occurs, what are the consequences for objectives? | Customer data exposure, financial loss, complaint handling |
| **Exposure** | How reachable is the asset or attack path? | API open to all logged-in accounts |
| **Vulnerability** | Which weakness enables the event? | Missing check verifying whether invoice belongs to caller |
| **Threat activity** | Are there signs actors are attempting to trigger the event? | Trying multiple invoice IDs, scanning endpoints, intel on similar exploits |
| **Control effectiveness** | How effectively do preventive/detective controls operate? | Cross-access tests return denials on the running version |
| **Confidence / uncertainty** | How trustworthy is the evidence backing the estimate? | Production-like tests and complete logs vs. assumptions only |

A **rare incident with exceptionally severe consequences** may warrant high priority. Conversely, a frequent bug with minor impact may carry lower overall risk. Never treat likelihood as synonymous with severity.

### 1.2. Distinguishing "Feasible," "How Often," and "Probability of At Least Once"

- **Feasibility:** Is there a technically viable attack path/flaw? This provides grounds for likelihood without giving a probability on its own.
- **Frequency:** How many times is the event observed or expected per unit of time? For example, 8 times per quarter.
- **Period probability:** Chance of occurring **at least once** within 12 months or another defined period.
- **Conditional probability:** Chance of success **given** an attack attempt or **given** a specific control fails.

These quantities are related but not freely interchangeable. "100 suspicious requests" does not mean "100 successful incidents," and "10% per attempt" does not mean "10% per year" when multiple attempts occur.

## 2. Starting from a Verifiable Risk Scenario

A sound likelihood assessment clearly defines **which event is counted**, **where it occurs**, **over what timeframe**, and **which conditions could alter the outcome**.

### 2.1. Scenario Description Template

You can use the structure:

> Within **[timeframe]**, due to **[threat source/conditions]** and **[weakness]**, **[clearly defined event]** may occur at **[system/asset/scope]**, leading to **[consequence for objectives]**.

Example:

> Within the next 12 months, because the report export API lacks object-level authorization checks, a partner account could request a report belonging to another organization and download sensitive data, violating data confidentiality objectives.

To estimate consistently, define:

1. **Counted event:** One successful return of an unauthorized report, not every denied request.
2. **Target set:** Partner reporting API in production, specifying which versions or routes.
3. **Horizon:** 12 months from the assessment date; if measured monthly, state explicitly.
4. **Conditions:** Requires a partner account; IDs usable in URL; object-level checks absent on a specific route.
5. **Verification criteria:** Logs, controlled test results, or investigative evidence showing out-of-scope data was returned.

**Avoid ambiguity:** "Being attacked" might encompass scanning, probing, password guessing, or successful unauthorized access. These events have different likelihoods and consequences; scoring one combined likelihood creates false precision.

### 2.2. Event Chain Model

```mermaid
flowchart LR
    A["Actor with motive<br/>and access opportunity"] --> B["Sends request to<br/>attack surface"]
    B --> C{"Can weakness<br/>be exploited?"}
    C -- "No" --> X["Unsuccessful<br/>on this path"]
    C -- "Yes" --> D{"Are preventive controls<br/>effective?"}
    D -- "Yes" --> X
    D -- "No" --> E["Unauthorized access<br/>succeeds"]
    E --> F["Business consequences<br/>and incident handling"]
```

This diagram separates **conditions for the event to occur** from **consequences if it occurs**. It also indicates what evidence is needed at each link:

| Link | Assessment Question | Usable Evidence |
|---|---|---|
| Motive and opportunity | Who can reach it? How many accounts and environments are open? | Actor model, account policy, network exposure, access logs |
| Attack surface | Is the endpoint exposed? Are there under-tested flows? | System inventory, API catalog, flow diagrams, config verification |
| Weakness | What wrong action can be performed? | Reproduction test cases, code/config reviews, pentest results |
| Prevention | Do authorization, rate limits, MFA, business constraints work? | Negative tests, policies, decision records, actual configs |
| Success | Did an unauthorized case actually receive data? | Logs, authorized test results, investigation reports |
| Consequence | How severely does a successful event impact objectives? | Data classification, user scope, impact analysis |

Links are frequently **dependent**. For instance, once an attacker finds an authorization flaw, subsequent requests may succeed at high rates and are not independent. Never multiply link probabilities as if independent without justification.

## 3. Factors That Shift Likelihood

### 3.1. Actors and Threat Activity

Likelihood for an intentional scenario depends on **who can execute it**, **what capability is required**, **what gain exists**, and **whether they have access opportunity**. For example, a bug requiring infrastructure admin rights is unlikely for public users, yet becomes concerning if admin accounts are shared or compromise signals appear.

Factors to examine:

- Asset visibility and value; risk of targeted or automated attacks.
- Required knowledge, privileges, devices, network conditions, and steps.
- Availability of public exploit details or tooling, and evidence of real-world exploitation for related flaws.
- Volume of probing or anomalous activity in logs, noting that logs may be incomplete, filtered, or tampered with.
- Safeguards capable of reducing opportunity or success rates.

For **unintentional errors**, the actor need not be an attacker: it may be an operator misconfiguring settings, a developer sending a bad message, a service emitting duplicate events, or a partner returning malformed data. Examine change frequency, operational complexity, review controls, rollback capability, and historical error data.

### 3.2. Exposure Surface and Access Paths

A public API receiving heavy traffic generally offers **more opportunities for an event** than a strictly restricted internal API, though likelihood cannot automatically be deemed higher without examining permissions, flaws, and controls.

Details to clarify: number of endpoints and versions; number of callable users/accounts; whether authentication is required; level of automation; cross-network access permissions; vendor interaction paths; batch APIs or legacy routes; and how long endpoints remain exposed.

**Common trap:** "The system is on the internal network, so exploitability is low." This holds true only when network boundaries, permissions, account compromise risks, and contractor access paths are genuinely verified.

### 3.3. Weaknesses and Actual Security Control Effectiveness

A weakness reproduced in a production-like test provides strong evidence that an attack path is **feasible**, though it does not directly yield real-world exploitation frequency. Conversely, "no incidents reported" is weak evidence if the organization lacks logging or detective monitoring.

Controls influence likelihood in multiple ways:

- **Prevention:** Server-side authorization, atomic transactions, state validation, network segmentation, access control policies.
- **Opportunity reduction:** Limiting privileged accounts, narrowing endpoint scope, retiring legacy paths, removing unnecessary features.
- **Reducing per-attempt success:** MFA, approval workflows, input validation, source authentication, and message integrity.
- **Detection/stopping continuation:** Alerting, monitoring, account lockout, fraud detection, reconciliation, and timely response.

Clarify the **defined event** when claiming a control reduces likelihood. For instance, monitoring might **not lower the probability of a first unauthorized access** yet reduce the chance of prolonged access or damage scope. If the target event is "at least one record exposed," an alert fired after a record is leaked mainly affects **consequences**, and cannot automatically count as preventing the event.

### 3.4. Change Over Time

Likelihood is not a static property of a CVE, system, or dev team. When configs change, users are added, vendors integrate, new exploits emerge, privileges are revoked, or patches deploy, the underlying conditions shift.

Every likelihood estimate should carry an **assessment date, applicable period, version, stated assumptions, and reassessment triggers**.

## 4. Qualitative Methods

When data is lacking for reliable probability calculations, **qualitative assessment with explicit criteria** is usually preferable to inventing arbitrary percentages.

### 4.1. Illustrative Rating Scale

| Level | Label | Reference Assessment Basis |
|---|---|---|
| **1** | Very Low | Scenario requires multiple rare conditions; access paths restricted and related controls have strong effectiveness evidence |
| **2** | Low | Scenario feasible but faces credible barriers and limited access opportunities |
| **3** | Medium | Feasible path and meaningful opportunity exist; controls exist but have evidence gaps or weaknesses |
| **4** | High | Occurrence conditions relatively easy to meet; clear weakness, large exposure surface, or weak controls |
| **5** | Very High | Scenario actively occurring/repeating, or strong evidence indicating easy recurrence during review period |

**This scale is an educational example**, not a universal probability standard. Organizations must define milestones based on event types, timeframes, and real data. Never default to "High = 70%" unless internal methodology has been calibrated.

### 4.2. An Auditable Likelihood Scoring Process

1. Write a **risk statement** specifying event, boundaries, consequences, and review period.
2. List **necessary preconditions** and exposure surfaces.
3. Gather evidence on **opportunity, weaknesses, threat activity**, and **active controls**.
4. Select the level matching **published criteria**; where evidence is missing, state assumptions clearly.
5. Document at least one **supporting argument** and one **counter-argument** for the rating to mitigate confirmation bias.
6. Record **confidence** separately from likelihood and flag needs for additional testing.
7. Have it reviewed by the risk owner and relevant specialists; escalate if the assessment shifts a critical risk level.

Example: an endpoint requires login, a pentest report reproduced an IDOR flaw, the system holds customer data, and the fix has not been tested. The organization may tentatively rate likelihood **High** due to a clear exploit path. However, note the lack of real exploitation-opportunity metrics and incomplete logging; **confidence can only be Medium**, rather than claiming "near certainty."

### 4.3. Using Risk Matrices

A matrix typically pairs likelihood with **impact** to guide remediation priority. Illustrative example:

| Scenario | Likelihood | Impact | Decision to Consider |
|---|---|---|---|
| Unauthorized partner invoice access via IDOR | High | High | Prioritize remediation, check impact scope, and escalate appropriately |
| Debug logs lost on a low-criticality feature | Medium | Low | Optimize monitoring per priority |
| Rare bug capable of wiping all accounting data | Low | Very High | Requires deep assessment and recovery controls despite low likelihood |

If an organization maps levels 1–5 to scores and multiplies `Likelihood × Impact`, the output is strictly a **convention-based ranking index**. Ordinal scales do not become precise measurements; do not use "4 × 5 = 20" as proof of probability or monetary loss.

## 5. Quantitative Methods: When and How to Calculate?

Quantitative estimation can be useful when decisions hinge heavily on probability differences, costs, or control efficacy. However, **inputs must be grounded**, especially for rare or fast-changing incidents.

### 5.1. Probability of At Least One Success

Suppose there are `n` independent attempt opportunities in a year and the success probability of **each** opportunity is `p`, constant over the assessment period. Then:

```text
P(at least one success) = 1 - (1 - p)^n
```

**Purely hypothetical example:** There are 40 meaningful attempt opportunities in 12 months, each with a 1% success probability (`p = 0.01`). The model yields:

```text
P(at least one success)
  = 1 - (1 - 0.01)^40
  = 1 - 0.99^40
  ≈ 33.1%
```

The **33.1%** figure is a *result from illustrative assumptions*, not an observed occurrence rate or default API risk level.

Checking sensitivity while holding 40 independent opportunities constant:

| Success Probability per Attempt (Assumed) | Chance of At Least Once in 40 Opportunities |
|---|---|
| 0.2% | About 7.7% |
| 1.0% | About 33.1% |
| 3.0% | About 70.4% |

Relatively small shifts in `p` yield vastly different outcomes. Without solid grounding for `p`, **do not publish a single number with multiple decimal places** as if measured in reality.

**Model limitations:**

- Attempts may be **dependent**: after the first success, an attacker may automate expanded exploitation.
- Success probability is not necessarily constant: app versions, permissions, and controls can change mid-period.
- Not every request is a "meaningful attack opportunity"; miscounting the denominator skews results.
- You cannot infer `p` solely from test pass/fail counts in a test environment, especially when test cases are deliberately chosen.

### 5.2. Poisson Frequency Model

If event counts can be approximated by a Poisson process with **average rate** `λ` events per year, then:

```text
P(at least one event in t years) = 1 - exp(-λ × t)
```

Purely illustrative example: assuming rate `λ = 0.2` events/year under stable conditions, the chance of at least one event in one year ≈ **18.1%**. One cannot derive that rate from "the organization had one incident in five years" while ignoring missing data and shifting observation conditions.

Poisson modeling requires appropriate assumptions about event-generation processes and relatively stable intensity within model scope. Attack campaigns that **cluster in bursts**, or events triggered by a system change, may violate this model. In such cases, model by scenario/phase or use conservative intervals.

### 5.3. Conditional Chain Estimation

For a single opportunity, the conditional probability rule can be expressed as:

```text
P(successful unauthorized access)
 = P(access opportunity exists)
 × P(exploit path feasible | opportunity exists)
 × P(controls fail to block | opportunity exists, exploit path feasible)
```

This is a **conditional decomposition rule**, not an assumption that the three events are independent. Each term requires proper definition and data sources. Where data is missing, present ranges, best–baseline–worst scenarios, or retain qualitative conclusions.

### 5.4. Lessons on Denominators, Missing Observations, and Base Rates

Suppose a dashboard records **0 incidents** in 12 months. Concluding "likelihood = 0%" is wrong because:

- There may not have been enough opportunities to observe the event.
- Logging failed to record or distinguish successful actions.
- Events occurred outside monitored areas or went unreported.
- The observation window was too short for rare events.
- Future conditions differ from the past: new releases, new users, or new exploit techniques.

To infer from observed rates, you must know the **sample unit and denominator**: how many transactions, meaningful attempts, devices, config changes, or "system-years" were actually monitored. "Zero incidents recorded" is far more useful when paired with **detection coverage** and collection conditions.

## 6. What Evidence Grounds the Assessment?

No single source suffices for every scenario. A security assurance program must **triangulate multiple sources**, evaluate whether each source actually measures what is needed, and document limitations.

| Evidence Source | What Judgment Can It Support? | What Does It Not Prove on Its Own? |
|---|---|---|
| **Threat model, asset inventory, data flows** | Access opportunities, paths, assumptions about actors and controls | Percentage probability of successful attack |
| **Code/config reviews, pentests, security tests** | Feasible exploit paths; control blocks a specific set of test cases | Real-world exploitation frequency across the entire assessment period |
| **Production access logs, WAF/IDS alerts** | Detected activity, attempt trends, and coverage per configuration | All successful behavior, especially when telemetry is lacking |
| **Incident records, postmortems** | Occurred events, root causes, weaknesses, and consequences | Future recurrence at the exact same frequency |
| **Vulnerability intelligence / advisories** | Exposure trends, exploitation activity, or remediations per verified intel | That the organization is definitely being attacked via that exact path |
| **Access reviews, patch/change records** | Privilege scope, exposure changes, control status | Control effectiveness if actual runtime behavior is untested |
| **Restore/recovery, replay, chaos/fault-injection tests** | Resilience against tested failure scenarios | All failure modes and incidents outside test environments |
| **Vendor assurance reports** | Controls and scope evaluated by vendor/third party | Customer-side configurations and controls |

### 6.1. Evidence Quality

Ask these questions before using evidence to raise or lower likelihood:

1. **Reliable source?** Who generated it, who checked it, and are they independent from the implementer?
2. **Right scope?** Does it cover the system, environment, version, API routes, deployment regions, and user groups under review?
3. **Current enough?** Predates or postdates major changes, patches, vendor migrations, or incidents?
4. **Sufficient coverage?** Are legacy error paths, batch jobs, or exceptions left untested?
5. **Sufficient integrity?** Are there edit controls, change histories, and auditability trails?
6. **Reproducible?** Are scenarios, datasets, pass criteria, and results sufficient for another party to re-verify?

**Cases that do not constitute strong evidence:** a "Passed" screenshot without a build ID, a standalone CVSS score, assertions of "never been attacked," dashboards hiding log dropouts, or management sign-offs lacking technical evaluation support.

### 6.2. Confidence Differs from Likelihood

Document **assessment confidence** separately:

| Confidence | Suggested Evidence Condition | How to Report |
|---|---|---|
| **High** | Clear scenario; version-matched evidence, suitable tests, sufficient verified monitoring data | State likelihood alongside basis and remaining limits |
| **Medium** | Some direct evidence exists, but assumptions remain or a runtime path is missing | Clearly state uncovered areas and target timeline to supplement |
| **Low** | Relies mainly on expert opinion, sparse historical data, or unreliable telemetry | Use conservative ranges/scenarios and prioritize evidence collection |

For example, **High likelihood, Low confidence** is entirely plausible: a system is broadly public-facing with bug reports, yet the organization has not verified the running version and lacks logs. Never lower likelihood simply due to missing information; instead, assess conservatively and verify further.

## 7. Inherent Likelihood and Residual Likelihood

In risk management, it is often necessary to state **the level before considering control effectiveness** and **the level after considering actually operating controls**. Depending on organizational methodology, terms may be *inherent likelihood* and *residual likelihood*; always document the baseline assumptions of the comparison.

### 7.1. End-to-End Example: Cross-Invoice Access Vulnerability

**Context:** An API lets businesses download invoices by `invoiceId`. Initially, the server authenticates users but fails to check whether `invoiceId` belongs to their company.

| Aspect | Before Remediation | After Remediation and Verification |
|---|---|---|
| **Event pathway** | Valid account alters `invoiceId` to download another company's invoice | API enforces company-level authorization per invoice |
| **Access opportunity** | Endpoint open to all partner accounts | Still open to valid partners; reachability has not vanished |
| **Weakness/control evidence** | Pentest reproduced cross-access; review confirmed missing authz | Negative tests across roles return denials, policy review, production reconciliation |
| **Assessed likelihood** | Could be rated **High** if aligned with internal criteria | May decrease after verifying coverage; **never set to 0 automatically** |
| **Remaining uncertainty** | Unknown prior exploitation activity and legacy route scope | Must verify legacy batches/APIs, config state, logs, and regressions |
| **Risk owner's job** | Prioritize fix, check impact, and interim risk-reduction measures | Review evidence and decide risk reassessment per authority |

In this example, merely having a merged pull request **is not** evidence of control effectiveness in production. Do not update residual likelihood based on plans or promises.

### 7.2. Which Controls Change Likelihood, and Which Change Impact?

| Control | Typical Effect on Defined Scenario |
|---|---|
| Removing the flawed endpoint | Can eliminate one event path, reducing likelihood for that path |
| Proper object-level server-side authorization | Can lower probability of successful unauthorized access |
| Rate limiting | Can reduce attempt opportunities per period; **does not fix flawed authorization logic** |
| Fraud detection blocking transactions before completion | Can reduce probability of successful fraudulent transactions if truly timely |
| Alerting after data has been read | Mainly aids detection and reduces subsequent scope/impact; cannot undo the first exposure |
| Backup and restore | Mainly reduces data loss window, downtime, or loss; does not necessarily prevent data deletion events |
| Encryption at rest | Can reduce likelihood of reading data from lost media/storage; does not replace API access controls |

A *residual likelihood* assessment must verify that **the target event definition remains unchanged** and note which chain link the control reduces. Changing the event definition requires a fresh assessment to avoid comparing two different quantities.

## 8. Assurance Process for Likelihood Conclusions

A practical workflow links technical evidence to governance decisions:

```mermaid
flowchart TD
    A["Define objective, asset,<br/>event, and review horizon"] --> B["Gather exposure,<br/>threat, and control evidence"]
    B --> C["Select method and<br/>estimate likelihood"]
    C --> D["Document assumptions, confidence,<br/>and scope limitations"]
    D --> E{"Sufficient basis<br/>for decision?"}
    E -- "No" --> F["Additional testing,<br/>monitoring, and reassessment"]
    F --> B
    E -- "Yes" --> G["Combine with impact,<br/>determine risk level"]
    G --> H["Treatment decision,<br/>role assignment, and tracking"]
    H --> I["Implement, verify<br/>security control effectiveness"]
    I --> B
```

### 8.1. Who Is Accountable?

| Activity | Typical Participating Roles | Records to Retain |
|---|---|---|
| Define objectives and consequences | Business owner, risk owner, data owner | Objectives, classification, risk statement |
| Identify event paths and weaknesses | System owner, engineering, security | Flow diagrams, threat model, test findings |
| Estimate likelihood and confidence | Risk analyst / security assurance with specialists | Methodology, data sources, conclusions with assumptions |
| Confirm risk level and treatment plan | Risk owner, authorized governance | Risk register, decisions, and reassessment schedule |
| Implement and operate security controls | Control owner, engineering/operations | Configs, build/deploy records, logs, runtime results |
| Verify effectiveness and audit | QA, security assurance, independent assessors per mandate | Test reports, reviews, findings, retest results |

The risk owner is accountable for **the risk and treatment decision**, though they need not calculate probabilities themselves; specialists can support estimation. Risk acceptance approvers must hold proper organizational authority, especially when risks exceed delegated thresholds.

### 8.2. A Traceable Likelihood Record

The following YAML template is **synthetic data for learning**; ratings have meaning only within an organization's methodology and criteria:

```yaml
riskId: RSK-INVOICE-021
system: Partner Invoice API
scenario:
  event: Unauthorized account reads another tenant's invoice
  scope: Production API v2, partner accounts
  horizon: 12 months
  consequence: Exposure of confidential invoice data

likelihoodAssessment:
  method: qualitative-5-level
  assessedAt: 2026-11-28
  assessedByRole: Security Risk Analyst
  currentLevel: high
  confidence: medium
  evidence:
    - API-ACCESS-MATRIX-2026-11
    - PENTEST-IDOR-CASE-014
    - ORDERED-DEPLOY-CONFIG-2026-11
  supportingFacts:
    - Authorization flaw reproduced for one API route
    - Partner accounts can reach the affected route
  limitations:
    - Legacy export route not yet assessed
    - Detection telemetry coverage incomplete
  assumptions:
    - API exposure remains comparable during assessment horizon
  nextReview: 2026-12-12
  reassessmentTriggers:
    - Authorization patch deployed and verified
    - Incident or exploitation evidence discovered
    - New API route or partner group introduced

treatment:
  approach: mitigate
  actionOwnerRole: Partner API Lead
  ownerRole: Payments Risk Owner
  targetEvidence:
    - AUTHZ-REGRESSION-RUN-42
    - PROD-DEPLOY-RECORD-2026-12
```

A strong record links **risk ID → scenario → likelihood rating → evidence sources → security controls → testing → findings → treatment decision**. When updating scores after a patch, retain assessment history so audits can trace why levels changed.

### 8.3. When Is Reassessment Required?

- An actual exploit or incident occurs, or new directly relevant threat intelligence arrives.
- Deployment/rollback of fixes, or changes to authorization, IAM, network exposure, feature flags, or API routes.
- Sharp increases in account counts, transaction volume, sensitivity, or data scope.
- Control degradation; insufficient logging; failed restore tests or security tests.
- Vendor changes processing methods or an area previously excluded from audit scope is discovered.
- Exceptions approach expiration, risks exceed thresholds, or organizational methodology/scales are recalibrated.

Monitoring requires accountable owners, timelines, signal sources, and escalation paths. Reviewing "once a year" is inadequate when attack conditions or configurations shift markedly mid-cycle.

## 9. Common Mistakes

| Mistake | Why It Is Wrong | How to Fix |
|---|---|---|
| Saying "high likelihood" without defining the event | Stakeholders may end up scoring different things | Specify event, horizon, scope, and preconditions |
| Treating CVSS severity as likelihood | Vulnerability severity is not scenario occurrence probability | Analyze specific exploit path, exposure, threat, and controls |
| Counting every alert as a successful incident | Alerts can be blocked attempts, duplicates, or false positives | Separate attempts, detections, incidents, and successful events |
| Concluding likelihood is 0 due to zero prior incidents | Ignores rare events, blind spots, and changing conditions | Document detection coverage, uncertainty, and supplementary evidence |
| Lowering likelihood upon a "fixed" ticket | Fails to prove change is running and controls work | Reconcile deployment, regression tests, and monitoring |
| Multiplying chain probabilities as if independent | Conditions are often correlated or share common causes | Use conditional probability or state assumptions/scenario analysis |
| Reporting hyper-specific decimals from subjective guesses | Creates an illusion of precision | Use intervals, qualitative levels, or sensitivity analysis |
| Equating low confidence with low likelihood | Confuses unknowns with unlikeliness | Separate likelihood level from confidence; prioritize gathering evidence |
| Treating post-event alerting as preventing the first event | Confuses impact mitigation with likelihood reduction | Define event milestones and which chain link controls affect |
| Reusing old likelihood scores for a new architecture | Exposure, actors, and controls have changed | Bind assessments to versions and reassessment triggers |

## 10. Practice Exercises

### Exercise 1 — Defining Events and Evidence

A payment system allows changing the beneficiary account. Security finds an API permitting internal users to modify the beneficiary after an order is approved. The system has MFA and audit logs, yet lacks order-state-based authorization checks.

**Tasks:**

1. Write a risk statement with a specific event and a 12-month horizon.
2. Identify three factors that could raise likelihood and three controls capable of lowering it.
3. Determine **which chain links** MFA and audit logs actually affect; avoid generic claims of sufficient safety.
4. Propose four pieces of evidence to collect before the risk owner reassesses the risk post-fix.

**Hint:** The event to evaluate is **disbursing an order to an account differing from approved details**, rather than merely "a request to edit an account." Evidence must tie approval state, payload, operation permissions, and deployed version together.

### Exercise 2 — Estimating Probability with Transparent Assumptions

In a hypothetical scenario, analysts estimate **20 independent opportunities** per year to execute an improper action with a **2% success probability per opportunity**.

**Questions:** Under the independence model, what is the probability of at least one successful event in the year? Does the result remain trustworthy if the 20 opportunities come from one automated campaign or if success probability changes once an exploit path is found?

**Calculation hint:** `1 - 0.98^20 ≈ 33.2%`. This value holds strictly within the hypothetical model; real decisions require proving sources for `n` and `p` and checking dependencies.

### Exercise 3 — Reassessing Likelihood After Remediation

An IDOR bug has a merged patch that passed staging tests. Production still runs a legacy API excluded from the test suite; monitoring logs only the new API.

**Tasks:** Can likelihood be reduced immediately? How should confidence be expressed? List missing evidence and conditions needed to reach an assurance conclusion across **all** access flows.

**Hint:** Verify the running build, legacy routes, feature flags, object-level permissions, negative tests across user groups, and log scope. If only part is protected, state scope limitations rather than issuing a blanket conclusion.

## 11. Pre-Publication Likelihood Checklist

- **Scenario:** Have I defined the exact event, objective, asset, environment, and review horizon?
- **Concepts:** Am I confusing likelihood with impact, CVSS level, alert frequency, or confidence?
- **Model:** Am I using qualitative levels, frequency, probability, or conditional models? Are independence/stationarity assumptions valid?
- **Data sources:** Is evidence version-matched, properly scoped, fresh, and independently verifiable?
- **Blind spots:** Are missing logs, batch jobs, legacy APIs, privileged accounts, rare failure modes, or vendor dependencies omitted?
- **Controls:** Do controls reduce opportunity, per-attempt success, or primarily consequences? Are effectiveness results available?
- **Uncertainty:** Are confidence levels, estimate ranges, assumptions, and counter-arguments recorded separately?
- **Governance:** Has the risk owner received complete rationale, treatment decisions, and reassessment schedules?
- **Audit:** Can someone trace from the likelihood score back to the risk statement, tests/logs, control owner, deployed version, and decision history?

**Remember:** Likelihood is a **conditional, time-bound estimate** of how plausible a scenario is. In security assurance, a good estimate must be **explainable, evidence-checked, and updated whenever the system or threats change**. Treat it as part of a continuous risk management loop, not a permanent number stamped onto a system.
