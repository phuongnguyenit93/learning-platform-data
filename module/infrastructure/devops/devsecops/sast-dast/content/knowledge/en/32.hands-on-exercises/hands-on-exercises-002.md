# Running Your First SAST Scan, Verifying Scope, and Triaging Alerts

## 1. Opening Scenario: A Green Report May Not Be a Successful Scan

You have just joined the **Orders API** development team. The team wants to start using **Static Application Security Testing (SAST)** to catch dangerous code patterns before merging a pull request (PR). An engineer runs Semgrep, sees **0 findings**, and proposes setting the status to **PASS**. However, someone later discovers the command only scanned the documentation folder, not the Java controller and repository classes. The "clean" report does not reflect the code that needed evaluation.

The opposite scenario is also common: a tool flags a SQL string concatenation line in a test fixture class and a newcomer immediately marks it **Critical SQL injection**. A **pattern match** indicates something worth inspecting, but is not yet enough to confirm whether HTTP data reaches the SQL execution point, whether it is parameterized, or whether the code runs in production.

This exercise belongs to the **Hands-On Exercises** chapter of the **DEVSECOPS_SAST_DAST** module, where learners must distinguish **SAST and DAST**, read and verify vulnerabilities, use **Semgrep, CodeQL, OWASP ZAP**, and integrate appropriate checks into **CI/CD**. The focus of this exercise is executing a complete **first SAST run**: preparing scope, running the scanner, assessing scan health, triaging alerts with code and evidence, and producing output usable in a PR.

**Guiding principle:** *Zero findings* only means **no results were reported for the ruleset and code successfully analyzed**; it does not prove the system is free of vulnerabilities.

### 1.1. Learning Objectives

Upon completing this exercise, you will be able to:

1. Distinguish **SAST**, **DAST**, **SCA**, and behavioral security testing.
2. Prepare a lab repository containing **vulnerable code, fixed code, and benign samples**.
3. Record **target scope**: commit, branch, modules, languages, excluded paths, and rules.
4. Run **Semgrep** from the CLI with a local configuration or approved ruleset.
5. Read **stdout/JSON/SARIF** and scanner statuses without equating exit codes with security quality.
6. Compare **actually analyzed files** against the expected inventory to detect missing modules.
7. Classify each alert into **confirmed TP, FP, needs verification, duplicate, or not applicable** based on evidence.
8. Confirm fixes via **re-scan and regression tests**, rather than merely dismissing issues.
9. Write a **triage record** containing rule ID, location, source→sink, severity, confidence, and owner.
10. Propose a first SAST integration into CI/CD that **does not fail-open when the scanner errors**.

### 1.2. Required Lab Deliverables

| Submission Artifact | Minimum Content |
| --- | --- |
| **Scope manifest** | Repo/commit, Java directories to scan, exclusions with rationale |
| **Run manifest** | Scanner/ruleset version, command, start/end, exit/status |
| **Scan result** | JSON or SARIF stored in the test area, reviewed for sensitive data |
| **Coverage evidence** | Expected vs analyzed; unscanned areas |
| **Triage table** | Each finding, hypothesis, evidence, classification, owner |
| **Fix evidence** | Diff between vulnerable/fixed and regression checks |
| **Gate decision** | PASS/FAIL/HOLD per lab policy with documented limitations |

All output values in this lesson are **hypothetical samples**, not results from actually running Semgrep or CodeQL. Do not use production environments, real user accounts, or sensitive data to complete the exercise.

## 2. Defining What SAST Actually Checks

**SAST** inspects source code, bytecode, or intermediate representations without sending requests to a running application. Some engines use **pattern rules**, some support **semantic/taint/dataflow analysis**, and specific capabilities depend on language, rule, configuration, feature tier, and version.

| Question | SAST | DAST | SCA | API Authorization Test |
| --- | --- | --- | --- | --- |
| Needs running app? | Usually no | Yes | Usually no | Yes |
| Primary observation | Code, calls, data paths | HTTP/runtime behavior | Dependencies and versions | Actor–object–role–tenant |
| Tool examples | Semgrep, CodeQL | OWASP ZAP, Burp | Dependency scanner tools | Test framework with identities/fixtures |
| Issue example | Input reaches raw SQL sink | Abnormal response on endpoint | Library with relevant advisory | User B reads object A |
| Common limitation | Insufficient rule/model/scan scope | Needs valid auth/route/coverage | Does not assess all exploit paths alone | Needs accurate business policy |

**Important warning:** If Semgrep reports SQL concatenation, that is **evidence of a code pattern worth examining**, not runtime exploit proof on its own. If CodeQL reports no vulnerabilities, query selection may lack an appropriate rule or database extraction may not cover the code. If ZAP finds a 500 request, that is also insufficient to conclude SQL injection.

### 2.1. Two Independent Conditions for a Valid SAST Run

~~~text
SCAN HEALTH
  -> Tool runs properly, completes, produces readable output
  -> No missing mandatory modules/languages/files
  -> Rule selection and versions recorded

FINDING ASSESSMENT
  -> Analyze each rule match against code and context
  -> Verify source, sink, validation/sanitizer, reachability
  -> Distinguish true positive, false positive, uncertain
~~~

A **health PASS** run can still produce alerts requiring fixes. Conversely, **0 findings** with health FAIL must be recorded as **SCAN_FAILURE/PARTIAL_COVERAGE**, never called "security PASS."

## 3. Safety Rules, Scope, and Preconditions

The vulnerable code in this exercise is an **intentionally vulnerable training fixture** existing only in a sandbox. Do not deploy vulnerable code to the public Internet or reuse production tokens/DBs. Scanning organizational code must also comply with repository permissions and policies for transferring code to third-party SaaS services.

### 3.1. Recommended Lab Environment

- An isolated laptop or runner with **Java/JDK** and **Semgrep CLI** installed from an approved source.
- A dedicated practice repository containing no secrets, customer data, or unauthorized company code.
- Illustrative data named **orders-lab**, **user-a-lab**, **tenant-a**; no real identifying information.
- Semgrep rules can run **locally**; if pulling rules from a registry, network access and an approved rule source are required.
- If trying **CodeQL**, use a CLI and query pack compatible with the OS, language, and tool version.
- If doing supplemental DAST checks, use only **owner-authorized staging**, never scan active endpoints unprompted.

### 3.2. Preflight Checklist

| Question | Pass Condition |
| --- | --- |
| Is the repo authorized for scanning? | Designated owner and clear scope |
| What is the target revision? | Record commit SHA/branch, not just "latest" |
| What needs scanning? | Production Java modules and shared utility libraries |
| What is excluded? | Generated/vendor/test files with recorded rationale and impact |
| Where do rules come from? | Local config or approved registry pack |
| Is source upload acceptable? | Decided by owner before enabling cloud features |
| Where is output stored? | Artifact store with appropriate ACL and retention |
| Who triages? | Developer, AppSec reviewer, and CI owner assigned |
| What if scan errors occur? | HOLD/FAIL, do not grant PASS |

### 3.3. Overall Exercise Flow

~~~mermaid
flowchart TD
    A["Confirm authorization and scope"] --> B["Lock source revision"]
    B --> C["Build inventory: modules/files/languages"]
    C --> D["Select Semgrep ruleset"]
    D --> E["Run SAST and save manifest"]
    E --> F{"Scan health + scope met?"}
    F -->|No| G["Fix config/extraction; rerun"]
    F -->|Yes| H["Read findings and code"]
    H --> I["Classify TP/FP/needs verification"]
    I --> J["Fix code + regression"]
    J --> K["Re-scan same scope; report results"]
    K --> L["Propose fail-safe CI gate"]
~~~

## 4. Designing the Sample Repository and Pre-Run Inventory

Imagine the team has prepared the following **orders-sast-lab** repository:

~~~text
orders-sast-lab/
├── src/
│   ├── main/
│   │   └── java/lab/
│   │       ├── OrdersController.java
│   │       ├── SafeOrdersRepository.java
│   │       ├── LegacyReportFormatter.java
│   │       └── SecurityConfiguration.java
│   └── test/
│       └── java/lab/
│           └── OrdersControllerTest.java
├── docs/
│   └── security-notes.md
├── generated/
│   └── generated-model.java
├── lab-semgrep.yml
└── reports/                      # Created in lab, do not commit raw secrets
~~~

This is a **reference structure**, not files automatically created when reading the lesson. You only need a test repository with corresponding functionality authorized by the lab owner. If a real project uses multi-module Gradle/Maven, record the **actual paths and modules**; do not force every project into this layout.

### 4.1. Scoping Decisions

