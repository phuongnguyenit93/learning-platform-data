# Combining Unit Tests, Integration Tests, and Multiple Modules

Coverage is more meaningful when it reflects the different ways software is used. Unit tests check small units in isolation; integration tests check coordination between components; modules within the same project may have separate sources and tests while still depending on one another. Taking reports from only one test type or one module can miss important execution paths.

To combine coverage properly, you must understand which code each test suite runs, which revision reports came from, whether reports share the same coverage definition, and how tools merge data. You cannot directly add coverage percentages from unit tests, integration tests, or modules. You must merge execution data by unique code element, then recompute percentages over the defined scope.

In the **Continuous Inspection Fundamentals** module, this organization helps CI deliver consistent coverage evidence to the scanner, new-code tracking, and quality gate, while preventing missing or double-counted metrics when projects span multiple test levels and multiple modules.

## 1. Role of each test level in coverage

Different test levels can execute the same code with different goals and environments.

| Test type | Primary scope | What coverage typically helps observe |
|---|---|---|
| Unit test | Function, class, or small unit in isolation | Internal logic, conditions, branches, and boundary cases of the unit |
| Integration test | Interaction across classes, modules, services, or dependent systems | Paths across component boundaries, adapters, repositories, APIs, and communication handling |
| End-to-end test | Business flow spanning multiple components | Execution paths triggered by scenarios close to real-world usage |

Unit tests usually run fast and help pinpoint untested logic regions. Integration tests can execute code paths that appear only when connecting to databases, message brokers, APIs, or other modules. E2E tests provide additional evidence for cross-cutting flows, though they are usually slower and more environment-dependent.

Coverage does not reveal which test level executed code unless reports preserve metadata or are kept separated. Therefore, name and store reports by test type so each source can be inspected individually while also producing an aggregate report when needed.

## 2. Unit tests and integration tests complement each other

A unit test may mock dependencies to verify a class's logic without calling real systems. This isolates behavior and helps measure internal logic coverage. However, mocks can leave certain integration paths unexecuted.

Integration tests use real components or a more realistic environment, such as a containerized database, test HTTP server, or message broker. They can execute code across multiple modules simultaneously. Thus, integration coverage can fill in lines or branches unit tests have not traversed.

For example, `OrderService` calls `InventoryClient` and `OrderRepository`:

```text
Unit test:
  OrderServiceTest
    -> mock InventoryClient
    -> mock OrderRepository
    -> verifies order calculation and confirmation logic

Integration test:
  OrderFlowIT
    -> real OrderService
    -> real InventoryClient adapter
    -> test database
    -> verifies transaction and persistence results
```

Unit tests can verify branches when inventory is sufficient or insufficient using mocks. Integration tests additionally check request transformation, repository queries, transactions, and response mapping. Both test types may execute overlapping lines in `OrderService`, while extending coverage to different components.

### 2.1. When should individual reports be inspected separately?

Inspect coverage separately by test type when needing to:

- Check whether unit tests cover core logic.
- Spot integration tests failing to exercise adapters or communication flows.
- Investigate a branch executed only in a specific environment.
- Track runtime and stability of each test suite.
- Prevent integration tests from inflating total coverage while unit tests for critical logic remain weak.

Aggregate coverage answers a question about the union of observed execution paths across selected suites. It does not replace evaluating each suite's quality independently.

### 2.2. Do not treat integration coverage as a substitute for assertions

Integration tests can run through many lines of code yet verify too little. For instance, a test sends a request and receives HTTP 200 without verifying data was persisted properly, transactions committed cleanly, or inventory levels were not wrongly updated.

Read coverage alongside test reports and assertions. Coverage shows which code path ran; assertions show what the test verified.

## 3. Merging coverage from multiple test suites

When unit and integration tests produce separate reports, the team may need a combined report. The proper approach is usually merging coverage data at the line, statement, branch, or tool-supported element level, then recomputing percentages.

### 3.1. Aggregate coverage is the union of executed elements

Suppose a scope has 100 executable lines of code:

- Unit tests execute 60 lines.
- Integration tests execute 50 lines.
- 30 lines are executed by both suites.

The total number of lines executed by at least one suite is:

\[
|U \cup I| = |U| + |I| - |U \cap I|
\]

