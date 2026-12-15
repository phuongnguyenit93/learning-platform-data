# Running an Assurance Assessment: Hands-on Project from Requirements to Evidence-Backed Conclusions

## 1. Project Objective and Final Deliverables

**Running an assurance assessment** means executing a planned evaluation to determine **whether a system or set of security controls meets applicable requirements**, grounded in traceable evidence. An assessment does not end when enough screenshots are collected or a checklist is filled out; outcomes must show **which criteria were tested, over which target population, using which sources, what passed, what failed, what remains unknown, and who decides next actions**.

In the **Hands-on Project** chapter of the **SECURITY_SECURITY_ASSURANCE** module, learners integrate the full skill chain: analyzing risks and requirements, designing security controls, evaluating operations, testing, auditing evidence, managing findings, remediation, and organizing continuous assurance in development and operations.

The project uses a **fictional online learning platform** covering login, lessons, payments, student data, CI/CD, cloud, and SaaS. Learners play an **assurance assessor** tasked with evaluating one production operating period. All data, assets, and identifiers here **are simulated**, not an assessment of any real system.

**Required output:** an **assessment dossier** containing plan, scope, requirement sources, inventory, risk/control mappings, evidence requests, test results, population reconciliation, findings, risk assessments, assurance conclusions, system-owner reports, and retest plans.

After this project, learners can:

1. Initiate an assessment with clear **objectives, source requirements, scope, period, roles, and authority**.
2. Build a **control test plan** from risk scenarios rather than relying solely on scanner presets.
3. Collect evidence with **provenance, timestamps, sources, subjects, and methods**, verifying completeness.
4. Execute and document appropriate **design, operating effectiveness, positive, negative, bypass, and regression** checks.
5. Classify **PASS, FAIL, INCONCLUSIVE, NOT_APPLICABLE**, never defaulting missing data to compliant.
6. Write findings containing **criterion, condition, cause, effect/risk, and evidence** without exaggerating conclusions.
7. Distinguish **compensating controls, exceptions, and risk acceptance** from verified remediation.
8. Present a **scoped assurance claim and confidence level** to approvers and auditors.
9. Hand off results into **remediation, retesting, and continuous assurance**.

## 2. Lab Conditions and Boundaries

The project can be completed using the **fictional data tables** in this lesson. No production environment, real cloud accounts, or customer data access are needed.

**Learner preparation:**

- A Markdown editor or workpaper note-taking system.
- Optional YAML/CSV/SQL viewers; queries in this lesson are **illustrative** and need not execute without a sample schema.
- A simulated repository capable of organizing files, IDs, and versions.
- Basic familiarity with IAM, CI/CD, logging, backups, vulnerability management, and control requirements.
- Simulated role-play: assessor, system owner, control owners, risk owner, and independent reviewer.

**Safety rules:** use synthetic data, authorized environments, and least privilege only. Never attempt granting admin rights, disabling logs, opening public ACLs, deleting data, or running exploits in production just to finish exercises. When applying these practices at work, all access, pentests, negative tests, incident simulations, and changes require authorized scope and approval.

Clearly distinguish:

- **Lab data:** for learning workflows; never supports real enterprise compliance claims.
- **Real evidence:** requires verified sources, scope, timestamps, access controls, and proper reviews.
- **Internal assumptions:** requirements, deadlines, and thresholds here are scenario designs, **not claims about specific laws, certifications, or frameworks**.

## 3. Context: Fictional Online Learning Platform

The organization **EduNova** delivers classes, exam management, and course payments. Production runs on cloud and Kubernetes, using an IdP for sign-in and a student-support SaaS.

Key components:

| Component | Function | Notable risks |
|---|---|---|
| Web/API gateway | Routes student and admin requests | Public endpoints, routing bypass |
| Identity service | Sign-in, sessions, teacher/admin privileges | Credential theft, privileged grants |
| Course service | Lectures, submissions, course management | Cross-tenant authorization |
| Payment service | Payments, order statuses | Data integrity, availability |
| Student database | Records and academic results | Confidentiality, backup/restore |
| Object storage | Course files and student documents | Public access, encryption |
| Admin portal | Course operations | MFA, audit, privileged access |
| Build/release pipeline | Build, scan, and deploy | Artifact substitution, approval bypass |
| Central logging/SIEM | Audit events, detection, triage | Missing logs, silent detection failure |
| Backup/DR | Service and data recovery | Failure to meet RPO/RTO |
| Support SaaS | Student support | Vendor permissions, log coverage |
| Cloud IAM/control plane | Infrastructure permissions and config | Out-of-band changes, privilege escalation |

High-level relationship diagram:

```mermaid
flowchart LR
    U["Student/Teacher"] --> W["Web + API gateway"]
    AD["Admin / Support"] --> IDP["IdP"]
    IDP --> W
    W --> C["Course service"]
    W --> P["Payment service"]
    W --> I["Identity service"]
    C --> DB["Student database"]
    P --> DB
    C --> OS["Object storage"]
    C --> V["Support SaaS"]
    C --> L["SIEM / Central logs"]
    P --> L
    I --> L
    CI["CI/CD + artifact registry"] --> C
    CI --> P
    CI --> I
    DB --> BK["Backup / DR"]
    IAM["Cloud IAM + policies"] --> CI
    IAM --> DB
```

This diagram is **not a complete inventory**; it is a starting point for the assessor to hunt down missing dependencies, permissions, and access paths. Thorough checks query actual sources rather than assuming the diagram covers all assets.

## 4. Assessment Brief and Authorized Scope

**Request from fictional sponsor:**

> "Assess compliance with security control objectives for the EduNova system during 2026-10-01–2026-10-31, focusing on privileged IAM, logging, change/release authorization, recoverability, vulnerability handling, and sensitive data configurations. Report substantiated deviations, evidence gaps, residual risks, and remediation recommendations."

Use a standardized time window:

- **Inclusive start:** `2026-10-01T00:00:00Z`.
- **Exclusive end:** `2026-11-01T00:00:00Z`.
- **Assessment as-of:** results aggregated after closing the window and checking source ingestion lag.
- **Scope:** production services, cloud accounts, identities, releases, and recovery assets defined below.
- **Default out-of-scope:** legal opinions on SaaS, live exploitation pentests on production, financial audits, and any systems lacking access authorization.

**Never unilaterally alter the objective** from "assessing security control objectives" to "certifying compliance with all standards". If out-of-scope issues appear, log an **out-of-scope observation / escalation** rather than quietly testing without permission.

### 4.1. What Must a Strong Assessment Statement Say?

A concise statement:

> "Assessment ASMT-EDU-2026-10 evaluates design and operating effectiveness of controls C-IAM, C-LOG, C-REL, C-DR, C-VULN, and C-DATA for confirmed production subjects during October 2026, against fictional internal criteria v3, using evidence from inspected sources and tests documented in workpapers."

This statement **is not yet a conclusion**; it defines **what will be assessed**. Conclusions are written only after examining evidence.

## 5. Role Assignment and Independence Controls

| Simulated role | Responsibility |
|---|---|
| **Assessment sponsor** | Approves purpose, scope, resources, and receives the report |
| **Lead assessor** | Plans, selects tests, controls workpaper quality, and synthesizes conclusions |
| **Security assessor / tester** | Collects evidence, executes tests within authorized scope, records pass/fail/unknown |
| **Control owner** | Explains control design and operation, supplies artifacts |
| **System/application owner** | Confirms inventory, business impact, change windows, and implementation |
| **Risk owner** | Assesses impact and decides residual risk within authority |
| **Data/evidence custodian** | Exports data, protects sources, manages access/retention |
| **Compliance/Legal/contract owner** | Clarifies obligation sources when external clauses apply |
| **Independent reviewer** | Challenges methodology, evidence, conclusions, and closure conditions |
| **Remediation owner** | Implements fixes, supplies implementation proof, coordinates retests |

Assessors **must never forge a control owner's approval** or self-grant risk acceptances on behalf of authorized roles. In small organizations, roles may combine under governance, yet conflicts of interest must be transparent with risk-appropriate reviews.

### 5.1. Kickoff Questions for Learners

- Which period is assessed? Point-in-time snapshot or full interval?
- Can control owners create or edit evidence used to test themselves?
- Which parts are operated by vendors or cloud providers?
- Does the assessor hold sufficient **read-only** access to reconcile actual-state logs?
- If active harmful risk is found, where is the incident/escalation trigger?

**Deliverable 1:** RACI table with per-control owners, conflict handling, and evidence access rights.

## 6. Requirement Sources and Applicability

