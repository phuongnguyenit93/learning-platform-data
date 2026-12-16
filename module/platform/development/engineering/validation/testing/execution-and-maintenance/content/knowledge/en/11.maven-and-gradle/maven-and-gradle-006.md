# Managing Classpath, Test Engines, and Runtime Dependencies

A test can compile successfully yet fail to run, fail to be discovered by JUnit, or fail immediately during initialization due to missing runtime libraries. These failures usually stem from how Maven or Gradle builds classpaths, how JUnit Platform discovers test engines, and how dependency versions are resolved. For reliable test execution, teams must understand which components are needed at compile time versus runtime and how build plugins launch tests.

In test suite operations, the classpath and runtime dependencies are part of the run configuration. They directly affect test discovery, compatibility between JUnit APIs and engines, integration test execution, and discrepancies between IDEs and CI. This article explains how to manage these layers in Maven and Gradle, diagnose missing test discovery, and keep execution environments reproducible.

## 1. Distinguishing Compile Classpath and Runtime Classpath

A classpath is the list of directories and libraries that the compiler or JVM uses to locate classes and resources. In a Java project with tests, distinguish at least these scopes:

| Scope | Typical Contents | Purpose |
|---|---|---|
| Main compile classpath | Application source code and dependencies needed to compile main code. | Compile `src/main/java`. |
| Main runtime classpath | Compiled classes and dependencies needed when running the application. | Run the application outside test environments. |
| Test compile classpath | Main outputs, test sources, and API libraries needed to compile tests. | Compile `src/test/java`, e.g., resolving `@Test` and assertion APIs. |
| Test runtime classpath | Main outputs, test outputs, and libraries needed when executing tests. | Run tests, load test engines, extensions, and runtime dependencies. |
| Build plugin runtime | Separate libraries needed by Maven plugins or Gradle plugins to perform build tasks. | Orchestrate tests, compilers, reports, and JUnit Platform integration. |

A library may be needed across multiple scopes, yet its role differs. For example, `junit-jupiter-api` is needed when compiling tests that use annotations and assertions; `junit-jupiter-engine` is needed when JUnit Platform executes Jupiter tests. Having the test engine on the test runtime classpath does not automatically put the API on the test compile classpath if dependencies are misdeclared.

### 1.1. API, Engine, and Launcher Are Separate Components

JUnit 5 uses JUnit Platform as the foundation for discovering and running tests. Key components include:

| Component | Role | When Needed |
|---|---|---|
| `junit-jupiter-api` | Annotations, assertions, and extension interfaces used in test sources. | Test compile classpath. |
| `junit-jupiter-engine` | Engine executing tests written with JUnit Jupiter. | Test runtime classpath. |
| `junit-jupiter-params` | Support for `@ParameterizedTest` and argument sources. | When tests use parameterized tests; usually included via aggregate dependency `junit-jupiter`. |
| `junit-platform-engine` | Shared API for a test engine to integrate with JUnit Platform. | Runtime of the corresponding engine. |
| `junit-platform-launcher` | API and mechanism to launch tests through JUnit Platform Launcher. | When build tools, IDEs, or other tools use the Launcher API; manage versions aligned with Platform. |
| `junit-vintage-engine` | Allows JUnit Platform to run legacy JUnit 3/4 tests. | When a project still has compatible JUnit 4 or JUnit 3 tests to run via Platform. |

`junit-jupiter` is the aggregate dependency commonly used for Jupiter tests; it brings required Jupiter modules into the dependency graph. When declaring modules individually, ensure the API is on the compile classpath and the engine is on the runtime classpath.

Do not confuse a test engine with Maven Surefire or the Gradle `Test` task. Build tool plugins/tasks orchestrate the test process; engines understand specific test models and execute discovered tests. JUnit Platform connects engines with the discovery/launcher mechanism.

## 2. How Does Test Discovery Work?

A test method executes only when several conditions hold simultaneously:

1. Test sources compile successfully.
2. Test classes reside in the output/classpath scanned by the build tool.
3. Class names and include/exclude settings match the build tool's filters.
4. The corresponding test engine is on the test runtime classpath and is discovered.
5. The engine recognizes the annotations or test structure inside the class.
6. No tag filters, method filters, or environment conditions exclude the test from the run.

For example, a class with JUnit Jupiter's `@Test` that only has `junit-jupiter-api` without `junit-jupiter-engine` compiles successfully but has no engine to run it. Conversely, if the engine is present without the API on the test compile classpath, sources using `@Test` fail to compile.

### 2.1. Engine Discovery Mechanism

JUnit Platform locates `TestEngine` implementations on the runtime path using Java's service loading mechanism. Engines are packaged so Platform can discover and register them. At runtime, Platform asks engines to discover tests matching the provided selectors and filters.

Therefore, adding only the API library is not enough. Verify that the engine actually resides on `testRuntimeClasspath` or the test classpath used by Maven Surefire/Failsafe. When multiple engines are present, such as Jupiter and Vintage, both can discover tests belonging to their respective scopes.

### 2.2. Distinguishing Compile Errors from Discovery Errors

| Symptom | Likely Failing Layer | First Check |
|---|---|---|
| Cannot compile `@Test` or assertions | Test compile classpath lacks JUnit API or has wrong version. | Check test compile dependencies and dependency tree. |
| Tests compile cleanly, zero tests run | Missing engine, wrong provider, class name mismatch, or filter excludes tests. | Check test runtime classpath, runner config, and test naming. |
| Tests discovered, fail with `NoClassDefFoundError` | Runtime missing class or transitive dependency. | Inspect test runtime dependency graph and classloader. |
| `NoSuchMethodError` or `NoSuchFieldError` | Incompatible versions across JUnit/Platform modules. | Look for multiple versions of API, engine, commons, or launcher in dependency graph. |
| JUnit 4 tests do not run via Platform | Missing Vintage engine or tests use legacy runner/config. | Check JUnit 4 dependency and `junit-vintage-engine`. |
| Runs in IDE, fails in Maven/Gradle | IDE and build tool have different runtime classpaths, engines, or filters. | Compare dependencies, plugin/task configs, and run commands. |

## 3. Managing JUnit Dependencies with Aligned Versions

JUnit Jupiter and JUnit Platform modules are released with coupled version compatibility. If a project declares different versions per module, failures may surface only when an engine loads or an extension is invoked.

### 3.1. Using the JUnit BOM to Align Versions

The JUnit BOM manages versions of JUnit modules. Maven can import the BOM under `dependencyManagement`; Gradle can consume the BOM as a `platform`. Module dependencies then omit repeated version declarations.

Principles:

- Choose a project-supported JUnit version and manage it centrally.
- Align Jupiter API, engine, params, Vintage, and Platform artifacts to the corresponding BOM.
- Do not individually override `junit-platform-engine`, `junit-platform-commons`, or launcher to different versions without verifying compatibility.
- Upgrade JUnit and build plugins in a controlled manner, then run representative test suites in CI.

Versions formatted like `5.x.y` in examples below are placeholders; replace them with specific versions approved by the project. Never commit placeholders into active build files.

### 3.2. Avoiding Duplicate Declarations and Legacy Dependencies

There is no need to declare both the aggregate `junit-jupiter` and every individual Jupiter module without a specific reason. Avoid adding legacy providers or experimental dependencies just to force test discovery to work without identifying the root cause.

If a conflicting transitive dependency must be excluded, use targeted exclusions and document the reason. After excluding, verify the classpath still contains the required API, engine, and Platform modules.

## 4. Configuring Maven for JUnit Jupiter

Maven manages project dependencies under `dependencies`, while test execution plugins are configured under `build/plugins` or `pluginManagement`. JUnit dependencies and Maven Surefire have distinct roles: dependencies provide APIs/engines for tests; plugins orchestrate test execution.

