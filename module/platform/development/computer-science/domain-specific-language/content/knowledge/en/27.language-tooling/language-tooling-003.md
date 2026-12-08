# Checker

When using a **Domain-Specific Language (DSL)**, authors need to know whether their program is valid before passing it to a compiler, runtime, or deployment environment. A DSL file may contain syntax errors, reference non-existent symbols, use incompatible data types, or violate business domain rules. A **checker** is a tool that accepts DSL source or artifacts, analyzes them, and reports any detectable issues.

For example, consider a DSL describing a service configuration:

~~~text
service "orders-api" {
    replicas = 0
    memory = "512Mi"
    network = "backend"
}
~~~

This source may be syntactically valid, yet `replicas = 0` may violate a domain rule if services require at least one replica. A checker can catch that error before the configuration is deployed.

A checker can run as a command-line command, an IDE feature, a CI pipeline step, a library embedded in an application, or a remote verification service. Regardless of the interface, the shared goal is to produce well-founded conclusions about the source, explain errors at the right locations, and help users fix them.

## 1. What is a Checker?

A **checker** is a tool that analyzes DSL programs or configurations to determine whether they satisfy defined rules. Depending on its scope, a checker may verify:

- Lexical and syntactic structure.
- Names, scopes, modules, and symbol references.
- Data types, function signatures, and type conversions.
- Constraints among components.
- Domain-specific business rules.
- Dependency graphs, configurations, and deployability.
- Quality conventions such as naming, structure, or feature usage.
- Certain security risks and unsafe configurations.

Checkers often reuse the frontend of a compiler or language server: lexer, parser, AST, symbol table, type checker, and semantic model. The main difference lies in how the tool organizes results, configures rules, presents diagnostics, and integrates into development workflows.

### 1.1. A Checker is More Than a Parser

A parser verifies whether source conforms to the grammar and can produce an AST. A checker can use the parser as an initial step, then inspect issues requiring semantic or project-wide understanding.

For example:

~~~text
let timeout: Integer = "fast"
~~~

The grammar may accept the declaration, yet the type checker detects that a String value is incompatible with Integer.

Another example:

~~~text
service "api" {
    network = "missing-network"
}
~~~

Property names and types may be valid, yet the checker must look up the project model to determine whether the network actually exists.

### 1.2. Static and Dynamic Checkers

- **Static checker:** analyzes source or artifacts without executing the entire program.
- **Dynamic checker:** checks behavior at runtime or when real data arrives.
- **Hybrid checker:** combines static analysis with information from schemas, registries, or target environments.

In configuration and rule DSLs, most errors should be caught statically before deployment. Certain conditions depending on databases, live permissions, or runtime data can only be confirmed at later stages.

## 2. Why Does a DSL Need a Checker?

DSLs are often used by domain experts who are not necessarily compiler specialists. A good checker helps them spot issues in familiar domain terms rather than forcing them to decipher internal parser or runtime errors.

A checker delivers several benefits:

- **Early feedback:** catches errors before building, deploying, or running workflows.
- **Contextual explanation:** pinpoints the relevant resource, rule, field, or dependency.
- **Standardized rules:** enforces the same policies on personal machines, IDEs, and CI.
- **Fewer operational errors:** blocks misconfigurations or invariant violations prior to deployment.
- **Collaboration support:** provides consistent diagnostics in pull requests and pipelines.
- **Automation:** validates batches of files, projects, or repositories.
- **DSL evolution support:** flags usage of legacy features or constructs slated for deprecation.

For example, instead of merely reporting a type mismatch, a checker specialized for an infrastructure DSL might report:

~~~text
services/api.dsl:4:16
error DSL204: Field 'replicas' must be at least 1.
Current value: 0.
~~~

Domain-oriented messages help authors understand what needs fixing and why the rule exists.

## 3. Distinguishing a Checker from Related Tools

DSL development tools can share a parser and semantic model while serving different purposes.

| Tool | Primary Responsibility | Output |
|---|---|---|
| Lexer | Converts characters into tokens | Token stream |
| Parser | Checks grammar and builds structure | AST or syntax diagnostics |
| Semantic analyzer | Resolves names, types, and semantics | Semantic model and diagnostics |
| Checker | Organizes, runs, and presents checking rules | Pass/fail status, warnings, and errors |
| Linter | Detects convention, readability, or suspicious pattern issues | Warnings, suggestions |
| Formatter | Standardizes source presentation | Formatted source |
| Compiler | Translates source into executable artifacts | Bytecode, IR, or executable |
| Test runner | Executes tests and compares against expected results | Test report |

Boundaries may overlap. A CLI named `dsl check` may invoke the parser, semantic analyzer, linter, and domain validator. What matters is documenting which rule groups execute and what guarantees the results provide.

