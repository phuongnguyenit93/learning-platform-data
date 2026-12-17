# Scaling Coverage and Quality Gates by Maturity Level

An organization decides to enable Semgrep, CodeQL, and OWASP ZAP across 50 repositories simultaneously, making every **High** alert a merge blocker. Two weeks later, application teams complain about slow CI, hundreds of unverified alerts pile up, ZAP fails to log into staging, and several Java repositories are not fully extracted by CodeQL. To hit delivery deadlines, teams one by one add `continue-on-error`, ignore directories containing legacy code, and turn off noisy rules. Dashboards gradually turn green, while **actual detection capability drops**.

The problem is not using SAST/DAST in CI/CD. The problem is jumping too fast from **"not understanding what we are measuring"** to **"relying on untrustworthy results to gate releases."** A sustainable adoption roadmap expands **observable scope, measurement quality, finding ownership, and gate strictness** together. A quality gate should grow stricter **only as evidence, test controls, and operating teams mature**, not merely because more tools were installed.

The lesson **"Scaling Coverage and Quality Gates by Maturity Level"** belongs to the **Adoption Roadmap** chapter of the **DEVSECOPS_SAST_DAST** module. It covers how to deploy SAST/DAST for a DevSecOps program: distinguishing source analysis via **Semgrep and CodeQL** from running-application testing via **OWASP ZAP**, verifying findings, handling false positives, and evolving **CI/CD quality gates** step by step. The focus is **governing multi-team/multi-service expansion**, not an installation guide for one specific tool version.

**After this lesson, you will be able to:**

1. Design an **M0 → M1 → M2 → M3 → M4** roadmap backed by entry/exit criteria and evidence rather than empty maturity labels.
2. Sequence SAST/DAST expansion by **service risk, team capacity, and verifiable coverage**.
3. Define **coverage denominators** independent of the files/URLs scanners happen to discover.
4. Place Semgrep, CodeQL, and ZAP at the right stages, frequencies, and environments.
5. Distinguish **advisory, warning, soft gates, hard gates, and release gates** by impact.
6. Prevent `0 alerts` or tool exit 0 from masking **SCAN_INCOMPLETE** or evidence gaps.
7. Apply baseline/new-code policies when legacy backlogs are large without erasing security debt.
8. Grow coverage progressively from repository → module/language → source–sink rules → API operations/roles/states → threat scenarios.
9. Design exceptions/waivers with **owners, scope, rationale, expiry, and compensating controls**.
10. Measure scan health, coverage, triage, confirmed risk, MTTR, and scan freshness under a formal measurement contract.
11. Structure feedback loops across AppSec, developers, platform, QA, service owners, and release owners.
12. Operate canary rollouts, scanner/rule rollbacks, and cost/false-positive storm governance.
13. Apply a **30–60–90-day** plan and evidence-based decision exercises.

> **Safety scope:** All services, tenant names, rates, findings, workflow diagrams, and KPI figures in this lesson are **hypothetical for design instruction**. Never use this guide to run active scans against production or unauthorized systems. Executing scanners, modifying security gates, and approving releases must follow organizational policy. This lesson does not claim any commands or pipelines were executed on a live workspace.

## 1. "Maturity" Must Mean Decision-Making Capability, Not Tool Count

Enabling SAST/DAST across many repositories quickly inflates "tools enabled" percentages. Far more important questions are:

- **What** belongs in the required testing scope?
- Which **languages, modules, APIs, roles, and object states** remain unobserved?
- Did the scanner actually run the right **rule/query pack**?
- Are alerts **verified**, or merely tagged "review later"?
- Are confirmed findings **fixed and retested**?
- Can we distinguish **not detected** from **not testable**?
- When a required job fails, does CI **halt the decision** or silently turn green?
- When rules or targets change, can the team explain finding deltas?
- Can new teams onboard smoothly without AppSec doing everything manually?

**Maturity = the ability to produce accurate evidence, manage risk properly, and scale repeatable workflows.** The number of repositories with a scanner enabled is merely an input metric.

### Different Dimensions of "Scaling"

| Scaling Dimension | Question | Example |
|---|---|---|
| **Breadth** | How many services/repositories are onboarded? | 18/24 services |
| **Source depth** | How many critical modules/languages/queries were analyzed? | 9/11 Java modules |
| **Runtime surface** | Which APIs/routes/roles/states were exercised? | 30/42 required cases |
| **Threat coverage** | Which invariants have test oracles? | SQLi, BOLA, XSS, session handling |
| **Finding verification** | Which alerts were triaged with evidence? | 25/32 eligible alerts |
| **Enforcement** | What actually blocks PRs/releases? | New confirmed Highs on changed code |
| **Operational reliability** | Are scans healthy, fresh, and reproducible? | 96% required healthy runs |
| **Organizational reach** | Can other teams self-deploy from templates? | 4/6 teams onboarded |

Never add these percentages together into an arbitrary composite "security coverage" score: **their denominators and meanings differ**.

## 2. The M0–M4 Maturity Model

This model is a **practical teaching framework**, not an official certification from OWASP SAMM, NIST SSDF, or any scanner vendor.

| Level | Phase Name | Core Scope | Appropriate Gate | Promotion Criteria |
|---|---|---|---|---|
| **M0** | Unobservable | No clear inventory/owners | Never declare security PASS | Service, source, and runtime inventory exists |
| **M1** | Visible and learning | Pilot SAST + passive DAST, reporting | Advisory; do not auto-block findings | Scan health, baselines, triage, and owners active |
| **M2** | Repeatable with evidence | Required modules/routes/fixtures, stable CI | Gate scan integrity; light soft policies | Positive/negative/failure controls, suppression governance, SLAs |
| **M3** | Risk-based enforcement | Critical controls + confirmed new risks | Hard gate for calibrated policies; release review | Adequate coverage, acceptable FP cost, approved exceptions |
| **M4** | Optimized and adaptive | Multi-service, policy-as-code, drift/freshness, feedback | Risk-tier adaptive gates with guardrails | Monitoring, rollback, audits, and continuous improvement |

Not every service must sit at the same level. For example, a payment API might operate at **M3** with CodeQL and authZ regressions, while a marketing site stays at **M1** with pilot Semgrep and passive ZAP. **Never use a lower maturity level to waive mandatory legal or corporate security requirements.**

### Overarching Rule

Record a level as "achieved" only with **evidence meeting that level's exit criteria**. Never mark M3 simply because a workflow file named `security-gate.yml` exists.

## 3. Initial Goal: Less Risk, Fewer Blind Spots, Fewer "Fake Greens"

A roadmap does not optimize solely for low alert counts. It must shrink three things:

1. **Known risk:** confirmed vulnerabilities still open without proper handling.
2. **Unknown exposure:** unexamined portions of source/roles/routes lacking evidence.
3. **Measurement failure:** malfunctioning scanners counted as PASS.

Example:

```text
M1 pilot:      3 confirmed high findings, 12 critical coverage gaps
M2 expansion:  6 confirmed high findings,  5 critical coverage gaps
M3 enforced:   2 confirmed high findings,  1 critical coverage gap

At M2, rising finding counts are not necessarily bad:
better detectors/coverage uncover pre-existing bugs.
```

The practical goal is **proving why** numbers shift, addressing risks and coverage gaps proportionally, and keeping delivery velocity within reasonable operational bounds.

### Three Non-Negotiable Invariants

- **Without coverage, you cannot claim "no vulnerabilities."**
- **Without permission, you cannot run active DAST**, even if KPIs demand coverage.
- **Without a valid reviewer/waiver, you cannot erase a confirmed finding from the risk ledger.**

## 4. Illustrative System: A Multi-Service SaaS

Suppose the organization runs **OrderHub** with four services:

| Service | Stack | Exposure | Key Business Flows | Core Risks |
|---|---|---|---|---|
| `identity-api` | Java/Spring Boot | Internet | Login, refresh, password reset | Auth/session/token leaks |
| `orders-api` | Java/Spring Boot | Internet | List, detail, mutate, export orders | SQLi, BOLA, cross-tenant |
| `portal-web` | TypeScript/React SPA | Internet | Buyer/seller UI | DOM XSS, auth flows |
| `report-worker` | Java + queue | Internal | Async export/invoice | Authorization propagation, data leakage |

Two test tenants `T1`/`T2`, three test identities `buyer-A1`, `buyer-A2`, `buyer-B1`, and an isolated staging environment with synthetic fixtures exist.

**Hypothetical prioritization:** `identity-api` and `orders-api` demand stricter checks than `portal-web` for user data; `report-worker`, though internal, still risks cross-tenant data reads. Business owners must calibrate risk tiers to reality.

### Risk Tiering

| Tier | Examples | Priority Rollout Scope |
|---|---|---|
| **R1 – Critical** | Identity, payments, tenant-boundary APIs | Mandatory SAST coverage, authorization tests, early release gates |
| **R2 – High** | Order exports, seller portals | PR SAST + authenticated staging DAST, periodic full scans |
| **R3 – Standard** | Public catalogs, static pages | Baseline SAST, passive ZAP, relevant content tests |

**Tier is not a finding's severity.** It sets service testing priority based on exposure, data class, blast radius, and criticality.

## 5. Program Preflight: Inventory Before Turning On Scanners

To give the roadmap reliable denominators, build a list **independent** of whatever scanners discover on their own.

### Minimum Inventory

| Layer | What to Record |
|---|---|
| Business/service | Service ID, owner, tier, deployment |
| Source | Repositories, modules, languages, generated code, build system |
| Runtime | Authorized hosts/origins, environments, gateway/CDN |
| API | Method + route template + actor + object + workflow state |
| Authentication | Test roles, synthetic accounts, session/token refresh |
| Data | Data classification, tenant boundaries, storage/queues |
| Controls | Threat scenarios, critical invariants, approved detectors |
| CI/CD | PR/build/release stages, runners, budgets, artifact mapping |
| Governance | AppSec contact, security approver, escalation, waiver owner |
| Evidence | Restricted storage, retention, report schema, freshness |

**Invalid example:** DAST denominator = URLs discovered by the ZAP spider. If the spider misses `/api/orders/{id}/refund`, coverage might falsely show 100%.

### Sample Manifest

```yaml
# Internal workshop schema; not a Semgrep/ZAP config.
program_id: ORDERHUB-ADOPTION
snapshot_ref: approved-inventory-v1
services:
  - id: orders-api
    risk_tier: R1
    owner: orders-team
    source:
      language: java-kotlin
      required_modules:
        - orders-controller
        - orders-service
        - orders-security
        - orders-export
    runtime:
      environment: isolated-staging
      required_cases_ref: approved-orders-matrix-v1
    required_threats:
      - SQL_INJECTION
      - OBJECT_AUTHORIZATION
      - SENSITIVE_LOGGING
    stage: M1
    owner_approved: false
```

`owner_approved: false` means the inventory is still a **draft** and cannot yet enforce release-impacting gates.

## 6. Establishing Baselines: Knowing Where You Stand

Assessments must distinguish **tooling enabled** from **measurement outcomes**:

