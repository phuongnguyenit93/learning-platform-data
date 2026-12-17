# Phased Gate Rollout to Reduce Noise and Ensure Feasibility

Imagine a team just enabled Semgrep, CodeQL, and OWASP ZAP in CI/CD. In week one, scanners emit 420 results across legacy modules; several rules double-report the same SQL path, while ZAP keeps redirecting to the login page—returning 0 alerts one run and dozens of anomalous responses the next. If the team immediately configures **"any alert blocks merge,"** developers cannot ship, security lacks review bandwidth, and everyone feels pressure to disable rules. Yet running scanners just to show a green badge while ignoring findings reduces zero risk.

The answer is neither abandoning gates nor locking a single severity threshold across all apps. You need a **phased rollout**: first measure tool reliability and build an intake pipeline; next emit contextual warnings; then block a **narrow, reliable, actionable set of new detections**; and finally expand gating by risk, service type, test paths, and organizational capacity.

Within the **DEVSECOPS_SAST_DAST** module, **SAST** like Semgrep and CodeQL analyzes source code, data flows, and structural patterns, while **DAST** like OWASP ZAP observes running applications. Both carry distinct noise sources and blind spots. This lesson belongs to the **Quality Gates** chapter: designing policies and CI/CD pipelines to **cut false alerts, preserve delivery velocity, and never trade away quality by skipping scans or hiding evidence**.

> **Practice boundary:** Examples use only authorized lab/staging repos and apps, `*.example.test` hosts, synthetic data, and test accounts. Never run active DAST outside approved scopes or send harmful payloads into production. Numeric thresholds here are **illustrative decision examples**, not mandatory standards for every organization.

## 1. Learning objectives

After this lesson, you will be able to:

1. Explain why quality gates must evaluate **scan validity, findings, coverage, and exceptions**, rather than raw alert counts alone.
2. Design phases covering **inventory/observe, advisory, narrow blocking, expanded risk-based blocking, and continuous tuning**.
3. Build versioned baselines identifying **new vs. backlog findings** without turning baselines into permanent risk acceptance.
4. Choose blocking criteria grounded in **confidence, impact potential, changed code locality, urgency, fixability, and ownership**.
5. Build triage workflows for **confirmed, false positive, needs review, accepted risk, and not tested** with evidence, approvals, and expirations.
6. Select DAST depth by environment, endpoint behavior, session/fixture readiness, and side-effect risk.
7. Write policy-as-code and integrate CI/CD gates separating **PASS, WARN, BLOCK, INCOMPLETE, and EXCEPTION**.
8. Measure noise rates, triage latency, new-finding rates, coverage, fail-open counts, and developer impact to tune thresholds.
9. Distinguish an **observation phase** from unconditional passing; determine when to enforce blocking or apply compensating controls.
10. Plan policy rollouts/rollbacks without deleting existing security findings or losing evidence.

## 2. Quality gates are policy decisions

### 2.1. A gate is not an alert-counter screen

A *quality gate* evaluates **predefined conditions** and returns a decision for an action: permit merging a PR, cutting a release, promoting to staging, deploying to production, or requiring authorized review.

Example:

```text
Source PR: fix/C-042
Semgrep: completed, 2 raw alerts
CodeQL: completed, 1 raw result
DAST: not scheduled at PR stage

Normalized finding:
  F-017: new SQL concatenation at a reachable server sink
  confidence: confirmed by reviewer
  policy: block new confirmed high-risk injection findings

Decision:
  PR_GATE = BLOCK
  reason = F-017 violates the new-code policy
```

The gate blocks **over a concrete condition**, not because three alerts appeared. If all three describe one root cause, they may map to **one logical finding** with multiple sources while preserving all three raw tool reports.

### 2.2. Four independent axes of a run

| Axis | Question | Example states |
| --- | --- | --- |
| **Execution** | Did the scanner/process run and exit as planned? | COMPLETED, FAILED, TIMED_OUT |
| **Analysis validity** | Did it scan exact commit/build, rules, routes, roles, and data? | VALID, PARTIAL, INVALID |
| **Security assessment** | Which findings hold evidence and remain open? | CONFIRMED, NEEDS_REVIEW, FALSE_POSITIVE |
| **Policy decision** | Which next action does policy allow? | PASS, WARN, BLOCK, INCOMPLETE, EXCEPTION |

A run can be **execution COMPLETED, analysis VALID, yet gate BLOCK** due to confirmed SQL injection. Another run shows **0 alerts yet analysis INVALID** because CodeQL failed extraction or ZAP hit only login: the gate must show **INCOMPLETE**, never safe.

### 2.3. SAST and DAST define "tested" differently

SAST requires **source commit, languages, modules, rulepack/query suite, and parser/extraction**. An empty SARIF `results: []` never proves the entire repository was analyzed if the CodeQL database came from another commit or extracted one module.

DAST requires **deployed build/image digest, host, ingress, accounts/roles/tenants, session states, business fixtures, routes, and scan mode**. Zero ZAP alerts never proves protected endpoints are safe if the scanner hit `302 /login` then `200 text/html` instead of reaching APIs.

Gates must check **preconditions and coverage** before evaluating findings. This belongs in Phase 0—never postponed until blocking rules turn on.

### 2.4. Gate statuses should express precise meanings

| Gate status | Intended meaning |
| --- | --- |
| **PASS** | Mandatory policy conditions met within verified scope and timestamp |
| **WARN** | Data warrants review, though current phase does not block; needs owner/action |
| **BLOCK** | Prohibited condition, verified risk above threshold, or policy-mandated failure |
| **INCOMPLETE** | Unable to evaluate: scanner error, missing coverage, wrong build, missing artifact |
| **APPROVED_EXCEPTION** | Authorized exception bounded by scope, expiry, and compensating controls |
| **NOT_APPLICABLE** | Check inapplicable per architecture/scope with approved rationale |

**WARN ≠ false positive.** **INCOMPLETE ≠ zero bugs.** **APPROVED_EXCEPTION ≠ fixed.** Separating these labels from day one curbs disputes and lets policy tighten without reinterpreting old records.

## 3. Why turning on blanket blocking usually backfires

### 3.1. Noise stems from multiple sources

Not every annoying alert is a false positive. Common sources include:

1. **Legacy true positives:** Real pre-existing flaws lacking owners/fix capacity.
2. **False positives:** Rule misapplied due to missing sanitizer/framework models or context.
3. **Duplicates:** Semgrep and CodeQL flag the same sink; ZAP reports multiple variants of one root cause.
4. **Low actionability:** Vague warnings lacking exact location, repro path, or fix advice.
5. **Unstable scans:** Rule/query edits make identical PRs pass then fail unpredictably.
6. **Invalid DAST:** Expired sessions, 429 rate limits, login redirects, or missing fixtures.
7. **Scope drift:** Pipelines suddenly include generated code or drop old modules.
8. **Policy mismatch:** Informational findings treated as release blockers.

**Classify noise sources before choosing fixes.** Muting all alerts for green CI strips signal alongside noise and hides critical bugs.

### 3.2. Feedback loop when gates disrupt delivery

```mermaid
flowchart TD
    A[Enable blocking on all alerts] --> B[PRs constantly red from backlog and false positives]
    B --> C[Reviewers overloaded / developers stalled]
    C --> D[Pressure to disable rules, exclude modules, bulk-suppress]
    D --> E[Coverage shrinks and observability is lost]
    E --> F[Green dashboards with unreduced risk]
```

This is no reason to allow verified high-impact vulnerabilities. It is the reason to **start with a small, accurate, supportable blocking slice paired with clear expansion criteria**.

### 3.3. Measuring noise across multiple metrics

| Metric | Suggested definition | Limitation |
| --- | --- | --- |
| **False-positive review rate** | Evidenced reviewer-refuted findings / reviewed findings | Depends on sample and reviewer skill |
| **Duplicate ratio** | Raw alerts validly merged / total raw alerts | High ratio does not make rules useless |
| **Untriaged backlog** | Findings lacking owners/assessments | Does not reflect severity ungrouped |
| **Triage lead time** | Finding creation to evidenced decision | Break down by issue type/priority |
| **PR gate interruption** | PRs blocked by security policy / eligible PRs | Low block rate alone does not prove quality |
| **Appeal overturn rate** | BLOCK decisions overturned on new evidence | Diagnose cause: rule vs. policy |
| **Scan validity rate** | Valid runs / planned runs | Does not reflect vulnerability count |
| **Verified fix rate** | Findings retested on right artifact / findings slated to close | "No longer detected" is insufficient |

Never reward teams for **cutting alert counts by skipping scans**. Every metric must travel alongside **coverage and ruleset versions**, or dashboards manufacture fake gains.

## 4. Building baselines before blocking new code

### 4.1. Baselines manage legacy debt, never legitimize it

A baseline is a snapshot of known findings at a specific commit/build/ruleset/scope and time. When early policy enforces **"no new issues of class X,"** baselines separate legacy bugs from new ones without turning every PR red overnight.

Yet baselines are **not permanent allowlists**. Every backlog item still requires classification, an owner, priority, mitigations where apt, and a remediation deadline per policy.

### 4.2. Essential baseline metadata

