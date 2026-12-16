# Evaluating Supported Languages, Builds, IDEs, and Source Control Systems

Selecting a continuous code quality inspection tool is not just about picking a scanner with many rules. The tool must understand the exact languages and versions the project uses, integrate with builds and tests, ingest coverage data, support IDEs so developers receive early feedback, and connect to source control to surface results on pull requests (PRs) and protect main branches. If even one link is missing, the team may end up with an attractive dashboard whose feedback arrives too late, analyzes incompletely, or fails to attach to the changes that need attention.

Evaluation should start from the actual technology stack and workflow of the repository. Verify support at the right depth: can the tool parse the language, understand its syntax version and frameworks, integrate with the build tool, import test/coverage reports, offer extensions for the IDEs in use, and support the current Git/PR platform? A product name or language list on a marketing page is not enough to draw conclusions. Real capabilities also depend on versions, editions, plugins, configurations, project types, and deployment models.

## Objective of Compatibility Evaluation

A continuous inspection system must create an end-to-end feedback loop from the moment a developer writes code until changes are integrated:

1. Developer writes and edits code in the IDE.
2. IDE or pre-commit tools provide early feedback under aligned rules.
3. The build tool compiles, runs tests, and generates required reports.
4. The scanner analyzes source, bytecode, dependencies, or configs within the chosen scope.
5. CI aggregates results and evaluates the quality gate.
6. Source control displays status and findings on the PR.
7. After merge, the main branch continues to be analyzed to track overall quality.

For this loop to work, the tool must be compatible with the project's technical stack and workflows. A product that claims language support yet cannot read the bytecode, coverage reports, or SCM metadata your project requires may fail to meet goals. An IDE plugin is helpful, yet if it uses a different rule set from CI, developers receive inconsistent warnings.

Compatibility evaluation should answer two questions:

- **Is integration technically feasible?** Can the tool execute, read data, produce reports, and connect to existing systems?
- **Does it create an effective workflow?** Are results accurate, timely, actionable, traceable, and operable at an acceptable cost?

## Map of Components to Verify

Do not treat the entire solution as a single monolithic application. A system usually consists of multiple layers, each with its own support requirements.

| Component | What to Verify | Example Questions |
|---|---|---|
| Languages and versions | Parser, compiler model, rules, security analysis, frameworks | Does the analyzer understand the syntax and APIs of the Java/TypeScript/Python version in use? |
| Build tool | Plugins, tasks, wrappers, multi-module, dependency resolution | Can it run within Maven/Gradle/MSBuild/npm or custom builds? |
| Test framework | Test recognition, pass/fail outcomes, test reports | Does the tool read JUnit, NUnit, pytest, or corresponding reports? |
| Coverage | Report formats and source mapping | Can it import JaCoCo XML, LCOV, Cobertura, or OpenCover with exact configuration? |
| IDE | Extensions, IDE versions, languages, rule sync | Do developers see the same findings before pushing? |
| Source control | Git provider, PR/MR, status checks, branch protection | Do results attach to the right PR and commit? |
| CI/CD | Runners, containers, plugins, tokens, artifacts | Does the scanner run in existing pipelines and preserve reports on failure? |
| SCM metadata | Commits, branches, blame, merge base, diffs | Does the tool receive sufficient Git history to identify new code? |
| Governance and ops | On-prem/cloud, permissions, audit, retention, APIs | Who administers profiles, exceptions, tokens, and analysis history? |

Components may be supported to varying degrees. For instance, a tool may analyze source in CI without an IDE extension; it may import coverage reports without running tests; or it may display PR statuses on certain Git providers while lacking parity across all self-hosted editions.

## Evaluating Language and Version Support

Language is a foundational criterion, yet checking language names in a support list is insufficient. Assess syntax versions, compilers, frameworks, code categories, and analysis depth.

### Distinguish Levels of Language Support

Support levels can be categorized as follows:

- **Basic syntactic parsing:** the tool recognizes files and code structure and can apply simple rules.
- **Semantic analysis:** understands types, symbols, imports, call graphs, or relationships across components.
- **Code quality rules:** detects potential bugs, code smells, maintainability issues, and coding conventions.
- **Security analysis:** identifies data sources, sensitive sinks, taint flows, and exploitable patterns.
- **Test data integration:** imports coverage or test results for that language.
- **In-IDE analysis:** displays findings in the editor under the same rules or profiles.
- **PR/branch analysis:** identifies new code, new findings, and gate status.

