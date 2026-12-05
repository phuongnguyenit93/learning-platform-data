# Execution Order of Structural Tests and Behavioral Tests

> **Chapter:** Build Verification  
> **Learning Module:** `SPRING_MODULITH_VERIFICATION_TESTING` — verifying Spring Modulith architectural boundaries with `ApplicationModules` and dependency rules, while practicing `@ApplicationModuleTest`, event, database, and integration testing, and setting up CI quality gates.

## 1. Why Does Execution Order Matter?

Imagine a pull request modifying `orders.OrderService`. A developer accidentally invokes `inventory.internal.StockJpaRepository` directly. The application still compiles, yet it has violated module boundaries. That same pull request also includes many unit tests, module tests requiring Spring context startup, and several integration tests using a database.

If CI runs all heavy integration tests first, the team may spend substantial resources before learning about a **static architecture** violation that could have been caught early. Conversely, if only the architectural test runs, the build could be green even when business logic, transactions, or events have regressed.

The issue is not just “which test is faster”, but **what prerequisites each test needs** and **whether an outcome at one layer lets you draw conclusions about another layer**.

After this lesson, you will be able to:

1. Distinguish structural tests from behavioral tests in a Spring Modulith application.
2. Propose an execution order from compile, architectural verification, and unit tests to module/event/database/integration tests.
3. Explain why a CI pipeline should catch structural violations early while still mandating required behavioral tests.
4. Configure Maven or Gradle to run test groups at the right stage, avoiding misuse of per-method `@Test` ordering.
5. Choose between sequential and parallel pipelines based on cost, latency, and quality policy.
6. Design an experiment proving both the structural gate and behavioral gate work.

## 2. Structural Tests and Behavioral Tests Answer Two Different Questions

### 2.1. Structural Test: Is the Application Wired According to Rules?

In Spring Modulith, `ApplicationModules` models the application's application modules. The `verify()` method checks architectural invariants such as:

- Whether there are dependency cycles between modules.
- Whether one module accesses types outside another module's published API.
- Whether a module depends on a module outside its declared `allowedDependencies` list.

For example, `orders` calling `inventory.StockQuery` (published API) is typically valid; `orders` using `inventory.internal.StockJpaRepository` can be flagged as a violation even if that repository type is `public` in Java.

A structural test can run with regular JUnit:

```java
package com.example.shop;

import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

@Tag("architecture")
class ModuleArchitectureTest {

    @Test
    void verifiesBoundaries() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

The call above **does not need to start a Spring ApplicationContext**, open a database, or wait for event listeners. JUnit marks FAIL if `verify()` reports a violation. However, `ShopApplication.class`'s scope must cover the modules to verify, and the test must actually be executed by the build tool.

### 2.2. Behavioral Test: Does the Module Do the Right Thing?

Behavioral tests verify observable behavior of a component or business flow. Examples:

- When inventory is insufficient, `orders` must reject the order.
- After an order succeeds, the system publishes an `OrderPlaced` event with the right payload.
- A listener reacts properly to the event and avoids duplicate writes on retry.
- Repositories preserve transactions and data constraints.
- APIs return statuses and payloads matching business rules.

In Spring Modulith, `@ApplicationModuleTest` helps write tests that initialize a Spring context focused on a single module, with bootstrap mode and collaborators configured for the test scenario. This is a **runtime** check, distinct from static dependency verification.

Example module test class illustrating only the bootstrap aspect:

```java
package com.example.shop.orders;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.test.ApplicationModuleTest;

@ApplicationModuleTest
class OrderModuleBootstrapTest {

