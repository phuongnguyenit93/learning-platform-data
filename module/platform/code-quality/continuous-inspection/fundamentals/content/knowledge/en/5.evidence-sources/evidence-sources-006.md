# Architecture Testing Results and Module Boundaries

A test suite can run successfully with high coverage while the system gradually loses structure if modules depend on one another in the wrong direction. For example, a business module starts calling the database directly, a UI layer accesses another module's internal repository, or two modules form a dependency cycle. These changes may not cause unit tests to fail immediately, yet they make replacement, testing, and incremental development increasingly difficult.

Architecture testing turns design principles into rules that can be verified automatically. Its results provide evidence on dependency direction, access boundaries, contracts between modules, and other structural constraints. Within the scope of **CODE_QUALITY_CONTINUOUS_INSPECTION_FUNDAMENTALS**, this lesson covers how to collect and interpret architecture testing evidence, monitor module boundaries, and integrate appropriate rules into commits, pull requests (PRs), and CI.

## 1. Learning Objectives

After this lesson, you will be able to:

- Explain module boundaries and the types of dependencies that must be controlled.
- Distinguish architecture testing from unit tests, integration tests, and code coverage.
- Identify evidence sources such as architecture test results, dependency graphs, API contracts, and CI reports.
- Read an architecture violation by rule, source module, target module, and impact.
- Design rules to prevent wrong-way dependencies, dependency cycles, and cross-boundary access.
- Manage legacy violations, exceptions, and quality trends based on evidence.

## 2. What Is a Module Boundary?

A module is a part of a system organized around a single responsibility or a group of related capabilities. Depending on the architecture, a module can be a package, library, build project, service, bounded context, or independent deployment unit. A module boundary defines what is owned internally and what is permitted to be used externally.

Boundaries are typically expressed across several dimensions:

- **Code and dependencies:** packages, namespaces, project references, imports, and dependencies between components.
- **Public API:** interfaces, contracts, events, or endpoints that a module exposes for other parties to use.
- **Data and ownership:** which module owns database tables, schemas, state, and business rules.
- **Control flow:** which module may call which module, via which interface, and in which direction.
- **Deployment and operations:** which components are built, released, scaled, or monitored independently.

Not every project needs to split into multiple services. A modular monolith can still maintain clear boundaries if packages and projects adhere to defined APIs and dependency directions. Boundaries are meaningful when they localize changes, keep responsibilities clear, and enable isolated testing.

### Example of dependency direction

In layered or hexagonal architectures, the business module should generally not depend directly on implementation details such as web frameworks, database drivers, or vendor clients. Instead, the business module defines needed abstractions; outer-layer adapters implement those abstractions.

```mermaid
flowchart TD
    WEB[Web / API adapter] --> APP[Application]
    DB[Database adapter] --> PORT[Port / interface]
    APP --> DOMAIN[Domain]
    APP --> PORT
    PORT -. defined near application .-> APP
    DOMAIN -. does not depend on .-> WEB
    DOMAIN -. does not depend on .-> DB
```

The diagram illustrates a common principle: outer details may depend on inner abstractions, while business logic does not need to know infrastructure details. Exact dependency direction must follow the chosen architecture; a single diagram should not be applied mechanically to every system.

## 3. What Does Architecture Testing Check?

Architecture tests are automated checks confirming that code and system structure conform to published architectural rules. Rules are usually expressed as verifiable conditions over source code, bytecode, dependency graphs, build graphs, APIs, or deployment configurations.

Common check categories:

| Check category | What to verify | Violation example |
|---|---|---|
| **Dependency direction** | Modules only depend on permitted classes or components. | Domain directly imports a database adapter. |
| **Layering** | Classes in a given layer only call permitted layers. | Controller calls persistence implementation directly. |
| **Dependency cycles** | The dependency graph contains no forbidden cycles. | Module A depends on B, and B depends back on A. |
| **Public API** | Other modules only access through published contracts. | Another module imports internal classes or implementation packages. |
| **Data ownership** | A module does not directly access another module's schema or internal repository. | Billing reads Customer's internal tables directly. |
| **Technology constraints** | Only permitted components use specific frameworks or libraries. | Domain depends on a web framework. |
| **Component contracts** | Requests, responses, events, and schemas remain contract-compatible. | Producer changes a required field before consumers update. |
| **Build/deployment structure** | Project references, packages, or deployment units follow rules. | A shared library pulls in a dependency meant only for a specific app. |

