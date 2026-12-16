# Organizing Multi-Module Verification and Report Aggregation

## 1. Why Do Multi-Module Java Projects Need a Dedicated Verification Approach?

A Java application can be split into multiple modules to separate responsibilities, manage dependencies, and support multiple development teams. For example, an e-commerce system might consist of API, order business logic, payment, catalog, authentication, and shared library modules.

Each module can have its own sources, tests, dependencies, and build configuration. If CI runs checks only at the root directory without understanding the build structure, some modules may not be built/tested, coverage reports may be missing, or the scanner may analyze overlapping scopes.

Organizing multi-module verification must answer four questions:

1. **Which modules belong to the same build and analysis unit?**
2. **Where do tests and scanners run to cover the right modules?**
3. **How are per-module reports aggregated?**
4. **How do we ensure aggregated results are tied to the exact commit without undercounting or double-counting?**

The goal is a consistent workflow: build the right dependency graph, run tests for the modules needing verification, collect reports mappable back to sources, perform analysis within the chosen scope, and evaluate the quality gate on complete results.

## 2. Understanding Multi-Module Java Project Structure

### 2.1. Multi-Module in Maven

Maven typically uses a parent project with POM packaging to declare modules in a reactor build. Each module can have its own POM, sources, tests, and dependencies.

Illustrative structure:

~~~text
commerce-platform/
  pom.xml
  common/
    pom.xml
    src/main/java/
    src/test/java/
  catalog/
    pom.xml
    src/main/java/
    src/test/java/
  order/
    pom.xml
    src/main/java/
    src/test/java/
  payment/
    pom.xml
    src/main/java/
    src/test/java/
  integration-tests/
    pom.xml
    src/test/java/
~~~

The root POM can declare modules in its modules section. The Maven reactor determines build order based on dependencies between projects, not merely directory order.

Distinguish the following:

- **Parent POM:** provides configuration, dependency management, plugin management, or property inheritance.
- **Aggregator POM:** lists modules so the Maven reactor builds them in the same run.
- **Module POM:** describes artifacts, dependencies, and plugins applied to a specific module.

A single POM can act as both parent and aggregator, yet these two roles are not synonymous. A module can inherit from a parent without necessarily being built in the same reactor unless included by an aggregator.

### 2.2. Multi-Project in Gradle

Gradle uses a settings file to declare projects/subprojects in a build. Root project and subprojects can have separate plugins, source sets, tasks, and dependencies.

Illustrative structure:

~~~text
commerce-platform/
  settings.gradle
  build.gradle
  common/
    build.gradle
    src/main/java/
    src/test/java/
  catalog/
    build.gradle
    src/main/java/
    src/test/java/
  order/
    build.gradle
    src/main/java/
    src/test/java/
  payment/
    build.gradle
    src/main/java/
    src/test/java/
~~~

Gradle constructs a task graph based on task dependencies. A command invoked at the root can orchestrate corresponding tasks across multiple subprojects, though outcomes depend on configured tasks and selected projects.

Confirm that the root build actually includes all subprojects needing verification. A subproject excluded from settings or omitted from the task graph will not appear automatically in reports.

### 2.3. Build Modules Are Not Necessarily Deployment Modules

A multi-module project can produce a single deployable application, multiple independent services, or separately published libraries. Build boundaries, analysis boundaries, and deployment boundaries may differ.

For example:

- common and domain may be libraries packaged into the application.
- order and payment may be deployed as two separate services.
- integration-tests contains only tests and produces no runtime artifact.
- One repository may hold multiple applications sharing a common build convention.

When designing continuous inspection, choose scope based on analysis goals and ownership. Do not assume every directory is an independent project, nor assume the entire repository is always a single application.

## 3. Choosing One Analysis Project or Multiple Analysis Projects?

There are two common organizational approaches.

### 3.1. One Analysis Project for the Whole Repository

The scanner analyzes all modules as a single project. This fits when modules together form one product, are built and released together, share quality policies, and need one overall quality gate.

Advantages:

- One dashboard showing overall status.
- Shared profiles and gates can be applied across modules.
- Easy to link a PR to one overall analysis result.
- Measures are aggregated at the project level if the scanner supports the structure properly.

Points to watch:

- Source roots and test roots must be identified properly for each module.
- Coverage reports must map back to the right sources.
- Excluded or unbuilt modules can leave results incomplete.
- Team ownership and per-module reporting need a clear grouping mechanism.

