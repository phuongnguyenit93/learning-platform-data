# Establishing a SAST Baseline for Repositories with Large Backlogs

## 1. The Practical Problem: Thousands of Alerts While Still Controlling New Code

When **Static Application Security Testing (SAST)** is first introduced into a system that has evolved for years, **Semgrep** or **CodeQL** can report hundreds to thousands of alerts. Among them are issues that need immediate fixing, long-standing bugs, false positives, dead code, unreachable paths, and cases lacking sufficient evidence. If the pipeline **blocks every pull request (PR) simply because the total alert count is greater than 0**, the development team may become unable to ship even when the PR is unrelated. If the team disables SAST or accepts all old alerts indefinitely, it loses the ability to catch critical new bugs.

A **SAST baseline** is a controlled reference point that separates **the set of known issues at a given source code state, scope, and rule configuration** from **findings that appear afterward**. It enables enforcing the principle of *not introducing new debt under policy* while executing a plan to remediate **existing security debt**.

For example, at commit `c0` of the `orders-api` repository, a full scan reports 240 occurrences. After review, 120 are classified as needing remediation, 65 need further verification, 40 are false positives with evidence, and 15 relate to code that no longer runs in production but has not yet been removed. A feature PR may not need to fix all 240 issues, but **it must not introduce new SQL Injection, XSS, BOLA, or blocking-level risks**. A baseline establishes this boundary **without turning the 240 findings into “safe”**.

In the **CI/CD Integration** chapter of the **DEVSECOPS_SAST_DAST** module, learners must connect results from **Semgrep, CodeQL, and OWASP ZAP**, read findings, verify false positives, choose remediation actions, and integrate checks into pipelines. This lesson focuses on **designing a SAST baseline**, how to compare in PRs, governing exceptions, preventing “false greens”, and executing a backlog reduction plan.

**Learning objectives:**

1. Distinguish **security debt baseline**, **diff baseline**, **finding occurrence**, **logical finding**, and **accepted risk**.
2. Choose a reference commit, scope, tool/rule versions, and reproducible metadata structure.
3. Design comparisons for **new/existing/fixed/reopened/newly detected/not assessed** while accounting for file, rule, and coverage changes.
4. Build a Semgrep/CodeQL scanning flow, store SARIF/JSON reports, and design a **PR security gate** that does not block pointlessly on legacy backlog yet does not miss new bugs.
5. Handle false positives, suppression, triage, ownership, SLAs, and a debt burndown roadmap.
6. Place SAST evidence in the proper relationship with DAST on deployed builds and regression verification in CI/CD.

## 2. Baseline Terminology to Master

| Term | Meaning | Common Mistake |
|---|---|---|
| **SAST finding occurrence** | One instance reported by a tool for a rule at a specific location/flow in a scan | Treating file line number as an immutable identity |
| **Logical finding** | One underlying issue that may have multiple occurrences/detection paths across scans | Merging every alert with the same rule name into one bug |
| **Backlog/security debt** | Remaining issues requiring review, remediation, or a risk decision | Treating all of them as false positives just because they are old |
| **Debt baseline** | A snapshot of findings and metadata at **an approved state** | Re-running and replacing the baseline with the current state |
| **Diff baseline** | Commit/tree used to compare PR source code against the base state | Equating it with the legacy debt inventory |
| **Newly introduced** | Issue actually created by the evaluated source/behavior change | Calling every new alert a new bug when the ruleset just changed |
| **Newly detected** | First time an alert is seen by the current tool/report | Assuming the code just changed caused the alert |
| **Existing** | Issue confirmed to exist since an earlier reference point under a valid comparison scope | Automatically exempting it from remediation forever |
| **Fixed/verified** | Root cause remediated and verified under policy | Alert disappearing because a file was excluded |
| **Not assessed/blocked** | Scan failed to inspect sufficient files, rules, build, or routes | Counting it as `PASS` or `fixed` |
| **Accepted risk** | Exception with approval, scope, expiration, and owner | Treating importing a finding into a baseline as risk acceptance |

**Two types of baselines must be distinguished:** a **known-debt snapshot** so not every PR is blocked, and a **comparison commit** to identify changes in a PR. Both may reference the same point initially, but they **serve different purposes** and evolve on different schedules.

## 3. Two Baselines: Known Debt and the PR Comparison Point

Suppose the main branch and PRs look like this:

```text
main:
 c0 ------ c1 ------ c2 ------ c3
  \                   \
   \-- p1 --- p2       \-- q1 --- q2   (two PRs at different times)

debt baseline: inventory snapshot at c0 (not auto-updated)
PR #1 diff base: merge-base(main, p2) when creating/evaluating PR #1
PR #2 diff base: merge-base(main, q2) when creating/evaluating PR #2
```

- **Debt baseline at `c0`** is an approved inventory. It records logical findings/occurrences, severity, triage, owner, tool/ruleset, scope, and report hashes.
- **PR diff base** is a source-tree comparison point in Git history. It answers *what does the PR change relative to the actual base state?*. As `main` advances, the merge-base can change; CI must record the exact SHA used for each scan.
- **The current state of `main`** must be scanned in full periodically to track the backlog, fix legacy bugs, detect issues that escaped PR gates, and adjust remediation plans.

If each day you automatically replace the debt baseline with the latest `main` results without checking whether new issues appeared, **every new bug that slips into `main` gets “laundered” into legacy debt the next day**. A baseline is only trustworthy when **governed as a historical decision**, not a file that is constantly overwritten.

## 4. Choosing a Strategy When Alert Counts Are Very Large

No single mode fits every organization. A practical strategy usually combines multiple layers:

| Layer | Purpose | Policy Example |
|---|---|---|
| **Critical exception handling** | Do not delay verified legacy bugs with severe impact | Escalate/temporarily mitigate/fix per SLA; may block release |
| **PR new-finding gate** | Do not add new blocking debt | Block new findings meeting confidence/severity thresholds after triage |
| **Touched-code review** | Prevent edits from worsening legacy risk | Review findings in touched code and related call paths |
| **Periodic full scan** | Detect out-of-diff issues and track backlog | Scan `main` with a versioned ruleset |
| **Debt burndown** | Reduce backlog by owner and priority | Group by root cause/asset/scope; execute a plan |
| **Rule migration audit** | Adopt new rules without confusing dashboards | Record `newly detected by rule change` separately |
| **Runtime verification** | Verify business logic bugs on deployed builds | API tests/OWASP ZAP on staging at the exact digest |

**Never conclude “existing = acceptable”.** A bug may have existed for years and suddenly become exploitable due to a new feature flag, an auth flow change, or new exploitation information. A baseline helps **coordinate work**, not waive security responsibility.

## 5. End-to-End Flow from First Scan to Gate

```mermaid
flowchart TD
    A["Inventory repository, scope, languages, tool versions"] --> B["Run full SAST on a clean reference commit"]
    B --> C["Store reports + provenance + scan manifest"]
    C --> D["Triage: dedupe, severity, owner, coverage"]
    D --> E["Approve time-bound debt baseline"]
    E --> F["PR: determine diff base and source SHA"]
    F --> G["Scan PR with managed ruleset"]
    G --> H["Compare new/existing + modified risk + rule changes"]
    H --> I{"Sufficient scan identity and coverage?"}
    I -- "No" --> X["BLOCKED / NEEDS_REVIEW"]
    I -- "Yes" --> J{"New blocking finding or urgent risk?"}
    J -- "Yes" --> K["FAIL or security review"]
    J -- "No" --> L["PASS under policy; backlog remains tracked"]
    E --> M["Scheduled full scan of main + debt burndown"]
    M --> N["Update finding states; do not blindly overwrite baseline"]
```

