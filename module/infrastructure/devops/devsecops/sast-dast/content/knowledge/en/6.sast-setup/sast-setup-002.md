# Choosing Between Build-Required and No-Build Analysis Modes

When introducing **Static Application Security Testing (SAST)** to a project, one of the first decisions is: **can the tool analyze source code immediately after checkout, or does it need to run the build process to gather full context?** Choosing the wrong mode can slow down the pipeline, miss code branches that are actually deployed, or produce results that look valid while having low coverage.

In the **SAST Setup** chapter of the **DEVSECOPS_SAST_DAST** module, this lesson guides you in choosing the right analysis mode for source code and applications, especially when using **Semgrep** and **CodeQL**. After setup, SAST results must be read and verified, false positives handled, and then combined with DAST (such as OWASP ZAP) in CI/CD to verify actual behavior when the application runs.

**Objective:** You will be able to distinguish *buildless/source-only* from *build-aware/build-required*, determine requirements by language and tool, run a trial scan in each mode, inspect coverage, and design a pipeline that accurately reflects system risk.

> **Terminology note:** "No-build" means **the analyzer does not require executing the application build step to collect analysis data**. It does not mean you skip checkout, dependencies, configuration, runtime, or environment preparation. A pipeline can still build to run unit tests or package artifacts even if the SAST step itself uses a no-build mode.

## 1. Where Do the Two Analysis Modes Differ?

### No-build / source-only analysis

The tool reads what is available in the repository: source files, syntax, program structure, imports, configurations, and other information the engine can infer **without executing project compilation commands**. Depending on the language and engine, analysis may stop at pattern matching or advance to semantic and data-flow analysis.

For example, a Semgrep rule can detect a string concatenation pattern from HTTP input into an SQL query call by analyzing source code. To find this suspicious location, Semgrep usually does not need to run `npm run build`, Maven, or Gradle. Even so, the rule must understand language syntax, framework models, and data paths; not every string concatenation pattern is a real vulnerability.

**Strengths:** easy to run on developer machines and pull requests, fast feedback, low build-environment dependency overhead. **Limitations:** information produced during compilation such as macros, target variants, generated code, type/classpath details, or certain library bindings may be missing, depending on the language and tool.

### Build-aware / build-required analysis

The analyzer collects source code in the context of the build process: compiler commands, include paths, macros/preprocessors, dependencies, project graph, generated sources, or type information. Some tools use this process to build an analysis database, such as a CodeQL database.

**Strengths:** better reflects actual compilation configuration, especially in projects compiling multiple targets or using code generation. **Limitations:** depends on a successful build, toolchain/SDK, environment configuration, and processing time; may observe only the targets that were built.

Do not assume "with build" always finds more bugs: rule/query quality, library modeling, data paths, and build coverage still determine results. A build that only compiles module A does not guarantee scanning module B.

| Criterion | No-build | Build-aware |
|---|---|---|
| Primary input | Source/repository and context inferred by the engine | Source combined with build operations, flags, and context |
| Compiler/SDK dependency | Usually lower | Usually higher |
| Feedback time | Often suitable for fast PR scans | Can take preparation and compilation time |
| Macros, conditional compilation | Can see text but struggles to reflect actual build branches | Can reflect macros/targets processed by the compiler |
| Generated sources | Only visible if files already exist or were pre-generated | Can see code generated during the observed build |
| Dependencies, types, frameworks | Depends on engine's inference capability | Gains extra facts from build, though complete modeling is not guaranteed |
| Reproducibility | Needs pinned rules, tool, and source scope | Needs pinned rules, toolchain, dependencies, and build command as well |
| Omission risk | Code absent from source tree, build conditions, unsupported engine flows | Targets/build configurations not executed, source outside build graph |
| Success indicators | Scans target files completely, no parser/rule errors | Build/extraction succeeds, database has full source, and queries run |

## 2. Not Every "Build" Means the Same Thing

In practice, at least three distinct activities are easily lumped together as "build":

