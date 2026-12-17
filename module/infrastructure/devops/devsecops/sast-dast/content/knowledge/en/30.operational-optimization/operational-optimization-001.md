# Splitting Scan Schedules by Criticality and Change Velocity

## Lesson Objectives and Scope

An organization with dozens of services cannot treat **every security scan as needing to run at the same time, at the same frequency, and with the same configuration**. A payment API handling sensitive data, exposed to the Internet, and deployed multiple times per day requires a different testing regimen than an internal documentation website that rarely changes. However, scanning less frequently must never mean **neglecting assets**, and increasing check frequency does not by itself prove safety if the scanner errors out, lacks access permissions, or fails to inspect the right code/build.

This lesson belongs to the **Operational Optimization** chapter of the **DEVSECOPS_SAST_DAST** module. Within this learning scope, learners need to **distinguish SAST from DAST; read and verify vulnerabilities; and integrate Semgrep, CodeQL, and OWASP ZAP in CI/CD**. The central topic is designing **scan schedules based on asset criticality, change velocity, and risk-increasing events**, while balancing coverage, feedback latency, runner cost, environmental impact, and remediation ownership.

After this lesson, learners will be able to:

1. Distinguish **criticality**, **change velocity**, **exposure**, **exploitability**, **residual risk**, and **finding severity**.
2. Create an **asset catalog with owner, scope, deployment, data, and change history** as scheduling input.
3. Design a policy combining **event-driven scans** (PR, merge, release, dependency/rule update, incident) with **periodic scans**.
4. Select appropriate depths of **Semgrep, CodeQL, ZAP passive/baseline, authenticated DAST, and active scan** aligned with risk and granted permissions.
5. Build a **criticality × change velocity** matrix, compute schedules, scan budgets, and capacity, and handle overdue obligations.
6. Clearly separate **scheduled scans, actually executed scans, valid checks, coverage, findings, and release decisions**.
7. Optimize PR latency while maintaining full scans, catch-up scans, test fixtures, and appropriate regressions.
8. Monitor operational metrics, manage exceptions, automatically trigger checks when risk changes, and execute an acceptable PoC.

> **Safety principle:** All hosts, data, services, schedules, and policies in this lesson are **synthetic examples**. Only run DAST/crawlers/active scans on owner-authorized environments under Rules of Engagement (ROE) with limits on requests, duration, roles, and synthetic data. Do not generate traffic that disrupts production or test other people's data. Semgrep/CodeQL/ZAP commands depend on version, mode, and CI permissions; all YAML/script snippets below are noted as **illustrative**, not workflows executed or verified on a real system.

## 1. Why Split Scan Schedules?

### 1.1. Both Extremes Cause Problems

**Approach A — Scan every asset on every commit:** a large codebase runs full CodeQL database analysis, the full Semgrep ruleset, and a ZAP active scan on every PR. Potential consequences include:

- PR feedback is too slow, causing developers to work around or disable checks.
- CI runners and staging environments become overloaded.
- Scanners generate duplicate findings/tickets, causing **alert fatigue**.
- DAST active scans cause side effects if run on stateful routes.
- All cost is spent on unchanged parts, while a critical service still has **blind spots**.

**Approach B — Monthly scans only:** CI stays green quickly, but an auth middleware change can reach production before being checked; a dependency/rule update that detects a new vulnerability is not run until the next scheduled window.

The appropriate operational approach is **scanning at the right time, on the right target, at the right depth, with a non-bypassable minimum policy**.

### 1.2. A "Scan Schedule" Is Not Just Cron

A complete security schedule consists of:

~~~text
Asset + owner + criticality + change signals
    ↓
Policy: scan type / trigger / interval / depth
    ↓
Queue and approved execution window
    ↓
Tool execution and scope validation
    ↓
Raw findings + coverage + diagnostics
    ↓
Triage / remediation / exception / release decision
    ↓
Metrics + next due date + escalation
~~~

A cron job that creates a schedule without **knowing whether the scan actually ran against the intended scope** is an incomplete operational schedule.

### 1.3. Three Objectives to Optimize Simultaneously

| Objective | Question | Example Measurement |
| --- | --- | --- |
| **Timeliness** | After a risky change, how soon is a security signal available? | Time from PR/merge/deploy to valid assessment |
| **Coverage** | Were the right source, routes, roles, and queries evaluated? | Planned vs validly evaluated modules/cases |
| **Cost and safety** | How many runners, traffic, accounts, and side effects does the scanner incur? | CPU-minutes, DAST request budget, incidents |

Optimization does not mean minimizing scan minutes regardless of coverage. A 30-second scan that failed to load its query pack is **not better** than a complete 10-minute scan.

### 1.4. Do Not Use Finding Count as the Sole Risk Metric

A service with 0 alerts may be due to:

- Code actually having been fixed.
- The rule pack having been changed or disabled.
- The scanner failing to analyze a module.
- ZAP only scanning the login page.
- The report being lost or pulled from an old commit.
- A business logic flaw lacking a suitable SAST/DAST rule.

Scan schedules must use **asset/change metadata independent of finding counts**. Existing findings are **one of several priority-increasing factors**, not the only factor.

## 2. Separating Risk Concepts to Avoid Mis-Scoring

### 2.1. Asset Criticality

**Criticality** answers: *If this function or data is compromised, how severe is the impact on the organization?* Factors may include:

- Financial, payment, identity, PII, or secret data.
- Critical authentication, authorization, administration, or logging/audit roles.
- Impact on **confidentiality, integrity, and availability**.
- Scope of customers, tenants, revenue, and dependent services.
- Propagation potential / blast radius.
- Legal/contractual constraints and SLA requirements.
- Systems with production privileges or strong signing keys/credentials.

Criticality **does not change merely because of a new commit**. It is a business/technical property of the asset that requires owner confirmation and periodic review.

### 2.2. Change Velocity

Change velocity is not simply **lines of code**. It may include:

- Number of PRs/merges to security-impacting source or config.
- Number of **successful** deployments to staging/production.
- Changes in auth, authorization, API schema, secrets, routing, or dependencies.
- Changes in shared libraries, API gateways, or IaC/CI config.
- Churn rate of routes and data.
- Newly enabled feature flags even when source is unchanged.

A **one-line** change in middleware that removes an authorization check can matter more than 3,000 lines of documentation edits. Therefore, **commit count is a signal**, while **change type** must be evaluated separately.

### 2.3. Exposure Does Not Equal Criticality

An internal app processing sensitive data may be highly critical yet reachable only over a restricted network. A public landing page has high exposure but low impact. Both need protection, though their configurations and scan schedules **may differ**.

| Asset | Criticality | Exposure | Changes | Scheduling Consequence |
| --- | --- | --- | --- | --- |
| Payment API | Very high | Public | Many/day | PR checks, periodic deep scan, prioritized staging DAST |
| IAM/auth service | Very high | Internal + trust core | Infrequent but sensitive | Strong gates for every auth change, regular full scan |
| Public marketing site | Medium/low depending on data | Public | Very frequent content changes | Lightweight commit checks; selective deep scan |
| Internal HR application | High due to PII | Internal | Weekly | Authenticated coverage and data controls |
| Archived docs | Low | Internal | Hardly any | Minimum baseline, scan after relevant changes |

**"Internal" does not mean "zero risk."** Lateral movement and compromised internal accounts can still make internal applications targets.

### 2.4. Threat/Incident Signals Can Override Periodic Schedules

Examples of events requiring **immediate re-prioritization**, without waiting for cron:

- Disclosure of a severe vulnerability affecting an in-use dependency/service.
- Detection of exposed credentials or suspicious behavior.
- Changes to authentication, authorization, API gateway, or CORS.
- Addition of a public endpoint or increased exposure.
- Release of an urgent security hotfix.
- Query/rule pack update that detects a new bug class.
- Prior scanner/ruleset failure rendering a period's coverage untrustworthy.

Do not automatically assume "new CVE ⇒ must active-scan production immediately." First verify whether the **asset is affected**, choose **SAST/SCA/config review or authorized staging DAST**, and set remediation deadlines per the response process.

### 2.5. Finding Severity Differs from Scan Priority

| Concept | Unit | Example |
| --- | --- | --- |
| Asset criticality | Service/asset | Payment service = critical |
| Scan priority | Scheduled assessment | Re-scan payment after auth change = P0 |
| Finding severity | A specific issue | SQL injection candidate = High per rule |
| Technical verdict | Review outcome | Confirmed / FP / Needs investigation |
| Risk disposition | Handling decision | Fix / accepted risk / mitigation |
| Release decision | Specific commit/build | Allow / block / review |

**Do not automatically promote every raw alert on a critical asset to a confirmed critical vulnerability.** Conversely, a medium finding on a system containing PII may receive higher remediation priority when exposure/impact justifies it.

## 3. Event-Driven and Periodic Scans Must Complement Each Other

### 3.1. Event-Driven Triggers

Common triggers:

| Trigger | Typically Appropriate Scan/Action | What to Verify |
| --- | --- | --- |
| PR opened/updated | Semgrep fast SAST, CodeQL PR mode as supported | Correct source SHA, changed scopes, query/rule revisions |
| Merge to main | Full/expanded SAST per policy | Proper build, complete files/modules |
| Image/release candidate build | Dependency/config scan and approved SAST results | Source→artifact provenance |
| Staging deploy | ZAP baseline/passive and approved authenticated routes | Correct image digest, test accounts, and ROE |
| API route/auth middleware change | Targeted AuthN/AuthZ regression + SAST | Role/object matrix, not just spider |
| Dependency/security advisory | Affected inventory, rerun relevant analysis | Applicable component/version; urgency |
| Query/rule pack update | Regression fixtures, rebaseline impacted assets | Drift and newly detected issues |
| Incident/hotfix | Targeted retest and impact assessment | Approval, time budget, and evidence |
| Service changes owner/exposure | Recompute scan tier and schedule | Updated CMDB/asset mapping |

**Event-driven does not replace periodic scans:** even without new commits, new advisories, rule updates, exposed service config drift, or a missed job can still occur.

### 3.2. Time-Driven Triggers

Periodic scans require:

- **Minimum cadence** by criticality/change tier.
- **Due dates**, not just "monthly cron."
- **Catch-up** mechanism after runner downtime/maintenance.
- **Completion validity check**, not just job status.
- Re-review of scope/rules/fixtures when the system changes.
- Exemption/waiver if unable to run before the deadline.

For example, a critical service running PR SAST on every change may still need **weekly full-repository CodeQL** because PR diff feedback does not cover all code paths.

### 3.3. Three Different Clocks

~~~text
Clock A: Since last relevant code/config change
Clock B: Since last valid full assessment
Clock C: Since last validated runtime deployment scan
~~~

These three values **cannot substitute for one another**. A SAST scan 5 minutes ago does not prove ZAP checked the new deployment; a post-deploy DAST scan does not prove CodeQL ran all required query packs.

### 3.4. Sample Orchestration Diagram

~~~mermaid
flowchart TD
    A["Asset catalog: owner, criticality, exposure"] --> D["Scheduling policy"]
    B["Events: PR, merge, release, advisory, incident"] --> D
    C["Timers: full-scan due dates, waiver expiry"] --> D
    D --> E{"Approved scan type and target?"}
    E -->|SAST| F["Semgrep/CodeQL on trusted source revision"]
    E -->|DAST| G["ZAP on approved staging artifact"]
    E -->|Cannot run| H["NOT_EVALUATED + owner/escalation"]
    F --> I["Execution + coverage + findings"]
    G --> I
    I --> J{"Valid assessment for planned scope?"}
    J -->|No| K["QUALITY_GAP: retry/fix/waiver"]
    J -->|Yes| L["Triage, security gate, evidence"]
    K --> M["Update ledger and next due"]
    L --> M
~~~

This is a **conceptual** architecture. The policy/scheduler must not generate out-of-ROE URL targets or automatically run active scans from an advisory notification.

## 4. Foundational Data: The Asset Catalog Must Be Trustworthy

### 4.1. Without Inventory, Schedules Optimize the Wrong Targets

A scheduler unaware that **the payment API changed teams** or **a new admin endpoint became public** may keep treating the asset as internal low-risk. An organization-appropriate source of truth (service registry/CMDB/git deployment inventory) with **up-to-date owners** is required.

### 4.2. Minimum Field Set

~~~yaml
# Internal asset catalog example; not a native Semgrep/CodeQL/ZAP config.
asset:
  id: "svc-payments"
  display_name: "Payments API"
  repository: "payments-service"
  owner: "payments-team"
  security_owner: "appsec-platform"
  tier: "T0"
  business_impact: "critical"
  exposure: "public"
  data_class: "regulated-financial"
  code_languages: ["java-kotlin"]
  build_artifact: "container-image-digest-from-ci"
  deployment:
    production: "payments-prod"
    approved_dast: "payments-isolated-staging"
  known_interfaces:
    - "GET /api/v1/payments/{id}"
    - "POST /api/v1/payments"
  approved_scanning:
    sast: ["semgrep", "codeql"]
    dast: ["zap-passive-staging", "targeted-authorized-tests"]
    active_dast: "requires separate ROE approval"
  last_owner_review: "example-review-date"
~~~

Do not store tokens/credentials in the catalog. A field like `tier: T0` needs a shared definition; do not let each team interpret tiers differently.

### 4.3. Three Identifiers Must Match

~~~text
Source revision (commit)
    → Build artifact (image/package digest)
    → Deployed runtime (staging/production release)
~~~

A CodeQL scan of commit A and a ZAP scan of staging build B **do not constitute SAST+DAST evidence for the same release**, unless provenance proves their equivalence.

### 4.4. The Catalog Must Also Capture "Do Not Scan"

Important fields:

