# Hands-on Project: Building a Risk Register for a SaaS Platform

**Building a risk register** is not just creating a table listing "High / Medium / Low". A risk register supports **security assurance** when every risk links to assets, threat scenarios, security objectives, evidence, existing controls, accountable owners, treatment plans, deadlines, and effectiveness verification tests. Most importantly, **do not equate human-estimated risk scores with proof that a system is secure**.

In this project under the **Hands-on Project** chapter of the **SECURITY_SECURITY_ASSURANCE** module, you will act as the Security Assurance team building a risk register for a fictional SaaS platform. You will practice across the full chain: **risk analysis → mapping requirements and security controls → testing and evidence collection → treatment decisions → remediation and audit → continuous reassessment**. All data, asset names, and scenarios are **simulated**; there is no real system or requirement to perform attack testing on public services.

By the end of the project, you need to produce a risk register that an independent reviewer can use to understand **why a risk exists, what it affects, how confident the conclusion is, who has authority to address it, and what evidence is required before closure**.

## 1. Project Objectives and Completion Criteria

After this project, you will be able to:

1. Define the **scope, assumptions, and assets** to include in the risk register.
2. Write a **risk scenario** clearly specifying the cause, threat path, asset, consequences, and security objective.
3. Distinguish between risk, threat, vulnerability, security finding, and evidence gap.
4. Assess **likelihood** and **impact** using a published scale and justify the scores.
5. Distinguish **inherent risk**, **current risk**, and **projected residual/target risk**.
6. Map security controls and verify existing effectiveness evidence.
7. Design **risk treatment**: mitigate, avoid, transfer/share within boundaries, accept under authority, or investigate.
8. Assign risk owner, action owner, control owner, reviewer, and approver.
9. List actions, dependencies, deadlines, control tests, and required evidence.
10. Produce an executive summary with accurate numbers, transparency on gaps, data age, and untreated risks.
11. Define event triggers for reassessment when the environment or threats change.
12. Preserve an audit trail and rationale enabling others to challenge risk ratings.

**Completion criteria:** the deliverable is not just a table of "risk ID, title, score". Every material scenario must have a **risk statement, scope, rationale, current controls, evidence, treatment, owner, target outcome, and verification**. If data is missing, record **INCONCLUSIVE/NEEDS_EVIDENCE**; do not fabricate a PASS conclusion.

## 2. Deliverables

You may create these deliverables in a learning repository or standalone document set; these are **outputs of the hands-on exercise**, not a requirement to modify other files in the module.

| Deliverable | Required content | What does a reviewer look for? |
|---|---|---|
| **A. Scope & asset inventory** | Assets, data, environments, owner, criticality, trust boundaries. | Have all objects requiring governance been fully identified? |
| **B. Risk methodology** | Scenario definition, likelihood/impact scales, priority tiers, confidence, review cadence. | Can two people use the same rules to evaluate consistently? |
| **C. Risk register** | At least 8 risk scenarios with ID, current assessment, evidence, and ownership. | Can each risk be traced back to controls and assets? |
| **D. Risk treatment plan** | Actions, conditions, deadlines, dependencies, mitigation, decisions requiring approval. | Is the plan feasible, measurable, and under proper authority? |
| **E. Evidence index** | Evidence ID, source, scope, timestamp, collector, completeness, and limitations. | Can every key claim be verified? |
| **F. Executive summary** | Risk distribution, coverage, key risks, unresolved unknowns, and decisions needed. | Does it enable management action without hiding gaps? |
| **G. Review & validation log** | Source checks, challenges, version changes, reviewers, and retest plans. | Is it auditable, updatable, and protected against misreporting? |

**Suggested scale:** 8–12 risks, 10–15 assets, at least 3 control groups, 2 types of evidence gaps, and 1 scenario requiring a risk acceptance/exception decision. These numbers are only a learning scope, **not an industry standard**. The goal is analytical quality, not row count.

## 3. Lab Context: Minh Hai SaaS Platform (Fictional)

**Minh Hai SaaS** operates an order and invoice management system for enterprise customers. Customers are isolated by **tenant ID**. The system processes contact information, invoices, and transaction data; internal security requirements emphasize **accurate tenant authorization, auditability, data protection, least privilege, and recoverability**.

### 3.1. Minimal Architecture

~~~mermaid
flowchart TD
    U["Tenant users"] --> GW["API Gateway / WAF"]
    GW --> API["A-01 Order API"]
    API --> DB["A-02 Transaction DB"]
    API --> OBJ["A-03 Invoice Bucket"]
    API --> Q["A-11 Async Worker / Queue"]
    IDP["A-10 Identity Provider"] --> API
    IAM["A-04 Cloud IAM"] --> API
    CI["A-05 Build / Deployment"] --> API
    CI --> Q
    API --> LOG["A-06 Audit Pipeline / SIEM"]
    DB --> LOG
    OBJ --> LOG
    DB --> BAK["A-07 Backup Repository"]
    KEY["A-08 KMS / Key Management"] --> DB
    KEY --> BAK
    V["A-09 External Notification SaaS"] --> API
    IAC["A-12 IaC / Policy Repository"] --> IAM
    IAC --> CI
~~~

**Key trust boundaries:** Internet → gateway → application; application identity → cloud resources; SaaS → vendor; production → audit pipeline; production data → backup/key system; CI/CD → production deployment; tenant A ↔ tenant B across the shared API.

### 3.2. Initial Asset Inventory

| Asset ID | Asset / function | Data or privileges | Example criticality | Initial owner |
|---|---|---|---|---|
| **A-01** | Public Order API | Tenant records and authorization logic | Very High | Order Service Owner |
| **A-02** | Transaction PostgreSQL | Transactions and reconciliation | Very High | Data Platform Owner |
| **A-03** | Invoice Object Storage | Customer invoices | Very High | Billing Service Owner |
| **A-04** | Cloud IAM | Service permissions, admin, trust policy | Very High | Cloud IAM Owner |
| **A-05** | CI/CD and secrets access | Build artifacts, deployment rights | High | Developer Platform Owner |
| **A-06** | SIEM/Log Pipeline | Audit events and investigation | High | Security Monitoring Owner |
| **A-07** | Backup Repository | Recovery data, copies | Very High | Backup/DR Owner |
| **A-08** | KMS | Encryption keys, decrypt capability | Very High | Key Management Owner |
| **A-09** | Vendor Notification SaaS | Email/notification data | Medium | Vendor Manager |
| **A-10** | Identity Provider | User/admin identity & MFA | Very High | Identity Owner |
| **A-11** | Async Worker / Queue | Event processing, invoice exports | High | Order Service Owner |
| **A-12** | IaC / Policy Repository | Desired cloud state, review gates | High | Platform Engineering Owner |

These criticality levels are **assumptions used in this exercise**. In a real system, they must be cross-checked against Business Impact Analysis (BIA), data classification, service criticality, dependencies, and owners. An asset may have multiple owners across technical/business responsibilities; the risk owner must still be identified for the **risk scenario**, not just by copying an admin name.

### 3.3. Data Baseline and Assumptions

- All simulated evidence is collected or created on **November 28, 2026 (UTC)** unless explicitly noted otherwise.
- The asset set above represents the **lab scope** and does not prove it covers the entire real system.
- No evidence of successful compromise is provided; a finding may indicate an improper access path, but **does not by itself prove data was exfiltrated**.
- Remediation deadlines below are determined by the **exercise's fictional policy**; learners must not extrapolate them as universal SLAs for all organizations.
- Personal data, passwords, access tokens, private keys, or sensitive logs must not be included in submissions; use resource IDs and simulated evidence references.

## 4. Input Data: Observations and Evidence Cards

You receive the following set of observations. Distinguish between **what has been observed, what has been verified, and what remains an assumption**.

