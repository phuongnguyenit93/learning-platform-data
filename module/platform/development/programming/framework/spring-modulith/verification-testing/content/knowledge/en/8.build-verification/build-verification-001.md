# Running `verify()` as an Architectural Test

> **Chapter:** Build Verification  
> **Scope:** Spring Modulith Verification & Testing — verifying module boundaries with `ApplicationModules` and integrating verification into the build/CI lifecycle.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain why an application can still compile and run while violating agreed-upon module architecture.
2. Create a JUnit test that calls `ApplicationModules.of(...).verify()` to detect invalid dependencies between application modules.
3. Distinguish between dependency cycle errors, internal package access, and violations of the allowed dependencies list.
4. Read test failure output, fix dependencies at the right boundary, and re-verify.
5. Turn the architectural test into a **quality gate** in Maven/Gradle and CI, while understanding what this check does not yet cover.

## 2. Why Verify Architecture Directly in the Build?

Java allows a class to use a `public` class in another package whenever the language's access rules permit it. However, Java-level accessibility does not necessarily mean **architectural-level dependency permission**. In an application with `orders` and `inventory` modules, for example:

- `orders` is allowed to call the stock lookup service published by `inventory`.
- `orders` must not know about `inventory.internal.StockJpaRepository`, because that is a private persistence detail of the inventory module.
- `inventory` should not depend back on `orders` to avoid a cycle between the two modules.

A `javac` command or a unit test that only verifies `OrderService` logic can still succeed when an invalid import is present. This kind of mistake often creeps in gradually across small pull requests, creating coupling so that a change in one module causes cascading impacts in another.

An **architectural test** turns design rules into automatically executable checks. In Spring Modulith, `ApplicationModules` models the modules from the application structure; the `verify()` method checks key architectural invariants. Placing that call inside a standard JUnit test enables Maven/Gradle and CI to fail the build whenever a violation occurs.

> **Two different meanings of “verify”:** `ApplicationModules.verify()` is Spring Modulith's architectural verification method; `mvn verify` is a phase in the Maven lifecycle. They are not the same API. A JUnit test calling `ApplicationModules.verify()` runs during the Maven lifecycle as long as test execution is properly configured, whether running `mvn test` or `mvn verify`.

## 3. How Spring Modulith Sees Module Boundaries

Suppose a Spring Boot application has the main class `com.example.shop.ShopApplication` and the following packages:

```text
src/main/java/com/example/shop/
├── ShopApplication.java
├── orders/
│   ├── OrderService.java
│   ├── package-info.java
│   └── internal/
│       └── OrderJpaRepository.java
└── inventory/
    ├── StockCheck.java
    ├── InventoryFacade.java
    └── internal/
        ├── InventoryService.java
        └── StockJpaRepository.java
```

With modules organized directly under the application's root package, Spring Modulith recognizes `orders` and `inventory` as **application modules**. By default convention, types placed directly in a module's root package form the API accessible to other modules; subpackages such as `inventory.internal` are implementation details that other modules must not depend on directly. Module detection and public interfaces can be customized, so you should verify against the actual project configuration.

```mermaid
flowchart LR
    O["orders"] -->|"calls StockCheck"| A["inventory — API"]
    A --> I["inventory.internal"]
    O -. "direct access: violation" .-> I
```

Points to distinguish:

| Rule Layer | Verification Tool | Example |
| --- | --- | --- |
| Java language | Compiler | `public`, `private`, class importability |
| Module architecture | `ApplicationModules.verify()` | `orders` does not access `inventory.internal` |
| Business behavior | Unit/integration test | Placing an order when out of stock must be rejected |
| Runtime integration | `@ApplicationModuleTest`, event/DB tests | Events are published and listeners handle them properly |

An architectural test adds a layer of protection for system quality; it does not replace behavioral and integration tests.

## 4. Creating an Architectural Verification JUnit Test

### 4.1. Preparing the Dependency

In a project using Spring Modulith, add the testing support dependency to **test scope**. For example, with Maven, when the Spring Modulith version is already managed by the project's BOM/dependency management:

```xml
<dependency>
    <groupId>org.springframework.modulith</groupId>
    <artifactId>spring-modulith-starter-test</artifactId>
    <scope>test</scope>
</dependency>
```

Or Gradle (Groovy DSL), also assuming the project already manages dependency versions:

```groovy
dependencies {
    testImplementation 'org.springframework.modulith:spring-modulith-starter-test'
}

tasks.named('test', Test) {
    useJUnitPlatform()
}
```

If the project has not declared the corresponding BOM or dependency management, you must add a Spring Modulith version configuration **compatible with the Spring Boot version in use**. The examples above intentionally do not pin a version because the lesson focuses on architecture and build mechanics.

### 4.2. Writing the Architectural Test

Create `src/test/java/com/example/shop/ArchitectureVerificationTest.java`:

```java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ArchitectureVerificationTest {

    @Test
    void verifiesApplicationModuleBoundaries() {
        ApplicationModules modules =
                ApplicationModules.of(ShopApplication.class);

        modules.verify();
    }
}
```

Meaning of each component:

- `ShopApplication.class` defines the root package for Spring Modulith to build the application model. This class must sit at the right scope covering all modules you want to verify.
- `ApplicationModules.of(...)` discovers the modules and dependency relationships from compiled source code.
- `modules.verify()` validates the architectural rules. If there are violations, the call throws an error, causing the JUnit test to fail.
- Ending the class name with `Test` helps standard test runner configurations discover the test. There is no need for `@SpringBootTest` or starting an ApplicationContext just to run this architectural check.

Module verification is **a static check on code structure/dependencies**, not an HTTP request, database query, or call to an external system. This keeps the test lightweight enough to run on every regular build.

### 4.3. Running Locally

At the project root directory:

```bash
# Maven: run all tests
./mvnw test

# Maven: run only the architectural test when diagnosing
./mvnw -Dtest=ArchitectureVerificationTest test

# Gradle: run all tests
./gradlew test

# Gradle: run only the architectural test when diagnosing
./gradlew test --tests 'com.example.shop.ArchitectureVerificationTest'
```

On Windows, use `mvnw.cmd` or `gradlew.bat` accordingly. In CI, you can invoke `./mvnw -B verify` (Maven) or `./gradlew check` (Gradle), as long as the JUnit test is included in the test task and not configured to be skipped.

When the architecture is valid, the test passes like any other JUnit test. When violated, `verify()` produces an error with details about the module/dependency types involved; the build receives a non-zero exit code. Exact message formatting may vary across Spring Modulith versions.

## 5. Understanding and Fixing Three Common Violation Categories

### 5.1. Accessing Another Module's Internal Package

Suppose `orders` directly calls a repository in `inventory.internal`:

```java
package com.example.shop.orders;

import com.example.shop.inventory.internal.StockJpaRepository;

class OrderService {
    private final StockJpaRepository stockRepository;

    OrderService(StockJpaRepository stockRepository) {
        this.stockRepository = stockRepository;
    }
}
```

The code can compile if `StockJpaRepository` is `public`. Architecturally, however, `orders` is now tightly coupled to how `inventory` persists data. `ApplicationModules.verify()` detects a dependency type crossing the module's default API boundary.

One fix is to create a contract in the `inventory` root package:

```java
package com.example.shop.inventory;

public interface StockCheck {
    boolean isAvailable(String sku, int quantity);
}
```

`inventory.internal.InventoryService` implements `StockCheck`, while `OrderService` depends only on `com.example.shop.inventory.StockCheck`. Now the inventory module can change its database, JPA repository, or stock calculation logic without forcing changes in the orders module.

**Resolution principle:** find the abstraction representing the business intent to expose, place the contract in the API of the module that owns the data, and switch the caller to that contract. Do not “fix” the error by moving the internal repository to a public package just to make the check pass.

### 5.2. Dependency Cycles Between Modules

Example:

```text
orders   -> payments
payments -> orders
```

Even if each individual dependency edge seems reasonable, together they form a cycle. An API change in `orders` can force changes in `payments`, and vice versa. `verify()` checks for the existence of cycles among application modules.

Some redesign approaches:

- Place the shared contract in a module with clear responsibility and keep the dependency direction one-way.
- Replace direct reverse calls with **domain events** when the business allows asynchronous processing or decoupled execution timing.
- Re-evaluate boundaries: sometimes two parts have been split into modules that do not align with actual responsibilities.

Moving to events must be evaluated for latency, consistency, and error handling; the architectural test does not verify those runtime aspects itself.