- Forbidden hosts/routes and destructive methods.
- DAST environment approved by the service owner.
- Account fixtures/roles **as references to a secret manager**, not raw credentials.
- Maintenance windows / load limits.
- Data retention and report access permissions.
- Required languages/query suites and important API operations.
- Owner verifying remediation/waivers.

**Do not infer from a public URL in a repository's README that the URL is an authorized ZAP scope.**

### 4.5. Service Dependencies Change the Blast Radius

An internal auth gateway may deploy infrequently yet affect 40 services. When auth policy changes, it may require:

1. Targeted SAST on the gateway/shared libraries.
2. Regression checks on selected high-risk downstream services.
3. API auth behavior tests on staging.
4. Scheduled full tests for consumers.

Do not scan only the gateway repo and declare all consumers safe. A **dependency/consumer inventory and impact scope** are needed, without unbounded fan-out.

### 4.6. Metadata Freshness Checks

If the catalog lists an owner who left the team or exposure was not verified after a major change:

~~~text
Asset score quality: INCOMPLETE
Action: security owner review or conservative tier
Do not silently downgrade because field is blank
~~~

A scheduler lacking data should **escalate/assign a conservative default**, not automatically classify as low-risk to reduce load.

## 5. Two-Dimensional Evaluation Model: Criticality × Change Velocity

### 5.1. Start with a Small, Explainable Scale

Example **criticality C** scale (not the CVSS standard):

| C | Meaning | Example Criteria |
| ---: | --- | --- |
| **4** | Critical | Payment, identity/auth, production admin, sensitive multi-tenant core |
| **3** | High | Customer PII API, high-business-impact backend |
| **2** | Medium | Public content site with contact form, internal operational tool |
| **1** | Low | Non-sensitive static content, isolated service with low impact |

**Change velocity V** scale, measured over an **organization-chosen rolling window**:

| V | Illustrative 30-Day Signals | Meaning |
| ---: | --- | --- |
| **4** | Nearly daily deploys or many security-relevant changes | Rapid |
| **3** | Multiple deploys per week | Frequent |
| **2** | A few deploys/changes per month | Moderate |
| **1** | Hardly any changes; verified no relevant changes occurred | Rare |

Timeframes are **policy examples**, not absolute numbers suited to every team. For auth-critical code, even a small change still requires an **event-triggered scan** even when V=1.

### 5.2. Why a Single Formula Is Not Enough

One can start with:

\[
P_{\text{baseline}} = w_C \cdot C + w_V \cdot V,
\]

where `w_C` and `w_V` are chosen by the organization, e.g., `w_C = 2` and `w_V = 1` to prioritize impact. However:

- C×V does not reflect **sudden increases in exposure**.
- A shared auth library has low V but **critical changes**.
- Open auth flaws may mandate re-scanning after a fix.
- Overdue status (staleness) must raise urgency based on **time-since-valid-scan**.
- A system lacking scan evidence needs pipeline quality verification prioritized.

Therefore, **the two-dimensional matrix is the baseline**, while **security override events** and **minimum cadence** make the schedule safer.

### 5.3. Illustrative Tiering Matrix

Cells represent **relative priority tiers**, not durations directly:

| Criticality \\ Velocity | V1 – Rare | V2 – Moderate | V3 – Frequent | V4 – Rapid |
| --- | --- | --- | --- | --- |
| **C4 – Critical** | P1 | P1 | **P0** | **P0** |
| **C3 – High** | P2 | P1 | P1 | **P0** |
| **C2 – Medium** | P3 | P2 | P2 | P1 |
| **C1 – Low** | P3 | P3 | P2 | P2 |

Here `P0` requires top attention, while `P3` still **must never be permanently skipped**. Organizations can adjust thresholds to match their threat model, regulations, and CI budget.

### 5.4. Applying Overrides on Events

An illustrative policy:

~~~text
Base priority = matrix(C, V)

Raise to urgent / apply separate response plan if:
  - exploited-in-the-wild advisory affects asset
  - exposed auth or payment code changed
  - new externally reachable endpoint
  - confirmed critical finding is fixed and requires verification
  - scan was invalid or overdue beyond allowed SLA

Keep a minimum full-scan cadence for every asset.
Allow lowering priority only with documented owner/security review.
~~~

**Do not mechanically add advisory points** without knowing the affected component/version. Verify applicability before triggering tools.

### 5.5. Avoiding False Precision

If C4V3 yields "risk score = 97.43", the number looks exact yet may lack foundation. Rather than trusting decimals:

- Use **transparent tiers**.
- Record **why** an asset belongs to that tier.
- Test counterintuitive cases: public login with low deploy rate, internal PII with high change rate.
- Require approvers for exceptions and score changes.
- Compare schedule policy against **actual incident/coverage outcomes**.

The most useful measure is **reducing the window of unevaluated risk** within evidenced scope, not polishing numerical scores.

## 6. From Priority Tiers to Concrete Scan Schedules

### 6.1. Mapping Priority Tiers to Check Types

Instead of writing only "P0 scans daily," specify:

| Tier | Change-Triggered SAST | Periodic Full SAST | Staging DAST within ROE | Coverage Review |
| --- | --- | --- | --- | --- |
| **P0** | Every relevant PR with fast rules and risk-specific checks; mandatory gate | E.g. weekly | Baseline/passive on approved deployment; authenticated targeted tests after major changes; deep scan per ROE | Every cycle and after major changes |
| **P1** | Relevant PRs with mandatory ruleset | E.g. biweekly | Baseline on significant deploys; periodic authenticated scan | Per sprint |
| **P2** | Fast PR/merge checks per policy | E.g. monthly | Baseline after relevant release; targeted tests on risk trigger | Monthly |
| **P3** | Lightweight checks after changes | E.g. quarterly | Approved baseline after release/exposure change if runtime target exists | Quarterly |

**This is an illustrative schedule, not a mandatory standard from OWASP/NIST or a guarantee of regulatory compliance.** Systems with legal/customer obligations may need shorter intervals. **High priority does not grant authority to run ZAP active scans on production.**

### 6.2. Separating "Frequency" and "Depth"

A P0 service does not necessarily need full CodeQL database analysis and ZAP active scan after every README edit. A sensible strategy might be:

- **Fast PR SAST:** early signal, targeted ruleset, feedback within PR SLA.
- **Periodic Deep SAST:** full-repository Semgrep/CodeQL with approved modules and query suites.
- **DAST baseline:** spider/passive on authorized staging.
- **DAST authenticated:** browser/API flows for roles, objects, and protected routes.
- **DAST active:** only in an approved window/ROE, with fixtures/stop conditions.
- **Post-fix regression:** retest confirmed issues on the fix artifact without waiting for the periodic cycle.

A good schedule must state **what is evaluated and what remains unevaluated** for each layer.

### 6.3. Minimum Cadence Does Not Replace Urgent Events

For example, a critical service with a 7-day full scan cadence:

~~~text
Monday: scheduled full SAST valid
Wednesday: affected dependency advisory confirmed
Wednesday: targeted assessment triggered; no wait for Monday
Thursday: fix commit + required regression and SAST gate
Next Monday: full assessment still due unless policy formally adjusts
~~~

**A targeted advisory scan does not automatically reset the full-scan clock.** Only an assessment satisfying full requirements may update `last_valid_full_scan`.

### 6.4. Due Dates Must Be Based on Valid Scans

~~~yaml
# Normalized scheduling ledger, NOT a native CodeQL/Semgrep/ZAP config.
due_item:
  asset_id: "svc-payments"
  assessment_type: "CODEQL_FULL"
  priority: "P0"
  cadence_days: 7
  last_valid_at: "2026-11-30T02:00:00Z"
  due_at: "2026-12-07T02:00:00Z"
  status: "DUE"
  owner: "payments-team"
  overdue_policy: "escalate and schedule catch-up"
~~~

Dates are illustrative. **`last_valid_at` differs from `last_job_started_at`.** If today's scan crashed, the scheduled obligation has not been fulfilled.

### 6.5. Computing Due Dates

\[
\text{Next due time}=\text{Last valid full assessment time}+\text{allowed interval}.
\]

A risk event can create a separate due item **immediately**. Do not implement flawed logic:

~~~text
last_started_at = today
next_due = today + 30 days
~~~

if today's scanner failed; that creates **false freshness** and extends the unassessed window.

### 6.6. Defer, Skip, and Fail Statuses Must Have Distinct Meanings

| Situation | Proper Recording |
| --- | --- |
| Staging under maintenance | `DEFERRED_BY_APPROVED_WINDOW` + due/owner |
| Scanner engine error | `SCANNER_FAILED`, create catch-up |
| Target returns 429 per ROE | `PARTIAL_SAFE_STOP` |
| Approved waiver exists | `WAIVER_APPROVED_WITH_GAP` + expiry |
| PR touches docs only and deep CodeQL is not scheduled | `NOT_SCHEDULED_BY_POLICY` |
| Host does not support SARIF upload | `HOST_INGESTION_UNAVAILABLE`, choose another evidence path |

None of these cases may be converted into "0 vulnerabilities" or an implicit `PASS`.

## 7. Layering Semgrep, CodeQL, and ZAP into the Schedule

### 7.1. Tools Produce Different Signals

| Tool/Mode | Input | Schedule Role | Limitations |
| --- | --- | --- | --- |
| **Semgrep fast rules** | Source/relevant files | PR feedback | Pattern/taint/engine/ruleset coverage depends on version |
| **Semgrep expanded/full** | Full repo/source | Merge, scheduled SAST | File exclusions, rule drift |
| **CodeQL CLI/action** | Code database and approved queries | Deep SAST PR/full | Build/extraction, query versions, SARIF |
| **ZAP passive/baseline** | Authorized HTTP traffic | Staging deployment | Does not replace authenticated business tests |
| **ZAP authenticated/browser** | Test identities and staging runtime | Role/API change, periodic DAST | ROE, session, crawler coverage, side effects |
| **ZAP active scan** | Approved payload testing | Separate security testing window | Not automatic on every commit |

**SAST and DAST do not replace each other.** Semgrep/CodeQL inspect source/data flow; ZAP inspects runtime. BOLA, tenant boundaries, or business logic often require **API/integration assertions** with A/B fixtures.

### 7.2. Fast Feedback Is Not a Full Assessment

~~~text
PR #184:
  Semgrep fast: completed on changed Java/API files
  CodeQL full: scheduled on main
  ZAP DAST: scheduled after approved staging deployment

Correct:
  "No new blocking Semgrep findings in evaluated PR scope."

Incorrect:
  "Complete SAST and DAST passed."
~~~

Name checks after their **actual scope and mode**. Avoid a single `Security PASS` check representing unrun checks.

### 7.3. CodeQL Full Assessment Has Extraction Conditions

A `CODEQL_FULL` due item for Java/Spring must include:

- Supported source SHA/branch, language, and build mode for the version.
- Expected modules vs actual database extraction coverage.
- Approved query suite/revision.
- Analysis/diagnostics, SARIF validity, and ingestion outcome.
- Query/engine drift compared to baseline.

**An empty SARIF does not reset the full-scan due date if the database missed a required module.**

### 7.4. ZAP Schedules Follow Deployments, Not Source Alone

~~~text
Source SHA -> Build artifact digest
           -> Staging deployment digest
           -> ZAP context/scope/user/ROE
           -> HTTP observations, coverage, findings
~~~

If staging has not deployed the new build yet, a ZAP report on the old build does not represent the new release. Separate the **SAST PR clock** and **DAST deployment clock**.

### 7.5. DAST Baseline Alone Is Insufficient for Protected API Coverage

ZAP baseline can spider public pages and run passive scanning depending on mode/version, but it does not automatically traverse SSO/role/tenant flows. A critical service may need:

- Baseline on an approved deployment.
- Authenticated scripted journeys for key routes.
- Role/object/tenant matrix.
- Active scanning only within a separate ROE/maintenance window.

If `GET /api/orders` only returns a login redirect, report **AUTH_COVERAGE_FAILED**, not "ZAP clean."

### 7.6. Tool Capabilities Must Be Verified

Do not assume Semgrep has identical engine/PR integrations across all plans; that CodeQL supports every build mode/language/host; that GitHub/GitLab/Jenkins all ingest SARIF identically; or that every ZAP image includes AJAX Spider/browser drivers. A required scan unsupported by the environment must be marked `NOT_EVALUATED/CONFIGURATION_GAP`, with an owner and remediation plan.

### 7.7. Complementary Evaluation Layers

~~~mermaid
flowchart LR
    A["PR"] --> B["Semgrep fast"]
    A --> C["Risk-specific source/authorization tests"]
    D["Main / scheduled"] --> E["Semgrep expanded + CodeQL"]
    F["Staging deployment"] --> G["ZAP passive / baseline"]
    F --> H["Authenticated targeted DAST"]
    I["Separate ROE/window"] --> J["ZAP active if approved"]
    B --> K["Shared evidence and coverage ledger"]
    C --> K
    E --> K
    G --> K
    H --> K
    J --> K
    K --> L["Quality gate + security/release decision"]
~~~

This is a **reference architecture**, not advice to run every tool/mode in every environment.

## 8. Triggers by Change Type: Not All Commits Are Equal

### 8.1. Change Classification

A PR can carry multiple labels:

~~~text
DOCS_ONLY
UI_PRESENTATION
API_ROUTE_OR_CONTRACT
AUTHN_OR_SESSION
AUTHZ_OR_TENANT_POLICY
PAYMENT_OR_FINANCIAL_FLOW
DEPENDENCY_OR_BUILD
INFRA_EDGE_OR_NETWORK
SECURITY_RULES_OR_CI_POLICY
FEATURE_FLAG_OR_RUNTIME_CONFIG
SECURITY_FIX
UNKNOWN_HIGH_IMPACT
~~~

