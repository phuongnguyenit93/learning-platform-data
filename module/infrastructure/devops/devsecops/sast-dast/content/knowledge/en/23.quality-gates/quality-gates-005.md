# Choosing Fail-Open or Fail-Closed by Environment and Risk

## Learning Objectives

After this lesson, you will be able to:

- Explain accurately **fail-open** and **fail-closed** in the context of **CI/CD quality/security gates**, while distinguishing them from fail-open/fail-closed in **runtime authentication or network controls**.
- Separate **check execution failure**, **insufficiently reliable check results**, and **policy-violating findings** into unambiguous statuses.
- Select policies for **PRs, development branches, staging, releases, and production** based on asset criticality, impact, check confidence, exposure, and recoverability.
- Weigh the risk of misses (**false negatives**) when passing versus the risk of delivery/release disruption (**false positives, downtime**) when blocking.
- Design policies for **Semgrep, CodeQL (SAST)** and **OWASP ZAP (DAST)** so tool errors, missing scope, expired tokens, backlog findings, and regressions are handled distinctly.
- Describe **time-bound exceptions**, accountable approvals, compensating controls, emergency/break-glass authority, and re-evaluation mechanics.
- Write a decision matrix and **policy-as-code** pseudocode, test failure scenarios, and track gate effectiveness metrics.
- Practice triaging diverse cases, picking handling modes, and explaining trade-offs rather than applying "block on every error" or "pass every error."

## 1. Context: signal quality matters as much as alert counts

The **DEVSECOPS_SAST_DAST** module covers selecting and combining static security analysis (**SAST**, e.g., Semgrep/CodeQL) with dynamic testing (**DAST**, e.g., OWASP ZAP), reading and verifying findings, handling false alerts, and integrating checks into CI/CD. At the **quality gate** stage, analysis outputs decide whether to **let an action proceed** or **hold it for verification/remediation**.

A pull request may pass through unit tests, builds, SAST, and policy reviews; a release may additionally require staging DAST, authorization smoke tests, and runtime configuration checks. Every check carries limits, dependencies, and probabilities of false alerts or misses.

Example:

~~~text
PR #42 just added a customer report reading API
    |
    +-- Semgrep: flags an SQL-related pattern
    +-- CodeQL: database creation failed, insufficient Java analysis
    +-- Unit tests: PASS
    +-- Staging DAST: could not log in with test account
    |
    +-- Question: allow merge, allow deploy, or block where?
~~~

If you look solely at **Semgrep having an alert** and block everything, a valid pattern flagged falsely can stall many PRs. If you look at **CodeQL having zero findings** and **ZAP having zero alerts** and allow deploy, you may overlook that **both checks failed to execute properly**.

**This lesson does not propose one universal default for an entire pipeline.** Instead, define **what the gate verifies, how trustworthy it is, what happens if allowed through, and acceptable risk per environment**.

### 1.1. Gates do not have only two states

Technically, a pipeline may return "success" or "failure"; operationally, use granular statuses:

| Status | Meaning | Sufficient evidence for a security conclusion? |
|---|---|---|
| **PASS_VALIDATED** | Check finished, scope met, zero gate violations per policy | Sufficient only within tested scope |
| **FAIL_SECURITY** | Finding met policy blocking criteria | Evidence supports blocking decision |
| **FAIL_SCAN** | Tool crashed, invalid output, or lost mandatory coverage | **Not yet** |
| **INCONCLUSIVE** | Data exists but lacks deciding preconditions, e.g., auth/fixture | **Not yet** |
| **BLOCKED_SCOPE** | Check is forbidden in the current environment | **Not yet**, though not an application bug |
| **NEEDS_TRIAGE** | Alert exists, reality/impact unknown | **Inconclusive** |
| **WAIVED_UNTIL** | Approved exception within scope and expiry | Does not mean safe or fixed |
| **NOT_APPLICABLE** | Gate does not apply under approved conditions | Never counted as tested PASS |

These names are a **suggested operational model**, not required enums of GitHub/GitLab/Jenkins, Semgrep, CodeQL, ZAP, or SARIF.

### 1.2. Core of the decision

~~~mermaid
flowchart TD
    A[Action: merge, promote, deploy] --> B[Policy by asset, environment, and risk]
    B --> C[Run required checks]
    C --> D{Scan complete and coverage met?}
    D -->|No| E[FAIL_SCAN, BLOCKED, or INCONCLUSIVE]
    D -->|Yes| F{Findings exceed policy threshold?}
    F -->|No| G[PASS_VALIDATED within scope]
    F -->|Yes| H[FAIL_SECURITY or needs triage]
    E --> I{Policy for missing signals}
    H --> J{Policy for observed risk}
    I --> K[Hold, defer, warn, conditional exception]
    J --> K
    G --> L[Proceed subject to other conditions]
    K --> M[Decision with owner, evidence, expiry]
~~~

Key distinction: **a gate governs a workflow state transition**; it neither replaces triage nor proves absolute application assurance.

## 2. Fail-open and fail-closed: accurate definitions

### 2.1. Fail-closed in a CI/CD gate

**Fail-closed** means when prerequisites to prove a check meets policy are missing, the pipeline **prevents a protected action from advancing**. Examples: blocking PR merge, blocking production artifact promotion, or holding a release pending approval when a mandatory check errors.

~~~text
Required SAST failed to run
        ↓
No evidence check met policy
        ↓
Merge/deploy held or check fails
        ↓
Fix scanner, rerun, or seek authorized exception
~~~

Advantage: reduces the risk of **advancing blind without signals**. Drawback: raises **pipeline availability cost** if a scanner service, rule registry, or test environment fails often. Fail-closed does not mean **shutting down a live user-facing application** just because a CI scanner errored; the protected action must be clearly scoped.

### 2.2. Fail-open in a CI/CD gate

**Fail-open** means when a check cannot supply passing evidence, the pipeline **still allows the protected step to proceed**, usually with warnings, auditing, or policy constraints.

~~~text
Non-critical exploratory rule scan timed out
        ↓
Record NOT_EVALUATED + cause
        ↓
Allow merge into development branch per policy
        ↓
Create follow-up task / require full scan before promotion
~~~

Fail-open **must never appear as PASS_SECURITY**. It is a decision to **accept proceeding despite an evidence gap**. The action, risk acceptor, deadline, and downstream controls must be explicit.

Specifically, never **default to fail-open on runtime security paths** (e.g., "if auth service errors, allow every request"). In runtime authentication/authorization, fail-open grants unauthorized access. Decisions at **CI gates** and at **runtime security enforcement points** operate in completely different scopes.

### 2.3. Fail-open does not mean "don't care"

A **governed fail-open** may require:

1. Current step is **dev/PR with mock data**, not a production deploy.
2. The missing gate has criticality suitable for deferral rather than guarding a core authorization boundary.
3. Independent signals cover **part** of the risk, such as unit tests and another SAST ruleset.
4. Emits a **warning impossible to mistake for PASS**, opening an owned ticket with a deadline.
5. Blocks downstream promotion to production until the required check completes or a release exception is approved.
6. Tracks metrics on fail-open frequency and duration to detect "temporary" turning into default.

If fail-open is merely a shell command ignoring exit codes, that is **loss of control**, not intentional risk acceptance.

### 2.4. Comparing by consequences

| Criterion | Fail-closed | Fail-open |
|---|---|---|
| Protected action when signals missing | Blocked/held | May proceed |
| Protection against blind spots | Stronger procedurally | Weaker without compensating controls |
| Risk of delivery disruption | Higher when scanners are flaky | Lower at the bypassed step |
| Operational demands | Must improve scanner reliability, fallbacks/overrides | Needs bounds, auditing, follow-up, and downstream gates |
| Abuse potential | Noisy gates trigger pressure to bypass | Chronic exceptions become routine |
| Suitable when | Production boundaries, sensitive data, decisive checks | Experimental dev, secondary signals, bounded non-mandatory checks |
| Insufficient alone | Passing gate ≠ zero vulnerabilities | Warning never replaces verification before high-risk actions |

Neither option means anything without stating **what failed, which action is allowed/disallowed, and who decides**.

## 3. First axis: tool failure or security violation?

### 3.1. Four situations frequently conflated

| Type | Example | Proper interpretation |
|---|---|---|
| **Execution failure** | CodeQL build error, timeout, registry down, runner OOM | No trustworthy scan; never treat as "0 findings" |
| **Incomplete coverage** | Rules excluded, module unanalyzed, ZAP unauthenticated | Signal covers only a subset; record scope gap |
| **Unconfirmed finding** | Semgrep matches SQL concat, input might be constant | Needs triage; not yet a verified flaw |
| **Confirmed policy violation** | Fixture proves API returns unauthorized data on exact deployment | Grounds for security decision per risk policy |

A pipeline failing because it **does not know the outcome** differs from failing because it **knows a problem exists**. Both can make a gate fail-closed, yet require **different fixes, owners, and SLAs**.

### 3.2. SAST result example

~~~text
Semgrep:
  rule_match_count=3
  export_status=OK
  scope=src/main/java

CodeQL:
  database_build=FAILED
  export_status=NOT_AVAILABLE
  scope=UNKNOWN
~~~

Do not conclude overall "3 SAST alerts and everything else is clean." Nor demand devs fix all three findings before addressing the CodeQL failure: those are two independent tasks.

Normalized output should retain:

~~~yaml
# Illustrative manifest, not an official tool schema.
scan_health:
  semgrep: COMPLETED
  codeql: FAILED_BUILD
observations:
  semgrep_results: 3
  codeql_results: null
security_triage:
  semgrep_confirmed: 0
  semgrep_needs_review: 3
gate:
  scan_health: FAIL_SCAN
  security_decision: PENDING_TRIAGE
~~~

**`null` differs from `0`:** Unknown result counts cannot be represented as 0 while preserving meaning.

### 3.3. DAST result example

Suppose a ZAP active/passive scan ran as `MEMBER_A`, yet the session expired mid-way:

~~~text
Host: staging.example.test
Deployment: build-b42
Actor required: MEMBER_A
Authenticated coverage: 25% then session expired
Findings: 0 in scanned requests
Status: BLOCKED_AUTH / PARTIAL_COVERAGE
~~~

0 alerts **does not prove** authenticated routes have no bugs. Require route/method/role/fixture denominators, valid session verification, and **positive controls** proving the tool actually reached private resources. When a scanner loses auth, mark unrun parts **NOT_RUN/BLOCKED_AUTH**.