### 3.2. Multiple Independent Analysis Projects

Each service or module can be analyzed as a separate project if it has an independent lifecycle, owner, release, and quality policy.

Advantages:

- Gates and dashboards align with the right service/team.
- Can be released independently.
- Clearer analysis scope and access permissions.
- Easy to set thresholds according to each service's risk level.

Costs:

- Requires managing multiple project keys, scanner configs, and quality gates.
- CI must aggregate statuses across multiple analyses when a PR touches multiple projects.
- Shared dependencies may be analyzed repeatedly.
- Requires conventions to synchronize profiles, baselines, and scanner versions.

### 3.3. Comparing Scope Choices

| Criterion | One Analysis Project | Multiple Analysis Projects |
|---|---|---|
| Quality unit | Whole product/repository | Individual service or module |
| Ownership | Shared or grouped | Usually tied to individual teams |
| Quality gate | One overall gate or per-module conditions | Separate gate per project |
| Reporting | Aggregated in one place | Aggregated from multiple results |
| Independent release | Less suitable if modules have different lifecycles | Better suited |
| Configuration governance | Fewer projects to manage | Many configurations to keep in sync |
| Risk of omission | Modules not recognized by the scanner | Projects/modules not invoked by the pipeline |

There is no single right choice for every repository. Look at whether modules are developed, owned, tested, and released independently. Build structure is important evidence, but not the sole factor determining analysis boundaries.

## 4. Defining Source and Test Scope for Each Module

For accurate analysis, distinguish production sources, test sources, and auto-generated code.

| Code Type | Example | Common Handling |
|---|---|---|
| Production source | src/main/java | Included in main code analysis scope |
| Unit test source | src/test/java | Recognized as test code; used for test execution/reports per config |
| Integration test | src/it or dedicated test module | Run via dedicated task/profile and decide how to include in coverage |
| Generated source | Code generated from OpenAPI, protobuf, or annotation processors | Decide whether to analyze or exclude by policy |
| Vendored code | Library code copied into the repository | Assess ownership and control scope |
| Build output | target/classes, build/classes | Used for bytecode/reports when needed; do not confuse with source roots |

These paths are common examples. Maven and Gradle allow customizing source sets, source directories, and generated source locations.

### 4.1. Do Not Let Test Code Be Recognized as Production Code

If the scanner treats test code as main source, issue counts, coverage, and duplication can be skewed. Conversely, overly broad exclusions can cause production code to go unanalyzed.

Confirm:

- Source roots of each module.
- Test roots and integration test source sets.
- Whether generated sources are recognized properly.
- Whether exclusions apply consistently across modules.
- Whether test reports are linked to the module that produced them.

### 4.2. Do Not Omit a Module Just Because It Has No Direct Sources

An aggregator or module POM may contain no Java sources yet orchestrate other modules. An integration testing module may contain tests without production code. These modules still play a role in builds and coverage aggregation, even if not all need analysis as standalone source modules.

## 5. Organizing Builds and Tests by Dependency Graph

### 5.1. Building According to Dependencies

Suppose payment depends on common, and order depends on both common and catalog. The build must ensure internal dependencies are built or resolved at the right version before testing modules that use them.

~~~text
common
  | \
  |  +------> catalog
  |
  +---------> order
                 |
                 +------> payment
~~~

The diagram illustrates relationships; actual dependencies come from the build graph. The build tool is responsible for determining the proper task/project order.

### 5.2. Running Tests for the Right Modules

Tests can be run entirely from the root or for selected modules. Running everything suits main branch and release checks; selective runs can shorten PR times yet must ensure dependent modules and affected areas are still verified.

A common strategy:

- **PR:** run tests for changed modules and affected dependent modules, using reliable change detection.
- **Main branch:** run the full test suite of the repository or related project group.
- **Nightly/scheduled:** run time-consuming integration, contract, or end-to-end tests.
- **Release:** build and test the exact artifact to be released, then scan the artifact if applicable.

Do not run tests only for the modified module if API or contract changes can affect callers in other modules.

### 5.3. Test Reports Must Have Module Identity

Each module or test task should produce reports at stable paths without overwriting another module's reports. Example:

~~~text
reports/
  common/
    junit/
    coverage/
  catalog/
    junit/
    coverage/
  order/
    junit/
    coverage/
  payment/
    junit/
    coverage/