A tool may support syntactic parsing without offering deep security analysis for that language. Evaluate each capability separately rather than recording a blanket "Supported" checkmark.

### Verify Language Versions

Repositories can use multiple versions of the same language. For example, some Java modules run JDK 17 while others are upgrading to JDK 21; a frontend may use recent TypeScript while a legacy package remains on an older version.

Check:

- Language runtime and compiler versions.
- Target/bytecode version or language level.
- New syntax, annotations, module systems, and language-specific features.
- Key frameworks and libraries.
- Strict mode settings, compiler flags, and generated sources.
- Ability to analyze code using preview features or language extensions.

Do not conclude support exists merely because the scanner exits without errors. The scanner might have skipped files, fallen back to degraded parsing, or misunderstood new syntax. Inspect logs, analyzed file counts, rules actually executed, and results on intentional test samples.

### Evaluate by Language Group

| Group | Points to Verify |
|---|---|
| Java/Kotlin | JDK and bytecode target, Maven/Gradle, multi-module, annotation processors, generated code, JaCoCo or matching coverage reports |
| C#/.NET | Target framework, SDK, Roslyn/MSBuild, multi-project solutions, test runners, OpenCover or Cobertura, Visual Studio integration |
| JavaScript/TypeScript | Node version, TypeScript compiler, JSX/TSX, monorepos, package managers, source maps, LCOV, and frontend test frameworks |
| Python | Interpreter version, virtual environments, typing, frameworks, pytest, coverage.py XML, and package layout |
| Go | Go version, modules/workspaces, build tags, test profiles, coverage profiles, and package layout |
| C/C++ | Compilers, CMake/Bazel or custom builds, compile databases, header/include paths, macros, and generated code |
| SQL | Dialects, database engines, migration frameworks, stored procedures, and schema/query analysis |
| IaC/configuration | Terraform/provider versions, Kubernetes manifests, Helm, Dockerfiles, and actual config formats |

This table is a checklist, not a claim that every tool fully supports all groups. For each language, check documentation for the target version/edition and validate with a test repository.

### Inspect Frameworks and Libraries

Frameworks shape how code executes. A generic rule may fail to understand dependency injection, routing, ORMs, reactive streams, or framework lifecycles—producing false positives, missed issues, or misguided remediation advice.

Select representative samples for the project's primary frameworks:

- Controllers, routes, and middleware.
- Authentication/authorization.
- ORM and database queries.
- Serialization/deserialization.
- Dependency injection and service lifecycles.
- Async/concurrency and exception handling.
- Build configs, tests, and generated sources.

Test both known true findings and safe patterns to measure false positives. A tool generating excessive noise due to framework ignorance can erode developer trust in feedback.

## Evaluating Build Tool Integration

Build tools typically manage dependencies, compilation, tests, and artifacts. Scanners should integrate into this flow to receive exact sources, bytecode, classpaths, and reports while avoiding maintaining a second parallel build process.

### Common Build Tools

| Ecosystem | Common Build/Package Tools | What to Verify |
|---|---|---|
| Java | Maven, Gradle, Ant | Plugins/tasks, wrappers, multi-module, bytecode, tests, and JaCoCo reports |
| .NET | MSBuild, `dotnet` CLI | Solutions/projects, SDKs, compiler integration, tests, and coverage collectors |
| JavaScript/TypeScript | npm, pnpm, Yarn, Nx, Turborepo | Workspaces, lockfiles, task graphs, generated bundles, and LCOV |
| Python | pip, Poetry, uv, Hatch, tox | Virtual environments, dependency locks, test commands, and coverage XML |
| Go | `go build`, `go test`, workspaces | Modules, build tags, test/coverage profiles, and package scopes |
| C/C++ | CMake, Ninja, Bazel, Make | Compile databases, compiler flags, include paths, macros, and build targets |

Evaluate how the scanner is invoked and what data it receives. A CLI can run on any runner yet still require tailored settings to read build outputs accurately.

### Integration via Plugin or CLI?

