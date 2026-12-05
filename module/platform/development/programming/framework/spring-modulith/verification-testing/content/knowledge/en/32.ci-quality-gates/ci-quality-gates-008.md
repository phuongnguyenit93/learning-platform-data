# Never Skip Architecture Tests Because the Build Is Slow

## 1. The Decision to Protect: Build Speed Must Not Cost the Quality Gate

In a pull request, the `orders` team modifies a service and `./gradlew test` takes over 15 minutes because it also starts PostgreSQL, Kafka, the Spring context, and several other integration tests. To "optimize", someone edits the workflow:

```yaml
# COUNTER-EXAMPLE — green build with zero architecture checks.
- name: Build
  run: ./gradlew assemble -x test
```

This change may make PRs faster, yet **zero evidence remains** that `orders` only calls `catalog`'s public API, avoids `catalog.internal`, and introduces no dependency cycles. The compiler alone cannot enforce every Spring Modulith rule: a `public` Java class inside an internal package can still be legally imported in Java while **violating the module contract**.

This lesson belongs to the **CI and quality gates** chapter of `SPRING_MODULITH_VERIFICATION_TESTING`: enforcing architectural boundaries with `ApplicationModules`, dependency rules, and `@ApplicationModuleTest`; adding event, database, and integration testing when needed, yet **never letting build speed become an excuse to drop architecture verification**.

We apply three operational principles:

1. **Architecture tests are a required gate.** When slow, measure and optimize—never use `@Disabled`, `-x test`, or `continue-on-error` to dodge them.
2. **Never conflate architecture with integration.** `ApplicationModules.of(...).verify()` does not need to boot the full Spring `ApplicationContext`; run it separately ahead of heavy lanes.
3. **Never accept "task succeeded" when zero tests actually executed.** CI needs JUnit report evidence and failure enforcement if the target test is renamed or dropped from selection.

### CI Contract for This Lesson

| ID | Requirement | Mandatory Evidence |
| --- | --- | --- |
| `CI-ARCH-01` | Every PR must run architecture verification | `Architecture contract` job is a required check |
| `CI-ARCH-02` | Internal imports and dependency cycles are blocked | `ApplicationModules.verify()` fails |
| `CI-ARCH-03` | Missing architecture test → red gate | Gradle `failOnNoMatchingTests` and JUnit report check |
| `CI-ARCH-04` | Slow context/JPA/Kafka must not drop architecture verification | Independent `architectureTest` task running before heavy suites |
| `CI-ARCH-05` | Able to diagnose why builds are slow | Measurable durations/logs/reports across tiers |
| `CI-ARCH-06` | Gate status is binding | No `continue-on-error`, `if: false`, or uncontrolled path filters |

**Meaning of PASS:** architectural rules recognized by Spring Modulith were verified successfully against current code. PASS does not prove all transaction/event/DB behaviors are right; those require dedicated gates. Conversely, heavy integration tests do not substitute for module boundary guarantees.

## 2. Measure Precisely: Is Slowness in Compilation, Architecture Import, or Context Startup?

Before dropping any task, split runtime into three parts: **compilation/dependency resolution**, **architecture verification**, and **environment startup for integration tests**.

Assuming a Gradle project using Spring Boot and a standard `test` task, run these commands **in a controlled measurement environment**, not during lesson authoring:

```bash
# Measure only the architecture test, without running the whole suite.
./gradlew --no-daemon --console=plain \
  test --tests com.example.shop.ModuleArchitectureTest --profile

# Measure the full test task for comparison.
./gradlew --no-daemon --console=plain test --profile

# When investigating an anomaly:
./gradlew --no-daemon --console=plain \
  test --tests com.example.shop.ModuleArchitectureTest --info
```

`--profile` produces a Gradle profiling report in `build/reports/profile` revealing major build segments; `--info` exposes task selection/execution details at the cost of larger logs. Never upload build scans/logs containing internal URLs, secrets, or customer data to public services against organizational policy.

### Capture Minimum Measurements

| Execution Path | What to Measure | Question |
| --- | --- | --- |
| `testClasses` | Dependency resolution, Java/test compilation | Is it slow before tests even start? |
| `test --tests ModuleArchitectureTest` | JUnit discovery + Spring Modulith/ArchUnit verification | How long does verification alone take? |
| `test` | Module tests, Spring context, database/broker tests | Which part stretches the suite? |
| Cold CI runner | No cache, downloading dependencies fresh | What is the cold-start cost? |
| Warm local/CI cache | Valid Gradle cache present | How much does incremental building save? |