```yaml
# Illustrative internal layout, not a mandatory Semgrep/CodeQL standard.
baseline_id: "security-baseline-demo-01"
created_at_utc: "2026-12-07T03:00:00Z"
source_commit: "<full-commit-sha>"
service: "orders-api"
scope:
  modules: ["service/orders", "service/customers"]
  exclusions: ["generated-code"]
scanners:
  semgrep:
    engine_version: "<captured-version>"
    ruleset_digest: "<actual-config-digest>"
  codeql:
    engine_version: "<captured-version>"
    query_pack_ref: "<pinned-pack>"
    extraction: "VALID"
findings_ref: "<restricted-finding-inventory-id>"
review_owner: "security-triage-team"
policy_version: "phased-gates-v1"
```

Values are placeholders, not real measurements. Comparisons require recording exact **rulepacks, scopes, exclusions, extractors, and matching logic**. A baseline built from a failed Semgrep parse or broken CodeQL build is untrustworthy.

### 4.3. "New finding" is not simply "new line number"

Findings shift files/lines during refactors/renames, and query pack updates shift fingerprints. Conversely, a legacy bug can gain a brand-new callsite with higher impact. Use a versioned matching strategy combining:

- tool-native rule IDs, fingerprints where available, and stability bounds;
- source/sink/callsite, normalized paths, and code flows;
- affected component, entrypoint, sink, and security boundary;
- first-seen/last-seen commits and triage history;
- ruleset/extraction and scope diffs between runs.

**A finding vanishing after a rename is not verified fixed.** Equally, a finding matched to the baseline that appears at a newly exposed callsite requires impact re-review.

### 4.4. Rules distinguishing backlog from regressions

| Case | Early-phase handling |
| --- | --- |
| Legacy finding with owner and fix plan | Do not block unrelated PRs automatically; track SLA |
| Legacy finding whose reachability/impact worsened via code edit | Triage as worsened risk; may trigger blocking |
| New finding in PR changes with clear sink and impact | Priority block when policy matches |
| "New" finding from scanner/rulepack upgrade | Review rule drift; do not blame PR by default |
| Finding gone due to module exclusion | **Coverage regression**, never mark "resolved" |
| Fixed finding retested on exact build | Mark verified fixed with evidence |
| Finding suppressed locally without approval | Needs review; never auto-valid |

When enforcing "new code only," define **new** carefully relative to target branch/merge base/commits. Cherry-picks across release branches or massive file restructurings make "touched line" noisy; provide an **audited reviewer override** rather than locking teams behind brittle matching.

## 5. Phased rollout roadmap

A typical roadmap spans **five operational phases**, which can stagger across services by risk profile. A payment sandbox can reach blocking sooner than an internal docs repo; not every project flips phases on one day.

| Phase | Default gate behavior | Purpose | Exit criteria |
| --- | --- | --- | --- |
| **0. Inventory & safety** | Never declare security PASS; fail unsafe setups | Establish scope, owners, tool validity, secret safety | Runs reliably produce measurable data |
| **1. Observe / measure** | Advisory/WARN; no blocking on most findings | Measure noise, baseline debt, spot FPs | Active owner/reviewer triage, stable coverage |
| **2. Narrow blocking** | Block **new, high-risk, evidenced findings** in changed code | Stop growing debt while staying feasible | Low false-block rate, steady triage/appeals |
| **3. Risk-based expansion** | Expand by finding type/service/coverage and retests | Burn down backlog and runtime weaknesses | Fix capacity exists, stable staging DAST |
| **4. Continuous governance** | Maintain and tune rules/policies under control; periodic audits | Curb drift, regressions, overdue suppressions | Ongoing metrics; never "set and forget" |

Phases are operational milestones, not certifications or regulatory standards. Organizations can rename them or add a **shadow evaluation** stage before blocking. What counts is having **entry/exit criteria, owners, scopes, rollback rules, and measured evidence**.

### 5.1. What must NOT wait until Phase 3

Even during observation, never tolerate:

- raw report buckets exposing tokens/cookies broadly;
- untrusted PR runners holding production secrets;
- active DAST hitting hosts outside allowlists;
- crashed scanner steps auto-reporting "all checks passed";
- verified critical flaws triggering urgent incident policy.

These are **baseline safety and honesty guarantees**, distinct from forcing developers to fix every legacy warning today. An "observe-only gate" is not a permit to ship active incidents.

### 5.2. Lifecycle path of a finding

```mermaid
flowchart TD
    A[Scanner emits raw alert] --> B[Validate run + coverage + provenance]
    B --> C{Run valid?}
    C -->|No| X[INCOMPLETE + fix collector/setup]
    C -->|Yes| D[Normalize and match baseline]
    D --> E{New and in blocking policy?}
    E -->|No| F[WARN/backlog + owner + SLA]
    E -->|Yes| G[Triage confidence/impact and evidence]
    G --> H{Confirmed or policy-approved high-confidence rule?}
    H -->|Yes| I[BLOCK + remediation or authorized exception]
    H -->|Not yet| J[NEEDS_REVIEW + deadline/appeal path]
    I --> K[Fix → SAST/DAST retest → decision]
    F --> K
```

Not every finding requires human review before blocking: **well-tested rules with proven precision** may auto-block alongside fast appeal channels. Still distinguish **tool-declared confidence**, **reviewer-verified confidence**, and **severity/priority**.

## 6. Phase 0 — Build measurement foundations and safety guardrails

In Phase 0, resist tweaking alert numbers to force CI green. Focus on **ensuring the pipeline emits trustworthy data** and surfaces exactly what did not run.

### 6.1. Asset and impact inventory

For each service/repo, collect:

- technical owner, security reviewer group, release approver;
- PR, integration, staging, production environments and artifact links;
- app type (web/API/CLI/background job) and where SAST/DAST fit;
- stack/language, CodeQL build mode, Semgrep rulesets;
- sensitive routes: login, permission edits, personal data, mock payments, admin;
- proxies/gateways, test roles/tenants, resettable fixtures;
- team SLA/capacity and active-scan blackout windows;
- secret/log retention rules and restricted evidence storage.

Never infer from "service uses Java" that **CodeQL extracted every Java module**. Never infer from "ZAP imported OpenAPI" that **every operation, role, and tenant ran**.

### 6.2. Preflights before checking findings

| Tool | Minimum preflight | When unmet |
| --- | --- | --- |
| **Semgrep** | Known CLI/rulepack, configs loaded, planned files/languages, parse errors logged | Record SCAN_INVALID or PARTIAL; never 0 findings |
| **CodeQL** | Source commit, DB creation/extraction, build mode, query pack, module coverage | Record EXTRACTION_FAILED/PARTIAL |
| **ZAP** | Exact staging build/host, healthy app, scope, auth canary, roles/tenants/fixtures, run profile | Do not run active probes on broken preconditions |
| **Collector** | Safe privileges, run IDs, raw/derived separation, status capture | Never publish "audit ready" on missing data |
| **Policy engine** | Policy version, input schema validation, reject unknown statuses | INCOMPLETE; never default to PASS |

Preflights can **fail a job over missing test preconditions** even during a findings-advisory phase. There is no contradiction: the gate **blocks false claims** or unsafe runs, not developers over legacy warnings.

### 6.3. Data schema enabling gradual rollout without breaking compatibility

```json
{
  "run_id": "gates-demo-001",
  "service": "orders-api",
  "revision": "<full-source-commit>",
  "deployed_digest": "<only-if-dast>",
  "scanner": "semgrep",
  "execution": "COMPLETED",
  "analysis_validity": "VALID",
  "coverage_ref": "coverage-orders-demo-001",
  "raw_artifact_ref": "raw-semgrep-demo-001",
  "policy_stage": "OBSERVE",
  "gate": "WARN",
  "reasons": ["BASELINE_TRIAGE_PENDING"]
}
```

Values are illustrative. Give every tool run its own **execution record**, feeding a **validated record set** to the policy evaluator rather than trusting a single shell exit status.

### 6.4. First-class "insufficient data" labels from day one

Support explicit states:

```text
NOT_EXECUTED: step skipped per policy/schedule/scope
FAILED: process or configuration fault
PARTIAL: some valid evidence exists, short of plan
INVALID_TARGET: wrong commit/build/environment
MISSING_EVIDENCE: failed to collect required raw/status data
VALID_NO_FINDINGS: valid scan, zero matching alerts
VALID_WITH_FINDINGS: valid scan, alerts needing triage/policy
```

Never render all early states as "N/A." Even before blocking merges in Phase 0, dashboards and release owners must see true status.

### 6.5. Phase 0 exit criteria

Team-defined sample criteria:

1. All pilot repos hold owners, run metadata, and target scopes.
2. Semgrep/CodeQL outputs capture exit codes and parser/extraction diagnostics.
3. Staging DAST enforces deployment checks, positive/auth canaries, and stop rules.
4. Raw reports sit in proper access tiers; zero cookies/secrets leak to PR artifacts.
5. Dashboards separate incomplete runs from security findings.
6. Rehearsed at least one scanner-failure drill and one ZAP login-failure drill.

No arbitrary universal percentage is needed. What matters is that **blockers to reliable gating are known, measured, and owned**.

## 7. Phase 1 — Observe/WARN and measure signal quality

### 7.1. Shadow gates: compute decisions without blocking on most findings

Over pilot sprints (**duration set by the org**), run the policy engine as if enforcing while emitting:

```text
Proposed policy decision: BLOCK
Enforced decision: WARN
Reason: stage=OBSERVE, pending false-positive calibration
Owner: security-triage
Targeted feedback: rule/sql-concat, new server-side path
Action: review before transition to enforcement
```

Log both verdicts separately. Never label this "PASS" because **nothing is enforced**, and never pretend PRs were blocked when only warnings fired.