Two common integration patterns:

- **Build tool plugin:** the scanner hooks into Maven, Gradle, MSBuild, or corresponding lifecycles/tasks. This leverages project structure, dependencies, and compile state.
- **Standalone CLI:** the pipeline invokes the scanner as a separate step, passing source paths, bytecode, reports, and metadata. This adds flexibility when no official plugin exists or builds are heavily customized.

Plugins are not automatically superior to CLIs. Compare version control, compatibility, stability, logging, caching, multi-module behavior, and error handling. For frequently upgraded build tools, confirm plugins stay compatible with current versions and follow reliable release cadences.

### Wrappers and Reproducible Builds

Prefer wrappers or repository-managed version locks for build tools, such as Maven Wrapper or Gradle Wrapper. This keeps local and CI environments on identical versions, reducing discrepancies caused by varying developer setups.

When testing the scanner, verify:

- Builds succeed from a clean checkout.
- The scanner does not rely on local machine caches.
- Plugin and scanner versions are pinned or explicitly managed.
- Dependency resolution is reproducible via lockfiles or repository policies.
- Build failure exit codes are preserved.
- Scanners requiring bytecode do not accidentally run before compilation.
- Analysis tasks do not unexpectedly alter release artifacts.

### Multi-Module and Monorepo Setups

A repository may house multiple modules with independent dependencies and build lifecycles. Tools must know which modules built, which were analyzed, which reports belong to which modules, and how results aggregate.

Evaluate these scenarios:

- Only one module changed: can the scanner analyze that module and required dependencies?
- One module fails compilation: do reports clearly note skipped modules?
- Modules use different languages or JDKs: can they be configured independently?
- Per-module coverage reports: does the system aggregate accurately without double counting?
- Parallel build tasks: does the scanner read artifacts only after tasks finish?
- Monorepo with multiple package managers: can settings be managed per workspace?

Never test only a trivial single-module project if production repositories are multi-module. A POC must include at least one dependent module, one test module, and a cross-module change scenario.

## Evaluating Test Frameworks and Coverage Reports

Coverage is a critical input to quality gates. Analysis tools may run tests themselves or merely import reports generated by test runners. Clarify this division of responsibility to avoid assuming the scanner automatically knows which tests ran.

### Verify Coverage Formats

Common formats by ecosystem include:

| Ecosystem | Example Tools/Reports | What to Verify |
|---|---|---|
| Java | JaCoCo XML/`.exec`, Cobertura XML | Whether the scanner needs XML or execution data, report paths, and source/bytecode mapping |
| JavaScript/TypeScript | LCOV (`lcov.info`), Cobertura | Source maps, path mapping, package-level reports, and generated bundles |
| Python | coverage.py XML | Source roots, package paths, test contexts, and omitted files |
| .NET | OpenCover, Cobertura, Visual Studio coverage | Collectors, target frameworks, report conversions, and module mapping |
| Go | `go test -coverprofile` and converted reports | Package scope, build tags, and platform import behavior |
| C/C++ | gcov/LCOV or matching tools | Compiler instrumentation, object mapping, and build flags |

Format names may match while schemas, versions, and calculations differ. Inspect actual reports and scanner integration docs rather than relying on file extensions alone.

### Distinguish Missing Reports from Zero Coverage

These three states mean very different things:

- **Zero coverage:** a valid report shows zero lines/branches executed in scope.
- **Missing report:** tests or report generation failed, were skipped, or wrote to the wrong path.
- **Not applicable:** changed scope contains no measurable code as defined by the tool, such as a docs-only PR.

Never arbitrarily turn missing into 0 or N/A. If a quality gate depends on coverage, the pipeline must verify reports exist, are valid, and belong to the exact commit before invoking the scanner.

### Verify Source Path Mapping

Coverage reports may contain absolute runner paths, relative source paths, or package names. If paths do not match the scanner's checkout layout, reports may be silently skipped or coverage attached to the wrong files.

In a POC, verify at least one tested file, one untested file, and one auto-generated file. Open the report inside the platform to confirm line/branch coverage maps to exact sources.

## Evaluating IDE Support and Feedback Where Code Is Written