**Illustrative** post-measurement example, not default numbers:

| Component | Duration |
| --- | ---: |
| Cold source/test compilation | 95 seconds |
| Standalone `ModuleArchitectureTest` | 4 seconds |
| PostgreSQL/Kafka startup and integration tests | 11 minutes |
| Full suite execution | 13 minutes |

Here, **the culprit is not architecture verification**. Dropping `verify()` saves a tiny fraction while forfeiting an entire quality gate. The sound fix is splitting the architecture task to run early and optimizing the integration lane.

### Two Common Misconceptions

- `@ApplicationModuleTest` can bootstrap a real Spring context and related auto-configurations; **architecture tests using `ApplicationModules.of(...).verify()` do not need that annotation**.
- A test reported by Gradle as `UP-TO-DATE` or `FROM-CACHE` **does not automatically mean it was skipped**: Gradle can reuse outputs when cache inputs match. When investigating, compare task outcomes and test reports; never unconditionally add `--rerun-tasks` to every PR, as that slows builds pointlessly.

## 3. Writing a Small, Pure JUnit Architecture Test with a Specific Goal

Suppose the application has two modules:

```text
src/main/java/com/example/shop/
├── ShopApplication.java
├── catalog/
│   ├── CatalogLookup.java             // public API
│   └── internal/
│       ├── CatalogRepository.java    // implementation
│       └── JpaCatalogAdapter.java
└── orders/
    ├── package-info.java
    ├── PlaceOrderService.java
    └── internal/
        └── OrderPolicy.java

src/test/java/com/example/shop/
└── ModuleArchitectureTest.java
```

Root application:

```java
// src/main/java/com/example/shop/ShopApplication.java
package com.example.shop;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class ShopApplication {

    public static void main(String[] args) {
        SpringApplication.run(ShopApplication.class, args);
    }
}
```

Exposing the `catalog` API:

```java
// src/main/java/com/example/shop/catalog/CatalogLookup.java
package com.example.shop.catalog;

public interface CatalogLookup {
    boolean isAvailable(String sku);
}
```

Restricting `orders`'s allowed dependencies:

```java
// src/main/java/com/example/shop/orders/package-info.java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "catalog"
)
package com.example.shop.orders;
```

The `orders` service uses only the public API:

```java
// src/main/java/com/example/shop/orders/PlaceOrderService.java
package com.example.shop.orders;

import com.example.shop.catalog.CatalogLookup;
import org.springframework.stereotype.Service;

@Service
public class PlaceOrderService {

    private final CatalogLookup catalog;

    public PlaceOrderService(CatalogLookup catalog) {
        this.catalog = catalog;
    }

    public boolean canPlace(String sku) {
        return sku != null
            && !sku.isBlank()
            && catalog.isAvailable(sku);
    }
}
```

**Standalone architecture test:**

```java
// src/test/java/com/example/shop/ModuleArchitectureTest.java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleArchitectureTest {

    @Test
    void enforcesApplicationModuleBoundaries() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

This class:

- **Has no `@SpringBootTest` or `@ApplicationModuleTest`**.
- Injects no beans, creates no DataSource/Kafka producer, and needs no Testcontainers.
- Uses the module model discovered by Spring Modulith and checks constraints supported by `verify()`, including dependency cycles, API/internal boundary violations, and `allowedDependencies`.
- Is discovered normally by the JUnit 5 runner; Gradle source/test compilation is a prerequisite, which **does not mean booting a Spring context**.
- Has a single goal: an architectural violation must fail the test and halt CI.

`verify()` runtime still depends on class/package count, classpath, and bytecode analysis; never promise it always finishes in milliseconds. Still, **there is no need to carry Spring integration context overhead** just to verify structure.

### Which Violations Must Be Caught?

```java
// COUNTER-EXAMPLE when CatalogRepository is declared public
// while remaining inside catalog.internal.
import com.example.shop.catalog.internal.CatalogRepository;
```

The Java compiler may permit the import if the class is `public`/visible. Yet under the standard module model, `catalog.internal` **is not a public API** of the application module. If `orders` actually uses that type, `ModuleArchitectureTest` must turn red. Fix by adding/exposing the needed API in `catalog`, **not** by loosening `allowedDependencies` just to get a green build.

### Architectural Expectations Must Stay Stable

| Change | Java Compile | `ApplicationModules.verify()` |
| --- | --- | --- |
| `orders` calls `catalog.CatalogLookup` | PASS if class exists | PASS per model |
| `orders` imports a `public` type from `catalog.internal` | May PASS | Must FAIL if violating API exposure |
| Add `catalog → orders → catalog` cycle | May PASS | FAIL |
| Add a module without illegal dependencies | PASS | PASS |
| Change return value while keeping API/graph | May PASS | May PASS — needs separate behavioral test |

**Key point:** this gate protects **structure**, not business values. Never cram JPA, HTTP, or listener tests into this class and then complain that "the architecture test is too slow".

## 4. Splitting a Gradle `architectureTest` Task and Failing on No Match

A Gradle project using the `java` plugin/Spring Boot normally has a `test` source set and `test` task. Create a **separate** task running only `ModuleArchitectureTest`, reusing compiled classes.

```groovy
// build.gradle (Groovy DSL) — additional configuration snippet.
// Assumes project applies 'java' or Spring Boot plugin
// and already has JUnit Platform dependencies.

