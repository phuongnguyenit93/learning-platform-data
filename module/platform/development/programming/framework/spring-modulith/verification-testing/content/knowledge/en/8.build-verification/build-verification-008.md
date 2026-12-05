# Ensuring Structural Tests Are Automatically Discovered

> **Chapter:** Build Verification  
> **Learning Module:** `SPRING_MODULITH_VERIFICATION_TESTING` — verifying architectural boundaries of a Spring Modulith application with `ApplicationModules` and inter-module dependency rules; coordinating with `@ApplicationModuleTest`, event, database, and integration testing, and CI quality gates.

## 1. Problem: Green Build Yet No Architectural Verification Test Actually Ran

A development team creates `ModuleArchitectureTest` to invoke `ApplicationModules.verify()`. In CI, however, Maven reports `BUILD SUCCESS` even though a class in `orders` just referenced `inventory.internal.StockJpaRepository` directly.

There are at least **two very different possibilities** to investigate:

1. **JUnit did not discover or execute `ModuleArchitectureTest`**: class name does not match conventions, missing test engine, filter excludes the test, wrong source set, or test task skipped.
2. **JUnit ran the test, yet Spring Modulith failed to discover the right application modules**: the root class passed to `ApplicationModules.of(...)` sits in the wrong package, scan scope omits modules, or the project's module declaration mechanism differs from assumptions.

Therefore, a reliable architectural verification gate must answer two independent questions: **“Did the test actually execute?”** and **“Did the test inspect the right set of modules?”**.

After this lesson, you will be able to:

- Explain the test discovery chain from build tool to JUnit Platform/Jupiter and Spring Modulith's module discovery chain.
- Place, name, and configure `ModuleArchitectureTest` so Maven Surefire or Gradle's `Test` task discovers it automatically.
- Inspect `@Test`, JUnit Jupiter TestEngine, tags/filters, classpath, multi-project setups, and `@Disabled` status.
- Use test reports and an intentional architectural violation experiment to prove `verify()` actually executes.
- Set up a CI quality gate preventing false greens without skipping unit, module, event, database, and integration tests.

## 2. Two Layers of “Discovery” to Control

```mermaid
flowchart TD
    SRC["Code + test source"] --> C["Compile main and test code"]
    C --> B["Maven Surefire / Gradle Test"]
    B --> J{"Did JUnit Platform discover @Test?"}
    J -->|"No"| Z["0 tests or test skipped: result unreliable"]
    J -->|"Yes"| T["Execute ModuleArchitectureTest"]
    T --> M{"Did ApplicationModules.of(...) see the right modules?"}
    M -->|"No / incomplete"| W["verify() may PASS due to incomplete scan"]
    M -->|"Yes"| V["ApplicationModules.verify()"]
    V -->|"Violation"| F["JUnit FAIL → build/CI FAIL"]
    V -->|"Valid"| P["JUnit PASS → proceed to behavioral tests"]
```

| Layer | Who Performs It? | Minimum Evidence |
| --- | --- | --- |
| **Test discovery** | JUnit Platform, Jupiter TestEngine, Maven Surefire, or Gradle `Test` | Report includes `ModuleArchitectureTest`, executed test count > 0, and not skipped |
| **Application module discovery** | Spring Modulith `ApplicationModules.of(...)` | Protected modules actually appear in the model built from the root class; sample violation is caught by `verify()` |
| **Policy enforcement** | `ApplicationModules.verify()` inside `@Test` method | When an invalid dependency is introduced, test FAILS; after fixing boundaries, test PASSES |
| **Merge protection** | Maven/Gradle, CI, branch protection/ruleset | Test FAIL fails the build command and required job |

Do not confuse `mvn verify` (Maven lifecycle phase) with `ApplicationModules.verify()` (architectural verification API). Maven only runs that API if the JUnit test containing the call is discovered and executed during the build lifecycle.

## 3. Creating the Test in the Right Location with the Right Annotations

