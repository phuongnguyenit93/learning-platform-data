# Risk Register: An Evidence-Backed Security Risk Register

## 1. What Is a Risk Register and What Decisions Does It Support?

A **risk register** is a structured catalog recording **risk scenarios** against an organization's objectives, along with assessment results, owners, existing controls, treatment plans, evidence, and tracking status. In information security, every entry should explain: *What could happen? Which assets and security objectives are affected? Why could that happen? Which controls are currently verified effective? Who is accountable for decisions, and when must it be reassessed?*

In the **Risk Management** chapter, the risk register bridges risk identification and accountable decisions. For the **SECURITY_SECURITY_ASSURANCE** module, the requirement runs deeper: the register must support **evidence-based evaluation that systems meet security objectives**, across the chain *risk → requirement → security controls → testing → audit → findings → remediation and re-verification*. It forms part of continuous security assurance across design, development, and operations.

A table reading only "SQL injection – High – Fixing" does not make a good risk register: it lacks asset context, consequences, owner, rating rationale, existing controls, and verification criteria proving risk dropped. Conversely, a spreadsheet with a hundred columns that nobody updates fails to drive decisions either.

**After this lesson, learners will be able to:**

1. Distinguish a risk register from a vulnerability list, findings, incidents, and work backlogs.
2. Write concrete risk scenarios tied to confidentiality, integrity, availability, or relevant security objectives.
3. Build records with owners, risk ratings, controls, and traceable evidence.
4. Evaluate inherent risk, current residual risk, and target residual risk without equating plans with outcomes.
5. Manage treatment decisions, exceptions, retesting, and the risk register update lifecycle.

## 2. Where Does the Risk Register Sit in the Security Workflow?

A security risk is typically described via **threat source or event**, **weakness/opportunity condition**, **affected asset or process**, and **consequences to objectives**. The register captures **harmful scenarios and governance decisions**; it does not replace testing or incident handling activities.

| Record Type | What Does It Record? | Example | Relationship to Risk Register |
| --- | --- | --- | --- |
| **Asset/data inventory** | Assets, data classification, owners, data flows. | Profile export API, backup store, payroll table. | Identifies what needs protection and impact scope. |
| **Threat model** | How the system can be attacked or misused, trust boundaries. | Altering URL ID could read another tenant's profile. | Supplies source scenarios for risk entries. |
| **Risk register** | Risk scenarios, impact/likelihood ratings, controls, owners, plans, and decisions. | R-001: cross-tenant read exposes customer data. | Focuses prioritization, treatment, and risk tracking. |
| **Vulnerability/finding register** | Observed weaknesses, detection evidence, fix/retest status. | F-127: export endpoint missing tenant check. | A finding may link to one or more risks; not every risk needs a finding. |
| **Incident register** | Occurred events, timelines, impacts, response, lessons learned. | Unauthorized data access detected on specific date. | Can raise risk ratings, trigger response, and alter controls. |
| **Control/test catalog** | Safeguards, requirements, test cases, and results. | AUTH-02; test with tenant A token reading B resource must fail. | Provides evidence evaluating control effectiveness. |
| **Remediation backlog** | Concrete tasks, assignees, due dates, deployment results. | Fix export authz and add regression tests. | Executes selected treatment; one risk may have multiple actions. |

**Do not split one bug into duplicate risk entries merely to inflate counts.** One risk scenario can link to many findings, controls, and actions. Conversely, the same misconfiguration can create distinct consequences worth managing separately when owners or treatments differ.

### 2.1. Example: Difference Between Risk and Finding

- **Risk R-001:** a tenant A subject can view tenant B HR data via the export API; consequence is widespread HR profile disclosure.
- **Finding F-127:** testing observed `GET /api/exports/{id}` does not verify the object's tenant.
- **Action ACT-09:** fix object-level authorization in the API and add cross-tenant tests across export, list, and download endpoints.
- **Evidence E-55:** post-fix test results with build, environment, timestamp, and masked response payloads.

A finding can close once fixed and verified, yet **R-001 may persist** if other export routes or over-privileged service accounts pose similar threats. The risk register must enable assessing residual risk after inspecting all related paths.

## 3. Essential Fields in a Risk Record

A simple register can live in a spreadsheet, GRC platform, or issue tracker. **Structure and traceability matter far more than the tool name.** Each field below resolves a specific decision or verification question.

### 3.1. Identification, Scope, and Consequences