    @Test
    void bootstrapsOrderModule() {
        // The test succeeds when the module context initializes.
        // Business tests need to add appropriate assertions and data.
    }
}
```

This test proves a module's ability to bootstrap within its configured scope; it **does not yet prove** that the ordering flow works correctly. A good behavioral test needs concrete data and assertions for the behavior being guarded.

### 2.3. Both Are Essential

| Question | Structural Test with `verify()` | Behavioral Test |
| --- | --- | --- |
| Is `orders` importing `inventory.internal` architecturally valid? | Can detect | May still PASS if behavior is unaffected |
| Are there module cycles or `allowedDependencies` violations? | Can detect | Not the primary focus |
| When out of stock, does the system reject the order? | Does not evaluate | Unit/module test |
| Do the module's Spring beans initialize properly? | Does not need context startup | `@ApplicationModuleTest` |
| Does an event publish the right payload and does the listener handle it? | Does not prove | Event/module/integration test |
| Do repositories, transactions, and migrations work? | Does not prove | Database integration test |
| Do APIs and external systems collaborate properly? | Does not prove | Integration/end-to-end test |

**Scope conclusion:** structural test PASS means the checked architectural rules passed. Behavioral test PASS means the executed scenarios passed. Neither result implies the other.

## 3. Recommended Order: From Foundational Prerequisites to Costly Tests

In most projects, an effective organization is:

```mermaid
flowchart TD
    C["1. Compile source and test code"] --> S["2. Structural tests: ApplicationModules.verify()"]
    S --> U["3. Unit tests: pure business rules"]
    U --> M["4. Module tests: @ApplicationModuleTest"]
    M --> E["5. Event + database integration tests"]
    E --> I["6. API / cross-module / external integration tests"]
    I --> Q["7. All required quality gates pass"]
```

This order is an **orchestration strategy at the test-group/pipeline level**, not a requirement that JUnit execute `@Test` methods strictly in order 1, 2, 3.

| Step | Goal | Execution Prerequisite | Relative Cost |
| --- | --- | --- | --- |
| Compile main and test code | Verify syntax, types, classpath | JDK, dependencies, generated sources if any | Low to medium |
| Structural test | Catch module boundary errors as soon as code compiles | Test runtime, Spring Modulith model | Typically low |
| Unit test | Check algorithms, boundary conditions, business rules | Simple objects and fixtures | Typically low |
| Module test | Check Spring bean collaboration within module scope | Spring test context, module configuration | Medium |
| Event/DB integration test | Check events, persistence, transactions | Context, data, possibly DB/broker | Medium to high |
| API/external integration test | Check flows connecting multiple components | Multiple resources, systems, or containers | Typically high |

**Compilation is always a prerequisite:** architectural tests need compiled code, and the test itself must compile. If compilation FAILS, the pipeline has no meaningful architectural verification outcome. Placing unit tests before structural tests can also make sense in projects with ultra-fast unit tests and slower architecture scans; a rule more important than strict order is that **every mandatory gate must run and surface failures**.

## 4. Why Should Structural Tests Be Prioritized Early?

### 4.1. Immediate Design Feedback on Pull Requests

Suppose a developer edits a class:

```java
package com.example.shop.orders;

import com.example.shop.inventory.internal.StockJpaRepository;

class OrderService {
    private final StockJpaRepository repository;

    OrderService(StockJpaRepository repository) {
        this.repository = repository;
    }
}
```

If `StockJpaRepository` is `public`, the compiler may PASS. Yet `orders` now depends directly on `inventory`'s persistence detail, contrary to default module API rules. The architectural test can report FAIL before spinning up a database or running API tests.

Fix the design properly with a contract in the target module's published package:

```java
package com.example.shop.inventory;

public interface StockQuery {
    boolean available(String sku, int quantity);
}
```

`inventory.internal` implements `StockQuery`; the `orders` module depends on `StockQuery` instead of the repository. After fixing, re-run both the architectural test and behavioral tests to confirm inventory logic remains accurate.

### 4.2. Reducing Wasted Cost When the Structural Gate Fails

If an integration test suite needs to provision databases, load schemas, and initialize multiple contexts, running it before catching an invalid dependency wastes resources. In a sequential pipeline, running the architectural test first helps **fail fast** on structural errors.

However, do not assume earlier structural tests always save wall-clock time: with parallel CI jobs, the critical path differs. Decisions should weigh each test category's duration, environment stability, and desired feedback speed.

### 4.3. Reducing Confusion During Diagnosis

If a structural test FAILS, the author gets a focused signal: source module, target module, and policy violation. If a behavioral test FAILS, they must inspect assertions, data, Spring context, events, or the database. Separating test groups and displaying distinct jobs avoids mixing the two causes.

## 5. Why Behavioral Tests Must Still Run After Structural Tests PASS

Suppose `orders` only calls the `inventory.StockQuery` API, so the dependency is valid. Yet the following logic is still wrong:

```java
boolean canPlaceOrder(boolean stockAvailable) {
    return !stockAvailable; // Bug: allows placing an order when out of stock.
}
```

`ApplicationModules.verify()` cannot determine whether that algorithm is right or wrong. A unit test catches it immediately:

```java
import static org.junit.jupiter.api.Assertions.assertFalse;
import org.junit.jupiter.api.Test;

