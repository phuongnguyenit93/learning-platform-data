# Distinguishing Execution Data, XML Reports, and HTML Reports

## 1. Three data forms serving three distinct purposes

In continuous inspection, coverage (test coverage) shows which parts of code were executed during test runs. To compute and use this metric, the workflow typically produces several kinds of files or data at different stages.

Three concepts must be distinguished:

- **Execution data:** information collected while the program runs tests, indicating probes, lines, branches, or code units the runtime traversed according to the tool's measurement method.
- **XML report:** structured representation of coverage results, suited for machine reading, CI integration, quality platforms, or aggregation systems.
- **HTML report:** visual presentation for humans to view coverage percentages, packages, classes, files, lines, and covered branches.

These three forms are connected in the same workflow but are not synonymous. Execution data is runtime input or evidence for the tool to analyze. XML and HTML are typically two report formats generated from that analysis, serving two different audiences.

An execution data file is not necessarily openable directly in a text editor. XML has structure for automated integration. HTML helps reviewers navigate and inspect details. Having HTML does not guarantee CI received XML; having XML does not prove runtime data came from the exact commit.

## 2. Coverage data generation lifecycle

A common workflow has these steps:

1. The coverage tool prepares or instruments the program, or attaches an agent to observe execution.
2. Unit tests, integration tests, or other tests run the program.
3. The tool records execution data across test sessions.
4. The tool analyzes execution data alongside build metadata, bytecode/binaries, and matching source.
5. The tool calculates line, branch, instruction, method, or other measures depending on capabilities.
6. The tool outputs an XML report for automated systems and HTML for human readers.
7. CI or the quality platform imports XML, while developers open HTML to inspect granular locations.

General flow:

~~~mermaid
flowchart TD
    A[Source code and build config] --> B[Build / compile]
    B --> C[Instrument or attach coverage agent]
    C --> D[Run unit and integration tests]
    D --> E[Coverage execution data]
    B --> F[Class / binary and source mapping]
    E --> G[Analyze coverage]
    F --> G
    G --> H[XML report]
    G --> I[HTML report]
    H --> J[CI / quality platform]
    I --> K[Developer / reviewer]
~~~

Depending on the tool, instrumentation may occur at compile time, at JVM/runtime startup, or via another mechanism. Some platforms save runtime data in binary files; some stream data to a collector or server. The diagram is a conceptual model, not a universal specification of command names or file formats.

## 3. What is execution data?

Execution data is the record collected by the tool while tests run. It describes which parts of the program were reached per the tool's measurement mechanism.

For example, with instrumentation-based coverage tools, the tool may insert probes into bytecode or attach an agent to record which probes fired. Once tests finish, the data is written out for the tool to analyze.

Execution data may contain or reference:

- Identifiers of classes, modules, or measured code units.
- Executed probes or code regions.
- Session or test run information.
- Traces needed to link runtime data to corresponding classes/binaries.
- Tool- and version-dependent metadata.

There is no universal execution data format across all languages and tools. It may be a binary file, in-memory data, an intermediate file, or data sent to a collection service.

### 3.1. Execution data is usually not a human-readable report

Execution data typically lacks full presentation details such as readable package names, color-highlighted source code, or summary tables for reviewers. A binary file may not open cleanly in a text editor; even if opened, its contents are not necessarily meaningful to humans.

Tools need additional build metadata and source mapping to turn runtime data into coverage metrics. Execution data alone is usually insufficient for a complete report without version-matched classes/binaries and corresponding source.

### 3.2. Why must matching classes/binaries from the run be retained?

Execution data is usually bound to the classes or binaries that ran. If you take execution data from one build and analyze it with class files compiled from a different commit, the tool may:

- Fail to match class identifiers or checksums.
- Map probes to the wrong source lines.
- Report missing classes or missing data.
- Miscalculate or skip part of coverage.
- Display warnings about incompatible data.

Therefore, execution data and reports should be generated from the same commit, build, and corresponding set of classes. When tests run against compiled artifacts, do not replace class files between running tests and generating reports.

