# Threat Ranking in Threat Modeling: Prioritizing by Risk and Evidence

## 1. What Question Does Threat Ranking Answer?

When analyzing a system, a design team may uncover dozens or hundreds of **threats** (threat scenarios). Not all can be treated with equal urgency, yet one cannot pick arbitrarily just because a scenario sounds scary or a tool marks it "Critical." **Threat ranking (prioritization)** is the process of comparing threat scenarios **within a defined scope and timeframe** to decide what to analyze deeply, reduce exposure on, design security controls for, and verify first.

In the **Threat modeling** chapter of the **SECURITY_SECURITY_ASSURANCE** module, ranking must serve the broader goal of **proving with evidence that the system meets security objectives**. Ranking outputs must link to risk analysis, security requirements, security controls, testing, audits, findings, and remediation decisions. Rankings must be updated when data, features, architecture, or control effectiveness changes during development and operations.

Example: a multi-tenant HR SaaS service may face three situations:

- A tenant A user alters a resource ID in the export API and reads tenant B's payroll.
- An employee permitted to view salaries—but not to alter payout bank accounts—can skip an approval step.
- Automated backups run, yet restoration has not been drilled ahead of payroll processing.

All three can severely affect the organization, yet their harm paths, likelihoods, available evidence, and treatments differ. Good ranking shows **why** one situation is handled first, **what remains unknown**, and **what evidence would change the rank**.

After this lesson, learners can:

1. Write a concrete threat scenario from assets, data flows, trust boundaries, and consequences to security objectives.
2. Distinguish **threat categorization**, **weakness severity**, **risk assessment**, and **remediation execution order**.
3. Apply transparently defined impact and likelihood scales incorporating existing controls, confidence, and mandatory obligations.
4. Produce threat rankings traceable from scenarios to requirements, controls, tests, evidence, and decisions.
5. Re-evaluate rankings when an assumption is disproven, a finding emerges, environments change, or controls are verified.

## 2. Focusing on the Right Object of Ranking

### 2.1. How Threat, Vulnerability, Risk, and Control Differ

| Concept | Question | Example in a SaaS API |
| --- | --- | --- |
| **Threat (threat scenario)** | Which event or action could cause harm? | Tenant A user retrieves tenant B's data via the export API. |
| **Threat actor/source** | Who or what causes the event? | Authenticated user, compromised service account, misconfiguration, or operational error. |
| **Vulnerability/weakness** | What condition allows the scenario to occur? | Endpoint fails to check tenant and object-level permissions. |
| **Asset** | What needs protection? | Employee records, payroll, export capability, and access keys. |
| **Security objective** | Which property can be violated? | Confidentiality of records, integrity of payout info, availability of payroll runs. |
| **Risk** | What are the consequences and exposure of the scenario in context? | Harm from data disclosure, considering likelihood and impact. |
| **Security control** | Which mechanism prevents, detects, or limits the event? | Backend object authorization, least-privilege IAM, monitoring logs, recovery drills. |
| **Evidence** | What basis proves the control is effective? | Test with tenant A token reading record B denied, tied to build and test scope. |

**Threat ranking is not identical to vulnerability severity.** One technical weakness can produce many different risk scenarios depending on assets and data. Conversely, a scenario can exist even without a proven specific software flaw—such as loss of recoverability due to provider dependence.

### 2.2. Threat Categorization Is Identification, Not Ranking

STRIDE is a common technique to prompt scenario categories:

| STRIDE Category | Guiding Question | Commonly Affected Properties |
| --- | --- | --- |
| **Spoofing** | Who can impersonate a user, service, or process? | Identity, access control. |
| **Tampering** | Who can modify data or messages without authorization? | Integrity. |
| **Repudiation** | Are there actions that cannot be attributed or reconstructed? | Traceability, accountability. |
| **Information Disclosure** | Who can read or infer unauthorized information? | Confidentiality, privacy. |
| **Denial of Service** | How can essential services or resources be disrupted? | Availability. |
| **Elevation of Privilege** | Can a principal obtain privileges beyond granted scope? | Authorization; may impact confidentiality/integrity/availability. |

STRIDE **does not supply rankings**. Two threats both in Information Disclosure can differ greatly: exposing a public filename versus exposing identifying data for millions of customers do not carry the same impact. STRIDE prevents missing **types** of threats; prioritizing requires assessing **scenarios, assets, likelihood, and consequences**.

Methods like *attack trees*, attack path mapping, DREAD, or internal risk scales can aid discussion. DREAD typically evaluates damage, reproducibility, exploitability, affected users, and discoverability; if used, define scales, avoid overlapping criteria, and do not treat subjective points as exact probabilities. **CVSS** describes the technical severity of a software vulnerability within the scope of the standard version used; a CVSS score can be **one input** when a scenario involves a vulnerability, yet does not replace assessing business impact and likelihood for the full threat scenario.

### 2.3. Distinguishing Threat Level from Work Order

