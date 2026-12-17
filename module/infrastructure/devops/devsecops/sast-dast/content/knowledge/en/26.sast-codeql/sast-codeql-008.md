# Diagnosing Missing Code, Build Failures, and Incomplete Extraction

## 1. Problem: Green CodeQL Pipeline Yet Critical Modules Go Unchecked

An ordering system has four components: a **Java/Spring Boot** API, a **Kotlin** worker, a **TypeScript** frontend, and a **C++** file-processing library. The CodeQL pipeline generated SARIF successfully, reported zero High alerts, and exited with code 0. However:

- CodeQL Java ran with `build-mode: none`, whereas `ImportAuthorization.kt` resides in the Kotlin worker.
- Autobuild selected only one Gradle project, leaving the invoice-processing module uncompiled.
- C++ compiled successfully **inside a separate container**, outside CodeQL's observation boundary.
- The TypeScript directory sits in a sub-package outside the configured source root.
- The dashboard displays only **0 findings**, hiding which files, modules, or languages were skipped.

If the team relies on that zero count to approve a release, they have missed a more fundamental question: **did the scanner actually see the code it was supposed to check?**

**Core message:** With CodeQL, you must separate **ability to create a database**, **completeness of extraction**, **query execution**, and **report export**. A technically successful pipeline does not prove all in-scope code was analyzed.

This lesson belongs to the **SAST with CodeQL** chapter in the **DEVSECOPS_SAST_DAST** module. Per module objectives, learners distinguish **SAST** from **DAST**, use **Semgrep, CodeQL, and OWASP ZAP**, read and verify findings, handle false positives, and integrate checks into CI/CD. This lesson's direct focus is **diagnosing missing code, build errors, and incomplete extraction** — restoring meaningful scan evidence rather than “fixing” failures by silencing errors.

### Learning Objectives

By the end of this lesson, learners will be able to:

1. Identify failure classes: source discovery, build/tracing, dependencies, extraction, database, queries, and SARIF upload.
2. Read CodeQL logs and file coverage/diagnostics, reconciling them against actual module/language inventories.
3. Diagnose the **`No source code was seen during the build`** message by root cause instead of blindly retrying.
4. Explain situations where Java is scanned while Kotlin is skipped under `none` mode.
5. Determine the impact of Gradle/Maven caches, build targets, unrecognized compilers, and container/remote execution.
6. Analyze cases where a database holds data yet lacks critical files, dependencies, or generated sources.
7. Build minimal reproduction workflows using CodeQL CLI and least-privilege GitHub Actions.
8. Use positive/negative controls and critical-file coverage checks to verify fixes.
9. Distinguish **NOT_COVERED**, **EXTRACTION_FAILED**, **QUERY_FAILED**, and **REPORT_UPLOAD_FAILED** from verified security findings.
10. Embed gates, evidence, and remediation steps into CI/CD without exposing source code or secrets.

**Scope:** Scenarios, repository names, IDs, logs, and test data in this lesson are **hypothetical**. Sample commands have not been run on the learner's project; verify `codeql version` and `--help` for your pinned release. CodeQL CLI usage is subject to repository type/entitlement terms; verify licensing before scanning commercial code. Never use production credentials or run untrusted build scripts on privileged runners.

## 2. Root-Cause Model: At Which Layer Was Code Lost?

```mermaid
flowchart LR
    A["Commit, checkout, submodules"] --> B["Source root + language discovery"]
    B --> C["Dependencies, generators, build variants"]
    C --> D["Build / CodeQL extraction"]
    D --> E[("Database + source archive")]
    E --> F["Queries + data-flow models"]
    F --> G["SARIF + upload + dashboard"]
    G --> H["Triage, verify, CI quality gate"]
```

A file can “disappear” at several points:

- **Before extraction:** missed checkout, wrong source root, missing generated code, omitted from language matrix.
- **During build:** module not compiled, cache bypassed compiler, broken build script, compiler ran outside tracer.
- **During extraction:** extractor did not recognize compiler invocation, syntax errors in source, or files emitted warnings/errors.
- **Inside database:** partial facts exist, yet files/ASTs or dependency structures needed by queries are missing.
- **During querying:** query pack/ruleset lacks expected checks, models do not fit, query timed out.
- **During reporting:** malformed SARIF, upload rejected, dashboard showing a different run.

**Never use the absence of alerts on the dashboard to guess which layer failed.** Investigation must start from **run identity and scope**.

### 2.1. “Missing Code” Does Not Always Mean “No Source”

| Situation | Investigation Label | Example |
|---|---|---|
| Source for expected language absent | `SOURCE_NOT_FOUND` | `worker/` folder was not checked out. |
| Source exists yet build skips it | `BUILD_TARGET_MISSING` | Gradle ran only `:api:classes`. |
| Build runs yet extractor misses it | `TRACING_NOT_OBSERVED` | Compiler runs inside a separate Docker container. |
| Partial database | `PARTIAL_EXTRACTION` | Java analyzed, Kotlin skipped. |
| Files extracted, models missing | `ANALYSIS_MODEL_GAP` | Custom sanitizer/source model undeclared. |
| Queries fail to run | `QUERY_FAILED` | Query pack fails to resolve. |
| Upload failed | `REPORT_UPLOAD_FAILED` | Valid SARIF yet API returned 403. |

These labels are **illustrative conventions for internal runbooks**, not official CodeQL statuses.

## 3. Gathering Evidence Before Editing the Build

Do not start with “just add clean and rerun.” First identify **which run was actually evaluated**.

| Attribute | Illustrative Example | Meaning |
|---|---|---|
| Repository/revision | `orders-demo` / commit `abc123...` | Is CodeQL scanning the code intended for release? |
| Workflow run | `codeql-run-008` | Links logs/SARIF/artifacts. |
| Language | `java-kotlin`, `javascript-typescript` | Are target languages in the matrix? |
| Tool versions | CLI, CodeQL Action SHA, query pack | Avoid relying on docs/features for the wrong version. |
| Build mode | `none` / `autobuild` / `manual` | Condition under which CodeQL observes code. |
| Source root | Checkout root or subfolder | Were any modules excluded? |
| Build command | `./gradlew ...`, `mvn ...` | Does it actually invoke the compiler? |
| Runner/container | OS, image digest, JDK/SDK | Toolchain and tracing boundary. |
| Input modules | API, worker, web, native | What constitutes “expected code”? |
| Extraction diagnostics | Warnings/errors and file counts | Signals of missing coverage. |
| Query/SARIF | Query suite, analyze exit, upload status | Analysis failure or display failure? |

### 3.1. Minimal Incident Record

```yaml
# Hypothetical triage data, not a CodeQL configuration.
incident:
  id: CODEQL-EXTRACTION-008
  repository: example/orders-monorepo
  revision: "<full-commit-id>"
  expected:
    languages: [java-kotlin, javascript-typescript, c-cpp]
    critical_modules: [orders-service, import-worker, web, native-filter]
  actual:
    status: "PARTIAL_EXTRACTION"
    symptom: "Kotlin worker absent; C++ compiler not observed"
    warnings: ["Kotlin skipped in none mode"]
  investigation:
    source_root: "<verified-source-root>"
    build_mode: "<per-language-mode>"
    build_command: "<redacted-command>"
    run_id: "<CI-run-id>"
  owner: team-devsecops
  next_action: "reproduce in isolated runner"
```

Never place cookies, access tokens, private registry passwords, or unauthorized raw source inside incident records.

## 4. Diagnose in Sequence, Not by Log Noise

When multiple failures occur, follow a verification sequence:

1. **Exact code version:** does the commit/branch/PR build match?
2. **Exact language:** is the extractor supported and selected?
3. **Exact scope:** source root, modules, path filters, generated sources?
4. **Exact build mode:** does the language require building for extraction?
5. **Compiler actually ran:** was compilation cached/skipped or run elsewhere?
6. **CodeQL observed compiler:** did the build stay within the tracing boundary?
7. **Database sufficiently populated:** do diagnostics and file coverage match inventory?
8. **Queries ran:** right pack/suite, zero query errors?
9. **SARIF exported/uploaded:** does the report match the right run/category?
10. **Known controls:** are expected vulnerable cases caught and safe cases quiet?

If steps 1–7 are not satisfied, tweaking query severity or rulesets usually **misses the root cause**.

### 4.1. A Useful Branching Question