class OrderPolicyTest {

    private final OrderPolicy policy = new OrderPolicy();

    @Test
    void rejectsOrderWhenStockIsUnavailable() {
        assertFalse(policy.canPlaceOrder(false));
    }
}
```

This example assumes `OrderPolicy` is a business class with `canPlaceOrder(boolean)` implementing the logic shown. The test intentionally describes the **expected behavior**, so it will FAIL against `return !stockAvailable`.

Beyond algorithmic bugs, the following issues only surface in runtime tests:

- `@ApplicationModuleTest` detects missing bean dependencies or invalid module configurations at startup time.
- Event tests verify that publishers emit `OrderPlaced` with the proper payload and listeners react per contract.
- Database integration tests verify transaction boundaries, unique constraints, rollbacks, and migrations.
- Cross-module/API tests verify real requests, serialization, authentication, or communication with other services.

Even when structural tests PASS and unit tests PASS, a listener writing data in the wrong transaction can still make an integration test FAIL. Thus, **the structural gate is an early stage in the process, not the finish line for quality**.

## 6. Do Not Use `@Order` to Force All JUnit Tests into Sequential Order

JUnit Jupiter provides mechanisms to control execution order of test methods and test classes. However, using `@TestMethodOrder` or `@Order` to make “the structural test run before every behavioral test in the repository” usually solves the wrong problem:

- `@TestMethodOrder` primarily controls the order of **methods within one test class**, not suite-wide dependencies across Maven/Gradle projects or CI jobs.
- Test suites may run in parallel, be filtered by tags, or be split across Surefire/Failsafe or separate tasks; method ordering cannot represent pipeline orchestration.
- A good test should be state-independent and runnable in isolation; if test B only PASSES when test A ran first to create data, fix the fixture design.

Use **task dependencies, build lifecycles, test filters, and CI job dependencies** when stage-level ordering is required. Within each group, individual tests should stay independent with their own assertions and fixtures.

## 7. Maven: Structural Gate Before the Behavioral Suite

### 7.1. Preparing Tests and Build

In a Spring Boot project using Maven with a compatible Spring Modulith version managed, test dependencies typically include:

```xml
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
```

`ModuleArchitectureTest` resides in `src/test/java`, ending in `Test` so standard Maven Surefire discovers it. The project needs the JUnit Jupiter engine and a Surefire version supporting JUnit Platform. If dependency versions are not managed by a compatible BOM or parent, add dependency management matching your actual Spring Boot version.

### 7.2. Simple Approach: Two Consecutive CI Commands

**Step 1:** run only the structural test to catch violations quickly:

```bash
./mvnw -B -Dtest=ModuleArchitectureTest test
```

**Step 2:** once step 1 PASSES, run all tests and subsequent phases:

```bash
./mvnw -B verify
```

In GitHub Actions, place the two commands in **two consecutive steps** of the same job. By default, the later step runs only if the previous step succeeded. This is straightforward and practical when you do not yet want multiple Maven profiles.

Important notes:

- Step 2 will **re-run** `ModuleArchitectureTest` if it is part of the default test set. The repetition has a small cost but prevents accidentally omitting the architectural test during the full suite run.
- `mvn verify` includes the `test` phase, yet **does not automatically run integration tests** if the project has not configured Maven Failsafe or an equivalent integration test mechanism.
- If the project has multiple Maven submodules, ensure the commands run in a reactor/scope containing `ModuleArchitectureTest`; targeting a different submodule might skip the gate.
- On Windows use `mvnw.cmd` instead of `./mvnw`.

### 7.3. Placement of Integration Tests

A Maven project can group tests as follows:

```text
test phase
└── Maven Surefire
    ├── ModuleArchitectureTest
    ├── OrderPolicyTest
    └── OrderModuleTest (if configured to run as *Test)

