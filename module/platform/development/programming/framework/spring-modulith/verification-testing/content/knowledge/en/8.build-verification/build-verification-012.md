# Keeping Verification Results Reproducible Across Environments

> **Chapter:** Build Verification  
> **Learning Module:** `SPRING_MODULITH_VERIFICATION_TESTING` — verifying Spring Modulith boundaries with `ApplicationModules` and module dependency rules; combining `@ApplicationModuleTest`, event, database, integration testing, and CI quality gates to prevent invalid dependencies and regressions.

## 1. One Change, Two Results: What Is Not Reproducible?

A developer runs `./mvnw test` locally and gets `BUILD SUCCESS`. The same commit is pushed to CI, yet `ModuleArchitectureTest` fails. A teammate runs `./gradlew check` in a third environment and finds **no architectural test ran at all**. Without isolating the input variables, a team may wrongly conclude that Spring Modulith is “random” or CI is “finicky”.

In practice, verification outcomes can differ because **two machines are not verifying the same thing**, even when using nearly identical source code. For example:

- Machine A runs `compile` or uses `-DskipTests`, while Machine B runs all JUnit tests.
- Machine A uses a different JDK or dependency/plugin version than Machine B.
- The test runner in one environment selects only the `unit` tag, dropping `@Tag("architecture")`.
- A multi-project Maven/Gradle build in one environment omits the project containing `ModuleArchitectureTest`.
- Spring Modulith builds the application module model from a different **package root** or runtime classpath.
- `@ApplicationModuleTest`/event/DB integration tests depend on system time, shared data, Docker, or external services that vary between runs.

This lesson targets **reproducibility of the verification conclusion**, without promising that two environments will produce byte-for-byte identical logs, test ordering, or execution times.

### Learning Outcomes

After this lesson, you will be able to:

1. Define the conditions under which an `ApplicationModules.verify()` outcome is considered reproducible.
2. Standardize source revision, JDK, build wrapper, dependency/plugin versions, test discovery, package scope, and architectural rule sets.
3. Separate differences caused by **structural verification** from errors/flakiness in `@ApplicationModuleTest`, event, database, and integration tests.
4. Design Maven/Gradle and CI jobs that run all required checks while preserving evidence to compare local vs. CI.
5. Diagnose “local PASS / CI FAIL”, “CI PASS / local FAIL”, and “same commit, two different outcomes” scenarios.
6. Run a negative experiment: intentionally introduce an illegal dependency, confirm **both local and CI FAIL**, then fix and confirm both PASS.

## 2. Defining a Practical “Reproducibility Contract”

For a structural test, we want:

> **Same commit, same set of analyzed classes, same tool versions, same module rules, and same executed test → same PASS/FAIL conclusion.**

This is a statement about the **architectural conclusion**. Runtime runs can still differ in dependency download times, absolute paths, log output order, error formatting, or runner names.

One way to represent and compare two runs:

```text
Verification result
  = f(
      source revision + generated code,
      Java/compiler version,
      Maven/Gradle + plugins + resolved dependencies,
      test runtime classpath,
      JUnit discovery + filters,
      ApplicationModules root + module declarations,
      verification rules
    )
```

For behavioral tests, add runtime inputs: Spring profiles/properties, DB schema, event delivery, system clock, locale/time zone, network, test data, ordering, and parallel execution. The outcome of `verify()` is largely independent of runtime infrastructure; the **full test suite** is not.

| Aspect to Align | Structural Test | Behavioral/Integration Tests |
| --- | --- | --- |
| Source revision and generated classes | Mandatory | Mandatory |
| JDK, classpath, and dependency versions | Mandatory for meaningful comparison | Mandatory |
| `ModuleArchitectureTest` actually executes | Mandatory | Not applicable per individual test, though full suite is still needed |
| Package root, named interfaces, and `allowedDependencies` | Mandatory | Can affect how modules bootstrap |
| Spring profiles and environment variables | Usually not a primary input to `verify()`; still check if they alter classpath/detection config | Usually critical |
| Database, event broker, and external services | Not needed for static structural checks | May be mandatory |
| Clock, time zone, locale, seed, and isolation | Usually not needed | Can determine stability |