For write/delete routes or sensitive admin endpoints, never force active scanning just to "fill coverage" without authorization and data-recovery plans.

## 4. Second axis: environment and protected action

### 4.1. Not every environment shares the same failure cost

| Environment/stage | Action guarded by gate | Typical traits |
|---|---|---|
| Developer workstation | Local commit / quick check | Fast fixes, no production access |
| PR to feature/dev branch | Merge into integration branch | Needs fast feedback; avoid blocking on low-signal noise |
| PR to main/release | Changes baseline or release artifact | Requires mandatory scans with sufficient coverage, stops regressions |
| Staging/test sandbox | Deploy app build with test data | Suited for authorized DAST and integration/authz tests |
| Release approval | Promote artifact to sensitive environment | Requires evidence, reviewers, tests, and authorized exceptions |
| Production rollout | Expose new version to users | Real impact risk; needs rollback, canary, monitoring |
| Production runtime | Serve real requests, authN, authZ | Never apply CI fail-open policy to runtime access controls |

The same "ZAP failed to run" error may be a **warning** on an undeployed exploratory PR, yet a **release blocker** if authorization DAST is mandatory right before promoting a sensitive-data service.

### 4.2. Initial guidance matrix

| Gate/environment | Low risk, easily recoverable | High risk or sensitive data |
|---|---|---|
| Exploratory analysis on dev branch | Can fail-open with notification | Requires review before merging into protected branches |
| Mandatory SAST on PR to main | Prefer fail-closed on scan error; policy-governed exceptions | Fail-closed by default; security/risk owner review for exceptions |
| Uncalibrated new rules | Warn/triage separately to curb FP blocking | May hold for review if plausible high impact; do not auto-confirm |
| DAST in staging sandbox | Inapplicable cases may defer with documented rationale | Mandatory authz smoke must pass before release |
| Release artifact affecting production | Advance only when required evidence completes or exception approved | Fail-closed on required controls; require additional evidence |
| Emergency rollback/hotfix | Special workflow, still controlled—not "disable everything" | Bounded break-glass with auditing and catch-up checks |

This is a **decision framework**, not a legal mandate or CI platform default. Each organization defines concrete **risk levels, data classes, actions, and approval authorities**.

### 4.3. Why "fail-closed on everything before production" also carries risk

If every low-severity alert and every external network-dependent tool hard-blocks deployment, a scanner outage can leave operators **unable to ship urgent patches** for severe bugs. Targeted fail-closed needs:

- Distinguishing **risk-based mandatory checks** from **supporting checks**.
- Improving stability via trusted caches, standby runners, bounded retries, and timeouts.
- An audited **emergency release/break-glass** process rather than unilateral bypasses.
- Retaining rollback or traffic-shifting authority per ops policy; never taking live systems down by default.

Conversely, skipping all checks on every hotfix without requiring catch-up scans also increases vulnerable code risk. It must be **governed as a trade-off**.

## 5. Building a risk profile for grounded gate selection

### 5.1. Cost of passing vs. cost of blocking

**Cost of fail-open** is not merely "maybe we missed an alert": if an authorization guard breaks, a flawed build can reach production and leak data. **Cost of fail-closed** is not merely "a few minutes delay": if pipelines hinge on a flaky scan service, emergency fixes stall.

Mental model:

~~~text
Expected harm of proceeding without evidence:
  likelihood of a relevant undetected issue
  × consequence at the next environment/action
  × exposure and blast radius

Expected harm of blocking:
  cost of delay / outage in delivery
  × urgency of the pending change
  × ability to use safe alternative evidence or containment
~~~

This is an **intuitive formula for discussion**, not a precise probability estimator. Reliable absolute "attack probability" data rarely exists; combine qualitative reasoning, bounds, and approval accountability.

### 5.2. Mandatory factors to inspect

| Factor | Question | Impact on decision |
|---|---|---|
| **Asset** | Demo service or payments/identity service? | High asset criticality raises assurance needs |
| **Data** | Synthetic, public, or PII/secrets? | High sensitivity leans fail-closed on required gates |
| **Exposure** | Internet API, internal, admin-only, feature flag off? | Public entry points expand reachability |
| **Change** | CSS typo or RBAC, tokens, uploads, queries? | Security-sensitive edits need deeper verification |
| **Evidence** | Unverified pattern or reproduced bypass? | Confidence shapes triage/gate response |
| **Transition point** | Merge to dev, main, or production promotion? | Cost of passing rises downstream |
| **Rollback ability** | Are safe canaries and rollbacks available? | Limits blast radius; never erases data exposure risk |
| **Gate stability** | Do tools timeout often; how is coverage? | Fix check reliability or build fallbacks |
| **Compensating controls** | Are WAF, policy servers, flags, or restrictions verified? | Can cut residual risk within exceptions |
| **Time pressure** | Is this a hotfix for active exploitation? | Increases need for governed emergency paths |
| **Organizational scope** | Which laws, contracts, or internal rules apply? | May impose hard non-waivable mandates |

A compensating control has value only when **it genuinely protects the path in question**. A WAF may block one payload pattern without proving business authorization works; tenant isolation must still hold inside the app.

### 5.3. Illustrative risk tiers

For operational clarity, teams can define three tiers:

| Illustrative tier | Characteristics | Gate orientation |
|---|---|---|
| **R1 — low** | Lab/dev, synthetic data, no real exposure, easy recovery | Allow exploratory checks to fail-open with audit; guard main if policy requires |
| **R2 — moderate** | Internal business services, bounded privileges | Required security checks fail-closed before release; PRs may warn/hold by finding |
| **R3 — high** | Sensitive data, public APIs, auth/payment flows, or destructive actions | Fail-closed on required checks, strict triage, exceptions need proper authority and controls |

These tiers are **not universal standards or CVSS labels**. An R1 project can have a standalone secret-handling component needing R3 treatment; an R3 service can have a pure docs PR with negligible change exposure. Policy must consider both **risk of change** and **risk of service**.

### 5.4. Change-risk matrix

| Sample change | Potential impact | How the gate can adapt |
|---|---|---|
| Fixing doc typos, no runnable code | Low | Skip full active DAST reruns, yet validate workflows if docs hold configs |
| Modifying public routes and CORS | Cross-origin data exposure | Config SAST + CORS/authz integration tests before promotion |
| Modifying Spring `SecurityFilterChain` | Dropped rule may open unauthorized access | Fail-closed if required authz tests fail |
| Modifying SQL parameter binding | Injection / data corruption | Appropriate SAST and query integration tests |
| Modifying refresh tokens/sessions | Broken auth, session fixation/loss | Required session tests and DAST auth coverage |
| Upgrading scanner/ruleset version | Altered detections and baselines | Validate sample fixtures; triage rule-induced findings |
| Modifying CI permissions/deploy scripts | Supply chain and secret leak risks | Require trusted review, privilege isolation, workflow tests |
| Hotfix reducing public API exploitability | Urgent, carrying both ship and delay risks | Emergency workflow with minimal scope, compensating controls, catch-up scans |

**There is no rule saying "R3 means every test fails closed all the time."** Pick checks **meaningful to the change** and ensure they can run rather than turning unrelated checks into global choke points.

### 5.5. Severity and confidence are two separate axes

Consider a Semgrep rule catching a shell call:

~~~java
new ProcessBuilder("sh", "-c", command).start();
~~~

If `command` comes solely from a fixed enum mapping, command injection risk may be low or the rule's hypothesis wrong; if `command` is request-controlled under sensitive privileges, impact may be high. A pattern alert cannot tell those apart alone.

| Potential severity/impact | Evidence confidence | Rational handling |
|---|---|---|
| High | High, reproduced in fixture and violating policy | Prioritize blocking high-risk step; fix or strict exception |
| High | Low, pattern only with unclear source | Hold for triage / set deadline; never declare confirmed |
| Low | High, real non-critical config breach | Per risk tier; backlog if permitted |
| Low | Low | Warn / review rule quality; avoid indefinite blockers |

HIGH in tool output does not equal **high confidence**. Conversely, a confirmed severe flaw might be emitted as a tool warning/note; risk decisions must be independent of display labels.

## 6. Distinct policies per outcome and evidence source

### 6.1. Never let one exit code decide everything

A scanner process can exit nonzero due to:

- Rule syntax errors, missing dependencies, or crashes.
- Timeouts / memory exhaustion.
- Modes explicitly configured to return nonzero when findings exist.
- Registry/query pack connection failures.
- Lacking read permissions on source/build databases.

Every tool and version has its own **exit-code contract**. Before designing a gate, verify your pinned CLI/action behavior and separate:

~~~text
execution_status:
  COMPLETED / FAILED / PARTIAL / SKIPPED

finding_status:
  NONE_IN_SCOPE / RESULTS_FOUND / UNKNOWN

triage_status:
  NEW / NEEDS_REVIEW / CONFIRMED / FALSE_POSITIVE / ACCEPTED_RISK

policy_decision:
  ALLOW / ALLOW_WITH_WARNING / HOLD / DENY / EXCEPTION
~~~

Unsafe CI shell example:

~~~bash
# NOT recommended: this erases scanner failure signals.
semgrep scan --config p/security --sarif --output report.sarif . || true
~~~

Using this turns serious tool failures into "job success." Desiring fail-open **never justifies** erasing failure causes; capture scan health and apply explicit policy.

### 6.2. Separating two questions on a pull request

**Question A:** "Can we trust that SAST scanned the required scope?"

**Question B:** "Which SAST results satisfy policy blocking criteria?"

These require **two evaluations**. Suppose Semgrep finished, while CodeQL failed build:

| Check | Status | Interpretation |
|---|---|---|
| Semgrep scan health | PASS | Semgrep findings may be evaluated |
| CodeQL scan health | FAIL | No CodeQL evidence for this PR |
| Semgrep candidate findings | NEEDS_REVIEW | Severity not yet confirmed |
| Overall required SAST | FAIL_SCAN if CodeQL is mandatory | Never count UNKNOWN CodeQL as 0 |
| Merge decision | HOLD per policy, barring authorized exception | Fix scanner or obtain alternate assurance |

If CodeQL was only an **exploratory optional check** on dev branches, it may fail-open with a warning. That does not mean CodeQL may fail-open before production on an R3 service where it is mandatory.

### 6.3. Detected findings lacking sufficient verification

A workable policy may classify:

| Finding status | Dev PR | Main/release PR | R3 Release |
|---|---|---|---|
| New INFO pattern, untriaged | Warn | Warn + time-bound ticket/review | No hard block solely on INFO |
| Candidate risking sensitive data leak, unclear input path | Short triage | Hold until reviewed if above suspicion threshold | Hold promotion until verified/waived |
| Confirmed BOLA via fixture | Block merge if patch worsens flaw | Block merge or handle via emergency policy | Block promotion barring strict authorized exception |
| Confirmed high impact in legacy backlog | Track ticket and asset policy | Follow branch/release policy | Can block release even if not new |
| Reviewed false positive | Do not block while context holds | Scoped suppression | Re-review if rules/code change assumptions |

**Practical policies must be agreed upon upfront**, rather than shifting severities after developers push back in comments.

### 6.4. Negative SAST is not sufficient evidence alone

If CodeQL scans the right commit yet its query suite lacks business-BOLA rules, "0 findings" cannot substitute for role/tenant testing. Likewise, Semgrep patterns do not understand full proxy authorization.

Gates should pair checks **by risk type**:

- PR edits RBAC/ownership → unit/integration authorization tests.
- PR edits SQL queries → query binding tests and suitable SAST.
- PR edits tokens/sessions → authenticated API regression tests.
- PR edits gateway/nginx/ingress → config tests and scoped DAST smoke where apt.

**Multiple tools add value only when coverage genuinely complements**, not by stacking job counts.

### 6.5. DAST: never equate scan completion with meeting security goals

ZAP can finish cleanly and emit JSON/HTML reports while:

- 40% of APIs stayed undiscovered.
- Private endpoints returned 302 login because test accounts expired.
- Requests were rate-limited with 429.
- Scan ran solely as ANON without comparing MEMBER_A vs. MEMBER_B.
- Active scan skipped mutating methods per policy.

If policy requires **verifying object authorization**, a "0 alerts" ZAP report falls short. You need fixture tests specifying actor, action, object, expected policy, response, and side effects:

~~~text
Positive control:
  MEMBER_A GET /api/reports/RPT-A -> authorized test data

Negative control:
  MEMBER_B GET /api/reports/RPT-A -> no disclosure of A's content

Both controls must run against the intended build and host.
~~~

If even the positive control fails due to an expired token, a 403 on the negative control cannot prove the backend checks ownership properly. Record **BLOCKED_AUTH**, not PASS.

### 6.6. Impactful DAST cannot be forced just to avoid fail-closed

When probes risk deleting data, charging payments, altering roles, dumping heaps, or crashing services, **never** trigger them just to "make the gate green." When the environment forbids them, design:

- Isolated integration sandboxes with fixtures and rollbacks.
- Unit/service tests verifying guards and side effects.
- Owner-supplied configuration/evidence when endpoints prohibit runtime probing.
- A transparent **NOT_RUN/BLOCKED_SCOPE** entry in reports.

A gate may fail-closed before R3 release due to a missing mandatory check, yet **remediation is never running destructive production scans**. Remediation is building a valid test environment or obtaining proper approval.

## 7. Fail-open/fail-closed decision matrix by scenario

### 7.1. The same signal can yield different decisions

| ID | Protected step | Signal | Risk profile | Illustrative decision | Why |
|---|---|---|---|---|---|
| G01 | Merge to internal dev branch | Exploratory INFO rule timed out | R1, no real data | **ALLOW_WITH_WARNING** | Preserves dev speed; file ticket and require scan before main |
| G02 | Merge to main | Required CodeQL build failed | R2 | **HOLD / FAIL_SCAN** | Scan health unmet; cannot assume zero findings |
| G03 | Merge to main | Semgrep newly flags pattern needing review | R2 | **NEEDS_TRIAGE** | Do not auto-block like confirmed critical, yet never ignore |
| G04 | Staging release | ZAP failed to log into test account | R2 | **BLOCKED_AUTH**, never PASS | Zero private coverage |
| G05 | Production promotion | Required BOLA regression test did not run | R3 | **HOLD / FAIL_CLOSED** | Access boundary unverified |
| G06 | Production promotion | Confirmed auth bypass on new build | R3 | **DENY / FAIL_SECURITY** | Evidence exceeds threshold |
| G07 | Docs-only PR | Optional DAST active scan timed out | R1 | **ALLOW_WITH_WARNING** | Unnecessary to force unrelated active scan |
| G08 | Main PR | Tool flags triaged legacy flaw untouched by PR | R2 | **BACKLOG_TRACKED** or hold per policy | Avoids needless bottlenecks from old debt while keeping backlog governance |
| G09 | Release | Approved exception expired | R2/R3 | **HOLD / REAPPROVAL** | Never auto-renew |
| G10 | Urgent hotfix deploy | External scanner service outage | R3, urgent risk-reducing hotfix | **BREAK_GLASS_CANDIDATE** | Explicit emergency process distinct from silent fail-open |
| G11 | Merge to main | CodeQL silent because module excluded | R2 | **FAIL_COVERAGE** | Never turn blind spots into "clean scans" |
| G12 | Staging smoke | 429/503 left several routes untested | R2 | **INCONCLUSIVE**; throttle, bounded retry | Never claim check passed |
| G13 | Release | Bug `FIXED_VERIFIED` on main, prod still runs old build | R3 | **HOLD or rollout remediation per policy** | Must evaluate the exact deployed artifact |
| G14 | Public API PR | SAST rule emits FP, reviewed on stable path | R2 | **ALLOW with scoped suppression** | Do not block on disproven alerts |
| G15 | Security workflow PR | Scan config edited to disable rules | R2/R3 | **HOLD / TRUSTED_REVIEW** | Must protect gate integrity |

**The decision column shows policy examples**, not live scan results. G10 could be denied lacking emergency authority or proper controls. G08 could block where release policy bans any confirmed flaw of that class.

### 7.2. Matrix combining check state and risk

| Check state | R1 on dev branch | R2 before merging main | R3 before production |
|---|---|---|---|
| PASS_VALIDATED | Proceed if other gates pass | Proceed if complete | Proceed if all required gates pass |
| Tool failed to run, optional | Warn + ticket | Warn or hold per change risk | Warn **only if genuinely optional** per policy |
| Tool failed to run, required | Deferrable on dev branch | Hold / fail scan | Hold; separate emergency exception if qualified |
| Unverified result, minor impact | Warn + triage | Triage per SLA | Triage pre-release if tied to target risk |
| Unverified result, potential major impact | Review before advancing | Hold pending decision | Hold or reviewer sign-off with evidence |
| Confirmed violation above threshold | Fix or hold by step | Fail security gate | Fail security gate |
| Insufficient authz test data | Never claim PASS | Hold if authz required | Hold until approved alternate assurance |
| Active, properly scoped exception | Conditional pass | Pass if approval satisfies policy | Needs full approval tier, controls, catch-up |
| Expired or out-of-scope exception | Do not apply exception | Hold until fresh review | Hold; never auto-renew |

**Fail-open is valid only when a gate is classified optional or policy grants an explicit exception for that action.** A tool marked required in policy must never degrade to optional upon timing out.

### 7.3. Precedence when rules conflict

To prevent a broad "allow" rule from overriding mandatory prerequisites, set precedence:

1. **Scope and identity protection:** Evaluate only verified artifacts, branches, environments, and principals.
2. **Hard invariants:** Never promote artifacts with invalid signatures/provenance or breaching hard organizational mandates.
3. **Scan health of required gates:** If missing, hold barring authorized override workflows.
4. **Confirmed security violations:** Compare risk against thresholds and affected scope.
5. **High-impact candidates/triage:** Hold/review per policy.
6. **Optional findings and optional-tool outages:** Warn/track per environment.
7. **Exceptions:** Override only conditions the approver is authorized to waive—never sweeping away hard invariants.

A blanket rule like "if PR is from dev branch, allow" **must never outrank** secret-leak bans at deploy or data-handling boundaries.

### 7.4. Rules for unknown conditions

When metadata such as environment, asset tier, or scanner status is missing:

~~~text
UNKNOWN environment
UNKNOWN deployment revision
UNKNOWN scan completion
UNKNOWN test principal
UNKNOWN exception approver
~~~

never default to ALLOW citing "unknown." Default to **HOLD/NEEDS_REVIEW** for merge/release decisions, demanding context; on dev-branch optional checks, emit warnings without blocking.

**"Unknown means hold" is not a blanket runtime fail-closed rule:** this principle governs **CI/CD quality decisions**. For live serving systems, safe failure behavior must be designed separately around threat models and availability needs.

## 8. Designing testable policies (policy-as-code)

### 8.1. Decision engine inputs

A decision engine should ingest **normalized, provenance-backed data** rather than scraping raw scanner stdout:

~~~text
Change context:
  repository, PR/base/head SHA, affected components,
  target environment, artifact ID, asset tier, change category

Gate definitions:
  required/optional, scope, owner, timeout, acceptance criteria,
  rule-pack version, coverage expectations, fallback

Observations:
  process result, parsed format, tool/rule version, scan health,
  findings with source risk/confidence, triage state, evidence

Exceptions:
  issue/gate ID, environment, artifact/PR scope, approver,
  justification, effective time and expiry, compensating controls
~~~

If result files fail formatting or source verification, **never** synthesize finding status "none" from broken data. Separate ingestion failures from verified empty results.

### 8.2. Illustrative policy YAML

~~~yaml
# INTERNAL MODEL, not native schema for GitHub/GitLab/ZAP/Semgrep.
policy_id: devsecops-gates-v1
default_decision: HOLD
environments:
  dev_pr:
    allow_non_required_outage: true
    required_controls:
      - trusted_workflow_integrity
  main_pr:
    allow_non_required_outage: true
    required_controls:
      - semgrep_scan_health
      - codeql_scan_health
      - required_unit_security_tests
  staging:
    required_controls:
      - build_integrity
      - authorization_fixture_tests
  production_release:
    required_controls:
      - artifact_provenance
      - release_sast_coverage
      - staging_authz_verification
      - approved_release_review

change_rules:
  - when:
      touched_components: [authentication, authorization, tenancy]
    require_additional:
      - role_object_regression_tests
  - when:
      touched_components: [ingress, cors, security_headers]
    require_additional:
      - configuration_validation
      - scoped_dast_smoke

finding_rules:
  - when:
      triage: CONFIRMED
      priority_at_least: P1
    decision: DENY
  - when:
      triage: NEEDS_REVIEW
      plausible_impact: HIGH
      environment_in: [main_pr, production_release]
    decision: HOLD
  - when:
      triage: FALSE_POSITIVE
      reviewed_with_evidence: true
    decision: IGNORE_ONLY_THIS_FINDING