| Evidence ID | Simulated observation | Evidence status | Scope/limitations |
|---|---|---|---|
| **E-01** | Authorization negative test shows 2 of 6 tested API endpoints allow retrieving invoices from another tenant. | **CONFIRMED FAILURE** on tested paths. | Not all endpoints/versions tested; no evidence an attacker has exploited it. |
| **E-02** | Anonymous GET test succeeds against an invoice object in bucket A-03; configuration allows public read. | **CONFIRMED FAILURE** for the object and policy in scope. | Needs object/bucket inventory, access logs, and data impact assessment. |
| **E-03** | Effective IAM policy for A-11's service account has wildcard write across multiple production buckets beyond business need. | **CONFIRMED GAP** against least privilege. | Needs mapping of role inheritance, business downstream, and external principals. |
| **E-04** | CI/CD deploy token is long-lived, scoped for production deployment writes, and rotation history is missing one cycle. | **CONFIRMED PROCESS/CONFIG GAP** against fictional baseline. | No evidence the token was leaked or abused. |
| **E-05** | Synthetic database audit event exists at source A-02 but does not appear in SIEM A-06 within the test window. | **CONFIRMED END-TO-END LOGGING GAP** for the tested path. | Needs inspection of pipeline, permissions, retries, and other sources. |
| **E-06** | Backup jobs for A-07 report success; no restore rehearsal evidence within ~90 days, while KMS key A-08 rotation is planned. | **EVIDENCE GAP** regarding recoverability after rotation. | Cannot infer "backups are broken"; restore/decrypt test needed before key deletion. |
| **E-07** | Vendor A-09 publishes 30-day admin log retention; internal project standard requires 90 days for relevant use cases. | **POLICY DEVIATION TO REVIEW**. | Must identify data/flows and applicability of specific contracts/laws. |
| **E-08** | SCA reports a dependency with a critical advisory in the image used by A-01, but reachability and exploit conditions are unverified. | **POTENTIAL VULNERABILITY**; needs triage. | May be affected, but actual exploitability is inconclusive. |
| **E-09** | Cloud organization inventory shows 12 lab assets; collector checked 11, while A-09 lacks vendor config/tenant evidence. | **COVERAGE GAP**. | Do not assume A-09 is PASS or FAIL for all security controls. |
| **E-10** | Last week's IAM change has approval for A-11, but did not authorize wildcard write. | **AUTHORIZATION MISMATCH** with E-03. | Verify approval record and scope; check emergency/exception if any. |
| **E-11** | Risk owner registry has no assigned owner for the risk scenario involving A-07/A-08. | **OWNERSHIP GAP**. | Do not default to assuming the KMS administrator has authority to accept all risks. |
| **E-12** | CI/CD has a recent release with passing tests in staging; production IAM/queue differ from staging. | **LIMITED TEST EVIDENCE**. | Do not infer PASS for production without checking the environment delta. |

### 4.1. Input Exercise: Classify Observations

Tag each evidence card as belonging to one or more categories: **control failure**, **vulnerability observation**, **evidence gap**, **authorization gap**, **ownership gap**, and **uncertain threat scenario**. Explain why **E-06 is insufficient to prove restore is impossible**, and why **E-01 is sufficient to establish a finding on the two tested endpoints but insufficient to prove all API endpoints are flawed**.

### 4.2. Quality Evidence Is More Than File Existence

Each card in the lab is a summary. In real-world application, you need raw source, test method, timestamp, collector, scope, tool version, account/region, permissions, verdict, and limitations. For example, E-05 requires tracing **synthetic event source → collector → queue/parser → SIEM**, not just a SIEM screenshot showing no data.

## 5. Preparing Scope and Risk Assessment Method

Before assessing risks, create a versioned **risk methodology note** approved by a reviewer. This lab uses an illustrative 5×5 model. Keep the methodology documented and do not change it mid-way to produce nicer numbers.

### 5.1. Defining the Unit of Observation

A **risk record** represents **a single risk scenario with a specific causal path and adverse outcome**, not a scan alert. One vulnerability may contribute to multiple risk scenarios; conversely, one risk scenario may involve multiple findings/controls.

**Sentence template:**

> Because **[threat actor / accidental event]** can exploit **[vulnerability / control gap]** on **[asset / trust boundary]**, leading to **[undesired event]** and causing **[business/security impact]** to **[scope / data / service]**.

Example: "Because the API lacks tenant ownership checks on certain read requests, an account belonging to tenant A can access tenant B's invoices, leading to customer data disclosure and violating the tenant isolation objective across the affected API paths."

Do not write "Risk: API bug" without a threat path and impact.

### 5.2. Likelihood 1–5 for the Lesson

| Level | Label | Illustrative basis |
|---|---|---|
| **1** | Rare under current conditions | Exploit path is hard to reach, requires multiple independent conditions, or strong verified defenses exist. |
| **2** | Unlikely | Limited feasible path exists, exploit conditions are unfavorable, or controls substantially reduce likelihood. |
| **3** | Possible | Plausible scenario, preconditions exist, clear gaps remain in exposure or controls. |
| **4** | Likely | Exposure and attack path are relatively favorable, control gap is observed, and an attacker can execute it. |
| **5** | Very likely / ongoing based on evidence | Repeatable exploit path or ongoing unauthorized activity is verified. |

This is a **structured qualitative rating scale**, not a 20%–100% probability frequency. **A successfully tested vulnerability does not automatically prove an attack is underway**: reachability, attacker prerequisites, frequency, and threat context must still be analyzed to select likelihood.

### 5.3. Impact 1–5 for the Lesson

| Level | Label | Illustrative basis |
|---|---|---|
| **1** | Very Low | Localized impact with no significant effect on security or operations. |
| **2** | Low | Minor disruption, limited data, easily recoverable. |
| **3** | Medium | Scoped impact on service or data; requires coordinated remediation. |
| **4** | Major | Disclosure or corruption of sensitive data, significant disruption, complex investigation/recovery. |
| **5** | Critical | Widespread data leakage, loss of critical recoverability, or severe business/legal impact in context. |

When scoring, record the rationale from **BIA, data classification, customer impact, CIA (confidentiality–integrity–availability)**, and obligations. If data on assets or the number of affected customers is missing, mark **low confidence**; do not fabricate damages.

### 5.4. Formula and Illustrative Tiers

~~~text
Risk score = Likelihood (1..5) × Impact (1..5)

1..4    = LOW
5..9    = MEDIUM
10..15  = HIGH
16..25  = CRITICAL
~~~

Matrix for quick visualization:

| Likelihood \ Impact | 1 | 2 | 3 | 4 | 5 |
|---|---:|---:|---:|---:|---:|
| **1** | 1 Low | 2 Low | 3 Low | 4 Low | 5 Medium |
| **2** | 2 Low | 4 Low | 6 Medium | 8 Medium | 10 High |
| **3** | 3 Low | 6 Medium | 9 Medium | 12 High | 15 High |
| **4** | 4 Low | 8 Medium | 12 High | 16 Critical | 20 Critical |
| **5** | 5 Medium | 10 High | 15 High | 20 Critical | 25 Critical |

**Methodological warning:** the product of two ordinal scales does not produce a probability or expected monetary loss. Two scenarios with the same score of 12 can differ substantially in exposure, timing, uncertainty, regulatory impact, and blast radius. Use the score to **prioritize discussion**, not to replace expert judgment and mandatory requirements. Low/Medium/High/Critical thresholds are **fictional for this lab** and should not be applied mechanically outside the project.

### 5.5. Assessment Rules When Evidence Is Insufficient

Keep **assessment_status** and **confidence** separate:

- **CONFIRMED:** reliable evidence exists for the foundational facts (scope/control gap).
- **PROVISIONAL:** risk estimate relies on assumptions that require verification.
- **INCONCLUSIVE:** missing data needed to conclude on a specific control or scenario.
- **NOT_APPLICABLE:** substantiated basis that the criterion is out of scope; not to be used as a substitute for "unmeasurable".

A risk score may serve as a **provisional estimate** to prioritize evidence collection; **assumptions and confidence** must be documented and never treated as test results.

## 6. Three Risk Layers: Inherent, Current, and Projected Residual

A common mistake when building a risk register is subtracting the effect of **unimplemented** measures immediately and reporting "residual risk = Low".

| Assessment axis | Meaning in the lab | What must it be based on? |
|---|---|---|
| **Inherent risk** | Risk of the scenario before considering mitigating controls defined in the methodology. | Asset/threat/impact, assumptions, and consistent methodology. |
| **Current risk** | Risk remaining **with existing controls reviewed and verified at the time of assessment**. | Effective controls, test evidence, known gaps, exposures. |
| **Projected residual / target risk** | Expected level **if** treatment is implemented and operates effectively. | Assumptions on treatment effectiveness, plan, and retest approach; not yet an actual result. |
| **Verified residual risk** | Reassessment **after** implementation with evidence, under current exposure. | Retest, runtime evidence, risk owner review, and limitations. |