**Measurable goal:** a sample architectural violation on the same code must fail the architectural gate across equivalent environments. An unexecuted check or incomplete module scan **must not** be reported as proof of valid architecture.

## 3. Running Example: Fixed Package Root and Test

Suppose a Spring Boot application has:

```text
src/main/java/com/example/shop/
├── ShopApplication.java
├── orders/
│   ├── OrderService.java
│   └── package-info.java
└── inventory/
    ├── StockQuery.java
    └── internal/
        └── StockJpaRepository.java

src/test/java/com/example/shop/
└── ModuleArchitectureTest.java
```

Under Spring Modulith's default module detection convention, `orders` and `inventory` are two application modules directly beneath `com.example.shop`. A type in the `inventory` root package is typically published as the module's API; the `inventory.internal` subpackage does not automatically become an API usable by `orders`. Named interfaces and project module configurations can alter this policy.

Add a JUnit Jupiter test:

```java
package com.example.shop;

import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

@Tag("architecture")
class ModuleArchitectureTest {

    @Test
    @DisplayName("Application modules respect boundaries")
    void verifiesModuleBoundaries() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

The fixed anchor of the check is `ShopApplication.class`: the exact same class is selected, yet if it sits in the wrong package or relevant classes are missing from the analyzed classpath, the resulting module model can deviate from expectations. Never treat a passing `verify()` as proof without confirming scan scope.

### 3.1. The Test Does Not Need a Spring Context Startup

The JUnit test above directly calls `ApplicationModules.of(...).verify()` to check static structure. It does not require `@SpringBootTest`, a database, an event broker, or an HTTP server. This is a major advantage for reproducibility: fewer environmental dependencies.

Conversely, an `@ApplicationModuleTest` bootstraps a Spring test context for a module to verify behavior; it can be affected by bean configurations, properties, profiles, DB, and runtime collaborators.

### 3.2. Minimal Guard Against an Empty Model

If the sample application must contain at least two application modules, an optional guard can catch wrong root-package cases:

```java
package com.example.shop;

import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.stream.StreamSupport;
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleArchitectureCoverageTest {

    @Test
    void detectsExpectedApplicationModules() {
        ApplicationModules modules =
                ApplicationModules.of(ShopApplication.class);

        long count = StreamSupport
                .stream(modules.spliterator(), false)
                .count();

        assertTrue(count >= 2,
                "Expected at least orders and inventory");

        modules.verify();
    }
}
```

The `>= 2` guard applies only to **an example with at least two modules**. It does not prove the right two modules were found: real projects should additionally cross-check **expected module names** using the appropriate API for their version or via an intentional violation test. Do not edit the asserted number just to make the test PASS if the reason the model changed is unclear.

## 4. Locking the Same Source Revision, Including Generated Code

### 4.1. Do Not Compare an Uncommitted “Working Tree” Against a CI Commit

One machine may have uncommitted Java edits or generated files left from a prior build. CI typically checks out a specific commit and runs in a clean workspace. Therefore, before comparing results:

```bash
# Record commit and uncommitted changes on the developer machine.
git rev-parse HEAD
git status --short

# Record JDK and build tool currently in use.
java -version
./mvnw -version
# Or for a Gradle project:
./gradlew --version
```

These commands are practical environment diagnostics, not a requirement to use both Maven and Gradle in the same project.

On local PASS / CI FAIL, confirm:

- Whether CI is building the exact pull request commit or a platform-generated merge commit.
- Whether local has uncommitted imports, dependencies, or generated code.
- Whether annotation processors, OpenAPI/protobuf code generators, Lombok, or code-generation build steps share the same inputs/versions.
- Whether `package-info.java` files declaring `@ApplicationModule` or `@NamedInterface` are committed.

**Avoid** re-running a command on an uncommitted working tree and comparing it against a CI runner on a different revision.

### 4.2. Cleaning State When Diagnosing

Regular runs can leverage incremental builds and caches. When you suspect stale outputs or generated classes no longer match source:

```bash
# Maven: delete build outputs and re-run verification.
./mvnw -B clean verify

