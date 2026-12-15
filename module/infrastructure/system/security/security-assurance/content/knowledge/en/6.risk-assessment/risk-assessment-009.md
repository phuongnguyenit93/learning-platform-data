# Periodic Security Risk Assessment in Security Assurance

## 1. What is periodic assessment, and why is assessing once never enough?

**Periodic security risk assessment (risk reassessment)** is a scheduled review of previously identified risk scenarios, discovery of emerging risks, and determination of **current risk levels** using the latest context and evidence. After each cycle, the organization must know which scenarios **increased, decreased, held steady, or lack sufficient data to conclude**, who decides treatment, and when to inspect next.

In the **Risk Assessment** chapter, "periodic" does not mean copying last cycle's scorecard. Suppose tenant authorization passed testing last month, yet a new CSV export endpoint arrived today; old test results do not prove the new endpoint is safe. Likewise, daily running backups do not prove **recoverability** after switching to a new storage vendor.

In the **SECURITY_SECURITY_ASSURANCE** module, periodic assessment directly supports **providing evidence that systems meet security objectives**: from identifying changes and analyzing risks, updating requirements and security controls, to testing, auditing, resolving findings, assessing residual risk, and continuously improving across development and operations.

**Learning outcomes:** after this lesson, learners will be able to:

1. Schedule reassessments proportionate to risk and recognize events requiring out-of-cycle review.
2. Select scope, prepare input packages, and verify evidence quality.
3. Re-evaluate impact, likelihood, and residual risk based on actual control effectiveness.
4. Explain clearly why scores or priority tiers shift between cycles, including when methodology, scope, or confidence changed.
5. Record decisions, assign actions, retest, and escalate under proper authority without dropping critical risks.

## 2. Distinguishing related activities

| Activity | Core question | Output |
| --- | --- | --- |
| **Initial risk assessment** | Which scenarios can harm security objectives and to what extent? | Initial risk register, assumptions, priorities, treatment options. |
| **Periodic reassessment** | Do prior risks **still hold**, how effective are controls today, and what new risks emerged? | Versioned update with current levels, trends, decisions, and next review milestone. |
| **Event-driven reassessment** | Did a recent change or incident alter assumptions or exposure? | Timely supplemental assessment, updated risk levels, and immediate actions. |
| **Continuous monitoring** | Are there signs of control degradation, misconfiguration, new findings, or anomalous threats? | Alerts, operational telemetry, reassessment triggers. |
| **Control testing/assessment** | Does a specific control meet requirements in the tested cases, version, and environment? | Pass/fail evidence, drill outputs, findings, verification limits. |
| **Audit** | Do operations/controls conform to audit criteria within scope? | Findings, audit opinions, recommendations, or corrective mandates. |
| **Governance review** | What must leadership decide regarding objectives, risks, resources, and program efficacy? | Authorized decisions, assignments, funding, and execution tracking. |

These activities connect yet do not replace each other. For instance, periodic assessment consumes pentest, authorization-test, and audit results to refresh risk posture; it is **not** a fresh pentest itself, nor a blanket sign-off for unresolved risks.

A mature program combines a **periodic assessment cadence** with **monitoring and event-driven triggers**. Waiting until quarter-end to act on active data-leak evidence allows harm to compound.

## 3. Targets and scope to review each cycle

The unit of assessment should be a **risk scenario tied to assets, objectives, context, and owners**, rather than a generic assertion like "the system is secure."

For example, an employee-records SaaS platform might have:

- **Confidentiality:** a tenant A user retrieves tenant B records via an export API.
- **Integrity:** an unauthorized user edits payroll bank accounts or bypasses approval.
- **Availability:** backups exist yet fail to restore in time during a service outage.
- **Traceability:** sensitive edits omit full actor identity, action, and outcome.
- **Privacy and data obligations:** data is shared beyond stated purpose or retained past allowed limits.

Every risk links to where fresh data lives: **asset inventories, data-flow diagrams, threat models, risk registers, requirements, control catalogs, test results, audits, incidents, remediation backlogs, and risk-acceptance records**.

### 3.1. When is a risk considered "the same scenario"?

Compare **assets, harmful paths, consequences, scope, owners, and treatment approaches**. A new finding on another endpoint may fit an existing scenario if it shares the same consequence and owner; in that case, link the finding instead of creating duplicate records. If a new flow widens scope from one test tenant to all of production, or introduces a distinct consequence needing a different decision-maker, update or create a new risk ID with clear rationale.

