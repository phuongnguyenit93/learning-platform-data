# Assurance and Risk in System Security

## 1. Why Must Security Assurance Start From Risk?

A system can pass many security tests yet still remain insecure against an organization's most critical risks. For example, a development team scans source code and finds no vulnerable dependencies with critical flaws, while an API still permits users in Organization A to read learning data belonging to Organization B. The scan result is **useful evidence**, yet insufficient to prove the objective **only authorized users can view data** has been met.

**Risk** answers: *What could go wrong, why, with what likelihood, and with what consequences?* **Security assurance** answers: *On what basis and with what level of confidence can we conclude that those risks are controlled at an acceptable level?*

Security assurance does not guarantee a system can never be attacked. It builds a **verifiable argument** that security objectives are satisfied within a defined scope, conditions, and point in time, through clear requirements, appropriate security controls, and evidence evaluating their effectiveness. Because threats and systems constantly evolve, that confidence must also be reviewed continuously.

In the **Security Assurance Overview** chapter, this topic lays the foundation for a continuous evaluation program: moving from risk analysis, defining requirements and controls, to testing, audits, handling findings, and tracking residual risk across development and operations.

### Learning Objectives

After this lesson, you will be able to:

1. Distinguish *risk*, *control*, *assurance claim*, and *assurance evidence*.
2. Use risk as the basis for selecting security requirements, controls, and verification rigor.
3. Recognize the difference between inherent risk, residual risk, and uncertainty about risk levels.
4. Build a traceability chain from security objectives to evidence and decisions to accept or treat risk.
5. Propose assurance activities across design, development, deployment, and operations.

## 2. Core Concepts

| Concept | Question to Answer | Example in a Learning Platform |
|---|---|---|
| **Asset** | What needs protection? | Learner profiles, quiz scores, session tokens, service availability |
| **Security objective** | What is the desired security state? | Only authorized people can view a given organization's learning results |
| **Threat** | Which actor or event could cause harm? | A user attempting to access profiles belonging to another organization |
| **Vulnerability/weakness** | Which condition allows the threat to materialize? | Backend checks only login, omitting per-object authorization |
| **Risk** | What harmful scenario is likely and what is its impact? | Cross-organization leakage of learning results harming confidentiality and trust |
| **Security requirement** | Which concrete criteria must the system satisfy? | Every data access must check identity, role, and organization scope |
| **Security control** | What prevents, detects, or handles incidents? | Service-layer permission checks, tenant constraints in data queries, audit logging |
| **Assurance claim** | What do we want to prove? | Results of another tenant cannot be read through the defined APIs |
| **Evidence** | What data supports or refutes the claim? | Unauthorized access test results, policy config, query review, audit logs |
| **Residual risk** | After controls are applied, what could still happen? | Policy drift on a new endpoint or an undiscovered configuration flaw |

**Risk is not synonymous with vulnerability.** A weakness is a condition that can be exploited; risk describes *the scenario and consequences in the context of assets, actors, exploitability, and controls*. A vulnerability with a high technical score does not necessarily pose high business risk in every environment; conversely, a simple authorization bug can create severe risk if it exposes sensitive data broadly.

**Compliance is also not synonymous with assurance.** Checking off adherence to a regulation or checklist provides only partial evidence. To conclude a control is effective, you must verify whether it fits real threats, is implemented accurately, and operates reliably.

## 3. How Do Risk Management and Security Assurance Connect?

*Risk management* identifies, analyzes, prioritizes, treats, monitors, and makes decisions regarding risk. Security assurance provides justified confidence to test the assumptions and conclusions of that process. Together, they form a feedback loop:

```mermaid
flowchart TD
    A["Assets, context, security objectives"] --> B["Identify threats and weaknesses"]
    B --> C["Estimate and prioritize risks"]
    C --> D["Requirements and security controls"]
    D --> E["Assurance claims and verification criteria"]
    E --> F["Collect and evaluate evidence"]
    F --> G{"Sufficient evidence, effective controls?"}
    G -- "Not yet" --> H["Remediate, retest, update risk"]
    H --> D
    G -- "Yes" --> I["Assess residual risk"]
    I --> J{"Accepted by authorized party?"}
    J -- "No" --> H
    J -- "Yes" --> K["Deploy, monitor, reassess"]
    K --> B
```