exception_rules:
  must_match_exact_gate_and_scope: true
  require_named_approver: true
  require_expiry: true
  require_compensating_controls: true
  require_followup_and_audit: true
~~~

**This is a business-logic schema**, not accepted directly by any CI engine. Values like `P1`, `environment`, and `touched_components` must be defined by the organization. `IGNORE_ONLY_THIS_FINDING` must never dismiss other flaws, scan failures, or whole control layers.

### 8.3. Evaluation pseudocode

~~~text
function evaluateGate(action, context, scans, findings, exceptions):
    policy = loadApprovedPolicy(context.environment, context.assetTier)
    if policy missing or context artifact/revision unknown:
        return HOLD("Cannot verify policy or target")

    requirements = deriveRequirements(policy, context.changeCategories)

    for each requirement in requirements:
        state = validateControlEvidence(requirement, scans)

        if state == PASS_VALIDATED:
            continue

        if requirement is OPTIONAL:
            recordWarning(requirement, state)
            continue

        exception = findApprovedBoundedException(
            requirement, context, exceptions)
        if exception is valid AND policy allows exception for this control:
            recordRiskAcceptance(exception)
            requireLaterVerification(exception)
            continue

        return HOLD("Required control missing or invalid", requirement)

    for each finding in findings:
        if finding has invalid provenance or uncertain identity:
            markForTriage(finding)
            if policy demands review for potential impact:
                return HOLD("Finding needs triage", finding)
            continue

        if finding is CONFIRMED and exceeds policy threshold:
            if not hasValidPermittedException(finding, context):
                return DENY("Confirmed policy violation", finding)

    return ALLOW_WITH_WARNINGS_IF_ANY()
~~~

This **pseudocode** illustrates the principle only. Real implementations must avoid returning early on the first finding and losing full reporting; collect all HOLD/DENY reasons and emit one consolidated verdict. `validateControlEvidence` must verify **exact scope, revision, and completion signals**, never simply "file exists."

### 8.4. Why decisions must preserve reasons

Example output:

~~~json
{
  "policyVersion": "devsecops-gates-v1",
  "environment": "main_pr",
  "artifactRevision": "EXAMPLE-HEAD-42",
  "decision": "HOLD",
  "reasons": [
    {
      "code": "REQUIRED_SCAN_MISSING",
      "control": "codeql_scan_health",
      "evidence": "CodeQL database build did not complete"
    },
    {
      "code": "FINDING_NEEDS_TRIAGE",
      "findingId": "EXAMPLE-SQL-17",
      "evidence": "Semgrep pattern, source control unverified"
    }
  ],
  "permittedOverride": "security-review-only",
  "approvalStatus": "NOT_REQUESTED"
}
~~~

This is **illustrative decision JSON**, not SARIF. It shows reviewers **HOLD due to missing scan and pending triage**, rather than an unexplained red check. `permittedOverride` indicates only **which approval tier could be requested**, never self-authorizing bypass.

### 8.5. Separating "policy decision" from "job status"

CI runners typically understand SUCCESS/FAILURE/CANCELLED, whereas organizational policy carries richer states. Map cleanly:

| Policy | Technical CI check | Message to reviewers |
|---|---|---|
| ALLOW | Success | Required controls satisfied within scope |
| ALLOW_WITH_WARNING | Success or platform neutral | Optional check did not run; must surface warning/ticket |
| HOLD | Failure/pending check | Insufficient evidence; action required |
| DENY | Failure | Security violation exceeds threshold; fix/exception needed |
| EXCEPTION_GRANTED | Conditional success if policy allows | Lists scope, owner, expiry, compensating controls |
| CANCELLED_STALE_RUN | Cancelled | Run inapplicable to newer commit |

**A check passing with warnings must never be described as "SAST/DAST verified safe."** Platforms vary in neutral/pending support; verify UI behavior, branch protection, and how warnings appear to users.

### 8.6. Preventing PRs from disabling the policy itself

If a PR can edit the policy file and set `default_decision` to ALLOW, the gate's trust boundary fails.

Countermeasures:

- Pin **policy version** or load from a trusted source owned by security/ops.
- Require independent review for edits to workflows, required controls, and rule packs.
- Never grant write/deploy permissions to jobs running untrusted PR code.
- Log policy hash and revision inside emitted decisions.
- Test fault-injection fixtures to catch disabled policies/scripts.
- Separate permissions for policy edits, finding confirmations, and exception approvals organizationally.

**Putting a gate in a YAML file does not create integrity by itself**: protect who can edit it, how it loads, and runner privileges.

## 9. Designing exceptions: risk acceptance is not muting alarms

### 9.1. When is an exception worth considering?

Legitimate review cases:

- Official scanner is having an outage while an urgent hotfix closes an active exploit path.
- A rule has a clearly proven false positive on a specific code snippet and version.
- DAST cannot safely execute a dangerous staging action, yet **isolated integration tests and authorization proofs satisfy equivalent assurance**.
- An unfixable-right-now bug has effective compensating controls, approved risk acceptance, and a deadline.

**Never** treat developer impatience or noisy pipelines as automatic grounds for exceptions. Frequent exceptions signal **the quality gate or rules need improvement**, not higher pass thresholds.

### 9.2. Required fields for an exception

~~~yaml
# Example risk exception record, not an approved record.
exception_id: "EXC-EXAMPLE-104"
scope:
  service: "reports-api"
  environment: "staging"
  protected_action: "promote-to-test-ring"
  control: "optional_extended_dast"
  artifact_revision: "EXAMPLE-COMMIT-42"
reason: "Tool timeout; focused authz tests completed with fixture"
evidence_refs:
  - "restricted-artifact://scan-health-42"
  - "restricted-artifact://authz-regression-42"
impact_assessment: "No production data in test ring"
compensating_controls:
  - "Canary-only test ring"
  - "No production promotion until required DAST evidence is available"
approver_role: "authorized-security-owner"
approver_identity: null
approved_at: null
expires_at: "2026-12-15T00:00:00Z"
follow_up_owner: "team-platform"
follow_up_action: "Rerun extended scan and review before promotion"
status: PENDING_APPROVAL
~~~

This is a **fixture**: `approver_identity` is null, so it is **not a valid exception**. `expires_at` confers zero authority without approval. Whenever revisions, routes, policies, or environments change, re-verify scope—never auto-extend staging waivers to production.

### 9.3. Distinguishing exception types

| Type | Example | What **must not** be inferred |
|---|---|---|
| False-positive suppression | Taint rule misflags bound input proven safe | Does not invalidate all findings from that rule |
| Temporary risk acceptance | Real issue accepted until fix date | Does not mean issue is fixed |
| Tool outage exception | Mandatory scanner temporarily unavailable | Does not mean equivalent checks occurred elsewhere |
| Scope exception | Skipping data-mutating action on shared staging | Untested items cannot report PASS |
| Emergency change approval | Hotfix prioritized with alternate assurance | Never permits unauthorized runtime access or infinite bypass |

**Approval authority** can vary per type. A security engineer confirming an FP may lack authority to accept enterprise risk above thresholds; keep roles separate.

### 9.4. Expirations must be actively enforced

An expiry field never checked by the pipeline turns into an infinite bypass. Design must:

1. Check timestamp and approval status on every gate run.
2. Match exact gate, artifact, service, environment, and finding identity.
3. Alert before expiry per internal workflows.
4. On expiry, **never auto-renew**; revert to requiring verification/approval.
5. Audit who approved, who edited, revalidation results, and closure timestamps.
6. Once fixed and verified, close exceptions with **fix evidence** without deleting history.

Exceptions are **auditable risk decisions**. Never use a standing `BYPASS_ALL_SECURITY=true` variable in normal operations.

### 9.5. Never let one gate's exception disable the whole defense layer

Suppose the business waives CodeQL temporarily over a broken database build. That **never** permits:

- Skipping authorization unit tests.
- Skipping Semgrep while it still works.
- Skipping artifact signing/provenance.
- Ignoring previously reported confirmed BOLA.
- Skipping isolated staging for DAST.
- Turning off runtime application authorization checks.

Each exception applies solely to **one explicitly identified requirement** and one protected step—never environment-wide "bypass everything."

## 10. Integrating controls into CI without losing error signals

### 10.1. Three result layers to preserve

A sound pipeline:

~~~text
1. Scanner execution:
   exit status, logs, artifacts, duration, tool version, scan scope

2. Parser/normalizer:
   schema validation, findings, provenance, coverage report

3. Policy evaluator:
   required control coverage, triage, exception, ALLOW/HOLD/DENY
~~~

Separation prevents:

~~~text
Scanner failed
  -> parser reads empty file
  -> metrics says no results
  -> release becomes green
~~~

Never let absent data stand in for a verified negative result.

### 10.2. Capturing exit codes without silently discarding them

**Conceptual Bash** example for a Semgrep test job:

~~~bash
#!/usr/bin/env bash
set -u

# Rules/versions pre-pinned by the organization.
# Example does not install Semgrep or replace a full policy engine.
semgrep scan --config p/owasp-top-ten \
  --sarif --output semgrep.sarif .
scan_exit=$?

printf 'SCAN_PROCESS_EXIT=%s\n' "$scan_exit"

if [ ! -s semgrep.sarif ]; then
  echo "FAIL_SCAN: SARIF missing or empty" >&2
  exit 20
fi

# Preliminary check, NOT a replacement for a full JSON Schema validator.
if ! jq -e '.version == "2.1.0" and (.runs | type == "array")' \
  semgrep.sarif >/dev/null; then
  echo "FAIL_INGEST: invalid or unexpected SARIF" >&2
  exit 21
fi

# Do not automatically equate nonzero scan_exit with app flaws or security findings.
# Exit code mapping for your pinned CLI version must be confirmed first.
if [ "$scan_exit" -ne 0 ]; then
  echo "NEEDS_SCAN_STATUS_REVIEW: nonzero Semgrep exit" >&2
  exit 22
fi

echo "Execution and preliminary format checks passed."
echo "Security policy evaluation is a separate required step."
~~~

**Limitations:** This script illustrates **preserving failure causes** rather than masking exit statuses. It does not check rule counts, file counts, scan completeness, full SARIF schema, artifact permissions, or triage. Verify Semgrep flags and registry outputs on your exact pinned version. A separate trusted CI job must evaluate policy before approving merge/deploy.