- `Semgrep enabled` does not prove Java/TypeScript files parsed/scanned properly.
- `CodeQL enabled` does not prove query packs and Java modules extracted completely.
- `ZAP scan scheduled` does not prove authenticated routes were reached.
- `Findings = 0` does not prove zero bugs.
- `Reviewed = 100%` does not prove fixed.
- `Exceptions = 0` does not prove zero residual risk; it may simply be unmanaged.

### Sample Per-Service Baseline Sheet

```yaml
service: orders-api
assessment_date: "YYYY-MM-DD"
source_commit: NOT_RECORDED
deploy_digest: NOT_RECORDED
semgrep:
  configured: false
  required_source_coverage: UNKNOWN
  ruleset_ref: UNKNOWN
codeql:
  configured: false
  extraction_health: NOT_RUN
  query_suite_ref: UNKNOWN
zap:
  configured: false
  target_permission: NOT_APPROVED
  auth_coverage: NOT_TESTED
gates:
  pr_scanning: NONE
  release_policy: MANUAL_UNDOCUMENTED
known_findings: NOT_COUNTED
critical_evidence_gaps: TO_INVENTORY
owner: orders-team
status: M0_BASELINE_IN_PROGRESS
```

Do not use an incomplete survey to mark all R1 services as M1. Even a strong M0 must explicitly capture **clear unknowns**.

## 7. Selecting Pilots: High Risk Yet Controllable

Random pilot selection often puts scanners on the easiest static website, declares success, and then discovers the process fails on a critical Java monorepo.

### Criteria for Picking 1–3 Pilot Services

- Engaged business/security owners actively participating.
- Isolated staging/lab environment with synthetic data.
- Relatively stable CI pipelines, source inventory, and builds.
- Core risks amenable to **positive/negative test oracles**.
- Developers willing to triage findings.
- Representative code: Spring API + TypeScript SPA if the org uses both.
- Controllable blast radius, runtime scan rates, and artifact publication.
- Concrete feedback timeline rather than open-ended experimentation.

**Do not automatically pick the lowest-risk service.** An overly simple pilot fails to surface Java extraction issues, SPA auth challenges, or cross-tenant authorization problems encountered during expansion.

### Required End-of-Pilot Deliverables

- Repeatable repository and pipeline template.
- Scan/run manifests and coverage gap list.
- Test fixtures for at least one priority CWE/invariant.
- Triage workflow for false positives and root causes.
- Owned baseline findings—never "erased to turn green."
- Clear decisions on which gates stay **advisory** and which can block.
- Report covering scan duration, cost, and developer feedback.

## 8. Role Assignment: Who Acts When Scanners Alert?

Programs cannot scale if every alert and CI failure waits on one AppSec engineer.

| Role | Primary Responsibility | Authority They Should Not Hold Alone |
|---|---|---|
| **AppSec / Detection owner** | Rules, query suites, trust models, threat mapping, triage standards | Changing scope / running production active DAST without approval |
| **Platform/DevOps** | Runners, images, toolchain digests, report integration, fail-closed health | Deleting findings from the risk ledger |
| **Service owner** | Asset inventory, code ownership, remediation, risk context | Dismissing all Highs as FP without evidence |
| **QA/Security test owner** | Synthetic fixtures, authorization matrix, browser/API journeys | Using production customer objects |
| **Product/Business owner** | Confirming policy, data classes, business impact | Interpreting "no alert" as safe |
| **Security approver** | Waivers/exceptions, active scan permissions, tier policies | Granting vague perpetual waivers |
| **Release owner** | Release decisions, rollbacks, artifact/source matching | Bypassing mandatory gates without audit records |
| **Developer** | Analyzing root causes, patching, maintaining regressions | Blanket suppressions just to mute noise |

### Simple RACI

```text
Activity                  Accountable       Responsible
Service inventory         Service owner     Dev lead + AppSec
Rule/query profiles       AppSec            Detection maintainers
Runner/tool upgrades      Platform owner    DevOps
AuthZ test matrix         Service owner     QA/AppSec
Confirmed finding fix     Service owner     Developer
Risk acceptance           Security approver Service owner + AppSec
Release gate policy       Security approver Platform + service owners
Canary/rollback           Release manager   Platform/DevOps
```

Roles are examples to map onto real org structures. Above all, **every issue needs an owner, a decision, and a due date**.

## 9. M0 → M1: Controlled Observation Before Blocking Every Finding

### Objective

Capture **accurate, classifiable scan outputs**, rather than maximizing alert volume or immediately gating releases.

### Initial Rollout Package

1. Approve source/target inventory and risk tiers.
2. Enable Semgrep on 1–3 pilot repos with reviewed rulesets and defined scope.
3. Enable CodeQL for eligible languages if repo/platform prerequisites pass.
4. Capture CodeQL extraction/database health records (especially compiled languages).
5. Run **Baseline/passive** ZAP on authorized lab/staging; enforce scope and request rates.
6. Record scanner versions, rule/query packs, and source/deployment refs.
7. Store raw findings in restricted storage; publish only sanitized summaries.
8. Stand up a triage queue and early developer feedback loop.
9. Do not demand "0 findings"; focus on understanding FPs and detector gaps.
10. Schedule a pilot review before expanding further.

### Gate at M1

**Advisory:** jobs publish reports and record what was scanned; findings do not automatically block PRs before calibration. However, genuine **scope/privacy violations** still trigger security/operational policy—never hide dangerous behavior behind "advisory."

### M1 Exit Criteria

- Tools run against exact source/versions/targets with parseable outputs.
- Scan health never collapses into zero finding counts.
- Baseline alert list exists with reviewers/owners.
- At least one positive/negative detector fixture verified.
- Staging targets and DAST permissions clarified.
- Scan costs/timings and limitations documented.
- No raw tokens/secrets exposed publicly.
- Tool-failure runbooks and M2 promotion plan ready.

**M1 is not achieved** merely by adding a scanner step to CI without verified outputs and owners.

## 10. Semgrep at M1–M2: File Scope, Rules, and Verification

Semgrep works well as an early detector by running rules over source in CI. Every profile must answer:

- Which languages/frameworks are supported by the parser/rules?
- Are rules pinned to local revisions or fetched from managed configs that shift over time?
- Do exclude paths accidentally skip `security`, `controllers`, or shared wrappers?
- Does scanning cover changed files/PRs or full source? What scope do displayed findings reflect?
- Are there parse errors, skipped targets, or size/time limits?
- Is the rule syntactic pattern matching or taint/dataflow modeling?
- What is the false-positive rate **among verified alerts**, and is there selection bias?
- Are rule IDs/canonical fingerprints stable across before/after comparisons?

### Semgrep Onboarding Flow

```mermaid
flowchart TD
    A["Approved repo + source inventory"] --> B["Select pinned Semgrep profile"]
    B --> C["Run advisory full baseline"]
    C --> D["Verify required files and rule execution"]
    D --> E["Positive / negative / fail fixtures"]
    E --> F["Triage alerts and adjust rule model"]
    F --> G{"Precision and health acceptable?"}
    G -->|No| H["Refine rules or retain advisory"]
    G -->|Yes| I["PR scanning + candidate gate"]
```

**Never use Semgrep alert counts as a coverage denominator.** A scanned file lacking appropriate SQLi or framework-wrapper rules remains a detector gap.

### Illustrative Lab Command Example

```bash
# Run only in an authorized source repository with reviewed rules.
semgrep --version
semgrep scan \
  --config ./rules/security \
  --json --output restricted-semgrep-summary.json \
  ./services/orders-api/src
```

This command alone does not prove valid output. Inspect the report schema, selected targets, skipped targets, loaded rules, and job exit status. **Do not confuse `semgrep scan` with all enterprise-managed or differential-scan features**; exact behavior depends on product, license, config, and version.

## 11. CodeQL at M1–M2: Defaults First, Customize Only When Truly Needed

CodeQL supports **default setup** and **advanced setup** in compatible GitHub environments, allowing selection of languages and query suites. For compiled languages like Java/Kotlin, **build mode/extraction** directly affects how completely source is analyzed.

### Capability-Based Deployment

| Stage | Purpose | What to Verify |
|---|---|---|
| M1 | Enable analysis for supported languages, inspect outputs | Supported languages, default queries, database health |
| M2 | Verify source inventory/build modes and query suites | Required modules, skipped/generated code, query execution |
| M3 | Add custom models/queries for critical wrappers | Source/sink/sanitizer accuracy, fixture tests |
| M4 | Govern query packs and verified upgrades | Lockfiles, provenance, detector drift, rollback |

### Assessment Template

```yaml
# Measurement manifest, not a CodeQL workflow.
codeql:
  service: orders-api
  language: java-kotlin
  setup_type: TO_RECORD
  build_mode: TO_RECORD
  query_suite: TO_RECORD
  source_commit: TO_RECORD
  required_modules:
    - orders-controller
    - orders-service
    - orders-security
    - orders-export
  verified_modules: TO_VERIFY
  extraction_errors: TO_REVIEW
  executed_queries: TO_VERIFY
  result_format: SARIF
  status: NOT_EVALUATED
```

**CodeQL exiting 0 does not automatically prove required Java modules exist in the database.** For high-risk tiers, reconcile against expected source/modules, query packs, and extraction logs. Before widening from `default` to `security-extended`, evaluate detector profile shifts, expected FP/triage load, and versions before making them hard gates.

## 12. ZAP at M1–M2: Passive First, Approved Authenticated Coverage

Per official documentation, a **ZAP Baseline Scan** typically runs a spider followed by passive scanning and outputs alerts. It **does not run active attack checks like a Full Scan**, yet the spider still sends HTTP requests that can trigger side-effecting routes if the app isn't guarded.

### DAST Path

1. **M1:** verify origin/scope, passive Baseline, HTTP security headers/cookies/response classes on authorized lab/staging.
2. **M2:** import API inventory/OpenAPI where suitable, add guided browser journeys and auth health checks, track required route cases.
3. **M3:** establish approved access-control/API invariants, use test accounts/objects, and run expanded DAST or active checks **strictly in isolation with explicit permission**.
4. **M4:** tier-based scan schedules, policy-as-code for allowed contexts, egress/rate monitoring, differential coverage, and canary updates.

### Do Not Expand DAST Scope Arbitrarily to Hit KPIs

| Action | Why Not Arbitrary |
|---|---|
| Enable active ZAP on production | Can add load, cause side effects, or corrupt data |
| Unbounded spider depth | Can get trapped in pagination/infinite paths |
| Use real accounts | Risks leaking customer data/credentials |
| Import every URL crawler finds | May touch third-party/out-of-scope redirects |
| Run during peak production traffic | May degrade availability |
| Log full HTTP messages publicly | Leaks tokens/PII easily |

If safe expansion isn't possible yet, **log a coverage gap and plan compensating tests**. KPIs never grant out-of-scope testing authority.

## 13. Mature DAST Coverage: Routes Alone Are Not Enough—Include Actors and States

Counting 100 URLs never answers "can user B modify user A's object?"