### 3.1. Checker and Compiler

A compiler must reject source that cannot produce a valid artifact. A checker can run ahead of the compiler and operate in a check-only mode without emitting code.

For example:

~~~text
dsl check project/
dsl build project/
~~~

The `check` command can emit diagnostics without writing build outputs. The `build` command can invoke the same frontend and halt if blocking compilation errors exist.

### 3.2. Checker and Linter

A checker may include lint rules, but the two categories of findings should remain distinct:

- Semantic errors or contract violations that render the program invalid.
- Quality warnings highlighting hard-to-maintain or potentially flawed constructs.

For instance, referencing a non-existent resource is typically an error; a variable name violating a naming convention might be a warning. If every warning fails the build, users may struggle to separate true errors from recommendations.

## 4. Layers of Checking

A DSL checker can organize rules into multiple layers. Not every project needs all of them.

### 4.1. Lexical Checking

Detects invalid characters, literals, or tokens:

~~~text
let name = "unfinished
~~~

Common issues:

- Unclosed strings.
- Invalid escape sequences.
- Disallowed characters.
- Malformed number literals.
- Incomplete comments or delimiters.

### 4.2. Syntax Checking

Detects source that does not match the grammar:

~~~text
if condition
    runTask()
~~~

If the DSL requires curly braces for blocks, the parser can report a missing opening brace.

### 4.3. Name and Scope Checking

Verifies that names are declared and accessible:

~~~text
step deploy {
    after package
}
~~~

If no `package` step exists, the checker reports an undefined reference. It can also detect duplicate names, ambiguous references, or private symbol access.

### 4.4. Type Checking

Verifies compatibility of operands, assignments, and function calls:

~~~text
let retries: Integer = "three"
~~~

The checker can report that a String cannot be assigned to an Integer.

### 4.5. Structure and Relationship Checking

A component may be valid in isolation yet invalid when examined alongside others:

~~~text
step A { after B }
step B { after A }
~~~

If a workflow requires an acyclic dependency graph, the checker must build the graph and detect cycles.

### 4.6. Domain Rule Checking

For example:

- Replica count must be greater than 0.
- End date must follow start date.
- Discount rate must fall within allowed bounds.
- Resources must belong to the appropriate environment.
- A state may only transition to valid next states.

These rules often cannot be expressed completely via a general grammar or type system.

### 4.7. Security and Policy Checking

A checker can detect:

- Secrets hardcoded directly in source.
- Forbidden capabilities.
- Permissions broader than policy allows.
- Images or dependencies outside an allowlist.
- Paths risking traversal outside the workspace.
- Configurations using unapproved algorithms or protocols.

Static checkers can only catch patterns and metadata known to them. They do not replace actual runtime access enforcement.

### 4.8. Style and Maintainability Checking

For example:

- Rule names not following conventions.
- Overly long blocks.
- Unused variables.
- Duplicated configurations.
- Continued use of deprecated features.
- Conditions that are always true or always false.

These rules usually produce warnings or hints depending on project policy.

## 5. Checking Pipeline

A checker should organize steps according to dependencies among analyzed data.

~~~mermaid
flowchart TD
    A[Input files and configuration] --> B[Discover project]
    B --> C[Load schemas and dependencies]
    C --> D[Lex and parse]
    D --> E[Build AST]
    E --> F[Resolve names and types]
    F --> G[Build project and domain model]
    G --> H[Run validation rules]
    H --> I[Run lint and policy rules]
    I --> J[Collect diagnostics]
    J --> K[Format and sort results]
    K --> L[CLI / IDE / CI output]
~~~

### 5.1. Project Discovery

The checker identifies files to check, the project root, manifests, modules, and configuration. Clear rules are needed for file patterns, excluded directories, and files outside the workspace.

### 5.2. Loading Schemas and Dependencies

Some DSLs need schemas, catalogs, packages, or resource metadata to resolve names and check types. The checker must resolve dependency versions and handle missing or incompatible dependencies.

### 5.3. Source Analysis

The lexer and parser build the AST. The semantic analyzer adds bindings and types. If one file has syntax errors, the checker can still process independent files and produce diagnostics for analyzable sections.

### 5.4. Running Rules

A rule engine or specialized visitors traverse the AST/semantic model to verify invariants. Each rule should have a stable ID, description, default severity, and source location.

### 5.5. Aggregating Results

Diagnostics from multiple phases are normalized, sorted, and converted to an output format suited for CLI, IDE, or CI.

## 6. Checker Inputs

A checker can accept a single file, a list of files, a project directory, or built artifacts.

### 6.1. Single File