Suppose the Spring Boot application class sits in package `com.example.shop`:

```text
src/
├── main/java/com/example/shop/
│   ├── ShopApplication.java
│   ├── orders/
│   │   ├── OrderService.java
│   │   └── internal/OrderRepository.java
│   └── inventory/
│       ├── StockQuery.java
│       └── internal/StockJpaRepository.java
└── test/java/com/example/shop/
    └── ModuleArchitectureTest.java
```

With Spring Modulith's default module detection, `orders` and `inventory` are application modules directly beneath the application package. Types in each module's root package typically belong to the published API; subpackages such as `inventory.internal` are not automatically exposed to other modules. Projects can adjust module declarations or named interfaces, so inspect actual configuration.

Create `src/test/java/com/example/shop/ModuleArchitectureTest.java`:

```java
package com.example.shop;

import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

@Tag("architecture")
class ModuleArchitectureTest {

    @Test
    @DisplayName("Application modules comply with architectural boundaries")
    void verifiesModuleBoundaries() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

Details that determine whether the test is discovered:

1. **Right source set:** `src/test/java` is the standard location for test code in typical Maven and Gradle Java projects. A file in a custom folder like `tests/architecture/` may not be compiled or discovered unless explicitly configured.
2. **Right framework:** use `org.junit.jupiter.api.Test` from JUnit Jupiter; `org.junit.Test` is the JUnit 4 annotation and requires a different runner/engine.
3. **Right engine:** JUnit Jupiter TestEngine must be on the test runtime classpath; merely having the `@Test` API for compilation does not ensure runtime discovery.
4. **Clear class name:** the `Test` suffix matches Maven Surefire's common discovery conventions. Gradle uses JUnit Platform to find tests, yet consistent naming still helps prevent build tools, IDEs, or filters from overlooking it.
5. **Not disabled:** check `@Disabled`, `@EnabledOn...`/`@DisabledOn...` conditions, `@Tag`, and task include/exclude filters.
6. **No Spring context needed:** calling `ApplicationModules.of(...).verify()` alone does not require `@SpringBootTest` or `@ApplicationModuleTest`.

JUnit Jupiter allows package-private visibility for test classes and `@Test` methods. You do not need to add `public` just for test discovery.

## 4. Understanding JUnit Platform Discovery

JUnit Platform is the discovery/execution infrastructure; JUnit Jupiter includes the test-authoring API and the Jupiter TestEngine that runs tests. Maven/Gradle invokes that infrastructure during test execution.

```mermaid
flowchart LR
    M["Maven Surefire / Gradle Test / IDE"] --> PL["JUnit Platform"]
    PL --> E["Jupiter TestEngine"]
    E --> D["@Test is discovered"]
    D --> R["Run verify() and write test report"]
```

A Java method named `verifyArchitecture` does not automatically become a JUnit test. It requires `@Test` or a suitable test mechanism, must be on the test runtime classpath, and must not be filtered out. Conversely, having `@Test` without the Jupiter engine or without running the test task still compiles without yielding a meaningful verification result.

### 4.1. `@Tag` Is Only Metadata, Not Automatic Test Execution

`@Tag("architecture")` is used to select test groups when needed. If the default build runs all JUnit tests, tagged classes still run. However, configurations such as `includeTags("unit")` or `excludeTags("architecture")` can accidentally drop structural tests from the suite.

For example, a pipeline running only `@Tag("unit")` when `ModuleArchitectureTest` carries only the `architecture` tag does not prove module boundaries are valid. Always verify the required test class name appears in reports.

### 4.2. Being Discovered Yet Skipped Is Not Enough Either

A class can appear in reports with a **skipped** outcome instead of executed. For example:

```java
import org.junit.jupiter.api.Disabled;
import org.junit.jupiter.api.Test;

@Disabled("Example: this class is currently disabled")
class DisabledArchitectureTest {