Automated classifiers using paths/owners/tags require review; PR authors must not be allowed to self-label "docs-only" to bypass required gates.

### 8.2. Mapping Change Types to Checks

| Change | Illustrative Minimum Checks | Why |
| --- | --- | --- |
| Genuine docs-only | Lightweight policy checks; keep full clock | No runtime change, yet metadata/supply-chain risks exist |
| UI rendering/input | Semgrep JS/TS; browser DAST post-deploy if needed | DOM/XSS/input |
| Added API route | SAST + contract tests + staging discovery | Expands attack surface |
| Auth/session | Deep SAST + auth regression + targeted DAST | Identity/session risks |
| Object/tenant policy | A/B fixture integration tests + SAST | BOLA is often hard to infer from rules alone |
| Payment flow | SAST + approved functional security tests | Side effects and business impact |
| Dependencies | SCA/advisory evaluation + affected code tests | Component vulnerabilities |
| Edge/CORS/TLS/config | IaC/config checks + runtime verification | Source alone does not prove actual headers |
| CI/ruleset config | Positive/negative rule fixtures + gate integrity | Prevents self-disabling scanners |
| Feature flag enabling endpoint | Staging auth/route DAST | Runtime changes despite unchanged source |
| Confirmed issue fix | Targeted regression, re-scan same build | Verifiable remediation |

Do not look solely at file extensions: changes to Helm values, feature flags, or `application.yml` can expose a sensitive endpoint.

### 8.3. A One-Line Change Can Be Severe

~~~java
// Example guard designed to protect A/B data.
if (currentActor.isAdmin()
        || order.ownerId().equals(currentActor.id())) {
    return order;
}
~~~

If a PR removes the owner guard, the line diff is tiny yet requires **urgent authorization regression**. Never rely solely on churn metrics to decide scan depth.

### 8.4. Signals Outside Git

An asset's exposure/behavior can change without a code merge:

- Feature flags, routing/ingress/WAF.
- Cloud IAM permissions, certificate/TLS config.
- Dependency/base image updates, secret rotation.
- API gateway configurations, data migrations.
- Runtime rollouts or rollbacks.

The scheduler needs **trusted-provenance signals**, not just cron/commit counts; never automatically trigger active scans on production.

### 8.5. When the Classifier Is Uncertain

~~~text
Change: shared-auth library lockfile
Classification: AMBIGUOUS_SECURITY_IMPACT
Action:
  owner review + minimum mandatory SAST
  impact analysis of dependent services
  do not auto-skip auth regression
~~~

**Missing or ambiguous data leads to review or a conservative tier**, never an automatic check reduction.

### 8.6. Event Storms and Debouncing

When 15 commits hit a PR within 10 minutes, the scheduler may cancel **pending obsolete SHA scans** to reduce load if policy permits. However:

- The latest head SHA must have valid checks.
- Reports from an old SHA must not be used for the new SHA.
- Debouncing must have a **max wait**, never delaying indefinitely.
- Evidence on important security fix revisions must be retained.
- Overdue full scans must not be skipped simply due to PR event storms.

Queue optimization must preserve **security obligations** and source provenance.

## 9. Scheduling Across CI/CD Stages

### 9.1. PR, Main, Staging, and Release Have Distinct Obligations

| Stage | Goal | Trigger | Conclusion Boundaries |
| --- | --- | --- | --- |
| Local/pre-commit | Early developer feedback | Developer action | Not authoritative for release |
| PR | New-risk feedback and required checks | Relevant changes + overrides | Correct SHA, usually subset |
| Merge/main | Broad SAST coverage | Merge or main policy | Correct main revision |
| Nightly/weekly | Deep SAST/new rules/debt | Tier due date | Must prove full scope |
| Staging deploy | Runtime API/auth/headers | Approved deployment | Correct image digest and ROE |
| Release candidate | Evidence aggregation | Pre-release per policy | Do not use stale or partial scans |
| Production monitoring | Drift/advisory signals | Monitoring triggers | No default active DAST |

Do not let a single `Security PASS` check represent all assessments if some were not scheduled or ran only partially.

### 9.2. PR Pseudopolicy

~~~yaml
# POLICY PSEUDOCONFIG, not GitHub/GitLab/Jenkins syntax.
pull_request:
  triggers: ["opened", "synchronize", "reopened"]
  mandatory:
    - scanner: "semgrep"
      mode: "approved-fast-ruleset"
      scope: "relevant changed source"
      quality:
        - "scanner completed"
        - "rules successfully loaded"
        - "planned files actually evaluated"
        - "results match latest SHA"
  conditional:
    - if: "auth_or_payment_change"
      add: ["authorization-regression", "approved-codeql-analysis"]
    - if: "public_api_route_changed"
      add: ["api-contract-tests", "authorized-staging-DAST-followup"]
  decision:
    quality_failure: "BLOCK_OR_REVIEWED_WAIVER"
    confirmed_blocking_issue: "BLOCK"
    urgent_untriaged: "REVIEW_REQUIRED"
~~~

Real implementation requires translating to CI host syntax, scoped security tokens, and supported Semgrep/CodeQL modes/versions. Workflows from untrusted PRs must not be able to alter policies/rulesets to skip checks.

### 9.3. A Full Scan Is Not Just a Job Named "Nightly"

A `FULL_SAST` obligation requires:

1. Having a due date based on tier and runner capacity.
2. Running on the exact source SHA/branch with pinned rules/queries revision.
3. Extracting/evaluating the expected modules/languages/files.
4. Producing valid reports/diagnostics without ignoring query errors.
5. Storing raw candidate findings and triaging them.
6. Updating `last_valid_at` **only when the assessment is valid**.
7. Recording the reason if only the latest SHA was processed rather than every obsolete queued commit.

An empty CodeQL result caused by a skipped Java module does not refresh full-scan freshness.

### 9.4. Never Fall Back to Production When Staging Is Not Ready

~~~text
Required DAST target: staging-R12
Target ready: no
State: DAST_TARGET_NOT_READY
Action: bounded retry, owner escalation, preserve due obligation
Forbidden: redirect scanner to production.
~~~

High criticality does not expand ROE. If read-only production verification is genuinely needed, it requires **separate approval, scope, and request/safety controls**.

### 9.5. Release Gate Inspects All Obligations

~~~mermaid
flowchart TD
    A["Release candidate"] --> B["Required assessments by tier"]
    B --> C{"Source/build/deploy mapping valid?"}
    C -->|No| D["BLOCK_PROVENANCE"]
    C -->|Yes| E{"Valid assessments current?"}
    E -->|No| F["BLOCK_QUALITY / reviewed waiver"]
    E -->|Yes| G{"Confirmed findings exceed policy?"}
    G -->|Yes| H["BLOCK_SECURITY / valid risk acceptance"]
    G -->|No| I{"Urgent unreviewed signals?"}
    I -->|Yes| J["REVIEW_REQUIRED"]
    I -->|No| K["ALLOW_IN_EVALUATED_SCOPE"]
    D --> L["Audit all reasons and owners"]
    F --> L
    H --> L
    J --> L
    K --> L
~~~

A system can simultaneously lack coverage and have a confirmed SQL injection. **Never erase a vulnerability just because another scanner failed.**

### 9.6. Exit Code Alone Is Not a Security Verdict

~~~text
CLI/process result
 -> database, ruleset and scope quality
 -> report provenance and integrity
 -> raw findings
 -> TP/FP/unknown triage
 -> release policy
~~~

Do not use `|| true` or `continue-on-error` to mask failures. If a collector must run after a scanner fails to preserve evidence, a **required validation step** is still needed to distinguish crashes from alerts.

## 10. Quotas, Capacity, and Schedule Fairness

### 10.1. Cost Includes Both Resources and People

- CI CPU/RAM/disk, image pulls, dependency caches.
- CodeQL Java build/extraction and query compute.
- Semgrep/CodeQL artifacts, query pack network transfer.
- ZAP staging requests, browser instances, target load.
- API upload quotas, storage/retention.
- Triage hours to verify TP/FP and remediation.

A "daily deep SAST" schedule is pointless if the queue is perpetually overdue or nobody triages the findings.

### 10.2. Estimating Weekly Runner-Minutes

Hypothetical figures:

| Workload | Runs/Week | Runner-Min/Run | Runner-Min/Week |
| --- | ---: | ---: | ---: |
| Semgrep expanded | 12 | 8 | 96 |
| CodeQL full | 6 | 35 | 210 |
| ZAP baseline staging | 8 | 15 | 120 |
| Authenticated targeted DAST | 4 | 40 | 160 |
| **Total** | | | **586** |

This excludes PR bursts, startup, retries, queueing, or manual analyst time. **ZAP runner-minutes do not reflect total HTTP load**: a separate request budget is needed.

### 10.3. Utilization Is an Approximate Indicator

\[
\text{Utilization} =
\frac{\text{Demand per period}}{\text{Effective capacity per period}}.
\]

With a capacity of 800 runner-minutes/week:

\[
U=\frac{586}{800}\times100\%=73{,}25\%.
\]

That is a **hypothetical average**. CodeQL RAM spikes, queue bursts, or staging maintenance can still cause delays even when U = 73.25%. Reserve capacity for incidents, retries, and downtime.

### 10.4. Fairness and Avoiding Starvation

~~~text
P0: incident, critical auth change, overdue release requirement
P1: high-risk full scan, near-due assessment
P2: medium scheduled scans
P3: low-tier periodic baseline
~~~

If only P0 items are ever processed, P3 may never run. **Due-date escalation, priority aging, per-service concurrency, capacity reservation**, and a minimum scan cadence for every tier are needed. High priority does not allow DAST to exceed ROE.

### 10.5. DAST Quotas Separated from the Compute Pool

~~~yaml
# Example ROE budget, not a native ZAP config.
scan_window:
  target: "isolated staging"
  max_requests: 600
  concurrency_limit: 1
  max_duration_minutes: 20
  allowed_paths: ["/help", "/app/orders", "/api/v1/orders/**"]
  forbidden_paths: ["/logout", "/api/v1/payments", "/admin/destructive"]
  stop_on: ["repeated_429", "unexpected_5xx", "out_of_scope", "unplanned_mutation"]
  cleanup_owner: "qa-staging"
~~~

All numbers are hypothetical. Do not increase the request budget simply because a service is P0; the staging owner and ROE must agree.

### 10.6. Staggering to Avoid "Monday Scan Storms"

- Jitter/stagger deep scans within their due SLA window.
- Per-asset locks and idempotent job IDs.
- Limit parallel memory-intensive CodeQL builds.
- Do not run multiple browser DAST jobs mutating the same fixture set concurrently.
- Respect staging maintenance windows.
- Keep the due-date monitor independent of the scheduler.

Jitter must not push P0 past its SLA; every obligation has an explicit deadline.

### 10.7. What Should Be Retried When a Scan Fails?

| Failure | Action |
| --- | --- |
| Query pack/registry timeout | Bounded retry on the same revision |
| Invalid ruleset syntax | Fix config, do not retry indefinitely |
| CodeQL missing Java module | Fix build/extraction then re-run |
| ZAP receives 429 | Stop/defer per ROE, reduce load |
| Browser driver missing | Fix image/add-on/runner |
| SARIF upload timeout | Retry ingestion of the valid report |
| Finding fixed | Test fix artifact, do not confuse with transport retry |
| Report belongs to old SHA | Reject, schedule proper assessment |

**Job retries do not automatically refresh `last_valid_scan`.** Record attempt IDs, root causes, and recovery evidence.

## 11. Incremental Scans Do Not Replace Full Coverage

### 11.1. Benefits and Limits of Diff-Only Scans

Fast Semgrep on changed files speeds up PR feedback, but a vulnerability whose flow crosses an **unchanged** shared library may be missed if the scanner lacks sufficient context. With CodeQL, coverage depends on the **code database, query pack, and tool mode**, not simply on `git diff`.

Therefore, **state the exact scope** rather than applying a generic "incremental" label across all SAST engines/versions. A cache hit likewise does not prove a database reflects the new source revision.

### 11.2. The Fast PR + Periodic Full Model

~~~text
PR:
  fast SAST + critical rules + change-sensitive tests
Main:
  expanded analysis as approved policy requires
Weekly/monthly:
  complete intended scope + deep query suites
Ruleset upgrade:
  rule fixtures + rebaseline impacted findings
Confirmed security fix:
  immediate regression/retest on fix artifact
~~~

Each report carries a scope tag. If a periodic full scan fails, PR fast scans do not add up to full coverage.

### 11.3. Safe Caching

- Include tool version/query pack revision and source SHA in the cache key.
- Invalidate when JDK/build/CI config or affected sources change.
- Use per-run immutable artifact IDs; avoid reading a mismatched `latest-successful.sarif`.
- Do not reuse a CodeQL database from another commit unless a valid supported mechanism exists.
- Do not share privileged caches/secrets with untrusted PRs.
- Run tests when changing config/ruleset/engine.

**Caching only optimizes execution; validity still must be proven for each required assessment.**

### 11.4. Preventing Full Scans from Being Deferred Indefinitely

~~~text
Semgrep PR checks: pass on 50 recent PRs
Last valid full CodeQL analysis: 60 days ago
Approved full cadence: 7 days
Verdict: OVERDUE_FULL_ASSESSMENT
~~~

Increase priority, allocate reserved capacity, or apply an approved time-bound exception. Never claim full SAST is complete just because PR checks are green.

### 11.5. Comparing Alerts Requires "Equivalent Conditions"

| Changed Factor | Consequence |
| --- | --- |
| Semgrep rules/engine | Match count and FPs may change |
| CodeQL query packs/models | Data-flow sensitivity/precision changes |
| Source include/exclude | Actually evaluated modules/files change |
| ZAP context/auth/roles | Runtime coverage changes |
| Staging deployment | Behavior/headers differ |
| CLI/parser version | Extraction/results may differ |
| Normalizer/fingerprints | Case matching/dedup changes |