~~~text
dsl check rules/pricing.dsl
~~~

Suitable when editing an individual file. The checker may still need to load project context if the file references other modules.

### 6.2. Project or Workspace

~~~text
dsl check .
~~~

The checker discovers manifests, source files, schemas, and dependencies. This mode fits CI and full-project verification.

### 6.3. Multiple Specified Files

~~~text
dsl check services/*.dsl schemas/*.schema
~~~

If the CLI supports globs, pattern expansion rules across operating systems and handling of paths with spaces must be defined.

### 6.4. Data via stdin

~~~text
cat rules/pricing.dsl | dsl check --stdin --language dsl
~~~

Stdin is useful for editors, scripts, or external integrations. The checker needs a language mode or project context when no file path is available.

### 6.5. Compiled Artifacts

A checker can validate manifests, dependencies, capabilities, or bytecode structures. This differs from source checking; the output must clarify whether source or artifacts are being checked.

## 7. Configuring the Checker

Checkers usually have project-level configuration so team members apply the same rules.

Illustrative config file:

~~~yaml
checker:
  version: 1
  include:
    - "src/**/*.dsl"
    - "schemas/**/*.schema"
  exclude:
    - "build/**"
    - "vendor/**"
  rules:
    undefined-resource: error
    unused-variable: warning
    deprecated-feature: warning
    hardcoded-secret: error
  maxDiagnostics: 500
~~~

The actual schema depends on the checker. Configurations should be versioned so tools can verify compatibility when formats evolve.

### 7.1. Configuration Sources

A checker can take configuration from:

- Built-in tool defaults.
- Project configuration files.
- User configuration files.
- CLI arguments.
- Environment variables in CI environments.
- APIs when embedded in an application.

Precedence must be documented. For example, CLI flags may override project config, and project config overrides defaults.

### 7.2. Include and Exclude

Include determines which files to check; exclude skips files like generated output, caches, or vendor dependencies. The checker should avoid accidentally skipping critical sources due to overly broad globs.

### 7.3. Severity Overrides

Users can change the severity of certain rules:

~~~yaml
rules:
  unused-variable: off
  missing-description: info
  invalid-permission: error
~~~

Configuration should not allow disabling mandatory safety checks if the deployment system relies on them. Organizational mandatory policies can be separated from customizable lint rules.

### 7.4. Per-Directory Configuration

In monorepos, subdirectories may carry their own configurations. The checker needs to determine which config applies to each file, how inheritance works, and how conflicts are resolved. Child configs should not inadvertently weaken mandatory project- or organization-level policies.

## 8. Diagnostics

A **diagnostic** is a record describing an issue discovered by the checker. A good diagnostic provides enough information for users to locate the source and understand the problem.

Common fields:

| Field | Meaning |
|---|---|
| code | Stable ID of the rule or error |
| severity | Error, Warning, Information, or Hint |
| message | Description of the issue |
| file/URI | Document containing the issue |
| range | Start and end position |
| source | Name of checker or subsystem |
| relatedInformation | Related locations |
| tags | E.g., deprecated or unnecessary |
| data | Internal metadata for quick fixes or resolution |

For example:

~~~text
services/api.dsl:4:16
error DSL204: Field 'replicas' must be at least 1.
  Current value: 0.
  Rule: service-replica-range
~~~

### 8.1. Accurate Locations

The checker should point to the offending token or expression. For errors involving multiple declarations, related information can point to other declarations or dependencies.

Duplicate symbol example:

~~~text
rules.dsl:20:6
error DSL101: Duplicate rule name 'shipping'.

Related location:
rules.dsl:4:6
First declaration is here.
~~~

### 8.2. Stable Error Codes

Codes like `DSL101` or `undefined-resource` enable:

- Severity configuration.
- Controlled suppression.
- IDE documentation links.
- CI error classification.
- Tests asserting the exact rule.

Do not use line numbers or execution order as IDs because they shift when content or analysis order changes.

### 8.3. Messages and Fix Suggestions

Messages should describe the violated condition, the current value when helpful, and possible fixes. Suggestions should not assert a single fix if the checker lacks sufficient context.

### 8.4. Related Information

An error can involve multiple locations. For example, a dependency cycle should indicate the edges or steps forming the cycle. Related information lets users trace the entire relationship rather than seeing only the final node.

## 9. Severity and Blocking Policies

Checkers typically classify results by severity:

- **Error:** violation making the source or artifact invalid under policy.
- **Warning:** potential mistake, risk, or discouraged usage.
- **Information:** useful details not necessarily requiring action.
- **Hint:** minor suggestions or improvement opportunities.

A CLI may support thresholds:

~~~text
dsl check --fail-on error
dsl check --fail-on warning
~~~

`--fail-on error` returns a failing exit code if errors occur. `--fail-on warning` also fails when warnings appear. Distinct exit codes should be defined for checker config errors, file read errors, or internal errors so CI can tell them apart.

### 9.1. Severity and Confidence

Severity describes the importance of an issue; confidence describes how certain the finding is. A checker may emit a low-confidence warning for a suspicious pattern. Severity should not be used to mask uncertainty.

### 9.2. Mandatory Policies

Some rules mandated by an organization must always remain active, such as checking for secrets or dangerous permissions. Mandatory policies should be separated from custom style rules so users cannot accidentally disable critical checks via local config.

## 10. Checker CLI

A command-line interface is a standard way to run a checker in terminals, scripts, and CI.

A CLI might look like:

~~~text
dsl check [paths...]
    --config <path>
    --format <text|json|sarif>
    --fail-on <error|warning|none>
    --rule <rule-id>
    --exclude <glob>
    --stdin
    --quiet
    --verbose
~~~

These options are design examples. The CLI should align with the build, format, and test commands of the DSL toolchain.

### 10.1. Exit Codes

Illustrative convention:

| Exit code | Meaning |
|---:|---|
| 0 | Check completed with no diagnostics exceeding threshold |
| 1 | Errors or diagnostics exceeding the fail-on threshold |
| 2 | Invalid configuration or CLI arguments |
| 3 | Unable to read files or required dependencies |
| 4 | Internal checker error |

This is an illustrative convention. Tools should publish stable exit codes so scripts and CI do not have to parse message strings.

### 10.2. Human-Readable Output

Text output suited for humans:

~~~text
Checking project: inventory

src/stock.dsl:12:8  error DSL204  replicas must be at least 1
src/order.dsl:31:4  warning DSL310  deprecated field 'legacyCode'

2 diagnostics: 1 error, 1 warning
Check failed.
~~~

Output should be stably sorted by file, line, column, and rule code so diffs across runs are easy to read.

### 10.3. Quiet and Verbose

Quiet mode may print only diagnostics and a minimal summary. Verbose mode can show project discovery, dependency loading, and phase timings. Verbose output must not leak secrets or sensitive content.

## 11. Machine-Readable Output

Checkers often need to emit results for IDEs, dashboards, or CI to read automatically.

### 11.1. JSON

For example:

~~~json
{
  "tool": {
    "name": "dsl-checker",
    "version": "2.3.0"
  },
  "filesChecked": 18,
  "diagnostics": [
    {
      "code": "DSL204",
      "severity": "error",
      "message": "Field 'replicas' must be at least 1.",
      "file": "services/api.dsl",
      "range": {
        "start": { "line": 3, "character": 15 },
        "end": { "line": 3, "character": 16 }
      }
    }
  ]
}
~~~

JSON schemas need explicit versioning and encoding rules. When adding fields, maintain backward compatibility if other tools consume the output.

### 11.2. SARIF

SARIF is an interchange format for static analysis results, commonly used to integrate findings into code scanning platforms. A checker can map rule IDs, severities, locations, related locations, and remediations into SARIF.

When emitting SARIF, define the base URI, rule metadata, and severity mappings. Do not merely rename a JSON file to `.sarif`; produce a schema-compliant structure.

### 11.3. Do Not Mix Logs with Results

If CI reads JSON from stdout, interleaved debug logs can render the output unparseable. You can enforce:

- stdout contains machine-readable results.
- stderr contains progress and logs.
- Exit code indicates the overall outcome.

This discipline ensures reliable integration.

## 12. Integrating the Checker with IDEs and Language Servers

A checker can supply a shared engine for both the CLI and the Language Server. IDEs require fast feedback and should recheck only source affected by changes.

### 12.1. Live Diagnostics

When a document changes, the language server can:

1. Receive the text document notification.
2. Update the document snapshot.
3. Parse and perform semantic analysis.
4. Execute applicable rules.
5. Push diagnostics to the client.

### 12.2. Incremental Checking

Instead of re-running across the entire project after every keystroke, the checker can use a dependency graph and cache:

- Changing a literal may affect only the current expression or block.
- Renaming a symbol may affect every reference.
- Modifying a schema may affect multiple dependent files.
- Changing project config may invalidate many cached results.

### 12.3. Debouncing and Cancellation

IDEs may send rapid consecutive edits. The checker should support cancelling stale work and delaying briefly before reanalyzing. Results from an older document version must never overwrite diagnostics for a newer version.

### 12.4. Separating Server and CLI Diagnostics

The CLI may check the entire repository and CI policies. The language server may run a fast subset of rules on open files. Both should share the same core rule implementations and configuration to prevent unexplained discrepancies.

