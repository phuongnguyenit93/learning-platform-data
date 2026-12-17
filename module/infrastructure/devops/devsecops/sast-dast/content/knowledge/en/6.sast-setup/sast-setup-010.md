# Diagnosing Compilation Errors, Missing Classpath, and Unsupported Languages

## Lesson Objectives

A **SAST (Static Application Security Testing)** pipeline may report command execution success while analyzing the wrong revision, skipping a module, missing libraries, or lacking rulesets suited to the project's language. Conversely, a failed job does not automatically mean the code is vulnerable: the cause could be a mismatched JDK version, undownloaded dependencies, an unexecuted code-generation step, an incomplete classpath, or an analyzer lacking support for a file type.

In the **DEVSECOPS_SAST_DAST** module, the goal is to distinguish SAST from **DAST (Dynamic Application Security Testing)**, select techniques to detect vulnerabilities in code and running applications, read and verify results, handle false positives, and integrate **Semgrep**, **CodeQL**, and **ZAP** into **CI/CD**. This lesson focuses on **SAST setup**: pinpointing root causes when a scan fails to actually cover the code under inspection.

After completing this lesson, you will be able to:

1. Distinguish **compilation errors**, **code database/analysis creation errors**, **missing classpath/module path**, and **unsupported languages or syntax**.
2. Determine when Semgrep can analyze code **without a build**, and when CodeQL or other analysis configs need to observe the build or receive appropriate metadata.
3. Gather sufficient evidence for reproduction: commit, tools, versions, runner, commands, logs, dependencies, and analyzed scope.
4. Handle Maven/Gradle, JDK, generated sources, annotation processors, monorepos, and unextracted modules cleanly.
5. Report **uninspected** portions transparently, rather than labeling "no vulnerabilities" when scanners fail to run properly.

## 1. "Scan Failed" Is Not a Single Error Type

SAST has multiple stages, and each stage can fail differently:

~~~mermaid
flowchart TD
    A["Select repository, commit, language, and rules"] --> B["Read files, identify languages"]
    B --> C["Parse code / build intermediate representation"]
    C --> D{"Does analysis mode need build/extraction?"}
    D -->|Yes| E["Prepare JDK/toolchain, dependencies, classpath, generated code"]
    E --> F["Observed build / create analysis database"]
    D -->|No| G["Analyze supported source directly"]
    F --> H["Run rules/queries and emit findings"]
    G --> H
    H --> I["Check coverage, skipped errors, and artifacts"]
~~~

An error at step B or C differs from an error at step E or F, and both differ from a query that runs cleanly without matching data. Never start by rewriting the entire pipeline; identify **the first failing stage**.

| Symptom | Possible cause category | What to check first |
| --- | --- | --- |
| `javac: cannot find symbol`, `package ... does not exist` | Code does not compile due to missing dependencies, source paths, generated code, modules, or API version | Does the standard build succeed on the same commit and environment? |
| `UnsupportedClassVersionError` or class file version error | Mismatched JDK/JRE or bytecode level | `java`, `javac`, chosen JDK version, and build target level |
| Parser error in a file using newer syntax | Scanner parser does not support syntax version, wrong language selected, or mixed-language file | File extension, actual file, scanner version, parser capability |
| Scanner reports "unsupported language" | Language is not in supported list for active version/mode | Supported language list, rules/query packs, and run configuration |
| CodeQL database created yet holds almost no app code | Build did not traverse target code, extraction missed modules, or unsuitable build mode | Build logs, extracted sources, and database scope |
| Semgrep finishes with 0 findings on a module | Could genuinely match no rules; or misconfigured, excluded paths, or missing parser/rules | Scanned file count, loaded rules, parsing errors, include/exclude |
| Scan hits timeout or out-of-memory | Runner lacks CPU/RAM, heavy queries, slow build, or too many modules | Separate build, extraction, and analysis timeouts; measure resources |
| Alerts appear only on generated code or dependencies | Unsuitable scan scope, overly broad rules, or missing library models | Confirm code ownership, priority, and justified exclude configs |

Error strings are **initial clues**, not final diagnoses. The same `cannot find symbol` message can stem from a missing classpath, wrong JDK, skipped code generation, or simply broken source code.

### 1.1. Four Result Statuses to Keep Separate