| Output | Meaning | What to Avoid |
| --- | --- | --- |
| **Threat ranking** | Priority level of the harm scenario in the current model and scope. | Using the fame of an attack technique as severity. |
| **Risk evaluation** | Risk level per approved methodology, factoring impact, likelihood, and controls. | Scoring without knowing assets and consequences. |
| **Remediation priority** | Which work item executes first given resources, dependencies, and real obligations? | Assuming every task for the top threat must execute strictly first. |
| **Release/acceptance decision** | Is there sufficient evidence to operate or accept remaining risk? | Letting a "Medium" label automatically waive mandatory requirements. |

High-scoring threats usually need early attention, yet one foundational control may mitigate multiple threats simultaneously. A legal or contractual mandate may require immediate remediation even if a scenario scored low. Organizations must separate **risk ordering** from **execution scheduling**, explaining differences and approvers.

## 3. Start from the System and Data Paths, Not from a Score Scale

### 3.1. Establish Scope and Assets

Before ranking, gather:

- **Business objectives:** critical functions, dependent users or organizations, sensitive timing windows, acceptable disruption or error tolerance.
- **Assets and classification:** customer data, payment info, signing keys, tokens, report documents, backups, logs.
- **Entry points:** APIs, UI, background jobs, external integrations, file export/download endpoints, admin environments.
- **Data flows and trust boundaries:** where data moves across browser, API, internal networks, databases, cloud storage, and providers.
- **Identities and privileges:** users, tenants, services, admins, partners; actual granted permissions.
- **Current control state:** design, deployed configuration, test results, and evidence limitations.

Suppose a **multi-tenant HR SaaS** system allows HR staff to search and export profiles, accountants to update payout details, background jobs to run payroll, and stores backups and audit events.

```mermaid
flowchart LR
    A["Tenant Employee / HR"] -->|"TLS, token"| B["API Gateway"]
    B --> C["Profiles and Authorization Service"]
    C -->|"Tenant-scoped query"| D[("Profiles Database")]
    C -->|"Export report"| E[("Object storage / CSV")]
    B --> F["Payroll Service"]
    F --> G["Payment Partner"]
    D --> H[("Backup")]
    C --> I["Audit / logging"]
    F --> I
```

The diagram is an **illustrative model**, not proof that the system actually uses TLS properly or enforces tenant isolation. Points to question include: are tokens validated, are permissions checked per profile, are CSV download URLs scoped, how does the payroll service check approval flows, who accesses logs and backups, and what privileges cross trust boundaries.

### 3.2. Standardize Threat Scenarios

A descriptive template can use the structure:

> **[Threat source]** can **[action/event]** via **[weakness/condition and data path]**, causing **[asset]** to lose **[security objective]**, resulting in **[business consequence]**.

Compare:

- **Vague:** "Database could be hacked."
- **Assessable:** "The CSV export service account is granted read access across all tenants; if compromised, an attacker can retrieve HR profiles out of business scope, causing widespread customer data disclosure."

A clear scenario exposes assumptions needing verification: what permissions are actually granted, how could the account be compromised, what data is accessible, and is there anomalous behavior detection?

### 3.3. Read the Harm Path Instead of Scoring Each Weakness

For the threat "profile exposure via CSV," the harm path may look like:

```mermaid
flowchart TD
    S["User with tenant A account"] --> E["Calls export API with tenant B ID"]
    E --> P{"Backend verifies tenant and object permissions?"}
    P -->|"Yes; denied"| B["Access path blocked"]
    P -->|"No"| R["Queries / generates CSV for tenant B"]
    R --> D["Caller receives sensitive data file"]
    D --> O["Loss of confidentiality, impacting customers and obligations"]
```

**What needs ranking is the scenario along the harm path**, not merely the presence of an `id` parameter. When the threat model identifies additional search, file-download, reporting, or shared-cache paths, verify whether they belong to the same scenario and must be tested.

## 4. Choosing Explainable and Verifiable Ranking Criteria

### 4.1. Impact

Impact is the **degree of consequence if the scenario occurs**, not how easy it is to perform. Evaluate along relevant dimensions:

| Impact Dimension | Question | Example |
| --- | --- | --- |
| **Confidentiality/privacy** | What data is exposed, how many people, can it cascade into further exposure? | Multi-customer payroll; tokens enabling access to additional systems. |
| **Integrity** | What can be modified and what wrong decisions follow? | Changing salary payout account or payment amounts. |
| **Availability** | How long is the system down, at what timing, are there workarounds? | Payroll processing halted at payout cutoff time. |
| **Traceability/accountability** | Can the ability to tell who did what be lost? | Audits missing actor on bank-account changes. |
| **Obligations and reputation** | Contracts, policies, legal obligations, or customer harm? | Data shared outside permitted scope. |
| **Scope and reversibility** | One person or multiple tenants; is it recoverable? | Leaked information cannot be fully retrieved. |

Do not mechanically add all dimensions to "inflate scores" when they stem from the same consequence. Organizations can use the **highest impact dimension**, approved weights, or loss quantification; what matters is consistency and citing the basis.

