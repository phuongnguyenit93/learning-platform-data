# Gradle `Test` Task and Wiring with `check` and `build`

Gradle organizes the build process as a graph of tasks with dependency relationships. For Java projects, the **test** task compiles and executes tests in the default test source set. The **check** task represents the group of quality verification steps, into which the Java plugin wires the `test` task. The **build** task combines artifact creation with verification checks by depending on `check` and `assemble`.

Understanding these relationships helps teams choose the right command during development and CI/CD operations. Run `test` when you need feedback on the test suite; run `check` when you need to execute all registered verification steps; run `build` when you need to complete both verification and artifact creation. If you add custom test tasks such as `integrationTest` or `acceptanceTest`, the team must explicitly decide whether those tasks belong in `check`. A custom task will not run automatically simply because its type is `Test`.

## Learning Outcomes

After this lesson, learners can:

- Explain the roles of the `Test` task and the `check` and `build` lifecycle tasks in Gradle.
- Read the task graph to understand why a task is executed.
- Distinguish `dependsOn` from ordering-only rules such as `shouldRunAfter` and `mustRunAfter`.
- Configure JUnit Platform for a `Test` task.
- Create custom test tasks and wire them into `check` when needed.
- Choose the appropriate Gradle command for local development and CI/CD.
- Monitor test reports, handle skipped tasks, and avoid configurations that produce false green builds.

## 1. What Is a Task in Gradle?

A task is a unit of work in a build. For example, Gradle can compile source code, process resources, package a JAR, run tests, or perform quality checks through different tasks. Each task can declare inputs, outputs, actions, and relationships with other tasks.

Gradle does not simply run every task in the order written in the build file. When a user requests a task, Gradle resolves the required task graph based on declared relationships, then executes tasks in dependency order.

For instance, requesting `build` does not just run a single function named `build`. The `build` task is a lifecycle task that primarily aggregates other work under a single entry point. Tasks such as `assemble` and `check` perform concrete work through their dependent tasks.

### 1.1. Actionable Tasks and Lifecycle Tasks

Tasks can be grouped into two conceptual categories:

- **Actionable task:** performs concrete work such as compiling, running tests, or creating a JAR.
- **Lifecycle task:** groups a set of tasks so users can invoke them by goal, such as `check` or `build`.

`test` is an actionable task of type `Test`. `check` and `build` are lifecycle tasks. Lifecycle tasks usually contain no business logic themselves; their value lies in the dependency relationships registered by plugins or the project.

### 1.2. Which Tasks Does the Java Plugin Provide?

When applying the `java` or `java-library` plugin, Gradle creates standard source sets and tasks for a Java project. Key tasks include:

| Task | Role |
|---|---|
| compileJava | Compile main source code |
| processResources | Copy and process main resources |
| classes | Aggregate steps producing main source set outputs |
| compileTestJava | Compile test source code |
| processTestResources | Process test resources |
| testClasses | Aggregate steps producing test source set outputs |
| test | Execute tests of the `test` source set |
| jar | Package the JAR artifact |
| assemble | Aggregate tasks that produce artifacts |
| check | Aggregate verification steps |
| build | Aggregate `assemble` and `check` |

Exact task names and detailed relationships can vary when projects use additional plugins, source sets, or configurations. The table above describes the common structure of a standard Java project.

## 2. Role of the `Test` Task

The `test` task is created by the Java plugin to execute tests belonging to the `test` source set. Under standard layout, test code resides in `src/test/java` and test resources reside in `src/test/resources`.

When running `./gradlew test`, Gradle executes the prerequisite steps to produce test classes and then runs the tests. With JUnit Jupiter, the `Test` task must be configured to use JUnit Platform:

~~~kotlin
tasks.test {
    useJUnitPlatform()
}
~~~

In Groovy DSL:

~~~groovy
tasks.named('test', Test) {
    useJUnitPlatform()
}
~~~

If the project has not configured the appropriate test engine or JUnit Jupiter dependencies, the `Test` task may fail to discover tests as expected. Calling `useJUnitPlatform()` selects the execution platform; JUnit Jupiter API and engine dependencies still must be declared separately in project dependencies.

### 2.1. The `Test` Task Depends on Test Classes

A `Test` task requires:

- Directories containing compiled classes.
- A runtime classpath containing test classes, main code outputs, and required dependencies.
- The corresponding test framework and engine.

The Java plugin automatically wires standard relationships among `test`, `testClasses`, `compileTestJava`, and related tasks. For a custom `Test` task, the author must configure class directories and classpath matching the source set under test.

### 2.2. Filtering Tests to Run

JUnit Platform tags can be used to select scope:

~~~kotlin
tasks.test {
    useJUnitPlatform {
        includeTags("smoke")
        excludeTags("quarantine")
    }
}
~~~

Or run a specific class or method using the `--tests` option:

~~~bash
./gradlew test --tests "com.example.checkout.CheckoutTest"
./gradlew test --tests "com.example.checkout.CheckoutTest.customerCanPay"
~~~

Tag filters and `--tests` serve different needs. Tags suit defining stable groups for pipelines; `--tests` is useful when investigating or re-running a specific class/method. When combining multiple filters, verify the actual set of tests selected.

### 2.3. Configuring `Test` Task Behavior

Commonly configured properties:

~~~kotlin
tasks.test {
    useJUnitPlatform()

    maxParallelForks = 2
    forkEvery = 0

    testLogging {
        events("failed", "skipped")
        exceptionFormat = org.gradle.api.tasks.testing.logging.TestExceptionFormat.FULL
    }

    reports {
        junitXml.required = true
        html.required = true
    }
}
~~~

Meaning:

- `maxParallelForks` limits the number of test worker processes running in parallel for the task.
- `forkEvery` specifies the maximum number of test classes to run in one fork before Gradle starts a new fork; `0` means no limit by class count.
- `testLogging` controls what test information is printed to the console.
- `reports.junitXml` and `reports.html` control XML and HTML report generation.

Do not increase parallelism indiscriminately. Tests sharing a database, network port, or account can collide when run concurrently. Measure runner resources and design per-worker data isolation before increasing `maxParallelForks`.

## 3. Task Graph: How Are `test`, `check`, and `build` Connected?

With the standard Java plugin, the primary relationships can be visualized as follows:

~~~mermaid
flowchart TD
    A["build"] --> B["assemble"]
    A --> C["check"]
    B --> D["jar"]
    D --> E["classes"]
    E --> F["compileJava / processResources"]
    C --> G["test"]
    G --> H["testClasses"]
    H --> I["compileTestJava / processTestResources"]
    I --> E
~~~

This is a high-level diagram. Additional plugins can attach tasks to `check`, `assemble`, or other branches.

### 3.1. `test`

When running:

~~~bash
./gradlew test
~~~

Gradle runs the `test` task and the dependent tasks required to compile tests. This command does not equate to running every verification check registered under `check`, such as static analysis or additional check tasks provided by other plugins.

### 3.2. `check`

`check` is the lifecycle task dedicated to verification steps. With the Java plugin, the `test` task is wired into `check`. Other plugins or the project can add steps such as style checks, static analysis, API verification, or integration tests.

When running:

~~~bash
./gradlew check
~~~

Gradle executes the tasks registered as dependencies of `check`. If a required task fails, `check` typically fails and the failure propagates up to the caller.

### 3.3. `build`

`build` is a higher-level lifecycle task that combines artifact creation and verification. In standard Java configuration, `build` depends on `assemble` and `check`.

~~~bash
./gradlew build
~~~

Therefore, `build` is a common choice for CI jobs that must both verify code and produce artifacts. If you only want to run tests, invoke `test`. If you want to run registered verification checks without producing all artifacts, invoke `check`.

### 3.4. Commands Differ in Scope

| Command | Goal | Typically Includes |
|---|---|---|
| ./gradlew test | Run default test task | Compile tests and execute configured tests |
| ./gradlew check | Run verification group | `test` and verification tasks wired into `check` |
| ./gradlew assemble | Produce artifacts | Packaging and output-producing tasks |
| ./gradlew build | Complete build and checks | `assemble` together with `check` |

Do not infer that `test` passing means `check` or `build` will also pass. Other tasks in the lifecycle may detect their own failures.

## 4. Dependency Relationships and Ordering Relationships

An important part of extending a build is distinguishing task dependencies from tasks that merely need to run before another task.