# Gradle: rebuild required tasks and run tests.
./gradlew clean check
```

`clean` helps isolate stale outputs from previous builds, yet **does not guarantee** dependency versions are locked or external networks haven't changed. Do not force `clean` on every pipeline if caching works properly and inputs are verified.

## 5. Aligning JDK, Build Wrapper, Plugins, and Dependencies

### 5.1. JDK Is an Input That Can Alter Results

Different Java versions can produce differences in bytecode, annotation processing, APIs, reflection, and test library compatibility. Standardize on a project-supported JDK version.

Example team standardizing on Java 21:

```text
Development: Temurin JDK 21
CI:          Temurin JDK 21
Compiler:    matching Java release configuration
```

In Maven, you can set compiler release:

```xml
<properties>
    <maven.compiler.release>21</maven.compiler.release>
</properties>
```

In Gradle with Java toolchains:

```groovy
java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(21)
    }
}
```

`release` or toolchains standardize compile targets/JDK usage. They do not replace checking the actual Java runtime used to execute tests; capture `java -version` and build tool versions from logs when comparing environments.

### 5.2. Prefer Maven Wrapper or Gradle Wrapper

Running project-local `./mvnw` or `./gradlew` ensures every developer and runner uses the build tool version configured in the repository. Even so, wrappers **do not** automatically lock all plugins and transitive dependencies. Manage those inputs as well.

### 5.3. Spring Boot, Spring Modulith, and JUnit Must Be Compatible

Maven example with compatible project dependency management:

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

Gradle Groovy DSL example in a project with a platform/BOM configured for versions:

```groovy
dependencies {
    testImplementation 'org.springframework.boot:spring-boot-starter-test'
    testImplementation 'org.springframework.modulith:spring-modulith-starter-test'
}

tasks.named('test', Test) {
    useJUnitPlatform()
}
```

These examples **assume** the project has a compatible parent/BOM or dependency management for Spring Boot and Spring Modulith. If absent, configure explicit project versions/BOM; never let each machine resolve a different version set.

Common sources of instability:

- Using `SNAPSHOT` or `changing` dependencies without artifact control policies.
- Maven version ranges or Gradle dynamic versions like `1.+` without locking resolution.
- Unpinned Maven plugin versions; Gradle plugins upgraded automatically outside review.
- Different JUnit Platform/Jupiter TestEngine or Surefire/Gradle test configurations.
- One environment holding an artifact in local cache that no longer matches what CI fetches from repositories.

In Gradle, dependency locking can preserve resolved versions, provided it is configured on the right configurations and lockfiles are committed per team process. In Maven, prefer pinning dependency/plugin versions via parent, BOM, and explicit declarations rather than relying on the latest version at runtime.

### 5.4. Caches Are Not Where Versions Are Defined

Maven `~/.m2` and Gradle caches speed up builds. Caches must never be an input that alters conclusions. If two environments resolve different dependency versions, the real fix is correcting metadata/dependency resolution, **not** merely wiping the cache and calling it solved.

When you suspect caching caused wrong results, record resolved dependency versions and re-run selectively:

```bash
# Maven: inspect effective versions/dependencies using project-appropriate goals.
./mvnw dependency:tree

# Gradle: view dependency graph for test runtime.
./gradlew dependencies --configuration testRuntimeClasspath

