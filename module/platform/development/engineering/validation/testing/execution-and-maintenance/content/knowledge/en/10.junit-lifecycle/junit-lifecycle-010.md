# Keeping Behavior Consistent Across IDE, Command Line, and CI

A JUnit test can pass when executed in an IDE yet fail on the command line, or vice versa when pushed to CI. Sometimes tests are not discovered; sometimes fixtures, extensions, or lifecycle callbacks run in a different order; other times the source code is identical while the JDK, dependencies, working directory, system properties, timezone, or worker count differ. These discrepancies make test results hard to reproduce and force teams to spend time investigating environments rather than product behavior.

To maintain consistent results, teams need a single shared configuration source for the build tool and JUnit Platform, locked tool versions, standardized test discovery, explicit lifecycle and environment rules, and identical standard commands used in CI and local reproduction. IDEs can still support rapid single-test execution, provided those run configurations match project configuration.

## 1. Scope and Objectives

This lesson focuses on JUnit 5 (JUnit Platform, Jupiter, and related engines) in Java projects using Gradle or Maven. The principles also apply to other JVM projects with IDE and CI runners.

After this lesson, practitioners can:

- Identify root causes making the same test behave differently across IDE, CLI, and CI.
- Standardize JDKs, build tools, JUnit engines, plugins, and dependencies.
- Use shared configuration to control discovery, tags, lifecycle, and parallel execution.
- Manage system properties, environment variables, working directories, timezones, and test resources.
- Configure IDEs to mirror project builds and reproduce CI commands from the terminal.
- Collect reports and evidence sufficient to compare all three execution environments.

The goal is not forcing every run to have identical duration or log ordering. What must stay consistent is that the same project configuration discovers the same test set, applies identical semantics, and yields explainable outcomes. Where environments differ intentionally, those differences must be documented.

## 2. Common Scenario

A developer runs `OrderServiceTest` in an IDE and sees all tests pass. When running `./gradlew test`, one test is not found. CI finds the test, yet fails due to UTC timezone and a database service spun up by a different container.

Differences can reside across multiple layers:

| Layer | IDE | CLI | CI |
|---|---|---|---|
| JDK | JDK configured separately in the IDE | JDK from `JAVA_HOME` or toolchain | Runner/container JDK |
| Build | IDE compiler/test runner | Gradle/Maven wrapper | Wrapper in pipeline |
| JUnit | IDE may execute directly via integration | JUnit Platform and engine in build | Same build, potentially different dependency/cache/runtime |
| Discovery | Run configuration may target class/method | Test filters, source sets, and plugins | Filters from workflow or task parameters |
| Working directory | May be module root or project root | Usually the directory where command ran | Job checkout or working-directory |
| Environment | Environment variables from IDE run config | Terminal variables | Secrets, variables, and service containers |
| Lifecycle | IDE JVM and runner configuration | JUnit Platform configuration | Test task and worker configuration |
| Parallelism | May run multiple launches concurrently | Build tool workers | Pipeline-distributed shards/jobs/workers |

When discrepancies occur, do not rush to edit assertions. First compare a manifest across the three environments to locate differing conditions.

## 3. Using the Build Tool as the Source of Truth

In projects using Gradle or Maven, the build tool should be the canonical configuration source for compilation, test classpaths, JUnit engines, test discovery, and reports. IDEs should sync projects from the build tool or delegate test runs to the build tool when verifying equivalence.

Principles:

- Commit the Gradle Wrapper (`gradlew`, `gradlew.bat`, `gradle/wrapper`) or Maven Wrapper (`mvnw`, `.mvn/wrapper`) to the repository.
- Declare JDK toolchains or specify the project JDK explicitly.
- Lock dependency versions via BOMs, dependency constraints, or lockfiles per project policy.
- Configure JUnit Platform and engines in build files.
- Place test resources and `junit-platform.properties` in standard source sets.
- Never rely on plugins or JUnit engines installed only locally in an IDE.
- Store critical test parameters in version-controlled configuration.

Wrappers ensure developers and CI run the same build tool version. They do not automatically guarantee identical JDKs or dependencies unless those are locked as well.

## 4. Configuring Consistent JDKs and Runtimes