Dropping from 20 findings to 5 does not mean 15 vulnerabilities were fixed. Distinguish **RULE_DRIFT, COVERAGE_CHANGE, SOURCE_FIX, NEWLY_DETECTED**.

### 11.6. Mark FIXED_VERIFIED Only After Appropriate Testing

1. Exact fix commit and verified source/build/deployment provenance.
2. Relevant rule/query/testcase remains enabled and comparable.
3. Modules, roles, and routes/HTTP handlers were properly evaluated.
4. Positive vulnerable fixture is still detected if using rule controls.
5. Fixed case has a negative regression test on the new artifact.
6. Evidence/reviewer and remaining risk are recorded.

Do not auto-close cases because SARIF `results: []` or ZAP no longer sees a route after the scanner/baseline changed.

## 12. DAST Requires Safe Scheduling by Environment and ROE

### 12.1. Active DAST Should Not Be the Default Trigger

Active scans can send payloads, alter session/state, trigger emails, generate heavy request traffic, or invoke actions on test data. A frequent yet over-broad schedule can **cause operational and security incidents**.

Before selecting active DAST, ensure **approved staging, explicit ROE, allowlist, role/test fixtures, budget, stop conditions, and cleanup/rollback**. Do not enable active scans on production simply because an asset is tier P0.

### 12.2. Three DAST Layers and Their Requirements

| Layer | Situation | Conditions |
| --- | --- | --- |
| **Passive/baseline** | After approved deploy | Scope; spider can still cause side effects |
| **Authenticated targeted** | Auth/API changes, critical routes, periodic control | User/tenant fixtures, handlers, and session validity |
| **Active security scan** | Approved deep-test window | Separate ROE, controlled mutations, stop/rollback |

**Baseline is not read-only by default**: even a spider/crawler can follow destructive GETs or submit forms depending on the application/engine.

### 12.3. Role and Route Inventory

~~~text
Public:      GET /help
Customer-A:  GET /api/v1/orders
Customer-B:  GET /api/v1/orders
Support:     GET /api/v1/tickets
Admin:       GET /admin/audit (only if explicitly permitted)
~~~

The coverage matrix must include method, route/operation, principal, target revision, expected fixture, response, and **application handler reached**. A `403 WAF` does not prove app AuthZ. A `302 /login` does not count as authenticated coverage.

### 12.4. DAST by Deployment/Route Change

~~~text
Deployment R8:
  baseline/passive completed on approved staging

Deployment R9:
  new customer API route
  -> authorized staging discovery + authenticated tests required

Deployment R10:
  CSS-only change (verified)
  -> baseline as scheduled
  -> deep authenticated rerun only if required by risk/due policy
~~~

If the classifier cannot prove "CSS-only," require review or conservative minimum tests. Do not rely on PR titles to shrink scope.

### 12.5. Test Account/Fixture Hygiene

Every scheduled authenticated scan should have:

- Separate accounts for A/B/roles/tenants; isolated sessions.
- Secret manager references, no hard-coded credentials.
- Owned test objects with data reset/cleanup.
- Proper auth/CSRF/session renewal flows.
- Positive allowed tests and negative denied tests per business policy.
- Staging owner, operation window, and stop conditions.
- No customer data or production sessions.

Only run IDOR/BOLA negative cases on **synthetic objects authorized by the owner**.

### 12.6. When a ZAP Job Fails Its Preconditions

| Condition | Classification |
| --- | --- |
| Missing browser driver | `BROWSER_SETUP_FAILED` |
| Staging not deployed | `TARGET_NOT_READY` |
| Session expired | `AUTH_COVERAGE_PARTIAL` |
| WAF challenge | `APPLICATION_NOT_REACHED` |
| Elevated 429/5xx | `SAFE_STOP_PARTIAL` |
| Out-of-scope action | `ROE_VIOLATION_STOP` |
| Missing/corrupt report | `REPORT_INVALID_OR_MISSING` |

These are **internal labels**, not mandatory ZAP exit codes. Do not retry to bypass rate limits or redirect targets to production. Runs lacking evidence cannot satisfy a due obligation.

## 13. What Evidence Must a "Valid" Scan Period Have?

### 13.1. Separating Scheduling, Execution, Coverage, and Verdict

A scan obligation can move through these states:

~~~text
PLANNED
  → QUEUED
  → STARTED
  → COMPLETED / FAILED / CANCELLED
  → VALIDATED_COMPLETE / VALIDATED_PARTIAL / INVALID
  → TRIAGED / REVIEW_PENDING
  → CLOSED_FOR_PERIOD / CATCH_UP_REQUIRED
~~~

**`COMPLETED` only indicates the process finished**, not that the intended scope was fully scanned. `VALIDATED_COMPLETE` requires checking expected files/modules/routes/roles and report provenance.

### 13.2. Quality Contract per Scanner

| Scanner | Required Quality Criteria by Scan Type | If Missing |
| --- | --- | --- |
| Semgrep | CLI, ruleset, file scope, diagnostics, valid report, commit | `RULES_OR_SCOPE_INVALID` |
| CodeQL | Database create/extraction, query pack, analyzed languages/modules, valid SARIF, commit | `EXTRACTION_OR_ANALYSIS_PARTIAL` |
| ZAP | Staging target revision, ROE, scope, auth baseline, route/role coverage, passive completion, report | `DAST_ASSESSMENT_PARTIAL` |
| Security policy tests | Fixture, identity/expected denial, build revision, test result | `CONTROL_NOT_VERIFIED` |

If a Semgrep report contains a real finding while querying another file failed: **preserve the finding for review**, while marking overall quality partial. Never discard findings because a scan failed midway.

### 13.3. A Normalized Assessment Record

~~~yaml
# Internal schema, not direct scanner output.
assessment:
  id: "ASSESS-2026-041"
  asset_id: "svc-payments"
  schedule_id: "P0-CODEQL-FULL"
  trigger: "periodic_due"
  scope: "required-java-modules"
  source_revision: "abc1234"
  tool: "codeql"
  tool_version: "pinned-version"
  rule_or_query_revision: "Q12"
  execution:
    state: "COMPLETED"
    start: "example-start"
    finish: "example-finish"
  coverage:
    planned_modules: ["api", "domain", "payments"]
    extracted_modules: ["api", "domain", "payments"]
    state: "COMPLETE"
  report:
    format: "SARIF"
    integrity: "VALID"
    artifact_ref: "restricted/run041/codeql.sarif"
    upload: "COMPLETED"
  findings:
    raw: 3
    triage: "IN_PROGRESS"
  due_satisfaction: "YES_FOR_PLANNED_SCOPE"
  gate: "REVIEW_REQUIRED"
~~~

This is a **conceptual record**. In a real system, commits, execution statuses, query suites, tool capabilities, and coverage proof must come from trusted sources, not hard-coded from a "green job."

### 13.4. Coverage Has Multiple Units

| Dimension | Denominator | Valid Numerator |
| --- | --- | --- |
| Source files/modules | Planned in-scope files/modules | Files/modules actually evaluated by analyzer |
| Query/rule coverage | Required rule/query list | Rules/queries successfully loaded/run |
| Runtime routes | Planned method/route cases | Requests reaching handlers on the right deployment |
| Roles/tenants | Planned role/object cases | Correct principals and assertions actually verified |
| Schedule obligations | Required assessments due | Valid assessments completed on time |

Do not sum **500 files + 20 routes + 5 roles** into a bogus `525 endpoints` denominator. Report dimensions and critical gaps separately.

### 13.5. Computing Coverage for the Right Scope

Suppose 8 source modules are planned and CodeQL extracts 7:

\[
\text{Extracted module coverage} = \frac{7}{8}\times100\%=87{,}5\%.
\]

That does not prove "87.5% of vulnerabilities were found." The single missing module might hold **all payment handlers**. Therefore, matrices/ratios must accompany **weighted critical gaps**, not just a flattering percentage.

### 13.6. Updating `last_valid_at` Requires Same-Scope Verification

A `CODEQL_TARGETED_SQL` run only covers approved Java SQL files. If the due item is `CODEQL_FULL_JAVA`, do not allow:

~~~text
Targeted scan valid -> full scan due satisfied
~~~

Only when policy permits **equivalent full coverage** and evidence proves it can the due obligation be satisfied. Otherwise, record targeted completed while full remains due.

### 13.7. Report UI Upload Errors and Analysis Errors Must Be Separated

Semgrep/CodeQL may scan validly and save JSON/SARIF while PR/code-scanning upload fails. In that case:

- Preserve **local valid findings** and quality evidence.
- Record **feedback/ingestion incomplete**.
- Retry upload using valid permissions/mechanisms, not stale artifacts.
- Gate per policy: may need to block if PR feedback is mandatory.

A dashboard showing "0 visible alerts" **does not prove** 0 actual findings when ingestion failed.

## 14. Tying Schedules to Detection, Triage, and Remediation

### 14.1. "Scanning More" Does Not Guarantee "Fixing Faster"

If a scanner produces 500 duplicates per day with nobody verifying them, increasing cadence only balloons the backlog. Operational optimization must coordinate:

1. Stable finding identity and deduplication.
2. TP/FP/unknown triage.
3. Owner mapping/SLAs.
4. Remediation/exception workflows.
5. **Re-scanning the exact fix artifact**.
6. Feedback loops to tune queries/rulesets when FP rates are excessive.

Scanner runtime is only one piece; **time to verified remediation** reflects closing the fix loop.

### 14.2. Triage Statuses Should Separate Technical Verdict and Risk Disposition

| Technical Verdict | Disposition | Next Schedule |
| --- | --- | --- |
| `CONFIRMED` | `OPEN` | Prioritized remediation, regression when fixed |
| `CONFIRMED` | `ACCEPTED_RISK` | Review exception expiry and controls |
| `FALSE_POSITIVE` | `CLOSED_FP` | Rule tuning/negative fixture, verify when model changes |
| `NEEDS_INVESTIGATION` | `TRIAGE_PENDING` | Prioritize review by risk |
| `CONFIRMED` | `FIX_PENDING_VERIFY` | Targeted retest immediately |
| `CONFIRMED` | `FIXED_VERIFIED` | Regular scans continue |

Never mark FP due to a tight deadline or suppress a confirmed finding to make CI green. Accepted risk is still a **real flaw**, not "fixed."

### 14.3. A Finding Can Trigger Another Scan

For example, CodeQL flags tainted input reaching a SQL sink:

- Source review verifies the code flow.
- Regression test verifies the prepared statement fix.
- If needed, staging DAST/API test under ROE.
- After the fix commit, targeted CodeQL/Semgrep rerun.
- Scheduled full scan remains per tier.

Conversely, a ZAP passive header warning might lead to a **config/IaC review** or runtime recheck rather than running an unrelated full CodeQL scan.

### 14.4. Deduplicating Multi-Tool Results

~~~yaml
# Canonical case registry example, not a scanner report.
canonical_case:
  id: "SEC-PAY-SQL-042"
  component: "payments-service"
  root_cause: "unsafe SQL construction"
  technical_verdict: "CONFIRMED"
  observations:
    - "SEMGREP-RUN041-RESULT03"
    - "CODEQL-RUN042-RESULT01"
  owner: "payments-team"
  remediation:
    fix_commit: "fix-commit-placeholder"
    verification: "PENDING"
~~~

Two scanners reporting the same root cause **are not automatically two vulnerabilities**. Yet two distinct SQL sinks in the same file **must not be merged** solely because their titles look alike. Use source/sink/call path and reviewer evidence.

### 14.5. A Disappearing Finding Does Not Auto-Close the Issue

Possible reasons:

- Code was actually fixed.
- Scope/rule pack narrowed.
- CodeQL extraction missed a module.
- ZAP session lost auth.
- Query engine timed out.
- Report upload failed.
- Source/deployment mismatch.

Close as `FIXED_VERIFIED` only after **valid retest + ground truth regression**, recording scan/rule/commit/role evidence.

### 14.6. Scan SLA and Remediation SLA Must Be Separate

Illustrative internal policy:

~~~text
P0 critical auth PR: required SAST must complete before merge
P0 full SAST due: every 7 days (illustrative)
Confirmed critical bug: fix/mitigate per incident security SLA
False positive review: rule owner within triage SLA
Scanner outage: platform owner within assessment restoration SLA
~~~

Never use "the scanner ran within 7 days" to claim a confirmed vulnerability was addressed. Both a **scan schedule SLO** and a **security remediation SLO** are required.

## 15. Governing Exceptions and Policy Changes

### 15.1. Two Distinct Exception Types

**Accepted risk**: a vulnerability is confirmed, but the risk owner accepts it within bounded scope with controls/expiry.

**Assessment waiver**: a mandatory check could not complete, so release proceeds with **unobserved risk** only when policy permits and with an approver/expiry.

A scanner outage waiver **does not automatically accept** an already known confirmed SQL injection. Likewise, an accepted risk **does not fix** a CodeQL full scan missing a module.

### 15.2. A Scan Waiver Record

~~~yaml
# Internal governance template.
waiver:
  id: "WAIVER-SAST-2026-041"
  asset_id: "svc-payments"
  obligation: "CODEQL_FULL_JAVA"
  gap: "payments module extraction failed on required run"
  impact: "not assessed by planned query suite"
  approver: "authorized-security-risk-owner"
  owner: "build-platform"
  mitigations:
    - "approved targeted review of impacted code"
    - "restricted deployment conditions"
  expires_at: "example-future-expiry"
  recovery_action: "fix extraction and rerun full analysis"
  release_reference: "release-candidate-placeholder"
~~~

Fields are not native CodeQL. Approval must sit **outside the permissions of jobs generating reports**; CI must not self-generate waivers to bypass gates.