> “Does the missing file **exist inside the workspace** of the CodeQL job?”

If **no**, go back to checkout/source generation/source root. If **yes**, next ask whether the file was **compiled/extracted**; do not immediately blame the queries.

## 5. Map of CodeQL Observability Channels

Sources usable to evaluate completeness:

| Source | What It Can Show | Limitations |
|---|---|---|
| Checkout/CI logs | Commits, folders, submodules, build scripts. | Does not prove the extractor saw sources. |
| Compiler/build logs | Executed modules/tasks/targets, errors. | `BUILD SUCCESS` may occur outside CodeQL's tracer. |
| CodeQL create/init/analyze logs | Languages, modes, errors, warnings, process timing. | May lack detail at low verbosity. |
| GitHub code scanning tool-status/logs | Coverage by language, files, extraction warnings/errors when supported. | Depends on GitHub setup/version; does not replace comparing against a source manifest. |
| CodeQL database/source archive | Snapshot of source linked to database. | **Files in the archive do not always mean complete AST/tracing**; combine with diagnostics. |
| SARIF | Query results and some diagnostics. | 0 results proves neither 0 bugs nor full coverage. |
| Custom source manifest | Critical files/modules required for analysis. | Team-maintained; must avoid stale manifests. |
| Known-positive test corpus | Whether known patterns/flows are actually detected. | Tests only designed vulnerability classes/patterns. |

According to GitHub docs, **extraction diagnostics** typically report succeeded files and files with errors/warnings. **These counts cover only files observed by the scanner**; they do not automatically reveal files dropped **before extraction**.

## 6. Distinguishing Severe Errors from Local Warnings

Not every extractor warning renders a database useless. GitHub notes that **a few minor, localized extractor errors** may not meaningfully impact overall results. However, if errors hit a large fraction of files or **a sensitive file specifically** like `AuthorizationService.java`, impact can be severe.

### 6.1. Impact Assessment Matrix

| Symptom | Suggested Impact Level | Required Investigation |
|---|---|---|
| Empty database, create failed | **Block**. | No source to analyze. |
| Kotlin skipped when critical module is Kotlin | **Block/major coverage gap**. | Switch build mode and verify. |
| 2 trivial test files warn out of 1,000 files | Triage per policy. | Inspect error content and targets. |
| `AuthFilter` hits extraction error | **Block or high-priority review**. | Fix error, prove critical path has facts. |
| Generated API middleware completely missing | **Risk-based review**. | Confirm whether code runs in release and check alternate coverage. |
| Query pack errors, database intact | **Query gate fail**. | Fix pack/CLI dependency. |
| SARIF upload fails yet local results valid | **Reporting gate fail**. | Restore publishing; do not report 0 alerts. |

Never set a universal “under 5% errors is PASS” rule for all projects: missing **1 auth file** can matter more than 100 DTO files.

## 7. Pre-Checking CLI and Execution Environment

On a runner with CodeQL installed and proper usage rights:

```bash
# Read-only tool information commands; do not create a database.
codeql version
codeql resolve languages
codeql resolve packs
codeql database create --help
codeql database analyze --help
codeql database bundle --help
```

**Do not infer availability from a blog post about a newer version.** Valid commands and build modes vary across GitHub Actions default setup, CodeQL CLI, and pinned CodeQL Enterprise Server.

### 7.1. Environment Conditions to Record

- OS and container image digest, CPU architecture, libc.
- JDK, Kotlin compiler/Gradle wrapper, Maven, CMake, MSVC, .NET SDK, Go.
- Private registries/proxies/CA trust and least-privilege read permissions.
- Available disk/RAM/CPU and timeouts.
- Repo root, working directory, and mount paths.
- Write permissions for database directory and report output path.
- Whether compiler/daemons run inside the same environment as the CodeQL tracer.

### 7.2. Production Privileges Are Unnecessary for SAST

CodeQL SAST requires only source, build dependencies, and appropriate query packs. Never place staging Admin tokens or production SSH keys inside extraction jobs. If build scripts from PRs can execute arbitrary code, treat that as **untrusted code execution** and run on isolated runners.

## 8. Failure: Source Code Missing Right at Checkout

Some causes lie outside CodeQL:

- Workflow checked out the wrong commit/revision.
- Sparse checkout fetched only `api`, skipping `worker`.
- Git submodules were not fetched.
- Git LFS pointers exist yet file contents were not downloaded per policy.
- Build generates source yet the generator step did not run.
- Source artifact produced in another job was not downloaded/verified.
- Monorepo path mapping is wrong.
- Files are generated outside the working tree beyond source-root coverage.

### 8.1. Diagnosing with Two Manifests

Create an **expected source manifest** from the service inventory, listing critical paths and language groups. Compare it against files actually present in the **job's workspace**, never relying on a developer's laptop.

```text
Expected:
  orders-service/src/main/java/.../OrderController.java
  orders-service/src/main/java/.../OrderService.java
  import-worker/src/main/kotlin/.../ImportPolicy.kt
  web/src/security/session.ts

Observed in CI checkout:
  OrderController.java   PRESENT
  OrderService.java      PRESENT
  ImportPolicy.kt        MISSING
  session.ts             PRESENT

=> Focus on checkout/submodules/generation/paths first.
```

**There is no need to print source contents into CI logs**; log only approved paths, presence status, and hashes where appropriate.

## 9. Source Root, Path Filters, and the Code Set CodeQL Sees

A database created at the checkout root differs from one extracted inside a subfolder. Suppose:

```text
orders-monorepo/
  api/
    pom.xml
    src/main/java/...
  worker/
    build.gradle.kts
    src/main/kotlin/...
  web/
    src/...
  native/
    CMakeLists.txt
    src/...
```

If CodeQL creates a Java database from `api/`, the Kotlin worker outside that source root may be excluded from scope. If `paths`/`paths-ignore` configurations exclude `worker/**`, even when the worker module compiles, check whether it counts in reporting.

### 9.1. CLI Arguments

```bash
# Example: execute at checkout root, new DB path with existing parent.
mkdir -p ../codeql-dbs

codeql database create ../codeql-dbs/java-sample \
  --language=java-kotlin \
  --source-root=. \
  --build-mode=none
```

Using `none` only supports analyzing Java under version conditions; **Kotlin will not be analyzed**. In this lesson, it is a **scope-diagnosis example**, not a recommended configuration for repositories containing Kotlin.

### 9.2. Do Not Confuse the Source Archive with Fully Analyzed Code

Debug artifacts may contain `src.zip` — a source snapshot helpful for checking file paths. That is very useful for finding **absent file groups**. Still, cross-check against **extraction diagnostics** and build traces: source can exist in the archive while analysis facts for a file are missing due to extractor errors.

## 10. Misidentified Languages or Missing Languages in Matrix

Language names understood by CodeQL do not always match arbitrary folder names or extensions. Common examples:

| Code | Common Language Identifier | What to Check |
|---|---|---|
| Java/Kotlin | `java-kotlin` | Java no-build may skip Kotlin. |
| JS/TS | `javascript-typescript` | Both JS and TS, source roots/packages. |
| C/C++ | `c-cpp` | Compilation units, macros, headers. |
| C# | `csharp` | Solution/project/SDK/targets. |
| Go | `go` | Modules/workspaces/tags/tests per extractor. |
| Python | `python` | Python packages, source discovery. |
| Ruby | `ruby` | Source discovery and gems/paths. |
| Swift | `swift` | Xcode/SwiftPM and suitable runners. |
| Rust | `rust` | Versions/features/targets/runner support. |
| GitHub Actions | `actions` | This is a **workflow language**; does not extract Java. |

Aliases may work depending on CLI; confirm with `codeql resolve languages`. If a language lacks an extractor in the bundle, do not say “0 bugs”; record **LANGUAGE_NOT_CONFIGURED/UNSUPPORTED**.

### 10.1. Distinguishing Combined Languages from Sublanguage Coverage

`java-kotlin` is a combined language identifier, yet **Java and Kotlin do not automatically share equal coverage**. Likewise, code scanning can report coverage metrics separately for JS/TS or C/C++ sublanguages in supported versions/integrations. Never substitute YAML language names for extraction evidence.

## 11. Crucial Point: `none`, `autobuild`, and `manual` Have Different Limits