In this lab, assume the organization approved **Security Assurance Control Baseline v3**. Requirements below are **learning scenarios**, not citations of real regulations:

| Requirement ID | Fictional criterion | Applicability |
|---|---|---|
| `REQ-IAM-01` | Normal privileged production grants require valid pre-grant approval; emergencies follow emergency workflow | Privileged grant events in period |
| `REQ-LOG-01` | Designated critical assets emit mandatory audit event types and remain queryable | 8 in-scope logging subjects |
| `REQ-REL-01` | Production releases/deployments hold proper authorization matching artifact/scope, including standard/emergency paths | 12 period deployment events |
| `REQ-DR-01` | Critical services achieve RPO ≤ 15 minutes and RTO ≤ 120 minutes in approved drills | 4 recovery service scenarios |
| `REQ-VULN-01` | Never deploy artifacts with unresolved blocking findings per release policy; scan evidence matches exact artifact | 10 image/release subjects |
| `REQ-DATA-01` | Sensitive-data storage is not publicly exposed violating policy and enforces encryption/key controls | Storage resources from inventory |
| `REQ-EXC-01` | Exceptions hold proper authority, scope, expiry, reviews, and compensating conditions | All exceptions applied to in-scope gaps |

**Never turn one scanner rule into the entire source criterion.** For example, `encryption=true` does not prove key policies are sound, and an email saying "approved" does not prove pre-grant approval validity.

### 6.1. Applicability Decisions Are Mandatory

Before each test, record:

- Exact rule and version effective during the assessment window.
- Set of resources/identities/events covered by the requirement.
- `not applicable` determinations with **rationale and approver**, never solely self-marked by system owners.
- Standard, normal, emergency, exception paths, and limits.
- Population provenance sources and who accounts for completeness.

**Deliverable 2:** Requirement/Applicability Register with `requirement_id, source_version, scope, applicable_from, applicable_to, control_owner, test_ref`.

## 7. Threat Scenarios and Control Objectives

To avoid checklist testing devoid of purpose, build a risk-to-control matrix:

| Risk scenario | Consequence | Control objective | Requirement/Test |
|---|---|---|---|
| Admin credential compromised and unauthorized grant | Privilege alteration, sensitive data access | Only authorized grants occur | REQ-IAM-01 / T-IAM |
| Central logs drop source | Dangerous behavior undetectable/uninvestigable | Complete, retrievable audit trail | REQ-LOG-01 / T-LOG |
| Artifact swapped after approval | Running untested or unauthorized builds | Approved subject matches deployment | REQ-REL-01 / T-REL |
| Ransomware wipes data | Fails to recover right point on time | RPO/RTO per BIA | REQ-DR-01 / T-DR |
| Image carries blocking vulnerability | Exploitation via production API | Findings handled pre-release | REQ-VULN-01 / T-VULN |
| Public bucket or overly broad key rights | Student and payment data exposure | Policy-compliant data protection | REQ-DATA-01 / T-DATA |

These scenarios are a **threat-modeling scaffold**; real assessments examine exposure, trust boundaries, data flows, and concrete business objectives. Not every weakness shares equal likelihood or impact.

### 7.1. Practical Claim–Argument–Evidence

Example claim:

> "During October 2026, every in-scope production privileged grant passed through proper authorization."

Argument requiring proof:

1. Grant event population is **complete**.
2. Every grant maps to the right control branch.
3. Approval matches **permission delta, actor authority, scope, and timing**.
4. Exceptions/emergencies weren't abused to skip other rules.
5. Missing data and bypass paths were evaluated.

A list of approved tickets partially supports (3), **never proving (1)**. Learners must actively point out missing links rather than polishing conclusions.

## 8. Assessment Plan: Scope, Timing, and Test Types

An assessment plan must specify:

| Field | Lab example |
|---|---|
| `assessment_id` | `ASMT-EDU-2026-10` |
| `objective` | Evaluate production-protecting controls against baseline v3 |
| `period` | 2026-10-01 (inclusive) → 2026-11-01 (exclusive), UTC |
| `scope` | Defined in Section 4 and Section 10 inventory |
| `criteria` | REQ-IAM/LOG/REL/DR/VULN/DATA/EXC |
| `method` | Interviews, evidence inspection, independent reconciliation, controlled tests, observation |
| `population_sources` | Cloud org inventory, IAM audit, orchestrator/CI events, CMDB, vendor register |
| `data_quality` | Completeness, freshness, authenticity, time alignment, pagination |
| `sampling` | Full-population on small datasets; risk-based deep dives |
| `roles` | Assessors, owners, reviewers, sponsor |
| `escalation` | Confirmed critical exposure or incident → proper response authority |
| `deliverables` | Test workpapers, findings, assurance case, report, action tracker |

**An assessment plan does not require a rigid schedule before data is ready**, yet it needs **evidence cutoffs, review gates, and late-event policies** so reports remain re-auditable.

### 8.1. Distinguishing Design and Operating Effectiveness

- **Design effectiveness:** Is the control designed well enough to meet objectives under the threat scenario?
- **Operating effectiveness:** Did the control operate as designed across the assessed population/period?
- **Evidence sufficiency:** Can those two facts be proven using quality sources?

An approval workflow may be well-designed while 1 production grant bypasses it: **operating failure**. A cloud logging control may run while its destination drops retention: **evidence deficiency** (plus a control failure if retention is required).

## 9. Creating the Assessment Plan YAML

The following **learning template** is for learners to adapt, not a standard GRC schema:

```yaml
assessment:
  id: ASMT-EDU-2026-10
  title: "EduNova production security assurance assessment"
  status: planned
  language: vi
  service: SECURITY_SECURITY_ASSURANCE
  criterion_set: "Internal Security Assurance Control Baseline v3"
  period:
    start_inclusive: "2026-10-01T00:00:00Z"
    end_exclusive: "2026-11-01T00:00:00Z"
  scope:
    environments: [production]
    services: [identity, course, payment, student-data]
    source_inventory_ref: INV-PROD-2026-10
    discovery_reconciliation_required: true
    exclusions: []
  objectives:
    - "Test design and operating effectiveness"
    - "Separate confirmed failures from evidence gaps"
    - "Document residual risk and remediation"
  requirements:
    - REQ-IAM-01
    - REQ-LOG-01
    - REQ-REL-01
    - REQ-DR-01
    - REQ-VULN-01
    - REQ-DATA-01
    - REQ-EXC-01
  methods: [inspection, reconciliation, controlled_test, inquiry]
  leads:
    assessor: assessor-role
    independent_reviewer: assurance-lead
    risk_owner: business-risk-owner
  evidence:
    manifest_ref: EVM-EDU-2026-10
    collection_status: not_started
  reporting:
    decision_status: pending
    factual_errors_escalation: true
    closure_requires_retest: true
```

On submission, update `planned` to the actual status and link real workpapers. Never write `assessment.status: passed` just because the YAML exists.

**Deliverable 3:** Assessment Plan with reviewers and source requirement versions.

## 10. Simulated Inventory: Defining Denominators and Asset Scope

For the lab, use a catalog of 12 registered production assets:

| Asset ID | Name/type | Fictional criticality | Owner |
|---|---|---|---|
| A01 | API gateway | High | Platform |
| A02 | Identity service | Critical | IAM team |
| A03 | Course API | High | Learning team |
| A04 | Payment service | Critical | Payments |
| A05 | Student database | Critical | Data platform |
| A06 | Analytics API | Medium | Analytics |
| A07 | Object storage | High | Data platform |
| A08 | Admin portal | High | IAM team |
| A09 | Kubernetes control integration | Critical | Platform |
| A10 | CI/CD release controller | Critical | Release engineering |
| A11 | Central log collector | High | Security operations |
| A12 | Support SaaS tenant | Medium | Support owner |

**Simulated secondary source:** cloud organization audit discovers **A13 – a new production account for exams**, unregistered in CMDB or scanners. A13 may hold resources/identities subject to requirements; details are missing.

Proper handling:

1. Log A13 in **discovery reconciliation** with source and event ID.
2. Verify owner, environment, data, and creation timestamp.
3. Evaluate applicability for each requirement.
4. While data is incomplete, mark `scope_incomplete` or `unknown`; **never drop A13 to flatter the denominator**.
5. If severe exposure emerges, escalate per policy outside the assessment timeline.

**Two sets have distinct meanings:** 12 registered assets form the **documented inventory**; A13 is a **discovered but unclassified production account**. Never assert "all production assets = 12" when a reliable source reveals additional items.

### 10.1. One Asset Can Have Multiple Control Instances