Periodic review must also spot **risks no longer in scope**: decommissioned features, evidenced data deletion, or offboarded vendors. Retiring a risk ID requires concrete justification; merely observing no new incidents never suffices to conclude a risk vanished.

### 3.2. Do not overlook uninventoried items

If a summary reports "100% of risks assessed" while omitting new APIs, new backup vaults, and new partner integrations, that rate reflects only the **stale catalog**. Each cycle, reconcile scope against system-change sources:

| Change source | Information to reconcile |
| --- | --- |
| Asset, API, data catalogs | New assets/data flows, ownership transfers, higher sensitivity or user reach. |
| Change/release logs and IaC | New endpoints, permissions, service accounts, networks, infra, monitoring tools. |
| Business processes and BIA | Peak windows, outage impact levels, RTO/RPO targets. |
| Vendors and contracts | Integrations, storage locations, SLAs, responsibility splits, obligation shifts. |
| Threat intel, incidents, audits | New attack paths, discovered weaknesses, control drift, observed harms. |

## 4. Designing a risk-based assessment schedule

### 4.1. Cadence is a governance decision

No single "monthly" or "annual" schedule fits every risk. Cadence should reflect **impact magnitude, current risk level, rate of system change, exposure surface, evidence confidence, obligations, and risk-acceptance expiry**.

Internal example **for illustration only**:

| Risk group | Example review schedule | Supplemental mechanism |
| --- | --- | --- |
| High risk, easily widened exploit paths, weak evidence | **Weekly** status check; immediate reassessment upon major changes | Alerts, exposure-reduction measures, threshold escalation. |
| Medium risk in fast-changing systems | **Monthly** reassessment | Update upon test results, incidents, or permission shifts. |
| Low risk, stable services, valid evidence | **Quarterly or per approved cadence** | Monitor triggers; honor contractual/policy testing duties. |
| Program-level scope and risk appetite review | Per approved governance cycle, e.g., **annually** | Refresh on strategic, contractual, legal, or threat-landscape shifts. |

These frequencies are **not mandatory standards**. Publish schedules only once owners accept them and define handling if reviews miss deadlines. A high risk does not turn low simply because its review date arrived.

### 4.2. Out-of-cycle assessment when triggers fire

| Trigger | Question requiring immediate check | Example adjustment |
| --- | --- | --- |
| **Vulnerability found or test failed** | Which control failed? Must the harmful path be isolated? | Cross-tenant export test fails → update data-leak risk and remediate. |
| **Incident or near-miss** | Were prior consequences/likelihood underestimated? | Active exploitation signals → trigger incident response and reassess. |
| **Architecture, API, or permission changes** | Were new trust boundaries or data paths covered previously? | CSV download endpoint added → expand threat model and authZ tests. |
| **Data store/backup/vendor change** | Do controls still hold on the new platform? | Backup migrated → require fresh restore drill. |
| **Expired or missing evidence** | Can we still rely on old conclusions? | Tests on old versions no longer represent the new build. |
| **Obligation, SLA, or business-model change** | Have impact levels or acceptance criteria shifted? | Customer growth and tighter payroll SLAs → reassess impact. |
| **Expiring risk acceptance** | Is it still acceptable, and who holds renewal authority? | Before expiry, check live state and re-approve only if qualified. |

**Schedules are maximum intervals to prompt reviews**, never excuses to delay stopping incidents. When live leaks or emergency breaches surface, follow incident playbooks and immediate escalation; assessment records capture the decision afterward.

### 4.3. Deadlines and accountability

Each risk ID should carry `last_assessed_at`, `next_review_due`, `review_triggers`, `risk_owner`, evidence status, and a link to the latest review. Security/GRC tracks due dates, while the **risk owner** bears accountability for treatment decisions within authority. Overdue records need explicit owners and remediation tracks—never hide them from dashboards.

## 5. Input package and evidence quality for a review cycle

Before re-scoring risks, gather **evidence of changes since the prior cycle** plus current state. A practical input package includes:

| Input group | What to verify | Evidence types |
| --- | --- | --- |
| **Prior baseline** | Risk IDs, scenarios, ratings, scoring method, assumptions, owners, decisions. | Locked risk register version; change history. |
| **Current scope** | Asset inventory, data flows, APIs, tenants, classification, vendors. | Data flows, asset snapshots, design/release changes. |
| **Requirements and controls** | Security requirements remain fit; added/removed controls; live permissions/configs. | Policies, IaC, per-environment configs, code reviews. |
| **Testing and drills** | Negative test scope, cross-tenant/role checks, data recovery, access checks. | Reports tied to build, environment, timestamp, test data, results. |
| **Audits/findings/incidents** | Deviations, investigation outcomes, root causes, recurrence, untested paths. | Audit reports, findings, incident timelines, and postmortems. |
| **Remediation progress** | Due actions, deployments and retests; interim measure effectiveness. | Tickets, commits, release records, independent verification where needed. |
| **Context and obligations** | Business impact, contracts, policies, risk thresholds, acceptance limits. | BIA, governance decisions, authoritative compliance records. |

### 5.1. Evidence must match scope and time

Do not treat every artifact as proof of control effectiveness:

- **Authorization design docs** prove intent; **unauthorized-access tests** observe behavior within test scope.
- **"Backup enabled" settings** prove intended scheduling; **restore reports** show actual recoverability under tested conditions.
- **Staging test reports** add value yet may omit production policies or data differences; reconcile material gaps.
- **One clean pentest** does not prove every API, role, and data field was tested.
- **A closed ticket** does not prove the fix runs in the target environment.

Every evidence ref should specify **origin, environment, version/commit or config, timestamp, scope, outcome, verifier, and limitations**. Keep real tokens, keys, and customer data out of review test data and reports.

### 5.2. Handling missing data and uncertainty

If control effectiveness cannot be confirmed, mark `unverified` or `unknown` and assign **low confidence**, paired with a verification action. Never lower risk due to "no incidents detected" when logging or test coverage is incomplete.

Practical rule: **controls lower current risk only within substantiated scope**. Planned or merged-but-unretested controls can inform **target residual risk**, not automatically **current residual risk**.

## 6. Step-by-step periodic assessment workflow

```mermaid
flowchart TD
    A["Lock period, scope, and baseline"] --> B["Reconcile assets, changes, new risks"]
    B --> C["Gather and verify evidence"]
    C --> D["Re-evaluate impact, likelihood, and control effectiveness"]
    D --> E["Compare current posture vs. prior cycle and thresholds"]
    E --> F{"Breaches threshold, mandatory rule, or incident?"}
    F -->|"Yes"| G["Trigger exposure reduction / timely escalation"]
    F -->|"No"| H["Build treatment plan and priorities"]
    G --> I["Risk owner / authorized approver decides"]
    H --> I
    I --> J["Assign actions, require tests and closure evidence"]
    J --> K["Retest, update risk register and history"]
    K --> L["Monitor until next cycle or trigger"]
    L --> B
```

### Step 1 — Lock scope and baseline

Record **assessment cycle, data-cutoff date, risk register version, in-scope products/assets, scoring method, and acceptance thresholds**. Flag structural changes that make direct cycle-to-cycle comparison invalid. For instance, last quarter covered read APIs only, while this quarter adds export and download—changing denominators, test scope, and exposure.

### Step 2 — Review existing scenarios and identify new ones

For each record, ask:

1. Did assets, users, vendors, or data flows change?
2. Do security objectives and business consequences match last cycle?
3. How did attack conditions/paths shift? Are there new weaknesses?
4. Do legacy controls still exist and enforce properly everywhere?
5. Do new findings belong under an existing risk ID or require a dedicated scenario?

Never delete old scenario history just to shorten tables. When closing an item, preserve rationale, evidence, and approval authority.

### Step 3 — Evaluate actual control effectiveness

Map **each control to the exact risk and requirement** it mitigates. For example, database encryption protects against storage-media theft yet does not stop an API from returning decrypted rows to an unauthorized caller.

Classify controls using statuses such as `verified_effective`, `partially_effective`, `implemented_unverified`, `failed`, or `unknown`. When a control fails, record the finding, exposure level, interim risk reduction, and retest conditions.

### Step 4 — Re-score impact, likelihood, and residual risk

In an illustrative approach, the organization defines **impact** and **likelihood** from 1 to 5 and uses their product as a **relative priority score**:

```text
Risk score (illustrative) = Impact (1..5) × Likelihood (1..5)

Inherent risk: scenario rating excluding controls in the assumed baseline.
Current residual risk: rating after existing, appropriately evidenced controls.
Target residual risk: projected rating after planned controls.
```