| Mode | Meaning | Common Failures |
|---|---|---|
| `none` | Extracts without building where supported by language/CLI version. | Misses generated code, dependencies, Kotlin. |
| `autobuild` | Tool guesses how to build via heuristics. | Picks only one module/build script in a monorepo. |
| `manual` | Engineers specify compile steps for CodeQL to observe. | Command only echoes, runs tests instead of compile, builds outside tracing. |

**Important version note:** GitHub Actions default setup supports no-build for compiled languages such as C/C++, C#, Java, and Rust under current configurations; CodeQL CLI `database create` documentation lists options per CLI release and context. **Do not carry a “supported modes” table from one interface to every CLI version**; check docs and `--help` for the running version.

### 11.1. Never Fix `autobuild` Errors by Blindly Switching to `none`

If autobuild fails to analyze a C++ project with custom flags, `none` may generate a DB quickly yet preprocess code differently from production. If Java/Kotlin has a Kotlin worker, switching to `none` **definitely drops Kotlin**. Decisions to switch modes must rely on **file-level coverage and known controls**.

## 12. The `No source code was seen during the build` Error

According to official guidance, this message indicates CodeQL **observed no analyzable code** under the chosen build/extraction. Causes usually fall into six groups:

1. The repository contains no supported language.
2. A language was detected yet holds no analyzable code (headers or configs only).
3. Compilation failed or ran the wrong command.
4. Caching prevented the compiler from being invoked while CodeQL observed.
5. The build did not happen **between `init` and `analyze`** in GitHub Actions.
6. The compiler/build ran without CodeQL recognizing or observing it, e.g., in another container or remote daemon.

This message is not a **CodeQL security finding**; it is a **setup/extraction error**.

### 12.1. Do Not Use Fake Fixes

```bash
# Do not use this to legitimize an empty DB:
codeql database create ../codeql-dbs/broken \
  --language=java-kotlin \
  --command="echo build-done" \
  --skip-empty
```

An `echo` command does not compile. CLI docs state `--skip-empty` emits a warning instead of an error on an empty DB and **leaves the DB unfinalized**. It proves nothing about CodeQL analyzing code.

### 12.2. Honest CI Result

```text
SCAN_STATUS: EXTRACTION_FAILED
LANGUAGE: java-kotlin
REASON: no source code observed during build
FINDINGS: NOT_EVALUATED
RELEASE_GATE: BLOCK_OR_REVIEW
```

Do not display “0 High” as if the scanner analyzed properly.

## 13. Quick Diagnostic Flowchart When Source Is Not Seen

```mermaid
flowchart TD
    A["CodeQL no source / too few files"] --> B{"Exact revision + source-root?"}
    B -- "No" --> X["Fix checkout, filters, generated source"]
    B -- "Yes" --> C{"Right extractor/language?"}
    C -- "No" --> Y["Pin bundle, language matrix"]
    C -- "Yes" --> D{"Mode requires build?"}
    D -- "No" --> E["Inspect source discovery + parser/dep logs"]
    D -- "Yes" --> F{"Compiler actually ran?"}
    F -- "No" --> G["Fix build, cache, module tasks"]
    F -- "Yes" --> H{"Compiler inside tracing boundary?"}
    H -- "No" --> I["Same container or suitable indirect tracing"]
    H -- "Yes" --> J["Review extractor diagnostics"]
    E --> J
    G --> K["Create new DB"]
    I --> K
    X --> K
    Y --> K
    K --> J
    J --> L{"Critical file coverage + controls met?"}
    L -- "No" --> M["PARTIAL/FAILED; hold gate"]
    L -- "Yes" --> N["Run queries, verify SARIF"]
```

**Guiding rule:** fix one cause, create a **new database** at a fresh temp path, and compare methodically. Never tweak multiple factors at once and lose track of the root cause.

## 14. Java/Kotlin: Warning That Kotlin Was Not Processed

Typical message:

```text
Warning: Detected X Kotlin files in your project that
could not be processed without a build.
```

This occurs when CodeQL creates a Java database with `build-mode: none` while the repository contains Kotlin. **CodeQL no-build for Java does not extract Kotlin.** If auth modules, business rules, or workers use Kotlin, this can be a severe coverage gap.

### 14.1. Conclusions You Must Never Draw

- “The `java-kotlin` database exists, so Kotlin was definitely analyzed.”
- “No alerts from `AuthGuard.kt`, so the file is bug-free.”
- “It's just a warning; we can ignore it for every release.”
- “Renaming the language to `java` makes the warning vanish and solves the problem.”

### 14.2. Fixing in GitHub Actions

In advanced setup, choose `autobuild` or `manual` for `java-kotlin`; if default setup retained `none` from when the repo had only Java, reconfigure per GitHub docs to analyze Kotlin. If autobuild fails to compile Kotlin, use explicit, known **manual steps**.

### 14.3. Hypothetical Manual Build Pattern

```bash
# Run from monorepo root. Modules are illustrative.
mkdir -p ../codeql-dbs

codeql database create ../codeql-dbs/java-kotlin-complete \
  --language=java-kotlin \
  --source-root=. \
  --command="./gradlew --no-daemon clean :orders-api:classes :import-worker:classes"
```

Do not assume this command is “right” merely because it exits 0. Verify `compileJava`/`compileKotlin` tasks actually executed and CodeQL logs show matching **sublanguage coverage** or diagnostics.

## 15. Gradle: `UP-TO-DATE`, `FROM-CACHE`, and Skipped Compile Tasks

A “clean-looking” yet dangerous log:

```text
> Task :orders-api:compileJava UP-TO-DATE
> Task :import-worker:compileKotlin FROM-CACHE
BUILD SUCCESSFUL in 8s
CodeQL: No source code was seen during the build
```

This can result from **caching or compiling prior to CodeQL starting tracing**. The build succeeds yet emits zero fresh compiler invocations for the extractor to observe.

### 15.1. Ordered Runbook

1. Check whether the task graph selects all intended modules.
2. Read task outcomes: `EXECUTED`, `UP-TO-DATE`, `FROM-CACHE`, `NO-SOURCE`, `SKIPPED`.
3. Verify Gradle wrapper/JDK/Kotlin compiler versions.
4. Start **CodeQL before compiling**.
5. In an isolated PoC, consider `clean`, `--no-build-cache`, `--rerun-tasks`, and `--no-daemon` per Gradle version/policy.
6. Run the exact `classes`/`compileKotlin`/`compileJava` tasks needed.
7. Compare module/file coverage before/after and test known positives.
8. Restore safe caching once effects are understood, rather than permanently disabling caches enterprise-wide.

### 15.2. Example with Tracing and Cache Bypass in a PoC

```bash
mkdir -p ../codeql-dbs

codeql database create ../codeql-dbs/gradle-debug \
  --language=java-kotlin \
  --source-root=. \
  --command="./gradlew --no-daemon --no-build-cache --rerun-tasks :orders-api:classes :import-worker:classes"
```

**This is a diagnostic command, not mandatory for all pipelines.** `--rerun-tasks` can lengthen jobs and trigger side effects if custom build tasks are not pure compilation. Audit build plugins and run inside a sandbox.

## 16. Maven: Reactor Builds Only One Module, Dependencies, or Wrong JDK

For multi-module Maven:

```text
orders-parent/
  pom.xml
  orders-api/
  orders-domain/
  orders-worker/
  orders-import/
```

If autobuilder only executes `mvn -pl orders-api compile`, `orders-import` may remain uncompiled even though its source exists in checkout.

### 16.1. Checking the Maven Reactor

- Does the command run from the root with the right aggregator `pom.xml`?
- Which modules does `-pl` select? Is `-am` needed for dependencies?
- Are profiles containing security-relevant code enabled?
- Are `maven.compiler.release` and the runner JDK compatible?
- Are Maven wrapper/plugins version-pinned?
- Do annotation processors generate code requiring analysis?
- Can `settings.xml`/private registry dependencies be fetched?
- Was a child module marked `SKIPPED` because the reactor failed?

### 16.2. Hypothetical PoC Command

```bash
mkdir -p ../codeql-dbs

codeql database create ../codeql-dbs/maven-debug \
  --language=java-kotlin \
  --source-root=. \
  --command="./mvnw -B -DskipTests -pl orders-api,orders-import -am clean compile"
```

`-DskipTests` usually skips running tests, yet **does not guarantee build plugins have zero side effects**. Read build configs and never supply database/production credentials.

### 16.3. When Private Dependencies Are Missing