### 4.2. Likelihood

Likelihood within a **defined timeframe and scope** should consider:

- **Access path:** exposed to the public Internet, internal network only, or requiring special privileges?
- **Threat source capability and motive:** can a regular account cause harm, or must admin privileges be compromised?
- **Exploitation conditions:** requires knowing IDs, multi-step interference, hitting a timing window, or rare configurations?
- **Exposure and scale:** number of endpoints, services, tenants, and duration the condition exists.
- **Existing controls:** do they prevent or constrain the harm path; where does the evidence come from?
- **Empirical data:** test results, findings, incidents, audits, and operational observations in the same scope?

**Easy to exploit does not mean certain to occur.** Absence of recorded incidents also does not mean low likelihood if the organization lacks detection capability. For unintentional threat sources, replace attack motive with error/operational frequency and conditions.

### 4.3. Assessment Confidence Level

Two teams might both score 3/5, yet one tested directly on a production-like environment while the other inferred from design docs. Add:

| Confidence Level | Example Basis | How to Use Result |
| --- | --- | --- |
| **High** | Fresh evidence, matching version/environment, related cases tested. | Can support decisions within the proven scope. |
| **Medium** | Some tests or configs exist yet do not cover all endpoints, roles, or environments. | State limitations and follow-up actions. |
| **Low** | Assumptions, interviews, or configs not reconciled against real behavior. | Do not lower priority automatically; prioritize verifying decision-changing assumptions. |

Record **confidence per component**—especially likelihood and control effectiveness—rather than one generic label for the whole scenario.

## 5. Reference Scoring Model

### 5.1. Define Scales Before Scoring

A team may use a **1–5** scale for impact and likelihood to relatively compare scenarios in the same scope:

| Level | Impact: Consequence If It Occurs | Likelihood: Within Assessment Window |
| ---: | --- | --- |
| **1** | Negligible; very narrow scope, easy recovery. | Very unlikely under stated conditions and timeframe. |
| **2** | Minor; limited and controllable impact. | Unlikely; requires multiple favorable conditions for threat source. |
| **3** | Significant; affects a key process or customer group. | Plausible under reasonable conditions with a realistic harm path. |
| **4** | Major; business loss or many customers, obligations affected. | Likely due to exposure surface and favorable conditions. |
| **5** | Severe/Critical; widespread, hard-to-reverse consequences or beyond tolerance. | Very likely, or evidence shows the situation occurs frequently. |

Definitions are **learning examples**; customize with organizational loss criteria, data scopes, and time horizons. If definitions change mid-cycle, record the version to prevent invalid comparisons.

### 5.2. Scores and Priority Tiers

```text
Reference risk score = Impact (1..5) × Likelihood (1..5)

Example:
  T-01: Impact 5, Likelihood 4 => Score 20
  T-02: Impact 5, Likelihood 3 => Score 15
```

| Reference Score | Illustrative Tier | Prioritization Guidance |
| ---: | --- | --- |
| **15–25** | High | Remediate or reduce exposure promptly, plan verification, and escalate per thresholds. |
| **8–14** | Medium | Remediate within timeframe, verify controls, and track. |
| **1–7** | Low | Monitor, ensure baseline requirements, re-evaluate on triggers. |

This scale **is not a universal standard**. Scores 1–5 are ordinal; multiplying them helps group discussion tiers, **not turn them into statistical probabilities or monetary damages**. A score of 20 does not mean a 20% probability, nor is there any basis to claim a risk is literally twice as large as a score of 10.

**Mandatory priority rules should stand outside multiplication:** active incidents, evidence of data leakage or fraud, risk of human harm, binding legal/contractual mandates, or unacceptable impact levels can all trigger urgent handling regardless of score.

### 5.3. Inherent, Current, and Target Residual Risk

| Risk Type | Meaning | When Used |
| --- | --- | --- |
| **Inherent risk** | Scenario risk level assuming controls are absent under declared scope assumptions. | Shows baseline consequence/exposure, informs required protection level. |
| **Current residual risk** | Remaining level given **currently deployed controls backed by corresponding effectiveness evidence**; note uncertainty if unverified. | Basis to compare against acceptance thresholds and current priorities. |
| **Target residual risk** | Estimated level after **proposed or unverified** controls. | Used for planning; strictly never substitutes for current risk until verified. |

For example, T-01 has inherent 5×4 = 20. Engineers propose tenant permission checks across all endpoints, expecting likelihood to drop to 2 → **target residual 5×2 = 10**. After merging code **without retesting**, the team must not treat 10 as proof that risk dropped. Once QA tests related paths and verifies the deployed build, the team can consider adjusting current residual according to actual scope/effectiveness.

### 5.4. Avoiding Undisciplined Subjective Scoring

One way to stay consistent is **calibration**: business, security, engineering, and operations jointly score a few sample scenarios, compare reasoning, and align on scale usage. If opinions split 2 vs. 4 because nobody knows whether the API is Internet-facing, inspect network config instead of averaging to 3. For critical scenarios, record the **assumption range** and outcome if assumptions fail, then prioritize gathering evidence that could flip decisions.

