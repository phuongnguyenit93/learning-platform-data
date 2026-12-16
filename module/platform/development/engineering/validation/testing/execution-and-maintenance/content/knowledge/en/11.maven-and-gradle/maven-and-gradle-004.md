# Selecting Classes, Methods, Tags, and Test Suites on the Command Line

In a Java project, the default test command usually executes all tests belonging to a task or phase. When investigating a failure, verifying a small change, or quickly running a subset of tests, you can narrow the scope by selecting classes, methods, packages, tags, or test suites. Maven, Gradle, and JUnit Platform all support test selection, though their syntax and configuration locations are not identical.

Proper test selection cuts feedback time and clarifies the scope under verification. However, a narrow run only provides evidence for the selected subset. Before concluding a change is safe, the team still needs to run the regression suites or quality gates defined by the project.

## 1. Understanding Test Selection Layers

Tests can be selected at multiple levels:

| Selection Level | Meaning | Example |
|---|---|---|
| Build task/phase | Select a build's test work group | Maven `test`, Maven `verify`, Gradle `test`, `integrationTest` |
| Package | Select tests discovered within a package | `com.acme.billing` |
| Class | Select one or more test classes | `InvoiceServiceTest` |
| Method | Select a test method inside a class | `createsInvoice` |
| Tag | Select tests labeled by purpose or trait | `smoke`, `api`, `slow` |
| Suite | Run a predefined collection of tests | `SmokeTestSuite` |
| Pattern | Select classes or tests by naming rule | `*RepositoryTest` |

Selection levels can be combined. For example, selecting a class while applying the `smoke` tag runs only tests matching both the chosen class and the tag filter. If the result runs zero tests, inspect each filter and discovery configuration before concluding the suite has no tests.

## 2. Preparing the Project and Test Engine

Before applying filters, confirm whether the project uses JUnit Jupiter, JUnit Vintage, or TestNG, and which Maven Surefire/Failsafe or Gradle `Test` task executes tests. Selection syntax depends on the plugin and provider, not just source-code annotations.

With JUnit Jupiter, required dependencies typically include:

- `junit-jupiter-api` to compile tests.
- `junit-jupiter-engine` to run tests on JUnit Platform.
- `junit-jupiter-params` if using `@ParameterizedTest` and argument sources.
- `junit-platform-suite` if using suite annotations such as `@Suite`, `@SelectClasses`, or `@SelectPackages`.

The aggregate `junit-jupiter` dependency can pull in standard Jupiter components. Manage module versions via the JUnit BOM or project dependency management to avoid mismatches among API, engine, and suite versions.

Always prefer the Maven Wrapper (`mvnw`/`mvnw.cmd`) or Gradle Wrapper (`gradlew`/`gradlew.bat`) committed to the repository. Wrappers enforce the build tool version agreed upon by the team. Commands below assume execution from the project root directory.

## 3. Selecting Tests with Maven Surefire

Maven Surefire runs unit tests in the `test` phase. The `-Dtest` parameter selects classes or methods by name and pattern.

### 3.1. Selecting a Single Test Class

```bash
./mvnw -Dtest=UserServiceTest test
```

This tells Surefire to run the `UserServiceTest` class. On Windows, you can use:

```powershell
.\mvnw.cmd -Dtest=UserServiceTest test
```

The class name must match the compiled test class and plugin discovery rules. If tests live in different packages, a simple class name still works when unambiguous; when clarity is needed, use the fully qualified name as supported by your plugin version or an appropriate pattern.

### 3.2. Selecting Multiple Classes

```bash
./mvnw '-Dtest=UserServiceTest,OrderServiceTest' test
```

Class lists are comma-separated. When names or patterns contain shell-special characters, wrap values in quotes suitable for the active shell. In PowerShell, single quotes also protect values from variable expansion.

### 3.3. Selecting Classes by Pattern

```bash
./mvnw '-Dtest=*ServiceTest' test
```

Patterns are helpful for running a group of classes following a naming convention. Multiple patterns can be combined according to Surefire-supported syntax. Avoid overly broad patterns if they accidentally include integration tests or slow tests.