Differing JDK versions can alter compiler behavior, reflection, TLS, timezone databases, garbage collection, or available APIs. Document the supported JDK and use toolchains so the build tool selects the right compiler/runtime whenever possible.

Gradle Groovy DSL example:

```groovy
java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(21)
    }
}

tasks.withType(Test).configureEach {
    javaLauncher = javaToolchains.launcherFor {
        languageVersion = JavaLanguageVersion.of(21)
    }
}
```

This example uses Java 21 for illustration; pick the version matching your project. Toolchains let Gradle choose the JDK for compile/test, though CI must still be able to download or supply that toolchain per network and cache policies. In logs, record both `java -version` and the actual toolchain version.

With Maven, use `maven.compiler.release` and Maven Toolchains to specify the JDK. Ensure the IDE imports the Maven project properly and does not silently use a different JDK when running tests.

Do not check `JAVA_HOME` alone. An IDE may use one JDK for the Gradle/Maven daemon while the test process uses another toolchain. When investigating, record the JVM versions of both the build process and the test process if they differ.

## 5. Locking JUnit Platform, Jupiter, and Test Engines

JUnit 5 comprises components with distinct roles:

- **JUnit Platform:** foundation for launching and discovering tests.
- **JUnit Jupiter:** programming model and engine for annotations like `@Test`, `@BeforeEach`, `@AfterEach`.
- **JUnit Vintage:** compatibility engine for running legacy JUnit 3/4 tests on the Platform.

If a project uses JUnit Jupiter but lacks the appropriate engine or launcher on the test runtime, the IDE and build tool may behave differently. If Vintage exists only inside the IDE or a single module, JUnit 4 tests may appear in one place and be skipped elsewhere.

Declare dependencies in build files and manage versions consistently with a JUnit BOM. Gradle example:

```groovy
def junitVersion = providers.gradleProperty("junitVersion").get()

dependencies {
    testImplementation platform("org.junit:junit-bom:${junitVersion}")
    testImplementation "org.junit.jupiter:junit-jupiter"
    testRuntimeOnly "org.junit.platform:junit-platform-launcher"
}

tasks.withType(Test).configureEach {
    useJUnitPlatform()
}
```

`junitVersion` should be declared centrally in `gradle.properties` or a version catalog per project conventions. If legacy JUnit 4 tests remain, add the Vintage engine only for defined compatibility needs; never arbitrarily add a mismatched engine version.

With Maven, declare `junit-jupiter` in test dependencies and configure a Surefire version supporting JUnit Platform per project policy. When using the JUnit BOM, let the BOM manage related JUnit artifacts instead of assigning scattered versions per module.

## 6. Reproducible Maven and Gradle Configurations

Minimal Maven example:

```xml
<properties>
    <maven.compiler.release>21</maven.compiler.release>
    <junit.version>5.x.y</junit.version>
    <surefire.version>3.x.y</surefire.version>
</properties>

<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.junit</groupId>
            <artifactId>junit-bom</artifactId>
            <version>${junit.version}</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>

<dependencies>
    <dependency>
        <groupId>org.junit.jupiter</groupId>
        <artifactId>junit-jupiter</artifactId>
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

Placeholders `5.x.y` and `3.x.y` must be replaced with compatible versions chosen and locked by the project; they are not literal version strings to paste directly into builds. In multi-module Maven builds, place dependency management and plugin management in the appropriate parent POM so modules do not resolve divergent versions.

With Gradle, use the Wrapper and dependency locking or a version catalog. Never use dynamic versions such as `5.+` for test frameworks in CI, as future resolves could pull different versions without source control changes.

## 7. Standardizing Test Discovery and Naming Conventions

An IDE can run a method directly selected by a developer, whereas the CLI discovers classes matching build tool patterns. That explains why a test runs standalone in the IDE yet never appears in CI.

With JUnit Jupiter, standardize:

- Tests reside in standard source sets, usually `src/test/java` or `src/test/kotlin`.
- Class names and packages follow build plugin discovery conventions.
- `@Test`, `@ParameterizedTest`, and `@TestFactory` annotations match the configured engine.
- Tests are not excluded by include/exclude patterns, tag expressions, or profiles.
- Nested/dynamic tests are discovered and reported according to understood rules.
- All modules containing tests are included in the appropriate build lifecycle.

Class names like `OrderServiceTest` are typically picked up by common build plugin defaults, though actual patterns depend on plugin configuration. Never assume every file containing `@Test` is automatically discovered by the CLI.

Inspect build-tool discovery before comparing outcomes:

```bash
# Gradle: inspect available tasks and run tests with detailed logs when needed
./gradlew tasks --all
./gradlew test --info

