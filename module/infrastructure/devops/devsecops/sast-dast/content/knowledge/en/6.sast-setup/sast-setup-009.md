# Verifying the Scanner Analyzed the Intended File Set Rather Than Merely Succeeding

A pipeline can display **SUCCESS**, the SAST tool can exit with code `0` and report **0 findings**, yet the outcome remains meaningless if the scanner only pointed at an empty directory, skipped a critical module, or failed to parse the application's language. Therefore, during SAST setup, the first question must be **"which files and data flows did the scanner actually analyze?"** before asking **"how many vulnerabilities did the scanner find?"**.

This lesson belongs to the **SAST Setup** chapter of the **DEVSECOPS_SAST_DAST** module. Learners will learn to define the expected file set, collect evidence of actually scanned files, separate configuration errors from security alerts, handle false positives/false negatives caused by missing scope, and embed verification into CI/CD with tools such as **Semgrep** and **CodeQL**. SAST results are also reconciled against DAST (such as OWASP ZAP) on running applications, though the two techniques have distinct observation scopes.

## 1. "Job Ran Successfully" Differs from "Source Code Was Tested"

First, distinguish four levels of confirmation:

| Confirmation level | Typical evidence | What can be claimed | What CANNOT be claimed yet |
|---|---|---|---|
| **1. Job ran** | Runner started and finished the tool invocation step | Pipeline executed the command | Tool received the intended source |
| **2. Scanner finished** | Exit code, analysis logs, JSON/SARIF report | An analysis task completed per received config | Every expected file was analyzed |
| **3. Scope reconciled** | Expected file manifest compared against actually scanned file list; skip/error logs | Target files appear in the observed processing set per tool reporting capability | All risk flows were caught by rules |
| **4. Analysis effective** | Language/framework-matched rules; canary, rule tests, triage results | Checks are appropriate and capable of detecting target bug patterns | The application has no vulnerabilities |

**A 0-findings result is only a statement about what the tool saw under the rules it actually ran.** It does not prove code is safe without knowing *what was scanned*, *what was skipped*, *which rules applied*, and *whether extraction or parsing errors occurred*.

For example: in a monorepo holding `services/payment` and `services/catalog`, CI runs:

```bash
cd services/catalog
semgrep scan --config auto .
```

If the release target is `services/payment`, the command succeeds while **never scanning payment code**. Do not "fix" this by raising severity or swapping rulesets; fix the scan scope.

### 1.1. Four File Sets to Distinguish

Suppose `R` is the commit under verification:

- **Expected (E):** files within the approved scope, present in the corresponding checkout/build, that should be analyzed.
- **Discovered (D):** files seen by the tool after traversing root directories, ignore/include/exclude rules, Git rules, and file-support rules.
- **Analyzed (A):** files with evidence of analysis by the tool; some tools report per-file details, while others require extraction from logs/diagnostics.
- **Finding files (F):** files with emitted alerts.

The proper relationship is typically **`F ⊆ A ⊆ D`**, provided paths are normalized identically. **`F` does not represent `A`**: files without alerts may still have been scanned properly. Conversely, even when `E ⊆ A`, analysis quality still depends on rules, framework models, and code extraction.

Sets to investigate:

```text
Missing     = Expected - Analyzed
Unexpected  = Analyzed - Expected
Coverage %  = |Expected ∩ Analyzed| / |Expected| × 100%

Example:
Expected = 180 files selected with right language and scope
Analyzed = 157 expected files + 12 out-of-scope files
Missing  = 23
Coverage = 157 / 180 ≈ 87.2%
```

**Never compute coverage by total file count alone.** For example, 180/180 in count can still be wrong if 20 critical files were missed and replaced by 20 out-of-scope files. **Compare by normalized paths, file types, and modules.** With CodeQL, a list of paths inside the database still does not prove every interprocedural flow was modeled accurately.