Example: an organization rates the risk of *credential stuffing* (attackers using credentials leaked elsewhere) as high. The team sets requirements to restrict automated logins, implements rate limiting, anomaly detection, and contextual multi-factor authentication. Security assurance checks each control via tests, live configurations, monitoring data, and controlled testing. If the rate-limiting rule applies only on a single node rather than cluster-wide, the evidence **alters the risk assessment** and drives remediation.

Key principle: **risk dictates what needs verification and how deeply; assurance clarifies how much risk has actually been controlled**.

## 4. Assessing Risk to Design Assurance Activities

### 4.1. Defining Scope, Assets, and Context

Do not start with a list of scanning tools. First state clearly:

- **System/scope:** services, APIs, production or staging environments, third-party components, and trust boundaries.
- **Assets and security properties:** *confidentiality*, *integrity*, *availability*, plus traceability or privacy when applicable.
- **Data flows:** where data originates, who processes it, where it is stored, and which authorization boundaries it crosses.
- **Actors and threats:** external users, internal users, compromised accounts, integration faults, operational actions.
- **Risk tolerance:** consequence or exposure limits approved by the organization and risk owner.

Scope must stay consistent between risk statements and verification results. A test run on staging with policies differing from production cannot automatically prove production configuration is secure.

### 4.2. Describing Risk as a Testable Scenario

Simple template:

> Due to **[actor/event]** exploiting **[weakness/condition]** at **[asset/data flow]**, **[incident]** may occur and lead to **[consequences for the organization/users]**.

**Weak description:** "There is an API risk."

**Good description:** "A tenant A user alters the ID on the results-viewing endpoint; because the backend omits tenant verification in the data query, they can read tenant B's results, exposing learning data and violating access policy."

A good description turns scenarios into requirements, *negative tests*, and reproducible evidence.

### 4.3. Estimating Likelihood and Impact

A common approach uses a semi-quantitative 1–5 scale. This is merely an **illustrative prioritization model**, not measured probability or a universal standard rule.

| Score | Likelihood — probability of occurring in evaluation period | Impact — consequences if it occurs |
|---|---|---|
| 1 | Very rare; requires hard-to-meet conditions | Negligible; localized impact, easy recovery |
| 2 | Unlikely; significant barriers exist | Low; limited impact, minimal disruption |
| 3 | Possible; feasible exploitation path exists | Medium; affects a group of users or processes |
| 4 | Likely; target has substantial exposure | High; significant disruption or data exposure |
| 5 | Very likely; multiple actors can easily exploit | Very high; widespread impact or severe loss |

In this example, `risk_score = likelihood × impact`, from 1 to 25. An organization might set illustrative thresholds: **1–5 low**, **6–11 medium**, **12–19 high**, **20–25 very high**. Scoring rationale, data sources, review deadlines, assessors, and real-world calibration mechanisms must be recorded.

Do not treat multiplied scores as mathematical truth: a 1–5 scale is ordinal; a rare risk with catastrophic impact may still demand top priority. When sufficient data exists, scenario analysis or deeper quantitative methods can be used. In all cases, results are reliable only when assumptions are made explicit.

### 4.4. Distinguishing Inherent Risk and Residual Risk

- **Inherent risk:** assessed in the scenario prior to accounting for the effects of the control group under consideration; how assumptions are framed must be explicitly stated.
- **Residual risk:** risk remaining after accounting for deployed controls **and their verified actual effectiveness**.
- **Uncertainty:** lack of information regarding likelihood, impact, or control effectiveness. Lacking verification evidence does not equate to low risk.

Illustrative hypothetical example:

| ID / Scenario | Inherent Risk | Planned Controls | Residual Risk *If Controls Effective* | Assurance Status |
|---|---|---|---|---|
| R-01: cross-tenant data access | L=3, I=5 ⇒ **15 (high)** | Policy across all APIs; tenant filter in queries; negative tests | L=1, I=5 ⇒ **5 (low)** | Cannot confirm level 5 if a new endpoint is untested |
| R-02: credential stuffing | L=4, I=4 ⇒ **16 (high)** | Contextual MFA, distributed rate limiting, alerting | L=2, I=4 ⇒ **8 (medium)** | Must verify live traffic and cluster-wide enforcement |

Controls usually reduce likelihood or impact scope, yet **there is no automatic point-deduction rule** from inherent risk. In R-01, impact remains 5 because if data leaks, consequences do not vanish; a likelihood of 1 is justified only after evidence shows exploitation paths are blocked. When effectiveness is unconfirmed, mark *expected/unverified residual risk* rather than reporting it as achieved.

