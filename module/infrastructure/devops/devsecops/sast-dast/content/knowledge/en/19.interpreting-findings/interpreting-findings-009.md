# Distinguishing an Empty Report Due to No Vulnerabilities from an Incomplete Scan

A security pipeline finishing with **“0 findings”** can give developers a sense of relief. Yet the number 0 also appears when a tool finds no files, fails to load rules, builds a CodeQL database from the wrong source, when OWASP ZAP sees only the login page, when an authentication session expires, or when a scan process aborts and the system still writes an empty JSON file.

Those two outcomes **are not equivalent**:

- **Zero alerts detected within a successfully tested scope** is a meaningful observation, though it does not prove the software has zero vulnerabilities.
- **Failing to execute the intended checks** is an analysis quality failure (**analysis incomplete**), which must never be converted into a safety signal.

The lesson **“Distinguishing an Empty Report Due to No Vulnerabilities from an Incomplete Scan”** belongs to the **Interpreting Findings** chapter of the **DEVSECOPS_SAST_DAST** module. The module helps distinguish **SAST** (source code analysis) from **DAST** (testing a running application), use results to verify weaknesses, handle false positives, and integrate Semgrep, CodeQL, and OWASP ZAP into CI/CD. In this lesson, we learn how to **read results together with coverage and scan health evidence**, rather than looking at alert counts alone.

> **Core principle:** A `0 findings` report is meaningful only when you prove **the right target was checked, the right checks actually ran, and the output data was exported completely**. Without that proof, record **insufficient data to conclude**, never “security PASS”.

## Learning Objectives

After this lesson, you will be able to:

1. Clearly distinguish **zero findings**, **no scan**, **partial scan**, **scanner failure**, **filtered results**, and **confirmed clean within tested scope**.
2. Assemble an evidence package from **expected targets, rules executed, reached sources/routes, authentication, execution duration, and report output**.
3. Spot empty reports caused by Semgrep missing files, unloaded rules, ignored files, or inapplicable rules.
4. Spot CodeQL building databases missing code, failing builds/extractions, or running query suites lacking the expected checks.
5. Spot ZAP failing to crawl, seeing only `401/403/302`, losing sessions, misconfiguring scope, skipping passive/active checks, or leaving API endpoints undiscovered.
6. Inspect JSON/SARIF outputs for **structure and execution status**, not merely counting elements in `results`.
7. Design **preflight checks, execution gates, and report gates** for CI/CD following **fail-closed when analysis is incomplete**.
8. Use **safe positive controls/synthetic fixtures**, scope verification, and sanitized logs to prove scanners actually operated.
9. Triage false positives, false negatives, and coverage gaps into evidence-backed conclusions.
10. Write reports explicitly stating **what was tested, what was not tested, which tools ran, and remaining limitations**.

## 1. Why Is “0 Findings” an Ambiguous Result?

A JSON file may contain:

```json
{
  "results": []
}
```

Yet **that structure by itself does not tell you**:
- Did the tool actually start?
- How many rules/queries were loaded?
- How many files or HTTP operations were actually tested?
- Were there parse/build/authentication errors?
- Did any rules match the target's language/framework?
- Did it time out midway or complete?
- Was the report filtered, suppressed, or read from the wrong file?
- Which code revision or deployment does this report belong to?
- Were critical parts excluded from scope?

Therefore, never label an application **“secure”** solely based on file size or an empty `results` array.

### 1.1. Four Easily Confused Situations

| Situation | Surface Symptom | Reality | Status to Record |
| --- | --- | --- | --- |
| SAST scanned the right files, rules ran, no matches | `results: []` | Nothing detected under **executed rules and source scope** | **NO_FINDINGS_IN_SCANNED_SCOPE** |
| Semgrep scanned 0 files due to ignore config | `results: []` | No matching source analyzed | **NO_COVERAGE** |
| CodeQL queried a database missing a module | `runs[].results: []` | Analyzed only **part of the source** | **PARTIAL / INCONCLUSIVE** |
| ZAP crawled only the login page, missed private APIs | `alerts: []` | Private endpoints untested | **AUTH_COVERAGE_GAP** |

Not every tool emits these exact labels. These are **recommended internal reporting statuses**; build adapters translating real logs/artifacts from each tool.

### 1.2. Distinguishing “None Observed” from “None Exist”

**None observed** is an observation under specific conditions.

**None exist** is a far broader claim requiring proof nearly impossible to achieve with a finite scanner set. Even when tools run properly, they can only detect flaws covered by:
- Supported rules/queries.
- Analyzed languages and frameworks.
- Extracted source code or reachable application surfaces.
- Observable data and states.
- Authentication, privileges, features, and environment state at runtime.

Proper phrasing: **“Zero new findings under rule set X, across 142/142 expected files, at commit Y; limitations Z remain.”** Never write **“The application has no vulnerabilities.”**

## 2. Six Statuses to Distinguish When Reading Results

A CI system should use at least these conclusion categories:

| Internal Status | Condition | Handling |
| --- | --- | --- |
| **NOT_RUN** | Job never started or was skipped before the scanner | Never count as pass; determine why |
| **SCANNER_ERROR** | Tool failed on config, rules, build, queries, or execution | Fix pipeline and re-scan |
| **NO_COVERAGE** | Tool ran yet never touched target subjects | Fix scope/discovery/source |
| **PARTIAL_COVERAGE** | Partial check completed, missing mandatory parts | Mark missing parts inconclusive |
| **COMPLETED_WITH_FINDINGS** | Ran within full conditions, alerts present | Triage, confirm, or dismiss with evidence |
| **COMPLETED_NO_FINDINGS** | Ran within full scope; zero alerts | Record **no findings in tested scope** |

You may also define **COMPLETED_WITH_ACCEPTED_GAPS** when the organization explicitly accepts exclusions with owner sign-off. **Conditional acceptance** does not turn untested areas into tested ones.

### 2.1. Two Independent Axes: Scan Health and Findings

| Analysis Health | 0 Findings | Findings Present |
| --- | --- | --- |
| **Completed full expected scope** | 0 is meaningful within scope | Triage findings |
| **Missing scope/rules/session or errored** | **Inconclusive** | Triage observed findings and fix coverage |
| **Did not run** | Cannot conclude | Findings may be stale artifacts; verify provenance |

**Having findings does not prove the overall scan succeeded.** A tool crashing midway may still emit a few findings from what it saw; report both findings **and** completion level.

## 3. Seven Layers of Evidence for a Trustworthy Scan

When a report is empty, verify along this chain:

1. **Identity:** did the job run on the exact commit, branch, image, target environment, and scan ID?
2. **Startup:** did the scanner actually start and load configuration properly?
3. **Rule readiness:** were the expected rules/queries/plugins loaded and enabled?
4. **Target discovery:** were target files/modules/hosts/routes/operations discovered?
5. **Reachability:** did the tool read, build, compile, log in, or send requests to **the right checkpoints**?
6. **Execution completion:** did checks finish without timeouts, crashes, skips, or silent recoveries?
7. **Report integrity:** does the artifact belong to the right run, match the format, avoid silent filtering, and record all findings and errors?

```mermaid
flowchart TD
  A["Right scan ID / commit / environment?"] --> B{"Scanner started?"}
  B -- "No" --> X["NOT_RUN"]
  B -- "Yes" --> C{"Rules/queries/plugins loaded?"}
  C -- "No" --> E["SCANNER_ERROR / NO_COVERAGE"]
  C -- "Yes" --> D{"Target files/operations reached?"}
  D -- "No" --> E
  D -- "Partial" --> P["PARTIAL_COVERAGE"]
  D -- "Sufficient" --> F{"Execution completed error-free?"}
  F -- "No" --> P
  F -- "Yes" --> G{"Report matches run and unfiltered?"}
  G -- "No" --> E
  G -- "Yes" --> H{"Finding count > 0?"}
  H -- "Yes" --> I["Triage findings"]
  H -- "No" --> J["NO_FINDINGS within tested scope"]
```

**Every branch requires evidence.** “Expected” file counts or “required” routes come from project-owned manifests/architecture, never guessed from an empty report.

### 3.1. Defining Minimum Evidence

| Layer | SAST Semgrep | SAST CodeQL | DAST ZAP |
| --- | --- | --- | --- |
| Identity | Commit, config/rule IDs | Commit, database, suite | Image digest, target, scan ID |
| Startup | CLI exit/logs | DB creation/analysis logs | Startup/API, context, proxy |
| Rule readiness | Config and rule matchers | Query pack/suite actually executed | Passive/active rules, policy |
| Discovery | Files scanned/skipped | Files/modules extracted | URLs/operations, SPA/API discovery |
| Reachability | AST/taint path parsing | Build/extraction success | Proper auth, handler, method, role |
| Completion | Errors, timeouts | Extraction/query failures | Spider/scan progress, lost auth |
| Report integrity | JSON/SARIF matching run | SARIF runs/results/notifications | JSON/HTML alerts + execution logs |