### Contract-Based Denominator

Define a test case as the tuple:

```text
environment + deployment artifact
+ HTTP method + route template
+ actor/role + active tenant
+ resource ownership/object class
+ workflow state
+ security invariant
```

Example for `GET /api/orders/{id}`:

| Case | Actor | Object | State | Expected |
|---|---|---|---|---|
| `D-01` | buyer-A1/T1 | own 101 | DRAFT | ALLOW |
| `D-02` | buyer-A2/T1 | A1's 101 | DRAFT | DENY |
| `D-03` | buyer-B1/T2 | T1's 101 | DRAFT | DENY |
| `D-04` | anonymous | 101 | DRAFT | AUTH_REQUIRED |
| `D-05` | buyer-A1/T1 | own 101 | APPROVED | READ per policy |

**ALWAYS test ALLOW health before DENY.** If A1, A2, and B1 all hit 401 from an expired test session, "everyone was blocked" **proves nothing about authorization**. For mutations, verify state/DB/async side effects rather than HTTP status alone.

### Coverage vs. Pass Rate

- **Coverage:** `verified-required-cases / approved-required-cases`.
- **Pass rate:** `cases satisfying expected security invariant / cases validly executed`.
- An **unexecuted** case never counts as PASS.
- Cases outside the approved inventory must never be added to scan scope without review.
- "0 alerts" from passive ZAP is never proof of full BOLA/SQLi/XSS coverage.

## 14. Coverage and Gate Strictness Must Advance Together

A common, dangerous mistake is blocking all PRs on day one before scanners have adequate coverage or verified rules.

```mermaid
flowchart LR
    A["M1: gain visibility into findings"] --> B["M2: verify coverage/health"]
    B --> C["M3: enforce risk per policy"]
    C --> D["M4: optimize by tier and feedback"]
    E["Untriaged alerts"] --> F["Do not rush into blocking gates"]
    G["Missing scanner/target"] --> H["Never call 0 alerts a PASS"]
```

**Four distinct scenarios:**

| Coverage | Enforcement | Assessment |
|---|---|---|
| Low, unmeasured | Advisory | Acceptable for M1 if gaps are public |
| Low, very strict gate | Hard block all severities | Creates false confidence, bypasses, and fatigue |
| High, permanently advisory | Never blocks confirmed risks | Lets real vulnerabilities reach production |
| High with quality checks | Risk-based enforcement | Target state once evidence is solid |

Gate readiness is more than a workflow file. It requires **source/route inventories, detector fixtures, reviewer workflows, time budgets, exception policies, ownership, and rollback**.

## 15. M1 → M2: Moving from "Scans Run" to "Scans Are Trustworthy"

### Mandatory Steps for Repeatability

1. Shared CI templates or reusable workflows with controlled tool/ruleset versions.
2. Source/module/language inventory and expected targets per service.
3. Semgrep rules and CodeQL query packs managed via code review.
4. **Positive, negative, and failure fixtures** for every key detector.
5. Verified CodeQL extraction/build modes and mandatory query execution.
6. Recorded ZAP Context/allowlists, passive queue completion, and auth/session health.
7. API actor/role/state coverage grounded in a crawler-independent inventory.
8. Stable report schemas, restricted raw evidence privacy, and sanitized summaries.
9. Normalized/deduplicated findings with owners and triage statuses.
10. Scanner outage runbooks—never `continue-on-error` faking green.
11. Narrow exception/waiver system with expiry and approvers.
12. Monitoring for scan duration, queues, memory, and operational costs.

### M2 Exit Criteria — Sample Evidence

| Criterion | Evidence |
|---|---|
| Repeatability | Two runs on the same snapshot/rules match within expectations |
| SAST source health | Zero silent module skips; any missing criticals logged as gaps |
| Rule execution | Mandatory groups ran and fixtures passed |
| DAST health | Test sessions, discovery, passive queues, and scope evidenced |
| Findings | Alerts triaged TP/FP/inconclusive via review |
| Privacy | Reports holding HTTP/source details reside in restricted storage |
| Operations | Time budgets, retries, escalation, and ownership active |
| Coverage gaps | Gap ledger maintained with owners, deadlines, and risk-tier mapping |

**"All jobs completed" does not equal "M2 met."** A run hitting only the login page or parsing 7/10 modules is an incomplete scan and cannot justify advancing maturity.

## 16. PR, Full, Periodic, and Fix-Verification Scans Serve Different Goals

| Run Type | Timing | Benefit | What Must Supplement It |
|---|---|---|---|
| Fast PR SAST | PR | Early feedback, short runtime | Full source/models beyond diff |
| Full SAST | Scheduled & release milestones | Surfaces legacy/incremental coverage gaps | Baseline/triage capacity |
| DAST passive smoke | Post staging deployment | Header/cookie/HTTP checks | Active security + business invariants |
| Authenticated API tests | Staging, suitable PR previews | ALLOW/DENY/role-state oracles | Other runtime classes |
| Approved active DAST | Isolated staging, by tier | Certain dynamic vulnerability classes | Never replaces manual business authZ |
| Fix regression | On patched commit/artifact | Proves root cause resolved | Does not replace full program coverage |

### Three Frequently Confused PR SAST Definitions

- **Changed lines:** analyzes only modified lines.
- **Changed files:** analyzes entire modified files.
- **Full analysis + PR-scoped reporting:** detector analyzes broadly while UI surfaces only PR-relevant findings.

Never infer analysis scope from the number of findings shown on a PR. Read the scanner manifest and active mode.

### When Should Full Scans Re-Trigger?

- Rule/query pack, parser/CLI/extractor updates.
- New languages, modules, or shared wrappers.
- Framework upgrades or source/sink model edits.
- Auth/session/crawler/browser journey changes.
- Incidents or false negatives found in older code.
- Long gap since the last healthy run on the exact build.
- Preparing to promote a service to stricter gates.

**Fast PR scans and periodic full scans complement each other**—they are not two names for the same check.

## 17. Using a Threat-to-Control Matrix to Expand Depth

Never mark SQLi "covered" solely because a generic rule named `sql-injection` exists or passive ZAP emptied its queue.

| Security Invariant | SAST Evidence | Runtime/DAST Evidence | Limitations to Record |
|---|---|---|---|
| HTTP input cannot alter SQL syntax | Semgrep taint/JDBC, CodeQL dataflow | Synthetic API tests | Custom wrappers/sanitizers |
| Buyer-B cannot read A's object | AuthZ helper/policy review | A1/A2/B1 ALLOW/DENY | Caches, exports, background workers |
| Plain text never rendered as HTML | DOM sink rules | Browser marker tests | SPA state/contexts |
| Tokens never written to logs | Logger models | Synthetic token canaries | External log sinks |
| Reset tokens expire / are one-time | Auth/token source code | State-machine tests | Identity provider |
| Sensitive headers/cookies | Config rules | Passive ZAP HTTP observations | Browser contexts |
| File downloads scoped | Controller/storage policy | Own/other tenant file fixtures | Signed URLs/revocation |
| CSV exports never leak cross-tenant | Repo/service source review | Async job/output verification | Queue identity |

A row passes **with evidence** only when you know which check ran, on which source/deployed artifact, and against which oracle. Never give each tool a checkmark and add checkmarks into a percentage-secure score.

### Sensible Sequencing

1. Apply high-risk invariants to R1 services first.
2. Add framework-specific and custom-wrapper rules/models.
3. Expand required API operations and roles/tenants.
4. Expand workflow states, background jobs, and files/GraphQL.
5. Add canary tests for scanner/coverage drift.
6. Promote vetted checks into hard gates while keeping experimental checks advisory.

## 18. Five Enforcement Levels: G0–G4

| Level | Meaning | When Applied | Decision |
|---|---|---|---|
| **G0 – Observe** | Collect provenance-backed results | M0→M1 | Never blocks on findings |
| **G1 – Advisory** | Findings summary + reviewer queue | M1/M2 | Warnings, triage deadlines |
| **G2 – Integrity gate** | Required scanners/tests/coverage must be healthy | M2 | Missing measurements never PASS |
| **G3 – Scoped hard gate** | Block new confirmed policy violations | M3 | Fails within calibrated scope |
| **G4 – Release assurance** | G3 + DAST + critical gaps + freshness + exceptions | M3/M4 R1 releases | Policy-governed release decision |

No sensible roadmap immediately blocks every security alert on day one. Notably, an **unverified finding is not a confirmed risk**; however, if policy demands pre-release review, awaiting triage can trigger `REVIEW_REQUIRED`.

### Why Is G2 Essential?

If a hard gate checks only `confirmedHighCount == 0`, a broken scanner emitting an empty report turns the gate green. G2 enforces health, coverage, and evidence; **missing measurements must never default to zero risk**.

### Enforcement Exceptions

- When an architecture genuinely lacks a DAST surface, require reviewed `NOT_APPLICABLE`, never fake `PASS`.
- Security hotfixes may use expedited reviews, but never drop supply-chain, scope, or secrets controls.
- Remediation PRs may need controlled merge paths despite open legacy findings; never bypass logging and approvals.

## 19. Gate Statuses Must Have Clear Semantics

| Illustrative Internal State | When | Action |
|---|---|---|
| `PASS_WITHIN_SCOPE` | Required checks pass, no policy violations | Proceed within that declared scope |
| `BLOCK_SECURITY` | Confirmed violation of required policy | Block and create remediation |
| `REVIEW_REQUIRED` | Severity needs review, key gap, or expired waiver | Wait for owner/approver |
| `SCAN_INCOMPLETE` | Tool failed/skipped or modules/routes missing | Re-run and investigate coverage |
| `AUTH_FAILURE` | DAST hit only 401/login loops | Fix test session |
| `REPORT_UNVERIFIED` | Broken parser/schema/dedup | Discard finding counts |
| `SCOPE_VIOLATION` | DAST traffic left authorized target | Halt scan, report incident |
| `PUBLICATION_BLOCKED` | Raw evidence contains secrets/PII | Restrict access / sanitize |
| `NOT_APPLICABLE` | Owner-approved non-applicability | Keep rationale |

Status names belong to this **lesson's schema**, not default Semgrep/CodeQL/ZAP exit codes.

### Preserve All Reasons When Multiple Failures Occur

A single scan can uncover both a **confirmed critical** and a missing CodeQL module. Never let `BLOCK_SECURITY` hide `SCAN_INCOMPLETE`; record both inside the manifest and risk decision.

## 20. Gate Pseudocode: Unknown Never Becomes Zero