1. **Installing dependencies / restoring packages:** `npm ci`, `pip install`, `dotnet restore`, downloading Gradle dependencies. This work does not necessarily compile source code.
2. **Compiling or producing artifacts:** `mvn package`, `./gradlew classes`, `dotnet build`, `cmake --build build`, transpiling TypeScript, or compiling native code.
3. **Extraction for SAST:** the analyzer reads source independently, or observes the build process to identify files, configs, and program representations to analyze.

Therefore, the following statements can all be **simultaneously true**:

- CI runs `npm ci` and functional tests; Semgrep still analyzes **without requiring a build**.
- A Java project may build to create artifacts; a supported CodeQL configuration can still choose **no-build** mode to create a database from source.
- A C/C++ application builds successfully, yet CodeQL was only run on a test target and has not observed the production target requiring assessment.
- A scan run succeeding in no-build mode may still **miss auto-generated files** or configuration-dependent code branches.

**Principle:** analysis mode must be evaluated based on **how much code and context the tool actually observes**, not merely on the presence of a `build` command in CI.

## 3. Choosing Mode by Language, Engine, and Vulnerability Type

Support capabilities vary by **tool version, language, and analysis type**. The table below gives initial direction for experimentation, not a list guaranteeing support in every configuration.

| Project | Starting choice | When to consider build-coupled analysis | What to verify |
|---|---|---|---|
| JavaScript/TypeScript web, Node.js | Source-only for fast SAST with suitable rules; CodeQL can be used per supported tool mode | TypeScript/bundling generates code, routes, or special server code missed by source scan | Did it scan the right `src`, necessary generated code, framework, and API routes? |
| Python | Source-only is usually a reasonable starting point | Generated code, plugins, dynamic imports, or packaging config alters behavior | Are imports and runtime flows outside inference scope? |
| Java/Kotlin | Semgrep source-only; CodeQL uses supported mode: no-build, autobuild, or manual build depending on context | Annotation processors, generated classes, complex Gradle/Maven configs, multiple source sets | Do database/queries cover all modules, Kotlin/Java code, classpath, and generated sources? |
| C#/.NET | Early source scan; consider CodeQL with version-supported mode | Multi-project solutions, source generators, conditional symbols, different target frameworks | Correct solution, target framework, and compilation conditions? |
| C/C++ | Prefer approaches providing actual build context for deep analysis | Macros, headers, templates, include paths, toolchain, and multiple compile targets strongly affect code | Are build commands, `-D` configs, headers, and targets to protect recorded? |
| Go and other compiled languages | Start from the analyzer's supported capabilities for your version | Build tags, generated files, module resolution, or complex library models | Does packaged/deployed code match the analyzed scope? |

**With Semgrep:** the common workflow is analyzing source with a ruleset; no project build is needed for basic pattern matching. Certain deep or cross-file analysis capabilities depend on the engine/edition and language in use. Do not treat a single `semgrep scan` run as proof that all cross-file data flows were analyzed.

**With CodeQL:** the tool builds a **database** per language, then runs queries. Depending on language/version, database creation may support modes such as `none` (no build), `autobuild` (tool auto-selects command), or `manual` (user supplies command). Do not force one mode onto all languages. Before configuring CI, consult the support matrix for your exact CodeQL CLI or CodeQL Action version and test on a real repository.

**With OWASP ZAP:** this is DAST, requiring a running application/API to observe requests/responses. Whether SAST needs a build or not **does not eliminate** the step of deploying a DAST test environment.

## 4. Decision Tree for Real Projects

```mermaid
flowchart TD
    A[Select repository and detection goals] --> B{Does analyzer support language?}
    B -->|No| X[Choose another tool or supplementary technique]
    B -->|Yes| C{Is build/extraction mandatory?}
    C -->|Yes| D[Configure build-aware with real targets]
    C -->|No| E{Is compile context or codegen critical?}
    E -->|Yes| F[Test both modes if supported]
    E -->|No| G[Start with no-build]
    D --> H[Verify source coverage and queries/rules]
    F --> H
    G --> H
    H --> I{Are target code and risks covered?}
    I -->|Not yet| J[Adjust build, rules, scope, or add tests]
    J --> H
    I -->|Yes| K[Integrate into CI/CD and verify periodically]
```

