# CI Integration for DSL Projects

**Continuous Integration (CI)** is the automated practice of verifying source-code changes whenever they are pushed to a repository or submitted in a pull request. For a project that builds and uses a **DSL (Domain-Specific Language)**, CI catches bugs early across the grammar, parser, semantic analysis, compiler, runtime libraries, schemas, and DSL programs maintained by the project.

A DSL project typically involves many artifacts to check: compiler or language server implementation code, grammar definitions, schema files, DSL examples, test cases, plugins, templates, and build configs. If CI compiles only the compiler source code without checking programs written in the DSL, a language change can break users while the pipeline still reports green.

CI integration means designing pipelines that understand these artifacts, run the right verification steps, and report findings where the team works. For example, when a pull request edits the grammar, CI can rebuild the parser, run parser tests, validate sample DSL files, produce diagnostics, and surface errors directly on the pull request.

## 1. What Problems Does CI Solve in a DSL Project?

A DSL evolves across interconnected layers. Small edits in one layer can ripple into others:

- Grammar edits can alter the AST produced by the parser.
- Type-checker changes can invalidate previously valid DSL programs.
- Runtime updates can shift execution behavior.
- Code generator changes can emit broken or incompatible target code.
- Schema changes can break existing examples, templates, and configs.
- Language server updates can alter completion, hover, or diagnostics behavior.

Relying solely on manual checks catches bugs late, obscures which commit introduced a failure, and slows down reproduction.

CI helps by:

1. Verifying every change through a consistent process.
2. Catching defects prior to merging.
3. Keeping grammars, compilers, runtimes, and example docs aligned.
4. Producing artifacts traceable to exact commits and toolchain versions.
5. Giving authors fast feedback.
6. Eliminating dependence on individual developer machine setups.

CI does not replace code review or deep testing. It automates repeatable checks and supplies evidence to guide reviewers.

## 2. CI vs. Continuous Delivery and Continuous Deployment

These terms often appear together, yet cover distinct scopes.

| Concept | Goal | Example in a DSL Project |
|---|---|---|
| Continuous Integration | Frequently integrate and verify changes | Build compiler, run parser tests, validate DSL examples |
| Continuous Delivery | Prepare releasable artifacts | Package compiler, runtime, grammar, and docs |
| Continuous Deployment | Automatically roll out qualified changes | Release language server or runtime to production |

A pipeline may stop at artifact packaging for manual release, or deploy automatically after clearing quality gates. Deployment steps must match the risk profile of the artifact.

For DSLs configuring production systems, grammar or runtime changes can impact many downstream programs. Consequently, deployment typically adds compatibility checks and release approvals.

## 3. Identifying What to Run in CI

Before writing a pipeline, catalog the assets in the repository and their dependencies.

A DSL repository may contain:

| Component | Appropriate CI Checks |
|---|---|
| Grammar | Generate parser, check grammar conflicts or errors |
| Lexer and parser | Unit tests, parser fixtures, malformed inputs |
| AST and IR | Structural and transformation checks |
| Semantic analyzer | Name resolution, type checking, domain validation |
| Compiler/code generator | Build, golden tests, output validation |
| Runtime | Unit/integration tests, resource limit checks |
| DSL examples | Parse, validate, and execute in test environments |
| Schemas and metadata | Schema validation, compatibility checks |
| Language server | Protocol tests, completion/diagnostic tests |
| Plugins and extensions | Build, contract tests, dependency checks |
| Documentation | Validate code samples and links when tooling exists |

Not every repository has every component. Pipelines should mirror real project architecture and product risks.

### Change Classification

Steps can be selected based on modified paths:

- Grammar changed: rebuild parser and run parser tests.
- Semantic rules changed: run type and domain validation tests.
- Runtime changed: run runtime tests and DSL integration tests.
- Documentation examples changed: verify corresponding examples.
- Dependencies or build configs changed: run full builds and dependency checks.