IDEs are where developers spend most of their time reading and editing code. Early feedback catches defects before commits, yet only helps if extensions are compatible with the IDEs, languages, and versions in use.

### Check IDEs and Extensions

Common IDEs may include:

- Visual Studio Code.
- IntelliJ IDEA and JetBrains ecosystem IDEs.
- Visual Studio.
- Eclipse.
- Language-specific IDEs or editors.

For each IDE, verify:

- Is there an official or actively maintained extension/plugin?
- Which IDE versions and languages does the extension support?
- Can it authenticate with the organization's server or cloud service?
- Does it sync quality profiles/rule sets from the server?
- Do findings share identical rule keys and severities with CI?
- Does it offer safe quick fixes or remediation guidance?
- Does the extension degrade indexing, autocomplete, or build performance?
- Can extension configurations and versions be managed centrally?

Supported IDE lists vary by product, version, and edition. Check current documentation and test on the exact IDE versions deployed across teams.

### Syncing Rules Between IDE and CI

A common risk is IDEs and CI enforcing different rule sets. Developers fix all IDE alerts only for the PR to fail on extra server rules—or IDEs warn on issues absent from CI.

Define:

- Which rules run in the IDE and which run only on the server.
- Which profile is the authoritative source.
- When extensions sync upon profile updates.
- Whether severities and issue statuses map consistently.
- Whether project/module exceptions apply.
- How the IDE behaves offline or when disconnected from the server.

Heavy checks do not all belong in the IDE. Deep dataflow SAST or full dependency scans often fit CI better. IDEs should prioritize fast feedback, while CI serves as the comprehensive pre-merge verification layer.

### Developer Experience

In a POC, do not stop at verifying extension installation. Observe whether developers understand alerts, can open rule descriptions, locate issues accurately, and resolve them. Measure response latency, resource consumption, and noisy alerts.

A good extension provides enough context for action without overwhelming the IDE. Quick fixes should always be reviewed and tested; never apply sweeping automated fixes blindly simply because a tool suggested them.

## Evaluating Source Control and Git Platforms

Source control systems provide repositories, pull/merge requests, branch protection, status checks, and access control. This is the integration point where analysis results directly influence integration decisions.

Platforms may include GitHub, GitLab, Bitbucket, Azure Repos, or self-hosted Git servers. Never assume tools support every platform identically. Verify by specific product, cloud/self-hosted version, and edition.

### Capabilities to Verify

- **Repository discovery:** can it connect to required organizations, projects, repositories, and permission groups?
- **PR/MR analysis:** does it recognize PR/MRs, source branches, target branches, and commits?
- **PR decoration:** can it surface findings, annotations, or summaries on PRs?
- **Status checks:** does it update pass/fail/pending/error states?
- **Branch protection:** can quality gates or checks be mandated before merge?
- **Diff/new code:** does it accurately identify changed code and baselines?
- **SCM blame/history:** can it read required Git history?
- **Webhooks/events:** are push, PR update, merge, and close events handled properly?
- **Authentication:** do OAuth, app installations, service accounts, or tokens satisfy policy?
- **Audit:** does it log who changed settings, bypassed gates, or approved exceptions?

### Distinguish Git Hosting from CI Providers

Git hosting manages repositories and PRs; CI providers run builds, tests, and scanners. An organization may host code on GitHub while running Jenkins; host on GitLab while running self-managed runners; or use Azure Repos with separate pipelines.

Thus, evaluate two connections:

1. Can the tool fetch metadata from Git and update PRs?
2. Can the scanner execute inside the active CI provider and forward results to the analysis platform?

An integration supporting GitHub Actions does not automatically support Jenkins, even if repositories reside on GitHub. Likewise, GitLab SaaS support does not imply identical support across all self-managed GitLab versions.

### Status Checks Must Bind to the Exact Commit

When a PR receives a new commit, results from an older commit must no longer authorize a merge. Verify that checks attach to the evaluated SHA, update on pushes/rebases, and never report pass before the scanner finishes.

If a tool analyzes a synthetic merge commit, reports must distinguish head SHA, base SHA, and analyzed revision. Branch protection or merge queues must enforce required checks against the latest state.

### Integration Permissions and Tokens

