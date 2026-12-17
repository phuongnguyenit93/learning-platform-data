# Organizing Fast Change-Based Scans and Scheduled Deep Scans

## Lesson Objectives

Integrating SAST and DAST into CI/CD is not merely adding a scanner command to every build. If every pull request (PR) had to execute full CodeQL queries, crawl hundreds of authenticated screens, and actively scan every endpoint with OWASP ZAP, wait times, compute costs, and risks of disrupting test environments would surge. Conversely, scanning only a few modified lines lets teams miss bugs in shared helpers, configurations, dependencies, authentication flows, or legacy weaknesses newly made reachable.

A pragmatic architecture splits scanning into a **fast change-aware lane** and a **deep scheduled or risk-triggered lane**. Both lanes complement rather than replace each other. The fast lane delivers early developer feedback; the deep lane assesses broader coverage, traces cross-function/cross-service impact, and tests the running app in controlled environments.

This lesson belongs to the **CI/CD Integration** chapter of the **DEVSECOPS_SAST_DAST** module. Aligning with module goals, we distinguish SAST from DAST, decide how to use **Semgrep, CodeQL, and OWASP ZAP**, read and verify alerts, handle false positives, and operate checks in pipelines without overload or secret leaks.

After this lesson, you can:

- Design **two scan cadences**—per-PR/commit and per-schedule/release—with distinct goals and scopes.
- Distinguish **scanning changed files only**, **displaying only new findings**, and **analyzing the full repo to find change impact**.
- Decide when to **escalate from fast to deep scans** based on risk in code, dependencies, or policies.
- Select suitable Semgrep, CodeQL, ZAP, and API/authorization tests for each lane.
- Schedule runs, isolate staging, manage test accounts, bound DAST, and protect CI secrets.
- Read reports containing **revisions, rulesets, scope, coverage, completion states, and triage verdicts** instead of raw alert totals alone.
- Build release gates that never equate **“zero findings”** with **“scanner failed to run or could not reach the app”**.

## 1. Why Not Use One Scan Mode for Every Event?

Three forces pull in different directions:

1. **Feedback speed:** developers need results fast enough to fix issues right in the PR.
2. **Coverage:** vulnerabilities can live in unchanged code, runtime configurations, or dataflow paths starting in another file.
3. **Operational safety:** active DAST probes can create data, mutate state, fire webhooks, or consume heavy resources; they are unsuitable to run automatically on every preview.

| Approach | Strength | Weakness |
|---|---|---|
| Full scan on every commit | Rich information on every run | Slow, runner-heavy, DAST can impact environments, builds queues |
| Scan changed files only | Fast feedback, low cost | Misses cross-function links, configs, dependencies, unchanged-file impacts |
| Scan nightly only | Minimal PR latency impact | Late detection; hard to pinpoint which commit introduced a bug |
| **Combined fast + deep** | Fast gives quick feedback; deep checks broad coverage | Requires version tracking, escalation policies, and consistent reporting |

**The goal is not to scan as little as possible.** The goal is delivering **actionable signals** to developers at the right time while ensuring broad, expensive checks still run reliably.

~~~mermaid
flowchart TD
    A["PR / commit / config change"] --> B["Fast lane: SAST + unit/contract smoke"]
    B --> C{"Sensitive change or risk signal?"}
    C -->|No| D["Merge gate per policy + save coverage"]
    C -->|Yes| E["Escalate depth: targeted tests / review"]
    F["Cron / release candidate / risk event"] --> G["Deep lane: full SAST + staging DAST"]
    E --> G
    G --> H["Triage + issue + fix + retest"]
    H --> I["Update baseline and policy"]
~~~

## 2. Comparing the Two Scan Lanes

| Criterion | **Fast Change-Based Scan** | **Scheduled / Risk-Based Deep Scan** |
|---|---|---|
| Triggers | PR open/update, integration-branch push, merge, hotfix | Cron, pre-release, major changes, post-incident/rule-update checks |
| Goal | Catch new risks quickly, maintain review velocity | Uncover existing debt, assess broad impact and coverage |
| Code scope | Diff-aware rules, impacted files/modules, critical rules; or full analysis filtered to new findings | Whole relevant repository/monorepo, multiple languages, broad rule packs/paths |
| Semgrep | Fast/high-priority ruleset, avoid needless scans; verify scan root | Expanded rulesets, taint/interfile where supported and properly configured |
| CodeQL | PR security analysis per supported workflow, surfacing change-related findings | Full analysis per language/query suite, including costlier queries |
| DAST | HTTP/contract smoke, controlled passive review, few safe flows | Auth/crawl/API coverage, passive + approved active scans on staging |
| Environment | CI runner/PR sandbox and controlled staging if needed | Isolated staging with fixtures, multi-role accounts, and state reset |
| Duration | Short budget chosen by team | Separate, longer yet bounded budget |
| Gate | Block tool errors, verified new policy violations, critical tests | Open issues and enforce release gates by risk, coverage, and remediation SLAs |
| Output | Diff findings, regression tests, PR coverage | Current debt inventory, broad coverage, trends, legacy risks |

For instance, a team might set internal targets like **5–10 minutes for fast** and **60–120 minutes for deep**, though these are **illustrative budgets**, not default speeds of Semgrep, CodeQL, or ZAP. Measure pipeline p50/p95 and tune for repo size, runners, and route counts.

**Never equate “fast” with “scanning only edited lines”.** Tools may need to read unchanged code to trace a path starting in an old file and ending in a new one. The fast lane can **analyze broadly while emitting signals/gates only for relevant changes**.

## 3. Which Events Should Trigger Which Lane?

### 3.1. Risk-Based Trigger Matrix