### 15.3. Do Not Change Criticality Just to Save Compute

A team may propose lowering P0→P3 because full CodeQL is slow. Proper evaluation:

1. Verify whether business impact/exposure actually changed.
2. Check exploit history/controls/sensitive data.
3. Optimize build/cache/query architecture before altering risk tiers.
4. If proposing a tier change, require approver sign-off and audit.
5. Maintain existing scan obligations until the new policy is approved.

Criticality is a **risk property**, not a CI load-shedding dial.

### 15.4. Ruleset/Scheduler Policies Must Be Reviewed

A PR might attempt to:

- Disable Semgrep/CodeQL jobs.
- Delete query packs or add `ignore` for all files.
- Change cron from daily to yearly.
- Point the ZAP staging target at a host without APIs.
- Make the collector parse errors into empty results.
- Advance `last_valid_at` when a job fails.
- Downgrade asset tier to low.

Require **CODEOWNERS/branch protection/required checks or equivalent trust controls**, versioned policies, approval/audit, and failure-path tests.

### 15.5. When the Environment Lacks a Feature

For instance, GitLab/Jenkins only archives CodeQL SARIF as an artifact without a native code-scanning UI. Do not mark `NOT_SUPPORTED` as scanner failed if valid local analysis still ran; record:

~~~text
Analysis: VALID
SARIF export: VALID
Native PR ingestion: NOT_AVAILABLE_IN_TESTED_ENVIRONMENT
Fallback: restricted artifact + approved tracker/check summary
Decision: according to feedback delivery requirement
~~~

Conversely, if policy mandates inline PR feedback, an **integration gap** remains and needs a remediation plan; do not claim full integration.

### 15.6. Exception Expiry Is a Scheduling Trigger

A waiver with an expiry but no reminder/owner easily becomes a permanent testing exemption. The scheduler should enforce:

~~~text
On waiver expiry approaching:
  schedule recovery check and notify owner

On waiver expired:
  mark exception invalid
  evaluate release gate per approved policy

Never:
  silently extend waiver or mark scan PASS.
~~~

**When an exception expires, the original obligation still stands.** A completed workaround does not satisfy a full-scan obligation.

## 16. Provenance, Timestamps, and Scheduler Correctness

### 16.1. Three Timestamps Commonly Confused

| Timestamp | Meaning |
| --- | --- |
| Scheduled at | Planner created the due item |
| Started/finished at | Process execution |
| Validated at | Evidence verified as usable |

A scan completed at 01:00 whose validation detects a wrong commit at 01:05 **does not become last valid**. Report age/freshness should use the **valid assessment timestamp** per policy, bound to source/artifact identity.

### 16.2. Scan Artifacts Are Identity-Bearing Objects

~~~text
assessmentId = immutable run identity
toolVersion = pinned observed version
ruleRevision = reviewed pack/suite
sourceRevision = SHA or equivalent
buildDigest = immutable artifact identifier
deploymentDigest = observed runtime target
plannedScope = exact modules/routes/roles
actualCoverage = verified performed scope
qualityVerdict = COMPLETE / PARTIAL / INVALID
~~~

Never store only `last_scan: yesterday`. If new source deployed earlier today, yesterday's DAST run is already stale despite having run "recently."

### 16.3. Timestamps/Clocks and Time Zones

- Store machine timestamps in UTC (ISO 8601) where appropriate.
- Display local time for team/maintenance windows.
- Never compare ambiguous date strings like `12/07/26`.
- For weekly crons, account for DST where applicable.
- `last_valid_at` must never advance if the run fails.
- Due calculations must handle clock skew/idempotency.

A maintenance window may use local time, but audit timestamps need explicit timezone info to prevent duplicate or missed runs.

### 16.4. Scheduler Idempotency and Concurrency Control

If a PR webhook and cron request the same scan concurrently:

~~~text
Obligation: svc-payments / SEMGREP_FULL / source abc1234 / ruleset R7
Request A: merge event
Request B: scheduled timer

Expected:
  1 authoritative assessment or controlled reused valid result
  2 trigger records linked to that obligation
  no duplicate tickets or false due advancement
~~~

Jobs differing in version/ruleset/source **must not be conflated** merely because they share a service. Use scan-contract idempotency keys, locks/leases, and audits.

### 16.5. Do Not Mechanically Prioritize Scheduled Jobs Over Security Incidents

If a P3 job is nearly due and a P0 auth incident arises:

- Execute triage/incident response immediately with approved resources.
- Preempt/suspend queued unstarted jobs if needed, without marking them completed.
- Preserve the P3 due item and reschedule with aging.
- Retain run IDs/cancellation reasons for audit.
- Never open production active ZAP just because an incident is severe.

Flexible prioritization must go hand in hand with **accurate obligation state and target safety**.

### 16.6. Source vs Runtime Mismatches Must Not Be Hidden

~~~text
CodeQL: scanned source abc1234
Semgrep: scanned source abc1234
ZAP: ran on staging image from def5678
Candidate release: image from abc1234

Conclusion:
  source SAST evidence can be assessed for abc1234,
  runtime DAST evidence does not prove release abc1234.
~~~

Deploy the matching artifact and run authorized DAST if required by policy, or record **PROVENANCE_GAP** with an authorized exception.

## 17. KPIs and SLOs: Measure Schedule Quality, Not Just Scan Counts

### 17.1. Misleading Counts

"500 scans/month" can be meaningless when:

- 200 runs are retries of the same failing job.
- 100 runs only scanned the login page.
- 50 runs had CodeQL databases missing modules.
- 100 runs were Semgrep fast subsets labeled as full SAST.
- The remaining 50 runs produced malformed reports.

A good dashboard separates **scheduled obligations, execution attempts, valid assessments, and coverage**.

### 17.2. Recommended KPIs

| KPI | Definition | Purpose |
| --- | --- | --- |
| **On-time valid assessment rate** | Obligations with timely valid assessment / due obligations | Schedule quality |
| **Required scan completion** | Completed runs / scheduled runs | Execution reliability |
| **Valid coverage rate** | Planned scope validly evaluated / planned scope | Coverage gaps |
| **Overdue obligation count/age** | Count/duration overdue by priority | Backlog and residual risk |
| **Time to first PR signal** | Event to valid initial feedback | Developer speed |
| **P95 full SAST duration** | 95th percentile of qualifying runs | Budget/capacity |
| **DAST request budget compliance** | Runs within ROE / DAST runs | Safety |
| **Authentication-valid DAST ratio** | Runs with correct principal baseline / required auth runs | Coverage quality |
| **Tool failure rate** | Scanner/config errors / required runs | Platform reliability |
| **Ingestion delivery rate** | Valid reports ingested by host / reports to publish | PR feedback |
| **Confirmed finding triage latency** | Raw finding to technical verdict | Review throughput |
| **Time to fix verified** | Confirmed to retested fix | Remediation |
| **Waiver expiry compliance** | Waivers re-reviewed before expiry / due waivers | Governance |

Do not call a scanner success ratio "% secure application." It only measures **measurement reliability**, not system perfection.

### 17.3. Sample Calculation: Completed Scans Differ from Valid Scans

In a month there are **80 mandatory obligations** per the catalog:

- 74 runs finish technically.
- 68 runs evaluate planned source/roles properly with valid reports.
- 62 runs meet requirements **on time**.
- 6 valid runs are late.
- 6 technical completions lack coverage / have invalid reports.
- 6 obligations have not finished execution.

Then:

\[
\text{Execution completion} = \frac{74}{80}\times100\%=92{,}5\%.
\]

\[
\text{Valid coverage obligation rate}
=\frac{68}{80}\times100\%=85\%.
\]

\[
\text{On-time valid rate}
=\frac{62}{80}\times100\%=77{,}5\%.
\]

**80/80 scheduled jobs** does not equal 80 valid assessments. Metrics must count **obligations**, not multiply retry attempts to inflate percentages.

### 17.4. Stratify KPIs by Criticality

A system can hit 95% on-time overall while failing both P0 obligations. Therefore report separately:

~~~text
P0: 8/10 valid on time    -> 80%
P1: 22/25 valid on time  -> 88%
P2: 21/25 valid on time  -> 84%
P3: 11/20 valid on time  -> 55%
Overall: 62/80           -> 77.5%
~~~

These are illustrative numbers. Missed P0 scans require **prioritized escalation**, even when the overall dashboard looks green.

### 17.5. Measuring Unassessed Exposure Time

A useful metric:

\[
\text{Assessment lag}
=\text{time of valid result}-\text{relevant risk event time}.
\]

For example, an auth change merges at 09:00, and required targeted SAST + regression becomes valid at 10:30 ⇒ lag is 90 minutes. If the scanner fails at 09:20 and succeeds at 15:00, the lag is **6 hours**, not 20 minutes.

**Lag is not "vulnerability lifetime"**; it only indicates the delay before evidence is available to evaluate a relevant change.

### 17.6. Guardrails on False Positives and Confidence

Track FP rate within **reviewed samples**:

\[
\text{FP rate among reviewed}
=\frac{\text{reviewed FP}}{\text{reviewed TP}+\text{reviewed FP}}.
\]

Do not put untriaged findings in the denominator to make precision appear higher. A noisy ruleset erodes developer trust; tune with positive/negative fixtures rather than disabling entire critical detection classes.

### 17.7. Trend Reports Must Explain Scope Changes

If 10 services were full-scanned last week and 6 this week due to a runner outage, a drop in alerts does not imply lower risk. Dashboards should show:

- Planned vs valid assessment counts.
- Source/rule/query coverage differences.
- Newly detected issues due to rule updates.
- Confirmed vs pending vs FP.
- Overdue/stale evidence.
- Tool/ingestion outages.

Trends not normalized by scope can drive **wrong security decisions**.

## 18. Operational Incidents and Catch-Up: What When Schedules Slip?

### 18.1. A Tool Outage Creates an Assurance Risk

Suppose full CodeQL for 5 P0 services fails due to a registry outage. There is no evidence the source is dangerous, yet **no evidence that required SAST ran**. This is an **assessment gap**:

- File an incident for the platform owner.
- Preserve due obligations and release impact.
- Remediate dependency/credential/registry issues safely.
- Perform bounded retries on the exact source/query scope.
- Never emit a fake `0 issues` report.

### 18.2. Separating Operational Root Causes

| Cause | Group | Action |
| --- | --- | --- |
| Runner pool out of RAM | Capacity | Tune resources/concurrency |
| Query pack failed to download | Config/network | Restore source / pin revision |
| CodeQL missing classpath | Extraction quality | Fix build |
| Semgrep parse error | Tool/config | Fix ruleset/input |
| ZAP browser driver failed | Runtime setup | Fix add-on/driver |
| Staging rate limited | DAST safety | Stop/defer, review ROE |
| Code scanning upload 403 | Ingestion | Fix permissions/trust model |
| Confirmed finding | Application security | Owner remediation |
| Expired risk waiver | Governance | Review/revoke, enforce due |

Do not send every failure to the tracker labeled `Critical vulnerability`: different **owners and workflows** are required.

### 18.3. Circuit Breakers for DAST on Target Anomalies

A DAST executor can enforce stop conditions:

~~~text
if out_of_scope_target:
  STOP + incident
if repeated_429 or elevated_5xx:
  STOP + notify staging owner
if unexpected_data_mutation:
  STOP + cleanup/investigate
if auth_baseline_lost:
  STOP + mark protected coverage invalid
if max_time_or_requests_reached:
  STOP + report partial coverage
~~~

This is conceptual logic, not an executed script. **Circuit breakers are safety controls**, not failures to be "disabled so the scan can continue."

### 18.4. Overdue Due to Maintenance

Two days of staging maintenance may delay P1 DAST. Steps:

- Record approver/window and reason.
- Keep the due item pending.
- Catch up once the target is valid and authorized.
- Notify the release gate of the coverage gap.
- Require a reviewed exception if business needs to release earlier.
- Never change the approved interval from 14 to 90 days unilaterally.

### 18.5. Prioritizing Catch-Up After a Major Outage

With 100 overdue jobs, prioritize:

1. P0/critical due items and services with affected advisories.
2. Services preparing for release.
3. P1 and severely overdue items.
4. P2/P3 via aging to prevent starvation.

Also consider **feasibility**, staging windows, and per-service locks. Do not launch 100 concurrent ZAP active scans to "pay down debt."

### 18.6. Re-Scanning Does Not Always Require Every Missed Revision

If a service merged 50 commits during an outage, scanning latest main may be sensible for **current code assurance** and runner savings. However:

- Retain the historical gap/incident record.
- Previously released artifacts may need **separate impact analysis**.
- A security regression fixed and reverted might not appear on latest; audit/git history still matters.
- Policy must define when historical release versions must be evaluated.

Do not erase the history of "50 unscanned commits" merely because the latest branch scan succeeded.

### 18.7. Fail-Closed Does Not Always Mean Halting All Work

A failed required security gate may block merge/release per policy. However:

- Scheduled DAST not targeting every PR can be an asynchronous obligation.
- Tooling outages can have **formal waivers** under an accountable owner.
- Prioritized teams can still process incidents/critical fix branches via dedicated procedures.

Core principle: **never present a gap as success**. Release/waiver choices belong to the risk owner, with evidence and expiry.

## 19. 12-Step Runbook: Designing a Scan Schedule for a Service Portfolio

### Step 1 — Lock Objectives and Scope

Define:

~~~text
Included repos/services/environments:
Authorized source scanning tools:
Authorized DAST targets and ROE:
Required release controls:
Target PR latency:
CI runner and staging budgets:
Security/compliance requirements:
Owner and approval roles:
~~~

Do not add production endpoints or another unit's assets because "scanning makes them safer."

### Step 2 — Build an Asset Catalog with Owners