**A score of 20 is not 20% probability, nor double the risk of 10.** Both 1–5 scales are ordinal; multiplication simply orders items relatively per internal rules. Save scale definitions, assessors, and rationale; never infer statistical precision from scores.

When re-scoring, separate:

- **Impact changes:** more affected customers, altered duties, higher data sensitivity, outages falling during peak business events.
- **Likelihood changes:** new exploit paths, broken controls, expanded access, or fresh evidence proving controls lowered occurrence.
- **Confidence changes:** previously "assumed effective," now tests show gaps; record even if numeric scores stay flat.
- **Method/scope changes:** if scales, criteria, or asset sets shifted, never present old and new scores as a pure trend.

### Step 5 — Compare and prioritize

Each risk should display **prior cycle → current cycle**, **rationale**, **evidence**, and **confidence**. Pair with decision rules: high scores, unacceptable consequences, active exploitation, or mandatory-rule breaches may demand distinct handling/escalation. A low numeric score never voids legal, contractual, or mandatory safety duties.

### Step 6 — Approve and execute treatment plans

The risk owner evaluates options: **mitigate, avoid, partially share/transfer, or accept within authority**. Control owners implement, QA/assessors verify; leadership handles items exceeding owner authority. Decisions require **approver, date, scope, conditions, due date, and residual risk**. Legitimately accepted risks still require monitoring and scheduled review.

### Step 7 — Close the evidence loop

Post-fix, **retest the original harmful path and related paths**, update the risk register from results, and save a new version. Also review whether the periodic program missed any assets, lacked evidence, or needs updated cadences/triggers next cycle.

## 7. End-to-end example: two cycles of an HR SaaS platform

**Learning assumptions:** a multi-tenant HR SaaS system runs profile read/export APIs, payroll data, cloud backups, and integrated logging. The team uses 1–5 impact/likelihood scales with illustrative bands **15–25 = high**, **8–14 = medium**, **1–7 = low**. These thresholds are **illustrative**, not mandatory organizational or industry standards.

### 7.1. Locked results from prior cycle

| Risk ID | Scenario and objective | Prior current residual | Prior evidence | Notes |
| --- | --- | --- | --- | --- |
| **R-01** | Cross-tenant profile exposure via export API (**confidentiality**). | Impact 5 × Likelihood 4 = **20**, high | Detail endpoint authZ tests; export uncovered. | Do not lower score from detail-API tests. |
| **R-02** | Backups fail to restore after DB outage (**availability**). | 5 × 2 = **10**, medium | Passing restore drill on legacy storage vault. | Represents prior config and conditions only. |
| **R-03** | Service account holds excessive read permissions (**confidentiality**). | 4 × 3 = **12**, medium | Outdated IAM list; over-privileged actions untested. | Medium/low confidence. |
| **R-04** | Integration logs capture sensitive profile fields (**confidentiality/traceability**). | 4 × 3 = **12**, medium | Redaction applied to part of log pipeline. | New integration flow unassessed. |

### 7.2. Fresh evidence in the new cycle

Four changes happen in the next period:

1. The export endpoint is patched; **QA runs cross-tenant tests across export, list, detail, and download** on the target release build, passing mandatory cases. If production configuration differs, reconcile deltas before concluding for production.
2. Backups migrate to a new vault. **The restore drill fails**: business-approved RTO is 2 hours, yet the trial takes 5 hours and fails recovered-data criteria. Both target and trial outcome here are illustrative data.
3. Service account permissions are tightened. **Live policy snapshots** plus service-identity tests show out-of-scope reads fail.
4. A new monitoring tool writes profile fields into logs; tests using **seeded synthetic canary data** reveal unmasked canary tokens appearing in the log pipeline.

### 7.3. Traceable reassessment table

| Risk ID | Prior cycle | New cycle (current residual) | Why did it change? | Actions/conditions |
| --- | ---: | ---: | --- | --- |
| **R-01** | 5×4 = **20** | 5×2 = **10**, medium | Authorization controls verified across in-scope API paths, lowering likelihood estimate. | QA links report to build; owner checks new paths and production parity; monitor ongoing. |
| **R-02** | 5×2 = **10** | 5×4 = **20**, high | Legacy restore evidence invalidated; new vault drill failed. | SRE fixes root cause and re-drills; risk owner sets interim exposure controls before payroll run. |
| **R-03** | 4×3 = **12** | 4×2 = **8**, medium | Live IAM policy and new negative tests prove scope narrowed within assessed boundary. | Monitor permission drift and reassess on service/role changes. |
| **R-04** | 4×3 = **12** | 4×4 = **16**, high | Tests exposed unnecessary sensitive data in new logging flow. | Restrict log read rights, add redaction, retest; evaluate real leak scope. |

