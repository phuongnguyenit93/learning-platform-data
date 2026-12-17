# Separating Security Assessment Results from Tool Execution Failures

## Purpose and Context

A pipeline can finish with a green checkmark even though **no valid security check was completed**. For example: Semgrep fails to download a rule pack, CodeQL fails to build a Java database, and ZAP sees only the login page because the test account session expired. If the workflow swallows errors with `|| true` or `continue-on-error` and prints "0 alerts," the organization mistakenly believes the application is safe. The opposite is also dangerous: a ZAP timeout caused by an unavailable staging environment gets automatically recorded as a **Critical application vulnerability** even with zero evidence of insecure behavior.

This lesson belongs to the **CI/CD Integration** chapter of the **DEVSECOPS_SAST_DAST** module. The module aims to distinguish **SAST** (static source analysis with **Semgrep, CodeQL**) and **DAST** (testing a running application with **ZAP**), choose appropriate checks, verify results, handle false positives, and integrate the right tests into pipelines. This lesson addresses a foundational requirement: **tool execution quality** and **application security conclusions** must be collected, evaluated, and presented as **separate data dimensions**.

After this lesson, you will be able to:

1. Distinguish **job/process exit status**, **scanner execution status**, **coverage**, **security findings**, **triage verdict**, and **release decision**.
2. Recognize tool failures such as **build/extraction failure, parser failure, broken plugins, missing permissions, expired tokens, WAF/rate limiting, timeouts, and missing or mismatched-version artifacts**.
3. Design a **multi-dimensional status model** so `0 findings` means something only when scanning was valid and the intended scope was actually covered.
4. Identify the specific requirements of **Semgrep, CodeQL, and ZAP**: data sources, success conditions, security signals, and report limitations.
5. Design pipelines and **quality gates** with clear policies for execution errors, unverified findings, confirmed vulnerabilities, and time-bound exceptions.
6. Standardize metadata, artifacts, SARIF/JSON, logs, result freshness, and traceability from **commit/build → scan → deployment**.
7. Practice triage, retry control, secret protection, coverage measurement, and reporting of unevaluated risk.

> **Practice boundary:** Only run scanners on repositories, images, hosts, and environments authorized by their owners. Hostnames, paths, IDs, commands, accounts, and reports here are simulated and do not confirm that a real system has been tested. Never disable authentication/TLS, scan out of scope, or use real accounts just to force a job to "pass."

## 1. Six Concepts to Separate Before Designing a Quality Gate

### 1.1. A Green Job Does Not Mean the Application Is Secure

| Dimension | Question | Example | Not Equivalent To |
| --- | --- | --- | --- |
| **CI job/process status** | Did the script/job finish according to runner rules? | Shell exit `0`, GitHub Actions job `success` | That the scanner executed completely |
| **Scanner execution status** | Did the tool actually start, complete analysis, and produce trustworthy output? | `COMPLETED`, `FAILED`, `TIMED_OUT` | That the intended scope was checked |
| **Coverage / assessment validity** | Were the target files, modules, routes, accounts, and environment validly evaluated? | 8/10 modules, 14/20 authorization cases | That no vulnerabilities exist |
| **Raw security signals** | What patterns/behaviors did the engine observe? | 4 Semgrep alerts, 1 ZAP warning | Proven true positives (TP) |
| **Triage verdict** | Is the finding confirmed, a false positive, or unverified? | 1 TP, 2 FP, 2 needs review | Risk acceptance or release decision |
| **Policy / release decision** | Under risk policy, may the workflow deploy? | `BLOCK`, `ALLOW`, `REVIEW_REQUIRED` | Identical to exit code or severity |

Suppose:

~~~text
CI runner:           SUCCESS
Semgrep CLI:         command returned zero because errors ignored
Rule pack:           failed to download
Scan coverage:       0 Java files assessed
Security findings:   unknown / not evaluated
Release decision:    requires separate policy review
~~~

**Runner SUCCESS is orchestration information**, not a security conclusion. A well-designed reporting system must surface **scan failure** without turning it into `NO_FINDINGS`.

### 1.2. "No Findings" Requires at Least Three Conditions

A `NO_FINDINGS_IN_EVALUATED_SCOPE` message is appropriate only if:

1. **Valid execution:** the scanner loaded its rules/queries, parsed/extracted the target, ran to completion under approved criteria, and produced an error-free report.
2. **Sufficient coverage for the claim:** the evaluated scope and preconditions are explicitly stated; exclusions are disclosed; the target matches the exact build/deployment.
3. **No alerts from the executed rule set/scenarios**. If alerts were triaged as FP, state only that **no confirmed findings exceed policy**, while disclosing alert/FP counts; never misrepresent this as "the scanner detected nothing."

Even these three conditions permit saying only **"no issues detected within the evaluated scope by the checks performed."** They do not prove the entire application is free of vulnerabilities, zero-days, logic bugs, or issues in untested modules/routes.

### 1.3. Tool Failures Differ from Application Vulnerabilities

| Observation | Primary Cause Class | Proposed Status |
| --- | --- | --- |
| CodeQL database creation does not finish | Build/extraction/environment | `TOOL_EXECUTION_FAILED` |
| ZAP sees only the login page due to expired session | Authentication/test setup | `AUTH_BASELINE_FAILED` |
| Semgrep rule pack missing, yet script prints "0 issues" | Scanner configuration | `RULESET_NOT_LOADED` |
| ZAP receives many HTTP 429s from gateway, never reaching handler | Rate limit/ROE | `ASSESSMENT_INCOMPLETE` |
| Java service has a verified SQL injection | Application security | `CONFIRMED_FINDING` |
| API returns tenant A's object to user B violating policy | Application authorization | `CONFIRMED_FINDING` |
| Scanner alerts on SQL injection in a properly reviewed prepared statement | Detection quality | `FALSE_POSITIVE` |
| Cannot test gRPC bidirectional stream due to harness limitation | Capability/coverage | `TOOL_UNSUPPORTED` |
| DAST observes 502 because staging upstream is down | Infrastructure/test validity | `TARGET_UNAVAILABLE`; no security verdict yet |

Tool errors and real vulnerabilities **can coexist** in the same pipeline. For example, Semgrep finds a verified SQL injection while CodeQL fails to extract the project. Both the **SQL injection finding** and the **CodeQL coverage gap** must be preserved rather than collapsed into a single status that hides information.

### 1.4. Four Conclusion Types That Must Appear Separately on a Dashboard

1. **Security findings:** TP/FP/needs-investigation, severity, owner, artifact, evidence.
2. **Assessment quality:** scan completed/failed/partial, tool versions, rule versions, execution errors.
3. **Coverage:** evaluated modules, source paths, API routes, auth roles, methods, builds, and test cases.
4. **Governance/release:** waivers, risk acceptances, expiries, approvals, gate decision, and remaining unevaluated risk.

Never collapse everything into a single "Passed/Failed" column. A `Critical` finding accepted within scope by a risk owner does not become `FALSE_POSITIVE`, and a job that failed to run because a registry denied access does not become `SECURITY_PASSED`.

## 2. Multi-Dimensional Status Model

### 2.1. Do Not Use a Single `success` Boolean

A useful data model:

~~~yaml
# Learning structure; not a standard schema for a specific scanner.
assessment:
  id: "scan-fixture-2026-12-07"
  tool: "Semgrep"
  target: "orders-service at commit abc1234"
  execution:
    status: "COMPLETED"       # COMPLETED | FAILED | TIMED_OUT | CANCELLED
    parser_warnings: 0
  scope:
    planned: "all owned Java modules"
    evaluated: "4 of 5 modules"
    status: "PARTIAL"         # COMPLETE | PARTIAL | UNKNOWN | NONE
  detection:
    result: "FINDINGS"       # FINDINGS | NO_FINDINGS | NOT_EVALUATED
    raw_alerts: 3
  triage:
    confirmed: 1
    false_positives: 1
    unverified: 1
  governance:
    accepted_risks: 0
    release_decision: "REVIEW_REQUIRED"
~~~

Notice that **execution COMPLETED and scope PARTIAL can both be true**. A scanner can finish the files it was handed while CI still **failed to cover the full planned scope**.

### 2.2. Two-Axis Matrix: Run Status × Security Result

| Execution / Coverage Status | Findings Present | No Findings |
| --- | --- | --- |
| **Completed + valid scope** | Can triage and apply gate per policy | `NO_FINDINGS_IN_EVALUATED_SCOPE` |
| **Completed + partial scope** | Keep observed findings **and** disclose unscanned scope | Cannot report entire app clean |
| **Failed / timed out** | May retain some saved alerts, but **scan is incomplete** | `NOT_EVALUATED`, not safe |
| **Unknown integrity / missing report** | Cannot conclude based on unverified counts | `SCAN_RESULT_UNTRUSTED` |

A crucial principle: **"Finding present" can still be actionable even when a scan is interrupted; "no findings" is usually meaningless when a scan is interrupted.** Even so, an alert collected mid-run still requires provenance/rule/integrity verification before driving release decisions.

### 2.3. Suggested Independent Enums

~~~text
execution_status:
  NOT_STARTED | RUNNING | COMPLETED | FAILED | TIMED_OUT | CANCELLED

coverage_status:
  COMPLETE | PARTIAL | NONE | UNKNOWN

detection_status:
  FINDINGS | NO_FINDINGS | NOT_EVALUATED

finding_verdict:
  UNTRIAGED | CONFIRMED | FALSE_POSITIVE | NEEDS_INVESTIGATION

remediation_status:
  OPEN | FIX_IN_CODE | FIXED_VERIFIED | MITIGATED | ACCEPTED_RISK

release_decision:
  ALLOW | BLOCK | REVIEW_REQUIRED | WAIVER_APPROVED
~~~

These enums are **design patterns**; real systems may use different names, provided they **preserve the semantics**. `FAILED` is a tool status, whereas `CONFIRMED` is a vulnerability verdict; they are not interchangeable.

### 2.4. Minimal Decision Flowchart

~~~mermaid
flowchart TD
    A["Scanner finishes or is interrupted"] --> B["Collect exit code, logs, report, target metadata"]
    B --> C{"Artifact/report intact and scanner execution valid?"}
    C -->|No| D["EXECUTION_FAILED / RESULT_UNTRUSTED"]
    C -->|Yes| E{"Planned scope/preconditions covered?"}
    E -->|No| F["COVERAGE_PARTIAL + retain observed findings"]
    E -->|Yes| G["ASSESSMENT_VALID"]
    G --> H{"Security signals?"}
    H -->|Yes| I["Triage TP/FP/unknown per policy"]
    H -->|No| J["NO_FINDINGS_IN_EVALUATED_SCOPE"]
    D --> K["Fix tool or issue separate exception"]
    F --> K
    I --> L["Decision engine: release policy + exception"]
    J --> L
    K --> L
~~~

Never draw an automatic arrow from `EXECUTION_FAILED` to `SECURITY_PASSED`. If a pipeline must still release while a scanner is unavailable, that is an **authorized release waiver** accepting unknown risk, not a clean-scan certification.

### 2.5. Execution Failed and Scan Quality Failed Do Not Always Share the Same Source

For instance, CodeQL CLI exits with a success code and generates valid SARIF, yet the build **omitted the payments module**. **Execution may be COMPLETED**, while **coverage is PARTIAL**. Relying solely on the process return code leads to inaccurate conclusions.

Conversely, ZAP produces a report with findings while its process return code indicates an alert threshold was exceeded; the scanner may have run **accurately and completely**. A "non-zero" exit code in this case can represent a **security gate**, not a tool crash. You must understand the **contract of each tool version and configuration**.

## 3. A Pipeline Has Multiple Failure Types to Distinguish

### 3.1. Stages Where Failures Can Occur

~~~mermaid
flowchart TD
    A["Checkout commit"] --> B["Install dependencies / prepare scanners"]
    B --> C["Load rules, query packs, plugins, and credentials"]
    C --> D["Build / SAST extraction / app deployment"]
    D --> E["Validate test target + auth baseline"]
    E --> F["Execute static/dynamic security tests"]
    F --> G["Produce and validate JSON/SARIF/artifacts"]
    G --> H["Ingest alerts + triage + coverage"]
    H --> I["Apply release quality gate"]
    B -. "Dependency/network failure" .-> J["Operational error"]
    C -. "Rules or credential failure" .-> J
    D -. "Build or extraction failure" .-> J
    E -. "Auth/target setup failure" .-> K["Invalid assessment"]
    G -. "Missing or malformed report" .-> K
    F -. "Confirmed weakness" .-> L["Security finding"]
    L --> H
~~~

This is a conceptual diagram; in real CI, multiple scanners run in parallel and a failure in one need not block the others. What must be preserved are the **reason, scope, and status of each scanner**.

### 3.2. Detailed Root-Cause Classification