Key point at step `I`: **a scanner that fails to run, has a broken ruleset, scans only a subset, or compares the wrong commit cannot be treated as having no new findings**. The outcome must be marked `BLOCKED/INCOMPLETE`, rather than producing a “false green” from empty output.

## 6. Inventory Before Establishing a Baseline: Know What You Are Scanning

A reliable baseline starts with an inventory:

1. Repositories/monorepos, modules/services, source directories, languages, and generated code.
2. Main branch and maintained release branches; source SHA and working tree state.
3. Backend code, frontend code, infrastructure/config, and shared libraries covered by policy.
4. Actual build methods, dependency lockfiles, submodules, build profiles, and feature flags.
5. Tools and query/rule packs to use: **Semgrep, CodeQL**, custom rules, analyzer versions.
6. File categories to exclude with justification: vendored dependencies, generated artifacts, synthetic fixtures; **never exclude simply because of high alert counts**.
7. Required coverage: paths/files/queries, languages, dataflow, and business-critical modules.
8. Ownership by service/team; data/account classification policy and remediation deadlines.

### 6.1. Do Not Treat “Full Scan” as Self-Evident

A job named `full-sast` can still scan only JavaScript, skip a Java directory, or fail to complete a CodeQL database. Baseline reporting must record **what was actually scanned**, what was not scanned, and why. Modules lacking coverage are **NOT_ASSESSED**, not “0 vulnerabilities”.

| Component | Scanned? | Evidence | If Missing |
|---|---|---|---|
| `services/orders-api` Java | Yes | Source SHA, CodeQL DB/build record, Semgrep scan | Open blocker if critical service |
| `web/customer-ui` TypeScript | Yes | Frontend ruleset, scan manifest | Add DOM/XSS coverage |
| `services/billing` Java | No | Database build failed | `BLOCKED`, do not treat as clean |
| `infra/gateway` Config | Partial | IaC/middleware rules review | Clearly record out-of-model config |
| Vendored source | Excluded with reason | Exclusion policy, separate dependency scan if applicable | Do not mix with first-party code |

## 7. Choosing the Reference Commit and Freezing Input Data

The initial debt baseline should come from **a full commit SHA on the confirmed main branch**, scanned from a clean checkout with policy-pinned tools and rulesets. Never use mutable names like `main` or `latest` as an immutable identity.

```bash
# Run in a CI-controlled checkout.
git rev-parse HEAD
git status --porcelain
git log -1 --format='%H %cI %s'
```

If there are uncommitted changes, `HEAD` does not fully describe the source read by the scanner. A dirty state may be recorded for internal experimentation, but **never use that scan as a release baseline** when bytes cannot be reproduced.

### 7.1. Record Enough Metadata to Reproduce

| Field | Example |
|---|---|
| `source_commit` | Full SHA, not moving `HEAD` |
| `source_tree_state` | `clean` |
| `repo/module` | `orders-api/services/orders` |
| `tool_version` | Actual Semgrep/CodeQL version recorded by CI |
| `ruleset_ref` | Git SHA of ruleset or package/digest |
| `query_pack_version` | Pinned CodeQL packs/queries |
| `scope_revision` | Versioned include/exclude list |
| `scan_started/ended` | Explicit ISO-8601 with timezone |
| `scan_result` | completed/partial/failed, not just exit code |
| `report_sha256` | Hash of stored report bytes |
| `coverage_report` | Files, modules, queries, and unassessed parts |
| `baseline_owner` | Approving security/platform/service owner |
| `approval/expires_at` | Approval record, review-by timestamp |

### 7.2. The Baseline Must Be an Auditable Version

Record a **baseline ID** independent of file paths. When replacing a baseline, create the next revision and retain history; never mutate an old snapshot to the point that the original issues are lost. Baseline reports can be stored in a restricted-access artifact store with hashes and provenance, without exposing all source snippets or sample secret data publicly.

## 8. Example Initial Baseline Model

An internal YAML record describing a snapshot—**not Semgrep/CodeQL syntax**:

```yaml
baseline_id: sast-debt-2026-01
service: DEVSECOPS_SAST_DAST
repository: git.example.test/training/orders-api
source_commit: "<BASELINE_FULL_COMMIT_SHA>"
source_tree: clean
scope_revision: sast-scope-04
toolchain:
  semgrep_version: "<PINNED_SEMGREP_VERSION>"
  codeql_version: "<PINNED_CODEQL_VERSION>"
  semgrep_ruleset_revision: security-rules-18
  codeql_query_pack: java-security-pack-pinned
scan:
  run_id: sast-full-1001
  state: completed
  report_refs:
    - "reports/semgrep-full-1001.json"
    - "reports/codeql-full-1001.sarif"
  report_sha256:
    semgrep: "<SHA256_SEMGREP_REPORT>"
    codeql: "<SHA256_CODEQL_REPORT>"
coverage:
  included_modules:
    - services/orders-api
    - web/customer-ui
  excluded_with_reason:
    - path: vendor/generated
      reason: "generated dependency; tracked separately"
  unassessed_modules: []
review:
  owner: appsec-team
  approved_by: security-policy-owner
  approved_at: "2026-12-01T09:00:00Z"
  review_by: "2027-01-31"
```

**Do not confuse sample metadata with executed actions.** Hostnames, IDs, timestamps, and hashes are placeholders/fixtures. In a real project, the manifest must be generated by CI from verifiable sources and approved via owner workflows; never allow a PR to alter `approved_by` or exclusion lists to bypass a gate.

## 9. Finding Model: Occurrence, Logical Finding, and Triage Decision

One scan can report multiple occurrences for a single root cause or the same bug across versions. Separate:

```text
scan_run_id: full-sast-1001
occurrence_id: semgrep-1001-00072
logical_finding_id: SEC-417
rule_id: java-review-sql-concat
path: src/main/java/example/OrderRepository.java
symbol: OrderRepository.searchByReference
line: 87
confidence: NEEDS_REVIEW
triage_state: OPEN
owner: orders-service-team
```

An **occurrence ID** may only be stable within a single report; a **logical finding ID** is the issue tracked across scans and fixes. Line `87` can become `112` after a refactor; never treat line number as the sole fingerprint.

### 9.1. States to Record for Each Legacy Finding

| State | Meaning | Permanently Exempt from Gates? |
|---|---|---|
| `CONFIRMED` | Issue has technical evidence | No; must still have SLA/risk decision |
| `NEEDS_REVIEW` | Insufficient evidence to conclude | No; has owner and verification deadline |
| `FALSE_POSITIVE` | Rule assumption proven inapplicable | Can be suppressed with scope and expiration |
| `ACCEPTED_RISK` | Authorized owner approved a specific exception | Only within approved scope and expiration |
| `FIX_IN_SOURCE` | Fixed in a commit but not yet sufficiently retested | Not considered fixed at runtime |
| `FIXED_VERIFIED` | Fixed and verified per policy | Can be closed while retaining history |
| `BLOCKED` | Insufficient environment/build/coverage to verify | Does not count toward `PASS` |
| `NOT_ASSESSED` | Outside current scan scope | Not considered fixed |