## 2. Why Scanners Miss Files Even When Commands Exit Cleanly

| Drift source | Symptom | How to verify |
|---|---|---|
| **Wrong working directory** | `.` points elsewhere than the target repo or service | Log absolute working directory and target arguments at runtime |
| **Wrong checkout/commit** | Runner analyzes default branch or stale commit | Reconcile commit SHA across checkout, artifacts, and reports |
| **Wrong source root** | Scans only a root lacking source, or only one microservice | Compare requested paths against configured roots |
| **Overly broad include/exclude** | `test`, `generated`, `vendor`, or `src` gets dropped | Inspect all excludes, ignore files, and skip-reason logs |
| **Git ignore / discovery rules** | Files skipped by SCM rules, or untracked/generated files missing | Compare tracked, ignored, and actual on-disk files |
| **Rules do not support language** | Scanner sees files yet has no matching rules | Log rulesets, languages, and executed rules per language |
| **File limits** | Oversized files, parse errors, unsupported extensions, or timeouts | Inspect skipped/error statistics and exact reasons |
| **Build/codegen not run** | Generated interfaces/mappers exist only post-build | Compare scan timing against codegen step; check build outputs |
| **CodeQL extraction missing facts** | Missing files or unresolved type info due to failed build | Inspect database creation logs, extracted file counts, build mode |
| **"Changed-files-only" scope** | Misses flows from changed files into older code | Separate incremental/PR scope from full baseline |
| **Submodule/LFS or sparse checkout** | Actual code missing on runner | Inspect checkout step and existence of required assets |
| **Symlink/path normalization** | Tool skips symlinks or normalizes paths differently | Normalize paths and confirm tool traversal rules |
| **CI conditions** | Step skipped, `continue-on-error`, mishandled exit codes | Check logs, step statuses, triggers, and error reports |

Ignore behaviors, symlink traversal, supported languages, build modes, and report fields **can vary across tool versions**. Never extrapolate defaults from one tool to another; record and verify the exact active version.

### 2.1. Dangerous Failure Mode: Report Exists While Source Is Missing

Sometimes CI emits a valid SARIF or JSON file even though the scan contained no business code. Artifact existence proves **an artifact was generated**, not **the scope was analyzed**.

Likewise, a report with 15 findings does not ensure adequate coverage if all 15 came from `examples/` while `services/payment/src` was skipped.

## 3. Define a "Scope Contract" Before Invoking the Scanner

Before scanning, write down **which code must be scanned and which exclusions are approved**. This is a scope-design step, not an outcome left to tool heuristics.

Example three-component system:

```text
repo/
├── services/
│   ├── orders/
│   │   ├── src/main/java/...
│   │   ├── src/test/java/...
│   │   └── target/generated-sources/...
│   ├── payments/
│   │   └── src/...
│   └── catalog/
│       └── src/...
├── web/
│   └── src/...
├── rules/
└── reports/
```

If a release includes Orders API and `web`, a scope contract may hold:

| Field | Example value | Explanation |
|---|---|---|
| **Commit** | `abc1234` | Exact code built and released |
| **Target** | `services/orders/src`, `web/src` | Two components in scope |
| **Language** | Java, TypeScript | Use matching rules and extractors |
| **Required paths** | Controllers, services, repositories, API handlers, auth configs | Must not be skipped |
| **Allowed exclusions** | Binaries, temp build artifacts, separately assessed vendor code | Document reason and approver |
| **Generated code policy** | Source/annotations in scope; check codegen when needed | Avoid losing generated entrypoints/implementations |
| **Scanner config** | Semgrep/CodeQL versions, rule packs, ignore lists | Enables reproducible results |
| **Proof of scan** | File manifest, scanned/skipped paths, errors, canary/rule test | Separates "ran" from "scanned accurately" |

An illustrative **internal documentation manifest**, not native syntax understood by Semgrep or CodeQL:

```yaml
scopeContract:
  commit: abc1234
  root: repo
  requiredLanguages: [java, typescript]
  requiredRoots:
    - services/orders/src/main/java
    - web/src
  requiredFiles:
    - services/orders/src/main/java/com/example/OrdersController.java
    - web/src/api/orders.ts
  allowedExclusions:
    - path: reports
      reason: CI outputs; not application source
    - path: services/orders/target/classes
      reason: compiled artifacts analyzed separately if needed
  verification:
    requirePositiveFileCount: true
    failOnUnexpectedMissingRequiredFiles: true
    inspectSkipReasons: true
    requireCanaryRuleResult: true
```

Translate this manifest into actual CI verification steps. **Never use `allowedExclusions` as an excuse to drop critical source**; e.g., a generated controller may provide route mappings required for analysis, so exclusion decisions need verification.

### 3.1. Building the Expected List Independently of the Scanner

In Git repositories, `git ls-files` retrieves **tracked files** in the checkout. Example on a Linux/macOS runner from repository root:

```bash
git rev-parse HEAD
git ls-files -- services/orders/src/main/java web/src
```

This command omits untracked files, post-build generated artifacts, or uninitialized submodules. If those files belong in scope, also list **actual files on disk after generation/checkout**, and verify Git LFS/submodule/sparse-checkout status. Any discrepancies need explicit reasons.

When filtering by file type, derive set `E` from **files supported by the scanner within scope policy**. Do not ask a Java scanner to analyze PNGs or binaries and count them as "missed files."

## 4. Verifying Semgrep Scan Scope

Semgrep analyzes source files per configured rules. When running, distinguish:

1. **Target:** directories/files passed to the CLI.
2. **Discovery:** Semgrep traverses targets, applying Git/ignore/include/exclude rules and file limits.
3. **Rule applicability:** which rules match files by language.
4. **Analysis/results:** processed files, parse or scan errors, and findings.

### 4.1. Starting from Explicit Target Arguments

Example using the tool's auto-configured registry rules:

```bash
# Run from repository root, in a runner with Semgrep installed.
mkdir -p reports

semgrep scan \
  --config auto \
  --json \
  --output reports/semgrep.json \
  --verbose \
  services/orders/src/main/java web/src
```

`--config auto` may require network access/permissions to rule sources depending on version and environment. In CI systems needing strict reproducibility, pin rulesets or use reviewed local rules. **This command does not by itself verify** that every expected file was scanned.

Collect at minimum:

- Semgrep version, rule configuration, and specific targets.
- Commit, working directory, checkout type, and module layout.
- Scan/skip statistics, **scanned file list if provided by version/schema**, skip reasons, and errors.
- JSON or SARIF report; alert counts by rule/language.
- Presence of critical sources in output/scope and canary results.

In certain Semgrep versions, JSON includes `paths.scanned` and `paths.skipped`; **check your exact version's schema before writing CI parsers**, as fields and path formatting can vary across engines/scan modes. Never assume every report always returns a complete file list. If absent, use verbose logs and version-appropriate target checks; **never treat an empty list as 0 scanned files or default to PASS**.

### 4.2. Example File-List Check Using JSON

Suppose your active CLI version **does** emit `paths.scanned` as a list of file paths. On a runner with `jq`:

```bash
jq -r '.paths.scanned[]?' reports/semgrep.json \
  | sort -u > reports/semgrep-scanned-paths.txt

# Fail if no paths were extracted at all.
test -s reports/semgrep-scanned-paths.txt
```

This only proves *some* paths were reported as scanned. To spot omissions, construct set `E` and compare normalized paths. If the current JSON lacks `paths.scanned`, **the verification job must report an unsupported schema** and require updating the extractor, rather than silently marking PASS.

Illustrative comparison once paths are normalized relative to repo root:

```bash
# Both lists are sorted uniquely and contain only required sources.
comm -23 reports/expected-files.txt \
  reports/semgrep-scanned-paths.txt \
  > reports/missing-files.txt

test ! -s reports/missing-files.txt
```