# Gradle: force re-execution of tasks when diagnosing stale output.
./gradlew test --rerun-tasks
```

These commands apply to their respective project tool; there is no need to use both build tools simultaneously.

## 6. Ensuring JUnit Always Runs the Same Architectural Test

Even with identical code and dependencies, two environments can execute **two different test sets**:

| Discrepancy | Local | CI | Impact |
| --- | --- | --- | --- |
| Tests skipped | `-DskipTests` | Not skipped | Local green yet no structural verification ran |
| Tag-based selection | Runs all tags | Only `unit` | `@Tag("architecture")` omitted in CI |
| Task selection | `./gradlew test` | `./gradlew :shared:test` | CI misses the project containing the architectural test |
| JUnit Platform | IDE has Jupiter engine | Runner lacks engine/omits `useJUnitPlatform()` | CI may fail to discover tests |
| Class name | `ModuleArchitectureTest` | Filter matches `*IT` | Architectural test excluded from execution set |
| Execution conditions | No `@Disabled` | Profile/condition excludes test | Test may be skipped |

With Maven, verify the exact class:

```bash
./mvnw -Dtest=ModuleArchitectureTest test
./mvnw -B verify
```

With Gradle:

```bash
./gradlew test --tests 'com.example.shop.ModuleArchitectureTest'
./gradlew check
```

From the results, verify in reports:

1. `ModuleArchitectureTest` was discovered.
2. `verifiesModuleBoundaries()` actually executed.
3. Skipped count for this class is 0.
4. When `verify()` reports a violation, the build returns a non-zero exit code.
5. After the structural check, the full suite still runs required business tests.

With Maven Surefire, reports are typically in `target/surefire-reports/`. With Gradle, typically `build/test-results/test/` and `build/reports/tests/test/`. Multi-module projects or custom test tasks have paths per project/task.

### 6.1. Do Not Allow a Green Build with 0 Tests

Some project/build tasks allow reporting success when zero tests match. For projects **required to have tests**, Maven Surefire offers `failIfNoTests` and Gradle test filters offer modes to fail when no tests match the filter.

However, `failIfNoTests=true` across a Maven reactor with a submodule legitimately lacking tests can trigger false failures, and merely checking total tests > 0 does not prove the **specific architectural test** ran. A more durable approach is a CI step explicitly selecting `ModuleArchitectureTest` in its owning project and checking its report.

### 6.2. Do Not Mask Differences with Skips or Ignored Failures

Never use these in a required gate: Maven `-DskipTests`, `-Dmaven.test.skip=true`, Surefire `testFailureIgnore`, Gradle `-x test` or `ignoreFailures = true`, GitHub Actions `continue-on-error: true`, or shell `|| true`. They can turn a failing test into a false green.

## 7. ApplicationModules Must See the Exact Same Module Set

What JUnit runs is **a test**; what Spring Modulith checks is **a module model constructed from classes**. If the model is wrong, running the same test can yield unexpected conclusions.

### 7.1. Factors to Align

| Factor | Discrepancy Example | Remediation |
| --- | --- | --- |
| Package root | Local uses `ShopApplication` in `com.example.shop`; another config picks a class in `com.example.shop.orders` | Use the same starting point and inspect the module set |
| Build subprojects | CI builds only `shop-common`, while architectural test sits in `shop-app` | Select the right project or reactor |
| Runtime classpath | Some dependencies/modules missing in the verification environment | Inspect dependency graph and how tests execute |
| Package metadata | `package-info.java` with `@ApplicationModule` or `@NamedInterface` excluded from build | Commit all metadata; check source sets |
| Test/demo source set | `demo` sits in `src/main/java` in one environment/branch | Move test-only demos out or govern as a production module |
| Dependency policy | `allowedDependencies` altered by a commit or generated config | Review policy; do not add ad-hoc exceptions |

Example metadata restricting the `orders` module:

```java
@ApplicationModule(allowedDependencies = "inventory")
package com.example.shop.orders;

import org.springframework.modulith.ApplicationModule;
```

This only restricts which target modules may be depended upon. It **does not** permit `orders` to freely use `inventory.internal`. Target module API packages and named interfaces still govern which types are exposed.

### 7.2. Code Outside the Package Yet on the Classpath Is Not Checked by Default

Another Maven/Gradle subproject does not automatically become a Spring Modulith application module simply by sharing a repository. Conversely, a direct subpackage under the application root in production source can be detected as a module even if named `demo`. Inspect real **package and classpath** structure rather than relying on build folder names.

If the architectural test PASSES in CI yet FAILS locally, compare:

- Do `ShopApplication.class` package and source revision match?
- Does the set of modules discovered by `ApplicationModules` match?
- Is the target type exposed via a named interface?
- Does the internal package dependency actually exist on the scanned classpath?

**Useful test:** add an intentional import from `orders` to a `public` type in `inventory.internal` on a test branch. If one environment still PASSES, re-examine discovery, policy, and classpath.

## 8. Do Not Conflate Structural Reproducibility with Behavioral Test Flakiness

`ApplicationModules.verify()` does not execute ordering flows or transactions. Therefore, when the structural test PASSES reliably yet the full suite occasionally FAILS, investigate the failing runtime test instead of blaming Spring Modulith.

### 8.1. `@ApplicationModuleTest`: Spring Context Configuration Must Be Deterministic

A module test may solely bootstrap the module:

```java
package com.example.shop.orders;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.test.ApplicationModuleTest;