**Why did R-02 risk jump even though daily backups succeeded?** Successful backup jobs do not answer whether recovery finishes within allowable downtime and data loss during a real outage. Fresh restore evidence altered the control-effectiveness judgment.

**Why did R-01 drop yet cannot be "closed"?** Test cases cover only tested versions, roles, APIs, and environments; residual risk remains, requiring monitoring and reassessment whenever new endpoints or roles emerge.

**Why does R-04 need action beyond the scorecard?** If real personal data shows signs of exposure to unauthorized parties, trigger incident evaluation and response obligations immediately—never wait for the next scheduled cycle.

### 7.4. Case where code is fixed but not yet retested

If R-01 only has a fix commit awaiting QA, the register must show:

| Field | Illustrative pre-retest value |
| --- | --- |
| `current_residual` | **20**, per current evaluation and incomplete verification. |
| `target_residual` | **10**, forecast only pending passing remediation. |
| `control_effectiveness` | `implemented_unverified`. |
| `finding_status` | `pending_verification`. |
| `next_action` | QA runs cross-tenant negative tests and verifies target environment/deployment. |

A "merged/deployed" report never lowers current residual without sufficient evidence. Post-retest, the assessor updates values and **preserves date, evidence, method, and rationale** instead of overwriting history.

## 8. Comparing two cycles without distorting conclusions

### 8.1. Tracking change drivers

Use cause codes so every row change is auditable:

| Code | Change category | Example |
| --- | --- | --- |
| **SCOPE** | Asset/data-flow/scope shift | New CSV API or tenant added. |
| **THREAT** | Threat scenario or exposure shift | New exploit with easier preconditions. |
| **IMPACT** | Business impact shift | Service becomes critical payroll workflow. |
| **CONTROL** | Safeguard added/removed or efficacy shift | Passing retest, failed restore drill, IAM drift. |
| **EVIDENCE** | Conclusion confidence update | Fresh tests disprove prior assumption. |
| **METHOD** | Rating scale/threshold/method change | Redefining impact tier 4. |
| **OBLIGATION** | Mandatory obligation shift | New contract mandates stricter recovery. |

If scoring changes from 1–5 to 1–4, comparing raw numbers directly is invalid. Record the **methodology version**, re-score prior risks on the new scale under explicit assumptions if needed, or annotate that scores across periods are not directly comparable.

### 8.2. Never confuse "fewer high risks" with "safer system"

"High" risk counts can fall because records were closed without retests, scope shrank, ratings were softened, or findings moved elsewhere. Conversely, counts can rise due to better asset discovery. Pair every trend with:

- Count of assets and APIs in scope each cycle.
- Counts of risks **newly discovered**, **closed with rationale**, **changed via control efficacy**, and **changed via methodology**.
- Share of records lacking evidence or overdue for review.
- Risk distribution **by owner and consequence**, not total count alone.
- List of above-threshold risks, expiring acceptances, and escalated actions.

### 8.3. Checking sensitivity to uncertainty

For R-03, if likelihood 2 rests solely on a staging test without production comparison, low confidence may lead authorities to keep remediation priority high. Instead of averaging away disagreement, document **ranges or conditional scenarios**—e.g., "likelihood 2 if production policy matches staging; 4 if legacy roles persist"—and create a verification task.

For extreme-consequence risks, uncertain likelihood never justifies lowering priority; examine tolerance thresholds and mandatory obligations.

## 9. Periodic assessment records and evidence to retain

An assessment must be reconstructible: **who assessed, which method, based on what evidence, why decided, and who acts next**.

### 9.1. Fields to retain

