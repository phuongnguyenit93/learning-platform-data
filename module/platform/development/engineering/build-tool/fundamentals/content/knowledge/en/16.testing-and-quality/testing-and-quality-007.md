# Coverage Reports and the Limits of a Single Percentage

Test coverage indicates whether a portion of source code was executed during the measured test runs. Coverage reports help teams find untested code regions, identify untraversed conditional branches, and track changes over time. However, a number like "85% coverage" does not prove the application is correct, that tests have strong assertions, or that all critical scenarios have been verified.

To use coverage properly, you need to know which type of coverage the tool is measuring, which classes/files make up the denominator, which tests ran, how execution data was collected, and where percentage thresholds apply. For Java projects using Gradle, JaCoCo is a common tool for collecting execution data, generating HTML/XML reports, and enforcing coverage thresholds in the build.

## 1. What Does Test Coverage Measure?

Coverage measures the extent to which code is executed during one or a group of runs. Coverage tools instrument bytecode or attach an agent to record which parts of the code executed. After tests finish, the tool reconciles the execution data against the classes included in the report.

For example, a method with two branches:

```java
public String classify(int age) {
    if (age >= 18) {
        return "adult";
    }
    return "minor";
}
```

If a test only calls `classify(20)`, the condition check and the `"adult"` branch are executed, while the `"minor"` branch has not been traversed. The report can show which lines or branches remain uncovered. That suggests examining tests for the under-18 case, yet it does not by itself prove the existing test checks the right result.

Coverage is typically expressed as a ratio:

\[
\text{Coverage} = \frac{\text{Number of covered elements}}{\text{Total number of counted elements}} \times 100\%
\]

What counts as an "element" depends on the coverage type: instruction, line, branch, method, or class. Therefore, before comparing two percentages, confirm they use the same metric and the same code scope.

## 2. Common Coverage Types

A JaCoCo report can display several counters. Each counter answers a different question.

| Coverage Type | What It Measures | What It Helps Detect |
|---|---|---|
| Instruction coverage | Number of bytecode instructions executed. | Execution level at bytecode granularity; finer-grained than line coverage. |
| Line coverage | Number of source lines with at least one executed instruction. | Which lines have not run during tests. |
| Branch coverage | Number of control-flow branches traversed, typically including `if` and `switch` branches. | Which conditions or decision paths have not been tested. |
| Method coverage | Number of methods executed at least once. | Which methods were never invoked within the measured scope. |
| Class coverage | Number of classes executed at least once. | Which classes were never touched. |
| Complexity coverage | Coverage of independent paths related to cyclomatic complexity. | Indicates remaining unexecuted branching logic. |

Do not conflate different counters into a single meaning. A project can have 95% line coverage yet much lower branch coverage if tests only take one direction through complex conditions.

### 2.1. Instruction Coverage

The Java compiler turns source code into bytecode. A single Java line can produce multiple instructions, and multiple lines can map to a group of instructions. JaCoCo tracks instructions at the bytecode level to measure executed instructions.

Instruction coverage can spot unexecuted code even when line coverage looks high. However, an instruction is a technical unit of bytecode, not a unit of business behavior. A high instruction percentage does not say tests verified return values, exceptions, or post-operation state.

### 2.2. Line Coverage

Line coverage indicates whether a source line had any instructions executed. A line counts as covered if at least one corresponding instruction ran; if none ran, the line is missed.

Example:

```java
public int discount(int amount) {
    if (amount > 1000) {
        return 100;
    }
    return 0;
}
```

A test with `amount = 1500` executes `return 100`, without executing `return 0`. The line report exposes the unexecuted line. However, line coverage does not show whether the test actually verified the returned value.

Line coverage relies on debug/source mapping information written by the compiler into class files. If line number info is stripped or code is auto-generated, reports may display differently from expectations.

### 2.3. Branch Coverage