Surefire has default discovery rules based on class names, though projects can alter includes/excludes in `pom.xml`. If a class is not selected, check file name, package, plugin includes/excludes, and whether the class compiled into `target/test-classes`.

### 3.4. Selecting a Single Test Method

With Maven Surefire versions supporting method filtering via JUnit Platform, a method can be selected using `ClassName#methodName`:

```bash
./mvnw '-Dtest=UserServiceTest#createsUser' test
```

Method filtering depends on the active Surefire version and provider. Pin the plugin version in `pom.xml` and check documentation for the project's exact version. If a method is overloaded, has a non-unique name, or the provider does not support that selector, the exact intended method may not be selected.

For `@ParameterizedTest`, selecting the method runs the invocations generated by its argument sources. Method selection syntax does not select a single row from `@CsvSource` or a single value from `@MethodSource`.

### 3.5. Selecting Tags in Maven

JUnit Jupiter uses `@Tag` to categorize tests by purpose or characteristic. Tags can be applied at the class or method level:

```java
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;

@Tag("api")
class UserApiTest {

    @Test
    @Tag("smoke")
    void healthEndpointResponds() {
        // Assertions
    }

    @Test
    @Tag("slow")
    void importsLargeDataset() {
        // Assertions
    }
}
```

Class-level tags apply to tests inside that class; method-level tags add classification to specific tests. Use short, consistent, lowercase names from a team-agreed taxonomy, such as `smoke`, `regression`, `api`, `database`, or `slow`.

Surefire maps group filters to JUnit Platform tags via the `groups` and `excludedGroups` configuration settings. Example:

```xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-surefire-plugin</artifactId>
    <version>${maven-surefire-plugin.version}</version>
    <configuration>
        <groups>${test.includeTags}</groups>
        <excludedGroups>${test.excludeTags}</excludedGroups>
    </configuration>
</plugin>
```

Properties `maven-surefire-plugin.version`, `test.includeTags`, and `test.excludeTags` must be defined in project configuration or an appropriate profile. If tag properties are referenced directly in `pom.xml`, set default values (which can be empty) under `<properties>` or activate that configuration only inside an appropriate profile. Avoid letting unresolved Maven expressions become unintended filter values. Once declared, pass values on the command line:

```bash
./mvnw -Dtest.includeTags=smoke test
./mvnw -Dtest.excludeTags=slow test
```

Some projects select tags directly using the standard `groups` and `excludedGroups` properties:

```bash
./mvnw -Dgroups=smoke -DexcludedGroups=slow test
```

Verify that your active plugin/provider supports these properties and that no other profile configuration overrides them. For filtering multiple tags or complex tag expressions, verify JUnit Platform tag expression syntax and how the plugin forwards properties to the engine.

## 4. Selecting Integration Tests with Maven Failsafe

Maven Failsafe is typically used for integration tests and bound to the `integration-test` and `verify` phases. Many projects distinguish Surefire unit tests from Failsafe integration tests using naming conventions such as `*IT` or `IT*`.

Selecting one integration test:

```bash
./mvnw '-Dit.test=OrderApiIT' verify
```

Selecting a single method when the Failsafe/provider version supports method filtering:

```bash
./mvnw '-Dit.test=OrderApiIT#createsOrder' verify
```

`-Dtest` is the selector commonly used by Surefire; `-Dit.test` is the corresponding selector for Failsafe. Use the right parameter for the plugin executing that test group. Running `mvn test` does not automatically imply full execution of integration tests configured in later phases.

To verify the complete integration workflow, normally run `verify` so Maven executes preceding phases and runs checks bound to the lifecycle. Running only an intermediate phase or invoking a goal directly can skip environment preparation steps.

## 5. Selecting Tests with Gradle

The Gradle `Test` task supports filtering by class and method via the `--tests` option. This option applies to the invoked test task, such as `test` or `integrationTest`.

### 5.1. Selecting a Single Class

```bash
./gradlew test --tests 'com.acme.user.UserServiceTest'
```

### 5.2. Selecting a Single Method

```bash
./gradlew test --tests 'com.acme.user.UserServiceTest.createsUser'
```

