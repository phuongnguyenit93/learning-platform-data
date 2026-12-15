# Framework Review in Security Assurance

An enterprise adopts a **control framework** to manage the security of its Java systems. Two years ago, the Security team selected controls, built mapping tables, and approved a baseline. Today, the architecture has added multi-tenant APIs, data-export queues, and a CI/CD pipeline in a new environment; yet several controls remain marked “met” because the old assessment was never updated. A recent audit discovers a worker can read customer data without checking tenant permissions.

The issue is not just one missing control. The enterprise must also ask: **Does the current framework still select the right objectives and controls? Which clauses still apply? Which evidence is stale? Which process is responsible for detecting changes? Who has authority to approve updates and accept residual risk?**

**Framework review** is the systematic evaluation of the **suitability, completeness, currency, implementation, assessment results, and governance mechanisms** of an organization's chosen control framework, in order to decide whether to **retain, tailor, extend, replace, or retire** corresponding parts.

Within the `SECURITY_SECURITY_ASSURANCE` module, this work serves the goal of **evidence-based evaluation** that a system meets security objectives: spanning from risk analysis, requirements, and security controls to testing, audits, remediation of findings, and continuous assurance in development and operations.

> **Principle:** A framework review is not repainting a compliance spreadsheet to look clean. It must answer **who the framework applies to, why, under which version, whether controls truly address risks, how valid current evidence is, and how gaps are handled**.

## 1. What Is a Framework and Why Review It?

A **security control framework** is a structure organizing objectives, requirement groups, or control measures to govern risk and assess protection across an organization or system. A framework may offer control catalogs, target outcomes, program structures, or assessment approaches.

In practice, enterprises may reference and apply sources such as:

| Reference Source | Primary Role in an Assurance Program | Notes During Review |
|---|---|---|
| **ISO/IEC 27001** | Information Security Management System (ISMS) requirements, covering risk assessment/treatment, governance, improvement | Inspect ISMS scope, requirements, and applicability decisions; do not equate one app with full ISMS certification |
| **ISO/IEC 27002** | Guidance on information security controls | Assess its use as a reference for design/implementation; do not treat every guideline automatically as a standalone obligation |
| **NIST Cybersecurity Framework (CSF)** | Structure of cybersecurity risk management outcomes and current/target profiles | Check profiles, expected outcomes, gaps, and evidence sources; CSF is not itself a certification |
| **NIST SP 800-53** | Catalog of security and privacy controls for systems/organizations | Confirm revision, baseline, tailoring, and environment-specific responsibilities |
| **NIST SP 800-53A** | Supports assessing controls using assessment methods and objects | Must tailor assessment procedures to system, scope, and risk |
| **CIS Controls** | Prioritized practice set helping organizations address common cybersecurity risks | Pick exact version, suitable tier/safeguards, and verify actual deployment |
| **OWASP ASVS** | Application security verification requirements usable for testing/reviews | Select version, clauses, and app scope; never infer certification from checked boxes |
| **Internal framework or baseline** | Controls and criteria issued by the enterprise for its own assets, products, or infrastructure | Confirm owners, update workflow, authority, and operational evidence |

Labels like *framework*, *standard*, *catalog*, or *guideline* **do not independently determine mandatory force**. A requirement becomes binding when issued internally, mandated by law/regulation, or incorporated by contract. Reviews must clarify the **source of obligations and exact adopted version**, never assuming all sources carry equal force.

### Distinguishing Five Related Activities

| Activity | Core Question | Output |
|---|---|---|
| **Framework selection** | Which framework should we reference/choose for our goals and context? | Selection decision and intended scope |
| **Framework adoption / tailoring** | Which clauses/controls apply, get added, or get excluded via process? | Baseline, profile, Statement of Applicability, or applicability list |
| **Control assessment** | Is a specific control designed, implemented, and operating effectively? | Test/audit evidence and findings |
| **Framework review** | Do our framework selection, adoption, mappings, assessments, and governance remain suitable and trustworthy? | Gap analysis, retain/revise/replace decisions, backlog, and reassessment schedule |
| **Audit / certification assessment** | Can a conclusion be issued under defined criteria, scope, and assessment rules? | Bounded report/opinion, findings, authorized decisions |

**Framework review examines control assessment outcomes, yet does not replace testing individual controls.** Conversely, a few passing control tests do not prove the chosen framework is right and complete for organizational risks.

## 2. What Must Actually Be Reviewed?

A strong framework review examines multiple layers simultaneously.

| Assessment Layer | Question | Signals to Inspect |
|---|---|---|
| **Purpose and objectives** | Does the framework still align with security objectives, obligations, and risk appetite? | Risk register, data classification, customer requirements |
| **Scope and assets** | Are assets, tenants, cloud, partners, and data flows covered? | Inventory, DFDs, service catalog, shared responsibilities |
| **Version and sources** | Do clauses, revisions, and referenced texts match adopted versions? | Version manifest, changelogs, active policy texts |
| **Applicability / tailoring** | What applies, is excluded, or substituted, and why? | SoA, baseline tailoring, profiles, approvals |
| **Control completeness** | Are controls missing for new risk scenarios, side paths, or critical assets? | Risk-to-control mapping, gap analysis |
| **Design / implementation** | Are controls placed at right trust boundaries and working as designed? | Architecture/code/config reviews, tests |
| **Operating effectiveness** | During the assessed period, did controls operate consistently? | Access reviews, logs, incident records, samples |
| **Evidence** | Is evidence current, complete, reliable, and bound to the right release? | CI/test reports, deployments, audit trails |
| **Findings, exceptions** | Do unmet areas have owners, risks, deadlines, and proper remediation? | Tickets, approvals, retests, residual risk |
| **Governance and improvement** | Who reviews, who approves, and what triggers the next review? | RACI, policy lifecycle, committee minutes |

Checking only “did we update to the newest framework version?” overlooks the larger question: **does our current framework cover the real system?** Conversely, checking only app tests misses weaknesses in governance, asset classification, accountability, or baseline tailoring.