~~~

Paths may be determined by Maven/Gradle plugins. What matters is that CI knows which module, commit, and test task each report belongs to.

## 6. Aggregating Test Reports Across Modules

Test reports typically contain test case results, pass/fail status, duration, and suite details. When a project has multiple modules, teams can aggregate reports for a build-wide view.

### 6.1. Test Reports and Coverage Reports Are Different Types

- **JUnit XML or test results:** describe which tests ran, passed, failed, skipped, and failure details.
- **Coverage report:** describes which sources executed during test sessions and corresponding line/branch ratios.
- **Static analysis report:** describes findings and measures from source code analysis.
- **Build report:** describes which tasks/projects succeeded or failed.

Do not infer coverage from passed test counts, or substitute coverage XML for JUnit test results.

### 6.2. Aggregating JUnit XML

You can provide a build-level test summary page while keeping individual module reports. Aggregation helps identify:

- Total passed/failed/skipped tests.
- Which modules have failing tests.
- Which tests are flaky or slow.
- Which change introduced a regression.
- Which test tasks did not run or failed to produce reports.

Avoid double-counting when the same test report is published at both module and root aggregator levels. A test run can be summarized at the root, while module originals remain useful for traceability.

## 7. Aggregating Coverage Across Modules

Coverage aggregation requires particular care because each module has its own sources, class files, and execution data.

### 7.1. Aggregation Process

A general workflow:

1. Build all production modules to be measured.
2. Run unit/integration tests with coverage instrumentation enabled.
3. Collect execution data from each module or test task.
4. Ensure execution data is compatible with classes/binaries built from the exact commit.
5. Aggregate execution data per the coverage tool's capabilities.
6. Generate XML and HTML reports at module or build level.
7. Scanner imports reports in the proper format and maps them to corresponding sources.
8. Inspect the dashboard and quality gate.

### 7.2. Aggregation Does Not Mean Averaging Percentages

Suppose:

| Module | Lines covered | Lines to cover | Coverage |
|---|---:|---:|---:|
| common | 90 | 100 | 90% |
| catalog | 180 | 200 | 90% |
| order | 40 | 100 | 40% |

Overall coverage is not the simple arithmetic average of the three percentages. The overall ratio is calculated from total covered lines divided by total lines to cover:

~~~text
Overall coverage
= (90 + 180 + 40) / (100 + 200 + 100)
= 310 / 400
= 77.5%
~~~

Taking the simple average of 90%, 90%, and 40% yields 73.3%, which differs from the overall ratio. Platforms may aggregate specific measures in defined ways, so understand denominators and weights before interpreting results.

### 7.3. Do Not Merge Incompatible Execution Data

Do not merge runtime data from different builds or different commits. Data may be bound to class IDs, checksums, or binary probes. If sources/classes changed, reports may fail to map properly.

Each report must be produced from matching execution data and class files. When modules are built separately, ensure the aggregator receives the exact outputs of those modules rather than stale outputs left in the workspace.

### 7.4. Keep Both Module Reports and Aggregate Reports

Aggregate reports evaluate the whole product. Per-module reports pinpoint low-coverage areas and responsible owners.

A solid layout typically keeps:

- Module-level coverage XML for debugging and mapping checks.
- Module-level coverage HTML for developers to inspect details.
- Aggregate report for dashboards and quality gates.
- Metadata about commit, test tasks, and tool versions.

Even if the platform imports only one aggregate report, retain child reports as CI artifacts to aid investigation.

## 8. Maven: Organizing Tests and Coverage for Multi-Module Builds

### 8.1. Running the Reactor from the Root

In Maven multi-module builds, running goals at the aggregator POM orchestrates modules in the reactor. Module selection and dependency closure options can test part of a build, but dependencies and ordering must be understood.

When running CI from the root:

- Confirm the root POM lists all modules requiring verification.
- Check that the reactor summary includes all expected modules.
- Inspect test reports per module.
- Check whether any modules were skipped due to profiles, conditions, or configuration.
- Verify that test failures are not masked by fail-at-end/continue-on-error settings.

### 8.2. Managing Plugins in the Parent

Plugins like compiler, surefire, failsafe, and JaCoCo are often managed centrally in the parent POM for consistent versions and settings. However, inherited plugin configurations and execution configurations can behave differently; check the effective POM when a module does not run a goal as expected.