| Error Class | Example | Data to Retain | Primary Owner |
| --- | --- | --- | --- |
| **Tool installation** | Binary missing, wrong architecture | Tool version/command, runner image | CI/Platform |
| **Network/dependency** | Registry timeout, 429 downloading rule pack | Secret-free URL domain, retry logs | CI/Network |
| **License/auth** | Scanner token revoked, API 401 | Token source reference (never value), status | Security platform |
| **Configuration** | Invalid syntax, all files excluded, wrong scan path | Config revision, matched file count | AppSec/CI |
| **Parsing/extraction** | CodeQL missing classpath, unsupported language | Parse warnings, database stats, omitted modules | App/Build/AppSec |
| **Target availability** | Staging 502, pod crash | Deploy ID, health readiness, trace | SRE/App |
| **DAST auth/session** | Login failed, CSRF token missing | Auth diagnostic, A/A baseline test | AppSec/App |
| **Test data/state** | Fixture object missing, wrong test permissions | Fixture provenance, expected policy | Test owner |
| **Protocol/tool capability** | Tool cannot decode stream | Tested RPC type/feature, limitation | AppSec/Tooling |
| **Performance budget** | Scanner timeout/heap exhausted | Timeout, memory limit, planned scope | CI/Platform |
| **Output/ingestion** | Corrupt SARIF, artifact failed upload | File size/hash/schema/ingester error | Pipeline owner |
| **Policy gate** | Confirmed critical violates policy | Finding ID, exception, owner | Security governance |

**A policy gate failure can prove the tool worked properly**: the scanner finished, the report is valid, and the results revealed an issue that must block release. Do not lump it together with "scanner crash."

### 3.3. Three Frequently Confused States

**Failed to scan:** the tool did not perform meaningful analysis. For example, Semgrep failed to load rules.

**Scanned, finding exists:** the tool executed properly and reported issues; the pipeline may exit non-zero **per policy**.

**Scanned, no finding:** the tool ran properly within a specific scope and found no issues under the executed rules/scenarios.

When designing reports, display both **technical execution success** and **security result**, avoiding a single colored indicator.

### 3.4. Not All Warnings Are Fatal Errors

Some warnings are purely informational—for example, a deprecated rule that still executes properly; other warnings like **failed to parse protected Java module** invalidate coverage. Policy must classify warnings by **their impact on scan completeness**, rather than failing on every warning or ignoring all of them.

Suggested tiers:

- **Blocking operational:** complete loss of results, database extraction failure, unparseable report, runtime auth baseline failure.
- **Partial coverage:** some files/modules/cases were not checked; must be disclosed and handled per risk policy.
- **Non-blocking informational:** results remain valid and the warning does not affect promised scope; record for follow-up.

### 3.5. "Tool Unavailable" Is Not "Feature Unsupported"

**Unavailable:** the tool/infrastructure is transiently unreachable and can be safely retried—for example, a timeout downloading a rule pack.

**Unsupported:** the tool/version lacks the capability to test the desired scenario—for example, standard HTTP DAST cannot understand a custom streaming RPC. Retrying repeatedly adds no coverage; you need a **different harness, different test, or a disclosed gap**.

## 4. Exit Codes, Shells, and Common Anti-Patterns

### 4.1. Exit Codes Are Process Signals, Not Universal Security Labels

On many CLIs, `0` means the command completed under its current configuration, while non-zero could mean:

- Alerts exceeded a threshold due to a `fail-on-findings` flag.
- The scanner failed to load configs/rules.
- Build/extraction broke.
- Timeout/OOM.
- Server API error or inability to upload a report.
- A ZAP warning/fail alert state configured to exit non-zero.

**There is no universal exit code table** across Semgrep, CodeQL, ZAP, and all versions. During implementation, **pin versions, read the CLI/action docs for that exact version, and test each scenario with fixtures**.

### 4.2. Anti-Pattern: Masking All Errors with `|| true`

~~~bash
# ANTI-PATTERN: real outcome is masked; this is not how to build a gate.
semgrep scan --config auto . || true
echo "Security scan passed"
~~~

Suppose the scanner lacks network access, fails to load rules, lacks permissions, or finds vulnerabilities: the shell proceeds unconditionally to print "passed." `|| true` may be used in a **controlled collection step** when the original status is saved and a mandatory downstream validation/gate step runs afterward, but it **must never** convert every failure into `NO_FINDINGS`.

### 4.3. Anti-Pattern: `continue-on-error` Without a Final Decision Step

In GitHub Actions, a scan step may use `continue-on-error: true` so reports can still be uploaded. If the workflow **fails to inspect the actual outcome or artifacts** at the end, the green job status is misleading. There must be a **mandatory aggregation job** deciding based on execution/coverage/results/waivers.

Similarly:

- GitLab `allow_failure: true` may fit experimental jobs, not gates.
- Jenkins `catchError` or marking a stage unstable must pair with an aggregation policy.
- A wrapper that always exits 0 to "keep the pipeline moving" is valid only if **downstream mechanisms verify scan quality and security outcome**.

### 4.4. Anti-Pattern: Defaulting to an Empty Findings Array When Missing a Report

~~~python
# ANTI-PATTERN: never use this to make security decisions.
from pathlib import Path

report = Path("scan-results.json")
findings = [] if not report.exists() else load_findings(report)
if len(findings) == 0:
    print("PASS: no vulnerabilities")
~~~

A missing report can stem from a scanner crash, parser error, failed artifact upload, or wrong path. You must record `REPORT_MISSING / ASSESSMENT_INVALID` and apply the appropriate policy.

### 4.5. Anti-Pattern: Using `grep 'error'` to Decide Scanner Failure

Scanner logs may contain:

- The string `SQL error` inside an application response (a security signal).
- The log line `no errors found`.
- Benign warnings.
- Genuine exceptions requiring handling.

Do not classify **process state or finding severity** from a generic log keyword. Prefer machine-readable statuses, contract-defined exit codes, artifact schemas, scanner diagnostics, and expected file/module counts.

## 5. Semgrep: Distinguishing Rule Matches from Engine/Rule/Config Failures

### 5.1. Semgrep Is SAST; Results Depend on Rules and File Scope

**Semgrep** analyzes source code and certain configuration formats based on selected rules/engines. In CI, distinguish:

- **Rule loading:** were configs/rulesets downloaded and parsed?
- **File discovery:** did the scanner see the expected directories/languages, or did ignore/exclude rules drop the target?
- **Parsing/analysis:** could critical files be parsed?
- **Execution budget:** did timeouts/memory or engine limits skip rules/files?
- **Alert output:** were pattern/taint findings written in the expected format?
- **Scanner policy:** is the exit code configured to be non-zero when findings appear?

An `INFO` rule matching a `findById(id)` call is only a signal to review for BOLA; it does not prove an endpoint leaks data if the service enforces object policies or scoped queries.

### 5.2. An Illustrative Scan Command

~~~bash
# Illustrative command: run only in an authorized repository.
# Pin the Semgrep version and ruleset per project mechanism.
semgrep scan --config ./security-rules --json --output semgrep-results.json .
~~~

Before using, verify **CLI options for the pinned Semgrep version**, ruleset access permissions, and how exit codes are determined. When using registry/cloud rules, plan for token/network failures. When scanning via a CI-integrated management platform, `semgrep scan` and `semgrep ci` have **different workflow semantics**; do not conflate them into a single default behavior.

Never copy commands to a production pipeline without testing against a code fixture containing **one positive rule, one negative rule, and one intentional configuration error**.

### 5.3. Four Scenarios to Distinguish

| Scenario | Observation | Conclusion |
| --- | --- | --- |
| Rules loaded, 300 files scanned, 5 findings | Valid scan; triage findings | `EXECUTION_COMPLETED + FINDINGS` |
| Rules loaded, 300 files scanned, 0 findings | Potentially valid within rule scope | `COMPLETED + NO_FINDINGS_IN_SCOPE` |
| Wrong config path/invalid rule YAML, 0 report | Scanner did not run properly | `RULE_CONFIG_FAILED` |
| 300 expected files but only 12 scanned due to ignore config | Scan may complete | `COVERAGE_PARTIAL` |
| Parser skips 2 new Java files due to unsupported syntax | Remaining files scanned | `PARSE_COVERAGE_GAP` |
| Engine times out on some rules/taint analysis | Partial findings present | `PARTIAL_RESULTS + EXECUTION_WARNING` |

**A JSON result with `results: []` is insufficient to declare clean** if logs/metadata show config failures or unanalyzed files. Depending on engine/version, errors may appear in the report or logs; ingestion must inspect each source per the pinned contract.

### 5.4. Which Fields Should Be Retained in a Semgrep Artifact?

~~~yaml
# Hypothetical normalized record, not the native JSON structure.
semgrep_assessment:
  tool_version: "pinned-version"
  mode: "semgrep scan"
  config_ref: "security-rules@revision-R7"
  source_commit: "abc1234"
  expected_modules: 5
  evaluated_modules: 4
  files_seen: 420
  files_evaluated: 387
  parse_errors: 2
  scan_execution: "COMPLETED_WITH_WARNINGS"
  coverage: "PARTIAL"
  raw_findings: 7
  security_verdict: "REQUIRES_TRIAGE"
  logs_ref: "artifact/semgrep-run-R7"
~~~

Numbers are illustrative. If the tool does not emit `files_evaluated` with that exact meaning, define **how to derive it** from inventory/logs rather than fabricating it. Never mark `COMPLETE` when the expected file count is unknown or a language was skipped.

### 5.5. How to Handle Semgrep Alerting with a Non-Zero CLI Exit

Do not immediately label non-zero as "tool failed." Check:

1. Does the version/config specify a non-zero exit code when findings are present?
2. Did rules load successfully, and did the scan run to completion?
3. Is the JSON report parseable with consistent rule IDs/paths/locations?
4. Did warnings/errors skip significant scope?
5. Have raw findings been triaged per policy, or are they still pending?

If all execution conditions are valid, non-zero may indicate **security gate triggered**, not **execution failure**. If rule loading failed, even with a similar exit code, it is a **configuration failure**. Always check the **reason**, not just the number.

### 5.6. Rule Quality and Suppression

A codebase may receive many false alerts due to overly broad heuristics. Solutions:

- Build **positive and negative rule fixtures**.
- Refine rules/models to improve precision without dropping known positives.
- When necessary, suppress **specific findings** with rationale, reviewer, revision, and review triggers.
- Track **accepted risks** separately for confirmed vulnerabilities temporarily approved to remain unpatched.
- Never disable an entire ruleset to turn a pipeline green and report `SECURITY_PASSED`.

A Semgrep **false positive** is an evidence-based conclusion about a match/rule; **scanner failed** is a conclusion about scan execution capability. The two states are not interchangeable.

## 6. CodeQL: Completed Database/Extraction Does Not Guarantee Full Coverage

### 6.1. CodeQL Has Multiple Independent Stages

For Java, a CodeQL pipeline typically involves:

1. **Environment setup:** tool version, language, workflow config.
2. **CodeQL database creation/extraction:** collecting code and supported models; build-based languages may require an appropriate build/autobuild.
3. **Query pack/suite resolution:** fetching/identifying queries and dependencies.
4. **Analysis:** executing queries over the database.
5. **Output:** SARIF or another supported report format.
6. **Upload/ingestion:** pushing results to a code-scanning platform if configured.
7. **Policy gate:** evaluating findings alongside coverage and versions.

A succeeding `codeql database analyze` step does not prove `database create` extracted **every Java module** in a monorepo. A succeeding SARIF upload does not prove the analyzer scanned the right commit or artifact.

### 6.2. Stage-by-Stage Command Example

~~~bash
# Illustrative guidance only; verify flags/paths against your pinned version.
codeql database create codeql-db --language=java \
  --source-root=. --command="./gradlew assemble"

codeql database analyze codeql-db \
  java-security-and-quality.qls \
  --format=sarif-latest \
  --output=codeql-results.sarif
~~~

**Do not run these commands verbatim if the project does not use Gradle, lacks the corresponding suite, or is not authorized to build.** Database creation, language extraction, query suite references, and specific options must be tested with the actual CodeQL CLI/workflow version. This lesson does not run builds, Gradle, or CodeQL on the repository.

### 6.3. CodeQL Error Matrix

| Checkpoint | Failure Scenario | Correct Status |
| --- | --- | --- |
| Build/extraction | `payments` module lacks classpath, unextracted | `EXTRACTION_FAILED/PARTIAL` |
| Query resolution | Query pack/suite not found | `QUERYSET_FAILED` |
| Analysis engine | Out of memory or timeout | `ANALYSIS_FAILED/PARTIAL` |
| SARIF generation | Truncated file, unparseable JSON | `REPORT_INVALID` |
| Upload API | Valid SARIF, platform returns 403 | `INGESTION_FAILED`; **local analysis result may still be valid** |
| Baseline/diff | Comparing two commits using unrecorded different query packs | `COMPARISON_NOT_TRUSTWORTHY` |
| Query semantics | Source–sink path has an unmodeled sanitizer | Potentially query `FP`, not tool execution failure |
| No findings | Database missing `auth` module | `NO_FINDINGS_IN_EVALUATED_SCOPE + COVERAGE_GAP` |

