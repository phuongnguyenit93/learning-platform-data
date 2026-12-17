# Inventorying Languages, Frameworks, Build Systems, and Project Types

## Lesson Objectives

Before configuring **SAST (Static Application Security Testing)**, the engineering team must know **what code will be analyzed, what languages it is written in, what frameworks it depends on, what tools build it, and what project type it belongs to**. A single repository may contain multiple services, multiple languages, generated code, and infrastructure as code. If you simply pick a tool and scan the entire directory, the results may miss scope, report many irrelevant alerts, or fail during source extraction.

This lesson belongs to the **SAST Setup** chapter in the **DEVSECOPS_SAST_DAST** module. The module also practices DAST with OWASP ZAP; however, at this step we focus on **inventorying to support SAST with Semgrep, CodeQL, and CI/CD integration**. The inventory will also later help determine which services need to be deployed to a DAST testing environment.

After completing this lesson, you will be able to:

- Catalog the repositories, services, and components that need to be inspected.
- Identify primary and secondary languages, generated code, third-party code, and files that do not enter runtime.
- Identify frameworks, package managers, manifests/lockfiles, build tools, and environment requirements.
- Classify monoliths, monorepos, microservices, libraries, frontend/backend applications, mobile, serverless, and Infrastructure as Code.
- Choose the SAST inspection approach, prepare the build, and evaluate **actual coverage**, rather than relying solely on a successful job status.
- Record the inventory as a document that can be updated and used in CI/CD.

## 1. Inventory Is a Scope Design Step, Not Just Counting File Extensions

A system can be described at at least three levels:

1. **Repository:** where code and change history are stored; one repository can contain multiple build units.
2. **Buildable or deployable component:** API service, frontend, library, mobile app, worker, function, or IaC configuration set.
3. **SAST analysis unit:** the portion of code, language, configuration, and paths that a scanner actually takes as input.

These three levels are often **not equivalent**. For example, a monorepo may contain a React frontend, a Java API, a Python worker, and Terraform; configuring a single Java SAST job at the repository root may fail to analyze the remaining components.

| Question to answer | Example inventory output | Why it matters |
| --- | --- | --- |
| Which repos/components do we own? | web-store repo containing web, api, jobs | Defines scope and ownership |
| Which languages actually run? | TypeScript, Java, Python, HCL | Selects compatible engines/rules |
| What are the frameworks and runtimes? | React, Spring Boot, FastAPI; Node/JVM/Python | Understands data handling mechanisms and appropriate security rules |
| What builds it? | pnpm, Gradle, pip/uv, Terraform | Prepares dependencies, tools, and extraction steps |
| What is the project type? | multi-service monorepo | Splits scan jobs and assigns appropriate owners |
| Are any components skipped? | generated client, vendor, protobuf | Handles noisy reports and evaluates coverage |
| Where does the code run? | browser frontend, Kubernetes API, background job | Defines trust boundaries and places for supplementary checks |
| Who confirms the information? | service owner and platform owner | Avoids guessing from directory names |

**Principle:** a good inventory must state **what is scanned, why it is scanned, and what is not scanned yet**. Finding a file extension does not prove the code is compiled, packaged, or executed.

## 2. Inventorying Through an Ordered Process

~~~mermaid
flowchart TD
    A["Identify repository, revision, and owner"] --> B["Map directories / deployment units"]
    B --> C["Identify languages and executed code"]
    C --> D["Identify frameworks, dependencies, and package managers"]
    D --> E["Identify build system, runtime, and environment variables"]
    E --> F["Classify project type, generated, and vendor code"]
    F --> G["Plan SAST per scan unit"]
    G --> H["Run trial scan and reconcile analyzed files"]
    H --> I{"Sufficient coverage and valid build?"}
    I -->|Not yet| J["Add permissions, tools, config, or split jobs"]
    J --> G
    I -->|Yes| K["Save inventory and integrate into CI/CD"]
~~~

### Step 1 — Identify Source Code Origin and Owners

Record the repository identifier, internal URL or source-control identifier, default branch, inventoried commit, owning team, and timestamp. If there are Git submodules, packages pulled from another repository, or code downloaded at build time, record their source and access permissions separately.