| Group | Fields and meaning |
| --- | --- |
| **Identification** | `review_id`, `risk_id`, system, period, data-cutoff date, scope. |
| **Baseline** | Prior version and ratings, assumptions, active decisions/exceptions. |
| **New context** | Changes to assets, data flows, threats, obligations, incidents, findings. |
| **Controls/evidence** | Control IDs, effectiveness state, evidence refs, environment, build/version, results, confidence. |
| **Conclusions** | Impact, likelihood, current/target residual, priority tier, change rationale, data limits. |
| **Decisions** | Treatment choice, risk owner, approval authority, exceptions, conditions, expiry. |
| **Follow-up** | Action owner, deadline, retest/closure criteria, escalation status, reassessment triggers. |
| **History** | Editor, timestamp, link to prior version. |

### 9.2. Post-assessment record template

Below is an **illustrative YAML structure**, not a mandatory schema. IDs and figures are for learning only:

```yaml
review_id: "RA-2026-Q4-014"
risk_id: "SEC-R-02"
service: "HR SaaS - payroll"
period: "2026-Q4"
scope: "Backup and restore capability for production environment"
method: "ImpactLikelihood-5x5-v1"
reviewed_at: "2026-11-28"
baseline:
  assessment_ref: "RA-2026-Q3-014"
  current_residual: { impact: 5, likelihood: 2, score: 10 }
new_evidence:
  - ref: "RESTORE-DRILL-2026-Q4"
    scope: "New backup vault; trial restoration"
    result: "Failed approved restore criteria"
  - ref: "CHANGE-BACKUP-PROVIDER-07"
    scope: "Storage platform migration"
change_reasons: ["SCOPE", "CONTROL", "EVIDENCE"]
current_assessment:
  inherent: { impact: 5, likelihood: 4, score: 20 }
  current_residual: { impact: 5, likelihood: 4, score: 20 }
  target_residual: { impact: 5, likelihood: 2, score: 10 }
  confidence: "medium"
  explanation: "New vault restore drill failed criteria"
  priority: "high"
treatment:
  decision: "mitigate"
  risk_owner_role: "Payroll Service Owner"
  action_owner_role: "SRE lead"
  actions: ["Fix restore failure root cause", "Re-run drill"]
  acceptance_criteria: "Restore drill meets approved RTO/RPO"
  verifier_role: "QA/Security Assurance"
approval:
  authority_role: "Risk owner within delegation limits"
  decision_ref: "DECISION-SEC-140"
next_review:
  due: "Per date approved by proper authority"
  triggers: ["Retest result", "Backup incident", "Storage config change"]
```

The sample records both `current_residual` and `target_residual`, linking evidence and deltas from last cycle. For real use, add **named individuals**, actionable due dates, access-controlled evidence links, approval logs, and version history.

### 9.3. Protecting the assessment records themselves

Risk assessments can hold unpatched weaknesses, attack paths, architecture maps, and customer info. Classify documents, enforce need-to-know access, protect edit history, and **reference evidence** instead of pasting production secrets into minutes. Auditors or executives can receive redacted summaries; authorized reviewers inspect raw evidence per policy.

## 10. Accountability across the assessment cycle

A steady process needs an assessment lead, risk owners, control operators, and effectiveness verifiers. The RACI below is **illustrative** and must match organizational delegation:

| Activity | Risk owner (RO) | Security/GRC (SEC) | Engineering (ENG) | QA/Assessor (QA) | Operations (OPS) | Leadership (LD) |
| --- | :---: | :---: | :---: | :---: | :---: | :---: |
| Define review cadence, method, and scope | C | **A/R** | C | C | C | I |
| Reconcile asset, API, and data changes | **A** | C | **R** | C | R | I |
| Gather test, restore, audit, and control evidence | I | **A** | R | **R** | R | I |
| Evaluate business impact and current risk level | **A** | **R** | C | C | C | I |
| Propose treatments and service priorities | **A** | **R** | R | C | R | I |
| Implement technical measures | I | C | **A/R** | C | R | I |
| Retest and verify controls within test scope | I | C | R | **A/R** | C | I |
| Accept risk within delegated thresholds | **A** | **R** | C | C | C | I |
| Handle decisions exceeding risk owner authority | **R** | **R** | C | C | C | **A** |
| Review trends, resources, and program improvements | **R** | **R** | C | C | C | **A** |

**R** executes, **A** holds final accountability for that row's activity, **C** is consulted, **I** is informed. `A/R` means the same role executes and accounts for that row—it does not mean technical implementers can unilaterally accept all risks. **One A per row** clarifies decision ownership; where approval levels split, split rows or specify escalation rules.