However, when components cross-depend, running folder-scoped tests alone can miss regressions. Maintain a mandatory project-level suite verifying end-to-end integration.

## 4. Designing a Staged CI Pipeline

A baseline pipeline can organize into stages:

```mermaid
flowchart TD
    A["Checkout source"] --> B["Setup toolchain"]
    B --> C["Restore dependencies"]
    C --> D["Format and static checks"]
    D --> E["Build lexer/parser/compiler"]
    E --> F["Unit tests"]
    F --> G["DSL parse and semantic validation"]
    G --> H["Integration and runtime tests"]
    H --> I["Generate and verify artifacts"]
    I --> J["Package"]
    J --> K["Publish or deploy gate"]
```

Each stage can run one or more jobs. Independent jobs can execute in parallel to cut wall-clock time, while dependent jobs wait for upstream outputs.

### Checkout

Fetch the exact commit under test. For pull requests, inspect changes per repository policy, including merge previews where supported by the CI platform.

### Setup Toolchain

Install or select exact versions of the JDK, compilers, parser generators, runtimes, package managers, and tools. Pin versions in project configs.

### Restore Dependencies

Download dependencies and restore caches. Declare explicit package sources and use lockfiles or version constraints to ensure repeatable runs.

### Build and Test

Build language components and run unit, parser, semantic, and integration tests.

### Validate DSL Programs

Analyze sample DSL files and repository programs using the exact compiler/runtime being built.

### Package and Publish Gate

Produce releasable artifacts. Publishing or deploying proceeds only after passing quality gates and approvals.

## 5. Establishing Consistent Build Environments

A common CI pitfall is drift between CI runners and developer workstations—such as mismatched JDKs, differing parser generator versions, or locale/line-ending shifts altering golden files.

Specify explicitly:

- JDK or runtime versions.
- Parser generator and compiler versions.
- Package manager versions.
- Operating system or container images.
- Locale, timezone, and encoding.
- Permitted environment variables.
- Dependency download rules.
- Cache and artifact handling.

For Java projects, pin the toolchain in build config and configure CI to follow it rather than relying on runner defaults.

### Encoding and Line Endings

DSLs may contain Vietnamese text, Unicode, escape sequences, or parser-sensitive newlines. Standardize CI on UTF-8 and enforce repository line-ending rules.

If the parser tracks UTF-16 offsets while fixtures or generators measure bytes, include Unicode characters in tests to expose mismatches.

## 6. Building Grammars, Lexers, and Parsers

When grammars are managed as source, CI must confirm the parser generates and compiles cleanly.

Typical steps:

1. Validate grammar syntax with the parser generator.
2. Run the pinned parser generator version.
3. Build generated lexers and parsers.
4. Compile visitors, listeners, or adapters.
5. Run parser tests on valid and invalid inputs.
6. Verify AST or parse-tree golden fixtures if used.

### Parser Fixtures

A fixture suite can cover:

- Minimal valid DSL.
- Each major language construct.
- Operator precedence and associativity expressions.
- Nested blocks.
- Comments, strings, and escape sequences.
- Unicode and newlines.
- Missing tokens or closing delimiters.
- Invalid tokens.

For example:

```text
# valid
rule "active-order" {
    when order.total >= 100
    then notify("ops")
}

# invalid
rule "broken" {
    when order.total >=
}
```

CI can feed each fixture to the parser and assert parse status, diagnostic kinds, and expected error spans.

Never assert merely that the parser did not crash; a parser might accept invalid syntax or build a malformed AST while crash-only tests pass.

## 7. Semantic Validation for DSL Programs

Parsers check syntax; semantic analyzers verify meaning—do names exist, do types match, are references valid, and are domain rules satisfied.

CI should maintain representative DSL fixtures covering:

- Valid symbol references.
- Undefined symbols.
- Compatible and incompatible data types.
- Required properties.
- Enum values.
- Business limits.
- Imports and module resolution.
- Variable scoping and shadowing.
- Conflicting configs or duplicate declarations.