Do not assume that all source code in a workspace belongs to one team. In a monorepo, each path often has a different owner. An archived repository that is still deployed may also need scanning; verify its actual status with the owner.

### Step 2 — Map Components

Based on directory structure, workspace configuration files, build definitions, and deployment documentation **within the source scope being inventoried**, break down the components into:

- Browser-running frontend.
- Backend/API.
- Workers, scheduled jobs, and CLI programs.
- Shared libraries.
- Mobile or desktop.
- Serverless functions.
- IaC, Kubernetes manifests, Dockerfiles, and pipelines.

Document build/deploy relationships explicitly: for instance, a shared directory linked into two services, or frontend and backend built independently. A shared component may need to be scanned once with findings mapped to multiple owners; do not double-count results or lose track of usage relationships.

### Step 3 — Identify Actual Languages

Combine at least three sources of evidence: code files, manifests/build configurations, and how the component is packaged/run. Identify **primary languages**, **secondary languages**, and **configuration files that need inspection**.

For example, a frontend may use TypeScript/TSX and HTML/CSS; a Java API has YAML and SQL migrations; Python has shell scripts and Dockerfiles. A language with thousands of generated files may dominate file statistics without reflecting the primary development technology.

### Step 4 — Inventory Frameworks and Dependencies

Read manifests to identify frameworks and **actual dependency versions from lockfiles** when available. The presence of a package name may suggest a technology without proving its features are used; verify against entry points, configurations, and call sites.

Identify specific areas requiring security testing: HTTP routing, ORM, template rendering, authentication/authorization, serializers, file uploads, system access, queues, and input-handling code.

### Step 5 — Identify Build, Runtime, and Reproducibility Conditions

Record how dependencies are installed, build commands, runtime/SDK, operating system, code generation tools, and required environment variables **without secrets**. This is critical data when CodeQL needs a build/extraction step for a language or when Semgrep needs to analyze according to workspace structure.

### Step 6 — Mark Scope Exclusions and Verify

Distinguish application code, vendored libraries, minified files, generated code, test fixtures, and sample code. Evaluate which code can reach production before proposing exclusions. Run a trial scanner pass on a specific commit; check the list of analyzed files, skipped files, timeouts, and build errors before finalizing the inventory.

## 3. Indicators for Identifying Languages and Build Systems

The table below provides **initial indicators**, not mechanical conclusions. A single project may simultaneously contain multiple manifests; package manager versions and behaviors change over time.

| Technology | Indicative files | Common package manager / build | What to verify |
| --- | --- | --- | --- |
| JavaScript / TypeScript | package.json; tsconfig.json; .js/.ts/.jsx/.tsx files | npm, pnpm, Yarn; Vite, Webpack, tsc | Which lockfile is used; are workspace and frontend/backend builds separated? |
| Java / Kotlin (JVM) | pom.xml, build.gradle, build.gradle.kts; .java/.kt | Maven, Gradle | Multi-module, JDK, plugins, and compile/code generation steps |
| Python | pyproject.toml, requirements.txt, Pipfile; .py | pip, uv, Poetry, Pipenv; setuptools | Python version, dependency groups, entry points, virtual environment |
| C# / .NET | .sln, .slnx, .csproj; .cs | dotnet CLI/MSBuild, NuGet | .NET SDK/target framework, solution, source generators |
| Go | go.mod, go.sum; .go | Go toolchain | Modules and workspaces, build tags, Go version, generated files |
| Rust | Cargo.toml, Cargo.lock; .rs | Cargo | Workspace, crates, feature flags, build scripts |
| C / C++ | CMakeLists.txt, Makefile; .c/.cc/.cpp/.h | CMake, Make, Ninja, Bazel | Compiler, compilation database, macros, and headers |
| PHP | composer.json, composer.lock; .php | Composer | PHP version, framework, autoload, and entry points |
| Ruby | Gemfile, Gemfile.lock; .rb | Bundler, Rake | Ruby runtime, framework, worker/task execution paths |
| Swift / Objective-C | Package.swift, .xcodeproj, .xcworkspace; .swift/.m | Swift Package Manager, Xcode | SDK, iOS/macOS target, build/architecture configuration |
| IaC / configuration | .tf, Dockerfile, Kubernetes YAML, Helm chart | Terraform, Docker, Helm/Kustomize | Compatible tools/checks and which files are deployed |