### 7.2. Prioritize high-signal rules

Select stack-appropriate rule families:

- SQL concatenation at query execution sinks, path traversal into file I/O;
- hardcoded credentials verified for **synthetic patterns and real leak likelihood**;
- unsafe template/DOM output sinks with vetted framework models;
- API object-level authorization where identity/tenant semantics are clear;
- secret exposure across builds/configs;
- core security configs verifiable via contract tests.

These are **triage candidates**, not proof every pattern is exploitable. Custom frameworks can raise false positives; validate on real test cases before turning on auto-blocking.

### 7.3. Sample reviews to avoid cherry-picking easy cases

Inspecting only obvious alerts understates false-positive rates. Sample stratified by:

- tool (Semgrep/CodeQL/ZAP);
- rule ID / category / language;
- tool-reported severity and confidence;
- new, backlog, and duplicate findings;
- code paths with/without framework barriers;
- service/owner and runtime reachability;
- developer-appealed findings.

Record **denominators** per slice: 18/20 verified true positives in rule group A does not mean 90% precision for **all rules**. Never extrapolate one group's precision to another.

### 7.4. Developer feedback loop

Actionable PR warnings identify:

```text
Rule: java/sql-query-concat
Status: WARN (observe phase)
Source: ReportController.keyword
Sink: JdbcTemplate query text construction
Suggested safe primitive: SQL value binding
Why not blocking yet: baseline/calibration stage
Reviewer/appeal channel: security-triage
Evidence: sanitized code-flow reference + run ID
```

Do not dump megabytes of raw SARIF into PR comments; give developers **rule, relevant rationale, fix pattern, and contact channel**—with zero secrets or raw HTTP sessions.

### 7.5. What Phase 1 must answer

1. **Which rules can auto-block** backed by sufficient sample testing?
2. Which rules need models of codebase wrappers/sanitizers?
3. How should duplicates group to avoid triple-blocking one bug?
4. Which repos lack owners or clear fix/appeal paths?
5. Which scans flake from environment, rate, session, or extraction faults?
6. What review/fix capacity and SLAs are realistic?
7. Which legacy issues carry urgent risk needing immediate action instead of waiting?

If these remain unanswered, jumping to hard blocks will trigger pushback over unresolved flaws.

### 7.6. Phase 1 exit criteria

**Illustrative criteria, not fixed rules:**

- Rules slated for blocking have positive/negative tests and reviewer agreement.
- Versioned baselines exist; backlogs hold owners and plans.
- PR annotations work cleanly with accurate links and zero secret leaks.
- Valid scan rates meet org thresholds measured on real runs.
- Appeal channels and response times match delivery cadence.
- Shadow-mode measurements exist: which PRs *would have blocked*, why, and how many overturned on review.
- Staffing/capacity exists to support blockers once enforcement starts.

**Advance on readiness, not calendars alone.** If dozens of shadow blocks overturn weekly due to FPs, fix rules/policies instead of forcing deadlines.

## 8. Phase 2 — Narrow blocking: new, clear findings

### 8.1. Choose a manageable "blocking slice"

Rather than blocking all severities, intersect strict conditions:

```text
candidate_block =
  scan_valid
  AND finding_is_new_or_risk_worsened
  AND finding_is_in_approved_blocking_category
  AND confidence_meets_policy_threshold
  AND target_is_owned_and_in_scope
  AND no_valid_exception
```

For example, block a **new server-side SQL injection path** with clear source→sink under a calibrated rule inside modified modules—without blocking a README edit over dozens of old warnings. **Scope can still widen** if a patch increases reachability or impact of a legacy finding.

### 8.2. Severity is not confidence

| Aspect | Question | Pitfall if collapsed |
| --- | --- | --- |
| **Severity/impact** | If real, how hard are assets and users hit? | "High" never guarantees an alert is true |
| **Confidence** | How strongly does evidence back the hypothesis? | "High confidence" never equals high impact |
| **Reachability** | What conditions reach the sink in the exact build? | Unknown runtime ≠ automatically safe |
| **Exploitability context** | Compensating controls, privileges, environment, preconditions? | Easy exploitation ≠ critical severity automatically |
| **Age** | New or legacy; past SLA? | Older bugs are not automatically benign |
| **Actionability** | Does the owner have a clear fix and test path? | Blocking without fix paths stalls PRs |

When policies reference CVSS, CWE, EPSS, or other scales, record **versions, applicability scope, and interpretation**; never treat scores as proof scanners were right or targets are reachable. Verified critical flaws may demand urgent incident blocking even when not "new."

### 8.3. Blocking "new code" never means abandoning legacy debt

A practical model is a **ratchet**: prevent new-finding count/severity from rising while burning down legacy debt on schedule. Works well with large baselines under clear rules:

- never suppress/drop rules to shrink baselines artificially;
- never exempt legacy findings made **more severe by new edits**;
- backlog items maintain owners/priorities and SLAs;
- escalation paths trigger if backlogs cross approved caps;
- periodic policy reviews widen blocking slices.

Example: a PR editing a response DTO need not block on an old SQL warning in an untouched module; yet if a PR wires an unauthenticated route into that old SQL helper, **risk worsened** and must be reviewed.

### 8.4. PR annotations must show fix paths and appeals

A helpful BLOCK message:

```text
Gate: BLOCK (stage=NARROW_ENFORCEMENT)
Finding: F-NEW-042
Rule: java/sql-query-concat
Reason: new tainted SQL text reaches JDBC execution sink
Location: service/report/ReportService.java (affected callsite)
Source revision: <full-commit-sha>
Confidence basis: tested rule + code-flow evidence
How to fix: bind SQL values; allowlist identifiers if dynamic
Safe retest: unit/integration + SAST rerun on fix commit
Appeal: owner/security reviewer; preserve audit rationale
```

Never post source secrets or session cookies in broad PR comments. For sensitive details, supply **restricted links** with minimal summaries.

### 8.5. When is human review needed before blocking?

Example rules:

- **High-confidence, tested rule + clear new source→sink:** Auto-block within approved slice, with appeal channel.
- **Ambiguous framework barrier or heuristic-only alert:** `NEEDS_REVIEW` with SLA; never claim proven exploit.
- **DAST alert with request evidence yet incomplete auth/fixtures:** `INCOMPLETE` or `NEEDS_REVIEW`, not confirmed vulnerability.
- **Known urgent confirmed issue:** Enforce blocking/incident rules regardless of phase.

**Never turn hard-to-verify alerts into false positives** just to clear PRs. Missing evidence is a real state needing an owner.

### 8.6. Phase 2 exit criteria

Monitor across org-selected release cycles:

- accurate vs. mistaken PR blocks per rule;
- time from block to fix or decision;
- overturned appeals and root causes;
- scanner validity and flakiness rates;
- backlog/SLA health and overdue exceptions;
- security team support capacity;
- effectiveness: did new blocking-slice findings drop without coverage shrinking?

Expand only when **signals are trustworthy, appeals work smoothly, and resolution latency is acceptable**. Never chase "0 blocked PRs" alone—that could mean rules stopped running.

## 9. Phase 3 — Expanding by risk, attack surface, and valid DAST

### 9.1. Tier services rather than forcing one gate on all

| Environment/service type | Traits | Expansion approach |
| --- | --- | --- |
| Sensitive-data APIs | AuthN/AuthZ, BOLA, PII | Role/tenant security regressions, gating verified findings |
| Browser web apps | DOM, templates, CSP, sessions | XSS/CSRF/browser checks with baselines |
| Admin services | High privileges, few users | Tight authz and config gates, per-role tests |
| Background jobs | No direct HTTP endpoints | SAST + integration/contract tests; skip pointless HTTP ZAP |
| Multi-version public APIs | Legacy routes and gateways | Route inventories, auth/retirement contract tests |
| Library-heavy services | Supply-chain and build risks | Dependency/source policies + build verification |

Never aim unrestricted active scanners at **every POST endpoint**. State-changing operations require synthetic fixtures, rollbacks/resets, rate limits, and owner-approved scopes.

### 9.2. Three-tier DAST testing

Incremental approach:

1. **Smoke/contract on every staging build:** Exact artifact, healthy app, auth canary, positive journey—not an active attack scan.
2. **Passive DAST and targeted safe checks on PR/release candidates:** ZAP inspects authenticated proxy traffic passively; limited probes on essential routes.
3. **Broader active checks on schedule/release within approved scope:** Dedicated windows, sandboxes/fixtures, stop policies, role/tenant coverage, postflight health.

Simple services may skip all three on every PR; make this **explicit policy**, never letting scanners run sporadically while dashboards show PASS.

### 9.3. DAST preflight as an independent technical gate

Example preflight checklist:

```text
Deployment identity: expected image digest = deployed digest
Approved host: orders.staging.example.test
Readiness: PASS, database fixture loaded
Auth canary: /api/me returns expected subject/role/tenant
Positive request: GET /api/orders/ORDER-A returns expected JSON
ZAP context/user: matching role and session
Target inventory: 12 planned route/method/role targets
Safe profile: selected passive + approved active jobs
Stop policy: app unhealthy, 429 rate, unexpected state changes
```

If `/api/me` hits `302 /login → 200 HTML` or `GET /api/orders/ORDER-A` returns 404 due to missing fixtures, you cannot claim "route tested for vulnerabilities." Record **AUTH_FAILURE/INVALID_BASELINE** and fix setup first; invalid scans must never pass via `0 alerts = secure`.