| Area | Role | Illustrative Decision |
| --- | --- | --- |
| `src/main/java/lab/OrdersController.java` | Application HTTP entry point | **IN SCOPE** |
| `src/main/java/lab/SafeOrdersRepository.java` | JDBC/data-access implementation | **IN SCOPE** |
| `src/main/java/lab/SecurityConfiguration.java` | Authentication/authorization config | **IN SCOPE** |
| `src/main/java/lab/LegacyReportFormatter.java` | Shared utility potentially called at runtime | **IN SCOPE** despite "legacy" name |
| `src/test/java` | Test-only code | Can scan separately; do not confuse with production |
| `generated/` | Verified generated fixture | Can exclude per policy, document rationale |
| `docs/` | Documentation | Not a Java target by default |
| `reports/` | Scanner output | **OUT OF INPUT SCOPE** to avoid scanning reports themselves |

**Scope warning:** A helper in a `legacy` directory may still sit on a production execution path. Never exclude solely because a directory name contains **old, deprecated, or legacy** without evidence that it is unused.

### 4.2. Expected File Inventory

~~~yaml
# Reference manifest, not a Semgrep configuration.
scan_scope:
  repository: orders-sast-lab
  revision: record-git-commit-sha
  language: java
  required_paths:
    - src/main/java/lab/OrdersController.java
    - src/main/java/lab/SafeOrdersRepository.java
    - src/main/java/lab/SecurityConfiguration.java
    - src/main/java/lab/LegacyReportFormatter.java
  optional_paths:
    - src/test/java
  excluded_with_reason:
    - path: generated/
      reason: verified-generated-synthetic-code
  explicitly_not_scanned:
    - docs/
    - reports/
  owner: orders-api-training-team
~~~

**Do not judge by total file count alone.** If the scanner processes 100 generated files but misses **OrdersController**, a large total file count still fails to assess security-sensitive paths. Compare the **required path set** against actually processed files and exclusions.

## 5. Setting the Scan Baseline: Commit, Branch, and Configuration

A finding on line 42 is only meaningful when you know **line 42 of which commit**. If you edit source while the scanner is reading, or compare two runs using different rulesets, results can fluctuate for multiple reasons.

### 5.1. Recording the Source Revision

~~~powershell
# Run at the root of the authorized lab repository.
git rev-parse HEAD
git status --short
git branch --show-current
~~~

Record the **commit SHA**, branch, and working tree status. If there are uncommitted changes, document which scan scope they belong to, or use a **clean checked-out commit**. Do not call `HEAD` a stable version if the working tree contains uncommitted changes.

### 5.2. Identifying the Tool

~~~powershell
semgrep --version
~~~

For real runs, save the **actual printed version**, OS/runner, timestamp, and rule source. Option names, exit code behavior, and language support levels can change across Semgrep versions; if a sample command fails, check **`semgrep scan --help`** on the installed version and update the manifest before concluding the scanner failed.

### 5.3. Why Lock the Ruleset?

A team using `--config auto` or an unpinned registry ruleset name may receive a **ruleset that changes over time** depending on version, connectivity, and account. When learning to verify scope, it is easiest to start with **a readable local rule**, record the config's hash/commit, and then add an approved baseline ruleset.

## 6. Preparing Three Code Variants: Vulnerable, Fixed, Benign

Reliable triage practice requires a **positive case**, a **negative case**, and a **false-positive-prone** case. A rule matching the vulnerable pattern alone does not prove it has good precision.

### 6.1. Vulnerable Variant — Concatenating HTTP Data into SQL

~~~java
// VULNERABLE FIXTURE: only for use in an isolated lab repository.
@GetMapping("/lab/orders/search")
List<OrderRow> search(@RequestParam String category) {
    return jdbcTemplate.query(
        "SELECT id, owner FROM lab_orders WHERE category = '" + category + "'",
        orderRowMapper
    );
}
~~~

In this illustration, `category` comes from an **HTTP query parameter** and is concatenated into **SQL syntax**. Do not copy this pattern into production. To compile in a real project, corresponding imports, types, dependencies, and wiring are required; the goal here is **identifying dataflow**, not deploying a vulnerable endpoint.

### 6.2. Fixed Variant — Bind Value

~~~java
@GetMapping("/lab/orders/search")
List<OrderRow> search(@RequestParam String category) {
    return jdbcTemplate.query(
        "SELECT id, owner FROM lab_orders WHERE category = ?",
        orderRowMapper,
        category
    );
}
~~~

**Prepared parameter binding** is appropriate for **SQL values**. If a SQL query needs a dynamic table name, column name, or `ORDER BY` direction, do not put uncontrolled identifiers into the statement; use a reviewed **allowlist/mapping**. The fix sample above targets only the value field `category`.

### 6.3. Benign Variant Prone to Alerting

~~~java
// Value is built entirely from internal constants.
String sql = "SELECT id FROM lab_orders WHERE active = " + "1";
return jdbcTemplate.query(sql, orderRowMapper);
~~~

**String concatenation** does not automatically mean exploitable SQL injection. This snippet might still be flagged for readability refactoring, but no untrusted input participates in the expression; you must verify whether data actually flows from source to sink. This illustrative case **does not cover all safe patterns**, and does not prove raw concatenation in general is good design.

### 6.4. Lab Designer Ground-Truth Table

| Fixture | Input Source | Point of Use | Pre-Scan Assessment |
| --- | --- | --- | --- |
| Vulnerable | HTTP `category` | JDBC `query` SQL syntax | **Expected positive** when rule recognizes pattern |
| Fixed | HTTP `category` | JDBC bound parameter | **Expected negative** for raw concatenation pattern |
| Benign | Internal constants | JDBC `query` | **Insufficient basis for SQLi from concat alone** |

If the tool fails to report the vulnerable case because the rule is too narrow, that is a **detection gap of the test rule**; do not write "this case is safe" simply because no alert appeared.

## 7. Writing a Minimal Local Semgrep Rule

To learn exactly what the tool matches, start with an **intentionally narrow pattern rule**. For example, a file created by the learner in the lab repository named `lab-semgrep.yml`:

~~~yaml
rules:
  - id: lab.java.jdbc-direct-string-concatenation
    languages: [java]
    severity: WARNING
    message: >-
      JDBC query uses a concatenated SQL expression.
      Review input source, argument binding and execution context.
    pattern: $JDBC.query($LEFT + $RIGHT, ...)
~~~

This is an **API-call inventory rule for concatenation**, not a taint rule proving input comes from HTTP. It can report false positives when both parts are constants, and can **miss** SQL assembled in an intermediate variable before being passed to `query`. Therefore, do not name or assign severity in a way that misleads readers into thinking **every result is confirmed SQL injection**.

### 7.1. Self-Checking the Rule Before Expanding

| Check | Expectation |
| --- | --- |
| Line calling `jdbcTemplate.query("..." + category, mapper)` | May match if AST matches pattern |
| `jdbcTemplate.query("... ?", mapper, category)` | Does not match direct concat pattern |
| `String sql = prefix + input; jdbcTemplate.query(sql, mapper)` | May **not match**; limitation must be noted |
| Different receiver name with `query` method of same signature | May match, increasing noise |
| Code residing outside scanned directory | Not evaluated by the rule in this run |

When your Semgrep version yields unexpected results, check the **parser, AST shape, code formatting, rule correctness, and path scope**. Do not alter expected results just to match the tool without reading the code.

## 8. Running Semgrep for the First Time on the Right Source Directory

After preparing the code and local rule in the **lab repository**, create a separate output directory. The following commands are **PowerShell** examples for Windows; check **`semgrep scan --help`** on your installed version.

~~~powershell
# Run inside orders-sast-lab, only on authorized data.
New-Item -ItemType Directory -Force -Path .\reports | Out-Null