For example:

```text
service "catalog" {
    replicas = 3
    region = "ap-southeast"
}
```

Valid fixtures must pass parsing and semantic checks; invalid fixtures must produce expected diagnostics. CI can assert diagnostic codes and source ranges rather than brittle localized message strings.

### Running the Validator in CI Mode

A DSL CLI can provide a command such as:

```bash
dslc validate examples/
```

The command should return a non-zero exit code on blocking errors. Warnings can map to warnings or errors per repository policy. Machine-readable output lets CI publish annotations or reports.

## 8. Testing the Compiler and Code Generation

Compilers may emit JavaScript, Java, SQL, bytecode, or config formats. CI must ensure emitted code preserves DSL semantics.

### Golden Tests

Golden tests store expected outputs for given inputs and compare compiler outputs against baselines.

For example:

```text
input: examples/shipping.dsl
expected: golden/shipping.generated.js
```

Golden tests catch unintended codegen regressions. When outputs change intentionally, review diffs and update golden files alongside the code change.

### Semantic Checks

String comparisons alone miss cases where multiple generated forms share semantics. Complement golden tests by:

- Parsing generated code with a target-language parser.
- Executing generated code in runtime tests.
- Comparing outputs against an interpreter.
- Checking source maps or debug metadata.
- Verifying no unsafe or invalid target constructs were emitted.

### Deterministic Output

If identical inputs and toolchains yield varying outputs across runs, golden tests and caches become unreliable. Control map ordering, timestamps, absolute paths, random seeds, and non-deterministic metadata.

## 9. Runtime and Integration Testing

Unit tests verify isolated parts. Integration tests prove the parser, semantic analyzer, compiler, and runtime work together properly.

An end-to-end test can:

1. Read a DSL file.
2. Parse into an AST.
3. Run semantic analysis.
4. Compile or interpret.
5. Execute in a test runtime.
6. Compare results against expected outputs.
7. Verify diagnostics and source mappings if applicable.

For example:

```text
Input DSL:
    calculate discount for order "A-100"

Expected:
    discount = 10%
    status = "eligible"
```

Tests should use mock data and service stubs rather than live production systems. When databases are required, spin up isolated test databases cleaned up per job.

### Testing Isolation and Resource Limits

If the runtime supports sandboxing, CI can test:

- Timeouts firing when deadlines expire.
- Memory caps being enforced.
- File access outside the workspace being denied.
- Unauthorized network calls being blocked.
- Missing capabilities being rejected.
- Worker crashes not bringing down the coordinator process.
- Temporary data cleanup.

Run these tests on runners that support the actual isolation mechanisms.

## 10. Testing Language Servers and Tooling

If the DSL provides a Language Server, CI should test the editor-facing protocol.

Key test suites:

- LSP initialization and capability negotiation.
- Opening, editing, and closing documents.
- Diagnostics on valid and invalid text.
- Completions across varying contexts.
- Hover, definition, references, and rename if supported.
- Unicode position encoding.
- Cancellation and rapid document edits.
- Workspace indexing and cache invalidation.

Completion tests can trigger right after a dot and assert fields matching the receiver type. Diagnostic tests should check codes, severities, and source ranges.

If the language server runs out-of-process, CI can launch it in a test harness, exchange JSON-RPC messages, and assert responses.

## 11. Code Quality and Static Analysis

CI can run formatters, compiler warnings, linters, static analyzers, and dependency checks.

Common checks:

- Formatting compliance.
- Unused imports or dependencies.
- Type errors and compiler warnings.
- Static analysis on Java or host implementation code.
- API compatibility checks.
- Dependency license and vulnerability policies.
- Up-to-date generated source verification.

Static analysis of compiler code is distinct from semantic validation of DSL programs. Keep both layers clear:

- Is the compiler implementation correct and secure?
- Are input DSL programs valid per grammar and semantics?

## 12. Example CI Workflow

An illustrative workflow using GitHub Actions (adjust syntax to match your build tool and layout):