SCM integrations may need read access to repositories/PRs and write access to statuses or comments. Grant least-privilege scopes required for functionality. Avoid broad personal tokens when dedicated apps or service identities can be used.

Verify:

- Required permission scopes and provisioning/revocation workflows.
- Secret storage mechanisms in CI.
- Token lifespans and credential rotation support.
- Behavior when tokens expire or apps are uninstalled.
- Access permissions for reading reports and source code inside the analysis platform.
- Audit logging for gate, profile, and bypass changes.

## Evaluating CI/CD Support and Deployment Environments

Scanners must run reliably inside current CI environments—via plugins, CLIs, containers, or cloud services ingesting pipeline outputs.

Verify:

- Runner OS and architecture: Linux, Windows, macOS, x86_64, or ARM.
- Container images and registry access permissions.
- Network egress, proxies, certificates, and firewalls.
- Dependency and scanner caching to cut runtime.
- Secret management and service accounts.
- Artifact storage for logs, test reports, coverage, and SARIF.
- Parallelism, timeouts, and resource limits.
- Retry resilience during transient external outages.
- Support for monorepos, multiple pipelines, and multiple branches.
- Preserving original exit codes and handling quality gate failures.

For SaaS, verify what source code or metadata leaves the network, storage regions, retention, access permissions, and security commitments. For on-premises, account for server upgrades, databases, backups, certificates, monitoring, and operational staffing.

## Compatibility Matrix for Real Repositories

Before selecting a tool, build a technology inventory. Ground the matrix in real repositories rather than assumptions.

| Repository/Module | Language & Version | Build/Test | Primary IDEs | Git/PR | Reports to Import |
|---|---|---|---|---|---|
| `backend-api` | Java 21 | Maven, JUnit | IntelliJ IDEA, VS Code | GitHub PR | JaCoCo XML, test XML |
| `web-client` | TypeScript, Node LTS | pnpm, Vitest | VS Code | GitHub PR | LCOV |
| `admin-service` | Project's active C#/.NET version | `dotnet`, NUnit | Visual Studio | Azure Repos PR | Cobertura/OpenCover |
| `automation` | Python 3.x | Poetry, pytest | VS Code, PyCharm | GitLab MR | coverage.py XML |

This table illustrates how to structure an inventory; populate it with your organization's real data. Where repositories span multiple versions or IDEs, note user counts and criticality so no developer group is overlooked.

### Tool Support Matrix

After building the inventory, map each candidate product or configuration:

| Capability | Tool A | Tool B | Tool C | Evidence to Archive |
|---|---|---|---|---|
| Languages and versions | Pass/limited/unsupported | Pass/limited/unsupported | Pass/limited/unsupported | Version docs and POC results |
| Primary frameworks |  |  |  | Sample repos and reviewed findings |
| Build tools |  |  |  | Build/scanner logs and sample configs |
| Multi-module/monorepo |  |  |  | Module reports and cross-module tests |
| Test/coverage formats |  |  |  | Successful report imports and accurate mapping |
| IDE/extensions |  |  |  | IDE versions, latency, and rule parity |
| Git hosting/PR |  |  |  | PR annotations, status checks, and commit SHA |
| CI providers/runners |  |  |  | Pipelines running on real runners |
| Authentication/security |  |  |  | Permission scopes, secret flows, and audit |
| Deployment/operations |  |  |  | Sizing, backups, upgrades, and monitoring |

Never let blank cells imply "supported." Use explicit statuses such as `Verified`, `Limited`, `Not supported`, `Not tested`, or `Not applicable`. Each status must cite evidence and verification date.

## Evaluating by Version, Edition, and Deployment Model

A feature may exist only in certain editions, only on SaaS, or only with separate plugins. Such differences frequently govern PR analysis, branch analysis, portfolios, security rules, APIs, or governance.

When checking vendor documentation, record:

- Product name and edition.
- Server or cloud service version.
- Scanner, plugin, and IDE extension versions.
- Git provider and CI provider versions.
- Features requiring extra licenses or add-ons.
- Version end-of-support dates and upgrade cadences.
- Limits on repositories, projects, LOC, users, or concurrent analyses if applicable.
- Data exportability and exit paths when leaving the platform.

