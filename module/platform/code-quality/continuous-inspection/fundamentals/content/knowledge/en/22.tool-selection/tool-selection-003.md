# Roles of Checkstyle, PMD, SpotBugs, Error Prone, and ArchUnit

A Java project can use multiple code quality inspection tools simultaneously. Checkstyle detects code convention violations; PMD finds code smells and potential defects in source structure; SpotBugs analyzes bytecode for bug patterns; Error Prone adds checks directly during compilation with javac; ArchUnit checks architectural rules across packages, layers, and modules. Together they support continuous inspection, yet they answer different questions.

Choosing tools should not rely solely on rule count. Teams need to know whether a tool reads source or bytecode, whether it requires a compiler/classpath, at which stage it provides feedback, what types of findings it produces, and how results can feed into quality gates. Within the scope of **CODE_QUALITY_CONTINUOUS_INSPECTION_FUNDAMENTALS**, this lesson helps you understand the roles of these five Java tools, how they complement one another, and how to integrate them into commits, pull requests (PRs), and CI.

## 1. Learning Objectives

After this lesson, you will be able to:

- Explain the purpose and analysis model of Checkstyle, PMD, SpotBugs, Error Prone, and ArchUnit.
- Distinguish style checks, source-level static analysis, bytecode analysis, compiler-integrated checks, and architecture tests.
- Select tools based on the type of issue to detect and when feedback is needed.
- Understand the inputs, outputs, and limitations of each tool.
- Combine tools without creating excessive duplicate rules or overly slow pipelines.
- Integrate checks into Maven/Gradle, IDEs, commits, PRs, and CI.
- Manage configurations, versions, suppressions, reports, and quality gate conditions.

## 2. The Big Picture: Five Tools, Five Core Roles

| Tool | Primary Role | Typical Analysis Input | Appropriate Timing | Key Issues Detected |
|---|---|---|---|---|
| **Checkstyle** | Checks coding conventions and source structure against rules. | `.java` files, rule configuration, and language level. | IDE, pre-commit, CI. | Naming, imports, formatting, braces, layout, and conventions. |
| **PMD** | Static analysis on source/AST to find code smells and certain potential bugs. | Source code, rulesets; some rules may require type resolution. | IDE, build, CI. | Design issues, error-prone patterns, maintainability, and some performance issues. |
| **SpotBugs** | Analyzes bytecode to find bug patterns. | Compiled `.class` files and auxiliary classpath when needed. | Post-compile, CI. | Null-related bugs, bad practices, concurrency/resource patterns, and other bug patterns. |
| **Error Prone** | Checks during Java compilation with javac. | Source, compiler model, JDK, and dependency classpath. | Local build, IDE/build integration, CI compile. | API misuse and error-prone code patterns recognized by compiler-integrated checkers. |
| **ArchUnit** | Tests and enforces architectural rules via code. | Compiled classes imported into architecture tests. | Unit/architecture tests, CI. | Layer dependencies, package cycles, naming, module boundaries, and dependency direction. |

This is a classification by common role. Exact capabilities depend on versions, plugins, and configurations. For example, PMD has additional capabilities beyond basic source checks; some source-reading analyzers still require a classpath for type resolution. Consult documentation for the exact version in use before designing the pipeline.

## 3. Checkstyle – Keeping Code Conventions Consistent

Checkstyle inspects Java source against a configurable rule set. Its primary goal is helping the codebase follow agreed coding conventions so code is easier to read, review, and maintain.

### What Checkstyle Typically Checks

- Naming conventions for classes, methods, fields, parameters, and packages.
- Import ordering, unused imports, and wildcard imports per policy.
- Indentation, whitespace, braces, and block layout.
- Javadoc and certain documentation requirements.
- File, method, or line counts against configured thresholds.
- Modifiers, visibility, and certain source constructs.

For example, a team can enforce PascalCase for classes, consistent constant naming, semicolons ending statements, and grouped imports. Checkstyle catches violations right in the editor or CI.

### Inputs and Outputs

| Component | Description |
|---|---|
| Input | Java source files, Checkstyle configuration, Checkstyle version, and appropriate encoding/language settings. |
| Output | List of violations by file/line, rule/check name, severity, and report. |
| Success criteria | Target source scope analyzed; no blocking violations per policy; valid report. |
| Limitations | Primarily checks source conventions/structure; does not replace semantic checks, bug patterns, or architecture tests. |