| Event | Fast Lane | Deep Lane | Notes |
|---|---|---|---|
| PR editing normal business logic | Yes | Scheduled, or if rules/impact require | Fast developer feedback |
| PR modifying authentication/authorization/sessions | Yes | **Escalate targeted tests** pre-merge/release | Test role/object permissions and side effects |
| Changes to input parsing, serialization, HTML rendering | Yes | Inter-procedural dataflow and browser/API tests | Injection/XSS/property exposure risks |
| Changes to HTTP clients/URL fetching, file uploads, archives | Yes | Egress/path tests in lab pre-release | Control SSRF/traversal beyond source alone |
| Changes to gateway, CSP, cookie policy, WAF, or IAM | Config checks | Appropriate runtime behavior checks | Application source may not change |
| Changes to dependencies or lockfiles | SCA / applicable rules | Full affected-module tests; possible deep scan | A dependency can change risk of old code |
| Merge to main branch | At least policy build/gate | Not necessarily every merge, by risk | Record baseline/revision |
| Nightly/weekly schedule | PR fast not mandatory | Yes, covering full approved scope | Catches backlog and newly surfaced bugs |
| Release candidate | Core tests | Can mandate full/targeted deep | Run on exact release-candidate artifact |
| Rule pack or scanner version upgrade | Trial run and baseline comparison | Broad rerun recommended | Alert counts can change without code edits |
| Critical discovery/incident | Hotfix checks | Approved-scope deep/targeted investigation | Never run active scans automatically on production |

A weekly cron **cannot compensate** for a risky PR shipping today. Conversely, post-merge deep scans catch historical bugs filtered out by fast-lane new-finding views. Maintain **triage SLAs for both lanes**.

### 3.2. Trigger by Change Impact Instead of Folder Names Alone

~~~text
Changed: src/web/components/notice.ts
  → DOM/XSS SAST + UI unit tests + suitable browser regressions

Changed: src/server/authz/PermissionService.java
  → SAST + role/object authorization integration tests

Changed: src/server/net/RemoteImporter.java
  → SSRF SAST + mocked redirect/DNS/egress integration tests

Changed: deployment/gateway/policies.yaml
  → Config analysis + staging verification, even with unchanged app code

Changed: package-lock.json or pom.xml
  → Dependency/SCA + impacted module build + deep escalation check
~~~

Paths are **illustrative examples**, not mandatory repo layouts. Teams need an **owner/module/dependency-graph/risk-classification map** to select tests.

## 4. “Change-Aware” Has Multiple Meanings—Distinguish Them

Three techniques are often mislabeled “incremental scanning”:

| Technique | What It Actually Does | Interpretation Risk |
|---|---|---|
| **Scan only changed files** | Passes only diff files to the scanner | Misses sources, sinks, or configs in other files |
| **Full analysis, show new alerts** | Analyzes broad scope yet flags only findings new against baseline/PR | Not “diff-only scanning”; baseline must be accurate |
| **Risk/impact-based selection** | Uses dependency/ownership graphs to run tests for impacted modules | Incomplete graph misses critical dependents |

### 4.1. Cross-File Bug Example

~~~mermaid
flowchart LR
    A["Controller.java (unchanged): receives request"] --> B["Service.java (edited): builds string"]
    B --> C["Repository.java (unchanged): query sink"]
    C --> D["Database"]
~~~

If the scanner reads only **`Service.java`**, it misses both the HTTP source in `Controller` and the JDBC sink in `Repository`. **Inter-procedural taint analysis** needs the relevant code scope and models; you cannot assume all three files were edited together.

Therefore:

- Simple pattern rules can run fast on edited files if the goal is strictly **local pattern detection**.
- Taint/dataflow rules should scan the **scope required to resolve source→sink paths** instead of slicing blindly by patch.
- A code scanning system can analyze the **entire repository** on PRs while **displaying only new/change-affected alerts**. That optimizes **feedback**, not necessarily compute time.
- When shared libraries, middleware, authz policies, interfaces, schemas, configs, or dependencies change, **expand impacted tests** and consider triggering the deep lane.

### 4.2. Right vs Wrong Baselines Determine “New Findings”

A baseline is the set of known/triaged findings at a reference revision, scope, and ruleset. When comparing:

1. Identify the exact **base commit/branch** of the PR.
2. Record **tool version, ruleset/query suite, and scope** for both runs.
3. Match by fingerprint/sink/root cause where valid, not line numbers alone.
4. Separate **new, existing, fixed, moved, unknown**; manual review may be needed.
5. Never allow an unreviewed PR to rewrite the baseline to “erase” findings.

A warning disappearing because a file was excluded, a rule disabled, or a build broken **is not a fixed finding**.

## 5. Semgrep Strategy: Fast First, Broad Coverage Later

Semgrep supports multiple pattern-matching mechanisms and, depending on rule/engine, taint/dataflow analysis. Design a two-tier ruleset:

### 5.1. Fast Rule Profile

- High-signal rules with **measured false-positive rates**, prioritizing familiar dangerous sources/sinks.
- Fast patterns/rules over relevant source/modules without scanning unneeded build artifact folders.
- Checks for configs, secrets, and risky edit patterns where authorized.
- Every finding includes rule ID, file/line, commit, and actionable developer message.
- Never drop critical rules merely because it is the fast lane; keep a **must-run** repo-wide rule group if timing permits.

### 5.2. Deep Rule Profile

- Broader rule packs covering uncommon patterns and dataflow analysis where supported.
- Expands to related services, modules, generated interfaces, and rarely touched paths.
- False-positive reviews, rule tuning, and custom-rule fixture tests.
- Compares scope-wide findings against history, not diff findings alone.

### 5.3. Frame-Level Command Examples

~~~bash
# Illustrative commands assuming rulesets and output folders were created.
semgrep scan --config ./security/rules-fast \
  --json --output ./security-reports/semgrep-fast.json

# Deep profile uses a broader ruleset over the configured source root.
semgrep scan --config ./security/rules-deep \
  --json --output ./security-reports/semgrep-deep.json
~~~

Both rule and report directories are **hypothetical paths the project must create and configure**, not built-in Semgrep defaults. Check CLI flags, ruleset access, and installed versions in your environment first. Switching profiles does not imply a fixed runtime ratio between fast and deep.

**Remember:** a Semgrep pattern match does not prove exploitability; even if a taint rule models source→sink, verify sanitizers, authorization, and execution reachability.

## 6. CodeQL: Distinguishing PR Analysis from PR Alert Sets

This is a frequent point of confusion in CI/CD design:

> **CodeQL surfacing alerts on a PR does not mean CodeQL analyzed only the diff lines.**

For supported languages/modes, CodeQL builds a program model from source/build and runs queries; code scanning systems then **compare base and head findings** to highlight PR impact. Actual analysis depth depends on database creation, build mode, query suite, and CI setup.