| Field | Content and Purpose | Example |
| --- | --- | --- |
| **Risk ID** | Stable, unique identifier, never reused upon closure or status change. | `SEC-R-001` |
| **Short title** | Clear phrasing of the risk event. | "Cross-tenant profile exposure via export API." |
| **Scenario description** | Source/condition → event → asset → consequence. | Authenticated user alters ID and downloads another tenant's profile. |
| **Scope** | Affected product, version, environment, tenant, feature, data flows. | HR SaaS, export API, production environment. |
| **Assets/data** | Assets and classification; reference asset inventory. | HR profiles, payroll accounts – confidential. |
| **Affected objectives** | Confidentiality, integrity, availability, traceability, or other relevant goals. | Confidentiality; possibly privacy as well. |
| **Business consequences** | Who is impacted, loss scope, conditions that could amplify harm. | Exposure of other customers' data; contractual duties and incident handling. |
| **Identification source** | Threat model, test, audit, incident, design change, or alert. | Threat model TM-04 and test F-127. |

### 3.2. Risk Assessment and Controls

| Field | Meaning |
| --- | --- |
| **Assessment methodology/version** | Impact and likelihood scales, threshold definitions, approved prioritization rules. |
| **Inherent risk** | Scenario risk before accounting for controls in assessment scope; state assumptions clearly. |
| **Existing controls** | Control IDs, owners, deployment scope, technical limitations. |
| **Control effectiveness** | Verified effective, unverified, or failed; bound to evidence. |
| **Current/residual risk** | Remaining risk in **current state**, after controls confirmed active. |
| **Target residual risk** | **Expected** risk level after incomplete measures; never substitute for current risk. |
| **Assessment confidence** | Confidence level and unverified assumptions. |
| **Risk priority** | Priority tier per thresholds and mandatory/urgent triggers; not solely score math. |

### 3.3. Accountability, Treatment, and History

| Field | Meaning |
| --- | --- |
| **Risk owner** | Person accountable for the risk and treatment options within authority. |
| **Control owner** | Person accountable for maintaining specific control effectiveness; may differ from risk owner. |
| **Treatment decision** | Mitigate, avoid, share/transfer partially, or accept within allowed limits. |
| **Action owner and deadline** | Person directly executing risk-reduction tasks, due dates, and dependencies. |
| **Acceptance authority** | Role/person authorized to approve residual risk, approval evidence, validity period, conditions. |
| **Status** | Treatment/monitoring state; requires clear state transition rules. |
| **Evidence references** | Identifier links to tests, configs, audits, drills, findings, and decision records. |
| **Last assessed / next review** | Most recent assessment date, review deadline, and reassessment triggers. |
| **History** | Changes in scores, controls, decisions, approvers, and update rationale. |

Assign **a named or specific risk owner** rather than an anonymous group alias. In outsourced models, technical tasks can be delegated to vendors, yet the organization must still designate who internally owns decisions and oversees contractual duties.

## 4. Writing Analyzable Risk Scenarios

### 4.1. Suggested Structure

A strong description typically follows:

> **Because** [threat source/event/condition] **can exploit** [weakness or impact path] **on** [asset, function, and scope], **leading to** [loss of security objective] **and causing** [specific business consequence].

Weak example: "Insecure API." Evaluable example:

> "An authenticated tenant A user can alter the profile ID in an export request if the API lacks object-level authorization checks, leading to downloading tenant B's HR profiles and exposing customer PII."

This scenario lets teams **verify the weakness**, identify data, evaluate consequences, pinpoint security controls, and write negative tests. Clarify further conditions such as whether tenant ID comes from a verified token or a client-supplied parameter.

### 4.2. Risk Scenarios Are Not Only Malicious Attacks

The risk register must cover operational errors, human mistakes, external dependencies, and business conditions:

- **Confidentiality:** database snapshot shared with wrong permissions; logs capturing tokens; CSV accidentally published.
- **Integrity:** sync job overwriting amounts; under-privileged user modifying beneficiary account.
- **Availability:** backups failing restore during cluster outage; single-vendor dependency lacking fallback.
- **Traceability:** audit system dropping approval events, making change origin impossible to reconstruct.
- **Privacy:** data exported externally beyond permitted scope and purpose.

An entry reading only "High" without describing events and consequences cannot guide prioritization, owner assignment, or testing.

### 4.3. Distinguishing Risk, Cause, and Symptom

| Concept | Example | Role in Record |
| --- | --- | --- |
| **Weakness/condition** | API authenticates caller but omits tenant check. | Explains how scenario happens; can become a finding. |
| **Risk event** | User from another tenant retrieves unauthorized profile. | The event whose likelihood is evaluated. |
| **Consequence** | Payroll exposure, customer impact, contractual duties. | Basis for scoring impact. |
| **Control** | Backend tenant and object-level authorization checks. | Mechanism reducing likelihood or impact if effective. |
| **Evidence** | Cross-tenant test on exact deployed build showing denied requests. | Proves control works within tested scope. |