### 10.3. What is wrong with indiscriminate `continue-on-error`?

CI systems offer `continue-on-error`, `allow_failure`, or optional checks. They fit exploratory checks cleanly, yet applied to mandatory security checks without an evaluator, pipelines report success even when scanners crash.

Recommendations:

- Explicitly define which jobs are **required** by environment and change risk.
- For optional checks, emit neutral/warning with reasons—never "SAST pass."
- For required checks failing technically, mark **FAIL_SCAN** and enable retries/troubleshooting.
- Any exception must pass through an **authorized evaluator** and emit audit records.
- Verify how your platform's branch protection/release rules treat check statuses, skipped jobs, and cancelled runs.

Never take a green overall pipeline as proof each security control executed. Maintain a versioned **required-check inventory**.

### 10.4. Scope must be verified before PASS

Real validators check more than "file exists":

| Check | Example |
|---|---|
| Tool invocation | Exact executable, version, ruleset/query suite |
| Revision | Semgrep/CodeQL analyzed exact commit/build |
| Source coverage | Expected Java controllers and services scanned |
| Parse | Valid SARIF/native report, un-truncated by timeout |
| Rule availability | Ruleset has required rules or compatible policy version |
| Query database | CodeQL extractor/build captured all required modules |
| PR context | Compatible base/head when comparing new findings |
| Findings | Sufficient location/flow/rule and triage data for gate |
| Privilege | Runner holds no unnecessary secrets from untrusted PRs |
| Output protection | Reports leak no tokens, cookies, or PII into public logs/artifacts |

A SARIF with 0 results alongside **failing run health** must report insufficient data. If raw reports lack scan health details, capture them from a **trusted wrapper/runner** rather than guessing from alert counts.

### 10.5. Managing timeouts and retries

Retrying read-only scanners on the same revision helps on transient connectivity blips. Still:

- Bound retry count and total max duration.
- Log all retry attempts, not merely the last one.
- Never retry deterministically broken rulesets or unbuildable projects endlessly.
- Never auto-retry DAST requests with **side effects**, especially POST/PATCH/DELETE after response timeouts when server state is unknown.
- Avoid aggressive retries that overload staging, trigger 429s, or create noisy findings.
- When retries fail, apply policy fail-open/fail-closed explicitly rather than hiding outputs.

Authenticated DAST jobs should check **identity and sessions** before/after long phases; if sessions drop, mark coverage incomplete instead of hammering through 302/401s.

### 10.6. Protecting the quality gate trust boundary

Fork PRs can hold malicious build scripts, rule configs, or executable dependencies. If upload jobs need high privileges, never run untrusted PR code in the same context holding deploy tokens or production secrets.

Typical safeguards:

1. Scan PRs with least privilege in isolated runners.
2. Keep production secrets out of untrusted-code jobs.
3. Load mandatory rulesets/policies from trusted sources, or require independent review on edits.
4. Trusted publishers accept only validated structure, scope, and provenance—never executing shell scripts from PR artifacts.
5. Never let a PR-authored "policy override" file waive the gate.
6. Audit approvers and the exact protected revision.

**Fail-closed is meaningless** if an attacker can edit the PR workflow file to skip required jobs.

## 11. Emergency releases and break-glass: avoiding both extremes

### 11.1. Urgent patches may need a separate track

Suppose production has a confirmed authorization bypass letting unauthorized users access test data in a live instance. The team has a tightly scoped hotfix while an external CodeQL analysis service suffers an outage. Two opposing risks collide:

**If unconditionally fail-open:** The patch could introduce new bugs, or unreviewed code could deploy.

**If fail-closed with zero emergency path:** Risk-reducing patches stall, leaving known vulnerabilities exposed.

The answer is a **pre-designed break-glass workflow**, never a hidden "skip all tests" toggle. It demands alternate controls, explicit approvals, and expiration.

### 11.2. Preconditions before proposing break-glass

- Genuine **emergency incident** or operational need confirmed by the owner.
- Exact patch, commit, artifact, service, and environment identified.
- **Minimal change**, independent reviewer, and targeted tests covering the risk.
- All still-healthy checks must run; never drop the whole suite over one scanner's outage.
- Appropriate **rollout/canary/rollback** plan; never assume rollback is always safe for migrations or data.
- Authorized approver signs off with timestamp and rationale.
- Deadline to rerun scanners, triage outputs, and remediate new findings.
- If compensating checks fail to protect sensitive data, **do not** use urgency as an excuse to bypass.

### 11.3. Illustrative workflow

~~~mermaid
flowchart TD
    A[Hotfix or emergency rollback] --> B[Weigh delay risk vs. deploy risk]
    B --> C{Can required tools run in time?}
    C -->|Yes| D[Run normal gate]
    C -->|No| E[Mark FAIL_SCAN; never convert to PASS]
    E --> F[Obtain authorized emergency approval]
    F --> G{Suitable alternate assurance and controls exist?}
    G -->|No| H[Do not promote; seek other mitigation]
    G -->|Yes| I[Deploy limited scope/canary if permitted]
    I --> J[Observe, enforce rollback criteria, audit]
    J --> K[Backfill scan + triage within deadline]
    K --> L[Close exception with evidence or open remediation]
~~~

The diagram does not mean every hotfix needs a canary; an urgent rollback may require swift action. The core point is an **auditable, bounded decision path**, never silently passing over tool errors.

### 11.4. What must an emergency record answer?

| Field | Required detail |
|---|---|
| Incident/change ID | Event/urgent need and owner |
| Risk of delay | Harm if not fixed immediately |
| Risk of change | Risks of shipping an incompletely checked patch |
| Missing evidence | Which gate failed, technical cause, scope |
| Alternate assurance | Code reviews, targeted tests, other relevant scans |
| Protected action | Merge main, promote artifact, or production rollout |
| Artifact and deployment | SHA, build ID, environment, rollout ring |
| Approval | Authorized approver, timestamp, tier |
| Compensating controls | Feature/traffic caps, monitoring, rollback if feasible |
| Expiry/backfill | Deadline to finish required scans and review findings |
| Postmortem | Why the scanner failed and how to curb recurrence |

If post-deploy backfill uncovers a serious new bug, teams need an **impact-driven response plan**, not just repainting the old check color. That may mean disabling features, rolling forward a patch, or rolling back after checking data safety.

### 11.5. Tiered fail-open without letting the whole system slide

~~~text
Experimental PR:
  Optional exploratory DAST times out -> warn, do not block dev merge

Main PR:
  Required CodeQL fails -> hold, or separate approved exception

Staging:
  Authorization regression tests must pass before promotion

Production release:
  Promote only artifacts with provenance and required assurance,
  or explicit emergency approval
~~~

**Passing a lower tier never passes higher tiers automatically.** If a dev PR failed open on an optional test, staging/release promotions still enforce every gate required at those checkpoints.

### 11.6. Gate bypass vs. production rollback

Gates should not mechanically block **system-saving recovery actions**. Rolling back to a verified stable build can cut blast radius faster than waiting on scanners, yet check:

- Does the rollback image contain older fixed bugs or incompatible DB schemas?
- How does rollback affect in-flight transactions?
- Could a feature flag disable risk more safely than reverting the entire release?
- Is the emergency deployment audited?
- Which post-deploy checks must run immediately?

In live operations, **operational continuity decisions** rest with service owners and security/release authorities; this lesson neither prescribes "always rollback" nor "always roll forward."

## 12. Testing the quality gate itself before trusting it

### 12.1. Quality gates need negative tests

A gate built to stop security violations that has never been tested with a failing mock output may be **completely broken**. Build fixtures with known outputs and statuses:

| Test | Mock input | Expected |
|---|---|---|
| T01 | SAST finishes full scope, zero findings | PASS_SCAN, then evaluate remaining gates |
| T02 | Required CodeQL process errors | FAIL_SCAN, never "0 findings" |
| T03 | Malformed SARIF | FAIL_INGEST/HOLD |
| T04 | CodeQL missing module due to build skip | FAIL_COVERAGE/HOLD if module required |
| T05 | Confirmed new P1 on artifact | DENY/FAIL_SECURITY |
| T06 | Unreviewed INFO Semgrep pattern | NEEDS_REVIEW/warn per policy, not confirmed |
| T07 | Optional exploratory scan timeout on dev branch | ALLOW_WITH_WARNING + follow-up |
| T08 | Same optional scan timeout before R3 release where required | HOLD |
| T09 | Exception matches finding, valid approval and expiry | Conditional approval in scope |
| T10 | Expired exception, wrong artifact, or missing approver | HOLD/DENY, no auto-renewal |
| T11 | PR edits policy file to disable scan | Trusted policy validation catches it |
| T12 | Required DAST session expired | BLOCKED_AUTH, never PASS |
| T13 | Legacy flaw absent because rule disabled | OUT_OF_COVERAGE, not FIXED_VERIFIED |
| T14 | DAST hits 429 after many requests | INCONCLUSIVE with rate-limit handling, no brute force |
| T15 | Optional tool upgraded with altered output schema | WARN/FAIL_INGEST, upgrade owner assigned |

Run these in a **pipeline sandbox or policy-engine harness**; never intentionally break production, leak tokens, or cause real outages.

### 12.2. Safe fault injection for gates

In test environments, simulate:

- Scanner binary exits nonzero yet still writes an empty structured report.
- Scanner finishes cleanly yet truncates the SARIF file.
- Query pack contains only one rule, dropping critical rules.
- Source scope points to a directory with zero code.
- PR metadata lacks head commit.
- Exception record expires at an exact UTC boundary.
- DAST test account session expires before hitting private routes.
- Finding was triaged FP, yet the code path subsequently changed.

Verify **every state surfaces properly on check dashboards**; an internal engine returning HOLD while branch protection still lets merges proceed is not a working gate.

### 12.3. Testing scanner resilience

| Operational problem | Resilience design |
|---|---|
| Registry/rule source outage | Use approved pinned versions safely; never fetch unverified builds |
| Runner resource exhaustion | Increase sizing, optimize scans, partition by module while keeping context |
| Tool timeout | Bounded retries and log causes |
| External service rate limits | Proper backoff, never spam |
| Oversized report files | Appropriate artifact storage, safe streaming/validation |
| Slow database builds | Trusted caches, proper project build setup |
| Invalid credentials | Fix identity/permissions; never bypass with broad admin access |
| Excessive false positives | Improve ruleset quality, standardize triage, bounded suppressions |

