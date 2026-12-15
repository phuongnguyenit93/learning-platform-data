# What Is Risk?

In the **Risk Management** chapter, **risk** is a foundational concept for answering the question: **What could happen, why could it happen, what are the consequences for the organization's objectives, and do we have sufficient grounds to accept the current level of risk?**

In information security, risk arises when an uncertain event or situation could affect the objectives of protecting data, services, assets, people, and business operations. For example, an online learning platform could expose learning results if an API performs incomplete authorization checks, experience downtime if hit by a denial-of-service attack, or lose data if backups fail to restore when needed.

In the **SECURITY_SECURITY_ASSURANCE** module, understanding risk does not stop at "listing hazards." We must **demonstrate with evidence** that security objectives are being met: identifying risks, defining requirements, designing security controls, testing, evaluating operating effectiveness, auditing, and remediating findings. The final conclusion must clearly state the **residual risk**, the basis for that determination, and what remains unverified.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain risk in a security context and distinguish it from threat, vulnerability, event, incident, and issue.
2. Analyze a risk scenario in terms of assets, threat sources, weaknesses, preconditions, and consequences for objectives.
3. Understand the role of **likelihood**, **impact**, uncertainty, and evidence quality when estimating risk levels.
4. Distinguish between **inherent risk** and **residual risk**, as well as risk appetite and risk tolerance.
5. Read or create a risk register entry with an owner, controls, evidence, treatment plan, and reassessment timeframe.
6. Connect risk assessment with continuous security assurance activities across development and operations.

## 2. Defining Risk in Security

### 2.1. Risk Is Tied to Objectives and Uncertainty

In general risk management, risk is understood as the **effect of uncertainty on objectives**. In a broader context, that effect can be viewed as positive or negative. When assessing **security risk**, however, we primarily focus on scenarios that can cause harm: loss of confidentiality, integrity, or availability, or disruption to achieving business objectives.

Two elements cannot be overlooked:

- **Objectives to protect:** learner data, privacy, assignment submission functionality, transactions, reputation, service-level commitments, operational continuity, and more.
- **Uncertainty:** it is uncertain whether the event will occur, all conditions causing the event may not yet be known, and the exact frequency or magnitude of loss if it occurs may not yet be determined.

An Internet-facing server **does not automatically** carry the same level of risk as every other server. The risk level also depends on the information processed, exposure, exploitability, active controls, and consequences if an incident occurs.

**Example:** An internal endpoint that only returns a list of public courses and an endpoint that exports all learner profiles have vastly different impact levels if accessed without authorization. The same missing authorization check bug can lead to different risk levels because **the assets and consequences differ**.

### 2.2. Common Formula and Its Limitations

In simplified assessments, risk is often summarized as:

\[
\text{Risk level} \approx f(\text{Likelihood},\text{Impact})
\]

When using an internally defined scoring scale, a reference calculation is:

\[
\text{Risk score} = \text{Likelihood score} \times \text{Impact score}
\]

However, **this is a classification support model, not a physical formula or universal law**. "Likelihood = 3" in a 5-level matrix is typically a **qualitative label**, not a 3/5 probability. Multiplying two ordinal labels does not automatically produce monetary estimates, frequencies, or statistical precision.

Where sufficient data and appropriate models exist, risk can be analyzed quantitatively using event frequency and loss magnitude distributions; where data is lacking, qualitative or semi-quantitative approaches can be used alongside explicit assumptions.

### 2.3. Risk Is a Scenario with Cause and Consequence

Compare three statements:

- **"The system has a critical CVE."** This is an indicator of a weakness or vulnerability notice; it does not fully express the risk to objectives.
- **"The database could be attacked."** This statement is vague regarding conditions, assets, attack vectors, and consequences.
- **"If the reporting export service allows an instructor to access learners outside the classes they manage, an actor with a valid account could retrieve other learners' profiles, leading to data exposure and violation of information protection commitments."** This is a **risk scenario** that can be analyzed, tested, and managed.

A risk can exist **even before an incident occurs**. Conversely, once an incident has occurred, factual evidence must be fed back into evaluating likelihood, impact, control effectiveness, and recurrence risk.

## 3. Easily Confused Concepts