@ApplicationModuleTest
class OrderModuleBootstrapTest {

    @Test
    void startsOrderModuleContext() {
        // Minimal example: the test will fail if the context fails to start.
    }
}
```

In real business tests, add assertions on output, state, or events. For consistent local and CI results, control:

- Spring profiles/properties used in tests; never let a personal environment variable silently alter endpoints/DB.
- Test-only stub/mock beans imported explicitly; do not rely on a bean “accidentally” present on the local classpath.
- Module test scope and bootstrap mode matching the use case.
- Resources and generated configs tracked in source repo/test resources.

A `Failed to load ApplicationContext` error is a bootstrap/runtime failure; it **does not automatically prove** a static rule violation detected by `verify()`.

### 8.2. Event Tests: Eliminate Fixed Sleeps and Order Dependencies

Event listeners can run asynchronously or after transactions. Tests written like “publish then sleep 100 ms” often PASS on a fast laptop yet FAIL on heavily loaded CI.

Principles for reproducibility:

1. Target an observable condition: accurate event payload, persisted records, or final state.
2. Use condition/event awaiting utilities with explicit timeouts instead of fixed `Thread.sleep(...)`.
3. Isolate each test's data with unique IDs; never rely on events published by another test.
4. Clarify transaction boundaries and when listeners must run; do not infer from log order.
5. When testing delivery through a broker, configure broker/test infrastructure and retry/idempotency strategies explicitly.

Simply increasing timeouts to turn a test green is a stopgap; understand the completion condition and realistic bounds. Reasonable timeouts are part of the test contract, not a way to mask a listener failing to execute properly.

### 8.3. Clock, Time Zone, and Locale

Tests for payment deadlines, date-based order codes, or timestamped events are often non-reproducible if they call `Instant.now()`/`LocalDate.now()` directly and compare against constants.

A better design injects `Clock` into business code and uses a fixed clock in tests:

```java
package com.example.shop.orders;

import java.time.Clock;
import java.time.Instant;

final class ReceiptTimeService {

    private final Clock clock;

    ReceiptTimeService(Clock clock) {
        this.clock = clock;
    }

    Instant issuedAt() {
        return Instant.now(clock);
    }
}
```

```java
package com.example.shop.orders;

import static org.junit.jupiter.api.Assertions.assertEquals;

import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import org.junit.jupiter.api.Test;

class ReceiptTimeServiceTest {

    @Test
    void usesDeterministicTime() {
        Instant fixed = Instant.parse("2026-01-01T00:00:00Z");
        Clock clock = Clock.fixed(fixed, ZoneOffset.UTC);

        assertEquals(fixed, new ReceiptTimeService(clock).issuedAt());
    }
}
```

Setting `TZ=UTC` in CI helps when the project has zone-sensitive checks, yet **does not replace** injecting clocks and using explicit time zones in code. For locale-sensitive number/string formatting, pass explicit `Locale`/`ZoneId` whenever they form part of the business contract.

### 8.4. Database and Integration Tests

A persistence test can FAIL in CI when the schema differs from local or an earlier test leaves dirty data. For reproducibility:

- Choose a deterministic test database with a clear version; if business logic relies on PostgreSQL behavior, avoid assuming H2 behaves identically.
- Run repeatable migrations/schema initialization using committed test resources.
- Establish clear data state before each test; use appropriate rollback or cleanup and verify transaction behavior.
- Avoid two parallel tests mutating the same table/record without isolation.
- When using Testcontainers, CI needs matching Docker/runtime support; pin reviewed image versions/tags instead of relying on `latest`.
- For external systems, prefer controlled test doubles or containers for module-level tests; separate real end-to-end tests when contracts require them.

Never suppress the architectural test just because a CI database failed to start. DB infrastructure failures are a distinct error class needing separate reporting and remediation.

## 9. Choosing Sequential, Parallel, and Caching Strategies Deliberately

### 9.1. Two Verification Layers Should Remain Semantically Independent

A sound quality pipeline:

```mermaid
flowchart TD
    PR["Commit / Pull request"] --> C["Compile main + tests"]
    C --> A["Structural JUnit: ApplicationModules.verify()"]
    A -->|"FAIL"| F["Build/CI FAIL"]
    A -->|"PASS"| U["Unit tests"]
    U --> M["@ApplicationModuleTest"]
    M --> I["Event + DB + integration tests"]
    I --> G["Required checks PASS when all gates succeed"]
    U -->|"FAIL"| F
    M -->|"FAIL"| F
    I -->|"FAIL"| F
