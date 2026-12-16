# Inspecting Coding Standards, Bug Patterns, Dependencies, and Architectural Boundaries

Continuous code quality inspection needs to clarify **what is being checked and why**. A pipeline that only runs a linter or only counts coverage is not enough to catch every risk. Code quality also depends on whether code follows team conventions, whether it contains error-prone implementation patterns, whether external libraries are safe and suitable, and whether modules respect designed architectural boundaries.

These four scopes complement one another. Coding standards keep code consistent and readable; bug-pattern checks uncover constructs likely to fail at runtime; dependency checks assess risks from external libraries and components; architectural boundary checks keep modules depending in the right direction and communicating across defined contracts. Teams should embed appropriate checks into commits, pull requests (PRs), and CI using rules, quality profiles, and quality gates, then track results on new code for evidence-based improvement.

## 1. The four inspection scopes

| Scope | Core question | Example issues | Common checks |
|---|---|---|---|
| Coding standards | Does the code follow conventions and stay maintainable? | Confusing variable names, unused imports, inconsistent formatting, non-idiomatic API usage | Formatters, linters, static rules, and project-specific rules |
| Bug patterns | Can code structures cause runtime defects? | Unhandled nulls, missing resource cleanup, swallowed exceptions, wrong boundary conditions | Static analysis, testing, bug-detection rules, and data-flow checks |
| Dependencies | Are external components safe, managed, and appropriate? | Vulnerable libraries, unsupported versions, unexpected transitive dependencies | Dependency manifest/lockfile analysis, Software Composition Analysis (SCA), policy license checks |
| Architectural boundaries | Do modules depend in the right direction and obey contracts? | Domain calling database adapters directly, dependency cycles, accessing another module's internals | Architecture tests, import/package checks, dependency rules, and module graph analysis |

Do not treat the four scopes as four separate tools that must run identically in every project. Choose tools by language, architecture, risk level, and feedback cost. Some checks can run right in the IDE or pre-commit; others require the full repository, lockfiles, build metadata, or fresh vulnerability feeds, making them better suited for CI.

## 2. Coding standards inspection

Coding standards are the set of conventions enabling multiple people to read, edit, and review the same codebase. This scope usually includes formatting, naming, import organization, language usage rules, error handling conventions, and function- or class-level design guidelines.

### What to check

- **Formatting:** indentation, braces, line breaks, commas, and expression layout. Automated formatters are generally far better than asking reviewers to debate whitespace.
- **Naming and structure:** variable, function, class, and module names should reflect responsibility; avoid cryptic abbreviations or vague names like `data`, `manager`, or `helper` without context.
- **Language and API usage:** detect unused imports, unread variables, suspicious casts, deprecated APIs, or discouraged library usage.
- **Maintainability:** overly long functions, too many parameters, deep nesting, or unclear responsibilities. Complexity metrics help locate areas to examine, though they do not automatically dictate how to refactor.
- **Project conventions:** e.g., requiring immutable data types in certain layers, standardizing logging practices, or forbidding direct calls to an internal API from the UI layer.

Automate rules that have clear interpretations and depend little on personal preference. Formatters handle layout; linters and static analyzers handle rules determinable via syntax or semantics. Reviewers spend their time on design choices, business correctness, and readability that tools struggle to judge.

For example, a rule may forbid leaving unused imports:

```typescript
import { calculateTax } from "./tax";
import { formatCurrency } from "./currency";

export function showTotal(total: number): string {
  return formatCurrency(total);
}
```

If `calculateTax` is unused, a linter can detect it and ask to remove the import. This is a straightforward error that can provide immediate feedback on the developer's machine. Meanwhile, deciding whether `showTotal` should handle tax calculation or only currency formatting requires design and business context review.

### Avoid turning coding standards into a preference list

Each rule should have a specific goal: reducing bugs, increasing consistency, or lowering maintenance cost. Before enabling a rule, the team should answer what the rule detects, which languages and directories it targets, its impact, whether valid cases get false positives, and what the suggested fix is. Purely aesthetic conventions should be delegated to a formatter when possible, avoiding noisy PR warnings.

## 3. Bug pattern inspection