### Illustrative Configuration Example

```xml
<?xml version="1.0"?>
<!DOCTYPE module PUBLIC
    "-//Checkstyle//DTD Checkstyle Configuration 1.3//EN"
    "https://checkstyle.org/dtds/configuration_1_3.dtd">
<module name="Checker">
    <module name="TreeWalker">
        <module name="AvoidInlineConditionals"/>
        <module name="NeedBraces"/>
        <module name="UnusedImports"/>
    </module>
</module>
```

This is a minimal configuration illustrating how checks are organized. Verify check names, DTD, and compatibility with the Checkstyle version pinned in the project. Some checks live at the `Checker` level while others sit under `TreeWalker`; not every check can be placed in the same location.

### When Should It Be Used?

Checkstyle fits when a team wants to:

- Standardize coding style across many developers.
- Provide fast style feedback in the IDE and before committing.
- Reduce repetitive debates in code reviews about formatting and conventions.
- Prevent new convention violations from entering the main branch.

Do not use Checkstyle as proof that code is bug-free. A file with flawless style can still contain logic errors, security vulnerabilities, or invalid architectural dependencies.

## 4. PMD – Finding Code Smells and Potential Bugs in Source

PMD analyzes source structure, typically via an abstract syntax tree (AST), and applies rules to detect notable code patterns. Compared to Checkstyle, PMD focuses more on design quality, language construct usage, and patterns that can lead to bugs or maintenance costs.

### Categories of Issues PMD Can Assist With

- Best practices and API usage.
- Code smells, dead code, or redundant logic.
- Design issues such as overly large classes/methods or hard-to-maintain structures.
- Patterns posing bug risks or poor performance.
- Rules related to concurrency and security depending on ruleset/version.
- Copy-paste detection via the CPD tool bundled in the PMD ecosystem.

### Examples of Issues

A method with deeply nested branches, an unused variable, or an expression that could be written more clearly can be flagged by PMD under the corresponding rule. Developers read the rule description, evaluate the context, and decide on fixes. Not every finding is a bug: many rules represent maintainability advice or coding practices.

### Inputs and Outputs

| Component | Description |
|---|---|
| Input | Java source, ruleset, language version, and additional configuration. Some type resolution capabilities require an auxiliary classpath. |
| Output | Findings by rule, file/line, priority/violation metadata, and reports. CPD can produce separate clone-group results. |
| Success criteria | Valid source scope; parser and rule execution complete; violations classified per policy. |
| Limitations | Not every rule proves a runtime defect; results depend on rulesets, language support, and context. |

### Illustrative Ruleset Example

```xml
<?xml version="1.0"?>
<ruleset name="Project Java Rules"
         xmlns="http://pmd.sourceforge.net/ruleset/2.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://pmd.sourceforge.net/ruleset/2.0.0
         https://pmd.sourceforge.io/ruleset_2_0_0.xsd">
    <description>Selected rules for the project.</description>
    <rule ref="category/java/bestpractices.xml"/>
    <rule ref="category/java/errorprone.xml"/>
</ruleset>
```

This example shows ruleset structure organized according to modern PMD versions; category paths and schemas must be verified against the chosen version. In real projects, select rules intentionally, remove or tune unsuitable rules, and review impact before enabling blocking enforcement.

### PMD and CPD

CPD (Copy/Paste Detector) finds duplicated or near-duplicated code blocks using clone detection. Results highlight areas worth investigating, though they do not automatically prove two blocks share identical business semantics. Before refactoring, verify contracts, tests, and intentional differences.

### When Should It Be Used?

PMD fits when a team wants to detect code smells, hard-to-maintain structures, and certain potential bugs from source. Run a fast subset of rules locally/in the IDE and a fuller set in CI if time permits.

## 5. SpotBugs – Finding Bug Patterns from Bytecode

SpotBugs analyzes class files after Java compilation. Rather than inspecting source structure alone, it examines bytecode instructions and control/data flow to find patterns likely to cause bugs.

### Bug Pattern Categories Commonly Targeted

