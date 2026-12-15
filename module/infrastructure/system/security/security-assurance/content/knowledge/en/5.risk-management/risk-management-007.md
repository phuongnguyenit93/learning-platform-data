# Risk Score – Evidence-Based Security Risk Scoring

## Learning Objectives

After this lesson, you will be able to:

- Explain what a **risk score** is, why risk remediation priorities need structured quantification/standardization, and the limits of a single number.
- Identify factors that shift risk assessments: assets, threat events, weaknesses, likelihood, impact, scope, timeframe, and data confidence.
- Build a transparent **likelihood × impact** scale, calculate and interpret scores on a 5×5 matrix without treating 1–5 ordinal ranks as exact probabilities or currency.
- Distinguish between **inherent risk**, **residual risk**, and risk levels accepted by authorized organizational governance.
- Connect risk scores with requirements, security controls, testing, audits, operational evidence, findings, and remediation in a **continuous security assurance** program.
- Work through a practical Java/Spring Boot API example and present an auditable risk assessment record.

## 1. What Is a Risk Score and Which Decisions Does It Serve?

A **risk score** is a value assigned according to a **defined assessment methodology** to represent the risk level of a situation in a specific context. Scores help stakeholders compare, prioritize, select treatments, monitor trends, and escalate situations exceeding acceptable thresholds.

In security risk management, a **risk scenario** should specify at minimum:

> **Who/what can cause which event, exploiting what condition or weakness, affecting which asset/objective, within what scope and timeframe?**

Example: "An authenticated user can alter `documentId` in the report export API to download another tenant's document, leading to customer data exposure in production." This is far more useful than "API has an IDOR bug," because it states **attack path, preconditions, asset, and consequence**.

In the **SECURITY_SECURITY_ASSURANCE** module, risk scores serve as a key input to determine the **required assurance level**: higher risks may warrant layered controls, broader test coverage, independent reviews, and stronger operating-effectiveness evidence. Scores also justify why one finding takes remediation priority over others.

However, **a score is not evidence of system security**. "Risk score dropped from 20 to 10" is merely an assessment conclusion; to be credible, it requires evidence that controls are deployed and genuinely operating across the right scope.

### Distinguishing Terms

| Term | Meaning | Example |
| --- | --- | --- |
| **Asset** | Valuable information, system, or capability needing protection | Orders database, payment service |
| **Threat** | Source or situation capable of causing harm | Attacker stealing tokens, staff making operational mistakes |
| **Vulnerability** | Condition that can be exploited or lead to loss | API missing object-level authorization check |
| **Risk scenario** | How a threat and weakness produce a specific consequence | User A reads B's profile via ID |
| **Likelihood** | Assessment of how plausible/likely the harmful event is within scope and horizon | "High" because endpoint is public and easy to abuse |
| **Impact** | Magnitude of consequences if the scenario occurs | Customer data exposure and legal effects |
| **Risk score** | Score under an agreed scale/methodology | `4 × 5 = 20` |
| **Risk level** | Priority tier derived per defined thresholds | Critical per illustrative internal matrix |
| **Risk treatment** | Decision to mitigate, avoid, share/transfer, or accept risk | Fix authz, disable endpoint, buy insurance, or accept conditionally |
| **Risk owner** | Person accountable and authorized for decisions on the risk | Authorized service/business unit owner |

**Never equate a single vulnerability's severity with the entire system's risk score.** A CVSS base score describes technical severity under the relevant CVSS model; an organization's risk score must also consider actual exploitability, assets, exposure, controls, and business impact. A high CVSS might not be top priority in every environment, while a severe business logic flaw may have no CVE.

## 2. Scoring Must Begin with Context and Scope

Before assigning any number, an assessor must define:

1. **System/assets:** services, datasets, workflows, infrastructure, tenants, regions, and owners.
2. **Security objectives:** confidentiality, integrity, availability, authentication/authorization, traceability, and relevant obligations.
3. **Scenario:** actor, conditions, exploit path, adverse event, and consequences.
4. **Evaluated state:** proposed architecture, test environment or live production, app revision, policies, and infrastructure version.
5. **Time horizon:** e.g., assessing risk over the next 12 months; this horizon must be explicit and consistent across compared scenarios.
6. **Assumptions and confidence:** which data is verified, and what remains unknown or unobserved.
7. **Reference baseline/tolerance:** impact criteria, acceptance thresholds, and organizational approval authorities.

The same vulnerability need not share the same risk score in staging with synthetic data versus production with real data. Likewise, exposing an internal API to the public Internet can raise the risk score without a single line of code changing.

### Examples of Scenario Descriptions

| Vague Description | Scorable Description |
| --- | --- |
| "No MFA." | "Cloud admin accounts can log in using leaked passwords without secondary verification; risk of IAM modification and production data extraction." |
| "SQL injection bug." | "Order lookup endpoint accepts unparameterized input; unauthenticated users can send payloads to read order data in a production-connected database." |
| "Insufficient logging." | "Over the past 30 days, privilege escalation events from account B were not forwarded to monitoring; unauthorized actions could go undetected." |

**A risk score is meaningful only when compared items use equivalent criteria and scope.** If two teams use different likelihood scales, comparing their raw scores misleads.

## 3. Common Scoring Approaches

No single formula is mandatory for every organization. Options include:

| Assessment Approach | Representation | When Useful | Limitations |
| --- | --- | --- | --- |
| **Qualitative** | Low / Medium / High / Very High | Lacks quantitative data but has experts and clear criteria | Subjective judgment risk; requires calibration and challenge |
| **Semi-quantitative** | Likelihood 1–5 × impact 1–5 and matrix | Prioritizes many risks via a uniform workflow | Ordinal scores do not measure absolute probability/loss |
| **Quantitative** | Probability/frequency, loss distributions, or expected loss per suitable model | Sufficient quality data for economic analysis and investment choices | Model data, assumptions, and uncertainty can be large |
| **Hybrid** | Matrix for triage; deep quantitative analysis for critical risks | Balances assessment cost and decision needs | Requires clear explanation when switching methods or units |

This lesson uses a **5×5 matrix** as an **illustrative internal methodology** for practice. Scores, thresholds, and policies below are illustrative examples—not universal standards or rules imposed by NIST/ISO. Organizations must pick methods fitting their risk appetite, assessment conditions, and applicable requirements.

## 4. Building a 1–5 Likelihood Scale

**Likelihood** answers: how plausible is the harmful scenario within the evaluated scope and horizon? Do not equate technical **ease of exploitation** with real-world frequency/likelihood of consequential events: also examine actor presence, access paths, prerequisites, and active controls.

A reference rubric:

| Score | Label | Illustrative Qualitative Definition |
| ---: | --- | --- |
| **1** | Very Low | Requires multiple rare conditions; few or no practical access paths observed within assessment scope |
| **2** | Low | Possible but requires difficult preconditions; verified controls substantially restrict it |
| **3** | Medium | Plausible scenario and some favorable conditions exist; evidence insufficient to deem common or rare |
| **4** | High | Exploit path relatively accessible, conditions available, current weaknesses create clear opportunity |
| **5** | Very High | Harm path actively present or supported by relevant activity/recurrence evidence, minimal barriers in scope |

This rubric **does not convert score 4 into "80%."** If an organization wants exact probability thresholds, it needs data and an independently calibrated model. In qualitative approaches, accompany every score with rationale and evidence sources.

Common factors examined:

- **Exposure:** public Internet, internal network only, required privileges, number of affected endpoints or tenants.
- **Exploitability:** complexity, user interaction needed, automation potential, feasible exploit path.
- **Threat landscape:** signs of targeting against the organization, widely exploited flaws, threat intel with provenance and validity dates.
- **Control state:** whether authorization checks are actually enforced, and whether rate limits and monitoring work effectively.
- **Historical events:** incidents, near misses, exploit attempts, alerts, and telemetry data; account for telemetry coverage.
- **Observation confidence:** "zero attacks seen" does not prove tiny likelihood if logs are missing or detection rules do not exist.