IAM tests measure **grant events**, logging tests measure **log sources**, release tests measure **deployment events**, backup tests measure **recovery scenarios**. Never sum them into "number of compliant systems"—they are **different units of measurement**.

**Deliverable 4:** Asset Population Register and reconciliation table `registered vs discovered vs eligible vs unknown`.

## 11. Control Test Catalogue Before Collecting Data

| Test ID | Requirement | Population unit | Method | Expected result |
|---|---|---|---|---|
| T-IAM-01 | REQ-IAM-01 | Privileged grant event | Join grant–approval–scope/authority | Every grant meets applicable branch |
| T-LOG-01 | REQ-LOG-01 | Log source/asset | Source→ingest→retrieval/alert test | Mandatory events observable |
| T-REL-01 | REQ-REL-01 | Deployment event | Approval + digest + runtime audit | Approved version/scope matches runtime |
| T-DR-01 | REQ-DR-01 | Recovery scenario | Restore exercise + data reconciliation | RPO ≤ 15m and RTO ≤ 120m |
| T-VULN-01 | REQ-VULN-01 | Release image | Digest-based scan + disposition | No unresolved blocking findings |
| T-DATA-01 | REQ-DATA-01 | Sensitive data storage | Policy inspection + negative access | Appropriate encryption and access rights |
| T-EXC-01 | REQ-EXC-01 | Exception record | Authority, scope, expiry, tests | Valid, governed exceptions |

### 11.1. Designing Falsification-Focused Tests

For example, T-IAM-01 should test:

- **Positive:** grant with valid pre-grant approval matching scope.
- **Negative:** grant approved for read-only yet actually granted admin.
- **Temporal:** post-grant approval cannot pass as pre-approval.
- **Emergency:** evaluated under emergency rules, never disguised as normal.
- **Bypass:** grants via cloud API/console lacking tickets remain in population.
- **Data gap:** approval source log dropped during event window → inconclusive or confirmed fail depending on full evidence.

Record **expected/actual and evidence refs**, never just a "tested" checkbox.

## 12. Evidence Request List: Asking for the Right Information

An **Evidence Request List (ERL/PBC list)** can go to each owner:

| Request ID | Requested content | Primary source | Quality checks |
|---|---|---|---|
| EREQ-01 | Export all October privileged IAM grant events | Cloud/IdP audit | Pagination, account coverage, event IDs |
| EREQ-02 | Approval decisions and delegation history | Change/IAM workflow | Actor, authority, version, timestamps |
| EREQ-03 | Log source inventory and ingest/retrieval data | SIEM, agent health | Expected sources vs observed sources |
| EREQ-04 | Production deployment events including manual/emergency | CI/CD, orchestrator/cloud audit | Digest, target, actor, sequence |
| EREQ-05 | Source/build provenance, tests, scans by digest | Registry, build system | Subject binding, signer/trust |
| EREQ-06 | Restore test results and BIA objectives | Backup/DR team | Measured RPO/RTO, integrity, dependencies |
| EREQ-07 | Vulnerability reports and dispositions | SCA/container scanner + GRC | Tool version, DB freshness, finding refs |
| EREQ-08 | Storage/IAM configs and data classification | Cloud API + data inventory | Actual state, account/region completeness |
| EREQ-09 | Exception approvals, conditions, expiry | GRC/exception register | Authority, timebox, risk review |
| EREQ-10 | Asset registry and independent discovery | CMDB + cloud org inventory | A13 reconciled, accurate effective dates |

Specify **format**, **period**, **time zone**, **subject IDs**, **exporter**, **query filters**, and **secure storage path**. An email screenshot saying `APPROVED` does not replace approval event history.

### 12.1. Short Evidence Request Email Template

> "For REQ-IAM-01 in ASMT-EDU-2026-10, please export all production privileged grant events across [2026-10-01, 2026-11-01) UTC, including event ID, identity, resource, before/after privileges, actor, timestamp, and source query; along with matching approval events and delegation history. If the source experienced outage intervals or restricted permissions, explicitly note them so the assessor does not mistake empty data for zero grants."

In real organizations, **do not attach credentials/PII or unnecessary secrets**. Use an access-controlled evidence store.

**Deliverable 5:** Evidence Request List and tracking ledger `requested/received/validated/missing`.

## 13. Evidence Manifest and Protecting Traceability

An **evidence manifest** indexes links between evidence and claims/tests/subjects along with collection timestamps.

Example:

```yaml
evidence_manifest:
  id: EVM-EDU-2026-10
  assessment_ref: ASMT-EDU-2026-10
  source_period:
    start_inclusive: "2026-10-01T00:00:00Z"
    end_exclusive: "2026-11-01T00:00:00Z"
  items:
    - evidence_id: EV-IAM-GRANTS-01
      requirement_ref: REQ-IAM-01
      test_ref: T-IAM-01
      source_system: cloud-iam-audit
      query_ref: Q-IAM-GRANTS-2026-10
      subject_population_ref: POP-PRIV-GRANTS-2026-10
      collected_at: "2026-11-04T10:00:00Z"
      source_event_time_semantics: utc
      content_integrity_ref: "checksum-record-001"
      collection_status: received
      completeness_status: pending_reconciliation
    - evidence_id: EV-REL-DEPLOY-01
      requirement_ref: REQ-REL-01
      test_ref: T-REL-01
      source_system: production-deployment-audit
      query_ref: Q-DEPLOY-2026-10
      subject_population_ref: POP-DEPLOY-2026-10
      collected_at: "2026-11-04T11:00:00Z"
      collection_status: received
      completeness_status: pending_reconciliation
  reviewer: independent-assurance
  manifest_status: draft
```

**This is a simulation**, not a real production release record. The checksum ID is a fictional reference and does not prove data integrity by itself.

An evidence item should record:

- **Source system and identity/role** used for export.
- Query/filters/pagination, scope, account/tenant/region.
- `event_time`, `ingested_at`, `collected_at`, `evaluated_at` where relevant.
- Subject: asset ID, identity ID, artifact digest, deployment ID, or test case ID.
- Tool, rule, schema, source policy versions.
- Record IDs and retrieval instructions.
- Integrity metadata / tamper-detection commensurate with assurance level.
- Retention, access permissions, evidence usage log.

**Hashes do not prove completeness.** A hash verifies a file wasn't altered post-hashing, yet an export missing a cloud account can still have a completely valid hash.

## 14. Data Quality Verification Workflow

Before running tests, the assessor evaluates **input evidence reliability**.

| Check | Question | Common fail modes |
|---|---|---|
| Source authenticity | Came from an authoritative source? | Unprovenanced self-made screenshots/files |
| Population completeness | Covers all assets/events/accounts/regions? | Scanner misses A13; API drops pages |
| Schema | Fields/versions interpreted correctly? | Provider altered enum or field names |
| Uniqueness | Duplicate IDs and double-counting? | Retried event counted as two grants |
| Temporal integrity | Clocks and ordering trustworthy? | Clock skew, late arrivals |
| Relevance | Report matches subject and criterion? | Scanned image A, deployed image B |
| Freshness | Evidence valid for period and point-in-time? | Snapshot taken only after period |
| Access limitation | Did exporter have sufficient permissions? | API returned empty set due to missing token scope |
| Control independence | Can rule editors self-certify PASS? | Rules/gates altered without audit |
| Retention/retrieval | Can records reopen post-audit? | Expired object links, purged files |

### 14.1. Missing Data Does Not Equal Zero Violations

If the SIEM collector dropped logs for 2 hours, "saw no anomalies during those two hours" **does not prove zero anomalies occurred**. Record `INCONCLUSIVE` for dependent claims, open a telemetry finding if coverage is required, and assess blind-spot risk.

If a cloud API returns 0 resources while the org audit confirms an active account, check **permissions and pagination** before logging "0 violations".

### 14.2. Evidence Cutoffs and Late-Arriving Events

Each dataset needs a period end and a **cutoff** for data completeness, e.g., `[2026-10-01, 2026-11-01)` UTC. If an October event arrives after report sign-off, apply a **reconciliation/restatement** process with versioning and rationale—never silently rewrite history.

**Deliverable 6:** Evidence Quality Checklist recording `accepted`, `supplement_required`, `rejected`, or `unknown`.

## 15. Practice Dataset A — 14 Privileged Grant Events

Assume IAM audit sources confirm **14 in-scope grant events** in October after deduplication and completeness checks. Fictional evaluation outcomes:

| Outcome group | Count | Details |
|---|---:|---|
| Normal grants with valid, scope-matching pre-grant approval | 11 | PASS |
| Emergency grant under valid emergency path with incident and timely post-review | 1 | PASS under emergency policy |
| Normal grant issued before approval, violating requirement | 1 | FAIL |
| Grant occurring during missing approval-log window | 1 | INCONCLUSIVE |
| **Total** | **14** | **12 PASS / 1 FAIL / 1 UNKNOWN** |