# Maven: run tests with more detailed output
./mvnw -DtrimStackTrace=false test
```

These commands do not replace dedicated discovery reports. When you need the exact set of discovered tests, inspect runner/plugin reports or the JUnit Platform Launcher API in project tooling. Save the list of test IDs to compare against IDE and CI runs.

## 8. Managing JUnit Lifecycles Consistently

JUnit Jupiter provides key lifecycle callbacks:

| Annotation | Execution timing | Notes |
|---|---|---|
| `@BeforeAll` | Once before all tests in the class/container | Static method by default; may be an instance method with `PER_CLASS` |
| `@BeforeEach` | Before each test method | Used to create per-test state |
| `@Test` | Test body | Should not rely on execution order without an explicit contract |
| `@AfterEach` | After each test method | Cleanup must be safe even when the test fails |
| `@AfterAll` | Once after all tests in the class/container | Cleans up class-shared resources |
| `BeforeTestExecutionCallback` / `AfterTestExecutionCallback` | Extension callbacks running immediately before/after the test body | These are extension interfaces, not annotations placed on test methods |

By default, Jupiter creates one test instance per test method (`PER_METHOD`). If `@TestInstance(TestInstance.Lifecycle.PER_CLASS)` is enabled, one instance is shared across methods in the class; mutable fields can carry state between tests. When moving from IDE to CLI, differing lifecycle configs can cause state leakage errors to appear in only one environment.

Example:

```java
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

class OrderServiceTest {
    private OrderRepository repository;
    private OrderService service;

    @BeforeEach
    void setUp() {
        repository = new InMemoryOrderRepository();
        service = new OrderService(repository);
    }

    @AfterEach
    void tearDown() {
        repository.clear();
    }

    @Test
    void createsOrder() {
        // Arrange, act, assert
    }
}
```

This is an illustrative example. If the repository is a real database, cleanup must scope by transaction or isolated namespace rather than calling `clear()` on a shared resource.

Do not rely on method ordering in source files. `@TestMethodOrder` should only be used when order is an intentional part of the test scenario; it is usually better for each test to prepare its own state and verify an independent behavior.

## 9. Standardizing `junit-platform.properties`

JUnit Platform/Jupiter properties can be placed in `junit-platform.properties` on the test runtime classpath, usually in `src/test/resources`. This ensures IDE, Gradle/Maven, and CI load the same file whenever they share the test runtime.

Example:

```properties
# src/test/resources/junit-platform.properties
junit.jupiter.testinstance.lifecycle.default = per_method
junit.jupiter.extensions.autodetection.enabled = false
junit.jupiter.execution.parallel.enabled = false
```

These values illustrate explicitly declaring lifecycle, extension autodetection, and parallel execution defaults. If the project requires extension autodetection or parallel execution, enable them intentionally and document the requirement. Never let the IDE apply implicit settings while CI uses a different properties file.

JUnit can accept configuration from system properties and properties files; command-line or build-tool values can override defaults. Therefore, during investigation, record both the properties file and the effective system properties of the test process.

## 10. Keeping Extension and ParameterResolver Configuration Uniform

JUnit extensions can manage lifecycles, inject parameters, instantiate test instances, handle exceptions, or collect reports. If extensions are registered differently across environments, tests can behave differently.

Common registration methods:

- `@ExtendWith(...)` on a class or method.
- `@RegisterExtension` on an instance declared inside the test class.
- Auto-detection via JUnit Platform configuration.
- Extensions supplied by frameworks or IDE integrations.

Prefer declaring extensions in source code or version-controlled configuration. If using auto-detection, verify service registrations and dependencies match across all environments. Never rely on extensions provided solely by an IDE plugin.

For parameter resolvers, ensure constructor/method parameters supplied by extensions exist on the test runtime classpath. If an IDE injects an object via its own integration while CLI lacks the corresponding resolver, tests will run in the IDE and fail parameter resolution in CI.

## 11. Standardizing Tags, Filters, and Test Selection

IDEs often let developers run the currently open class or method; CLI and CI may select by tag, package, module, or pattern. Differing selection modes can mislead teams into comparing unequal test sets.

Tag declaration example:

```java
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;