**No low score is automatically "approved"**: risk is accepted according to organizational authority and thresholds. In particular, contractual/legal obligations may still need to be met even when the score is low.

### 6.1. Quantitative Example for One Scenario

Suppose an authorization flaw currently lets an endpoint retrieve another tenant's data with likelihood 4, impact 5 → **20 Critical**. Engineering proposes fixing authorization and adding security tests, projecting likelihood down to 2 while impact remains 5 → **10 High**.

- **Current = 20** is the assessment at the time the flaw and exposure exist.
- **Projected = 10** is a future assumption per the plan, **not the current state**.
- After deployment, you must retest the full scope, check bypass paths and impact, and only then establish **verified residual**. It may still remain High if other paths exist or data exposure continues.
- If there is evidence of an active attack, the scenario may require **incident handling**, not waiting for the next risk committee meeting.

## 7. End-to-End Project Workflow

~~~mermaid
flowchart TD
    S["1. Scope + asset population"] --> O["2. Evidence cards / observations"]
    O --> Q["3. Risk scenarios + control mapping"]
    Q --> A["4. Likelihood/impact + uncertainty"]
    A --> C["5. Existing control effectiveness"]
    C --> R["6. Current risk register"]
    R --> T["7. Risk treatment + ownership"]
    T --> P["8. Approval & action plan"]
    P --> V["9. Verification / retest gates"]
    V --> G["10. Reporting, triggers, review history"]
    G -->|changes in asset, threat, evidence, control| Q
~~~

### 7.1. A Suggested Practice Schedule

| Session | Focus | Output |
|---|---|---|
| **Session 1** | Scope, inventory, data classification, requirement mapping. | Asset inventory and risk methodology v1. |
| **Session 2** | Risk discovery, scenario writing, analyzing E-01 through E-12. | Draft register with evidence IDs. |
| **Session 3** | Likelihood/impact assessment, control checks, prioritization. | Current risk assessment with rationale. |
| **Session 4** | Treatment plan, owners, dependencies, acceptance/verification. | Action plan and decision log. |
| **Session 5** | Peer review, data fault-injection, reporting, demo. | Final package with limitations and sign-off. |

Durations are suggestions for training and can be shortened based on learner skill.

## 8. Step 1 — Create Asset Register and Lock Population

Initialize the asset table from Section 3; add the following fields:

~~~text
asset_id
service_or_business_process
environment
account_or_tenant
owner
data_classification
criticality
inbound_outbound_dependencies
control_population_ids
source_inventory_ref
last_verified_at_utc
completeness_status
~~~

### 8.1. Actions to Perform

1. Assign scope: production, services handling customer data, and recovery dependencies.
2. Verify that all 12 IDs in the table are included in the lab population.
3. Cross-check E-09: the collector only has evidence for **11/12 assets** from one source. That **does not prove** all controls on those 11 assets PASS.
4. Mark A-09 as **EVIDENCE_GAP** with owner, source to request from vendor, and planned deadline.
5. Document any exclusions with justification; do not delete an asset just because a tool cannot measure it.
6. Lock the inventory snapshot/version so risk assessments share the same scope at the time of assessment.

### 8.2. Acceptance Criteria

**PASS** if every asset has a stable ID and reachable owner; the population is reconciled against the simulated source; and every asset lacking evidence is explicitly recorded. If owner or inventory source is missing, status is **NEEDS_RECONCILIATION**; do not mark "out of scope" on your own.

## 9. Step 2 — Write Risk Statements with Cause and Consequence

Each risk register row should focus on one **undesired business/security outcome**. You can use risk IDs formatted as `RISK-001`…`RISK-008`.

### 9.1. Good and Weak Examples

| Phrasing | Evaluation |
|---|---|
| "API has a bug." | **Weak:** no threat path, scope, impact, or objective. |
| "RISK-001: A tenant A user exploits missing tenant ownership checks on two verified endpoints, reading tenant B invoices and exposing customer data." | **Better:** includes actor, gap, asset, undesired event, and impact. |
| "Logging failed." | **Weak:** does not state source, period, or investigation risk. |
| "RISK-005: Because database audit events do not reach the SIEM, unauthorized data access may go undetected or cannot be fully reconstructed, prolonging response time and causing missing evidence." | **Better:** expresses the risk event and consequence without prematurely concluding an attack occurred. |
| "Backup cannot be restored because nobody tested it." | **Evidence error:** lack of testing does not prove restore has failed. |
| "RISK-006: When KMS rotation occurs before restore/decrypt capability is proven, the organization faces the risk of failing to recover transaction data in time when recovery is needed." | **Better:** risk is stated conditionally and the evidence gap is accurately noted. |

### 9.2. Avoid Duplication and Double Counting

A single root cause like wildcard IAM can support multiple scenarios: unauthorized data modification and disruption due to operator error. Separate records may be created **if outcomes, impacts, or treatments differ**, but do not copy the score for the same threat and sum them into a total risk figure without a proper model.

A vulnerability in A-01 may be detected multiple times by scanners; attach those findings to the same canonical risk scenario when conditions and objectives align. Multiple evidence IDs and detection history can be retained without inflating the risk count.

## 10. Step 3 — Map Security Objectives and Controls

A risk register used for assurance must allow tracing from **business objective to requirement/control and verification test**.

| Security objective | Illustrative control ID | Required evidence/test |
|---|---|---|
| Isolate tenants, block unauthorized access. | **CTRL-AUTH-01** | Positive/negative cross-tenant tests, effective auth rules, session/role review. |
| Protect stored invoices. | **CTRL-DATA-02** | Bucket effective policy, anonymous GET denied, asset inventory, access audit. |
| Least privilege for machine identities. | **CTRL-IAM-03** | Effective service roles, resource permissions, allowed/denied actions. |
| Manage secrets and deployment rights. | **CTRL-CICD-04** | Token scope/TTL, secret inventory, rotation, deploy provenance, and audit. |
| Collect sufficient audit events for detection/investigation. | **CTRL-LOG-05** | Source-to-SIEM synthetic test, inventory, log retention/config history. |
| Data recoverability after changes. | **CTRL-DR-06** | Restore rehearsal, backup key access, integrity, and RTO/RPO per BIA. |
| Vendor management and appropriate retention. | **CTRL-VEND-07** | Vendor policy, contract, log retention evidence, shared responsibility. |
| Manage vulnerable components. | **CTRL-VULN-08** | SBOM/version, scanner finding, exploit prerequisites, fix/retest. |

The control IDs and requirements above are **for lab purposes only** and do not claim to be IDs from ISO/NIST/PCI or legal standards. If using a real framework, reference the exact version and applicability; having a control name in a framework **does not prove effective implementation**.

### 10.1. Test Coverage by Objective

For CTRL-AUTH-01, a test on 2 endpoints cannot generalize to the whole application if other endpoints exist. For CTRL-LOG-05, one source event reaching the SIEM does not guarantee all event types/periods/regions. The mapping table must record **tested scope vs target scope**, assumptions, and areas needing further testing.

## 11. Step 4 — Assess Likelihood, Impact, and Confidence

You can use the v1.0 scoring table in Section 5; a reviewer must see **why** level 4 or 5 was chosen rather than gut feeling.

### 11.1. Likelihood Basis

- Asset reachability: public/private, what privileges the actor needs.
- Exploitation conditions: input, configuration, user privileges, token lifecycle.
- Existing preventive controls, tested or untested.
- Threat activity, exploitation evidence if any; **do not fabricate threat intel**.
- Exposure duration, number of targets, and recent changes.
- Reliability of evidence and untested portions.

### 11.2. Impact Basis

- Data: invoices, transactions, keys, audit evidence, PII.
- C: confidentiality loss, I: data tampering, A: outage, loss of recoverability.
- Number of potentially affected tenants/assets; proven scope and worst credible case.
- BIA, service dependencies, and recovery time.
- Legal/contractual obligations: **assessed separately using applicable sources**, do not assign arbitrary fines.
- Physical safety risk if relevant to the environment; this lab assumes no OT.

### 11.3. Keep Confidence Separate, Do Not Multiply It In