```

This order is a fail-fast strategy; it does not require forcing JUnit test methods to run via `@Order`. In CI, you can run jobs in parallel to reduce total time, provided **every mandatory gate** must pass. If splitting jobs, ensure they use the exact same commit and compatible versions/configs.

### 9.2. Caching and Parallel Execution

For structural tests, proper caching speeds up builds without altering results. For event/database tests, running in parallel against shared data or a shared broker easily causes flakiness. Parallelism choices must go hand in hand with isolation:

| Test | How Can It Be Optimized? | Safety Condition |
| --- | --- | --- |
| Structural JUnit | Run early, no context needed | Identical resolved classpath, module declarations, and rules |
| Pure unit tests | Can run in parallel | No shared mutable state |
| `@ApplicationModuleTest` | Leverage context caching when appropriate | Context config and mocks do not leak state |
| Event tests | Controlled parallel execution | Isolated event IDs, listeners, and state |
| DB integration tests | Dedicated container/schema or reliable cleanup | No races on shared tables/records |

When investigating flakiness, re-run the same test with fixed inputs, inspect ordering/resource sharing, and reduce parallelism purposefully to isolate the cause. Never drop an integration test merely because it is flaky; fix the underlying cause or test design.

## 10. Sample CI Configurations to Compare Local and Runner

### 10.1. GitHub Actions with Maven Wrapper

Example workflow for a repository **using Maven** and Java 21. Adjust JDK/branches to your actual project.

```yaml
name: Reproducible Modulith verification

on:
  pull_request:
  push:
    branches: [main]

permissions:
  contents: read

jobs:
  verify:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4

      - uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: '21'
          cache: maven

      - name: Record environment versions
        run: |
          java -version
          ./mvnw -version
          git rev-parse HEAD

      - name: Prove structural test is executed
        run: ./mvnw -B -Dtest=ModuleArchitectureTest test

      - name: Run full verification suite
        run: ./mvnw -B verify

      - name: Retain test reports
        if: always()
        uses: actions/upload-artifact@v4
        with:
          name: surefire-reports
          path: '**/target/surefire-reports/**'
          if-no-files-found: warn
```

Notable points:

- Checkout pulls the exact source revision verified by the job; logs record the actual revision to compare with local.
- `setup-java` standardizes the JDK; `cache: maven` accelerates builds without acting as version resolution source of truth.
- Explicitly invoking `ModuleArchitectureTest` catches missing-test/discovery issues in projects where Surefire is appropriately configured.
- `mvn verify` re-runs the architectural test alongside lifecycle tests; repetition is acceptable for easy verification.
- In a Maven multi-module reactor, select the right project when using `-Dtest=...`; plugins in submodules lacking the specified test may error.
- Integration tests like `*IT` **only run** if Failsafe or an equivalent mechanism is configured, not automatically from the phase name `verify`.

### 10.2. GitHub Actions with Gradle Wrapper

For a repository **using Gradle**, the equivalent option:

```yaml
name: Reproducible Modulith verification

on:
  pull_request:
  push:
    branches: [main]

permissions:
  contents: read

jobs:
  verify:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4

      - uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: '21'
          cache: gradle

      - name: Record environment versions
        run: |
          java -version
          ./gradlew --version
          git rev-parse HEAD

      - name: Prove structural test is executed
        run: ./gradlew --no-daemon test --tests 'com.example.shop.ModuleArchitectureTest'

      - name: Run all required checks
        run: ./gradlew --no-daemon check

      - name: Retain test reports
        if: always()
        uses: actions/upload-artifact@v4
        with:
          name: gradle-test-results
          path: '**/build/test-results/**'
          if-no-files-found: warn