\[
= 60 + 50 - 30 = 80
\]

Thus, aggregate coverage is:

\[
\frac{80}{100} \times 100\% = 80\%
\]

Do not add 60% and 50% to get 110%. Nor should you average them to 55% if the goal is counting unique executed lines. The combined ratio must reflect the union of covered elements.

### 3.2. Use raw data or tool-supported merge mechanisms

Some tools generate separate execution data per test suite and provide a merge command. Others allow passing multiple reports into a single analysis run. Some systems support only one combined report in a specific format.

Prefer the coverage tool's official merge mechanism. Do not manually concatenate XML/LCOV files or sum counters without understanding the schema and merge rules. A report can store counts by line, branch, session, or source path; text concatenation can duplicate files or corrupt counters.

### 3.3. Keep individual reports alongside the aggregate report

Even when merging, keep separate unit and integration reports if the team needs to investigate. The aggregate report serves scope-wide metrics; individual reports reveal which test type executed which code.

## 4. Avoiding double-counting coverage data

A common error is treating each report as an independent slice of coverage. In reality, multiple reports can describe the same source file and the same line of code.

### 4.1. Same line appears in multiple reports

If unit tests and integration tests both execute line `validateOrder`, that line counts as only one covered line in total source coverage. Data may store hit counts, yet binary coverage typically only needs to know whether an element ran at least once.

For branch coverage, per-branch states must be merged. One branch might be executed by unit tests, and the other by integration tests. After merging, both branches can be marked covered if data and mappings align.

### 4.2. Same source reported under multiple paths

One job might record an absolute path like `D:/agent/work/project/src/OrderService.java`, while another records a relative path `src/OrderService.java`. If the system does not normalize source paths, the same file may be treated as two separate files, distorting numerator or denominator.

Run jobs with a consistent project root convention or use tool-supported source mapping. Verify file names, modules, packages, and paths after merging.

### 4.3. Do not mix reports from different revisions

A report from an old commit must not be merged with a report from a new commit merely because file names match. Source may have changed line counts, branch structures, or instruction positions. Every report in an aggregate set must belong to the same revision and compatible configuration.

## 5. Coverage in multi-module projects

A repository may contain multiple modules, each with its own sources, tests, dependencies, and reports. Example:

```text
commerce-platform/
├── shared-kernel/
│   ├── src/main/
│   └── src/test/
├── catalog-service/
│   ├── src/main/
│   └── src/test/
├── order-service/
│   ├── src/main/
│   └── src/test/
└── integration-tests/
    └── src/test/
```

Unit tests in `order-service` may focus on that module's source. Integration tests in `integration-tests` may invoke `order-service`, `catalog-service`, and `shared-kernel`. When tests run, coverage agents can capture data across multiple modules, but the system must know which source belongs to which project/module to aggregate accurately.

### 5.1. Per-module reports and project-wide reports

Teams usually need two views:

- **Module coverage:** percentage for each module, helping owners see which component lacks tests.
- **Aggregate/project coverage:** percentage across the entire project source scope, giving quality gates and dashboards an overall metric.

Do not inspect only aggregate coverage. A critical small module can have very low coverage yet be masked by a large module with high coverage in the combined figure.

### 5.2. Weighted project-wide coverage calculation

When modules have non-overlapping source sets and use the same coverage definition, the project-wide percentage should be computed from total covered elements divided by total coverable elements:

\[
C_{project} = \frac{\sum_i Covered_i}{\sum_i Total_i} \times 100\%
\]

Example:

| Module | Covered LOC | Total executable LOC | Coverage |
|---|---:|---:|---:|
| `shared-kernel` | 900 | 1,000 | 90% |
| `catalog-service` | 180 | 300 | 60% |
| `order-service` | 700 | 1,000 | 70% |
| **Project total** | **1,780** | **2,300** | **77.4%** |

Project-wide coverage is `1,780 / 2,300 = 77.4%`. Do not take the simple arithmetic mean of 90%, 60%, and 70% (73.3%) because modules differ in size.

In practice, tools may use line, statement, or branch elements instead of LOC. What matters is summing numerators and denominators of the same element type, scope, and measurement method.

### 5.3. Handling shared modules or double-counted sources