| Confidence | Suggested criteria |
|---|---|
| **HIGH** | Evidence from authoritative source, runtime/effective state and scope checked; limitations clear. |
| **MEDIUM** | Reliable evidence exists, but some assumptions or dependencies remain unverified. |
| **LOW** | Source data missing, scope unclear, or impact/likelihood depends on major assumptions. |

Confidence **does not automatically lower the score**. A high-risk item with low confidence may need **immediate further assessment** because uncertainty itself is a decision risk—it should not be downgraded to Low.

## 12. Step 5 — Sample Risk Register with 8 Scenarios

Below is a **reference draft** for comparison; scores are educational. `Current` is the assessment based on the assumed state at the lab baseline, `Target` is projected post-treatment and **not yet verified**.

| Risk ID | Scenario and assets | Evidence / control | Current L×I | Current tier | Target L×I (assumed) | Confidence |
|---|---|---|---|---|---|---|
| **RISK-001** | Cross-tenant retrieval via API A-01. | E-01, CTRL-AUTH-01 | **4×5=20** | Critical | 2×5=10 (High) | High for test scope; Medium for all endpoints |
| **RISK-002** | Anonymous read of invoices from object storage A-03. | E-02, CTRL-DATA-02 | **4×5=20** | Critical | 1×5=5 (Medium) | High for tested object; Medium for whole bucket |
| **RISK-003** | Service identity A-11 writes without authorization via IAM A-04. | E-03, E-10, CTRL-IAM-03 | **4×4=16** | Critical | 2×4=8 (Medium) | High for checked effective role |
| **RISK-004** | Long-lived CI deploy token leaked/abused, causing unauthorized deploy. | E-04, CTRL-CICD-04 | **3×4=12** | High | 1×4=4 (Low) | Medium; no evidence token was leaked |
| **RISK-005** | Missing audit logs from DB A-02 to SIEM A-06 degrades detection/forensics. | E-05, CTRL-LOG-05 | **3×4=12** | High | 1×4=4 (Low) | High for tested path; Medium for period |
| **RISK-006** | When restore is needed after KMS rotation, A-07/A-08 risks missing recovery objectives. | E-06, E-11, CTRL-DR-06 | **3×5=15** | High | 1×5=5 (Medium) | Low/Provisional due to missing restore test |
| **RISK-007** | Vendor A-09 lacks audit log retention per internal baseline for use case. | E-07, E-09, CTRL-VEND-07 | **3×3=9** | Medium | 1×3=3 (Low) | Medium; external obligations unreviewed |
| **RISK-008** | Vulnerable dependency on A-01 may be exploited if preconditions hold. | E-08, CTRL-VULN-08 | **3×4=12** | High | 1×4=4 (Low) | Low/Provisional on reachability |

**Count by current tiers:** 3 Critical, 4 High, 1 Medium, 0 Low across **8 illustrative scenarios**. This is the count of **risk scenarios**, not assets, vulnerabilities, or organizational breach probability. Do not sum the scores to conclude "total risk = 116" and interpret it as financial value or probability.

### 12.1. A Draft Is Not an Audited Result

RISK-006 and RISK-008 have low certainty. Current scores only support **prioritizing evidence collection and treatment planning**; do not label restore failure or dependency exploitability as `VERIFIED` without results. Target scores in the table must not be copied into the **verified_residual** column prior to retest.

### 12.2. Reviewers Can Adjust Scores with Justification

For example, RISK-004 could be more severe if the token can not only deploy but also read production secrets on critical assets. In that case, update the threat scenario, scope, impact/likelihood rationale, evidence, and version; do not just change the number from 12 to 20.

## 13. Step 6 — Build a Measurable Treatment Plan

Each risk should have **one risk treatment strategy** and concrete actions. Common options include:

- **Mitigate/reduce:** fix root cause, limit exposure, add controls or detection.
- **Avoid:** remove the feature, stop the use case, or decommission the asset and safely handle data.
- **Transfer/share part of the impact:** contracts/processors/insurance where appropriate; cannot transfer all accountability or legal obligations with a signature.
- **Accept:** an authorized party accepts residual risk within permitted scope/conditions/duration.
- **Investigate:** add tests, scope, and evidence to decide the proper risk treatment.

Do not assign `ACCEPT` to a finding merely because no one is available to fix it; a risk acceptance requires **authority, rationale, expiration/review, conditions, and monitoring**. A mandatory external requirement is not automatically waived by internal risk acceptance.

### 13.1. Illustrative Treatment Plan per Risk

| Risk | Immediate containment / assessment | Permanent action | Verification gate |
|---|---|---|---|
| **RISK-001** | Restrict flawed endpoints/paths, inspect access logs for the period under proper authority. | Fix tenant authorization at data/service layer; add negative tests across all affected routes. | Cross-tenant requests denied, legitimate tenant requests PASS, full endpoint inventory reconciled. |
| **RISK-002** | Block anonymous access and inspect affected objects. | Fix IaC/storage guardrails, inventory all invoice buckets. | Anonymous GET denied across full scope, authorized app access PASS, drift alert tested. |
| **RISK-003** | Reduce wildcard rights via safe change; monitor sensitive writes. | Least-privilege role mapping + policy-as-code gate. | Effective deny/allow tests for A-11 and rollback path, app flow PASS. |
| **RISK-004** | Narrow token scope, restrict CI production rights under authority. | Rotate/replace long-lived token with short-lived identity and secrets governance. | Old token revoked, new auth works, deploy provenance and audit evidence. |
| **RISK-005** | Restore audit route/collector permissions and increase source checks as needed. | Fix pipeline, alert on ingestion gap, source inventory. | Synthetic event from DB to SIEM, alert receipt and period coverage test. |
| **RISK-006** | Keep old key safe, pause key deletion until sufficient evidence exists. | Restore/decrypt rehearsal, KMS lifecycle runbook, DR ownership. | Restore test, data integrity, key access, and recovery objectives per BIA. |
| **RISK-007** | Request raw retention evidence and check legal/contractual applicability. | Negotiate retention/log export or change vendor/use case per decision. | Retention meets requirement or alternative accepted by authority, evidence with limitations. |
| **RISK-008** | Triage component/version/reachability, reduce attack surface where appropriate. | Update dependency, rebuild/redeploy, security regression. | Observed artifact version + scan/retest, exploit preconditions reassessed. |

**Containment ≠ permanent fix.** **PR merged ≠ control verified.** **Exception approved ≠ requirement PASS.** Every treatment must maintain separate statuses for `PLANNED`, `IMPLEMENTED`, `RETESTING`, `VERIFIED`, and `RISK_ACCEPTED` per governance.

### 13.2. Categorizing Deadlines

Choose three separate milestones based on the situation:

1. **Mitigation due:** when must exposure be reduced?
2. **Permanent remediation due:** when must the root cause be resolved?
3. **Retest / evidence due:** when will the reviewer have verification evidence?

Deadlines in a real system are set by **risk policy, exposure, BIA, and obligations**; there is no universal "Critical is always 24h" rule everywhere. If a deadline slips, it must be escalated/replanned with history preserved; do not simply change the due date on a dashboard.

## 14. Step 7 — Owners, RACI, and Risk Acceptance Authority

A single `owner=DevOps` column is insufficient for accountability. You must distinguish:

| Role | Responsibility | Example |
|---|---|---|
| **Risk owner** | Decides treatment/residual risk within authority, accountable for business outcome. | Business Owner of the billing platform. |
| **Asset/service owner** | Understands asset, dependencies, priorities, and implementation resources. | Billing Service Owner. |
| **Control owner** | Defines control criteria and effectiveness to be proven. | Identity Security Owner for IAM. |
| **Action owner** | Completes tasks, creates plans, and supplies evidence. | Platform Engineering Engineer/Lead. |
| **Security assessor** | Verifies scenarios, evidence, assumptions, and current control results. | Security Assurance Analyst. |
| **Independent verifier** | Retests, checks acceptance, and validates conclusion limits. | Security QA / Reviewer. |
| **Approving authority** | Approves risk acceptance, exceptions, or releases per policy. | Authorized Business Risk Owner / Committee. |
| **Legal/Privacy/Compliance** | Identifies external obligations and permitted treatment options. | Data Protection/Compliance Role. |

### 14.1. Illustrative RACI Table