### How Can the Fast Lane Use CodeQL?

1. On PRs, run the project's CodeQL config with appropriate languages/query suites and supported build modes.
2. Highlight new or PR-related findings, yet **never call it “diff-only scanning”** if the database still spans the whole project.
3. Separate build/extractor errors from zero vulnerabilities.
4. Set runner/time budgets; if CodeQL cannot fit every PR within SLA, run Semgrep/unit tests in fast and CodeQL on merge, schedule, or high-risk PRs.
5. Explicitly record which tools **actually ran** on each event; never print “SAST PASS” if CodeQL was skipped out of policy.

### What Should the Deep Lane Expand?

- Scan the full required **repository/language scope**.
- Run approved query suites and evaluate custom or costlier queries.
- Audit models for frameworks, sources/sinks, and internal libraries.
- Compare against previous scans, including off-diff legacy findings.
- Monitor module extraction success rates and per-query/worker timings.

### Scenario Example

~~~text
PR #demo: edits 3 lines in CustomerService.java
CodeQL query: Java SQL injection
Source: CustomerController.java (unchanged)
Propagation: CustomerService.java (changed)
Sink: CustomerRepository.java (unchanged)

PR view: shows new finding linked to PR.
Analysis scope: may encompass all three files and many more.
~~~

If CodeQL runs too slowly, optimize **builds, valid database caching, query suites, runners, or cadence**, never by hacking together a “diff-only” dataflow scan and treating it as full analysis.

## 7. DAST: Quick Smoke vs Deep Authorized Scans

**OWASP ZAP** interacts with a running application, so timing, data, and side effects depend on networking, login, crawlers, state, and rules. Calling a scan “baseline”, “passive”, or “quick” **does not mean it sends zero requests**:

- **Passive scans** inspect already-collected HTTP messages; passive rules themselves do not fire active attack payloads.
- **Spider / AJAX spider / API import / browser navigation** send discovery requests—which can still hit side-effecting HTTP GETs in flawed apps.
- **Active scans** deliberately send mutated inputs to probe vulnerabilities, potentially altering data or adding load.

### 7.1. Quick DAST on PRs or Integration Branches

Pick low-impact checks only, such as:

- HTTP/API contract tests for **modified routes** using test accounts and synthetic data.
- Assertions on status, CORS, CSP, cookie flags, security headers, and JSON response schemas.
- Browser smoke tests for login flows, safe text rendering, and explicit role/permission checks.
- Routing messages through a ZAP proxy for passive analysis where configured.
- Narrowly scoped crawling within an approved context and strict request budget.

**Never enable ZAP active scan by default on every PR** against shared staging or mutating endpoints lacking sandboxes and safety policies.

### 7.2. Scheduled Deep DAST

On **approved/isolated staging**, you can:

1. Deploy the exact selected build; confirm health, routes, and DB fixtures.
2. Import OpenAPI/GraphQL operation inventories or run prepared browser flows.
3. Verify authentication across multiple test principals/roles/tenants.
4. Crawl in-scope pages/operations; track URL/method/parameter coverage.
5. Collect passive findings across observed traffic.
6. Run **approved active scans** on safe targets/operations with caps on requests, RPS, concurrency, and duration.
7. Run dedicated authorization/business-logic tests: ZAP **does not inherently know** which principal/tenant owns which object.
8. Export token/PII-redacted reports, clean up fixtures, and verify zero stray side effects.

**Deep never means “blast the entire application blindly”.** Scope remains strictly authorized hosts, routes, methods, and operations. A payment/messaging/webhook API must not get active-scanned merely because cron fired.

### 7.3. Coordinating Cadences

| Change Source | Quick DAST | Deep DAST |
|---|---|---|
| UI displaying user data | DOM smoke with harmless markers on changed screens | Authenticated crawl + approved XSS checks |
| Authorization APIs | Denied/allowed + fixture side-effect tests | Role/tenant matrix across operation inventory |
| HTTP headers/cookies | Header assertions on changed routes | Broad route sweep; final proxy/gateway config |
| URL fetch/upload | Mocked destination/file tests | Staging egress, DNS/redirect, and file fixture checks |
| No app code changed | Skip quick DAST if policy allows | Scheduled deep still detects config/env drift |

## 8. Designing a Sensible Deep Scan Schedule

Choose cadence by **risk, release frequency, module count, and cost**, not a fixed day count copied blindly:

| Scope Group | Illustrative Starting Cadence | Rationale |
|---|---|---|
| Expanded repo-wide SAST | Nightly or several times/week | Catches off-diff bugs and rule/dependency shifts |
| Staging passive + crawl DAST | Nightly/weekly depending on route count | Tracks runtime drift, headers/configs, and coverage |
| Staging active DAST | Weekly or before major releases | Needs isolation, fixtures, rate budgets, and cleanup |
| Cross-role/tenant authorization matrix | Scheduled and on every authz change | Verifies business logic beyond status codes |
| Full retest after severe fix | Immediately on fixed build for affected scope | Never wait for next cron before shipping |
| Rebaseline after rule upgrade | Whenever ruleset changes | Separates rule-driven alerts from new code bugs |

These cadences are **design examples**, not universal mandates. High-exposure products shipping hourly may run deep scans more often; huge organizations may stagger services so scans do not collide.

### 8.1. Picking Time Windows and Preventing Overlapping Jobs

- Pick low-impact hours for staging; check the scheduler's **timezone** (many CI engines use UTC cron).
- Stagger jobs by service or route group instead of firing all active scans at one host simultaneously.
- Enforce **concurrency controls** capping concurrent deep jobs.
- Block or defer scans when staging is undergoing migrations, load tests, release rehearsals, or incident response.
- Set hard timeouts and stop conditions, with cleanup on failure/cancellation.
- Monitor **missed/late** scans: a cron skipped due to runner starvation is never “zero findings”.

### 8.2. Deep Scans Must Target the Exact Build

~~~text
Source revision:          commit-example-c18
CI build:                 build-example-812
Artifact/image digest:    sha256:example-digest
Staging deployment:       release-candidate-example
DAST scan target:         staging.example.test
Scan start / end:         timestamp in report
Ruleset / auth profile:   approved version
~~~