For risks carrying multiple consequences, mention both confidentiality and integrity while clarifying the **primary harm path**, impact criteria, and owner. If consequences require different treatments or authorities, consider splitting into linked records to avoid ambiguous single scores.

## 5. Assessing Risk Levels Consistently

### 5.1. Impact and Likelihood

A **semi-quantitative learning approach** uses 1–5 scales for impact and likelihood. Each organization must define levels around its assets, customers, safety, legal duties, losses, outages, and risk appetite.

| Score | Illustrative Impact | Illustrative Likelihood |
| ---: | --- | --- |
| **1** | Negligible; narrow impact and easy recovery. | Very unlikely in assessment context. |
| **2** | Minor; limited impact on process or small group. | Unlikely, requires multiple unfavorable conditions for actor. |
| **3** | Significant; business impact or one customer cohort. | Plausible under reasonable conditions. |
| **4** | Major; impacts many customers, finances, operations, or duties. | Likely due to exposure surface and clear exploit path. |
| **5** | Severe; widespread, prolonged, or hard-to-reverse consequences. | Very likely / frequent matching signals appearing. |

Likelihood must specify **timeframe and scope**: "likelihood over 12 months in production" is clearer than "high likelihood." Do not equate probability of a weakness existing with probability of consequential harm; evaluate the full path from event to loss.

### 5.2. Reference Scoring Method

Simple multiplication can be used:

```text
Risk score = Impact score × Likelihood score

Example: impact 5 × likelihood 4 = 20 (scale 1–25)
```

With a 1–5 scale, an **illustrative** grouping rule is:

| Reference Score | Illustrative Tier | Typical Action |
| ---: | --- | --- |
| **15–25** | High | Prioritize treatment, control exposure, and escalate to governance decisions. |
| **8–14** | Medium | Remediate within SLA and verify existing controls. |
| **1–7** | Low | Monitor and handle per risk acceptance policy. |

**These thresholds and multiplication are not universal risk formulas.** Score 20 does not mean 20% loss probability, nor automatically double the risk of score 10. Scales 1–5 are ordinal; multiplying aids discussion and relative ordering without delivering statistical precision. Impact–likelihood matrices or quantitative analysis may be used when needed, provided they are consistently defined and approved.

Beyond raw scores, define **special priority rules** for active incidents, human safety risks, unmet mandatory duties, or intolerable consequences; never let a low score automatically waive treatment duties.

### 5.3. Inherent, Current/Residual, and Target Residual Risk

Three distinct levels must be tracked separately:

1. **Inherent risk:** estimated in the scenario **without controls** per stated scope and assumptions, showing baseline exposure.
2. **Current residual risk:** estimated after **existing controls with effectiveness evidence**. If controls are unverified, record low confidence and do not lower scores automatically.
3. **Target residual risk:** expected level after **proposed controls**, purely for planning. Update current risk only once deployed and retested.

**Example:** R-001 has inherent impact 5, likelihood 4 → **20**. After backend applies object-level checks, QA runs cross-tenant tests across all in-scope endpoints and confirms on the deployed build, the team estimates likelihood drops to 2 → current residual **10** (impact remains 5). Testing does not erase similar bugs on untested paths; scope and confidence must still be stated.

If a fix is only **proposed** and tests have not run, record target residual **10**, while **current residual stays at its current assessment**. Never mark a risk "reduced" from a ticket in "In progress."

### 5.4. Evaluating Controls and Evidence Quality

A control may sit in one of these states:

| Effectiveness Status | Meaning | How to Handle in Risk Scoring |
| --- | --- | --- |
| **Verified effective** | Sufficient appropriate evidence covering scope, time, and results. | Can justify adjusting current residual. |
| **Implemented, unverified** | Config/code visible, yet runtime behavior unproven. | Not sufficient evidence; reflect uncertainty and test plan. |
| **Partially effective** | Protects only certain data paths, roles, or cases. | Score according to real scope; list open gaps. |
| **Failed/ineffective** | Tests, incidents, or audits show control fails requirements. | Update risk level, trigger remediation, do not treat as risk-reducing. |
| **Unknown** | No data or undetermined. | Record evidence gap, verification owner, and deadline. |

Example: "Database encryption enabled" helps certain stolen-disk scenarios, yet **does not directly lower the risk of an API returning data to unauthorized users**. Effectiveness reduces scores only when addressing the exact scenario.

### 5.5. Confidence and Sensitivity to Assumptions