A `401/403` from a package registry or TLS trust error can break dependency resolution/builds. **Never disable TLS verification** or put admin tokens into CI to “fix” CodeQL. Use scoped read-only credentials and approved mirrors/proxies, recording exactly which dependencies failed to resolve. If only a partial build occurs, report **PARTIAL/DEPENDENCY_ERROR**.

## 17. C/C++: Compiler Tracing, Build Flags, and Conditional Compilation

In C/C++, **headers, macros, compile flags, and target platforms** directly alter the analyzed AST. Two builds of identical source can yield different code paths.

### 17.1. Why Is Code Missed?

- Autobuild selects only the first target among multiple Makefiles/CMake projects.
- Source compiles only under `#ifdef FEATURE_PAYMENTS`, yet the flag is off.
- CodeQL fails to recognize a vendor-specific compiler.
- CMake/Ninja restores object files from cache with no compiler invocations.
- The build executes inside Docker or a remote executor.
- Cross-compilers/sysroots/headers are absent from the runner.
- Files are headers only; no translation unit includes them.
- The build stops early at the configure phase without compiling.

### 17.2. Manual CMake Build Example

```bash
mkdir -p ../codeql-dbs

codeql database create ../codeql-dbs/native-debug \
  --language=c-cpp \
  --source-root=. \
  --command="cmake -S native -B native/build-codeql -DCMAKE_BUILD_TYPE=Debug && cmake --build native/build-codeql --clean-first --parallel 2"
```

This sample uses a shell supporting `&&` and requires an appropriate compiler, CMake, and repo paths. **Do not paste verbatim into PowerShell 5.1**, as command chaining syntax differs. Real projects should pick release-appropriate build configs/targets rather than defaulting blindly to Debug.

### 17.3. Evidence to Retain

```text
Target: native-filter (expected)
Compiler: clang++ / version captured
Defines: FEATURE_IMPORT=1
Include roots: source + generated headers
Compilation units expected: 42 (fixture inventory)
Observed: 17
Missing: src/import/*.cc and src/parser/*.cc

=> PARTIAL_EXTRACTION, even though build process exited 0.
```

Counts are illustrative, not default CodeQL metrics. Reconcile **exact files/targets**, not just line counts.

## 18. .NET/C#: Restore, Solutions, and Target Frameworks

`C#` typically depends on the `dotnet` SDK, NuGet restore, `.sln`/`.csproj`, and target frameworks. A database can miss code when:

- CI builds an `.sln` omitting a new service.
- Multi-targeted projects build only `net8.0` while critical code lives behind conditions for another target.
- Windows-specific projects fail to compile on Linux runners.
- `dotnet restore` fails due to private feeds.
- Generated C# files come from source generators yet the build didn't complete.
- MSBuild uses unobserved caches/remote processes.
- CodeQL `none` mode collects data without capturing full build conditions.

### 18.1. Example Command

```bash
mkdir -p ../codeql-dbs
codeql database create ../codeql-dbs/csharp-debug \
  --language=csharp \
  --source-root=. \
  --command="dotnet restore Orders.sln && dotnet build Orders.sln --no-restore"
```

Verify the **selected solution includes every project** and required target frameworks. On Windows PowerShell, adjust quoting and command chaining for your actual environment.

### 18.2. Do Not Fix by Updating SARIF Alone

If `InvoiceService.cs` is absent because its project did not build, re-uploading `results.sarif` or raising query levels creates no new facts; fix **build/extraction**.

## 19. JavaScript/TypeScript: Non-Empty Database Missing Critical Packages

JS/TS typically extracts **without compiling** under CodeQL CLI, yet code can still be missed if:

- Source root points to `web/app`, while security logic lives in `packages/auth`.
- Path filters exclude `src/**` or include only one extension.
- Monorepo workspaces rely on symlinks, submodules, or generated code outside root.
- TSX/JSX files reside outside expected paths.
- Scanning build output `dist/` instead of primary TypeScript sources.
- Frontend and Node backend reside in separate workspaces.
- Sources are generated during build yet CodeQL extraction runs prior to the generator.
- The installed extractor does not support newer syntax or emits warnings.

### 19.1. Diagnostic Pattern

```text
Expected:
  web/src/session.ts
  packages/auth/src/guard.ts
Observed source:
  web/src/session.ts
  packages/auth/src/guard.ts  MISSING

Source root: web/
=> need to decide between scanning from monorepo root or creating a separate auth package database.
```

Avoid forcing `npm run build` needlessly; for JS/TS, **accurate source discovery and module layout** usually matter more than bundling frontend assets.

## 20. Python, Ruby, Go, and Other Languages

Languages not requiring Java/C++-style compiler tracing still have gaps.

| Language | Signs of Missing Code | How to Check |
|---|---|---|
| **Python** | Packages outside root, virtualenv/vendor, generated modules, syntax warnings. | Source discovery, imports, Python version, expected package tree. |
| **Ruby** | Rails engines/gems in subdirectories, missing generated code. | Paths, autoload layout, extractor diagnostics. |
| **Go** | Workspaces/modules, build tags, `_test.go`, vendor folders. | `go.mod`/`go.work`, extractor options, package inventory. |
| **Swift** | Different scheme/target; requires matching Xcode/SDK/macOS environment. | Xcode build output, scheme, runner architecture. |
| **Rust** | Cargo features/targets/build scripts; no-build support varies by mode/version. | Actual CLI/Action support, feature matrix, extracted modules. |
| **GitHub Actions workflows** | YAML workflows lacking `actions` language in matrix. | Enable matching language if CLI supports it. |

For Go, GitHub Docs list extractor options such as `extract_tests=true` and `extract_vendor_dirs=true` when test/vendor coverage is required. **Do not assume test/vendor code is always analyzed by default**; check options and CLI release notes.

### 20.1. Example No-Build Source Extraction for Python

```bash
mkdir -p ../codeql-dbs
codeql database create ../codeql-dbs/python-debug \
  --language=python \
  --source-root=.
```

The command may succeed yet **does not prove** packages outside root were covered. Read source metrics and manifests.

## 21. Builds Running in Another Container/VM: CodeQL Cannot See the Compiler

This is a major cause of **BUILD SUCCESS with an empty database**:

```mermaid
flowchart TD
    A["CodeQL init/tracer on CI host"] --> B["docker run build-image"]
    B --> C["Compiler in separate container"]
    C --> D["Output binary + BUILD SUCCESS"]
    A -. "Does not receive compiler events" .-> C
    A --> E["Empty/incomplete CodeQL DB"]
```

GitHub Docs advise for containerized builds of compiled languages: **run CodeQL inside the same container that holds the compiler/build** so the tool can observe. With GitHub Actions container jobs, relevant steps must share the right boundary; with the CLI, keep build and tracing inside the same runtime.

### 21.1. Distinguishing Three Topologies

| Topology | Risk |
|---|---|
| CodeQL and compiler share supported host/process tree | Usually favorable for tracing. |
| CodeQL on host, compiler inside separate `docker run` | May go untraced; requires changing architecture. |
| CodeQL and compiler inside the same instrumented container | Better fit, though versions and source mounts must be verified. |
| CodeQL on host, remote BuildKit/Bazel/daemon compiler | Must consult **indirect build tracing** docs/support for the release. |

### 21.2. Do Not “Fix” This by Exposing Unrestricted Docker Sockets

Adding `--privileged` or mounting `/var/run/docker.sock` on every PR runner can create infrastructure risk greater than the issue being fixed. If build topology must change, use **isolated ephemeral runners**, least privilege, controlled network egress, and test first on non-sensitive code.

### 21.3. Container Images Compatible with CodeQL CLI

The Linux CodeQL CLI has runtime requirements, e.g., **glibc**-based Linux images; do not pick Alpine/musl solely for image size. At the same time, the container needs the project's compiler/JDK/headers/dependencies. Verify image digest, root filesystem, UID/GID, mounts, and disk space.

## 22. Remote Builds, Distributed Compilation, and Daemons

Not every build executing on “the machine showing build logs” is observed by the CodeQL tracer. Examples include:

- Remote build execution (Bazel/BuildGrid or standalone services).
- Build daemons started prior to CodeQL init and living outside the process tree.
- Compiler wrappers executing on another host.
- Cache servers returning binaries/objects without compiling.
- IDE/local builds creating artifacts later uploaded to CI.

### 22.1. Appropriate Runbook