Marketing pages describe high-level capabilities, whereas detailed compatibility matrices live in version-specific documentation. For critical features like PR decoration or new language versions, test on the exact intended setup before finalizing decisions.

## Evaluating Analysis Depth and Quality

Technical compatibility is necessary, yet tools must also detect meaningful issues. An analyzer supporting many languages with only superficial rules may fall short for high-security applications.

Evaluate:

- Rule count and quality per language.
- Semantic, call-graph, and dataflow analysis.
- Rules targeting common frameworks and APIs.
- Rule and quality profile customization.
- Separating new issues from pre-existing debt.
- Fingerprinting and issue tracking across refactors.
- False positives and false negatives in reviewed samples.
- Severity, confidence, and remediation guidance.
- Ingestion of results from specialized external tools.

Never use rule count as the sole metric. A high-quality rule with clear descriptions, accurate evidence, and sound remediation beats numerous redundant or noisy rules.

### Build a Validation Sample Set

Select known problematic code snippets alongside known safe snippets. Examples:

- A bug reproducible via tests.
- A code smell confirmed in team reviews.
- A vulnerability with clear source and sink.
- A dependency with a known advisory.
- Safe code prone to false alerts by generic rules.
- A high-complexity method that is business-justified.
- A file with verified tests and coverage reports.

Run each tool on the exact same revision and matching profiles. Compare findings against expert reviewer conclusions rather than raw alert counts. Record true positives, false positives, missed issues, and triage time.

## Evaluating Operations, Security, and Governance

Tool selection does not end when the scanner runs. Teams need to know who administers the platform, where data resides, how permissions are granted, and whether it is sustainable long-term.

### Cloud vs. Self-Hosted

| Criterion | SaaS/Cloud | Self-Hosted/On-Premises |
|---|---|---|
| Infrastructure ops | Vendor manages most servers/services | Organization owns infrastructure and upgrades |
| Data control | Evaluate storage regions, processing, and contracts | Storage location controlled, but infrastructure must be secured |
| Upgrades | Typically on vendor schedule | Team plans, tests, and deploys updates |
| Network connectivity | Requires outbound/inbound per service model | Requires network, proxy, certificate, and backup design |
| Scalability | Governed by quotas/plans and service limits | Governed by sizing and operational capacity |
| Customization | Bound by APIs and service options | Potentially greater control, though deep customization varies by product |

Neither choice is universally superior. Decisions hinge on data policies, operational capacity, network constraints, audit requirements, and total cost of ownership.

### Access Control and Data Protection

Check whether scanners or platforms receive source code, logs, reports, dependency metadata, or PR info. Determine:

- What data leaves the internal environment.
- Who can view source code and reports.
- Encryption in transit and at rest.
- Retention and deletion capabilities.
- Secret masking and credential handling.
- Audit logs and project/team permissions.
- Data handling upon service termination.

Never embed tokens, passwords, private keys, or personal data in reports just to aid diagnostics. When tools need credentials, use secret stores with least privilege.

### Profile, Gate, and Exception Governance

Verify the tool supports:

- Managing quality profiles by language or project.
- Versioning and rule change history.
- Separate quality gates for new code and overall code.
- Role permissions for modifying thresholds and profiles.
- Exceptions with rationale, owner, approver, and expiry.
- Auditing gate bypasses or accepted risks.
- Exporting/importing configurations for reproducibility across environments.

Without traceability for profile edits or gate bypasses, explaining quality trends and passing audits becomes difficult.

## Conducting a Proof of Concept Before Selecting

A POC (proof of concept) must answer compatibility and operational questions on real repositories. Never rely solely on a small vendor-prepared demo project.

### POC Scope

Choose a representative set containing:

- A repository or monorepo mirroring real project structure.
- Key languages and versions.
- Actual build tools, test frameworks, and coverage reports.
- IDEs used by primary developer teams.
- Active Git hosting, PR/MR workflows, and branch protection.
- CI runners and network policies matching production.
- Known issues and known safe code to test false positives.

### Testing Steps