### 4.1. Declaring the BOM and Test Dependencies

Example `pom.xml` structure:

```xml
<properties>
    <junit.version>5.x.y</junit.version>
    <maven.surefire.version>3.x.y</maven.surefire.version>
    <maven.failsafe.version>3.x.y</maven.failsafe.version>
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
```

The `scope` is `test` because JUnit is only needed for test code. This dependency is present on both the test compile and test runtime classpaths, without becoming a runtime dependency of the packaged application for deployment.

If a project prefers declaring API and engine separately, it can use `junit-jupiter-api` with `scope=test` and `junit-jupiter-engine` with `scope=test`. Ensure both are managed by the same BOM. For most new Jupiter projects, the aggregate dependency is easier to maintain.

### 4.2. Configuring the Maven Surefire Plugin

Surefire runs unit tests in the Maven lifecycle, normally in the `test` phase. Pin the plugin version in the build so local runs and CI do not depend on an implicitly resolved default version.

```xml
<build>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-surefire-plugin</artifactId>
            <version>${maven.surefire.version}</version>
        </plugin>
    </plugins>
</build>
```

With modern Surefire versions that support JUnit Platform, the plugin uses the Platform provider automatically when a matching engine appears on the test classpath. Avoid mechanically adding legacy `junit-platform-surefire-provider`; check your Surefire version and dependency graph first.

### 4.3. Running Unit Tests and Selecting Specific Tests

```bash
# Run unit tests via the test phase
mvn test

# Run a test class by name
mvn -Dtest=PaymentServiceTest test

# Run a single method if the provider and plugin version support this syntax
mvn -Dtest=PaymentServiceTest#createsPayment test
```

Surefire applies include/exclude rules to select test classes. Class names not matching default patterns, excluded packages, or filter settings can prevent a class from running even when the engine is present.

### 4.4. Using Failsafe for Integration Tests

Maven Failsafe is designed to run integration tests in the `integration-test` and `verify` phases. Basic configuration:

```xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-failsafe-plugin</artifactId>
    <version>${maven.failsafe.version}</version>
    <executions>
        <execution>
            <goals>
                <goal>integration-test</goal>
                <goal>verify</goal>
            </goals>
        </execution>
    </executions>
</plugin>
```

Failsafe uses default naming conventions such as `IT*.java`, `*IT.java`, and `*ITCase.java` to pick up integration tests; includes/excludes can be customized per project conventions. Both Surefire and Failsafe can use JUnit Platform when dependencies and plugins are configured compatibly.

Run integration tests with:

```bash
mvn verify
```

Do not invoke `mvn integration-test` as the final pipeline command. The `verify` phase runs post-integration steps, including verifying results and teardown bound to the corresponding phases. Running `verify` ensures Maven completes the integration lifecycle in the proper sequence.

## 5. Configuring Gradle for JUnit Jupiter

Gradle separates dependencies by configuration. For the default `test` source set, key configurations include `testImplementation`, `testCompileOnly`, `testRuntimeOnly`, and `testAnnotationProcessor`.

### 5.1. Declaring Dependencies and Enabling JUnit Platform

Example with Gradle Kotlin DSL (`build.gradle.kts`):

```kotlin
val junitVersion = "5.x.y" // Replace with project-approved version

dependencies {
    testImplementation(platform("org.junit:junit-bom:$junitVersion"))
    testImplementation("org.junit.jupiter:junit-jupiter")
    testRuntimeOnly("org.junit.platform:junit-platform-launcher")
}

tasks.test {
    useJUnitPlatform()
}
```

With Groovy DSL (`build.gradle`):

```groovy
def junitVersion = '5.x.y' // Replace with project-approved version

dependencies {
    testImplementation platform("org.junit:junit-bom:$junitVersion")
    testImplementation 'org.junit.jupiter:junit-jupiter'
    testRuntimeOnly 'org.junit.platform:junit-platform-launcher'
}

test {
    useJUnitPlatform()
}
```

