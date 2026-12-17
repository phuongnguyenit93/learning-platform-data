# Preparing Source Code, Build Dependencies, and Compilation Tools for Scanners

A SAST run is only trustworthy when the scanner actually **reads the exact code to be inspected and understands enough context to apply security rules**. A scan command exiting cleanly does not prove that: the pipeline might check out the wrong commit, skip submodules, use the wrong compiler version, fail to download private dependencies, or extract only a subset of modules.

Within the **SAST Setup** section of the DevSecOps SAST/DAST module, this lesson covers preparing **source code**, **build dependencies**, **compilation toolchains**, and the **scanner environment**. You will see why Semgrep can often scan source directly, whereas CodeQL analysis modes or compiler-coupled tools may require an appropriate build/extraction step. This preparation helps you read reports accurately, verify false positives, and embed checks into CI/CD; DAST with OWASP ZAP will continue testing the behavior of the deployed application at another stage.

After this lesson, you will be able to:

- List the prerequisites for a SAST run to have complete, reproducible inputs tied to the exact revision.
- Distinguish scanners that only need source syntax from scanners requiring dependencies, type info, code databases, or builds.
- Prepare Git checkouts, submodules, generated code, lockfiles, and private package registries for scanning.
- Identify JDK, Maven/Gradle, Node.js, Python, .NET SDK, Go, and C/C++ toolchains matching the project's stack.
- Generate and inspect Semgrep and CodeQL reports at a workflow level; recognize when report generation succeeds while under-analyzing code.
- Design least-privilege CI runners that avoid secret exposure and separate setup errors from security results.

## 1. What Does "SAST-Ready" Mean?

Imagine a pipeline printing:

```text
Checkout: OK
Install dependencies: OK
Security scan: OK
Findings: 0
```

This output can still misrepresent coverage if checkout only fetched the frontend, the Java service failed to compile, or the scanner skipped code due to parser errors. A **zero-finding** status only applies to the code, rules, and analysis capabilities **that actually executed successfully**.

A qualified SAST run needs four input groups:

| Input group | Mandatory questions | Evidence to retain |
| --- | --- | --- |
| **Source snapshot** | Is the scanner looking at the exact repository, commit, branch/PR head, modules, and generated code? | Commit SHA, source root, file inventory, submodule revisions |
| **Dependencies** | Are the libraries and metadata needed for parsing/type resolution/build at the exact versions? | Manifests/lockfiles, dependency resolution logs, checksum/cache keys if used |
| **Toolchain** | Are the language, SDK, compiler, build tool, and profile compatible? | Compiler/SDK versions, build command, build profile, exit code |
| **Scanner & rules** | Does the tool support the language/framework and run the right rules/query packs on that source? | Scanner version, rule/query versions, warnings, analyzed files, report |

These items are **not the same as DAST requirements**. DAST requires a running application on an authorized host, HTTP endpoints, and test accounts if needed. SAST can analyze before deployment; however, the source analysis step may still have to execute a build to collect sufficient semantic information.

### Input and Output Diagram

```mermaid
flowchart TD
    A["Exact repository + revision"] --> B["Full checkout of modules to scan"]
    B --> C["Manifest / lockfile / submodule / generated code"]
    C --> D["SDK + compiler + build tool"]
    D --> E{"Does scanner need build?"}
    E -- "No, parser/rules suffice" --> F["Scan source"]
    E -- "Yes" --> G["Controlled build/extraction"]
    G --> H["Database / AST / IR / type info"]
    F --> I["Apply rules and generate findings"]
    H --> I
    I --> J["Verify coverage + warnings + report"]
```

Not every tool traverses every node. For instance, a syntactic pattern scanner may need only code and a parser; an interprocedural analyzer may need type info, classpath, or a build graph; a bytecode scanner needs compiled artifacts. **Identify the requirements of your exact tool, language, and mode** before configuring the environment.

## 2. Understanding Three Input Preparation Patterns for SAST

### 2.1. Direct Source Scanning

Source scanners typically read files in supported languages and apply rules over syntax or data-flow models. With **Semgrep**, many rules can run right after source checkout without standing up the entire application or supplying a database connection.

Example:

```bash
semgrep scan --config auto --json --output semgrep-report.json .
```

This is an illustrative starter command. Check logs for scanned file count, languages, executed rules, skipped files, and parser errors. Some advanced features, rules, or product editions carry additional requirements; do not infer from a simple command that Semgrep supports every analysis type without project context.

### 2.2. Scanning Requiring Types, Dependencies, or Builds

A call like `service.execute(value)` can point to multiple implementations. To trace interprocedural data flows, a scanner may need to know:

- The actual type of `service` and which method is invoked.
- Annotations, symbols, classpath, and library declarations.
- Framework models or calls wired through dependency injection.
- Outcomes of code generation, compilation, macros, or build profiles.
- Relationships among controllers, services, repositories, and libraries.

**CodeQL** extracts code into a queryable database. How databases are created and what builds are required vary by language and extraction mode. For compiled languages such as Java, C/C++, or C#, certain modes may need a build so the extractor observes full compilation units. For Python and some other languages, source can be extracted without a Java-style compiler.