All IDs are **illustrative values**, not real records. If new code merges while a deep scan is running, record **which artifact** the scanner actually evaluated. Never attribute a runtime finding to the newest commit merely because it is `HEAD` when the report finishes.

## 9. Staging Architecture Pattern, Test Accounts, and Safety Policy

**DAST needs a running app**, yet rarely needs to scan production. Use a dedicated staging environment with synthetic data, resets, and network controls.

~~~mermaid
flowchart LR
    A["Scheduler / CI orchestrator"] --> B["Digest-pinned build"]
    B --> C["Isolated security staging"]
    D["Synthetic DB + role/tenant accounts"] --> C
    E["Mock webhook / mock network destinations"] --> C
    F["Egress policy + rate budgets"] --> C
    C --> G["Scoped ZAP and browser/API tests"]
    G --> H["Redacted evidence + coverage"]
    H --> I["Fixture cleanup and triage report"]
~~~

### Authentication Preconditions for DAST

- Maintain distinct test accounts: anonymous, USER A, USER B, SUPPORT/ADMIN where needed.
- Seed tenant/owner fixtures verifying both **allowed and denied** outcomes.
- Define session lifecycles, CSRF tokens, OAuth refreshes, and test token expirations.
- Verify pre-scan that each principal actually logs in and reaches expected routes.
- If 401/403/login redirects stem from misconfiguration, mark **`INCOMPLETE_AUTH`** rather than reporting routes “bug-free”.
- Never use production credentials or export customer data into staging.
- Reset/restore databases, queues, and mock services after active scans.

### Defining Stop Conditions

| Category | Example Condition |
|---|---|
| Request budget | Total requests or requests/minute exceed agreed cap |
| Load | 5xx/429 rates, latency, or CPU exceed thresholds |
| Data | Real objects or out-of-fixture side effects detected |
| Network | Redirects or egress hit non-allowlisted hosts |
| Session | Scanner loses auth and gets routed to login |
| Time | Job exceeds timeout or staging deployment swaps mid-scan |

When stopping, record **`STOPPED_FOR_SAFETY/INCOMPLETE`** with rationale. Never auto-retry active scans endlessly when resource limits or out-of-scope routes caused the halt.

## 10. Selecting Checks by Layer Instead of Calling Everything “Scan”

Pipelines combine several complementary check types. Keep clear who sends requests and what each check tests.

| Check Type | Input | Fast Lane | Deep Lane |
|---|---|---|---|
| Semgrep pattern | Source code/rules | Yes, priority ruleset | Yes, broad ruleset |
| Semgrep taint where applicable | Source code and models | Risky modules if budget allows | Expanded coverage |
| CodeQL | CodeQL DB/build + query suite | On PR per config/runner capacity or risk trigger | Full scope and approved query suite |
| Dependency/SCA | Manifests/lockfiles/SBOM | When dependencies change and per policy | Periodic since advisories emerge without code edits |
| Security unit tests | Functions/parsers/mappers | Impacted modules | Full suite |
| Authorization/contract tests | App + fixtures or service mocks | Changed operations | Broad role/tenant matrix |
| ZAP passive | Captured HTTP traffic | Approved smoke scope only | Broad crawl/test traffic |
| ZAP active | Running app, auth, target scope | Off by default; approved targeted tests only | Isolated staging within budget |
| Config/IaC checks | Gateway/k8s/IAM/headers | When policies change | Periodic drift checks |

**Not everything in this table is SAST/DAST.** SCA, unit tests, IaC scans, and business authorization tests are vital complements that must be labeled accurately so reports never claim “ZAP verified authorization” solely because an HTTP rule ran.

## 11. Illustrative Two-Lane GitHub Actions Workflow

The example below illustrates **splitting triggers and execution privileges**, not a copy-paste-ready pipeline: scripts under **`ci/security`** are **hypothetical integration points teams must build**, and scanners/environments must be installed and version-pinned beforehand.

~~~yaml
name: security-two-lanes

on:
  pull_request:
  push:
    branches: [main]
  schedule:
    - cron: "23 2 * * 2"
  workflow_dispatch:

permissions:
  contents: read

jobs:
  fast:
    if: github.event_name == 'pull_request' || github.event_name == 'push'
    runs-on: ubuntu-latest
    timeout-minutes: 20
    steps:
      - uses: actions/checkout@v4
      - name: Change-aware static checks and regression tests
        run: ./ci/security/run-fast.sh
      - name: Verify scan status and create gate decision
        if: always()
        run: ./ci/security/verify-fast-status.sh

  deep:
    if: github.event_name == 'schedule' || github.event_name == 'workflow_dispatch'
    runs-on: ubuntu-latest
    timeout-minutes: 180
    environment: security-staging
    steps:
      - uses: actions/checkout@v4
      - name: Prepare isolated security staging
        run: ./ci/security/prepare-staging.sh
      - name: Full static and approved dynamic checks
        run: ./ci/security/run-deep.sh
      - name: Verify coverage and policy
        if: always()
        run: ./ci/security/verify-deep-status.sh
      - name: Cleanup synthetic state
        if: always()
        run: ./ci/security/cleanup-staging.sh
~~~

### 11.1. Meaning of Workflow Elements

- **`pull_request`/`push`:** triggers the fast lane without running heavy deep DAST on every PR.
- **`schedule`:** triggers the deep lane via UTC cron in GitHub Actions; align with real team schedules.
- **`workflow_dispatch`:** enables approved manual deep runs, such as pre-release.
- **`environment: security-staging`:** illustrates a permission/secret boundary for a controlled environment; real pipelines must protect environments with reviewers/rules.
- **`if: always()`:** ensures verification and cleanup execute even after failures; verification scripts must record true statuses rather than marking unexecuted scans PASS.
- **`timeout-minutes`:** illustrative caps preventing hung runners; active DAST also needs dedicated request/side-effect budgets.

**Security note:** `actions/checkout@v4` is readable for illustration, yet production pipelines should **pin third-party actions and tool images by vetted commit SHA/digest**, control workflow edits, and prevent dependency drift. Uploading to code scanning services needs specific write permissions—never grant broad token permissions across every job.

### 11.2. Never Execute Untrusted PR Code with Secrets

PR fast jobs execute contributor-supplied code. Therefore:

1. **Never grant production tokens, admin credentials, or staging secrets to fork or untrusted-branch PRs.**
2. Never use privileged workflow triggers to check out and execute untrusted PR code directly.
3. Separate **source analysis** from **credentialed deploys/network access**.
4. Default to minimal read permissions, adding rights only on exact jobs requiring them.
5. For preview DAST, deploy inside **sandboxes lacking internal privileges**, using synthetic accounts and restricted networks, gated by approvals.
6. Never log secret env vars or store tokens in raw HTTP histories and artifacts.

This is a **CI pipeline boundary**, independent of whether Semgrep or CodeQL catches vulnerabilities in product code.

## 12. Every Pipeline Script Needs an Explicit Contract

Naming scripts `run-fast.sh` and `run-deep.sh` alone tells teams nothing about **what ran** or **what completion means**. Define explicit job contracts:

### 12.1. What Is `run-fast.sh` Responsible For?

~~~text
INPUT
  - source revision + base revision
  - changed files + impacted modules
  - security rule/profile version
  - scan policy + time budget

WORK
  - identify sensitive changes
  - run fast Semgrep over valid scope
  - run CodeQL PR profile if mandated and feasible
  - run unit/contract tests for impacted modules
  - run safe browser/API smoke if environment preconditions met
  - collect tool outputs and coverage

OUTPUT
  - result per tool: completed / incomplete / failed
  - new/existing findings + scan fingerprint
  - file/language/module coverage
  - security tests passed/failed
  - recommended deep escalation, if needed
~~~

**If CodeQL is intentionally skipped** because policy schedules it later, emit **`not-scheduled-by-policy`**—never falsely report CodeQL PASS. On timeouts, emit **`INCOMPLETE`/`FAILED`**, never “0 findings”.

### 12.2. What Is `run-deep.sh` Responsible For?

~~~text
INPUT
  - trusted source revision + image digest
  - isolated staging deployment + auth profiles
  - approved target inventory (URL/method/role/tenant)
  - full ruleset/query suite, network/scan budget

WORK
  - verify staging deployed the exact image
  - run full-scope SAST per configuration
  - verify DAST auth/crawler/API import coverage
  - run passive + approved active checks
  - run role/tenant/side-effect tests and browser flows
  - compare baseline/ruleset/revision and triage findings

OUTPUT
  - full-scope SAST report + extraction errors
  - DAST report + route/method/role coverage
  - alerts, false positives, needs-information, confirmed issues
  - tool failure/timeout/safety stop and rationale
  - cleanup result, artifact retention, and next actions
~~~

For APIs that spawn jobs, send emails, transfer funds, delete data, or fire webhooks, **never let active scanners arbitrarily fuzz every method**. Use reversible fixtures, mock destinations, and approved test plans only.

### 12.3. Distinguish Command Exit Codes from Evaluation Verdicts

Tool exit codes and **security verdicts** are distinct:

- Tool completes with findings: **technically succeeded yet may fail security policy**.
- Tool fails from syntax/ruleset/build error: **scan failure**, never “no vulnerabilities”.
- Scan halts due to scope breach or overload: **safety stop**, resolve before retrying.
- Scan completes yet reaches only login page: **coverage incomplete**, cannot sign off authenticated APIs.
- Zero findings in tested scope: **completed without findings**, not a guarantee for the whole system.

Orchestration must inspect **reports and metadata**, not exit `0` vs non-zero alone.

## 13. When Must Fast Escalate to Targeted Deep?

The fast lane does more than return **pass/fail**. It can also trigger **targeted deep investigation** when changes cross risk thresholds.

### A Pragmatic Decision Tree

~~~mermaid
flowchart TD
    A["New PR"] --> B["Inventory diff + module dependencies"]
    B --> C{"Touches authz, SSRF, serializer, query builder, crypto, gateway?"}
    C -->|Yes| D["Must-run targeted SAST/contract/integration tests"]
    C -->|No| E["Fast standard checks"]
    D --> F{"Sufficient evidence and tests pass?"}
    E --> F
    F -->|No| G["Triaged finding or needs information"]
    F -->|Yes| H{"New rules, dependency drift, broad logic impact?"}
    H -->|Yes| I["Schedule targeted deep or release gate"]
    H -->|No| J["Merge per policy; periodic full scan continues"]
    G --> I
~~~

Signals requiring deeper checks:

- **New taint/source–sink paths** crossing modules or hitting high-impact sinks.
- Edits to auth middleware, tenant/role authorization, tokens/sessions, signing keys, or secret management.
- Edits to **request deserialization, SQL/NoSQL query builders, raw HTML rendering**, file uploads, or URL importers.
- Edits to **gateway/network policies/IAM** altering access surfaces even without app source edits.
- Dependency changes introducing newly disclosed advisories or major security-library upgrades.
- Fast scan lacking coverage or rules missing models for a new framework.
- DAST or operational findings needing verification before a major release.

**Not every PR should wait on a full deep scan**, yet high-impact changes must not slip through simply because default fast rules lacked coverage.

## 14. Budgeting Scans: Time, Resources, and Safety

Total cost exceeds scanner CPU time alone:

\[
T_{\text{security feedback}} =
T_{\text{queue}} + T_{\text{setup}} + T_{\text{analysis}} +
T_{\text{tests}} + T_{\text{report}}
\]

For DAST, also budget **requests, concurrency, fixtures, cleanup**, and server load. Speed depends on endpoint counts, frameworks, DBs, CSP/auth, networks, and staging stability.

### Illustrative Internal Budget Example

| Item | Fast Lane | Deep Lane |
|---|---|---|
| Target duration | 8 minutes | 90 minutes |
| Semgrep | Priority rules / impacted scope | Full repository ruleset |
| CodeQL | PR profile if runners support; else scheduled/risk-triggered | Full configured analysis |
| Browser/API | 10–20 safe smoke cases | Full route/role/tenant matrix per inventory |
| ZAP | Passive over smoke traffic | Scoped passive and approved active |
| Impact | No active data mutation beyond fixtures | Isolated fixtures + reset + approval |
| On budget overrun | Report `INCOMPLETE` + reason, escalate | Controlled stop; no load-inducing auto-retries |