**Do not automatically assign `ACCEPTED_RISK` to every occurrence upon baseline import.** A baseline records initial state, not a risk approval document for every bug.

## 10. Fingerprints: Recognizing the Same Issue Across Scans

Comparing by `ruleId + file + line` is easy to implement but very brittle. A moved or reformatted code block will look like a new bug even though the root cause has not changed. Conversely, the same rule in the same file can catch **two independent data flows**.

| Signal | Usefulness | Limitation |
|---|---|---|
| **Tool-provided fingerprint** | Can stay stable across some line changes | Algorithm/values change across tool/versions |
| **Rule/query ID** | Identifies pattern category reported | Same rule can catch multiple bugs |
| **Normalized path + symbol** | Distinguishes functions/classes, supports rename mapping | Major refactors can change symbols |
| **Code context / snippet hash** | Distinguishes nearby occurrences | Formatting/renames/literals can alter the hash |
| **Source–sink pair** | Important for taint/dataflow | One sink may have multiple sources; traces can shift |
| **Repository/module** | Reduces incorrect merging in monorepos | Same file paths across services |
| **Manual logical link** | Preserves history across reviewed refactors | Requires audit and owner |

### 10.1. Do Not Invent a Fingerprint and Treat It as Ground Truth

With Semgrep/CodeQL, prefer **tool-provided fingerprints** in version-pinned output; still, inspect each algorithm and its scope of validity. For example, SARIF includes `partialFingerprints` or `fingerprints` when supported by the producer; identical keys are not guaranteed across every scan.

When fingerprints do not match, place the finding into a **matching review** queue using Git diff, rename detection, symbols, and source–sink context. Automation should only assert `FIXED` when there is evidence the code path was fully evaluated, not simply because a matched ID disappeared.

## 11. Classifying Changes Between Baseline and Current Scan

Suppose there are two scans `B` (baseline) and `C` (current) with a sufficiently equivalent ruleset and scope:

| Result | What Must Be Proven | Proposed State |
|---|---|---|
| In B, in C, same issue | Tool fingerprint + review as needed | `EXISTING` |
| Not in B, in C, code change caused bug | Trace/commit or confirming test | `NEWLY_INTRODUCED` |
| Not in B, in C, ruleset newly added | Present in old code but rule had not run | `NEWLY_DETECTED` |
| In B, not in C, code fixed and scan sufficient | Fix review + coverage + tests | `FIXED_CANDIDATE` → verify |
| In B, not in C, file excluded | Scope narrowed or scanner failed | `NOT_ASSESSED` |
| In B, not in C, query pack changed semantics | No longer matches, reason unclear | `NEEDS_REVIEW` |
| In B, in C, severity/impact rose due to new exposed route | Same root cause, risk changed | `EXISTING_BUT_ESCALATED` |
| In B, in C, fix reverted after closing | Evidence of recurrence | `REOPENED` |

### 11.1. “Newly Detected” Does Not Mean “Newly Introduced”

When improving ruleset quality, you **should want to detect more issues**, even when code has not changed. If a baseline had 100 findings and a new ruleset detects 50 more in old code, the increase to 150 **does not prove** the development team created 50 new bugs.

On the other hand, do not discard all 50 new alerts as “due to rule upgrade”. They still require triage; some may be critical long-standing vulnerabilities that the tool previously could not see.

## 12. Semgrep: Full Scan and Diff-Aware Scan Serve Different Goals

**Semgrep** supports scanning by rule configuration and exporting JSON/SARIF. In some versions/execution modes, the CLI supports comparing against a baseline commit to focus on new findings. You must pin the version and verify the actual behavior of this mode in CI; **do not assume identical options or semantics across all versions or Semgrep App workflows**.

### 12.1. Full Scan for Debt Inventory

```bash
# Reference command, run in a clean checkout of the baseline commit.
semgrep scan --config rules/security.yml \
  --json --output semgrep-baseline.json .
```

Re-scan on the current commit:

```bash
semgrep scan --config rules/security.yml \
  --json --output semgrep-current.json .
```

Both reports must carry **source SHA, Semgrep version, config digest, exclusions, and scan status**. Do not compare raw alert totals when `rules/security.yml` or scope changed without annotation.

### 12.2. Illustrative Diff Scan

```bash
# Example using a Semgrep CLI version supporting --baseline-commit.
# <MERGE_BASE_SHA> must be a real commit with sufficient Git history.
semgrep scan --config rules/security.yml \
  --baseline-commit <MERGE_BASE_SHA> \
  --json --output semgrep-pr-diff.json .
```

**Important notes:**

- Diff-aware Semgrep aims to identify new findings related to the diff; **it does not replace a full scan** for measuring the total backlog.
- The baseline commit must exist in the Git checkout; shallow clones missing history can produce wrong scans or fail to run.
- Changes in rules/config, libraries, or semantics can make detection differ from simple line comparison; **do not equate “diff scan 0 findings” with “zero security regressions”**.
- When a PR adds a call to a legacy buggy function, even if the function body did not change, exploitability may change; security review, integration tests, and a full scan of the relevant area are required.
- Scanner exit status/output can be affected by flags/config policy; CI must distinguish **scanner failure** from **security findings**, never turning both into `PASS`.

### 12.3. Semgrep Finding ID and Location

In Semgrep results, rule ID, path, start/end location, message, severity, and version-dependent fingerprint/extra fields can aid correlation. Never automatically use `path:line` as a unique key. If code is refactored or converted from Java to Kotlin, **re-triage** by source–sink rather than letting legacy debt vanish from dashboards without explanation.

## 13. CodeQL: SARIF-Based Baselines and Database Tracing

**CodeQL** can build a database from source/build, run query suites, and output **SARIF**. For compiled languages like Java, results depend on whether the database includes **the actual built code** and whether queries support the framework/libraries. A database missing modules must not be treated as “clean”.

Example analysis command once a valid database has been built:

```bash
# CLI example; suite/pack paths must exist in the pinned CI environment.
codeql database analyze ./codeql-db \
  ./queries/security.qls \
  --format=sarif-latest \
  --output=codeql-current.sarif
```

**CodeQL SARIF is not itself a “baseline debt ledger”.** You can use result rule IDs, locations, code flows, and fingerprints to compare against previous reports. Alert-tracking features of a code-scanning platform can help, but you must understand the **branch, merge, fingerprint, and dismissal rules** of the system in use.

### 13.1. Distinguish the SARIF Producer from the Baseline Comparison System

- CodeQL produces **analysis results**; it does not decide business risk or approved legacy debt on its own.
- SARIF can carry `baselineState` in its data model; **do not assume every producer populates this property or that it reflects your internal baseline**.
- If a system imports SARIF and compares automatically, outcomes depend on how fingerprint/rule metadata and branch state are processed.
- With CodeQL dataflow, a finding's lines or path can shift after refactoring while the flow remains risky; semantic review is required.

## 14. SARIF: Structure Used to Link Results Across Scans

SARIF is a JSON-based static analysis results exchange format. A condensed illustrative report:

```json
{
  "version": "2.1.0",
  "runs": [
    {
      "tool": {
        "driver": {
          "name": "ExampleSAST",
          "version": "PINNED_VERSION",
          "rules": [
            {"id": "review-sql-concat"}
          ]
        }
      },
      "results": [
        {
          "ruleId": "review-sql-concat",
          "level": "warning",
          "message": {"text": "Review untrusted input in SQL text."},
          "locations": [
            {
              "physicalLocation": {
                "artifactLocation": {
                  "uri": "services/orders/src/OrderRepository.java"
                },
                "region": {"startLine": 87}
              }
            }
          ],
          "partialFingerprints": {
            "exampleFingerprint": "synthetic-fp-417"
          }
        }
      ]
    }
  ]
}
```

This is **educational sample data**, not an actual Semgrep or CodeQL report. An import pipeline must validate the SARIF schema and actual fields emitted by the tool, and store the full source SHA, ruleset/config version, and `report_sha256` in an **accompanying scan manifest** if the report lacks full provenance.

### 14.1. Do Not Score Using `baselineState` Without a Trusted Source

If a SARIF report lacks `baselineState`, do not auto-fill `unchanged` for every result. If another system fills `new`, it may be using a **separate branch baseline** that does not match the approved debt snapshot. Explicitly record **which scan runs, commits, and rulesets are being compared**.

## 15. Illustrative Dataset: 240-Alert Baseline, PR Adds Three Scenarios

Suppose snapshot `B0` at `commit-c0` has:

| Category | Occurrences | Initial Triage |
|---|---:|---|
| SQL concatenation | 40 | Includes urgent fixes and review-only cases |
| DOM/HTML sinks | 55 | Needs distinction between HTML injection and XSS |
| Missing authorization patterns | 65 | Needs policy/owner/tenant testing |
| Unsafe configuration/secret handling | 50 | Multiple distinct risk classes |
| Miscellaneous review rules | 30 | Includes false positives and insufficient-data findings |
| **Total** | **240** | **Not 240 verified vulnerabilities** |

On PR `p1`, the current report has 241 occurrences, yet the matcher finds:

- **B1:** a new SQL sink receives input from a public route → potentially `NEWLY_INTRODUCED`.
- **B2:** an old `innerHTML` shifts from line 30 to line 90 due to formatting → `EXISTING` if same flow.
- **B3:** a new XSS rule was added and flags unchanged code → `NEWLY_DETECTED`, requiring triage outside PR counting.
- **B4:** an old SQL finding disappears because the file was added to exclusions → `NOT_ASSESSED`, not fixed.
- **B5:** an old dangerous function gets a new caller from a regular-user route → root cause may be old, yet **exposure/risk just increased**.

You cannot draw conclusions from `241 - 240 = 1`; **these states can occur simultaneously**, and total occurrences do not map one-to-one to logical findings.

### 15.1. Decision Diagram: Do Not Guess from Alert Counts

```mermaid
flowchart TD
    A["An occurrence in the current scan"] --> B{"Scan complete, sufficient scope and provenance?"}
    B -- "No" --> X["BLOCKED / NOT_ASSESSED"]
    B -- "Yes" --> C{"Ruleset and model compatible with baseline?"}
    C -- "No" --> M["NEWLY_DETECTED candidate / rule migration review"]
    C -- "Yes" --> D{"Matches old fingerprint + source/sink?"}
    D -- "Yes" --> E["EXISTING; check new reachability"]
    D -- "No" --> F{"New code path caused by PR?"}
    F -- "Yes" --> G["NEWLY_INTRODUCED candidate + security gate"]
    F -- "No/unclear" --> H["NEEDS_REVIEW: rename, refactor, coverage"]
    E --> I{"Exposure, privilege, or impact increased?"}
    I -- "Yes" --> J["EXISTING_BUT_ESCALATED"]
    I -- "No" --> K["Keep debt owner/SLA and track"]
```

**This diagram is only for pre-triage candidate classification.** Final conclusions still require code context, rule pack changes, actor/tenant data, and organizational policy; never automatically allow baseline edits when reaching the `NEEDS_REVIEW` branch.

## 16. Baseline Comparison Pseudocode: Knowing Where Simplifications Break

A naive fingerprint-based comparison algorithm:

```python
# Pseudocode - insufficient for renames, taint traces, and rule upgrades.
def provisional_diff(baseline_results, current_results):
    def key(result):
        return (
            result["tool"],
            result["ruleId"],
            result["fingerprint"],
        )

    old = {key(item): item for item in baseline_results}
    new = {key(item): item for item in current_results}

    existing_keys = old.keys() & new.keys()
    new_keys = new.keys() - old.keys()
    missing_keys = old.keys() - new.keys()

    return {
        "matched_existing": [new[k] for k in existing_keys],
        "new_candidates": [new[k] for k in new_keys],
        "missing_candidates": [old[k] for k in missing_keys],
    }
```

**Limitations to state explicitly:**

1. Not every result has a stable fingerprint; duplicate fingerprints can cause **dictionary collisions** and merge wrongly.
2. A new result does not prove **newly introduced**: it may stem from rule/version/coverage or symbol mapping changes.
3. A “missing” result does not prove **fixed**: it may stem from exclusions or a failed scan.
4. Multiple occurrences of the same logical finding must be preserved individually so none are lost.
5. You must review **modified hot paths**, source–sink flows, rule changes, and baseline approvals.

Therefore, output from this function is only a **candidate list**, not an automated security verdict.

### 16.1. Production Algorithms Must Check Preconditions Before Comparing

```text
preflight:
  sourceSHA(base) and sourceSHA(current) are real
  tool/ruleset/query-pack versions are comparable
  module/language/file coverage is sufficient and exclusions are recorded
  report hashes match, scan completed, no timeout
  pipeline did not run from an untrusted checkout with elevated privileges

then:
  match tool fingerprints + rule + path/symbol + source/sink
  classify exact matches, candidates, rule-change discoveries
  review unchanged-code new exposure and touched sensitive paths
  apply approved policy gates

else:
  BLOCKED or NEEDS_REVIEW, do not record PASS
```

## 17. Security Gate: What Limits Apply to “Do Not Add New Debt”?

An illustrative policy:

| Finding | PR Gate | Rationale |
|---|---|---|
| **New, Critical/High, sufficient confidence and valid scope** | `FAIL` or security review blocking merge per policy | Do not add critical vulnerabilities |
| **New, Medium** | Review in PR; block or SLA per policy | Prevent new debt while avoiding false-positive bottlenecks |
| **New, Low/informational** | Record alert, owner, appropriate deadline | Do not ignore, though not necessarily blocking |
| **Existing and unfixed** | Does not auto-block every PR; stays on debt plan | Legacy debt already inventoried |
| **Existing Critical with exploitation evidence** | May still block release/escalate | Baseline does not grant automatic immunity |
| **Old finding where new code increases exposure** | Re-review, may block | Risk just changed despite old root cause |
| **False positive with valid decision** | Suppress with scope and expiration | Do not force teams to fix non-bugs |
| **Rule migration: newly detected** | Put in separate triage queue; emergency gate if severe | Do not misattribute bugs to the PR |
| **Scan failed / missing scope** | `BLOCKED` | Never legitimize empty output |
| **Expired accepted risk** | Reopen/review | Exceptions are not valid forever |

