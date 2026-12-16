# Selecting Rules by Language, Version, and Application Type

A code analysis rule is only useful when it applies to the right technology and context of the code being checked. A rule designed for Java may not understand Kotlin syntax; a rule detecting web application issues may not fit an embedded program; a rule based on one framework version's API may raise false alerts or miss issues once a project upgrades. Enabling as many rules as possible does not automatically produce a good quality profile. Teams need to choose the right rules, the right language versions, and the right application types.

Within the scope of **CODE_QUALITY_CONTINUOUS_INSPECTION_FUNDAMENTALS**, this lesson guides how to build quality profiles based on language, version, runtime/framework, and application characteristics. The goal is to generate useful feedback in IDEs, commits, pull requests (PRs), and CI; and to control bugs, vulnerabilities, code smells, coverage, duplication, and complexity with criteria suited to each part of the system.

## 1. Learning objectives

After this lesson, you can:

- Explain why rules must be selected by language, version, and application type.
- Distinguish syntax version, compiler version, runtime, framework, and target API.
- Group rules by purpose and enforcement level.
- Design a base quality profile and specialized profiles for each application type.
- Verify rules using valid code examples, invalid code examples, and edge cases.
- Manage rules across language, framework, and analyzer upgrade lifecycles.
- Synchronize profiles across IDE, CI, and repositories without turning a quality gate into a mixed bag of rules.

## 2. Why should you not use one rule set for every project?

Applications written in the same language can have very different risks. A backend service processing payments cares about authentication, authorization, transactions, and concurrency. A frontend application needs to pay attention to XSS, DOM manipulation, UI state, and accessibility. An embedded program may need to control memory, integer overflow, real-time behavior, and resource limits.

Even within the same application type, language and framework versions change what constitutes valid code. A rule might rely on a deprecated API, fail to understand new syntax, or flag modern usage as wrong. Conversely, an outdated profile may fail to recognize new bug patterns.

An appropriate quality profile needs to consider at least four dimensions:

1. **Language and dialect:** Java, Kotlin, JavaScript, TypeScript, Python, C/C++, or another language; whether extensions are used.
2. **Version and target platform:** syntax version, compiler, runtime, standard library, API level, or deployment environment.
3. **Framework and libraries:** Spring, React, Angular, Node.js, Django, .NET, Android SDK, or project-specific frameworks.
4. **Application type and risk:** web frontend, API/backend, mobile, batch, data pipeline, library, desktop, embedded, distributed systems, or control software.

```mermaid
flowchart TD
    A[Repository / component] --> B[Identify language and dialect]
    B --> C[Identify version, compiler, and runtime]
    C --> D[Identify framework and target APIs]
    D --> E[Identify application type and risks]
    E --> F[Select suitable rules]
    F --> G[Verify on representative code]
    G --> H[Approve quality profile]
    H --> I[Sync IDE and CI]
```

If one dimension is ignored, the team may receive irrelevant alerts or fail to check critical risks.

## 3. Distinguishing the versions that matter

"The project uses Java 21" or "the project uses Python 3.12" is often insufficient for selecting analysis configurations. You need to know the exact environment where the code is written, compiled, and executed.

| Concept | Meaning | Impact on rules |
|---|---|---|
| **Language version / syntax level** | Syntax and language features source code is allowed to use. | Parser and rules must understand the syntax; avoid false errors on valid syntax. |
| **Compiler version** | Compiler or toolchain version used for compilation. | Can affect type resolution, annotations, macros, and compiler warnings. |
| **Target/runtime version** | Execution environment the artifact must support. | Rules need to check for APIs or features absent in the target runtime. |
| **Framework version** | Version of primary frameworks and libraries. | Rules need to understand annotations, lifecycles, APIs, and conventions of that version. |
| **Platform/API level** | Platform API level such as Android or target OS. | Rules need to recognize incompatible APIs or platform-dependent behavior. |
| **Analyzer/plugin version** | Version of the tool and rule set running. | Determines which rules are available, how analysis works, and metric definitions. |