An effective selection process can follow six questions:

1. **What are the language/framework and bug types?** For example: injection from untrusted data, hardcoded secrets, insecure configuration, use-after-free in C++, missing business authorization.
2. **Does the engine support this analysis in no-build?** Verify rules/queries and versions. For simple syntactic rules, building may add no proportional value.
3. **What does the build add that source scanning lacks?** Include paths, macros, generated code, type metadata, project references, dependency models?
4. **Can the project build reliably in CI?** Toolchain, private registries, network, SDK licenses, auxiliary services, reproducibility, and execution time?
5. **Which code's risk justifies higher analysis cost?** Libraries handling permissions, payment data, native code, and changes touching sensitive sources/sinks usually warrant deep scans.
6. **How is coverage measured?** Count of valid analyzed files, built modules/targets, skipped files, parser/extractor warnings, query results, and known vulnerability cases in a test suite.

No single mode wins in all cases. The optimal configuration is often a **fast no-build scan on every PR** and a **deep build-context scan** at appropriate points, if supported by the language/tool and offering verifiable benefit.

## 5. Example: Why Build Configuration Changes C/C++ Scope

Consider the following simple example:

```cpp
#include <cstdlib>
#include <string>

void processImport(const std::string& input) {
#ifdef ENABLE_LEGACY_IMPORT
    // Dangerous example, only to illustrate compilation branch selection.
    std::system(input.c_str());
#else
    // Handled via non-shell API.
    safeImport(input);
#endif
}
```

With a production target compiled with `-DENABLE_LEGACY_IMPORT`, the branch calling `std::system` is a critical inspection target. If the SAST database creation job only builds a test target **without enabling the macro**, an analyzer relying on observed compiler branches may not have the same code representation as production. A no-build source scan rule might see the `std::system` call in text, without knowing for sure which target compiles that branch.

Conversely, if production builds always disable the macro, a source-only alert about the call in the legacy branch may need evaluation as latent code risk, rather than automatically concluding the branch is exploitable at runtime. Having the macro off today does not guarantee the branch will not be enabled in a future release.

Points to check when analyzing C/C++:

- **Target:** which binaries/libraries are actually packaged and deployed? Does the build run that exact target?
- **Compiler flags:** do `-D`, `-I`, debug/release profiles, platform architecture, and feature flags match the version under inspection?
- **Headers/templates:** are files and representations used via includes/generic expansion collected?
- **Generated code:** are files generated during configure/build included in analysis scope?
- **Multi-configuration:** if the product supports Windows and Linux with different code branches, a database from Linux does not automatically prove Windows coverage.

**Lesson:** building is needed not just to "produce an executable," but so the tool sees **the exact compiled program**. Save the build command, target, and important options alongside the SAST report.

## 6. Practice A: Fast No-Build Scan with Semgrep

Suppose a repository contains a Node.js/Express API. You want early detection of concatenated SQL query patterns, hardcoded secrets, or dangerous API usage before creating a pull request.

### Preparation and Execution

In an environment with Semgrep installed, from the **repository root**:

```bash
# Run from the checked-out application source directory.
semgrep scan --config auto --json --output semgrep-results.json .
```

This is an example of common source scanning; `--config auto` may use automatically selected rules and require network access to configs/rules depending on setup. For pipelines requiring reproducibility and offline operation, use version-controlled rules/configurations available in the repository or a pinned internal source.

What to collect after the scan:

1. **Actual ruleset:** which config was used, which language-matched rules ran, and the Semgrep/engine version?
2. **File set:** scanned paths, files skipped by ignore rules, files with unsupported syntax, or parser errors.
3. **Results:** rule ID, path, line number, severity, CWE metadata if present, message, and evidence.
4. **Completion metrics:** did the command exit normally, does the JSON report exist/parse, were there scan errors?

**A Semgrep run finishing with 0 findings does not mean 0 vulnerabilities.** Rules may not cover the framework, files may be ignored, bugs may lie in business logic, or tracing may exceed the active analysis capability.