class CheckoutTest {
    @Test
    @Tag("smoke")
    void createsBasicOrder() {
    }

    @Test
    @Tag("integration")
    void persistsOrderAndPayment() {
    }
}
```

Gradle can configure tag selection:

```groovy
tasks.withType(Test).configureEach {
    useJUnitPlatform {
        includeTags("smoke")
    }
}
```

If both smoke and integration should run, configure include tags to match pipeline goals. Do not let default task filters diverge from IDE run configurations without documenting it. With Maven Surefire, tag filters can be configured via plugin properties/options compatible with your version; consult the documentation for your plugin version rather than assuming identical syntax across versions.

In reports, record the test selection expression and selected count. When a test "did not run", determine whether it was undiscovered, filtered out, skipped at runtime, or in an untriggered job.

## 12. Standardizing Working Directories and Test Resources

A frequent reason tests fail only in CI is reading files via relative paths. An IDE may set the working directory to the module root, CLI runs from the repository root, and CI runs in a different checkout directory.

Avoid:

```java
Path config = Paths.get("src/test/resources/test-config.json");
```

This path depends on the working directory. For resources packaged on the classpath, load via the class loader:

```java
try (InputStream input = getClass()
        .getResourceAsStream("/test-config.json")) {
    if (input == null) {
        throw new IllegalStateException("Missing test-config.json");
    }
    // Read resource from input stream
}
```

When tests need temporary files, use JUnit's `@TempDir` for an isolated, lifecycle-managed directory:

```java
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;
import java.nio.file.Path;

class ExportServiceTest {
    @TempDir
    Path tempDir;

    @Test
    void writesExportFile() {
        Path output = tempDir.resolve("orders.csv");
        // Call service and verify output
    }
}
```

Do not write test files into a fixed directory shared across tests or workers. If a file must persist after a test ends for debugging, copy it to an artifact directory via build/CI mechanisms.

## 13. Managing Environment Variables and System Properties

IDEs, terminals, and CI often inject environment settings differently. Distinguish:

- **Environment variable:** process-level environment setting, such as `APP_BASE_URL`.
- **System property:** JVM setting passed via `-Dname=value`.
- **JUnit configuration parameter:** JUnit Platform/Jupiter setting.
- **Application configuration:** configuration of the application under test.

Document each variable's name, data type, default value, and source. For mandatory settings like test endpoints or credentials, fail fast if missing rather than silently falling back to a production endpoint or unsafe default.

Example reading a system property:

```java
String baseUrl = System.getProperty("test.baseUrl");
if (baseUrl == null || baseUrl.isBlank()) {
    throw new IllegalStateException("Missing -Dtest.baseUrl");
}
```

Gradle can pass system properties to the test process:

```groovy
tasks.withType(Test).configureEach {
    systemProperty "test.baseUrl", System.getProperty("test.baseUrl", "http://localhost:8080")
}
```

If using a local default, ensure CI provides the proper endpoint and tests never accidentally point to production. Never print secrets or tokens into logs. IDE run configurations should use the exact same property names and environment-appropriate values.

With Maven Surefire, explicitly declare properties forwarded to the test JVM to avoid relying on plugin-version-specific user property forwarding behavior:

```xml
<configuration>
    <systemPropertyVariables>
        <test.baseUrl>${test.baseUrl}</test.baseUrl>
    </systemPropertyVariables>