If the same shared library source is included in multiple projects or modules, summing every report can count that source multiple times. Define ownership and calculation scope:

- Shared source is counted once in the aggregate project.
- Independent projects can maintain separate reports if each owns a separate analysis.
- If a module is built multiple times under different configurations, decide whether those are distinct variants measured separately or one shared source scope.

Do not combine percentages from projects with overlapping scope without deduplicating sources. If the tool supports project hierarchies or aggregate reports, use the official mechanism and verify how it handles shared modules.

## 6. Integration tests can produce coverage for multiple modules

An integration test running in a dedicated test module executes code belonging to product modules. If you collect coverage only inside the test module's directory, the report may omit code in invoked services.

To collect properly, configure instrumentation/agents for all processes containing code to measure. With multi-process or containerized apps, you may need to enable the agent in each service, gather execution data from each environment, and merge per tool guidelines.

### 6.1. Single-process model

If integration tests and the application run inside the same JVM/process or instrumented runtime, a single agent can record execution data across loaded modules. Verify the agent covers desired classes/sources and does not measure only the test harness.

### 6.2. Multi-process or container model

In separated service architectures, the test runner may call APIs of one or more containers. Coverage of service code is collected only if service processes launch with appropriate instrumentation and a way to export execution data.

A workflow might be:

1. Build images or artifacts supporting coverage instrumentation for test environments.
2. Start each service with the coverage agent or config.
3. Run integration/E2E tests from the test runner.
4. Collect execution data from each service after tests complete.
5. Store service, module, commit, and build ID metadata.
6. Merge data by module/source mapping and generate reports.
7. Send reports to the scanner or save as artifacts.

Not all runtimes support the same approach. Container collection must follow tool documentation, potentially needing shared volumes, export endpoints, or shutdown/flush steps. Avoid pulling data from processes that have not flushed or from prior runs.

### 6.3. Assigning code-line ownership to the right module

An integration test can execute code in both calling and called modules. The combined report must map lines back to the module owning the source, rather than attributing all coverage to the test-containing module. Exact mapping depends on project structure and the analyzer.

## 7. Designing a CI pipeline for multiple test types and modules

The pipeline must ensure all reports are generated before aggregation and that the scanner runs on the exact same revision.

```mermaid
flowchart TD
    A[Checkout same commit] --> B[Build modules]
    B --> C[Per-module unit tests]
    B --> D[Start integration environment]
    D --> E[Integration tests]
    C --> F[Collect unit coverage reports]
    E --> G[Collect integration coverage reports]
    F --> H[Verify revision and source paths]
    G --> H
    H --> I[Merge execution data by module]
    I --> J[Generate aggregate and individual reports]
    J --> K[Run scanner]
    K --> L[Server processes and evaluates quality gate]
    L --> M[Publish results to PR]
```

This is a conceptual flow. Some projects run unit and integration tests sequentially; some run them in parallel. When running in parallel, use artifacts and an aggregation step with explicit dependencies so the scanner does not run before all required reports are ready.

### 7.1. Splitting jobs by module or test type

In large monorepos, separate jobs can be created per module or test group. Benefits include clear ownership, parallelism, and easier failure investigation. In return, the pipeline must manage artifacts, commit metadata, paths, and the aggregation step.

Conceptual structure:

```yaml
jobs:
  unit_shared:
    steps: [build_shared, run_unit_tests, upload_coverage]
  unit_catalog:
    steps: [build_catalog, run_unit_tests, upload_coverage]
  unit_order:
    steps: [build_order, run_unit_tests, upload_coverage]
  integration:
    steps: [start_services, run_integration_tests, collect_service_coverage]
  aggregate:
    needs: [unit_shared, unit_catalog, unit_order, integration]
    steps: [download_reports, validate_metadata, merge_coverage, run_scanner]
```

This is pseudocode, not direct configuration for a specific CI platform. Translate to actual syntax and ensure dependent jobs succeed only when reports upload cleanly.

### 7.2. Artifacts must be bound to the same revision

Each report or execution data file should carry metadata such as:

- Commit SHA and branch.
- Module and test type.
- Build/job ID.
- Runtime, compiler, and coverage tool versions.
- Source path or project root.
- Report generation timestamp.