tasks.register('architectureTest', Test) {
    group = 'verification'
    description =
        'Verify Spring Modulith boundaries without Boot context'

    dependsOn tasks.named('testClasses')

    testClassesDirs = sourceSets.test.output.classesDirs
    classpath = sourceSets.test.runtimeClasspath

    useJUnitPlatform()

    filter {
        includeTestsMatching(
            'com.example.shop.ModuleArchitectureTest')
        failOnNoMatchingTests = true
    }

    reports {
        junitXml.required = true
        html.required = true
    }
}

// ./gradlew check must still run architectureTest.
tasks.named('check') {
    dependsOn tasks.named('architectureTest')
}
```

With this model:

- `./gradlew architectureTest` selects only the architecture class via Gradle `TestFilter`. It **still compiles** required classes, without running every Spring context/database/broker test.
- `includeTestsMatching` selects only the named test; `failOnNoMatchingTests = true` fails the task if no test matches the filter. Renaming the class must never turn into "0 tests, exit 0".
- `./gradlew check` includes the architecture task via `dependsOn`, while retaining other Java plugin verification lifecycle tasks.
- Since `ModuleArchitectureTest` also lives in the `test` source set, regular `./gradlew test` **may run it a second time**. This minor duplication is intentional; never exclude it from both tasks in the name of "optimization".
- Running `architectureTest` outputs JUnit XML at `build/test-results/architectureTest` and HTML at `build/reports/tests/architectureTest` per standard Gradle layout.

### What If the Architecture Test Is Marked `@Disabled`?

`failOnNoMatchingTests` guards against **zero matching tests**, yet a selected test marked `@Disabled` can be reported as `skipped` while the task still PASSES. Therefore CI needs an **evidence assertion**: test count must be positive, skipped count must be 0, and the report must exist. This step appears in section 5's workflow.

### Required Dependency Sample

```groovy
dependencies {
    implementation(
        'org.springframework.modulith:spring-modulith-starter-core')

    testImplementation(
        'org.springframework.boot:spring-boot-starter-test')
    testImplementation(
        'org.springframework.modulith:spring-modulith-starter-test')
}
```

These coordinates are a **template for projects already managing compatible versions via BOM**. Match your project's actual Spring Boot/Spring Modulith versions when adding dependencies. Never force a mismatched starter version into a build with existing dependency management.

**Self-containment note:** this is a **single-project Gradle Groovy DSL** example. In multi-project builds, adjust task/source set and report paths to the subproject owning `ShopApplication`. For Kotlin DSL, convert syntax to `build.gradle.kts`; do not paste Groovy into Kotlin files.

## 5. Mandatory CI: Running Architecture Early and Confirming Real Tests

Sample GitHub Actions splitting two jobs:

- `architecture`: runs the architecture test first, failing fast;
- `module-tests`: runs the test suite after the architecture gate passes.

For illustration, the project is single-module Gradle with `architectureTest` declared as in section 4.

```yaml
# .github/workflows/modulith-quality-gates.yml
name: Modulith quality gates

on:
  pull_request:
  push:
    branches: [main]

permissions:
  contents: read