For unintentional scenarios like misconfigurations or accidental deletion, likelihood must also consider change frequency, automation level, approvals, rollbacks, and similar past errors—not solely malicious actors.

## 5. Building a 1–5 Impact Scale

**Impact** is the consequence to business and security objectives if the harmful scenario occurs. It can involve data loss, downtime, fraud, financial harm, legal issues, privacy, reputation, human safety, and customer obligations. Never use CVSS numbers or request counts alone as the impact level.

| Score | Label | Illustrative Business Impact Definition |
| ---: | --- | --- |
| **1** | Negligible | Very minor disruption or effect, easy recovery, no significant sensitive data affected |
| **2** | Minor | Bounded impact, quick recovery, small user/asset scope |
| **3** | Significant | Important function or data affected locally; requires coordinated handling and notable resources |
| **4** | Severe | Major impact on customers, vital services, or sensitive data; likely significant obligations and costs |
| **5** | Catastrophic | Potential large-scale or hard-to-reverse consequences severely impacting business, privacy, legal duties, or safety |

To avoid arbitrary scoring, organizations should define **specific anchors** for each criterion: customer counts, data-loss limits, outage duration, costs, sensitivity, legal obligations, and human impact. For example, 30 minutes of downtime might be low for an internal info page yet very high for an emergency dispatch system.

### When Multiple Impact Types Exist

| Impact Dimension | Practical Questions |
| --- | --- |
| Data confidentiality | What type of data could be exposed, at what volume and sensitivity? |
| Integrity | How far could data/transactions be altered, and can it be detected and recovered? |
| Availability | Which services stop, for how long, who is impacted, and what RTO/RPO commitments apply? |
| Financial/business | Direct, indirect, or business-halt losses at what scale? |
| Legal/privacy | Which notification, investigation, penalty, or contractual duties apply in context? |
| Safety and reputation | Are consequences to people or trust significant? |

Some organizations take the **highest impact level** among critical dimensions, while others use calibrated aggregation rules. Never automatically average dimensions to blur catastrophic safety or privacy impacts. **Aggregation rules must be published upfront** and noted in assessment records.

## 6. Computing Risk Scores with a 5×5 Matrix

Under the illustrative semi-quantitative model:

\[
\text{Risk score} = L \times I
\]

Where **L** is likelihood (1–5) and **I** is impact (1–5). Scores range from **1 to 25**.

| Likelihood \ Impact | **1** | **2** | **3** | **4** | **5** |
| :--- | ---: | ---: | ---: | ---: | ---: |
| **5** | 5 | 10 | 15 | 20 | 25 |
| **4** | 4 | 8 | 12 | 16 | 20 |
| **3** | 3 | 6 | 9 | 12 | 15 |
| **2** | 2 | 4 | 6 | 8 | 10 |
| **1** | 1 | 2 | 3 | 4 | 5 |

Example priority tiers for this lesson:

| Score | Illustrative Risk Level | Reference Response |
| ---: | --- | --- |
| **1–4** | Low | Monitor and maintain controls; review on appropriate schedule |
| **5–9** | Medium | Maintain mitigation/monitoring plan per owner and policy |
| **10–16** | High | Prioritize treatment; require review and proper approval before related decisions |
| **17–25** | Critical | Escalate immediately per policy; consider urgent mitigation or pausing the risky activity |

**These are example thresholds.** In live environments, remediation SLAs, release gates, and approval authorities must derive from organizational policy; a score itself never commands "shut down production."

### Two Key Caveats When Reading Scores

**First:** 1–5 scales are typically *ordinal*, without guaranteeing the gap 4→5 equals 2→3 in probability or cost. Thus `L×I` is a **prioritization convention**, not an absolute expected-loss calculation. Score 20 does not mean "twice as dangerous" as score 10.

**Second:** multiplication yields identical numbers from vastly different situations. `L=5, I=2` and `L=2, I=5` both equal 10, yet one occurs often with minor impact while the other is rarer with severe consequences. Policies must allow **separate escalation for catastrophic impacts** or legal duties even when the product score is lower.