## 3. When Should a Framework Review Happen?

Framework reviews typically combine a **periodic schedule** selected by risk and obligations with **trigger-driven reviews** upon significant change. Never treat “once a year” as a universal rule for all systems.

### Common Triggers

1. **Business/asset changes:** new products, markets, sensitive data classes, customers, or contractual duties.
2. **Architecture changes:** new APIs, queues, caches, tenants, cloud services, IdPs, CI/CD, vendors, or production environments.
3. **Framework/source updates:** new revisions, new requirements, updated guidance, or shifted assessment criteria.
4. **Threat landscape shifts:** new attack techniques, actively exploited vulnerabilities, or previously unexamined logic flaws.
5. **Incidents / audit findings:** incidents or audits revealing bypassed controls, flawed evidence, or missing governance.
6. **Control performance shifts:** rising exceptions, ignored alerts, incomplete access reviews, low retest rates, or disabled scanners.
7. **Org/ownership changes:** team handovers, vendor responsibility shifts, role/risk owner changes, or ISMS scope shifts.
8. **Risk assessment shifts:** changes in impact, threat frequency, or risk tolerance.

**An external document update rarely requires rewriting every control immediately.** First determine the **delta** between the active and proposed versions, applicable obligations, and system impact; then issue transition decisions, exceptions, or roadmaps.

### Review Depth and Prioritization

| Event | Selectable Review Scope | Rationale |
|---|---|---|
| New endpoint reading customer data | Review access control, audit logging, API security, and data boundaries | Introduces new access path and PII handling |
| CI/CD platform migration | Review supply chain, change management, identity/secrets, and evidence provenance | Release permissions and evidence origin change |
| Incident from missing tenant authz | Deep review of access control across APIs, workers, storage, and profiles/baselines | Control/coverage gap may be systemic |
| External framework update | Review source version, delta, applicability, mappings, and roadmap | Keep references and criteria current |
| Governance cycle due | Full review of objectives, scope, risk coverage, evidence, findings, and decisions | Sustain systematic assurance program |

**Combining full reviews and targeted reviews** focuses effort. However, targeted reviews must explicitly state what was **not** evaluated, avoiding claims that the entire program still passes.

## 4. Preflight for a Framework Review

Before evaluating controls, establish **assessment units and criteria**. Unscoped reviews easily produce misleading compliance results.

### 4.1. Establish Sources and Hierarchy of Obligations

Build a verified list:

- Which source documents apply: version, revision number, scope, and where authoritative originals reside.
- Why they apply: law, contract, issued policy, voluntary governance goal, or third-party demand.
- Relationships across sources: overlapping, supplemental, or conflicting criteria needing interpretation.
- Who holds authority to interpret/issue internal criteria; change handling process.
- Requirements ineligible for internal waivers because they stem from external obligations.

**Never claim “ISO/NIST/OWASP compliant” merely by referencing those names.** Conclusions must specify source, requirements, scope, method, and assessment basis; external certification or attestation is a separate process where applicable.

### 4.2. Lock System Scope

Document at minimum:

| Information | Illustrative Example |
|---|---|
| **Review ID** | `FR-2026-04` |
| **Business objective** | Protect multi-tenant order data |
| **Assets / systems** | `order-service`, `export-worker`, `order-db`, object storage |
| **Environments** | Production, plus test environments supporting verification |
| **Trust boundaries** | Client/gateway, gateway/service, service/queue/worker, worker/storage/tenant |
| **Assessment period** | Defined operational period and deployed release |
| **Reference baseline** | Approved source versions and internal baseline |
| **Out of scope** | Independent payment platform, if genuinely outside scope |
| **Owner and assessor** | Framework owner, control owners, reviewers, and risk owner |
| **Deliverables** | Gap report, updated mappings, decision/action list, and evidence |

An asset list missing workers or export storage invalidates conclusions even when every HTTP test passes. **Inventories and DFDs are inputs to framework reviews, not decorative appendices.**

### 4.3. Set Evaluation Criteria Before Inspecting Outcomes

A review must not relax PASS/FAIL rules after seeing weak evidence. For example, if an objective requires **every order read path to check tenant**, define the population—HTTP API, export, batch, and consumers—**before** calculating coverage.

Standardize statuses:

- `APPLICABLE` / `NOT_APPLICABLE` / `TO_BE_DETERMINED`: **applicability** status.
- `FULL` / `PARTIAL` / `GAP` / `UNKNOWN`: **control coverage** level.
- `PASS` / `FAIL` / `INCONCLUSIVE` / `NOT_TESTED`: **assessment outcome**.
- `OPEN` / `FIX_IN_PROGRESS` / `RETEST_PENDING` / `VERIFIED_CLOSED`: **finding** status.
- `APPROVED_EXCEPTION`: **risk decision**, never `PASS`.

Do not merge these into one `COMPLIANT=YES/NO` column, which hides applicability, execution depth, and conclusion confidence.

## 5. Iterative Framework Review Process

```mermaid
flowchart TD
    A["Initiate review: trigger, scope, owner"] --> B["Confirm sources, versions, obligations"]
    B --> C["Review risks, assets, threat model, and changes"]
    C --> D["Check applicability, tailoring, baseline/profile"]
    D --> E["Map requirement -> controls -> implementation"]
    E --> F["Assess design, implementation, operation, and evidence"]
    F --> G["Gap analysis, residual risk, exceptions"]
    G --> H["Propose retain / update / replace control/framework"]
    H --> I["Approve and plan transition"]
    I --> J["Implement, retest, verify, and monitor"]
    J --> K["Monitor triggers, versions, and next review"]
    K --> C
```

### Step 1 — Define Review Objective and Authority

Pose concrete questions: “Does the program still satisfy multi-tenant data protection goals?” or “Must the active baseline change as CI/CD switches platforms?”