Bug patterns are code constructs or API usages that commonly lead to incorrect behavior under certain conditions. Static analysis can spot many cases without running the program; testing remains essential to confirm behavior against real data and environments.

Common bug pattern categories:

1. **Null values and boundary conditions:** dereferencing null/undefined, out-of-bounds access, assuming strings or collections are never empty, mishandling zero or negative values.
2. **Resources and lifecycles:** opening files, sockets, streams, transactions, or locks without releasing them on every path; holding resources longer than necessary.
3. **Exceptions and error outcomes:** catching exceptions too broadly and ignoring them, returning default values that mask errors, or logging without propagating the error to a handler.
4. **Concurrency and shared state:** updating shared data without proper synchronization, creating race conditions, holding locks too long, or mutating shared state across threads.
5. **Queries and data handling:** concatenating raw input directly into queries, mishandling encodings, skipping input validation, or failing to bound input sizes.
6. **Control flow:** unreachable conditional branches, inverted conditions, missing cases, or loops that fail to progress toward termination.

Example of releasing a resource in all cases:

```typescript
async function loadConfig(path: string): Promise<string> {
  const file = await openFile(path);
  try {
    return await file.readText();
  } finally {
    await file.close();
  }
}
```

The `finally` block ensures closing the file is still invoked whether reading succeeds or throws an error. Static rules can catch some paths missing cleanup; testing and execution-flow review verify appropriate handling for the specific API.

Not every warning is a real bug. A rule may not understand guarantees provided by a framework or earlier checks. When seeing a warning, inspect the code location, data flow, execution conditions, and API contract. If it is a false positive, document the rationale and restrict suppression strictly to the exact line or code block. Never turn off an entire rule for a single special case.

## 4. Dependency inspection

Applications typically rely on third-party libraries, frameworks, plugins, and tools. Each dependency brings in code and a chain of sub-dependencies. Therefore, code quality evaluation must cover external components the application uses.

### Aspects to review

- **Disclosed vulnerabilities:** match dependency names and versions against vulnerability feeds used by SCA tools. Assess severity, affected versions, and whether the application actually invokes the risky code path.
- **Versions and supportability:** identify libraries that are outdated, end-of-life, or missing critical patches. The newest version is not always best; weigh compatibility and breaking API changes.
- **Transitive dependencies:** inspect libraries pulled in indirectly. One direct dependency can add many transitive components not explicitly declared by the developer.
- **Origin and reproducibility:** use trusted registries, pin versions appropriately, and store lockfiles where the ecosystem supports them. Builds from the same commit should resolve the same dependency graph according to project policy.
- **Licenses and usage policy:** if the organization has licensing requirements, verify license types and distribution obligations before introducing a dependency into the product.
- **Necessity:** evaluate whether the dependency is truly needed, could be replaced by built-in functionality, and whether its maintenance cost matches its benefit.

For instance, a direct library might depend on an outdated compression package. When SCA reports a vulnerability in that transitive package, the team must trace which dependency pulls it in, patched versions, upgrade feasibility, and build/test impact. Simply removing a direct library just because its name appears in a warning may fail to solve the issue if another dependency still pulls in the same transitive package.

### Triaging and acting on dependency alerts

Do not handle every alert purely by a single score. Combine feed severity, exploitability in how the application uses the library, exposure level, patched versions, and update deployability. A critical vulnerability in a component reachable from external input usually takes higher priority than an alert unrelated to real usage configuration; however, conclusions must rely on evidence and the organization's risk-acceptance process.

If an immediate upgrade is not possible, record the affected dependency, reason for delay, mitigations, owner, and review date. Do not create blanket exceptions for all dependencies or ignore reports just to turn the pipeline green.

## 5. Architectural boundary inspection

Architectural boundaries define which modules may depend on which modules, where business logic belongs, and how components communicate. A codebase can pass formatters and have zero null warnings yet still be hard to maintain if layers call across arbitrarily or every module touches the database directly.

### Common violations