integration-test + verify phases (if configured)
└── Maven Failsafe
    ├── OrderDatabaseIT
    └── OrderApiIT
```

`*IT` names are typically intended for Failsafe when the plugin is properly configured; merely renaming a class to `IT` does not activate Failsafe automatically. And even within the same Surefire `test` phase, **do not assume** `ModuleArchitectureTest` always runs before `OrderPolicyTest`: use a dedicated structural step as in section 7.2 if ordering is mandatory.

## 8. Gradle: A Dedicated Structural Task and Explicit Dependencies

### 8.1. Wiring JUnit Platform

Example project using the Java plugin, Spring Boot, and compatible dependency management, `build.gradle` (Groovy DSL):

```groovy
dependencies {
    testImplementation 'org.springframework.boot:spring-boot-starter-test'
    testImplementation 'org.springframework.modulith:spring-modulith-starter-test'
}

tasks.named('test', Test) {
    useJUnitPlatform()
}
```

With this configuration, the `test` task can run both structural and behavioral tests. If you want to **run structural tests first via a separate task**, add test grouping configuration.

### 8.2. Creating the `architectureTest` Task

Add `@Tag("architecture")` to `ModuleArchitectureTest` as in section 2.1, then declare:

```groovy
tasks.register('architectureTest', Test) {
    description = 'Verify application module boundaries first'
    group = 'verification'

    testClassesDirs = sourceSets.test.output.classesDirs
    classpath = sourceSets.test.runtimeClasspath

    useJUnitPlatform {
        includeTags 'architecture'
    }
}
```

This task uses the same compiled test classes but runs only JUnit tests tagged `architecture`. Check reports and executed test counts to avoid missing tags leading to zero executed checks.

### 8.3. Making `test` Wait for `architectureTest`

If you want to keep the two test groups separate, add:

```groovy
tasks.named('test', Test) {
    dependsOn tasks.named('architectureTest')

    useJUnitPlatform {
        excludeTags 'architecture'
    }
}
```

With this configuration, `./gradlew check` (in the standard Java plugin) calls `test`; `test` depends on `architectureTest`, so the structural task must finish first. If the architectural test FAILS, Gradle normally will not execute the dependent `test` task; the whole build fails.

```mermaid
flowchart LR
    T["Gradle check"] --> B["test: behavioral tests"]
    B -->|"dependsOn"| A["architectureTest: @Tag architecture"]
    A --> C["compileTestJava and classpath"]
```

The `dependsOn` arrows express task dependency relationships, **not the execution order of individual `@Test` methods**. In this setup, `architectureTest` is attached to `check` indirectly through `test`. When you need to run only the structural test, use `./gradlew architectureTest`; to run the full suite under this grouped setup, use `./gradlew check`.

**Notes when choosing this design:**

- Tests tagged `@Tag("architecture")` are **excluded from the `test` task** and run only via `architectureTest`. If someone runs `./gradlew test`, the task dependency still ensures both groups run.
- If there are multiple test tasks or custom test suites, you must wire them into the flow manually; configuring a single `test` task does not automatically arrange an entire multi-subproject build.
- Do not set `ignoreFailures = true` on the structural task in a quality gate.
- In `--continue` mode, Gradle may keep running **independent tasks** when another task fails; the overall build must still FAIL. Do not rely on every task halting immediately to evaluate the gate.
- If you want minimal configuration, simply keeping the default `test` task running both structural and behavioral tests is completely valid, as long as CI runs all required tests. That approach does not guarantee structural tests run before unit tests.

## 9. CI: Sequential or Parallel?

Logical order does not necessarily mean every job must run sequentially. There are two common models:

### 9.1. Sequential Model: Prioritizing Fail Fast

```mermaid
flowchart TD
    SRC["Commit / PR"] --> A["Compile + structural gate"]
    A -->|"PASS"| B["Unit + @ApplicationModuleTest"]
    B -->|"PASS"| C["Event/DB/integration tests"]
    C -->|"PASS"| D["Required checks PASS"]
    A -->|"FAIL"| F["CI FAIL"]
    B -->|"FAIL"| F
    C -->|"FAIL"| F