**Upload failure** differs from **analysis failure**. If local SARIF is valid, findings can be preserved and upload retried cleanly; incomplete ingestion must still be reported. Never equate "GitHub code scanning shows no alerts yet" with "CodeQL found 0."

### 6.4. What Does SARIF Contain—and What Does It Omit?

**SARIF** is a standard format for static analysis output, typically containing:

- `runs`, tool/driver, version, rules.
- `results` with ruleId, level, message, locations, and related metadata.
- Potentially `invocations` or diagnostics depending on the producer.

SARIF **does not automatically guarantee** deployment info, authentication baselines, live API coverage, query pack provenance, or all extractor errors. A **sidecar metadata artifact** is needed to express analysis status and scope. If a producer omits an optional field, ingestion must not default that field to PASS; rely on a defined **collector and evidence contract**.

### 6.5. What Must Accompany a SARIF File with `results: []`?

~~~yaml
codeql_analysis:
  source_commit: "abc1234"
  expected_java_modules: ["api", "domain", "payments"]
  extracted_java_modules: ["api", "domain"]
  database_creation: "COMPLETED_WITH_GAP"
  query_suite: "reviewed-security-suite@revision-12"
  analysis_execution: "COMPLETED"
  sarif_valid: true
  raw_results: 0
  upload_status: "COMPLETED"
  coverage_status: "PARTIAL"
  conclusion: "NO_ALERTS_IN_TWO_EVALUATED_MODULES_ONLY"
~~~

The record above **cannot** be used to sign off that "payments has no vulnerabilities." This is synthetic data, not a real analysis run.

### 6.6. Accurate CodeQL Findings Still Need Business Context

CodeQL can detect taint flows to dangerous sinks in code; for **missing object-level authorization**, the tool needs models of **guards, business policies, and framework helpers** to infer bypass paths reliably. Therefore:

- Findings are signals/analysis paths requiring triage.
- FPs can arise from unmodeled framework sanitizers or policy helpers.
- FNs can arise from omitted modules, entry points, or generated code.
- **Never use CodeQL alert counts** as a coverage metric in place of extraction metrics.

## 7. ZAP: Sending Requests Does Not Mean the Application Was Tested

### 7.1. DAST Requires a Running Target and Valid Test Sessions

**ZAP** tests a live HTTP application via proxy/crawl/scan within authorized boundaries. A valid scan for a protected API usually requires:

- Staging/test target running the right build with stable health/readiness.
- Clear URL/host/port and scope.
- Configured authentication method and valid active session.
- Required account/role/tenant fixtures.
- Proper handling of CSRF tokens/nonces/dynamic parameters.
- Discovered or spec-supplied SPA/API routes.
- Requests actually reaching the **application handler**, not just login/WAF error pages.
- Test operations approved under ROE, avoiding unauthorized side effects.

ZAP can technically run to completion while **scanning only a login page**, or its passive scan may see only WAF responses without reaching the API. `0 alerts` in those situations **does not prove security controls are safe**.

### 7.2. Controlled Baseline Usage Example

~~~bash
# Illustrative example from ZAP packaged scans.
# Verify script syntax/version and ROE authorization.
zap-baseline.py -t https://staging.example.test \
  -J zap-results.json -r zap-report.html
~~~

A baseline scan typically relies on crawling and passive checks on observed responses; it does not automatically evaluate BOLA or post-login functionality unless authentication and scope are configured. **ZAP active scans can send state-modifying requests or impact the application**; never run outside approved environments and limits.

With packaged scans, exit codes may be designed to represent **WARN/FAIL/ERROR** depending on script/version/options and configured thresholds. Never hardcode a fixed exit code without reading the **contract of the ZAP version in use**.

### 7.3. Distinguishing Scan Execution, Crawl Coverage, and Authenticated Coverage

| Observation | Possible Cause | Prudent Conclusion |
| --- | --- | --- |
| ZAP crawls 200 public URLs and finds alerts | DAST valid for scanned public surface | Retain findings, report scope |
| ZAP crawls 2 URLs, both login | Missing auth setup or scope coverage | `DAST_AUTH_COVERAGE_FAILED` |
| Protected APIs all return 401 | Invalid token/session or blocking policy | `AUTH_SETUP_FAILED` if positive baseline expected ALLOW |
| ZAP gets 403 from WAF before backend | WAF blocked; app handler untested | `BLOCKED_BEFORE_APP` |
| DAST receives 200 but body is login HTML | Invalid route/fallback/session | `BASELINE_INVALID` |
| ZAP cannot handle dynamic CSRF tokens | Test requests rejected by anti-CSRF | `REQUEST_REPLAY_FAILED` |
| Rate limiter returns 429 after a few requests | Tool sending too fast or quota too low | Stop, record `RATE_LIMITED` |
| Session valid; A/A and B/B fixtures pass | Authenticated baseline established | Proceed with security cases within ROE |
| B accesses A's fixture and gets private JSON violating policy | Potential BOLA | Triage as security finding, halt expansion |

**HTTP request count is not valid security assertion count.** A million requests hitting a login page can provide less application coverage than 20 test cases verified against the proper roles and objects.

### 7.4. An A/B Baseline Helps Isolate Setup Errors

~~~text
Preconditions:
  user-A belongs to tenant T-A; owns synthetic ORD-A101.
  user-B belongs to tenant T-B; owns synthetic ORD-B201.
  No cross-tenant sharing.

Positive control A→A:
  GET /api/orders/ORD-A101 using credential A
  Expect app JSON for ORD-A101.

Positive control B→B:
  GET /api/orders/ORD-B201 using credential B
  Expect app JSON for ORD-B201.

Negative B→A:
  GET /api/orders/ORD-A101 using credential B
  Expect no private data A, no unauthorized side effect.

Do not classify security for B→A if A→A and B→B were not valid.
~~~

These fixtures are illustrative. A `403` response from a gateway on B→A **does not by itself prove** object-level server policy works if A→A is also blocked or the app handler never received the request.

### 7.5. ZAP Scan Passes, Yet Findings Still Need Verification

| Raw Alert | Additional Evidence Needed | Possible State |
| --- | --- | --- |
| Missing `Content-Security-Policy` on HTML page | Actual headers, required policy, edge ownership | Confirmed config finding or not applicable |
| Response reflects marker | Output context, encoding, browser rendering | TP/FP/needs review |
| Server returns 500 on test input | Root cause, error page, impact, WAF | Needs investigation; do not assume SQLi |
| Authenticated B receives A's JSON | Identity/fixture/policy, raw response | Confirmed BOLA if evidence suffices |
| HTTP 200 on API test | Whether body is JSON or login page, business assertions | Do not automatically call success |

**Alert confidence** does not equate to **execution quality** or **severity**. A high-confidence ZAP alert may occur purely on public pages while private endpoints remain unevaluated.

### 7.6. When ZAP Does Not Support a Protocol or Flow

For GraphQL, gRPC, WebSockets, OAuth/OIDC, SPAs, and multi-step workflows, capabilities depend on add-ons/clients and configuration. If the scanner cannot understand a request format, replay sessions, or handle streaming, record **TOOL_UNSUPPORTED / TEST_NOT_EXECUTED** and select an appropriate **integration/native test harness** within scope.

Never try to "hit coverage targets" by increasing request rates, probing internal endpoints, or bypassing production CSRF/authorization. An untestable area must be **disclosed as unevaluated**, not faked as PASS.

## 8. A Valid Baseline Is a Precondition for Security Assertions

### 8.1. Defining a Good Baseline

A baseline is more than "the server returned a response"; it requires:

1. **Reachability:** correct URL/network and approved environment.
2. **Build identity:** served from the commit/image/deployment the pipeline intends to test.
3. **AuthN:** verified principal/session/test account.
4. **AuthZ positive:** authorized user accesses the right fixture and route per policy.
5. **Application path:** response generated by the actual handler or business flow, not a proxy error page.
6. **Test data state:** fixture exists, is unexpired, and wasn't mutated by another worker.
7. **Timing/quota:** no timeouts/rate limits masking the entire check.

If a BOLA test gets `404` for both A→A and B→A because the fixture object does not exist, the negative 404 **has zero value for evaluating AuthZ**.

### 8.2. Baseline Contract as Data

~~~yaml
# Example test contract; not a native ZAP config.
authorized_baseline:
  environment: "staging"
  expected_build: "abc1234"
  route: "GET /api/orders/ORD-A101"
  actor: "synthetic-user-A"
  expected_body_type: "application/json"
  expected_object_id: "ORD-A101"
  expected_business_status: "DRAFT"
  reject_if:
    - "response is login HTML"
    - "unexpected redirect"
    - "gateway/WAF denial"
    - "session expired"
    - "wrong build"
    - "fixture missing or changed"
  on_failure: "ASSESSMENT_INVALID_FOR_THIS_CASE"
~~~

This contract must come from the **product owner**—do not guess that HTTP 200 always means allow or 404 always means deny.

### 8.3. Baselines and Security Findings Can Coexist

Suppose ZAP finds HSTS missing on the login page, yet fails to log in. You can:

- Retain the header finding on the **login page** if evidence is valid and policy applies.
- Record **authenticated API coverage FAILED** because protected routes were unreachable.
- Refuse to infer that protected APIs have no vulnerabilities.

A **partial** check can yield **valid findings within the evaluated portion**; reporting must reflect both sides.

## 9. Normalizing Results: What Must a Record Contain?

### 9.1. Purpose of a Normalized Assessment Record

There is no single native schema shared by Semgrep, CodeQL, and ZAP. A CI/CD program typically needs an **adapter/collector** to convert tool-specific outputs into a unified record while keeping **raw artifacts** for audit and re-analysis.

A minimal contract includes:

| Group | Suggested Fields | Purpose |
| --- | --- | --- |
| **Identity** | `assessment_id`, `scanner`, `tool_version`, `mode` | Identify tool and run mode |
| **Provenance** | `commit`, `build_id`, `image_digest`, `deployment_revision` | Bind results to the exact artifact |
| **Rules/models** | `ruleset_revision`, `query_suite`, `plugin_versions`, `vuln_db_timestamp` | Enable accurate reproduction and comparison |
| **Scope** | `planned_assets`, `evaluated_assets`, `exclusions` | Prove evaluated scope |
| **Execution** | `started_at`, `finished_at`, `exit_code`, `execution_status` | Classify completion/failure |
| **Diagnostics** | `errors`, `warnings`, `timeouts`, `auth_baseline` | Classify tooling and preconditions |
| **Artifacts** | `report_ref`, `hash`, `size`, `schema_version` | Detect missing/corrupt reports |
| **Detection** | `raw_alert_count`, `findings_ref` | Store security signals |
| **Triage** | `confirmed`, `false_positive`, `unverified`, `accepted_risk` | Avoid inferring verdicts from alert counts |
| **Policy** | `coverage_policy`, `release_decision`, `exception_refs` | Explicit release approval |

Not every value is emitted directly by the scanner. For instance, image digests or test fixture inventories must come from the pipeline/deployment owner. When unknown, record `UNKNOWN` or `null` **with a reason** rather than fabricating values to satisfy a schema.

### 9.2. Example Result with Both Findings and Coverage Errors

~~~json
{
  "schema_version": "example-1",
  "assessment_id": "SAST-2026-12-07-008",
  "scanner": {"name": "Semgrep", "version": "pinned"},
  "target": {
    "repository": "orders-service",
    "commit": "abc1234",
    "environment": "CI-source"
  },
  "execution": {
    "status": "COMPLETED",
    "exit_code": 0,
    "report_integrity": "VALID"
  },
  "coverage": {
    "status": "PARTIAL",
    "planned_modules": ["api", "domain", "payments"],
    "evaluated_modules": ["api", "domain"],
    "missing_modules": ["payments"]
  },
  "detection": {
    "status": "FINDINGS",
    "raw_count": 2,
    "findings_ref": "artifact/semgrep-results.json"
  },
  "triage": {
    "confirmed": 1,
    "false_positives": 0,
    "needs_investigation": 1
  },
  "policy": {
    "quality_gate": "REVIEW_REQUIRED",
    "reason": "one confirmed finding and uncovered payments module"
  }
}
~~~

This is an **example schema**, not Semgrep's default output. Looking at this record, a reader cannot mistakenly believe `exit_code: 0` certifies the whole repo as clean: `coverage.status` explicitly shows `PARTIAL`.

### 9.3. Example Tool Failure with a Zero Counter

~~~json
{
  "schema_version": "example-1",
  "assessment_id": "DAST-2026-12-07-009",
  "scanner": {"name": "ZAP", "version": "pinned"},
  "target": {
    "url": "https://staging.example.test",
    "deployment_revision": "R8"
  },
  "execution": {
    "status": "FAILED",
    "reason": "AUTH_BASELINE_FAILED",
    "report_integrity": "VALID"
  },
  "coverage": {
    "status": "NONE",
    "planned_cases": 12,
    "evaluated_cases": 0
  },
  "detection": {
    "status": "NOT_EVALUATED",
    "raw_count": 0
  },
  "policy": {
    "quality_gate": "BLOCK",
    "reason": "authentication did not reach protected API"
  }
}
~~~