    @Test
    void wouldVerifyArchitecture() {
        // This method does not run when the class is @Disabled.
    }
}
```

This illustrates a configuration mistake to watch out for. When checking CI, do not only verify that the XML file exists: inspect test counts, failures, skipped counts, and the actual execution outcome of the architectural test.

## 5. Maven Surefire: Automatic Discovery and Verification

### 5.1. Dependencies and Plugin

If the project uses compatible Spring Boot and Spring Modulith parents/BOMs, test dependencies can include:

```xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-test</artifactId>
        <scope>test</scope>
    </dependency>

    <dependency>
        <groupId>org.springframework.modulith</groupId>
        <artifactId>spring-modulith-starter-test</artifactId>
        <scope>test</scope>
    </dependency>
</dependencies>
```

The example does not pin versions because the project must manage compatible Spring Boot, Spring Modulith, and JUnit versions. Maven Surefire must use a version supporting JUnit Platform; standard Spring Boot parents typically manage the plugin. If managing `pom.xml` manually, verify both the plugin and Jupiter TestEngine.

Under common default patterns, Surefire searches for classes named like:

| Class Name | Typically Discovered by Surefire by Default? | Notes |
| --- | --- | --- |
| `ModuleArchitectureTest` | Yes | Matches `*Test` suffix |
| `ArchitectureTests` | Yes | Matches `*Tests` suffix |
| `TestArchitecture` | Yes | Matches `Test*` prefix |
| `ArchitectureTestCase` | Yes | Matches `*TestCase` suffix |
| `ModuleArchitectureIT` | Not under default Surefire patterns | Typically reserved for Maven Failsafe when configured |
| `CheckModuleBoundaries` | Not guaranteed | Requires include configuration or appropriate renaming |

These patterns can be customized via `includes`/`excludes`. Compiling a Java class is not enough to know whether it belongs to the actual execution set.

### 5.2. Targeted Execution to Confirm Discovery

```bash
# Run all tests per Surefire configuration.
./mvnw test

# Explicitly run the architectural test.
./mvnw -Dtest=ModuleArchitectureTest test

# Then run the project's full verification lifecycle.
./mvnw -B verify
```

On Windows use `mvnw.cmd`; if the project has no Maven Wrapper, use `mvn`. Passing `-Dtest=ModuleArchitectureTest` lets you directly observe whether the test class is selected. Under standard Surefire configuration, requesting a specific test that cannot be found causes the command to fail; if the project changed `failIfNoSpecifiedTests` or skip mechanisms, re-verify.

Check results in the standard location:

```text
target/surefire-reports/
├── TEST-com.example.shop.ModuleArchitectureTest.xml
└── com.example.shop.ModuleArchitectureTest.txt
```

In the XML or text report, confirm `ModuleArchitectureTest` ran at least one test, `skipped = 0` for the architectural test, and a clear PASS/FAIL outcome. Report paths may differ if plugins are customized or multiple Maven modules exist.

### 5.3. Should You Enable “Fail If No Tests”?

Maven Surefire provides `failIfNoTests` to treat an empty test set as an error. Example configuration in a project **required to contain tests**:

```xml
<build>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-surefire-plugin</artifactId>
            <configuration>
                <failIfNoTests>true</failIfNoTests>
            </configuration>
        </plugin>
    </plugins>
</build>
```

This configuration catches the case of **zero tests** in Surefire's set, yet does not guarantee the **specific architectural test** ran. For a Maven multi-module reactor, some submodules legitimately have no unit tests; enabling `failIfNoTests=true` across all submodules can create false errors. Choose an appropriate scope and always check for `ModuleArchitectureTest` in the report of the project containing the architectural test.

## 6. Gradle: Configuring Jupiter and Confirming Task Execution

### 6.1. Enabling JUnit Platform for the `test` Task

Example `build.gradle` in Groovy DSL with compatible dependency management:

```groovy
dependencies {
    testImplementation 'org.springframework.boot:spring-boot-starter-test'
    testImplementation 'org.springframework.modulith:spring-modulith-starter-test'
}