## 7. Initial Risk Score vs. Post-Control Risk Score

Distinguish between:

- **Inherent risk:** scenario risk level **before accounting for evaluated controls** under explicit baseline assumptions; methodology must be documented and consistent.
- **Residual risk:** risk level after accounting for deployed controls with **grounded effectiveness evaluation**, alongside remaining limitations.
- **Target risk:** desired level after planned actions; **not yet current state**.
- **Risk acceptance:** authorized decision to bear residual risk under defined scope/conditions; does not turn a failed control into a pass.

A basic decision workflow:

~~~mermaid
flowchart TD
    A["Describe risk scenario and scope"] --> B["Assess initial L/I with explicit assumptions"]
    B --> C["Define controls and acceptance criteria"]
    C --> D["Deploy controls, test, and collect evidence"]
    D --> E{"Are controls verified effective?"}
    E -- "Yes" --> F["Reassess L/I and residual score"]
    E -- "No or insufficient evidence" --> G["Do not lower score on assumptions"]
    G --> H["Finding, fix, retest, or treat risk per authority"]
    H --> D
    F --> I{"Is residual level within decision limits?"}
    I -- "Yes" --> J["Record decision, owner, reassessment terms"]
    I -- "No" --> H
~~~

**Never subtract a mechanical percentage** whenever a control is added. A control shifts likelihood/impact only if it genuinely alters harm conditions and the shift is grounded. For instance, adding logging does not directly block unauthorized access; it supports detection and impact containment under certain conditions, requiring detection and response-time evidence.

## 8. Complete Example: Risk Score for a Cross-Tenant Document Export API

**Context:** a Java/Spring Boot application exposes `GET /api/reports/{id}/export` returning CSV. The API requires login yet fails to verify whether the user has permission for reports owned by another tenant. Reports contain sensitive customer data; the endpoint runs in production and is callable by many accounts.

### Step 1 — Define the Risk and Objectives

| Component | Description |
| --- | --- |
| **Risk ID** | RISK-DATA-007 |
| **Asset** | Sensitive customer reports in `report-service` |
| **Threat scenario** | Tenant A user alters ID and downloads Tenant B's CSV |
| **Weakness** | Endpoint checks "logged in" only, omitting object/tenant authorization |
| **Objective** | Protect data confidentiality and tenant isolation |
| **Scope** | Production, export endpoint and similar report download flows |
| **Assessment horizon** | Example: next 12 months, adjustable per organizational rules |

### Step 2 — Initial Score with Rationale

**Likelihood = 4 (high):** many accounts can invoke the API; IDs can be known or guessed under relevant conditions; object-level checks are absent. However, ID discovery methods, API scope, and practical exploitability need verification; this is an **illustrative assumption-based rating**.

**Impact = 5 (catastrophic):** if numerous sensitive reports are downloaded without authorization, consequences for privacy, customers, and business liability could be severe. Actual score depends on data volume, asset classification, and applicable obligations.

\[
L = 4,\qquad I = 5,\qquad R_{\text{inherent}} = 4\times 5 = 20
\]

Under the sample thresholds in Section 6: **Critical (20/25)**.

### Step 3 — Select Controls and Acceptance Criteria

| ID | Control or Activity | Outcome to Verify |
| --- | --- | --- |
| CTRL-AUTHZ-01 | Per-report authorization binding actor, tenant, and action | Tenant A cannot read/export B's report; valid users succeed |
| CTRL-AUTHZ-02 | Shared authorization path for view, download, export, and batch | No bypass paths across any in-scope route |
| CTRL-TEST-01 | Automated negative/positive tests in CI on real routes | Real fixtures and active security filters; tests reproduce prior flaw |
| CTRL-OPS-01 | Release controls and image digest verification in target environment | Tested build matches what is actually running |
| CTRL-LOG-01 | Log denied accesses and detect relevant anomalies | Events reach monitoring and trigger response handling in tests |

### Step 4 — Collect Evidence Before Re-Scoring