### 9.4. Coverage is a vector, not one percentage

Measure relevant dimensions:

```text
Coverage unit =
  (host + API version + method + normalized route
   + auth role/tenant + fixture state + security check)
```

With 12 planned targets where 9 passed auth/positive preflight and security checks, record **9/12 targets validly tested in plan**—never "75% secure." If the 3 missing targets sit on admin or password reset, priority is far higher than 3 low-sensitivity public routes.

Each expansion policy must define **coverage units, denominators, and critical journeys**. Never equate 1,000 homepage requests with full application authN/authZ testing.

### 9.5. Expanding blocking around security invariants

At higher maturity, gate not just on tool alerts but on **tested security invariants**:

- Alice reads ORDER-A; Bob/tenant B **cannot read** ORDER-A.
- Valid state-changing POST succeeds with CSRF token; missing/bad token mutates nothing.
- Mock reset URLs build from canonical origins, never untrusted Host headers.
- Retired APIs reject all routes/methods per retirement policy.
- Servers apply context-appropriate output encoding in tested browser flows.
- Security headers, cookie flags, and CORS policies verified at approved ingress.

These **oracle-backed regression tests** are often far more reliable than generic heuristic alerts. SAST/DAST still catch unanticipated paths; never drop exploratory scanning just because unit tests exist.

### 9.6. Scaling without flooding reviewers

Each expansion adds **one slice** at a time:

1. one rule/category group with reviewed precision;
2. one service group with supportive owners and reliable fixtures;
3. one critical route group with DAST canaries and measured coverage;
4. one backlog/SLA rule backed by remediation capacity;
5. one updated exception or verified-fix policy.

Measure impact and support capacity **before adding the next slice**. If expansion raises false blocks or invalid scans, pause and repair tooling instead of silently deleting controls.

## 10. Phase 4 — Continuous policy maintenance and tuning

### 10.1. Versioned policies and controlled edits

A single gate edit can impact dozens of repos. Require:

- policy ID/version and approver;
- changelog: new rules, new thresholds, exemptions, coverage mandates;
- **shadow impact analysis** of proposed policy on recent runs;
- pilot/canary group before global rollout;
- effective date and policy rollback plan;
- restricted edit access for rules/thresholds/allowlists;
- post-release tracking: blocks, appeals, fix times, coverage, audit gaps.

Never allow contributors to edit `security-gate.yml` inside their own PR to waive blocks. Policy edits need independent review authority and history.

### 10.2. Scanner and rule drift can invalidate old thresholds

Updating Semgrep rulesets or CodeQL query packs can raise alert counts because **more paths are detected**, not because code degraded. Updating ZAP/add-ons alters crawling/alert logic. Handle via:

1. Controlled comparison runs on authorized revisions/fixtures.
2. Comparing **findings and coverage** under old vs. new packs.
3. Separating code-change findings from detector-change findings.
4. Checking known FPs, FNs, and policy coverage.
5. Publishing effective versions, expected impact, and appeal steps.
6. Avoiding immediate blanket PR blocks over uncalibrated rule bumps.

A rule update may expose critical bugs needing quick action; "from rule drift" explains origin, **never proving all new findings are false**.

### 10.3. Policy rollback ≠ security-fix rollback

If a gate causes severe disruption, you may temporarily roll **a new rule or threshold** back to time-bound WARN, provided you:

- log exact timestamp, owner, and re-enable criteria;
- keep scanning and capturing raw evidence;
- keep handling verified dangerous findings separately;
- never delete events/alerts to make dashboards green;
- move the rule back into calibration suites before re-enforcing.

Rolling back policy does not remove bugs from source. Conversely, rolling back an application deployment can reintroduce flawed code even if the patch PR passed its gate; monitor **actual serving artifacts** and reopen findings when relevant.

### 10.4. Governance of exceptions and suppressions

Suppression suits detector FPs when **narrow, evidenced, and re-reviewed** on rule/framework edits. Accepted-risk exceptions are fundamentally different: findings are **confirmed present** yet accepted under authority, scope, expiry, and compensating controls.

Never share one `ignore=true` flag across:

- evidenced false positives;
- known unfixed backlog;
- accepted risk;
- not applicable;
- invalid/untested scans.

Each state means something distinct; merging them blinds the gate to "no evidence," "inapplicable," and "approved risk."

### 10.5. What makes continuous governance genuinely valuable?

A mature program does not mean **every pipeline is always green**. It is a program where:

- blocks carry clear reasons and fast remediation paths;
- tools run reliably, **never reporting PASS when incomplete**;
- findings hold owners and decision histories;
- high-risk regressions are stopped pre-release per policy;
- backlogs genuinely decline backed by verified fixes;
- DAST stays in scope with zero uncontrolled side effects;
- exceptions/suppressions never linger forever;
- teams evolve controls alongside architecture and risk shifts.

## 11. Modeling gate policies with data and code

### 11.1. Separate policy configs from scanner reports

Policy-as-code should be **versioned, approved configuration**, not ad-hoc text-filtering scripts. **Illustrative internal schema YAML** below—not a native Semgrep/CodeQL/ZAP or vendor standard:

```yaml
schema_version: "phased-quality-gate-v1"
policy_id: "orders-api-security-gate"
policy_version: "v2-demo"
stage: "NARROW_ENFORCEMENT"
scope:
  services: ["orders-api"]
  source_branches: ["main", "release/*"]
  environments: ["pull-request", "staging"]
required_evidence:
  sast:
    semgrep: true
    codeql: true
    require_complete_analysis: true
    require_matching_source_commit: true
  dast:
    required_on: ["staging-release-candidate"]
    require_deployed_digest: true
    require_auth_canary_for_protected_routes: true
    require_target_coverage_ref: true
blocking:
  new_findings_only: true
  categories:
    - "SQL_INJECTION"
    - "COMMAND_INJECTION"
    - "BROKEN_OBJECT_AUTHORIZATION"
  minimum_confidence: "POLICY_APPROVED_HIGH"
  include_confirmed_risk_worsening: true
exceptions:
  trusted_approval_source: "security-decisions-service"
  require_scope: true
  require_expiry: true
  require_reason: true
failure_handling:
  invalid_required_scan: "INCOMPLETE"
  missing_evidence: "INCOMPLETE"
  unauthorized_dast_target: "BLOCK"
  redaction_failure: "BLOCK"
reporting:
  preserve_raw: true
  emit_proposed_decision: true
  include_policy_version: true
```

Enums, fields, and values are lesson-defined; real deployments need **schema validators** and exact scanner mappings. Never assume `minimum_confidence` exists natively in tools, and never let developers inject `POLICY_APPROVED_HIGH` into raw outputs to clear gates.

### 11.2. Two policy layers: run validity and finding evaluation

```text
if target_is_unauthorized:
    return BLOCK("out-of-scope target")

if required_scanner_missing_or_invalid:
    return INCOMPLETE("scan/coverage cannot be trusted")

if raw_artifacts_cannot_be_secured:
    return BLOCK_OR_INCOMPLETE("evidence/data-handling failure")

if confirmed_urgent_incident_condition:
    return BLOCK("urgent policy rule")

blocking_candidates = findings.filter(
    is_new_or_risk_worsened
    AND in_enforced_category
    AND confidence_or_review_meets_policy
    AND not_covered_by_valid_exception
)

if blocking_candidates not empty:
    return BLOCK("new blocking findings", refs=blocking_candidates)

if stage in ["OBSERVE", "ADVISORY"]:
    return WARN("observations recorded; no finding blocking at this stage")

return PASS("all required conditions met within tested scope")
```

This pseudocode explains **evaluation order**. Real systems handle multiple scanners, environments, waivers, non-applicable logic, and decision event storage. `INCOMPLETE` must **never be consumed as PASS** by promotion workflows, regardless of platform exit codes.

### 11.3. Separating finding-level from build-level decisions

A logical finding might be classified:

```text
Finding F-017:
  classification: CONFIRMED
  first_seen: commit C1
  affected_sink: SQL execution
  priority: HIGH
  owner: reports-team
  exception: NONE

Build C2:
  finding_delta: UNCHANGED
  policy: block NEW critical/high in changed code
  decision: may be WARN for this finding
  backlog: still OPEN with remediation plan
```

Never mistake build C2's `WARN` for **accepted risk** or fixed. It is merely a **conditional gate decision on that specific action**, while the finding stays open under SLAs and can block stricter release gates.

### 11.4. Inputs that may be untrusted

Policy engines must recognize PR-controllable inputs:

- source code, suppression comments, configs on PR branches;
- raw SARIF/JSON or custom scripts generated by PR code;
- test reports containing mock fixtures or spoofed output;
- commit/build metadata and runner permissions supplied by CI control planes;
- reviewer verdicts and risk acceptances from authenticated workflows.

If PR branches can edit status scripts and gate thresholds while running with publisher secrets, gates easily break. Isolate **untrusted build/scan**, **trusted result validation**, **policy/approval sources**, and **release actions** by risk.

### 11.5. Decisions need reason codes

```json
{
  "run_id": "gate-run-demo-042",
  "policy_version": "v2-demo",
  "policy_stage": "NARROW_ENFORCEMENT",
  "proposed_decision": "BLOCK",
  "enforced_decision": "BLOCK",
  "reason_codes": [
    "NEW_CONFIRMED_SQL_INJECTION"
  ],
  "finding_refs": ["F-NEW-042"],
  "analysis_validity": "VALID",
  "coverage_ref": "coverage-demo-042",
  "required_owner_action": "FIX_OR_APPROVED_EXCEPTION",
  "evaluated_at_utc": "2026-12-07T03:15:00Z"
}
```