`useJUnitPlatform()` configures the Gradle `Test` task to use JUnit Platform for discovery and execution. It does not automatically add Jupiter engine if the dependency graph lacks an engine. The aggregate `junit-jupiter` dependency pulls in the required API and engine; `junit-platform-launcher` supplies the Launcher API for tooling that uses the launcher. Keep Platform/Jupiter modules aligned via the BOM.

### 5.2. Declaring API and Engine Separately

If a project does not use the aggregate dependency, roles can be declared explicitly:

```kotlin
dependencies {
    testImplementation(platform("org.junit:junit-bom:$junitVersion"))
    testImplementation("org.junit.jupiter:junit-jupiter-api")
    testRuntimeOnly("org.junit.jupiter:junit-jupiter-engine")
    testRuntimeOnly("org.junit.platform:junit-platform-launcher")
}
```

The API goes on the test compile classpath; the engine goes on the test runtime classpath. This makes boundaries more visible, though remember to add `junit-jupiter-params` if tests use parameterized tests without the aggregate dependency.

### 5.3. Running Tests and Inspecting the Dependency Graph

```bash
# Run default test task
./gradlew test

# Run a specific class
./gradlew test --tests 'com.example.PaymentServiceTest'

# Inspect test runtime dependencies
./gradlew dependencies --configuration testRuntimeClasspath

# Trace the version source of a dependency
./gradlew dependencyInsight \
  --dependency junit-platform-engine \
  --configuration testRuntimeClasspath
```

In a multi-project build, run the task for the target module, e.g., `./gradlew :payments:test`. Each module can have its own test source sets and dependency configurations; dependencies declared at the root do not necessarily appear in every module unless applied via convention plugins or shared configuration.

## 6. Running JUnit 4 and JUnit Jupiter Together

A project may be migrating incrementally from JUnit 4 to JUnit Jupiter. JUnit Platform can run both models via their respective engines:

- Jupiter engine for tests using `org.junit.jupiter.api.Test`.
- Vintage engine for compatible JUnit 3/4 tests.

Example with Maven, adding JUnit 4 and the Vintage engine alongside the BOM:

```xml
<dependency>
    <groupId>junit</groupId>
    <artifactId>junit</artifactId>
    <version>4.13.2</version>
    <scope>test</scope>
</dependency>
<dependency>
    <groupId>org.junit.vintage</groupId>
    <artifactId>junit-vintage-engine</artifactId>
    <scope>test</scope>
</dependency>
```

In Gradle, use `testImplementation("junit:junit:4.13.2")` and `testRuntimeOnly("org.junit.vintage:junit-vintage-engine")`, keeping the Vintage engine in the version family managed by the JUnit BOM.

Do not add Vintage if the project no longer has JUnit 4/3 tests. Each additional engine widens the discovery surface and can cause a test to be executed by an unexpected engine if sources mix annotations or runners inconsistently.

During migration:

1. Identify which test classes use JUnit 4 and which use Jupiter.
2. Keep the JUnit 4 dependency strictly in test scope/configuration.
3. Include the Vintage engine while legacy tests still exist.
4. Run and count tests by engine to track migration coverage.
5. Remove Vintage once the last JUnit 4 test is migrated or removed.

## 7. Distinguishing Project Dependencies from Build Plugin Dependencies

Maven plugins have their own classloaders and dependencies. Project `dependencies` are not the general mechanism for supplying internal libraries to the Surefire plugin; similarly, declaring a plugin under `build/plugins` does not automatically place the JUnit API on the test source compile classpath.

| Need | Where to Configure |
|---|---|
| Test sources using `@Test`, assertions, and extension APIs | Project test dependencies (`scope=test` in Maven, `testImplementation` in Gradle). |
| JUnit engine executing tests | Test runtime dependencies (`scope=test`, `testRuntimeOnly`, or aggregate dependency). |
| Maven Surefire/Failsafe or Gradle `Test` task | Build plugin/task configuration. |
| Library solely for a build plugin itself | Build tool plugin dependencies/configuration, per plugin documentation. |
| Annotation processor active only when compiling tests | Corresponding test annotation processor configuration. |