tasks.named('test', Test) {
    useJUnitPlatform()
}
```

`useJUnitPlatform()` is the critical step for Gradle to run JUnit Jupiter. A project managing JUnit versions manually must ensure both the API and compatible engine/launcher are on the test runtime classpath. When applying the example, align with the Gradle, Spring Boot, and Spring Modulith versions in your project.

### 6.2. Running and Inspecting Reports

```bash
# Check the entire default test set.
./gradlew test

# Check specifically the architectural class by full name.
./gradlew test --tests 'com.example.shop.ModuleArchitectureTest'

# Run the Java plugin's general verification task.
./gradlew check
```

On Windows use `gradlew.bat`. When using `--tests`, Gradle normally fails if no test matches the filter, helping catch renamed or undiscovered classes. However, configured filters and disabled tests still warrant inspecting reports:

```text
build/test-results/test/
└── TEST-com.example.shop.ModuleArchitectureTest.xml

build/reports/tests/test/
└── index.html
```

Do not confuse `test SKIPPED`, `NO-SOURCE`, and a `test` task that actually ran and passed. `UP-TO-DATE` or `FROM-CACHE` statuses can be valid cached outcomes; when investigating discovery, inspect inputs, reports, or run `--rerun-tasks` for an intentional diagnostic run.

### 6.3. Dedicated Task to Fail If the Architectural Test Is Missing

If the project needs a dedicated gate, create an `architectureTest` task using the same compiled test classes but selecting the architectural test **explicitly**:

```groovy
tasks.register('architectureTest', Test) {
    description = 'Verify Spring Modulith boundaries'
    group = 'verification'

    dependsOn tasks.named('testClasses')
    testClassesDirs = sourceSets.test.output.classesDirs
    classpath = sourceSets.test.runtimeClasspath

    useJUnitPlatform()

    filter {
        includeTestsMatching 'com.example.shop.ModuleArchitectureTest'
        failOnNoMatchingTests = true
    }
}

tasks.named('check') {
    dependsOn tasks.named('architectureTest')
}
```

Run `./gradlew architectureTest` to observe the architectural test alone, or `./gradlew check` to run it as a build gate. `failOnNoMatchingTests = true` fails the task if the configured filter matches no tests. Package/class names in the example must be adapted to your real project.

This is an additional task: if default `test` already runs `ModuleArchitectureTest`, the architectural test may execute twice when `check` invokes both tasks. That is acceptable when prioritizing discovery control, though optional for small apps. If designing completely separated suites, decide whether to exclude the architectural test from default `test` while still preserving the full suite.

## 7. Test Runs Yet Spring Modulith Scans Missing Modules

Successful JUnit test discovery is still not enough. For example:

```java
@Test
void verifiesArchitecture() {
    ApplicationModules.of(ShopApplication.class).verify();
}
```

If `ShopApplication` sits in a package that does not encompass `orders` and `inventory`, or if application module detection was customized, the check may fail to cover the parts the team intends to protect.

### 7.1. Placing the Bootstrap Class in the Right Root Package

Clear organization example:

```text
com.example.shop
├── ShopApplication
├── orders
└── inventory
```

Pass `ShopApplication.class` from `com.example.shop` so Spring Modulith treats direct subpackages as modules under default conventions. If the project places parts to verify in another Maven/Gradle module or packages outside this tree, evaluate how `ApplicationModules` is initialized and the actual classpath rather than merely renaming the test class.

### 7.2. Adding a Guard Against an Empty Model

In a sample application expected to have at least two modules, you can add an assertion on the count of discovered modules:

```java
package com.example.shop;