Illustrative records:

| Grant ID | Target/event | Approval/authority | Actual event | Outcome |
|---|---|---|---|---|
| PRV-001 | Grant read to admin-report | AP-001 scoped, 09:10 | Grant 09:20 | PASS |
| PRV-002 | Limited ops elevation | AP-002 matches policy/actor | Grant within window | PASS |
| PRV-012 | Admin grant via normal flow | AP-012 recorded post-grant | Grant 10:05; approved 10:45 | **FAIL** |
| PRV-013 | Emergency IR-029 | Emergency authority, log + review | Grant post incident declaration | PASS via emergency path |
| PRV-014 | Grant during approval-audit outage | Cannot fully verify | Real IAM grant event exists | **INCONCLUSIVE** |

IDs beyond these examples are assumed reconciled; do not invent extra records without evidence.

### 15.1. IAM Test Execution

1. Build `POP-PRIV-GRANTS-2026-10` from **cloud/IdP execution logs**, not from created tickets.
2. Verify account/region/source coverage and late data.
3. Match `principal_id`, `resource_id`, `permission_delta`, `actor_id`.
4. Classify normal/standard/emergency branches by events and policy.
5. Check approval `authorized_for_scope`, status, timestamp, expiry, and SoD.
6. Identify missing data and **never assume no approval existed** when audit logs dropped.
7. Verify post-grant effective privileges via IAM snapshots or safe tests if operating effectiveness is in scope.
8. Log failing/unknown records in workpapers and findings.

**Observation:** PRV-012 is a **confirmed deviation**; PRV-014 is an **evidence gap** regarding approval. If an independent source proves no valid approval ever existed, PRV-014 can transition to FAIL, yet never while evidence remains missing.

## 16. Practice Dataset B — 12 Production Deployments

Population `POP-DEPLOY-2026-10` comes from **orchestrator/cloud execution audits** reconciled against CI/CD and change trackers.

| Group | Count | Outcome |
|---|---:|---|
| Normal deployments with approval bound to exact artifact/environment | 9 | PASS |
| Emergency deployment with valid incident/authority and post-review | 1 | PASS under emergency path |
| Deployment digest mismatches approved digest | 1 | FAIL |
| Direct deployment lacking sufficient logs/manifest to conclude | 1 | INCONCLUSIVE |
| **Total** | **12** | **10 PASS / 1 FAIL / 1 UNKNOWN** |

Illustrative cases:

- **DEP-010:** urgent hotfix for active incident; valid runbook/incident ID and post-review per policy → PASS **emergency path**, never claiming normal pre-approval.
- **DEP-011:** approved for image digest `D1`, runtime runs `D2`. All scans/tests for D1 **do not automatically support** D2 → FAIL.
- **DEP-012:** cloud audit confirms direct deployment lacking full mapping to release manifest; approval source interrupted → INCONCLUSIVE on authorization status, investigate bypass.

### 16.1. Required Links for T-REL-01

| Link | Evidence |
|---|---|
| Change/request | Change ID, approved target, scope |
| Source/build | Commit/repo and build provenance |
| Artifact | Registry digest, release manifest |
| Security tests | Test/scan results matching exact digest and policy |
| Approval | Actor, authority, decision, artifact binding, timestamp |
| Execution | Deployment ID, target, actor, actual run |
| Runtime | Artifact digest and config post-rollout |
| Emergency | Incident ID, emergency authority, rationale, post-review |
| Monitoring | Drift, post-release validation, negative tests |

**Never stop at `Approved=true` in a ticket.** Verify artifact/scope binding and validity timing.

## 17. Practice Dataset C — 8 Logging Subjects

For the 8 critical log sources defined under `REQ-LOG-01`:

| Outcome | Count | Explanation |
|---|---:|---|
| Event contract, ingest/retrieval, and health checks pass | 6 | PASS |
| A04/payment drops mandatory audit event due to parser filter | 1 | FAIL |
| A08/admin portal loses collector telemetry during window | 1 | INCONCLUSIVE |
| **Total** | **8** | **6 PASS / 1 FAIL / 1 UNKNOWN** |

**Recommended tests** (on fictional systems or simulated sources):

1. Read log-source catalog from asset inventory.
2. Compare expected event types against actual source logs.
3. Test **source → ingest → parse → detection → alert/case** if detection is in scope.
4. Test event retrievability within the period, not just `retention_days`.
5. Monitor log lag/drop counters and health alerts.
6. Document blind windows, owners, and assessment impact.

For A04, evidence proves a **parser filter dropped audit events** → FAIL. For A08, the **collector erred**, leaving insufficient data to know what happened during the outage; never mark PASS because of `0 alerts`.

## 18. Practice Dataset D — 4 Recovery Scenarios

Per the fictional BIA, four critical services target **RPO ≤ 15 minutes** and **RTO ≤ 120 minutes** in documented drill scenarios.

| Service | Measured RPO | Measured RTO | Evidence | Outcome |
|---|---:|---:|---|---|
| A02 / Identity | 9 min | 72 min | Restore + validation pass | PASS |
| A03 / Course API | 14 min | 105 min | Restore + validation pass | PASS |
| A04 / Payment | 23 min | 90 min | RPO exceeds limit | **FAIL** |
| A05 / Student database | Unverified | 80 min | Restore lacks consistency reconciliation | **INCONCLUSIVE** |

**Never compute RPO mechanically from the latest backup job timestamp.** RPO measures potential data loss / last consistent recoverable point relative to simulated failure time. RTO must measure to the **business-defined recovered operational state**, not merely process startup.

### 18.1. Recovery Test Procedure

1. Define simulated incident timestamp and expected dataset.
2. Pick a genuinely readable, consistent recovery point.
3. Restore into an authorized environment isolated from production where appropriate.
4. Verify DB integrity, key access, dependencies, and business APIs.
5. Measure **actual data loss** and **time to target functional state**.
6. Compare against effective BIA RPO/RTO.
7. Store runbooks, operators, timestamps, test data, and limitations.

A04 requires an RPO finding. A05 needs data proving a valid recovery point; passing RTO alone cannot pass the entire requirement.

## 19. Practice Dataset E — 10 Production Images

During the period, 10 image/release subjects fall under `REQ-VULN-01`.

| Group | Count | Outcome |
|---|---:|---|
| Sufficient scan/triage evidence and zero unresolved blocking findings | 7 | PASS per release policy |
| Unresolved blocking findings present on deployed artifact | 2 | **FAIL** |
| One image lacks scan matching exact runtime digest | 1 | **INCONCLUSIVE** |
| **Total** | **10** | **7 PASS / 2 FAIL / 1 UNKNOWN** |

An image showing `0 critical` may still fail if scanned on the wrong digest or the tool erred. A `false_positive` flag is valid only with **policy-aligned rationale, reviewer, and evidence**. An approved exception never patches software flaws; separate **technical findings** from **disposition/risk decisions**.

**Illustrative retest:** after updating a dependency, verify the **running** image digest contains the new version, re-scan the exact subject, and verify relevant exploit/behavioral paths where appropriate.

## 20. Practice Dataset F — Data Protection and Exceptions

T-DATA-01 inspects data-protection configurations:

- **A07:** object storage has `encryption=true`, yet a public-sharing policy violates requirements → **confirmed FAIL** on access control despite encryption being on.
- **A05:** database uses approved key encryption in config snapshot, yet lacks evidence testing **decryption permissions and key management** under the broader claim → conclude solely on **encryption config snapshot**, insufficient for full key assurance.
- **A13:** new production account has unverified data and resource scope → **UNKNOWN applicability/coverage**, not `N/A`.

These are **per-asset illustrations** and do not add into Section 27's 48 observations across the five test streams because **units and populations differ**.

### 20.1. Two Fictional Exceptions

| Exception | State | Meaning |
|---|---|---|
| EXC-001 | Time-bound approval for legacy app, yet compensating bypass tests incomplete | Decision exists; **cannot assert compensating control is effective** |
| EXC-002 | Expired yet finding stays unresolved | No longer counts as an active approved exception |

Verify whether the obligation source **permits exceptions**; GRC approval never overrides laws/contracts. Never erase technical FAILs just because an `exception_id` exists.

**Deliverable 7:** Workpapers T-IAM/T-LOG/T-REL/T-DR/T-VULN/T-DATA/T-EXC, each citing sources, subjects, and evidence.

## 21. Executing the Assessment in Sequence