Do not add JUnit APIs to the application's runtime dependencies just to make tests run. Likewise, do not add plugin-only libraries to the project runtime when application code does not use them.

## 8. Managing Dependencies in Multi-Module Projects

In a multi-module build, a test module may resolve a different set of dependencies than an application module. If each module declares its own JUnit version, one module can pass while another hits engine or launcher errors.

### 8.1. Maven Multi-Module

Place JUnit and plugin versions in the parent `dependencyManagement`/`pluginManagement`, then let child modules declare needed dependencies without repeating versions. Note that `pluginManagement` only defines default plugin configuration; if a plugin is not bound to the lifecycle or declared where needed, listing it in `pluginManagement` alone does not mean the plugin will execute as intended.

### 8.2. Gradle Multi-Project

Use version catalogs, convention plugins, or shared dependency configuration so modules share the same baseline. Do not assume every subproject automatically receives `useJUnitPlatform()` just because the root project configured its `test` task; inspect plugins and tasks on each subproject.

### 8.3. Checking the Module That Actually Runs

When a module fails to discover tests, run commands against that exact module and inspect its configuration:

```bash
# Maven: build a module and its required dependencies
mvn -pl payments -am test

# Gradle: run tests of the specific subproject
./gradlew :payments:test
```

Inspect the dependency graph and test runtime classpath of that specific module. Avoid changing root dependencies based solely on results from another module.

## 9. Classpath and Java Module Path

Most Java test projects run on the traditional classpath. Projects using the Java Platform Module System (JPMS) may run tests on the module path or combine module path and classpath depending on compiler and build plugin behavior.

When enabling the module path, verify:

- Module descriptors declare appropriate `requires` clauses for APIs used by tests.
- Test modules and engines are placed appropriately per build tool configuration.
- Packages needing reflection are opened appropriately if the framework requires access.
- There are no split packages or module name collisions.
- Maven Surefire/Failsafe or the Gradle `Test` task is configured properly for a modular test runtime.

Do not enable the module path simply to troubleshoot missing-class errors. First verify whether dependencies exist on the classpath; switching to the module path changes classloading semantics and requires separate verification.

## 10. Diagnosing Dependencies and Test Engines

### 10.1. Maven Dependency Tree

```bash
# View dependencies in the test scope
mvn dependency:tree -Dscope=test

# Inspect specific JUnit dependencies
mvn dependency:tree -Dscope=test -Dincludes=org.junit.jupiter:*,org.junit.platform:*

# View effective POM after inheritance and active profiles
mvn help:effective-pom
```

Look for signs such as:

- `junit-jupiter-api` is present without `junit-jupiter-engine`.
- Multiple versions of `junit-platform-engine`, `junit-platform-commons`, or Jupiter modules exist.
- A dependency was unexpectedly excluded.
- Wrong scope, such as JUnit living only inside an inactive profile.
- Child modules not inheriting dependencies or plugins as expected.

### 10.2. Gradle Dependency Insight

```bash
# View all test runtime dependencies
./gradlew dependencies --configuration testRuntimeClasspath

# View the resolved version and who requested it
./gradlew dependencyInsight \
  --dependency junit-jupiter-engine \
  --configuration testRuntimeClasspath

# Inspect the resolved launcher
./gradlew dependencyInsight \
  --dependency junit-platform-launcher \
  --configuration testRuntimeClasspath
```

Gradle resolves versions using conflict resolution, constraints, platforms, or resolution rules. The selected version is not necessarily the one requested directly by a single dependency. Use `dependencyInsight` to trace which component requested that version.

### 10.3. Inspecting Execution Logs