### 4.1. `dependsOn`: Declaring a Real Dependency

`dependsOn` makes the declared task part of the task graph whenever the calling task is requested.

Example:

~~~kotlin
tasks.named("check") {
    dependsOn("integrationTest")
}
~~~

When running `check`, Gradle also pulls `integrationTest` into the graph and executes it if needed. This is the right approach when integration tests are a mandatory part of the project's verification gate.

### 4.2. `shouldRunAfter`: Ordering Hint

`shouldRunAfter` only hints that one task should run after another if both are already in the task graph. It does not add the other task to the graph.

~~~kotlin
tasks.named("integrationTest") {
    shouldRunAfter(tasks.named("test"))
}
~~~

If a user runs only `integrationTest`, the `test` task will not run automatically just because of `shouldRunAfter`.

### 4.3. `mustRunAfter`: Enforced Ordering When Both Are Selected

`mustRunAfter` enforces execution order between two tasks if both are already in the graph. It likewise does not pull the other task in.

~~~kotlin
tasks.named("integrationTest") {
    mustRunAfter(tasks.named("test"))
}
~~~

This rule is useful when execution order is mandatory without making one task depend on the other. Be cautious with complex ordering rules, as they can limit build parallelism or conflict with other relationships.

### 4.4. `finalizedBy`: Cleanup or Post-Processing Task

`finalizedBy` registers a finalizer task to run after the finalized task. Example:

~~~kotlin
tasks.test {
    finalizedBy("collectTestArtifacts")
}
~~~

This can be used to structure artifact collection after tests. However, the finalizer must be safe if tests fail or are aborted; it should never be used to mask the failure status of the original task.

### 4.5. Comparison

| Mechanism | Adds Task to Graph? | Purpose |
|---|---|---|
| dependsOn | Yes | Task A requires Task B to complete |
| shouldRunAfter | No | Ordering hint if both are selected |
| mustRunAfter | No | Mandatory ordering if both are selected |
| finalizedBy | Yes, as finalizer | Run post-processing work after the finalized task |

Choosing the wrong mechanism is a frequent reason a test task does not run in CI despite being declared in the build file.

## 5. Creating Custom `Test` Tasks

A project may need separate tasks for integration tests, contract tests, or acceptance tests. Two common approaches exist:

1. Reuse the existing `test` source set while filtering by tags or other criteria.
2. Create a dedicated source set with independent source directories, dependencies, and runtime classpath.

The first approach is simpler, but you must avoid running the same tests in both the default `test` task and the custom task. The second provides cleaner boundaries, at the cost of extra source set and dependency configuration.

### 5.1. Custom Task Reusing the `test` Source Set

Kotlin DSL example:

~~~kotlin
import org.gradle.api.tasks.testing.Test

tasks.named<Test>("test") {
    useJUnitPlatform {
        excludeTags("integration")
    }
}

tasks.register<Test>("integrationTest") {
    description = "Runs integration tests."
    group = "verification"

    testClassesDirs = sourceSets["test"].output.classesDirs
    classpath = sourceSets["test"].runtimeClasspath

    useJUnitPlatform {
        includeTags("integration")
    }
}

tasks.named("check") {
    dependsOn("integrationTest")
}
~~~

In this example, default `test` excludes the `integration` tag, while `integrationTest` includes only the `integration` tag. `integrationTest` is wired into `check`, so both `check` and `build` will include it.

Groovy DSL example:

~~~groovy
tasks.named('test', Test) {
    useJUnitPlatform {
        excludeTags 'integration'
    }
}

tasks.register('integrationTest', Test) {
    description = 'Runs integration tests.'
    group = 'verification'

    testClassesDirs = sourceSets.test.output.classesDirs
    classpath = sourceSets.test.runtimeClasspath

    useJUnitPlatform {
        includeTags 'integration'
    }
}

tasks.named('check') {
    dependsOn tasks.named('integrationTest')
}
~~~

These examples assume tags are applied accurately and JUnit Platform is configured. If the exclusion filter is omitted from default `test`, the same integration tests can run in both `test` and `integrationTest`, increasing duration and potentially causing duplicate side effects.

### 5.2. Dedicated Source Set for Integration Tests

When integration tests have distinct dependencies, resources, or lifecycles, consider an `integrationTest` source set. This separates integration test code from unit tests and keeps classpaths explicit.