```javascript
// Educational pseudocode: use a trusted, schema-validated manifest.
function decideGate(m) {
  if (m === null || typeof m !== "object") {
    return { decision: "NOT_APPROVED", reasons: ["INVALID_MANIFEST"] };
  }

  const reasons = [];
  for (const key of [
    "confirmedPolicyViolations",
    "criticalEvidenceGaps",
    "reviewPendingHigh",
    "expiredWaivers"
  ]) {
    if (!Number.isInteger(m[key]) || m[key] < 0) {
      reasons.push("INVALID_OR_MISSING_METRIC:" + key);
    }
  }

  if (m.scopeApproved !== true) reasons.push("SCOPE_NOT_APPROVED");
  if (m.sanitizedSummary !== true) reasons.push("PUBLICATION_BLOCKED");
  if (m.requiredSastHealth !== "PASS" ||
      m.requiredDastHealth !== "PASS" ||
      m.requiredTestHealth !== "PASS") {
    reasons.push("SCAN_OR_TEST_INCOMPLETE");
  }
  if (m.artifactMatchesRelease !== true) {
    reasons.push("ARTIFACT_MISMATCH");
  }
  if (m.confirmedPolicyViolations > 0) {
    reasons.push("BLOCK_SECURITY");
  }
  if (m.criticalEvidenceGaps > 0 || m.reviewPendingHigh > 0 ||
      m.expiredWaivers > 0) {
    reasons.push("REVIEW_REQUIRED");
  }
  return {
    decision: reasons.length ? "NOT_APPROVED" : "PASS_WITHIN_SCOPE",
    reasons
  };
}
```

**This is simulation code, not a production policy engine.** Inputs must come from trusted scanner/test manifests—never let PR authors set `requiredSastHealth=PASS`. For `N/A` checks, apply explicit owner-approved applicability rules. Timeouts, missing reports, null counters, schema mismatches, or unaudited waivers must be resolved **before** returning PASS.

### Handling Scanner Outages

Collect diagnostics when a scanner fails, yet the **final required gate must never turn green**. Any emergency override requires an authorized actor, documented rationale, expiry, compensating controls, and post-incident review—never permanent `continue-on-error`.

## 21. Triage Before Blocking: Needs Owners and Evidence States

```mermaid
flowchart TD
    A["Scanner alert"] --> B["Check source/target/rules health"]
    B --> C["Dedupe into canonical root cause"]
    C --> D["Verify code path or runtime behavior"]
    D --> E{"Sufficient evidence?"}
    E -->|No| F["NEEDS_VERIFICATION + owner"]
    E -->|Yes| G{"Violates policy?"}
    G -->|No| H["FALSE_POSITIVE + rationale"]
    G -->|Yes| I["CONFIRMED + severity/context"]
    I --> J["Fix / mitigate / approved acceptance"]
    J --> K["Retest and close with evidence"]
```

A finding record should hold: service + source/deployment digest; tool/rule/query ID; root cause; source/sink path; affected actor/route/state; evidence; owner; decision; severity/risk rationale; code fix/regression refs; exception if any; and timestamp. **Never equate tool severity with exploit probability.**

### Finding Count Is Not the Sole Objective

A new rule can swell the backlog by catching old vulnerabilities. Ask: *new-by-detector or new-by-code? Verifiable? What are the impact and fix?* Turning off a rule to shrink counts does not make the product safer.

## 22. False Positives: Preserve Detection, Cut Noise Using Fixtures

When a rule emits excessive false alarms, follow this process:

1. Sample findings with provenance and record rule/query versions.
2. Verify source/sink/trust boundaries or runtime behavior.
3. Separate **true positive, false positive, inconclusive**.
4. Add positive fixtures so genuine bug detection isn't lost.
5. Add negative fixtures to stop false matches.
6. Refine custom models/sanitizers/wrapper rules under review.
7. Roll out the updated profile in advisory/shadow mode first.
8. Track triage effort against baseline with escalation/rollback if noise rises.
9. Never blanket-ignore an entire rule class just for a deadline.
10. Handle any confirmed issues independently of improving the tool rule.

### Watch Out for Formulas

\[
\mathrm{FP\ share\ among\ verified\ alerts}=\frac{FP}{TP+FP}
\]

This differs from statistical `FPR = FP/(FP+TN)`, which requires a labeled negative corpus. Recall `TP/(TP+FN)` is undefined when FNs are unknown. **Never claim 99% detector recall from PR alert counts.**

## 23. Baseline/New-Code Gates and Legacy Risk Are Separate Ledgers

Blocking all legacy Highs on every PR can block security patches themselves; gating only new code leaves legacy debt untouched. The solution is **separating ledgers**:

| Ledger | Content | Decision |
|---|---|---|
| New-code gate | New findings tied to changes per policy | Can this PR merge? |
| Legacy risk backlog | Confirmed existing issues, owners, and SLAs | When to fix/mitigate/accept? |
| Evidence gap register | Modules/routes/CWEs lacking valid measurement | When to gather missing evidence? |

### Classifying Deltas

- `NEW_BY_CODE`: new root cause tied to source changes.
- `NEW_BY_DETECTOR`: new query/rule finding an older issue.
- `NEW_BY_COVERAGE`: scanner reaching a previously unreached module/route.
- `CHANGED_CLASSIFICATION`: detector severity/ID changed.
- `NOT_REOBSERVED`: alert absent in new run, cause unconfirmed.
- `FIXED_VERIFIED`: root cause fixed, regressions and scan health passed.

**Never close an old finding just because a query suite changed or a source root got excluded.** Scheduled full scans catch changes PR-only gates miss.

## 24. Exceptions and Waivers Must Be Scope-Limited and Expiring

An organization at M3/M4 needs an **approved-risk management mechanism**, rather than `ignore until forever` in configs.

### Sample Record

```yaml
# Illustrative internal schema; not a tool-specific waiver.
waiver_id: SEC-EXCEPTION-021
service: orders-api
finding_ref: SEC-ORDERS-044
environment_scope: production-service
affected_code_ref: approved-commit
reason: "Legacy issue awaiting remediation"
compensating_controls:
  - "Verified gateway restriction"
  - "Restricted output visibility"
risk_owner: orders-service-owner
security_approver: PENDING
created_at: "YYYY-MM-DD"
expires_at: "YYYY-MM-DD"
review_triggers:
  - "Affected route becomes public"
  - "New detector evidence"
  - "Compensating control changes"
decision: NOT_APPROVED
```

### Minimum Governance

- **Never** let PR authors approve their own waivers without proper reviewers.
- Scope by finding/root cause, service, artifact, and duration.
- Compensating controls require **evidence**, not just a label.
- When a waiver expires, gates return `EXCEPTION_REVIEW` or block per policy.
- Waiving one vulnerability **never replaces** DAST scan approval on a new host.
- Waiving a scanner outage is an **operational/evidence exception** with a separate workflow—never mislabel it "accepted risk."
- Keep audit history without deleting legacy risks from the risk ledger.

A gate without a waiver policy encourages covert bypasses. A gate with unlimited waivers provides zero governance. **Neither achieves maturity.**

## 25. Enabling SAST Gates: Conditions by Rule Class and Tier

### Conditions to Promote a Rule from Advisory to Blocking

1. Rule/query **targets a real threat-model vulnerability class**.
2. Source targets and required languages are complete.
3. Positive fixtures catch known vulnerabilities.
4. Negative fixtures emit no significant false positives.
5. Failure controls prevent parse/skip errors from returning PASS.
6. Pilot triage estimates operational noise within budget.
7. Clear remediation guidance exists for developers, not just a `High` badge.
8. Owner, issue routing, SLA, and rule-update rollback exist.
9. Workflows, rule expectations, and gates cannot all be edited together without review to self-PASS.
10. Baseline policy covers legacy findings and periodic full scans.

### Sample Policy by Tier — Thresholds Are Examples Only

| Level | R1 Critical Service | R2 High Service | R3 Standard Service |
|---|---|---|---|
| M1 | Semgrep+CodeQL advisory | Pilot Semgrep | Stack-appropriate pilot |
| M2 | Mandatory SAST health + weekly full | Required source health + scheduled full | Advisory + scan reliability |
| M3 | G3 on new confirmed High/Critical + security regressions | G2 and G3 on vetted rule classes | G2 or G1 per policy |
| M4 | G4 release assurance + drift review | Staged G3/G4 by exposure | Adaptive cadence & validated exclusions |

Never use this table to force **one identical suite** onto every R1 service; CodeQL/Semgrep capabilities depend on language, config, and codebase. Scale cleanly by preserving mandatory threat invariants while selecting fitting checks per service.

### Selecting CodeQL Query Suites

`default`, `security-extended`, and custom packs serve different needs. Broadening suites raises signal but can raise review load. To upgrade profiles, run **canary/shadow**, compare on the same source snapshot, and classify new-by-detector findings before making results required gates.

## 26. Enabling DAST Gates: Clear Rules for Targets, Sessions, and Scope

A trustworthy DAST gate **does not ask only how many High alerts fired**. It checks:

| Category | Mandatory Questions |
|---|---|
| Permission | Are host/origin/methods/active mode approved? |
| Deployment | Exact staging digest, release candidate, and config? |
| Authentication | Did test identities succeed on protected ALLOW routes? |
| Discovery | Were required API methods/roles/states reached? |
| Execution | Did spider, active scan (if any), and passive queue finish? |
| Rate/side effects | Were request counts, error rates, and mutations within budget? |
| Report | Valid parser/schema, restricted raw HTTP evidence? |
| Invariants | Did ALLOW/DENY/DB side effects match business oracles? |
| Findings | Were new alerts triaged with source/runtime evidence? |
| Freshness | Is the run fresh enough for the releasing artifact? |

### Never Push Active DAST onto Production Just to Hit Maturity

Higher tiers demand broader verification, yet **isolated environments and permissions** remain mandatory. Strong authenticated API tests plus healthy passive ZAP on staging yield far higher assurance than un-scoped active scans hitting production without user context.

### Distinguishing Outcomes

```text
ZAP process exit 0 + passive queue complete
  ⇒ passive processing finished on observed traffic

ZAP process exit 0 + only /login discovered
  ⇒ DAST authenticated coverage failed

Authorized active scan finds High alert
  ⇒ DETECTED_UNVERIFIED, requires context verification

API A1/A2/B1 tests with valid sessions + expected DENY
  ⇒ evidence for invariant under exact actor/object/state

No alerts + no critical coverage gaps + approved detector profile
  ⇒ NO_FINDING_WITHIN_SCOPE, never "zero vulnerabilities"
```

Every gate touching raw ZAP reports must enforce privacy: cookies, tokens, and sensitive query parameters can reside in HTTP evidence.

## 27. Layering Pipelines for Fast Feedback and Verified Releases

```mermaid
flowchart TD
    A["Pull request"] --> B["Fast tests + PR SAST"]
    B --> C{"PR gates?"}
    C -->|Fail| X["Fix / review"]
    C -->|Pass| D["Merge + full SAST when required"]
    D --> E["Build artifact + isolated staging"]
    E --> F["Auth/role/API/browser contract tests"]
    F --> G["ZAP passive / approved active plan"]
    G --> H["Normalize + compare findings"]
    H --> I{"Release evidence and policy?"}
    I -->|No| Y["REVIEW / BLOCK / INCOMPLETE"]
    I -->|Yes| J["Release approval"]
    J --> K["Periodic full scans + drift monitoring"]
```

### Per-Layer Contracts