Never use **a single generic metric** to stand in for all seven layers.

## 4. Establishing “Expected Scope” Before Scanning

You cannot recognize 0 files as wrong unless you first know **how many files were expected**. Likewise, you cannot know ZAP missed a private API if no operation inventory was ever recorded.

### 4.1. SAST Expected Scope

Build from repository/build manifests:
- Source roots that must be scanned.
- In-scope languages/frameworks.
- Modules/packages and build targets.
- File types counted; generated/vendor files may be excluded with rationale.
- Relevant rule groups/taint policies.
- Mandatory paths (e.g., controllers, security configs).
- Modules modified in a PR.
- Approved exclusions.

**Avoid rigid fixed file counts** if a repo evolves quickly. Compare **actual scan inputs** against a versioned inventory or owner-approved minimum criteria.

### 4.2. DAST Expected Scope

Derive from:
- OpenAPI/GraphQL schemas.
- Route × HTTP method inventory.
- Critical pages and workflows.
- Required test principals: anonymous, buyer, support, admin.
- Tenants and object fixtures.
- New entrypoints in the release.
- Feature flags, staging deployments, and gateway rewrites.
- Cookie-issuing paths, SSO callbacks, and workers if applicable.
- High-side-effect routes excluded with clear rationale.

**Crawling 100 URLs** does not mean **testing 100 operations**. `GET /orders` and `POST /orders` share a path yet are two distinct operations; `/graphql` can contain dozens of queries/mutations.

### 4.3. Scanner Support Scope Differs from Product Scope

A tool may lack full support for:
- A newer language/version in source code.
- Macros/generated code or custom frameworks.
- GraphQL subscriptions or WebSocket messages.
- Client-side JavaScript workflows in SPAs.
- Complex auth states/CSRF/SSO flows.
- Non-public service-to-service operations.
- Multi-role business-logic authorization.

Parts **untestable by that tool** must be documented as gaps or covered by other tools/tests; never conclude safety because the tool reported nothing.

## 5. Why Exit Code 0 Does Not Prove a Successful Scan

A CLI may return exit code `0` when **execution succeeded by the tool's definition**, even if vulnerabilities were found; or a CI wrapper may allow continuing after errors.

Conversely, a non-zero exit code can occur because:
- Findings exceeded a policy threshold.
- Rule/config error.
- File parse/build error.
- Network/scanner error.
- Report exporter error.
- Timeout/kill signal.
- Other cases depending on version and flags.

**Read the exact exit-code contract of the command and flags executed**, never equating:
- `exit code = 0` with “no vulnerabilities”;
- `exit code != 0` with “vulnerability detected”.

### 5.1. Mistake: Forcing Pipelines “Always Green”

```bash
# Anti-pattern example: hides scanner failures from job status.
semgrep scan --config security/rules/ . || true
```

`|| true` makes the shell step succeed even if the scanner crashed. Similarly, a CI job with `continue-on-error` shows downstream **green**.

Continuing after certain errors is not always wrong: teams may wish **not to block releases on untriaged findings**. Yet **analysis completion status** must stay separate from **finding handling policy**, preserving full evidence and never turning scanner failures into “0 issues”.

### 5.2. A Build Can Produce a Report File Even When the Scanner Failed

Situations:
- CI creates `report.json` via `echo '{}'` before scanning.
- Scanner writes a partial file then crashes.
- Step downloads a stale artifact because filenames omit run IDs.
- Report merger silently drops malformed input files.
- Report parser catches an exception and returns `[]`.
- Pipeline reads the wrong path or workspace.

**File existence** does not prove it came from the **current scan run**. Store scan ID, timestamp, commit, tool version, and execution metadata.

## 6. Semgrep: 0 Results Can Come from 0 Files

Semgrep scans source via rules/policies. A JSON report with empty `results` can be completely valid, yet you must simultaneously verify **config, rules loaded, scanned paths, skipped paths, and errors**.

### 6.1. Illustrative Result Structure

```json
{
  "results": [],
  "errors": [],
  "paths": {
    "scanned": ["src/controllers/OrderController.java"],
    "skipped": []
  },
  "version": "version-recorded-in-run"
}
```

This is an **abbreviated example**, not a fixed schema across all Semgrep versions. Exact fields/branches vary with CLI version, output mode, and flags; pipelines must validate against their actual schema.

The snippet suggests **at least one file** was examined in the emitted scope, yet it is **insufficient** to tell which rules ran, whether rules matched Java files, and whether other critical files were covered.

### 6.2. Reasons Semgrep Misses Expected Scans

| Cause | Symptom | How to Verify |
| --- | --- | --- |
| Wrong working directory (cwd) | Files live in another folder | Print cwd and scan roots from CI |
| Files ignored | Listed in `paths.skipped` or diagnostics | Check ignore policies and exclude scope |
| Rules for wrong language | 0 matches on Java repo using Python rules | Compare rule `languages` against file types |
| Rules failed to load | Config/parse warnings | Check stderr, config errors, and rule counts |
| No files found | Empty `paths.scanned` | Check checkout/submodules/build sources |
| Files hit size/complexity limits | Skipped due to limits | Record skip reasons; check critical files |
| Unsupported syntax | Parse errors | Inspect `errors` and parser version |
| Scanned only changed files | Other files untouched | Check PR diff policy vs scheduled full-scan |
| Rules disabled/suppressed | Matches absent from final report | Compare raw results vs policy |
| Results filtered by severity | Aggregated report empty | Inspect raw JSON before filtering |
| Tool timed out / killed mid-run | Empty or missing artifacts | Inspect exit status, logs, and runtime duration |

If `paths.scanned` omits committed target files, treat it as a **coverage gap** despite 0 findings.

### 6.3. Running Semgrep While Retaining Required Metadata

Illustrative command on an authorized repository:

```bash
semgrep scan \
  --config security/rules \
  --json \
  --output semgrep-results.json \
  .
```

Assumes `security/rules` exists and the CLI matches. Beyond JSON, pipelines should capture:
- Exit status of **the scan command itself**, not a trailing `cat` or report parser.
- Tool version and config path/revision.
- Secret-redacted stdout/stderr.
- Source root and commit.
- File counts/paths scanned, skipped, and errors.
- Whether expected rule IDs or rule policies actually loaded.
- Timeout limits and completion status.

There is no need to log entire source files or findings containing sensitive data.

### 6.4. Semgrep Reporting 0 on an Empty Directory

```text
Expected:
  src/controllers/
  src/services/
  src/security/

Actual scanner input:
  build/reports/
  (no Java/Python code)

Result:
  0 findings
```

**Conclusion:** `NO_COVERAGE`, not PASS. Likely caused by CI running in the wrong working directory or an incomplete repo checkout.

## 7. Semgrep: Loaded Rules May Still Not Apply to the Source

Simple illustrative rule:

```yaml
rules:
  - id: training.java.review-sql-string-concatenation
    languages: [java]
    severity: WARNING
    message: "Review SQL built from concatenated values"
    pattern: $QUERY + $INPUT
```

This rule is **extremely broad and intended solely to teach reading configuration**, not an accurate SQL injection detector. It matches many string concatenations unrelated to SQL.

If a repository contains only JavaScript, the Java rule above yields no meaningful coverage. If Java source contains other weaknesses unmodeled by this pattern, `0 findings` says nothing about them either.

### 7.1. Two Things That Must Be Proven

- **Rule readiness:** rules/queries loaded and match the expected file types.
- **Analysis relevance:** rules actually detect **the target defect classes**, not merely bearing related names.

You cannot cite “500 rules loaded” to claim full application coverage if those 500 rules target **unused languages and frameworks**.

### 7.2. Positive Controls in an Intentional Fixture

One way to prove a rule works is a **safe test fixture in a dedicated lab repository**, e.g., synthetic code intentionally matching a pattern, verifying the scanner detects it. Never inject exploitable code into production apps just to trigger alerts.

```java
// Lives strictly in a dedicated test fixture directory, never shipped in the app.
class RuleSmokeFixture {
    String demo(String left, String right) {
        return left + right; // Heuristic rule can match string concatenation.
    }
}
```

**Note:** Matching a fixture only proves **the rule can recognize that exact pattern in the lab**. It **does not prove** the rule covers every dangerous data flow in the real app. Positive controls supplement—never replace—scope verification.

### 7.3. Checking Whether Rules Were Accidentally Dropped from Config

A pipeline might:
- Run `--config auto` instead of internal `security/rules`.
- Reference a non-existent config path.
- Select a profile containing only generic lint without security rules.
- Have policies ignoring rule files or code directories.
- Pull a newer ruleset differing from the previous run.

