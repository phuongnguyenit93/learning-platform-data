# Re-Evaluating Baselines After Major Changes or Scanner Upgrades

## Lesson Objectives

A DevSecOps team has integrated SAST and DAST into CI/CD, built alert dashboards, and enforced blocking only on **new** issues. After upgrading Semgrep, CodeQL, or OWASP ZAP, alert counts might double without a single new application commit. Conversely, counts might plummet when rules get disabled, CodeQL databases miss modules, ZAP sessions expire, or source directories get excluded from scope. Looking only at a "total alerts" chart can lead teams to blame developers unfairly or claim quality improved when they actually **lost detection capability**.

This is the **baseline re-evaluation** problem: determining what is being compared, which conditions changed, whether coverage remains sufficient, which findings were genuinely **introduced in code**, which were merely **newly detected by scanners**, and when a new baseline can be approved.

This lesson belongs to the **Operational Optimization** chapter of module **DEVSECOPS_SAST_DAST**. The module targets distinguishing **SAST from DAST**, reading and verifying vulnerabilities in source and running apps, and integrating **Semgrep, CodeQL, and OWASP ZAP** into CI/CD. Here the focus is **stability, comparability, triage evidence, and change governance** in continuous security operations.

After this lesson, you will be able to:

- Distinguish **finding baseline**, **comparison reference**, **new-code baseline**, **coverage baseline**, and **risk backlog**.
- Recognize triggers mandating **re-baseline review**: scanner/engine upgrades, rule packs, query libraries, frameworks, languages, architecture, auth, APIs, and scope changes.
- Create **run manifests** binding source revisions, scanner versions, rulesets, scope, users, fixtures, coverage, status, and provenance.
- Design **old-vs-new comparisons on fixed code** alongside **same scanner on old-vs-new code**, avoiding conflating tool shifts with product changes.
- Classify **newly introduced**, **newly detected**, **persistent**, **resolved by fix**, **disappeared by detection change**, and **inconclusive**.
- Handle **fingerprints, rule IDs, file renames, source–sink paths, duplicates, and result formats** when matching findings.
- Measure **coverage, precision, recall on labeled samples, scan time, reviewer load, and regression risk**.
- Separate **false positive**, **accepted risk**, **suppressed finding**, and **unverified disappearance** while protecting decision history.
- Apply **shadow → warn → enforce** to upgrade scanners safely without paralyzing delivery.
- Design CI/CD gates that **fail safely on incomplete scans, timeouts, broken auth, or mismatched evidence**.

## 1. "Baseline" Has at Least Five Meanings — Always Specify Which One

The word **baseline** gets overloaded across different concepts, causing frequent misdecisions.

| Type | Question Answered | Example | What It Does Not Mean |
| --- | --- | --- | --- |
| **Finding baseline** | Which findings were recorded at the reference point? | Triaged issue list from prior scan | "All of these are safe/ignorable" |
| **Comparison reference** | Which commit/run/branch is the new run diffed against? | Commit C0, report R0 on `main` | Any arbitrary recent scan date |
| **New-code baseline** | What counts as new code per product/policy? | SonarQube reference branch, previous version | Identical to risk backlog |
| **Coverage baseline** | Which modules/roles/endpoints/rules must be checked? | Java + JS; USER-A + USER-B; 20 API operations | Raw alert count |
| **Risk/exception baseline** | Which open risks have owners, verdicts, and expiries? | Finding F12 accepted until approved expiry | Permanent automatic suppression |

There is also **performance baseline**: scan runtime, CPU/RAM, DAST request count, reviewer triage time. That operational metric **must never substitute for a security baseline**.

### Same Word "Baseline", Different Actions

- "Run Semgrep diff against **main**" refers to a **comparison reference**.
- "Unblock 50 reviewed historical findings" refers to a **finding/risk baseline**.
- "SonarQube New Code by reference branch" refers to SonarQube's **new-code baseline**.
- "ZAP must log in two users and hit all 12 operations" refers to a **coverage baseline**.

**Working rule:** every report must state baseline type, **version/ID**, and active policy. Saying "updated the baseline" without specifying which type creates an unauditable change.

## 2. Why Do Major Changes Cause Results to "Drift"?

An observed finding count depends on many variables:

\[
\text{Observed findings} =
f(\text{source},\ \text{scanner},\ \text{rules},\
\text{configuration},\ \text{coverage},\
\text{runtime state},\ \text{normalization})
\]

This expression illustrates conceptual relationships, **not a standard probability or mathematical formula**.

### Common Factors Shifting Results

| Variable | Example Change | Possible Effect |
| --- | --- | --- |
| **Source revision** | Controller refactor, SQL query edit | Real new finding or fixed bug |
| **Scanner engine** | Semgrep/CodeQL/ZAP upgrade | Different parsers, dataflow, locations |
| **Rules/query suite** | Added rules, altered severity/source/sink | New detections on unchanged code |
| **Framework/dependency** | Spring Security/ORM/API bump | Different models or runtime behavior |
| **Build/extraction** | CodeQL switches build mode, misses module | Missing / false-negative coverage |
| **Scope/exclusions** | Excluding `src/legacy` from scans | Fake alert drop |
| **Authentication/roles** | ZAP token for USER-A expires | Private APIs go untested |
| **API/fixture state** | Nonexistent ID, re-seeded staging | 404/409 responses, broken baselines |
| **Report format/fingerprints** | SARIF schema/normalizer shift | Duplicates or fake "new alerts" |
| **Gate/baseline policy** | Severity threshold / new-code change | CI pass/fail flips with unchanged findings |

A **0-findings** report after a scanner upgrade is trustworthy only when **mandatory analysis actually completed**. If the scanner errored or scope narrowed, the honest state is **UNKNOWN / INCOMPLETE**, never **zero**.

## 3. Events That Should Trigger Baseline Re-Evaluation

Not every commit requires re-evaluating the entire baseline, yet **change triggers** and owners must be explicit.

| Change | Recommended Review Depth | What Must Be Reviewed |
| --- | --- | --- |
| Major/minor scanner engine upgrade | Full | Parsers, detection semantics, outputs, perf, duplicates |
| Ruleset/query pack/Quality Profile edit | Full if security-impacting | IDs, coverage, severities, dataflow, suppressions |
| Enabling/disabling sensitive rules | Mandatory security review | False negatives, owner, rollback |
| Adding language/framework | Expand coverage baseline | Parsers/extractors, new modules, test fixtures |
| Major refactor / monorepo migration | Full across impacted scope | File mappings, module inventory, builds, source–sinks |
| Auth/gateway/tenant architecture change | High priority | Roles, logins, sessions, object authz, DAST fixtures |
| New API/GraphQL schema/routes | Expand DAST inventory | Methods, params, role matrices, side effects |
| Staging migration or image/container change | Runtime preflight | Deployment identity, DNS/TLS, URLs, mocks |
| Editing New Code / Quality Gate rules | Governance review | Baseline period, PR/branch scope, blockers, SLAs |
| Switching GitHub CodeQL default↔advanced | Governance + tech review | Analysis origins, languages, suites, stale configs |
| Reporting/dedup tool change | Reconciliation review | Fingerprints, issue mapping, duplicates, dispositions |
| Sudden FP spike or runtime surge | Targeted evaluation | Precision/recall, resource budgets, parse/errors |

**The "major change" bar** is not diff line count alone. A few lines in **authorization middleware** demand broader permission-matrix re-evaluation than a thousand-line UI copy refactor. Thresholds must track **trust boundaries and business impact**.

## 4. Core Principle: Separate "Code Changes" from "Detector Changes"

To isolate why outcomes shifted, run two independent comparison axes:

1. **Hold code fixed, vary scanner/ruleset**: measure **tool** impact.
2. **Hold scanner/ruleset fixed, vary code**: measure **code change** impact.

~~~mermaid
flowchart LR
    A["Code C0 + Scanner S0"] -->|"Change scanner, hold code C0"| B["Code C0 + Scanner S1"]
    A -->|"Change code, hold scanner S0"| C["Code C1 + Scanner S0"]
    B -->|"Change code, hold scanner S1"| D["Code C1 + Scanner S1"]
    C -->|"Change scanner, hold code C1"| D
~~~

| Run | Source | Tool/Rules | Interpretation |
| --- | --- | --- | --- |
| **R00** | C0 | S0 | Old baseline |
| **R01** | C0 | S1 | Scanner-driven delta |
| **R10** | C1 | S0 | Code-driven delta under old scanner |
| **R11** | C1 | S1 | Post-upgrade target outcome |