An emitted `codeql.sarif` file does not prove the database contains every required module; you must inspect the extraction step as well.

### 2.3. Scanning from Bytecode or Artifacts

Some tools analyze `.class`, `.jar`, .NET IL, or other artifacts instead of reading source code alone. For this category, a **build of the exact revision** is a critical input:

- Use the exact JDK/SDK version and build arguments.
- Build the right modules and build variants.
- Do not accidentally pick up stale artifacts from cache or a prior release.
- Retain source-to-artifact mapping metadata if the tool needs to map findings back to files/lines.

Bytecode scanning **does not automatically guarantee** catching more bugs; some source and framework context can be harder to recover after compilation. Nor should bytecode scanning be treated as a default feature of Semgrep or CodeQL simply because both are SAST tools.

## 3. Preparing Source Code: Exact Revision, Exact Scope

### 3.1. Identifying the Snapshot Before Scanning

For a pull request, record at least:

| Attribute | Example | Why it matters |
| --- | --- | --- |
| Repository | `commerce-platform` | Prevents scanning the wrong checkout |
| Commit SHA | `abc123…` | Pinpoints exact analyzed code |
| PR head / merge commit | Specific head or CI-created merge commit | Avoids confusing base results with post-change code |
| Source root | `services/order-api` or `.` | Shows what part the scanner looks at |
| Module/target | `api`, `shared`, `worker` | Reconciles covered services |
| Rule/tool version | Specific scanner and rule versions | Compares results under matching conditions |
| Build variant | `staging`, `release`, appropriate profile | Generated code and compile flags may differ |

Git commands to read current checkout details:

```bash
git rev-parse HEAD
git status --short
git submodule status
```

`git status --short` reveals uncommitted or modified files in the workspace; `git submodule status` helps when the project uses submodules. In CI, start from an isolated workspace to prevent unintended changes from causing the scanner to analyze something **different** from the reported commit.

**Never rely on branch name alone as the primary identifier**: branches receive new commits or force-pushes. Reports should be tied to the exact commit SHA of the run.

### 3.2. Selecting Sources to Include

An illustrative monorepo:

```text
commerce/
├── services/
│   ├── order-api/           # Java / Maven
│   ├── notification/        # TypeScript / Node.js
│   └── reporting/           # Python
├── packages/shared/         # Shared code
├── infra/                   # Deployment config, IaC
├── generated/               # Code generated from schemas/tools
├── docs/
└── security/
    └── rules/               # Internal rules
```

If you only check out `services/order-api` while rules need to reference `packages/shared`, data paths through the library may not be analyzed completely. Conversely, feeding build output and vendor directories into a source scanner can cause noise or bloat scan times.

Establish an **inventory** of code to scan: product modules, shared libraries, generated code, and excluded directories with clear justifications.

### 3.3. Easily Missed Sources

- **Git submodules:** checking out the main repo does not always guarantee submodules are fully fetched; check submodule revisions.
- **Git LFS:** some files may appear only as pointers if the runner does not pull LFS objects. Verify whether they are needed code/binary inputs or out-of-scope large assets.
- **Sparse checkout:** only part of the tree may exist on disk; ensure source roots are not missing modules.
- **Generated code:** e.g., Java annotation processors, OpenAPI clients, protobuf, ORM generated classes. If the scanner needs generated code to resolve types/call graphs, run a compatible generation step.
- **Templates / embedded languages:** a UI file may contain HTML, JavaScript, SQL templates, or embedded code; the scanner must support that syntax.
- **Monorepo with multiple build roots:** each service builds from its own directory; scanning at root does not mean each extractor is configured properly.

### 3.4. When Is Generated Code Needed?

Suppose a service calls `PaymentClient` generated from OpenAPI. If this class is generated before build and is absent from checkout, compilers or extractors may report missing symbols. There are two options depending on your goal:

1. **Generate code before analysis** using the project's exact generator/version and include it within the needed scope.
2. **Use dependency/built-artifact info** if the tool supports it and preserves required type/relation resolution.

You do not always need to report findings on every line of generated code; sometimes generated code is only needed to resolve symbols. However, excluding generated code from reporting and removing it from **analysis context** are two distinct choices with different impacts on coverage.

## 4. Preparing Dependencies and Lockfiles

Builds and some analyzers need to resolve both **direct and transitive dependencies** accurately. If a module relies on unavailable libraries, extractors can lose type info, classpath, or fail to build.

### 4.1. Distinguishing Manifests, Lockfiles, and Artifacts