**Never use “severity ≤ Low” as a blanket ignore rule.** Sometimes a Low rule hits a sensitive asset and is misclassified out of context. Gates must have an audited review/override path rather than relying solely on a scanner-assigned severity field.

### 17.1. Distinguish Technical Gates from Release Decisions

A PR gate may allow merging a change that adds no new debt, while a release gate may still block **because of a verified severe legacy finding**, an incident, missing authorization tests, or a mandatory policy. These are two different decisions. Never treat `PR SAST PASS` as `production release safe`.

## 18. The “Touched Code” Rule and Incremental Improvement

A complementary strategy requires **evaluating legacy findings when nearby code is modified**. The goal is to burn down debt over time while avoiding overly blunt rules:

| Policy | Advantage | Risk |
|---|---|---|
| Block only findings introduced by the PR | Minimal bottleneck | Legacy bugs persist; new code increases reachability |
| “Boy scout”: fix old finding when touching the function | Gradual debt reduction | Small PRs turn into large risky refactors |
| Review old findings in modified modules | Opportunity for reassessment | Requires owner/triage; should not force fixing every Low |
| Block on every finding in a touched file | Very simple to implement | A comment edit can be blocked by hundreds of old bugs |
| Rule-based hotspot policy | Focuses on auth, payment, deserialization | Must manage hotspots and audit exceptions |

**Design recommendation:** apply **risk-based mandatory review** for auth, data access, payment, deserialization, and sensitive sinks; avoid mechanically enforcing “touch one line = fix every issue in the file”. If a PR adds a call path into a dangerous legacy function, check **new reachability** even if the SAST diff flags nothing inside the function's lines.

## 19. Backlog Debt Must Have Owners, Priorities, and Deadlines

An unowned backlog is just an **alert list**. Each notable logical finding should be linked to:

| Field | Required Content |
|---|---|
| `finding_id` | ID traceable across scans |
| `owner/team` | Team responsible for verification/remediation |
| `asset/service` | Affected system, data, and workflow |
| `root_cause` | SQL sink, auth guard, unsafe DOM sink... |
| `technical_severity` | Scoring method/version, not just a label |
| `business_impact` | Data/accounts/business operations and blast radius |
| `exploitability/preconditions` | Role, exposure, routes, and guards |
| `confidence` | Observed/plausible/unknown, with evidence |
| `decision` | Confirmed, false positive, needs review, accepted risk... |
| `due_date` | SLA per policy and risk level |
| `evidence/last_seen` | Commit, ruleset, scan run, and retest |
| `exception_expiry` | If an exception exists, it must expire |

### 19.1. Prioritize Fixes by Root Cause and Asset

A finding repeated across 50 endpoints due to a shared mapper can be resolved by **one policy change at the service layer**, more effectively than patching each alert individually. However, when grouping logical findings, preserve occurrences and test coverage so you know **which paths have actually been fixed**.

## 20. Suppression Is Not a Baseline

Some tools support suppressing or ignoring findings. This is useful for reviewed false positives, but **it is not the default mechanism for handling a large backlog**.

Example of an inline code comment:

```javascript
// Illustrative example: a comment disabling a rule can silence the scanner.
// nosemgrep: javascript.lang.security.audit.unsafe-innerhtml
element.innerHTML = userInput;
```

**This hides the alert; it is not a fix.** If `userInput` is not properly handled for its context, the risk remains. Never auto-generate thousands of `nosemgrep` comments or create a repo-wide exclusion just to turn CI green.

### 20.1. When Suppression Can Be Valid

A verified false positive can be recorded as:

```yaml
# Internal triage record - not tool ignore syntax.
logical_finding_id: SEC-417
decision: FALSE_POSITIVE
rule_id: review-dom-sink
scope:
  module: web/customer-ui
  symbol: StaticHelpRenderer.render
reason: Source is a server-controlled HTML constant and has been reviewed.
reviewed_commit: "<REVIEWED_COMMIT_SHA>"
evidence:
  - "source-flow-review"
  - "browser-rendering-test"
reviewer: appsec-reviewer
expires_on: "2027-02-28"
reopen_if:
  - source_becomes_user_controlled
  - renderer_changed
  - ruleset_updated
```

All values are illustrative data. A decision applies only to the **reviewed scope, rationale, and conditions**, and does not automatically extend to every `innerHTML` or future source change. `ACCEPTED_RISK` for a real bug requires a **separate approval workflow**, never equated with a false positive.

## 21. Updating a Baseline: An Approved Action, Not a Reset Button

Valid reasons to create a **new baseline revision** include:

1. Completing triage of a legacy finding batch, verifying fixes, and closing remediated debt.
2. Updating rulesets/query packs and needing to separate newly detected findings.
3. Changing module scope after repository restructuring, with migration mapping and coverage review.
4. Merging multiple debt snapshots after service transfers while preserving trace history.
5. Adjusting accepted-risk/suppressions per approvals and expirations.

### 21.1. Checklist When Updating

- The new report is complete; tool/ruleset/scope/commit and hashes are verified.
- A **diff of logical findings** against the old snapshot exists.
- **New candidates** are not silently absorbed into old debt without triage.
- **Missing candidates** are not auto-marked `FIXED` when files are removed from the scan.
- Changes to severity, owner, or exceptions have an audit trail.
- Security policy owner review/approval is recorded as required.
- Old snapshots are retained for comparison and auditing.

**Prevent baseline laundering:** if a bot auto-updates the baseline on every merge, a critical bug that slipped into `main` becomes “existing” without anyone reviewing it. Separate **routine `main` scanning** from **debt baseline approval**.

## 22. Upgrading Rulesets: Distinguish Detection Improvements from Regressions

A Semgrep rule pack or CodeQL query upgrade can cause:

- Finding counts to rise due to **newly modeled sources/sinks**.
- Finding counts to drop as rules are refined or IDs renamed.
- Dataflow traces to shift as the analyzer updates framework support.
- Severity/confidence to change per ruleset metadata.

### 22.1. “Dual Run” Is a Safe Transition Practice

For a short controlled window:

1. Scan the **same commit and scope** with rulesets `R-old` and `R-new`.
2. Compare outputs and identify findings **caused by new rule coverage**.
3. Triage blocking-level discoveries without waiting until the new rules enter the PR gate.
4. Approve policy migration and update matchers/rule ID mappings.
5. Switch the gate to `R-new`, annotating the change milestone so trend charts are not misread.

Do not directly use an `R-old` baseline and `R-new` current scan to conclude that findings in unchanged code were **newly introduced**.

## 23. Managing PR Branches, Merge-Base, and Source Identity

PR CI may run against:

| Checkout Type | What Is Actually Scanned | Must Record |
|---|---|---|
| PR head | Latest commit on the PR branch | `head_sha`, target/base SHA |
| Synthetic merge commit | Temporary merge between PR and base | `merge_commit_sha`, head/base SHA and source tree |
| `main` after merge | Commit actually integrated | Main SHA built |

**A PR may scan the head SHA and release a different synthetic merge.** If a gate pulls a report from one tree while release builds another, verify how they connect. For compiled code, changes on the base branch can affect SAST dataflow paths.

```bash
# Illustrative merge-base lookup in a checkout with full Git history.
git merge-base <BASE_SHA> <PR_HEAD_SHA>
```