Every assessment should record **information sources, assumptions, confidence, and conditions changing the rating**. If two experts score likelihood 2 and 4 over uncertainty about whether an API is Internet-accessible, check network configs and auth requirements instead of averaging to 3. For major decisions, run sensitivity checks: "If likelihood were 4 instead of 2, would priority or release decisions change?"

"No incidents in logs" does not prove low risk if logging is off or detection rules are missing.

## 6. End-to-End Example: Risk Register for a Multi-Tenant HR SaaS

Suppose a platform stores HR profiles and payroll details for multiple clients, featuring profile APIs, CSV export, payroll disbursement jobs, logging, and backups. Business owners alongside security, engineering, QA, and SRE evaluate the scenarios below.

Scores are **pedagogical assumptions** illustrating register entries, not a real product evaluation. Scope, evidence, and thresholds require approval by a real enterprise.

| Risk ID | Objective and Scenario | Inherent I×L | Existing Controls, Status | Current Residual | Risk Owner |
| --- | --- | ---: | --- | ---: | --- |
| **R-001** | **Confidentiality:** tenant A user calls export API to fetch tenant B profiles. | 5×4 = **20** | Tenant/object checks on some APIs; export path unverified. | **20**, insufficient evidence to reduce | PO for customer data |
| **R-002** | **Integrity:** unauthorized user alters payroll account before approval. | 5×3 = **15** | Role-based permissions exist, untested on recipient edits. | **15**, control unverified | Payment process owner |
| **R-003** | **Availability:** backups fail restore when DB fails during payroll run. | 5×3 = **15** | Automated backups exist, no adequate restore drills. | **15**, insufficient evidence | Payroll service owner |
| **R-004** | **Confidentiality:** integration service logs capture full sensitive HR data. | 4×4 = **16** | Partial log field filtering; new integration flow unchecked. | **16**, insufficient evidence | Integration owner |
| **R-005** | **Traceability/integrity:** cannot tell who approved salary changes because audit lacks identity. | 4×3 = **12** | Audit events exist but miss mandatory fields. | **12**, non-compliant | Approval workflow owner |

Never sum 20 + 15 + 15 + 16 + 12 into a "total product risk" because ordinal scales and consequences correlate. To rank priorities, evaluate severity tiers, non-negotiable constraints, and shared failure modes. An identity-mechanism failure could simultaneously affect R-001, R-002, and R-005.

### 6.1. Linking Risks to Requirements, Controls, and Evidence

| Risk ID | Verifiable Requirement | Control to Enforce/Check | Acceptable Evidence |
| --- | --- | --- | --- |
| R-001 | No tenant A user can read tenant B profiles via detail, list, export, or download. | Backend tenant & object authorization, output field checks. | Cross-tenant negative tests per endpoint, build/env results; masked test responses. |
| R-002 | Only authorized roles may edit payroll accounts; edits require approval flow. | API authorization, approval state checks, separation of duties. | Unauthorized role tests, approval-bypass tests, transaction consistency and audit checks. |
| R-003 | Recover service and data within business-approved RTO/RPO targets. | Backups, key management, restore procedures, monitoring, and drills. | Drill report with measured times, observed data loss, environment conditions. |
| R-004 | Logs contain no sensitive data beyond investigative need, even on errors. | Redaction/masking, restricted log access, retention policy. | Synthetic tagged transactions, log/trace search results, and read-access configs. |
| R-005 | All critical changes/approvals emit audits with actor, action, resource, outcome, timestamp. | Server-side audit events, tamper-evident storage per policy. | Approval execution + audit reconciliation tests, tamper tests, permission limit checks. |

### 6.2. A Controlled Reassessment Progression

Suppose R-001 has finding F-127 and action ACT-09:

1. **Before fix:** current residual **20**, because the export path can return cross-tenant data and no tests prove otherwise.
2. **Fix merged, untested:** mark `ACT-09 = Implemented, pending verification`. Current residual **is not lowered automatically**; target residual can note **10** assuming the control works.
3. **QA retest:** use two test tenants, multiple roles, list/export/download; all mandatory cases pass on the release-candidate build.
4. **Post-deploy verification:** assessor updates current residual to **10**, stating "impact 5, likelihood 2 due to verified access paths," attaches evidence, and notes any untested scopes.
5. **Next decision:** if product acceptance thresholds require treating level 10 further, the risk owner opens follow-up actions; if acceptable, record authority, validity period, and monitoring conditions.
6. **Ongoing monitoring:** adding a new export endpoint or finding a new BOLA bug triggers reassessment, even if the prior record was accepted.