For example, a library can be compiled with a newer compiler while needing compatibility with an older runtime. If the profile only considers the compiler version, the analyzer might miss code calling an API that does not exist in the target runtime. Similarly, an application may use modern TypeScript syntax while still needing to support browsers with limited features; checking syntax and checking runtime compatibility are two distinct tasks.

### Determining actual versions from project configuration

Do not infer versions from a developer's machine or branch name. Check the repository's authoritative configuration sources, for example:

- Java: source/target or release configuration in Maven/Gradle, toolchain, and target runtime.
- JavaScript/TypeScript: `package.json`, `tsconfig.json`, transpiler/bundler config, and list of supported runtime environments.
- Python: `requires-python` declaration, environment configuration, and runtime version in CI/containers.
- .NET: target framework in project files, SDK, and deployment runtime.
- Android: compile SDK, min SDK, target SDK, and compatible plugin/toolchain versions.
- C/C++: compiler/toolchain, standard flags, target architecture, and key build macros.

Specific files vary by ecosystem. When configurations conflict, clarify which version is the standard before adjusting the profile.

## 4. Grouping rules before enabling them

Rules should be chosen by control objective. The groups below are a reference framework; group names and severity levels may vary across analyzers.

| Rule group | Goal | Example content |
|---|---|---|
| **Correctness / Bug** | Detect potentially erroneous behavior. | Null dereference, always-true/false conditions, missing error handling, API misuse. |
| **Security** | Detect exploitable weaknesses. | Injection, XSS, path traversal, hard-coded secrets, unsafe deserialization. |
| **Reliability** | Reduce errors in resource and state handling. | Closing resources, timeouts, retries, exception handling, race conditions. |
| **Performance** | Detect inefficient resource usage. | Repeated queries, unnecessary allocations, blocking calls in sensitive paths. |
| **Maintainability / Code smell** | Keep code understandable and modifiable. | Overly complex functions, high coupling, duplicated structures hurting maintenance. |
| **Style / Consistency** | Maintain consistent coding conventions. | Naming, formatting, import order, expression style. |
| **Architecture** | Protect boundaries and dependency directions. | Layer violations, circular dependencies, internal package access. |
| **Compatibility** | Ensure code fits target platform and version. | Unsupported APIs, language features exceeding target, deprecated APIs needing replacement. |

Not every group needs the same strictness. Correctness and security rules may need high priority. Style rules should generally be automated via formatters or linters and should not clutter quality gates unless they pose significant risk.

## 5. Selecting rules by language and version

### Check support capabilities before enabling

For each rule, verify:

- Does the analyzer support the repository's language and syntax version?
- Does the rule understand the compiler/toolchain and framework in use?
- Does the rule apply to source, tests, generated code, or configuration as well?
- Does the rule require classpath, type information, build metadata, or framework models?
- Has the rule been changed, deprecated, or replaced in the current analyzer version?
- Are there examples and documentation explaining trigger conditions?

A rule may appear in the catalog yet not apply to the project's version or configuration. Check the analyzer's metadata and documentation instead of relying solely on the rule name.

### Selection examples by ecosystem

| Language / version | What to determine | Rule groups to consider |
|---|---|---|
| **Java** | Source/release level, JDK toolchain, target runtime, and framework. | Null handling, exceptions, resource lifecycle, concurrency, injection, API compatibility, and complexity. |
| **JavaScript** | Browser or Node.js environment, module format, target runtime, and transpilation. | XSS/DOM misuse, unsafe eval, promise handling, secret exposure, path handling, and dependency risk. |
| **TypeScript** | TypeScript version, compiler options, strictness, browser/Node target, and framework. | Unsafe type assertions, `any` propagation, nullability, async handling, DOM security, and API contracts. |
| **Python** | Python version, package/runtime environment, framework, and deployment type. | Unsafe deserialization, injection, secret handling, exceptions, resource management, typing, and concurrency. |
| **C/C++** | C/C++ standard, compiler, target architecture, ABI, and build flags. | Memory safety, bounds, integer overflow, undefined behavior, resource ownership, concurrency, and portability. |
| **C# / .NET** | SDK, target framework, runtime, nullable context, and deployment model. | Nullability, async/await, disposal, exceptions, serialization, authorization, and API compatibility. |