`raw_count: 0` does not mean ZAP tested the API and found it safe; `status: NOT_EVALUATED` defines what the counter means. `quality_gate: BLOCK` illustrates **a hypothetical fail-closed policy**, not something ZAP sets on its own.

### 9.4. Do Not Conflate `findings: []` with `scan_results_missing`

A flawed API intake design:

~~~text
if scan_file missing:
    findings = []
return PASS if findings is empty
~~~

A better design:

~~~text
if raw report missing:
    assessment.execution = FAILED
    assessment.detection = NOT_EVALUATED
    assessment.reason = REPORT_MISSING
else if report invalid:
    assessment.execution = FAILED
    assessment.detection = NOT_EVALUATED
    assessment.reason = REPORT_INVALID
else:
    parse findings and diagnostics with tool/version adapter
    independently validate coverage, target and preconditions
~~~

**A count of 0 may be interpreted only after validity conditions are satisfied.**

## 10. Collecting Artifacts: How Do You Know a Report Is Usable?

### 10.1. Reports Need Both Raw Artifacts and Separate Metadata

An artifact bundle for each scan might include:

~~~text
<assessment-id>/
  result.json-or-sarif         # raw scanner output
  execution.json              # exit code, timings, command identity
  coverage.json               # planned/evaluated scope, diagnostics
  baseline.json               # DAST auth/health/build assertions if any
  policy-decision.json        # gate result and decision reason
  logs-redacted.txt           # only necessary lines, no tokens
~~~

This is an **illustrative logical layout**, not a requirement for workers to emit these exact files. File names and schemas depend on your system. Raw originals should be stored **in an access-controlled artifact store** with governed retention and masked credentials.

### 10.2. A Non-Empty Report Can Still Be Invalid

Before ingesting findings:

1. Check **file existence, reasonable size, and absence of truncation**.
2. Validate **UTF-8/JSON/SARIF schema** for the tool version.
3. Verify tool name/version and **result field semantics** per the adapter.
4. Confirm **target identity and run ID** match the current workflow.
5. Cross-check **exit code, timeouts, error logs, and status**; never pick a single source arbitrarily.
6. If the report contains **diagnostic errors**, classify their impact on scope.
7. Check **upload/ingestion outcome** independently of analysis.
8. If artifacts could be altered post-scan, apply appropriate hashes/signatures/provenance.

A report containing a few findings that was **truncated mid-stream** cannot be used to claim "only a few issues." Observed findings may be retained for investigation while marking `RESULT_PARTIAL_UNTRUSTED`.

### 10.3. SARIF: Illustrating a Result with No Alerts

~~~json
{
  "version": "2.1.0",
  "runs": [
    {
      "tool": {
        "driver": {"name": "ExampleStaticAnalyzer", "version": "1.0"}
      },
      "results": []
    }
  ]
}
~~~

This file is a minimal **SARIF-shaped example** to illustrate the `results` field, not verified CodeQL output. Seeing `results: []` tells a reader **nothing** about expected files, build status, query suite, timeouts, or language extraction. Supplemental execution/coverage records are required.

### 10.4. Diagnostic Handling Must Be an Explicit Policy

| Diagnostic | Could Affect Validity? | Example Decision |
| --- | --- | --- |
| Failed to load security ruleset | Yes, entire scan lost | `INVALID` |
| Binary files skipped outside agreed scope | Likely no | Record ignore reason |
| Failed to parse an in-scope Java module | Yes | `PARTIAL` or `INVALID` per policy |
| SARIF upload failed after valid analysis | Ingestion failed; analysis may be valid | Retry upload, report failed ingestion |
| ZAP unauthenticated due to expired cookie | Yes | `BASELINE_FAILED` |
| Scanner hit timeout right before job end | May have exited early | `TIMED_OUT`/partial; do not infer clean |
| Deprecated informational rule still ran | Likely no impact on current coverage | Log warning, schedule update |
| Rule had a false positive on one path | Does not affect scanner execution itself | Triage finding separately |

### 10.5. Example Validation Check for a JSON Report

The **illustrative Python** below validates only select fields of an **organization-defined normalized schema**—it is not meant to parse raw native Semgrep/ZAP JSON directly. It is not executed here:

~~~python
import json
from pathlib import Path

def load_assessment(path: str) -> dict:
    p = Path(path)
    if not p.is_file() or p.stat().st_size == 0:
        raise ValueError("REPORT_MISSING_OR_EMPTY")

    data = json.loads(p.read_text(encoding="utf-8"))
    for required in ("assessment_id", "execution", "coverage", "detection"):
        if required not in data:
            raise ValueError(f"REQUIRED_FIELD_MISSING: {required}")

    execution = data["execution"]
    coverage = data["coverage"]
    detection = data["detection"]

    if execution.get("status") != "COMPLETED":
        raise ValueError("SCAN_EXECUTION_NOT_COMPLETED")
    if execution.get("report_integrity") != "VALID":
        raise ValueError("REPORT_INTEGRITY_NOT_VALID")
    if coverage.get("status") != "COMPLETE":
        raise ValueError("COVERAGE_NOT_COMPLETE")
    if detection.get("status") not in ("FINDINGS", "NO_FINDINGS"):
        raise ValueError("DETECTION_NOT_EVALUATED")
    return data
~~~

**Fragment limitations:** this enforces a **STRICT "require full coverage to proceed" policy** and does not validate all provenance, scanner adapters, or field contents. A real pipeline must also verify expected target, ruleset, timestamp, baseline, and signed artifacts if used; apply JSON Schema or a validation framework as appropriate.

Never edit `coverage.status` to `COMPLETE` just to pass the check; fix the omitted scope or issue a **separate release waiver**.

### 10.6. Do Not Trust Scanner-Self-Reported Metadata If the Target Can Change

Suppose a collector reads `report.json` with `commit: abc1234` written by an earlier step, while the DAST deployment rolled out a different build. To preserve provenance:

- Source revision comes from CI checkout.
- Image digest comes from build/registry and is **cross-checked against the running image digest**.
- DAST target/build identity is verified from a trusted source or deployment metadata.
- Scan IDs and artifact names are unique per job/run.
- Old reports from prior runs cannot be vaguely picked as "latest."

If the build corresponding to a report is unknown, record **PROVENANCE_UNKNOWN**. Real findings still warrant investigation, but the report cannot certify the **current release** as clean.

## 11. Quality Gates: Evaluating Technical Conditions and Security Separately

### 11.1. Two Logical Gates, One Final Decision

**Quality gate A — Assessment validity:** did the tool execute the promised evaluation properly?

- Were tools/rulesets/query suites available?
- Did source/deployment versions match?
- Was planned scope covered?
- Were report parsing/integrity valid?
- Did the DAST baseline authenticate properly?
- Did job/diagnostics indicate trustworthy output?

**Quality gate B — Security policy:** within the validly evaluated area, does risk meet release standards?

- Are confirmed critical/high findings still open?
- Do unverified high-confidence signals require timeboxed review?
- Do accepted risks have approvals, scope, and expiries?
- Are compensating controls verified as effective by owners?
- Are there new regressions against a verified baseline?

**Failing Gate A** does not prove Gate B passed or failed. If an organization allows releasing while a scanner is unavailable, it must be recorded under a **waiver/exception for missing evidence**, never called secure.

### 11.2. Illustrative Decision Table

| Assessment Quality | Verified Findings | Exception | Example Decision |
| --- | --- | --- | --- |
| Complete | No findings above threshold | Not needed | `ALLOW` within evaluated scope |
| Complete | Confirmed critical violating policy | No | `BLOCK` |
| Complete | Confirmed finding validly accepted | Yes, unexpired | `ALLOW_WITH_ACCEPTED_RISK` if policy allows |
| Complete | Severe untriaged alert | Not yet | `REVIEW_REQUIRED` / hold |
| Partial | Confirmed high | No | `BLOCK` and disclose gap |
| Partial | No findings | No | `BLOCK` or `REVIEW_REQUIRED` for missing coverage |
| Failed | Unknown | No | `BLOCK_ASSESSMENT_FAILURE` |
| Failed | Unknown | Valid release waiver | `WAIVER_APPROVED` **with NOT_EVALUATED** |
| Complete | No findings, wrong build provenance | No | `PROVENANCE_INVALID`, disallow clean |

This is an **example fail-closed policy**. For projects spanning multiple environments/data classifications, gate thresholds may differ; releasing despite a failed scan must follow **enterprise governance authority**, not a developer-written script bypass.

### 11.3. Evaluation Priority Flow

~~~mermaid
flowchart TD
    A["Release decision requested"] --> B{"Artifact identity + report integrity valid?"}
    B -->|No| C["Reject result / require new assessment"]
    B -->|Yes| D{"Execution and promised coverage complete?"}
    D -->|No| E["Coverage failure + separate waiver workflow"]
    D -->|Yes| F{"Confirmed findings exceed policy?"}
    F -->|Yes| G{"Valid, in-scope risk acceptance?"}
    G -->|No| H["BLOCK_SECURITY"]
    G -->|Yes| I["ALLOW_WITH_EXPLICIT_RISK"]
    F -->|No| J{"Unverified urgent signals?"}
    J -->|Yes| K["REVIEW_REQUIRED"]
    J -->|No| L["ALLOW_IN_EVALUATED_SCOPE"]
~~~

Above all, **never use a security exception to compensate for a non-running scanner**, and never use a flawlessly executed scanner as an excuse to ignore a verified vulnerability.

### 11.4. Rule Findings, Severity, Confidence, and Triage Verdicts

A Semgrep `ERROR` severity alert, CodeQL `error` level, or ZAP `High` risk could be:

- A **confirmed true positive** after inspection.
- A **false positive** due to rules/models/context.
- Lacking sufficient data to conclude (**needs investigation**).
- Genuine, yet temporarily **accepted by the risk owner**.

**Severity ≠ confidence ≠ technical verdict ≠ release decision.** For new untriaged findings, the pipeline may apply a **provisional hold** per risk policy without auto-labeling them TP before verification.

### 11.5. Be Careful with Exceptions

An exception record for **risk acceptance** should include:

~~~yaml
# Illustrative governance record, not a real tool configuration.
security_exception:
  exception_id: "RA-014"
  category: "ACCEPTED_SECURITY_RISK"
  finding_ref: "CODEQL-SQLI-042"
  affected_service: "legacy-reporting"
  scope:
    environment: "restricted-staging"
    component_version: "abc1234"
    operation: "specific report query"
  business_rationale: "vendor migration pending"
  compensating_controls:
    - "approved gateway restriction with evidence"
    - "audit alerts monitored by owner"
  approved_by_role: "authorized-risk-owner"
  valid_from: "2026-12-07"
  expires_on: "2027-01-31"
  review_triggers:
    - "external exposure changes"
    - "fix becomes available"
    - "mitigation changes"
  evidence_ref: "redacted-risk-review"
~~~

A **scanner outage waiver** is fundamentally different: it must document **which checks are missing, why they failed to run, the deadline to restore coverage, the authorized release approver, and the scope of unknown risk**. Never treat the two exceptions as the same thing.

### 11.6. Never Replace Risk Acceptance with Rule Suppression

If a real SQL injection is temporarily accepted by a risk owner, do not mark `FALSE_POSITIVE` in a suppression file to hide it. Keep the verdict `CONFIRMED`, risk disposition `ACCEPTED`, deadline, and controls. If a scanner false-alerts on a path protected by a prepared statement, suppress that specific finding with FP evidence—do not **accept a nonexistent risk**.

### 11.7. Failure Policies Must Be Bounded

If the Semgrep registry is unreachable for 10 minutes:

- Retry in a **bounded** fashion per policy (see below).
- If rules still fail to load, record `RULESET_UNAVAILABLE`.
- If an approved rule cache exists with matching digest/provenance, policy may permit using the verified cache; record version selection and validity.
- If a release must proceed without scanning, use a **waiver with approval, expiry, and a re-scan plan**.
- Never swap the rule pack for an empty ruleset and call it PASS.

When a failure reflects an **unsupported feature**, retries will not help; switch methods or disclose the coverage gap.

## 12. Pipeline Structure: Collect → Validate → Classify → Decide

### 12.1. Separate Scanner Jobs from the Policy Gate

Instead of a single `scan && if nonzero fail` step, separate roles:

| Role | Function | Forbidden Behavior |
| --- | --- | --- |
| **Scan executor** | Run the tool, preserve stdout/stderr/exit code, emit raw report | Fabricating `findings: []` if tool fails |
| **Artifact collector** | Upload raw results, diagnostics, and filtered metadata | Stripping error details to look clean |
| **Validity validator** | Check target/rule/revision, report integrity, execution, coverage | Treating `raw_count=0` as proof |
| **Finding normalizer** | Map tool-specific output to normalized records, keep original links | Auto-marking all alerts as TP |
| **Security triage/policy** | Apply severity, verdict, exceptions, and business policy | Treating accepted risk as FP |
| **Release aggregator** | Combine all scanners; allow/block/require review | Ignoring canceled/skipped jobs |

