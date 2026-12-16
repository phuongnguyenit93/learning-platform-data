# Test Discovery and Handling Zero Tests Found

A test run can finish without executing any tests. The build may still pass while developers assume the test suite ran and protected the change. This situation usually happens because the build tool did not find the test classes, filters excluded all tests, the JUnit engine was not loaded, or the tests did not meet discovery rules.

In JUnit, **test discovery** is the process of finding and identifying executable tests. You must distinguish between the build tool finding test files/classes and the JUnit Platform finding test descriptors inside those classes. To handle "no tests found" cases accurately, teams need to understand the discovery chain, check build configuration, engines, annotations, naming conventions, and filters; then explicitly define when zero tests is valid and when it must fail the pipeline.

## 1. Discovery Happens Across Multiple Layers

In a Java project using JUnit 5, a test run typically goes through these steps:

1. The build tool identifies the test source set or directory, compiles test sources, and prepares the classpath.
2. The test task or plugin checks classes matching include/exclude patterns.
3. JUnit Platform receives the discovery request from the launcher or test provider.
4. Registered `TestEngine` instances locate tests according to their framework's rules.
5. JUnit Jupiter Engine discovers classes, methods, nested tests, factories, or dynamically generated tests.
6. Selectors, tag filters, conditions, and other settings narrow down the selected test set.
7. Test descriptors are executed; results are aggregated into reports.

```mermaid
flowchart TD
    A[Test source] --> B[Compile test classes]
    B --> C[Build tool scans class files]
    C --> D[JUnit Platform Launcher]
    D --> E[Registered TestEngine]
    E --> F[Discover test descriptors]
    F --> G[Apply selectors and filters]
    G --> H{Any tests selected?}
    H -->|Yes| I[Execute tests]
    H -->|No| J[Report zero tests]
    I --> K[Aggregate result and report]
    J --> K
```

A key point is that the build tool may find the class while JUnit finds no valid methods. Conversely, a class may contain valid tests, but if the build tool does not include that class in its scan set, the JUnit Engine will never receive the class for discovery.

## 2. Distinguishing JUnit Platform, Jupiter Engine, and JUnit 4

JUnit 5 is organized into components with distinct roles:

| Component | Role |
| --- | --- |
| JUnit Platform | Foundation for test discovery and execution; provides launcher, engine API, and integration mechanisms |
| JUnit Jupiter API | Annotations and APIs for writing tests in the JUnit 5 model |
| JUnit Jupiter Engine | Engine that discovers and executes Jupiter tests |
| JUnit Vintage Engine | Engine that allows running JUnit 3/4 tests on the JUnit Platform |
| Build tool / provider | Integrates Gradle or Maven test tasks with the JUnit Platform |

Having the Jupiter API dependency to compile `@Test` is not necessarily enough to run tests. The runtime needs the corresponding engine. If a project is migrating from JUnit 4 to JUnit 5 and wants to run both test styles on the Platform, the appropriate engine must be configured for each framework.

Gradle dependency example using Jupiter:

```kotlin
dependencies {
    testImplementation("org.junit.jupiter:junit-jupiter:5.x")
}

tasks.test {
    useJUnitPlatform()
}
```

Maven example using Jupiter and a Surefire version compatible with JUnit Platform:

```xml
<dependencies>
    <dependency>
        <groupId>org.junit.jupiter</groupId>
        <artifactId>junit-jupiter</artifactId>
        <version>${junit.version}</version>
        <scope>test</scope>
    </dependency>
</dependencies>

<build>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-surefire-plugin</artifactId>
            <version>${surefire.version}</version>
        </plugin>
    </plugins>
</build>
```

The versions in these examples must be replaced with compatible versions managed by the project, ideally via a version catalog or dependency management. Avoid mixing incompatible JUnit Platform/Jupiter versions.

If a project uses JUnit 4, the annotation is `org.junit.Test`, and integration depends on the runner/provider. When migrating to JUnit Platform, JUnit 4 tests require the Vintage Engine if you want to run them via the Platform. Do not confuse `org.junit.Test` with `org.junit.jupiter.api.Test`: they are two annotations belonging to two different models.