```

Appropriate when architectural tests are fast, integration tests are expensive, and the team wants to save resources whenever module boundaries break.

Example GitHub Actions workflow for Maven Wrapper:

```yaml
name: Verify module structure and behavior

on:
  pull_request:

jobs:
  verification:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: '21'

      - name: Structural gate first
        run: ./mvnw -B -Dtest=ModuleArchitectureTest test

      - name: Full test and verification suite
        run: ./mvnw -B verify
```

In GitHub Actions, a failed step causes subsequent steps with the default `success()` condition to be skipped and fails the job. Adapt the example configuration to your JDK and project; integration tests only run if the build configures them.

### 9.2. Parallel Model: Prioritizing Overall Feedback Time

```mermaid
flowchart TD
    PR["Pull request"] --> S["Job A: structural tests"]
    PR --> U["Job B: unit/module tests"]
    PR --> I["Job C: integration tests"]
    S --> G["Require all mandatory checks to PASS"]
    U --> G
    I --> G
```

In this model, structural errors can be reported early while other jobs still consume resources. In return, total wall-clock time for a valid PR can be substantially shorter. If all three jobs matter, all three must succeed; never look only at the architecture job status and allow merging.

### 9.3. Hybrid Model

An intermediate option runs compile + structural gate first, then triggers unit/module and DB/integration jobs concurrently via `needs`. This balances saving resources on boundary failures with fast execution when a PR is valid.

| Model Selection Criterion | Sequential | Parallel | Hybrid |
| --- | --- | --- | --- |
| Architectural error feedback | Early | Early if job is small | Early |
| Cost when structural test FAILS | Typically low | Can be high as other jobs still run | Typically low |
| Total time for a PASSING PR | Can be longer | Typically shorter | Depends on graph |
| Orchestration complexity | Low | Medium | Medium |
| Merge condition | All required gates PASS | All required jobs PASS | All required jobs PASS |

Timings in the table represent general tendencies; measure on your actual pipeline before concluding which model is fastest.

## 10. Common Mistakes in Organizing Test Order

| Mistake | Consequence | Resolution |
| --- | --- | --- |
| Running integration tests first, structural test very late | Invalid dependencies caught only after spending significant resources | Put the structural gate in an early step or separate job |
| Running only `verify()`, skipping all behavioral tests | Regressions in business logic, events, and DB may slip through | Mandate related behavioral test groups |
| Assuming Surefire runs test classes alphabetically | Order easily changes, does not form a reliable gate | Run the structural test in a separate step or split tasks |
| Using `@TestMethodOrder` to orchestrate CI | Cannot govern Maven/Gradle/CI jobs | Use task/job dependencies |
| Gradle `includeTags 'architecture'` directly on `test` without a replacement behavioral task | Other unit/module tests get excluded | Split tasks or keep `test` running the full suite |
| Maven `-Dtest=ModuleArchitectureTest` as the only CI step | Unselected tests are skipped | Also run the full suite once the structural gate PASSES |
| Maven `-DskipTests` or Gradle `-x test` | No proof the gate ever executed | Remove skip flags and inspect test reports |
| Failures swallowed by `continue-on-error`, `ignoreFailures`, or broken shell logic | False green CI despite failing tests | Propagate non-zero exit codes to the job and required checks |
| `ModuleArchitectureTest` class is not discovered | 0 tests run yet build may still PASS | Check class name, source set, JUnit engine, and reports |
| `ApplicationModules.of(...)` scans too few packages | Structural test stays green while violating module sits outside scope | Check package structure and test an intentional violation |

**Principle when reading reports:** confirm `ModuleArchitectureTest` actually ran; do not infer architectural compliance merely from seeing `BUILD SUCCESS`.

## 11. Practice: Proving Both Gates Independently

Suppose a Spring Boot project has:

```text
com.example.shop
├── ShopApplication
├── orders
│   └── OrderService
└── inventory
    ├── StockQuery
    └── internal
        └── StockJpaRepository