### Example Walkthrough of a Finding

```javascript
// Example WITH SQL INJECTION RISK, for lesson use only.
app.get('/search', async (req, res) => {
  const keyword = req.query.q;
  const sql = "SELECT id, name FROM products WHERE name = '" + keyword + "'";
  const rows = await db.query(sql);
  res.json(rows);
});
```

A rule may warn about `req.query.q` data being concatenated into an SQL query. The triager must verify:

- Can `req.query.q` be controlled by the client, or is it constrained by a trusted mechanism?
- Does `db.query` execute that SQL string directly?
- Is there any parameterization/sanitization step that actually alters how SQL is interpreted?
- Do the endpoint, middleware, and runtime config make this path reachable?

Remediation should prioritize **parameter binding** per the driver/ORM API, rather than trying to manually escape strings:

```javascript
app.get('/search', async (req, res) => {
  const keyword = req.query.q;
  const rows = await db.query(
    'SELECT id, name FROM products WHERE name = ?',
    [keyword]
  );
  res.json(rows);
});
```

The `?` syntax is illustrative only; drivers may use other forms. After fixing, re-run Semgrep and test the application to verify behavior. DAST with ZAP can help observe the bug on a running endpoint, but a scan yielding no alert does not invalidate a SAST finding.

### Rules for Use in Pull Requests

Do not assume a JSON scan command will fail CI when findings occur: **exit codes depend on flags, mode, and execution errors**. A pipeline intended to block changes must declare an explicit quality gate, such as using a mode that returns an error code on findings or a step evaluating the report by severity, confidence, and baseline.

Do not enable every rule and block every alert immediately if the repository has many old untriaged findings. A workable operation is prioritizing high-severity **new findings**, maintaining an assigned backlog, and never marking false positives without evidence.

## 7. Practice B: Build-Based Analysis with CodeQL

For Java/Kotlin using Gradle, suppose the team wants to trace data flows across multiple layers and sources generated during the build. You can choose to build a CodeQL database using a verified **manual build command**. Below is an illustration on a Linux/Bash runner with CodeQL CLI, JDK, Gradle wrapper, and matching dependencies installed.

```bash
# At repository root; the build will be observed by CodeQL.
codeql database create codeql-db-java \
  --language=java-kotlin \
  --source-root=. \
  --command='./gradlew --no-daemon clean classes'

# Analyze the database using a query pack already available in the environment.
codeql database analyze codeql-db-java codeql/java-queries \
  --format=sarif-latest \
  --output=codeql-results.sarif
```

**Key point:** the `--command` executes **inside CodeQL's extraction step**. Do not just run Gradle beforehand and create an empty database expecting CodeQL to automatically read back already-finished compiler activity. If tests or packaging need to run, ensure the command observed by CodeQL actually compiles the modules/sources the report must cover.

Details such as query packs, pack names, manual mode, or CLI/Action syntax must match the installed version. For instance, use `codeql/java-queries` when that pack is present; if the environment lacks the pack or the build requires custom config, complete setup before expecting a SARIF report. A successful exit code from the analyze command only proves execution completed, **not that every file was collected**.

### When CodeQL Has a No-Build Option

For **supported languages and CodeQL versions**, `none` mode can create a database from source without running compilation commands. Illustrative CLI usage concept:

```bash
# Only use when the CodeQL version + language pair genuinely supports none.
codeql database create codeql-db-nobuild \
  --language=java-kotlin \
  --source-root=. \
  --build-mode=none
```

Before adopting it, run `codeql database create --help` and check language support documentation for the **exact version in use**. If the CLI returns an unsupported-mode error, choose a valid alternative—never skip database creation or treat it as a negative report.

To decide between `none` and `manual` on a specific project, test on **the same commit and same query pack**, recording extracted files/source sets, extraction errors, duration, finding counts, and verified findings. A larger database is not automatically better: reconcile against critical sources/targets and benchmark test cases.

### Checking Database Quality Before Trusting Results

Indicators to monitor:

- **Build/extraction succeeded:** logs contain no exceptions or unexpectedly skipped modules.
- **Correct source root:** working directory, branch, and commit match the target version.
- **All modules included:** web apps, shared libraries, sensitive backend code, and required generated code are present per planned scope.
- **Correct build profile:** classpath, SDK/JDK, Gradle/Maven tasks, generated code, and environment variables are recorded.
- **Queries completed:** SARIF report is readable with no pack/query errors; findings needing verification map to files and code flows.

If the build fails due to missing secrets or private dependencies, the job must report **incomplete scan**. Never change the status to "no vulnerabilities" just because no findings were emitted.

## 8. Choosing Between No-Build, Autobuild, and Manual Build

When a tool supports multiple modes, apply these criteria:

| Mode | Suitable when | Operational risks | Verification method |
|---|---|---|---|
| `none` / source-only | Fast PR feedback needed; supported by language/tool; code is self-contained in source | Missing compile context or generated code; inaccurate expected coverage | Count analyzed files, compare critical sources, inspect rules/queries |
| `autobuild` | Standard repository layout where default build commands can be inferred | Picks wrong module/target, fails due to missing SDK, misses production profile | Check actual executed commands and extracted modules |
| `manual` | Monorepo, multi-module, custom targets/profiles, generated code, native builds | Longer setup, heavy dependencies, slower or lacks permissions | Pin build command, match targets/profiles to production artifacts and extraction logs |

**Do not equate no-build with "less accurate" in every scenario.** For rules scanning hardcoded strings in source, running a build may add no useful data; for macro-dependent C/C++, build context can be the decisive factor. Practical value must be judged by **specific risks and engine capabilities**.

### When Should Both Be Run?

For systems with dynamic and native code, or pipelines with both PR and pre-release scans, two layers can be kept:

- **Fast scan:** Semgrep source-only, run on PRs over changed code or the whole repository per policy; readable feedback for early fixes.
- **Deep scan:** CodeQL or specialized tools using database/build context when needed; run on release-candidate commits or on a schedule, with adequate time and environment.

Both can detect the same root cause. **Deduplicate by evidence** rather than by CWE alone; preserve code paths and original rules/queries so context is not lost. Total alert counts across two tools do not directly measure security posture.

## 9. Designing CI/CD for Reliable Results

Example workflow:

```mermaid
flowchart LR
    A[Developer creates PR] --> B[No-build SAST: fast rules]
    B --> C[Review findings and baseline]
    C --> D[Build + unit tests]
    D --> E[Build-aware SAST if needed]
    E --> F[Reconcile coverage and reports]
    F --> G[Deploy staging]
    G --> H[DAST: ZAP + business testing]
    H --> I{Passes quality gate?}
    I -->|No| J[Fix, triage, or adjust scope]
    J --> B
    I -->|Yes| K[Promote per process]
```

A practical pipeline should clearly separate **scan status** from **finding status**:

| Status | Interpretation | Action |
|---|---|---|
| `SCAN_SUCCEEDED_NO_FINDINGS` | Analyzer covered configured scope; no findings | Do not assume absolute safety; save coverage and continue other test layers |
| `SCAN_SUCCEEDED_WITH_FINDINGS` | Analyzer completed, has findings | Triage by risk level; apply agreed quality gate |
| `SCAN_PARTIAL` | Only part of modules/targets/files inspected | Document missing parts; fix coverage or conditionally accept per process |
| `SCAN_FAILED` | Build, database, query, rule, or environment caused failure | Fail scan/quality gate step per policy; do not count as 0 findings |
| `NOT_APPLICABLE` | Tool does not support target language/analysis | Use another tool or supplementary testing measures |

This is a **suggested operational taxonomy**, not default status codes from Semgrep or CodeQL.

An illustrative command skeleton across two independent jobs (configurable in GitHub Actions, GitLab CI, or Jenkins):