## 3. Class and Method Rules for Jupiter Discovery

A class must be included in the build tool's scan scope and then satisfy Jupiter's rules. In JUnit 5, a standard test class can be a top-level class or a static nested class. Classes and test methods can be package-private; they are not required to be `public` as in many legacy JUnit 4 conventions.

Valid example:

```java
package com.example.orders;

import org.junit.jupiter.api.Test;

class OrderServiceTest {

    @Test
    void createsAnOrder() {
        // Arrange, act, assert
    }
}
```

Common mistakes that prevent test discovery:

- Accidentally importing `org.junit.Test` in a class intended to run with Jupiter.
- Missing `@Test`, `@ParameterizedTest`, `@TestFactory`, or the appropriate annotation.
- Placing the class outside the test source set or failing to compile it into a class file.
- Declaring the test method `private`, `static`, `abstract`, or with an invalid signature for the test type.
- Making the class a non-static inner class without declaring it in a valid `@Nested` structure.
- Placing tests in a package or module not scanned by the build tool.
- Excluding the class or method via visibility rules, naming rules, or integration tool filters.

Jupiter generally allows package-private test methods and does not require `public`. However, regular test methods must not be `private` or `static`. Methods with parameters are only valid when the test type or a `ParameterResolver` supplies those parameters, such as parameterized tests or extension injection.

## 4. Naming Conventions and Test Discovery Patterns

Build tools typically apply class-selection rules before the JUnit Engine processes them. If a class name does not match the include pattern, tests may never be passed to JUnit even when annotations are completely valid.

Common conventions:

| Tool / configuration | Typical included name patterns |
| --- | --- |
| Gradle `Test` task default | Patterns such as `*Test`, `*Tests`, `*TestCase` depending on configuration |
| Maven Surefire default | Patterns such as `Test*`, `*Test`, `*Tests`, `*TestCase` |
| Project-specific configuration | Patterns declared by `include`, `exclude`, plugins, or suites |

Do not rely on defaults without checking the actual configuration. A project may override patterns in the root build, submodules, or convention plugins. For example, a class named `OrderServiceSpec` may not be picked up if the project only scans classes ending in `Test`.

Adopt a consistent convention, such as `OrderServiceTest`, and use it across all modules. If the project intentionally uses `Spec`, `IT`, or another suffix, configure the corresponding include pattern in the right test task/provider.

Also distinguish unit tests and integration tests if they use separate tasks. For example, `*IT` may only be executed by an integration-test task; running the unit test task will normally not find that group. Pipeline reports should state clearly which task is responsible for each suite.

## 5. Source Sets, Modules, and Classpath

Before checking annotations, verify that test sources actually compile and appear in the output directory. In a standard Java layout, test sources reside in `src/test/java`, test resources in `src/test/resources`, and compiled classes in the build output directory managed by the tool.

Common causes:

- Test files mistakenly placed in `src/main/java` or a directory outside the test source set.
- The module containing the tests is not included in the build command.
- The test source set or source directory was misconfigured.
- Test compilation was skipped or the test task has an incorrect dependency on the compile task.
- Runtime classpath is missing the Jupiter Engine or required engine.
- Module path, package/module access, or classloader prevents the engine from loading the class.
- The test class is excluded from the task or targeted by the wrong task.

Checking compilation output splits the problem in two: if class files were not generated, inspect source sets and compilation; if class files exist but are not discovered, inspect patterns, engines, annotations, and filters.

## 6. Selector, Tag, and Execution Condition Filters

Even after tests are discovered, filters can reduce the selected count to zero. Common filters include:

- Running only a specific class, package, or method.
- Including/excluding by tag or category.
- Selecting tests by engine.
- Including/excluding class patterns.
- Running only a specific suite or source set.
- Environment conditions or extensions disabling/skipping tests.

Jupiter tag example:

```java
@Tag("smoke")
class CheckoutSmokeTest {

    @Test
    void completesCheckout() {
        // Test critical content
    }
}
```