| Task | Responsible | Accountable | Consulted | Informed |
|---|---|---|---|---|
| Discovery/risk statement | Security Assessor | Assurance Lead | Asset/Control Owner | Risk Owner |
| Impact/likelihood assessment | Security + Service Team | Business Risk Owner | Data Owner, Legal as needed | Audit |
| Treatment design | Engineering/Control Owner | Service Owner | Security, Operations | Business Owner |
| Approve residual risk | Authorized Risk Owner | Risk Governance per policy | Security/Legal/Compliance | Assurance |
| Implementation | Engineering | Service Owner | Change Authority/SRE | Risk Owner |
| Retest & closure | Independent Verifier | Control/Issue Owner | Engineering | Risk, Audit |

This matrix is a **template to adapt**. Ensure the risk owner for RISK-006 is identified (missing in E-11), and do not confuse the backup administrator with someone authorized to accept enterprise-wide data loss risk.

### 14.2. When Owner Is Unassigned

Record `OWNER_UNASSIGNED` and open an action to assign one, with escalation. Do not drop a risk from reporting just because "nobody has claimed it". For critical/high risks, a missing owner is itself a **governance gap** requiring management.

## 15. Step 8 — Create Evidence Register and Bidirectional Links

A risk record may reference multiple evidence IDs. One piece of evidence may support multiple risks, but it must **state what is actually proven**.

~~~mermaid
flowchart TD
    O["Business/security objective"] --> REQ["Requirement/Control ID"]
    REQ --> R["Risk scenario + owner"]
    R --> EV["Evidence ID, source, scope, time"]
    EV --> TEST["Test methodology and result"]
    TEST --> CR["Current risk rating + confidence"]
    CR --> ACT["Treatment plan + change/deployment"]
    ACT --> RET["Independent retest"]
    RET --> VR["Verified residual assessment"]
    VR --> DEC["Risk-owner decision / monitor"]
~~~

### 15.1. Evidence Metadata

| Field | Purpose |
|---|---|
| `evidence_id` | Stable ID linked from risk, finding, and action. |
| `source_system/resource_id` | Exact source: cloud API, scanner, IdP, SIEM, vendor. |
| `occurred_at/collected_at_utc` | Time the state occurred and time the evidence was collected. |
| `collector_id/tool_version` | Person or tool, collection permissions, and execution method. |
| `scope/population` | Assets/paths/APIs/regions checked. |
| `method/expected/actual` | Test method, expected criteria, and actual result. |
| `data_quality` | Pagination, API errors, missing scopes, duplicates, and confidence. |
| `artifact_location/digest` | Repository link and integrity/version controls. |
| `reviewer/verdict/limitations` | Reviewer and what remains unproven. |
| `classification/retention` | Sensitive data handling and policy-based retention. |

**Hashes or digital signatures** help trace integrity/authenticity from a trusted source, but **do not prove data completeness or correct test scope**. For instance, a scan file missing A-09 still has a valid SHA-256 hash.

### 15.2. Evidence Linking Exercise

- E-01 → RISK-001 → CTRL-AUTH-01 → retest route/tenant authorization.
- E-02 → RISK-002 → CTRL-DATA-02 → anonymous deny + authorized allow.
- E-03/E-10 → RISK-003 → CTRL-IAM-03 → permission + change authorization.
- E-05 → RISK-005 → CTRL-LOG-05 → synthetic event end-to-end.
- E-06/E-11 → RISK-006 → CTRL-DR-06 → restore test + owner authorization.
- E-07/E-09 → RISK-007 → CTRL-VEND-07 → evidence completeness + obligation review.
- E-08 → RISK-008 → CTRL-VULN-08 → component reachability and version verification.

Do not convert an `evidence_ref` into `PASS` without the corresponding verdict and test criteria.

## 16. Step 9 — Sample Risk Register in CSV Format

The following CSV is an example that can be copied into a spreadsheet or GRC tool for learning. It **contains core fields only**, so it must link to full assessment/risk treatment/evidence records in other sections. The `target_score` label is **projected**, not a verified result.

~~~csv
risk_id,asset_ids,control_id,evidence_ids,scenario,current_l,current_i,current_score,current_tier,confidence,target_l,target_i,target_score,treatment,status
RISK-001,A-01,CTRL-AUTH-01,E-01,Cross-tenant invoice access,4,5,20,CRITICAL,MEDIUM,2,5,10,MITIGATE,OPEN
RISK-002,A-03,CTRL-DATA-02,E-02,Anonymous read of invoices,4,5,20,CRITICAL,MEDIUM,1,5,5,MITIGATE,OPEN
RISK-003,A-04+A-11,CTRL-IAM-03,E-03+E-10,Unapproved wildcard write,4,4,16,CRITICAL,HIGH,2,4,8,MITIGATE,OPEN
RISK-004,A-05,CTRL-CICD-04,E-04,Long-lived deployment token misuse,3,4,12,HIGH,MEDIUM,1,4,4,MITIGATE,OPEN
RISK-005,A-02+A-06,CTRL-LOG-05,E-05,Database audit ingest gap,3,4,12,HIGH,MEDIUM,1,4,4,MITIGATE,OPEN
RISK-006,A-07+A-08,CTRL-DR-06,E-06+E-11,Recovery failure after key rotation,3,5,15,HIGH,LOW,1,5,5,INVESTIGATE_AND_MITIGATE,NEEDS_EVIDENCE
RISK-007,A-09,CTRL-VEND-07,E-07+E-09,Vendor audit retention gap,3,3,9,MEDIUM,MEDIUM,1,3,3,ASSESS_OBLIGATIONS,OPEN
RISK-008,A-01,CTRL-VULN-08,E-08,Potential dependency exploitation,3,4,12,HIGH,LOW,1,4,4,INVESTIGATE_AND_PATCH,NEEDS_EVIDENCE
~~~

### 16.1. Calculation Checks

Columns must satisfy `current_score = current_l * current_i` and `target_score = target_l * target_i`; tiers map according to the rules in Section 5.4.

~~~text
assert 1 <= current_l <= 5
assert 1 <= current_i <= 5
assert current_score == current_l * current_i
assert current_tier == classify(current_score)
assert risk_id is unique
assert evidence_ids refer to known evidence cards
assert all in-scope assets have stable asset_ids
assert a target risk is never reported as verified without retest
~~~

This is **validation logic**, not a script you must run. In practice, use spreadsheet validation, GRC rules, or code as preferred. **Do not treat the confidence column as a mathematical result**: it describes the certainty of assumptions/evidence.

### 16.2. If Using a Spreadsheet

You can compute `current_score` by multiplying the likelihood and impact columns; protect formula cells, use data validation for 1–5 values and statuses, and do not manually edit numbers to match a dashboard. Add a versioned risk tier lookup table and historical snapshots instead of changing thresholds unrecorded.

## 17. Step 10 — Full Sample Risk Record in YAML

This YAML is **simulated data for a single risk**, not a standard schema from NIST, ISO, or a GRC tool. Use it to learn how to structure a record; it contains no real secrets.

~~~yaml
risk_record:
  risk_id: "RISK-001"
  record_version: "1.0"
  title: "Cross-tenant access to invoice resources"
  service_name: "SECURITY_SECURITY_ASSURANCE"
  project: "Minh Hai SaaS - Hands-on Lab"
  created_at_utc: "2026-11-28T04:00:00Z"
  assessment_as_of_utc: "2026-11-28T05:00:00Z"
  status: "OPEN_CRITICAL"

scope:
  business_process: "Order and invoice management"
  environment: "production"
  assets: ["A-01", "A-03"]
  data_classification: "CUSTOMER_CONFIDENTIAL"
  affected_population: "Two confirmed endpoint paths"
  population_limitations:
    - "Four other sampled endpoints have no confirmed cross-tenant failure"
    - "Complete API inventory has not been independently reconciled"

risk_scenario:
  threat_actor: "Authenticated user from another tenant"
  threat_event: "Access invoice belonging to a different tenant"
  vulnerability: "Tenant ownership check missing on selected API paths"
  business_impact:
    confidentiality: "HIGH"
    integrity: "NOT_CONFIRMED_IN_THIS_SCENARIO"
    availability: "NOT_CENTRAL_TO_THIS_SCENARIO"
  statement: >
    An authenticated user may request invoice resources belonging to
    another tenant through affected API endpoints because ownership
    enforcement is incomplete, potentially exposing customer data.
  current_exposure: "Confirmed on two tested paths"
  evidence_of_exploitation: "NOT_PROVIDED"