A simple runbook **requiring no destructive production actions**:

1. **Kickoff:** confirm scope, requirement sources, and authority.
2. **Freeze criteria:** lock requirement/rule versions and status logic.
3. **Inventory reconciliation:** reconcile CMDB with cloud/IdP/orchestrator discovery, classify A13.
4. **Evidence collection:** receive exports with queries/filters, sources, timestamps, and permissions.
5. **Quality gate:** verify completeness, timestamps, duplicates, source health, access, and integrity.
6. **Design review:** confirm each control mitigates the right risk scenario.
7. **Operating tests:** execute test catalog across exact population rather than cherry-picking tickets.
8. **Negative/bypass verification:** verify denial paths, alternate paths, and safe failure modes.
9. **Record results:** log PASS/FAIL/INCONCLUSIVE/N/A per specific assertion.
10. **Challenge:** review facts with owners and check new evidence, never shifting criteria after seeing results.
11. **Risk/finding review:** analyze impact, root-cause hypotheses, actions, and owners.
12. **Conclusion:** identify supported claims and remaining limitations.
13. **Report/sign-off:** reviewer checks workpapers and sponsor receives conclusions.
14. **Handoff:** remediation, exceptions, retests, continuous monitoring, and reassessment dates.

### 21.1. Never Wait for the Final Report to Handle Critical Exposure

If checks reveal an abused root account or a public sensitive-data bucket risking active harm, trigger the authorized **escalation/incident workflow** immediately. Audit verification never justifies delaying containment until a final report is signed.

## 22. Illustrative SQL: Reconciling Grants and Approval Events

To study the logic, suppose the system normalized three tables:

- `grant_events(grant_id, principal_id, resource_id, permission_delta, event_time, grant_type)`.
- `approval_events(approval_id, principal_id, resource_id, approved_permission_delta, approver_id, decision, approved_at, valid_until)`.
- `delegations(approver_id, resource_id, role, effective_from, effective_until)`.

This query **identifies candidate approvals** for normal grants; it is insufficient alone to declare PASS because it lacks rules for inherited permissions, SoD, withdrawals, and data completeness.

```sql
WITH normal_grants AS (
  SELECT grant_id, principal_id, resource_id,
         permission_delta, event_time
  FROM grant_events
  WHERE grant_type = 'normal'
    AND event_time >= TIMESTAMPTZ '2026-10-01 00:00:00+00'
    AND event_time <  TIMESTAMPTZ '2026-11-01 00:00:00+00'
),
candidate AS (
  SELECT
    g.grant_id, g.principal_id, g.resource_id,
    g.permission_delta, g.event_time,
    a.approval_id, a.approved_at, a.approver_id,
    ROW_NUMBER() OVER (
      PARTITION BY g.grant_id
      ORDER BY a.approved_at DESC NULLS LAST
    ) AS rn
  FROM normal_grants g
  LEFT JOIN approval_events a
    ON a.principal_id = g.principal_id
   AND a.resource_id = g.resource_id
   AND a.approved_permission_delta = g.permission_delta
   AND a.decision = 'approved'
   AND a.approved_at < g.event_time
   AND (a.valid_until IS NULL OR g.event_time < a.valid_until)
)
SELECT grant_id, principal_id, resource_id, permission_delta,
       event_time, approval_id, approved_at, approver_id
FROM candidate
WHERE rn = 1
ORDER BY grant_id;
```

**Mandatory limitations to record in workpapers:**

- Does not yet check approvers against **delegation history**, risk tiers, or SoD.
- Does not check revoked approvals, post-decision edits, scope changes, or permission inheritance.
- String-comparing `permission_delta` may miss effective permission equivalents; needs canonicalization.
- Does not prove grant population completeness; requires source audit and late-event checks.
- A row lacking approval could be **confirmed FAIL** if approval sources are complete, or **INCONCLUSIVE** if sources dropped; this query alone cannot distinguish them.
- Emergency grants must follow a **separate policy**, never lumped into normal pre-approvals.

Learners should write **evaluation pseudocode** downstream of SQL to add authority, exception, data-quality, and evidence logic. Never deploy this query as a production rule unreviewed.

## 23. Checking Artifact Manifests and Runtime

A safe lab step is comparing exported fields:

```text
RELEASE ID: REL-2026-011
APPROVED DIGEST: D1
SCANNED DIGEST:  D1
DEPLOYED DIGEST: D2
RUNTIME DIGEST:  D2

Expected:
    approved_digest == scanned_digest == deployed_digest
Actual:
    D1 != D2
Conclusion:
    Subject mismatch: cannot claim D2 was approved/scanned.
```

In real systems, digests must be full cryptographic identifiers verified from registry/runtime. `D1`/`D2` here are **fictional symbols**, not SHA-256 values.

You can check an illustrative file via:

```bash
sha256sum release-manifest.json
```

This command outputs only the **current file's hash**, without authenticating origin, approver, signature, or artifact safety. Matching is meaningful only with **protected authoritative digests bound to exact subjects**.

For D2, assess risk, consider containment/redeploy, and collect tests/scans/approvals **for the exact digest**—never edit D1's approval to rubber-stamp D2.

## 24. Evidence Quality: Recording PASS/FAIL/UNKNOWN

Never use a single boolean `compliant=true/false` everywhere.

| Status | When used | Example |
|---|---|---|
| **PASS** | Specific condition supported by scoped/timely evidence and complete data | Grant with valid branch-matching approval |
| **FAIL** | Evidence confirms criterion violated | DEP-011 runs a digest different from approved |
| **INCONCLUSIVE** | Missing/untrustworthy evidence prevents determining condition | PRV-014 lacks approval audit window |
| **NOT_APPLICABLE** | Obligation genuinely does not apply, backed by applicability record | Human-only requirement inapplicable to service account per source |
| **EXCEPTION_MANAGED** | Time-bound governance disposition; does not alter technical FAIL | EXC-001 active yet compensating controls untested |
| **ERROR** | Collector/evaluator failed; never PASS | API permission denied |

**Never equate "no violation observed" with "proven compliant".** Recording PASS when evidence is missing misleads decision-makers.

### 24.1. Requirement Aggregation Rules

When a requirement represents an **AND** over mandatory subclaims:

- All subclaims pass with sufficient evidence → supports PASS in defined scope.
- Any subclaim FAILS → requirement unmet for that criterion.
- Zero FAILs, some subclaim UNKNOWN → top-level **INCONCLUSIVE**.
- N/A excludes items only upon verified **applicability**.

Simple averages never substitute for "every mandatory case satisfied".

## 25. Per-Test Workpaper Template

A workpaper should contain at minimum:

```yaml
workpaper:
  id: WP-EDU-IAM-001
  assessment_ref: ASMT-EDU-2026-10
  requirement_ref: REQ-IAM-01
  requirement_version: "internal-baseline-v3"
  test_ref: T-IAM-01
  purpose: "Verify authorization of production privileged grants"
  period:
    start_inclusive: "2026-10-01T00:00:00Z"
    end_exclusive: "2026-11-01T00:00:00Z"
  population:
    unit: privileged_grant_event
    authoritative_source: cloud-iam-audit
    population_ref: POP-PRIV-GRANTS-2026-10
    confirmed_count: 14
    completeness_review: "completed for named accounts"
    limitation: "Approval source log gap for PRV-014"
  procedure:
    - "Reconcile grant event inventory"
    - "Determine applicable normal/emergency branch"
    - "Match decisions, authority, timing and permission scope"
    - "Classify failures and unknowns"
  evidence_refs:
    - EV-IAM-GRANTS-01
    - EV-IAM-APPROVALS-02
  results:
    pass: 12
    fail: 1
    inconclusive: 1
    not_applicable: 0
  exceptions:
    - subject: PRV-012
      result: fail
      finding_ref: FIND-IAM-01
    - subject: PRV-014
      result: inconclusive
      data_gap_ref: DG-IAM-01
  assessor: assessor-role
  reviewer: independent-reviewer
  final_assessment: requirement_not_fully_met
  review_status: pending
```

The sample assumes **14 events were confirmed** and permissions/authorities on remaining cases were checked; in practice, learners must explain **which evidence justified that confirmation**. Refs do not link to real sources; this is a record template.

**Deliverable 8:** at least 5 workpapers with result breakdowns, 1 workpaper for data/exceptions, and 1 for log quality/coverage.

## 26. Sampling and Confidence in Conclusions

Small lab datasets allow **full-population testing**, whereas enterprises may have millions of events.

A proper sampling plan must:

- Establish complete population from authoritative sources.
- Stratify by risk: production admins, cross-account grants, emergencies, data exports, critical releases.
- Draw samples using a documented, reproducible method.
- State sample size, selection logic, exclusions, and limitations.
- Avoid sampling solely from `Closed` tickets or team-submitted deployments.
- Separate **sample observations** from universe-wide conclusions.
- Where feasible, run **full-population automated reconciliation** first, then deep-review risky samples.

A sample of 10 passing approvals **does not prove** 100% of grants were approved, especially when **out-of-band grants create no tickets**.

### 26.1. Never Invent Fake Confidence Numbers

Report **qualitative confidence** with rationale (e.g., `moderate` because population reconciled yet one data gap exists). Never state "96.7% assurance confidence" without a valid statistical model or approved organizational method.

## 27. Aggregating Results per Test Without Blindly Summing Across Controls

Five dataset streams were designed for calculation practice:

| Control test | Population unit | PASS | FAIL | INCONCLUSIVE | Total |
|---|---|---:|---:|---:|---:|
| T-IAM-01 | Grant event | 12 | 1 | 1 | 14 |
| T-REL-01 | Deployment event | 10 | 1 | 1 | 12 |
| T-LOG-01 | Log source | 6 | 1 | 1 | 8 |
| T-DR-01 | Recovery scenario | 2 | 1 | 1 | 4 |
| T-VULN-01 | Image subject | 7 | 2 | 1 | 10 |
| **Total observations (mixed units)** | **Not a single shared population** | **37** | **6** | **5** | **48** |

Rates can be calculated **per individual population**:

\[
\begin{aligned}
\mathrm{IAM\ verified\ coverage}&=12/14\approx85.71\%,\\
\mathrm{Release\ verified\ coverage}&=10/12\approx83.33\%,\\
\mathrm{Logging\ verified\ coverage}&=6/8=75\%,\\
\mathrm{DR\ verified\ coverage}&=2/4=50\%,\\
\mathrm{Vulnerability\ verified\ coverage}&=7/10=70\%.
\end{aligned}
\]

Illustrating across all 48 observations, 37/48 ≈ **77.08%** is the **share of PASS-evidenced results across a heterogeneous observation set**, **not "77.08% system compliant"**, security probability, or general risk score. Retain **6 FAIL and 5 INCONCLUSIVE**, alongside the A13 data/scope gap outside the five locked populations.

**Conclusion:** for requirements stating "all events/subjects comply", every row with a FAIL blocks declaring the overall requirement met, even when most observations pass.

## 28. Writing Findings: Criterion–Condition–Cause–Effect–Evidence

A finding should contain:

1. **ID and severity/prioritization** per organizational methodology.
2. **Criterion:** effective requirement and version.
3. **Condition:** observed state, event/asset ID, and timestamp.
4. **Scope/population:** tested targets, affected subset, and unknowns.
5. **Cause:** verified root cause or **root-cause hypothesis** to investigate.
6. **Effect/risk scenario:** plausible security and business consequences.
7. **Evidence:** sources, queries, run IDs, reviewers, and references.
8. **Immediate response:** containment if needed, proper escalation.
9. **Recommendation/action:** root fix and preventive controls.
10. **Owner, due date, and retest criteria:** accountable person and closure bar.

Structured finding example:

```yaml
finding:
  id: FIND-REL-01
  title: "Production deployment digest differs from approved artifact"
  requirement_ref: REQ-REL-01
  criterion_version: internal-baseline-v3
  severity: high
  condition:
    deployment_id: DEP-011
    approved_digest: D1
    observed_runtime_digest: D2
    observed_period: "2026-10"
  population_ref: POP-DEPLOY-2026-10
  evidence_refs:
    - EV-DEPLOY-AUDIT-011
    - EV-APPROVAL-011
    - EV-RUNTIME-DIGEST-011
  cause:
    status: hypothesis_pending
    hypothesis: "Gate checks approval status but not subject digest"
  risk:
    scenario: "An unreviewed artifact reaches production"
    impact_review_ref: RISK-REL-011
    residual_risk: pending_review
  action:
    immediate: "Assess exposure and decide containment under change authority"
    permanent: "Bind authorization and security tests to runtime digest"
    owner: release-engineering
    due_at: "2026-12-05"
    retest_ref: RETEST-REL-011
  governance:
    reviewer: independent-assurance
    closure_status: open
```

`D1`/`D2` are simulated symbols. **Never claim the cause is a missing gate check** before reading the gate/policy config; that remains a testable hypothesis.

### 28.1. Evidence-Gap Findings Also Require Management

For PRV-014 or A08:

- Data is insufficient to conclude on grant/logging outcomes.
- Identify the source of loss, duration, and affected scope.
- Inspecting an alternate source may partially help without over-extrapolating.
- Open a **data-quality issue** with owner and deadline.
- Evaluate whether log loss **itself violates** REQ-LOG-01.

**An UNKNOWN verdict must never default to FAIL**, unless the requirement explicitly mandates evidence availability as a required criterion and evidence proves that criterion was broken.

## 29. Examples of Findings Arising from the Lab

| Finding/Gap ID | Observation | Handling direction |
|---|---|---|
| FIND-IAM-01 | PRV-012 post-grant approval | Investigate grant path, SoD, fix workflow, retest |
| DG-IAM-01 | PRV-014 missing approval audit | Restore source, reconcile independently, assess exposure |
| FIND-REL-01 | DEP-011 digest mismatch | Inspect release gate, artifact/provenance, containment |
| DG-REL-01 | DEP-012 unreconcilable direct deploy | Inspect bypasses, logs, and authority |
| FIND-LOG-01 | A04 parser drops mandatory event | Fix parser/route, end-to-end synthetic test |
| DG-LOG-01 | A08 collector loses telemetry | Fix source health, inspect blind window |
| FIND-DR-01 | A04 RPO 23 min > 15 min | Review backup/replication design, test consistent points |
| DG-DR-01 | A05 unverified post-restore data | Add consistency checks |
| FIND-VULN-01/02 | Two images carry unresolved blocking findings | Risk/impact, fix/rebuild/re-scan by digest |
| DG-VULN-01 | One image lacks runtime-bound scan | Collect provenance/scan matching exact subject |
| FIND-DATA-01 | A07 public access violates requirement | Containment, policy fix, negative tests |
| DG-SCOPE-01 | A13 incompletely inventoried | Reconcile account and applicability |

**All items are fictional exercises.** Real assessments never assign severity arbitrarily from descriptions; apply risk criteria, asset criticality, exposure, exploitability, impact, and obligation sources.

**Deliverable 9:** Finding Register and Data Quality Register; never drop `unknown` items when writing executive summaries.

## 30. Risk Assessment and Remediation Prioritization

Moving from a finding to a treatment decision requires weighing:

| Question | How to assess |
|---|---|
| **Assets and data** | Does it touch login, payments, students, secrets, or logs? |
| **Exposure** | Internet, internal, vendor, API, service identity, and trust boundaries? |
| **Exploitability** | Are exploit preconditions, accounts/permissions, bypass paths real? |
| **Business impact** | BIA, disruption, data corruption/loss, recoverability |
| **Control coverage** | Which preventive/detective/corrective layers actually work? |
| **Detection capability** | Do log sources observe it or is there a blind spot? |
| **Time** | How long has it existed, was it exploited, are obligation deadlines near? |
| **Uncertainty** | What remains unverified and what happens if assumptions fail? |
| **Decision authority** | Who can accept risk or halt the feature? |

For example, **FIND-DATA-01** on a public bucket holding sensitive data may demand **immediate escalation** per workflow—never queue it behind fixing dashboard metadata simply because the dashboard has more small tickets.

Risk scores or colors aid prioritization, yet never replace contextual analysis. **Never fabricate a risk-reduction percentage** from asset PASS rates.

### 30.1. Risk Treatment and Source Requirements

Four common treatments: **mitigate/reduce**, **avoid**, **transfer/share via valid mechanisms**, and **accept within authority**. None erases legal/contractual obligations. Where mandatory clauses forbid exceptions, internal sign-offs cannot declare compliance.

## 31. Remediation, Compensating Controls, and Retesting

When an owner proposes remediation, define **closure conditions** beforehand:

| Finding | Implementation proof | Required retest |
|---|---|---|
| Out-of-order IAM approval | Workflow change and deploy audit | New unapproved normal grant blocked/detected; test SoD and direct API |
| DEP-011 mismatch | Gate policy/manifest diff | Test approved D1, deploy D2 → deny; runtime digest reconciliation |
| A04 logging parser | Parser config/version deploy | Synthetic event source→ingest→alert/case, historical retrieval |
| A04 DR RPO | Backup/replication update | Restore consistency and RPO ≤ 15 min, RTO ≤ 120 min |
| Vulnerable images | Dependency fix, rebuilt artifact digest | Re-scan exact runtime digest, risk-based validation |
| A07 public storage | ACL/policy fix and apply event | Negative access paths + cross-account checks |
| A13 coverage | Account onboarding, inventory pipeline | New account appears in scanner per SLA, unknowns flagged |