- **Wrong dependency direction:** the domain layer depends directly on web frameworks or database adapters, making core logic hard to test and infrastructure hard to replace.
- **Dependency cycles:** module A needs B while B needs A; changing one module can ripple into the other and complicate initialization order.
- **Internal encroachment:** a module accesses classes or packages considered private implementation details of another module instead of using its public API.
- **Misaligned cohesion/responsibilities:** a module packs unrelated features, or a single business change forces edits across layers unnecessarily.
- **Bypassing contracts:** callers ignore interfaces, schemas, or compatibility rules provided by a module.

Example with a layered architecture, where dependency flow can be specified as:

```mermaid
flowchart TD
    UI[UI Layer] --> APP[Application Layer]
    APP --> DOMAIN[Domain Layer]
    INFRA[Infrastructure Layer] --> APPPORT[Declared ports / interfaces]
    APP --> APPPORT
    DOMAIN -. No direct dependency .-> INFRA
```

This diagram illustrates just one organizational pattern. In each project, the team must clearly define which module owns interfaces and actual dependency directions. The key is that business logic is not coupled to implementation details like frameworks or database drivers; infrastructure adapters implement interfaces defined by inner layers.

Boundaries can be automated with architecture tests, import/package rules, or dependency-graph checks. For example, an architecture check can fail if the `domain` package imports the `infrastructure` package, or if a cycle appears between modules. These checks belong in CI since they often require seeing the whole project structure. Some simple import rules can still run locally on file save.

### Expressing boundaries as verifiable rules

A good architecture rule states:

- Source and target modules or packages to which it applies.
- Dependency types allowed, forbidden, or permitted only via interfaces.
- Justified, narrowly scoped exceptions and their owners.
- How automated checks run and how to read failures when violated.

Descriptive example, not tied to any specific tool's syntax:

```yaml
architecture_rules:
  - from: domain
    may_depend_on:
      - domain
      - application_ports
    must_not_depend_on:
      - web_framework
      - database_adapters
  - from: feature_a
    must_not_depend_on:
      - feature_b_internal
```

When architecture changes intentionally, update rules and tests in the same PR to reflect the new design. Adding unexplained exceptions merely to make CI pass gradually erodes the value of rules.

## 6. Choosing scope by risk and feedback timing

Not every rule needs to run at every stage. Consider speed, result reliability, required data scope, and the cost of missing an issue.

| Timing | Appropriate scope | Goal |
|---|---|---|
| In IDE or pre-commit | Formatter, lint, coding standard rules, easily detected bug patterns, targeted tests | Fix issues immediately while the developer still has fresh context |
| On PR open/update | Static analysis on changed code, key bug-pattern checks, dependency scan, architecture tests, tests, and coverage reports | Evaluate changes against shared policy before merging |
| On main branch or scheduled | Full-repository analysis, dependency inventory, trend checks, broad test suites, and config reviews | Catch accumulated issues and risks that cannot be fully evaluated in single PRs |

For dependency checks, run fast checks when manifests or lockfiles change, and continue periodic scans to catch newly disclosed vulnerabilities after a dependency was introduced. For architecture, check the full module graph when a PR changes structure or packages; expensive checks need not re-run for pure documentation edits. However, mandatory project checks need explicit trigger rules to avoid being skipped due to overly broad file filters.

A general workflow can be structured as follows:

```mermaid
flowchart TD
    A[Code or dependency change] --> B[Fast checks: coding standards and bug patterns]
    B --> C{Local checks passed?}
    C -- No --> D[Fix and re-run]
    D --> B
    C -- Yes --> E[Commit and open/update PR]
    E --> F[CI: code analysis and tests]
    E --> G[CI: dependency scan]
    E --> H[CI: architectural boundary check]
    F --> I[Aggregate issues and metrics]
    G --> I
    H --> I
    I --> J[Evaluate quality gate]
    J --> K{Meets policy?}
    K -- No --> L[Triage, fix, or propose justified exception]
    L --> E
    K -- Yes --> M[Eligible per policy to merge]
```

In practice, pipelines may run check groups in parallel. Ensure results bind to the right commit and aggregate status never equates a skipped or missing-report step with a passing step.

## 7. Connecting inspection scopes with rules, quality profiles, and quality gates