**Key takeaway:** QA reporting "tests passed" confirms tested cases, **not risk approval on behalf of the risk owner**. Approvers must weigh test scope, assumptions, residual risk, and obligations.

## 7. Actionable Risk Register Record Template

Below is an **illustrative YAML template** for a complete record. This is descriptive data, not a mandatory GRC tool schema. IDs, dates, roles, scores, and evidence paths are hypothetical. Never enter real PII or production secrets into examples.

```yaml
risk_id: "SEC-R-001"
title: "Cross-tenant profile exposure via export API"
scope:
  service: "HR SaaS"
  environment: "production"
  feature: "profile export"
  asset_refs: ["ASSET-EMPLOYEE-PROFILES"]
  security_objectives: ["confidentiality"]
scenario:
  cause: "API missing object and tenant authorization checks"
  event: "Tenant A user downloads Tenant B profiles"
  consequence: "Unauthorized disclosure of HR records"
  source_refs: ["THREAT-TM-04", "FINDING-F-127"]
assessment:
  method: "ImpactLikelihood-5x5-v1"
  assessment_period: "12 months"
  last_assessed: "2026-11-28"
  inherent:
    impact: 5
    likelihood: 4
    score: 20
  current_residual:
    impact: 5
    likelihood: 4
    score: 20
    confidence: "medium"
    reason: "Export path authorization unverified"
  target_residual:
    impact: 5
    likelihood: 2
    score: 10
    condition: "Reassess only after fix and passing retest"
  priority: "high"
controls:
  - id: "CTRL-AUTH-02"
    owner_role: "Engineering lead"
    status: "partially_effective"
    evidence_refs: ["TEST-AUTH-DETAIL-41"]
  - id: "CTRL-AUTH-EXPORT"
    owner_role: "Engineering lead"
    status: "unverified"
    evidence_refs: []
treatment:
  decision: "mitigate"
  risk_owner_role: "HR Data Product Owner"
  actions:
    - id: "ACT-09"
      action_owner_role: "Backend lead"
      task: "Enforce tenant/object checks on export, list, download"
      due_date: "2026-12-15"
      completion_criteria: "Cross-tenant tests pass on deployed build"
      status: "in_progress"
      evidence_required: ["Test report", "Release verification"]
  acceptance:
    approved: false
    authority_role: "Risk owner within delegated scope"
review:
  next_review: "2026-12-16"
  event_triggers: ["Retest results", "New export API", "Related incident"]
  change_history_refs: ["RISK-CHANGELOG-SEC-R-001"]
```

Key notes:

- `current_residual` remains 20 while export control effectiveness is unproven; `target_residual` is merely a forecast.
- `risk_owner_role` owns governance; `action_owner_role` executes fixes; `control.owner_role` maintains controls.
- `evidence_refs` points to appropriate evidence stores—never embed tokens, passwords, or customer data.
- `next_review` and `event_triggers` prevent records from going stale after tickets close.
- `assessment.method` ensures reviewers know which rubric version generated the scores.

In real systems, add identities of **individuals holding roles**, record access permissions, change logs, approval statuses, and links to deployments; never reuse these illustrative dates as universal project deadlines.

## 8. Risk Register Management Lifecycle

```mermaid
flowchart TD
    A["Identify scenarios from assets, threat models, tests, audits, incidents"] --> B["Standardize record, owner, and scope"]
    B --> C["Assess impact, likelihood, and confidence"]
    C --> D["Reconcile existing controls and evidence"]
    D --> E["Score current residual and treatment priority"]
    E --> F{"Decision per authority"}
    F -->|"Mitigate/Avoid/Share"| G["Assign action, deadline, acceptance criteria"]
    F -->|"Accept within limits"| H["Record approval, expiry, and monitoring"]
    G --> I["Implement, test, and verify"]
    I --> J["Assess residual risk post-verification"]
    H --> K["Monitor and review periodically"]
    J --> K
    K --> L{"Change, incident, or new evidence?"}
    L -->|"Yes"| C
    L -->|"No"| K
```

### 8.1. Identify and Record

Risks can emerge from threat modeling, architecture reviews, code reviews, security testing, audits, incident data, vendor reviews, or business changes. Reporters create a clear description, cite sources, and propose an owner—without waiting for a perfect scoring formula before logging.

Check for duplicates: the same scenario, asset, and consequence can link new findings to an existing record. If a new risk has a **different scope/owner/decision**, create a separate record and note dependencies.

### 8.2. Validate and Analyze

The risk owner, security specialists, and technical owners reconcile:

1. Which assets, data paths, and security objectives are impacted?
2. What preconditions does the scenario require; what evidence exists for them?
3. Who bears the impact and over what timeframe?
4. Which controls genuinely reduce the harm path; have they been tested, where, and when?
5. Which parts of the assessment remain uncertain?
6. Are there mandatory obligations, intolerable impacts, or urgent conditions?

Then record scores, priority, rationale, and accountable individuals. **"Assessed" does not mean "treated."**

### 8.3. Select Treatment

| Option | Meaning | Example | Conditions to Record |
| --- | --- | --- | --- |
| **Mitigate** | Design or strengthen controls to reduce likelihood/impact. | Add export authorization and negative tests. | Action owner, deadline, requirements, retest evidence, target residual risk. |
| **Avoid** | Halt or alter the activity generating the scenario. | Temporarily disable export endpoint lacking proper authz. | Authorized decision and evidence the exposure path closed. |
| **Share/transfer** | Share certain consequences or duties via contract/insurance/partner. | Vendor recovery support contract and SLAs. | Specific obligations, capability evidence, retained organizational duties. |
| **Accept** | Authorized retention of residual risk within permitted limits. | Accept minor outage chance with proper monitoring. | Approver, rationale, threshold, timeframe, reassessment triggers. |

**Never use "accept" to legitimize violating laws, contracts, or mandatory requirements.** If a risk exceeds the risk owner's authority or permitted conditions, escalate or reduce exposure per workflow.

### 8.4. Implement, Verify, and Update

The risk register should link to work-tracker actions, yet must never rely solely on `Done`. Confirm:

- Controls are deployed in the exact **version and environment** evaluated.
- Tests or drills cover the original harm conditions and sibling paths.
- Outputs meet approved criteria; no new leaks appear in logs, exports, backups, or observability tools.
- Verifiers are suitably assigned; for major risks, consider independence from implementers.
- Reassess **current residual** from new evidence and update confidence.
- Remaining decisions (further reduction or acceptance) have accountable owners and authority.

### 8.5. Monitor, Review, and Preserve History

Record policy-based review cycles and **event-driven triggers**—such as adding data-processing partners, changing privileged access, opening new endpoints, altering architecture, new findings, or failed tests. Preserve score and decision histories so readers understand why risk rose or fell.

A risk can move to **Closed/Retired** when the underlying activity/asset ceases to exist, or the scenario is eliminated with sufficient evidence per organizational closure rules. **Accepted and monitored** should generally not be equated with "risk no longer exists."

## 9. Risk Register Statuses and Data Governance Rules

### 9.1. Clear Status Definitions

An organization may adopt these statuses, provided meanings and transition permissions are published:

| Illustrative Status | Condition |
| --- | --- |
| **Identified** | Scenario and source recorded; full assessment pending. |
| **Assessing** | Clarifying impact, likelihood, controls, gaps, and owner. |
| **Open/Treatment planned** | Assessed, treatment decided, and actions assigned. |
| **Treatment in progress** | Measures underway; current risk does not drop automatically. |
| **Pending verification** | Measures deployed, awaiting verification evidence. |
| **Monitoring/Accepted** | Residual risk treated/accepted under authority; monitoring continues. |
| **Closed/Retired** | Grounds show scenario is out of management scope per closure policy. |

Keep status separate from **severity/priority** and **action status**. For instance, a High risk can sit in Monitoring if validly accepted under active terms; that does not automatically make its severity Low.

### 9.2. Access Control and Integrity

Risk registers may hold asset diagrams, attack scenarios, and unpatched flaw details, making them sensitive assets themselves:

- Restrict read/write permissions on a need-to-know basis; separate proposers, assessors, approvers, and verifiers for critical risks.
- Log who changed scores, owners, control effectiveness, acceptance status, and when.
- Disallow silent edits to approved conclusions; retain decision history or versioning.
- Use ID references to secure evidence rather than pasting real passwords, tokens, or customer records into descriptions.
- Designate the authoritative source of truth when linking tickets, dashboards, and evidence stores to avoid diverging copies.
- Scope access so vendors or auditors see only their relevant work items.

### 9.3. Minimum Ownership and RACI

| Activity | Risk Owner (Business) | Security/GRC | Control Owner (Engineering/Ops) | QA/Assessor | Authorized Leadership |
| --- | :---: | :---: | :---: | :---: | :---: |
| Log scenario and source info | C | **A** | **R** | R | I |
| Assess impact and finalize product risk | **A** | **R** | R | C | I |
| Define requirements and treatment plan | **A** | **R** | R | C | I |
| Implement controls and technical actions | I | C | **A/R** | C | I |
| Test control effectiveness and retest | I | C | R | **A/R** | I |
| Accept risk within product authority | **A** | **R** | C | C | I |
| Accept/direct risk exceeding product authority | **R** | **R** | C | C | **A** |
| Review trends and governance effectiveness | **R** | **R** | C | C | **A** |