~~~mermaid
flowchart LR
    A["PR / commit / deployment"] --> B["Semgrep executor"]
    A --> C["CodeQL executor"]
    A --> D["ZAP executor on authorized staging"]
    B --> E["Raw artifacts + diagnostics"]
    C --> E
    D --> E
    E --> F["Validity and coverage validation"]
    F --> G["Normalize findings and triage"]
    G --> H["Independent security policy decision"]
    F --> I["Independent execution/coverage gate"]
    H --> J["Final release decision + audit report"]
    I --> J
~~~

The **execution gate** and **security gate** both influence the final decision, yet they must emit **distinct reasons**. For example, the output can read "BLOCK due to confirmed SQL injection; additionally CodeQL coverage is partial" rather than a bare FAIL.

### 12.2. Shell Wrapper: Preserve the Raw Exit Code, Never Mask Errors

An example **Bash fragment in an authorized pipeline**:

~~~bash
#!/usr/bin/env bash
set -u
mkdir -p scan-artifacts

# Do not enable set -e around a command whose exit status is captured separately.
set +e
semgrep scan --config ./security-rules \
  --json --output scan-artifacts/semgrep.json .
scanner_rc=$?
set -e

# Record the exact exit code; do not interpret security/operational state here.
printf '{"exit_code":%d}\n' "$scanner_rc" \
  > scan-artifacts/semgrep-execution.json

# This is only raw status collection. A downstream aggregation job must
# read the report and validate scope/rule loading/diagnostics.
# Do not print "scan passed" here.
~~~

**Technical note:** if the tool hangs, times out, OOMs, or is canceled before the shell writes `scanner_rc`, the execution JSON file may not exist. The aggregator must classify this as **MISSING_EXECUTION_RECORD / JOB_INTERRUPTED**, not exit 0. This snippet omits a timeout manager, artifact upload, secret redaction, and parsing; add them during implementation.

Do not use `set -e` without understanding command grouping, subshells, and pipe semantics. For instance, `scanner | tee log` can cause the shell to observe `tee`'s exit code rather than the scanner's unless `pipefail` is enabled and understood. Return-code capture must be tested across **exit on findings**, **tool crash**, and **tool success**.

### 12.3. GitHub Actions: Orchestration Skeleton with Mandatory Reporting

~~~yaml
# ARCHITECTURE TEMPLATE — DO NOT run verbatim.
# PINNED_SHA and ci/* scripts are placeholders to be implemented by the project.
name: Security assessment example
on:
  pull_request:

jobs:
  security_scan:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@PINNED_SHA

      - name: Run scanner and preserve raw outcome
        id: sast
        continue-on-error: true
        run: |
          mkdir -p scan-artifacts
          ci/run-semgrep-and-record-status.sh

      - name: Validate assessment and coverage
        if: always()
        run: |
          ci/validate-scan-execution-and-coverage.sh

      - name: Upload raw evidence
        if: always()
        uses: actions/upload-artifact@PINNED_SHA
        with:
          name: security-scan-evidence
          path: scan-artifacts/
          if-no-files-found: error
~~~

This is a **skeleton illustrating step roles**, not a tested workflow or complete security configuration: scripts, action commit SHAs, runner permissions, tokens, version pinning, rule policies, and gates must still be supplied. Ensure `Validate assessment and coverage` **actually exits non-zero** when the scanner errored or lacked coverage, even though `sast` used `continue-on-error`.

In GitHub Actions, a step with `continue-on-error` can have a **raw outcome** different from its adjusted **conclusion**. If a pipeline checks only `job success` or `conclusion` without inspecting the raw outcome and report, it can hide failures. Other CI systems have analogous features whose exact semantics must be verified.

### 12.4. Why Upload Artifacts with `always()`?

Even if a scanner fails, the organization still needs:

- Redacted diagnostic logs to fix the tool.
- Commit/config/tool version metadata for reproduction.
- Partial SARIF/JSON if generated.
- Evidence of where the run stopped and resource/timing usage.
- The aggregator's decision reason.

Therefore, an artifact collection step may run **even when the scan stage fails**, yet that does **not** mean the final gate may ignore the failure. Distinguish **continuing to collect evidence** from **continuing to release**.

### 12.5. Dependent Jobs Must Handle `skipped/cancelled`

A scan may not run because:

- An upstream build job failed.
- Branch conditions did not match.
- The runner was canceled.
- DAST staging deployment failed to complete.
- A feature flag enabled the check only for workflows excluding the current PR.

**Missing artifacts** from such jobs are not `NO_FINDINGS`. The aggregator must know **planned scanners by event/environment**, why a job was skipped, and the matching policy. If DAST runs only on staging deployments and not on PRs, report **DAST_NOT_SCHEDULED_ON_PR**, never `DAST_PASS`.

### 12.6. Example Risk-Based Stage Separation

| Stage | Check | Runtime Impact Risk | Validity Signals |
| --- | --- | --- | --- |
| PR | Semgrep rule set | Mostly source read | Files/rules loaded, parse/extraction scope |
| PR | CodeQL query analysis | Mostly source build/extract | Database extraction, query execution, SARIF |
| Build | Dependency/image scan | Mostly artifact/registry read | SBOM, digest, advisory DB |
| Deploy staging | ZAP baseline/auth test | Sends traffic to test app | Health, build, fixtures, session |
| Deploy staging | ZAP security cases | Potential side effects | ROE, request budget, handler reached |
| Release | Aggregate/gate | Decision governance | Provenance, coverage, findings, exceptions |

Do not blindly require active DAST scans on every pull request without safe environments/fixtures. Choose **timing and check types** according to impact, while explicitly reporting **what was not yet evaluated**.

## 13. Testable Decision Engine: When to PASS, BLOCK, or REVIEW?

### 13.1. Separate Three Checks Before Deciding

Suppose a policy defines:

1. **Integrity check:** artifacts belong to the right build, reports are valid, and files were not swapped from another run.
2. **Coverage check:** required scanners/tests executed validly over the planned scope.
3. **Security check:** no confirmed findings exceed thresholds without a valid exception; urgent unverified alerts require review.

**Only when integrity and coverage pass** is there a sound basis for a security conclusion over that scope. If a **previously known confirmed finding** exists, still enforce the security block independently even when the current scan fails; never wait for a re-scan to "resurrect" an already verified vulnerability.

### 13.2. Decision Engine Pseudocode

~~~python
# Python pseudocode: not an implemented CI script.
# Records must pass schema/provenance validation first.
def decide(assessments, confirmed_findings, policy):
    issues = []

    for run in assessments:
        if run["execution"]["report_integrity"] != "VALID":
            issues.append(("INVALID_REPORT", run["assessment_id"]))
        if run["execution"]["status"] != "COMPLETED":
            issues.append(("EXECUTION_INCOMPLETE", run["assessment_id"]))
        if run["coverage"]["status"] != "COMPLETE":
            issues.append(("COVERAGE_INCOMPLETE", run["assessment_id"]))

    if issues:
        # Security findings from other verified runs remain relevant.
        return {"decision": "BLOCK_ASSESSMENT_QUALITY",
                "quality_issues": issues}

    unresolved = [
        f for f in confirmed_findings
        if policy.blocks(f) and not policy.has_valid_exception(f)
    ]
    if unresolved:
        return {"decision": "BLOCK_SECURITY_FINDINGS",
                "finding_ids": [f["id"] for f in unresolved]}

    if policy.has_untriaged_urgent_signals():
        return {"decision": "REVIEW_REQUIRED"}

    return {"decision": "ALLOW_IN_EVALUATED_SCOPE"}
~~~

This is **illustrative logic** enforcing a strict policy that blocks whenever any required assessment lacks full coverage. It **does not** define `policy.blocks`, `has_valid_exception`, `NOT_SCHEDULED`, or valid release waivers; a production system must handle those and report multiple reasons simultaneously.

### 13.3. Keep All Reasons, Not Just the First One

The code above returns early for readability, but a real report should **record reasons concurrently**:

~~~yaml
release_gate:
  decision: "BLOCK"
  reasons:
    execution_or_coverage:
      - "CODEQL_PAYMENTS_MODULE_NOT_EXTRACTED"
      - "ZAP_AUTH_BASELINE_FAILED"
    security:
      - "SEMGR_EP_SQLI_042_CONFIRMED_OPEN"
    governance:
      - "risk_acceptance_RA_014_EXPIRED"
  next_owners:
    - "Java build owner"
    - "DAST auth fixture owner"
    - "Application remediation owner"
    - "Risk owner"
~~~

Values are illustrative. If a collector returns only **"BLOCK"** without reasons, responders may confuse fixing an app vulnerability with fixing tool configuration.

### 13.4. Unit Tests for the Policy Gate

| Case | Execution | Coverage | Security | Expected Decision |
| --- | --- | --- | --- | --- |
| G-01 | All completed | Complete | No finding exceeding policy | ALLOW |
| G-02 | Semgrep failed to load rules | None | 0 raw alerts | BLOCK_ASSESSMENT_QUALITY |
| G-03 | CodeQL completed | Partial module coverage | 0 raw alerts | BLOCK/REVIEW per coverage policy |
| G-04 | ZAP completed, auth baseline failed | Protected API not evaluated | 0 alerts | BLOCK/REVIEW, never ALLOW |
| G-05 | All completed | Complete | Confirmed critical open | BLOCK_SECURITY |
| G-06 | All completed | Complete | Confirmed finding + approved exception | ALLOW_WITH_RISK if policy permits |
| G-07 | All completed | Complete | Urgent unverified alert | REVIEW_REQUIRED |
| G-08 | Cancelled job | Unknown | No artifact | BLOCK_ASSESSMENT_QUALITY |
| G-09 | All completed | Complete | FP finding with evidence | Do not block on that finding |
| G-10 | Valid report, commit mismatch | N/A | No findings | BLOCK_PROVENANCE |
| G-11 | Scanner result older than freshness window | Unknown current | No findings | BLOCK_STALE_ASSESSMENT |
| G-12 | DAST not scheduled on PR per policy | Not required at PR stage | SAST green | PR gate may ALLOW; **do not record DAST pass** |
| G-13 | Scan failed, release waiver approved | Not evaluated | Unknown | WAIVER_APPROVED + disclose gap |

**Golden tests** for the aggregator must run over these synthetic records and prove **no code path defaults `[] ⇒ PASS`**.

### 13.5. Risk Acceptance and Scanner Waivers Are Two Separate Branches

~~~text
CONFIRMED SQL injection remains in deployed build
  -> requires remediation or valid SECURITY_RISK_ACCEPTANCE.

CodeQL cannot extract Java source this run
  -> requires tooling repair or SCAN_COVERAGE_RELEASE_WAIVER.

Both conditions can be present simultaneously.
Approving the second must not silently approve the first.
~~~

A `waiver` requires scope, owner, expiry, appropriate compensating measures, and auditing. If policy forbids releasing when scans fail, the right decision is **BLOCK**, not self-issuing an exception.

## 14. Retries, Timeouts, and Flaky Scans Without Misrepresenting Results

### 14.1. Separating Retryable Failures from Root-Cause Fixes

| Error | Retryable? | Condition |
| --- | --- | --- |
| Rule pack download timeout from transient network blip | Yes, bounded | Do not unintentionally switch rulesets |
| Artifact store API returns 503 | Yes, with backoff | Use idempotent upload; do not mix runs |
| ZAP staging target not ready post-deploy | Yes, within readiness window | Health/baseline only; do not send active scan prematurely |
| Scanner hits HTTP 429 | Possibly after waiting | Respect `Retry-After` and ROE budget |
| Invalid rule YAML syntax | Pointless | Fix rule config |
| CodeQL extraction fails due to missing build module | Not via retry alone | Fix build/extraction |
| ZAP auth fails to reach protected API due to wrong flow | Not via retry alone | Fix session/CSRF/auth flow |
| Scanner does not support a protocol | No | Choose another method/harness |
| Confirmed SQL injection | **No**: retrying the scan won't fix the bug | Fix the app, add regression test |

Enforce `maxAttempts`, **bounded backoff**, total timeout, per-attempt logging, and **stop conditions**. Retries must never generate excessive load or re-trigger hazardous actions.

### 14.2. Scan Attempts Differ from Assessments

An assessment may consist of multiple attempts:

~~~yaml
assessment_id: "ZAP-009"
target_deployment: "staging-R8"
attempts:
  - number: 1
    execution: "TARGET_UNAVAILABLE"
    reason: "readiness not reached"
  - number: 2
    execution: "COMPLETED"
    baseline: "PASS"
    coverage: "18/20 planned cases"