`comm -23` outputs files in `E` absent from `A`. Normalize path separators, case sensitivity on matching filesystems, `./` prefixes, and symlinks prior to comparison. Group outputs by service, language, and critical files for traceable reporting.

### 4.3. Investigating Ignore/Exclude Behavior with Concrete Evidence

When discovering `services/orders/src/main/java/.../PaymentService.java` missing from `A`:

1. Check whether the file exists on that commit and runner.
2. Check whether CLI targets include its parent directory.
3. Inspect `.gitignore`, `.semgrepignore`, or matching ignore configs; precedence and ignore semantics vary by tool/version.
4. Check if `--include`, `--exclude`, size limits, language, or parse errors skipped it.
5. Rerun with verbose logging targeting only the module/file under investigation.
6. Fix root cause and re-reconcile `E` and `A` before relying on results for release decisions.

Never wipe out all ignore lists just to "hit coverage," as that risks scanning thousands of build artifacts, sensitive data, or out-of-scope third-party code. Exclude **with justification and control**, and verify no critical paths were dropped.

## 5. Verifying CodeQL Databases and Scope

CodeQL does not simply "grep" source: depending on language and setup, CodeQL typically **creates a code database** via extractors, type info, dependencies, and builds or appropriate analysis modes. Hence you must prove both **database creation** and **query execution**.

### 5.1. Three Verification Layers

| Layer | Evidence | Pitfall to avoid |
|---|---|---|
| **Source root/checkout** | Root path, commit, language, and real sources on runner | Creating database from folder missing the released service |
| **Code extraction** | Database creation logs, extracted files, dependency/type errors, build mode | Build fails or skips codegen yet queries run on partial code |
| **Query analysis** | Query suite, query pack version, SARIF report, error diagnostics | Seeing valid SARIF and assuming all files or bugs are covered |

Formal CLI example for a Java service, run from project root with build environment and matching CodeQL CLI prepared:

```bash
# Illustrative command; paths/builds must be adapted to real repositories.
codeql database create reports/codeql-orders-db \
  --language=java \
  --source-root=services/orders \
  --command="./services/orders/mvnw -f services/orders/pom.xml -DskipTests package"

codeql database analyze reports/codeql-orders-db \
  codeql/java-queries \
  --format=sarif-latest \
  --output=reports/codeql-orders.sarif
```

In practice, database creation for Java and other languages depends on **CLI version, build mode, and how extractors process source**. Some modes need no explicit build command; some projects need dependencies, environment variables, annotation processors, or custom build commands. This example shows you must verify **source root and extraction**, not merely run `database analyze`.

**Do not treat the SARIF file as a list of all analyzed files.** SARIF highlights locations tied to findings; clean files without alerts may never appear. To verify CodeQL scope, examine database/extractor data, database creation logs, and diagnostics appropriate to your CodeQL version; confirm critical files/modules were extracted and no serious code-processing errors were ignored.

### 5.2. Impact of Generated Code and Builds

For example, Spring/Java using Lombok, MapStruct, OpenAPI Generator, and annotation processors:

- Scanning source too early may miss **generated interfaces/implementations**.
- Builds missing dependencies or annotation processors can leave CodeQL with less type resolution than expected.
- Generated code may live in `target/generated-sources` and remain untracked by Git.
- Calls dispatched via frameworks/reflection/proxies may lack edges in call graphs even when files are extracted.

Therefore separate **file coverage** from **semantic coverage**:

```text
File coverage:
  Is "OrdersController.java" inside the analyzed code set?

Semantic coverage:
  Does SAST recognize @RequestBody as HTTP data?
  Does it trace Controller → Service → Repository?
  Does it recognize parameterized query APIs as safe in context?
```