| Status | Accurate meaning | Action |
| --- | --- | --- |
| **SCAN_COMPLETED** | Tool completed cleanly over verified scope; may have zero or more findings | Save results, scope, rules/queries, and versions |
| **SCAN_FAILED** | Parser, build, extractor, query, or tool errored, preventing completion | Identify failing phase, fix root cause, rerun |
| **COVERAGE_INCOMPLETE** | Scanner completed partially while modules, files, languages, or rules went unapplied | List missing items, owner, compensating checks, and rerun schedule |
| **NOT_SUPPORTED / NOT_EXECUTED** | Language/mode unsupported, no rules available, or scan step skipped | Document rationale and use another technique; never turn into "0 vulnerabilities" |

**Zero findings** is only an observation from checks that ran. An extraction failure is neither a false positive nor proof that code is secure.

## 2. Semgrep and CodeQL Have Different Setup Requirements

Although both are SAST tools, Semgrep and CodeQL do not share the same code-processing pipeline.

| Criterion | Semgrep | CodeQL |
| --- | --- | --- |
| **Common operation** | Scans source code with tool-supported syntactic/semantic rules | Builds a database representing code, runs queries on that database |
| **Requires compiling the app?** | Pattern/taint source scanning usually **does not require building the app**; certain analysis features and contexts carry specific needs | **Depends on language, build mode, and tool version**. Some analyses observe builds; some languages/modes can analyze without a full build |
| **Common errors** | Parser fails on syntax, files unselected, rule language mismatch, missing metadata for advanced features | Wrong toolchain/build command, missing dependencies/classpath, incomplete module extraction, mismatched database or queries |
| **What to confirm** | File languages, loaded rules, include/exclude, scanned files, parsing errors | Database language/mode, build/extraction logs, extracted source count, query suite |
| **What does a "pass" mean?** | Rules ran on processed files; does not imply full program modeling | Queries ran on code inside database; does not confirm full repository extraction |

Avoid stating "CodeQL always needs compiling" or "Semgrep never needs dependencies." Support capabilities **vary by language, rule, feature, and version**. Before adopting an automated mode, verify documentation for your exact installed version and inspect actual job logs.

### 2.1. Three Questions to Pick the Diagnostic Path

**Question 1:** Can the tool **read/recognize the files**? If not, inspect paths, file formats, excludes, and language support.

**Question 2:** Can the tool **parse/extract the code**? If not, inspect syntax, versions, generated code, build mode, and compiler errors.

**Question 3:** Are **appropriate rules/queries actually running** on recognized code? If not, fix configuration or log unanalyzed scope; never interpret 0 findings as a complete security check.

## 3. Gathering Evidence Before Applying Fixes

Good diagnostics are reproducible. Before changing JDKs, rules, or classpaths, record:

- **Source code:** repository, commit SHA, branch/tag, required modules; use identical commits when comparing local and CI.
- **Platform:** runner image, OS, CPU architecture, working directory, permissions, memory and time limits.
- **Toolchain:** Semgrep/CodeQL CLI version, Java/JDK, Maven/Gradle or corresponding build tools; dependency manager versions.
- **Executed commands:** build command, scan command, language mode, source root, rule/query pack, output path; redact all secrets.
- **Phase logs:** dependency resolution, compilation, extraction, database creation, query analysis, and scan summary.
- **Actual scope:** processed files/modules count, skipped files, detected languages, parser warnings, and timeouts.
- **Environment:** proxy, artifact registry, package repositories, caches, critical environment variables **without secret values**.

### 3.1. Diagnostic Sheet Template

~~~yaml
# Incident record template, not a Semgrep or CodeQL config.
incident:
  id: "SAST-SETUP-014"
  service: "order-api"
  commit: "abc1234"
  environment: "CI Linux runner"
  tool: "CodeQL CLI"
  tool_version: "<fill from executed tool>"
  language: "Java"
  build_system: "Maven wrapper"
  phase_failed: "build/extraction"
  symptom: "cannot find symbol: GeneratedMapper"
  expected_modules: ["api", "service", "common"]
  observed_modules: ["common"]
  suspected_causes:
    - "Annotation processor did not run"
    - "Inter-module classpath incomplete"
  evidence_references:
    - "<authorized run ID/build log>"
    - "<scan/extraction summary>"
  current_status: "COVERAGE_INCOMPLETE"
  owner: "Backend + AppSec"
  next_action: "Reproduce build on exact commit, inspect code generation"
~~~

The names and values above are **hypothetical for learning**, not a verified report. CI logs may hold internal URLs, tokens, or sensitive paths; scrub secrets and restrict viewers before sharing.

## 4. Phase-by-Phase Diagnostic Runbook