A **rule** describes a condition to detect in code or configuration. Rules may belong to linters, static analyzers, SCA, or architecture-checking tools. A **quality profile** collects selected rules for a language, module, or analysis type, along with severities and parameters. A **quality gate** evaluates results against agreed quality criteria.

Not every tool uses these exact three terms. Some systems manage dependency rules and policies separately; some architecture checks run as build tests. Regardless of implementation, the team must align on which rules are enabled, their scope, severity levels, and conditions that block a PR.

When designing a profile, group rules by purpose:

- Coding standards: rules on syntax, language idioms, readability, and maintainability.
- Bug patterns: rules likely indicating incorrect behavior, resource leaks, edge cases, or suspicious control flow.
- Dependencies: policies on vulnerabilities, versions, sources, licenses, and disallowed components.
- Architecture: policies on dependency directions, allowed module access, and inter-component contracts.

Warning severities should reflect impact and confidence. Bugs risking data corruption or information leaks typically warrant higher priority than formatting violations. Architecture warnings may serve long-term prevention; explain why the boundary matters so the team understands and upholds the rule.

Quality gates should focus on actionable criteria, especially for new code: zero new critical issues in mandatory categories, no newly added policy-violating dependencies, no broken architectural boundaries, and meeting relevant metric thresholds like coverage or duplication. Complexity can serve as a review signal for functions or modules. Specific thresholds must be chosen by the project based on baseline and risk; no single set of numbers fits every codebase.

## 8. Tracking new code and acting on warnings with evidence

In long-lived repositories, enabling hundreds of rules across all code at once can produce massive legacy warning noise and make PRs unusable. Teams can baseline existing code and then require new changes not to add policy-violating issues. This drives gradual improvement without stalling product delivery.

When reading results, distinguish the following cases:

1. **New issue introduced by the PR:** verify the location, rule, execution path, or affected dependency; fix and re-run the corresponding check.
2. **Legacy issue outside changed areas:** record and prioritize by risk, change frequency, and impact; do not blame the current PR if there is no causal link.
3. **Legacy issue inside touched areas:** consider fixing it alongside the change if scope is reasonable, since the team already has context and is modifying that code.
4. **False positive:** provide evidence of guarantees, API contracts, or context explaining why the rule does not apply; suppressions must be narrowly scoped and easy to re-audit.
5. **Accepted exception:** state owner, rationale, impact, mitigations, and review expiration. Exceptions must be tracked and revisited when conditions change.
6. **Missing data or skipped step:** fix configuration, permissions, reporting, or trigger conditions. Missing results are not passing evidence.

Metrics such as coverage, duplication, and complexity track different dimensions of code. Coverage reflects code executed in tests; duplication flags repeated blocks as detected by the tool; complexity highlights logic with many paths or hard-to-follow flow. They do not replace dependency or architecture checks. Conversely, zero alerts from SCA or architecture tests do not prove sufficient business testing. Read each type of evidence for the exact question it answers.

## 9. Example: changing a payment feature

Suppose a PR adds a new payment method. During development, the developer runs the formatter and linter; tools detect an unused import and a conditional branch missing zero-amount handling. They fix the code and add unit tests for boundary values.

When the PR opens, CI runs static analysis and flags a bug pattern about ignoring error results from the payment service. Meanwhile, the dependency scan detects that the HTTP library in use has a version within a disclosed vulnerability range. An architecture test catches the new business module directly importing a payment provider adapter, violating the rule to call only through the payment port.

The team resolves each finding based on evidence: propagate errors to a layer that can handle them and add tests; upgrade the library to a patched version after verifying compatibility; switch the dependency to an interface owned by the domain layer and have the adapter implement that interface. CI re-runs on the updated commit, re-scanning dependencies and checking the module graph. Once mandatory checks pass and reports attach to the right commit, the PR meets the team's quality gate.

As this example shows, each scope detects a distinct class of risk. Coding standards keep changes readable; bug-pattern rules catch potentially incorrect behavior; dependency checks uncover external library risks; architecture checks protect how components depend on one another. Combining them in a continuous feedback loop lets teams catch problems close to when they arise and prioritize fixes based on real impact.