Verifying the right files is necessary, **not sufficient** to assert the analyzer understands every data flow. Supplement with rule/query tests and framework-aware canary cases.

### 5.3. Multiple Languages, Multiple Databases

A monorepo with Java, TypeScript, and Python may need separate scanner configurations or databases for **each language**. Never treat a successful Java scan as covering JavaScript or Python. In reports, track at minimum:

| Service | Language | Expected scope | Tool/config | Extracted/scanned | Issues |
|---|---|---|---|---|---|
| Orders API | Java | `services/orders/src/main/java` | CodeQL Java + Semgrep | Needs evidence | Check annotation processors |
| Payment worker | Python | `workers/payment` | Semgrep Python or matching CodeQL | Needs evidence | Check event handlers |
| Web frontend | TypeScript | `web/src` | Semgrep TS / CodeQL JS/TS | Needs evidence | Check framework routes |
| Deployment config | YAML/IaC | `deploy/` | Appropriate specialized rules | Needs evidence | Do not treat as JS/Java source |

In the table, "Needs evidence" is an *unexecuted* status, not an assertion about the actual system.

## 6. Using Canaries to Prove the Scanner Actually Sees Files

A **canary** is a test snippet intentionally crafted to *reliably match a specific rule*, used to verify scan paths and rule execution. Place it in a **dedicated test fixture** with clear provenance, never introducing dangerous behavior into released applications.

### 6.1. Simple Canary for Semgrep

Example fixture `tests/sast-canary/scope-canary.js` in a test branch or dedicated CI environment:

```javascript
// Safe marker strictly for rule verification, not production application code.
console.log("SAST_SCOPE_CANARY");
```

Local rule `rules/sast-scope-canary.yml`:

```yaml
rules:
  - id: sast-scope-canary
    languages: [javascript]
    severity: INFO
    message: "Canary was analyzed"
    pattern: console.log("SAST_SCOPE_CANARY")
```

Invoke the scanner against the fixture:

```bash
semgrep scan \
  --config rules/sast-scope-canary.yml \
  --json \
  --output reports/canary.json \
  tests/sast-canary/scope-canary.js
```

Then confirm **rule ID** `sast-scope-canary` appears in findings inside `canary.json`. A verification script can inspect a verified JSON structure; e.g., many versions report rule ID at `results[].check_id`:

```bash
jq -e '
  any(.results[]?; .check_id == "sast-scope-canary")
' reports/canary.json
```

**Note:** this example verifies **rule and fixture**, and does not automatically prove the production scan command covered production code. For a canary to prove discovery paths, place the fixture deliberately inside the target/ignore policy of the scan being checked and run the corresponding rule in an independent verification job; in parallel, continue reconciling manifest `E` against `A` for real files.

Keep canaries out of release artifacts or strictly inside approved fixture directories. Never turn a canary into an exploitable vulnerability, never ship dangerous payloads into production apps, and never use matched canary counts as a security score.

### 6.2. Canaries for Complex Data Flows

Suppose a Spring application has `@RequestParam → service → repository`. Create a **separate test fixture** with one data path intentionally concatenating input into a query and one **safe** path using bound parameters. Goals:

1. SAST must flag the risky pattern when rules/queries are expected to support it.
2. SAST must not flag the parameterized sample if the engine models it properly.
3. Whenever rules, frameworks, or build configurations change, rerun the test fixture.
4. DAST/API tests on staging using synthetic data verify runtime behavior.

A syntactic canary does not prove data-flow analysis; a data-flow canary does not prove an entire security policy. Match the verification check to the exact question under evaluation.

## 7. Designing a Quality Gate for "Exact File Set"

A trustworthy quality gate must **verify both scope and security findings**.