~~~mermaid
flowchart TD
    A["SAST fails, unusually low findings, or 0 files scanned"] --> B["Confirm exact commit, cwd, target, and versions"]
    B --> C{"Files/languages recognized?"}
    C -->|No| D["Check ignores, language mapping, parser, file format"]
    C -->|Yes| E{"Does scanner need build/extraction?"}
    E -->|Yes| F["Reproduce standard build and inspect JDK/deps/classpath"]
    F --> G{"Build and extraction complete?"}
    G -->|No| H["Fix root cause: wrapper, registry, modules, generated sources"]
    G -->|Yes| I["Verify database, rules/queries, actual scope"]
    E -->|No| I
    D --> I
    H --> I
    I --> J{"Planned scope achieved?"}
    J -->|No| K["Log COVERAGE_INCOMPLETE + compensating tests + owner"]
    J -->|Yes| L["Rerun, save findings and evidence"]
~~~

### Step 1 — Confirm Exact Source and Environment

An often-overlooked mistake is **commands running in the wrong working directory**. For example, a repository holds `backend/` and `frontend/`, yet the scanner only receives `backend/service-a/`. Before tweaking rules, check source root, commit, paths, language filters, and ignore files.

The inspection commands below must only run **inside authorized environments and repositories** to read information. They do not replace reading logs and must never be run arbitrarily on external systems:

~~~sh
# POSIX shell examples; use equivalent commands on Windows.
git rev-parse HEAD
java -version
javac -version
./mvnw -version
./gradlew --version
semgrep --version
codeql version
~~~

Only run `./mvnw` if the project truly has a Maven Wrapper; use `./gradlew` if it has a Gradle Wrapper. If the project does not use Java, Java/Maven/Gradle commands **do not apply**. Running a global install whose version differs from the wrapper can cause local results to diverge from CI.

### Step 2 — Separate Application Build Errors from Scanner Errors

At the **exact commit and a CI-equivalent environment**, test whether the project's official build succeeds. For Maven projects with a wrapper:

~~~sh
# Illustrative for a Maven/Java project authorized to build;
# compile does not replace the project's full test suite.
./mvnw -B -DskipTests compile
~~~

For Gradle:

~~~sh
# Select the task the project actually uses to compile target sources.
./gradlew compileJava
~~~

If the standard build **fails**, resolve the build error first. If the standard build succeeds while CodeQL extraction fails, focus on **command differences, environment, process visibility, or extraction mode**. Never conclude by default that CodeQL "does not support Java."

**Note:** `-DskipTests` in Maven alters test execution per configured plugins/phases; it is not a compilation fix. Shortening builds must respect analysis scope: some modules, generated code, or annotation processors require other phases/tasks. Never disable codegen plugins or drop modules merely to make the scanner return a green exit code.

### Step 3 — Find the First Error, Not Just the Last

In Maven or Gradle logs, a cascade of `cannot find symbol` errors is often a **consequence** of an earlier failure, such as:

1. Failed to download dependencies due to registry/proxy or missing access rights.
2. Build profile disabled, so class/client generation did not run.
3. Active JDK incompatible with `sourceCompatibility` or `--release`.
4. Dependent module unbuilt, artifact unpublished, or tasks executed out of order.
5. Annotation processor disabled or blocked under allowed configs.
6. Case-sensitivity path differences between Windows and Linux.

Fix the root cause instead of randomly injecting JARs onto the classpath. Every change needs justification, a rebuild, and comparison of analyzed module counts.

### Step 4 — Verify the Scan/Extraction Output Directly

After fixing the build, confirm the scanner **actually captured the expected code**: modules, packages, languages, source-root, rule/query sets, and warnings. A cleanly built database containing only library code or a tiny slice of the repository is still insufficient to draw conclusions about the application.

## 5. Compilation Errors: Classifying Causes

### 5.1. Wrong JDK or Language Compatibility Level

A project using newer Java syntax while the runner provides an older JDK triggers parser/compiler failures. Another project compiles newer bytecode and runs extractors or toolchains on an older JRE, throwing `UnsupportedClassVersionError`.

| Indicator | Hypothesis to test | Proper resolution |
| --- | --- | --- |
| `invalid source release` or `release version ... not supported` | Compiler JDK does not support target | Install/select project-matching JDK, confirm actual `java` and `javac` |
| `UnsupportedClassVersionError` | Runtime loads class compiled for newer JVM | Align JDK/JRE and compiler target; never hack class files |
| Works locally, fails in CI on `switch`, `record`, or newer syntax | JDK, compiler, or scanner parser mismatch | Pin versions and compare environments; upgrade scanner if appropriate |
| Fails only on mixed Kotlin/Java module | Different Kotlin plugin toolchain, Gradle task, or dependency resolution | Inspect task actually compiling the module and language support |