Bind a **rule config digest/revision** to reports for longitudinal comparison.

## 8. CodeQL: 0 Findings Can Stem from a Database Missing Target Code

Unlike Semgrep scanning source directly, CodeQL usually creates a **database** representing code and runs **queries** against it. Database creation can succeed at the filesystem level yet **fail to extract key sources/modules** if the build command or source root is wrong.

### 8.1. CodeQL Evidence Chain

```mermaid
flowchart TD
    A["Checkout exact commit"] --> B["Select languages + source roots"]
    B --> C["Build / extract code database"]
    C --> D{"Target modules and files extracted?"}
    D -- "No" --> X["PARTIAL / NO_COVERAGE"]
    D -- "Yes" --> E["Select query suite / packs"]
    E --> F{"Queries ran to completion?"}
    F -- "No" --> Y["SCANNER_ERROR / PARTIAL"]
    F -- "Yes" --> G["Export SARIF + logs"]
    G --> H["Inspect results, notifications, provenance"]
```

If a critical module went unextracted, a 0-finding query result **says nothing** about that module's code.

### 8.2. Common Failure Modes

| Error Group | Example | Impact |
| --- | --- | --- |
| **Wrong source root** | Database built from empty parent or different project | Queries see no target code |
| **Wrong language** | Selected Python for a Java repo | Extraction misses target code |
| **Incomplete build/extraction** | Key Java module never compiled | Analysis never sees that module |
| **Wrong build profile** | Built demo module only, skipped main service | Partial coverage |
| **Generated code / framework mapping** | Queries miss runtime wiring | Model false negatives |
| **Unexpected query suite** | Lacks relevant security queries | Empty report without checking target flaws |
| **Query runtime failure** | One or more queries errored/timed out | Incomplete results |
| **SARIF exporter/parser failure** | Empty report or missing runs | Unreliable artifact quality |
| **Code changed after DB creation** | SARIF reflects an older database | Mismatched commit/revision |
| **Disabled/filtered queries** | Results hidden during merge | 0 displayed != 0 raw findings |

Never assume `codeql database analyze` existing in YAML guarantees all source code was analyzed.

### 8.3. Reference Command Examples

```bash
codeql database create ./codeql-db \
  --language=java-kotlin \
  --source-root=. \
  --command="./mvnw -B -DskipTests compile"

codeql database analyze ./codeql-db codeql/java-queries \
  --format=sarif-latest \
  --output=codeql-results.sarif
```

Requires matching CodeQL CLI/packs and Maven Wrapper build. **Not executed during lesson authoring.** In real usage, verify:
- Build exited cleanly.
- Source root is accurate.
- Main modules were extracted.
- Query packs are actually installed and executed.
- Logs lack critical extraction/query warnings.
- SARIF corresponds to the exact commit.
- Error warnings were not swallowed by CI wrappers.

### 8.4. How Do You Know a Database Is “Complete Enough”?

Do not judge by megabytes alone. Check:
1. Expected module/file inventory.
2. Build and extraction logs.
3. Extracted languages.
4. Presence of key source files and entrypoints in analysis scope.
5. Zero fatal errors or query failures.
6. Smoke queries on known fixtures when needed.
7. Database created at the exact target revision.

A large database can be full of generated boilerplate while **missing the critical service**.

## 9. SARIF: `results: []` Is Only One Part of the Structure

**SARIF** (Static Analysis Results Interchange Format) is a standard static-analysis exchange format emitted by many tools, including CodeQL. In a SARIF document, `runs[]` represents execution runs, and each run's `results[]` contains reported findings.

### 9.1. Abbreviated Illustrative SARIF

```json
{
  "version": "2.1.0",
  "runs": [
    {
      "tool": {
        "driver": {
          "name": "ExampleAnalyzer",
          "version": "1.0.0",
          "rules": [
            {"id": "example/security-rule-1"}
          ]
        }
      },
      "invocations": [
        {"executionSuccessful": true}
      ],
      "results": []
    }
  ]
}
```

This is a **structural example**, not a full CodeQL report. `executionSuccessful: true` signals invocation status, yet **does not by itself prove** the intended sources/modules and target rules were checked.

### 9.2. SARIF Fields to Inspect

| Component | Meaning | Pitfall |
| --- | --- | --- |
| `version` | SARIF version | Unsupported versions lose data in parsers |
| `runs[]` | Analysis runs | May contain 0 runs or multiple runs |
| `tool.driver.name/version` | Tool and version | Report may come from wrong tool/version |
| `tool.driver.rules[]` | Metadata of rules referenced in run | Does not always list every executed rule |
| `invocations[]` | Invocation details if exported | May be absent or record failure states |
| `invocations[].executionSuccessful` | Producer-recorded success flag | Does not replace source coverage verification |
| `results[]` | Exported findings | 0 does not explain why it is 0 |
| `artifacts[]` | File artifacts when present | Not necessarily a full source inventory |
| `toolExecutionNotifications` or diagnostics | Runtime warnings/errors where supported | Never ignore when reading 0 results |
| `result.ruleId` | Rule producing a finding | Exists only when findings exist |
| `locations/relatedLocations` | Result locations | Does not necessarily cover all source flows |

**Never assume** every producer populates every optional field. Never infer “0 rules in `driver.rules`” means 0 rules ran across every SARIF exporter; some exporters list only triggered rules or store metadata differently.

### 9.3. Three Report Shapes to Distinguish

```json
{"version":"2.1.0","runs":[]}
```

Indicates **no runs recorded**; investigate exporter/tool. Never count as pass.

```json
{
  "version":"2.1.0",
  "runs":[{"tool":{"driver":{"name":"ExampleAnalyzer"}},"results":[]}]
}
```

Contains a run yet **lacks sufficient metadata for execution/coverage**. Never automatically count as pass.

```json
{
  "version":"2.1.0",
  "runs":[{
    "tool":{"driver":{"name":"ExampleAnalyzer","rules":[{"id":"review-rule"}]}},
    "invocations":[{"executionSuccessful":false}],
    "results":[]
  }]
}
```

Signals failed execution; **0 results does not mean zero findings**.

A mature pipeline inspects both **SARIF and build/extraction/query logs**; never expect SARIF alone to capture every coverage dimension.

## 10. An Empty Report May Have Filtered Results

Sometimes scanners actually detect issues, yet the report reviewed hides them:
- Kept only medium severity and above.
- Kept only **new findings** against a baseline.
- Hid suppressed/ignored findings.
- Deduplicated results by fingerprint.
- Exported only one branch/module.
- Filtered out a rule group or CWE category.
- UI displays only open findings, hiding triaged/closed ones.
- Conversion bug dropped `warning` or `error`.
- Read a report from another artifact sharing the same filename.

### 10.1. Three Counts to Report Separately

| Count | Meaning |
| --- | --- |
| **Raw findings** | All findings emitted by the tool in run scope |
| **After policy/filter** | Results remaining after baselines, severity filters, suppressions |
| **Actionable confirmed** | Triaged/verified issues requiring action |

Example:

```text
Raw findings:             12
Suppressed by approved baseline: 8
Below display threshold:   4
Visible findings:          0
Confirmed security issues: insufficiently triaged
```

**Visible 0 does not mean raw 0.** Approved suppressions can be valid, provided they have owners, scopes, rationales, and review expirations.

### 10.2. Never “Fix CI” by Filtering Out Warnings

To reduce noise, improve triage and policy—never configure filters just to keep dashboards green. Reporting layers must expose **“hidden/suppressed”** counts for auditability.

## 11. ZAP: An Empty Report May Mean the Scanner Saw Only the Login Page

DAST depends on the **running application surface and session state**. Private pages may exist, yet if ZAP fails to log in, scanner requests receive only:
- `401 Unauthorized`.
- `403 Forbidden`.
- `302 Found` redirecting to login.
- HTML login page with `200 OK` (handled by redirects or middleware).
- Proxy/WAF error pages.
- Responses from a mock/stub instead of the target service.

A scan reporting 0 alerts under these conditions **does not prove** private APIs are secure.

### 11.1. Reachability Check Diagram

```mermaid
flowchart TD
    A["ZAP requests private operation"] --> B{"Did response enter real handler?"}
    B -- "401 / 302 login" --> C["AUTH_NOT_READY"]
    B -- "403 from CSRF/other policy" --> D["Check request validity and role"]
    B -- "404 / 405" --> E["Check method/route/schema"]
    B -- "200 login HTML" --> F["Bad positive control; may be login page"]
    B -- "Right endpoint, right identity" --> G["Can evaluate rule execution"]
    C --> H["COVERAGE GAP"]
    D --> H
    E --> H
    F --> H
```