Examples of evidence requiring actual collection:

- Reviewed pull request containing authorization logic changes and scope explanation.
- Integration test suite covering valid users, different tenants, unauthenticated callers, insufficient roles, and export endpoints.
- CI run tied to commit and artifact digest, showing failure before fix and pass after fix.
- Reconciliation of artifact digest against live deployment; inspection of relevant policies and configs in target environment.
- Controlled end-to-end tests with test data, plus logs and alerts if in scope.
- Review results for sibling endpoints, findings, reviewers, and remaining limitations.

A mocked test returning HTTP 403 does not prove the entire API is protected. Evidence must match **real execution paths** and all access paths covered by the claim.

### Step 5 — Calculate Residual Risk and Decide

Suppose object-level authorization is verified across relevant routes, permission policies and deployed builds are reconciled. The team has grounds to lower **likelihood from 4 to 2**, while **impact stays 5** because if the control is bypassed and reports leak, potential consequences do not shrink automatically:

\[
L_{\text{residual}}=2,\quad I_{\text{residual}}=5,\quad
R_{\text{residual}}=2\times 5=10
\]

On the illustrative scale, **10 = High**. Lowering 20 to 10 is valid **only when assumptions are backed by evidence and reviewed by assessors**; this is not a measured metric of a real system. A High risk may still exceed risk tolerance, requiring further controls, independent review, or an authorized risk decision.

**Common mistake:** teams set residual score = 4 upon merging the fix PR, before testing or deployment, then cite it as proof the risk is "handled." That is merely **expected post-fix state**, not verified residual risk.

## 9. Scores and Evidence in Security Assurance Records

Risk scores support decisions only when **rationale, data sources, methodology, and accountable owners** remain traceable.

### Traceability Chain

~~~text
RISK-DATA-007: Unauthorized cross-tenant report download
    -> OBJ-CONF-01: Protect confidentiality
    -> REQ-AUTHZ-01: Report- and tenant-level authorization
    -> CTRL-AUTHZ-01: Authorization check on every read/export route
    -> TEST-AUTHZ-01: Negative/positive integration and end-to-end tests
    -> EV-AUTHZ-01: Test results + commit + image digest + deployment
    -> FIND-AUTHZ-01: Route missing authorization check (if any remain)
    -> RISK-REVIEW-01: Residual score, limitations, and treatment decision
~~~

### Risk Register Record Template

The template below uses `<...>` placeholders, **does not depict real assessment results**, and does not confirm control compliance:

~~~yaml
risk_id: RISK-DATA-007
title: "Unauthorized cross-tenant report read"
scenario: "Tenant A user exports report belonging to Tenant B"
asset: "report-service/customer-reports"
environment: production
assessment_period: "<START_END_OR_TIME_HORIZON>"
assessment_date: "<ISO_8601_DATE>"
assessment_method: "likelihood-impact-matrix-5x5-v1"
risk_owner: "<AUTHORIZED_RISK_OWNER>"
assessor: "<PERSON_OR_TEAM>"
initial_assessment:
  likelihood: 4
  impact: 5
  score: 20
  level: critical
  rationale: "<EVIDENCE_BASED_REASONING>"
controls:
  - id: CTRL-AUTHZ-01
    implementation_ref: "<REVIEWED_COMMIT>"
    evaluation_ref: "<TEST_RUN_OR_ASSESSMENT>"
  - id: CTRL-OPS-01
    implementation_ref: "<DEPLOYMENT_ID>"
    evaluation_ref: "<RUNTIME_CHECK>"
residual_assessment:
  likelihood: 2
  impact: 5
  score: 10
  level: high
  valid_only_if: "All listed controls have verified effectiveness"
confidence: "<HIGH_MEDIUM_LOW_AND_RATIONALE>"
limitations: "<MISSING_EVIDENCE_AND_UNTESTED_SCOPE>"
decision:
  treatment: "<MITIGATE_AVOID_SHARE_ACCEPT>"
  approving_authority: "<APPROVER>"
  decision_ref: "<APPROVAL_OR_TICKET_ID>"
  due_date: "<REVIEW_OR_REMEDIATION_DATE>"