requirement_and_controls:
  objective: "Tenant data isolation"
  control_id: "CTRL-AUTH-01"
  requirement_version: "INTERNAL-LAB-2026-v1"
  current_controls:
    - id: "CTRL-AUTH-01"
      outcome: "FAIL_ON_TESTED_PATHS"
      evidence_ids: ["E-01"]
    - id: "CTRL-GW-DEFENSE"
      outcome: "INCONCLUSIVE"
      limitations: "Gateway rules are not a substitute for tenant authorization"

evidence:
  original_finding_id: "FIND-AUTH-LAB-001"
  source_event_ids: ["E-01"]
  test_method: "Authorized and unauthorized tenant resource requests"
  test_scope: "Six sampled endpoints; failure confirmed on two"
  raw_artifact_reference: "restricted/lab/risk-001/test-output"
  collected_at_utc: "2026-11-28T03:00:00Z"
  completeness: "PARTIAL_API_COVERAGE"
  reviewer: "Security Assurance Reviewer"
  raw_evidence_contains_customer_data: false

assessment:
  methodology_version: "RISK-METHOD-LAB-1.0"
  inherent:
    likelihood: 4
    impact: 5
    score: 20
    tier: "CRITICAL"
  current:
    likelihood: 4
    impact: 5
    score: 20
    tier: "CRITICAL"
    confidence: "MEDIUM_FOR_FULL_API_SCOPE"
  rationale: >
    Access to other tenants' records is demonstrated on tested paths,
    but API inventory completeness and historical exploitation remain unknown.
  projected_target_after_treatment:
    likelihood: 2
    impact: 5
    score: 10
    tier: "HIGH"
    status: "NOT_VERIFIED"
  verified_residual:
    status: "NOT_ASSESSED"
    score: null
  reassess_on:
    - "new-api-endpoint"
    - "authorization-code-change"
    - "confirmed-abuse"
    - "mitigation-failure"

ownership:
  risk_owner: "Customer Data Business Risk Owner"
  service_owner: "Order Service Owner"
  control_owner: "Application Security Owner"
  treatment_owner: "API Engineering Lead"
  independent_verifier: "Security Assurance Reviewer"

treatment:
  strategy: "MITIGATE"
  immediate_action:
    description: "Limit or disable vulnerable read paths using approved change controls"
    verification: "Unauthorized requests denied with valid business traffic working"
  permanent_actions:
    - id: "ACT-001"
      description: "Enforce tenant ownership server-side for every invoice endpoint"
      acceptance: "Positive and negative tests pass across reconciled API scope"
      status: "PLANNED"
    - id: "ACT-002"
      description: "Add automated cross-tenant regression tests in release pipeline"
      acceptance: "Unauthorized test case fails gate on intentionally unsafe sample"
      status: "PLANNED"
    - id: "ACT-003"
      description: "Assess exposure history and data impact using available logs"
      acceptance: "Incident/privacy/legal assessment documented where required"
      status: "PLANNED"
  dependencies:
    - "Endpoint inventory and release approval"
    - "Business-critical invoice workflow test"
  due_dates_source: "APPROVED_RISK_TREATMENT_POLICY"
  rollback_or_contingency: "Disable affected feature or use approved safe fallback"

verification:
  required_evidence:
    - "Production deployment version and change record"
    - "Effective authorization behavior test"
    - "Full endpoint population reconciliation"
    - "Authorized business-flow regression results"
  verdict: "RETEST_PENDING"
  reviewer_signoff_required: true
  next_review: "AFTER_REMEDIATION_OR_MATERIAL_CHANGE"

governance:
  risk_acceptance:
    state: "NOT_REQUESTED"
    approved_by: null
    valid_until: null
  external_obligations: "ASSESS_SEPARATELY_IF_APPLICABLE"
  original_assessment_preserved: true
  evidence_store: "restricted-learning-assurance"
~~~

### 17.1. Reading the Record Correctly

- `control outcome: FAIL_ON_TESTED_PATHS` already has evidence E-01; do not "erase" it just because the team is about to fix it.
- `completeness: PARTIAL_API_COVERAGE` prevents concluding that all endpoints are flawed or all are secure.
- `evidence_of_exploitation: NOT_PROVIDED` does not confirm a breach occurred; investigation may still be needed based on impact and obligations.
- `projected_target_after_treatment: NOT_VERIFIED` is an **estimate**, not to be used as verified residual.
- `due_dates_source` references policy rather than inventing industry SLAs.
- `risk_acceptance: NOT_REQUESTED` indicates **no decision has been granted to retain the risk** merely from creating the record.

### 17.2. Accurate Status Matters More Than Looking Good

A record with multiple `INCONCLUSIVE` or `NOT_ASSESSED` fields is not wrong. It is wrong when the final report **omits these fields** and only displays "RISK-001 target High" as if it were already fixed. A risk register must show statuses that **still require action**.

## 18. Step 11 — Create a Risk Treatment Decision Log

For each risk, add a versioned decision with an authorized owner. Example:

| Field | Simulated value |
|---|---|
| Decision ID | DEC-RISK-006-v1 |
| Risk ID | RISK-006 |
| Current assessment | 15 High, confidence Low, missing restore test |
| Proposed decision | Do not delete old key; prioritize restore/decrypt rehearsal |
| Authority | Data/Business Risk Owner with recoverability authority |
| Security reviewer | Security Assurance Reviewer |
| Evidence basis | E-06, E-11, backup metadata, and lack of rehearsal |
| Conditions | No irreversible key lifecycle changes before recovery evidence |
| Deadline source | Organization's BIA/DR and risk treatment policy |
| Next gate | Restore test PASS, integrity reconciliation, and recovery decision |
| Residual risk | Unverified, must reassess after test |
| Audit fields | Timestamp, actor, role, version, and rationale |

**Do not automatically mark "risk accepted"** just because someone signed off to take a maintenance break. If accepted, it requires proper risk-owner approval with clear scope/time/conditions; legal/contractual obligations related to recoverability must be checked separately.

### 18.1. Decision Outcomes to Distinguish

- **APPROVED_TREATMENT:** agreement on the plan; does not mean actions are implemented.
- **ACCEPTED_WITH_CONDITIONS:** authorized person accepts current residual risk within scope/duration and obligations.
- **REJECTED:** treatment or acceptance is not permitted; another option must be found.
- **NEEDS_EVIDENCE:** insufficient data to decide or testing required.
- **ESCALATED:** exceeds authority, deadline, or high risk requiring higher-level escalation.
- **VERIFIED_CLOSED:** actions met acceptance criteria and reviewer signed off; the risk record may remain under monitoring even after the finding closes.

A risk table without decision status leaves management unable to tell whether **high scores have been treated, accepted, or just sit on paper**.

## 19. Step 12 — Multi-Dimensional Backlog Prioritization

Sorting risks solely by score can lead to poor decisions: a score of 12 on production customer data may need action before a score of 15 in an isolated environment depending on risk context.

### 19.1. Prioritization Principles

1. **Active incident/exploitation:** handle via incident response when evidence or reasonable suspicion exists; do not wait for scores.
2. **Critical control failure:** confirmed cross-tenant unauthorized access, public data exposure, IAM privilege escalation.
3. **High-impact uncertainty:** unproven DR recovery right before rotation, insufficient source telemetry.
4. **External deadlines:** verified legal/contractual obligations or customer commitments.
5. **Attack path & exposure:** public, reachable, lateral movement, trust boundary.
6. **Dependencies:** one root-cause action may resolve multiple risk records.
7. **Mitigation effectiveness:** can exposure be safely reduced immediately, and with what evidence?
8. **Cost/resource/time:** weigh them, but never turn mandatory obligations into "no need to do".
9. **Confidence:** risks with missing info need rapid assessment rather than defaulting to Low.

### 19.2. A Reference Ordering

In the lab, RISK-001 and RISK-002 can enter the urgent exposure track, RISK-003 the privilege priority track, while handling RISK-006 **before KMS rotation** as a gating dependency. RISK-005 needs logging restored so subsequent conclusions are trustworthy. RISK-008 needs rapid exploitability triage before deciding patch/mitigation. Actual ordering depends on threat context and authority, not always 001→008.