Architecture tests can run on every commit or PR, just like other automated checks. Some rules perform fast static code checks; others require building or launching components to verify contracts and integration behavior.

## 4. Distinguishing Architecture Tests from Other Test Types

Testing types complement one another because they answer different questions.

| Test type | Primary question | Typical evidence |
|---|---|---|
| **Unit test** | Does a function or object behave properly given certain inputs? | Test cases, assertions, pass/fail outcomes, and logs. |
| **Integration test** | Do combined components communicate and function properly? | API call outcomes, queries, messages, logs, and test status. |
| **Contract test** | Do producer and consumer conform to the same data/communication agreement? | Contracts, schemas, compatibility results, and test reports. |
| **Architecture test** | Do code and components obey defined structure, dependency directions, and boundaries? | Architecture rules, dependency paths, module pairs, and violation results. |
| **End-to-end test** | Does a cross-system business flow complete properly? | Flow outcomes, system state, and related logs. |

Code coverage shows which code ran during tests per the tool's measurement method. High coverage does not prove module boundaries are sound. An architecture test may contain just a few rules yet catch wrong-way dependencies that thousands of unit tests miss. Conversely, passing architecture tests does not prove business logic or runtime behavior is correct.

## 5. Sources of Architecture Evidence

Do not rely on a single checkmark reading “Architecture tests passed” without knowing which rules ran and which scope was checked. A useful evidence set typically combines multiple sources.

### Architecture test results

This is direct evidence that automated architectural rules were executed. Reports should show:

- Rule name and rule purpose.
- Pass/fail status and violation count.
- Source and target components or classes creating the dependency.
- Relevant file paths, packages, or modules.
- Test version, configuration, and checked commit.
- Execution timestamp and link to detailed logs.

### Dependency graph

A dependency graph describes dependency relationships across packages, projects, modules, or services. It helps identify dependency cycles, components with excessive incoming/outgoing dependencies, and cross-boundary links. The graph is valuable when traceable to source or build metadata and generated from the exact commit.

### API and contract reports

For modules or services communicating via APIs, evidence may include OpenAPI specifications, event schemas, contract tests, backward compatibility results, and lists of affected consumers. Having API documentation alone is not enough to prove the implementation honors the contract; compare contracts against code or run corresponding tests.

### Build and module metadata

Build config files, project references, and dependency declarations express relationships at compile/build level. This is a useful source for detecting when a module pulls a forbidden dependency or a shared library depends on a specific application.

### CI reports and change history

CI provides context for results: commit SHA, PR, branch, job, tool version, build/test statuses, and artifacts. History over time shows which violations are new, which were fixed, and which modules frequently break rules.

### Architecture decisions and ownership

Architecture Decision Records (ADRs), context/container diagrams, API docs, and owner lists explain why boundaries exist, who is accountable, and which exceptions were approved. These documents are evidence of design intent; automated tests and execution reports provide evidence of current state. Cross-reference both.

## 6. Writing Module Boundary Test Rules

Good rules clearly specify source, target, dependency type, and exceptions. Avoid overly broad rules like “modules must be independent” because pass/fail cannot be determined accurately.

Examples of testable rules:

1. Domain does not import web frameworks, database drivers, or messaging clients.
2. Module `orders` only accesses the public API of `customers` and does not import `customers.internal` packages.
3. The dependency graph across business modules contains no cycles.
4. Adapters implement ports defined by application/domain following the agreed dependency direction.
5. Only the data-owning module writes directly to its corresponding schema.
6. Public API contracts must be compatible with current consumers or carry explicit version changes.

### Example with ArchUnit in Java

The snippet below illustrates an architecture test preventing domain packages from depending on adapters and infrastructure. Package names should be adjusted to match actual application structure.

```java
import com.tngtech.archunit.core.domain.JavaClasses;
import com.tngtech.archunit.core.importer.ClassFileImporter;
import com.tngtech.archunit.lang.ArchRule;
import org.junit.jupiter.api.Test;

import static com.tngtech.archunit.lang.syntax.ArchRuleDefinition.noClasses;

class ArchitectureTest {
    @Test
    void domainMustNotDependOnAdaptersOrInfrastructure() {
        JavaClasses classes = new ClassFileImporter()
            .importPackages("com.acme");

        ArchRule rule = noClasses()
            .that().resideInAPackage("..domain..")
            .should().dependOnClassesThat()
            .resideInAnyPackage("..adapter..", "..infrastructure..");

        rule.check(classes);
    }
}
```