review_triggers:
  - "Changes to authorization or tenant flows"
  - "Changes to production permissions/environment"
  - "Exploitation detected or control failure"
evidence_refs:
  - "<SOURCE_CONTROL_AND_REVIEW>"
  - "<TEST_RESULT>"
  - "<DEPLOYMENT_AND_RUNTIME_VERIFICATION>"
~~~

Every score field requires a **rationale** explaining why that level was chosen. If data is insufficient, assessors must state confidence and uncertainty ranges or "insufficient data" instead of issuing an exact-looking number.

### Control Evaluation Status Differs from Risk Score Status

| Control Status | What Can Be Concluded | Effect on Residual Score |
| --- | --- | --- |
| **Verified effective** | Control meets requirements within tested scope and time | Grounds to consider lowering score if control genuinely reduces likelihood/impact |
| **Insufficient evidence** | Control effectiveness cannot yet be concluded | Do not infer score reduction from design docs or promises |
| **Failed** | Evidence reveals a deficiency | Remediate, reassess, and potentially raise score to reflect reality |
| **Accepted exception** | Authorized authority bears residual risk under specific terms | Does not alter technical facts or assessment ratings |

## 10. Tools and Data Supporting Scoring

Assessments should rest on clearly contextualized data sources:

| Data Source | Supports Assessment | Inference Pitfalls to Avoid |
| --- | --- | --- |
| Asset inventory and data classification | Defining scope, sensitivity, and consequences | A "low" CMDB asset may misrepresent current live data |
| Threat models, attack paths, pentests | Defining scenarios, feasibility, and exploit conditions | One failed test path does not prove no other path exists |
| CVSS and advisories | Reference for technical vulnerability severity | CVSS does not replace business impact and organizational context |
| Real exploitation data, threat intel | Adding threat-behavior signals and priority cues | External signals do not prove your specific system was exploited |
| Tests, reviews, scans, deployment configs | Checking whether controls are deployed and tested | CI pass does not prove production runs properly |
| Logs, incidents, near misses, detection tests | Observing events and detection capability | Zero alerts does not mean zero occurrences |
| Business data, RTO/RPO, legal requirements | Calibrating impact criteria | Do not reuse another context's figures without checking applicability |

Automated scoring tools can aggregate data, compute rules, and prompt reviews; **never auto-generate risk acceptance decisions** from a simple formula when business context or evidence is lacking.

## 11. Java Example: Consistent Rubric Scoring

The Java 17+ snippet below only **automates the illustrative formula and thresholds**. It does not determine likelihood and impact from external facts, replace assessor reviews, or evaluate control effectiveness.

~~~java
public final class RiskScoreExample {
    public enum Level {
        LOW, MEDIUM, HIGH, CRITICAL
    }

    public record RiskScore(int likelihood, int impact) {
        public RiskScore {
            if (likelihood < 1 || likelihood > 5) {
                throw new IllegalArgumentException("likelihood must be from 1 to 5");
            }
            if (impact < 1 || impact > 5) {
                throw new IllegalArgumentException("impact must be from 1 to 5");
            }
        }

        public int value() {
            return likelihood * impact;
        }

        public Level level() {
            int score = value();
            if (score >= 17) return Level.CRITICAL;
            if (score >= 10) return Level.HIGH;
            if (score >= 5) return Level.MEDIUM;
            return Level.LOW;
        }
    }

    public static void main(String[] args) {
        RiskScore before = new RiskScore(4, 5);
        RiskScore after = new RiskScore(2, 5);

        System.out.println(before.value() + " / " + before.level());
        System.out.println(after.value() + " / " + after.level());
        // 20 / CRITICAL
        // 10 / HIGH
    }
}
~~~

To put this logic into a real application, add **matrix versioning**, special risk blocking/escalation policies, change history, auditability, and approvals. Never let a developer tweak thresholds to "make the pipeline green" without governance and review. Boundary cases (1, 4, 5, 9, 10, 16, 17, 25) should be verified if code outputs drive real decisions.