Before merging, the aggregate step should verify reports belong to the same commit. If a job retries or grabs a stale artifact, detect it rather than silently mixing data.

### 7.3. Handling failed jobs or missing reports

If a required module's unit tests fail or an integration job fails to output a report, aggregate coverage is no longer complete for the defined scope. The pipeline must report status clearly. Do not drop the failed report and publish aggregate coverage as though all suites ran.

Depending on policy, CI may halt aggregation, mark the report incomplete, or allow an optional test type to be skipped with a recorded reason. Quality gates should never treat missing data as proof of passing coverage.

## 8. Report formats and the merge step

Coverage tools can output XML, LCOV, JSON, HTML, or proprietary execution data. Some formats suit human viewing; some suit merging or importing into analyzers.

| Data type | Role |
|---|---|
| Execution data | Raw or intermediate execution data, usable for merging |
| XML/LCOV/JSON coverage report | Structured data for schema-based import or exchange |
| HTML report | Visual report for developers; usually not the primary scanner input format |
| Aggregate report | Combined result across suites/modules per tool rules |

Not every tool can directly merge every format. Sometimes execution data must be merged first before outputting XML; sometimes a dedicated report merger is required; sometimes the analyzer accepts a list of multiple reports. Follow the exact sequence specified by the tool.

### 8.1. Checking source mapping after merging

After merging, inspect logs and reports to confirm:

- Recognized module and source file counts look reasonable.
- No files are duplicated due to differing paths.
- No source-file-not-found warnings appear.
- Test sources are not mistakenly counted into production coverage.
- Branch/line counters are not lost or unusually inflated.
- Report contains no data from an old revision.

### 8.2. Do not merge reports with differing coverage definitions

Do not mix line coverage with statement coverage, or branch coverage reports computed under different rules, and call the result a single percentage. If tools, languages, or analyzer versions define elements differently, keep reports separate or convert through a supported mechanism.

## 9. Module coverage and overall project coverage in quality gates

A quality gate can evaluate project-wide coverage or new-code coverage. In multi-module projects, decide whether the gate uses aggregate numbers or adds per-module conditions.

### 9.1. When using only aggregate coverage

A large high-coverage module can mask a small module with very low coverage. If the small module handles authorization, payments, or critical data, the overall percentage may fail to reflect real risk.

Also inspect per-module coverage and set dedicated requirements for critical components if the tool/pipeline supports it. The aim is not creating excessive gates, but ensuring high-risk components are not hidden behind aggregate numbers.

### 9.2. New-code coverage per module

If modules have separate baselines or release cadences, new-code scopes may also differ. Determine whether the gate computes new code project-wide, per module, or per branch. Avoid adding new-code percentages from modules with differing baselines without verifying their denominators.

### 9.3. Do not infer quality of every test type from total coverage

Total coverage can be high because integration tests traverse lots of code, yet unit tests may still lack checks for local logic. If the team requires unit tests for certain modules, track unit coverage separately or enforce corresponding test policies. An aggregate gate does not automatically prove every test level met its goals.

## 10. Full example: merging unit, integration, and module coverage

Suppose a project has two modules `catalog` and `order`. Reports are generated on the exact same commit and use the same line coverage definition.

**Step 1 – Unit tests:**

- `catalog` has 700/1,000 executable lines covered.
- `order` has 600/1,000 executable lines covered.

**Step 2 – Integration tests:**

- Integration tests execute an additional 150 lines in `catalog`, of which 100 lines were already covered by unit tests.
- Integration tests execute an additional 250 lines in `order`, of which 150 lines were already covered by unit tests.

**Step 3 – Merge by module:**

- `catalog`: 700 + (150 - 100) = 750 covered lines, 75% coverage.
- `order`: 600 + (250 - 150) = 700 covered lines, 70% coverage.

**Step 4 – Compute project-wide:**

\[
C_{project} = \frac{750 + 700}{1000 + 1000} \times 100\% = 72.5\%
\]

The combined result is 72.5%. Adding unit and integration percentages or summing line counts without subtracting overlap yields the wrong answer. Teams should still keep separate reports to see that `catalog` and `order` have different coverage levels.

## 11. Common errors when combining coverage