### 19.3. Risk Score Is Not an Additive Number

Do not add 20+20+16+... and treat the sum as "company security posture", nor report "reduced from 116 to 43 = 63% reduction in attack risk". Multiplying 1–5 is an **ordinal planning aid**; quantifying probability or loss reduction requires its own appropriate method and data.

## 20. Step 13 — Review Cadence, Triggers, and Continuous Updates

A risk register **is not a one-off spreadsheet submitted for audit**. It requires versioning, owners, and events that invalidate stale information.

| Trigger | Potentially affected risk records | Required review |
|---|---|---|
| New API release or tenant authorization change | RISK-001, RISK-008 | Endpoint inventory, DAST/negative tests, and artifact versions. |
| Bucket config, data, or new region | RISK-002 | Effective storage policy, data classification, and public access check. |
| IAM role/role trust/service account change | RISK-003, RISK-004 | Approval scope, effective roles, least privilege, and session/token review. |
| CI token rotation, registry/build incident | RISK-004, RISK-008 | Token validity, provenance, dependency risk. |
| SIEM pipeline heartbeat loss or parser/schema change | RISK-005 | Synthetic event, source coverage, logging evidence quality. |
| KMS key rotation, backup schema, or restore failure | RISK-006 | Decrypt dependencies, backup integrity, RTO/RPO impact. |
| Vendor subprocessor, log retention, or contract change | RISK-007 | Data flow/contract applicability, vendor controls, and evidence. |
| New CVE, exploit telemetry, or SBOM change | RISK-008 | Affected versions, reachability, remediation priority. |
| Exception expiry, mitigation FAIL, overdue action | Corresponding risk | Risk reassessment, escalation, new decision. |

### 20.1. Versioning and History

Record `risk_version`, `assessed_at_utc`, `previous_score`, `new_score`, `reason_for_change`, `evidence_ids`, `assessor`, and `approver`. A successful config fix today does not erase that the risk existed in the prior period. Keep **effective dates** so audit can distinguish past from present.

### 20.2. Periodic Reviews Supplementing Event-Driven Triggers

Event-driven reviews depend on signal sources. If a collector hasn't onboarded an account, **no event does not mean no change**. Therefore, periodic inventory reconciliation, sampling, and independent assurance reviews are still required, especially for population/telemetry coverage.

## 21. Step 14 — Reporting Risk to Management and Stakeholders

A risk register can easily be turned into a pretty chart that hides gaps. Reporting should separate **risk severity, coverage, status, confidence, treatment, and required decisions**.

### 21.1. Sample Executive Summary

~~~text
Risk register scope: 8 scenarios / 12 lab assets
Current severity: 3 Critical, 4 High, 1 Medium
Verified remediation: 0 (lab actions are proposed, not deployed)
Known control failures: cross-tenant auth, public invoice access,
  wildcard service privileges, database audit forwarding
Evidence uncertainty: backup restore, dependency reachability,
  vendor log/tenant coverage
Ownership gap: RISK-006 risk owner not yet assigned
Projected target risk: illustration only — NOT VERIFIED
Decisions needed:
  - authorize safe containment for confirmed high-exposure findings
  - assign risk owner for recoverability and set key-rotation gate
  - approve treatment resources and verification schedule
Next review triggers: deployment, IAM changes, logging/backup failure,
  vendor changes, newly confirmed exploit paths
~~~

### 21.2. Current vs Projected Summary

Per the sample table:

| Tier | Current (8 risks) | Projected target after treatment **not yet verified** |
|---|---:|---:|
| Critical | 3 | 0 |
| High | 4 | 1 |
| Medium | 1 | 3 |
| Low | 0 | 4 |

The target column **does not prove the organization has reduced risk**. A report stating "Critical reduced from 3 to 0" before implementation/verification is misleading. State "Projected after planned treatment; subject to testing and risk owner review".

### 21.3. Do Not Hide Uncertainty Behind a Green Card

If 12 assets are the target population but one source only has data for 11, clearly state **coverage for that source = 11/12**, rather than reporting "11 assets secure". A risk record with low confidence does not automatically get a small score; it needs an owner to collect more evidence and a review deadline.

### 21.4. Audience-Specific Reporting

- **Engineering:** actions, technical dependencies, owner, tests, rollback.
- **Security assurance:** control verdict, evidence completeness, scope, and reviewer.
- **Risk owner/business:** severity, impact, residual risk, acceptance decision, and required resources.
- **Legal/compliance:** obligations, nonconformity, exceptions, and evidence for applicable subjects.
- **Audit:** version history, source/evidence chain, scoring rationale, and closure tests.

## 22. Quality Checks Before Submitting the Risk Register

Proactively hunt for errors that make a risk register look complete while being untrustworthy.

| Check | Error to catch | Expected outcome |
|---|---|---|
| **Unique IDs** | Two scenarios share a risk ID; referenced asset ID does not exist. | Standard IDs, relationships verified. |
| **Scope reconciliation** | Asset A-09 dropped because vendor didn't provide evidence. | A-09 stays in inventory, limitation documented. |
| **Scenario clarity** | Risk says "vulnerability high" with no threat path. | Specific actor/event/asset/impact. |
| **Score consistency** | L4×I5 but score recorded as 15; wrong tier. | Score and tier match versioned matrix. |
| **Evidence semantics** | E-06 interpreted as "restore already failed". | INCONCLUSIVE on restore capability, risk assessed with assumptions. |
| **Exploitability uncertainty** | E-08 marked "remote exploit confirmed". | Record only as potential with triage task. |
| **Target vs verified residual** | L1×I5 reported as current even though fix is undeployed. | Target kept separate, verified residual pending. |
| **Owner & authority** | RISK-006 has no risk owner yet shows APPROVED. | Ownership gap/escalation, not self-approved. |
| **Acceptance/exception** | Risk accepted mapped to control PASS. | Risk decision and original control result kept separate. |
| **Time/version** | Old risk review before key rotation still marked current. | Invalidation triggers and assessed_at explicit. |
| **Remediation evidence** | PR merged yet finding closed. | Retest on runtime in proper scope, reviewer sign-off. |
| **Dependencies** | Rotate/delete KMS key before restore rehearsal. | Key lifecycle change has recovery gate. |
| **Governance/reporting** | Only publishing "projected 0 critical". | Current, unverified projected, unknowns, and blockers shown. |
| **External applicability** | Marking vendor 30-day retention as "illegal" without checking. | Confirm only deviation from lab baseline; separate legal assessment. |

### 22.1. Negative Test: Try Corrupting the Data

To verify the register has guardrails, test in a separate lab copy:

1. Remove E-02 from RISK-002 while keeping `confidence=HIGH`.
2. Set RISK-003 current score to 12 despite L4×I4.
3. Change RISK-006 projected residual to verified Low without restore.
4. Mark RISK-007 as `EXCEPTION_APPROVED` even with an empty approval ID.
5. Remove A-09 from the population to make coverage 100%.
6. Assign the same risk ID to two different scenarios.
7. Delete the risk owner of a critical risk and try publishing the dashboard.
8. Change `assessed_at` without keeping risk version history.

**Expected:** validation/reviewer catches and rejects the record or marks it **NEEDS_REVIEW/INCONCLUSIVE**, rather than silently scrubbing bad data to preserve completion rates.

## 23. Additional Scenario: Risk Register Before Launching a New Region

The product team wants to open **region B** with a major enterprise tenant. They propose cloning the existing production stack into region B, migrating invoice data, and sharing IdP/KMS policies. The current report states "3 Critical, 4 High, 1 Medium", and the risk owner wants to sign off on the release immediately because "the risks already have plans".

New information:

- A-03 will have a new bucket in region B; IaC guardrails are not proven to have run for this region.
- A-06 SIEM collector has not onboarded region B.
- A-08 KMS policy for region B backups differs from region A.
- Vendor A-09 may process notification data in a new location under an unassessed contract.
- A-01 uses a new release artifact; cross-tenant negative tests only ran on the old artifact.
- A-10 has a separate federation policy for support administrators in region B.
- Business Owner cites RISK-001's target residual as High and wants to treat it as achieved despite no fix deployed.