With a dedicated source set, configure the following parts:

- Source and resource directories for integration tests.
- Dependency configurations for compile and runtime.
- Dependency on the main source set output.
- Compilation and resource-processing tasks for the new source set.
- A `Test` task pointing to that source set's output classes and runtime classpath.
- Task dependencies so the `Test` task waits for integration test class compilation.
- Wiring to `check` if integration tests are a mandatory verification gate.

Do not simply point `testClassesDirs` at a new folder while skipping compile tasks, runtime dependencies, or the `classes` task. Gradle may then run the task without compiled classes or missing dependencies. Inspect the actual task graph and classpath after creating the source set.

## 6. Wiring a Custom `Test` Task into `check`

A custom `Test` task runs only when:

- A user invokes that task directly; or
- Another task pulls it into the graph via `dependsOn` or an appropriate dependency relationship.

To treat integration tests as a mandatory verification gate, wire the task into `check`:

~~~kotlin
tasks.named("check") {
    dependsOn("integrationTest")
}
~~~

Then:

- `./gradlew integrationTest` runs only `integrationTest` and its dependencies.
- `./gradlew check` runs verification steps, including `test` and `integrationTest`.
- `./gradlew build` runs `assemble` and `check`, so it also includes `integrationTest`.

If integration tests only run on a schedule or before release, they do not necessarily belong in `check` for every pull request. The task can stay standalone and be invoked explicitly from the appropriate job. That decision should reflect the project's quality policy.

### 6.1. When Should a Task Be Added to `check`?

Add it when the tests:

- Are a mandatory verification gate before merge or release.
- Have sufficiently stable environments and data to run in jobs that invoke `check`.
- Have an execution time aligned with pipeline feedback goals.
- Produce clear results preserved in reports.

Do not wire a task that depends on an unstable partner service into `check` on every pull request if the team lacks a reliable sandbox. Keep it as a separate task and attach it to a dedicated job. Either way, reports must clearly indicate which tasks ran and which were out of scope.

### 6.2. Avoiding Dependency Cycles

Do not create a relationship where `check` depends on `integrationTest` while `integrationTest` depends on `check`. Circular dependencies prevent Gradle from determining a valid execution order.

Example to avoid:

~~~kotlin
tasks.named("check") {
    dependsOn("integrationTest")
}

tasks.named("integrationTest") {
    dependsOn("check")
}
~~~

Only one side should act as the aggregator task; a concrete test task must not depend back on the lifecycle task that aggregates it.

## 7. Choosing Gradle Commands by Goal

Developers and pipelines must pick the task that matches the question being asked.

| Goal | Reference Command | When to Use |
|---|---|---|
| Run default tests | ./gradlew test | Feedback on the primary test suite |
| Run a single class | ./gradlew test --tests "com.example.MyTest" | Investigate a test group |
| Run a single method | ./gradlew test --tests "com.example.MyTest.myMethod" | Reproduce a specific scenario |
| Run checks | ./gradlew check | Execute registered verification steps |
| Build artifacts and verify | ./gradlew build | Full build in CI or before release |
| Build artifacts only | ./gradlew assemble | Only build outputs needed |
| Run custom integration task | ./gradlew integrationTest | Scheduled or dedicated-job integration verification |
| Preview expected task graph | ./gradlew build --dry-run | Verify which tasks will be invoked |

On Windows, use `gradlew.bat`; on Linux/macOS, typically `./gradlew`. Prefer the repository's Gradle Wrapper so all machines and CI use the project-selected Gradle version.

### 7.1. Checking Whether a Task Exists

Use:

~~~bash
./gradlew tasks --all
~~~

This lists registered tasks, which is useful when a custom task is missing or named differently than expected.

### 7.2. Inspecting the Task Graph Before Running

~~~bash
./gradlew check --dry-run
./gradlew build --dry-run
~~~

`--dry-run` shows which tasks are in the graph without executing their actions. It is useful for confirming `integrationTest` is wired into `check` or `build`. It does not prove tests will pass when executed.

### 7.3. Investigating Skipped Tasks or Zero Tests

A task may not execute because it is up-to-date, restored from the build cache, has no sources, is conditionally skipped, or has everything excluded by test filters. Inspect the output and reports to distinguish these cases.