## 12. Turning Risk Scores into Priorities and Treatment Plans

Risk scores guide **what to fix first, who is accountable, deadlines, and required evidence rigor**. Common treatment options:

| Treatment Option | When to Consider | Example | Accountabilities to Define |
| --- | --- | --- | --- |
| **Mitigate** | Feasible controls reduce likelihood or impact | Add authorization, network segmentation, improve recovery | Control owner, implementer, verifier, risk owner |
| **Avoid** | Risk-generating activity is unnecessary or beyond control capability | Disable public export endpoint lacking safe access control | Business owner and change approver |
| **Share/transfer** | Appropriate contractual/insurance/obligation-sharing mechanism exists | Vendor agreements, cyber insurance | Contract/risk owner; confirm retained risk |
| **Accept** | Risk within thresholds and approved by authorized governance | Time-bound exception, compensating controls, review schedule | Risk owner/authority, never automatically the finding reporter |

**Sharing risk does not eliminate accountability**, especially for data, legal obligations, and customer rights. Risk acceptance is a documented governance decision—not proof a control was fixed.

A **risk treatment plan** requires: risk ID, current score/rationale, target level, specific measures, control owner, risk owner, verifier, deadline, success criteria, expected evidence, business cost/impact, escalation path, and reassessment date.

### When Two Risks Have the Same Score

Suppose RISK-A = `5 × 2 = 10` (frequent minor outages) and RISK-B = `2 × 5 = 10` (rare but severe legal consequences). To prioritize, also examine:

- Non-negotiable regulations or mandatory obligations.
- Exposure, affected user counts, and detection/remediation times.
- Potential for one event to degrade multiple controls or cascade across systems.
- Data reliability and uncertainty.
- Efficacy, cost, and rollout time of mitigation measures.
- Priority rules for extreme impacts per risk appetite.

Therefore, dashboards should retain **both L and I**, rationale, and timestamps—not just a "score" column.

## 13. Risk Scores in Continuous Development and Operations

Risk scores can shift **when the environment or evidence changes**. Establish both event-driven and periodic reassessment mechanisms.

| Trigger | What Must Be Re-Checked | Updated Evidence |
| --- | --- | --- |
| Adding an API, trust boundary, or new data flow | Threat scenario, L/I, and control scope | Threat model, requirements, reviews, tests |
| AuthN/AuthZ changes | Exploitability, actual privileges, and bypass risk | Authorization tests, IAM policies, commits/builds |
| Dependency updates or new advisories | Exposure, exploitability, affected assets | SBOM/inventory, SCA, triage, and patches |
| Deploying a new production build | Were controls deployed properly; any config drift? | Artifact digests, deployment records, runtime validation |
| Exploit or incident detected | Likelihood, impact, blast radius, and validity of old scores | Incident timeline, logs, evidence, and reassessment |
| Monitoring or backup control fails | Loss of detection/recovery; impact and residual risk | Alerts, detection tests, restore drills |
| Remediation completed | Retest results, control status, and residual score | Regression tests, reviews, deployments, retests |
| Periodic audit/review cycle | Are scores still valid; are exceptions expired? | Risk register, sign-offs, control evidence, findings |

Useful metrics: percentage of high risks with owners, percentage of assessments with full rationale, percentage of scores still valid in period, overdue exception count, percentage of findings retested in the right environment, and lag between control changes and reassessment.

Never adopt a KPI to "lower average risk scores at all costs." That incentivizes subjective score cuts or hiding severe situations. Track **evidence quality, genuine exposure/control shifts, coverage, and confidence**.

## 14. Common Mistakes