Assign **review sponsor**, framework manager, assessors, subject-matter experts, control owners, and risk owners. Whoever proposes control updates does not automatically hold authority to approve **residual risk acceptance**.

### Step 2 — Confirm Source Versions, Changes, and Obligations

Reconcile selected source docs against versions used in mappings; note relevant changes. Never update references simply by bumping a version number while keeping old conclusions: **the same control ID can shift semantics, scope, parameters, and assessment procedures** across revisions.

When new editions appear, perform a **delta assessment** per significant change:

| Delta | Question | Potential Decision |
|---|---|---|
| New clause | Does the clause apply to our system/obligations? | Add requirement, control, tests/evidence |
| Stricter requirement text | Does the current control still satisfy it? | Add conditions and verification |
| Restructured / renumbered clause | Label change only, or semantic shift too? | Update mappings with rationale |
| Removed or merged clause | Does an internal risk still need control? | Keep internal control if needed; do not auto-delete |
| New technical guidance | Does it address an existing weakness? | Update guidelines/implementation |
| Changed assessment procedure | Does existing evidence remain suitable? | Update test plans and refresh evidence |

### Step 3 — Evaluate Risk Context and Framework Completeness

Compare the framework/baseline against the **risk register, threat model, assets, new obligations, and real findings**. Questions:

1. Are there new risk scenarios unaddressed by any requirement/control?
2. Were any controls picked solely from a “template baseline” while missing the primary exploit path?
3. Are risks underestimated due to stale asset inventories or impact data?
4. Does a requirement apply to one service or across all shared services/tenants?
5. Do preventive, detective, corrective, and recovery measures complement each other?
6. Which controls share one IdP, workflow, IAM, or log source and could fail together?

For instance, MFA reduces identity-spoofing risk yet **does not replace** object-level authorization for valid users. If a framework review treats MFA as the sole solution for BOLA risk, fix the **mapping logic**.

### Step 4 — Review Applicability and Tailoring

A framework provides objectives or control sets; organizations decide **which clauses apply, why, and within what scope**. Depending on source, outputs appear in a **Statement of Applicability (SoA)**, **CSF profiles**, **security control baseline/tailoring records**, or an equivalent internal register.

These records differ in structure yet share the same core purpose: **explaining selection and application**. During review:

- Never use `NOT_APPLICABLE` as an easy way to boost pass rates; require rationale tied to assets, clauses, and obligations.
- A control can be `APPLICABLE` yet **not yet implemented**, unverified, or temporarily handled otherwise.
- External obligations may disallow internal waivers; consult compliance/legal teams when needed.
- If legacy systems need transition roadmaps, require deadlines, owners, compensating measures, and authorized decisions.
- An internal control absent from a newer framework edition **may still need keeping** if current risk demands it.

### Step 5 — Inspect Mapping and Coverage

Maintain bidirectional links:

```text
Risk / security objective
   -> Requirement / selected framework outcome
   -> Internal control
   -> Implementation / owner / scope
   -> Test & assessment procedure
   -> Evidence / finding / residual risk
```

Reviews must catch:

- Requirements **with no control**.
- Controls with descriptions yet **no implementation** on critical paths.
- Implementations with **no tests**.
- Tests that **do not check the right objective/scope**.
- Evidence from **stale releases**, wrong environments, or outside assessment periods.
- Controls **inherited** from platforms/providers lacking proof of application-side duties.
- Framework mappings that are `SUPPORTING` or `PARTIAL` yet reported as `FULL`.

### Step 6 — Evaluate Control Quality and Effectiveness

Inspect key control groups across layers:

| Layer | Question | Evidence |
|---|---|---|
| **Design effectiveness** | When operating as designed, does the control mitigate the risk scenario? | Threat model, policies, standards, architecture reviews |
| **Implementation effectiveness** | Is the control enforced right in in-scope code/config/processes? | PRs, IAM/policy configs, negative tests, deploy records |
| **Operating effectiveness** | During the period, did the control operate rightly and consistently? | Audit logs, access reviews, incident/alert records, transaction samples |
| **Remediation effectiveness** | Post-fix, are root cause and original failure path eliminated? | Fix reviews, regressions/retests, and release proof |

**Missing evidence does not automatically prove control failure.** Mark `INCONCLUSIVE` when evidence is lacking; open an **evidence/process gap** finding. If live testing shows the control allows unauthorized access, that is a **control failure** handled per risk severity.

### Step 7 — Analyze Gaps and Residual Risk

Rank deviations by impact and urgency, not unfinished box counts. One gap in production privileges or customer data outweighs many low-risk documentation gaps.

For each finding, record **criteria, condition, evidence, cause (if verified), impact, owner, recommendation, due date, status, and retest method**. Never label every deficiency `HIGH` by gut feel; reference organizational risk methodology and context.

### Step 8 — Propose Retaining, Modifying, Extending, or Replacing the Framework

Reviews must yield **actionable decisions**, not just scores. Options:

| Decision | When Appropriate | Evidence / Constraints |
|---|---|---|
| **Retain** | Framework/baseline remains fit; deviations minor or governed | Bounded conclusions with sufficient evidence |
| **Tailor** | Certain clauses are inapplicable or need stricter context criteria | Rationale, obligations, approvals, new mappings |
| **Extend** | New risk scenarios, APIs, tech, or obligations lack controls | New risks/requirements, controls, and test plans |
| **Replace** | Current framework no longer fits goals or authorized shift to new source | Impact analysis, transition mappings, training/evidence plan |
| **Retire** | Control/asset gone, or validly replaced | Confirm zero remaining obligations/unhandled risks |
| **Defer with exception** | Cannot fix immediately yet risk is temporarily governed under authority | Owners, compensating controls, expiry, and review triggers |

**Never swap frameworks merely because a newer one has better marketing.** Weigh value, obligations, effectiveness of existing controls, migration risk, and evidence collection feasibility.

### Step 9 — Approve, Execute, and Verify Transitions

Approved decisions become an **action plan**: tasks, owners, resources, completion dates, passing criteria, evidence, and rollback plans if changes disrupt operations.