This table guides what questions to ask and which rule groups to consider; it does not assert that a specific rule is available in every analyzer. Exact names, support, and configuration must be verified against the product and version in use.

## 6. Selecting rules by application type

Language determines which syntax and APIs can be analyzed. Application type determines which risks matter in practice.

| Application type | Prominent risks | Rules and checks to prioritize |
|---|---|---|
| **Web frontend** | XSS, DOM handling, client-side data leaks, inconsistent state, accessibility. | Safe DOM/API usage, escaping, unsafe HTML, secrets in bundle, promise/error handling, accessibility lint. |
| **Backend/API service** | Authentication/authorization, injection, SSRF, data handling, concurrency, and timeouts. | Input validation, query parameterization, access control patterns, secrets/logging, resource lifecycle, error handling. |
| **Mobile app** | Device permissions, local storage, lifecycle, API compatibility, UI thread work. | Permission misuse, insecure storage, cleartext traffic, lifecycle/resources, deprecated APIs, and main-thread blocking. |
| **Data pipeline / ETL** | Schema-invalid data, data loss, duplicate processing, resources, and sensitive data. | Schema validation, unsafe deserialization, SQL/query safety, secret handling, resource cleanup, and idempotency-related checks. |
| **Library / SDK** | Backward compatibility, public APIs, dependencies, and behavior across runtimes. | Public API compatibility, deprecated APIs, nullability contracts, dependency hygiene, and portability. |
| **Batch / CLI** | Input arguments, filesystem, error handling, cleanup, and rerun safety. | Argument validation, path traversal, exit codes, resource cleanup, logging, and retry behavior. |
| **Embedded / IoT** | Memory, real-time constraints, hardware, concurrency, and resource limits. | Bounds, integer overflow, memory ownership, undefined behavior, blocking operations, and appropriate coding standards. |
| **Distributed service** | Timeouts, retry storms, message duplication, consistency, and observability. | Timeout/retry configuration, idempotency patterns, unsafe shared state, serialization contracts, and secrets/logging. |

An application may belong to multiple groups. For example, a financial data backend is both an API service and a system with high security and audit requirements. The profile needs to reflect these overlapping risks while avoiding enabling duplicate rules checking the same issue pattern.

### Example: same TypeScript, two application types

**Frontend React:** must watch out for rendering untrusted content, dangerous DOM manipulation, promise handling in event handlers, accessibility, and secrets bundled into the client bundle. Rules related to Node filesystem or server-side requests may not apply to code running in the browser.

**Backend Node.js:** must watch out for path traversal, command injection, SSRF, request handling, authorization, secrets, logging, and unhandled promise errors. UI component accessibility rules make no sense for backend modules.

Both applications can share a base TypeScript profile, then apply specialized rules according to the browser or Node.js environment.

## 7. Designing layered quality profiles

An easy-to-manage organization creates a base profile by language, then adds rule groups by version and application type.

### Language base profile

Contains rules with broad value for that language, such as common bugs, null handling, resource management, and framework-independent security rules.

### Version configuration layer

Adjusts rules based on syntax, APIs, compiler, and target runtime. May enable API compatibility checks, rules for new language features, or disable obsolete rules. If an analyzer does not support profile inheritance, the team can manage separate profiles generated from a shared source configuration.

### Framework and application type layer

Adds rules understanding frameworks, lifecycles, and environmental risks. For instance, browser profiles have DOM/XSS rules; backend profiles have request, filesystem, and server-side security rules; mobile profiles have permissions and lifecycle rules.

### Organization policy layer

Sets mandatory rules applying to all repositories, such as secret detection or critical security violations agreed upon across the organization. Avoid turning this layer into a dumping ground for personal preferences.