```

Requires `tasks.named('test', Test) { useJUnitPlatform() }` or equivalent configuration in the project. If there is a separate `architectureTest` or `integrationTest` task, wire them into `check` or invoke them as mandatory CI steps. With Gradle multi-project builds, select the exact task path (e.g., `:shop-app:test`).

**These two workflows are alternatives**, not required side by side if the project uses a single build tool. In production, consider pinning GitHub Actions to reviewed commit SHAs per your organization's supply-chain policy.

### 10.3. Do Not Forget Merge Rules

A running workflow with archived reports does not automatically block merging. Configure branch protection/rulesets requiring the job containing the architectural test and key behavioral checks to succeed. Any failing step must propagate its exit code to the job; the `if: always()` report upload step serves strictly to preserve evidence.

## 11. When Local and CI Produce Different Results: Diagnostic Matrix

| Symptom | Possible Cause | First Check Step |
| --- | --- | --- |
| Local PASS, CI architectural test FAIL | Local ran incomplete tests, different JDK/dependencies/classpath, or local code differs from commit | Compare `git rev-parse HEAD`, commands, reports, and dependency versions |
| CI PASS, local architectural test FAIL | CI ran wrong project, filtered out architecture, skipped tests, or scanned incomplete modules | Look for `ModuleArchitectureTest` in CI reports and test an invalid dependency |
| Both PASS yet invalid dependency goes uncaught | Test ran on wrong scope, policy currently permits it, or dependency falls outside static analysis | Check package root, named interfaces, `allowedDependencies`, and dependency type |
| Only Gradle reports `NO-SOURCE` or `SKIPPED` | Wrong source set/task selection, test disabled, or no inputs | Check `:project:test` and test discovery |
| Maven `Tests run: 0` in a submodule | No tests in that module or wrong filter | Target the project owning `ModuleArchitectureTest`; do not infer from reactor totals |
| Local unit tests PASS, CI `@ApplicationModuleTest` FAIL | Different Spring profile/properties or missing test bean | Compare bootstrap config, environment, and bean dependencies |
| Event test unstable in CI | Async timing, transactions, shared event IDs | Remove fixed sleeps; wait on bounded conditions/events |
| DB test PASSES on local H2 yet FAILS on CI PostgreSQL | Different DB semantics/schema/constraints | Use compatible DB environment and consistent migrations |
| DB test FAILS only when running full suite | Shared data, test order, or parallel execution | Isolate fixtures/schema, cleanup, and transactions |
| Results differ after unreviewed dependency update | Dynamic/changing versions, different plugins | Check lockfiles, BOM, dependency graph |
| Gradle test `FROM-CACHE` yet suspect stale data | Cache/inputs misaligned or wrong report inspected | Diagnose with `--rerun-tasks`; check cache keys/inputs |
| CI build green despite test log recording FAIL | `ignoreFailures`/`continue-on-error`/shell swallowed exit code | Remove bypasses; check required status checks |

**Fast triage workflow:** first compare commit, command, JDK, and dependency graph; next confirm test discovery and module discovery; finally evaluate runtime/fixture differences. Tweaking timeouts or wiping caches before knowing which layer failed usually only hides the signal.

## 12. Hands-On Exercise: Same Violation, Same Conclusion

**Context:** Project has `ShopApplication`, `orders`, `inventory`, and `ModuleArchitectureTest` as in the examples. Choose **Maven or Gradle** matching your project.

### A. Capture a Comparable Baseline

1. Record commit/revision, JDK, Maven/Gradle wrapper version, resolved dependency versions, and CI command.
2. Check package root and relevant `@ApplicationModule`/`@NamedInterface`/`allowedDependencies`.
3. Run `ModuleArchitectureTest` alone locally; confirm the JUnit report shows executed tests with zero skips.
4. Run the full suite; record which `@ApplicationModuleTest`, event/DB/integration groups actually ran.
5. Push the same commit to CI and compare test reports and input versions.

### B. Negative Test of the Structural Gate

Create a `public` type in `inventory.internal`:

```java
package com.example.shop.inventory.internal;