For each service: business owner, technical owner, sensitive data, exposure, deployed paths, source repo, runtime environments, critical dependencies.

Mark `UNKNOWN` when data is missing; confirm with owner before lowering any tier.

### Step 3 — Assign Criticality

Apply business impact, privacy, auth trust, and blast radius criteria. Record **rationale**; an internal high-PII service should not be rated low just because it isn't public.

### Step 4 — Measure Change Velocity

Pick a rolling window, e.g., 30 days. Gather merges/deploys/security-sensitive changes; filter commit noise without dropping auth/config change types. Assign V1–V4 with organization-approved thresholds.

### Step 5 — Define Overrides

Event triggers: new public API, auth policy, security fix, affected advisory, source/CI rule changes, config exposure, compliance deadlines. Override mechanisms must be auditable.

### Step 6 — Build the Priority Matrix

Assign P0–P3 from C×V and overrides. Sample counterintuitive services to verify the policy is not overly "commit-count-centric."

### Step 7 — Select Scanners and Depth

For each tier, specify fast Semgrep PR, full CodeQL, ZAP baseline, authenticated DAST, ROE-gated active DAST, and non-scanner tests such as BOLA regressions.

### Step 8 — Set Intervals and Due Items

Establish min cadence, event-triggered SLA, last valid, next due, and catch-up rules. Never reset due dates when a scanner starts and fails.

### Step 9 — Calculate Capacity and Safety

Estimate runner-minutes, analyst hours, staging windows, concurrency, and ZAP request budgets. Account for bursts and reserve capacity for critical incidents.

### Step 10 — Implement as Reviewed Policy-as-Code

Wire CI triggers, artifact provenance, context/ROE allowlists, required gates, and record schemas. Ruleset/scheduler edits require protected review.

### Step 11 — Inject Failure Paths

Simulate: missing scanner, partial CodeQL extraction, lost ZAP auth, invalid report, wrong SHA, failed API upload, runner outage, expired waiver. Expected: **no false PASS, due dates not reset**.

### Step 12 — Operate and Tune Periodically

Track P0/P1 overdue items, valid coverage, PR latency, FP triage, and DAST safety. After incidents, rule updates, or service onboarding, review risk tiers/thresholds and capacity. Never auto-downgrade tiers when budgets are exceeded.

## 20. Pseudocode Examples for an Accountable Scheduler

### 20.1. Generating Obligations from Policy

~~~python
# Educational pseudocode, not for production execution.
# schedule_policy, event_store, owner approval and evidence APIs are unimplemented.
def desired_assessments(asset, events, policy):
    tier = policy.base_tier(asset["criticality"], asset["velocity"])
    tier = policy.apply_verified_risk_overrides(asset, events, tier)

    items = policy.periodic_obligations(asset, tier)
    for event in events:
        if policy.is_relevant_and_trusted(event, asset):
            items += policy.event_obligations(asset, event, tier)
    return policy.deduplicate_obligations(items)
~~~

Key point: **events must be trustworthy**; a PR author self-declaring low risk must not alter automated decisions without review.

### 20.2. Selecting Due Obligations

~~~python
def choose_due_items(obligations, now, policy):
    due = []
    for item in obligations:
        if item["state"] == "VALID_COMPLETE":
            continue
        if item["due_at"] <= now or item.get("urgent_trigger"):
            due.append(item)

    return sorted(
        due,
        key=lambda x: (
            policy.urgency_rank(x["priority"]),
            x["due_at"],
            x["asset_id"]
        )
    )
~~~

This is a **simplified sort**, omitting starvation prevention, budgets, approvals, locks, recurring windows, and fair scheduling. A real implementation needs scheduling constraints and **priority aging**.

### 20.3. Blocking Freshness Updates When Evidence Is Missing

~~~python
def is_valid_for_due_obligation(run, obligation):
    return all([
        run.get("execution") == "COMPLETED",
        run.get("report_integrity") == "VALID",
        run.get("provenance") == "MATCHED",
        run.get("coverage") == "COMPLETE_FOR_REQUIRED_SCOPE",
        run.get("assessment_type") == obligation["type"],
        run.get("ruleset_or_query_revision") == obligation["revision"],
        run.get("scope_id") == obligation["scope_id"],
    ])

def update_obligation_if_valid(run, obligation):
    if is_valid_for_due_obligation(run, obligation):
        obligation["last_valid_at"] = run["validated_at"]
        obligation["state"] = "VALID_COMPLETE"
    else:
        obligation["state"] = "INCOMPLETE_NEEDS_ACTION"
    return obligation
~~~

This is a **logic pattern**, not a complete algorithm. For ZAP, the predicate must add auth/context/ROE/handler/target revision checks; for CodeQL, database extraction; for Semgrep, rule/file scope. Actual policies may accept equivalent versions/scopes, but must **prove equivalence**.

### 20.4. Handling Multiple Concurrent Failures

~~~yaml
# One assessment may have multiple independent reasons.
result:
  asset: "svc-payments"
  execution: "COMPLETED"
  report_integrity: "VALID"
  provenance: "MATCHED"
  coverage: "PARTIAL"
  confirmed_findings:
    - "SEC-PAY-SQL-042"
  quality_reasons:
    - "PAYMENTS_MODULE_NOT_EXTRACTED"
  security_reasons:
    - "CONFIRMED_SQL_INJECTION_OPEN"
  gate: "BLOCK_SECURITY_AND_QUALITY"
  update_last_valid_full: false
~~~

**Never return early and drop a confirmed finding** because another scanner lacked coverage. Separate reason categories serve two owners: application remediation and the CI/scanner platform.

### 20.5. When Policy Changes

Changing `cadence_days: 7` to `30` must:

1. Be reviewed by the risk owner.
2. Have a rationale and effective date.
3. Preserve old schedule audit logs and missed due items.
4. Recompute due dates per approved policy migration.
5. Never erase hidden backlogs/waivers.

Merely editing a cron string without accounting for overdue obligations can cause the system to **falsely report compliance**.

## 21. Case Study: Optimizing Schedules for Six Services

### 21.1. Hypothetical Context

An organization operates six services; CI supports Semgrep and CodeQL, while ZAP may only run in **approved staging**:

1. `checkout-api`: public payment service in Java/Spring.
2. `identity-gateway`: shared auth/token validation.
3. `customer-profile`: API holding PII.
4. `marketing-web`: public frontend changing continuously.
5. `internal-analytics`: aggregated data dashboard.
6. `docs-archive`: rarely changing internal documentation.

There are **800 runner-minutes/week** for periodic security jobs, excluding PR checks. Staging has dedicated request limits, test accounts, and maintenance windows. The goal is **meeting critical assessments on time and reducing PR latency without dropping coverage**.

### 21.2. Criticality, Velocity, and Tiers

| Service | C | V | Exposure/Data | Tier | Rationale |
| --- | ---: | ---: | --- | --- | --- |
| Checkout | 4 | 4 | Public, financial | **P0** | High impact, rapid changes |
| Identity gateway | 4 | 1 | Shared auth, rare deploys | **P1** | Trust core; needs override on auth changes |
| Customer profile | 3 | 3 | PII API | **P1** | Sensitive, frequent changes |
| Marketing web | 2 | 4 | Public UI | **P1** | Continuous JS/input changes |
| Internal analytics | 2 | 2 | Internal, aggregated data | **P2** | Moderate impact/churn |
| Docs archive | 1 | 1 | Stable internal | **P3** | Low impact/churn |

Results follow the **baseline matrix** in Section 5. `identity-gateway` gets an immediate **P0 override** whenever an authentication/session change occurs. Low velocity does not mean auth changes can wait two weeks.

### 21.3. Initial Schedule per Service

| Service | PR/Source | Full SAST | Staging DAST |
| --- | --- | --- | --- |
| Checkout | Fast Semgrep relevant PR; deep tests for payment/auth | E.g. 7 days | Baseline after approved deploy; targeted authenticated tests |
| Identity | SAST+auth regression on every relevant change | E.g. 14 days | Auth flow tests after relevant changes |
| Customer profile | Semgrep PR + tenant tests | E.g. 14 days | Authenticated role/tenant cases |
| Marketing | Fast JS/TS rules | E.g. 14 days | Browser/passive on relevant deploys |
| Internal analytics | Lightweight PR checks | E.g. 30 days | Targeted staging per policy |
| Docs archive | Change-triggered checks | E.g. 90 days | Approved hosting/runtime baseline when needed |

**All intervals are illustrative** and must be checked against the organization's industry standards/contracts/regulations. Never auto-enable ZAP active scans on production.

### 21.4. PR Latency and Full Scans Differ

Hypothetical figures:

~~~text
Checkout fast Semgrep PR: p95 ≈ 2 minutes
Checkout CodeQL full: 38 minutes
ZAP approved staging baseline: 12 minutes
~~~

Do not drop CodeQL simply because it takes longer than fast PR scans; balance **build caching, scheduled capacity, risk-based query selection, and full cadence**. Fast PR signals do not replace deep dataflow scans in critical modules.

### 21.5. A Small Auth Change Triggers an Override

On Tuesday, `identity-gateway` modifies its session validator:

~~~text
Baseline: C4 V1 -> P1
Event: AUTHN_OR_SESSION
Override: P0 targeted assessment now
Required:
  SAST on correct source SHA
  approved CodeQL queries where applicable
  session/auth regression tests
  authorized staging behavior verification
  affected downstream consumer review
~~~

Do not wait for the periodic full scan. If the shared gateway affects many services, select downstream tests via **dependency impact mapping**, not unbounded fan-out.

### 21.6. CodeQL Reports Zero Despite a Missing Module

Full CodeQL checkout:

~~~text
Execution: COMPLETED
Planned Java modules: api, domain, payments
Extracted modules: api, domain
SARIF: valid, results=[]
Upload: accepted
Assessment coverage: PARTIAL
Full obligation satisfied: NO
~~~

**Zero findings in 2 scanned modules does not prove payments is clean.** Keep the due item unsatisfied; the build owner fixes the task graph/extraction and reruns on the exact source/query pack.

### 21.7. Fixed Coverage Surfaces a Newly Detected Finding

After CodeQL extracts all 3 modules, a candidate SQL injection appears in payments. This is **NEWLY_DETECTED_AFTER_COVERAGE_REPAIR**, not proof that the source just degraded. The reviewer inspects input→sink, confirms TP/FP, and conducts remediation/verification or evidenced rule tuning.

Do not blame the author of the most recent PR or mark FP just to turn the pipeline green.

### 21.8. ZAP Hits Rate Limits on Staging

~~~text
Target: isolated staging
ROE: max 500 requests, concurrency 1
Observed: repeated 429 after 180 requests
Action: STOP
Assessment: PARTIAL_SAFE_STOP
Next: staging owner review rate limits and fixtures
~~~

Do not increase threads or switch the target to production. DAST due remains unsatisfied, though valid evidence from already-visited scope can be retained **with explicit coverage limits**.

### 21.9. Rule Pack Upgrade Increases Alerts

Semgrep R8 produces 18 alerts compared to R7's 10. This may stem from **changed query/rule behavior** rather than 8 brand-new vulnerabilities:

1. Run positive/negative fixtures on R8.
2. Compare on the same source/scope if possible.
3. Classify newly detected findings from the rule change.
4. Triage TP/FP with owners.
5. Keep versioned original reports and adjust baseline policy.

Do not use raw alert totals in isolation to judge security posture.

### 21.10. KPIs After Balancing

Hypothetical numbers:

| Metric | Before | After | Interpretation |
| --- | ---: | ---: | --- |
| P95 PR feedback | 18 min | 4 min | Developers receive earlier signals |
| P0 valid on-time | 7/10 | 10/10 | More reliable schedule |
| Overdue full assessments | 9 | 2 | Backlog reduced |
| DAST safety stops | 1 | 1 | Safety controls remain effective |
| Duplicate PR tickets | 20 | 3 | Deduplication improved |
| Fixes verified on exact artifact | 4 | 7 | Remediation loop improved |

Do not try to drive safety stops to 0 by disabling the circuit breaker. A proper stop on staging 429 is a **working safety control**.

### 21.11. Docs Moving from Internal to Public

`docs-archive` C1V1=P3 is configured by the gateway as public:

~~~text
Event: exposure internal -> public
Action:
  owner/security review and tier recompute
  hosting/TLS/headers/exposed-content checks
  authorized runtime baseline update
  preserve prior P3 audit history
~~~

Source did not change yet exposure increased, so immediate assessment may be warranted. **V1 does not mean no risk events.**

### 21.12. Final Reporting Is More Than a Pass Ratio

~~~yaml
# Internal program review example.
program:
  services: 6
  tier_distribution: {P0: 1, P1: 3, P2: 1, P3: 1}
  urgent_events:
    - "auth gateway session change"
    - "payments CodeQL extraction gap"
    - "docs archive became public"
  outstanding:
    - "full CodeQL rerun after extraction repair"
    - "ZAP approved rerun after safe stop"
  security_findings: "tracked separately with technical verdicts"
  decision: "review each obligation by quality and risk"
~~~

Never conclude "6/6 services are secure." Report **which obligations are satisfied, which gaps remain open, who owns them, and their due dates**.

## 22. 12-Step PoC: Implementing a Risk- and Change-Based Scan Schedule

The PoC must prove two things: **the scheduler generates the right obligations from criticality/change events**, and **an assessment is never considered valid when the tool malfunctions or scope is incomplete**. All data and scanner traffic must run only against **authorized synthetic repositories/staging**.

### Step 1 — Define PoC Scope