This test checks static dependencies among imported classes. It does not verify all runtime call flows, data ownership, or communication via message brokers. Those requirements need appropriate complementary tests or controls.

### Module-level rule example

Suppose a system has three modules: `orders`, `customers`, and `payments`. The team may specify:

| Source module | Allowed to depend on | Forbidden from depending on |
|---|---|---|
| `orders` | Public API of `customers`, public API of `payments`, agreed small shared kernel. | Internal packages, repositories, or private database schemas of `customers` and `payments`. |
| `customers` | Approved shared foundation libraries. | `orders` and `payments` if design does not specify that dependency direction. |
| `payments` | Public APIs or published event contracts. | Internal implementation classes of `orders` or `customers`. |

This is only an example. Dependency direction must originate from domain boundaries and the project's architectural decisions. If two modules truly need to interact, define the contract, owner, and versioning approach rather than adding an arbitrary direct dependency.

## 7. Reading an Architecture Test Result

When an architecture test fails, treat the result as evidence requiring analysis. Do not look only at error counts or mechanically edit code per hints.

Suppose CI returns:

```text
Rule: DomainMustNotDependOnInfrastructure
Status: FAILED
Source: com.acme.orders.domain.OrderPolicy
Target: com.acme.shared.infrastructure.DatabaseConfig
Dependency: field type reference
Commit: 4f2a91c
```

Read the result in sequence:

1. **Identify the rule.** Which rule failed and what is its design goal?
2. **Identify source and target.** Which class or module creates the dependency? Is it direct or through an intermediate path?
3. **Verify via source/graph.** Open the code line, import, project reference, or dependency path to understand why the relationship exists.
4. **Assess significance.** Is this a real design flaw, misconfigured scan, auto-generated class, or approved valid exception?
5. **Choose remediation.** Move interfaces to proper abstractions, relocate implementations, use public APIs, or update rules if rules are outdated.
6. **Re-run tests.** Confirm the violation disappears and related tests still pass.

A failing result does not always mean the architecture was broken. The tool may have scanned generated code by mistake, applied an inaccurate package pattern, or failed to recognize a boundary expressed via another mechanism. However, do not label false positives just to turn the pipeline green; evidence and recorded decisions are required.

## 8. Assessing Quality of the Evidence Itself

A report is only useful when others can trace, reproduce, and understand the results. Evaluate evidence by these criteria:

| Criterion | Strong indicator | Weak indicator |
|---|---|---|
| **Provenance** | Tied to a specific commit SHA, branch, PR, and job. | Unclear which code version the report belongs to. |
| **Scope** | Clearly states modules, packages, files, dependency types, and exclusions. | Unclear what the tool actually scanned. |
| **Rules** | Includes name, description, owner, and architectural rationale. | Only shows a generic “architecture failed” message. |
| **Reproducibility** | Includes tool version, configuration, and execution command. | Only screenshots or contextless results exist. |
| **Actionability** | States source, target, dependency path, and how to open details. | Only provides a total violation count. |
| **Consistency** | Uses identical rules in IDE/CI or clearly explains differences. | Local machines and CI repeatedly give conflicting results. |
| **History** | Can compare new, fixed, and existing violations. | Every run overwrites prior results without saving trends. |

Do not use architecture test count as the sole measure. Ten clear rules with owners protecting critical boundaries can be far more valuable than hundreds of redundant rules nobody understands.

## 9. Integrating Architecture Tests into Commits, PRs, and CI

Architectural rules need regular enforcement so they do not turn into read-only documentation.

### In IDEs and pre-commit

Where tools support it, developers can run quick dependency checks for the module being modified. Pre-commit, run architecture tests appropriate for the change or at least run a local check suite with acceptable feedback time. Note that local results are only reliable when versions and configurations closely match CI.

### In pull requests

CI should run rules capable of detecting boundary changes introduced by the PR. Results must tie to the PR commit and provide links to reports. A PR may be blocked if it introduces forbidden dependencies, dependency cycles, or breaks critical contracts.

### Post-merge

Re-run checks on the main branch to confirm integration status. Retain results to track pre-existing violations, shifts in dependency counts, trends of heavily coupled modules, and exceptions requiring review.

Reference flow:

```mermaid
flowchart TD
    A[Module or dependency change] --> B[Build and architecture tests]
    B --> C{Architecture rules pass?}
    C -- No --> D[Inspect rule and dependency path]
    D --> E[Fix design or propose justified exception]
    E --> B
    C -- Yes --> F[PR review and other checks]
    F --> G[Merge]
    G --> H[Check main branch and store evidence]
    H --> I[Track module boundary trends]
```

Not every rule needs to block merges. Rules can be categorized into:

- **Blocking rules:** protect core boundaries, prevent wrong-way dependencies, dependency cycles, or severe contract breaks.
- **Advisory rules:** warn about coupling, module size, or trends needing further review.
- **Scheduled checks:** broad scans or expensive analyses run on a schedule or before releases.

Classification should reflect rule impact and reliability. If a blocking rule triggers frequent false alarms, fix the rule or scan scope; do not let the team get used to ignoring warnings.

## 10. Handling Legacy Architecture Violations

An older codebase may already hold many violations before architecture tests are introduced. Requiring all of them to be fixed in one go can create massive, risky changes. You can start with a baseline:

1. Run checks on the main branch and store the violation list by commit.
2. Verify findings, eliminate configuration errors, and classify risks.
3. Prioritize violations that invert dependency direction, break ownership, or create dangerous coupling.
4. Set a gate disallowing PRs from adding new violations across critical boundaries.
5. Create a backlog with owners, priorities, and review deadlines for legacy debt.
6. Track legacy violation counts declining and re-verify the baseline when structure changes intentionally.

Baselines must be managed transparently. Do not update baselines to mask new violations or artificially deflate metrics. When a rule changes, document rationale, impact scope, and effective date.

## 11. Exceptions and False Positives

Some exceptions can be valid, such as backward-compatible adapters during a migration phase or an external integration module needing a specific API. Exceptions must have narrow scope and sufficient information for review:

- Exempted rule and affected component.
- Technical rationale and evidence showing the exception is necessary.
- Approver or responsible owner.
- Expiration date, exit condition, or review date.
- Linked issue/backlog item if the exception is only a temporary workaround.

If a finding is a false positive, check scan algorithms, package patterns, generated code, dependency metadata, or contracts. After adjusting, re-run on the false-alarm example and related cases to avoid inadvertently loosening the entire rule.

## 12. Practical Example: Preventing Cross-Boundary Access

Suppose an application has three modules: `orders`, `customers`, and `payments`. Module `customers` owns customer data and publishes a lookup API. A PR in `orders` adds code importing `customers.internal.CustomerRepository` directly to fetch data.

Unit tests in `orders` might still pass because tests mock the repository. Integration tests might also succeed in the current environment. Yet the architecture test catches `customers`'s internal package being accessed from outside. This is evidence that the module boundary was breached.

The team resolves this by calling the published public API or adding an appropriate contract owned by `customers`. Afterward, they re-run architecture tests, contract tests, and related tests. The CI report stores the executed rule, dependency path before the fix, and outcome after the fix. Reviewers can confirm the change honors boundaries and creates no new internal dependency.

The example also shows architecture tests do not replace business tests. They protect dependency structure; unit/integration/contract tests verify component behavior and communication.

## 13. Checklist for Evaluating Architecture Evidence

### Rules and boundaries

- [ ] Every module has a defined responsibility and owner.
- [ ] Public APIs and internal packages are clearly separated.
- [ ] Dependency directions are documented and have automated verification rules.
- [ ] Dependency cycles and critical cross-boundary accesses are detected.
- [ ] Rules reflect the chosen architecture with clear rationale.

### Result quality

- [ ] Reports tie to commit, PR, tool version, and configuration.
- [ ] Includes rule name, status, source/target modules, and dependency path.
- [ ] Scan scope and exclusions are published.
- [ ] Logs, dependency graphs, or contract reports can be opened for verification.
- [ ] Results are reproducible and comparable across runs.

### Integration and improvement

- [ ] Blocking rules run in CI before merge.
- [ ] Advisory rules and scheduled checks have tracking locations.
- [ ] Legacy violations have baselines, owners, and reduction plans.
- [ ] Exceptions include rationale, approvers, and review deadlines.
- [ ] Post-merge results are retained to monitor module boundary trends.

Architecture test results are valuable when they connect a design principle to an enforceable rule and traceable evidence. When module boundaries are clearly defined, automated checks run consistently, and violations are handled transparently, teams can spot unwanted coupling earlier and keep system structure stable across changes.