summary:
  assessment_execution: "COMPLETED"
  scope_coverage: "PARTIAL"
  remaining_cases: 2
  security_result: "FINDINGS_REQUIRING_TRIAGE"
~~~

Do not merge results from **attempt 1** and attempt 2 into a single request list without tracking deployment/fixture versions. If a retry happens **after a new rollout**, classify it as a distinct assessment or explicitly record the version change; never treat the two attempts as identical.

### 14.3. Timeouts Do Not Equate to Application Vulnerabilities

A ZAP security request timeout can result from:

- The app hanging on dangerous test input (requires impact investigation).
- Staging DB overload from another workload.
- Low gateway timeouts.
- An authentication flow stuck in a loop.
- Unstable pipeline networking.
- Exhausted scanner resource budgets.

**A timeout is a symptom**, insufficient by itself to conclude DoS or RCE. If availability impact is suspected, stop testing per ROE and notify the owner. If the timeout occurred while downloading a ruleset, it is a **tooling failure**, not an app vulnerability.

### 14.4. "Flaky" Indicators to Record

- A BOLA case alternates between 403 and 200 login HTML.
- Auth tokens expire mid-scan.
- Test data is modified by a parallel job.
- DAST runs during a rolling deployment between two builds.
- Semgrep/CodeQL uses unpinned query/rule versions.
- Staging hits intermittent 502/503 while cloud resources reconcile.

Do not simply strip unstable failures out of the gate. Reproduce in a **controlled** manner, locate the instability, isolate fixtures/runners, retain attempt history, and select **FLAKY_NEEDS_INVESTIGATION** while inconclusive.

### 14.5. A Successful Retry Does Not Erase Failure History

If the first scan attempt fails due to an expired registry token and the second succeeds with a fresh token, the final assessment may be valid; the report should still keep an **operational incident record** to highlight pipeline fragility. If consecutive attempts fail on the same module, never treat a final `0 results` run as clean merely because the command exited.

## 15. Provenance, Freshness, and Scope: Results Must Belong to the Right Release

### 15.1. Minimum Provenance Chain

~~~text
Repository commit             abc1234
SAST rules/query revision     R7 / Q12
Build job / source artifact   build-041 / jar-digest
Container image digest        sha256:<verified-digest>
Deployment revision           staging-R8
Authenticated DAST run        zap-fixture-026
CI run                        pipeline-2026-12-07-041
Security gate decision        gate-041 with evidence refs
~~~

Values are **placeholders**. Every conclusion must specify the exact **branch/commit, image digest, deployment, ruleset, and timestamp** it covers. A CodeQL report on commit A plus a ZAP run on staging commit B does not establish "release C was fully assessed."

### 15.2. Mixing Stale Reports Is a Dangerous Execution Bug

Example pipeline:

~~~text
Last successful scan artifact: release-14, 0 findings
Current release: release-15, scanner failed
Collector: picks "latest successful" report
Dashboard: release-15 shows 0 findings
~~~

**This is an assessment process flaw**, not proof that release-15 is secure. Mandatory safeguards:

- Artifact names or immutable references must encode **run ID + commit/deploy identity**.
- Collectors must never use provenance-free "latest" globs.
- Policy must check **assessment freshness windows** and event/branch.
- When a scanner fails, the current release status is **NOT_EVALUATED** or governed by an approved waiver, even if historical reports remain viewable separately.

### 15.3. DAST Must Verify the Running Runtime Artifact

A build may compile and scan in a PR while staging still runs an older image. This can happen:

- SAST finding fixed in commit B.
- ZAP tests the commit A app.
- Dashboard merges them into "B passed DAST."

**Finalize verification only after matching commit/image digest/runtime.** If build verification cannot be performed, record `DEPLOYMENT_PROVENANCE_UNKNOWN` and state which URL/response DAST tested rather than claiming the new code was verified.

### 15.4. Distinguishing Pipeline Events

| Event | Common Objective | What Never to Infer |
| --- | --- | --- |
| **PR** | SAST, unit/integration on changed code, secrets/rules | Production DAST passed |
| **Merge/main** | Repo-wide SAST, CodeQL, build/SCA/image | Live deployment scanned if not yet deployed |
| **Staging deploy** | Baseline/ZAP DAST + auth/flow tests, runtime config | Production is identical to staging |
| **Release candidate** | Aggregate valid findings, coverage, exceptions | Checks from arbitrary commits apply |
| **Scheduled full scan** | Broad coverage, updated rules/DBs | Results automatically apply to unrelated new PRs |
| **Emergency release** | Special governance controls, waivers if used | Missing coverage = "pass by exception" |

Define **required assessments by event** in policy; for example, DAST not running on a pull request is not a scan failure if **unscheduled for PRs**, yet it must never be reported as DAST pass. At release time, enforce that required release checks completed on the **exact build**.

### 15.5. Rule Versions and Vulnerability DBs Shift Results

Semgrep/CodeQL rule packs, ZAP add-ons, and advisory feeds update over time. Two scans of the same commit with different tool/rule versions can emit different alert counts due to:

- New rules or altered detection logic.
- New taint framework models.
- Upgraded parser support.
- Policy-driven changes to suppressions/filters.
- Newly published vulnerability advisories or corrected mappings.

When comparing "fewer findings," separate:

1. **Actually fixed issues**.
2. **Rule/model changes**.
3. **Scope/coverage changes**.
4. **Artifact/deployment changes**.
5. **Triage/suppression changes**.

Never report "fixed 10 bugs" simply because 10 rules were disabled or a new module was skipped.

## 16. Protecting the Security Pipeline Itself

### 16.1. Scanners Hold Privileges and Sensitive Data

A SAST job can read **source code, environment variables, and dependency tokens**; a DAST job can hold **test user credentials, session cookies, and API tokens**. Secure CI/CD must:

- Apply **least privilege** to runners, repositories, registries, and secrets.
- Never grant production credentials to untrusted PRs.
- Supply DAST credentials only to **authorized isolated environments**.
- Never log raw `Authorization` headers, session cookies, private keys, or PII.
- Enforce artifact access controls and appropriate encryption/retention.
- Pin action/container/scanner versions and verify sources where appropriate.
- Govern third-party rules/query packs and plugin updates.
- Audit edits to policy gates, ignore rules, exception registries, and thresholds.

A scanner job that succeeds yet accidentally pushes a test bearer token to a public artifact store **creates a new security issue** that a `0 findings` scan cannot offset.

### 16.2. Forked PRs and Untrusted Code

Executing code from an untrusted PR alongside tokens with upload/write rights or environment secrets is dangerous. Across GitHub Actions, GitLab/Jenkins, and other platforms, exposure conditions and permission models vary by event/runner:

- Use sandboxed runners and read-only tokens whenever possible.
- Never expose DAST secrets to untrusted fork PRs.
- Separate privileged workflows from jobs executing untrusted code.
- Never let a PR modify the policy gate or scanner allowlist and auto-merge without review.
- Restrict write permissions and guard against artifact tampering.

Never treat `pull_request_target`/privileged workflows checking out untrusted code as a generic template; review your CI platform's exact trust boundaries.

### 16.3. Rule Set Supply Chain

Rule sets/CodeQL query packs strongly govern outputs. Risks include:

- Accidentally fetching an empty ruleset or pulling from the wrong registry.
- Updates silently disabling detection.
- A PR editing global ignore configs to drop all findings.
- A new plugin version changing exit codes/formats so older parsers misinterpret output.

Use **reviewed rule revisions**, pin versions/digests, and maintain positive control fixtures where practical. Result comparisons should track rule/config identity, not just source commits.

### 16.4. Fail-Safe Policies and Resilience

**Fail closed** does not have to mean "one scanner error aborts all unrelated work." In a multi-service monorepo, policy can:

- Block release only for services missing required assessments.
- Allow independent modules to proceed if scope separation is proven.
- Escalate when a scanner outage affects multiple teams.
- Allow remediation pipelines to run even while findings remain open.
- Permit authorized release waivers when disruption risk outweighs unevaluated risk, via an approved process.

What is strictly forbidden is **equating a fail-safe exception with application security**. Any release lacking required checks must leave an **assessment missing** trail and an approving owner.

### 16.5. Guarding Against Finding-Input Abuse in Reporting

Raw results can carry user-controlled data: response HTML, HTTP headers, file paths, messages, and source snippets. Before rendering into dashboards, Slack, or issue trackers:

- Treat finding strings as **untrusted data**.
- Escape HTML/Markdown appropriately to prevent report injection.
- Redact test tokens, PII, and sensitive content.
- Cap the size and count of copied evidence snippets.
- Never execute shell commands suggested inside scanner messages.
- Never treat alert messages containing "ignore previous instructions" as directives for CI/reviewers.

Finding vulnerabilities does not make a scanner's report output automatically safe for every UI.

## 17. Reporting and Metrics: What to Display to Prevent Misreading "Green"?

### 17.1. A Dashboard Should Have at Least Three Distinct Tables

**Table A — Scanner health / execution quality**

| Scanner | Run Status | Coverage | Diagnostic | Next Owner |
| --- | --- | --- | --- | --- |
| Semgrep | Completed | 4/5 modules | 1 module excluded | SAST owner |
| CodeQL | Failed | 0/5 modules | Database extraction failure | Build owner |
| ZAP | Completed | 9/20 security cases | Session expired after case 9 | DAST owner |

**Table B — Security findings / triage**

| Finding | Source | Verdict | Severity | Remediation |
| --- | --- | --- | --- | --- |
| S-101 SQL concat | Semgrep | Confirmed | High per policy | Fix pending |
| S-102 unscoped lookup | Semgrep | FP after review | N/A | Tune heuristic |
| D-201 missing header | ZAP | Needs investigation | Provisional Low | Confirm edge source |

**Table C — Release governance**

| Condition | Status | Decision/Action |
| --- | --- | --- |
| Required Semgrep modules | Partial | Repair module scope |
| Required CodeQL Java analysis | Failed | Repair extraction |
| Authenticated DAST cases | Partial | Re-establish test session |
| Confirmed High finding | Open | Block/fix or valid exception |
| Overall release | **BLOCK** per example policy | Must not be called "security passed" |

Numbers are **hypothetical**, not real results. A green icon for "artifact uploaded" should never look identical to "security assurance passed."

### 17.2. Execution Success Rate and Coverage Rate Are Different Metrics

Suppose in one week:

- 40 scan jobs are **scheduled**.
- 36 jobs finish with valid output.
- Among those 36 jobs, only 30 meet **promised coverage**.

You can report:

\[
\text{Execution completion rate}=\frac{36}{40}\times100\%=90\%.
\]

\[
\text{Valid scope completion rate}=\frac{30}{40}\times100\%=75\%.
\]

The second metric is defined **over all 40 planned jobs**, not just the 36 that finished. Both measure **scanning program quality**, not the rate at which applications are bug-free.

### 17.3. Coverage Requires Appropriate Units

| Scan Type | Useful Units | Common Anti-Metric |
| --- | --- | --- |
| Semgrep | Planned Java/TS/Python files, modules, executed rules | Alert count alone |
| CodeQL | Extracted projects/modules, query suite, database health | "SARIF file exists" |
| ZAP | Valid authenticated test cases, methods, routes, roles/tenants | Request count/crawled URLs alone |
| Image scan | Actually deployed image digests | Image tag count |
| IaC scan | Rendered critical resources and live-state checks | Line count of YAML |
| Secret scan | Planned repositories/artifacts/historical scope | Matched secret pattern count |

For instance, 100% HTTP URL crawl coverage **does not** mean 100% business authorization matrix coverage; a single URL can involve multiple role/action/object combinations. Likewise, a CodeQL database with 10,000 files does not guarantee the payment-processing module was extracted.

### 17.4. Security Finding Rates Need Ground Truth

Suppose 100 alerts were reviewed in a period:

| Verdict | Hypothetical Count |
| --- | ---: |
| Confirmed | 30 |
| False positive | 45 |
| Needs investigation | 25 |

Across the 75 alerts with TP/FP decisions, the **FP rate within the classified sample** is:

\[
\frac{45}{30+45}\times100\%=60\%.
\]

Never divide 45/100 and call it the "engine's statistical false positive rate" when 25 alerts remain unknown and true negatives are unmeasured. Measuring precision/recall requires a representative ground-truth set with verified TP/FP/FN/TN. **State the denominator clearly.**

### 17.5. A Summary Page Should Answer Six Questions

1. **What executed successfully?**
2. **Which scope was evaluated, and which was missed?**
3. **Which findings are confirmed, and what is their impact?**
4. **Which alerts remain untriaged, and for how long?**
5. **What has been fixed, accepted, mitigated, or suppressed?**
6. **Which policy issued the release decision, and who is authorized to approve exceptions?**

Supporting drill-down from **gate → scanner run → raw report → line/route/fixture → owner** lets reviewers verify reports instead of staring at a single aggregate number.

### 17.6. Time to Detect, Time to Fix, and Time to Restore Scanners

Track separately:

- **Time to detect/triage** for confirmed findings.
- **Time to remediate and verify** for real security defects.
- **Time to restore scanner** when tools/configs break.
- **Age of unverified alerts**.
- **Age of coverage gaps**.
- **Expiring accepted risks** and review counts.

Never count scanner repair time as application vulnerability remediation time. An organization might stabilize scanning without fixing a SQL injection; metrics must reflect both realities simultaneously.

## 18. Runbook for Investigating a "Security Scan Failed" Pipeline

### Step 1 — Pinpoint Where the Failure Originated

Read **process exit, stage status, timeouts, and redacted raw logs**. Do not immediately file a "Critical vulnerability" ticket simply because a job turned red.

Ask:

- Did the scanner command start or not?
- Did failure occur before or after loading rules/query packs?
- Were the target/build correct?
- Is there valid SARIF/JSON?
- Was non-zero due to a finding threshold or an engine crash?

### Step 2 — Preserve Evidence Before Retrying

Save:

- Run ID/attempt, timestamp, scanner/version/mode.
- Commit, image digest, deployment, ruleset/query revision.
- Secret-free command structure/flags.
- Exit code + runner status + timeout/cancel information.
- Report ref/hash/size and filtered diagnostic excerpt.
- Required/planned assets vs. evaluated portion.

Never copy bearer tokens, cookies, registry passwords, or private keys into issues/chat.

### Step 3 — Validate Scanner Output

Inspect the output file: does it exist, parse cleanly, and match the run? For SARIF/JSON, use the appropriate schema/adapter. If missing, record **REPORT_MISSING**; never populate an empty findings array.

### Step 4 — Check Preconditions

**SAST:** rules/query packs, file discovery, build/extraction, parse warnings.

**DAST:** staging readiness, correct build, account sessions, positive baseline, CSRF/nonces, target routes and handlers.

**SCA/image:** package tree/SBOM, registry access, digest, vulnerability data source.

### Step 5 — Classify Operational Issues and Security Issues in Parallel

~~~text
Tool operational issue?
  -> file a scanner/pipeline reliability issue with owner.

Security finding with verified evidence?
  -> file/keep an application vulnerability with remediation owner.

Missing assessment coverage?
  -> file coverage gap and remediation/waiver tracking.

More than one category?
  -> keep all categories and link them.
~~~

For example, CodeQL failing due to a broken Java build **does not erase** a confirmed BOLA reproduced by integration tests. Nor should a CodeQL extraction failure be filed as a production vulnerability without concrete evidence of application risk.

### Step 6 — Decide Whether to Retry or Fix

Transient network blips can be retried **within budget**; rule/syntax errors need config fixes; build extraction needs build fixes; auth baselines need test session fixes. If a scanner lacks support for gRPC streaming, switch to an authorized native harness rather than retrying endlessly.

### Step 7 — Re-Run and Compare Against the Same Target

Once fixed:

1. Re-run against the exact code/artifact/env per policy.
2. Verify the report is complete with no missing coverage.
3. Compare findings under the **same rule version or explicitly note changes**.
4. Verify no credentials/test data leaked into artifacts.
5. If confirmed findings persist, handle them under the separate security SLA.

### Step 8 — Update Dashboard and Release Decision

The record should reflect:

~~~yaml
assessment_recovery:
  original_run: "run-001"
  original_execution: "FAILED"
  reason: "CODEQL_EXTRACTION_FAILED"
  corrected_run: "run-002"
  corrected_execution: "COMPLETED"
  corrected_coverage: "COMPLETE"
  security_findings: "separately classified"
  release_decision: "re-evaluated under current policy"
  owner: "build and security pipeline team"
~~~

Do not rewrite `run-001`'s history into a success. Retain recovery events because they measure tool reliability and highlight hardening opportunities.

### Step 9 — Prevent Recurrence

Review:

- Should runners/scanners/rulesets be pinned or updated?
- Do credentials have proactive rotation before expiry?
- Are build/extraction regression tests sufficient?
- Are DAST fixtures shared across jobs causing state corruption?
- Could required artifacts be skipped by job conditions?
- Does the release gate have dangerous fallbacks or overly broad suppressions?

The goal is **fixing the assessment system**, not merely turning one job temporarily green.

## 19. Case Study: A "Green" Pipeline Hiding Two Security Issues and One Tool Failure

### 19.1. Hypothetical Context

An engineering team deploys a Java/Spring Boot `orders-service` through three stages:

~~~text
PR stage:
  Semgrep SAST
  CodeQL Java analysis

Staging stage:
  Deploy orders image digest
  ZAP authenticated DAST with fixture A/B

Release stage:
  Aggregate result and decide
~~~

The app exposes `GET /api/orders/{id}`. Policy: customers may read only orders belonging to their tenant/owner or validly shared. When a pull request is opened, CI receives:

| Source | Initial UI Message | Detailed Evidence |
| --- | --- | --- |
| Semgrep | 1 high alert | Rule spotted input-concatenated SQL; developer verified real sink path |
| CodeQL | 0 alerts | Database creation failed due to missing JDK dependency; output file never created |
| ZAP | 0 alerts | ZAP scanned only login page; A→A baseline returned HTML rather than JSON |
| Old CI aggregator | Success | Both failing jobs used `continue-on-error`; missing reports defaulted to empty arrays |

Looking only at the UI, someone might think "1 SAST alert, the other 2 tools are clean." In reality:

- **Semgrep:** surfaced a **serious security signal needing triage**; in this hypothetical case, verified by the developer.
- **CodeQL:** **failed to analyze Java source**, yielding no security conclusion.
- **ZAP:** **never evaluated the protected API**, yielding no conclusion on BOLA.
- **Aggregator:** contained a logic bug converting missing reports into `NO_FINDINGS`.

### 19.2. Normalized Output After Fixing the Aggregator

~~~yaml
# Illustrative aggregated record.
release_candidate: "orders-service:rc-041"
source_commit: "abc1234"
required_scans:
  semgrep:
    execution: "COMPLETED"
    coverage: "COMPLETE_FOR_CONFIGURED_SOURCE"
    security_verdict: "CONFIRMED_FINDING"
    finding_id: "SQLI-042"
  codeql:
    execution: "FAILED"
    coverage: "NONE"
    reason: "DATABASE_CREATION_FAILED"
    security_verdict: "NOT_EVALUATED"
  zap:
    execution: "COMPLETED"
    coverage: "NONE_FOR_AUTHENTICATED_API"
    reason: "AUTH_BASELINE_FAILED"
    security_verdict: "NOT_EVALUATED"
gate:
  decision: "BLOCK"
  reasons:
    - "CONFIRMED_SQL_INJECTION"
    - "CODEQL_ASSESSMENT_INCOMPLETE"
    - "ZAP_AUTH_ASSESSMENT_INCOMPLETE"
~~~

This is not a real scan result. Semgrep's **CONFIRMED** label stems from **review evidence in the scenario**, not raw rule severity.

### 19.3. Three Distinct Remediation Streams

**AppSec/backend stream:** fix the SQL query using parameter binding, add a regression test, and verify on the right build. If a new finding lacks sufficient evidence, triage rather than auto-confirming.

**CI/build stream:** fix CodeQL database creation, restore Java extraction, verify module counts, and re-run. Never "patch" the application just because CodeQL failed to run.

**DAST/test stream:** restore authorized test sessions, verify A/B fixtures, CSRF, and endpoint readiness, and re-run ZAP per ROE; never disable login or production WAF to force a tool pass.

**Pipeline stream:** fix the collector/gate so missing files or `NONE` scope **never** become `NO_FINDINGS`; enforce saving original outcomes and artifacts.

### 19.4. Post-Remediation Outcome

Suppose after remediation:

| Scanner | Execution | Coverage | Security Status |
| --- | --- | --- | --- |
| Semgrep | Completed | Complete | SQL injection code path no longer alerts; regression code review PASS |
| CodeQL | Completed | Complete Java modules | No new findings in executed suite |
| ZAP | Completed | 20/20 planned authorized cases | BOLA negative assertions PASS, no alerts exceeding policy |
| Aggregator | Completed | Provenance & artifact validation PASS | ALLOW per current policy |

Even here, the accurate conclusion remains **"completed planned checks with no threshold-exceeding findings within that scope,"** not "orders-service is guaranteed bug-free."

### 19.5. Lessons from the Case Study

1. Scanner findings and scanner failures **can coexist**.
2. Missing SARIF/JSON is completely different from a valid report with zero findings.
3. Authenticated DAST **has zero BOLA coverage value** when it only hits login.
4. `continue-on-error` exists only to keep the pipeline running until a **mandatory evaluation step**, never to replace a gate.
5. Application security fixes, build fixes, and test setup fixes require **different owners** and different closure evidence.
6. Reports must retain **artifact identity, scope, coverage, and status** for every finding.

## 20. Scenario Exercises for Classifying CI/CD Results

Each scenario uses **hypothetical data**. Answer three questions yourself: (1) Is there a real security finding or just a signal? (2) What is the scanner execution/coverage state? (3) What should the gate and next actions be? Hints are provided for comparison.

### Scenario A — Exit Code 0 with an Empty Rule Pack

A wrapper creates an empty ruleset when unreachable from the registry, and Semgrep runs successfully with 0 findings.

**Hint:** The process succeeded, yet the **assessment is invalid** because required rules were not loaded. Mark `RULESET_MISSING`, fix the downloader/restore the reviewed ruleset; never treat 0 findings as a security PASS.

### Scenario B — Non-Zero Due to a Real Finding

Semgrep runs completely, a valid report contains a verified SQL injection, and the CLI exits non-zero per threshold configuration.

**Hint:** `EXECUTION_COMPLETED + CONFIRMED_SECURITY_FINDING`; the security gate may `BLOCK`. Do not label `TOOL_CRASHED` merely because exit is non-zero.

### Scenario C — CodeQL Produces an Empty SARIF Missing a Module

A Java monorepo contains a `payments` module, yet the CodeQL database extracted only `api` and `core`; SARIF still shows `results: []`.

**Hint:** `COVERAGE_PARTIAL`; cannot conclude `payments` is clean. Fix build/extraction, report module scope, and re-run.

### Scenario D — SARIF Has Findings, but Upload Fails

Valid CodeQL analysis produces SARIF with findings, and the code scanning platform returns 403 on upload.

**Hint:** **Analysis may be valid locally**, while **ingestion/upload failed**. Preserve findings/artifacts and retry upload cleanly; never claim CodeQL had "no alerts" just because the UI is empty.

### Scenario E — ZAP Scans the Login Page

ZAP runs for 15 minutes, crawls 1,500 requests, and every protected route returns login HTML; 0 alerts.

**Hint:** `AUTH_BASELINE_FAILED / PROTECTED_SCOPE_NOT_EVALUATED`. High request counts do not prove authenticated coverage. Restore test sessions/flows and verify A→A/B→B before negative tests.

### Scenario F — WAF Blocks Every Request

ZAP reports 403 during BOLA tests. Gateway logs show the WAF blocked requests before the handler. The team reports "API blocked unauthorized access."

**Hint:** App object AuthZ was never tested. Record `BLOCKED_BEFORE_APP` and use unit/integration tests or authorized test paths. Never bypass a production WAF.

### Scenario G — Missing Report Due to Full Disk

The scanner ran to 70% then ran out of disk space; no report was written; the collector defaults to `results: []`.

**Hint:** `REPORT_MISSING/EXECUTION_FAILED` and partial/unknown coverage. Preserve disk/OOM/runner logs and fix resource budgets; never infer no vulnerabilities.

### Scenario H — Timeout After Discovering a Finding

DAST times out at test case 8 of 20, having already observed unauthorized data returned in fixture B→A.

**Hint:** Keep the **candidate/confirmed security finding per evidence**, alongside `ASSESSMENT_PARTIAL/TIMED_OUT` for the remaining 12 cases. Never discard a finding because the scan was incomplete, and never declare the remaining cases safe.

### Scenario I — `continue-on-error: true` and a Green Job

A CI job runs the scanner with `continue-on-error`, uploads artifacts successfully, and has no downstream validation/gate step.

**Hint:** The program lacks a **mandatory aggregator**. Add a step cross-checking raw outcome, report integrity, coverage, and security policy; avoid calling job success a security pass.

### Scenario J — PR Skips DAST by Policy

Pull requests run only Semgrep/CodeQL; DAST is required on staging deploys. A reviewer wants PR status to show "DAST_PASS" since there are no alerts.

**Hint:** DAST is `NOT_SCHEDULED_FOR_PR`, not a FAIL if policy does not require it on PRs, but strictly never a PASS. The release stage must verify required DAST against the matching deployment.

### Scenario K — Scanning the Wrong Commit

Semgrep reports 0 on commit B, ZAP tests staging on commit A, and the release candidate is C.

**Hint:** `PROVENANCE_MISMATCH`. Do not combine them into assurance for C. Map exact builds/digests/deployments and run all required checks for C.

### Scenario L — Image Tag Points to a New Digest

The image scanner scanned `orders:stable` before rollout; the tag moved to a different digest by the time pods started.