After updating controls, mappings/SoA/profiles, and tests, **retest** on the exact build/environment before closing findings. Never “close” gaps merely because a framework version bump was approved.

## 6. End-to-End Scenario: Framework Review for a Multi-Tenant Java Platform

Assume a system serving multiple tenants:

- `order-service` exposes `GET /api/orders/{id}`.
- `export-api` accepts requests to generate customer data exports.
- `export-worker` consumes queue messages, queries the database, and writes files to object storage.
- `identity-platform` issues user/workload identities.
- `ci-cd` builds, tests, and deploys production artifacts.

### 6.1. Diagram and Where the Framework Must Cover

```mermaid
flowchart LR
    U["User / Client"] --> G["API Gateway"]
    G --> O["Order Service"]
    G --> X["Export API"]
    O --> D[("Order DB")]
    X --> Q[("Export Queue")]
    Q --> W["Export Worker"]
    W --> D
    W --> S[("Object Storage")]
    S --> U
    I["Identity Platform"] -. "User/workload identity" .-> G
    I -. "Service identity" .-> W
    P["CI/CD"] -. "Build and deploy" .-> O
    P -. "Build and deploy" .-> W
```

**Easily missed flaw:** Gateway validates user tokens, yet the worker runs outside HTTP routes. If the worker trusts `tenantId` straight from queue messages, anyone able to publish messages or a compromised service can exploit exports. The framework review must inspect **trust boundaries at the queue/worker and file-download rights**, not just gateway `GET` tests.

### 6.2. Framework Review Matrix

The table below is a **hypothetical scenario**, not evidence of any real enterprise passing or failing.

| Framework Objective / Requirement Group | Selected Risks and Controls | Scope to Assess | Required Evidence | Illustrative Review Result |
|---|---|---|---|---|
| **Identity & authentication** | Token and workload authentication | Gateway, services, worker | IdP config, token validation tests, workload IAM | `PARTIAL`: worker identity unverified |
| **Access control / tenant isolation** | Object-level authorization; row scope | HTTP order read, export worker, DB, storage | Cross-tenant negative tests, data-flow review | `FAIL`: worker trusts `tenantId` in message |
| **Privileged access** | Least privilege, JIT/approval, and access reviews | IAM, DB roles, admins, CI runners | Entitlement inventory, approvals, period samples | `INCONCLUSIVE`: CI inventory incomplete |
| **Audit logging & monitoring** | Audit events and sensitive export alerts | API, worker, export download, SIEM | Log samples, rule tests, alert triage | `PARTIAL`: missing worker events |
| **Secure development** | SAST/SCA, security tests, policy gates | Build pipeline, source, release | Commit-linked CI reports, test failure gates | `PASS` within inspected pipeline scope |
| **Data protection** | Restrict object access/retention | Storage, signed links, exports | Storage policy, cross-tenant download tests | `NOT_TESTED` for legacy link paths |
| **Incident readiness** | Runbooks to revoke links/secrets, investigation | Export, identity, SOC/Operations | Exercises, escalation records | `PENDING`: scenario not yet drilled |

There is no basis to conclude “6/7 controls met” from this table, since several rows are **untested**, some are **composite objectives** rather than uniform units, and one severe authorization failure invalidates customer data-protection claims.

### 6.3. A Traceable Finding

| Field | Illustrative Value |
|---|---|
| **Finding ID** | `FR-FND-002` |
| **Criteria** | Internal requirement `REQ-AC-TENANT`: all data read/export flows must verify exact tenant and authorized actor |
| **Condition** | `export-worker` uses `tenantId` from payload without verifying job context |
| **Evidence** | Source review, queue publish permissions, and negative integration test in authorized environment |
| **Risk** | Cross-tenant data leakage via export files |
| **Root cause** | Assumed internal queue was trusted; verify specifics with owning team |
| **Owner** | Export team, collaborating with IAM/Platform |
| **Remediation** | Verify job and permissions from trusted source; restrict producers; block cross-tenant downloads |
| **Verification** | Test forged/wrong-tenant/expired-approval jobs; verify production artifacts |
| **Residual risk** | Untested legacy export paths and compromised-identity risk |

Framework reviews must **find program-level root causes** beyond patching code: why did baselines, risk mappings, test plans, or audit scopes miss the queue path? Should the internal framework add a general requirement “consumers handling sensitive data must verify permissions at point of use”?

### 6.4. Post-Review Proposal

A proposal might include:

1. **Retain** current IAM control group yet add workload and CI runner scope.
2. **Extend** authorization requirements to all HTTP/queue/batch/export paths, assigning owners per flow.
3. **Fix** `export-worker` and `object storage`, adding tenant-scoped negative tests.
4. **Increase** log-completeness checks and export-revocation drills.
5. **Update** risk register, internal baseline, mappings, evidence criteria, and architecture review checklists.
6. **Assign** owners, completion dates, reviews/approvals, and versioned retests.
7. **Document limits** for unevaluated areas; never report “framework fully compliant” before re-assessment.

## 7. Reviewing Framework Versions Without Losing Traceability

A distinct risk is **framework version drift**: external sources changed or internal controls were renamed, while systems and evidence still carry old mappings.

### What Must Delta Reviews Compare?

When moving from `baseline-v1` to `baseline-v2`, separate:

- **Changed wording:** phrasing shifted, yet did the target outcome change?
- **New requirement:** added or split requirement—are new controls/tests/evidence needed?
- **Removed/merged requirement:** clause gone, yet does internal risk persist?
- **Changed applicability:** did scope, system types, or application conditions shift?
- **Changed assessment method:** must tests or evidence objects be updated?
- **Changed owner/responsibility:** did the control move from platform/vendor to app or vice versa?
- **Changed evidence freshness:** do old release tests still hold?

You can tabulate:

| Old reference | New reference | Delta type | Impact | Action |
|---|---|---|---|---|
| `INT-AC-01-v1` | `INT-AC-01-v2` | Scope expanded | Added async worker | Add queue and export controls/tests |
| `INT-IAM-02-v1` | `INT-IAM-02-v2` | Parameter changed | Temp rights need expiry checks | Review PAM workflow and logs |
| `INT-LOG-03-v1` | `INT-LOG-03-v2` | Measurement clarified | Evidence lacks correlation IDs | Update log schema, tests, and retention |
| `INT-DOC-04-v1` | Retired | Retired | Verify risks and obligations | Record rationale; do not delete historical evidence |

**`INT-...` codes are self-created internal examples**, not identifiers cited from ISO/NIST/OWASP. When reviewing external standards, use only IDs and text verified against the edition adopted by the organization.

### Do Not Overwrite History

Retain:

- Prior versions, effective dates, scope, and original decisions.
- Findings and evidence that supported or refuted prior conclusions.
- Old-to-new version mappings with semantic explanations.
- Transition dates, legacy handling plans, exceptions, and approvers.
- Milestones requiring retests/reassessments or SOP updates.

Simply overwriting `framework_version` in a spreadsheet makes later audits unable to determine **which requirements a prior release was assessed against**.

## 8. Evidence Quality Criteria in Framework Reviews

Framework review is itself an assurance activity. Prove both **review execution** and **control effectiveness claims**.

| Evidence Attribute | Inspection Question | Example |
|---|---|---|
| **Relevance** | Does it support the exact requirement and risk scenario? | Cross-tenant test for authorization; never substitute 401 tests |
| **Sufficiency / coverage** | Covers all paths, period, and negative cases? | HTTP + queue + storage, not just controller |
| **Provenance** | Who/what tool produced it, on which build/config and timestamp? | CI run ID, commit SHA, image digest |
| **Reliability / integrity** | Can evidence be tampered with or miss population? | Access control, log retention, authoritative snapshots |
| **Freshness** | Still fits the evaluated release/clauses? | Tests run after policy changes |
| **Repeatability** | Clear criteria and repeatable test method? | Test procedures, expected outcomes, fixtures |
| **Independence** | Assessor sufficiently objective where independent review applies? | Reviewer/auditor does not self-approve own exceptions |
| **Confidentiality** | Does evidence leak tokens, passwords, or PII? | Masking, role restrictions, proper retention |

**Missing evidence** can stem from unexecuted controls, incomplete log collection, or narrow review scope. Determine the cause before concluding. Never swap in “close enough” evidence to check `PASS`.

### Distinguishing Claims

- **Control exists:** description/configuration exists.
- **Control implemented:** code, IAM, workflows deployed in the right spots.
- **Control tested:** evaluated against defined tests/conditions.
- **Control operated during period:** ran consistently across the period.
- **Control effective for risk:** mitigates risk within defined scope, backed by argument and evidence.
- **Framework adequate:** controls and governance suffice for defined context, risks, and obligations.

**The final claim does not follow automatically from earlier ones.** If all written tests pass while the framework omitted exports, that is a **framework adequacy/coverage** failure, not “test cases failed to turn green.”

## 9. Claim – Argument – Evidence for a Review

A framework review can be framed as an **assurance case** rather than a compliance checklist.

| Component | Illustration |
|---|---|
| **Claim** | The internal framework for order services protects data access within the reviewed scope and updates upon changes |
| **Argument** | Risks/assets are current; requirements cover all flows; controls sit at trust boundaries; checks validate; owners and finding workflows operate |
| **Governance evidence** | Framework version, scope/SoA/profile, review minutes, approvals, mappings, and changelogs |
| **Control evidence** | Code/config reviews, integration tests, IAM, logs, and period operations |
| **Assumptions** | Asset inventory is complete, identity/tenant mappings are accurate, shared-control providers fulfill assigned duties |
| **Limitations** | Legacy paths remain untested; operational evidence missing in some periods |
| **Conclusion** | Partial/fail/insufficient evidence within scope, with clear backlog and residual risk |

Where the worker lacks tenant checks, **you cannot claim “all read/export paths are protected.”** You can conclude “selected HTTP paths are verified; exports carry an open gap with a remediation plan.” Scope precision **strengthens credibility**, rather than weakening reports.

## 10. Structured Review Record Template

This YAML is **illustrative** for review `FR-2026-04`, not historical audit data. Organizations may use GRC tools, spreadsheets, or other schemas as long as links and evidence remain properly protected.

```yaml
review_id: "FR-2026-04"
title: "Order platform control framework review"
module: "SECURITY_SECURITY_ASSURANCE"
purpose: "Validate adequacy and evidence of controls for tenant data"
review_type: "TRIGGERED"
trigger: "New asynchronous export route and authorization finding"
scope:
  systems: ["order-service", "export-worker", "order-db", "storage"]
  environment: "production"
  assessed_release: "<release-id>"
  assessment_period: "<start-to-end>"
out_of_scope:
  - "Independent payment platform"
framework_sources:
  - source_id: "INTERNAL-BASELINE"
    selected_version: "<approved-version>"
    source_owner: "<framework-owner>"
    obligation: "INTERNAL"
  - source_id: "EXTERNAL-REFERENCE"
    selected_version: "<exact-version>"
    clause: "<verified-clause>"
    obligation: "<contract-regulation-or-voluntary>"
review_roles:
  framework_owner: "<security-governance-owner>"
  reviewer: "<assigned-reviewer>"
  risk_owner: "<authorized-risk-owner>"
applicability:
  - requirement_id: "REQ-AC-TENANT"
    state: "APPLICABLE"
    rationale: "Order data segregated by tenant"
control_reviews:
  - control_id: "CTRL-ORDER-AUTHZ"
    scope: "HTTP order read"
    coverage: "PARTIAL"
    assessment: "INCONCLUSIVE"
    evidence_refs:
      - "<linked-api-test-and-review>"
    limitations:
      - "Async export requires independent verification"
  - control_id: "CTRL-EXPORT-AUTHZ"
    scope: "Queue consumer / file export"
    coverage: "GAP"
    assessment: "FAIL"
    finding_ids: ["FR-FND-002"]
findings:
  - id: "FR-FND-002"
    risk_id: "RISK-CROSS-TENANT"
    owner: "<export-team>"
    action: "Verify job ownership and tenant before export"
    verification: "RETEST_PENDING"
    due: "<agreed-date>"
decision:
  proposed: "EXTEND_BASELINE_AND_REMEDIATE"
  approval: "PENDING"
  approver: "<authorized-approver>"
  residual_risk_owner: "<risk-owner>"
follow_up:
  required_evidence:
    - "Cross-tenant worker integration tests"
    - "Deployment-linked retest"
    - "Review of all export routes"
  next_review: "<date>"
  triggers:
    - "New tenant-sensitive flow"
    - "Framework revision, incident or control failure"
```