| Mistake | Why Is It Dangerous? | How to Fix |
| --- | --- | --- |
| "Every CVSS 9.8 equals a company risk score of 9.8." | CVSS severity does not represent full business risk | Use CVSS as one input; evaluate assets, exposure, controls, and impact |
| "Likelihood 4 means 80% probability of attack." | Ordinal 1–5 scales carry no inherent probability meaning | State qualitative rubrics; use probability only with calibrated models |
| "Having a firewall/monitoring automatically cuts 50% of the score." | Fails to prove controls prevent events or reduce harm | Link controls, tests, deployments, and operating effectiveness |
| "Zero alerts means low risk." | Missing logs or detection rules cause blind spots | Verify telemetry coverage and detection tests |
| "Score calculated in staging applies directly to production." | Data, configs, users, and exposure differ | Record environment/scope and reassess upon deployment |
| "Same score means identical priority." | L/I, obligations, and consequences can differ wildly | Preserve L/I separately; apply escalation criteria and risk appetite |
| "Closing a finding automatically means low residual risk." | Fails to prove controls work on the deployed fix | Require retests, reviews, and runtime evidence |
| "Risk owner can tweak scores to ship faster." | Breaks traceability and masks technical gaps | Version rubrics, log rationale, history, reviewers, and approval authority |
| "Risk acceptance means the control passed." | Governance decisions do not alter technical facts | Keep finding/control status separate from acceptance records |

## 15. Practice Exercise

**Scenario:** An account registration system has a password reset endpoint. It sends reset emails without rate-limiting by identity or request source. Request volume shows an anomalous spike. Development proposes raising the risk score from Medium to High and adding rate limiting; Operations argues "we already have a WAF, so risk is definitely low."

Complete the following:

1. Write a **risk scenario** specifying actor, weakness, event, and consequences; distinguish email flooding, resource abuse, and account takeover plausibility.
2. State assumptions on environment, scope, and horizon; select L and I on a 1–5 scale and justify.
3. Identify data supporting likelihood: access logs, telemetry, WAF coverage, bypass potential, quota effectiveness, observed event counts, and limitations.
4. Propose security controls and tests for rate limiting, IP vs. account behavior, user-enumeration protection, and legitimate reset flows.
5. Assemble the evidence required before lowering residual score; identify reviewers and who holds authority to accept remaining risk.
6. Define reassessment triggers when WAF rules change, attacks occur, reset logic redeploys, or new findings appear.

### An Illustrative Solution

**Scenario:** an Internet actor can send massive reset requests for a single or multiple accounts; lacking effective rate limits leads to mass emailing, resource consumption, and service degradation. Account takeover requires a **separate scenario**: missing reset rate limits **does not automatically prove** reset tokens are guessable or accounts can be hijacked; evaluating takeover requires additional conditions and evidence.

Assuming a public endpoint, heavy repeated requests, and no evidence of WAF effectiveness on the actual traffic path, an assessor might **illustratively** score likelihood = 4, impact = 3 for email flooding, score = `4 × 3 = 12` (High on the lesson scale). Real conclusions require metrics, business impact, and organizational policy.

Controls could include multi-dimensional rate limits per account/source, anti-abuse at app and edge layers, resource/queue caps, non-enumerating error messages, and coverage monitoring. Test both normal and threshold-exceeding requests, multiple sources, proxies, retries, time windows, and effects on legitimate users. Only after reconciling policies, tests, deployed versions, and operational signals can the team reassess likelihood.

If the score remains High or evidence is insufficient, the authorized risk owner must decide on treatment or a time-bound exception. **Never reduce the residual score based solely on the WAF being turned on.**

## Key Takeaways

- **A risk score is a decision-support tool** calculated within a defined context, scope, timeframe, and methodology; scores are not evidence of system security.
- In a 5×5 matrix, `likelihood × impact` yields an **ordinal semi-quantitative index**, not absolute probability or loss.
- Separate **inherent risk, target risk, and residual risk**, documenting conditions and evidence for every score reduction.
- **Written or merged controls do not prove operating effectiveness**: tests, reviews, versions/deployments, scope, and re-verifiability are required.
- Strong risk score records trace **risk → objective → requirement → control → evidence → finding → retest → decision**, complete with owner and reassessment timing.
- Continuous security assurance demands **updating risk scores upon new findings, changes, incidents, or evidence**, coordinated across engineering, operations, security, audit, and authorized risk acceptance governance.