Branch coverage focuses on control-flow branches. With `if/else`, each direction can be a separate branch. With `switch`, cases create corresponding branches. A test suite can execute a conditional line while taking only one path, yielding high line coverage alongside low branch coverage.

Example:

```java
public boolean canWithdraw(int balance, int amount) {
    if (amount > 0 && amount <= balance) {
        return true;
    }
    return false;
}
```

Scenarios to consider include:

- `amount` positive and not exceeding balance.
- `amount` equal to 0 or negative.
- `amount` greater than balance.
- `balance` at boundary values.

Branch coverage helps spot untraversed decision directions, yet it does not mean every combination of boolean operands was tested. Nor is it MC/DC or exhaustive condition coverage. A compound condition has more input combinations than the branches the tool reports.

### 2.4. Method and Class Coverage

Method coverage counts methods invoked at least once; class coverage counts classes executed at least once. Both metrics help locate completely untouched code, though they are less detailed than line or branch coverage.

A method can be invoked while executing only a subset of its branches. A class can be instantiated while important methods remain uncalled. Therefore, method and class coverage should usually be read alongside line and branch coverage.

### 2.5. Complexity Coverage

JaCoCo calculates cyclomatic complexity from the control-flow structure of bytecode. This metric reflects the minimum number of independent paths to consider for covering branches under that model. Complexity coverage shows how much of the calculated complexity has been covered.

Complexity is not the exact number of tests to write, nor does it measure business difficulty. A method with low complexity can still require many tests due to boundary inputs, state, dependency errors, or external interactions.

## 3. Why Can a Single Percentage Be Misleading?

A coverage percentage always has a denominator. If the counted scope changes, the percentage can shift even though test quality did not change.

Suppose a project has 100 counted lines and 80 were executed. Line coverage is 80%. If the team excludes 20 lines from the report scope without changing any tests, the percentage rises to 100% of the remaining 80 lines. Untested code still exists; only the denominator changed.

Factors that alter the ratio:

- Adding or removing classes from the report scope.
- Excluding generated code, DTOs, configuration, or adapters from the report.
- Changing which source sets or test suites are included in a run.
- Including integration tests or dropping tests from CI.
- Using class files from a different revision than the viewed source.
- Leftover stale execution data or multiple runs merged together.
- Changes in how the tool maps bytecode back to source lines.

Thus, a percentage only makes sense alongside the code scope, counter type, test set, and commit/build that produced the data.

## 4. High Coverage Does Not Mean Good Tests

Coverage measures whether code ran, not assertion quality. A test can invoke every method without verifying a single result.

For example, the following test causes the method to count as covered:

```java
@Test
void calculatesTotal() {
    PriceCalculator calculator = new PriceCalculator();
    calculator.total(200, 3);
}
```

Because the test has no assertions, it still passes even if the method returns the wrong number. A good test verifies behavior:

```java
@Test
void calculatesTotal() {
    PriceCalculator calculator = new PriceCalculator();

    assertEquals(600, calculator.total(200, 3));
}
```

Even with assertions, a test might check only one happy path while missing boundary values, invalid inputs, abnormal states, or side effects. Coverage does not assess test independence, assertion clarity, stability, repeatability, or data representativeness.

Ways coverage can rise without meaningfully improving quality:

- Calling methods just to mark lines covered without asserting outcomes.
- Writing tests for trivial getters/setters while critical business logic goes untested.
- Excluding many packages from reports to inflate percentages.
- Writing overly implementation-coupled tests that break on minor internal refactors.
- Running only easy-to-pass tests while skipping critical integration tests.

Use coverage to prompt questions: "Why has this code never executed?" and "If this branch runs, what should the test assert?" Never treat it as an independent maximization target divorced from product behavior.

## 5. Collecting Coverage with JaCoCo in Gradle

JaCoCo is a coverage tool for Java. Gradle provides the `jacoco` plugin to attach the collection agent to test tasks, save execution data, and generate reports.

Example `build.gradle` using Groovy DSL:

```groovy
plugins {
    id 'java'
    id 'jacoco'
}

jacoco {
    toolVersion = '0.8.13'
}

tasks.test {
    useJUnitPlatform()
    finalizedBy tasks.jacocoTestReport
}

tasks.jacocoTestReport {
    dependsOn tasks.test

    reports {
        html.required = true
        xml.required = true
        csv.required = false
    }
}
```

The JaCoCo version in this example is an explicitly pinned illustrative value; projects should choose a version matching their JDK, Gradle version, and upgrade policy. Never let the coverage tool version change silently between builds.

The plugin creates the `jacocoTestReport` task to analyze execution data from the `test` task and produce reports. With default configuration, the HTML report typically sits under `build/reports/jacoco/test/html/`, and the XML report sits under `build/reports/jacoco/test/jacocoTestReport.xml`. Paths can vary if the project customizes report destinations.

### 5.1. Meaning of `finalizedBy` and `dependsOn`

In the example:

- `test.finalizedBy jacocoTestReport` registers the report task as a finalizer of `test`, so reports are generated after `test` whenever `test` executes.
- `jacocoTestReport.dependsOn test` ensures the report task has fresh test data by requiring `test` to run first.

Declaring both is commonly used so developers can run `test` and receive reports. If someone invokes `jacocoTestReport` directly, the dependency ensures `test` runs beforehand. For builds with multiple test tasks or separate suites, configure corresponding reports for each execution data source.

### 5.2. Kotlin DSL

Example `build.gradle.kts`:

```kotlin
plugins {
    java
    jacoco
}

jacoco {
    toolVersion = "0.8.13"
}

tasks.test {
    useJUnitPlatform()
    finalizedBy(tasks.jacocoTestReport)
}

tasks.jacocoTestReport {
    dependsOn(tasks.test)
    reports {
        html.required.set(true)
        xml.required.set(true)
        csv.required.set(false)
    }
}
```

Task names and report APIs are provided by the JaCoCo plugin. When using a different Gradle version or custom test suites, verify the matching API for your project's Gradle version.

## 6. Reading a JaCoCo Report

The HTML report typically has a hierarchical structure:

```text
build/reports/jacoco/test/html/
├── index.html
└── com.example/
    ├── index.html
    └── PriceCalculator.html
```

The overview page shows ratios by package and project. You can drill into packages, classes, and source views to inspect covered and missed lines. JaCoCo typically uses colors to distinguish covered, partly covered, and missed lines; exact colors depend on the report theme.

When opening a report, read in this order:

1. Confirm the report belongs to the right build/commit and test run.
2. Check the counter of interest, such as line or branch.
3. Identify packages/classes contributing the most missed instructions or branches.
4. Open the source view to locate unexecuted branches.
5. Read the business logic and identify which tests need to be added.
6. Write tests asserting important outcomes or states.

Do not simply pick the class with the lowest percentage. A low-risk utility class having lower coverage matters less than a payment or authorization service. Prioritize by impact, complexity, failure cost, and change frequency.

## 7. Setting Coverage Thresholds and Failing the Build

Coverage reports show results; coverage verification enforces rules so the build stops if ratios fall below thresholds. With Gradle JaCoCo, the `jacocoTestCoverageVerification` task performs this check.

Example setting a minimum 80% line coverage threshold:

```groovy
tasks.jacocoTestCoverageVerification {
    violationRules {
        rule {
            limit {
                counter = 'LINE'
                value = 'COVEREDRATIO'
                minimum = 0.80
            }
        }
    }
}
```

`minimum = 0.80` means the covered line ratio must be at least 0.80, i.e., 80%. This is a decimal ratio, not the number 80.

The verification task does not automatically become part of `check` by default. If you want CI to enforce coverage whenever `check` runs, wire the task explicitly:

```groovy
tasks.check {
    dependsOn tasks.jacocoTestCoverageVerification
}
```

Then:

```bash
./gradlew check
```