jobs:
  architecture:
    name: Architecture contract
    runs-on: ubuntu-latest
    timeout-minutes: 15

    steps:
      - uses: actions/checkout@v4

      - uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: '21'

      - uses: gradle/actions/setup-gradle@v4

      - name: Verify module boundaries
        run: >
          ./gradlew --no-daemon --console=plain
          architectureTest

      - name: Verify actual test evidence
        shell: bash
        run: |
          report="build/test-results/architectureTest/TEST-com.example.shop.ModuleArchitectureTest.xml"
          test -s "$report"
          grep -Eq 'tests="[1-9][0-9]*"' "$report"
          grep -q 'skipped="0"' "$report"

      - name: Keep architecture report
        if: ${{ always() }}
        uses: actions/upload-artifact@v4
        with:
          name: architecture-contract-report
          path: |
            build/test-results/architectureTest/
            build/reports/tests/architectureTest/
          if-no-files-found: warn
          retention-days: 7

  module-tests:
    name: Module and integration tests
    needs: architecture
    runs-on: ubuntu-latest
    timeout-minutes: 40

    steps:
      - uses: actions/checkout@v4

      - uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: '21'

      - uses: gradle/actions/setup-gradle@v4

      - name: Test module behavior and integrations
        run: >
          ./gradlew --no-daemon --console=plain test
```

### Why This Workflow Isn't Just "Window Dressing"

1. Job `Architecture contract` **has no `continue-on-error: true`**. When `verify()` fails, the job fails.
2. This job **has no path filter** restricted to Java sources; edits to `build.gradle`, plugins, module detection, or package metadata can also impact architecture.
3. `module-tests` has `needs: architecture`, so if architecture fails, the heavy lane doesn't run. This cuts CI waste on PRs with illegal dependencies.
4. `architectureTest` uses a Gradle filter that fails if the target test is no longer recognized.
5. Step `Verify actual test evidence` requires JUnit XML, positive `tests` count, and `skipped=0`. It closes the risk of a `@Disabled` test yielding a green job.
6. Reports upload even when the test job fails; when a compile failure prevents report generation, `if-no-files-found: warn` avoids obscuring the root cause.
7. `test` in the downstream job runs the standard suite; when splitting integration tests into separate lanes, keep the architecture gate mandatory.

**Limitation to note:** `grep` here parses attributes on Gradle's default JUnit XML, suited for a single-class example. For custom reports or multiple classes, replace with an XML parser verifying aggregated `tests/failures/errors/skipped`, rather than relying on text grep. An existing report with `tests>0` only proves tests ran in that report, so task filters/class names must be reviewed alongside CI.

### Only a Required Check Actually Blocks Merging

Having a failing job in YAML is insufficient if branch protection does not require that check. Repository owners must configure a **required status check** for `Architecture contract` (and `Module and integration tests` or the corresponding gate), blocking merges when jobs are skipped or failed.

When configuring rulesets/branch protection across workflows, verify **exact check names and actual event triggers**. Avoid placing the whole workflow behind `paths:` filtering that stops a required check from running; depending on GitHub settings, pending/skipped states can stall PRs or silently drop protection. The safe choice for this lesson is **the architecture gate running on every PR**.

## 6. Measured Time Optimization Without Weakening `verify()`

Once you have a dedicated architecture task, optimize according to **measured bottlenecks**.

| Bottleneck | Priority Optimization | Evidence to Preserve |
| --- | --- | --- |
| Slow dependency downloads | Reliable Gradle dependency cache/mirror | Deterministic artifact/dependency versions |
| Heavy compilation | Incremental compilation, avoid unnecessary `clean` | Class files match current sources/inputs |
| Slow configuration phase | Configuration cache **if project/plugins are compatible** | Re-run tests when inputs change |
| Slow architecture import | Keep root package and module detection properly scoped | All modules needing protection are still verified |
| Slow `@SpringBootTest` startup | Never put a Spring context into the architecture test | `ApplicationModules.verify()` still runs |
| Slow DB/Kafka integration | Separate lanes, right-sized fixtures, controlled parallelism | Integration assertions are never deleted |
| Repeatedly running same tests | Reduce redundant task runs once required gates exist | Never create "0 tests" or silent skips |
| Runner cold start | Policy-compliant toolchain/dependency caching | JUnit report and required check remain present |

### Don't Optimize by Shrinking the Wrong Model

A harmful shortcut is replacing:

```java
ApplicationModules.of(ShopApplication.class).verify();
```

with a narrow package scan covering only `orders` while **omitting `catalog`/other modules**. That may run faster precisely because it stopped checking the dependencies it was meant to guard.

Valid optimization preserves **the same module set and verification rules**. If the app uses a custom module layout, configure the root/discovery cleanly per design. Better speed achieved by checking less is not quality optimization.

### Caching Is a Tool, Not an Excuse to Skip Tests

Gradle can reuse valid task outputs when inputs haven't changed. That is normal behavior, yet CI must still:

- Execute or require `architectureTest` as a mandatory dependency.
- Ensure classpath/source/config inputs are properly included in the cache key.
- Archive and verify the JUnit report; never trust a `BUILD SUCCESSFUL` line when the test task has no evidence.
- When suspecting cache corruption, re-run with `--rerun-tasks` **only for diagnosis**, never enabled by default on every PR.
- Never pass `-x architectureTest` in PR lanes.

**There is no "magic flag"** that preserves all architectural guarantees while skipping analysis altogether. Measure and trim waste in compilation/configuration/integration first.

### An Important Distinction When Running in Parallel

Integration tests can use multiple threads/containers; setting `maxParallelForks` too high can starve CI runners, induce flakiness, and run even slower. A single-class architecture test rarely benefits from multiple forks; prefer one fork with a warm classpath cache over blindly raising concurrency.

## 7. Keeping the Architecture Gate Separate Without Dropping Module/Event/Database Gates

Optimizing `architectureTest` **does not mean** every other test must run at the same speed or inside the same job.

A sound tiering layout:

| Lane | Tooling | When Must It Run? |
| --- | --- | --- |
| **Architecture** | JUnit `ApplicationModules.verify()` | Every PR/required check, early |
| **Module behavior** | `@ApplicationModuleTest`, boundary-aligned Mockito overrides | PR, pre-merge |
| **Event behavior** | `PublishedEvents` or `Scenario` per contract | PR/appropriate integration gate |
| **Persistence** | JPA/JDBC + Testcontainers | Required pre-release when changing data/transactions |
| **External messaging** | Kafka/RabbitMQ + contract/integration | Required pre-release when event delivery is a contract |
| **Deployment smoke** | Real configs/profiles/adapters in matching environment | Before rollout or at deployment gate |

### Example of Module Behavior Kept Out of Architecture Tests

Suppose `orders` publishes `OrderRequested` after a price check:

```java
// src/main/java/com/example/shop/orders/OrderRequested.java
package com.example.shop.orders;