```yaml
name: DSL CI

on:
  pull_request:
  push:
    branches:
      - main

jobs:
  build-and-validate:
    runs-on: ubuntu-latest

    steps:
      - name: Checkout
        uses: actions/checkout@v4

      - name: Set up Java
        uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: "21"

      - name: Build
        run: ./gradlew build

      - name: Validate DSL examples
        run: ./gradlew validateDslExamples

      - name: Run integration tests
        run: ./gradlew integrationTest

      - name: Package
        run: ./gradlew assemble
```

This is a structural example. Tasks like `validateDslExamples` and `integrationTest` must actually exist in your project's build scripts rather than being assumed.

### Splitting Jobs

Pipelines can split into parallel jobs:

- Build and static analysis.
- Parser and semantic tests.
- Runtime integration.
- DSL examples validation.
- Packaging artifacts.

Independent jobs run concurrently. Where jobs consume generated parsers or build artifacts, declare job dependencies and pass artifacts explicitly.

## 13. Running CI on Pull Requests

Pull requests are the ideal place to catch issues before merging.

CI can:

- Execute required checks.
- Report check statuses.
- Attach test reports.
- Annotate failing lines directly.
- Upload generated artifacts for reviewer inspection.
- Track build durations and diagnostic counts.
- Block merges when required checks fail.

### Source-Location Annotations

When validators emit structured diagnostics with file, line, column, and severity, CI providers can display inline annotations inside the diff.

Example machine-readable output:

```json
{
  "severity": "error",
  "code": "DSL-NAME-004",
  "message": "Property region not found",
  "file": "examples/deploy.dsl",
  "line": 4,
  "column": 5
}
```

CI adapters translate this into platform-native annotations. Locations outside the diff still appear in logs or summary reports.

### Required Checks

Teams can mandate that build, parser tests, semantic validation, and integration tests pass prior to merge. Flaky checks or those calling external services need clear handling so they do not block merges randomly.

## 14. Caching to Speed Up Pipelines

Building compilers or language servers takes time due to dependencies, parser generation, indexing, and compilation.

Caches can store:

- Package dependencies.
- Build tool caches.
- Generated parsers when safely reusable.
- Incremental compilation outputs.
- Workspace indexes or prepared test fixtures.

### Cache Keys

Cache keys must capture every factor affecting cached outputs:

- Operating system and architecture.
- JDK or compiler version.
- Lockfiles and dependency declarations.
- Build configuration.
- Grammar or schema version if caching parsers/indexes.
- Code generator tool version.

Overly broad keys risk serving stale artifacts after grammar or toolchain updates; overly narrow keys lower cache hit rates.

### Caches Are Not Sources of Truth

If caches miss or corrupt, the build must rebuild cleanly from source and declared dependencies. Never depend on cached files that cannot be regenerated from a clean checkout.

## 15. Artifacts and Traceability

Artifacts are outputs saved after a pipeline run, such as:

- Compiler binaries or packages.
- Runtime libraries.
- Language server executables.
- Generated parsers.
- Code generated from examples.
- Test and coverage reports.
- Documentation bundles.
- Source maps or debug symbols.

Tag artifacts with commit SHA, compiler version, DSL version, toolchain, and build metadata so teams can trace any binary back to its exact sources.

### Artifacts vs. Publishing

CI builds and archives artifacts for review. Publishing pushes artifacts to registries or distributes them to users. Deploying rolls them out to live environments. Separate these three actions cleanly because their risks and permissions differ.

### Retention

Avoid retaining every artifact forever. Apply retention policies by type: keep PR artifacts briefly and release artifacts longer per release policy.

## 16. Managing Secrets and Permissions in CI

Pipelines may require tokens to pull private dependencies or publish packages. Keep secrets out of DSL samples, source code, and logs.

Principles:

- Supply secrets only to jobs that genuinely need them.
- Use narrowly scoped, short-lived tokens.
- Never run publish-privileged jobs on untrusted pull request code.
- Separate build/test permissions from release permissions.
- Never print environment variables or secrets in logs.
- Use protected environments or approval gates for publish/deploy.
- Revoke unused tokens.

### Pull Requests from Forks

Forked pull requests may contain modified code or workflows from external contributors. Do not expose write-scoped secrets to jobs running untrusted PR content; run build and test jobs with minimal privileges.

## 17. Dependency and Supply Chain Checks

Compilers and language servers depend on parser generators, runtime libraries, plugins, and external packages. Compromised dependencies threaten DSL correctness and security.

CI can check:

- Whether lockfile edits are intentional.
- Whether dependencies have pinned versions and trusted sources.
- Whether vulnerability scanners flag policy violations.
- Whether licenses comply with policy.
- Whether artifacts trace back to dependency versions.
- Whether generated code or plugins originate from trusted sources.

When using vulnerability scanners, define which severity thresholds fail builds and review alerts carefully rather than treating every alert identically.

## 18. Reproducible Builds

A **reproducible build** creates identical artifacts from identical sources, dependencies, and toolchains under defined build conditions.

For DSLs, reproducibility matters greatly when compilers generate parsers, sources, packages, or target binaries.

Factors to control:

- Toolchain versions.
- Dependency lockfiles.
- Deterministic ordering of files and symbols during emission.
- Variable timestamps and metadata.
- Absolute runner paths.
- Locale, timezone, and encoding.
- Random seeds if applicable.
- Build-influencing environment variables.

If artifacts differ across builds from unchanged sources, find and eliminate the variance before trusting checksums or caches.

## 19. Quality Gates and Failure Policies

A **quality gate** is a condition a pipeline must satisfy before advancing to the next stage or permitting a merge/release.

Examples:

| Gate | Sample Condition |
|---|---|
| Build | Compiler and language server build cleanly |
| Parser | All mandatory parser fixtures pass |
| Semantic | Zero semantic errors in examples |
| Runtime | Mandatory integration tests pass |
| Compatibility | No unplanned public DSL compatibility breaks |
| Security | No findings above policy threshold |
| Coverage | Meets agreed threshold if enforced |
| Release | Artifacts signed and approved |

Avoid arbitrary thresholds just to look strict; give every gate a clear rationale and owner.

### Warnings and Errors

Development builds may tolerate warnings while releases enforce zero new warnings. In DSLs, deprecation warnings matter because older programs will need migration in upcoming releases.

Keep compiler implementation warnings, DSL program warnings, and dependency scanner alerts distinct.

## 20. Compatibility Testing for DSLs

DSLs often have long-lived programs written by users across versions. Compiler updates can break parsing or alter behavior for legacy programs.

CI can maintain compatibility fixtures:

- Examples from earlier DSL versions.
- Anonymized customer sample programs.
- Representative production configurations.
- Files using deprecated syntax.
- Fixtures targeting older schema versions.

Run them through the new compiler to verify:

- Parsing still succeeds.
- Semantic checks pass or emit expected migration warnings.
- Generated outputs change only intentionally.
- Runtime behavior preserves contracts.
- Diagnostics clearly flag breaking changes.

If the DSL declares versions in source, test fixtures against their declared version semantics.

## 21. Validating Documentation and DSL Examples

Readers frequently copy doc examples straight into real projects. Broken samples erode trust rapidly.

Tag executable code blocks with metadata or store examples as fixture files so CI can:

1. Parse.
2. Run semantic validation.
3. Compile or execute in a test environment where appropriate.
4. Assert expected outputs or diagnostics.

Not every code block is a full program—unclosed expressions or pseudocode snippets must not be tested as valid fixtures. Clearly distinguish illustrative snippets from runnable samples.

## 22. Build Matrices and Multi-Environment Testing

If the compiler supports multiple OSes, runtimes, or backends, CI can use build matrices across key combinations.

For example:

```yaml
strategy:
  matrix:
    os:
      - ubuntu-latest
      - windows-latest
    java:
      - "17"
      - "21"
```

Exhaustive matrices consume time and compute. Run primary combinations on every commit, and run broader combinations on schedules or pre-release.

If the DSL generates multiple targets, test every supported backend—passing JavaScript output never guarantees SQL or Java backends work.

## 23. Flaky Tests and CI Stability

A **flaky test** passes and fails intermittently with unchanged code. Common culprits:

- Time or timezone dependencies.
- Shared mutable state across parallel tests.
- Unstable networks or external services.
- Non-deterministic file or collection ordering.
- Race conditions in the language server.
- Shared workspaces or temp files across tests.
- Runner timeouts set too tightly.

In DSLs, tests flake when runtimes read live clocks, use unseeded randomness, hit unstubbed services, or share mutable parser caches.

Remedies:

- Keep tests isolated with deterministic data.
- Inject fake clocks or fixed seeds where appropriate.
- Isolate temp directories per test.
- Avoid real network calls in unit tests.
- Capture sufficient logs and artifacts for diagnosis.
- Never mask flaky tests with blind infinite retries.

Retries reduce transient noise but never fix root causes.

## 24. Monitoring Pipeline Performance

Slow CI slows integration cadence and delays bug fixes. Measure job durations to locate bottlenecks.

Useful metrics:

- Checkout and dependency restore times.
- Parser generation time.
- Compilation time.
- Test suite durations by category.
- DSL example validation time.
- Artifact packaging time.
- Cache hit/miss rates.
- Test and fixture counts.
- Flaky test rates.
- Time from push to feedback.

Run fast unit tests early and schedule heavier integration or compatibility suites later or conditionally, while keeping critical pre-merge checks mandatory.

## 25. CI for Monorepos and Multi-Module DSLs

A monorepo can house the compiler, runtime, language server, plugins, and multiple DSL example suites. Pipelines must understand cross-module dependencies.

Techniques include:

- Build-tool dependency graphs.
- Path-based change detection.
- Module-level test suites.
- Shared dependency caches.
- Contract tests between compiler and runtime.
- Scheduled or pre-release full integration runs.

Path filtering avoids wasting runs on unrelated edits. Still, edits to shared cores like AST, grammar APIs, or runtime interfaces impact many modules—ensure dependency mappings trigger all affected jobs.

## 26. Release Pipelines and Deployment

Once CI verifies changes, a release pipeline can:

1. Generate version tags and release notes.
2. Build artifacts from the exact verified commit.
3. Re-run mandatory checks on the release candidate.
4. Generate checksums and signatures per policy.
5. Publish packages to registries.
6. Update versioned documentation and metadata.
7. Deploy to staging.
8. Run smoke tests against sample DSLs.
9. Wait for approvals if required.
10. Deploy to production and monitor.

For DSL compilers or runtimes, check migrations prior to rollout. Where multiple DSL program versions run concurrently, define compatibility policies and rollback plans.

Never grant pull request check jobs permission to publish to production; restrict release rights to protected workflows, branches, and environments.

## 27. Complete Example Pipeline for a DSL Project

A generalized pipeline structure might look like:

```yaml
stages:
  - validate
  - build
  - test
  - package

validate-format:
  stage: validate
  script:
    - ./gradlew checkFormatting

build-language-tools:
  stage: build
  script:
    - ./gradlew buildLexer buildParser buildCompiler

parser-tests:
  stage: test
  script:
    - ./gradlew parserTest

semantic-tests:
  stage: test
  script:
    - ./gradlew semanticTest

dsl-examples:
  stage: test
  script:
    - ./gradlew validateDslExamples

runtime-integration:
  stage: test
  script:
    - ./gradlew runtimeIntegrationTest

package:
  stage: package
  script:
    - ./gradlew assemble
  artifacts:
    paths:
      - build/distributions/
```