## 13. Checker in CI/CD

CI typically runs the checker on commits or pull requests to block errors before merging or deploying.

Pipeline example:

~~~mermaid
flowchart TD
    A[Checkout source] --> B[Install pinned checker]
    B --> C[Resolve dependencies]
    C --> D[Run DSL checker]
    D --> E{Diagnostics pass policy?}
    E -->|No| F[Fail pipeline and publish report]
    E -->|Yes| G[Build or package]
    G --> H[Deploy stage]
~~~

A sample command:

~~~text
dsl check . --format sarif --fail-on warning
~~~

### 13.1. Pin Checker Versions

CI should use a fixed checker version or controlled version range. Always pulling the latest version can cause the same commit to yield different results depending on when it runs.

### 13.2. Cache Dependencies

The checker may require schemas or packages. CI can cache dependencies by lockfile or manifest hash. Caches must invalidate when versions change.

### 13.3. Blocking Merges by Policy

Policies may forbid merging if:

- Any error exists.
- Security-category warnings exist.
- New warnings increase relative to a baseline.
- Mandatory rules are suppressed.

Do not rely solely on total diagnostic counts if new errors must be distinguished from legacy debt.

### 13.4. Baselines

For repositories with many historical warnings, a checker can support baselines to track existing findings and block only new ones. Baselines should bind to rule IDs, files, and finding fingerprints—not just line numbers, since lines shift.

Baselines should not become a way to hide new errors or ignore severity changes. Establish processes for updating and reviewing baselines.

## 14. Rule Engine and Rule Structure

A checker can use a statically registered rule set or an extensible rule engine.

Each rule should define:

- Stable ID.
- Name and description.
- Category.
- Default severity.
- Version or deprecation status.
- Execution conditions.
- Analysis logic.
- Diagnostic generation logic.
- Quick fix if safely fixable.

Example metadata:

~~~yaml
id: service-replica-range
category: domain
defaultSeverity: error
description: Replica count must be positive.
requires:
  - typed-ast
  - service-schema
~~~

### 14.1. Visitor Pattern

A rule can traverse the AST using a visitor:

~~~text
visitServiceDeclaration(node):
    value = constantValue(node.replicas)

    if value is known and value < 1:
        report(
            code = "service-replica-range",
            range = node.replicas.range,
            message = "Replica count must be at least 1."
        )
~~~

Visitors fit rules tied to specific node types. Project-wide checks such as dependency cycles require building graphs or project indexes rather than visiting nodes individually.

### 14.2. Rules with Dependencies

A rule may need the AST, type information, symbol table, or external schemas. The checker should declare dependencies so rules run only once required data is ready.

For example:

| Rule | Required Data |
|---|---|
| Missing delimiter | Token stream or parser |
| Undefined symbol | Scopes and symbol table |
| Invalid assignment | Typed AST |
| Dependency cycle | Project dependency graph |
| Unknown resource | Resource catalog |
| Deprecated field | Schema/version metadata |

### 14.3. Standalone vs. Cross-File Rules

Standalone rules can run in parallel per file. Cross-file rules require the full project model. The checker should separate the two for proper scheduling and caching.

## 15. Plugins and Custom Rules

Some checkers let organizations or users add custom rules.

Custom rules can:

- Enforce custom naming conventions.
- Apply architectural policies.
- Ban specific capabilities.
- Verify mandatory metadata.
- Check organization-specific business rules.

A rule API might look like:

~~~text
registerRule({
    id: "company-required-owner",
    phase: "domain",
    severity: "error",
    visit(node, context) {
        if node is ServiceDeclaration and node.owner is missing:
            context.report(node.range, "Service must declare an owner.")
    }
})
~~~

This is an illustrative API. An actual contract must define versions, node types, project model read access, and permission boundaries.

### 15.1. Plugin Trust Boundaries

Plugins executing inside the checker process can access that process's resources. Do not load plugins from arbitrary sources without a trust policy. You can use:

- Package allowlists.
- Version pinning and checksums.
- Signatures or trusted registries.
- Process isolation for untrusted plugins.
- Timeouts and quotas.

### 15.2. Plugin Compatibility

The checker must define a plugin API version. When changing the AST schema or context API, a compatibility layer or version bump may be needed so older plugins do not fail silently.

## 16. Quick Fixes and Autofixes

Some diagnostics can include automated fixes.

For example, the checker detects a deprecated property and knows its replacement:

~~~text
legacyTimeout = 30
~~~

A quick fix can suggest:

~~~text
timeout = 30
~~~

### 16.1. Quick Fix

A quick fix is an edit proposed for the user to choose. It can apply one or more text edits, add imports, or update structures.