For critical risks, verifiers should have appropriate independence from implementers. If small teams share roles, add peer reviews or reproducible test artifacts to curb self-assessment bias.

## 11. From assessment results to actionable decisions

### 11.1. Four treatment paths

| Option | When used | Conditions to prove |
| --- | --- | --- |
| **Mitigate** | Design/add controls to lower likelihood or impact. | Actions, owners, due dates, tests, efficacy evidence, post-check residual risk. |
| **Avoid** | Halt/alter activity creating above-threshold exposure. | Decision record and proof the risk path is blocked. |
| **Share/transfer partially** | Contracts/vendors/insurance share certain consequences. | Clauses, real capability, and residual organizational responsibility managed. |
| **Accept** | Residual risk within allowed limits with proper authority. | Reasoned approval, expiry, monitoring, and reassessment conditions. |

A "risk acceptance" decision cannot validate non-compliance with legal, contractual, or mandatory requirements. If exceeding authority, **escalate** or reduce exposure pending a ruling.

### 11.2. Failed findings need explicit closure criteria

Example R-02 restore failure:

1. SRE logs a finding/action detailing environment, test steps, measured outputs, impact, and assumptions.
2. Risk owner and SEC set interim measures to cut outage risk until fixed.
3. ENG/OPS fix root causes: backup permissions, decryption keys, restore scripts, or infra dependencies.
4. QA/assessor executes a **fresh restore drill** under valid conditions, comparing actual time and data against **approved** targets.
5. Upon pass, SEC and risk owner re-rate current risk and archive evidence. If still failing, continue remediation/escalation.
6. Feed lessons into next cycle's drill schedule and scope.

Never close a risk just because a fix ticket moved to `Done`. Nor assume one passing drill equals zero risk: check uncovered portions, regression possibilities, and remaining dependencies.

### 11.3. Executive output summary

Instead of a table of bare numbers, a cycle summary should answer:

- Which risks currently exceed thresholds, affecting which assets and consequences?
- Which moved up/down/flat, why, and is supporting evidence trustworthy?
- Which risks lack owners or missed review deadlines?
- How many critical controls remain `unverified` or failed?
- Which exceptions near expiration, and who holds authority to act?
- Which decisions need approval, added resources, or service limits/halts?

Every answer must link to **risk ID, evidence ID, owner, and action**. Not all recipients need raw vulnerability details.

## 12. Measuring periodic assessment program quality

Periodic assessment itself needs effectiveness tracking. Metrics below need defined scope, denominators, sources, periods, and owners:

| Metric | Illustrative formula | Limitations |
| --- | --- | --- |
| **On-time risk review rate** | Due Risk IDs with valid reviews / total due Risk IDs. | High rates can mask uninventoried assets. |
| **Evidenced review rate** | Reviews with matching environment/scope/version evidence / inspected reviews. | Must inspect quality, not merely presence of a link. |
| **High risks lacking plans and owners** | Count of high risks missing owner/decision. | Inspect impact severity and finding age, not count alone. |
| **Overdue actions awaiting retest** | Due actions lacking verification evidence / total due actions. | "Merged" status never counts as verified closed. |
| **Trigger-to-reassessment lead time** | Elapsed time from change/incident detection to decided reassessment. | Separate emergency vs. routine; never trade quality for speed. |
| **Expired unreviewed risk acceptances** | Expired exceptions lacking new valid decisions. | Silent auto-renewals forbidden. |
| **New scenarios with owners and source evidence** | New scenarios with complete info / total new scenarios. | Low rates may reflect discovery outpacing triage capacity. |

A metric showing "high risks decreased" must be checked alongside **asset counts, new risks, confidence levels, and scale changes**. Fewer findings can stem from narrower testing coverage rather than improved security.

## 13. Common mistakes and remedies

