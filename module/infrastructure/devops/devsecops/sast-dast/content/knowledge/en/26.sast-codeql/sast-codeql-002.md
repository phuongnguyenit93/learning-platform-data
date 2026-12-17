# Preparing Extraction Appropriate to Language and Build System

## 1. Why Does a Successful CodeQL Run Not Guarantee the Right Code Was Analyzed?

An ordering system has a **Java/Spring Boot** backend, a worker written in **Kotlin**, a **TypeScript** frontend, and a C++ library for processing imported files. The team enables CodeQL in CI/CD. The pipeline returns green, produces a SARIF file, yet shows zero alerts. Everyone quickly concludes the source code is secure.

Upon closer inspection, the CodeQL job only created a Java database using **`build-mode: none`**. The Kotlin branch was not extracted because it requires a build process. The C++ library was compiled inside another container, outside the environment CodeQL was monitoring. Meanwhile, the TypeScript files resided in a subpackage outside the scan scope. The green result reflected **a narrowly scoped analysis**, not the entire system.

**Lesson:** In SAST with CodeQL, **preparing extraction** determines what data enters the CodeQL database. No matter how good a query is, it cannot find vulnerabilities in code that **was not extracted** or lacks build/dependency information.

This lesson belongs to the **SAST with CodeQL** chapter of the **DEVSECOPS_SAST_DAST** module. Per module objectives, learners need to understand the difference between **SAST** and **DAST**, practice **Semgrep, CodeQL, and OWASP ZAP**, read results, verify false positives, and integrate checks into CI/CD. This document focuses on **preparing the right language, compiler, build system, source root, runner, and database**, establishing a trustworthy foundation before analyzing CodeQL results.

### Learning Objectives

By the end of the lesson, learners can:

1. Explain the **source → extractor → database → query → SARIF** pipeline, and why extraction differs from query execution.
2. Choose the right language identifier, extractor, and build mode (**`none`**, **`autobuild`**, or **`manual`**) depending on the language and CodeQL version.
3. Prepare JDK/Gradle/Maven, .NET SDK, C/C++ compilers, Go toolchain, and respective environments **without losing compiler tracing**.
4. Build extraction workflows for Java/Spring, Java/Kotlin, JS/TS, and other languages with a well-defined inspection scope.
5. Organize CodeQL for **monorepos**, multiple languages, generated code, and container/remote builds.
6. Distinguish **database created successfully**, **complete extraction**, **query run succeeded**, and **SARIF upload succeeded**.
7. Troubleshoot `No source code was seen during the build`, unextracted Kotlin, build caches, dependencies, RAM/disk, runners, or CI permissions.
8. Design smoke tests, coverage gates, and safe exercises so CodeQL results do not create a false sense of security.

**Scope of examples:** Commands in this lesson are **examples for sample repositories, primarily on Linux runners**. They **were not executed during the authoring of this document**. You must cross-check `codeql version`, `--help`, the CodeQL documentation in use, the actual build system, and CodeQL CLI usage rights before applying them. In this lesson, do not scan out-of-scope source code or test attack payloads.

## 2. How Is a CodeQL Database Formed?

CodeQL does not simply grep for a keyword. For supported languages, the extractor generates structured data from source, syntax, program structure, and related information; queries then query this database to find suspicious patterns or data paths.

```mermaid
flowchart LR
    A["Checkout exact commit / source tree"] --> B["Prepare SDK, dependencies, flags"]
    B --> C["CodeQL extractor + build mode"]
    C --> D[("CodeQL database + source archive")]
    D --> E["Query packs / query suite"]
    E --> F["Results: SARIF / CSV / BQRS"]
    F --> G["Triage + verify findings"]
    G --> H["CI gate + remediation"]
```

### 2.1. Four Outcomes to Record Separately

| Step | What Is Confirmed | What Is **Not** Yet Proven |
|---|---|---|
| **CLI installed** | `codeql version` runs. | Appropriate language/CLI license and DB extraction. |
| **Database created** | A CodeQL-finalized database directory exists. | All modules, files, and generated code were extracted. |
| **Query analyze completed** | Queries successfully ran on that database. | No false negatives due to missing inputs/build context. |
| **SARIF uploaded** | Reporting API accepted results into a system. | Findings were reviewed or database has full coverage. |

**Do not equate "no alerts" with "no vulnerabilities."** CodeQL sees the **created database**, not automatically every program running in production.

## 3. What Is Extraction, What Is Build, and What Is Scan?

- **Source checkout:** fetching the exact commit/build tree, including submodules and pre-build generated files if approved.
- **Dependency resolution:** downloading or verifying libraries and classpath/module import information needed for analysis.
- **Build execution:** Gradle/Maven/MSBuild/CMake/Go tools… may invoke compilers, annotation processors, or generators.
- **Extractor/tracing:** CodeQL retrieves required data from source or observes the compiler/build depending on mode and language.
- **Database finalization:** CodeQL finalizes extracted data so queries can run.
- **Analysis:** running query packs against the database, potentially producing alerts and source–sink paths.
- **Publishing:** sending results to a dashboard/SARIF repository; this step occurs **after** extraction.

A pipeline may run `mvn test` or `gradle build` successfully while CodeQL **fails to observe the compiler** because the build ran in another container, used cache, or only ran tests. Conversely, for some languages/modes, CodeQL can create a DB **without a build**. Choose based on the data CodeQL actually needs, not based on which build command the team is used to.

### 3.1. Two Common Extraction Approaches

```text
Without build:
  repository + source discovery + dependency inference
                -> extractor -> database

With build/tracing:
  repository + toolchain + build commands
                -> observed compilation/extractor -> database
```

Do not classify all languages into two buckets: "interpreted needs no build, compiled strictly requires build." CodeQL currently supports **`none` for several traditionally compiled languages**, though accuracy/completeness depends on the case.

## 4. Language Identifiers Must Be Chosen Correctly

Per GitHub CodeQL CLI documentation, common canonical names are:

| Language / Code Type | Primary Identifier | Documented Aliases |
|---|---|---|
| C and C++ | `c-cpp` | `c`, `cpp` |
| C# | `csharp` | — |
| Go | `go` | — |
| Java and Kotlin | `java-kotlin` | `java`, `kotlin` |
| JavaScript and TypeScript | `javascript-typescript` | `javascript`, `typescript` |
| Python | `python` | — |
| Ruby | `ruby` | — |
| Rust | `rust` | — |
| Swift | `swift` | — |
| GitHub Actions workflows | `actions` | — |

**Important:** choosing the alias `java` does not automatically mean "analyze Java only," just as `javascript` does not mean skipping TypeScript. Scope still depends on **source files, extractor, build mode, and config**. For Java/Kotlin, **Kotlin is not covered when using Java no-build mode**; an appropriate build method must be chosen to analyze Kotlin.

Lists/capabilities can vary by CodeQL bundle and GitHub Action execution method; **check `codeql resolve languages` on the actual version** before locking in CI.

### 4.1. Inspection Commands (Do Not Analyze Source)

```bash
codeql version
codeql resolve languages
codeql resolve packs
codeql database create --help
```

These commands inventory available CLI/extractors/query packs and options. They **do not prove** the DB will contain code, but they are verifiable preconditions.

## 5. Three Build Modes: none, autobuild, manual

| Mode | How It Works | When to Consider | Main Risks |
|---|---|---|---|
| **`none`** | Extracts without performing a full build; languages may use dependency/header inference. | Quick enablement for supported languages; repositories with relatively standard dependencies. | Missing generated code, compiler flags, or inaccurate dependency resolution. |
| **`autobuild`** | CodeQL attempts to detect the build system and run an automatic procedure. | Standard builds, projects needing no secret/custom steps. | Picking wrong module, toolchain, pre-build steps, or only one language. |
| **`manual`** | Operator specifies build commands and environment for CodeQL to trace. | Monorepos, custom builds, specific compiler flags, multiple modules, explicit coverage requirements. | Requires maintaining scripts, deps, time, and CI permissions; may lose tracing if build runs elsewhere. |

### 5.1. Must Verify Against Version and Interface

**GitHub CodeQL Actions** documentation mentions no-build for **C/C++, C#, Java, and Rust** in **default setup** in applicable cases. Meanwhile, the **CLI `database create`** command reference lists build modes separately by release, and language mode support can change. Therefore, **never treat a static table as universal truth for every CLI version**. Check docs for the **exact CodeQL Action/CLI version**, `codeql database create --help`, and test on sample code.

Stable points to remember on this topic:

- Java: offers **`none`**, **`autobuild`**, **`manual`**.
- Kotlin: requires a **build** to analyze; `none` for java-kotlin may only analyze Java and warn that Kotlin was omitted.
- JavaScript/TypeScript, Python, Ruby: generally do not require a compiler build to extract source normally.
- C/C++, C#, Rust: have no-build capabilities depending on release/config; however, macros, dependencies, and generated files can make build-based extraction more accurate.
- Go/Swift: check respective autobuilder/manual behavior; the Go extractor has specifics and does not infer like Java.
- For a matrix of multiple compiled languages, **choose mode per language**, rather than letting one vague autobuild command handle everything.

References to check when using in practice: [CodeQL for compiled languages](https://docs.github.com/en/code-security/how-tos/find-and-fix-code-vulnerabilities/manage-your-configuration/codeql-for-compiled-languages) and [Build options](https://docs.github.com/en/code-security/reference/code-scanning/codeql/build-options-for-compiled-languages).

## 6. Decision Tree for Selecting Mode Before Creating a Database

```mermaid
flowchart TD
    A["Which languages are in the repo?"] --> B{"Language / CLI release allows none?"}
    B -- "Yes" --> C{"Has Kotlin / generated code / special flags?"}
    C -- "No" --> D["Pilot none, measure coverage"]
    C -- "Yes" --> E["Prefer build-based extraction"]
    B -- "No" --> E
    E --> F{"Standard build recognized by autobuilder?"}
    F -- "Yes" --> G["Pilot autobuild"]
    F -- "No / custom / multi-module" --> H["Manual command with tracing"]
    D --> I["Inspect files, deps, warnings, corpus"]
    G --> I
    H --> I
    I --> J{"Database + coverage sufficient?"}
    J -- "Yes" --> K["Pin mode and CI smoke test"]
    J -- "No" --> L["Fix root/build/dep/tracing, try other mode"]
    L --> I
```

**You do not need to choose manual for every project**; it increases control but also increases operational overhead. However, for systems with generated DTOs, compiler macros, or multi-step builds, manual is often easier for **proving extraction scope**.

## 7. W1 for Real Environments: Extraction Preparation Plan

Before opening the CodeQL CLI, write a very brief plan:

```yaml
# Illustrative data for a hypothetical project, not a CodeQL configuration.
extraction_plan:
  run_id: "CODEQL-EXTRACT-002"
  repository: "example/orders-monorepo"
  revision: "<approved-commit-sha>"
  environment: "isolated-ci"
  source_root: "."
  languages:
    - id: "java-kotlin"
      modules: ["orders-service", "import-worker"]
      build_mode: "manual"
      command: "./gradlew --no-daemon clean :orders-service:classes :import-worker:classes"
    - id: "javascript-typescript"
      modules: ["web"]
      build_mode: "none"
  artifact:
    database_location: "<CI-temp-directory>"
    retention: "short"
    contains_source_archive: true
  constraints:
    - "Do not run deployment or external integrations"
    - "Do not upload secrets or live customer data"
```

This is an **example plan**, as there is no real repository/CI in this lesson; module names and commands must be replaced according to the project's build system.

### 7.1. Six Important Questions

1. How many languages does the repo contain? Could a misidentified alias or undetected language lose coverage?
2. Does the build use Maven, Gradle, Bazel, Make, CMake, MSBuild, SwiftPM, or a custom compiler?
3. Is source generated before or during the build? Does generated code need analysis?
4. Which networks, secrets, or private registries does the dependency manager require?
5. Does the build run in the **same instrumented process/host/container** or from a remote daemon?
6. How do we prove the database contains critical files/operations?

## 8. Choosing the Right CodeQL Bundle, Entitlements, and Runner

### 8.1. Checking Bundle and License Use Case

Before running CodeQL on private/closed-source repositories, verify **CLI terms of use and organizational entitlement** for the current use case. Query/library repositories have a different license from the CLI/engine; the fact that a binary runs does not automatically prove usage rights in every commercial scenario.

Use a **CodeQL bundle** with compatible CLI and query/extractor versions, pinned by release/digest per procedure. Avoid mixing a new CLI with old query packs without checking dependencies/versions.

### 8.2. Checking the Operating System

- **JDK/JRE:** version compatible with the Java compiler/Gradle/Maven and the bundle's CodeQL CLI.
- **Windows/macOS/Linux:** toolchain/compiler and system headers suitable for the project.
- **Linux libc:** CodeQL CLI has system environment requirements; do not assume Alpine/musl images work identically to glibc-based images.
- **Disk:** database, source archive, extracted relational data, compiler outputs, and dependency caches can consume significant space.
- **RAM/CPU:** build + extractor + query analysis share resources; avoid maxing out concurrency and causing OOM.
- **Network:** dependency registries/private feeds with least privilege; never give untrusted jobs cloud/admin secrets.

### 8.3. Inventory Template

```text
CLI version:       [capture codeql version]
CLI bundle digest: [approved SHA]
Runner OS/libc:    [e.g. Ubuntu version]
Java toolchain:    [java -version / javac -version]
Gradle/Maven:      [wrapper/version]
Database path:     [isolated tmp dir, not under target/build]
Source revision:   [full commit SHA]
Build profile:     [compile-only, no publish]
```

When switching runners, **do not reuse the conclusion "build was fully observed"** if the OS/compiler/container layout changed.

## 9. Source Root and Database Output Must Be Placed Correctly

### 9.1. What Does `--source-root` Mean?

According to the CodeQL CLI, `--source-root=<dir>` specifies the root directory of **the source code under consideration**; the default is usually the working directory. Part of the source path in results is expressed relative to this root. Running from an inappropriate subfolder may omit other services or make SARIF paths confusing.

Hypothetical structure example:

```text
orders-monorepo/
├── settings.gradle.kts
├── build.gradle.kts
├── orders-service/
│   └── src/main/java/...
├── import-worker/
│   └── src/main/kotlin/...
├── web/
│   └── src/...
└── security/
    └── docs/...
```

For the Java/Kotlin DB, the source root can be the checkout root `orders-monorepo/` and the manual build includes both `orders-service` and `import-worker`. For TypeScript, verify whether web source is extracted when the DB is created from the checkout root, or create a separate DB with source root `web/` and manage paths accordingly.

### 9.2. Do Not Place the DB in a Build Directory That Gets Cleaned

Commands like `mvn clean` or `gradle clean` can delete certain output directories. Placing the CodeQL database inside `target/` or `build/` and then running clean can delete or interfere with the database.

Use a separate temporary CI directory:

```text
CI workspace/
  repository/       <- checkout / build scripts
  codeql-dbs/       <- CodeQL database directories
  codeql-results/   <- SARIF, warnings, coverage summary
```

`codeql database create` requires a **new DB path** that does not already exist; the parent directory must exist. Do not recklessly use `--overwrite` on paths computed from untrusted PR variables as it could delete unintended data.

## 10. Choosing `none`: Fast, But Completeness Must Be Evaluated

### 10.1. When Is It Appropriate?

`none` can be helpful when turning on CodeQL quickly and the tool supports the language:

- Pure Java with standard structure where dependency inference is adequate.
- JS/TS, Python, Ruby using appropriate source extraction mechanisms.
- C#/C++/Rust in CodeQL Action/CLI releases supporting no-build and verified in the corresponding environment.
- Projects not heavily reliant on generated code, special compiler flags, or build side effects.

### 10.2. Things Easily Missed

- **Generated sources:** code produced by annotation processors, OpenAPI/GraphQL/protobuf tools, or templating during build may be unavailable.
- **Classpath/dependencies:** private libraries, annotation processing, and module resolution may be guessed.
- **C/C++ flags/macros:** `#if` branches, include search paths, and platform headers affect AST/analysis.
- **Multiple flavors/targets:** different build variants may use different sources/flags.
- **Kotlin:** `none` mode in Java/Kotlin does not analyze Kotlin like build-based mode.
- **Custom language extensions:** the extractor does not understand all code or generated adapters.

### 10.3. Do Not Silently Trade Away Coverage

If `none` is chosen because PR runtime must stay short, state accurately: "Java files analyzed within scope X; Kotlin/generated code not covered under current mode." You can add a **manual full scan on main/nightly** to compensate, but coverage and triage requirements must remain transparent.

## 11. Choosing `autobuild`: Suitable for Standard Structures

`autobuild` looks for build system indicators to run automatically. It helps in relatively conventional repositories, though it does not automatically understand business logic or every module.

### 11.1. Necessary Preparations

- Compatible build tool on PATH and executable wrappers.
- Checkout directory at the right root with accurate project files/solutions.
- Dependency registries accessible with minimal scoped credentials.
- Environment variables needed for compilation set (no production credentials).
- Build does not trigger webhooks, emails, deploys, or modify real data.
- No artifact cache causing compilation to be skipped entirely.
- Runner has sufficient disk/RAM/time.
- Use logs to verify **which modules were built**.

### 11.2. Monorepo with Multiple Build Systems

If the root contains multiple Maven/Gradle applications or multiple project files, the autobuilder may choose an unexpected build path. Never infer "Autobuild success" means every module succeeded; inspect compilation units/source counts and consider a **manual command for the exact modules**.

### 11.3. Limits of Heuristics

Autobuild cannot guess a custom bootstrap command needed for generated code, enterprise build profiles, or special targets. Refuse to use `autobuild` unconditionally just because it saves a few lines of YAML if the database misses a critical portion of code.

## 12. Choosing `manual`: Forcing CodeQL to Observe the Build Command

For build-based languages, `manual` allows specifying **the actual compile command**. CodeQL must begin monitoring **before** the build runs; the build typically needs to execute inside the same instrumented environment.

### 12.1. General CLI Command

```bash
# Run at checkout root, on a Linux runner with toolchain and CodeQL installed.
# ./codeql-dbs must be an already-created parent directory; DB java-db must not exist yet.
mkdir -p ./codeql-dbs

codeql database create ./codeql-dbs/java-db \
  --language=java-kotlin \
  --source-root=. \
  --command="./gradlew --no-daemon clean classes" \
  --threads=2 \
  --ram=4096
```

`--command` makes CodeQL run the build inside a traced environment; per current CLI docs, when `--command` is present there is no need to add `--build-mode manual`. For multi-project Gradle setups, `classes` from root might not include every module depending on configuration; pick tasks based on reality.

**Do not copy commands into production CI if the Gradle build produces side effects beyond compilation.** Inspect scripts, plugin hooks, test tasks, and runner permissions.

### 12.2. Running Build First Then Creating DB Is Wrong for Tracing

```bash
# ANTI-PATTERN for build-based extraction:
./gradlew clean classes
codeql database create ./codeql-dbs/java-db \
  --language=java-kotlin \
  --command="echo build-done"
```

Here the compiler ran **outside tracing**; CodeQL only saw an echo command with no compilation. The database may be empty/incomplete.

### 12.3. What Must Stay Inside the Same Boundary

- Build commands actually execute while CodeQL monitors.
- Compiler processes and child processes are not offloaded to an untraced remote environment without supported configuration.
- Source tree, toolchain, and dependencies match the configuration to analyze.
- Build outputs are not cached/skipped in a way that eliminates compiler invocations.
- Logs are detailed enough to explain why a module was not compiled.

## 13. Java/Spring Boot Using Maven: Full Example

Assume a Maven repository with `pom.xml` and source under `src/main/java`.

### 13.1. Preparation

- Check out the exact commit.
- Install the right JDK per Maven Compiler Plugin / project toolchains.
- Have Maven wrapper or a pinned Maven version.
- Grant read-only access to private artifact feeds if dependencies require them.
- If annotation processors exist (Lombok, MapStruct, JPA metamodel…), verify they execute during the build.
- Ensure the build requires no production DB or secrets to compile.

### 13.2. Manual Command on Linux CI

```bash
mkdir -p ../codeql-dbs

codeql database create ../codeql-dbs/orders-java \
  --language=java-kotlin \
  --source-root=. \
  --command="./mvnw -B -DskipTests clean compile" \
  --threads=2 \
  --ram=4096
```

For Windows CI using PowerShell or CMD, replace command syntax and the `mvnw.cmd` executable appropriately. This snippet assumes the repository has a Maven wrapper; otherwise use an installed Maven of the proper version.

### 13.3. Multi-Module Maven

```text
orders-parent/pom.xml
orders-api/pom.xml
orders-domain/pom.xml
orders-data/pom.xml
orders-worker/pom.xml
```

Running only `mvn -pl orders-api compile` may omit dependent modules or workers. An appropriate Maven reactor can be used, such as `-pl orders-api,orders-worker -am`, while verifying which modules were compiled/traced.

### 13.4. Common Errors

| Observation | Possible Cause | How to Check |
|---|---|---|
| `No source code was seen` | Command did not invoke compiler, cache, wrong module. | Clean/rebuild at right root under tracer, check logs. |
| Maven fails to download dependencies | Repo URL, proxy, credentials, certificates. | Scoped read-only mirror/secret, do not disable TLS verification. |
| JDK incompatible | Build target differs from runner JDK. | Check `java -version`, `mvn -version`, and toolchains. |
| Generated DTO missing | Annotation processor did not run / different profile. | Enable right compile/processor profile, verify files. |
| Build compiles successfully yet worker missing | Reactor selected only another service. | Inspect compiled modules and source paths. |

## 14. Java + Kotlin with Gradle: Case Prone to False Sense of Security

### 14.1. Scenario

```text
orders-service/src/main/java/.../OrderController.java
import-worker/src/main/kotlin/.../ImportHandler.kt
settings.gradle.kts
build.gradle.kts
```

If `build-mode: none` is used for `java-kotlin`, CodeQL documentation states **Kotlin is not analyzed** and a warning is emitted; the database may still contain Java.

### 14.2. Choosing an Appropriate Manual Build

```bash
# Linux, runner using Gradle wrapper and defined JDK.
mkdir -p ./codeql-dbs

codeql database create ./codeql-dbs/java-kotlin-db \
  --language=java-kotlin \
  --source-root=. \
  --command="./gradlew --no-daemon clean :orders-service:classes :import-worker:classes"
```

This command is only a **sample**: `classes` tasks may pull in `compileJava`/`compileKotlin` if the project uses standard Java/Kotlin JVM plugins, yet **this does not guarantee** all code or target flavors in a customized Gradle layout. Inspect `build.gradle.kts`, task execution logs, source sets, and the output DB.

### 14.3. Do Not Mistake a Kotlin Warning for a Java Finding

| Signal | Meaning |
|---|---|
| “Kotlin files not processed without a build” | Coverage lacks Kotlin; not a Kotlin vulnerability. |
| Java database has queries running | Java in DB can be analyzed; Kotlin is still missing. |
| CodeQL reports 0 alerts | Cannot claim Kotlin is safe if Kotlin was not extracted. |
| Kotlin manual build fails | Must fix toolchain/dependencies/tasks; do not ignore status. |
| Gradle daemon/cached tasks prevent compiler from running | Tracing may be missing; verify `--rerun-tasks` if appropriate, clean, and logs. |

### 14.4. Gradle Cache and Incremental Compilation

If Gradle reports `UP-TO-DATE` or `FROM-CACHE` for many compile tasks, a build-based extractor path may **see no new compiler invocations**. Check:

- Can a clean build be run in temporary CI?
- Are `--no-build-cache`, `--rerun-tasks`, or resetting build outputs needed for a PoC?
- Is a remote cache causing critical compilation units to be skipped?
- Are Java/Kotlin plugins or the Gradle daemon running compilation outside tracing?
- Are there enough resources to run scheduled full builds if PR scans are constrained?

Do not blindly disable caching across the whole enterprise; define a **dedicated cache mode for the CodeQL extraction job** and measure cost/coverage.

## 15. JavaScript and TypeScript: Focus on Source and Module Resolution

JavaScript/TypeScript can usually create a CodeQL database **without running the frontend build**. However, distinguish:

- TypeScript source (.ts/.tsx) vs. transpiled generated JavaScript (.js).
- Workspace packages in a monorepo (`pnpm`, `yarn`, `npm`).
- `tsconfig.json`, path aliases, project references, module resolution.
- Frontend vs. Node backend sources.
- Build outputs `dist/`, `build/`, `coverage/`, and third-party vendored source.
- API client code generated from OpenAPI: committed in repo or created during build?
- JSX/TSX framework and syntax support per compiler/extractor.

### 15.1. CLI Example

```bash
mkdir -p ../codeql-dbs
codeql database create ../codeql-dbs/web-ts \
  --language=javascript-typescript \
  --source-root=.
```

Run from `web/` if only evaluating the web app, **or** from the monorepo root if `packages/*` are also needed. When changing source roots, verify SARIF paths and that critical files appear in the archive.

### 15.2. Do Not Accidentally Scan Generated Bundles Instead of Source

If `dist/` or `node_modules/` are in scope, file counts and detections can spike due to third-party/duplicated code while primary source remains poorly modeled. Configure paths/exclusions appropriately, yet **do not exclude all generated code when generated routes/mappers themselves contain dangerous behavior**. Record choices and rationale.

## 16. Python and Ruby: No Compilation Does Not Mean No Preparation

For Python/Ruby, CodeQL usually extracts source directly. However:

- Does the repository have a virtual environment, dependency lockfile, or code generator?
- Have Python import/package layouts, namespace packages, and test directories been accounted for?
- Do Ruby gems, autoloading, and Rails conventions require any configuration?
- Are code paths outside `--source-root` or generated in CI?
- Are security-sensitive template/config files supported by the extractor/queries?
- Are there native C/C++ extensions requiring a separate language?

### 16.1. Python Example

```bash
mkdir -p ../codeql-dbs
codeql database create ../codeql-dbs/python-db \
  --language=python \
  --source-root=.
```

Do not run `pip install` using production credentials or `manage.py migrate` just for extraction unless necessary. If the workflow must generate source/test fixtures, do so in a sandbox and assess the risk of executing untrusted build scripts.

### 16.2. CodeQL Differs from SCA

CodeQL analyzes code logic via queries/models, not replacing dependency CVE/version checks (`SCA`). Installing enough packages for the tool to resolve source does not mean security advisories for those libraries have been evaluated.

## 17. C/C++: Compiler Flags, Headers, Platform, and Build Tracing

C/C++ is typically sensitive to **macros, include paths, target architectures, and conditional compilation**.

### 17.1. Why `none` Can Be Incomplete

In some CodeQL Actions/setups, no-build inference analyzes source by file extension and guesses compilation flags/headers. For projects with `#ifdef PRODUCT_ENTERPRISE`, custom generated headers, or cross-compilation, inferred configs may differ from the actual release.

### 17.2. Manual Command for CMake on Linux

```bash
mkdir -p ../codeql-dbs

codeql database create ../codeql-dbs/native-db \
  --language=c-cpp \
  --source-root=. \
  --command="cmake -S . -B build-codeql -DCMAKE_BUILD_TYPE=Debug && cmake --build build-codeql --clean-first --parallel 2"
```

This example assumes a shell environment supporting `&&`; real projects require CMake, compiler, generator, and matching dependencies. In Windows PowerShell 5.1, command chaining and quoting differ; use a controlled build script rather than copying verbatim.

### 17.3. Items to Record

- `CC`/`CXX`, compiler version, and target triple.
- CMake cache/BuildType, defines, and compiler flags.
- Generated headers/protobuf/flatbuffers.
- Include directories and sysroot/cross-toolchain.
- Built targets; do unlinked libraries still contain source needing analysis?
- Could build containers/remote compilation cause CodeQL to miss compiler observation?

A C++ repo with 15 targets where CodeQL observes only one CLI utility cannot be reported as **100% native code covered**.

## 18. C# / .NET: Solutions, SDKs, and Dependency Restore

### 18.1. Build Ecosystem

C# typically involves `.sln`/`.csproj`, `global.json`, MSBuild/dotnet SDK, NuGet feeds, and generated sources. CodeQL may support no-build in certain modes and requires restoring dependencies to improve quality; manual/autobuild helps target specific solutions/targets.

### 18.2. Illustrative CLI Command

```bash
mkdir -p ../codeql-dbs

codeql database create ../codeql-dbs/dotnet-db \
  --language=csharp \
  --source-root=. \
  --command="dotnet restore Orders.sln && dotnet build Orders.sln --no-restore"
```

This command assumes a Linux shell, SDK, and solution named `Orders.sln`; it **does not prove every project/target framework** was built. For Windows-specific projects, select a Windows runner with appropriate MSBuild/SDK.

### 18.3. Avoiding Missing Projects

- Check source of projects not included in the solution.
- Multi-targeting `net6.0`/`net8.0` or Windows frameworks requires corresponding compilers/runtimes.
- Private NuGet feeds need read-only tokens with TTL and no echoing.
- Razor/ASP.NET generated code may vary by mode.
- Inspect restore/cache and compilation output.

## 19. Go: Understanding Extractor Exceptions and Build Commands

Go has `go.mod`, workspaces, build tags, and package structures. CodeQL Go extraction has specific behaviors; build options docs note an approach not entirely identical to traditional compiler tracing.

### 19.1. What to Verify

1. `go version` matches the module.
2. `go.mod`/`go.work` and private modules resolve.
3. Build tags, generated files, and platform flags are accounted for.
4. Whether default extraction includes/excludes tests per extractor options.
5. Whether vendored code is included/excluded per policy.
6. Output DB contains the actually relevant packages.

Per documentation, Go has extractor options such as `extract_tests=true` to examine test files when default omits them, and `extract_vendor_dirs=true` if vendor directories are needed; use them **only with a specific coverage goal** and verified against the CLI release.

### 19.2. Starting Sample

```bash
mkdir -p ../codeql-dbs

codeql database create ../codeql-dbs/go-db \
  --language=go \
  --source-root=.
```

When targets/build tags must be controlled, use build modes/commands or extractor options per the **CodeQL release**; do not assume a single `go build ./...` automatically covers tests or vendor packages.

## 20. Swift, Rust, and GitHub Actions Workflows: Check Capabilities by Version

### 20.1. Swift

Swift typically needs the exact toolchain/Xcode or SwiftPM version, matching SDK/targets, and building in a supported environment (many projects require macOS runners). Autobuild/manual may depend on project configuration; record scheme, workspace, platform, and build command.

### 20.2. Rust

CodeQL Action docs currently note **no-build** capability for Rust in default setup; **do not infer every CodeQL CLI version behaves like Action default**. Check Cargo workspaces, features, `cfg` conditions, target-specific code, generated/build script outputs, and extractor support for the pinned release.

### 20.3. GitHub Actions Workflow Language

CodeQL has the `actions` language identifier in some releases. Analyzing workflow YAML is a separate SAST type; **it does not mean the workflow build itself is instrumented by CodeQL**. If you want to analyze both workflows and Java APIs, you need appropriate **databases/languages/queries**, not just a single `languages: java` line.

### 20.4. General Principle

If docs for a newer release mention support for a language/mode while the CI bundle is older, **pin/upgrade in a controlled manner or report NOT_SUPPORTED_BY_CURRENT_VERSION**—do not lower safety gates to turn the pipeline green.

## 21. Monorepo: One Large Database or Multiple Databases?

A monorepo may contain:

```text
monorepo/
  api-java/
  worker-kotlin/
  web-typescript/
  cli-go/
  native-cpp/
  shared-schemas/
  infra-github-actions/
```

### 21.1. Strategy A — Database Cluster

The CodeQL CLI supports `--db-cluster` with multiple language identifiers, creating sub-databases per language under one root; check which combinations of build commands and language modes are supported by the CLI version.

```bash
# Sample only shows language selection syntax from docs.
# To use with compiled languages, appropriate build commands must be designed.
codeql database create ./codeql-dbs/all-languages \
  --db-cluster \
  --language=java-kotlin,javascript-typescript \
  --source-root=.
```

**Do not assume this command will properly analyze Kotlin**, because Kotlin requires a build and language modes may demand explicit commands. This shows CLI structure, not a verified PoC.

### 21.2. Strategy B — Splitting Databases/Jobs per Module

| Module | Language | Expected Build Mode | Advantages |
|---|---|---|---|
| `api-java` | `java-kotlin` | `none` if Java-only and coverage suffices | Fast on PRs. |
| `worker-kotlin` | `java-kotlin` | `manual` with Gradle | Forces Kotlin build. |
| `web-typescript` | `javascript-typescript` | No-build source extraction | Independent of backend build. |
| `cli-go` | `go` | Per extractor/version and module | Isolates Go toolchain/cache. |
| `native-cpp` | `c-cpp` | `manual` CMake/Make | Preserves flags/platform. |
| `infra-github-actions` | `actions` | Per release support | Reviews CI workflow misconfigs. |

**Benefits:** matching runners/toolchains, job isolation, separate artifact traces, easy identification of which module failed. **Costs:** multiple databases, runner minutes, reporting categories, and deduplication. Choose based on scale/coverage.

### 21.3. Do Not Overlook Shared Code

If `shared-schemas` contains generated Java classes for both api and worker, or a shared C++ library is used by multiple apps, you must know **where it is built/extracted**. Splitting DBs per module can reduce cross-module context; compensate by building fully in a shared DB or using code models suited to the analysis goal.

## 22. Creating Databases in Containers: Where Tracing Is Easily Lost

### 22.1. Common Failure Scenario

```mermaid
flowchart LR
    A["CodeQL runs on CI host"] --> B["docker run build-image"]
    B --> C["Compiler runs inside another container"]
    C --> D["Binary created successfully"]
    A -. "Does not observe compiler" .-> C
    A --> E["Database missing/lacks compilation units"]
```

When the CodeQL CLI monitors the build on the host while the actual compiler runs inside a container/VM/remote daemon that the extractor cannot instrument, the build log still shows `SUCCESS`, yet the database may be empty or incomplete.

### 22.2. Fixes

- Place CodeQL and the compiler in the **same build container environment** when supported.
- Ensure source checkout, toolchain, and output DB are mounted in the right places.
- Do not run overly privileged nested containers merely "so tracing sees the compiler."
- If the build uses remote execution, consult CodeQL docs on **indirect build tracing** or supported release mechanisms instead of inventing a bypass.
- Switch from `manual` to `none` for supported languages **only after evaluating the completeness tradeoff**.
- Use known-positive source fixtures to compare both build approaches.
- Record toolchain/container digests and audit network/secrets.

### 22.3. Do Not Default to Root/Docker Socket

A troubleshooting workaround like "mount `/var/run/docker.sock` and make the runner privileged" can compromise CI security. Balance the threat model, use isolated build runners and least privilege. **Never place a CodeQL extraction job for an untrusted PR on a host holding production credentials.**

## 23. Dependencies, Code Generation, and Compilation Side Effects

### 23.1. Dependency Types

| Type | Examples | Action |
|---|---|---|
| Compile-time libraries | Maven/Gradle, NuGet, Go modules | Pin/restore exact versions and repositories. |
| Annotation processors | Lombok, MapStruct, Dagger | Verify generated code/models appear during build. |
| Source generators | OpenAPI/GraphQL/protobuf/ANTLR | Run approved generators inside a sandbox. |
| Native headers | C/C++ system/SDK headers | Runner/platform matches target. |
| Build tool plugins | Gradle/Maven custom plugins | Audit provenance and side effects. |
| Private registry secrets | Artifact feed tokens | Use read-only short-lived credentials. |
| Vendored third-party code | Source placed in repo | Define scope and risk/duplicate triage. |

### 23.2. Should Generated Code Be Included in the DB?

There is no single answer for every project:

- Simple generated DTOs may add noise; still need to understand the fields and serialization behavior they generate.
- Generated API handlers, schema validators, SQL clients, and security middleware can affect real flows.
- If generated code is in the **release binary** and contains policy logic, excluding it completely can omit security evidence.
- If generated code outside the repo is produced by CI, no-build mode may miss it.
- When suppressing/excluding, document **reason, owner, scope, and alternative coverage**.

### 23.3. Do Not Run Out-of-Scope Destructive/Integration Tasks

`mvn verify`, `gradle build`, `npm postinstall`, or custom generators may run tests, docker-compose, migrations, publishing, or call external services if configured to do so. Before using `--command`:

1. Audit build scripts and dependency lifecycle hooks.
2. Select compile-only tasks when sufficient for extraction.
3. Use test DBs/fixtures, never production credentials.
4. Restrict outbound network, resource/time budgets.
5. Clean up build artifacts per policy.
6. Put callbacks/writes into a controlled sandbox.
7. Clearly record which steps CodeQL monitored.

## 24. Build Caching, Daemons, and Incremental Compilation

Caching speeds up CI but makes proving compilation was observed harder:

| Condition | Extraction Risk | Action |
|---|---|---|
| Java Gradle `UP-TO-DATE` | Compiler does not run during scan. | Clean/force compile in CodeQL job if needed. |
| Remote build cache | Binaries downloaded instead of compiled. | Set appropriate mode and measure source coverage. |
| Maven incremental compilation | Some files are not recompiled. | Verify clean compile and modules. |
| CMake/Ninja cache | Targets do not rebuild. | Reconfigure/clean separate build directory. |
| Remote build execution | Compiler runs outside tracing. | Move build into instrumented env / appropriate indirect tracing. |
| Long-lived daemon | Build invocation runs outside job/instrumented context. | Check process boundaries, use no-daemon if needed. |
| Node/TS generated code cache | New source not generated. | Run standard generator or verify checked-in source. |

The goal is not "disable caching forever," but to **reproducibly recreate DBs with consistent coverage** and prevent green-yet-empty scans caused by skipped compilers.

## 25. CodeQL CLI: DB Creation Workflow and Checking Help by Version

### 25.1. Preflight Commands

```bash
codeql version
codeql resolve languages
codeql resolve packs
codeql database create --help
```

### 25.2. Java No-Build Example

```bash
mkdir -p ../codeql-dbs
codeql database create ../codeql-dbs/java-none \
  --language=java-kotlin \
  --source-root=. \
  --build-mode=none
```

**Apply only when supported by the CodeQL CLI release** and the repository only requires Java no-build coverage. If Kotlin exists, explicitly record that Kotlin is omitted and switch to a build-based mode.

### 25.3. Java/Kotlin Manual Example

```bash
mkdir -p ../codeql-dbs
codeql database create ../codeql-dbs/java-build \
  --language=java-kotlin \
  --source-root=. \
  --command="./gradlew --no-daemon clean classes"
```

### 25.4. TypeScript No-Build Example

```bash
mkdir -p ../codeql-dbs
codeql database create ../codeql-dbs/typescript \
  --language=javascript-typescript \
  --source-root=./web
```

Examples assume a consistent **CLI sequence and temporary directory**. For real projects, run from the checkout root or specify absolute paths, ensure the parent path exists, the DB target does not yet exist, and the CI user has write permissions.

### 25.5. Common Parameters

| Parameter | Meaning | What to Avoid |
|---|---|---|
| `--language` | Select extractor language. | Letting autodetect pick wrong/miss languages. |
| `--source-root` | Define primary sources root. | Accidentally pointing into a submodule. |
| `--db-cluster` | Create DBs for multiple languages. | Combining incompatible build commands. |
| `--build-mode` | Select none/autobuild/manual per support. | Using Kotlin none and assuming Kotlin was scanned. |
| `--command` | Build command traced by CodeQL. | Building outside CodeQL or echoing instead of compiling. |
| `--threads` | Suggested thread count. | Exhausting CPU on shared runners. |
| `--ram` | Suggested RAM in MB. | Being unaware of real container RAM limits. |
| `--overwrite` | Overwrite existing DB. | Can delete wrong paths; do not use recklessly. |
| `--no-cleanup` | Retain data for debugging. | Increases sensitive artifact size/exposure. |
| `--skip-empty` | Turn empty DB into a warning in some cases. | Do not use to turn empty scans into PASS. |

## 26. GitHub Actions Advanced Setup: Java/Kotlin Manual Example

The YAML example below illustrates the **checkout → setup JDK → CodeQL init → compile → CodeQL analyze** sequence under an organization's trusted CI policy.

```yaml
# Educational example: pin action SHAs per policy in real deployments.
# Gradle module paths, JDK, branches, and entitlements must be adjusted.
name: CodeQL Java Kotlin Manual
on:
  push:
    branches: [main]
  pull_request:

permissions:
  contents: read
  security-events: write

jobs:
  codeql:
    runs-on: ubuntu-latest
    timeout-minutes: 35
    steps:
      - uses: actions/checkout@v4

      - name: Configure JDK
        uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: "21"

      - name: Initialize CodeQL
        uses: github/codeql-action/init@v4
        with:
          languages: java-kotlin
          build-mode: manual

      - name: Compile all in-scope modules
        run: |
          ./gradlew --no-daemon clean \
            :orders-service:classes \
            :import-worker:classes

      - name: Analyze CodeQL database
        uses: github/codeql-action/analyze@v4
```

### 26.1. Key Notes on the Sample YAML

- The order of `init` **before** build and `analyze` **after** build is critical for manual extraction.
- `github/codeql-action/init@v4`, `analyze@v4` reflect the family used in current docs; in real runs, pin reviewed commit SHAs and check compatibility with runners/GitHub Enterprise.
- `actions/checkout@v4`, `setup-java@v4` also require SHA pinning/upgrade policy in production CI.
- `security-events: write` enables uploading code scanning results when permissions and entitlements allow. On PR forks/organizational restrictions, uploads may be restricted; do not elevate token privileges to bypass.
- **Never grant staging API secrets** to a CodeQL job merely to analyze source.
- If manual build runs on an untrusted PR, build scripts/plugins remain **contributor-controlled code**; run on isolated runners without production secrets.
- JDK 21 is assumed for the example, not mandatory for every project.
- Build tasks must cover Kotlin code to be scanned; inspect outputs and warnings.
- Only one language is used in the example; with a multi-language matrix, manage build modes per language.

### 26.2. When to Use Default Setup?

Default setup enables quick onboarding but may use no-build when Java-only. If the repository adds Kotlin, GitHub Docs note you must adjust/re-enable default setup to switch to autobuild, or use advanced setup. Do not keep the old default and claim coverage remains unchanged.

## 27. GitHub Actions Matrix: Properly Analyzing Multiple Languages

A repository with C++ and Java/Kotlin may need different runners and build commands. Matrix sketch:

```yaml
# Strategy sketch; not a complete/copy-run workflow.
strategy:
  matrix:
    include:
      - language: java-kotlin
        build-mode: manual
        runner: ubuntu-latest
      - language: c-cpp
        build-mode: manual
        runner: ubuntu-latest
      - language: javascript-typescript
        build-mode: none
        runner: ubuntu-latest
```

In a real workflow, `matrix.language` and `matrix.build-mode` are passed to CodeQL `init`, only running the matching build command when needed and placing `analyze` after extraction. When using multiple jobs, set distinct reporting categories/correlations so findings are not mixed up or later uploads do not overwrite earlier results.

### 27.1. Do Not Use the Same Script for Every Language

- Java/Kotlin: Gradle/Maven compile.
- C/C++: CMake/Make/MSBuild per target.
- JS/TS: usually source extraction without compiler build.
- Python/Ruby: usually no build required.
- Swift: may require macOS/Xcode.
- Go: specific extractor/build options apply.

A `mvn package` command cannot replace extracting a TypeScript frontend or a C++ native library in a separate module.

## 28. Inspecting the Database After Creation: Do Not Stop at Exit Code 0

### 28.1. Information to Retain

- CodeQL database path and language metadata.
- CLI version, extractor/query pack, build command, and commit.
- Create/finalize duration, status, and warnings.
- Number of extracted files/compilation units observable from logs/diagnostics.
- Whether critical directories/source paths appear in the DB.
- Whether generated code and dependency paths are appropriate.
- Warnings about missing Kotlin, failed parsers, or incomplete extraction.
- Whether query execution/test corpus succeeds and SARIF output is readable.

### 28.2. Inspection Commands

```bash
# Replace path with the actually created DB.
codeql database info ../codeql-dbs/java-build
codeql database analyze --help
```

CodeQL CLI releases may offer different diagnostic options; use `--help` for your release when detailed output is needed, avoiding hardcoded unverified commands.

### 28.3. Checking Archive/Source

A CodeQL database typically contains a **source archive** for code display and querying; when storing a DB as an artifact, treat it as potentially containing **private source code and secrets**. Never upload full DBs as public artifacts merely for debugging; store minimal reports or archives in repositories with proper access controls/retention.

### 28.4. Positive Control and Negative Control

**Positive control:** a test repository containing a case expected to trigger a CodeQL rule, with that file guaranteed in scope. **Negative control:** equivalent properly fixed code that should not trigger the rule. Both cases distinguish "scanner ran adequately" from "queries/ruleset did not detect because they were unconfigured."

## 29. Extraction Quality: Measure by File/Module Instead of Total Alerts

Primary KPIs should measure **extractor coverage**, not "number of findings":

| Metric | Unit/Evidence | Warning Sign |
|---|---|---|
| Expected source modules | List of services/workers in inventory. | Critical module excluded from build. |
| Extracted primary files | Logs/source archive/DB metadata. | Extracted file count too low. |
| Compilation units observed | Build trace and extractor diagnostics. | C++/Java built in another container. |
| Parser/extraction warnings | Per-language warnings. | Kotlin not processed, unsupported syntax. |
| Dependency resolution | Build logs/manifests. | Missing private libraries causing incomplete models. |
| Generated source coverage | Expected files post-generator/compile. | No-build misses critical code. |
| Build target/variant coverage | Task/target matrix. | Only development flavor compiled. |
| Known positive detection | Fixture with expected finding. | Rule/tracing/DB wrong or incomplete. |
| Known negative behavior | Safe fixture. | FP or overly broad model. |
| Query and SARIF success | Analyzer exit/status, output. | Upload error mistaken for extraction error. |

### 29.1. Coverage Ratio Is Only an Indicator

If a team knows 800 primary source files must be analyzed, yet the DB/logs only show 520 files, the **estimated** coverage ratio is \(520/800=65\%\). You must inspect **which files are missing** rather than just summing numbers, because 5 files containing auth logic can matter far more than 100 generated DTOs.

Do not declare a universal % threshold as a mandatory CodeQL standard. Organizations set gates according to risk objectives combined with **critical-file checks**.

## 30. Error: `No source code was seen during the build`

### 30.1. What Happened?

This message typically indicates the extractor saw no eligible source/compilation to create a DB for the selected language/mode. This is an **extraction/setup failure**, not "0 security issues."

Common causes:

1. Project contains no code in the selected language under the source root.
2. Wrong language selected or build targeted only other modules.
3. Build did not actually compile (cache, incremental, no-op, echo).
4. Build ran outside the instrumented environment (Docker/remote).
5. Unsupported/unrecognized compiler invocation.
6. Source resides outside checkout/root or generated at the wrong time.
7. Dependencies/build failed before the compiler ran.
8. Build script only ran tests/linting without compiling.

### 30.2. Triage Process

```mermaid
flowchart TD
    A["No source code was seen"] --> B["Check CodeQL language + source root"]
    B --> C["Does build command invoke compiler?"]
    C --> D["Are there real compiler logs?"]
    D --> E["Running in instrumented env?"]
    E --> F["Caches / generated sources / deps?"]
    F --> G["Create new DB in clean tmp"]
    G --> H["Read diagnostics + known positive"]
    H --> I{"Extracted coverage sufficient?"}
    I -- "No" --> J["EXTRACTION_FAILED / block gate"]
    I -- "Yes" --> K["Run queries / triage"]
```

**Do not use `--skip-empty` to turn an empty database into a success.** Per the CLI manual, this option may turn an empty DB into a warning instead of a failure; quality gates must still treat it as **NOT_COVERED/EXTRACTION_FAILED**.

## 31. Error: Kotlin Omitted Even Though Java Scan Has Results

Scenario:

```text
repo/
  src/main/java/.../Api.java
  src/main/kotlin/.../AuthGuard.kt
codeql:
  languages: java-kotlin
  build-mode: none
```

**Reasonable conclusion:** Java may have been analyzed, but Kotlin was not properly extracted under this mode. The scan finding no issues in AuthGuard **says nothing about the safety of the Kotlin code**.

### 31.1. How to Fix

1. Confirm Kotlin files actually belong to the build and source sets.
2. Choose `autobuild` or `manual` appropriate for the project.
3. Provision matching JDK/Kotlin Gradle compiler versions.
4. Run compilation inside a CodeQL instrumented environment.
5. Inspect warnings and source archive/DB.
6. Run a known-positive Kotlin corpus if rules support it.
7. Report Kotlin coverage PASS only after all checks pass.

If the corporate build cannot run in the current runner, you may report **KOTLIN_NOT_COVERED** with a remediation plan—never lower the priority of Java findings to compensate.

## 32. Query Packs and SARIF: Separate From Database Errors

After creating the DB, the pipeline has two more steps:

```bash
# Sample docs; replace query pack with one confirmed by your CodeQL bundle.
codeql resolve packs

codeql database analyze ../codeql-dbs/java-build codeql/java-queries \
  --format=sarif-latest \
  --output=../codeql-results/java-results.sarif
```

The command requires the matching query pack to be present and the output directory to exist. With newer CodeQL bundles/CLIs, inspect `codeql database analyze --help`, query suites, and `resolve packs` to use exact specs.

### 32.1. Two Errors Are Not the Same

| Outcome | Error Layer | Action |
|---|---|---|
| Empty or incomplete DB | Extraction/build. | Fix source root/mode/compile/tracing. |
| Query pack fails to resolve | Pack dependency/CLI bundle. | Pin version/pack and verify license. |
| Query timeout/OOM | Analysis resources. | Split jobs/tune memory/threads, inspect expensive queries. |
| Invalid SARIF | Serialization/reporting. | Validate schema, output version. |
| Upload gets `403` | Reporting IAM / API entitlement. | Fix upload token on right job; do not conclude query failed. |
| SARIF has 0 alerts, many warnings | May lack coverage or unsuitable rule/corpus. | Investigate; do not auto-PASS. |

### 32.2. SAST Differs from DAST at the Verification Layer

CodeQL finds **suspicious paths in code**, potentially suggesting sources/sinks/flows; it **does not prove** requests pass a gateway/WAF, tokens/roles are valid, or that specific build is running in production. DAST/API tests like ZAP observe runtime on authorized targets, yet DAST does not automatically see unreached source branches. Both approaches should be **correlated**, never using one tool to dismiss another's findings without evidence.

## 33. Integrating CodeQL Safely into CI/CD

### 33.1. Separate Extraction from Deployment

A CodeQL job typically only needs to:

- Read source/repository, install CLI/extractor/query packs.
- Resolve build dependencies in a sandbox.
- Create the database and run queries.
- Upload SARIF to an approved destination, if entitlement/permissions permit.
- Read results and evaluate the quality gate.

It **does not need** staging API admin accounts, production deploy rights, or infrastructure SSH keys. Never put `STAGING_TOKEN`/production secrets into a source analysis job just to make dependency builds "run easily"; if private packages are required, grant scoped read-only tokens.

### 33.2. Untrusted Pull Requests

Build scripts, plugins, and package lifecycle hooks in a PR can execute unreviewed code. Therefore:

- Do not run PR builds in runners sharing production secrets.
- Set CI token to `contents: read` when sufficient; grant `security-events: write` only to the job actually uploading.
- Pin actions/bundles/images by digest or reviewed SHA per policy.
- Avoid Docker sockets/privileged containers and cross-trust caches.
- Restrict egress and artifact access.
- Do not treat CodeQL databases/source archives as public artifacts.
- Separate upload/reporting credentials from jobs running PR builds when policy requires.

### 33.3. Scan Health Gate

The quality gate should block or mark REVIEW_REQUIRED if:

- Source root is wrong or language is unconfigured.
- Database is empty/incomplete/unfinalized.
- Required modules were not extracted.
- Kotlin was omitted when the project contains Kotlin.
- Build failed or ran only cache no-ops.
- Query pack failed to run or SARIF is invalid.
- Reporting failed yet the dashboard still displays stale results.
- Source revision in the DB differs from the commit being released.

Never use `continue-on-error` or `|| true` to turn tool failures into "0 findings."

## 34. Performance: Slow Extraction Differs from Slow Queries

A scan can consume:

\[
T_{\mathrm{total}}=T_{\mathrm{checkout}}+T_{\mathrm{deps}}+T_{\mathrm{build/extract}}+T_{\mathrm{queries}}+T_{\mathrm{report}}
\]

### 34.1. Measure Each Component

| Component | Common Cause | Optimization Direction |
|---|---|---|
| Dependency restore | Maven/Gradle/NuGet/registries. | Scoped cache/mirror, pin lockfiles, eliminate failing retries. |
| Compile/extract | Many modules, generated code, disabled cache. | Pick necessary build tasks, controlled parallelism. |
| Database import/finalize | Many facts, disk/RAM I/O. | Tune RAM/threads/disk, split language jobs. |
| Query run | Large query packs or complex data flows. | Pick right suite, increase resources, profile expensive queries. |
| SARIF upload | API quotas/network/permissions. | Separate reporting failures from analysis and retry safely. |

### 34.2. Do Not Optimize by Dropping Code from the DB

If build-based extraction takes 20 minutes while `none` takes 3 minutes, measure **critical paths, generated sources, Kotlin/flags, and known-positive recall** before switching. Cutting time by dropping auth-critical code is a tradeoff requiring approval, not a free optimization.

## 35. Case Study: Java Spring + Kotlin Worker + React TypeScript

### 35.1. Hypothetical System

```text
orders-monorepo/
  settings.gradle.kts
  orders-service/
    src/main/java/.../OrderController.java
    src/main/java/.../OrderService.java
  import-worker/
    src/main/kotlin/.../ImportHandler.kt
  web/
    package.json
    tsconfig.json
    src/App.tsx
  generated-schemas/
    ...
```

Goal: run SAST source/taint checks for API + worker and web, then use ZAP/A-B fixtures on staging to supplement runtime within scope.

### 35.2. Wrong Approach

- Run Java/Kotlin in `none`.
- Run TypeScript extraction from `orders-service/`.
- Skip checking database files.
- Run CodeQL queries, see 0 alerts, and close the gate.
- DAST gets 401 auth errors due to expired test tokens yet fails to record coverage.

Result: **Kotlin was not extracted**, TypeScript may lie outside the source root, and DAST never tested protected APIs. This is a **coverage failure**, not proof the system is secure.

### 35.3. Better Approach

1. Pin JDK, Gradle wrapper, CodeQL bundle, and source commit.
2. Java/Kotlin DB: manually compile both `orders-service` and `import-worker`.
3. TypeScript DB: create separately from `web/` or root with explicit paths.
4. Check whether `generated-schemas` affects real code.
5. Record warnings/extracted file counts, use a known-positive corpus.
6. Run query suites, export SARIF, and verify upload success.
7. ZAP/API tests only on staging with valid A/B tokens; scan health tracked independently.
8. Report findings alongside coverage and limitations; if scan breaks, block/review.
9. When fixing code, run positive/negative regressions and re-scan on the new build.

### 35.4. Acceptance Table

| ID | Check | Expected |
|---|---|---|
| C01 | `codeql resolve languages` lists `java-kotlin` and `javascript-typescript`. | PASS |
| C02 | Java/Kotlin manual DB build compiles both modules. | PASS |
| C03 | No warnings about Kotlin omitted due to no-build. | PASS |
| C04 | TypeScript DB includes App.tsx and related sources. | PASS |
| C05 | Generated code policy enforced/documented. | PASS |
| C06 | Known positive/negative queries match corpus. | PASS |
| C07 | Query execution and SARIF schema valid. | PASS |
| C08 | DB build/commit/digest matches release. | PASS |
| C09 | Staging ZAP auth A/B meets required coverage. | PASS or explicit NOT_COVERED |
| C10 | All extraction/scan errors distinguished from 0 alerts. | PASS |

## 36. Practice Exercise A — Choose Build Mode and Explain

For hypothetical repositories:

| Case | Project | Initial Proposal | Question |
|---|---|---|---|
| A01 | Simple Java/Spring Maven | `none` | Are there generated code/dependency inferences to verify? |
| A02 | Java + Kotlin Gradle | `none` | Is Kotlin covered? |
| A03 | C++ CMake with custom macros | `none` | Are compiler flags/headers extracted accurately? |
| A04 | React TypeScript | `manual: npm run build` | Is a build needed to extract TS source? |
| A05 | Python backend | `autobuild` | What does CLI/extractor support; is a compiler needed? |
| A06 | Multi-target .NET solution | `autobuild` | Does it build every project/framework properly? |
| A07 | Go service with test files | Default extractor | Are tests in scope? |
| A08 | iOS Swift app | Default Linux runner | Are toolchain/OS/SDK appropriate? |

### 36.1. Solution Guide

- **A01:** `none` can serve as baseline; measure source/classpath/generated code and query corpus.
- **A02:** switch to build-based `autobuild/manual`; Kotlin is not analyzed in `none` mode of Java/Kotlin.
- **A03:** try manual CMake build/tracing on the right platform and compare output against no-build.
- **A04:** TS usually extracts source without running the frontend bundle build; choose scope/root and test module resolution.
- **A05:** Python usually extracts directly from source; verify CodeQL release and source root.
- **A06:** autobuild may only pick default solution/project; use manual if multi-targets differ.
- **A07:** check `extract_tests` option per version and decide required test coverage.
- **A08:** Swift builds have specific toolchain/OS requirements, needing a supported runner.

Do not grade solely on one rigid answer: **DB evidence and product requirements** decide whether a mode suffices.

## 37. Practice Exercise B — Debug an Empty Database

### 37.1. Problem Statement

A pipeline returns:

```text
gradle :orders-service:classes UP-TO-DATE
No source code was seen during the build
codeql database create: FAILED
CI wrapper exit: 0 (script appended "|| true")
Dashboard: 0 CodeQL alerts
```

### 37.2. Tasks

1. State possible causes related to `UP-TO-DATE` and compiler tracing.
2. Why does `CI wrapper exit: 0` not make the database valid?
3. Propose a clean rebuild command/task inside the CodeQL environment.
4. Point out where `--source-root` must point in the monorepo.
5. If the compiler runs in another Docker container, what architectural change is needed?
6. How to prove the DB contains source after fixing?
7. What positive/negative control test makes sense?
8. What status should the dashboard display when the DB is empty?

### 37.3. Hints

- Remove `|| true` on critical checks; preserve exit codes.
- Initialize CodeQL **before** building and actually compile inside the instrumented environment.
- With Gradle, consider `clean`/`--rerun-tasks`/`--no-build-cache` when needed; only in the CodeQL job and per cost policy.
- Inspect compiler logs, source counts/DB info, and known positives.
- Do not place database output inside `build/` which gets cleaned.
- Record **EXTRACTION_FAILED** or **REQUIRED_COVERAGE_MISSING**, never report "CodeQL PASS."

## 38. Practice Exercise C — Design a Monorepo Pipeline

Assume the organization has:

- `api-service` Java/Spring.
- `worker` Kotlin.
- `web` TypeScript.
- `native-filter` C++.
- Staging API tests with users A/B to verify BOLA.

**Task:** build a table for each language covering: source root, CodeQL build mode, build command, runner/toolchain, expected module count, dependency restoration, scan corpus, resource budget, security boundary, and reporting category.

### 38.1. Sample Solution

| Language | Mode | Command/Runner | Required Evidence |
|---|---|---|---|
| Java/Kotlin | Manual | Pinned Gradle + JDK on isolated Linux runner. | Both Java API and Kotlin worker source/compiled units visible in DB. |
| TypeScript | No-build | Extract `web` using `javascript-typescript`. | TS/TSX files and module resolution verified. |
| C++ | Manual | CMake/compiler matching target platform. | Compilation units, macros, and generated headers match build. |
| Supplementary DAST | Not a CodeQL build mode | ZAP/API tests on staging, A/B fixtures, and scope. | Auth smoke/positive-negative owner checks, no 401 coverage gap. |

**Constraints:** do not use production secrets, do not upload raw source archives publicly, do not call out-of-scope endpoints; if a language is not scanned, report **NOT_COVERED** rather than silently treating it as passed.

## 39. Troubleshooting Matrix — Layer-by-Layer Diagnosis

| Symptom | Layer | First Check | What Not to Do |
|---|---|---|---|
| `codeql` command not found | Tool install/PATH | CLI bundle and runner PATH. | Grant admin token to install from unknown source. |
| Unsupported language identifier | Extractor/version | `codeql resolve languages`. | Switch to another alias without understanding scope. |
| `No source code was seen` | Source/build tracing | Root, compiler invocation, caching, container boundary. | `--skip-empty` then PASS. |
| Kotlin warning on none | Build mode | Switch to `autobuild/manual`. | Claim Kotlin was scanned. |
| Compiler not detected | Toolchain/tracing | Build tool/remote execution/unsupported compiler. | Run build before CodeQL. |
| Missing Java dependencies | Dependency resolution | Maven/Gradle feeds, JDK, proxy. | Disable TLS verification or use prod secrets. |
| Generated code absent | Build steps | Annotation processors/generation tasks. | Exclude all generated code without review. |
| C++ wrong macros | Compiler flags | Target/platform, defines, headers. | Keep `none` and trust zero-warning output. |
| Query pack not found | Analysis config | `resolve packs`, bundle versions. | Use empty query suite then PASS. |
| SARIF upload 403 | Reporting IAM | `security-events` token/entitlement. | Promote CI token to org admin. |
| Runner OOM/disk full | Resources | DB size, build/cache, RAM/threads. | Arbitrarily shrink source scope. |
| DAST 401 | Runtime auth | Token/session/gateway/source. | Use CodeQL results in place of authz testing. |
| Empty CodeQL alerts | Ambiguous | Coverage, corpus, query suite, warnings. | Conclude source is absolutely safe. |

## 40. Checklist Before Marking CodeQL Extraction PASS

| Category | Check Question |
|---|---|
| **Build/revision** | Does source checkout match the exact commit/tag/digest being released? |
| **License/entitlement** | Is CLI/bundle permitted for this repo and use case? |
| **CLI/extractors** | Were `codeql version` and `resolve languages` recorded? |
| **Query packs** | Are compatible versions and expected queries present? |
| **Language inventory** | Are all Java, Kotlin, TS, C++, C#, Go… needing scanning planned? |
| **Build mode** | Was none/autobuild/manual selected per language and actual release? |
| **Kotlin** | Is Java no-build not being used as proof of Kotlin coverage? |
| **Root** | Are `--source-root`, monorepo paths, and source sets accurate? |
| **DB path** | Is the DB in a separate directory, safe from `clean` deletion and unintended overwrite? |
| **Toolchain** | Are JDK/Gradle/Maven/.NET/CMake/Go/Xcode versions appropriate? |
| **Dependencies** | Are private feeds read-only; is dependency/classpath complete? |
| **Build targets** | Were required modules/variants/compilation units built? |
| **Instrumentation** | Did the compiler run under CodeQL without losing trace to remote/containers? |
| **Cache** | Was compilation not skipped by an `UP-TO-DATE` build? |
| **Generated code** | Is include/exclude policy backed by evidence and rationale? |
| **Resources** | Are disk/RAM/CPU/timeouts adequate; no OOM/partial DB? |
| **Warnings** | Are there no critical parser/extractor/unsupported-language warnings? |
| **DB validation** | Did `database info` and source checks confirm data? |
| **Positive control** | Does a known vulnerable fixture produce expected results? |
| **Negative control** | Does a known safe fixture avoid false alerts outside policy? |
| **Query execution** | Did analysis and SARIF complete with the right query packs? |
| **Reporting** | Are SARIF upload/errors separated from extraction and query statuses? |
| **Data security** | Are source archives/reports stored internally only, free of raw secrets/PII? |
| **CI safety** | Do untrusted PRs avoid privileged runners/prod credentials? |
| **Coverage** | Are critical source modules and Kotlin/other languages covered? |
| **Gates** | Are empty DBs/tool failures prevented from becoming "0 findings PASS"? |
| **Remediation** | Are CodeQL findings triaged and supplemented by DAST when appropriate? |
| **Upgrade** | Are corpus/coverage re-run when CLI/bundle/rules/build tool change? |

## 41. Official Sources and Usage

Official GitHub docs useful to consult for your **current CodeQL CLI/Action release**:

| Document | What to Check |
|---|---|
| [Preparing your code for CodeQL analysis](https://docs.github.com/en/code-security/tutorials/customize-code-scanning/prepare-code-for-analysis) | CLI setup, source checkout, language identifiers, database creation, and extraction. |
| [CodeQL CLI — database create](https://docs.github.com/en/code-security/reference/code-scanning/codeql/codeql-cli-manual/database-create) | Syntax for `--language`, `--command`, `--source-root`, `--build-mode`, `--db-cluster`. |
| [CodeQL code scanning for compiled languages](https://docs.github.com/en/code-security/how-tos/find-and-fix-code-vulnerabilities/manage-your-configuration/codeql-for-compiled-languages) | Comparing none/autobuild/manual in GitHub Actions and Kotlin limitations. |
| [Build options and steps for compiled languages](https://docs.github.com/en/code-security/reference/code-scanning/codeql/build-options-for-compiled-languages) | Specific compilers/build systems, Kotlin, Go, C/C++, C#, Swift, and Rust. |
| [Troubleshooting “No source code was seen”](https://docs.github.com/en/code-security/reference/code-scanning/troubleshoot-analysis-errors/no-source-code-seen-during-build) | Source/build/tracing errors and verification steps. |
| [CodeQL CLI Manual](https://docs.github.com/en/code-security/reference/code-scanning/codeql/codeql-cli-manual) | Parameters/commands/diagnostics by release. |

**Version note:** CLI reference docs and GitHub Actions may show different modes due to update timing, Action/default setup context, and CLI support. **Only lock down configuration after checking the actual installed version and running a PoC**; do not treat a sample YAML in this lesson as a tested production config.

## 42. Summary

**Preparing extraction is the foundation of SAST with CodeQL.** Even an accurate query can miss vulnerabilities if the database lacks modules, fails to observe the compiler, fails to resolve dependencies, or uses the wrong build mode. Start with an **inventory of languages, source root, build targets, CodeQL bundle, runner, and dependency toolchain**, then pick `none`, `autobuild`, or `manual` according to **the specific language and release**.

Three key takeaways: **(1)** Java can use no-build in suitable contexts, but **Kotlin requires a build** to be analyzed; **(2)** compiled source must lie inside the extraction/tracing path observed by CodeQL, especially when using Docker, remote builds, and caching; **(3)** `database created`, `query success`, `SARIF uploaded`, and **sufficient coverage** are four distinct conclusions.

In the **DEVSECOPS_SAST_DAST** module, use **CodeQL** to analyze structure and data flow in source, combine with **Semgrep** for fast SAST rule feedback, and **OWASP ZAP/API tests** to observe runtime, authentication, and authorization. Before closing a finding or turning a gate green, you must have **evidence that the database covers critical code, known-positive/negative tests, addressed extraction warnings, properly linked builds, and scanner failures not mistaken for "no vulnerabilities."**