Gradle matches method patterns against test methods in the class. For parameterized tests, selecting a method runs invocations belonging to that method rather than a single data row.

### 5.3. Selecting Multiple Classes or Patterns

```bash
./gradlew test \
  --tests 'com.acme.user.UserServiceTest' \
  --tests 'com.acme.order.OrderServiceTest'
```

Patterns can be used:

```bash
./gradlew test --tests '*RepositoryTest'
```

On Windows, invoke `gradlew.bat` or `.\gradlew.bat` in PowerShell according to repository layout. Quote arguments so the shell does not interpret `*` or dots in patterns unexpectedly.

### 5.4. Selecting a Custom Integration Test Task

If the build defines an `integrationTest` task, invoke that task with the filter:

```bash
./gradlew integrationTest --tests 'com.acme.order.OrderApiIT'
```

Task names and how they depend on source sets are configured by the project. If a task does not exist, inspect the build's task list and check `Test` task configuration instead of assuming every Gradle project provides an integration test task out of the box.

## 6. Filtering Tags in Gradle

Gradle `--tests` filters by class/method name. It does not natively understand a generic CLI flag like `--include-tag`. With JUnit Platform, tags are normally configured inside `useJUnitPlatform { includeTags(...) ; excludeTags(...) }` on the `Test` task.

Groovy DSL example in `build.gradle`:

```groovy
def selectedTags = providers.gradleProperty('includeTags').orNull
def rejectedTags = providers.gradleProperty('excludeTags').orNull

tasks.withType(Test).configureEach {
    useJUnitPlatform {
        if (selectedTags) {
            includeTags(*selectedTags.split(',').collect { it.trim() })
        }
        if (rejectedTags) {
            excludeTags(*rejectedTags.split(',').collect { it.trim() })
        }
    }
}
```

After adding the configuration, pass properties at runtime:

```bash
./gradlew test -PincludeTags=smoke
./gradlew test -PexcludeTags=slow
./gradlew test -PincludeTags=api,smoke -PexcludeTags=slow
```

This is a Groovy DSL configuration example; handling of multiple tags and combination semantics should be verified against your project's JUnit Platform/Gradle version. With Kotlin DSL, the equivalent configuration goes in `build.gradle.kts` reading properties via `providers.gradleProperty(...)`.

An important point: simply passing `-PincludeTags=smoke` has no effect unless the build script reads that property and applies `includeTags`. A Gradle project property does not automatically become a tag filter.

## 7. Selecting Packages, Classes, and Methods via JUnit Platform Console Launcher

Console Launcher allows invoking JUnit Platform directly without going through Maven or Gradle tasks. This is useful when debugging discovery, testing selectors, or running a small set of tests with an already prepared classpath.

With modern JUnit Platform Console Standalone, the syntax uses the `execute` subcommand. Example:

```bash
java -jar junit-platform-console-standalone-VERSION.jar execute \
  --class-path 'target/classes:target/test-classes' \
  --select-class com.acme.user.UserServiceTest \
  --details tree
```

The classpath must include test classes, application classes, and runtime dependencies needed for tests. The classpath separator is `:` on Linux/macOS and `;` on Windows. Replace the version placeholder with the Console Launcher version matching the project's JUnit Platform.

### 7.1. Selecting a Package

```bash
java -jar junit-platform-console-standalone-VERSION.jar execute \
  --class-path 'target/classes:target/test-classes' \
  --select-package com.acme.billing
```

The package selector asks engines to discover tests in the selected package. Results depend on the classpath and engine discovery rules. If no tests are discovered in the package, check package name, test engine, and classpath.

### 7.2. Selecting Classes and Methods

```bash
java -jar junit-platform-console-standalone-VERSION.jar execute \
  --class-path 'target/classes:target/test-classes' \
  --select-method 'com.acme.user.UserServiceTest#createsUser'
```

The method selector uses the fully qualified class and method name. For overloaded methods, parameter types may need to be specified per JUnit Platform selector syntax. Selecting a parameterized method executes its invocations.

### 7.3. Selecting by Tag

```bash
java -jar junit-platform-console-standalone-VERSION.jar execute \
  --class-path 'target/classes:target/test-classes' \
  --select-package com.acme \
  --include-tag smoke \
  --exclude-tag slow \
  --details tree
```