This illustrates a GitLab CI structure. Replace task names and artifact paths with what the project actually provides. Whether using GitHub Actions, GitLab CI, Jenkins, or another system, the principles of stages, dependencies, permissions, and artifacts remain the same.

## 28. Common CI Integration Pitfalls

**Building only the compiler without validating DSL programs.** The compiler compiles cleanly while grammar or semantic updates break user programs. Maintain DSL fixtures and integration suites.

**Using runner-default toolchains.** JDK or parser generator versions drift unexpectedly. Pin tool versions in project config.

**Skipping generated parsers.** Grammar updates fail to regenerate or build generated sources. Enforce generation and compilation in the pipeline.

**Auto-updating golden files without review.** Silently blesses broken outputs. Always review diffs before updating baselines.

**Testing against production services.** Produces flaky runs and risky side effects. Use test doubles and stubs.

**Omitting toolchain and grammar from cache keys.** Reuses stale parsers or indexes. Include every input affecting cached artifacts in cache keys.

**Over-permissive PR jobs.** Untrusted PR code could leak secrets. Separate build/test privileges from publish/release privileges.

**Untraceable artifacts.** Cannot identify which commit or toolchain produced a package. Attach build metadata and checksums.

**Missing compatibility suites.** Language changes break legacy DSLs unnoticed. Retain versioned fixtures and test migrations.

**Hiding flaky tests with retries.** Intermittent bugs persist unfixed. Gather evidence and eliminate root causes.

**Emitting only unstructured logs.** Forces authors to hunt manually for failing lines. Emit structured diagnostics and annotations when possible.

## 29. Process for Implementing CI for a DSL

An implementation sequence can follow these steps:

1. Inventory compiler, grammar, runtime, language server, schemas, plugins, and DSL fixtures in the repo.
2. Map inter-module dependencies and changes affecting DSL users.
3. Pin toolchains, dependencies, and build environments.
4. Set up checkout, dependency restore, and properly keyed caching.
5. Run formatting, static analysis, and grammar/parser builds.
6. Run unit tests across lexer, parser, AST, semantic analyzer, and compiler.
7. Validate sample DSL programs and compatibility fixtures.
8. Run runtime, codegen, and language server integration tests.
9. Publish diagnostics, test reports, coverage, and generated artifacts.
10. Configure required checks and quality gates on pull requests.
11. Separate build/test permissions from publish/deploy rights.
12. Manage secrets, dependency scanning, and artifact provenance.
13. Monitor pipeline durations, cache hits, and flaky tests.
14. Cut release candidates, verify compatibility, and deploy under approval policies.
15. Evolve the pipeline alongside grammar, runtime, and repo changes.

## 30. Self-Check Questions

1. What is CI, and how does it benefit DSL projects?
2. How does Continuous Integration differ from Continuous Delivery and Continuous Deployment?
3. Why must pipelines validate DSL programs rather than only building the compiler?
4. What stages commonly appear in a DSL CI pipeline?
5. What kinds of fixtures should test grammars, lexers, and parsers?
6. What does semantic validation add beyond parser tests?
7. What are the advantages and risks of golden tests?
8. How do you test code generation and runtime integration?
9. Why should language servers have protocol tests in CI?
10. Which factors belong in cache keys?
11. What metadata do artifacts need to trace back to sources and toolchains?
12. Why should forked pull requests never receive write-scoped secrets?
13. How do reproducible builds help compilers and generated artifacts?
14. What is a quality gate, and how should failure conditions be chosen?
15. What kinds of regressions do compatibility fixtures catch?
16. Where do flaky tests usually originate, and how are they fixed?
17. When should you use path-based job selection versus a full build?
18. Design a CI pipeline for a DSL featuring a grammar, compiler, runtime, language server, and sample suite, specifying stage order and merge-blocking conditions.

CI integration enables DSL projects to verify changes consistently from grammar through programs and runtime. With reproducible environments, thorough tests, readable diagnostics, traceable artifacts, and controlled release privileges, teams can integrate changes frequently with much higher confidence.