- Null-related bugs and risky dereference paths.
- Incorrect API usage or bad practices.
- Defects related to concurrency and synchronization.
- Resource handling and improper resource closing.
- Issues involving `equals`/`hashCode`, serialization, and other Java contracts.
- Security-related detectors depending on version and configuration.

SpotBugs may need compiled classes and an auxiliary classpath to resolve referenced classes. If the analyzer cannot locate dependencies, reports may show missing-class warnings or certain detectors may lack sufficient information.

### Inputs and Outputs

| Component | Description |
|---|---|
| Input | Compiled `.class` files/JARs, build outputs, and auxiliary classpath as needed. |
| Output | Bug instances, pattern/category, priority/rank, file/line mapping when available, and reports. |
| Success criteria | Class files belong to the exact commit/build; full module coverage; missing-class warnings reviewed. |
| Limitations | Findings represent bug patterns requiring contextual evaluation; source locations may be imperfect if debug information or mapping is missing. |

### Why Not Run SpotBugs Before Compilation?

SpotBugs requires bytecode. Without class files, the tool lacks the representation needed for analysis. In a pipeline, this step typically runs after compilation and before or alongside aggregated quality inspection.

### When Should It Be Used?

SpotBugs fits when a team wants to catch bytecode-level bug patterns, especially cases difficult to detect with style rules. Review reports and classify findings by severity, confidence, and impact before turning them into blocking conditions.

## 6. Error Prone – Checking Directly During Compilation

Error Prone integrates with javac to run additional checks during Java compilation. It leverages the syntactic and semantic information available to the compiler, catching certain risky API usages or error-prone patterns right at compile time.

### Role of Error Prone

- Detects bug patterns in source while the compiler processes the program.
- Uses type information and the compiler model to understand expressions and method invocations.
- Surfaces diagnostics within the same feedback loop as compilation.
- Certain checks can provide suggestions or automatic fixes depending on integration.
- Extensible with custom BugCheckers when an organization has specialized rules.

### Examples of Issue Categories

- Unsafe API usage or contract violations.
- Expressions prone to errors due to boxing, equality, or data types.
- Patterns in concurrency, collections, and exception handling.
- Risky or confusing Java library usage.

The list of checks changes across versions. Rely on the catalog for the pinned Error Prone version rather than assuming every example exists in every release.

### Inputs and Outputs

| Component | Description |
|---|---|
| Input | Java source, compatible javac/compiler version, compiler options, and dependency classpath. |
| Output | Compiler diagnostics, finding/check name, source location, and potentially fix suggestions. |
| Success criteria | Compile tasks execute with Error Prone enabled; required checks produce no blocking diagnostics. |
| Limitations | Only integrated checks run; does not replace bytecode analysis, runtime tests, or architecture tests. |

### Build Integration

Error Prone must be configured within compiler/build integration. Exact configuration depends on the Maven/Gradle plugin, javac version, and Error Prone version. Do not assume running an isolated scanner command means the compiler executed these checks.

When enabling Error Prone for the first time, legacy code may surface many findings. Run a trial, triage results, select a check set, and define how to handle the baseline. Apply dedicated security/quality policies to high-impact defects while planning gradual cleanup for maintainability warnings.

## 7. ArchUnit – Enforcing Architectural Rules Through Tests

ArchUnit is a Java library for writing tests against architectural rules. It imports application classes and checks dependencies, packages, layers, naming, or architectural constraints defined by the team.

Unlike Checkstyle/PMD, which focus on individual files or code patterns, ArchUnit inspects relationships across many classes and components. Unlike SpotBugs, ArchUnit's primary goal is not hunting general bytecode bug patterns; it turns architectural decisions into repeatable tests.

### Common Architectural Rules

- The controller/web layer may call the service layer, but must not directly access persistence implementations.
- The domain layer must not depend on external frameworks or adapters.
- Packages/modules must not form dependency cycles.
- Classes reside in the proper packages per conventions.
- Modules only access public APIs of other modules.
- A group of classes must not depend on forbidden packages.

### ArchUnit Test Example