| Layer | Input | Output | What Must Not Be Inferred |
|---|---|---|---|
| PR SAST | PR commit, approved rules | Code findings + source health | Full legacy coverage |
| Full SAST | Merged/release source | Broad supported source analysis | Runtime reachability |
| Staging deploy | Signed artifact/config | Running candidate | Auth/roles functioning |
| Auth/contract | Test users/fixtures | ALLOW/DENY/state evidence | Every CWE tested |
| ZAP | Authorized target/context | HTTP alerts + scan health | Complete business oracle |
| Evidence normalizer | Trusted outputs | Canonical findings + gaps | "0" when inputs erred |
| Release gate | Artifact + policy/waivers | PASS/BLOCK/REVIEW | Security beyond tested scope |

**Do not equate a passing CI test job with a release decision.** PR checks may yield `PASS_WITHIN_SCOPE` while release checks lack authenticated DAST, keeping the release at `REVIEW_REQUIRED`.

### Declarative Pipeline Pattern

```yaml
# Conceptual orchestration, not GitHub/GitLab CI syntax.
pipeline:
  pull_request:
    required:
      - compile_and_unit_tests
      - mandatory_source_inventory
      - semgrep_approved_profile
      - codeql_if_applicable
      - pr_evidence_normalizer
    advisory:
      - candidate_rules_shadow_scan
  merge_or_schedule:
    required:
      - full_source_inventory
      - full_sast_scan
      - detector_drift_comparison
  staging:
    required_for_R1:
      - approved_deployment_digest
      - synthetic_auth_and_state_controls
      - zap_passive_safe_scope
      - required_api_matrix
  release:
    required:
      - trusted_manifest_integrity
      - confirmed_risk_policy
      - critical_gap_policy
      - signed_waiver_check
      - report_privacy_check
```

This pipeline expresses **architectural decisions**, not copy-paste runnable syntax. Scanner job names, tool versions, token permissions, and audit integrations must be implemented inside approved CI systems.

## 28. Minimal GitHub Actions Example — Strictly for M1/M2 Labs

A workflow running only local Semgrep rules and unit tests makes a clean starting point. This example **intentionally does not claim full CodeQL/ZAP deployment**:

```yaml
# SKELETON for a lab repository, NOT a production security gate.
name: security-pilot

on:
  pull_request:
  workflow_dispatch:

permissions:
  contents: read

jobs:
  pilot:
    runs-on: ubuntu-latest
    timeout-minutes: 30
    steps:
      - uses: actions/checkout@v4
        with:
          persist-credentials: false

      - name: Show required toolchain
        run: |
          java -version
          semgrep --version
          # Scanner must be provisioned from an approved/pinned runner image.
          # The command above fails if Semgrep is not installed.

      - name: Test application
        run: |
          ./mvnw -B test

      - name: Run approved local Semgrep rules
        run: |
          semgrep scan --config ./rules/security \
            --json --output restricted-semgrep.json ./src/main/java

      - name: Do not claim release assurance
        run: |
          echo "SAST pilot only: CodeQL, DAST and release gates separate"
```

### What Is Needed Before Real-World Use?

- **Provision Semgrep CLI** via pinned runner images or package locks; the skeleton omits installation.
- Repository needs the Maven Wrapper and a matching Java version.
- GitHub Actions `uses: ...@v4` above is not SHA-pinned; organizations may require immutable refs.
- Reviewed `rules/security`, test fixtures, and approved source inventory.
- Scanner health/target verification; **the existence of JSON does not prove completeness**.
- Never upload `restricted-semgrep.json` publicly without sanitizing.
- Add CodeQL per GitHub configuration options (default/advanced setup), verifying language/build/query health.
- Isolate ZAP into a staging job with network scoping, synthetic identities, and permissions.
- Deploy an independent policy gate to handle `SCAN_INCOMPLETE`/`REPORT_UNVERIFIED`.
- Untrusted PR runners must never receive privileged credentials.
- Never cite one pilot job as proof that an R1 release passed G4.

## 29. M2 → M3: Practical Criteria Before Making Findings Hard Gates

Promoting a gate should be an **approved milestone**, backed by before/after metrics:

### Readiness Checklist

| Question | Required Evidence |
|---|---|
| Are required source/language modules complete? | Scan manifests, extraction/parsing logs |
| Does the detector catch target CWEs? | Positive fixtures on vulnerable lab cases |
| Does the detector avoid flagging representative safe cases? | Negative fixtures, FP triage |
| Do failures force the gate fail-closed? | Missing module, parser/schema failure controls |
| Is noise within team handling limits? | Review minutes/case, open queue age |
| Do developers know how to fix findings? | Runbooks/fix patterns, owner contacts |
| Are legacy baselines and new-code policies clear? | Canonical backlog + gate policy |
| Is there a valid exception mechanism? | Approvers, expiry, audit |
| Is rollback ready for rule/query pack updates? | Pinned prior versions, canary |
| Is CI latency acceptable? | P50/P90 durations, failure budgets |
| Was there independent review before promotion? | Release/AppSec approval record |

### Sample Decision Record

```yaml
# Internal approval record.
gate_id: R1-SAST-NEW-CODE-HIGH
candidate_policy_revision: policy-003
service_tier: R1
scope: new-code
mandatory_detectors:
  - semgrep-pinned-profile
  - codeql-approved-suite
evidence:
  positive_negative_fixtures: PASS_IN_LAB
  source_coverage: TO_VERIFY
  report_schema: TO_VERIFY
  triage_capacity: TO_REVIEW
  rollback_ref: approved-baseline-profile
approvals:
  appsec: PENDING
  platform: PENDING
  service_owner: PENDING
decision: NOT_APPROVED
```

**`PASS_IN_LAB` is illustrative sample data, not a check executed while authoring this document.**

## 30. M3 → M4: From Static Gates to Continuous Learning Loops

M4 is not just more rules and more jobs. It requires governing changes in **observability itself**:

- Detector/query upgrades have **canaries and rollbacks**.
- Source/module/route inventory changes are detected automatically.
- Auth/SPA browser journeys monitor coverage, not just HTTP status.
- Service risk tiers set cadence without dropping mandatory critical invariants.
- Finding deltas classify **new-by-code/detector/coverage**, not raw counts.
- Missing mandatory checks automatically generate tickets/gap entries.
- Suppressions/waivers trigger review alerts before expiry.
- DAST requests/rates/egress are monitored so permissions are never exceeded.
- Incidents and false negatives feed back into new **regression fixtures**.
- Developer feedback refines rules/models rather than turning tools off.
- Every gate override and release decision carries an audit trail.
- The organization measures **real detection and remediation capability**, not cosmetic pass rates.

### Does M4 Require 100% Automation?

No. Certain business authorization, cryptography, and incident decisions demand human review. Maturity lies in **knowing where automation is trustworthy and where human judgment belongs**, backed by clear evidence sources and deadlines.

## 31. Canary, Shadow, and Rollback for Quality Gates Themselves

Promoting an M1/G1 rule straight to M3/G3 across a huge monorepo risks a **false-positive storm** that jams CI.

### Staged Rollout Plan

```mermaid
flowchart TD
    A["New detector/gate candidate"] --> B["Offline fixtures + source snapshot"]
    B --> C{"Positive/negative/failure tests PASS?"}
    C -->|No| D["Refine or reject"]
    C -->|Yes| E["Shadow scan 1 pilot service"]
    E --> F{"Triage + time/coverage acceptable?"}
    F -->|No| D
    F -->|Yes| G["Canary required on 1 R1 repo"]
    G --> H{"Stable outcomes and no privacy/scope issue?"}
    H -->|No| I["Rollback gate profile, retain findings"]
    H -->|Yes| J["Expand group by group"]
    J --> K["Review drift after rollout"]
```

### Rollback Never Deletes Real Findings

If a new rule uncovers a genuine token leak and the team must roll back the rule for performance/FP reasons, **the confirmed finding must remain in the risk backlog**. Rolling back a tool profile does not patch the application.

### Minimum Canary Log

- Candidate and baseline immutable versions/digests.
- Source snapshot and rule/query pack revisions.
- Required target/source/route coverage.
- Positive/negative fixture outcomes.
- Tool runtime, memory, and timeouts.
- FP share across the triaged sample.
- Scope, privileged access, and privacy checks.
- Owner approval, stop criteria, and rollback command/reference.
- Final outcome and action items.

## 32. 30–60–90-Day Plan for Organizations Starting from M0/M1

These milestones are **one example**, not an SLA or guarantee every team reaches M3 in 90 days. Organizations with large legacy monorepos, regulated data, or complex environments may need multiple iterations.

### Days 1–30: Inventories and Pilots

| Task | Owner | Required Evidence |
|---|---|---|
| Assign R1/R2/R3 tiers | Security + service owners | Approved tier criteria |
| Capture source/API/role inventory | Dev lead + QA | Manifest and known gaps |
| Pick 1–3 pilot services | AppSec + platform | Scope and approvals |
| Enable pilot Semgrep rules | AppSec | Ruleset ref + output health |
| Enable CodeQL where eligible | Platform + AppSec | Language/query/build manifest |
| Passive lab/staging ZAP | QA/AppSec | Target/scope/queue/HTTP health |
| Stand up triage queue/canonical IDs | Security operations | First reviewed findings |
| Measure CI time/cost | DevOps | Baseline p50/p90 timing |
| Audit raw artifact privacy | Security | Sanitized reporting design |

**Exit to move into 31–60:** M1 achieved in pilot; beyond just configured scanners, run logs, owners, scan manifests, and approved target inventories exist.

### Days 31–60: Standardization and Verified Expansion

| Task | Condition |
|---|---|
| Shared templates / version pins | No silent scanner upgrades mid-run |
| Source/route health checker | Catches skipped modules and login-only DAST |
| Security detector fixtures | Positive/negative/failure controls for key CWEs |
| API test matrix A1/A2/B1 | Synthetic authZ oracle with ALLOW + DENY |
| Baseline + legacy backlog | Never erase existing confirmed risks |
| Soft/integrity gate policy | Missing-evidence errors never fake PASS |
| Triage guidelines | TP/FP/inconclusive, ownership, deadlines |
| Documentation/onboarding | Developers can read reports and fix bugs |
| Canary 1–2 new services | Promote only after coverage/cost review |

**Exit:** M2 in pilot and repeatable onboarding for additional services; missing coverage surfaces automatically or via reviewer checklists.

### Days 61–90: Risk-Based Enforcement

| Task | Condition |
|---|---|
| Canaried G2 required integrity | Health/coverage/report parsers unbypassable |
| Shadow G3 candidate rules | FP cost and positive/negative fixtures adequate |
| Pick policy risk thresholds | Business/AppSec approval and clear exceptions |
| Enable G3 on bounded R1 scope | Confirmed/policy-eligible risks only |
| Staging G4 release trial | Authenticated tests, passive ZAP, artifact match |
| Incident/false-negative feedback | Add regressions, never hide failures |
| Reviewer dashboard | Confirmed issues + gaps + accepted risks |
| Quarterly follow-up plan | Residual backlog, next-team onboarding |