public final class DebugStockCounter {

    private DebugStockCounter() {}

    public static int readCount() {
        return 10;
    }
}
```

Have a class in `orders` reference it directly:

```java
package com.example.shop.orders;

import com.example.shop.inventory.internal.DebugStockCounter;

class OrderProbe {

    int currentStock() {
        return DebugStockCounter.readCount();
    }
}
```

Under standard Java rules, the code is valid; if `inventory.internal` is not exposed and both modules are scanned, `ApplicationModules.verify()` must report a violation.

Execute:

1. Run compilation alone: `./mvnw compile` or `./gradlew compileJava` — expected PASS.
2. Run `ModuleArchitectureTest` — expected FAIL; save source/target module messages and test report.
3. Push the test branch and confirm CI **also FAILS** with the same violation category.
4. If results differ, compare commit, classpath, test discovery, module root, policy, and build commands.
5. **Do not merge violating code**; use it solely as a test proving the gate.

### C. Fix Boundaries and Re-Verify

1. Remove the direct dependency from `orders` to `inventory.internal`.
2. Use the `com.example.shop.inventory.StockQuery` API or another reviewed contract.
3. Run the architectural test locally and in CI — both must PASS.
4. Run the full suite to confirm zero business, event, database, or integration regressions.
5. Record the new baseline (commit, versions, reports) as evidence for the pull request.

### D. Exercise a Non-Reproducible Behavioral Test

Keep the structural test PASSING. Create a time test using `Instant.now()` compared against a fixed instant; observe its risk of depending on execution time. Then replace it with `Clock.fixed(...)` as in section 8.3.

Similarly, for existing event/database tests, pick **one** controllable noise source: asynchronous timing, shared fixtures, or different database engines. Fix it with the right technique (condition-based waiting, data isolation, or aligned test DB) instead of disabling the test. Expect both structural and behavioral tests to stabilize per their contracts.

### Acceptance Criteria

- [ ] Local and CI verify the exact same source revision and package/module policies.
- [ ] JDK, wrapper, plugins, and resolved dependencies are managed/recorded clearly.
- [ ] `ModuleArchitectureTest` executes in both environments with JUnit reports.
- [ ] `ApplicationModules` discovers the intended protected modules.
- [ ] Sample violation PASSES compilation yet FAILS the structural test both locally and in CI.
- [ ] After fixing via valid APIs, the structural test PASSES in both environments.
- [ ] `@ApplicationModuleTest` and event/DB/integration tests have controlled fixtures and runtime dependencies.
- [ ] Never use skip/ignore-failure settings to “align” false results.
- [ ] CI required checks reflect all necessary gates.

## 13. Self-Assessment Questions

1. How does reproducibility of structural verification differ from byte-for-byte identical logs?
2. Why is one machine running `mvn compile` and another running `mvn verify` on the same commit not a valid architectural comparison?
3. Are Maven Wrapper/Gradle Wrapper enough on their own to lock all dependency and plugin versions?
4. Why is a passing `ModuleArchitectureTest` whose `ApplicationModules.of(...)` scans incomplete packages still an untrustworthy result?
5. When a CI report lacks `ModuleArchitectureTest`, what should you check before modifying `allowedDependencies`?
6. Why are event tests using `Thread.sleep(100)` often non-reproducible between a laptop and CI?
7. When a database integration test FAILS only in CI, why should you compare schemas, migrations, engines, and test data before editing the architectural test?
8. Does Gradle's `FROM-CACHE` always mean the test just executed during the current build?
9. Does a CI workflow returning PASS despite a failing test due to `continue-on-error` satisfy reproducible quality gate requirements?
10. What information would you include in a report so someone else can accurately reproduce a verification failure?

**Takeaway:** Verification results are reproducible when **identical code, identical resolved tools and dependencies, identical executed tests, identical module models, and identical policies** yield the exact same PASS/FAIL conclusion. With Spring Modulith, separate static `ApplicationModules.verify()` checks from the environmental factors of `@ApplicationModuleTest`, event, DB, and integration tests. Preserve reports, run negative violation checks, and propagate failures to CI required checks to prevent “false greens” across environments.