| Concept | Meaning | Example in an Online Learning Platform |
|---|---|---|
| **Asset** | Something that creates value or needs protection | Learning results database, source code, admin accounts |
| **Objective** | Security or business outcome to be achieved | Only authorized instructors can view class results |
| **Threat** | Source or circumstance that could cause harm | Valid account holder abusing privileges; operational error; malware |
| **Threat event** | Action or occurrence that could lead to an impact | User modifies `classId` to call another class's API |
| **Vulnerability** | Point that can be exploited or increases the likelihood/severity of consequences | Backend only checks authentication, not class-level authorization |
| **Exposure** | Degree to which an asset or attack path is accessible | API reachable from the Internet; overly broad token scope |
| **Control** | Measure to prevent, detect, respond to, or reduce impact | Server-side authorization check, logging, alerting, and token revocation |
| **Risk** | Uncertain likelihood and consequence to objectives | Class data retrieved by an unauthorized party |
| **Incident** | Event that causes or threatens impact and requires handling under incident procedures | Cross-class access occurred and data was exported without authorization |
| **Finding/Issue** | Deviation identified through testing or operations | API test shows data from another class can be read |

**Threat is not synonymous with risk.** A known attack technique still requires asset context, impact paths, and controls to determine actual risk. **Vulnerability is not synonymous with incident:** having a vulnerability does not mean anyone has exploited it. **A finding is not by itself a risk level:** test results must be linked to likelihood and impact to determine priority.

Risk does not necessarily originate from a CVE or an intentional attacker. A misconfigured deployment, accidentally deleting a backup decryption key, or lacking on-call staff when an alert fires can all create security and operational risk.

## 4. Components of a Risk Scenario

A useful risk scenario should describe at least **the asset, affected objective, risk-causing event/condition, weakness or exposure path, and consequences**. For a risk register, add the owner, rating, controls, assumptions, and treatment plan.

### 4.1. Assets and Business Context

Do not simply list servers or databases. Understand what operations they support, what data they hold, whom they serve, and how critical they are:

- **Information:** profiles, grades, submissions, passwords/secrets, partner data.
- **Services:** login, grading, internal APIs, payments, production administration.
- **Platforms/dependencies:** cloud accounts, CI/CD, source code repositories, identity providers, vendors.
- **People/processes:** on-call operations team, change approvers, privileged personnel.
- **Obligations:** data protection, contractual terms, committed recovery times.

Asset criticality is typically determined jointly with the **business owner**, not solely based on the engineering team's perception.

### 4.2. Threats, Conditions, and Weaknesses

A threat actor can be an outsider, a compromised internal account, an authorized user abusing privileges, or a third party. For unintentional errors, the event source may be human mistake, infrastructure failure, or process breakdown.

Weaknesses make risks more likely or more severe: missing authorization, permissive cloud configurations, long-lived secrets, lack of monitoring, untested backups, and unowned access provisioning. A scenario may involve **multiple chained weaknesses**, and may not be tied to a specific "software vulnerability."

### 4.3. Consequences and Impact Paths

Do not stop at "getting hacked" or "losing data." Explain the impact on objectives:

- **Confidentiality:** exposure of learner grades, personal profiles, credentials.
- **Integrity:** grade tampering, altering exam content, tampering with release artifacts.
- **Availability:** service unavailability or prolonged recovery time.
- **Investigability/accountability:** missing logs preventing identification of affected data.
- **Business and obligations:** remediation costs, contract disruption, reputational damage, notification duties, or penalties depending on context.

A single incident can simultaneously cause multiple types of impact. Avoid **double-counting** the same loss when aggregating.

### 4.4. Risk Statement Template

You can use the structure:

> **Due to [condition/weakness] in [asset/process], [event source] may [event], leading to [consequence] and affecting [objective].**

Example:

> Due to the report export API checking only login status without verifying whether the user owns the class, an instructor with a valid account may request data exports for other classes, leading to exposure of learning results and affecting learner data protection obligations.

Templates help with traceability, but quality is judged by whether the **scenario is verifiable** and the **consequence is meaningful**, not by mechanically filling in every box.

## 5. From Risk Scenario to Likelihood and Impact

### 5.1. Likelihood: How Likely Is the Event to Occur?

Likelihood can reflect probability, frequency, or plausibility within a **specific timeframe and scope**. If evaluated qualitatively, rating criteria must be published.

Common influencing factors:

- Is the attack path reachable: Internet, VPN, internal network, or only high privilege?
- Are execution conditions easy or difficult: requires an account, user interaction, multiple coordinated steps?
- Are there signs of exploitation attempts or widespread exploitation in similar environments?
- How many assets/accounts are affected and for how long are they exposed?
- Are preventive and detective controls **verified to be operating**, or do they exist only on paper?
- Change characteristics: frequent releases, out-of-band privilege grants, uninventoried assets?