public record OrderRequested(
    String orderId, String sku) {
}
```

An `@ApplicationModuleTest` can use a mocked `CatalogLookup` public API collaborator:

```java
// Test fragment in package com.example.shop.orders.
// Requires real OrderRequestService, @MockitoBean CatalogLookup,
// @Autowired service, and @ApplicationModuleTest.
given(catalog.isAvailable("SKU-1")).willReturn(true);

orders.request("ORD-1", "SKU-1");

assertThat(events.ofType(OrderRequested.class))
    .singleElement()
    .satisfies(e ->
        assertThat(e.orderId()).isEqualTo("ORD-1"));
```

This is **only a fragment**, not a standalone runnable test class: `OrderRequestService` and fixtures must exist in the real app. It illustrates a behavioral assertion distinct from `verify()`. `PublishedEvents` only proves the event was published inside the Spring context; it does not confirm commits or broker acknowledgements.

When integrating `@TransactionalEventListener(AFTER_COMMIT)` or `@ApplicationModuleListener`, tests must commit real transactions and await **a business condition** with a finite timeout; never use `Thread.sleep(...)` as contract proof. For databases, use real repositories/schemas and Testcontainers when verifying rollbacks or unique constraints.

**Right strategy for slow builds:** the fast architecture lane blocks structural regressions early; heavier lanes are optimized/isolated by cost yet retain schedules and enforcement matching risk. Never push everything to nightly if requirements demand pre-merge or pre-release gates.

## 8. Proving the Gate Actually Catches Faults and Cannot Be Silently Disabled

A pipeline is only trustworthy if you can **intentionally break a rule** and observe the expected failure. Perform these experiments on a test branch/PR; never merge broken code:

### Experiment A — Architectural Boundary Violation

Assume `catalog.internal.CatalogRepository` is Java `public` yet not exposed as a module API. Add a real dependency from `orders` to that type.

```java
// COUNTER-EXAMPLE — place only on a test branch.
package com.example.shop.orders.internal;