import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.stream.StreamSupport;
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleArchitectureTest {

    @Test
    void verifiesExpectedModuleStructure() {
        ApplicationModules modules =
                ApplicationModules.of(ShopApplication.class);

        long moduleCount = StreamSupport
                .stream(modules.spliterator(), false)
                .count();

        assertTrue(moduleCount >= 2,
                "Expected at least orders and inventory modules");

        modules.verify();
    }
}
```

The `>= 2` threshold fits **an example with at least two modules**. For real projects, pick conditions reflecting your expected structure and additionally check **identities of critical modules** when needed; counting alone cannot prove the right two modules were detected. The strongest check remains an intentional test: introduce an invalid dependency from `orders` to `inventory.internal` and confirm the check FAILS.

### 7.3. Do Not Expose Internals Just to Make the Test Green

If a module exposes an additional `@NamedInterface`, that subpackage can be treated as a valid API. `@ApplicationModule(allowedDependencies = ...)` also governs which modules a source module may depend on.

When a suspicious dependency is not blocked, distinguish:

- The test was not executed by JUnit.
- The test ran, yet `ApplicationModules` did not see the source/target module.
- Spring Modulith sees the modules, yet current API/named interface rules **allow** the dependency.
- The dependency lies outside static relationships recognized by the tool, such as HTTP or message broker communication.

Do not automatically weaken policy by exposing internal repositories or broadening dependencies merely to make the architectural report turn green.

## 8. Multi-Module Maven or Multi-Subproject Gradle Builds

Spring Modulith's **application module** and Maven/Gradle's **build module/subproject** are not the same concept. An application module is typically a slice of package structure, whereas a build module is a unit of compilation and dependency declaration.

Example Maven reactor:

```text
repo/
├── pom.xml
├── shop-app/           # contains ShopApplication and ModuleArchitectureTest
├── shared-contracts/   # does not contain architectural test
└── migration-tools/    # does not contain architectural test
```

If CI only runs a build inside `migration-tools`, it cannot infer that it must run `ModuleArchitectureTest` in `shop-app`. Similarly, a Gradle task `:shared-contracts:test` is not equivalent to `:shop-app:test`.

Example targeted runs:

```bash
# Maven: select the project containing the architecture (use real artifact/module path).
./mvnw -pl shop-app -am test

# Gradle: run tests of the application subproject.
./gradlew :shop-app:test --tests 'com.example.shop.ModuleArchitectureTest'
```

In a Maven reactor, `-Dtest=ModuleArchitectureTest` can cause Surefire in submodules without that class to report “no tests found”. Select the right project or configure per-project test filters; do not disable all checks just to silence the message. Check reports in the directory of the project containing the test, not only at the repository root.

A test also needs classes of relevant modules on the runtime classpath; if the build splits code into artifacts omitted from the verification scope, `verify()` cannot detect dependencies absent from the model.

## 9. CI: Turning Discovery into a Verifiable Condition

Design CI with **two levels of proof**:

1. **JUnit discovery proof:** a step explicitly targeting `ModuleArchitectureTest` actually runs; if the test is absent, the job fails.
2. **Quality gate proof:** all remaining required tests continue to run, and when `verify()` finds an invalid dependency, the error status propagates through Maven/Gradle to CI.

### 9.1. GitHub Actions Example for Maven

Suppose the project uses Maven Wrapper, JDK 21, and the test lives in the current project:

```yaml
name: Modulith architecture discovery gate

on:
  pull_request:
  push:
    branches: [main]

permissions:
  contents: read

jobs:
  verification:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: '21'

      - name: Prove architectural test is discoverable
        run: ./mvnw -B -Dtest=ModuleArchitectureTest test

      - name: Run full verification suite
        run: ./mvnw -B verify

      - name: Collect Surefire reports
        if: always()
        uses: actions/upload-artifact@v4
        with:
          name: surefire-reports
          path: '**/target/surefire-reports/**'
          if-no-files-found: warn
```

Under standard Maven Surefire configuration, if an explicitly requested test does not exist, the first step will FAIL. Check reports for cases where the class is disabled or failure-ignoring configuration was customized. The full suite step re-runs the architectural test alongside remaining checks; this is a simple, easily verifiable trade-off. Adjust commands and report paths when code resides in a submodule.

### 9.2. Example for Gradle

In a project with Gradle Wrapper and `useJUnitPlatform()`, you can use two steps:

```yaml
- name: Prove architectural test is discoverable
  run: ./gradlew --no-daemon test --tests 'com.example.shop.ModuleArchitectureTest'