### 16.2. Autofix

Autofix applies changes without per-finding user confirmation. Only auto-apply fixes when the outcome is deterministic and does not alter semantics unexpectedly.

### 16.3. Safe and Unsafe Fixes

Fixes can be classified as:

- **Safe fix:** formatting change or proven equivalent transformation.
- **Potentially unsafe fix:** logic change requiring user review.
- **Suggestion only:** checker lacks enough context to generate a reliable patch.

### 16.4. Post-Fix Verification

After applying autofixes, the checker should re-analyze affected regions to verify that diagnostics were resolved and no new errors were introduced. If multiple fixes overlap in the same source range, define precedence rules or decline automatic application.

## 17. Suppression and Controlled Exceptions

Sometimes a finding is a false positive or an exception has been approved. The checker can allow suppression:

~~~text
// checker:disable-next-line legacy-field
legacyField = "compatibility-mode"
~~~

Or file-based configuration:

~~~yaml
ignore:
  - rule: legacy-field
    path: "migration/**/*.dsl"
    reason: "Temporary compatibility during migration"
~~~

### 17.1. Requirements for Suppression

Suppressions should:

- Target specific rules only.
- Have the narrowest possible scope.
- Include a reason when policy requires it.
- Be reportable in output.
- Support expiration or periodic review.

### 17.2. Do Not Arbitrarily Suppress Parser Errors

A syntax error can prevent later phases from understanding source structure. Ignoring a diagnostic does not make the source valid. Suppression only alters reporting or policy enforcement for a finding; it does not fix program semantics.

### 17.3. Suppressing Mandatory Policies

Security or compliance rules may disallow source-level suppression. If exceptions are needed, require approval at the policy or repository level instead of arbitrary inline comments.

## 18. Project and Dependency Checking

DSL checkers often need to look beyond a single file.

For example:

~~~text
module orders {
    import shared.money
    use shared.money.Decimal
}
~~~

The checker needs to:

- Resolve module paths.
- Confirm packages exist.
- Verify version compatibility.
- Detect forbidden import cycles.
- Verify symbols are exported.
- Validate schemas or API dependencies.

### 18.1. Lockfiles and Reproducibility

If the DSL uses versioned packages or schemas, the checker should rely on a lockfile or pinned dependency manifest for stable outcomes.

### 18.2. External Registries

The checker may fetch metadata from a registry. Use caching, timeouts, and clear messages when a registry is unreachable. Do not treat network failures as proof that a package does not exist.

### 18.3. Offline Mode

Offline mode uses existing dependency caches without making network calls. If metadata is missing, the checker must clearly report which checks could not complete instead of returning a full pass.

## 19. Checkers and Schema Validation

Many configuration DSLs have schemas defining fields, types, and constraints.

Conceptual schema example:

~~~yaml
type: Service
fields:
  replicas:
    type: Integer
    minimum: 1
    maximum: 100
  memory:
    type: MemorySize
    required: true
  network:
    type: NetworkReference
    required: true
~~~

A checker can use the schema to verify:

- Whether fields exist.
- Whether required fields are declared.
- Whether values match expected types.
- Whether values lie within ranges.
- Whether enums contain chosen values.
- Whether references point to valid resources.
- Whether pairs of fields satisfy cross-field constraints.

### 19.1. Schema Validation vs. Domain Validation

Schema validation typically checks the shape and constraints of individual objects. Domain validation can check complex relationships across multiple objects or states.

For example, a schema confirms `network` is a string. A domain checker goes further to verify that the network exists in the environment and the service is permitted to use it.

### 19.2. Schema Versions

The checker must know which schema version the source uses. A field valid in a newer schema might not exist in an older one. Do not validate source against an unknown schema and draw definitive conclusions.

## 20. Policy and Security Checking

A checker can integrate policy rules to prevent risky configurations before deployment.

For example:

~~~text
service "admin-api" {
    public = true
    authentication = "none"
}
~~~

A policy might require public services to enable authentication.

Common rule categories:

- No hardcoded secrets.
- No wildcard permissions.
- No images from unknown sources.
- No unencrypted endpoints.
- No filesystem writes outside allowed directories.
- No debug mode enabled in production.
- No unapproved dependency versions.

### 20.1. Static Policy vs. Runtime Enforcement

The checker analyzes source/config to predict configuration properties. The runtime or deployment platform must still enforce actual permissions. For instance, a checker can verify that declared policy does not request dangerous privileges, but it cannot guarantee the process will not be granted extra privileges externally.

### 20.2. Secret Detection

Checkers can detect patterns resembling tokens or passwords. However, pattern-based detection has false positives and false negatives. Never print full secret values in diagnostics or logs; simply indicate the location and suggest moving to a secret manager.