semgrep scan `
  --config .\lab-semgrep.yml `
  --metrics=off `
  --json `
  --output .\reports\semgrep-first-run.json `
  .\src\main\java

# Check the exit code immediately after the scan command, before running anything else.
$scanExitCode = $LASTEXITCODE
Write-Output "Semgrep process exit code: $scanExitCode"
~~~

**Explanation:** `--config` points to the local rule, `--json` requests machine-readable output, `--output` sets the output path, and the **trailing target path** restricts which source gets scanned. The **`--metrics=off`** flag avoids sending usage telemetry in CLI versions that support it; this does not replace reviewing scanner and registry network/upload policies. If the tool does not support an example option, adjust it and document the reason.

### 8.1. Information to Record After Running

~~~yaml
# Run manifest template populated from actual results; not a scanner report.
scan_run:
  id: SAST-LAB-001
  repository: orders-sast-lab
  git_revision: record_actual_sha
  dirty_worktree: record_yes_or_no
  tool: semgrep
  tool_version: record_actual_version
  config_file: lab-semgrep.yml
  config_checksum: record_actual_digest
  target: src/main/java
  exit_code: record_actual_code
  started_at: record_with_timezone
  finished_at: record_with_timezone
  output: reports/semgrep-first-run.json
  scope_verified: not_yet
  triage_completed: false
~~~

Do not blindly set `scope_verified: true` just because a JSON file exists. **Scope verification is a separate step**. If JSON is not produced or cannot be parsed, keep **secret-redacted** error logs, mark the run **INVALID_SCAN**, and fix setup before reading findings.

### 8.2. Interpreting Exit Codes Correctly

A Semgrep CLI invocation can **finish successfully in execution yet still have findings**; whether alerts affect the exit code depends on **the mode and flags such as `--error`**. Conversely, parse errors, invalid configs, authentication/network issues, or tool crashes can invalidate the scan.

| Situation | Interpretation |
| --- | --- |
| Process succeeds, valid JSON, has results | Tool ran, **findings remain to be triaged** |
| Process succeeds, valid JSON, 0 results, full scope | No results for **the rules run**; does not prove absolute safety |
| Process fails, JSON missing/corrupt | **SCAN_FAILURE**, not PASS |
| Process succeeds, only scanned `docs/` | **SCOPE_MISMATCH** |
| Process succeeds, local rule was modified | Compare results only with **ruleset provenance** |

In CI policy, check **scanner health** and **blocking findings** as two independent axes. Never simply write `if exitcode == 0 then secure`.

## 9. Reading JSON Results Methodically

Actual formats can differ across Semgrep versions. Results typically include fields describing **rule ID, path, line, message, and severity**, plus optional metadata. The following example is a **hypothetical excerpt for explanation**, not a guarantee of the full schema of a specific CLI version:

~~~json
{
  "results": [
    {
      "check_id": "lab.java.jdbc-direct-string-concatenation",
      "path": "src/main/java/lab/OrdersController.java",
      "start": { "line": 12, "col": 5 },
      "end": { "line": 15, "col": 6 },
      "extra": {
        "message": "JDBC query uses a concatenated SQL expression.",
        "severity": "WARNING"
      }
    }
  ]
}
~~~

### 9.1. Reading Each Field Accurately

| Attribute | Interpretation | Do Not Infer |
| --- | --- | --- |
| `check_id` | Rule that emitted the finding | Verified exploitability |
| `path` | Location in scanned code | File is definitely deployed to production |
| `start/end` | Line/column span of match | Entire source→sink path resides on that line |
| `message` | Rule author's explanation | Final proof of impact |
| `severity` | Priority assigned by ruleset/engine | Asset CVSS or confirmed severity |
| `extra/metadata` | Context per rule and version | Always present or identical schema |

With SAST, **reading source code around the finding** matters more than reading the message alone. A match might sit inside an internal helper called by a public controller, or in an undeployed test fixture. Check **callers, source, sink, guards, and deployment context** before deciding.

### 9.2. Distinguishing "Valid JSON" from "Complete Report"

A `{ "results": [] }` file may parse cleanly yet lack **paths scanned, skipped, or errors** in the export format used. To conclude scope, cross-check **verbose logs, scan summaries, and an independent inventory**; do not infer certainty from a JSON field absent in your version.

### 9.3. Protecting Reports

SAST results can contain source snippets, literal secrets, internal URLs, and file paths. Store reports in an **authorized area**, restrict access to the project, apply retention, and redact before sharing. Do not commit raw reports to the repository if policy forbids it.

## 10. Verifying Scope: Expected, Actual, and Skip Reasons

This is the most important step of the exercise. You must answer **which files were expected to be analyzed, which files the scanner actually processed, and why any discrepancies exist**.

### 10.1. Distinguishing Four Sets

~~~text
Expected source inventory (E):
  Files/modules belonging to the project's SAST policy.

Discovered by tool (D):
  Files recognized by the walker/parser in the target.

Scanned successfully (S):
  Files/rules with valid analysis results.

Skipped/excluded/failed (X):
  Files skipped or errored, requiring a reason.
~~~

A minimum coverage condition is that **every required file in E is fully analyzed within the tool's support level**, or has an **approved exception with compensating checks**. Do not merely compare `|E|` and `|S|`: two sets can differ in contents even with the same count.

### 10.2. Lab Reconciliation Table

| Required File | Expected | Processed by Tool? | Interpretation |
| --- | --- | --- | --- |
| `OrdersController.java` | Yes | Needs verification | Omission loses HTTP entry point |
| `SafeOrdersRepository.java` | Yes | Needs verification | Contains fixed control code |
| `SecurityConfiguration.java` | Yes | Needs verification | Contains security controls/config |
| `LegacyReportFormatter.java` | Yes | Needs verification | Shared helper may be reachable |
| `OrdersControllerTest.java` | Per policy | Record explicitly | Do not mix with production vulnerabilities |
| `generated-model.java` | Excluded with reason | Check exclusion | If custom logic exists, re-evaluate |

Do not blindly fill in `Yes` when no scan was actually run. The **expected inventory** is the baseline for reviewers to evaluate the report, not an output of the scanner.

### 10.3. Independent Cross-Check with PowerShell

~~~powershell
# Illustrative at lab repo root; do not run on unauthorized repos.
Get-ChildItem -Path .\src\main\java -Recurse -File -Filter *.java |
  Select-Object -ExpandProperty FullName

# When comparing with tracked source at current revision:
git ls-files -- "src/main/java/**/*.java"
~~~

Note: `git ls-files` globs can differ from recursive shell searches depending on patterns/Git pathspecs; do not use a single command to claim inventory completeness. Combine **build/module manifests, tracked/untracked files, and scanner diagnostics**. Source outside git or generated at build time must be governed by policy.

### 10.4. Common Causes of Missing Scope

- Running from the wrong **working directory** or wrong trailing target.
- `.gitignore`, `.semgrepignore`, CI rules, explicit include/exclude, or tool defaults.
- Unrecognized extension/language due to parser/version.
- Files inside a **submodule**, symlink, or un-checked-out module.
- Scanner **timeout, OOM, file size limit, parse error**.
- Scanning only PR changes when policy requires all security-sensitive source.
- Generated source created after the scan step or outside the build path.
- Rule/config artifacts failing to download due to network/token errors.

**Important:** Never blindly disable `.gitignore` or expand filesystem scans to unauthorized directories just to "scan everything." Scope adjustments must be approved and logged.

## 11. Checking Scan Health Before Reading Severity

A pipeline can output JSON while still encountering rule errors, file parser errors, timeouts, or missing modules. Do not pass a PR if those errors drop **required security coverage**.

### 11.1. Run-Health Checklist

| Check | Passes When |
| --- | --- |
| CLI operational | Actual version recorded; command completes validly |
| Rule config | Parses/validates cleanly; **expected rule IDs selected** |
| Language coverage | Java source recognized and processed |
| Source inventory | Required controller/repository/security config present |
| Skip diagnostics | Skipped files have reasons and approval if impacting scope |
| Parser/runtime errors | No errors preventing analysis of required rules/files |
| Output report | JSON/SARIF parses cleanly and matches run/version |
| Revision | Commit/working tree state accurately recorded |
| Provenance | Tool config, invocation, timestamps, and artifact digests traceable |

### 11.2. Scanner Status Decisions

~~~text
HEALTHY:
  Required inputs + required rules analyzed successfully.

PARTIAL:
  Some required paths/rules missing or not analyzed.

FAILED:
  Scanner crashed / invalid config / no usable result.

NOT_APPLICABLE:
  No eligible source under an explicitly approved policy,
  with evidence supporting that conclusion.
~~~

These are **internal governance statuses**, not Semgrep's official JSON schema or statuses. For **PARTIAL/FAILED** runs, **blocking findings** can still be triaged, but a clean result on the remaining subset must not be treated as sufficient to merge.

### 11.3. A Common Mistake: Scanning `src/test` Instead of `src/main`

~~~text
Command used:
  semgrep scan --config lab-semgrep.yml src/test/java

Expected:
  src/main/java

Observed:
  Only unit tests and test fixtures.

Findings:
  0

Decision:
  SCOPE_MISMATCH -> rerun on approved production source.
~~~

The command above illustrates **wrong scope**. Reporting "0 findings" may be factually true for `src/test/java`, yet **fails to answer** the security question assigned for `src/main/java`.

## 12. Triaging Alerts: More Than Just True or False

When reading SAST, separate **hypothesis confidence**, **impact if true**, and **verification level**. A high-severity rule can produce an FP; a low-severity issue in a highly sensitive component may need faster action.

### 12.1. Triage Taxonomy Used in This Exercise

| Classification | Condition | Action |
| --- | --- | --- |
| **Confirmed source-level issue / TP** | Code path and security property verified within SAST scope | Fix, test, assign owner, assess impact |
| **False positive / FP** | Evidence shows rule hypothesis is wrong at that location | Record reasoning, reviewer; narrow suppression if needed |
| **Needs verification** | Missing data on source/sink/guard, build, or threat model | Assign verifier; do not close |
| **Duplicate observation** | Multiple alerts for the same root cause | Link canonical finding, keep affected paths |
| **Not applicable** | Rule does not apply to component/environment per evidence | Document rationale and reopen conditions |
| **Scan/coverage problem** | Tool failed to analyze required code/rule | Fix scan; do not explain away as FP |
| **Accepted risk** | Real risk accepted with time limits by authorized owner | Keep ticket, compensating controls, expiry, approver |

**Do not confuse `Not reproduced` with FP.** A runtime test failing to reproduce could stem from auth, fixtures, versions, or different environments; the code risk still requires review.

### 12.2. Questions to Answer for Each Alert

1. **What does the rule say?** ID, pattern, alert reason, and expected example?
2. **Where is the match?** File/line, source revision, production or test-only?
3. **What is the source?** Input from HTTP, message queue, config, constant, or internal code?
4. **What is the sink?** SQL, command execution, HTML render, file path, redirect, crypto?
5. **Is there a context-appropriate sanitizer or validation?**
6. **Does dataflow pass through a wrapper/framework the rule does not understand?**
7. **Is the code path reachable at runtime?** Asset and trust boundary?
8. **What evidence does the conclusion require?** Source review, unit test, integration test, or authorized DAST?
9. **Are there findings sharing the same root cause?**
10. **Who owns verification, remediation, and follow-up?**

### 12.3. Separating Severity from Triage State

| Field | Example | Interpretation |
| --- | --- | --- |
| `rule_severity` | WARNING | Value declared by the rule |
| `confidence` | Medium | Expected low/high false positive rate per rule and evidence |
| `asset_impact` | High | If bug holds on a service with sensitive data |
| `verification` | Needs verification | Insufficient evidence to conclude |
| `priority` | Review before merge | Team's practical policy |

**Do not derive severity by averaging** finding counts and coverage. A confirmed SQLi on a critical endpoint is not offset by many passing rules.

## 13. TP Walkthrough: Why Is the JDBC Concatenation Snippet an Issue?

Re-read the vulnerable variant in Section 6.1. Before marking TP, trace the **data path** in code:

~~~text
HTTP GET /lab/orders/search?category=<value>
    |
    v
@RequestParam String category      [UNTRUSTED SOURCE]
    |
    v
"SELECT ..." + category           [SQL SYNTAX CONSTRUCTION]
    |
    v
jdbcTemplate.query(sql, mapper)    [SQL EXECUTION SINK]
~~~

In the illustrative code, the `category` parameter from HTTP is used directly as part of SQL syntax without passing through placeholder binding. That is a **source-level design flaw** we can require fixing without attempting exploit payloads against a real database.

### 13.1. Evidence to Record

- **Source:** HTTP `category`; why can the user control it?
- **Sink:** SQL execution call; is it the raw-SQL-executing overload?
- **Transformation:** direct concatenation, no parameter binding.
- **Guard:** is there any allowlist/conversion turning input into a fixed set of literals? In this sample, none.
- **Context:** route belongs to the lab build, not dead or test-only code.
- **Remediation:** switch to `?` and argument binding; test to preserve functionality.

Appropriate conclusion: **"Confirmed unsafe SQL value concatenation in the provided source fixture; requires fix."** Do not write **"extracted DB data"** without runtime verification. Source-level evidence and runtime exploitation proof are two different things.

### 13.2. View from Semgrep and CodeQL

The local Semgrep rule may only match `$LEFT + $RIGHT`. It does not produce **taint proof** on its own. With a Java SQLi CodeQL query, the system can provide **a path from HTTP input to SQL sink**, depending on database extraction, query packs, models, and library versions. Do not treat the absence of a CodeQL alert as refuting a source-verified finding.

## 14. FP Walkthrough: Joining Two Constants

Suppose the local rule matches:

~~~java
String staticSql = "SELECT id FROM lab_orders WHERE active = " + "1";
return jdbcTemplate.query(staticSql, orderRowMapper);
~~~

The reviewer must prove **both parts are truly literals in the analyzed build**, not runtime data. If true, this SQL pattern takes no user input at the concatenation site and **does not demonstrate SQL injection**. However, a direct rule matching only `query($A + $B, ...)` does not even **see** a string concatenated in an intermediate variable; in that case it is a **non-matching negative test**, not an actual FP.

### 14.1. Distinguishing FP from Negative Fixtures

| Case | Interpretation |
| --- | --- |
| Rule flags constant-only code; reviewer proves no untrusted source | **FP candidate** of an overly broad rule |
| Rule stays silent on safe code | **Expected negative**, not FP |
| Rule misses vulnerable code via intermediate variable | **Possible false negative/coverage gap**, not safe code |
| Code lacks context because another file was unscanned | **Needs verification / scope failure** |

Do not disable the entire SQLi rule because of one false positive. You can tune **metavariable constraints, taint tracking, path scoping, or exact-occurrence suppression** per version/tool capability, and re-test **positive + negative fixtures** after changes.

## 15. Needs Verification Walkthrough: Custom Wrapper

Suppose a class contains:

~~~java
String sql = queryBuilder.compose(category);
return sqlGateway.execute(sql);
~~~

To conclude, the reviewer must read **the implementations of `compose` and `execute`**:

- Does `compose` build structural SQL via concatenation or use fixed templates?
- Does `execute` take raw SQL or an object holding bound parameters?
- Does `category` come from HTTP/user input or an allowlisted enum?
- Does other code turn `category` into an identifier or command?
- Is a mandatory tenant/role guard enforced at another layer?

Without the definitions of both helpers, **mark neither TP nor FP**. Record **Needs verification — custom query wrapper model missing** and assign a code reader. A SQL-related message is not proof that every wrapper is dangerous or safe.

## 16. Building a Triage Table from Actual Scan Results

When there are multiple findings, expand from rule data into **an evidence-backed conclusion record**. Do not just count three alerts and report "three vulnerabilities."

### 16.1. Sample Table for Practicing Classification

| ID | Rule/Location | Observation | Preliminary Classification | Additional Evidence Needed |
| --- | --- | --- | --- | --- |
| SAST-LAB-A | JDBC concat in `OrdersController` | HTTP input concatenated into SQL syntax | **Confirmed source issue** | Implementation/commit and fix regression |
| SAST-LAB-B | Hardcoded SQL constant in sample | Concatenation present but no untrusted input | **FP if rule actually alerts** | Verify literal origins, caller/sink |
| SAST-LAB-C | Query via `queryBuilder.compose` | Helper implementation not visible | **Needs verification** | Read helper, model source/sink |
| SAST-LAB-D | Alert like A from another rule | Same line and root cause | **Duplicate candidate** | Compare paths and affected code |
| SAST-LAB-E | Rule in approved excluded `generated/` | Policy/rule difference | **Not applicable or scope review** | Proof of generated status, test policy |

This table is a **hypothetical case**, not output from a tool run here. Learners must use actual finding IDs from reports if available, while also recording cases that *did not appear* when checking rule coverage.

### 16.2. Single-Finding Triage Form

~~~yaml
# Illustrative internal record, not Semgrep's official schema.
finding:
  id: SAST-LAB-A
  rule_id: lab.java.jdbc-direct-string-concatenation
  location:
    file: src/main/java/lab/OrdersController.java
    line: record_actual_line
  source_revision: record_git_sha
  scope: production_java_source
  hypothesis: user_input_reaches_raw_sql
  source: HTTP_category_query_parameter
  sink: JDBC_query
  validation_or_sanitizer: none_observed_in_sample
  verification: confirmed_source_level_issue
  runtime_exploitation: not_tested
  severity: assess_asset_impact_separately
  owner: orders-api-lab
  reviewer: assigned_appsec_reviewer
  recommended_fix: parameterized_query
  evidence: reference_to_redacted_report
  regression_test: required
~~~

**Do not use the `verification` field as an excuse to skip code review.** Values are team-defined states; map them to your real issue tracker rather than treating them as built-in Semgrep API states.

### 16.3. Finding Triage Priority Order

Prioritize evaluation:

1. Findings with **user-controlled source → dangerous sink** and sensitive assets.
2. Findings affecting authorization, secrets, crypto, command/SQL execution.
3. Findings with **unclear paths**, needing someone familiar with frameworks/custom helpers.
4. Duplicates and evidence-backed false positives to reduce noise.
5. Maintainability/general quality alerts per separate policy.

Do not decide solely by **alert count** or **severity color**. If an issue potentially affects other tenants, coordinate with the owner per policy before continuing runtime checks.

## 17. Confirming Fixes with Re-Scan and Regression Tests

After fixing code, "the finding disappeared" is only trustworthy when you know **the same scope/ruleset was re-scanned**, the scanner was healthy, and a test proves the protected property.

### 17.1. Verification Workflow

1. Save **revision A** with the vulnerable fixture, report, and scope manifest.
2. Fix `OrdersController` to use **SQL value parameter binding**.
3. Create **revision B**; verify branch/commit and know if the working tree has changes.
4. Run unit/integration tests asserting the business contract on the synthetic DB.
5. Re-run Semgrep with **the same rule/config, same source scope, and a compatible CLI**.
6. Compare findings at **root cause** (not just line numbers or alert counts).
7. Verify no new scan errors/exclusions and expected files remain present.
8. If the rule no longer alerts, record **evidence of remediation at source level**; API/runtime security tests may still be required per policy.

### 17.2. Before/After Comparison Table

| Attribute | Revision A | Revision B |
| --- | --- | --- |
| Build source | Vulnerable code | Bound parameter code |
| Scanner/rule | Pinned/recorded | Kept equivalent |
| Target | `src/main/java` | `src/main/java` |
| `OrdersController` analyzed | Must verify | Must verify |
| Matching finding | Expected for corresponding rule | Expected absent on fixed path |
| SQL value binding | No | Yes |
| Security regression | Has case testing danger | Has case protecting property |
| Run health | Must be HEALTHY to conclude | Must be HEALTHY to conclude |

If a finding disappears because `src/main/java` was excluded or the rule was removed from config, **do not mark FIXED**. If a CodeQL/Semgrep upgrade alters the rule engine, re-test fixtures and compare query/rule IDs before concluding.

### 17.3. Why Are Regression Assertions Needed?

A unit test checking only that an endpoint returns HTTP 200 for a valid category does not prove `category` is bound as a **SQL value**. Practice should include source/DAO tests or integration instrumentation verifying parameter binding, alongside business behavior tests so the fix does not break functionality.

## 18. Duplicates, Suppressions, and Accepted Risk

### 18.1. Duplicates Do Not Mean Deleting Evidence

Semgrep and CodeQL can both flag the same SQL source→sink path, or multiple Semgrep rules can match one expression. When merging:

- Record the **canonical issue ID** and **each tool observation**.
- Check whether reports truly share the same **root cause, source, sink, revision, and affected module**.
- Keep independent **paths/affected endpoints** if fixing one helper does not cover all.
- After fixing, re-run all required checks per policy.

Do not delete an alert on module B just because module A has a similar message. Two bugs of the same class in two services may be **two issues requiring fixes**.

### 18.2. Suppressions Should Be Narrow

If an FP is verified:

~~~yaml
# Exclusion decision pseudocode, not a Semgrep ignore config.
suppression:
  finding_id: SAST-LAB-B
  rule_id: lab.java.jdbc-direct-string-concatenation
  scope: exact_location_and_revision_range
  reason: all_sql_fragments_are_compiled_constants
  evidence: reviewed_code_path
  reviewer: appsec-owner
  expires: review_by_policy
  reopen_on: code_or_rule_change
~~~

Do not disable an entire ruleset just to zero out the findings table. One false positive in a fixture does not justify removing the rule from all controllers.

### 18.3. Accepted Risk Is Not FP

**FP** is a hypothesis disproven with evidence; **accepted risk** is a real risk accepted by an authorized person within a defined scope and timeframe. **Fixed** means remediated and verified in the relevant version. Keep these three conclusions separate, and ensure every accepted risk has an owner, expiry, compensating controls, and approving authority.

## 19. Reporting Results Back to the PR: What Does the Reader Need?

A comment saying "Semgrep found 8 warnings" does not help developers fix anything. A useful PR report must state **whether the scan run was valid**, which findings are new, who is triaging, whether paths were skipped, and next steps.

### 19.1. Sample PR Summary

~~~text
Project: orders-sast-lab
Revision: <approved commit>
Scanner: Semgrep <actual version>
Ruleset: lab-semgrep.yml <recorded digest>
Target: src/main/java
Required source inventory: verified
Scan health: HEALTHY
Findings:
  Confirmed source-level issue: 1
  False positive with evidence: 1
  Needs verification: 1
  Duplicate observations: 1
Unreviewed high-impact findings: assigned to AppSec
Decision: HOLD until blocking issue fixed and scanner rerun
~~~

All numbers above are **illustrative**, not from an executed tool. If any required module was not scanned, record **PARTIAL** even if existing findings have already been triaged by a reviewer.

### 19.2. Minimizing Shared Evidence

In a PR, you only need **rule ID, code location, inspected snippet, hypothesis, fix approach, and a protected link to the report**. Do not paste API keys/secrets, full out-of-scope source, or DAST credentials. Report storage must enforce **ACL, retention, data location**, and commit provenance.

## 20. Optional Extension: Cross-Checking with CodeQL

Once you understand the Semgrep pattern rule, you can try **CodeQL** to see the difference between pattern rules and semantic/dataflow queries. This is an **optional extension**, not a replacement for completing Semgrep if your machine lacks CodeQL or the repository does not support extraction.

### 20.1. Extension Preconditions

- CodeQL CLI downloaded/installed from an organization-approved source, with a confirmed version.
- Java sources/build dependencies present in the **lab**, build tool configured.
- A **Java-compatible query suite/pack** approved for your CodeQL version.
- Permission to store the CodeQL database in a **non-public** temporary workspace.
- Do not upload private source or databases to external services unprompted.

### 20.2. Logical Steps

~~~text
1. Lock the exact source revision and module/build inventory.
2. Create a CodeQL database for Java per CLI/version support.
3. Check database extraction logs and source/module completeness.
4. Resolve approved query suite/pack IDs and dependencies.
5. Analyze database and export SARIF.
6. Verify query execution health, scan scope, and SARIF validity.
7. Read SQLi source-to-sink path if an appropriate query reports it.
8. Compare cases A/B (vulnerable/fixed) and explain differences.
~~~

CodeQL CLI commands vary by **version, build mode, query packs, and installed libraries**. Do not guess pack paths or assume a query works just because its name includes `security`. Before deploying, verify **`codeql database create --help`** and **`codeql database analyze --help`** on your provisioned version.

### 20.3. Notable Differences to Observe

| Situation | Local Semgrep Rule (Sec. 7) | CodeQL with Suitable SQLi Query |
| --- | --- | --- |
| Direct SQL concat inside `query` arg | Pattern can match | Dataflow query can detect if model complete |
| SQL joined in helper then passed via wrapper | Local rule may miss | May trace path if custom wrapper/model supported |
| Joining two constants | Pattern rule may be noisy | Taint query may exclude if no source |
| Parameterized query | Direct concat rule usually won't match | Query needs verified sanitizer/binding model |
| Project missing module | Both suffer scope gap | Database extraction gap can be severe |

**Do not claim CodeQL detects every variant with certainty.** Actual capability depends on query suites, versions, language models, and source corpus. Two tools reporting the same root cause are **two observations**, not two independent vulnerabilities.

## 21. DAST Is Only an Authorized Supplement, Not a SAST Replacement

If a finding needs runtime verification, the team can design **OWASP ZAP or API integration tests** in approved staging. However, this exercise is **running your first SAST**, and does not ask learners to actively scan systems outside the lab.

### 21.1. When Is DAST Needed?

| Suspicion | SAST Evidence | Supplemental Runtime Evidence |
| --- | --- | --- |
| SQL string concatenation | Source→sink in code | Query bound properly at runtime; synthetic DB test |
| Missing object authorization | Code review shows missing guard | User B cannot read User A's object with A/B fixtures |
| Unsafe redirect | Source receives `next` and returns `Location` | Endpoint only redirects to allowlisted routes |
| Output encoding | Renderer source unclear on context | Lab browser verifies DOM/render behavior |
| Cookie policy | Config source appears missing flag | `Set-Cookie` header on staging under real TLS |

A ZAP finding is insufficient if **auth is unconfigured, the login page returns 200, or operations were not crawled**. Scan health, scope, and positive/negative controls are needed just like in SAST. If a target lacks owner approval, mark **NOT_TESTED** and propose testing later through proper channels.

### 21.2. Evidence Relationship

~~~mermaid
flowchart LR
    A["SAST code finding"] --> B["Source/code reviewer"]
    B --> C["Root-cause hypothesis"]
    C --> D["Fix + unit/integration tests"]
    C --> E["Authorized staging DAST if needed"]
    D --> F["Re-scan SAST"]
    E --> G["Observe controlled runtime behavior"]
    F --> H["Combined verified disposition"]
    G --> H
~~~

Do not use **non-reproducible results** from a staging environment running an old build as proof that new code is safe. Tie every report to **commit/image, account/role, route, fixture, and timestamp**.

## 22. Designing a Minimal CI/CD Quality Gate for Initial SAST

Once you have a scope manifest and triage workflow, you can put SAST on PRs. When first adopting, **pilot on a lab or approved repo subset**, verify scan health, and then expand the gate.

### 22.1. Three Axes to Evaluate Separately

| Axis | Question | Status When Invalid |
| --- | --- | --- |
| **Execution health** | Did scanner/rule config/report run and parse cleanly? | FAIL/UNKNOWN |
| **Coverage health** | Were required modules/languages/rules analyzed? | PARTIAL/HOLD |
| **Finding policy** | Are there new confirmed/blocking issues or items needing triage? | FAIL/HOLD per policy |

Some teams apply a **new findings** gate so legacy debt does not block every PR, while managing **confirmed critical legacy risks** separately and never shifting the baseline to "erase" new issues.

### 22.2. Pipeline Diagram

~~~mermaid
flowchart TD
    A["PR checkout exact commit"] --> B["Validate source + module inventory"]
    B --> C["Semgrep approved config"]
    C --> D["Validate scanner exit, report, rule coverage"]
    D --> E{"Healthy + sufficient scope?"}
    E -->|No| F["BLOCK/HOLD: SCAN_FAILURE or PARTIAL"]
    E -->|Yes| G["Compare findings with reviewed baseline"]
    G --> H{"Blocking new issue?"}
    H -->|Yes| I["Triage, fix or approved exception"]
    H -->|No| J["Other mandatory security/test gates"]
    J --> K{"All gates valid for same commit?"}
    K -->|No| F
    K -->|Yes| L["Eligible for merge review"]
~~~

### 22.3. Policy Pseudocode

~~~yaml
# Logic description, not an executable CI/GitHub Actions file.
pr_security_gate:
  repository: orders-sast-lab
  source_revision: exact_ci_commit
  required_paths: approved_scope_manifest
  sast:
    tool: semgrep
    rule_version: pinned_and_reviewed
    require_valid_report: true
    require_complete_required_scope: true
    require_zero_unapproved_blocking_new_issues: true
    require_triage_for_uncertain_high_impact_findings: true
  fail_safe:
    scanner_error: BLOCK
    missing_source_module: HOLD
    ruleset_missing: BLOCK
    stale_result: BLOCK
    report_parse_error: BLOCK
  artifacts:
    redacted_report_only: true
    scoped_access: true
    retention: approved_policy
~~~

Do not copy this file into a pipeline and assume the policy is active. You must map it to actual **CI features, rule engine, issue tracker, and artifact store**, then run **negative tests for scanner failure, missing module, and stale commit**.

### 22.4. Do Not Let `continue-on-error` Hide Security Requirements

A pipeline might let a Semgrep job fail while keeping the PR green if configured as a **non-blocking optional job** while policy calls it a required check. Clearly agree on:

- When is the scanner **informational/pilot** only?
- When does it become **merge-blocking**?
- If a report is invalid, **who gets alerted and who may approve exceptions**?
- Can anyone **disable the job or alter config inside the PR itself**?

Never turn **registry disconnection**, **timeouts**, or **invalid YAML** into "0 findings."

## 23. Measuring First-Run Quality: More Alerts Is Not Necessarily Better

The first SAST run typically establishes a **baseline** for subsequent runs. Do not set goals like "as many alerts as possible" or "as few alerts as possible." Measure **scope, detection capability, alert quality, and turnaround time**.

### 23.1. Minimal Metric Set

| Metric | How to Measure | Avoid Misinterpretation |
| --- | --- | --- |
| **Required files analyzed** | Compare required file set with report/diagnostics | Do not count all files blindly |
| **Required rules active** | Record ID/version of selected ruleset | Installing a pack does not mean it ran |
| **Scan failure rate** | Failed runs / total runs over period | Do not exclude errors from denominator |
| **New security findings** | New findings post-baseline under same policy | Do not mix in legacy backlog |
| **Confirmed/FP/uncertain** | Reviewer decisions on triaged findings | Do not score TP from severity alone |
| **Median time to triage** | Time from issue to reviewer decision | Not fix time |
| **Fix verification rate** | Fixes with re-scan and test | One disappearing alert is not enough |
| **Coverage gaps** | Missing or skipped modules/rules | Do not mark N/A when actually FAILED |
| **Baseline drift** | Changes in rule/engine/source inventory | Do not infer code regression |
| **Policy exception aging** | Expiring/expired waivers | Avoid permanent suppressions |

### 23.2. A Hypothetical Summary Report

~~~text
Run SAST-LAB-001
  Required Java files:           4
  Analyzed required Java files:  4
  Selected lab rule IDs:         1
  Scanner errors:                0
  Findings needing triage:       3
  Confirmed source issues:       1
  False positives reviewed:     1
  Needs verification:           1
  Release decision:             HOLD

Reason:
  Confirmed SQL concatenation requires fix;
  one uncertain finding still needs a reviewer.
~~~

Numbers are purely illustrative of the reporting format. If any file/rule is missing, switch the health status to **PARTIAL** and explain the impact. A dashboard showing 100% "green" runs while ignoring scanner errors is worse than an honest dashboard reflecting HOLDs.

## 24. Runbook for Common Practical Errors

| Symptom | Possible Cause | Safe Check |
| --- | --- | --- |
| `semgrep` not found | CLI not installed, wrong PATH | Follow approved release install guide; no unknown binaries |
| YAML fails to parse | Bad indentation/rule syntax | Check with validate/help on exact CLI |
| 0 findings on vulnerable fixture | Rule mismatches AST, wrong scope, or different source | Read actual code, rule pattern, diagnostics, and revision |
| Warning appears on safe code | Overbroad rule/constant concatenation | Check input origins; FP candidate or tighten rule |
| JSON missing | Wrong output path/write permissions or scanner error | Check exit/logs and output dir; do not fill 0 |
| Files skipped | Ignore rules, file size, extension, parser, permissions | Reconcile against inventory and log reason |
| Tool scans too slowly | Too many files, expensive rules, weak runner | Check logs, limit to approved scope, do not drop security modules |
| Report contains private paths/secrets | Unfiltered raw snippets/logs | Quarantine, redact, and check artifact policy |
| CodeQL 0 paths | Query did not run, missing extraction, incomplete library model | Check database/query manifest; do not declare secure |
| PR report differs from local scan | Commit, flags, ruleset, working tree, environment differ | Compare provenance before assessing regression |
| Issue gone after fix | Fixed or rule dropped/scan incomplete | Re-run with same scope/config and tests |
| Reviewer lacks business context | Ownership/role/tenant policy unclear | Assign AppSec/app owner, mark Needs verification |

### 24.1. Investigation Rule

~~~text
If scanner cannot parse report:
    status = SCAN_FAILURE
Else if required sources or rules are missing:
    status = PARTIAL_COVERAGE
Else:
    status = VALID_ANALYSIS
    triage every relevant finding

Only then:
    evaluate pass, fail, hold or accepted exceptions.
~~~

This is **pseudocode** for learning the logic, not a ready-to-run script. Never strip out error-reporting branches just to keep the pipeline green.

## 25. Synthesis Case Study: 0 Findings Reported Yet Controller Missing

### 25.1. Hypothetical Context

A Java team newly integrates Semgrep into CI. On a PR, an engineer accidentally scans:

~~~powershell
# Wrong-scope example in the lab.
semgrep scan --config .\lab-semgrep.yml .\docs
~~~

The command finishes with zero results. A new reviewer sees **0 findings**, yet the expected inventory includes `OrdersController.java` under `src/main/java`.

### 25.2. Reconciliation Data

| Check Item | Expected | Hypothetical Actual |
| --- | --- | --- |
| Scope | Java production sources | `docs/` |
| Ruleset | Lab Java SQL concat rule | Loaded, but no Java files in scope |
| Required controller | Must be analyzed | **No** |
| JSON result count | Does not determine health | 0 |
| Run health | HEALTHY if source complete | **SCOPE_MISMATCH** |
| PR decision | Triage findings if any | **HOLD and rerun** |

This is why a **run with 0 results** can be more urgent to investigate than a run with several verified alerts: a scan that omits the entire controller provides zero assurance for that code.

### 25.3. Rerunning with the Right Scope

The team updates the target to `src/main/java`, locks the commit, and verifies required files are in the analysis. The local rule flags the SQL concatenation pattern in `OrdersController`. The reviewer reads the source, sees HTTP input concatenated into SQL syntax, opens a ticket, and fixes it with parameter binding.

### 25.4. Post-Fix Status

~~~text
Revision A:
  Source scope: complete
  SAST: one unsafe concatenation observed
  Verification: confirmed source-level issue
  Decision: FAIL/HOLD

Revision B:
  Source scope: complete
  SAST: previous matching unsafe construct no longer present
  Fix: query uses bound parameter
  Regression tests: verified
  Decision: eligible for remaining required gates
~~~

Do not write "security fully passed" if **other required API authorization tests or DAST checks** remain incomplete. The exercise illustrates the difference between **SAST done** and **release security done**.

### 25.5. Lessons Learned

- **Verify scope before triage.**
- **A rule match is not exploit proof.**
- **Alert reduction from fixing code differs from alert reduction by disabling rules.**
- **Fixes require re-scan and regression tests.**
- **PR reports must state both findings and scan coverage health.**

## 26. Guided Practice: From Zero to First Triage

### 26.1. Preparation

Learners receive a **Java/Spring lab** repository or create an equivalent synthetic one as instructed by the coordinator. Sample files in Sections 4–7 are **illustrative content for learners to place into their lab repo**, not pre-existing or tool-generated resources in this lesson.

**No server startup or exploit payload testing is needed** to complete the core SAST section. This exercise uses source code and a local rule; DAST is optional only with dedicated staging and authorization.

### 26.2. Task A — Confirm Authorization and Inventory

1. Record **repo name, lab owner, source revision**, and authorized scope.
2. List the production Java files **requiring analysis**, not just a total count.
3. List **test/generated/vendor files** and reasons for inclusion/exclusion.
4. Explain why `OrdersController` and `SecurityConfiguration` are in scope.
5. Specify where **scanner reports** are safely stored and the end-of-session deletion policy.

**Pass criterion:** A mapping table of expected paths and owner; do not say "scan whole repo" without naming which files are mandatory.

### 26.3. Task B — Use Local Rule and Run Scan

1. Prepare the rule `lab.java.jdbc-direct-string-concatenation`.
2. Validate the YAML on the installed CLI.
3. Run Semgrep on **`src/main/java`**, excluding `reports/`.
4. Record scanner version, command, start/end, exit, and output.
5. Export JSON in the authorized area, open the report, and note finding IDs/paths/lines.
6. Check for **parser errors, skipped files, or rule selection gaps**.

**Pass criterion:** A run with report, inventory, diagnostics, and provenance. A fixed alert count is not mandated because actual results depend on **fixtured code, rule matching, and version**.

### 26.4. Task C — Verify Scope

Compare:

~~~text
E: expected Java production files
D: files discovered by scanner
S: files analyzed successfully
X: skipped/excluded/failed files
~~~

Fill in the table file by file. If per-file coverage cannot be extracted from a JSON report, combine **scanner logs/verbose diagnostics** and an independent inventory; explicitly state **output certainty and limitations**.

**Pass criterion:** Zero **unprocessed required files/rules** or a documented exception with compensating controls. If the controller is missing, submit **PARTIAL/SCOPE_MISMATCH**, do not fake PASS.

### 26.5. Task D — Classify Three Cases

Learners review:

| Case | What to Verify | Expected Outcome per Lab Ground Truth |
| --- | --- | --- |
| Direct raw SQL concat | HTTP source → SQL syntax → query sink | Source-level TP when data path is real |
| Two constants joined | Is there an untrusted source? | Not confirmed SQL injection from concat alone |
| SQL query via custom wrapper | Does helper have binding/guards? | Needs verification when implementation unknown |

Record **exactly which findings the tool reported and which it missed**. Do not fabricate a result list as if the scanner caught all three; missing the custom wrapper case is a **rule limitation** that must be reported.

### 26.6. Task E — Fix and Regression Test

1. Use **parameterized queries** instead of raw string concatenation.
2. Re-run unit/integration tests if provided by the lab.
3. Re-run Semgrep with the same scope/config.
4. Compare **source revision, rule version, file inventory, finding location**.
5. Explain why the alert disappeared **due to the source fix**, not rule/exclusion changes.
6. Mark the finding **FIX VERIFIED** only with sufficient evidence for the evaluated scope.

### 26.7. Task F — Intentionally Test the Gate When the Scanner Breaks

Do not break shared scanners or infrastructure. Use **mock outputs or a broken config file solely in your personal sandbox** to rehearse:

- Unparseable rule config.
- Target set to `docs/` instead of Java source.
- Missing JSON report.
- Scanner result from an old commit.
- A required file excluded.

For each case, demonstrate the **correct gate action**: BLOCK/HOLD, report the cause, rerun after fixing; **do not PASS on 0 findings**.

### 26.8. Task G — Submit Final Report

Submit a concise report containing:

1. **Scope/authority**: lab repo, revision, owner, modules, and exclusions.
2. **Run evidence**: CLI, ruleset, command, exit/status, artifacts.
3. **Coverage evidence**: E/D/S/X and missing sources if any.
4. **Findings**: rule, file/line, hypothesis, verification, priority.
5. **FP/unknown rationale**: reason, evidence, and reviewer.
6. **Fix**: before/after, unit/security regression, and re-scan.
7. **Gate**: PASS/FAIL/HOLD, blockers, and rerun conditions.
8. **Limitations**: narrow local rule, does not replace CodeQL/DAST when needed.
9. **Evidence handling**: storage location, access controls, redaction, and retention.

Do not paste raw secrets or sensitive source code into the report. All snippets must stay within what is authorized to share.

## 27. Practice Evaluation Rubric

Reference total score **100**; adjustable for class level and tools used. Scores do not replace evaluating a real **security blocker**.

| Criterion | Points | Satisfied When |
| --- | ---: | --- |
| Authorization and scope manifest | 10 | Correct repo/commit/target/exclusions identified |
| Ground truth fixtures | 10 | Vulnerable, fixed, benign present and clearly distinguished |
| Running Semgrep | 10 | Reproducible command/config/version/exit/report |
| Scan health | 10 | Does not equate exit 0 with zero vulnerabilities |
| Source coverage | 15 | Reconciles every required file, explains skips |
| Reading findings | 10 | Understands rule/path/line/message; no arbitrary severity inference |
| Triage | 15 | TP/FP/Needs verification with source–sink reasoning |
| Fix/re-scan | 10 | Same scope, regression evidence, and diff |
| Gate/CI proposal | 5 | Fail-safe for invalid/missing/stale results |
| Evidence/security hygiene | 5 | No leaked secrets; records provenance and limits |
| **Total** | **100** | |

### 27.1. Disqualifying Errors Regardless of Presentation Score

- Using **out-of-scope source code or repositories**.
- Fabricating **executed scanner results** when none were run.
- Marking **0 findings = secure** when scope or rule selection is wrong.
- Altering **source exclusions** to bypass alerts without review.
- Storing private tokens/secrets in public artifacts.
- Claiming **confirmed exploit** solely from a message or unverified HTTP 500.
- Disabling a required CI scanner job to turn a PR green while reporting the gate passed.

### 27.2. Learner–Evaluator Cross-Check

The learner must be able to explain **how a specific alert was classified**, as well as **how a specific file was brought into the scan**. The evaluator should ask about **a negative case** (missing module, constant FP, or scanner crash) to verify the learner did not merely memorize commands.

## 28. Common Misconceptions on the First SAST Run

| Misconception | Correct Understanding |
| --- | --- |
| "SAST is DAST but run on source." | The two techniques use different evidence and scope models. |
| "Installing Semgrep means you've scanned." | You need a ruleset, target, completed run, and valid report. |
| "Running from repo root scans every module by default." | Ignores/scope/parser/build affect which files are actually analyzed. |
| "0 findings means secure." | It only means no results in the evaluated rules/source slice. |
| "Valid JSON means complete scan health." | Required modules, rules, or errors missing from the report may exist. |
| "Severity ERROR proves exploitability." | Severity is metadata/priority; verification requires evidence. |
| "String concatenation is always SQL injection." | Requires untrusted source entering SQL syntax and corresponding sink. |
| "One flagged snippet is a complete source→sink path." | Must read callers, source, sink, and sanitizers/guards. |
| "Rule not matching a wrapper means wrapper is safe." | The rule may be too narrow or the model unaware. |
| "False positive is a finding that didn't reproduce on staging." | Non-reproduction does not refute a source-level hypothesis. |
| "An FP requires disabling the whole rule." | Use narrow suppression and regression tests. |
| "One issue from two tools equals two vulnerabilities." | May be two observations of the same root cause. |
| "Editing the rule message so the alert disappears is a fix." | Changing rules/config does not fix code. |
| "Scanner process exit 0 means the quality gate PASSED." | Execution health and finding policy must be separated. |
| "Legacy alerts can all be ignored when new code is clean." | Confirmed high-risk legacy issues still need risk governance. |
| "CodeQL 0 alerts refutes Semgrep findings." | Query/extraction/model coverage differs. |
| "DAST 200/500 confirms a SAST finding on its own." | Requires business behavior and target/identity context. |
| "Generated/vendor files are always excluded." | Must evaluate policy and risk of actually deployed code. |
| "Pasting raw reports into PRs is fastest for review." | Can expose source/secrets; use redaction and ACLs. |
| "Bypass failing CI scans to avoid slowing down." | Missing required analysis must BLOCK/HOLD or follow authorized exception. |

## 29. Self-Assessment Questions

**Question 1.** How does SAST differ from DAST in inputs and evidence type?

**Question 2.** Why is 0 findings insufficient to prove code is safe?

**Question 3.** Which scope manifest fields show whether the scanner checked the right commit?

**Question 4.** Why must `src/main/java` and `src/test/java` be distinguished during triage?

**Question 5.** Is generated code always excluded from SAST?

**Question 6.** What does the local rule `$JDBC.query($LEFT + $RIGHT, ...)` check and not check?

**Question 7.** Why are vulnerable, fixed, and benign fixtures all needed?

**Question 8.** What security issue arises when an HTTP `category` variable is directly concatenated into a SQL query?

**Question 9.** What is the proper handling for SQL values versus dynamic table/column names?

**Question 10.** If Semgrep misses SQL concat occurring in an intermediate variable, what conclusion is reasonable?

**Question 11.** Why should `--config auto` not be treated as an immutable ruleset?

**Question 12.** What must a run manifest record beyond the JSON results?

**Question 13.** Does exit code 0 automatically mean zero findings?

**Question 14.** In the JSON result, what do `check_id`, `path`, and `start.line` reflect?

**Question 15.** When a JSON report is valid yet omits skipped files, what should you do?

**Question 16.** How do sets E, D, S, and X differ in scope verification?

**Question 17.** Why can scanned file count matching expected count still be wrong scope?

**Question 18.** If `OrdersController.java` is skipped due to a parser error, what is the health status?

**Question 19.** How does a source-level TP differ from a confirmed runtime exploit?

**Question 20.** When spotting a SQL join of two constants, should you immediately log Critical SQLi?

**Question 21.** If `queryBuilder.compose` lacks an implementation in scope, how should the finding be classified?

**Question 22.** How do severity, impact, confidence, and verification differ?

**Question 23.** Are false positive, not reproducible, and accepted risk equivalent?

**Question 24.** How should two Semgrep and CodeQL findings on the same source→sink path be handled?

**Question 25.** An alert disappears after a fix. What conditions are required to mark FIX VERIFIED?

**Question 26.** Why can changing exclusions or rule profiles make metrics look artificially "better"?

**Question 27.** When a PR scan fails without producing a report, what decision must the CI gate make?

**Question 28.** How do you prevent applying scan status from commit A to commit B?

**Question 29.** Can ZAP results without authenticated coverage refute a missing-authorization finding in source?

**Question 30.** What must an acceptable first SAST report contain?

### Suggested Answers

1. SAST analyzes source/bytecode/semantic models, whereas DAST observes a running app; both have different coverage limits.
2. It could scan the wrong folder, lack rules, hit parser errors, ignore files, or have too narrow a scan scope.
3. Repository, branch, commit SHA, working tree status, module inventory, and run timestamp.
4. Test-only code has different deployment/reachability from production; it can be scanned separately without equating risk.
5. No. You must verify it is genuinely generated, free of dangerous code, and covered by an approved exclusion policy.
6. It checks direct string concatenation inside a `query` call; it does not prove untrusted input or trace full taint paths.
7. To catch real flaws, verify fix effectiveness, and prevent FPs or flawed negative expectations.
8. Untrusted input is inserted into SQL syntax, requiring parameterization and source→sink verification.
9. SQL values use bound parameters; identifiers require structural allowlists/mappings, never arbitrary input.
10. Rule limitation/possible FN; inspect code and add appropriate rules/engines before judging.
11. Registry, config resolution, tool version, or account capabilities can shift the active ruleset; pin and record it.
12. Scanner version, config digest, target, commit, timing, exit, output, errors, and scope health.
13. No. Exit status reflects tool contract/mode/flags; alerts can exist even when the process succeeds.
14. Rule ID, file location, and match position; not yet source→sink or exploit proof.
15. Cross-check scanner logs/summaries/diagnostics against the inventory and document unverified limits.
16. E expected, D discovered, S successfully analyzed, X skipped/excluded/failed.
17. Two sets can contain different filenames with the same count; compare per-file identifiers.
18. PARTIAL_COVERAGE or SCAN_FAILURE per policy; never full PASS.
19. Source TP confirms a dangerous pattern/code path; runtime exploit requires separately verified runtime behavior/conditions.
20. No. Untrusted input, sink, and guard context are needed; constant joining is insufficient for SQLi.
21. Needs verification; note missing wrapper implementation/model and assign to the owner to verify.
22. Severity states rule/impact level; confidence reflects evidence quality; verification shows how far verification went.
23. No. FP disproves the hypothesis; not reproduced is inconclusive; accepted risk remains a risk needing time-boxed approval.
24. Compare root cause, commit, paths, and affected assets; keep both observations when deduplicating.
25. Fixed source, same/compatible rule/scope running healthy, tests passing, and issue root cause verified.
26. Findings can be hidden by shrinking detection/coverage rather than remediating.
27. BLOCK/HOLD/SCAN_FAILURE; never treat missing reports as zero-finding success.
28. Bind analysis/reports to exact source SHA, verify commits, and require latest status for the PR head.
29. No. DAST without auth/coverage provides no valid control for business authorization.
30. Scope/owner/revision, scanner/ruleset/provenance, run health, required-file coverage, findings and triage evidence, fix/re-scan, gate status, limitations, and secure evidence handling.

## 30. Acceptance Checklist and Conclusion

### 30.1. Checklist Before Grading the First SAST Run

| Item | Passes Only When |
| --- | --- |
| **Authorization** | Repository, source, and test environment are authorized |
| **Source revision** | Git SHA and working tree clearly recorded |
| **Scope manifest** | Required modules/files and exclusions have rationale |
| **Ruleset** | Config file, rule IDs, and version/hash have provenance |
| **Scanner** | Version/command/exit/diagnostics saved |
| **Output** | JSON/SARIF report actually exists and parses |
| **Execution health** | No errors breaking required analysis |
| **Coverage health** | Required Java files and rules were processed |
| **Findings** | Rule/path/line/hypothesis read in code |
| **Source→sink** | Reasoning covers input, guards, sanitizers, and sink |
| **Triage** | TP, FP, Needs verification, duplicate, N/A distinguished |
| **Severity** | Rule severity not confused with verified business impact |
| **Fix** | Root-cause code change and regression tests present |
| **Re-scan** | Same scope/ruleset, or policy changes explained |
| **CI gate** | Scanner failure/partial/stale cannot become PASS |
| **Supplemental DAST** | Run only on authorized staging; missing scan not treated as PASS |
| **Evidence** | Redacted, scoped access, retention, and provenance |
| **Owners** | Developer/reviewer/CI owner and next action assigned |
| **Limitations** | Narrow rule, unknown wrappers, model/edition gaps stated |
| **Conclusion** | Evidence-based PASS/FAIL/HOLD, not alert count alone |

### 30.2. Sample Learner Conclusion Template

~~~text
EXERCISE: SAST-LAB-001
Target repository: orders-sast-lab
Source revision: <actual commit SHA>
Scanner and version: Semgrep <actual CLI version>
Ruleset: lab-semgrep.yml <actual checksum>
Target: src/main/java
Required file coverage: <verified / incomplete>
Run health: <HEALTHY / PARTIAL / FAILED>
Findings:
  - Confirmed source issues: <actual count>
  - False positives reviewed: <actual count>
  - Needs verification: <actual count>
  - Duplicate observations: <actual count>
Fix and regression: <evidence>
External SAST/DAST checks: <not required / done / pending>
Decision: <PASS / FAIL / HOLD under lab policy>
Blockers and owner: <list>
Evidence storage/retention: <approved location and deadline>
~~~

Do not fill fake figures into the template and present them as if a scanner ran. In this exercise, a **HOLD due to failed scanner health** is a valid technical conclusion if proven with inventory and logs. Learners need to understand **why the system cannot yet make a decision**, rather than forcing every report green.

### 30.3. Concise Workflow to Remember

~~~text
PREPARE
  Confirm authorization, commit, modules, and rules.
SCAN
  Run Semgrep, save exit/log/report.
VERIFY SCOPE
  Compare required files/rules with what was actually analyzed.
TRIAGE
  Read source→sink code; TP, FP, uncertain, duplicate.
FIX
  Parameterization, guards, or appropriate controls; create tests.
RE-SCAN
  Maintain comparable scope and record provenance.
GATE
  Fail-safe on invalid scan/coverage; never bypass security blockers.
REPORT
  Share redacted evidence and next actions.
~~~

### 30.4. Conclusion

**Running your first SAST scan is not just executing one Semgrep command and looking at an alert count.** A successful exercise must prove the scanner analyzed **the right source code, the right revision, and the right ruleset**, identify skipped files/rules, and follow a structured method to **read – verify – classify** alerts based on source, sink, guards, and business context.

Starting with **three ground-truth code sample types** clarifies the difference between **detection**, **false positive**, and **coverage gap**. When fixing bugs, verify the source fix and regressions by **re-scanning the same scope**, rather than quietly changing rules or exclusions. In CI/CD, states such as **scanner error, missing report, skipped module, or stale-commit results** must be governed separately from **whether findings exist**.

In the **DEVSECOPS_SAST_DAST** module, Semgrep is an approachable SAST starting point; **CodeQL** adds semantic/dataflow analysis given valid queries and databases, while **OWASP ZAP and API tests** observe the running application within authorized scope. This combination is only trustworthy when each tool has clear **scope, evidence, limitations, and owners**. Mastering the cycle of **scan right – read right – classify right – fix right – re-verify right** is the foundation for sustaining SAST/DAST in CI/CD.