## 4. Instrumentation and collecting data during test runs

Instrumentation is one way tools observe program execution. Depending on the tool, approaches include:

- **Compile-time instrumentation:** code or bytecode is transformed during build to record activity.
- **Runtime agent:** an agent is loaded when the program runs and collects data.
- **Source instrumentation:** source code is transformed or wrapped with measurement calls before execution.
- **Runtime/API integration:** the framework or runtime provides hooks to gather execution info.

Some tools combine multiple approaches. Not every type of coverage needs the same mechanism.

When setting up tests, confirm the agent or instrumentation is genuinely enabled for the target process. If tests spawn child processes, separate containers, or isolated services, data may go uncollected unless configuration propagates into those environments.

### 4.1. Unit tests and integration tests

Unit tests typically run small units in the same process or controlled environment. Integration tests may launch the application, workers, or multiple services. Consequently, data may be recorded across multiple sessions or multiple processes.

If the team wants to aggregate coverage across both unit and integration tests, verify:

- Does each test task produce execution data?
- Are data files saved to distinct paths to avoid overwriting?
- Does the tool support merging/aggregating multiple sessions?
- Do measured modules share the same build and source version?
- Is data from child processes or containers transferred to the aggregation location?

Merge only compatible execution data. Combining data from different commits or different class versions can produce distorted reports.

### 4.2. Tests that do not run produce no coverage evidence

If a test is skipped, not discovered, or aborts before executing, it contributes no triggered probes. If an entire test task does not run, execution data may be missing or empty.

A 0% coverage report might reflect that no code ran, yet it can also signal that test reports were not produced, the agent failed to operate, or data was not found. Inspect logs and configuration before concluding code is completely untested.

## 5. Measures calculated from execution data

Coverage has more than one definition. Tools can measure multiple types of units:

- **Line coverage:** proportion of executable lines executed at least once.
- **Statement coverage:** proportion of statements executed, if supported by language and tool.
- **Branch coverage:** proportion of control branches executed, e.g., true/false branches of conditions.
- **Instruction coverage:** proportion of instructions or bytecode units executed.
- **Method/function coverage:** proportion of methods or functions invoked.
- **Condition coverage:** proportion of sub-conditions taking the measured values, depending on tool.

Definitions and denominators can differ. Two tools may report different coverage on the same test suite due to differences in instrumentation, counted code constructs, and exclusion rules.

Illustrative example:

~~~text
if (amount > 0) {
    charge(amount);
} else {
    reject();
}
~~~

If tests run only the case where `amount` is greater than 0, the line calling `charge` executes while the `else` branch does not. Line coverage and branch coverage will therefore yield different results.

Coverage shows which code paths tests traversed. It does not by itself prove tests verified the right outcomes. A test can call a function without assertions checking the return value.

## 6. What is an XML report?

XML is a structured data format commonly used to exchange results between tools. Coverage XML can represent data at project, package, class, file, method, line, and branch levels depending on schema.

CI or quality platforms can read XML to:

- Import line/branch coverage.
- Link coverage with source files.
- Display coverage on PRs or dashboards.
- Compute new-code coverage or overall coverage.
- Apply quality gate conditions.
- Store history and aggregate by project/module.

### 6.1. XML is meant for machine reading and integration

Unlike HTML, XML has explicit data structure. A parser can read attributes, elements, and relationships between levels to extract metrics without scraping presentation markup.

However, there is no single universal XML coverage schema across all tools. Some ecosystems use Cobertura format; some use JaCoCo format; other platforms have proprietary schemas or convert via intermediate formats. CI must be configured to accept the right XML type.

### 6.2. Illustrative XML example

The snippet below only illustrates structured coverage representation; element and attribute names are not a universal schema across tools:

~~~xml
<coverage line-rate="0.82" branch-rate="0.75">
  <file path="src/PaymentService.java">
    <line number="18" hits="4"/>
    <line number="19" hits="0"/>
    <line number="20" hits="2"/>
  </file>
</coverage>
~~~