Status codes are not sufficient proof alone. For example, `404` can be an intentional existence-hiding policy; use a **positive control** with an authorized principal/fixture to prove the operation exists.

### 11.2. Test Authentication Before Scanning

Suppose the API exposes `GET /api/me`:

```http
GET /api/me HTTP/1.1
Host: staging.example.test
Authorization: Bearer <redacted-test-token>
Accept: application/json
```

Expected per illustrative contract:

```json
{
  "userId": "buyer-a-test",
  "role": "BUYER",
  "tenant": "tenant-a-test"
}
```

Proceed with tests requiring this account only when the response confirms the **exact principal, role, and tenant**. Never trust `200` blindly if the body is an **HTML login page**.

### 11.3. Never Switch to Admin Just to Bypass 403

If a buyer cannot access an admin route, that may be **working authorization**. DAST needs:
- A buyer principal to test buyer workflows.
- An admin test principal **if** admin tests are authorized.
- An expected matrix with role-based positive/negative tests.
- Isolated session/cookie/token jars per principal.
- Zero real user accounts, long-lived tokens, or credentials in reports.

**Permission denial** for a lower role **is not a scanner error** when testing that access is properly denied. It is a coverage gap only when the scanner needs to enter a handler yet lacks the right principal.

## 12. ZAP: Passive, Spider, AJAX, and Active Are Distinct Stages

A ZAP scan may include one or more stages:
- Opening context/target, importing API definitions.
- Traditional spider or AJAX/browser discovery.
- Passive analysis of traffic.
- Active scanning with chosen rules/policies.
- Scripts/authentication/access control checks.
- Exporting reports and saving logs.

If **one stage fails to execute**, reports on other stages may remain valid, yet must not be presented as **completing the entire test plan**.

### 12.1. Stage Verification Table

| Stage | Evidence It Ran | Suspicious Empty Signal |
| --- | --- | --- |
| Spider/crawl | URLs discovered, crawl completion | 0 URLs despite reachable homepage |
| API import | Operation count + methods | Schema present yet 0 operations imported |
| Passive analysis | Traffic count, passive scan queue drained | No responses captured to analyze |
| Active scanning | Rule IDs, start/end, target URLs/parameters | Active policy never enabled |
| Authentication | Session healthchecks, user aliases | 100% of private requests hit login |
| Reporting | Alerts + scan metadata/traces | Blank file from aborted job |

**Zero active checks** is completely fine when a job is intentionally **passive-only**. That is not a failure, provided the report explicitly states **passive-only scope** and never claims active injection testing ran.

### 12.2. ZAP Baseline Example

```bash
# Illustrative only for an authorized staging environment.
zap-baseline.py \
  -t https://staging.example.test \
  -J zap-baseline.json
```

Baseline runs typically focus on passive scanning of gathered traffic. They **do not automatically test all XSS/SQL injection/BOLA classes** and do not guarantee reaching private SPAs/APIs. Exact script names and flags depend on the ZAP package; verify versions and actual logs.

### 12.3. Reports Can Be Empty When Exported Mid-Scan

In some workflows, an API reports running status and a caller exports too early:
- Scanner started yet has not finished discovery/active phases.
- Passive scan queue is still processing.
- Authentication flow is failing/retrying.
- Report was pulled from a different ZAP process/session.

**Gates must confirm completion of required stages before exporting**, rather than relying on a fixed `sleep 5` hoping the scanner finishes.

## 13. DAST: Counting URLs Does Not Equal API Operation Coverage

A REST API can expose multiple methods on one path:

| Operation | Role | Risk to Check |
| --- | --- | --- |
| `GET /api/orders/{id}` | Buyer | BOLA / object read |
| `POST /api/orders` | Buyer | Creation / validation |
| `PATCH /api/orders/{id}` | Buyer + owner | Property-level authorization |
| `DELETE /api/orders/{id}` | Admin or denied | Function-level authorization |
| `GET /api/orders/export` | Support | Bulk data disclosure |

A crawler sending only GET requests sees `/api/orders/A1` and marks “URL visited,” yet **never tests POST/PATCH/DELETE**.

### 13.1. GraphQL Compounds the Confusion

A GraphQL app may expose only `/graphql`, hiding inside it:
- User/order queries.
- Update/cancel mutations.
- Admin field resolvers.
- Nested object authorization.
- Cost/depth/pagination limits.
- Subscriptions if enabled.

“1/1 URL covered” **does not reflect** how many operations, fields, and roles were exercised. Reports require operation-level coverage or **not tested** markers for everything else.

### 13.2. SPAs Require Workflow Discovery

React/Vue/Angular SPAs may serve only an HTML shell at `/`; JavaScript triggers API calls only when:
- A user logs in.
- A user clicks tabs or modals.
- A multi-step workflow progresses.
- Data state changes.
- Roles/tenants switch.

HTML spidering alone cannot reach those operations. Combine browser/AJAX discovery, OpenAPI specs, or safe E2E test traffic **within safe scope**, and document unreached workflows.

### 13.3. WebSockets / Queues / Workers

A clean HTTP report may not cover:
- WebSocket message/subscription authorization.
- Queue-backed workers.
- Asynchronous file processing.
- Internal RPC services.
- Email/PDF renderers.

Never extrapolate web DAST conclusions to surfaces the scanner never touched.

## 14. Positive Controls and “Known-Good” Fixtures to Prove Scanners Work

A **positive control** is a **pre-designed check** with an explicit expected outcome. For SAST, it can be a source fixture holding a **harmless pattern isolated from production**. For DAST, it can be a controlled test route emitting a test header/cookie in isolated local/staging, or an authenticated healthcheck request.

### 14.1. Different Kinds of Positive Controls

| Type | Example | What It Proves | What It Does Not Prove |
| --- | --- | --- | --- |
| **SAST rule fixture** | Demo code intentionally matching one rule | Rule and parser can match that pattern | Entire repository was adequately scanned |
| **CodeQL database smoke** | Query checking a known module/fixture | Database/query sees that code section | All taint paths are modeled |
| **DAST connectivity** | `GET /health` with expected status/identity | Scanner reaches the right service | Authenticated APIs were tested |
| **DAST auth healthcheck** | `GET /api/me` matching role/tenant | Test user session is valid | Every operation reached its handler |
| **DAST harmless rule canary** | Test response with intentional fixture header | Target rule analyzes traffic | Full policy/rules ran completely |
| **Report parser test** | JSON/SARIF fixture with 1 result | Parser and aggregator do not drop findings | Live scanner produced valid current reports |

### 14.2. Never Inject “Fake Vulnerabilities” Into Production

You do not need to open vulnerable endpoints or commit real passwords just to test scanners:
- Place fixtures in a separate test repository.
- Use a local lab or isolated non-public container.
- Choose harmless technical checks matching rules.
- Use **synthetic reports** to test report parsers.
- Use existing E2E routes to verify connectivity/auth.
- Label canaries explicitly as **rule/tool readiness evidence**, never production findings.

### 14.3. A Canary Match Does Not Equal Coverage

A rule matching 1 demo file can still **skip 2,000 real source files** if an exclude glob is wrong. Therefore, positive controls **supplement** file inventories and scan completion checks—never replace them.

## 15. Negative Controls: Counter-Checks Are Equally Important

**Negative controls** catch noise and false conclusions.

DAST BOLA example:
- Buyer A reads A1: **200 with right data** (positive operation control).
- Buyer A reads B2: **denied without leaking data** (negative authorization control).
- Buyer B reads B2: **200** (proves B2 exists).

If all three requests return `302` to login, the scanner **did not test BOLA**, even if the dashboard shows `0 alerts`.

SAST example:
- Rule fires on dangerous pattern in positive fixture.
- Rule stays silent on safe pattern in negative fixture.
- On real repos, file inventory confirms all mandatory sources were scanned.

**A rule staying silent on safe code** is good; **a rule failing to run on risky code** is a coverage failure. Both controls are required.

## 16. Reading Logs: What Information Must Be Retained?

You do not need to store thousands of lines of stdout or credential-laden proxy histories. Retain **decision-critical details**:

| Section | Minimum Info |
| --- | --- |
| Job identity | CI run ID, commit SHA/image digest, branch |
| Tool identity | Semgrep/CodeQL/ZAP versions, add-ons/query packs |
| Configuration | Rule IDs/config revision, scan policy, include/exclude |
| Start/end | Timestamps, completion status, duration |
| Execution | Per-stage exit/status, retries/timeouts |
| Source coverage | Files scanned/skipped, modules extracted |
| DAST coverage | Hosts, operations, methods, principals, and response classes |
| Authentication | Healthchecks showing user/role/tenant, 401/302 ratios |
| Errors | Parse/build/query/auth/network/report diagnostics |
| Result counts | Raw, suppressed/filtered, visible, confirmed |
| Artifact integrity | Report name, hash/provenance, parser validation |
| Limitations | Untested areas, inconclusive checks, policy exclusions |