Do not assume declaring a plugin in pluginManagement automatically executes it in every module. pluginManagement manages configuration/versions; plugins must be activated appropriately by the build.

### 8.3. JaCoCo Aggregation

JaCoCo can generate execution data and various report types. In Maven multi-module builds, the report-aggregate goal can combine data from dependent projects/modules matching the reactor configuration.

Key checks:

- The aggregate module has proper dependency relationships to modules included in the report.
- Modules ran tests and generated execution data.
- Execution data and class files belong to the same build.
- Test-only modules are not miscounted as production sources.
- The aggregate report is generated after test tasks.
- The XML report has a stable path for the scanner.

Not every module in the reactor is automatically included in an aggregate report merely because it is listed in the root POM. Read configuration and inspect report contents.

## 9. Gradle: Organizing Tests and Coverage for Multi-Project Builds

### 9.1. Running Tasks from the Root

In Gradle multi-project builds, root tasks can depend on corresponding subproject tasks. For instance, a verification command at the root commonly orchestrates test tasks across subprojects if configured that way.

Check the task graph to confirm:

- Which subprojects have test tasks.
- Which tasks executed or were skipped.
- Whether any dependent tasks were omitted due to configuration.
- Which projects generated test reports.
- Whether task failures fail the build according to policy.

### 9.2. Per-Project JaCoCo and Aggregation

The JaCoCo plugin can be applied to individual projects to produce execution data and reports. Gradle also provides report aggregation plugins/mechanisms suited to builds combining coverage across multiple test suites or subprojects.

Exact configuration depends on Gradle version, plugins, and test suite layout. Consult documentation for the version in use, especially with custom source sets and integration tests.

### 9.3. Do Not Assume Data Was Aggregated Just from Task Names

A task with aggregate or report in its name does not prove it received data from every subproject. Inspect task dependencies, execution data inputs, and actual report outputs.

If a module lacks execution data, determine whether it has no tests, tests did not run, or report aggregation failed to pick up data.

## 10. Integrating Static Analysis for Multi-Module Java

The scanner must understand project structure and receive the right sources, tests, classes/binaries, and related reports.

An analysis run must specify:

- Root project or project key.
- Modules/subprojects and source roots of each module.
- Test sources and exclusions.
- Bytecode/class directories if required by the scanner.
- Java version, build tool, and compiler configuration.
- Coverage XML report paths.
- Dependency metadata if SCA is included.
- Branch/PR and commit SHA.

### 10.1. One Scanner at Root or Per-Module Scanners?

If the platform supports full-build analysis, a single scanner invocation at the root typically maintains one unified analysis context. Modules are recognized as components of the same project.

If each module is an independent project, the pipeline can invoke the scanner separately per module or use multi-project mechanisms supported by the platform. Avoid having root and module scanners push findings into inconsistent project keys.

### 10.2. Avoid Duplicate Source Analysis

A source file can enter multiple module scopes due to overlapping source roots or overly broad root settings. This can create duplicate findings, skewed measures, or associate a file with the wrong module.

Check:

- Do source roots overlap?
- Are generated sources scanned twice?
- Are test sources placed into production scope?
- Does the scanner recognize each module's base directory properly?
- Are exclusions overly broad or inconsistent?

## 11. Linking Reports to Source Paths in CI

Coverage XML typically stores source paths or filenames relative to the environment that generated the report. If a report is generated in one workspace and the scanner runs in another workspace, paths may fail to map.

Example:

~~~text
Build agent A:
  D:/agent/work/commerce/order/src/main/java/...

Analysis agent B:
  /workspace/commerce/order/src/main/java/...
~~~

If the report uses agent A's absolute paths, the scanner on agent B may fail to locate sources. Use suitable relative paths, configure source roots, or perform build and scan in the same workspace when required by the platform.

Conditions to verify:

- Same commit SHA and checkout.
- Reports generated before the scanner step.
- XML points to existing source files.
- Case sensitivity matches the operating system.
- Files are not moved or renamed between test and scan.
- Reports are not pulled from an old build's cache.
- Scanner has read permissions for all required reports and sources.

## 12. Choosing Quality Gates for Multi-Module Projects

Quality gates can apply at the whole-project level or per project/module depending on analysis architecture.

### 12.1. Overall Gate

An overall gate fits when modules together form one product needing a single decision. For instance, the gate can check new code coverage, new blockers, and new vulnerabilities across the entire build.

