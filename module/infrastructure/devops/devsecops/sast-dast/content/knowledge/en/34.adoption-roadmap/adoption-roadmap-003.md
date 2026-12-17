# Establishing Baselines, Handling Noise, and Assigning Ownership

Development teams turn on **Semgrep**, **CodeQL**, and **OWASP ZAP** for the first time and receive thousands of results: warnings from an already-patched internal library, vulnerabilities that existed for years, duplicate findings from two tools, dozens of alerts in test code, DAST flagging missing headers on the login page, and a genuine authorization flaw buried in the list. If the team immediately turns on merge blocking with "any High fails," delivery stalls; if they choose "ignore the entire old backlog," the organization turns security debt into a permanent blind spot.

The right approach is to build an **evidence-backed baseline**, establish an accountable **noise-reduction triage process**, and assign **owners** for every asset, finding, risk decision, and check. Only once the measurement foundation is stable can teams **reliably block new issues** while managing existing backlogs by priority.

The lesson **"Establishing Baselines, Handling Noise, and Assigning Ownership"** belongs to the **Adoption Roadmap** chapter of the **DEVSECOPS_SAST_DAST** module, aimed at **distinguishing SAST from DAST, verifying results, and using Semgrep, CodeQL, and ZAP in CI/CD and real-world operations**. This lesson serves as a self-contained guide for DevOps, AppSec, architects, developers, and risk owners scaling from pilot to multi-team operations.

**After this lesson, learners will be able to:**

1. Distinguish **baseline inventory**, **baseline scan**, **existing findings**, **new findings**, and **risk acceptance**, without treating a baseline as a blanket debt waiver.
2. Capture a reproducible baseline: commit, artifact, scanner versions, ruleset/query suite, languages, excluded files, targets, test roles, scope, and scan health.
3. Normalize finding identifiers, avoiding double-counting across Semgrep/CodeQL/ZAP while preserving evidence provenance.
4. Triage **true positive, false positive, duplicate, mitigated, not reachable, needs investigation, and accepted risk** with rationale and approvers.
5. Build a **RACI** across code owner, service owner, AppSec, platform/DevOps, triage reviewer, remediator, security champion, and risk acceptor.
6. Design **risk-tiered SLAs**, ticket states, time-bound exceptions, and reopening conditions.
7. Build a rollout path of **observability → annotate → selective blocking → scaled governance** without turning scanner failures into 0 vulnerabilities.
8. Measure **coverage, confirmed precision, time-to-triage, time-to-remediate, aged backlog, reopened, false positives, and exceptions**.
9. Write baseline reports and release decisions with **transparent denominators**, avoiding fake improvements caused by shrinking scope/rules.
10. Analyze case studies across Semgrep, CodeQL, and ZAP, verify CI policies, and hand over execution.

> **Safety principle:** All metrics, teams, repositories, URLs, IDs, and incidents in this lesson are **hypothetical** for training purposes. Only run SAST on authorized code and DAST on **authorized staging/sandboxes**, using fake accounts/fixtures, rate budgets, exclusion lists, and stop rules. Do not treat a scanner license as authorization to scan production or third-party systems. Illustrative commands/configs **were not executed during the authoring of this lesson**.

## 1. Why Adoption Fails Without Baselines and Ownership

An API team might enable scanners in CI and hit a cascade of failures:

~~~mermaid
flowchart TD
    START["Enable SAST/DAST in CI"] --> N["Hundreds of findings"]
    N --> WHO{"Clear owner?"}
    WHO -- "No" --> BACKLOG["Unassigned backlog"]
    WHO -- "Yes" --> TRIAGE{"Triage process?"}
    TRIAGE -- "No" --> NOISE["Unreviewed FP/duplicates"]
    TRIAGE -- "Yes" --> POLICY{"Phased gate?"}
    POLICY -- "No" --> BLOCK["All PRs blocked or rules disabled"]
    POLICY -- "Yes" --> LOOP["Evidence -> fix -> verify -> tune"]
    BACKLOG --> TRUST["Loss of trust"]
    NOISE --> TRUST
    BLOCK --> TRUST
~~~

### 1.1. Four Typical Mistakes

- **No initial snapshot:** impossible to tell whether 200 findings means rising vulnerabilities or newly enabled rules.
- **No separation between pre-existing and newly introduced:** every PR gets blocked over unrelated code.
- **No clear accountability:** alerts sit in a shared dashboard with no owner or triage SLA.
- **Reducing noise by turning off scanners:** alert counts drop, but detection capability is lost too.

### 1.2. Adoption Success Must Be Measured by Behavior

Enabling tools, turning pipelines green, or buying licenses is not the end goal. More reliable signs of progress are: **new code does not introduce high-confidence critical issues, legacy vulnerabilities have owners and plans, false positives are reduced at the detector/fixture level, coverage does not silently shrink, and every exception has an owner and review date**.

## 2. What a Baseline Is—and What It Is Not

A **baseline** is a **versioned, evidence-backed reference line** capturing assets, configurations, scan runs, findings, and triage states at a point in time. It is used for later comparison, managing legacy risk, and separating new signals from known debt.

Do not conflate:

| Concept | Means | Does Not Mean |
|---|---|---|
| **Asset baseline** | Catalog of repositories, modules, source languages, services, endpoints, roles | Every asset has been scanned |
| **Scan configuration baseline** | Tool/engine/query rules, scan modes, includes/excludes, build settings | Rules never need updating |
| **Finding baseline** | Recorded set of findings with evidence and statuses | These findings are safe |
| **Accepted-risk register** | Genuine issues with authorized acceptance and expiry | Any old issue can be ignored |
| **Noise baseline** | Investigated FP/duplicate/misconfiguration patterns | Blanket suppression is permitted |
| **Release baseline** | Source SHA, image digest, API scope, test identity/role, and checked artifacts | Other environments are equivalent |
| **PR baseline** | Base commit for diffing/new findings | Full repository is analyzed every time |
| **Business risk baseline** | Assets and risk levels assessed by owners | Scanner severity always equals business risk |

**A baseline is not an ignore list.** A pre-existing finding may still require immediate remediation if it newly becomes internet-facing, gains a public exploit, handles sensitive data, or is confirmed by threat intel; old does not mean low risk.

### 2.1. Three Essential Dimensions

~~~text
Baseline = {
  ASSET_SCOPE_AND_COVERAGE,
  SCAN_AND_RULE_CONFIGURATION,
  FINDINGS_AND_TRIAGE_DECISIONS
}
~~~

Without asset scope, a scanner can skip an entire module and still report 100% of what it saw. Without config, you cannot tell whether 50 findings vanished due to a code fix or a disabled rule. Without triage, you do not know whether existing findings are real or noise.

### 2.2. Distinguishing "Seen" from "Proven"

- Semgrep matching a source pattern does not by itself prove real exploitability.
- A CodeQL path warrants review, but does not automatically evaluate runtime compensating controls.
- ZAP importing OpenAPI or spidering a URL does not prove the handler received a valid request.
- A successful CI job does not prove scanner analysis completed.
- 0 critical alerts does not mean 0 latent vulnerabilities.

**A baseline must specify the evidence level:** inventoried, analyzed/imported, exercised, validated, confirmed, accepted, fixed, or not tested.

## 3. Rollout Goal: A Phased Path Instead of an On/Off Switch

An adoption roadmap can have five phases:

| Phase | Objective | Exit Criteria |
|---|---|---|
| **0. Preparation** | Ownership, inventory, scope, risk criteria, scan permissions | Catalog and RACI approved |
| **1. Baseline/Observe** | Run SAST/DAST with complete data without blocking all PRs | Reproducible runs + scan health |
| **2. Triage/Tune** | Verify TP/FP/duplicates, refine detectors, partition backlog | Triage SLA/owners met, FPs backed by evidence |
| **3. Selective enforce** | Block new high-confidence/high-risk issues | Tested policy, rollback, and exceptions |
| **4. Scale/improve** | Expand services/roles/tools, track trends | Sustainable coverage, improving security outcomes |

**You do not need to fix 100% of legacy backlog before blocking new issues.** Yet do not block indiscriminately while false positives are high or scanners are unstable. An immediate **hard stop** may still apply for genuine emergencies per organizational policy, regardless of pilot schedules.

### 3.1. Sequencing the Roadmap by Risk

Two teams with 100 findings each carry different priorities: a public auth/payment service versus an internal batch reporting job. Weigh **asset criticality, external exposure, data sensitivity, exploitability, reachability, and compensating controls**, not just alert counts or tool severity.

### 3.2. Preserving Operations

A successful rollout requires a **recovery plan** if a new rulepack causes mass false positives: roll back or temporarily downgrade just the noisy rule to **review-only** upon approval, rather than disabling all SAST/DAST.

## 4. Starting with an Owned Asset Inventory

Pick a small but representative pilot—for example, three applications: a Java Spring API, a TypeScript SPA, and a queue worker, including a multi-tenant service with complex authorization so DAST is thoroughly exercised.

### 4.1. Asset Inventory

| Asset | Key | Owner to Identify | Sample Risk |
|---|---|---|---|
| Repository | org/repo + default branch | Engineering owner, CODEOWNERS | Source changes |
| Monorepo module | repo/path + deploy artifact | Module owner | One repo shared across teams |
| Shared library | package/version | Library maintainer + adopters | One fix impacts multiple consumers |
| Runtime service | service ID + environment | Service owner/on-call | DAST target |
| API operation | service/method/route/version | API owner | Authz/validation/DAST |
| Identity/role | test realm + tenant/role | IAM & product owner | Scan auth matrix |
| Source language | repo/module/language | Build owner + AppSec | Parser/query support |
| Scanner policy | rule pack + version | AppSec | Detector accuracy |
| CI workflow | repo/environment | Platform/DevOps | Required quality gate |

**Do not rely on Git blame or the last committer as the default owner.** The last line editor might be a bot or someone who left the team. Use service catalogs/ownership mappings, CODEOWNERS, runtime on-call rotations, and business owners.

### 4.2. Useful Inventory Statuses

~~~text
IN_SCOPE
OUT_OF_SCOPE_APPROVED
NOT_DEPLOYED_VERIFIED
UNKNOWN_OWNER
UNSUPPORTED_LANGUAGE
NOT_SCANNED
SCAN_INCOMPLETE
ANALYZED
VALIDATED
~~~

"Unknown owner" is an **issue to resolve**, not a reason to drop findings from the backlog.

### 4.3. Sample Internal Asset Baseline

~~~yaml
# Internal data model; NOT a native Semgrep/CodeQL/ZAP config.
asset:
  id: "billing-api"
  repository: "demo-org/billing-api"
  module: "api"
  deployedArtifact: "billing-api:sha256:DEMO"
  languageGroups: [java, yaml]
  productionCriticality: HIGH
  dataClassification: SENSITIVE
  runtimeTarget: "https://billing-staging.example.test"
  authorizedScanScopeRef: "APPROVAL-DEMO"
  engineeringOwner: "billing-team"
  appSecReviewer: "appsec"
  riskOwner: "product-security-owner"
  escalation: "security-champion"
  inventoryVersion: "assets-v3"
  lastReviewed: "YYYY-MM-DD"
~~~

All names, addresses, and IDs are synthetic. Never store access tokens or PII in an inventory.

## 5. Only Capture a Baseline When Tools Are Healthy

A scan that nominally completes while skipping all Java sources or getting stuck on ZAP's login page should not be selected as a **security baseline**.

### 5.1. SAST Preflight

- Git checkout matches the exact commit/ref, required modules, and submodules.
- Semgrep parser/rules, source paths, **.semgrepignore**, and size/time budgets are valid.
- CodeQL database includes required languages and build mode; compiled languages like Kotlin are extracted per version.
- Rulesets/query suites enable all mandatory controls.
- No critical parse/extraction errors are ignored.
- Independent source-file inventory and skipped/unsupported lists exist.
- Scanner version, edition, ruleset hash, and report metadata are saved.
- Unit rule fixtures/positive controls pass for critical custom detections.

### 5.2. DAST Preflight

- Target environment/binary/image digest matches the release candidate.
- Scan scope (host/path/method) and approval are clear; excluded destructive routes are recorded separately.
- ZAP Context/User and Authentication Tester/smoke checks passed.
- `GET /me` confirms the right test identity/tenant; own-resource positive controls exist.
- Crawler/Client Spider or OpenAPI import suits the SPA/API.
- Role/tenant/resource ownership matrix has test fixtures.
- Runner does not hit 401/302 login loops, 415 payload errors, or mass 429/5xx responses.
- Active scan authorization and rate/side-effect budgets exist if used.
- Job warnings/errors and reports map to the exact scan ID.

### 5.3. A Clear Evaluation Criterion

~~~text
if toolRunFailed or fileScanIncomplete:
    BASELINE_STATUS = INVALID_OR_PARTIAL
elif authenticatedTargetRequired and authSmokeFailed:
    BASELINE_STATUS = INVALID_DAST_COVERAGE
elif importantInventoryUnitsMissing:
    BASELINE_STATUS = PARTIAL_WITH_EXPLICIT_GAPS
else:
    BASELINE_STATUS = VALID_FOR_RECORDED_SCOPE
~~~

Pseudocode is illustrative only. A **partial baseline is still useful for spotting gaps**, but it cannot serve as proof of a complete scan. The key is **keeping the word PARTIAL** in reports and remediation tasks.

## 6. Capturing the Baseline at a Reproducible Point

A **T0 baseline** must pin the source commit, build/runtime, and scanner configuration. Otherwise, subsequent PRs cannot distinguish genuinely new findings from a changed scanning surface.

### 6.1. T0 Pinning Keys

~~~yaml
# Internal baseline manifest example, not native scanner format.
baseline:
  id: "SAST-DAST-T0-2026-12-07"
  createdAt: "2026-12-07T00:00:00Z"
  inventoryVersion: "assets-v3"
  policyVersion: "security-policy-v2"
  scm:
    repo: "demo-org/billing-api"
    commit: "DEMO-SHA-A"
    sourceTreeHash: "DEMO-TREE-HASH"
    branch: "main"
  build:
    artifactDigest: "DEMO-IMAGE-DIGEST"
    profile: "production-like"
  scanners:
    semgrep:
      version: "RECORD"
      edition: "RECORD"
      rulesetHash: "RECORD"
    codeql:
      cliVersion: "RECORD"
      querySuite: "RECORD"
      databaseLanguages: [java]
    zap:
      version: "RECORD"
      automationPlanHash: "RECORD"
      target: "https://billing-staging.example.test"
      identityMatrixVersion: "roles-v3"
  evidence:
    sourceManifest: "restricted://baseline/source"
    scanReports: "restricted://baseline/reports"
    authProbe: "restricted://baseline/auth"
    triageDecisions: "restricted://baseline/triage"