</configuration>
```

Place this configuration inside the project's `maven-surefire-plugin` block. `test.baseUrl` can be supplied from the command line via `-Dtest.baseUrl=...` or via a controlled test profile. The build process and forked test JVM are separate processes; verify the property actually reaches the test process.

## 14. Standardizing Timezone, Locale, and Clock

Timezone, locale, and current wall-clock time can cause tests to behave differently between a developer laptop and a CI runner. For instance, a test may compare dates in the local machine's timezone while CI runs in UTC, or depend on the default locale causing formatted messages to differ.

Recommendations:

- Use `Instant` or timezone-aware timestamps for absolute points in time.
- Convert explicitly to the business `ZoneId` when checking regional calendar dates.
- Pass an explicit `Locale` when formatting/parsing data.
- Inject `Clock` into time-dependent logic so tests can pin deterministic timestamps.
- Avoid calling `LocalDate.now()` or `Instant.now()` directly across many places when tests need deterministic time.
- Record the test process's actual timezone/locale in the run manifest.

Example injecting a clock:

```java
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;

Clock fixedClock = Clock.fixed(
    Instant.parse("2026-12-11T00:00:00Z"),
    ZoneOffset.UTC
);
```

If business logic depends on local time, construct clocks with the business `ZoneId` and test date rollovers or daylight saving transitions where applicable. Never change system-wide timezone just to make a test pass without recording it.

## 15. Keeping Parallel Semantics Consistent

Parallel execution can fail tests that rely on static mutable state, shared database rows, fixed ports, shared files, or stateful singletons. An IDE may run classes sequentially while CI runs multiple classes/workers concurrently; that execution difference must be addressed.

JUnit Jupiter disables parallel execution by default. When enabled, configuration must reside in `junit-platform.properties` or shared build configuration—never enabled only inside an IDE.

Example intentional parallel configuration:

```properties
junit.jupiter.execution.parallel.enabled = true
junit.jupiter.execution.parallel.mode.default = concurrent
junit.jupiter.execution.parallel.mode.classes.default = same_thread
junit.jupiter.execution.parallel.config.strategy = fixed
junit.jupiter.execution.parallel.config.fixed.parallelism = 4
```

This is only a sample configuration. Check the semantics of your JUnit version and consider build-tool/CI concurrency levels; multiple parallel layers can multiply load across Gradle workers or CI jobs. Never crank up concurrency at every layer without calculating total load.

If a test must access a shared resource, `@ResourceLock` can declare the protected resource within JUnit Jupiter. However, resource locks only coordinate tests within the engine/process applying them; they do not lock databases or external resources across independent CI jobs. For external resources, use namespaces, locks, or isolation at the service layer.

## 16. Controlling Test Ordering and State

Tests must be independent of execution order unless explicitly verifying a clearly specified ordered workflow. Warning signs to fix:

- A test passes only when another test runs beforehand to create data.
- `@BeforeAll` or static fields hold mutable state shared across multiple tests.
- `@TestInstance(PER_CLASS)` retains fields mutated across methods without resetting.
- Teardown deletes resources created by a different test.
- Extensions or singleton caches retain state across classes.
- Test ordering is configured differently between IDE and build.

When order is required, use `@TestMethodOrder` with a clear rationale and ensure CI and IDE share that configuration. Even better, have each test prepare its own required state and verify an independent behavior.

Do not rely on arbitrary execution order or method names to manage state. When using random ordering to detect order dependencies, record the seed to reproduce failures.

## 17. Timeouts, Retries, and Failure Behavior

Timeouts can be configured in JUnit, build tools, or CI. If layers specify conflicting values, a test may pass in the IDE yet be killed in CI. Distinguish:

- Timeout of a single test method.
- Timeout of a forked test process.
- Timeout of a Gradle/Maven task.
- Timeout of a CI job/step.

Outer timeouts should be large enough to cover setup, tests, teardown, and artifact uploads; test-level timeouts should reflect the SLA of the operation under test. Allow reasonable headroom without inflating timeouts merely to mask deadlocks or infinite waits.

Retries can help with transient infrastructure glitches, but retrying assertion failures can hide flaky behavior. If retries are used, preserve outcomes of every attempt and surface them in reports. Never let an IDE run once while CI silently retries multiple times without visibility.

When tests fail, still publish reports, logs, and artifacts. Teardown failures must not silently mask original test exceptions; record both test errors and cleanup errors.

## 18. Standardizing Local and CI Run Commands

Establish a canonical command as the reference point. Gradle example:

```bash
# Run all tests per build configuration
./gradlew clean test