| Ecosystem | Common manifest | Version lock or resolved source info | Build/package tool |
| --- | --- | --- | --- |
| Java / Maven | `pom.xml` | Dependency resolution, effective POM; internal locking/control mechanisms may be used | Maven / Maven Wrapper |
| Java / Gradle | `build.gradle` or `build.gradle.kts` | Gradle dependency locking or catalogs by design | Gradle / Gradle Wrapper |
| Node.js | `package.json` | `package-lock.json`, `pnpm-lock.yaml`, `yarn.lock` | npm, pnpm, Yarn |
| Python | `pyproject.toml` or `requirements.txt` | Lockfile via Poetry/uv/Pipenv or project-pinned requirements | pip, Poetry, uv… |
| .NET | `.csproj`, `.sln`, `Directory.Packages.props` | `packages.lock.json` if lock mode is used | .NET SDK / NuGet |
| Go | `go.mod` | `go.sum` verifies checksums; module graph/dependencies managed by Go | `go` toolchain |
| C/C++ | CMake, Makefile, Meson… | Package lock/conan/vcpkg manifest depending on system | compiler, linker, build generator |

**Not every ecosystem has a mandatory lockfile like `package-lock.json`**. For instance, `go.sum` records checksums of used modules rather than acting as an npm-style complete version lock. With Maven, dependency control typically relies on declared versions, BOMs, repository policies, and dependency graph reproducibility; do not assume `pom.xml` automatically locks every snapshot or version range.

The goal is to **resolve the exact dependency set expected for the build** and retain a trace of what was actually used.

### 4.2. Why Do Missing Dependencies Affect SAST?

Suppose:

```java
import com.example.security.Sanitizer;

String result = Sanitizer.clean(rawInput);
database.execute(result);
```

If the scanner cannot see the definition or model of `Sanitizer.clean`, the tool might:

- Treat `clean` as a black box and preserve taint flow → potentially more alerts than reality.
- Treat the call as unknown and drop data flow → missed bugs.
- Fail to compile/extract the module.
- Report only at the sink without evidence paths for triage.

This is why **successfully scanning a few files** is insufficient when libraries required for semantic analysis are unresolved.

### 4.3. Installing Dependencies Reproducibly

Example for Node.js using npm with a compatible lockfile:

```bash
node --version
npm --version
npm ci
```

`npm ci` installs the dependency tree from the lockfile and is generally more appropriate for CI than updating the lockfile arbitrarily during each scan. If the project uses pnpm/Yarn, apply the corresponding lockfile-driven install mechanism—do not mix package managers.

Example for Java/Maven:

```bash
java -version
./mvnw --version
./mvnw -B -DskipTests compile
```

`./mvnw` only exists when the project includes the Maven Wrapper and the runner uses a compatible shell. On Windows, the wrapper command may be `mvnw.cmd`; projects without a wrapper need a version-controlled Maven installation. The `compile` step illustrates checking the compiler/dependencies; depending on the analysis, another profile or build command may be required.

**Build reproducibility** also depends on plugins, repositories, environment variables, toolchains, package checksums, and network. Having a lockfile while using uncontrolled "latest" plugins or artifacts can still introduce variance.

### 4.4. Private Dependencies: Granting Read Access at the Right Step

If packages live in a private registry, the scanner/build may need a token to fetch them. Credentials should:

- Have **read** permission only on necessary repositories/packages.
- Have a short TTL or be issued via workload identity/secret manager.
- Be injected only into the trusted step that actually fetches dependencies.
- Never appear in source, logged command lines, SARIF, public caches, or artifacts.
- Be revoked/rotated when unused; never commit credentials into config files.

**Do not inject secrets into jobs running untrusted PR code from forks** if PR code/scripts could read those secrets. Isolate trusted jobs/runners and follow your CI platform's permission model.

### 4.5. SAST and SCA Have Different Purposes

Downloading dependencies so SAST understands types/call graphs is not the same as scanning dependencies for CVEs. **SCA** inspects third-party components; run it separately against manifests, lockfiles, SBOMs, or suitable artifacts. The two reports complement each other: SAST finds buggy patterns/flows in code, while SCA identifies dependency versions with known advisories.

## 5. Preparing Compilers, SDKs, and Build Tools

When a scanner needs type analysis or observes compile commands, the toolchain environment becomes part of the evidence.

### 5.1. Matching the Toolchain to the Project

| Language | Common tools to check | Details that must match | Typical setup failures |
| --- | --- | --- | --- |
| **Java/Kotlin** | JDK, Maven/Gradle, wrappers, annotation processors | Java language level, JDK, Gradle/Maven plugins, build profile | JDK older than required, unresolved dependencies, uncompiled modules |
| **TypeScript/JavaScript** | Node.js, npm/pnpm/Yarn, TypeScript compiler, bundler | Node runtime, package manager, lockfile, `tsconfig` | Missing types, wrong package manager, generated types not yet generated |
| **Python** | Python interpreter, virtual env, dependency manager | Python version, optional extras, import roots | Parser lacks new syntax support, unresolved imports, missing dependencies when needed by tool |
| **C#/.NET** | .NET SDK, MSBuild, NuGet | Target framework, SDK version, solution/project selection | Restore failures, mismatched target framework, solution missing projects |
| **Go** | Go toolchain, modules, tags | Go version, build tags, `go.mod`, platform target | Build tags exclude files, dependencies not downloaded |
| **C/C++** | gcc/clang/MSVC, CMake/Make/Ninja, headers | Compiler flags, include paths, macros, target platform | Missing includes, wrong macros, missing compilation database/compile commands |
| **Swift/Objective-C** | Xcode/Clang, matching SDKs and targets | Platform SDK, build scheme/configuration | Missing SDK or scheme lacks target needing analysis |