On `INCOMPLETE`, emit codes like `CODEQL_EXTRACTION_FAILED`, `ZAP_AUTH_CANARY_FAILED`, `TARGET_BUILD_MISMATCH`, or `EVIDENCE_UPLOAD_FAILED`. These tell dashboards **who acts next** instead of labeling everything a "vulnerability."

## 12. Designing CI/CD lanes with distinct blocking authority

### 12.1. Never force every scanner into the same checkpoint

| Lane | Trigger | Checks | Phase-appropriate gate |
| --- | --- | --- | --- |
| **Developer local / pre-commit** | Dev-initiated | Fast Semgrep rules, unit security tests | Usually advisory for early fixes |
| **PR** | Push/PR update | Semgrep + CodeQL (or supported slice), changed-code checks | WARN → block narrow new findings |
| **Merge/main** | Approved commit | Full planned SAST modules, build artifacts, integration tests | Block regressions and incomplete scans |
| **Staging release candidate** | Exact-digest deploy | Auth/health canaries, scoped ZAP passive/active, business assertions | Block critical behaviors and coverage gaps per policy |
| **Scheduled comprehensive** | Approved cadence | Broader rulesets, roles, API versions, wider DAST | Populate findings/backlog; escalate overdue risks |
| **Production promotion** | Release decision | Verify artifacts, evidence, approvals across lanes | Promote only when policy satisfied; no active attack scans |

Not every team can run full CodeQL on every PR. Combine **fast PR gates + full protected-branch/release gates**, keeping required placements explicit. A "scheduled" check not yet due **differs** from a failed check marked complete.

### 12.2. Job DAG preserving reports on scanner failures

```mermaid
flowchart TD
    PR[PR / build revision] --> S[Semgrep job]
    PR --> Q[CodeQL extraction + analyze]
    PR --> B[Build artifact]
    B --> ST[Deploy staging]
    ST --> PRE[Health/auth/fixture preflight]
    PRE --> Z[Approved ZAP checks]
    S --> COL[Collector + validity evaluation]
    Q --> COL
    Z --> COL
    COL --> POL[Trusted policy engine + evidence refs]
    POL --> DEC{Gate decision}
    DEC -->|PASS| OK[Allow next action]
    DEC -->|WARN| W[Advisory / owner action]
    DEC -->|BLOCK| NO[Block action]
    DEC -->|INCOMPLETE| INC[Hold and repair scan setup]
```

Edges into the collector pass **data/diagnostics**, never promising failed jobs emit complete outputs. Configure `always-run/finally/needs` carefully, backed by an observer catching runners killed before writing files.

### 12.3. Script capturing Semgrep status without deciding policy

```bash
#!/usr/bin/env bash
set -euo pipefail

mkdir -p evidence/raw-restricted evidence/status

if semgrep scan \
    --config .semgrep/security.yml \
    --json --output evidence/raw-restricted/semgrep.raw.json . \
    > evidence/raw-restricted/semgrep.stdout.log \
    2> evidence/raw-restricted/semgrep.stderr.log; then
  scan_rc=0
else
  scan_rc=$?
fi

printf '{"scanner":"semgrep","exit_code":%d}\n' "$scan_rc" \
  > evidence/status/semgrep-exec.json

# Collector reads exit + JSON + rule/config/parse coverage;
# never treat exit code 0 as a policy pass.
exit "$scan_rc"
```

**Technical example preserving exit status only**, not a full production runner. Exit codes for findings vs. setup faults vary across versions/flags. Test your pinned Semgrep build in pipelines rather than assuming `0 = zero detections`. Collectors/validators must run **even when this script fails**, while the final gate evaluates data independently.

### 12.4. GitHub Actions example: shadow vs. enforced stage

```yaml
# Illustrative skeleton; omits real artifact collectors and policy scripts.
name: Phased security gate demo
on:
  workflow_dispatch:

permissions:
  contents: read

jobs:
  sast-observation:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4

      # Assumes reviewed tools and rulepacks are installed.
      - name: Run scanner but preserve original outcome
        id: sast
        continue-on-error: true
        run: ./ci/run-pinned-sast.sh

      - name: Collect scanner evidence and evaluate proposed decision
        if: always()
        env:
          SAST_OUTCOME: ${{ steps.sast.outcome }}
          SOURCE_SHA: ${{ github.sha }}
        run: |
          # Placeholder: invoke trusted collector and policy evaluator.
          echo "Collect restricted evidence + read original scanner status"

      - name: Enforce evaluated policy
        if: always()
        run: |
          # Placeholder: production must inspect signed/validated
          # policy-decision and exit nonzero on BLOCK or INCOMPLETE per policy.
          echo "Never treat advisory step success as gate success"
```

Notes:

- `continue-on-error: true` serves solely to **keep diagnostic collection running**; in GitHub Actions, original `outcome` and `conclusion` differ. Final gates inspect original statuses and validators, never overall job greenness.
- `if: always()` cannot guarantee execution if a runner dies suddenly. Maintain observers/TTLs and `UNKNOWN/CANCELLED` states.
- `actions/checkout@v4` is shorthand; real pipelines pin/review third-party actions under supply-chain policy with least privilege.
- Never upload raw ZAP sessions/HARs into broad PR artifacts. Enforce restricted evidence storage.
- `echo` lines are **placeholders**; copying this snippet provides zero real security enforcement.

### 12.5. Separating "shadow policy" from "enforced policy"

Policy evaluators can emit both concurrently:

```json
{
  "policy_stage": "OBSERVE",
  "would_block": true,
  "proposed_decision": "BLOCK",
  "enforced_decision": "WARN",
  "reason": "new high-risk finding, calibration not complete",
  "owner": "security-triage"
}
```

When promoting phases, update only the **approved policy version** and enforcement mode—never mutate raw scanner reports. Before promoting, measure from shadow logs **how many PRs would block, precision, reviewer workload, and fix times**.

### 12.6. Release gates must bind to the exact tested build

If a PR gate passed on commit `C_fix` while staging release candidate runs image `D_old`, promotion cannot cite `C_fix` as DAST proof for the new build. Maintain an evidence chain:

```text
source commit C_fix
  → trusted build ID and immutable image digest D_fix
  → verified staging deployment D_fix
  → valid auth/fixture/ZAP scan for D_fix
  → policy decision for release candidate D_fix
```

Rolling deployments with multiple replicas may require rollout-controller evidence, image digest inventories, or trace IDs; a single HTTP response build marker **does not prove the whole fleet matches**.

## 13. Triage, appeal, and exception workflows keep gates workable

### 13.1. Fast scanners alone are not enough

Developer wait times stem more from **unclear decision makers, unclear FP proof steps, and unclear exception authority** than Semgrep runtime. Standardize:

1. Scanner alerts and pipeline attaches metadata/run ID.
2. Policy tags new/backlog/unknown with risk and confidence.
3. Developers receive explanations and remediation patterns, not bare scores.
4. Reviewers hold access to needed raw/derived evidence and code.
5. Verdicts record status, rationale, scope, reviewer, and timestamp.
6. Fixes trigger retests on exact commit/build and oracle.
7. False positives store evidence refuting the **specific hypothesis**.
8. Accepted risks require authorized approvers, scopes, compensating controls, and expiries.

Avoid requiring approval meetings on every low-confidence info alert. Automate routing and annotations so humans focus on hard decisions.

### 13.2. Evidenced triage template

```text
Finding ID:
Tool/rule ID, version and raw reference:
Source/sink or HTTP endpoint and parameter:
Source commit / deployed build:
Security hypothesis:
Valid positive control / negative control:
Relevant barrier and implementation evidence:
Confidence (tool vs reviewer separately):
Potential impact and business context:
Classification: CONFIRMED / FALSE_POSITIVE / NEEDS_REVIEW
Decision: FIX / EXCEPTION / NOT_APPLICABLE / RETEST
Owner, reviewer and timestamp UTC:
Exception scope/approver/expiry (if applicable):
New tests and retest run ID:
```

A **false positive** must prove why untrusted data never reaches the dangerous sink or was safely neutralized; "ZAP didn't alert" never disproves CodeQL if ZAP never reached the route. A **false negative** is grounded only when a proven flaw goes unreported by a detector expected to catch it; unreached paths are **incomplete coverage**, not flaw-specific false negatives.

### 13.3. Exceptions must be narrower than findings, never covering whole rules

An accepted-risk record might describe:

```yaml
exception_id: "risk-demo-021"
finding_id: "F-LEGACY-007"
service: "orders-api"
affected_builds: ["release-demo-2026-12"]
allowed_action: "staging-release-review"
approved_by: "<authorized-risk-owner-reference>"
approved_at_utc: "2026-12-07T05:00:00Z"
expires_at_utc: "<approved-expiry>"
rationale_ref: "<risk-analysis-and-compensating-control>"
next_review_ref: "<scheduled-review-id>"
```

This template holds **no real approval**. Never let contributors commit YAML in a PR expecting gates to treat `approved_by` as proof. Approvals come from **trusted workflows** verifying identities/roles with audit trails. When expiries hit or scopes/builds shift, re-review.

### 13.4. Technical suppressions differ from accepted risks