If the dependency graph is sound yet tests still do not run, inspect Surefire/Failsafe or Gradle `Test` task logs to determine:

- Which provider/Platform was used.
- Which test classes were scanned and which were filtered out.
- Which engines were discovered.
- Which tests were skipped due to tags, conditions, or assumptions.
- At which step a classloader or runtime exception occurred.

Enable debug logging (`mvn -X`, Gradle `--debug`) only when needed. Debug logs can be huge and may contain paths, configuration variables, or internal details; review them before sharing.

## 11. Common Errors and Remedies

| Symptom | Common Cause | Remedy |
|---|---|---|
| `package org.junit.jupiter.api does not exist` | Missing API on test compile classpath or wrong dependency scope/profile. | Add `junit-jupiter` or API dependency in test scope/configuration; check profiles and modules. |
| `No tests were found` | Missing engine, wrong filter, class name mismatch, or tests lack engine-recognized annotations. | Check runtime engine, includes/excludes, test source set, and discovery logs. |
| JUnit 4 tests do not run on Platform | Missing Vintage engine. | Add Vintage during transition or keep the appropriate runner. |
| `NoClassDefFoundError` | Runtime dependency missing or excluded from classpath. | Check `testRuntimeClasspath`/Maven test dependency tree. |
| `NoSuchMethodError` | Mismatched API and implementation versions or incompatible extension. | Align via BOM/platform; check resolved versions. |
| `ClassNotFoundException` only in CI | CI runtime classpath or profile differs from local. | Compare dependency graphs, JDKs, plugin versions, and build variables. |
| Surefire ignores tests | Plugin too old, wrong provider, or include pattern excludes tests. | Pin compatible Surefire version and check provider/discovery logs. |
| `mvn test` skips integration tests | Integration tests are bound to Failsafe in later phases. | Run `mvn verify` and verify Failsafe execution. |
| Gradle `test` task runs without finding Jupiter tests | `useJUnitPlatform()` not enabled or engine missing. | Configure `useJUnitPlatform()` and runtime dependencies. |
| Tests run twice | Two engines or two tasks select the same test, or overlapping include configs. | Check engines, Surefire/Failsafe, Gradle tasks, and test filters. |
| Passes in IDE, fails on command line | IDE supplies its own runner/launcher or different classpath. | Run via Maven/Gradle wrapper and align runtime configuration. |

Do not add random dependencies via trial and error until tests run. First classify whether the failure belongs to compilation, discovery, engine, class loading, filtering, or test execution; then fix the corresponding configuration layer.

## 12. Keeping Results Reproducible Between Developer Machines and CI

A test run can behave differently across IDEs, developer machines, and CI runners when JDKs, build tools, plugins, or dependency graphs diverge.

### 12.1. Pin Tool Versions

- Use Maven Wrapper (`mvnw`) or Gradle Wrapper (`gradlew`) to standardize build tool versions.
- Pin Maven Surefire/Failsafe plugin versions.
- Lock JUnit versions using a BOM or version catalog.
- Use project-supported JDKs and record actual versions in the pipeline.
- Avoid dynamic versions like `latest.release` for critical test dependencies.

### 12.2. Record Test Runtime Metadata

Every test run should record non-sensitive metadata:

- JDK vendor/version.
- Maven/Gradle wrapper version.
- Surefire/Failsafe or Gradle plugin/task configuration revision.
- Resolved JUnit Jupiter, Platform, and Vintage versions.
- Module/subproject and test filters.
- Active test engines and discovery summary.
- Commit SHA and build artifact ID.

Do not dump full environments or secrets into logs. Store only approved fields needed to explain execution conditions.

### 12.3. Verification After Upgrades

When upgrading JDK, Maven/Gradle, JUnit, or plugins:

1. Review release notes and compatibility requirements of involved components.
2. Inspect the dependency graph and resolved versions.
3. Run a representative Jupiter test and a JUnit 4 test if Vintage remains active.
4. Run both unit tests and integration tests through their proper lifecycles.
5. Compare discovered test counts, skipped counts, and failure reports against baseline.
6. Verify local wrappers and CI use identical configuration.