In the example, the `hits` attribute illustrates how many times a line executed. An actual schema may use different field names, hierarchy levels, and representations.

### 6.3. XML requires mappable source paths

An XML report may contain relative paths, absolute paths, or file names per the tool's rules. If CI runs inside containers, different workspaces, or separate agents, paths in XML may not match the current source checkout.

Confirm:

- Can paths in XML be mapped to source by the quality platform?
- Do referenced files exist in the checkout of the commit under analysis?
- Are source roots, module roots, and generated-code directories properly distinguished?
- Are file names case-sensitive in the execution environment?
- Does XML contain sufficient line/branch details required by the platform?

Syntactically valid XML may still fail to import if the schema or paths do not match.

## 7. What is an HTML report?

HTML coverage is a visual report generated for developers, reviewers, and quality owners to read. It usually has an overview page and navigable detail pages.

An HTML report may display:

- Overall coverage percentage.
- Coverage by project, package, module, or class.
- Ranked table of low-coverage files.
- Source lines that executed or did not execute.
- Control branches that ran and missing branches.
- Colors or markers distinguishing covered, missed, or partially covered sections.
- Links from overview down to specific classes, methods, and lines.

HTML helps human readers understand where tests are missing and decide what to add. It is not a stable data-exchange format like XML.

### 7.1. HTML serves investigation and review

For example, the overview dashboard shows the `billing` package has low coverage. A reviewer can open the package, select class `PaymentService`, and inspect unexecuted lines and branches.

From there, the team can identify:

- Which logic has no tests.
- Which error branches or boundary values did not run.
- Which files have many uncovered lines.
- Which areas need additional tests or design review.

HTML aids navigation and understanding, yet readers must still inspect test assertions and business requirements. A line marked covered does not prove that line's behavior was verified.

### 7.2. HTML is not a default integration data source

Some CI systems save or publish HTML as an artifact for users to open. However, quality platforms typically require XML or a supported machine-readable format to import metrics.

Do not configure an XML import step by pointing it at `index.html`. HTML may contain numbers rendered for humans, yet it does not follow the import schema expected by APIs.

Conversely, having XML does not mean HTML exists. For visual detail inspection, the pipeline must generate HTML or use the quality platform's UI if the platform offers equivalent views.

## 8. Comparing the three data types

| Criterion | Execution data | XML report | HTML report |
|---|---|---|---|
| When generated? | During or immediately after tests run | After analyzing execution data | After coverage analysis |
| Purpose | Record runtime evidence | Automated data exchange and import | Visual inspection and investigation |
| Primary consumer | Coverage tool/collector | CI, quality platform, parser | Developers, reviewers, QA |
| Structure | Typically tool-dependent; may be binary | Schema-based XML | HTML, CSS, JavaScript, and related assets |
| Directly readable? | Usually inconvenient | Readable, though usually needs a parser for processing | Openable in a browser |
| Contains color-highlighted source? | Usually no | Usually no | Usually yes if tool supports it |
| Used as coverage import input? | Usually requires an analysis tool to convert first | Usually yes, if right schema | Usually no |
| Used to view untested lines? | Inconvenient | Inferable from data but hard to view visually | Best suited |
| Depends on matching build/source? | Yes | Yes | Yes |

Core takeaway: execution data records the run; XML exchanges structured results; HTML presents results for human investigation.

## 9. Example artifact layout in a pipeline

File names depend on tool and configuration. An illustrative structure could be:

~~~text
build/
  coverage/
    runtime-data/
      coverage.exec
    reports/
      coverage.xml
      html/
        index.html
        package-summary.html
        source/
          PaymentService.html
~~~

In this example:

- `coverage.exec` represents execution data for a specific tool.
- `coverage.xml` is the machine-readable report.
- `html/index.html` is the overview page of the HTML report.
- Nested pages display package, class, or line-level source details.

These are only example names. Other tools may produce `.dat`, `.profdata`, `.info`, `cobertura.xml`, `jacoco.xml`, or different directory layouts. Do not rely solely on file extension to conclude a file can be imported; verify actual format and schema.