If the pipeline only includes the `regression` tag, the class above will not be in the selected test set. That does not mean JUnit failed to understand the annotation; it is the result of filtering.

Distinguish the cases:

| Situation | Meaning |
| --- | --- |
| Not discovered | The engine did not create a descriptor for the test; the test was not recognized |
| Filtered out | The test may satisfy discovery but was excluded from the run by a selector/filter |
| Disabled/aborted by condition | The test was recognized but did not execute due to an annotation or condition |
| Skipped by assumption | The test started but an unmet assumption stopped it via the skip mechanism |
| Failed | The test executed and encountered an error or failed assertion |

Do not lump every non-`PASS` outcome into "no tests found". Reports should distinguish discovered, selected, started, skipped, aborted, and failed counts where the tool provides them.

## 7. Special Test Types: Nested, Parameterized, and Dynamic

Jupiter has multiple ways to create tests beyond a simple `@Test` method. When investigating test counts, understand how each appears in discovery and reports.

### Nested Tests

`@Nested` allows organizing tests by context or state. Inner classes must follow Jupiter's nested test rules; a regular non-static inner class can be used as a nested test when annotated with `@Nested`.

```java
class OrderServiceTest {

    @Nested
    class WhenOrderIsPending {
        @Test
        void allowsCancellation() {
        }
    }
}
```

If `@Nested` is omitted or the class structure is invalid, inner tests may not be recognized as expected.

### Parameterized Tests

`@ParameterizedTest` creates multiple invocations from a data source. It requires the parameterized test API and a valid argument source such as `@ValueSource`, `@CsvSource`, `@MethodSource`, or a custom provider.

```java
@ParameterizedTest
@ValueSource(strings = {"alice", "bob"})
void acceptsKnownUsernames(String username) {
    assertTrue(username.length() >= 4);
}
```

If a provider is missing or fails to supply data as configured, discovery or execution may report an error depending on the situation. Check reports to distinguish a recognized method that failed to produce invocations from a test class not being found.

### Dynamic Tests

`@TestFactory` generates dynamic tests while executing the factory. The factory method can be discovered, but dynamic nodes are only created when the factory runs. Thus, the final test count can differ from the number of static test methods initially found.

```java
@TestFactory
Stream<DynamicTest> validatesOrderStates() {
    return Stream.of("PENDING", "PAID", "CANCELLED")
        .map(state -> DynamicTest.dynamicTest(
            "accepts state " + state,
            () -> assertTrue(isKnownOrderState(state))
        ));
}
```

If the factory returns an empty stream, the factory itself may be recognized without generating any child dynamic tests. When a pipeline needs to guarantee a minimum test count, examine invocation/dynamic node counts in the report rather than only method counts.

## 8. Diagnosing "No Tests Found" in Order

When the build tool reports no tests, investigate from the outside in. This avoids editing annotations when the real issue is an unselected module or task.

### Step 1: Confirm the Right Module and Task

Check that the run command targets the module containing tests, uses the right unit or integration task, and that no profile or build variant excludes the test source set. In multi-module projects, running a root task may omit a desired test module if task configuration or project selection restricts the scope.

### Step 2: Confirm Test Classes Compiled

Verify test compilation succeeded and class files exist in the output directory. If no class files exist, fix source sets, compilation errors, or task dependencies first.

### Step 3: Check Naming and Include/Exclude Patterns

Compare class names against Gradle/Surefire patterns and module-specific settings. Inspect root configuration, convention plugins, and submodules. Temporarily run a single specific class to determine whether the issue is a pattern filter or discovery inside the class.

### Step 4: Check Engine and Runtime Classpath

Verify `junit-jupiter-engine` is on the runtime classpath when running Jupiter. If running JUnit 4 via the Platform, confirm Vintage Engine is configured. Inspect the dependency tree and check that Platform/Engine versions are compatible.

### Step 5: Check Annotations and Method Signatures

Confirm packages are imported properly, methods carry the right annotation, and classes/methods satisfy engine rules. Check nested classes, parameterized providers, factory methods, and extensions if present.

### Step 6: Temporarily Remove Filters to Compare