**Never mechanically use a vulnerability severity score (such as CVSS) as the probability of risk occurrence.** Severity scores and exploitation signals can support prioritization, but exposure paths and real impact in the environment must still be evaluated.

### 5.2. Impact: How Severe Are the Consequences If It Occurs?

Impact must reflect plausible consequences to objectives in the organization's context. For example:

| Impact Dimension | Questions to Ask | Useful Evidence or Data |
|---|---|---|
| Information confidentiality | What type of data is exposed? Maximum number of subjects and sensitivity? | Data classification, data flow, actual access permissions |
| Integrity | What data or actions can be altered, and can it be detected? | Permission model, audit logs, reconciliation/rollback capability |
| Availability | Which services stop, for how long, and can they recover? | Business impact analysis, RTO/RPO, restore tests |
| Financial | Response costs, direct losses, estimated downtime costs? | Operational statistics, contracts, quantitative assumptions |
| Legal/contractual | Which obligations may be affected? | Legal/Compliance input and data/jurisdictional scope |
| Reputation/customers | Which customer groups are affected, and how is trust eroded? | Impact scope, service agreements, prior incident data |

Impact analysis should avoid assuming "if one database is compromised, all records are certainly exposed." Instead, describe a **plausible scenario**, lateral movement potential, access boundaries, and assumption confidence.

### 5.3. Uncertainty: Do Not Hide Unknowns

Two risks both rated "High" can have vastly different information quality. One has complete logs, repeated testing, and an accurate asset inventory; the other relies on guesswork due to missing logs, unclear permissions, and no testing performed.

Therefore, alongside the risk rating, record:

- **Confidence:** high/medium/low per internal methodology.
- **Assumption:** critical assumptions, e.g., all APIs route through the gateway.
- **Evidence gap:** missing logs, an untested access path, or unknown total account population.
- **Decision implication:** investigation or additional testing required before a final decision.

**Lack of data does not mean low risk.** High uncertainty can be grounds to prioritize testing, temporarily restrict scope, or deploy appropriate preventive controls.

## 6. Qualitative and Quantitative Risk Assessment

### 6.1. Qualitative: Fast and Easy to Discuss, but Requires Clear Conventions

An organization can use likelihood and impact levels from 1 to 5 with system-grounded descriptions. Below is an **illustrative scale**, not a mandatory standard:

| Level | Likelihood – Illustrative Interpretation | Impact – Illustrative Interpretation |
|---|---|---|
| 1 | Occurrence conditions are very restricted with strong verified controls | Minor, localized impact, simple recovery |
| 2 | Unlikely to occur under current conditions | Limited impact on a single function or small group |
| 3 | Plausible path exists, some controls/conditions uncertain | Significant impact requiring coordinated handling |
| 4 | Multiple favorable conditions or signs of similar occurrences | Severe impact on critical data/services |
| 5 | Very high likelihood based on specific signals and conditions | Very severe, widespread, or prolonged impact |

These are simplified descriptions for discussion. For consistent use, the organization must define **timeframe, asset scope, impact thresholds, how evidence is used, and who is authorized to score**. Do not assign level 5 merely because a risk sounds scary.

An internal classification matrix might compute:

\[
S=L\times I,\qquad L,I\in\{1,2,3,4,5\}.
\]

Hypothetical example: L = 3, I = 4, so **S = 12**. If internal policy specifies 10–16 as high priority, this risk is handled in that tier. Thresholds and scores **must be defined by the enterprise**; 12 does not mean "12% probability" or "loss of 12 currency units."

Key limitation to remember: multiplying ordinal scores can obscure the difference between **low likelihood – extreme impact** and **high likelihood – moderate impact**, leading to misprioritization if relying solely on the score. For catastrophic impact, legal constraints, or safety scenarios, separate escalation rules may be required regardless of the composite score.

### 6.2. Quantitative: Useful When Data and Assumptions Are Sound

In a simple annualized loss expectancy model, learners may encounter:

\[
\text{ALE}=\text{SLE}\times\text{ARO}
\]

Where **SLE** (Single Loss Expectancy) is the loss for a hypothetical single event; **ARO** (Annualized Rate of Occurrence) is the expected number of occurrences per year; and **ALE** (Annualized Loss Expectancy) is the expected annual loss in this model.

Hypothetical example: a type of incident is estimated to cause an average loss of **200 million VND per occurrence** with an expected frequency of **0.1 times per year**. Then:

\[
\text{ALE}=200\,000\,000\times0{,}1=20\,000\,000\text{ VND/year}.
\]