| Symptom | Possible cause | How to check |
|---|---|---|
| Unusually high total coverage | Summing covered counts from multiple reports with overlapping sources | Check merge logic and unique source file list |
| Total coverage lower than individual modules | Denominator includes additional sources lacking reports or wrong source mapping | Compare module inventory against imported reports |
| Integration tests run yet service coverage is 0 | Service process not instrumented or failed to export execution data | Check agent in process/container and flush/export steps |
| One file appears twice | Inconsistent absolute/relative paths | Normalize project root and source paths |
| Module missing from aggregate | Artifact not uploaded/downloaded or module excluded from scope | Check job dependencies and report path config |
| Coverage shifts across retries | Stale artifact used or flaky tests | Check build ID, commit SHA, and workspace data |
| Branch coverage drops after merge | Differing report types, missing branch data, or tool merge bug | Check format and branch counter merge logs |
| Test source inflates denominator | Wrong source/test classification config | Check test paths and production source scope |
| Gate passes even though integration job lacks report | Pipeline skips missing data | Check mandatory conditions and aggregate status |

## 12. Implementation workflow

1. **Map modules:** list production sources, test sources, dependencies, and owners.
2. **Select test suites:** determine which unit, integration, and E2E suites belong to mandatory coverage scope.
3. **Select tools:** verify the coverage tool supports languages, runtimes, processes, and report formats.
4. **Run suites individually:** produce separate reports to understand each test type's coverage contribution.
5. **Collect from all modules:** for tests spanning multiple services/processes, enable instrumentation on target components.
6. **Standardize metadata:** attach commit, module, suite, build ID, and source paths.
7. **Merge with supported tools:** merge execution data/reports per guidelines while keeping separate reports for investigation.
8. **Validate aggregate:** confirm unique source files, modules, numerators, denominators, and branch data.
9. **Import to scanner:** configure exact report paths/formats and check import logs.
10. **Evaluate gate:** review total coverage, new-code coverage, and critical modules; never treat missing reports as passing.
11. **Track trends:** compare across identical scope, revision, and coverage definitions.

## 13. Checklist before publishing aggregate coverage

- [ ] Clearly defined which unit, integration, and E2E suites are included in measurement.
- [ ] Individual suite reports are generated from the same commit.
- [ ] All modules to measure have matching sources and reports.
- [ ] Integration tests instrument the exact processes/containers holding product code.
- [ ] Execution data from multiple jobs is flushed and collected completely.
- [ ] Reports are merged using the tool's official mechanism.
- [ ] Percentages are computed from unique covered/total elements, not summed percentages.
- [ ] Shared modules or overlapping sources are handled to prevent double-counting.
- [ ] Source paths are normalized and mapped to the right modules.
- [ ] Production sources and test sources are classified separately.
- [ ] Reports from different revisions, coverage types, or tool definitions are not mixed.
- [ ] Both aggregate reports and per-suite/per-module reports are traceable.
- [ ] Scanner confirms all required reports were imported cleanly.
- [ ] Missing or failed required jobs/tests/reports are not treated as passing coverage.
- [ ] Quality gate accurately reflects overall scope and critical modules.

## 14. Key terminology to remember

| Term | Meaning |
|---|---|
| Unit test | Testing small units in an isolated scope |
| Integration test | Testing interactions between components |
| End-to-end test | Testing end-to-end flows across the system |
| Execution data | Data recording which code parts were executed |
| Coverage report | Coverage report generated from execution data |
| Report merge | Merging data/reports per tool rules |
| Aggregate coverage | Combined coverage across multiple suites or modules |
| Module coverage | Coverage of an individual module |
| Source mapping | Mapping report paths back to exact source files/modules |
| Instrumentation agent | Component recording execution inside process/runtime |
| Artifact | Output file stored and passed between CI jobs |
| Coverage overlap | Code elements executed across multiple suites/reports |

Combining unit tests, integration tests, and coverage from multiple modules gives teams visibility into more execution paths, yet is trustworthy only when data shares the same revision, maps cleanly to sources, and merges by unique code elements. Retain individual reports to understand each suite's contribution, use aggregate reports to evaluate overall scope, and inspect per-module coverage so weak components are not hidden. Only when the pipeline tightly controls artifacts, instrumentation, and report status does coverage become solid evidence for continuous inspection and quality gates.