**Common pitfalls:**

- Having `package.json` does not mean the whole repo is frontend. It may be supporting build tooling for a Java backend or a place for test scripts.
- Having a `Dockerfile` is not enough to determine the application language; inspect how artifacts are copied, the startup command, and the artifact-building stage.
- Having many `.sql` files does not mean the project uses SQL as its primary application language; they may just be migrations.
- Having `pyproject.toml` does not prove Poetry is the package manager: that file can be used by pip, uv, or other build tools.
- Having Gradle at the root directory does not mean every subdirectory belongs to a single Gradle module.
- A repository may contain multiple lockfiles from migration history; identify the lockfile **actually used by the pipeline**.

### Workspace Observation Example

~~~text
commerce-platform/
  package.json
  pnpm-workspace.yaml
  pnpm-lock.yaml
  apps/
    storefront/
      package.json
      src/                  # TypeScript/React
    checkout-api/
      pom.xml
      src/main/java/        # Java/Spring
    notification-worker/
      pyproject.toml
      src/                  # Python
  packages/
    ui-components/
      package.json
  infrastructure/
    terraform/
      main.tf
    kubernetes/
      deployment.yaml
  generated/
    api-clients/
~~~

Preliminary conclusion: this is a **polyglot monorepo** with at least three runtime components and an IaC layer. A "green" SAST report for the `storefront` app alone cannot represent the entire `commerce-platform`.

## 4. Frameworks Determine Analysis Context

Two projects in the same language can have different data boundaries and defenses due to their frameworks. Framework inventorying helps select appropriate detection rules and explain triage results.

| Framework type | Examples | Areas to inspect when planning SAST |
| --- | --- | --- |
| Web frontend | React, Vue, Angular, Next.js | Data rendering, URL/redirect, DOM APIs, SSR and hydration, token handling mechanisms |
| Web backend JVM | Spring Boot, Jakarta EE | Controllers, filters, validation, security configuration, ORM, templates |
| Web backend Python | Django, Flask, FastAPI | Routes, dependencies/middleware, authentication, serializers, ORM, templates |
| Web backend JavaScript | Express, NestJS, Fastify | Routes/guards, request handlers, middleware, database APIs, validation |
| Web backend .NET | ASP.NET Core | Endpoints/controllers, policies, model binding, ORM, middleware |
| PHP/Ruby | Laravel, Symfony, Rails | Routing, template escaping, authorization, ORM, background jobs |
| Mobile | Android, iOS | Secure storage, deeplinks, WebView, TLS, permissions, and integrated SDKs |
| Serverless | Cloud functions, event handlers | Handlers, event sources, IAM, secrets/config, timeouts, dependencies |

**Example:** A project using Spring Boot and JPA is not necessarily vulnerable to SQL injection just because a query string is concatenated; you must check which API receives the query and whether parameter binding is used. Similarly, a React page with JSX auto-escaping does not make every DOM sink safe. The framework is context to verify, not a label for concluding vulnerability or safety by default.

Beyond the primary framework, inventory libraries that alter risk levels: ORMs, HTTP clients, template engines, serializers, OAuth/OIDC libraries, cryptography, file upload SDKs, and logging systems. These dependencies also need tracking in **SCA (Software Composition Analysis)**; SAST and SCA complement each other and do not replace one another.

## 5. Project Type Shapes SAST Job Design

### 5.1. Single-Language Monolith

The application has one entry point and a shared build pipeline. You can start with a single SAST job for the main application code, while still inventorying configs, scripts, and auxiliary files. If the repository contains an embedded frontend or deployment code, additional rules or separate jobs may be needed.

### 5.2. Polyglot Monorepo

Create a matrix by **path × language × build × owner**. You can use a single Semgrep job covering multiple supported languages, combined with different CodeQL steps depending on the language and analysis mode. For services requiring specialized builds, split jobs so logs and failures do not mix.