The 20 million VND/year figure is a **mathematical expectation under assumptions**, not a guaranteed sufficient budget to handle incidents or a maximum loss level. An incident could still cost 200 million VND or more if multiple factors shift. Results are heavily influenced by data quality, loss distribution, correlation, and extreme tail events.

In practice, more mature quantitative analysis can model **frequency distributions and loss magnitude distributions**, using confidence intervals or scenarios to reflect uncertainty. Avoid presenting false precision down to the exact currency unit when underlying data is not sufficiently reliable.

### 6.3. When to Use Which Approach?

| Situation | Appropriate Approach |
|---|---|
| Need to screen many new risks with limited data | Qualitative with clear criteria and assumptions |
| Need to prioritize remediation across assets | Combine exploitation evidence, exposure, impact, and qualitative/semi-quantitative assessment |
| Need to compare investments, downtime costs, and financial losses | Quantitative based on scenarios and reliable data |
| Very high impact with hard-to-estimate frequency | Scenario analysis, sensitivity analysis, conservative assumptions, and escalation rules |
| Major change or new incident | Update scenario, evidence, and likelihood/impact; do not keep old scores by default |

## 7. Inherent Risk, Controls, and Residual Risk

**Inherent risk** is the risk level considered **before accounting for active risk-treatment controls** per the organization's methodology. **Residual risk** is the risk level after accounting for the effectiveness of relevant controls.

This distinction helps leadership understand **what difference controls make** and **what portion of risk still must be treated or accepted**.

~~~mermaid
flowchart LR
    A["Assets and objectives"] --> B["Risk scenario"]
    B --> C["Inherent risk"]
    C --> D["Preventive, detective, responsive, recovery controls"]
    D --> E["Effectiveness testing and evidence collection"]
    E --> F["Residual risk"]
    F --> G{"Within appetite/tolerance?"}
    G -->|"Within limits"| H["Decision and monitoring"]
    G -->|"Exceeds limits/insufficient evidence"| I["Add controls, reduce exposure, or reassess"]
    I --> D
~~~

### 7.1. Example of Risk Level Change After Controls

A company has an API to export learning results. Without accounting for controls, cross-class access might be scored **likelihood = 4**, **impact = 4**, illustrative score **16**. After implementing object-level authorization, negative tests, logging, and monitoring, the assessment team expects likelihood to drop to **2** while impact remains **4**, illustrative score **8**.

This is only an **example of interpreting an internal matrix**. Do not update "16 → 8" simply because a control is planned or new code was merged. You must confirm the control is properly deployed, tests cover relevant paths, and it operates in production. If testing is insufficient, only record **target/expected residual risk**, while **verified residual risk** cannot yet be concluded.

Controls can reduce **likelihood** (e.g., blocking unauthorized access), reduce **impact** (e.g., data segmentation/privilege limits), or improve **detection and response** to limit consequences. A single control does not necessarily reduce every impact dimension.

### 7.2. Risk States to Keep Distinct

- **Current risk:** assessed based on the current system and existing evidence.
- **Target risk:** expected risk level after planned actions.
- **Accepted risk:** risk level accepted by an authorized party with clear scope, rationale, conditions, and expiration date.
- **Emerging risk:** new or rapidly evolving risk requiring monitoring, possibly lacking sufficient evidence for confident scoring.

"Accepted risk" does not mean "reduced risk," and "scored risk" does not mean control effectiveness has been verified.

## 8. Risk Appetite, Risk Tolerance, and Action Thresholds

**Risk appetite** expresses the level and types of risk an organization is willing to pursue or retain to achieve its objectives, determined by appropriate governance leadership. **Risk tolerance** typically describes the specific acceptable variation or limits around an objective or defined threshold.

Illustrative examples:

- **Appetite:** virtually zero tolerance for exposing learners' personal information due to misconfigured access permissions.
- **Specific tolerance:** significant authorization policy violation incidents must be isolated and escalated to the appropriate level within internally defined deadlines; remediation timelines are set by risk level.
- **Escalation rule:** a production system with an unverified administrative access path must not be classified as "low risk" simply because no attack has been recorded.

Risk appetite must align with legal, contractual, and safety requirements (if applicable), response capacity, and business objectives. **Authority to accept risk must be explicitly delegated.** Security/CISO teams can analyze and recommend, but do not automatically replace the risk owner or accountable business leadership. Internal risk acceptance also **does not automatically waive mandatory compliance obligations**.

## 9. Four Common Risk Treatment Options

When residual risk exceeds thresholds or is not well understood, the organization can select an appropriate treatment:

| Option | Meaning | Example | What Must Be Clarified |
|---|---|---|---|
| **Mitigate/Reduce** | Implement or improve controls to reduce likelihood/impact | Fix authorization, MFA, narrow token scopes, backups and restore tests | Control owner, deadline, retest, residual risk level |
| **Avoid** | Do not perform or discontinue the risk-generating activity | Do not launch sensitive data export until authorization exists | Impact on business objectives and decision authority |
| **Transfer/Share** | Allocate part of financial consequences/responsibility via contract or insurance | Vendor incident response support contract, cyber insurance | Cannot transfer full accountability and consequences; governed by applicable contracts |
| **Accept/Retain** | Retain risk via an authorized decision | Temporarily accept a low finding with compensating controls and timeframe | Risk owner, rationale, scope, reassessment date, and related obligations |

An organization may **combine** treatments. For example, temporarily limit service scope (partial avoid), implement additional controls (mitigate), and accept remaining risk for a defined period. "Transfer" does not eliminate the possibility of data exposure or reputational damage, so monitoring must not stop.

## 10. Who Owns the Risk and Who Is Accountable for Controls?

Responsibilities should be assigned before creating treatment plans:

| Role | Risk-Related Responsibilities |
|---|---|
| **Business/asset owner** | Provides asset value, objectives, and consequences if the scenario occurs |
| **Risk owner** | Accountable for tracking and selecting treatment/acceptance options within delegated authority |
| **Control owner** | Designs, implements, operates, and provides evidence on controls |
| **Engineering/Platform/Ops** | Builds and operates technical controls in systems, remediates deviations |
| **CISO/Security/GRC** | Defines methodology, advises, assesses, challenges assumptions, and reports risks |
| **Assessor/Internal audit** | Evaluates evidence and draws conclusions with appropriate scope and independence |
| **Leadership/governance** | Defines acceptable risk levels and decides issues exceeding owner authority |

One person may hold multiple roles in a small organization, but conflicts of interest must be managed—especially when **the person implementing a control also self-certifies it as fully effective**. The degree of independence and assessment limitations must be reported honestly.

## 11. Risk Register: A Verifiable Risk Tracking Record

A **risk register** is where risk scenarios and treatment decisions are consistently recorded. It must contain enough information for others to understand and reassess, not just be a color-coded list.

Recommended fields:

1. **Risk ID, title, and scenario description**.
2. **Objective/asset/process/scope**, discovery source, date recorded.
3. **Threat, weakness/exposure path, and consequences**.
4. **Risk owner**, control owner, coordinating stakeholders.
5. **Assessment methodology and results** for likelihood, impact, inherent/current/residual risk, confidence, and assumptions.
6. **Active controls**, evidence sources, and test results.
7. **Treatment plan**, actions, assignees, due dates, status, retest results.
8. **Acceptance or escalation decision**, approver, constraints, and expiration date.
9. **Triggers and review cycle**, links to incidents, changes, or audit findings.

### 11.1. Example Risk Register Entry

Suppose a Java development team operates an API providing class information. The record below uses an **illustrative internal scale**; it is not evidence that an actual system carries these exact risk numbers.

~~~yaml
risk_id: RISK-LEARNER-ACCESS-001
title: "Unauthorized cross-class access to learner data"
scope:
  service: "Learning Platform API"
  environment: "production"
  assets: ["learner-records", "class-management-api"]
objective: "Only authorized users access class records"
scenario:
  event: "Instructor modifies classId in request to access another class"
  weakness: "Backend may lack object-level authorization checks"
  impact: "Exposure of learning data and impact on data protection obligations"
inherent_risk_example:
  likelihood: 4
  impact: 4
  score: 16
existing_controls:
  - "SSO/MFA for interactive accounts"
  - "Authentication gateway"
evidence_gaps:
  - "Insufficient negative authorization tests"
  - "Actual class-level permissions in production not yet reconciled"
current_assessment: "Insufficient evidence to confirm residual risk"
treatment: "Mitigate"
actions:
  - "Add server-side object authorization and negative tests"
  - "Verify access audit logs and anomaly alerts"
owner: "Learning Platform Risk Owner"
control_owner: "Backend API Team"
assessor: "Security Assurance"
approval: "Per organizational risk approval mechanism"
reassessment_trigger: "Release changing authorization or class-level permissions"
~~~

### 11.2. How Does a Risk Register Differ from a Vulnerability List?

A scanner list may output hundreds of CVEs, whereas a risk register focuses on **scenarios meaningful to objectives**, grouping related findings where appropriate and clarifying treatment decisions.