**Values like 8/90 minutes and 10–20 cases are budgeting examples only**, not performance benchmarks or tool requirements. Measure **queue time, p50/p95 runtimes, cache hit/miss rates, rate limits, and job error rates**.

### Do Not Optimize by “Cutting Security Out”

Good optimizations:

- Cache dependencies and trusted artifacts without skewing security scans.
- Shard monorepos into impacted modules while retaining key cross-service tests.
- Parallelize independent jobs within runner budgets.
- Order quick rules so developers see clear issues early.
- Stagger deep jobs by service so they do not pile onto one staging instance.
- Eliminate duplicate work by reusing verified artifact digests and inventories.

Bad shortcuts:

- Turning off high-value rules solely for speed with no compensating runs.
- Treating skipped CodeQL on PRs as “CodeQL passed”.
- Marking scans green when test environments are unready.
- Mixing results across revisions into one report without provenance.
- Feeding unvetted dependency caches from untrusted branches into secret-bearing deep jobs.

## 15. Security Gate Policy: Fast Without Misleading

Sound gates inspect **execution status**, **coverage**, and **triaged risk**, never alert totals alone.

### 15.1. Condition Matrix

| Run State | Meaning | Sample Gate |
|---|---|---|
| **`COMPLETED_NO_NEW_FINDINGS`** | Scan complete per profile, zero new findings | Can `PASS` if other tests/policies hold |
| **`COMPLETED_WITH_FINDINGS`** | Findings need triage; exploitability not yet established | Handle per rule quality, severity, and verdict |
| **`VERIFIED_HIGH_RISK_ISSUE`** | High-risk violation verified | `BLOCK`/`APPROVAL` per release policy |
| **`NEEDS_INFORMATION`** | Missing evidence on a significant finding | Require review or targeted testing |
| **`INCOMPLETE_SAST`** | Parsing, extractor, language, rule, or source scope gaps | Never mark scan `PASS` |
| **`INCOMPLETE_DAST_AUTH`** | Scanner failed login or saw only login page | Rerun after fixing fixtures/sessions |
| **`INCOMPLETE_DAST_SCOPE`** | Routes/methods/roles left untested | Restore coverage per policy |
| **`FAILED_TOOL_OR_ENV`** | Scanner/runner/staging error | Record failure; never infer “0 findings” |
| **`STOPPED_FOR_SAFETY`** | Over budget, egress, or unexpected side effects | Halt, notify owner, resolve before retry |
| **`RISK_ACCEPTED`** | Authorized, unexpired exception | Conditional pass per policy |

**Not every Semgrep `WARNING` must block merges.** A pure `innerHTML` pattern rule can fire false positives; calibrate rules and triage. Yet avoiding false positives is no excuse to **disable all high-confidence findings**.

### 15.2. Priority Policy Example

~~~text
PR fast lane:
  - Every mandatory scanner must complete or be explicitly marked
    skipped-by-approved-policy.
  - Must-run regression/authorization tests must not fail.
  - Qualifying new security findings must be reviewed or fixed.
  - Authz/network boundary edits -> run matrix-mandated targeted tests.

Scheduled deep lane:
  - Must meet approved coverage, otherwise record a coverage gap.
  - Real findings triaged with owners and remediation SLAs.
  - Release-impacting issues block the upcoming release milestone.
  - Remaining issues tracked with deadlines, never silently ignored.
~~~

**This policy is illustrative**, not a fixed standard. Define **high-confidence, critical, release-blocking, and valid exceptions** before letting pipelines decide automatically.

## 16. Reporting: A Scan Needs More Than Alert Counts

Every run should emit a **run manifest** or sufficient metadata for correlation:

~~~yaml
security_run:
  id: "sec-demo-2026-014"
  mode: "fast"
  trigger: "pull-request"
  repository: "demo-platform"
  source_revision: "example-commit-sha"
  base_revision: "example-base-sha"

  tools:
    semgrep:
      status: "completed"
      profile: "fast-example-v2"
      scope: "impacted-modules"
      findings_new: 2
    codeql:
      status: "not-scheduled-by-policy"
      profile: "scheduled-deep"
    zap:
      status: "not-scheduled-by-policy"

  coverage:
    languages_expected: ["javascript", "java"]
    languages_scanned: ["javascript", "java"]
    changed_modules_checked: ["web", "customer-api"]
    required_tests_passed: true
    omitted_checks: ["full authenticated DAST"]

  triage:
    verdict: "review-required"
    confirmed_issues: 0
    needs_information: 2
    owner: "security-review"
    next_action: "Review two new Semgrep findings"
~~~

**This is an illustrative internal schema, not native configuration for Semgrep, CodeQL, ZAP, or GitHub Actions.** All IDs, profiles, and counts are synthetic. Here `confirmed_issues: 0` does not mean the two findings were cleared as false positives; both remain `needs_information`.

### For Deep Runs, Also Record

- Corresponding staging deployment, image digest, and source revision.
- Approved target/operation list, hosts, and HTTP methods.
- Roles/tenants/session profiles used (without credentials).
- Start/end timestamps, ZAP rule/config versions, request/concurrency caps.
- Counts of URLs, operations, and roles **planned vs reached vs tested**.
- Scanner errors, timeouts, auth failures, policy stops, and cleanup outcomes.
- Redacted report artifacts, retention TTL, and access controls.
- Issue IDs, owners, deadlines, retest evidence, and deltas from prior runs.

### Never Mix Data from Different Revisions

If Semgrep/CodeQL ran on commit A while ZAP hit staging on commit B, dashboards may display both provided they explicitly flag **different revisions**. Never claim “SAST and DAST confirmed the same bug” without verifying the deployment→source mapping.

## 17. Coverage and Result Quality

“500 endpoints scanned” misleads if 450 redirected to the login page. Measure coverage in **approved, meaningful units**.

### 17.1. Denominators to State Explicitly

| Metric | Numerator | Denominator | Note |
|---|---|---|---|
| **SAST module coverage** | Successfully analyzed modules | Mandatory modules per plan | Never count parse-failed modules as covered |
| **Language coverage** | Supported and scanned languages | Languages present in scope | Do not infer file counts blindly by extension |
| **DAST operation coverage** | Operations/methods validly exercised | In-scope inventory operations/methods | One URL can back multiple HTTP methods |
| **Role coverage** | Principal/role scenarios executed | Required test scenarios | Admin login alone never represents USER |
| **Scheduled completion** | Deep runs passing preconditions | Scheduled deep runs in period | Missed crons/timeouts never count as complete |
| **Triage completion** | Findings with verdicts | Findings needing review | Never lump `needs information` into false positives |