Points to check:

- Which subdirectories are actual packages/workspaces?
- Are there shared libraries used across multiple apps?
- Changes in a shared library must trigger which jobs?
- Are there dependencies or build scripts outside the service path?
- When code belongs to multiple owners, who should receive finding tickets?

**Warning:** optimizing to scan only paths with changed files can miss cross-component impact or related data flows. Diff-based scans provide fast feedback, but a full scan schedule and cross-component dependency evaluation are needed.

### 5.3. Multi-Repository Microservices

Each service has its own repo and lifecycle. The inventory should link service IDs to repos, owners, runtimes, API surfaces, and release processes. Use a unified SAST policy while allowing language-specific profiles; reporting must aggregate vulnerabilities per service.

### 5.4. Libraries, SDKs, and Shared Packages

A library may have no HTTP entry points yet still contain sensitive functions, serializers, crypto, or file handling. Scan the library code and track which applications use which versions. Do not rate a library as having "no attack surface" just because it does not run standalone.

### 5.5. Frontend, Mobile, and Desktop

Frontend applications have different source code and build steps from backends; browser code needs inspection of DOM sinks, untrusted content, and session mechanisms. Mobile/desktop apps have multiple build variants, SDKs, and native code. The inventory must record targets, build flavors, platforms, and which code portions are packaged.

### 5.6. Serverless, Workers, and IaC

Functions/event handlers are invoked via queues, event buses, or cloud triggers; they do not necessarily have web routes for DAST to scan directly. The inventory needs to record event sources, handlers, IAM permissions, and accessed resources.

Infrastructure as Code and pipelines are code that can introduce configuration risks, but check types and support levels differ from application code analysis. List Terraform, Kubernetes manifests, Dockerfiles, and CI workflows separately to choose corresponding rulesets. Do not assume every tool has equal support across every format.

## 6. Build Systems and Code Extraction Accuracy

Semgrep and CodeQL have different analysis mechanisms:

**Semgrep** applies language-appropriate rules and can often analyze code files directly without a complete build. However, detection capabilities and cross-file/dependency analysis depend on the language, rule type, features, and configuration in use. Therefore, you must verify which files are actually scanned and which rules run.

**CodeQL** creates a **database** for the target language, then executes queries on that database. Depending on the language, extraction mode, and tool version, a build may be required or recommended. For compiled languages, an incorrect build or missing dependencies can leave the database missing critical code even though the job exists.

| Build scenario | Risk for SAST | Required preparation |
| --- | --- | --- |
| Build with code generation step | Scanner misses generated source if run before generation | Document proper generate → analyze order and generated scope |
| Maven/Gradle multi-module | Missing modules or incompatible JDK/Gradle | Confirm module paths, build command, and runtime |
| C/C++ with multiple compiler flags | Missing macros/targets and headers | Collect build configuration, toolchain, compilation commands |
| .NET with multiple target frameworks | Results only cover one target, differing from release build | Record analyzed SDK and target framework |
| TypeScript workspace | Missing packages, tsconfig, or correct dependencies | Identify workspaces, lockfile, install/build commands |
| Mobile with multiple flavors | Fails to analyze code for the release flavor | Record flavor, target, and build configuration |
| Build relying on cloud credentials or secrets | Scanner cannot reproduce or accidentally leaks secrets | Use secret store/least privilege; never put credentials in reports |
| Offline build or internal registry dependency | Dependency download fails | Prepare mirror/cache and minimum read permissions |

### Inventory Should Record Real, Reproducible Build Commands

Do not just write "uses Gradle"; record the starting point (working directory), SDK, and example pipeline commands. Illustrative record:

~~~yaml
build:
  working_directory: apps/checkout-api
  system: Gradle
  wrapper: ./gradlew
  jdk: "17"
  command: "./gradlew --no-daemon assemble"
  dependency_source: "company-artifact-mirror"
  generated_sources: "build/generated/"
  required_secrets: "List of referenced secret names; contains no values"
  verification: "Build completes and output contains all modules needing analysis"
~~~