### 5.3. Dependencies Outside the Allowed List

When you want to strictly specify that `orders` may only depend on `inventory`, you can declare this in `com.example.shop.orders.package-info.java`:

```java
@ApplicationModule(allowedDependencies = "inventory")
package com.example.shop.orders;

import org.springframework.modulith.ApplicationModule;
```

Then, if `orders` code introduces a dependency on `payments` (or any other module not in the list), `verify()` will report a violation. This rule makes the module's **dependency policy** explicit, rather than relying solely on internal package restrictions and cycle checks.

If the source module needs to use an API located in a **subpackage** of the target module, that package can be exposed using a named interface. For example, `com.example.shop.inventory.query.package-info.java`:

```java
@NamedInterface("query")
package com.example.shop.inventory.query;

import org.springframework.modulith.NamedInterface;
```

And in `com.example.shop.orders.package-info.java`:

```java
@ApplicationModule(allowedDependencies = "inventory::query")
package com.example.shop.orders;

import org.springframework.modulith.ApplicationModule;
```

The notation `inventory::query` refers to the `query` named interface of the `inventory` module. Only declare this when it is an intentional API surface; implementation packages should still remain hidden. Agree on the `allowedDependencies` policy alongside how APIs are published before applying it broadly across many modules.

## 6. Turning Architecture into a CI Quality Gate

An architectural test only protects the architecture when **every relevant change must pass through it**. Because it is a regular JUnit test, it participates in the same build test lifecycle.

Desired flow:

```mermaid
flowchart TD
    PR["Pull request / commit"] --> B["Compile source code and tests"]
    B --> T["Run JUnit: ArchitectureVerificationTest"]
    T --> V{"ApplicationModules.verify()"}
    V -->|"PASS"| G["Allow subsequent CI steps"]
    V -->|"FAIL"| F["Job fails; require fixing module boundaries"]
```

Example GitHub Actions workflow for a Maven project with Maven Wrapper (adjust Java version and build command for your actual project):

```yaml
name: Architecture gate

on:
  pull_request:
  push:
    branches: [main]

jobs:
  test:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: '21'
      - name: Run tests including module verification
        run: ./mvnw -B verify
```

With Gradle Wrapper, the equivalent build step could be `./gradlew check`. To truly prevent violating code from entering the main branch, configure branch protection rules requiring this test job to succeed before merging.

**Conditions for a reliable gate:**

| Condition | Why It Is Needed |
| --- | --- |
| Test resides in the standard test source set | Maven/Gradle discovers and runs it alongside other tests |
| Runs on pull requests and main branch | Catches violations early and continues detecting regressions |
| Does not use `skipTests`, `-x test`, or exclude the test class | Prevents green builds when `verify()` never actually ran |
| CI treats non-zero exit codes as failures | Architectural violations genuinely block the pipeline |
| Root package is chosen accurately | Avoids missing modules outside the scan scope |
| Test output remains accessible | Helps trace dependency paths and fix the root cause |

Never disable the test upon architectural failures without analyzing them first. If a new dependency exception is valid from a business standpoint, intentionally update the module boundaries or dependency policy and clearly document the reason during review.

## 7. Reading Failures and Diagnosing with a Consistent Process

When `ArchitectureVerificationTest` fails, proceed in order:

1. **Locate the source and target modules.** From the violation message, identify which type/class creates the dependency edge. Don't just look at the class reporting the test failure.
2. **Classify the violation.** Is it internal package access, a cycle, or a breach of `allowedDependencies`?
3. **Check the business intent.** What capability does the caller actually need from the target module? Does that API already exist?
4. **Fix the boundary.** Replace internal imports with an API; invert the dependency direction; extract an interface; or expose a named interface when appropriate.
5. **Re-run the architectural test**, then run the project's full test suite. Clearing architectural errors does not guarantee runtime behavior remains correct.
6. **Check the CI report.** Ensure the job actually executed the test and completed successfully.

For example, when the test reports that a class in `orders` depends on `inventory.internal`, trace the import, constructor parameter types, fields, return types, or related static references. Simply deleting an import line may not remove the dependency if the class signature still references the internal type.

## 8. Boundaries of `verify()`: What Is Checked and What Is Not?

**Core architectural invariants** targeted by Spring Modulith verification include:

- No dependency cycles between application modules.
- Other modules do not arbitrarily access implementation details outside the published API.
- Respecting the `allowedDependencies` list if declared on a module.

However, `verify()` does not directly answer the following questions:

| Question to Test | Appropriate Test Type |
| --- | --- |
| Does `OrderService` calculate totals or confirm orders correctly? | Unit test |
| Can a module initialize its Spring beans and wire its dependencies? | `@ApplicationModuleTest` |
| Are events published and do consumers react properly under error conditions? | Event testing and integration test |
| Does the repository read/write the database properly, and are transactions correct? | Integration test with an appropriate database |
| Do real HTTP requests, security, and serialization work properly? | Web/integration/end-to-end test |

In addition, `verify()` analyzes dependency relationships detectable from compiled code. Hidden relationships via reflection, class names as strings, HTTP calls, or communication over a message broker cannot rely solely on this architectural test to guarantee behavior. Module discovery scope also matters: if the package structure or how `ApplicationModules` is initialized misses part of the application, the test can pass even if the omitted part contains issues.

Therefore, in a Spring Modulith testing strategy, the architectural test is the first line of defense for **static boundaries**, followed by `@ApplicationModuleTest`, event testing, database testing, and integration testing to safeguard behavior.

## 9. Hands-On Exercise: From Green Build to Red Build and Back to Green

**Context:** A shop application has two modules, `orders` and `inventory`. `orders` needs to check inventory before recording an order. The goal is to keep `inventory.internal` independent from the rest of the application.

**Step A — Establish the baseline**

1. Create two subpackages under the `ShopApplication` root package and a `StockCheck` contract in the `inventory` root package.
2. Create `ArchitectureVerificationTest` as shown in section 4.2.
3. Run the test; verify PASS status when no invalid dependencies exist.

**Step B — Intentionally introduce an architectural violation**

1. In a class under `orders`, directly reference a `public` type inside `inventory.internal`.
2. Re-run only the architectural test. Expected: Java may still compile, but JUnit FAILS due to accessing another module's internals.
3. Read the message to identify the source module, target module, and violating type.

**Step C — Fix via API**

1. Switch the caller to depend on `StockCheck` in the `inventory` root package.
2. Keep the stock-checking implementation in `inventory.internal`.
3. Re-run the architectural test, then run the full `test`/`check` or `verify` command according to your build tool. Expected: PASS.

**Step D — Tighten the dependency policy**

1. In `orders/package-info.java`, restrict `allowedDependencies` to `inventory`.
2. Add a dependency from `orders` to a third module outside the list; verify FAIL.
3. Remove the invalid dependency or adjust the design/API scope based on real requirements; verify PASS.

**Step E — Lock in the quality gate**

Add the build command running the architectural test to CI for pull requests. Create a test branch containing an intentional violation and verify that the job fails; after fixing it, the job must succeed. No merge operation is needed for this exercise.

### Completion Criteria

- There is exactly one JUnit test calling `ApplicationModules.of(ShopApplication.class).verify()` with the proper root package.
- When introducing a dependency crossing into `inventory.internal`, the test genuinely fails, and the message provides enough information to pinpoint the source of the error.
- After fixing via the published API, the architectural test and related behavioral tests all pass.
- The `allowedDependencies` rule is explicitly expressed on the restricted module and verified with a negative test case proving the rule works.
- CI runs the test and fails on violations; results are not ignored.

## 10. Self-Check Questions

1. Why can a `public` class be accepted by the Java compiler yet still be treated by Spring Modulith as an invalid dependency?
2. If `ApplicationModules.verify()` PASSES but a module publishes events at the wrong time, what type of test do you need to add?
3. What happens if `orders` and `payments` have a circular dependency on each other, even if each only calls types in the other module's root package?
4. What two different policies do `allowedDependencies = "inventory"` and `allowedDependencies = "inventory::query"` express?
5. Under what circumstances can a build be “falsely green” even though module boundary violations exist in the source code?
6. When an import from `orders` into `inventory.internal` is detected, why is merely increasing visibility or moving a repository to the root package not necessarily a good design solution?

**Conclusion:** A short JUnit test with `ApplicationModules.verify()` turns module architecture from a documentation convention into an enforced constraint. Combining proper module scoping, clear APIs, and a CI gate catches invalid dependencies as soon as changes are proposed, before they accumulate into maintenance costs and regressions.