Chronic instability belongs in the ops backlog: a flaky fail-closed gate drives developers to disable it. **Improving security tooling reliability is itself security engineering.**

### 12.4. Testing the no-false-green rule

Create a fixture where CodeQL fails to build and a wrapper accidentally writes a SARIF with empty results. Correct assertion:

~~~text
codeql_process_status = ERROR
codeql_scan_complete = false
codeql_results_count = UNKNOWN
codeql_coverage = INCOMPLETE
gate_decision = HOLD if CodeQL is required
~~~

**Wrong** assertion:

~~~text
codeql_results_count = 0
gate_decision = ALLOW
dashboard_message = "No vulnerabilities found"
~~~

Keep this in the policy engine's regression suite just like application unit tests.

### 12.5. Testing audit logging

Every decision must trace:

- Policy version/hash and who may edit it.
- Artifact/revision/deployment and protected step.
- Required vs. optional checks applied.
- Scan result/coverage and source data health.
- Findings/triage/priorities used.
- Exceptions, approver, scope, expiry, and compensating controls.
- Final verdict, timestamp, confirmer, and next actions.

Audit logs need not store **raw tokens, PII bodies, or secrets** as proof. Reference access-controlled evidence stores, redacted data, and verifiable metadata.

## 13. Five end-to-end scenarios for choosing gates

### 13.1. Scenario A — Dev-branch PR, optional SAST errors

**Context:**

~~~text
Service: internal-demo
Environment: dev branch
Asset tier: R1
Change: adds demo feature touching no production data
Semgrep required light rules: PASS
CodeQL deep scan exploratory: TOOL_TIMEOUT
Unit tests: PASS
~~~

**Suggested decision:** May **ALLOW_WITH_WARNING** for merging to the dev branch, barring direct production release. Record:

- CodeQL deep scan **failed to run validly**; never report CodeQL PASS.
- Ticket tracking and retry before main merge or promotion.
- Assigned to pipeline/tool owner.
- Main/release still requires deep scan if policy marks it REQUIRED.

**Why not always HOLD?** If the check is genuinely optional here and risks are contained, letting experiments advance avoids friction without accepting production risk.

**Why not ALLOW everywhere by default?** Data, exposure, and actions change downstream. A dev-branch exception never grants promotion rights for that build.

### 13.2. Scenario B — PR altering authorization policy on main

**Context:**

~~~text
Service: reports-api
Environment: PR -> main
Asset tier: R3, private multi-tenant data
Change: edits Spring SecurityFilterChain and ownership checks
Semgrep: PASS scan health, 1 candidate requires review
CodeQL: FAIL_BUILD, no reliable output
Authz integration fixture tests: NOT_RUN
~~~

**Suggested decision:** **HOLD/FAIL_CLOSED** on main merge gate. At least two required checks failed: CodeQL and authorization regression tests. Semgrep running cannot compensate when policy requires distinct checks.

Next steps:

1. Fix CodeQL build/extraction, verify full modules and query packs.
2. Seed `MEMBER_A`/`MEMBER_B` fixtures with clear owners and tenants.
3. Run positive/negative authz tests on the exact PR revision.
4. Triage the Semgrep candidate; check whether guards exist in filters/services or are truly missing.
5. Only when required evidence completes does policy evaluate merge or authorized exceptions.

**Never** cite a 403 blocked externally by WAF/CSRF as proof that service object authorization works. Confirm tests reached the actual boundary under verification.

### 13.3. Scenario C — Staging DAST failed authentication

**Context:**

~~~text
Service: catalog-api
Environment: staging
Asset tier: R2
ZAP context: right host
Session status: token expired after 10 minutes
Private coverage: 4 of 20 routes
Alert count: 0
Release requirement: authenticated access checks on all 20 routes
~~~

Appropriate output:

~~~text
scan_health = PARTIAL
authenticated_test_coverage = 4 / 20 = 20%
blocked_cases = 16
security_result = INCONCLUSIVE
release_gate = HOLD
~~~

Never use **0 alerts** as an answer for 16 untested routes. Add token refresh in the test harness, log in with authorized test accounts, split scans across sessions, or run contract integration tests. Never substitute real admin accounts or run active scans on destructive endpoints.

If authenticated scanning was initially an **exploratory optional check** for a preview environment, policy may let preview pass while recording full coverage gaps and keeping the release gate mandatory downstream.

### 13.4. Scenario D — New rule triggers hundreds of alerts

**Context:**

~~~text
PR: edits search logic only, did not touch logging
Rule pack: bumped from r4 to r5
Finding count: jumped from 5 to 205
New rule: flags every log call potentially containing sensitive data
Triage: mostly unverified
~~~

Mistake 1: **Block every PR** immediately because alerts topped 200, regardless of whether they pre-dated the PR.

Mistake 2: **Disable the rule or fail-open entirely** because it is noisy.

Proper handling:

- Record rulesets r4/r5 and scan scope; mark **first-observed-after-rule-change**.
- Review positive/negative samples, sensitive sources, actual log levels, masking, and reachability.
- Separate PR-introduced bugs from newly surfaced legacy debt and rule FPs.
- Consider staged rollout: new rules run **warn + bounded triage** during calibration, promoting to required once rules and policy mature.
- For high-impact findings with clear evidence, act immediately rather than waiting to triage every alert.

**Lesson:** Fail-closed works for trusted checks with clear blocking criteria; uncalibrated rules should often start in **observe** mode so noisy FPs do not push developers to disable gates.

### 13.5. Scenario E — Urgent hotfix during scanner outage

**Context:**

~~~text
Service: payments-api
Environment: production release
Asset tier: R3
Existing defect: confirmed authorization bypass
Patch: blocks unauthorized request path, 8-line service code diff
Scanner outage: CodeQL service unavailable
Semgrep: completed
Focused authorization tests: PASS in test environment
Threat: delaying hotfix prolongs exposure
~~~

You cannot simply say "R3 should fail-closed" and stop, nor rush through because "only 8 lines changed." Emergency workflow:

1. Owner weighs **risk of delay** vs. **risk of change** with evidence.
2. Verify exact patch, commit, artifact, and designated reviewer review.
3. Run all remaining healthy checks and authorized targeted tests.
4. Confirm temporary containment if available (e.g., locking non-essential features).
5. Authorized authority grants a **bounded break-glass**, if policy allows.
6. Monitored rollout with proper rollback/mitigation plan.
7. Rerun CodeQL, triage outputs, and close exception by deadline.

If data shows the patch is insufficient or rollback is hazardous, pick a different mitigation instead of deploying. Decisions require **recorded evidence and accountability**, never automatic inference from a scanner outage.

### 13.6. Scenario F — Findings differ across environments

Suppose Semgrep flags a file-handling call, staging DAST fails to reproduce path traversal, and production runs an older build:

| Source | Scope | Observation |
|---|---|---|
| Semgrep | PR commit c50 | Path join needs review |
| CodeQL | Main commit c46 | No endpoint flow observed |
| ZAP | Staging build c48 | 404 on test route |
| Production | Build c40 | Unverified |

There is no basis to merge these into "verified safe" or "exploited." Check:

- Do they target the same **revision**?
- Did the route/handler exist in every build?
- Were SAST rule packs and scopes aligned?
- Did DAST use the right URL, identity, path, and fixture?
- Was the 404 from a gateway/feature flag or different deployment?

**Gate decision:** If required release evidence is absent, **HOLD per policy** or seek exception review; never use a staging c48 404 to declare production c40 safe.

## 14. Measuring quality gate reliability and effectiveness

### 14.1. Watch both quality and availability

| Metric | Suggested definition | Watch-out |
|---|---|---|
| Required scan completion rate | Required checks passing scan health / expected required checks | Not the rate of secure apps |
| Fail-open count | Passes granted despite incomplete check evidence | Separate optional checks from approved overrides |
| Fail-open exposure time | Duration from pass until backfill/exception closure | Often matters more than raw count |
| Gate false-block rate | HOLD/DENY decisions found wrong after review | Separate scanner FPs from policy bugs |
| Gate miss / escaped issue | Post-release verified issue missed by relevant gate | Root-cause to expose coverage gaps |
| Scan flakiness | Runs failing from tool/infra faults unrelated to source | Prioritize reliability fixes |
| Mean time to triage | Time from alert to valid verdict | Define conventions for inconclusives |
| Exception expiry compliance | Exceptions resolved on or before expiry | Expired ones never auto-close as fixed |
| Security regression rate | Previously `FIXED_VERIFIED` issues reappearing with proof | Requires cohorts and observation windows |
| Decision audit coverage | Decisions holding full policy, evidence, owner, scope | Verify integrity, not mere form completion |

### 14.2. Denominators must match

Monthly example:

~~~text
Required CI checks expected: 200
Completed with sufficient evidence: 188
Failed/partial checks: 12
Of those 12:
  held for remediation: 8
  approved bounded exceptions: 2
  optional-only warnings incorrectly counted here: 0
  pending decision: 2

Security findings:
  30 new source alerts
  20 issue candidates after deduplication
  14 reviewed
  6 confirmed
  5 false positive
  3 inconclusive
  6 not reviewed
~~~

**Required scan completion rate** = 188 / 200 = **94%**. False-positive rate **among 14 reviewed issues** = 5/14 ≈ **35.7%**. That does not mean "35.7% of releases were wrongly blocked," because units differ: *issues* vs. *gate decisions*. Measure each layer separately.

### 14.3. Tracking exception quality

Beyond counts, monitor:

- Do exceptions match scope and approvers?
- Are expiration windows reasonable?
- Do backfill scans and triage happen once tools recover?
- Did any waived finding later cause a real incident?
- Which steps repeatedly request the same exception, signaling a misfit gate?
- Did a dev-branch pass accidentally carry over to release?
- Was any exception edited in text without updating automated evaluators?

If fail-open counts climb alongside scanner outages and production findings, investigate correlations; **never infer causation** from two chart lines alone.

### 14.4. Dashboards with contextual decisions

A useful summary table:

| Release | Asset tier | Required gate health | Security findings | Exception | Decision |
|---|---|---|---|---|---|
| r101 | R1 | SAST complete | Zero findings over threshold | None | ALLOW |
| r102 | R2 | CodeQL build error | Semgrep candidate | None | HOLD |
| r103 | R2 | Scans complete | Reviewed false positive | Scoped FP suppression | ALLOW |
| r104 | R3 | DAST auth blocked | Unknown private API coverage | None | HOLD |
| r105 | R3 | CodeQL outage | Confirmed bug hotfixed, focused test passed | Bounded emergency approval | CONDITIONAL |