~~~yaml
# Test manifest, NOT a specific tool config file.
poc:
  name: "risk-and-change-based-security-schedule"
  assets:
    - "synthetic-payment-api"
    - "synthetic-internal-dashboard"
    - "synthetic-static-docs"
  approved_tools:
    sast: ["semgrep", "codeql"]
    dast: ["zap-on-isolated-staging"]
  target_ci: "authorized test CI"
  source: "synthetic repo with positive/negative security fixtures"
  out_of_scope:
    - "production DAST"
    - "live customer data"
    - "unapproved active scanning"
  required_evidence:
    - "asset and change classifications"
    - "due ledger"
    - "scan outputs and quality"
    - "coverage and gate decisions"
~~~

Before running, record the **ROE approver, test account/host allowlist, and request budget**. If staging is not yet authorized, the PoC can still test **scheduler logic and SAST fixtures**, while recording DAST as `NOT_EVALUATED`.

### Step 2 — Create 3 Assets with Ground Truth

Example:

| Asset | C | V | Expected Tier | Characteristics |
| --- | ---: | ---: | --- | --- |
| Payment | 4 | 4 | P0 | Public, financial |
| Internal dashboard | 2 | 2 | P2 | Internal, moderate churn |
| Static docs | 1 | 1 | P3 | Stable, lower impact |

Fields `owner, source repo, deployment, approved scan types, expected modules/routes` must be present. Test an asset lacking owner/exposure to ensure **it is not auto-assigned P3**.

### Step 3 — Establish a Versioned Policy

~~~yaml
# Illustrative policy model, NOT native scheduler syntax.
schedule_policy:
  version: "reviewed-policy-R1"
  baseline:
    P0: {full_sast_days: 7, pr_fast_sast: true}
    P1: {full_sast_days: 14, pr_fast_sast: true}
    P2: {full_sast_days: 30, pr_fast_sast: true}
    P3: {full_sast_days: 90, pr_fast_sast: "when_relevant"}
  overrides:
    - "auth_or_tenant_policy_change"
    - "affected_exploited_advisory"
    - "new_public_endpoint"
    - "confirmed_finding_fix_needing_verification"
  full_scan_freshness: "only_after_valid_required_scope"
  waiver: "approval-and-expiry-required"
~~~

Cadences are test figures only. Do not use this file directly to claim regulatory compliance or as a production workflow.

### Step 4 — Inject Change Events

| Event | Asset | Expected |
| --- | --- | --- |
| E01: docs text change | Docs | Lightweight change checks, full clock unchanged |
| E02: API auth filter change | Payment | Immediate high-priority SAST + auth regression |
| E03: feature flag enables endpoint | Dashboard | Reclassify exposure/route, targeted tests |
| E04: approved full scan due | Payment | Queue full SAST |
| E05: query pack update | All affected | Controlled rebaseline, not "all bugs newly introduced" |
| E06: affected security advisory | Payment | Prompt scoped reassessment |
| E07: P3 full due amid P0 incident | Docs | Due retained with aging; not lost |

Test events **with source/trust metadata**. A PR author claiming `docs-only` while editing an auth library is a **classifier ambiguity** case.

### Step 5 — Build the Due Ledger and Verify Deadlines

~~~text
asset          obligation         due           last valid
payment        CODEQL_FULL        today         7 days ago
dashboard      SEMGREP_FULL       later         10 days ago
docs           SEMGREP_BASELINE   next week     80 days ago
~~~

Calculate due dates from **last valid**, not last job attempt. Test that `FAILED`, `PARTIAL`, and `SKIPPED` do not alter the last-valid timestamp.

### Step 6 — Run Approved Fast SAST on PR Fixtures

Run Semgrep in an authorized test repository/runner with a pinned ruleset; record:

- Source SHA.
- Rule IDs/revision/config.
- Planned files, actual evaluated files.
- Process and report integrity.
- Raw findings and triage status.
- Policy outcome.

If the scanner is not installed or the ruleset fails to load, expected outcome is **ASSESSMENT_INVALID**, not `0 findings`. Specific CLI flags may differ by version/mode; verify against the pinned tool's documentation.

### Step 7 — Full CodeQL on Java Fixtures

With a Java fixture containing `api` and `payments` modules:

1. Select JDK/build mode matching the CodeQL version.
2. Create the code database on the exact source commit.
3. Verify both modules are extracted.
4. Run the approved query pack with positive/negative SQL fixtures.
5. Check SARIF, query errors, file/line info.
6. Record analysis quality separately from ingestion status.

Fault injection: intentionally make the build extract only `api`. Expected `COVERAGE_PARTIAL`, **full due not satisfied** even with `SARIF results: []`.

### Step 8 — ZAP Discovery in Isolated Staging

Only when ROE is approved:

- Deploy the exact fixture image digest.
- Use ZAP baseline/passive on approved safe paths.
- For protected APIs, use A/B accounts and session controls.
- Record planned vs handler-confirmed requests, not just URL count.
- Enforce timeouts, request/rate limits, and logout/destructive exclusions.
- Do not enable active scanning outside separate approval.

Fault injection: mock staging returning `429`, or browser losing session. Expected **SAFE_STOP_PARTIAL/AUTH_SETUP_FAILED**, never security PASS.

### Step 9 — Prove Scheduler Idempotency and Non-Starvation

Inject the same event twice:

~~~text
PR merge event #41
PR merge event #41 (redelivered webhook)

Expected:
  one authoritative assessment obligation
  two event records / dedup link
  no duplicate scanner storm
~~~

Then inject continuous P0 jobs alongside an overdue P3, verifying **aging/reserved capacity** maintains P3's minimum cadence rather than starving it indefinitely.

### Step 10 — Test Gate Failure Paths

| Test ID | Fault Injection | Expected |
| --- | --- | --- |
| F01 | Missing Semgrep binary | Tool setup failed |
| F02 | Invalid ruleset path | Config/scan invalid |
| F03 | Incomplete CodeQL database | Full obligation still due |
| F04 | Query suite update drops finding | Rule drift, not auto-fixed |
| F05 | SARIF wrong SHA | Provenance invalid |
| F06 | SARIF upload 403 | Ingestion failed; findings preserved |
| F07 | ZAP login redirects | Authenticated scope not evaluated |
| F08 | ZAP rate limit 429 | Safe stop and partial evidence |
| F09 | Required job skipped | Assessment not evaluated |
| F10 | Scanner timeout | No last-valid refresh |
| F11 | Waiver expired | Release gate requires re-review |
| F12 | Valid confirmed finding + partial other scanner | Keep security and quality reasons |
| F13 | Repeated PR webhook | No duplicate obligations |
| F14 | Unknown tier owner/metadata | Conservative review, not downgrade |

Inject faults using only **mocks/fixtures/test CI**, never disrupting production or third-party services.

### Step 11 — Prove Remediation and Re-Scanning on the Exact Artifact

A SQL injection fixture:

1. CodeQL/Semgrep flags candidate with rule/query revision.
2. Reviewer confirms TP on the source path.
3. Developer fixes with parameterized query.
4. Targeted rerun on exact fix commit, with full scanner controls active.
5. Integration test runs on the new build if runtime verification is needed.
6. Finding transitions to `FIXED_VERIFIED` with evidence.
7. Scheduled full due remains if the targeted scan is not full-equivalent.

If the finding vanishes because the query pack was disabled, the gate must **fail the quality/control test**, not mark fixed.

### Step 12 — Report PoC Outcomes and Limitations

~~~text
Scope, owners, ROE:
Asset catalog and versioned policy:
Risk/velocity classification tests:
Event override test results:
Due ledger and last-valid behavior:
PR fast SAST correctness:
Full CodeQL coverage/extraction validity:
Authorized ZAP staging run outcomes:
Runner-minutes and staging request budget:
Queue fairness and idempotency:
Report integrity/provenance:
Triage/fix verification:
Failure-path test IDs:
Approved exceptions/expiry:
Decision: SELECT / CONDITIONAL / REVIEW / REJECT
Known gaps and owners:
~~~

A PoC that runs a scanner once without testing **missed due dates, invalid reports, or source mismatches** is insufficient to claim safe schedule operation.

## 23. Case Scenarios and Suggested Answers

All scenarios are **simulated**. For each case, answer: **(1) what tier and trigger? (2) what checks should run if authorized? (3) what counts as a valid result? (4) what should the scheduler/gate report?**

### Scenario A — Payment API Changing Daily

A public payment API, C4V4, deploys an average of twice daily. The team proposes full CodeQL and ZAP active on every commit.

**Suggestion:** Baseline P0; use **fast PR SAST**, cadence-based deep/full scans plus high-risk change overrides, and staging DAST on approved deployments. Active ZAP only under a **separate ROE**, not defaulted per commit. Account for capacity and side effects.

### Scenario B — Infrequently Changing Identity Gateway

An auth gateway is C4V1, with no deploys in 3 months. The team wants to skip all scans until a new commit lands.

**Suggestion:** P1 baseline per matrix yet **very high impact**; still requires periodic full checks/advisory monitoring. Any auth change must trigger an **urgent override**. No commits does not mean no CVEs or config drift.

### Scenario C — Genuine Docs-Only Change

A PR edits only help-page text, touching no dependencies/CI/config. Full CodeQL on the same source isn't due for another 2 days.

**Suggestion:** Lightweight PR checks per policy; no need to force deep full analysis absent a risk trigger; **preserve the full due clock**, do not auto-extend it because PR fast passed.

### Scenario D — One Line Deleting a Tenant Guard

A PR deletes a single `tenantId` check in a service method; the classifier labels it "small change."

**Suggestion:** **AUTHZ_OR_TENANT_POLICY** override. Run SAST and A/B integration tests with owned fixtures; do not use low lines-changed to downgrade scanning. Do not confirm BOLA solely via pattern matching.

### Scenario E — Public Endpoint Enabled via Feature Flag

No commit occurred, yet config enables `/api/v1/reports` on the public gateway.

**Suggestion:** Runtime exposure change requires reclassification and targeted approved staging DAST/API auth tests. A Git-only scheduler would miss this event.

### Scenario F — Semgrep Fast PR Passes, Full CodeQL Overdue

50 consecutive PRs have valid fast checks; last valid full CodeQL was 40 days ago against a 7-day cadence.

**Suggestion:** `OVERDUE_FULL_ASSESSMENT`, gated per release policy. Fast PR does not satisfy full. Assign capacity/owner/catch-up, and possibly a time-bound waiver if policy allows.

### Scenario G — CodeQL Misses a Module

Database creates cleanly, SARIF `results: []`, but the payments module was not extracted.

**Suggestion:** `COVERAGE_PARTIAL`; last valid full does not update. Fix build/extraction, keep due, and rerun. Never treat zero findings as a full PASS.

### Scenario H — Semgrep Ruleset Fails to Download

Registry times out; job wrapper writes `[]` and exits 0 via `|| true`.

**Suggestion:** `SCANNER_CONFIG_DOWNLOAD_FAILED`, report unverifiable. Required gate fails/requires review; bounded retry on same revision; never parse failures into zero findings.

### Scenario I — ZAP Staging Returns 429

After deploying a critical service, the browser crawler sends too many requests and gets rate limited.

**Suggestion:** Stop per ROE, record `PARTIAL_SAFE_STOP`, do not speed up or scan production. Keep DAST due; coordinate with staging owner to fix budget/fixtures.

### Scenario J — DAST Sees Only the Login Page

Public baseline succeeds, yet protected API requests all redirect to login because the session expired.

**Suggestion:** Public scope valid, **AUTHENTICATED_COVERAGE_FAILED**. Run principal positive control and rerun under an approved user context. Do not report protected DAST clean.

### Scenario K — SARIF Upload Returns 403

CodeQL extraction/queries finish with 2 findings, yet host code-scanning upload is rejected.

**Suggestion:** Preserve local findings/quality evidence, mark `INGESTION_FAILED`. Check permissions/plan/event and retry upload safely. If PR feedback is a mandatory requirement, the merge/release gate may need to block on quality.

### Scenario L — Query Pack Changes, Alerts Drop

No code edits; R7 had 20 issues, R8 has 5.

**Suggestion:** Do not auto-close 15 issues. Compare on same source/scope, run query tests and inspect rule changes, record `RULE_DRIFT`; mark fixed only after valid code remediation testing.

### Scenario M — Scan Runs Only on an Old Commit

PR head moved to commit B, yet the scheduler reuses valid Semgrep artifacts from commit A.

**Suggestion:** `PROVENANCE_MISMATCH`. Does not satisfy due for B; must scan the exact revision per policy. Obsolete pending tasks may be canceled, but stale conclusions must not be reused.

### Scenario N — High-Commit Month vs Low-Commit Week

Marketing site C2 has 70 content commits/week; identity gateway C4 has 1 auth change. The team prioritizes marketing above identity.

**Suggestion:** Change volume does not replace **business impact**. A C4 auth change gets an immediate P0 override; marketing can stay on a P1 baseline for JS/input. Classify security-relevant changes, not just total commits.

### Scenario O — Runner Pool Full During an Incident

An actively exploited vulnerability affects a P0 service while 20 P3 scheduled scans sit in the queue.

**Suggestion:** Preempt/reprioritize per incident policy, **do not mark P3 completed**. Apply catch-up aging/reserved capacity and preserve due dates/owners. Do not run active DAST out of ROE to go faster.

### Scenario P — P3 Perpetually Starved

Every week brings new P0 jobs; archived docs haven't had a full baseline in 9 months despite a 3-month due cadence.

**Suggestion:** Priority aging, reserved capacity, or deadline escalation. P3 means lower priority, **not never scan**. Report overdue counts/ages broken down by tier.

### Scenario Q — Ownerless Service

The asset catalog shows an active repo with unknown business/data owners and auto-assigns C1V1=P3.

**Suggestion:** `UNKNOWN` metadata requires review/conservative default. Never downgrade risk due to missing data. Assign an owner and verify exposure/sensitive data.