Never rewrite business code to "downgrade syntax" just to dodge a scanner error unless required by the product. A durable fix is **upgrading the scanner/runner or configuring the right toolchain**.

### 5.2. Missing Dependencies or Unreachable Registry

Example:

~~~text
[ERROR] Could not resolve dependencies for project ...
[ERROR] Failed to read artifact descriptor ...
[ERROR] Could not transfer artifact ... / 401 Unauthorized
~~~

This is a **dependency resolution** failure, not evidence of a security vulnerability in code. Check:

- Does the project use an internal repository; is the runner properly authenticated?
- Do CI network/proxy/certificates allow reaching the approved registry?
- Do dependency lockfiles and artifact versions match the commit?
- Is the cache missing, corrupted, or out of sync with locked dependencies?
- If operating offline, are all required dependencies provisioned per policy?

Never pass registry tokens on command lines exposed in logs; use CI secret stores and least privilege. Never swap in "close enough" dependencies or disable TLS verification just to make a temporary build succeed.

### 5.3. Generated Code, Annotation Processing, and Build Order

In the JVM ecosystem, code can be generated from OpenAPI, protobuf, ORM mappings, annotation processors, or other build steps. If a scanner observes a command compiling only handwritten code without triggering generation, dependent classes will not exist.

Illustrative example:

~~~java
// GeneratedOrderMapper created by the build's codegen step.
public final class OrderService {
    private final GeneratedOrderMapper mapper;

    public OrderService(GeneratedOrderMapper mapper) {
        this.mapper = mapper;
    }
}
~~~

When logs report `cannot find symbol: GeneratedOrderMapper`, trace **the task/plugin responsible for generating the class** and its output directory, and ensure the scanner-observed build runs that task. For annotation processors, inspect processor path config and JDK compatibility.

Never "fix" this by adding a fake stub class just to pass compilation: doing so creates a **SAST database that misrepresents released code**.

### 5.4. Monorepos and Multi-Module Builds

A project holding `common`, `api`, and `worker` might compile `common` yet fail on `api` if module dependencies are missing or commands run from the wrong directory. Determine:

- Where is the multi-module build root and which modules sit in scope?
- Which task/phase actually compiles the code of those modules?
- Does one module consume a pre-built artifact from another module?
- Is any module built inside a container or process **outside the extractor's observation scope**?
- If CI uses matrix builds, which languages or variants need separate databases?

Notably, with extractors relying on build observation, **builds occurring inside containers or remote hosts** may fail to supply full details unless the tool is configured to observe those builds. Never assume exit code 0 means the extractor saw every compiler invocation.

## 6. Missing Classpath: Understanding Concepts and Checks

In Java, the **classpath** is the set of paths to classes or JARs needed by the compiler/runtime to resolve used types. The Java Module System (JPMS) may additionally use a **module path**. Classpath is not identical to source paths; neither automatically equals the code set CodeQL will analyze.

Related components:

| Component | Role | Missing symptom |
| --- | --- | --- |
| **Source path/source set** | Points to `.java` sources and generated sources | Classes sit in repo yet go uncompiled |
| **Compile classpath** | JARs/classes used by compiler to resolve types | `package ... does not exist`, `cannot find symbol` |
| **Runtime classpath** | Classes/JARs when running the app | `ClassNotFoundException` or `NoClassDefFoundError` at runtime |
| **Annotation processor path** | Annotation processors during build | Generated sources absent or processors inactive |
| **Module path** | Modules per `module-info.java` | `module not found`, readability/exports errors |
| **Build/extraction context** | How scanner observes compilation and analysis sources | Database lacks app code or sufficient type resolution |

**Never** dump every JAR on the machine into the classpath. Doing so masks missing-dependency causes, triggers version conflicts, and skews scan results away from the release build.

### 6.1. Missing Classpath Example and Reasoning

Suppose app code references a class from an approved library:

~~~java
package example;

import org.example.payments.PaymentRequest;

class OrderPayment {
    PaymentRequest request;
}
~~~

If the compiler is not configured to see the library providing `PaymentRequest`, it may emit:

~~~text
error: package org.example.payments does not exist
error: cannot find symbol: class PaymentRequest
~~~

Verification sequence:

1. Does `PaymentRequest` truly exist in the declared dependency/version?
2. Is that dependency in the right **scope** (compile vs test/runtime-only) for the built module?
3. Did the build tool fetch the right artifact, or are there conflicts or excluded transitive dependencies?
4. Did the source set/generator holding the class execute and enter compilation?
5. If using JPMS, are module `requires`/`exports` and module paths configured?
6. Does the scanner's build command match the official build command?

After fixing, rebuild and confirm in extractor logs that **the right source modules** were captured. Fixing classpath while still scanning the wrong module does not improve security.

### 6.2. Maven: Where to Look for Causes

In an authorized environment on a project actually using Maven Wrapper:

~~~sh
# Confirm which JDK Maven uses.
./mvnw -version

# Test compilation per project-defined root/phase.
./mvnw -B -DskipTests compile

# Example inspecting dependency tree to trace conflicts/missing artifacts;
# requires Maven Dependency Plugin available or permitted to download.
./mvnw dependency:tree
~~~

Do not overhaul `pom.xml` broadly just to force a build pass. Identify which dependencies belong in `compile` scope, which generators must run, which profiles govern releases, and which modules must appear in the SAST database.

### 6.3. Gradle: Where to Look for Causes

In a project using Gradle Wrapper:

~~~sh
# Confirm active toolchain and Gradle version.
./gradlew --version

# Example inspecting dependency graph of compile configuration on matching project.
./gradlew dependencies --configuration compileClasspath

# Example compiling main Java sources.
./gradlew compileJava
~~~

In monorepos, these tasks/configurations may belong to subprojects rather than root. Use **project-accurate task paths** and the configuration actually consumed by the source set. `compileClasspath` is merely a common Java plugin configuration name; do not assume every Gradle, Kotlin, or Android project shares identical tasks.

If a diagnostic command fails because a plugin/configuration does not exist, verify **the actual build structure** first instead of fabricating dummy configs.

## 7. When a Language Is "Unsupported"

"Unsupported" has at least four levels:

1. **Language not recognized/supported by the tool** in the active version or mode.
2. **Language supported, yet newer syntax cannot be parsed**, or code uses extensions/DSLs.
3. **Parser supports it, yet rules/query packs lack support for specific vulnerability classes**, leaving files scanned without relevant checks.
4. **Language supported, yet specific frameworks/libraries lack data-flow models**, reducing detection ability.

These are distinct cases. For example, Semgrep may recognize files of a supported language, yet a rule declaring only `languages: [python]` will not run on Java files. Likewise, CodeQL having a database for a language does not imply every framework or bug class has matching queries.

### 7.1. Checking Actual Support Scope

Before concluding "unsupported":

- Record exact **scanner version and engine/edition**; features can depend on edition and mode.
- Check the **supported languages list** in docs for that exact version, not outdated blogs.
- Inspect **file formats, extensions, and actual content**; wrong extensions can pick the wrong parser.
- Check whether enabled **rules/query packs** match target languages and vulnerability classes.
- Read **warnings about parse errors/unsupported syntax** instead of only finding counts.
- Identify embedded code: templates, embedded SQL/JS, DSLs, or code generation needing separate inspection techniques.

There is no "permanently supported" language list: Semgrep, CodeQL, and query pack capabilities evolve. Every tooling choice must tie to **current versions and usage context**.

### 7.2. Alternatives When Chosen Tools Cannot Scan Yet

| Scenario | Appropriate action | What NOT to do |
| --- | --- | --- |
| Language unsupported by tool | Choose another SAST with real support, expert code review, controlled security tests | Mark "scanned safely" because another language's job stayed green |
| New syntax causes parser errors | Evaluate upgrading compatible scanner/rules; isolate error and log impact | Rewrite business code unnecessarily just for an old parser |
| No rules exist for target bug class | Author rules/queries with positive/negative tests if supported; add review/DAST | Infer zero bugs merely because no rules exist |
| Specific framework lacks data-flow models | Add/test models, review sources/sinks/sanitizers | Mass-suppress without checking |
| Unanalyzable generated code module | Inspect generator/inputs, executed outputs, integration tests, and threat model | Exclude code without logging a coverage gap |
| Code sits in closed binaries/libraries | Assess via permitted techniques, SCA for known dependencies, runtime tests | Claim source SAST covered code lacking source |

**DAST is not an equivalent substitute for SAST.** ZAP observes running behavior and tests authorized endpoints, yet cannot replace static analysis on unexecuted branches nor catch all business-logic bugs. Using **DAST, manual testing, and reviews** to compensate for gaps must record scope and limits clearly.