Comparing **R00 → R01** isolates **newly detected** issues on fixed code. Comparing **R01 → R11** evaluates code edits under the **same new detector**. **R00 → R10** also traces regressions under the old scanner. Not every PR needs all four cells, yet **major upgrades** benefit from dual-runs/quadrants so deltas stay explainable.

### Comparison Limits

Even on fixed code, outputs can shift due to **non-deterministic resources, timeouts, networks, auth, fixtures, or build caches**. Keep these equivalent or document differences explicitly before attributing deltas to the scanner.

## 5. Before Comparing, Define "Equivalence" Across Layers

| Layer | Must Lock / Compare | If Different |
| --- | --- | --- |
| **Repository** | Repo ID, commit SHA, branch, submodules, generated code | Cannot claim identical code |
| **Build** | JDK/Node, dependency locks, build modes, generated source | AST/dataflow DBs differ |
| **Scanner** | Product, edition, version, image digest | No longer single-variable comparison |
| **Rules** | Rule/query pack IDs, revisions, configs, severity policies | Detection set shifted |
| **Scan scope** | Include/exclude, paths, languages, files, modules | Finding counts lack common denominator |
| **DAST target** | Host, artifact digest, API version, gateway, feature flags | Runtime behavior may differ |
| **DAST identity** | Principal, role, tenant, token lifecycle | Inconsistent route coverage |
| **DAST state** | Fixture dataset, ownership, permitted methods, cleanup | Requests hit different business paths |
| **Budgets** | Timeouts, max requests, concurrency, rates | Scans may stop early |
| **Result parser** | SARIF/JSON schema, normalization/dedup version | Counts shift from counting rules |

**Never force two non-comparable scans into a "before/after improvement" story.** If a critical field is missing or diverged unintentionally, mark **NOT_COMPARABLE** or compare only comparable subsets with stated limits.

### Practical Rule of Thumb

- SAST: at least **same source, same scan roots, same languages/modules**.
- DAST: at least **same deployment/role/route/fixture states**, or a reviewed mapping when intentional changes occur.
- Reporting: state **how much went unanalyzed**, not just issue counts.

## 6. Baselines Are Provenance Snapshots, Not "Ignore Forever" Lists

Reproducing a baseline requires saving **artifacts and provenance records**.

### Illustrative Internal Manifest

~~~yaml
# DevSecOps team schema, NOT a native Semgrep/CodeQL/ZAP config.
baseline_snapshot:
  schema_version: "example-v1"
  baseline_id: "sec-baseline-demo-2026-12"
  scope_id: "orders-service-full"
  source_revision: "C0-example-commit"
  deployment_digest: "example-staging-image-42"
  created_by: "appsec-maintainer"
  approved_by: "security-approval-owner"

  sast:
    semgrep:
      tool_version: "semgrep-pinned-version"
      rule_pack_digest: "reviewed-semgrep-rules-digest"
      mode: "full-scan"
    codeql:
      cli_version: "codeql-pinned-version"
      query_pack_digest: "reviewed-codeql-pack-digest"
      database_build_mode: "approved-build"
      required_languages: ["java-kotlin"]
      required_modules: ["orders-api", "shared-auth"]

  dast:
    tool: "OWASP ZAP"
    tool_version: "zap-pinned-version"
    scan_profile: "approved-passive-profile"
    base_url: "https://staging.example.test"
    required_principals: ["qa-user-a", "qa-user-b"]
    fixture_version: "synthetic-orders-v3"
    required_operations: 12

  evidence:
    raw_reports: "restricted://security-baselines/demo/reports"
    scan_manifest: "restricted://security-baselines/demo/scan-status"
    triage_register: "restricted://security-baselines/demo/decisions"
    checksum_manifest: "restricted://security-baselines/demo/checksums"

  validity:
    created_after_successful_scans: true
    required_scope_complete: true
    review_expires_on: "example-defined-review-date"
~~~

This is **synthetic sample data**, not a real report. Placeholders like `example-defined-review-date` must be replaced with valid dates/expiries in real schemas.

### Store Alongside the Manifest

- Raw scanner **JSON/SARIF/HTML** per policy, not dashboard screenshots alone.
- **Run ID, CI job, source revision, deployment version**.
- Rules/query suites/configs, includes/excludes, parser errors, skipped files.
- Triaged findings with **owner, rationale, timestamps, expiries**.
- **Scan completion** and coverage evidence; redacted auth/fixture details.
- **Normalizer/matcher** versions if dashboards apply custom dedup.
- Report ACLs/retention since snippets, URLs, and tokens may be sensitive.

**Never overwrite a baseline when cutting a new one.** Keep R0 immutable, create R1 separately, and record an explicit R0→R1 **transition decision**. "Resetting the baseline" to erase historical alerts defeats security governance.

## 7. Phase A — Freeze the Old State Before Changing Anything

Before upgrading scanners or merging major changes:

1. Record **commit C0**, build/deploy paths, and scan roots.
2. Record **scanner S0**, version/edition, ruleset/query pack, config, and related detectors.
3. Run a **full scan or representative profile** within policy coverage/timeouts; never treat PR diff-only scans as full baselines.
4. Verify **scanner status** and confirm reports came from the exact CI run.
5. Snapshot **files/modules/API operations/roles** in scope.
6. Freeze **findings + dispositions + exception expiries + owners** at R0.
7. Record metric formulas, dedup logic, identity matching, and reporting scope.
8. Assign reviewers/approvers for re-evaluation.

### When the Old Baseline Already Lacked Coverage

Suppose source has 3 modules yet CodeQL extracted 2, or ZAP hit 401 on 4 APIs. Never fix this by marking R0 **COMPLETE** before comparing R1. Record:

~~~text
R0 baseline status = INCOMPLETE
Known gap          = billing-adapter not extracted
Unknown findings   = not zero
Action             = fix coverage gap, preserve R0 as historical evidence
~~~

R0 can still serve as a **bounded historical reference** for local diffs, never to certify full-scope security.

## 8. Phase B — Normalize Results into Identifiable "Observations"

Tools emit varying schemas:

- **Semgrep**: rule ID, file/start/end, message, metadata, optional trace.
- **CodeQL**: query ID, primary location, source–sink paths on path-problem queries; SARIF fingerprints.
- **ZAP**: alert ID/plugin ID, method/URL/parameter, request/response, risk/confidence depending on format.
- **SonarQube**: project/branch, rule/issue identity, quality, review/false-positive/accepted statuses, new-code context.

For cross-run comparison, map outputs into an **internal observation schema** while **never deleting raw outputs**:

~~~yaml
normalized_observation:
  observation_id: "normalized-demo-0042"
  tool: "CodeQL"
  raw_tool_ref: "restricted://runs/R01/sarif/result-42"
  rule_id: "java/example/sql-flow"
  source_revision: "C0-example-commit"
  primary_location:
    file: "src/main/java/example/OrderController.java"
    line: 87
    symbol: "searchOrders"
  weakness_family: "CWE-89"
  source_sink:
    source_summary: "HTTP query parameter"
    sink_summary: "dynamic SQL execution"
  status:
    scanner_observed: true
    scan_completed: true
    triage_verdict: "needs-information"
  correlation:
    root_cause_candidate: "orders-search-dynamic-sql"
    match_confidence: "medium"
    human_review_required: true
~~~

This is an **illustrative schema**, not native output. `CWE-89` labels an example SQL injection family, **not a real CodeQL finding**. Always preserve `raw_tool_ref` and original rule/version for evidence traceability.

### What to Normalize vs What to Keep Verbatim

| Normalize for Comparison | Preserve Verbatim |
| --- | --- |
| Repo name, normalized paths | Raw relative/absolute paths |
| Tool/rule/query identifiers | Tool-specific metadata, confidence |
| Versioned taxonomy severity | Original per-tool severity |
| Source/sink summary, method/path | Full paths/traces and HTTP evidence |
| Issue/root-cause linkage | Original issue IDs and review history |
| Scan completion/scope | Build/parser/auth warnings |

**Never force two tools sharing a CWE into one issue.** One API might have two distinct root causes under the same CWE, or one root cause might spawn multiple alerts/paths. Merging is a **triage verdict**, not blind string matching on CWEs.

## 9. Phase C — Matching Findings: Don't Rely Solely on File and Line

After refactors or scanner upgrades:

- Files get **renamed** while the weakness stays.
- AST parsers anchor primary locations at the **sink** instead of the source.
- Rule IDs get renamed despite equivalent semantics.
- One finding splits into **multiple dataflow paths**.
- A newer version merges multiple paths into **one alert**.
- HTTP endpoints change prefixes while hitting the same handler.
- ZAP changes alert rule/plugin IDs or report formatting.

Tool fingerprints help, yet **do not guarantee cross-version or cross-config compatibility**.

### Multi-Level Matching Strategy

1. **Exact native match:** same tool/config/rule ID/fingerprint and source/deploy context.
2. **Source location mapping:** handles renames/moves with matching symbols or sink snippets.
3. **Semantic similarity:** source–sink pairs, weakness family, API method/path, parameter.
4. **Root-cause review:** human confirms whether same root cause, split, or duplicate.
5. **Manual unresolved:** lacking confident match, keep **UNMATCHED/NEEDS_REVIEW** rather than guessing new/fixed.

### Matching Examples

| R0 | R1 | Match | Right Interpretation |
| --- | --- | --- | --- |
| SQL flow at `OrderController.java:80` | SQL flow at `OrderController.java:102` | Same source–sink/code after added lines | **Persistent** |
| `Runtime.exec` in `Runner.java` | Gone; code uses fixed API | Fix diff + passing test | **Resolved by fix** after verification |
| Unflagged `ProcessBuilder` sink | R1 flags via new rule | C0 fixed, S1 rule bump | **Newly detected** |
| Issue F10 | Two paths F10a/F10b to same sink | Same root cause | **Split/deduplicated**, not 2 new bugs |
| F12 disappears | Directory excluded | Unequal scope | **Coverage loss**, not fixed |
| API alert as USER-A | R1 ran anonymous | Different principals | **Not comparable** |

## 10. Phase D — Classify Findings by Origin, Not UI Colors

An internal system should support classifications such as:

| Label | Condition | Action |
| --- | --- | --- |
| **PERSISTENT** | Same root cause across R0 and R1 | Continue under owner/SLA |
| **NEWLY_INTRODUCED** | Code/deploy edit created root cause under same detector | Fix per gate |
| **NEWLY_DETECTED** | Root cause existed in C0, surfaced by S1/new rule | Triage backlog risk; do not blame PR |
| **VERIFIED_FIXED** | Root cause patched and confirmed via regression evidence | Close with commit/test/deploy refs |
| **DISAPPEARED_UNVERIFIED** | Alert gone in R1 without proof of fix | Investigate model/rule/scope/coverage |
| **RECLASSIFIED** | Severity/type/grouping changed | Policy review; don't double-count |
| **SPLIT_OR_MERGED** | One finding became many or vice versa | Map root causes and deduplicate |
| **NOT_COMPARABLE** | Uncontrolled shifts in code/scope/roles/fixtures | Rerun under equivalent conditions |
| **INCOMPLETE** | Parser/DB/auth/scan error or timeout | Fail-safe; never record 0 findings |

### Two Terms That Must Be Used Precisely

- **Newly introduced** = a **system change** introduced the flaw, backed by source/deployment diff evidence.
- **Newly detected** = the flaw may have **already existed** and was newly spotted by an updated scanner/rule.

A **"new" issue in a UI** never proves a developer **just introduced the bug**. A scanner upgrade can stamp hundreds of legacy findings with today's timestamp.

## 11. Numerical Example: Reading "100 → 122 Alerts" Is Never Enough

Suppose both runs analyze the **same C0, same modules/languages, and verified config**, changing only a rule pack from S0 to S1:

~~~text
R00 (C0, S0): 100 raw findings
R01 (C0, S1): 122 raw findings

After matching and review:
  82 raw findings match the exact same old root causes
  18 old findings shifted location or grouping
  40 newly appearing findings in S1 output

Triaging the 40 output-new items:
  26 true positives in existing code (newly detected)
  9 false positives per rule contract
  5 needs information
~~~

**Never conclude** developers created **40 new vulnerabilities**, since code C0 didn't change. Nor assume **26 means 26 independent risk items** before deduplicating root causes. For the 18 "missing" findings, check **fixed?** (impossible from code since source didn't change), **disabled rule, changed matching, lost coverage**, or valid false-positive pruning.

### Post-Triage Metric

Across the **40 classified output-new items**, observed precision on the **35 resolved cases** is:

\[
\text{Precision}_{\text{reviewed output-new}} =
\frac{26}{26+9} \approx 74.3\%
\]

The five unresolved items **must not be forced into TP or FP**; report **reviewed denominator = 35/40**, never claiming overall scanner precision = 74.3%. These are purely synthetic figures, not empirical Semgrep/CodeQL benchmarks.

## 12. Semgrep: Comparing After Engine, Registry Rule, or Custom Rule Pack Upgrades

Semgrep outputs shift with **engine versions**, **rule YAML/registry revisions**, language parsers, edition-dependent taint analysis, ignore files, and full vs diff-aware modes.

### Preparing the Audit Record

| Component | Pin / Record |
| --- | --- |
| Scanner | Version and edition/engine |
| Rules | Config file(s), custom rule commits/digests, registry ruleset if used |
| Mode | `scan` vs `ci`, full vs diff-aware, gating policy |
| Source | Commit SHA, repo root, submodules |
| Scope | Includes/excludes, `.semgrepignore`, rule-specific path filters |
| Report | Raw JSON/SARIF, tool status, parse errors |
| Review | Rule intent, suppressed findings, expired exceptions |

### Rule Upgrade A/B Process

1. Run **S0** and **S1** on the **same C0** with equivalent scan scope.
2. Check **tool errors and file coverage** before comparing alert counts.
3. Diff enabled/disabled/renamed rule IDs and source/sink/sanitizer changes.
4. Diff outputs and triage **newly detected, FP, persistent, unverified disappearance**.
5. Run **positive/negative rule tests** for custom rules; keep legacy fixtures intact.
6. Measure **reviewer cost, runtime**, and detection of known vulnerabilities.
7. For changed source **C1**, compare **S1(C0) vs S1(C1)** to attribute code-introduced issues.

### Diff-Aware Scans Are Useful, Never Equivalent to Full Scans

Example:

~~~bash
# Illustrative on a Git repo with full history and valid baseline commit.
# Flags/behavior depend on pinned Semgrep CLI.
semgrep scan --config ./security/semgrep-rules \
  --baseline-commit origin/main \
  --json --output semgrep-pr-diff.json

# Run a separate full scan with consistent profile.
semgrep scan --config ./security/semgrep-rules \
  --json --output semgrep-full.json
~~~

**Do not treat these commands as executed lesson outputs**: they illustrate two observation modes. Diff-aware behavior depends on Git history/merge-base, rule semantics, and CLI version. **Never use PR-only/diff-only reports to claim older modules received a full scan**; maintain scheduled deep/full scans per policy.