**Protect secrets:** Logs do not need raw bearer tokens, cookies, secrets, full PII, or full request bodies to prove scan completeness.

### 16.1. Suspicious Log Signals

- `0 files scanned`.
- `all files ignored`.
- `invalid rule configuration`.
- `query pack not found`.
- `database extraction failed`.
- `scan stopped by timeout`.
- `active scanner not started`.
- `0 nodes discovered` despite target having routes.
- `all requests redirected to /login`.
- `passive scanning still running` when report exported.
- `report parse failed; returning []`.
- `no data / no artifacts` after a green job.

These are **illustrative phrasing examples**; exact messages vary by tool and version. Rely on actual logs and execution states reported by the tools.

## 17. Creating a “Scan Manifest” Independent of Finding Count

A helpful design emits **run metadata** in a manifest generated by the CI wrapper, separate from tool JSON/SARIF outputs.

```yaml
# Illustrative internal structure, NOT a tool schema.
scan_manifest:
  run_id: "ci-1234"
  revision: "record-real-commit"
  image_digest: "record-real-digest"
  tool: "Semgrep"
  tool_version: "record-real-version"
  expected_source_roots:
    - "src/main/java"
    - "src/main/kotlin"
  actual_scanned_files: "populate-from-tool-evidence"
  skipped_files: "populate-from-tool-evidence"
  expected_rule_groups:
    - "java-security"
  loaded_rule_groups: "populate-from-tool-evidence"
  started: false
  completed: false
  scanner_errors: ["not-executed-example"]
  raw_finding_count: null
  filtered_finding_count: null
  report_path: null
  coverage_decision: "NOT_RUN"
```

The sample values intentionally show `NOT_RUN`. A manifest is only useful when every field is populated from **actual tool and CI evidence**, never pre-filled with `completed: true` before invoking the scanner.

### 17.1. Distinguishing Declarations from Observations

- `expected_source_roots`: **expected**.
- `actual_scanned_files`: **observed from scanner**.
- `expected_rule_groups`: **required**.
- `loaded_rule_groups`: **actual evidence**.
- `completed`: true only when the stage demonstrably finished.
- `coverage_decision`: comparison between expected and observed.

Never copy `expected` into `actual` just to satisfy a schema. That creates an **illusion of coverage**.

## 18. CI/CD: Two Separate Security Gates Are Needed

A CI pipeline should separate:

1. **Analysis integrity gate:** Did the scanner run completely, on the right scope, producing a valid report?
2. **Finding policy gate:** Which findings require blocking, triage, or risk acceptance?

```mermaid
flowchart TD
    A["CI runs scanner"] --> B{"Integrity gate PASS?"}
    B -- "No" --> C["SCAN_INCOMPLETE: fix tool/scope and rerun"]
    B -- "Yes" --> D{"Policy-violating findings?"}
    D -- "No" --> E["NO_FINDINGS_IN_SCANNED_SCOPE"]
    D -- "Yes" --> F["Triage + remediation / exception"]
```

Separating the two gates lets teams handle **false positives** without masking **scanner failures**. For instance, allowing a triaged finding may be reasonable; **scanning 0 files and reporting “security passed” is never acceptable**.

### 18.1. The “Fail-Closed” Principle in CI

**Fail-closed** means when proof of complete scanning is missing, the pipeline **refuses to issue a security assurance**, even if other operational stages continue.

Practical options:
- Fail required PR checks.
- Emit **incomplete** status instead of green security.
- Block releases at the risk gate if mandatory checks are missing.
- Open a ticket with owner, deadline, and scope to fix the gap.

Not every empty report needs identical release-blocking rules. Release policy depends on the organization, yet **never claim analysis finished when it never ran**.

### 18.2. Common Anti-Pattern

```yaml
# ANTI-PATTERN PSEUDOCODE: strictly illustrates the flaw.
security_job:
  run: "scanner ..."
  ignore_all_failures: true
  if_report_missing:
    create_empty_results: true
  decision:
    visible_findings_equal_zero: "PASS"
```

Flawed in three ways:
- Hides errors.
- Fabricates empty reports.
- Decides based on visible findings instead of integrity/coverage.

### 18.3. Sounder Policy Model

```yaml
# Internal pseudocode, not a GitHub Actions/GitLab/ZAP config.
security_job:
  preflight:
    assert_correct_revision: true
    assert_required_source_or_routes_exist: true
    assert_rules_and_tool_version_known: true
  execute:
    capture_exit_status_and_stderr: true
    require_expected_stages: true
    enforce_timeout: true
  validate:
    report_parseable: true
    expected_scope_reached: true
    diagnostics_reviewed: true
    required_rule_groups_present: true
    report_run_matches_ci_run: true
  decisions:
    if_analysis_incomplete: "FAIL_ANALYSIS_GATE"
    else_if_findings_violate_policy: "TRIAGE_OR_FAIL_FINDING_GATE"
    else: "NO_NEW_FINDINGS_IN_SCANNED_SCOPE"
```

These keys are **design requirements**. CI enforces them only when backed by real scripts/tools and authentic metadata checks.

## 19. Example Code: Validating Reports Using an Evidence Envelope

To avoid reducing reports to `len(results)`, use an **internal envelope** capturing scanner evidence. The Python code below processes strictly in memory—**never invokes scanners or opens network sockets**.

### 19.1. Data Model

```python
# training_scan_integrity.py
from dataclasses import dataclass
from typing import Optional
import unittest


@dataclass(frozen=True)
class ScanEvidence:
    tool: str
    run_id_matches: bool
    started: bool
    completed: bool
    report_parseable: bool
    expected_targets: int
    reached_targets: int
    required_checks: int
    executed_checks: int
    scanner_errors: int
    findings: Optional[int]


def classify_scan(e: ScanEvidence) -> str:
    if not e.run_id_matches:
        return "ARTIFACT_MISMATCH"
    if not e.started:
        return "NOT_RUN"
    if not e.report_parseable:
        return "INVALID_REPORT"
    if e.scanner_errors > 0:
        return "SCANNER_ERROR"
    if e.expected_targets <= 0 or e.required_checks <= 0:
        return "INVALID_EXPECTATION"
    if e.reached_targets <= 0 or e.executed_checks <= 0:
        return "NO_COVERAGE"
    if not e.completed:
        return "PARTIAL_COVERAGE"
    if (
        e.reached_targets < e.expected_targets
        or e.executed_checks < e.required_checks
    ):
        return "PARTIAL_COVERAGE"
    if e.findings is None or e.findings < 0:
        return "INVALID_REPORT"
    if e.findings > 0:
        return "COMPLETED_WITH_FINDINGS"
    return "COMPLETED_NO_FINDINGS"


def complete_example(**updates) -> ScanEvidence:
    base = {
        "tool": "ExampleScanner",
        "run_id_matches": True,
        "started": True,
        "completed": True,
        "report_parseable": True,
        "expected_targets": 4,
        "reached_targets": 4,
        "required_checks": 3,
        "executed_checks": 3,
        "scanner_errors": 0,
        "findings": 0,
    }
    base.update(updates)
    return ScanEvidence(**base)


class ScanIntegrityTests(unittest.TestCase):
    def test_no_findings_when_scope_completed(self):
        self.assertEqual(
            classify_scan(complete_example()),
            "COMPLETED_NO_FINDINGS",
        )

    def test_findings_when_scope_completed(self):
        self.assertEqual(
            classify_scan(complete_example(findings=2)),
            "COMPLETED_WITH_FINDINGS",
        )

    def test_job_not_run(self):
        self.assertEqual(
            classify_scan(complete_example(started=False)),
            "NOT_RUN",
        )

    def test_zero_targets_is_no_coverage(self):
        self.assertEqual(
            classify_scan(complete_example(reached_targets=0)),
            "NO_COVERAGE",
        )

    def test_missing_required_target(self):
        self.assertEqual(
            classify_scan(complete_example(reached_targets=3)),
            "PARTIAL_COVERAGE",
        )

    def test_missing_required_rule(self):
        self.assertEqual(
            classify_scan(complete_example(executed_checks=2)),
            "PARTIAL_COVERAGE",
        )

    def test_scanner_error_is_not_clean(self):
        self.assertEqual(
            classify_scan(complete_example(scanner_errors=1)),
            "SCANNER_ERROR",
        )

    def test_report_parse_failure(self):
        self.assertEqual(
            classify_scan(complete_example(report_parseable=False)),
            "INVALID_REPORT",
        )

    def test_artifact_from_old_run(self):
        self.assertEqual(
            classify_scan(complete_example(run_id_matches=False)),
            "ARTIFACT_MISMATCH",
        )

    def test_interrupted_execution(self):
        self.assertEqual(
            classify_scan(complete_example(completed=False)),
            "PARTIAL_COVERAGE",
        )

    def test_no_expected_rules_is_not_clean(self):
        self.assertEqual(
            classify_scan(complete_example(required_checks=0)),
            "INVALID_EXPECTATION",
        )

    def test_unavailable_finding_count(self):
        self.assertEqual(
            classify_scan(complete_example(findings=None)),
            "INVALID_REPORT",
        )


if __name__ == "__main__":
    unittest.main()
```