**Exit:** not "every service is M3," but **at least one eligible service runs an evidence-backed enforceable gate**, with an expansion playbook that avoids false confidence. If unready, stay at M2 rather than slapping on an M3 label to hit a date.

## 33. Prioritizing Rollout by Risk and Operational Readiness

A prioritization score can weigh:

- **External exposure:** public API vs internal-only.
- **Data sensitivity:** identity, payment, cross-tenant records.
- **Business criticality:** downtime/recovery impact.
- **Change velocity:** PR/release rate, need for fast feedback.
- **Current blind spots:** missing CodeQL extraction, missing authenticated DAST.
- **Exploit/security history:** real finding/incident patterns.
- **Owner readiness:** test fixtures, staging, reviewers ready?
- **Tool compatibility:** languages, runner/build requirements.
- **Expected onboarding cost:** CI runtime and triage load.
- **Compliance/contractual obligations:** obligations never waived by low scores.

### Illustrative Priority Matrix

| Service | Risk Tier | Current Gaps | Recommendation |
|---|---|---|---|
| Identity API | R1 | Lacks token lifecycle regressions | Prioritize contract tests + SAST |
| Orders API | R1 | Missing cross-tenant DAST cases | Prioritize A1/A2/B1 tests before active scanning |
| Report Worker | R2 | CodeQL job omits worker module | Fix extractor/source inventory |
| Public Catalog | R3 | HTTP headers unobserved | Passive ZAP pilot |
| Static Docs | R3 | No application API | Review applicability/N/A, stack-fit SAST |

Never use arbitrary scores to **infer exploit probability**. If using weighted prioritization, publish definitions and owners—never pretend it is CVSS or an industry-standard formula.

## 34. Latency, CPU, and Request-Rate Budgets Are Part of Maturity

A program must run smoothly **every week**, not just succeed in a single demo.

### Costs Across Layers

| Cost Source | Symptom | Safe Adjustment |
|---|---|---|
| PR SAST | Long wait before review | PR-scoped reporting + periodic full scans |
| CodeQL extraction | Compile/DB too slow, OOM | Tune builds/runners/sharding per module |
| DAST crawling | Infinite routes, high 429/503 | Scope limits, budgets, seed representative paths |
| Browser SPA | Headless browser crashes/flakiness | Pin browsers/drivers, deterministic fixtures |
| False-positive triage | Alerts rise with few verified bugs | Tune rules/models + sampling |
| Raw artifact storage | Huge/sensitive reports | Sanitize, enforce restricted retention |
| Gate outage | External service/registry down | Bounded retries, fallback governance, fail-closed |

### Sample Budget Contract

```yaml
# Numbers are illustrative and must be approved per team.
budgets:
  pr_sast_p90_minutes_target: 12
  full_sast_p90_minutes_target: 45
  staging_dast_max_requests: 1500
  staging_dast_max_rps: 3
  staging_dast_timeout_minutes: 40
  manual_triage_hours_per_week: 8
health:
  failed_scans_policy: INCOMPLETE_NOT_PASS
  429_503_spike_policy: STOP_AND_REVIEW
  out_of_scope_request_policy: STOP_IMMEDIATELY
owner: platform-and-appsec
approval: PENDING
```

**Never treat these numbers as universal safe limits.** On a sensitive API, 3 requests/sec might still overwhelm it; on another isolated staging setup, higher rates may be fine. Measure real service capacity and impact.

## 35. Metric Scorecard: Reporting Progress Without Fabricated Safety Numbers

A program must never display only "High findings dropped." That number shifts with detector versions, rule coverage, repo scope, and triage backlogs.

### Metrics to Track Separately

| Group | Metric | Numerator / Denominator | Limitation |
|---|---|---|---|
| Adoption breadth | Services onboarded | Onboarded / eligible services | Says nothing about source coverage |
| SAST source | Required modules analyzed | Verified / approved modules | Does not prove all bugs checked |
| Detector health | Mandatory rule/query groups run | Healthy / required | Rules may miss framework models |
| DAST runtime | Required actor-state cases covered | Verified / approved cases | Not full-app threat recall |
| Scan reliability | Healthy mandatory runs | Healthy / scheduled eligible runs | Does not prove zero issues |
| Findings verification | Alerts triaged | Classified / eligible alerts | Does not mean fixed |
| Remediation | Verified fixed among confirmed | Fixed verified / confirmed eligible | Excludes unknown vulnerabilities |
| Backlog age | Open confirmed issues past SLA | Overdue / open eligible | Needs defined SLAs and severities |
| Evidence gaps | Critical untested cases | Count plus age/owner | Missing evidence, not proven severity |
| Developer impact | P90 gate latency | P90 across same-profile runs | Unrepresentative if sampling skewed |
| Exception health | Expired waivers | Count/eligible waivers | Waivers are not fixed risks |
| Freshness | Last healthy scan relevant to release | Age + artifact match | Recent run on wrong digest is worthless |

### Defined Coverage Formula

\[
C_{\text{required}} =
\frac{N_{\text{required cases with valid evidence}}}
     {N_{\text{approved required cases}}}
\times 100\%
\]

If the denominator is 0, return **N/A or reviewed no-applicable-surface**—never default to 100%. If a test case hits all-401s, it **cannot enter the numerator** for object authorization even though ZAP sent the request.

### Do Not Confuse Fix Rate with Review Rate

Suppose 20 alerts exist: 15 reviewed (8 confirmed, 7 FP), 5 pending. `Review coverage = 15/20`. If only 3/8 confirmed are verified fixed, never say "75% of vulnerabilities resolved" based on 15/20. Keep triage, confirmed, fixed, accepted risk, and unverified separate.

### Real Improvements Can Increase Alerts

After expanding a CodeQL query suite, alerts rise from 6 to 12 on unchanged source. If 4 new alerts are confirmed and 2 are FPs, the program **likely improved detection**, while creating triage/remediation work. Evaluate threat coverage, error rates, true findings, and cost together.

## 36. Maturity Dashboard: An Auditable Example

A per-service dashboard should surface **maturity level, rationale, and owner**, not just aggregate percentages.

### Hypothetical Scorecard

| Service | Current/Target | Source | DAST Required Cases | Review | Gate | What Is Missing |
|---|---|---|---|---|---|---|
| Identity API | M2 → M3 | 8/8 modules | 18/24 | 12/15 alerts | G2 | Session reset/auth failure tests |
| Orders API | M2 → M3 | 10/11 modules | 31/42 | 20/25 alerts | G2 | Shared auth module, buyer-B tests |
| Portal Web | M1 → M2 | 5/6 modules | 7/16 SPA journeys | 6/10 alerts | G1 | Authenticated route instrumentation |
| Report Worker | M1 → M2 | 3/4 modules | N/A direct HTTP | 4/7 alerts | G1 | Worker/queue isolation controls |

**All numbers are hypothetical.** R1 Orders API cannot promote fully to G3 while missing a critical auth module and role-state cases; never switch to scanner-discovered denominators to make the dashboard look clean.

### Decision Summary

```yaml
# Hypothetical service scorecard for a review meeting.
service: orders-api
as_of: "YYYY-MM-DD"
current_maturity: M2
target_maturity: M3
eligible_for_hard_gate: false
reasons:
  - "Required source coverage 10/11"
  - "Authenticated route-state coverage 31/42"
  - "Five alerts awaiting review"
owner: orders-team
next_actions:
  - "Fix CodeQL extraction for shared-security"
  - "Seed synthetic buyer-B access cases"
  - "Triage pending high-severity alerts"
review_on: "YYYY-MM-DD"
```

A good dashboard highlights **what is still missing to advance**, rather than rewarding green badges to teams with the fewest findings.

## 37. Scan Freshness, Detector Drift, and Release Artifact Linkage

Today's scan result has little value for today's release if it ran on an **old commit**, wrong image digest, or different environment.

### Key Distinctions

- **Latest attempted scan:** most recent run, which may have failed.
- **Last healthy scan:** most recent run passing health checks.
- **Last relevant scan:** healthy run matching the exact artifact and threat scope of the release.
- **Detector freshness:** do versions/rules/queries/scan plans still match current policy?
- **Evidence freshness:** do routes/roles/fixtures still represent the changed app?
- **Waiver freshness:** are exceptions unexpired with active controls?

### Example

```text
Candidate release: image digest R2
CodeQL last healthy: source digest R1
CodeQL latest attempt: digest R2, extraction failed
ZAP last healthy: staging digest R1
ZAP latest attempt: digest R2, authenticated route 401

Cannot conclude release R2 meets requirements just because
the dashboard shows last healthy scans (R1) in green.
```

### Re-Scan Triggers

- Changes to shared authentication, tenant ownership, or cache policies.
- Major framework upgrades, source/sink wrappers, or API gateway changes.
- Rule/query pack or Semgrep/CodeQL engine updates.
- New GraphQL resolvers, API routes, or background exports.
- Browser/driver, ZAP add-on, or login flow updates.
- Incidents, false negatives, or expired/broken accepted-risk controls.
- Pre-release per risk tier and policy freshness windows.

**M4 is a system that detects when measurements go stale and demands re-evidence**, not one that lets stale green numbers linger indefinitely.

## 38. Case Study: Hard Gate Turned Off After a False-Positive Storm

### Hypothetical Context

An M1 organization promotes the entire Semgrep ruleset to block every `ERROR` across 30 repositories. A new rule on sensitive logging fires 900 alerts, many on `SafeAuditLogger`—a wrapper engineered to redact values. Developers spend hours triaging, then team by team add `noqa` or exclude `src/main/java/shared`.

### Why Did It Fail?

1. No positive/negative fixtures for the internal wrapper.
2. Detector model failed to separate sanitized from unsanitized paths.
3. No triage owners or realistic SLAs.
4. Blocked legacy findings too without isolating new-code scope.
5. Never measured false positives on a verified sample.
6. Skipped shadow/canary rollouts.
7. Enforced broad gates before proving precision.
8. Used `ignore` workarounds that broke source coverage.
9. Turned dashboards green while real bugs in other loggers went unchecked.
10. Lacked rollback profiles and an evidence ledger.

### Remediation Steps

- **Never** delete confirmed token-leak findings when rolling back a rule.
- Restore source coverage and remove blanket ignores.
- Temporarily move **only the candidate rule** to advisory/shadow upon approval, keeping stable mandatory checks active.
- Build a positive fixture with an unredacted token and a negative fixture with `SafeAuditLogger`.
- Review dataflow, sanitizer models, and false-positive cases.
- Re-run on the same source snapshot and measure new-by-detector findings.
- Assign owners/triage capacity and write fix guidance.
- Canary one repo, then roll out by team/tier with stop criteria.
- Enforce hard gates only once the detector readiness review PASSES.

### Self-Assessment Question

**"When a rule produces too many FPs, does turning it off completely count as maturity?"** No. Maturity is the ability to **tune the detector while preserving positive detections**, backed by rollbacks and an independent risk ledger.

## 39. Case Study: ZAP Reports 0 Alerts After a Login Flow Change