```java
import com.tngtech.archunit.core.domain.JavaClasses;
import com.tngtech.archunit.core.importer.ImportOption;
import com.tngtech.archunit.junit.AnalyzeClasses;
import com.tngtech.archunit.junit.ArchTest;
import com.tngtech.archunit.lang.ArchRule;

import static com.tngtech.archunit.lang.syntax.ArchRuleDefinition.noClasses;

@AnalyzeClasses(
    packages = "com.acme.orders",
    importOptions = ImportOption.DoNotIncludeTests.class
)
class ArchitectureTest {

    @ArchTest
    static final ArchRule servicesShouldNotDependOnWeb =
        noClasses()
            .that().resideInAPackage("..service..")
            .should().dependOnClassesThat()
            .resideInAPackage("..web..");
}
```

This example illustrates a rule forbidding services from depending backward on the web layer. The JUnit engine configuration, ArchUnit version, and package patterns must match the project structure. `ImportOptions` defines which classes are included in architecture tests.

### Inputs and Outputs

| Component | Description |
|---|---|
| Input | Compiled classes, package/module scope, Java-written architecture rules, and test runtime. |
| Output | Test pass/fail, rule description, and violating classes/dependencies. |
| Success criteria | Architecture tests run on the right module/classpath with no out-of-policy violations. |
| Limitations | Checks only explicitly written rules; does not automatically discover all design flaws or assess business logic quality. |

### When Should It Be Used?

ArchUnit fits when an architecture has boundaries to protect—such as layered architecture, hexagonal architecture, clean architecture, or modular monoliths. It is especially valuable when multiple developers collaborate and dependency directions must be prevented from eroding over time.

## 8. Deeper Comparison by Analysis Type

| Criterion | Checkstyle | PMD | SpotBugs | Error Prone | ArchUnit |
|---|---|---|---|---|---|
| Primary target | Conventions/source structure | Source patterns and code quality | Bytecode bug patterns | Compile-time bug patterns | Architectural relationships between classes/modules |
| Primary representation | Java source | AST/source model | Bytecode/class files | javac AST/compiler model | Imported compiled classes |
| Requires prior compile? | Usually no | Usually no for source rules | Yes | Runs during compile | Needs class files to import/test |
| Requires classpath? | Usually no for basic checks | May need for type resolution | May need auxiliary classpath | Yes, compiler needs dependencies | Needs project classpath/import scope |
| Ideal feedback stage | Very early | Early to CI | Post-build | During compile | Test/build/CI |
| Main output | Style violations | Code smells and rule findings | Bug instances | Compiler diagnostics | Architecture rule violations |
| Replaces tests? | No | No | No | No | Is an architecture test, does not replace unit/integration tests |

Do not pick a single tool to replace all others. A project can use Checkstyle and PMD for source, Error Prone during compile, SpotBugs post-build, and ArchUnit in the test suite. If resources are constrained, prioritize tools based on risk and practical goals rather than turning on all rules at once.

## 9. How Do These Tools Complement One Another?

Consider a change adding an order-creation feature:

- Checkstyle confirms source adheres to repository conventions.
- PMD detects a hard-to-maintain method structure or a risky pattern.
- Error Prone checks API usage and bug patterns at compile time.
- SpotBugs analyzes bytecode post-build to uncover bug patterns.
- ArchUnit confirms the change does not introduce forbidden reverse dependencies from the service layer to web/persistence layers.

Findings may overlap without being identical. For example, PMD and Error Prone may both recognize a code pattern; the team must define which tool is authoritative for that rule to avoid generating duplicate issues. SpotBugs can uncover execution paths not analyzed by source rules. ArchUnit inspects dependency structure that style tools ignore.

### Reference Pipeline

```mermaid
flowchart TD
    A[Checkout source] --> B[Resolve build configuration]
    B --> C[Checkstyle]
    B --> D[PMD]
    B --> E[Compile with Error Prone]
    E --> F[Compiled class files]
    F --> G[SpotBugs]
    F --> H[ArchUnit architecture tests]
    C --> I[Collect and normalize reports]
    D --> I
    G --> I
    H --> I
    E --> I
    I --> J[Quality gate]
    J --> K[PR status and feedback]
```

Checkstyle and PMD can run before compilation if rules do not depend on compiled outputs or semantic classpaths. Error Prone runs alongside the compiler. SpotBugs and ArchUnit require valid class files. The quality gate aggregates reports after verifying that all mandatory steps have completed.