This is an inventory record, **not a mandatory command for every Gradle application**. In practice, a build for CodeQL may need a different command to extract code accurately. Always check the scanner version's documentation and how the project actually builds.

### Checking Whether a SAST Scan Truly Completed

Do not rely solely on exit code 0. Check:

1. Are the commit, paths, modules, and languages the expected ones?
2. Which files were excluded due to configuration, excessive file size, parse errors, or timeouts?
3. For CodeQL, was the database created successfully and does it include the intended modules?
4. Are there warnings about missing dependencies, compilation errors, memory limits, or extraction?
5. Is the SARIF/JSON report tied to the same revision and complete with rule, file, and result data?
6. Were any critical components left unanalyzed because the scanner does not support them yet?

If the scanner finishes while skipping a large portion of code needing analysis, the pipeline status must reflect **incomplete coverage**. If the job fails during database creation or build, do not report "no vulnerabilities found."

## 7. Creating a Shared Inventory Manifest

An inventory document helps Dev, AppSec, and Platform align on scan inputs. The YAML template below is only an **illustrative format for managing plans**; Semgrep and CodeQL do not automatically read this custom format. The pipeline needs to translate its fields into appropriate configurations and commands.

~~~yaml
inventory:
  application: commerce-platform
  source_repository: company/commerce-platform
  revision: "<commit-sha>"
  owner: platform-commerce
  reviewed_at: "2026-12-07"
  status: reviewed

components:
  - id: storefront
    path: apps/storefront
    kind: frontend-web
    owner: web-team
    languages: [typescript, javascript]
    framework: react
    package_manager: pnpm
    manifests: [apps/storefront/package.json, pnpm-lock.yaml]
    build:
      working_directory: "."
      command: "pnpm --filter storefront build"
    sast:
      intended_engines: [semgrep, codeql]
      scan_paths: [apps/storefront, packages/ui-components]
    notes: "Shared UI library; verify duplicate findings"

  - id: checkout-api
    path: apps/checkout-api
    kind: backend-api
    owner: checkout-team
    languages: [java, yaml]
    framework: spring-boot
    build_system: maven
    manifests: [apps/checkout-api/pom.xml]
    runtime: "JDK defined by project"
    sast:
      intended_engines: [semgrep, codeql]
      scan_paths: [apps/checkout-api]
      build_required_review: true

  - id: notifications
    path: apps/notification-worker
    kind: background-worker
    owner: messaging-team
    languages: [python]
    framework: fastapi-independent-worker
    manifests: [apps/notification-worker/pyproject.toml]
    sast:
      intended_engines: [semgrep, codeql]
      scan_paths: [apps/notification-worker]

  - id: infrastructure
    path: infrastructure
    kind: infrastructure-as-code
    owner: platform-team
    languages: [hcl, yaml]
    sast:
      intended_engines: [semgrep]
      scan_paths: [infrastructure]
      ruleset_review: "Review IaC support by version"

excluded_or_reviewed_separately:
  - path: generated/api-clients
    classification: generated
    reason: "Generated from API contract; generation source and packaging need verification"
    owner: platform-commerce
    decision: review_before_excluding
  - path: vendor
    classification: third-party-code
    decision: coordinate_with_sca_and_license_review

validation:
  scanned_revision: "<commit-sha>"
  verified_by: "<team-or-owner>"
  coverage_note: "Fill after trial run, do not infer from plan"
~~~

Do not store access tokens, passwords, private keys, or secret values in the inventory. Any excluded path requires a reason and an owner; there should be a review date since file characteristics can change across releases.

### Concise Map for SAST Practitioners

| Component | Language | Framework/build | Type | Plan |
| --- | --- | --- | --- | --- |
| storefront | TypeScript | React / pnpm | Web frontend | TS/JS rules; verify workspace and source maps |
| checkout-api | Java | Spring Boot / Maven | API | Java rules; evaluate CodeQL database creation mode and build |
| notification-worker | Python | pyproject / verified tool | Worker | Python rules; watch event handlers and secrets |
| infrastructure | HCL/YAML | Terraform/Kubernetes | IaC | Appropriate configuration rules; do not substitute a Java language scanner |