**A** holds final accountability for **the activity in that row**, **R** directly executes it, **C** is consulted, and **I** is informed; `A/R` means one role holds both. This is an **illustrative** matrix requiring alignment with charters, legal rules, authority delegations, and real staffing. In the risk acceptance rows, never implicitly grant threshold-exceeding authority merely from an "A" cell.

## 10. Connecting the Risk Register to Continuous Security Assurance

A valuable risk register does not serve a single audit alone. It acts as the **decision traceability hub** across SDLC and operations.

### 10.1. From Risk to Requirements, Controls, Tests, and Findings

Given one risk ID, an assessor should be able to trace:

```text
RISK-001
  ├── ASSET-01: HR profile data
  ├── THREAT-TM-04: cross-tenant read via export API
  ├── REQ-AUTH-01: must enforce object-level authorization
  ├── CTRL-AUTH-02: backend tenant enforcement policy
  ├── TEST-AUTH-19: tenant A token calling tenant B resource
  ├── FINDING-F-127: control failed on export endpoint
  ├── ACTION-ACT-09: fix and retest
  ├── EVIDENCE-E-55: test report and deployed build info
  └── DECISION-14: risk owner evaluates residual level and decides
```

In assurance workflows, **testers supply control evidence**, assessors update effectiveness and risk levels, and **the risk owner or delegated authority** decides treatment/acceptance. A passing test does not auto-lower scores; a failing test must not be dismissed as a mere documentation bug if it reveals a real attack path.

### 10.2. Update Checkpoints Across the Product Lifecycle

| Checkpoint | How the Risk Register Is Used | New Evidence to Link |
| --- | --- | --- |
| **Inception/design** | Identify assets, threat scenarios, owners, and preventable upfront risks. | Data flow diagrams, asset classification, threat model, BIA. |
| **Requirements** | Prioritize requirements by risk and obligations; set acceptance criteria. | Requirement IDs, policies, scope decisions. |
| **Development/CI** | Track controls and commit-linked findings; flag change-induced risks. | Code/IaC reviews, static checks, security tests. |
| **Pre-release** | Evaluate current risk, test evidence, and exceptions; make authorized decisions. | Build-linked test reports, retest results, approvals. |
| **Operations** | Update with live configs, findings, incidents, backup state, access, and vendors. | Audit logs, config evidence, restore drills, incident timelines. |
| **Governance review** | Identify trends, threshold breaches, resources, decisions, and backlogs. | Scorecards, risk acceptances, action status, management reviews. |

### 10.3. Useful Signals and Dashboards

A dashboard should support drill-downs and resource allocation, not merely sum risk counts. Examples:

| Metric | Calculation/Grouping | Interpretation Limits |
| --- | --- | --- |
| **Open high risks by owner** | Count active records grouped by owner and current rating. | Separate records accepted within limits from unapproved ones. |
| **Risks with unverified control effectiveness** | Records with unverified/unknown controls over total in-scope records. | Register is reliable only if inventory is complete. |
| **Overdue actions** | Unverified-closed overdue actions / total due actions. | Do not count "code merged" as closed without verification. |
| **Expiring exceptions** | Acceptances expiring within monitoring window. | Must have an owner and reassessment plan. |
| **Risk shifts post-incident/audit** | Compare pre/post assessments under same rubric version. | Rising scores may reflect better detection, not worsening security. |
| **Record freshness** | Records past review cycle / total in-scope records. | Unreviewed stale records lose validity even if displayed as low. |

A metric like "High risks dropped 30%" could stem from changing rubrics, closing records lacking evidence, or dropping assets from scope. Always store **metric definitions, denominators, timestamps, scope, and sources**; annotate methodology and asset shifts when comparing periods.

## 11. Common Mistakes When Building a Risk Register

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Recording only a technology or flaw name without a scenario. | Obscures assets, objectives, and business consequences. | Write specific events, impact paths, assets, and consequences. |
| One catch-all "System security risk" entry holding everything. | Mixes owners, impacts, and actions. | Split by scenarios having distinct outcomes/decisions. |
| Missing risk owner or A lacks authority. | Nobody decides when risks go overdue or breach limits. | Assign someone with real authority and escalation paths. |
| Lowering scores for "planned" controls. | Creates false impression risk dropped before working. | Separate current and target residual; require evidence before updating. |
| Scoring once and leaving static. | Misses new APIs, vendors, permission shifts, or incidents. | Review cycles, event triggers, and assessment histories. |
| "Accepted" without recording who, until when, and why. | Uncontrolled lingering exceptions potentially exceeding authority. | Approval records, expiration dates, rationale, and revocation terms. |
| Confusing closing a finding with closing a risk. | Misses other unaddressed harm paths. | Retest and assess overall residual risk; link findings. |
| Counting risks instead of assessing quality and impact. | Incentivizes gaming metrics or duplicate entries. | Combine consequence levels, confidence, trends, and exposure. |
| Exposing sensitive data inside risk records. | Risk register itself becomes an information leak channel. | Access controls, data masking, references to protected evidence. |
| Delegating fixes to vendors without tracking. | Missing evidence and unclear residual risk acceptance. | Record internal risk owner, contract duties, and verification schedule. |