## 6. Step-by-Step Threat Ranking Process

```mermaid
flowchart TD
    A["Lock system, assets, and trust boundaries"] --> B["List and standardize threat scenarios"]
    B --> C["Identify existing controls and evidence"]
    C --> D["Estimate impact, likelihood, confidence"]
    D --> E["Apply mandatory thresholds and priority tiers"]
    E --> F["Break ties and examine dependencies"]
    F --> G["Assign owners, requirements, controls, and tests"]
    G --> H["Verify, log findings, and assess residual risk"]
    H --> I["Approve decisions and monitor"]
    I -->|"New findings, changes, or evidence"| C
```

### Step 1 — Lock Scope and Methodology

Define features, environments, versions, asset inventory, users, partners, assessment window, and security objectives. Compare rankings directly only across scenarios using **the same method and compatible assessment scopes**. Record scoring scale version and urgent thresholds.

### Step 2 — Identify Threats Without Missing Data Paths

Follow each data flow and trust boundary; use STRIDE or equivalent prompts to surface behavior categories. List scenarios from intentional attacks, misconfigurations, human errors, and provider dependencies. Store IDs, discovery sources, assumptions, and harm paths. Never collapse "all APIs insecure" into a meaningless threat.

### Step 3 — Match Controls Against Exact Harm Paths

Ask: does the control **prevent, reduce impact, detect, or aid recovery** for which scenario? What evidence shows the control works?

- Disk encryption protects some stored-data theft scenarios, yet does not fix API authorization bugs.
- A WAF may throttle some traffic, yet does not replace backend object-level authorization.
- Having backups does not prove availability if recovery fails RTO/RPO.
- Audit logs support detection/investigation, yet do not automatically stop altering payout accounts.

Record `control_id`, owner, status (verified/partial/unverified/failed), and evidence scope.

### Step 4 — Score Impact, Likelihood, and Confidence Separately

Write **rationale** before or alongside numbers. State tenant count, data, principal types, required privileges, exposure, timeframe, and uncertain assumptions. For multi-dimensional impacts, state which rule selected the impact level.

### Step 5 — Apply Obligations and Lock Priority Tiers

Assign High/Medium/Low or P0–P3 per **approved internal rules**. If mandatory conditions are violated, evidence of active exploitation exists, or high-impact incidents occur, trigger emergency response/escalation **before** detailed ranking if needed.

### Step 6 — Break Ties and Select the Risk-Reduction Backlog

Two threats scoring 20 may still differ in execution order. Examine **irreversible consequences, current exploitability, certainty, control dependencies, blast radius, business deadlines, cost of delay**, and mandatory obligations. Document prioritization reasoning; never tweak numbers just to justify an opinion.

### Step 7 — Connect to Assurance and Finalize Decisions

For each prioritized threat, specify **risk owner, action owner, security requirement, control, test/assessment, evidence, and due date**. Post-verification, re-evaluate current residual risk, record open findings, approved risk acceptances, and re-ranking triggers.

## 7. Full Example: Ranking Table for a Multi-Tenant HR SaaS

**Learning context:** a multi-tenant HR system has an export API, payroll payout update feature, backup data, integration service accounts, and audit logs. This is a **hypothetical scenario**; scores and deadlines are illustrative for practice, not audit results of a real product.

### 7.1. Standardized Threat List

| ID | Threat Scenario and Prompted STRIDE Categories | Primary Objective/Consequence | Condition Worth Checking |
| --- | --- | --- | --- |
| **T-01** | Tenant A user calls export with tenant B ID and receives B's CSV (**Information Disclosure**). | Confidentiality: employee data across multiple organizations exposed. | Does endpoint verify object permissions or only token validity? |
| **T-02** | Unauthorized person bypasses approval to edit payroll payout account (**Tampering / Elevation of Privilege**). | Integrity: payroll payout directed to wrong recipient. | Are approval rules enforced server-side or only in UI? |
| **T-03** | Over-privileged service token is logged and used by unauthorized actors (**Information Disclosure / Spoofing**). | Confidentiality: reading out-of-scope profiles, wide exposure risk. | Are tokens redacted, logs access-controlled, privileges scoped? |
| **T-04** | New store backup fails to restore during payroll cutoff (**Denial of Service / operational failure**). | Availability: processing outage and recovery criteria unmet. | Have restore drills in an equivalent environment passed? |
| **T-05** | Audit events lack actor or tamper protection, unable to reconstruct salary edits (**Repudiation / Tampering**). | Traceability/integrity: insufficient investigation basis, weak accountability. | Are server-side logs protected from edit/delete? |
| **T-06** | Cache is not tenant-partitioned, potentially returning another tenant's results (**Information Disclosure**). | Confidentiality: indirect data exposure even when main endpoint enforces authz. | Do cache keys include tenant/user, appropriate TTL, and isolation tests? |

One threat can relate to more than one STRIDE category. Categories serve to **prompt verification paths**, not to add points or auto-rank.