```mermaid
flowchart TD
    A["Check out exact commit"] --> B["Build manifest E\nrequired files & modules"]
    B --> C["Prepare build/codegen\nwhen needed"]
    C --> D["Run SAST Semgrep/CodeQL\nsave logs & artifacts"]
    D --> E{"Scanner, parser,\nor extractor errors?"}
    E -->|"Yes"| F["INCONCLUSIVE / FAIL setup\nInvestigate"]
    E -->|"No"| G["Collect A and skip reasons"]
    G --> H{"E covered and\ncritical paths present?"}
    H -->|"No"| F
    H -->|"Yes"| I["Canary and rule tests"]
    I --> J{"Canaries working?"}
    J -->|"No"| F
    J -->|"Yes"| K["Triage findings and\nrelease policy"]
```

### 7.1. Minimum Independent Checks

| Check | Example PASS condition | If unmet |
|---|---|---|
| **Exact commit/root** | SHA and scan folder match build under review | Rerun on exact checkout |
| **Actual source present** | At least one supported file in every required module | Block due to empty scope or missing source |
| **Critical files present** | Controllers, authorization, payment service, key repositories not skipped | Investigate targets, ignores, build, and scanner |
| **Reconcile E vs A** | No required files missing; exclusions justified | Block, or record policy-approved exception |
| **Rules/languages applied** | Appropriate ruleset executed per language | Fix rule pack or pick suitable scanner |
| **Build/extractor succeeded** | No unresolved critical extraction errors | Do not use incomplete report for PASS |
| **Canaries passed** | Verification rule catches known fixture | Inspect discovery/engine/rule mechanism |
| **Findings triaged** | New findings handled by severity, evidence, owner | Block or manage exceptions per policy |

**Practical rule:** separate three outcomes: `SCAN_EXECUTED`, `SCOPE_VERIFIED`, and `SECURITY_REVIEWED`. Record each status in CI artifacts so reviewers know exactly what a green job proves.

### 7.2. Never Use "Scanner Exit Code 0" as the Entire Gate

Some CLIs offer fail-on-finding flags; others only fail on tool errors. For instance, Semgrep has flags adjusting exit codes by finding category/config, whereas CodeQL typically runs queries to emit reports triaged separately.

Regardless of mode, **exit code is only one data point**. CI must also read file counts, rule/language distributions, errors/skips, and exception lists before concluding analysis was sufficient.

### 7.3. Structured Report

An **illustrative** record:

```yaml
scanId: sast-orders-pr-427
source:
  commit: abc1234
  repositoryRoot: repo
  buildId: orders-2026-12-07.1
scanner:
  name: Semgrep
  version: "<pinned-version>"
  target: services/orders/src/main/java
  ruleset: "<pinned-ruleset>"
coverage:
  expectedFiles: 180
  scannedExpectedFiles: 157
  missingFiles: 23
  unexpectedFiles: 12
  requiredPathsCovered: false
  reportPathEvidence: "reports/scanned-paths.txt"
  missingPathEvidence: "reports/missing-files.txt"
quality:
  canaryPassed: true
  scannerErrors: 0
  scopeVerified: false
  findingCount: 0
decision: BLOCKED_SCOPE_GAP
```

**Correct conclusion for this sample data:** even with `findingCount: 0` and canary PASS, **block security sign-off** because 23 expected files are missing and required paths remain uncovered.

## 8. Reconciling with DAST Without Confusing Scope

**SAST** inspects code/configs loaded into the scanner; **DAST** sends requests to a running application. DAST tools like OWASP ZAP help verify behavior, yet cannot replace proving the static scanner saw the intended files.

| Observation | Accurate interpretation | Next verification step |
|---|---|---|
| Semgrep 0 findings, ZAP reports SQL injection | SAST rules may lack models, sources/sinks, or scan missed files | Check SAST scope, dataflow, and real implementation |
| Semgrep alerts SQL injection, ZAP baseline 0 alerts | No contradiction: baseline focuses on passive checks and may not reach endpoint | Triage SAST alert; use authorized active/dynamic tests |
| CodeQL database misses generated controller, ZAP hits endpoint | Static scanner may lack generated entrypoints or source mappings | Review build/codegen, extractor, and source models |
| DAST login fails, SAST 0 findings | Neither result proves application safety | Fix auth context and confirm independent scopes |
| SAST covers all Java files, TS web frontend unscanned | Coverage holds for Java portion only | Add scanner/language and manifest for frontend |