If discovered test counts change, determine the cause before accepting a green build. A passing pipeline that drops tests due to a misconfigured engine or filter remains untrustworthy.

## 13. Example Workflow: Diagnosing a Test That Fails to Run

Suppose `PaymentServiceTest` compiles cleanly in Gradle, yet `./gradlew test --tests 'com.example.PaymentServiceTest'` reports no tests found.

Proceed in order:

1. Confirm the class resides in `src/test/java` or the test source set used by the task.
2. Confirm the method uses `org.junit.jupiter.api.Test`, not an accidentally imported annotation from another framework.
3. Inspect `testRuntimeClasspath` and confirm `junit-jupiter-engine` is present.
4. Confirm the `test` task calls `useJUnitPlatform()`.
5. Run `dependencyInsight` to inspect resolved engine, launcher, and Platform versions.
6. Check `--info` logs for test filters and engine discovery.
7. Run tests through the Gradle wrapper locally and in CI to compare the same execution path.

If the class uses JUnit 4, confirm the Vintage engine is present. If the test is selected via Failsafe, do not use Surefire's `mvn test` command to conclude integration tests are missing; run `mvn verify` and check Failsafe naming conventions.

## 14. Maven/Gradle Test Runtime Review Checklist

### Dependencies and Classpath

- [ ] Test compile classpath contains APIs used by test sources.
- [ ] Test runtime classpath contains the proper engine for the test framework.
- [ ] Launcher is present when tooling requires the Launcher API.
- [ ] JUnit Jupiter, Platform, Vintage, and launcher versions are managed synchronously.
- [ ] Test dependencies do not leak into the application's runtime package.
- [ ] Exclusions and dependency overrides are justified and re-verified.

### Maven

- [ ] JUnit dependencies use `test` scope.
- [ ] Surefire plugin version is pinned and configured compatibly with JUnit Platform.
- [ ] Integration tests use Failsafe with `integration-test` and `verify` goals.
- [ ] Test naming/includes/excludes follow conventions.
- [ ] Parent POM, profiles, and child modules yield the intended dependency/plugin configuration.

### Gradle

- [ ] `Test` tasks call `useJUnitPlatform()` when using JUnit Platform.
- [ ] API and engine are in the proper `testImplementation`/`testRuntimeOnly` configurations.
- [ ] `testRuntimeClasspath` is inspected when discovery or class loading fails.
- [ ] Multi-project subprojects apply appropriate plugins and test configurations.
- [ ] Version catalogs/platforms do not cause version skew across modules.

### CI and Traceability

- [ ] Maven/Gradle Wrapper and JDK versions are pinned.
- [ ] CI uses the same build commands and profiles as project documentation.
- [ ] Logs capture discovery summaries, engine/versions, and required test counts.
- [ ] Post-upgrade checks exist for dependency/plugin updates.
- [ ] No tests are silently dropped due to filters or missing engines.

## 15. Maintaining Classpaths and Engines Across the Test Suite Lifecycle

Classpaths and runtime dependencies should be treated as part of test infrastructure. When adding new test frameworks, extensions, reporting plugins, or engines, review compile dependencies, runtime dependencies, and plugin configurations together. When retiring an old framework, remove its engine and re-verify discovered test counts.

Monitor warning signs such as unexpected drops in test counts, tests discovered by unintended engines, multiple versions appearing in the dependency graph, or CI-only failures. Record configurations and versions used so runs can be compared across time.

Both Maven and Gradle run JUnit Jupiter reliably when project dependencies, test engines, and build runners are configured in their respective roles. Separating compile classpath from runtime classpath, aligning versions via BOM/platform, and inspecting discovery layer by layer enables teams to locate root causes quickly when tests fail to run while keeping CI/CD results reproducible.