**Distinguish three metrics in records:** `coverage` describes control scope, `assessment` describes evaluation outcome, and `decision.approval` describes approval state. Accepted risk never turns `FAIL` into `PASS`.

Do not embed secrets, tokens, PII, or sensitive exploit details into widely shared review docs. Point to originals via access-controlled references stored under appropriate retention.

## 11. Checking Review Record Consistency With Java 17

Automated data checks **do not replace scholarly assessment or audits**, yet can catch governance errors such as **reviews citing old reference versions**, concluding PASS without evidence, or closing reviews while high-risk findings remain unverified.

The Java 17 snippet below processes simple records. It performs **metadata consistency checks only**, and does not determine legal compliance.

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

public final class FrameworkReviewGuard {
    private FrameworkReviewGuard() {}

    public record ControlReview(
            String controlId,
            boolean applicable,
            String assessedFrameworkVersion,
            String assessedRelease,
            String result,
            boolean evidencePresent,
            boolean openHighRiskFinding) {}

    public static List<String> validate(
            List<ControlReview> controls,
            String expectedFrameworkVersion,
            String expectedRelease) {
        Objects.requireNonNull(controls);
        Objects.requireNonNull(expectedFrameworkVersion);
        Objects.requireNonNull(expectedRelease);

        List<String> issues = new ArrayList<>();

        for (ControlReview control : controls) {
            if (!control.applicable()) {
                continue; // Applicability rationale checked separately.
            }

            String id = control.controlId();
            if (!Objects.equals(
                    control.assessedFrameworkVersion(),
                    expectedFrameworkVersion)) {
                issues.add(id + ": FRAMEWORK_VERSION_MISMATCH");
            }
            if (!Objects.equals(
                    control.assessedRelease(), expectedRelease)) {
                issues.add(id + ": RELEASE_MISMATCH");
            }
            if ("PASS".equals(control.result())
                    && !control.evidencePresent()) {
                issues.add(id + ": PASS_WITHOUT_EVIDENCE");
            }
            if ("PASS".equals(control.result())
                    && control.openHighRiskFinding()) {
                issues.add(id + ": PASS_WITH_OPEN_HIGH_RISK_FINDING");
            }
        }
        return issues;
    }
}
```

### JUnit 5 Tests

```java
import static org.junit.jupiter.api.Assertions.assertTrue;
import java.util.List;
import org.junit.jupiter.api.Test;

class FrameworkReviewGuardTest {
    @Test
    void flagsStaleVersionAndUnsubstantiatedPass() {
        var rows = List.of(new FrameworkReviewGuard.ControlReview(
                "CTRL-EXPORT-AUTHZ",
                true,
                "baseline-old",
                "release-1",
                "PASS",
                false,
                true));

        var issues = FrameworkReviewGuard.validate(
                rows, "baseline-new", "release-2");

        assertTrue(issues.stream().anyMatch(
                s -> s.contains("FRAMEWORK_VERSION_MISMATCH")));
        assertTrue(issues.stream().anyMatch(
                s -> s.contains("RELEASE_MISMATCH")));
        assertTrue(issues.stream().anyMatch(
                s -> s.contains("PASS_WITHOUT_EVIDENCE")));
        assertTrue(issues.stream().anyMatch(
                s -> s.contains("PASS_WITH_OPEN_HIGH_RISK_FINDING")));
    }