```mermaid
flowchart TD
    A[Language base profile] --> B[Adjust by version / runtime]
    B --> C[Rules by framework / application type]
    C --> D[Mandatory organization policy]
    D --> E[Profile applied to repository]
```

This is a logical organization. Inheritance, profile composition, or per-project profile assignment capabilities depend on the analyzer. If the tool lacks profile layering, generate equivalent effective configurations via version-controlled config files or management scripts.

## 8. Metadata to store for each rule

For the team to understand why a rule is enabled, manage at least the following information:

| Information field | Content to record |
|---|---|
| **Rule ID / name** | Stable identifier and name of the rule in the analyzer. |
| **Purpose** | Bug pattern or risk the rule intends to detect. |
| **Language / version** | Supported languages, dialects, and versions. |
| **Framework / runtime** | Relevant frameworks, libraries, or environments. |
| **Application scope** | Browser, backend, mobile, library, embedded, or other scope. |
| **Severity / category** | Issue type and default level per tool/policy. |
| **Confidence / precision evidence** | Limitations, known false-alert examples, or evaluation data if available. |
| **Parameters** | Thresholds, patterns, packages, or configuration values. |
| **Scope / exclusions** | Source sets, tests, generated code, and excluded areas. |
| **Owner / rationale** | Owning person or team and reason for applying. |
| **Validation samples** | Valid code, invalid code, edge cases, and expected outcomes. |
| **Lifecycle** | Status, changed version, deprecated status, or replacement plan. |

This information makes reviewing profile changes easier and prevents enabling/disabling rules without understanding the impact.

## 9. Choosing enforcement levels: mandatory, recommended, and advisory

Not every rule should block a merge immediately. Rules can be classified by enforcement level:

- **Mandatory (blocking):** high-impact rules with clear conditions and high confidence, such as verified critical security findings or API compatibility violations.
- **Recommended (required review):** important rules requiring a human to read context before deciding, such as high complexity in a business function or a questionable abstraction.
- **Advisory:** style, maintainability, or optimization rules whose benefit depends on context; results are used for gradual improvement.

This is the team's operational classification, not necessarily built-in status names in the tool. The quality profile decides which rules run; the quality gate decides which conditions fail the result. Both configurations are related but serve different roles.

## 10. Illustrative profile configuration example

Suppose an organization has two TypeScript components: a browser application and an API running on Node.js. Configuration can be managed along these lines:

```yaml
profile:
  language: typescript
  language_version: "<version declared by repository>"
  analyzer_version: "<verified version>"
  common_rules:
    - type_safety
    - nullability
    - unsafe_eval
    - secret_detection
  application_overlays:
    browser:
      - unsafe_dom_rendering
      - client_bundle_secret
      - accessibility
    node_api:
      - path_traversal
      - command_injection
      - ssrf
      - unhandled_promise
```

This is a hypothetical configuration to illustrate layering; rule names are not standard IDs and must be mapped to real rules in the analyzer being used. Do not copy this example directly into a pipeline without verifying the tool's catalog and configuration syntax.

## 11. Verifying a profile before broad rollout

A profile that looks reasonable on paper can still generate many false positives or miss issues. Pilot it on representative code before enabling it as a mandatory condition.

1. **Select a representative repository.** Include real languages, versions, frameworks, and application types.
2. **Prepare a known sample set.** Include invalid code examples, valid code examples, edge cases, generated code, and key internal abstractions.
3. **Run the profile in observation mode.** Collect findings, analysis duration, configuration errors, and unscanned regions.
4. **Verify alerts.** Classify true positives, false positives, and known missed issues.
5. **Make targeted adjustments.** Tune specific parameters, scopes, or rules; avoid disabling en masse.
6. **Compare before and after.** Measure useful findings, false positives, triage time, and pipeline impact.
7. **Approve the profile.** Record owner, rationale, analyzer version, and effective date.
8. **Monitor post-rollout.** Inspect early PRs and gather feedback from the development team.