You do not necessarily need to install **every toolchain** for every scanner. A source pattern checker might not use a JDK even for Java source; a build-based extractor may require the exact JDK and Maven/Gradle.

### 5.2. Versions and Compiler Flags Can Alter Analyzed Code

For example, Java using pattern matching or newer syntax may not parse/compile under an older JDK. In C/C++, preprocessor macros and include paths decide which code branches appear in compilation units. In Go, build tags control which files enter the build. In C#, target frameworks affect APIs and selected projects.

Therefore, record:

- Compiler/SDK versions and the path to the toolchain chosen by CI.
- Build command, environment variables, and target/platform if relevant.
- List of compiled modules and configs/profiles.
- Pre-compile source generation steps.
- Resolved dependency/plugin versions.
- Exit codes and error logs; avoid treating just the tail of output as the whole evidence.

### 5.3. Basic Toolchain Checks

Use the following commands only in environments appropriate for the project:

```bash
java -version
mvn --version
node --version
python --version
dotnet --info
go version
clang --version
```

**Do not run all of them.** Pick what applies. For Java, both Java runtime and Java compiler must satisfy project requirements; `java -version` alone does not confirm `javac` or the build tool is ready.

On Windows machines, shells and executable names differ from Linux/macOS. In CI, specify the runner image/OS explicitly so others can reproduce the environment.

## 6. Choosing Build Modes by Scanner Capability

A practical approach is dividing the SAST pipeline into tiers:

| Tier | Primary input | When to use | What to verify |
| --- | --- | --- | --- |
| **Source-only** | Source checkout, compatible rule pack and parser | Fast syntax/pattern checks on PRs | Rules, skipped files, parser errors |
| **Source + dependency/type context** | Source plus dependencies and config info | When rules need classpath/type resolution or cross-file flows | Dependency resolution, import/module coverage |
| **Build-integrated extraction** | Source, compiler, build command, generated code | When extractor must observe compilation | Compilation units/module count, build exit, extractor logs |
| **Artifact/bytecode scan** | `.jar`/`.class`, .NET assemblies, or supported binaries | When analyzing packaged output or lacking full source | Artifact digest, source mapping, target platform |

Choose the tier according to **actual tool support**; do not assume a higher tier always yields better results for every bug class. A source-specific rule can understand frameworks better than a bytecode-only tool, whereas bytecode analysis can see generated code omitted by source scans.

### 6.1. A Successful Build Is Insufficient If the Extractor Misses Modules

Suppose CI successfully builds a Java application in `services/order-api`, but the CodeQL database was created while the runner's working directory was `services/notification`. The report may be syntactically valid yet completely unrelated to the service under inspection.

When reading logs, verify:

1. Database source root.
2. Build command actually executed/observed by the scanner.
3. Modules or source files processed by the extractor.
4. Parse/extraction warnings and missing-dependency errors.
5. Executed query pack and finding count.
6. Commit SHA and build profile that produced the input.

**Never infer from SARIF existence that every file entered the database.**

## 7. Java Hands-On Example: Preparing a Build for CodeQL

Suppose a Java API service has this layout:

```text
orders-api/
├── pom.xml
├── mvnw
├── .mvn/
│   └── wrapper/
├── src/
│   ├── main/java/
│   │   └── example/orders/
│   │       ├── OrderController.java
│   │       ├── OrderService.java
│   │       └── OrderRepository.java
│   └── test/java/
└── target/              # Build output, usually uncommitted
```

The service handles `GET /api/orders/{id}`. The scanner wants to trace data paths from URL parameters through controller/service to JDBC queries in the repository. Deep analysis may require resolving classes, annotations, and framework dependencies.

### Step 1. Verify Checkout and Environment

```bash
git rev-parse HEAD
java -version
./mvnw --version
```

Check whether the project maintains a Maven Wrapper, a compatible JDK, and whether the environment can resolve dependencies.

### Step 2. Diagnostic Standalone Build Check (When Needed)

```bash
./mvnw -B -DskipTests compile
```

If this step fails, read the logs instead of ignoring them. For example:

```text
error: release version 21 not supported
```

This error appears when the active compiler/JDK does not meet the project's release target. The fix is selecting the right toolchain, not arbitrarily downgrading `source/target` just to make the scanner run.

**Note:** Some CodeQL workflows must observe **the build command running while the database is created**. Building once in a separate step and not rebuilding during extraction can leave the database empty in manual build mode. The build check here is purely diagnostic; official database creation depends on the selected mode.

### Step 3. Create the CodeQL Database with an Appropriate Build Command

CLI example for an environment with CodeQL CLI, JDK, and Maven installed:

```bash
codeql database create ./codeql-db --language=java-kotlin --source-root=. --command="./mvnw -B -DskipTests compile"
```