# Run a specific task/module
./gradlew :orders:test

# Run with standardized system properties
./gradlew test -Dtest.baseUrl=http://localhost:8080
```

Maven example:

```bash
# Run tests via Maven Wrapper
./mvnw clean test

# Run one module in a multi-module project
./mvnw -pl orders -am test

# Pass system property to tests
./mvnw test -Dtest.baseUrl=http://localhost:8080
```

Module names and endpoints are examples. On Windows, use `gradlew.bat` or `mvnw.cmd`; on Unix-like systems, use the corresponding shell scripts. Canonical commands should be documented in the repository's README or developer guide.

When reproducing a CI failure, take the exact command line, commit, JDK, environment, and test selection from CI logs and run under identical conditions locally. Do not simply click Run on one method in the IDE and conclude the bug disappeared.

## 19. Configuring the IDE to Mirror Project Builds

IDEs can usually run tests via their own runner or delegate to Gradle/Maven. For projects using a build tool, prefer syncing the project from the wrapper and delegating test execution to the build tool runner when verifying exact parity with CI.

Check in the IDE:

- Project SDK and language level match the toolchain.
- Gradle JVM or Maven JDK matches the target version.
- The project is imported from the right build files and wrapper.
- Appropriate test runner is chosen; delegate build/run actions to Gradle/Maven when needed.
- Run configurations have no undocumented custom VM options, environment variables, working directories, or test filters.
- Module classpaths and test resources match the build.
- The IDE's JUnit plugin is not the sole source providing engines or extensions.

The IDE's native runner remains handy for running one method quickly or debugging. When results diverge from CLI, re-run via the build tool inside the IDE or terminal to tell whether the discrepancy comes from the runner or test code. Commit shared Run/Debug configurations to the repository only if they contain no secrets or personal paths.

## 20. Configuring CI to Reproduce Identical Semantics

CI must use the same wrapper, toolchain, test configuration, and dependency locks as local runs. Reference pipeline:

```yaml
steps:
  - name: Checkout
    uses: actions/checkout@v4

  - name: Set up JDK
    uses: actions/setup-java@v4
    with:
      distribution: temurin
      java-version: '21'

  - name: Run JUnit tests
    run: ./gradlew --no-daemon clean test

  - name: Upload test reports
    if: always()
    uses: actions/upload-artifact@v4
    with:
      name: junit-test-reports
      path: '**/build/test-results/test/**'