### Scenario R — Internal App Holding Patient Data

An internal service deploys rarely yet stores highly sensitive PII. The team assigns C1 because it is not public.

**Suggestion:** Criticality differs from exposure. Evaluate impact/privacy/contracts—likely C3/C4 despite being internal. Apply authenticated access controls and full cadence per policy.

### Scenario S — Production DAST "Authorized" via Vague Chat Message

A team wants to run a full ZAP scan on production because they are overdue.

**Suggestion:** Do not run without **explicit ROE, owner, target paths, timing, budget, prohibited actions, and approval**. Use approved staging or record a gap/waiver; criticality does not grant permission.

### Scenario T — Scanner Fails Yet `last_scan_at` Updates

A CodeQL job crashes at 02:03; the dashboard records the service's full scan as run "today" and sets next due +30 days.

**Suggestion:** Model defect. Separate `last_started_at`, `last_completed_at`, and `last_valid_at`; only a valid full assessment resets due. Retroactively repair the ledger and overdue alerts.

### Scenario U — Two Triggers Spawn Two Runs

A merge event and weekly timer both request full Semgrep for source SHA A, query revision R7, spawning duplicate scanner jobs.

**Suggestion:** Key idempotency on asset/assessment type/source/scope/rule revision and execution window. Multiple trigger records may link to one valid assessment; do not merge if scope/version differs.

### Scenario V — Scanner Outage Waiver Expires

The security owner approved skipping full CodeQL for 7 days; it is now day 10 and the scheduler still lets merges proceed.

**Suggestion:** `WAIVER_EXPIRED`, re-review or restore the scan; gate per policy. Never auto-extend waivers. Accepted vulnerability risk differs from an assessment waiver.

### Scenario W — Dashboard Reports "500 Scans, 0 Severe"

Half are retries, many reports failed to parse, and several ZAP runs never logged in.

**Suggestion:** KPIs must track **required obligations and valid results**, not attempts. Report execution/coverage/triage and stale evidence. Never infer safe code from raw counts.

### Scenario X — CodeQL Finding Vanishes After Hotfix

A developer fixes a bug, yet the same PR excludes the package holding the SQL sink from CodeQL config.

**Suggestion:** Do not mark `FIXED_VERIFIED` until re-scanning the exact module/query and running regressions. Review config edits as risk-sensitive and keep the finding open until evidence suffices.

### Scenario Y — ZAP Scan from an Old Staging Build

Release artifact B was scanned with SAST, yet the ZAP report belongs to staging image A. The dashboard says "release B SAST+DAST passed."

**Suggestion:** `PROVENANCE_MISMATCH`. Link source→image digest→deployment→DAST. Scan B properly on approved staging or record a waiver/gap.

### Scenario Z — Changing Cadence from 7 to 90 Days to Cut Cost

A team opens a PR editing scheduler YAML to change P0 full scans from weekly to quarterly without security approval.

**Suggestion:** Governance violation. Protected policy file/review, owner approval, effective-date audit, and capacity investigation. Do not let jobs self-downgrade tiers/cadences or erase missed obligations to turn dashboards green.

## 24. Operational Checklist

### 24.1. Asset Catalog and Risk Tiers

- [ ] Inventory covers every repository, service, deployment, and owner in scope.
- [ ] Criticality considers business impact, sensitive data, and blast radius.
- [ ] Exposure is tracked separately, not conflated with criticality.
- [ ] Change velocity uses a rolling window and meaningful change types.
- [ ] C1–C4, V1–V4, and P0–P3 have definitions, reviewers, and rationales.
- [ ] Overrides exist for auth/tenant/payment/API/public exposure/advisory/incident events.
- [ ] Assets missing owners/metadata are not auto-downgraded.
- [ ] Dependency graphs/shared services have owner review.
- [ ] Tier/policy changes have approval, effective date, and audit trail.

### 24.2. Scan Schedule Obligations

- [ ] Event-triggered and periodic scans are separated.
- [ ] Fast PR, full SAST, authorized staging DAST, and regressions are assigned by tier.
- [ ] Each obligation has its own due date, interval, scope, and type.
- [ ] `last_valid_at` updates only after a valid completed assessment.
- [ ] Failed/partial/skipped runs never clear overdue obligations.
- [ ] Fast PR does not refresh the full-scan clock unless scope is equivalent.
- [ ] Catch-up exists after runner/network/staging outages.
- [ ] Waivers have approval, expiry, controls, and recovery actions.
- [ ] Feature flag, deployment, and config-only changes emit events when impactful.
- [ ] SAST rule/query upgrades include test fixtures and rebaselining.

### 24.3. Semgrep and CodeQL

- [ ] Semgrep fast/full rulesets are separated with version/mode recorded.
- [ ] Source SHA/ruleset revision/file coverage are recorded in results.
- [ ] CodeQL database creation and build/extraction are verified.
- [ ] Required Java modules/languages are actually analyzed.
- [ ] Query packs and SARIF outputs match version/environment.
- [ ] Empty results are never treated as complete when queries/configs/modules are missing.
- [ ] Raw findings persist independently of SARIF/PR ingestion outcome.
- [ ] Ruleset/CI config/ignore changes require protected review.
- [ ] Positive/negative security fixtures run when rules/models change.
- [ ] Findings are never auto-marked `FIXED_VERIFIED` when scanner scope changes.

### 24.4. ZAP and DAST Safety

- [ ] DAST runs only on owner-authorized targets under ROE.
- [ ] ROE specifies hosts, paths, roles, methods, duration, and request budget.
- [ ] Exact staging image digest used; no fallback to production on target failure.
- [ ] Passive/baseline, authenticated, and active modes are distinguished in reports.
- [ ] Active DAST runs only in approved windows under separate ROE.
- [ ] Browser/user fixtures have valid session/CSRF baselines.
- [ ] No production credentials or customer data used.
- [ ] Destructive/payment/export endpoints excluded if prohibited by ROE.
- [ ] Elevated 429/5xx, out-of-scope access, and unplanned mutations trigger safe stops.
- [ ] Route/method/role/tenant coverage is verified with handler evidence.
- [ ] A DAST scan finishing without reaching app handlers does not count as complete.

### 24.5. Capacity and Reliability

- [ ] Estimates account for runner-minutes, RAM, scanner startup, and query cost.
- [ ] ZAP HTTP budgets are managed independently of CI compute.
- [ ] Capacity reserves exist for urgent incidents/retries without maxing out the pool.
- [ ] Queues use priority aging and deadline escalation.
- [ ] Low-tier assets are never permanently starved.
- [ ] Per-service locks, concurrency limits, and idempotent event processing are enforced.
- [ ] Staggering/jitter does not push critical due items past SLA.
- [ ] Retries are bounded by root cause; misconfigurations are not retried endlessly.
- [ ] Caches never reuse source/databases/reports across different revisions.
- [ ] Runner outages generate overdue/catch-up items, never false PASSes.

### 24.6. Evidence, Findings, and Release Gates

- [ ] Every assessment has an immutable run/attempt ID.
- [ ] Source SHA, build/image digest, and deployment are properly linked.
- [ ] Planned and actual source/route/role/query coverage are recorded.
- [ ] Execution success is separated from validated-complete assessment.
- [ ] Missing/invalid reports and skipped jobs never convert to zero alerts.
- [ ] Raw candidates are separated from confirmed/FP/needs-investigation verdicts.
- [ ] Confirmed findings are never discarded when another scanner fails.
- [ ] Quality gates and security gates retain all independent reasons.
- [ ] Fix verification rechecks code/artifact and positive/negative controls.
- [ ] Risk acceptance is separated from scanner outage waivers.
- [ ] Waivers have approver, scope, expiry, and recovery plan.
- [ ] CI/ruleset/schedule edits cannot be bypassed by untrusted PRs.
- [ ] Reports/HTTP history/SARIF apply redaction and restricted access.

### 24.7. Metrics, Governance, and Tuning

- [ ] On-time valid assessment rates count obligations, not retries.
- [ ] KPIs are reported separately for P0/P1/P2/P3 with overdue counts/ages.
- [ ] Planned vs valid coverage uses explicit denominators per dimension.
- [ ] PR p50/p95 latency, full SAST duration, and staging DAST load are measured.
- [ ] Scanner config errors, ingestion failures, and app flaws are distinguished.
- [ ] FP rate is calculated on reviewed samples, without mixing unknowns.
- [ ] Time-to-triage and time-to-fix-verified are tracked.
- [ ] Alert trends are explained via rule/scope/asset drift.
- [ ] Waiver expiries and backlogs have assigned owners.
- [ ] Tiers and policies are reviewed after incidents or major architecture changes.
- [ ] Scanner success rate is never called "% secure application."

## 25. References and Environment-Specific Notes

The following resources help verify **security principles and tool capabilities by version**. **P0–P3, C1–C4, V1–V4, 7/14/30/90-day intervals, and thresholds in this lesson are illustrative examples**, not mandated deadlines from NIST, OWASP, CVSS, or EPSS.

1. [OWASP Software Assurance Maturity Model (SAMM)](https://owaspsamm.org/) — governance, verification program design, and maturity measurement.
2. [OWASP Application Security Verification Standard (ASVS)](https://owasp.org/www-project-application-security-verification-standard/) — reference standard for security control requirements, especially authorization.
3. [OWASP Web Security Testing Guide (WSTG)](https://owasp.org/www-project-web-security-testing-guide/) — runtime web testing for sessions, authentication, and authorization.
4. [OWASP Code Review Guide](https://owasp.org/www-project-code-review-guide/) — reading, verifying, and finding root causes in source.
5. [NIST Secure Software Development Framework, SP 800-218](https://csrc.nist.gov/pubs/sp/800/218/final) — secure development lifecycle and remediation practices.
6. [NIST Risk Management Framework](https://csrc.nist.gov/projects/risk-management) — systematic approach to risk assessment/management.
7. [FIRST CVSS](https://www.first.org/cvss/) — vulnerability severity; not identical to asset criticality or scan frequency.
8. [FIRST EPSS](https://www.first.org/epss/) — vulnerability prioritization signal, not a guarantee of exploitation on a specific asset.
9. [CISA Known Exploited Vulnerabilities Catalog](https://www.cisa.gov/known-exploited-vulnerabilities-catalog) — input for event overrides after confirming affected components.
10. [Semgrep Documentation](https://semgrep.dev/docs/) — CLI, rulepacks, integrations, modes, and version/plan limits.
11. [CodeQL Documentation](https://codeql.github.com/docs/) — code databases, query analysis, query suites, and data-flow models.
12. [CodeQL CLI Manual (GitHub Docs)](https://docs.github.com/en/code-security/codeql-cli/codeql-cli-manual) — analysis options and outputs by version.
13. [GitHub Code Scanning](https://docs.github.com/en/code-security/code-scanning) — alerts, SARIF upload, and PR feedback where repo/plan permits.
14. [OASIS SARIF 2.1.0](https://docs.oasis-open.org/sarif/sarif/v2.1.0/sarif-v2.1.0.html) — static analysis interchange format.
15. [ZAP Documentation](https://www.zaproxy.org/docs/) — proxy, spiders, scan modes, and add-ons.
16. [ZAP Automation Framework](https://www.zaproxy.org/docs/desktop/addons/automation-framework/) — plan/job configuration by add-on version.
17. [ZAP Baseline Scan](https://www.zaproxy.org/docs/docker/baseline-scan/) — packaged scan behavior and version-dependent options.
18. [GitHub Actions](https://docs.github.com/en/actions) — event triggers, security token permissions, required checks, concurrency.
19. [GitLab CI/CD](https://docs.gitlab.com/ci/) — pipelines, scheduling, artifacts, and rules.
20. [Jenkins Pipeline](https://www.jenkins.io/doc/book/pipeline/) — workflow jobs, agents, archiving, failures, and retries.

### When Deploying for a Real Organization

- **Verify capabilities:** Semgrep/CodeQL/ZAP versions, rule/query/engine modes, supported languages/build modes, ZAP add-ons/browsers, host licensing, API upload, and CI permissions. Never assume every mode exists.
- **Verify policies:** Criticality tiers and cadences must reflect your threat model, internal policies, contracts, legal obligations, and actual test effectiveness. This document is not compliance certification.
- **Verify permissions:** Active and authenticated DAST require explicit ROE; P0 priority does not expand authorized scan scope.
- **Verify quality:** Every valid assessment needs expected/observed coverage and source/build/deployment identity; a report cannot be substituted with a cron log.
- **Verify data handling:** JSON/SARIF, ZAP HTTP histories, source snippets, and scanner logs may contain secrets/PII; redact and enforce ACLs/retention.
- **Verify results:** Query/rule/scope changes can raise or lower alert counts independently of security fixes; rebaseline and verify TP/FP.

## 26. Key Takeaways

**Splitting scan schedules by criticality and change velocity is evidence-based risk governance, not merely cron configuration.** Criticality captures **compromise impact**, change velocity captures **rate of change**, while exposure, authentication/authorization changes, advisories, incidents, and overdue status can **immediately elevate priority**. Combine **fast Semgrep on PRs**, **periodic or event-driven full/deep Semgrep and CodeQL**, **ZAP passive/authenticated on authorized staging**, and **active DAST only under separate ROE**. Every obligation must specify **owner, scope, scanner/query revision, source/build/deployment identity, due date, expected coverage, compute/request budget, and outcome**. Update `last_valid_at` only when an assessment is **valid for the required scope**; scanner failures, empty reports from missing modules, ZAP login redirects, failed SARIF ingestion, or skipped required jobs **must never be converted into a security PASS**. Preserve both **real findings and coverage gaps**, enforce queue fairness, overdue catch-up, TP/FP triage, fix verification, and time-bound waivers so **allow, block, or review** decisions always correspond to the right results, artifacts, and risks.