If saved locally as `training_scan_integrity.py` in a lab:

```bash
python -m unittest -v training_scan_integrity
```

**Python was not executed while authoring this lesson.** Tests illustrate **classification logic** only, not live Semgrep, CodeQL, or ZAP verification.

### 19.2. Nuances Not Captured by This Simple Model

- `expected_targets` should weight **criticality**, not treat every file/route equally.
- `executed_checks` is not uniform across tools: one SAST rule scans many files, while one ZAP rule runs across many requests.
- A CodeQL query may succeed yet lack support for the relevant framework.
- DAST may reach a route yet **fail to reach the handler** due to login redirects.
- Reports may hold partial findings when a scanner errored.
- Approved exclusions exist; models must record them separately.
- Incremental scans scope expectations to **changed files**, backed by periodic full scans.
- Report parsers must validate real schema/format/version.
- Never hardcode `completed=true` solely from subprocess exit 0.

Use these tests as the **backbone of an integrity policy**, then build tool-specific adapters matching each project's coverage model.

## 20. Dedicated Adapters for Semgrep, CodeQL, and ZAP

A common architectural flaw forces all three scanners into **“finding count + exit code”**, erasing tool-specific proof.

### 20.1. Semgrep Adapter

Extract from tool/wrapper:
- Source roots and count of scanned files.
- Skipped/ignored files and reasons.
- Loaded configs/rule IDs.
- Parser/config/runtime errors.
- Tool completion/exit status.
- JSON results and applied filters.
- Rule fixture smoke tests when needed.

If `paths` is absent in a given version's output, the adapter must **read alternative evidence or mark unknown**, never defaulting skipped to 0 or completed to true.

### 20.2. CodeQL Adapter

Extract:
- Database build/extraction stage status.
- Languages, source roots, module/file inventory.
- Query packs/suites and query execution outcomes.
- SARIF runs/results plus query errors/notifications.
- Exit/status of both database creation and analysis.
- Commit/revision bound to the database.
- Modules that failed extraction.

If a database exists yet the query pack never ran, **never treat `runs[].results=[]` as a pass**.

### 20.3. ZAP Adapter

Extract:
- Target and scope context.
- Rule groups/policies (passive/active/scripted).
- Discovered URLs and **operation/method inventory**.
- Authentication/session healthchecks.
- Response classes and request counts.
- Spider/API import/active/passive completion.
- Exclusions and side-effect limits.
- JSON alerts/reports plus runtime diagnostics.
- Deployment image and request correlation IDs.

If a ZAP baseline ran passive checks only, the adapter must record **`passive_only=true`** instead of demanding active coverage. If a job is configured as authenticated DAST, failing `/api/me` for the target user is a readiness failure.

## 21. Checking Empty Reports in Parsers: Structural Validity

A sloppy report parser can silently swallow failures:

```python
# ANTI-PATTERN: never use inside a security gate.
def get_findings_unsafe(text):
    try:
        import json
        data = json.loads(text)
        return data.get("results", [])
    except Exception:
        return []  # Wrong: broken report turns into 0 findings.
```

**Sound approach**:
- Parse failure = **INVALID_REPORT**.
- Missing mandatory schema fields = **INVALID_REPORT** or **UNSUPPORTED_SCHEMA**.
- `runs=[]` in SARIF triggers investigation into whether any run was recorded.
- Reject empty files or `{}` instead of reading “0 findings” when a full envelope is required.
- Never silently coerce `null` into `[]`.
- Never ignore parse warnings or unknown report versions without recording them.

### 21.1. Common Misleading Report Files

| File | Pitfall |
| --- | --- |
| 0-byte JSON | Scanner/exporter emitted nothing |
| `{}` | Lacks mandatory metadata |
| Truncated JSON | Crash/timeout/IO error |
| SARIF `runs=[]` | Zero runs declared |
| HTML stating “No alerts” | May show only **visible alert list** |
| JSON 0 alerts with `errors > 0` | Scan failed/partial |
| Report for wrong target/scan ID | Stale/mismatched artifact |
| Report from passive-only job | Do not assume active checks ran |
| Report merger yields 0 items | Adapter may have dropped all child reports |

### 21.2. Tools Can Change Schemas on Upgrades

Never write parsers assuming fragile optional nested fields. Upon tool upgrades:
1. Capture fixtures from the exact new output version.
2. Enforce schema validation or required adapter checks.
3. Test 0 findings, 1 finding, error cases, partial runs, and unknown versions.
4. Never default unrecognized outputs to “empty”.
5. Record tool version in artifacts and reports.

## 22. Coverage Must Measure Quality, Not Just Percentages

**95% coverage** can be terrible if the missing 5% is auth/payments. **70% coverage** may be temporarily acceptable if missing parts have owners and compensating controls per risk policy.

### 22.1. Three Types of Coverage

| Type | Question | Example |
| --- | --- | --- |
| **Input coverage** | Did the scanner ingest all expected sources/surfaces? | 142/142 Java files; 28/30 API operations |
| **Check coverage** | Were the right rules/policies applied? | Java security query suite; ZAP passive+targeted |
| **Semantic coverage** | Did checks reach target logic in the right state? | Buyer A/B ownership test at handler, not just 200 login |

Only when **all three align with goals** is an empty findings report meaningful.

### 22.2. A Matrix Beats Overall Averages

| Component | Input Met? | Checks Met? | Runtime State Met? | Verdict |
| --- | --- | --- | --- | --- |
| Public catalog | Yes | Yes | Yes | No findings within tests |
| Auth/session | Yes | Partial | Scanner login failed | Inconclusive |
| Order BOLA | Has route | No A/B test | No | Not tested |
| Admin export | No | No | No | Excluded / coverage gap |
| Java input validation | Has source | Appropriate Semgrep | Runtime N/A for SAST | No static findings |
| PDF worker | Source unextracted | No | No | No coverage |

A summary saying “4/6 components green” hides that **admin export went untested**. Keep the breakdown across sensitive functions.

### 22.3. Changed-Files Scan vs Full Scan

A PR scan covering only changed files may report **0 findings** while old bugs remain in the repo:
- That means **no new findings in scanned changes**, not 0 findings repo-wide.
- Explicitly document baseline and diff scope.
- Schedule periodic or release-gated full scans.
- If a PR modifies shared auth configuration affecting the whole app, changed-file scans may miss downstream effects.
- Inter-file dataflow queries often require wider context than changed lines alone.

Never combine incremental and full-scan counts into a single unlabeled metric.

## 23. When Tools “Succeed” on the Wrong Artifact

Subtle failure mode:
1. PR builds image B.
2. Semgrep scans source commit B.
3. CodeQL uses commit A's database.
4. ZAP scans staging running image A.
5. Dashboard aggregates all three and reports “security checks passed for B”.

Invalid because **results do not belong to the same artifact/revision**.

### 23.1. Minimum Provenance

Attach:
- Commit SHA or source revision.
- Container image digest / deployment ID.
- CodeQL database creation metadata.
- Rule config / query pack revision.
- CI run ID and timestamp.
- ZAP target URL + deployment revision.

**Tool version and scan duration** help debugging, yet cannot replace revision binding.

### 23.2. Never Mark “Verified Fix” Against an Older Deployment

If SAST sees fixed code while DAST hits an older image, runtime verification of the fix has not happened. That is a **deployment mismatch**—fix CI or update staging before claiming verification.

## 24. Empty Results Due to Auth, Yet Not Every 403 Is an Error

A buyer account calling `/api/admin` receives `403`:
- If testing that buyers **cannot access** admin, this may be a **passing test**.
- If actively scanning admin features, this means **the scanner never reached the handler**.

Identical HTTP status, opposite meaning, because the **test oracle** differs.

### 24.1. Request Classification Table

| Request and Goal | Response | Initial Conclusion |
| --- | --- | --- |
| Anonymous hits private API, expected blocked | 401 | Auth negative test likely passed |
| Buyer hits admin API, expected blocked | 403 | BFLA negative test likely passed |
| Test admin hits admin API to test inputs | 403 | Logic unreached; check role/CSRF |
| Buyer hits private API after token expiry | 302 login | Scan auth is no longer valid |
| Buyer hits Bob's order B2 | 404 | Possible BOLA denial; needs positive control with Bob |
| Scanner sends POST lacking CSRF token | 403 | Likely CSRF guard; business logic untested |
| Scanner sends PUT to GET-only route | 405 | Method unsupported, not authz proof |
| SPA returns login HTML with HTTP 200 | 200 | Likely **login response**, not API success |