1. Locate where the **actual compiler process runs**.
2. Locate where the **CodeQL tracer/extractor runs**.
3. Identify the boundary between them and supported tracing mechanisms.
4. For compiled languages, try compiling inside the same isolated runner/container.
5. If remote builds are mandatory, consult official **indirect build tracing** docs for your CLI version.
6. Compare DB metrics and known-positive cases.
7. Record overhead/cost and keep topology rollback ready.

**Never treat `BUILD SUCCESS` from a remote service as extraction proof.**

## 23. Code Generation and Annotation Processing

Important components are often generated **during** the build:

- Java MapStruct/Lombok/JPA metamodels, generated DTOs.
- Kotlin KSP/KAPT processors.
- OpenAPI/GraphQL/protobuf/ANTLR clients and handlers.
- C/C++ generated headers or parser tables.
- .NET source generators.
- TypeScript clients generated from API contracts.

### 23.1. Classifying Generated Code

| Type | Needs Extraction? | Decision |
|---|---|---|
| Plain DTO boilerplate | Depends on goal. | May cut noise, yet must understand data model. |
| Generated route/authorization middleware | Usually critical. | Verify whether it belongs to release artifacts. |
| Generated SQL builder | Can be an important sink. | Never exclude from dataflow blindly. |
| Third-party vendored/generated | Needs ownership and policy evaluation. | Record paths/duplicates/coverage. |
| Test-only generated code | Per test scope. | Does not inherently affect production security. |

### 23.2. When No-Build Skips Generated Code

`none` sees committed source yet **misses code appearing only after generators**. Remedies:

- Run **approved** code generation steps before extraction if appropriate.
- Use manual build mode for languages requiring tracing.
- Keep outputs inside controlled directories/source roots.
- Verify generated files appear in the database and match the build revision.
- Ensure generators produce no side effects (webhooks, deploys, DB migrations).

## 24. Dependency Errors: Missing Classpath Differs from Parser Errors

Suppose a Java service uses a private library `com.example:auth-contract` and Maven fails to resolve it. Even if Java files still extract in some modes, **type/dataflow information** may be insufficient for certain queries.

### 24.1. Three Levels to Distinguish

1. **Build failure:** compiler fails to run; CodeQL may lack data.
2. **Partial extraction:** source exists yet type resolution/calls/library models are incomplete.
3. **Query model gap:** database is complete yet CodeQL queries do not know custom sources/sinks/sanitizers.

### 24.2. Remediation Approach

- Check root errors from Maven/Gradle/NuGet/Go modules.
- Use proper mirrors, proxies, and CA trust; never disable TLS verification.
- Provide read-only short-lived tokens scoped strictly to authorized registries.
- Pin dependency versions rather than pulling random `latest`.
- Verify dependency availability before extraction.
- If dependencies are unavailable while CodeQL `none` creates a database, clearly record limitations and test fixture/query coverage.
- Never auto-label every missing dependency warning as a false positive.

## 25. Extractor Warnings/Errors: Read by File, Not Just Total Counts

A hypothetical result:

```text
Language: java-kotlin
Total files observed by extractor: 220
Successfully extracted: 214
Files with warnings: 4
Files with errors: 2
Missing critical file (outside observed set):
  import-worker/src/main/kotlin/ImportPolicy.kt

Outcome:
  214/220 observed files extracted successfully (illustrative).
  Critical file absent; required coverage NOT MET.
```

**The ratio 214/220 omits files never seen by the scanner**, so it is **not the repository's true coverage rate**. You may need metrics for both the expected inventory and the observed extractor set.

### 25.1. Taking Warnings Seriously

1. Identify filename/module and language.
2. Inspect warning category/type, not just the first line of text.
3. Does it affect a security-critical file/path?
4. Did it emerge after upgrading CodeQL/extractors/build tools?
5. Does the error occur on one build variant or all variants?
6. Can it be reproduced in an isolated PoC with a sample file?
7. After fixing, is the real code inside the DB and detected by known-positive queries?

**Avoid assuming “a few extractor errors fail the whole scan,” yet equally avoid dismissing all warnings as harmless.** Weigh impact on the specific code affected.

## 26. How to Inspect File Coverage and Source Snapshots

GitHub Code Scanning logs/tool-status (depending on version/setup) can display:

- Baseline lines of code prior to extraction.
- Extracted lines of code, including libraries/generated code.
- Extracted lines of code excluding auto-generated/external libraries.
- Succeeded files, files with warnings, or files with errors.
- Coverage by language/sublanguage and file-level data where supported.

### 26.1. A Major Caveat: Metrics May Be Calculated Differently

Do not compare total repository LoC with extracted LoC expecting identical sets. If the repository holds tests, generated code, docs, vendored code, build variants, or code outside selected languages, counters use **different denominators**. Verify tool-version metric definitions before setting thresholds.

### 26.2. `src.zip` Is a Key Diagnostic Clue

When CodeQL debug artifacts are enabled, inspect `src.zip`/source archive to see which source snapshot entered the database/report. Per the “CodeQL scanned fewer lines than expected” guide, **comparing that source copy with checkout** reveals which file types were skipped.

**Never assume a file's presence in `src.zip` proves the extractor built a complete AST**; cross-check diagnostics, build traces, and query checks.

## 27. Enabling Debug Logging Safely

### 27.1. GitHub Actions

In advanced setup, GitHub Docs describe generating debug artifacts by setting `debug: true` in the CodeQL init step:

```yaml
# Enable only in debug workflows with appropriate access controls.
- name: Initialize CodeQL for debugging
  uses: github/codeql-action/init@v4
  with:
    languages: java-kotlin
    build-mode: manual
    debug: true
```

Debug logging can also be enabled on workflow re-runs/runners per GitHub Actions policy.

### 27.2. CodeQL CLI

```bash
# Diagnostics in an authorized environment; fresh DB path.
mkdir -p ../codeql-dbs

codeql database create ../codeql-dbs/java-debug \
  --language=java-kotlin \
  --source-root=. \
  --command="./gradlew --no-daemon clean classes" \
  --verbosity=progress++
```

`--verbosity=progress++` is supported by the CLI per the manual, producing more detailed logs. Confirm flags for your tool release and restrict log retention.

### 27.3. Never Upload Debug Artifacts to Public PRs

According to GitHub Docs, CodeQL debugging bundles can contain:

- The entire **source archive**.
- The database and extracted source.
- Build/CodeQL logs.
- SARIF or other reports.
- In some flows, proxy/authentication logs when using private package registries.

They may hold **private source code and sensitive information**. Share only with authorized personnel, never paste raw debug zips into public tickets, and avoid leaving verbose mode on indefinitely when unneeded.

## 28. Creating a Troubleshooting Bundle for Escalations

The CodeQL CLI supports bundling databases/logs/diagnostics/results for investigation. GitHub docs cite the syntax for CodeQL CLI **2.17.6 or newer**:

```bash
# Run ONLY where retaining source is permitted; DB path is an example.
codeql database bundle \
  --output=codeql-debug-artifacts.zip \
  --include-diagnostics \
  --include-logs \
  --include-results \
  -- ../codeql-dbs/java-debug
```

### 28.1. Operational Caveats

- Setting `--logdir` outside the database may leave some logs **excluded from the bundle** by default.
- Bundles contain code and reports; enforce access/retention/encryption controls.
- Record CodeQL version, query packs, OS, and build commands so support can reproduce.
- Never manually alter logs and present them as raw evidence; if redacting to share, label the redacted copy clearly and keep the original in a policy-controlled store.
- A successfully built bundle does not make the underlying database complete.

## 29. CodeQL Results Differ from Expectations: Check Query Packs Too

Sometimes the database covers the file, yet an expected finding still fails to appear. Possible causes:

- The query pack/ruleset lacks the corresponding rule.
- The query was excluded by `queries`/`paths-ignore` or suite config.
- Custom framework sources/sinks are not modeled.
- Sanitizer/validation logic genuinely makes the dataflow safe.
- A query pack version changed severity or fingerprints.
- Query timeout, out-of-memory, or pack version incompatibility.
- A CodeQL false negative on the tested pattern/flow.
- Results reside in another run/category or were suppressed in the UI.

### 29.1. Evidence to Rule Out Extraction Failures

- Files and methods appear in observed source/database per diagnostics.
- No critical errors occurred on that file.
- The tool used the right language and query pack.
- A known-positive fixture of the same vulnerability class is detected by the query.
- A hypothetical path's sources/sinks and models are clearly accounted for.