Do not run `git merge-base` on shallow history missing commits and blindly accept its output. When CI **cannot determine the exact diff base**, report `BLOCKED` or run a full scan + review per policy rather than concluding the PR has no new issues.

## 24. Secure CI/CD: Scanner Exit Codes, Artifacts, and Secrets

An anti-pattern that easily creates “false greens”:

```bash
# DO NOT DO THIS: all scanner errors are hidden.
semgrep scan --config rules/security.yml . || true
```

When the scanner crashes, lacks a config file, or loses permission to fetch rules, this command still makes the shell step return success. **Never use `|| true` just to keep CI green.** If you want to allow certain findings without blocking the job, **separate scan execution from the policy gate**: the scan must finish, the report must be valid, and coverage must be met; the policy engine then decides whether findings block.

### 24.1. Distinguish Three States

| State | Symptoms | Handling |
|---|---|---|
| **Scan succeeded, findings present** | Valid report, rules ran over full scope | Send findings to matcher/triage/gate |
| **Scan succeeded, no findings in scope** | Valid report, proper coverage | No findings within that evaluated scope |
| **Scan failed/incomplete** | Config error, missing DB build, timeout, wrong checkout | `BLOCKED`, never mark “0 findings” |

### 24.2. Safety with PRs from Untrusted Branches

- Never run arbitrary PR code with **production credentials** or write access to the approved baseline.
- Store sensitive data such as Semgrep Code/SCM tokens, query pack access, and registry credentials in a secrets manager; grant **least privilege**.
- Separate **untrusted PR scanning** from **baseline approval/updates** into distinct workflows and permissions.
- SARIF artifacts can contain source snippets, file paths, and finding details; enforce retention/access controls and redact secrets.
- Pin tool/action versions and verify rule sources; never let a PR modify policy config to weaken a gate without review.
- On shared CI runners, isolate environments and never run active DAST against production without approval.

## 25. Pipeline Model: PR Gate and Debt Reduction Running in Parallel

```mermaid
flowchart TD
    A["Pull request checkout exact SHA"] --> B["SAST Semgrep + CodeQL"]
    B --> C["Scan integrity + coverage + ruleset check"]
    C --> D{"Scan complete and baseline-comparable?"}
    D -- "No" --> X["BLOCKED / rule-migration review"]
    D -- "Yes" --> E["Fingerprint matching + diff review"]
    E --> F["New / existing / newly detected / escalated"]
    F --> G{"New blocking finding?"}
    G -- "Yes" --> H["FAIL + triage ticket"]
    G -- "No" --> I["PASS PR per policy"]
    J["Scheduled full scan main"] --> K["Debt inventory + SLA + owner"]
    K --> L["Triage fixes/suppressions/expiry"]
    L --> M["Approved baseline revisions"]
    M --> E
    I --> N["Build artifact + staging deploy"]
    N --> O["DAST/API regression for risky paths"]
    O --> P["Separate release gate with runtime evidence"]
```

**A PR gate itself is not meant to replace DAST.** CodeQL may flag a BOLA-related path or Semgrep a risky handler, but owner/tenant permissions, browser behavior, and business impact must be verified via API/DAST on **the actual running application**.

## 26. YAML Pseudocode for a Baseline-Aware Pipeline

The snippet below describes a **job contract**, **not a ready-to-run configuration** for GitHub Actions, GitLab, Jenkins, or another platform:

```yaml
workflow: sast-baseline-and-pr-gate
stages:
  - name: checkout
    require_exact_sha: true
    require_clean_tree: true
    outputs: [source_sha, target_sha, diff_base_sha]
  - name: sast
    tools: [Semgrep, CodeQL]
    ruleset: pinned-and-approved
    outputs: [reports, tool_versions, scope, coverage, scan_status]
  - name: import_and_validate
    checks:
      - report_schema_valid
      - report_checksum_recorded
      - expected_modules_scanned
      - ruleset_compatible_with_baseline
      - no_scanner_timeout_or_failed_database
  - name: classify
    inputs: [approved_debt_baseline, pr_scan, source_diff]
    outputs:
      - matched_existing
      - candidate_new
      - newly_detected_rule_changes
      - escalated_existing
      - needs_manual_matching
  - name: pr_security_gate
    policy: security-policy-rev-12
    fail_on: confirmed_new_blocking_findings
    block_on: incomplete_scan_or_identity_mismatch
    review_on: ambiguous_matching_or_newly_detected_critical
  - name: publish
    artifacts: [sanitized_report, decision, scan_manifest]
    redact_secrets: true
```

A real system must implement the matcher script, gate controller, token permissions, source checkout, and tool exit handling. **Do not just write `fail_on` in YAML and assume enforcement exists.** Baseline approvals must only be modified from an authorized channel, never from a PR-supplied artifact.

## 27. Work Allocation: Initial Triage Wave and Burndown Roadmap

When starting with hundreds of findings, proceed in waves:

**Wave 1 — Triage high-signal risks.** Find cases risking data exposure, account takeover, still-valid hard-coded secrets, SQL Injection from external input, and authz bypasses. Identify bugs needing containment/fixes per SLA; do not wait for the entire backlog to be classified.

**Wave 2 — Group root causes.** Cluster findings sharing the same mapper, query helper, renderer, or authorization service. Verify they truly share a root cause; one fix in a shared library can eliminate many occurrences.

**Wave 3 — Assign owners.** Each service/team gets its list, priorities, fix expectations, and retest capability. False positives get evidence and review dates; unknowns remain `NEEDS_REVIEW`.

**Wave 4 — Operationalize the PR gate.** Choose a reasonable starting threshold while keeping escalation paths for blocking bugs and scanner failures. Record time-bound exceptions instead of disabling the gate.

**Wave 5 — Continuous improvement.** Run periodic full scans, upgrade rules cleanly, burn down backlog by owner, verify fixes, and track reopen rates and coverage gaps.

### 27.1. Debt Burndown Is Not Deleting CSV Rows

A finding is marked fixed only when **the root cause is fixed and verified by tests under policy**. Never count a finding as “reduced” if a file was excluded or a rule disabled. Track **reclassified** findings separately to distinguish triage progress from code improvements.

## 28. Metrics and Dashboards That Do Not Mislead

| Metric | Meaning | Pitfall |
|---|---|---|
| **Verified outstanding logical findings** | Remaining debt after dedup/triage | Do not equate with raw occurrence count |
| **New findings per PR** | Signal of PRs introducing risk within scope | Noisy when ruleset/coverage changes |
| **Newly detected by rule upgrade** | New detection capability | Do not blame developers for “introducing” them |
| **Confirmed critical overdue** | Critical bugs past remediation deadline | Must not be hidden by the baseline |
| **Median/percentile remediation time** | Speed of fixing verified debt | Separate fix in source from verified in runtime |
| **False-positive rate by rule** | Rule quality | Do not count dismissals lacking evidence |
| **Scan coverage by module/language** | Code actually scanned | `0 alerts` in an unscanned module is not clean |
| **Incomplete/blocked scans** | Runs where pipeline produced no valid evidence | Never count as success |
| **Rule/scope revision changes** | Milestones to annotate on charts | Do not compare raw counts across incomparable milestones |
| **Reopened findings** | Indicator of regression or broken matcher | Review fingerprint and root cause |

Do not simply chart “remaining findings dropped from 240 to 20” if 200 alerts disappeared because a directory was excluded. A meaningful dashboard lets readers cross-check **source revision, ruleset revision, scope, and triage state**.