~~~

A finding starting at **T0** does not mean it was created on date T0; it simply marks **the first time it was measured in the program**. If the scanner tracks git blame/introduction history from an earlier commit, store the introduction timestamp separately.

### 6.2. Capturing Per Scanner Independently

SAST code coverage and DAST API role coverage have **two different denominators**. You can align T0 around a release, but never add 3,000 source files and 40 endpoints into "3,040 assets scanned."

### 6.3. Baselines During Emergencies

If a critical reachable SQL injection is discovered during the pilot, handle it under the incident/security SLA immediately—do not park it in a "triage in 30 days" bucket just because it is a legacy finding.

## 7. Normalizing Finding Structure

Raw scanner outputs have tool-specific IDs, lines/URLs, severities, confidences, and messages. To manage across tools, use a **normalized finding record** retaining both native finding refs and organizational metadata.

~~~yaml
# Internal example, not Semgrep/CodeQL/ZAP native JSON.
finding:
  trackingId: "SEC-2026-0017"
  canonicalGroup: "billing-api|CWE-89|invoice-search|unsafe-query"
  nativeRefs:
    - tool: semgrep
      ruleId: "java.sql-injection"
      resultId: "SEMGREP-DEMO-41"
    - tool: codeql
      ruleId: "java/sql-injection"
      resultId: "CODEQL-DEMO-5"
  asset:
    repository: "demo-org/billing-api"
    service: "billing-api"
    commit: "DEMO-SHA-A"
    path: "src/main/java/demo/InvoiceRepo.java"
  evidence:
    source: "request-search-input"
    sink: "raw-sql-execution"
    dataflowRef: "restricted://evidence/SEC-2026-0017"
    runtimeValidated: false
  classification: NEEDS_TRIAGE
  baselineRelation: EXISTING_AT_T0
  severityByTool: HIGH
  businessRisk: UNASSESSED
  owner:
    engineering: "billing-team"
    reviewer: "appsec"
    riskAccepting: "security-risk-owner"
  dueDate: "YYYY-MM-DD"
~~~

Protect source snippets containing secrets, tokens, credentials, and HTTP headers before storing evidence in general-access systems.

### 7.1. Do Not Treat Native IDs as Immutable Lifetime Identifiers

Scanners can change fingerprints after file moves, formatting, source/sink shifts, or ruleset/version updates. One root cause can spawn multiple alert instances; conversely, one alert at a sink can involve multiple sources. Maintain a reviewer-verified **canonical case ID** alongside **native references** for cross-referencing.

### 7.2. Separating Severity, Confidence, Exploitability, and Priority

A **HIGH severity** finding with low confidence does not automatically outrank a confirmed **MEDIUM** with real data exposure. Priority requires **business context**; never alter native severity inside raw data to substitute for a risk decision.

## 8. Baseline Finding Lifecycle: Old, New, Fixed, Reopened

To detect "new issues," define a lifecycle rather than merely comparing two alert counts.

~~~mermaid
flowchart TD
    DET["Finding observed"] --> TRI{"Triage"}
    TRI -- "Confirmed" --> OPEN["Open confirmed"]
    TRI -- "False positive" --> FP["Dismissed FP with evidence"]
    TRI -- "Duplicate" --> DUP["Linked to canonical case"]
    TRI -- "Unknown" --> REVIEW["Needs investigation"]
    OPEN --> FIX["Code/config fix"]
    FIX --> VERIFY{"Rerun and regression"}
    VERIFY -- "Pass" --> CLOSED["Fixed verified"]
    VERIFY -- "Fail" --> OPEN
    OPEN --> ACC["Time-bound risk acceptance"]
    ACC --> EXPIRE{"Expiry or material change"}
    EXPIRE -- "Due/changed" --> REVIEW
    CLOSED --> REAPPEAR["Reopened if resurfaced"]
    REAPPEAR --> OPEN
~~~

### 8.1. Relationships to T0

| Label | When to Use | Mistake to Avoid |
|---|---|---|
| **BASELINED_EXISTING** | Seen at T0, still present | Auto-marking as accepted |
| **NEW_AFTER_BASELINE** | First evidenced on a new commit/scope after T0 | Confusing with a newly enabled rule |
| **RESURFACED** | Previously fixed/closed, reappeared after refactoring | Deleting old history |
| **REIDENTIFIED** | Old finding whose native ID shifted due to rename/rule | Counting as a new bug |
| **FIXED_VERIFIED** | Code fixed and scan/test confirms behavior gone | Relying on alert vanishing via ignore |
| **FALSE_POSITIVE_VERIFIED** | Detector's source/sink/assertion was wrong | Using in place of accepted risk |
| **ACCEPTED_RISK** | Real finding accepted by risk owner with time limit | Treating as fixed code |
| **STALE** | Run with different SHA/scan config, incomparable | Using as a release pass |
| **NOT_TESTED** | Missing evidence/coverage | Treating as no issues |

### 8.2. Do Not Conflate "Closed" with "Fixed"

In GitHub code scanning, an alert can be **fixed or dismissed**. Dismissal carries a reason and history, and does not mean code changed. In internal operations, report **fixed_verified** separately from **dismissed_false_positive / accepted_risk**.

### 8.3. Reopening Alerts When Conditions Change

A risk previously accepted based on a WAF or egress deny rule can become dangerous if the service moves to the public internet, identity scope changes, or the control stops working. Trigger **re-triage** on material changes rather than letting old decisions stay valid indefinitely.

## 9. "New vs. Old" Must Share the Same Denominator and Rule Scope

Common comparison error:

~~~text
T0: Semgrep ruleset A, only Java backend, 200 findings
T1: Semgrep ruleset A+B, Java+TypeScript, 360 findings

Naive conclusion: +160 new vulnerabilities.
~~~

**Incorrect.** Those 160 findings may come from **new detectors and expanded scope**, not new vulnerabilities introduced into code after T0.

### 9.1. Decomposing Variance

\[
\Delta \text{AlertCount} =
\Delta_{\text{code}}
+\Delta_{\text{scope}}
+\Delta_{\text{rules}}
+\Delta_{\text{engine}}
+\Delta_{\text{environment}}
+\Delta_{\text{fingerprint}}
+\Delta_{\text{triage}}
\]

This is a **causal taxonomy model**, not an independent additive equation inferable from raw counts; components interact and require evidence-based reconciliation.

### 9.2. Comparable Scenarios

| Change | Appropriate Interpretation |
|---|---|
| Only source code changed; tool/ruleset/scope fixed | Diff/new issues are more meaningful |
| Code unchanged; rulepack upgraded | Newly detected, not necessarily newly introduced |
| Tool starts scanning Kotlin | Expanded language coverage, do not blame devs for new bugs |
| ZAP adds admin role and OpenAPI | Newly exercised surface, not by default a code regression |
| Path changed from monorepo move | Reconcile fingerprints/root causes |
| Findings vanished due to scanner error | INCOMPLETE, never call Fixed |
| Triage marks 50 alerts as duplicates | Deduplicated count drops without 50 code fixes |

### 9.3. Three Fair Measures

1. **Newly introduced by code** under identical policy/scan coverage.
2. **Newly detected by expanded capabilities** across version changes.
3. **Existing unresolved risk backlog** with dedicated owners and SLAs.

This foundation protects developers from "inheriting old bugs that block every PR," while preventing new high-risk issues from slipping in.

## 10. Fingerprinting Findings to Reconcile Across Tools

You cannot rely solely on **line numbers**: adding an import shifts line 57 to 61, yet the bug is unchanged.

### 10.1. Suggested Matching Tiers

| Tier | Key | Risk |
|---|---|---|
| Exact-native | Tool + rule ID + fingerprint | Changing tool/rule creates false new alerts |
| Exact-location | Repo + SHA + path + line + rule | Renames/formatting cause drift |
| Semantic-group | CWE + source/sink + method/function + service | Risk of over-merging distinct instances |
| Root-cause-reviewed | Security ticket + code pattern and remediation owner | Requires human review, not fully automated |

**Rule of thumb:** You may **auto-dedupe at high confidence**, but never merge two findings solely because they share a CWE within a service. Two SQL injections in different handlers may require two independent fixes.

### 10.2. Reconciliation Pseudocode

~~~text
for result in current_scan_results:
    if exact_native_fingerprint_matches_existing:
        link_to_existing_case()
    else if strong_semantic_match_with_source_sink_context:
        queue_reviewer_confirmation()
    else:
        create_potential_new_case()

for old_case not seen_in_current_run:
    if scan_complete_for_original_scope_and_rule:
        queue_fix_or_rule_drift_verification()
    else:
        mark_unverified_due_to_coverage_or_tool_gap()
~~~

Never auto-close a finding simply because it vanished from **one** incomplete run. SARIF contains **results**, not a full inventory of files actually scanned.

## 11. Semgrep: Baselines When Starting Practical Use

**Semgrep** offers source scanning modes and platform/CI workflows depending on edition, version, and entitlement. During adoption, separate:

- **Baseline full scan:** capture the entire valid source scope, storing raw results + tool diagnostics.
- **Diff-aware / PR scan:** check new issues on PRs per the product configuration in use.
- **Triage decisions:** FP, acceptable risk, other, with reviewer/evidence.
- **Ruleset changes:** every rule must be tested and version-controlled.
- **Policy enforcement:** initially monitor/comment, then block high-precision rules.

### 11.1. Reference Semgrep CLI Commands

~~~bash
# Run only inside an authorized/lab repository.
semgrep --version

# Full scope scan using a team-approved config:
semgrep scan \
  --config ./security-rules \
  --json \
  --output semgrep-baseline.json \
  src

# Validate/test custom rules before putting into policy:
semgrep validate --config ./security-rules
semgrep test ./security-rules
~~~

Do not assume every Semgrep version shares identical CLI syntax; check **semgrep --help** and docs for your pinned version. JSON outputs may include source excerpts; store them in restricted CI artifacts and never commit raw reports containing secrets.

### 11.2. Diff-Aware Does Not Replace Full Scans

A PR scan may inspect only changed code and new findings (depending on Semgrep Platform/CI or specific workflow). Do not cite **new findings = 0** as proof that the existing backlog is gone. Run **nightly/release full scans** and maintain an explicit T0.

### 11.3. Semgrep Triage and Ignore Reasons

Semgrep Platform supports triage workflows such as **false positive**, **acceptable risk**, and **other**, though exact UI/controls vary by version and product. A genuine issue deferred for business constraints is **acceptable risk**, not a false positive. Retain the owner, justification, and expiry.

### 11.4. Watch Out for nosemgrep and Ignore Globs

- A **nosemgrep** comment or ignored path reduces findings, not risk—it is not remediation.
- **.semgrepignore** can accidentally exclude critical production directories.
- If the baseline rulepack changes, before/after results cannot be compared directly.
- "No findings" when parser/scans are skipped is **INCOMPLETE**, not safe.
- An overly broad rule needs **FP reduction via test fixtures and pattern refinement**, not disabling all SAST.

## 12. CodeQL: Code Scanning Alerts, Dismissals, and Rule Drift

**CodeQL** can run via GitHub code scanning or CLI/CI. Baseline quality depends on database extraction, query suites, languages, build modes, and upload results.

### 12.1. Mandatory Verification Items

- Repo/branch/commit of the result.
- CodeQL **default/advanced** setup and selected languages.
- Query suite/rule pack and versions.
- Database extraction status / compiled language builds.
- Native alert ID, rule, path, severity/security severity.
- Alert state: open/fixed/dismissed, dismissal reason/comment.
- Default branch vs PR affected branches.
- Scan file/language health and parser diagnostics.

### 12.2. What Does "No CodeQL Results in a PR" Mean?

According to GitHub docs, PR annotations depend on lines relevant to the **diff**. An old issue outside the diff may not appear on the PR even though it remains in the default-branch backlog. Therefore, a **clean PR check does not prove the repository is clean**. Moreover, default setup can be enabled yet skip scanning if no matching language is found or analysis fails; inspect tool status and actual analysis jobs.

### 12.3. Dismissed Does Not Mean Fixed

GitHub lets users dismiss alerts with a reason and reopen them later. When using GitHub as a baseline source, export both **state and dismissal reason** rather than reading only "Open alerts count." Preserve decision history and decision-makers per governance.

### 12.4. A Detector-Change Scenario

~~~text
T0:
  CodeQL security-and-quality suite, 78 alerts.

T1:
  Query suite broadened; 93 alerts, same source SHA.

Likely classification:
  newly detected due to query scope/engine change,
  not 15 newly introduced code vulnerabilities.
Action:
  triage newly observed results, update baseline version.
~~~

Numbers are illustrative; do not assume all differing results share a single root cause.

## 13. ZAP: DAST Baselines Cover Target, Login Session, and App Behavior

DAST has no single "baseline file" tied solely to a source SHA. With ZAP, a meaningful baseline must bind **deployed artifact**, **environment config**, **login/role**, **endpoint inventory**, **crawl/import mode**, **passive/active checks**, and **exercised coverage**.

### 13.1. Multi-Layered ZAP Baselines

| Layer | Question | Evidence |
|---|---|---|
| Environment | Is the app running the exact release? | Image digest, config/flags |
| Authorized scope | Which hosts/paths/methods may be scanned? | Context + written approval |
| Authentication | Is the session valid for the right user/tenant? | /me positive/expired negative |
| Discovery/import | How many operations does the scanner know? | ZAP Sites + OpenAPI import |
| Execution | Which operations ran with valid bodies/state? | Redacted HTTP History |
| Security validation | Which business assertions passed/failed? | Role/object/state test harness |
| Scanner checks | Which passive/active rules ran? | AF plan/alerts/diagnostics |
| Safety | Did egress/rate/destructive paths obey policy? | Safeguards, incident log |

### 13.2. "ZAP Baseline Scan" and "T0 Baseline" Are Not Synonyms

ZAP provides a **baseline scan** workflow focused on spidering and **passive scanning**, which differs from a security program's "baseline" (snapshot of assets/findings/triage state). Running a ZAP baseline scan does not prove active attacks or BOLA tests ran. Record the exact **scan mode** instead of using the word "baseline" to create false assurance.

### 13.3. The Login-Page Trap

~~~text
T0 run:
  OpenAPI operations inventoried: 24
  ZAP spider discovered public paths: 5
  Private operations exercised with test identity: 0
  Alerts: 0 high / 0 medium
  Auth /me smoke: FAIL