```

**Task A — Establish Baseline**

1. Add `ModuleArchitectureTest` calling `ApplicationModules.of(ShopApplication.class).verify()`.
2. Write `OrderPolicyTest` verifying that orders are rejected when out of stock.
3. Include at least one `@ApplicationModuleTest` confirming the module initializes in its expected context; add corresponding event/DB integration tests if the business flow uses them.
4. Run the full test suite and verify test counts and reports for each group.

**Task B — Structural FAIL, Behavioral May PASS**

1. Create a `public` type in `inventory.internal` and have `orders` reference it directly.
2. Confirm Java compilation PASSES.
3. Run the structural test: expect FAIL due to boundary violation.
4. Run an unrelated behavioral unit test individually: it may PASS, yet that does not erase the architectural violation.
5. Fix the dependency through `StockQuery`, then confirm the structural test PASSES.

**Task C — Structural PASS, Behavioral FAIL**

1. Keep all module dependencies valid.
2. Intentionally invert the stock-check condition: return `true` when stock is unavailable.
3. Confirm the structural test still PASSES because structure did not change.
4. Confirm `OrderPolicyTest` FAILS because business behavior is wrong.
5. Fix the condition and re-run tests: both structural and behavioral PASS.

**Task D — Verify Ordering in CI**

1. Set up a `structural → behavioral/integration` chain using two Maven steps or Gradle tasks with explicit dependencies.
2. On a test branch, introduce a structural violation and observe: the architectural step FAILS and dependent steps are skipped (in the sequential model).
3. On another test branch, introduce only a business logic bug: the structural step PASSES yet the behavioral step FAILS.
4. Verify the CI job returns FAIL for both branches and required checks protect the main branch.
5. Fix both issues, re-run the full suite, and record PASS.

### Acceptance Criteria

- [ ] Architectural test actually runs in JUnit and appears in reports.
- [ ] Pipeline compiles code before running architectural tests.
- [ ] Have an example of **compile PASS, structural FAIL** and a fix via module API.
- [ ] Have an example of **structural PASS, behavioral FAIL** where behavioral tests catch the bug.
- [ ] CI expresses ordering between test groups at the build task/job level, not via `@Test` ordering.
- [ ] When structural checks PASS, required behavioral/module/event/DB/integration tests still execute.
- [ ] CI job genuinely FAILS when any mandatory gate fails.
- [ ] Test reports and logs clearly identify which layer failed.

## 12. Self-Assessment Questions

1. Why should Spring Modulith `ApplicationModules.verify()` run after compilation yet before heavy integration tests in a fail-fast pipeline?
2. Can a JUnit class with `@TestMethodOrder` control execution order across Maven Surefire, Failsafe, and Gradle tasks?
3. Does a passing `verify()` prove that an `OrderPlaced` listener handles transactions properly?
4. In Gradle, why does creating `architectureTest` without wiring it into `check` or CI still risk being skipped?
5. In Maven, why can running `-Dtest=ModuleArchitectureTest test` followed by `verify` cause the architectural test to execute twice?
6. When optimizing CI duration, what is the biggest trade-off between the sequential and parallel models?
7. Is a PR with a passing structural gate but a failing behavioral gate considered to meet overall quality standards?
8. What experiment would you design to prove a CI job is not “falsely green” when an architectural violation appears?

**Takeaway:** A sensible order is usually **compile → structural verification → unit tests → module tests → event/DB/integration tests → CI quality gates**. Structural tests catch design errors early; behavioral tests safeguard runtime outcomes. This order is orchestrated using Maven/Gradle tasks and CI jobs, while individual tests remain independent and every mandatory gate must surface failures.