### 28.1. Example Trend Interpretation

| Period | Raw alerts | Verified open | Newly detected by rules | Coverage |
|---|---:|---:|---:|---|
| B0 | 240 | 120 | 0 | 85% of required modules |
| B1 | 265 | 105 | 40 | 95% |
| B2 | 250 | 82 | 0 | 95% |

In B1, raw alerts increased while verified open decreased and coverage expanded; do not automatically conclude security worsened. B2 can indicate genuine improvement if verified fixes were checked and scope did not shrink. **These numbers are illustrative, not measured from a real repository.**

## 29. When a Legacy Finding Changes Risk Level

Suppose before the baseline a dangerous SQL helper was only called by an isolated internal batch job, and a new PR adds a REST endpoint for regular users that calls that helper. The finding on the helper line may keep its fingerprint and be classified as `EXISTING`. However, **reachability and exploit prerequisites changed**, so actual risk can jump dramatically.

This is why you must combine:

1. Diff scanning on new code.
2. Reviewing call graphs/dataflows and newly added entry paths.
3. Security hotspot policies for auth, data access, serialization, and command execution.
4. Role- and tenant-based integration/API tests.
5. Triaging `EXISTING_BUT_ESCALATED` into concrete action.

**A baseline does not replace threat modeling when architecture changes.** A long-standing bug is not inherently safer than a new one.

## 30. Connecting the SAST Baseline to DAST with ZAP

A SAST baseline answers **which source-code weaknesses were known at a snapshot and whether new findings appeared after changes**. DAST answers **how the running application behaves at a specific URL, build, and configuration**.

| Question | SAST Baseline | DAST / API Tests |
|---|---|---|
| How long has a code finding existed? | Compare source revisions and fingerprints | Usually not determined directly |
| Does the route work on staging? | Static code path/reachability | Verified via HTTP and auth context |
| Can another tenant's data be read? | Locate suspicious guards/call paths | A/B/tenant tests with fixtures and oracles |
| Does DOM XSS execute in a browser? | Trace source–sink | Browser/DAST verifies harmless behavior |
| Is the fix in the new image? | Scan fix commit | Pin image digest/deployment and retest |
| Total debt to address? | Inventory logical findings from full scan | Some runtime findings do not appear in SAST |

ZAP Baseline example:

```bash
# Run only against approved staging and safe spider paths.
docker run --rm \
  -v "$PWD:/zap/wrk/:rw" \
  ghcr.io/zaproxy/zaproxy:stable \
  zap-baseline.py -t https://staging.example.test \
  -m 2 -r zap-baseline.html -J zap-baseline.json
```

ZAP Baseline is typically **spider + passive scan**, distinct from the **SAST baseline** in this lesson. It does not create account/tenant fixtures or prove every BOLA guard works or that a fix is deployed. Even a GET-only crawler can cause side effects in a poorly designed app. Never turn ZAP `0 alerts` into proof that all security debt is resolved.

### 30.1. Do Not Mix the Names and States of the Two Baselines

**“ZAP Baseline Scan”** is the name of a runtime workflow mode in ZAP. **“SAST debt baseline”** is a snapshot for governing source-code findings. Both contain the word baseline, yet they **do not mean the same thing** and must never share files or counters.

## 31. Case Study: Setting a Baseline for a Three-Service-Group Monorepo

An illustrative monorepo:

```text
services/orders-api    Java/Spring       110 raw SAST alerts
services/billing-api   Java/Spring        70 raw SAST alerts
web/customer-ui        TypeScript         60 raw SAST alerts
TOTAL                                  240 raw occurrences
```

**Rollout context:**

- Team Orders owns `orders-api` and wants CodeQL dataflow plus Semgrep for query/auth review.
- Team Billing carries high business risk, yet the initial CodeQL database build fails.
- Team Web has many `innerHTML` findings, some rendering literal HTML only.
- Product wants to enable the PR gate immediately without halting all development.

### 31.1. A Wrong Path

```text
1. Scan only orders-api and web; omit billing from the report because its build fails.
2. Record baseline “240 findings, accepted”.
3. Add 240 suppressions with no owner or expiration.
4. Make the PR pipeline always return success if Semgrep/CodeQL fails to run.
5. Reset the baseline from main every week to keep the dashboard green.
```

Flaws in that approach: **billing was never scanned**; no evidence for risk acceptance; suppressions hide new detections; scanner errors fail open; baseline laundering.

### 31.2. An Auditable Path

1. Record coverage: Orders/Web scanned, **Billing `BLOCKED`**; do not count Billing as 0.
2. Stop treating the baseline as “all accepted”; triage blocking-level issues in Orders/Web first.
3. Fix Billing's CodeQL build or put an equivalent temporary manual/security review in place per policy, with owner and deadline.
4. Create snapshot `B0` with commit/rules/coverage and occurrence list; leave Billing unassessed if incomplete rather than claiming a repo-wide baseline.
5. Enable the PR gate for modules with coverage and approved rules; place a **coverage gate** on Billing when touching relevant areas.
6. Define new/existing/changed exposure, false positive approval, rule upgrades, and full-scan cadence.
7. Verify real impact of critical findings using API/DAST on staging at the exact digest.
8. Measure confirmed backlog, newly detected, blocked scans, and verification lead time—not raw counts alone.

### 31.3. Critical Review Questions

- If 20 occurrences are fixed via a shared policy guard, does it genuinely cover every entrypoint?
- If Semgrep finds 15 new findings in Billing after coverage is restored, were those bugs introduced by the current PR?
- If CodeQL reports zero findings after a module is excluded, may they be marked `FIXED`?
- If a PR flips a feature flag making an auth route public, should the legacy risk be escalated even if the sink code did not change?

Answers must rely on **scope, code flow, and actual verification**, not dashboard numbers alone.

## 32. Practical Exercise: Deciding Which PRs May Merge

Suppose debt baseline `B0` contains these logical findings:

```yaml
# Scenario fixture, not a real file generated by a scanner.
baseline:
  source_commit: "<B0_SHA>"
  ruleset: security-rules-18
  included_modules: [orders-api, customer-ui]
  findings:
    - id: SEC-101
      rule: sql-concat
      owner: orders-team
      state: CONFIRMED
      priority: HIGH
    - id: SEC-102
      rule: dom-innerhtml
      owner: web-team
      state: FALSE_POSITIVE
      review_expires: "2027-02-28"
    - id: SEC-103
      rule: missing-object-authorization
      owner: orders-team
      state: NEEDS_REVIEW
  unassessed_modules: [billing-api]
```

The PRs:

| PR | Change | Scan Outcome | Gate Problem |
|---|---|---|---|
| **PR-A** | Change display copy in customer UI | No new findings; full scan | Can PASS PR if scope/rules valid |
| **PR-B** | Add new raw SQL query | New blocking-level Semgrep finding | `FAIL`/security review per policy |
| **PR-C** | Refactor file containing `SEC-101`, lines shift | Matcher misses fingerprint | `NEEDS_REVIEW`, do not auto-mark new/fixed |
| **PR-D** | Enable normal-user route calling legacy SQL helper | Old fingerprint unchanged | Risk escalated; review reachability |
| **PR-E** | Upgrade CodeQL query pack | Many additional findings on old code | Classify newly detected/rule migration |
| **PR-F** | Modify billing API while CodeQL DB still fails | Empty SAST report | `BLOCKED`; do not auto-PASS |