Illustrative ratio:

\[
\text{Operation coverage} =
\frac{\text{Validly tested operations}}
{\text{Approved in-scope operations}} \times 100\%
\]

If 80 operations are approved yet only 56 were reached with valid auth/tests, valid coverage is **70%**, never 100% just because ZAP reported “scan completed”.

**Coverage is not the probability of zero vulnerabilities.** It shows only **which surfaces were touched** under the defined metric, and must be paired with rule quality, fixture quality, and test depth.

### 17.2. Operational Metrics Worth Tracking

- **Fast feedback p50/p95:** PR update until gate result.
- **Scan completion rate:** valid completed runs / expected runs.
- **Finding triage latency:** alert until verdict.
- **Time to remediate:** verified issue until retested fix.
- **False-positive rate:** alerts concluded FP out of fully triaged alerts.
- **Coverage gaps:** missed modules/roles/operations and days unassessed.
- **Risk exposure age:** open duration weighted by impact.
- **Cost per useful finding:** runner and review effort vs verified issues, used carefully.

**Never track alert reduction alone as a KPI:** alerts drop whenever rulesets disable, files exclude, builds break, or DAST loses login.

## 18. False-Positive Triage Across Both Lanes

The fast lane favors low-noise rules; the deep lane may allow broader exploratory rules. Both share a **common triage pipeline**:

1. Record rule ID, tool/version, commit, file/line or URL/method/role, message, and evidence.
2. Identify data sources, sinks, and upstream controls.
3. For SAST, check taint/source/sink paths, framework models, and sanitizers.
4. For DAST, check HTTP requests/responses, auth state, fixtures, side effects, and coverage.
5. Classify **`true positive` / `false positive` / `needs information` / `duplicate` / `not applicable`** with rationale.
6. On recurring false positives, refine rules, custom models, or **narrow, owned, expiring suppressions**.
7. On true positives, fix the root cause and add regression tests.
8. Post-fix, re-compare on the new commit/deployment using the **same profile and scope** where feasible.

### Example Scenarios

| Result | Invalid Conclusion | What Must Be Verified |
|---|---|---|
| Semgrep flags `innerHTML` in edited file | “Definitely exploitable XSS” | Is value user-controlled? Sanitized? What DOM context? |
| CodeQL flags source→SQL sink | “Definitely live in staging” | Revision/route/permissions, actual parameter binding |
| ZAP sees marker in response | “Confirmed XSS” | Was marker escaped or parsed as HTML? |
| Active ZAP misses SQLi | “CodeQL is a false positive” | Did test reach the sink with matching role/fixture/rule? |
| Deep scan adds 50 alerts after rule upgrade | “50 new code bugs added” | Rule/query update vs code changes? |
| Fast run shows zero alerts yet parse failed | “PR is clean” | Report incomplete and fix scanner failure |

**False positive differs from risk accepted.** A real approved risk still requires an owner, conditions, expiration, and tracking; never relabel it false positive to pretty up dashboards.

## 19. Retesting and the Fast/Deep Relationship

A severe finding may emerge in Tuesday's deep scan. A developer patches it in Wednesday's PR. **Do not wait until next Tuesday's cron** if the fix must be verified before release.

~~~mermaid
flowchart LR
    A["Verified deep finding"] --> B["Issue + root cause + owner"]
    B --> C["Fix PR + fast SAST/unit"]
    C --> D["Targeted integration/browser/DAST retest"]
    D --> E{"Code and runtime behavior actually fixed?"}
    E -->|No| C
    E -->|Yes| F["Verified fixed, retain audit trail"]
    F --> G["Scheduled deep keeps guarding against regressions"]
~~~

### Retests Must Verify at Least Three Things

1. **Code condition:** unsafe source/sink or policy replaced with real controls rather than rule evasion.
2. **Runtime behavior:** on the exact endpoint/role/tenant and test data, violation is gone.
3. **Coverage/provenance:** tool ran completely on the exact **fix commit and deployment**, not an older build.

For example, after fixing vertical authorization on `POST /api/admin/reports/jobs`, retesting as USER must confirm both HTTP 403 **and zero jobs queued**, while valid ADMIN still creates the fixture job.

### When Fixes Touch Shared Helpers

A shared HTML renderer, SQL helper, URL importer, or permission checker can serve many routes. Retest **every impacted caller/operation**, not only the first URL reported.

## 20. Scenario Exercise: Small PR, Wide Impact

An e-commerce service team makes these changes:

| Change | Description | Suggested Checks |
|---|---|---|
| C-01 | Edit CSS button color on web frontend | Fast policy SAST + small UI smoke |
| C-02 | Edit notification HTML rendering helper | Fast XSS rules + DOM regressions; expand browser flows if needed |
| C-03 | Edit API role/tenant middleware | Fast + **must-run authorization matrix** and side-effect checks |
| C-04 | Change shared JDBC query builder | Fast + CodeQL/taint if feasible + caller integration tests |
| C-05 | Edit URL image-import API | Fast + mocked redirect/DNS/egress tests; targeted deep pre-release |
| C-06 | Change API gateway cookie settings | Config scan + staging header/session tests |
| C-07 | Update authentication library dependency | SCA + regressions + risk-based deep scope |

Assume nightly deep SAST and weekly deep DAST on isolated staging.

### Questions

1. Does C-01 need a full ZAP active scan on every route right in the PR?
2. For C-03, is running Semgrep solely on the edited middleware file enough?
3. For C-04, can you scan only edited lines if CodeQL needs multi-file paths?
4. Can C-05 wait for next week's cron if release ships tomorrow?
5. C-06 edits zero Java code—can all security checks be skipped?
6. If scheduled ZAP loses auth and reports 0 alerts, what must the pipeline record?
7. When a Semgrep ruleset upgrade raises alert counts, were all of them introduced by developers?

### Reference Answers

**1.** Not by default. C-01 fits the fast profile; full active DAST belongs on schedule/risk triggers within authorized scope, not every CSS PR.