For example, the same library vulnerability might appear across multiple services. If one service handles only non-sensitive data on an isolated network while another is public-facing and holds admin tokens, prioritization may differ. Conversely, a cross-tenant data access risk may stem from **flawed authorization design** with no public CVE at all.

## 12. From Risk to Security Requirements and Controls

A useful risk assessment must produce verifiable actions. A numeric score does not reduce risk on its own. Build a traceability chain:

~~~mermaid
flowchart TD
    A["Business objective and assets"] --> B["Risk scenario"]
    B --> C["Likelihood, impact, uncertainty"]
    C --> D["Treatment selection and risk owner"]
    D --> E["Verifiable security requirement"]
    E --> F["Control owner and implementation"]
    F --> G["Tests, telemetry, audit evidence"]
    G --> H{"Control meets criteria?"}
    H -->|"Yes, sufficient evidence"| I["Assess residual risk and report"]
    H -->|"No or missing evidence"| J["Finding, plan, and retest"]
    J --> F
    I --> K["Monitor changes and reassess"]
    K --> B
~~~

For example, the risk "instructor reads data outside assigned classes" produces the requirement:

> Every request to read/export learner data must be authenticated and **authorized server-side for the exact class, learner, and action**; unauthorized access must be denied and logged for investigation per data policy.

Corresponding controls and verification:

| Component | Implementation Example | Verification Evidence |
|---|---|---|
| **Preventive control** | Check role and object-level permissions directly at API/service | Unit/integration tests, code review, access denial test results |
| **Detective control** | Log sensitive accesses and alert on anomalous export behavior | Inspected sample logs, rule tests, alerts/tickets |
| **Responsive control** | Revoke sessions/tokens and isolate endpoint on suspected data exposure | Runbook, drill results, incident records |
| **Recovery/corrective control** | Fix authorization logic, inspect related systems, retest | Change record, test results on deployed build/release |
| **Governance control** | Define ownership, release gates, remediation SLAs, and exceptions | Policy, approvals, control register, risk decisions |

Not all controls reduce the same factor. Proper authorization reduces the likelihood of a successful unauthorized access event; audit logs and rapid response primarily aid **detection, investigation, and impact containment**, without erasing an incident that already happened.

## 13. End-to-End Example: Risk in a Learning Platform Export API

Assume the learning platform exposes an endpoint:

~~~http
GET /api/classes/42/learners/export
Authorization: Bearer <access-token>
~~~

An instructor is authorized to manage only class 42. The legacy API validates the token but fails to check whether the request pertains to an authorized class. A user changes the class number to 43 to attempt retrieving the file.

**Step 1 — Describe the risk:** a user with a valid account can access out-of-scope learning results, leading to personal data exposure and violating data subjects' expectations.

**Step 2 — Context:** the endpoint is reachable from the Internet by authenticated users; exported data is a set of learning records; multiple classes may be affected. Actual record counts and data types must be determined before asserting impact.

**Step 3 — Assess current state:** SSO identifies *who* logged in, but does not prove *authorization to access a specific dataset*. Without negative tests and relevant access logs, evidence for critical controls is missing.

**Step 4 — Treatment:** add service-layer authorization checks based on identity, action, and object; add tests for instructors from other classes, revoked instructors, expired sessions, archived classes, and alternative export paths.

**Step 5 — Verification:** test valid and invalid access in a controlled environment; reconcile production configuration; verify logs capture identity, timestamp, and object without recording tokens or full sensitive payloads.

**Step 6 — Conclusion:** lower the risk rating only when sufficient evidence confirms the control is deployed and operating. If another export path remains untested, state the limitation and continue assessment rather than reporting "fully secured."

### 13.1. Example Security Test Cases

| ID | Caller | Action | Expected Result |
|---|---|---|---|
| AUTH-01 | Instructor of class 42 | Export learners of class 42 | Allowed per permissions and logged appropriately |
| AUTH-02 | Instructor of class 42 | Export learners of class 43 | Denied, no class 43 data returned |
| AUTH-03 | Instructor with revoked permissions | Export learners of class 42 | Denied per current permission state |
| AUTH-04 | Unauthenticated user | Export any class data | Denied per authentication policy |
| AUTH-05 | Admin account with approved privileges | Export within granted scope | Allowed with proper audit, not open to all classes by default |

These test cases are only **part** of verification. Permissions must also be checked on related API routes, caches, batch jobs, object storage, and file download URL mechanisms if they fall within the risk scope.

### 13.2. Operational Data Changes Risk Assessments