runs tests and checks coverage according to the configured dependency graph. If a threshold is not met, the verification task fails and `check`/`build` fails as well.

### 7.1. Checking Multiple Counter Types

You can set separate thresholds for lines and branches:

```groovy
tasks.jacocoTestCoverageVerification {
    violationRules {
        rule {
            limit {
                counter = 'LINE'
                value = 'COVEREDRATIO'
                minimum = 0.80
            }
            limit {
                counter = 'BRANCH'
                value = 'COVEREDRATIO'
                minimum = 0.70
            }
        }
    }
}
```

All limits within the same rule must be satisfied. Additional rules can be scoped per class or package to protect critical code.

### 7.2. Scoping by Class or Package

Example applying a rule only to classes in a business package:

```groovy
tasks.jacocoTestCoverageVerification {
    violationRules {
        rule {
            element = 'CLASS'
            includes = ['com.example.service.*']

            limit {
                counter = 'LINE'
                value = 'COVEREDRATIO'
                minimum = 0.85
            }
        }
    }
}
```

This rule scopes evaluated classes using the include pattern. Confirm the pattern matches the class names JaCoCo reports, especially for inner classes and generated classes. If no classes match, the rule may not enforce the intended check.

## 8. Choosing Meaningful Thresholds

No single coverage percentage fits every project. Thresholds depend on product type, risk level, test suite maturity, ability to control external systems, and maintenance cost.

A practical policy might:

- Set a project-wide minimum threshold to prevent continuous coverage erosion.
- Set higher thresholds for critical business packages such as payments, authorization, or pricing.
- Prioritize branch coverage for logic with heavy branching and many edge cases.
- Allow justified exclusions for generated code, adapters, or platform glue.
- Raise thresholds gradually as the team improves the test suite, rather than imposing a sudden high bar that blocks every change.
- Review coverage on newly added code in pull requests alongside the repository's overall ratio.

A 100% line coverage threshold may be impractical or not worth the cost for every system. Conversely, a low threshold does not ensure risky code is tested. Percentages should serve as control signals, while prioritization relies on business risk and code structure.

## 9. Excluding Code Responsibly from Reports

Auto-generated classes or classes outside direct testing scope can make overall percentages harder to interpret. JaCoCo allows filtering the class directories analyzed.

Example excluding generated classes from the report:

```groovy
tasks.jacocoTestReport {
    classDirectories.setFrom(files(classDirectories.files.collect {
        fileTree(dir: it, exclude: [
            '**/generated/**',
            '**/*Generated.class'
        ])
    }))
}
```

If classes are excluded from the report without also excluding them from verification, reports and thresholds will evaluate two different scopes. When customizing class directories, apply the same scope to both `jacocoTestReport` and `jacocoTestCoverageVerification`.

Never exclude code merely because it is hard to test or has a low score. Generated code, framework glue, or annotation-processor output may call for different testing strategies, yet handwritten business logic should stay inside the measured scope. Every exclusion should have a rationale, an owner, and a review schedule.

## 10. Distinguishing Unit Tests, Integration Tests, and Coverage Data

Coverage reflects tests executed with the JaCoCo agent attached to the process. If CI runs only unit tests, the report shows only code executed by unit tests. Integration tests may traverse other code paths, yet those only count if their execution data is included in the report.

A project might separate tasks:

```groovy
tasks.register('integrationTest', Test) {
    description = 'Runs integration tests.'
    group = 'verification'
    testClassesDirs = sourceSets.test.output.classesDirs
    classpath = sourceSets.test.runtimeClasspath
    shouldRunAfter tasks.test
}
```

This is only an illustrative skeleton for a separate test task; real projects typically need a dedicated `integrationTest` source set, dependency configurations, and appropriate test filtering. The JaCoCo plugin can produce separate execution data per `Test` task. To combine results, the report must read the corresponding execution data files.

Example configuring a report taking multiple execution data sources:

```groovy
tasks.register('combinedCoverageReport', JacocoReport) {
    dependsOn tasks.test, tasks.integrationTest

    executionData tasks.test, tasks.integrationTest
    sourceDirectories.from(sourceSets.main.allSource.srcDirs)
    classDirectories.from(sourceSets.main.output)

    reports {
        html.required = true
        xml.required = true
    }
}
```

Task names and source sets must match the project's actual configuration. Merging execution data reveals coverage across both test types, provided the report is generated from the same version of classes and sources. If tests ran against different binaries or stale execution data leaked in, results may not accurately reflect the current revision.

For multi-project builds, Gradle provides the `jacoco-report-aggregation` plugin to aggregate coverage across declared projects and test suites. Prefer proper aggregation mechanisms over merging `.exec` files manually with ad-hoc scripts.

## 11. Coverage in CI and XML Reports

HTML reports are convenient for developers inspecting details. XML reports are commonly ingested by CI systems, code quality platforms, or pull request analysis tools.

In a pipeline, a typical workflow is:

1. Check out the right commit.
2. Run the test suites to be measured.
3. Generate the JaCoCo report.
4. Run coverage verification against thresholds.
5. Save the HTML report as an artifact for investigation.
6. Publish the XML report to CI/quality tools if applicable.

If CI saves only logs and drops reports, developers struggle to find uncovered classes or branches. If the pipeline uploads XML without verifying it matches the commit, dashboards may display stale data or the wrong revision.

Keep report names and paths stable so pipelines collect them easily. When running multiple test tasks, establish conventions for aggregated and per-suite reports so readers understand whether coverage came from unit tests or integration tests.

## 12. Key Limitations of Coverage

Coverage is an execution measurement with finite scope. It does not replace other testing practices.

**Does not measure assertion correctness.** Executed lines without outcome verification still raise coverage.

**Does not measure test data quality.** A branch can be executed with overly simplistic data that misses boundaries or error states.

**Does not prove all paths were tested.** Branch coverage only checks branches per the tool's model; complex condition combinations and paths can still have untested cases.

**Does not measure concurrency adequately.** Single-threaded tests can achieve high coverage without catching race conditions, deadlocks, or thread-ordering bugs.

**Does not prove integration with external systems.** Mocks can exercise adapter code without verifying real protocols, configurations, or behavior of databases, brokers, or network services.

**Does not measure test stability.** Flaky tests can produce varying reports across runs; an average percentage reveals nothing about reproducibility.

**Does not measure security coverage.** Running authentication code does not prove every attack vector, access permission, or malicious input has been tested.

**Does not evaluate out-of-scope code.** Excluded classes, unreported source sets, or unaggregated modules do not appear in the denominator.

**Cannot be directly compared across different tools or configurations.** Different counters, filters, compilers, test suites, and source mappings produce percentages that do not share the same meaning.

## 13. Combining Coverage with Other Testing Techniques

To evaluate quality better, combine coverage with:

- **Assertion reviews:** confirm each test verifies critical results, state, or side effects.
- **Boundary testing:** test boundary values, empty/null inputs, extremes, and invalid data.
- **Mutation testing:** intentionally introduce small logic mutations to see whether tests catch the defect. Mutation scores complement coverage with fault-detection insight.
- **Property-based testing:** generate diverse inputs against invariants rather than relying solely on a few fixed examples.
- **Integration/contract testing:** verify communication between modules and external systems against contracts.
- **Static analysis:** catch certain bugs and risky patterns that runtime tests may not hit yet.
- **Risk-based code review:** focus on high-impact logic, new changes, and error-handling paths.

Coverage helps locate unexecuted regions; other techniques evaluate whether tests detect faulty behavior. A strong test suite combines multiple approaches instead of chasing a single percentage.

## 14. Investigating Missing Reports or Unusual Percentages