## 12. Practical Exercise: Building a Risk Register and Treating a Risk

**Context:** An e-commerce platform serves multiple merchant businesses. The system holds customer data, orders, shipping addresses, CSV export tools, a payment gateway, logs, and backups. Recent monthly changes include: opening an order-export endpoint for shipping partners; upgrading cache versions; adding customer-support permissions; and migrating backups to a new store.

Testing found the export endpoint can retrieve cross-tenant orders. Operations confirmed no restore drill has run on the new backup store. Audit found a log stream recording full customer addresses. No evidence indicates an actual data incident occurred yet.

**Tasks:**

1. **Identify assets and objectives:** list at least five assets/services, classify sensitivity, and assign relevant confidentiality/integrity/availability/traceability objectives.
2. **Write scenarios:** create at least five risk entries covering export, cache, customer support, backups, and logging. Include sources, events, consequences, and scope.
3. **Assess:** define 1–5 scales for impact and likelihood, timeframe, priority tiers, and emergency triggers. Score inherent/current residual while explaining assumptions.
4. **Controls and evidence:** for the top three high-priority risks, link requirements, controls, negative tests or drills, required evidence, and verifiers.
5. **Decisions:** propose mitigate/avoid/share/accept within limits, stating owners, implementers, deadlines, and closure criteria.
6. **Change scenario:** suppose the export endpoint is patched, yet QA has not retested. Keep current residual intact, set target residual and status properly. Once tests pass, describe which fields update and how history is recorded.
7. **Governance query:** prepare an evidence-backed answer for leadership: "Which risks exceed limits? What decisions are pending? How many actions are overdue and unverified? Who accepted remaining residual risks?"

**Self-assessment criteria:** someone outside the project can trace every scenario from asset to consequence, risk level, scoring basis, security controls, evidence, and authorized decision-maker. Never lower a record's score merely because a plan was proposed; every risk-level change needs rationale, source, and timestamp.

## 13. Self-Check Questions

**1. Is a risk register a list of all security bugs?**  
No. A risk register focuses on risk scenarios, impacts, exposure, controls, and decisions; bugs or findings are evidence sources that can link to risks.

**2. Can a risk exist before a proven vulnerability is found?**  
Yes. Risks can be identified from threat models, design changes, or vendor dependencies; document assumptions and verification plans.

**3. Is deploying a new control enough to lower current residual risk?**  
Not necessarily. Evidence of effectiveness within relevant scope is required; before verification, expected levels belong in target residual, while current residual reflects live state and uncertainty.

**4. Who accepts risk: developers, QA, or the risk owner?**  
The party authorized for business impact and risk limits per policy; engineers and QA supply solutions, assessments, and evidence, yet do not automatically hold acceptance authority.

**5. When a finding closes, can the risk ID close automatically too?**  
Not automatically. Evaluate whether the scenario persists on other paths, control effectiveness, and residual risk; accepted risks generally still require monitoring.

**6. Why avoid comparing two risk scores when scoring methods or scopes differ?**  
Because impact/likelihood definitions, data, and assessment boundaries differ; comparing them distorts priorities. Standardize methods or note limitations explicitly.

**7. Do accepted risks need reassessment?**  
Yes. When acceptance expires, systems change, incidents/findings appear, or approval conditions shift, review against thresholds and authority.

## 14. Key Takeaways

**A risk register is a living risk governance record, not a static vulnerability leaderboard.** Every record must clearly specify assets, scenarios, consequences, impact/likelihood levels, control effectiveness, current and target risk levels, owners, decisions, actions, and reassessment timing.

In **Security Assurance**, the register's value lies in **evidence and accountability**: from risks to requirements and controls, from controls to tests/audits, from findings to remediation, and back to evaluating residual risk with **scoped, version-accurate, trustworthy evidence**. Maintaining that loop continuously focuses protection where it matters most while verifying that measures genuinely reduce risk.