```

This example uses GitHub Actions syntax; action versions, JDK, and artifact paths must match repository policies. On other CI systems, apply the same principles: check out the exact commit, install the right JDK, invoke the wrapper, run the standard task, and upload reports even when tests fail.

When using service containers such as databases, record image version/digest, health checks, port mappings, and readiness. Do not let CI seed data or enable feature flags differently from local without capturing it in the manifest. Pull secrets from a secret store and never print them to logs.

## 21. Reports and Manifests for Comparing IDE, CLI, and CI

When discrepancies arise, compile a minimum comparison table:

| Attribute | IDE | CLI | CI |
|---|---|---|---|
| Commit SHA | | | |
| Build/test JDK | | | |
| Gradle/Maven wrapper | | | |
| JUnit Platform/Jupiter/engine | | | |
| Test command/runner | | | |
| Working directory | | | |
| Active profiles/tags/filters | | | |
| System properties/environment | | | |
| Timezone/locale | | | |
| Parallelism/worker count | | | |
| Discovered/selected/executed | | | |
| Pass/fail/skip/aborted | | | |
| Report/artifact location | | | |

Manifests can be stored as JSON or plain text and linked to a run ID. Never store secrets or sensitive values; record variable names, sources, and configured status where needed.

Outcomes should distinguish:

- Tests not discovered.
- Tests discovered but filtered/deselected.
- Tests skipped/aborted at runtime.
- Tests failing in setup, test body, or teardown.
- Tests passing after retry.
- Tests not run because the task/job was skipped or cancelled.

Compare pass rates only when denominators and test sets are equivalent. If the IDE ran one method while CI ran the entire suite, the two rates cannot be compared directly.

## 22. Investigation Process When IDE, CLI, and CI Diverge

Investigate sequentially to isolate the cause quickly:

1. Confirm the same commit and test ID.
2. Compare JDKs of the build process and test process.
3. Verify build wrapper, dependency resolution, and JUnit engines.
4. Compare discovery/selection, tags, filters, and source sets.
5. Check working directory, classpath, and test resources.
6. Compare system properties, environment, profiles, timezone, and locale.
7. Check lifecycle config, extensions, and test instance lifecycle.
8. Compare parallelism, fork counts, workers, and shared resources.
9. Compare supporting services, datasets, database snapshots, and feature flags.
10. Re-run using the exact CI command on the same commit and save artifacts.

Change only one factor at a time. Changing JDK, dependencies, timezone, and worker count all at once leaves you unsure which factor fixed the issue.

## 23. Quick Diagnostic Table

| Symptom | Possible cause | First check |
|---|---|---|
| IDE finds test, CLI does not | Different naming pattern, source set, or engine | Test task, test classpath, JUnit engine, and discovery report |
| IDE passes, CLI fails | Different runner, working directory, JDK, or JVM args | Run from IDE via Gradle/Maven; compare manifests |
| CLI passes, CI fails | JDK/image, environment, service readiness, or secrets | CI logs, JDK/toolchain, service health, and environment variables |
| `@BeforeAll` behaves differently | Test instance lifecycle or method signature/config | `@TestInstance`, Jupiter version, and lifecycle properties |
| Parameter injection fails | Missing or unloaded extension/resolver | Extension registration and test runtime dependencies |
| Test fails only when running the suite | Shared mutable state, order dependency, or parallelism | Run standalone, random order, and parallel with resource logs |
| Test not found in a module | Multi-module build or task not invoked | Wrapper command, module inclusion, and CI matrix |
| Resource file not found | Different working directory or file absent from classpath | Use classpath resources and inspect artifacts |
| Date/time mismatch | Timezone, locale, or system clock | Manifest timezone/locale and injected `Clock` |
| CI report missing tests | Reporter, merge, or artifact upload error | Raw JUnit XML, task output, and upload conditions |
| Test passes after retry | Flaky behavior or transient dependency | Preserve individual attempts and classify root cause |

## 24. Checklist for Maintaining Consistent Behavior

### Toolchain and Dependencies

- [ ] Project uses a committed Gradle/Maven Wrapper.
- [ ] Build and test JDKs are explicitly declared and recorded.
- [ ] JUnit Platform, Jupiter, and engine versions are managed centrally.
- [ ] Dependencies are locked or resolved under reproducible configurations.
- [ ] IDEs import build projects accurately and use matching toolchains.

### Discovery and Lifecycle

- [ ] Test naming, source sets, tags/filters, and engines match.
- [ ] `junit-platform.properties` resides on the test runtime classpath.
- [ ] `@TestInstance` lifecycle and extensions are declared explicitly.
- [ ] No unintended order dependencies or shared mutable state.
- [ ] Parallel execution and resource locks are configured intentionally.

### Environment and Execution

- [ ] Working directories and resource loading do not depend on personal machines.
- [ ] Environment variables and system properties have explicit contracts.
- [ ] Timezone, locale, and clocks are controlled.
- [ ] Timeouts, retries, and worker counts are recorded.
- [ ] Databases/services/data fixtures are equivalent across environments.

### CI and Evidence

- [ ] CI uses the repository's wrapper and standard commands.
- [ ] Reports are generated and uploaded even when tests fail.
- [ ] Manifests record commit, JDK, dependencies, config, and test selection.
- [ ] Outcomes distinguish discovered, selected, executed, skipped, and failed.
- [ ] CI failures can be reproduced with the same command and conditions locally.

## Conclusion

Keeping JUnit behavior consistent across IDE, command line, and CI requires a shared project configuration, explicitly versioned toolchains and dependencies, unified discovery/filtering, explicit lifecycles and extensions, and reproducible test environments. When discrepancies appear, compare manifests and test IDs before editing tests, then systematically verify JDK, engine, working directory, properties, timezone, parallelism, and supporting services. Build wrappers, standard commands, complete reports, and commit-linked evidence turn "works on my machine" failures into reproducible, analyzable, and fixable issues.