```bash
# JOB 1: PR / fast feedback
semgrep scan --config auto --json --output semgrep-results.json .

# JOB 2: on release-candidate commit, after preparing JDK/Gradle
codeql database create codeql-db-java \
  --language=java-kotlin \
  --source-root=. \
  --command='./gradlew --no-daemon clean classes'

codeql database analyze codeql-db-java codeql/java-queries \
  --format=sarif-latest \
  --output=codeql-results.sarif
```

In production pipelines, **pin versions** of tools, rules, query packs, and dependencies; use cache keys that distinguish versions; restrict write permissions and secret access on runners. Building code from untrusted pull requests can execute repository scripts, so use isolated runners, least-privilege tokens, and never expose production secrets to the scan environment.

SARIF/JSON reports can contain code snippets, internal paths, or sensitive data. Restrict viewing permissions, set retention limits, and avoid printing tokens to logs. Exceptions/false positives require evidence, an owner, and a review expiration date.

### Comparing Before and After Switching Modes

To assess whether switching from `none` to `manual` helps, do not just compare "5 findings" against "15 findings." Record the same dataset:

| Attribute to record | Reason |
|---|---|
| Commit SHA, branch, source root | Same code version required for comparison |
| Language, tool/engine version, rule/query version | Avoid discrepancies caused by rule or engine changes |
| Build command/profile/target, SDK | Explain differences caused by compile context |
| Critical files/modules analyzed | Evaluate actual coverage |
| Parser, extractor, query errors | Distinguish full scan from partial scan |
| Verified findings / false positives / needs verification | Evaluate detection quality, not just counts |
| Runtime, stability, runner cost | Decide sustainable frequency |

If build-aware mode incurs high cost without increasing coverage or accuracy on target risks, you can reduce its frequency or keep source-only for part of the repo. If no-build misses generated code or release branches, fix it using the proper build configuration rather than randomly adding more rules.

## 10. Common Troubleshooting

| Symptom | Possible causes | Resolution |
|---|---|---|
| Semgrep finishes with no results | Unsuitable rules, wrong directory, ignored files, data does not hit rule patterns | Inspect config, file list, parser messages; test rule on known-vulnerable fixture |
| CodeQL fails to create database | Missing toolchain, dependencies, wrong command, unsupported language/mode | Check logs, SDK, and build command; confirm support for your version |
| CodeQL creates database with few files | Built only one module, wrong source root, target misses code, generated code not built | Reconcile modules/targets, expand build command, check extracted files |
| Scan has many false positives | Code disabled by macros/feature flags, unmodeled sanitization, overly broad rules | Review runtime/build profile, add scoped models/tuning, triage with evidence |
| Source-only scan misses known bugs | File absent in checkout, generated code skipped, engine/query misses data flow | Check scan scope, run build-aware if suitable, write regression tests |
| CI stays green despite scanner error | Pipeline swallows exit code, ignores logs, or misuses `continue-on-error` | Separate tool errors from findings; check report, exit code, and coverage status |
| PR results differ from nightly results | Different rule/engine versions, build profile, updated dependencies, different scan scope | Tag every report with commit, rule/engine version, and build fingerprint |
| Pipeline is too slow | Full build across many targets, duplicate compile steps, deep analysis on every PR | Tier fast and deep scans; use safe caching, run deep scans on schedule/release |

If SAST results are verified yet DAST cannot reproduce them, check endpoint, role, input, configuration, and DAST reachability. Never mark a finding as false positive simply because a second tool stays silent; conversely, DAST finding a runtime config/authorization flaw does not automatically prove SAST lacked a source rule.

## 11. Practice: Choosing Modes for Two Hypothetical Repositories

**Scenario A — Node.js API:** source contains Express controllers, no generated routes, build only bundles the client. The team needs feedback within minutes on every PR for injection patterns and dangerous APIs.

- **Initial recommendation:** Semgrep source-only scan with appropriate JavaScript rules; save JSON, verify controllers were scanned.
- **Verification:** create a fixture showing data from `req.query` to an SQL sink, read the code flow manually, and check if the rule catches it. If using CodeQL deep analysis, pick a supported mode for JavaScript and compare coverage; do not add a build automatically just because the project has an `npm run build` script.
- **Limitation:** object-level authorization (BOLA/IDOR) requires a role/owner matrix and multi-account API testing; do not rely solely on SAST patterns.