## 8. Two Controlled Operational Examples

### 8.1. Semgrep: Checking Parsers, Rules, and Coverage

Suppose a team maintains a reviewed internal rules folder `rules/` matching the project's languages. In an authorized repository, a command like this illustrates report creation:

~~~sh
# CLI example: flags/syntax must be verified against your active Semgrep version.
semgrep scan --config ./rules --json --output semgrep-report.json .
~~~

When findings equal 0, do not jump to claiming code is safe. Check:

1. Does `./rules` exist and hold valid rules with `languages` matching the code?
2. Where does the trailing dot point? Did CI change working directories?
3. Were target files skipped by ignores, include/exclude, size limits, or scan policies?
4. Were there parser warnings or rule errors? Does the job treat errors seriously?
5. Does code use new syntax/frameworks or wrappers unknown to the rules?
6. Should a **positive control** with a known test sample verify rules truly fire on the same version?

Distinguish scenarios:

~~~text
Case A: 100 eligible files scanned, rules loaded, 0 findings
        -> Negative result strictly within those rules and file counts.

Case B: 0 eligible files scanned, rules loaded, 0 findings
        -> No code-scan evidence; check paths/ignores/languages.

Case C: Files scanned but parse errors in a critical module
        -> COVERAGE_INCOMPLETE; log exact module and syntax errors.
~~~

Semgrep normally does not need an app build to match syntactic patterns. Hence if Maven compilation fails, **a Semgrep pattern scan does not necessarily have to halt**; yet Semgrep's output can only be described in terms of processed files/rules, never substituting for CodeQL or build-context data-flow checks.

### 8.2. CodeQL: Separating Build, Extraction, and Queries

Illustrative example for a **Java/Maven** repository with a wrapper, build permissions, and resolved dependencies. Syntax and requirements vary by CLI version, build mode, and language; always check `codeql database create --help` on your exact version.

~~~sh
# Illustrative choice for manual build requiring compiler observation.
codeql database create ./codeql-db \
  --language=java \
  --source-root=. \
  --command="./mvnw -B -DskipTests compile"
~~~

This is **not a universal recipe for all projects**. On Windows, use matching wrappers like `mvnw.cmd` and valid shell quoting; for Gradle, Android, Kotlin, or monorepos, build commands and language modes must match real project setups.

When the command fails, separate errors into:

- **Cannot invoke build command:** bad wrapper executable permissions, missing files, wrong working directory, or shell mismatch.
- **Dependency/build failure:** run standard build and find the first error; inspect JDK, registries, profiles, generated code.
- **Build succeeds yet extraction incomplete:** verify the build actually compiled target modules, processes ran under extractor observation, and source roots align.
- **Complete database yet query fails:** check query pack, pack version, analysis flags, resources, and compatibility.

**Never** treat creating `codeql-db` cleanly as proof all code was scanned. Inspect database summaries, extraction scope, extraction logs, and query outputs for target modules.

### 8.3. Considerations for "No-Build" and Autobuild

Some languages or CodeQL modes support **autobuild** or **no-build** analysis. This helps when full compilation environments are unavailable, yet **does not guarantee identical results to manual build**.

When picking a mode:

1. Confirm the language and CodeQL version **officially support that mode**.
2. Record the actual mode used in CI artifacts.
3. Compare extracted files/modules and warnings against planned scope.
4. If using autobuild, confirm the tasks it chose cover critical code.
5. If using no-build, identify limits on types/classpath/framework modeling for your project and required confidence.

Never switch to "no-build" merely to turn the pipeline green. Decisions must rest on **actual coverage and risk**, backed by compensating checks for gaps.

## 9. Embedding Setup Quality Checks into CI/CD

A well-designed pipeline separates **scan environment health** from **vulnerability detection results**. If compilers/extractors fail, reports must indicate scan failure or incomplete scope—never "no vulnerabilities."

~~~mermaid
flowchart LR
    A["Commit/PR"] --> B["Verify source, languages, toolchain"]
    B --> C["Run SAST per approved mode"]
    C --> D["Collect build/extraction/parser logs"]
    D --> E{"Targets and rules/queries processed fully?"}
    E -->|No| F["COVERAGE_INCOMPLETE or SCAN_FAILED"]
    F --> G["Open issue, assign owner, fix setup/compensate"]
    E -->|Yes| H["Triage findings; deduplicate and verify"]
    H --> I["Save report + coverage + build metadata"]
    G --> I
    I --> J["Release gate by policy and evidence"]