## 10. Integrating with Maven

Maven manages lifecycle, dependency graphs, and plugin execution. Teams can bind tools to appropriate phases so `mvn verify` runs mandatory checks.

A common organization:

| Tool | Maven Integration | Typical Phase/Execution Point |
|---|---|---|
| Checkstyle | Checkstyle Maven Plugin | `validate` or chosen quality-check phase. |
| PMD | PMD Maven Plugin | Source analysis and violation-check goal in build. |
| SpotBugs | SpotBugs Maven Plugin | Post-compile, once class files exist. |
| Error Prone | Compiler integration or appropriate plugin | During `compile`/`testCompile` per configuration. |
| ArchUnit | Test dependency + JUnit integration | During test phase, after classes are compiled. |

General command example:

```sh
mvn verify
```

This command runs only plugins declared and bound to the lifecycle. Adding a plugin without binding a goal or configuring an execution may result in the tool not running during `verify`. Inspect the effective POM and build logs to confirm.

### Maven Configuration Principles

- Pin plugin and tool versions in `pom.xml` or a managed parent POM.
- Bind executions to phases matching required inputs.
- Store configurations/rulesets in the repository for review.
- Distinguish finding failures from plugin, dependency, or environment errors.
- Save reports in the build directory and publish them as CI artifacts.
- Verify multi-module builds so each module uses the proper source/output scope.

## 11. Integrating with Gradle

Gradle has built-in plugins for some tools and external plugins for others. Tasks are typically attached to the `check` lifecycle so CI runs them uniformly.

| Tool | Common Integration Approach | Notes |
|---|---|---|
| Checkstyle | `checkstyle` plugin and per-source-set tasks. | Configure config file, source sets, and tool version. |
| PMD | `pmd` plugin and per-source-set tasks. | Choose ruleset, target sources, and report format. |
| SpotBugs | SpotBugs plugin for Gradle. | Needs tasks running post-compile with the proper classpath. |
| Error Prone | Compatible compiler integration/plugin. | Must be enabled in compile tasks and match the JDK. |
| ArchUnit | Test dependency and test framework. | Architecture tests run alongside tests or in a dedicated test task. |

General command example:

```sh
./gradlew check
```

`check` includes only tasks attached to the lifecycle. Inspect Gradle's task graph and logs to verify all mandatory analyzers executed. Plugin IDs, DSLs, and task names vary by version; never copy configurations from another version without verifying compatibility.

### Separating Fast Tasks from Full Tasks

Task groups can be structured as:

- `quickChecks`: Checkstyle and a lightweight set of PMD rules.
- `compile`: compiler and Error Prone.
- `bytecodeChecks`: SpotBugs post-compile.
- `architectureTest`: ArchUnit tests.
- `check`: aggregates mandatory tasks.

These task names are illustrative. The goal is clarifying dependencies, runtimes, and responsibilities for each step.

## 12. Feeding Results into the Quality Gate

Not every finding should block merges. Each tool produces different finding types and severities. Establish a unified policy defining blocking conditions.

Reference policy example:

| Source | Conditions Suitable for Gate | Conditions to Review Separately |
|---|---|---|
| Checkstyle | Mandatory convention violations on new code. | Legacy style or unagreed rules. |
| PMD | Verified high-risk findings or mandatory maintainability rules. | Advisory code smells and false positives. |
| SpotBugs | High-confidence/impact bug patterns on new code or critical modules. | Findings requiring triage or unclear environment dependencies. |
| Error Prone | Mandatory compile-time errors/checks per profile. | Newly rolled-out checks or unagreed warnings. |
| ArchUnit | Violations of approved dependency/layer rules. | Architectural exceptions backed by an ADR and review date. |

The quality gate must distinguish pass, fail, error, and unknown. If SpotBugs receives no class files, that is an analysis error or missing data—not proof of zero bugs. If ArchUnit tests are skipped, architecture rules must not be marked passed.

### Prioritizing New Code

For legacy codebases with many existing findings, teams can first gate new violations or PR scopes. Legacy debt is tracked via dashboards/backlogs and a remediation plan. Critical security, safety, or data-integrity risks still follow dedicated risk policies and should not be ignored merely because they reside in legacy code.