The table illustrates mock data, not actual releases. A `CONDITIONAL` decision must drill down into **exception, expiry, approver, and evidence** so readers never mistake it for normal PASS.

### 14.5. Improving gates from measured signals

| Observed problem | Appropriate improvement |
|---|---|
| SQL rule noisy with false positives | Improve dataflow, sanitizers, fixtures, rule reviews |
| CodeQL timing out repeatedly | Optimize build/DB, runner resources, trusted caches |
| ZAP clean yet losing auth | Check login/session indicators and per-role coverage |
| Exceptions never expiring | Enforce expiry in evaluator, audits, and reviews |
| PRs routinely blocked by legacy debt | Better baselines/dedup/correlation, dedicated backlog SLAs |
| Releases blind-spotted by config edits | Check effective deployment configs and DAST smoke |
| Green builds despite scanner errors | Separate execution/parse/policy; test with scanner-failure fixtures |
| Emergency bypasses becoming routine | Review service-level risk, fix tooling reliability and approvals |

**Gate reliability is an engineering capability you improve iteratively**, not a one-time config decision.

## 15. Practice exercise: choosing fail-open/fail-closed from evidence

### 15.1. Context

A DevSecOps team owns three lab services:

| Service | Hypothetical asset tier | Environment | Assets/data |
|---|---|---|---|
| demo-catalog | R1 | Dev and preview | Mock product data, zero production secrets |
| reports-api | R2 | Main PR and staging | Test business reports, owner-based authz |
| payments-api | R3 | Release/production | Sensitive business resources, high-risk operations |

Hypothetical policies:

~~~text
P1 — Never promote to production if required controls are missing
     or a confirmed high-impact security violation exists.
P2 — Failed required scanners must record FAIL_SCAN, never 0 alerts.
P3 — Exploratory optional scans on dev may ALLOW_WITH_WARNING,
     provided an owner and downstream requirement exist.
P4 — Time-bound exceptions apply only to exact gate/environment/artifact,
     needing approver, evidence, and compensating controls.
P5 — Destructive DAST actions must never run on production.
P6 — Urgent hotfixes follow a separate break-glass workflow with audit,
     alternative assurance, and post-release backfill.
~~~

In this exercise, all records are **completely hypothetical**. No tools or live APIs need to be invoked.

### 15.2. Task A — Classify signals

Assign one of **PASS_VALIDATED, FAIL_SCAN, INCONCLUSIVE, NEEDS_TRIAGE, FAIL_SECURITY, BLOCKED_SCOPE** to:

| Case | Source | Input |
|---|---|---|
| A1 | Semgrep | Run completed, full files/rules, no findings above threshold |
| A2 | CodeQL | Database build failed, no SARIF created |
| A3 | ZAP | Could not access private API because test token expired |
| A4 | Semgrep | SQL string concatenation pattern, unclear if user-controlled |
| A5 | Integration test | `MEMBER_B` reads `MEMBER_A`'s mock report without sharing perms |
| A6 | DAST | Scanner tries calling `POST /admin/shutdown` on shared staging, out of scope |
| A7 | CodeQL | Zero findings because module was mistakenly excluded |
| A8 | Scanner wrapper | Valid JSON SARIF file, yet the run never completed |

For each case, explain why **alert count alone** cannot determine status.

### 15.3. Task B — Choose gates per action

Apply policies P1–P6:

1. Dev PR on `demo-catalog`: optional CodeQL timed out, Semgrep/light tests passed.
2. Main PR on `reports-api`: CodeQL is required, hit build error.
3. Staging on `reports-api`: DAST lost session, covered only 5/25 private routes.
4. Production release `payments-api`: confirmed BOLA via fixture, unfixed in current code.
5. Production release `payments-api`: new INFO rule flags unreviewed legacy code; other required checks passed.
6. Main PR `reports-api`: Semgrep finding verified FP on exact code/commit, valid suppression.
7. Release `reports-api`: CodeQL exception expired yesterday.
8. Hotfix `payments-api`: CodeQL outage, tiny code diff, targeted tests passed, owner approved emergency.

For each, choose **ALLOW, ALLOW_WITH_WARNING, HOLD, DENY, BREAK_GLASS_CANDIDATE** and state **which action** is blocked or permitted. Never treat `BREAK_GLASS_CANDIDATE` as self-granted deploy permission.

### 15.4. Task C — Separate findings from scan health

Given manifest:

~~~json
{
  "environment": "main_pr",
  "assetTier": "R2",
  "revision": "EXAMPLE-COMMIT-51",
  "scans": {
    "semgrep": {
      "execution": "COMPLETED",
      "coverage": "COMPLETE",
      "candidateFindings": 4
    },
    "codeql": {
      "execution": "FAILED_BUILD",
      "coverage": "UNKNOWN",
      "candidateFindings": null
    }
  },
  "triage": {
    "confirmedHighImpact": 0,
    "needsReview": 4
  }
}
~~~

Write conclusions for **`scan_health_decision`**, **`finding_triage_decision`**, and **`release_decision`**. Why must `candidateFindings: null` never become `0`? If CodeQL were optional on a dev branch, how could the decision change?

### 15.5. Task D — Assessing risk of a new rule

The team upgrades the Semgrep rule pack. Before upgrade: 10 findings; after upgrade: 120 findings. Most new alerts flag API logging calls, with zero matching code changes.

Propose:

- Separating rule-induced findings from code-induced bugs.
- Using fixtures/triage to control false positives.
- Time-bound **observe/warn** policies while calibrating rules.
- When immediate blocking is still needed even before the rule becomes globally required.
- Tracking confirmed findings while preserving scope/ruleset metadata.

Answers like "disable the rule forever" or "block all PRs permanently" are unacceptable.

### 15.6. Task E — Designing a time-bound exception

Suppose `reports-api` promotes to a **test ring with zero real data** while an extended DAST check (optional in test rings) timed out. Integration authz checks and artifact integrity passed. Draft the record:

~~~text
exceptionId, service, environment, protectedAction, artifactRevision,
specificControl, reason, evidenceRefs, impactAssessment,
compensatingControls, approver, approvedAt, expiresAt,
followUpOwner, followUpAction, status
~~~

State conditions forcing rejection: missing approver, different environment, different artifact, past expiry, missing compensating controls, or trying to waive a hard invariant.

### 15.7. Task F — Presenting an emergency hotfix

A production authentication bug is verified and needs urgent patching. CodeQL is unavailable due to scan-infra outage. The team has a small patch, passing unit tests and sandboxed authenticated regressions, and healthy Semgrep.

Write an **eight-step** workflow from risk-of-delay assessment, code review, approval, mitigation, rollout, to post-deploy backfill. List at least **three reasons** a team might still reject break-glass (e.g., patch misses root cause, approver lacks authority, insufficient rollback/containment).

### 15.8. Task G — Computing gate metrics

Over a period:

| Metric | Count |
|---|---:|
| Expected required check executions | 150 |
| Required checks completing full scope | 138 |
| Required checks errored/missing coverage | 12 |
| Among 12 failures: approved exceptions | 3 |
| Among 12 failures: held | 7 |
| Among 12 failures: pending decision | 2 |
| Source alerts | 40 |
| Canonical issue candidates post-dedup | 25 |
| Triaged | 16 |
| Confirmed | 8 |
| False positive | 5 |
| Inconclusive | 3 |
| Untriaged | 9 |

Compute:

1. Required scan completion rate.
2. Approved exception rate among the **12 required failures**.
3. False-positive rate across the **16 triaged issues**.
4. Confirmed rate across the **16 triaged issues**.
5. Why can you not report "40 vulnerabilities" or "92% secure application"?

### 15.9. Task H — Testing the policy engine

Design at least **six fixtures** for the quality gate:

- Required scanner crashes yet emits structured empty output.
- Optional scanner times out on a dev PR.
- Required DAST fails to log into test account.
- Confirmed high-impact finding on release.
- Expired exception and exception lacking approver.
- PR code attempts editing policy to bypass required checks.

For each fixture, list input, expected policy decision, reason code, and how to confirm UI/branch protection genuinely blocks or warns.

### 15.10. Task I — CI trust boundaries and permissions

An external contributor opens a PR modifying both Java source and CI workflows. The team wants a runner holding deploy tokens to build CodeQL and upload reports.

Analyze:

1. Which steps could execute PR-controlled code (build scripts, plugins, dependencies)?
2. Why must deploy permissions and secrets stay out of jobs analyzing untrusted PR code?
3. Where must trusted rulesets/policies reside?
4. If a trusted publisher job is needed, what **may it do and never do**?
5. If upload fails because fork events lack write permissions, should the security gate pass automatically?

### 15.11. Task J — Deciding on a build with two distinct issues

Staging build `b100` has one unverified high-severity SAST finding and DAST confirmed `MEMBER_B` accesses `MEMBER_A`'s object. The release manager wants to promote `b100` to production because unit tests are green.

Complete the decision record:

~~~yaml
# Exercise template only, filled in by learner.
artifact: b100
environment: production_release
decision: "<ALLOW/HOLD/DENY>"
scan_health: "<...>"
confirmed_security_issues: ["<...>"]
unconfirmed_candidates: ["<...>"]
required_evidence_gaps: ["<...>"]
approver_needed: "<...>"
next_actions: ["<...>"]
~~~

Explain why passing unit tests and an uncertain SAST finding **do not negate** a confirmed DAST object-authorization flaw. Propose fix and synthetic-data verification steps before release.

### 15.12. Answer key

**A — Signals:**

- A1: `PASS_VALIDATED` for Semgrep within scanned scope.
- A2: `FAIL_SCAN`; finding count unknown.
- A3: `INCONCLUSIVE/BLOCKED_AUTH`; private coverage missing.
- A4: `NEEDS_TRIAGE`; pattern alone does not prove real taint.
- A5: `FAIL_SECURITY` if test case verified right owner/role/fixture and exceeded policy.
- A6: `BLOCKED_SCOPE`; never call destructive endpoints to inflate coverage.
- A7: `FAIL_SCAN` or `FAIL_COVERAGE`; missing findings ≠ fixed.
- A8: `FAIL_SCAN/INCOMPLETE`; valid JSON does not prove scan completion.

**B — Decisions:**