## 10. Configuring CI to generate and use reports properly

A pipeline typically needs to separate these steps:

### Step 1: Build and run tests with coverage enabled

Configure the agent or instrumentation for the right process. Ensure tests run on the exact commit and do not accidentally reuse data from a prior build.

### Step 2: Save execution data

Choose a stable path and ensure test tasks do not overwrite each other's data. If there are multiple modules or processes, use distinct naming or directories.

### Step 3: Aggregate and generate reports

Use matching classes/binaries and source from the run to analyze execution data. If combining unit and integration tests, verify data files are compatible and merge per tool guidelines.

### Step 4: Output XML and HTML

Explicitly configure both outputs if the team needs both automated integration and detailed inspection. Check files are created at expected paths and are non-empty.

### Step 5: Import XML into the quality platform

Configure the right path, format, and module mapping. Ensure the import step runs after XML is generated and before the server evaluates coverage or quality gates.

### Step 6: Save HTML as an artifact

Attach the HTML folder or publish via internal artifact hosting so reviewers can open reports. If HTML spans multiple linked files, save the entire directory instead of only `index.html`.

### Step 7: Verify results

Check CI logs, import status, dashboard coverage, and HTML details. If numbers do not match, investigate commit, scope, exclusions, and calculation before altering gate thresholds.

## 11. Common errors and how to diagnose them

| Symptom | Possible cause | How to check |
|---|---|---|
| No execution data | Agent not loaded, tests did not run, other process uninstrumented | Check runtime config, test logs, and output files |
| Empty execution data | Tests skipped, stopped early, or did not execute in-scope code | Check executed test count and session logs |
| Execution data exists but report generation fails | Missing classes/binaries, wrong version, or analysis error | Confirm build output and execution data share the same commit |
| XML fails to import | Wrong schema, wrong path, or parser lacks format support | Read import errors and supported-format docs |
| HTML opens yet dashboard has no coverage | XML not generated or import step did not run | Check XML artifact and quality scanner logs |
| XML has data yet HTML lacks pages/source | Missing source, classes, or report task incomplete | Check report config and source roots |
| Unusually 0% coverage | Tests did not run, wrong-commit report, mapping error, or excluded scope | Check execution data, source mapping, and commit |
| Coverage swings widely across runs | Flaky tests, changed scope, different builds, or bad data merge | Compare commit, test suite, exclusions, and tool version |
| Report lists classes no longer in source | Stale class files or leftover report artifacts | Clean build output safely and regenerate from same commit |
| Broken links inside HTML | Saved only index or missing accompanying assets | Publish the entire report folder keeping structure intact |

When investigating, trace in order: did tests run, was execution data generated, was the report generated, was XML imported, and does HTML have all assets. This pinpoints whether the fault lies in collection, analysis, integration, or presentation.

## 12. Ensuring consistency among execution data, XML, and HTML

The three data forms are comparable only when derived from the same analysis run or intentionally aggregated data.

Verify:

- Same commit SHA and branch.
- Same build output or classes/binaries.
- Same source set and exclusions.
- Same test suite or merged execution data set.
- Same tool version and coverage configuration.
- Same rules filtering generated code, test code, and third-party libraries.
- Same line/branch coverage definitions when cross-checking figures.

If XML reports 82% while HTML reports 76%, do not jump to assuming one file is wrong. They may have been produced by two different report tasks using different source sets, exclusions, or test data. Check metadata and report generation commands before comparing.

### 12.1. Avoid reusing stale files

A common cause is CI retaining artifacts from a previous build. If current tests fail to produce execution data yet the report task reads an old file, the pipeline may output a seemingly valid report that does not reflect the current commit.

Use per-build output directories or safely clean pipeline-generated outputs before running. Avoid deleting shared directories if parallel jobs are actively writing data there.

### 12.2. Controlled data merging

To aggregate unit and integration coverage:

1. Generate separate execution data for each test task.
2. Confirm all tasks use the exact matching classes/binaries.
3. Merge using the coverage tool's merge functionality.
4. Generate XML and HTML from the combined dataset.
5. Record which test suites were included in the report.

Do not merge data from different source versions or builds simply to raise coverage. That invalidates the measurement.

## 13. Using XML and HTML in quality inspection

### 13.1. XML is input for automation

Quality scanners or CI can read XML to import coverage and compute gate conditions. Verify:

- Report type is supported by the platform.
- XML path exists when the scanner runs.
- XML is non-empty and matches schema.
- Source paths map to the current checkout.
- Report belongs to the right module and commit.
- Import step happens before quality gate evaluation.

A scanner can finish successfully without importing coverage if path configuration is wrong or format is unsupported. Therefore, read import logs rather than relying solely on the test runner's exit code.

### 13.2. HTML supports review and investigation

Reviewers can use HTML to locate unexecuted regions and request additional tests. HTML is especially helpful for inspecting specific lines/branches, though it should be stored as an artifact of the exact build to prevent opening an old report by mistake.

### 13.3. Do not equate coverage with test quality

Both XML and HTML can show coverage percentages, yet neither can answer on its own:

- Do assertions check the right outcomes?
- Do tests cover boundary values and error cases?
- Do tests verify permissions, data, and security behavior?
- Are tests stable or frequently flaky?
- Were critical business flows tested at the right level?

Coverage is one signal. Combine it with test reviews, mutation testing where appropriate, integration tests, and operational evidence.

## 14. Practical example: from tests to quality gate

Suppose a Java service runs unit tests and integration tests in CI. The team uses a coverage tool to collect data and generate reports.

1. Build creates class files for the current commit.
2. Test tasks run with the coverage agent and write execution data for each test type.
3. Pipeline merges compatible execution data.
4. Report task generates `coverage.xml` and an HTML directory from collected data alongside matching classes/sources.
5. Quality scanner reads XML at the configured path and sends data to the server.
6. Server processes results and computes new-code coverage.
7. Developer opens the HTML artifact to inspect untested classes or branches.
8. CI reads the quality gate for that exact analysis; if coverage is below threshold, the PR needs additional tests or data investigation before acceptance.

Suppose XML shows new-code line coverage reached 84% and the gate requires at least 80%. The gate may pass its coverage condition. However, the reviewer still checks HTML and test code to verify important branches have suitable assertions. If an error-handling branch did not run, overall line coverage can still look high; the team needs to decide whether a branch test should be added.

## 15. Checklist for generating and using coverage reports

### Collecting execution data

- [ ] Coverage agent or instrumentation is enabled for the right process.
- [ ] Test tasks actually run and are not unexpectedly skipped.
- [ ] Execution data is written to the right path.
- [ ] Different processes/modules do not overwrite each other's data.
- [ ] Data belongs to the exact commit and build.

### Generating XML and HTML

- [ ] Classes/binaries and source match the execution data.
- [ ] Execution data files are merged only when compatible.
- [ ] XML is generated in the exact schema supported by the integration target.
- [ ] HTML is generated completely with all accompanying pages and assets.
- [ ] Reports from prior builds are not mistakenly reused.

### CI integration and review

- [ ] Quality scanner points to the exact XML path.
- [ ] Logs confirm XML was imported.
- [ ] Dashboard coverage belongs to the right analysis and commit.
- [ ] HTML artifact opens and navigates completely.
- [ ] Reviewers inspect unexecuted lines/branches.
- [ ] Coverage is reviewed alongside assertions, test design, and business requirements.

## 16. Key principles to remember

Execution data, XML reports, and HTML reports are three output forms with distinct roles in the coverage workflow. Execution data records runtime evidence; XML provides machine-readable structure for CI and quality platforms to integrate; HTML presents results for developers to investigate and review.

For trustworthy numbers, generate data from the exact commit, use matching classes/binaries and source, output the right formats, configure import paths accurately, and store complete HTML artifacts. Coverage reflects only the executed code as measured by the tool; test quality must still be judged through assertions, boundary cases, security testing, and business requirements.