## 21. Performance and Incremental Checking

A large project checker may process thousands of files. Designs must balance completeness with response time.

### 21.1. Dependency-Based Caching

You can cache:

- Tokens/ASTs by file content hash.
- Semantic models by AST and dependency version.
- Schema metadata by version.
- Rule results by node or project snapshot.

When a file changes, invalidate only results depending on the altered content or symbols.

### 21.2. Parallel Execution

Independent files can be parsed and checked with local rules in parallel. Steps depending on the project index must wait for shared data. Checkers must avoid unsafe mutable state sharing across workers.

### 21.3. Prioritizing Open Files

In an IDE, open files can be checked first for fast feedback. Full-project analysis can run in the background and update diagnostics afterward.

### 21.4. Limiting Diagnostics

A single parser error can trigger cascading errors. The checker can cap diagnostic counts or use error recovery to avoid massive outputs. When a limit is reached, report that results were truncated by policy rather than letting users assume only that many issues exist.

### 21.5. Timing Measurements

The checker can report per-phase statistics:

~~~text
Project discovery:       45 ms
Dependency loading:     120 ms
Parsing:                310 ms
Semantic analysis:      420 ms
Domain validation:      180 ms
Total:                1,075 ms
~~~

Statistics help locate bottlenecks without guessing. Do not enable detailed profiling by default if it noticeably affects output or performance.

## 22. Quality and Reliability of a Checker

A checker is itself software that requires testing. A passing result does not mean every possible bug has been caught; it means only that the executed rules found no violations under current inputs and configuration.

### 22.1. Unit Tests for Rules

Every rule should have:

- Valid source examples producing no diagnostics.
- Violating source examples producing exact diagnostics.
- Accurate diagnostic locations.
- Correct severity and rule IDs.
- Edge cases.

### 22.2. Golden Diagnostics

Expected diagnostic outputs can be saved and compared against actual results. Golden tests help catch changes in messages, ranges, and ordering.

### 22.3. Integration Tests

Test entire projects with real modules, schemas, and dependencies to verify that phases coordinate correctly.

### 22.4. Regression Tests

Every fixed bug should have a reproducible input preventing the bug from returning.

### 22.5. Negative Tests

Test malformed inputs such as corrupted files, invalid URIs, missing dependencies, mistyped configs, or incompatible plugins. A checker must not crash or report false passes on abnormal inputs.

### 22.6. Testing Output Formats

JSON/SARIF must validate against their schemas. Exit codes, stdout/stderr separation, and diagnostic ordering must remain stable per the CLI contract.

## 23. APIs for Embedding a Checker

Beyond a CLI, a checker can expose an API for host applications to integrate.

Pseudocode example:

~~~typescript
const checker = createChecker({
  configPath: "dsl-check.yml",
  failOn: "error"
});

const result = await checker.checkProject("./workspace");

for (const diagnostic of result.diagnostics) {
  console.log(formatDiagnostic(diagnostic));
}

if (!result.passed) {
  process.exitCode = 1;
}
~~~

The API should define:

- How to create and dispose checker instances.
- Configuration and dependency resolvers.
- Input types: file, text snapshot, or project.
- Cancellation/progress handling.
- Stable diagnostic structures.
- Custom rule registration.
- Thread-safety and concurrent call semantics.
- Version compatibility.

### 23.1. Do Not Couple the API to the CLI

The CLI should be an adapter invoking the checker engine. If rule logic resides inside command handlers, IDEs or embedded applications struggle to reuse it and risk producing divergent results.

### 23.2. Immutable Project Snapshots

The API can accept immutable project snapshots so a check run observes a consistent state of sources and configs. This prevents files changing mid-phase from causing inconsistent results.

## 24. Workflow for Using a Checker in a Project

A common workflow:

1. Install or select a checker version.
2. Create a project configuration file and enable needed rules.
3. Run the checker on edited files.
4. Fix errors and review warnings.
5. Use quick fixes for safe edits.
6. Run the checker on the whole project before committing.
7. Run the same policy in CI.
8. Save machine-readable reports when needed for code scanning.
9. Review suppressions and baselines periodically.
10. Upgrade checker versions in a controlled manner and review new diagnostics.

For example:

~~~text
dsl check src/rules/
dsl check . --format json --fail-on error
dsl check . --format sarif --fail-on warning
~~~

Exact commands depend on the tool. What matters is that developers and CI share the same configuration, dependency versions, and blocking thresholds.

## 25. End-to-End Example: Checker for a Workflow DSL

Consider the source:

~~~text
workflow "release" {
    step build {
        command = "build.sh"
    }

    step test {
        command = "test.sh"
        after build
    }

    step deploy {
        command = "deploy.sh"
        after publish
        retries = 0
    }
}
~~~

The checker can run these layers:

1. Parser validates block and property structure.
2. Name resolution checks `build`, `test`, `deploy`, and the `publish` reference.
3. Type checking validates that `command` is a String and `retries` is an Integer.
4. Domain validation detects that step `publish` does not exist.
5. Domain validation detects that `retries` must be at least 1.
6. Graph validation checks for dependency cycles once references are valid.

Diagnostics might look like:

~~~text
release.dsl:15:15
error WF102: Step 'publish' is not declared in workflow 'release'.

release.dsl:16:19
error WF205: 'retries' must be at least 1.
Current value: 0.
~~~

The checker should not report cycles on an incompletely resolved graph if missing references make graph structure unreliable. Independent checks can proceed while skipping rules that depend on invalid data.

## 26. Common Design Pitfalls

| Mistake | Consequence | Remedy |
|---|---|---|
| Checking only syntax | Name, type, and business errors slip through | Add semantic and domain validation |
| Mixing warnings with errors | Users struggle to see what blocks builds | Define severities and fail thresholds |
| Rules without stable IDs | Configs and CI break when messages change | Use stable rule codes |
| Text-only output | Hard to integrate with IDEs/CI | Provide schema-backed JSON or SARIF |
| Logs mixed into JSON stdout | Machine consumers fail to parse output | Separate stdout and stderr |
| Checking one file ignoring project context | Misses dependencies or references | Support project check mode |
| Uninvalidated caches | Stale results used after source changes | Track dependencies for each result |
| Running all rules after parser errors | Generates misleading cascading diagnostics | Use recovery and dependency gating |
| Autofixes altering semantics | Can break programs | Classify safe/unsafe fixes and re-check |
| Overly broad suppressions | New errors get hidden | Limit scope, require reasons and review |
| Uncontrolled plugins | Checker may execute untrusted code | Version pinning and trust policies |
| Unpinned checker versions in CI | Results drift over time | Pin checker and dependency versions |
| Unmanaged baselines | Technical debt lingers indefinitely | Use fingerprints, owners, and review workflows |
| Passing when dependencies are missing | Gives false sense of safety | Report incomplete or environment errors |

## 27. Process for Designing a DSL Checker

When building a new checker, you can follow these steps:

1. **Identify check targets:** single file, project, workspace, or artifact.
2. **List rule categories:** lexical, syntax, name, type, domain, policy, and style.
3. **Determine required data:** AST, symbol table, type model, schemas, dependency graph, or environment metadata.
4. **Design the pipeline:** order phases by dependencies and allow skipping rules lacking required data.
5. **Define diagnostic schema:** rule ID, severity, message, source range, and related information.
6. **Build a rule registry:** metadata, configuration, dependencies, and lifecycle per rule.
7. **Design interfaces:** CLI, API, Language Server, or CI adapter.
8. **Define exit codes and output formats:** keep contracts stable for automation.
9. **Design suppression and autofix:** restrict scope and ensure traceability.
10. **Integrate project/dependency resolver:** support multi-file projects and version pinning.
11. **Optimize incremental and parallel analysis:** only when workload demands it.
12. **Test:** unit tests, golden diagnostics, integration, regression, and failure cases.
13. **Document policies:** explain rules, severities, configs, and how to handle findings.

A checker should start with essential rules that deliver clear value to users. The rule set can expand once the diagnostic contract, configuration, and testing setup are stable.

## 28. Criteria for a Good Checker

A good checker yields actionable results: it points to exact locations, explains violated rules, separates errors from warnings, and reports which parts could not be checked due to missing data. It behaves consistently in terminals, IDEs, and CI, and never turns an incomplete check into a passing status.

Key questions:

- Does the checker inspect files, projects, or artifacts?
- Which checking layers are executed?
- Which rules require schemas, dependencies, or external metadata?
- Do diagnostics have stable rule IDs and source ranges?
- How are severities and exit codes defined?
- Does the CLI provide machine-readable output?
- Do the IDE and CI share the same rule engine?
- Does incremental checking invalidate caches accurately?
- Are autofixes and suppressions properly controlled?
- Do plugins and custom rules have trust/version policies?
- When dependencies are unavailable, does the checker report incomplete or pass?
- Can results be reproduced using pinned checker versions and configs?

A checker is the tool layer that helps DSL users verify whether their source satisfies syntax, semantics, and policies prior to use. When its pipeline, rules, diagnostics, configuration, and integrations are clearly designed, the checker becomes a cohesive part of DSL development, review, and deployment workflows.