The drawback is that a high-risk module can be masked by strong aggregate figures from larger modules. Overall coverage of 85% does not reveal that the payment module is at only 40%.

### 12.2. Per-Module Gate

Separate module gates are useful when modules have distinct owners, risk levels, and release cycles. Stricter conditions can be set for authentication or payment modules.

However, if a PR modifies multiple modules, CI must aggregate statuses across all affected modules. Only when all mandatory gates pass or have approved exceptions may the pipeline proceed per policy.

### 12.3. Combining an Overall Gate with Per-Module Metrics

A balanced approach:

- Overall gate controls general product standards.
- Per-module dashboards display coverage, duplication, complexity, and findings.
- Critical modules carry additional risk-based conditions.
- Scheduled full scans track system-wide technical debt.
- PRs run selective checks only when a reliable affected-module detection mechanism exists.

Do not average gate statuses into a single score. If one mandatory gate fails, the combined result must generally reflect failure or require exception handling per policy.

## 13. Designing a Multi-Module Pipeline

A reference pipeline:

~~~mermaid
flowchart TD
    A[Checkout exact commit] --> B[Read build graph and module list]
    B --> C[Build relevant modules]
    C --> D[Run unit tests]
    D --> E[Run integration tests per policy]
    E --> F[Generate per-module test reports]
    F --> G[Generate coverage execution data]
    G --> H[Aggregate coverage XML/HTML]
    H --> I[Static analysis for right scope]
    I --> J[Import reports and store analysis]
    J --> K[Wait for server analysis to complete]
    K --> L[Read quality gate]
    L --> M{Gate and mandatory modules passed?}
    M -->|Yes| N[Continue pipeline]
    M -->|No| O[Display failing modules and conditions]
~~~

Stages can be organized as:

1. **Discover:** identify modules, dependency graph, and PR scope.
2. **Build:** compile relevant modules via the build tool.
3. **Test:** run unit/integration tests.
4. **Collect:** gather JUnit XML, execution data, and coverage reports.
5. **Aggregate:** aggregate reports per module and build-wide.
6. **Analyze:** run the scanner with appropriate sources, bytecode, and reports.
7. **Wait:** wait for asynchronous tasks to finish.
8. **Gate:** read the gate result for the exact analysis/commit.
9. **Publish:** store artifacts and display PR results.

Stage names are suggestions. Actual CI can parallelize builds/tests across modules, yet the aggregate step must wait for all required inputs to complete.

## 14. Optimizing Time Without Missing Modules

Multi-module builds can be time-consuming. Caching, parallel execution, and test selection can optimize them, provided correctness is preserved.

### 14.1. Parallel Execution

Independent modules can be built/tested in parallel. Build tools typically support task graph scheduling and worker limits. Watch out for:

- Multiple tasks writing to the same report path.
- Unsafe sharing of output directories.
- Tests inadvertently depending on ordering or shared state.
- Aggregation running only after all required reports finish.
- Sufficient CI resources for the chosen parallelism level.

### 14.2. Build Cache and Test Cache

Caches reduce build time, but cache keys must include inputs affecting outcomes: sources, dependencies, build configuration, toolchains, and plugins. If stale cache entries are misused, reports may not belong to the current commit.

Never treat an old coverage report as test results for a new commit. Caching build artifacts and caching test/coverage results carry different risks and require separate policies.

### 14.3. Selecting Affected Modules

If CI runs only modified modules, it must also consider modules depending on changed APIs or contracts. A change in common can impact catalog, order, and payment even if those modules have no file diffs.

Affected-module selection must rely on the dependency graph and impact rules, not merely changed directory names.

## 15. Common Errors in Multi-Module Verification

| Symptom | Possible Cause | How to Investigate |
|---|---|---|
| One module has no findings | Module not analyzed by scanner or has no sources in scope | Check reactor/task graph and scanner logs |
| Overall coverage abnormally low | Missing execution data for a module or report not imported | Check per-module reports and aggregate inputs |
| Overall coverage high yet critical module low | Line counts of large modules mask small ones | View per-module measures and set appropriate gates |
| Test reports missing | Test task skipped or wrong report path | Check task results and report files |
| Tests counted twice | Same report aggregated at multiple levels | Check report inputs and aggregation tasks |
| Scanner reports missing sources | Report/source paths differ across workspaces | Check source mapping and checkout paths |
| Duplicate findings across modules | Overlapping source roots or scanner run multiple times | Check module base directories and project keys |
| Root build succeeds yet module untested | Task graph omits expected test task | Check task dependencies and logs |
| Aggregate report lacks new module | Module not added to aggregation configuration | Check module inclusions and dependencies |
| PR gate uses stale result | Task/report linked to wrong commit or stale cache | Check task ID, SHA, and build metadata |
| CI slows down after raising parallelism | Resource contention or shared report paths | Check workers, CPU, memory, and output collisions |