## 5. Turning Risk Into Security Requirements, Controls, and Assurance Claims

A useful control links directly to objectives and risk scenarios. Controls can be categorized as:

- **Preventive:** stop events from happening, such as authentication, object-level authorization, encryption, secure configuration.
- **Detective:** spot anomalies or violations, such as audit logs, access monitoring, policy-change alerts.
- **Corrective/recovery:** limit consequences and restore, such as session revocation, patching, backup restoration, response procedures.
- **Compensating:** justified alternative measures when target controls cannot yet be deployed; must be verified to mitigate the same risk rather than merely listed on a checklist.

Categorization helps ensure defense does not rely on a single layer. For example, authorization blocks unauthorized access, audit logs detect suspicious activity, and revocation plus incident notification limit impact after detection.

### Traceability Matrix

| From Risk to Evidence | Example for R-01: Cross-Tenant Access |
|---|---|
| **Risk statement** | A user can read results of another tenant via an endpoint using a client-supplied ID |
| **Security objective** | Protect confidentiality and data isolation between tenants |
| **Requirement REQ-01** | Every API reading results must authenticate the subject and check permissions on both organization and data object |
| **Control CTRL-01** | Service-layer policy and tenant predicate in data queries; default deny on insufficient privilege |
| **Assurance claim CLM-01** | Across listed endpoints and roles, tenant A accounts cannot read tenant B results |
| **Evidence EV-01** | Negative integration tests with tenant B object IDs, run on target build, all returning 403/404 per API contract |
| **Evidence EV-02** | Source/policy review proving all data access paths go through authorization checks |
| **Evidence EV-03** | Production configuration check and audit logs for denied requests in the corresponding environment |
| **Acceptance criterion** | No access paths outside permission scope; tests and reviews valid with sufficient coverage; open findings remediated or conditionally approved |

A requirement stating only "the system must be secure" is hard to evaluate. A good requirement specifies **target, behavior, conditions, expected outcome, and proof method**. Similarly, claiming "we use Spring Security" describes technology, not that every endpoint and data flow enforces authorization properly.

## 6. Assurance Case: Arguments and Evidence Must Align

An **assurance case** structures one or more security claims with reasons and confirming evidence, while explicitly stating scope, assumptions, and limitations.

Example:

```text
CLAIM: Learning result data is isolated between tenants
  |
  +-- ARGUMENT: Every access path enforces object/tenant authorization
  |     +-- EVIDENCE: API -> policy matrix; backend review; negative tests
  |
  +-- ARGUMENT: Policy operates properly on the deployed system
  |     +-- EVIDENCE: Config file; post-deploy smoke tests; audit logs
  |
  +-- ASSUMPTIONS: Endpoint catalog is complete; tokens are properly verified
  +-- LIMITATIONS: New integration with partner data warehouse not yet verified
```

If a new endpoint appears that is not yet in the matrix, the claim must be **narrowed or temporarily marked unverified**, even if all existing tests are green. This is the crucial difference between *having run tests* and *having sufficient basis to conclude security*.

### Evaluating Evidence Quality

| Criterion | Verification Question | Signs of Weak Evidence |
|---|---|---|
| **Relevance** | Does it actually test the stated claim and risk? | Dependency scan used to prove access permissions are correct |
| **Coverage** | Are enough roles, paths, data boundaries, APIs, and environments covered? | Testing only one endpoint out of many similar endpoints |
| **Correctness** | Are methodology, expected results, and test data trustworthy? | Test checks only status 200 while ignoring returned data |
| **Freshness** | Does evidence apply to the currently running version and configuration? | Pentest from an old version after architecture changed |
| **Integrity & provenance** | Who created it, when, on which build, and could results be altered? | Screenshot lacking commit, timestamp, or environment |
| **Appropriate independence** | Does objectivity match severity? | Control builder self-approves without scrutiny on a material risk |
| **Repeatability** | Can it be rerun or reconciled consistently? | Manual conclusion missing conditions, test steps, and outputs |

No single type of evidence suffices for every claim. **Design documents** show intent; **source reviews and configs** show implementation; **automated tests and independent testing** show behavior under tested conditions; **monitoring/audit logs** show partial live behavior over time. They complement one another and each carries limits.