Proper T0 classification:
  AUTH_INCOMPLETE / DAST_COVERAGE_GAP
  NOT "baseline clean"
~~~

Keep this run as evidence of *misconfigured scanning*, never as baseline security assurance for the private API.

### 13.4. Managing ZAP Noise

- The same missing header may repeat across dozens of URLs/roles.
- Passive alert confidence differs from exploitability.
- Redirect/login loops generate low-value noise.
- API import shows route awareness, not handler execution.
- Changing scan modes/tokens/logins shifts the finding set.
- Active checks require app-owner approval and request budgets.
- "0 alerts" in an incomplete run is **missing evidence**, not a clean triage result.

### 13.5. Using Automation Framework exitStatus Properly

Per ZAP documentation, the **exitStatus job** sets exit codes based on alert levels (warnLevel/errorLevel) and belongs at the end of the plan. However, **risk-level exit codes do not verify auth or endpoint coverage**. Add external gates checking authenticated execution, role scenarios, inventory gaps, and scan freshness.

## 14. Merging Duplicate Findings Without Erasing Evidence

A source→sink SQL injection may be flagged by both Semgrep and CodeQL, while ZAP observes unsafe behavior on an API path. Do not create three fix tickets for the same line—nor erase the fact that three tools observed it.

### 14.1. Identifying Shared Root Causes

~~~mermaid
flowchart LR
    S["Semgrep finding"] --> MATCH["Correlate root cause"]
    Q["CodeQL finding"] --> MATCH
    Z["ZAP runtime evidence"] --> MATCH
    MATCH --> TICKET["One canonical remediation ticket"]
    TICKET --> LINKS["Keep all native refs and paths"]
    TICKET --> TEST["Source + runtime regression evidence"]
~~~

### 14.2. Avoid Over-Merging

| Two Findings | Can Merge? | What to Check |
|---|---|---|
| Semgrep & CodeQL on same query-builder source→SQL sink | Yes, if shared fix | Same source/sink, method, root cause |
| ZAP SQLi on /search & CodeQL on same handler | Possibly | Traces/call chain and runtime confirmation |
| Two SQLis across two services using same helper | Possibly multiple instances | Shared library fix and consumers |
| BOLA GET invoice A/B & BFLA DELETE invoice | Not by default | Object-vs-function policy |
| Two ZAP missing headers across routes | Possibly config-level fix | Gateway/nginx/root cause |
| One XSS and one CSRF on same /profile | No | Two distinct classes and fixes |
| Same CWE but different sources | Do not auto-merge | Remediation ownership differs |

**Deduplication is a remediation-management decision**, not permission to delete evidence. Record **duplicateOf** and the list of native references; after the shared fix, verify all affected paths.

### 14.3. Counting Accurately

~~~text
Raw tool findings at T0:
  Semgrep: 80
  CodeQL: 60
  ZAP: 20
  Raw total: 160

Reviewed duplicate overlaps: 30 instances
Canonical security cases: 130

Among 130:
  confirmed: 50
  needs investigation: 35
  false positive: 25
  accepted risk: 10
  not applicable/other: 10
~~~

Hypothetical data; do not subtract 30 overlaps before a reviewer confirms them. Report **raw alerts** and **canonical cases** separately so nothing gets blurred.

## 15. Noise Taxonomy: Not All "Noise" Is a False Positive

A program fails when it applies a single **ignore** label to every awkward finding.

| Status | Definition | Handling |
|---|---|---|
| **TRUE_POSITIVE_CONFIRMED** | Detector identified a genuine issue per threat model | Fix/mitigate/time-bound risk accept |
| **FALSE_POSITIVE** | Detector's asserted flow/issue is wrong | Document proof, refine rule, add negative fixture |
| **DUPLICATE** | Shares root cause with another case | Link to canonical ticket |
| **MITIGATED_EXTERNALLY** | Code path is real, runtime control mitigates | Assess residual risk/expiry, do not label FP |
| **NOT_REACHABLE_CURRENTLY** | Unreachable in current build/feature state | Document evidence, review if config changes |
| **OUT_OF_SCOPE_APPROVED** | Excluded from program per policy | Record alternative control and owner |
| **ACCEPTABLE_RISK** | Real issue accepted by risk owner | Time-boxed exception |
| **RULE_UNSUPPORTED** | Rule/engine cannot model it yet | Detector coverage gap |
| **SCAN_INCOMPLETE** | Parser/auth/tool/network failed | Fix scan and re-run |
| **NEEDS_INVESTIGATION** | Insufficient evidence | Assign triage deadline/owner |

### 15.1. Four Types of Noise

- **Signal noise:** overly broad rules lacking taint/source–sink checks, high FPs.
- **Presentation noise:** one bug repeated across hundreds of lines or duplicate alerts.
- **Operational noise:** broken scanners, stale reports, login-only scans, parse errors still surfacing UI alerts.
- **Governance noise:** alerts without owners, severity policies, triage reasons, or expiry.

Address each type with targeted fixes. **Do not eliminate presentation noise by turning off a valuable detector.**

### 15.2. "Needs Review" Is an Honest Status

A finding may be unconfirmed due to missing credentials, staging, or ownership; **NEEDS_INVESTIGATION** with an SLA and owner is far better than faking an FP label to make dashboards look tidy.

## 16. Accurately Classifying False Positives and False Negatives

A **false positive (FP)** is when a scanner flags a dangerous condition whose detector hypothesis is false within its scope/rule. A **false negative (FN)** is when a dangerous case in a known test corpus is missed by the scanner.

### 16.1. Concrete Examples

| Observation | Appropriate Classification |
|---|---|
| Rule flags `FakeCache.getForObject` as an HTTP call, though it does no networking | Potential FP after verifying receiver type |
| Code accepts arbitrary URLs, yet a firewall blocks outbound traffic | Dataflow is real with a mitigating control; not automatically FP |
| Header echoed in HTML, properly output-encoded | Possible FP depending on rule/context |
| Code enforces authz in middleware while rule checks only controller | Needs context; possible detector FP |
| Code has BOLA, but ZAP lacks tenant B user | Test coverage FN / not tested, not necessarily engine FN |
| Source has SQL injection, but query rule was disabled | Detector/coverage gap |
| Alert suppressed via inline comment | Suppressed, not Fixed |
| Legacy vuln has no known public exploit | Not proven unreachable, not automatically safe |

### 16.2. Turning an FP into Detector Improvement

1. Save finding path/rule/version and full redacted context.
2. Verify the actual receiver type, flow, and guards.
3. Create a **negative fixture** representing the safe pattern.
4. Add a positive fixture ensuring detection is preserved.
5. Refine the rule/query/model in a protected rules repository.
6. Run the test suite and full sample scan.
7. Compare FP rate, recall, and performance.
8. Update triage reasons and duplicate links.
9. Check whether temporary suppressions are still needed.
10. Do not delete an entire rule when it catches genuine cases.

### 16.3. Limits of Production Recall

\[
\operatorname{Precision}=\frac{TP}{TP+FP},\qquad
\operatorname{Recall}=\frac{TP}{TP+FN}
\]

Compute recall only on **labeled fixtures/corpora with ground truth**; in production, unknown vulnerabilities are **unobservable**. Never equate "0 recorded false negatives" with 100% recall.

## 17. Triage Playbook: From Alert to Decision

~~~mermaid
flowchart TD
    ALERT["New scanner alert"] --> HEALTH{"Run complete/within scope?"}
    HEALTH -- "No" --> INCOMPLETE["Fix scanner / mark incomplete"]
    HEALTH -- "Yes" --> ROOT{"Duplicate same root cause?"}
    ROOT -- "Yes" --> DUP["Link canonical issue"]
    ROOT -- "No" --> REAL{"Real vulnerable code or runtime behavior?"}
    REAL -- "No, proven" --> FP["False positive + fixture"]
    REAL -- "Unknown" --> REVIEW["Investigate with due date"]
    REAL -- "Yes" --> RISK{"Asset impact/exposure/controls"}
    RISK --> FIX["Fix and retest"]
    RISK --> MIT["Mitigated externally / residual risk"]
    RISK --> ACC["Risk acceptance with approval/expiry"]
    FIX --> VERIFY{"Retest code+runtime evidence"}
    VERIFY -- "Pass" --> CLOSED["Fixed verified"]
    VERIFY -- "Fail" --> FIX
~~~

### 17.1. Reviewer Checklist

- Who owns the asset/service, and is the code deployed?
- Which tool, rule, scan config, SHA/build, and timestamp produced it?
- Does the source→sink or HTTP request path truly exist?
- Does the risk involve authz, injection, SSRF, XSS, crypto, config, or dependency?
- What data/tenant/role, network exposure, and runtime context apply?
- Are there local validations, policy guards, WAFs, egress rules, or feature flags?
- Is there hard evidence for FP or duplicate, rather than a hunch?
- Are impact and exploit preconditions described?
- Is there a fix path with an owner, PR, and regression test?
- What rollback/risk-acceptance conditions apply if immediate fixing isn't possible?

### 17.2. Compact Decision Record

~~~yaml
# Internal triage ledger, not native scanner alert status.
triage:
  trackingId: "SEC-2026-0017"
  decision: "TRUE_POSITIVE_CONFIRMED"
  reviewer: "appsec"
  owner: "billing-team"
  severityNative: HIGH
  riskTier: HIGH
  reachability: "VALIDATED_IN_ISOLATED_STAGING"
  dataSensitivity: SENSITIVE
  evidence: "restricted://triage/SEC-2026-0017"
  remediationTicket: "SEC-FIX-0017"
  dueDate: "YYYY-MM-DD"
  nextReviewDate: "YYYY-MM-DD"
  rationale: "Request parameter reaches raw SQL execution"
~~~

Do not allow **reviewer = owner = risk acceptor** on sensitive cases when policy requires separation of duties.

## 18. Risk Prioritization: Scanner Severity Is Only an Input

A sound ranking considers:

\[
\text{Priority} =
f(\text{TechnicalSeverity},
\text{Reachability},
\text{Exposure},
\text{DataImpact},
\text{BusinessCriticality},
\text{CompensatingControls})
\]

Do not invent a pseudo-precise numerical score unless you have designed the model and normalized its inputs.

### 18.1. Prioritization Examples

| Case | Tool Severity | Conditions | Illustrative Priority |
|---|---|---|---|
| Public API SQLi, confirmed with fake data | High | Internet-exposed, sensitive fields | P0/P1 |
| Potential SSRF behind disabled feature flag | High | Not deployed, review evidence | Review then lower/keep |
| Missing security header on static public asset | Medium | Low impact in context | P3 |
| Runtime-confirmed cross-tenant invoice BOLA | Medium by generic tool | Sensitive cross-tenant exposure | P0/P1 |
| Hardcoded test credential in non-deployed fixture | High | No active secret, scope documented | FP/low risk per evidence |
| Reused secret in production CI repo | Medium by scanner | Live deployment credential | Urgent action |

**Business priority can differ from tool severity** based on evidence, but never silently overwrite the native score; store both values separately.

### 18.2. Caution When Severity Drops Due to External Controls

A WAF, feature flag, VPN, or egress deny may reduce exposure, yet a config change can instantly make the issue reachable. Attach **re-review triggers** on asset/host/rule changes rather than declaring a permanent FP.

### 18.3. When to Escalate Immediately

Confirmed issues involving **auth bypass, data exfiltration, or exposed live secrets**, widespread exploits, or critical assets require immediate escalation per emergency/incident policy. Roadmaps never override emergency prioritization.

## 19. Governing Suppressions and Ignores Properly

Suppressing noise is sometimes necessary, but improper suppression creates **monitoring blind spots**.

### 19.1. Six Distinct Actions

| Action | Nature | What to Record |
|---|---|---|
| **Fix** | Change source/config so security property holds | PR, tests, scan verification |
| **False-positive dismissal** | Conclude detector was wrong | Evidence, reviewer, rule regression |
| **Risk acceptance** | Real issue allowed to persist temporarily | Business risk owner, expiry, compensating controls |
| **Temporary suppression** | Mute alerts briefly | Narrow scope, ticket, expiry, review |
| **Duplicate closure** | Point to another root cause | Canonical tracking ID |
| **Out-of-scope exclusion** | Outside approved scan scope | Owner, alternative test, policy rationale |

### 19.2. Suppression Scopes

- **Finding-level:** triage a single issue in the platform.
- **Line/local:** `nosemgrep` or equivalent annotation with rationale.
- **Path-level:** ignore files/folders in scanner config.
- **Rule-level:** disable a rule for a repo group or whole organization.
- **Global policy:** drop an entire security category from gates.

The broader the scope, the higher the risk of **hiding future findings**. Prefer **fixing the detector** or targeted triage over organization-wide suppression.

### 19.3. Four Required Conditions

1. Specific **reason** (FP, accepted, duplicate, prohibited target) and evidence.
2. Clear **owner** plus appropriate reviewer/approver.
3. **Expiry date or change trigger** for re-review.
4. **Exact scope** verified not to break positive security fixtures.

### 19.4. Example Sound Decision

~~~text
Issue: SEC-2026-0017 (SQLi pattern)
Disposition: TRUE_POSITIVE
Decision: Fix in two sprints under approved SLA
Temporary mitigation: disable unsafe search filter behind flag
Risk owner approval: required
Suppression: NO global disable of java.sql-injection rule
Review trigger: deploy/config/rule change, or waiver expiry
~~~

An alert dismissed on GitHub may **stop appearing as an open alert on subsequent scans**, yet the security ticket/accepted-risk ledger must remain active until the real issue is fixed.

## 20. Code Owners Are Not Automatically Finding Owners

**CODEOWNERS** routes path reviews within a repository; in a monorepo, one file may serve multiple services. A DAST finding might reside in gateway or runtime configuration rather than a source path. Thus, **multi-dimensional ownership mapping** is needed.

### 20.1. Four Distinct Accountability Roles

- **Asset/service owner:** long-term accountability for the component.
- **Finding triage owner:** validates signal, classifies risk, opens ticket.
- **Remediation owner:** implements code/config fix and regression tests.
- **Risk acceptance owner:** holds authority to accept residual risk.

One individual may wear multiple hats on small teams, but high-risk acceptance should have independent approval.

### 20.2. Suggested Owner Routing Logic

~~~text
if finding has repository/module mapping:
    primaryRemediationOwner = serviceCatalog.owner(repo, module)
elif finding is gateway/WAF/ingress config:
    primaryRemediationOwner = platformServiceOwner