1. `ALLOW_WITH_WARNING` for **dev merge**, if genuinely optional with downstream requirement.
2. `HOLD` on **main merge** due to missing required CodeQL.
3. `HOLD` before **release** when auth testing is required; staging exploration may record `INCONCLUSIVE` and continue staging use if policy allows.
4. `DENY` production promotion over confirmed BOLA.
5. `NEEDS_TRIAGE/HOLD` pre-production if plausible impact matters and requires review; never auto-DENY on INFO rule alone.
6. `ALLOW` when scoped FP suppression and remaining required gates pass.
7. `HOLD` because exception expired; seek reapproval or rerun gate.
8. `BREAK_GLASS_CANDIDATE`; `CONDITIONAL` only with approval, compensating controls, and backfill workflow. Never self-authorize over small diff size.

**C — Three layers:** Required CodeQL failed → `scan_health_decision=FAIL_SCAN`; four Semgrep candidates → `finding_triage_decision=NEEDS_REVIEW`; main merge → `release_decision=HOLD`. Null means unmeasured data. If CodeQL were optional on a dev branch, `ALLOW_WITH_WARNING` is possible without claiming CodeQL PASS and keeping downstream obligations.

**D — New rule:** Save r4/r5, compare same revision/scope, tag first-observed-by-rule; use fixtures, sample triage, bounded observation window. Clear high-impact findings may still require hold. Never strip all rules or let everything pass just because most alerts are FPs.

**E — Exception:** Record must match exact gate, service, artifact, test-ring environment, approval, expiry, and compensating controls; lacking any mandatory field leaves it PENDING/REJECTED. Exceptions never port to production solely because both share source code.

**F — Emergency:** Weigh delay risk, minimize change, independent review, targeted tests and healthy remaining scans, authorized approval, rollout/containment plan, monitoring and rollback criteria, backfill CodeQL/triage, and close exception. Reject if patch misses root cause, lacks authority, or lacks adequate data protection.

**G — Math:** Required completion = **138/150 = 92%**; approved exceptions among required failures = **3/12 = 25%**; false positives among triaged = **5/16 = 31.25%**; confirmed among triaged = **8/16 = 50%**. 40 is **source alerts**, containing duplicates and unverified items; 92% measures scan health, not "application safety."

**H — Tests:** Required scanner crash, empty SARIF, and required auth failure must HOLD/FAIL_SCAN/BLOCKED; optional dev timeout is WARN; confirmed release breach is DENY; expired/unapproved exceptions reject; PR policy edits demand trusted reviews. Tests verify both **decision records** and **platform enforcement**.

**I — CI trust:** Builds execute PR-controlled code. Run scans in least-privilege runners without deploy secrets; protect policies in trusted sources. Trusted publishers validate and publish verified outputs without executing PR scripts. Upload permission errors must yield `BLOCKED_PUBLISH` or alternate handling—never `PASS_SECURITY`.

**J — BOLA:** `DENY/HOLD` production promotion due to **confirmed object-level authorization violation** on exact build/fixture. Triage SAST candidate separately. Passing unit tests proves only what those assertions tested. Fix owner/tenant guards, run positive/negative account tests, rescan, and verify deployed build prior to release decision.

### 15.13. Practice completion criteria

- Clearly define the protected action when discussing fail-open/fail-closed.
- Distinguish scanner failure, missing scope, candidates, and confirmed violations.
- Select modes by asset/environment/change risk and explain trade-offs.
- Never treat 0 alerts or valid JSON files as security PASS proof.
- Never rely on generic, expired, or unapproved exceptions.
- Explain how to isolate runners from untrusted PRs.
- Plan safe authz fixtures/DAST without forcing destructive scans.
- Compute scan health and FP metrics with accurate denominators.
- Design at least one negative test proving the gate genuinely blocks when needed.

## 16. Checklist for selecting and operating quality gates

### Policy definition

- [ ] Clearly defined **which action** the gate protects: merge, promote, deploy, etc.
- [ ] Every control has an ID, owner, purpose, and clear PASS criteria.
- [ ] Required vs. optional checks are defined **by environment, asset, and change risk**.
- [ ] Scanner outages, incomplete coverage, unconfirmed findings, and confirmed violations are separated.
- [ ] Organization agreed on triage/priority thresholds rather than blindly adopting tool severities.
- [ ] UNKNOWN/NOT_RUN never auto-converts to zero findings or PASS.
- [ ] Rules exist for unknown environments and invalid policy versions.
- [ ] Precedence when policy rules conflict is tested.
- [ ] Explicit boundary exists between **CI quality gates** and **runtime enforcement points**.
- [ ] CI fail-open never justifies disabling runtime authorization.

### Risk level and environment

- [ ] Classified synthetic data, business data, PII/secrets, and critical assets.
- [ ] Assessed exposure across endpoints, principals, assets, and deploy rings.
- [ ] Risk-of-change evaluated distinctly from risk-of-service.
- [ ] Pre-production mandatory controls explicitly listed.
- [ ] Dev fail-open paths never carry over to staging/production.
- [ ] Approved plans exist for hotfixes, rollbacks, or feature isolation.
- [ ] Evidence confirms compensating controls match the risk rather than existing only on paper.
- [ ] Canary/rollback never treated as erasing irreversible data-exposure risk.

### Scan health and evidence

- [ ] Semgrep, CodeQL, and related scanners use verified versions/rulesets.
- [ ] Scanner exit statuses are preserved and classified, never erased by error-swallowing commands.
- [ ] Reconciled build, modules, files, languages, and rule scope against expectations.
- [ ] SARIF/native reports parsed/validated and bound to exact commits/artifacts.
- [ ] Scans verified as properly finished, not merely producing non-empty files.
- [ ] Empty results separated from scanner errors or insufficient scope.
- [ ] Rule-update findings separated from real code-change issues.
- [ ] Rules/test fixtures exist proving detectors and policy engine actually work.
- [ ] Timestamps and raw report origins retained for traceability.
- [ ] Sensitive tokens, cookies, snippets, or HTTP bodies masked in logs/artifacts.

### DAST and runtime checks

- [ ] Host, revision, roles, objects, and test environment confirmed.
- [ ] Positive controls prove test accounts reach functional scope properly.
- [ ] Session drops, login 302s, or widespread 401s never emit DAST PASS.
- [ ] Route/method/role coverage carries explicit denominators.
- [ ] 429s, timeouts, and 5xx handled with bounded retries/rates.
- [ ] Never actively probe destructive actions on production or out of authorized scope.
- [ ] Authorization or mutating tests use isolated fixtures, rollbacks, and owner approval.
- [ ] Unrun DAST reports clear `BLOCKED/INCONCLUSIVE` statuses rather than disappearing.

### Exceptions and emergency paths

- [ ] Exceptions bind strictly to exact control/finding, step, artifact, and environment.
- [ ] Risk rationale, authorized approver, and expiration exist.
- [ ] Verified compensating controls and follow-up actions exist.
- [ ] Exceptions never auto-renew and never override hard invariants beyond approval authority.
- [ ] False-positive alerts carry evidence refuting the specific detection hypothesis.
- [ ] Emergency paths have owners, alternative assurance, and audit trails.
- [ ] Rollout/rollback plans are validated rather than assuming rollback always works.
- [ ] Required scans skipped in emergencies get backfilled, triaged, and closed.
- [ ] Fail-open/exception rates and durations are monitored to avoid normalizing them.

### CI integrity and operations

- [ ] Untrusted PRs run in least-privilege runners with zero deploy secrets.
- [ ] PR source code, build scripts, and scanner rules are treated as untrusted inputs.
- [ ] Mandatory policies/rulesets reside in trusted sources with change review.
- [ ] Trusted publishers never run PR scripts/artifacts.
- [ ] Branch protection or release controllers genuinely enforce `HOLD/DENY` states.
- [ ] Tests cover scanner crashes, malformed reports, missing scope, and expired exceptions.
- [ ] Alerts fire if a mandatory check is skipped or policy fails to load.
- [ ] Decision records store policy version, artifact SHA, reasons, owner, and evidence refs.
- [ ] Dashboards measure distinct units: source alerts, issues, runs, exceptions, and gate decisions.
- [ ] Periodic reviews evaluate rule quality, scanner stability, and delivery delay costs.

## 17. Quick-decision cheat sheet

| First question | If the answer is "no" | Action |
|---|---|---|
| Are exact action and environment known? | Cannot choose the right gate | HOLD/REQUEST_CONTEXT before release |
| Does a valid approved policy exist? | Cannot determine required controls | HOLD or escalate to policy owner |
| Do required scanners provide sufficient evidence? | Unknown if vulnerabilities exist | FAIL_SCAN, fix/retry, or authorized exception |
| Is a finding verified? | Cannot assign confirmed severity arbitrarily | NEEDS_TRIAGE, assess impact/exposure |
| If confirmed, does it exceed threshold? | May fit backlog or appropriate waiver | Apply risk policy and owner/SLA |
| Does exception match scope, approver, expiry? | Cannot bypass gate | HOLD/REAPPROVAL |
| If this step fails open, do downstream gates still guard? | Gaps could reach production | Never fail-open unconditionally |
| Is the chosen action auditable and tested? | Operationally untrustworthy gate | Add reason codes, tests, and audit |

**Short rule:** When passing signals are absent, **never record PASS**. When proceeding is acceptable under risk and policy, record **ALLOW_WITH_WARNING or EXCEPTION** with evidence. When potential impact is high, controls are mandatory, or risk is verified, **HOLD/DENY** the exact protected action.

## Summary

**Choosing fail-open or fail-closed by environment and risk** is not a simple toggle. **Fail-closed in CI/CD** guards steps like merge or promotion when prerequisites are missing; **governed fail-open** allows advancing despite evidence gaps only under strict scope, accountability, and follow-up controls. Neither concept **should ever be confused with disabling runtime authentication/authorization controls in a running application**.

In **DEVSECOPS_SAST_DAST**, **Semgrep and CodeQL** surface suspicious source paths, while **OWASP ZAP** and integration tests add runtime evidence where environments permit. Zero alerts, empty SARIF files, or unauthenticated DAST runs **cannot substitute for passing check evidence**. Equally, an unverified SAST pattern **is not automatically a critical flaw halting everything**. Separate scan health, confidence, impact, and triage status before gating.

Effective policies specify **required controls by asset, change, environment, and action**, with sensible retry/fallback paths, bounded exceptions, audited emergency workflows, and negative tests proving gates work. The goal is neither making every pipeline permanently green nor permanently red—it is helping engineering teams **preserve velocity when risk permits while halting hazardous decisions when evidence is lacking**, with every choice explainable, measurable, and improvable.