### Minimum sample set

For each important rule, include at least:

- One definitely violating example to confirm the rule can detect it.
- One syntactically similar safe example to check false positives.
- One edge case involving framework wrappers, nullability, async flow, or version-specific APIs where relevant.
- Expected outcome and analyzer version used for verification.

If a rule is used to block merges, verification on representative code is even more critical. A rule with unclear precision can start in advisory mode so the team collects evidence before raising its enforcement level.

## 12. Managing source, tests, and generated code

File scope directly affects what a profile means. Distinguish:

- **Production source:** product code needing correctness, security, maintainability, and architecture checks.
- **Test source:** needs checks for test quality, assertions, setup/teardown, resources, and test-specific risks.
- **Generated code:** often handled separately if the team does not edit it directly, though the source inputs generating it must still be checked.
- **Third-party/vendor code:** usually not owned by the team; define clear policies for scanning and tracking dependencies.
- **Configuration / infrastructure code:** may need dedicated rules for YAML, Dockerfiles, Terraform, workflows, and manifests.

Do not exclude an entire directory just because one rule reports a false error on one file. Identify the narrowest pattern and verify whether team-maintained code was dropped from reports. For generated code, inspect the generator, templates, or source schemas to find issues where they can be fixed sustainably.

## 13. Managing profiles during language or framework upgrades

Upgrading languages, runtimes, frameworks, and analyzers can alter analysis results. Manage these changes under control:

1. Record the current and target versions of language, compiler, runtime, and framework.
2. Check the compatibility matrix of the analyzer and plugins against the new versions.
3. Read analyzer release notes to identify new rules, behavior changes, deprecations, or ID changes.
4. Run the new profile on the sample set and a test branch.
5. Triage new findings: real issues from new syntax/APIs, analysis method changes, or false positives.
6. Update parameters and exceptions with justification; do not ignore alerts merely because they appeared right after an upgrade.
7. Sync scanner/profile versions between IDE and CI.
8. Record the change milestone to compare trends before and after the upgrade.

If possible, separate runtime/framework upgrades from major rule changes to easily pinpoint causes when reports shift dramatically. When they must happen together, save baselines and sample results for traceability.

## 14. Syncing profiles across IDE, commits, PRs, and CI

A good profile only helps when checkpoints use consistent configurations.

| Checkpoint | How the profile is used | Goal |
|---|---|---|
| **IDE** | Plugin or local analyzer uses configuration compatible with the repository. | Fast feedback while developers write code. |
| **Pre-commit** | Local lint, formatter, and rules matching changed areas. | Catch simple errors before committing. |
| **PR / CI** | Run scanner with approved version and profile; identify correct baseline. | Evaluate new code and enforce the quality gate. |
| **Main branch** | Run full scan on agreed pipeline or schedule. | Track technical debt and overall health. |

A reference implementation flow:

```mermaid
flowchart TD
    A[Repository declares language / runtime / framework] --> B[Version-managed profile]
    B --> C[IDE and local checks]
    B --> D[CI scanner]
    D --> E[Findings per rule]
    E --> F[Policy-driven quality gate]
    F --> G[PR status and report]
    G --> H[Review, fix, and re-run]
    H --> I[Merge and main branch full scan]
```

Do not let personal machines pick different analyzer versions or profiles from CI without notice. If the IDE cannot run the exact same engine as CI, state the limitations clearly and treat CI as the authoritative check for PRs.

## 15. Distinguishing quality profiles and quality gates

Two concepts are frequently confused:

| Component | Question answered | Example |
|---|---|---|
| **Quality profile** | Which rules run and how is each rule configured? | Enable SQL injection rule, set complexity threshold, and apply framework rules. |
| **Quality gate** | Which results are considered acceptable? | No new critical vulnerabilities; new-code coverage meets agreed threshold. |

The profile determines the detection set. The gate evaluates detection results alongside metrics. A profile can generate many findings while the gate still passes if none violate blocking conditions; conversely, a gate can fail when a mandatory condition fails even with few rules enabled.