## 16. Comprehensive Example: A PR Modifying common and payment

Suppose a repository has modules common, catalog, order, and payment. A PR modifies a data type in common and how payment processes transactions.

A sound workflow:

1. Build graph identifies common as modified and payment as depending on common.
2. CI builds common first according to the dependency graph, then builds payment.
3. Tests for common and payment run; relevant contract or integration tests are included in scope.
4. Each module produces separate JUnit XML and coverage execution data.
5. Per-module coverage reports and a build-wide aggregate report are generated.
6. The scanner analyzes sources and bytecode of the exact modules.
7. Coverage XML is imported and source paths are mapped.
8. Server completes analysis and returns the gate result.
9. CI evaluates the overall gate and any additional conditions for payment.
10. PR artifacts and reports are retained for reviewer inspection.

If payment coverage drops below its own threshold even though overall coverage passes, CI must clearly surface payment's condition. This prevents larger modules from masking risk in the transaction-processing module.

## 17. Multi-Module Verification Design Checklist

### Structure and Scope

- [ ] Module graph and dependency relationships understood.
- [ ] Single analysis project vs. multiple projects decided.
- [ ] All production modules needing verification are within scanner scope.
- [ ] Sources, tests, generated code, and vendor code classified accurately.
- [ ] No unintended overlapping source roots.

### Build and Tests

- [ ] Root build or pipeline selects the right modules/tasks.
- [ ] Dependent modules build in proper order.
- [ ] Test reports generated per module.
- [ ] Test failures are not masked by continue-on-error settings.
- [ ] Integration/contract tests run according to policy.
- [ ] Task graph confirms mandatory tests actually executed.

### Report Aggregation

- [ ] JUnit XML and coverage reports are distinguished.
- [ ] Execution data belongs to the exact commit and binaries.
- [ ] Aggregate reports receive all required modules.
- [ ] No duplicate counting of reports.
- [ ] XML contains mappable source paths.
- [ ] HTML artifacts are complete for investigation.
- [ ] Aggregate reports and per-module reports reconcile.

### Analysis and Quality Gate

- [ ] Scanner uses accurate project/module mapping.
- [ ] No modules omitted or analyzed twice.
- [ ] Overall gate and per-module conditions have clear objectives.
- [ ] Gate results tied to the exact commit and analysis task.
- [ ] CI surfaces failing modules and measures.
- [ ] Exceptions have owners, rationale, and expiration dates.

## 18. Long-Term Operational Principles

Module structure can evolve as a system grows: new modules are added, old ones split, dependencies shift, or services are released independently. Every structural change must be reflected in build configuration, test orchestration, report aggregation, and scanner mapping.

Review periodically:

- List of modules in the build graph vs. list of modules in analysis reports.
- Modules lacking tests or coverage data.
- Modules with sources but no owner.
- Modules excluded from the scanner by exclusions.
- Whether aggregate reports receive data accurately from all modules.
- Whether profiles, quality gates, and baselines still match deployment boundaries.
- Build/test/analysis duration and resource utilization under parallel runs.

When adding a module, verify the entire flow from build to gate rather than merely adding a directory to scanner config. When removing or splitting modules, remove stale mappings and dependencies carefully to avoid outdated reports.

## 19. Conclusion

Organizing multi-module Java verification requires understanding the build graph, source/test boundaries, how tests run, and how reports aggregate. Maven reactor and Gradle multi-project provide build orchestration mechanisms, yet CI still needs to verify which modules are actually built, tested, and analyzed.

JUnit XML, coverage execution data, coverage XML/HTML, and static analysis reports serve distinct purposes. Aggregate reports give a product-wide view; per-module reports pinpoint ownership and risk areas. When data comes from the same commit, aggregation avoids double-counting, source paths map accurately, and quality gates evaluate the right scope, continuous inspection provides trustworthy evidence for individual PRs as well as long-term system health.