### 32.1. Tasks

1. Determine the **PR gate status** for A–F, rationale, and next steps.
2. Explain why `PR-C` must not mark unmatched findings as fixed.
3. Explain why `PR-D` needs review even though SAST raised no new alerts.
4. Design a rule-migration dual-run scan for `PR-E`.
5. Propose how to bring Billing into coverage **without claiming the whole module is clean**.
6. Identify who has authority to approve an accepted-risk exception for `SEC-101`.
7. Design a `report manifest` with SHA, scope, rule versions, and report hashes.
8. Name three metrics showing genuine debt burndown that cannot be faked by exclusions.

### 32.2. Solution Guide

- **A:** Can **PASS under the PR gate** because no new finding was created within scanned scope; does not imply the entire repo is safe or backlog fixed.
- **B:** **FAIL/blocking review** per policy because the new query is unsafe; fix via prepared statements/allowlists for SQL structure, not suppression.
- **C:** **NEEDS_REVIEW**; use symbols, Git diff, tool fingerprints, and code context to correlate the same logical finding.
- **D:** **Escalate risk review**; an old sink newly reachable from an external endpoint can be a blocking security change.
- **E:** Separate **newly detected** from **newly introduced**, dual-run on the same commit and scope, and triage severe findings.
- **F:** **BLOCKED**, lacking CodeQL scan evidence for Billing; fix database build or apply an approved alternative review process with owner and expiration.

## 33. Gherkin Acceptance Criteria for Baseline and PR Gate

```gherkin
Feature: SAST baseline and new-finding control in CI/CD

  Scenario: PR is not blocked solely by inventoried legacy findings
    Given debt baseline B0 is approved with defined source SHA and ruleset
    And the PR only modifies display code unrelated to legacy findings
    And SAST completes with the same scope and compatible ruleset
    When the system compares findings and source diff
    Then there is no confirmed new blocking finding
    And the PR gate PASSES under current policy
    And legacy findings retain their owner and due date

  Scenario: PR introducing a new SQL Injection is blocked
    Given the baseline has no logical finding at the new SQL source-sink
    And the PR adds a query embedding untrusted input directly into SQL text
    When Semgrep or CodeQL records it and review confirms the new finding
    Then the PR gate FAILS per security policy
    And the result includes rule ID, commit SHA, and remediation action

  Scenario: Scanner error is not treated as zero findings
    Given the CodeQL job must build a database for billing-api
    And database build fails
    When CI reads a report artifact with no findings
    Then the SAST status of billing-api is BLOCKED
    And the PR gate does not auto-PASS solely due to empty output

  Scenario: Legacy finding is not auto-marked fixed when file is excluded
    Given baseline B0 has a finding in services/orders-api
    And the current scan excludes all of services/orders-api from scope
    When the comparator no longer sees the old fingerprint
    Then the finding is recorded as NOT_ASSESSED
    And the finding is not auto-closed as FIXED_VERIFIED

  Scenario: Ruleset upgrade is not misattributed as PR-introduced bugs
    Given baseline B0 uses ruleset R-old
    And the current scan uses ruleset R-new
    And a finding only appears when running the new rule on unchanged code
    When the pipeline triages report deltas
    Then the finding is classified as NEWLY_DETECTED
    And requires review by severity without being auto-labeled NEWLY_INTRODUCED

  Scenario: Baseline update requires an approval decision
    Given a new main full scan has untriaged findings
    When an automated job proposes baseline revision B1
    Then baseline B0 remains immutable
    And baseline B1 does not take effect before review and approval
    And new findings are not auto-converted into accepted debt
```

This Gherkin describes a **behavior contract** only. Executing it in practice requires concrete step definitions, repo/PR fixtures, scan report loaders, matchers, a policy engine, an approval store, and assertions. Tool and platform configurations vary; do not assume status names here are native Semgrep/CodeQL identifiers.

## 34. Operationalizing a Baseline Checklist

- [ ] Distinguished **debt baseline** from **PR diff baseline**.
- [ ] Initial baseline tied to a full commit SHA, clean checkout, and reproducible source tree.
- [ ] Semgrep/CodeQL versions, rulesets/query packs, and configs managed/pinned per policy.
- [ ] Scans record included/excluded modules, languages, source scope, and exclusion rationales.
- [ ] CodeQL databases contain all expected code; missing modules recorded as `BLOCKED/NOT_ASSESSED`.
- [ ] Scan manifest records tool, source SHA, rule/scope revisions, report checksums, and timestamps.
- [ ] Occurrence IDs and logical finding IDs separated; path/line is not the sole fingerprint.
- [ ] Matching handles renames/refactors, tool ID changes, and source–sink traces where needed.
- [ ] `NEWLY_DETECTED` from rule upgrades is not treated as `NEWLY_INTRODUCED` by a PR.
- [ ] Findings disappearing due to exclusions/timeouts are not auto-marked `FIXED`.
- [ ] PR gate separates scanner failure, legitimate zero findings, and blocking findings.
- [ ] Never use `|| true` or auto-ignore to hide scanner failures.
- [ ] PRs from untrusted branches cannot modify approved baselines or access production secrets.
- [ ] Existing Critical/High findings have owners, SLAs, and risk reviews; never auto-accepted.
- [ ] Touched hot paths/entrypoints are reviewed, not only lines with new findings.
- [ ] False-positive suppressions include evidence, reviewer, scope, and re-review deadline.
- [ ] Accepted risk is managed separately from false-positive/fixed, with approvals and expiration.
- [ ] New baseline revisions require approval, never auto-overwritten from `main` to “reset” debt.
- [ ] Full `main` scans run on schedule and upon ruleset/scope changes.
- [ ] Metrics separate raw occurrences, verified debt, newly detected, and incomplete scans.
- [ ] Burndown plan exists based on root causes, owners, and impact.
- [ ] Severe SAST findings have a verification path via API/DAST on the exact deployed artifact.
- [ ] OWASP ZAP Baseline workflow is never confused with a SAST debt baseline.
- [ ] CI stores redacted reports with proper permissions/retention; no tokens/PII in artifacts.
- [ ] Merge/release decisions carry an audit trail, owner, and identity/coverage evidence.

## 35. Summary

**Establishing a SAST baseline for a repository with a large backlog** does not mean **ignoring all old bugs**. It means building a governed reference point to **prevent new security debt under policy** while tracking and steadily reducing known issues. You must separate the **legacy debt snapshot** from the **PR comparison commit**, correlate findings using fingerprints and context, verify ruleset/scope changes, never mark findings “fixed” when scan coverage is missing, and never auto-update the baseline to hide new bugs.

Within **DEVSECOPS_SAST_DAST**, use **Semgrep and CodeQL** for full scans, diff-aware analysis, and SARIF/JSON evidence; govern false positives, suppressions, owners, and time-bound security exceptions; and design CI/CD to **fail closed when scan identity or coverage is invalid**. Combine **OWASP ZAP and API/browser tests** on staging with synthetic data to verify findings needing runtime proof. **A good baseline lets the team keep shipping while genuinely burning down debt and refusing to legitimize new vulnerabilities just because a dashboard looks cleaner.**