### 23.1. Assignment

Build a **risk register delta** for launching region B, at minimum:

1. Identify new assets, data flows, and trust boundaries.
2. Flag existing risk IDs whose scope/assumptions changed.
3. Create **at least two new risk scenarios** if outcomes differ significantly.
4. Record missing evidence and the owners required to supply it.
5. Assess whether previous release/change approvals remain valid.
6. Propose pre-release GO/NO-GO gates tied to the risks.
7. Keep current/target/verified residual separate.
8. Record decisions needed from business risk owner, security, and legal/privacy/contract owner.
9. Define post-release monitoring and review triggers.
10. Write an executive note under 200 words stating clearly whether there is sufficient basis for GO.

### 23.2. Suggested Answer

**Insufficient basis for GO with current data** if the stated gates are mandatory: cross-tenant tests on the new artifact/region are missing, region B logging is unproven, recoverability/key policy is untested, privacy/vendor data-flow is unreviewed, and risk owners have not approved the actual state. Options include reducing scope, using an environment without customer data, or completing additional gates before release per policy; never treat "having an action plan" as equivalent to remediation.

Example risk delta:

- **RISK-001-v2:** added affected region B; must retest tenant isolation on the new artifact.
- **RISK-002-v2:** public invoice bucket risk needs reconciliation against region B guardrails.
- **RISK-005-v2:** logging gap widens since SIEM has no region B connector.
- **RISK-006-v2:** recoverability risk uncertainty rises due to new KMS policy/backup.
- **RISK-009 (new):** data residency/processing mismatch with vendor on region move; needs contract/privacy review, do not assume violation.
- **RISK-010 (new):** support federation path may bypass new privileged access policy; needs effective access and negative tests.

The two new risks are **hypotheses** until evidence and applicability are verified. Do not copy risk scores from region A to region B because exposure and responsibilities may differ.

## 24. Role-Based Peer Challenge Exercise

Divide into four roles: **Service Owner**, **Security Assurance Reviewer**, **Business Risk Owner**, **Internal Auditor**. Each must ask at least two questions that could force revisions to the register.

### 24.1. Service Owner

- Which actions could interrupt invoice export or backup flows?
- Are there technical dependencies that cannot yet be safely rolled back?
- Has the plan tested business-critical flows after reducing IAM permissions?

### 24.2. Security Assurance Reviewer

- Which evidence verifies the original control FAILED versus merely raising suspicion?
- Do the scores explain threat path and confidence or are they just gut feelings?
- Are there untested bypass paths or population coverage gaps?

### 24.3. Business Risk Owner

- Which scenarios truly touch critical data/services and external obligations?
- Who has authority to accept residual risk, and under what conditions/expiry?
- If treatment fails or deadlines slip, what avoid/limit-service options are viable?

### 24.4. Internal Auditor

- Can the scores and decisions of the prior version as of November 28 be reconstructed?
- Can you trace from a risk to its raw evidence, test run, and reviewer sign-off?
- Does "Risk closed" mean verified control effectiveness or merely task completion?

The reviewer records conclusions as **review notes** linked to risk IDs. Everyone does not have to agree on scores; what matters is **reasoned disagreement, evidence, and an authorized decision-maker**.

## 25. Project Grading Rubric (100 Points)

| Criterion | Max points | Excellent outcome |
|---|---:|---|
| **Scope & inventory** | 10 | Asset IDs, data criticality, boundaries, ownership, and coverage/unknowns clear. |
| **Risk scenario quality** | 15 | Minimum 8 non-duplicate scenarios with defined threat path and impact. |
| **Method & scores** | 15 | Consistent likelihood/impact rationale, accurate tiers, confidence separated. |
| **Control & evidence linkage** | 15 | Risk → control → source/test → verdict/limitation traceable. |
| **Risk treatment design** | 15 | Containment/permanent fix, dependencies, actionable acceptance, and tests. |
| **Governance & ownership** | 10 | Risk owner, action owner, authority, exception/acceptance clear. |
| **Residual risk semantics** | 5 | Current vs projected vs verified never conflated. |
| **Executive reporting** | 5 | Summary includes current, unknowns, risk decisions without sugarcoating. |
| **Validation & negative tests** | 5 | Catches missing scope, wrong scores, stale/false evidence. |
| **Presentation & audit trail** | 5 | Reviewable document with versions/times, security limits, and history. |
| **Total** | **100** | Suitable for peer review and as a foundation for assurance planning. |

### 25.1. Critical Errors Requiring Mandatory Revision

Even with a high total score, a reviewer must require revisions if any of the following occur:

- Using an unverified target residual score to claim current state is secure.
- Turning a scanner lacking permissions/data into PASS.
- Calling a risk owner's acceptance an original control PASS.
- Marking a finding `VERIFIED_CLOSED` without a properly scoped retest.
- Dropping a critical asset from the denominator because a tool failed to track it.
- Replacing approval authority or external obligations with an unauthorized signature.
- Inserting real credentials or real customer data into the exercise report.

## 26. Final Risk Register Acceptance Checklist

Before submitting, self-check:

1. **Scope:** Are business processes, boundaries, data, and assessment period defined?
2. **Asset inventory:** Does it have stable IDs, owners, classification, and source reconciliation?
3. **Completeness:** Are unassessed/unknown assets and evidence gaps listed?
4. **Risk statement:** Does it have actor/threat event, vulnerability/control gap, asset, and consequence?
5. **Controls:** Do controls have control IDs, requirement versions, and specific objectives?
6. **Evidence:** Does it include source, time, scope, method, collected/expected/actual, and limitations?
7. **Current state:** Is it assessed from active effective controls rather than planned controls?
8. **Inherent vs current:** Are they defined consistently according to the methodology?
9. **Likelihood:** Is it grounded in attack path/exposure and not confused with a confirmed breach?
10. **Impact:** Is it grounded in CIA, data, BIA, and applicable obligations?
11. **Scoring:** Does it match the matrix without conflating ordinal scores with loss probability?
12. **Confidence:** Does it reflect uncertain reachability, restore, or vendor coverage?
13. **Target risk:** Is it marked projected and unverified prior to retest?
14. **Treatment:** Is there a strategy and fallback when immediate remediation is not possible?
15. **Immediate mitigation:** Can its effectiveness be verified and monitored while awaiting permanent fix?
16. **Ownership:** Are risk owner, action owner, control owner, verifier, and approver assigned?
17. **Milestones:** Do they include deadline source, dependencies, escalation, and replan history?
18. **Risk acceptance:** Does it have proper authority, expiry, residual risk, and limitations?
19. **External obligations:** Are controls tied to laws/contracts reviewed separately?
20. **Verification:** Does it include positive/negative tests, proper environment, and population?
21. **Change/release integration:** Does it include rollback and artifact/version evidence?
22. **Closure:** Does it distinguish action completed, control PASS, risk accepted, and false positive?
23. **Review cadence:** Does it include periodic + event triggers and trigger owners?
24. **Data protection:** Are secrets/PII excluded from widely accessible registers?
25. **Executive summary:** Are current tiers, blockers, unknowns, and action decisions clear?
26. **Audit trail:** Does it preserve history, methodology/version, reviewer, and reproducibility?

### Final Self-Assessment Question

A team member reports: "We have 8 risks, we have plans for all of them, and the projected target leaves only 1 High, 3 Medium, 4 Low. So overall we can announce we have reduced risk to an acceptable level."

**Required answer:** **Not yet.** Having **plans** for eight risk scenarios does not prove remediation has been deployed, controls are effective, or residual risk has been **evaluated and accepted** by authorized personnel. The target is an assumption-based estimate; it can fail if tests fail, asset scope shifts, or unknown attack paths exist. We must track containment, controlled deployment, retesting, update **verified residual**, verify obligations, and obtain proper risk treatment/acceptance approvals. The report must present the **current 3 Critical / 4 High / 1 Medium** per the lab dataset, along with confidence and unresolved gaps.

**A good risk register does not make risk vanish on paper. It creates an auditable map of what could happen, what is known and unknown, which controls are effective, who is accountable for decisions, what concrete actions will reduce exposure, and what evidence is required to prove real change. When updated upon events and challenged independently, the risk register becomes the practical foundation of continuous security assurance rather than a red/yellow/green spreadsheet created just to pass an audit.**