## 13. Managing Rules, Profiles, and Suppressions

Each tool manages configuration differently:

| Tool | Typical Config Location | Items to Version Control |
|---|---|---|
| Checkstyle | `checkstyle.xml` or equivalent config file. | Check modules, properties, severities, and suppression filters. |
| PMD | Ruleset XML and rule properties. | Rule refs, thresholds, custom rules, and exclusions. |
| SpotBugs | Plugin/build config, include/exclude filters, and effort/report settings. | Detector configuration, filters, and tool version. |
| Error Prone | Compiler/build arguments and plugin configuration. | Check enable/disable flags, severity overrides, and custom check dependencies. |
| ArchUnit | Java architecture test classes. | Package/layer/dependency rules and architectural exceptions. |

### Justified Suppressions

A finding may need suppression when a rule does not apply to an intentional case or is a verified false positive. Follow these practices:

- Limit suppressions to the specific line, method, or class needed.
- Document a clear rationale and link an issue/ADR where applicable.
- Assign an owner and review date for time-bound exceptions.
- Never disable a rule globally to handle a single finding.
- Track the count and age of suppressions.

With ArchUnit, exceptions can be expressed via dedicated rules, package patterns, or well-documented tests. Do not drop an entire architecture rule because one module cannot migrate immediately; document the exception and migration roadmap.

## 14. Avoiding Overlap Across Tools

Two analyzers can flag the same issue. This is not inherently wrong, yet left unmanaged, developers receive redundant comments.

To reduce overlap:

1. List the rules and goals of each tool.
2. Designate which rule is the authoritative source for each issue category.
3. Run a trial on a representative repository and compare finding overlap.
4. Retain a secondary rule if it catches distinct cases or has higher precision.
5. Disable or downgrade redundant rules that add no value.
6. Normalize reports to group related findings while preserving source/rule identity.

For instance, Checkstyle and PMD may both have naming or style rules; pick one primary owner for conventions. PMD and Error Prone may both recognize dangerous patterns; compare accuracy, execution stage, and fix suggestions before enabling blocking on both.

## 15. Handling False Positives and Context-Dependent Findings

No analyzer is perfect. Findings must be triaged by rule, code context, severity, confidence, and impact.

Suggested workflow:

- Open the rule description and examine its trigger conditions.
- Inspect the source/callers and build outputs if the analyzer uses bytecode.
- Verify whether the finding can occur in actual runtime/configuration.
- Check tests, classpaths, generated code, and exclusions.
- If it is a false positive, document it and apply a narrow suppression or tune the rule/profile.
- If it is a true positive, create a remediation task with an owner and acceptance criteria.
- If unclear, keep it under investigation rather than auto-closing.

Do not measure analyzer effectiveness by maximizing finding counts or zeroing out all warnings. The goal is uncovering meaningful issues and providing actionable evidence.

## 16. Selecting a Tool Set by Scale and Needs

### Small or New Projects

Can start with:

- Checkstyle to standardize style.
- PMD with a curated rule set.
- Error Prone if the build/compiler stack supports it stably.
- ArchUnit once architectural boundaries exist to protect.
- SpotBugs once build outputs exist and bytecode bug-pattern analysis is desired.

Do not turn everything on from day one. Pick high-precision rules, integrate into CI, and observe developer feedback.

### Large or Multi-Module Codebases

Consider:

- Shared parent/build conventions to manage versions and policies.
- Language/module-specific profiles where needs differ.
- New-code analysis in PRs combined with scheduled full scans.
- Running independent steps in parallel while preserving dependencies.
- Centralized reports with module owners and source links.
- Monitoring pipeline duration, false positives, and suppressions.

### Systems with Explicit Architectural Boundaries

ArchUnit adds high value when teams want to keep dependency directions intact. Write tests from agreed architectural decisions rather than inventing arbitrary rules just to inflate test counts.

## 17. End-to-End Example: A Java Order Service

A service has packages `web`, `service`, `domain`, and `persistence`. The team wants readable code, fewer bug patterns, and preserved dependency directions.

A policy may consist of:

1. **Checkstyle:** enforces naming, imports, braces, and formatting on all new source.
2. **PMD:** enables vetted best-practice and error-prone rules; monitors design findings in high-complexity services.
3. **Error Prone:** runs during compile to catch dangerous code patterns supported by compiler integration.
4. **SpotBugs:** runs post-compile to analyze bytecode of main classes and required dependencies.
5. **ArchUnit:** verifies `domain` does not depend on `web` or `persistence`; `service` has no reverse dependencies from adapters.

When a developer adds a dependency from `domain` to `web`, the ArchUnit test fails naming the rule and offending class. When a developer calls a risky API covered by Error Prone, compilation reports a diagnostic at the source line. SpotBugs may catch a bytecode bug pattern; PMD flags an overly complex method; Checkstyle flags non-compliant imports or naming.

The PR summary distinguishes blocking from advisory findings. Required checks include compile/Error Prone, tests/ArchUnit, and mandatory rules. PMD/SpotBugs findings are evaluated by policy and new-code scope. Team reports track legacy debt, hotspots, and trends. This division assigns clear responsibilities to each tool instead of turning every warning into an indiscriminate blocker.

## 18. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Using Checkstyle to conclude code has no bugs. | Checks conventions while missing logic and runtime patterns. | Combine source analysis, compiler checks, bytecode analysis, and tests as needed. |
| Enabling all PMD rules without testing. | Noisy, hard-to-act-on findings that developers ignore. | Curate rulesets intentionally, measure false positives, and roll out gradually. |
| Running SpotBugs before compilation. | No class files exist to analyze. | Schedule post-compile and pass proper outputs/classpath. |
| Treating Error Prone as a standalone post-build scanner. | Compiler checks may never run. | Integrate into javac/build tasks and verify compiler arguments. |
| Using ArchUnit for line-by-line style checks. | Wrong tool and awkward expression of architectural rules. | Use ArchUnit for dependency/layer/package constraints. |
| Ignoring classpath or Java version. | Missing classes, parser errors, or incomplete results. | Use a consistent build model and toolchain. |
| Letting multiple tools report the same rule unmanaged. | Duplicate comments and confusion on where to tune configs. | Assign an authoritative owner and normalize finding identity. |
| Blocking merges on every warning. | Slow pipelines, rising exceptions, and eroded policy trust. | Separate blocking, advisory, confidence levels, and legacy baselines. |
| Applying broad or unjustified suppressions. | Risks are hidden and hard to audit. | Scope narrowly with rationale, owner, and review date. |
| Failing to pin tool/plugin versions. | Results diverge between local and CI runs. | Manage versions in build/config and validate on upgrades. |

## 19. Checklist for Selecting and Integrating the Five Tools

### Choosing the Right Tools

- [ ] Inspection goals are clearly defined: style, source smells, bug patterns, compile-time checks, or architecture rules.
- [ ] Input representations and classpath/bytecode requirements are understood.
- [ ] Rules have accuracy and actionability suited to the codebase.
- [ ] Overlap across tools has been reviewed.
- [ ] Each profile/ruleset and finding group has an owner.

### Build and CI Integration

- [ ] Checkstyle/PMD run against the intended source scope.
- [ ] Error Prone is genuinely enabled in the compiler task.
- [ ] SpotBugs runs post-compile on up-to-date class files.
- [ ] ArchUnit tests import the exact package/module scope.
- [ ] Maven/Gradle tasks are bound to required lifecycles.
- [ ] Tool, plugin, JDK, and rule/profile versions are pinned.
- [ ] Reports and logs are archived with commit SHA/build identity.

### Managing Results

- [ ] Blocking and advisory findings are distinguished.
- [ ] Findings are triaged by impact, confidence, and source context.
- [ ] Suppressions have rationale and narrow scope.
- [ ] False positives are logged and handled in a controlled manner.
- [ ] Quality gates do not pass when mandatory tools fail or lack data.
- [ ] Pipeline duration, false positives, suppressions, and new findings are tracked.

Checkstyle, PMD, SpotBugs, Error Prone, and ArchUnit complement each other: one enforces conventions, one analyzes source patterns, one detects bytecode bug patterns, one inspects during compilation, and one protects architectural rules. When teams pick tools aligned with clear goals, version-control configurations, and feed results into CI under explicit policies, continuous inspection catches issues across multiple layers while keeping feedback actionable and pipelines operable.