**Remediation deployed** does not equal **verified**. Closure needs evidence **on the exact runtime/subject and population**, an appropriate reviewer, and documented residual risk.

### 31.1. Exceptions Are Not a Way to Rewrite PASS

If a legacy system cannot fix immediately, the control owner may propose **compensating controls** and a **time-bound exception** per policy. Dossier must document:

- Does the criterion/source permit exceptions?
- Rationale, alternatives, risk scenario, and business impact.
- Scope, owner, and properly authorized approver.
- Compensating controls, negative/bypass tests, and limitations.
- Expiry/review triggers, root-fix plan, and exit criteria.

Even with a valid exception, the **technical condition may still FAIL**. Reports must separate `technical_status` from `governance_disposition`.

## 32. Assurance Argument: Which Claims Are Supported?

An assessment is more than a status table; it links results to **claims and arguments**.

```mermaid
flowchart TD
    C["Top claim: controls meet objectives in scope/period"] --> I["Subclaim IAM authorization"]
    C --> L["Subclaim logging observability"]
    C --> R["Subclaim release authorization"]
    C --> D["Subclaim recovery objectives"]
    C --> V["Subclaim vulnerability handling"]
    C --> S["Subclaim data protection"]
    I --> E1["Events, approvals and authority evidence"]
    L --> E2["Source/ingest/retrieval tests"]
    R --> E3["Digests, approvals, runtime events"]
    D --> E4["Restore evidence and RPO/RTO"]
    V --> E5["Scan + disposition + runtime digest"]
    S --> E6["Cloud policy/IAM and negative access"]
    E1 --> U["Findings and unknowns to disclose"]
    E2 --> U
    E3 --> U
    E4 --> U
    E5 --> U
    E6 --> U
```

From the lab dataset:

- IAM: **1 confirmed FAIL**, 1 INCONCLUSIVE.
- Logging: **1 confirmed FAIL**, 1 INCONCLUSIVE.
- Release: **1 confirmed FAIL**, 1 INCONCLUSIVE.
- Recovery: **1 confirmed FAIL**, 1 INCONCLUSIVE.
- Vulnerability: **2 confirmed FAIL**, 1 INCONCLUSIVE.
- Data: A07 confirmed FAIL; A13 scope unclear.
- Exceptions: EXC-001 has untested compensating controls; EXC-002 expired.

Because multiple mandatory subclaims are unproven or violated, **you cannot conclude all controls pass**. An accurate conclusion states **support levels per subclaim**, never averaging PASSES into a blanket endorsement.

### 32.1. Sample Confidence Statement

> "We hold sufficient evidence to identify specific deviations across IAM, logging, release, recovery, vulnerability, and data protection. Confidence in any claim that 'all of production meets requirements' is bounded by missing-evidence gaps and A13's incomplete applicability. PASS results apply strictly to the tested populations, periods, and methods."

This states **inferential limitations**, not a probability score. When issuing an internal assurance rating, cite the **approved rating methodology and criteria**.

## 33. Writing a Concise Executive Report Without Hiding Limitations

Sample **executive report**:

> **Assessment:** ASMT-EDU-2026-10 — EduNova platform security assurance.  
> **Scope:** defined production systems and test populations; period 2026-10-01–2026-10-31 UTC.  
> **Criteria:** Internal Security Assurance Control Baseline v3 (fictional).  
> **Overall conclusion:** **Insufficient basis to confirm all objectives are met**. Substantiated deviations and evidence gaps exist; test results do not equate to compliance certification.  
> **Main facts:** T-IAM 12/14 PASS, T-REL 10/12, T-LOG 6/8, T-DR 2/4, T-VULN 7/10; totaling 6 FAIL and 5 UNKNOWN across five heterogeneous observation sets. A07 public policy fails; account A13 awaits reconciliation.  
> **Immediate decisions:** prioritize assessing and containing data/privilege exposures, assigning risk owners and change authorities.  
> **Evidence limitations:** A08 lost telemetry, PRV-014 and DEP-012 have source gaps, A05 restore consistency unproven, one image lacks digest-matched scan, A13 lacks full applicability.  
> **Next actions:** owners confirm findings, fix root causes or file valid exceptions, independent retests, track deadlines, and re-report.

In real reports, "main facts" attach **evidence refs and technical appendices**, never relying solely on the writer's prose.

### 33.1. Reporting Rules

- State **what passed, what failed, and what was inconclusive**.
- State **period, population, source versions, and test limitations**.
- Separate **technical assessments** from **business/risk decisions**.
- Never convert **approved exceptions** into passed compliance.
- Name **owners and needed decisions**, avoiding color-only traffic lights.
- When sources are incomplete, never insert **fake approval signatures** in templates.

**Deliverable 10:** Executive Report, technical appendix, and evidence index.

## 34. Approving Conclusions and Right of Reply on Findings

Once the assessor finishes workpapers:

1. **Fact check with control owners:** verify resources, logs, timestamps, and accuracy.
2. **Technical challenge:** inspect queries, sources, samples, expected/actual, and bypasses.
3. **Risk review:** business/risk owners confirm impacts and decide treatments within authority.
4. **Independent assurance review:** check conclusions do not exceed evidence.
5. **Management response:** owners agree/disagree, supply counter-evidence and remediation plans.
6. **Report version/sign-off:** lock report version, record diffs and approver identities.
7. **Handoff action register:** findings, unknowns, exceptions, and retests with owners/deadlines.

An owner **disputing a finding** does not make it vanish. If valid new evidence arrives, the assessor evaluates it and updates workpapers/reports with **revision history**. Unresolved disagreements are logged and escalated per process.

### 34.1. Never Approve Beyond Authority on Obligations

Risk owners can decide temporary handling of residual risks per policy, yet **lack default authority to waive legal/contractual requirements**. Assessments should cite exact obligation sources and proper authorities rather than stamping "CISO accepted" on everything.

## 35. Retest Planning and Continuous Assurance Handoff

An assessment pays off when findings feed **remediation and monitoring**, rather than ending with a PDF email.

An action tracker:

| Action ID | Finding/Gap | Owner | Validation trigger | Closure criteria |
|---|---|---|---|---|
| ACT-01 | PRV-012 post-grant approval | IAM owner | Workflow/gate changed | Unapproved normal grant test blocked |
| ACT-02 | DEP-011 D1/D2 mismatch | Release owner | Release gate deployed | Digest mismatch denied, logs complete |
| ACT-03 | A04 missing logging | Security operations | Parser fix | Synthetic event traverses full path |
| ACT-04 | A04 RPO 23m | DR owner | Replication/backup update | Restore test meets RPO/RTO |
| ACT-05 | Blocking vulnerability images | App owners | New image built | Scan/retest matches exact runtime digest |
| ACT-06 | A07 public policy | Data/platform owner | Cloud policy fix | Negative access paths blocked |
| ACT-07 | A13 unscanned | Cloud governance | Inventory sync | Account discovered and evaluated |
| ACT-08 | A08/PRV-014/DEP-012 data gaps | Evidence owners | Source restored | Population/evidence reconciled |

The system should record:

- `implemented_at` when fixes ship.
- `retested_at` when verified.
- `verified_closed_at` when reviewer agrees criteria are met.
- `reopened_at` upon regression or invalidated evidence.
- `exception_expires_at` when temporary approvals expire.

**Never auto-close on PR merge or ticket Done.** A code fix can affect multiple assets or introduce new failure modes; test per scope and risk.

### 35.1. Transitioning from Periodic to Continuous Assessment

From the lab findings, design:

- **Event-driven checks** for IAM grants, release/deployment digests, and cloud policy changes.
- **Scheduled health checks** for log collectors and scan coverage.
- **Periodic independent exercises** for backup restores and RPO/RTO.
- **Exception expiry alerts** and compensating-control effectiveness reviews.
- **Evidence retention/lineage** and query reproducibility.
- **Drift/reassessment triggers** when assets, requirements, dependencies, or source schemas change.

"Continuous" does not mean running every check every second. Design cadences around risk, source systems, and detection capability, disclosing **latency and blind spots**.

## 36. Assembling Deliverables and Assessment Dossier Structure

A **suggested dossier layout for learners** (without needing to create actual files in the module workspace):