**2.** Insufficient. Editing auth middleware alters permissions across endpoints whose route files never changed. Test role/tenant/operation matrices including denied-action side effects.

**3.** Do not slice blindly. CodeQL and dataflow analyses must model sources, propagations, and sinks; analyze broadly while surfacing PR-impacted findings.

**4.** If shipping tomorrow with SSRF/network-boundary edits, run **targeted deep** against a mocked lab pre-release rather than deferring to next week's cron.

**5.** No. Cookie attributes/headers can live at the gateway; inspect configs and runtime responses.

**6.** Record **`INCOMPLETE_DAST_AUTH`** or appropriate failure, never completed-no-findings/PASS for authenticated scope.

**7.** No. Compare matching ruleset/version/scope, separate rule-triggered alerts from new-code bugs, and triage each finding.

### Extension Exercise: Write a Cadence Policy

Build a table with columns:

~~~text
Trigger | Changed scope | Risk tier | Fast checks | Required targeted checks
Deep schedule | Staging prerequisite | Timeout/RPS budget
Coverage acceptance | Owner | Failure state | Retest policy
~~~

For each trigger, explain **why** each check sits there and **when escalation is mandatory**. Strong answers never treat “runs nightly” as an excuse to wave through authz or outbound-network changes.

## 21. Common Pitfalls

| Pitfall | Consequence | Fix |
|---|---|---|
| Full active ZAP on every PR | Slow, causes side effects or excessive load | Quick safe tests; approved deep DAST |
| Changed-file scanning for every rule type | Misses sources/sinks in old files | Separate diff scans, full analysis, and diff-filtered alerts |
| Assuming PR alerts mean CodeQL scanned diff only | Misunderstands coverage/limits | Separate analysis scope from UI filtering |
| Skipping authz tests when only middleware changes | Permission leaks across endpoints | Impact/risk-based test selection |
| Skipping scheduled deep because fast passed | Legacy bugs and config drift go unchecked | Independent deep schedule |
| Equating 0 findings with perfect security | Misses rule gaps or auth failures | Report coverage, tool status, and triage |
| Green gate when CodeQL build failed | Code unanalyzed | `INCOMPLETE_SAST`/`TOOL_FAILURE` |
| ZAP loses session yet claims full URLs | Scanned login page instead of app features | Verify roles/sessions and authenticated coverage |
| Deep scan on shared staging during migrations | Noisy results, data corruption | Isolated staging, scheduling, and resets |
| Unpinned revisions/deployments | Correlates SAST and DAST from mismatched builds | Bind commit ↔ image digest ↔ deployment |
| Production tokens in PR jobs | Credentials leaked to untrusted code | Minimal tokens, separate jobs/approvals |
| Comparing alert totals without rule versions | Confuses scanner drift with code quality | Store ruleset/tool versions and baselines |
| Auto-updating baseline to make PRs green | Legalizes untriaged issues | Require reviews/approvals and immutable baselines |
| Disabling noisy rules without replacement | False negatives | Tune rules and monitor coverage |
| Fast passes while ignoring broken deep crons | Stale backlog goes unnoticed | Scheduled-completion alerts and owners |
| Emergency fix waiting for next week's retest | Ships unverified fixes | Trigger targeted retest immediately on fix |
| Saving raw ZAP history with sessions in artifacts | Secret leakage | Redact, enforce ACLs, short retention TTLs |

## 22. Checklist Before Operating Two Scan Lanes

**Architecture and Triggers**

- [ ] Distinct feedback targets and SLAs defined for **fast** and **deep**.
- [ ] PR, merge, schedule, release, and risk-triggered events specified.
- [ ] Sensitive-change list mandates targeted tests/deep escalation.
- [ ] Separated changed-file scans, full analyses, and new-alert display filtering.
- [ ] Ownership/module map, dependency graph, and shared-code hotspots maintained.
- [ ] Schedules use exact timezones with concurrency, timeouts, and missed-run alerts.

**SAST**

- [ ] Semgrep defines fast/deep profiles with explicit rule IDs and versions.
- [ ] CodeQL matches languages/builds/query scope to each event.
- [ ] Cross-file paths never dropped solely because source/sink sits in unchanged files.
- [ ] Governed baseline/fingerprints and triage history maintained.
- [ ] Errors, exclusions, module coverage, and parse/extractor statuses saved.

**DAST**

- [ ] Fast DAST limited to API/browser smoke and passive observation in safe scope.
- [ ] Deep DAST uses isolated staging, synthetic data, and approval for active scans.
- [ ] API inventory, role/tenant matrix, session validation, and request budgets in place.
- [ ] Out-of-scope redirects blocked; side effects backed by fixtures and cleanup.
- [ ] Proof that actual operations/methods/roles ran, not URL counts alone.
- [ ] Tool failures, lost auth, and safety stops never reported as clean.

**CI Security and Reporting**

- [ ] Least-privilege CI tokens; untrusted PRs never access secrets.
- [ ] Tools/actions/images version-pinned; workflow configs protected.
- [ ] Reports bind commits, image digests, deployments, rulesets, and scan profiles.
- [ ] Findings, coverage, triage verdicts, and remediation states stored separately.
- [ ] Alerts and owners triggered when deep jobs miss runs or coverage.
- [ ] Artifacts and HTTP histories stripped of tokens/PII with RBAC and retention.
- [ ] Security gates separate scan success, findings, incomplete runs, and accepted risks.
- [ ] Critical fixes get immediate targeted retests rather than waiting for cron.

## Key Takeaways

**Fast change-based scans** catch issues early and keep PR latency low; **scheduled deep scans** provide repo-wide code coverage, multi-role/operation testing, and drift detection even when files stay unchanged. For **Semgrep**, distinguish patterns, taint, and fast/deep rulesets; for **CodeQL**, distinguish program-wide analysis from PR new-alert views; for **ZAP**, separate passive analysis from active/crawler traffic and always bound staging, data, permissions, and budgets. Zero findings never proves security—especially when scanners fail, files are skipped, or DAST loses auth. A responsible CI/CD system records **revisions, scope, results, coverage, completion states, and retest evidence**, escalates depth on sensitive changes, and prioritizes findings by real impact rather than alert totals alone.