~~~

### 9.1. Minimum Metadata per Run

| Field | Illustrative meaning |
| --- | --- |
| `source_commit` | Exact identifier of scanned source |
| `tool_version` and `rule_or_query_version` | Results depend on parser, engine, and rule versions |
| `declared_languages` / `detected_languages` | Compares expectations against detected code |
| `planned_modules` / `analyzed_modules` | Highlights modules losing coverage |
| `build_mode` and `build_command` | Explains conditions creating code database/representation |
| `jdk_and_build_tool_versions` | Reproduces JVM environment issues |
| `parse_errors` / `extraction_errors` | Separates setup bugs from findings |
| `scan_status` and `coverage_status` | Two independent status dimensions |
| `artifact_references` | Access-controlled logs/reports, free of secrets |
| `gap_owner` and `next_action` | Assignee and compensating test plan |

### 9.2. Quality Gate Pseudocode

~~~text
expected = read_approved_scan_scope()
run = execute_scanner_with_logged_environment(expected)

if run.tool_crashed or run.build_or_extraction_failed:
    mark("SCAN_FAILED")
    request_fix_and_rerun()
else:
    actual = read_observed_files_modules_languages_and_rules()
    gaps = compare(expected, actual)

    if gaps.not_empty:
        mark("COVERAGE_INCOMPLETE")
        create_tickets_with_owner(gaps)
    else:
        mark("SCAN_COMPLETED")

publish_findings_and_scope_evidence()
apply_release_policy_without_treating_unscanned_code_as_safe()
~~~

This is **pseudocode**, not a directly executable CI script. In real rollouts, distinguish **scan failed** from **coverage incomplete** by severity, avoid false failures on files outside approved scope, and ensure a dropped critical module never gets buried in long logs.

### 9.3. Gating and Exceptions

For example, a PR updating `README` may not need to rerun deep data-flow analysis across every language; yet if a service handling customer data fails CodeQL extraction in a release scan, a green pipeline is **insufficient grounds**. Release policies may demand fixing extraction, adding compensating tests, or obtaining authorized sign-off on untested risk.

When choosing to skip a generated-code folder or unsupported language, record:

- Rationale and owner of the exclusion.
- Executable code paths reachable through excluded parts.
- Compensating verification techniques: code review, alternate SAST, DAST with ZAP on staging, integration tests, or manual authorization testing.
- Review deadline and triggers to expand scope when tools update.

**Accepting a coverage gap** is not the same as marking an alert as a false positive; each needs its own record.

## 10. Separating Analysis Failures from False Positives

### 10.1. A False Positive Requires Evidence

Suppose SAST warns about string concatenation into SQL. A developer claims the path cannot receive user input. Check data sources, call paths, trust boundaries, sanitizers, and runtime constraints. If every real path blocks untrusted data from reaching the sink under verifiable assumptions, record FP with evidence.

Conversely, if the CodeQL database lacks the module providing the safe wrapper or the parser skipped the sanitizer file, **never dismiss related alerts as FP based on missing information**. Fix/document the analysis limit before drawing conclusions.

### 10.2. Setup Errors Can Cause Both FPs and FNs

| Setup error | Detection risk |
| --- | --- |
| Missing sanitizer/wrapper models | Can create FPs because scanner fails to see proper data handling |
| Missing module containing source or sink | Can create FNs because scanner misses the dangerous data flow |
| Wrong language/rule selected | Fails to scan target bugs or applies irrelevant rules |
| Generated code ungenerated | Can fail builds or omit executed code |
| Analyzed wrong commit | Findings mismatch deployed revision |
| Scanned only changed files | Misses paths crossing unchanged modules without cross-module analysis |

Never solve FPs by turning off entire rules. Instead, verify root causes and—if needed—apply **narrow, justified suppressions with approvers and review dates**. Simultaneously log coverage gaps and regression tests to avoid increasing FNs.

## 11. Practice Exercises

### Scenario A — CodeQL Fails Due to Classpath

A Java CodeQL pipeline reports `cannot find symbol: PaymentClient`. Locally `./mvnw compile` works, while CI logs `Could not transfer artifact` from an internal repository.

**Task:** identify the root error and first 3 investigation steps.

**Hint:** `cannot find symbol` is likely a symptom; the root failure sits in **dependency resolution**. Match commit/JDK/build command, inspect registry auth and network reachability from the runner (without printing tokens), verify official dependencies/versions, and fix the environment before rerunning. Never inject uncontrolled JARs or write "CodeQL doesn't support the library."