| Mistake | Why dangerous? | Better practice |
| --- | --- | --- |
| Copying last cycle's scores and updating dates. | Ignores changes and leaves current controls unproven. | Reconcile context, evidence, decisions; log rationale if unchanged. |
| Meeting only quarterly while ignoring incidents. | Exposure persists while waiting for calendar dates. | Define event triggers and timely escalation workflows. |
| Using backup job success counts as restore proof. | Leaves RTO/RPO conformance unknown. | Run restore drills and measure against approved criteria. |
| Lowering scores as soon as code merges. | Control effectiveness remains unverified. | Hold current residual; track target residual until retest. |
| Treating "zero scanner findings" as safe. | Can miss APIs, business logic, or environment flaws. | Read test scope and limits; add targeted testing. |
| Comparing scores across different methods. | Produces false trends. | Track method versions and explain methodology changes. |
| Naming a team without decision authority as risk owner. | Stalls escalations and delays action. | Assign a specific accountable person/role with authority. |
| Missing evidence snapshots at decision time. | Makes past approvals/releases unauditable. | Store evidence refs, versions, approvers, and rationale. |
| Leaving accepted exceptions unreviewed. | Exceptions linger long after context shifts. | Enforce expiry, triggers, owners, and re-approval records. |
| Storing live customer data, tokens, or secrets in risk registers. | Assessment records become leak sources. | Redact data, restrict access, link to protected evidence vaults. |

## 14. Practice exercise: organizing a risk review cycle

**Scenario:** A multi-clinic appointment booking platform is opening its booking API to partners. It handles patient records, doctor schedules, and payments. In the new cycle: (a) one partner endpoint lacks per-hospital authorization tests; (b) a recovery drill missed targets; (c) integration-account IAM policies were tightened yet remain unverified in production; (d) an audit flagged a log stream possibly capturing patient details.

Prepare a **governance-ready periodic assessment package** covering:

1. **Scope and period:** asset catalog, confidentiality/integrity/availability/traceability goals, baseline period, owners, and scoring method.
2. **Cadence and triggers:** set review cycles by risk group, out-of-cycle triggers, and alert/escalation recipients.
3. **Evidence set:** list docs/tests/audits/drills to gather and how to confirm build, environment, timestamp, and scope for each.
4. **Risk records:** draft at least four scenarios, score prior/current cycles, separate current from target residual, note uncertainty and shift causes.
5. **Decisions:** define exposure-reduction steps, action owners, verifiers, deadlines, and residual-risk approval authority.
6. **One detailed review record:** build a record following the template with `review_id`, `risk_id`, `evidence_refs`, before/after ratings, shift rationale, actions, and next-cycle triggers.
7. **Governance report:** explain which risks breach thresholds, where evidence lacks, whether to release the partner feature, and decision basis.

**Self-check criteria:** someone absent from the review session can trace **scenario → prior score → change → evidence → current level → decision → action → retest → next review milestone**. Never lower scores solely on plans or out-of-scope data.

## 15. Self-check questions

**1. Does periodic assessment mean all risks must be re-scored on the exact same date?**  
No. Organizations tailor cadences to risk, obligations, and change; each risk ID carries its own deadline and triggers. Cycles can roll up to governance reviews while urgent events still receive immediate handling.

**2. Do passing tests from last quarter prove the system still passes after adding a new endpoint?**  
No. Inspect prior test scope and evaluate the new endpoint, permissions, data, and environment.

**3. If a fix is deployed without retesting yet, can current residual risk drop?**  
Not automatically. Record the post-fix target level, while updating current level only after suitable control-efficacy evidence arrives.

**4. When scores rise due to a scoring-scale change, should you conclude technical threat increased?**  
Not without separation. Separate methodology changes from threat, impact, and control-efficacy changes.

**5. Should a signed risk acceptance still enter periodic assessment?**  
Yes. Check expiry, acceptance conditions, and context shifts; authorized owners decide whether to renew, adjust, or remediate.

**6. Can "zero incidents" prove likelihood is very low?**  
Not automatically. Check detection capability, monitoring coverage, observation window, and untested paths.

**7. What is the minimum meaningful output of a periodic assessment cycle?**  
A versioned updated risk register, current ratings with rationale, evidence quality assessments, authorized decisions, actions/retest criteria, and next review timing or triggers.

## 16. Key takeaways

**Periodic assessment is not checking a calendar or refreshing dates on a risk register.** It re-validates harmful conditions, business impact, and **actual security control effectiveness** in the system's current state. It requires risk-calibrated schedules **plus** event triggers, in-scope evidence, separation of current vs. target residual, transparent uncertainty, and complete change history.

Within **SECURITY_SECURITY_ASSURANCE**, a review cycle is governance-complete only when tracing **risk → requirement → control → test/audit → conclusion → decision → remediation/retest → reassessment**. That chain proves not just that someone glanced at a scorecard, but that security decisions stay continuously verified and improved across development and operations.