References for Semgrep CI/diff-aware mechanics and versioning: [Semgrep CI documentation](https://semgrep.dev/docs/semgrep-ci/overview) and [Semgrep CLI reference](https://semgrep.dev/docs/cli-reference).

## 13. CodeQL: Databases, Extractors, Query Packs, and Source–Sink Models

After upgrading CodeQL, finding counts can shift because:

- **CodeQL CLI/extractors** capture AST/bytecode differently.
- **Query packs/suites** add or modify rules and library dataflows.
- New **source/sink/sanitizer** models reveal deeper inter-procedural flows.
- Changed build modes or dependencies produce a different **CodeQL database**.
- Modules/languages went unanalyzed or builds failed/ran partially.
- Query metadata, path locations, or SARIF fingerprints changed.

### Three Kinds of Shifts

1. **Detection improvement:** S1 recognizes an existing source–sink path in C0.
2. **Detection regression:** S1 misses a verified positive case on C0.
3. **Report presentation change:** identical root cause with shifted locations/paths/duplicates.

### Example

~~~text
Code C0:
  request.getParameter("name")
     → customValidationHelper(name)
     → SQL execution wrapper

CodeQL Q0:
  No model for wrapper, no finding

CodeQL Q1:
  Added source/sink/flow-step model
  Reports dataflow path on exact same C0

Conclusion:
  NEWLY_DETECTED in existing code.
  No basis to label NEWLY_INTRODUCED.
~~~

**Inspect the path and wrapper implementation**: a flow surfaced by a new model can still be a false positive. If a new query treats every helper blindly as a source, never assume all findings are TPs.

### Mandatory Post-CodeQL-Upgrade Checks

- Database captures **all required modules/languages** and build outputs.
- Queries compile and **query tests** pass on labeled fixtures.
- `path-problem` queries retain source–sink steps for review where supported.
- Zero parser/extractor failures hidden behind exit codes or dashboards.
- When multiple configs upload SARIF to GitHub, avoid counting **duplicate or stale alerts** as new issues.
- Check exact **source branch/commit** and analysis origin; never blame old UI alerts on fresh code.

References: [GitHub Docs — Code scanning alerts](https://docs.github.com/en/code-security/concepts/code-scanning/code-scanning-alerts) and [Troubleshooting different results](https://docs.github.com/en/code-security/reference/code-scanning/troubleshoot-analysis-errors/results-different-than-expected).

## 14. OWASP ZAP: Alert Baselines vs Coverage Baselines

In ZAP, **Baseline Scan** also names a specific **packaged scan**. Official docs note `zap-baseline.py` **spiders the target for a time window** and runs **passive scanning** on captured messages—without running Active Scan like Full Scan does. Still, spidering/importing **generates HTTP traffic**, risking load or side effects on apps with unsafe GET handlers. Thus even Baseline Scan requires **explicit authorization and scope**.

Distinguish:

| Concept | Meaning |
| --- | --- |
| **ZAP Baseline Scan** | Packaged workflow/script running spider + passive checks |
| **ZAP finding baseline** | Saved/triaged alerts from a prior run |
| **DAST coverage baseline** | Mandatory routes/methods/roles/fixtures getting valid requests |
| **Release change baseline** | Deployment/spec/identity version serving as comparison reference |

A **ZAP Baseline Scan with 0 alerts** never means "zero vulnerabilities," much less that active checks ran.

### Variables to Hold Fixed When Comparing ZAP R0/R1

- ZAP version, add-on versions, passive/active rules, and scan policies.
- Context includes/excludes, Sites Tree, base URL, redirects, scope.
- Discovery method: Spider, AJAX Spider, Client Spider, OpenAPI import, proxied API tests.
- Credentials, login flows, session refreshes, principals/roles, tenants.
- Dataset/fixture IDs, API schemas, valid-baseline checks, feature flags.
- Request/time/rate budgets, 429/5xx/timeouts, unintended side effects.
- Report formats, alert IDs, severities/confidences, false-positive filters.

### Example: Alerts Drop Because Authentication Failed

~~~text
R0 ZAP (USER-A authenticated):
  12 API operations required
  12 valid baseline operations
  8 security-tested operations
  7 alerts

R1 ZAP after tool upgrade:
  12 API operations imported
  4 valid baseline operations
  3 security-tested operations
  1 alert
  Authentication logs: token expired, private API 401

Wrong: "6 fewer alerts — newer ZAP proves safer app."
Right: "INCOMPLETE_AUTH/COVERAGE. Not a comparable run."
~~~

Coverage is more than **URL count**. For permission-gated APIs, a sound unit is **operation × principal × resource ownership × state**.

### Reference Baseline Scan Command (Authorized Targets Only)

~~~bash
# Linux shell example, fictional hostname, test environment only.
# ZAP emits spider traffic even without Active Scan.
docker run --rm \
  ghcr.io/zaproxy/zaproxy:stable \
  zap-baseline.py -t https://staging.example.test
~~~

This command **was not executed here** and `stable` can drift between runs; real CI must pin a **reviewed image digest** and configure context/auth/egress, budgets, and artifacts. Never assume every API tolerates spidering safely. For complex scans, **ZAP Automation Framework** declares jobs and conditions cleanly.

References: [ZAP Baseline Scan](https://www.zaproxy.org/docs/docker/baseline-scan/), [ZAP Docker scans](https://www.zaproxy.org/docs/docker/), and [ZAP Automation Framework](https://www.zaproxy.org/docs/automate/automation-framework/).

## 15. Upgrading ZAP Active Scan: Comparing Rulesets Fails Without Comparable Requests

**Active Scan** mutates inputs and emits far heavier traffic than passive checks. When bumping add-ons/rule packs:

1. Never test first on production just to "cut a fresh baseline."
2. Use **isolated staging, synthetic fixtures, network allowlists, and signed-off scope**.
3. Verify **operation inventory** and valid baseline requests before active scans.
4. Diff scan rule IDs, alert thresholds, active policies, configs, and add-on versions.
5. Enforce **RPS, concurrency, max requests/time, and 429/5xx stop rules**.
6. Scan only operations **safe for repeated probing**; define destructive exclusions and cleanup.
7. Confirm the scanner did not switch principals, lose auth, or redirect off-host.
8. Compare only across **same target image and identity/fixture**, otherwise record **NOT_COMPARABLE**.

### Consequences of Changing Authentication

If R0 ran with USER-A cookies and R1 ran with an ADMIN token, privileges differ. Findings reachable only by ADMIN appearing in R1 don't mean the scanner got smarter. Conversely, missing USER-A tokens make private routes return 401.

**Auth success must be verified via principal/role and valid responses**, not an HTTP 200 that might be a login HTML page.

## 16. Burp Suite / Other DAST: Session Macros, Recorded Logins, and Workflow States

When supplementing ZAP with Burp Suite, baselines must record **scan mode and session state**:

- **Repeater/Intruder:** session handling rules, cookie jars, and macros modify requests within configured scope.
- **Crawl-driven Scanner:** relies on app login / recorded login per edition/mode; never assume Repeater macros automatically replicate during crawler runs.
- **Multi-step workflows:** drafts/orders must sit in matching states; tokens/nonces must belong to the active session/operation.
- **Role/tenant tests:** USER-A and USER-B require separate owned fixtures and isolated sessions.

Any login flow change (SSO, MFA, CSRF rotation) is a **coverage-impacting change** even if the scanner didn't change. When re-evaluating baselines, verify **authenticated paths** hit real business handlers rather than counting site-tree URLs.

### Non-Comparable DAST Run Examples

| R0 | R1 | Conclusion |
| --- | --- | --- |
| USER-A, draft CREATED, fresh nonce | USER-A, draft PREVIEWED, spent nonce | Different business state; incomparable |
| Scanner with working recorded login | Anonymous scanner | Coverage loss |
| Repeater auto-refreshing cookies | Scanner crawl lacking app login | Different modes; incomparable session logic |

## 17. SonarQube New Code Baseline Is Not a Finding Allowlist

SonarQube uses a **New Code definition** to decide which code counts as new/modified and applies **Quality Gates** per config. Options can include **previous version, number of days, specific analysis, or reference branch**, depending on edition/version.

**Never confuse:**

- **SonarQube New Code definition**: how "new code" is scoped for reports/gates.
- **AppSec finding baseline**: ledger of issues and triage dispositions.
- **Risk acceptance**: authorized, time-bound acceptance of confirmed risk.

### Why Changing New Code Definitions Shifts Baselines

Switching a project from **reference branch `main`** to **previous version** at release shifts which issues fall inside "new code" even on identical source, flipping the Quality Gate. That is a **policy change**, never to be reported as vulnerabilities added or fixed.

### When Edits Are Necessary

1. Record **before/after New Code definitions** and rationale.
2. Check **project/branch/PR scope** and SCM metadata.
3. Separate Quality Gate deltas caused by rules, source, or baseline periods.
4. Preserve the **overall-code backlog** and unfixed issues.
5. Require owner approval per policy; never silently rebaseline to greenwash gates.

Reference: [SonarQube — Quality standards and new code](https://docs.sonarsource.com/sonarqube-server/user-guide/about-new-code).

## 18. Fair Metric Comparisons: Always State Denominators and Scan Health

Valid reports require **denominators**. For SAST, that means expected source files/modules/languages and rules; for DAST, operation × principal × fixture.

### Recommended Metrics

| Metric | Calculation / Meaning | Caution |
| --- | --- | --- |
| **Required scope coverage** | Validly analyzed / mandatory | Denominator must be approved and held steady |
| **Rule execution coverage** | Mandatory rules completed / mandatory rules | Disabled rules never count as "pass" |
| **DAST valid baseline** | Scenarios receiving valid requests / required scenarios | Does not equal security-tested |
| **Security-tested coverage** | Scenarios completing security checks / required | Depends on test types and oracles |
| **TP/FP/FN/TN** | Evaluated against tool-independent ground truth | Never count untriaged alerts as TN |
| **Precision** | TP/(TP+FP) | Undefined when denominator = 0 |
| **Recall** | TP/(TP+FN) | Unknown FN without ground truth |
| **Duplicate rate** | Duplicate raw alerts per root cause / raw alerts | Requires clear root-cause definition |
| **Runtime** | Scan duration under equivalent scope | Never optimize by cutting coverage |
| **Reviewer effort** | Triage and verdict hours | Needs consistent sampling rules |
| **New risk backlog** | Verified open issues under policy | Never mix with false positives |

### Misleading Comparison from Shifting Denominators

~~~text
R0:
  80 findings / 400 scanned files
  0 parser errors

R1:
  40 findings / 180 scanned files
  220 files skipped after exclusions changed

Wrong:
  Security issues dropped 50%.

Right:
  Same code yet scan scope shrank 55%.
  Cannot conclude risk fell.
~~~

**Findings per file** likewise cannot replace triage: files vary widely in complexity and exposure. Denominators catch skewed stats, while solid conclusions rest on root causes and evidence.

## 19. Evaluating Precision/Recall Beyond Scanner Outputs Alone

Evaluating upgrades requires a **golden/holdout set with independent ground truth**:

- **Positive fixtures:** real rule-contract violations that must trigger.
- **Negative fixtures:** valid safe implementations that must stay quiet.
- **Edge cases:** framework aliases, wrappers, nested flows, cross-file helpers, config variants.
- **Holdout set:** untouched during rule tuning to prevent "teaching to the test."

| | Truly Violates Rule Contract | Compliant |
| --- | ---: | ---: |
| **Scanner alerts** | TP | FP |
| **Scanner silent** | FN | TN |

\[
\text{Precision} = \frac{TP}{TP+FP}
\]

\[
\text{Recall} = \frac{TP}{TP+FN}
\]

Example on **50 independent cases** (20 positive, 30 negative):

| Category | Scanner S0 | Scanner S1 |
| --- | ---: | ---: |
| TP | 13 | 17 |
| FN | 7 | 3 |
| FP | 6 | 8 |
| TN | 24 | 22 |

- **S0 precision** = 13/(13+6) ≈ **68.4%**; **recall** = 13/20 = **65%**.
- **S1 precision** = 17/(17+8) = **68%**; **recall** = 17/20 = **85%**.

S1 boosts recall on the sample while raising FPs—not **"strictly better everywhere."** If S0's FNs sat in **high-impact sinks**, higher recall may justify the trade; if extra FPs swamp reviewers, tune further or stage enforcement.

**Never compute precision/recall solely from scanner-reported findings**: silent cases aren't verified, hiding FNs/TNs. Parser failures and unscanned scope must be marked **UNKNOWN**, never counted as TN.

## 20. From Alert Deltas to Risk Decisions and Prioritization

Practical triage separates **actual risk** from **alert-handling cost**:

| Group | Example | Triage Priority |
| --- | --- | --- |
| **High-confidence newly introduced issue** | New PR feeds HTTP input straight to SQL | Fix/hold per release policy |
| **High-impact newly detected old issue** | New query spots remote input reaching OS command sink | Urgent triage by impact; never excuse because legacy |
| **Low-confidence newly detected issue** | Overbroad new rule matches constants | Review/tune; don't mark verified vulnerability |
| **Disappeared by scope loss** | Auth folder got excluded | Restore coverage; keep issue open |
| **Expiring accepted risk** | Exception nearing expiry date | Authorized re-review/renewal or fix |
| **Rule semantic/severity shift** | Medium promoted to High | Review risk mapping; don't call it "more bugs" |
| **DAST coverage lost** | Private routes flipped from 200 to 401 | Block required lane / repair auth |

**"Newly detected" never means permanently ignorable as "old debt."** High-impact real flaws still require owners and SLAs. Origin labels clarify accountability without erasing risk.

## 21. False Positive, Accepted Risk, Suppression, and "Gone" Are Four Distinct Concepts

A key governance rule: **never wipe historical verdicts during scanner upgrades**. Each status has specific meaning and evidence:

| Status | Meaning | Required Evidence |
| --- | --- | --- |
| **False positive** | Finding does not match risk condition per rule/context | Reviewed source/sink, guards, rule model, reviewer |
| **Accepted risk** | Real weakness accepted within bounded scope/time | Authorized risk owner, rationale, compensating controls, expiry |
| **Suppression/ignore** | Tool told not to emit/block a finding or rule | ID/path, minimal scope, justification, owner, expiry |
| **Not detected in R1** | Absent from one analysis run | Not proven fixed; inspect coverage/tool/code |
| **Verified fixed** | Root cause patched and retested on exact build | Code diff, regression test, full scan/run context |

### Accepted Risks Can Still Emit Findings

Example:

~~~yaml
risk_exception:
  id: "risk-demo-017"
  finding_ref: "restricted://triage/finding-017"
  verdict: "accepted-risk"
  affected_release: "example-release-candidate"
  risk_owner: "authorized-service-owner"
  accepted_on: "2026-12-01"
  expires_on: "2027-01-15"
  compensating_control: "approved limited staging/prod scope per ticket"
  review_trigger:
    - "Internet exposure increases"
    - "Authorization model changes"
    - "New exploit evidence becomes available"
~~~

This is an **illustrative schema**, not a real risk acceptance. `accepted-risk` never makes a flaw **safe** or automatically invisible in future scans. Upon scanner/rule upgrades, confirm suppressions still bind to the right root cause, release, and **unexpired window**.

### Two Ways Baselines Get Abused

1. **Mass-accepting** every post-upgrade finding without triage to force Quality Gates green.
2. **Resetting the reference** to today's commit so new issues stop looking "new."

Both blind security visibility. For gentle rollouts, use **time-bound shadow/warn policies with owners** instead of falsifying finding states.

## 22. When Can a New Baseline Be Officially Approved?

Re-baselining is not pressing a "reset" button; it requires **acceptance criteria**.

### Minimum Criteria

- **Scope approved:** no lost mandatory modules/languages/routes/roles.
- **Toolchain pinned:** scanners, rulesets/query suites, models, and images version-locked.
- **Runs complete:** parsing/builds/scans/auth/timing finished validly on exact commits/deploys.
- **Mapping reviewed:** material deltas classified.
- **Critical/high findings triaged:** decided per risk policy; no blind bulk acceptance.
- **FP tuning tested:** positive/negative fixtures verified without introducing false negatives.
- **Exceptions reviewed:** suppressions/risk acceptances hold scope, expiry, and approvers.
- **Gate evaluated:** CI policy validates statuses, coverage, and findings.
- **Rollback ready:** ability to revert to S0/old config and reproduce R0.
- **Signed decision:** AppSec + service owner (plus risk owner where needed) sign off on R0→R1.

### Possible Verdicts

| Decision | Situation | Meaning |
| --- | --- | --- |
| **APPROVE** | Full coverage, major deltas triaged | Adopt R1 under updated policy |
| **APPROVE_WITH_TRACKED_EXCEPTIONS** | Open risks carry owners, scope, and expiries | R1 valid while backlog remains tracked |
| **SHADOW_ONLY** | Stronger detection yet noisy FPs | Do not gate PRs with new rules immediately |
| **REJECT_AND_ROLLBACK** | Detection regression, lost coverage, CI breakage | Restore old config, file fix ticket |
| **INCONCLUSIVE** | Insufficient samples, broken tokens, timeouts, missing artifacts | No basis to adopt baseline |

**Never treat `APPROVE_WITH_TRACKED_EXCEPTIONS` as "all findings fixed."** It is purely a governed operational risk decision.

## 23. Safe Rollout: Shadow → Warn → Enforce

Scanner upgrades easily trigger **alert floods**. Staged rollouts cut disruption while preserving safety:

~~~mermaid
flowchart LR
    A["Pilot / compare R0–R1"] --> B["SHADOW: observe without gating"]
    B --> C["WARN: comment/report, owner triage"]
    C --> D{"Quality + coverage met?"}
    D -->|No| E["Tuning + regression tests + re-evaluate"]
    E --> B
    D -->|Yes| F["ENFORCE: required checks per policy"]
    F --> G["Monitor drift + periodic re-baseline"]
~~~

### Requirements per Stage

| Stage | Execution | Key Control |
| --- | --- | --- |
| **Pilot** | Same commit, old/new scanners, golden fixture set | No payloads in production |
| **Shadow** | S1 runs writing separate reports | Protect data; **scanner failures stay visible** |
| **Warn** | New findings surfaced for AppSec/owner triage | Assigned owner, response SLA, exit plan |
| **Enforce** | Rules/quality gates become required | Coverage/tool errors never fail-open |
| **Monitor** | Track regressions/FPs/latency post-rollout | Re-review triggers on anomalies |

If a new rule uncovers a **verified high-impact vulnerability** during shadow mode, act immediately—never wait for enforce. **Risk management policies still apply.**

### Avoiding Both Extremes

- **Immediately blocking every repo** when S1 emits 200 untriaged alerts pushes developers to disable scanners.
- **Staying in shadow forever** without owners or exit criteria wastes effort without enforcing protection.

Define explicit **thresholds, evaluation deadlines, promotion approvers, and rollback triggers**.

## 24. Quality Gates Must Check Completeness Before Severity

A quality gate model:

~~~text
STEP 1 — VALIDATE RUN
  Source revision and config match?
  Scanner/report/analyzer completed?
  Required modules/roles/operations covered?
  No out-of-scope tests or safety stops?

STEP 2 — CLASSIFY RESULTS
  Same root cause? New code issue or newly detected legacy issue?
  Triage statuses/owners and risk acceptances still valid?

STEP 3 — APPLY RISK POLICY
  Block verified high-impact new issues per policy
  Block/review unknown critical findings per policy
  Keep valid scoped exceptions; never drop legacy issues silently

STEP 4 — OUTPUT
  PASS / BLOCK / REVIEW_REQUIRED / INCOMPLETE / STOPPED_FOR_SAFETY
~~~

### Why Missing Completeness Is Critical

~~~text
R1 scanner:
  exit_code=0
  raw_findings=0
  required_modules=5
  analyzed_modules=3

Wrong gate:
  0 findings => PASS

Right gate:
  INCOMPLETE_SCOPE => BLOCK/REVIEW_REQUIRED per policy
~~~

Tools can exit **0 when findings exist (depending on flags) or exit non-zero for policy alerts rather than crashes**. CI must inspect **tool-specific statuses, errors, artifacts, and coverage**, never raw exit codes alone.

### Failure Labels

| Label | Example | Response |
| --- | --- | --- |
| **SCANNER_FAILURE** | Process crash, bad config, missing query pack | Fix toolchain; never report clean |
| **PARSER_OR_BUILD_FAILURE** | CodeQL extractor drops module | Repair build; rerun |
| **COVERAGE_REGRESSION** | Semgrep excludes auth code; DAST loses private endpoints | Block required scope |
| **AUTHENTICATION_FAILURE** | ZAP 401, wrong principal | Fix sessions, test identities |
| **TIMED_OUT** | Slow rule fails to finish | Tune with tests; never record 0 |
| **STOPPED_FOR_SAFETY** | 429s, unexpected side effects, outside allowlist | Halt and notify owner |
| **COMPLETED_WITH_FINDINGS** | Tool ran properly and found issues | Triage/gate by risk |
| **COMPLETED_NO_FINDINGS** | Tool ran properly in scope with zero detections | Scoped pass, never "guaranteed safe" |

## 25. Sample CI/CD Workflow Separating Completeness and Policy Checks

This is a **workflow skeleton**; helper scripts are **hypothetical team implementations**, not built-in Semgrep/CodeQL/ZAP commands:

~~~yaml
name: security-scanner-baseline-evaluation

on:
  workflow_dispatch:
  pull_request:

permissions:
  contents: read

jobs:
  baseline-evaluation:
    runs-on: ubuntu-latest
    timeout-minutes: 60
    steps:
      - uses: actions/checkout@v4
      - name: Verify pinned toolchain and expected scope
        run: ./ci/security/verify-baseline-context.sh
      - name: Run approved SAST profile
        run: ./ci/security/run-sast-profile.sh
      - name: Check SAST execution, coverage, and raw reports
        if: always()
        run: ./ci/security/verify-sast-completeness.sh
      - name: Evaluate finding deltas against immutable R0
        if: always()
        run: ./ci/security/compare-security-baselines.sh
      - name: Publish redacted report and decide policy gate
        if: always()
        run: ./ci/security/evaluate-security-policy.sh
~~~

This workflow **omits DAST on PRs by default** because DAST requires approved staging, secrets, and request budgets. For releases/schedules, run a **dedicated DAST lane** controlling targets and side effects. Test all scripts against **missing artifacts, scanner errors, timeouts, coverage gaps, and empty deltas**.

### Execution Warnings

- `if: always()` lets reporting steps run after prior failures, yet **is not guaranteed if runners die, time out/cancel, or lose connectivity**.
- If SAST fails and comparison receives no report, emit **INCOMPLETE**, never a fallback **0 findings** file.
- When baseline R0 is missing/untrusted, never substitute another project's recent report.
- With CodeQL/Java and similar toolchains, PR build scripts can **run untrusted code**; never supply production secrets or privileged network access to PR runners.
- In production CI, **pin actions/images by reviewed commit SHA/digest** rather than mutable tags.

### Quality Gate Pseudocode

~~~text
function decide(run, baseline, policy):
    if run.safety_stop:
        return STOPPED_FOR_SAFETY
    if not run.scanner_completed or not run.report_valid:
        return INCOMPLETE
    if not run.required_scope_covered:
        return INCOMPLETE
    if not run.source_revision_verified:
        return INCOMPLETE
    if not baseline.provenance_valid:
        return REVIEW_REQUIRED

    delta = match_and_review(run.findings, baseline.findings)
    if delta.has_unresolved_critical_or_unknown_mapping:
        return REVIEW_REQUIRED
    if policy.has_blocking_confirmed_risk(delta):
        return BLOCK
    if delta.is_pilot_only:
        return SHADOW_COMPLETE
    return PASS_WITH_DOCUMENTED_SCOPE
~~~

This is **pseudocode**, implying no built-in library or runner. Depending on risk, policy may enforce **BLOCK** instead of **REVIEW_REQUIRED** on unresolved critical items; the key is **never failing open** and deciding consistently.

## 26. Approving New Baselines via a Transition Record

After comparison, write a **transition record** from R0 to R1 instead of overwriting the original snapshot. Capture source revisions, scanner/rule versions, scope, triaged findings, unknowns, owners, decision, and review due date. If any mandatory module is missing, record **INCOMPLETE**, never APPROVE.

### Illustrative Transition Record

~~~yaml
# Internal schema, not a scanner-native format.
baseline_transition:
  transition_id: "baseline-transition-demo-018"
  from_baseline: "sec-baseline-demo-R0"
  to_baseline: "sec-baseline-demo-R1"
  reference_runs: ["R00", "R01", "R10", "R11"]
  reason: "CodeQL query pack and Java framework upgrade"
  source:
    old_revision: "C0-example"
    new_revision: "C1-example"
    expected_modules: ["orders-api", "shared-auth", "billing-adapter"]
  toolchain:
    old_codeql_pack: "reviewed-pack-Q0"
    new_codeql_pack: "reviewed-pack-Q1"
  comparison:
    status: "COMPARABLE"
    required_scope_complete: true
    newly_detected_confirmed: 12
    newly_introduced_confirmed: 2
    unresolved_candidates: 3
  decision:
    status: "SHADOW_ONLY"
    reason: "Unresolved candidates require triage before enforcement"
    service_owner: "orders-service-lead"
    security_owner: "appsec-reviewer"
    approver: "authorized-release-owner"
    next_review: "example-review-date"
  evidence:
    raw_reports: "restricted://baseline-demo-018/reports"
    matching_register: "restricted://baseline-demo-018/mapping"
~~~

Numbers are **hypothetical**. If `billing-adapter` was not extracted, status must change to **INCOMPLETE** and `required_scope_complete=true` is invalid. Verify all figures against raw artifacts before signing off.

### When Is a Record Trustworthy?

- Links source/deployment versions to scanner/query/ruleset versions.
- Compares deltas by root cause, not raw alert sums alone.
- Preserves all exceptions, false positives, needs-information items, and owners.
- States **APPROVE / SHADOW_ONLY / REJECT / INCONCLUSIVE** plus promotion/rollback criteria.
- Never erases R0 history or disables rules to turn Quality Gates green.

## 27. Maintaining Baselines Post-Rollout

Baselines require ongoing care, not one-shot setup:

| Event | What to Check |
| --- | --- |
| Policy PRs | Required checks, scanner health, new findings, source commit |
| Merges/releases | Target branch/release, deploy mapping, risk backlog |
| Scheduled deep scans | Full SAST/DAST, auth/coverage, performance |
| Rule/query/engine bumps | Parallel evaluation on identical source |
| Auth/tenant/API changes | Revalidate test users, fixtures, workflow states |
| Expiring suppressions | Review scope, evidence, risk owner |
| Sudden alert drops | Exclusions, parse errors, rule status, scan completeness |
| Deprecated analysis origins | Clean up stale configs while preserving audit history |

Every trigger needs an **owner, SLA, and completion evidence**. No single cadence fits every service; tune to risk, internal mandates, and cost.

## 28. When Should a Scanner Upgrade Be Rolled Back?

Rolling back a toolchain is an operational decision, **not a source-code remediation**. Consider rollback when:

- Mandatory **modules/languages vanish**, or parsers/extractors break on current frameworks.
- New rules/queries miss **known true positives** in golden/holdout sets.
- Scanners trigger widespread timeouts, resource exhaustion, or unintended DAST side effects.
- Report/SARIF formats break pipeline ingestion, causing fail-open gates.
- Excessive false positives paralyze operations—while **preserving confirmed high-impact TPs separately**.
- Runners demand privileged secrets or network access violating policy just to execute.

### Safe Rollback Flow

~~~mermaid
flowchart TD
    A["Detection regression / toolchain failure"] --> B["Assess risk + coverage"]
    B --> C{"Required scope/safety impacted?"}
    C -->|Yes| D["Halt or roll back S1 with approval"]
    C -->|No| E["Shadow/warn with owner and deadline"]
    D --> F["Rerun S0 on same source"]
    E --> F
    F --> G["Preserve TPs discovered by S1"]
    G --> H["Fix S1, add regression fixtures"]
    H --> I["Re-compare R0/R1"]
~~~

**Rolling back S1 never eliminates real risks discovered by S1.** Keep those findings in the backlog for triage and SLA remediation. For newer languages/frameworks, **S0 might no longer parse new syntax**, so full rollback could also drop coverage; consider per-language profiles, compensating tools, or authorized reviews.

## 29. Who Approves a New Baseline?

| Role | Responsibility |
| --- | --- |
| **Developer / service owner** | Explains code/architecture edits, module/API scope |
| **AppSec reviewer** | Verifies root causes, FP/FN, rule/query deltas, risk severity |
| **CI / platform owner** | Verifies build/scan health, report integrity, rollback readiness |
| **QA / DAST owner** | Validates staging, principals, fixtures, API operations, side effects |
| **Risk owner** | Approves time-bound/scoped accepted risks and compensating controls |
| **Release approver** | Decides gate/release outcome per approved policy |

Approval requests must supply **change rationale, source/tool IDs, before/after comparisons, scope, notable findings, open reviews, regression tests, runtime costs, and rollback plans**.

If new baselines affect audits/compliance, retain **both R0 and R1** with creator/approver attribution. Never delete old records simply because the UI stopped displaying a finding.

## 30. Protecting Data Integrity and Confidentiality in Records

Raw SAST/DAST reports can reveal source code, file paths, source–sink traces, internal URLs, cookies/Authorization headers, and sensitive HTTP bodies. Enforce:

1. **RBAC, encryption, retention, and audit trails** on artifact stores.
2. Redact tokens, credentials, `Cookie`, `Set-Cookie`, and PII prior to sharing.
3. Attach **run ID, content hash, source revision, scanner/rule version** for traceability.
4. Separate write permissions for **reference baselines, rulesets, suppressions, and quality gates**.
5. Scope DAST to authorized staging; never put production credentials in fixtures.
6. For managed remote scanning, review data-transfer/retention contracts and access controls.
7. Never let untrusted PRs execute builds/scans with privileged secrets or internal egress.
8. Avoid duplicating raw reports into public issues; link to access-controlled stores.

Trustworthy baselines should be **immutable artifacts backed by checksums/signatures and audit logs**. If anyone can mutate R0 after a gate blocks, a brand-new finding can be disguised as pre-accepted debt.

## 31. Exercise 1 — A New Scanner Raises 25 Alerts on the Same Commit

### Prompt

A DevSecOps team prepares to upgrade a CodeQL query pack. Source stays pinned at commit **C0**, with verified build mode and module scope:

~~~text
R00 (C0, CodeQL Q0):
  60 raw findings; scan complete

R01 (C0, CodeQL Q1):
  85 raw findings; scan complete

Among the 25 output-new items:
  15 root causes verified as pre-existing flaws in C0
  6 rule false positives
  4 findings lacking sufficient info to triage
~~~

### Questions

1. How many **newly introduced vulnerabilities** stem from code changes between runs?
2. Which category do the 15 verified root causes belong to?
3. Can you call "Q1 precision" 15/25?
4. For the 4 unresolved findings, what should the policy gate do?
5. If 10 old findings stop appearing in Q1, does that prove the code was fixed?

### Answers

**1.** Zero findings can be attributed to **new code between runs**, because **source C0 didn't change**. Still, you cannot claim the codebase lacks real weaknesses.

**2.** **NEWLY_DETECTED** (pre-existing weaknesses newly spotted by query pack Q1), requiring triage and risk owners by impact.

**3.** No. 15/25 mixes 4 unknowns into the denominator and ignores recall. Across the 21 concluded cases, **observed precision on reviewed output-new** is **15/(15+6) ≈ 71.4%**—never call this Q1's overall precision.

**4.** Emit **REVIEW_REQUIRED** or **BLOCK** per policy/severity; never auto-accept or mark FP. Assign owners and deadlines.

**5.** No. Because C0 didn't change, **you cannot mark them verified fixed by code edits**; inspect query semantics, matching/fingerprints, coverage, and whether rules were merged/disabled.

## 32. Exercise 2 — ZAP Alerts Drop While Authentication Broke

### Prompt

A team uses ZAP to test a staging API:

| Metric | R0 | R1 Post-Upgrade |
| --- | ---: | ---: |
| Mandatory API operations | 20 | 20 |
| Imported operations | 20 | 20 |
| Valid authenticated baselines | 18 | 7 |
| Security-tested operations | 15 | 6 |
| Alerts | 12 | 4 |
| Token verification | PASS | 401 on 11 private operations |

### Questions

1. Can you report "vulnerabilities fell 66.7%"?
2. Calculate the valid baseline rate for R0 and R1.
3. What problem must be fixed first?
4. Can you delete R0's 12 historical alerts because R1 reported only 4?
5. If release policy mandates 15 authenticated operations, what should the gate return?

### Answers

**1.** No. The two runs **lack equivalent coverage**, so falling raw alerts do not reflect falling risk.

**2.** R0 = 18/20 = **90%**; R1 = 7/20 = **35%**.

**3.** Inspect token expiry, issuer/audience/roles, ZAP Context/Users, login/session refresh, and request history to restore authenticated coverage before comparing alerts.

**4.** No. R0 alerts must remain in triage records until **verified fixed** or properly dispositioned.

**5.** **INCOMPLETE_AUTH/INCOMPLETE_COVERAGE**, never full PASS. Rerun with valid principals and operations/fixtures—never swap in an ADMIN token to paper over USER gaps.

## 33. Exercise 3 — Picking a Rollout Verdict

### Prompt

Custom Semgrep ruleset S1 replaces S0. Across **60 independently labeled fixtures**:

~~~text
S0: TP=18, FN=12, FP=4, TN=26
S1: TP=26, FN=4,  FP=11, TN=19

Production pilot:
  New high-impact TP confirmed: 2
  Additional raw alerts: 95
  Reviewer queue: 1 week of estimated manual work
  Parser/build status: complete
~~~

### Questions

1. Compute precision and recall for S0 and S1.
2. Where is S1 stronger, and where is it worse?
3. Should you **mass accept** the 95 new alerts to keep CI green?
4. What is a viable rollout strategy?
5. When must the two high-impact TPs be addressed?

### Answers

**1.** S0 precision = 18/(18+4) ≈ **81.8%**, recall = 18/(18+12) = **60%**. S1 precision = 26/(26+11) ≈ **70.3%**, recall = 26/(26+4) ≈ **86.7%**.

**2.** S1 **boosts recall** and cuts missed positives on the golden set while **lowering precision**, requiring more review. This alone isn't complete production validation; holdouts, runtime checks, and root-cause mapping remain necessary.

**3.** No. Mass accepting hides TPs, creates bogus baselines, and destroys audit trails.

**4.** Use **time-bound shadow/warn**, triage by severity/impact, add negative fixtures to prune FPs while keeping positive regressions, and enable enforce with approval once quality meets policy.

**5.** **Act immediately per risk policy** without waiting for enforce; assign service owners, impact ratings, SLAs, and remediation/mitigation.

## 34. Exercise 4 — Same Source, Two Causes Shifting the Quality Gate

### Prompt

A team uses SonarQube for security and maintainability. Within one week, they simultaneously:

- Switch New Code definition from **reference branch** to **previous version**.
- Upgrade the Quality Profile with new rules.
- Move a module to another folder and add an unreviewed exclusion.
- Observe the new-code gate flip from PASS to FAIL while **overall findings** drop.

### Questions

1. Can you claim every issue failing the gate was caused by the newest commit?
2. Why doesn't a drop in overall findings prove improvement?
3. Which three minimum change axes must be separated to debug?
4. Can you reset the baseline to today to make it PASS?
5. How should the operational verdict be documented?

### Answers

**1.** No. Changing the New Code definition shifts **which code counts as new**. New rules also surface pre-existing issues.

**2.** The excluded module dropped findings from overall counts. Verify **required scope** and exclude rules; never mark them fixed.

**3.** Separate **source/scope**, **rule/profile**, and **new-code baseline/gate definition** (plus analyzer version, scanner origin, and build context).

**4.** No. That conceals reports. Policy changes require owner approval, history, rationale, and verification.

**5.** Record **NOT_COMPARABLE/REVIEW_REQUIRED** for the current delta, restore intended scope, and run controlled comparisons. Retain unfixed backlog issues rather than closing them.

## 35. Common Mistakes When Re-Evaluating Baselines

| Mistake | Consequence | How to Avoid |
| --- | --- | --- |
| "Baseline = ignorable issues" | Real backlog forgotten | Separate comparison, finding baseline, and risk exceptions |
| Mixing scanner edits and code edits | Wrong attribution | Use R00/R01/R10/R11 where feasible |
| Comparing raw alert counts alone | Confuses duplicates/splits/merges | Root-cause matching and provenance |
| Matching only on file + line | Refactors make old issues look new | Symbol/source–sink/semantic review |
| Using CWE alone as unique key | Merges distinct flaws | Confidence-scored matching, human review |
| Upgrading query packs without negative fixtures | Widespread FP spikes | Golden/holdout suites |
| Checking only scanner-emitted alerts | Blind to FNs/TNs | Ground truth with positives and negatives |
| Treating parser/build errors as zero findings | False assurance | INCOMPLETE instead of zero |
| Excluding modules to cut alerts | Coverage loss | Scope checklists and approvals |
| Green scanner UI from old reports | CI ships unverified revisions | Track run IDs, commits, processing statuses |
| ZAP loses auth, alerts fall | Incomparable DAST runs | Valid-baseline / principal coverage |
| Active ZAP on prod for fast diffs | Data mutation / load outages | Staging, synthetic fixtures, rate/side-effect caps |
| Treating SAST paths as runtime exploits | Overclaiming evidence | Separate static findings from DAST evidence |
| Calling newly detected issues newly introduced | Blaming wrong PR/dev | Hold C0 fixed when changing scanners |
| Calling vanished alerts verified fixed | Real bugs linger | Source diff + regression + full scope |
| Mixing false positives and accepted risks | Hides unpatched weaknesses | Distinct authorized review statuses |
| Suppressing new rules blindly to keep CI green | Misses high-impact TPs | Time-bound shadow/warn and triage |
| Silent rebaselining | Audit trail lost | Immutable R0 and transition records |
| Reusing expired risk acceptances | Unapproved exposure | Expiries, owners, mandatory re-reviews |
| Treating PR diff-only as full coverage | Misses legacy debt and cross-file flows | PR checks + scheduled deep scans |
| Relying solely on exit code 0 | Misses dropped modules/artifacts | Check completeness before findings |
| Rolling back S1 and deleting S1's TPs | Exposes known risks | Preserve findings into backlog |
| Exporting raw HTTP/SARIF publicly | Leaks source/tokens/PII | RBAC, redaction, retention |
| Treating tool fingerprints as eternal IDs | Upgrades trigger alert churn | Semantic matching + human review |
| Ignoring scan runtime and reviewer load | Pipelines jam or triage stalls | Monitor cost and roll out in stages |

## 36. Re-Baseline Acceptance Checklist

**Definitions and Scope**

- [ ] Explicit baseline type identified: comparison, finding, new code, coverage, or risk.
- [ ] Trigger, owner, change goal, and impacted scope documented.
- [ ] R0 preserved immutably with matching provenance/source commit.
- [ ] R1 specifies tool/engine/version, rule pack/query suite/config.
- [ ] Required modules, languages, API operations, principals, and fixtures reconciled.
- [ ] Build/parser/auth/timeout/scan phase errors never treated as 0 findings.

**Comparison**

- [ ] Includes at least **same code vs new scanner** for major upgrades.
- [ ] Includes **same scanner vs changed code** for PR regression checks.
- [ ] Raw reports and versioned matching/fingerprint/dedup logic preserved.
- [ ] Classified persistent, newly introduced, newly detected, fixed, disappeared, reclassified, unknown.
- [ ] Cross-tool findings never merged solely by CWE/severity.
- [ ] Positive/negative/holdout tests executed with sample sizes and unknowns published.
- [ ] Precision/recall measured against real ground truth where feasible.
- [ ] Performance compared across equivalent scope without cheating via exclusions.

**Governance**

- [ ] High-impact findings from new scanners get owners/SLAs even in shadow mode.
- [ ] False positives carry reasoning and evidence; accepted risks carry approvers and expiries.
- [ ] Suppressions stay narrow without breaking regression coverage.
- [ ] Transition record captures decision, approver, rollout, and rollback plan.
- [ ] New Code definitions / quality gates never edited silently to hide blockers.
- [ ] Legacy backlogs preserved across baseline or toolchain changes.

**CI/CD, DAST, and Data Security**

- [ ] CI distinguishes PASS, BLOCK, INCOMPLETE, REVIEW_REQUIRED, and safety stops.
- [ ] Scanner statuses/reports/processing match exact run IDs/revisions.
- [ ] Staging DAST hits exact image/host/role/tenant with valid operations/fixtures/states.
- [ ] Active DAST runs solely within approved scope, budgets, and cleanup.
- [ ] Artifacts redacted with RBAC/retention and verified digests/signatures.
- [ ] Untrusted PR runners hold no privileged secrets or internal egress.
- [ ] Scheduled/deep scans monitor code and surfaces outside PR gates.

## Key Takeaways

**Re-evaluating baselines after major changes or scanner upgrades is a controlled comparison, never an alert-reset button.** Start by separating **comparison baselines, finding baselines, New Code, coverage, and risk exceptions**; then hold either source or detectors fixed so deltas remain attributable. A finding appearing after a rule bump may be **newly detected in legacy code**, while a vanishing alert may reflect **lost coverage** rather than a fix. Keep R0 immutable, run **parallel old/new comparisons when warranted**, inspect source/module/role/fixture coverage and scan health, verify semantic matching alongside TP/FP/FN metrics, and stage **shadow → warn → enforce** with clear owners, approvals, and rollbacks. CI/CD passes only when **mandatory checks complete and policy passes within the declared scope**. Pair Semgrep, CodeQL, and ZAP across source and runtime, while never equating **0 findings = absolute safety**.

## References

Official sources to verify behavior for your **exact version and edition**:

- [Semgrep — Add Semgrep to CI](https://semgrep.dev/docs/semgrep-ci/overview): CI setup, diff-aware scanning, blocking policies.
- [Semgrep — CLI reference](https://semgrep.dev/docs/cli-reference): `scan`/`ci`, baseline commits, outputs, exit statuses.
- [GitHub — Code scanning alerts](https://docs.github.com/en/code-security/concepts/code-scanning/code-scanning-alerts): branches, dataflow results, multiple analysis configs, stale alerts.
- [GitHub — Results are different than expected](https://docs.github.com/en/code-security/reference/code-scanning/troubleshoot-analysis-errors/results-different-than-expected): diagnosing default/advanced setups and outdated configurations.
- [SonarQube — Quality standards and new code](https://docs.sonarsource.com/sonarqube-server/user-guide/about-new-code): new-code definitions, rules/profiles, Quality Gates.
- [ZAP — Baseline Scan](https://www.zaproxy.org/docs/docker/baseline-scan/): spider + passive scanning, reports/exit codes.
- [ZAP — Automation Framework](https://www.zaproxy.org/docs/automate/automation-framework/): job orchestration, scan policies, reporting, automation.

**All commits, hostnames, run IDs, numbers, and risk records in this lesson are synthetic examples.** Real baseline decisions must rest on raw artifacts, authorized scope, protected real data, and service/security owner sign-off.