Helpful commands:

~~~bash
./gradlew test --info
./gradlew test --tests "com.example.checkout.CheckoutTest" --info
~~~

Do not conclude a task ran tests just because the command exited with code `0`. If a task has no test sources, filters everything out, or is marked `SKIPPED`, inspect the reports and task outcome.

## 8. Reports and Outcomes of the `Test` Task

Gradle typically generates HTML and XML test reports in the module's build directory, for example:

~~~text
build/reports/tests/test/index.html
build/test-results/test/
~~~

Exact paths may vary by project, task name, or `reports` configuration. For a custom task named `integrationTest`, reports are usually placed under directories matching that task name.

JUnit XML is suited for CI ingestion and displaying test results. HTML is useful when engineers need to examine test details, exceptions, and durations.

### 8.1. Test Failures and Build Failures

By default, test failures cause the `Test` task to fail, and the failure propagates to `check` and `build`. This stops the pipeline when a mandatory test gate fails.

Do not set `ignoreFailures = true` just to keep the build moving and turning green. If independent tasks need to run afterward to gather extra evidence when tests fail, design the pipeline so the final failure status is preserved and full reports are archived.

### 8.2. Archiving Reports in CI

Pipelines should:

- Archive JUnit XML and HTML reports after every run.
- Collect reports even when tests fail.
- Link reports to commit, build, task, and environment.
- Archive additional logs and artifacts when diagnostics are needed.
- Distinguish failed, skipped, aborted tests, and tasks with zero tests.

If reports are archived only on build success, the team loses the most important evidence: the report from the failing run.

## 9. Controlled Optimization of `Test` Tasks

Several settings can reduce execution time, though test independence must be considered.

### 9.1. Parallel Execution

`maxParallelForks` controls the number of test worker processes for a `Test` task. Increasing it can cut duration, but also raises CPU, memory, and resource contention.

Before increasing it, check:

- Do tests use per-worker isolated data?
- Are there fixed ports, files, or queues that will collide?
- Does the database have sufficient connections and capacity?
- Do mock services support concurrent requests?
- Do reports preserve the link between tests and workers?

### 9.2. Fork Recycling

`forkEvery` lets Gradle launch a new process after a given number of tests. This can limit the impact of state leaks inside a JVM, at the cost of extra startup overhead. A value of `0` places no limit on tests per fork.

Do not use `forkEvery` to hide tests that depend on global state. Fix shared state first; only tune forking for operational reasons after measuring the impact.

### 9.3. Fail Fast

Some configurations stop early on the first test failure. This speeds up feedback in certain jobs, but reduces the number of failures collected in a single run. Choose based on the goal: pull requests may favor fast feedback, while full regression jobs may need to collect more failures.

### 9.4. Build Cache and Up-to-Date Checks

Gradle can skip a task when inputs have not changed or reuse outputs stored in the cache. This is a valid optimization. However, if tests depend on state outside Gradle without declaring it as an input, results can be reused inappropriately.

Declare custom task inputs/outputs accurately and avoid feeding mutable environment data into tests without reflecting it in task configuration. When investigating, inspect task outcomes and consider `--rerun-tasks` when intentional re-execution is required.

## 10. Integrating `test`, `check`, and `build` in CI/CD

Pipelines should select tasks by stage:

1. Pull requests can run fast `test` or `check` if full verification is fast and stable enough.
2. Integration builds can run `check` along with custom `integrationTest`.
3. Pre-release jobs run full `build` and specialized tasks per policy.
4. The pipeline archives artifacts, test reports, and build metadata for traceability.

Example:

~~~yaml
stages:
  - verify
  - package

verify:
  stage: verify
  script:
    - ./gradlew check
  artifacts:
    when: always
    paths:
      - "**/build/reports/tests/"
      - "**/build/test-results/"

package:
  stage: package
  script:
    - ./gradlew build
  artifacts:
    when: always
    paths:
      - "**/build/libs/"
      - "**/build/reports/tests/"
      - "**/build/test-results/"
~~~

This is an illustrative pipeline example not tied to a specific CI vendor. If the `package` job runs `build` after `verify`, some tasks may re-run or be satisfied via up-to-date/cache depending on workspace sharing and configuration. In practice, jobs can be combined or split based on artifact retention and workspace requirements.