| Case | Nature | Conditions |
| --- | --- | --- |
| False-positive suppression | Refutes detector hypothesis at exact path | Test/code evidence, rule/version, reviewer |
| Not applicable | Rule irrelevant to design/asset class | Scope/architecture and rationale |
| Accepted risk | Real flaw accepted conditionally | Risk owner, impact, expiry, compensating control |
| Temporary pending review | Insufficient evidence to conclude | Owner, investigation deadline, never mark PASS |
| Scope exclusion | Intentionally omitting defined scope | Reason/owner, coverage gap, alternative checks |

Inline `# nosemgrep` comments can serve narrow suppressions under **policies governing authors, rationales, rule IDs, and reviews**. Never scatter module-wide inline suppressions or `codeql.exclude` indiscriminately to inflate green CI.

### 13.5. Appeals must never become infinite bypasses

When developers contest a blocker, provide:

- a clear queue/reviewer group;
- minimum evidence rules and response SLAs aligned with priority;
- temporary owned `NEEDS_REVIEW` tracking;
- only authorized approvers altering verdicts or issuing exceptions;
- audit history of overturned decisions;
- appeal-overturn tracking to improve rules/policies.

Never let developers set `false_positive=true` in a PR file and have CI trust it immediately. Equally, never reject appeals reflexively: fixing FPs is **essential noise reduction** for adoption.

## 14. Fail-safe rules and cases unsuitable for "warn only"

### 14.1. Non-negotiables even during observation phases

Phased rollouts govern **policy findings**, never waiving core safety invariants:

| Scenario | Why immediate action is needed? | Action |
| --- | --- | --- |
| DAST pointed at out-of-scope host | Scope breach / impact risk | **Do not run**; fix plan/network controls |
| CI leaks session tokens into public artifacts | Data exposure | Isolate, rotate as needed, trigger incident |
| Required scanner failed yet CI reports PASS | Dishonest evidence | INCOMPLETE/BLOCK to fix pipeline |
| Stale CodeQL DB used as fix proof | Wrong analysis target | Invalidate run and rerun exact revision |
| ZAP runs active while app unhealthy | Operational outage risk | Stop per policy, postflight |
| Urgent confirmed critical finding | Unacceptable risk | Incident/emergency gate per authority |
| Expired risk exception still bypassing gate | Governance breach | Block/re-review per policy |

Data-safety errors and app bugs need not share status codes. What matters is the system **neither proceeds dangerously nor emits false conclusions**.

### 14.2. Fail closed on decisions while collecting diagnostics safely

If Semgrep fails to parse configs, policy engines return `INCOMPLETE` while still safely capturing stderr and metadata **inside protected storage** for debugging. "Fail closed" does not mean "collect zero diagnostics." Likewise, if ZAP auth canaries fail, **halt session-dependent active checks** yet still record health, canary outcomes, and coverage gaps.

Killed runners may not finish collectors. Use control-plane job observers marking `CANCELLED/UNKNOWN` and TTLs on fixtures/sessions; never promise `finally` executes on power or network loss.

### 14.3. Balancing availability with safety

Overly rigid policies risk **release availability regressions**, especially during third-party scanner outages. Design:

- independent check layers: PR SAST, integration tests, staging DAST;
- bounded retries for transient network/time faults, never infinite active-scan retries;
- governed degraded modes with approvals and evidence when tools go down and zero new findings exist;
- deadlines and criteria restoring normal policy;
- controlled emergency releases separate from casual gate skipping.

**Emergency exceptions must never mask release edits**: log owner/approver, scope, risks, compensating controls, and re-evaluation time. Confirmed urgent security flaws may still halt releases even when scanners are down.

### 14.4. Never fabricate "100% repos gated" metrics

A repo having a `security-scan` job that skips modules **does not count as covered**. Running guest-only ZAP on an API app full of protected routes is not valid "DAST enabled." Measuring **valid scans and tested security invariants** beats counting green checkmarks across repos.

## 15. Operational metrics: noise, signal quality, and throughput

No single metric proves gate success. Track **security gains**, **disruption costs**, and **measurement reliability**.

### 15.1. Reliability and coverage metrics

| Metric | Meaningful measure | Misinterpretation |
| --- | --- | --- |
| **Scan completion** | Runs completing per plan / expected runs | Reading process exit code alone |
| **Valid SAST scope** | Modules/files/languages analyzed on right source + ruleset / planned | Counting `SARIF results=[]` as 100% |
| **Valid DAST targets** | Route/method/role/fixture/checks passing positive/auth/health / planned | Counting raw HTTP requests |
| **Target revision agreement** | Runs with verified commit/image / runs needing verification | Showing branch names alone |
| **Evidence capture** | Runs with valid raw/status/manifests stored under right ACLs / expected | Checking upload succeeded alone |
| **Flaky check rate** | Same revision/scope flipping verdicts with no meaningful edit | Treating every alert delta as new code |
| **Secret handling failures** | Data leaks / classification breaches per period, handled separately | Under-reporting incidents to boost KPIs |

Watch **constant yardsticks and excluded cases**. Dropping failed scans from denominators inflates "validity rates" artificially.

### 15.2. Signal and triage metrics

| Metric | Meaning | KPI caution |
| --- | --- | --- |
| **Sampled precision** | Confirmed / reviewed findings in specific rule group | Unrepresentative samples skew conclusions |
| **Per-rule FP rate** | Evidenced FPs / decided findings | Never equate tool-native "confidence" with reviewer verdicts |
| **Duplicate ratio** | Raw alerts validly grouped by cause | Never force-merge independent paths |
| **Time-to-triage** | Alert creation to owned decision | Rushing "false positive" tags to look fast |
| **Time-to-fix/verify** | Confirmed to verified fixed on exact artifact | "Merged" ≠ verified |
| **Overturned blocks** | Blocking decisions overturned on appeal / reviewed blocks | Diagnose rule, policy, or evidence flaws |
| **Backlog age by risk** | Open findings by risk tier and SLA | Never average across severities |
| **Expired exceptions** | Overdue waivers unreviewed | Never purge history to show 0 |

High-FP rules may need **narrower scope, sanitizer models, severity shifts, or WARN mode**. Yet if they catch rare critical hazards, dropping them requires weighing **impact and alternate tests**, not precision alone.

### 15.3. Developer experience metrics

- median and high-percentile **PR gate latency**;
- PRs blocked by real bugs vs. scanner failures;
- developer wait time for reviewers or exception approvals;
- share of fixes completed cleanly on the first PR;
- reruns caused by flaky tools or DAST auth setups;
- feedback on gate messages: do they pinpoint rules, sinks, and fix paths?;
- manual override rates and reasons.

Slow gates call for **fast/slow lanes** or better caching—never stripping checks. Overloaded security teams call for prioritizing high-evidence rules and improving workflows/sampling rather than requiring manual sign-off on every alert.

### 15.4. Pilot KPI example with denominators

Illustrative pilot period:

```text
PRs in scope: 80
Planned SAST runs: 80
Valid SAST runs: 76  => 95% valid (not "95% secure")

Proposed new-code blockers: 24
Reviewed blockers: 20
Confirmed actionable: 17
False positives: 3
Pending review: 4

Valid DAST staging target checks: 45 / 60 planned
  Coverage = 75% of planned targets, NOT 75% secure
  Missing = 15 (auth/fixture)

Median time to resolve a confirmed PR blocker: 1 business day
Approved exceptions: 2, each with owner and expiry
```

Among 20 reviewed blockers, 17/20 is confirmed rate **within reviewer-decided samples**, not universal precision across all rules/apps. Surface the 4 pending reviews separately. 15 missing DAST targets do not vanish under high request counts.

### 15.5. Data-driven expansion triggers

Team decision table:

| Signal | When healthy | When degrading |
| --- | --- | --- |
| Enforced rule false blocks | Keep blocking, add sibling rules | Demote new rule to WARN; improve models/tests |
| SAST validity | Expand module scope under control | Fix extraction/parsers first |
| DAST canary + fixture validity | Add routes/roles and scoped checks | Halt active-check expansion |
| Reviewer time-to-triage | Grow enforcement slice | Streamline workflow or add capacity |
| Backlog risk by age | Widen scope or tighten SLAs | Escalate risk/owners; never mask baseline |
| Developer appeal overturns | Rules/policies trustworthy | Fix messaging/matching logic |

Numeric percentage/hour thresholds depend on real org measurements and risks. No universal "<5% false positives" rule fits all systems; **distributions across rules, assets, and environments** matter more than global averages.

## 16. Controlled rollout example across a multi-service team

### 16.1. Hypothetical context and scope

A team owns three lab services:

| Service | Traits | Initial state |
| --- | --- | --- |
| **orders-api** | Spring Boot, mock users/tenants/orders | Semgrep/CodeQL running; staging ZAP has auth canary |
| **admin-web** | Browser frontend and test admin forms | JS SAST and browser flows; missing admin-role tests |
| **report-worker** | Scheduled job, no direct HTTP exposure | SAST and integration tests; HTTP ZAP N/A |

Names are examples. Rather than forcing identical scanner matrices onto every service, ensure **each service justifies its techniques** under consistent evidence standards.

### 16.2. Wave A — Observe and classify

During an initial cycle:

1. Run Semgrep/CodeQL on target modules recording versions/policies.
2. Run ZAP smoke on staging for `orders-api` and `admin-web` with valid sessions; **skip active scans where roles/fixtures lack**.
3. Group duplicate alerts, establish baselines, classify by source→sink.
4. Review stratified samples per rule/category; measure FPs, appeals, fix times.
5. Store run IDs, access-controlled raw reports, coverage, and shadow verdicts.
6. Assign owners/priorities/SLAs to legacy debt.