If all these hold yet the finding is still absent, pivot to **query/model investigation** instead of needlessly repeating builds.

## 30. SARIF Export/Upload Failure Is Not a CodeQL Extraction Error

Distinguish these scenarios:

| Symptom | Failing Layer | Conclusion |
|---|---|---|
| `No source code was seen` | Create/extractor | Insufficient DB for analysis. |
| Build compile failed | Build/tracing | Fix dependencies/compiler/tasks. |
| `codeql database analyze` cannot resolve pack | Query execution | No trustworthy analysis results. |
| SARIF file created, GitHub API returns 403 | Reporting/permissions | Local analysis exists, yet dashboard un-updated. |
| Dashboard still shows report from old commit | Reporting/correlation | Not evidence for the new build. |
| CodeQL reports 0 alerts, critical source missing | Coverage | Scan lacks scope, not a security pass. |
| ZAP DAST returns 401 due to lost auth | Runtime DAST coverage | Unrelated directly to CodeQL DB; fix DAST test separately. |

### 30.1. Checking Run Correlation

A dashboard can display multiple scans of the same language with different categories or tool versions. Tag every SARIF with **commit SHA, language, category, workflow/run ID, and timestamp**. Never use an old/wrong-branch report as triage evidence for the current release.

## 31. Minimal CLI Runbook to Reproduce a Bug

Suppose a Gradle Java/Kotlin monorepo fails to observe the compiler.

### 31.1. Prepare an Isolated Environment

```bash
# Must be at checkout root with CodeQL CLI + JDK/Gradle wrapper.
codeql version
codeql resolve languages

# Use a fresh parent path outside build directories wiped by clean.
mkdir -p ../codeql-dbs
mkdir -p ../codeql-results
```

### 31.2. Create a Build-Based DB Without Suppressing Errors

```bash
codeql database create ../codeql-dbs/java-kotlin-run008 \
  --language=java-kotlin \
  --source-root=. \
  --command="./gradlew --no-daemon --no-build-cache clean :orders-api:classes :import-worker:classes" \
  --verbosity=progress++
```

**Ensure the target DB does not already exist.** Never blindly pass `--force-overwrite` on paths derived from PR inputs; it can wipe directories unexpectedly.

### 31.3. Inspect the DB and Query Packs

```bash
codeql resolve database --format=json -- ../codeql-dbs/java-kotlin-run008
codeql resolve packs
codeql database analyze --help
```

`codeql resolve database` is a low-level (*deep plumbing*) metadata command and does **not** verify source completeness by itself; you still need to read extractor diagnostics, logs, and verify critical files. Check `codeql resolve database --help` for your CLI version before automating.

### 31.4. Run Approved Queries

```bash
# Illustrative sample; requires a compatible CodeQL Java query pack.
codeql database analyze ../codeql-dbs/java-kotlin-run008 \
  codeql/java-queries \
  --format=sarif-latest \
  --output=../codeql-results/java-kotlin-run008.sarif
```

### 31.5. Do Not Stop at Exit 0

Next, you must:

1. Read warnings/extractor diagnostics.
2. Reconcile `ImportPolicy.kt`/`OrderService.java` against expected inventory.
3. Run known-positive and known-negative tests/queries.
4. Confirm SARIF belongs to the right commit/revision.
5. Declare **EXTRACTION_PASS** only once critical files are covered.

## 32. GitHub Actions: Example Fixing a Missing Build Step

A **manual** advanced-setup CodeQL job must place its build **between `init` and `analyze`**:

```yaml
# Learning example; replace action tags with reviewed pinned SHAs.
# Modules and JDK are hypothetical fixtures, not a real project config.
name: CodeQL Java Kotlin Extraction
on:
  push:
    branches: [main]

permissions:
  contents: read
  security-events: write

jobs:
  java-kotlin:
    runs-on: ubuntu-latest
    timeout-minutes: 40
    steps:
      - uses: actions/checkout@v4

      - uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: "21"

      - uses: github/codeql-action/init@v4
        with:
          languages: java-kotlin
          build-mode: manual

      - name: Compile all expected modules under CodeQL
        run: |
          ./gradlew --no-daemon --no-build-cache clean \
            :orders-api:classes \
            :import-worker:classes

      - uses: github/codeql-action/analyze@v4
        with:
          category: "/language:java-kotlin"
```

### 32.1. What Must Be Verified in Practice

- Appropriate branch protection/triggers, action dependencies pinned to full reviewed SHAs.
- CodeQL Action version compatible with runner/GitHub Enterprise.
- Full source checked out, no unintended sparse checkout.
- JDK/Kotlin plugin and Gradle wrapper match project.
- Untrusted PR build scripts never execute with production secrets.
- Task outcomes show genuine compilation; verify Kotlin extraction.
- Grant `security-events: write` only per policy if uploading reports; never grant admin.
- Run authenticated staging DAST in a separate protected job.

### 32.2. A Common Anti-Pattern

```yaml
# ANTI-PATTERN: build before init, CodeQL misses the build.
steps:
  - run: ./gradlew clean classes
  - uses: github/codeql-action/init@v4
    with:
      languages: java-kotlin
      build-mode: manual
  - uses: github/codeql-action/analyze@v4
```

**Fix the ordering** and verify via extraction diagnostics rather than trusting a build log alone.

## 33. Gating in CI: Separating Scanner Health from Security Findings

A good security gate needs at least four dimensions:

```mermaid
flowchart TD
    A["Expected language/module manifest"] --> B["CodeQL DB/extraction validation"]
    B --> C{"Required coverage + health met?"}
    C -- "No" --> D["EXTRACTION_FAILED / NOT_COVERED"]
    C -- "Yes" --> E["Query pack + analysis"]
    E --> F{"Queries/SARIF valid?"}
    F -- "No" --> G["QUERY_FAILED / REPORTING_ERROR"]
    F -- "Yes" --> H["Triage findings and policy"]
    H --> I{"Verified blockers remain?"}
    I -- "Yes" --> J["BLOCK / Approved time-bound exception"]
    I -- "No" --> K["PASS within tested scope"]
```

### 33.1. Do Not Convert Scanner Errors into Zero Findings

```bash
# ANTI-PATTERN never to use for a release gate:
codeql database create ... || true
echo "No High alerts; release"
```

Without a valid database, findings are **unevaluated**, not `0`.

### 33.2. Machine-Readable Result Model

```yaml
# Hypothetical internal schema, not an official CodeQL status.
security_run:
  id: "CODEQL-RUN-008"
  commit: "<full-sha>"
  language: "java-kotlin"
  expected_critical_files: 14
  observed_critical_files: 13
  extraction_status: "PARTIAL_EXTRACTION"
  query_status: "NOT_TRUSTED_FOR_RELEASE"
  sarif_upload_status: "NOT_ATTEMPTED"
  gate: "BLOCK_REQUIRED_COVERAGE_MISSING"
  owner: "team-build-security"
  remediation: "include missing worker module, regenerate DB"
```

**Never record hypothetical numbers as actual executed data.** In real pipelines, source evidence must carry run IDs, timestamps, build digests, and auditable check outputs.

## 34. Reliable Status Scale for Scan Runs

| Status | Trigger | Action |
|---|---|---|
| `SOURCE_NOT_READY` | Missing checkout/submodule/source generator. | Fix inputs. |
| `LANGUAGE_NOT_CONFIGURED` | Language lacks extractor/matrix entry. | Select language/bundle. |
| `BUILD_FAILED` | Compiler/dependency error. | Fix build safely. |
| `TRACING_NOT_OBSERVED` | Compiler outside CodeQL boundary. | Fix topology/tracing. |
| `EMPTY_DATABASE` | No code facts to query. | Block; never use `--skip-empty` to bypass. |
| `PARTIAL_EXTRACTION` | Missing modules or critical files. | Block/review per scope. |
| `EXTRACTION_WARNINGS_REVIEW` | Warnings with unclear impact. | Triage by file/severity. |
| `EXTRACTION_PASS` | Required code/modules/controls verified. | Allow query gate. |
| `QUERY_FAILED` | Query pack/analysis failed to run. | Fix pack/compute. |
| `REPORT_UPLOAD_FAILED` | SARIF publish failed. | Fix reporting; do not alter findings. |
| `FINDINGS_PRESENT` | Alerts require triage. | Assess root cause/exposure. |
| `PASS_WITH_LIMITATIONS` | Limited coverage approved by policy. | Document gaps/owner and deadline. |