import com.example.shop.catalog.internal.CatalogRepository;

class WrongCatalogDependency {

    private final CatalogRepository repository;

    WrongCatalogDependency(CatalogRepository repository) {
        this.repository = repository;
    }
}
```

Expected:

- Java compiles if visibility and dependencies permit.
- `architectureTest` must **FAIL** because `orders` uses `catalog`'s internal API under default boundaries.
- `Architecture contract` turns red; `module-tests` with `needs` does not proceed.
- JUnit report preserves failure details.
- Afterward **revert the violating code**; do not fix the test by widening allowed dependencies.

**Condition:** `CatalogRepository` here is a **hypothetical** public class inside an internal package. Do not alter real production implementations just to "fabricate" one in the lesson; the goal is verifying policy in your actual repository.

### Experiment B — Renaming or Removing the Architecture Test

Temporarily rename `ModuleArchitectureTest` to `ModuleBoundaryCheck` without **updating `includeTestsMatching`**. Expected: `architectureTest` FAILS due to no matching test.

Temporarily mark `@Disabled` on `enforcesApplicationModuleBoundaries`. Expected: report shows `skipped>0` and step `Verify actual test evidence` FAILS.

If the job stays green in either case, **the gate has a hole** even if the YAML looks reasonable.

### Experiment C — Skipping the Job via CI Condition

A proposed edit:

```yaml
# COUNTER-EXAMPLE: architecture can be skipped.
jobs:
  architecture:
    if: false
    runs-on: ubuntu-latest
    steps:
      - run: ./gradlew architectureTest