Tag expressions using JUnit Platform syntax, such as `smoke & !slow`, can be used and should be quoted appropriately for the shell. Include/exclude tag filters apply to test nodes discovered and filterable by engines.

### 7.4. Scanning the Entire Classpath

```bash
java -jar junit-platform-console-standalone-VERSION.jar execute \
  --class-path 'target/classes:target/test-classes' \
  --scan-class-path \
  --include-tag smoke
```

`--scan-class-path` has a broader scope than class/package selectors. Use it only when you intend to discover tests across the provided classpath. In environments with multiple modules or multiple engines, results may include more tests than expected; restrict the classpath or use narrower selectors when needed.

## 8. Creating Test Suites with JUnit Platform Annotations

When a group of tests is frequently run together, a suite can be defined in source code. Suites let teams name and version a set of tests instead of requiring everyone to remember a long command line.

Example selecting several classes and running only the `smoke` tag:

```java
import org.junit.platform.suite.api.IncludeTags;
import org.junit.platform.suite.api.SelectClasses;
import org.junit.platform.suite.api.Suite;

@Suite
@SelectClasses({
    UserServiceTest.class,
    OrderServiceTest.class,
    HealthEndpointTest.class
})
@IncludeTags("smoke")
class SmokeTestSuite {
}
```

This suite selects the listed classes and applies the tag filter. To select by package, use `@SelectPackages`. You can add `@ExcludeTags`, `@IncludePackages`, `@ExcludePackages`, or other selectors/filters supported by the JUnit Platform Suite API.

Once compiled, the suite can be executed like a regular test class:

```bash
./mvnw -Dtest=SmokeTestSuite test
```

Or with Gradle:

```bash
./gradlew test --tests 'com.acme.suite.SmokeTestSuite'
```

To use suite annotations, the project must include the JUnit Platform Suite API/engine dependency matching its version. The suite class must reside within the build tool's test discovery scope. A suite does not replace test cases; it defines a reusable selection set.

## 9. Combining Filters and Understanding Execution Scope

When combining multiple selectors or filters, understand what each component does:

- Selectors identify test sources to discover, such as classes, packages, methods, or suites.
- Filters prune already-discovered tests, such as include/exclude tags or class-name patterns.
- The build tool may apply additional plugin or `Test` task includes/excludes.
- Engines enforce their own discovery rules for the test types they support.

For example, selecting `UserServiceTest` and filtering `smoke` runs only tests carrying the matching tag inside that class. If the class has no matching tag, zero tests may be selected even though the class exists.

Do not assume selectors combine identically across every build tool. Read discovery logs and reports to verify actual scope. When clear evidence is required, record the command, build tool/plugin versions, tag filters, and number of discovered tests.

## 10. Notes on Nested, Parameterized, and Dynamic Tests

Special test types can appear differently across filtering tools:

- **Parameterized tests:** selecting the method typically runs all invocations produced by its argument source. To run only one data case, consider a small dedicated data source or an independent, clearly named test case.
- **Nested tests:** build tools may represent nested class names using binary names or display names. If a selector fails to match, select the outer class or use a broader pattern and inspect the report.
- **Dynamic tests:** dynamic nodes are created only after the factory runs. Selecting the factory method creates and runs the nodes returned by the factory; not every tool supports selecting a single dynamic node by display name.
- **Test suites:** running a suite applies the selectors and filters declared on the suite. External Maven/Gradle filters may further narrow the scope.

For these tests, reports from JUnit Platform and the build tool are the source of truth for which tests actually ran. Do not rely on log line counts or task names to infer that all invocations completed.

## 11. Selecting Tests in CI/CD

Filtering tests locally and filtering tests in CI serve different goals. Local runs focus on fast feedback for investigation; CI must ensure defined quality gates still run completely.

A strategy can be organized as follows:

| Scenario | Recommended Scope | Goal |
|---|---|---|
| Investigating a specific bug | Relevant class or method | Rapid reproduction and isolation |
| Pull request | Smoke and module-impacted tests | Fast feedback on changes |
| Integration build | Required unit and integration tests | Verify component interactions |
| Nightly | Broad regression by tag/suite | Detect cumulative and interaction bugs |
| Pre-release | Release suite and mandatory platforms | Gather evidence for release scope |