## 8. Mapping the Inventory to Semgrep and CodeQL

### 8.1. Selecting Rulesets by Language and Framework

With Semgrep, choose rules matching the actual language, framework context, and risk areas. A Python rule may not apply to Java; a generic rule can produce noise if it does not understand how the framework protects data. Before enabling a blocking CI policy, run trials on real code, review the false positive rate, and document tuning.

Illustrative commands when the repository already has an internal ruleset:

~~~bash
# Run in the repository directory checked out at the exact commit.
# Config and code paths are examples and must be adapted to the project.
semgrep scan --config .semgrep/rules apps/storefront
semgrep scan --config .semgrep/rules apps/checkout-api
~~~

These commands illustrate file analysis scope; they do not by themselves prove the ruleset supports all languages completely. Coverage depends on the ruleset, parsers, and features actually enabled.

### 8.2. Preparing Databases and Builds for CodeQL

With CodeQL, a sound plan typically involves:

1. Confirm whether the language is supported by the **CodeQL version in use**.
2. Identify the source root, workspace, dependency installation method, and build model.
3. Choose the appropriate extraction mode by language (e.g., no build, autobuild, or manual build, if supported).
4. Create the database, verify extraction logs, and confirm the amount of source included.
5. Run the appropriate query pack and export SARIF to aggregate results.

There is no single CodeQL command valid for every language. For languages requiring a build, the service's build must actually execute while the extractor is active. For languages not requiring a build under a supported mode, you must still verify file scope, dependencies, and extraction warnings.

### 8.3. When Are Multiple Scanners Needed?

Semgrep is useful for pattern-based rules, coding standards, and many supported configuration types; CodeQL is suited for queries and data-flow analysis in supported languages. Both can be used to increase detection capability, but deduplication and triage by **root cause** are required.

If a language or configuration is unsupported by current tools, **explicitly document the gap** and consider other tools/tests. Do not label the entire repository "SAST scanned" when only a subset of files was analyzed.

## 9. Bringing the Inventory into CI/CD

Once components are mapped, jobs and scan schedules can be defined by size and criticality:

| Event | Work | Evidence to retain |
| --- | --- | --- |
| PR created or updated | Fast SAST scan for changed components, considering shared dependencies | Commit, directories, ruleset, scanned files, findings |
| Merge to main branch | Broad or full codebase scan per policy | Complete report and coverage per build unit |
| Scheduled | Deep/full analysis, re-scan when rules update | Scanner version, rules, build, count of components run |
| Manifest/build system change | Re-review inventory and related jobs | Change record and owner confirmation |
| New language/framework added | Evaluate support and rules before gating | List of parts supported/unsupported by scanner |

A pipeline can use a strategy matrix based on the inventory:

~~~text
component matrix:
  storefront:
    semgrep: TS/JS rules
    codeql: JavaScript/TypeScript analysis
  checkout-api:
    semgrep: Java rules
    codeql: Java/Kotlin analysis + build review
  notification-worker:
    semgrep: Python rules
    codeql: Python analysis
  infrastructure:
    semgrep: supported IaC/config rules
    codeql: not assumed; verify support before enabling
~~~

This is a **logical description**, not directly runnable workflow syntax. A real pipeline must verify repo/dependency access permissions, timeouts, CPU/RAM, failure conditions, and report storage locations. **Do not automatically enable scanning of partner code or components outside your access scope** just because they are referenced from a manifest.

### Note on DAST in the Overall Plan

The SAST inventory helps identify APIs, web frontends, workers, and endpoints that will run after deployment. However, **DAST does not automatically become the next step for every component**: a library without an HTTP service is not a standalone DAST target; APIs need a running environment and testing authorization; third-party integrations must be isolated separately. ZAP scans running applications and does not replace code and build inventorying.

## 10. Reviewing Inventory Quality

### Common Mistakes

**Mistake 1: Identifying language by file count.** A repo has 50,000 lines of generated JavaScript while core business logic is in Java. Fix: classify files by origin and packaging, and identify entry points and runtime modules.