```

Reject this proposal. Required checks/branch rulesets must ensure **merges are blocked whenever the architecture job did not genuinely pass**. Verify on a test branch, rather than guessing from job names.

### Observable Results Table

| Experiment | Expected |
| --- | --- |
| Valid code, complete tests | `Architecture contract` PASSES; XML has positive tests, 0 skipped |
| Illegal import of `catalog.internal` | `architectureTest` FAILS, PR cannot merge |
| Test class renamed | Gradle filter FAILS, no silent PASS |
| Test marked `@Disabled` | Evidence assertion FAILS |
| `-x architectureTest` in a non-CI command | `check` may be forced to skip locally; **CI must never use that command** |
| Slow DB/Kafka integration while architecture is valid | Architecture PASSES early; integration lane verifies separately |

**Warning on `-x`:** developers can still force Gradle to skip a task locally. A quality gate is enforced by **CI required checks** and repository permissions, not magic preventing every local skip flag.

## 9. When the Architecture Test Itself Is Slow: Fix the Cause, Not by Guessing

In large codebases, analyzing module dependencies can also take noticeable time. Use section 2's profiling data to choose the fix:

| Symptom | Hypothesis to Test | Action |
| --- | --- | --- |
| `architectureTest` is slow only the first time, fast afterward | Cold dependencies/compile/cache | Check dependency cache and incremental compilation |
| Slow every time before JUnit starts | Task configuration, annotation processing, test compilation | Inspect Gradle `--profile`/task timings |
| Slow exclusively inside `verify()` | Overly broad classpath/imports/module discovery | Audit root package, module detection, unnecessary artifacts/classpath **without dropping modules that must be verified** |
| Slow starting containers | Architecture test pulled in Spring/integration setup | Remove `@SpringBootTest`/container setup from architecture class; separate lanes |
| Continuous context reloads | Other module tests fail to reuse cache due to varying profiles/mocks | Optimize test config in the behavior lane; never drop `verify()` |
| Frequent CI timeouts | Runner lacks CPU/RAM or excessive concurrency | Measure hardware/resource contention; reduce forks/split jobs |
| Architecture test alternates PASS/FAIL on same commit | Differing classpath/test selection/cache, or auxiliary test data race | Inspect logs; never treat cycles/internal imports as "flakes fixed by retry" |
| Required check doesn't run on some PRs | Workflow `paths`/`if`/branch rules | Fix event triggers and branch protection |
| Unexpected green CI with missing XML | Target test dropped or wrong report path | Enable fail-on-no-match and evidence assertions |

### Three Reactions to Avoid

1. **Dropping `ApplicationModules.verify()` from PRs and running it only nightly.** If bad dependencies merge, nightly catches them too late. Nightly can host heavy stress tests, while the fast architecture gate stays mandatory.
2. **Running full `@SpringBootTest` just to verify dependencies.** This burdens structural checks with database/config/HTTP overhead they don't need.
3. **Adding retries when `verify()` fails on bad imports.** Dependency cycles/internal access are errors in current source/classpath; retries won't fix contracts and only lengthen CI.

If performance targets are required, set realistic budgets from measurements and CI hardware (e.g., "architecture job p95 under X minutes"), yet **never turn an arbitrary tight timeout into an excuse to skip**. When over budget, investigate the bottleneck; the gate stays enforced.

## 10. Checklist and Exercises for Building a Sustainable Quality Gate

### Pre-Merge Workflow Checklist

- [ ] Pure JUnit `ModuleArchitectureTest` exists, calling `ApplicationModules.of(...).verify()` on the right application root.
- [ ] `@ApplicationModule(allowedDependencies=...)` and public/internal APIs are intentionally declared.
- [ ] Architecture test **does not** bootstrap Spring contexts or Testcontainers just to verify the graph.
- [ ] Gradle `architectureTest` selects the exact test with `failOnNoMatchingTests=true`.
- [ ] `check` depends on `architectureTest`, with no hidden skip logic.
- [ ] CI runs the architecture gate on every protected PR, **with no uncontrolled path filters**.
- [ ] `Architecture contract` job is a required status check/branch ruleset, without `continue-on-error`.
- [ ] JUnit XML shows `tests>0`, `skipped=0`; failure artifacts are preserved.
- [ ] Never uses `-x test`, `-x architectureTest`, `@Disabled`, or `if: false` to work around slowness.
- [ ] Compilation, architecture verification, and integration times are measured separately.
- [ ] Gradle cache/incremental builds are safely configured; tasks aren't unnecessarily forced to rerun.
- [ ] Module behavior, event, JPA, and messaging gates have clear lanes and are never permanently dropped.
- [ ] An intentional internal-boundary violation test was run and confirmed to turn the job red.
- [ ] Renaming/disabling the test was tested and confirmed CI **does not** turn falsely green.
- [ ] In multi-project/custom Gradle setups, filters and report paths point to where tests actually run.

### Exercise A — Choosing How to Shorten the Build

CI takes 14 minutes: 1 minute compiling, 3 seconds running `ModuleArchitectureTest`, and 12 minutes running Kafka/JPA integration tests. Pick one:

- **A:** drop `ApplicationModules.verify()` to save time;
- **B:** run `architectureTest` first and separate integration tests into a lane with better caching/fixtures;
- **C:** enable `continue-on-error: true` on architecture tests.

**Answer:** **B**. The other options trade away quality for negligible gains or render the gate toothless. If integration tests are a release condition, keep an appropriate required gate before release.

### Exercise B — Test No Longer Discovered

A developer renames `ModuleArchitectureTest`, while the Gradle task still matches the old class name. What must happen?

**Answer:** `failOnNoMatchingTests=true` causes `architectureTest` to fail. If the task still passes green, inspect filter configuration and Gradle/JUnit versions. Also inspect JUnit XML to catch cases where the test matches yet is marked `@Disabled`.

### Exercise C — Reviewing a Flawed "Optimization" PR

A PR adds configuration disabling the task:

```groovy
tasks.named('architectureTest') {
    enabled = false // COUNTER-EXAMPLE: skips running verification.
}
```

This Gradle snippet causes the task to be **SKIPPED** even though it stays in `check`'s dependency graph. During review, demand removing `enabled = false`, keeping `check.dependsOn(architectureTest)` and the required CI job, then re-measuring bottlenecks. Never accept a build that turned green by skipping architecture verification.

### Definition of Done

An implementation meets requirements when:

1. **Architectural contracts are expressed as runnable tests.**
2. **Tests are selected, actually executed, and produce JUnit reports** on PRs.
3. **Module violations fail the required check**, with no bypass shortcuts.
4. **Build times improve through measurement/optimization**, not by lowering verification rigor.
5. **Behavior/integration gates remain in place** for event, transaction, database, or messaging commitments.

**Remember:** `ApplicationModules.verify()` is an **architectural quality gate**, not a byproduct of a long test suite. When builds are slow, measure phases, isolate a pure-JUnit `architectureTest`, apply Gradle/CI caching properly, and enforce the job as a required check with `tests>0` evidence. The right solution makes pipelines faster **while still blocking internal imports, dependency cycles, and module rule violations before merge**.