1. Connect the repository and verify least-privilege permissions.
2. Build from a clean checkout using wrappers/standard versions.
3. Run tests and generate coverage reports.
4. Run the scanner on target source/bytecode and verify all intended modules are analyzed.
5. Inspect findings, locations, rules, severities, and fingerprints.
6. Install IDE extensions on representative IDE versions and compare feedback with CI.
7. Open a test PR; inspect annotations, status checks, baselines, and quality gates.
8. Push new commits, rebase, and verify statuses update for the exact SHA.
9. Deliberately trigger test failures, scanner errors, or missing reports in a test environment to inspect failure handling.
10. Measure runtime, resource usage, false positives, triage effort, and developer experience.
11. Test data export, APIs, permissions, auditing, and integration removal.

### POC Acceptance Criteria

Define measurable POC criteria beforehand, such as:

- All critical languages/modules analyzed at target versions.
- No mandatory modules silently skipped.
- Build/test/coverage reports imported accurately.
- Sample findings detected at exact files/lines.
- False positives stay within manageable triage limits.
- IDE and CI deliver consistent results under agreed rules/profiles.
- PR status binds to the exact commit and gates never pass when mandatory data is missing.
- Runtimes and resources stay within pipeline budgets.
- Permissions and data flows satisfy security policies.
- The team can operate, update, and support the tool.

If a critical criterion fails, record the limitation and compensating options. Never mark a criterion "passed" based on an untested workaround at scale.

## Weighted Scoring and Decision Making

After the POC, use a scorecard to compare options. Weights must reflect organizational priorities; numbers below illustrate calculation only, not a universal standard.

| Criterion | Illustrative Weight | Evidence |
|---|---:|---|
| Languages, versions, and frameworks | 25% | Support matrix and code samples |
| Build, tests, and coverage | 15% | Real pipeline runs and accurate report mapping |
| IDE and developer experience | 10% | Extensions, latency, rule parity, and user feedback |
| SCM, PR, and branch protection | 15% | Annotations, status checks, and commit association |
| Analysis quality and rules | 15% | True positives, false positives, dataflow, and remediation |
| Security and governance | 10% | Permissions, auditing, retention, exception workflow |
| Operations and total cost | 10% | Sizing, support, upgrades, licenses, and admin time |

Each criterion can be scored 1–5, where 1 fails to meet, 3 meets with limitations or workarounds, and 5 meets well with POC evidence. Total score:

\[
\text{Total Score} = \sum_{i=1}^{n}(\text{Score}_i \times \text{Weight}_i)
\]

Never let a high total score mask a missing mandatory requirement. For instance, if the organization requires PR checks on its current Git system, a tool lacking support for that platform may be eliminated despite high scores elsewhere.

### Separating Mandatory and Preferred Criteria

- **Must-have:** primary language support, CI execution, data protection, exact commit binding, and results required for gates.
- **Should-have:** IDE integration, PR decoration, multi-module support, APIs, report exports, and convenient profile management.
- **Nice-to-have:** advanced dashboards, custom workflows, AI assistance, or extras unrelated to core controls.

Establish elimination thresholds for must-haves before scoring. This prevents choosing a feature-rich tool that fails to serve critical repositories.

## Example Selection for a Multi-Technology Organization

An organization has a Java backend, TypeScript frontend, and a Python service. Developers use IntelliJ IDEA, VS Code, and PyCharm; code lives on GitHub Enterprise, with some pipelines on GitHub Actions and others on Jenkins.

The team should not pick a tool merely for a great IntelliJ extension. They must verify:

1. Analyzers support exact Java, TypeScript, and Python versions in use.
2. Maven, pnpm, and Poetry builds integrate in pipelines.
3. JaCoCo XML, LCOV, and coverage.py XML import properly.
4. Extensions work across primary IDEs, or reliable CLI/PR workflows cover unsupported IDEs.
5. GitHub Enterprise is supported at the exact version and deployment mode.
6. Both GitHub Actions and Jenkins can invoke the scanner and upload reports.
7. Required checks bind to the latest commit and never pass when the scanner errors.
8. Quality profiles and gates can be governed centrally while tailored per language.

If one IDE lacks support, PR annotations can serve as the primary feedback channel for that group. If a build tool lacks a plugin, CLI integration may work once the POC proves the scanner receives complete data. Every workaround needs an owner, documentation, and verification upon toolchain upgrades.

## Common Mistakes When Selecting Tools