elif finding is runtime endpoint and API owner known:
    primaryRemediationOwner = apiOwner(operation)
elif finding is shared library used by many services:
    remediationOwner = libraryMaintainer
    affectedServiceOwners = allDeployedConsumers
else:
    owner = appsecTriageQueue
    status = UNASSIGNED_NEEDS_ROUTING
    routeDue = nextBusinessDay()
~~~

**Never leave the triage queue as a permanent owner.** AppSec coordinates, while teams empowered to modify the asset must own remediation. A case can have a **primary owner** plus multiple affected owners.

### 20.3. Ownership Boundaries Across Teams

| Finding | First Receiving Team | Collaborating Parties |
|---|---|---|
| SQLi in billing backend | Billing dev | AppSec, database owner |
| Cookie attributes from API gateway | Platform gateway | IAM, app team |
| BOLA invoice access | Billing API owner | Product authz owner, AppSec |
| Webhook SSRF in shared lib | Library maintainer | All consuming services |
| CodeQL DB fails to extract Kotlin | Platform/build owner | Kotlin team, AppSec |
| ZAP fails SPA login | DAST operator/platform | IAM, frontend team |
| 60-day acceptance exception | Designated risk owner | AppSec, engineering owner |

## 21. RACI: Who Does What at Each Step?

A reference model:

| Activity | AppSec | Dev/Service owner | Platform/DevOps | Product/API owner | Risk owner |
|---|---|---|---|---|---|
| Select pilot and service inventory | C | A/R | C | C | I |
| Select security rules/query suite | A/R | C | R | I | I |
| Run/optimize scanners and CI | C | R | A/R | I | I |
| Configure DAST auth/role scope | A/R | R | R | C | I |
| Confirm finding is genuine | A/R | R | C | C | I |
| Classify FP/duplicate | A/R | C | I | I | I |
| Fix source and write regressions | C | A/R | C | C | I |
| Fix gateway/CI config | C | C | A/R | I | I |
| Assess business impact | C | R | I | A/R | C |
| Accept residual risk | C | C | I | C | A/R |
| Track aged backlog | A/R | R | C | C | I |
| Set release gates and exceptions | A | R | R | C | C |

**R** executes, **A** is ultimately accountable, **C** is consulted, **I** is informed. This is an example setup; adapt it to real org structures and ensure accountability is never ambiguous. Never let "everyone is R" obscure a **primary ticket owner**.

### 21.1. Security Champions Do Not Replace AppSec

A developer security champion helps explain findings, organize rule tests, coordinate fixes, and gather feedback; they **do not automatically hold authority to accept High risk** solely by knowing security.

### 21.2. When Owners Leave or Services Transfer Teams

Tickets should bind to a **service catalog key**, not just an individual's email. When ownership changes, automatically reassign via on-call/manager mappings while preserving the audit trail. Unassigned tickets need a short routing SLA.

## 22. SLAs and Deadlines: Do Not Use One Day Count for Everything

**Illustrative SLAs** can split along two axes:

1. **Time to triage:** from valid finding evidence to classification and owner assignment.
2. **Time to remediate:** from confirmed risk to verified fix/mitigation.

### 22.1. Example Table (Not a Mandatory Standard)

| Risk Level | Triage Target | Remediation Target | Condition |
|---|---|---|---|
| **Critical validated** | Within 1 business day or faster | 48–72 hours or per incident process | Active exposure |
| **High validated** | 2 business days | 14 calendar days | Prioritized within sprint |
| **Medium validated** | 5 business days | 30–60 calendar days | Per owner/risk |
| **Low validated** | 10 business days | 90 calendar days | Per backlog |
| **Unverified FP/duplicate** | 5 business days | No fixed code SLA | Requires triage evidence |
| **Scanner incomplete** | Same day signal received if release gate | Re-run per release SLA | Never treat as 0 issues |
| **Unassigned** | 1 business day | — | Ownership escalation |

These thresholds are **practice suggestions for learners**, not mandates from OWASP, CodeQL, or Semgrep. Organizations must calibrate them to contractual obligations, exposure, risk appetite, capacity, and industry regulations.

### 22.2. When Does the SLA Clock Start?

Clearly define **detection time, triage completion, risk confirmation, ticket owner acknowledgment, fix merged, fix deployed, and verification pass**. Never overwrite the original detection date on every scanner re-report to "reset the clock."

### 22.3. Escalation

- Confirmed critical and reachable finding → security on-call.
- Owner misses triage SLA → service manager.
- Expired exception → risk owner + AppSec review; avoid auto-extension.
- Mandatory scanner incomplete before release → pipeline policy gate, platform owner.
- Aged backlog unchanged for 2 review cycles → portfolio risk review.

## 23. Quality Tickets: Enough Context for Developers to Fix

A finding ticket missing source/sink, reproduction, and expected behavior bounces back to AppSec repeatedly. Good tickets are concise yet **actionable**.

~~~yaml
# Generic issue schema; not native GitHub/Semgrep/ZAP format.
ticket:
  id: "SEC-FIX-0017"
  title: "Potential SQL injection in invoice search filter"
  primaryOwner: "billing-team"
  appSecReviewer: "appsec-reviewer"
  businessRiskOwner: "billing-product-risk-owner"
  assetId: "billing-api"
  sourceCommit: "DEMO-SHA-A"
  deployedBuild: "DEMO-IMAGE"
  sources:
    - tool: "semgrep"
      findingRef: "SEMGREP-DEMO-41"
    - tool: "codeql"
      findingRef: "CODEQL-DEMO-5"
  severity: HIGH
  businessRisk: HIGH
  status: CONFIRMED_PENDING_FIX
  summary: "User input reaches raw SQL construction"
  evidence: "restricted://SEC-FIX-0017"
  expectedBehavior: "All query parameters are bound, ownership enforced"
  remediationProposal: "Use parameter binding and approved query API"
  acceptanceTests:
    - "Safe fixture input does not alter SQL structure"
    - "Authorization response excludes other-tenant rows"
  ownerAcknowledged: false
  dueDate: "YYYY-MM-DD"
  exceptionId: null
~~~

### 23.1. What Never Goes into Public Tickets

- Production credentials, unredacted JWTs/cookies.
- Real customer PII or payloads inside HTTP responses.
- Exploit payloads targeting out-of-scope data.
- Full DB dumps or private certificates.
- Unrelated third-party system details.

Use **restricted evidence refs** and test fixtures; provide enough proof for developers to fix without leaking secrets.

### 23.2. Ticket Acceptance Criteria

- Code/config change reviewed by owner.
- Unit/integration tests verifying the security property.
- SAST rule/query match gone because of a real fix, not an ignore.
- DAST retest if the issue involves runtime/authz.
- Verified on the exact commit/build/deployed artifact.
- No functional or security regressions introduced.
- Ticket closed as **FIXED_VERIFIED** after validation, not merely upon merge.

## 24. Ownership Across the Finding Lifecycle

~~~mermaid
flowchart LR
    DETECT["Scanner produces evidence"] --> QUEUE["AppSec triage queue"]
    QUEUE --> ROUTE["Service catalog / CODEOWNERS routing"]
    ROUTE --> ACK["Engineering owner acknowledges"]
    ACK --> TRIAGE["TP/FP/duplicate/risk assessment"]
    TRIAGE --> FIX["Fix or approved mitigation"]
    FIX --> RETEST["Re-scan + security regression"]
    RETEST --> CLOSE["Close verified or reopen"]
    TRIAGE --> ACCEPT["Risk owner signs time-bound exception"]
    ACCEPT --> REVIEW["Expiry and material-change review"]
~~~

### 24.1. Four Accountability Checkpoints

| Checkpoint | Who Signs / Marks? |
|---|---|
| **Finding received** | Pipeline/importer confirms complete metadata |
| **Owner assigned** | Service owner or manager accepts responsibility |
| **Triage decision** | AppSec reviewer + team evidence |
| **Risk accepted / fixed verified** | Risk owner for accepted; AppSec/QA for fixed |

### 24.2. Avoiding "Every Owner Is Plausible" Ping-Pong

An API **CORS** alert could stem from gateway config, service middleware, or CDN. Initial routing to the API owner makes sense, but root-cause analysis may transfer remediation to platform. Keep the **primary ticket owner** attached until the receiving team confirms acceptance, preventing endless ticket ping-pong.

## 25. Developer Workflow: From PR Annotation to Verified Fix

Developers need the **right evidence, right owner, and right priority**, not 200 generic warnings.

~~~mermaid
flowchart TD
    PR["Developer opens PR"] --> SCAN["CI scan+health+scope"]
    SCAN --> NEW{"New blocking candidate?"}
    NEW -- "No" --> NORMAL["Normal review, track legacy debt"]
    NEW -- "Yes" --> ANN["PR annotation: rule/flow/fix/owner"]
    ANN --> ANSWER{"Developer response"}
    ANSWER -- "Fix" --> RETEST["Patch and rerun tests"]
    ANSWER -- "Possible FP" --> APPS["AppSec review evidence"]
    ANSWER -- "Risk exception" --> RISK["Risk-owner approval"]
    RETEST --> NEW
    APPS --> NEW
    RISK --> NEW
~~~

### 25.1. Valid Response Paths

- **Fix:** code/config PR, security tests, and scan verification.
- **FP claim:** prove source/sink, receiver type, guard, or response contradicts rule assumptions.
- **Duplicate:** point to the canonical ticket and shared root cause.
- **Accepted risk:** document business impact, compensating controls, approver, and expiry.
- **Not reachable:** provide deploy/feature/config evidence, not just an opinion.
- **Scanner issue:** parser errors, file skips, rule/engine version, and reproducibility.
- **Wrong owner:** update service-catalog routing while keeping tracking intact.

A developer can respond to a finding, but **cannot self-grant High-risk suppression without a reviewer**. Security policies and CODEOWNERS must be protected against changes that bypass scans.

### 25.2. Three Feedback Tiers

| Tier | Role |
|---|---|
| IDE/local | Early developer feedback, not necessarily a gate |
| PR comment/annotation | New candidates with source/sink traces and remediation steps |
| Portfolio/release review | Legacy backlog, SLAs, risk exceptions, and trends |

## 26. Staged Gate Rollout: Observe → Comment → Selective Block

| Stage | Operation | Exit Criterion |
|---|---|---|
| **Observe** | Full baseline, monitor-only, measure FPs/coverage | Scan health + T0 evidence |
| **Comment** | Annotate high-signal new findings without broad blocking | Developer feedback and triage SLA |
| **Selective block** | Block approved high-confidence/high-risk rules | Stable precision, exception workflow |
| **Scale** | Add services/languages/roles, full nightly scans | Sustainable coverage and ownership |

### 26.1. Observe Does Not Mean "Ignore"

Even in monitor mode, **confirmed critical reachable issues** must follow incident/security policy. Baseline legacy debt still has remediation owners and SLAs. Never use "pilot" as an excuse to stall critical vulnerabilities.

### 26.2. Choosing Rules to Block

- Prioritize clear source→sink flows, concrete fixes, and low FPs.
- Require **positive/negative test fixtures** and pinned engine/versions.
- Triage across a representative corpus beforehand.
- Distinguish newly introduced from newly detected via rulepack updates.
- DAST business assertions require controls, not just generic alert counts.
- Maintain reviewer/waiver workflows and rule-regression rollbacks.

### 26.3. When a New Rule Makes CI Noisy

Do not turn off all SAST. Downgrade **only that rule** to review-only upon approval, add fixtures, check for missed TPs, refine source/sink modeling, and roll back out—keeping an audit trail.

## 27. Layered CI Quality Gates Instead of a Single Alert Threshold

~~~mermaid
flowchart TD
    SHA["Checkout expected commit"] --> INV["Asset inventory and required controls"]
    INV --> TOOL["SAST and authorized DAST"]
    TOOL --> HEALTH{"Scan/report healthy?"}
    HEALTH -- "No" --> INCOMP["INCOMPLETE"]
    HEALTH -- "Yes" --> COVER{"Required coverage?"}
    COVER -- "No" --> GAP["COVERAGE_GAP"]
    COVER -- "Yes" --> BLOCK{"Blocking new risk / expired waiver?"}
    BLOCK -- "Yes" --> FAIL["FAIL or POLICY_BLOCK"]
    BLOCK -- "No" --> PASS["PASS for tested scope"]
~~~

### 27.1. Four Pillars

1. **Tool health:** scanner finished, output parses, queries/rules enabled, artifact matches SHA.
2. **Coverage:** repository/source/language and authenticated DAST operations/roles exercised.
3. **Security findings:** confirmed/new high-risk cases per policy, plus old debt holds.
4. **Governance:** suppressions, waivers, CODEOWNERS, and approvals remain valid.

### 27.2. Gate Pseudocode

~~~text
function decide(run, baseline, policy):
    if run.sourceSha != expectedSha:
        return STALE_RESULT
    if run.requiredScannerFailed or run.reportMissing:
        return INCOMPLETE
    if run.rulesetNotApproved:
        return POLICY_REVIEW
    if run.mandatoryLanguageOrSourceGap:
        return COVERAGE_GAP
    if run.dastRequired and not run.identityVerified:
        return AUTH_INCOMPLETE
    if run.dastRequired and run.operationCoverage < policy.floor:
        return COVERAGE_GAP
    if run.highRiskAuthorizationGap > policy.maxGap:
        return COVERAGE_GAP
    if run.confirmedBlockingNewIssue or run.expiredRiskException:
        return FAIL
    return PASS_FOR_TESTED_SCOPE
~~~

**Pseudocode** illustrates internal design, not a native scanner API. On `SCAN_INCOMPLETE`, zero findings must never convert to PASS. Floors must be approved by service/risk owners rather than copied blindly from examples.

## 28. Sample GitHub Actions Workflow for a Semgrep Pilot

This is an **unexecuted example workflow** illustrating only the order of validation → rule fixtures → scan. Production use requires pinning dependencies and adding coverage gates.

~~~yaml
# .github/workflows/security-pilot.yml -- educational example
name: SAST observe pilot

on:
  pull_request:
  push:
    branches: [main]

permissions:
  contents: read

jobs:
  semgrep-observe:
    runs-on: ubuntu-latest
    timeout-minutes: 15
    steps:
      - uses: actions/checkout@v4
      - name: Install Semgrep
        run: |
          python -m pip install semgrep
          semgrep --version
      - name: Validate custom rules
        run: |
          semgrep validate --config ./security-rules
      - name: Unit-test rule fixtures
        run: |
          semgrep test ./security-rules
      - name: Scan selected source
        run: |
          semgrep scan \
            --config ./security-rules \
            --json --output semgrep-results.json \
            src
      - name: Save redacted findings for triage
        if: always()
        uses: actions/upload-artifact@v4
        with:
          name: semgrep-observe
          path: semgrep-results.json
          if-no-files-found: warn
          retention-days: 7