| Symptom | Possible Cause | What to Check |
|---|---|---|
| No HTML report | Report task did not run, tests failed before generating data, or HTML report is disabled. | Run `jacocoTestReport`, check `reports.html.required`, and inspect task outcomes. |
| Report exists, yet contains no classes | Wrong `classDirectories`/source set or missing matching execution data. | Check class outputs, source sets, and `.exec` files. |
| Coverage is 0% | Agent not attached to the test process, no tests hit that code, or report read wrong execution data. | Inspect the `Test` task, JaCoCo agent, execution data, and `classDirectories`. |
| Sudden jump in percentage | Classes were excluded, a new test suite ran, or stale data was merged. | Compare report config, execution data, and commits. |
| CI differs from local | Differences in JDK, test filters, test suites, task graph, or environment. | Compare commands, JDKs, configurations, and report artifacts. |
| Verification did not run on `check` | Task was not wired into the lifecycle task. | Check `check.dependsOn jacocoTestCoverageVerification`. |
| Verification failed, yet report still exists | Report and verification are separate tasks; the report may generate before threshold failure. | Inspect task outcomes and violated counters. |
| Branch coverage much lower than line coverage | Tests hit conditional lines without traversing enough decision paths. | Inspect missed branches in source view and add tests for critical logic. |

Useful commands:

```bash
./gradlew test jacocoTestReport --info
./gradlew jacocoTestCoverageVerification --info
./gradlew check --stacktrace
```

After changing tests or coverage settings, confirm the report reads fresh execution data. When you need to clear old build data to reproduce an issue, run `clean` and then rerun the appropriate test/report tasks; do so only after saving old reports if you need to compare them.

## 15. Example Workflow from Test to Decision

Suppose a JaCoCo report for a business package displays:

| Counter | Covered | Missed | Coverage |
|---|---:|---:|---:|
| Instructions | 820 | 180 | 82% |
| Lines | 164 | 36 | 82% |
| Branches | 24 | 16 | 60% |
| Methods | 18 | 2 | 90% |

These numbers are illustrative only. A reasonable interpretation:

1. 90% method coverage shows most methods were called at least once.
2. 82% line coverage shows unexecuted lines remain.
3. 60% branch coverage—notably lower than line coverage—suggests some conditionals only ran along one path.
4. The team opens the source report to see which logic holds missed branches.
5. They prioritize branches around authorization or monetary calculations due to high business risk.
6. New tests must assert results and error cases rather than merely calling methods.
7. After rerunning, the team inspects both the report and test outcomes to confirm the change was meaningful.

If coverage rises from 82% to 88%, that is a positive execution signal within the measured scope. Still, merge decisions must depend on passing tests, assertions, logic review, and other quality requirements.

## 16. Principles for Sustainable Coverage Usage

- Clearly pick the counter matching the question you want to answer; line and branch counters complement each other.
- State the measured code scope, executed test suites, and commit behind each report.
- Keep JaCoCo configuration stable and pin tool versions.
- Use HTML reports for detailed investigation and XML for CI/quality tooling.
- Set risk-based thresholds, raise them gradually, and maintain a clear exception process.
- Wire `jacocoTestCoverageVerification` into `check` when coverage is a mandatory build condition.
- Keep exclusions synchronized between reporting and verification; never exclude code merely to inflate percentages.
- Separate unit test and integration test data; merge only when execution data, classes, and sources belong to the same revision.
- Treat coverage as a signal to locate gaps in testing, not proof that tests are good or the application is bug-free.
- Combine assertion reviews, boundary testing, mutation testing, integration testing, and risk-based code reviews.

Coverage reports are valuable when readers understand the counters, denominators, class scope, and test sets behind the numbers. JaCoCo helps Gradle collect execution data, visualize exercised code, and enforce thresholds in CI. Yet a percentage only reflects execution under one specific measurement. Test quality also depends on assertions, boundary data, independence, defect detection capability, and coverage of business risks. Using coverage as a guide for investigation and test improvement is far more useful than treating a high percentage as an end in itself.