### Hypothetical Context

OrderHub updates its SPA authentication flow. Previously the ZAP Baseline/DAST job hit 26 authenticated cases; afterwards it sees only `/login` and `/public`, yet reports `0 High`.

```text
Before:
  deployment: staging digest X
  test session A1: PASS
  required cases reached: 26/30
  passive scanner: complete
  verified findings: 2

After:
  deployment: staging digest Y
  test session A1: FAIL / login loop
  required cases reached: 2/30
  passive scanner: complete
  alert count: 0
```

### Correct Conclusion

- App deployment or auth harness changed and must be investigated.
- A completed passive queue **does not mean** 30/30 coverage.
- `0 alerts` is not evidence that the two prior findings were fixed.
- The new run is `AUTH_FAILURE + SCAN_INCOMPLETE` for protected scope.
- Keep prior findings in the backlog; never mark Fixed.
- Fix login/session fixtures and positive ALLOW controls.
- Re-run across the same actor/object/state matrix.
- Explicitly note if active DAST checks did not run per policy.

### What to Add at M2/M3

Mandate a health gate: **an authenticated ALLOW route must succeed** before any protected-surface DAST run counts as valid. This usually adds more security value than adding rules while the scanner cannot even enter the app.

## 40. Case Study: Scaling to 50 Repos While Missing a Critical Service

### Hypothetical Context

The program dashboard reports "50/50 repositories SAST enabled." A Java queue worker handling customer data exports lives in the same repo as the backend, yet the manual CodeQL build command compiles only `orders-api` and skips `report-worker`. All scanner jobs exit 0.

### Where Is the Gap?

- The **repo enabled** denominator holds true, yet **module analyzed** was never measured.
- The CodeQL database lacks critical worker source/models.
- Because the worker exposes no HTTP endpoints, ZAP cannot spider its job handlers.
- Authorization propagation from API enqueue to worker lacks integration tests.
- 0 critical code-scanning alerts do not prove the worker is safe.
- Repo-level maturity cannot mask a **critical service blind spot**.

### Remediation Steps

1. Add `report-worker` to the approved source/module inventory.
2. Inspect CodeQL extraction on commit X and fix build modes/commands per version.
3. Add Semgrep/code review for worker auth/delegation/query paths.
4. Use synthetic queue/export fixtures to test tenant/object permissions.
5. Record before/after source coverage under the same risk tier.
6. Open an owned/deadlined evidence gap until verified.
7. Raise service maturity only after module/async invariants are checked, never by repo count.

### Lesson

**Tool breadth is not evidence depth.** One blind spot in a critical module can outweigh 49 green static repos.

## 41. Practical Exercise: Building a Roadmap for Four Services

### Hypothetical Workshop Data

| Service | Tier | SAST State | DAST/Contract State | Gate |
|---|---|---|---|---|
| identity-api | R1 | 8/8 modules; queries healthy | 18/24 cases; token expiry missing | G2 |
| orders-api | R1 | 10/11 modules; shared-security missing | 31/42; cross-tenant gaps | G2 |
| portal-web | R2 | 5/6 modules | 7/16 SPA auth journeys | G1 |
| report-worker | R2 | 3/4 modules | Worker export permissions untested | G1 |

Figures are **exercise inputs**, not outputs from a live system.

### Task A — Assess Maturity Levels

Assign M0–M4 to each service and **justify with evidence**. Never assume M3 just because G2 exists. Record source/route denominators independently of scanners.

### Task B — Sequence Expansion

Prioritize gaps with clear blast-radius/identity/tenant impact—for instance, **shared-security module**, `buyer-B cross-owner access`, and `report-worker export` before deepening ZAP spidering on the portal.

### Task C — Pick a Gate Candidate

Pick `R1-SAST-NEW-CODE-HIGH` or `R1-DAST-AUTH-COVERAGE` and document:

- Allowed scope and target artifact.
- Mandatory source/route/rule inventory.
- Positive/negative/failure fixtures.
- Triage owner and false-positive workflow.
- Baseline/new-code distinction.
- Expected gate statuses (`PASS_WITHIN_SCOPE`, `INCOMPLETE`, `REVIEW_REQUIRED`, `BLOCK`).
- Exception/waiver policy.
- Canary/rollback plan.
- Developer/Platform support and latency budget.

### Task D — Failure Controls

In an **authorized lab**, simulate:

1. CodeQL skipping `shared-security`.
2. Semgrep rulepack failing to load the SQLi rule.
3. ZAP authentication hitting 401.
4. Report parser receiving an altered schema.
5. An expired waiver existing.
6. Raw evidence containing a synthetic test token.

Expected: final gate must return **NOT_APPROVED/INCOMPLETE/REVIEW**, never auto-PASS. Do not break live pipelines for drills.

### Task E — Draft a 30–60–90-Day Plan

Fill in owners, evidence, gate types, stop criteria, and outputs per month. Clearly state why hard gates remain closed if critical source/DAST cases are incomplete.

### Submission Template

```yaml
exercise_id: ADOPTION-ROADMAP-005
state: DESIGN_ONLY
inventory_ref: approved-workshop-manifest
services:
  - id: orders-api
    current_maturity: TO_ASSESS
    target_maturity: TO_JUSTIFY
    required_source_modules: 11
    verified_source_modules: 10
    required_actor_state_cases: 42
    verified_actor_state_cases: 31
planned_gate:
  id: R1-AUTHZ-COVERAGE
  mode: CANDIDATE_ADVISORY
  criteria_ref: TO_DESIGN
  positive_negative_fixtures: NOT_RUN
  failure_controls: NOT_RUN
  owner: PENDING
  approver: PENDING
  canary: NOT_STARTED
  rollback: TO_DEFINE
milestones:
  day_30: INVENTORY_AND_PILOT
  day_60: VERIFIED_REPEATABILITY
  day_90: CONDITIONAL_ENFORCEMENT
decision: NOT_EVALUATED
```

**`DESIGN_ONLY` does not mean deployed.** Replace `NOT_RUN` with real values only when authorized outputs exist. The point of the exercise is **defensible, bounded decision-making**, not boasting green percentages.

## 42. Self-Check Questions

1. **Does enabling Semgrep on every repo mean M3 is achieved?** No; source/rule coverage, triage, fixtures, and evidence-backed enforceable gates are needed.
2. **Can M0 report "0 Critical" as a safety conclusion?** No; valid measurements may not exist yet.
3. **How does M1 differ from M2?** M1 gains visibility into results; M2 adds repeatable scans, inventories, health checks, and review processes.
4. **How does M2 differ from M3?** M3 uses trustworthy results to enforce policy blocks with waiver governance.
5. **Does M4 mean 100% automated decisions?** No; human review remains essential for business risks, exceptions, and incidents.
6. **Does maturity equal scanner count?** No; detection, verification, remediation, and coverage must be proven.
7. **Why not take API denominators from crawler-discovered URLs?** Crawlers miss unlinked or protected routes.
8. **Why does SAST file coverage differ from threat coverage?** Parsing a file does not guarantee rules model every sink or business invariant.
9. **Does CodeQL exit 0 prove the database contains every module?** No; inspect extraction and source inventories.
10. **Do CodeQL default and advanced setups always give identical coverage?** No; languages, queries, and build configurations can differ.
11. **Does a direct-pattern Semgrep rule catch all SQL injections?** No; it may lack dataflow/framework models and suffer FPs/FNs.
12. **Does ZAP Baseline replace active SQLi testing?** No; it runs mainly spidering + passive analysis.
13. **Since spiders send real HTTP requests, what do they require?** Scope, permission, and side-effect controls.
14. **What is a DAST run seeing only `/login` with 0 alerts?** An auth/discovery gap, not a secure app.
15. **What must be tested before cross-tenant DENY checks?** Own-object ALLOW controls proving healthy sessions and fixtures.
16. **At M1, should every High severity alert auto-block?** No, not before detector calibration and owner workflows exist.
17. **How do G0 and G1 differ?** G0 observes; G1 publishes advisories/triage queues without blocking findings.
18. **What does G2 block?** Missing/invalid mandatory scans, coverage gaps, and broken report integrity.
19. **Which findings can G3 block?** Policy-eligible findings, typically verified or meeting calibration criteria.
20. **How does G4 differ from G3?** G4 adds release-artifact alignment, DAST, critical gap checks, freshness, and waivers.
21. **Can a failed scanner whose wrapper outputs 0 findings PASS?** No; it must return `SCAN_INCOMPLETE`/`REPORT_UNVERIFIED`.
22. **Can PASS ever return when denominator = 0?** Only under a reviewed not-applicable policy, never defaulting to 100%.
23. **Are PR changed-lines, changed-files, and full analysis with PR reporting identical?** No.
24. **Why are periodic full SAST scans still needed?** Legacy/updated detector coverage, inter-file paths, and missed source roots.
25. **Why not average SAST 90% and DAST 80%?** Different denominators render the combination meaningless.
26. **If new rules raise finding counts, did security worsen?** Not necessarily; new-by-detector coverage may have improved.
27. **Is new-by-detector the same as new-by-code?** No.
28. **Can a finding that vanishes when a rule is turned off be closed Fixed?** No; root-cause remediation and regressions are required.
29. **Is FP share among reviewed alerts the same as statistical FPR?** No; their denominators differ.
30. **Can recall be inferred solely from found alerts?** No, not without FNs measured on a labeled corpus.
31. **Can accepted risk mask a scanner outage?** No; an outage is a separate measurement failure.
32. **What makes a waiver valid?** Scope, risk, controls, owner, approver, expiry, and review triggers.
33. **Why are time budgets needed?** To keep scans sustainable and prevent queues/OOMs/429s/503s and CI bypasses.
34. **How do shadow scans differ from required gates?** Shadow evaluates impact without yet blocking releases under the new policy.
35. **How do canaries help?** They catch performance, FP, coverage, and privacy regressions before broad rollout.
36. **Does rolling back a detector erase newly confirmed findings?** No; the vulnerability still needs resolution.
37. **Is yesterday's full scan on an old image valid for today's release?** No, if artifact/source/conditions no longer match.
38. **Why must test fixtures include positive, negative, and failure cases?** To verify detection, precision, and fail-closed behavior.
39. **Is promoting maturity on day 90 right if critical gaps remain?** No; exit criteria follow evidence, not calendar dates.
40. **Which KPIs belong beside coverage?** Scan health, triage, confirmed risks, remediation, aging, gaps, freshness, and cost.
41. **Why must AppSec, QA, DevOps, and service owners stay aligned?** Tool configs, business oracles, CI integrity, and risk handling span multiple owners.
42. **What is the core goal of the roadmap?** Increasing evidence-backed detection and remediation capability, not simply multiplying tools and gates.

## 43. Maturity-Level Approval Checklists

### M0 → M1: Ready to Begin Observation