If CI selects tests by tag, tag configuration must live under source control or pipeline definitions with a clear owner. Do not let pipeline triggers pass arbitrary tags and treat the result as a substitute for official quality gates.

Whenever tests are excluded from a run, reports should record the selected scope and unexecuted groups. Filtering commands must not make failing tests vanish from overall reporting without a trace.

## 12. Common Pitfalls When Selecting Tests

| Symptom | Possible Cause | How to Check |
|---|---|---|
| Maven reports specified test not found | Wrong class/method name, uncompiled class, or pattern mismatch | Check `target/test-classes`, plugin version, and `-Dtest` |
| Maven runs unit tests but skips integration tests | Invoked `test` instead of a lifecycle with Failsafe | Check `-Dit.test` and the `verify` phase |
| Tag filter has no effect | Surefire has not mapped `groups`/`excludedGroups` or Gradle script does not read the property | Check plugin/build script and filter logs |
| Gradle `-PincludeTags=smoke` still runs all tags | Property is not wired into `useJUnitPlatform` | Add logic reading the property and calling `includeTags` |
| Gradle `--tests` misses nested tests | Pattern does not match binary name or test method | Try selecting the outer class/pattern and inspect discovery reports |
| Console Launcher reports no engine found | Missing engine or wrong classpath | Check JUnit engine and runtime classpath |
| Zero tests after package selection | Wrong package or tests not discovered by engine | Check package, annotations, engine, and selectors |
| Selected parameterized method, multiple cases ran | Each invocation belongs to the same method | Use a constrained data source to narrow cases |
| Suite runs fewer tests than expected | Selectors/filters in suite omit classes or tags | Check suite annotations and discovered test count |
| Local results differ from CI | Different plugin, JDK, profile, tag, or dependency versions | Compare wrappers, build configs, and environment metadata |

## 13. Command-Line Test Selection Workflow

1. **Define the goal.** Run one method to investigate, one class to verify a module, or a suite to test a functional group.
2. **Identify build tool and task.** Use Surefire for Maven unit tests, Failsafe for integration tests, or the right Gradle `Test` task.
3. **Choose the narrowest suitable selector.** Use class/method/pattern or a defined suite.
4. **Apply tag filters if needed.** Verify how Maven or Gradle maps tags to JUnit Platform.
5. **Run via the wrapper.** Keep build tool versions identical to CI.
6. **Verify discovery.** Confirm the expected number of classes, methods, invocations, and dynamic nodes were discovered.
7. **Read reports.** Inspect pass/fail/skipped counts, logs, and run artifacts.
8. **Expand scope per policy.** Once investigation finishes, run mandatory regression suites or quality gates.

## 14. Checklist Before Using Selectors in CI

- [ ] Identified the exact JUnit engine and Maven Surefire/Failsafe or Gradle version.
- [ ] Used the repository's Maven/Gradle Wrapper.
- [ ] Class, package, or method selectors match compiled tests.
- [ ] Method filtering is supported by the active plugin/provider.
- [ ] Distinguished Surefire's `-Dtest` from Failsafe's `-Dit.test`.
- [ ] Tags are consistently defined with `@Tag` and properly mapped by the build tool.
- [ ] Gradle tag properties are read inside `useJUnitPlatform` if using custom properties.
- [ ] Suite classes have the Suite API/engine dependency and are discovered by the build tool.
- [ ] Understood how parameterized invocations, nested classes, and dynamic tests are selected.
- [ ] Checked discovered test counts and outcomes in reports.
- [ ] CI quality gates are not unintentionally narrowed by selectors or tag filters.
- [ ] Test Run ID, executed command, build, and environment are saved for traceability.

Selecting classes, methods, tags, and test suites from the command line gives precise control over execution scope during development and CI/CD. Understanding the boundaries among selectors, filters, and build tasks—and verifying discovery counts in reports—lets teams shorten feedback loops while preserving complete evidence for mandatory quality gates.