**Never build a gate requiring “just a few 200s = covered.”** A login page can return 200 for every invalid request.

## 25. Distinguishing False Positives and False Negatives from Scan Quality

- **False positive (FP):** scanner emits a finding, yet logic/evidence does not support a flaw in the real context.
- **False negative (FN):** a real weakness exists, yet the scanner missed it despite relevant checks running.
- **Coverage gap:** required checks **did not run** or failed to reach the surface.
- **Scanner failure:** tool failed to complete analysis per contract.
- **Inconclusive:** observation exists yet lacks conditions to confirm or refute.

**Never call a coverage gap a false negative when you do not know whether a bug exists.** Nor call an empty report a false positive; FP applies only to **emitted findings**.

### 25.1. Three-Layer Example

CodeQL reports no SQL injection in the checkout module:
- If the module was never extracted: **NO_COVERAGE**.
- If extracted yet the query suite lacked injection rules: **CHECK_GAP**.
- If the query ran on analyzed code yet missed a subtle bug proven independently: possible **false negative**.
- If code review/tests confirm no SQL injection: state only **no evidence of flaw within tested scope**, never absolute proof.

### 25.2. When to Add Manual Review

- Multi-tenant authentication/authorization.
- Complex business logic and workflow states.
- Queue/worker tasks.
- Custom frameworks hard to model statically.
- DAST missing a clear oracle.
- High-side-effect routes off-limits to active scanning.
- SAST suspects a flaw DAST never reached.
- Clean reports contradicting known incidents/bugs.

**Tools complement one another**; never use “empty Semgrep” to dismiss an evidence-backed DAST finding.

## 26. Combined Example Analysis: Semgrep, CodeQL, and ZAP

Suppose a Spring Boot + React app has:
- `src/main/java` with 120 expected files.
- A Java `payments` module with 22 files.
- `src/frontend` with 80 TypeScript files.
- Private REST API with 30 operations.
- ZAP staging needing test buyers A/B and admin.
- Full SAST in CI; targeted DAST per release plan.

Simulated results:

| Tool | Report | Additional Evidence | Assessment |
| --- | --- | --- | --- |
| Semgrep | 0 results | Scanned only 80 TS files; Java excluded by glob | **PARTIAL**: Java missing |
| CodeQL | 0 results | Build extracted only main module, skipped `payments` | **PARTIAL**: `payments` missing |
| ZAP | 0 alerts | Hit 3 public URLs; private API redirected to login | **AUTH_COVERAGE_GAP** |
| API regression | 8/8 pass | Properly ran buyer A/B on order fixtures | Evidence covers **8 specific tests** |
| Manual review | 1 issue | Confirmed missing export authorization | Issue exists despite empty scanner reports |

**Overall conclusion:** Never report “0 vulnerabilities”. Fix the SAST pipeline, fix DAST auth/scope, and remediate the confirmed manual issue. The 8 passing API tests remain valid for their narrow scope.

### 26.1. Do Not Discard Useful Parts of Partial Reports

A report with missing coverage is not necessarily useless:
- Observed findings still require triage.
- Analyzed files still hold useful evidence.
- Passing tests remain valid regression baselines.
- Yet **never extrapolate conclusions to the whole system**.

## 27. 10-Step Investigation Checklist for an “Empty Report”

1. **Right artifact?** Check CI run ID, commit, image digest, scanner version.
2. **Did the job run?** Check scheduler conditions, skips, path filters.
3. **Did the tool start and finish?** Inspect exit/status of every command/stage.
4. **Did rules load?** Read rule IDs/query packs/add-ons/policies and diagnostics.
5. **Did inputs reach the tool?** Semgrep paths, CodeQL extraction, ZAP discovery.
6. **Right surface?** Modules, HTTP methods, GraphQL operations, roles, tenants.
7. **Right reachability?** Login healthchecks, handlers, object fixtures, CSRF.
8. **Any errors/skips/timeouts?** Check warnings/errors, partial runs, uploads.
9. **Was the report filtered/misread?** Validate JSON/SARIF, raw vs visible counts, run ID.
10. **Bounded conclusion?** Record `COMPLETED_NO_FINDINGS` or `GAP/ERROR` with evidence.

If any **mandatory** question lacks a reliable answer, mark **INCONCLUSIVE/INCOMPLETE**, never “PASS”.

## 28. Scenario Exercises

### Case A — Semgrep 0 Findings, 0 Source Files

CI checked out the wrong directory containing only `README.md` while rules scan Java.

**Answer:** `NO_COVERAGE`. Fix checkout/cwd/source root; no “green security”.

### Case B — Semgrep 0 Findings, 200 Files Yet Rules Are Python-Only

Codebase is primarily Java and Kotlin.

**Answer:** `CHECK_GAP`. Apply rules matching committed languages and policies. File count alone is insufficient.

### Case C — Semgrep Has 12 Raw Findings Yet Dashboard Shows 0

Aggregated report drops everything below High severity plus baseline suppressions.

**Answer:** Not raw 0; reports must display filter/suppressed counts. Manage triage policy separately.

### Case D — CodeQL Database Built Successfully Yet Missing Module

Database is 300 MB, yet the authentication module was left out of the build command.

**Answer:** `PARTIAL_COVERAGE`. Database size does not prove the auth module is included.

### Case E — CodeQL SARIF `runs: []`

Pipeline sees `codeql-results.sarif` exists and marks pass.

**Answer:** `INVALID/INCONCLUSIVE REPORT` for committed scope; check query execution and exporter.

### Case F — CodeQL Query Suite Lacks Security Rules

Database is complete, yet the job ran a style/code-quality suite.

**Answer:** `CHECK_GAP`. Verify appropriate security query packs/rules ran.

### Case G — ZAP Reports 0 Alerts and Only One `302 /login`

Application has many private APIs.

**Answer:** `AUTH_COVERAGE_GAP`. Fix login/session and `/api/me`; never report private APIs clean.

### Case H — ZAP Passive-Only Matches Plan

Job was scoped solely to check public cookies/headers and observed valid HTTP responses.

**Answer:** 0 passive alerts can be a valid result **within tested passive scope**, not proof of active scan success.

### Case I — ZAP Active Policy Never Enabled

Dashboard still presents an HTML report saying “No alerts”.

**Answer:** If the plan required active checks, this is `CHECK_GAP/SCANNER_INCOMPLETE`. If passive-only was planned, state that scope explicitly.

### Case J — API Returns HTTP 200 Login HTML

Scanner assumed all private requests succeeded.

**Answer:** Flawed positive control. Verify Content-Type, identity, and handler/response contracts.

### Case K — GraphQL Has Only One URL

ZAP reports “100% URL coverage”.

**Answer:** Insufficient operation/field/role coverage; add GraphQL query/mutation inventory.

### Case L — Truncated JSON Report Turned Into `[]` by Parser

A `json.loads` exception was caught and returned an empty list.

**Answer:** `INVALID_REPORT`; fix the adapter, never treat as 0 findings.

### Case M — Stale Report Reused

New CI run failed to download artifact, so dashboard reused last week's file.

**Answer:** `ARTIFACT_MISMATCH`. Require matching run ID/commit/provenance and fail when the fresh artifact is missing.

### Case N — Scanned Changed Files Yet Reported Whole Repo Clean

Only three modified files were analyzed.

**Answer:** Scope overclaim. State “no findings in changed files” and schedule full scans per policy.

### Case O — Low-Privilege Role Receives 403 on Admin Feature

Goal was verifying buyers cannot hit admin, and the positive admin test succeeded.

**Answer:** Likely **passing negative authorization test**. Do not call 403 a coverage gap for that specific test.

### Case P — 403 on POST Due to Missing CSRF

Scanner attempted to check export authorization without a CSRF token.

**Answer:** `INCONCLUSIVE` for export authorization. Test with a valid CSRF positive control; never disable CSRF.

### Case Q — Semgrep Matches Canary Yet Main Source Root Was Ignored

Rule smoke fixture emitted one finding.

**Answer:** Rule works in lab, yet real code remains `NO_COVERAGE`. Canaries never replace source inventories.

### Case R — Scanner Emits 3 Findings Then Times Out

Report has results and CI checks only `len(results) > 0`.

**Answer:** Triage the three findings while flagging `PARTIAL_COVERAGE/SCANNER_ERROR`; do not call analysis complete.

### Case S — ZAP Has 0 Alerts Yet Manual Test Finds BOLA

Buyer A reads Buyer B's order violating policy in test fixtures.