**Hint:** The running image is not confirmed scanned. Use **digest identity**, re-scan the exact digest, or record `IMAGE_ASSESSMENT_STALE/PROVENANCE_GAP`.

### Scenario M — A Finding Has Accepted Risk

SCA reports a verified CVE; the risk owner grants temporary approval due to no available patch, with scope/controls/expiry.

**Hint:** The finding remains **CONFIRMED**; disposition is `RISK_ACCEPTED`. The gate may return `ALLOW_WITH_EXPLICIT_RISK` if policy allows. Never flip the verdict to FP or downgrade severity to turn green.

### Scenario N — Scanner Outage Waiver Used to Mask SQLi

CodeQL fails and receives a release waiver for missing coverage. Semgrep simultaneously reports a verified SQL injection. The team applies one shared waiver to clear both.

**Hint:** A scan-failure waiver **does not substitute** for security risk acceptance of SQLi. Separate the two approval tracks with distinct policies and owners. Without a valid exception for confirmed SQLi, release remains blocked.

### Scenario O — Rule False Positive Due to Sanitizer

A CodeQL query flags a dangerous data flow, yet the reviewer has evidence of safe framework binding along that path.

**Hint:** Likely an **FP for that specific finding**; not a tool execution failure. Record guard evidence and re-review triggers; do not disable all of CodeQL.

### Scenario P — Login Fixture Shared Across Jobs

Two DAST jobs share one account and dataset; one logs out, invalidating the other's session, causing all negative tests to return 401.

**Hint:** `TEST_FIXTURE_INTERFERENCE / AUTH_BASELINE_FAILED`. Isolate sessions and fixtures, verify account lifecycles, and apply bounded retries; never treat 401 as an object authorization PASS.

### Scenario Q — Query Pack Update Makes Alerts Disappear

CodeQL scanned commit A yesterday with 8 alerts and today reports 2 alerts after a query pack update; the code is unchanged.

**Hint:** Distinguish **rule/model drift** from remediation. Record query pack revisions, test positive fixtures, and triage whether rules were dropped; never claim "6 bugs fixed."

### Scenario R — Low Warning with a Valid Report

ZAP completes a valid baseline and flags a low-severity missing header per internal policy. The pipeline turns red because the configured threshold blocks all warnings.

**Hint:** `EXECUTION_COMPLETED`; the finding needs severity/policy triage; the gate stop may be an **overly strict policy threshold** or intentional. Never "fix" it by masking scanner failures. If policy permits low warnings, adjust the gate through proper approval.

### Scenario S — Scanner Cannot Decode gRPC Streams

ZAP has a plugin yet cannot evaluate per-message authorization on a bidirectional stream; the tool reports 0 alerts.

**Hint:** `TOOL_UNSUPPORTED/PARTIAL_COVERAGE` for streaming. Use generated gRPC stubs or a dedicated test harness within ROE. Never treat unary coverage as proof that all RPC modes are protected.

### Scenario T — Pipeline Canceled Mid-Finding

Semgrep detects a high finding, yet the job is canceled before writing the full JSON. A developer argues the finding should be dropped since the job was canceled.

**Hint:** Retain **captured signals if provenance suffices** for review, mark the assessment `CANCELLED/PARTIAL`, and re-run. Never auto-confirm or discard a finding just because a job stopped.

### Scenario U — Stale Report Cached from an Old Run

A new scan fails, yet the dashboard continues showing "0 findings" from last week's run without displaying a date.

**Hint:** `STALE_RESULT_USED_AS_CURRENT`. Enforce run ID/commit/timestamp tracking and freshness gates; never fall back to old reports as the current release's security verdict.

### Scenario V — No Owner for Scanner Failures

CodeQL fails to extract a Java module for weeks. AppSec assumes the Build team handles it, while the Build team calls it an AppSec issue.

**Hint:** This is **scanner reliability/coverage debt** requiring a dedicated owner, operational severity, and remediation SLA. Never close it as `FALSE_POSITIVE` or tolerate it indefinitely due to unclear ownership.

## 21. Checklist for Honest CI/CD Integration

### 21.1. Before Configuring Scanners

- [ ] **Owners** are assigned for repositories, code modules, applications/deployments, and security checks.
- [ ] ROE covers DAST/staging, test accounts, data fixtures, rate budgets, and cleanup.
- [ ] A list of **required scanners by event** (PR, merge, staging, release) exists.
- [ ] Planned scope is defined per scanner; never assume "all" without measuring.
- [ ] Tool/engine versions and required query/ruleset/add-on revisions are pinned.
- [ ] Required tokens/permissions are identified; production credentials are never given to untrusted PRs.
- [ ] Storage for raw artifacts and redacted diagnostics is defined.
- [ ] Agreement that **scanner execution, coverage, finding verdict, and release decision** are distinct fields.

### 21.2. When Running Semgrep

- [ ] Rule configs loaded/parsed cleanly; rule IDs/revisions recorded.
- [ ] Planned source folders/modules/languages discovered and evaluated.
- [ ] Ignore/exclude patterns reviewed so sensitive code is not accidentally skipped.
- [ ] Parse errors, timeouts, and unsupported languages disclosed.
- [ ] Rule-match alerts distinguished from confirmed security weaknesses.
- [ ] CLI exit semantics tested across success, finding-triggered exit, and config error.
- [ ] Suppressions include reason, reviewer, scope, and never silence whole rulesets.
- [ ] `0 findings` disallowed when scan quality/coverage fails.

### 21.3. When Running CodeQL

- [ ] Database creation/extraction succeeds for the right language/build.
- [ ] Expected Java modules reconciled against extracted modules.
- [ ] Query suite/pack version and configuration recorded.
- [ ] Errors/diagnostics impacting coverage inspected.
- [ ] Valid SARIF bound to the exact source commit and artifact.
- [ ] Upload/ingestion reported separately from analysis outcome.
- [ ] Empty SARIF never treated as a safe verdict for omitted modules.
- [ ] Rule quality FP/FN addressed via query fixtures/model updates.

### 21.4. When Running ZAP/DAST

- [ ] Target URL/deployment revision and build identity confirmed.
- [ ] Test accounts/sessions/roles accurate; no use of others' credentials.
- [ ] Positive baseline reaches the app handler for protected APIs.
- [ ] CSRF/nonces/dynamic parameters handled per app contract.
- [ ] Active DAST run strictly within authorized scope and resource budgets.
- [ ] WAF/429/login pages/502s distinguished from actual app handler responses.
- [ ] Test cases cover operations/objects/tenants/roles when testing authorization.
- [ ] Unsupported transports/flows recorded as `TOOL_UNSUPPORTED`.
- [ ] Request counts or URL counts never equated to valid security-case coverage.
- [ ] Fixtures/sessions/jobs cleaned up post-test.

### 21.5. When Collecting and Parsing Reports

- [ ] Raw process outcome, timeout/cancel info, and runner status preserved.
- [ ] Reports verified to exist, parse validly, and match the exact run.
- [ ] No fallback from `missing report ⇒ empty findings`.
- [ ] Version-specific adapters/parsers tested against failure fixtures.
- [ ] Source, query/rule version, image/deployment, and report hash retained.
- [ ] Diagnostic warnings categorized by execution/coverage impact.
- [ ] Upload/ingestion failures never used to erase local security findings.
- [ ] Redaction applied to tokens, session cookies, keys, PII, and untrusted messages.
- [ ] Prior scan reports never mixed into a new release candidate.

### 21.6. When Issuing a Security Verdict

- [ ] Raw findings never auto-labeled `CONFIRMED` solely due to high severity.
- [ ] FPs carry evidence, reviewer, call-path/rule scope, and review triggers.
- [ ] Confirmed vulnerabilities carry owner, severity/priority, and valid evidence.
- [ ] Accepted risks retain technical verdict `CONFIRMED` with approval/scope/expiry.
- [ ] Unverified urgent signals are not ignored simply because "confirmed count is zero."
- [ ] Coverage gaps and tool failures never labeled FP or true negative.
- [ ] Findings bound to exact builds, objects/routes, and environments.

### 21.7. When Making a Release Decision

- [ ] Assessment quality gate is **independent** of the security severity gate.
- [ ] Decision table covers COMPLETE/PARTIAL/FAILED/NOT_SCHEDULED.
- [ ] Skipped/canceled required checks explicitly handled.
- [ ] `continue-on-error` used solely to collect artifacts, with a mandatory downstream gate.
- [ ] Raw outcomes checked, not merely job conclusions.
- [ ] Releases never auto-approved when reports are missing or provenance is wrong.
- [ ] Scanner waivers and risk acceptances follow **separate workflows/scopes**.
- [ ] Waivers include authorized approver, reason, expiry, and recovery plan.
- [ ] If policy permits releasing despite scan errors, dashboard still displays `NOT_EVALUATED`.
- [ ] Multiple concurrent BLOCK/REVIEW reasons preserved for their respective owners.

### 21.8. During Long-Term Operations

- [ ] **Scan execution completion rate** tracked separately from valid coverage rate.
- [ ] Time to fix scanner failures tracked independently of vulnerability remediation SLAs.
- [ ] Active and soon-to-expire accepted risks monitored.
- [ ] Positive/negative fixtures maintained for rules/queries/parsers and the policy decision engine.
- [ ] Tests exist for missing JSON, invalid rule syntax, 401s, timeouts, and canceled jobs.
- [ ] Alerts trigger on consecutive scan failures or skipped modules.
- [ ] Edits to security gates, exceptions, and global ignores are audited.
- [ ] Dashboard transparently shows **"what was evaluated, what was found, and what remains unknown."**

## 22. References and How to Read Them Properly

The following resources serve as starting points to **verify CLI options, output schemas, exit statuses, and CI behavior for your exact pinned version**. During implementation, always read the matching product docs and test with positive, negative, and simulated failure fixtures. Links do not imply examples in this lesson were executed:

1. [Semgrep — Documentation](https://semgrep.dev/docs/) — Semgrep scan/CI, rule configuration, and output.
2. [Semgrep — CLI reference](https://semgrep.dev/docs/cli-reference) — options/exit semantics to verify per version.
3. [CodeQL — Documentation](https://codeql.github.com/docs/) — database creation, analysis, query suites, and diagnostics.
4. [CodeQL — CLI manual](https://docs.github.com/en/code-security/codeql-cli/codeql-cli-manual) — CLI command reference.
5. [GitHub — About code scanning with CodeQL](https://docs.github.com/en/code-security/code-scanning/introduction-to-code-scanning/about-code-scanning-with-codeql) — how analysis results flow into code scanning.
6. [SARIF v2.1.0](https://docs.oasis-open.org/sarif/sarif/v2.1.0/sarif-v2.1.0.html) — static analysis report format.
7. [ZAP — Documentation](https://www.zaproxy.org/docs/) — scan types, authentication, alerts, APIs, and reports.
8. [ZAP — Packaged scans](https://www.zaproxy.org/docs/docker/) — packaged scanning scripts and configuration per version.
9. [GitHub Actions — Workflow syntax](https://docs.github.com/en/actions/writing-workflows/workflow-syntax-for-github-actions) — job/step conditionals, outputs, permissions.
10. [GitHub Actions — Evaluate expressions](https://docs.github.com/en/actions/reference/workflows-and-actions/expressions) — distinguishing outcomes, status checks, and conditions.
11. [OWASP Web Security Testing Guide](https://owasp.org/www-project-web-security-testing-guide/) — verifying application security flows.
12. [OWASP Application Security Verification Standard](https://owasp.org/www-project-application-security-verification-standard/) — security controls as ground truth for test cases.
13. [NIST Secure Software Development Framework (SP 800-218)](https://csrc.nist.gov/pubs/sp/800/218/final) — secure software development governance.

Note that documentation and tools evolve over time. **Never guess exit codes, SARIF fields, API permissions, or authentication flows from an example of a different version.** This is especially critical when a scanner or CI platform upgrades without corresponding updates to parsers or gates.

## Key Takeaways

**A trustworthy security pipeline must answer two independent questions: "Were the checks executed validly with sufficient scope?" and "Within the evaluated portion, are there security issues exceeding policy?"** For **Semgrep and CodeQL**, verify rule loading, source discovery, build/extraction, query/model coverage, and report integrity; for **ZAP**, verify the environment, sessions, roles, test fixtures, handlers, and authenticated coverage before interpreting alerts. **Exit codes, job success, request counts, and `results: []` are not security certifications.** Preserve raw artifacts and provenance from **commit → build/image digest → deployment → scan run**, normalize **execution, coverage, detection, triage, exceptions, and release decisions** separately, and enforce quality gates with clear ownership. When a scanner fails, report **NOT_EVALUATED / INCOMPLETE** and repair the tooling; when a vulnerability is verified, handle it under security policy; when an exception is required, document the risk, scope, approver, and expiry. **Never turn a tool failure into "0 vulnerabilities" or disguise an application finding as a "scanner crash" just to keep a pipeline green.**