This example shows how to supply a build command for **a build-based extraction mode**. Depending on CodeQL version and language, different build modes exist; verify supported flags and modes in your actual CLI. On Windows PowerShell, `mvnw.cmd` and corresponding quoting syntax may be required.

For multi-module projects, the command must invoke the right parent build and profiles needing inspection. If the build only compiles module A, the scanner cannot claim to have analyzed module B merely because they share a repository.

### Step 4. Run Queries and Export Report

```bash
codeql database analyze ./codeql-db codeql/java-queries --format=sarif-latest --output=codeql-results.sarif
```

The query pack and version must match the CodeQL environment. SARIF reports allow review tools to display findings by file/line and can contain code flows when supported by the query.

After running, verify **the database was built from the right code**, build/extractor did not drop modules, the query pack ran, and no errors reduced coverage. Do not treat zero findings as a guarantee that the system is secure.

### Step 5. Handling a Finding with a Data Path

Suppose the report highlights a path:

```text
HTTP route param: orderId
    -> OrderController.getOrder()
    -> OrderService.find()
    -> OrderRepository.query()
    -> Statement.executeQuery(sql)
```

Open the code at the exact revision, verify `orderId` actually originates from the request, check whether SQL is concatenated and whether parameterized queries are used, and inspect user authorization. If a vulnerability is confirmed, fix the code, add regression tests, and re-run SAST.

On an authorized staging environment, DAST/API testing can be added to verify deployed behavior. This is a **distinct** step from preparing the compiler/CodeQL database.

## 8. TypeScript and Python Examples: Do Not Assume Java-Style Builds

### TypeScript

```text
web/
├── package.json
├── package-lock.json
├── tsconfig.json
├── src/
│   ├── api.ts
│   └── components/
└── generated/
```

A common workflow might be:

```bash
node --version
npm --version
npm ci
npx tsc --noEmit
semgrep scan --config auto --json --output semgrep-web.json src/
```

`npx tsc --noEmit` here is a **type-checking verification step** if the project uses the TypeScript compiler, not a mandatory prerequisite for a Semgrep source scan. With Vite/Next.js/monorepos, build/typecheck may use project scripts rather than calling `tsc` directly. Inspect generated code and excluded directories.

### Python

```text
reporting/
├── pyproject.toml
├── src/reporting/
│   ├── api.py
│   └── repository.py
└── tests/
```

Python does not use a Java-like compiler for source scanning. The parser must support the project's Python syntax; if the scanner needs to resolve imports or run helper tools, an environment with pinned dependencies can be helpful.

Semgrep source example:

```bash
semgrep scan --config auto --json --output semgrep-python.json src/
```

If using CodeQL CLI to extract Python, a basic example:

```bash
codeql database create ./codeql-python-db --language=python --source-root=.
codeql database analyze ./codeql-python-db codeql/python-queries --format=sarif-latest --output=python-results.sarif
```

Do not assume Python lacks build scripts or native extensions; a Python app can still have generated code, native dependencies, packaging, and setup steps to verify. Only **the toolchain type and extraction requirements differ from Java**.

## 9. Special Notes for C/C++ and Conditional Compilation

C/C++ depends heavily on exact compilation commands: include paths, preprocessor defines, standard version, target architecture, and built files. The same source can yield different code branches between Linux and Windows.

Example:

```cpp
#ifdef ENABLE_ADMIN_API
void registerAdminRoutes();
#endif
```

If the build profile used during scanning does not define `ENABLE_ADMIN_API` while production enables it, the scanner may miss the actual code paths. Tools utilizing a **compilation database** like `compile_commands.json` can rely on it for exact compiler commands per translation unit; not every SAST tool supports or requires this format.

For example, CMake can produce a compilation database for supported generators:

```bash
cmake -S . -B build -DCMAKE_EXPORT_COMPILE_COMMANDS=ON
```

This command only illustrates generating build metadata; inspect the actual file, compiler, target, and generator before feeding it to an analyzer. For MSVC or generators not supporting this export, use toolchain-appropriate approaches. Never assume the generated file contains every product variant/target.

### Multi-Platform Builds

If the product ships multiple binaries, create a matrix:

| Target | Compiler/SDK | Configuration | Analysis scope |
| --- | --- | --- | --- |
| Linux x86_64 | Clang or GCC matching real build | Linux macros, feature flags | Linux modules |
| Windows x64 | MSVC/clang-cl per project | Windows macros, Windows SDK | Windows modules |
| Embedded/ARM | Device cross-compiler | Hardware and feature flags | Device firmware/software |

Scanning one variant **does not automatically represent** all remaining variants.

## 10. Designing a Secure and Reproducible CI Environment

Build/extraction sometimes **executes scripts from the repository or packages**. Thus SAST jobs, despite performing static analysis, must still run in a least-privilege environment.

### 10.1. Minimum Runner Configuration