**Mistake 2: Relying on a single config file to choose the build.** A repo contains `package-lock.json` from an old experiment while CI uses `pnpm-lock.yaml`. Fix: verify actual pipeline commands with the owner; record the active lockfile.

**Mistake 3: Scanning once at the monorepo root and claiming full coverage.** An engine only supports some languages and fails to capture secondary build modules. Fix: build a component/language matrix and compare scanner logs against the inventory.

**Mistake 4: Dropping all generated or vendor code without evaluation.** A generated API client may be packaged into production. Fix: record the generation source and release channel; inspect the generator/templates if possible, track dependencies via SCA, and consider appropriate SAST rules.

**Mistake 5: Confusing SAST with dependency checking or DAST.** SAST analyzes code, SCA tracks components/libraries, and DAST tests running application behavior. Fix: coordinate these methods while recording exact scopes, results, and limits of each.

**Mistake 6: Failing to update when adding a language or service.** The pipeline stays green while a new service lacks a SAST job. Fix: make inventory/build/manifest changes trigger scan config reviews; periodically reconcile the inventory against deployed assets.

### Inventory Acceptance Criteria

An inventory ready to begin SAST configuration should satisfy:

- [ ] Includes repository, commit/revision, owner, and inventory timestamp.
- [ ] Lists all relevant runtime components, libraries, and IaC.
- [ ] Records primary/secondary languages per component, not just per repository.
- [ ] Records frameworks, package managers, manifests, and active lockfiles.
- [ ] Records build systems, working directories, tools/SDKs, and build reproducibility conditions.
- [ ] Classifies monolith, monorepo, microservices, library, worker, mobile, serverless, or IaC based on reality.
- [ ] Identifies generated code, vendor code, test fixtures, and planned exclusions with reasons.
- [ ] Has a plan for using Semgrep/CodeQL across supported languages and tracks parts that cannot yet be scanned.
- [ ] Defines how to verify which files/modules were actually analyzed; build failures or coverage gaps are not treated as successes.
- [ ] Identifies the owner responsible for updating the inventory when architecture or builds change.

## 11. Practice Exercise

Suppose a team receives a new repository containing:

- A `web` directory with `package.json`, `tsconfig.json`, `.tsx` files, and `pnpm-lock.yaml` at the workspace root.
- An `api` directory with `build.gradle.kts`, Java/Kotlin code, and Spring Boot configuration.
- A `jobs` directory with `pyproject.toml` and Python workers processing queues.
- An `infra` directory with Terraform files, Kubernetes YAML, and Dockerfiles.
- A `generated` directory with thousands of TypeScript files generated from an API schema.
- CI currently builds `web`, `api`, and `jobs` using three separate steps.

**Task:** List the components, languages, project type, and a minimal SAST plan.

| Component | Inventory items to confirm | Initial plan |
| --- | --- | --- |
| web | TypeScript/TSX, actual framework, pnpm workspace, entry point | Scan JS/TS; check browser code and SSR if present |
| api | Java/Kotlin, Spring Boot, Gradle Kotlin DSL, SDK/JDK | Scan Java/Kotlin; evaluate build/extraction for CodeQL |
| jobs | Python, environment/packaging from `pyproject.toml`, worker entry point | Scan Python; pay attention to event handling and secrets |
| infra | HCL/YAML/Dockerfile, deployment tools, and ownership | Choose appropriate config/IaC rules |
| generated | Generation source, templates, packaging, which files are edited manually | Evaluate separately; do not exclude entirely before verification |

**Explanation:** This repo is a **polyglot monorepo** with at least three application runtime units and one IaC group. There should be component-level inventory and ownership, separate build plans for parts requiring extraction, coverage logs by language, and a verification step for generated code. A single job scanning only the `web` directory is insufficient basis to conclude SAST for the whole product is complete.

## Key Takeaways

In SAST setup, **inventorying languages, frameworks, build systems, and project types is the input that determines both analysis scope and accuracy**. Start from the repo and owners, break down into build/deployment units, verify technologies with multiple pieces of evidence, and then map to Semgrep and CodeQL according to actual capabilities. Only report scan completion after reconciling **intended scan units** against **actually analyzed code**; every gap must have an owner and a tracking plan.