    @Test
    void consistentMetadataDoesNotProduceIssues() {
        var rows = List.of(new FrameworkReviewGuard.ControlReview(
                "CTRL-ORDER-AUTHZ",
                true,
                "baseline-new",
                "release-2",
                "PASS",
                true,
                false));

        assertTrue(FrameworkReviewGuard.validate(
                rows, "baseline-new", "release-2").isEmpty());
    }
}
```

**“Zero metadata issues” does not mean controls are secure or the framework review passes.** It proves only that illustrative data passed basic consistency rules. You still need semantic mapping reviews, population completeness, scenario-accurate testing, and live operational evidence.

### Automated Guardrails Worth Adding

- Block marking a review `APPROVED` without owner/approver or scope.
- Flag applicable requirements lacking controls or assessments.
- Alert on evidence expired per issued rules or mismatched to current releases.
- Flag overdue findings, expired exceptions, and `NOT_APPLICABLE` lacking rationale.
- Detect defunct control owners and source framework revision changes.
- Require re-review when CI/CD or API changes affect critical controls.

These are **governance support mechanisms**. Never auto-mark compliance PASS simply because metadata fields are filled.

## 12. Metrics for Framework Reviews: Measuring Scope, Quality, and Progress

Useful metrics support decisions without suggesting the system is “X% secure.”

| Metric | Formula or Definition | How to Read It |
|---|---|---|
| **Review scope coverage** | Reviewed in-scope assets / total defined in-scope assets | Measures inventory coverage; relies on accurate denominator |
| **Applicability decision coverage** | Clauses with applicability decision & rationale / total clauses to review | Does not prove controls work |
| **Control implementation coverage** | Applicable requirements with linked implementation / total applicable requirements | Implementation does not guarantee passing tests |
| **Verified requirement coverage** | Requirements fully met by suitable evidence / total applicable requirements | Reflects in-scope evidence, not 100% security |
| **Evidence freshness rate** | Assessments with period/release-valid evidence / total assessments needing evidence | Measures currency; also inspect quality |
| **Open high-risk gap count** | Count of open high-risk findings/gaps | Explain severity, not raw count alone |
| **Remediation validation rate** | Findings fixed and retest-passed / findings proposed for closure | Measures remediation verification rigor |
| **Framework change lead time** | Time from change trigger/notice to approved update decision | Program responsiveness |

Illustrative example: 20 requirements apply; 18 map to implementations; 15 have valid, full-scope passing tests/evidence. Then:

```text
Implementation coverage = 18 / 20 = 90%
Verified requirement coverage = 15 / 20 = 75%
```

**Never conclude “the system is 75% secure.”** Unmet requirements may govern critical assets or expose mass data leaks; these ratios describe only implementation and verification **across the defined requirement set**.

For credible metrics, document how **denominators, applicability states, exceptions, shared evidence, high risks, and measurement windows** are handled. Counting framework rows can mislead since one objective contains multiple conditions; use consistent units.

## 13. Decision Governance and Conflict Resolution

A review may propose modifying a baseline or dropping a control, yet authorized roles must decide. For major risks, keep minutes explaining **rationale, evidence, alternatives, impact, and residual risk**.

### Decisions Never to Conflate

| Decision | Typical Primary Role | What to Keep in Mind |
|---|---|---|
| Select/switch internal framework source | Security governance & org approval tier | Version, scope, rationale, and roadmap |
| Select technical controls | Control owner, architect, AppSec | Risks/requirements, design trade-offs |
| Approve exceptions | Risk owner/authorized role per policy | Risk assessment, expiry, compensating measures |
| Assess control effectiveness | Assigned assessor/auditor | Assessment methods, evidence, bounded conclusions |
| Release application version | Release authority | Gate conditions, findings, and approvals |
| Close findings | Designated verification role per process | Retest and target deployed build/config |

An engineer cannot unilaterally flip `NOT_APPLICABLE` to skip a high-risk clause just to ship faster. Likewise, an auditor should not turn technical assessment into risk-acceptance approval unless governance explicitly assigns that authority.

### When Requirements Conflict

When two requirement sources diverge:

1. Verify **obligations and source hierarchy**, rather than picking the easiest item.
2. Determine whether criteria genuinely clash or simply differ in granularity.
3. Evaluate risk/operational impact of each compliance option.
4. Consult Security, owners, and compliance/legal teams where relevant.
5. Record the interpretive decision, effective date, and affected controls/assessments.
6. Never use internal exceptions to override external obligations.

## 14. Post-Review Action Planning

A valuable review report must be concrete enough for assignment and verification.

| Work Item | Illustrative Priority | Owner | Definition of Done | Evidence |
|---|---|---|---|---|
| Fix tenant check in worker | High due to data-leak risk | Export team | Cross-tenant/replay jobs denied, zero files created | Integration tests + deployment retest |
| Complete workload IAM inventory | Per exposure level | Platform/Identity | Every production workload has owner, scope, effective rights | IAM export, review records |
| Add export-worker audit events | Per detection risk | Export + SOC | Events contain required fields; alerts/retention tested | Sample logs, alert tests |
| Update baseline and mappings | Per governance plan | Framework owner | Clear requirements and owners; mappings match versions | Approved baseline, changelog |
| Review legacy export paths | Per impact/data sensitivity | AppSec + owner | Clear scope and evidenced assessment results | Test plan, findings or verified conclusion |
| Drill export revocation | Per response capability | Operations/SOC | Recorded outcome, timing, and improvement actions | Exercise report |

**Definition of done must be verifiable.** “Updated docs” is insufficient when reducing cross-tenant risk; “merged PR” is insufficient without verifying the deployed release.

Following actions, update the **risk register**, **applicability/baseline**, **mappings**, **evidence**, **exception statuses**, and **assurance conclusions**. Unresolved gaps must document residual risk under proper authority rather than silently turning `PASS`.

## 15. Continuous Framework Review in Development and Operations

Framework reviews can operate as a **change-tracking + risk-based reassessment** program.

| SDLC / Operations Point | Trigger / Review | Data and Evidence to Link |
|---|---|---|
| **Architecture review** | Added trust boundaries, tenants, data classes, or partners | DFDs, risk assessments, applicability decisions |
| **Pull request** | Changes to authz, authn, secrets, policy engines | Code reviews, linked requirements/tests |
| **CI/CD** | Changes to pipelines, runner rights, dependencies, scanners | Build provenance, policy tests, pipeline configs |
| **Release** | Changes to services, routes, IAM/configs, or findings | Release IDs, validations, exception approvals |
| **Operations** | Access reviews, log drift, control degradation, incidents | Runtime inventories, audit events, incident reports |
| **Periodic governance** | Review due dates, source text updates, ownership shifts | Baseline versions, review records, approvals |
| **Post-remediation** | Findings fixed or compensating controls changed | Release-bound retests and residual risk updates |

Operational principles:

- **Single source of control truth:** framework versions, requirement/control IDs, and mappings managed under version control.
- **Clear assessment units:** control implementation per asset/release/period; never lump everything into “met.”
- **Impact-based refresh:** changes invalidating older evidence automatically or manually flag reassessment.
- **Evidence retention/access:** secure evidence retrievable for audits without leaking sensitive data.
- **Never conclude solely from scanners:** scans are signals; business logic and organizational controls need reviews/tests.
- **Clear accountability:** track actions, risk decisions, and authorized review closures.

### Information Lifecycle Model

```mermaid
flowchart LR
    T["Risk / system / framework change"] --> IMP["Impact analysis"]
    IMP --> M["Review mapping + applicability"]
    M --> AS["Assessment + evidence"]
    AS --> DEC{"Sufficient basis?"}
    DEC -- "Yes" --> AR["Approve/rebaseline + store conclusion"]
    DEC -- "No" --> GAP["Gap / finding / risk decision"]
    GAP --> FIX["Control change + test/retest"]
    FIX --> AS
    AR --> MON["Monitoring & next trigger"]
    MON --> T