These labels are internal suggestions; do not treat them as official CodeQL APIs.

## 35. Scenario A — Only Java Scanned, Missing Kotlin Auth

### 35.1. Context

Repo:

```text
api/src/main/java/.../OrderController.java
worker/src/main/kotlin/.../TenantPermission.kt
```

Workflow uses `java-kotlin` yet `build-mode: none`. SARIF shows Java alerts, zero Kotlin alerts. Developers suspect CodeQL is “biased toward Java.”

### 35.2. Analysis

- Right language identifier alone is insufficient: Kotlin is not extracted in `none` mode.
- The situation is a **known coverage gap**, not tool bias.
- Fix: switch to `autobuild` or `manual`, ensuring the Kotlin compiler actually runs.
- Evidence: Kotlin compile logs, Kotlin extraction diagnostics, expected critical files, and query corpus.
- If the toolchain cannot run yet, report Kotlin as **NOT_COVERED**, never auto-closing issues.

### 35.3. Lesson Learned

**A database containing Java facts does not prove combined Java/Kotlin coverage is complete.** Languages and sublanguages must be tracked separately.

## 36. Scenario B — Gradle Succeeds Yet CodeQL Sees No Source

### 36.1. Hypothetical Log

```text
CodeQL initialized in manual mode
Gradle :orders-api:compileJava UP-TO-DATE
Gradle :import-worker:compileKotlin FROM-CACHE
BUILD SUCCESSFUL
CodeQL: No source code was seen during the build
```

### 36.2. Diagnosis

1. Compiler invocations likely did not happen due to caching.
2. CodeQL cannot instrument a compilation that did not execute.
3. If the build process runs via a remote daemon/container, tracing can also be lost.
4. Investigate by task outcomes and topology, without changing queries.
5. In an isolated PoC, run a full rebuild under CodeQL tracing.
6. Compare DB/critical files and known-positive cases before and after.
7. Measure added CI cost and configure proper caching after fixing.

### 36.3. Do Not Use These Fixes

Never add `echo "compiled"`, pass `--skip-empty`, or drop `analyze` and emit a blank report. Those actions **only hide the failure**.

## 37. Scenario C — C++ Compiles Inside Another Docker Container

### 37.1. Hypothetical Log

```text
Host CI:
  CodeQL init OK
  docker run native-builder cmake --build /src/build
  BUILD SUCCESS
  CodeQL analyze: no source was seen
```

### 37.2. Solution

Evaluate placing the CodeQL CLI/Action and compiler inside the same instrumented container/runner per official guidance. Do not assume CodeQL on the host can trace a compiler running inside another Docker daemon. After fixing topology, verify:

- Expected vs observed C++ compilation units.
- Exact build defines/targets.
- Appropriate source archive/diagnostics.
- No need for privileged Docker sockets on untrusted PR runners.
- Known-positive C++ case detected by queries.

## 38. Scenario D — CodeQL Has a Database Yet Misses New Code

### 38.1. Context

Monorepo `orders` adds module `api-v2`. Autobuilder still compiles only `api-v1`; database and SARIF still succeed, and the dashboard shows 30% fewer alerts.

### 38.2. Investigation Steps

1. Compare expected module inventory against build logs.
2. Check whether `api-v2` lies inside checkout/root.
3. Identify which build command autobuilder selected.
4. Switch to a manual command compiling both modules if needed.
5. Inspect diagnostics, file coverage, and critical files on the new DB.
6. Run a known-positive fixture placed in the new module; confirm detection.
7. Never treat fewer alerts as a security improvement.
8. Update CI gates when repos add modules to prevent recurrence.

**Lesson:** **Increasing coverage and reducing findings are two separate axes.** A scanner emitting fewer findings may simply be skipping new code.

## 39. Practice A — Classifying Errors by Layer

### 39.1. Given Data

| ID | Observation | Task |
|---|---|---|
| E01 | CI checkout misses `worker/src`. | Identify failing layer. |
| E02 | `No source code was seen` with Gradle `UP-TO-DATE`. | Propose fix. |
| E03 | Kotlin warning in `none` mode. | Choose mode. |
| E04 | CMake runs inside `docker run` outside CodeQL. | Fix topology. |
| E05 | Maven private registry returns `401`. | Scope credentials and fix dependencies. |
| E06 | CodeQL DB is fine yet `codeql/java-queries` fails to resolve. | Identify query failure. |
| E07 | SARIF valid yet upload returns `403`. | Identify reporting failure. |
| E08 | ZAP API returns `302 /login` 100% of the time. | Distinguish DAST coverage from CodeQL extraction. |
| E09 | Critical `ImportPolicy.kt` missing while overall file success > 99%. | Decide gate outcome. |
| E10 | Query model lacks custom framework source/sink. | Distinguish model gap from extraction. |

### 39.2. Guided Answers

- E01: checkout/source scope; do not edit CodeQL queries.
- E02: cache/tracing; run actual compilation inside instrumented context and re-verify.
- E03: switch to `autobuild/manual` for Java/Kotlin.
- E04: shared container/tracing boundary or supported tracing solution.
- E05: dependency/build failure; scoped registry token and CA trust.
- E06: query pack/config failure.
- E07: reporting/entitlement/permission.
- E08: runtime auth/DAST coverage, not CodeQL database.
- E09: block/review critical missing file, rather than looking solely at overall percentage.
- E10: model/data-flow limitation; needs query/model investigation.

## 40. Practice B — Designing a 30-Minute Lab Debug Plan

### 40.1. Hypothetical Project Layout

```text
orders-monorepo/
  orders-api/        Java / Gradle
  import-worker/     Kotlin / Gradle
  web/               TypeScript
  native-filter/     C++ / CMake
```

The goal is designing an **investigation plan**, without scanning anyone else's environment.

### 40.2. Tasks

1. Build a table of expected paths/critical files for each module.
2. Record exact CodeQL languages and intended build modes.
3. Write commands checking versions and extractor inventory.
4. Describe how to rule out source-root and sparse-checkout issues.
5. Find evidence the Gradle compiler executed under tracing.
6. For `native-filter`, determine which host/container runs the compiler.
7. Specify how to collect warnings and protect the source archive.
8. Design one known-positive Java and one known-positive Kotlin case **in an authorized fixture**.
9. Specify when the quality gate must emit `BLOCK_REQUIRED_COVERAGE_MISSING`.
10. State completion criteria: expected critical files present, build traced, queries executed, SARIF matches revision.

### 40.3. Output Template

```yaml
# Practice exercise, not a CodeQL configuration.
diagnosis:
  expected:
    java: [orders-api]
    kotlin: [import-worker]
    typescript: [web]
    cpp: [native-filter]
  suspected_causes:
    - "Kotlin no-build"
    - "C++ remote container"
    - "autobuild only one Gradle project"
  actions:
    - "explicit manual Java/Kotlin build"
    - "same-container C++ tracing"
    - "JS/TS root check"
    - "compare critical files and known controls"
  acceptance:
    missing_critical_files: 0
    extraction_failure: false
    query_failure: false
    coverage_evidence: "required"
```

`missing_critical_files: 0` is a **target**, not an achieved result.

## 41. Practice C — Writing an Incident Report and Release Decision

A release produces:

```text
CodeQL java-kotlin: DB created, 1,150 files observed
CodeQL Kotlin: 35 expected files, 0 extracted (none mode)
CodeQL JS/TS: 400 expected files, 398 observed
CodeQL C++: database empty, build outside tracer
CodeQL queries: Java results generated
CodeQL SARIF: uploaded successfully
ZAP DAST: AUTH_NOT_READY, protected APIs not tested
```

### 41.1. Requirements

1. Can you conclude the release has “no High vulnerabilities”? Why or why not?
2. Distinguish statuses for Java, Kotlin, JS/TS, C++, and DAST.
3. Assign owners and fixes for each case.
4. Should one blanket quality gate exception cover all failures?
5. After fixing, what evidence is needed before approving release?
6. Suggest how dashboards should display both finding risk and scan health/coverage.

### 41.2. Guided Solution