Run a specific class or package without tag filters, method selectors, or exclude patterns. If tests appear, re-apply filters one by one to find which filter excluded all tests.

### Step 7: Read Discovery Reports and Logs

Inspect verbose logs, scanned class lists, loaded engines, applied selectors, discovered/selected counts, and XML/HTML reports. An engine initialization failure or discovery error can be mistaken for zero tests if you only look at the final summary line.

## 9. Common Diagnostic Commands

The commands below are examples; replace module, class, and task names with your project's actual names.

### Gradle

Run the test task with verbose logging:

```bash
./gradlew test --info
```

Run a specific class:

```bash
./gradlew test --tests "com.example.orders.OrderServiceTest" --info
```

Run a module's task:

```bash
./gradlew :orders:test --info
```

Inspect HTML reports in the directory configured by the task, usually `build/reports/tests/test/`. Inspect XML reports if the pipeline uses them to aggregate test counts.

### Maven

Run tests with fuller logging:

```bash
mvn -pl orders -DtrimStackTrace=false test
```

Run a specific class:

```bash
mvn -pl orders -Dtest=OrderServiceTest test
```

Inspect reports in `target/surefire-reports/`. If the project uses Failsafe for integration tests, run the proper lifecycle phase and check Failsafe reports rather than only running Surefire.

### JUnit Console Launcher

If the project has Console Launcher and the full classpath ready, you can scan the classpath to inspect the test tree:

```bash
java -jar junit-platform-console-standalone.jar execute \
  --class-path build/classes/java/test:build/classes/java/main \
  --scan-class-path \
  --details=tree
```

On Windows, the classpath separator and line continuation depend on the shell; use the syntax appropriate for your operating system. Console Launcher is a supplementary diagnostic tool, not a replacement for the official build configuration. If the classpath is missing an engine or test dependency, scan results will still be incomplete.

## 10. Zero-Test Policy: When Is It Valid vs. When Must It Fail?

Not every task with zero tests is an error. A compile-only task, a module containing only production code, or an intentional filter may select no tests. However, for tasks expected to run unit, integration, or regression suites, zero tests is usually a sign of misconfiguration and must be caught.

| Context | Can zero tests be valid? | How to handle |
| --- | --- | --- |
| Module intentionally has no tests by design | Yes | Document in pipeline structure or skip the test task intentionally |
| Compile/build task not requiring tests | Yes | Do not interpret that status as tests passing |
| Pull request modifying a module with a mandatory suite | Usually no | Fail the pipeline if expected tests are not found |
| Filter by specific tag or class | Possibly | Check the filter and record the selected scope explicitly |
| Nightly regression suite | Should not be allowed by default | Zero tests must raise an alert or fail per policy |
| Integration tests requiring an unready environment | Not a valid zero-test pass | Report blocked/environment failure, do not treat as pass |
| Tests excluded due to wrong naming or engine | No | Fix discovery configuration and re-run |

Define per-task policies:

- Tasks required to have tests must fail when discovered or executed test count is zero.
- Optional tasks must record why no tests ran and must not be counted toward coverage as passed.
- Filtered suites must record the filter and number of selected tests.
- Release pipelines must verify required suites actually ran, not rely solely on a generic exit code.
- Reports must distinguish zero discovered, zero selected, all skipped, and all aborted.

With Maven Surefire, `failIfNoTests` can be configured for tasks/modules required to have tests. With Gradle, use the option supported by your Gradle version or add a per-task report/count verification step to ensure mandatory suites are non-empty. Do not apply fail-on-zero blindly to every module, as some modules do not directly own tests.

## 11. Verifying Test Counts in CI/CD

A build's exit code is an important signal, but it is not always enough to prove the right suite ran. A pipeline can stay green even when a task selected zero tests if configuration allows zero tests. Therefore, inspect reports and expected scope.

A verification step can compare:

| Information | Source | Question |
| --- | --- | --- |
| Expected suite | Pipeline config or test catalog | Which test group must this task run? |
| Discovered count | JUnit Platform / build report | How many tests did the engine find? |
| Selected count | Filter/selector report if available | How many tests were selected after filters? |
| Executed count | Test result report | How many tests actually started executing? |
| Skipped/aborted count | Test result report | Which tests did not execute and why? |
| Failure count | Test result report | Did any tests fail? |

If a task is required to run at least one test, checking `executed count > 0` can serve as a minimum check. For suites with disabled or dynamic tests, set thresholds based on suite goals and structure. If a test ID catalog exists, compare the actual test list against the expected list to detect missing specific tests.

Do not use a rigid hard-coded count threshold without accounting for legitimate suite changes. When adding, removing, or moving tests, update baselines and review the change in the same pull request to avoid false alarms or silent coverage drops.

## 12. Example: Class Has Tests but Pipeline Reports None Found

Suppose a developer creates the class:

```java
package com.example.payment;

import org.junit.jupiter.api.Test;

class PaymentCallbackTest {
    @Test
    void rejectsDuplicateCallback() {
        // Test duplicate callback handling
    }
}
```

The test is valid according to Jupiter, yet the pipeline reports zero tests. Investigation shows the build task only includes classes ending in `*Tests`, while the current class ends in `*Test`, or the running task does not use JUnit Platform. The team should pinpoint the exact cause from logs and task configuration, then:

1. Standardize the class name per project convention or fix the include pattern.
2. Confirm `useJUnitPlatform()` if the task uses Jupiter.
3. Confirm the Jupiter Engine is on the runtime classpath.
4. Run `PaymentCallbackTest` individually to verify discovery.
5. Re-run the full task and verify the report contains the expected test ID/class.
6. Enable fail-on-zero policy for tasks required to have tests.

After fixing, the pipeline must not only be green—the report must prove that `rejectsDuplicateCallback` was discovered and executed.

## 13. Common Pitfalls

| Pitfall | Consequence | How to prevent |
| --- | --- | --- |
| Adding only Jupiter API, missing Engine | Compiles, but runtime discovers no tests | Verify runtime dependencies and engine registration |
| Wrong JUnit 4/5 annotation import | Engine does not recognize the method as expected | Use the right framework import consistently within the module |
| Class name does not match include pattern | Build tool does not pass class to JUnit | Standardize naming conventions and check task filters |
| Tests outside source set | Classes are not compiled or scanned | Check source sets and output directories |
| Tag filter excludes all tests | Task runs, but selected count is 0 | Log filters and inspect tags on test classes/methods |
| Running unit task instead of integration task | Expected suite does not appear | Distinguish tasks, source sets, and reports per suite |
| Assuming a green build means tests ran | Changes may go unverified | Check reports and fail when mandatory suites are empty |
| Not distinguishing skipped from not discovered | Misdiagnosing the root cause | Report discovered, selected, skipped, and executed counts separately |
| Not checking dynamic test invocations | Factory may produce zero child tests | Inspect dynamic node reports and provider data |

## 14. Checklist for Investigating and Preventing Zero Tests

When a task reports no tests, verify:

- [ ] The right module, source set, and task ran.
- [ ] Test sources compiled into class files.
- [ ] Class names match the build tool's include patterns.
- [ ] Runtime classpath contains JUnit Platform and the corresponding engine.
- [ ] Annotations are imported properly for JUnit Jupiter or JUnit 4.
- [ ] Classes, methods, and nested structures satisfy discovery rules.
- [ ] No selector, tag filter, or exclude pattern eliminates all tests.
- [ ] Parameterized/dynamic tests have providers or factories producing valid invocations.
- [ ] Discovery logs and XML/HTML reports have been inspected.
- [ ] Zero-test policy is defined per task.
- [ ] Pipelines requiring tests verify the actual executed test count.
- [ ] Reports record build, task, filters, and test lists for traceability.

Proper test discovery is the first condition for meaningful test results. Understanding the differences among build-tool scanning, JUnit Engine discovery, filtering, and execution enables teams to quickly determine why a test did not run. Establishing clear zero-test policies and verifying reports in CI/CD prevents false green pipelines while preserving traceability across changes.