If `admin-web` lacks admin-role fixtures, record **COVERAGE_INCOMPLETE**, never "ZAP PASS" from guest pages alone. `report-worker` records **HTTP DAST NOT_APPLICABLE** with an alternative integration test plan—never "DAST 100%."

### 16.3. Wave B — Narrow actionable blocking

Select:

- `orders-api`: new SQL source→sink, A/B-proven BOLA risks, safely classified real secrets;
- `admin-web`: clear XSS sinks where rules match calibrated framework and browser oracles;
- `report-worker`: new hazardous process/SQL sinks, job integration tests, no HTTP ZAP required.

Insufficiently evidenced findings enter `NEEDS_REVIEW` with assigned reviewers. Branch bugs missed by older scanners rely on **code review and oracle tests** rather than waiting on rules.

### 16.4. Wave C — Expanding to release candidates

Once pipelines stabilize:

```text
orders-api:
  PR: SAST + new high-confidence security invariants
  Staging: deployment digest + auth A/B + approved ZAP
  Release: block confirmed policy violations / incomplete critical routes

admin-web:
  PR: static DOM/template checks + component tests
  Staging: browser sessions, output context, and CSP checks
  Release: require validated admin-role journeys or approved gap

report-worker:
  PR: Semgrep/CodeQL + command/query unit/integration assertions
  Staging: scheduled job test with synthetic data and cleanup
  Release: code/test evidence gate; HTTP ZAP N/A by design
```

Each lane stores evidence bound to **exact commits or deployed artifacts**, policy versions, and untested gaps. Release gates differ from PR gates because they carry **richer runtime evidence and real user impact**.

### 16.5. Wave D — Post-rollout review

End of cycle, look past "how many green PRs." Ask:

1. Did new confirmed high-risk findings decrease?
2. Is legacy high-risk backlog closing per SLAs or merely rotting in baselines?
3. Which rules need FP tuning?
4. Are CodeQL extraction, Semgrep parsing, and ZAP auth canaries stable?
5. Does DAST cover promised API versions/roles/tenants?
6. Are exceptions/suppressions expiring cleanly?
7. Do developers get clear messages and usable appeal channels?
8. Did any release promote when `INCOMPLETE` was misread as PASS?

If #8 is yes, prioritize **fixing the gating engine and CI behavior** before piling on rules; adding alerts cannot protect if check conclusions are untrustworthy.

### 16.6. Sample phase transition record

```markdown
# Stage Transition Record — demo

Policy: phased-gates-v1 → phased-gates-v2
Scope: orders-api, main branch, staging release lane
Previous mode: WARN for new SQL-injection candidates
New mode: BLOCK for validated high-confidence new SQL sinks
Calibration runs: <run-ids>
Reviewed candidates / FP / unresolved: <actual-counts>
Tool/rule versions and coverage: <references>
Developer impact and appeal support: <measurement>
Backlog ownership and remediation plan: <reference>
Exception/rollback criteria: <documented-policy>
Effective date and approver: <authorized-record>
Post-change review point: <calendar/review-reference>
```

This is a **record template**: never sign real approvals with placeholders. If rolling a rule back to WARN, create a **new transition event** with rationale rather than deleting the blocking history.

## 17. Practice exercises with answers

All exercises assume authorized lab apps, accounts, and data. Answers must state **applicable phase, evidence type, gate status, and next step**—never generic "green CI."

### Exercise 1 — Blocking all alerts on a large legacy codebase

Repo holds 260 legacy Semgrep alerts: 40 reviewed, 12 refuted with evidence, 9 sharing one root cause. Lead proposes "block merge on any alert."

**Answer:** No basis to turn this on immediately. Build a **valid baseline**, classify backlog with owners/SLAs, deduplicate root causes, calibrate rules, and run **WARN/shadow**. Block **new confirmed/high-confidence findings** first. Urgent verified issues follow risk policy immediately rather than waiting out phases.

### Exercise 2 — New rule spikes alert counts

Semgrep rulepack upgraded. Zero source changes in a service, yet findings jump from 10 to 34; developers blocked by `alerts_after > alerts_before`.

**Answer:** Likely **detector/ruleset drift**, not 24 newly introduced vulnerabilities. Record rulepack versions, run same-source/ruleset comparisons if needed, triage new detections, and update baseline/policy with approval. Rule-update findings **can still be real** and need work—never auto-suppress all of them.

### Exercise 3 — CodeQL failed to extract a module

CodeQL returns SARIF `results: []`, yet database creation logs note Java module `payments` never extracted. Gate passed citing "0 results."

**Answer:** **ANALYSIS_INCOMPLETE** for planned scope. Fix build/extraction, capture provenance, and rerun. Never declare modules clean from empty SARIF; incomplete states must block PASS even during findings-WARN phases.

### Exercise 4 — ZAP shows 0 alerts while hitting only login

Staging requires login. ZAP reports 0 alerts and one 200 status, yet Content-Type is login HTML, `/api/me` failed subject/role checks, and 8 protected routes stayed unvisited.

**Answer:** **AUTH_FAILURE/COVERAGE_INCOMPLETE**, not DAST PASS. Fix Context/users/sessions, seed fixtures, and pass auth canaries before targeted scans; halt pointless active scans meanwhile. Record unvisited routes and owners.

### Exercise 5 — New SQL flaw in PR alongside large legacy baseline

PR adds an endpoint concatenating keyword directly into SQL text at a sink, confirmed by calibrated rule and code review. Repo holds 60 unrelated legacy warnings.

**Answer:** In **NARROW_ENFORCEMENT**, block the PR on the **new, strongly evidenced blocking-category finding**, not the 60 old warnings. Provide parameter-binding/test guidance. Legacy backlog keeps its owners/SLAs rather than being deleted or waived.

### Exercise 6 — High severity, low confidence finding

CodeQL traces input to an SQL helper named `safeQuery` nobody inspected yet; ZAP lacked sessions to hit the route.

**Answer:** Neither confirmed nor false positive. Mark **NEEDS_REVIEW**, inspect the helper/driver and code flow, add runtime fixtures if appropriate. Predicted severity never replaces confidence; function names like `safeQuery` never prove safety.

### Exercise 7 — Legacy finding suddenly becomes easier to reach

Raw SQL concatenation in the baseline was previously admin-only internally. A new PR exposes a public route calling that helper without proper authorization.

**Answer:** Even if rule IDs match the baseline, **risk/reachability rose** from the new edit. Policy must flag `RISK_WORSENED` and potentially block per threshold rather than exempting it as "not new."

### Exercise 8 — Developer commits self-written accepted risk file

PR adds `security-exceptions.yml` with `approved: true` written by the developer to waive a new finding, lacking verified approver ID or expiry.

**Answer:** **Not a valid risk acceptance.** Approvals must come from trusted workflows with authorized signers, scope, impact, compensating controls, rationale, and expiry. Gates never trust self-declared PR flags.

### Exercise 9 — Scanner times out yet CI stays green

Job sets `continue-on-error: true` on Semgrep; scanner times out. Downstream job checks overall status and writes "security checks passed."

**Answer:** **Fail-open bug.** Running collectors is right, provided you preserve **original outcome/exit status**, mark `INCOMPLETE`, and deny final gate PASS. Timeouts/cancellations also need observers when runners die before writing statuses.

### Exercise 10 — Should an 80% false-positive rule be disabled?

Out of 10 reviewed alerts on a rule, 8 are FPs from unmodeled wrappers. Yet the rule caught two genuine dangerous command-execution paths in high-privilege services.

**Answer:** Never disable unconditionally. Demote rule temporarily to **time-bound WARN, narrow patterns, add wrapper models/test fixtures, or mandate manual review on privileged paths**. Keep real findings and compensating controls. Judge by **security value and noise-cutting potential** per rule/scope, not raw FP ratios alone.

### Exercise 11 — DAST flags policy-compliant behavior

ZAP flags a cross-origin redirect from app to staging IdP. Owner confirms it is a registered redirect URI with active state/PKCE and allowlist; off-allowlist tests reject properly.

**Answer:** Likely **false positive for open redirect**, if evidence confirms allowed targets and no arbitrary client override. Log rule/request, registry/callback proof, reviewer, and scope; never disable all redirect rules. Cross-origin alone is not a flaw.

### Exercise 12 — 100% coverage claimed from 1,000 requests

ZAP sent 1,000 GETs to the homepage. Ten authenticated mutating API routes with fixtures saw zero traffic. Dashboard reports "100% DAST coverage."

**Answer:** Wrong denominator unit. Measure planned **host/version/method/route/role/fixture/check**; those protected routes are `NOT_TESTED`. Add targeted tests with data sandboxes and stop policies or explicit exclusions—never equate request counts with coverage.

### Exercise 13 — Worker lacks HTTP endpoints

A queue-consuming batch job has zero web ingress. Blanket org policy demands "ZAP scan must pass," blocking release.

**Answer:** Confirm architecture and record approved **HTTP DAST NOT_APPLICABLE**, substituting SAST, unit/integration tests on SQL/process/file sinks, and queue permission checks. Never force meaningless HTTP ZAP for theater, nor leave workers untested.

### Exercise 14 — Shadow mode yields hundreds of proposed blockers

In a 100-PR pilot, proposed policy would block 70 PRs, where reviewers confirmed 45 were FPs or duplicates.