```

## 16. Common Misconceptions and Errors

| Misconception | Problem | Fix |
|---|---|---|
| “Newer frameworks are always better.” | New versions may require migration and may not cover all obligations | Evaluate delta, risk, scope, and roadmap |
| “ISO/NIST mapping means compliant.” | Mappings show relationships, not evidence | Check clauses, implementations, tests, and scope |
| “Once SoA/profile exists, no review needed.” | Applicability and risks shift with the system | Revisit when assets, obligations, or data flows change |
| “100% controls checked means 100% secure.” | Tests may be missing; many items only design-reviewed | Separate coverage, effectiveness, and residual risk |
| “Mark `NOT_APPLICABLE` to skip hard rules.” | Drops risks and may breach obligations | Require rationale, reviewer, and approval |
| “Passing API tests prove workers are safe.” | Workers have distinct trust boundaries and permissions | Review every HTTP/queue/batch/export path |
| “Updating framework IDs leaves evidence intact.” | Requirements/assessments may have shifted meaning | Perform delta mapping and refresh evidence on right version |
| “Today's screenshot proves year-round operation.” | Does not prove operating effectiveness across a period | Pick proper population/timeframe and operational samples |
| “Approving an exception means the control passes.” | Accepting risk does not fix failures | Keep findings/limitations visible; monitor expiry and retest |
| “More scores make reviews more objective.” | Undefined scores give false precision | Publish methods, scope, scales, and evidence quality |
| “Reviews are Security's job alone.” | Business, data, and IT ops hold vital facts | Assign clear roles, independent reviews, and right approvers |
| “Ticket fixed means framework review is done.” | Must verify production and update baseline/mappings | Retest, approve, update residual risk, and set next review |
| “No incidents means the framework works.” | Absence of incidents does not prove risk control | Threat modeling, negative testing, and proactive evidence |

## 17. Case Exercise

A company approved a data-protection framework last year. This year, three changes occurred:

- The profile-management service shifted from single-tenant to multi-tenant.
- The data team built a queue worker with permissions to read every tenant's data.
- An external framework referenced by the organization released an updated version; the internal baseline has not yet determined whether changes are needed.

Current audit files contain only gateway login tests, one IAM screenshot, and last quarter's access review. The security dashboard still reads “Access control: PASS.”

Answer:

1. **Which triggers** force a framework review, and which components must the review scope include?
2. What do current data/evidence **prove**, and what do they **fail to prove**?
3. Why separate `applicability`, `coverage`, `assessment result`, and `exception`?
4. Write at least **three gap/assessment procedures** for the cross-tenant API, worker queue, and object storage.
5. Which items must update in the **risk register, requirements, control mappings, and baseline/profile/SoA**?
6. Why can't we auto-adopt the new framework edition without a **delta review**, and who approves the transition?
7. If the worker is found exporting wrong-tenant data, list **finding closure criteria** and residual risk records to retain.

**Self-check hints:** login tests support only authentication on one path; they do not prove tenant isolation. An IAM screenshot captures one moment, not operating evidence across a period. Check `tenantId` handling across API/worker/DB, queue/storage rights, bypass paths, and negative tests; post-fix, verify the deployed release, not just PRs. A framework delta may require updating criteria, mappings, controls, or test plans, grounded in real source content and adoption decisions.

## 18. Framework Review Checklist

- [ ] **Review trigger, objective, scope, and assessment period** defined before inspecting outcomes.
- [ ] **Framework owner, review owner, control owners, assessors, and risk owners** carry clear duties/authority.
- [ ] Framework sources, **versions, obligations, applicability scope**, and clauses verified.
- [ ] Asset inventory, system boundaries, DFDs, data classifications, and recent architecture changes up to date.
- [ ] Risk register/threat models reflect current scenarios and assets.
- [ ] SoA/profile/baseline and `APPLICABLE`/`NOT_APPLICABLE` statuses have valid rationale and approvals.
- [ ] Multi-dimensional semantic mappings evaluated across requirements, controls, implementations, and evidence.
- [ ] **Control coverage** reviewed across all in-scope HTTP, worker, queue, data store, storage, IAM, and CI/CD paths.
- [ ] **Design, implementation, and operating effectiveness** assessed separately via suitable methods.
- [ ] Evidence carries provenance, timestamp, release, environment, coverage, and limits; sensitive data protected.
- [ ] `PASS`, `FAIL`, `PARTIAL`, `UNKNOWN`, `INCONCLUSIVE`, `EXCEPTION` are never conflated.
- [ ] **Version delta assessment**, impact, and transition plan prepared if sources/baselines changed.
- [ ] Gaps/findings include criteria, condition, risk, owner, action, target date, and proper retests.
- [ ] Exceptions decided under proper authority with compensating measures, expiry, and residual risk.
- [ ] Review outcomes issue substantiated **retain/tailor/extend/replace/retire** decisions.
- [ ] Records store reviews, decisions, approvers, versions, mappings/evidence, and next review dates.
- [ ] PRs, CI/CD, incidents, audits, and data/architecture shifts trigger rightly scoped reassessments.
- [ ] Conclusions claim passing **only where supported by evidence**, never inferred from mapping cells or percentages.

**Key takeaway:** **Framework review** checks not only control catalogs, but **alignment with risk, applicability, versions, scope, accountability, implementation, assessment, and evidence quality**. A credible `SECURITY_SECURITY_ASSURANCE` program explains **why the framework was chosen, where gaps remain, what happens next, and which evidence supports conclusions**. The loop **change → review → mapping → testing/auditing → evidence → decision → remediation/retest → reassessment** delivers continuous assurance rather than one-off compliance reports.