### 7.2. Current Assessment (Hypothetical)

Suppose the team identified controls and evidence as follows:

| Threat | Impact | Likelihood | Score | Tier | Existing Evidence / Confidence |
| --- | ---: | ---: | ---: | --- | --- |
| **T-01** | 5 | 4 | **20** | High | Detail endpoint tests pass, export lacks cross-tenant tests: **low** for export. |
| **T-02** | 5 | 3 | **15** | High | RBAC exists; bypassing approval flow via API untested: **medium/low**. |
| **T-03** | 5 | 3 | **15** | High | Broad service IAM and log samples need review, inconclusive: **low**. |
| **T-04** | 5 | 3 | **15** | High | Backups run but new store restore untested: **low**. |
| **T-05** | 4 | 2 | **8** | Medium | Audits exist, log edit/delete permissions unchecked: **medium/low**. |
| **T-06** | 4 | 3 | **12** | Medium | Per-user cache on some routes, export unchecked: **low**. |

Scores reflect **current exposure under recorded assumptions**, without crediting unverified controls as sufficient reduction. `T-01` leads by score; `T-02`, `T-03`, and `T-04` tie and require examining timing and business urgency. `T-06`, though scoring 12, may still need early testing since it shares the same data-disclosure path as `T-01`.

### 7.3. Example Scenario Execution Order

| Execution Group | Scenario | Rationale for Priority | First Risk-Reduction Action |
| --- | --- | --- | --- |
| **Urgent if active leakage evidence exists** | Any of T-01/T-03/T-06 with unauthorized access to real data | Satisfies incident response criteria without waiting for scorecards. | Isolate exposure path, preserve evidence, determine impact. |
| **Priority 1** | T-01 | Very high confidentiality impact, unverified export path, multi-tenant scope. | Inspect export/list/download authorization; negative cross-tenant tests; restrict feature if needed. |
| **Priority 2** | T-02 | Wrong payout accounts carry hard-to-reverse financial consequences. | Enforce backend role and approval-state checks; test step-skipping flows. |
| **Priority 3** | T-04 | Approaching payroll cutoff amplifies outage impact. | Run restore drill against business-approved RTO/RPO criteria, prepare fallback plan. |
| **Priority 4** | T-03 | Service privileges and tokens/logs carry blast-radius risk; low evidence confidence. | Narrow IAM, sanitize logs, check log access, and test unauthorized permissions. |
| **Planned tracking and combined testing** | T-06, T-05 | Must ensure cache and audit paths support overall objectives. | Test tenant-partitioned cache keys; inspect events and audit protection. |

**This example order is not mandatory.** If right before payday a restore test fails with no fallback, `T-04` could become top priority. If a service token actually appears in a broadly readable log store, `T-03` needs immediate escalation and handling. Decisions must reflect **current evidence and conditions**, not stay frozen by initial ordering.

### 7.4. From Ranking to Testing Requirements

| Threat | Verifiable Requirement | Security Control | Assurance Evidence |
| --- | --- | --- | --- |
| T-01 | Every profile read/export API denies cross-tenant resources and unauthorized fields. | Backend tenant + object authorization, scoped responses. | Tests with tenant A token requesting B across detail/list/export/download, redacted responses and build. |
| T-02 | Only authorized roles with valid approval state can change payout details. | Action authorization, approval state machine, separation of duties. | Tests for unauthorized roles, skipped steps, and duplicate actions; outcome audits and reconciliation. |
| T-03 | Tokens/secrets never appear in logs; service accounts read only assigned resources. | Redaction, least-privilege IAM, rotation/revocation as needed, log access control. | Marker-data checks in logs/traces and over-privilege access tests on service accounts. |
| T-04 | Service/data recover within approved RTO/RPO criteria. | Backups, key management, runbooks, and restore drills. | Restore drill measuring duration/data loss, environment, conditions, results vs. criteria. |
| T-05 | Critical salary changes log actor, action, resource, outcome, timestamp; logs protected. | Server-side auditing, separated read/write rights, tamper controls. | Audit event tests and unauthorized edit/delete attempts, with scope limits. |
| T-06 | Cache never serves another tenant's/role's data regardless of similar URLs, IDs, or params. | Partitioned cache keys, pre-serve permission checks, suitable TTL. | Multi-tenant and multi-role tests covering cache hits/misses; response and key logic inspection. |

Each test must document **expected result, actual result, version, environment, timestamp, and verifier**. A "pass" on one endpoint does not prove all data paths are covered.

## 8. Tied Risks: Using Additional Tie-Breaking Criteria

Suppose `T-02`, `T-03`, and `T-04` all score 15. Do not invent arbitrary numbers to force a rank. Instead, create a **decision record**:

| Tie-Breaking Criterion | T-02: alter salary account | T-03: leaked service token | T-04: failed restore |
| --- | --- | --- | --- |
| **Standout consequence** | Wrong disbursement, potentially hard to recover. | Multi-system data exposure if token is misused. | Payroll payout disruption at a critical time. |
| **Condition increasing urgency** | Irreversible payment batch about to run. | Token already leaked or anomalous access seen. | Close to payroll cutoff; restore test failing. |
| **Missing evidence** | Backend approval-bypass test cases. | Effective permission scope, log locations, token usage signs. | Recovery drill results and data loss measure. |
| **Near-term action** | Block unauthorized edits, test transactions. | Narrow permissions, fix secrets/logs, monitor. | Run restore drill, prepare contingency plan. |

Discuss each criterion in context, recording approver and due date. **Tied items can remain equal-ranked**, while the backlog schedules non-dependent tasks in parallel. If missing information could flip a decision, prioritizing **evidence collection** may be the most urgent action.

## 9. Connecting Ranking to Security Assurance

In an assurance program, a threat ranking table is a **governed historical input**, not a conclusion that the system is secure. It must form the chain:

**Threat ID → Risk ID → Requirement ID → Control ID → Test/Audit ID → Evidence ID → Finding/Action ID → Residual risk → Decision.**

Concrete example:

```text
THREAT-T01: tenant A user downloads tenant B's CSV
  RISK-R01: cross-tenant disclosure of customer profile data
  REQ-AUTH-01: tenant- and resource-level authorization
  CTRL-AUTH-03: backend verifies permissions on export/download
  TEST-AUTH-09: token A requests B's data => denied
  EVIDENCE-E21: CI report, build, environment, redacted responses
  FINDING-F07: export lacks tenant check
  ACTION-A14: remediate and retest on deployed build
  DECISION-D04: owner evaluates residual risk, decides next steps
```

### 9.1. Separation of Responsibilities

| Activity | Primary Accountable Role | Completion Signal |
| --- | --- | --- |
| Identify and describe scenarios | Threat modeling team (SEC with ENG, OPS, and business). | Threat ID, data path, consequence, assumptions. |
| Score impact and prioritize within product scope | Authorized **Risk owner**, consulting SEC and engineering. | Justified score/tier, approver, date, and scope. |
| Implement controls | **Engineering/control owner** or Operations per scope. | Code/config, review, deployed version. |
| Test and verify controls | QA/security testing or appropriately assigned assessor. | Test report with results and limits; retest for findings. |
| Accept residual risk or escalate | **Risk owner/delegated authority** per thresholds. | Decision, timeframe, exceptions, and monitoring conditions. |

Control authors do not automatically become risk acceptors; test runners do not automatically hold release approval authority. Where independence is required, arrange sufficiently independent reviews/checks or compensating controls.

### 9.2. Using Rankings to Select Verification Depth

- High threats or unacceptable-consequence threats need **more negative tests, testing of equivalent paths, design reviews, and deployment evidence**.
- Threats with **low confidence** need assumption-verification activities (inspecting IAM, configs, exposure surface, real data) even if initial scores are not highest.
- Operational threats need **drills, config observation, and operational metrics** alongside application testing.
- Appropriately accepted threats still require **monitoring, expiration dates, and reassessment triggers**.

Ranking does not permit skipping mandatory baseline requirements on low-ranked items. Assessment scope must cover applicable conditions and identified contractual or legal constraints.

## 10. Change Management: When Must Threats Be Re-Ranked?

Old rankings lose validity when harm conditions change. Re-rank on an **approved cadence** and **immediately upon significant events**:

| Event | Potential Change to Threat | Evidence to Update |
| --- | --- | --- |
| Adding endpoints, data flows, tenants, or providers | New harm paths and data scopes exist. | Architecture diagrams, asset inventory, new endpoint tests. |
| Negative test fails | Control fails on a specific path. | Findings, redacted requests/responses, build and environment. |
| Control deployed and retest passes | Likelihood may drop within proven scope. | Test reports, actual policies/configs, verifier. |
| Token leak or unauthorized access incident discovered | May increase likelihood, trigger urgent conditions. | Incident timeline, impact scope, isolation measures. |
| Changing backup or IAM provider | Old evidence may no longer be representative. | Restore drills, permission policies, and new checks. |
| Approaching special business window | Impact of disruption/error may rise. | BIA, business calendar, and priority decisions. |
| Changing scoring methodology | New scores no longer directly comparable to old ones. | Scale version and conversion notes. |

### 10.1. Example of Current Risk Dropping After Retest

For `T-01`, the team proposes an authorization fix and tests:

| Milestone | Current Residual | Target Residual | Evidence / Decision |
| --- | --- | --- | --- |
| **Before fix** | 5×4 = **20** | 5×2 = 10 | Finding that export can leak cross-tenant, control missing. |
| **Code merged, not retested** | **20** per current assessment | **10** | Insufficient behavioral evidence to lower current level. |
| **Retest passed on target build** | Can re-evaluate, e.g., 5×2 = **10**, if scope fits | 10 or update per plan | Export/list/download tests, permission checks, build evidence; note remaining limits. |
| **New export API added** | **Re-evaluate**, do not assume 10 persists | Updated | Threat model and additional tests for the new path. |