**Answer:** **Not ready for blanket enforcement.** Analyze by rule/framework, fix matching/deduplication, sharpen evidence, and re-measure. Optionally enforce a tiny high-precision slice first while keeping the rest in WARN. Track shadow metrics against clear denominators.

### Exercise 15 — Open legacy finding unrelated to PR

A legacy XSS sits on an old page tracked by its owner within an approved deadline. This PR updates documentation translations only without touching the XSS path. Phase 2 policy blocks new findings in the blocking slice.

**Answer:** The PR **need not be blocked by this legacy finding** barring separate release/emergency policies; the finding remains OPEN with owner/SLA. Never drop it from summaries or mark it accepted risk just because the PR passed.

### Exercise 16 — Expired exception

An accepted-risk exception expired yesterday, yet the policy engine reads `approved=true` without checking timestamps.

**Answer:** Governance bug in the gate. Expired exceptions must be **reviewed/rejected** per policy, emitting `EXCEPTION_EXPIRED`, owner/approver, and fix/mitigation plan. Never treat past approvals as permanent exemptions.

### Exercise 17 — Single finding reported by three tools

Semgrep flags concatenated SQL input; CodeQL traces dataflow to the same sink; ZAP alerts on an endpoint calling that helper.

**Answer:** Potentially **one logical finding backed by three evidence sources**, once reviewers verify identical root cause/build/sink. Do not blindly count three separate vulnerabilities, yet retain **all raw tool-native outputs** and per-path test coverage. If multiple independent callsites exist, assess each impact.

### Exercise 18 — Cleanup fails after active DAST cancellation

Runner gets killed mid-ZAP on staging before `finally` runs; synthetic orders stay behind.

**Answer:** `SCAN_CANCELLED/PARTIAL`; cannot report "cleanup PASS." Require control-plane cleanup jobs or fixture TTLs with proper permissions, verify state before retrying, and avoid resuming active scans on dirty environments. Record status and side effects in reports.

### Exercise 19 — Policy updates without altering old summaries

A release candidate passed review under policy v1. Team later tightens thresholds in policy v2, and the dashboard silently re-evaluates past runs without logging versions.

**Answer:** Preserve **point-in-time decision snapshots tied to exact policy versions**. You may run hypothetical v2 checks on old data labeled **re-evaluation/shadow analysis**, never rewriting history to claim v2 governed past releases.

### Exercise 20 — Practical rollout design

Pick an authorized lab API or repo and complete:

```text
Service/repository, criticality, owner, approved environments:
Semgrep/CodeQL versions, rulepack and extraction scope:
ZAP target/roles/fixture/health/active scan limits:
Baseline revision + scanner scope + inventory of known findings:
Top three noise sources and measurements:
Stage 0 entry/exit criteria:
Stage 1 shadow/WARN rules and review sampling:
Stage 2 new-code blocking categories and confidence:
Stage 3 DAST/security invariants + release gate:
Stage 4 policy/rule update and rollback process:
Policy-as-code version + decision source of truth:
False-positive appeal workflow and reviewers:
Accepted-risk exception workflow, scope and expiry:
Run status/coverage/evidence manifest:
Metrics: valid scans, blockers, overturns, triage time, backlog:
Next review date, owner, rollout/rollback conditions:
```

**Success criteria:** Policy blocks verified security regressions **without requiring all legacy findings to vanish immediately**, never passes invalid scans, and explains every decision via evidence.

## 18. Checklist for phased quality gate rollout

### Policy and scope definition

- [ ] Clearly recorded whether gates govern **PRs, merges, staging, releases, or production promotion**?
- [ ] Service owners, reviewers, approvers, and appeal channels assigned?
- [ ] `PASS/WARN/BLOCK/INCOMPLETE/APPROVED_EXCEPTION/NOT_APPLICABLE` defined separately?
- [ ] Policy versions, effective dates, changelogs, and policy-edit permissions managed?
- [ ] Mandatory safety invariants enforced **even during observation phases**?
- [ ] Untrusted PRs blocked from editing gates or forging authorized approvals?
- [ ] Urgent workflows exist for critical confirmed findings without waiting out rollout phases?

### Preflight and scanner reliability

- [ ] Semgrep verifies exact source, engine/config, rulepack, parse outputs, and target scope?
- [ ] CodeQL databases/extractions match exact commit/build, modules, and query suites?
- [ ] CodeQL/Semgrep statuses and errors kept distinct from findings?
- [ ] ZAP targets exact staging host/deployment digest under authorized profiles?
- [ ] ZAP enforces health/auth canaries, roles/tenants/fixtures, and positive controls on protected targets?
- [ ] Stop policies, rate/concurrency/time bounds, and postflights guard active DAST?
- [ ] Failed, timed-out, empty, or wrong-build scans report `INCOMPLETE/INVALID` rather than PASS?
- [ ] N/A targets document reasons and substitute checks where needed?

### Baselines and finding classification

- [ ] Baselines bind commit, scanner/ruleset, scope, time, and reviewer?
- [ ] Stable finding references and versioned matching strategies exist?
- [ ] Separated **new, existing, risk-worsened, no-longer-detected, and verified-fixed**?
- [ ] Baselines never substitute for risk acceptance or remediation SLAs?
- [ ] Tool-native evidence preserved when deduplicating logical findings?
- [ ] Severity, confidence, reachability, exploitability, and age evaluated separately?
- [ ] False positives hold evidence refuting specific hypotheses?
- [ ] False negatives hold proof real flaws were missed by expected detectors?
- [ ] Coverage gaps never mislabeled false positives or false negatives?

### Observe and narrow blocking phases

- [ ] Shadow mode logs **proposed vs. enforced decisions** clearly?
- [ ] Review samples cover representative rules and stacks?
- [ ] Measured noise, duplicates, appeal overturns, and triage latency?
- [ ] Developer notifications list rules, sources/sinks, fixes, and appeal channels?
- [ ] Enforced blocking slice is **actionable and evidence-backed**?
- [ ] Checked whether PRs **worsen legacy risk** even when matching baseline rules?
- [ ] WARN-to-BLOCK transitions gated by real quality metrics rather than calendar dates alone?
- [ ] Rules causing false blocks can revert to WARN **without deleting findings**?

### DAST and risk-based expansion

- [ ] Critical journeys defined by route/method/role/fixture/state/check?
- [ ] DAST coverage uses denominators and counts only targets with valid baselines?
- [ ] `ZAP 0 alerts` from login-only/guest-only runs never cited as API protection proof?
- [ ] Regression assertions cover BOLA/IDOR, XSS, CSRF, redirects, and relevant configs?
- [ ] State-changing endpoints use synthetic data, strict scope, stop/cleanup rules?
- [ ] Non-HTTP batch/queue jobs never forced through HTTP ZAP; carry N/A rationale and alternate tests?
- [ ] Expansion thresholds scale with asset criticality and fix capacity?

### Exceptions, data protection, and auditing

- [ ] Accepted risks carry trusted approvals, narrow scopes, impacts, compensating controls, expiries?
- [ ] Technical suppressions specify rule/path/reason/reviewer and recheck triggers?
- [ ] Never share `ignore=true` across FPs, accepted risks, and untested items?
- [ ] Raw Semgrep/CodeQL/ZAP outputs protected from tampering with restricted storage and manifests?
- [ ] Session cookies, API keys, JWTs, reset links, and PII kept out of public PR comments?
- [ ] Collectors/gates preserve evidence on scanner faults within platform capabilities?
- [ ] Access audits, retention/TTLs, cleanup, and cancelled-runner handling configured?
- [ ] Decision records include reason codes, owners, timestamps, policy versions, and evidence links?

### Monitoring and continuous improvement

- [ ] Measured valid scan rates, coverage, FP reviews, duplicates, and triage latency?
- [ ] Tracked backlogs by risk/SLA and overdue exceptions?
- [ ] KPIs never rewarded for disabling rules or shrinking scope?
- [ ] Measured developer impact: PR latency, right/wrong blocks, appeal turnaround?
- [ ] Rulepack/scanner upgrades shadow-tested with managed baseline drift?
- [ ] Periodic reviews triggered when services add routes, roles, tenants, or swap proxies/frameworks?
- [ ] Policy rollbacks preserve owners, re-enable deadlines, and history?
- [ ] Dashboards clarify PASS means **policy met in scope**, never "absolutely secure app"?

## 19. Conclusion

**Phased gate rollouts** integrate SAST/DAST into engineering workflows without turning security into checkbox theater or drowning CI/CD in alerts. Start with **measurable, trustworthy data**, classify baselines and calibrate rules, then gradually enforce blocking on **strongly evidenced new detections**, before expanding by risk, critical journeys, and verified coverage.

Throughout, Semgrep and CodeQL trace hazardous code paths, while ZAP and runtime checks verify live behavior across exact deployments, sessions, roles, and fixtures. Never cite `0 alerts` from broken or unauthenticated scans as proof of safety, and never use legacy baselines or broad suppressions to sweep debt out of sight. **Findings, confidence, severity, coverage, run validity, and gate decisions are distinct entities** that must be stored and evaluated separately.

An effective quality gate combines **explicit versioned policies and scopes; fail-safe preflights; credible blocking slices; authorized triage/appeal/exception lanes; protected raw reports; noise and remediation metrics; and controlled shadow, rollback, and phased expansion**. When every PASS, WARN, BLOCK, or INCOMPLETE explains itself with evidence, DevSecOps teams protect releases, sustain velocity, and refine policies continuously around real risk.