```text
ASMT-EDU-2026-10/
  01-plan/
    assessment-plan.md
    criteria-and-applicability.md
    raci.md
  02-scope/
    asset-inventory.csv
    population-reconciliation.md
    threat-control-mapping.md
  03-evidence/
    evidence-request-list.md
    evidence-manifest.yml
    quality-checks.md
  04-tests/
    wp-iam.md
    wp-logging.md
    wp-release.md
    wp-recovery.md
    wp-vulnerability.md
    wp-data-exceptions.md
  05-analysis/
    findings-register.md
    data-quality-register.md
    risk-assessment.md
    claim-argument-evidence.md
  06-report/
    executive-report.md
    reviewer-comments.md
    action-tracker.md
    retest-plan.md
```

**Paths in the code block are fictional exercise placeholders.** Under module content guidelines, workers author **only the assigned Markdown lesson**, without creating these files on disk.

### 36.1. Naming and Linking Standards

- Use durable IDs: `ASMT`, `REQ`, `CTRL`, `POP`, `TEST`, `EV`, `FIND`, `ACT`.
- Every workpaper links to **criteria and evidence**.
- Every finding identifies **workpaper/test and affected subjects**.
- Every remediation links **change/deployment ID and retest evidence**.
- Every report records **version, issued_at, reviewers, scope limitations**.
- Never place sensitive secrets, access tokens, or real student data in packages.

## 37. Self-Assessment Rubric for Practice Deliverables

Self-score **0–3 points** per category; this is a learning rubric, not an audit standard or certification.

| Criterion | 0 — Missing | 1 — Basic | 2 — Well-grounded | 3 — Strong |
|---|---|---|---|---|
| **Scope/requirements** | Unclear scope | List without sources | Criteria, versions, applicability | Handles scope shifts and A13 |
| **Threat/control mapping** | Checklist only | Controls without risk | Scenarios and objectives | Covers bypasses and assumptions |
| **Population** | Ticket/scanner rows only | Unreconciled denominator | Clear sources and counts | Independent discovery + unknowns |
| **Evidence quality** | Scattered screenshots | IDs lacking lineage | Sources/times/queries and validation | Reproducible with gap management |
| **Test design** | Happy path only | A few tests | Criteria-aligned, negative/bypass | Design + operating + data failures |
| **Results** | Blanket PASS | Counts dropping UNKNOWN | Accurate PASS/FAIL/INCONCLUSIVE | Scope/time and independent challenge |
| **Findings/risk** | Unsubstantiated | Generic bug descriptions | Criterion/condition/evidence/impact | Root causes, alternatives, risk authority |
| **Conclusion/report** | Claims all compliant | Conclusion lacks limits | Claims with evidence and limits | Complete decisions and disagreement trail |
| **Retest/handoff** | None | Remediation plan only | Owners, due dates, tests, evidence | Reopen triggers and continuous monitoring |

**Maximum 27 points** across nine categories. High totals **cannot offset critical errors** like lacking evidence access rights or declaring safety despite confirmed critical findings. Reviewers must inspect substance and authority.

### 37.1. Conditions Disqualifying Completion

- Using lab data to declare a real system compliant.
- Dropping A13 or UNKNOWN from scope without an applicability decision.
- Failing to distinguish pre-event and post-event approvals.
- Using D1's scan to prove runtime D2.
- Turning exceptions/accepted risks into technical PASS.
- Closing findings solely because remediation tickets are Done.
- Inventing % risk-reduction figures from PASS ratios without valid models.
- Reporting "all requirements met" while unresolved FAILs persist.

## 38. Common Pitfalls When Running an Assurance Assessment

| Anti-pattern | Consequence | How to avoid |
|---|---|---|
| **Scope by convenience** | Evaluates only easy-to-pull assets | Independent population reconciliation |
| **Checklist without criteria** | Unclear what PASS actually means | Clear requirement sources and assertions |
| **Evidence pile** | Many files matching wrong subjects | Manifests and traceability |
| **Screenshot-only approvals** | Unverified actor, authority, timing | Approval event/source history |
| **Scan instead of exploitability analysis** | Misjudges finding risk | Threat scenarios, context, and expert review |
| **Ticket-driven sampling** | Misses out-of-band deployments/grants | Start from execution events |
| **Unknown as pass** | False assurance | Separate missing-data workflow |
| **Current snapshot as period proof** | Misses mid-period drift | Event history, time semantics |
| **Averaging control scores** | Masks critical failures | Requirement logic and severity |
| **Approved exception as fix** | Technical gap concealed | Separate technical/disposition statuses |
| **Retest by implementer only** | Lacks independent challenge when needed | Risk-based independent reviews |
| **Silent report edits** | Cannot reproduce prior periods | Versioned reports/restatements |
| **Premature closure** | Flaws remain live | Verify actual state pre-closure |
| **Unsafe testing in production** | Causes new incidents | Authorization and isolated/synthetic tests |
| **No business owner engagement** | Findings go unaddressed | RACI, risk decisions, and accountability |

## 39. Extension Challenges to Increase Difficulty

After completing the baseline assessment, try these challenges:

1. **Late event:** post-report, cloud audit delivers an extra October grant. Write a revision policy and assess population/claim impact.
2. **New cloud account:** A13 is found to hold student data. Determine requirement applicability and tests to add.
3. **False positive:** scanner flags a blocking CVE while the package never loads at runtime; specify proving evidence beyond comments.
4. **Feature flag bypass:** approved release artifact D1 has a production flag enabling a sensitive feature; identify the release assurance gap.
5. **Emergency misuse:** a normal deploy is labeled emergency to skip reviews; design detection and response steps.
6. **Vendor attestation:** SaaS report covers shared platform only, omitting tenant configs; expand responsibility mapping.
7. **Detection blind spot:** SIEM ingests events yet fails to create cases; design synthetic paths, eliminate false negatives, and retest.
8. **Rollback incompatibility:** code rolls back while DB schema already changed; define recovery evidence and risks.
9. **Examiner challenge:** reviewer asks why `37 PASS / 48` isn't a compliance rate; defend conclusions using population units.
10. **Assurance case:** write a top-level claim with subclaims/evidence/counterevidence concluding non-compliance.
11. **Control redesign:** propose a guardrail preventing DEP-011 and find at least two remaining bypass paths to monitor.
12. **Risk acceptance limits:** draft a temporary governance decision for a gap, citing which obligations cannot be self-waived and when retesting must occur.

## 40. Final Pre-Submission Checklist

- [ ] Assessment ID, objectives, and assessment authority are explicit.
- [ ] Requirement sources, versions, applicability, and period are recorded.
- [ ] Populations from execution/asset discovery reconciled independently.
- [ ] Unclassified assets like A13 are logged, never hidden.
- [ ] Workpapers bind test IDs to evidence sources, subjects, and timestamps.
- [ ] Risk-appropriate positive/negative/bypass/failure modes tested.
- [ ] PASS, FAIL, INCONCLUSIVE, and N/A classified with justification.
- [ ] Exceptions never used to legitimize technical FAILs.
- [ ] Findings specify criteria, conditions, scope, risks, and evidence refs.
- [ ] Risk severity reviewed in context, not solely from tool numbers.
- [ ] Reviewer checked data quality, sampling, and avoided exceeding evidence.
- [ ] Management responses and disagreements handled with audit trails.
- [ ] Remediation owners, deadlines, and retest criteria recorded.
- [ ] Report states limitations, unknowns, and restatement capability.
- [ ] Evidence protected, free of real secrets/PII, with retention rules.
- [ ] Controls link cleanly into ongoing continuous assurance.

## 41. Key Takeaways

**Running an assurance assessment** does not mean running tons of scans and exporting green reports. It means **asking the right questions about security objectives, setting clear criteria and scope, collecting trustworthy evidence, testing falsification conditions, classifying results honestly, and driving accountable decisions**.

Core chain:

**Objectives + requirements → risk scenarios → scope/population → test plan → evidence requests/quality → execution + negative/bypass tests → PASS/FAIL/INCONCLUSIVE → findings/risk → claim–argument–evidence → management decisions → remediation/retest → continuous assurance.**

In **SECURITY_SECURITY_ASSURANCE**, a strong report articulates **what was proven, what was refuted, what lacked sufficient evidence, why those limitations matter, and who acts next**. Once a finding is fixed, **re-verify actual state and archive evidence**, rather than accepting "fixed" on faith.

For the EduNova lab, FAIL and UNKNOWN outcomes are not learner failures. **Identifying them accurately, bounding scope honestly, and making evidence-backed decisions are the primary learning outcomes.**