~~~

### 28.1. Before Real-World Adoption

- Pin **full action commit SHAs** and Semgrep version/container digests.
- Improve report metadata: source SHA, rulepack hash, parse/skip diagnostics.
- Never put real secrets into logs or fork PR jobs.
- Never treat intentionally vulnerable fixtures as production findings.
- Add separate CodeQL setup with the right build mode and entitlement.
- Run ZAP on authorized staging with identity/endpoint coverage gates.
- Protect rules, ignores, and workflows via CODEOWNERS/branch protection.
- Enforce scoped artifact permissions and retention/redaction.
- Block only new high-confidence findings after the pilot.
- Never treat artifact upload or exit 0 as scanner completion.

## 29. ZAP Automation Framework: exitStatus Does Not Prove DAST Coverage

A fragment using ZAP's **exitStatus job** (place at the end of the jobs array):

~~~yaml
# Fragment to append to an approved ZAP AF plan, not a complete plan.
- type: exitStatus
  parameters:
    errorLevel: High
    warnLevel: Medium
    okExitValue: 0
    errorExitValue: 1
    warnExitValue: 2
~~~

Per ZAP docs, the AF CLI exits by default with **0 when no issues are reported, 1 on error, and 2 on warning**, and `exitStatus` customizes these thresholds. However, these codes **do not prove the scanner logged in or reached private endpoints**.

### 29.1. External DAST Gate

~~~text
target digest = expected release digest?
ZAP Context/user and authorized scope verified?
GET /me returns correct synthetic identity/tenant?
own A/B positive controls valid?
required private route-methods exercised?
role/object/state security scenarios validated?
no missing high-risk operations?
scan errors/warnings/report freshness checked?
active scan only if explicitly approved?
~~~

If **/me returns 401 with 0 alerts** → **AUTH_INCOMPLETE**, not clean. If the scanner imports all OpenAPI routes yet every request returns 401 → discovery may be complete, while execution is 0. Keep **imported, exercised, and validated** distinct.

### 29.2. An Admin Crawl Does Not Replace a Role Matrix

An admin account seeing all APIs does not prove a viewer is blocked from BOLA/BFLA. Build a **role × operation × tenant/owner × state** matrix, testing positive controls and zero side effects. ZAP observes traffic, while integration tests provide business assertions.

## 30. 30–60–90 Day Roadmap: Owners and Deliverables

This is a sample roadmap turning T0 into an operational process—**not an imposed SLA**. Small teams can combine roles; large enterprises may span multiple release cycles.

### 30.1. Days 0–30: Preparation and Baseline Measurement

| Week | Activity | Primary Owner | Output |
|---|---|---|---|
| 1 | Pick pilot services, data tiers, and scan scope | AppSec + service owners | Asset inventory, authorization |
| 1 | Lock repository/module/API/role inventory | API/engineering owners | Versioned manifest |
| 2 | Provision Semgrep/CodeQL/ZAP runners | Platform | Tool health logs, config |
| 2 | Verify language extraction and auth smoke | Build + IAM | Source and runtime evidence |
| 3 | Run full T0 scans and store reports | AppSec/platform | Baseline manifest |
| 3 | Dedupe findings, triage high-risk first | AppSec/owners | Canonical backlog |
| 4 | Tune top noisy rules, add fixtures | AppSec/security champions | Rule regression suite |
| 4 | Approve RACI, SLAs, exceptions | Service/risk owners | Signed process |

**Phase 1 exit criteria:** clear visibility into what was and wasn't scanned, repeatable scans, owned critical issues, and no hidden dangerous scanner gaps.

### 30.2. Days 31–60: Integrating Feedback into Developer Workflows

| Week | Activity | Primary Owner | Output |
|---|---|---|---|
| 5 | Enable PR comments for high-signal rules | Platform/AppSec | Feedback log |
| 5 | Weekly review of FPs and duplicates | AppSec + dev | Triage cases |
| 6 | Fix top confirmed High/critical backlog | Service teams | PRs + retests |
| 6 | Close DAST auth/role/endpoint gaps | API/IAM/platform | Coverage evidence |
| 7 | Reconcile ruleset changes against T0 | AppSec | Change record |
| 7 | Design selective blocking + exceptions | AppSec/risk | Approved policy |
| 8 | Pilot blocking a few rule categories | Platform/champions | Merge impact metrics |
| 8 | Rehearse incident/risk escalation | Team leads | Tabletop findings |

**Phase 2 exit criteria:** developers know how to handle alerts; detector noise is measured and shrinking; selective blocking works on select high-confidence categories without paralyzing pipelines.

### 30.3. Days 61–90: Scaling and Managing the Risk Portfolio

| Week | Activity | Primary Owner | Output |
|---|---|---|---|
| 9 | Onboard next 2–3 services | Service owners | Onboarding packets |
| 9 | Automate ticket routing via service catalog | Platform | Routing tests |
| 10 | Add release coverage/exception gates | DevOps/AppSec | Gate test logs |
| 10 | Verify full SAST/nightly DAST consistency | Platform/IAM | Trend by run/SHA/role |
| 11 | Review overdue Highs and accepted risks | Risk owners | Portfolio decisions |
| 11 | Review uncovered languages/private endpoints | AppSec | Coverage gap ledger |
| 12 | Audit process and ownership handoffs | All owners | Improvements |
| 13 | Capture controlled T90/rebaseline | AppSec/platform | T0–T90 retrospective |

**Phase 3 exit criteria:** a program with owners/SLAs and coverage evidence, accurate blockers, zero incomplete scans passing as PASS, and triaged/scheduled legacy backlogs.

### 30.4. Do Not Force the Same Roadmap on Every Service

Multi-tenant SaaS prioritizes authz role/object DAST; JVM monorepos prioritize build/extraction; queue workers prioritize message flows/source modeling; public marketing sites have different inventories. **Asset risk dictates sequencing**, not scanner finding volume.

## 31. Service Onboarding Packet: Onboarding New Teams Without Reinventing the Wheel

~~~yaml
# Internal onboarding schema; all identifiers are illustrative.
service:
  id: "billing-api"
  engineeringOwner: "billing-team"
  businessOwner: "billing-product"
  securityChampion: "billing-security-champion"
  riskAcceptanceOwner: "authorized-risk-owner"
  repository: "demo-org/billing-api"
  languages: [java, yaml]
  mandatoryControls: [semgrep, codeql, zap]
  stagingTarget: "https://billing-staging.example.test"
  authorizedScopeRef: "approval-demo"
  testIdentitiesRef: "secret-manager://demo-only"
  authzMatrixVersion: "roles-v3"
  routeInventoryVersion: "api-v2"
  baselineId: "T0-BILLING-DEMO"
  securityPolicyVersion: "policy-v2"
  firstTriageMeeting: "YYYY-MM-DD"
  escalationGroup: "billing-oncall"
~~~

### 31.1. A Complete Onboarding Packet

1. Approved asset catalog/owner mapping.
2. Source language/build instructions and list of required scanners.
3. Rulesets, queries, and protected CI configurations.
4. DAST staging scope, role fixtures, and HTTP client auth method.
5. Baseline run ID, SHA, and known coverage gaps.
6. Ticket/triage/status conventions.
7. SLAs and risk acceptance workflow.
8. Security champion/on-call escalation paths.
9. Dashboard with numerators and denominators.
10. Plan for handling scanner errors and detector regressions.

### 31.2. Code and Result Access Controls

Scanners read private source, secrets, and HTTP traffic. Apply least privilege, audit logging, retention limits, and encryption at rest per policy. A tool wired into CI does not automatically get permission to ingest production customer data.

## 32. Meaningful Metrics: Coverage, Accuracy, Triage, and Remediation

Reports must declare **denominators, units, scope, and timestamps**.

### 32.1. Coverage Metrics