**Distinguish false negative from coverage gap:** if an in-scope file was never scanned, record **coverage gap** first. If the file was scanned with appropriate rules yet missed a proven risk, it is a **false negative** needing rule/model improvement.

## 9. Three Investigation Scenarios from CI/CD

### 9.1. Scenario A — Zero Alerts Because of Wrong Directory

**Input:** `payment-service` release; CI command runs from `services/catalog` targeting `.` and reports 0 findings.

**Analysis:** `services/payment/src` was outside the target. This is a **scope error**, yielding zero evidence about payment security.

**Resolution:** change working directory or pass explicit target, log commit and root, build expected payment manifest, compare scanned paths, and rerun. Never close a "no vulnerabilities" ticket from the stale scan.

### 9.2. Scenario B — Alerts Exist Yet Critical Controllers Were Skipped

**Input:** Semgrep returns 12 findings in `web/src`; `services/orders/src` is absent from the report because `--exclude` accidentally matched `services`.

**Analysis:** the scanner worked and emitted findings, yet coverage is **insufficient** to gate `orders`.

**Resolution:** inspect targets/excludes/ignore lists, remove erroneous exclusions, reconcile `E/A` per module, and rerun. You may triage those 12 findings, without treating them as representative of the whole system.

### 9.3. Scenario C — CodeQL Queries Run While Build Extraction Was Incomplete

**Input:** CodeQL creates a database, completes queries, and emits SARIF; however, a Java annotation processor failed, leaving MapStruct implementations absent from the analyzed build.

**Analysis:** inspect extractor/build logs and confirm whether the database holds required files/dependencies. Never claim full `controller → repository` coverage from SARIF alone.

**Resolution:** fix build/codegen, rebuild a clean database using exact tools and source root, inspect diagnostics, and rerun queries. Add a fixture/canary traversing the mapper to verify semantic coverage.

## 10. Practice Exercises

### Exercise 1 — Reading a Scope Report

Given two scan runs:

| Metric | Scan A | Scan B |
|---|---:|---:|
| Exit code | 0 | 0 |
| Expected files | 120 | 120 |
| Scanned files belonging to E | 116 | 120 |
| Findings | 7 | 0 |
| Critical parser errors | 0 | 0 |
| Authorization controller missing | Yes | No |

**Question:** Which scan provides adequate basis to conclude the intended file set was scanned?

**Hint:** Scan B provides evidence covering set `E`; Scan A missed a critical controller despite 7 findings. Still, Scan B requires verifying languages, rules, and analysis models before making security claims. **0 findings does not equal zero vulnerabilities.**

### Exercise 2 — Creating a Reconciliation Manifest

Given layout:

```text
repo/
  app/src/main/java/
  app/target/generated-sources/
  web/src/
  vendor/
  reports/
```

Build a manifest for the Java application and TypeScript frontend. Specify mandatory sources, handling of generated sources, justified exclusions for `reports`/`vendor`, scanners/languages to run, how to collect `E`, and how to collect `A`. Mark files absent pre-build and require post-codegen verification.

### Exercise 3 — Tracing Unexpected Skips

CI reports:

```text
Expected Java source: 98 files
Observed Java scanned paths: 63 files
Skipped:
  25 matched ignore rule
  10 parsing/size/other reasons
Scanner exit code: 0
```

**Question:** Can you release based on this SAST gate?

**Hint:** Not yet. Identify which 35 files were dropped, separate valid exclusions from dropped critical paths, resolve parse/size errors, and re-reconcile. Exit code does not replace analyzing skip reasons.