Suppose after patching authorization, the SOC detects many denied requests from the same identity. This could indicate cross-class access probing, affecting the assessment of **threat activity** and detection capability. However, a spike in 403s could also result from a client bug or legitimate testing. Investigate the root cause before concluding an attack occurred.

A week later, a new mobile app uses an alternative export route bypassing the authorization middleware. This is a **reassessment trigger**: scope has changed, and prior assurance conclusions may no longer cover the new access path.

## 14. Risk in Security Assurance: How Does Evidence Change Conclusions?

Risk assessment is a **methodological judgment with assumptions**, not an absolute objective assertion. Security assurance asks an additional question: **What evidence is sufficient to trust that controls are reducing risk as intended?**

### 14.1. Three Layers of Control Verification

1. **Design effectiveness:** Does the control design address the exact risk scenario? For example, does a gateway role check prevent cross-class access, or is backend object-level checking required?
2. **Implementation effectiveness:** Does the control exist and apply properly across production, all accounts, and all in-scope access paths?
3. **Operating effectiveness:** Does the control operate consistently over the assessment period, including across changes, exceptions, and real-world use cases?

A configuration snapshot only proves state at a single point in time. For claims of operating effectiveness, combine **change history, tests, logs, transaction samples, response evidence, and retest results** as appropriate.

### 14.2. Evidence Quality

Evidence should be evaluated on:

- **Relevance:** which exact risk/control/claim does it substantiate?
- **Scope:** does it cover the relevant assets, data flows, accounts, and environments?
- **Freshness/period:** what point in time or period does the data reflect; have any changes invalidated it?
- **Provenance/integrity:** who/what generated the evidence, timestamps, versions, and could it be tampered with?
- **Completeness/representativeness:** is the data complete or based on an appropriate sampling method?
- **Repeatability:** can another assessor trace the source or repeat the test?

**Example:** "No unauthorized access detected" is insufficient to infer low risk if the system fails to log one export route. The accurate assessment is **insufficient evidence to conclude** on part of the scenario.

### 14.3. Claim–Argument–Evidence for a Risk

**Claim:** "Within the defined scope of production export APIs, users cannot export learner data outside their granted class permissions per test criteria."

**Argument:** Export routes enforce the same object-level authorization check; tests cover valid, invalid, and permission-change cases; runtime is configured per the tested release; audit logs support anomaly detection.

**Evidence:** In-scope endpoint inventory, approved code/policies, build-linked integration/negative test results, environment configs, logs, and exception review results.

**Limitations:** Excludes a third-party reporting vendor or explicitly noted scenarios. If evidence is insufficient, the claim must be narrowed or remain unconfirmed.

## 15. Risk Continuously Evolves Across the System Lifecycle

A single risk score at design time is necessary but insufficient. Afterward come new features, new data, permission changes, new dependencies, incidents, and new vulnerabilities.

| Phase | Inputs for Risk Identification | Corresponding Assurance Activities |
|---|---|---|
| Design | Architecture, data flows, assets, and threat model | Define risk scenarios, requirements, and control criteria |
| Development | Code changes, libraries, authentication flows | Security review, SAST/dependency checks, authorization tests |
| Build/release | IaC configs, secrets, artifacts, pipelines | Policy checks, release evidence, deployment verification |
| Operations | Logs, user behavior, accounts, vulnerabilities, incidents | Monitoring, access reviews, vulnerability management |
| Recovery/incidents | Real impact data, root causes, response effectiveness | Incident review, restore tests, risk/control updates |
| Audit/improvement | Findings, exceptions, unproven objectives | CAPA, retests, updating residual risk and risk register |

### 15.1. Triggers Requiring Risk Reassessment

- Adding a production environment, sensitive data type, tenant, or new vendor.
- Changing identity providers, gateways, network policies, IAM roles, or data-sharing mechanisms.
- A new vulnerability or exploit technique affecting an in-scope component.
- Discovering a control is not working, logs are missing, or a backup restore failed.
- An incident or near miss occurs; real-world data contradicts prior assumptions.
- Changes in business objectives, policies, contracts, compliance obligations, or risk appetite.
- A time-bound exception reaches its review date or a finding is not remediated on time.

Reassessment does not necessarily mean starting from zero; focus on updating **what changed**, verifying relevant controls, and adjusting conclusions based on new evidence.

## 16. Common Misconceptions About Risk

**"Having a critical vulnerability automatically means the highest risk."** Not automatically. Evaluate exposure paths, exploitation conditions, assets, consequences, and existing controls; a lower-severity flaw that is easy to exploit on a critical asset may warrant higher priority.