- [ ] Service owners, code owners, and risk tiers assigned.
- [ ] Source/language/module inventories align with services.
- [ ] DAST lab/staging environment and scan permissions approved.
- [ ] No production customer identities/objects used as fixtures.
- [ ] Initial SAST/DAST profiles and output owners exist.
- [ ] Scanner versions/rules/query packs recorded in manifests.
- [ ] `0 alerts` never treated as a security-safe verdict.
- [ ] Restricted storage exists for raw evidence.
- [ ] Initial triage backlog and known evidence gaps logged.
- [ ] Stop criteria defined for scope/security incidents.

### M1 → M2: Reliable and Repeatable Scans

- [ ] Source coverage denominator independent of scanner-selected targets.
- [ ] Required languages/modules actually parsed/extracted.
- [ ] Mandatory Semgrep rules / CodeQL query suites run under exact profiles.
- [ ] Priority detector classes backed by positive/negative/failure fixtures.
- [ ] CodeQL extraction/build modes and generated-source caveats documented.
- [ ] DAST Context/allowed origins and browser/session health verified.
- [ ] Required DAST method-route-actor-state inventory approved by owners.
- [ ] Passive queue/report completion never confused with full vulnerability coverage.
- [ ] Expected and observed results tracked for auth ALLOW/DENY.
- [ ] Source-to-sink/root-cause verification used instead of raw alert counts.
- [ ] Invalid schemas or missing scanners never turn into PASS.
- [ ] Canonical finding IDs and deduplication workflow active.
- [ ] Clear owners assigned for review, false positives, and remediation.
- [ ] Separate baseline/legacy backlog and evidence gap register maintained.
- [ ] Dashboards surface health/coverage/gaps/freshness.
- [ ] CI latency/runner/DAST budgets defined per service.
- [ ] Runbooks exist to fix scanner job failures.

### M2 → M3: Evidence-Based Blocking Gates

- [ ] Gate candidate has version/revision and policy owner.
- [ ] Rules/queries tested on source snapshots and fixtures.
- [ ] False-positive review cost measured and within handling budget.
- [ ] G2 required scan integrity passed canary testing.
- [ ] G3 scope clear: new-code vs full baseline, tiers, severities, verification states.
- [ ] Triage criteria separate confirmed from unverified findings.
- [ ] Confirmed risks never dropped due to alternate code paths or rule drift.
- [ ] Waivers include approvers, scope, expiry, and evidenced compensating controls.
- [ ] PR authors blocked from self-approving waivers or weakening gate checks to pass.
- [ ] Active DAST (if used) has explicit scope/authorization and isolated environment.
- [ ] Required actor/tenant/state tests include positive ALLOW controls.
- [ ] Side effects of denied mutations verified.
- [ ] Release gate reconciles source/deployed artifacts, rejecting stale results.
- [ ] Rollback exists for tool/rule/query/gate profiles while keeping confirmed findings.
- [ ] Authorized approvers sign off promotion per security policy.

### M3 → M4: Scaling and Self-Adaptation

- [ ] Maturity tracked per service/tier, not just team/repo.
- [ ] Gate policies/manifests versioned with audit history.
- [ ] Reporting separates new-by-code, new-by-detector, and new-by-coverage.
- [ ] Scanner versions/digests/rulesets pinned and upgraded under review.
- [ ] Rule/CodeQL pack/ZAP add-on/browser upgrades run through canaries.
- [ ] Scan freshness judged against exact artifact and threat scope.
- [ ] Additions to services/repos/modules/routes trigger corresponding test additions.
- [ ] High-risk incidents and false negatives generate new regression fixtures.
- [ ] Expiring exceptions trigger policy notifications/escalations.
- [ ] Full SAST scans complement PR-scoped scans.
- [ ] DAST schedules align with risk tiers while protecting critical invariants.
- [ ] Gaps and stale evidence retain owners/deadlines instead of vanishing from dashboards.
- [ ] Cost/review bottlenecks addressed without silently disabling checks.
- [ ] Audits and access controls over raw reports preserved continuously.
- [ ] Security gate outages governed by escalation/overrides and post-reviews.
- [ ] Regular retrospectives held with service owners and AppSec.

### General Checklist Before Declaring "Ready"

- [ ] Metric denominators, numerators, and definitions standardized.
- [ ] SAST and DAST coverage never mixed onto one combined chart.
- [ ] Production recall never claimed without ground truth.
- [ ] Detector severity never equated with absolute exploit probability.
- [ ] "All reviewed" never substituted for "all fixed."
- [ ] Accepted risk never marked Fixed.
- [ ] Unverified evidence gaps never closed prematurely.
- [ ] Tokens, PII, and sensitive source snippets never published.
- [ ] Active DAST never run on production without permission.
- [ ] Approvals, artifact refs, time windows, and decision records preserved.
- [ ] Unavailable scanners recorded as `NOT_RUN/SCAN_INCOMPLETE`.
- [ ] Experimental thresholds explicitly labeled `ADVISORY`.
- [ ] Hard-blocking gates backed by documentation and support owners.
- [ ] Verified lesson Markdown serves as instructional documentation; **academic STEP 6 Content QA not yet executed**.

## 44. One-Page Runbook: Should We Promote a Service's Gate Now?

### Step 1 — Mandatory Checks

```text
A. Approved service inventory / risk tier?
B. Required source and runtime case denominators known?
C. Tool versions, rules and query packs pinned/recorded?
D. SAST source/extraction and DAST auth/scope health verified?
E. Positive/negative/failure controls pass in test fixtures?
F. Findings have owners and triage policy?
G. Verified new risks have remediation and waiver path?
H. Scan duration and privacy/safety within budget?
I. Baseline/full scan and release artifact freshness defined?
J. Canary and rollback ready?

If any mandatory item fails:
  Do not promote to stricter required gate.
  Keep current safe control and log gap/owner/deadline.
```

### Step 2 — Choose Action

| Outcome | Action |
|---|---|
| No inventory or owner | Stay M0, complete baseline |
| Pilot has outputs but lacks reviews/fixtures | Stay M1/G1, improve detectors |
| Health/coverage proven by tests | Canary M2/G2 |
| Precision, cases, and waivers ready | Per-service M3/G3 |
| Release assurance + drift/retest/rollback ready | M3/G4 or M4 |
| Tool/target integrity lost after upgrade | Roll back candidate, retain risk records |
| Confirmed Critical finding | Remediate immediately per policy regardless of maturity labels |
| Insufficient permission for active DAST | Halt active, use staging/lab/alternative evidence |
| DAST 0 alerts with auth failure | `SCAN_INCOMPLETE`, never call PASS |

### Step 3 — Hold Review Meeting and Record Decision

Minimum record:

```yaml
# Internal maturity review result template.
review_id: ADOPTION-GATE-REVIEW-005
service: orders-api
current_maturity: M2
proposed_maturity: M3
gate_candidate: R1-NEW-CODE-HIGH
source_snapshot: TO_RECORD
target_artifact: TO_RECORD
coverage:
  required_modules: TO_RECORD
  analyzed_modules: TO_VERIFY
  required_api_cases: TO_RECORD
  valid_api_cases: TO_VERIFY
controls:
  positive_negative: NOT_RUN
  failure_tests: NOT_RUN
  reporter_integrity: NOT_VERIFIED
operations:
  p90_minutes: NOT_MEASURED
  report_privacy: NOT_VERIFIED
governance:
  backlog_owner: PENDING
  waiver_approver: PENDING
  rollback_profile: PENDING
decision: NOT_APPROVED
next_review: "YYYY-MM-DD"
```

Flip `NOT_APPROVED` to `APPROVED` only once **authorized personnel** have reviewed evidence and all mandatory items pass. That is how you move from "wanting more gates" to "proving gates make accountable decisions."

## 45. Official Documentation and Usage Boundaries

The references below are selected for **designing maturity-based rollouts**, not to assert that any scanner version is "latest" or compatible with every environment.

- **Semgrep documentation, rules, CI workflows:** https://semgrep.dev/docs/
- **Semgrep writing and testing rules:** https://semgrep.dev/docs/writing-rules/overview and https://semgrep.dev/docs/writing-rules/testing-rules/
- **GitHub CodeQL default setup:** https://docs.github.com/en/code-security/how-tos/find-and-fix-code-vulnerabilities/configure-code-scanning/configure-code-scanning
- **GitHub CodeQL advanced setup:** https://docs.github.com/en/code-security/how-tos/find-and-fix-code-vulnerabilities/configure-code-scanning/configuring-advanced-setup-for-code-scanning
- **CodeQL query suites (`default`, `security-extended`):** https://docs.github.com/en/code-security/concepts/code-scanning/codeql/codeql-query-suites
- **CodeQL compiled-language build modes:** https://docs.github.com/en/code-security/how-tos/find-and-fix-code-vulnerabilities/manage-your-configuration/codeql-for-compiled-languages
- **ZAP Baseline Scan and passive behavior:** https://www.zaproxy.org/docs/docker/baseline-scan/
- **ZAP Automation Framework and scans:** https://www.zaproxy.org/docs/automate/automation-framework/
- **ZAP Full Scan (active checks):** https://www.zaproxy.org/docs/docker/full-scan/
- **OWASP SAMM (Software Assurance Maturity Model):** https://owaspsamm.org/
- **OWASP ASVS (Application Security Verification Standard):** https://owasp.org/www-project-application-security-verification-standard/
- **OWASP Web Security Testing Guide:** https://owasp.org/www-project-web-security-testing-guide/
- **NIST SSDF SP 800-218 (Secure Software Development Practices):** https://csrc.nist.gov/pubs/sp/800/218/final

**Timing note:** CodeQL default/advanced setup, GitHub Code Security entitlements, build modes, query packs, ZAP add-ons, and Semgrep products evolve across versions, hosting systems, and licensing terms. Before live deployment, verify official documentation, compliance requirements, pinned versions, permissions, and environment capabilities at deployment time.

**Model note:** M0–M4 and G0–G4 are **practical instructional frameworks defined by this lesson**, not OWASP SAMM certifications or mandatory NIST tiers. Figures like `p90=12 minutes`, `42 test cases`, `1500 requests`, and 90-day deadlines are **illustrative**, not universal thresholds. They become useful only when replaced with your organization's measurement contract and decisions.

**Conclusion:** A mature DevSecOps roadmap is not "put more tools in CI and block more PRs"; it is building a loop of **know scope → scan reliably → verify evidence → remediate → measure gaps → enforce with proof → optimize continuously**. With **Semgrep/CodeQL**, depth comes from source/rule/query coverage and dataflow/fixture verification; with **OWASP ZAP**, depth comes from runtime scope, authenticated roles, API/state journeys, and request safety. At every step, **measurement health stays independent of finding counts**, false positives follow a formal workflow, verified risks have owners, and unverified areas are never declared safe.

An organization should promote from **advisory** to **hard gates** only after testing the gate itself with positive, negative, and failure controls, achieving tier-appropriate source/runtime coverage, explaining PASS/BLOCK/REVIEW decisions transparently, and securing safe canaries/rollbacks. Documenting **why a service is not yet ready to promote** is itself a mark of maturity: it protects CI/CD credibility and scales SAST/DAST according to real capability rather than dashboard colors.