### Scenario B — Semgrep Returns 0 Findings

A repository has 600 Java files, yet Semgrep logs show only 12 Python files scanned; the ruleset contains only Python rules. The job exits 0.

**Task:** can you conclude the Java backend has no vulnerabilities?

**Hint:** no. Fix planned scope, configure Java rules/languages, check includes/excludes, and confirm the scanner actually parses Java files. Flag Java as lacking appropriate checks rather than using 0 findings as a security conclusion.

### Scenario C — Code-Generating Module

A Gradle project contains `:api` and `:shared`. In CI, `:shared:compileJava` passes while `:api:compileJava` fails because OpenAPI-generated client classes were not generated.

**Task:** how do you fix this while preserving SAST reliability?

**Hint:** identify the codegen task generating clients, configure proper task dependency ordering in the official build, and ensure build/extractors observe `:api` after generation runs. Never add fake stubs just to pass SAST. Check databases/logs to confirm `:api` code was extracted.

### Scenario D — Unsupported Language

A monorepo holds a service in language X using DSL syntax that current SAST cannot parse; other Java services scan cleanly.

**Task:** how do you report and organize compensating checks?

**Hint:** mark service X as `NOT_SUPPORTED` or `COVERAGE_INCOMPLETE` depending on current capability, noting tool version, reason, and owner. Find a suitable tool, run code reviews, unit/integration/security tests, DAST on authorized endpoints, and document limits. Never claim the monorepo is fully SAST-tested.

### Scenario E — Fixing via "No-Build"

A CodeQL run in manual build mode fails because the runner lacks a JDK. A team member switches to no-build mode without verifying language support or extraction scope; the job turns green.

**Task:** evaluate the fix and conditions for acceptance.

**Hint:** no-build is valid only if supported by your CodeQL version for that language/mode and it achieves required scope. Compare source/module coverage, warnings, and affected analysis models. Without sufficient evidence, keep `COVERAGE_INCOMPLETE` or fix the runner/JDK and rerun; never treat green status as complete success.

### Scenario F — SAST and DAST Results Differ

Semgrep finds a seemingly dangerous SQL string concatenation, yet ZAP fails to reproduce it on staging; meanwhile CodeQL logs a warning that the controller module was not extracted.

**Task:** should you suppress the finding because ZAP could not exploit it?

**Hint:** not automatically. Verify identical build/commit, `route → sink` path, user role, test inputs, dependencies, and code conditions. Fix CodeQL coverage before comparing; only evaluate FP if evidence proves the path unreachable. DAST failing to reproduce can result from test data, authentication, or untested endpoints.

## 12. Quick Diagnostic Checklist

### Before Changing Configuration

- [ ] Confirmed exact repository, commit, directories, targets, and CI environment.
- [ ] Separated parser, build, dependency resolution, extraction, query, and timeout errors.
- [ ] Recorded Semgrep/CodeQL, JDK, Maven/Gradle, or related toolchain versions.
- [ ] Read the **first meaningful error**, not just the tail of the log.
- [ ] Confirmed registry permissions, proxy configs, dependency locks, and secret safety.
- [ ] Checked codegen tasks, annotation processors, and module builds.

### After Fixing

- [ ] Official build on exact commit succeeds or has documented limitations.
- [ ] Languages, parsers, and rules/queries match code and bug classes.
- [ ] Database/extractor/scan summaries show critical modules actually processed.
- [ ] Checked ignore files, source roots, generated sources, and excluded paths.
- [ ] Unscanned files, parser errors, timeouts, or language gaps have owners and compensating plans.
- [ ] No secrets leaked in logs, artifacts, or diagnostic commands.
- [ ] Reports distinguish 0 findings, scan failed, not supported, and coverage incomplete.
- [ ] Regression tests/positive controls exist for rules or build steps that previously failed.
- [ ] When needed, use DAST with ZAP and manual testing within authorized scope for supplementary evidence.

## Key Takeaways

**SAST diagnosis is verifying the chain: source code → parser/build → classpath/extraction → rules/queries → actual scope → results.** When Java fails to compile, do not rush to blame the scanner; when Semgrep needs no build, do not confuse that with every rule covering the code; when CodeQL builds a database cleanly, do not assume every module was extracted. An unsupported language or missing classpath must be recorded as a **setup failure or testing gap**, never "the application has no vulnerabilities." Keep commits aligned, maintain controlled logs, fix root causes, and combine SAST/DAST within each technique's bounds so DevSecOps results remain genuinely trustworthy.