- **Reading only language lists:** ignoring versions, frameworks, and analysis depth.
- **Confusing source support with IDE support:** CI scanner execution does not mean matching editor extensions exist.
- **Confusing build plugins with complete integration:** plugins may lack multi-module support or newer build tool compatibility.
- **Skipping coverage format tests:** scanners run without importing reports, leaving gates operating on missing data.
- **Testing only a small project:** missing monorepo, dependency, and generated code issues.
- **Skipping PR/SCM checks:** dashboards hold results without attaching to the right PR or commit.
- **Conflating Git hosting with CI:** ignoring the distinction between code storage and pipeline execution.
- **Failing to check edition/version:** needed features exist only in higher plans or other releases.
- **Not measuring false positives:** high finding counts create triage burden and erode developer trust.
- **Averaging away must-haves:** broken mandatory integrations get overlooked.
- **Overlooking permissions and data flows:** source/reports travel outside policy boundaries.
- **Ignoring operational costs:** licensing is only part of total cost of ownership.
- **Skipping failure scenarios:** pipelines pass demos yet drop reports when scanners or tests fail.
- **Ignoring exit paths:** losing reports, finding history, or configs when switching tools.

## Evidence-Based Tool Selection Process

Teams can follow this structured process:

1. **Build an inventory:** list repositories, languages, versions, frameworks, build/tests, IDEs, Git hosting, and CI.
2. **Define goals:** rules, security, coverage, duplication, complexity, PR feedback, and quality gates.
3. **Set mandatory criteria:** identify non-negotiable integrations and data policies.
4. **Create a support matrix:** record `Verified`/`Limited`/`Not supported`/`Not tested` backed by evidence.
5. **Shortlist candidates:** advance only tools passing mandatory criteria to POC.
6. **Run POC on real repositories:** verify builds, tests, reports, IDEs, PRs, CI, and failure cases.
7. **Evaluate detection quality:** validate against known findings, false positives, and expert review.
8. **Measure UX and operations:** latency, resources, permissions, retention, support, and cost.
9. **Score the scorecard:** apply pre-agreed weights and log rationale per score.
10. **Decide and document limits:** record unsupported modules/IDEs/builds and approved workarounds.
11. **Controlled pilot:** start with a few repositories while monitoring metrics and feedback.
12. **Review periodically:** re-evaluate when languages, IDEs, build tools, Git providers, or scanner versions change.

## Pre-Purchase or Pre-Deployment Evaluation Checklist

- [ ] Built inventory of languages, versions, and frameworks by repository/module.
- [ ] Verified analysis depth for every critical language.
- [ ] Tested build tools, wrappers, multi-module, and monorepo setups.
- [ ] Verified test frameworks and coverage report formats.
- [ ] Verified coverage mapping against sources on the exact commit.
- [ ] Verified IDE extensions and developer IDE versions.
- [ ] Confirmed IDE and CI share consistent rules/profiles or documented differences.
- [ ] Tested Git hosting, PR/MR, status checks, and branch protection.
- [ ] Verified scanner execution on actual CI providers and runners.
- [ ] Checked SCM history, merge base, and commit association.
- [ ] Tested sample findings, false positives, and missed analyzer cases.
- [ ] Evaluated permissions, tokens, source/report data handling, and retention.
- [ ] Verified editions, versions, licensing, and service limits.
- [ ] Calculated implementation, operational, upgrade, and support costs.
- [ ] Tested build/test/scanner/report failure scenarios.
- [ ] Completed compatibility matrix with evidence and verification dates.
- [ ] Evaluated must-haves independently without masking via average scores.
- [ ] Planned POC, pilot rollout, and re-evaluation upon toolchain changes.

## Conclusion

Evaluating code quality inspection tools requires inspecting the entire chain of languages, builds, tests, coverage, IDEs, SCM, PRs, and CI. Each capability must be verified for the exact version, edition, and deployment environment; a language name on a support page does not prove an analyzer understands frameworks or delivers actionable feedback. A compatibility matrix grounded in real repositories, a POC using sample findings, and strict must-have criteria expose limitations prior to wide rollout. By basing choices on evidence of analysis depth, developer experience, PR integration, security, and operational cost, teams can build a consistent continuous inspection loop from the IDE to quality gates and the main branch.