A strong evidence bundle typically includes: claim/control IDs, component version and commit, environment, execution timestamp, test scope, executing person or system, expected/actual outcomes, artifact links, open findings, and decision approver.

## 7. End-to-End Example: Protecting Learning Results on a Java Platform

Suppose a Java learning platform serves multiple organizations. The backend uses Spring Boot; an API returns quiz results to learners and instructors. Every result belongs to exactly one `tenant_id`. The organization is concerned that a user might modify `tenantId` or `learnerId` parameters in the URL to access out-of-scope results.

### 7.1. Risk and Control Criteria

- **Asset:** personal learning results and organizational data.
- **Threat:** authenticated user tries IDs belonging to another tenant; token abuse must also be considered.
- **Assumed weakness:** backend relies on client-supplied IDs without comparing against tenant scope in identity and access policy.
- **Impact:** data exposure, breached organizational boundaries, complaints, and incident response costs.
- **Objective:** never return tenant B data to an account authorized only in tenant A.
- **Controls:** token verification, service-layer permission checks, tenant constraint in queries, negative testing, logging denied access.

In Spring Security, a service-layer annotation can express the requirement (illustrative, not a complete configuration):

```java
@PreAuthorize("@tenantAccess.canReadResults(authentication, #tenantId, #learnerId)")
public ResultDto getResult(String tenantId, String learnerId) {
    // Repository must still filter by the verified tenantId.
    return resultRepository.findForTenantAndLearner(tenantId, learnerId)
        .orElseThrow(ResultNotFoundException::new);
}
```

The `canReadResults(...)` condition must rely on identity and permissions **verified server-side**, never trusting an arbitrary claim or header from the client. Method security must be enabled and properly cover call flows; data queries must preserve tenant scope. Report-export APIs, batch queries, caches, and background jobs that could bypass service methods must also be examined. These are assumptions that assurance must verify.

### 7.2. Translating Into Evidence-Collecting Tests

| Scenario | Expected Outcome | Evidence |
|---|---|---|
| Tenant A learner reads own results | Succeeds per permissions and API contract | Integration test with identity A and data A |
| Tenant A learner reads tenant B learner's results | Denied or resource hidden per policy | Negative integration test; confirm no B data in body |
| Tenant A instructor reads assigned tenant A learner's results | Succeeds within granted scope | Test combining role, organization, and learner relationship |
| Tenant A instructor tries reading B data by altering URL IDs | Denied | Tests altering `tenantId` and `learnerId` together and separately |
| Export or batch endpoint added later | Same data-isolation policy | API inventory, new endpoint review, regression tests |
| Denied request in production | No data leaked; event safely traceable | Log with correlation ID, action type, result; no tokens/secrets logged |

Negative tests must check both **status code and response payload**. A system may choose HTTP 403 or 404 depending on resource-enumeration policy; the decisive factor is returning no out-of-scope data and behaving per the published contract.

### 7.3. Risk Register and Evidence Plan

A minimal record can be managed in YAML or a risk tracking tool:

```yaml
id: R-01
scenario: "Tenant A reads learning results belonging to tenant B via API"
asset: "Tenant-scoped learning results"
owner: "Learning Results Service Owner"
inherent_risk:
  likelihood: 3
  impact: 5
  score: 15
controls:
  - id: CTRL-01
    description: "Object and tenant-level permission check"
  - id: CTRL-02
    description: "Tenant filtering in data queries"
assurance:
  claim: "CLM-01"
  criteria: "No cross-tenant reads across any in-scope API"
  evidence_required:
    - "Endpoint catalog and policy mapping"
    - "Negative integration tests across roles and tenants"
    - "Query, config review, and post-deploy smoke tests"
  evidence_status: "PARTIAL"
residual_risk:
  estimated_score_if_controls_verified: 5
  status: "UNVERIFIED"
next_action: "Add tests for export endpoint and reassess"
```

This example **does not claim the system actually achieved a score of 5**. `evidence_status: PARTIAL` and `status: UNVERIFIED` show verification is still incomplete. Risk managers should decide only with transparent context, assumptions, and gaps.

### 7.4. When Evidence Fails

Suppose tests reveal the export endpoint lacks tenant checks. Proper action includes:

1. Create a finding linked to `R-01`, `CTRL-01`, and `CLM-01`; record exploit path, scope, impact, and reproducible evidence.
2. Address immediate danger per severity (e.g., temporarily disable export or restrict access), assign an accountable person and deadline.
3. Fix authorization and query logic; add regression tests for similar endpoint classes.
4. Re-verify on the appropriate build and environment, saving artifacts for traceability.
5. Reassess likelihood/residual risk, update the claim, and submit an acceptance decision once conditions are met.

Closing a ticket because code merged is insufficient: **a finding is closed when fix effectiveness is verified**, or remains open under an explicitly approved exception decision.

## 8. Prioritizing Assurance by Risk Level

Evaluation resources are finite, so assurance depth and cadence should scale with:

- **Severity and blast radius:** sensitive assets, broad data exposure, service disruption potential.
- **Exposure:** Internet-facing APIs, high privileges, third-party integrations, new attack surfaces.
- **Uncertainty:** unverified architecture, missing tests, lack of observability, newly deployed controls.
- **Rate of change:** constantly shifting authorization policies, IAM, infrastructure, and endpoints.
- **Reliability of existing evidence:** do tests cover it, are results fresh and tied to the running version?

| Illustrative Situation | Proportional Assurance Activity |
|---|---|
| Static content change affecting no access paths or sensitive data | Change review; run appropriate baseline test suite |
| Modifying multi-tenant data access policy | Threat-model delta, independent review, negative and regression permission tests, deployment verification |
| Adding authentication service or identity provider integration | Design review, token validation, configuration, attack scenarios, integration and operational tests |
| Unauthorized access detected or critical control fails | Investigate, mitigate immediately, expand testing, reassess risk and evidence before closing finding |

**Risk-based assurance does not mean skipping checks on items scored "low."** Baseline controls like dependency management, secret management, logging, backups, and change control must still be maintained. Risk classification helps determine extra assessment depth and required independence.

## 9. Integrating Assurance Continuously Into SDLC and Operations

| Stage | Risk Activities | Assurance Activities | Artifacts to Retain |
|---|---|---|---|
| Initiation/requirements | Identify assets, context, risk appetite, key scenarios | Review security requirements and testable acceptance criteria | Risk register, requirements, owner |
| Design | Analyze trust boundaries, threat modeling, select controls | Architecture review, verify permission model and assumptions | Data flow diagrams, design decisions, claims |
| Development | Assess risk on changes to code, dependencies, APIs | Code review, static analysis, dependency/secret scans, unit & integration tests | Pipeline results tied to commits, scenario coverage |
| Pre-release | Estimate residual risk, handle material findings | Security regression, appropriate dynamic tests, reconcile configs and evidence | Release evidence, finding list and decisions |
| Operations | Monitor changes in threats, configs, attacks, and impact | Alerts, audit logs, posture/config checks, recovery exercises, access reviews | Dashboards, logs, drill results, risk reviews |
| Upon incident/exception | Update likelihood, impact, and blast radius | Root-cause investigation, assess failed controls, retest | Incident records, corrective actions, new evidence |

Automation suits repeatable conditions: failing builds when critical authorization tests fail, when dependencies exceed policy risk thresholds, or when configurations drift from approved baselines. However, a green pipeline does not replace design reviews and threat modeling; many business, authorization, and trust-boundary flaws still require contextual analysis.

### Triggers Requiring Reassessment

An assurance conclusion has an "expiration" tied to context. Re-evaluate when APIs, roles, data flows, vendors, deployment methods, or dependencies change, or when attacks, control failures, or new requirements emerge. You can combine **fixed cadences** (by risk level) with **event-driven triggers** to avoid relying indefinitely on stale evidence.

## 10. Risk Treatment, Risk Acceptance, and Accountability

After evaluation, authorized decision-makers may choose:

1. **Mitigate/Reduce:** lower likelihood or impact via controls and verify effectiveness.
2. **Avoid:** eliminate the activity or design creating unacceptable risk.
3. **Transfer/Share:** shift part of consequences or responsibility via contracts, insurance, or vendors; **does not make technical risk disappear on its own**.
4. **Accept:** approve remaining residual risk within authorized limits, recording rationale, duration, conditions, and review mechanisms.

The **risk owner** is responsible for treatment/acceptance decisions per organizational authority. **Engineering/control owners** implement and operate controls; **security/assurance** supports evaluation, verification, and challenge; **audit** can perform independent evaluation depending on governance model. One individual should not single-handedly build, verify, and accept a critical risk without appropriate checks and balances.