- Choose a runner/container image with matching, version-managed toolchains.
- Use an isolated workspace per job; avoid reusing unverified files from an older run.
- Grant repository read access and report write access where needed; add SARIF upload permissions only if the workflow requires them.
- Pass private registry secrets only to the trusted step fetching dependencies, not the entire job unnecessarily.
- Isolate jobs executing untrusted PR code; restrict network egress and access to sensitive internal infrastructure.
- Bound timeouts, CPU/memory/storage; watch for out-of-resource errors causing incomplete analysis.
- Protect logs, caches, artifacts, and user data; never print tokens or credentials.
- Version-control tool/rule versions and store metadata for reproducibility.

### 10.2. Recommended Pipeline Order

```mermaid
flowchart TD
    A["Checkout exact commit + modules"] --> B["Verify inventory / toolchain"]
    B --> C["Restore dependencies with least privilege"]
    C --> D["Generate source / compile if scanner needs it"]
    D --> E["SAST: parse / extract / rules"]
    E --> F{"Setup / extraction errors?"}
    F -- "Yes" --> G["Report incomplete scan, fix env or rerun"]
    F -- "No" --> H["Export report + coverage metadata"]
    H --> I["Triage, fix code, and regression test"]
    I --> J["Staging DAST when behavioral verification needed"]
```

When CodeQL is in manual build mode, place the build command **inside the database extraction step itself** instead of compiling beforehand and expecting extraction from output. When a scanner scans source directly, skipping the build can save cost and reduce exposure to third-party script execution.

### 10.3. Policy Pseudocode

```yaml
# Logical illustration, not runnable workflow syntax for a specific CI.
sast_pipeline:
  checkout:
    revision: pull_request_head_sha
    include_submodules: when_required
    verify_source_inventory: true

  environment:
    runner_image: pinned_and_trusted
    toolchain: matches_project
    network: required_registries_only
    credentials: read_only_short_lived

  dependencies:
    use_lockfiles_when_available: true
    fail_on_resolution_error: true
    generate_source_if_required: true

  analysis:
    select_scanner_mode: source_or_build_integrated
    analyze_all_expected_modules: true
    fail_on_extraction_failure: true
    record_rule_and_tool_versions: true

  report:
    save: [findings, scanner_errors, analyzed_file_inventory]
    redact_secrets: true
    attach_commit_and_build_metadata: true
```

The keys above express **control intent**, not valid configuration formats for GitHub Actions, GitLab CI, Jenkins, Semgrep, or CodeQL. During implementation, translate them into platform-supported syntax and verify actual runner policies and permissions.

## 11. Recognizing Environment Preparation Errors and How to Handle Them

Do not turn setup failures into "0 vulnerabilities." This table helps identify root causes before triaging findings.

| Symptom | Causes to inspect | Resolution |
| --- | --- | --- |
| Scan reports 0 findings and scanned very few files | Wrong source root, overly broad exclude/ignore, checkout missing modules | Reconcile inventory and scanned-files log; fix scope |
| `Parser error` on new syntax | Scanner/parser does not support language version | Choose compatible scanner version/rules; document gap if unsupported |
| `Unsupported class file major version` or release target error | JDK/toolchain differs from project requirement | Select matching JDK and compiler target |
| Maven/Gradle fails to resolve dependencies | Unreachable registry, missing credentials, wrong repository version | Check manifest, registry, read permissions, and network; never expose tokens |
| TypeScript reports missing types/modules | Dependencies not installed, mismatched lockfile, generated types missing | Install from lockfile, run required generation step |
| CodeQL database exists but misses a service | Build command compiled only one module, wrong source root, or extractor error | Inspect database/extractor logs, expand build targets, and rescan |
| Scanner fails to resolve interprocedural calls | Missing types/classpath, framework models, dependencies, or engine limits | Provide required context; evaluate rules and analysis limits |
| Results differ sharply between local and CI | Toolchain/rules/cache/commit/build flags differ | Pin versions, log metadata, verify source snapshot |
| A finding "vanishes" after config change | File excluded, rule disabled, build profile dropped module | Verify actual code fix and compare coverage before/after |
| Build stage times out / runs out of RAM | Under-provisioned runner or hung build script | Adjust resources/limits and rerun; report incomplete |
| SAST job requests cloud admin | Overly broad permissions or misconfigured dependencies | Identify exact required operations, grant least privilege to the right step |
| Build output is stale despite new source | Bad cache key, required module not rebuilt | Verify artifact digest, cache key, and invalidation flow |

### 11.1. "Build Failed" and "Finding Detected" Must Be Two Separate States

Consider a job status:

```text
[setup] checkout commit 8a7c... OK
[deps] resolve private registry FAILED
[extractor] 0 Java compilation units observed
[scan] 0 findings
```

The accurate conclusion is **Java analysis did not complete**; never report "no Java vulnerabilities." The pipeline should fail or flag incomplete along with the cause and coverage gap.

Conversely:

```text
[setup] checkout commit 8a7c... OK
[deps] dependencies resolved
[extractor] expected modules observed
[scan] completed with 4 findings
```

Once setup is valid, there is a basis to triage the four findings. **Finding count does not tell you which bugs are real**; inspect rules, source→sink paths, and impact conditions.

### 11.2. Why Can Uncompiled Code Still Produce Findings?