### Exercise 4 — Designing a Canary

Write a JavaScript fixture containing marker `SAST_SCOPE_CANARY` and a Semgrep rule matching only that marker. Run the rule on the fixture, verify the rule ID appears in JSON; then deliberately point the target to a folder without the fixture. Record outcomes and explain why canary PASS must still be paired with manifest reconciliation over application sources.

### Exercise 5 — Evaluating SAST + DAST

CodeQL reports no issues in a Java API, whereas ZAP alerts on missing authorization checks on an endpoint confirmed with two test accounts. Outline a plan:

1. Verify which build/commit owns the endpoint and map to source.
2. Confirm controller/service/repository files exist in the CodeQL database.
3. Inspect framework security models and active rules/queries.
4. Classify as coverage gap or false negative; fix root cause.
5. Rerun SAST and authenticated API tests in an authorized environment.

## 11. Checklist Before Marking "SAST Scope Verified"

- [ ] Confirmed exact commit SHA, working directory, source root, build, and modules in release.
- [ ] Created manifest of expected files **E** independently of scanner, covering supported files/languages in scope.
- [ ] Collected scanned file list **A** or equivalent extraction evidence per active tool.
- [ ] Reconciled **E − A** by path, not just count; explained every missing critical file.
- [ ] Inspected out-of-scope files (`A − E`) and rationale to avoid scanning unintended artifacts.
- [ ] Reviewed include/exclude rules, `.gitignore`, `.semgrepignore`, and related ignore settings.
- [ ] Inspected files dropped due to size, parse errors, timeouts, unsupported languages, or build/extractors.
- [ ] For generated code, know generation timing and impact on source/dataflow coverage.
- [ ] For CodeQL, verified database/extraction/build contains required code without severe masking errors.
- [ ] For Semgrep, verified targets, rule applicability, skip logs, and reports per tool schema.
- [ ] Maintain appropriate canary or rule tests with evidence they run; never substitute canaries for file inventories.
- [ ] Assessed each module/language individually, including inside monorepos and PR scans.
- [ ] Report conclusions distinguish `SCAN_EXECUTED`, `SCOPE_VERIFIED`, and `SECURITY_REVIEWED`.
- [ ] Interpret "0 findings" only after understanding scope, rules, tool errors, and analysis limits.
- [ ] CI/CD blocks or flags `INCONCLUSIVE` when scope evidence is missing; exceptions require rationale and owner.
- [ ] Reconciled SAST findings with dynamic/DAST testing when runtime behavior verification is needed.

**Conclusion:** **SAST succeeding describes a process; SAST analyzing the right file set describes evidence scope.** For scan results to be trustworthy, you must know what you expect to scan, what the tool actually received and analyzed, what it skipped, and why. Semgrep requires checking target/discovery/rule applicability; CodeQL additionally requires checking source root, build, and database extraction. Once coverage evidence is in hand, teams have a solid foundation to triage findings, test false negatives intentionally, pair with DAST, and make safe CI/CD decisions.

## References

- [Semgrep Documentation](https://semgrep.dev/docs/) — how to run scans, rules, scan path configuration, and result reporting.
- [Semgrep Ignore Files and Folders](https://semgrep.dev/docs/ignoring-files-folders-code) — file-ignoring behavior to verify against your exact CLI version.
- [CodeQL CLI Documentation](https://docs.github.com/en/code-security/codeql-cli) — database creation, code extraction, and query analysis.
- [CodeQL: Creating CodeQL Databases](https://docs.github.com/en/code-security/codeql-cli/using-the-codeql-cli/creating-codeql-databases) — source root requirements and build modes.
- [OWASP Code Review Guide](https://owasp.org/www-project-code-review-guide/) — interpreting and verifying weaknesses via source code.
- [OWASP Web Security Testing Guide](https://owasp.org/www-project-web-security-testing-guide/) — testing deployed behavior to complement SAST evidence.