- Java: partial evidence; verify whether the 1,150 files include critical Java files.
- Kotlin: **NOT_COVERED**; switch build mode and verify.
- JS/TS: investigate the 2 missing files; they may be critical despite nearly 100% rate.
- C++: **EXTRACTION_FAILED**; fix topology.
- ZAP: **AUTH_NOT_READY**; zero runtime coverage; fix auth context/smoke checks.
- SARIF upload success does not cure the remaining failures.
- Quality gates must not PASS simply because one report exists.
- If the organization grants an approved coverage waiver, it must **disclose missing scope and residual risk**, never calling it full coverage.

## 42. Quick Troubleshooting Table: Symptom → First Check → Action

| Symptom | Check First | Appropriate Action |
|---|---|---|
| CLI fails to run | `codeql version`/PATH/OS. | Pin compatible bundle. |
| Language fails to resolve | `resolve languages`. | Add extractor/bundle; never alter results manually. |
| New database has no source | Revision, root, language, build compiler. | Fix inputs/tracing. |
| Cached Gradle build | Task outcomes/compiler logs. | Rebuild in scoped PoC. |
| Maven reactor misses module | `-pl`/`-am`/profiles. | Build required modules. |
| Kotlin skipped | `build-mode: none`. | Use autobuild/manual. |
| C++ only headers with macros | Translation units, flags, toolchain. | Build exact targets. |
| C# builds wrong target | Solution/target framework. | Select SDK and explicit build. |
| JS/TS missing package | Source root/workspace. | Fix root or separate DB. |
| Dependency TLS/auth error | Registry URL/CA/token scope. | Fix trust/scoped credentials. |
| Remote container compile | Compiler process vs CodeQL process. | Same-container/indirect tracing. |
| Widespread extractor warnings | Diagnostics by file and language. | Fix extractor/config/toolchain. |
| Known-positive undetected | File in DB? Query pack? Model? | Investigate layer by layer. |
| SARIF upload `403` | Repo/plan/permissions. | Fix reporting job, retain analysis evidence. |
| Debug zip contains source | Artifact ACL/retention. | Restrict access; never post publicly. |
| Pipeline green due to `|| true` | Exit status/health gate. | Fail closed; never turn errors into PASS. |

## 43. Sign-Off Checklist Before Closing an Extraction Incident

| Group | Verification Question |
|---|---|
| **Context** | Exact commit/revision, build artifact, repo, and run ID? |
| **License** | Is CodeQL CLI licensed for this repository/use case? |
| **Toolchain** | Are CLI/Action/extractor/query pack versions and runner image pinned? |
| **Language** | Are all target languages/sublanguages in the matrix and supported? |
| **Kotlin** | Is Java no-build never used as proof of Kotlin extraction? |
| **Source root** | Are source folders, submodules, sparse checkouts, and filters right? |
| **Generated code** | Are build-generated sources handled per policy? |
| **Dependencies** | Do Maven/Gradle/NuGet/Go registries, CAs, and private tokens have proper permissions? |
| **Build mode** | Do `none`/autobuild/manual suit the language and tool version? |
| **Build command** | Does it invoke the right compilers/modules/targets? |
| **Caching** | Did the compiler actually run under CodeQL rather than hitting `UP-TO-DATE`? |
| **Tracing** | Was the compiler inside the CodeQL boundary rather than remote/external? |
| **Containers** | No overprivileged runners/Docker sockets needed? |
| **DB location** | Is the database at a fresh path, uncleaned and un-overwritten unexpectedly? |
| **Extractor** | Have warnings/errors affecting critical files been resolved? |
| **File coverage** | Were expected files reconciled against actuals, not just overall %? |
| **Sublanguages** | Were Java/Kotlin, JS/TS, or C/C++ inspected separately where needed? |
| **Source archive** | Compared against checkout with archive limitations understood? |
| **Queries** | Did query packs/suites resolve with proper source/sink models? |
| **Controls** | Did known-positive and known-negative cases pass? |
| **Reporting** | Do SARIF and dashboards map to the exact commit/category? |
| **Security** | Do debug artifacts avoid leaking source/secrets/private registry logs? |
| **DAST** | Are runtime auth/authorization gaps reported separately? |
| **Gate** | Are `ERROR/NOT_COVERED` prevented from turning into zero findings? |
| **Evidence** | Are logs, versions, build commands, warnings, and commits traceable? |
| **Owner** | Have root-cause and re-test owners been assigned? |
| **Regression** | Do CLI/toolchain/rules/cache updates re-run coverage checks? |

## 44. Official Sources to Verify by Version

These GitHub Docs pages help reconcile diagnostic rules with the **CodeQL CLI/Action release in use**:

| Source | When to Use |
|---|---|
| [No source code seen during build](https://docs.github.com/en/code-security/reference/code-scanning/troubleshoot-analysis-errors/no-source-code-seen-during-build) | Classify compile/cache/init/analyze/container causes. |
| [CodeQL scanned fewer lines than expected](https://docs.github.com/en/code-security/reference/code-scanning/troubleshoot-analysis-errors/fewer-lines-scanned-than-expected) | Assess autobuild missing modules, manual builds, and `src.zip`. |
| [Kotlin files not processed without a build](https://docs.github.com/en/code-security/reference/code-scanning/troubleshoot-analysis-errors/kotlin-detected-in-no-build) | Java `none` skipping Kotlin and how to fix it. |
| [CodeQL build options](https://docs.github.com/en/code-security/reference/code-scanning/codeql/build-options-for-compiled-languages) | Java/Kotlin, C++, C#, Go, Swift, and mode/extractor options. |
| [CodeQL compiled languages](https://docs.github.com/en/code-security/how-tos/find-and-fix-code-vulnerabilities/manage-your-configuration/codeql-for-compiled-languages) | Advanced/default setup, manual/autobuild/none. |
| [Running CodeQL in a container](https://docs.github.com/en/code-security/tutorials/customize-code-scanning/run-in-a-container) | Compilers and tracers in separate containers. |
| [Extraction errors in database](https://docs.github.com/en/code-security/reference/code-scanning/troubleshoot-analysis-errors/extraction-errors-in-the-database) | Understand warnings/errors by impact severity. |
| [Code scanning logs](https://docs.github.com/en/code-security/reference/code-scanning/code-scanning-logs) | Baseline/extracted LoC, file warnings/errors. |
| [Logs not detailed enough](https://docs.github.com/en/code-security/reference/code-scanning/troubleshoot-analysis-errors/logs-not-detailed-enough) | Enabling CodeQL debug logging/artifacts. |
| [Creating CodeQL database bundles](https://docs.github.com/en/code-security/how-tos/find-and-fix-code-vulnerabilities/scan-from-the-command-line/create-database-bundles) | CLI bundling of diagnostics/logs/results for escalation. |
| [CodeQL CLI: database create](https://docs.github.com/en/code-security/reference/code-scanning/codeql/codeql-cli-manual/database-create) | `--language`, `--build-mode`, `--command`, `--skip-empty`, and verbosity. |
| [Code scanning tool status](https://docs.github.com/en/code-security/concepts/code-scanning/tool-status-page) | File/language coverage and GitHub UI metric limitations. |

**Note:** documentation can change, especially as CodeQL CLI and GitHub Actions default setup use different mechanisms. Lock in configurations only after checking your **actual version** and test-repo run results.

## 45. Summary

**Diagnosing missing code in CodeQL must start from scope and extraction**, never from alert counts. When a build “succeeds” yet the database is empty or lacks a critical file, inspect **revision, source root, language matrix, build mode, task graph, compiler invocations, caching, container/remote execution, dependencies, and extractor diagnostics** in order. A few warnings may be minor, yet omitting an auth file or Kotlin worker destroys the value of a security gate.

Three principles to remember: **(1)** CodeQL no-build for Java **does not analyze Kotlin**; **(2)** for build-based extraction, the compiler must genuinely run inside a tracing boundary observed by CodeQL; **(3)** **database created, query completed, SARIF uploaded, and coverage achieved** are four distinct assertions. Adding `--skip-empty` or `continue-on-error` never turns an empty DB into a safe result.

In the **DEVSECOPS_SAST_DAST** module, use **CodeQL** to trace sources/dataflows on verified databases, **Semgrep** to complement static checks, and **OWASP ZAP/API tests** to verify authenticated runtime behavior. Close an extraction incident only with **run ID, tool/build versions, file-level coverage, known-positive/negative regressions, and a passing scan-health gate**; where gaps remain, report **NOT_COVERED/EXTRACTION_FAILED**, never presenting them as “no vulnerabilities.”