A source-only SAST scanner can read files with valid enough syntax to apply certain rules, even if the application fails to build due to missing libraries in another module. These results **remain valuable within the analyzed rules/files**, but cannot be interpreted as a complete analysis of call paths, types, and failing modules.

When reviewing, distinguish:

- **Analyzed with evidence:** completed files/rules.
- **Unanalyzed:** excluded files, parser/build errors, or missing modules.
- **Assumption-dependent:** types, sanitizers, and unverified interprocedural paths.

## 12. Checking Input Quality Before Blocking Merges

A mature pipeline typically saves **two types of outputs**:

1. **Security findings:** which dangerous data paths or patterns exist, severity/rule, triage status.
2. **Analysis health/coverage:** did the run analyze the right commit, modules, rules, dependencies, and build targets; did the scanner emit warnings or technical errors?

### 12.1. Technical PASS Conditions

| Condition | Example evidence | If unmet |
| --- | --- | --- |
| Exact source revision | Commit SHA matches PR/release | Rescan the exact commit |
| Complete module list | Scanner/extractor logs match inventory | Add modules or document missing scope |
| Compatible toolchain | Valid JDK/Node/.NET version and build command | Fix runner/toolchain |
| Dependencies resolved | Build/extraction logs show no missing-package errors | Restore exact dependency versions |
| Scanner/rules actually ran | Scan completed, clear ruleset and parser warnings | Diagnose rules/parser/scanner |
| Report matches revision | SARIF/JSON carries run metadata | Regenerate report for exact version |
| Secrets protected | Logs/artifacts contain no credentials | Revoke/remediate if exposed |
| Scope limitations disclosed | List of modules/exclusions/known gaps | Do not claim conclusions beyond coverage |

Only when **analysis health** is sound should the team interpret findings to block merges per policy. Confirmed findings in a successfully scanned portion may still need immediate action even if another scanner section errored; preserve both signals.

### 12.2. Standardizing Scan Run Metadata

Illustrative self-describing metadata report:

```yaml
# Example logging format, not a Semgrep/CodeQL schema.
scan_run:
  repository: commerce-platform
  commit_sha: "8a7c...example"
  scanner: CodeQL
  scanner_version: "record-actual-version"
  language: java-kotlin
  source_root: services/order-api
  build_tool: maven-wrapper
  build_command: "./mvnw -B -DskipTests compile"
  expected_modules: [order-api, shared]
  observed_modules: [order-api, shared]
  dependencies_resolved: true
  extraction_errors: 0
  rule_pack: "record-actual-pack-and-version"
  report: codeql-results.sarif
  analysis_status: completed
```

This is a **hypothetical** structure illustrating what information to record; real values must come from the pipeline. Specifically, `observed_modules` must be derived from scanner logs/artifacts, never blindly copied from `expected_modules`.

## 13. Case Studies: Tracing a Scanner That Finds Nothing

### Scenario A: Scanner Succeeds While Skipping the Java Module

A monorepo has `orders-api` (Java), `web` (TypeScript), and `notifications` (Node). CI runs Semgrep only on `web/src`, gets 0 findings, and the dashboard says "Repo is clean."

**Analysis:** The actual scope was frontend only. Reconcile against the inventory, add scans for remaining modules with matching rules/languages, and log per-module coverage separately. Never extrapolate 0 frontend findings to backend status.

### Scenario B: Java Compiler Error Causes Incomplete CodeQL Extraction

The project requires JDK 21 while the runner uses JDK 17; the build reports unsupported source/release target. The scanner database is incomplete.

**Analysis:** Fix the toolchain per build requirements; ensure the build command is observed by the scanner in the selected extraction mode; rerun and verify compilation units/modules. Do not turn CI green just because an empty SARIF exists.

### Scenario C: Missing Private Registry Token

An internal dependency fails to download in an external contributor's PR. An operator proposes injecting production secrets into all PRs.

**Analysis:** Never expose sensitive secrets to untrusted PR code. Identify which source scans can run without dependencies, and design a separate trusted job if full build/extraction is needed using short-lived, read-only, protected tokens. Document unanalyzed portions clearly for unprivileged PRs.

### Scenario D: Generated Code Missing on the Runner

Local developer builds succeed because protobuf clients were already generated, whereas CI scans a clean checkout without running the generation step; the scanner reports missing types.

**Analysis:** Add the code generation step with exact generator/version and verify output, or provide corresponding artifacts/dependencies. Verify the module consuming generated code is fully extracted by the analyzer.

### Scenario E: Finding Count Changes After Node.js Upgrade

Source did not change, yet the runner upgraded Node.js, package manager, and rule pack; the new report adds alerts.

**Analysis:** This could result from altered dependency trees, parsers, rules, or generated source. Compare before/after metadata, build lockfiles, tool versions, exclusions, and reports; do not assume every finding is a "new vulnerability introduced by the current commit."

### Scenario F: Scanner Sees Sink Without Recognizing Sanitizer

Code uses `cleanQuery` in an internal library; lacking library definitions, the scanner reports an input-to-SQL path.