Gate thresholds need to fit the application type and risk. For example, new-code coverage can be an important condition for business-logic modules, whereas a style rule should not block merges if a formatter already standardizes it and there is no practical impact.

## 16. Implementation example for an API service

Suppose a team develops an API service in Java, running on an organization-mandated runtime and using a web framework plus a data-access library. Before selecting a profile, the team verifies:

- Source/release level and target runtime from build configuration.
- Versions of the framework, security libraries, and persistence layer.
- Modules handling authentication, authorization, sensitive data, and transactions.
- Scope of source/test/generated code.

The team builds a Java base profile checking common bugs, null handling, resource lifecycles, and complexity. Additions for the API service focus on input validation, injection, exception handling, timeouts, safe logging, and secret management. The security module has mandatory rules and dedicated sample tests. Adapter or generated-code modules receive appropriate scope configuration without overly broad exclusions.

The profile is run on a sample set containing endpoints with safe queries, risky queries, permission checks, error handling, and target-runtime-compatible code. After verifying alerts, the team places high-confidence rules into the PR gate; alerts needing review are surfaced to reviewers. Full scans on the main branch track remaining technical debt.

When upgrading the framework, the team checks rules related to new APIs and annotations, re-runs the sample set, and compares before/after results. As a result, report changes can be explained and addressed intentionally.

## 17. Common mistakes

| Mistake | Consequence | Remediation |
|---|---|---|
| Using the exact same profile for all languages. | Rules do not apply or specialized rules are missing. | Separate profiles by language and manage shared config under control. |
| Considering only compiler version. | Misses target runtime or API compatibility needs. | Specify source level, runtime, framework, and platform API. |
| Enabling every rule as blocking. | Slow pipelines, many false positives, and frequent team overrides. | Classify rules by risk, confidence, and purpose. |
| Choosing rules only by application type while forgetting language. | Analyzer may not understand syntax or frameworks. | Check language/version support first. |
| Excluding all tests or generated code without review. | Misses bugs in tests or controllable source code. | Define source sets and separate scopes by purpose. |
| Upgrading the analyzer without checking rule changes. | Unexplainable report shifts, potential FP/FN regressions. | Run sample sets and record profile versions. |
| Letting IDE and CI use different profiles. | Inconsistent results and eroded trust. | Manage config centrally and sync versions. |
| Confusing profiles with gates. | Enabling rules without understanding merge-blocking conditions. | Manage rule sets and pass/fail policies separately. |

## 18. Checklist for selecting and maintaining quality profiles

### Language and version

- [ ] Language, dialect, and source/syntax level identified.
- [ ] Compiler/toolchain and target runtime or platform identified.
- [ ] Key frameworks, libraries, and API levels identified.
- [ ] Analyzer and plugins support the versions in use.

### Application type and rules

- [ ] Application and high-risk business flows classified.
- [ ] Appropriate rules present for correctness, security, reliability, maintainability, and architecture.
- [ ] Framework and application-type rules applied in the right scope.
- [ ] Inapplicable or duplicate rules not enabled without justification.
- [ ] Blocking, review, and advisory tiers classified.

### Verification and operations

- [ ] Profile executed on representative repositories and sample sets.
- [ ] Invalid code, valid code, and edge cases exist for key rules.
- [ ] False positives and miss risks reviewed.
- [ ] Source, tests, generated code, and vendor code clearly classified.
- [ ] Profile has owner, rationale, version, and change history.
- [ ] IDE, pre-commit, PR/CI, and main branch use consistent configs.
- [ ] Process exists to review profiles upon language, framework, or analyzer upgrades.

A good quality profile is not the profile with the most rules. It is a set of rules suited to the language, version, and application type; backed by evidence that alerts are useful; clearly scoped; and maintained consistently across the entire development workflow. When selected and verified along these dimensions, teams catch problems early while keeping feedback accurate enough for developers to trust and act upon.