Do not equate "merged" with "effectively protected." Conversely, passing tests does not mean threat equals 0. New values must be reviewed by the **risk owner or authorized assessor**, recording rationale, confidence, and verification scope.

### 10.2. Distinguishing Real Changes from Methodology Changes

Record change reasons such as:

- `THREAT_PATH`: harm path appeared or disappeared.
- `CONTROL_EFFECTIVENESS`: tests/audits proved control effective or failed.
- `BUSINESS_IMPACT`: data scope, business timing, or consequences changed.
- `EVIDENCE_CONFIDENCE`: new info disproved or reinforced assumptions.
- `SCORING_METHOD`: scale definitions and thresholds changed.

If the methodology changes, retain **before and after versions**; never claim the system is safer merely because a number dropped under a different scale.

## 11. Sample Auditable Threat Ranking Record

Below is an **illustrative YAML template**, not a mandatory schema. Fields are chosen for traceability from threats to security assurance; IDs and scores are examples.

```yaml
threat_id: "THREAT-T01"
title: "Cross-tenant access via export API"
model_ref: "TM-HR-SaaS-v3"
scope:
  service: "HR SaaS"
  environment: "production"
  asset_refs: ["ASSET-HR-PROFILES"]
  trust_boundary: "Authenticated user -> backend export -> object storage"
scenario:
  actor: "Authenticated tenant A user"
  action: "Changes resource ID to request tenant B's data"
  weakness: "Incomplete object-level authorization checks"
  consequence: "Unauthorized disclosure of HR profiles"
  security_objectives: ["confidentiality"]
  stride_categories: ["Information Disclosure"]
ranking:
  method: "ImpactLikelihood-5x5-v1"
  assessed_at: "2026-11-28"
  assessment_window: "12 months"
  inherent: {impact: 5, likelihood: 4, score: 20}
  current_residual: {impact: 5, likelihood: 4, score: 20}
  target_residual: {impact: 5, likelihood: 2, score: 10}
  priority: "high"
  confidence: "low"
  rationale: "Export lacks cross-tenant tests; detail tests lack sufficient scope"
  mandatory_conditions: []
controls:
  - id: "CTRL-AUTH-03"
    status: "implemented_unverified"
    evidence_refs: ["TEST-DETAIL-21"]
assurance:
  risk_ref: "RISK-R01"
  requirement_refs: ["REQ-AUTH-01"]
  test_refs: ["TEST-AUTH-09"]
  finding_refs: ["FINDING-F07"]
treatment:
  decision: "mitigate"
  risk_owner_role: "Product risk owner"
  action_owner_role: "Engineering lead"
  actions: ["Fix export authorization", "Test list/export/download"]
  acceptance_criteria: "Token A cannot view B's data across defined paths"
  verifier_role: "Security QA"
review:
  next_review: "Per approved schedule"
  triggers: ["Retest", "New export API", "Finding or incident"]
  decision_ref: "DECISION-D04"
```

**Notes when applying:** `target_residual` is not the current risk level. `confidence` is low due to insufficient evidence for export; to protect production, verify the corresponding deployment environment. Real records need **named accountable individuals**, trackable deadlines, record-read authorization policies, and history of all score/decision changes. Never embed tokens, real customer data, or unnecessary exploit details into broadly distributed documents.

## 12. Ranking Data Quality and Common Mistakes

| Mistake | Consequence | Better Practice |
| --- | --- | --- |
| Scoring threats solely from STRIDE names ("DoS is always Critical"). | Ignores assets, context, and consequences. | Write concrete scenarios, score by scope. |
| Using a vulnerability's CVSS as the entire system's risk/threat score. | Confuses technical severity with business impact and harm paths. | Use CVSS as an input, assess threats and risks separately. |
| Failing to distinguish inherent/current/target. | Sees a proposed fix and drops the score before verification. | Keep all three fields and require evidence for current. |
| Evaluating ease of exploit alone while ignoring impact. | Trivial low-impact bugs crowd out major data-loss risks. | Assess impact, likelihood, and special thresholds. |
| Mistaking "no incidents" for low likelihood. | Depends on logs/monitoring that may be missing. | Assess detection capability, confidence, and untested paths. |
| Assigning overly precise scores without explanation. | Numbers create false objectivity. | Define scales, document assumptions, calibrate review teams. |
| High threat count drops because rows were dropped from scope. | Prettier dashboard while risk remains. | Record assets/scope, history, and closure rationale. |
| Ignoring dependencies. | Fixing one endpoint while overlooking caches or service tokens. | Link attack paths, shared controls, and corresponding tests. |
| Letting numeric scores override urgent conditions. | Real incidents delayed by a "Medium" score. | Apply mandatory/incident rules outside scoring. |
| Lacking owners and post-remediation evidence. | Nobody confirms risk dropped. | Assign risk owner, control owner, verifier, and evidence IDs. |
| Failing to re-rank after changes. | Old results no longer reflect the system. | Tie triggers to releases, audits, incidents, and review cycles. |
| Sharing threat records containing production secrets. | Threat model becomes a data leak source. | Redact data, control access, use evidence refs. |