\[
C_{\text{repo}}=\frac{\#\text{repos required scans complete}}{\#\text{eligible repos}}
\]

\[
C_{\text{file}}=\frac{\#\text{eligible files fully analyzed}}{\#\text{eligible source files}}
\]

\[
C_{\text{authz}}=\frac{\#\text{required authz scenarios validated}}{\#\text{required authz scenarios}}
\]

Never substitute SonarQube unit-test line coverage for SAST file coverage, or ZAP OpenAPI imports for authenticated handler execution.

### 32.2. Ownership and Triage

\[
C_{\text{owner}}=\frac{\#\text{open canonical cases with primary owner}}{\#\text{open canonical cases}}
\]

\[
C_{\text{triageSLA}}=\frac{\#\text{eligible cases triaged within SLA}}{\#\text{eligible cases due for triage}}
\]

\[
\operatorname{ConfirmedPrecision}=\frac{TP}{TP+FP}
\]

**Precision on a triaged corpus carries selection bias**; reviewing only High alerts does not establish precision across Low findings.

### 32.3. Remediation Measures

- Median/P90 time-to-triage.
- Median/P90 time-to-remediate by risk.
- Open confirmed backlog by aging buckets (0–7, 8–30, 31–90, >90 days).
- Overdue High/Critical count.
- Reopened after verified fixes.
- Accepted risks, waiver expiries, and review triggers.
- New blocking issues fixed before merge.
- DAST auth/coverage incomplete rate.
- Parser/extraction failures and skipped files.
- Developer appeals / FP reversal rate.
- Owner acknowledgment time.

### 32.4. Dropping Alert Counts Do Not Prove Improved Security

If findings drop 200→20 by turning off 80% of rules, that is **reduced detector coverage**. Dashboards must display **ruleset hash/version, source/endpoint denominator, scan mode, and exclusions** alongside finding counts.

### 32.5. Example Ownership Progress After Four Weeks

~~~text
T0:
  canonical open cases: 120
  assigned primary owner: 75
  ownership coverage = 75/120 = 62.5%

T4:
  open cases: 100
  assigned primary owner: 98
  ownership coverage = 98/100 = 98%
  fixed verified since T0: 15
  time-bound accepted: 5

Improvement:
  ownership improved,
  but count decrease requires separate fix/FP/duplicate/exclusion evidence.
~~~

## 33. Dashboards Should Show Next Actions, Not Just Colors

| KPI | Hypothetical Value | Decision |
|---|---|---|
| Repositories with all required SAST | 9/12 | 3 repo gaps: platform + dev owners |
| Kotlin CodeQL extraction complete | 0/2 modules | Fix build/extractor |
| Authenticated DAST operations | 31/50 | API/IAM route + session work |
| Canonical cases assigned | 98/100 | Route 2 unassigned |
| High confirmed overdue | 3 | Risk owner escalation |
| Unreviewed baseline | 24 | Triage allocation |
| Expired exceptions | 2 | Re-review |
| PR FP appeal rate | 12% | Tune 2 rule families |
| Scanner incomplete jobs | 4/30 | Stabilize runner |
| Newly validated Critical | 1 | Emergency response |

**Numbers are hypothetical.** Maintain drill-down to exact files/routes, owners, scan IDs, waivers, and evidence.

### 33.1. Shifting Denominators Across Weeks

~~~text
Week    Eligible repos   Complete scans   Coverage
T0      10               7                70%
T1      12               9                75%
T2      12               11               91.7%
~~~

From T0→T1 coverage rose 5 points while 2 repos entered the inventory; analyze source/denominator deltas rather than casually claiming "better scanning."

### 33.2. Ways Metrics Are Artificially Inflated

- Shrinking the denominator by excluding high-risk services.
- Mass-dismissing alerts without evidence.
- Disabling noisy detectors right before report snapshots.
- Pushing back `dueDate` to escape overdue status.
- Labeling unrelated findings as duplicates.
- Marking failed scans as N/A.
- Calling a PR changed-files scan a full baseline.
- Counting a login-only DAST run as a 100% DAST pass.

**Audit logs and scope-change approvals** protect dashboards from misrepresenting reality.

## 34. Controlled Rebaselining Without Erasing T0 History

**Rebaselining** means adding a T1/T2 snapshot with rationale and mappings, without resetting debt or erasing accepted risks.

### 34.1. Triggers Requiring a Rebaseline

- Significant change in Semgrep/CodeQL engine, edition, or ruleset/query suite.
- Repo adds a language, monorepo splits modules, or build mode changes.
- ZAP expands from passive to authorized active or adds test roles.
- API versions/routes/inventory change; app moves SPA/API hosts.
- File ignore patterns and exclusions change.
- DAST target build or feature flags are no longer comparable.
- Scanner fingerprint convention changes causing alert churn.
- Team/service owner changes after reorganization.

### 34.2. T0→T1 Procedure

1. Freeze T0 asset scope, raw reports, triage decisions, and exceptions.
2. Approve change requests for rules/engines/scope/owners.
3. Run a common subset for an apples-to-apples comparison where feasible.
4. Separate newly detected (from rule expansion) from newly introduced in code.
5. Map native fingerprints and canonical cases with reviewer oversight.
6. Keep open confirmed tickets and accepted risks when a tool goes silent.
7. Run positive/negative rule fixtures after upgrades.
8. Re-review excluded sources/operations and waivers.
9. Capture the T1 manifest with versions, dates, and owners.
10. Send the delta report and rationale to stakeholders.

### 34.3. Sample Rebaseline Record

~~~yaml
rebaseline:
  from: "T0-BILLING-DEMO"
  to: "T1-BILLING-DEMO"
  reason: "Add TypeScript analysis and viewer role DAST"
  sourceShaSame: true
  ruleChanges:
    added: ["typescript-security-pack"]
    removed: []
  inventoryChanges:
    addedLanguageModules: ["frontend:typescript"]
    addedRoles: ["viewer-B"]
  newlyDetected: 22
  newlyIntroducedByCode: 0
  possibleFingerprintDrift: 3
  approvedBy: ["appsec", "service-owner"]
  evidence: "restricted://rebaseline/T1"
~~~

Only record **newlyIntroducedByCode: 0** with proof that source code did not change, never by assumption. When code and rules change simultaneously, mark **classification pending** until comparing matched configs/scopes.

## 35. Case Study: Turning Scanners On for the First Time Yields Hundreds of Alerts

### 35.1. Hypothetical Environment

~~~text
billing-api         Java/Spring, multi-tenant REST
identity-service    Java/Kotlin, authentication
billing-ui          TypeScript SPA
export-worker       Kotlin, background queue jobs
shared-http-client  Java, shared across three services
infra-platform      Terraform/Kubernetes/CI YAML

Tools: Semgrep, CodeQL, OWASP ZAP
CI: PR, nightly, release
Test environment: isolated staging with fake tenant A/B
~~~

**No real targets were scanned.** All figures are illustrative.

### 35.2. T0 Snapshot

| Metric | Value | Meaning |
|---|---|---|
| Eligible production repos | 6 | Source inventory |
| Repos meeting SAST required controls | 4 | 4/6 = 66.7% |
| CodeQL Kotlin extraction | 0/2 modules | Language gap |
| REST operations in-scope | 25 | API inventory |
| Authenticated operations exercised | 18 | 18/25 = 72% |
| Required authz scenarios validated | 12/30 | 40% |
| Semgrep raw findings | 150 | Native count |
| CodeQL raw findings | 120 | Native count |
| ZAP raw alerts | 50 | Native count |
| **Raw total** | **320** | Un-deduped |
| Reviewed duplicate instances | 60 | Verified overlap |
| **Canonical cases** | **260** | 320−60 |
| Canonical cases assigned owner | 198 | 198/260 = 76.2% |

T0 is a **partial baseline with coverage gaps**, not "all assets scanned." Specifically, CodeQL Kotlin 0/2 and DAST authz 12/30 are owned tasks to fix.

### 35.3. Classification of 260 Cases After One Triage Cycle

| Group | Cases | Action |
|---|---:|---|
| Confirmed true positive | 85 | Fix/mitigate/accept with approval |
| False positive verified | 70 | Rule tuning + negative fixtures |
| Risk accepted time-bound | 20 | Re-review at expiry |
| Needs investigation | 65 | Assign reviewer and due date |
| Not deployed/not applicable verified | 20 | Evidence and change trigger |
| **Total** | **260** | Duplicates not counted again |

Do not add **accepted risk** into **fixed verified**. They remain residual risk.

### 35.4. Three Assigned Bottlenecks

**Rule noise:** A custom Semgrep rule flagged dynamic URLs without checking actual network sinks. 35 FPs from that rule → AppSec added positive/negative tests and switched to taint/typed patterns where appropriate; kept monitor-only before blocking.

**SAST coverage:** CodeQL Java/Kotlin build mode failed to extract Kotlin. Platform/build owner fixed it, checked source manifests and parser diagnostics, and captured T1 once language coverage rose.

**DAST authz coverage:** ZAP had an admin session but lacked viewer-A→invoice-B1 negative tests. API owner created fake tenant fixtures and an authz matrix; AppSec verified security oracles rather than treating admin crawling as sufficient.

### 35.5. After 60 Days (Hypothetical Data)

~~~text
T0:
  canonical open cases = 260
  with primary owner = 198 (76.2%)
  SAST repos fully covered = 4/6
  DAST authz validated = 12/30

T60:
  canonical open cases = 205
  with primary owner = 200 (97.6%)
  fixed verified since T0 = 30
  FP decisions now backed by regression fixtures = 55
  SAST repos fully covered = 6/6
  DAST authz validated = 24/30
~~~

Dropping **260→205** does not automatically mean **55 fixes**. It can reflect reclassifications, duplicates, accepted exceptions, newly detected findings, or scope drift. A reconciliation ledger is required. The 30 recorded fixes must have **source/deploy retest evidence**.

### 35.6. A New PR Introduces SQL Injection

Semgrep and CodeQL both report source→sink in a Spring handler. AppSec confirms the root cause and creates **one canonical ticket** preserving both tool refs. The PR is blocked by an approved high-confidence rule. The developer switches to prepared statements/bound parameters, adds tests, re-runs source analysis and integration tests, and closes as **FIXED_VERIFIED** after deployment/version verification.

Legacy findings unrelated to the PR remain under their owners/SLAs; a confirmed reachable Critical legacy bug can still trigger a separate release hold per policy.

### 35.7. Good Headline Numbers Still Leave Residual Gaps

Authz 24/30 means 6 scenarios remain unvalidated. If two of those are high-risk cross-tenant exports, the release can still be policy-blocked despite 100% repo coverage, 97.6% ownership, and 0 new alerts.

## 36. Matrix of 48 Test Cases for Baselines, Noise, Ownership, and CI

This matrix is a **lab test plan for policies and scanner workflows**, not an execution log.

| ID | Scenario | Expected |
|---|---|---|
| B01 | Production repo outside asset inventory | Inventory gap |
| B02 | Approved archived no-deploy repo | Approved exclusion |
| B03 | Baseline scan on wrong SHA | STALE_RESULT |
| B04 | CodeQL missing Kotlin extraction | Language INCOMPLETE |
| B05 | Semgrep skips 50 source files, 0 alerts | COVERAGE_GAP |
| B06 | PR diff scans all changed files | PR-only coverage, not full |
| B07 | T1 adds ruleset A+B, T0 only A | Newly detected by expanded rules |
| B08 | File rename alters native fingerprint | Root cause reconciliation |
| B09 | T0/T1 same source, query suite changed | Controlled rebaseline |
| B10 | ZAP spider sees only login | AUTH_INCOMPLETE |
| B11 | OpenAPI imported, all requests 401 | Discovered, not exercised |
| B12 | Baseline lacks scan ID/time/owner | Not auditable |
| N01 | Semgrep/CodeQL hit same SQL sink | Canonical dedupe, retain refs |
| N02 | Two unrelated issues share CWE | Do not merge |
| N03 | FakeCache getForObject flagged as HTTP | FP investigation and fixture |
| N04 | Real SSRF code mitigated by firewall | Mitigated, not automatically FP |
| N05 | Disabled feature has unsafe path | Not reachable with evidence/review trigger |
| N06 | Dynamic string never reaches network | Rule negative fixture |
| N07 | Alert disappears because rule disabled | Detector coverage regression |
| N08 | Header issue repeated across 100 URLs | Consider config-root dedupe |
| N09 | Unreviewed nosemgrep suppresses alert | Governance violation |
| N10 | Dismissed FP changes behavior later | Reopen/re-triage |
| N11 | Risk accepted mislabeled as FP | Correct reason and approval |
| N12 | Mass-dismiss noisy rule without tests | Governance failure |
| O01 | Vulnerability in shared library | Library owner and consuming teams |
| O02 | CODEOWNERS differs from service owner | Select primary remediation owner |
| O03 | Gateway security header issue | Platform/gateway owner |
| O04 | Tenant invoice BOLA confirmed | API + product authz owner |
| O05 | Security champion self-accepts Critical | Require authorized risk owner |
| O06 | Service ownership changed | Reassign and audit handoff |
| O07 | Ticket unassigned beyond SLA | Escalate routing |
| O08 | Similar alerts across services | Check shared root cause before merge |
| O09 | Dev team never acknowledged | Ownership SLA breach |
| O10 | Accepted risk waiver expired | Re-review/block by policy |
| O11 | PR merged without security retest | Not FIXED_VERIFIED |
| O12 | New team takes over service | Ownership transition with audit |
| C01 | CI exits 0 when scanner skipped | INCOMPLETE |
| C02 | New confirmed high-risk issue | Selective policy block |
| C03 | Old High outside PR | Legacy process or emergency release hold |
| C04 | Report from previous build | STALE_RESULT |
| C05 | New noisy rule yields 50% FPs | Monitor/tune before block |
| C06 | PR changes rules and expected fixtures | Protected review |
| C07 | ZAP exitStatus 0 but /me 401 | AUTH_INCOMPLETE |
| C08 | DAST active scan hits out-of-scope target | Stop and safety incident |
| C09 | Rule positive fixture missed | RULE_REGRESSION |
| C10 | Ownership KPI improved as denominator shrank | Reconcile denominator |
| C11 | Confirmed Critical during baseline pilot | Emergency handling |
| C12 | Nightly full scan ok, PR scan path empty | PR scope gap |

### 36.1. Test Case Statuses

~~~text
PASS
FAIL_SECURITY_ASSERTION
INCOMPLETE_TOOL
COVERAGE_GAP
FALSE_POSITIVE_VERIFIED
DUPLICATE_CONFIRMED
RISK_ACCEPTED_WITH_EXPIRY
NOT_TESTED
OUT_OF_SCOPE_APPROVED
STALE_EVIDENCE
POLICY_REVIEW_REQUIRED
~~~

A **NOT_TESTED** case cannot pass automatically. A failed scanner job is not by default a vulnerability, yet it can block a release under security policy.

### 36.2. Individual Case Ticket

~~~yaml
# Internal test record, not native scanner result.
caseId: N03
scenario: "FakeCache method wrongly flagged by HTTP sink rule"
expected: "Investigate type, classify FP if no network"
actual: NOT_RUN
status: NOT_TESTED
ruleVersion: RECORD
evidence: "restricted://lab/N03"
owner: appsec
reviewDate: "YYYY-MM-DD"
~~~

## 37. Twenty-Four Practice Exercises with Suggested Solutions

### Exercise 1 — First SAST Run Produces 200 Findings

**Scenario:** Team wants to put all findings onto the risk-accepted list so PRs are never blocked.

**Solution:** A baseline is a snapshot, not blanket acceptance. Triage by risk, verify scan coverage, assign owners/SLAs, and accept only genuine risks with formal approval/expiry.

### Exercise 2 — Baseline Missing SHA

**Scenario:** T0 records a date without a source commit or build digest.

**Solution:** Build a manifest recording SHA, artifact, scanner versions, queries/rulesets, scope, and scan health. Never compare T0/T1 as if they represent identical code without artifact identification.

### Exercise 3 — Findings Rise After Ruleset Upgrade

**Scenario:** T0 had 100 findings, T1 has 160, code unchanged, ruleset added 20 rules.

**Solution:** Classify the 60 as potentially newly detected due to expanded capability, not automatically newly introduced. Rebaseline with versions and triage.

### Exercise 4 — CodeQL PR Hides Legacy Issue

**Scenario:** A PR has zero alerts while the default branch holds an old High alert.

**Solution:** PR annotations depend on diff/scan setup. The legacy issue stays in the backlog with an owner/SLA; a clean PR does not mean a clean repository.

### Exercise 5 — Semgrep Skips Source

**Scenario:** Scanner returns 0 findings because an ignore glob excluded `src/main`.

**Solution:** `COVERAGE_GAP/INCOMPLETE`; fix the paths and re-run. Zero alerts is not PASS.

### Exercise 6 — ZAP Stuck on Login

**Scenario:** Job completed with 0 Medium/High alerts, yet `/me` returned 401.

**Solution:** `AUTH_INCOMPLETE`; inspect Context/User/auth verification and protected API execution—never use as a DAST security baseline.

### Exercise 7 — Semgrep and CodeQL Flag Same Bug

**Scenario:** Two alerts point to the same source→SQL sink.

**Solution:** Verify shared root cause, open one canonical ticket holding both native refs, and avoid counting two fixes when only one remediation exists.

### Exercise 8 — Two Alerts Share CWE Across Different Services

**Scenario:** Two SQL injections in separate services.

**Solution:** Do not auto-dedupe by CWE. Keep separate owners/paths/impacts if independent fixes are required.

### Exercise 9 — Firewall Mitigates SSRF Risk

**Scenario:** Real source→sink exists, though egress rules currently block outbound calls.

**Solution:** Do not default to FP; record the compensating control, residual risk, monitoring, and re-review trigger if network config changes.

### Exercise 10 — FakeCache Flagged as HTTP Client

**Scenario:** A custom Semgrep rule matches a non-networking method named `getForObject`.

**Solution:** Verify receiver type, record FP with evidence, add a negative fixture, refine the rule, and retain positive controls.

### Exercise 11 — Suppression Without Fixing Code

**Scenario:** Developer adds `nosemgrep` to an SQLi candidate.

**Solution:** Require rationale/approval/expiry and evaluate a code fix. Suppression is never `FIXED_VERIFIED`.

### Exercise 12 — Ticket Unowned for Two Weeks

**Scenario:** Finding sits in the shared AppSec queue with nobody taking it.

**Solution:** Routing SLA breach; assign owner via service catalog and escalate to manager rather than leaving remediation responsibility in the AppSec queue indefinitely.

### Exercise 13 — Shared Library Patched, Consumers Still Outdated

**Scenario:** Maintainer merges fix, yet three services still deploy the old library version.

**Solution:** Track affected versions/consumers, assign actions to each service owner, and verify new deployed artifacts before closing.

### Exercise 14 — Security Champion Self-Accepts Critical

**Scenario:** Champion approves skipping a confirmed Critical due to a deadline.

**Solution:** Insufficient authority unless explicitly granted by policy. Escalate to the risk acceptance owner, with AppSec assessing impact and time-bound mitigations.

### Exercise 15 — Closed Alerts Counted as Fixed

**Scenario:** Dashboard reports 80 closed alerts = 80 fixed vulnerabilities.

**Solution:** Separate fixed, dismissed FP, duplicates, and accepted risks. Only mark `fixed_verified` after code/runtime retesting.

### Exercise 16 — New Rule Generates Heavy False Positives

**Scenario:** A rule group emits 50% FPs across a representative corpus.

**Solution:** Keep monitor-only, add fixtures, and refine source/sink patterns; do not immediately block PRs or disable all of Semgrep.

### Exercise 17 — Findings Drop After Disabling a Language

**Scenario:** Reports drop 200→50 after removing TS from scanning.

**Solution:** This is a detector coverage regression. Restore required languages and record scope drift—never claim security improved.

### Exercise 18 — Legacy High Blocks Every PR

**Scenario:** A pre-baseline bug in an untouched module blocks unrelated PRs.

**Solution:** Apply a new-issue gate on PRs plus a separate legacy remediation SLA. If risk is urgent, enforce an explicit global release hold with rationale.

### Exercise 19 — SLAs Look Better by Pushing Deadlines

**Scenario:** Owners repeatedly extend due dates.

**Solution:** Keep an immutable detection/confirmation clock, tracking both original and revised deadlines plus approvals. Never reset SLAs arbitrarily.

### Exercise 20 — 100% Owner Coverage Using Stale Emails

**Scenario:** Service switched teams; owner field is non-null yet nobody responds.

**Solution:** Verify acknowledgments, on-call rotations, and the service catalog; metrics should count only active/confirmed owners per policy.

### Exercise 21 — Kotlin Not Extracted by CodeQL

**Scenario:** Project contains Kotlin, yet the database includes only Java.

**Solution:** Fix build/extraction for the language version, verify analyzed files, and re-run; T1 baseline must record the language expansion.

### Exercise 22 — Accepted Risk Expired

**Scenario:** Waiver expired, yet a new release tries to rely on it.

**Solution:** Re-review exposure and controls, obtain fresh approval or remediate; never auto-extend.

### Exercise 23 — OpenAPI Fully Imported While Auth Fails

**Scenario:** ZAP knows 100% of API routes, yet every request returns 401.

**Solution:** Discovery may be 100%, while authenticated execution is 0. Fix auth/role fixtures and never declare DAST complete.

### Exercise 24 — Adding TypeScript After a Java-Only T0

**Scenario:** T1 surfaces 30 new TS alerts while the backend is unchanged.

**Solution:** Classify as newly detected after expanded scope. Preserve T0, capture a T1 scope version, triage TS cases, and do not blame them on backend regressions.

## 38. Thirty Self-Assessment Questions and Answers

**Q1.** What components make up a DevSecOps baseline?

**A:** Asset/coverage inventory, scan+ruleset configuration, results, triage decisions, owners, versions, and evidence.

**Q2.** Does a baseline mean ignored findings?

**A:** No. It is an accountable snapshot; legacy issues still need triage, remediation, or authorized risk acceptance.

**Q3.** Why are SHAs and artifact digests required?

**A:** To tie evidence to exact code/builds and prevent applying stale reports to new releases.

**Q4.** Does a new alert always mean a new code vulnerability?

**A:** Not always; it may stem from ruleset, language coverage, engine, scanner config, or fingerprint drift.

**Q5.** Does a clean CodeQL PR mean the default-branch backlog is clean?

**A:** No. PR annotations/checks follow diff and scan-setup semantics.

**Q6.** Where does the denominator for file coverage come from?

**A:** An independent source/build inventory, never solely from files with findings.

**Q7.** What do 0 findings mean when the scanner parser fails?

**A:** INCOMPLETE/COVERAGE_GAP, not zero vulnerabilities.

**Q8.** What evidence level is ZAP importing OpenAPI?

**A:** Discovered/imported operations—not automatically authenticated execution or validated security.

**Q9.** Why do we need a role/tenant matrix when ZAP scans as admin?

**A:** An admin crawl does not prove a viewer or editor cannot perform unauthorized object or function access.

**Q10.** Can the same finding be reported by both Semgrep and CodeQL?

**A:** Yes; keep both native refs and consider one canonical case if root cause and fix match.

**Q11.** Why not dedupe by CWE alone?

**A:** CWE is a weakness category; two distinct root causes sharing a CWE may need separate fixes.

**Q12.** What is the difference between TP and FP?

**A:** TP means the detector flagged a real issue; FP means the detector's hypothesis is false within verified scope.

**Q13.** Is a WAF-mitigated issue automatically an FP?

**A:** Not automatically. Dataflow may be real with lowered exploitability; residual risk review is still required.

**Q14.** How do false negatives enter recall calculations?

**A:** TP/(TP+FN) on labeled fixtures/corpora; never infer production recall from raw alerts.

**Q15.** Is a dismissed alert fixed?

**A:** No. Dismissing closes an alert with a reason; `fixed_verified` requires code repair and retesting.

**Q16.** Which suppression carries the highest risk?

**A:** Global rule/category disables or broad path exclusions that hide future findings.

**Q17.** What elements must a risk acceptance contain?

**A:** Clear finding/risk, rationale, compensating controls, authorized approver, expiry, and review triggers.

**Q18.** Who is the primary remediation owner?

**A:** The team empowered to modify the asset's code/config per the service catalog; AppSec supports triage.

**Q19.** Can a security champion unilaterally accept any risk?

**A:** No. Risk acceptance authority is defined by governance.

**Q20.** If a service has CODEOWNERS, are they always the DAST owner?

**A:** Not necessarily; runtime issues may reside in gateways, IAM, CDNs, or shared libraries.

**Q21.** How do triage SLAs and remediation SLAs differ?

**A:** Triage covers classification/owner assignment; remediation covers fixing/mitigating and verifying completion.

**Q22.** Does moving a due date reset finding age?

**A:** Not automatically. Retain detection/confirmation timestamps and approval audits.

**Q23.** Why start in monitor/comment mode?

**A:** To measure FPs/coverage, tune rules, and build developer trust before selective blocking.

**Q24.** What should a new-issue blocking policy target?

**A:** High-confidence/high-risk issues with clear fixes, approved by risk/AppSec, backed by an exception process.

**Q25.** Is CI exit 0 enough for PASS?

**A:** No. Scanner health, file/operation coverage, exact SHA, and security oracles are also required.

**Q26.** Does ZAP `exitStatus` verify auth/role coverage?

**A:** Not by itself. It governs exit codes by plan/alert thresholds; add external identity/coverage gates.

**Q27.** Why not turn off a rule after one FP?

**A:** It may suppress real TPs. Add fixtures, refine source/sink modeling, or apply reviewed scoped exceptions.

**Q28.** When should you rebaseline?

**A:** When asset inventory, rulesets/engines, languages, scan modes, APIs/roles, or fingerprint rules shift materially.

**Q29.** Why keep T0 after creating T1?

**A:** To trace trends, preserve ownership/triage decisions, and explain old-vs-new scope differences in audits.

**Q30.** How should adoption success be measured?

**A:** Evidenced coverage, precise findings, fast triage/fixes, clear ownership/SLAs, low noise, managed exceptions, stable CI, and fewer new blockable issues reaching merge.

## 39. Operational Checklist for Baselines, Noise Handling, and Ownership

Use this checklist in workshops, onboarding, and security reviews. Check a box only when backed by evidence; "not applicable" requires owner approval rather than defaulting to PASS.

### A. Assets and Scope

- [ ] Catalog of repositories/modules/services/endpoints to scan exists.
- [ ] Production, archived, vendor, generated, and test code classified.
- [ ] Owner assigned for every service and critical module.
- [ ] Asset criticality/data sensitivity confirmed by business owner.
- [ ] Source languages and framework versions inventoried.
- [ ] Required scanner controls mapped by asset type.
- [ ] DAST uses only approved targets/identities.
- [ ] API route–method inventory exists independently of crawlers.
- [ ] Role–tenant–object–state matrix exists for business-sensitive flows.
- [ ] Out-of-scope and destructive exclusions have approvals and compensating controls.
- [ ] No repos or untested endpoints dropped just to boost coverage.
- [ ] Submodules, IaC, CI scripts, and shared libs have assigned owners.
- [ ] Inventory has version numbers, changelogs, and a review schedule.

### B. T0 Baseline and Scan Health

- [ ] T0 records source SHA/branch and tree/digest.
- [ ] Target build/container digest synced with code.
- [ ] Semgrep version/edition/rulepack hash recorded.
- [ ] CodeQL setup/build mode/query suite/language databases recorded.
- [ ] ZAP version/add-ons/Automation plan hash recorded.
- [ ] Independent source file/LOC manifest captured.
- [ ] Scanner parse/extraction logs checked, including skipped/unsupported counts.
- [ ] Positive controls pass for required SAST rules.
- [ ] DAST auth `/me` smoke check passes for exact role/tenant.
- [ ] DAST crawl/import, authenticated execution, and validated scenarios tracked separately.
- [ ] ZAP free of login-only loops or mass 401/415 responses.
- [ ] Run errors/timeouts/report failures are never silent.
- [ ] Reports store scan ID, timestamp, tool config, and retained evidence.
- [ ] Report access restricts PII/credentials/secrets.
- [ ] Baseline assigned explicit VALID/PARTIAL/INCOMPLETE status.
- [ ] T0 reports and triage decisions stored immutably/auditably.
- [ ] 0 findings never treated as proof that scanners covered all assets.
- [ ] Asset/coverage gap ledger maintained with owners/due dates.

### C. Finding Normalization and Deduplication

- [ ] Every finding holds tool native refs and a canonical tracking ID.
- [ ] Rule ID/CWE, source/sink, or HTTP method/route recorded.
- [ ] Source locations/fingerprints versioned.
- [ ] Deduplication groups by root cause, not merely CWE/severity/line.
- [ ] Cross-tool duplicates preserve provenance.
- [ ] Shared-library issues list affected consumers.
- [ ] Findings never auto-closed simply because an incomplete run omitted them.
- [ ] Mapping exists when renames/refactors cause fingerprint drift.
- [ ] New, resurfaced, and existing findings distinguished.
- [ ] Newly detected via rules/scope separated from newly introduced in code.
- [ ] Multi-impact cases not merged in ways that hide security status.
- [ ] Reviewers verify ambiguous semantic matches.
- [ ] Raw alerts and canonical cases reported separately.

### D. Triage and Noise Handling

- [ ] Clear definitions exist for TP, FP, duplicate, needs investigation, and accepted risk.
- [ ] FP evidence suffices for reviewers to re-verify detector assumptions.
- [ ] Common FPs backed by negative fixtures/regression tests.
- [ ] High-confidence positive fixtures retained after rule tuning.
- [ ] Mitigated-externally not abused as false positive.
- [ ] Not-reachable backed by deployment/feature evidence and review triggers.
- [ ] Incomplete scans never labeled not-applicable.
- [ ] Out-of-scope findings have policy owners/approvals.
- [ ] Suppressions include rationale, owner, narrow scope, and expiry.
- [ ] GitHub dismissed alerts separated into fixed vs risk-accepted.
- [ ] Semgrep ignored triage reasons never treated as code fixes.
- [ ] No mass-dismissing solely due to high alert volume.
- [ ] `NEEDS_INVESTIGATION` has an SLA and reviewer.
- [ ] Genuine high risks escalated before the pilot ends.
- [ ] Ground-truth false negatives logged as detector gaps.
- [ ] Precision on labeled fixtures never extrapolated as production recall.

### E. Ownership, SLAs, and Exceptions

- [ ] Service catalog maps repos/modules/API operations to owners.
- [ ] CODEOWNERS treated as a signal, not the sole source.
- [ ] Every canonical open case has a primary remediation owner.
- [ ] Distinct AppSec triage reviewer and risk owner where needed.
- [ ] Clear security champion and escalation contact.
- [ ] Shared library issues routed to maintainer and consumers.
- [ ] Gateway/IAM/config issues routed to matching platform owners.
- [ ] Owners actively acknowledge tickets rather than leaving populated fields idle.
- [ ] Unassigned queue governed by a routing SLA.
- [ ] Triage and remediation SLAs separated.
- [ ] SLA detection/confirmation clocks never arbitrarily reset.
- [ ] Critical reachable issues follow emergency response processes.
- [ ] Waivers require owner, rationale, compensating controls, and expiry.
- [ ] Accepted risks never counted as fixed.
- [ ] Expired waivers trigger alerts and pre-release reviews.
- [ ] Departing or transferring owners leave handoff audit trails.
- [ ] Aged backlog/overdue items reviewed on schedule.
- [ ] Fix plans linked to sprints/PRs and deploy verification.
- [ ] Tickets include acceptance tests and restricted evidence refs.

### F. CI/CD and Adoption

- [ ] Observe/comment/block phases have clear promotion criteria.
- [ ] PR policies distinguish new vs legacy findings.
- [ ] Scanner errors/skips never hidden by `continue-on-error`.
- [ ] Required scanner configs protected by reviewer approvals.
- [ ] Source SHA, rulesets, and scan scope match baseline comparisons.
- [ ] Rule/test fixtures run after ruleset updates.
- [ ] PR annotations provide actionable remediation guidance.
- [ ] Developers have clear paths to dispute FPs and request risk acceptance.
- [ ] High-confidence gates piloted on representative repos.
- [ ] Rolling back a noisy rule requires approval without disabling all scanning.
- [ ] ZAP active scans run only within approved scope/rate/mode.
- [ ] ZAP `exitStatus` supplemented with external auth/coverage gates.
- [ ] Scan artifacts enforce ACLs, redaction, and retention.
- [ ] Fork/untrusted PR jobs never receive privileged secrets.
- [ ] Nightly full scans never confused with PR diff scans.
- [ ] Release sign-off reviews high-risk gaps and expired waivers.
- [ ] 30/60/90-day roadmap includes owners/exit criteria.
- [ ] New service onboarding includes packet and identity/route inventory.
- [ ] Dashboards display raw alerts, canonical cases, coverage, and owners.
- [ ] T0/T1 variance reports explain rule/engine/scope drift.
- [ ] Rebaselining preserves history of accepted risks and legacy tickets.
- [ ] Retrospectives assess developer friction and triage capacity.
- [ ] Raw alert reduction never used as the sole KPI.

### G. Evidence to Close an Issue

- [ ] Code/config remediation merged to the target branch.
- [ ] Deployed artifact contains the fix, not just a closed PR.
- [ ] Scanner retest run on exact SHA and matching rule/engine.
- [ ] Regression tests validate the expected security property.
- [ ] Authorization fixes verified across roles/tenants/owners and side effects.
- [ ] False-positive dismissals backed by reviewer evidence.
- [ ] Duplicates linked to canonical root-cause tickets.
- [ ] Risk acceptances include expiry rather than Fixed status.
- [ ] Findings reopen if behavior resurfaces.
- [ ] Affected shared-library consumer versions updated.
- [ ] Reviewer sign-off and closure timestamps carry audit trails.

## 40. 100-Point Lesson Evaluation Rubric

This is a **suggested practice rubric**; organizations adapt it to reality, not a mandatory tool standard.

| Component | Points | Required Elements |
|---|---:|---|
| Asset inventory & baseline design | 20 | SHA/build/tool config, scope, evidence |
| Triage/noise accuracy | 20 | Accurate TP/FP/duplicate/accepted/incomplete |
| Ownership/RACI/SLA | 20 | Primary owner, approver, escalation, expiry |
| CI staged rollout & gates | 20 | Observe→block, fail-closed, PR vs legacy |
| Metrics/rebaseline/reporting | 10 | Numerators/denominators, drift reconciliation |
| Safety and handoff | 10 | Authorized scope, no secrets, templates |
| **Total** | **100** | **Lab-backed evidence, no fabricated scan results** |

### 40.1. Detailed Criteria

**Baseline (20):** 5 pts asset catalog/owner, 5 pts scan/tool health, 5 pts versioned T0 manifest, 5 pts expected gaps/exclusions.

**Triage (20):** 5 pts TP/FP distinction, 5 pts duplicate provenance, 5 pts proper accepted risk/suppression, 5 pts one rule regression fixture.

**Ownership (20):** 5 pts service/module mapping, 5 pts RACI, 5 pts SLA/escalation, 5 pts exception expiry/handoff.

**CI (20):** 5 pts observe/comment/block roadmap, 5 pts new/old separation, 5 pts failure=INCOMPLETE, 5 pts coverage/auth safety gates.

**Metrics (10):** 5 pts denominator tracking, 5 pts T0→T1 change record.

**Safety (10):** 5 pts scope/dummy data/secret handling, 5 pts evidence/limitations reporting.

### 40.2. Suggested Completion Tiers

| Tier | Score | Assessment |
|---|---:|---|
| Needs work | Below 60 | Missing baseline/evidence or owners |
| Pass | 60–74 | Has T0 and basic triage process |
| Good | 75–89 | Integrates SLAs/CI gates and feedback loops |
| Excellent | 90–100 | Solid risk governance + coverage + rebaselining |

### 40.3. Automatic Failures Regardless of Score

- Fabricating scanner results or marking Fixed without verification.
- Scanning targets/IdPs/networks without asset-owner permission.
- Exposing production secrets/PII in public reports.
- Marking legacy findings accepted by default without a risk owner.
- Disabling required security controls without approval to make alert counts look better.
- Passing incomplete scans or login-only DAST runs as a release PASS.
- Failing to assign owners to critical findings after escalation.

**Rubrics measure operational discipline, not an AppSec/risk owner's expert judgment** on an actual vulnerability.

## 41. Handoff Report Template: Baselines, Noise, Ownership, and 90-Day Plan

The template below is for a hypothetical service. It **is not output from Semgrep, CodeQL, or ZAP**; real values must be populated only after authorized checks run. **NOT_EXECUTED** and **UNKNOWN** values are intentional to avoid fabricating a scanner PASS.

~~~yaml
# Internal DEVSECOPS adoption assessment template.
assessment:
  id: "DEVSECOPS-ADOPTION-BILLING-DEMO"
  date: "2026-12-07"
  chapter: "Adoption Roadmap"
  lesson: "Establishing Baselines, Handling Noise, and Assigning Ownership"
  serviceName: "DEVSECOPS_SAST_DAST"
  objective: "SAST/DAST signal, triage and ownership before CI block"
  preparedBy: "security-program-team"
  status: "INCOMPLETE_UNTIL_REAL_SCANS"

scope:
  repository: "demo-org/billing-api"
  sourceSha: "RECORD_ACTUAL_SHA"
  sourceTreeDigest: "RECORD_ACTUAL_TREE"
  buildDigest: "RECORD_ACTUAL_BUILD"
  stagingTarget: "https://billing-staging.example.test"
  authorizedScanScopeRef: "restricted://authorization/demo"
  inventoryVersion: "assets-v3"
  apiInventoryVersion: "api-v2"
  authzMatrixVersion: "roles-v3"
  testData: "SYNTHETIC_TENANT_A_B"

ownership:
  businessOwner: "billing-product"
  engineeringOwner: "billing-team"
  primaryTriageOwner: "appsec"
  platformScannerOwner: "platform"
  securityChampion: "billing-champion"
  riskAcceptanceOwner: "authorized-risk-owner"
  escalationGroup: "billing-oncall"
  acknowledged: false

baseline:
  id: "T0-BILLING-DEMO"
  snapshotStatus: "NOT_EXECUTED"
  scanConfigHash: "RECORD"
  rulePolicyVersion: "security-policy-v2"
  sourceEligibleFileCount: "RECORD"
  sourceFullyAnalyzedCount: "RECORD"
  requiredLanguageGroups: [java, yaml]
  scannerHealth: "NOT_VERIFIED"
  evidenceRef: "restricted://baseline/T0"

scanners:
  semgrep:
    version: "RECORD"
    edition: "RECORD"
    rulesetHash: "RECORD"
    scanStatus: "NOT_EXECUTED"
    reportRef: "restricted://sast/semgrep"
  codeql:
    version: "RECORD"
    buildMode: "RECORD"
    querySuite: "RECORD"
    requiredDatabaseLanguages: [java]
    extractionStatus: "NOT_EXECUTED"
    reportRef: "restricted://sast/codeql"
  zap:
    version: "RECORD"
    automationPlanHash: "RECORD"
    scanMode: "PASSIVE_FIRST"
    authSmokeStatus: "NOT_EXECUTED"
    testUser: "viewer-A"
    operationsInScope: "RECORD"
    authenticatedExercised: "RECORD"
    authzScenariosValidated: "RECORD"
    activeScanApproval: false
    reportRef: "restricted://dast/zap"

findings:
  rawScannerAlerts: "RECORD"
  reviewedDuplicates: "RECORD"
  canonicalCases: "RECORD"
  confirmedTruePositive: "RECORD"
  falsePositiveVerified: "RECORD"
  acceptedRiskWithExpiry: "RECORD"
  needsInvestigation: "RECORD"
  fixedVerified: "RECORD"
  reopened: "RECORD"
  unassigned: "RECORD"
  overdueConfirmedHighCritical: "RECORD"

qualityGates:
  currentStage: "OBSERVE"
  policyVersion: "policy-v2"
  newHighConfidenceBlockingEnabled: false
  scannerHealthGate: "NOT_EXECUTED"
  coverageGate: "NOT_EXECUTED"
  authzGate: "NOT_EXECUTED"
  exceptionGate: "NOT_EXECUTED"
  releaseVerdict: "INCOMPLETE"

roadmap:
  day30:
    - "Approve asset scope and ownership RACI"
    - "Capture valid T0 and triage initial priority"
    - "Identify top noisy rules and coverage gaps"
  day60:
    - "Pilot PR comments and selected blocking rules"
    - "Reduce false positives with regression fixtures"
    - "Assign backlog and fix confirmed High"
  day90:
    - "Expand to additional services"
    - "Track SLA/exception expiry and rebaseline"
    - "Audit gates, scanner health and risk trend"

exceptions:
  policy: "Approval, rationale, scope, expiry, re-review required"
  activeExceptions: "RECORD_LIST"
  expiredExceptions: "RECORD_LIST"

handoff:
  nextOwner: "service-owner"
  appSecReviewer: "RECORD"
  requiredEvidence:
    - "Source and route inventory"
    - "Scanner versions, report and diagnostics"
    - "Canonical triage ledger and FP fixtures"
    - "Owner/SLA and risk exception register"
    - "CI gate test results and rebaseline log"
  reviewDate: "YYYY-MM-DD"
  conclusion: "Do not claim security pass without valid scope and scan evidence"
~~~

### 41.1. Sample Finding Risk Decision

~~~yaml
riskDecision:
  canonicalCaseId: "SEC-2026-0017"
  affectedAsset: "billing-api"
  nativeToolReferences: ["SEMGREP-DEMO-41", "CODEQL-DEMO-5"]
  description: "Untrusted input reaches raw SQL construction"
  technicalSeverity: HIGH
  businessImpact: "Sensitive tenant data"
  classification: TRUE_POSITIVE_CONFIRMED
  evidence: "restricted://triage/SEC-2026-0017"
  remediationOwner: "billing-team"
  appSecReviewer: "appsec"
  riskAcceptanceOwner: "authorized-risk-owner"
  action: "FIX"
  mitigatingControls: []
  acceptanceExpires: null
  fixCommitSha: "NOT_YET_AVAILABLE"
  verification: "NOT_EXECUTED"
  dueDate: "YYYY-MM-DD"
~~~

### 41.2. Weekly Dashboard Template

~~~text
Week ending: YYYY-MM-DD
Asset scope revision: assets-v3
Scanner policy revision: policy-v2
Full-scan coverage: X/Y repos and X/Y files
DAST authorized execution: X/Y route-method operations
Authz validations: X/Y required scenarios
Scanner incomplete runs: N
New confirmed critical/high: N
Existing confirmed unresolved: N
Unassigned canonical cases: N
Triage SLA met: X/Y
Remediation SLA met: X/Y
False-positive confirmations: N (with fixtures)
Risk accepted active / expired: N / N
Ruleset/denominator changes: describe
Top 3 owner actions: list
Security decision: PASS / FAIL / REVIEW / INCOMPLETE / COVERAGE_GAP
~~~

### 41.3. Handoff Checklist for Prime/Team Leader

This lesson provides **knowledge content only**. In real-world execution, the acceptance report must:

1. Specify all **assets and scan permissions**.
2. Export baselines with complete **SHA/target/ruleset/versions**.
3. Record scanner health, source/API coverage, and known gaps.
4. Reconcile raw findings → canonical cases.
5. Clearly state TP/FP/duplicate/mitigated/accepted/unknown.
6. Assign **primary engineering owner**, AppSec reviewer, and risk acceptor.
7. Apply **SLAs and expiry** to accepted risks.
8. Run **rule fixtures** and remediation regression tests.
9. Verify PR gates, scanner failures, and stale reports.
10. Maintain a **T0→T1** rebaseline/denominator change log.
11. Transition to **blocking policy** only with reviewer/risk-owner approval.
12. Never promote "0 alerts = safe" or "baseline = all old issues ignored."

## 42. Official References and Further Reading

These links serve to verify **concepts, features, and API/CLI details per real-world version**. This lesson does not quote them verbatim or assume any organization has adopted the illustrative thresholds.

### Management Lifecycle and Risk

- [OWASP — Vulnerability Management Guide](https://owasp.org/projects/vulnerability-management-guide) — preparation, identification, reporting, remediation, and repeatable vulnerability management lifecycles.
- [OWASP — Risk Rating Methodology](https://owasp.org/www-community/OWASP_Risk_Rating_Methodology) — impact, likelihood, and risk-rating inputs.
- [OWASP — Application Security Verification Standard](https://owasp.org/www-project-application-security-verification-standard/) — security verification requirements as a basis for test oracles.
- [OWASP — Web Security Testing Guide](https://owasp.org/www-project-web-security-testing-guide/) — test scope, authn/authz, and evidence.
- [OWASP — API Security Top 10 2023](https://owasp.org/API-Security/editions/2023/en/0x00-header/) — BOLA/BFLA and API-specific risks.

### Semgrep: Scanning, Rule Testing, Noise Tuning

- [Semgrep Documentation](https://semgrep.dev/docs/) — CLI, rule workflows, deployment, and product scope.
- [Semgrep — Testing rules](https://semgrep.dev/docs/writing-rules/testing-rules/) — positive/negative fixtures for custom detection.
- [Semgrep — Taint analysis](https://semgrep.dev/docs/writing-rules/data-flow/taint-mode/) — sources, propagators, sinks, sanitizers, and modeling.
- [Semgrep — CI scanning](https://semgrep.dev/docs/deployment/core-deployment) — CI setup by edition and workflow.
- [Semgrep — Preventing Vulnerable Code From Merging Without Blocking Developers](https://semgrep.dev/blog/2026/preventing-vulnerable-code-from-merging-without-blocking-developers/) — noise-aware observe/comment/selective-block roadmap.
- [Semgrep — Product Updates](https://semgrep.dev/products/product-updates/) — version-specific references for triage workflows and features.

### CodeQL/GitHub: Alerts and Resolution States

- [GitHub — Code scanning alerts](https://docs.github.com/en/code-security/concepts/code-scanning/code-scanning-alerts) — alert details, severity, and PR scope.
- [GitHub — Resolving code scanning alerts](https://docs.github.com/en/code-security/how-tos/manage-security-alerts/manage-code-scanning-alerts/resolve-alerts) — fixed vs dismissed, reasons, and reopening.
- [GitHub — Triaging code scanning alerts in pull requests](https://docs.github.com/en/code-security/how-tos/manage-security-alerts/manage-code-scanning-alerts/triage-alerts-in-pull-requests) — PR checks and triage.
- [GitHub — Code scanning setup types](https://docs.github.com/en/code-security/concepts/code-scanning/setup-types) — default vs advanced setup.
- [GitHub — Configuring code scanning](https://docs.github.com/en/code-security/how-tos/find-and-fix-code-vulnerabilities/configure-code-scanning/configure-code-scanning) — setup and language selection.
- [CodeQL Documentation](https://codeql.github.com/docs/) — database extraction, queries, custom test models.
- [GitHub — About code owners](https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/customizing-your-repository/about-code-owners) — CODEOWNERS review mapping, distinct from service/risk ownership.

### ZAP: Scan Modes and Automation Gates

- [ZAP — Automation Framework](https://www.zaproxy.org/docs/automate/automation-framework/) — plan jobs, error/warning exit behavior.
- [ZAP — exitStatus Job](https://www.zaproxy.org/docs/desktop/addons/automation-framework/job-exitstatus/) — configuring exits by alert risk levels.
- [ZAP — Authentication](https://www.zaproxy.org/docs/authentication/) — configuring authenticated scans.
- [ZAP — Automation Framework Authentication](https://www.zaproxy.org/docs/desktop/addons/automation-framework/authentication/) — Context/User/verification.
- [ZAP — Authentication Statistics](https://www.zaproxy.org/docs/desktop/addons/authentication-statistics/) — logged-in/out indicators.
- [ZAP — OpenAPI Support](https://www.zaproxy.org/docs/desktop/addons/openapi-support/) — API discovery and import.
- [ZAP — API Scan](https://www.zaproxy.org/docs/docker/api-scan/) — API-oriented workflow within permitted scope.
- [ZAP — Baseline Scan](https://www.zaproxy.org/docs/docker/baseline-scan/) — baseline/passive workflow, distinct from an entire program's risk baseline.

### Suggested Reading by Role

- **Developer:** Semgrep rule tests, CodeQL PR alerts, FP examples, and remediation examples.
- **AppSec:** OWASP VMG/risk methods, tool-specific triage/dismissals, source/sink evidence, detector regressions.
- **DevOps/Platform:** Scanner health, CI permissions, build extraction, ZAP AF/auth coverage, fail-closed gates.
- **Service/API owner:** Inventory, BOLA role matrix, ticket remediation, release impact.
- **Risk owner:** Confirmed risks, compensating controls, time-bound acceptance, SLAs/escalation, and exception re-reviews.

**Conclusion:** Dropping Semgrep, CodeQL, and ZAP into CI/CD is only step one. An effective **DEVSECOPS_SAST_DAST** program requires **reproducible baselines, independent coverage denominators, evidence-based noise classification, clear finding lifecycles, accountable owners, time-bound SLAs/waivers, and phased gates**. Rising or falling scanner signals mean something only when you know **what the scan checked, with which versions, on which commit/build, who verified it, and who will fix it**. Treat baselines as a **starting point for systematic risk reduction**, never as an ignore list for existing flaws.