A risk acceptance record should specify at minimum: scenario ID, scope, residual risk level and assumptions, available/missing evidence, compensating controls, reason full remediation was deferred, approver, expiration date, and reassessment triggers. **Exceptions without review dates** easily turn into permanent vulnerabilities.

### When Not to Accept Yet

- Asset, system, or accountable owner is not clearly identified.
- Residual risk rating relies solely on a control "existing in design," without operational verification.
- Critical findings lack mitigation, owners, or remediation plans.
- Evidence is stale, lacks production scope, or conflicts with operational data.
- Decision falls outside risk appetite or exceeds the approver's authority.

When data is insufficient, mark status as **unverified**, perform supplementary evaluation, and decide on appropriate temporary mitigations; never automatically flip a risk label to "accepted."

## 11. Common Mistakes

| Mistake | Why Is It Dangerous? | Remediation |
|---|---|---|
| Treating a list of scan tools as full assurance | Misses business logic, authorization, and data flow flaws | Start from risk scenarios/claims, then choose verification methods |
| Using passing test counts as a "security score" | Tests may fail to cover actual exploit paths | Track coverage by risk, role, API, and trust boundary |
| Lowering risk scores simply because a control was installed | Controls may be misconfigured or inactive in production | Use effectiveness evidence; distinguish planned from verified |
| Verifying only at release time | Drift, permission changes, or new threats can make conclusions stale | Monitor continuously and reassess on triggers |
| Accepting risks without owners or deadlines | Nobody tracks exceptions and findings become permanent backlog | Attach owner, deadline, conditions, and expiration triggers |
| Believing compliance certification means absolute security | Compliance reflects only specific scope and assessment criteria | Reconcile evidence against the system's specific objectives and risks |

## 12. Checklist for a Security-Affecting Change

Before approving a change affecting data, access permissions, or infrastructure, the responsible person can ask:

- [ ] Are assets, context, and risk owner identified?
- [ ] Does the risk scenario specify actor, weakness, event, and consequences?
- [ ] Are assumptions for likelihood/impact and uncertainty documented?
- [ ] Are there measurable security requirements mapped to controls?
- [ ] Does each critical claim have acceptance criteria and suitable evidence?
- [ ] Is evidence tied to version, environment, timestamp, scope, provenance, and outcome?
- [ ] Have negative cases, permission boundaries, and alternative paths been considered?
- [ ] Do findings have severity, owner, due date, and retest results?
- [ ] Is residual risk based on verified control effectiveness?
- [ ] Are treatment/acceptance decisions made under proper authority, with review schedule or reassessment triggers?

A checklist aids memory; **conclusion quality still depends on the accuracy and completeness of evidence for each risk scenario**.

## 13. Self-Review Questions

1. Why is "no alerts from SAST" insufficient to prove an API prevents cross-tenant data access?
2. For a control deployed but not yet verified in production, how should residual risk and assurance status be recorded?
3. Is a six-month-old pentest report still valid after the team swaps identity providers and adds an export endpoint? What supplementary evidence is required?
4. When must a risk with low likelihood yet very high impact still receive high assurance priority?
5. If a negative test uncovers an authorization bug, what conditions are needed to close the finding and update the risk register?

## 14. Key Takeaways

- **Risk** states harmful scenarios, priority levels, and organizational tolerance limits.
- **Security assurance** delivers scoped, evidence-backed conclusions on how well requirements/controls manage those scenarios.
- A useful traceability chain is **risk → objective/requirement → control → claim → evidence → residual risk → decision → monitoring**.
- Evidence must be relevant, sufficiently scoped, accurate, fresh, traceable, and have proportional independence.
- Assurance is a **continuous activity following change and risk**, not a one-time check claiming eternal security.

### Reference Guidance

- **NIST SP 800-30 Rev. 1 — Guide for Conducting Risk Assessments:** methodology for identifying and assessing security risks.
- **NIST SP 800-53 Rev. 5 — Security and Privacy Controls for Information Systems and Organizations:** control library for contextual selection and evaluation.
- **ISO/IEC 27005 — Information security risk management:** guidance on information security risk management.
- **OWASP ASVS — Application Security Verification Standard:** requirements/verification catalog usable when defining web application assurance criteria.

The documents above provide reference frameworks; risk levels, scoring methods, and acceptance thresholds in this lesson are **illustrative examples** and must be defined by each organization based on its specific system, regulations, and context.