**Scenario B — Multi-module Java/Kotlin service:** backend uses Gradle, annotation processors, schema-generated code, `web`, `core`, `payments` modules; pipeline has both test and release builds.

- **Initial recommendation:** Semgrep source-only on PRs for early feedback. Try CodeQL `none` if supported by version/language, then compare against CodeQL `manual` observing a build across all relevant modules.
- **Verification:** compare source/module coverage, generated code, Gradle logs, query errors, and verified findings. If `manual` provides necessary context, put it in the deep scan job and ensure the command uses the release artifact's exact profile.
- **Limitation:** a successful deep scan still needs DAST on staging and business logic/authorization testing to evaluate real behavior.

### Decision Sheet to Fill Before Configuring CI

| Item | Scenario A | Scenario B |
|---|---|---|
| Target risks | Injection, API usage | Multi-layer injection, generated code, authorization |
| Languages and tools | JavaScript + Semgrep | Java/Kotlin + Semgrep, CodeQL |
| Starting mode | No-build | Fast no-build; compare CodeQL no-build/manual |
| Evidence to collect | Scanned files, matching rules | Modules/source sets, logs, database coverage |
| Follow-up decisions | DAST and permission API tests | Build-aware if real coverage increases, DAST and business tests |
| Post-rollout metrics | Verified new findings, parser errors, runtime | Module coverage, extraction errors, verified findings, build time |

### Self-Check Questions

1. **Does a repository having `pom.xml` mean SAST must run Maven?** No. It only indicates the project uses Maven; the analyzer and analysis type determine whether a build is needed.
2. **CodeQL creates a database successfully, but only builds the API module and not the `payments` library. Can you declare the entire system scanned?** No. Inspect and expand the build/extraction scope, or state explicitly what remains unscanned.
3. **Semgrep reports a bug in a C++ macro branch disabled in production. Can you delete the alert immediately?** Not automatically. Verify the current build config, risk from other variants, and policy on inactive dangerous code.
4. **Is no-build scanning always faster and more accurate than build-based scanning?** No. Speed and accuracy depend on language, engine, codebase, rules/queries, and coverage.
5. **SAST finds no issues, while ZAP on staging finds a cross-tenant data leak route. Is changing the build mode enough to solve it?** No. Fix the authorization and add role-matrix tests; then consider appropriate SAST rules to prevent regressions.
6. **The pipeline reports 0 findings, but the CodeQL build failed. Does the result pass?** No. This is a failed scan, not a clean scan.

## 12. Pre-Finalization Configuration Checklist

- [ ] Confirm the analyzer supports the intended language, version, engine, and **build/no-build mode**.
- [ ] Identify target risks and where critical code resides: modules, targets, source sets, generated files.
- [ ] Run a trial on the same commit and save scanned files/modules list, analysis errors, and rule/query versions.
- [ ] If using build-aware, record build commands, SDK/toolchain, dependencies, targets, macros, and profiles.
- [ ] For no-build, check limits on cross-file flows, types, generated code, and ignored files.
- [ ] Treat build/extraction errors or incomplete coverage as **incomplete** status, not 0 findings.
- [ ] Separate fast PR scans and deep risk-based scans; apply quality gates grounded in triaged findings and defensible policy.
- [ ] Maintain DAST on a running application and appropriate authorization/business logic tests; reports must carry commit/artifact traceability.
- [ ] Pin and periodically review tool, rule, and query versions; re-verify the mode whenever the build system changes.

**Conclusion:** Choosing **build-required or no-build** SAST is a decision about **analysis context and coverage**. For many source-code scanning rules, Semgrep source-only delivers fast feedback; for programs heavily dependent on compilation or when deep analysis needs extra context, CodeQL/build-aware may fit better if supported by your version. The right decision is one verified by scanned files/modules, build profiles, analysis errors, and confirmed findings—and then maintained consistently in CI/CD alongside DAST and business testing.