**"Risk is an incident that already happened."** No. Risk concerns uncertainty toward objectives, so it must be managed before an incident occurs. Incidents provide new evidence to update assessments.

**"No incidents means low risk."** The system may simply not have been targeted yet or events may go undetected. Verify telemetry coverage and detection capability.

**"A score of 20/25 means 80% probability."** No. In a qualitative matrix, 20 is a scoring convention, not a measured probability.

**"Buying a tool reduces risk."** Only when the tool/control is properly configured, covers the risk path, and operates effectively is there a basis to conclude risk has decreased.

**"Accepting risk means nothing else needs to be done."** Acceptance requires authority, rationale, scope, conditions, and a reassessment schedule; mandatory obligations still apply.

**"All risks must be completely eliminated."** Many business activities retain residual risk. The goal is to manage risk within limits decided under proper authority and prove controls are effective enough—not to claim zero risk.

**"The risk owner is also the person who fixes every technical bug."** The risk owner is accountable for the treatment decision, while control owners and implementation teams execute specific measures; roles must be clearly assigned.

## 17. Self-Assessment Exercises

### Scenario A – Identifying a Risk Scenario

An online learning platform uses object storage for assignment submissions. An operations team discovers a bucket grants overly broad read permissions to a group of service accounts. There are no signs of unauthorized data downloads yet.

Answer:

1. What are the assets and security objectives here?
2. What is the **weakness**, what is the **risk scenario**, and what would be a **confirmed incident**?
3. What additional factors are needed to assess likelihood and impact?
4. Which controls reduce unauthorized access likelihood, and which aid detection and investigation?
5. What evidence is required to conclude permissions have been effectively narrowed?
6. Who is the risk owner, control owner, and assessor under your assumed structure?

**Guidance:** Overly broad read permissions are a weakness/exposure-increasing condition; the risk is that a service account could be abused or compromised to access out-of-scope submissions, leading to data exposure. No signs of downloads does not prove no incident occurred. Verify permissions, access history, data scope, log completeness, policy changes, and retest. The risk owner decides the treatment; the storage/IAM team operates controls; the assessor verifies evidence.

### Scenario B – Misinterpreting Risk Scores

Two scenarios are scored under an internal matrix:

| Scenario | Likelihood (1–5) | Impact (1–5) | Score |
|---|---:|---:|---:|
| A. Public API could expose a small amount of data | 4 | 2 | 8 |
| B. Loss of all decryption keys for essential backups | 2 | 5 | 10 |

A manager concludes: "B scores 10, so it must definitely be fixed before A, no further review needed."

Analyze why this conclusion is incomplete: do both impact types share the same criteria, what evidence backs levels 2 and 4, are there recovery constraints or special obligations, what is the risk appetite, and what is the cost/effectiveness of mitigation options?

**Guidance:** Scores aid screening, but final prioritization must consider uncertainty, exposure, severe consequences, obligations, and feasibility. Both may need parallel prioritization via different measures. Do not extrapolate the difference between 10 and 8 into probability or loss ratios.

### Scenario C – Writing a Mini Risk Register Entry

A Java application has a password reset feature. The organization has not tested whether reset tokens can be reused or remain valid too long.

Write a record including: **risk statement; assets/objectives; threat event; assumptions; likelihood/impact (if grounded); existing controls; evidence gaps; treatment; risk owner; control owner; tests; deadline and reassessment triggers.**

**Hint:** The risk could be an attacker holding a reset token using it beyond its intended lifetime or scope to take over an account. Tests must verify TTL, one-time use, invalidation upon password change, and token handling on retries; evidence requires test results on the deployed version, configuration, and appropriate logs. Do not conclude low residual risk before testing is performed.

## 18. Key Takeaways

- **Risk is the effect of uncertainty on objectives**; in security, the focus is on scenarios that could cause loss to data, services, and operations.
- **Risk differs from threat, vulnerability, finding, and incident**: risk always requires context around assets, conditions, likelihood, and consequences.
- **Likelihood and impact** help assess severity, but scoring matrices are only tools; assumptions and evidence confidence must be stated.
- **Inherent risk** describes risk before accounting for controls, while **residual risk** is risk after accounting for control effectiveness; an implementation plan is not evidence of risk reduction.
- Risks must have an **owner, treatment plan, verification criteria, evidence, and reassessment triggers**.
- In security assurance, risk decisions must link together as **risk → requirement → control → test → evidence → residual risk → continuous decision and improvement**.