## 13. Advanced Practice: Adjusting Rankings Ahead of Payroll

Suppose three days remain before payroll:

1. **T-04:** restore drill for the new store fails; observed recovery time exceeds what the business tolerates. Outage risk at payroll cutoff increases.
2. **T-01:** after fixing authorization, QA passed cross-tenant tests in staging, yet production uses a different gateway policy.
3. **T-03:** a test log shows a token-like trace; whether the token is active or who can read it is not yet determined.

**Evidence-based approach:**

- **T-04:** re-evaluate impact within the exact business window; if recovery currently fails requirements, risk owner and operations trigger exposure reduction/escalation. Re-drill against approved criteria before concluding it is addressed.
- **T-01:** do not lower production's current residual based solely on staging; require policy reconciliation/testing on the proper deployment path. Consider restricting export until sufficient evidence exists.
- **T-03:** verify whether it is a real secret, who can view logs, token permissions, and signs of misuse. If an active token is confirmed leaked, execute revocation/rotation and investigate per appropriate playbook.

The first actions may be **verifying a critical fact or immediately reducing exposure**, even before finalizing new scores. A ranking table is useful when it helps decision-makers see where uncertainty remains and who is accountable for clarifying it.

## 14. Self-Practice Exercise

**Scenario:** A multi-clinic appointment scheduling platform has APIs for patients, receptionists, doctors, payment partners, and a centralized log store. The app recently added schedule list export, changed backup providers, and opened a partner integration API. Initially there are six threats: cross-clinic patient record access, unauthorized appointment modification, service account spoofing, peak-hour scheduling outage, logs exposing patient info, and inability to audit who canceled an appointment.

Do the following:

1. Draw a minimal data flow covering client, gateway, services, database, backups, logs, and partners; mark trust boundaries.
2. Write all six threat scenarios following source → action/condition → asset → objective → consequence, not merely STRIDE names.
3. Define 1–5 impact/likelihood scales, assessment window, priority thresholds, and non-score mandatory escalation cases.
4. Build a threat ranking table with scores, confidence, owners, and **at least one piece of evidence to collect** per scenario.
5. Choose three threats to handle early, explaining tie-breaking rationale and impact of peak hospital hours.
6. For each prioritized threat, link `risk_id`, `requirement_id`, `control_id`, negative tests/drills, expected evidence, and verifier.
7. Suppose one control is merged yet untested: state accurate current and target residual values; describe conditions to change current.
8. Suppose a new finding proves an API returns cross-hospital data: explain ranking, urgent actions, decision authority, and how to update records.

**Completion criteria:** others can trace why one threat ranks ahead of another, the scoring basis, where evidence is lacking, verification requirements, owners, and next decisions. The table must allow **re-ranking when new information arrives**, never assuming results are static.

## 15. Self-Check Questions

**1. If two threats both belong to Information Disclosure, must they have the same priority?**  
No. STRIDE categorizes how harm occurs; priority depends on assets, scope, consequences, likelihood, and control effectiveness.

**2. Does a library's CVSS 9.8 score automatically make all related threats "Critical"?**  
No. Vulnerability severity is one input. Determine whether the library is present and exposed in a harm path, which data is impacted, controls, and real consequences.

**3. Is "no vulnerabilities found" enough to score likelihood as 1?**  
No. Consider test scope, monitoring capability, environment, and unverified assumptions.

**4. When code is fixed and merged without testing, should current residual drop immediately?**  
Not automatically. Record target residual and pending verification status; adjust current when appropriate evidence confirms effectiveness in the relevant scope.

**5. Can a threat scoring 12 be handled before a threat scoring 20?**  
Yes, if there are mandatory obligations, an active incident, a business window, remediation dependencies, or other hazardous conditions. Record rationale and decision-maker.

**6. Why keep a version of the scoring methodology?**  
To distinguish real changes in threats from changes in scales or scope; otherwise, comparing two periods can mislead.

**7. When can a threat ranking be considered complete?**  
A ranking cycle is documentation-complete when it has scope, standardized scenarios, scoring rationale, controls and evidence, current risk conclusions, owners, decisions, and reassessment triggers. That does not mean the system has been fully verified across all data paths.

## 16. Key Takeaways

**Threat ranking is a scenario- and evidence-based prioritization decision.** Identify threats using data flow models and prompts like STRIDE, then evaluate **impact, likelihood, control effectiveness, confidence, mandatory obligations, and business conditions**. Numeric scores help order items relatively yet never replace decision authority or incident response.

In **SECURITY_SECURITY_ASSURANCE**, rankings have value only when traceable across **threat → risk → requirement → control → test/audit → evidence → finding/action → residual risk → decision**. When the system changes or new evidence arrives, re-evaluate and record the rationale. This enables security teams to explain what to handle first, prove implemented measures work, and sustain continuous assurance across development, release, and operations.