If `integrationTest` only runs in a dedicated job, invoke that task explicitly or wire it into `check` for that job. Avoid leaving tasks declared in build files that no job ever invokes.

## 11. Sample Project Task Graph

Suppose a project has:

- Default `test` task for unit tests.
- `integrationTest` for tests requiring a database and internal services.
- Checkstyle for source code rules.
- `jar` to produce the artifact.

When configured:

~~~kotlin
tasks.named("check") {
    dependsOn("integrationTest")
    dependsOn("checkstyleMain")
}
~~~

High-level task graph:

~~~mermaid
flowchart TD
    A["build"] --> B["assemble"]
    A --> C["check"]
    B --> D["jar"]
    C --> E["test"]
    C --> F["integrationTest"]
    C --> G["checkstyleMain"]
    E --> H["testClasses"]
    F --> I["integration test classes"]
~~~

When an operator runs `./gradlew build`, both artifact creation and verification branches enter the graph. If `integrationTest` fails, `check` and `build` fail under default dependency rules. If the team only runs `./gradlew test`, `integrationTest` and `checkstyleMain` do not run automatically because they are not dependencies of `test`.

This is a key point when designing pipelines: a task's name and its definition do not guarantee execution. Determine the actual entry point and dependency relationships.

## 12. Common Configuration Pitfalls

- **Assuming `test` automatically includes all custom `Test` tasks:** custom tasks do not belong to `check` automatically.
- **Using `shouldRunAfter` instead of `dependsOn`:** the other task is not added to the graph.
- **Creating circular dependencies:** Gradle cannot schedule a valid task graph.
- **Running duplicate tests:** `test` and `integrationTest` scan the same source set without filters.
- **Forgetting classpath on custom `Test` tasks:** tests cannot find classes or dependencies.
- **Forgetting `useJUnitPlatform`:** JUnit Jupiter tests are not discovered as expected.
- **Wiring all specialized tests into default `check`:** pull requests wait on slow or unstable environments.
- **Failing to wire mandatory tests into `check`:** pipeline turns green even though key test suites did not run.
- **Enabling `ignoreFailures` uncontrollably:** test failures no longer block the lifecycle as intended.
- **Not saving reports on failure:** investigation evidence is lost.
- **Increasing parallel forks when data is not isolated:** flaky tests or state overwrites.
- **Not inspecting the task graph:** operators do not know which tasks actually run.

When a task does not run as expected, inspect task names, applied plugins, the dependency graph, filters, source sets, and task outcomes before changing configuration.

## Gradle `Test` Task Design and Operations Checklist

- [ ] The Java plugin or appropriate plugin is applied.
- [ ] Test source sets and JUnit dependencies are properly declared.
- [ ] `Test` tasks use the right test framework, such as JUnit Platform.
- [ ] The default `test` task has documented scope and filters.
- [ ] Custom `Test` tasks have appropriate `testClassesDirs` and `classpath`.
- [ ] Custom tasks do not inadvertently duplicate tests run by the default task.
- [ ] Mandatory test tasks are wired into `check` using `dependsOn`.
- [ ] `shouldRunAfter` and `mustRunAfter` are used strictly for ordering control.
- [ ] No dependency cycles exist between `check` and custom test tasks.
- [ ] `build` includes the necessary `assemble` and `check` steps.
- [ ] `test`, `check`, and `build` commands are used for their intended purposes.
- [ ] The task graph is verified whenever wiring changes.
- [ ] XML/HTML reports are archived even when tests fail.
- [ ] `ignoreFailures` does not mask pipeline failure states.
- [ ] Parallelism and forking match available resources and isolation levels.
- [ ] CI invokes the right tasks and archives reports/artifacts for traceability.

## Conclusion

The Gradle `Test` task executes tests for a test source set; `check` aggregates verification steps and depends on `test` by default with the Java plugin; `build` combines `check` with `assemble` to complete verification and artifact production. Custom `Test` tasks must be wired into the lifecycle via `dependsOn` if they are a mandatory part of the verification gate. Separating dependencies from ordering rules, verifying the task graph, archiving reports, and managing parallelism properly ensure pipelines run the intended scope and yield traceable results.