**Answer:** BOLA confirmed by evidence; ZAP lacks built-in object ownership oracles, so an empty ZAP report does not contradict it.

### Case T — Tool Upgraded, Parser Misunderstands New Format

Results moved to a different field and parser returned empty array.

**Answer:** `UNSUPPORTED_SCHEMA/INVALID_REPORT`. Update schema adapters and test fixtures before trusting 0.

## 29. Practical Exercise: Building a Pipeline Report Classifier

Suppose a team has three reports:

```text
semgrep-results.json
codeql-results.sarif
zap-baseline.json

Expected:
  Semgrep: committed Java/Kotlin source, java-security rules
  CodeQL: database extracting app+payments, security query suite
  ZAP: authenticated buyer API GET routes and passive checks

Actual:
  Semgrep: no results, 0 Java files
  CodeQL: no results, payments module absent
  ZAP: no alerts, 100% private requests redirect to login
```

### 29.1. Tasks

1. Record **tool**, **expected scope**, **actual scope**, **check readiness**, and **error/completion state**.
2. Classify each tool using the internal statuses in Section 2.
3. Identify **one minimum missing piece of evidence** per tool.
4. Propose CI changes to prevent recurrence.
5. Draft an accurate statement for the release manager without saying “0 vulnerabilities”.
6. Define one safe **positive control** for each tool.
7. Separate observed findings from incomplete scan status.

### 29.2. Learner Table Template

| Tool | Expected | Actual | Integrity | Findings | Decision |
| --- | --- | --- | --- | --- | --- |
| Semgrep | Java + security rules | 0 Java files | FAIL | 0 | NO_COVERAGE |
| CodeQL | app + payments | Missing payments | FAIL | 0 | PARTIAL_COVERAGE |
| ZAP | Private GET authenticated | 302 login | FAIL | 0 | AUTH_COVERAGE_GAP |
| Overall | All three complete | Failed | FAIL | Cannot conclude overall | ANALYSIS_INCOMPLETE |

### 29.3. Sample Accurate Statement

> “All three analyzers failed to meet expected coverage criteria: Semgrep received no Java source, CodeQL failed to extract the payments module, and ZAP never reached private APIs. Current reports show 0 findings, yet **evidence is insufficient to conclude there are no alerts within mandatory scope**. Fix configurations and re-run before granting security-check completion.”

This states the problem accurately without exaggerating that “vulnerabilities definitely exist.”

## 30. Final Report Template for a Zero-Finding Run

```yaml
# Example internal report structure; real values must come from tools.
scan_validation_report:
  run_id: "example-ci-run"
  revision: "record-actual-commit"
  deployment: "record-actual-image-digest"
  tool: "Semgrep"
  tool_version: "record-version"
  config_revision: "record-rule-set-digest"

  expected:
    source_roots:
      - "src/main/java"
    rule_groups:
      - "java-security"
    required_files: "derive-from-approved-inventory"

  observed:
    files_scanned: "fill-from-tool"
    files_skipped: "fill-from-tool"
    rule_groups_loaded: "fill-from-tool"
    scanner_errors: "fill-from-tool"
    completed: "fill-from-evidence"

  findings:
    raw: null
    suppressed: null
    visible: null
    confirmed: null

  validation:
    source_coverage: "NOT_VERIFIED"
    check_coverage: "NOT_VERIFIED"
    report_integrity: "NOT_VERIFIED"
    artifact_matches_run: "NOT_VERIFIED"

  decision: "ANALYSIS_INCOMPLETE"
  limitations:
    - "This template does not describe an executed scan"
```

The template intentionally avoids a fake `PASS`. In real runs:
- Populate `actual` from scanner/log data.
- Transition to `COMPLETED_NO_FINDINGS` only when **every mandatory gate passes**.
- Record rationale and owner for approved exclusions.
- If raw reports had findings while visible is 0, record both counts separately.
- State clearly what failed to run and how it will be addressed.

## 31. Controls Preventing Misinterpretation at Handoff

A dashboard or PDF report should separate three blocks:

1. **Analysis health** — complete/partial/error, right source/target?
2. **Security findings** — raw/new/suppressed/confirmed findings.
3. **Coverage and limitations** — untested files/modules/operations/rules/roles.

Example status block:

```text
Analysis health: INCOMPLETE
Observed findings: 0
Reason: Authenticated ZAP access failed
Tested scope: Public catalog only
Missing: /api/orders, /api/reports, admin operations
Next action: Fix test user session and rerun
```

Compared to **“ZAP PASS — 0 alerts”**, this looks less tidy yet is **truthful and actionable**.

### 31.1. Assurance-Appropriate Conclusions

Use concrete language:
- “No findings detected under loaded rules across 120 successfully scanned Java files.”
- “Inconclusive for 22 unextracted `payments` files.”
- “ZAP ran passive checks on public pages only; private APIs lack coverage.”
- “Verified negative A/B authorization across the three listed operations.”
- “Incremental results apply solely to changed files.”
- “One confirmed finding remains open despite dashboard filters showing 0.”

Avoid:
- “Zero vulnerabilities.”
- “Scanner is green so production deploy is 100% safe.”
- “HTTP 200 means the API was tested.”
- “Empty SARIF means CodeQL scanned everything.”
- “No alerts means no bugs.”
- “Scanned one GraphQL URL so GraphQL API is fully covered.”

## 32. Empty-Report Verification Checklist

### Preflight

- [ ] Commit/image digest, branch, and run scan ID are explicitly known.
- [ ] Approved source roots or operation inventory exists.
- [ ] Tool/version and rule/query/scan policies are recorded.
- [ ] Expected modules/files/roles or justified exclusions are documented.
- [ ] Verified CI conditions did not unexpectedly skip scanners.
- [ ] Safe fixtures/canaries/healthchecks available if required.

### For SAST

- [ ] Semgrep confirmed files scanned/skipped and loaded appropriate rules.
- [ ] No parser/config errors were ignored.
- [ ] Scan root and ignore policies match targets.
- [ ] CodeQL database built for the exact source revision.
- [ ] Build/extraction covered all required modules.
- [ ] Queries/packs actually ran without critical query failures.
- [ ] SARIF `runs`/`results`/`invocations` validated against schema.
- [ ] `0 results` never substituted for scan completion evidence.
- [ ] Rule smoke fixtures used only as **supplementary signals**, never replacing coverage.

### For DAST

- [ ] ZAP target/context and HTTPS staging match deployment.
- [ ] Discovery/import found target URLs/operations/HTTP methods.
- [ ] Authentication healthchecks confirm expected principal/tenant.
- [ ] Distinguished 401/403/302/login HTML from real handler responses.
- [ ] Required passive queue/spider/active stages completed.
- [ ] Appropriate rule IDs/policies executed for targets.
- [ ] Passive-only never mistaken for active injection testing.
- [ ] Accounted for SPA/GraphQL/WebSocket/worker coverage gaps.
- [ ] Sent no active requests out of scope or with unapproved side effects.
- [ ] Redacted logs, proxy histories, and reports.

### Reporting and CI/CD

- [ ] Analysis integrity gate operates independently from finding severity gate.
- [ ] Report parse failures never converted into empty findings.
- [ ] Reported raw vs filtered/suppressed counts separately.
- [ ] Artifacts match scan ID and release revision.
- [ ] Tool errors/timeouts/partial runs never hidden by `continue-on-error`.
- [ ] Used explicit states: `NOT_RUN`, `NO_COVERAGE`, `PARTIAL`, `SCANNER_ERROR`, `COMPLETE`.
- [ ] Disclosed exclusions and untested critical operations.
- [ ] Without sufficient proof, concluded **ANALYSIS_INCOMPLETE**, never “security pass”.
- [ ] Assigned owners and regression tests for coverage/remediation fixes.
- [ ] Never replaced technical tool verification with manual guesswork.

### Key Takeaways

- **“0 findings” is merely a count**, not sufficient proof of analysis quality.
- With **Semgrep**, check loaded rules, scanned/skipped source files, and errors; with **CodeQL**, check database extraction, query packs, and SARIF runs; with **ZAP**, check URLs/operations, users/sessions, and stage completion.
- **Exit code 0, report existence, HTTP 200, or green dashboards** can all mislead unless verified against logs and expected scope.
- **What could not be scanned must be reported as untested**, not bug-free. Partial scans can still yield valuable findings, yet cannot certify the whole system.
- **Positive controls** prove part of a tool works; **coverage inventories** prove intended targets were actually checked. Both are required.
- **SAST and DAST complement each other**: source may expose risks DAST never reached, while runtime may differ from source configuration.
- **Integrity gates precede finding gates.** Only after verifying artifacts, scope, rules, execution, and reports can 0 be read as “none detected within tested scope.”