- name: Run all required checks
  run: ./gradlew --no-daemon check
```

In Gradle multi-project builds, replace `test` with a task path like `:shop-app:test`. If you create a dedicated `architectureTest` task as in section 6.3 and wire it into `check`, you can run `./gradlew --no-daemon check` directly and inspect reports from that verification task too.

### 9.3. Putting the Job into Required Checks

Once the workflow has run, configure branch protection/ruleset to require the `verification` job to pass before merging. Having a test exist in source code and a workflow exist in the repository **is not enough** to form a merge-blocking gate.

Never use error-swallowing mechanisms like `continue-on-error: true`, Maven `testFailureIgnore`, Gradle `ignoreFailures = true`, or `-DskipTests`/`-x test` in the mandatory job. Also avoid triggers/filters that prevent the job from running on PRs that need protection.

## 10. Symptom-Based Diagnosis

| Symptom | Classification | Next Action |
| --- | --- | --- |
| `ModuleArchitectureTest` missing from Surefire reports | Test not discovered/executed | Check `src/test/java`, `*Test` suffix, Surefire includes/excludes, build module |
| Gradle reports no tests found with `--tests` | Test mismatches filter or is undetected by Jupiter | Check package/class name, `useJUnitPlatform()`, engine, and source set |
| Test appears in report yet skipped | Test metadata present, no execution | Inspect `@Disabled`, OS/JRE conditions, JUnit tags, and filter settings |
| `compileTestJava`/`testCompile` FAILS | Test fails to compile | Fix imports, Java source, or test dependencies before evaluating architecture |
| Report shows test PASS yet referencing `inventory.internal` does not FAIL | Test ran yet model/rules did not catch expected dependency | Check `ApplicationModules.of(...)` starting point, module counts/names, named interfaces, and policies |
| Maven `BUILD SUCCESS` with `Tests run: 0` | No confirmation of architecture | Run `-Dtest=ModuleArchitectureTest` directly, check `failIfNoTests` and reports |
| `test` task reports `NO-SOURCE` | No input test classes | Check source sets, selected module, task dependencies |
| CI job green even though architectural test FAILS locally | Bypass path or environment mismatch | Compare build commands, Java version, skip flags, reports, task selection |
| Running only unit tests via `unit` tag | Structural `architecture` test filtered out | Run full suite or mandatory architecture task |
| Project containing the test is absent from CI build | Wrong multi-project selection | Target the right Maven module/Gradle subproject containing the test |
| Test runs yet misses runtime dependency errors over REST | Outside static verification scope | Add API/integration tests; do not expect `verify()` to inspect runtime traffic |

A useful **diagnostic checklist** in order is: has test code compiled → is Jupiter engine present → does the runner select the test → do reports show execution rather than skip → does `ApplicationModules` scan the right modules → are dependency rules right → does CI propagate failures and block merges.

## 11. Separating Structural Verification from Behavioral Verification

Ensuring architectural tests are discovered automatically is one part of a Spring Modulith testing strategy. Remaining checks address other questions:

| Test Type | Goal | Must Be Auto-Discovered in CI? |
| --- | --- | --- |
| JUnit `ModuleArchitectureTest` calling `verify()` | Dependency rules, API boundaries, module cycles | Yes |
| Unit tests | Business logic, edge cases, and error branches | Yes |
| `@ApplicationModuleTest` | Bootstrap and runtime interactions within module scope | Yes, if mandatory tests |
| Event tests | Events published and listeners react properly | Yes, when modules communicate via events |
| Database integration tests | Repositories, transactions, migrations, data constraints | Yes, if persistence is key to the module |
| API/integration tests | Communication between the application and other components | Yes, per project quality standards |

Do not “fix” an unexecuted architectural test by replacing it with `@ApplicationModuleTest`: a module test can initialize a Spring context successfully while code still references a forbidden internal package. Conversely, a passing `verify()` does not prove listeners handle events properly or database transactions are safe.

In CI, ensure **all necessary test groups** have an execution path and appropriate required checks. A step selecting only `ModuleArchitectureTest` serves primarily to confirm discovery or fail fast, not to replace the full suite.

## 12. Hands-On Exercise: Proving “False Green” Is Impossible

**Context:** Application `ShopApplication` has `orders`, `inventory`, and `ModuleArchitectureTest`. Choose **one** build tool matching your learning project.

### Part A — Verify JUnit Test Discovery

1. Create the file at exact path `src/test/java/com/example/shop/ModuleArchitectureTest.java` using `org.junit.jupiter.api.Test`.
2. Ensure Maven Surefire/JUnit Platform or Gradle `useJUnitPlatform()` has all required dependencies.
3. Run the test individually via `-Dtest=ModuleArchitectureTest` or `--tests 'com.example.shop.ModuleArchitectureTest'`.
4. Open the report: record class name, executed test count, skipped count, and PASS/FAIL result.
5. On a **test branch**, try renaming the class so it misses filters or moving it out of the source set, and confirm the targeted command detects its absence; then restore it.

### Part B — Verify Spring Modulith Module Discovery

1. Confirm `ShopApplication` sits in the root package covering `orders` and `inventory`.
2. Add an assertion checking the minimum number of application modules matching the sample model.
3. Add a `public` type in `inventory.internal` and have a class in `orders` use it directly.
4. Run compilation: expect valid Java; run `ModuleArchitectureTest`: expect FAIL due to crossing module API.
5. If the test still PASSES, check scan scope, named interface policies, and dependency configurations before editing the test.

### Part C — Put Discovery Checks into CI

1. Add a step running the architectural test explicitly to the workflow.
2. Add a step running the full suite and archiving test reports, even if a test step fails.
3. Set the CI job as a required check on the protected branch.
4. On a test branch, introduce a dependency violation to confirm JUnit FAIL → build FAIL → CI FAIL.
5. Fix using the `inventory.StockQuery` API, re-run structural and behavioral tests; confirm CI PASSES.

### Acceptance Criteria

- [ ] Test file has the right name/path and compiles in the test source set.
- [ ] JUnit Jupiter engine actually discovers `@Test` and reports show execution rather than skipped.
- [ ] `ApplicationModules` model contains the modules to protect.
- [ ] Have a case where compile PASSES yet `verify()` FAILS when a dependency crosses module boundaries.
- [ ] Build/CI FAILS if the architectural test is missing under the targeted execution filter.
- [ ] Build/CI FAILS when `verify()` detects a violation and the required check blocks merging.
- [ ] After fixing, the architectural test and required behavioral tests PASS.

## 13. Self-Assessment Questions

1. Why can a file with a syntactically valid `@Test` still fail to be executed by Maven Surefire or Gradle?
2. What is the difference between “JUnit did not discover the test” and “Spring Modulith did not discover the modules”?
3. Why is checking `Tests run: 0` more important than merely looking at `BUILD SUCCESS`?
4. Does `@Tag("architecture")` make the test automatically run in CI?
5. Why can `@Disabled` make a test appear in reports without actually verifying anything?
6. Does Maven's `failIfNoTests=true` setting prove that `ModuleArchitectureTest` specifically executed?
7. In a multi-subproject Maven/Gradle build, what must be determined before selectively running the architectural test?
8. If `verify()` PASSES even though you intentionally added a dependency on `inventory.internal`, in what order would you investigate?

**Takeaway:** Automatic structural test discovery covers both **JUnit test discovery/execution** and **accurate application module discovery**. Only when reports show the test ran, negative tests are blocked, and CI propagates errors to required checks is a PASS from `ApplicationModules.verify()` trustworthy proof for the checked architectural boundaries.