**Analysis:** First verify the library was included in analysis context. Then verify whether `cleanQuery` actually protects against SQL injection; if it merely strips quotes, it may still be unsafe. A more reliable fix is parameterized queries. Never dismiss a finding just because a function is named "clean."

### Scenario G: Scanning Right Source with Wrong Profile

Production releases enable a file-import module via a build flag, whereas CI security scans build under a development profile lacking that module.

**Analysis:** Reconcile scanner targets/profiles with deployed artifacts. Run multiple matrix jobs per build variant or pick profiles aligned with risk assessment. State explicitly which variants fall outside coverage.

## 14. Self-Guided Lab on a Test Repository

**Goal:** Set up a reproducible SAST cycle and prove what code the scanner read. Use a repository you own or are authorized to test.

1. **Inventory:** list modules, languages, build tools, manifests, lockfiles, shared libraries, generated sources, and out-of-scope directories.
2. **Record revision:** capture commit SHA and verify a clean workspace; inspect submodules/LFS if used.
3. **Record toolchain:** identify exact JDK/Node/Python/.NET/Go/compilers per the project's own build docs, saving actual versions.
4. **Restore dependencies:** use lockfiles/restore mechanisms, with short-lived read tokens if a private registry is required.
5. **Run setup check:** if the scanner needs a build, compile/extract under the exact config; inspect missing-symbol and generated-source errors.
6. **Run SAST:** apply a language-appropriate ruleset, output reports to a dedicated directory; avoid placing credentials in reports.
7. **Inspect results:** record analyzed modules/files, parser/extractor errors, findings, and tool/rule versions.
8. **Introduce an intentional test change:** in test code, write a concatenated SQL query; observe whether the scanner rules catch it. If no findings appear, distinguish rule, scope, or engine causes.
9. **Remediate and rerun:** switch to a parameterized query, add regression tests, and verify the finding changed for the right reason.
10. **Compare:** swap build profiles or temporarily omit a module in a test branch to see reports/coverage shift; restore configuration before finishing.

Practice report table:

| Item | Actual outcome |
| --- | --- |
| Commit SHA / source root | Fill in |
| Expected languages and modules | Fill in |
| Toolchain & build command | Fill in |
| Dependencies/lockfile resolved | Yes/no + evidence |
| Scanner & rule versions | Fill in |
| Actually analyzed modules/files | Fill in from logs |
| Parser/extractor/build errors | Fill in |
| Findings and verification status | Fill in |
| Remaining coverage gaps | Fill in |
| Conditions to reproduce results | Fill in |

Do not pre-fill "PASS" before actually checking. The goal is not getting the scanner to print **0 findings**, but having enough evidence to **trust or bound** a scan run's conclusions.

## 15. Pre-CI/CD SAST Preparation Checklist

### Source and Scope

- [ ] Check out exact repository, commit SHA, and source root under review.
- [ ] Confirm expected modules/services exist on disk.
- [ ] Verify submodules, Git LFS, sparse checkout, and generated code where used.
- [ ] Know explicitly which files/modules are excluded or unsupported by parsers.
- [ ] Source snapshot aligns with the revision/artifact planned for deployment.

### Dependencies and Toolchain

- [ ] Package manager and lockfile/versioning mechanism identified.
- [ ] Direct, transitive, and private-registry dependencies resolved per policy.
- [ ] Dependency download credentials carry minimum read rights and are never logged.
- [ ] SDK/compiler/build tools match language and build profile.
- [ ] If scanner requires a build, build/extraction commands cover all modules without errors.
- [ ] Generated code, plugin, and toolchain versions are reproducible.

### Scanner and Reporting

- [ ] Scanner supports selected languages/frameworks and rule/query packs.
- [ ] Mode identified: source-only, type-aware, build-integrated, or artifact scan.
- [ ] Save scanner/rule versions, scanned source list, and warnings.
- [ ] Separate **setup/extraction failed** from **scan completed, zero findings**.
- [ ] SARIF/JSON reports tied to exact commit and scrubbed of sensitive data.
- [ ] Findings checked alongside source→sink paths, runtime conditions, and related permissions.
- [ ] Regression tests, baselines, and post-fix rescan policies exist.
- [ ] If runtime verification is needed, DAST is used in an authorized environment with test accounts and data.

### Key Takeaways

- **Exact-revision source code, pinned dependencies, and matching toolchains** are the foundation for trusting SAST outputs.
- **Semgrep** can scan many rules directly on source; **CodeQL** extracts code into databases and requires setup tailored to language and analysis mode. Do not assume every scanner needs or does not need a build.
- **A successful build, an emitted report, or 0 findings** does not mean the scanner read all modules and understood every data flow.
- **CI runners can execute build scripts** during SAST setup; isolate the environment and protect secrets, especially on untrusted PRs.
- **Record analysis health and coverage** alongside findings. When a scanner misses dependencies or skips modules, report the unscanned scope.
- **SAST and DAST complement each other:** source preparation enables quality code analysis, while DAST tests deployed application behavior within authorized scope.
